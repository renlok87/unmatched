"""Shared constants, paths, and trace-line parsers for cue_contract."""
from __future__ import annotations

import csv
import re
import sys
from pathlib import Path

_TOOLS_DIR = Path(__file__).resolve().parents[3]
if str(_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_TOOLS_DIR))
from _common import load_json, repo_root  # noqa: E402

REPO = repo_root(Path(__file__))
CONTRACT_DIR = REPO / "docs/unreal/contracts/cue-dispatcher"
TABLE = CONTRACT_DIR / "cue-table.json"
SCHEMA = CONTRACT_DIR / "cue-table.schema.json"
FIXTURE_SCHEMA = CONTRACT_DIR / "cue-fixture.schema.json"
FIXTURES = CONTRACT_DIR / "fixtures"
CSV07 = REPO / "docs/game-design/07-animation-vfx-audio.csv"
RIG_CONTRACT = REPO / "docs/art-pipeline/rig/rig-contract.json"
CONTENT_DIR = REPO / "unreal/Unmatched/Content"  # /Game/… → Content/….uasset (проверка путей клипов)
# FX-01 (VS-1): строки VFX, которые делают ассеты систем таблицы (vfx.fx_row, postprocess.fx_row)
VFX_TASKS = REPO / "docs/game-design/visual/06-tasks/vfx.csv"
# FX-01 приёмка: слова старого вида (ВР-19…ВР-23, ВР-FX07) не возвращаются ни в таблицу, ни в 07. «луч» — целым словом
# («луча нет» в CUE-014 и «лучше», «случай» не задевает); «встряска» — с окончаниями.
FORBIDDEN_WORDS = (
    (re.compile(r"(?<!\w)луч(?!\w)", re.IGNORECASE), "луч"),
    (re.compile(r"зел[её]ные частицы", re.IGNORECASE), "зелёные частицы"),
    (re.compile(r"M_HighlightGameLayer"), "M_HighlightGameLayer"),
    (re.compile(r"(?<!\w)встряск\w*", re.IGNORECASE), "встряска"),
)
FX_ROW_RE = re.compile(r"\bFX-[0-9]{2}\b")

RESULTS_PRESENTED = ("spawned", "fallback")
RESULTS = RESULTS_PRESENTED + ("duplicate", "stale")
CUTS = ("0", "replace", "jump", "interrupt", "reconnect")
ACTOR_SOCKETS = ("Root", "Base")
MAX_BLOCKING_MS = 1000  # P3: блокировка ввода анимацией ≤ 1 с (08 §6.1), кроме терминального CUE

# CUE-007: расписание перемещения
MOVE_PARAM_KEYS = ("duration_per_step_ms", "cap_subject_ms", "cap_seq_ms", "min_step_ms", "overlap", "place_ms")
# AN-21 (ВР-12): ease_ms — окно ease-in/ease-out на концах пути (E = min(ease_ms x T / 280, T / 2) в C++)
MOVE_POSE_KEYS = ("hop_height_rel", "travel_lean_deg", "lean_in_ms", "start_turn_ms", "turn_ms", "settle_ms",
                  "ease_ends", "ease_ms")
SPEED_MUL = {"fast": 0.5, "normal": 1.0, "slow": 1.5}
MS_CUE_SOURCES = ("trail", "canonical", "straight")
MS_CUE_KINDS = ("move", "place")

LINE_RE = re.compile(r"(CUE (?:fx done|fx|sfx stop|reconnect|settings)\b.*)$")
MS_CUE_RE = re.compile(r"(MS-CUE move\b.*)$")
MS_CUE_NEED = ("seq", "fighter", "order", "of", "kind", "steps", "source", "start", "ms", "snapped")
MS_CUE_INTS = ("seq", "order", "of", "steps", "start", "ms", "snapped")

# звук точек синхронизации (DE-032)
SOUND_RE = re.compile(r"(CUE sound\b.*)$")
AUDIO_RE = re.compile(r"(CUE audio\b.*)$")
HUD_TURN_RE = re.compile(r"(HUD-TURN seq=.*)$")
SOUND_POINTS = {"ui": ("CUE-002", "CUE-003", "CUE-004"), "hit": ("CUE-011",), "step": ("CUE-007",),
                "turn": ("CUE-015",), "result": ("CUE-016",),
                # AU-S4 (docs/game-design/audio/02-audio-design.md §4): the other CUE sounds in their visual frame
                "cue": ("CUE-005", "CUE-006", "CUE-008", "CUE-009", "CUE-010", "CUE-012", "CUE-013", "CUE-014",
                        "CUE-017", "CUE-018")}
