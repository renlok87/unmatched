#!/usr/bin/env python3
"""UE 5.9 Importer for Wave 1/2 Unique Assets (/Game/EnvKit/MapKitLibrary/Wave12/)
and Wave 2 Custom Themed M_EnvGround Materials (/Game/EnvKit/Ground/MI_EnvGround_<Map>).

Modes:
  Plain Python launcher (checks UE_PROCESSES=0, runs headless UnrealEditor-Cmd.exe):
    python -B tools/art/map_surface/import_wave12_ue5.py --run-ue [--grounds-only] [--assets-only] [--force]
  Plain Python prep/check only (generates splat/aux PNGs + validates wave12-assets-report.json):
    python -B tools/art/map_surface/import_wave12_ue5.py --prep-only
  Direct inside UnrealEditor-Cmd.exe:
    UnrealEditor-Cmd.exe <repo>/unreal/Unmatched/Unmatched.uproject -run=pythonscript
        -script="<repo>/tools/art/map_surface/import_wave12_ue5.py [--grounds-only] [--assets-only] [--force]"
        -unattended -nosplash -nullrhi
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
CONTENT_DIR = REPO / "unreal" / "Unmatched" / "Content"
WAVE12_REPORT_IN = REPO / "docs" / "art-pipeline" / "map-kits" / "wave12-assets-report.json"
WAVE12_UE5_REPORT_OUT = REPO / "docs" / "art-pipeline" / "map-kits" / "wave12-ue5-import-report.json"
GROUND_STAGING = REPO / "unreal" / "Unmatched" / "Saved" / "EnvKit" / "GroundSources" / "Wave2"

UE_WAVE12_ROOT = "/Game/EnvKit/MapKitLibrary/Wave12"
MASTER_OPAQUE = "/Game/EnvKit/MapKitLibrary/StarterCC0/Masters/M_MK_StarterPBR"
MASTER_MASKED = "/Game/EnvKit/MapKitLibrary/StarterCC0/Masters/M_MK_StarterPBR_Masked"
MASTER_TRANSLUCENT = "/Game/EnvKit/MapKitLibrary/StarterCC0/Masters/M_MK_StarterPBR_Translucent"
DEFAULT_TEX = {
    "BC": "/Game/UM/Materials/Textures/T_UM_Default_BC",
    "N": "/Game/UM/Materials/Textures/T_UM_Default_N",
    "ORM": "/Game/UM/Materials/Textures/T_UM_Default_ORM",
}

GROUND_MASTER = "/Game/EnvKit/Ground/M_EnvGround"
GROUND_ROOT = "/Game/EnvKit/Ground"
GROUND_SETS_ROOT = "/Game/EnvKit/Ground/Sets"
WATER_RIPPLE_N = f"{GROUND_SETS_ROOT}/T_Ground_WaterRipple_N"

SHA_TAG = "Wave12SourceSha256"
SPEC_TAG = "Wave12SpecSha256"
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


# --------------------------------------------------------------------------- Procedural 512x512 Splat & Aux Generator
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
    out = (out - out.min()) / max(1e-6, out.max() - out.min())
    return out


def _smoothstep(edge0, edge1, x):
    import numpy as np
    t = np.clip((x - edge0) / np.maximum(1e-6, edge1 - edge0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


# Wave 2 custom ground specs (every board gets its own 4-layer PBR splat + water + tinting)
WAVE2_GROUND_SPECS: dict[str, dict[str, Any]] = {
    "azuchi-castle": {
        "mapName": "AzuchiCastle",
        "seed": 202612051,
        "splatRect": [-820.0, -560.0, 820.0, 470.0],
        "frameHalf": [469.67, 271.33],  # 1337x742 @ 2/3 + 24
        "layers": [
            {"set": "Tiles143", "tileUU": 170.0, "tint": [0.42, 0.45, 0.52, 0.85], "heightBlend": 0.4},
            {"set": "Gravel021", "tileUU": 150.0, "tint": [0.48, 0.46, 0.44, 0.80], "heightBlend": 0.7},
            {"set": "Moss002", "tileUU": 130.0, "tint": [0.40, 0.52, 0.36, 0.90], "heightBlend": 0.85},
            {"set": "Planks023A", "tileUU": 140.0, "tint": [0.55, 0.38, 0.28, 0.85], "heightBlend": 0.5},
        ],
        "waterMode": "azuchi-moat",
        "waterColor": [0.015, 0.048, 0.115, 0.78],
        "waterFoam": [0.55, 0.62, 0.72, 0.45],
        "waterSurface": [0.07, 0.35, 0.50, 0.25],
        "accent": {"petalSizeUU": 7.5, "color": [0.85, 0.36, 0.22, 1.0], "opacity": 0.65, "carpet": 0.25},
        "nightEV": -0.35,
        "nightSaturation": 0.85,
        "nightTint": [0.86, 0.92, 1.08, 1.0],
        "edgeTint": [0.22, 0.25, 0.35, 0.75],
    },
    "venice": {
        "mapName": "Venice",
        "seed": 202612052,
        "splatRect": [-820.0, -560.0, 820.0, 470.0],
        "frameHalf": [469.67, 312.67],
        "layers": [
            {"set": "Tiles143", "tileUU": 155.0, "tint": [0.76, 0.72, 0.64, 0.80], "heightBlend": 0.35},
            {"set": "Gravel021", "tileUU": 145.0, "tint": [0.64, 0.55, 0.48, 0.82], "heightBlend": 0.65},
            {"set": "Moss002", "tileUU": 120.0, "tint": [0.34, 0.48, 0.38, 0.85], "heightBlend": 0.80},
            {"set": "Planks023A", "tileUU": 135.0, "tint": [0.46, 0.34, 0.24, 0.88], "heightBlend": 0.50},
        ],
        "waterMode": "venice-canals",
        "waterColor": [0.012, 0.068, 0.095, 0.86],
        "waterFoam": [0.58, 0.68, 0.72, 0.48],
        "waterSurface": [0.05, 0.42, 0.58, 0.35],
        "accent": {"petalSizeUU": 0.0, "color": [0.55, 0.58, 0.62, 1.0], "opacity": 0.45, "carpet": 0.0},
        "nightEV": -0.30,
        "nightSaturation": 0.88,
        "nightTint": [0.94, 0.95, 1.04, 1.0],
        "edgeTint": [0.20, 0.26, 0.34, 0.70],
    },
    "globe-theatre": {
        "mapName": "GlobeTheatre",
        "seed": 202612053,
        "splatRect": [-820.0, -560.0, 820.0, 470.0],
        "frameHalf": [469.67, 312.67],
        "layers": [
            {"set": "Planks023A", "tileUU": 145.0, "tint": [0.56, 0.42, 0.28, 0.85], "heightBlend": 0.45},
            {"set": "Gravel021", "tileUU": 140.0, "tint": [0.52, 0.46, 0.40, 0.82], "heightBlend": 0.75},
            {"set": "Ground076", "tileUU": 160.0, "tint": [0.45, 0.38, 0.30, 0.80], "heightBlend": 0.75},
            {"set": "Tiles143", "tileUU": 160.0, "tint": [0.58, 0.54, 0.48, 0.78], "heightBlend": 0.50},
        ],
        "waterMode": "none",
        "waterColor": [0.015, 0.04, 0.09, 0.5],
        "waterFoam": [0.6, 0.6, 0.6, 0.0],
        "waterSurface": [0.06, 0.25, 0.5, 0.0],
        "accent": {"petalSizeUU": 0.0, "color": [0.60, 0.48, 0.36, 1.0], "opacity": 0.35, "carpet": 0.0},
        "nightEV": -0.25,
        "nightSaturation": 0.90,
        "nightTint": [1.04, 0.96, 0.88, 1.0],
        "edgeTint": [0.22, 0.18, 0.16, 0.75],
    },
    "yukon": {
        "mapName": "Yukon",
        "seed": 202612054,
        "splatRect": [-820.0, -560.0, 820.0, 470.0],
        "frameHalf": [469.67, 271.33],
        "layers": [
            {"set": "Ground055S", "tileUU": 180.0, "tint": [0.76, 0.84, 0.96, 0.42], "heightBlend": 0.45},
            {"set": "Ground076", "tileUU": 165.0, "tint": [0.42, 0.40, 0.42, 0.70], "heightBlend": 0.75},
            {"set": "Moss002", "tileUU": 140.0, "tint": [0.34, 0.45, 0.36, 0.82], "heightBlend": 0.80},
            {"set": "Gravel021", "tileUU": 150.0, "tint": [0.54, 0.56, 0.62, 0.60], "heightBlend": 0.65},
        ],
        "waterMode": "yukon-creek",
        "waterColor": [0.018, 0.058, 0.115, 0.82],
        "waterFoam": [0.74, 0.82, 0.92, 0.62],
        "waterSurface": [0.06, 0.38, 0.55, 0.22],
        "accent": {"petalSizeUU": 0.0, "color": [0.65, 0.75, 0.88, 1.0], "opacity": 0.30, "carpet": 0.0},
        "nightEV": -0.40,
        "nightSaturation": 0.82,
        "nightTint": [0.86, 0.94, 1.12, 1.0],
        "edgeTint": [0.18, 0.24, 0.36, 0.78],
    },
    "yukon-1900": {
        "mapName": "Yukon1900",
        "seed": 202612055,
        "splatRect": [-820.0, -560.0, 820.0, 470.0],
        "frameHalf": [469.67, 271.33],
        "layers": [
            {"set": "Ground055S", "tileUU": 180.0, "tint": [0.72, 0.79, 0.90, 0.40], "heightBlend": 0.45},
            {"set": "Ground076", "tileUU": 155.0, "tint": [0.46, 0.38, 0.32, 0.78], "heightBlend": 0.75},
            {"set": "Gravel021", "tileUU": 140.0, "tint": [0.52, 0.48, 0.44, 0.72], "heightBlend": 0.70},
            {"set": "Planks023A", "tileUU": 135.0, "tint": [0.50, 0.38, 0.28, 0.82], "heightBlend": 0.60},
        ],
        "waterMode": "yukon-sluice",
        "waterColor": [0.022, 0.055, 0.098, 0.80],
        "waterFoam": [0.70, 0.76, 0.84, 0.55],
        "waterSurface": [0.07, 0.34, 0.52, 0.18],
        "accent": {"petalSizeUU": 0.0, "color": [0.58, 0.64, 0.72, 1.0], "opacity": 0.32, "carpet": 0.0},
        "nightEV": -0.38,
        "nightSaturation": 0.84,
        "nightTint": [0.90, 0.94, 1.08, 1.0],
        "edgeTint": [0.18, 0.22, 0.32, 0.78],
    },
}


def generate_ground_splat_aux(slug: str, spec: dict[str, Any], out_dir: Path, size: int = 512) -> dict[str, Any]:
    """Generate 512x512 RGBA8 Splat & Aux PNGs matching M_EnvGround's exact board-space UV contract."""
    import numpy as np
    from PIL import Image
    out_dir.mkdir(parents=True, exist_ok=True)
    x0, y0, x1, y1 = spec["splatRect"]
    fhx, fhy = spec["frameHalf"]
    xs = np.linspace(x0, x1, size, dtype=np.float64)
    ys = np.linspace(y0, y1, size, dtype=np.float64)
    xx, yy = np.meshgrid(xs, ys)  # (H, W)

    n1 = _fbm_noise(xx, yy, spec["seed"], scale=260.0)
    n2 = _fbm_noise(xx, yy, spec["seed"] + 17, scale=140.0)
    n3 = _fbm_noise(xx, yy, spec["seed"] + 53, scale=95.0)

    # Distance outside the wooden frame
    dx_frame = np.maximum(np.abs(xx) - fhx, 0.0)
    dy_frame = np.maximum(np.abs(yy) - fhy, 0.0)
    d_frame = np.hypot(dx_frame, dy_frame)

    # Distance from outer tray rim (for smooth rim vignette)
    tray_x_edge = np.maximum(np.abs(xx) - 660.0, 0.0) / 140.0
    tray_y_n = np.maximum(-yy - 410.0, 0.0) / 120.0
    tray_y_s = np.maximum(yy - 355.0, 0.0) / 90.0
    edge_band = np.clip(np.maximum.reduce([tray_x_edge, tray_y_n, tray_y_s]) * (0.75 + 0.4 * n2), 0.0, 1.0)

    # Splat channels: R=L1, G=L2, B=L3, A=Accent
    r = np.clip(_smoothstep(0.32, 0.72, n1 + 0.15 * (n2 - 0.5)), 0.0, 1.0)
    g = np.clip(_smoothstep(0.45, 0.80, n2) * _smoothstep(35.0, 140.0, d_frame), 0.0, 1.0)
    b = np.clip(_smoothstep(0.58, 0.88, n3) * (1.0 - _smoothstep(60.0, 180.0, d_frame)), 0.0, 1.0)
    a = np.clip(0.35 + 0.55 * n3 * _smoothstep(10.0, 110.0, d_frame), 0.02, 0.98)

    # Aux channels: R=water, G=foam, B=edge, A=depth (1..255)
    water = np.zeros_like(xx)
    foam = np.zeros_like(xx)
    depth = np.zeros_like(xx)
    wmode = spec.get("waterMode", "none")

    if wmode == "azuchi-moat":
        # Lake Biwa shimmering water along South rim & SE/SW corners
        shore_y = 338.0 + 28.0 * np.sin(xx / 180.0) + 22.0 * (n2 - 0.5)
        w_s = _smoothstep(shore_y - 18.0, shore_y + 16.0, yy)
        # Eastern bay arm
        shore_x = 640.0 + 35.0 * np.cos(yy / 150.0) + 25.0 * (n1 - 0.5)
        w_e = _smoothstep(shore_x - 20.0, shore_x + 22.0, xx) * _smoothstep(-160.0, 80.0, yy)
        water = np.maximum(w_s, w_e)
        foam = np.clip(4.0 * water * (1.0 - water), 0.0, 1.0)
        depth = np.clip(_smoothstep(shore_y + 10.0, shore_y + 95.0, yy), 0.0, 1.0)
        # Wooden engawa path right along N/W frame edge
        b = np.clip((1.0 - _smoothstep(18.0, 68.0, d_frame)) * (yy < 260.0), 0.0, 1.0)
    elif wmode == "venice-canals":
        # Grand Canal wrapping South + diagonal canal channels exiting West & East + North canal basin
        # Keep stone quay platforms around palazzos at NW/N/NE and mid-W/mid-E so props sit on solid stone quays!
        canal_s = _smoothstep(336.0 + 14.0 * (n2 - 0.5), 358.0 + 14.0 * (n2 - 0.5), yy)
        canal_w = _smoothstep(545.0, 580.0, -xx) * _smoothstep(-110.0, -40.0, yy) * (1.0 - _smoothstep(180.0, 235.0, yy))
        canal_e = _smoothstep(545.0, 580.0, xx) * _smoothstep(-140.0, -70.0, yy) * (1.0 - _smoothstep(170.0, 225.0, yy))
        canal_n_strip = (1.0 - _smoothstep(340.0, 395.0, -yy)) * _smoothstep(190.0, 240.0, np.abs(xx)) * (1.0 - _smoothstep(410.0, 455.0, np.abs(xx)))
        water = np.maximum.reduce([canal_s, canal_w, canal_e, canal_n_strip])
        foam = np.clip(4.0 * water * (1.0 - water) * 0.9, 0.0, 1.0)
        depth = np.clip(water * _smoothstep(348.0, 415.0, yy) + 0.45 * np.maximum(canal_w, canal_e), 0.0, 1.0)
        # Keep stone quay bright along frame edges
        b = np.clip((1.0 - _smoothstep(8.0, 42.0, d_frame)) * (1.0 - water) * 0.75, 0.0, 1.0)
        g = np.clip(g * (1.0 - water) * 0.55, 0.0, 1.0)
    elif wmode in ("yukon-creek", "yukon-sluice"):
        # Winding frozen canyon stream along south & east flank
        stream_center = 355.0 + 26.0 * np.sin(xx / 165.0 + 0.6) + 18.0 * (n2 - 0.5)
        half_w = 34.0 if wmode == "yukon-creek" else 24.0
        dist_stream = np.abs(yy - stream_center)
        water = (1.0 - _smoothstep(half_w - 10.0, half_w + 12.0, dist_stream)) * _smoothstep(-620.0, -460.0, xx)
        foam = np.clip(4.0 * water * (1.0 - water), 0.0, 1.0)
        depth = np.clip(water * (1.0 - dist_stream / max(1.0, half_w)), 0.0, 1.0)
        # Snow blanket dominant (L0) with rocky/gravel trails near frame
        r = np.clip(_smoothstep(0.42, 0.76, n1) * (0.4 + 0.6 * (1.0 - _smoothstep(30.0, 160.0, d_frame))), 0.0, 1.0)
        b = np.clip(_smoothstep(0.50, 0.82, n3) * (1.0 - _smoothstep(15.0, 90.0, d_frame)), 0.0, 1.0)
    else:
        # Globe Theatre: wooden apron planks near frame, cobbled Southwark yard outside
        r = np.clip(_smoothstep(55.0, 145.0, d_frame) * (0.55 + 0.45 * n1), 0.0, 1.0)
        g = np.clip(_smoothstep(130.0, 260.0, d_frame) * n2 * 0.7, 0.0, 1.0)
        b = np.clip((1.0 - _smoothstep(10.0, 55.0, d_frame)) * 0.45, 0.0, 1.0)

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


