"""Combat staging, combat-log, and catchup trace gates (DE-018, R-02, R-03)."""
from __future__ import annotations

from .constants import (
    CATCHUP_NEED,
    CATCHUP_RE,
    CATCHUP_RULES,
    COMBAT_LOG_NEED,
    COMBAT_LOG_RE,
    COMBAT_LOG_SRC,
    COMBAT_MS,
    COMBAT_RANK,
    COMBAT_STAGES,
    COMBAT_START_NEED,
    _fields,
    _int_or_none,
    parse_combat,
    parse_line,
)


def check_combat(lines, cue_starts=()):
    """Гейт постановки боя `CUE combat …` (DE-018, CUE-DISPATCHER.md §6): C1 формат; C2 одна постановка на seq;
    C3 порядок этапов и время; C4 удержания (чтение только при тексте эффекта, 600 на строку, пауза 300, слэм после
    удержаний, выпад после паузы, контакт = выпад + кадр контакта); C5 от кадра контакта: HitReact и заливка в кадре
    контакта, «−N» +60, HP +80, падение +450, CUE-011 из кадра контакта, без урона — ни удара, ни «−N»; C6 итог
    = CUE-008 + (конец − раскрытие). Прерванная постановка (cut≠0) проверяется только по C1–C3."""
    errors = []
    by_seq = {}
    order = []
    for n, raw in enumerate(lines, 1):
        f = parse_combat(raw)
        if f is None:
            continue
        seq, stage = f.get("seq"), f.get("stage")
        t = _int_or_none(f.get("t"))
        if seq is None or stage not in COMBAT_STAGES or t is None:
            errors.append(("C1", "строка %d: CUE combat без seq/stage/t или неизвестный этап %s" % (n, stage)))
            continue
        f["_n"], f["_t"] = n, t
        if seq not in by_seq:
            by_seq[seq] = []
            order.append(seq)
        by_seq[seq].append(f)
    fx = {}
    done = {}
    for inst in cue_starts:
        fx.setdefault(inst["key"], inst)
    for raw in lines:
        p = parse_line(raw)
        if p and p[0] == "CUE fx done":
            f = p[1]
            done[(f.get("id"), f.get("subject"), f.get("seq"))] = f
    summary = {"combat_sets": 0, "combat_cut": 0, "combat_skipped": 0, "combat_totals": []}
    for seq in order:
        rows = by_seq[seq]
        starts = [r for r in rows if r["stage"] == "start"]
        ends = [r for r in rows if r["stage"] == "end"]
        if len(starts) != 1 or len(ends) > 1:
            errors.append(("C2", "seq %s: постановок %d, концов %d (повтор seq не даёт второй показ)" % (seq, len(starts), len(ends))))
            continue
        st = starts[0]
        missing = [k for k in COMBAT_START_NEED if k not in st]
        if missing:
            errors.append(("C1", "seq %s: в start нет полей %s" % (seq, missing)))
            continue
        if rows[0] is not st:
            errors.append(("C3", "seq %s: этап до start" % seq))
        summary["combat_sets"] += 1
        last_t, last_rank = None, -1
        for r in rows:
            if last_t is not None and r["_t"] < last_t:
                errors.append(("C3", "строка %d: время этапа %d < %d" % (r["_n"], r["_t"], last_t)))
            last_t = r["_t"]
            if r["stage"] == "skip":
                continue
            rank = COMBAT_RANK[r["stage"]]
            if rank < last_rank:
                errors.append(("C3", "строка %d: этап %s после этапа ранга %d" % (r["_n"], r["stage"], last_rank)))
            last_rank = max(last_rank, rank)
        if not ends:
            errors.append(("C2", "seq %s: постановка без end" % seq))
            continue
        end = ends[0]
        if end.get("skipped") == "1":
            summary["combat_skipped"] += 1
        if end.get("cut", "0") != "0":
            summary["combat_cut"] += 1
            continue
        stages = {}
        for r in rows:
            stages.setdefault(r["stage"], []).append(r)
        one = lambda name: (stages.get(name) or [None])[0]
        speed = float(st["speed"])
        scale = (lambda ms: 0 if speed <= 0 else int(round(ms * speed)))
        text, n_lines = st["text"] == "1", int(st["lines"])
        damage, lethal, shown = int(st["damage"]), st["lethal"] == "1", st["shown"] == "1"
        present = damage > 0 and not shown
        # C4: удержания и стыки
        read = one("read")
        if text != (read is not None):
            errors.append(("C4", "seq %s: удержание чтения %s при text=%s" % (seq, "есть" if read else "нет", st["text"])))
        read_ms = int(read["ms"]) if read else 0
        if read and not (read_ms == COMBAT_MS["read"] or (read.get("skipped") == "1" and 0 <= read_ms <= COMBAT_MS["read"])):
            errors.append(("C4", "seq %s: чтение %d мс ≠ %d" % (seq, read_ms, COMBAT_MS["read"])))
        effects = stages.get("effect", [])
        if len(effects) != n_lines:
            errors.append(("C4", "seq %s: строк эффекта %d ≠ lines=%d" % (seq, len(effects), n_lines)))
        step = scale(COMBAT_MS["effect_highlight"]) + COMBAT_MS["effect_step"] - COMBAT_MS["effect_highlight"]
        eff_ms = 0
        for e in effects:
            ms = int(e["ms"])
            eff_ms += ms
            if not (ms == step or (e.get("skipped") == "1" and 0 <= ms <= step)):
                errors.append(("C4", "строка %d: строка эффекта %d мс ≠ %d" % (e["_n"], ms, step)))
        slam, pause, lunge, contact = one("slam"), one("pause"), one("lunge"), one("contact")
        if not (slam and pause and lunge and contact):
            errors.append(("C4", "seq %s: нет slam/pause/lunge/contact" % seq))
            continue
        if slam["_t"] != st["_t"] + int(st["flip"]) + read_ms + eff_ms:
            errors.append(("C4", "seq %s: слэм t=%d ≠ раскрытие + переворот + удержания %d" % (
                seq, slam["_t"], st["_t"] + int(st["flip"]) + read_ms + eff_ms)))
        d10 = done.get(("CUE-010", "scene", seq))
        if d10 is not None:
            hold = int(d10.get("hold", "0") or 0)
            if hold != read_ms + eff_ms:
                errors.append(("C4", "seq %s: hold CUE-010 %d ≠ удержания %d" % (seq, hold, read_ms + eff_ms)))
            if pause["_t"] - int(pause["ms"]) != int(d10["t"]):
                errors.append(("C4", "seq %s: пауза «счёт» не от конца слэма (CUE-010 done t=%s)" % (seq, d10["t"])))
        pause_ms = int(pause["ms"])
        if not (pause_ms == COMBAT_MS["pause"] or (pause.get("skipped") == "1" and 0 <= pause_ms <= COMBAT_MS["pause"])):
            errors.append(("C4", "seq %s: пауза «счёт» %d мс ≠ %d" % (seq, pause_ms, COMBAT_MS["pause"])))
        if lunge["_t"] != pause["_t"]:
            errors.append(("C4", "seq %s: выпад не в конце паузы" % seq))
        # AN-24 (ВР-06): доворот к цели — face необязателен (Cut / догон / скорость «Нет» его не играют),
        # не больше одного на seq, всегда до выпада; без пропуска паузы интервал face -> lunge 120 ±42 мс
        faces = stages.get("face", [])
        if len(faces) > 1:
            errors.append(("C4", "seq %s: доворотов face %d > 1" % (seq, len(faces))))
        for fc in faces:
            if fc["_t"] > lunge["_t"]:
                errors.append(("C4", "строка %d: face после выпада" % fc["_n"]))
            elif pause.get("skipped") != "1":
                gap = lunge["_t"] - fc["_t"]
                if not (COMBAT_MS["face"] - 42 <= gap <= COMBAT_MS["face"] + 42):
                    errors.append(("C4", "seq %s: face за %d мс до выпада, ждём %d ±42" % (
                        seq, gap, COMBAT_MS["face"])))
        # DE-025 (SD-49): play rate LungeAttack = 1 / скорость, при «Нет» клипа нет (0); поле rate= — с DE-025
        if "rate" in lunge:
            want_rate = 0.0 if speed <= 0 else 1.0 / speed
            if abs(float(lunge["rate"]) - want_rate) > 0.006:
                errors.append(("C4", "seq %s: play rate выпада %s ≠ 1/скорость %.2f" % (seq, lunge["rate"], want_rate)))
        if contact["_t"] != lunge["_t"] + int(st["contact"]) or contact.get("offset") != st["contact"]:
            errors.append(("C4", "seq %s: контакт t=%d ≠ выпад + %s" % (seq, contact["_t"], st["contact"])))
        # C5: от кадра контакта
        ct = contact["_t"]
        hit, minus, hp, fall = one("hit"), one("minus"), one("hp"), one("fall")
        if (st["outcome"] == "win") != (damage > 0):
            errors.append(("C5", "seq %s: outcome=%s при damage=%d" % (seq, st["outcome"], damage)))
        if present:
            tint = COMBAT_MS["tint_lethal"] if lethal else COMBAT_MS["tint"]
            if not hit or hit["_t"] != ct or int(hit.get("tint", -1)) != tint:
                errors.append(("C5", "seq %s: HitReact и заливка %d мс не в кадре контакта" % (seq, tint)))
            if not minus or minus["_t"] - ct != COMBAT_MS["minus"]:
                errors.append(("C5", "seq %s: «−N» не через %d мс после контакта" % (seq, COMBAT_MS["minus"])))
            # F-04 / DE-025: «−N» живёт 900 × скорость («Нет» — как «Быстро», 450)
            want_life = int(round(COMBAT_MS["minus_life"] * (speed if speed > 0 else 0.5)))
            if minus and "life" in minus and int(minus["life"]) != want_life:
                errors.append(("C5", "seq %s: «−N» живёт %s мс ≠ %d" % (seq, minus["life"], want_life)))
            if not hp or hp["_t"] - ct != COMBAT_MS["hp"]:
                errors.append(("C5", "seq %s: HP не через %d мс после контакта" % (seq, COMBAT_MS["hp"])))
            if lethal and (not fall or fall["_t"] - ct != COMBAT_MS["fall"]):
                errors.append(("C5", "seq %s: падение не через %d мс после контакта" % (seq, COMBAT_MS["fall"])))
            if not lethal and fall:
                errors.append(("C5", "seq %s: падение при нелетальном ударе" % seq))
            d11 = fx.get(("CUE-011", st["target"], seq))
            if d11 is None or d11["t"] != ct:
                errors.append(("C5", "seq %s: CUE-011 не из кадра контакта" % seq))
            elif d11.get("end") is not None and d11["end"] > end["_t"]:
                errors.append(("C5", "seq %s: CUE-011 кончился после конца постановки" % seq))
        elif hit or minus or hp or fall:
            errors.append(("C5", "seq %s: удар/«−N»/HP без показанного урона (damage=%d shown=%s)" % (seq, damage, st["shown"])))
        tail = int(contact.get("window", "0"))
        if present:
            tail = max(tail, COMBAT_MS["hp"], COMBAT_MS["fall"] if lethal else 0)
        if end["_t"] - ct != tail:
            errors.append(("C5", "seq %s: конец через %d мс после контакта ≠ %d" % (seq, end["_t"] - ct, tail)))
        # C6: итог шкалы F-01
        total = scale(COMBAT_MS["declare"]) + end["_t"] - st["_t"]
        if int(end.get("total", "-1")) != total:
            errors.append(("C6", "seq %s: total=%s ≠ %d" % (seq, end.get("total"), total)))
        summary["combat_totals"].append(total)
    return errors, summary


