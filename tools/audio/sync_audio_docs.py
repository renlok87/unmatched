"""Synchronize docs/game-design/audio/03-sound-registry.csv and 04-vo-script.md with UE5 audio banks and VO tables.

Usage:
    python tools/audio/sync_audio_docs.py --repo <repo-root>

Preserves all existing rows/sections and appends missing entries for every bank in
S08AudioBankData.inl + S08StageMagicAudioBankData.inl and every fighter in S08VoLinesData.inl.
Validates 0 missingInUe and 0 unregistered SW_*.uasset under unreal/Unmatched/Content/Audio.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sys
from collections import OrderedDict
from pathlib import Path

VO_LINE_INL_RE = re.compile(
    r'S08_VO_LINE\(TEXT\("([^"]*)"\),\s*TEXT\("([^"]*)"\),\s*TEXT\("([^"]*)"\),\s*TEXT\("([^"]*)"\),\s*TEXT\("([^"]*)"\),\s*TEXT\("([^"]*)"\)\)'
)
BANK_INL_RE = re.compile(r'S08_AUDIO_BANK\(TEXT\("([^"]+)"\),\s*TEXT\("([^"]+)"\)\)')

HERO_LABELS: dict[str, tuple[str, str]] = {
    # fighterKey -> (displayNameEN, ownerColumn)
    "ARTHUR": ("King Arthur", "Arthur"),
    "MERLIN": ("Merlin", "Merlin"),
    "MEDUSA": ("Medusa", "Medusa"),
    "HARPY": ("Harpy", "Harpy"),
    "DRACULA": ("Dracula", "Dracula"),
    "INVISIBLEMAN": ("Invisible Man", "Invisible Man"),
    "ODANOBUNAGA": ("Oda Nobunaga", "Oda Nobunaga"),
    "TOMOEGOZEN": ("Tomoe Gozen", "Tomoe Gozen"),
    "HAMLET": ("Hamlet", "Hamlet"),
    "TITANIA": ("Titania", "Titania"),
    "WILLIAMSHAKESPEARE": ("William Shakespeare", "William Shakespeare"),
    "WAYWARDSISTER": ("Wayward Sister 1", "Wayward Sister"),
    "WAYWARDSISTER2": ("Wayward Sister 2", "Wayward Sister 2"),
    "WAYWARDSISTER3": ("Wayward Sister 3", "Wayward Sister 3"),
    "LOKI": ("Loki", "Loki"),
    "CHUPACABRA": ("Chupacabra", "Chupacabra"),
    "ANNIECHRISTMAS": ("Annie Christmas", "Annie Christmas"),
    "DRJILLTRENT": ("Dr. Jill Trent", "Dr. Jill Trent"),
    "BLACKBEARD": ("Blackbeard", "Blackbeard"),
    "PANDORA": ("Pandora", "Pandora"),
    "NIKOLATESLA": ("Nikola Tesla", "Nikola Tesla"),
    "GOLDENBAT": ("Golden Bat", "Golden Bat"),
    "HARRYHOUDINI": ("Harry Houdini", "Harry Houdini"),
    "THEGENIE": ("The Genie", "The Genie"),
    "SUNWUKONG": ("Sun Wukong", "Sun Wukong"),
    "DRJEKYLL": ("Dr. Jekyll", "Dr. Jekyll"),
    "MRHYDE": ("Mr. Hyde", "Mr. Hyde"),
    "YENNENGA": ("Yennenga", "Yennenga"),
    "BLOODYMARY": ("Bloody Mary", "Bloody Mary"),
    "ACHILLES": ("Achilles", "Achilles"),
    "BEOWULF": ("Beowulf", "Beowulf"),
    "LITTLERED": ("Little Red", "Little Red"),
    "HUNTSMAN": ("Huntsman", "Huntsman"),
    "ROBINHOOD": ("Robin Hood", "Robin Hood"),
    "BRUCELEE": ("Bruce Lee", "Bruce Lee"),
    "MUHAMMADALI": ("Muhammad Ali", "Muhammad Ali"),
    "SHERLOCKHOLMES": ("Sherlock Holmes", "Sherlock Holmes"),
    "SINBAD": ("Sinbad", "Sinbad"),
    "ALICE": ("Alice", "Alice"),
    "BIGFOOT": ("Bigfoot", "Bigfoot"),
    "ANCIENTLESHEN": ("Ancient Leshen", "Ancient Leshen"),
    "ANGEL": ("Angel", "Angel"),
}

ELEVENLABS_V4_HEROES = {
    "BLACKBEARD", "PANDORA", "NIKOLATESLA", "GOLDENBAT",
    "HARRYHOUDINI", "THEGENIE", "SUNWUKONG",
    "DRJEKYLL", "MRHYDE", "YENNENGA", "BLOODYMARY",
    "ACHILLES", "BEOWULF", "LITTLERED", "HUNTSMAN", "ROBINHOOD",
    "BRUCELEE", "MUHAMMADALI", "SHERLOCKHOLMES", "SINBAD",
    "ALICE", "BIGFOOT", "ANCIENTLESHEN", "ANGEL",
}

FLOW_MUSIC_LEGENDS_STINGS = {
    "BLACKBEARD", "CHUPACABRA", "LOKI", "PANDORA",
    "ANNIECHRISTMAS", "DRJILLTRENT", "NIKOLATESLA", "GOLDENBAT",
}

FLOW_MUSIC_ROSTER_STINGS = {
    "BRUCELEE", "SHERLOCKHOLMES", "SINBAD", "MUHAMMADALI",
    "ACHILLES", "BEOWULF", "LITTLERED", "ROBINHOOD", "BLOODYMARY",
    "ALICE", "BIGFOOT", "ANCIENTLESHEN", "ANGEL",
}

LOCAL_SYNTH_STINGS = {
    "SUNWUKONG", "HARRYHOUDINI", "THEGENIE",
    "ODANOBUNAGA", "TOMOEGOZEN",
    "HAMLET", "WILLIAMSHAKESPEARE", "WAYWARDSISTER", "TITANIA",
    "DRACULA", "INVISIBLEMAN", "DRJEKYLL", "YENNENGA",
}


def decode_cpp_str(s: str) -> str:
    return json.loads(f'"{s}"')


def sanitize_md_cell(s: str) -> str:
    return s.replace("|", "\\|").strip()


def sync_vo_script(repo: Path) -> int:
    vo_inl = repo / "unreal/Unmatched/Source/Unmatched/S08/S08VoLinesData.inl"
    vo_md = repo / "docs/game-design/audio/04-vo-script.md"

    by_fighter: OrderedDict[str, list[tuple[str, str, str, str]]] = OrderedDict()
    for line in vo_inl.read_text(encoding="utf-8").splitlines():
        m = VO_LINE_INL_RE.search(line)
        if not m:
            continue
        lid, fighter, event, en_raw, ru_raw, _path = m.groups()
        en = decode_cpp_str(en_raw)
        ru = decode_cpp_str(ru_raw)
        by_fighter.setdefault(fighter, []).append((lid, event, en, ru))

    md_text = vo_md.read_text(encoding="utf-8")
    existing_ids = set(re.findall(r"^\| ([A-Z0-9]+-[A-Z0-9-]+-\d\d) \|", md_text, re.M))
    existing_fighters = {lid.split("-")[0] for lid in existing_ids}

    # Find highest existing ## N. heading number
    sec_nums = [int(n) for n in re.findall(r"^## (\d+)\.", md_text, re.M)]
    next_sec = max(sec_nums) + 1 if sec_nums else 12

    additions: list[str] = []
    added_lines = 0
    for fighter, entries in by_fighter.items():
        if fighter in existing_fighters:
            continue
        disp = HERO_LABELS.get(fighter, (fighter, fighter))[0]
        prov = (
            "ElevenLabs `eleven_v4`"
            if fighter in ELEVENLABS_V4_HEROES
            else "Google Vids / ElevenLabs"
        )
        block = [
            f"\n## {next_sec}. {disp} — {len(entries)} записей ({prov})\n",
            "| ID | EN (текст озвучки) | RU (субтитр) | Направление |",
            "|---|---|---|---|",
        ]
        for lid, event, en, ru in entries:
            if not en:
                direction = "[death effort]" if event == "DEATH" else "[effort]"
                block.append(f"| {lid} | — | — | {direction} |")
            else:
                direction = f"[{event.lower().replace('-', '_')}]"
                block.append(f"| {lid} | {sanitize_md_cell(en)} | {sanitize_md_cell(ru)} | {direction} |")
            added_lines += 1
        additions.append("\n".join(block))
        next_sec += 1

    if additions:
        new_text = md_text.rstrip() + "\n" + "\n".join(additions) + "\n"
        vo_md.write_text(new_text, encoding="utf-8")

    # Verify parse count matches VO_LINE_RE
    final_text = vo_md.read_text(encoding="utf-8")
    parsed_ids = set(re.findall(r"^\| ([A-Z0-9]+-[A-Z0-9-]+-\d\d) \| [^|]*? \| [^|]*? \| [^|]*? \|$", final_text, re.M))
    print(f"04-vo-script.md: added {added_lines} lines; total parsed text/wordless IDs = {len(parsed_ids)}")
    return len(parsed_ids)


def ue_pattern_from_paths(paths: list[str]) -> str:
    """Convert UE object path(s) like /Game/Audio/VO/BruceLee/SW_VO_BRUCELEE_ATTACK_01.SW_... to registry file pattern."""
    pkgs = [p.split(".")[0] for p in paths]
    if len(pkgs) == 1:
        return pkgs[0]
    # Common prefix up to last underscore
    pref = pkgs[0]
    for s in pkgs[1:]:
        i = 0
        while i < len(pref) and i < len(s) and pref[i] == s[i]:
            i += 1
        pref = pref[:i]
    if not pref.endswith("_"):
        idx = pref.rfind("_")
        if idx > pref.rfind("/"):
            pref = pref[: idx + 1]
    return pref + "*"


def ue_pattern_re(file_pat: str) -> re.Pattern[str] | None:
    if not file_pat or not file_pat.startswith("/Game/"):
        return None
    body = file_pat[len("/Game/"):]
    segs = ["[^/]*".join(re.escape(part) for part in seg.split("*")) for seg in body.split("/")]
    suffix = "" if "*" in body else r"(?:_\d+)?"
    return re.compile(r"^unreal/Unmatched/Content/" + "/".join(segs) + suffix + r"\.uasset$", re.I)


def sync_sound_registry(repo: Path) -> tuple[int, int, int]:
    csv_path = repo / "docs/game-design/audio/03-sound-registry.csv"
    bank_files = [
        repo / "unreal/Unmatched/Source/Unmatched/S08/S08AudioBankData.inl",
        repo / "unreal/Unmatched/Source/Unmatched/S08/S08StageMagicAudioBankData.inl",
    ]

    banks: OrderedDict[str, list[str]] = OrderedDict()
    for bf in bank_files:
        for line in bf.read_text(encoding="utf-8").splitlines():
            m = BANK_INL_RE.search(line)
            if not m:
                continue
            bid, raw_paths = m.groups()
            banks[bid] = [p.strip() for p in raw_paths.split("|") if p.strip()]

    with csv_path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        fieldnames = list(reader.fieldnames or [])
        rows = list(reader)

    by_id = {r["id"].strip(): r for r in rows if r.get("id")}

    # 1. Update template/in-game SFX rows that already have imported UE SoundWaves
    sfx_upgrades = {
        "CMB-HIT-BEAST": ("in-game", "/Game/Audio/Combat/SW_CMB_HIT_BEAST_*", "3", "AU-S4: 3 варианта удара зверя в банке"),
        "CMB-HIT-BLUNT": ("in-game", "/Game/Audio/Combat/SW_CMB_HIT_BLUNT_*", "3", "AU-S4: 3 варианта тупого удара в банке"),
        "DTH-TEMPLATE": ("in-game", "/Game/Audio/Death/SW_DTH_TEMPLATE_*", "4", "AU-S4: 4 общих варианта смерти в банке"),
    }
    for uid, (st, fpat, var, note) in sfx_upgrades.items():
        if uid in by_id and uid in banks:
            by_id[uid]["status"] = st
            by_id[uid]["file"] = fpat
            by_id[uid]["variations"] = var
            if note not in (by_id[uid].get("notes") or ""):
                by_id[uid]["notes"] = (by_id[uid].get("notes") + "; " + note).strip("; ")

    # 2. Add the 3 missing FX-*-VOICE rows if absent
    voice_fx_defs = [
        ("FX-GAZE-REQUEST-VOICE", "Medusa: голосовой слой запроса взгляда", "Medusa", "/Game/Audio/FX/SW_FX_GAZE_REQUEST_VOICE"),
        ("FX-HISS-VOICE", "Medusa: голосовой слой шипения", "Medusa", "/Game/Audio/FX/SW_FX_HISS_VOICE"),
        ("FX-PROPHECY-VOICE", "Merlin: голосовой слой пророчества", "Merlin", "/Game/Audio/FX/SW_FX_PROPHECY_VOICE"),
    ]
    for fid, name_ru, owner, fpat in voice_fx_defs:
        if fid not in by_id and fid in banks:
            row = {k: "" for k in fieldnames}
            row.update({
                "id": fid,
                "category": "fx",
                "name_ru": name_ru,
                "event_or_cue": fid.lower().replace("-", "_"),
                "trigger": "голосовой слой эффекта",
                "duration_ms": "500-1200",
                "variations": "1",
                "bus": "SFX_Effects",
                "priority": "2",
                "concurrency": "1/StopOldest/0",
                "loop": "нет",
                "scope": "MVP",
                "owner": owner,
                "source_plan": "elevenlabs-v3",
                "license": "SYNTX оферта п. 9.1/9.4; ElevenLabs ToS (платный канал SYNTX)",
                "status": "in-game",
                "file": fpat,
                "de013_role": "",
                "notes": "AU-S4: 1 вариант в банке (голосовой слой)",
            })
            rows.append(row)
            by_id[fid] = row

    # 3. Append missing STG-* and VO-* banks from .inl files
    added = 0
    for bid, paths in banks.items():
        if bid in by_id:
            continue
        # Skip Harpy pitch sub-banks already covered by VO-HARPY-* wildcard rows
        if bid.startswith("VO-HARPY-") and re.search(r"-H[123]$", bid):
            continue
        # Skip MUS-MENU-L1 / L2 already covered by MUS-MENU wildcard
        if bid in ("MUS-MENU-L1", "MUS-MENU-L2") and "MUS-MENU" in by_id:
            continue

        fpat = ue_pattern_from_paths(paths)
        row = {k: "" for k in fieldnames}

        if bid.startswith("STG-"):
            parts = bid.split("-")
            if bid.startswith("STG-SIDEKICK-DOWN-"):
                kind = "SIDEKICK-DOWN"
                hero_key = bid[len("STG-SIDEKICK-DOWN-"):]
                kind_ru = "Гибель помощника"
                cue = "CUE-013"
                trigger = "кадр DeathSettle помощника"
                dur = "1650"
                role = ""
            else:
                kind = parts[1]
                hero_key = "-".join(parts[2:])
                kind_ru = {"SELECT": "Выбор героя", "WIN": "Победа", "LOSE": "Поражение"}.get(kind, kind)
                cue = "выбор героя в комнате" if kind == "SELECT" else "CUE-016"
                trigger = "сервер подтвердил героя" if kind == "SELECT" else "экран результата"
                dur = {"SELECT": "2160", "WIN": "2850", "LOSE": "2450"}.get(kind, "2000")
                role = {"WIN": "SND-STING-WIN", "LOSE": "SND-STING-LOSE"}.get(kind, "")

            disp, owner = HERO_LABELS.get(hero_key, (hero_key, hero_key))
            if hero_key in FLOW_MUSIC_ROSTER_STINGS:
                src_plan = "google-flow-music"
                lic = "Google Flow Music (https://policies.google.com/terms, 2026-11-30)"
                notes = "art/audio-candidates/roster-stings-2026-11-30/manifest.json; -18 LUFS-I, TP <= -3 dBTP"
            elif hero_key in FLOW_MUSIC_LEGENDS_STINGS:
                src_plan = "google-flow-music"
                lic = "Google Flow Music (https://policies.google.com/terms, 2026-11-29)"
                notes = "art/audio-candidates/legends-amaze-flow-music/manifest.json"
            elif hero_key in LOCAL_SYNTH_STINGS:
                src_plan = "local-synthesis"
                lic = "собственная композиция"
                notes = "tools/audio/*_stings.py"
                dur = {"SELECT": "1900", "WIN": "3300", "LOSE": "3100", "SIDEKICK-DOWN": "1550"}.get(kind, dur)
            else:
                src_plan = "google-flow-music"
                lic = "Google Flow Music"
                notes = "в банке S08StageMagicAudioBankData.inl"

            row.update({
                "id": bid,
                "category": "sting",
                "name_ru": f"{kind_ru} ({disp})",
                "event_or_cue": cue,
                "trigger": trigger,
                "duration_ms": dur,
                "variations": str(len(paths)),
                "bus": "Music",
                "priority": "1" if kind in ("WIN", "LOSE") else "2",
                "concurrency": "1/StopOldest/0",
                "loop": "нет",
                "scope": "roster",
                "owner": owner,
                "source_plan": src_plan,
                "license": lic,
                "status": "in-game",
                "file": fpat,
                "de013_role": role,
                "notes": notes,
            })
        elif bid.startswith("VO-"):
            rest = bid[3:]
            dash_idx = rest.find("-")
            hero_key = rest[:dash_idx] if dash_idx > 0 else rest
            event = rest[dash_idx + 1:] if dash_idx > 0 else ""
            disp, owner = HERO_LABELS.get(hero_key, (hero_key, hero_key))
            ev_lower = event.lower().replace("-", "_")
            is_el = hero_key in ELEVENLABS_V4_HEROES
            src_plan = "elevenlabs-v4" if is_el else "google-vids"
            recorded = "2026-12-12" if hero_key == "HUNTSMAN" else "2026-11-30"
            lic = (
                f"ElevenLabs Creator subscription (eleven_v4, {recorded})"
                if is_el
                else "Google Vids / ElevenLabs (2026-11-29)"
            )
            wordless_note = "; без слов" if event in ("HURT", "DEATH") else ""
            row.update({
                "id": bid,
                "category": "vo",
                "name_ru": f"{disp}: {ev_lower}",
                "event_or_cue": ev_lower,
                "trigger": f"событие {ev_lower}",
                "duration_ms": "300-1200" if event in ("HURT", "DEATH") else ("до 3000" if event in ("VICTORY", "DEFEAT") else "до 2000"),
                "variations": str(len(paths)),
                "bus": "VO",
                "priority": "1" if event in ("DEATH", "VICTORY", "DEFEAT", "LOW-HP", "ALLY-DOWN") else "3",
                "concurrency": "1 голос/приоритет/3000 глобально",
                "loop": "нет",
                "scope": "roster",
                "owner": owner,
                "source_plan": src_plan,
                "license": lic,
                "status": "in-game",
                "file": fpat,
                "de013_role": "",
                "notes": f"тексты - 04-vo-script.md{wordless_note}; {len(paths)} вариант(ов) в банке",
            })
        elif bid.startswith("MUS-MAP-"):
            m_map = re.match(r"^MUS-MAP-([A-Z0-9]+)-(L[12])$", bid)
            if not m_map:
                continue
            mkey, layer = m_map.groups()
            map_labels = {
                "BASKERVILLEMANOR": ("Baskerville Manor", "фа-диез минор; ~82 BPM; Google Flow Music 2026-11-30; HPSS L1/L2 -23 LUFS-I"),
                "SHERWOODFOREST": ("Sherwood Forest", "ре дорийский; ~105 BPM; Google Flow Music 2026-11-30; HPSS L1/L2 -23 LUFS-I"),
                "SOHO": ("Soho", "до минор; ~86 BPM; Google Flow Music 2026-11-30; HPSS L1/L2 -23 LUFS-I"),
            }
            m_owner, m_note = map_labels.get(mkey, (mkey.title(), "Google Flow Music 2026-11-30; L1/L2 -23 LUFS-I"))
            layer_ru = "слой манёвр" if layer == "L1" else "слой бой"
            row.update({
                "id": bid,
                "category": "music",
                "name_ru": f"Тема карты {m_owner}: {layer_ru}",
                "event_or_cue": "состояния партии (02 §2.4)",
                "trigger": "L1 со стинга начала партии; L2 по CUE-008",
                "duration_ms": "петля 24-32 такта ~70000",
                "variations": str(len(paths)),
                "bus": "Music",
                "priority": "1",
                "concurrency": "2 слоя/-/-",
                "loop": "да",
                "scope": "roster",
                "owner": m_owner,
                "source_plan": "google-flow-music",
                "license": "Google Flow Music (https://policies.google.com/terms, 2026-11-30)",
                "status": "in-game",
                "file": fpat,
                "de013_role": "",
                "notes": f"{m_note}; AU-S4: {len(paths)} вариант(ов) в банке",
            })
        elif bid.startswith("AMB-"):
            amb_meta = {
                "AMB-BASKERVILLEMANOR-BED": ("Baskerville Manor", "Baskerville Manor: ветер пустоши и ночной дождь", True, "loop", "96000"),
                "AMB-BASKERVILLEMANOR-FIREPLACE": ("Baskerville Manor", "Baskerville Manor: камин библиотеки", True, "loop", "30000"),
                "AMB-BASKERVILLEMANOR-HOUND": ("Baskerville Manor", "Baskerville Manor: далёкий вой пса на пустоши", False, "spot 80-175 с", "3500-4500"),
                "AMB-BASKERVILLEMANOR-CREAK": ("Baskerville Manor", "Baskerville Manor: скрип половиц и ставней", False, "spot 20-55 с", "1500-2000"),
                "AMB-BASKERVILLEMANOR-THUNDER": ("Baskerville Manor", "Baskerville Manor: далёкий раскат грома", False, "spot 55-135 с", "5000-6000"),
                "AMB-SHERWOODFOREST-BED": ("Sherwood Forest", "Sherwood Forest: шум дубовых крон и лесной воздух", True, "loop", "96000"),
                "AMB-SHERWOODFOREST-BROOK": ("Sherwood Forest", "Sherwood Forest: лесной ручей", True, "loop", "45000"),
                "AMB-SHERWOODFOREST-BIRDS": ("Sherwood Forest", "Sherwood Forest: лесные птицы", False, "spot 18-48 с", "1800-2600"),
                "AMB-SHERWOODFOREST-RUSTLE": ("Sherwood Forest", "Sherwood Forest: порыв ветра в листве", False, "spot 22-58 с", "2500-3300"),
                "AMB-SHERWOODFOREST-HORN": ("Sherwood Forest", "Sherwood Forest: далёкий охотничий рог", False, "spot 95-195 с", "4000-4500"),
                "AMB-SOHO-BED": ("Soho", "Soho: ночной туман и морось по брусчатке", True, "loop", "96000"),
                "AMB-SOHO-GASLAMP": ("Soho", "Soho: шипение газового фонаря", True, "loop", "30000"),
                "AMB-SOHO-CARRIAGE": ("Soho", "Soho: далёкий кэб и цокот копыт", False, "spot 25-65 с", "3200-4000"),
                "AMB-SOHO-CHIME": ("Soho", "Soho: далёкий бой часов в тумане", False, "spot 65-155 с", "5200-6000"),
                "AMB-SOHO-FOGHORN": ("Soho", "Soho: далёкий гудок с Темзы", False, "spot 85-185 с", "4900-5500"),
            }
            if bid not in amb_meta:
                continue
            m_owner, name_ru, is_loop, trig, dur = amb_meta[bid]
            row.update({
                "id": bid,
                "category": "ambience",
                "name_ru": name_ru,
                "event_or_cue": "окружение карты",
                "trigger": trig,
                "duration_ms": dur,
                "variations": str(len(paths)),
                "bus": "Ambience",
                "priority": "5",
                "concurrency": "3 точки на карту/PreventNew/-",
                "loop": "да" if is_loop else "нет",
                "scope": "roster",
                "owner": m_owner,
                "source_plan": "synth",
                "license": "собственный синтез агента",
                "status": "in-game",
                "file": fpat,
                "de013_role": "",
                "notes": f"tools/audio/amb_build.py; AU-S4: {len(paths)} вариант(ов) в банке",
            })
        else:
            continue

        rows.append(row)
        by_id[bid] = row
        added += 1

    # Write CSV with CRLF matching existing repo style
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=fieldnames, lineterminator="\r\n")
    writer.writeheader()
    writer.writerows(rows)
    csv_path.write_text(buf.getvalue(), encoding="utf-8")

    # Validate against UE SW_*.uasset files
    audio_root = repo / "unreal/Unmatched/Content/Audio"
    sw_files = sorted(
        p.relative_to(repo).as_posix()
        for p in audio_root.rglob("SW_*.uasset")
    )
    compiled = []
    for r in rows:
        rx = ue_pattern_re((r.get("file") or "").strip())
        if rx:
            spec = len((r.get("file") or "").replace("*", ""))
            compiled.append([r, rx, spec, 0])

    unregistered = []
    for sw in sw_files:
        best = None
        for item in compiled:
            if item[1].match(sw) and (best is None or item[2] > best[2]):
                best = item
        if best is not None:
            best[3] += 1
        else:
            unregistered.append(sw)

    missing_in_ue = [
        item[0]["id"]
        for item in compiled
        if item[3] == 0 and item[0].get("status") in ("in-game", "in-bank")
    ]
    print(
        f"03-sound-registry.csv: +{added} rows -> total {len(rows)} rows; "
        f"UE SW_* = {len(sw_files)}; missingInUe = {len(missing_in_ue)}; unregistered = {len(unregistered)}"
    )
    if missing_in_ue:
        print("  MISSING IN UE:", missing_in_ue[:20])
    if unregistered:
        print("  UNREGISTERED:", unregistered[:20])
    return len(rows), len(missing_in_ue), len(unregistered)


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo", default=".", help="Repository root")
    args = ap.parse_args(argv)
    repo = Path(args.repo).resolve()
    sync_vo_script(repo)
    _total, miss, unreg = sync_sound_registry(repo)
    if miss > 0 or unreg > 0:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
