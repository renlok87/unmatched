"""Build & render all 49 signature Wave 3 & Wave 4 + Heorot PBR Hero Props (UM_FBX_v1).

Produces production-grade, beveled, UV-mapped, multi-material 3D hero landmarks & 0-credit
fallbacks covering all 19 Wave 3/4 + Heorot maps (+ Shared Marvel Battlefield Item Token):
  - Shared 2K DirectX PBR material bank derived from verified CC0 textures on disk:
      art/mapkit-library/wave34/hero_props/materials/T_W34_<MatKey>_{BC,N,ORM}.png
  - Normalized UM_FBX_v1 static meshes (real-world meters, 1m=100UU, UnitScaleFactor=1.0,
    base-center pivot minZ=0, front -Y in Blender -> +X in UE5, clean triplanar UVs):
      art/mapkit-library/wave34/hero_props/SM_W34_<Name>.fbx
  - Mandatory visual verification contact sheets (Cycles CPU 3/4 renders with real 2K PBR):
      art/mapkit-library/wave34/previews/sheet_wave34_hero_a.png  (Props 01..25)
      art/mapkit-library/wave34/previews/sheet_wave34_hero_b.png  (Props 26..49)
  - Build report:
      art/mapkit-library/wave34/hero_props/hero_props_build_report.json

Usage (plain Python, launches parallel headless Blender 5.2 LTS workers):
  python -B tools/art/map_surface/build_wave34_hero_props.py [--workers 3] [--only SM_W34_HeorotDoor,...]
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import json
import math
import os
from pathlib import Path
import struct
import subprocess
import sys
import time
from typing import Any

import numpy as np

HERE = Path(__file__).resolve()
REPO = HERE.parents[3]
OUT_ROOT = REPO / "art" / "mapkit-library" / "wave34"
HERO_DIR = OUT_ROOT / "hero_props"
MAT_DIR = HERO_DIR / "materials"
PREVIEWS_DIR = OUT_ROOT / "previews"
THUMBS_DIR = PREVIEWS_DIR / "thumbs" / "hero_props"
REPORT_PATH = HERO_DIR / "hero_props_build_report.json"
SHEET_A_PATH = PREVIEWS_DIR / "sheet_wave34_hero_a.png"
SHEET_B_PATH = PREVIEWS_DIR / "sheet_wave34_hero_b.png"

CC0_RAW = REPO / "art" / "material-library" / "cc0-raw"
STARTER_TEX = REPO / "art" / "mapkit-library" / "starter-cc0" / "textures"
WAVE34_TEX = OUT_ROOT / "textures"

PNG_COLOR_CHUNKS = {b"sRGB", b"gAMA", b"cHRM", b"iCCP"}
TEX_SIZE = 2048


def rel(p: Path) -> str:
    try:
        return p.resolve().relative_to(REPO.resolve()).as_posix()
    except ValueError:
        return p.resolve().as_posix()


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def strip_png_color_chunks(path: Path) -> None:
    data = path.read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        return
    out = bytearray(data[:8])
    pos = 8
    while pos + 8 <= len(data):
        length = struct.unpack(">I", data[pos:pos + 4])[0]
        ctype = data[pos + 4:pos + 8]
        end = pos + 12 + length
        if ctype not in PNG_COLOR_CHUNKS:
            out.extend(data[pos:end])
        pos = end
    path.write_bytes(bytes(out))


def find_blender(explicit: str | None = None) -> Path:
    cands: list[Path] = []
    if explicit:
        cands.append(Path(explicit))
    if os.environ.get("BLENDER"):
        cands.append(Path(os.environ["BLENDER"]))
    bf = Path(r"C:\Program Files\Blender Foundation")
    if bf.is_dir():
        for d in sorted(bf.glob("Blender 5.*"), reverse=True):
            cands.append(d / "blender.exe")
        for d in sorted(bf.glob("Blender *"), reverse=True):
            cands.append(d / "blender.exe")
    for c in cands:
        if c.is_file():
            return c.resolve()
    raise FileNotFoundError("Blender 5.x executable not found.")


# --------------------------------------------------------------------------- 2K CC0 PBR Material Bank
def _find_cc0_source(candidates: list[str]) -> tuple[str, Path, Path | None, Path | None, str]:
    """Locate (source_id, bc_path, n_dx_path, orm_or_rough_path, kind) across wave34/starter/cc0-raw."""
    for cid in candidates:
        # 1. Normalized Wave34 textures (already 2K DirectX _BC/_N/_ORM!)
        for root in (WAVE34_TEX, STARTER_TEX):
            d = root / cid
            if d.is_dir():
                bcs = sorted(d.glob("*_BC.png"))
                ns = sorted(d.glob("*_N.png"))
                orms = sorted(d.glob("*_ORM.png"))
                if bcs:
                    return cid, bcs[0], (ns[0] if ns else None), (orms[0] if orms else None), "normalized"
        # 2. Local art/material-library/cc0-raw/<id>/
        d_raw = CC0_RAW / cid
        if d_raw.is_dir():
            bc = next(iter(sorted(d_raw.glob("*_Color.*"))), None)
            nd = next(iter(sorted(d_raw.glob("*_NormalDX.*"))), None)
            rg = next(iter(sorted(d_raw.glob("*_Roughness.*"))), None)
            if bc:
                return cid, bc, nd, rg, "cc0raw"
    raise FileNotFoundError(f"No CC0 texture found among candidates: {candidates}")


# Material recipes: key -> (source_candidates, tint_rgb, sat_mul, val_mul, rough_range, metal_val, pattern)
MATERIAL_RECIPES: dict[str, dict[str, Any]] = {
    "DarkOak": {"src": ["Wood051", "dark_wooden_planks", "Planks023A"], "tint": (0.86, 0.80, 0.74), "sat": 0.90, "val": 0.76, "rough": (0.48, 0.80), "metal": 0.0},
    "WeatheredTimber": {"src": ["Planks039", "dark_wooden_planks", "Planks023A"], "tint": (0.90, 0.86, 0.80), "sat": 0.82, "val": 0.88, "rough": (0.58, 0.88), "metal": 0.0},
    "CedarWood": {"src": ["Wood066", "Planks023A", "Wood051"], "tint": (1.00, 0.84, 0.70), "sat": 0.92, "val": 0.85, "rough": (0.50, 0.82), "metal": 0.0},
    "Mahogany": {"src": ["dark_paneled_wood", "Wood051", "Wood066"], "tint": (0.85, 0.56, 0.44), "sat": 0.95, "val": 0.68, "rough": (0.30, 0.56), "metal": 0.0},
    "RedBarnWood": {"src": ["WoodSiding005", "PaintedWood007A", "Planks039", "Planks023A"], "tint": (0.82, 0.24, 0.19), "sat": 0.75, "val": 0.85, "rough": (0.62, 0.90), "metal": 0.0, "colorize": True},
    "CrimsonWood": {"src": ["Wood066", "Wood051"], "tint": (0.76, 0.14, 0.14), "sat": 0.88, "val": 0.82, "rough": (0.28, 0.50), "metal": 0.0, "colorize": True},
    "CandyWood": {"src": ["Wood066", "Planks023A"], "tint": (0.95, 0.92, 0.86), "sat": 0.95, "val": 0.95, "rough": (0.32, 0.55), "metal": 0.0, "pattern": "candy"},
    "ForgedIron": {"src": ["Metal038", "Metal009", "Metal022"], "tint": (0.78, 0.82, 0.88), "sat": 0.55, "val": 0.68, "rough": (0.34, 0.62), "metal": 0.86},
    "GalvanizedSteel": {"src": ["Metal022", "MetalPlates013", "Metal042A"], "tint": (0.92, 0.95, 0.98), "sat": 0.40, "val": 0.88, "rough": (0.34, 0.58), "metal": 0.84},
    "BrushedAluminum": {"src": ["Metal042A", "Metal032", "Metal022"], "tint": (0.95, 0.97, 1.00), "sat": 0.25, "val": 0.96, "rough": (0.22, 0.38), "metal": 0.92},
    "NavalDeckSteel": {"src": ["metal_plate_02", "MetalPlates013", "Metal038"], "tint": (0.58, 0.64, 0.72), "sat": 0.45, "val": 0.74, "rough": (0.38, 0.66), "metal": 0.76},
    "CorrugatedRust": {"src": ["CorrugatedSteel007A", "CorrugatedSteel009", "Metal017"], "tint": (0.92, 0.84, 0.76), "sat": 0.85, "val": 0.84, "rough": (0.48, 0.82), "metal": 0.58},
    "ContainerBlue": {"src": ["CorrugatedSteel009", "CorrugatedSteel007A", "MetalPlates013"], "tint": (0.20, 0.42, 0.66), "sat": 0.78, "val": 0.82, "rough": (0.44, 0.74), "metal": 0.45, "colorize": True},
    "HazardYellow": {"src": ["PaintedMetal008", "MetalPlates013", "Metal022"], "tint": (0.96, 0.76, 0.16), "sat": 0.95, "val": 0.95, "rough": (0.38, 0.65), "metal": 0.35, "pattern": "hazard"},
    "SteelGrating": {"src": ["MetalWalkway010", "DiamondPlate008C", "MetalPlates013", "Metal038"], "tint": (0.72, 0.76, 0.82), "sat": 0.35, "val": 0.76, "rough": (0.36, 0.62), "metal": 0.82},
    "GildedBrass": {"src": ["Metal048A", "Metal049A", "Metal008"], "tint": (1.00, 0.84, 0.46), "sat": 0.92, "val": 0.92, "rough": (0.24, 0.44), "metal": 0.92},
    "WeatheredBronze": {"src": ["Metal034", "Metal048A", "Metal009"], "tint": (0.58, 0.54, 0.46), "sat": 0.68, "val": 0.74, "rough": (0.32, 0.56), "metal": 0.84},
    "LockerTeal": {"src": ["PaintedMetal004", "PaintedMetal006", "Metal022"], "tint": (0.36, 0.54, 0.58), "sat": 0.62, "val": 0.82, "rough": (0.36, 0.62), "metal": 0.32, "colorize": True},
    "DumpsterGreen": {"src": ["PaintedMetal014", "Metal017", "MetalPlates013"], "tint": (0.24, 0.40, 0.28), "sat": 0.68, "val": 0.76, "rough": (0.50, 0.84), "metal": 0.35, "colorize": True},
    "RedBrick": {"src": ["Bricks076A", "medieval_red_brick", "Bricks097"], "tint": (0.95, 0.84, 0.78), "sat": 0.90, "val": 0.84, "rough": (0.68, 0.92), "metal": 0.0},
    "BabylonLapis": {"src": ["Tiles143", "Bricks097", "Marble012"], "tint": (0.14, 0.34, 0.74), "sat": 0.92, "val": 0.88, "rough": (0.22, 0.44), "metal": 0.08, "colorize": True},
    "Sandstone": {"src": ["sandstone_blocks_04", "old_sandstone_02", "PavingStones138"], "tint": (1.00, 0.90, 0.72), "sat": 0.85, "val": 0.94, "rough": (0.68, 0.92), "metal": 0.0},
    "BasaltStone": {"src": ["Rock058", "Rock030"], "tint": (0.72, 0.70, 0.68), "sat": 0.55, "val": 0.74, "rough": (0.66, 0.92), "metal": 0.0},
    "FortressSlate": {"src": ["castle_wall_slates", "Rock030", "PavingStones138"], "tint": (0.74, 0.76, 0.80), "sat": 0.55, "val": 0.82, "rough": (0.66, 0.92), "metal": 0.0},
    "MossyGranite": {"src": ["mossy_stone_wall", "Rock058", "Moss002"], "tint": (0.76, 0.84, 0.72), "sat": 0.82, "val": 0.82, "rough": (0.68, 0.92), "metal": 0.0},
    "ReinforcedConcrete": {"src": ["Concrete049", "concrete_moss", "Concrete034", "Concrete046"], "tint": (0.86, 0.86, 0.84), "sat": 0.65, "val": 0.86, "rough": (0.68, 0.92), "metal": 0.0},
    "StuccoCream": {"src": ["rough_plaster_03", "Concrete031", "Marble012"], "tint": (0.96, 0.90, 0.78), "sat": 0.72, "val": 0.94, "rough": (0.66, 0.88), "metal": 0.0},
    "TerracottaTile": {"src": ["clay_roof_tiles", "Tiles143", "Bricks097"], "tint": (0.88, 0.44, 0.28), "sat": 0.88, "val": 0.88, "rough": (0.58, 0.84), "metal": 0.0, "colorize": True},
    "SlateRoof": {"src": ["roof_slates_02", "Rock030", "PavingStones138"], "tint": (0.58, 0.62, 0.68), "sat": 0.55, "val": 0.76, "rough": (0.56, 0.82), "metal": 0.0},
    "CrystalQuartz": {"src": ["Ice003", "Onyx015", "Marble012"], "tint": (0.64, 0.86, 0.98), "sat": 0.82, "val": 0.96, "rough": (0.12, 0.28), "metal": 0.12, "colorize": True},
    "FrostIce": {"src": ["Ice003", "Snow004", "Marble012"], "tint": (0.76, 0.88, 0.98), "sat": 0.65, "val": 0.95, "rough": (0.18, 0.42), "metal": 0.04, "colorize": True},
    "AgedBone": {"src": ["Marble012", "Concrete031"], "tint": (0.90, 0.84, 0.72), "sat": 0.68, "val": 0.88, "rough": (0.52, 0.76), "metal": 0.0},
    "CrimsonCloth": {"src": ["velour_velvet", "Fabric061", "Fabric019"], "tint": (0.72, 0.12, 0.14), "sat": 0.92, "val": 0.84, "rough": (0.68, 0.92), "metal": 0.0, "colorize": True},
    "PaintedShield": {"src": ["Wood066", "Planks023A"], "tint": (0.78, 0.28, 0.18), "sat": 0.85, "val": 0.85, "rough": (0.48, 0.78), "metal": 0.0, "pattern": "shield"},
    "FoliageMoss": {"src": ["Moss002", "Grass005", "LeafSet024"], "tint": (0.62, 0.78, 0.46), "sat": 0.88, "val": 0.78, "rough": (0.66, 0.92), "metal": 0.0},
    "TintedGlass": {"src": ["Onyx015", "Metal042A"], "tint": (0.28, 0.46, 0.56), "sat": 0.70, "val": 0.62, "rough": (0.06, 0.18), "metal": 0.22, "colorize": True},
    "GlowingEmber": {"src": ["burned_ground_01", "Rock058"], "tint": (1.00, 0.44, 0.10), "sat": 1.00, "val": 1.00, "rough": (0.55, 0.85), "metal": 0.0, "colorize": True},
    "LeatherBelt": {"src": ["Leather026", "Leather030", "Rope001"], "tint": (0.62, 0.52, 0.44), "sat": 0.75, "val": 0.72, "rough": (0.54, 0.82), "metal": 0.0},
}


def build_material_bank(force: bool = False) -> dict[str, Any]:
    from PIL import Image

    MAT_DIR.mkdir(parents=True, exist_ok=True)
    bank_meta: dict[str, Any] = {}
    for mkey, cfg in MATERIAL_RECIPES.items():
        bc_p = MAT_DIR / f"T_W34_{mkey}_BC.png"
        n_p = MAT_DIR / f"T_W34_{mkey}_N.png"
        orm_p = MAT_DIR / f"T_W34_{mkey}_ORM.png"
        src_id, src_bc, src_n, src_orm, kind = _find_cc0_source(cfg["src"])

        if not force and bc_p.is_file() and n_p.is_file() and orm_p.is_file():
            bank_meta[mkey] = {
                "materialSlot": f"M_W34_{mkey}",
                "sourceCC0": src_id,
                "BC": rel(bc_p), "N": rel(n_p), "ORM": rel(orm_p),
            }
            continue

        im_bc = Image.open(src_bc).convert("RGB").resize((TEX_SIZE, TEX_SIZE), Image.LANCZOS)
        bc = np.asarray(im_bc, dtype=np.float64) / 255.0
        luma = (bc @ np.array([0.2126, 0.7152, 0.0722]))[..., None]

        if cfg.get("colorize"):
            # Preserve photographic grain/micro-contrast while tinting cleanly
            luma_norm = np.clip((luma - 0.5) * 0.75 + 0.62, 0.18, 1.0)
            bc = luma_norm * np.array(cfg["tint"])[None, None, :] * float(cfg["val"])
        else:
            bc = (luma + (bc - luma) * float(cfg["sat"])) * np.array(cfg["tint"])[None, None, :] * float(cfg["val"])

        pat = cfg.get("pattern")
        if pat == "hazard":
            yy, xx = np.mgrid[0:TEX_SIZE, 0:TEX_SIZE]
            stripe = (((xx + yy) // 128) % 2 == 0).astype(np.float64)[..., None]
            wear = np.clip(luma * 1.15, 0.35, 1.0)
            bc = wear * (stripe * np.array([0.92, 0.68, 0.10]) + (1.0 - stripe) * np.array([0.11, 0.11, 0.12]))
        elif pat == "candy":
            yy, xx = np.mgrid[0:TEX_SIZE, 0:TEX_SIZE]
            stripe = (((xx + yy) // 170) % 2 == 0).astype(np.float64)[..., None]
            wear = np.clip(0.65 + 0.35 * luma, 0.45, 1.0)
            bc = wear * (stripe * np.array([0.78, 0.12, 0.14]) + (1.0 - stripe) * np.array([0.92, 0.88, 0.80]))
        elif pat == "shield":
            yy, xx = np.mgrid[0:TEX_SIZE, 0:TEX_SIZE]
            quad = (((xx < TEX_SIZE // 2) ^ (yy < TEX_SIZE // 2))).astype(np.float64)[..., None]
            wear = np.clip(0.55 + 0.55 * luma, 0.35, 1.0)
            bc = wear * (quad * np.array([0.72, 0.18, 0.14]) + (1.0 - quad) * np.array([0.82, 0.66, 0.32]))

        bc = np.clip(bc, 0.0, 1.0)

        if src_n and src_n.is_file():
            n_arr = np.asarray(Image.open(src_n).convert("RGB").resize((TEX_SIZE, TEX_SIZE), Image.LANCZOS), dtype=np.float64) / 255.0
        else:
            n_arr = np.zeros((TEX_SIZE, TEX_SIZE, 3), dtype=np.float64)
            n_arr[..., 0] = 0.5
            n_arr[..., 1] = 0.5
            n_arr[..., 2] = 1.0

        r_lo, r_hi = cfg["rough"]
        if src_orm and src_orm.is_file():
            if kind == "normalized":
                o_arr = np.asarray(Image.open(src_orm).convert("RGB").resize((TEX_SIZE, TEX_SIZE), Image.LANCZOS), dtype=np.float64) / 255.0
                ao = o_arr[..., 0]
                r_raw = o_arr[..., 1]
            else:
                ao = np.clip(0.78 + 0.22 * luma[..., 0], 0.68, 1.0)
                r_raw = np.asarray(Image.open(src_orm).convert("L").resize((TEX_SIZE, TEX_SIZE), Image.LANCZOS), dtype=np.float64) / 255.0
        else:
            ao = np.clip(0.78 + 0.22 * luma[..., 0], 0.68, 1.0)
            r_raw = np.full((TEX_SIZE, TEX_SIZE), 0.5, dtype=np.float64)

        r_span = max(float(r_raw.max() - r_raw.min()), 1e-4)
        rough = np.clip(r_lo + (r_hi - r_lo) * ((r_raw - r_raw.min()) / r_span), 0.04, 0.98)
        metal = np.full((TEX_SIZE, TEX_SIZE), float(cfg["metal"]), dtype=np.float64)
        orm = np.stack([ao, rough, metal], axis=-1)

        Image.fromarray((bc * 255.0 + 0.5).astype(np.uint8), mode="RGB").save(bc_p, format="PNG", compress_level=6)
        Image.fromarray((np.clip(n_arr, 0.0, 1.0) * 255.0 + 0.5).astype(np.uint8), mode="RGB").save(n_p, format="PNG", compress_level=6)
        strip_png_color_chunks(n_p)
        Image.fromarray((np.clip(orm, 0.0, 1.0) * 255.0 + 0.5).astype(np.uint8), mode="RGB").save(orm_p, format="PNG", compress_level=6)
        strip_png_color_chunks(orm_p)

        bank_meta[mkey] = {
            "materialSlot": f"M_W34_{mkey}",
            "sourceCC0": src_id,
            "BC": rel(bc_p), "N": rel(n_p), "ORM": rel(orm_p),
        }
    print(f"[materials] Ready: {len(bank_meta)} shared 2K DirectX CC0 PBR materials in {rel(MAT_DIR)}", flush=True)
    return bank_meta


# --------------------------------------------------------------------------- 49 Hero Prop Registry
HERO_SPECS: list[dict[str, Any]] = [
    # Group A (01..25) -> sheet_wave34_hero_a.png
    {"name": "SM_W34_HeorotDoor", "map": "heorot", "title": "Heorot Mead-Hall Door Token", "sheet": "A"},
    {"name": "SM_W34_MeadHallGable", "map": "heorot", "title": "Heorot Dragon Timber Gable", "sheet": "A"},
    {"name": "SM_W34_VikingShieldRack", "map": "heorot", "title": "Viking Shield & Spear Rack", "sheet": "A"},
    {"name": "SM_W34_HearthPit", "map": "heorot", "title": "Longhouse Stone Hearth Pit", "sheet": "A"},
    {"name": "SM_W34_BabylonArch", "map": "hanging-gardens", "title": "Babylonian Ishtar Lapis Arch", "sheet": "A"},
    {"name": "SM_W34_TerracePlanter", "map": "hanging-gardens", "title": "Stepped Aqueduct Planter", "sheet": "A"},
    {"name": "SM_W34_MinePortal", "map": "king-solomons-mine", "title": "Timber-Shored Mine Portal", "sheet": "A"},
    {"name": "SM_W34_StoneIdol", "map": "king-solomons-mine", "title": "Basalt Guardian Stone Idol", "sheet": "A"},
    {"name": "SM_W34_QuartzVein", "map": "king-solomons-mine", "title": "Crystalline Quartz Boulder", "sheet": "A"},
    {"name": "SM_W34_ElectricFence", "map": "raptor-paddock", "title": "Jurassic Electric Fence Bay", "sheet": "A"},
    {"name": "SM_W34_WatchtowerGantry", "map": "raptor-paddock", "title": "Paddock Watchtower Gantry", "sheet": "A"},
    {"name": "SM_W34_BunkerWall", "map": "t-rex-paddock", "title": "Reinforced Paddock Bunker", "sheet": "A"},
    {"name": "SM_W34_NYFireEscape", "map": "hells-kitchen", "title": "NY Brick Tenement Fire Escape", "sheet": "A"},
    {"name": "SM_W34_RooftopWaterTower", "map": "hells-kitchen", "title": "NY Cedar Rooftop Water Tower", "sheet": "A"},
    {"name": "SM_W34_AlleyDumpster", "map": "hells-kitchen", "title": "Weathered Alley Dumpster", "sheet": "A"},
    {"name": "SM_W34_CarrierTurbine", "map": "helicarrier", "title": "Helicarrier Ducted Turbine", "sheet": "A"},
    {"name": "SM_W34_JetBlastDeflector", "map": "helicarrier", "title": "Naval Jet Blast Deflector", "sheet": "A"},
    {"name": "SM_W34_RadarConsole", "map": "helicarrier", "title": "SHIELD Tactical Radar Array", "sheet": "A"},
    {"name": "SM_W34_FerrisWheelRim", "map": "navy-pier", "title": "Navy Pier Ferris Wheel Arch", "sheet": "A"},
    {"name": "SM_W34_CargoContainer", "map": "navy-pier", "title": "Corrugated Shipping Container", "sheet": "A"},
    {"name": "SM_W34_PierBollardRail", "map": "navy-pier", "title": "Lakefront Bollard & Chain Rail", "sheet": "A"},
    {"name": "SM_W34_VishantiWindow", "map": "sanctum-sanctorum", "title": "Seal of the Vishanti Window", "sheet": "A"},
    {"name": "SM_W34_ArcaneBookcase", "map": "sanctum-sanctorum", "title": "Mahogany Arcane Bookcase", "sheet": "A"},
    {"name": "SM_W34_CloakReliquary", "map": "sanctum-sanctorum", "title": "Crimson Cloak Reliquary Case", "sheet": "A"},
    {"name": "SM_W34_PrisonCellHex", "map": "the-raft", "title": "Raft Hex Supermax Cell Bay", "sheet": "A"},
    # Group B (26..49) -> sheet_wave34_hero_b.png
    {"name": "SM_W34_SteelCatwalk", "map": "the-raft", "title": "Industrial Grating Catwalk", "sheet": "B"},
    {"name": "SM_W34_MarvelItemToken", "map": "marvel-shared", "title": "Marvel Tactical Item Plinth", "sheet": "B"},
    {"name": "SM_W34_WitcherKeepWall", "map": "kaer-morhen", "title": "Kaer Morhen Ruined Keep Wall", "sheet": "B"},
    {"name": "SM_W34_WitcherPendulum", "map": "kaer-morhen", "title": "Kaer Morhen Training Pendulum", "sheet": "B"},
    {"name": "SM_W34_LeshenTotem", "map": "fayrlund-forest", "title": "Leshen Antler Skull Totem", "sheet": "B"},
    {"name": "SM_W34_StandingStone", "map": "fayrlund-forest", "title": "Mossy Runic Standing Stone", "sheet": "B"},
    {"name": "SM_W34_NovigradHouse", "map": "streets-of-novigrad", "title": "Novigrad Timber Townhouse Bay", "sheet": "B"},
    {"name": "SM_W34_EternalFireBrazier", "map": "streets-of-novigrad", "title": "Gothic Eternal Fire Brazier", "sheet": "B"},
    {"name": "SM_W34_NaglfarProw", "map": "naglfar", "title": "Naglfar Frosted Dragon Prow", "sheet": "B"},
    {"name": "SM_W34_BoneGunwale", "map": "naglfar", "title": "Naglfar Bone Rail & Hatch", "sheet": "B"},
    {"name": "SM_W34_SpanishArch", "map": "sunnydale-high", "title": "Sunnydale Spanish Arcade Arch", "sheet": "B"},
    {"name": "SM_W34_HellmouthFountain", "map": "sunnydale-high", "title": "Octagonal Courtyard Fountain", "sheet": "B"},
    {"name": "SM_W34_SchoolLockers", "map": "sunnydale-high", "title": "1990s Steel Hallway Lockers", "sheet": "B"},
    {"name": "SM_W34_BronzeStageTruss", "map": "the-bronze", "title": "Bronze Lighting Truss & Amps", "sheet": "B"},
    {"name": "SM_W34_ClubBarCounter", "map": "the-bronze", "title": "1990s Nightclub Bar Counter", "sheet": "B"},
    {"name": "SM_W34_ToyConveyor", "map": "santas-workshop", "title": "Workshop Toy Conveyor Bay", "sheet": "B"},
    {"name": "SM_W34_WorkshopPillar", "map": "santas-workshop", "title": "North Pole Candy Timber Beam", "sheet": "B"},
    {"name": "SM_W34_GiftSleigh", "map": "santas-workshop", "title": "Ornate Crimson & Gold Sleigh", "sheet": "B"},
    {"name": "SM_W34_FlyingSaucer", "map": "mcminnville-or", "title": "1950s Retro Brushed UFO Saucer", "sheet": "B"},
    {"name": "SM_W34_OregonBarn", "map": "mcminnville-or", "title": "Oregon Red Barn & Grain Silo", "sheet": "B"},
    {"name": "SM_W34_FarmFencePost", "map": "mcminnville-or", "title": "Split-Cedar Fence & Marker", "sheet": "B"},
    {"name": "SM_W34_TrussBridge", "map": "point-pleasant", "title": "1966 Silver Bridge Truss Span", "sheet": "B"},
    {"name": "SM_W34_MothmanStatue", "map": "point-pleasant", "title": "Winged Mothman Bronze Statue", "sheet": "B"},
    {"name": "SM_W34_TNTBunker", "map": "point-pleasant", "title": "WWII Grass-Mounded TNT Bunker", "sheet": "B"},
]


# --------------------------------------------------------------------------- Blender Worker (Geometry + Export + Cycles Render)
def blender_worker_main(argv: list[str]) -> int:
    import bmesh
    import bpy
    from mathutils import Euler, Matrix, Vector

    ap = argparse.ArgumentParser()
    ap.add_argument("--blender-worker", action="store_true")
    ap.add_argument("--names", required=True)
    ap.add_argument("--bank-json", required=True)
    ap.add_argument("--out-json", required=True)
    args = ap.parse_args(argv)

    names = [n.strip() for n in args.names.split(",") if n.strip()]
    bank_meta = json.loads(Path(args.bank_json).read_text(encoding="utf-8"))

    sys.path.insert(0, str(REPO / "tools" / "art" / "env_kit"))
    import k_blender as K  # noqa: E402
    S = K.S
    PRESET = K.preset()

    # --- Reusable sculptural / architectural bmesh builder class
    class PropBuilder:
        def __init__(self):
            self.bm = bmesh.new()
            self.mats: list[str] = []
            self.mat_map: dict[str, int] = {}

        def mat(self, key: str) -> int:
            if key not in self.mat_map:
                self.mat_map[key] = len(self.mats)
                self.mats.append(key)
            return self.mat_map[key]

        def _tag(self, geom: list, m_idx: int, smooth: bool = False) -> None:
            for el in geom:
                if isinstance(el, bmesh.types.BMFace):
                    el.material_index = m_idx
                    el.smooth = smooth

        def box(self, center, size, rot=(0.0, 0.0, 0.0), bevel=0.015, mat="DarkOak", segs=1):
            mi = self.mat(mat)
            sx, sy, sz = size
            mat_x = Matrix.Translation(Vector(center)) @ Euler(rot, "XYZ").to_matrix().to_4x4() @ Matrix.Diagonal((sx, sy, sz, 1.0))
            res = bmesh.ops.create_cube(self.bm, size=1.0, matrix=mat_x)
            verts = res["verts"]
            faces = list({f for v in verts for f in v.link_faces})
            edges = list({e for v in verts for e in v.link_edges})
            self._tag(faces, mi, False)
            if bevel and bevel > 0.0:
                b_amt = min(bevel, min(sx, sy, sz) * 0.28)
                if b_amt > 1e-4:
                    bres = bmesh.ops.bevel(self.bm, geom=edges, offset=b_amt, segments=segs, affect="EDGES", clamp_overlap=True)
                    self._tag(bres.get("faces", []), mi, False)
            return verts

        def cyl(self, p0, p1, r0, r1=None, segs=14, mat="ForgedIron", cap=True, smooth=True):
            mi = self.mat(mat)
            v0, v1 = Vector(p0), Vector(p1)
            diff = v1 - v0
            length = diff.length
            if length < 1e-5:
                return []
            r1 = r0 if r1 is None else r1
            mid = (v0 + v1) * 0.5
            quat = Vector((0, 0, 1)).rotation_difference(diff.normalized())
            M = Matrix.Translation(mid) @ quat.to_matrix().to_4x4()
            res = bmesh.ops.create_cone(
                self.bm, cap_ends=cap, cap_tris=False, segments=segs,
                radius1=r0, radius2=r1, depth=length, matrix=M,
            )
            faces = list({f for v in res["verts"] for f in v.link_faces})
            self._tag(faces, mi, smooth)
            return res["verts"]

        def sphere(self, center, radii, segs=14, rings=10, mat="ForgedIron", smooth=True):
            mi = self.mat(mat)
            rx, ry, rz = (radii, radii, radii) if isinstance(radii, (int, float)) else radii
            M = Matrix.Translation(Vector(center)) @ Matrix.Diagonal((rx, ry, rz, 1.0))
            res = bmesh.ops.create_uvsphere(self.bm, u_segments=segs, v_segments=rings, radius=1.0, matrix=M)
            faces = list({f for v in res["verts"] for f in v.link_faces})
            self._tag(faces, mi, smooth)
            return res["verts"]

        def lathe(self, profile_rz, segs=24, center=(0.0, 0.0, 0.0), rot=(0.0, 0.0, 0.0), mat="GildedBrass", close_bottom=True, close_top=True, smooth=True):
            mi = self.mat(mat)
            M = Matrix.Translation(Vector(center)) @ Euler(rot, "XYZ").to_matrix().to_4x4()
            rings_v = []
            for rr, zz in profile_rz:
                ring = []
                for k in range(segs):
                    ang = 2.0 * math.pi * k / segs
                    p = M @ Vector((rr * math.cos(ang), rr * math.sin(ang), zz))
                    ring.append(self.bm.verts.new(p))
                rings_v.append(ring)
            new_faces = []
            for j in range(len(rings_v) - 1):
                rA, rB = rings_v[j], rings_v[j + 1]
                for k in range(segs):
                    kn = (k + 1) % segs
                    try:
                        f = self.bm.faces.new((rA[k], rA[kn], rB[kn], rB[k]))
                        new_faces.append(f)
                    except ValueError:
                        pass
            if close_bottom and profile_rz[0][0] > 1e-4:
                try:
                    new_faces.append(self.bm.faces.new(list(reversed(rings_v[0]))))
                except ValueError:
                    pass
            if close_top and profile_rz[-1][0] > 1e-4:
                try:
                    new_faces.append(self.bm.faces.new(rings_v[-1]))
                except ValueError:
                    pass
            bmesh.ops.recalc_face_normals(self.bm, faces=new_faces)
            self._tag(new_faces, mi, smooth)

        def arch(self, center, radius, thickness, depth, segs=14, mat="Sandstone", pointed=False, start_ang=0.0, end_ang=math.pi):
            """Arch spanning along X (width) and Z (up), thickness radial, depth along Y."""
            cx, cy, cz = center
            pts = []
            for k in range(segs + 1):
                t = k / segs
                ang = start_ang + t * (end_ang - start_ang)
                r_mod = radius * (1.0 + 0.18 * math.sin(ang)) if pointed else radius
                x = cx + r_mod * math.cos(ang)
                z = cz + r_mod * math.sin(ang)
                pts.append((x, z))
            for k in range(segs):
                x0, z0 = pts[k]
                x1, z1 = pts[k + 1]
                mx, mz = (x0 + x1) * 0.5, (z0 + z1) * 0.5
                seg_len = math.hypot(x1 - x0, z1 - z0) + 0.025
                ang_rot = math.atan2(z1 - z0, x1 - x0)
                self.box((mx, cy, mz), (seg_len, depth, thickness), rot=(0.0, -ang_rot, 0.0), bevel=0.012, mat=mat)

        def tube_path(self, pts, radii, segs=10, mat="AgedBone", smooth=True):
            """Sweep connected tapered cylinders along a 3D polyline."""
            for i in range(len(pts) - 1):
                r0 = radii[i] if isinstance(radii, (list, tuple)) else radii
                r1 = radii[i + 1] if isinstance(radii, (list, tuple)) else radii
                self.cyl(pts[i], pts[i + 1], r0, r1, segs=segs, mat=mat, cap=True, smooth=smooth)

        def rock(self, center, radii, seed=1, subdiv=2, mat="BasaltStone"):
            mi = self.mat(mat)
            rng = np.random.default_rng(seed)
            res = bmesh.ops.create_icosphere(self.bm, subdivisions=subdiv, radius=1.0)
            rx, ry, rz = radii
            cx, cy, cz = center
            dirs = rng.normal(size=(7, 3))
            dirs /= np.linalg.norm(dirs, axis=1, keepdims=True)
            freqs = rng.uniform(1.6, 3.8, size=7)
            phases = rng.uniform(0.0, 2 * math.pi, size=7)
            for v in res["verts"]:
                p = np.array([v.co.x, v.co.y, v.co.z])
                disp = 1.0 + 0.14 * sum(math.sin(float(np.dot(p, dirs[k])) * freqs[k] + phases[k]) for k in range(7)) / 3.0
                x, y, z = p[0] * rx * disp, p[1] * ry * disp, p[2] * rz * disp
                if z < -rz * 0.55:
                    z = -rz * 0.55
                v.co = Vector((cx + x, cy + y, cz + z))
            faces = list({f for v in res["verts"] for f in v.link_faces})
            bmesh.ops.recalc_face_normals(self.bm, faces=faces)
            self._tag(faces, mi, False)

        def crystal(self, base, direction, length, radius, mat="CrystalQuartz"):
            d = Vector(direction).normalized()
            p0 = Vector(base)
            p_shaft = p0 + d * (length * 0.78)
            p_tip = p0 + d * length
            self.cyl(p0, p_shaft, radius, radius * 0.88, segs=6, mat=mat, cap=True, smooth=False)
            self.cyl(p_shaft, p_tip, radius * 0.88, 0.004, segs=6, mat=mat, cap=True, smooth=False)

        def gable_roof(self, center, width_x, depth_y, height_z, thick=0.14, mat="SlateRoof"):
            cx, cy, cz = center
            half_w = width_x * 0.5
            slope_len = math.hypot(half_w + 0.15, height_z)
            ang = math.atan2(height_z, half_w)
            self.box((cx - half_w * 0.5, cy, cz + height_z * 0.5), (slope_len, depth_y, thick), rot=(0.0, -ang, 0.0), bevel=0.015, mat=mat)
            self.box((cx + half_w * 0.5, cy, cz + height_z * 0.5), (slope_len, depth_y, thick), rot=(0.0, +ang, 0.0), bevel=0.015, mat=mat)

        def finish_to_object(self, name: str, uv_tile_m: float = 1.25):
            # Recalculate normals, center XY & set minZ=0.0 strictly!
            bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces[:])
            xs = [v.co.x for v in self.bm.verts]
            ys = [v.co.y for v in self.bm.verts]
            zs = [v.co.z for v in self.bm.verts]
            cx = (min(xs) + max(xs)) * 0.5
            cy = (min(ys) + max(ys)) * 0.5
            z0 = min(zs)
            for v in self.bm.verts:
                v.co.x -= cx
                v.co.y -= cy
                v.co.z -= z0

            # Tri-planar world-scale box UV projection (zero stretching, upright wall grain)
            uv_layer = self.bm.loops.layers.uv.new("UVMap")
            for f in self.bm.faces:
                n = f.normal
                ax = 0 if abs(n.x) >= abs(n.y) and abs(n.x) >= abs(n.z) else (1 if abs(n.y) >= abs(n.z) else 2)
                for l in f.loops:
                    p = l.vert.co
                    if ax == 0:
                        u, v = p.y * math.copysign(1.0, n.x), p.z
                    elif ax == 1:
                        u, v = -p.x * math.copysign(1.0, n.y), p.z
                    else:
                        u, v = p.x * math.copysign(1.0, n.z), p.y
                    l[uv_layer].uv = (u / uv_tile_m, v / uv_tile_m)

            bmesh.ops.triangulate(self.bm, faces=self.bm.faces[:])
            me = bpy.data.meshes.new(name)
            self.bm.to_mesh(me)
            self.bm.free()
            me.update()

            obj = bpy.data.objects.new(name, me)
            bpy.context.scene.collection.objects.link(obj)
            for mkey in self.mats:
                mat_name = f"M_W34_{mkey}"
                m = bpy.data.materials.get(mat_name)
                if m is None:
                    info = bank_meta[mkey]
                    m = K.textured_material(
                        mat_name,
                        bc=REPO / info["BC"],
                        n_dx=REPO / info["N"],
                        orm=REPO / info["ORM"],
                    )
                    m.name = mat_name
                me.materials.append(m)
            return obj, self.mats

    # =========================================================================
    # ALL 49 BESPOKE HERO PROP GEOMETRY BUILDERS (Real-World Meters, Front=-Y)
    # =========================================================================
    def build_prop(name: str) -> tuple[PropBuilder, float]:
        b = PropBuilder()
        uv_tile = 1.2

        # ---------------- 1. HEOROT ----------------
        if name == "SM_W34_HeorotDoor":
            # Heavy banded oak-and-iron Viking mead-hall portable door token (1.4m W x 2.2m H)
            b.box((0, 0, 0.06), (1.56, 0.42, 0.12), bevel=0.02, mat="BasaltStone")  # stone plinth base
            for px in (-0.54, -0.36, -0.18, 0.0, 0.18, 0.36, 0.54):
                b.box((px, 0, 1.12), (0.17, 0.14, 1.98), bevel=0.015, mat="DarkOak")
            # Heavy doorframe timber posts + carved lintel
            b.box((-0.68, 0, 1.15), (0.18, 0.28, 2.08), bevel=0.02, mat="WeatheredTimber")
            b.box((+0.68, 0, 1.15), (0.18, 0.28, 2.08), bevel=0.02, mat="WeatheredTimber")
            b.box((0.0, 0, 2.18), (1.72, 0.32, 0.20), bevel=0.025, mat="WeatheredTimber")
            # Iron strap hinges & center cross-bar + rivets + heavy iron ring handles
            for hz in (0.48, 1.12, 1.76):
                b.box((0, -0.09, hz), (1.28, 0.04, 0.11), bevel=0.008, mat="ForgedIron")
                b.box((0, +0.09, hz), (1.28, 0.04, 0.11), bevel=0.008, mat="ForgedIron")
                for rx in (-0.52, -0.26, 0.0, 0.26, 0.52):
                    b.sphere((rx, -0.115, hz), 0.024, segs=8, rings=6, mat="ForgedIron")
                    b.sphere((rx, +0.115, hz), 0.024, segs=8, rings=6, mat="ForgedIron")
            # Iron knocker rings on both faces
            for sy in (-0.13, 0.13):
                b.box((0.36, sy, 1.12), (0.14, 0.04, 0.14), bevel=0.01, mat="GildedBrass")
                for k in range(10):
                    a0, a1 = 2 * math.pi * k / 10, 2 * math.pi * (k + 1) / 10
                    b.cyl((0.36 + 0.11 * math.cos(a0), sy + (0.04 if sy > 0 else -0.04), 0.98 + 0.11 * math.sin(a0)),
                          (0.36 + 0.11 * math.cos(a1), sy + (0.04 if sy > 0 else -0.04), 0.98 + 0.11 * math.sin(a1)),
                          0.018, segs=8, mat="ForgedIron")

        elif name == "SM_W34_MeadHallGable":
            # Carved dragon-head Norse timber gable & stave pillars (4.2m W x 4.4m H)
            b.box((0, 0, 0.18), (4.2, 1.1, 0.36), bevel=0.04, mat="BasaltStone")
            for px in (-1.75, 1.75):
                b.cyl((px, 0, 0.36), (px, 0, 2.55), 0.22, 0.19, segs=12, mat="DarkOak")
                b.box((px, 0, 2.58), (0.54, 0.54, 0.18), bevel=0.02, mat="WeatheredTimber")
            # Horizontal carved stave wall & gable timbers
            b.box((0, 0.12, 1.55), (3.4, 0.42, 2.10), bevel=0.02, mat="DarkOak")
            for sx in (-1.2, -0.6, 0.0, 0.6, 1.2):
                b.box((sx, -0.10, 1.55), (0.14, 0.14, 2.08), bevel=0.015, mat="WeatheredTimber")
            # Steep Norse A-frame bargeboards crossing at apex into dragon-head finials
            b.cyl((-2.15, -0.18, 2.45), (0.35, -0.18, 4.35), 0.14, 0.11, segs=10, mat="CedarWood")
            b.cyl((+2.15, -0.18, 2.45), (-0.35, -0.18, 4.35), 0.14, 0.11, segs=10, mat="CedarWood")
            # Carved dragon head finials at crossed tips
            for sx in (-1, 1):
                b.tube_path([
                    (sx * 0.30, -0.18, 4.30),
                    (sx * 0.56, -0.22, 4.48),
                    (sx * 0.80, -0.24, 4.32),
                    (sx * 0.68, -0.24, 4.18),
                ], [0.11, 0.10, 0.07, 0.04], segs=8, mat="GildedBrass")
            b.gable_roof((0, 0.12, 2.52), 4.1, 1.25, 1.65, thick=0.18, mat="SlateRoof")
            # Iron ridge ornament
            b.box((0, 0.12, 4.15), (0.24, 1.32, 0.16), bevel=0.02, mat="ForgedIron")
            uv_tile = 1.6

        elif name == "SM_W34_VikingShieldRack":
            # Heavy Norse timber rack holding 3 painted round shields & 4 iron-tipped spears
            b.box((0, 0, 0.08), (2.2, 0.68, 0.16), bevel=0.02, mat="WeatheredTimber")
            for px in (-0.95, 0.95):
                b.box((px, 0.12, 0.78), (0.12, 0.14, 1.38), bevel=0.015, mat="DarkOak")
                b.cyl((px, -0.22, 0.12), (px, 0.12, 1.35), 0.055, 0.05, segs=8, mat="DarkOak")
            b.box((0, 0.10, 0.52), (2.05, 0.10, 0.10), bevel=0.01, mat="DarkOak")
            b.box((0, 0.10, 1.25), (2.05, 0.10, 0.10), bevel=0.01, mat="DarkOak")
            # 3 Round painted Viking shields leaning forward with open iron rim & central umbo boss
            for sx, ang in ((-0.65, -0.18), (0.0, -0.15), (0.65, -0.18)):
                b.lathe([(0.01, -0.03), (0.35, -0.03), (0.35, 0.03), (0.01, 0.03)], segs=20,
                        center=(sx, -0.10, 0.72), rot=(math.pi * 0.5 + ang, 0.0, 0.0), mat="PaintedShield")
                b.lathe([(0.34, -0.045), (0.385, -0.045), (0.385, 0.045), (0.34, 0.045), (0.34, -0.045)], segs=20,
                        center=(sx, -0.10, 0.72), rot=(math.pi * 0.5 + ang, 0.0, 0.0), mat="ForgedIron",
                        close_bottom=False, close_top=False)
                b.sphere((sx, -0.15, 0.72), (0.095, 0.065, 0.095), segs=12, rings=8, mat="ForgedIron")
            # 4 Upright Norse spears behind shields
            for sx in (-0.75, -0.25, 0.25, 0.75):
                b.cyl((sx, 0.18, 0.12), (sx * 0.96, 0.08, 1.85), 0.022, 0.020, segs=8, mat="CedarWood")
                b.cyl((sx * 0.96, 0.08, 1.85), (sx * 0.95, 0.07, 2.18), 0.045, 0.004, segs=6, mat="GalvanizedSteel")

        elif name == "SM_W34_HearthPit":
            # Stone-ringed longhouse firepit with charred oak logs, glowing embers & iron cauldron spit
            b.lathe([(0.01, 0.0), (1.02, 0.0), (0.98, 0.14), (0.01, 0.18)], segs=20, center=(0, 0, 0), mat="GlowingEmber")
            for k in range(14):
                ang = 2 * math.pi * k / 14
                b.rock((1.08 * math.cos(ang), 1.08 * math.sin(ang), 0.20), (0.28, 0.24, 0.22), seed=100 + k, subdiv=2, mat="BasaltStone")
            # Crossed charred logs in pit
            for ang in (0.2, 1.1, 2.1, 2.8):
                c, s = math.cos(ang), math.sin(ang)
                b.cyl((-0.72 * c, -0.72 * s, 0.18), (0.68 * c, 0.68 * s, 0.42), 0.085, 0.072, segs=10, mat="DarkOak")
            # Forged iron A-frame spit stands + hanging iron kettle
            for sx in (-1.28, 1.28):
                b.cyl((sx, -0.35, 0.0), (sx * 0.94, 0.0, 1.38), 0.04, 0.035, segs=8, mat="ForgedIron")
                b.cyl((sx, +0.35, 0.0), (sx * 0.94, 0.0, 1.38), 0.04, 0.035, segs=8, mat="ForgedIron")
            b.cyl((-1.32, 0, 1.34), (1.32, 0, 1.34), 0.035, 0.035, segs=8, mat="ForgedIron")
            b.cyl((0, 0, 1.34), (0, 0, 0.88), 0.018, 0.018, segs=6, mat="ForgedIron")
            b.lathe([(0.01, 0.48), (0.26, 0.52), (0.34, 0.70), (0.30, 0.88), (0.33, 0.92), (0.26, 0.90), (0.26, 0.62), (0.01, 0.58)],
                    segs=18, center=(0, 0, 0), mat="ForgedIron")

        # ---------------- 2. HANGING GARDENS ----------------
        elif name == "SM_W34_BabylonArch":
            # Glazed lapis-blue & gold brick Babylonian Ishtar terrace arch (3.8m W x 4.2m H)
            b.box((-1.42, 0, 1.60), (0.96, 1.08, 3.20), bevel=0.03, mat="BabylonLapis")
            b.box((+1.42, 0, 1.60), (0.96, 1.08, 3.20), bevel=0.03, mat="BabylonLapis")
            b.box((-1.42, 0, 0.22), (1.12, 1.22, 0.44), bevel=0.03, mat="Sandstone")
            b.box((+1.42, 0, 0.22), (1.12, 1.22, 0.44), bevel=0.03, mat="Sandstone")
            # Glazed semicircular Ishtar vault arch + upper spandrel wall + stepped Mesopotamian merlons
            b.arch((0, 0, 2.25), 0.98, 0.36, 1.06, segs=16, mat="BabylonLapis")
            b.arch((0, -0.52, 2.25), 1.06, 0.14, 0.10, segs=16, mat="GildedBrass")
            b.arch((0, +0.52, 2.25), 1.06, 0.14, 0.10, segs=16, mat="GildedBrass")
            b.box((0, 0, 3.38), (3.84, 1.06, 0.68), bevel=0.03, mat="BabylonLapis")
            b.box((0, 0, 3.06), (3.96, 1.18, 0.14), bevel=0.02, mat="GildedBrass")
            b.box((0, 0, 3.74), (3.98, 1.18, 0.14), bevel=0.02, mat="GildedBrass")
            # Stepped Babylonian crenellations along crown
            for mx in (-1.56, -0.78, 0.0, 0.78, 1.56):
                b.box((mx, 0, 3.92), (0.50, 0.96, 0.24), bevel=0.015, mat="BabylonLapis")
                b.box((mx, 0, 4.10), (0.30, 0.92, 0.18), bevel=0.015, mat="Sandstone")
            # Decorative gold relief bands on piers
            for pz in (0.95, 1.65, 2.35):
                b.box((-1.42, 0, pz), (1.02, 1.14, 0.08), bevel=0.01, mat="GildedBrass")
                b.box((+1.42, 0, pz), (1.02, 1.14, 0.08), bevel=0.01, mat="GildedBrass")
            uv_tile = 1.6

        elif name == "SM_W34_TerracePlanter":
            # Sandstone stepped aqueduct planter with cascading vines & water channel
            b.box((0, 0, 0.30), (3.2, 1.6, 0.60), bevel=0.03, mat="Sandstone")
            b.box((0, 0.18, 0.85), (2.7, 1.25, 0.56), bevel=0.03, mat="Sandstone")
            b.box((0, 0.30, 1.38), (2.2, 0.92, 0.52), bevel=0.03, mat="Sandstone")
            # Glazed blue aqueduct water trough lip
            b.box((0, -0.58, 0.62), (3.0, 0.34, 0.14), bevel=0.02, mat="BabylonLapis")
            b.box((0, -0.58, 0.66), (2.8, 0.22, 0.06), bevel=0.01, mat="TintedGlass")
            # Lush cascading moss & vine mounds spilling over each tier
            for vx, vy, vz, sc in (
                (-1.05, -0.35, 0.68, 0.36), (0.0, -0.40, 0.68, 0.42), (1.05, -0.35, 0.68, 0.38),
                (-0.82, -0.15, 1.18, 0.38), (0.15, -0.12, 1.20, 0.44), (0.90, -0.15, 1.16, 0.35),
                (-0.55, 0.28, 1.68, 0.42), (0.0, 0.32, 1.72, 0.46), (0.58, 0.28, 1.68, 0.40),
            ):
                b.rock((vx, vy, vz), (sc * 1.25, sc * 0.95, sc * 0.72), seed=int(abs(vx * 30 + vz * 70)) + 11, subdiv=2, mat="FoliageMoss")
            for k, vx in enumerate((-1.1, -0.45, 0.25, 0.95)):
                b.tube_path([
                    (vx, 0.22, 1.65), (vx + 0.08, -0.25, 1.35), (vx - 0.05, -0.52, 0.92), (vx + 0.04, -0.78, 0.35),
                ], [0.065, 0.055, 0.048, 0.035], segs=8, mat="FoliageMoss")

        # ---------------- 3. KING SOLOMON'S MINE ----------------
        elif name == "SM_W34_MinePortal":
            # Heavy timber-shored mine shaft tunnel entrance into basalt rockface
            b.rock((0, 0.65, 1.65), (2.35, 1.15, 1.75), seed=301, subdiv=2, mat="BasaltStone")
            b.rock((-1.75, 0.30, 1.15), (0.95, 0.95, 1.25), seed=302, subdiv=2, mat="BasaltStone")
            b.rock((+1.75, 0.30, 1.15), (0.95, 0.95, 1.25), seed=303, subdiv=2, mat="BasaltStone")
            # Dark shaft interior backing
            b.box((0, 0.25, 1.25), (1.95, 0.65, 2.40), bevel=0.01, mat="ForgedIron")
            # 3 timber shoring frames stepping forward
            for sy in (-0.82, -0.40, 0.02):
                b.box((-1.04, sy, 1.24), (0.22, 0.22, 2.48), bevel=0.02, mat="WeatheredTimber")
                b.box((+1.04, sy, 1.24), (0.22, 0.22, 2.48), bevel=0.02, mat="WeatheredTimber")
                b.box((0.0, sy, 2.52), (2.42, 0.26, 0.24), bevel=0.02, mat="WeatheredTimber")
                # Diagonal timber knee braces
                b.cyl((-0.95, sy, 1.88), (-0.42, sy, 2.44), 0.08, 0.08, segs=8, mat="DarkOak")
                b.cyl((+0.95, sy, 1.88), (+0.42, sy, 2.44), 0.08, 0.08, segs=8, mat="DarkOak")
            # Overhead lagging planks + iron brackets + mine track rails
            for lx in (-0.75, -0.25, 0.25, 0.75):
                b.box((lx, -0.40, 2.68), (0.38, 1.22, 0.08), bevel=0.01, mat="DarkOak")
            for rx in (-0.48, 0.48):
                b.box((rx, -0.45, 0.08), (0.06, 1.75, 0.08), bevel=0.008, mat="GalvanizedSteel")
            for ty in (-1.15, -0.80, -0.45, -0.10):
                b.box((0, ty, 0.03), (1.35, 0.14, 0.06), bevel=0.008, mat="DarkOak")
            uv_tile = 1.5

        elif name == "SM_W34_StoneIdol":
            # Weathered African basalt guardian monolith/idol (1.5m W x 3.2m H)
            b.box((0, 0, 0.22), (1.48, 1.22, 0.44), bevel=0.04, mat="BasaltStone")
            b.box((0, 0, 0.56), (1.24, 1.02, 0.26), bevel=0.03, mat="BasaltStone")
            # Sculpted monolithic torso & shoulders
            b.box((0, 0, 1.38), (1.02, 0.76, 1.42), bevel=0.06, mat="BasaltStone")
            b.box((0, -0.04, 1.88), (1.28, 0.82, 0.44), bevel=0.06, mat="BasaltStone")
            # Folded carved arms & ceremonial staff/pectoral
            b.box((-0.56, -0.18, 1.38), (0.26, 0.44, 0.88), bevel=0.04, mat="BasaltStone")
            b.box((+0.56, -0.18, 1.38), (0.26, 0.44, 0.88), bevel=0.04, mat="BasaltStone")
            b.box((0, -0.36, 1.18), (0.86, 0.24, 0.28), bevel=0.04, mat="BasaltStone")
            b.box((0, -0.42, 1.56), (0.48, 0.10, 0.24), bevel=0.02, mat="GildedBrass")
            # Monumental carved guardian mask head + tall fluted crown
            b.box((0, -0.02, 2.48), (0.76, 0.74, 0.82), bevel=0.07, mat="BasaltStone")
            b.box((0, -0.40, 2.66), (0.68, 0.16, 0.14), bevel=0.02, mat="BasaltStone")  # brow ridge
            b.box((0, -0.42, 2.44), (0.14, 0.18, 0.34), bevel=0.02, mat="BasaltStone")  # nose bridge
            b.box((0, -0.39, 2.18), (0.36, 0.14, 0.10), bevel=0.02, mat="BasaltStone")  # jaw/mouth
            for ex in (-0.18, 0.18):
                b.sphere((ex, -0.37, 2.54), (0.07, 0.05, 0.05), segs=10, rings=6, mat="GildedBrass")
            # Tiered headdress crown
            b.box((0, 0, 2.98), (0.88, 0.80, 0.24), bevel=0.04, mat="BasaltStone")
            b.box((0, 0, 3.18), (0.64, 0.60, 0.22), bevel=0.03, mat="GildedBrass")
            b.rock((-0.62, 0.24, 0.34), (0.38, 0.34, 0.30), seed=310, mat="MossyGranite")

        elif name == "SM_W34_QuartzVein":
            # Crystalline mineral-veined boulder cluster
            b.rock((0, 0, 0.52), (1.15, 0.92, 0.68), seed=320, subdiv=2, mat="BasaltStone")
            b.rock((-0.72, -0.25, 0.32), (0.58, 0.52, 0.42), seed=321, subdiv=2, mat="BasaltStone")
            b.rock((+0.68, 0.28, 0.36), (0.54, 0.48, 0.44), seed=322, subdiv=2, mat="BasaltStone")
            crystals = [
                ((0.0, 0.0, 0.72), (0.08, -0.05, 1.0), 1.12, 0.20),
                ((-0.26, -0.14, 0.68), (-0.38, -0.22, 0.88), 0.92, 0.15),
                ((+0.28, -0.12, 0.66), (0.42, -0.18, 0.86), 0.86, 0.14),
                ((-0.14, 0.22, 0.70), (-0.18, 0.36, 0.90), 0.80, 0.13),
                ((+0.36, 0.18, 0.62), (0.52, 0.28, 0.78), 0.68, 0.11),
                ((-0.52, -0.22, 0.44), (-0.55, -0.35, 0.72), 0.62, 0.10),
                ((+0.55, -0.24, 0.42), (0.48, -0.40, 0.75), 0.56, 0.09),
            ]
            for base, d, ln, rad in crystals:
                b.crystal(base, d, ln, rad, mat="CrystalQuartz")

        # ---------------- 4. RAPTOR & T-REX PADDOCK ----------------
        elif name == "SM_W34_ElectricFence":
            # Industrial galvanized steel paddock perimeter fence with insulator coils & hazard stripes
            b.box((0, 0, 0.24), (3.4, 0.52, 0.48), bevel=0.03, mat="ReinforcedConcrete")
            b.box((0, -0.25, 0.24), (3.2, 0.06, 0.22), bevel=0.01, mat="HazardYellow")
            # Two main I-beam steel stanchions + angled anti-climb tops
            for sx in (-1.45, 0.0, 1.45):
                b.box((sx, 0, 1.75), (0.14, 0.18, 3.05), bevel=0.012, mat="GalvanizedSteel")
                b.cyl((sx, 0, 3.22), (sx, -0.58, 3.72), 0.055, 0.05, segs=8, mat="GalvanizedSteel")
                b.cyl((sx, 0, 0.50), (sx, 0.52, 0.22), 0.05, 0.05, segs=8, mat="GalvanizedSteel")
            # 8 electrified high-tension cable lines with ceramic insulator coils at each stanchion
            for hz in (0.78, 1.12, 1.46, 1.80, 2.14, 2.48, 2.82, 3.16):
                b.cyl((-1.62, -0.09, hz), (1.62, -0.09, hz), 0.016, 0.016, segs=6, mat="ForgedIron")
                for sx in (-1.45, 0.0, 1.45):
                    b.cyl((sx, -0.02, hz), (sx, -0.14, hz), 0.042, 0.036, segs=10, mat="StuccoCream")
            # 3 overhang cables on angled security top
            for k in range(3):
                t = (k + 1) / 3.0
                b.cyl((-1.62, -0.58 * t, 3.22 + 0.50 * t), (1.62, -0.58 * t, 3.22 + 0.50 * t), 0.014, 0.014, segs=6, mat="ForgedIron")
            # High-voltage warning sign plaque
            b.box((0, -0.12, 2.14), (0.68, 0.04, 0.46), bevel=0.008, mat="HazardYellow")

        elif name == "SM_W34_WatchtowerGantry":
            # Steel Jurassic observation deck bay (3.0m W x 4.2m H)
            for sx in (-1.35, 1.35):
                for sy in (-0.95, 0.95):
                    b.box((sx, sy, 0.14), (0.34, 0.34, 0.28), bevel=0.02, mat="ReinforcedConcrete")
                    b.cyl((sx, sy, 0.28), (sx, sy, 2.55), 0.09, 0.085, segs=10, mat="GalvanizedSteel")
            # Cross X-bracing under deck
            for sy in (-0.95, 0.95):
                b.cyl((-1.35, sy, 0.35), (1.35, sy, 2.45), 0.035, 0.035, segs=8, mat="ForgedIron")
                b.cyl((1.35, sy, 0.35), (-1.35, sy, 2.45), 0.035, 0.035, segs=8, mat="ForgedIron")
            # Grating deck floor + hazard apron
            b.box((0, 0, 2.56), (3.10, 2.25, 0.18), bevel=0.02, mat="SteelGrating")
            b.box((0, -1.12, 2.56), (3.06, 0.08, 0.16), bevel=0.01, mat="HazardYellow")
            # Observation cabin walls, tinted panoramic glazing & cantilevered roof
            b.box((0, 0.35, 3.32), (2.72, 1.42, 1.38), bevel=0.025, mat="ReinforcedConcrete")
            b.box((0, -0.34, 3.55), (2.48, 0.12, 0.72), bevel=0.015, mat="TintedGlass")
            for mx in (-0.82, 0.0, 0.82):
                b.box((mx, -0.36, 3.55), (0.08, 0.14, 0.76), bevel=0.01, mat="GalvanizedSteel")
            b.box((0, 0.10, 4.10), (3.32, 2.45, 0.18), bevel=0.025, mat="CorrugatedRust")
            # Safety railings around front walkway
            for rz in (3.02, 3.45):
                b.cyl((-1.50, -1.06, rz), (1.50, -1.06, rz), 0.025, 0.025, segs=8, mat="GalvanizedSteel")
            for sx in (-1.48, -0.74, 0.0, 0.74, 1.48):
                b.cyl((sx, -1.06, 2.62), (sx, -1.06, 3.48), 0.028, 0.028, segs=8, mat="GalvanizedSteel")
            uv_tile = 1.6

        elif name == "SM_W34_BunkerWall":
            # Weathered reinforced concrete paddock bunker bulkhead with battered buttresses & blast door
            b.box((0, 0, 1.35), (3.8, 1.05, 2.70), bevel=0.05, mat="ReinforcedConcrete")
            b.box((0, 0, 2.78), (4.05, 1.24, 0.24), bevel=0.04, mat="ReinforcedConcrete")
            # Heavy battered concrete buttresses
            for bx in (-1.58, 1.58):
                b.box((bx, -0.52, 1.15), (0.48, 0.56, 2.30), rot=(0.14, 0.0, 0.0), bevel=0.04, mat="ReinforcedConcrete")
            # Recessed armored steel blast door + hazard frame + locking wheel
            b.box((0, -0.50, 1.18), (1.56, 0.14, 2.15), bevel=0.02, mat="HazardYellow")
            b.box((0, -0.54, 1.16), (1.32, 0.14, 1.96), bevel=0.02, mat="NavalDeckSteel")
            for rz in (0.65, 1.16, 1.65):
                b.box((0, -0.62, rz), (1.24, 0.05, 0.09), bevel=0.01, mat="ForgedIron")
            # Blast wheel handle
            b.cyl((0.32, -0.62, 1.16), (0.32, -0.72, 1.16), 0.035, 0.035, segs=8, mat="GalvanizedSteel")
            for k in range(8):
                a0, a1 = 2 * math.pi * k / 8, 2 * math.pi * (k + 1) / 8
                b.cyl((0.32 + 0.14 * math.cos(a0), -0.72, 1.16 + 0.14 * math.sin(a0)),
                      (0.32 + 0.14 * math.cos(a1), -0.72, 1.16 + 0.14 * math.sin(a1)),
                      0.018, segs=6, mat="GalvanizedSteel")
            # Moss overgrowth patches on roof parapet
            b.rock((-1.2, -0.15, 2.94), (0.65, 0.45, 0.20), seed=410, mat="FoliageMoss")
            b.rock((+1.1, 0.12, 2.94), (0.58, 0.42, 0.18), seed=411, mat="FoliageMoss")
            uv_tile = 1.6

        # ---------------- 5. HELL'S KITCHEN ----------------
        elif name == "SM_W34_NYFireEscape":
            # Black-iron zigzag NY tenement brick facade + fire escape balconies & diagonal ladders (3.6m W x 5.2m H)
            b.box((0, 0.45, 2.60), (3.60, 0.72, 5.20), bevel=0.03, mat="RedBrick")
            b.box((0, 0.36, 5.22), (3.82, 0.96, 0.28), bevel=0.03, mat="ReinforcedConcrete")  # roof cornice
            # 2x2 Recessed tenement windows with limestone lintels & sills
            for wz in (1.45, 3.65):
                for wx in (-0.95, 0.95):
                    b.box((wx, 0.09, wz), (0.92, 0.10, 1.38), bevel=0.015, mat="TintedGlass")
                    b.box((wx, 0.04, wz + 0.75), (1.12, 0.18, 0.14), bevel=0.015, mat="ReinforcedConcrete")
                    b.box((wx, 0.04, wz - 0.75), (1.08, 0.18, 0.12), bevel=0.015, mat="ReinforcedConcrete")
            # Two iron grating fire-escape balconies + railings + zigzag stairs + drop ladder
            for bz in (1.05, 3.05):
                b.box((0, -0.45, bz), (3.10, 1.05, 0.09), bevel=0.01, mat="ForgedIron")
                for bx in (-1.35, 0.0, 1.35):
                    b.cyl((bx, 0.08, bz - 0.52), (bx, -0.92, bz), 0.032, 0.032, segs=6, mat="ForgedIron")
                b.cyl((-1.52, -0.95, bz + 0.88), (1.52, -0.95, bz + 0.88), 0.025, 0.025, segs=8, mat="ForgedIron")
                for rx in np.linspace(-1.48, 1.48, 11):
                    b.cyl((float(rx), -0.95, bz), (float(rx), -0.95, bz + 0.88), 0.016, 0.016, segs=6, mat="ForgedIron")
            # Diagonal zigzag stair flight connecting lower & upper balcony
            for sy in (-0.72, -0.24):
                b.cyl((-1.15, sy, 1.08), (1.05, sy, 3.05), 0.032, 0.032, segs=6, mat="ForgedIron")
            for k in range(9):
                t = (k + 0.5) / 9.0
                b.box((-1.15 + 2.20 * t, -0.48, 1.08 + 1.97 * t), (0.22, 0.50, 0.03), bevel=0.004, mat="SteelGrating")
            # Vertical drop ladder on right side
            for lx in (1.15, 1.45):
                b.cyl((lx, -0.96, 0.15), (lx, -0.96, 1.95), 0.022, 0.022, segs=6, mat="ForgedIron")
            for lz in np.linspace(0.30, 1.80, 7):
                b.cyl((1.15, -0.96, float(lz)), (1.45, -0.96, float(lz)), 0.015, 0.015, segs=6, mat="ForgedIron")
            uv_tile = 1.8

        elif name == "SM_W34_RooftopWaterTower":
            # Iconic cedar-stave NY rooftop water tower on X-braced steel trestle (2.4m W x 4.6m H)
            leg_pts = [(-0.82, -0.82), (0.82, -0.82), (0.82, 0.82), (-0.82, 0.82)]
            for lx, ly in leg_pts:
                b.box((lx, ly, 0.12), (0.30, 0.30, 0.24), bevel=0.02, mat="ReinforcedConcrete")
                b.cyl((lx, ly, 0.24), (lx * 0.82, ly * 0.82, 2.05), 0.075, 0.070, segs=8, mat="ForgedIron")
            # Horizontal trestle beams & diagonal cross braces
            for i in range(4):
                x0, y0 = leg_pts[i]
                x1, y1 = leg_pts[(i + 1) % 4]
                b.cyl((x0 * 0.90, y0 * 0.90, 1.15), (x1 * 0.90, y1 * 0.90, 1.15), 0.04, 0.04, segs=6, mat="ForgedIron")
                b.cyl((x0, y0, 0.30), (x1 * 0.82, y1 * 0.82, 2.00), 0.026, 0.026, segs=6, mat="ForgedIron")
                b.cyl((x1, y1, 0.30), (x0 * 0.82, y0 * 0.82, 2.00), 0.026, 0.026, segs=6, mat="ForgedIron")
            b.box((0, 0, 2.06), (1.92, 1.92, 0.14), bevel=0.02, mat="ForgedIron")
            # Cedar stave cylindrical tank + 6 iron tension hoops + conical roof + finial
            b.lathe([(0.01, 2.13), (0.98, 2.13), (0.96, 3.78), (0.01, 3.78)], segs=24, mat="CedarWood")
            for hz in (2.26, 2.50, 2.76, 3.04, 3.34, 3.62):
                b.lathe([(0.96, hz - 0.025), (1.01, hz - 0.025), (1.01, hz + 0.025), (0.96, hz + 0.025)], segs=24, mat="ForgedIron")
            b.lathe([(1.12, 3.76), (1.12, 3.82), (0.02, 4.58)], segs=24, mat="SlateRoof")
            b.cyl((0, 0, 4.55), (0, 0, 4.85), 0.025, 0.012, segs=8, mat="ForgedIron")
            # Center riser pipe down to roof
            b.cyl((0, 0, 0.0), (0, 0, 2.15), 0.13, 0.13, segs=12, mat="CorrugatedRust")

        elif name == "SM_W34_AlleyDumpster":
            # Weathered industrial steel alley dumpster with dual slanted lids & fork pockets
            b.box((0, 0, 0.62), (1.95, 1.18, 1.08), bevel=0.03, mat="DumpsterGreen")
            # Reinforcing side ribs & fork-lift pockets
            for sx in (-0.98, 0.98):
                b.box((sx, 0, 0.42), (0.14, 0.42, 0.24), bevel=0.015, mat="ForgedIron")
            for rx in (-0.65, 0.0, 0.65):
                b.box((rx, -0.60, 0.62), (0.08, 0.05, 1.04), bevel=0.01, mat="DumpsterGreen")
                b.box((rx, +0.60, 0.62), (0.08, 0.05, 1.04), bevel=0.01, mat="DumpsterGreen")
            # Sloped upper collar & dual ribbed lids (one slightly propped ajar!)
            b.box((0, 0, 1.18), (2.02, 1.24, 0.10), bevel=0.015, mat="ForgedIron")
            b.box((-0.49, 0.0, 1.26), (0.94, 1.18, 0.08), rot=(0.06, 0.0, 0.0), bevel=0.015, mat="ForgedIron")
            b.box((+0.49, 0.10, 1.38), (0.94, 1.18, 0.08), rot=(0.30, 0.0, 0.0), bevel=0.015, mat="ForgedIron")
            # 4 caster wheels underneath
            for wx in (-0.78, 0.78):
                for wy in (-0.42, 0.42):
                    b.cyl((wx - 0.04, wy, 0.08), (wx + 0.04, wy, 0.08), 0.08, 0.08, segs=12, mat="ForgedIron")

        # ---------------- 6. HELICARRIER ----------------
        elif name == "SM_W34_CarrierTurbine":
            # Armored steel Helicarrier ducted VTOL lift turbine ring with 8 rotor blades & stator struts
            b.lathe([
                (1.65, 0.0), (2.15, 0.0), (2.22, 0.25), (2.18, 0.78),
                (1.98, 0.98), (1.72, 0.98), (1.60, 0.72), (1.60, 0.18), (1.65, 0.0),
            ], segs=32, mat="NavalDeckSteel", close_bottom=False, close_top=False)
            # Hazard ring accent around upper lip (open hollow ring!)
            b.lathe([(1.74, 0.96), (2.02, 0.96), (2.02, 1.04), (1.74, 1.04), (1.74, 0.96)], segs=32,
                    mat="HazardYellow", close_bottom=False, close_top=False)
            # Central armored rotor hub + spinner cone
            b.lathe([(0.01, 0.08), (0.52, 0.12), (0.56, 0.56), (0.38, 0.88), (0.04, 1.08)], segs=20, mat="GalvanizedSteel")
            # 8 pitched heavy aero fan blades + 4 armored radial intake struts
            for k in range(8):
                ang = 2 * math.pi * k / 8
                c, s = math.cos(ang), math.sin(ang)
                b.box((1.02 * c, 1.02 * s, 0.45), (1.16, 0.34, 0.06), rot=(0.34, 0.0, ang), bevel=0.012, mat="BrushedAluminum")
            for k in range(4):
                ang = math.pi * 0.25 + math.pi * 0.5 * k
                c, s = math.cos(ang), math.sin(ang)
                b.box((1.12 * c, 1.12 * s, 0.82), (1.28, 0.14, 0.12), rot=(0.0, 0.0, ang), bevel=0.015, mat="NavalDeckSteel")
            uv_tile = 1.6

        elif name == "SM_W34_JetBlastDeflector":
            # Angled naval flight-deck jet blast deflector shield + hydraulic pistons + deck markings
            b.box((0, 0, 0.07), (3.4, 2.2, 0.14), bevel=0.02, mat="NavalDeckSteel")
            b.box((0, -0.96, 0.145), (3.3, 0.22, 0.03), bevel=0.005, mat="HazardYellow")
            # 3 hydraulic-raised angled heat-shield panels
            for px in (-1.02, 0.0, 1.02):
                b.box((px, -0.05, 0.82), (0.94, 0.14, 1.62), rot=(-0.62, 0.0, 0.0), bevel=0.02, mat="SteelGrating")
                b.box((px, -0.02, 0.82), (0.98, 0.08, 1.66), rot=(-0.62, 0.0, 0.0), bevel=0.015, mat="NavalDeckSteel")
                # Hydraulic strut actuator behind each panel
                b.cyl((px, 0.72, 0.14), (px, 0.26, 0.96), 0.075, 0.075, segs=10, mat="ForgedIron")
                b.cyl((px, 0.26, 0.96), (px, 0.06, 1.32), 0.048, 0.048, segs=10, mat="BrushedAluminum")
            uv_tile = 1.5

        elif name == "SM_W34_RadarConsole":
            # SHIELD flight-deck tactical radar console & rotating phased-array mast
            b.box((0, 0, 0.56), (1.85, 1.05, 1.12), bevel=0.03, mat="NavalDeckSteel")
            b.box((0, -0.45, 0.96), (1.68, 0.36, 0.14), rot=(0.24, 0.0, 0.0), bevel=0.015, mat="SteelGrating")
            # Angled tactical glass display monitors
            for mx in (-0.52, 0.0, 0.52):
                b.box((mx, -0.14, 1.38), (0.48, 0.08, 0.42), rot=(-0.22, 0.0, 0.0), bevel=0.012, mat="TintedGlass")
            # Armored mast + rotating slatted naval radar scanner array
            b.cyl((0, 0.24, 1.12), (0, 0.24, 2.38), 0.12, 0.09, segs=12, mat="GalvanizedSteel")
            b.box((0, 0.24, 2.48), (1.76, 0.24, 0.34), rot=(0.0, 0.0, 0.32), bevel=0.02, mat="GalvanizedSteel")
            b.box((0, 0.24, 2.48), (1.66, 0.28, 0.10), rot=(0.0, 0.0, 0.32), bevel=0.01, mat="HazardYellow")
            b.sphere((0, 0.24, 2.74), 0.12, segs=12, rings=8, mat="GlowingEmber")

        # ---------------- 7. NAVY PIER ----------------
        elif name == "SM_W34_FerrisWheelRim":
            # Steel lattice Ferris wheel lower arch section + 3 suspended passenger gondolas (4.6m W x 4.0m H)
            # Heavy A-frame pier support pylons
            for sx in (-1.45, 1.45):
                b.box((sx, 0, 0.18), (0.62, 1.35, 0.36), bevel=0.03, mat="ReinforcedConcrete")
                b.cyl((sx, -0.48, 0.34), (sx * 0.85, 0.0, 3.65), 0.11, 0.09, segs=10, mat="GalvanizedSteel")
                b.cyl((sx, +0.48, 0.34), (sx * 0.85, 0.0, 3.65), 0.11, 0.09, segs=10, mat="GalvanizedSteel")
            # Curved twin steel wheel rims + cross-lattice struts
            b.arch((0, -0.34, 0.95), 2.35, 0.14, 0.14, segs=18, mat="GalvanizedSteel", start_ang=0.08, end_ang=math.pi - 0.08)
            b.arch((0, +0.34, 0.95), 2.35, 0.14, 0.14, segs=18, mat="GalvanizedSteel", start_ang=0.08, end_ang=math.pi - 0.08)
            b.arch((0, -0.34, 0.95), 1.92, 0.10, 0.10, segs=18, mat="GalvanizedSteel", start_ang=0.08, end_ang=math.pi - 0.08)
            b.arch((0, +0.34, 0.95), 1.92, 0.10, 0.10, segs=18, mat="GalvanizedSteel", start_ang=0.08, end_ang=math.pi - 0.08)
            for k in range(9):
                ang = 0.22 + (math.pi - 0.44) * k / 8.0
                c, s = math.cos(ang), math.sin(ang)
                b.cyl((1.92 * c, -0.34, 0.95 + 1.92 * s), (2.35 * c, -0.34, 0.95 + 2.35 * s), 0.04, 0.04, segs=6, mat="ForgedIron")
                b.cyl((1.92 * c, +0.34, 0.95 + 1.92 * s), (2.35 * c, +0.34, 0.95 + 2.35 * s), 0.04, 0.04, segs=6, mat="ForgedIron")
                b.cyl((2.15 * c, -0.34, 0.95 + 2.15 * s), (2.15 * c, +0.34, 0.95 + 2.15 * s), 0.045, 0.045, segs=6, mat="GalvanizedSteel")
            # 3 suspended panoramic passenger gondolas hanging vertically under the rim
            for ang in (0.62, math.pi * 0.5, math.pi - 0.62):
                gx, gz = 2.14 * math.cos(ang), 0.95 + 2.14 * math.sin(ang)
                b.cyl((gx, 0, gz), (gx, 0, gz - 0.34), 0.035, 0.035, segs=6, mat="ForgedIron")
                b.box((gx, 0, gz - 0.62), (0.64, 0.54, 0.54), bevel=0.04, mat="CrimsonWood")
                b.box((gx, 0, gz - 0.54), (0.66, 0.56, 0.24), bevel=0.015, mat="TintedGlass")
            uv_tile = 1.8

        elif name == "SM_W34_CargoContainer":
            # 20ft Corrugated maritime steel shipping container (4.4m L x 1.8m W x 1.95m H)
            b.box((0, 0, 0.98), (4.35, 1.80, 1.92), bevel=0.03, mat="ContainerBlue")
            # Raised vertical corrugation ribs along both long sides & roof
            for rx in np.linspace(-1.95, 1.95, 15):
                b.box((float(rx), -0.91, 0.98), (0.11, 0.06, 1.72), bevel=0.01, mat="ContainerBlue")
                b.box((float(rx), +0.91, 0.98), (0.11, 0.06, 1.72), bevel=0.01, mat="ContainerBlue")
                b.box((float(rx), 0.0, 1.95), (0.11, 1.66, 0.05), bevel=0.01, mat="CorrugatedRust")
            # Heavy corner castings & double end-door locking bars
            for cx in (-2.16, 2.16):
                for cy in (-0.88, 0.88):
                    b.box((cx, cy, 0.98), (0.14, 0.14, 1.96), bevel=0.015, mat="ForgedIron")
            for ly in (-0.52, -0.22, 0.22, 0.52):
                b.cyl((2.20, ly, 0.14), (2.20, ly, 1.82), 0.025, 0.025, segs=6, mat="GalvanizedSteel")
            uv_tile = 1.8

        elif name == "SM_W34_PierBollardRail":
            # Lakefront cast-iron mooring bollards & draped heavy steel chain railing (low & crisp!)
            b.box((0, 0, 0.08), (2.85, 0.56, 0.16), bevel=0.02, mat="WeatheredTimber")
            for bx in (-1.15, 0.0, 1.15):
                b.lathe([
                    (0.18, 0.16), (0.16, 0.24), (0.12, 0.28), (0.11, 0.72),
                    (0.15, 0.78), (0.13, 0.88), (0.04, 0.94),
                ], segs=16, center=(bx, 0, 0), mat="ForgedIron")
            # Two sagging catenary steel chains between bollards
            for x0, x1 in ((-1.15, 0.0), (0.0, 1.15)):
                pts = []
                for k in range(11):
                    t = k / 10.0
                    sag = 0.22 * 4.0 * t * (1.0 - t)
                    pts.append((x0 + t * (x1 - x0), 0.0, 0.74 - sag))
                b.tube_path(pts, 0.028, segs=8, mat="GalvanizedSteel")

        # ---------------- 8. SANCTUM SANCTORUM ----------------
        elif name == "SM_W34_VishantiWindow":
            # Iconic circular dark-wood & leaded-glass Seal of the Vishanti rose window (2.6m D)
            # Outer carved mahogany masonry surround frame
            b.box((0, 0.10, 0.14), (2.40, 0.44, 0.28), bevel=0.025, mat="Mahogany")
            b.lathe([
                (1.12, -0.14), (1.32, -0.14), (1.36, 0.0), (1.32, 0.14),
                (1.12, 0.14), (1.10, 0.0), (1.12, -0.14),
            ], segs=32, center=(0, 0, 1.48), rot=(math.pi * 0.5, 0.0, 0.0), mat="Mahogany", close_bottom=False, close_top=False)
            # Tinted leaded glass disc backing
            b.lathe([(0.01, -0.025), (1.14, -0.025), (1.14, 0.025), (0.01, 0.025)], segs=32,
                    center=(0, 0, 1.48), rot=(math.pi * 0.5, 0.0, 0.0), mat="TintedGlass")
            # Signature Seal of the Vishanti brass tracery: open inner ring, central crossbars, 4 sweeping crescent arcs!
            b.lathe([(0.44, -0.048), (0.51, -0.048), (0.51, 0.048), (0.44, 0.048), (0.44, -0.048)], segs=24,
                    center=(0, 0, 1.48), rot=(math.pi * 0.5, 0.0, 0.0), mat="GildedBrass",
                    close_bottom=False, close_top=False)
            b.cyl((0, 0, 0.36), (0, 0, 2.60), 0.042, 0.042, segs=8, mat="GildedBrass")
            b.cyl((-1.12, 0, 1.48), (1.12, 0, 1.48), 0.042, 0.042, segs=8, mat="GildedBrass")
            # 4 iconic curved Vishanti quadrant arcs
            for sx in (-1, 1):
                for sz in (-1, 1):
                    pts = []
                    for k in range(11):
                        ang = math.pi * 0.5 * k / 10.0
                        px = sx * (1.06 - 0.64 * math.cos(ang))
                        pz = 1.48 + sz * (1.06 - 0.64 * math.sin(ang))
                        pts.append((px, 0.0, pz))
                    b.tube_path(pts, 0.036, segs=8, mat="GildedBrass")
            # Subtle glowing mystical emblem core
            b.sphere((0, 0, 1.48), (0.14, 0.06, 0.14), segs=12, rings=8, mat="GlowingEmber")

        elif name == "SM_W34_ArcaneBookcase":
            # Carved mahogany occult library bookcase packed with leather grimoires & brass astrolabe
            b.box((0, 0, 0.12), (2.15, 0.68, 0.24), bevel=0.02, mat="Mahogany")
            b.box((0, 0.24, 1.48), (2.05, 0.10, 2.68), bevel=0.015, mat="Mahogany")
            for sx in (-0.98, 0.0, 0.98):
                b.box((sx, 0.0, 1.48), (0.12, 0.58, 2.68), bevel=0.015, mat="Mahogany")
            b.box((0, -0.02, 2.86), (2.26, 0.76, 0.22), bevel=0.03, mat="Mahogany")
            b.arch((0, -0.26, 2.75), 0.56, 0.12, 0.16, segs=12, mat="GildedBrass")
            # 4 shelves populated with varied arcane leather tomes
            rng = np.random.default_rng(808)
            for sz in (0.68, 1.24, 1.80, 2.34):
                b.box((0, 0.0, sz), (1.96, 0.54, 0.07), bevel=0.01, mat="Mahogany")
                for bay_x in (-0.49, 0.49):
                    cx = bay_x - 0.38
                    while cx < bay_x + 0.34:
                        bw = float(rng.uniform(0.055, 0.095))
                        bh = float(rng.uniform(0.28, 0.42))
                        bmat = "CrimsonCloth" if rng.random() < 0.35 else ("LeatherBelt" if rng.random() < 0.7 else "BabylonLapis")
                        b.box((cx + bw * 0.5, -0.04, sz + 0.04 + bh * 0.5), (bw * 0.92, 0.32, bh), bevel=0.008, mat=bmat)
                        cx += bw

        elif name == "SM_W34_CloakReliquary":
            # Brass-and-glass museum display case with crimson draped Cloak of Levitation silhouette
            b.box((0, 0, 0.42), (1.28, 1.28, 0.84), bevel=0.03, mat="Mahogany")
            b.box((0, 0, 0.86), (1.36, 1.36, 0.08), bevel=0.015, mat="GildedBrass")
            b.box((0, 0, 2.48), (1.36, 1.36, 0.10), bevel=0.015, mat="GildedBrass")
            # 4 brass corner mullions + dark recessed rear glass backdrop (open front & sides so Cloak reads cleanly!)
            for cx in (-0.60, 0.60):
                for cy in (-0.60, 0.60):
                    b.cyl((cx, cy, 0.88), (cx, cy, 2.46), 0.036, 0.036, segs=8, mat="GildedBrass")
            for cz in (0.94, 2.42):
                b.cyl((-0.60, -0.60, cz), (0.60, -0.60, cz), 0.025, 0.025, segs=8, mat="GildedBrass")
                b.cyl((-0.60, 0.60, cz), (0.60, 0.60, cz), 0.025, 0.025, segs=8, mat="GildedBrass")
                b.cyl((-0.60, -0.60, cz), (-0.60, 0.60, cz), 0.025, 0.025, segs=8, mat="GildedBrass")
                b.cyl((0.60, -0.60, cz), (0.60, 0.60, cz), 0.025, 0.025, segs=8, mat="GildedBrass")
            b.box((0, 0.54, 1.67), (1.16, 0.05, 1.54), bevel=0.01, mat="TintedGlass")
            # Sculpted crimson Cloak of Levitation draped on brass mannequin stand inside!
            b.cyl((0, 0, 0.88), (0, 0, 2.12), 0.04, 0.028, segs=8, mat="GildedBrass")
            b.lathe([
                (0.50, 0.96), (0.44, 1.28), (0.36, 1.64), (0.42, 1.98), (0.26, 2.14),
                (0.35, 2.30), (0.28, 2.36), (0.18, 2.16),
            ], segs=18, center=(0, 0.04, 0), mat="CrimsonCloth")
            # High standing gold-trimmed collar + shoulder mantle
            b.arch((0, 0.08, 2.08), 0.28, 0.10, 0.26, segs=12, mat="GildedBrass")

        # ---------------- 9. THE RAFT ----------------
        elif name == "SM_W34_PrisonCellHex":
            # Reinforced futuristic steel-and-glass hexagonal supermax cell bay (2.8m W x 3.0m H)
            b.lathe([(0.01, 0.0), (1.42, 0.0), (1.36, 0.24), (0.01, 0.24)], segs=6, mat="NavalDeckSteel")
            b.lathe([(0.01, 2.68), (1.38, 2.68), (1.44, 2.98), (0.01, 2.98)], segs=6, mat="NavalDeckSteel")
            # 6 heavy vertical structural hex ribs + recessed rear armored panels + front vertical force-bars & hazard collar
            for k in range(6):
                ang = math.pi / 6.0 + k * math.pi / 3.0
                c, s = math.cos(ang), math.sin(ang)
                b.box((1.30 * c, 1.30 * s, 1.46), (0.18, 0.24, 2.48), rot=(0.0, 0.0, ang), bevel=0.02, mat="GalvanizedSteel")
            # Rear 3 hex facets enclosed in dark armored glass; front 3 facets open with horizontal/vertical containment bars
            for k in (0, 1, 2):
                ang = math.pi / 3.0 * k + math.pi / 3.0
                c, s = math.cos(ang), math.sin(ang)
                b.box((1.16 * c, 1.16 * s, 1.46), (1.28, 0.08, 2.38), rot=(0.0, 0.0, ang + math.pi * 0.5), bevel=0.01, mat="TintedGlass")
            for k in (3, 4, 5):
                ang = math.pi / 3.0 * k + math.pi / 3.0
                c, s = math.cos(ang), math.sin(ang)
                for bz in (0.72, 1.46, 2.20):
                    b.box((1.18 * c, 1.18 * s, bz), (1.24, 0.05, 0.06), rot=(0.0, 0.0, ang + math.pi * 0.5), bevel=0.008, mat="GalvanizedSteel")
            b.lathe([(1.30, 2.60), (1.44, 2.60), (1.44, 2.72), (1.30, 2.72), (1.30, 2.60)], segs=6,
                    mat="HazardYellow", close_bottom=False, close_top=False)
            # Interior containment floor grate + restraint bench + glowing status beacon
            b.lathe([(0.01, 0.25), (1.16, 0.25), (1.16, 0.30), (0.01, 0.30)], segs=6, mat="SteelGrating")
            b.box((0, 0.52, 0.62), (0.98, 0.44, 0.12), bevel=0.015, mat="GalvanizedSteel")
            b.sphere((0, -1.24, 2.66), 0.09, segs=10, rings=6, mat="GlowingEmber")

        elif name == "SM_W34_SteelCatwalk":
            # Industrial perforated steel grating walkway + safety railings & kickplates
            b.box((0, 0, 0.14), (3.60, 1.32, 0.14), bevel=0.015, mat="SteelGrating")
            for sy in (-0.64, 0.64):
                b.box((0, sy, 0.14), (3.64, 0.08, 0.22), bevel=0.01, mat="NavalDeckSteel")
                b.box((0, sy, 0.30), (3.60, 0.04, 0.12), bevel=0.008, mat="HazardYellow")
                for rz in (0.72, 1.16):
                    b.cyl((-1.78, sy, rz), (1.78, sy, rz), 0.025, 0.025, segs=8, mat="GalvanizedSteel")
                for sx in (-1.74, -0.87, 0.0, 0.87, 1.74):
                    b.cyl((sx, sy, 0.18), (sx, sy, 1.18), 0.028, 0.028, segs=8, mat="GalvanizedSteel")
            # Under-deck structural cross I-beams
            for sx in (-1.4, 0.0, 1.4):
                b.box((sx, 0, 0.04), (0.12, 1.24, 0.08), bevel=0.01, mat="ForgedIron")

        # ---------------- 10. SHARED MARVEL ----------------
        elif name == "SM_W34_MarvelItemToken":
            # High-detail metallic tactical supply crate / Battlefield Item token plinth (0.9m W x 0.65m H)
            b.lathe([(0.01, 0.0), (0.48, 0.0), (0.44, 0.12), (0.01, 0.12)], segs=8, mat="NavalDeckSteel")
            b.box((0, 0, 0.34), (0.72, 0.52, 0.42), bevel=0.03, mat="NavalDeckSteel")
            b.box((0, 0, 0.56), (0.76, 0.56, 0.08), bevel=0.02, mat="GalvanizedSteel")
            # Armored corner bumpers + hazard latches + glowing tactical core emblem on lid
            for cx in (-0.34, 0.34):
                for cy in (-0.24, 0.24):
                    b.box((cx, cy, 0.34), (0.12, 0.12, 0.46), bevel=0.015, mat="HazardYellow")
            for lx in (-0.20, 0.20):
                b.box((lx, -0.28, 0.42), (0.08, 0.05, 0.16), bevel=0.01, mat="GildedBrass")
            b.lathe([(0.01, 0.60), (0.18, 0.60), (0.16, 0.65), (0.01, 0.65)], segs=8, mat="GlowingEmber")

        # ---------------- 11. KAER MORHEN ----------------
        elif name == "SM_W34_WitcherKeepWall":
            # Crumbling dark-slate mountain fortress crenellation & broken Gothic arch (4.2m W x 3.8m H)
            b.box((-1.32, 0, 1.65), (1.42, 0.96, 3.30), bevel=0.04, mat="FortressSlate")
            b.box((+1.32, 0, 1.32), (1.38, 0.94, 2.64), bevel=0.04, mat="FortressSlate")
            # Pointed crumbling archway
            b.arch((0, 0, 1.75), 0.72, 0.36, 0.90, segs=12, mat="FortressSlate", pointed=True, start_ang=0.0, end_ang=math.pi * 0.82)
            # Crenellated merlons on intact left parapet + broken rubble stones at base
            for mx in (-1.75, -1.02):
                b.box((mx, 0, 3.56), (0.52, 0.98, 0.52), bevel=0.03, mat="FortressSlate")
            b.box((-1.32, 0, 3.24), (1.56, 1.12, 0.16), bevel=0.025, mat="FrostIce")  # snow cornice drift
            for k, (rx, ry, rz) in enumerate(((0.95, -0.52, 0.24), (1.48, -0.45, 0.28), (1.82, 0.38, 0.22), (-0.42, -0.56, 0.18))):
                b.rock((rx, ry, rz), (0.36, 0.32, 0.26), seed=1100 + k, mat="FortressSlate")
            uv_tile = 1.6

        elif name == "SM_W34_WitcherPendulum":
            # Kaer Morhen wooden-and-iron spinning witcher training pendulum obstacle
            b.box((0, 0, 0.14), (1.55, 1.55, 0.28), bevel=0.03, mat="FortressSlate")
            b.cyl((0, 0, 0.28), (0, 0, 2.65), 0.16, 0.13, segs=12, mat="DarkOak")
            # Heavy iron bearing collars & rotating cross-arms with counterweights & padded straw strike-bags
            for hz in (0.95, 1.75, 2.38):
                b.lathe([(0.14, hz - 0.08), (0.20, hz - 0.08), (0.20, hz + 0.08), (0.14, hz + 0.08)], segs=14, mat="ForgedIron")
            # Lower spinning arm + iron mace counterweight
            b.cyl((-1.25, 0, 1.15), (1.15, 0, 1.15), 0.06, 0.055, segs=8, mat="WeatheredTimber")
            b.cyl((1.05, 0, 1.15), (1.38, 0, 1.15), 0.16, 0.14, segs=12, mat="LeatherBelt")
            b.sphere((-1.26, 0, 1.15), 0.16, segs=10, rings=8, mat="ForgedIron")
            # Upper perpendicular spinning blade/pendulum arm
            b.cyl((0, -1.18, 1.92), (0, 1.18, 1.92), 0.06, 0.055, segs=8, mat="WeatheredTimber")
            b.cyl((0, -1.05, 1.92), (0, -1.05, 1.25), 0.035, 0.035, segs=8, mat="ForgedIron")
            b.box((0, -1.05, 1.12), (0.12, 0.42, 0.34), bevel=0.02, mat="GalvanizedSteel")
            b.sphere((0, 1.18, 1.92), 0.15, segs=10, rings=8, mat="ForgedIron")

        # ---------------- 12. FAYRLUND FOREST ----------------
        elif name == "SM_W34_LeshenTotem":
            # Weathered deer-skull & branching antler woodland totem bound in twine (1.8m W x 2.8m H)
            b.rock((0, 0, 0.22), (0.68, 0.62, 0.32), seed=1201, mat="MossyGranite")
            b.rock((-0.42, -0.25, 0.18), (0.34, 0.30, 0.24), seed=1202, mat="MossyGranite")
            # Gnarled central oak pole + cross-branch bound in hemp twine
            b.tube_path([(0, 0, 0.20), (0.04, 0.02, 1.10), (-0.03, -0.02, 1.95), (0.0, 0.0, 2.38)],
                        [0.11, 0.095, 0.085, 0.075], segs=10, mat="DarkOak")
            b.cyl((-0.78, 0.04, 1.56), (0.78, -0.04, 1.62), 0.062, 0.058, segs=8, mat="DarkOak")
            # Twine bindings at cross joint & hanging bone charms
            b.sphere((0, 0, 1.59), (0.16, 0.15, 0.18), segs=10, rings=8, mat="LeatherBelt")
            for cx in (-0.56, 0.56):
                b.cyl((cx, 0, 1.58), (cx, 0, 1.08), 0.015, 0.015, segs=6, mat="LeatherBelt")
                b.sphere((cx, 0, 1.04), (0.07, 0.07, 0.12), segs=8, rings=6, mat="AgedBone")
            # Sculpted bleached deer skull at top facing front (-Y)
            b.sphere((0, -0.04, 2.18), (0.18, 0.22, 0.20), segs=12, rings=8, mat="AgedBone")
            b.cyl((0, -0.14, 2.12), (0, -0.44, 1.88), 0.13, 0.065, segs=10, mat="AgedBone")  # snout
            # Sweeping branching stag antlers
            for sx in (-1, 1):
                b.tube_path([
                    (sx * 0.10, 0.0, 2.32), (sx * 0.34, 0.05, 2.55),
                    (sx * 0.64, -0.06, 2.74), (sx * 0.88, -0.18, 2.86),
                ], [0.048, 0.038, 0.028, 0.012], segs=8, mat="AgedBone")
                b.tube_path([(sx * 0.34, 0.05, 2.55), (sx * 0.42, -0.22, 2.84)], [0.030, 0.010], segs=6, mat="AgedBone")
                b.tube_path([(sx * 0.64, -0.06, 2.74), (sx * 0.62, -0.20, 3.04)], [0.025, 0.010], segs=6, mat="AgedBone")

        elif name == "SM_W34_StandingStone":
            # Mossy runic granite monolith with glowing carved rune band & base stones
            b.rock((0, 0, 1.42), (0.74, 0.48, 1.62), seed=1210, subdiv=2, mat="MossyGranite")
            b.rock((-0.62, -0.24, 0.24), (0.44, 0.38, 0.32), seed=1211, subdiv=2, mat="MossyGranite")
            b.rock((+0.58, 0.26, 0.22), (0.42, 0.36, 0.28), seed=1212, subdiv=2, mat="MossyGranite")
            b.rock((0, 0.08, 2.65), (0.48, 0.36, 0.22), seed=1213, subdiv=2, mat="FoliageMoss")
            # Carved glowing Futhark/Witcher runic glyph tablet proudly inset on front face
            b.box((0.0, -0.44, 1.48), (0.48, 0.12, 1.42), bevel=0.03, mat="FortressSlate")
            for rz in (0.98, 1.46, 1.94):
                b.box((0.0, -0.51, rz), (0.065, 0.05, 0.34), bevel=0.008, mat="CrystalQuartz")
                b.box((0.09, -0.51, rz + 0.07), (0.24, 0.045, 0.055), rot=(0.0, 0.48, 0.0), bevel=0.006, mat="CrystalQuartz")
                b.box((-0.09, -0.51, rz - 0.05), (0.20, 0.045, 0.055), rot=(0.0, -0.48, 0.0), bevel=0.006, mat="CrystalQuartz")

        # ---------------- 13. STREETS OF NOVIGRAD ----------------
        elif name == "SM_W34_NovigradHouse":
            # Steep medieval timber-framed brick townhouse bay with dormer & leaded windows (3.6m W x 5.4m H)
            b.box((0, 0, 1.25), (3.40, 2.20, 2.50), bevel=0.03, mat="RedBrick")
            # Jettying overhanging second storey in half-timbered plaster & dark oak beams
            b.box((0, -0.14, 3.10), (3.68, 2.48, 1.45), bevel=0.03, mat="StuccoCream")
            for tx in (-1.80, -0.90, 0.0, 0.90, 1.80):
                b.box((tx, -1.39, 3.10), (0.14, 0.08, 1.45), bevel=0.01, mat="DarkOak")
            for tz in (2.42, 3.10, 3.78):
                b.box((0, -1.39, tz), (3.72, 0.10, 0.14), bevel=0.01, mat="DarkOak")
            # Diagonal timber braces
            b.cyl((-1.75, -1.39, 2.45), (-0.92, -1.39, 3.75), 0.06, 0.06, segs=6, mat="DarkOak")
            b.cyl((+1.75, -1.39, 2.45), (+0.92, -1.39, 3.75), 0.06, 0.06, segs=6, mat="DarkOak")
            # Ground-floor arched oak door + upper leaded windows
            b.box((0, -1.12, 0.92), (0.96, 0.14, 1.76), bevel=0.02, mat="DarkOak")
            b.arch((0, -1.10, 1.72), 0.50, 0.16, 0.22, segs=12, mat="FortressSlate")
            for wx in (-0.45, 0.45):
                b.box((wx, -1.40, 3.20), (0.62, 0.10, 0.78), bevel=0.012, mat="TintedGlass")
            # Steep medieval pitched roof + centered gabled dormer + brick chimney
            b.gable_roof((0, -0.10, 3.80), 3.92, 2.75, 1.72, thick=0.18, mat="SlateRoof")
            b.box((0, -0.95, 4.45), (1.05, 0.92, 0.82), bevel=0.02, mat="StuccoCream")
            b.gable_roof((0, -0.98, 4.86), 1.24, 1.05, 0.56, thick=0.12, mat="SlateRoof")
            b.box((1.22, 0.45, 5.15), (0.54, 0.54, 1.25), bevel=0.02, mat="RedBrick")
            uv_tile = 1.8

        elif name == "SM_W34_EternalFireBrazier":
            # Tall wrought-iron Gothic fire brazier pedestal with glowing Eternal Fire core
            b.lathe([(0.01, 0.0), (0.64, 0.0), (0.58, 0.20), (0.48, 0.34), (0.01, 0.34)], segs=8, mat="FortressSlate")
            b.lathe([(0.01, 0.34), (0.34, 0.34), (0.20, 0.65), (0.16, 1.55), (0.28, 1.72), (0.18, 1.76)], segs=8, mat="ForgedIron")
            # Flared wrought-iron fire basket bowl + 8 Gothic pointed crown spikes
            b.lathe([(0.16, 1.72), (0.54, 1.98), (0.62, 2.26), (0.56, 2.28), (0.46, 2.02), (0.16, 1.82)],
                    segs=12, mat="ForgedIron", close_bottom=False, close_top=False)
            for k in range(8):
                ang = 2 * math.pi * k / 8
                c, s = math.cos(ang), math.sin(ang)
                b.cyl((0.56 * c, 0.56 * s, 2.24), (0.66 * c, 0.66 * s, 2.66), 0.04, 0.008, segs=6, mat="ForgedIron")
                b.cyl((0.46 * c, 0.46 * s, 0.24), (0.20 * c, 0.20 * s, 1.18), 0.032, 0.025, segs=6, mat="ForgedIron")
            # Glowing coals & flame silhouette inside bowl
            b.rock((0, 0, 2.14), (0.44, 0.44, 0.24), seed=1305, mat="GlowingEmber")
            b.cyl((0, 0, 2.22), (0, 0, 2.64), 0.24, 0.02, segs=8, mat="GlowingEmber")

        # ---------------- 14. NAGLFAR ----------------
        elif name == "SM_W34_NaglfarProw":
            # Frost-rimmed carved skeletal dragon-ship prow (1.8m W x 3.6m H)
            # Dark clinker-planked keel & hull stem rising steeply
            b.tube_path([
                (0, 1.45, 0.42), (0, 0.72, 0.58), (0, 0.05, 1.08),
                (0, -0.45, 1.88), (0, -0.68, 2.72), (0, -0.48, 3.35),
            ], [0.58, 0.50, 0.38, 0.28, 0.22, 0.16], segs=12, mat="DarkOak")
            # Sculpted skeletal dragon skull & jaws curving forward at prow peak
            b.box((0, -0.76, 3.32), (0.44, 0.72, 0.36), rot=(0.20, 0.0, 0.0), bevel=0.05, mat="AgedBone")
            b.box((0, -0.82, 3.04), (0.36, 0.58, 0.14), rot=(-0.22, 0.0, 0.0), bevel=0.03, mat="AgedBone")
            for sx in (-1, 1):
                b.tube_path([(sx * 0.16, -0.52, 3.44), (sx * 0.36, -0.18, 3.74), (sx * 0.46, 0.14, 3.92)],
                            [0.055, 0.04, 0.015], segs=8, mat="AgedBone")
                # Skeletal hull ribs flanking the timber stem
                for k, (ry, rz) in enumerate(((1.10, 0.55), (0.62, 0.72), (0.18, 1.15), (-0.18, 1.72))):
                    b.tube_path([
                        (sx * 0.20, ry, rz - 0.15),
                        (sx * (0.72 - k * 0.08), ry - 0.05, rz + 0.28),
                        (sx * (0.58 - k * 0.06), ry - 0.08, rz + 0.72),
                    ], [0.065, 0.055, 0.035], segs=8, mat="AgedBone")
            # Glacial ice crystals crusted along base & waterline
            for ix, iy, iz, d in (
                (-0.52, 0.50, 0.18, (-0.3, -0.2, 0.9)), (0.54, 0.35, 0.18, (0.35, -0.15, 0.9)),
                (0.0, -0.55, 1.45, (0.0, -0.45, 0.85)), (-0.35, -0.25, 0.22, (-0.25, -0.35, 0.9)),
            ):
                b.crystal((ix, iy, iz), d, 0.72, 0.13, mat="FrostIce")

        elif name == "SM_W34_BoneGunwale":
            # Ribbed dark-timber & bone ship rail + frozen deck hatch
            b.box((0, 0, 0.12), (3.20, 1.55, 0.24), bevel=0.02, mat="DarkOak")
            # Heavy dark-timber gunwale wall + carved bone rib stanchions
            b.box((0, -0.62, 0.68), (3.20, 0.24, 0.92), bevel=0.025, mat="DarkOak")
            b.box((0, -0.62, 1.18), (3.32, 0.34, 0.12), bevel=0.02, mat="FrostIce")
            for rx in (-1.35, -0.68, 0.0, 0.68, 1.35):
                b.tube_path([(rx, -0.48, 0.22), (rx, -0.78, 0.76), (rx, -0.66, 1.42)],
                            [0.075, 0.068, 0.032], segs=8, mat="AgedBone")
            # Frozen iron-banded deck cargo hatch
            b.box((0, 0.20, 0.32), (1.42, 0.92, 0.22), bevel=0.02, mat="WeatheredTimber")
            for hx in (-0.45, 0.45):
                b.box((hx, 0.20, 0.44), (0.10, 0.90, 0.05), bevel=0.01, mat="ForgedIron")
            b.rock((0.48, 0.35, 0.46), (0.48, 0.36, 0.18), seed=1410, mat="FrostIce")

        # ---------------- 15. SUNNYDALE HIGH ----------------
        elif name == "SM_W34_SpanishArch":
            # California terracotta-roofed Mission stucco school arcade arch (3.6m W x 3.8m H)
            for sx in (-1.42, 1.42):
                b.box((sx, 0, 1.35), (0.76, 0.82, 2.70), bevel=0.03, mat="StuccoCream")
                b.box((sx, 0, 0.16), (0.90, 0.94, 0.32), bevel=0.025, mat="Sandstone")
            b.arch((0, 0, 1.98), 1.08, 0.32, 0.78, segs=16, mat="StuccoCream")
            b.box((0, 0, 3.04), (3.60, 0.82, 0.56), bevel=0.025, mat="StuccoCream")
            # Sloped Spanish red terracotta clay barrel-tile eave roof + exposed timber vigas
            b.gable_roof((0, 0, 3.30), 3.88, 1.35, 0.62, thick=0.18, mat="TerracottaTile")
            for vx in (-1.45, -0.72, 0.0, 0.72, 1.45):
                b.cyl((vx, -0.62, 3.18), (vx, 0.62, 3.18), 0.055, 0.055, segs=8, mat="DarkOak")
            uv_tile = 1.6

        elif name == "SM_W34_HellmouthFountain":
            # Octagonal stone courtyard fountain with tiered water basins
            b.lathe([(0.01, 0.0), (1.42, 0.0), (1.38, 0.16), (0.01, 0.16)], segs=8, mat="Sandstone")
            b.lathe([
                (1.12, 0.16), (1.32, 0.16), (1.32, 0.72), (1.38, 0.76), (1.38, 0.84),
                (1.10, 0.84), (1.10, 0.24), (0.01, 0.24),
            ], segs=8, mat="StuccoCream")
            # Water surface disc
            b.lathe([(0.01, 0.66), (1.12, 0.66), (1.12, 0.70), (0.01, 0.70)], segs=8, mat="TintedGlass")
            # Sculpted central pedestal + upper tiered bowl + bronze finial
            b.lathe([
                (0.01, 0.24), (0.36, 0.24), (0.24, 0.58), (0.20, 1.15),
                (0.68, 1.32), (0.72, 1.44), (0.56, 1.44), (0.22, 1.28),
                (0.16, 1.68), (0.36, 1.82), (0.38, 1.90), (0.14, 1.92), (0.03, 2.22),
            ], segs=12, mat="Sandstone")

        elif name == "SM_W34_SchoolLockers":
            # 1990s painted steel hallway locker bank (5 vertical lockers with louver vents & handles)
            b.box((0, 0, 0.06), (2.28, 0.56, 0.12), bevel=0.01, mat="ForgedIron")
            b.box((0, 0.02, 1.04), (2.24, 0.50, 1.86), bevel=0.02, mat="LockerTeal")
            for k in range(5):
                lx = -0.88 + k * 0.44
                b.box((lx, -0.24, 1.04), (0.40, 0.04, 1.78), bevel=0.008, mat="LockerTeal")
                # Louver ventilation slats top & bottom
                for vz in (1.70, 1.63, 1.56, 0.36, 0.29):
                    b.box((lx, -0.265, vz), (0.26, 0.02, 0.025), bevel=0.003, mat="ForgedIron")
                # Recessed chrome padlock handle & number plate
                b.box((lx + 0.12, -0.265, 1.12), (0.05, 0.03, 0.14), bevel=0.005, mat="BrushedAluminum")
                b.box((lx, -0.265, 1.82), (0.09, 0.015, 0.05), bevel=0.003, mat="BrushedAluminum")

        # ---------------- 16. THE BRONZE ----------------
        elif name == "SM_W34_BronzeStageTruss":
            # Industrial black steel lighting truss arch + spotlights + dual club speaker stacks
            for sx in (-1.65, 1.65):
                # Sub-bass & main club speaker stack at base
                b.box((sx, 0, 0.52), (0.82, 0.68, 1.04), bevel=0.025, mat="ForgedIron")
                b.box((sx, 0, 1.38), (0.74, 0.60, 0.64), bevel=0.02, mat="ForgedIron")
                for wz in (0.34, 0.72, 1.38):
                    b.lathe([(0.01, -0.02), (0.22, -0.02), (0.18, 0.03), (0.01, 0.03)], segs=16,
                            center=(sx, -0.34, wz), rot=(math.pi * 0.5, 0.0, 0.0), mat="LeatherBelt")
                # Twin vertical steel truss uprights
                for dy in (-0.16, 0.16):
                    b.cyl((sx, dy, 1.70), (sx, dy, 3.65), 0.035, 0.035, segs=8, mat="GalvanizedSteel")
                for tz in np.linspace(1.85, 3.50, 6):
                    b.cyl((sx, -0.16, float(tz)), (sx, 0.16, float(tz) + 0.18), 0.02, 0.02, segs=6, mat="GalvanizedSteel")
            # Overhead horizontal box lighting truss
            for dy in (-0.16, 0.16):
                for dz in (3.42, 3.74):
                    b.cyl((-1.72, dy, dz), (1.72, dy, dz), 0.032, 0.032, segs=8, mat="GalvanizedSteel")
            for tx in np.linspace(-1.55, 1.55, 9):
                b.cyl((float(tx), -0.16, 3.42), (float(tx) + 0.25, -0.16, 3.74), 0.018, 0.018, segs=6, mat="GalvanizedSteel")
                b.cyl((float(tx), +0.16, 3.42), (float(tx) + 0.25, +0.16, 3.74), 0.018, 0.018, segs=6, mat="GalvanizedSteel")
            # 5 Par-can stage spotlights hanging under truss
            for lx in (-1.10, -0.55, 0.0, 0.55, 1.10):
                b.cyl((lx, -0.08, 3.40), (lx, -0.26, 3.12), 0.09, 0.11, segs=12, mat="ForgedIron")
                b.sphere((lx, -0.26, 3.12), 0.085, segs=10, rings=6, mat="GlowingEmber")

        elif name == "SM_W34_ClubBarCounter":
            # Dark wood & brass 1990s nightclub bar bay with brass footrail, back bar & 3 barstools
            b.box((0, 0, 0.54), (3.10, 0.74, 1.08), bevel=0.025, mat="Mahogany")
            b.box((0, -0.04, 1.10), (3.24, 0.92, 0.10), bevel=0.02, mat="Mahogany")
            # Front recessed walnut wainscot panels + brass footrail
            for px in (-1.0, 0.0, 1.0):
                b.box((px, -0.38, 0.56), (0.78, 0.05, 0.72), bevel=0.015, mat="DarkOak")
            b.cyl((-1.48, -0.52, 0.22), (1.48, -0.52, 0.22), 0.028, 0.028, segs=10, mat="GildedBrass")
            for fx in (-1.30, 0.0, 1.30):
                b.cyl((fx, -0.36, 0.22), (fx, -0.52, 0.22), 0.024, 0.024, segs=8, mat="GildedBrass")
            # Brass draft-beer tap tower + glassware on counter
            b.cyl((0.0, 0.02, 1.14), (0.0, 0.02, 1.56), 0.075, 0.065, segs=12, mat="GildedBrass")
            b.box((0.0, -0.04, 1.54), (0.34, 0.12, 0.10), bevel=0.015, mat="GildedBrass")
            # 3 Classic chrome-and-crimson barstools in front
            for sx in (-0.98, 0.0, 0.98):
                b.cyl((sx, -0.82, 0.0), (sx, -0.82, 0.76), 0.032, 0.032, segs=10, mat="BrushedAluminum")
                b.lathe([(0.01, 0.0), (0.22, 0.0), (0.20, 0.05), (0.01, 0.05)], segs=14, center=(sx, -0.82, 0), mat="BrushedAluminum")
                b.lathe([(0.01, 0.74), (0.20, 0.74), (0.20, 0.86), (0.01, 0.86)], segs=16, center=(sx, -0.82, 0), mat="CrimsonCloth")

        # ---------------- 17. SANTA'S WORKSHOP ----------------
        elif name == "SM_W34_ToyConveyor":
            # Red-and-brass wooden workshop conveyor belt bay with brass rollers, gears & wrapped gifts
            for sx in (-1.35, 0.0, 1.35):
                for sy in (-0.44, 0.44):
                    b.box((sx, sy, 0.44), (0.12, 0.12, 0.88), bevel=0.015, mat="CrimsonWood")
            # Side wooden frame rails + belt bed
            for sy in (-0.48, 0.48):
                b.box((0, sy, 0.88), (3.15, 0.10, 0.24), bevel=0.015, mat="CrimsonWood")
            b.box((0, 0, 0.88), (3.08, 0.86, 0.14), bevel=0.015, mat="LeatherBelt")
            # Brass rollers along belt + side brass drive gears
            for rx in np.linspace(-1.42, 1.42, 11):
                b.cyl((float(rx), -0.45, 0.94), (float(rx), 0.45, 0.94), 0.042, 0.042, segs=10, mat="GildedBrass")
            for gx in (-1.10, 1.10):
                b.lathe([(0.01, -0.03), (0.22, -0.03), (0.22, 0.03), (0.01, 0.03)], segs=12,
                        center=(gx, -0.56, 0.86), rot=(math.pi * 0.5, 0.0, 0.0), mat="GildedBrass")
            # 3 Wrapped festive gift boxes riding the belt!
            for px, sc, mat_box in ((-0.88, 0.36, "CrimsonCloth"), (0.05, 0.44, "ContainerBlue"), (0.92, 0.34, "FoliageMoss")):
                b.box((px, 0, 0.96 + sc * 0.5), (sc, sc, sc), rot=(0, 0, 0.18), bevel=0.015, mat=mat_box)
                b.box((px, 0, 0.96 + sc * 0.5), (sc + 0.02, 0.07, sc + 0.02), rot=(0, 0, 0.18), bevel=0.005, mat="GildedBrass")
                b.box((px, 0, 0.96 + sc * 0.5), (0.07, sc + 0.02, sc + 0.02), rot=(0, 0, 0.18), bevel=0.005, mat="GildedBrass")

        elif name == "SM_W34_WorkshopPillar":
            # Carved timber & candy-striped North Pole beam with brass brackets & snow base
            b.box((0, 0, 0.24), (0.76, 0.76, 0.48), bevel=0.03, mat="CrimsonWood")
            b.box((0, 0, 0.52), (0.82, 0.82, 0.09), bevel=0.015, mat="GildedBrass")
            b.cyl((0, 0, 0.56), (0, 0, 3.15), 0.24, 0.22, segs=18, mat="CandyWood")
            b.box((0, 0, 3.22), (0.86, 0.86, 0.16), bevel=0.02, mat="GildedBrass")
            # Carved timber ceiling cross-brackets
            for sx in (-1, 1):
                b.cyl((sx * 0.22, 0, 2.55), (sx * 0.82, 0, 3.20), 0.075, 0.070, segs=8, mat="DarkOak")
            b.box((0, 0, 3.42), (2.10, 0.44, 0.28), bevel=0.025, mat="DarkOak")
            b.rock((0.35, -0.32, 0.14), (0.34, 0.28, 0.16), seed=1710, mat="FrostIce")

        elif name == "SM_W34_GiftSleigh":
            # Ornate crimson-and-gilded wooden sleigh with curved brass runners & toy sack
            # Two sweeping curved gold runners
            for sy in (-0.64, 0.64):
                b.tube_path([
                    (-1.42, sy, 0.06), (-0.50, sy, 0.06), (0.65, sy, 0.06),
                    (1.22, sy, 0.24), (1.48, sy, 0.64), (1.30, sy, 0.88),
                ], [0.042, 0.042, 0.042, 0.040, 0.036, 0.028], segs=10, mat="GildedBrass")
                for sx in (-0.92, 0.0, 0.78):
                    b.cyl((sx, sy, 0.08), (sx, sy, 0.46), 0.032, 0.032, segs=8, mat="GildedBrass")
            # Sculpted crimson sleigh body with high curved seat back & flared dashboard
            b.box((0.0, 0, 0.58), (2.15, 1.24, 0.24), bevel=0.03, mat="CrimsonWood")
            for sy in (-0.60, 0.60):
                b.box((-0.10, sy, 0.92), (1.98, 0.10, 0.56), bevel=0.025, mat="CrimsonWood")
                b.box((-0.10, sy, 1.22), (2.06, 0.14, 0.08), bevel=0.015, mat="GildedBrass")
            b.box((-1.02, 0, 1.18), (0.16, 1.26, 0.96), rot=(0.0, -0.22, 0.0), bevel=0.03, mat="CrimsonWood")
            b.box((+0.96, 0, 1.02), (0.14, 1.24, 0.72), rot=(0.0, 0.28, 0.0), bevel=0.03, mat="CrimsonWood")
            # Upholstered seat + overflowing gift sack & packages in rear
            b.box((0.18, 0, 0.80), (0.76, 1.08, 0.22), bevel=0.03, mat="CrimsonCloth")
            b.rock((-0.54, 0.0, 1.05), (0.48, 0.50, 0.42), seed=1725, mat="LeatherBelt")
            b.box((-0.36, 0.28, 1.32), (0.36, 0.36, 0.34), rot=(0.1, 0.2, 0.3), bevel=0.015, mat="ContainerBlue")
            b.box((-0.62, -0.24, 1.28), (0.32, 0.34, 0.32), rot=(-0.1, -0.15, 0.5), bevel=0.015, mat="FoliageMoss")

        # ---------------- 18. MCMINNVILLE OR ----------------
        elif name == "SM_W34_FlyingSaucer":
            # Iconic 1950s Trent McMinnville brushed-aluminum retro UFO saucer with dome, rim ports & landing struts!
            # Sculpted spun-metal saucer profile (3.8m diameter)
            b.lathe([
                (0.01, 0.42), (0.92, 0.48), (1.58, 0.72), (1.94, 0.92), (1.98, 1.00),
                (1.88, 1.12), (1.32, 1.36), (0.94, 1.46), (0.88, 1.66), (0.64, 1.88), (0.28, 2.00), (0.01, 2.04),
            ], segs=32, mat="BrushedAluminum")
            # Upper transparent viewport dome band + equatorial riveted rim seam
            b.lathe([(0.82, 1.50), (0.93, 1.50), (0.86, 1.72), (0.76, 1.72)], segs=24, mat="TintedGlass")
            b.lathe([(1.92, 0.94), (2.02, 0.96), (2.02, 1.02), (1.92, 1.04)], segs=32, mat="GalvanizedSteel")
            # Iconic Trent top antenna mast & lower glowing propulsion vents
            b.cyl((0, 0, 2.02), (0, 0, 2.52), 0.04, 0.015, segs=10, mat="BrushedAluminum")
            b.sphere((0, 0, 2.54), 0.055, segs=10, rings=6, mat="GalvanizedSteel")
            for k in range(8):
                ang = 2 * math.pi * k / 8
                c, s = math.cos(ang), math.sin(ang)
                b.sphere((1.42 * c, 1.42 * s, 0.78), 0.11, segs=10, rings=6, mat="CrystalQuartz")
            # 3 tripod landing gear struts touching minZ=0 cleanly
            for k in range(3):
                ang = math.pi / 6.0 + 2 * math.pi * k / 3
                c, s = math.cos(ang), math.sin(ang)
                b.cyl((1.12 * c, 1.12 * s, 0.62), (1.42 * c, 1.42 * s, 0.06), 0.065, 0.055, segs=8, mat="GalvanizedSteel")
                b.lathe([(0.01, 0.0), (0.22, 0.0), (0.18, 0.08), (0.01, 0.08)], segs=12, center=(1.42 * c, 1.42 * s, 0), mat="ForgedIron")
            uv_tile = 1.6

        elif name == "SM_W34_OregonBarn":
            # Weathered red-painted Oregon cedar barn gable + attached galvanized corrugated grain silo!
            # Main gambrel-roof barn bay (left/center)
            b.box((-0.65, 0, 1.35), (3.10, 2.40, 2.70), bevel=0.03, mat="RedBarnWood")
            # White-trimmed X-braced double barn doors + hayloft window
            b.box((-0.65, -1.22, 0.96), (1.38, 0.08, 1.84), bevel=0.015, mat="RedBarnWood")
            for bx in (-1.34, -0.65, 0.04):
                b.box((bx, -1.25, 0.96), (0.10, 0.08, 1.88), bevel=0.01, mat="StuccoCream")
            b.box((-0.65, -1.25, 1.88), (1.48, 0.08, 0.10), bevel=0.01, mat="StuccoCream")
            b.cyl((-1.30, -1.25, 0.08), (0.00, -1.25, 1.84), 0.045, 0.045, segs=6, mat="StuccoCream")
            b.cyl((0.00, -1.25, 0.08), (-1.30, -1.25, 1.84), 0.045, 0.045, segs=6, mat="StuccoCream")
            b.box((-0.65, -1.22, 2.68), (0.78, 0.10, 0.72), bevel=0.015, mat="DarkOak")
            # Steep pitched barn roof
            b.gable_roof((-0.65, 0, 2.68), 3.45, 2.68, 1.48, thick=0.16, mat="CorrugatedRust")
            # Attached galvanized corrugated grain silo on right with conical metal cap
            b.lathe([(0.01, 0.0), (0.92, 0.0), (0.92, 3.45), (0.01, 3.45)], segs=22, center=(1.75, 0.18, 0), mat="CorrugatedRust")
            b.lathe([(1.00, 3.44), (1.00, 3.50), (0.04, 4.38)], segs=22, center=(1.75, 0.18, 0), mat="GalvanizedSteel")
            for hz in (0.65, 1.35, 2.05, 2.75, 3.35):
                b.lathe([(0.91, hz - 0.025), (0.96, hz - 0.025), (0.96, hz + 0.025), (0.91, hz + 0.025)],
                        segs=22, center=(1.75, 0.18, 0), mat="GalvanizedSteel")
            uv_tile = 1.8

        elif name == "SM_W34_FarmFencePost":
            # Split-cedar Oregon fence section + weathered numbered crop field marker sign
            for px in (-1.35, 0.0, 1.35):
                b.box((px, 0, 0.62), (0.14, 0.14, 1.24), rot=(0.02, 0.03 * px, 0.0), bevel=0.02, mat="WeatheredTimber")
            for rz in (0.34, 0.68, 1.02):
                b.box((0, -0.08, rz), (2.92, 0.06, 0.11), bevel=0.012, mat="CedarWood")
            # Weathered wooden field-marker stake & numbered signboard
            b.box((0.52, -0.32, 0.56), (0.09, 0.09, 1.12), bevel=0.012, mat="DarkOak")
            b.box((0.52, -0.38, 0.94), (0.58, 0.06, 0.36), rot=(0.0, 0.0, -0.06), bevel=0.012, mat="StuccoCream")
            b.box((0.52, -0.41, 0.94), (0.44, 0.02, 0.24), rot=(0.0, 0.0, -0.06), bevel=0.005, mat="RedBarnWood")

        # ---------------- 19. POINT PLEASANT ----------------
        elif name == "SM_W34_TrussBridge":
            # 1966 riveted steel-truss Silver Bridge span section (4.6m L x 2.0m W x 2.4m H)
            b.box((0, 0, 0.14), (4.60, 2.05, 0.28), bevel=0.025, mat="ReinforcedConcrete")
            for sy in (-0.98, 0.98):
                # Lower & upper heavy steel chords
                b.box((0, sy, 0.30), (4.62, 0.16, 0.18), bevel=0.015, mat="GalvanizedSteel")
                b.box((0, sy, 2.28), (4.10, 0.16, 0.18), bevel=0.015, mat="GalvanizedSteel")
                # Vertical posts & Warren truss diagonal steel girders
                posts_x = [-2.20, -1.10, 0.0, 1.10, 2.20]
                for px in posts_x[1:-1]:
                    b.box((px, sy, 1.29), (0.14, 0.14, 1.96), bevel=0.012, mat="GalvanizedSteel")
                b.cyl((-2.20, sy, 0.34), (-1.95, sy, 2.26), 0.085, 0.085, segs=8, mat="CorrugatedRust")
                b.cyl((+2.20, sy, 0.34), (+1.95, sy, 2.26), 0.085, 0.085, segs=8, mat="CorrugatedRust")
                for i in range(4):
                    x0, x1 = posts_x[i], posts_x[i + 1]
                    b.cyl((x0, sy, 0.36), (x1, sy, 2.24), 0.065, 0.065, segs=8, mat="GalvanizedSteel")
                    b.cyl((x1, sy, 0.36), (x0, sy, 2.24), 0.065, 0.065, segs=8, mat="CorrugatedRust")
            # Overhead portal cross-bracing struts
            for px in (-1.92, -1.10, 0.0, 1.10, 1.92):
                b.box((px, 0, 2.28), (0.14, 2.08, 0.16), bevel=0.012, mat="GalvanizedSteel")
            b.cyl((-1.10, -0.94, 2.28), (1.10, 0.94, 2.28), 0.045, 0.045, segs=6, mat="ForgedIron")
            b.cyl((1.10, -0.94, 2.28), (-1.10, 0.94, 2.28), 0.045, 0.045, segs=6, mat="ForgedIron")
            uv_tile = 1.6

        elif name == "SM_W34_MothmanStatue":
            # Iconic Point Pleasant brushed-steel/bronze winged Mothman statue on concrete pedestal (2.6m W x 3.4m H)
            b.box((0, 0, 0.14), (1.42, 1.24, 0.28), bevel=0.03, mat="ReinforcedConcrete")
            b.box((0, 0, 0.62), (1.12, 0.98, 0.72), bevel=0.03, mat="ReinforcedConcrete")
            b.box((0, -0.50, 0.62), (0.64, 0.06, 0.34), bevel=0.01, mat="WeatheredBronze")  # commemorative plaque
            # Sculpted metallic humanoid Mothman body (legs, muscular torso, clawed arms, horned head, glowing red eyes!)
            for sx in (-0.18, 0.18):
                b.cyl((sx, 0.02, 0.98), (sx * 0.85, 0.0, 1.82), 0.12, 0.14, segs=12, mat="WeatheredBronze")
            b.sphere((0, 0, 2.16), (0.34, 0.24, 0.44), segs=14, rings=10, mat="WeatheredBronze")
            for sx in (-1, 1):
                b.tube_path([(sx * 0.34, 0.0, 2.38), (sx * 0.48, -0.08, 1.98), (sx * 0.38, -0.22, 1.62)],
                            [0.10, 0.085, 0.065], segs=10, mat="WeatheredBronze")
            # Sculpted Mothman head + twin glowing crimson eyes
            b.sphere((0, -0.02, 2.74), (0.19, 0.20, 0.22), segs=14, rings=10, mat="WeatheredBronze")
            for ex in (-0.075, 0.075):
                b.sphere((ex, -0.20, 2.76), 0.048, segs=10, rings=8, mat="GlowingEmber")
            # Sweeping dramatic ribbed steel/bronze moth wings (3.2m span!)
            for sx in (-1, 1):
                # Leading wing spars
                b.tube_path([
                    (sx * 0.18, 0.16, 2.36), (sx * 0.76, 0.30, 2.95),
                    (sx * 1.38, 0.22, 3.24), (sx * 1.54, 0.12, 2.48),
                ], [0.075, 0.062, 0.048, 0.032], segs=8, mat="BrushedAluminum")
                # Layered sculpted wing feather blades
                for k in range(5):
                    t = k / 4.0
                    wx = sx * (0.45 + 0.88 * t)
                    wz = 2.02 + 0.78 * t - 0.16 * t * t
                    w_len = 0.92 + 0.38 * math.sin(t * math.pi)
                    b.box((wx, 0.24, wz), (0.36, 0.06, w_len), rot=(0.08, sx * (0.42 - 0.32 * t), -sx * 0.18), bevel=0.015, mat="WeatheredBronze")

        elif name == "SM_W34_TNTBunker":
            # Grass-mounded concrete WWII TNT igloo bunker portal (4.2m W x 2.6m H)
            # Earth & grass mound dome covering arched concrete igloo
            b.rock((0, 0.85, 1.05), (2.25, 1.95, 1.48), seed=1920, subdiv=3, mat="FoliageMoss")
            # Flared reinforced concrete wing-walls & arched portal headwall
            b.box((0, -0.68, 1.15), (3.10, 0.44, 2.30), bevel=0.04, mat="ReinforcedConcrete")
            b.box((-1.82, -0.98, 0.72), (0.36, 1.05, 1.44), rot=(0.0, 0.0, 0.38), bevel=0.03, mat="ReinforcedConcrete")
            b.box((+1.82, -0.98, 0.72), (0.36, 1.05, 1.44), rot=(0.0, 0.0, -0.38), bevel=0.03, mat="ReinforcedConcrete")
            b.arch((0, -0.68, 1.75), 1.45, 0.34, 0.50, segs=16, mat="ReinforcedConcrete")
            # Recessed rusted WWII steel blast doors + vent pipe on mound top
            b.box((0, -0.88, 0.92), (1.42, 0.14, 1.78), bevel=0.02, mat="CorrugatedRust")
            b.box((0, -0.96, 0.92), (0.08, 0.06, 1.74), bevel=0.01, mat="ForgedIron")
            for hx in (-0.36, 0.36):
                b.box((hx, -0.96, 1.38), (0.56, 0.05, 0.08), bevel=0.008, mat="ForgedIron")
                b.box((hx, -0.96, 0.46), (0.56, 0.05, 0.08), bevel=0.008, mat="ForgedIron")
            b.box((0, -0.92, 1.98), (0.76, 0.06, 0.28), bevel=0.01, mat="HazardYellow")
            b.cyl((0, 0.95, 1.95), (0, 0.95, 2.75), 0.14, 0.14, segs=12, mat="CorrugatedRust")
            b.lathe([(0.24, 2.72), (0.24, 2.76), (0.02, 2.94)], segs=12, center=(0, 0.95, 0), mat="ForgedIron")
            uv_tile = 1.6

        else:
            raise ValueError(f"Unknown hero prop: {name}")

        return b, uv_tile

    # --- Execute batch assigned to this Blender worker
    HERO_DIR.mkdir(parents=True, exist_ok=True)
    THUMBS_DIR.mkdir(parents=True, exist_ok=True)
    results: list[dict[str, Any]] = []

    for name in names:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        pb, uv_tile = build_prop(name)
        obj, mat_keys = pb.finish_to_object(name, uv_tile_m=uv_tile)
        tris = S.triangles(obj)

        # Measure Blender bounds (in meters; front=-Y -> UE +X, width=X -> UE +Y, up=Z -> UE +Z)
        lo_m, hi_m = S.world_bounds([obj])
        dims_m = hi_m - lo_m
        dims_ue_uu = [round(dims_m.y * 100.0, 2), round(dims_m.x * 100.0, 2), round(dims_m.z * 100.0, 2)]

        fbx_path = HERO_DIR / f"{name}.fbx"
        S.export_fbx(obj, fbx_path, PRESET)
        fbx_sha = sha256_file(fbx_path)

        # Cycles CPU 3/4 thumbnail render with real 2K PBR textures!
        sc = K.setup_cycles_cpu(samples=16, res=(384, 384), threads=2)
        sc.render.image_settings.file_format = "PNG"
        K.review_rig(sc, key_energy=3.2, fill_energy=1.1, world_rgb=(0.045, 0.052, 0.072))
        # Add subtle warm rim backlight for crisp silhouette separation
        rim = bpy.data.objects.new("Rim", bpy.data.lights.new("Rim", "SUN"))
        rim.data.energy = 1.2
        rim.data.color = (1.0, 0.88, 0.72)
        rim.rotation_euler = Vector((-0.6, 0.8, -0.4)).normalized().to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(rim)

        # Neutral dark studio floor shadow catcher disc at Z=0
        fl_me = bpy.data.meshes.new("Floor")
        r_fl = max(dims_m.x, dims_m.y, dims_m.z) * 2.5
        fl_me.from_pydata([(-r_fl, -r_fl, -0.002), (r_fl, -r_fl, -0.002), (r_fl, r_fl, -0.002), (-r_fl, r_fl, -0.002)], [], [(0, 1, 2, 3)])
        fl_obj = bpy.data.objects.new("Floor", fl_me)
        sc.collection.objects.link(fl_obj)
        fl_obj.data.materials.append(K.flat_material("StudioFloor", (0.06, 0.065, 0.08), 0.92, 0.0))

        cam = K.camera(sc, hfov_deg=36.0)
        # Fit camera to bounding sphere at classic 3/4 front-right elevated angle (-Y is front!)
        center_v = Vector(((lo_m.x + hi_m.x) * 0.5, (lo_m.y + hi_m.y) * 0.5, (lo_m.z + hi_m.z) * 0.5))
        radius = max((hi_m - lo_m).length * 0.5, 0.2)
        dist = radius / math.sin(math.radians(17.0)) * 1.08
        view_dir = Vector((0.58, -0.78, 0.42)).normalized()
        cam_loc = center_v + view_dir * dist

        thumb_path = THUMBS_DIR / f"{name}.png"
        K.render(sc, cam, thumb_path, cam_loc, center_v)

        spec = next(s for s in HERO_SPECS if s["name"] == name)
        results.append({
            "name": name,
            "map": spec["map"],
            "title": spec["title"],
            "sheet": spec["sheet"],
            "fbxPath": rel(fbx_path),
            "fbxSha256": fbx_sha,
            "fbxBytes": fbx_path.stat().st_size,
            "triangles": tris,
            "boundsM": [round(dims_m.x, 3), round(dims_m.y, 3), round(dims_m.z, 3)],
            "boundsUeUU": dims_ue_uu,
            "pivotMinZ": round(float(lo_m.z), 5),
            "materialSlots": [f"M_W34_{k}" for k in mat_keys],
            "materials": {f"M_W34_{k}": bank_meta[k] for k in mat_keys},
            "previewThumb": rel(thumb_path),
            "license": "Original Blender Procedural + CC0-1.0 2K PBR Textures",
            "status": "ok",
        })
        print(f"[HERO] {name:28s} tris={tris:5d} dims={dims_m.x:.2f}x{dims_m.y:.2f}x{dims_m.z:.2f}m slots={len(mat_keys)}", flush=True)

    Path(args.out_json).write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0


# --------------------------------------------------------------------------- Contact Sheet Composer
def compose_hero_sheet(title: str, items: list[dict[str, Any]], out_path: Path, cols: int) -> dict[str, Any]:
    from PIL import Image, ImageDraw, ImageFont

    rows = (len(items) + cols - 1) // cols
    tw, th = 360, 360
    lbl_h = 46
    pad = 12
    hdr_h = 60
    W = pad + cols * (tw + pad)
    H = hdr_h + pad + rows * (th + lbl_h + pad)
    canvas = Image.new("RGB", (W, H), (16, 18, 24))
    draw = ImageDraw.Draw(canvas)
    try:
        font_hdr = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 24)
        font_lbl = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 14)
        font_sub = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 12)
    except OSError:
        font_hdr = font_lbl = font_sub = ImageFont.load_default()

    draw.text((pad, 16), title, fill=(238, 242, 248), font=font_hdr)
    for idx, it in enumerate(items):
        c = idx % cols
        r_idx = idx // cols
        x0 = pad + c * (tw + pad)
        y0 = hdr_h + pad + r_idx * (th + lbl_h + pad)
        tp = REPO / it["previewThumb"]
        if tp.is_file():
            im = Image.open(tp).convert("RGB").resize((tw, th), Image.LANCZOS)
            canvas.paste(im, (x0, y0))
        else:
            draw.rectangle([x0, y0, x0 + tw, y0 + th], fill=(45, 22, 22))
        draw.rectangle([x0, y0 + th, x0 + tw, y0 + th + lbl_h], fill=(26, 30, 40))
        draw.text((x0 + 8, y0 + th + 5), f"{it['name']}  [{it['map']}]", fill=(232, 238, 246), font=font_lbl)
        d = it["boundsM"]
        draw.text(
            (x0 + 8, y0 + th + 25),
            f"{it['title']}  |  {it['triangles']:,} tris  |  {d[0]:.1f}x{d[1]:.1f}x{d[2]:.1f}m",
            fill=(165, 178, 198), font=font_sub,
        )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path, format="PNG", optimize=True)
    print(f"[sheet] Wrote {rel(out_path)} ({W}x{H}, {len(items)} props)", flush=True)
    return {"path": rel(out_path), "width": W, "height": H, "count": len(items)}


def main() -> int:
    if "--" in sys.argv:
        extra = sys.argv[sys.argv.index("--") + 1:]
        if "--blender-worker" in extra:
            return blender_worker_main(extra)

    ap = argparse.ArgumentParser(description="Build all 49 Wave 3/4 + Heorot signature hero props.")
    ap.add_argument("--workers", type=int, default=3, help="Parallel headless Blender workers.")
    ap.add_argument("--only", default="", help="Comma-separated SM_W34_* prop names to rebuild.")
    ap.add_argument("--force-materials", action="store_true", help="Regenerate 2K PBR material bank PNGs.")
    ap.add_argument("--blender", default=None)
    args = ap.parse_args()

    t0 = time.time()
    bank_meta = build_material_bank(force=args.force_materials)
    bank_json = HERO_DIR / "_material_bank.json"
    bank_json.write_text(json.dumps(bank_meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    only_set = {s.strip() for s in args.only.split(",") if s.strip()}
    selected = [s["name"] for s in HERO_SPECS if not only_set or s["name"] in only_set]
    blender = find_blender(args.blender)

    # Split into balanced chunks across workers (keep 1-3 Blender workers max)
    n_workers = max(1, min(args.workers, len(selected)))
    chunks: list[list[str]] = [[] for _ in range(n_workers)]
    for i, name in enumerate(selected):
        chunks[i % n_workers].append(name)

    def run_chunk(widx: int, chunk: list[str]) -> list[dict[str, Any]]:
        out_j = HERO_DIR / f"_worker_{widx}.json"
        cmd = [
            str(blender), "-b", "--factory-startup", "-t", "2", "--python-exit-code", "1",
            "--python", str(HERE), "--",
            "--blender-worker",
            "--names", ",".join(chunk),
            "--bank-json", str(bank_json),
            "--out-json", str(out_j),
        ]
        kw: dict[str, Any] = {"capture_output": True, "text": True, "encoding": "utf-8", "errors": "replace"}
        if os.name == "nt":
            kw["creationflags"] = 0x08000000
        res = subprocess.run(cmd, cwd=str(REPO), **kw)
        if res.returncode != 0:
            raise RuntimeError(f"Worker {widx} failed (rc={res.returncode}):\n{res.stdout[-1500:]}\n{res.stderr[-1500:]}")
        for line in res.stdout.splitlines():
            if line.startswith("[HERO]"):
                print(line, flush=True)
        data = json.loads(out_j.read_text(encoding="utf-8"))
        out_j.unlink(missing_ok=True)
        return data

    # Preserve previous results on partial reruns
    by_name: dict[str, dict[str, Any]] = {}
    if REPORT_PATH.is_file() and only_set:
        prev = json.loads(REPORT_PATH.read_text(encoding="utf-8"))
        for it in prev.get("props", []):
            by_name[it["name"]] = it

    with ThreadPoolExecutor(max_workers=n_workers) as pool:
        futs = [pool.submit(run_chunk, idx, ch) for idx, ch in enumerate(chunks) if ch]
        for fut in as_completed(futs):
            for rec in fut.result():
                by_name[rec["name"]] = rec

    ordered = [by_name[s["name"]] for s in HERO_SPECS if s["name"] in by_name]
    group_a = [it for it in ordered if it["sheet"] == "A"]
    group_b = [it for it in ordered if it["sheet"] == "B"]
    sheets = {
        "heroA": compose_hero_sheet(
            f"Wave 3 & Wave 4 Signature Hero Props — Sheet A ({len(group_a)} props | Heorot -> The Raft | UM_FBX_v1 + 2K CC0 PBR)",
            group_a, SHEET_A_PATH, cols=5,
        ),
        "heroB": compose_hero_sheet(
            f"Wave 3 & Wave 4 Signature Hero Props — Sheet B ({len(group_b)} props | The Raft -> Point Pleasant | UM_FBX_v1 + 2K CC0 PBR)",
            group_b, SHEET_B_PATH, cols=6,
        ),
    }

    report = {
        "schema": "unmatched.wave34.hero-props/1",
        "generatedUtc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "blenderVersion": "5.2.2 LTS",
        "elapsedSeconds": round(time.time() - t0, 1),
        "materialBankCount": len(bank_meta),
        "materialBank": bank_meta,
        "propCount": len(ordered),
        "contactSheets": sheets,
        "props": ordered,
    }
    REPORT_PATH.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"[done] Built {len(ordered)}/{len(HERO_SPECS)} hero props in {report['elapsedSeconds']}s -> {rel(REPORT_PATH)}", flush=True)
    return 0 if len(ordered) == len(HERO_SPECS) else 1


if __name__ == "__main__":
    raise SystemExit(main())
