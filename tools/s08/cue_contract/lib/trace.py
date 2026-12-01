"""Top-level trace gate (G1–G9, M1–M4 + sub-gates) and fixture runner."""
from __future__ import annotations

from pathlib import Path

from .combat import check_catchup, check_combat, check_combat_log
from .constants import (
    CUTS,
    FIXTURE_SCHEMA,
    FIXTURES,
    MAX_BLOCKING_MS,
    MS_CUE_INTS,
    MS_CUE_KINDS,
    MS_CUE_NEED,
    MS_CUE_SOURCES,
    RESULTS,
    RESULTS_PRESENTED,
    SPEED_MUL,
    _hitch_corrected,
    _hitch_windows,
    _int_or_none,
    load_json,
    parse_line,
    parse_ms_cue,
    rows_by_id,
)
from .death_ability import check_ability, check_death
from .dispatcher import run_reference
from .sound import check_sound
from .table import move_params, move_schedule


def check_ms_cue(lines, table):
    """Гейт трасс `MS-CUE move` (move-selection 04 §4.6, §9; MS-AT-28). Набор — строки одного seq подряд, их
    ровно `of`. Коды: M1 формат и поля; M2 набор (прерван, не завершён, order не 0..of-1, повтор бойца);
    M3 шаги, вид и путь (place и straight — 1 шаг; в пути steps+1 клеток); M4 start/ms/snapped не по расписанию
    04 §6.3 с потолками CUE-007 из таблицы (±1 мс; необязательные speed=fast|normal|slow|none, reduced=0|1)."""
    row = rows_by_id(table).get("CUE-007")
    params = move_params(row) if row and row.get("duration_per_step_ms") else None
    errors, sets, current, count = [], [], None, 0
    sources = {s: 0 for s in MS_CUE_SOURCES}
    for n, raw in enumerate(lines, 1):
        f = parse_ms_cue(raw)
        if f is None:
            continue
        count += 1
        missing = [k for k in MS_CUE_NEED if k not in f]
        nums = {k: _int_or_none(f.get(k)) for k in MS_CUE_INTS}
        speed = f.get("speed", "normal")
        if (missing or any(v is None for v in nums.values()) or f["source"] not in MS_CUE_SOURCES
                or f["kind"] not in MS_CUE_KINDS or nums["of"] < 1 or nums["snapped"] not in (0, 1)
                or (speed not in SPEED_MUL and speed != "none")):
            errors.append(("M1", "строка %d: формат MS-CUE (нет полей %s или неверное значение)" % (n, missing)))
            continue
        sources[f["source"]] += 1
        if current and (current["seq"] != nums["seq"] or current["of"] != nums["of"]):
            errors.append(("M2", "строка %d: набор seq %d прерван: %d из %d строк"
                           % (n, current["seq"], len(current["items"]), current["of"])))
            current = None
        if current is None:
            current = {"seq": nums["seq"], "of": nums["of"], "items": []}
        current["items"].append((n, f, nums))
        if len(current["items"]) == current["of"]:
            sets.append(current)
            current = None
    if current:
        errors.append(("M2", "набор seq %d не завершён: %d из %d строк" % (current["seq"], len(current["items"]), current["of"])))
    for s in sets:
        items = sorted(s["items"], key=lambda x: x[2]["order"])
        if [x[2]["order"] for x in items] != list(range(s["of"])):
            errors.append(("M2", "seq %d: order %s, ожидалось 0..%d" % (s["seq"], [x[2]["order"] for x in items], s["of"] - 1)))
            continue
        fighters = [x[1]["fighter"] for x in items]
        if len(set(fighters)) != len(fighters):
            errors.append(("M2", "seq %d: боец повторён %s" % (s["seq"], fighters)))
            continue
        bad = False
        for n, f, nums in items:
            cells = f["path"].split(">") if f.get("path") else None
            if nums["steps"] < 1 or ((f["kind"] == "place" or f["source"] == "straight") and nums["steps"] != 1):
                errors.append(("M3", "строка %d: steps=%d при kind=%s source=%s" % (n, nums["steps"], f["kind"], f["source"])))
                bad = True
            elif cells is not None and len(cells) != nums["steps"] + 1:
                errors.append(("M3", "строка %d: в пути %d клеток при steps=%d" % (n, len(cells), nums["steps"])))
                bad = True
        if bad or params is None:
            continue
        speed = items[0][1].get("speed", "normal")
        mul = None if speed == "none" else SPEED_MUL[speed]
        sched = move_schedule([{"kind": f["kind"], "steps": nums["steps"]} for _, f, nums in items], params, mul,
                              items[0][1].get("reduced") == "1")
        for (n, f, nums), e in zip(items, sched):
            if abs(nums["start"] - e["start"]) > 1 or abs(nums["ms"] - e["ms"]) > 1 or bool(nums["snapped"]) != e["snapped"]:
                errors.append(("M4", "строка %d: start=%d ms=%d snapped=%d, по 04 §6.3 start=%.1f ms=%.1f snapped=%d"
                               % (n, nums["start"], nums["ms"], nums["snapped"], e["start"], e["ms"], int(e["snapped"]))))
    return errors, {"ms_cue": count, "ms_cue_sets": len(sets), "ms_cue_sources": sources}


