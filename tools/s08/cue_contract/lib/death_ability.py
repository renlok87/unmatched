"""Ability staging (FX-30) and death / result screen trace gates (DE-019)."""
from __future__ import annotations

from .constants import (
    ABILITY_MS,
    ABILITY_RE,
    ABILITY_STAGES,
    ABILITY_START_NEED,
    DEATH_FALL_NEED,
    DEATH_MS,
    DEATH_RE,
    DEATH_STAGES,
    HIT_DUE_RE,
    RESULT_NEED,
    RESULT_SCREEN_RE,
    _fields,
    _hitch_corrected,
    _hitch_windows,
    _int_or_none,
    parse_combat,
)


def check_ability(lines, cue_starts=()):
    """A1 (VS-6 F3 FX-30, ВР-FX11): постановка взгляда Medusa `CUE ability …` — одна на seq, этапы start → contact →
    minus → hp → [fall] → end; contact = start + 454 (reduced motion + 100), «−N» +60, HP +80, падение +450 тогда и только
    тогда, когда lethal=1 (±17 мс); CUE-014 героя (subject=fighter) показан в кадр start, CUE-011 цели — в кадр контакта;
    конец не раньше HP (и падения). Прерванная (cut≠0) — только порядок. A2 — постановок меньше --min-ability."""
    errors = []
    by_seq, order = {}, []
    for n, raw in enumerate(lines, 1):
        m = ABILITY_RE.search(raw)
        if not m:
            continue
        f = _fields(m.group(1), 2)
        stage, t = f.get("stage"), _int_or_none(f.get("t"))
        if f.get("seq") is None or stage not in ABILITY_STAGES or t is None:
            errors.append(("A1", "строка %d: CUE ability без seq/stage/t или этап %s" % (n, stage)))
            continue
        f["_n"], f["_t"] = n, t
        if f["seq"] not in by_seq:
            by_seq[f["seq"]] = []
            order.append(f["seq"])
        by_seq[f["seq"]].append(f)
    shows = {}
    for inst in cue_starts:
        shows.setdefault(inst["key"], inst)
    hit_due = {}  # (subject, seq) -> (t, due) of the CUE-011 hit sound (ВР-VS6-49)
    for raw in lines:
        m = HIT_DUE_RE.search(raw)
        if m:
            hit_due.setdefault((m.group("subject"), m.group("seq")), (int(m.group("t")), int(m.group("due"))))
    tol = ABILITY_MS["tolerance"]
    summary = {"ability_sets": 0, "ability_cut": 0}
    for seq in order:
        rows = by_seq[seq]
        st = [r for r in rows if r["stage"] == "start"]
        ends = [r for r in rows if r["stage"] == "end"]
        if len(st) != 1 or len(ends) != 1:
            errors.append(("A1", "seq %s: постановок взгляда %d, концов %d" % (seq, len(st), len(ends))))
            continue
        st, end = st[0], ends[0]
        missing = [k for k in ABILITY_START_NEED if k not in st]
        if missing:
            errors.append(("A1", "seq %s: в start нет полей %s" % (seq, missing)))
            continue
        rank = -1
        for r in rows:
            k = ABILITY_STAGES.index(r["stage"])
            if k < rank or r["_t"] < st["_t"]:
                errors.append(("A1", "строка %d: этап %s не по порядку" % (r["_n"], r["stage"])))
            rank = max(rank, k)
        summary["ability_sets"] += 1
        if end.get("cut", "0") != "0":
            summary["ability_cut"] += 1
            continue
        one = {r["stage"]: r for r in rows}
        reduced, lethal = st["reduced"] == "1", st["lethal"] == "1"
        c = one.get("contact")
        want_c = st["_t"] + (ABILITY_MS["contact_reduced"] if reduced else ABILITY_MS["contact"])
        if not c or abs(c["_t"] - want_c) > tol:
            errors.append(("A1", "seq %s: контакт t=%s ≠ start + %d" % (seq, c and c["_t"], want_c - st["_t"])))
            continue
        for name in ("minus", "hp"):
            r = one.get(name)
            if not r or abs(r["_t"] - c["_t"] - ABILITY_MS[name]) > tol:
                errors.append(("A1", "seq %s: %s не через %d мс после контакта" % (seq, name, ABILITY_MS[name])))
        fall = one.get("fall")
        if lethal != (fall is not None) or (fall and abs(fall["_t"] - c["_t"] - ABILITY_MS["fall"]) > tol):
            errors.append(("A1", "seq %s: падение %s при lethal=%s" % (seq, fall and fall["_t"], st["lethal"])))
        if end["_t"] < c["_t"] + ABILITY_MS["hp"] or (lethal and end["_t"] < c["_t"] + ABILITY_MS["fall"]):
            errors.append(("A1", "seq %s: конец t=%d раньше HP / падения" % (seq, end["_t"])))
        s14 = shows.get(("CUE-014", st["fighter"], seq))
        if s14 is None or s14["t"] != st["_t"]:
            errors.append(("A1", "seq %s: CUE-014 героя %s не в кадр start" % (seq, st["fighter"])))
        if int(st["damage"]) > 0:
            s11 = shows.get(("CUE-011", st["target"], seq))
            # VS-6 Frames (ВР-VS6-49): the stage line carries the due time of the contact, the CUE line the frame that
            # showed it - a live client presents in the first tick at or after the due (30 FPS: up to a frame; a
            # HighResShot capture hitch: longer). The contact frame is proven by the hit sound of that CUE-011 being
            # dispatched for the contact (due = contact t) in the same tick (t = the CUE line's t).
            due_ok = s11 is not None and s11["t"] >= c["_t"] and \
                hit_due.get((st["target"], seq)) == (s11["t"], c["_t"])
            if s11 is None or (s11["t"] != c["_t"] and not due_ok):
                errors.append(("A1", "seq %s: CUE-011 цели %s не в кадр контакта" % (seq, st["target"])))
    return errors, summary


