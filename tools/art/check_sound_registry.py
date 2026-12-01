#!/usr/bin/env python3
"""Cross-check docs/game-design/audio/03-sound-registry.csv against S08AudioBankData.inl and UE Content/Audio (AUD-P1-36).

Checks:
  1. Every ID registered in S08AudioBankData.inl exists in 03-sound-registry.csv.
  2. Every /Game/Audio/... uasset referenced by S08AudioBankData.inl exists on disk.
  3. Every 'in-game' row in 03-sound-registry.csv with a /Game/Audio/... file path resolves
     to >=1 existing .uasset file on disk (supporting '*' wildcards) and is registered in S08AudioBankData.inl.

Usage:
  python tools/art/check_sound_registry.py [--repo <path>] [--json]
Exit code: 0 if no errors, 1 if mismatches found.
"""
from __future__ import annotations

import argparse
import csv
import fnmatch
import json
import re
import sys
from pathlib import Path

_TOOLS_DIR = Path(__file__).resolve().parents[1]
if str(_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_TOOLS_DIR))
from _common import repo_root  # noqa: E402

BANK_RE = re.compile(r'S08_AUDIO_BANK\(TEXT\("([^"]+)"\),\s*TEXT\("([^"]+)"\)\)')
INCLUDE_RE = re.compile(r'#include\s+"([^"]+\.inl)"')
BANK_INL_FILES = ("S08AudioBankData.inl", "S08StageMagicAudioBankData.inl")


def discover_bank_inls(s08_dir: Path) -> list[Path]:
    cpp = s08_dir / "S08AudioBank.cpp"
    if cpp.is_file():
        text = cpp.read_text(encoding="utf-8-sig", errors="replace")
        m = re.search(r"GBankRows\[\]\s*=\s*\{([^}]+)\}", text, re.S)
        if m:
            found = [s08_dir / inc for inc in INCLUDE_RE.findall(m.group(1)) if (s08_dir / inc).is_file()]
            if found:
                return found
    return [s08_dir / name for name in BANK_INL_FILES if (s08_dir / name).is_file()]


def parse_audio_bank(inl_paths: Path | list[Path]) -> dict[str, list[str]]:
    paths_list = [inl_paths] if isinstance(inl_paths, Path) else list(inl_paths)
    bank: dict[str, list[str]] = {}
    for inl_path in paths_list:
        text = inl_path.read_text(encoding="utf-8-sig", errors="replace")
        for m in BANK_RE.finditer(text):
            aid = m.group(1).strip()
            paths = [part.split(".")[0].strip() for part in m.group(2).split("|") if part.strip()]
            bank[aid] = paths
    return bank


def game_path_to_uasset(content_dir: Path, game_path: str) -> Path | None:
    if not game_path.startswith("/Game/"):
        return None
    rel = game_path[len("/Game/"):].split(".")[0]
    return content_dir / (rel + ".uasset")


def game_path_matches_csv_pattern(game_path: str, pattern: str) -> bool:
    if not pattern.startswith("/Game/"):
        return True
    gp = game_path.split(".")[0]
    pat = pattern.split(".")[0]
    if "*" in pat:
        return fnmatch.fnmatch(gp, pat)
    return gp == pat or re.fullmatch(re.escape(pat) + r"(?:_\d+)?", gp) is not None


def csv_pattern_matches_disk(content_dir: Path, pattern: str) -> bool:
    if not pattern.startswith("/Game/"):
        return True
    rel = pattern[len("/Game/"):].split(".")[0]
    if "*" not in rel:
        return (content_dir / (rel + ".uasset")).is_file()
    parent_rel, _, name_glob = rel.rpartition("/")
    parent_dir = content_dir / parent_rel if parent_rel else content_dir
    if not parent_dir.is_dir():
        return False
    want_glob = name_glob + ".uasset"
    return any(fnmatch.fnmatch(entry.name, want_glob) for entry in parent_dir.iterdir() if entry.is_file())