def check_trace(lines, table):
    """Ошибки гейта (код: текст) и сводка. Коды: G1 формат, G2 один показ на тройку, G3 нет старого после
    реконнекта, G4 done и длительности, G5 блокировка ввода, G6 одновременность звука, G7 частота звука,
    G8 fallback, G9 время монотонно; M1..M4 — трассы `MS-CUE move` (check_ms_cue). VC C4 (ВР-VC-21): G9 не ошибка, если
    обе отметки лежат в одном окне остановки съёмки `SHOT hitch` (строка `done` несёт плановое время конца, а кадр после
    остановки уже записал показ со своим временем) — счётчик `g9_hitch`; без `SHOT hitch` правило прежнее."""
    rows = rows_by_id(table)
    errors = []
    presented = {}
    open_inst = {}
    starts = []
    recovered = None
    last_t = None
    summary = {"presented": 0, "spawned": 0, "fallback": 0, "duplicate": 0, "stale": 0, "done": 0, "unique_triples": 0}
    hitches = _hitch_windows(lines)
    if hitches:
        summary["g9_hitch"] = 0
    need = ("id", "subject", "seq", "t", "vfx", "sfx", "clip", "mat", "socket", "reduced", "result")
    stops = []
    for n, raw in enumerate(lines, 1):
        if " LEFT room=" in raw or "STREAM torn down" in raw:
            # VS-6 Frames (ВР-VS6-50): the match is left - the seqs of the next room start again, the spawner clears the
            # reconnect (FX-36 ClearReconnect), so a lobby show of seq 0 is not stale
            recovered = None
        p = parse_line(raw)
        if p is None:
            continue
        kind, f = p
        t = int(f["t"]) if f.get("t", "").lstrip("-").isdigit() else None
        if t is None:
            errors.append(("G1", "строка %d: нет t" % n))
            continue
        if last_t is not None and t < last_t:
            if any(t0 <= t and last_t <= t1 for t0, t1 in hitches):
                summary["g9_hitch"] += 1
            else:
                errors.append(("G9", "строка %d: время %d < %d" % (n, t, last_t)))
        last_t = t
        if kind == "CUE reconnect":
            recovered = int(f["recovered_seq"])
            continue
        if kind == "CUE settings":
            continue
        cid = f.get("id")
        if cid not in rows:
            errors.append(("G1", "строка %d: неизвестный id %s" % (n, cid)))
            continue
        key = (cid, f.get("subject"), f.get("seq"))
        if kind == "CUE sfx stop":
            stops.append((t, cid, key))
            continue
        if kind == "CUE fx done":
            inst = open_inst.pop(key, None)
            if inst is None:
                errors.append(("G4", "строка %d: done без показа %s" % (n, key)))
                continue
            summary["done"] += 1
            ms = int(f.get("ms", "-1"))
            if ms != t - inst["t"] or f.get("cut") not in CUTS:
                errors.append(("G4", "строка %d: ms/cut не согласованы %s" % (n, key)))
            # DE-018 (§4 D12): удержание постановки боя пропускается кликом и ввод не блокирует
            hold = int(f["hold"]) if f.get("hold", "").isdigit() else 0
            if hold > ms:
                errors.append(("G4", "строка %d: hold %d > ms %d" % (n, hold, ms)))
            anim = ms - hold
            row = rows[cid]
            rm = row["reduced_motion"]
            if inst["reduced"] and rm["mode"] == "shorten" and anim > rm["max_ms"]:
                # VC Frames (ВР-VC-33): the `done` line comes in the first frame after a capture stall `SHOT hitch` -
                # the stall inside [show, done] is subtracted (less one 17 мс frame), counted as g4_hitch
                c = _hitch_corrected(hitches, inst["t"], t) if hitches else None
                if c is not None and c - hold <= rm["max_ms"]:
                    summary["g4_hitch"] = summary.get("g4_hitch", 0) + 1
                else:
                    errors.append(("G4", "строка %d: сокращённая анимация %d мс > %d" % (n, anim, rm["max_ms"])))
            if inst["reduced"] and rm["mode"] == "snap" and anim != 0:
                errors.append(("G4", "строка %d: snap длится %d мс" % (n, anim)))
            if row["blocks_input"] and anim > MAX_BLOCKING_MS and row["on_new_event"] != "none":
                errors.append(("G5", "строка %d: блокирующий CUE %s длился %d мс" % (n, cid, anim)))
            inst["end"] = t
            inst["hold"] = hold
            continue
        # CUE fx
        res = f.get("result")
        if res not in RESULTS:
            errors.append(("G1", "строка %d: result=%s" % (n, res)))
            continue
        summary[res] += 1
        if res not in RESULTS_PRESENTED:
            continue
        missing_fields = [k for k in need if k not in f]
        if missing_fields:
            errors.append(("G1", "строка %d: нет полей %s" % (n, missing_fields)))
            continue
        summary["presented"] += 1
        if key[2] != "-":
            presented[key] = presented.get(key, 0) + 1
            if presented[key] > 1:
                errors.append(("G2", "строка %d: повторный показ %s" % (n, key)))
            if recovered is not None and int(key[2]) <= recovered:
                errors.append(("G3", "строка %d: показ seq %s ≤ recovered_seq %d после реконнекта" % (n, key[2], recovered)))
        has_missing = "missing" in (f["vfx"], f["sfx"], f["clip"])
        if (res == "fallback") != has_missing:
            errors.append(("G8", "строка %d: result=%s при vfx/sfx/clip=%s/%s/%s" % (n, res, f["vfx"], f["sfx"], f["clip"])))
        inst = {"t": t, "reduced": f["reduced"] == "1", "sfx": f["sfx"], "end": None, "cid": cid, "key": key}
        if key in open_inst:
            errors.append(("G4", "строка %d: новый показ до done предыдущего %s" % (n, key)))
        open_inst[key] = inst
        starts.append(inst)
    for key, inst in open_inst.items():
        errors.append(("G4", "показ без done: %s" % (key,)))
    summary["unique_triples"] = len(presented)
    # G6/G7: звук
    by_cue = {}
    for inst in starts:
        if inst["sfx"] in ("none", "missing", "throttled", "limited"):
            continue
        by_cue.setdefault(inst["cid"], []).append(inst)
    for cid, insts in by_cue.items():
        conc = (rows[cid].get("sfx") or {}).get("concurrency", {})
        for a, b in zip(insts, insts[1:]):
            if conc.get("retrigger_ms") and b["t"] - a["t"] < conc["retrigger_ms"]:
                errors.append(("G7", "%s: звук через %d мс < %d" % (cid, b["t"] - a["t"], conc["retrigger_ms"])))
        if conc.get("max_count"):
            for inst in insts:
                stopped = {k for (st, c, k) in stops if c == cid and st <= inst["t"]}
                playing = [o for o in insts if o is not inst and o["t"] <= inst["t"] and o["key"] not in stopped
                           and (o["end"] is None or o["end"] > inst["t"])]
                if len(playing) + 1 > conc["max_count"]:
                    errors.append(("G6", "%s: %d звуков одновременно > %d (t=%d)" % (cid, len(playing) + 1, conc["max_count"], inst["t"])))
    ms_errors, ms_summary = check_ms_cue(lines, table)
    errors.extend(ms_errors)
    summary.update(ms_summary)
    c_errors, c_summary = check_combat(lines, starts)
    errors.extend(c_errors)
    summary.update(c_summary)
    l_errors, l_summary = check_combat_log(lines)
    errors.extend(l_errors)
    summary.update(l_summary)
    k_errors, k_summary = check_catchup(lines)
    errors.extend(k_errors)
    summary.update(k_summary)
    d_errors, d_summary = check_death(lines)
    errors.extend(d_errors)
    summary.update(d_summary)
    a_errors, a_summary = check_ability(lines, starts)
    errors.extend(a_errors)
    summary.update(a_summary)
    s_errors, s_summary = check_sound(lines, table)
    errors.extend(s_errors)
    summary.update(s_summary)
    return errors, summary


