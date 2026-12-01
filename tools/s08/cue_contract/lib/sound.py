"""Sound sync-point and audio bus trace gates (DE-032 / AU1–AU9)."""
from __future__ import annotations

from .constants import (
    AUDIO_BUSES,
    AUDIO_NEED,
    AUDIO_RE,
    HUD_TURN_RE,
    RESULT_SCREEN_RE,
    SHOT_CAPTURED_RE,
    SOUND_CLOCK_RE,
    SOUND_MS,
    SOUND_NEED,
    SOUND_POINTS,
    SOUND_RE,
    SOUND_RESULTS,
    _fields,
    _gain,
    _hitch_corrected,
    _hitch_windows,
    _int_or_none,
    _shot_stall,
    parse_combat,
    rows_by_id,
)


def check_sound(lines, table):
    """Гейт звука точек синхронизации `CUE sound …` и громкостей `CUE audio …` (DE-032, CUE-DISPATCHER.md §3.2, §6):
    AU1 формат (точка, id точки, класс по таблице); AU2 звук в кадре события: dt = t − event_t, |dt| ≤ 17 мс;
    AU3 перезвон только на свой ход (turn=opp — silent reason=opponent) и сверка с `HUD-TURN` (не initial);
    AU4 звук и результат согласованы (fallback ⇔ sound=missing, played ⇔ имя ассета, silent/throttled ⇔ none);
    AU5 удар: один на (seq, цель), due = кадр контакта `CUE combat stage=contact` своего seq, t − due ∈ [0, 100];
    AU6 шаг: один звук на ребро (edge=k/n, все k при отсутствии drop) или один edge=snap, t − due ∈ [0, 100];
    AU7 стинг результата: один на каждый `RESULT screen`, event_t = t экрана;
    AU8 громкости: строка `CUE audio` до первого звука, gain_* по формуле, gain звука = gain его класса
    (AU-S4: общая × шина класса music/sfx/ui/vo из `CUE audio`; без полей шин — 100 %);
    точка cue (AU-S4) — CUE-005/006/008/009/010/012/013/014/017/018; удары одного кадра: один звук, остальные
    `silent reason=grouped`
    (Ambience — gain_ambience, иначе gain_master), silent reason=muted ⇔ gain 0;
    AU9 частота: throttled только внутри retrigger_ms прошлого звука этого CUE, иначе звук играет.
    Опоздание AU5/AU6 больше допуска в первом кадре после снимка доказательств (`SHOT captured`) — не ошибка,
    а счётчик `sound_late_shot` (_shot_stall). VC C4 (ВР-VC-21): если трасса несёт `SHOT hitch` (клиент отмечает
    остановку кадра съёмки на игровых часах), допуск сверяется с t − due за вычетом остановки (_hitch_corrected,
    счётчик `sound_late_hitch`), а старое окно _shot_stall не применяется; прогон без съёмки — правило без изменений.
    В трассе без `CUE audio` и `CUE sound` (клиент без DE-032) сверки AU3/AU7 с `HUD-TURN` и экраном не делаются."""
    rows = rows_by_id(table)
    errors = []
    gains = None
    contact = {}
    screens = []
    hud_turns = []
    dropped = set()  # (seq, fighter|"*")
    hits = {}
    steps = {}  # (seq, subject) -> {"n": n, "edges": [k], "snap": count, "line": n}
    results = []
    turn_sounds = []
    last_sound = {}  # id -> t прошлого звука (played/fallback)
    summary = {"sounds": 0, "sound_points": {p: 0 for p in SOUND_POINTS}, "sound_fallback": 0, "sound_played": 0,
               "sound_silent": 0, "sound_throttled": 0, "audio_lines": 0, "sound_dt_max": 0, "sound_late_shot": 0}
    shot_windows = []  # (t до снимка, t первой и второй строки со временем после снимка)
    hitches = _hitch_windows(lines)
    summary["sound_late_hitch"] = 0

    def late_ok(due, t):
        """True - the late sound is excused by a capture (counted); False - AU5 / AU6."""
        if hitches:
            c = _hitch_corrected(hitches, due, t)
            if c is not None and 0 <= c <= SOUND_MS["frame_tolerance"]:
                summary["sound_late_hitch"] += 1
                return True
            return False
        if _shot_stall(shot_windows, due, t):
            summary["sound_late_shot"] += 1
            return True
        return False

    clock_t = None
    shot_from = None
    shot_first = None
    for n, raw in enumerate(lines, 1):
        line = raw.rstrip("\r\n")
        if SHOT_CAPTURED_RE.search(line):
            if clock_t is not None and shot_from is None:
                shot_from = clock_t
            continue
        mc = SOUND_CLOCK_RE.search(line)
        if mc:
            clock_t = int(mc.group(1))
            # AU-S6: the late-shot queue of run I writes the lines of the shot's own frame AFTER the capture, and the
            # stall then shows in the frame after it - the window covers the first two clock values after the shot
            if shot_from is not None:
                if shot_first is None:
                    shot_first = clock_t
                    shot_windows.append((shot_from, clock_t))
                elif clock_t > shot_first:
                    # the frame right after the shot's own frame, only when it follows as a capture stall (≤ 1 s)
                    if clock_t - shot_first <= 1000:
                        shot_windows.append((shot_first, clock_t))
                    shot_from = shot_first = None
        cf = parse_combat(line)
        if cf is not None:
            t = _int_or_none(cf.get("t"))
            if cf.get("stage") == "contact" and t is not None:
                contact[cf.get("seq")] = t
            continue
        m = RESULT_SCREEN_RE.search(line)
        if m:
            f = _fields(m.group(1), 2)
            t = _int_or_none(f.get("t"))
            if t is not None:
                screens.append({"t": t, "seq": f.get("seq"), "_n": n})
            continue
        m = HUD_TURN_RE.search(line)
        if m:
            f = _fields(m.group(1), 1)
            if f.get("initial") == "0" and f.get("turn") in ("own", "opp"):
                hud_turns.append((f.get("seq"), f.get("turn"), n))
            continue
        m = AUDIO_RE.search(line)
        if m:
            f = _fields(m.group(1), 2)
            summary["audio_lines"] += 1
            missing = [k for k in AUDIO_NEED if k not in f]
            nums = {k: _int_or_none(f.get(k)) for k in ("master", "master_mute", "ambience", "ambience_mute")}
            if missing or any(v is None for v in nums.values()) or f.get("applied") not in ("start", "change"):
                errors.append(("AU1", "строка %d: CUE audio без полей %s или неверное значение" % (n, missing)))
                continue
            g_master = 0.0 if nums["master_mute"] else max(0, min(100, nums["master"])) / 100.0
            g_amb = g_master * (0.0 if nums["ambience_mute"] else max(0, min(100, nums["ambience"])) / 100.0)
            got_m, got_a = _gain(f["gain_master"]), _gain(f["gain_ambience"])
            if got_m is None or got_a is None or abs(got_m - g_master) > 0.006 or abs(got_a - g_amb) > 0.006:
                errors.append(("AU8", "строка %d: gain_master/gain_ambience %s/%s ≠ %.2f/%.2f" % (
                    n, f["gain_master"], f["gain_ambience"], g_master, g_amb)))
            gains = {"master": g_master, "ambience": g_amb}
            for cls, key in AUDIO_BUSES.items():
                bus = _int_or_none(f.get(key))
                gains[cls] = g_master * (max(0, min(100, bus)) / 100.0 if bus is not None else 1.0)
            continue
        m = SOUND_RE.search(line)
        if not m:
            continue
        words = m.group(1).split()
        if len(words) > 2 and words[2] == "drop":
            f = _fields(m.group(1), 3)
            if f.get("point") != "step" or f.get("seq") is None or f.get("reason") not in ("skip", "replace"):
                errors.append(("AU1", "строка %d: CUE sound drop без point=step/seq/reason" % n))
                continue
            dropped.add((f["seq"], f.get("fighter", "*")))
            continue
        f = _fields(m.group(1), 2)
        missing = [k for k in SOUND_NEED if k not in f]
        t, ev, dt = _int_or_none(f.get("t")), _int_or_none(f.get("event_t")), _int_or_none(f.get("dt"))
        point, cid, res = f.get("point"), f.get("id"), f.get("result")
        if (missing or None in (t, ev, dt) or point not in SOUND_POINTS or cid not in SOUND_POINTS[point]
                or res not in SOUND_RESULTS or _gain(f.get("gain")) is None):
            errors.append(("AU1", "строка %d: CUE sound без полей %s или неверное значение" % (n, missing)))
            continue
        row_sfx = (rows.get(cid) or {}).get("sfx") or {}
        if row_sfx.get("sound_class") and f["class"] != row_sfx["sound_class"]:
            errors.append(("AU1", "строка %d: класс %s ≠ %s в таблице" % (n, f["class"], row_sfx["sound_class"])))
        summary["sounds"] += 1
        summary["sound_points"][point] += 1
        summary["sound_" + res] += 1
        # AU2: в кадре события
        if dt != t - ev or abs(dt) > SOUND_MS["frame"]:
            errors.append(("AU2", "строка %d: звук через %d мс от кадра события (dt=%s)" % (n, t - ev, f["dt"])))
        summary["sound_dt_max"] = max(summary["sound_dt_max"], abs(t - ev))
        # AU4: звук и результат
        snd = f["sound"]
        want_snd = {"fallback": snd == "missing", "played": snd not in ("none", "missing"),
                    "silent": snd == "none", "throttled": snd == "none"}[res]
        if not want_snd:
            errors.append(("AU4", "строка %d: result=%s при sound=%s" % (n, res, snd)))
        # AU8: громкость
        gain = _gain(f["gain"])
        if gains is None:
            errors.append(("AU8", "строка %d: звук до строки CUE audio" % n))
        else:
            want = gains["ambience"] if f["class"] == "Ambience" else gains.get(f["class"], gains["master"])
            if abs(gain - want) > 0.006:
                errors.append(("AU8", "строка %d: gain %s ≠ %.2f (класс %s)" % (n, f["gain"], want, f["class"])))
        if res == "silent" and f.get("reason") not in ("muted", "opponent", "grouped"):
            errors.append(("AU4", "строка %d: silent без reason=muted|opponent|grouped" % n))
        if f.get("reason") == "grouped" and point != "hit":
            errors.append(("AU4", "строка %d: reason=grouped вне точки hit" % n))
        if (res == "silent" and f.get("reason") == "muted" and gain > 0.0) or (
                res in ("played", "fallback") and gain <= 0.0):
            errors.append(("AU8", "строка %d: result=%s reason=%s при gain %s" % (n, res, f.get("reason"), f["gain"])))
        # AU9: частота
        retrig = (row_sfx.get("concurrency") or {}).get("retrigger_ms") or 0
        prev = last_sound.get(cid)
        if res == "throttled":
            if prev is None or t - prev >= retrig:
                errors.append(("AU9", "строка %d: throttled через %s мс при retrigger_ms %d" % (
                    n, "-" if prev is None else t - prev, retrig)))
        elif res in ("played", "fallback"):
            if prev is not None and retrig and t - prev < retrig:
                errors.append(("AU9", "строка %d: %s звучит через %d мс < %d" % (n, cid, t - prev, retrig)))
            last_sound[cid] = t
        # точки
        due = _int_or_none(f.get("due"))
        key = (f["seq"], f["subject"])
        if point == "turn":
            turn = f.get("turn")
            if turn not in ("own", "opp"):
                errors.append(("AU3", "строка %d: перезвон без turn=own|opp" % n))
            elif turn == "opp" and (res != "silent" or f.get("reason") != "opponent"):
                errors.append(("AU3", "строка %d: начало хода соперника не беззвучно (result=%s)" % (n, res)))
            elif turn == "own" and res == "silent" and f.get("reason") != "muted":
                errors.append(("AU3", "строка %d: свой ход без перезвона" % n))
            turn_sounds.append((f["seq"], turn, n))
        elif point == "hit":
            hits[key] = hits.get(key, 0) + 1
            if hits[key] > 1:
                errors.append(("AU5", "строка %d: второй удар %s" % (n, key)))
            # due — только у удара постановки (кадр контакта); удар без постановки (каскад, способность) — в свой кадр
            if due is not None and f["seq"] in contact and due != contact[f["seq"]]:
                errors.append(("AU5", "строка %d: due=%s ≠ кадр контакта %d" % (n, f.get("due"), contact[f["seq"]])))
            if due is not None and t - due > SOUND_MS["frame_tolerance"] and late_ok(due, t):
                pass
            elif due is not None and not 0 <= t - due <= SOUND_MS["frame_tolerance"]:
                errors.append(("AU5", "строка %d: удар через %d мс после контакта" % (n, t - due)))
        elif point == "step":
            edge = f.get("edge", "")
            st = steps.setdefault(key, {"n": None, "edges": [], "snap": 0, "line": n})
            if due is not None and t - due > SOUND_MS["frame_tolerance"] and late_ok(due, t):
                pass
            elif due is None or not 0 <= t - due <= SOUND_MS["frame_tolerance"]:
                errors.append(("AU6", "строка %d: шаг без due или через %s мс после начала ребра" % (
                    n, "-" if due is None else t - due)))
            if edge == "snap":
                st["snap"] += 1
            else:
                k, _, total = edge.partition("/")
                k, total = _int_or_none(k), _int_or_none(total)
                if k is None or total is None or not 1 <= k <= total or (st["n"] not in (None, total)):
                    errors.append(("AU6", "строка %d: edge=%s" % (n, edge)))
                    continue
                st["n"] = total
                if k in st["edges"]:
                    errors.append(("AU6", "строка %d: ребро %d прозвучало дважды %s" % (n, k, key)))
                st["edges"].append(k)
        elif point == "result":
            results.append({"t": t, "ev": ev, "seq": f["seq"], "_n": n})
    for key, st in steps.items():
        cut = (key[0], key[1]) in dropped or (key[0], "*") in dropped
        if st["snap"] and (st["edges"] or st["snap"] > 1):
            errors.append(("AU6", "%s: у прыжка %d звуков (нужен один)" % (key, st["snap"] + len(st["edges"]))))
        elif st["n"] is not None and not cut and sorted(st["edges"]) != list(range(1, st["n"] + 1)):
            errors.append(("AU6", "%s: рёбер %d, звуков %s" % (key, st["n"], sorted(st["edges"]))))
    if not summary["audio_lines"] and not summary["sounds"]:
        return errors, summary  # трасса клиента без DE-032 (старые логи, фикстуры): сверять экран и ход не с чем
    if hud_turns:
        sounded = {(s, tn) for s, tn, _ in turn_sounds}
        traced = {(s, tn) for s, tn, _ in hud_turns}
        for s, tn, n in hud_turns:
            if (s, tn) not in sounded:
                errors.append(("AU3", "строка %d: начало хода seq %s (%s) без строки перезвона" % (n, s, tn)))
        for s, tn, n in turn_sounds:
            if (s, tn) not in traced:
                errors.append(("AU3", "строка %d: перезвон seq %s (%s) без HUD-TURN" % (n, s, tn)))
    used = set()
    for sc in screens:
        own = [r for r in results if r["ev"] == sc["t"] and r["_n"] not in used]
        if len(own) != 1:
            errors.append(("AU7", "строка %d: экран результата t=%d, стингов %d" % (sc["_n"], sc["t"], len(own))))
        used.update(r["_n"] for r in own)
    for r in results:
        if r["_n"] not in used:
            errors.append(("AU7", "строка %d: стинг без экрана результата (event_t=%d)" % (r["_n"], r["ev"])))
    return errors, summary
