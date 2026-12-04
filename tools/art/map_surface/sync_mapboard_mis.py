#!/usr/bin/env python3
"""Sync all MI_*_MapBoard MaterialInstanceConstant assets to S08ArtBoardProfiles.json mapGrade.

Usage:
  python -B tools/art/map_surface/sync_mapboard_mis.py --run-ue
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

try:
    import unreal as u  # type: ignore
except ImportError:
    u = None
if u is not None and not hasattr(u, "EditorAssetLibrary"):
    u = None

REPO = Path(__file__).resolve().parents[3]
UPROJECT = REPO / "unreal" / "Unmatched" / "Unmatched.uproject"
PROFILES_PATH = REPO / "unreal" / "Unmatched" / "Config" / "ArtBoards" / "S08ArtBoardProfiles.json"
DEFAULT_UE_CMD = Path(r"C:\Program Files\Epic Games\UE_5.9\Engine\Binaries\Win64\UnrealEditor-Cmd.exe")
NO_WINDOW = 0x08000000


def _check_ue_processes() -> int:
    try:
        out = subprocess.check_output(
            ["powershell", "-NoProfile", "-Command", "(Get-Process -Name 'UnrealEditor*','UnrealBuildTool*' -ErrorAction SilentlyContinue).Count"],
            text=True,
            creationflags=NO_WINDOW,
        ).strip()
        return int(out) if out.isdigit() else 0
    except Exception:
        return 0


def _wait_for_ue_zero(timeout_s: int = 600) -> None:
    t0 = time.monotonic()
    while True:
        n = _check_ue_processes()
        if n == 0:
            return
        if time.monotonic() - t0 > timeout_s:
            raise RuntimeError(f"Timed out waiting for UE_PROCESSES=0 (still {n})")
        time.sleep(5.0)


def sync_inside_ue() -> int:
    eal = u.EditorAssetLibrary
    mel = u.MaterialEditingLibrary
    doc = json.loads(PROFILES_PATH.read_text(encoding="utf-8"))
    lps = doc.get("lightProfiles") or {}

    updated = 0
    checked = 0
    errors: list[str] = []

    for b in doc.get("boards") or []:
        if b.get("surface") != "map-image":
            continue
        mi_path = (b.get("mapImage") or {}).get("materialInstance")
        if not mi_path:
            continue
        lp = lps.get(b.get("light")) or {}
        mg = lp.get("mapGrade")
        if not isinstance(mg, dict):
            continue
        mi = u.load_asset(mi_path)
        if mi is None:
            errors.append(f"Missing MI: {mi_path}")
            continue
        checked += 1

        scalars = {
            "NightEV": float(mg["nightEV"]),
            "NightSaturation": float(mg["nightSaturation"]),
            "Lift": float(mg["lift"]),
            "MaskSaturation": float(mg.get("maskSaturation", 1.0)),
            "LiftSaturation": float(mg.get("liftSaturation", 1.0)),
        }
        nt = mg.get("nightTintLinear") or [1.0, 1.0, 1.0]
        mit = mg.get("maskInverseTintLinear") or [1.0, 1.0, 1.0]
        vectors = {
            "NightTint": u.LinearColor(float(nt[0]), float(nt[1]), float(nt[2]), 1.0),
            "MaskInverseTint": u.LinearColor(float(mit[0]), float(mit[1]), float(mit[2]), 1.0),
        }

        changed = False
        for k, want in scalars.items():
            cur = mel.get_material_instance_scalar_parameter_value(mi, k)
            if abs(float(cur) - want) > 1e-4:
                mel.set_material_instance_scalar_parameter_value(mi, k, want)
                changed = True
        for k, want in vectors.items():
            cur = mel.get_material_instance_vector_parameter_value(mi, k)
            if (
                abs(float(cur.r) - float(want.r)) > 1e-4
                or abs(float(cur.g) - float(want.g)) > 1e-4
                or abs(float(cur.b) - float(want.b)) > 1e-4
            ):
                mel.set_material_instance_vector_parameter_value(mi, k, want)
                changed = True

        if changed:
            mel.update_material_instance(mi)
            eal.save_loaded_asset(mi, False)
            updated += 1
            u.log(f"[sync_mapboard_mis] updated {mi_path} ({b['id']})")

    u.log(f"[sync_mapboard_mis] DONE checked={checked} updated={updated} errors={len(errors)}")
    for e in errors:
        u.log_error(f"[sync_mapboard_mis] {e}")
    return 1 if errors else 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-ue", action="store_true")
    a, _ = ap.parse_known_args()
    if u is not None:
        return sync_inside_ue()
    if not a.run_ue:
        print("Pass --run-ue to run inside UnrealEditor-Cmd.exe")
        return 0
    _wait_for_ue_zero()
    log_path = REPO / "unreal" / "Unmatched" / "Saved" / "Logs" / "sync_mapboard_mis.log"
    script_arg = Path(__file__).resolve().as_posix()
    cmd = [
        str(DEFAULT_UE_CMD),
        str(UPROJECT),
        "-run=pythonscript",
        f"-script={script_arg}",
        "-unattended",
        "-nosplash",
        "-nullrhi",
        "-NoSound",
        f"-abslog={log_path}",
    ]
    t0 = time.monotonic()
    rc = subprocess.run(cmd, creationflags=NO_WINDOW).returncode
    dt = time.monotonic() - t0
    print(f"sync_mapboard_mis finished rc={rc} in {dt:.1f}s (log: {log_path})")
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