def check_sound_registry(repo: Path) -> dict:
    csv_path = repo / "docs/game-design/audio/03-sound-registry.csv"
    s08_dir = repo / "unreal/Unmatched/Source/Unmatched/S08"
    inl_paths = discover_bank_inls(s08_dir)
    content_dir = repo / "unreal/Unmatched/Content"

    bank = parse_audio_bank(inl_paths)
    with csv_path.open(encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh))
    csv_by_id = {r["id"].strip(): r for r in rows if r.get("id", "").strip()}

    missing_in_csv = sorted(set(bank) - set(csv_by_id))
    missing_bank_uassets: list[str] = []
    bank_path_pattern_mismatch: list[str] = []
    for aid, paths in sorted(bank.items()):
        csv_file = (csv_by_id.get(aid, {}).get("file") or "").strip()
        for gp in paths:
            disk = game_path_to_uasset(content_dir, gp)
            if disk is not None and not disk.is_file():
                missing_bank_uassets.append(f"{aid}: {gp}")
            if csv_file.startswith("/Game/") and not game_path_matches_csv_pattern(gp, csv_file):
                bank_path_pattern_mismatch.append(f"{aid}: bank {gp} !~ csv {csv_file}")

    csv_ingame_not_in_bank: list[str] = []
    csv_ingame_missing_uasset: list[str] = []
    for aid, row in sorted(csv_by_id.items()):
        status = (row.get("status") or "").strip().lower()
        file_col = (row.get("file") or "").strip()
        if status != "in-game":
            continue
        if aid not in bank:
            csv_ingame_not_in_bank.append(aid)
        if file_col.startswith("/Game/") and not csv_pattern_matches_disk(content_dir, file_col):
            csv_ingame_missing_uasset.append(f"{aid}: {file_col}")

    ok = not (
        missing_in_csv
        or missing_bank_uassets
        or bank_path_pattern_mismatch
        or csv_ingame_not_in_bank
        or csv_ingame_missing_uasset
    )
    return {
        "ok": ok,
        "counts": {
            "bankIds": len(bank),
            "csvRows": len(rows),
            "missingInCsv": len(missing_in_csv),
            "missingBankUassets": len(missing_bank_uassets),
            "bankPathPatternMismatch": len(bank_path_pattern_mismatch),
            "csvIngameNotInBank": len(csv_ingame_not_in_bank),
            "csvIngameMissingUasset": len(csv_ingame_missing_uasset),
        },
        "missingInCsv": missing_in_csv,
        "missingBankUassets": missing_bank_uassets,
        "bankPathPatternMismatch": bank_path_pattern_mismatch,
        "csvIngameNotInBank": csv_ingame_not_in_bank,
        "csvIngameMissingUasset": csv_ingame_missing_uasset,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--repo", type=Path, default=repo_root(Path(__file__)))
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    res = check_sound_registry(args.repo)
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        c = res["counts"]
        print(
            f"SOUND_REGISTRY {'PASS' if res['ok'] else 'FAIL'} "
            f"bank={c['bankIds']} csv={c['csvRows']} "
            f"missing_in_csv={c['missingInCsv']} missing_bank_uasset={c['missingBankUassets']} "
            f"pattern_mismatch={c['bankPathPatternMismatch']} "
            f"ingame_not_in_bank={c['csvIngameNotInBank']} ingame_missing_uasset={c['csvIngameMissingUasset']}"
        )
        for label, key in (
            ("missing in CSV", "missingInCsv"),
            ("missing bank uasset", "missingBankUassets"),
            ("bank/CSV pattern mismatch", "bankPathPatternMismatch"),
            ("in-game CSV not in bank", "csvIngameNotInBank"),
            ("in-game CSV missing uasset", "csvIngameMissingUasset"),
        ):
            for item in res[key][:15]:
                print(f"  - [{label}] {item}")
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