def run_fixtures(table, fixture_dir=FIXTURES, schema_path=FIXTURE_SCHEMA):
    import jsonschema

    schema = load_json(schema_path)
    results = []
    for path in sorted(Path(fixture_dir).glob("*.json")):
        fx = load_json(path)
        errs = ["schema: " + e.message for e in jsonschema.Draft202012Validator(schema).iter_errors(fx)]
        ok = not errs
        detail = {}
        if ok and fx["kind"] == "scenario":
            got = run_reference(table, fx)
            if got != fx["expect_trace"]:
                ok = False
                diff = [(i, a, b) for i, (a, b) in enumerate(zip(got, fx["expect_trace"])) if a != b][:3]
                detail["trace_mismatch"] = {"got_len": len(got), "want_len": len(fx["expect_trace"]), "first": diff}
            gate_errors, summary = check_trace(fx["expect_trace"], table)
            if gate_errors:
                ok = False
                detail["gate_errors"] = gate_errors
            want = fx.get("expect_summary", {})
            bad = {k: (summary.get(k), v) for k, v in want.items() if summary.get(k) != v}
            if bad:
                ok = False
                detail["summary_mismatch"] = bad
        elif ok and fx["kind"] == "negative-trace":
            gate_errors, _ = check_trace(fx["trace"], table)
            codes = sorted({c for c, _ in gate_errors})
            if codes != sorted(fx["expect_error_codes"]):
                ok = False
                detail["codes"] = {"got": codes, "want": sorted(fx["expect_error_codes"]), "errors": gate_errors}
        results.append({"fixture": path.name, "ok": ok, "errors": errs, **detail})
    return results
