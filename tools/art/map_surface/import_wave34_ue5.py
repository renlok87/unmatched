#!/usr/bin/env python3
"""UE 5.9 Importer for Stage E Large Co-op Frame & Tray (SM_MapFrame002_LG, SM_EnvTray_T2_LG),
Wave 3/4 Unique Assets (/Game/EnvKit/MapKitLibrary/Wave34/),
and all 19 Wave 3/4 Custom Themed M_EnvGround Materials (/Game/EnvKit/Ground/MI_EnvGround_<Map>).

Modes:
  Plain Python launcher (checks UE_PROCESSES=0, runs headless UnrealEditor-Cmd.exe):
    python -B tools/art/map_surface/import_wave34_ue5.py --run-ue [--frame-only] [--grounds-only] [--assets-only] [--force]
  Plain Python prep/check only:
    python -B tools/art/map_surface/import_wave34_ue5.py --prep-only
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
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
FRAME_REPORT_IN = REPO / "art" / "mapkit-library" / "wave34" / "frame" / "frame_tray_build_report.json"
WAVE34_REPORT_IN = REPO / "docs" / "art-pipeline" / "map-kits" / "wave34-assets-report.json"
WAVE34_UE5_REPORT_OUT = REPO / "docs" / "art-pipeline" / "map-kits" / "wave34-ue5-import-report.json"
GROUND_STAGING = REPO / "unreal" / "Unmatched" / "Saved" / "EnvKit" / "GroundSources" / "Wave34"

UE_WAVE34_ROOT = "/Game/EnvKit/MapKitLibrary/Wave34"
UE_FRAME_FOLDER = f"{UE_WAVE34_ROOT}/Frame"
MASTER_OPAQUE = "/Game/EnvKit/MapKitLibrary/StarterCC0/Masters/M_MK_StarterPBR"
MASTER_MASKED = "/Game/EnvKit/MapKitLibrary/StarterCC0/Masters/M_MK_StarterPBR_Masked"
MASTER_TRANSLUCENT = "/Game/EnvKit/MapKitLibrary/StarterCC0/Masters/M_MK_StarterPBR_Translucent"
TRAY_T2B_MASTER = "/Game/PipelineCandidates/TableBase/T2b/M_TableBase_T2b"
DEFAULT_TEX = {
    "BC": "/Game/UM/Materials/Textures/T_UM_Default_BC",
    "N": "/Game/UM/Materials/Textures/T_UM_Default_N",
    "ORM": "/Game/UM/Materials/Textures/T_UM_Default_ORM",
}

GROUND_MASTER = "/Game/EnvKit/Ground/M_EnvGround"
GROUND_ROOT = "/Game/EnvKit/Ground"
GROUND_SETS_ROOT = "/Game/EnvKit/Ground/Sets"
WATER_RIPPLE_N = f"{GROUND_SETS_ROOT}/T_Ground_WaterRipple_N"

SHA_TAG = "Wave34SourceSha256"
NO_WINDOW = 0x08000000
DEFAULT_UE_CMD = Path(r"C:\Program Files\Epic Games\UE_5.9\Engine\Binaries\Win64\UnrealEditor-Cmd.exe")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def rel_posix(path: Path) -> str:
    try:
        return path.resolve().relative_to(REPO.resolve()).as_posix()
    except ValueError:
        return path.resolve().as_posix()


def clean_ident(s: str) -> str:
    return re.sub(r"[^A-Za-z0-9_]+", "_", s).strip("_") or "Asset"


def pascal_name(s: str) -> str:
    parts = re.split(r"[^A-Za-z0-9]+", s)
    return "".join(p[:1].upper() + p[1:] for p in parts if p)


def _fbm_noise(xx, yy, seed: int, scale: float = 220.0):
    import numpy as np
    rng = np.random.default_rng(seed)
    out = np.zeros_like(xx, dtype=np.float64)
    amp = 0.55
    freq = 1.0 / scale
    for _ in range(4):
        ang = rng.uniform(0, 2 * math.pi)
        px = rng.uniform(0, 100)
        py = rng.uniform(0, 100)
        rx = xx * math.cos(ang) - yy * math.sin(ang)
        ry = xx * math.sin(ang) + yy * math.cos(ang)
        v = 0.5 + 0.5 * np.sin(rx * freq * 2.0 * math.pi + px) * np.cos(ry * freq * 2.0 * math.pi + py)
        v2 = 0.5 + 0.5 * np.sin((rx * 0.7 + ry * 0.7) * freq * 2.3 * math.pi + py)
        out += amp * (0.6 * v + 0.4 * v2)
        amp *= 0.5
        freq *= 2.07
    return (out - out.min()) / max(1e-6, out.max() - out.min())


def _smoothstep(edge0, edge1, x):
    import numpy as np
    t = np.clip((x - edge0) / np.maximum(1e-6, edge1 - edge0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


# All 19 Wave 3 + Wave 4 Custom Ground Specs
T2_RECT = [-820.0, -560.0, 820.0, 470.0]
T2LG_RECT = [-920.0, -660.0, 920.0, 560.0]

WAVE34_GROUND_SPECS: dict[str, dict[str, Any]] = {
    "heorot": {
        "mapName": "Heorot",
        "seed": 3401,
        "splatRect": T2_RECT,
        "frameHalf": [469.67, 271.33],
        "layers": [
            {"set": "Ground055S", "tileUU": 175.0, "tint": [0.74, 0.80, 0.90, 0.40], "heightBlend": 0.45},
            {"set": "Ground076", "tileUU": 160.0, "tint": [0.42, 0.36, 0.32, 0.78], "heightBlend": 0.75},
            {"set": "Planks023A", "tileUU": 140.0, "tint": [0.54, 0.38, 0.25, 0.85], "heightBlend": 0.55},
            {"set": "Gravel021", "tileUU": 150.0, "tint": [0.48, 0.50, 0.55, 0.65], "heightBlend": 0.70},
        ],
        "waterMode": "south-shore",
        "waterColor": [0.015, 0.045, 0.095, 0.82],
        "waterFoam": [0.70, 0.78, 0.88, 0.52],
        "waterSurface": [0.06, 0.35, 0.52, 0.20],
        "accent": {"petalSizeUU": 0.0, "color": [0.62, 0.70, 0.82, 1.0], "opacity": 0.30, "carpet": 0.0},
        "nightEV": -0.35,
        "nightSaturation": 0.84,
        "nightTint": [0.88, 0.94, 1.08, 1.0],
        "edgeTint": [0.18, 0.22, 0.32, 0.78],
    },
    "hanging-gardens": {
        "mapName": "HangingGardens",
        "seed": 3402,
        "splatRect": T2_RECT,
        "frameHalf": [469.67, 312.67],
        "layers": [
            {"set": "Tiles143", "tileUU": 155.0, "tint": [0.82, 0.68, 0.48, 0.88], "heightBlend": 0.40},
            {"set": "Moss002", "tileUU": 130.0, "tint": [0.36, 0.58, 0.34, 0.92], "heightBlend": 0.85},
            {"set": "Grass005", "tileUU": 145.0, "tint": [0.44, 0.62, 0.32, 0.90], "heightBlend": 0.80},
            {"set": "Ground055S", "tileUU": 170.0, "tint": [0.80, 0.65, 0.45, 0.85], "heightBlend": 0.60},
        ],
        "waterMode": "aqueduct-pools",
        "waterColor": [0.018, 0.095, 0.145, 0.86],
        "waterFoam": [0.68, 0.78, 0.82, 0.55],
        "waterSurface": [0.05, 0.44, 0.56, 0.38],
        "accent": {"petalSizeUU": 7.0, "color": [0.92, 0.58, 0.32, 1.0], "opacity": 0.55, "carpet": 0.22},
        "nightEV": -0.22,
        "nightSaturation": 0.92,
        "nightTint": [1.06, 0.96, 0.86, 1.0],
        "edgeTint": [0.24, 0.20, 0.18, 0.68],
    },
    "king-solomons-mine": {
        "mapName": "KingSolomonsMine",
        "seed": 3403,
        "splatRect": T2_RECT,
        "frameHalf": [469.67, 271.33],
        "layers": [
            {"set": "Ground076", "tileUU": 155.0, "tint": [0.40, 0.34, 0.30, 0.82], "heightBlend": 0.50},
            {"set": "Gravel021", "tileUU": 140.0, "tint": [0.54, 0.46, 0.36, 0.82], "heightBlend": 0.75},
            {"set": "Tiles143", "tileUU": 165.0, "tint": [0.46, 0.42, 0.38, 0.75], "heightBlend": 0.60},
            {"set": "Planks023A", "tileUU": 130.0, "tint": [0.48, 0.36, 0.24, 0.85], "heightBlend": 0.55},
        ],
        "waterMode": "south-shore",
        "waterColor": [0.012, 0.055, 0.075, 0.84],
        "waterFoam": [0.52, 0.62, 0.64, 0.40],
        "waterSurface": [0.06, 0.40, 0.50, 0.28],
        "accent": {"petalSizeUU": 0.0, "color": [0.75, 0.58, 0.30, 1.0], "opacity": 0.35, "carpet": 0.0},
        "nightEV": -0.32,
        "nightSaturation": 0.88,
        "nightTint": [1.02, 0.94, 0.86, 1.0],
        "edgeTint": [0.14, 0.12, 0.12, 0.85],
    },
    "raptor-paddock": {
        "mapName": "RaptorPaddock",
        "seed": 3404,
        "splatRect": T2_RECT,
        "frameHalf": [469.67, 271.33],
        "layers": [
            {"set": "Ground076", "tileUU": 150.0, "tint": [0.36, 0.34, 0.26, 0.86], "heightBlend": 0.50},
            {"set": "Moss002", "tileUU": 125.0, "tint": [0.30, 0.48, 0.26, 0.94], "heightBlend": 0.85},
            {"set": "Grass005", "tileUU": 140.0, "tint": [0.34, 0.50, 0.28, 0.90], "heightBlend": 0.80},
            {"set": "Gravel021", "tileUU": 145.0, "tint": [0.46, 0.44, 0.40, 0.72], "heightBlend": 0.70},
        ],
        "waterMode": "none",
        "waterColor": [0.015, 0.045, 0.04, 0.6],
        "waterFoam": [0.5, 0.5, 0.5, 0.0],
        "waterSurface": [0.08, 0.30, 0.45, 0.0],
        "accent": {"petalSizeUU": 0.0, "color": [0.30, 0.36, 0.26, 1.0], "opacity": 0.50, "carpet": 0.0},
        "nightEV": -0.34,
        "nightSaturation": 0.88,
        "nightTint": [0.88, 0.98, 0.92, 1.0],
        "edgeTint": [0.14, 0.20, 0.16, 0.80],
    },
    "t-rex-paddock": {
        "mapName": "TRexPaddock",
        "seed": 3405,
        "splatRect": T2_RECT,
        "frameHalf": [469.67, 271.33],
        "layers": [
            {"set": "Ground076", "tileUU": 150.0, "tint": [0.32, 0.30, 0.25, 0.84], "heightBlend": 0.50},
            {"set": "Gravel021", "tileUU": 140.0, "tint": [0.42, 0.44, 0.44, 0.75], "heightBlend": 0.75},
            {"set": "Moss002", "tileUU": 130.0, "tint": [0.26, 0.42, 0.25, 0.92], "heightBlend": 0.85},
            {"set": "Tiles143", "tileUU": 165.0, "tint": [0.44, 0.46, 0.48, 0.65], "heightBlend": 0.60},
        ],
        "waterMode": "rain-puddles",
        "waterColor": [0.015, 0.032, 0.048, 0.75],
        "waterFoam": [0.45, 0.50, 0.55, 0.20],
        "waterSurface": [0.05, 0.45, 0.48, 0.15],
        "accent": {"petalSizeUU": 0.0, "color": [0.28, 0.32, 0.34, 1.0], "opacity": 0.58, "carpet": 0.0},
        "nightEV": -0.38,
        "nightSaturation": 0.82,
        "nightTint": [0.84, 0.92, 1.06, 1.0],
        "edgeTint": [0.12, 0.16, 0.22, 0.84],
    },
    "hells-kitchen": {
        "mapName": "HellsKitchen",
        "seed": 3406,
        "splatRect": T2_RECT,
        "frameHalf": [469.67, 312.67],
        "layers": [
            {"set": "Gravel021", "tileUU": 135.0, "tint": [0.32, 0.32, 0.36, 0.65], "heightBlend": 0.45},
            {"set": "Tiles143", "tileUU": 150.0, "tint": [0.44, 0.42, 0.44, 0.68], "heightBlend": 0.65},
            {"set": "Ground076", "tileUU": 160.0, "tint": [0.36, 0.28, 0.26, 0.75], "heightBlend": 0.70},
            {"set": "Planks023A", "tileUU": 140.0, "tint": [0.40, 0.32, 0.28, 0.72], "heightBlend": 0.55},
        ],
        "waterMode": "rain-puddles",
        "waterColor": [0.025, 0.022, 0.045, 0.72],
        "waterFoam": [0.45, 0.40, 0.45, 0.15],
        "waterSurface": [0.04, 0.48, 0.42, 0.18],
        "accent": {"petalSizeUU": 0.0, "color": [0.35, 0.28, 0.32, 1.0], "opacity": 0.55, "carpet": 0.0},
        "nightEV": -0.34,
        "nightSaturation": 0.85,
        "nightTint": [0.98, 0.88, 1.06, 1.0],
        "edgeTint": [0.16, 0.12, 0.20, 0.82],
    },
    "helicarrier": {
        "mapName": "Helicarrier",
        "seed": 3407,
        "splatRect": T2_RECT,
        "frameHalf": [469.67, 312.67],
        "layers": [
            {"set": "Tiles143", "tileUU": 160.0, "tint": [0.42, 0.46, 0.54, 0.60], "heightBlend": 0.30},
            {"set": "Gravel021", "tileUU": 130.0, "tint": [0.34, 0.38, 0.46, 0.58], "heightBlend": 0.60},
            {"set": "Ground076", "tileUU": 170.0, "tint": [0.28, 0.32, 0.40, 0.55], "heightBlend": 0.65},
            {"set": "Tiles143", "tileUU": 110.0, "tint": [0.62, 0.66, 0.74, 0.52], "heightBlend": 0.40},
        ],
        "waterMode": "none",
        "waterColor": [0.04, 0.08, 0.14, 0.6],
        "waterFoam": [0.6, 0.6, 0.6, 0.0],
        "waterSurface": [0.10, 0.45, 0.30, 0.0],
        "accent": {"petalSizeUU": 0.0, "color": [0.45, 0.58, 0.78, 1.0], "opacity": 0.35, "carpet": 0.0},
        "nightEV": -0.25,
        "nightSaturation": 0.82,
        "nightTint": [0.88, 0.95, 1.12, 1.0],
        "edgeTint": [0.18, 0.24, 0.36, 0.75],
    },
    "navy-pier": {
        "mapName": "NavyPier",
        "seed": 3408,
        "splatRect": T2_RECT,
        "frameHalf": [469.67, 312.67],
        "layers": [
            {"set": "Planks023A", "tileUU": 140.0, "tint": [0.54, 0.46, 0.38, 0.78], "heightBlend": 0.40},
            {"set": "Tiles143", "tileUU": 160.0, "tint": [0.56, 0.56, 0.60, 0.68], "heightBlend": 0.55},
            {"set": "Gravel021", "tileUU": 145.0, "tint": [0.46, 0.46, 0.50, 0.65], "heightBlend": 0.65},
            {"set": "Ground076", "tileUU": 160.0, "tint": [0.38, 0.38, 0.42, 0.70], "heightBlend": 0.70},
        ],
        "waterMode": "pier-3sides",
        "waterColor": [0.014, 0.048, 0.105, 0.88],
        "waterFoam": [0.64, 0.72, 0.82, 0.52],
        "waterSurface": [0.05, 0.42, 0.58, 0.30],
        "accent": {"petalSizeUU": 0.0, "color": [0.55, 0.60, 0.68, 1.0], "opacity": 0.32, "carpet": 0.0},
        "nightEV": -0.30,
        "nightSaturation": 0.86,
        "nightTint": [0.90, 0.94, 1.08, 1.0],
        "edgeTint": [0.16, 0.22, 0.34, 0.74],
    },
    "sanctum-sanctorum": {
        "mapName": "SanctumSanctorum",
        "seed": 3409,
        "splatRect": T2_RECT,
        "frameHalf": [469.67, 312.67],
        "layers": [
            {"set": "Tiles143", "tileUU": 150.0, "tint": [0.46, 0.42, 0.48, 0.78], "heightBlend": 0.40},
            {"set": "Planks023A", "tileUU": 135.0, "tint": [0.48, 0.30, 0.24, 0.88], "heightBlend": 0.55},
            {"set": "Moss002", "tileUU": 130.0, "tint": [0.30, 0.40, 0.38, 0.82], "heightBlend": 0.75},
            {"set": "Gravel021", "tileUU": 145.0, "tint": [0.42, 0.38, 0.44, 0.75], "heightBlend": 0.65},
        ],
        "waterMode": "none",
        "waterColor": [0.04, 0.03, 0.10, 0.6],
        "waterFoam": [0.6, 0.5, 0.8, 0.0],
        "waterSurface": [0.08, 0.32, 0.40, 0.0],
        "accent": {"petalSizeUU": 0.0, "color": [0.48, 0.34, 0.62, 1.0], "opacity": 0.40, "carpet": 0.0},
        "nightEV": -0.34,
        "nightSaturation": 0.88,
        "nightTint": [0.94, 0.90, 1.10, 1.0],
        "edgeTint": [0.18, 0.14, 0.28, 0.80],
    },
    "the-raft": {
        "mapName": "TheRaft",
        "seed": 3410,
        "splatRect": T2_RECT,
        "frameHalf": [469.67, 312.67],
        "layers": [
            {"set": "Tiles143", "tileUU": 155.0, "tint": [0.36, 0.40, 0.46, 0.62], "heightBlend": 0.35},
            {"set": "Gravel021", "tileUU": 135.0, "tint": [0.32, 0.36, 0.42, 0.60], "heightBlend": 0.60},
            {"set": "Ground076", "tileUU": 160.0, "tint": [0.28, 0.32, 0.38, 0.62], "heightBlend": 0.70},
            {"set": "Tiles143", "tileUU": 115.0, "tint": [0.50, 0.54, 0.60, 0.55], "heightBlend": 0.45},
        ],
        "waterMode": "island-ring",
        "waterColor": [0.010, 0.036, 0.072, 0.90],
        "waterFoam": [0.66, 0.74, 0.82, 0.65],
        "waterSurface": [0.05, 0.42, 0.62, 0.25],
        "accent": {"petalSizeUU": 0.0, "color": [0.35, 0.44, 0.56, 1.0], "opacity": 0.42, "carpet": 0.0},
        "nightEV": -0.36,
        "nightSaturation": 0.82,
        "nightTint": [0.84, 0.92, 1.10, 1.0],
        "edgeTint": [0.12, 0.18, 0.28, 0.80],
    },
    "kaer-morhen": {
        "mapName": "KaerMorhen",
        "seed": 3411,
        "splatRect": T2_RECT,
        "frameHalf": [469.67, 312.67],
        "layers": [
            {"set": "Tiles143", "tileUU": 165.0, "tint": [0.46, 0.48, 0.52, 0.72], "heightBlend": 0.45},
            {"set": "Gravel021", "tileUU": 145.0, "tint": [0.44, 0.44, 0.46, 0.72], "heightBlend": 0.75},
            {"set": "Moss002", "tileUU": 135.0, "tint": [0.34, 0.44, 0.32, 0.85], "heightBlend": 0.85},
            {"set": "Ground055S", "tileUU": 180.0, "tint": [0.72, 0.76, 0.84, 0.45], "heightBlend": 0.65},
        ],
        "waterMode": "none",
        "waterColor": [0.02, 0.04, 0.08, 0.6],
        "waterFoam": [0.6, 0.6, 0.6, 0.0],
        "waterSurface": [0.06, 0.28, 0.45, 0.0],
        "accent": {"petalSizeUU": 0.0, "color": [0.54, 0.58, 0.64, 1.0], "opacity": 0.35, "carpet": 0.0},
        "nightEV": -0.34,
        "nightSaturation": 0.82,
        "nightTint": [0.88, 0.92, 1.06, 1.0],
        "edgeTint": [0.16, 0.18, 0.26, 0.80],
    },
    "fayrlund-forest": {
        "mapName": "FayrlundForest",
        "seed": 3412,
        "splatRect": T2_RECT,
        "frameHalf": [469.67, 312.67],
        "layers": [
            {"set": "Ground076", "tileUU": 155.0, "tint": [0.36, 0.32, 0.24, 0.86], "heightBlend": 0.50},
            {"set": "Moss002", "tileUU": 125.0, "tint": [0.30, 0.46, 0.28, 0.92], "heightBlend": 0.85},
            {"set": "Grass005", "tileUU": 140.0, "tint": [0.38, 0.48, 0.26, 0.88], "heightBlend": 0.80},
            {"set": "Gravel021", "tileUU": 145.0, "tint": [0.44, 0.40, 0.34, 0.78], "heightBlend": 0.70},
        ],
        "waterMode": "south-shore",
        "waterColor": [0.015, 0.045, 0.065, 0.80],
        "waterFoam": [0.56, 0.64, 0.62, 0.40],
        "waterSurface": [0.06, 0.34, 0.50, 0.20],
        "accent": {"petalSizeUU": 8.0, "color": [0.76, 0.54, 0.24, 1.0], "opacity": 0.58, "carpet": 0.24},
        "nightEV": -0.34,
        "nightSaturation": 0.88,
        "nightTint": [0.92, 0.96, 1.04, 1.0],
        "edgeTint": [0.14, 0.18, 0.16, 0.82],
    },
    "streets-of-novigrad": {
        "mapName": "StreetsOfNovigrad",
        "seed": 3413,
        "splatRect": T2_RECT,
        "frameHalf": [469.67, 312.67],
        "layers": [
            {"set": "Gravel021", "tileUU": 135.0, "tint": [0.48, 0.44, 0.40, 0.80], "heightBlend": 0.45},
            {"set": "Tiles143", "tileUU": 150.0, "tint": [0.54, 0.48, 0.42, 0.80], "heightBlend": 0.65},
            {"set": "Planks023A", "tileUU": 135.0, "tint": [0.46, 0.34, 0.24, 0.86], "heightBlend": 0.55},
            {"set": "Moss002", "tileUU": 130.0, "tint": [0.34, 0.42, 0.30, 0.82], "heightBlend": 0.75},
        ],
        "waterMode": "south-shore",
        "waterColor": [0.016, 0.042, 0.072, 0.84],
        "waterFoam": [0.54, 0.58, 0.62, 0.42],
        "waterSurface": [0.06, 0.38, 0.52, 0.24],
        "accent": {"petalSizeUU": 0.0, "color": [0.46, 0.38, 0.32, 1.0], "opacity": 0.40, "carpet": 0.0},
        "nightEV": -0.30,
        "nightSaturation": 0.88,
        "nightTint": [1.02, 0.94, 0.90, 1.0],
        "edgeTint": [0.18, 0.16, 0.20, 0.78],
    },
    "naglfar": {
        "mapName": "Naglfar",
        "seed": 3414,
        "splatRect": T2_RECT,
        "frameHalf": [469.67, 312.67],
        "layers": [
            {"set": "Planks023A", "tileUU": 135.0, "tint": [0.34, 0.38, 0.46, 0.72], "heightBlend": 0.45},
            {"set": "Ground055S", "tileUU": 165.0, "tint": [0.66, 0.78, 0.94, 0.48], "heightBlend": 0.65},
            {"set": "Ground076", "tileUU": 155.0, "tint": [0.28, 0.34, 0.44, 0.70], "heightBlend": 0.70},
            {"set": "Gravel021", "tileUU": 140.0, "tint": [0.48, 0.56, 0.68, 0.60], "heightBlend": 0.65},
        ],
        "waterMode": "island-ring",
        "waterColor": [0.012, 0.045, 0.095, 0.92],
        "waterFoam": [0.72, 0.84, 0.96, 0.68],
        "waterSurface": [0.05, 0.44, 0.64, 0.32],
        "accent": {"petalSizeUU": 0.0, "color": [0.55, 0.74, 0.95, 1.0], "opacity": 0.40, "carpet": 0.0},
        "nightEV": -0.36,
        "nightSaturation": 0.86,
        "nightTint": [0.80, 0.92, 1.15, 1.0],
        "edgeTint": [0.12, 0.20, 0.34, 0.80],
    },
    "sunnydale-high": {
        "mapName": "SunnydaleHigh",
        "seed": 3415,
        "splatRect": T2_RECT,
        "frameHalf": [469.67, 312.67],
        "layers": [
            {"set": "Tiles143", "tileUU": 155.0, "tint": [0.68, 0.58, 0.48, 0.80], "heightBlend": 0.40},
            {"set": "Grass005", "tileUU": 140.0, "tint": [0.36, 0.52, 0.32, 0.88], "heightBlend": 0.80},
            {"set": "Gravel021", "tileUU": 145.0, "tint": [0.54, 0.50, 0.46, 0.74], "heightBlend": 0.65},
            {"set": "Ground076", "tileUU": 160.0, "tint": [0.42, 0.36, 0.32, 0.78], "heightBlend": 0.70},
        ],
        "waterMode": "none",
        "waterColor": [0.02, 0.04, 0.08, 0.6],
        "waterFoam": [0.6, 0.6, 0.6, 0.0],
        "waterSurface": [0.06, 0.30, 0.45, 0.0],
        "accent": {"petalSizeUU": 0.0, "color": [0.50, 0.42, 0.48, 1.0], "opacity": 0.30, "carpet": 0.0},
        "nightEV": -0.28,
        "nightSaturation": 0.88,
        "nightTint": [0.98, 0.92, 1.04, 1.0],
        "edgeTint": [0.20, 0.18, 0.28, 0.74],
    },
    "the-bronze": {
        "mapName": "TheBronze",
        "seed": 3416,
        "splatRect": T2_RECT,
        "frameHalf": [469.67, 312.67],
        "layers": [
            {"set": "Gravel021", "tileUU": 140.0, "tint": [0.34, 0.32, 0.38, 0.68], "heightBlend": 0.45},
            {"set": "Tiles143", "tileUU": 150.0, "tint": [0.42, 0.38, 0.46, 0.70], "heightBlend": 0.60},
            {"set": "Planks023A", "tileUU": 135.0, "tint": [0.46, 0.30, 0.26, 0.85], "heightBlend": 0.55},
            {"set": "Ground076", "tileUU": 160.0, "tint": [0.32, 0.28, 0.34, 0.72], "heightBlend": 0.70},
        ],
        "waterMode": "none",
        "waterColor": [0.03, 0.02, 0.06, 0.6],
        "waterFoam": [0.5, 0.5, 0.5, 0.0],
        "waterSurface": [0.06, 0.36, 0.40, 0.0],
        "accent": {"petalSizeUU": 0.0, "color": [0.52, 0.26, 0.46, 1.0], "opacity": 0.38, "carpet": 0.0},
        "nightEV": -0.34,
        "nightSaturation": 0.90,
        "nightTint": [0.96, 0.88, 1.08, 1.0],
        "edgeTint": [0.16, 0.12, 0.24, 0.82],
    },
    "santas-workshop": {
        "mapName": "SantasWorkshop",
        "seed": 3417,
        "splatRect": T2_RECT,
        "frameHalf": [469.67, 312.67],
        "layers": [
            {"set": "Ground055S", "tileUU": 175.0, "tint": [0.80, 0.86, 0.96, 0.36], "heightBlend": 0.40},
            {"set": "Planks023A", "tileUU": 135.0, "tint": [0.64, 0.36, 0.24, 0.90], "heightBlend": 0.55},
            {"set": "Tiles143", "tileUU": 150.0, "tint": [0.66, 0.68, 0.76, 0.62], "heightBlend": 0.65},
            {"set": "Moss002", "tileUU": 130.0, "tint": [0.24, 0.46, 0.30, 0.90], "heightBlend": 0.75},
        ],
        "waterMode": "none",
        "waterColor": [0.02, 0.06, 0.12, 0.6],
        "waterFoam": [0.8, 0.85, 0.9, 0.0],
        "waterSurface": [0.08, 0.30, 0.45, 0.0],
        "accent": {"petalSizeUU": 6.5, "color": [0.92, 0.95, 1.0, 1.0], "opacity": 0.55, "carpet": 0.20},
        "nightEV": -0.26,
        "nightSaturation": 0.88,
        "nightTint": [0.94, 0.96, 1.08, 1.0],
        "edgeTint": [0.18, 0.24, 0.38, 0.74],
    },
    "mcminnville-or": {
        "mapName": "McMinnvilleOR",
        "seed": 3418,
        "splatRect": T2LG_RECT,
        "frameHalf": [569.67, 401.00],
        "layers": [
            {"set": "Grass005", "tileUU": 155.0, "tint": [0.42, 0.50, 0.30, 0.86], "heightBlend": 0.45},
            {"set": "Ground076", "tileUU": 165.0, "tint": [0.46, 0.38, 0.28, 0.84], "heightBlend": 0.75},
            {"set": "Gravel021", "tileUU": 145.0, "tint": [0.54, 0.50, 0.44, 0.74], "heightBlend": 0.70},
            {"set": "Moss002", "tileUU": 140.0, "tint": [0.34, 0.46, 0.28, 0.88], "heightBlend": 0.80},
        ],
        "waterMode": "none",
        "waterColor": [0.02, 0.06, 0.05, 0.6],
        "waterFoam": [0.5, 0.6, 0.5, 0.0],
        "waterSurface": [0.06, 0.28, 0.45, 0.0],
        "accent": {"petalSizeUU": 0.0, "color": [0.36, 0.62, 0.42, 1.0], "opacity": 0.28, "carpet": 0.0},
        "nightEV": -0.30,
        "nightSaturation": 0.86,
        "nightTint": [0.90, 0.98, 1.04, 1.0],
        "edgeTint": [0.14, 0.22, 0.20, 0.78],
    },
    "point-pleasant": {
        "mapName": "PointPleasant",
        "seed": 3419,
        "splatRect": T2LG_RECT,
        "frameHalf": [569.67, 401.00],
        "layers": [
            {"set": "Ground076", "tileUU": 165.0, "tint": [0.34, 0.36, 0.32, 0.80], "heightBlend": 0.45},
            {"set": "Gravel021", "tileUU": 145.0, "tint": [0.42, 0.44, 0.48, 0.72], "heightBlend": 0.70},
            {"set": "Moss002", "tileUU": 135.0, "tint": [0.28, 0.44, 0.30, 0.88], "heightBlend": 0.82},
            {"set": "Tiles143", "tileUU": 160.0, "tint": [0.40, 0.42, 0.46, 0.68], "heightBlend": 0.60},
        ],
        "waterMode": "ohio-river-lg",
        "waterColor": [0.012, 0.044, 0.088, 0.88],
        "waterFoam": [0.60, 0.68, 0.76, 0.52],
        "waterSurface": [0.05, 0.42, 0.58, 0.28],
        "accent": {"petalSizeUU": 0.0, "color": [0.58, 0.24, 0.24, 1.0], "opacity": 0.30, "carpet": 0.0},
        "nightEV": -0.34,
        "nightSaturation": 0.85,
        "nightTint": [0.88, 0.92, 1.08, 1.0],
        "edgeTint": [0.14, 0.16, 0.26, 0.80],
    },
}


def generate_ground_splat_aux(slug: str, spec: dict[str, Any], out_dir: Path, size: int = 512) -> dict[str, Any]:
    import numpy as np
    from PIL import Image
    out_dir.mkdir(parents=True, exist_ok=True)
    x0, y0, x1, y1 = spec["splatRect"]
    fhx, fhy = spec["frameHalf"]
    is_lg = fhx > 500.0
    xs = np.linspace(x0, x1, size, dtype=np.float64)
    ys = np.linspace(y0, y1, size, dtype=np.float64)
    xx, yy = np.meshgrid(xs, ys)

    n1 = _fbm_noise(xx, yy, spec["seed"], scale=260.0)
    n2 = _fbm_noise(xx, yy, spec["seed"] + 19, scale=140.0)
    n3 = _fbm_noise(xx, yy, spec["seed"] + 47, scale=95.0)

    dx_frame = np.maximum(np.abs(xx) - fhx, 0.0)
    dy_frame = np.maximum(np.abs(yy) - fhy, 0.0)
    d_frame = np.hypot(dx_frame, dy_frame)

    ex = 760.0 if is_lg else 660.0
    ey_n = 510.0 if is_lg else 410.0
    ey_s = 450.0 if is_lg else 355.0
    edge_band = np.clip(
        np.maximum.reduce([np.maximum(np.abs(xx) - ex, 0.0) / 140.0, np.maximum(-yy - ey_n, 0.0) / 120.0, np.maximum(yy - ey_s, 0.0) / 90.0])
        * (0.75 + 0.4 * n2),
        0.0,
        1.0,
    )

    r = np.clip(_smoothstep(0.32, 0.72, n1 + 0.15 * (n2 - 0.5)), 0.0, 1.0)
    g = np.clip(_smoothstep(0.45, 0.80, n2) * _smoothstep(35.0, 145.0, d_frame), 0.0, 1.0)
    b = np.clip(_smoothstep(0.55, 0.85, n3) * (1.0 - _smoothstep(40.0, 160.0, d_frame)), 0.0, 1.0)
    a = np.clip(0.32 + 0.55 * n3 * _smoothstep(10.0, 110.0, d_frame), 0.02, 0.98)

    water = np.zeros_like(xx)
    foam = np.zeros_like(xx)
    depth = np.zeros_like(xx)
    wmode = spec.get("waterMode", "none")

    if wmode == "south-shore":
        shore = 345.0 + 24.0 * np.sin(xx / 170.0) + 18.0 * (n2 - 0.5)
        water = _smoothstep(shore - 18.0, shore + 16.0, yy)
        foam = np.clip(4.0 * water * (1.0 - water), 0.0, 1.0)
        depth = np.clip(_smoothstep(shore + 8.0, shore + 90.0, yy), 0.0, 1.0)
    elif wmode == "aqueduct-pools":
        # Flanking Babylonian water basins West & East + South reflecting pool
        p_w = _smoothstep(540.0, 580.0, -xx) * (1.0 - _smoothstep(160.0, 210.0, np.abs(yy)))
        p_e = _smoothstep(540.0, 580.0, xx) * (1.0 - _smoothstep(160.0, 210.0, np.abs(yy)))
        p_s = _smoothstep(340.0, 365.0, yy) * (1.0 - _smoothstep(240.0, 310.0, np.abs(xx)))
        water = np.maximum.reduce([p_w, p_e, p_s])
        foam = np.clip(4.0 * water * (1.0 - water) * 0.8, 0.0, 1.0)
        depth = water * 0.65
    elif wmode == "pier-3sides":
        # Lake Michigan surrounding East, South & far West edges (leaving boardwalk apron along frame!)
        w_s = _smoothstep(350.0 + 12.0 * (n2 - 0.5), 372.0 + 12.0 * (n2 - 0.5), yy)
        w_e = _smoothstep(595.0, 625.0, xx)
        w_w = _smoothstep(615.0, 645.0, -xx) * _smoothstep(-120.0, 80.0, yy)
        water = np.maximum.reduce([w_s, w_e, w_w])
        foam = np.clip(4.0 * water * (1.0 - water), 0.0, 1.0)
        depth = np.clip(water * 0.8, 0.0, 1.0)
    elif wmode == "island-ring":
        # Deep turbulent ocean ring outside inner deck perimeter (The Raft / Naglfar)
        wx = _smoothstep(585.0 + 20.0 * (n1 - 0.5), 625.0 + 20.0 * (n1 - 0.5), np.abs(xx))
        ws = _smoothstep(345.0 + 16.0 * (n2 - 0.5), 372.0 + 16.0 * (n2 - 0.5), yy)
        wn = _smoothstep(415.0 + 20.0 * (n2 - 0.5), 450.0 + 20.0 * (n2 - 0.5), -yy)
        water = np.maximum.reduce([wx, ws, wn])
        foam = np.clip(4.0 * water * (1.0 - water), 0.0, 1.0)
        depth = np.clip(water * 0.85, 0.0, 1.0)
    elif wmode == "rain-puddles":
        water = _smoothstep(0.68, 0.82, n3) * _smoothstep(25.0, 95.0, d_frame) * 0.65
        foam = np.zeros_like(xx)
        depth = water * 0.3
    elif wmode == "ohio-river-lg":
        # Point Pleasant T2-LG: wide Ohio River along South and East shoreline
        shore_y = 435.0 + 25.0 * np.sin(xx / 210.0) + 18.0 * (n2 - 0.5)
        w_s = _smoothstep(shore_y - 18.0, shore_y + 18.0, yy)
        w_e = _smoothstep(715.0 + 25.0 * (n1 - 0.5), 750.0 + 25.0 * (n1 - 0.5), xx) * _smoothstep(-160.0, 120.0, yy)
        water = np.maximum(w_s, w_e)
        foam = np.clip(4.0 * water * (1.0 - water), 0.0, 1.0)
        depth = np.clip(water * 0.78, 0.0, 1.0)

    def u8(arr: np.ndarray) -> np.ndarray:
        return np.clip(np.round(arr * 255.0), 0, 255).astype(np.uint8)

    splat_rgba = np.stack([u8(r), u8(g), u8(b), np.clip(np.round(1.0 + a * 254.0), 1, 255).astype(np.uint8)], axis=-1)
    aux_rgba = np.stack(
        [u8(water), u8(foam), u8(edge_band), np.clip(np.round(1.0 + depth * 254.0), 1, 255).astype(np.uint8)], axis=-1
    )

    mname = spec["mapName"]
    splat_path = out_dir / f"T_EnvGround_{mname}_Splat.png"
    aux_path = out_dir / f"T_EnvGround_{mname}_Aux.png"
    Image.fromarray(splat_rgba, mode="RGBA").save(splat_path)
    Image.fromarray(aux_rgba, mode="RGBA").save(aux_path)
    return {
        "slug": slug,
        "mapName": mname,
        "splatPath": str(splat_path),
        "splatSha256": sha256_file(splat_path),
        "auxPath": str(aux_path),
        "auxSha256": sha256_file(aux_path),
    }


# --------------------------------------------------------------------------- UE5 Import Helpers
def _setp(obj, name: str, val) -> bool:
    try:
        obj.set_editor_property(name, val)
        return True
    except Exception:
        return False


def _import_tex_ue(src_abs: str, ue_path: str, kind: str, force: bool) -> Any:
    eal = u.EditorAssetLibrary
    tcs, mips, grp = u.TextureCompressionSettings, u.TextureMipGenSettings, u.TextureGroup
    if kind == "BC":
        wanted = {"compression_settings": tcs.TC_DEFAULT, "srgb": True, "lod_group": grp.TEXTUREGROUP_WORLD}
    elif kind == "N":
        wanted = {
            "compression_settings": tcs.TC_NORMALMAP,
            "srgb": False,
            "lod_group": grp.TEXTUREGROUP_WORLD_NORMAL_MAP,
            "flip_green_channel": False,
        }
    elif kind == "ORM":
        wanted = {"compression_settings": tcs.TC_MASKS, "srgb": False, "lod_group": grp.TEXTUREGROUP_WORLD}
    elif kind in ("Splat", "Aux"):
        wanted = {
            "compression_settings": tcs.TC_VECTOR_DISPLACEMENTMAP,
            "srgb": False,
            "lod_group": grp.TEXTUREGROUP_WORLD,
            "address_x": u.TextureAddress.TA_CLAMP,
            "address_y": u.TextureAddress.TA_CLAMP,
        }
    else:
        raise ValueError(f"Unknown texture kind {kind}")
    wanted.update({"mip_gen_settings": mips.TMGS_FROM_TEXTURE_GROUP, "never_stream": False})

    sha = sha256_file(Path(src_abs))
    tex = u.load_asset(ue_path) if eal.does_asset_exist(ue_path) else None
    if (
        tex is not None
        and isinstance(tex, u.Texture2D)
        and not force
        and eal.get_metadata_tag(tex, SHA_TAG) == sha
        and all(tex.get_editor_property(k) == v for k, v in wanted.items())
    ):
        return tex

    folder, leaf = ue_path.rsplit("/", 1)
    task = u.AssetImportTask()
    task.filename = src_abs
    task.destination_path = folder
    task.destination_name = leaf
    task.automated = True
    task.replace_existing = True
    task.save = False
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    tex = u.load_asset(ue_path)
    if tex is None:
        raise RuntimeError(f"Failed texture import: {src_abs} -> {ue_path}")
    for k, v in wanted.items():
        tex.set_editor_property(k, v)
    eal.set_metadata_tag(tex, SHA_TAG, sha)
    eal.save_loaded_asset(tex, False)
    return tex


def _import_fbx_ue(fbx_abs: str, ue_mesh: str, force: bool, keep_vertex_colors: bool = False) -> tuple[Any, str]:
    eal = u.EditorAssetLibrary
    sms = (u.get_editor_subsystem(u.StaticMeshEditorSubsystem) if hasattr(u, "get_editor_subsystem") else None) or getattr(u, "EditorStaticMeshLibrary", None)
    sha = sha256_file(Path(fbx_abs))
    mesh = u.load_asset(ue_mesh) if eal.does_asset_exist(ue_mesh) else None
    action = "unchanged"
    if mesh is None or force or eal.get_metadata_tag(mesh, SHA_TAG) != sha:
        action = "reimported" if mesh is not None else "imported"
        folder, leaf = ue_mesh.rsplit("/", 1)
        o = u.FbxImportUI()
        o.set_editor_property("automated_import_should_detect_type", False)
        o.set_editor_property("import_mesh", True)
        o.set_editor_property("import_as_skeletal", False)
        o.set_editor_property("mesh_type_to_import", u.FBXImportType.FBXIT_STATIC_MESH)
        o.set_editor_property("original_import_type", u.FBXImportType.FBXIT_STATIC_MESH)
        o.set_editor_property("import_materials", False)
        o.set_editor_property("import_textures", False)
        o.set_editor_property("import_animations", False)
        d = o.get_editor_property("static_mesh_import_data")
        d.set_editor_property("combine_meshes", True)
        d.set_editor_property(
            "vertex_color_import_option",
            u.VertexColorImportOption.REPLACE if keep_vertex_colors else u.VertexColorImportOption.IGNORE,
        )
        d.set_editor_property("normal_import_method", u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
        d.set_editor_property("import_uniform_scale", 1.0)
        _setp(d, "auto_generate_collision", False)
        _setp(d, "build_nanite", False)
        _setp(d, "generate_lightmap_u_vs", True)
        _setp(d, "generate_lightmap_uvs", True)

        t = u.AssetImportTask()
        t.set_editor_property("filename", fbx_abs)
        t.set_editor_property("destination_path", folder)
        t.set_editor_property("destination_name", leaf)
        t.set_editor_property("replace_existing", True)
        t.set_editor_property("automated", True)
        t.set_editor_property("save", False)
        t.set_editor_property("factory", u.FbxFactory())
        t.set_editor_property("options", o)
        u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
        mesh = u.load_asset(ue_mesh)
        if mesh is None:
            raise RuntimeError(f"FBX import failed for {ue_mesh}")
        eal.set_metadata_tag(mesh, SHA_TAG, sha)

    nanite = mesh.get_editor_property("nanite_settings")
    if nanite.get_editor_property("enabled"):
        nanite.set_editor_property("enabled", False)
        mesh.set_editor_property("nanite_settings", nanite)
    if sms is not None and sms.get_simple_collision_count(mesh) > 0:
        sms.remove_collisions(mesh)
    body = mesh.get_editor_property("body_setup")
    if body is not None:
        body.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
    return mesh, action


def import_large_coop_frame_tray_ue(force: bool) -> dict[str, Any]:
    """Import SM_MapFrame002_LG & SM_EnvTray_T2_LG into /Game/EnvKit/MapKitLibrary/Wave34/Frame/."""
    if not FRAME_REPORT_IN.is_file():
        return {"skipped": f"{rel_posix(FRAME_REPORT_IN)} not found yet"}
    doc = json.loads(FRAME_REPORT_IN.read_text(encoding="utf-8"))
    eal, mel = u.EditorAssetLibrary, u.MaterialEditingLibrary
    master_pbr = u.load_asset(MASTER_OPAQUE)
    t2b_master = u.load_asset(TRAY_T2B_MASTER) if eal.does_asset_exist(TRAY_T2B_MASTER) else None
    out: dict[str, Any] = {}

    # 1. SM_MapFrame002_LG (2 slots: M_MapFrame002_Wood, M_MapFrame002_Iron)
    fr = doc["frame"]
    fr_fbx = str((REPO / fr["fbx"]).resolve())
    fr_ue = f"{UE_FRAME_FOLDER}/SM_MapFrame002_LG"
    fr_mesh, fr_act = _import_fbx_ue(fr_fbx, fr_ue, force, keep_vertex_colors=False)

    slot_mis = {}
    for mat_key, slot_name, mi_leaf in (
        ("wood", "M_MapFrame002_Wood", "MI_MapFrame002_LG_Wood"),
        ("iron", "M_MapFrame002_Iron", "MI_MapFrame002_LG_Iron"),
    ):
        tmeta = fr["textures"][mat_key]
        tex_objs = {}
        for k in ("BC", "N", "ORM"):
            p = str((REPO / tmeta[k]["path"]).resolve())
            tex_objs[k] = _import_tex_ue(p, f"{UE_FRAME_FOLDER}/T_MapFrame002_LG_{mat_key.capitalize()}_{k}", k, force)
        mi_path = f"{UE_FRAME_FOLDER}/{mi_leaf}"
        mi = u.load_asset(mi_path) if eal.does_asset_exist(mi_path) else None
        if mi is None:
            mi = u.AssetToolsHelpers.get_asset_tools().create_asset(
                mi_leaf, UE_FRAME_FOLDER, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew()
            )
        if hasattr(mel, "clear_all_material_instance_parameters"):
            mel.clear_all_material_instance_parameters(mi)
        mel.set_material_instance_parent(mi, master_pbr)
        mel.set_material_instance_texture_parameter_value(mi, "BaseColorTexture", tex_objs["BC"])
        mel.set_material_instance_texture_parameter_value(mi, "NormalTexture", tex_objs["N"])
        mel.set_material_instance_texture_parameter_value(mi, "ORMTexture", tex_objs["ORM"])
        if mat_key == "wood":
            mel.set_material_instance_vector_parameter_value(mi, "BaseColorTint", u.LinearColor(0.55, 0.48, 0.42, 1.0))
        else:
            mel.set_material_instance_vector_parameter_value(mi, "BaseColorTint", u.LinearColor(1.25, 1.25, 1.30, 1.0))
            mel.set_material_instance_scalar_parameter_value(mi, "RoughnessMin", 0.20)
            mel.set_material_instance_scalar_parameter_value(mi, "RoughnessMax", 0.55)
        mel.update_material_instance(mi)
        eal.save_loaded_asset(mi, False)
        slot_mis[slot_name] = mi

    static_mats = list(fr_mesh.get_editor_property("static_materials"))
    for i, sm_slot in enumerate(static_mats):
        sname = str(sm_slot.get_editor_property("imported_material_slot_name"))
        if sname in slot_mis:
            fr_mesh.set_material(i, slot_mis[sname])
        elif i == 0:
            fr_mesh.set_material(i, slot_mis["M_MapFrame002_Wood"])
        else:
            fr_mesh.set_material(i, slot_mis["M_MapFrame002_Iron"])
    eal.save_loaded_asset(fr_mesh, False)
    fbox = fr_mesh.get_bounding_box()
    out["frame"] = {
        "asset": fr_ue,
        "action": fr_act,
        "boundsMinUU": [round(fbox.min.x, 2), round(fbox.min.y, 2), round(fbox.min.z, 2)],
        "boundsMaxUU": [round(fbox.max.x, 2), round(fbox.max.y, 2), round(fbox.max.z, 2)],
    }

    # 2. SM_EnvTray_T2_LG (1 slot: M_TableBase_T2b, Col vertex colors preserved!)
    tr = doc["tray"]
    tr_fbx = str((REPO / tr["fbx"]).resolve())
    tr_ue = f"{UE_FRAME_FOLDER}/SM_EnvTray_T2_LG"
    tr_mesh, tr_act = _import_fbx_ue(tr_fbx, tr_ue, force, keep_vertex_colors=True)
    tmeta = tr["textures"]
    tr_tex = {k: _import_tex_ue(str((REPO / tmeta[k]["path"]).resolve()), f"{UE_FRAME_FOLDER}/T_EnvTray_T2_LG_{k}", k, force) for k in ("BC", "N", "ORM")}
    moss_bc = _import_tex_ue(str((REPO / tmeta["Moss_BC"]["path"]).resolve()), f"{UE_FRAME_FOLDER}/T_EnvTray_T2_LG_Moss_BC", "BC", force)
    moss_n = _import_tex_ue(str((REPO / tmeta["Moss_N"]["path"]).resolve()), f"{UE_FRAME_FOLDER}/T_EnvTray_T2_LG_Moss_N", "N", force)

    tr_mi_path = f"{UE_FRAME_FOLDER}/MI_EnvTray_T2_LG"
    tr_mi = u.load_asset(tr_mi_path) if eal.does_asset_exist(tr_mi_path) else None
    if tr_mi is None:
        tr_mi = u.AssetToolsHelpers.get_asset_tools().create_asset(
            "MI_EnvTray_T2_LG", UE_FRAME_FOLDER, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew()
        )
    if hasattr(mel, "clear_all_material_instance_parameters"):
        mel.clear_all_material_instance_parameters(tr_mi)
    if t2b_master is not None:
        mel.set_material_instance_parent(tr_mi, t2b_master)
        for pname, tobj in (("RockBC", tr_tex["BC"]), ("RockN", tr_tex["N"]), ("RockORM", tr_tex["ORM"]), ("MossBC", moss_bc), ("MossN", moss_n)):
            mel.set_material_instance_texture_parameter_value(tr_mi, pname, tobj)
        # Also bind BaseColorTexture/NormalTexture/ORMTexture in case parameter names differ
        mel.set_material_instance_texture_parameter_value(tr_mi, "BaseColorTexture", tr_tex["BC"])
        mel.set_material_instance_texture_parameter_value(tr_mi, "NormalTexture", tr_tex["N"])
        mel.set_material_instance_texture_parameter_value(tr_mi, "ORMTexture", tr_tex["ORM"])
    else:
        mel.set_material_instance_parent(tr_mi, master_pbr)
        mel.set_material_instance_texture_parameter_value(tr_mi, "BaseColorTexture", tr_tex["BC"])
        mel.set_material_instance_texture_parameter_value(tr_mi, "NormalTexture", tr_tex["N"])
        mel.set_material_instance_texture_parameter_value(tr_mi, "ORMTexture", tr_tex["ORM"])
    mel.update_material_instance(tr_mi)
    eal.save_loaded_asset(tr_mi, False)
    for i in range(len(tr_mesh.get_editor_property("static_materials"))):
        tr_mesh.set_material(i, tr_mi)
    eal.save_loaded_asset(tr_mesh, False)
    tbox = tr_mesh.get_bounding_box()
    out["tray"] = {
        "asset": tr_ue,
        "action": tr_act,
        "mi": tr_mi_path,
        "parent": TRAY_T2B_MASTER if t2b_master is not None else MASTER_OPAQUE,
        "boundsMinUU": [round(tbox.min.x, 2), round(tbox.min.y, 2), round(tbox.min.z, 2)],
        "boundsMaxUU": [round(tbox.max.x, 2), round(tbox.max.y, 2), round(tbox.max.z, 2)],
    }
    return out


def import_wave34_grounds_ue(force: bool) -> dict[str, Any]:
    eal, mel = u.EditorAssetLibrary, u.MaterialEditingLibrary
    master = u.load_asset(GROUND_MASTER)
    ripple = u.load_asset(WATER_RIPPLE_N)
    if master is None or ripple is None:
        raise RuntimeError(f"Missing {GROUND_MASTER} or {WATER_RIPPLE_N}")

    out = {}
    for slug, spec in WAVE34_GROUND_SPECS.items():
        mname = spec["mapName"]
        splat_file = GROUND_STAGING / f"T_EnvGround_{mname}_Splat.png"
        aux_file = GROUND_STAGING / f"T_EnvGround_{mname}_Aux.png"
        if not (splat_file.is_file() and aux_file.is_file()):
            gen = generate_ground_splat_aux(slug, spec, GROUND_STAGING)
        else:
            gen = {
                "splatPath": str(splat_file),
                "splatSha256": sha256_file(splat_file),
                "auxPath": str(aux_file),
                "auxSha256": sha256_file(aux_file),
            }
        splat_ue = f"{GROUND_ROOT}/T_EnvGround_{mname}_Splat"
        aux_ue = f"{GROUND_ROOT}/T_EnvGround_{mname}_Aux"
        mi_ue = f"{GROUND_ROOT}/MI_EnvGround_{mname}"

        splat_tex = _import_tex_ue(gen["splatPath"], splat_ue, "Splat", force)
        aux_tex = _import_tex_ue(gen["auxPath"], aux_ue, "Aux", force)

        mi = u.load_asset(mi_ue) if eal.does_asset_exist(mi_ue) else None
        if mi is None:
            mi = u.AssetToolsHelpers.get_asset_tools().create_asset(
                f"MI_EnvGround_{mname}", GROUND_ROOT, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew()
            )
        if hasattr(mel, "clear_all_material_instance_parameters"):
            mel.clear_all_material_instance_parameters(mi)
        mel.set_material_instance_parent(mi, master)
        mel.set_material_instance_texture_parameter_value(mi, "Splat", splat_tex)
        mel.set_material_instance_texture_parameter_value(mi, "Aux", aux_tex)
        mel.set_material_instance_texture_parameter_value(mi, "WaterRippleN", ripple)

        x0, y0, x1, y1 = spec["splatRect"]
        mel.set_material_instance_vector_parameter_value(mi, "SplatRect", u.LinearColor(x0, y0, x1 - x0, y1 - y0))

        for i, lay in enumerate(spec["layers"]):
            sname = lay["set"]
            for k in ("BC", "N", "ORMH"):
                tpath = f"{GROUND_SETS_ROOT}/T_Ground_{sname}_{k}"
                t = u.load_asset(tpath)
                if t is None:
                    raise RuntimeError(f"Missing ground set texture {tpath}")
                mel.set_material_instance_texture_parameter_value(mi, f"L{i}_{k}", t)
            mel.set_material_instance_scalar_parameter_value(mi, f"L{i}_TileUU", float(lay["tileUU"]))
            mel.set_material_instance_vector_parameter_value(mi, f"L{i}_Tint", u.LinearColor(*lay["tint"]))
            if i > 0:
                mel.set_material_instance_scalar_parameter_value(mi, f"L{i}_HeightBlend", float(lay["heightBlend"]))

        mel.set_material_instance_scalar_parameter_value(mi, "NightEV", float(spec["nightEV"]))
        mel.set_material_instance_scalar_parameter_value(mi, "NightSaturation", float(spec["nightSaturation"]))
        mel.set_material_instance_vector_parameter_value(mi, "NightTint", u.LinearColor(*spec["nightTint"]))
        mel.set_material_instance_vector_parameter_value(mi, "EdgeTint", u.LinearColor(*spec["edgeTint"]))
        mel.set_material_instance_vector_parameter_value(mi, "WaterColor", u.LinearColor(*spec["waterColor"]))
        mel.set_material_instance_vector_parameter_value(mi, "WaterFoam", u.LinearColor(*spec["waterFoam"]))
        mel.set_material_instance_vector_parameter_value(mi, "WaterSurface", u.LinearColor(*spec["waterSurface"]))

        acc = spec["accent"]
        mel.set_material_instance_scalar_parameter_value(mi, "PetalSizeUU", float(acc["petalSizeUU"]))
        mel.set_material_instance_scalar_parameter_value(mi, "AccentOpacity", float(acc["opacity"]))
        mel.set_material_instance_scalar_parameter_value(mi, "AccentCarpet", float(acc["carpet"]))
        mel.set_material_instance_vector_parameter_value(mi, "AccentColor", u.LinearColor(*acc["color"]))

        mel.update_material_instance(mi)
        eal.save_loaded_asset(mi, False)
        out[slug] = {
            "mi": mi_ue,
            "splat": splat_ue,
            "aux": aux_ue,
            "splatSha256": gen["splatSha256"],
            "splatRect": spec["splatRect"],
        }
    return out


def _discover_wave34_fbx(report_path: Path, base_root: Path) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    seen: set[str] = set()

    def _resolve(p: str | None) -> Path | None:
        if not p:
            return None
        cand = Path(p)
        if not cand.is_absolute():
            cand = REPO / cand
        return cand.resolve() if cand.is_file() else None

    def _add(rec: dict[str, Any], cat: str) -> None:
        fbx = _resolve(rec.get("fbx") or rec.get("fbxPath") or rec.get("exportFbx") or rec.get("path"))
        if fbx is None or fbx.suffix.lower() != ".fbx":
            return
        if fbx.stem in ("SM_MapFrame002_LG", "SM_EnvTray_T2_LG"):
            return
        key = str(fbx).lower()
        if key in seen:
            return
        seen.add(key)
        name = rec.get("assetName") or rec.get("name") or fbx.stem
        if not name.startswith("SM_"):
            name = f"SM_W34_{pascal_name(name)}"
        entries.append(
            {
                "name": name,
                "slug": clean_ident(rec.get("slug") or rec.get("map") or rec.get("id") or fbx.parent.name),
                "category": cat,
                "fbx": fbx,
                "texturesRaw": rec.get("textures") or rec.get("pbrMaps") or rec.get("maps") or {},
            }
        )

    if report_path.is_file():
        doc = json.loads(report_path.read_text(encoding="utf-8"))
        for k, cat in (("heroProps", "Hero"), ("hero_props", "Hero"), ("heroAssets", "Hero"), ("cc0Models", "CC0"), ("cc0_models", "CC0"), ("models", "CC0"), ("assets", "Hero")):
            val = doc.get(k)
            if isinstance(val, list):
                for item in val:
                    if isinstance(item, dict):
                        _add(item, cat)
            elif isinstance(val, dict):
                for subk, item in val.items():
                    if isinstance(item, dict):
                        item2 = dict(item)
                        item2.setdefault("name", subk)
                        _add(item2, cat)

    if base_root.is_dir():
        for fbx in sorted(base_root.rglob("*.fbx")):
            parts_low = [p.lower() for p in fbx.parts]
            if "raw" in parts_low or "frame" in parts_low:
                continue
            _add({"fbx": str(fbx), "name": fbx.stem, "slug": fbx.parent.name}, "Auto")
    return entries


def _safe_aux_leaf(ue_folder: str, prefix: str, idx: int, tag: str) -> str:
    """Keep package path safely under UE's ~148-char limit and Windows MAX_PATH."""
    t_clean = clean_ident(tag)[:24]
    leaf = f"{prefix}_{idx:02d}_{t_clean}" if t_clean else f"{prefix}_{idx:02d}"
    if len(f"{ue_folder}/{leaf}_ORM") > 148:
        avail = max(8, 148 - len(ue_folder) - 1 - len(prefix) - 4 - 4)
        leaf = f"{prefix}_{idx:02d}_{t_clean[:avail]}".rstrip("_")
    return leaf