def check_combat_log(lines):
    """Гейт C8 (R-02, CUE-DISPATCHER.md §5–§6): клиент берёт строки эффекта боя из журнала сервера
    `metadata.lastCombat` и пишет `COMBAT-LOG seq=<закрывший снимок> … lines=<l> src=<log|none|other>` перед
    постановкой. C8: формат и поля; без своей записи (src≠log) строк 0; `lines` постановки того же seq равно
    `lines` журнала; строка эффекта бывает только при тексте эффекта (lines>0 → text=1); если клиент пишет
    COMBAT-LOG (версия R-02), он пишет его перед каждой постановкой. Сводка: `combat_logs`, `combat_logs_own`,
    `combat_effect_lines` (сумма `lines` завершённых постановок — для --min-effect-lines, C9)."""
    errors = []
    logs = {}
    any_log = False
    summary = {"combat_logs": 0, "combat_logs_own": 0, "combat_effect_lines": 0}
    starts = []
    ends = {}
    for n, raw in enumerate(lines, 1):
        m = COMBAT_LOG_RE.search(raw.rstrip("\r\n"))
        if m:
            any_log = True
            f = _fields(m.group(1), 1)
            missing = [k for k in COMBAT_LOG_NEED if k not in f]
            if missing or f.get("src") not in COMBAT_LOG_SRC or _int_or_none(f.get("lines")) is None:
                errors.append(("C8", "строка %d: COMBAT-LOG без полей %s или src=%s" % (n, missing, f.get("src"))))
                continue
            summary["combat_logs"] += 1
            if f["src"] == "log":
                summary["combat_logs_own"] += 1
            elif int(f["lines"]) != 0:
                errors.append(("C8", "строка %d: строк эффекта %s без своей записи боя (src=%s)" % (n, f["lines"], f["src"])))
            logs[f["seq"]] = f
            continue
        c = parse_combat(raw)
        if c is None:
            continue
        if c.get("stage") == "start":
            starts.append((n, c, logs.get(c.get("seq"))))
        elif c.get("stage") == "end":
            ends[c.get("seq")] = c
    for n, st, log in starts:
        seq, n_lines = st.get("seq"), _int_or_none(st.get("lines"))
        if n_lines is None:
            continue
        if n_lines > 0 and st.get("text") != "1":
            errors.append(("C8", "строка %d: seq %s: строк эффекта %d при text=%s" % (n, seq, n_lines, st.get("text"))))
        if log is None:
            if any_log:
                errors.append(("C8", "строка %d: seq %s: постановка без COMBAT-LOG" % (n, seq)))
        elif int(log["lines"]) != n_lines:
            errors.append(("C8", "строка %d: seq %s: lines=%d ≠ журнал боя lines=%s" % (n, seq, n_lines, log["lines"])))
        end = ends.get(seq)
        if end is not None and end.get("cut", "0") == "0":
            summary["combat_effect_lines"] += n_lines
    return errors, summary


