"""CUE table validation, movement schedule calculation, and missing-asset report."""
from __future__ import annotations

import csv
import json
from pathlib import Path

from .constants import (
    ACTOR_SOCKETS,
    CONTENT_DIR,
    CSV07,
    FX_ROW_RE,
    MAX_BLOCKING_MS,
    MOVE_PARAM_KEYS,
    MOVE_POSE_KEYS,
    RIG_CONTRACT,
    SCHEMA,
    VFX_TASKS,
    _num,
    content_file,
    forbidden_words,
    load_json,
    vfx_task_ids,
)


def move_params(row):
    """Параметры расписания (move-selection 04 §6.3) из строки CUE с duration_per_step_ms (CUE-007)."""
    return {k: row[k] for k in MOVE_PARAM_KEYS}


def move_pose(row):
    """Поза фигуры на перемещении (04 §6.3, DE-021 по 01 F-02; AN-21 — ease концов) из строки CUE-007;
    C++ FS08MoveAnimParams — те же значения."""
    return {k: row["pose"][k] for k in MOVE_POSE_KEYS}


def move_schedule(moves, params, mul=1.0, reduced=False):
    """Расписание перемещений одного seq (move-selection 04 §6.3) — зеркало C++ FS08MoveCueSchedule::Compute.

    moves — [{"kind": "move"|"place", "steps": n}] в порядке order_in_seq. Возвращает [{"start", "step", "steps",
    "ms", "snapped"}], мс от старта первого. Базовый шаг и потолки масштабируются множителем скорости mul,
    min_step_ms — нет; seq сжимается коэффициентом k, чтобы с перекрытием уложиться в cap_seq_ms; старты — от
    фактических длительностей; кто всё равно кончается позже потолка (+1 мс), снапается вместе с концом последнего
    анимированного. reduced или mul None (скорость «нет») — все snap в 0."""
    steps = [1 if m.get("kind", "move") == "place" else max(1, int(m.get("steps", 1))) for m in moves]
    if reduced or mul is None:
        return [{"start": 0.0, "step": 0.0, "steps": n, "ms": 0.0, "snapped": True} for n in steps]
    base = params["duration_per_step_ms"] * mul
    cap_f = params["cap_subject_ms"] * mul
    cap_m = params["cap_seq_ms"] * mul
    lead = 1.0 - params["overlap"]
    dur = [params["place_ms"] * mul if m.get("kind", "move") == "place" else min(n * base, cap_f)
           for m, n in zip(moves, steps)]
    total = sum(lead * d for d in dur[:-1]) + (dur[-1] if dur else 0.0)
    k = min(1.0, cap_m / total) if total > 0 else 1.0
    out, start = [], 0.0
    for d, n in zip(dur, steps):
        step = max(d * k / n, params["min_step_ms"])
        out.append({"start": start, "step": step, "steps": n, "ms": step * n, "snapped": False})
        start += lead * step * n
    j = next((i for i, e in enumerate(out) if e["start"] + e["ms"] > cap_m + 1.0), len(out))
    snap_at = out[j - 1]["start"] + out[j - 1]["ms"] if j > 0 else 0.0
    for e in out[j:]:
        e.update(start=snap_at, step=0.0, ms=0.0, snapped=True)
    return out