def check_death(lines):
    """Гейт смерти `CUE death …` и экрана результата `RESULT screen …` (DE-019, CUE-DISPATCHER.md §6): DS1 формат;
    DS2 одна смерть на (seq, боец) и все её этапы; DS3 этапы F-09 от падения (метка +650 = контакт + 1100,
    растворение = падение + оседание + неподвижно, исчезновение = + растворение; v2-фигура: оседание 875, неподвижно
    300 у героя и 0 у помощника, растворение 500 / 400 или 0 со style=none); DS4 падение постановки (`staged=1`) —
    в кадр этапа `fall` её `CUE combat` (≤ 100 мс); DS5 экран результата не раньше исчезновения героя + 1000 мс
    (без смерти героя — сразу после GAME_OVER), due по правилу, показ не позже due + 100 мс."""
    errors = []
    deaths = {}
    order = []
    screens = []
    combat_fall = {}
    combat_contact = {}
    hitches = _hitch_windows(lines)
    for n, raw in enumerate(lines, 1):
        line = raw.rstrip("\r\n")
        cf = parse_combat(line)
        if cf is not None and cf.get("stage") in ("fall", "contact"):
            t = _int_or_none(cf.get("t"))
            if t is not None and cf.get("stage") == "fall":
                combat_fall[(cf.get("seq"), cf.get("target"))] = t
            elif t is not None:
                combat_contact[cf.get("seq")] = t
            continue
        m = DEATH_RE.search(line)
        if m:
            f = _fields(m.group(1), 2)
            seq, stage, fighter = f.get("seq"), f.get("stage"), f.get("fighter")
            t = _int_or_none(f.get("t"))
            if seq is None or stage not in DEATH_STAGES or t is None or not fighter:
                errors.append(("DS1", "строка %d: CUE death без seq/stage/t/fighter или неизвестный этап %s" % (n, stage)))
                continue
            f["_n"], f["_t"] = n, t
            key = (seq, fighter)
            if key not in deaths:
                deaths[key] = []
                order.append(key)
            deaths[key].append(f)
            continue
        m = RESULT_SCREEN_RE.search(line)
        if m:
            f = _fields(m.group(1), 2)
            missing = [k for k in RESULT_NEED if k not in f]
            if missing:
                errors.append(("DS1", "строка %d: RESULT screen без полей %s" % (n, missing)))
                continue
            f["_n"] = n
            screens.append(f)
    summary = {"death_sets": 0, "death_heroes": 0, "result_screens": len(screens), "hit_to_screen": []}
    hero_gone = []  # (fall_t, gone_t, seq)
    for key in order:
        rows = deaths[key]
        seq, fighter = key
        falls = [r for r in rows if r["stage"] == "fall"]
        if len(falls) != 1:
            errors.append(("DS2", "%s/%s: падений %d (одна смерть на бойца)" % (seq, fighter, len(falls))))
            continue
        fall = falls[0]
        missing = [k for k in DEATH_FALL_NEED if k not in fall]
        if missing:
            errors.append(("DS1", "%s/%s: в fall нет полей %s" % (seq, fighter, missing)))
            continue
        if rows[0] is not fall:
            errors.append(("DS2", "%s/%s: этап до fall" % (seq, fighter)))
        by = {}
        for r in rows:
            by.setdefault(r["stage"], []).append(r)
        if any(len(v) > 1 for v in by.values()):
            errors.append(("DS2", "%s/%s: этап повторён" % (seq, fighter)))
        if "mark" not in by or "gone" not in by:
            errors.append(("DS2", "%s/%s: нет mark или gone" % (seq, fighter)))
            continue
        summary["death_sets"] += 1
        ft = fall["_t"]
        hero = fall["hero"] == "1"
        settle, still, dissolve = int(fall["settle"]), int(fall["still"]), int(fall["dissolve"])
        gone_t = ft + settle + still + dissolve
        if int(fall["gone"]) != gone_t:
            errors.append(("DS3", "%s/%s: gone=%s ≠ падение + %d" % (seq, fighter, fall["gone"], settle + still + dissolve)))
        mark = by["mark"][0]
        if mark["_t"] - ft != DEATH_MS["mark"] - DEATH_MS["fall"]:
            errors.append(("DS3", "%s/%s: метка через %d мс после падения ≠ %d" % (
                seq, fighter, mark["_t"] - ft, DEATH_MS["mark"] - DEATH_MS["fall"])))
        if by["gone"][0]["_t"] != gone_t:
            errors.append(("DS3", "%s/%s: исчезновение t=%d ≠ %d" % (seq, fighter, by["gone"][0]["_t"], gone_t)))
        if (dissolve > 0) != ("dissolve" in by):
            errors.append(("DS3", "%s/%s: строка dissolve %s при dissolve=%d" % (
                seq, fighter, "есть" if "dissolve" in by else "нет", dissolve)))
        elif dissolve > 0 and by["dissolve"][0]["_t"] != ft + settle + still:
            errors.append(("DS3", "%s/%s: растворение не после оседания и неподвижности" % (seq, fighter)))
        if (dissolve == 0) != (fall["style"] == "none"):
            errors.append(("DS3", "%s/%s: style=%s при dissolve=%d" % (seq, fighter, fall["style"], dissolve)))
        if settle > 0:  # v2-фигура с клипом DeathSettle: таблица F-09
            want_still = DEATH_MS["still_hero"] if hero else DEATH_MS["still_sidekick"]
            want_dissolve = DEATH_MS["dissolve_hero"] if hero else DEATH_MS["dissolve_sidekick"]
            if settle != DEATH_MS["settle"] or still != want_still or dissolve not in (0, want_dissolve):
                errors.append(("DS3", "%s/%s: план %d/%d/%d ≠ F-09 %d/%d/%d (%s)" % (
                    seq, fighter, settle, still, dissolve, DEATH_MS["settle"], want_still, want_dissolve,
                    "герой" if hero else "помощник")))
        if fall["staged"] == "1":
            cft = combat_fall.get((seq, fighter))
            if cft is None:
                errors.append(("DS4", "%s/%s: staged=1 без этапа fall постановки" % (seq, fighter)))
            elif not 0 <= ft - cft <= DEATH_MS["frame_tolerance"]:
                # VC Frames (ВР-VC-33): a capture stall `SHOT hitch` between the staging's fall and the death's fall
                # frame is subtracted (less one 17 мс frame), counted as ds4_hitch
                c = _hitch_corrected(hitches, cft, ft) if hitches and ft > cft else None
                if c is not None and 0 <= c <= DEATH_MS["frame_tolerance"]:
                    summary["ds4_hitch"] = summary.get("ds4_hitch", 0) + 1
                else:
                    errors.append(("DS4", "%s/%s: падение через %d мс после этапа fall постановки" % (seq, fighter, ft - cft)))
        if hero:
            summary["death_heroes"] += 1
            hero_gone.append((ft, gone_t, seq, fall["staged"] == "1"))
    prev_screen_t = None
    for sc in screens:
        t, due, go = int(sc["t"]), int(sc["due"]), int(sc["gameOver"])
        lo = prev_screen_t if prev_screen_t is not None else -1
        own = [h for h in hero_gone if lo < h[0] <= t]
        if own:
            gone = max(h[1] for h in own)
            want = min(max(go, gone + DEATH_MS["result_after_gone"]), go + DEATH_MS["max_wait"])
            if sc["heroGone"] != str(gone):
                errors.append(("DS5", "строка %d: heroGone=%s ≠ исчезновение героя %d" % (sc["_n"], sc["heroGone"], gone)))
            last = max(own, key=lambda h: h[1])
            if last[3] and last[2] in combat_contact:
                summary["hit_to_screen"].append(t - combat_contact[last[2]])
        else:
            want = go
        # Ревью IMPL 2026-10-05 (хвост DE-019): смерть вне постановки (staged=0) при ещё играющей постановке
        # предыдущего seq — экран ждёт её конца; клиент пишет `staging=<ms>` только тогда, когда это сдвинуло due.
        staging = int(sc["staging"]) if "staging" in sc else None
        if staging is not None:
            if staging <= want:
                errors.append(("DS5", "строка %d: staging=%d не позже due %d — токен лишний" % (sc["_n"], staging, want)))
            want = min(staging, go + DEATH_MS["max_wait"])
        if due != want:
            errors.append(("DS5", "строка %d: due=%d ≠ %d (GAME_OVER %d, исчезновение героя + %d%s)" % (
                sc["_n"], due, want, go, DEATH_MS["result_after_gone"],
                "" if staging is None else ", постановка до %d" % staging)))
        if not 0 <= t - due <= DEATH_MS["frame_tolerance"]:
            errors.append(("DS5", "строка %d: экран t=%d не в кадр due=%d" % (sc["_n"], t, due)))
        if int(sc["wait"]) != t - go:
            errors.append(("DS5", "строка %d: wait=%s ≠ t − gameOver" % (sc["_n"], sc["wait"])))
        prev_screen_t = t
    return errors, summary