def check_catchup(lines):
    """Гейт C10 (R-03, CUE-DISPATCHER.md §3.1, §5–§6): постановка боя, отстающая от применённого состояния, догоняет
    его. `CATCHUP config queued=<K> lagMs=<T>`; `CATCHUP seq=<постановка> latest=<применённый> queued=<n> lag=<мс>
    t=<ms> action=<hurry|cut> reason=<lag|combat|queue> applied=<0|1>`. C10: формат; `queued` = latest − seq;
    причина и действие согласованы (lag/combat → hurry, queue → cut); при известном конфиге queue — только при
    queued > K, lag — только при lag > T; на seq не больше одного hurry и одного cut; hurry с applied=1 — это
    `stage=skip t=<t> src=catchup` той же постановки, cut с applied=1 — её `stage=end t=<t> … cut=catchup`; и обратно,
    каждый такой skip и end — от строки CATCHUP. Сводка: `catchup_hurry`, `catchup_cut` (с applied=1)."""
    errors = []
    config = None
    decisions = []
    skips = {}
    cut_ends = {}
    summary = {"catchup_hurry": 0, "catchup_cut": 0}
    for n, raw in enumerate(lines, 1):
        m = CATCHUP_RE.search(raw.rstrip("\r\n"))
        if m:
            text = m.group(1)
            if text.startswith("CATCHUP config"):
                f = _fields(text, 2)
                k, t = _int_or_none(f.get("queued")), _int_or_none(f.get("lagMs"))
                if k is None or t is None or k < 0 or t < 0:
                    errors.append(("C10", "строка %d: CATCHUP config без queued/lagMs" % n))
                else:
                    config = (k, t)
                continue
            f = _fields(text, 1)
            missing = [k for k in CATCHUP_NEED if k not in f]
            nums = {k: _int_or_none(f.get(k)) for k in ("seq", "latest", "queued", "lag", "t")}
            if (missing or None in nums.values() or f.get("action") not in ("hurry", "cut")
                    or f.get("reason") not in CATCHUP_RULES or f.get("applied") not in ("0", "1")):
                errors.append(("C10", "строка %d: CATCHUP без полей %s или с неизвестным значением" % (n, missing)))
                continue
            f["_n"], f["_nums"] = n, nums
            decisions.append(f)
            continue
        c = parse_combat(raw)
        if c is None:
            continue
        if c.get("stage") == "skip" and c.get("src") == "catchup":
            skips.setdefault((c.get("seq"), c.get("t")), n)
        elif c.get("stage") == "end" and c.get("cut") == "catchup":
            cut_ends.setdefault((c.get("seq"), c.get("t")), n)
    seen = set()
    matched_skips, matched_ends = set(), set()
    for f in decisions:
        n, v = f["_n"], f["_nums"]
        if v["queued"] != v["latest"] - v["seq"] or v["queued"] < 1:
            errors.append(("C10", "строка %d: queued=%d ≠ latest − seq = %d" % (n, v["queued"], v["latest"] - v["seq"])))
        if CATCHUP_RULES[f["reason"]] != f["action"]:
            errors.append(("C10", "строка %d: reason=%s при action=%s" % (n, f["reason"], f["action"])))
        if config is not None:
            k, t = config
            if f["reason"] == "queue" and not (k > 0 and v["queued"] > k):
                errors.append(("C10", "строка %d: cut по очереди при queued=%d, K=%d" % (n, v["queued"], k)))
            if f["reason"] == "lag" and not (t > 0 and v["lag"] > t):
                errors.append(("C10", "строка %d: hurry по отставанию при lag=%d, T=%d" % (n, v["lag"], t)))
        once = (f["seq"], f["action"])
        if once in seen:
            errors.append(("C10", "строка %d: второй %s у постановки seq %s" % (n, f["action"], f["seq"])))
        seen.add(once)
        key = (f["seq"], f["t"])
        if f["applied"] == "1":
            if f["action"] == "hurry":
                summary["catchup_hurry"] += 1
                if key not in skips:
                    errors.append(("C10", "строка %d: hurry без `stage=skip t=%s src=catchup` seq %s" % (n, f["t"], f["seq"])))
                matched_skips.add(key)
            else:
                summary["catchup_cut"] += 1
                if key not in cut_ends:
                    errors.append(("C10", "строка %d: cut без `stage=end t=%s … cut=catchup` seq %s" % (n, f["t"], f["seq"])))
                matched_ends.add(key)
    for key, n in sorted(skips.items(), key=lambda x: x[1]):
        if key not in matched_skips:
            errors.append(("C10", "строка %d: skip src=catchup без строки CATCHUP hurry (seq %s)" % (n, key[0])))
    for key, n in sorted(cut_ends.items(), key=lambda x: x[1]):
        if key not in matched_ends:
            errors.append(("C10", "строка %d: cut=catchup без строки CATCHUP cut (seq %s)" % (n, key[0])))
    return errors, summary