def validate_table(table, schema=None, csv07=CSV07, rig_contract=RIG_CONTRACT, content_dir=CONTENT_DIR,
                   vfx_tasks=VFX_TASKS):
    """Список ошибок таблицы: JSON Schema, затем семантика и сверка с 07."""
    import jsonschema

    errors = []
    schema = schema or load_json(SCHEMA)
    for e in jsonschema.Draft202012Validator(schema).iter_errors(table):
        errors.append("schema: %s: %s" % ("/".join(str(p) for p in e.absolute_path), e.message))
    if errors:
        return errors
    rows = {}
    for c in table["cues"]:
        if c["id"] in rows:
            errors.append("%s: повтор id" % c["id"])
        rows[c["id"]] = c
    ref = {}
    if csv07:
        with open(csv07, encoding="utf-8") as f:
            ref = {r["cueId"]: r for r in csv.DictReader(f)}
    if ref and set(ref) != set(rows):
        errors.append("набор CUE не совпадает с 07: нет %s, лишние %s" % (sorted(set(ref) - set(rows)), sorted(set(rows) - set(ref))))
    sockets = set(ACTOR_SOCKETS)
    if rig_contract and Path(rig_contract).exists():
        rc = load_json(rig_contract)
        sockets |= {s["name"] for s in rc.get("ue_import", {}).get("sockets_v2", rc.get("ue_import", {}).get("sockets", []))}
    tasks = vfx_task_ids(vfx_tasks)
    for word in forbidden_words(table.get("status_note", "")):
        errors.append("status_note: слово старого вида «%s» (FX-01)" % word)
    for cid, c in rows.items():
        r = ref.get(cid)
        if r:
            want = _num(r["durationMs"])
            if c.get("duration_per_step_ms"):
                if c["duration_ms"] is not None or not r["durationMs"].strip().startswith("%d*" % c["duration_per_step_ms"]):
                    errors.append("%s: длительность на шаг %s не совпадает с 07 «%s»" % (cid, c["duration_per_step_ms"], r["durationMs"][:20]))
            elif c["duration_ms"] != want:
                errors.append("%s: duration_ms %s, в 07 %s" % (cid, c["duration_ms"], want))
            if c["feedback_delay_ms"] != (_num(r["feedbackDelayMs"]) or 0):
                errors.append("%s: feedback_delay_ms %s, в 07 %s" % (cid, c["feedback_delay_ms"], r["feedbackDelayMs"]))
            if c["blocks_input"] != r["blocksInput"].strip().lower().startswith("yes"):
                errors.append("%s: blocks_input не совпадает с 07" % cid)
        if c.get("duration_per_step_ms"):
            # CUE-007: потолки расписания 04 §6.3 согласованы между собой (наличие полей — схема)
            p = move_params(c)
            if p["cap_subject_ms"] < p["duration_per_step_ms"]:
                errors.append("%s: cap_subject_ms %s < duration_per_step_ms %s" % (cid, p["cap_subject_ms"], p["duration_per_step_ms"]))
            if p["cap_seq_ms"] < p["cap_subject_ms"]:
                errors.append("%s: cap_seq_ms %s < cap_subject_ms %s" % (cid, p["cap_seq_ms"], p["cap_subject_ms"]))
            if p["min_step_ms"] > p["duration_per_step_ms"]:
                errors.append("%s: min_step_ms %s > duration_per_step_ms %s" % (cid, p["min_step_ms"], p["duration_per_step_ms"]))
            if p["place_ms"] < p["min_step_ms"]:
                errors.append("%s: place_ms %s < min_step_ms %s" % (cid, p["place_ms"], p["min_step_ms"]))
            for name in ("path", "order_in_seq"):
                if name not in c["params"]:
                    errors.append("%s: params.%s не описан" % (cid, name))
            # DE-021 (01 F-02): поза хода — вход наклона, разворот и доворот укладываются в одно ребро (C++ режет по ребру)
            # AN-21 (ВР-12): окно ease концов пути тоже в пределах ребра (C++ жмёт E = min(ease_ms x T / 280, T / 2))
            pose = c["pose"]
            for name in ("lean_in_ms", "start_turn_ms", "turn_ms", "ease_ms"):
                if pose[name] > p["duration_per_step_ms"]:
                    errors.append("%s: pose.%s %s > duration_per_step_ms %s" % (cid, name, pose[name], p["duration_per_step_ms"]))
            if pose["ease_ms"] < 0:
                errors.append("%s: pose.ease_ms %s < 0" % (cid, pose["ease_ms"]))
        dur = c["duration_ms"] or 0
        if c["blocks_input"] and dur > MAX_BLOCKING_MS and c["on_new_event"] != "none":
            errors.append("%s: блокирует ввод %d мс > %d (P3) и не терминальный" % (cid, dur, MAX_BLOCKING_MS))
        for ch, key in (("vfx", "system"), ("sfx", "sound"), ("clip", "sequence")):
            a = c.get(ch)
            if not a:
                continue
            path = a.get(key) or a.get("sequence_by_fighter") or a.get("by_hero")
            if a["status"] == "present" and not path:
                errors.append("%s: %s.status present без пути %s" % (cid, ch, key))
            # FX-01: vfx.system при missing — плановый путь системы (ассет делает строка fx_row); у звука и клипа путь
            # при missing по-прежнему ошибка
            if a["status"] == "missing" and path and ch != "vfx":
                errors.append("%s: %s.status missing, но путь задан" % (cid, ch))
            if ch == "vfx" and a["status"] == "present" and path and content_dir and Path(content_dir).is_dir():
                # VS-6 F3 FX-28: у строки с полем героя (by_hero) проверяется система каждого героя
                for soft in ([a[key]] if a.get(key) else []) + [e["system"] for e in (a.get("by_hero") or {}).values()]:
                    if not content_file(soft, content_dir).is_file():
                        errors.append("%s: vfx.status present, но нет ассета %s (FX-01: present только у существующего)" % (cid, soft))
            if content_dir and Path(content_dir).is_dir():
                for fighter, soft in (a.get("sequence_by_fighter") or {}).items():
                    if not content_file(soft, content_dir).is_file():
                        errors.append("%s: %s.sequence_by_fighter.%s: нет ассета %s" % (cid, ch, fighter, soft))
        v = c.get("vfx")
        if v and v["attach"] == "socket" and v["socket"] not in sockets:
            errors.append("%s: сокет %s не из контракта рига (%s)" % (cid, v["socket"], sorted(sockets)))
        for hero, entry in ((v or {}).get("by_hero") or {}).items():
            if v["attach"] != "socket":
                errors.append("%s: by_hero.%s при vfx.attach %s (поле героя — сокет)" % (cid, hero, v["attach"]))
            if entry["socket"] not in sockets:
                errors.append("%s: by_hero.%s сокет %s не из контракта рига" % (cid, hero, entry["socket"]))
            if tasks and entry["fx_row"] not in tasks:
                errors.append("%s: by_hero.%s fx_row %s нет в %s" % (cid, hero, entry["fx_row"], Path(vfx_tasks).name))
        if v and v["attach"] == "world" and v.get("socket"):
            errors.append("%s: vfx.attach world с сокетом %s" % (cid, v["socket"]))
        # FX-01: строка с vfx ссылается на строку vfx.csv, которая делает систему; причина missing называет её
        for block_name, block in (("vfx", v), ("postprocess", c.get("postprocess"))):
            fx_ref = (block or {}).get("fx_row")
            if fx_ref is not None and tasks and fx_ref not in tasks:
                errors.append("%s: %s.fx_row %s нет в %s" % (cid, block_name, fx_ref, Path(vfx_tasks).name))
        if v and v["status"] == "missing" and v["fx_row"] not in FX_ROW_RE.findall(v.get("missing_reason", "")):
            errors.append("%s: vfx.missing_reason не называет строку %s" % (cid, v["fx_row"]))
        for word in forbidden_words(json.dumps(c, ensure_ascii=False)):
            errors.append("%s: слово старого вида «%s» (FX-01)" % (cid, word))
        if r:
            for word in forbidden_words(" | ".join(x or "" for x in r.values())):
                errors.append("%s: в 07 слово старого вида «%s» (FX-01)" % (cid, word))
        if (c.get("clip") or (v and v["attach"] == "socket")) and c["subject"] != "fighter":
            errors.append("%s: клип или сокет требуют subject=fighter" % cid)
        for other in c["interrupted_by"]:
            if other not in rows:
                errors.append("%s: interrupted_by %s нет в таблице" % (cid, other))
        if c["on_new_event"] == "interrupt" and not c["interrupted_by"]:
            errors.append("%s: on_new_event interrupt без interrupted_by" % cid)
        if c["source"] == "local" and c["on_reconnect"] != "skip":
            errors.append("%s: локальный CUE не ставится в очередь" % cid)
    return errors


def missing_report(table):
    """Строки «CUE / канал / причина» для каждого отсутствующего ассета (ART-010 missing-report)."""
    out = []
    for c in table["cues"]:
        for ch in ("vfx", "sfx", "clip"):
            a = c.get(ch)
            if a and a["status"] == "missing":
                out.append((c["id"], ch, a["missing_reason"]))
    return out