# AU-S4: the bus volumes of `CUE audio` (absent in older traces = 100 %): a sound's gain = master x its bus.
AUDIO_BUSES = {"Music": "music", "SFX": "sfx", "UI": "ui", "VO": "vo"}
SOUND_RESULTS = ("played", "fallback", "silent", "throttled")
SOUND_NEED = ("id", "point", "subject", "seq", "t", "event_t", "dt", "class", "sound", "gain", "result")
AUDIO_NEED = ("master", "master_mute", "ambience", "ambience_mute", "gain_master", "gain_ambience", "t", "applied")
SOUND_MS = {  # CUE-DISPATCHER.md §3.2: звук против кадра события и кадр против расписания (как DS4/DS5)
    "frame": 17, "frame_tolerance": 100,
}
# Окна съёмки доказательств (G-LIVE прогона G): строки с t= на одних часах с `CUE sound` и синхронный снимок.
SOUND_CLOCK_RE = re.compile(r"\b(?:CUE (?:combat|sound|audio|death)|RESULT screen)\b.*?\bt=(-?\d+)")
# AU-S6: the late-shot queue of run I ends a capture with `SHOT late end` - it stalls the frame the same way
SHOT_CAPTURED_RE = re.compile(r"\bSHOT (?:captured|late end)\b")
# VC C4 (ВР-VC-21): the client marks the stall of each capture on the game clock - `SHOT hitch file=<f> t0=<capture
# frame> t1=<next frame> ms=<t1 - t0>`; with these lines AU5 / AU6 subtract the stall instead of guessing the window.
SHOT_HITCH_RE = re.compile(r"\bSHOT hitch file=(\S+) t0=(-?\d+) t1=(-?\d+)")

# постановка боя (DE-018)
COMBAT_RE = re.compile(r"(CUE combat\b.*)$")
COMBAT_STAGES = ("start", "read", "effect", "slam", "face", "pause", "lunge", "contact", "hit", "minus", "hp", "fall",
                 "end", "skip")
COMBAT_RANK = {"start": 0, "read": 1, "effect": 2, "slam": 3, "face": 4, "pause": 5, "lunge": 6, "contact": 7,
               "hit": 8, "minus": 9, "hp": 10, "fall": 11, "end": 12}
COMBAT_START_NEED = ("attacker", "target", "text", "lines", "damage", "lethal", "shown", "speed", "flip", "contact",
                     "src", "a", "d", "outcome")
COMBAT_MS = {  # 01 F-01 / F-03 / F-04 / F-09 при скорости ×1 (CUE-DISPATCHER.md §3.1)
    "declare": 600, "read": 1000, "effect_step": 600, "effect_highlight": 400, "pause": 300, "face": 120,
    "minus": 60, "hp": 80, "fall": 450, "tint": 450, "tint_lethal": 550, "minus_life": 900,
}

# журнал эффектов боя (R-02)
COMBAT_LOG_RE = re.compile(r"(COMBAT-LOG seq=.*)$")
COMBAT_LOG_NEED = ("seq", "log", "n", "entries", "lines", "src", "outcomes")
COMBAT_LOG_SRC = ("log", "none", "other")

# догоняние очереди показа (R-03)
CATCHUP_RE = re.compile(r"(CATCHUP (?:config|seq=).*)$")
CATCHUP_NEED = ("seq", "latest", "queued", "lag", "t", "action", "reason", "applied")
CATCHUP_RULES = {"lag": "hurry", "combat": "hurry", "queue": "cut"}

# смерть и экран результата (DE-019) / способность (FX-30)
DEATH_RE = re.compile(r"(CUE death\b.*)$")
RESULT_SCREEN_RE = re.compile(r"(RESULT screen\b.*)$")
DEATH_STAGES = ("fall", "mark", "dissolve", "gone")
ABILITY_RE = re.compile(r"(CUE ability seq=.*)$")
ABILITY_STAGES = ("start", "contact", "minus", "hp", "fall", "end")
ABILITY_START_NEED = ("seq", "t", "hero", "fighter", "target", "damage", "lethal", "reduced")
ABILITY_MS = {"contact": 454, "contact_reduced": 100, "minus": 60, "hp": 80, "fall": 450, "show": 800,
              "tolerance": 17}
HIT_DUE_RE = re.compile(r"CUE sound id=CUE-011 point=hit subject=(?P<subject>\S+) seq=(?P<seq>-?\d+) t=(?P<t>\d+) "
                        r".*?\bdue=(?P<due>\d+)")
DEATH_FALL_NEED = ("fighter", "hero", "staged", "settle", "still", "dissolve", "style", "gone")
RESULT_NEED = ("seq", "t", "due", "gameOver", "heroGone", "wait")
DEATH_MS = {  # 01 F-09 при скорости ×1 (CUE-DISPATCHER.md §3.1): от кадра контакта
    "fall": 450, "settle": 875, "mark": 1100, "still_hero": 300, "still_sidekick": 0,
    "dissolve_hero": 500, "dissolve_sidekick": 400, "result_after_gone": 1000, "max_wait": 10000,
    "frame_tolerance": 100,  # падение смерти против этапа fall постановки и экран против due: кадр-два на 30 FPS
}