def import_wave34_assets_ue(force: bool) -> dict[str, Any]:
    """Import all 38 shared M_W34_* PBR materials, 49 SM_W34_* hero props, and 42 CC0/NASA models."""
    if not WAVE34_REPORT_IN.is_file():
        return {"count": 0, "errors": [f"{rel_posix(WAVE34_REPORT_IN)} missing"], "assets": {}}
    doc = json.loads(WAVE34_REPORT_IN.read_text(encoding="utf-8"))
    eal, mel = u.EditorAssetLibrary, u.MaterialEditingLibrary
    masters = {
        "opaque": u.load_asset(MASTER_OPAQUE),
        "masked": u.load_asset(MASTER_MASKED),
        "translucent": u.load_asset(MASTER_TRANSLUCENT),
    }
    defaults = {k: u.load_asset(v) for k, v in DEFAULT_TEX.items()}
    errors: list[str] = []
    imported: dict[str, Any] = {}

    # 1. Shared 38-material PBR bank for SM_W34_* HeroProps
    hp_block = doc.get("heroProps") or {}
    mat_folder = hp_block.get("ueSharedMaterialsFolder") or f"{UE_WAVE34_ROOT}/HeroProps/Materials"
    shared_bank = hp_block.get("sharedMaterialBank") or {}
    shared_mis_by_slot: dict[str, Any] = {}
    for mkey, minfo in shared_bank.items():
        slot_name = minfo.get("materialSlot") or f"M_W34_{mkey}"
        mi_leaf = f"MI_W34_{clean_ident(mkey)}"
        mi_path = f"{mat_folder}/{mi_leaf}"
        try:
            tex_objs = {}
            for k in ("BC", "N", "ORM"):
                rel_p = minfo.get(k)
                p = (REPO / rel_p).resolve() if rel_p else None
                if p is not None and p.is_file():
                    tex_objs[k] = _import_tex_ue(str(p), f"{mat_folder}/T_W34_{clean_ident(mkey)}_{k}", k, force)
                else:
                    tex_objs[k] = defaults[k]
            low = f"{mkey} {slot_name}".lower()
            mode = "opaque"
            if any(tok in low for tok in ("leaf", "leaves", "foliage", "frond", "vine", "fern")):
                mode = "masked"
            elif any(tok in low for tok in ("glass", "water", "crystal")):
                mode = "translucent"
            mi = u.load_asset(mi_path) if eal.does_asset_exist(mi_path) else None
            if mi is None:
                mi = u.AssetToolsHelpers.get_asset_tools().create_asset(
                    mi_leaf, mat_folder, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew()
                )
            if hasattr(mel, "clear_all_material_instance_parameters"):
                mel.clear_all_material_instance_parameters(mi)
            mel.set_material_instance_parent(mi, masters[mode])
            mel.set_material_instance_texture_parameter_value(mi, "BaseColorTexture", tex_objs["BC"])
            mel.set_material_instance_texture_parameter_value(mi, "NormalTexture", tex_objs["N"])
            mel.set_material_instance_texture_parameter_value(mi, "ORMTexture", tex_objs["ORM"])
            if mode == "translucent":
                mel.set_material_instance_scalar_parameter_value(mi, "OpacityScale", 0.55)
            if any(tok in low for tok in ("glow", "emissive", "ember", "fire", "flame", "neon", "lamp", "lantern", "beacon", "ufo", "window")):
                mel.set_material_instance_vector_parameter_value(mi, "EmissiveColor", u.LinearColor(1.0, 0.65, 0.28, 1.0))
                mel.set_material_instance_scalar_parameter_value(mi, "EmissiveIntensity", 2.2)
            mel.update_material_instance(mi)
            eal.save_loaded_asset(mi, False)
            shared_mis_by_slot[slot_name] = mi
            shared_mis_by_slot[slot_name.lower()] = mi
        except Exception as exc:
            errors.append(f"sharedMat {slot_name}: {exc}")

    # 2. All 49 SM_W34_* HeroProps
    for prop in hp_block.get("props") or []:
        name = prop["name"]
        ue_mesh = prop.get("ueTargetPath") or f"{UE_WAVE34_ROOT}/HeroProps/{name}"
        fbx = (REPO / prop["fbxPath"]).resolve()
        try:
            mesh, action = _import_fbx_ue(str(fbx), ue_mesh, force, keep_vertex_colors=False)
            static_mats = list(mesh.get_editor_property("static_materials"))
            bound = []
            for idx, sm_slot in enumerate(static_mats):
                sname = str(sm_slot.get_editor_property("imported_material_slot_name"))
                mi = shared_mis_by_slot.get(sname) or shared_mis_by_slot.get(sname.lower())
                if mi is None and idx < len(prop.get("materialSlots") or []):
                    cand_s = prop["materialSlots"][idx]
                    mi = shared_mis_by_slot.get(cand_s) or shared_mis_by_slot.get(cand_s.lower())
                if mi is None and shared_mis_by_slot:
                    mi = next(iter(shared_mis_by_slot.values()))
                if mi is not None:
                    mesh.set_material(idx, mi)
                    bound.append(mi.get_path_name().split(".")[0])
            eal.save_loaded_asset(mesh, False)
            box = mesh.get_bounding_box()
            imported[name] = {
                "asset": ue_mesh,
                "kind": "hero",
                "map": prop.get("map"),
                "action": action,
                "slots": len(static_mats),
                "mis": bound,
                "boundsSizeUU": [round(box.max.x - box.min.x, 2), round(box.max.y - box.min.y, 2), round(box.max.z - box.min.z, 2)],
            }
        except Exception as exc:
            errors.append(f"hero {name}: {exc}")

    # 3. All 42 CC0 + NASA PD Models
    for mod in (doc.get("cc0Pool") or {}).get("models") or []:
        name = mod["fbxName"]
        slug = mod["slug"]
        ue_mesh = mod.get("ueTargetPath") or f"{UE_WAVE34_ROOT}/Models/{slug}/{name}"
        ue_folder = ue_mesh.rsplit("/", 1)[0]
        fbx = (REPO / mod["fbxPath"]).resolve()
        try:
            mesh, action = _import_fbx_ue(str(fbx), ue_mesh, force, keep_vertex_colors=False)
            # Group pbrTextures by slot index order
            slot_tex_ordered: list[tuple[str, dict[str, Path]]] = []
            slot_tex_map: dict[str, dict[str, Path]] = {}
            for pt in mod.get("pbrTextures") or []:
                skey = str(pt.get("slot") or "slot0")
                kind = str(pt.get("kind") or "").upper()
                p = (REPO / pt["path"]).resolve()
                if skey not in slot_tex_map:
                    slot_tex_map[skey] = {}
                    slot_tex_ordered.append((skey, slot_tex_map[skey]))
                if kind in ("BC", "N", "ORM") and p.is_file():
                    slot_tex_map[skey][kind] = p

            static_mats = list(mesh.get_editor_property("static_materials"))
            bound = []
            for idx, sm_slot in enumerate(static_mats):
                imp_name = str(sm_slot.get_editor_property("imported_material_slot_name"))
                # Match by slot name, else positional order
                tmap = slot_tex_map.get(imp_name)
                if tmap is None:
                    for sk, smap in slot_tex_ordered:
                        if imp_name.lower() in sk.lower() or sk.lower() in imp_name.lower():
                            tmap = smap
                            break
                if tmap is None and slot_tex_ordered:
                    tmap = slot_tex_ordered[min(idx, len(slot_tex_ordered) - 1)][1]
                tmap = tmap or {}

                mi_leaf = _safe_aux_leaf(ue_folder, "MI", idx, imp_name)
                mi_path = f"{ue_folder}/{mi_leaf}"
                t_base = _safe_aux_leaf(ue_folder, "T", idx, imp_name)
                tex_objs = {}
                for k in ("BC", "N", "ORM"):
                    p = tmap.get(k)
                    if p is not None and p.is_file():
                        tex_objs[k] = _import_tex_ue(str(p), f"{ue_folder}/{t_base}_{k}", k, force)
                    else:
                        tex_objs[k] = defaults[k]

                low = f"{slug} {imp_name}".lower()
                mode = "opaque"
                if any(tok in low for tok in ("leaf", "leaves", "foliage", "frond", "needle", "vine", "fern", "branch", "bush")):
                    mode = "masked"
                elif any(tok in low for tok in ("glass", "water")):
                    mode = "translucent"

                mi = u.load_asset(mi_path) if eal.does_asset_exist(mi_path) else None
                if mi is None:
                    mi = u.AssetToolsHelpers.get_asset_tools().create_asset(
                        mi_leaf, ue_folder, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew()
                    )
                if hasattr(mel, "clear_all_material_instance_parameters"):
                    mel.clear_all_material_instance_parameters(mi)
                mel.set_material_instance_parent(mi, masters[mode])
                mel.set_material_instance_texture_parameter_value(mi, "BaseColorTexture", tex_objs["BC"])
                mel.set_material_instance_texture_parameter_value(mi, "NormalTexture", tex_objs["N"])
                mel.set_material_instance_texture_parameter_value(mi, "ORMTexture", tex_objs["ORM"])
                mel.update_material_instance(mi)
                eal.save_loaded_asset(mi, False)
                mesh.set_material(idx, mi)
                bound.append(mi_path)

            eal.save_loaded_asset(mesh, False)
            box = mesh.get_bounding_box()
            imported[slug] = {
                "asset": ue_mesh,
                "fbxName": name,
                "kind": "cc0",
                "usedByMaps": mod.get("usedByMaps") or [],
                "recommendedTabletopScale": mod.get("recommendedTabletopScale"),
                "action": action,
                "slots": len(static_mats),
                "mis": bound,
                "boundsSizeUU": [round(box.max.x - box.min.x, 2), round(box.max.y - box.min.y, 2), round(box.max.z - box.min.z, 2)],
            }
        except Exception as exc:
            errors.append(f"cc0 {slug}: {exc}")

    return {"count": len(imported), "sharedMaterials": len(shared_bank), "errors": errors, "assets": imported}


