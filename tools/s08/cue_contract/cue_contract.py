#!/usr/bin/env python3
"""Контракт FS08CueDispatcher без движка: валидатор таблицы, эталонная модель и гейт трассы.

Спецификация: docs/unreal/contracts/cue-dispatcher/CUE-DISPATCHER.md.
Данные: docs/unreal/contracts/cue-dispatcher/cue-table.json (+ cue-table.schema.json).
Фикстуры без мира: docs/unreal/contracts/cue-dispatcher/fixtures/*.json.

Команды (из корня репозитория):
  python tools/s08/cue_contract/cue_contract.py validate-table [--table P]   схема + семантика + сверка с 07; missing-report
  python tools/s08/cue_contract/cue_contract.py run-fixtures [--dir D]       эталонная модель против expect_trace и гейт
  python tools/s08/cue_contract/cue_contract.py check-trace <log> [--table P] [--min-ms-cue N] [--min-combat N]
                                                             [--min-death N] [--min-sound N]
                                                                           гейт трассы `CUE fx … result=`, `MS-CUE move …`
                                                                           (move-selection 04 §9, MS-AT-28), постановки боя
                                                                           `CUE combat …` (DE-018, C1-C6), смерти
                                                                           `CUE death …` / `RESULT screen …` (DE-019, DS1-DS5)
                                                                           и звука `CUE sound …` / `CUE audio …` (DE-032,
                                                                           AU1-AU10) реального лога

Эталонная модель — исполняемая форма спецификации для фикстур (C++-тесты GD-044 портируют те же
фикстуры), не код движка. Только stdlib + jsonschema (есть в системном Python).
Код выхода: 0 — ошибок нет, 1 — есть ошибки, 2 — ошибка запуска.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from lib import (  # noqa: E402,F401
    ABILITY_MS,
    ABILITY_RE,
    ABILITY_STAGES,
    ABILITY_START_NEED,
    ACTOR_SOCKETS,
    AUDIO_BUSES,
    AUDIO_NEED,
    AUDIO_RE,
    CATCHUP_NEED,
    CATCHUP_RE,
    CATCHUP_RULES,
    COMBAT_LOG_NEED,
    COMBAT_LOG_RE,
    COMBAT_LOG_SRC,
    COMBAT_MS,
    COMBAT_RANK,
    COMBAT_RE,
    COMBAT_STAGES,
    COMBAT_START_NEED,
    CONTENT_DIR,
    CONTRACT_DIR,
    CSV07,
    CUTS,
    DEATH_FALL_NEED,
    DEATH_MS,
    DEATH_RE,
    DEATH_STAGES,
    FIXTURES,
    FIXTURE_SCHEMA,
    FORBIDDEN_WORDS,
    FX_ROW_RE,
    HIT_DUE_RE,
    HUD_TURN_RE,
    LINE_RE,
    MAX_BLOCKING_MS,
    MOVE_PARAM_KEYS,
    MOVE_POSE_KEYS,
    MS_CUE_INTS,
    MS_CUE_KINDS,
    MS_CUE_NEED,
    MS_CUE_RE,
    MS_CUE_SOURCES,
    REPO,
    RESULTS,
    RESULTS_PRESENTED,
    RESULT_NEED,
    RESULT_SCREEN_RE,
    RIG_CONTRACT,
    SCHEMA,
    SHOT_CAPTURED_RE,
    SHOT_HITCH_RE,
    SOUND_CLOCK_RE,
    SOUND_MS,
    SOUND_NEED,
    SOUND_POINTS,
    SOUND_RE,
    SOUND_RESULTS,
    SPEED_MUL,
    TABLE,
    VFX_TASKS,
    ReferenceDispatcher,
    _fields,
    _gain,
    _hitch_corrected,
    _hitch_windows,
    _int_or_none,
    _num,
    _shot_stall,
    check_ability,
    check_catchup,
    check_combat,
    check_combat_log,
    check_death,
    check_ms_cue,
    check_sound,
    check_trace,
    content_file,
    fighter_clip,
    forbidden_words,
    hero_entry,
    load_json,
    missing_report,
    move_params,
    move_pose,
    move_schedule,
    parse_combat,
    parse_line,
    parse_ms_cue,
    rows_by_id,
    run_fixtures,
    run_reference,
    short_name,
    validate_table,
    vfx_task_ids,
)


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):  # RB-11/F47: UTF-8 even in a cp1251 pipe (agents' Bash tool)
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("validate-table")
    v.add_argument("--table", default=str(TABLE))
    r = sub.add_parser("run-fixtures")
    r.add_argument("--table", default=str(TABLE))
    r.add_argument("--dir", default=str(FIXTURES))
    c = sub.add_parser("check-trace")
    c.add_argument("log")
    c.add_argument("--table", default=str(TABLE))
    c.add_argument("--min-ms-cue", type=int, default=0,
                   help="M5: не меньше N строк `MS-CUE move` (живой прогон MS-AT-28/32)")
    c.add_argument("--min-combat", type=int, default=0,
                   help="C7: не меньше N завершённых постановок боя `CUE combat` (живой бой DE-018/DE-031)")
    c.add_argument("--min-effect-lines", type=int, default=0,
                   help="C9: не меньше N строк эффекта в завершённых постановках боя (журнал сервера, R-02)")
    c.add_argument("--min-death", type=int, default=0,
                   help="DS6: не меньше N смертей `CUE death` (живая партия до GAME_OVER, DE-019/DE-031)")
    c.add_argument("--min-ability", type=int, default=0,
                   help="A2: не меньше N постановок взгляда Medusa `CUE ability` (живая партия, FX-30)")
    c.add_argument("--min-sound", type=int, default=0,
                   help="AU10: не меньше N строк `CUE sound` (живой прогон со звуком точек синхронизации, DE-032)")
    a = ap.parse_args(argv)
    table = load_json(a.table)
    if a.cmd == "validate-table":
        errors = validate_table(table)
        for e in errors:
            print("ERROR", e)
        miss = missing_report(table)
        print("MISSING_REPORT %d" % len(miss))
        for cid, ch, why in miss:
            print("  %s %-4s %s" % (cid, ch, why))
        print("CUE_TABLE", "PASS" if not errors else "FAIL", "cues", len(table["cues"]))
        return 0 if not errors else 1
    if a.cmd == "run-fixtures":
        res = run_fixtures(table, a.dir)
        for x in res:
            print("FIXTURE", "OK " if x["ok"] else "BAD", x["fixture"], "" if x["ok"] else json.dumps(
                {k: v for k, v in x.items() if k not in ("fixture", "ok")}, ensure_ascii=False))
        bad = sum(1 for x in res if not x["ok"])
        print("CUE_FIXTURES", "PASS" if not bad and res else "FAIL", "fixtures", len(res), "bad", bad)
        return 0 if not bad and res else 1
    lines = Path(a.log).read_text(encoding="utf-8", errors="replace").splitlines()
    errors, summary = check_trace(lines, table)
    if summary["ms_cue"] < a.min_ms_cue:
        errors.append(("M5", "строк MS-CUE %d < %d" % (summary["ms_cue"], a.min_ms_cue)))
    if summary["combat_sets"] < a.min_combat:
        errors.append(("C7", "постановок боя %d < %d" % (summary["combat_sets"], a.min_combat)))
    if summary["combat_effect_lines"] < a.min_effect_lines:
        errors.append(("C9", "строк эффекта в боях %d < %d" % (summary["combat_effect_lines"], a.min_effect_lines)))
    if summary["death_sets"] < a.min_death:
        errors.append(("DS6", "смертей %d < %d" % (summary["death_sets"], a.min_death)))
    if summary["ability_sets"] < a.min_ability:
        errors.append(("A2", "постановок взгляда %d < %d" % (summary["ability_sets"], a.min_ability)))
    if summary["sounds"] < a.min_sound:
        errors.append(("AU10", "строк CUE sound %d < %d" % (summary["sounds"], a.min_sound)))
    for code, text in errors:
        print("GATE", code, text)
    print("CUE_TRACE", "PASS" if not errors else "FAIL", json.dumps(summary))
    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main())