# --------------------------------------------------------------------------- UE5 Importer Helpers (inside UnrealEditor-Cmd)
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


def import_wave2_grounds_ue(force: bool) -> dict[str, Any]:
    eal, mel = u.EditorAssetLibrary, u.MaterialEditingLibrary
    master = u.load_asset(GROUND_MASTER)
    ripple = u.load_asset(WATER_RIPPLE_N)
    if master is None or ripple is None:
        raise RuntimeError(f"Missing M_EnvGround ({GROUND_MASTER}) or WaterRippleN ({WATER_RIPPLE_N})")

    out = {}
    for slug, spec in WAVE2_GROUND_SPECS.items():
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
            tcol = lay["tint"]
            mel.set_material_instance_vector_parameter_value(mi, f"L{i}_Tint", u.LinearColor(*tcol))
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


# --------------------------------------------------------------------------- Wave 1/2 Asset Report Discovery & UE5 Import
def _discover_wave12_entries(report_path: Path) -> list[dict[str, Any]]:
    """Parse wave12-assets-report.json (42 heroProps + 73 cc0Models) with exact per-slot textures."""
    if not report_path.is_file():
        raise FileNotFoundError(f"Missing Wave 1/2 report: {report_path}")
    doc = json.loads(report_path.read_text(encoding="utf-8"))
    entries: list[dict[str, Any]] = []

    for kind, key in (("hero", "heroProps"), ("cc0", "cc0Models")):
        for item in doc.get(key) or []:
            fbx_rel = item.get("fbxPath")
            if not fbx_rel:
                continue
            fbx = (REPO / fbx_rel).resolve()
            if not fbx.is_file():
                continue
            fbx_name = item.get("fbxName") or fbx.stem
            slug = item.get("slug") or fbx_name
            # Build ordered slot -> {BC/N/ORM: {path, channels}}
            slots_ordered: list[str] = []
            slot_tex: dict[str, dict[str, dict[str, Any]]] = {}
            for t in item.get("texturesNormalized") or []:
                s = str(t.get("slot") or "__default__")
                if s not in slot_tex:
                    slots_ordered.append(s)
                    slot_tex[s] = {}
                tk = str(t.get("kind") or "").upper()
                tp = (REPO / t["path"]).resolve() if t.get("path") else None
                if tk in ("BC", "N", "ORM") and tp is not None and tp.is_file():
                    slot_tex[s][tk] = {"path": tp, "channels": int(t.get("channels") or 3)}
            entries.append(
                {
                    "kind": kind,
                    "slug": slug,
                    "name": fbx_name,
                    "fbx": fbx,
                    "ueFolder": f"{UE_WAVE12_ROOT}/Hero" if kind == "hero" else f"{UE_WAVE12_ROOT}/Models/{slug}",
                    "slotsOrdered": slots_ordered,
                    "slotTex": slot_tex,
                    "usedByMaps": item.get("usedByMaps") or [],
                    "recommendedTabletopScale": item.get("recommendedTabletopScale", 0.3),
                    "license": item.get("license", "CC0-1.0"),
                }
            )
    return entries