def _count_ue_processes() -> int:
    ps = "Get-CimInstance Win32_Process | Where-Object { $_.Name -match 'UnrealEditor|Unmatched\\.exe|UnrealBuildTool|UBT' } | Measure-Object | Select-Object -ExpandProperty Count"
    res = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, creationflags=NO_WINDOW)
    try:
        return int((res.stdout or "0").strip())
    except ValueError:
        return 0


def run_via_ue_cmd(args_pass: list[str]) -> int:
    t_wait = time.time()
    while True:
        n = _count_ue_processes()
        if n == 0:
            break
        if time.time() - t_wait > 600:
            raise RuntimeError(f"UE_PROCESSES={n} stayed >0 for >600s — refusing overlapping UE5 process")
        print(f"Waiting for UE_PROCESSES=0 (currently {n})...", flush=True)
        time.sleep(5.0)
    for slug, spec in WAVE34_GROUND_SPECS.items():
        generate_ground_splat_aux(slug, spec, GROUND_STAGING)
    script_arg = Path(__file__).resolve().as_posix() + (" " + " ".join(args_pass) if args_pass else "")
    log_path = REPO / "unreal" / "Unmatched" / "Saved" / "Logs" / "import_wave34_ue5.log"
    cmd = [
        str(DEFAULT_UE_CMD),
        UPROJECT.resolve().as_posix(),
        "-run=pythonscript",
        f"-script={script_arg}",
        "-unattended",
        "-nosplash",
        "-nullrhi",
        f"-abslog={log_path.resolve().as_posix()}",
    ]
    t0 = time.time()
    proc = subprocess.run(cmd, creationflags=NO_WINDOW)
    print(f"UnrealEditor-Cmd exited code={proc.returncode} in {round(time.time() - t0, 1)}s (log: {rel_posix(log_path)})")
    return proc.returncode


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--run-ue", action="store_true")
    ap.add_argument("--prep-only", action="store_true")
    ap.add_argument("--frame-only", action="store_true")
    ap.add_argument("--grounds-only", action="store_true")
    ap.add_argument("--assets-only", action="store_true")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args(argv)

    if a.prep_only:
        grounds = {slug: generate_ground_splat_aux(slug, spec, GROUND_STAGING) for slug, spec in WAVE34_GROUND_SPECS.items()}
        entries = _discover_wave34_fbx(WAVE34_REPORT_IN, REPO / "art" / "mapkit-library" / "wave34")
        print(json.dumps({"ok": True, "groundsPrepared": len(grounds), "frameReady": FRAME_REPORT_IN.is_file(), "fbxDiscovered": len(entries)}, indent=2))
        return 0

    if a.run_ue and u is None:
        fwd = []
        for flag, attr in (("--frame-only", "frame_only"), ("--grounds-only", "grounds_only"), ("--assets-only", "assets_only"), ("--force", "force")):
            if getattr(a, attr):
                fwd.append(flag)
        return run_via_ue_cmd(fwd)

    if u is None:
        print("Run with --run-ue or --prep-only from plain Python, or inside UnrealEditor-Cmd.exe", file=sys.stderr)
        return 2

    t0 = time.time()
    report: dict[str, Any] = {
        "schema": "unmatched.wave34-ue5-import/1",
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "engine": str(u.SystemLibrary.get_engine_version()),
    }
    if WAVE34_UE5_REPORT_OUT.is_file():
        try:
            prev = json.loads(WAVE34_UE5_REPORT_OUT.read_text(encoding="utf-8"))
            for k in ("frameTrayLg", "grounds", "wave34Assets"):
                if k in prev:
                    report[k] = prev[k]
        except Exception:
            pass

    only_flags = a.frame_only or a.grounds_only or a.assets_only
    if a.frame_only or not only_flags:
        report["frameTrayLg"] = import_large_coop_frame_tray_ue(a.force)
    if a.grounds_only or not only_flags:
        report["grounds"] = import_wave34_grounds_ue(a.force)
    if a.assets_only or not only_flags:
        report["wave34Assets"] = import_wave34_assets_ue(a.force)

    report["seconds"] = round(time.time() - t0, 1)
    errs = (report.get("wave34Assets") or {}).get("errors") or []
    report["ok"] = len(errs) == 0
    WAVE34_UE5_REPORT_OUT.parent.mkdir(parents=True, exist_ok=True)
    WAVE34_UE5_REPORT_OUT.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(f"WAVE34-UE5-IMPORT ok={report['ok']} grounds={len(report.get('grounds') or {})} assets={(report.get('wave34Assets') or {}).get('count', 0)} errors={len(errs)} sec={report['seconds']}")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    rc = main(sys.argv[1:])
    if u is None:
        sys.exit(rc)
    elif rc != 0:
        raise RuntimeError("import_wave34_ue5 failed")