def short_name(soft_path):
    """/Game/FX/NS_Hit.NS_Hit -> NS_Hit (токен трассы без пробелов)."""
    return soft_path.rsplit(".", 1)[-1]


def rows_by_id(table):
    return {c["id"]: c for c in table["cues"]}


def content_file(soft_path, content_dir=CONTENT_DIR):
    """/Game/A/B.B -> <Content>/A/B.uasset."""
    return Path(content_dir) / (soft_path[len("/Game/"):].rsplit(".", 1)[0] + ".uasset")


def fighter_clip(spec, subject):
    """Путь клипа из clip.sequence_by_fighter для субъекта трассы (merlin → Merlin, arthur → KingArthur)."""
    s = re.sub(r"[^a-z]", "", (subject or "").lower())
    if len(s) < 3:
        return None
    for key, path in (spec.get("sequence_by_fighter") or {}).items():
        k = key.lower()
        if s == k or k.endswith(s) or s.startswith(k):
            return path
    return None


def hero_entry(by_hero, subject):
    """VS-6 F3 FX-28: запись героя vfx.by_hero для субъекта трассы (arthur → KingArthur, medusa → Medusa) или None."""
    s = re.sub(r"[^a-z]", "", (subject or "").lower())
    if len(s) < 3 or not by_hero:
        return None
    for key, entry in by_hero.items():
        k = key.lower()
        if s == k or k.endswith(s) or s.startswith(k):
            return entry
    return None


def _num(text):
    parts = text.strip().split()
    return int(parts[0]) if parts and parts[0].isdigit() else None


def _int_or_none(text):
    try:
        return int(text)
    except (TypeError, ValueError):
        return None


def _gain(text):
    try:
        return float(text)
    except (TypeError, ValueError):
        return None


def _fields(text, skip):
    out = {}
    for w in text.split()[skip:]:
        if "=" in w:
            k, v = w.split("=", 1)
            out[k] = v
    return out


def forbidden_words(text):
    """Слова старого вида VFX в тексте (FX-01): список найденных."""
    return [name for rx, name in FORBIDDEN_WORDS if rx.search(text or "")]


def vfx_task_ids(path=VFX_TASKS):
    """id строк vfx.csv (пустое множество, если файла нет — проверка ссылок тогда пропускается)."""
    if not path or not Path(path).exists():
        return set()
    with open(path, encoding="utf-8-sig") as f:
        return {r["id"] for r in csv.DictReader(f)}


def parse_line(raw):
    m = LINE_RE.search(raw.rstrip("\r\n"))
    if not m:
        return None
    text = m.group(1)
    words = text.split()
    kind = " ".join(words[:3]) if text.startswith(("CUE fx done", "CUE sfx stop")) else " ".join(words[:2])
    fields = {}
    for w in words[len(kind.split()):]:
        if "=" in w:
            k, v = w.split("=", 1)
            fields[k] = v
    return kind, fields


def parse_ms_cue(raw):
    """Поля строки `MS-CUE move k=v …` (префикс лога и хвост без `=` игнорируются) или None."""
    m = MS_CUE_RE.search(raw.rstrip("\r\n"))
    if not m:
        return None
    fields = {}
    for w in m.group(1).split()[2:]:
        if "=" in w:
            k, v = w.split("=", 1)
            fields[k] = v
    return fields


def parse_combat(raw):
    m = COMBAT_RE.search(raw.rstrip("\r\n"))
    if not m:
        return None
    fields = {}
    for w in m.group(1).split()[2:]:
        if "=" in w:
            k, v = w.split("=", 1)
            fields[k] = v
    return fields


def _hitch_windows(lines):
    out = []
    for raw in lines:
        m = SHOT_HITCH_RE.search(raw)
        if m:
            out.append((int(m.group(2)), int(m.group(3))))
    return out


def _hitch_corrected(windows, due, t):
    """t − due minus the capture stall inside [due, t]: the overlap of each `SHOT hitch` window with [due, t], less one
    frame of the dispatcher (SOUND_MS frame, 17 мс - the frame the sound would take anyway). None when no window
    touches [due, t] (the sound is late on its own)."""
    stall, hit = 0, False
    for t0, t1 in windows:
        overlap = min(t, t1) - max(due, t0)
        if overlap > 0:
            hit = True
            stall += max(0, overlap - SOUND_MS["frame"])
    return (t - due - stall) if hit else None


def _shot_stall(windows, due, t):
    """Опоздание шага или удара больше допуска списывается на снимок доказательств: синхронный снимок
    (`SHOT captured`) стоит между строкой с t ≤ due + допуск и первой строкой с t после него, а звук — не позже
    допуска от этой строки (первый кадр после снимка). Звук всё равно в кадре своего визуального события (AU2)."""
    tol = SOUND_MS["frame_tolerance"]
    return any(before <= due + tol and after <= t <= after + tol for before, after in windows)