def _match_slot_textures(imp_name: str, idx: int, slots_ordered: list[str], slot_tex: dict[str, dict[str, dict[str, Any]]]) -> dict[str, dict[str, Any]]:
    if imp_name in slot_tex:
        return slot_tex[imp_name]
    imp_low = clean_ident(imp_name).lower()
    for s in slots_ordered:
        if clean_ident(s).lower() == imp_low:
            return slot_tex[s]
    # Match truncated 63-char Blender material names via _00_ / _01_ index marker or shared prefix
    idx_tok = f"_{idx:02d}_"
    for s in slots_ordered:
        if idx_tok in s:
            return slot_tex[s]
    for s in slots_ordered:
        sl = clean_ident(s).lower()
        if len(imp_low) >= 12 and (sl.startswith(imp_low[:20]) or imp_low.startswith(sl[:20])):
            return slot_tex[s]
    if slots_ordered:
        return slot_tex[slots_ordered[min(idx, len(slots_ordered) - 1)]]
    return {}


def _ue_tex_dest(tex_path: Path, ue_folder: str) -> str:
    """Deduplicate shared textures under Wave12/Textures/<folder>/<stem>; keep model-local textures in ue_folder."""
    parts = [p.lower() for p in tex_path.parts]
    stem = clean_ident(tex_path.stem)
    if len(stem) > 52:
        h6 = hashlib.sha256(stem.encode("utf-8")).hexdigest()[:6]
        tail = stem.split("_")[-1] if "_" in stem else ""
        stem = f"{stem[:40]}_{h6}_{tail}" if tail in ("BC", "N", "ORM") else f"{stem[:44]}_{h6}"
    if "wave12" in parts and "textures" in parts:
        folder = clean_ident(tex_path.parent.name)
        return f"{UE_WAVE12_ROOT}/Textures/{folder}/{stem}"
    return f"{ue_folder}/{stem}"


