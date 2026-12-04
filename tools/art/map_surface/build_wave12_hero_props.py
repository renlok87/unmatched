"""Build all 42 Wave 1 & Wave 2 AAA Hero Architectural & Signature Props in Blender 5.2.2 LTS.

Produces UM_FBX_v1 binary StaticMeshes (1.0x real-world meters = 100 UU matching StarterCC0 1:1,
pivot strictly at base center X=mid, Y=mid, minZ=0.0, front -Y -> +X, up +Z) with real 2K DirectX
CC0 PBR materials (from starter-cc0/textures + wave12/textures + CC0-derived bespoke 2K PBR sets).

Wave 1 (24 hero assets across 4 maps):
  baskerville-manor (6): SM_W12_ManorGraniteWall, SM_W12_ManorSlateEave, SM_W12_ManorGatepostPier,
                         SM_W12_HoundStatue, SM_W12_StagTrophy, SM_W12_WroughtIronFence
  sarpedon          (6): SM_W12_DoricColumnFull, SM_W12_DoricColumnBroken, SM_W12_GreekEntablature,
                         SM_W12_MedusaStatue, SM_W12_GreekTerraceSteps, SM_W12_AmphoraCluster
  sherwood-forest   (5): SM_W12_OutlawShelter, SM_W12_OutlawCauldron, SM_W12_ArcheryTarget,
                         SM_W12_HollowLog, SM_W12_CreekFootbridge
  soho              (7): SM_W12_VictorianFacade, SM_W12_VictorianShopfront, SM_W12_ThamesWharf,
                         SM_W12_ThamesSkiff, SM_W12_HansomCab, SM_W12_LondonBollard, SM_W12_VictorianPostbox

Wave 2 (18 hero assets across 5 maps):
  azuchi-castle     (5): SM_W12_IshigakiWall, SM_W12_KawaraEave, SM_W12_ShojiScreen,
                         SM_W12_IshiDoro, SM_W12_ToriiGate
  venice            (4): SM_W12_VeniceBridge, SM_W12_Gondola, SM_W12_PalazzoFacade, SM_W12_CanalPali
  globe-theatre     (3): SM_W12_TudorGallery, SM_W12_GlobeCanopy, SM_W12_TheatreBench
  yukon             (3): SM_W12_CoveredWagon, SM_W12_CanyonRidgeRock, SM_W12_GoldSluice
  yukon-1900        (3): SM_W12_RailTrestle, SM_W12_OreCart, SM_W12_LogCabinBay

Writes ONLY inside:
  art/mapkit-library/wave12/textures/W12_*/**
  art/mapkit-library/wave12/hero_props/**
  art/mapkit-library/wave12/previews/**
  art/mapkit-library/wave12/raw/wave12-hero-results.json
  docs/art-pipeline/map-kits/wave12-assets-report.json (with --write-final-report)
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import time
from typing import Any

import numpy as np

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:
    Image = None  # type: ignore
    ImageDraw = None  # type: ignore
    ImageFont = None  # type: ignore

HERE = Path(__file__).resolve()
REPO = HERE.parents[3]
PRESET_PATH = REPO / "blender/_tools/presets/UM_FBX_v1.json"
SPC_PATH = REPO / "tools/tripo-pipeline/blender/static_prop_candidate.py"
STARTER_TEX_ROOT = REPO / "art/mapkit-library/starter-cc0/textures"
OUT_ROOT = REPO / "art/mapkit-library/wave12"
WAVE12_TEX_ROOT = OUT_ROOT / "textures"
HERO_OUT_ROOT = OUT_ROOT / "hero_props"
RAW_ROOT = OUT_ROOT / "raw"
CC0_RESULTS_CACHE = RAW_ROOT / "wave12-cc0-results.json"
HERO_RESULTS_CACHE = RAW_ROOT / "wave12-hero-results.json"
FINAL_REPORT_PATH = REPO / "docs/art-pipeline/map-kits/wave12-assets-report.json"

TARGET_TEX_SIZE = 2048
THUMB_SIZE = 512
PNG_COLOR_CHUNKS = (b"sRGB", b"gAMA", b"cHRM", b"iCCP")
FBX_BINARY_MAGIC = b"Kaydara FBX Binary  \x00"


def rel_posix(path: Path) -> str:
    try:
        return path.resolve().relative_to(REPO.resolve()).as_posix()
    except ValueError:
        return path.resolve().as_posix()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def strip_png_color_chunks(path: Path) -> None:
    data = path.read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        return
    pos = 8
    kept: list[bytes] = []
    changed = False
    while pos < len(data):
        length = struct.unpack(">I", data[pos:pos + 4])[0]
        ctype = data[pos + 4:pos + 8]
        end = pos + 12 + length
        if ctype in PNG_COLOR_CHUNKS:
            changed = True
        else:
            kept.append(data[pos:end])
        pos = end
    if changed:
        path.write_bytes(data[:8] + b"".join(kept))


def find_blender(explicit: str | None = None) -> Path:
    candidates: list[Path] = []
    if explicit:
        candidates.append(Path(explicit))
    if os.environ.get("BLENDER"):
        candidates.append(Path(os.environ["BLENDER"]))
    bf_root = Path(r"C:\Program Files\Blender Foundation")
    if bf_root.is_dir():
        for d in sorted(bf_root.glob("Blender 5.*"), reverse=True):
            candidates.append(d / "blender.exe")
    for c in candidates:
        if c.is_file():
            return c.resolve()
    raise FileNotFoundError("Could not locate Blender 5.x executable.")


# --------------------------------------------------------------------------- 2K PBR Material Library Resolver
def find_pbr_set(tex_id: str) -> dict[str, Path] | None:
    """Resolve a 2K normalized DirectX PBR set (_BC, _N, _ORM) from wave12/textures or starter-cc0/textures."""
    for root, pref in ((WAVE12_TEX_ROOT, "T_W12_"), (STARTER_TEX_ROOT, "T_MK_")):
        d = root / tex_id
        bc = d / f"{pref}{tex_id}_BC.png"
        n = d / f"{pref}{tex_id}_N.png"
        orm = d / f"{pref}{tex_id}_ORM.png"
        if bc.is_file() and n.is_file() and orm.is_file():
            return {"BC": bc, "N": n, "ORM": orm}
    return None


def resolve_base_pbr(*candidates: str) -> dict[str, Path]:
    for cid in candidates:
        res = find_pbr_set(cid)
        if res is not None:
            return res
    raise FileNotFoundError(f"None of candidate 2K CC0 PBR sets found on disk: {candidates}")


def _save_png(arr01: np.ndarray, out_path: Path, linear: bool) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    u8 = np.clip(np.round(arr01 * 255.0), 0, 255).astype(np.uint8)
    Image.fromarray(u8, mode="RGB").save(out_path, format="PNG", compress_level=5)
    if linear:
        strip_png_color_chunks(out_path)


def _load_rgb01(path: Path) -> np.ndarray:
    im = Image.open(path).convert("RGB")
    if im.size != (TARGET_TEX_SIZE, TARGET_TEX_SIZE):
        im = im.resize((TARGET_TEX_SIZE, TARGET_TEX_SIZE), Image.Resampling.LANCZOS)
    return np.asarray(im, dtype=np.float32) / 255.0


def _ensure_healthy_normal(n_arr: np.ndarray) -> np.ndarray:
    nv = n_arr * 2.0 - 1.0
    nv[..., 2] = np.maximum(nv[..., 2], 0.25)
    nv /= np.maximum(np.linalg.norm(nv, axis=-1, keepdims=True), 1e-6)
    out = np.clip(nv * 0.5 + 0.5, 0.0, 1.0)
    if float(out[..., 2].mean() * 255.0) <= 242.0:
        nv[..., 0] *= 0.65
        nv[..., 1] *= 0.65
        nv[..., 2] = np.sqrt(np.clip(1.0 - nv[..., 0] ** 2 - nv[..., 1] ** 2, 0.1, 1.0))
        out = np.clip(nv * 0.5 + 0.5, 0.0, 1.0)
    return out


def _height_to_dx_normal(h01: np.ndarray, strength: float = 2.0) -> np.ndarray:
    dx = (np.roll(h01, -1, axis=1) - np.roll(h01, 1, axis=1)) * 0.5 * strength
    dy = (np.roll(h01, -1, axis=0) - np.roll(h01, 1, axis=0)) * 0.5 * strength
    # DirectX normal: +X right, +Y down -> (-dh/dx, +dh/dy, 1)
    nx = -dx
    ny = dy
    nz = np.ones_like(h01)
    nv = np.stack([nx, ny, nz], axis=-1)
    nv /= np.maximum(np.linalg.norm(nv, axis=-1, keepdims=True), 1e-6)
    return np.clip(nv * 0.5 + 0.5, 0.0, 1.0)


def _blend_normals_dx(n1: np.ndarray, n2: np.ndarray, w2: float = 0.5) -> np.ndarray:
    v1 = n1 * 2.0 - 1.0
    v2 = n2 * 2.0 - 1.0
    v = np.stack([v1[..., 0] + v2[..., 0] * w2, v1[..., 1] + v2[..., 1] * w2, np.maximum(v1[..., 2], 0.35)], axis=-1)
    v /= np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-6)
    return _ensure_healthy_normal(np.clip(v * 0.5 + 0.5, 0.0, 1.0))


def synthesize_custom_pbr_library(force: bool = False) -> dict[str, dict[str, Path]]:
    """Generate 19 bespoke weathered 2K DirectX PBR material sets derived from real CC0 2K PBR maps."""
    S = TARGET_TEX_SIZE
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32) / float(S)  # yy=0 top, yy=1 bottom in PIL image coords!
    v_bot = 1.0 - yy  # 0 at bottom, 1 at top (matching UV V=0 bottom -> V=1 top!)

    # Cheap deterministic multi-octave value noise on 256 grid upsampled smoothly
    def smooth_noise(seed: int, grid: int = 32) -> np.ndarray:
        rng = np.random.default_rng(seed)
        g = rng.random((grid, grid), dtype=np.float32)
        im = Image.fromarray((g * 255.0).astype(np.uint8), mode="L").resize((S, S), Image.Resampling.BICUBIC)
        return np.asarray(im, dtype=np.float32) / 255.0

    def fbm(seed: int) -> np.ndarray:
        return (
            0.50 * smooth_noise(seed, 16)
            + 0.30 * smooth_noise(seed + 17, 48)
            + 0.20 * smooth_noise(seed + 31, 128)
        )

    specs: list[tuple[str, Any]] = []

    def make_tinted_variant(
        mat_id: str,
        src_candidates: tuple[str, ...],
        tint_rgb: tuple[float, float, float],
        *,
        blend_src: float = 0.35,
        rough_range: tuple[float, float] = (0.45, 0.78),
        metallic: float = 0.0,
        moss_strength: float = 0.0,
        bottom_grime: float = 0.0,
        seed: int = 101,
    ) -> dict[str, Path]:
        out_dir = WAVE12_TEX_ROOT / mat_id
        bc_p = out_dir / f"T_W12_{mat_id}_BC.png"
        n_p = out_dir / f"T_W12_{mat_id}_N.png"
        orm_p = out_dir / f"T_W12_{mat_id}_ORM.png"
        if not force and bc_p.is_file() and n_p.is_file() and orm_p.is_file():
            return {"BC": bc_p, "N": n_p, "ORM": orm_p}
        src = resolve_base_pbr(*src_candidates)
        sbc = _load_rgb01(src["BC"])
        sn = _ensure_healthy_normal(_load_rgb01(src["N"]))
        sorm = _load_rgb01(src["ORM"])
        luma = (0.299 * sbc[..., 0] + 0.587 * sbc[..., 1] + 0.114 * sbc[..., 2])
        luma_n = np.clip((luma - luma.mean()) * 1.15 + 0.55, 0.18, 1.05)[..., None]
        base_t = np.array(tint_rgb, dtype=np.float32)[None, None, :] * (0.55 + 0.80 * luma_n)
        bc = np.clip(base_t * (1.0 - blend_src) + sbc * np.array(tint_rgb, dtype=np.float32)[None, None, :] * 1.45 * blend_src, 0.02, 0.96)
        noise = fbm(seed)
        bc = np.clip(bc * (0.86 + 0.28 * noise[..., None]), 0.02, 0.96)
        if moss_strength > 0.0:
            moss_mask = np.clip((fbm(seed + 77) - (0.56 - 0.18 * moss_strength)) * 3.8, 0.0, 1.0) * moss_strength
            moss_col = np.array([0.16, 0.24, 0.11], dtype=np.float32)[None, None, :] * (0.7 + 0.6 * luma_n)
            bc = bc * (1.0 - moss_mask[..., None]) + moss_col * moss_mask[..., None]
        if bottom_grime > 0.0:
            grime = np.clip((0.32 - v_bot) / 0.32, 0.0, 1.0) * (0.55 + 0.45 * noise) * bottom_grime
            bc = bc * (1.0 - 0.55 * grime[..., None])
        ao = np.clip(sorm[..., 0] * (0.88 + 0.12 * noise), 0.25, 1.0)
        r_lo, r_hi = rough_range
        rough = np.clip(r_lo + (r_hi - r_lo) * (0.65 * sorm[..., 1] + 0.35 * noise), 0.08, 0.98)
        met = np.full((S, S), float(metallic), dtype=np.float32)
        if metallic > 0.5:
            met = np.clip(metallic - 0.18 * (1.0 - ao), 0.45, 0.98)
        orm = np.stack([ao, rough, met], axis=-1)
        _save_png(bc, bc_p, linear=False)
        _save_png(sn, n_p, linear=True)
        _save_png(orm, orm_p, linear=True)
        return {"BC": bc_p, "N": n_p, "ORM": orm_p}

    out_map: dict[str, dict[str, Path]] = {}

    # 1-10: Weathered real-CC0-derived architectural/prop finishes
    out_map["W12_DarkWroughtIron"] = make_tinted_variant(
        "W12_DarkWroughtIron", ("Metal029", "Metal022", "Rust009"), (0.14, 0.15, 0.17),
        blend_src=0.20, rough_range=(0.34, 0.56), metallic=0.88, bottom_grime=0.35, seed=201,
    )
    out_map["W12_TarnishedBrass"] = make_tinted_variant(
        "W12_TarnishedBrass", ("Metal022", "Metal029"), (0.76, 0.58, 0.24),
        blend_src=0.22, rough_range=(0.22, 0.44), metallic=0.92, seed=202,
    )
    out_map["W12_RedPostboxIron"] = make_tinted_variant(
        "W12_RedPostboxIron", ("Metal029", "Metal022"), (0.56, 0.10, 0.09),
        blend_src=0.18, rough_range=(0.28, 0.48), metallic=0.22, bottom_grime=0.45, seed=203,
    )
    out_map["W12_VictorianBlackLacquer"] = make_tinted_variant(
        "W12_VictorianBlackLacquer", ("Metal022", "dark_wood", "Planks039"), (0.09, 0.10, 0.11),
        blend_src=0.15, rough_range=(0.16, 0.30), metallic=0.12, bottom_grime=0.20, seed=204,
    )
    out_map["W12_VermilionLacquer"] = make_tinted_variant(
        "W12_VermilionLacquer", ("hinoki_planks", "japanese_cedar_planks", "Planks039"), (0.66, 0.14, 0.09),
        blend_src=0.22, rough_range=(0.26, 0.44), metallic=0.04, bottom_grime=0.30, seed=205,
    )
    out_map["W12_MossyGraniteStatue"] = make_tinted_variant(
        "W12_MossyGraniteStatue", ("stone_wall", "Rock028", "Rock030"), (0.42, 0.43, 0.41),
        blend_src=0.42, rough_range=(0.66, 0.88), metallic=0.0, moss_strength=0.52, bottom_grime=0.40, seed=206,
    )
    out_map["W12_WeatheredGreekMarble"] = make_tinted_variant(
        "W12_WeatheredGreekMarble", ("marble_01", "seaworn_sandstone_brick", "Concrete031"), (0.79, 0.75, 0.67),
        blend_src=0.40, rough_range=(0.45, 0.72), metallic=0.0, moss_strength=0.18, bottom_grime=0.35, seed=207,
    )
    out_map["W12_TerracottaAmphora"] = make_tinted_variant(
        "W12_TerracottaAmphora", ("clay_roof_tiles_02", "red_plaster_weathered", "Bricks097"), (0.64, 0.32, 0.21),
        blend_src=0.30, rough_range=(0.64, 0.84), metallic=0.0, bottom_grime=0.28, seed=208,
    )
    out_map["W12_DarkOakTimber"] = make_tinted_variant(
        "W12_DarkOakTimber", ("dark_wood", "medieval_wood", "oak_wood_planks", "Planks039"), (0.24, 0.17, 0.12),
        blend_src=0.40, rough_range=(0.58, 0.84), metallic=0.0, bottom_grime=0.30, seed=209,
    )
    out_map["W12_OchreVenetianPlaster"] = make_tinted_variant(
        "W12_OchreVenetianPlaster", ("yellow_plaster_02", "yellow_plaster", "red_plaster_weathered", "Plaster004"), (0.76, 0.50, 0.30),
        blend_src=0.45, rough_range=(0.68, 0.90), metallic=0.0, moss_strength=0.15, bottom_grime=0.55, seed=210,
    )
    out_map["W12_CanvasWagonTarp"] = make_tinted_variant(
        "W12_CanvasWagonTarp", ("rough_linen", "hessian_230"), (0.75, 0.67, 0.53),
        blend_src=0.45, rough_range=(0.78, 0.94), metallic=0.0, bottom_grime=0.48, seed=211,
    )
    out_map["W12_ShojiPaper"] = make_tinted_variant(
        "W12_ShojiPaper", ("Paper003", "Paper001", "rough_linen"), (0.96, 0.92, 0.82),
        blend_src=0.15, rough_range=(0.78, 0.90), metallic=0.0, seed=212,
    )
    out_map["W12_DartmoorGranite"] = make_tinted_variant(
        "W12_DartmoorGranite", ("stone_wall", "Rock028", "castle_brick_07"), (0.44, 0.45, 0.44),
        blend_src=0.45, rough_range=(0.68, 0.88), metallic=0.0, moss_strength=0.22, bottom_grime=0.42, seed=216,
    )
    out_map["W12_LondonSootBrick"] = make_tinted_variant(
        "W12_LondonSootBrick", ("Bricks097", "Bricks051", "Bricks094"), (0.48, 0.25, 0.19),
        blend_src=0.48, rough_range=(0.72, 0.90), metallic=0.0, bottom_grime=0.58, seed=217,
    )
    out_map["W12_StagAntlerBone"] = make_tinted_variant(
        "W12_StagAntlerBone", ("Bark007", "Rock030"), (0.68, 0.60, 0.48),
        blend_src=0.30, rough_range=(0.45, 0.68), metallic=0.0, bottom_grime=0.35, seed=213,
    )
    out_map["W12_EmberCharcoal"] = make_tinted_variant(
        "W12_EmberCharcoal", ("burned_ground_01", "Rock030"), (0.12, 0.10, 0.09),
        blend_src=0.40, rough_range=(0.82, 0.96), metallic=0.0, seed=214,
    )
    out_map["W12_CrimsonVelvet"] = make_tinted_variant(
        "W12_CrimsonVelvet", ("velour_velvet", "rough_linen"), (0.52, 0.09, 0.11),
        blend_src=0.38, rough_range=(0.72, 0.92), metallic=0.0, seed=215,
    )

    # 16: Burgundy & Cream Striped Victorian Shopfront Awning (bold high-contrast woven stripes!)
    mat_id = "W12_BurgundyStripeAwning"
    out_dir = WAVE12_TEX_ROOT / mat_id
    bc_p, n_p, orm_p = out_dir / f"T_W12_{mat_id}_BC.png", out_dir / f"T_W12_{mat_id}_N.png", out_dir / f"T_W12_{mat_id}_ORM.png"
    if force or not (bc_p.is_file() and n_p.is_file() and orm_p.is_file()):
        src = resolve_base_pbr("rough_linen", "hessian_230")
        sbc, sn, sorm = _load_rgb01(src["BC"]), _ensure_healthy_normal(_load_rgb01(src["N"])), _load_rgb01(src["ORM"])
        luma = (0.299 * sbc[..., 0] + 0.587 * sbc[..., 1] + 0.114 * sbc[..., 2])[..., None]
        stripe = ((np.floor(xx * 10.0) % 2) == 0)[..., None].astype(np.float32)
        c_burg = np.array([0.34, 0.04, 0.06], dtype=np.float32)[None, None, :]
        c_cream = np.array([0.78, 0.71, 0.56], dtype=np.float32)[None, None, :]
        noise = fbm(301)[..., None]
        bc = (stripe * c_burg + (1.0 - stripe) * c_cream) * (0.76 + 0.36 * luma) * (0.88 + 0.22 * noise)
        bc *= (0.80 + 0.20 * np.clip(v_bot * 2.5, 0.0, 1.0)[..., None])
        orm = np.stack([sorm[..., 0], np.clip(0.76 + 0.18 * sorm[..., 1], 0.6, 0.96), np.zeros((S, S), np.float32)], axis=-1)
        _save_png(bc, bc_p, linear=False)
        _save_png(sn, n_p, linear=True)
        _save_png(orm, orm_p, linear=True)
    out_map[mat_id] = {"BC": bc_p, "N": n_p, "ORM": orm_p}

    # 17: Venetian Striped Pali da Casada (barber-pole crimson/cream + waterline green algae/rot!)
    mat_id = "W12_VenetianStripePali"
    out_dir = WAVE12_TEX_ROOT / mat_id
    bc_p, n_p, orm_p = out_dir / f"T_W12_{mat_id}_BC.png", out_dir / f"T_W12_{mat_id}_N.png", out_dir / f"T_W12_{mat_id}_ORM.png"
    if force or not (bc_p.is_file() and n_p.is_file() and orm_p.is_file()):
        src = resolve_base_pbr("weathered_planks", "Planks039", "oak_wood_planks")
        sbc, sn, sorm = _load_rgb01(src["BC"]), _ensure_healthy_normal(_load_rgb01(src["N"])), _load_rgb01(src["ORM"])
        luma = (0.299 * sbc[..., 0] + 0.587 * sbc[..., 1] + 0.114 * sbc[..., 2])[..., None]
        diag = ((np.floor((xx * 3.0 + v_bot * 6.0) * 2.0) % 2) == 0)[..., None].astype(np.float32)
        c_red = np.array([0.48, 0.12, 0.11], dtype=np.float32)[None, None, :]
        c_ivory = np.array([0.80, 0.75, 0.64], dtype=np.float32)[None, None, :]
        noise = fbm(302)
        bc = (diag * c_red + (1.0 - diag) * c_ivory) * (0.62 + 0.60 * luma) * (0.85 + 0.25 * noise[..., None])
        # Waterline tide moss & dark wet timber rot below v_bot < 0.30
        wet = np.clip((0.30 - v_bot + (noise - 0.5) * 0.08) / 0.20, 0.0, 1.0)
        algae = np.array([0.13, 0.18, 0.11], dtype=np.float32)[None, None, :] * (0.6 + 0.8 * luma)
        bc = bc * (1.0 - wet[..., None] * 0.82) + algae * (wet[..., None] * 0.82)
        rough = np.clip(0.55 + 0.30 * sorm[..., 1] - 0.32 * wet, 0.18, 0.92)
        orm = np.stack([sorm[..., 0], rough, np.zeros((S, S), np.float32)], axis=-1)
        _save_png(bc, bc_p, linear=False)
        _save_png(sn, n_p, linear=True)
        _save_png(orm, orm_p, linear=True)
    out_map[mat_id] = {"BC": bc_p, "N": n_p, "ORM": orm_p}

    # 18: Coiled Straw Archery Target Face (real straw weave + authentic painted concentric heraldic rings!)
    mat_id = "W12_StrawArcheryTarget"
    out_dir = WAVE12_TEX_ROOT / mat_id
    bc_p, n_p, orm_p = out_dir / f"T_W12_{mat_id}_BC.png", out_dir / f"T_W12_{mat_id}_N.png", out_dir / f"T_W12_{mat_id}_ORM.png"
    if force or not (bc_p.is_file() and n_p.is_file() and orm_p.is_file()):
        src = resolve_base_pbr("ThatchedRoof001A", "Wicker008A", "rough_linen")
        sbc, sn, sorm = _load_rgb01(src["BC"]), _ensure_healthy_normal(_load_rgb01(src["N"])), _load_rgb01(src["ORM"])
        luma = (0.299 * sbc[..., 0] + 0.587 * sbc[..., 1] + 0.114 * sbc[..., 2])[..., None]
        rad = np.sqrt((xx - 0.5) ** 2 + (v_bot - 0.5) ** 2) * 2.0  # 0 center -> 1 rim
        noise = fbm(303)
        r_j = rad + (noise - 0.5) * 0.015
        bc = sbc.copy()
        rings = [
            (0.90, np.array([0.78, 0.74, 0.63], np.float32)),  # off-white outer
            (0.72, np.array([0.14, 0.14, 0.15], np.float32)),  # charcoal ring
            (0.54, np.array([0.15, 0.25, 0.38], np.float32)),  # medieval slate blue
            (0.36, np.array([0.58, 0.13, 0.12], np.float32)),  # crimson inner
            (0.18, np.array([0.78, 0.58, 0.18], np.float32)),  # muted gold bullseye
        ]
        for r_lim, col in rings:
            m = (r_j <= r_lim)[..., None]
            paint = col[None, None, :] * (0.62 + 0.58 * luma) * (0.88 + 0.22 * noise[..., None])
            bc = np.where(m, paint * 0.82 + sbc * 0.18, bc)
        # Concentric coiled straw relief normal blended with real thatch normal
        coil_h = 0.5 + 0.5 * np.sin(rad * 18.0 * 2.0 * math.pi)
        n_coil = _height_to_dx_normal(coil_h, strength=1.4)
        sn_out = _blend_normals_dx(sn, n_coil, w2=0.45)
        orm = np.stack([sorm[..., 0], np.clip(0.78 + 0.16 * sorm[..., 1], 0.65, 0.96), np.zeros((S, S), np.float32)], axis=-1)
        _save_png(bc, bc_p, linear=False)
        _save_png(sn_out, n_p, linear=True)
        _save_png(orm, orm_p, linear=True)
    out_map[mat_id] = {"BC": bc_p, "N": n_p, "ORM": orm_p}

    # 19: Painted Elizabethan Globe "Heavens" Canopy (Prussian-indigo plank ceiling + antique gold stars & sun!)
    mat_id = "W12_GlobeHeavensCanopy"
    out_dir = WAVE12_TEX_ROOT / mat_id
    bc_p, n_p, orm_p = out_dir / f"T_W12_{mat_id}_BC.png", out_dir / f"T_W12_{mat_id}_N.png", out_dir / f"T_W12_{mat_id}_ORM.png"
    if force or not (bc_p.is_file() and n_p.is_file() and orm_p.is_file()):
        src = resolve_base_pbr("oak_wood_planks", "Planks039", "dark_wood")
        sbc, sn, sorm = _load_rgb01(src["BC"]), _ensure_healthy_normal(_load_rgb01(src["N"])), _load_rgb01(src["ORM"])
        luma = (0.299 * sbc[..., 0] + 0.587 * sbc[..., 1] + 0.114 * sbc[..., 2])[..., None]
        noise = fbm(304)
        indigo = np.array([0.09, 0.14, 0.27], dtype=np.float32)[None, None, :] * (0.60 + 0.65 * luma) * (0.85 + 0.30 * noise[..., None])
        # Draw antique gilded zodiac circle, border, sun & 8-point Tudor stars via PIL mask
        mask_im = Image.new("L", (S, S), 0)
        dr = ImageDraw.Draw(mask_im)
        # Double gold border
        dr.rectangle((36, 36, S - 36, S - 36), outline=235, width=18)
        dr.rectangle((72, 72, S - 72, S - 72), outline=190, width=8)
        # Central sun & zodiac rings
        cx, cy = S // 2, S // 2
        dr.ellipse((cx - 420, cy - 420, cx + 420, cy + 420), outline=220, width=14)
        dr.ellipse((cx - 340, cy - 340, cx + 340, cy + 340), outline=195, width=8)
        dr.ellipse((cx - 125, cy - 125, cx + 125, cy + 125), fill=235)
        for k in range(16):
            ang = k * math.pi / 8.0
            r_out = 260 if k % 2 == 0 else 205
            x1 = cx + int(math.cos(ang) * 125)
            y1 = cy + int(math.sin(ang) * 125)
            x2 = cx + int(math.cos(ang) * r_out)
            y2 = cy + int(math.sin(ang) * r_out)
            dr.line((x1, y1, x2, y2), fill=230, width=16 if k % 2 == 0 else 10)
        rng_s = np.random.default_rng(1599)
        for _ in range(72):
            sx = int(rng_s.integers(110, S - 110))
            sy = int(rng_s.integers(110, S - 110))
            if math.hypot(sx - cx, sy - cy) < 280:
                continue
            rad_s = int(rng_s.integers(14, 34))
            dr.line((sx - rad_s, sy, sx + rad_s, sy), fill=225, width=6)
            dr.line((sx, sy - rad_s, sx, sy + rad_s), fill=225, width=6)
            r2 = int(rad_s * 0.65)
            dr.line((sx - r2, sy - r2, sx + r2, sy + r2), fill=190, width=4)
            dr.line((sx - r2, sy + r2, sx + r2, sy - r2), fill=190, width=4)
        gmask = (np.asarray(mask_im, dtype=np.float32) / 255.0) * (0.72 + 0.28 * noise)
        gold_col = np.array([0.78, 0.60, 0.24], dtype=np.float32)[None, None, :] * (0.65 + 0.55 * luma)
        bc = indigo * (1.0 - gmask[..., None]) + gold_col * gmask[..., None]
        rough = np.clip(0.66 - 0.36 * gmask + 0.16 * sorm[..., 1], 0.22, 0.90)
        met = np.clip(0.82 * gmask, 0.0, 0.88)
        orm = np.stack([sorm[..., 0], rough, met], axis=-1)
        _save_png(bc, bc_p, linear=False)
        _save_png(sn, n_p, linear=True)
        _save_png(orm, orm_p, linear=True)
    out_map[mat_id] = {"BC": bc_p, "N": n_p, "ORM": orm_p}

    # 20: Leaded Architectural Window Glass (dark mullioned glass with subtle warm candle interior depth!)
    mat_id = "W12_LeadedWindowGlass"
    out_dir = WAVE12_TEX_ROOT / mat_id
    bc_p, n_p, orm_p = out_dir / f"T_W12_{mat_id}_BC.png", out_dir / f"T_W12_{mat_id}_N.png", out_dir / f"T_W12_{mat_id}_ORM.png"
    if force or not (bc_p.is_file() and n_p.is_file() and orm_p.is_file()):
        noise = fbm(305)
        # Warm muted interior depth gradient (darker at top/edges, soft warm amber hint in lower-center)
        glow = np.exp(-(((xx - 0.5) * 1.9) ** 2 + ((v_bot - 0.38) * 2.1) ** 2))
        glass_c = (
            np.array([0.07, 0.09, 0.12], np.float32)[None, None, :] * (1.0 - 0.65 * glow[..., None])
            + np.array([0.34, 0.24, 0.13], np.float32)[None, None, :] * (0.65 * glow[..., None])
        ) * (0.85 + 0.30 * noise[..., None])
        # Lead cames grid (6x8 panes)
        gx = np.abs(((xx * 6.0) % 1.0) - 0.5)
        gy = np.abs(((v_bot * 8.0) % 1.0) - 0.5)
        lead = ((gx > 0.465) | (gy > 0.465)).astype(np.float32)
        bc = glass_c * (1.0 - lead[..., None]) + np.array([0.11, 0.11, 0.12], np.float32)[None, None, :] * lead[..., None]
        h_map = lead * 0.65 + (1.0 - lead) * (0.15 * noise)
        sn_out = _ensure_healthy_normal(_height_to_dx_normal(h_map, strength=2.2))
        rough = np.clip(0.14 * (1.0 - lead) + 0.62 * lead + 0.08 * noise, 0.10, 0.85)
        met = np.clip(0.08 * (1.0 - lead) + 0.72 * lead, 0.0, 0.85)
        ao = np.clip(1.0 - 0.25 * lead, 0.5, 1.0)
        orm = np.stack([ao, rough, met], axis=-1)
        _save_png(bc, bc_p, linear=False)
        _save_png(sn_out, n_p, linear=True)
        _save_png(orm, orm_p, linear=True)
    out_map[mat_id] = {"BC": bc_p, "N": n_p, "ORM": orm_p}

    return out_map


# --------------------------------------------------------------------------- Hero Prop Catalog (42 Assets)
HERO_SPECS: list[dict[str, Any]] = [
    # === WAVE 1 (24 assets) ===
    # baskerville-manor (6)
    {"name": "SM_W12_ManorGraniteWall", "map": "baskerville-manor", "wave": 1, "scale": 0.12, "title": "Dartmoor Granite Manor Facade Bay"},
    {"name": "SM_W12_ManorSlateEave", "map": "baskerville-manor", "wave": 1, "scale": 0.12, "title": "Welsh Slate Roof Eave & Gothic Dormer"},
    {"name": "SM_W12_ManorGatepostPier", "map": "baskerville-manor", "wave": 1, "scale": 0.24, "title": "Carved Granite Gatepost Pier & Iron Lantern"},
    {"name": "SM_W12_HoundStatue", "map": "baskerville-manor", "wave": 1, "scale": 0.26, "title": "Mossy Granite Plinth & Seated Gothic Hound Statue"},
    {"name": "SM_W12_StagTrophy", "map": "baskerville-manor", "wave": 1, "scale": 0.30, "title": "Oak Heraldic Shield & Branching Stag Antlers"},
    {"name": "SM_W12_WroughtIronFence", "map": "baskerville-manor", "wave": 1, "scale": 0.24, "title": "Spear-Tipped Gothic Wrought Iron Fence Bay"},
    # sarpedon (6)
    {"name": "SM_W12_DoricColumnFull", "map": "sarpedon", "wave": 1, "scale": 0.15, "title": "Fluted Greek Marble Doric Column"},
    {"name": "SM_W12_DoricColumnBroken", "map": "sarpedon", "wave": 1, "scale": 0.18, "title": "Weathered Broken Fluted Doric Column & Fallen Drum"},
    {"name": "SM_W12_GreekEntablature", "map": "sarpedon", "wave": 1, "scale": 0.15, "title": "Classical Greek Triglyph Frieze Entablature Beam"},
    {"name": "SM_W12_MedusaStatue", "map": "sarpedon", "wave": 1, "scale": 0.24, "title": "Draped Classical Limestone Medusa Statue on Plinth"},
    {"name": "SM_W12_GreekTerraceSteps", "map": "sarpedon", "wave": 1, "scale": 0.18, "title": "Cyclopean Marble Coastal Terrace Steps & Balustrade"},
    {"name": "SM_W12_AmphoraCluster", "map": "sarpedon", "wave": 1, "scale": 0.30, "title": "Terracotta Greek Amphora Trio"},
    # sherwood-forest (5)
    {"name": "SM_W12_OutlawShelter", "map": "sherwood-forest", "wave": 1, "scale": 0.22, "title": "Rough-Timber Outlaw Lean-To Shelter"},
    {"name": "SM_W12_OutlawCauldron", "map": "sherwood-forest", "wave": 1, "scale": 0.30, "title": "Cast-Iron Cauldron on Tripod Over Hearth Stones"},
    {"name": "SM_W12_ArcheryTarget", "map": "sherwood-forest", "wave": 1, "scale": 0.30, "title": "Coiled Straw Archery Target on Tripod with Arrows"},
    {"name": "SM_W12_HollowLog", "map": "sherwood-forest", "wave": 1, "scale": 0.22, "title": "Mossy Fallen Hollow Oak Log Tunnel"},
    {"name": "SM_W12_CreekFootbridge", "map": "sherwood-forest", "wave": 1, "scale": 0.22, "title": "Weathered Rough-Plank Woodland Creek Footbridge"},
    # soho (7)
    {"name": "SM_W12_VictorianFacade", "map": "soho", "wave": 1, "scale": 0.11, "title": "Soot-Stained London Brick Victorian Terrace Bay"},
    {"name": "SM_W12_VictorianShopfront", "map": "soho", "wave": 1, "scale": 0.14, "title": "Bowed Glazed Victorian Shopfront & Burgundy Awning"},
    {"name": "SM_W12_ThamesWharf", "map": "soho", "wave": 1, "scale": 0.18, "title": "Heavy-Timber Thames Wharf Quay Piling & Cleats"},
    {"name": "SM_W12_ThamesSkiff", "map": "soho", "wave": 1, "scale": 0.26, "title": "Clinker-Built Dark Wooden Thames Rowboat"},
    {"name": "SM_W12_HansomCab", "map": "soho", "wave": 1, "scale": 0.25, "title": "Victorian Black-Lacquered Two-Wheel Hansom Cab"},
    {"name": "SM_W12_LondonBollard", "map": "soho", "wave": 1, "scale": 0.30, "title": "Low Cast-Iron Victorian Street Bollard (<=22 UU)"},
    {"name": "SM_W12_VictorianPostbox", "map": "soho", "wave": 1, "scale": 0.30, "title": "Red Cast-Iron VR Victorian Pillar Postbox"},
    # === WAVE 2 (18 assets) ===
    # azuchi-castle (5)
    {"name": "SM_W12_IshigakiWall", "map": "azuchi-castle", "wave": 2, "scale": 0.15, "title": "Sloped Cyclopean Battered Japanese Ishigaki Stone Wall"},
    {"name": "SM_W12_KawaraEave", "map": "azuchi-castle", "wave": 2, "scale": 0.14, "title": "Curved Kawara Tiled Roof Corner & Gold Shachihoko Finial"},
    {"name": "SM_W12_ShojiScreen", "map": "azuchi-castle", "wave": 2, "scale": 0.25, "title": "Hinoki Cedar Lattice Shoji Sliding Screen Frame"},
    {"name": "SM_W12_IshiDoro", "map": "azuchi-castle", "wave": 2, "scale": 0.28, "title": "Carved Mossy Granite Japanese Ishi-Doro Garden Lantern"},
    {"name": "SM_W12_ToriiGate", "map": "azuchi-castle", "wave": 2, "scale": 0.18, "title": "Vermilion Lacquered Japanese Torii Gate"},
    # venice (4)
    {"name": "SM_W12_VeniceBridge", "map": "venice", "wave": 2, "scale": 0.16, "title": "Arched Istrian Stone Venetian Canal Footbridge"},
    {"name": "SM_W12_Gondola", "map": "venice", "wave": 2, "scale": 0.22, "title": "Lacquered Black Venetian Gondola with Steel Ferro Prow"},
    {"name": "SM_W12_PalazzoFacade", "map": "venice", "wave": 2, "scale": 0.11, "title": "Ochre-Terracotta Venetian Gothic Palazzo Facade Bay"},
    {"name": "SM_W12_CanalPali", "map": "venice", "wave": 2, "scale": 0.24, "title": "Clustered Striped Timber Venetian Canal Mooring Pali"},
    # globe-theatre (3)
    {"name": "SM_W12_TudorGallery", "map": "globe-theatre", "wave": 2, "scale": 0.12, "title": "Elizabethan Half-Timbered Globe Amphitheatre Gallery Wall"},
    {"name": "SM_W12_GlobeCanopy", "map": "globe-theatre", "wave": 2, "scale": 0.14, "title": "Painted Elizabethan Stage Canopy 'Heavens' & Columns"},
    {"name": "SM_W12_TheatreBench", "map": "globe-theatre", "wave": 2, "scale": 0.28, "title": "Weathered Oak Elizabethan Playhouse Gallery Bench"},
    # yukon (3)
    {"name": "SM_W12_CoveredWagon", "map": "yukon", "wave": 2, "scale": 0.22, "title": "Weathered Timber Conestoga Pioneer Covered Wagon"},
    {"name": "SM_W12_CanyonRidgeRock", "map": "yukon", "wave": 2, "scale": 0.18, "title": "Stratified Dark Yukon Granite Canyon Ridge Outcrop"},
    {"name": "SM_W12_GoldSluice", "map": "yukon", "wave": 2, "scale": 0.25, "title": "Klondike Wooden Gold-Panning Sluice & Split-Rail Corral"},
    # yukon-1900 (3)
    {"name": "SM_W12_RailTrestle", "map": "yukon-1900", "wave": 2, "scale": 0.16, "title": "Heavy-Timber Klondike Narrow-Gauge Mine Rail Trestle"},
    {"name": "SM_W12_OreCart", "map": "yukon-1900", "wave": 2, "scale": 0.30, "title": "Riveted Iron-and-Timber Mining Ore Cart with Ore"},
    {"name": "SM_W12_LogCabinBay", "map": "yukon-1900", "wave": 2, "scale": 0.14, "title": "Notched Rough-Hewn Spruce Log Cabin Facade Bay"},
]


# --------------------------------------------------------------------------- Blender Procedural Builders
def run_blender_worker_main(argv: list[str]) -> int:
    import bmesh  # type: ignore
    import bpy  # type: ignore
    from mathutils import Euler, Matrix, Vector  # type: ignore

    parser = argparse.ArgumentParser()
    parser.add_argument("--blender-worker", required=True, type=Path)
    args = parser.parse_args(argv)
    job = json.loads(args.blender_worker.read_text(encoding="utf-8"))
    spec = job["spec"]
    result_path = Path(job["result_path"])
    skip_render = bool(job.get("skip_render", False))

    def load_spc() -> dict[str, Any]:
        body = SPC_PATH.read_text(encoding="utf-8").rstrip()
        ns: dict[str, Any] = {"__file__": str(SPC_PATH), "__name__": "static_prop_candidate_um"}
        exec(compile(body[: body.rfind("main()")], str(SPC_PATH), "exec"), ns)
        return ns

    SPC = load_spc()
    preset = json.loads(PRESET_PATH.read_text(encoding="utf-8"))
    name = spec["name"]
    asset_dir = HERO_OUT_ROOT / name
    thumb_dir = OUT_ROOT / "previews" / "thumbs"
    asset_dir.mkdir(parents=True, exist_ok=True)
    thumb_dir.mkdir(parents=True, exist_ok=True)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0

    # --- Material Manager (binds real 2K DirectX PBR sets with GL-flipped preview normals)
    mat_slots: list[str] = []
    mat_objs: list[Any] = []
    mat_tex_records: list[dict[str, Any]] = []
    mat_index_map: dict[str, int] = {}

    def get_mat_idx(slot_key: str, *pbr_candidates: str, tile_m: float = 1.2) -> int:
        if slot_key in mat_index_map:
            return mat_index_map[slot_key]
        pbr = resolve_base_pbr(*pbr_candidates)
        idx = len(mat_objs)
        mat_name = f"M_{slot_key}"
        mat = bpy.data.materials.new(mat_name)
        mat.use_nodes = True
        nodes, links = mat.node_tree.nodes, mat.node_tree.links
        bsdf = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")

        t_bc = nodes.new("ShaderNodeTexImage")
        t_bc.image = bpy.data.images.load(str(pbr["BC"]), check_existing=True)
        t_bc.image.colorspace_settings.name = "sRGB"

        t_orm = nodes.new("ShaderNodeTexImage")
        t_orm.image = bpy.data.images.load(str(pbr["ORM"]), check_existing=True)
        t_orm.image.colorspace_settings.name = "Non-Color"
        sep = nodes.new("ShaderNodeSeparateColor")
        links.new(t_orm.outputs["Color"], sep.inputs["Color"])
        # Subtle AO multiply in preview for rich architectural crevice read
        mix_ao = nodes.new("ShaderNodeMix")
        mix_ao.data_type = "RGBA"
        mix_ao.blend_type = "MULTIPLY"
        mix_ao.inputs["Factor"].default_value = 0.40
        links.new(t_bc.outputs["Color"], mix_ao.inputs["A"])
        links.new(sep.outputs["Red"], mix_ao.inputs["B"])
        links.new(mix_ao.outputs["Result"], bsdf.inputs["Base Color"])
        links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
        links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

        t_n = nodes.new("ShaderNodeTexImage")
        t_n.image = bpy.data.images.load(str(pbr["N"]), check_existing=True)
        t_n.image.colorspace_settings.name = "Non-Color"
        sepn = nodes.new("ShaderNodeSeparateColor")
        inv = nodes.new("ShaderNodeMath")
        inv.operation = "SUBTRACT"
        inv.inputs[0].default_value = 1.0
        comb = nodes.new("ShaderNodeCombineColor")
        nmap = nodes.new("ShaderNodeNormalMap")
        nmap.inputs["Strength"].default_value = 1.0
        links.new(t_n.outputs["Color"], sepn.inputs["Color"])
        links.new(sepn.outputs["Red"], comb.inputs["Red"])
        links.new(sepn.outputs["Green"], inv.inputs[1])
        links.new(inv.outputs[0], comb.inputs["Green"])
        links.new(sepn.outputs["Blue"], comb.inputs["Blue"])
        links.new(comb.outputs["Color"], nmap.inputs["Color"])
        links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

        mat_index_map[slot_key] = idx
        mat_slots.append(mat_name)
        mat_objs.append(mat)
        for kind in ("BC", "N", "ORM"):
            p = pbr[kind]
            mat_tex_records.append({
                "slot": mat_name,
                "kind": kind,
                "path": rel_posix(p),
                "width": TARGET_TEX_SIZE,
                "height": TARGET_TEX_SIZE,
                "channels": 3,
                "colorspace": "sRGB" if kind == "BC" else "Linear",
                "sha256": sha256_file(p),
                "bytes": p.stat().st_size,
            })
        return idx

    # --- Clean BMesh Architectural & Organic Geometry Builder
    class Builder:
        def __init__(self) -> None:
            self.bm = bmesh.new()
            self.uv_layer = self.bm.loops.layers.uv.verify()

        def _finish_new_faces(
            self,
            faces: list[Any],
            mat_idx: int,
            *,
            smooth: bool = False,
            tile_m: float = 1.2,
            uv_mode: str = "box",
            uv_bounds: tuple[Vector, Vector] | None = None,
        ) -> None:
            faces = [f for f in faces if f.is_valid]
            if not faces:
                return
            bmesh.ops.recalc_face_normals(self.bm, faces=faces)
            for f in faces:
                f.material_index = mat_idx
                f.smooth = smooth
            if uv_mode == "box":
                inv_t = 1.0 / max(tile_m, 0.05)
                for f in faces:
                    n = f.normal
                    ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
                    for lp in f.loops:
                        co = lp.vert.co
                        if az >= ax and az >= ay:
                            lp[self.uv_layer].uv = (co.x * inv_t, co.y * inv_t)
                        elif ax >= ay:
                            lp[self.uv_layer].uv = (co.y * inv_t, co.z * inv_t)
                        else:
                            lp[self.uv_layer].uv = (co.x * inv_t, co.z * inv_t)
            elif uv_mode == "planar_xy" and uv_bounds is not None:
                lo, hi = uv_bounds
                dx = max(hi.x - lo.x, 1e-4)
                dy = max(hi.y - lo.y, 1e-4)
                for f in faces:
                    for lp in f.loops:
                        co = lp.vert.co
                        lp[self.uv_layer].uv = ((co.x - lo.x) / dx, (co.y - lo.y) / dy)
            elif uv_mode == "planar_xz" and uv_bounds is not None:
                lo, hi = uv_bounds
                dx = max(hi.x - lo.x, 1e-4)
                dz = max(hi.z - lo.z, 1e-4)
                for f in faces:
                    for lp in f.loops:
                        co = lp.vert.co
                        lp[self.uv_layer].uv = ((co.x - lo.x) / dx, (co.z - lo.z) / dz)
            elif uv_mode == "cyl_z" and uv_bounds is not None:
                ctr, span = uv_bounds
                z0, zh = ctr.z, max(span.z, 1e-4)
                for f in faces:
                    for lp in f.loops:
                        co = lp.vert.co
                        ang = (math.atan2(co.y - ctr.y, co.x - ctr.x) / (2.0 * math.pi)) + 0.5
                        lp[self.uv_layer].uv = (ang, (co.z - z0) / zh)

        def add_box(
            self,
            size: tuple[float, float, float],
            center: tuple[float, float, float] = (0.0, 0.0, 0.0),
            *,
            mat: int = 0,
            bevel: float = 0.015,
            rot_deg: tuple[float, float, float] = (0.0, 0.0, 0.0),
            tile_m: float = 1.2,
            uv_mode: str = "box",
            smooth: bool = False,
        ) -> list[Any]:
            sx, sy, sz = size
            prev_faces = set(self.bm.faces)
            tf = (
                Matrix.Translation(Vector(center))
                @ Euler([math.radians(a) for a in rot_deg], "XYZ").to_matrix().to_4x4()
                @ Matrix.Diagonal((sx, sy, sz, 1.0))
            )
            ret = bmesh.ops.create_cube(self.bm, size=1.0, matrix=tf)
            verts = ret["verts"]
            edges = list({e for v in verts for e in v.link_edges})
            if bevel > 0.0:
                b_lim = min(bevel, min(sx, sy, sz) * 0.28)
                if b_lim > 1e-4:
                    bmesh.ops.bevel(
                        self.bm,
                        geom=edges,
                        offset=b_lim,
                        offset_type="OFFSET",
                        segments=1,
                        profile=0.5,
                        affect="EDGES",
                        clamp_overlap=True,
                    )
            faces = [f for f in self.bm.faces if f not in prev_faces and f.is_valid]
            lo = Vector((center[0] - sx * 0.5, center[1] - sy * 0.5, center[2] - sz * 0.5))
            hi = Vector((center[0] + sx * 0.5, center[1] + sy * 0.5, center[2] + sz * 0.5))
            self._finish_new_faces(faces, mat, smooth=smooth, tile_m=tile_m, uv_mode=uv_mode, uv_bounds=(lo, hi))
            return faces

        def add_cyl(
            self,
            r1: float,
            r2: float,
            depth: float,
            center: tuple[float, float, float] = (0.0, 0.0, 0.0),
            *,
            segs: int = 20,
            mat: int = 0,
            rot_deg: tuple[float, float, float] = (0.0, 0.0, 0.0),
            tile_m: float = 1.0,
            uv_mode: str = "box",
            smooth: bool = True,
            cap_ends: bool = True,
        ) -> list[Any]:
            tf = (
                Matrix.Translation(Vector(center))
                @ Euler([math.radians(a) for a in rot_deg], "XYZ").to_matrix().to_4x4()
            )
            ret = bmesh.ops.create_cone(
                self.bm,
                cap_ends=cap_ends,
                cap_tris=False,
                segments=segs,
                radius1=r1,
                radius2=r2,
                depth=depth,
                matrix=tf,
            )
            verts = ret["verts"]
            faces = list({f for v in verts for f in v.link_faces})
            ctr = Vector((center[0], center[1], center[2] - depth * 0.5))
            span = Vector((max(r1, r2) * 2.0, max(r1, r2) * 2.0, depth))
            self._finish_new_faces(faces, mat, smooth=smooth, tile_m=tile_m, uv_mode=uv_mode, uv_bounds=(ctr, span))
            return faces

        def add_sphere(
            self,
            radius: float,
            center: tuple[float, float, float],
            *,
            scale: tuple[float, float, float] = (1.0, 1.0, 1.0),
            rot_deg: tuple[float, float, float] = (0.0, 0.0, 0.0),
            u_segs: int = 16,
            v_segs: int = 10,
            mat: int = 0,
            tile_m: float = 0.8,
            smooth: bool = True,
        ) -> list[Any]:
            tf = (
                Matrix.Translation(Vector(center))
                @ Euler([math.radians(a) for a in rot_deg], "XYZ").to_matrix().to_4x4()
                @ Matrix.Diagonal((scale[0], scale[1], scale[2], 1.0))
            )
            ret = bmesh.ops.create_uvsphere(self.bm, u_segments=u_segs, v_segments=v_segs, radius=radius, matrix=tf)
            faces = list({f for v in ret["verts"] for f in v.link_faces})
            self._finish_new_faces(faces, mat, smooth=smooth, tile_m=tile_m)
            return faces

        def add_lathe(
            self,
            profile: list[tuple[float, float]],
            center: tuple[float, float, float] = (0.0, 0.0, 0.0),
            *,
            segs: int = 24,
            mat: int = 0,
            tile_m: float = 0.8,
            smooth: bool = True,
            flute_count: int = 0,
            flute_depth: float = 0.0,
            rot_deg: tuple[float, float, float] = (0.0, 0.0, 0.0),
            cap_bottom: bool = True,
            cap_top: bool = True,
        ) -> list[Any]:
            """Create a revolution solid from [(radius, z), ...]. Supports classical concave fluting!"""
            tf = (
                Matrix.Translation(Vector(center))
                @ Euler([math.radians(a) for a in rot_deg], "XYZ").to_matrix().to_4x4()
            )
            rings: list[list[Any]] = []
            eff_segs = segs if flute_count == 0 else flute_count * 4
            for r, z in profile:
                ring = []
                for i in range(eff_segs):
                    ang = 2.0 * math.pi * i / float(eff_segs)
                    rr = r
                    if flute_count > 0 and flute_depth > 0.0:
                        # Sharp arris + concave flute channel
                        phase = (i % 4) / 4.0
                        flute_f = math.sin(phase * math.pi)
                        rr = max(0.005, r - flute_depth * flute_f)
                    pt = tf @ Vector((rr * math.cos(ang), rr * math.sin(ang), z))
                    ring.append(self.bm.verts.new(pt))
                rings.append(ring)
            faces: list[Any] = []
            for ri in range(len(rings) - 1):
                r0, r1 = rings[ri], rings[ri + 1]
                for i in range(eff_segs):
                    j = (i + 1) % eff_segs
                    try:
                        faces.append(self.bm.faces.new((r0[i], r0[j], r1[j], r1[i])))
                    except ValueError:
                        pass
            if cap_bottom and profile[0][0] > 1e-4:
                try:
                    faces.append(self.bm.faces.new(list(reversed(rings[0]))))
                except ValueError:
                    pass
            if cap_top and profile[-1][0] > 1e-4:
                try:
                    faces.append(self.bm.faces.new(rings[-1]))
                except ValueError:
                    pass
            self._finish_new_faces(faces, mat, smooth=smooth, tile_m=tile_m)
            return faces

        def add_loft_tube(
            self,
            points: list[tuple[float, float, float]],
            radii: list[float] | list[tuple[float, float]],
            *,
            segs: int = 12,
            mat: int = 0,
            tile_m: float = 0.8,
            smooth: bool = True,
            cap_ends: bool = True,
        ) -> list[Any]:
            """Loft an organic/curved tube along 3D polyline with circular or elliptical radii."""
            pts = [Vector(p) for p in points]
            rings: list[list[Any]] = []
            n_pts = len(pts)
            for idx, p in enumerate(pts):
                if idx == 0:
                    tang = (pts[1] - pts[0]).normalized()
                elif idx == n_pts - 1:
                    tang = (pts[-1] - pts[-2]).normalized()
                else:
                    tang = (pts[idx + 1] - pts[idx - 1]).normalized()
                if tang.length < 1e-5:
                    tang = Vector((0.0, 0.0, 1.0))
                up = Vector((0.0, 0.0, 1.0)) if abs(tang.z) < 0.92 else Vector((1.0, 0.0, 0.0))
                side = tang.cross(up).normalized()
                ortho = side.cross(tang).normalized()
                rad = radii[idx]
                rx, ry = (rad[0], rad[1]) if isinstance(rad, (tuple, list)) else (rad, rad)
                ring = []
                for k in range(segs):
                    ang = 2.0 * math.pi * k / float(segs)
                    v_pt = p + side * (rx * math.cos(ang)) + ortho * (ry * math.sin(ang))
                    ring.append(self.bm.verts.new(v_pt))
                rings.append(ring)
            faces: list[Any] = []
            for ri in range(n_pts - 1):
                r0, r1 = rings[ri], rings[ri + 1]
                for k in range(segs):
                    nk = (k + 1) % segs
                    try:
                        faces.append(self.bm.faces.new((r0[k], r0[nk], r1[nk], r1[k])))
                    except ValueError:
                        pass
            if cap_ends:
                try:
                    faces.append(self.bm.faces.new(list(reversed(rings[0]))))
                except ValueError:
                    pass
                try:
                    faces.append(self.bm.faces.new(rings[-1]))
                except ValueError:
                    pass
            self._finish_new_faces(faces, mat, smooth=smooth, tile_m=tile_m)
            return faces

        def add_extruded_poly_y(
            self,
            pts_xz: list[tuple[float, float]],
            y0: float,
            y1: float,
            *,
            mat: int = 0,
            tile_m: float = 1.2,
            smooth: bool = False,
        ) -> list[Any]:
            """Extrude a 2D (x, z) polygon cleanly along Y from y0 to y1."""
            front = [self.bm.verts.new(Vector((x, y0, z))) for x, z in pts_xz]
            back = [self.bm.verts.new(Vector((x, y1, z))) for x, z in pts_xz]
            faces: list[Any] = []
            n = len(pts_xz)
            try:
                faces.append(self.bm.faces.new(front))
            except ValueError:
                pass
            try:
                faces.append(self.bm.faces.new(list(reversed(back))))
            except ValueError:
                pass
            for i in range(n):
                j = (i + 1) % n
                try:
                    faces.append(self.bm.faces.new((front[i], back[i], back[j], front[j])))
                except ValueError:
                    pass
            self._finish_new_faces(faces, mat, smooth=smooth, tile_m=tile_m)
            return faces

        def add_extruded_poly_x(
            self,
            pts_yz: list[tuple[float, float]],
            x0: float,
            x1: float,
            *,
            mat: int = 0,
            tile_m: float = 1.2,
            smooth: bool = False,
        ) -> list[Any]:
            """Extrude a 2D (y, z) profile cleanly along X from x0 to x1."""
            left = [self.bm.verts.new(Vector((x0, y, z))) for y, z in pts_yz]
            right = [self.bm.verts.new(Vector((x1, y, z))) for y, z in pts_yz]
            faces: list[Any] = []
            n = len(pts_yz)
            try:
                faces.append(self.bm.faces.new(list(reversed(left))))
            except ValueError:
                pass
            try:
                faces.append(self.bm.faces.new(right))
            except ValueError:
                pass
            for i in range(n):
                j = (i + 1) % n
                try:
                    faces.append(self.bm.faces.new((left[i], left[j], right[j], right[i])))
                except ValueError:
                    pass
            self._finish_new_faces(faces, mat, smooth=smooth, tile_m=tile_m)
            return faces

        def add_spoked_wheel(
            self,
            center: tuple[float, float, float],
            radius: float,
            width: float,
            *,
            spokes: int = 12,
            mat_wood: int,
            mat_iron: int,
            axis: str = "X",
        ) -> None:
            cx, cy, cz = center
            rot = (0.0, 90.0, 0.0) if axis == "X" else (90.0, 0.0, 0.0)
            # Outer iron tire + wooden felloe ring built as segmented ring
            segs = 28
            r_in = radius * 0.85
            r_mid = radius * 0.96
            for r_a, r_b, m_i, w_f in ((r_in, r_mid, mat_wood, width), (r_mid, radius, mat_iron, width * 1.06)):
                ring_v0, ring_v1, ring_v2, ring_v3 = [], [], [], []
                for i in range(segs):
                    ang = 2.0 * math.pi * i / float(segs)
                    ca, sa = math.cos(ang), math.sin(ang)
                    if axis == "X":
                        ring_v0.append(self.bm.verts.new(Vector((cx - w_f * 0.5, cy + r_a * ca, cz + r_a * sa))))
                        ring_v1.append(self.bm.verts.new(Vector((cx + w_f * 0.5, cy + r_a * ca, cz + r_a * sa))))
                        ring_v2.append(self.bm.verts.new(Vector((cx + w_f * 0.5, cy + r_b * ca, cz + r_b * sa))))
                        ring_v3.append(self.bm.verts.new(Vector((cx - w_f * 0.5, cy + r_b * ca, cz + r_b * sa))))
                    else:
                        ring_v0.append(self.bm.verts.new(Vector((cx + r_a * ca, cy - w_f * 0.5, cz + r_a * sa))))
                        ring_v1.append(self.bm.verts.new(Vector((cx + r_a * ca, cy + w_f * 0.5, cz + r_a * sa))))
                        ring_v2.append(self.bm.verts.new(Vector((cx + r_b * ca, cy + w_f * 0.5, cz + r_b * sa))))
                        ring_v3.append(self.bm.verts.new(Vector((cx + r_b * ca, cy - w_f * 0.5, cz + r_b * sa))))
                faces = []
                for i in range(segs):
                    j = (i + 1) % segs
                    for quad in (
                        (ring_v0[i], ring_v0[j], ring_v1[j], ring_v1[i]),
                        (ring_v1[i], ring_v1[j], ring_v2[j], ring_v2[i]),
                        (ring_v2[i], ring_v2[j], ring_v3[j], ring_v3[i]),
                        (ring_v3[i], ring_v3[j], ring_v0[j], ring_v0[i]),
                    ):
                        try:
                            faces.append(self.bm.faces.new(quad))
                        except ValueError:
                            pass
                self._finish_new_faces(faces, m_i, smooth=True, tile_m=0.6)
            # Hub + iron hub band
            self.add_cyl(radius * 0.16, radius * 0.14, width * 2.1, center, segs=16, mat=mat_wood, rot_deg=rot)
            self.add_cyl(radius * 0.175, radius * 0.175, width * 0.55, center, segs=16, mat=mat_iron, rot_deg=rot)
            # Radial spokes
            sp_r = max(0.014, radius * 0.036)
            for k in range(spokes):
                ang = 2.0 * math.pi * k / float(spokes)
                ca, sa = math.cos(ang), math.sin(ang)
                if axis == "X":
                    p0 = (cx, cy + radius * 0.13 * ca, cz + radius * 0.13 * sa)
                    p1 = (cx, cy + r_in * 1.02 * ca, cz + r_in * 1.02 * sa)
                else:
                    p0 = (cx + radius * 0.13 * ca, cy, cz + radius * 0.13 * sa)
                    p1 = (cx + r_in * 1.02 * ca, cy, cz + r_in * 1.02 * sa)
                self.add_loft_tube([p0, p1], [sp_r * 1.15, sp_r * 0.85], segs=8, mat=mat_wood, smooth=True)

        def add_displaced_rock(
            self,
            center: tuple[float, float, float],
            radii: tuple[float, float, float],
            *,
            mat: int,
            seed: int = 1,
            strata: float = 0.0,
            subdiv: int = 3,
            flat_bottom: bool = True,
        ) -> None:
            ret = bmesh.ops.create_icosphere(self.bm, subdivisions=subdiv, radius=1.0)
            verts = ret["verts"]
            rng = np.random.default_rng(seed)
            # Random plane cuts / frequency vectors for sharp geological rock facets
            freqs = rng.uniform(1.2, 3.6, size=(6, 3))
            phases = rng.uniform(0.0, 6.28, size=6)
            amps = rng.uniform(0.06, 0.18, size=6)
            cx, cy, cz = center
            rx, ry, rz = radii
            for v in verts:
                p = v.co.copy()
                disp = 1.0
                for k in range(6):
                    val = math.sin(p.x * freqs[k, 0] + p.y * freqs[k, 1] + p.z * freqs[k, 2] + phases[k])
                    disp += amps[k] * val
                if strata > 0.0:
                    # Crisp horizontal/tilted geological strata shelves
                    st = math.sin((p.z * 7.5 + p.x * 1.4) * math.pi)
                    disp += strata * (0.14 * (1.0 if st > 0 else -0.6) + 0.06 * st)
                v.co = Vector((cx + p.x * rx * disp, cy + p.y * ry * disp, cz + p.z * rz * disp))
                if flat_bottom and v.co.z < cz - rz * 0.62:
                    v.co.z = cz - rz * 0.62
            faces = list({f for v in verts for f in v.link_faces})
            self._finish_new_faces(faces, mat, smooth=False, tile_m=1.4)

    b = Builder()

    # =========================================================================
    # WAVE 1: BASKERVILLE MANOR (6)
    # =========================================================================
    if name == "SM_W12_ManorGraniteWall":
        m_stone = get_mat_idx("GraniteWall", "W12_DartmoorGranite", "stone_wall", "Rock028")
        m_quoin = get_mat_idx("GraniteTrim", "W12_MossyGraniteStatue", "stone_wall", "Concrete034")
        m_glass = get_mat_idx("LeadedGlass", "W12_LeadedWindowGlass")
        m_iron = get_mat_idx("WroughtIron", "W12_DarkWroughtIron")
        # Stepped chamfered base plinth
        b.add_box((4.46, 0.86, 0.62), (0, 0, 0.31), mat=m_quoin, bevel=0.03, tile_m=1.4)
        b.add_box((4.40, 0.78, 0.18), (0, 0, 0.71), mat=m_quoin, bevel=0.025, tile_m=1.4)
        # Main masonry wall (split around twin recessed Gothic mullioned windows)
        b.add_box((4.30, 0.62, 1.05), (0, 0.04, 1.32), mat=m_stone, bevel=0.02, tile_m=1.6)
        b.add_box((0.92, 0.62, 2.25), (-1.69, 0.04, 2.95), mat=m_stone, bevel=0.02, tile_m=1.6)
        b.add_box((0.76, 0.62, 2.25), (0.0, 0.04, 2.95), mat=m_stone, bevel=0.02, tile_m=1.6)
        b.add_box((0.92, 0.62, 2.25), (1.69, 0.04, 2.95), mat=m_stone, bevel=0.02, tile_m=1.6)
        b.add_box((4.30, 0.62, 0.92), (0, 0.04, 4.52), mat=m_stone, bevel=0.02, tile_m=1.6)
        # Back wall closing window recesses cleanly
        b.add_box((4.24, 0.22, 4.20), (0, 0.24, 2.86), mat=m_stone, bevel=0.01, tile_m=1.6)
        # Twin recessed Gothic mullioned windows with sills, stone mullions, pointed hood mould & leaded glass
        for wx in (-0.82, 0.82):
            b.add_box((1.06, 0.34, 0.14), (wx, -0.24, 1.86), mat=m_quoin, bevel=0.02)
            b.add_box((0.90, 0.06, 2.08), (wx, 0.06, 2.96), mat=m_glass, bevel=0.005, uv_mode="planar_xz")
            # Stone outer jambs + central vertical mullion + horizontal transom
            for jx in (wx - 0.44, wx + 0.44):
                b.add_box((0.12, 0.28, 2.15), (jx, -0.14, 2.98), mat=m_quoin, bevel=0.015)
            b.add_box((0.08, 0.22, 2.05), (wx, -0.06, 2.96), mat=m_quoin, bevel=0.012)
            b.add_box((0.88, 0.22, 0.09), (wx, -0.06, 3.24), mat=m_quoin, bevel=0.012)
            # Pointed Gothic hood-mould arch lintel
            b.add_extruded_poly_y(
                [(wx - 0.54, 3.96), (wx, 4.38), (wx + 0.54, 3.96), (wx + 0.44, 3.86), (wx, 4.22), (wx - 0.44, 3.86)],
                -0.36, 0.02, mat=m_quoin, tile_m=1.0,
            )
            # Iron window security grille bars
            for bx in (wx - 0.22, wx + 0.22):
                b.add_cyl(0.014, 0.014, 1.98, (bx, -0.12, 2.96), segs=8, mat=m_iron)
        # Alternating protruding ashlar corner quoins on left & right edges
        for qi in range(11):
            qz = 0.98 + qi * 0.37
            qw = 0.46 if qi % 2 == 0 else 0.30
            b.add_box((qw, 0.72, 0.33), (-2.18 + qw * 0.5, 0.02, qz), mat=m_quoin, bevel=0.02, tile_m=1.2)
            b.add_box((qw, 0.72, 0.33), (2.18 - qw * 0.5, 0.02, qz), mat=m_quoin, bevel=0.02, tile_m=1.2)
        # Stringcourse belt & corbeled crenellated Gothic parapet cornice
        b.add_box((4.48, 0.80, 0.14), (0, -0.02, 4.18), mat=m_quoin, bevel=0.02)
        b.add_box((4.54, 0.88, 0.22), (0, -0.04, 4.98), mat=m_quoin, bevel=0.03)
        for ci in range(-4, 5):
            b.add_box((0.18, 0.22, 0.22), (ci * 0.50, -0.34, 4.78), mat=m_quoin, bevel=0.015)
        for mi in range(-2, 3):
            b.add_box((0.58, 0.44, 0.36), (mi * 0.94, -0.10, 5.24), mat=m_quoin, bevel=0.025)

    elif name == "SM_W12_ManorSlateEave":
        m_slate = get_mat_idx("WelshSlate", "RoofingTiles001", "RoofingTiles005", "roof_slates_02")
        m_stone = get_mat_idx("GraniteWall", "W12_DartmoorGranite", "stone_wall")
        m_wood = get_mat_idx("DarkOak", "W12_DarkOakTimber")
        m_glass = get_mat_idx("LeadedGlass", "W12_LeadedWindowGlass")
        m_iron = get_mat_idx("WroughtIron", "W12_DarkWroughtIron")
        # Steeply pitched Welsh slate roof slope (4.6m wide, rising from front -Y to back +Y)
        b.add_extruded_poly_x(
            [(-1.25, 0.32), (1.15, 2.62), (1.28, 2.62), (1.28, 0.16), (-1.12, 0.16)],
            -2.30, 2.30, mat=m_slate, tile_m=1.4,
        )
        # Stepped overlapping ridge & eave slate fascia
        b.add_box((4.66, 0.24, 0.20), (0, 1.18, 2.68), mat=m_stone, bevel=0.03)
        b.add_box((4.64, 0.18, 0.24), (0, -1.16, 0.26), mat=m_wood, bevel=0.015)
        # Carved eaves timber corbels & cast-iron rainwater gutter
        for cx in np.linspace(-2.05, 2.05, 9):
            b.add_box((0.14, 0.36, 0.24), (float(cx), -0.96, 0.12), mat=m_wood, bevel=0.012)
        b.add_cyl(0.075, 0.075, 4.68, (0, -1.28, 0.24), segs=12, mat=m_iron, rot_deg=(0, 90, 0))
        # Central projecting Gothic gabled dormer
        b.add_box((1.48, 1.30, 1.24), (0, -0.32, 1.02), mat=m_stone, bevel=0.025, tile_m=1.2)
        # Dormer pitched roof + overhanging Gothic bargeboards
        b.add_extruded_poly_y(
            [(-0.96, 1.54), (0.0, 2.48), (0.96, 1.54), (0.82, 1.44), (0.0, 2.26), (-0.82, 1.44)],
            -1.12, 0.56, mat=m_slate, tile_m=1.1,
        )
        b.add_extruded_poly_y(
            [(-0.98, 1.52), (0.0, 2.52), (0.98, 1.52), (0.88, 1.46), (0.0, 2.36), (-0.88, 1.46)],
            -1.18, -1.04, mat=m_wood, tile_m=0.8,
        )
        # Dormer leaded casement window + mullions + stone sill
        b.add_box((0.94, 0.10, 0.96), (0, -0.96, 1.06), mat=m_glass, bevel=0.005, uv_mode="planar_xz")
        b.add_box((1.14, 0.26, 0.12), (0, -1.02, 0.54), mat=m_stone, bevel=0.02)
        b.add_box((0.08, 0.14, 0.98), (0, -1.00, 1.06), mat=m_wood, bevel=0.01)
        b.add_box((0.96, 0.14, 0.08), (0, -1.00, 1.12), mat=m_wood, bevel=0.01)
        # Spirelet iron finial on dormer gable peak
        b.add_cyl(0.032, 0.010, 0.52, (0, -1.10, 2.66), segs=10, mat=m_iron)
        b.add_sphere(0.065, (0, -1.10, 2.54), mat=m_iron)

    elif name == "SM_W12_ManorGatepostPier":
        m_stone = get_mat_idx("GranitePier", "W12_DartmoorGranite", "stone_wall", "Rock028")
        m_trim = get_mat_idx("GraniteTrim", "W12_MossyGraniteStatue", "stone_wall", "Concrete034")
        m_iron = get_mat_idx("WroughtIron", "W12_DarkWroughtIron")
        m_glass = get_mat_idx("LanternGlass", "W12_LeadedWindowGlass")
        m_brass = get_mat_idx("BrassTrim", "W12_TarnishedBrass")
        # Multi-stepped granite plinth & shaft with recessed Gothic panels
        b.add_box((1.06, 1.06, 0.28), (0, 0, 0.14), mat=m_trim, bevel=0.03)
        b.add_box((0.94, 0.94, 0.22), (0, 0, 0.39), mat=m_trim, bevel=0.025)
        b.add_box((0.82, 0.82, 1.66), (0, 0, 1.33), mat=m_stone, bevel=0.025, tile_m=1.2)
        # Raised corner pilasters creating recessed faces
        for sx in (-0.37, 0.37):
            for sy in (-0.37, 0.37):
                b.add_box((0.14, 0.14, 1.56), (sx, sy, 1.33), mat=m_trim, bevel=0.018)
        # Overhanging moulded capstone cornice & stepped pyramid base
        b.add_box((0.98, 0.98, 0.16), (0, 0, 2.22), mat=m_trim, bevel=0.025)
        b.add_box((1.10, 1.10, 0.14), (0, 0, 2.36), mat=m_trim, bevel=0.03)
        b.add_box((0.76, 0.76, 0.12), (0, 0, 2.49), mat=m_trim, bevel=0.02)
        # Forged wrought-iron scroll pedestal bracket supporting hexagonal lantern
        for ang_d in (45, 135, 225, 315):
            ang = math.radians(ang_d)
            ca, sa = math.cos(ang), math.sin(ang)
            b.add_loft_tube(
                [(0.28 * ca, 0.28 * sa, 2.53), (0.34 * ca, 0.34 * sa, 2.68), (0.16 * ca, 0.16 * sa, 2.78)],
                [0.022, 0.018, 0.020], segs=8, mat=m_iron,
            )
        # Hexagonal iron lantern body + glazed core + tiered spire cap
        b.add_cyl(0.20, 0.24, 0.07, (0, 0, 2.80), segs=6, mat=m_iron, smooth=False)
        b.add_cyl(0.16, 0.21, 0.44, (0, 0, 3.05), segs=6, mat=m_glass, smooth=False)
        for k in range(6):
            ang = k * math.pi / 3.0
            b.add_loft_tube(
                [(0.18 * math.cos(ang), 0.18 * math.sin(ang), 2.82), (0.24 * math.cos(ang), 0.24 * math.sin(ang), 3.28)],
                [0.016, 0.016], segs=6, mat=m_iron,
            )
        b.add_cyl(0.27, 0.04, 0.26, (0, 0, 3.40), segs=6, mat=m_iron, smooth=False)
        b.add_sphere(0.055, (0, 0, 3.55), mat=m_brass)
        b.add_cyl(0.018, 0.004, 0.14, (0, 0, 3.64), segs=8, mat=m_brass)

    elif name == "SM_W12_HoundStatue":
        m_plinth = get_mat_idx("GranitePlinth", "stone_wall", "castle_brick_07")
        m_statue = get_mat_idx("MossyGraniteStatue", "W12_MossyGraniteStatue")
        m_brass = get_mat_idx("BrassPlaque", "W12_TarnishedBrass")
        # Multi-tiered chamfered Dartmoor granite pedestal
        b.add_box((1.06, 1.54, 0.20), (0, 0, 0.10), mat=m_plinth, bevel=0.03)
        b.add_box((0.92, 1.38, 0.56), (0, 0, 0.48), mat=m_plinth, bevel=0.025)
        b.add_box((1.02, 1.48, 0.14), (0, 0, 0.82), mat=m_plinth, bevel=0.03)
        # Engraved brass memorial nameplate on front (-Y)
        b.add_box((0.50, 0.04, 0.24), (0, -0.47, 0.48), mat=m_brass, bevel=0.01)
        # Sculpted seated Gothic Baskerville Hound (facing -Y front, resting cleanly on plinth top Z=0.89)
        z0 = 0.89
        # Muscular seated spine/torso loft from haunches (+Y, low) up to proud deep chest (-Y, high)
        b.add_loft_tube(
            [(0, 0.42, z0 + 0.18), (0, 0.28, z0 + 0.34), (0, 0.06, z0 + 0.56), (0, -0.14, z0 + 0.74), (0, -0.22, z0 + 0.86)],
            [(0.20, 0.17), (0.21, 0.20), (0.20, 0.22), (0.23, 0.24), (0.16, 0.17)],
            segs=16, mat=m_statue, smooth=True,
        )
        # Proud arched muscular neck + skull + long Gothic hound muzzle facing -Y
        b.add_loft_tube(
            [(0, -0.18, z0 + 0.80), (0, -0.25, z0 + 0.98), (0, -0.28, z0 + 1.12)],
            [(0.15, 0.16), (0.12, 0.13), (0.11, 0.12)],
            segs=14, mat=m_statue, smooth=True,
        )
        b.add_sphere(0.145, (0, -0.32, z0 + 1.16), scale=(0.92, 1.18, 0.96), mat=m_statue)
        # Long noble muzzle + lower jaw + nose bridge
        b.add_loft_tube(
            [(0, -0.38, z0 + 1.15), (0, -0.52, z0 + 1.12), (0, -0.60, z0 + 1.10)],
            [(0.095, 0.088), (0.068, 0.066), (0.048, 0.045)],
            segs=12, mat=m_statue, smooth=True,
        )
        b.add_sphere(0.036, (0, -0.61, z0 + 1.11), mat=m_statue)
        # Perked Gothic swept-back ears
        for sx in (-1.0, 1.0):
            b.add_loft_tube(
                [(sx * 0.10, -0.28, z0 + 1.24), (sx * 0.14, -0.23, z0 + 1.36), (sx * 0.13, -0.19, z0 + 1.44)],
                [(0.045, 0.024), (0.030, 0.016), (0.010, 0.008)],
                segs=8, mat=m_statue, smooth=True,
            )
            # Brow ridge
            b.add_sphere(0.042, (sx * 0.068, -0.40, z0 + 1.21), scale=(0.9, 1.2, 0.7), mat=m_statue)
            # Braced straight forelegs & heavy paws resting on plinth
            b.add_loft_tube(
                [(sx * 0.18, -0.18, z0 + 0.72), (sx * 0.17, -0.24, z0 + 0.42), (sx * 0.16, -0.28, z0 + 0.08)],
                [(0.088, 0.095), (0.064, 0.068), (0.056, 0.062)],
                segs=12, mat=m_statue, smooth=True,
            )
            b.add_sphere(0.082, (sx * 0.16, -0.34, z0 + 0.06), scale=(0.95, 1.45, 0.72), mat=m_statue)
            # Tucked muscular haunches & hind paws
            b.add_sphere(0.18, (sx * 0.21, 0.26, z0 + 0.26), scale=(0.82, 1.22, 1.08), mat=m_statue)
            b.add_loft_tube(
                [(sx * 0.24, 0.34, z0 + 0.14), (sx * 0.22, 0.14, z0 + 0.07), (sx * 0.20, 0.02, z0 + 0.06)],
                [0.075, 0.062, 0.068], segs=10, mat=m_statue, smooth=True,
            )
        # Curled hound tail wrapping around right haunch
        b.add_loft_tube(
            [(0.0, 0.46, z0 + 0.14), (0.20, 0.48, z0 + 0.10), (0.32, 0.32, z0 + 0.09), (0.30, 0.12, z0 + 0.12)],
            [0.052, 0.044, 0.036, 0.024], segs=10, mat=m_statue, smooth=True,
        )

    elif name == "SM_W12_StagTrophy":
        m_oak = get_mat_idx("HeraldicOak", "W12_DarkOakTimber")
        m_brass = get_mat_idx("BrassStuds", "W12_TarnishedBrass")
        m_fur = get_mat_idx("StagCoat", "Bark008", "Bark013", "dark_wood")
        m_antler = get_mat_idx("StagAntler", "W12_StagAntlerBone")
        # Stepped beveled Gothic heraldic oak shield plaque standing upright (front -Y)
        shield_pts = [
            (0.0, 0.06), (0.30, 0.24), (0.38, 0.56), (0.36, 0.92),
            (0.18, 0.98), (0.0, 1.02), (-0.18, 0.98), (-0.36, 0.92),
            (-0.38, 0.56), (-0.30, 0.24),
        ]
        b.add_extruded_poly_y(shield_pts, 0.06, 0.16, mat=m_oak, tile_m=0.8)
        shield_inner = [(x * 0.84, 0.08 + (z - 0.06) * 0.88) for x, z in shield_pts]
        b.add_extruded_poly_y(shield_inner, 0.02, 0.07, mat=m_oak, tile_m=0.7)
        # Brass border studs around shield
        for px, pz in shield_pts[::2]:
            b.add_sphere(0.018, (px * 0.91, 0.055, pz), mat=m_brass)
        # Sculpted noble stag neck & deer head projecting forward toward -Y
        b.add_loft_tube(
            [(0, 0.04, 0.42), (0, -0.14, 0.54), (0, -0.26, 0.72), (0, -0.32, 0.82)],
            [(0.16, 0.20), (0.14, 0.16), (0.11, 0.13), (0.10, 0.11)],
            segs=14, mat=m_fur, smooth=True,
        )
        b.add_sphere(0.115, (0, -0.36, 0.84), scale=(0.88, 1.15, 0.92), mat=m_fur)
        b.add_loft_tube(
            [(0, -0.40, 0.83), (0, -0.54, 0.77), (0, -0.62, 0.74)],
            [(0.075, 0.072), (0.052, 0.052), (0.036, 0.034)],
            segs=12, mat=m_fur, smooth=True,
        )
        # Ears + dramatic multi-tine branching stag antlers
        for sx in (-1.0, 1.0):
            b.add_loft_tube(
                [(sx * 0.09, -0.31, 0.88), (sx * 0.18, -0.27, 0.95), (sx * 0.24, -0.25, 0.99)],
                [(0.036, 0.020), (0.032, 0.014), (0.008, 0.006)], segs=8, mat=m_fur, smooth=True,
            )
            # Main antler beam sweeping out, up, and back
            b.add_loft_tube(
                [
                    (sx * 0.05, -0.34, 0.92),
                    (sx * 0.18, -0.30, 1.04),
                    (sx * 0.36, -0.22, 1.18),
                    (sx * 0.50, -0.16, 1.32),
                    (sx * 0.56, -0.12, 1.44),
                ],
                [0.026, 0.022, 0.019, 0.015, 0.007], segs=8, mat=m_antler, smooth=True,
            )
            # Brow tine (forward)
            b.add_loft_tube(
                [(sx * 0.12, -0.32, 0.98), (sx * 0.18, -0.44, 1.06), (sx * 0.16, -0.52, 1.14)],
                [0.016, 0.012, 0.005], segs=6, mat=m_antler, smooth=True,
            )
            # Trez tine (up & forward)
            b.add_loft_tube(
                [(sx * 0.28, -0.26, 1.12), (sx * 0.32, -0.36, 1.24), (sx * 0.30, -0.40, 1.34)],
                [0.016, 0.011, 0.005], segs=6, mat=m_antler, smooth=True,
            )
            # Royal crown fork tines
            b.add_loft_tube(
                [(sx * 0.44, -0.19, 1.26), (sx * 0.40, -0.26, 1.40), (sx * 0.36, -0.28, 1.49)],
                [0.014, 0.010, 0.005], segs=6, mat=m_antler, smooth=True,
            )
            b.add_loft_tube(
                [(sx * 0.48, -0.17, 1.30), (sx * 0.58, -0.24, 1.40), (sx * 0.62, -0.25, 1.48)],
                [0.013, 0.009, 0.005], segs=6, mat=m_antler, smooth=True,
            )

    elif name == "SM_W12_WroughtIronFence":
        m_stone = get_mat_idx("GraniteCurb", "stone_wall", "castle_brick_07")
        m_iron = get_mat_idx("WroughtIron", "W12_DarkWroughtIron")
        # Low Dartmoor granite coping curb wall
        b.add_box((2.82, 0.36, 0.36), (0, 0, 0.18), mat=m_stone, bevel=0.025, tile_m=1.2)
        b.add_box((2.88, 0.42, 0.10), (0, 0, 0.40), mat=m_stone, bevel=0.02, tile_m=1.2)
        # Stout forged corner newel posts with urn finials
        for px in (-1.34, 1.34):
            b.add_box((0.11, 0.11, 1.56), (px, 0, 1.22), mat=m_iron, bevel=0.012)
            b.add_lathe(
                [(0.075, 0.0), (0.045, 0.05), (0.078, 0.13), (0.055, 0.21), (0.012, 0.28)],
                (px, 0, 2.00), segs=12, mat=m_iron,
            )
        # Triple horizontal iron lock-rails
        for rz in (0.62, 1.48, 1.72):
            b.add_box((2.68, 0.045, 0.042), (0, 0, rz), mat=m_iron, bevel=0.006)
        # Closely spaced vertical pickets with sculpted fleur-de-lis spear finials + scroll ring frieze
        pickets = np.linspace(-1.14, 1.14, 13)
        for idx_p, px in enumerate(pickets):
            fx = float(px)
            b.add_cyl(0.015, 0.015, 1.36, (fx, 0, 1.13), segs=8, mat=m_iron)
            # Sculpted Gothic spear tip
            b.add_lathe(
                [(0.016, 0.0), (0.038, 0.045), (0.026, 0.11), (0.004, 0.20)],
                (fx, 0, 1.80), segs=8, mat=m_iron, smooth=False,
            )
            if idx_p < len(pickets) - 1:
                mx = 0.5 * (fx + float(pickets[idx_p + 1]))
                # Decorative forged iron ring between upper rails
                ring_pts = [
                    (mx + 0.068 * math.cos(a), 0.0, 1.60 + 0.068 * math.sin(a))
                    for a in np.linspace(0, 2 * math.pi, 13)
                ]
                b.add_loft_tube(ring_pts, [0.011] * len(ring_pts), segs=6, mat=m_iron, cap_ends=False)

    # =========================================================================
    # WAVE 1: SARPEDON (6)
    # =========================================================================
    elif name == "SM_W12_DoricColumnFull":
        m_marble = get_mat_idx("GreekMarble", "W12_WeatheredGreekMarble", "marble_01")
        # Two-stepped square stylobate plinth
        b.add_box((1.16, 1.16, 0.18), (0, 0, 0.09), mat=m_marble, bevel=0.025)
        b.add_box((1.02, 1.02, 0.14), (0, 0, 0.25), mat=m_marble, bevel=0.02)
        # Classical 20-fluted entasis Doric shaft (slight classical bulge at 1/3 height, tapering to top)
        shaft_prof = []
        for k in range(11):
            t = k / 10.0
            r = 0.42 * (1.0 - 0.19 * t) + 0.016 * math.sin(t * math.pi)
            shaft_prof.append((r, 0.32 + t * 3.72))
        b.add_lathe(shaft_prof, (0, 0, 0), mat=m_marble, flute_count=20, flute_depth=0.026, smooth=False)
        # Necking grooves (annulets) + flared curved echinus cushion
        b.add_lathe(
            [
                (0.335, 4.02), (0.348, 4.06), (0.338, 4.09), (0.352, 4.12),
                (0.415, 4.21), (0.485, 4.30), (0.515, 4.35),
            ],
            (0, 0, 0), segs=28, mat=m_marble, smooth=True,
        )
        # Chamfered square abacus cap slab
        b.add_box((1.10, 1.10, 0.22), (0, 0, 4.46), mat=m_marble, bevel=0.025)

    elif name == "SM_W12_DoricColumnBroken":
        m_marble = get_mat_idx("GreekMarble", "W12_WeatheredGreekMarble", "marble_01")
        # Upright broken lower fluted column stub on stepped plinth (offset slightly left)
        b.add_box((1.14, 1.14, 0.18), (-0.34, 0.10, 0.09), mat=m_marble, bevel=0.025)
        b.add_box((1.00, 1.00, 0.14), (-0.34, 0.10, 0.25), mat=m_marble, bevel=0.02)
        # Fluted stub with sheared diagonal fractured crown
        eff_segs = 80
        rings = []
        for ri, z_base in enumerate((0.32, 0.90, 1.45, 1.92)):
            ring = []
            r_nom = 0.42 - 0.03 * ri
            for i in range(eff_segs):
                ang = 2.0 * math.pi * i / float(eff_segs)
                fl = math.sin(((i % 4) / 4.0) * math.pi)
                rr = r_nom - 0.025 * fl
                z_v = z_base
                if ri == 3:
                    # Jagged diagonal sheared fracture top
                    z_v += 0.24 * math.cos(ang - 0.6) + 0.07 * math.sin(ang * 5.0) + 0.04 * math.cos(ang * 9.0)
                ring.append(b.bm.verts.new(Vector((-0.34 + rr * math.cos(ang), 0.10 + rr * math.sin(ang), z_v))))
            rings.append(ring)
        faces = []
        for ri in range(len(rings) - 1):
            for i in range(eff_segs):
                j = (i + 1) % eff_segs
                faces.append(b.bm.faces.new((rings[ri][i], rings[ri][j], rings[ri + 1][j], rings[ri + 1][i])))
        faces.append(b.bm.faces.new(list(reversed(rings[0]))))
        # Fractured concave/uneven cap center vertex
        top_ctr = b.bm.verts.new(Vector((-0.34, 0.10, 1.96)))
        for i in range(eff_segs):
            j = (i + 1) % eff_segs
            faces.append(b.bm.faces.new((rings[-1][i], rings[-1][j], top_ctr)))
        b._finish_new_faces(faces, m_marble, smooth=False, tile_m=1.0)
        # Fallen fluted column drum resting on ground beside stub
        b.add_lathe(
            [(0.37, -0.52), (0.36, 0.0), (0.35, 0.52)],
            (0.62, -0.22, 0.36), mat=m_marble, flute_count=20, flute_depth=0.024,
            rot_deg=(88.0, 0.0, 28.0), smooth=False,
        )
        # Scattered broken marble chunks around base
        b.add_displaced_rock((0.18, -0.52, 0.13), (0.22, 0.18, 0.14), mat=m_marble, seed=41, subdiv=2)
        b.add_displaced_rock((-0.78, -0.44, 0.11), (0.18, 0.15, 0.12), mat=m_marble, seed=42, subdiv=2)

    elif name == "SM_W12_GreekEntablature":
        m_marble = get_mat_idx("GreekMarble", "W12_WeatheredGreekMarble", "marble_01")
        m_sand = get_mat_idx("GreekSandstone", "seaworn_sandstone_brick", "W12_WeatheredGreekMarble")
        # Architrave beam
        b.add_box((4.40, 0.92, 0.44), (0, 0, 0.22), mat=m_marble, bevel=0.02, tile_m=1.4)
        # Taenia crowning fillet
        b.add_box((4.46, 0.98, 0.08), (0, 0, 0.48), mat=m_marble, bevel=0.015)
        # Recessed frieze core (metopes)
        b.add_box((4.36, 0.86, 0.52), (0, 0, 0.78), mat=m_sand, bevel=0.015, tile_m=1.2)
        # Alternating carved 3-grooved triglyph tablets on both front (-Y) and back (+Y)
        for tx in np.linspace(-1.80, 1.80, 5):
            fx = float(tx)
            for sy in (-0.45, 0.45):
                b.add_box((0.40, 0.08, 0.50), (fx, sy, 0.78), mat=m_marble, bevel=0.008)
                # 3 vertical carved ribs (glyphs)
                for gx in (-0.12, 0.0, 0.12):
                    b.add_box((0.065, 0.04, 0.46), (fx + gx, sy + (0.04 if sy > 0 else -0.04), 0.78), mat=m_marble, bevel=0.005)
                # Regula drop block under taenia
                b.add_box((0.40, 0.06, 0.05), (fx, sy, 0.42), mat=m_marble, bevel=0.005)
        # Overhanging geison cornice + mutule soffit blocks + sloped sima crown
        b.add_box((4.54, 1.14, 0.12), (0, 0, 1.10), mat=m_marble, bevel=0.02)
        for mx in np.linspace(-2.0, 2.0, 9):
            b.add_box((0.28, 1.06, 0.05), (float(mx), 0, 1.02), mat=m_marble, bevel=0.006)
        b.add_box((4.62, 1.24, 0.18), (0, 0, 1.25), mat=m_marble, bevel=0.03)

    elif name == "SM_W12_MedusaStatue":
        m_plinth = get_mat_idx("GreekLimestone", "seaworn_sandstone_brick", "W12_WeatheredGreekMarble")
        m_statue = get_mat_idx("WeatheredMarble", "W12_WeatheredGreekMarble", "marble_01")
        m_brass = get_mat_idx("BronzeTrim", "W12_TarnishedBrass")
        # Classical stepped pedestal plinth
        b.add_box((1.12, 1.12, 0.18), (0, 0, 0.09), mat=m_plinth, bevel=0.025)
        b.add_box((0.92, 0.92, 0.62), (0, 0, 0.49), mat=m_plinth, bevel=0.02)
        b.add_box((1.06, 1.06, 0.14), (0, 0, 0.87), mat=m_plinth, bevel=0.025)
        b.add_box((0.46, 0.04, 0.24), (0, -0.46, 0.49), mat=m_brass, bevel=0.008)
        # Draped Greco-Roman Medusa figure (Z=0.94 to 2.48)
        z0 = 0.94
        # Pleated flowing classical chiton skirt (fluted drapery folds!)
        b.add_lathe(
            [(0.34, z0), (0.31, z0 + 0.28), (0.26, z0 + 0.56), (0.20, z0 + 0.78), (0.23, z0 + 0.96)],
            (0, 0, 0), mat=m_statue, flute_count=14, flute_depth=0.022, smooth=True,
        )
        # Sculpted upper torso + draped diagonal cloak fold across chest
        b.add_loft_tube(
            [(0, 0.0, z0 + 0.76), (0, -0.02, z0 + 0.96), (0, -0.01, z0 + 1.14), (0, 0.0, z0 + 1.24)],
            [(0.18, 0.14), (0.22, 0.16), (0.24, 0.15), (0.09, 0.09)],
            segs=16, mat=m_statue, smooth=True,
        )
        # Flowing back mantle drapery
        b.add_loft_tube(
            [(0, 0.16, z0 + 0.08), (0, 0.18, z0 + 0.52), (0, 0.15, z0 + 0.98), (0, 0.08, z0 + 1.16)],
            [(0.30, 0.09), (0.28, 0.09), (0.26, 0.08), (0.22, 0.06)],
            segs=14, mat=m_statue, smooth=True,
        )
        # Commanding classical arms (left holding draped fold, right raised warningly)
        b.add_loft_tube(
            [(-0.22, 0.0, z0 + 1.10), (-0.34, -0.10, z0 + 0.94), (-0.28, -0.26, z0 + 0.88)],
            [0.072, 0.056, 0.048], segs=10, mat=m_statue, smooth=True,
        )
        b.add_loft_tube(
            [(0.22, 0.0, z0 + 1.10), (0.36, -0.14, z0 + 1.18), (0.30, -0.30, z0 + 1.32)],
            [0.072, 0.056, 0.046], segs=10, mat=m_statue, smooth=True,
        )
        # Classical head & facial structure
        b.add_sphere(0.135, (0, -0.02, z0 + 1.34), scale=(0.88, 0.98, 1.12), mat=m_statue)
        # Dramatic radiating crown of 12 writhing stone serpents (unmistakable Medusa silhouette!)
        for k in range(12):
            ang = -math.pi * 0.15 + k * (math.pi * 1.30 / 11.0)
            ca, sa = math.cos(ang), math.sin(ang)
            y_dir = -0.35 if k in (0, 1, 10, 11) else 0.18
            s_len = 0.28 + 0.07 * (k % 3)
            p0 = (0.10 * ca, -0.01 + 0.06 * y_dir, z0 + 1.38 + 0.09 * sa)
            p1 = (0.22 * ca, -0.02 + 0.14 * y_dir + 0.04 * math.sin(k), z0 + 1.44 + 0.18 * sa)
            p2 = (0.19 * ca + 0.05 * sa, -0.05 + 0.18 * y_dir, z0 + 1.46 + (0.22 + s_len * 0.35) * sa)
            p3 = ((0.18 + s_len * 0.52) * ca, -0.10 + 0.16 * y_dir, z0 + 1.48 + (0.24 + s_len * 0.55) * sa)
            b.add_loft_tube([p0, p1, p2, p3], [0.032, 0.028, 0.023, 0.016], segs=8, mat=m_statue, smooth=True)
            b.add_sphere(0.028, p3, scale=(1.0, 1.3, 0.8), mat=m_statue)

    elif name == "SM_W12_GreekTerraceSteps":
        m_marble = get_mat_idx("GreekMarble", "W12_WeatheredGreekMarble", "marble_01")
        m_sand = get_mat_idx("GreekSandstone", "seaworn_sandstone_brick", "W12_WeatheredGreekMarble")
        # 5 broad weathered coastal marble steps ascending from -Y to +Y
        n_steps = 5
        step_h = 0.20
        step_d = 0.38
        for i in range(n_steps):
            h = (i + 1) * step_h
            y_front = -0.95 + i * step_d
            depth = 1.90 - i * step_d
            b.add_box((3.04, depth, step_h), (0, y_front + depth * 0.5, h - step_h * 0.5), mat=m_marble, bevel=0.018, tile_m=1.4)
        # Flanking Cyclopean stepped cheek walls & low classical balustrade piers
        for sx in (-1.72, 1.72):
            b.add_extruded_poly_x(
                [(-1.02, 0.0), (1.02, 0.0), (1.02, 1.34), (0.35, 1.34), (-1.02, 0.58)],
                sx - 0.22, sx + 0.22, mat=m_sand, tile_m=1.3,
            )
            # Front & rear classical balustrade newel piers
            b.add_box((0.50, 0.50, 0.72), (sx, -0.82, 0.36), mat=m_marble, bevel=0.025)
            b.add_box((0.56, 0.56, 0.10), (sx, -0.82, 0.76), mat=m_marble, bevel=0.02)
            b.add_box((0.50, 0.50, 1.42), (sx, 0.82, 0.71), mat=m_marble, bevel=0.025)
            b.add_box((0.56, 0.56, 0.10), (sx, 0.82, 1.46), mat=m_marble, bevel=0.02)
            # Turned stone balusters along cheek wall top
            for bi in range(3):
                by = -0.40 + bi * 0.40
                bz = 0.72 + bi * 0.20
                b.add_lathe(
                    [(0.075, 0.0), (0.050, 0.08), (0.082, 0.18), (0.048, 0.30), (0.075, 0.36)],
                    (sx, by, bz), segs=12, mat=m_marble,
                )
            # Sloped handrail coping beam
            b.add_loft_tube(
                [(sx, -0.78, 0.76), (sx, 0.82, 1.44)],
                [(0.14, 0.06), (0.14, 0.06)], segs=8, mat=m_marble, smooth=False,
            )

    elif name == "SM_W12_AmphoraCluster":
        m_clay = get_mat_idx("TerracottaClay", "W12_TerracottaAmphora")
        m_trim = get_mat_idx("DarkTerracotta", "clay_roof_tiles_02", "W12_TerracottaAmphora")
        def build_amphora(center, scale_v, rot_deg=(0, 0, 0), wide=False):
            sx, sy, sz = scale_v
            prof = [
                (0.06 * sx, 0.0), (0.09 * sx, 0.06 * sz), (0.16 * sx, 0.22 * sz),
                ((0.24 if wide else 0.21) * sx, 0.46 * sz), ((0.22 if wide else 0.19) * sx, 0.64 * sz),
                (0.085 * sx, 0.76 * sz), (0.075 * sx, 0.90 * sz), (0.12 * sx, 0.96 * sz),
                (0.115 * sx, 1.00 * sz), (0.065 * sx, 0.97 * sz), (0.06 * sx, 0.82 * sz),
            ]
            b.add_lathe(prof, center, segs=22, mat=m_clay, rot_deg=rot_deg, smooth=True, cap_top=False)
            # Decorative shoulder band
            b.add_lathe(
                [(0.205 * sx, 0.58 * sz), (0.215 * sx, 0.61 * sz), (0.195 * sx, 0.64 * sz)],
                center, segs=22, mat=m_trim, rot_deg=rot_deg, smooth=True, cap_bottom=False, cap_top=False,
            )
            # Twin classical curved strap handles
            tf = Matrix.Translation(Vector(center)) @ Euler([math.radians(a) for a in rot_deg], "XYZ").to_matrix().to_4x4()
            for side in (-1.0, 1.0):
                h_pts = [
                    tf @ Vector((side * 0.17 * sx, 0.0, 0.63 * sz)),
                    tf @ Vector((side * 0.25 * sx, 0.0, 0.74 * sz)),
                    tf @ Vector((side * 0.22 * sx, 0.0, 0.87 * sz)),
                    tf @ Vector((side * 0.08 * sx, 0.0, 0.91 * sz)),
                ]
                b.add_loft_tube([(p.x, p.y, p.z) for p in h_pts], [(0.018, 0.026)] * 4, segs=8, mat=m_clay)
        # Tall main upright amphora + medium wide amphora + leaning resting amphora
        build_amphora((-0.14, 0.08, 0.0), (1.0, 1.0, 0.92), (0, 0, 18), wide=False)
        build_amphora((0.26, 0.14, 0.0), (0.86, 0.86, 0.72), (0, 0, -42), wide=True)
        build_amphora((0.08, -0.26, 0.18), (0.82, 0.82, 0.78), (74, 18, 52), wide=False)

    # =========================================================================
    # WAVE 1: SHERWOOD FOREST (5)
    # =========================================================================
    elif name == "SM_W12_OutlawShelter":
        m_bark = get_mat_idx("OakBark", "Bark008", "Bark013", "knotted_pine_bark")
        m_roof = get_mat_idx("MossyThatch", "ThatchedRoof001A", "moss_wood", "leaves_forest_ground")
        m_plank = get_mat_idx("WeatheredOak", "weathered_brown_planks", "Planks039")
        m_rope = get_mat_idx("HempRope", "Rope001")
        m_hide = get_mat_idx("BedrollCanvas", "W12_CanvasWagonTarp")
        # 4 rough timber corner posts (taller in front -Y, lower in back +Y for lean-to pitch)
        for px in (-1.45, 1.45):
            b.add_cyl(0.085, 0.072, 2.02, (px, -0.92, 1.01), segs=10, mat=m_bark)
            b.add_cyl(0.080, 0.068, 1.18, (px, 0.92, 0.59), segs=10, mat=m_bark)
            # Rope lashings at joints
            b.add_cyl(0.098, 0.098, 0.14, (px, -0.92, 1.90), segs=10, mat=m_rope)
            b.add_cyl(0.094, 0.094, 0.14, (px, 0.92, 1.10), segs=10, mat=m_rope)
        # Front & rear horizontal ridge poles
        b.add_cyl(0.072, 0.068, 3.30, (0, -0.92, 1.92), segs=10, mat=m_bark, rot_deg=(0, 90, 0))
        b.add_cyl(0.068, 0.064, 3.30, (0, 0.92, 1.12), segs=10, mat=m_bark, rot_deg=(0, 90, 0))
        # Sloped roof rafters
        for rx in np.linspace(-1.42, 1.42, 7):
            b.add_loft_tube([(float(rx), -1.16, 2.08), (float(rx), 1.16, 1.04)], [0.048, 0.044], segs=8, mat=m_bark)
        # Layered mossy bark & thatched lean-to roof slabs (thick organic overlap!)
        for layer in range(3):
            y0 = -1.22 + layer * 0.76
            y1 = y0 + 0.92
            z0 = 2.16 - layer * 0.34
            z1 = z0 - 0.42
            b.add_extruded_poly_x(
                [(y0, z0), (y1, z1), (y1, z1 - 0.14), (y0, z0 - 0.14)],
                -1.64, 1.64, mat=m_roof, tile_m=1.2,
            )
        # Rough side windbreak horizontal timber slats (left & back)
        for zi in range(4):
            zz = 0.22 + zi * 0.24
            b.add_box((3.02, 0.07, 0.19), (0, 0.94, zz), mat=m_plank, bevel=0.012, tile_m=1.1)
            b.add_box((0.07, 1.88, 0.19), (-1.48, 0.0, zz), mat=m_plank, bevel=0.012, tile_m=1.1)
        # Split-log outlaw bench & rolled canvas bedroll tucked inside
        b.add_box((1.55, 0.34, 0.09), (0.35, -0.15, 0.42), mat=m_plank, bevel=0.015)
        for bx in (-0.25, 0.95):
            b.add_cyl(0.11, 0.12, 0.39, (bx, -0.15, 0.195), segs=10, mat=m_bark)
        b.add_cyl(0.15, 0.14, 0.88, (-0.75, 0.36, 0.15), segs=14, mat=m_hide, rot_deg=(0, 90, 14))
        b.add_cyl(0.158, 0.158, 0.05, (-0.98, 0.31, 0.15), segs=14, mat=m_rope, rot_deg=(0, 90, 14))
        b.add_cyl(0.158, 0.158, 0.05, (-0.52, 0.41, 0.15), segs=14, mat=m_rope, rot_deg=(0, 90, 14))

    elif name == "SM_W12_OutlawCauldron":
        m_stone = get_mat_idx("HearthStone", "Rock059", "Rock030", "stone_wall")
        m_char = get_mat_idx("CharredLogs", "W12_EmberCharcoal")
        m_bark = get_mat_idx("TripodWood", "Bark008", "Bark013")
        m_rope = get_mat_idx("LashingRope", "Rope001")
        m_iron = get_mat_idx("CastIron", "W12_DarkWroughtIron")
        # Ring of 11 irregular mossy hearth stones
        for k in range(11):
            ang = 2.0 * math.pi * k / 11.0
            rad = 0.56 + 0.05 * math.sin(k * 2.3)
            b.add_displaced_rock(
                (rad * math.cos(ang), rad * math.sin(ang), 0.11),
                (0.15, 0.13, 0.12), mat=m_stone, seed=70 + k, subdiv=2,
            )
        # Blackened ash mound + crossed charred firewood logs
        b.add_cyl(0.48, 0.34, 0.08, (0, 0, 0.04), segs=16, mat=m_char)
        for la in (18, 76, 138, 210):
            ang = math.radians(la)
            b.add_loft_tube(
                [(-0.34 * math.cos(ang), -0.34 * math.sin(ang), 0.08), (0.34 * math.cos(ang), 0.34 * math.sin(ang), 0.15)],
                [0.055, 0.048], segs=8, mat=m_char,
            )
        # 3 leaning rough ashwood tripod poles lashed at apex
        for k in range(3):
            ang = math.radians(30 + k * 120)
            p_base = (0.76 * math.cos(ang), 0.76 * math.sin(ang), 0.0)
            p_apex = (0.04 * math.cos(ang), 0.04 * math.sin(ang), 1.62)
            p_top = (-0.09 * math.cos(ang), -0.09 * math.sin(ang), 1.78)
            b.add_loft_tube([p_base, p_apex, p_top], [0.052, 0.042, 0.036], segs=10, mat=m_bark)
        b.add_sphere(0.105, (0, 0, 1.58), scale=(1.1, 1.1, 0.85), mat=m_rope)
        # Suspended iron chain links + S-hook
        for ci in range(7):
            cz = 1.48 - ci * 0.085
            b.add_box((0.038 if ci % 2 == 0 else 0.018, 0.018 if ci % 2 == 0 else 0.038, 0.095), (0, 0, cz), mat=m_iron, bevel=0.005)
        # Heavy cast-iron round-bellied cauldron with rolled lip, bail handle & 3 stub feet
        b.add_lathe(
            [
                (0.02, 0.30), (0.18, 0.32), (0.31, 0.42), (0.35, 0.56), (0.31, 0.70),
                (0.27, 0.76), (0.31, 0.80), (0.29, 0.83), (0.25, 0.79), (0.26, 0.68), (0.22, 0.44),
            ],
            (0, 0, 0), segs=24, mat=m_iron, smooth=True, cap_top=False,
        )
        # Arched wrought-iron cauldron bail handle
        bail_pts = [(0.29 * math.cos(a), 0.0, 0.79 + 0.24 * math.sin(a)) for a in np.linspace(0, math.pi, 11)]
        b.add_loft_tube(bail_pts, [0.014] * len(bail_pts), segs=8, mat=m_iron)
        for k in range(3):
            ang = k * 2.0 * math.pi / 3.0
            b.add_cyl(0.030, 0.020, 0.09, (0.20 * math.cos(ang), 0.20 * math.sin(ang), 0.28), segs=8, mat=m_iron)

    elif name == "SM_W12_ArcheryTarget":
        m_straw = get_mat_idx("TargetFace", "W12_StrawArcheryTarget")
        m_rim = get_mat_idx("StrawEdge", "ThatchedRoof001A", "Wicker008A")
        m_wood = get_mat_idx("EaselWood", "weathered_brown_planks", "oak_wood_planks", "Planks039")
        m_rope = get_mat_idx("TargetRope", "Rope001")
        m_fletch = get_mat_idx("ArrowFletch", "W12_CrimsonVelvet")
        # 3-legged pegged timber easel tripod
        b.add_loft_tube([(-0.52, -0.32, 0.0), (-0.08, 0.06, 1.78)], [0.044, 0.036], segs=8, mat=m_wood)
        b.add_loft_tube([(0.52, -0.32, 0.0), (0.08, 0.06, 1.78)], [0.044, 0.036], segs=8, mat=m_wood)
        b.add_loft_tube([(0.0, 0.66, 0.0), (0.0, 0.08, 1.78)], [0.044, 0.036], segs=8, mat=m_wood)
        b.add_box((1.02, 0.08, 0.07), (0, -0.18, 0.56), mat=m_wood, bevel=0.01)
        b.add_cyl(0.08, 0.08, 0.14, (0, 0.06, 1.72), segs=10, mat=m_rope)
        # Coiled circular straw target butt resting tilted at 12 deg on easel
        tc = Vector((0.0, -0.12, 1.12))
        tilt = Matrix.Translation(tc) @ Euler((math.radians(-13.0), 0.0, 0.0), "XYZ").to_matrix().to_4x4()
        r_t, th = 0.54, 0.22
        segs = 32
        front_ring, back_ring = [], []
        for i in range(segs):
            ang = 2.0 * math.pi * i / float(segs)
            ca, sa = math.cos(ang), math.sin(ang)
            front_ring.append(b.bm.verts.new(tilt @ Vector((r_t * ca, -th * 0.5, r_t * sa))))
            back_ring.append(b.bm.verts.new(tilt @ Vector((r_t * ca, th * 0.5, r_t * sa))))
        f_ctr = b.bm.verts.new(tilt @ Vector((0.0, -th * 0.5 - 0.025, 0.0)))
        b_ctr = b.bm.verts.new(tilt @ Vector((0.0, th * 0.5 + 0.02, 0.0)))
        front_faces, rim_faces = [], []
        for i in range(segs):
            j = (i + 1) % segs
            front_faces.append(b.bm.faces.new((front_ring[i], front_ring[j], f_ctr)))
            rim_faces.append(b.bm.faces.new((back_ring[j], back_ring[i], b_ctr)))
            rim_faces.append(b.bm.faces.new((front_ring[i], back_ring[i], back_ring[j], front_ring[j])))
        # Exact radial 0..1 UVs on target face so painted concentric rings align 100% dead-center!
        bmesh.ops.recalc_face_normals(b.bm, faces=front_faces)
        for f in front_faces:
            f.material_index = m_straw
            f.smooth = True
            for lp in f.loops:
                loc_p = tilt.inverted() @ lp.vert.co
                lp[b.uv_layer].uv = (0.5 + loc_p.x / (2.0 * r_t), 0.5 + loc_p.z / (2.0 * r_t))
        b._finish_new_faces(rim_faces, m_rim, smooth=True, tile_m=0.6)
        # Rope binding band around circumference
        rope_pts = [tilt @ Vector(((r_t + 0.015) * math.cos(a), 0.0, (r_t + 0.015) * math.sin(a))) for a in np.linspace(0, 2 * math.pi, 29)]
        b.add_loft_tube([(p.x, p.y, p.z) for p in rope_pts], [0.020] * len(rope_pts), segs=8, mat=m_rope, cap_ends=False)
        # 4 fletched outlaw arrows embedded in target face
        for ax, az, yaw, pitch in ((0.02, 0.03, 5, -16), (-0.11, 0.09, -11, -18), (0.14, -0.07, 9, -12), (-0.06, -0.18, -6, -15)):
            p_hit = tilt @ Vector((ax, -th * 0.45, az))
            d_v = Euler((math.radians(pitch), 0.0, math.radians(yaw)), "XYZ").to_matrix() @ Vector((0.0, -0.58, 0.0))
            p_tail = p_hit + d_v
            b.add_loft_tube([(p_hit.x, p_hit.y, p_hit.z), (p_tail.x, p_tail.y, p_tail.z)], [0.008, 0.007], segs=6, mat=m_wood)
            # Feathered fletching vanes
            p_f0 = p_hit + d_v * 0.78
            p_f1 = p_hit + d_v * 0.98
            for fa in (0.0, 2.09, 4.18):
                off = Vector((math.cos(fa) * 0.032, 0.0, math.sin(fa) * 0.032))
                b.add_loft_tube([(p_f0.x, p_f0.y, p_f0.z), ((p_f0 + p_f1) * 0.5 + off), (p_f1.x, p_f1.y, p_f1.z)], [0.004, 0.014, 0.004], segs=4, mat=m_fletch)

    elif name == "SM_W12_HollowLog":
        m_bark = get_mat_idx("OakBark", "jolcham_oak_bark_01", "Bark008", "knotted_pine_bark")
        m_moss = get_mat_idx("MossWood", "moss_wood", "leaves_forest_ground", "Bark014")
        m_fungi = get_mat_idx("ShelfFungi", "W12_StagAntlerBone")
        # Thick-walled hollow fallen oak log running along X (-1.65 to +1.65) with gnarled organic deformation
        n_rings, segs = 14, 22
        outer_r, inner_r = [], []
        for ri in range(n_rings):
            t = ri / float(n_rings - 1)
            x = -1.65 + t * 3.30
            bend_y = 0.14 * math.sin(t * math.pi)
            r_out = 0.54 - 0.08 * t + 0.04 * math.sin(t * 7.0)
            r_in = r_out * 0.66
            ro, rinn = [], []
            for k in range(segs):
                ang = 2.0 * math.pi * k / float(segs)
                gnarl = 1.0 + 0.09 * math.sin(ang * 5.0 + t * 4.0) + 0.05 * math.cos(ang * 3.0 - t * 6.0)
                cy_o = bend_y + r_out * gnarl * math.cos(ang)
                cz_o = max(0.0, 0.48 + r_out * gnarl * math.sin(ang))
                cy_i = bend_y + r_in * math.cos(ang)
                cz_i = max(0.08, 0.48 + r_in * math.sin(ang))
                ro.append(b.bm.verts.new(Vector((x, cy_o, cz_o))))
                rinn.append(b.bm.verts.new(Vector((x, cy_i, cz_i))))
            outer_r.append(ro)
            inner_r.append(rinn)
        bark_faces, moss_faces = [], []
        for ri in range(n_rings - 1):
            for k in range(segs):
                nk = (k + 1) % segs
                fo = b.bm.faces.new((outer_r[ri][k], outer_r[ri + 1][k], outer_r[ri + 1][nk], outer_r[ri][nk]))
                fi = b.bm.faces.new((inner_r[ri][nk], inner_r[ri + 1][nk], inner_r[ri + 1][k], inner_r[ri][k]))
                # Upper ridge gets mossy wood material!
                ang_m = 2.0 * math.pi * (k + 0.5) / float(segs)
                if math.sin(ang_m) > 0.48:
                    moss_faces.append(fo)
                else:
                    bark_faces.append(fo)
                bark_faces.append(fi)
        # Hollow end rim caps
        for k in range(segs):
            nk = (k + 1) % segs
            bark_faces.append(b.bm.faces.new((outer_r[0][nk], outer_r[0][k], inner_r[0][k], inner_r[0][nk])))
            bark_faces.append(b.bm.faces.new((outer_r[-1][k], outer_r[-1][nk], inner_r[-1][nk], inner_r[-1][k])))
        b._finish_new_faces(bark_faces, m_bark, smooth=True, tile_m=1.1)
        b._finish_new_faces(moss_faces, m_moss, smooth=True, tile_m=1.1)
        # Broken gnarled branch stubs + shelf fungi brackets
        b.add_loft_tube([(-0.55, -0.30, 0.78), (-0.72, -0.58, 1.06), (-0.82, -0.68, 1.18)], [0.11, 0.08, 0.05], segs=8, mat=m_bark)
        b.add_loft_tube([(0.68, 0.34, 0.74), (0.86, 0.56, 0.96)], [0.09, 0.05], segs=8, mat=m_bark)
        for fx, fy, fz, fr in ((-0.95, -0.44, 0.42, 0.14), (-0.74, -0.48, 0.34, 0.11), (0.32, -0.46, 0.46, 0.13), (0.52, -0.44, 0.36, 0.09)):
            b.add_sphere(fr, (fx, fy, fz), scale=(1.1, 0.8, 0.28), mat=m_fungi)

    elif name == "SM_W12_CreekFootbridge":
        m_plank = get_mat_idx("BridgePlanks", "weathered_brown_planks", "oak_wood_planks", "Planks039")
        m_bark = get_mat_idx("BridgeLogs", "Bark008", "moss_wood", "Bark013")
        m_rock = get_mat_idx("MossyRocks", "Rock059", "Rock030", "rock_pitted_mossy")
        m_rope = get_mat_idx("RopeWrap", "Rope001")
        # Mossy creek-bank abutment boulders at both ends (X = -1.7, +1.7)
        for sx in (-1.68, 1.68):
            for sy in (-0.54, 0.0, 0.54):
                b.add_displaced_rock((sx, sy, 0.16), (0.34, 0.28, 0.22), mat=m_rock, seed=int(abs(sx * 10 + sy * 20)) + 90, subdiv=2)
        # Gently arched twin rough-hewn stringer logs spanning X = -1.75..+1.75
        xs = np.linspace(-1.75, 1.75, 11)
        def arch_z(x: float) -> float:
            return 0.24 + 0.34 * max(0.0, 1.0 - (x / 1.75) ** 2)
        for sy in (-0.56, 0.56):
            pts = [(float(x), sy, arch_z(float(x)) - 0.06) for x in xs]
            b.add_loft_tube(pts, [0.095] * len(pts), segs=10, mat=m_bark)
        # 15 staggered weathered oak deck planks following arch
        rng_p = np.random.default_rng(1192)
        for px in np.linspace(-1.58, 1.58, 15):
            fx = float(px)
            z_p = arch_z(fx) + 0.04
            slope_deg = math.degrees(math.atan2(-0.68 * fx / (1.75 ** 2), 1.0))
            jitter_y = float(rng_p.uniform(-0.04, 0.04))
            b.add_box((0.18, 1.48 + float(rng_p.uniform(-0.06, 0.06)), 0.055), (fx, jitter_y, z_p), mat=m_plank, bevel=0.008, rot_deg=(0, -slope_deg, float(rng_p.uniform(-1.5, 1.5))), tile_m=1.0)
        # Rustic bark handrail posts & curved top/mid rails on both sides
        post_xs = (-1.45, -0.52, 0.52, 1.45)
        for sy in (-0.68, 0.68):
            rail_top, rail_mid = [], []
            for px in post_xs:
                zp = arch_z(px)
                b.add_cyl(0.052, 0.044, 0.88, (px, sy, zp + 0.40), segs=8, mat=m_bark)
                b.add_cyl(0.060, 0.060, 0.08, (px, sy, zp + 0.78), segs=8, mat=m_rope)
                rail_top.append((px, sy, zp + 0.80))
                rail_mid.append((px, sy, zp + 0.44))
            b.add_loft_tube(rail_top, [0.038] * len(rail_top), segs=8, mat=m_bark)
            b.add_loft_tube(rail_mid, [0.028] * len(rail_mid), segs=8, mat=m_bark)

    # =========================================================================
    # WAVE 1: SOHO (7)
    # =========================================================================
    elif name == "SM_W12_VictorianFacade":
        m_brick = get_mat_idx("LondonBrick", "W12_LondonSootBrick", "Bricks097", "Bricks051")
        m_stone = get_mat_idx("LondonLimestone", "Concrete031", "Concrete034", "granite_tile")
        m_wood = get_mat_idx("VictorianWood", "W12_DarkOakTimber")
        m_glass = get_mat_idx("SashGlass", "W12_LeadedWindowGlass")
        # Dressed limestone base plinth
        b.add_box((4.66, 1.12, 0.58), (0, 0, 0.29), mat=m_stone, bevel=0.025, tile_m=1.4)
        # Main soot-stained brick terrace wall mass (solid back + piers for crisp deep window recesses)
        b.add_box((4.58, 0.72, 5.10), (0, 0.16, 3.13), mat=m_brick, bevel=0.02, tile_m=1.6)
        # Front brick piers framing doorway & 4 sash windows
        b.add_box((4.58, 0.34, 0.56), (0, -0.32, 0.86), mat=m_brick, bevel=0.015, tile_m=1.6)
        b.add_box((4.58, 0.34, 0.72), (0, -0.32, 3.16), mat=m_brick, bevel=0.015, tile_m=1.6)
        b.add_box((4.58, 0.34, 0.62), (0, -0.32, 5.36), mat=m_brick, bevel=0.015, tile_m=1.6)
        for px, pw in ((-1.92, 0.74), (-0.08, 0.72), (1.88, 0.82)):
            b.add_box((pw, 0.34, 4.96), (px, -0.32, 3.08), mat=m_brick, bevel=0.015, tile_m=1.6)
        # Ground-floor paneled Victorian doorway (left bay) with stone arch surround & fanlight
        b.add_box((1.06, 0.10, 2.08), (-1.02, -0.20, 1.62), mat=m_wood, bevel=0.015)
        b.add_box((1.28, 0.32, 0.24), (-1.02, -0.40, 2.74), mat=m_stone, bevel=0.02)
        b.add_box((1.30, 0.42, 0.16), (-1.02, -0.48, 0.52), mat=m_stone, bevel=0.02)
        # 3 upper/ground multi-pane sash windows (ground right + 2 upper storey)
        for wx, wz, wh in ((0.90, 1.88, 1.56), (-1.02, 4.30, 1.52), (0.90, 4.30, 1.52)):
            b.add_box((1.04, 0.08, wh), (wx, -0.22, wz), mat=m_glass, bevel=0.005, uv_mode="planar_xz")
            # Sash outer frame + meeting rail + vertical glazing bar
            b.add_box((1.08, 0.12, 0.07), (wx, -0.26, wz + wh * 0.5), mat=m_wood, bevel=0.008)
            b.add_box((1.08, 0.12, 0.07), (wx, -0.26, wz - wh * 0.5), mat=m_wood, bevel=0.008)
            b.add_box((1.04, 0.10, 0.06), (wx, -0.26, wz), mat=m_wood, bevel=0.006)
            b.add_box((0.05, 0.10, wh), (wx, -0.26, wz), mat=m_wood, bevel=0.005)
            # Projecting stone sill + chamfered stone lintel keystone
            b.add_box((1.22, 0.30, 0.12), (wx, -0.44, wz - wh * 0.5 - 0.08), mat=m_stone, bevel=0.018)
            b.add_box((1.26, 0.28, 0.22), (wx, -0.42, wz + wh * 0.5 + 0.12), mat=m_stone, bevel=0.02)
        # Mid-storey stone beltcourse, dentiled stone cornice, parapet & brick chimney stack
        b.add_box((4.70, 0.36, 0.16), (0, -0.40, 3.16), mat=m_stone, bevel=0.02)
        b.add_box((4.78, 0.56, 0.24), (0, -0.46, 5.66), mat=m_stone, bevel=0.03)
        for dx in np.linspace(-2.15, 2.15, 13):
            b.add_box((0.14, 0.24, 0.14), (float(dx), -0.52, 5.48), mat=m_stone, bevel=0.01)
        b.add_box((4.64, 0.88, 0.42), (0, 0.06, 5.96), mat=m_brick, bevel=0.02, tile_m=1.4)
        b.add_box((4.70, 0.94, 0.10), (0, 0.06, 6.20), mat=m_stone, bevel=0.015)

    elif name == "SM_W12_VictorianShopfront":
        m_brick = get_mat_idx("LondonBrick", "W12_LondonSootBrick", "Bricks097", "Bricks051")
        m_wood = get_mat_idx("ShopOak", "W12_DarkOakTimber")
        m_glass = get_mat_idx("ShopGlass", "W12_LeadedWindowGlass")
        m_awning = get_mat_idx("BurgundyAwning", "W12_BurgundyStripeAwning")
        m_brass = get_mat_idx("BrassSignTrim", "W12_TarnishedBrass")
        m_iron = get_mat_idx("AwningIron", "W12_DarkWroughtIron")
        # Solid rear wall + upper brick wall above shop cornice
        b.add_box((4.22, 0.88, 3.76), (0, 0.28, 1.88), mat=m_brick, bevel=0.02, tile_m=1.5)
        # Bowed glazed Victorian display window projecting forward on right/center
        b.add_box((2.68, 0.52, 0.68), (-0.54, -0.26, 0.34), mat=m_wood, bevel=0.02)
        b.add_box((2.58, 0.46, 1.66), (-0.54, -0.22, 1.51), mat=m_glass, bevel=0.008, uv_mode="planar_xz")
        # Fine dark-oak Victorian shopfront mullions & pilasters
        for mx in (-1.82, -1.18, -0.54, 0.10, 0.74):
            b.add_box((0.08, 0.50, 1.72), (mx, -0.26, 1.51), mat=m_wood, bevel=0.008)
        for mz in (1.14, 1.88):
            b.add_box((2.64, 0.50, 0.06), (-0.54, -0.26, mz), mat=m_wood, bevel=0.006)
        # Recessed shop entrance door on right side with brass kickplate & handle
        b.add_box((1.06, 0.14, 2.24), (1.38, -0.14, 1.12), mat=m_wood, bevel=0.015)
        b.add_box((0.68, 0.08, 0.92), (1.38, -0.19, 1.64), mat=m_glass, bevel=0.005, uv_mode="planar_xz")
        b.add_box((0.94, 0.04, 0.18), (1.38, -0.21, 0.14), mat=m_brass, bevel=0.004)
        # Deep moulded Victorian fascia signboard cornice with gilt brass trim border
        b.add_box((4.34, 0.72, 0.54), (0, -0.28, 2.66), mat=m_wood, bevel=0.02)
        b.add_box((4.16, 0.06, 0.38), (0, -0.64, 2.66), mat=m_brass, bevel=0.008)
        b.add_box((3.98, 0.06, 0.28), (0, -0.66, 2.66), mat=m_wood, bevel=0.006)
        b.add_box((4.42, 0.84, 0.14), (0, -0.32, 2.98), mat=m_wood, bevel=0.025)
        # Sloped striped dark-burgundy canvas awning projecting forward (-Y) with scalloped valance!
        aw_v = [
            b.bm.verts.new(Vector((-2.02, -0.58, 2.46))),
            b.bm.verts.new(Vector((2.02, -0.58, 2.46))),
            b.bm.verts.new(Vector((2.02, -1.62, 1.98))),
            b.bm.verts.new(Vector((-2.02, -1.62, 1.98))),
            b.bm.verts.new(Vector((-2.02, -1.62, 1.74))),
            b.bm.verts.new(Vector((2.02, -1.62, 1.74))),
        ]
        # Give awning real thickness (solid wedge + valance flap) with clean planar striped UVs
        b.add_box((4.04, 1.18, 0.06), (0, -1.08, 2.22), mat=m_awning, bevel=0.008, rot_deg=(24.0, 0.0, 0.0), uv_mode="planar_xy")
        b.add_box((4.04, 0.05, 0.26), (0, -1.60, 1.86), mat=m_awning, bevel=0.006, uv_mode="planar_xz")
        # Side triangular canvas gussets + iron scroll support arms
        for sx in (-2.00, 2.00):
            b.add_extruded_poly_x([(-0.58, 2.44), (-1.60, 1.96), (-0.58, 1.96)], sx - 0.02, sx + 0.02, mat=m_awning, tile_m=0.9)
            b.add_loft_tube([(sx, -0.52, 1.62), (sx, -1.08, 1.82), (sx, -1.58, 1.96)], [0.018, 0.018, 0.018], segs=8, mat=m_iron)

    elif name == "SM_W12_ThamesWharf":
        m_piling = get_mat_idx("WharfPiling", "weathered_planks", "Planks039", "dark_wood")
        m_deck = get_mat_idx("WharfDeck", "Planks040", "weathered_brown_planks", "Planks039")
        m_iron = get_mat_idx("MooringIron", "W12_DarkWroughtIron")
        m_rope = get_mat_idx("MooringRope", "Rope001")
        # Heavy vertical quay piling posts along front water edge (-Y) and rear
        for px in np.linspace(-1.72, 1.72, 5):
            fx = float(px)
            b.add_cyl(0.15, 0.14, 1.76, (fx, -0.88, 0.88), segs=12, mat=m_piling)
            b.add_cyl(0.14, 0.14, 1.38, (fx, 0.84, 0.69), segs=12, mat=m_piling)
            # Transverse tie-beam
            b.add_box((0.20, 1.96, 0.22), (fx, -0.02, 1.24), mat=m_piling, bevel=0.015)
        # Longitudinal heavy timber waler beams + diagonal X-bracing
        b.add_box((3.92, 0.18, 0.24), (0, -0.96, 0.68), mat=m_piling, bevel=0.015)
        b.add_box((3.92, 0.18, 0.24), (0, -0.96, 1.24), mat=m_piling, bevel=0.015)
        for bx in (-0.86, 0.86):
            b.add_loft_tube([(bx - 0.78, -0.88, 0.22), (bx + 0.78, -0.88, 1.20)], [0.065, 0.065], segs=8, mat=m_piling)
            b.add_loft_tube([(bx - 0.78, -0.88, 1.20), (bx + 0.78, -0.88, 0.22)], [0.065, 0.065], segs=8, mat=m_piling)
        # Heavy weathered oak wharf deck planks + edge curb beam
        for py in np.linspace(-0.82, 0.96, 9):
            b.add_box((4.02, 0.20, 0.09), (0, float(py), 1.40), mat=m_deck, bevel=0.008, tile_m=1.2)
        b.add_box((4.02, 0.22, 0.14), (0, -0.94, 1.50), mat=m_piling, bevel=0.015)
        # Twin bolted cast-iron double-horn mooring cleats + coiled hemp hawser
        for cx in (-1.18, 1.18):
            b.add_box((0.36, 0.18, 0.05), (cx, -0.68, 1.47), mat=m_iron, bevel=0.008)
            b.add_cyl(0.055, 0.048, 0.14, (cx - 0.08, -0.68, 1.55), segs=10, mat=m_iron)
            b.add_cyl(0.055, 0.048, 0.14, (cx + 0.08, -0.68, 1.55), segs=10, mat=m_iron)
            b.add_loft_tube([(cx - 0.24, -0.68, 1.62), (cx, -0.68, 1.64), (cx + 0.24, -0.68, 1.62)], [0.032, 0.048, 0.032], segs=10, mat=m_iron)
        # Coiled mooring rope resting on deck
        for ring_i in range(4):
            rr = 0.14 + ring_i * 0.042
            rpts = [(0.24 + rr * math.cos(a), 0.18 + rr * math.sin(a), 1.475) for a in np.linspace(0, 2 * math.pi, 21)]
            b.add_loft_tube(rpts, [0.022] * len(rpts), segs=8, mat=m_rope, cap_ends=False)

    elif name == "SM_W12_ThamesSkiff":
        m_hull = get_mat_idx("SkiffHull", "W12_DarkOakTimber")
        m_bench = get_mat_idx("SkiffPlanks", "weathered_planks", "oak_wood_planks", "Planks039")
        m_iron = get_mat_idx("OarlockIron", "W12_DarkWroughtIron")
        # Clinker-built lofted wooden Thames rowboat hull running along X (-1.90 bow to +1.90 stern)
        n_st = 15
        n_prof = 11
        outer_g, inner_g = [], []
        for si in range(n_st):
            u = -1.0 + 2.0 * si / float(n_st - 1)  # -1 bow, +1 stern
            x = u * 1.90
            # Sleek pointed bow, slightly fuller tapered stern transom
            beam = 0.66 * (1.0 - 0.96 * (u ** 2)) if u < 0 else 0.66 * (1.0 - 0.72 * (u ** 2))
            beam = max(0.03, beam)
            sheer_z = 0.56 + 0.16 * (u ** 2)
            keel_z = 0.04 + 0.18 * (u ** 4)
            ro, ri = [], []
            for pi in range(n_prof):
                s = -1.0 + 2.0 * pi / float(n_prof - 1)  # -1 port gunwale -> 0 keel -> +1 starboard gunwale
                # Stepped clinker lapstrake flare
                clinker = 0.012 * ((pi % 2) - 0.5) if 0 < pi < n_prof - 1 else 0.0
                y_o = s * beam * (0.28 + 0.72 * math.sqrt(abs(s))) + math.copysign(clinker, s)
                z_o = keel_z + (sheer_z - keel_z) * (abs(s) ** 1.45)
                y_i = y_o * 0.90
                z_i = z_o + (0.045 if abs(s) < 0.7 else 0.0)
                ro.append(b.bm.verts.new(Vector((x, y_o, z_o))))
                ri.append(b.bm.verts.new(Vector((x, y_i, z_i))))
            outer_g.append(ro)
            inner_g.append(ri)
        faces = []
        for si in range(n_st - 1):
            for pi in range(n_prof - 1):
                faces.append(b.bm.faces.new((outer_g[si][pi], outer_g[si + 1][pi], outer_g[si + 1][pi + 1], outer_g[si][pi + 1])))
                faces.append(b.bm.faces.new((inner_g[si][pi + 1], inner_g[si + 1][pi + 1], inner_g[si + 1][pi], inner_g[si][pi])))
            # Gunwale top cap strips
            for edge_i in (0, n_prof - 1):
                faces.append(b.bm.faces.new((outer_g[si][edge_i], outer_g[si + 1][edge_i], inner_g[si + 1][edge_i], inner_g[si][edge_i])))
        # Stern transom close
        for pi in range(n_prof - 1):
            faces.append(b.bm.faces.new((outer_g[-1][pi], outer_g[-1][pi + 1], inner_g[-1][pi + 1], inner_g[-1][pi])))
            faces.append(b.bm.faces.new((outer_g[0][pi + 1], outer_g[0][pi], inner_g[0][pi], inner_g[0][pi + 1])))
        b._finish_new_faces(faces, m_hull, smooth=False, tile_m=1.0)
        # External keel bar + 3 cross rowing thwarts (benches) + floorboards + twin wooden oars
        b.add_box((3.20, 0.06, 0.08), (0, 0, 0.04), mat=m_hull, bevel=0.01)
        for tx, tw in ((-0.75, 0.96), (0.0, 1.14), (0.82, 0.92)):
            b.add_box((0.26, tw, 0.045), (tx, 0, 0.42), mat=m_bench, bevel=0.008)
        for fy in (-0.16, 0.0, 0.16):
            b.add_box((2.10, 0.12, 0.03), (0.05, fy, 0.14), mat=m_bench, bevel=0.005)
        # Twin wooden oars resting neatly diagonally inside skiff + iron oarlocks
        for oy in (-0.54, 0.54):
            b.add_cyl(0.015, 0.015, 0.10, (0.05, oy, 0.60), segs=8, mat=m_iron)
        for side, oy in ((-1, -0.18), (1, 0.18)):
            b.add_loft_tube([(-1.05, oy, 0.45), (0.72, oy * 1.15, 0.47)], [0.022, 0.020], segs=8, mat=m_bench)
            b.add_box((0.54, 0.12, 0.022), (0.98, oy * 1.18, 0.47), mat=m_bench, bevel=0.005)

    elif name == "SM_W12_HansomCab":
        m_lacq = get_mat_idx("BlackLacquer", "W12_VictorianBlackLacquer")
        m_wood = get_mat_idx("CabSpokes", "W12_DarkOakTimber")
        m_iron = get_mat_idx("CabIron", "W12_DarkWroughtIron")
        m_brass = get_mat_idx("CabBrass", "W12_TarnishedBrass")
        m_glass = get_mat_idx("CabGlass", "W12_LeadedWindowGlass")
        m_velvet = get_mat_idx("CabSeat", "W12_CrimsonVelvet")
        # Iconic large 12-spoked carriage wheels (R=0.80m) + axle + leaf springs
        for sx in (-0.94, 0.94):
            b.add_spoked_wheel((sx, 0.18, 0.80), 0.80, 0.07, spokes=12, mat_wood=m_wood, mat_iron=m_iron, axis="X")
            # Elliptical iron leaf springs
            b.add_loft_tube([(sx * 0.84, -0.28, 0.86), (sx * 0.84, 0.18, 0.72), (sx * 0.84, 0.64, 0.86)], [0.032, 0.036, 0.032], segs=8, mat=m_iron)
        b.add_cyl(0.036, 0.036, 1.94, (0, 0.18, 0.80), segs=12, mat=m_iron, rot_deg=(0, 90, 0))
        # Black-lacquered passenger cab body (low-slung between tall wheels!)
        b.add_box((1.38, 1.32, 1.42), (0, 0.14, 1.24), mat=m_lacq, bevel=0.04)
        # Gently arched carriage roof with brass luggage rail
        b.add_box((1.48, 1.48, 0.14), (0, 0.14, 2.00), mat=m_lacq, bevel=0.045)
        b.add_box((1.44, 0.24, 0.10), (0, -0.64, 1.96), mat=m_lacq, bevel=0.025)
        # Folding front apron doors + recessed front passenger bench (crimson velvet)
        b.add_box((1.28, 0.18, 0.66), (0, -0.56, 0.88), mat=m_lacq, bevel=0.025)
        b.add_box((1.16, 0.44, 0.18), (0, 0.34, 0.96), mat=m_velvet, bevel=0.02)
        b.add_box((1.16, 0.14, 0.62), (0, 0.56, 1.32), mat=m_velvet, bevel=0.02)
        # Glazed side windows with brass frame trim
        for sx in (-0.70, 0.70):
            b.add_box((0.05, 0.58, 0.64), (sx, 0.08, 1.52), mat=m_glass, bevel=0.005)
            b.add_box((0.06, 0.64, 0.05), (sx, 0.08, 1.85), mat=m_brass, bevel=0.005)
            b.add_box((0.06, 0.64, 0.05), (sx, 0.08, 1.19), mat=m_brass, bevel=0.005)
        # Elevated rear driver's box seat behind the roof (signature Hansom Cab silhouette!)
        b.add_box((0.92, 0.54, 0.72), (0, 1.02, 1.62), mat=m_lacq, bevel=0.03)
        b.add_box((0.86, 0.46, 0.16), (0, 1.04, 2.04), mat=m_velvet, bevel=0.02)
        b.add_box((0.92, 0.08, 0.32), (0, 1.28, 2.20), mat=m_lacq, bevel=0.015)
        # Twin forward curved horse shafts projecting toward -Y
        for sx in (-0.54, 0.54):
            b.add_loft_tube([(sx, -0.44, 0.68), (sx * 0.92, -1.30, 0.94), (sx * 0.84, -2.02, 1.08)], [0.036, 0.032, 0.026], segs=8, mat=m_wood)
        # Twin polished brass side carriage lamps mounted forward on cab corners
        for sx in (-0.78, 0.78):
            b.add_cyl(0.022, 0.018, 0.18, (sx, -0.46, 1.50), segs=8, mat=m_brass)
            b.add_box((0.14, 0.14, 0.22), (sx, -0.46, 1.68), mat=m_glass, bevel=0.01)
            b.add_cyl(0.11, 0.03, 0.10, (sx, -0.46, 1.84), segs=10, mat=m_brass)

    elif name == "SM_W12_LondonBollard":
        m_iron = get_mat_idx("CastIronBollard", "W12_DarkWroughtIron")
        m_brass = get_mat_idx("BollardCollar", "W12_TarnishedBrass")
        # Low cast-iron Victorian cannon bollard: 0.68m tall (at 0.30x tabletop = 20.4 UU <= 22 UU South safe!)
        b.add_cyl(0.16, 0.15, 0.10, (0, 0, 0.05), segs=8, mat=m_iron, smooth=False)
        b.add_lathe(
            [
                (0.145, 0.09), (0.125, 0.14), (0.108, 0.44), (0.126, 0.47),
                (0.126, 0.50), (0.102, 0.53), (0.112, 0.58), (0.095, 0.64),
                (0.055, 0.675), (0.008, 0.68),
            ],
            (0, 0, 0), segs=20, mat=m_iron, smooth=True,
        )
        # Subtle gilded/bronze heritage collar ring
        b.add_lathe([(0.122, 0.465), (0.130, 0.485), (0.122, 0.505)], (0, 0, 0), segs=20, mat=m_brass, smooth=True)

    elif name == "SM_W12_VictorianPostbox":
        m_red = get_mat_idx("PostboxRedIron", "W12_RedPostboxIron")
        m_iron = get_mat_idx("PostboxBlackBase", "W12_DarkWroughtIron")
        m_brass = get_mat_idx("PostboxBrassVR", "W12_TarnishedBrass")
        # Iconic Victorian red cast-iron pillar postbox (1.52m real height)
        b.add_cyl(0.28, 0.27, 0.20, (0, 0, 0.10), segs=12, mat=m_iron, smooth=False)
        b.add_lathe(
            [
                (0.26, 0.19), (0.24, 0.24), (0.23, 1.12), (0.26, 1.16),
                (0.26, 1.22), (0.28, 1.26), (0.24, 1.35), (0.16, 1.43),
                (0.07, 1.48), (0.035, 1.52), (0.008, 1.55),
            ],
            (0, 0, 0), segs=24, mat=m_red, smooth=True,
        )
        # Projecting mail posting aperture hood + slot on front (-Y)
        b.add_box((0.26, 0.08, 0.10), (0, -0.24, 1.06), mat=m_red, bevel=0.015)
        b.add_box((0.20, 0.04, 0.045), (0, -0.27, 1.04), mat=m_iron, bevel=0.005)
        # Recessed collection plate & embossed VR royal cipher plaque in antique brass
        b.add_box((0.18, 0.03, 0.22), (0, -0.235, 0.80), mat=m_brass, bevel=0.006)
        b.add_box((0.22, 0.03, 0.10), (0, -0.235, 0.52), mat=m_iron, bevel=0.006)

    # =========================================================================
    # WAVE 2: AZUCHI CASTLE (5)
    # =========================================================================
    elif name == "SM_W12_IshigakiWall":
        m_stone = get_mat_idx("IshigakiStone", "japanese_stone_wall", "stone_wall", "Rock059")
        m_plaster = get_mat_idx("ShikkuiPlaster", "white_stucco", "white_plaster_rough_01", "Plaster004")
        m_tile = get_mat_idx("KawaraTile", "grey_roof_tiles_02", "ceramic_roof_01", "roof_slates_02")
        # Parabolic concave ogi-no-kobai (fan-slope) battered Japanese castle stone base
        pts_yz = []
        for k in range(9):
            t = k / 8.0
            z = t * 2.15
            # Concave curve: wide flared bottom (-1.10), steepening smoothly near top (-0.42)
            y_front = -1.10 + 0.68 * (t ** 0.62)
            pts_yz.append((y_front, z))
        pts_yz.extend([(0.95, 2.15), (0.95, 0.0)])
        b.add_extruded_poly_x(pts_yz, -2.05, 2.05, mat=m_stone, tile_m=1.6)
        # Interlocking protruding sangi-zumi corner quoin boulders on left & right battered edges
        for qi in range(7):
            t = (qi + 0.5) / 7.0
            qz = t * 2.05
            qy = -1.10 + 0.68 * (t ** 0.62) + 0.18
            qw = 0.48 if qi % 2 == 0 else 0.32
            b.add_box((qw, 0.48, 0.28), (-2.08 + qw * 0.5, qy, qz), mat=m_stone, bevel=0.03, tile_m=1.2)
            b.add_box((qw, 0.48, 0.28), (2.08 - qw * 0.5, qy, qz), mat=m_stone, bevel=0.03, tile_m=1.2)
        # White shikkui plastered upper castle parapet wall (hei) with firing embrasures (sama)
        b.add_box((4.06, 0.48, 0.88), (0, -0.14, 2.58), mat=m_plaster, bevel=0.02, tile_m=1.4)
        # Miniature pitched grey kawara tile coping roof atop the shikkui wall
        b.add_extruded_poly_x(
            [(-0.56, 2.96), (-0.14, 3.24), (0.28, 2.96), (0.20, 2.90), (-0.14, 3.12), (-0.48, 2.90)],
            -2.16, 2.16, mat=m_tile, tile_m=0.9,
        )
        b.add_box((4.34, 0.14, 0.14), (0, -0.14, 3.26), mat=m_tile, bevel=0.02)

    elif name == "SM_W12_KawaraEave":
        m_tile = get_mat_idx("KawaraTile", "grey_roof_tiles_02", "ceramic_roof_01", "roof_slates_02")
        m_wood = get_mat_idx("CastleTimber", "W12_DarkOakTimber")
        m_plaster = get_mat_idx("ShikkuiGable", "white_stucco", "white_plaster_rough_01")
        m_gold = get_mat_idx("GoldShachihoko", "W12_TarnishedBrass")
        # Sweeping upward-curved Japanese irimoya roof slope with dramatic upturned corner eaves (sori)
        nx, ny = 15, 11
        top_g, bot_g = [], []
        for iy in range(ny):
            v = iy / float(ny - 1)  # 0 front eave (-Y) -> 1 ridge (+Y)
            y = -1.55 + v * 2.90
            row_t, row_b = [], []
            for ix in range(nx):
                u = -1.0 + 2.0 * ix / float(nx - 1)
                x = u * 2.18
                # Concave Japanese roof curve + upward corner lift near front corners!
                z_slope = 0.42 + 1.56 * (v ** 1.35)
                corner_lift = 0.34 * ((abs(u) ** 2.6) * ((1.0 - v) ** 1.6))
                z = z_slope + corner_lift
                row_t.append(b.bm.verts.new(Vector((x, y, z + 0.14))))
                row_b.append(b.bm.verts.new(Vector((x, y, z))))
            top_g.append(row_t)
            bot_g.append(row_b)
        faces = []
        for iy in range(ny - 1):
            for ix in range(nx - 1):
                faces.append(b.bm.faces.new((top_g[iy][ix], top_g[iy][ix + 1], top_g[iy + 1][ix + 1], top_g[iy + 1][ix])))
                faces.append(b.bm.faces.new((bot_g[iy][ix + 1], bot_g[iy][ix], bot_g[iy + 1][ix], bot_g[iy + 1][ix + 1])))
        # Close all 4 edges cleanly
        for ix in range(nx - 1):
            faces.append(b.bm.faces.new((bot_g[0][ix], bot_g[0][ix + 1], top_g[0][ix + 1], top_g[0][ix])))
            faces.append(b.bm.faces.new((top_g[-1][ix], top_g[-1][ix + 1], bot_g[-1][ix + 1], bot_g[-1][ix])))
        for iy in range(ny - 1):
            faces.append(b.bm.faces.new((top_g[iy][0], top_g[iy + 1][0], bot_g[iy + 1][0], bot_g[iy][0])))
            faces.append(b.bm.faces.new((bot_g[iy][-1], bot_g[iy + 1][-1], top_g[iy + 1][-1], top_g[iy][-1])))
        b._finish_new_faces(faces, m_tile, smooth=True, tile_m=1.2)
        # Exposed timber eaves rafters (taruki) & white plaster base beam under roof
        b.add_box((3.70, 2.00, 0.56), (0, 0.18, 0.28), mat=m_plaster, bevel=0.02, tile_m=1.4)
        for rx in np.linspace(-1.95, 1.95, 13):
            b.add_box((0.07, 1.45, 0.08), (float(rx), -0.92, 0.54), mat=m_wood, bevel=0.008, rot_deg=(16.0, 0.0, 0.0))
        # Heavy stacked tile main ridge beam (omune) + side hip ridges
        b.add_box((4.48, 0.34, 0.30), (0, 1.32, 2.16), mat=m_tile, bevel=0.03)
        # Sculpted Gilded Bronze Shachihoko (mythical arched tiger-carp) ridge finials at both ridge ends!
        for sx in (-1.92, 1.92):
            sign = 1.0 if sx > 0 else -1.0
            b.add_loft_tube(
                [
                    (sx, 1.32, 2.30),
                    (sx - sign * 0.08, 1.32, 2.48),
                    (sx - sign * 0.02, 1.32, 2.68),
                    (sx + sign * 0.14, 1.32, 2.86),
                    (sx + sign * 0.08, 1.32, 2.98),
                ],
                [(0.12, 0.09), (0.11, 0.08), (0.09, 0.065), (0.07, 0.045), (0.13, 0.030)],
                segs=10, mat=m_gold, smooth=True,
            )

    elif name == "SM_W12_ShojiScreen":
        m_cedar = get_mat_idx("HinokiCedar", "hinoki_planks", "japanese_cedar_planks", "Planks039")
        m_paper = get_mat_idx("ShojiWashi", "W12_ShojiPaper")
        m_dark = get_mat_idx("DarkCedarFrame", "W12_DarkOakTimber")
        m_bronze = get_mat_idx("BronzePull", "W12_DarkWroughtIron")
        # Outer threshold, lintel & side post track frame
        b.add_box((2.64, 0.22, 0.09), (0, 0, 0.045), mat=m_dark, bevel=0.01)
        b.add_box((2.64, 0.22, 0.11), (0, 0, 2.12), mat=m_dark, bevel=0.01)
        for sx in (-1.27, 1.27):
            b.add_box((0.10, 0.22, 2.14), (sx, 0, 1.08), mat=m_dark, bevel=0.01)
        # Two slightly staggered sliding shoji panels inside tracks
        for p_idx, (px, py) in enumerate(((-0.58, -0.03), (0.58, 0.03))):
            # Perimeter cedar stiles & rails + lower solid kickboard (koshi-ita)
            b.add_box((1.22, 0.045, 0.44), (px, py, 0.31), mat=m_cedar, bevel=0.006, tile_m=0.8)
            b.add_box((1.22, 0.045, 0.06), (px, py, 2.02), mat=m_cedar, bevel=0.005)
            for ex in (px - 0.58, px + 0.58):
                b.add_box((0.06, 0.045, 1.96), (ex, py, 1.07), mat=m_cedar, bevel=0.005)
            # Translucent washi paper pane
            b.add_box((1.12, 0.012, 1.48), (px, py, 1.26), mat=m_paper, bevel=0.002, uv_mode="planar_xz")
            # Crisp kumiko cedar lattice muntins (4x6 grid)
            for kx in np.linspace(px - 0.36, px + 0.36, 3):
                b.add_box((0.022, 0.034, 1.48), (float(kx), py, 1.26), mat=m_cedar, bevel=0.002)
            for kz in np.linspace(0.76, 1.78, 5):
                b.add_box((1.12, 0.034, 0.022), (px, py, float(kz)), mat=m_cedar, bevel=0.002)
            # Recessed dark bronze hikite finger pull
            b.add_box((0.06, 0.052, 0.11), (px + (0.44 if p_idx == 0 else -0.44), py, 0.88), mat=m_bronze, bevel=0.005)

    elif name == "SM_W12_IshiDoro":
        m_stone = get_mat_idx("MossyGraniteLantern", "W12_MossyGraniteStatue")
        m_paper = get_mat_idx("LanternWarmCore", "W12_ShojiPaper")
        # Traditional carved hexagonal Kasuga Japanese granite garden lantern (2.15m)
        # Stepped hexagonal kiso base
        b.add_cyl(0.44, 0.41, 0.14, (0, 0, 0.07), segs=6, mat=m_stone, smooth=False)
        b.add_cyl(0.35, 0.30, 0.14, (0, 0, 0.21), segs=6, mat=m_stone, smooth=False)
        # Tapered carved pedestal shaft (sao) with central ring knot
        b.add_lathe(
            [(0.17, 0.28), (0.14, 0.64), (0.165, 0.68), (0.14, 0.72), (0.135, 1.08), (0.17, 1.12)],
            (0, 0, 0), segs=16, mat=m_stone, smooth=True,
        )
        # Flared lotus-petal chudai middle platform
        b.add_cyl(0.18, 0.34, 0.16, (0, 0, 1.20), segs=6, mat=m_stone, smooth=False)
        b.add_cyl(0.35, 0.35, 0.06, (0, 0, 1.31), segs=6, mat=m_stone, smooth=False)
        # Hollowed hexagonal fire-box (hibukuro): 6 carved stone corner pillars + warm paper glow core
        b.add_cyl(0.17, 0.17, 0.34, (0, 0, 1.51), segs=6, mat=m_paper, smooth=False)
        for k in range(6):
            ang = k * math.pi / 3.0
            b.add_cyl(0.038, 0.036, 0.36, (0.24 * math.cos(ang), 0.24 * math.sin(ang), 1.52), segs=8, mat=m_stone)
        # Sweeping upturned hexagonal umbrella roof (kasa) with corner scrolls (warabite)
        b.add_lathe(
            [(0.28, 1.70), (0.48, 1.72), (0.42, 1.82), (0.26, 1.94), (0.12, 2.00)],
            (0, 0, 0), segs=6, mat=m_stone, smooth=False,
        )
        for k in range(6):
            ang = k * math.pi / 3.0
            b.add_sphere(0.055, (0.45 * math.cos(ang), 0.45 * math.sin(ang), 1.77), mat=m_stone)
        # Carved lotus-bud jewel finial (hoju)
        b.add_lathe(
            [(0.11, 2.00), (0.09, 2.05), (0.105, 2.11), (0.055, 2.18), (0.008, 2.24)],
            (0, 0, 0), segs=14, mat=m_stone, smooth=True,
        )

    elif name == "SM_W12_ToriiGate":
        m_verm = get_mat_idx("VermilionLacquer", "W12_VermilionLacquer")
        m_black = get_mat_idx("BlackLacquerCap", "W12_VictorianBlackLacquer")
        m_stone = get_mat_idx("ToriiStoneBase", "japanese_stone_wall", "stone_wall")
        m_gold = get_mat_idx("ToriiGoldPlaque", "W12_TarnishedBrass")
        # Twin slightly inward-canting round vermilion pillars on dark stone kamebara pedestals
        for sx in (-1.0, 1.0):
            b.add_cyl(0.32, 0.26, 0.56, (sx * 1.24, 0, 0.28), segs=16, mat=m_stone)
            b.add_cyl(0.27, 0.25, 0.14, (sx * 1.22, 0, 0.58), segs=16, mat=m_black)
            b.add_loft_tube([(sx * 1.22, 0, 0.58), (sx * 1.12, 0, 3.44)], [0.19, 0.165], segs=18, mat=m_verm)
            # Decorative black collar ring (daiwa) near top of pillar
            b.add_cyl(0.21, 0.21, 0.14, (sx * 1.13, 0, 3.24), segs=18, mat=m_black)
        # Lower tie-beam (nuki) passing through pillars with black mortise wedges (kusabi)
        b.add_box((3.22, 0.18, 0.24), (0, 0, 2.74), mat=m_verm, bevel=0.02)
        for sx in (-1.15, 1.15):
            b.add_box((0.52, 0.24, 0.10), (sx, 0, 2.74), mat=m_black, bevel=0.01)
        # Central inscribed black & gold name tablet (gakuzuka) between beams
        b.add_box((0.46, 0.14, 0.58), (0, 0, 3.12), mat=m_black, bevel=0.015)
        b.add_box((0.36, 0.16, 0.46), (0, 0, 3.12), mat=m_gold, bevel=0.008)
        # Sweeping upturned curved upper lintel (shimaki vermilion + kasagi black cap!)
        xs = np.linspace(-2.05, 2.05, 15)
        shim_pts = [(float(x), 0.0, 3.48 + 0.28 * ((abs(float(x)) / 2.05) ** 2.4)) for x in xs]
        kasa_pts = [(float(x), 0.0, 3.66 + 0.34 * ((abs(float(x)) / 2.05) ** 2.4)) for x in xs]
        b.add_loft_tube(shim_pts, [(0.16, 0.11)] * len(shim_pts), segs=8, mat=m_verm, smooth=False)
        b.add_loft_tube(kasa_pts, [(0.24, 0.14)] * len(kasa_pts), segs=8, mat=m_black, smooth=False)

    # =========================================================================
    # WAVE 2: VENICE (4)
    # =========================================================================
    elif name == "SM_W12_VeniceBridge":
        m_istrian = get_mat_idx("IstrianStone", "plaster_stone_wall_01", "W12_WeatheredGreekMarble", "marble_01")
        m_brick = get_mat_idx("VeniceBrick", "Bricks094", "red_brick_plaster_patch_02", "Bricks085")
        m_step = get_mat_idx("BridgeSteps", "PavingStones130", "plaster_stone_wall_01", "Concrete031")
        # Graceful arched Venetian masonry vault running along X (-2.50 to +2.50)
        n_seg = 17
        xs = np.linspace(-2.50, 2.50, n_seg)
        def deck_z(x: float) -> float:
            return 0.18 + 0.86 * math.cos(min(1.0, abs(x) / 2.50) * math.pi * 0.5)
        def arch_z(x: float) -> float:
            u = abs(x) / 1.85
            if u >= 1.0:
                return 0.0
            return 0.78 * math.sqrt(max(0.0, 1.0 - u * u))
        # Build arched bridge masonry body (brick spandrels + Istrian stone arch ring + stepped deck)
        pts_front = [(float(x), deck_z(float(x))) for x in xs]
        pts_arch = [(float(x), arch_z(float(x))) for x in reversed(xs)]
        b.add_extruded_poly_y(pts_front + pts_arch, -0.96, 0.96, mat=m_brick, tile_m=1.4)
        # Carved Istrian stone arch voussoir ring & central keystone on both facades (-Y and +Y)
        for sy in (-0.98, 0.98):
            ring_pts = [(float(x), sy, arch_z(float(x)) + 0.07) for x in np.linspace(-1.82, 1.82, 15)]
            b.add_loft_tube(ring_pts, [(0.08, 0.10)] * len(ring_pts), segs=6, mat=m_istrian, smooth=False)
            b.add_box((0.24, 0.14, 0.28), (0.0, sy, 0.86), mat=m_istrian, bevel=0.02)
        # Shallow broad Istrian stone stairs ascending both sides of crown
        for sx in np.linspace(-2.22, 2.22, 15):
            fx = float(sx)
            b.add_box((0.30, 1.84, 0.09), (fx, 0.0, deck_z(fx) + 0.03), mat=m_step, bevel=0.012, tile_m=1.2)
        # Flanking carved Istrian stone balustrades with turned balusters & molded handrails
        for sy in (-0.92, 0.92):
            rail_pts = [(float(x), sy, deck_z(float(x)) + 0.76) for x in np.linspace(-2.35, 2.35, 13)]
            base_pts = [(float(x), sy, deck_z(float(x)) + 0.09) for x in np.linspace(-2.35, 2.35, 13)]
            b.add_loft_tube(base_pts, [(0.13, 0.09)] * len(base_pts), segs=6, mat=m_istrian, smooth=False)
            b.add_loft_tube(rail_pts, [(0.15, 0.08)] * len(rail_pts), segs=6, mat=m_istrian, smooth=False)
            for bx in np.linspace(-2.05, 2.05, 13):
                fx = float(bx)
                zb = deck_z(fx) + 0.14
                b.add_lathe(
                    [(0.055, 0.0), (0.038, 0.12), (0.068, 0.28), (0.036, 0.46), (0.055, 0.58)],
                    (fx, sy, zb), segs=10, mat=m_istrian,
                )
            # End newel piers
            for px in (-2.42, 2.42):
                b.add_box((0.28, 0.28, 0.92), (px, sy, deck_z(px) + 0.38), mat=m_istrian, bevel=0.02)
                b.add_sphere(0.11, (px, sy, deck_z(px) + 0.90), mat=m_istrian)

    elif name == "SM_W12_Gondola":
        m_black = get_mat_idx("GondolaLacquer", "W12_VictorianBlackLacquer")
        m_velvet = get_mat_idx("GondolaVelvet", "W12_CrimsonVelvet")
        m_steel = get_mat_idx("FerroSteel", "Metal022", "Metal029")
        m_gold = get_mat_idx("GondolaBrass", "W12_TarnishedBrass")
        m_wood = get_mat_idx("GondolaFloor", "W12_DarkOakTimber")
        # Sleek 6.1m curved Venetian gondola hull along X (-3.05 bow to +3.05 stern)
        n_st, n_prof = 19, 11
        outer_g, inner_g = [], []
        for si in range(n_st):
            u = -1.0 + 2.0 * si / float(n_st - 1)
            x = u * 2.95
            beam = max(0.025, 0.64 * math.sin(max(0.01, (1.0 - abs(u) ** 1.65)) * math.pi * 0.5))
            # Dramatic Venetian upward rocker sweep at bow and stern!
            keel_z = 0.02 + 0.52 * (abs(u) ** 3.2)
            sheer_z = 0.44 + 0.46 * (abs(u) ** 2.4)
            ro, ri = [], []
            for pi in range(n_prof):
                s = -1.0 + 2.0 * pi / float(n_prof - 1)
                y_o = s * beam * (0.32 + 0.68 * math.sqrt(abs(s)))
                z_o = keel_z + (sheer_z - keel_z) * (abs(s) ** 1.35)
                ro.append(b.bm.verts.new(Vector((x, y_o, z_o))))
                ri.append(b.bm.verts.new(Vector((x, y_o * 0.88, z_o + (0.04 if abs(s) < 0.7 else 0.0)))))
            outer_g.append(ro)
            inner_g.append(ri)
        faces = []
        for si in range(n_st - 1):
            for pi in range(n_prof - 1):
                faces.append(b.bm.faces.new((outer_g[si][pi], outer_g[si + 1][pi], outer_g[si + 1][pi + 1], outer_g[si][pi + 1])))
                faces.append(b.bm.faces.new((inner_g[si][pi + 1], inner_g[si + 1][pi + 1], inner_g[si + 1][pi], inner_g[si][pi])))
            for ei in (0, n_prof - 1):
                faces.append(b.bm.faces.new((outer_g[si][ei], outer_g[si + 1][ei], inner_g[si + 1][ei], inner_g[si][ei])))
        b._finish_new_faces(faces, m_black, smooth=True, tile_m=1.2)
        # Forward & stern lacquered closed decks
        b.add_box((1.15, 0.56, 0.05), (-1.85, 0, 0.54), mat=m_black, bevel=0.015, rot_deg=(0, -8, 0))
        b.add_box((1.15, 0.56, 0.05), (1.85, 0, 0.54), mat=m_black, bevel=0.015, rot_deg=(0, 8, 0))
        # Ornate crimson-velvet cushioned passenger armchair + brass seahorse trim
        b.add_box((0.56, 0.82, 0.22), (0.16, 0, 0.28), mat=m_velvet, bevel=0.03)
        b.add_box((0.18, 0.82, 0.44), (0.42, 0, 0.52), mat=m_velvet, bevel=0.03)
        for sy in (-0.42, 0.42):
            b.add_box((0.58, 0.08, 0.26), (0.18, sy, 0.46), mat=m_black, bevel=0.015)
            b.add_loft_tube([(0.05, sy * 1.12, 0.48), (-0.08, sy * 1.12, 0.62), (0.06, sy * 1.12, 0.72)], [0.025, 0.022, 0.018], segs=8, mat=m_gold)
        # Rear wooden forcola oarlock & slender long oar
        b.add_loft_tube([(1.52, 0.36, 0.48), (1.55, 0.40, 0.72), (1.48, 0.38, 0.88)], [0.04, 0.035, 0.028], segs=8, mat=m_wood)
        b.add_loft_tube([(-0.40, 0.38, 0.62), (2.40, 0.44, 0.88)], [0.022, 0.022], segs=8, mat=m_wood)
        # Iconic brushed-steel Venetian FERRO prow ornament (-X bow: curved spine + 6 forward teeth + doge-hat axe crest!)
        b.add_extruded_poly_y(
            [
                (-2.82, 0.58), (-2.96, 0.76), (-3.02, 1.02), (-3.16, 1.16),
                (-3.04, 1.24), (-2.84, 1.18), (-2.76, 1.06), (-2.88, 0.96), (-2.76, 0.66),
            ],
            -0.018, 0.018, mat=m_steel, tile_m=0.6,
        )
        for ti in range(6):
            tz = 0.66 + ti * 0.062
            b.add_box((0.15, 0.026, 0.024), (-3.02 - ti * 0.008, 0.0, tz), mat=m_steel, bevel=0.004)

    elif name == "SM_W12_PalazzoFacade":
        m_plaster = get_mat_idx("VenetianOchre", "W12_OchreVenetianPlaster")
        m_stone = get_mat_idx("IstrianStone", "plaster_stone_wall_01", "W12_WeatheredGreekMarble")
        m_tile = get_mat_idx("CoppiRoof", "clay_roof_tiles_02", "clay_roof_tiles", "RoofingTiles014B")
        m_glass = get_mat_idx("PalazzoGlass", "W12_LeadedWindowGlass")
        m_wood = get_mat_idx("VenetianShutters", "W12_DarkOakTimber")
        # Istrian stone waterline plinth & ground quay storey
        b.add_box((4.64, 1.08, 1.10), (0, 0.04, 0.55), mat=m_stone, bevel=0.025, tile_m=1.4)
        # Main ochre-terracotta Venetian palazzo masonry wall
        b.add_box((4.58, 0.92, 4.35), (0, 0.12, 3.28), mat=m_plaster, bevel=0.025, tile_m=1.6)
        # Water-gate arched doorway on ground floor
        b.add_box((1.16, 0.18, 1.62), (0, -0.44, 0.96), mat=m_wood, bevel=0.015)
        b.add_extruded_poly_y(
            [(-0.74, 1.66), (0.0, 2.22), (0.74, 1.66), (0.58, 1.56), (0.0, 2.02), (-0.58, 1.56)],
            -0.54, -0.34, mat=m_stone, tile_m=1.0,
        )
        # Piano-nobile Venetian Gothic triple-lancet ogee-arch polifora loggia + marble balcony!
        b.add_box((2.48, 0.62, 0.16), (0, -0.60, 2.86), mat=m_stone, bevel=0.025)
        for bx in np.linspace(-1.08, 1.08, 9):
            b.add_lathe([(0.05, 0), (0.035, 0.15), (0.06, 0.30), (0.035, 0.46), (0.05, 0.56)], (float(bx), -0.84, 2.94), segs=10, mat=m_stone)
        b.add_box((2.46, 0.14, 0.09), (0, -0.84, 3.54), mat=m_stone, bevel=0.015)
        # 3 Gothic ogee-arch lancets + slender Istrian marble columns + quatrefoil medallions
        for lx in (-0.72, 0.0, 0.72):
            b.add_box((0.60, 0.12, 1.54), (lx, -0.36, 3.74), mat=m_glass, bevel=0.005, uv_mode="planar_xz")
            b.add_extruded_poly_y(
                [(lx - 0.34, 4.44), (lx, 4.86), (lx + 0.34, 4.44), (lx + 0.25, 4.36), (lx, 4.68), (lx - 0.25, 4.36)],
                -0.48, -0.30, mat=m_stone, tile_m=0.8,
            )
            b.add_cyl(0.11, 0.11, 0.08, (lx, -0.42, 4.94), segs=10, mat=m_stone, rot_deg=(90, 0, 0))
        for cx in (-1.08, -0.36, 0.36, 1.08):
            b.add_cyl(0.065, 0.058, 1.62, (cx, -0.42, 3.74), segs=12, mat=m_stone)
        # Flanking side windows with louvered dark timber shutters
        for sx in (-1.68, 1.68):
            b.add_box((0.58, 0.10, 1.18), (sx, -0.36, 3.76), mat=m_glass, bevel=0.005)
            b.add_box((0.70, 0.22, 0.10), (sx, -0.44, 3.12), mat=m_stone, bevel=0.015)
            b.add_box((0.28, 0.08, 1.18), (sx - 0.44, -0.42, 3.76), mat=m_wood, bevel=0.01)
            b.add_box((0.28, 0.08, 1.18), (sx + 0.44, -0.42, 3.76), mat=m_wood, bevel=0.01)
        # Moulded stone eaves cornice + overhanging terracotta coppi tiled roof overhang
        b.add_box((4.72, 0.42, 0.18), (0, -0.48, 5.38), mat=m_stone, bevel=0.025)
        b.add_extruded_poly_x([(-0.82, 5.42), (0.62, 5.92), (0.62, 5.44), (-0.74, 5.32)], -2.38, 2.38, mat=m_tile, tile_m=1.2)

    elif name == "SM_W12_CanalPali":
        m_pali = get_mat_idx("VenetianPali", "W12_VenetianStripePali")
        m_rope = get_mat_idx("MooringRope", "Rope001")
        m_brass = get_mat_idx("PaliCap", "W12_TarnishedBrass")
        # Cluster of 3 traditional striped Venetian canal mooring poles with waterline algae & rope lashings
        poles = [
            ((0.0, 0.0, 1.42), 0.135, 0.115, 2.84, (0.0, 0.0, 0.0)),
            ((-0.26, -0.18, 1.24), 0.115, 0.100, 2.48, (4.5, -5.0, 0.0)),
            ((0.25, -0.14, 1.16), 0.112, 0.098, 2.32, (3.5, 6.0, 0.0)),
        ]
        for ctr, r1, r2, h, rot in poles:
            b.add_cyl(r1, r2, h, ctr, segs=18, mat=m_pali, rot_deg=rot, uv_mode="cyl_z")
            top_z = ctr[2] + h * 0.5
            # Turned wooden/gilded finial ball cap
            b.add_sphere(r2 * 1.08, (ctr[0] * 0.85, ctr[1] * 0.85, top_z + r2 * 0.6), mat=m_brass)
        # Heavy wound hemp mooring rope lashing the 3 poles together around Z = 1.15..1.48
        for zi in range(6):
            zz = 1.16 + zi * 0.056
            pts = [(0.36 * math.cos(a), -0.08 + 0.30 * math.sin(a), zz) for a in np.linspace(0, 2 * math.pi, 21)]
            b.add_loft_tube(pts, [0.028] * len(pts), segs=8, mat=m_rope, cap_ends=False)

    # =========================================================================
    # WAVE 2: GLOBE THEATRE (3)
    # =========================================================================
    elif name == "SM_W12_TudorGallery":
        m_plaster = get_mat_idx("TudorPlaster", "white_stucco", "white_plaster_rough_01", "damaged_plaster")
        m_oak = get_mat_idx("TudorOak", "W12_DarkOakTimber")
        m_brick = get_mat_idx("TudorBrickPlinth", "medieval_red_brick", "W12_LondonSootBrick", "Bricks097")
        m_thatch = get_mat_idx("GlobeThatch", "thatch_roof_angled", "reed_roof_03", "ThatchedRoof001A")
        # Tudor red-brick foundation plinth
        b.add_box((4.42, 1.38, 0.62), (0, 0.06, 0.31), mat=m_brick, bevel=0.025, tile_m=1.4)
        # Back half-timbered lime-plaster amphitheatre wall + side lime-plaster return piers (iconic B&W Tudor contrast!)
        b.add_box((4.36, 0.42, 4.18), (0, 0.54, 2.71), mat=m_plaster, bevel=0.015, tile_m=1.6)
        for sx in (-2.04, 2.04):
            b.add_box((0.26, 1.06, 4.12), (sx, 0.04, 2.68), mat=m_plaster, bevel=0.012, tile_m=1.4)
        b.add_box((4.40, 1.36, 0.16), (0, 0.06, 2.66), mat=m_oak, bevel=0.015)
        b.add_box((4.40, 1.36, 0.18), (0, 0.06, 4.66), mat=m_oak, bevel=0.015)
        # Cream lime-plaster apron spandrel panels beneath each gallery rail for high-contrast Tudor read
        for z_ap in (0.98, 3.08):
            b.add_box((4.10, 0.08, 0.58), (0, -0.46, z_ap), mat=m_plaster, bevel=0.008, tile_m=1.2)
            for ax in (-1.39, 0.0, 1.39):
                b.add_loft_tube([(ax - 0.56, -0.50, z_ap - 0.26), (ax + 0.56, -0.50, z_ap + 0.26)], [0.045, 0.045], segs=6, mat=m_oak)
                b.add_loft_tube([(ax + 0.56, -0.50, z_ap - 0.26), (ax - 0.56, -0.50, z_ap + 0.26)], [0.045, 0.045], segs=6, mat=m_oak)
        # Half-timbering framing on both back wall & front gallery bay posts
        for px in (-2.08, -0.70, 0.70, 2.08):
            b.add_box((0.20, 0.20, 4.14), (px, -0.52, 2.68), mat=m_oak, bevel=0.015)
            b.add_box((0.18, 0.48, 4.14), (px, 0.54, 2.68), mat=m_oak, bevel=0.012)
        # Diagonal Elizabethan timber cross-bracing on back plaster wall
        for bx in (-1.39, 0.0, 1.39):
            for z_lo, z_hi in ((0.72, 2.54), (2.78, 4.54)):
                b.add_loft_tube([(bx - 0.60, 0.32, z_lo), (bx + 0.60, 0.32, z_hi)], [0.065, 0.065], segs=6, mat=m_oak)
                b.add_loft_tube([(bx + 0.60, 0.32, z_lo), (bx - 0.60, 0.32, z_hi)], [0.065, 0.065], segs=6, mat=m_oak)
        # Two tiers of turned Elizabethan oak gallery balustrades along front (-Y)
        for z_floor in (1.28, 3.38):
            b.add_box((4.32, 0.14, 0.10), (0, -0.52, z_floor + 0.44), mat=m_oak, bevel=0.012)
            for bx in np.linspace(-1.88, 1.88, 17):
                if any(abs(float(bx) - px) < 0.14 for px in (-2.08, -0.70, 0.70, 2.08)):
                    continue
                b.add_lathe([(0.038, 0), (0.026, 0.10), (0.044, 0.22), (0.026, 0.34), (0.038, 0.42)], (float(bx), -0.52, z_floor), segs=8, mat=m_oak)
        # Steeply pitched overhanging thatched playhouse roof eaves!
        b.add_extruded_poly_x(
            [(-1.02, 4.46), (0.86, 5.56), (0.98, 5.56), (0.98, 4.66), (-0.84, 4.30)],
            -2.34, 2.34, mat=m_thatch, tile_m=0.95,
        )

    elif name == "SM_W12_GlobeCanopy":
        m_heavens = get_mat_idx("GlobeHeavens", "W12_GlobeHeavensCanopy")
        m_marble = get_mat_idx("MarbledStageCol", "W12_WeatheredGreekMarble", "marble_01")
        m_gold = get_mat_idx("GildedCapital", "W12_TarnishedBrass")
        m_oak = get_mat_idx("StageOak", "W12_DarkOakTimber")
        m_thatch = get_mat_idx("CanopyThatch", "thatch_roof_angled", "reed_roof_03", "ThatchedRoof001A")
        # Twin tall Elizabethan marbled stage columns with gilded Corinthian-inspired capitals & bases
        for sx in (-1.68, 1.68):
            b.add_box((0.58, 0.58, 0.24), (sx, -0.78, 0.12), mat=m_oak, bevel=0.02)
            b.add_lathe([(0.24, 0.24), (0.20, 0.36), (0.18, 3.16), (0.22, 3.24)], (sx, -0.78, 0), segs=20, mat=m_marble, smooth=True)
            b.add_lathe([(0.21, 3.22), (0.28, 3.38), (0.32, 3.48)], (sx, -0.78, 0), segs=16, mat=m_gold, smooth=True)
            b.add_box((0.56, 0.56, 0.14), (sx, -0.78, 3.55), mat=m_gold, bevel=0.02)
        # Deep coffered Elizabethan canopy cornice box + painted indigo-gold "Heavens" frieze & underside ceiling!
        b.add_box((4.26, 2.74, 0.44), (0, 0.0, 3.84), mat=m_heavens, bevel=0.025, uv_mode="planar_xz")
        b.add_box((4.38, 2.86, 0.11), (0, 0.0, 4.08), mat=m_gold, bevel=0.015)
        b.add_box((4.38, 2.86, 0.09), (0, 0.0, 3.60), mat=m_gold, bevel=0.012)
        # Painted "Heavens" underside panel with exact planar 0..1 UVs showing sun & gold stars!
        b.add_box((3.92, 2.42, 0.06), (0, 0.0, 3.59), mat=m_heavens, bevel=0.004, uv_mode="planar_xy")
        # Pitched thatched roof hip above the canopy cornice
        b.add_extruded_poly_x(
            [(-1.52, 4.08), (0.0, 4.92), (1.52, 4.08), (1.36, 4.02), (-1.36, 4.02)],
            -2.24, 2.24, mat=m_thatch, tile_m=0.95,
        )

    elif name == "SM_W12_TheatreBench":
        m_oak = get_mat_idx("PlayhouseOak", "oak_wood_planks", "medieval_wood", "Planks039")
        m_dark = get_mat_idx("BalustradeOak", "W12_DarkOakTimber")
        # Thick beveled weathered oak gallery bench seat + splayed carved trestle legs + stretcher
        b.add_box((2.42, 0.42, 0.075), (0, -0.14, 0.48), mat=m_oak, bevel=0.012, tile_m=1.0)
        for lx in (-0.96, 0.0, 0.96):
            b.add_extruded_poly_x([(-0.34, 0.0), (0.06, 0.0), (0.02, 0.45), (-0.30, 0.45)], lx - 0.055, lx + 0.055, mat=m_dark, tile_m=0.8)
        b.add_box((2.10, 0.08, 0.09), (0, -0.14, 0.20), mat=m_dark, bevel=0.01)
        # Attached Elizabethan rear balustrade rail with turned balusters & end newels
        b.add_box((2.44, 0.14, 0.10), (0, 0.30, 0.05), mat=m_dark, bevel=0.012)
        b.add_box((2.48, 0.16, 0.10), (0, 0.30, 1.02), mat=m_oak, bevel=0.015)
        for px in (-1.16, 1.16):
            b.add_box((0.14, 0.14, 1.06), (px, 0.30, 0.53), mat=m_dark, bevel=0.012)
            b.add_sphere(0.075, (px, 0.30, 1.11), mat=m_oak)
        for bx in np.linspace(-0.88, 0.88, 9):
            b.add_lathe([(0.042, 0), (0.028, 0.18), (0.052, 0.44), (0.028, 0.70), (0.042, 0.88)], (float(bx), 0.30, 0.10), segs=10, mat=m_dark)

    # =========================================================================
    # WAVE 2: YUKON (3)
    # =========================================================================
    elif name == "SM_W12_CoveredWagon":
        m_wood = get_mat_idx("WagonPlanks", "weathered_brown_planks", "Planks040", "Planks039")
        m_dark = get_mat_idx("WagonFrame", "W12_DarkOakTimber")
        m_iron = get_mat_idx("WagonIron", "W12_DarkWroughtIron")
        m_canvas = get_mat_idx("WagonCanvas", "W12_CanvasWagonTarp")
        m_rope = get_mat_idx("WagonRope", "Rope001")
        # 4 large 12-spoked iron-rimmed wooden pioneer wheels (rear R=0.66m, front R=0.54m)
        for sx in (-0.88, 0.88):
            b.add_spoked_wheel((sx, 0.96, 0.66), 0.66, 0.08, spokes=12, mat_wood=m_dark, mat_iron=m_iron, axis="X")
            b.add_spoked_wheel((sx, -1.04, 0.54), 0.54, 0.08, spokes=12, mat_wood=m_dark, mat_iron=m_iron, axis="X")
        # Heavy wooden axles + undercarriage reach beam + front hitch tongue
        b.add_box((1.88, 0.14, 0.14), (0, 0.96, 0.66), mat=m_dark, bevel=0.015)
        b.add_box((1.88, 0.14, 0.14), (0, -1.04, 0.54), mat=m_dark, bevel=0.015)
        b.add_box((0.14, 2.40, 0.12), (0, -0.04, 0.62), mat=m_dark, bevel=0.012)
        b.add_loft_tube([(0, -1.04, 0.54), (0, -2.28, 0.72)], [0.052, 0.036], segs=8, mat=m_dark)
        # Flared planked Conestoga wooden wagon bed with vertical side ribs & iron bands
        b.add_box((1.44, 3.04, 0.10), (0, 0.02, 0.78), mat=m_wood, bevel=0.012, tile_m=1.1)
        for sx in (-0.70, 0.70):
            b.add_box((0.08, 3.06, 0.62), (sx, 0.02, 1.12), mat=m_wood, bevel=0.012, rot_deg=(0, 8 if sx > 0 else -8, 0), tile_m=1.1)
            for ry in np.linspace(-1.25, 1.25, 6):
                b.add_box((0.04, 0.07, 0.64), (sx + (0.06 if sx > 0 else -0.06), float(ry), 1.12), mat=m_iron, bevel=0.005)
        b.add_box((1.46, 0.08, 0.58), (0, 1.50, 1.10), mat=m_wood, bevel=0.012)
        b.add_box((1.44, 0.08, 0.44), (0, -1.46, 1.02), mat=m_wood, bevel=0.012)
        # Front driver's plank bench
        b.add_box((1.38, 0.34, 0.07), (0, -1.24, 1.32), mat=m_dark, bevel=0.01)
        # 5 arched wooden bow ribs + pleated cinched oiled-canvas Conestoga wagon cover!
        n_y, n_a = 17, 17
        outer_c, inner_c = [], []
        for iy in range(n_y):
            v = -1.0 + 2.0 * iy / float(n_y - 1)
            y = v * 1.56
            # Classic Conestoga flare at front & rear hoops + subtle sag between ribs!
            rib_wave = 0.035 * math.cos(v * 4.0 * math.pi)
            flare = 0.14 * (v ** 2)
            ro, ri = [], []
            for ia in range(n_a):
                ang = math.pi * ia / float(n_a - 1)  # 0 (+X) -> pi (-X)
                ca, sa = math.cos(ang), math.sin(ang)
                rx = (0.82 + flare * 0.6 + rib_wave)
                rz = (1.16 + flare + rib_wave)
                x_v = rx * ca
                z_v = 1.38 + rz * sa
                ro.append(b.bm.verts.new(Vector((x_v, y, z_v))))
                ri.append(b.bm.verts.new(Vector((x_v * 0.94, y, 1.38 + (rz - 0.045) * sa))))
            outer_c.append(ro)
            inner_c.append(ri)
        c_faces = []
        for iy in range(n_y - 1):
            for ia in range(n_a - 1):
                c_faces.append(b.bm.faces.new((outer_c[iy][ia], outer_c[iy + 1][ia], outer_c[iy + 1][ia + 1], outer_c[iy][ia + 1])))
                c_faces.append(b.bm.faces.new((inner_c[iy][ia + 1], inner_c[iy + 1][ia + 1], inner_c[iy + 1][ia], inner_c[iy][ia])))
            for ei in (0, n_a - 1):
                c_faces.append(b.bm.faces.new((outer_c[iy][ei], outer_c[iy + 1][ei], inner_c[iy + 1][ei], inner_c[iy][ei])))
        for ia in range(n_a - 1):
            c_faces.append(b.bm.faces.new((outer_c[0][ia + 1], outer_c[0][ia], inner_c[0][ia], inner_c[0][ia + 1])))
            c_faces.append(b.bm.faces.new((outer_c[-1][ia], outer_c[-1][ia + 1], inner_c[-1][ia + 1], inner_c[-1][ia])))
        b._finish_new_faces(c_faces, m_canvas, smooth=True, tile_m=1.4)
        # Exposed wooden bow ribs inside front & rear open arches + rope tie-downs
        for ry in (-1.48, 0.0, 1.48):
            hpts = [(0.78 * math.cos(a), ry, 1.38 + 1.12 * math.sin(a)) for a in np.linspace(0, math.pi, 13)]
            b.add_loft_tube(hpts, [0.024] * len(hpts), segs=6, mat=m_dark)
        for sx in (-0.82, 0.82):
            b.add_loft_tube([(sx, -1.48, 1.38), (sx, 1.48, 1.38)], [0.018, 0.018], segs=6, mat=m_rope)

    elif name == "SM_W12_CanyonRidgeRock":
        m_rock = get_mat_idx("YukonGranite", "Rock051", "cliff_side", "Rock063")
        m_moss = get_mat_idx("YukonMossRock", "Rock059", "Rock030", "Rock051")
        # Multi-strata fractured dark Yukon granite crag & canyon ledge outcrop
        b.add_displaced_rock((0.0, 0.15, 1.15), (1.75, 1.05, 1.55), mat=m_rock, seed=501, strata=1.0, subdiv=3)
        b.add_displaced_rock((-1.25, -0.18, 0.72), (1.05, 0.88, 1.05), mat=m_rock, seed=502, strata=0.85, subdiv=3)
        b.add_displaced_rock((1.35, -0.05, 0.88), (1.12, 0.82, 1.24), mat=m_rock, seed=503, strata=0.95, subdiv=3)
        # Overhanging fractured rock shelf & base talus boulders
        b.add_displaced_rock((0.25, -0.55, 0.54), (1.15, 0.70, 0.68), mat=m_moss, seed=504, strata=0.70, subdiv=3)
        b.add_displaced_rock((-1.65, -0.78, 0.28), (0.52, 0.44, 0.36), mat=m_moss, seed=505, strata=0.35, subdiv=2)
        b.add_displaced_rock((1.55, -0.82, 0.30), (0.58, 0.42, 0.38), mat=m_moss, seed=506, strata=0.35, subdiv=2)
        b.add_displaced_rock((-0.35, -1.04, 0.22), (0.44, 0.36, 0.28), mat=m_rock, seed=507, strata=0.30, subdiv=2)

    elif name == "SM_W12_GoldSluice":
        m_plank = get_mat_idx("SluicePlanks", "Planks040", "weathered_brown_planks", "Planks039")
        m_bark = get_mat_idx("CorralRails", "Bark015", "Bark008", "knotted_pine_bark")
        m_iron = get_mat_idx("MinerIron", "Rust009", "W12_DarkWroughtIron")
        # Inclined Klondike wooden gold-panning sluice trough (X=-1.45 high -> X=+1.45 low)
        slope = -11.5
        t_rot = (0.0, -slope, 0.0)
        b.add_box((2.75, 0.56, 0.05), (0, -0.25, 0.72), mat=m_plank, bevel=0.008, rot_deg=t_rot, tile_m=1.0)
        for sy in (-0.52, 0.02):
            b.add_box((2.78, 0.05, 0.28), (0, sy, 0.84), mat=m_plank, bevel=0.008, rot_deg=t_rot, tile_m=1.0)
        # 11 transverse wooden gold-trapping riffle bars inside trough
        for rx in np.linspace(-1.05, 1.15, 11):
            fx = float(rx)
            rz = 0.75 - fx * math.tan(math.radians(11.5))
            b.add_box((0.045, 0.48, 0.045), (fx, -0.25, rz), mat=m_plank, bevel=0.004, rot_deg=t_rot)
        # Flared wooden upper gravel hopper box at high end (-X)
        b.add_box((0.72, 0.84, 0.34), (-1.28, -0.25, 1.12), mat=m_plank, bevel=0.012, rot_deg=(0, 8, 0))
        # Bolted A-frame timber trestle legs supporting sluice
        for lx, lh in ((-1.10, 0.94), (0.0, 0.72), (1.05, 0.50)):
            b.add_box((0.09, 0.09, lh), (lx, -0.58, lh * 0.5), mat=m_bark, bevel=0.008, rot_deg=(12, 0, 0))
            b.add_box((0.09, 0.09, lh), (lx, 0.08, lh * 0.5), mat=m_bark, bevel=0.008, rot_deg=(-12, 0, 0))
            b.add_box((0.09, 0.78, 0.08), (lx, -0.25, lh - 0.06), mat=m_bark, bevel=0.008)
        # Iron miner's gold pan & shovel leaning beside trough
        b.add_lathe([(0.14, 0.0), (0.21, 0.07), (0.23, 0.08), (0.19, 0.06), (0.13, 0.01)], (0.65, -0.82, 0.0), segs=18, mat=m_iron, cap_top=False)
        # Integrated 3-rail weathered split-rail Yukon corral fence section behind sluice (+Y)
        for px in (-1.65, 0.0, 1.65):
            b.add_cyl(0.072, 0.065, 1.32, (px, 0.58, 0.66), segs=8, mat=m_bark)
        for rz in (0.36, 0.74, 1.12):
            b.add_loft_tube([(-1.78, 0.54, rz), (0.0, 0.62, rz + 0.02), (1.78, 0.54, rz - 0.02)], [0.052, 0.050, 0.048], segs=7, mat=m_bark)

    # =========================================================================
    # WAVE 2: YUKON 1900 (3)
    # =========================================================================
    elif name == "SM_W12_RailTrestle":
        m_timber = get_mat_idx("TrestleTimber", "weathered_brown_planks", "oak_wood_planks", "Planks039")
        m_dark = get_mat_idx("TrestleCreosote", "W12_DarkOakTimber")
        m_rail = get_mat_idx("SteelRails", "Rust009", "rusty_metal_04", "W12_DarkWroughtIron")
        # Heavy-timber Klondike narrow-gauge mine-rail trestle bridge bay (X=-2.2..+2.2, H=3.18m)
        for bx in (-1.65, 0.0, 1.65):
            # 4 battered heavy timber trestle legs per bent (outer legs canted outward at base!)
            b.add_loft_tube([(bx, -1.08, 0.0), (bx, -0.68, 2.74)], [(0.11, 0.11), (0.10, 0.10)], segs=6, mat=m_timber, smooth=False)
            b.add_loft_tube([(bx, 1.08, 0.0), (bx, 0.68, 2.74)], [(0.11, 0.11), (0.10, 0.10)], segs=6, mat=m_timber, smooth=False)
            b.add_loft_tube([(bx, -0.44, 0.0), (bx, -0.32, 2.74)], [(0.10, 0.10), (0.10, 0.10)], segs=6, mat=m_timber, smooth=False)
            b.add_loft_tube([(bx, 0.44, 0.0), (bx, 0.32, 2.74)], [(0.10, 0.10), (0.10, 0.10)], segs=6, mat=m_timber, smooth=False)
            # Horizontal bent cap beam, mid ledger, sill & diagonal X-bracing
            b.add_box((0.28, 2.38, 0.18), (bx, 0, 0.09), mat=m_dark, bevel=0.012)
            b.add_box((0.26, 2.02, 0.16), (bx, 0, 1.44), mat=m_timber, bevel=0.012)
            b.add_box((0.28, 1.84, 0.24), (bx, 0, 2.74), mat=m_dark, bevel=0.015)
            # Bent X-braces
            b.add_loft_tube([(bx, -0.96, 0.22), (bx, 0.80, 1.40)], [0.055, 0.055], segs=6, mat=m_timber)
            b.add_loft_tube([(bx, 0.96, 0.22), (bx, -0.80, 1.40)], [0.055, 0.055], segs=6, mat=m_timber)
            b.add_loft_tube([(bx, -0.80, 1.50), (bx, 0.66, 2.64)], [0.055, 0.055], segs=6, mat=m_timber)
            b.add_loft_tube([(bx, 0.80, 1.50), (bx, -0.66, 2.64)], [0.055, 0.055], segs=6, mat=m_timber)
        # Longitudinal heavy stringer beams & sway-bracing between bents
        for sy in (-0.54, 0.54):
            b.add_box((4.42, 0.22, 0.26), (0, sy, 2.94), mat=m_dark, bevel=0.015)
            for span_x in (-0.825, 0.825):
                b.add_loft_tube([(span_x - 0.78, sy * 1.4, 0.30), (span_x + 0.78, sy * 1.4, 2.58)], [0.055, 0.055], segs=6, mat=m_timber)
                b.add_loft_tube([(span_x + 0.78, sy * 1.4, 0.30), (span_x - 0.78, sy * 1.4, 2.58)], [0.055, 0.055], segs=6, mat=m_timber)
        # 13 closely spaced timber crossties (sleepers) + wooden outer guard timbers
        for tx in np.linspace(-2.06, 2.06, 13):
            b.add_box((0.18, 1.76, 0.12), (float(tx), 0, 3.10), mat=m_timber, bevel=0.01)
        for gy in (-0.74, 0.74):
            b.add_box((4.44, 0.12, 0.10), (0, gy, 3.20), mat=m_dark, bevel=0.01)
        # Dual I-profile rusted narrow-gauge steel rails (0.91m gauge) spiked along top!
        for ry in (-0.455, 0.455):
            b.add_box((4.46, 0.09, 0.025), (0, ry, 3.17), mat=m_rail, bevel=0.003)
            b.add_box((4.46, 0.028, 0.075), (0, ry, 3.21), mat=m_rail, bevel=0.002)
            b.add_box((4.46, 0.056, 0.032), (0, ry, 3.26), mat=m_rail, bevel=0.005)

    elif name == "SM_W12_OreCart":
        m_rust = get_mat_idx("RivetedIron", "Rust009", "rusty_metal_04", "W12_DarkWroughtIron")
        m_iron = get_mat_idx("CartWheels", "W12_DarkWroughtIron")
        m_wood = get_mat_idx("CartTimberFrame", "Planks040", "W12_DarkOakTimber")
        m_ore = get_mat_idx("YukonOre", "Rock051", "Rock059", "Rock030")
        m_gold = get_mat_idx("GoldVein", "W12_TarnishedBrass")
        # 4 flanged cast-iron narrow-gauge mine wheels + twin steel axles
        for ax in (-0.42, 0.42):
            b.add_cyl(0.032, 0.032, 0.96, (ax, 0, 0.19), segs=12, mat=m_iron, rot_deg=(90, 0, 0))
            for sy in (-0.44, 0.44):
                # Wheel tread + inner rail flange!
                b.add_cyl(0.185, 0.185, 0.065, (ax, sy, 0.19), segs=20, mat=m_iron, rot_deg=(90, 0, 0))
                b.add_cyl(0.215, 0.215, 0.018, (ax, sy + (-0.035 if sy > 0 else 0.035), 0.19), segs=20, mat=m_iron, rot_deg=(90, 0, 0))
                b.add_cyl(0.075, 0.075, 0.09, (ax, sy, 0.19), segs=12, mat=m_rust, rot_deg=(90, 0, 0))
        # Bolted heavy timber bumper chassis frame
        for sy in (-0.36, 0.36):
            b.add_box((1.52, 0.11, 0.12), (0, sy, 0.34), mat=m_wood, bevel=0.012)
        for sx in (-0.68, 0.0, 0.68):
            b.add_box((0.12, 0.88, 0.11), (sx, 0, 0.34), mat=m_wood, bevel=0.012)
        # Trapezoidal flared riveted steel-plate ore hopper body (open top!)
        b.add_box((1.12, 0.68, 0.06), (0, 0, 0.43), mat=m_rust, bevel=0.008)
        for sy, ang in ((-0.42, -14.0), (0.42, 14.0)):
            b.add_box((1.28, 0.055, 0.64), (0, sy, 0.74), mat=m_rust, bevel=0.008, rot_deg=(ang, 0, 0))
        for sx, ang in ((-0.64, 14.0), (0.64, -14.0)):
            b.add_box((0.055, 0.88, 0.64), (sx, 0, 0.74), mat=m_rust, bevel=0.008, rot_deg=(0, ang, 0))
        # Rolled top rim lip + vertical angle-iron stiffener ribs + rivet studs + rear push bar
        for sy in (-0.50, 0.50):
            b.add_box((1.44, 0.06, 0.05), (0, sy, 1.05), mat=m_iron, bevel=0.008)
            for rx in (-0.42, 0.0, 0.42):
                b.add_box((0.055, 0.04, 0.64), (rx, sy * 0.90, 0.74), mat=m_iron, bevel=0.005, rot_deg=(-14 if sy < 0 else 14, 0, 0))
        for sx in (-0.72, 0.72):
            b.add_box((0.06, 1.04, 0.05), (sx, 0, 1.05), mat=m_iron, bevel=0.008)
        b.add_loft_tube([(0.70, -0.34, 0.94), (0.86, -0.34, 0.98), (0.86, 0.34, 0.98), (0.70, 0.34, 0.94)], [0.020] * 4, segs=8, mat=m_iron)
        # Heaped rough Yukon granite ore chunks + glinting gold-quartz veins filling hopper
        ore_pts = [
            ((0.0, 0.0, 0.94), (0.44, 0.32, 0.24), m_ore, 701),
            ((-0.34, 0.12, 0.90), (0.28, 0.24, 0.20), m_ore, 702),
            ((0.34, -0.10, 0.92), (0.30, 0.24, 0.22), m_ore, 703),
            ((0.10, -0.18, 0.98), (0.22, 0.18, 0.16), m_ore, 704),
            ((-0.14, 0.16, 1.02), (0.16, 0.14, 0.13), m_gold, 705),
            ((0.22, 0.12, 1.00), (0.12, 0.11, 0.10), m_gold, 706),
        ]
        for ctr, rads, om, sd in ore_pts:
            b.add_displaced_rock(ctr, rads, mat=om, seed=sd, subdiv=2, flat_bottom=False)

    elif name == "SM_W12_LogCabinBay":
        m_log = get_mat_idx("SpruceLogs", "Bark015", "knotted_pine_bark", "Bark013")
        m_chink = get_mat_idx("CabinChinking", "white_plaster_rough_01", "Concrete031")
        m_plank = get_mat_idx("CabinPlanks", "Planks040", "weathered_brown_planks", "Planks039")
        m_glass = get_mat_idx("CabinGlass", "W12_LeadedWindowGlass")
        m_iron = get_mat_idx("CabinHinges", "W12_DarkWroughtIron")
        # Stone foundation sill
        b.add_box((3.92, 0.92, 0.34), (0, 0.08, 0.17), mat=m_chink, bevel=0.025)
        # 10 courses of rough-hewn horizontal spruce logs with saddle-notched extending corners!
        log_r = 0.145
        for li in range(10):
            lz = 0.42 + li * 0.255
            # Front & back horizontal logs extending cleanly past cabin corners
            b.add_cyl(log_r, log_r, 4.24, (0, -0.16, lz), segs=12, mat=m_log, rot_deg=(0, 90, 0))
            b.add_cyl(log_r, log_r, 4.24, (0, 0.38, lz), segs=12, mat=m_log, rot_deg=(0, 90, 0))
            # Pale chinking mortar strips tucked between log courses
            if li > 0:
                b.add_box((3.56, 0.56, 0.07), (0, 0.11, lz - 0.13), mat=m_chink, bevel=0.005)
            # Interlocking perpendicular cross-logs at both corners (staggered half-course height!)
            cz = lz + 0.125
            for cx in (-1.78, 1.78):
                b.add_cyl(log_r * 0.96, log_r * 0.96, 1.18, (cx, 0.11, cz), segs=12, mat=m_log, rot_deg=(90, 0, 0))
        # Recessed timber plank cabin door (left) with iron strap hinges
        b.add_box((0.94, 0.16, 1.98), (-0.78, -0.28, 1.32), mat=m_plank, bevel=0.015)
        b.add_box((1.10, 0.22, 0.12), (-0.78, -0.28, 2.34), mat=m_plank, bevel=0.012)
        for hz in (0.78, 1.88):
            b.add_box((0.56, 0.04, 0.06), (-0.98, -0.37, hz), mat=m_iron, bevel=0.004)
        # Shuttered multi-pane cabin window (right) with open plank shutters
        b.add_box((0.88, 0.14, 0.94), (0.76, -0.28, 1.62), mat=m_glass, bevel=0.006, uv_mode="planar_xz")
        b.add_box((1.06, 0.24, 0.12), (0.76, -0.32, 1.10), mat=m_plank, bevel=0.012)
        b.add_box((1.06, 0.24, 0.12), (0.76, -0.32, 2.14), mat=m_plank, bevel=0.012)
        b.add_box((0.06, 0.16, 0.94), (0.76, -0.32, 1.62), mat=m_plank, bevel=0.006)
        b.add_box((0.88, 0.16, 0.06), (0.76, -0.32, 1.62), mat=m_plank, bevel=0.006)
        # Open wooden shutters flanking window
        for sx in (0.14, 1.38):
            b.add_box((0.36, 0.07, 0.94), (sx, -0.36, 1.62), mat=m_plank, bevel=0.008)
        # Pitched split-shake overhanging log cabin roof eaves + porch support posts
        b.add_extruded_poly_x([(-1.05, 2.74), (0.64, 3.62), (0.74, 3.62), (0.74, 2.86), (-0.92, 2.58)], -2.26, 2.26, mat=m_plank, tile_m=1.2)
        for px in (-1.68, 1.68):
            b.add_cyl(0.085, 0.078, 2.56, (px, -0.82, 1.34), segs=10, mat=m_log)
        b.add_cyl(0.095, 0.095, 4.10, (0, -0.82, 2.62), segs=10, mat=m_log, rot_deg=(0, 90, 0))
    else:
        raise ValueError(f"Unknown hero asset spec: {name}")

    # --- Finalize BMesh -> Blender Object
    me = bpy.data.meshes.new(name)
    b.bm.to_mesh(me)
    b.bm.free()
    me.uv_layers[0].name = "UVMap"
    me.uv_layers.active_index = 0
    for m in mat_objs:
        me.materials.append(m)
    me.update()

    obj = bpy.data.objects.new(name, me)
    scene.collection.objects.link(obj)

    # Strict base-center pivot (X=mid, Y=mid, minZ=0.0) in real-world meters
    lo, hi = SPC["world_bounds"]([obj])
    pivot = Vector(((lo.x + hi.x) * 0.5, (lo.y + hi.y) * 0.5, lo.z))
    obj.data.transform(Matrix.Translation(-pivot))
    obj.data.update()
    lo, hi = SPC["world_bounds"]([obj])
    dims = hi - lo
    bounds_m = [round(float(dims.x), 4), round(float(dims.y), 4), round(float(dims.z), 4)]
    bounds_uu = [round(float(dims.x) * 100.0, 2), round(float(dims.y) * 100.0, 2), round(float(dims.z) * 100.0, 2)]
    pivot_min_z = round(float(lo.z), 6)
    tris = SPC["triangles"](obj)

    # Export deterministic UM_FBX_v1 binary FBX (1.0x real-world meters = 100 UU)
    fbx_path = asset_dir / f"{name}.fbx"
    orig_fbx_kwargs = SPC["fbx_kwargs"]
    def mesh_only_fbx_kwargs(pr):
        kw = orig_fbx_kwargs(pr)
        kw["object_types"] = {"MESH"}
        return kw
    SPC["fbx_kwargs"] = mesh_only_fbx_kwargs
    SPC["export_fbx"](obj, fbx_path, preset)
    SPC["fbx_kwargs"] = orig_fbx_kwargs

    fbx_header_ok = fbx_path.read_bytes()[:len(FBX_BINARY_MAGIC)] == FBX_BINARY_MAGIC
    fbx_sha = sha256_file(fbx_path)
    fbx_bytes = fbx_path.stat().st_size

    # Render crisp 512x512 Cycles 3/4 studio thumbnail
    thumb_path = thumb_dir / f"{name}.png"
    if not skip_render:
        scene.render.engine = "CYCLES"
        scene.cycles.device = "CPU"
        scene.cycles.samples = 24
        scene.cycles.use_denoising = True
        scene.cycles.max_bounces = 4
        scene.cycles.diffuse_bounces = 2
        scene.cycles.glossy_bounces = 2
        scene.render.threads_mode = "FIXED"
        scene.render.threads = 6
        scene.render.resolution_x = THUMB_SIZE
        scene.render.resolution_y = THUMB_SIZE
        scene.render.resolution_percentage = 100
        scene.render.image_settings.file_format = "PNG"
        vts = [i.identifier for i in scene.view_settings.bl_rna.properties["view_transform"].enum_items]
        scene.view_settings.view_transform = "AgX" if "AgX" in vts else "Standard"
        scene.view_settings.exposure = 0.25

        world = bpy.data.worlds.new("StudioWorld")
        scene.world = world
        world.use_nodes = True
        bg = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
        bg.inputs["Color"].default_value = (0.14, 0.16, 0.20, 1.0)
        bg.inputs["Strength"].default_value = 0.62

        max_dim = max(float(dims.x), float(dims.y), float(dims.z), 0.2)
        bpy.ops.mesh.primitive_circle_add(vertices=48, radius=max_dim * 3.5, fill_type="NGON", location=(0.0, 0.0, -0.0005))
        ground = bpy.context.active_object
        gmat = bpy.data.materials.new("StudioGround")
        gmat.use_nodes = True
        gbsdf = next(n for n in gmat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        gbsdf.inputs["Base Color"].default_value = (0.16, 0.18, 0.21, 1.0)
        gbsdf.inputs["Roughness"].default_value = 0.88
        ground.data.materials.append(gmat)

        def add_sun(lname: str, direction: tuple[float, float, float], energy: float, color: tuple[float, float, float], angle_deg: float):
            ld = bpy.data.lights.new(lname, "SUN")
            ld.energy = energy
            ld.color = color
            ld.angle = math.radians(angle_deg)
            lo_obj = bpy.data.objects.new(lname, ld)
            lo_obj.rotation_euler = Vector(direction).normalized().to_track_quat("-Z", "Y").to_euler()
            scene.collection.objects.link(lo_obj)

        add_sun("Key", (-0.52, 0.58, -0.72), 3.1, (1.0, 0.96, 0.90), 6.0)
        add_sun("Fill", (0.72, 0.45, -0.45), 1.25, (0.82, 0.90, 1.0), 18.0)
        add_sun("Rim", (0.25, -0.85, -0.45), 1.45, (0.95, 0.97, 1.0), 10.0)

        cam_data = bpy.data.cameras.new("StudioCam")
        cam_data.lens = 50.0
        cam_data.sensor_width = 36.0
        cam_obj = bpy.data.objects.new("StudioCam", cam_data)
        scene.collection.objects.link(cam_obj)
        scene.camera = cam_obj

        center = Vector((0.0, 0.0, float(hi.z) * 0.48))
        # Slightly lower camera angle for GlobeCanopy so painted underside Heavens is also visible!
        view_dir = Vector((0.58, -0.78, 0.12 if name == "SM_W12_GlobeCanopy" else 0.36)).normalized()
        cam_right = Vector((0.0, 0.0, 1.0)).cross(view_dir).normalized()
        cam_up = view_dir.cross(cam_right).normalized()
        corners = [Vector((cx, cy, cz)) - center for cx in (lo.x, hi.x) for cy in (lo.y, hi.y) for cz in (lo.z, hi.z)]
        tan_hf = (18.0 / 50.0) * 0.78
        req_dist = 0.25
        for c in corners:
            req_dist = max(req_dist, c.dot(view_dir) + max(abs(c.dot(cam_right)), abs(c.dot(cam_up))) / tan_hf)
        cam_obj.location = center + view_dir * req_dist
        cam_obj.rotation_euler = (center - cam_obj.location).to_track_quat("-Z", "Y").to_euler()
        cam_data.clip_start = max(0.002, req_dist * 0.005)
        cam_data.clip_end = max(100.0, req_dist * 20.0)

        scene.render.filepath = str(thumb_path)
        bpy.ops.render.render(write_still=True)

    # Independent FBX round-trip verification
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(fbx_path))
    rt_meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    rt_arms = [o for o in bpy.context.scene.objects if o.type == "ARMATURE"]
    rt_tris = sum(SPC["triangles"](o) for o in rt_meshes)
    rt_uv = [l.name for l in rt_meshes[0].data.uv_layers] if rt_meshes else []
    rt_mats = [m.name if m else None for m in rt_meshes[0].data.materials] if rt_meshes else []
    rt_lo, _rt_hi = SPC["world_bounds"](rt_meshes) if rt_meshes else (Vector((0, 0, 0)), Vector((0, 0, 0)))

    rt_ok = (
        fbx_header_ok
        and len(rt_meshes) == 1
        and len(rt_arms) == 0
        and rt_tris > 0
        and len(rt_uv) >= 1
        and len(rt_mats) >= 1
        and abs(float(rt_lo.z)) <= 0.003
    )

    rec_scale = float(spec["scale"])
    res = {
        "key": f"hero_w12:{name}",
        "slug": name,
        "fbxName": name,
        "category": "hero_procedural_cc0pbr",
        "tier": "hero",
        "wave": int(spec["wave"]),
        "map": spec["map"],
        "usedByMaps": [spec["map"]],
        "title": spec["title"],
        "author": "Unmatched Procedural Blender 5.2 + CC0 PBR",
        "license": "Project-Original + CC0-1.0 PBR",
        "sourceLibrary": "blender_procedural_cc0pbr",
        "sourceUrl": "local://tools/art/map_surface/build_wave12_hero_props.py",
        "fbxPath": rel_posix(fbx_path),
        "fbxSha256": fbx_sha,
        "fbxBytes": fbx_bytes,
        "fbxBinaryValid": fbx_header_ok,
        "trisAfter": int(tris),
        "roundtripTris": int(rt_tris),
        "boundsM": bounds_m,
        "boundsUU": bounds_uu,
        "recommendedTabletopScale": rec_scale,
        "tabletopBoundsUU": [round(v * rec_scale, 2) for v in bounds_uu],
        "pivotMinZ": pivot_min_z,
        "roundtripPivotMinZ": round(float(rt_lo.z), 6),
        "uvChannels": rt_uv,
        "materialSlots": len(rt_mats),
        "materialNames": rt_mats,
        "texturesNormalized": mat_tex_records,
        "thumbnailPath": rel_posix(thumb_path) if thumb_path.is_file() else None,
        "roundtripPassed": bool(rt_ok),
        "blenderVersion": bpy.app.version_string,
        "status": "ok" if rt_ok else "failed",
        "notes": [],
    }
    result_path.write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"[HERO_W{spec['wave']}] {name:26s} ({spec['map']:17s}): {tris:5d}t | {bounds_m}m | M:{len(rt_mats)} | ok={rt_ok}", flush=True)
    return 0 if rt_ok else 1


def run_hero_via_blender(blender_exe: Path, spec: dict[str, Any], skip_render: bool) -> dict[str, Any]:
    with tempfile.TemporaryDirectory(prefix=f"um_hero_{spec['name']}_") as tmp_dir:
        tmp = Path(tmp_dir)
        job_p = tmp / "job.json"
        res_p = tmp / "result.json"
        job_p.write_text(json.dumps({"spec": spec, "result_path": str(res_p), "skip_render": skip_render}), encoding="utf-8")
        cmd = [str(blender_exe), "-b", "--factory-startup", "--python-exit-code", "1", "--python", str(HERE), "--", "--blender-worker", str(job_p)]
        creationflags = 0x08000000 if os.name == "nt" else 0
        proc = subprocess.run(cmd, cwd=str(REPO), capture_output=True, text=True, encoding="utf-8", errors="replace", creationflags=creationflags, timeout=300)
        if res_p.is_file():
            return json.loads(res_p.read_text(encoding="utf-8"))
        tail = "\n".join((proc.stdout + "\n" + proc.stderr).splitlines()[-20:])
        return {**spec, "slug": spec["name"], "fbxName": spec["name"], "status": "failed", "notes": [f"Blender failed (rc={proc.returncode}): {tail}"]}


# --------------------------------------------------------------------------- Contact Sheets & Final Merged Report
def load_font(size: int):
    for c in (r"C:\Windows\Fonts\consolab.ttf", r"C:\Windows\Fonts\consola.ttf", r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\arial.ttf"):
        if Path(c).is_file():
            try:
                return ImageFont.truetype(c, size=size)
            except Exception:
                pass
    return ImageFont.load_default()


def compose_hero_sheet(title: str, records: list[dict[str, Any]], out_path: Path, cols: int = 6, tile_w: int = 400, tile_h: int = 400) -> dict[str, Any]:
    rows = math.ceil(len(records) / cols)
    pad = 14
    header_h = 62
    footer_h = 66
    cell_w = tile_w
    cell_h = tile_h + footer_h
    sheet_w = pad + cols * (cell_w + pad)
    sheet_h = header_h + pad + rows * (cell_h + pad)
    canvas = Image.new("RGB", (sheet_w, sheet_h), (18, 21, 27))
    draw = ImageDraw.Draw(canvas)
    f_h, f_t, f_m = load_font(24), load_font(15), load_font(13)
    draw.rectangle((0, 0, sheet_w, header_h), fill=(26, 31, 40))
    draw.text((pad, 18), f"{title} ({len(records)} assets | UM_FBX_v1 1.0x m | 2K DirectX CC0 PBR)", fill=(236, 240, 246), font=f_h)

    for idx, rec in enumerate(records):
        r_idx, c_idx = divmod(idx, cols)
        x0 = pad + c_idx * (cell_w + pad)
        y0 = header_h + pad + r_idx * (cell_h + pad)
        bcol = (72, 178, 120) if rec.get("status") == "ok" else (220, 72, 72)
        draw.rectangle((x0 - 2, y0 - 2, x0 + cell_w + 1, y0 + cell_h + 1), fill=bcol)
        draw.rectangle((x0, y0, x0 + cell_w - 1, y0 + cell_h - 1), fill=(28, 32, 40))
        tp = (REPO / rec["thumbnailPath"]) if rec.get("thumbnailPath") else None
        if tp and tp.is_file():
            canvas.paste(Image.open(tp).convert("RGB").resize((tile_w, tile_h), Image.Resampling.LANCZOS), (x0, y0))
        else:
            draw.rectangle((x0, y0, x0 + tile_w, y0 + tile_h), fill=(90, 24, 48))
        fy = y0 + tile_h + 5
        draw.text((x0 + 8, fy), f"#{idx + 1:02d} {rec['fbxName']}", fill=(242, 245, 250), font=f_t)
        dims = rec.get("boundsM") or [0, 0, 0]
        tt = rec.get("tabletopBoundsUU") or [0, 0, 0]
        draw.text((x0 + 8, fy + 24), f"[{rec['map']}] {rec.get('trisAfter', 0):,}t | M:{rec.get('materialSlots', 0)}", fill=(176, 198, 220), font=f_m)
        draw.text((x0 + 8, fy + 42), f"{dims[0]:.2f}x{dims[1]:.2f}x{dims[2]:.2f}m (tt H={tt[2]:.1f}uu)", fill=(140, 168, 192), font=f_m)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path, format="PNG", compress_level=6)
    return {"path": rel_posix(out_path), "width": sheet_w, "height": sheet_h, "count": len(records), "sha256": sha256_file(out_path), "bytes": out_path.stat().st_size}


def write_final_merged_report(hero_records: list[dict[str, Any]], hero_sheets: dict[str, Any], custom_pbr_map: dict[str, dict[str, Path]]) -> None:
    cc0_doc = json.loads(CC0_RESULTS_CACHE.read_text(encoding="utf-8")) if CC0_RESULTS_CACHE.is_file() else {"assets": [], "contactSheets": {}}
    cc0_assets = cc0_doc.get("assets", [])
    cc0_models = [a for a in cc0_assets if str(a.get("category", "")).startswith("model") and a.get("status") == "ok"]
    cc0_textures = [a for a in cc0_assets if str(a.get("category", "")).startswith("texture") and a.get("status") == "ok"]
    cc0_skipped = [a for a in cc0_assets if str(a.get("status", "")).startswith("skipped")]
    cc0_failed = [a for a in cc0_assets if a.get("status") == "failed"]

    # Record bespoke CC0-derived 2K PBR texture sets too so UE5 importer has complete texture inventory
    custom_tex_records: list[dict[str, Any]] = []
    for mat_id, paths in sorted(custom_pbr_map.items()):
        n_im = np.asarray(Image.open(paths["N"]).convert("RGB"), dtype=np.float32)
        b_mean = round(float(n_im[..., 2].mean()), 2)
        custom_tex_records.append({
            "key": f"wave12_custom_pbr:{mat_id}",
            "slug": mat_id,
            "category": "texture_cc0_derived",
            "tier": "hero",
            "title": f"{mat_id} (CC0-derived 2K DirectX PBR)",
            "license": "CC0-1.0 derived",
            "sourceLibrary": "wave12_cc0_derived",
            "sourceUrl": "local://tools/art/map_surface/build_wave12_hero_props.py",
            "fbxPath": None,
            "normalBlueMean": b_mean,
            "texturesNormalized": [
                {
                    "slot": "surface",
                    "kind": kind,
                    "path": rel_posix(paths[kind]),
                    "width": TARGET_TEX_SIZE,
                    "height": TARGET_TEX_SIZE,
                    "channels": 3,
                    "colorspace": "sRGB" if kind == "BC" else "Linear",
                    "sha256": sha256_file(paths[kind]),
                    "bytes": paths[kind].stat().st_size,
                }
                for kind in ("BC", "N", "ORM")
            ],
            "status": "ok",
        })

    # Per-map index for quick UE5 layout wiring
    by_map: dict[str, dict[str, list[str]]] = {}
    for m_slug in ("soho", "baskerville-manor", "sherwood-forest", "sarpedon", "azuchi-castle", "venice", "globe-theatre", "yukon", "yukon-1900"):
        by_map[m_slug] = {
            "heroProps": [h["fbxName"] for h in hero_records if h.get("map") == m_slug and h.get("status") == "ok"],
            "cc0CoreModels": [c["fbxName"] for c in cc0_models if m_slug in c.get("usedByMaps", []) and c.get("tier") == "cc0_core"],
            "cc0ExtendedModels": [c["fbxName"] for c in cc0_models if m_slug in c.get("usedByMaps", []) and c.get("tier") != "cc0_core"],
            "cc0Textures": [t["slug"] for t in cc0_textures if m_slug in t.get("usedByMaps", [])],
        }

    all_sheets = {**(cc0_doc.get("contactSheets") or {}), **hero_sheets}
    all_hero_ok = [h for h in hero_records if h.get("status") == "ok"]
    all_hero_fail = [h for h in hero_records if h.get("status") != "ok"]

    # Check normal B-channel health across ALL texture sets
    min_b = 255.0
    for item in cc0_textures + custom_tex_records:
        bm = item.get("normalBlueMean")
        if bm is not None:
            min_b = min(min_b, float(bm))
    for item in cc0_models:
        for t in item.get("texturesNormalized", []):
            if t.get("kind") == "N" and t.get("normalBlueMean") is not None:
                min_b = min(min_b, float(t["normalBlueMean"]))

    report = {
        "schema": "unmatched.map-kit.wave12-assets/1",
        "generatedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "ueImportTargetRoot": "/Game/EnvKit/MapKitLibrary/Wave12",
        "waves": {
            "wave1": ["soho", "baskerville-manor", "sherwood-forest", "sarpedon"],
            "wave2": ["azuchi-castle", "venice", "globe-theatre", "yukon", "yukon-1900"],
        },
        "contracts": {
            "unitsAndScale": "1.0x real-world meters (1 m = 100 UU via UM_FBX_v1 UnitScaleFactor=1.0, matching StarterCC0 1:1; tabletop scale applied per-asset via recommendedTabletopScale)",
            "pivotAndAxes": "base center (X=mid, Y=mid, minZ=0.0); front -Y in Blender -> +X in FBX/UE (+90 deg Z export rotation); up +Z",
            "pbrTextures": "2048x2048 PNG: _BC (sRGB, RGBA for foliage/glass/flame), _N (Linear DirectX, B-mean > 240, color chunks stripped), _ORM (Linear R=AO G=Roughness B=Metallic, color chunks stripped)",
            "legalityGate": "100% CC0-1.0 + Project-Original Blender Procedural (0 NoAI, 0 createdwithai, 0 Quixel/Megaplant/StyleHex/Glowbox/cartoon)",
        },
        "summary": {
            "heroPropsTotal": len(hero_records),
            "heroPropsPassed": len(all_hero_ok),
            "heroPropsFailed": len(all_hero_fail),
            "heroWave1Passed": sum(1 for h in all_hero_ok if h.get("wave") == 1),
            "heroWave2Passed": sum(1 for h in all_hero_ok if h.get("wave") == 2),
            "cc0ModelsPassed": len(cc0_models),
            "cc0CoreModelsPassed": sum(1 for c in cc0_models if c.get("tier") == "cc0_core"),
            "cc0ExtendedModelsPassed": sum(1 for c in cc0_models if c.get("tier") != "cc0_core"),
            "cc0ModelsInnerscenePassed": sum(1 for c in cc0_models if c.get("category") == "model_innerscene"),
            "cc0ModelsPolyhavenPassed": sum(1 for c in cc0_models if c.get("category") == "model_polyhaven"),
            "cc0TexturesPassed": len(cc0_textures),
            "customCc0DerivedTexturesPassed": len(custom_tex_records),
            "cc0Skipped": len(cc0_skipped),
            "cc0Failed": len(cc0_failed),
            "minNormalBlueMean": round(min_b, 2),
            "londonBollardTabletopHeightUU": next((h["tabletopBoundsUU"][2] for h in all_hero_ok if h["fbxName"] == "SM_W12_LondonBollard"), None),
        },
        "contactSheets": all_sheets,
        "byMap": by_map,
        "heroProps": hero_records,
        "cc0Models": cc0_models,
        "cc0Textures": cc0_textures,
        "customHeroTextures": custom_tex_records,
        "skippedOrNotes": cc0_skipped + cc0_failed,
    }
    FINAL_REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    FINAL_REPORT_PATH.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(
        f"\nFinal report written: {rel_posix(FINAL_REPORT_PATH)}\n"
        f"  Hero Props:   {len(all_hero_ok)}/{len(hero_records)} (W1={report['summary']['heroWave1Passed']}, W2={report['summary']['heroWave2Passed']})\n"
        f"  CC0 Models:   {len(cc0_models)} (core={report['summary']['cc0CoreModelsPassed']}, ext={report['summary']['cc0ExtendedModelsPassed']})\n"
        f"  CC0 Textures: {len(cc0_textures)} + {len(custom_tex_records)} bespoke CC0-derived 2K PBR\n"
        f"  Min Normal B: {report['summary']['minNormalBlueMean']} | London Bollard tabletop H: {report['summary']['londonBollardTabletopHeightUU']} UU",
        flush=True,
    )


def orchestrate(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build 42 Wave 1/2 AAA hero architectural & signature props.")
    parser.add_argument("--only", default="", help="Comma-separated SM_W12_* asset names to rebuild.")
    parser.add_argument("--workers", type=int, default=3, help="Parallel Blender workers (default 3).")
    parser.add_argument("--force-textures", action="store_true")
    parser.add_argument("--skip-renders", action="store_true")
    parser.add_argument("--write-final-report", action="store_true", help="Merge CC0 + Hero results into wave12-assets-report.json.")
    parser.add_argument("--report-only", action="store_true", help="Skip Blender build and just write merged final report.")
    parser.add_argument("--blender", default=None)
    args = parser.parse_args(argv)

    t0 = time.time()
    print("=== Step 1: Synthesizing 20 bespoke CC0-derived 2K DirectX PBR material sets ===", flush=True)
    custom_pbr = synthesize_custom_pbr_library(force=args.force_textures)
    print(f"Custom 2K PBR library ready: {len(custom_pbr)} sets.", flush=True)

    existing_hero: dict[str, dict[str, Any]] = {}
    if HERO_RESULTS_CACHE.is_file():
        prev = json.loads(HERO_RESULTS_CACHE.read_text(encoding="utf-8"))
        for r in prev.get("heroProps", []):
            existing_hero[r["fbxName"]] = r

    if not args.report_only:
        only_set = {s.strip() for s in args.only.split(",") if s.strip()}
        selected = [s for s in HERO_SPECS if not only_set or s["name"] in only_set]
        blender_exe = find_blender(args.blender)
        print(f"\n=== Step 2: Building {len(selected)} hero props in Blender ({blender_exe}, {args.workers} workers) ===", flush=True)
        with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
            futs = {pool.submit(run_hero_via_blender, blender_exe, s, args.skip_renders): s for s in selected}
            done = 0
            for fut in as_completed(futs):
                s = futs[fut]
                done += 1
                rec = fut.result()
                existing_hero[s["name"]] = rec
                print(
                    f"[{done:02d}/{len(selected):02d}] {s['name']:26s} status={rec.get('status')} "
                    f"tris={rec.get('trisAfter')} dims={rec.get('boundsM')}m",
                    flush=True,
                )

    ordered_hero = [existing_hero[s["name"]] for s in HERO_SPECS if s["name"] in existing_hero]
    w1_hero = [h for h in ordered_hero if h.get("wave") == 1]
    w2_hero = [h for h in ordered_hero if h.get("wave") == 2]

    hero_sheets: dict[str, Any] = {}
    previews_dir = OUT_ROOT / "previews"
    if w1_hero and not args.skip_renders:
        hero_sheets["heroWave1"] = compose_hero_sheet("Wave 1 Hero Architecture & Signature Props (24)", w1_hero, previews_dir / "sheet_wave12_hero_w1.png", cols=6)
        print(f"Wrote {hero_sheets['heroWave1']['path']}", flush=True)
    if w2_hero and not args.skip_renders:
        hero_sheets["heroWave2"] = compose_hero_sheet("Wave 2 Hero Architecture & Signature Props (18)", w2_hero, previews_dir / "sheet_wave12_hero_w2.png", cols=6)
        print(f"Wrote {hero_sheets['heroWave2']['path']}", flush=True)

    RAW_ROOT.mkdir(parents=True, exist_ok=True)
    HERO_RESULTS_CACHE.write_text(
        json.dumps({"contactSheets": hero_sheets, "heroProps": ordered_hero}, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    if args.write_final_report or args.report_only:
        write_final_merged_report(ordered_hero, hero_sheets, custom_pbr)

    failed = sum(1 for h in ordered_hero if h.get("status") != "ok")
    print(f"Hero build finished in {time.time() - t0:.1f}s | ok={len(ordered_hero) - failed}/{len(ordered_hero)}", flush=True)
    return 0 if failed == 0 else 1


def main() -> int:
    if "--" in sys.argv:
        extra = sys.argv[sys.argv.index("--") + 1:]
        if "--blender-worker" in extra:
            return run_blender_worker_main(extra)
        return orchestrate(extra)
    return orchestrate(sys.argv[1:])


if __name__ == "__main__":
    raise SystemExit(main())