def import_wave12_assets_ue(force: bool) -> dict[str, Any]:
    eal, mel = u.EditorAssetLibrary, u.MaterialEditingLibrary
    sms = (u.get_editor_subsystem(u.StaticMeshEditorSubsystem) if hasattr(u, "get_editor_subsystem") else None) or getattr(u, "EditorStaticMeshLibrary", None)
    masters = {
        "opaque": u.load_asset(MASTER_OPAQUE),
        "masked": u.load_asset(MASTER_MASKED),
        "translucent": u.load_asset(MASTER_TRANSLUCENT),
    }
    defaults = {k: u.load_asset(v) for k, v in DEFAULT_TEX.items()}
    if masters["opaque"] is None:
        raise RuntimeError(f"Missing master material {MASTER_OPAQUE}")

    entries = _discover_wave12_entries(WAVE12_REPORT_IN)
    tex_cache: dict[str, Any] = {}
    imported: dict[str, Any] = {}
    errors: list[str] = []

    for entry in entries:
        name = entry["name"]
        fbx: Path = entry["fbx"]
        ue_folder = entry["ueFolder"]
        ue_mesh = f"{ue_folder}/{name}"
        fbx_sha = sha256_file(fbx)

        try:
            mesh = u.load_asset(ue_mesh) if eal.does_asset_exist(ue_mesh) else None
            action = "unchanged"
            if mesh is None or force or eal.get_metadata_tag(mesh, SHA_TAG) != fbx_sha:
                action = "reimported" if mesh is not None else "imported"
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
                d.set_editor_property("vertex_color_import_option", u.VertexColorImportOption.IGNORE)
                d.set_editor_property("normal_import_method", u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
                d.set_editor_property("import_uniform_scale", 1.0)
                _setp(d, "auto_generate_collision", False)
                _setp(d, "build_nanite", False)
                _setp(d, "generate_lightmap_u_vs", True)
                _setp(d, "generate_lightmap_uvs", True)

                t = u.AssetImportTask()
                t.set_editor_property("filename", str(fbx))
                t.set_editor_property("destination_path", ue_folder)
                t.set_editor_property("destination_name", name)
                t.set_editor_property("replace_existing", True)
                t.set_editor_property("automated", True)
                t.set_editor_property("save", False)
                t.set_editor_property("factory", u.FbxFactory())
                t.set_editor_property("options", o)
                u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
                mesh = u.load_asset(ue_mesh)
                if mesh is None:
                    raise RuntimeError(f"FBX import returned None for {ue_mesh}")
                eal.set_metadata_tag(mesh, SHA_TAG, fbx_sha)

            # Enforce Nanite OFF, NoCollision, lightmap UVs
            nanite = mesh.get_editor_property("nanite_settings")
            if nanite.get_editor_property("enabled"):
                nanite.set_editor_property("enabled", False)
                mesh.set_editor_property("nanite_settings", nanite)
            if sms is not None and sms.get_simple_collision_count(mesh) > 0:
                sms.remove_collisions(mesh)
            body = mesh.get_editor_property("body_setup")
            if body is not None:
                body.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)

            static_mats = list(mesh.get_editor_property("static_materials"))
            slot_mis: list[str] = []
            for idx, sm_slot in enumerate(static_mats):
                imp_name = str(sm_slot.get_editor_property("imported_material_slot_name"))
                imp_low = clean_ident(imp_name).lower()
                chosen = _match_slot_textures(imp_name, idx, entry["slotsOrdered"], entry["slotTex"])

                base_leaf = name[3:] if name.startswith("SM_") else name
                suffix = f"_{idx:02d}_{clean_ident(imp_name)[:20]}" if len(static_mats) > 1 else ""
                mi_leaf = f"MI_{base_leaf[:36]}{suffix}"
                mi_path = f"{ue_folder}/{mi_leaf}"

                tex_objs = {}
                bc_has_alpha = False
                for k in ("BC", "N", "ORM"):
                    info = chosen.get(k)
                    if info is not None:
                        p: Path = info["path"]
                        if k == "BC" and info.get("channels", 3) == 4:
                            bc_has_alpha = True
                        ue_tex = _ue_tex_dest(p, ue_folder)
                        if ue_tex not in tex_cache:
                            tex_cache[ue_tex] = _import_tex_ue(str(p), ue_tex, k, force)
                        tex_objs[k] = tex_cache[ue_tex]
                    else:
                        tex_objs[k] = defaults[k]

                mode = "opaque"
                if bc_has_alpha or any(tok in imp_low for tok in ("leaf", "leaves", "foliage", "frond", "needle", "vine", "fern", "grass", "branch")):
                    mode = "masked"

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
                if any(tok in imp_low for tok in ("lanternwarm", "lanternglass", "shojiwashi", "sashglass", "shopglass", "cabglass", "cabinglass", "leadedglass", "palazzoglass", "glow", "flame")):
                    mel.set_material_instance_vector_parameter_value(mi, "EmissiveColor", u.LinearColor(1.0, 0.62, 0.24, 1.0))
                    mel.set_material_instance_scalar_parameter_value(mi, "EmissiveIntensity", 1.8)
                mel.update_material_instance(mi)
                eal.save_loaded_asset(mi, False)
                mesh.set_material(idx, mi)
                slot_mis.append(mi_path)

            eal.save_loaded_asset(mesh, False)
            box = mesh.get_bounding_box()
            size_uu = [round(box.max.x - box.min.x, 2), round(box.max.y - box.min.y, 2), round(box.max.z - box.min.z, 2)]
            key_out = entry["slug"] if entry["kind"] == "cc0" else name
            imported[key_out] = {
                "asset": ue_mesh,
                "fbxName": name,
                "kind": entry["kind"],
                "usedByMaps": entry["usedByMaps"],
                "recommendedTabletopScale": entry["recommendedTabletopScale"],
                "action": action,
                "slots": len(static_mats),
                "mis": slot_mis,
                "boundsMinUU": [round(box.min.x, 2), round(box.min.y, 2), round(box.min.z, 2)],
                "boundsMaxUU": [round(box.max.x, 2), round(box.max.y, 2), round(box.max.z, 2)],
                "boundsSizeUU": size_uu,
            }
        except Exception as exc:
            errors.append(f"{name}: {exc}")

    return {"count": len(imported), "uniqueTextures": len(tex_cache), "errors": errors, "assets": imported}


# --------------------------------------------------------------------------- Launcher (Plain Python)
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
    # Pre-generate splat/aux PNGs in plain Python (has numpy+PIL) before launching UE5 bundled Python
    for slug, spec in WAVE2_GROUND_SPECS.items():
        generate_ground_splat_aux(slug, spec, GROUND_STAGING)
    script_arg = Path(__file__).resolve().as_posix() + (" " + " ".join(args_pass) if args_pass else "")
    log_path = REPO / "unreal" / "Unmatched" / "Saved" / "Logs" / "import_wave12_ue5.log"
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
    dt_s = round(time.time() - t0, 1)
    print(f"UnrealEditor-Cmd exited code={proc.returncode} in {dt_s}s (log: {rel_posix(log_path)})")
    return proc.returncode


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--run-ue", action="store_true")
    ap.add_argument("--prep-only", action="store_true")
    ap.add_argument("--grounds-only", action="store_true")
    ap.add_argument("--assets-only", action="store_true")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args(argv)

    if a.prep_only:
        grounds = {slug: generate_ground_splat_aux(slug, spec, GROUND_STAGING) for slug, spec in WAVE2_GROUND_SPECS.items()}
        entries = _discover_wave12_entries(WAVE12_REPORT_IN)
        uniq_tex = {t["path"] for e in entries for s in e["slotTex"].values() for t in s.values()}
        print(json.dumps({"ok": True, "groundsPrepared": len(grounds), "fbxDiscovered": len(entries), "uniqueTextures": len(uniq_tex)}, indent=2))
        return 0

    if a.run_ue and u is None:
        fwd = []
        if a.grounds_only:
            fwd.append("--grounds-only")
        if a.assets_only:
            fwd.append("--assets-only")
        if a.force:
            fwd.append("--force")
        return run_via_ue_cmd(fwd)

    if u is None:
        print("Run with --run-ue or --prep-only from plain Python, or inside UnrealEditor-Cmd.exe", file=sys.stderr)
        return 2

    t0 = time.time()
    report: dict[str, Any] = {
        "schema": "unmatched.wave12-ue5-import/1",
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "engine": str(u.SystemLibrary.get_engine_version()),
    }
    if WAVE12_UE5_REPORT_OUT.is_file():
        try:
            prev = json.loads(WAVE12_UE5_REPORT_OUT.read_text(encoding="utf-8"))
            if "grounds" in prev:
                report["grounds"] = prev["grounds"]
            if "wave12Assets" in prev:
                report["wave12Assets"] = prev["wave12Assets"]
        except Exception:
            pass

    if not a.assets_only:
        report["grounds"] = import_wave2_grounds_ue(a.force)
    if not a.grounds_only:
        report["wave12Assets"] = import_wave12_assets_ue(a.force)

    report["seconds"] = round(time.time() - t0, 1)
    errs = (report.get("wave12Assets") or {}).get("errors") or []
    report["ok"] = len(errs) == 0
    WAVE12_UE5_REPORT_OUT.parent.mkdir(parents=True, exist_ok=True)
    WAVE12_UE5_REPORT_OUT.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(f"WAVE12-UE5-IMPORT ok={report['ok']} grounds={len(report.get('grounds') or {})} assets={(report.get('wave12Assets') or {}).get('count', 0)} errors={len(errs)} sec={report['seconds']}")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    rc = main(sys.argv[1:])
    if u is None:
        sys.exit(rc)
    elif rc != 0:
        raise RuntimeError("import_wave12_ue5 failed")
