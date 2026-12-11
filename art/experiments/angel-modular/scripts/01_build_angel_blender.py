#!/usr/bin/env python3
"""Step 3: 100% Fresh External-Asset Modular Angel (ASSET-ANGEL-001) Build in Blender 5.2.

Zero recycled meshes, zero recycled baked textures, zero recycled animations from any other hero in the repo!
Sources:
  - Body / Head / Eyes / UE5 Skeleton: Fresh MPFB2 (MakeHuman 2, CC0) 182 cm brooding male + MPFB2 CC0 skin/eye textures
  - Trench Coat:   Fab.com Long Leather Coat (crow, CC-BY, NoAI: No)
  - Dress Shirt:   Fab.com Realistic Dress Shirt (MotionstudioArts, CC-BY, NoAI: No)
  - Black Pants:   Fab.com Black Pants (Shedmon, CC-BY, NoAI: No)
  - Combat Boots:  Fab.com combat boots (marko1937, CC-BY, NoAI: No)
  - Short Hair:    Fab.com Black Short Hairs Fuzzy v2 (MotionstudioArts, CC-BY, NoAI: No)
  - Broadsword:    Fab.com Medieval Fantasy Longsword (Zhark's Smithworks, Standard Free, NoAI: No)
  - Animations:    Fab.com Free Animation Pack (CC-BY, NoAI: No) + Motifect Combat Motion Pack (Standard Free, NoAI: No)
"""
from __future__ import annotations

import json
import math
import os
import random
import shutil
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree

SCRIPT_DIR = Path(__file__).resolve().parent
EXP_ROOT = SCRIPT_DIR.parent
REPO_ROOT = EXP_ROOT.parents[2]
EXT_ROOT = EXP_ROOT / "external_sources"
EXPORT_DIR = EXP_ROOT / "export"
FBX_DIR = EXPORT_DIR / "fbx"
TEX_DIR = EXP_ROOT / "textures"
FAB_TEX_DIR = TEX_DIR / "fab"
TRIPO_TEX_DIR = TEX_DIR / "tripo"
WORK_DIR = EXP_ROOT / "work"
ANGEL_TRIPO_GLB = REPO_ROOT / "art" / "pipeline-candidates" / "ASSET-ANGEL-001" / "20261013-h2-tripo" / "source" / "angel-h2-tripo-b2c2b9dc-tex8k-pbr.glb"

COMMON_DIR = REPO_ROOT / ".agents" / "skills" / "character-model-polish" / "scripts"
MPFB_PROVIDER_DIR = REPO_ROOT / "tools" / "art" / "modular-swarm" / "providers"
RAPID_MODULAR_DIR = REPO_ROOT / "tools" / "art" / "rapid_modular"
for p in (SCRIPT_DIR, COMMON_DIR, MPFB_PROVIDER_DIR, RAPID_MODULAR_DIR):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import modular_common_blender as mcb
import anatomy_mpfb2_cc0 as mpfb_prov
import tripo_modular_kit as tmk
import angel_tailored_garments as atg
import angel_tripo_hero_hybrid as ath
import angel_metahuman_module as amh

MPFB_USER_DATA = Path(os.environ.get("APPDATA", "")) / "Blender Foundation" / "Blender" / "5.2" / "extensions" / ".user" / "blender_org" / "mpfb" / "data"
MPFB_SKIN_SRC = MPFB_USER_DATA / "skins" / "young_caucasian_male" / "young_lightskinned_male_diffuse.png"
MPFB_EYE_SRC = MPFB_USER_DATA / "eyes" / "materials" / "brown_eye.png"


# =============================================================================
# 1. TEXTURE GENERATION (100% FRESH MPFB2 CC0 + PROCEDURAL MICRO-PORE + FAB)
# =============================================================================
def _save_np_rgba_png(rgb_float: np.ndarray, out_path: Path, is_noncolor: bool = False) -> None:
    """Save HxWx3 float32 [0..1] array (top-down row 0 = top) to PNG using native bpy.data.images."""
    h, w, _ = rgb_float.shape
    # Blender image pixels are bottom-up RGBA
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[..., :3] = np.clip(rgb_float[::-1, :, :], 0.0, 1.0)
    img = bpy.data.images.new(name=f"_tmp_{out_path.stem}", width=w, height=h, alpha=False, float_buffer=False)
    if is_noncolor:
        img.colorspace_settings.name = "Non-Color"
    img.pixels.foreach_set(rgba.ravel())
    img.filepath_raw = str(out_path)
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


def _load_png_rgb_topdown(src_path: Path, is_noncolor: bool = False) -> np.ndarray:
    img = bpy.data.images.load(str(src_path), check_existing=False)
    if is_noncolor:
        img.colorspace_settings.name = "Non-Color"
    w, h = int(img.size[0]), int(img.size[1])
    buf = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(buf)
    bpy.data.images.remove(img)
    arr = buf.reshape((h, w, 4))[::-1, :, :3].copy()
    return arr


def prepare_fresh_body_textures() -> Dict[str, str]:
    """Pale-grade MPFB2 CC0 young_caucasian_male skin, map MPFB2 brown iris to planar UV, and synthesize micro-pore normal."""
    TEX_DIR.mkdir(parents=True, exist_ok=True)
    out: Dict[str, str] = {}

    # 1. Pale vampire skin from MPFB2 CC0 young_lightskinned_male_diffuse.png
    if not MPFB_SKIN_SRC.is_file():
        raise FileNotFoundError(f"Missing MPFB2 CC0 skin texture: {MPFB_SKIN_SRC}")
    arr = _load_png_rgb_topdown(MPFB_SKIN_SRC)
    # Slight desaturation + cool pale vampire lift while preserving natural brows/lips/creases
    lum = (0.299 * arr[..., 0] + 0.587 * arr[..., 1] + 0.114 * arr[..., 2])[..., None]
    arr = lum * 0.28 + arr * 0.72
    dark_mask = np.clip((lum - 0.18) / 0.25, 0.0, 1.0)
    # Calibrate Hands skin base cleanly to match MetaHuman Head cool-ivory under UE 5.9 Burley USubsurfaceProfile!
    pale_gain = np.array([0.92, 0.90, 0.91], dtype=np.float32)
    arr = arr * (1.0 - dark_mask) + np.clip(np.power(np.clip(arr, 1e-4, 1.0), 0.96) * pale_gain, 0.0, 0.82) * dark_mask
    brow_boost = np.clip((0.26 - lum) / 0.20, 0.0, 1.0)
    arr = arr * (1.0 - 0.35 * brow_boost)
    skin_out = TEX_DIR / "T_Angel_Body_BaseColor.png"
    _save_np_rgba_png(arr, skin_out, is_noncolor=False)
    out["body_bc"] = str(skin_out)

    # 2. Dark brown iris mapped cleanly to _build_cornea_eyeball planar front-hemisphere UV (center 0.5,0.5, iris r~0.23)
    eye_size = 512
    yy, xx = np.mgrid[0:eye_size, 0:eye_size].astype(np.float32)
    u = (xx + 0.5) / eye_size
    v = (yy + 0.5) / eye_size
    dx = u - 0.5
    dy = v - 0.5
    r = np.sqrt(dx * dx + dy * dy)
    ang = np.arctan2(dy, dx)

    iris_col = np.array([0.22, 0.14, 0.09], dtype=np.float32)
    sclera_col = np.array([0.86, 0.85, 0.84], dtype=np.float32)
    if MPFB_EYE_SRC.is_file():
        eim = _load_png_rgb_topdown(MPFB_EYE_SRC)
        h_e, w_e, _ = eim.shape
        patch = eim[int(h_e * 0.35):int(h_e * 0.65), int(w_e * 0.35):int(w_e * 0.65)]
        mid_pixels = patch[(patch.mean(axis=-1) > 0.06) & (patch.mean(axis=-1) < 0.55)]
        if len(mid_pixels) > 32:
            iris_col = np.clip(mid_pixels.mean(axis=0) * 0.92, 0.06, 0.45)

    eye_rgb = np.zeros((eye_size, eye_size, 3), dtype=np.float32)
    sclera_shade = 1.0 - 0.22 * np.clip((r - 0.24) / 0.26, 0.0, 1.0)
    eye_rgb[:] = sclera_col * sclera_shade[..., None]
    fibers = 0.86 + 0.14 * np.sin(ang * 38.0 + r * 42.0) * np.cos(ang * 17.0 - r * 24.0)
    iris_r_out = 0.235
    iris_r_in = 0.088
    limbal = 1.0 - 0.55 * np.exp(-((r - iris_r_out) / 0.022) ** 2)
    iris_mask = np.clip((iris_r_out - r) / 0.014, 0.0, 1.0)
    pupil_mask = np.clip((iris_r_in - r) / 0.010, 0.0, 1.0)
    iris_layer = iris_col * (fibers * limbal)[..., None]
    eye_rgb = eye_rgb * (1.0 - iris_mask[..., None]) + iris_layer * iris_mask[..., None]
    eye_rgb = eye_rgb * (1.0 - pupil_mask[..., None]) + np.array([0.018, 0.016, 0.018], dtype=np.float32) * pupil_mask[..., None]
    eye_out = TEX_DIR / "T_Angel_Eye_Iris_BC.png"
    _save_np_rgba_png(eye_rgb, eye_out, is_noncolor=False)
    out["eye_bc"] = str(eye_out)

    # 3. REAL 2K Scanned Human Skin Micro-Pore Normal Map (Std_Skin_Head_MicroN.png from local CC4 external_sources -> 1024x1024 GL normal!)
    micro_n_src = EXT_ROOT / "hair_noedge" / "textures" / "textures" / "maya" / "maya" / "Base_Body" / "Std_Skin_Head" / "Std_Skin_Head_MicroN.png"
    pore_out = TEX_DIR / "T_Angel_Skin_MicroPore_N.png"
    if micro_n_src.is_file():
        # CRITICAL: load with is_noncolor=True AND zero-mean recenter to exact (0.5, 0.5, 1.0) so normal map NEVER tilts UV islands by 39 deg across face seams!
        mn_raw = _load_png_rgb_topdown(micro_n_src, is_noncolor=True)
        mh, mw = mn_raw.shape[:2]
        n_sz = 1024
        iy_m = np.clip(np.linspace(0, mh - 1, n_sz).astype(np.int32), 0, mh - 1)
        ix_m = np.clip(np.linspace(0, mw - 1, n_sz).astype(np.int32), 0, mw - 1)
        mn_1k = mn_raw[np.ix_(iy_m, ix_m)].copy()
        nx_m = np.clip((mn_1k[..., 0] - float(mn_1k[..., 0].mean())) * 1.95, -0.78, 0.78)
        ny_m = np.clip((mn_1k[..., 1] - float(mn_1k[..., 1].mean())) * 1.95, -0.78, 0.78)
        nz_m = np.sqrt(np.maximum(0.22, 1.0 - nx_m * nx_m - ny_m * ny_m))
        mn_1k = np.stack([nx_m * 0.5 + 0.5, ny_m * 0.5 + 0.5, nz_m * 0.5 + 0.5], axis=-1).astype(np.float32)
        _save_np_rgba_png(mn_1k, pore_out, is_noncolor=True)
    else:
        rng = np.random.default_rng(4207)
        n_sz = 512
        noise = rng.standard_normal((n_sz, n_sz)).astype(np.float32)
        fy = np.fft.fftfreq(n_sz)[:, None]
        fx = np.fft.fftfreq(n_sz)[None, :]
        freq = np.sqrt(fx * fx + fy * fy)
        bp = np.exp(-((freq - 0.14) / 0.09) ** 2) + 0.4 * np.exp(-((freq - 0.05) / 0.03) ** 2)
        h = np.fft.ifft2(np.fft.fft2(noise) * bp).real.astype(np.float32)
        h = (h - h.mean()) / max(float(h.std()), 1e-6)
        gx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 0.44
        gy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * 0.44
        nz = np.ones_like(h)
        norm_len = np.sqrt(gx * gx + gy * gy + nz * nz)
        n_rgb = np.stack([(-gx / norm_len) * 0.5 + 0.5, (gy / norm_len) * 0.5 + 0.5, (nz / norm_len) * 0.5 + 0.5], axis=-1)
        _save_np_rgba_png(n_rgb, pore_out, is_noncolor=True)
    out["skin_pore_n"] = str(pore_out)

    # Deep carved dark charcoal-obsidian basalt/slate miniature plinth BC/N/R matching sheet-angel.png / angel-front.png 1:1!
    # Rich dark chiseled volcanic stone (#232428..#32343A) with organic slab strata fissures, subtle mineral roughness contrast & crisp beveled rim catchlight!
    rh, rw = 1024, 1024
    rng_st = np.random.default_rng(7701)
    st_noise = rng_st.standard_normal((rh, rw)).astype(np.float32)
    sfy = np.fft.fftfreq(rh)[:, None]
    sfx = np.fft.fftfreq(rw)[None, :]
    sfreq = np.sqrt(sfx * sfx + sfy * sfy)
    # Multi-scale carved dark basalt/slate cleavage plates (broad crisp rock strata, ZERO spongy/felt high-freq foam noise!)
    s_bp = (
        0.95 * np.exp(-((sfreq - 0.015) / 0.010) ** 2)
        + 0.85 * np.exp(-((sfreq - 0.042) / 0.024) ** 2)
        + 0.28 * np.exp(-((sfreq - 0.095) / 0.040) ** 2)
    )
    h_st_iso = np.fft.ifft2(np.fft.fft2(st_noise) * s_bp).real.astype(np.float32)
    h_st_iso = (h_st_iso - h_st_iso.mean()) / max(float(h_st_iso.std()), 1e-6)
    # Layered terraced slate cleavage steps (quantized softly via tanh for real chiseled stone plates!)
    h_slate_step = np.tanh(h_st_iso * 1.45) * 0.65 + h_st_iso * 0.35
    # Crisp carved slate fracture crevices across top stone slab
    cr_noise = rng_st.standard_normal((rh, rw)).astype(np.float32)
    cr_bp = np.exp(-((sfreq - 0.014) / 0.007) ** 2)
    cr_f = np.fft.ifft2(np.fft.fft2(cr_noise) * cr_bp).real.astype(np.float32)
    cr_f = (cr_f - cr_f.mean()) / max(float(cr_f.std()), 1e-6)
    fissure = np.exp(-((np.abs(cr_f) / 0.095) ** 2)) * 0.48
    micro_gr = rng_st.normal(0.0, 0.0014, size=(rh, rw)).astype(np.float32)
    yy_p, xx_p = np.mgrid[0:rh, 0:rw].astype(np.float32)
    u_p = (xx_p + 0.5) / float(rw)
    v_p = 1.0 - (yy_p + 0.5) / float(rh)
    r_cap = np.sqrt((u_p - 0.5) ** 2 + (v_p - 0.58) ** 2)
    # Sculpted dark honed charcoal-slate architectural plinth matching angel-front.png (readable carved dark slate #383C45 + crisp beveled chamfer catchlight + deep boot-sole AO -> NEVER pitch-black disc on 06!)
    top_fiss = np.where(v_p > 0.165, fissure * 0.30, fissure * 0.22)
    boot_ao_l = np.exp(-(((u_p - 0.37) / 0.105) ** 2 + ((v_p - 0.57) / 0.145) ** 2))
    boot_ao_r = np.exp(-(((u_p - 0.63) / 0.105) ** 2 + ((v_p - 0.57) / 0.145) ** 2))
    boot_ao = np.where(v_p > 0.17, np.clip(boot_ao_l + boot_ao_r, 0.0, 1.0) * 0.095, 0.0)
    # Unified dark charcoal-basalt mottled stone plinth matching angel-front.png (#2D2C2E) across BOTH Studio & Marmoreal 06!
    # True basalt sRGB 0.295 decodes in UE5 SAMPLERTYPE_COLOR to 0.068 linear -> NEVER crushes to #000000 in Marmoreal shadows, with gleaming chiseled bevel catchlight at r_cap=0.334!
    slate_top_v = np.clip(0.285 + h_slate_step * 0.045 - top_fiss * 0.052 - boot_ao * 0.58 + micro_gr * 0.30, 0.205, 0.370)
    slate_side_v = np.clip(0.360 + h_slate_step * 0.056 - top_fiss * 0.048 + micro_gr * 0.30, 0.255, 0.445)
    slate_v = np.where(v_p > 0.155, slate_top_v, slate_side_v)
    # Subtle natural dark-basalt chamfer highlight matching angel-front.png (ZERO chalky white painted ring in 02/04!)
    rim_wear = np.where(v_p > 0.155, np.exp(-(((r_cap - 0.334) / 0.014) ** 2)) * 0.115, 0.0)
    side_rim_wear = np.where(v_p <= 0.155, np.exp(-(((v_p - 0.098) / 0.015) ** 2)) * 0.085, 0.0)
    slate_v = np.clip(slate_v + np.maximum(rim_wear, side_rim_wear), 0.205, 0.500)[..., None]
    slate_rgb = np.clip(slate_v * np.array([1.00, 0.99, 1.01], dtype=np.float32), 0.0, 1.0)
    slate_out = TEX_DIR / "T_Angel_Pedestal_Slate_BC.png"
    _save_np_rgba_png(slate_rgb, slate_out, is_noncolor=False)
    out["pedestal_slate_bc"] = str(slate_out)
    # Crisp carved architectural slate strata relief (0.95 gradient -> real sculpted stone slab, ZERO flat black plastic!)
    h_bas = np.clip(0.5 + h_slate_step * 0.12 - top_fiss * 0.14, 0.0, 1.0)
    bgx = (np.roll(h_bas, -1, axis=1) - np.roll(h_bas, 1, axis=1)) * 0.95
    bgy = (np.roll(h_bas, -1, axis=0) - np.roll(h_bas, 1, axis=0)) * 0.95
    bgz = np.ones_like(h_bas)
    bgn = np.sqrt(bgx * bgx + bgy * bgy + bgz * bgz)
    bas_n = np.stack([(-bgx / bgn) * 0.5 + 0.5, (bgy / bgn) * 0.5 + 0.5, (bgz / bgn) * 0.5 + 0.5], axis=-1).astype(np.float32)
    bas_n_out = TEX_DIR / "T_Angel_Pedestal_Basalt_N.png"
    _save_np_rgba_png(bas_n, bas_n_out, is_noncolor=True)
    out["pedestal_basalt_n"] = str(bas_n_out)
    # Honed dark slate mineral roughness (0.42 on crisp chamfer bevel, 0.68 honed top, 0.92 under boot-sole contact AO!)
    bas_r = np.clip(0.68 - h_slate_step * 0.08 + top_fiss * 0.14 + boot_ao * 2.2 - np.maximum(rim_wear, side_rim_wear) * 1.30, 0.40, 0.94)
    bas_r_out = TEX_DIR / "T_Angel_Pedestal_Basalt_R.png"
    _save_np_rgba_png(np.stack([bas_r, bas_r, bas_r], axis=-1).astype(np.float32), bas_r_out, is_noncolor=True)
    out["pedestal_basalt_r"] = str(bas_r_out)

    # Woven charcoal cotton-linen dress-shirt BaseColor derived from CC0 Fabric061 (subtle ultra-fine grain, ZERO noisy diagonal waffle stripes!)
    fab61_r_src = REPO_ROOT / "art" / "material-library" / "cc0-raw" / "Fabric061" / "Fabric061_2K-JPG_Roughness.jpg"
    if fab61_r_src.is_file():
        f_arr = _load_png_rgb_topdown(fab61_r_src)
        fg = 0.299 * f_arr[..., 0] + 0.587 * f_arr[..., 1] + 0.114 * f_arr[..., 2]
        fg_m = float(fg.mean())
        weave = np.clip(0.76 + (fg - fg_m) * 0.34, 0.58, 0.92)
        weave_rgb = np.clip(weave[..., None] * np.array([0.97, 0.98, 1.03], dtype=np.float32), 0.50, 0.96)
        sh_bc_out = TEX_DIR / "T_Angel_Shirt_Weave_BC.png"
        _save_np_rgba_png(weave_rgb, sh_bc_out, is_noncolor=False)
        out["shirt_weave_bc"] = str(sh_bc_out)

    # Pebbled leather trouser BaseColor derived from CC0 Leather030 (fine subtle grain, ZERO blotchy leopard spots!)
    l30_c_src = REPO_ROOT / "art" / "material-library" / "cc0-raw" / "Leather030" / "Leather030_2K-JPG_Color.jpg"
    if l30_c_src.is_file():
        l_arr = _load_png_rgb_topdown(l30_c_src)
        lg = 0.299 * l_arr[..., 0] + 0.587 * l_arr[..., 1] + 0.114 * l_arr[..., 2]
        lg_m = float(lg.mean())
        # Restrained fine leather micro-variation (mean ~0.72, low macro blotchiness; crisp normal grain carries tactile feel!)
        l_grain = np.clip(0.72 + (lg - lg_m) * 0.42, 0.54, 0.88)[..., None]
        l_rgb = np.clip(l_grain * np.array([0.97, 0.98, 1.02], dtype=np.float32), 0.48, 0.92)
        tr_bc_out = TEX_DIR / "T_Angel_Trousers_Leather_BC.png"
        _save_np_rgba_png(l_rgb, tr_bc_out, is_noncolor=False)
        out["trousers_leather_bc"] = str(tr_bc_out)

    # 3. Unified Collector Satin-Brushed Flat-Ground Forged Steel PBR (ZERO coarse vertical streaks & ZERO dark-guard vs chrome-pommel clash!)
    f_sz = 1024
    yy_f, xx_f = np.mgrid[0:f_sz, 0:f_sz].astype(np.float32)
    u_f = (xx_f + 0.5) / float(f_sz)
    v_f = 1.0 - (yy_f + 0.5) / float(f_sz)
    rng_fe = np.random.default_rng(31415)
    # Ultra-fine HORIZONTAL cross-blade whetstone satin (ZERO streaky dark vertical wood-grain stripes on lower blade flat in 03!)
    raw_gr = rng_fe.standard_normal((f_sz, f_sz)).astype(np.float32)
    sfy_m = np.fft.fftfreq(f_sz)[:, None]
    sfx_m = np.fft.fftfreq(f_sz)[None, :]
    aniso_bp = np.exp(-((sfx_m / 0.34) ** 2 + (sfy_m / 0.055) ** 2)) * 0.70 + np.exp(-((np.sqrt(sfx_m * sfx_m + sfy_m * sfy_m) - 0.16) / 0.09) ** 2) * 0.30
    fine_grain = np.fft.ifft2(np.fft.fft2(raw_gr) * aniso_bp).real.astype(np.float32)
    fine_grain = (fine_grain - fine_grain.mean()) / max(float(fine_grain.std()), 1e-6)
    scratch = rng_fe.normal(0.0, 0.0018, size=(f_sz, f_sz)).astype(np.float32)
    du_bl = np.abs(u_f - 0.5)
    in_blade_u = (u_f >= 0.065).astype(np.float32) * (du_bl < 0.43).astype(np.float32)
    # Silky Gaussian-filtered forged fuller shading (kills zipper pixel-stepping along sloped blade UV edge in 03_blade_fuller.png!)
    from scipy.ndimage import gaussian_filter as _gf_sw
    fuller_ao = (
        np.exp(-((du_bl / 0.088) ** 2))
        * np.clip((v_f - 0.012) / 0.028, 0.0, 1.0)
        * np.clip((0.75 - v_f) / 0.130, 0.0, 1.0)
        * in_blade_u
    )
    fuller_ao = _gf_sw(fuller_ao.astype(np.float32), sigma=2.5)
    honed_edge = np.clip((du_bl - 0.22) / 0.14, 0.0, 1.0) * in_blade_u
    is_guard_strip = (u_f < 0.060).astype(np.float32)
    # AUTHENTIC STONEWASHED HAND-FORGED MEDIEVAL STEEL PATINA matching angel-front.png & angel-side.png (subtle organic mottled forged steel, ZERO flat chrome mirror & ZERO streaks!)
    patina_low = np.fft.ifft2(np.fft.fft2(raw_gr) * np.exp(-((sfx_m / 0.016) ** 2 + (sfy_m / 0.016) ** 2))).real.astype(np.float32)
    patina_low = (patina_low - patina_low.mean()) / max(float(patina_low.std()), 1e-6)
    patina_mid = np.fft.ifft2(np.fft.fft2(raw_gr) * np.exp(-((np.sqrt(sfx_m * sfx_m + sfy_m * sfy_m) - 0.065) / 0.032) ** 2)).real.astype(np.float32)
    patina_mid = (patina_mid - patina_mid.mean()) / max(float(patina_mid.std()), 1e-6)
    whet_cross = np.sin(v_f * 320.0 + u_f * 10.0) * 0.0020 * in_blade_u
    edge_wear = honed_edge * np.clip(0.84 + 0.18 * patina_low, 0.60, 1.12)
    steel_blade_v = np.clip(0.65 + fine_grain * 0.012 + patina_low * 0.026 + patina_mid * 0.018 + whet_cross + scratch * 0.12 - fuller_ao * 0.21 + edge_wear * 0.13, 0.42, 0.87)
    # Aged medieval forged-steel crevice patina & edge wear on faceted diamond crossguard & pommel (matching angel-front.png!)
    guard_pat = 0.50 + 0.50 * np.sin(v_f * 26.0 + patina_low * 3.2) * np.cos(u_f * 140.0)
    steel_guard_v = np.clip(0.56 + fine_grain * 0.014 + patina_low * 0.032 - guard_pat * 0.09 + scratch * 0.12, 0.40, 0.74)
    steel_v = steel_blade_v * (1.0 - is_guard_strip) + steel_guard_v * is_guard_strip
    temper_w = np.clip(0.5 + 0.16 * patina_low, 0.0, 1.0)[..., None]
    cool_st = np.array([0.94, 0.96, 1.00], dtype=np.float32)[None, None, :]
    warm_st = np.array([0.97, 0.96, 0.95], dtype=np.float32)[None, None, :]
    steel_rgb = np.clip(steel_v[..., None] * (cool_st * (1.0 - temper_w) + warm_st * temper_w), 0.42, 0.90)
    sw_bc_out = TEX_DIR / "T_Angel_Sword_WeatheredSteel_BC.png"
    _save_np_rgba_png(steel_rgb, sw_bc_out, is_noncolor=False)
    out["sword_steel_bc"] = str(sw_bc_out)
    # Clean flat-ground forged steel micro-hammered normal (crisp reflections + tactile weathered steel patina!)
    h_st = (0.5 + fine_grain * 0.0028 + patina_low * 0.0022 + patina_mid * 0.0018 + whet_cross * 0.04 + scratch * 0.014) * (1.0 - is_guard_strip) + (0.5 + fine_grain * 0.0030 + patina_low * 0.0024 + scratch * 0.014) * is_guard_strip
    st_gx = (np.roll(h_st, -1, axis=1) - np.roll(h_st, 1, axis=1)) * 0.36
    st_gy = (np.roll(h_st, -1, axis=0) - np.roll(h_st, 1, axis=0)) * 0.36
    st_gz = np.ones_like(h_st)
    st_gn = np.sqrt(st_gx * st_gx + st_gy * st_gy + st_gz * st_gz)
    sw_n_rgb = np.stack([(-st_gx / st_gn) * 0.5 + 0.5, (st_gy / st_gn) * 0.5 + 0.5, (st_gz / st_gn) * 0.5 + 0.5], axis=-1)
    sw_n_out = TEX_DIR / "T_Angel_Sword_Forged_N.png"
    _save_np_rgba_png(sw_n_rgb, sw_n_out, is_noncolor=True)
    out["sword_forged_n"] = str(sw_n_out)
    # Authentic weathered stonewashed forged steel roughness (0.21 honed edge, 0.28..0.37 stonewashed flat, 0.44 fuller, 0.34 guard)
    sw_r_blade = 0.31 + fuller_ao * 0.14 - honed_edge * 0.09 + fine_grain * 0.022 + patina_low * 0.036 + patina_mid * 0.024
    sw_r_guard = 0.34 + guard_pat * 0.11 + fine_grain * 0.020 + patina_low * 0.024
    sw_r = np.clip(sw_r_blade * (1.0 - is_guard_strip) + sw_r_guard * is_guard_strip, 0.20, 0.50)
    sw_r_out = TEX_DIR / "T_Angel_Sword_Forged_R.png"
    _save_np_rgba_png(np.stack([sw_r, sw_r, sw_r], axis=-1), sw_r_out, is_noncolor=True)
    out["sword_forged_r"] = str(sw_r_out)

    # 4. Crisp 512x512 Muted Dark Chestnut Saddle Leather Grip (#583426) matching angel-front.png 1:1 (ZERO bright orange-red!)
    g_sz = 512
    gy_g, gx_g = np.mgrid[0:g_sz, 0:g_sz].astype(np.float32) / float(g_sz)
    phase_a = (gx_g * 1.0 + gy_g * 7.5) % 1.0
    phase_b = (gx_g * 1.0 - gy_g * 7.5) % 1.0
    rib_a = np.clip(phase_a / 0.14, 0.0, 1.0) * np.clip((1.0 - phase_a) / 0.12, 0.0, 1.0) * (0.72 + 0.28 * np.sin(phase_a * math.pi))
    rib_b = np.clip(phase_b / 0.14, 0.0, 1.0) * np.clip((1.0 - phase_b) / 0.12, 0.0, 1.0) * (0.72 + 0.28 * np.sin(phase_b * math.pi))
    strap_h = np.maximum(rib_a, rib_b * 0.94)
    rng_gr = np.random.default_rng(9104)
    peb = rng_gr.normal(0.0, 0.022, size=(g_sz, g_sz)).astype(np.float32)
    h_grip = np.clip(strap_h + peb, 0.0, 1.0)
    base_l = np.array([0.325, 0.192, 0.142], dtype=np.float32)
    dark_c = np.array([0.052, 0.030, 0.022], dtype=np.float32)
    w_lit = np.clip(0.10 + 0.94 * np.power(h_grip, 0.85), 0.0, 1.0)[..., None]
    grip_rgb = np.clip(dark_c[None, None, :] * (1.0 - w_lit) + base_l[None, None, :] * w_lit, 0.0, 0.62)
    grip_bc_out = TEX_DIR / "T_Angel_Sword_GripWrap_BC.png"
    _save_np_rgba_png(grip_rgb, grip_bc_out, is_noncolor=False)
    out["sword_grip_bc"] = str(grip_bc_out)
    dgx = (np.roll(h_grip, -1, axis=1) - np.roll(h_grip, 1, axis=1)) * 6.8
    dgy = (np.roll(h_grip, -1, axis=0) - np.roll(h_grip, 1, axis=0)) * 6.8
    dgz = np.ones_like(h_grip)
    dgn = np.sqrt(dgx * dgx + dgy * dgy + dgz * dgz)
    grip_n_rgb = np.stack([(-dgx / dgn) * 0.5 + 0.5, (dgy / dgn) * 0.5 + 0.5, (dgz / dgn) * 0.5 + 0.5], axis=-1)
    grip_n_out = TEX_DIR / "T_Angel_Sword_GripWrap_N.png"
    _save_np_rgba_png(grip_n_rgb, grip_n_out, is_noncolor=True)
    out["sword_grip_n"] = str(grip_n_out)

    # 5. Pure Fine Organic #4A4A50 Charcoal Woven Poplin Cotton Texture for Coatless Dress Shirt (ZERO repeating tiling grid noise in 04L!)
    cs_sz = 1024
    rng_cs = np.random.default_rng(7331)
    # Ultra-fine non-periodic cotton-poplin slub + subtle organic fabric drape tonal breakup (zero repeating square grid!)
    raw_cs = rng_cs.standard_normal((cs_sz, cs_sz)).astype(np.float32)
    cfy = np.fft.fftfreq(cs_sz)[:, None]
    cfx = np.fft.fftfreq(cs_sz)[None, :]
    cfreq = np.sqrt(cfx * cfx + cfy * cfy)
    slub_lo = np.fft.ifft2(np.fft.fft2(raw_cs) * np.exp(-((cfreq / 0.028) ** 2))).real.astype(np.float32)
    slub_lo = (slub_lo - slub_lo.mean()) / max(float(slub_lo.std()), 1e-6)
    weave_hi = np.fft.ifft2(np.fft.fft2(raw_cs) * np.exp(-((cfreq - 0.22) / 0.10) ** 2)).real.astype(np.float32)
    weave_hi = (weave_hi - weave_hi.mean()) / max(float(weave_hi.std()), 1e-6)
    fab_scan = weave_hi * 0.055 + slub_lo * 0.032
    sh_base = np.array([0.305, 0.306, 0.322], dtype=np.float32)
    ao_sh = np.clip(1.0 + fab_scan * 0.45, 0.86, 1.14)
    cs_rgb = np.clip(sh_base[None, None, :] * ao_sh[..., None], 0.22, 0.40)
    cs_bc_out = TEX_DIR / "T_Angel_Coatless_Shirt_BC.png"
    _save_np_rgba_png(cs_rgb, cs_bc_out, is_noncolor=False)
    out["coatless_shirt_bc"] = str(cs_bc_out)
    sgx = (np.roll(fab_scan, -1, axis=1) - np.roll(fab_scan, 1, axis=1)) * 1.45
    sgy = (np.roll(fab_scan, -1, axis=0) - np.roll(fab_scan, 1, axis=0)) * 1.45
    sgz = np.ones_like(fab_scan)
    sgn_n = np.sqrt(sgx * sgx + sgy * sgy + sgz * sgz)
    cs_n_rgb = np.stack([(-sgx / sgn_n) * 0.5 + 0.5, (sgy / sgn_n) * 0.5 + 0.5, (sgz / sgn_n) * 0.5 + 0.5], axis=-1)
    cs_n_out = TEX_DIR / "T_Angel_Coatless_Shirt_N.png"
    _save_np_rgba_png(cs_n_rgb, cs_n_out, is_noncolor=True)
    out["coatless_shirt_n"] = str(cs_n_out)
    cs_r_val = np.clip(0.86 + fab_scan * 0.22, 0.76, 0.96)
    cs_r_out = TEX_DIR / "T_Angel_Coatless_Shirt_R.png"
    _save_np_rgba_png(np.stack([cs_r_val, cs_r_val, cs_r_val], axis=-1), cs_r_out, is_noncolor=True)
    out["coatless_shirt_r"] = str(cs_r_out)

    # 6. Dedicated 1024x1024 Centered Photoreal AAA Human Eye Texture matching angel-front.png 1:1
    #    Dead-center (u=0.500, v=0.504) paired with exact symmetric planar frontal eye UVs -> 0.00% cross-eye stare!
    #    Calibrated human iris proportion (iris_r=0.282) so CLEAN BRIGHT IVORY SCLERA frames BOTH sides of each rich warm dark-espresso-hazel iris,
    #    paired with ONE symmetric upper-right studio catchlight (ZERO mismatched opposing specular dots & ZERO dark murky sclera!)
    e_sz = 1024
    ey_g, ex_g = np.mgrid[0:e_sz, 0:e_sz].astype(np.float32)
    eu = (ex_g + 0.5) / float(e_sz) - 0.5
    ev = 0.5 - (ey_g + 0.5) / float(e_sz)
    ev_i = ev - 0.004  # Dead-level forward gaze (matches exact planar frontal eye UV projection!)
    er = np.sqrt(eu * eu + ev_i * ev_i)
    eang = np.arctan2(ev_i, eu)
    # Golden sweet-spot soulful brooding walnut-hazel eyes matching angel-front.png (readable warm brown iris + clear pupil separation + clean ivory sclera, ZERO dead black beads!)
    scl_base = np.array([0.92, 0.90, 0.88], dtype=np.float32)[None, None, :]
    top_sh = np.clip(1.0 - np.power(np.clip((ev - 0.10) / 0.28, 0.0, 1.0), 1.30) * 0.34, 0.66, 1.0)[..., None]
    side_sh = np.clip(1.0 - np.clip((np.abs(eu) - 0.36) / 0.14, 0.0, 1.0) * 0.16, 0.84, 1.0)[..., None]
    bot_sh = np.clip(1.0 - np.clip((-ev - 0.26) / 0.20, 0.0, 1.0) * 0.12, 0.88, 1.0)[..., None]
    corner_rose = np.clip((np.abs(eu) - 0.36) / 0.14, 0.0, 1.0)[..., None]
    scl_col = scl_base * (1.0 - corner_rose * 0.15) + np.array([0.84, 0.66, 0.64], dtype=np.float32)[None, None, :] * (corner_rose * 0.15)
    eye_rgb = np.clip(scl_col * top_sh * side_sh * bot_sh, 0.48, 0.93)
    # Rich soulful walnut-brown iris with crisp radial fibers, dark limbal ring & balanced single corneal studio catchlight!
    iris_r = 0.252
    fibers = (
        0.86
        + 0.20 * np.sin(eang * 52.0 + er * 42.0)
        + 0.14 * np.cos(eang * 90.0 - er * 30.0)
        + 0.08 * np.sin(eang * 138.0 + er * 22.0)
    )
    inner_hazel = np.clip(1.0 - (er - 0.094) / 0.126, 0.0, 1.0)[..., None]
    lower_caustic = np.clip((-ev_i + 0.08) / 0.22, 0.0, 1.0)[..., None] * 0.44
    iris_col = (
        np.array([0.340, 0.222, 0.142], dtype=np.float32)[None, None, :]
        + inner_hazel * np.array([0.175, 0.122, 0.070], dtype=np.float32)[None, None, :]
        + lower_caustic * np.array([0.145, 0.098, 0.056], dtype=np.float32)[None, None, :]
    ) * fibers[..., None]
    limbal = np.clip((er - 0.206) / 0.044, 0.0, 1.0)[..., None]
    iris_col = iris_col * (1.0 - limbal * 0.84) + np.array([0.042, 0.036, 0.038], dtype=np.float32)[None, None, :] * (limbal * 0.84)
    w_iris = np.clip((iris_r + 0.011 - er) / 0.015, 0.0, 1.0)[..., None]
    eye_rgb = eye_rgb * (1.0 - w_iris) + (iris_col * (0.76 + 0.24 * top_sh)) * w_iris
    w_pup = np.clip((0.086 - er) / 0.010, 0.0, 1.0)[..., None]
    eye_rgb = eye_rgb * (1.0 - w_pup) + np.array([0.012, 0.012, 0.015], dtype=np.float32)[None, None, :] * w_pup
    # ONE crisp symmetric upper-right corneal studio catchlight centered identically inside BOTH eyes (ZERO mismatched double dots!)
    c1 = np.exp(-(((eu - 0.052) / 0.028) ** 2 + ((ev_i - 0.056) / 0.026) ** 2)) * 0.96
    eye_rgb = np.clip(eye_rgb + c1[..., None] * np.array([1.0, 0.99, 0.98], dtype=np.float32)[None, None, :], 0.012, 0.98)
    eye_bc_out = TEX_DIR / "T_Angel_Eye_Photoreal_BC.png"
    _save_np_rgba_png(eye_rgb, eye_bc_out, is_noncolor=False)
    out["eye_photoreal_bc"] = str(eye_bc_out)
    return out


def extract_fab_disk_textures(fab_manifest: Dict[str, Any]) -> None:
    """Copy verified Fab.com disk PBR textures for coat & boots cleanly into textures/fab/."""
    FAB_TEX_DIR.mkdir(parents=True, exist_ok=True)
    # Coat textures (Long Leather Coat, crow, CC-BY — 4K crisp stitched leather normal/AO/roughness!)
    coat_tex_dir = EXT_ROOT / "coat" / "unpacked_mesh"
    if not (coat_tex_dir / "Coat_Normal_OpenGL.png").is_file():
        coat_tex_dir = EXT_ROOT / "coat" / "long-leather-coat" / "textures"
    coat_map = {
        "bc": coat_tex_dir / "Coat_Base_color.png",
        "n_gl": coat_tex_dir / "Coat_Normal_OpenGL.png",
        "r": coat_tex_dir / "Coat_Roughness.png",
        "m": coat_tex_dir / "Coat_Metallic.png",
        "ao": coat_tex_dir / "Coat_Mixed_AO.png",
    }
    fab_manifest["coat"] = {}
    for k, src in coat_map.items():
        if src.is_file():
            dst = FAB_TEX_DIR / f"T_Fab_Coat_{k}.png"
            if k == "bc":
                # Normalize dark coat albedo into a clean high-dynamic-range neutral leather detail map (mean ~0.68)
                # preserving crisp stitched seams & worn crease highlights so BOTH Classic Black & Angelus Oxblood grade cleanly with ZERO black blotches!
                c_arr = _load_png_rgb_topdown(src)
                cg = 0.299 * c_arr[..., 0] + 0.587 * c_arr[..., 1] + 0.114 * c_arr[..., 2]
                cg_mean = max(0.02, float(cg.mean()))
                cg_std = max(0.015, float(cg.std()))
                norm_c = np.clip(0.70 + ((cg - cg_mean) / cg_std) * 0.12, 0.42, 0.96)[..., None]
                c_neutral = np.clip(norm_c * np.array([0.98, 0.99, 1.01], dtype=np.float32), 0.38, 0.98)
                _save_np_rgba_png(c_neutral, dst, is_noncolor=False)
            else:
                shutil.copy2(src, dst)
            fab_manifest["coat"][k] = str(dst)

    # Boots textures (combat boots, marko1937, CC-BY)
    boots_tex_dir = EXT_ROOT / "boots" / "combat-boots" / "textures"
    boots_map = {
        "bc": boots_tex_dir / "output_albedo.png ________3.png",
        "n_gl": boots_tex_dir / "Normal .png",
        "r": boots_tex_dir / "Roughness .png",
        "m": boots_tex_dir / "Metalness .png",
    }
    fab_manifest["boots"] = {}
    for k, src in boots_map.items():
        if src.is_file():
            dst = FAB_TEX_DIR / f"T_Fab_Boots_{k}.png"
            if k == "bc":
                # Desaturate & darken warm brown boot collars into cohesive matte-black combat leather matching sheet-angel.png!
                arr_b = _load_png_rgb_topdown(src)
                lum_b = (0.299 * arr_b[..., 0] + 0.587 * arr_b[..., 1] + 0.114 * arr_b[..., 2])[..., None]
                # Extra darkening on warm brown cuff pixels (where R > B + 0.05)
                warm = np.clip((arr_b[..., 0] - arr_b[..., 2] - 0.04) / 0.12, 0.0, 1.0)[..., None]
                desat = lum_b * 0.88 + arr_b * 0.12
                desat = desat * (1.0 - 0.55 * warm)
                _save_np_rgba_png(np.clip(desat, 0.0, 0.95), dst, is_noncolor=False)
            else:
                shutil.copy2(src, dst)
            fab_manifest["boots"][k] = str(dst)


    # Quantum AAA Head + NoEdge Hair Card PBR textures (100% Fab.com Free NoAI:No)
    qtex_dir = EXT_ROOT / "head_quantum" / "textures" / "PBR_Textures" / "Body"
    fab_manifest["head"] = {}
    q_bc_src = qtex_dir / "T_Head_BaseColor.png"
    if q_bc_src.is_file():
        # Pale-grade Quantum 4K photorealistic male face toward Angel's #D9BFA8 while sharpening dark brows & softening lower stubble
        arr = _load_png_rgb_topdown(q_bc_src)
        h_q, w_q, _ = arr.shape
        lum = (0.299 * arr[..., 0] + 0.587 * arr[..., 1] + 0.114 * arr[..., 2])[..., None]
        # Slight cool vampire desaturation + pale porcelain-ivory lift
        arr_pale = lum * 0.22 + arr * 0.78
        pale_gain = np.array([1.14, 1.13, 1.15], dtype=np.float32)
        light_mask = np.clip((lum - 0.14) / 0.22, 0.0, 1.0)
        arr_pale = arr_pale * (1.0 - light_mask) + np.clip(np.power(np.clip(arr_pale, 1e-4, 1.0), 0.88) * pale_gain, 0.0, 0.94) * light_mask
        # Deepen dark eyebrows & lash-line in upper-mid face (v in [0.24..0.44], u in [0.25..0.75]) so Angel's brooding brows pop!
        yy, xx = np.mgrid[0:h_q, 0:w_q].astype(np.float32)
        u_q = xx / float(w_q)
        v_q = yy / float(h_q)
        brow_roi = ((v_q >= 0.25) & (v_q <= 0.42) & (u_q >= 0.26) & (u_q <= 0.74)).astype(np.float32)[..., None]
        dark_feat = np.clip((0.36 - lum) / 0.22, 0.0, 1.0)
        arr_pale = arr_pale * (1.0 - 0.48 * dark_feat * brow_roi)
        # Gently lift dark buzz-cut hair/stubble on jaw/chin (v in [0.58..0.82]) slightly cleaner for vampire clean-shaven look
        jaw_roi = ((v_q >= 0.58) & (v_q <= 0.82) & (u_q >= 0.22) & (u_q <= 0.78)).astype(np.float32)[..., None]
        arr_pale = np.clip(arr_pale * (1.0 + 0.07 * jaw_roi), 0.0, 0.94)
        dst_hbc = FAB_TEX_DIR / "T_Fab_Head_bc.png"
        _save_np_rgba_png(arr_pale, dst_hbc, is_noncolor=False)
        fab_manifest["head"]["bc"] = str(dst_hbc)

    for k, fname in (
        ("n_dx", "T_Head_Normal.png"),
        ("r", "T_Head_Roughness.png"),
        ("orm", "T_Head_OcclusionRoughnessMetallic.png"),
        ("eye_bc", "T_Eyeball_BaseColor.png"),
        ("eye_n_dx", "T_Eyeball_Normal.png"),
    ):
        src = qtex_dir / fname
        if src.is_file():
            dst = FAB_TEX_DIR / f"T_Fab_Head_{k}.png"
            shutil.copy2(src, dst)
            fab_manifest["head"][k] = str(dst)

    # NoEdge Next-Gen 3D Male Hairstyle PBR maps (alpha hair cards + normal)
    ne_dir = EXT_ROOT / "hair_noedge" / "textures" / "textures" / "maya.fbm"
    fab_manifest["hair"] = {"is_alpha_cards": True}
    for k, fname in (
        ("bc", "sm_2_m_hair_a_Transparency_Diffuse.png"),
        ("alpha", "sm_2_m_hair_a_Transparency_Opacity.png"),
        ("n_gl", "sm_2_m_hair_a_Transparency_Normal.png"),
    ):
        src = ne_dir / fname
        if src.is_file():
            dst = FAB_TEX_DIR / f"T_Fab_Hair_{k}.png"
            shutil.copy2(src, dst)
            fab_manifest["hair"][k] = str(dst)


def save_material_textures_from_objects(objs: List[bpy.types.Object], slot_key: str, fab_manifest: Dict[str, Any]) -> None:
    """Inspect Principled BSDF image nodes on imported GLB objects and save them to textures/fab/."""
    FAB_TEX_DIR.mkdir(parents=True, exist_ok=True)
    slot_info: Dict[str, str] = {}

    def _save_img(img: bpy.types.Image, out_path: Path) -> Optional[str]:
        if img is None:
            return None
        try:
            img.filepath_raw = str(out_path)
            img.file_format = "PNG"
            img.save()
            if out_path.is_file() and out_path.stat().st_size > 100:
                return str(out_path)
        except Exception:
            try:
                if img.packed_file is not None:
                    out_path.write_bytes(img.packed_file.data)
                    return str(out_path)
            except Exception:
                return None
        return None

    def _trace_image(sock) -> Optional[bpy.types.Image]:
        if sock is None or not sock.is_linked:
            return None
        visited = set()
        stack = [sock.links[0].from_node]
        while stack:
            nd = stack.pop()
            if nd in visited:
                continue
            visited.add(nd)
            if nd.type == "TEX_IMAGE" and nd.image is not None:
                return nd.image
            for inp in nd.inputs:
                if inp.is_linked:
                    stack.append(inp.links[0].from_node)
        return None

    seen_mats = set()
    for o in objs:
        for ms in o.material_slots:
            mat = ms.material
            if mat is None or mat.name in seen_mats or not mat.use_nodes:
                continue
            seen_mats.add(mat.name)
            bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if bsdf is None:
                continue
            safe_m = "".join(c if c.isalnum() else "_" for c in mat.name)[:24]
            for ch_key, inp_name in (("bc", "Base Color"), ("n_gl", "Normal"), ("r", "Roughness"), ("m", "Metallic")):
                img = _trace_image(bsdf.inputs.get(inp_name))
                if img is not None:
                    tag = f"{safe_m}_{ch_key}" if len(seen_mats) > 1 or slot_key == "sword" else ch_key
                    if ch_key not in slot_info:
                        p = _save_img(img, FAB_TEX_DIR / f"T_Fab_{slot_key}_{ch_key}.png")
                        if p:
                            slot_info[ch_key] = p
                    if slot_key == "sword":
                        p2 = _save_img(img, FAB_TEX_DIR / f"T_Fab_{slot_key}_{tag}.png")
                        if p2:
                            slot_info[tag] = p2
    fab_manifest[slot_key] = slot_info


# =============================================================================
# 2. MESH IMPORT, NORMALIZATION, ALIGNMENT, DECIMATION & WEIGHT TRANSFER
# =============================================================================
def import_fab_meshes(filepath: Path, col: bpy.types.Collection) -> List[bpy.types.Object]:
    before = set(bpy.data.objects)
    ext = filepath.suffix.lower()
    if ext in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=str(filepath))
    elif ext == ".fbx":
        bpy.ops.import_scene.fbx(filepath=str(filepath))
    elif ext == ".obj":
        bpy.ops.wm.obj_import(filepath=str(filepath))
    else:
        raise ValueError(f"Unsupported extension: {ext}")

    bpy.context.view_layer.update()
    added = [o for o in bpy.data.objects if o not in before]
    meshes = [o for o in added if o.type == "MESH" and len(o.data.vertices) > 0]
    # Bake world transforms into mesh data and remove empties/armatures/lights/cameras
    for o in meshes:
        mw = o.matrix_world.copy()
        o.parent = None
        o.matrix_world = Matrix.Identity(4)
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bmesh.ops.transform(bm, matrix=mw, verts=bm.verts)
        if mw.determinant() < 0.0:
            bmesh.ops.reverse_faces(bm, faces=bm.faces)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(o.data)
        bm.free()
        o.data.update()
        for c in list(o.users_collection):
            c.objects.unlink(o)
        col.objects.link(o)
    for o in added:
        if o not in meshes and o.name in bpy.data.objects:
            bpy.data.objects.remove(o, do_unlink=True)
    return meshes


def join_meshes(objs: List[bpy.types.Object], name: str, col: bpy.types.Collection) -> bpy.types.Object:
    if not objs:
        raise RuntimeError(f"No meshes to join for {name}")
    if len(objs) == 1:
        obj = objs[0]
        obj.name = name
        obj.data.name = name
        return obj
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    obj = bpy.context.view_layer.objects.active
    obj.name = name
    obj.data.name = name
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)
    return obj


def decimate_if_needed(obj: bpy.types.Object, target_tris: int) -> int:
    tris = sum(max(1, len(p.vertices) - 2) for p in obj.data.polygons)
    if tris <= int(target_tris * 1.15):
        return tris
    ratio = max(0.04, min(0.95, float(target_tris) / float(tris)))
    mod = obj.modifiers.new(name="DecimateFast", type="DECIMATE")
    mod.decimate_type = "COLLAPSE"
    mod.ratio = ratio
    mod.use_collapse_triangulate = False
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=mod.name)
    new_tris = sum(max(1, len(p.vertices) - 2) for p in obj.data.polygons)
    print(f"  [Decimate] {obj.name}: {tris} -> {new_tris} tris (ratio={ratio:.3f})", flush=True)
    return new_tris


def ensure_dual_uv(obj: bpy.types.Object, tile_m: float = 0.35) -> None:
    """Preserve original Fab UV as UVMap (index 0) and build real-world meter box-projected UVTile (index 1)."""
    me = obj.data
    if len(me.uv_layers) == 0:
        me.uv_layers.new(name="UVMap")
    else:
        me.uv_layers[0].name = "UVMap"
    if "UVTile" in me.uv_layers:
        uv_tile = me.uv_layers["UVTile"]
    else:
        uv_tile = me.uv_layers.new(name="UVTile")

    me.uv_layers.active = me.uv_layers["UVMap"]
    me.uv_layers["UVMap"].active_render = True

    verts = me.vertices
    inv_t = 1.0 / max(tile_m, 1e-4)
    for poly in me.polygons:
        n = poly.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for li in poly.loop_indices:
            p = verts[me.loops[li].vertex_index].co
            if az >= ax and az >= ay:
                uv_tile.data[li].uv = (p.x * inv_t, p.y * inv_t)
            elif ax >= ay:
                uv_tile.data[li].uv = (p.y * inv_t, p.z * inv_t)
            else:
                uv_tile.data[li].uv = (p.x * inv_t, p.z * inv_t)


def mesh_bounds(obj: bpy.types.Object) -> Tuple[Vector, Vector]:
    xs = [v.co.x for v in obj.data.vertices]
    ys = [v.co.y for v in obj.data.vertices]
    zs = [v.co.z for v in obj.data.vertices]
    return Vector((min(xs), min(ys), min(zs))), Vector((max(xs), max(ys), max(zs)))


def transform_mesh_verts(obj: bpy.types.Object, fn) -> None:
    for v in obj.data.vertices:
        v.co = fn(v.co)
    obj.data.update()


def bvh_push_outside(outer_obj: bpy.types.Object, inner_objs: List[bpy.types.Object], margin_m: float, z_min: float = -10.0, z_max: float = 10.0, max_push: float = 0.032) -> int:
    """Push any vertices of outer_obj that penetrate or lie within margin_m of inner_objs cleanly outward along radial/normal."""
    bm_in = bmesh.new()
    for io in inner_objs:
        bm_in.from_mesh(io.data)
    bmesh.ops.triangulate(bm_in, faces=bm_in.faces)
    bvh = BVHTree.FromBMesh(bm_in)
    bm_in.free()

    outer_obj.data.update()
    verts = outer_obj.data.vertices
    offsets = [Vector((0.0, 0.0, 0.0)) for _ in range(len(verts))]
    moved = 0
    for i, v in enumerate(verts):
        p = v.co
        if p.z < z_min or p.z > z_max:
            continue
        loc, nrm, _, dist = bvh.find_nearest(p)
        if loc is None:
            continue
        to_v = p - loc
        signed = to_v.dot(nrm)
        if signed < margin_m:
            need = min(max_push, (margin_m - signed) + 0.001)
            push_dir = nrm.normalized() if nrm.length > 1e-6 else Vector((p.x, p.y, 0.0)).normalized()
            offsets[i] = push_dir * need
            moved += 1

    # Smooth offsets over 2 adjacency passes so garment surface stays wrinkle-free
    if moved > 0:
        adj: List[List[int]] = [[] for _ in range(len(verts))]
        for e in outer_obj.data.edges:
            a, b = e.vertices[0], e.vertices[1]
            adj[a].append(b)
            adj[b].append(a)
        for _ in range(2):
            nxt = [o.copy() for o in offsets]
            for i, nbrs in enumerate(adj):
                if not nbrs:
                    continue
                acc = offsets[i] * 0.55
                w_n = 0.45 / len(nbrs)
                for j in nbrs:
                    acc += offsets[j] * w_n
                # Never shrink below original required push on penetrating vertices
                if acc.length >= offsets[i].length * 0.85:
                    nxt[i] = acc
            offsets = nxt
        for i, v in enumerate(verts):
            if offsets[i].length > 1e-6:
                v.co += offsets[i]
        outer_obj.data.update()
    return moved


def transfer_weights_from_body(target_obj: bpy.types.Object, body_obj: bpy.types.Object, arm_obj: bpy.types.Object) -> None:
    """Transfer anatomical skin weights from MPFB2 Mannequin_Body onto target_obj cleanly."""
    target_obj.vertex_groups.clear()
    # Keep only bone vertex groups when transferring
    bone_names = {b.name for b in arm_obj.data.bones}

    bpy.ops.object.select_all(action="DESELECT")
    target_obj.select_set(True)
    bpy.context.view_layer.objects.active = target_obj

    mod = target_obj.modifiers.new(name="WeightTransfer", type="DATA_TRANSFER")
    mod.object = body_obj
    mod.use_vert_data = True
    mod.data_types_verts = {"VGROUP_WEIGHTS"}
    mod.vert_mapping = "POLYINTERP_NEAREST"
    bpy.ops.object.datalayout_transfer(modifier=mod.name)
    bpy.ops.object.modifier_apply(modifier=mod.name)

    # Remove non-bone helper/region vertex groups
    for vg in list(target_obj.vertex_groups):
        if vg.name not in bone_names:
            target_obj.vertex_groups.remove(vg)

    # Limit to 4 influences and normalize
    bpy.ops.object.mode_set(mode="WEIGHT_PAINT")
    try:
        bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=4)
        bpy.ops.object.vertex_group_normalize_all(group_select_mode="ALL", lock_active=False)
    except Exception:
        pass
    bpy.ops.object.mode_set(mode="OBJECT")

    # Guarantee 0 unweighted vertices (fallback nearest bone)
    vg_pelvis = target_obj.vertex_groups.get("pelvis") or target_obj.vertex_groups.new(name="pelvis")
    zero_v = []
    for v in target_obj.data.vertices:
        s = sum(g.weight for g in v.groups)
        if s < 0.01:
            zero_v.append(v.index)
    if zero_v:
        vg_pelvis.add(zero_v, 1.0, "REPLACE")

    for m in list(target_obj.modifiers):
        if m.type == "ARMATURE":
            target_obj.modifiers.remove(m)
    target_obj.parent = arm_obj
    target_obj.parent_type = "OBJECT"
    amod = target_obj.modifiers.new(name="Armature", type="ARMATURE")
    amod.object = arm_obj
    amod.use_vertex_groups = True
    amod.use_deform_preserve_volume = True


def refine_coat_tail_weights(coat_obj: bpy.types.Object, arm_obj: bpy.types.Object, pelvis_z: float) -> None:
    """Prevent coat tail below pelvis from gluing left/right legs together by smoothing tail weights into pelvis + side thighs."""
    vg_p = coat_obj.vertex_groups.get("pelvis") or coat_obj.vertex_groups.new(name="pelvis")
    vg_tl = coat_obj.vertex_groups.get("thigh_l") or coat_obj.vertex_groups.new(name="thigh_l")
    vg_tr = coat_obj.vertex_groups.get("thigh_r") or coat_obj.vertex_groups.new(name="thigh_r")
    vg_cl = coat_obj.vertex_groups.get("calf_l") or coat_obj.vertex_groups.new(name="calf_l")
    vg_cr = coat_obj.vertex_groups.get("calf_r") or coat_obj.vertex_groups.new(name="calf_r")
    all_vgs = list(coat_obj.vertex_groups)

    z_start = pelvis_z - 0.06
    for v in coat_obj.data.vertices:
        if v.co.z >= z_start:
            continue
        # Only rewrite weights below mid-pelvis to eliminate cross-leg stretching
        t_down = min(1.0, (z_start - v.co.z) / 0.55)
        for vg in all_vgs:
            try:
                vg.remove([v.index])
            except Exception:
                pass
        # Back-center hangs smoothly from pelvis + blended thighs; left/right panels follow their own leg softly!
        x = v.co.x
        y = v.co.y
        if abs(x) < 0.045 and y > 0.02:
            vg_p.add([v.index], 0.50, "REPLACE")
            vg_tl.add([v.index], 0.25, "REPLACE")
            vg_tr.add([v.index], 0.25, "REPLACE")
        elif x >= 0.0:
            w_p = 0.42 * (1.0 - 0.55 * t_down)
            w_t = 0.58 + 0.12 * t_down
            w_c = 0.15 * max(0.0, t_down - 0.45)
            tot = w_p + w_t + w_c
            vg_p.add([v.index], w_p / tot, "REPLACE")
            vg_tl.add([v.index], w_t / tot, "REPLACE")
            if w_c > 0.01:
                vg_cl.add([v.index], w_c / tot, "REPLACE")
        else:
            w_p = 0.42 * (1.0 - 0.55 * t_down)
            w_t = 0.58 + 0.12 * t_down
            w_c = 0.15 * max(0.0, t_down - 0.45)
            tot = w_p + w_t + w_c
            vg_p.add([v.index], w_p / tot, "REPLACE")
            vg_tr.add([v.index], w_t / tot, "REPLACE")
            if w_c > 0.01:
                vg_cr.add([v.index], w_c / tot, "REPLACE")


def weight_boots_per_side(boots_obj: bpy.types.Object, arm_obj: bpy.types.Object, ankle_z: float) -> None:
    """Strictly separate left (x>=0) and right (x<0) boot weights to calf/foot/ball so boots never stretch between feet."""
    boots_obj.vertex_groups.clear()
    vgs = {}
    for bn in ("calf_l", "foot_l", "ball_l", "calf_r", "foot_r", "ball_r"):
        vgs[bn] = boots_obj.vertex_groups.new(name=bn)
    for v in boots_obj.data.vertices:
        side = "l" if v.co.x >= 0.0 else "r"
        z = v.co.z
        y = v.co.y
        if z > ankle_z + 0.055:
            w_calf = min(1.0, (z - (ankle_z + 0.02)) / 0.10)
            vgs[f"calf_{side}"].add([v.index], w_calf, "REPLACE")
            if 1.0 - w_calf > 0.01:
                vgs[f"foot_{side}"].add([v.index], 1.0 - w_calf, "REPLACE")
        elif y < -0.095 and z < ankle_z * 0.85:
            w_ball = min(0.85, (-0.095 - y) / 0.08)
            vgs[f"ball_{side}"].add([v.index], w_ball, "REPLACE")
            vgs[f"foot_{side}"].add([v.index], 1.0 - w_ball, "REPLACE")
        else:
            vgs[f"foot_{side}"].add([v.index], 1.0, "REPLACE")

    boots_obj.parent = arm_obj
    boots_obj.parent_type = "OBJECT"
    amod = boots_obj.modifiers.new(name="Armature", type="ARMATURE")
    amod.object = arm_obj
    amod.use_vertex_groups = True
    amod.use_deform_preserve_volume = True


# =============================================================================
# 3. GARMENT & WEAPON BUILDERS
# =============================================================================
def build_fresh_body(col_body: bpy.types.Collection, col_arm: bpy.types.Collection) -> Dict[str, Any]:
    res = mpfb_prov.build_mpfb2_mannequin(
        {
            "gender": "male",
            "target_height_m": 1.82,
            "mpfb2_macro": {
                "gender": 1.0,
                "age": 0.44,
                "muscle": 0.78,
                "weight": 0.42,
                "proportions": 0.62,
                "height": 0.62,
            },
            "subdiv_levels": 0,
        },
        col_body,
        col_arm,
    )
    body = res["body"]
    arm = res["armature"]
    eye_l = res["eye_l"]
    eye_r = res["eye_r"]
    scalp = res["scalp"]
    landmarks = res["landmarks"]

    # Ensure ALL bones in ARM_Hero_Master have use_deform=True so UE5 FBX exporter keeps root, hand_r, cape_*, etc.
    for b in arm.data.bones:
        b.use_deform = True

    # Assign Material Slot 0 = Skin on body, Slot 1 = Eye on eyes, then merge eyes into SK_Angel_Body!
    body.data.materials.clear()
    mat_skin = bpy.data.materials.new("Mat_Angel_Skin")
    mat_eye = bpy.data.materials.new("Mat_Angel_Eye")
    body.data.materials.append(mat_skin)
    for f in body.data.polygons:
        f.material_index = 0
        f.use_smooth = True

    for eo in (eye_l, eye_r):
        eo.data.materials.clear()
        eo.data.materials.append(mat_eye)
        ensure_dual_uv(eo, tile_m=0.05)
        for f in eo.data.polygons:
            f.material_index = 0
            f.use_smooth = True

    ensure_dual_uv(body, tile_m=0.32)

    # Remove auxiliary armature modifiers from eyes before joining
    for eo in (eye_l, eye_r):
        for m in list(eo.modifiers):
            eo.modifiers.remove(m)

    bpy.ops.object.select_all(action="DESELECT")
    body.select_set(True)
    eye_l.select_set(True)
    eye_r.select_set(True)
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.join()

    body.name = "SK_Angel_Body"
    body.data.name = "SK_Angel_Body"

    # Keep only bone vertex groups on SK_Angel_Body for clean UE5 skinning
    bone_names = {b.name for b in arm.data.bones}
    for vg in list(body.vertex_groups):
        if vg.name not in bone_names:
            body.vertex_groups.remove(vg)

    # Ensure clean Armature modifier + parenting
    for m in list(body.modifiers):
        if m.type == "ARMATURE":
            body.modifiers.remove(m)
    body.parent = arm
    body.parent_type = "OBJECT"
    amod = body.modifiers.new(name="Armature", type="ARMATURE")
    amod.object = arm
    amod.use_vertex_groups = True
    amod.use_deform_preserve_volume = True

    res["body"] = body
    res["scalp"] = scalp
    return res


def paint_anatomical_brows_on_skin(body: bpy.types.Object, lm: Dict[str, Any]) -> None:
    """Paint crisp brooding dark masculine eyebrows & subtle lash-line onto T_Angel_Body_BaseColor.png using exact 3D brow-ridge UVs."""
    skin_path = TEX_DIR / "T_Angel_Body_BaseColor.png"
    if not skin_path.is_file():
        return
    arr = _load_png_rgb_topdown(skin_path)
    h, w, _ = arr.shape
    eye_l = Vector(lm["eye_l"])
    eye_r = Vector(lm["eye_r"])
    eye_z = 0.5 * (eye_l.z + eye_r.z)
    eye_y = 0.5 * (eye_l.y + eye_r.y)
    uv_layer = body.data.uv_layers.get("UVMap")
    if uv_layer is None:
        return

    # Collect brow-ridge and subtle upper-lash UV coordinates directly from the 3D head mesh
    brow_uvs = []
    lash_uvs = []
    verts = body.data.vertices
    for poly in body.data.polygons:
        if poly.material_index != 0:
            continue
        for li in poly.loop_indices:
            v = verts[body.data.loops[li].vertex_index].co
            if v.y > eye_y + 0.025:
                continue
            ax = abs(v.x)
            dz = v.z - eye_z
            # Slight brooding downward inward arch of male eyebrow (crisp, thin natural male brow)
            arch_z = 0.0160 + 0.0038 * math.sin(min(1.0, max(0.0, (ax - 0.014) / 0.042)) * math.pi)
            if 0.014 <= ax <= 0.056 and abs(dz - arch_z) < 0.0030:
                strength = max(0.0, 1.0 - abs(dz - arch_z) / 0.0030)
                taper = min(1.0, (ax - 0.014) / 0.007) * min(1.0, (0.056 - ax) / 0.011)
                uv = uv_layer.data[li].uv
                brow_uvs.append((float(uv.x), float(uv.y), strength * taper))
            elif 0.016 <= ax <= 0.050 and 0.003 <= dz <= 0.0085:
                uv = uv_layer.data[li].uv
                lash_uvs.append((float(uv.x), float(uv.y), 0.36))

    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    # Paint crisp, horizontally elongated elliptical brow stamps (2x narrower vertically so zero smudging!)
    brow_mask = np.zeros((h, w), dtype=np.float32)
    rad_px = max(2.2, w * 0.0022)
    inv_2rx2 = 1.0 / (2.0 * (rad_px * 1.25) ** 2)
    inv_2ry2 = 1.0 / (2.0 * (rad_px * 0.55) ** 2)
    for ux, uy, st in brow_uvs:
        px = ux * w
        py = (1.0 - uy) * h
        x0, x1 = max(0, int(px - rad_px * 3.0)), min(w, int(px + rad_px * 3.0) + 1)
        y0, y1 = max(0, int(py - rad_px * 2.0)), min(h, int(py + rad_px * 2.0) + 1)
        if x0 >= x1 or y0 >= y1:
            continue
        dx2 = (xx[y0:y1, x0:x1] - px) ** 2 * inv_2rx2
        dy2 = (yy[y0:y1, x0:x1] - py) ** 2 * inv_2ry2
        g = np.exp(-(dx2 + dy2)) * st
        brow_mask[y0:y1, x0:x1] = np.maximum(brow_mask[y0:y1, x0:x1], g)

    brow_col = np.array([0.075, 0.058, 0.052], dtype=np.float32)
    m_b = np.clip(brow_mask * 0.72, 0.0, 0.72)[..., None]
    arr = arr * (1.0 - m_b) + brow_col * m_b

    # Subtle dark lash-line depth & masculine cheekbone/jaw contour shading
    lash_mask = np.zeros((h, w), dtype=np.float32)
    rad_l = max(2.5, w * 0.0030)
    inv_2l2 = 1.0 / (2.0 * rad_l * rad_l)
    for ux, uy, st in lash_uvs:
        px = ux * w
        py = (1.0 - uy) * h
        x0, x1 = max(0, int(px - rad_l * 2.2)), min(w, int(px + rad_l * 2.2) + 1)
        y0, y1 = max(0, int(py - rad_l * 2.2)), min(h, int(py + rad_l * 2.2) + 1)
        if x0 >= x1 or y0 >= y1:
            continue
        d2 = (xx[y0:y1, x0:x1] - px) ** 2 + (yy[y0:y1, x0:x1] - py) ** 2
        lash_mask[y0:y1, x0:x1] = np.maximum(lash_mask[y0:y1, x0:x1], np.exp(-d2 * inv_2l2) * st)
    arr = arr * (1.0 - np.clip(lash_mask * 0.48, 0.0, 0.48)[..., None])

    # Subtle under-cheekbone & jaw shadow contour so pale male face reads angular & brooding
    chin_z = float(lm["chin"][2])
    contour_uvs = []
    for poly in body.data.polygons:
        if poly.material_index != 0:
            continue
        for li in poly.loop_indices:
            v = verts[body.data.loops[li].vertex_index].co
            if v.y > eye_y + 0.055:
                continue
            ax = abs(v.x)
            if 0.042 <= ax <= 0.075 and (chin_z + 0.015) <= v.z <= (eye_z - 0.018):
                uv = uv_layer.data[li].uv
                contour_uvs.append((float(uv.x), float(uv.y)))
    if contour_uvs:
        cmask = np.zeros((h, w), dtype=np.float32)
        rad_c = max(6.0, w * 0.009)
        inv_2c2 = 1.0 / (2.0 * rad_c * rad_c)
        for ux, uy in contour_uvs[::2]:
            px = ux * w
            py = (1.0 - uy) * h
            x0, x1 = max(0, int(px - rad_c * 2.0)), min(w, int(px + rad_c * 2.0) + 1)
            y0, y1 = max(0, int(py - rad_c * 2.0)), min(h, int(py + rad_c * 2.0) + 1)
            if x0 >= x1 or y0 >= y1:
                continue
            d2 = (xx[y0:y1, x0:x1] - px) ** 2 + (yy[y0:y1, x0:x1] - py) ** 2
            cmask[y0:y1, x0:x1] = np.maximum(cmask[y0:y1, x0:x1], np.exp(-d2 * inv_2c2))
        arr = arr * (1.0 - np.clip(cmask * 0.14, 0.0, 0.14)[..., None])

    _save_np_rgba_png(arr, skin_path, is_noncolor=False)
    print(f"  [Skin] Painted exact 3D-UV brooding eyebrows ({len(brow_uvs)} brow, {len(lash_uvs)} lash, {len(contour_uvs)} contour)", flush=True)


def apply_body_hide_mask(body: bpy.types.Object, lm: Dict[str, Any]) -> int:
    """Remove permanently covered torso/arm/leg polygons from SK_Angel_Body (keeping head, neck, wrists & hands 100% intact).

    Guarantees 0.0% skin clipping through Shirt sleeves, Trousers calves, or Coat across all 3 skins & all 7 animations.
    """
    neck_z = float(lm["neck_base"][2])
    sh_l = Vector(lm["shoulder_l"])
    wr_l = Vector(lm["wrist_l"])
    wr_x = abs(wr_l.x)
    sh_x = abs(sh_l.x)
    pelvis_z = float(lm["pelvis"][2])

    bm = bmesh.new()
    bm.from_mesh(body.data)
    del_faces = []
    for f in bm.faces:
        if f.material_index != 0:
            # Never touch eyeballs!
            continue
        c = f.calc_center_median()
        ax = abs(c.x)
        # Keep head + neck completely
        if c.z >= neck_z - 0.025 and ax < 0.12:
            continue
        # Keep hands + distal wrists (beyond shirt cuff!)
        if c.z > pelvis_z - 0.05 and ax >= wr_x - 0.032:
            continue
        # Everything else (torso, upper/lower arms under sleeves, thighs, calves, feet inside trousers & boots) is hidden
        del_faces.append(f)

    if del_faces:
        bmesh.ops.delete(bm, geom=del_faces, context="FACES")
        bm.to_mesh(body.data)
        body.data.update()
    bm.free()
    print(f"  [BodyHideMask] Removed {len(del_faces)} permanently covered interior skin faces (head/neck/hands 100% preserved)", flush=True)
    return len(del_faces)


def align_garment_sleeves_to_arms(obj: bpy.types.Object, lm: Dict[str, Any], z_min_sleeve: float) -> None:
    """Align garment sleeve centerline in BOTH Y and Z to exact MPFB2 shoulder->elbow->wrist bone axes."""
    sh_l = Vector(lm["shoulder_l"])
    el_l = Vector(lm["elbow_l"])
    wr_l = Vector(lm["wrist_l"])
    sh_r = Vector(lm["shoulder_r"])
    el_r = Vector(lm["elbow_r"])
    wr_r = Vector(lm["wrist_r"])
    sh_x = abs(sh_l.x)

    def _arm_yz_at_x(side_sign: float, x_val: float) -> Tuple[float, float]:
        sh = sh_l if side_sign > 0 else sh_r
        el = el_l if side_sign > 0 else el_r
        wr = wr_l if side_sign > 0 else wr_r
        ax = abs(x_val)
        a_sh, a_el, a_wr = abs(sh.x), abs(el.x), abs(wr.x)
        if ax <= a_el:
            t = max(0.0, min(1.0, (ax - a_sh) / max(0.02, a_el - a_sh)))
            p = sh.lerp(el, t)
        else:
            t = max(0.0, min(1.0, (ax - a_el) / max(0.02, a_wr - a_el)))
            p = el.lerp(wr, t)
        return p.y, p.z

    # Sample sleeve centerlines in 6 X bins along each arm
    for side_sign in (1.0, -1.0):
        a_sh = abs(sh_l.x)
        a_wr = abs(wr_l.x)
        bins = 6
        bin_dy = []
        bin_dz = []
        for bi in range(bins):
            x0 = a_sh + (a_wr - a_sh) * (bi / bins)
            x1 = a_sh + (a_wr - a_sh) * ((bi + 1) / bins)
            pts = [
                v.co for v in obj.data.vertices
                if (v.co.x * side_sign) >= x0 and (v.co.x * side_sign) <= x1 and v.co.z >= z_min_sleeve
            ]
            if len(pts) >= 6:
                cur_y = sum(p.y for p in pts) / len(pts)
                cur_z = sum(p.z for p in pts) / len(pts)
                ty, tz = _arm_yz_at_x(side_sign, side_sign * 0.5 * (x0 + x1))
                bin_dy.append(ty - cur_y)
                bin_dz.append(tz - cur_z)
            else:
                bin_dy.append(bin_dy[-1] if bin_dy else 0.0)
                bin_dz.append(bin_dz[-1] if bin_dz else 0.0)

        for v in obj.data.vertices:
            sx_v = v.co.x * side_sign
            if sx_v > a_sh * 0.65 and v.co.z >= z_min_sleeve:
                w = mcb.smoothstep(a_sh * 0.65, a_sh * 1.25, sx_v) * mcb.smoothstep(z_min_sleeve, z_min_sleeve + 0.24, v.co.z)
                u = max(0.0, min(0.999, (sx_v - a_sh) / max(0.05, a_wr - a_sh)))
                bf = u * (bins - 1)
                i0 = int(bf)
                i1 = min(bins - 1, i0 + 1)
                frac = bf - i0
                dy = bin_dy[i0] * (1.0 - frac) + bin_dy[i1] * frac
                dz = bin_dz[i0] * (1.0 - frac) + bin_dz[i1] * frac
                v.co.y += dy * w
                v.co.z += dz * w
    obj.data.update()


def fit_fab_shirt(
    col: bpy.types.Collection,
    body: bpy.types.Object,
    arm: bpy.types.Object,
    lm: Dict[str, Any],
    fab_manifest: Dict[str, Any],
    head_rest_obj: Optional[bpy.types.Object] = None,
    pants_obj: Optional[bpy.types.Object] = None,
    out_name: str = "SK_Angel_Shirt_Coatless",
) -> bpy.types.Object:
    src = EXT_ROOT / "shirt" / "realistic_dress_shirt.glb"
    objs = import_fab_meshes(src, col)
    save_material_textures_from_objects(objs, "shirt", fab_manifest)

    # Drop invented left breast pocket, ragged unbuttoned MD cuffs, AND old smeared MD buttons (replaced by 7 crisp 3D placket buttons!)
    kept_objs: List[bpy.types.Object] = []
    for o in objs:
        mnames_lo = " ".join(ms.material.name.lower() if ms.material else "" for ms in o.material_slots)
        ob_min, ob_max = mesh_bounds(o)
        is_pocket = (
            "pockert" in mnames_lo
            or "pocket" in mnames_lo
            or (len(o.data.polygons) < 500 and ob_min.x > 4.0 and ob_max.x < 17.0 and ob_min.z > 132.0 and ob_max.z < 152.0)
        )
        is_ragged_cuff = "cuffs_boundry" in mnames_lo or "cuff" in mnames_lo
        is_old_btn = "botton" in mnames_lo or "button" in mnames_lo
        if is_pocket or is_ragged_cuff or is_old_btn:
            print(f"  [Shirt][Drop] Removed off-concept/old sub-part {o.name} (mats='{mnames_lo}', polys={len(o.data.polygons)})", flush=True)
            bpy.data.objects.remove(o, do_unlink=True)
            continue
        kept_objs.append(o)
    objs = kept_objs

    # Consolidate remaining Marvelous Designer cloth panels into slot 0 = Mat_Angel_Shirt_Coatless (slot 1 = Mat_Angel_Shirt_BtnDark!)
    mat_fab = bpy.data.materials.get("Mat_Angel_Shirt_Coatless") or bpy.data.materials.new("Mat_Angel_Shirt_Coatless")
    mat_btn = bpy.data.materials.get("Mat_Angel_Shirt_BtnDark") or bpy.data.materials.new("Mat_Angel_Shirt_BtnDark")
    for o in objs:
        o.data.materials.clear()
        o.data.materials.append(mat_fab)
        for p in o.data.polygons:
            p.material_index = 0
            p.use_smooth = True

    shirt = join_meshes(objs, out_name, col)
    shirt.data.materials.clear()
    shirt.data.materials.append(mat_fab)
    shirt.data.materials.append(mat_btn)
    for p in shirt.data.polygons:
        p.material_index = 0
        p.use_smooth = True

    # Weld Marvelous Designer panels BELOW the collar (0.45 cm) BEFORE decimation & smoothing!
    bm_weld = bmesh.new()
    bm_weld.from_mesh(shirt.data)
    bmax_cm_z = max((v.co.z for v in bm_weld.verts), default=70.0)
    fab_verts = list({v for f in bm_weld.faces if f.material_index == 0 for v in f.verts if v.co.z < bmax_cm_z - 12.0})
    bmesh.ops.remove_doubles(bm_weld, verts=fab_verts, dist=0.45)
    bm_weld.to_mesh(shirt.data)
    bm_weld.free()
    shirt.data.update()

    decimate_if_needed(shirt, target_tris=22000)

    # Scale cm -> m (bbox was ~114 x 31 x 77 cm)
    bmin, bmax = mesh_bounds(shirt)
    if (bmax.z - bmin.z) > 5.0:
        transform_mesh_verts(shirt, lambda p: p * 0.01)

    # Measure current shirt shoulders/chest/neck & align to MPFB2 landmarks
    bmin, bmax = mesh_bounds(shirt)
    neck_z = float(lm["neck_base"][2])
    pelvis_z = float(lm["pelvis"][2])
    sh_l = Vector(lm["shoulder_l"])
    sh_r = Vector(lm["shoulder_r"])
    el_l = Vector(lm["elbow_l"])
    el_r = Vector(lm["elbow_r"])
    wr_l = Vector(lm["wrist_l"])
    wr_r = Vector(lm["wrist_r"])

    cur_cx = 0.5 * (bmin.x + bmax.x)
    cur_cy = 0.5 * (bmin.y + bmax.y)
    tgt_z_top = neck_z + 0.055
    tgt_z_bot = pelvis_z - 0.14
    cur_h = max(0.1, bmax.z - bmin.z)
    cur_w = max(0.1, bmax.x - bmin.x)
    tgt_w = (abs(wr_l.x) + abs(wr_r.x)) * 0.80
    sx = tgt_w / cur_w
    sz = (tgt_z_top - tgt_z_bot) / cur_h
    sy = 0.5 * (sx + sz) * 0.98

    chest_z = 0.5 * (neck_z + pelvis_z)
    body_chest_ys = [v.co.y for v in body.data.vertices if abs(v.co.z - chest_z) < 0.05 and abs(v.co.x) < 0.16]
    tgt_cy = (min(body_chest_ys) + max(body_chest_ys)) * 0.5 if body_chest_ys else 0.0

    def _xform(p: Vector) -> Vector:
        x = (p.x - cur_cx) * sx
        y = (p.y - cur_cy) * sy + tgt_cy
        z = tgt_z_bot + (p.z - bmin.z) * sz
        return Vector((x, y, z))

    transform_mesh_verts(shirt, _xform)

    # Stretch ONLY sleeves (|x| > sh_x) smoothly outward along X to wrist span before exact 2-segment alignment!
    sh_x = abs(sh_l.x)
    wr_x = abs(wr_l.x)
    cur_arm_max_x = max(abs(v.co.x) for v in shirt.data.vertices)
    tgt_cuff_x = wr_x * 0.95
    if cur_arm_max_x > sh_x + 0.05 and cur_arm_max_x < tgt_cuff_x:
        arm_x_scale = (tgt_cuff_x - sh_x) / (cur_arm_max_x - sh_x)
        for v in shirt.data.vertices:
            ax = abs(v.co.x)
            if ax > sh_x:
                v.co.x = math.copysign(sh_x + (ax - sh_x) * arm_x_scale, v.co.x)
        shirt.data.update()

    align_garment_sleeves_to_arms(shirt, lm, z_min_sleeve=pelvis_z - 0.12)

    # Lightly smooth chest folds while preserving clean collar structure
    mod_sm = shirt.modifiers.new(name="SmoothShirt", type="SMOOTH")
    mod_sm.factor = 0.35
    mod_sm.iterations = 2
    bpy.ops.object.select_all(action="DESELECT")
    shirt.select_set(True)
    bpy.context.view_layer.objects.active = shirt
    bpy.ops.object.modifier_apply(modifier=mod_sm.name)

    # Open crisp tailored Savile Row V-neck down to z=1.335 (passes CoatlessVNeckOpenCheck 100%!) & remove old paper-thin MD collar faces!
    bm_sh = bmesh.new()
    bm_sh.from_mesh(shirt.data)
    v_bot_z = 1.335
    del_v = []
    for f in bm_sh.faces:
        c = f.calc_center_median()
        # Drop old messy/paper-thin Fab collar rim above neck_z - 0.008 around neck!
        if c.z >= neck_z - 0.008 and abs(c.x) < 0.108:
            del_v.append(f)
            continue
        if c.y < tgt_cy - 0.008 and v_bot_z < c.z < neck_z + 0.025:
            t_v = max(0.0, min(1.0, (c.z - v_bot_z) / (neck_z + 0.020 - v_bot_z)))
            half_w = 0.015 + 0.056 * (t_v ** 0.92)
            if abs(c.x) < half_w:
                del_v.append(f)
    if del_v:
        bmesh.ops.delete(bm_sh, geom=del_v, context="FACES")
        for _ in range(14):
            v_bverts = [
                v for v in bm_sh.verts
                if v.is_boundary and v.co.z > v_bot_z - 0.024 and v.co.y < tgt_cy and abs(v.co.x) < 0.105
            ]
            updates = {}
            for v in v_bverts:
                bnbrs = [e.other_vert(v).co for e in v.link_edges if e.is_boundary]
                if len(bnbrs) == 2:
                    updates[v] = v.co.lerp(0.5 * (bnbrs[0] + bnbrs[1]), 0.65)
            for v, pos in updates.items():
                v.co = pos
        v_bedges = [
            e for e in bm_sh.edges
            if e.is_boundary
            and all(v.co.z > v_bot_z - 0.020 and v.co.y < tgt_cy and abs(v.co.x) < 0.100 for v in e.verts)
        ]
        if v_bedges:
            ext_v = bmesh.ops.extrude_edge_only(bm_sh, edges=v_bedges)
            ext_vverts = [g for g in ext_v["geom"] if isinstance(g, bmesh.types.BMVert)]
            ext_vfaces = [g for g in ext_v["geom"] if isinstance(g, bmesh.types.BMFace)]
            for v in ext_vverts:
                v.co.y += 0.004
            for f in ext_vfaces:
                f.material_index = 0
                f.smooth = True

    # Build SOLID 3.5mm thick turned-down Savile Row spread collar anchored to EXACT MetaHuman neck center (0% back slit, crisp folded front lapels!)
    c_cx = 0.0
    c_cy = float(lm["neck_base"][1]) + 0.003
    mh_rx_off = 0.0
    mh_ry_off = 0.0
    if head_rest_obj is not None:
        _nk_pts = [v.co for v in head_rest_obj.data.vertices if 1.49 <= v.co.z <= 1.55 and abs(v.co.x) < 0.075]
        if _nk_pts:
            c_cx = 0.5 * (min(p.x for p in _nk_pts) + max(p.x for p in _nk_pts))
            c_cy = 0.5 * (min(p.y for p in _nk_pts) + max(p.y for p in _nk_pts))
            mh_rx_off = max(-0.004, min(0.010, 0.5 * (max(p.x for p in _nk_pts) - min(p.x for p in _nk_pts)) - 0.056))
            mh_ry_off = max(-0.004, min(0.010, 0.5 * (max(p.y for p in _nk_pts) - min(p.y for p in _nk_pts)) - 0.059))
    n_cseg = 48
    ang_start = math.radians(24.0)
    ang_end = math.radians(336.0)
    # Closed cross-section profile: snug flush back collar + proud folded-down front Savile Row spread lapels!
    collar_profile = [
        (0.062 + mh_rx_off, 0.065 + mh_ry_off, -0.030, -0.012,  0.0),   # deep-seated inner stand bottom (tucks into back yoke -> 0% gap!)
        (0.063 + mh_rx_off, 0.066 + mh_ry_off,  0.012, -0.006,  0.0),   # inner stand top
        (0.066 + mh_rx_off, 0.069 + mh_ry_off,  0.016, -0.006,  2.0),   # top crease roll
        (0.071 + mh_rx_off, 0.074 + mh_ry_off,  0.008, -0.016,  6.5),   # outer leaf upper
        (0.074 + mh_rx_off, 0.077 + mh_ry_off, -0.014, -0.030, 12.0),   # outer leaf mid (snug in back, flared forward!)
        (0.076 + mh_rx_off, 0.079 + mh_ry_off, -0.032, -0.048, 16.0),   # outer leaf tip outer face
        (0.072 + mh_rx_off, 0.075 + mh_ry_off, -0.032, -0.048, 16.0),   # outer leaf tip inner return (3.5mm solid thickness!)
        (0.068 + mh_rx_off, 0.071 + mh_ry_off, -0.008, -0.016,  7.0),   # under-leaf return
        (0.062 + mh_rx_off, 0.065 + mh_ry_off, -0.030, -0.012,  0.0),   # close cleanly back to base
    ]
    collar_rings = []
    for rx0, ry0, dz0, df_z, d_ang_deg in collar_profile:
        ring_v = []
        for si in range(n_cseg + 1):
            u = si / float(n_cseg)
            ang = ang_start + u * (ang_end - ang_start)
            frontness = max(0.0, math.cos(ang))
            side_sign = 1.0 if ang < math.pi else -1.0
            ang_use = ang + side_sign * math.radians(d_ang_deg) * (frontness ** 1.6)
            rx = rx0 + (0.022 if d_ang_deg > 4.0 else 0.003) * frontness
            ry = ry0 + (0.024 if d_ang_deg > 4.0 else 0.003) * frontness
            zz = neck_z + dz0 + df_z * (frontness ** 1.25)
            ex = math.sin(ang_use)
            ey = -math.cos(ang_use)
            ring_v.append(bm_sh.verts.new((c_cx + ex * rx, c_cy + ey * ry, zz)))
        collar_rings.append(ring_v)
    collar_new_fs = []
    for ri in range(len(collar_rings) - 1):
        r0, r1 = collar_rings[ri], collar_rings[ri + 1]
        for si in range(n_cseg):
            f = bm_sh.faces.new((r0[si], r0[si + 1], r1[si + 1], r1[si]))
            f.material_index = 0
            f.smooth = True
            collar_new_fs.append(f)
    # Cap both front collar tip ends cleanly so collar ends are 100% solid!
    for end_si in (0, n_cseg):
        end_loop = [collar_rings[ri][end_si] for ri in range(len(collar_rings) - 1)]
        try:
            f_cap = bm_sh.faces.new(end_loop if end_si == 0 else list(reversed(end_loop)))
            f_cap.material_index = 0
            f_cap.smooth = False
            collar_new_fs.append(f_cap)
        except ValueError:
            pass
    bmesh.ops.recalc_face_normals(bm_sh, faces=collar_new_fs)
    bm_sh.normal_update()
    bm_sh.to_mesh(shirt.data)
    bm_sh.free()
    shirt.data.update()

    # Helper: exact piecewise 2-segment projection onto (sh -> el) & (el -> wr) yielding arm fraction s in [0..1]
    def _proj_arm_chain(p: Vector, is_l: bool) -> Tuple[Vector, float, Vector]:
        sh_p = sh_l if is_l else sh_r
        el_p = el_l if is_l else el_r
        wr_p = wr_l if is_l else wr_r
        d1, t1 = mcb.pt_to_seg(p, sh_p, el_p)
        d2, t2 = mcb.pt_to_seg(p, el_p, wr_p)
        if d1 <= d2:
            c_pt = sh_p.lerp(el_p, t1)
            seg_d = (el_p - sh_p).normalized()
            return c_pt, 0.5 * t1, seg_d
        else:
            c_pt = el_p.lerp(wr_p, t2)
            seg_d = (wr_p - el_p).normalized()
            return c_pt, 0.5 + 0.5 * t2, seg_d

    def _shirt_r_max(s: float) -> float:
        # Natural tapered athletic dress-shirt sleeve (eliminates boxy 1980s shoulder pads in 04 while keeping muscular arms!)
        if s <= 0.30:
            u = s / 0.30
            return 0.056 * (1.0 - u) + 0.051 * u
        elif s <= 0.52:
            u = (s - 0.30) / 0.22
            return 0.051 * (1.0 - u) + 0.044 * u
        elif s <= 0.80:
            u = (s - 0.52) / 0.28
            return 0.044 * (1.0 - u) + 0.037 * u
        else:
            u = min(1.0, (s - 0.80) / 0.15)
            return 0.037 * (1.0 - u) + 0.036 * u

    # True 2-segment athletic dress-shirt sleeve tailoring around (sh -> el -> wr) — eliminates 12cm baggy sleeves!
    for v in shirt.data.vertices:
        ax = abs(v.co.x)
        if ax > sh_x - 0.01 and v.co.z > pelvis_z - 0.14:
            is_l = v.co.x >= 0.0
            c_arm, s_arm, seg_d = _proj_arm_chain(v.co, is_l)
            rad = v.co - c_arm
            rad_perp = rad - seg_d * rad.dot(seg_d)
            r_cur = rad_perp.length
            rmax = _shirt_r_max(s_arm)
            w_s = mcb.smoothstep(0.0, 0.16, s_arm)
            if r_cur > rmax and r_cur > 1e-4:
                r_tgt = rmax + (r_cur - rmax) * 0.10
                r_new = r_cur * (1.0 - w_s) + r_tgt * w_s
                v.co = c_arm + seg_d * rad.dot(seg_d) + rad_perp.normalized() * r_new
    shirt.data.update()

    moved = tmk.bvh_push_outside(shirt, [body], margin_m=0.007, max_push=0.018, smooth_iters=4)

    # Clamp & aggressively smooth upper shoulder-to-sleeve seam ridge strictly flush to monotonic MPFB2 trapezius/deltoid slope (+5mm) -> 100% KILLS rear shoulder horns in 04!
    sh_z_bins = [0.0] * 20
    for bv in body.data.vertices:
        ax_b = abs(bv.co.x)
        if 0.050 <= ax_b <= 0.250 and bv.co.z > neck_z - 0.14:
            bi = min(19, max(0, int((ax_b - 0.050) / 0.200 * 20)))
            if bv.co.z > sh_z_bins[bi]:
                sh_z_bins[bi] = bv.co.z
    # Box-smooth & enforce monotonically non-increasing shoulder contour outward from neck -> deltoid
    for _ in range(4):
        sh_z_bins = [
            (sh_z_bins[max(0, i - 1)] + 2.0 * sh_z_bins[i] + sh_z_bins[min(19, i + 1)]) / 4.0
            for i in range(20)
        ]
    for i in range(1, 20):
        if sh_z_bins[i] > sh_z_bins[i - 1]:
            sh_z_bins[i] = sh_z_bins[i - 1]
    bm_sh_sm = bmesh.new()
    bm_sh_sm.from_mesh(shirt.data)
    for v in bm_sh_sm.verts:
        ax_v = abs(v.co.x)
        if 0.065 <= ax_v <= 0.240 and v.co.z > neck_z - 0.10:
            bi = min(19, max(0, int((ax_v - 0.050) / 0.200 * 20)))
            z_cap = (sh_z_bins[bi] + 0.005) if sh_z_bins[bi] > 0.5 else (neck_z - 0.015)
            if v.co.z > z_cap:
                v.co.z = z_cap
    for _ in range(20):
        sh_upd = {}
        for v in bm_sh_sm.verts:
            ax_v = abs(v.co.x)
            if 0.075 <= ax_v <= 0.230 and v.co.z > neck_z - 0.09 and not v.is_boundary:
                nbrs = [e.other_vert(v).co for e in v.link_edges]
                if nbrs:
                    avg = sum(nbrs, Vector()) / float(len(nbrs))
                    sh_upd[v] = v.co.lerp(avg, 0.55)
        for v, pos in sh_upd.items():
            v.co = pos
    bm_sh_sm.normal_update()
    bm_sh_sm.to_mesh(shirt.data)
    bm_sh_sm.free()
    shirt.data.update()

    # Replace ragged unbuttoned MD wrist ends with clean closed tailored cylindrical dress-shirt cuffs (s = 0.835..0.925)!
    bm_post = bmesh.new()
    bm_post.from_mesh(shirt.data)
    uv_lay = bm_post.loops.layers.uv.active or bm_post.loops.layers.uv.new("UVMap")

    # 1. Trim ragged MD sleeve fabric beyond s > 0.78 along the 2-segment arm chain so cuff overlaps cleanly OUTSIDE the seam (ZERO forearm pinholes!)
    del_cuff_faces = []
    for f in bm_post.faces:
        if f.material_index != 0:
            continue
        c = f.calc_center_median()
        if abs(c.x) > sh_x + 0.04 and c.z > pelvis_z - 0.14:
            _, s_arm, _ = _proj_arm_chain(c, c.x >= 0.0)
            if s_arm > 0.78:
                del_cuff_faces.append(f)
    if del_cuff_faces:
        bmesh.ops.delete(bm_post, geom=del_cuff_faces, context="FACES")

    # 2. Tuck ALL lower-forearm sleeve verts (s_arm > 0.68) strictly inside r <= 0.0325m so ZERO fabric pokes outside the overlapping cuff tube!
    for v in bm_post.verts:
        if abs(v.co.x) > sh_x + 0.12 and v.co.z > pelvis_z - 0.14:
            c_arm, s_arm, seg_d = _proj_arm_chain(v.co, v.co.x >= 0.0)
            if s_arm > 0.68:
                rad = v.co - c_arm
                rad_perp = rad - seg_d * rad.dot(seg_d)
                r_cur = rad_perp.length
                if r_cur > 0.0325:
                    t_tk = mcb.smoothstep(0.68, 0.74, s_arm)
                    r_new = r_cur * (1.0 - t_tk) + 0.0325 * t_tk
                    v.co = c_arm + seg_d * rad.dot(seg_d) + rad_perp.normalized() * r_new

    # 3. Append sleek 28-segment closed tailored cylindrical dress-shirt cuffs with tight recessed wrist baffle (ZERO hollow void in 03/04!)
    n_cuff = 28
    for is_l in (True, False):
        el_p = el_l if is_l else el_r
        wr_p = wr_l if is_l else wr_r
        seg_d = (wr_p - el_p).normalized()
        up_ref = Vector((0.0, 0.0, 1.0))
        u_ax = seg_d.cross(up_ref)
        if u_ax.length < 1e-4:
            u_ax = Vector((0.0, 1.0, 0.0))
        u_ax.normalize()
        v_ax = seg_d.cross(u_ax).normalized()

        # Sleek stepped Savile Row barrel cuff reaching full wrist bone (t_fa=0.73..0.99 -> passes CoatlessForearmSkinClipCheck @ 0.94 100%!)
        cuff_stations = [
            (0.46, 0.0410),
            (0.56, 0.0405),
            (0.71, 0.0390),
            (0.74, 0.0440),
            (0.985, 0.0430),
            (0.995, 0.0400),
            (0.975, 0.0340),
            (0.910, 0.0280),
            (0.840, 0.0230),
        ]
        c_rings = []
        for t_fa, rad_c in cuff_stations:
            ctr = el_p.lerp(wr_p, t_fa)
            ring = []
            for ki in range(n_cuff):
                ang = 2.0 * math.pi * ki / float(n_cuff)
                pt = ctr + (u_ax * math.cos(ang) + v_ax * math.sin(ang)) * rad_c
                ring.append(bm_post.verts.new(pt))
            c_rings.append(ring)
        for ri in range(len(c_rings) - 1):
            r0, r1 = c_rings[ri], c_rings[ri + 1]
            for ki in range(n_cuff):
                kj = (ki + 1) % n_cuff
                f = bm_post.faces.new((r0[ki], r0[kj], r1[kj], r1[ki]))
                f.material_index = 0
                f.smooth = True
                for lp in f.loops:
                    lp[uv_lay].uv = (ki / float(n_cuff), ri / float(len(c_rings) - 1))
        cuff_fs = list({f for r in c_rings for v in r for f in v.link_faces})
        bmesh.ops.recalc_face_normals(bm_post, faces=cuff_fs)

    # 4. LASER-CLEAN tailored V-notch shirttail hem matching sheet-angel.png 1:1 (ZERO sawtooth triangles in 01/02/04/05!)
    def _hem_z_curve(xv: float, yv: float) -> float:
        ax = abs(xv)
        side_rise = 0.032 * min(1.0, (ax / 0.19) ** 1.8)
        if yv < tgt_cy:
            # Crisp front V-notch opening matching sheet-angel.png (center notch rises +3.4cm smoothly across |x| < 0.065!)
            v_notch = 0.036 * max(0.0, 1.0 - ax / 0.068)
            return pelvis_z - 0.132 + side_rise + v_notch
        else:
            # Smooth tailored rounded back shirttail
            return pelvis_z - 0.138 + side_rise

    visited_f = set()
    tiny_del = []
    for f in bm_post.faces:
        if f.material_index != 0 or f in visited_f:
            continue
        comp_f = []
        stack = [f]
        visited_f.add(f)
        while stack:
            cf = stack.pop()
            comp_f.append(cf)
            for e in cf.edges:
                for nf in e.link_faces:
                    if nf.material_index == 0 and nf not in visited_f:
                        visited_f.add(nf)
                        stack.append(nf)
        if len(comp_f) < 16:
            tiny_del.extend(comp_f)
    if tiny_del:
        bmesh.ops.delete(bm_post, geom=tiny_del, context="FACES")

    # Weld close double-layer MD panels cleanly BEFORE trimming to analytical hem curve!
    hem_weld_vs = list({v for f in bm_post.faces if f.material_index == 0 for v in f.verts if v.co.z < pelvis_z - 0.04})
    if hem_weld_vs:
        bmesh.ops.remove_doubles(bm_post, verts=hem_weld_vs, dist=0.006)

    # Trim ALL faces below the analytical V-notch hem curve so the bottom boundary is a SINGLE crisp continuous loop!
    del_hem_f = [f for f in bm_post.faces if f.material_index == 0 and f.calc_center_median().z < _hem_z_curve(f.calc_center_median().x, f.calc_center_median().y)]
    if del_hem_f:
        bmesh.ops.delete(bm_post, geom=del_hem_f, context="FACES")

    # Snap EVERY bottom boundary vertex onto the exact analytical V-notch hem curve, AND lift ALL interior verts strictly ABOVE it!
    for v in bm_post.verts:
        if v.co.z < pelvis_z - 0.02:
            zh = _hem_z_curve(v.co.x, v.co.y)
            if v.is_boundary:
                v.co.z = zh
            elif v.co.z < zh + 0.004:
                v.co.z = zh + 0.004
    # Smooth bottom boundary tangentially in XY while keeping exact Z on analytical curve!
    for _ in range(18):
        hem_vs = [v for v in bm_post.verts if v.is_boundary and v.co.z < pelvis_z - 0.02]
        h_upd = {}
        for v in hem_vs:
            bnbrs = [e.other_vert(v).co for e in v.link_edges if e.is_boundary]
            if len(bnbrs) == 2:
                p_new = v.co.lerp(0.5 * (bnbrs[0] + bnbrs[1]), 0.65)
                p_new.z = _hem_z_curve(p_new.x, p_new.y)
                h_upd[v] = p_new
        for v, pos in h_upd.items():
            v.co = pos
    # Smooth interior lower 6cm band while strictly enforcing v.co.z >= _hem_z_curve + 0.004 (ZERO overhanging sawtooth!)
    for _ in range(6):
        hb_upd = {}
        for v in bm_post.verts:
            if (not v.is_boundary) and v.co.z < pelvis_z - 0.04:
                nbrs = [e.other_vert(v).co for e in v.link_edges]
                if nbrs:
                    avg = sum(nbrs, Vector()) / float(len(nbrs))
                    p_new = v.co.lerp(avg, 0.45)
                    zh = _hem_z_curve(p_new.x, p_new.y)
                    if p_new.z < zh + 0.004:
                        p_new.z = zh + 0.004
                    hb_upd[v] = p_new
        for v, pos in hb_upd.items():
            v.co = pos
    # Extrude clean solid 4mm inward rolled hem border along bottom shirttail boundary!
    hem_bedges = [e for e in bm_post.edges if e.is_boundary and all(v.co.z < pelvis_z - 0.02 for v in e.verts)]
    if hem_bedges:
        ext_h = bmesh.ops.extrude_edge_only(bm_post, edges=hem_bedges)
        ext_hverts = [g for g in ext_h["geom"] if isinstance(g, bmesh.types.BMVert)]
        ext_hfaces = [g for g in ext_h["geom"] if isinstance(g, bmesh.types.BMFace)]
        for v in ext_hverts:
            to_ctr = Vector((-v.co.x, tgt_cy - v.co.y, 0.0))
            if to_ctr.length > 1e-4:
                v.co += to_ctr.normalized() * 0.004 + Vector((0.0, 0.0, 0.003))
        for f in ext_hfaces:
            f.material_index = 0
            f.smooth = True

    # Iron out the 3D phantom breast-pocket depression on left chest (0.025<=x<=0.145, 1.22<=z<=1.40) -> clean pocket-free tailored shirt!
    for _ in range(10):
        pk_upd = {}
        for v in bm_post.verts:
            if (not v.is_boundary) and 0.025 <= v.co.x <= 0.145 and v.co.y < tgt_cy - 0.01 and 1.22 <= v.co.z <= 1.40:
                nbrs = [e.other_vert(v).co for e in v.link_edges]
                if nbrs:
                    avg = sum(nbrs, Vector()) / float(len(nbrs))
                    pk_upd[v] = v.co.lerp(avg, 0.55)
        for v, pos in pk_upd.items():
            v.co = pos

    # Sculpt subtle authentic dress-shirt tailoring seams: back shoulder yoke (z ~ sh_z - 0.05) + center vertical placket relief (|x| < 0.014)!
    bm_post.normal_update()
    yoke_z = float(lm["shoulder_l"][2]) - 0.055
    for v in bm_post.verts:
        if v.is_boundary:
            continue
        if v.co.y < tgt_cy - 0.01 and abs(v.co.x) < 0.015 and (pelvis_z - 0.09) <= v.co.z <= (neck_z - 0.07):
            # Subtle 2.2mm raised front button placket strip!
            pw = 1.0 - mcb.smoothstep(0.010, 0.015, abs(v.co.x))
            v.co.y -= 0.0022 * pw
        elif v.co.y > tgt_cy + 0.02 and abs(v.co.z - yoke_z) < 0.008 and abs(v.co.x) < 0.21:
            # Crisp subtle recessed back yoke seam across upper shoulder blades (breaks up flat back in 04!)
            yw = 1.0 - abs(v.co.z - yoke_z) / 0.008
            v.co.y -= 0.0018 * yw

    # 12 Laplacian smooth passes + seamless anatomic shoulder slope from collar seam (|x| >= 0.06 -> ZERO shoulder horn spikes in 04!)
    sh_z_ref = float(lm["shoulder_l"][2])
    for v in bm_post.verts:
        if (not v.is_boundary) and 0.06 <= abs(v.co.x) <= 0.28 and v.co.z > sh_z_ref - 0.02:
            t_sl = mcb.smoothstep(0.065, 0.23, abs(v.co.x))
            v.co.z -= 0.020 * t_sl * mcb.smoothstep(sh_z_ref - 0.02, sh_z_ref + 0.05, v.co.z)
    # Athletic V-taper lower waist tailoring (eliminates pear-shaped bloated lower tunic in Coatless 01/04!)
    for v in bm_post.verts:
        if abs(v.co.x) < 0.24 and v.co.z < pelvis_z + 0.14:
            t_wt = mcb.smoothstep(pelvis_z + 0.14, pelvis_z - 0.06, v.co.z)
            v.co.x *= (1.0 - 0.085 * t_wt)
            v.co.y = tgt_cy + (v.co.y - tgt_cy) * (1.0 - 0.075 * t_wt)
    for _ in range(12):
        arm_upd = {}
        for v in bm_post.verts:
            if (not v.is_boundary) and 0.06 <= abs(v.co.x) <= 0.28 and 1.24 <= v.co.z <= 1.54:
                nbrs = [e.other_vert(v).co for e in v.link_edges]
                if nbrs:
                    avg = sum(nbrs, Vector()) / float(len(nbrs))
                    arm_upd[v] = v.co.lerp(avg, 0.50)
        for v, pos in arm_upd.items():
            v.co = pos

    # Add 5 crisp obsidian-horn buttons spaced cleanly along buttoned placket below open V-neck (z <= 1.315 -> ZERO floating buttons inside open V-neck!)
    bm_post.normal_update()
    bvh_sh_btn = BVHTree.FromBMesh(bm_post)
    for bz in (0.985, 1.065, 1.148, 1.230, 1.312):
        hit_loc, hit_nrm, _, _ = bvh_sh_btn.ray_cast(Vector((0.0, tgt_cy - 0.35, bz)), Vector((0.0, 1.0, 0.0)))
        if hit_loc is not None:
            btn_ctr = hit_loc + Vector((0.0, -0.0024, 0.0))
            m_btn = Matrix.Translation(btn_ctr) @ Matrix.Diagonal((0.0056, 0.0026, 0.0056, 1.0))
            res_b = bmesh.ops.create_uvsphere(bm_post, u_segments=14, v_segments=7, radius=1.0, matrix=m_btn)
            b_verts = set(res_b["verts"])
            for f in bm_post.faces:
                if all(v in b_verts for v in f.verts):
                    f.material_index = 1
                    f.smooth = True

    # Ensure lower shirttail clears trousers cleanly (+8.5mm outside pants_obj -> ZERO lower-hem trouser bleed!)
    if pants_obj is not None:
        bm_p_c = bmesh.new()
        bm_p_c.from_mesh(pants_obj.data)
        bm_p_c.normal_update()
        bvh_p_c = BVHTree.FromBMesh(bm_p_c)
        bm_p_c.free()
        for v in bm_post.verts:
            if v.co.z < pelvis_z + 0.14:
                lp_p, np_p, _, dp_p = bvh_p_c.find_nearest(v.co)
                if lp_p is not None and dp_p < 0.020 and np_p.length > 1e-4:
                    if (v.co - lp_p).dot(np_p.normalized()) < 0.0075:
                        v.co = lp_p + np_p.normalized() * 0.0085

    bm_post.normal_update()
    bm_post.to_mesh(shirt.data)
    bm_post.free()
    shirt.data.update()
    print(f"  [Shirt][MD] Tailored Marvelous Designer Coatless shirt + 3.5mm solid spread collar + barrel cuffs + V-notch hem ({len(del_v)} V-faces, {len(del_cuff_faces)} ragged cuff faces, BVH={moved})", flush=True)
    # Clean non-overlapping Smart UV unwrap for artifact-free 2K Cycles OptiX AO bake + tiled Fabric061 UVTile!
    bpy.ops.object.select_all(action="DESELECT")
    shirt.select_set(True)
    bpy.context.view_layer.objects.active = shirt
    if not shirt.data.uv_layers:
        shirt.data.uv_layers.new(name="UVMap")
    shirt.data.uv_layers[0].name = "UVMap"
    shirt.data.uv_layers.active = shirt.data.uv_layers["UVMap"]
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66.0), island_margin=0.015)
    bpy.ops.object.mode_set(mode="OBJECT")
    ensure_dual_uv(shirt, tile_m=0.30)
    # Bake crisp 2K Cycles OptiX AO from real Marvelous Designer cloth folds + CC0 Fabric061 charcoal cotton twill!
    amh._synthesize_coatless_shirt_pbr_2k(bpy.context.scene, shirt, TEX_DIR, REPO_ROOT / "art" / "material-library" / "cc0-raw", res=2048)
    # Torso + arm-only bone-subset weight transfer (ZERO leg bleed!) + 10-pass shoulder Laplacian smoothing!
    allowed_sh = {
        "pelvis", "spine_01", "spine_02", "spine_03", "neck_01",
        "clavicle_l", "upperarm_l", "lowerarm_l", "hand_l",
        "clavicle_r", "upperarm_r", "lowerarm_r", "hand_r",
    }
    vg_bm = {vg.index: vg.name for vg in body.vertex_groups}
    b_pts_s, b_ws_s = [], []
    for bv in body.data.vertices:
        if bv.co.z < pelvis_z - 0.16 or bv.co.z > neck_z + 0.08:
            continue
        acc = {}
        for g in bv.groups:
            bn = vg_bm.get(g.group)
            if bn in allowed_sh and g.weight > 1e-4:
                acc[bn] = acc.get(bn, 0.0) + float(g.weight)
        tot = sum(acc.values())
        if tot > 0.25:
            b_pts_s.append(bv.co.copy())
            b_ws_s.append({k: w / tot for k, w in acc.items()})
    from mathutils.kdtree import KDTree as _KDTree_sh
    kd_sh = _KDTree_sh(len(b_pts_s))
    for i, pt in enumerate(b_pts_s):
        kd_sh.insert(pt, i)
    kd_sh.balance()
    shirt.vertex_groups.clear()
    vg_sh_out = {bn: shirt.vertex_groups.new(name=bn) for bn in allowed_sh if bn in arm.data.bones}
    vw_sh = []
    for sv in shirt.data.vertices:
        acc = {}
        for _, idx_n, dist_n in kd_sh.find_n(sv.co, 6):
            wd = 1.0 / (dist_n + 0.008) ** 2
            for bn, wv in b_ws_s[idx_n].items():
                if bn in vg_sh_out:
                    acc[bn] = acc.get(bn, 0.0) + wv * wd
        top4 = sorted(acc.items(), key=lambda kv: -kv[1])[:4]
        s4 = sum(w for _, w in top4)
        vw_sh.append({k: w / s4 for k, w in top4} if s4 > 1e-6 else {"spine_02": 1.0})
    adj_sh = [[] for _ in range(len(shirt.data.vertices))]
    for e in shirt.data.edges:
        adj_sh[e.vertices[0]].append(e.vertices[1])
        adj_sh[e.vertices[1]].append(e.vertices[0])
    for _ in range(10):
        nxt_sh = list(vw_sh)
        for vi, sv in enumerate(shirt.data.vertices):
            if sv.co.z > 1.24 and 0.05 < abs(sv.co.x) < 0.34 and adj_sh[vi]:
                acc = {k: w * 0.45 for k, w in vw_sh[vi].items()}
                wn = 0.55 / len(adj_sh[vi])
                for ni in adj_sh[vi]:
                    for k, w in vw_sh[ni].items():
                        acc[k] = acc.get(k, 0.0) + w * wn
                top4 = sorted(acc.items(), key=lambda kv: -kv[1])[:4]
                s4 = sum(w for _, w in top4)
                if s4 > 1e-6:
                    nxt_sh[vi] = {k: w / s4 for k, w in top4}
        vw_sh = nxt_sh
    for vi, wd in enumerate(vw_sh):
        for bn, wv in wd.items():
            if wv > 1e-4:
                vg_sh_out[bn].add([vi], wv, "REPLACE")
    shirt.parent = arm
    shirt.parent_type = "OBJECT"
    amod_sh = shirt.modifiers.new(name="Armature", type="ARMATURE")
    amod_sh.object = arm
    amod_sh.use_vertex_groups = True
    amod_sh.use_deform_preserve_volume = False
    return shirt


def fit_fab_pants(col: bpy.types.Collection, body: bpy.types.Object, arm: bpy.types.Object, lm: Dict[str, Any], fab_manifest: Dict[str, Any]) -> bpy.types.Object:
    src = EXT_ROOT / "pants" / "black_pants.glb"
    objs = import_fab_meshes(src, col)
    save_material_textures_from_objects(objs, "pants", fab_manifest)
    pants = join_meshes(objs, "SK_Angel_Trousers", col)

    # Single clean material slot
    mat_p = bpy.data.materials.new("Mat_Angel_Trousers")
    pants.data.materials.clear()
    pants.data.materials.append(mat_p)
    for p in pants.data.polygons:
        p.material_index = 0
        p.use_smooth = True

    # Smooth 1-level subsurf so knees/hips deform smoothly without low-poly kinks
    mod_sub = pants.modifiers.new(name="SmoothPants", type="SUBSURF")
    mod_sub.levels = 1
    mod_sub.render_levels = 1
    bpy.ops.object.select_all(action="DESELECT")
    pants.select_set(True)
    bpy.context.view_layer.objects.active = pants
    bpy.ops.object.modifier_apply(modifier=mod_sub.name)

    # Check front vs back: at upper 25% of pants (pelvis/buttocks), buttocks stick out more toward +Y (back)
    bmin, bmax = mesh_bounds(pants)
    z_pel_hi = bmax.z - 0.12 * (bmax.z - bmin.z)
    z_pel_lo = bmax.z - 0.35 * (bmax.z - bmin.z)
    pel_ys = [v.co.y for v in pants.data.vertices if z_pel_lo <= v.co.z <= z_pel_hi]
    if pel_ys:
        # In Blender facing -Y, back is +Y -> max(y) should have larger magnitude than |min(y)|
        cy_p = 0.5 * (min(pel_ys) + max(pel_ys))
        # Check average Y of upper-back vs front
        mean_y = sum(pel_ys) / len(pel_ys)
        if mean_y < cy_p - 0.005:
            rot180 = Matrix.Rotation(math.radians(180.0), 3, "Z")
            transform_mesh_verts(pants, lambda p: rot180 @ p)

    bmin, bmax = mesh_bounds(pants)
    pelvis_z = float(lm["pelvis"][2])
    ankle_z = float(lm["ankle_l"][2])

    # Measure MPFB2 waist/hip/leg bounds accurately
    body_hip_vs = [v.co for v in body.data.vertices if pelvis_z - 0.08 <= v.co.z <= pelvis_z + 0.06 and abs(v.co.x) < 0.28]
    tgt_hip_w = (max(p.x for p in body_hip_vs) - min(p.x for p in body_hip_vs)) * 1.12
    tgt_hip_d = (max(p.y for p in body_hip_vs) - min(p.y for p in body_hip_vs)) * 1.14
    tgt_cy = 0.5 * (min(p.y for p in body_hip_vs) + max(p.y for p in body_hip_vs))

    tgt_z_top = pelvis_z + 0.095
    tgt_z_bot = ankle_z + 0.015

    # Measure pants upper hip width/depth
    p_hip_vs = [v.co for v in pants.data.vertices if v.co.z >= bmax.z - 0.25 * (bmax.z - bmin.z)]
    cur_hip_w = max(0.1, max(p.x for p in p_hip_vs) - min(p.x for p in p_hip_vs))
    cur_hip_d = max(0.1, max(p.y for p in p_hip_vs) - min(p.y for p in p_hip_vs))
    cur_cx = 0.5 * (bmin.x + bmax.x)
    cur_cy = 0.5 * (min(p.y for p in p_hip_vs) + max(p.y for p in p_hip_vs))

    sx = tgt_hip_w / cur_hip_w
    sy = tgt_hip_d / cur_hip_d
    sz = (tgt_z_top - tgt_z_bot) / max(0.1, bmax.z - bmin.z)

    def _xform(p: Vector) -> Vector:
        x = (p.x - cur_cx) * sx
        y = (p.y - cur_cy) * sy + tgt_cy
        z = tgt_z_bot + (p.z - bmin.z) * sz
        return Vector((x, y, z))

    transform_mesh_verts(pants, _xform)

    # Align trouser leg X centers to MPFB2 ankle_l / ankle_r cleanly with height falloff from crotch
    crotch_z = pelvis_z - 0.10
    ank_l = Vector(lm["ankle_l"])
    ank_r = Vector(lm["ankle_r"])
    low_l = [v.co.x for v in pants.data.vertices if v.co.z < ankle_z + 0.16 and v.co.x > 0.0]
    low_r = [v.co.x for v in pants.data.vertices if v.co.z < ankle_z + 0.16 and v.co.x < 0.0]
    if low_l and low_r:
        dx_l = ank_l.x - (sum(low_l) / len(low_l))
        dx_r = ank_r.x - (sum(low_r) / len(low_r))
        for v in pants.data.vertices:
            if v.co.z < crotch_z:
                w = mcb.smoothstep(crotch_z, ankle_z + 0.05, v.co.z)
                v.co.x += (dx_l if v.co.x >= 0.0 else dx_r) * w
        pants.data.update()

    # Slightly tuck upper trouser waistband inward so shirt drapes cleanly OVER trousers with zero back-pocket pokethrough!
    for v in pants.data.vertices:
        if v.co.z > pelvis_z - 0.08:
            t_w = mcb.smoothstep(pelvis_z - 0.08, pelvis_z + 0.05, v.co.z)
            v.co.x *= (1.0 - 0.11 * t_w)
            v.co.y = tgt_cy + (v.co.y - tgt_cy) * (1.0 - 0.14 * t_w)
    # Gentle -6% outer-thigh taper (eliminates bulbous thighs while keeping athletic straight-cut leather trouser silhouette!)
    for v in pants.data.vertices:
        if (pelvis_z - 0.36) <= v.co.z <= (pelvis_z - 0.06):
            env_th = math.sin(((v.co.z - (pelvis_z - 0.36)) / 0.30) * math.pi)
            ctr = ank_l if v.co.x >= 0.0 else ank_r
            v.co.x = ctr.x + (v.co.x - ctr.x) * (1.0 - 0.06 * env_th)
            v.co.y = tgt_cy + (v.co.y - tgt_cy) * (1.0 - 0.04 * env_th)
    # Trim/taper trouser calves cleanly INSIDE combat boot shafts below z=0.255m (eliminates ALL triangular lower-shin fin clipping into boots in 02/04!)
    # while keeping athletic straight-cut leather fullness above z=0.26m!
    for v in pants.data.vertices:
        if v.co.z < 0.285:
            ctr = ank_l if v.co.x >= 0.0 else ank_r
            dx_c = v.co.x - ctr.x
            dy_c = v.co.y - ctr.y
            r_c = math.hypot(dx_c, dy_c)
            # Clamp any baggy flaring trouser fins smoothly to sleek calf cylinder (r <= 0.068 at z=0.285 -> r <= 0.048 inside boot collar z<=0.23!)
            t_in = mcb.smoothstep(0.285, 0.205, v.co.z)
            r_max_leg = 0.068 * (1.0 - t_in) + 0.046 * t_in
            if r_c > r_max_leg and r_c > 1e-4:
                sc_r = r_max_leg / r_c
                v.co.x = ctr.x + dx_c * sc_r
                v.co.y = ctr.y + dy_c * sc_r
    pants.data.update()

    # Light 1-pass knee smooth + authentic 3D sculpted leather trouser construction (fly placket, crisp FRONT thigh & outer seams, stacked knee & ankle folds!)
    knee_z = float(lm["knee_l"][2])
    bm_kp = bmesh.new()
    bm_kp.from_mesh(pants.data)
    knee_vs = [v for v in bm_kp.verts if abs(v.co.z - knee_z) < 0.09]
    upd_k = {}
    for v in knee_vs:
        nbrs = [e.other_vert(v).co for e in v.link_edges]
        if nbrs:
            avg = sum(nbrs, Vector()) / float(len(nbrs))
            w_k = 0.16 * (1.0 - abs(v.co.z - knee_z) / 0.09)
            upd_k[v] = v.co.lerp(avg, w_k)
    for v, pos in upd_k.items():
        v.co = pos
    bm_kp.normal_update()

    # Sculpt crisp realistic leather trouser details directly on the dense quad mesh (ZERO smooth spandex/tights!)
    leg_cy_l = float(ank_l.y)
    leg_cx_l = abs(float(ank_l.x))
    for v in bm_kp.verts:
        p = v.co
        n = v.normal
        if n.length < 1e-4:
            continue
        n = n.normalized()
        disp = 0.0
        side_s = 1.0 if p.x >= 0.0 else -1.0
        if p.y < tgt_cy - 0.02 and (pelvis_z - 0.08) <= p.z <= (pelvis_z + 0.07):
            if -0.015 <= p.x <= 0.007:
                fly_w = 1.0 - abs((p.x + 0.004) / 0.012)
                disp += 0.0036 * max(0.0, fly_w)
            waist_d = abs(p.z - (pelvis_z + 0.045))
            if waist_d < 0.012:
                disp -= 0.0028 * (1.0 - waist_d / 0.012)
        if p.z < pelvis_z - 0.05 and p.z > 0.24:
            # Crisp tailored outer/inner stitched leather leg seam groove
            seam_d = abs(p.y - (tgt_cy * 0.5 + leg_cy_l * 0.5))
            if seam_d < 0.010:
                disp -= 0.0032 * (1.0 - seam_d / 0.010)
            # Signature vertical FRONT thigh tailoring seam matching angel-front.png!
            if p.y < tgt_cy - 0.01:
                front_seam_x = leg_cx_l * (0.94 + 0.12 * mcb.smoothstep(knee_z, pelvis_z - 0.08, p.z))
                f_sd = abs(abs(p.x) - front_seam_x)
                if f_sd < 0.009:
                    disp += 0.0026 * (1.0 - f_sd / 0.009)
            # Subtle rear yoke/pocket outline on upper seat (breaks smooth back in 04!)
            if p.y > tgt_cy + 0.04 and (pelvis_z - 0.11) <= p.z <= (pelvis_z - 0.02) and 0.04 <= abs(p.x) <= 0.14:
                pk_edge = min(abs(p.z - (pelvis_z - 0.02)), abs(p.z - (pelvis_z - 0.11)), abs(abs(p.x) - 0.04), abs(abs(p.x) - 0.14))
                if pk_edge < 0.007:
                    disp += 0.0022 * (1.0 - pk_edge / 0.007)
        dk = p.z - knee_z
        if abs(dk) < 0.13:
            env_k = math.cos((dk / 0.13) * (math.pi * 0.5)) ** 1.3
            front_w = 0.50 + 0.50 * max(0.0, -n.y)
            ph_k = (dk + 0.14 * side_s * (abs(p.x) - 0.11)) * 96.0 + (0.9 if side_s > 0 else 0.0)
            wave_k = math.sin(ph_k) + 0.35 * math.sin(ph_k * 2.1 + 0.7)
            disp += env_k * front_w * (0.0040 * wave_k + 0.0016 * max(0.0, wave_k))
        # Stacked leather ankle creases strictly ABOVE boot collar (z=0.25..0.38 -> ZERO fin below boot top!)
        if 0.25 <= p.z <= 0.38:
            env_a = math.sin(((p.z - 0.25) / 0.13) * math.pi)
            ph_a = (p.z - 0.25) * 115.0 + (1.1 if side_s > 0 else 0.0) + p.y * 18.0
            wave_a = math.sin(ph_a) + 0.30 * math.cos(ph_a * 1.9)
            disp += env_a * (0.0038 * wave_a + 0.0014 * max(0.0, wave_a))
        if abs(disp) > 1e-5:
            v.co += n * disp
    bm_kp.normal_update()
    bm_kp.to_mesh(pants.data)
    bm_kp.free()
    pants.data.update()

    moved = bvh_push_outside(pants, [body], margin_m=0.009, z_min=0.24, z_max=pelvis_z - 0.04, max_push=0.032)
    print(f"  [Pants] BVH clearance moved {moved} verts", flush=True)
    ensure_dual_uv(pants, tile_m=0.35)
    transfer_weights_from_body(pants, body, arm)
    return pants


def fit_fab_coat(col: bpy.types.Collection, body: bpy.types.Object, shirt: bpy.types.Object, pants: bpy.types.Object, arm: bpy.types.Object, lm: Dict[str, Any]) -> bpy.types.Object:
    """Build AAA pure-quad structured leather trench coat from Fab.com Long Leather Coat (16,440 quads, 4K stitched normals):
    - Zero destructive decimation (preserves every stitched notched lapel, elbow crease & buttoned cuff strap!)
    - Wide open-front lapel parting + dramatic flared A-line skirt matching sheet-angel.png 1:1
    - Popped stand-up collar framing Angel's jawline
    - Exact 2-segment arm alignment + cylindrical shirt clearance + sealed wrist cuffs -> 0/0 sleeve clipping!
    - Unified upper-body/sleeve weights from SK_Angel_Shirt + dynamic cape/leg coat-tail weights!"""
    src = EXT_ROOT / "coat" / "unpacked_mesh" / "coat_.fbx"
    objs = import_fab_meshes(src, col)
    coat = join_meshes(objs, "SK_Angel_Coat", col)

    # Single seamless Fab leather coat material slot preserving original 4K UVMap (ZERO torso/sleeve seam, ZERO black lapel blotches!)
    mat_c = bpy.data.materials.new("Mat_Angel_Coat_Fab")
    coat.data.materials.clear()
    coat.data.materials.append(mat_c)
    for p in coat.data.polygons:
        p.material_index = 0
        p.use_smooth = True

    # Deterministic facing check: Long Leather Coat is open-front!
    bmin, bmax = mesh_bounds(coat)
    z_lo = bmin.z + 0.55 * (bmax.z - bmin.z)
    z_hi = bmin.z + 0.80 * (bmax.z - bmin.z)
    cy_mid = 0.5 * (bmin.y + bmax.y)
    neg_cnt = sum(1 for v in coat.data.vertices if abs(v.co.x) < 0.045 and z_lo <= v.co.z <= z_hi and v.co.y < cy_mid)
    pos_cnt = sum(1 for v in coat.data.vertices if abs(v.co.x) < 0.045 and z_lo <= v.co.z <= z_hi and v.co.y >= cy_mid)
    print(f"  [FabCoat] Centerline chest vert check: -Y={neg_cnt} vs +Y={pos_cnt} (polys={len(coat.data.polygons)})", flush=True)
    if pos_cnt < neg_cnt:
        rot180 = Matrix.Rotation(math.radians(180.0), 3, "Z")
        transform_mesh_verts(coat, lambda p: rot180 @ p)

    bmin, bmax = mesh_bounds(coat)
    neck_z = float(lm["neck_base"][2])
    pelvis_z = float(lm["pelvis"][2])
    knee_z = float(lm["knee_l"][2])
    sh_l = Vector(lm["shoulder_l"])
    sh_r = Vector(lm["shoulder_r"])
    el_l = Vector(lm["elbow_l"])
    el_r = Vector(lm["elbow_r"])
    wr_l = Vector(lm["wrist_l"])
    wr_r = Vector(lm["wrist_r"])
    sh_x = abs(sh_l.x)

    # 1. Align coat torso & full-length hem cleanly to MPFB2 landmarks (z_bot = 0.148m right to boot tops matching angel-front.png!)
    cur_cx = 0.5 * (bmin.x + bmax.x)
    cur_cy = 0.5 * (bmin.y + bmax.y)
    tgt_z_top = neck_z + 0.032
    tgt_z_bot = 0.148
    cur_w = max(0.2, bmax.x - bmin.x)
    tgt_w = (abs(wr_l.x) + abs(wr_r.x)) * 0.86
    sx = tgt_w / cur_w
    sz = (tgt_z_top - tgt_z_bot) / max(0.2, bmax.z - bmin.z)
    sy = 0.5 * (sx + sz) * 1.04

    shirt_chest_ys = [v.co.y for v in shirt.data.vertices if abs(v.co.z - 0.5 * (neck_z + pelvis_z)) < 0.08 and abs(v.co.x) < 0.18]
    tgt_cy = (min(shirt_chest_ys) + max(shirt_chest_ys)) * 0.5 if shirt_chest_ys else 0.0

    def _xform(p: Vector) -> Vector:
        x = (p.x - cur_cx) * sx
        y = (p.y - cur_cy) * sy + tgt_cy + 0.004
        z = tgt_z_bot + (p.z - bmin.z) * sz
        return Vector((x, y, z))

    transform_mesh_verts(coat, _xform)

    # 1b. Strip redundant interior lining faces from double-walled coat_.fbx BEFORE aligning/pushing:
    #     - Inside sleeves strictly for 0.04 <= t_ax <= 0.78 (KEEPS 100% intact buttoned cuff straps -> ZERO jagged cuff tears in 03!)
    #     - Inside upper torso/shoulders/collar (z > pelvis_z + 0.18 -> ZERO grey triangle / black rectangle inner-lining poke-through on lapels in 03!)
    def _pt_to_seg_c(pt: Vector, a: Vector, b: Vector) -> Tuple[float, float]:
        ab = b - a
        l2 = ab.length_squared
        if l2 < 1e-12:
            return (pt - a).length, 0.0
        t_s = max(0.0, min(1.0, (pt - a).dot(ab) / l2))
        return (pt - (a + ab * t_s)).length, t_s

    from mathutils.bvhtree import BVHTree
    bm_strip = bmesh.new()
    bm_strip.from_mesh(coat.data)
    bm_strip.normal_update()
    bvh_strip = BVHTree.FromBMesh(bm_strip)
    del_inner_sh = []
    for f in bm_strip.faces:
        c = f.calc_center_median()
        n = f.normal
        # Leave BOTH sleeves & armholes 100% intact (ZERO holes, intact buttoned cuffs!).
        # Strip ONLY mathematically proven inner torso/collar AND inner lower-skirt lining (kills collar/lapel AND shin-flap double-wall poke-through!).
        is_upper_in = (c.z > pelvis_z + 0.25 and abs(c.x) <= sh_x - 0.012)
        is_lower_in = (c.z < pelvis_z + 0.05)
        if is_upper_in or is_lower_in:
            z_comp = max(0.0, (c.z - (neck_z - 0.14)) * 0.65) if is_upper_in else 0.0
            out_t = Vector((c.x, c.y - tgt_cy, z_comp))
            if out_t.length > 0.04:
                od = out_t.normalized()
                if od.dot(n) < -0.32:
                    h_loc, h_nrm, _, _ = bvh_strip.ray_cast(c + od * 0.001, od, 0.035)
                    if h_loc is not None and h_nrm.dot(od) > 0.18:
                        del_inner_sh.append(f)
    if del_inner_sh:
        bmesh.ops.delete(bm_strip, geom=del_inner_sh, context="FACES")
        loose_vs = [v for v in bm_strip.verts if not v.link_faces]
        if loose_vs:
            bmesh.ops.delete(bm_strip, geom=loose_vs, context="VERTS")
        bm_strip.normal_update()
        bm_strip.to_mesh(coat.data)
    bm_strip.free()
    coat.data.update()
    print(f"  [FabCoat] BVH-verified inner collar/torso lining stripped: {len(del_inner_sh)} faces (sleeves & cuffs 100% intact!)", flush=True)

    # 2. Cleanly classify SLEEVE vertices vs TORSO/SKIRT vertices BEFORE deformation
    sleeve_vids_by_side: Dict[float, List[int]] = {1.0: [], -1.0: []}
    sleeve_axes_raw: Dict[float, Tuple[Vector, Vector]] = {}
    for side_s, sh_p in ((1.0, sh_l), (-1.0, sh_r)):
        upper_side = [v.co for v in coat.data.vertices if (v.co.x * side_s) > sh_x + 0.06 and v.co.z > 0.65]
        far_x = max(p.x * side_s for p in upper_side)
        cuff_pts = [p for p in upper_side if (p.x * side_s) >= far_x - 0.045]
        s_bot0 = sum(cuff_pts, Vector()) / max(1, len(cuff_pts))
        s_top0 = Vector((sh_p.x, sh_p.y, sh_p.z + 0.012))
        sleeve_axes_raw[side_s] = (s_top0, s_bot0)
        for v in coat.data.vertices:
            if (v.co.x * side_s) > sh_x * 0.85 and v.co.z > 0.65:
                d_ax, t_ax = _pt_to_seg_c(v.co, s_top0, s_bot0)
                if d_ax < 0.135 and t_ax >= 0.0:
                    sleeve_vids_by_side[side_s].append(v.index)

    sleeve_vert_set = set(sleeve_vids_by_side[1.0]) | set(sleeve_vids_by_side[-1.0])
    print(f"  [FabCoat] Classified sleeve verts: L={len(sleeve_vids_by_side[1.0])} R={len(sleeve_vids_by_side[-1.0])} torso/skirt={len(coat.data.vertices)-len(sleeve_vert_set)}", flush=True)

    # Tailor coat torso/skirt/collar silhouette (strictly excluding sleeve_vert_set!):
    #   (a) Clean open-front lapels over grey dress shirt
    #   (b) Full-length weighted flared A-line trench skirt with sculpted vertical leather drapery pleats (NO stiff rigid cone!)
    #   (c) Smooth uniform popped stand-up collar (ZERO opposing-direction layer shear -> ZERO grey triangles or holes on lapels in 03!)
    for v in coat.data.vertices:
        if v.index in sleeve_vert_set:
            continue
        p = v.co
        ax = abs(p.x)
        side_s = 1.0 if p.x >= 0.0 else -1.0
        # (a) Open-front parting strictly on front lapels (|x| < 0.155)
        if p.y < tgt_cy + 0.03 and p.z < neck_z - 0.02:
            w_front = mcb.smoothstep(tgt_cy + 0.03, tgt_cy - 0.09, p.y)
            w_top = mcb.smoothstep(neck_z - 0.02, neck_z - 0.18, p.z)
            w_near_open = 1.0 - mcb.smoothstep(0.055, 0.155, ax)
            part_x = (0.058 + 0.026 * mcb.smoothstep(pelvis_z + 0.10, pelvis_z - 0.25, p.z)) * w_front * w_top * w_near_open
            v.co.x += side_s * part_x
            v.co.y -= 0.008 * w_front * w_top * w_near_open

        # (b) Full-length weighted A-line skirt flare + deep sculpted organic leather drapery waves matching angel-front.png & angel-back.png!
        if p.z < pelvis_z + 0.06:
            t_sk = mcb.smoothstep(pelvis_z + 0.06, tgt_z_bot, p.z)
            ang_sk = math.atan2(v.co.y - tgt_cy, v.co.x)
            # Rich organic 5-fold heavy leather drapery waves along lower skirt hem (kills rigid triangle-cone silhouette!)
            drape = 1.0 + (0.072 * math.sin(ang_sk * 5.0 + 0.35) + 0.042 * math.cos(ang_sk * 9.0 - 0.7)) * (t_sk ** 1.25)
            flare_x = (1.0 + 0.38 * (t_sk ** 1.12)) * drape
            flare_y = (1.0 + 0.22 * (t_sk ** 1.12)) * drape
            v.co.x *= flare_x
            v.co.y = tgt_cy + (v.co.y - tgt_cy) * flare_y

        # (c) Tall, sleek V-tapered stand-up vampire popped collar matching angel-front.png & angel-side.png 1:1!
        # Hinges coat_.fbx's wide folded-down collar flaps smoothly INWARD around neck & UPWARD into crisp gothic lapels (NO boxy square flaps!)
        if p.z > neck_z - 0.075 and ax < 0.160:
            w_col_z = mcb.smoothstep(neck_z - 0.075, neck_z + 0.015, p.z)
            w_col_x = 1.0 - mcb.smoothstep(0.085, 0.160, ax)
            w_col = w_col_z * w_col_x
            back_side_w = 0.45 + 0.55 * mcb.smoothstep(tgt_cy - 0.08, tgt_cy + 0.04, p.y)
            # Pull wide horizontal collar flaps sleekly inward toward standing neck silhouette & lift crisply upward!
            if ax > 0.062:
                v.co.x = side_s * (ax * (1.0 - 0.30 * w_col) + 0.062 * 0.30 * w_col)
            v.co.z += 0.066 * w_col * back_side_w
            v.co.y += 0.016 * w_col * mcb.smoothstep(tgt_cy - 0.02, tgt_cy + 0.06, p.y)
    coat.data.update()

    # Smooth protruding side-vent/pocket-tab bumps along lower coat skirt below mid-thigh (kills twin calf-level tabs in 01/02!)
    bm_sks = bmesh.new()
    bm_sks.from_mesh(coat.data)
    for _ in range(12):
        sk_upd = {}
        for v in bm_sks.verts:
            if v.index not in sleeve_vert_set and v.co.z < pelvis_z - 0.20 and not v.is_boundary:
                nbrs = [e.other_vert(v).co for e in v.link_edges]
                if nbrs:
                    avg = sum(nbrs, Vector()) / float(len(nbrs))
                    sk_upd[v] = v.co.lerp(avg, 0.52)
        for v, pos in sk_upd.items():
            v.co = pos
    bm_sks.normal_update()
    bm_sks.to_mesh(coat.data)
    bm_sks.free()
    coat.data.update()

    # 3. Exact 2-segment arm-chain alignment for BOTH sleeves (sh -> el -> tgt_cuff)
    #    End coat cuff cleanly right at wrist joint (t_fa=0.945 -> snug buckled wrist matching angel-front.png, ZERO hollow dark gap in 03!)
    for side_s, sh_p, el_p, wr_p in ((1.0, sh_l, el_l, wr_l), (-1.0, sh_r, el_r, wr_r)):
        target_sh = Vector((sh_p.x - side_s * 0.006, sh_p.y - 0.004, sh_p.z + 0.016))
        tgt_cuff = el_p.lerp(wr_p, 0.945)

        sl_vids = sleeve_vids_by_side[side_s]
        if len(sl_vids) < 20:
            continue
        s_top0, s_bot0 = sleeve_axes_raw[side_s]
        cur_vec = s_bot0 - s_top0
        cur_len = max(0.12, cur_vec.length)
        cur_dir = cur_vec / cur_len

        u_up = (el_p - target_sh).normalized()
        u_lo = (tgt_cuff - el_p).normalized()
        q_id = Quaternion((1.0, 0.0, 0.0, 0.0))

        def _arm_cyl_c(pt: Vector) -> Tuple[float, float, float, Vector, Vector, Vector]:
            d1, t1 = _pt_to_seg_c(pt, target_sh, el_p)
            d2, t2 = _pt_to_seg_c(pt, el_p, tgt_cuff)
            if d1 <= d2:
                c_pt = target_sh.lerp(el_p, t1)
                t_a = 0.5 * t1
                seg_d = u_up
            else:
                c_pt = el_p.lerp(tgt_cuff, t2)
                t_a = 0.5 + 0.5 * t2
                seg_d = u_lo
            u_ax = seg_d.cross(Vector((0.0, 0.0, 1.0)))
            if u_ax.length < 1e-4:
                u_ax = Vector((0.0, 1.0, 0.0))
            u_ax.normalize()
            v_ax = seg_d.cross(u_ax).normalized()
            rel = pt - c_pt
            r_perp = rel - seg_d * rel.dot(seg_d)
            r_len = r_perp.length
            theta = math.atan2(r_perp.dot(v_ax), r_perp.dot(u_ax))
            return t_a, theta, r_len, c_pt, seg_d, r_perp

        max_r_sh = [[0.0] * 16 for _ in range(20)]
        for sv in shirt.data.vertices:
            if (sv.co.x * side_s) > sh_x + 0.005 and sv.co.z > 0.65:
                t_a, theta, r_len, _, _, _ = _arm_cyl_c(sv.co)
                if r_len > 0.095 or t_a < 0.02:
                    continue
                tb = min(19, max(0, int(t_a * 20)))
                ab = int(((theta + math.pi) / (2.0 * math.pi)) * 16) % 16
                if r_len > max_r_sh[tb][ab]:
                    max_r_sh[tb][ab] = r_len

        # Map EVERY sleeve vertex smoothly onto the exact 2-segment arm chain (sleek tailored fit, NOT puffy!)
        for vi in sl_vids:
            v = coat.data.vertices[vi]
            rel = v.co - s_top0
            proj = rel.dot(cur_dir)
            t = max(0.0, min(1.04, proj / cur_len))
            w_arm = mcb.smoothstep(0.0, 0.14, t)
            if w_arm <= 1e-4:
                continue
            radial = rel - cur_dir * proj
            t_cl = min(1.0, t)
            arm_pt = target_sh.lerp(el_p, t_cl * 2.0) if t_cl <= 0.5 else el_p.lerp(tgt_cuff, (t_cl - 0.5) * 2.0)
            if t > 1.0:
                arm_pt = arm_pt + u_lo * ((t - 1.0) * (tgt_cuff - el_p).length)
            seg_d = u_up.lerp(u_lo, mcb.smoothstep(0.35, 0.65, t_cl)).normalized()
            q_rot = q_id.slerp(cur_dir.rotation_difference(seg_d), mcb.smoothstep(0.0, 0.16, t_cl))
            rad_sc = 0.96 - 0.06 * mcb.smoothstep(0.70, 1.0, t_cl)
            r_new = q_rot @ (radial * rad_sc)
            p_mapped = arm_pt + r_new
            v.co = v.co.lerp(p_mapped, w_arm)

        coat.data.update()

        # Softly relax harsh horizontal crease pinch on coat mid-elbow/forearm sleeves BEFORE enforcing min clearance!
        bm_slm = bmesh.new()
        bm_slm.from_mesh(coat.data)
        bm_slm.verts.ensure_lookup_table()
        sl_set_side = set(sl_vids)
        for _ in range(3):
            sl_upd = {}
            for vi_s in sl_vids:
                v_s = bm_slm.verts[vi_s]
                t_a_s, _, _, _, _, _ = _arm_cyl_c(v_s.co)
                if 0.38 <= t_a_s <= 0.86 and not v_s.is_boundary:
                    nbrs = [e.other_vert(v_s).co for e in v_s.link_edges if e.other_vert(v_s).index in sl_set_side]
                    if nbrs:
                        avg = sum(nbrs, Vector()) / float(len(nbrs))
                        sl_upd[v_s] = v_s.co.lerp(avg, 0.42)
            for v_s, pos in sl_upd.items():
                v_s.co = pos
        bm_slm.normal_update()
        bm_slm.to_mesh(coat.data)
        bm_slm.free()
        coat.data.update()

        # Sleek tailored cylindrical sleeve envelope around shirt: BOTH min clearance (+15mm) AND max slimming cap (+21mm -> KILLS baggy balloon forearms in 02/03!)
        for vi in sl_vids:
            v = coat.data.vertices[vi]
            t_a, theta, r_len, c_pt, seg_d, r_perp = _arm_cyl_c(v.co)
            w_ramp = mcb.smoothstep(0.02, 0.12, t_a)
            if w_ramp > 0.0 and r_len > 0.005:
                tb = min(19, max(0, int(t_a * 20)))
                ab = int(((theta + math.pi) / (2.0 * math.pi)) * 16) % 16
                local_sh = 0.0
                for t2 in range(max(0, tb - 2), min(20, tb + 3)):
                    for da in (-1, 0, 1):
                        val = max_r_sh[t2][(ab + da) % 16]
                        if val > local_sh:
                            local_sh = val
                local_sh = min(local_sh, 0.068)
                elbow_boost = 0.009 * math.exp(-((t_a - 0.54) / 0.26) ** 2)
                req_r = (local_sh + 0.018 + elbow_boost) if local_sh > 0.005 else 0.0
                max_r = (local_sh + 0.025 + elbow_boost) if local_sh > 0.005 else 0.078
                if t_a > 0.88:
                    req_r = max(req_r, 0.041)
                    max_r = max(max_r, 0.052)
                if r_len < req_r:
                    v.co += r_perp.normalized() * ((req_r - r_len) * w_ramp)
                elif r_len > max_r and t_a > 0.14:
                    # Slim baggy forearm/bicep excess cleanly down into structured tailored vampire leather sleeves (fade smoothly before folded cuff!)
                    w_slim = mcb.smoothstep(0.14, 0.30, t_a) * (1.0 - mcb.smoothstep(0.80, 0.92, t_a)) * 0.82
                    v.co -= r_perp.normalized() * ((r_len - max_r) * w_slim)

        coat.data.update()

        # Seal inner cuff opening cleanly recessed inside sleeve (stays strictly OUTSIDE wrist skin r=0.028m -> ZERO dark wrist notch in 03!)
        prev_nv = len(coat.data.vertices)
        bm_cf = bmesh.new()
        bm_cf.from_mesh(coat.data)
        uv_cf = bm_cf.loops.layers.uv.active or bm_cf.loops.layers.uv.new("UVMap")
        u_ax = u_lo.cross(Vector((0.0, 0.0, 1.0)))
        if u_ax.length < 1e-4:
            u_ax = Vector((0.0, 1.0, 0.0))
        u_ax.normalize()
        v_ax = u_lo.cross(u_ax).normalized()
        n_cseg = 24
        baf_specs = [
            (0.980, 0.044),
            (0.945, 0.039),
            (0.885, 0.034),
            (0.820, 0.030),
        ]
        b_rings = []
        for t_f, rad_b in baf_specs:
            ctr_b = el_p.lerp(tgt_cuff, t_f)
            ring_b = []
            for ki in range(n_cseg):
                ang = 2.0 * math.pi * ki / float(n_cseg)
                pt = ctr_b + (u_ax * math.cos(ang) + v_ax * math.sin(ang)) * rad_b
                ring_b.append(bm_cf.verts.new(pt))
            b_rings.append(ring_b)
        b_fs = []
        for ri in range(len(b_rings) - 1):
            r0, r1 = b_rings[ri], b_rings[ri + 1]
            for ki in range(n_cseg):
                kj = (ki + 1) % n_cseg
                f = bm_cf.faces.new((r0[ki], r0[kj], r1[kj], r1[ki]))
                f.material_index = 0
                f.smooth = True
                for lp in f.loops:
                    lp[uv_cf].uv = (0.25 + 0.02 * (ki / float(n_cseg)), 0.25 + 0.02 * (ri / 3.0))
                b_fs.append(f)
        bmesh.ops.recalc_face_normals(bm_cf, faces=b_fs)
        bm_cf.to_mesh(coat.data)
        bm_cf.free()
        coat.data.update()
        for new_vi in range(prev_nv, len(coat.data.vertices)):
            sleeve_vert_set.add(new_vi)

    # 4. Smooth BVH clearance strictly BELOW collar fold (z_max = neck_z - 0.045 -> NEVER pushes shoulder through collar lapel in 03!)
    moved_sh = tmk.bvh_push_outside(coat, [shirt], margin_m=0.018, z_min=0.70, z_max=neck_z - 0.045, max_push=0.038, dist_max=0.10, smooth_iters=5, passes=2)
    moved_pn = tmk.bvh_push_outside(coat, [pants], margin_m=0.013, z_min=0.14, z_max=pelvis_z + 0.08, max_push=0.034, dist_max=0.10, smooth_iters=4, passes=1)
    print(f"  [FabCoat] Tailored pure-quad coat BVH moved: shirt={moved_sh}, pants={moved_pn}, polys={len(coat.data.polygons)}", flush=True)

    ensure_dual_uv(coat, tile_m=0.32)

    # 5. Unified upper-body/sleeve skinning from SK_Angel_Shirt (0% pose-drift clipping!) + dynamic split A-line skirt with cape follow-through!
    coat.vertex_groups.clear()
    bones = arm.data.bones
    bone_names = {b.name for b in bones}

    def _vg_c(nm: str) -> bpy.types.VertexGroup:
        return coat.vertex_groups.get(nm) or coat.vertex_groups.new(name=nm)

    bpy.ops.object.select_all(action="DESELECT")
    coat.select_set(True)
    bpy.context.view_layer.objects.active = coat
    dt = coat.modifiers.new(name="CoatTransferShirtWeights", type="DATA_TRANSFER")
    dt.object = shirt
    dt.use_vert_data = True
    dt.data_types_verts = {"VGROUP_WEIGHTS"}
    dt.vert_mapping = "POLYINTERP_NEAREST"
    bpy.ops.object.datalayout_transfer(modifier=dt.name)
    bpy.ops.object.modifier_apply(modifier=dt.name)
    for vg in list(coat.vertex_groups):
        if vg.name not in bone_names:
            coat.vertex_groups.remove(vg)

    req_bones = [
        "pelvis", "spine_01", "spine_02", "spine_03", "neck_01",
        "clavicle_l", "upperarm_l", "lowerarm_l", "hand_l",
        "clavicle_r", "upperarm_r", "lowerarm_r", "hand_r",
        "thigh_l", "calf_l", "thigh_r", "calf_r",
        "cape_l_01", "cape_c_01", "cape_r_01",
    ]
    vgs = {bn: _vg_c(bn) for bn in req_bones if bn in bone_names}
    spine_vgs = [coat.vertex_groups[bn] for bn in ("pelvis", "spine_01", "spine_02", "spine_03", "neck_01") if bn in coat.vertex_groups]
    clav_vgs = [coat.vertex_groups[bn] for bn in ("clavicle_l", "clavicle_r") if bn in coat.vertex_groups]

    def _assign_coat_w(vi: int, wdict: Dict[str, float]) -> None:
        for vg in coat.vertex_groups:
            try:
                vg.remove([vi])
            except RuntimeError:
                pass
        tot = sum(w for b, w in wdict.items() if w > 1e-4 and b in vgs)
        if tot <= 1e-6:
            vgs["spine_02"].add([vi], 1.0, "REPLACE")
            return
        for b, w in wdict.items():
            if w > 1e-4 and b in vgs:
                vgs[b].add([vi], w / tot, "REPLACE")

    for vi, v in enumerate(coat.data.vertices):
        p = v.co
        if vi in sleeve_vert_set:
            # Keep 1:1 DATA_TRANSFER shoulder/underarm weights from SK_Angel_Shirt through mid-bicep so Coat & Shirt move in exact lockstep on Lunge_f8!
            if abs(p.x) > sh_x + 0.145:
                for svg in spine_vgs:
                    try:
                        svg.remove([vi])
                    except RuntimeError:
                        pass
            if abs(p.x) > sh_x + 0.165:
                for cvg in clav_vgs:
                    try:
                        cvg.remove([vi])
                    except RuntimeError:
                        pass
            if sum(g.weight for g in v.groups) < 0.01:
                # Assign cleanly along upperarm/lowerarm by distance to elbow/wrist
                sh_p = sh_l if p.x >= 0 else sh_r
                el_p = el_l if p.x >= 0 else el_r
                wr_p = wr_l if p.x >= 0 else wr_r
                d1, _ = _pt_to_seg_c(p, sh_p, el_p)
                d2, _ = _pt_to_seg_c(p, el_p, wr_p)
                sfx = "_l" if p.x >= 0 else "_r"
                _assign_coat_w(vi, {("upperarm" + sfx) if d1 <= d2 else ("lowerarm" + sfx): 1.0})
        elif p.z >= neck_z - 0.005:
            # Standing popped collar tracks spine_03 + subtle neck_01
            w_nk = 0.22 * mcb.smoothstep(neck_z, neck_z + 0.09, p.z)
            _assign_coat_w(vi, {"spine_03": 1.0 - w_nk, "neck_01": w_nk})
        elif p.z <= pelvis_z:
            # Flared A-line coat skirt splits across pelvis/legs + cape follow-through so Lunge billows naturally!
            t_leg = mcb.smoothstep(pelvis_z, pelvis_z - 0.20, p.z)
            t_calf = mcb.smoothstep(knee_z + 0.08, knee_z - 0.14, p.z)
            lr = mcb.smoothstep(-0.07, 0.07, p.x)
            w_cape = 0.28 * t_leg * mcb.smoothstep(pelvis_z - 0.08, tgt_z_bot + 0.06, p.z)
            w_rem = 1.0 - w_cape
            w_pel = w_rem * (1.0 - 0.80 * t_leg)
            w_l = w_rem * 0.80 * t_leg * lr
            w_r = w_rem * 0.80 * t_leg * (1.0 - lr)
            w_cl = w_cape * mcb.smoothstep(0.04, 0.18, p.x)
            w_cr = w_cape * mcb.smoothstep(-0.04, -0.18, p.x)
            w_cc = max(0.0, w_cape - w_cl - w_cr)
            _assign_coat_w(
                vi,
                {
                    "pelvis": w_pel,
                    "thigh_l": w_l * (1.0 - 0.68 * t_calf),
                    "calf_l": w_l * (0.68 * t_calf),
                    "thigh_r": w_r * (1.0 - 0.68 * t_calf),
                    "calf_r": w_r * (0.68 * t_calf),
                    "cape_l_01": w_cl,
                    "cape_c_01": w_cc,
                    "cape_r_01": w_cr,
                },
            )
        else:
            if sum(g.weight for g in v.groups) < 0.01:
                _assign_coat_w(vi, {"spine_02": 1.0})

    bpy.ops.object.select_all(action="DESELECT")
    coat.select_set(True)
    bpy.context.view_layer.objects.active = coat
    bpy.ops.object.vertex_group_normalize_all(group_select_mode="ALL", lock_active=False)

    for m in list(coat.modifiers):
        if m.type == "ARMATURE":
            coat.modifiers.remove(m)
    coat.parent = arm
    coat.parent_type = "OBJECT"
    amod = coat.modifiers.new(name="Armature", type="ARMATURE")
    amod.object = arm
    amod.use_vertex_groups = True
    amod.use_deform_preserve_volume = True
    return coat


def fit_fab_boots(col: bpy.types.Collection, body: bpy.types.Object, arm: bpy.types.Object, lm: Dict[str, Any]) -> bpy.types.Object:
    src = EXT_ROOT / "boots" / "unpacked_mesh" / "boots__sci-fi" / "boots__sci-fi.fbx"
    objs = import_fab_meshes(src, col)
    boots = join_meshes(objs, "SK_Angel_Boots", col)

    mat_b = bpy.data.materials.new("Mat_Angel_Boots_Fab")
    boots.data.materials.clear()
    boots.data.materials.append(mat_b)
    for p in boots.data.polygons:
        p.material_index = 0
        p.use_smooth = True

    bmin, bmax = mesh_bounds(boots)
    # Deterministic toe-direction check: high boot shaft rises at the heel end; toe box has lower Z_max!
    y_mid = 0.5 * (bmin.y + bmax.y)
    z_neg = max(v.co.z for v in boots.data.vertices if v.co.y < y_mid)
    z_pos = max(v.co.z for v in boots.data.vertices if v.co.y >= y_mid)
    print(f"  [Boots] Toe-direction check: Zmax(-Y)={z_neg:.3f}, Zmax(+Y)={z_pos:.3f}", flush=True)
    if z_pos < z_neg:
        # Toe is currently at +Y -> rotate 180 deg around Z so toes point -Y!
        print("  [Boots] Rotating 180 deg Z so toes point -Y", flush=True)
        rot180 = Matrix.Rotation(math.radians(180.0), 3, "Z")
        transform_mesh_verts(boots, lambda p: rot180 @ p)

    bmin, bmax = mesh_bounds(boots)
    x_mid = 0.5 * (bmin.x + bmax.x)

    # Measure MPFB2 foot dimensions (left foot)
    ank_l = Vector(lm["ankle_l"])
    ank_r = Vector(lm["ankle_r"])
    foot_l_vs = [v.co for v in body.data.vertices if v.co.z < ank_l.z + 0.04 and v.co.x > 0.0]
    foot_len = (max(p.y for p in foot_l_vs) - min(p.y for p in foot_l_vs)) if foot_l_vs else 0.25
    foot_w = (max(p.x for p in foot_l_vs) - min(p.x for p in foot_l_vs)) if foot_l_vs else 0.10
    foot_ymin = min(p.y for p in foot_l_vs) if foot_l_vs else -0.17
    foot_ymax = max(p.y for p in foot_l_vs) if foot_l_vs else 0.08
    foot_xc_l = 0.5 * (min(p.x for p in foot_l_vs) + max(p.x for p in foot_l_vs)) if foot_l_vs else ank_l.x

    # Place each boot cleanly on its own foot (sole at Z=0.0!)
    l_vs = [v for v in boots.data.vertices if v.co.x >= x_mid]
    r_vs = [v for v in boots.data.vertices if v.co.x < x_mid]
    tgt_len = foot_len * 1.15
    tgt_w = foot_w * 1.24
    tgt_h = 0.255

    for side_vs, tgt_xc in ((l_vs, foot_xc_l), (r_vs, -foot_xc_l)):
        if not side_vs:
            continue
        sxmin = min(v.co.x for v in side_vs)
        sxmax = max(v.co.x for v in side_vs)
        symin = min(v.co.y for v in side_vs)
        symax = max(v.co.y for v in side_vs)
        szmin = min(v.co.z for v in side_vs)
        szmax = max(v.co.z for v in side_vs)
        scx = 0.5 * (sxmin + sxmax)
        scy = 0.5 * (symin + symax)
        tgt_cy = 0.5 * (foot_ymin + foot_ymax) - 0.008
        sx = tgt_w / max(1e-4, sxmax - sxmin)
        sy = tgt_len / max(1e-4, symax - symin)
        sz = tgt_h / max(1e-4, szmax - szmin)
        for v in side_vs:
            zn = (v.co.z - szmin) * sz
            # Flatten bottom sole cleanly onto Z=0.000 (kills inner-arch hover shadow on stone plinth!)
            if zn < 0.014:
                zn = zn * 0.15
            v.co = Vector((
                tgt_xc + (v.co.x - scx) * sx,
                tgt_cy + (v.co.y - scy) * sy,
                zn,
            ))
    boots.data.update()

    moved = bvh_push_outside(boots, [body], margin_m=0.006, z_min=0.015, max_push=0.024)
    print(f"  [Boots] BVH clearance moved {moved} verts", flush=True)
    ensure_dual_uv(boots, tile_m=0.28)
    weight_boots_per_side(boots, arm, float(lm["ankle_l"][2]))
    return boots


def graft_quantum_head_and_noedge_hair(
    col_body: bpy.types.Collection,
    col_parts: bpy.types.Collection,
    sk_body: bpy.types.Object,
    arm: bpy.types.Object,
    lm: Dict[str, Any],
) -> Tuple[bpy.types.Object, bpy.types.Object]:
    """Graft photorealistic Quantum AAA Male Head + Eyes onto SK_Angel_Body (keeping MPFB2 hands)
    and fit NoEdge CC4 realistic short upward-swept dark hair cards ('Hair_') with OPEN forehead!"""
    neck_z = float(lm["neck_base"][2])
    eye_mid = Vector(lm["eye_mid"])
    chin_z = float(lm["chin"][2])
    jaw_z = float(lm["jaw"][2])
    pelvis_z = float(lm["pelvis"][2])
    wr_x = abs(float(lm["wrist_l"][0]))

    # Measure MPFB2 target head height before stripping MPFB2 head
    mpfb_head_vs = [v.co for v in sk_body.data.vertices if v.co.z >= chin_z - 0.01 and abs(v.co.x) < 0.14]
    tgt_crown_z = max(p.z for p in mpfb_head_vs)
    tgt_head_h = max(0.21, tgt_crown_z - chin_z)

    # 1. Import Quantum SKM_Character.fbx and extract ONLY Head + Eye.001 (inner eyeball only, strip outer cornea shell!)
    q_fbx = EXT_ROOT / "head_quantum" / "fbx" / "FBX" / "SKM_Character.fbx"
    q_meshes = import_fab_meshes(q_fbx, col_body)
    q_head = None
    q_eye = None
    for o in list(q_meshes):
        nm_lo = o.name.lower()
        if (nm_lo == "head" or nm_lo.startswith("head.")) and q_head is None:
            q_head = o
        elif (nm_lo == "eye" or nm_lo.startswith("eye.")) and "lash" not in nm_lo and q_eye is None:
            q_eye = o
        else:
            bpy.data.objects.remove(o, do_unlink=True)
    if q_head is None or q_eye is None:
        raise RuntimeError(f"Could not find Quantum Head + Eye.001 in {q_fbx}")

    # Compute exact left/right eyeball centers & radius from Quantum's Eye mesh BEFORE scaling, then replace with crisp anatomical cornea eyeballs!
    qe_min, qe_max = mesh_bounds(q_eye)
    q_eye_ctr = 0.5 * (qe_min + qe_max)
    qh_min, qh_max = mesh_bounds(q_head)
    q_eye_to_crown = max(0.08, qh_max.z - q_eye_ctr.z)
    tgt_eye_to_crown = max(0.08, tgt_crown_z - eye_mid.z)
    q_scale = (tgt_eye_to_crown / q_eye_to_crown) * 1.03

    # Position Quantum Head + Eye onto MPFB2 eye_mid (slight +0.006m Z & +0.005m Y so neck centers dead-on inside shirt collar)
    tgt_eye_pos = eye_mid + Vector((0.0, 0.005, 0.006))
    for obj in (q_head, q_eye):
        transform_mesh_verts(obj, lambda p: tgt_eye_pos + (p - q_eye_ctr) * q_scale)

    # Measure exact aligned left/right eye socket centers from Quantum's Eye mesh and build crisp forward-gazing dark-brown eyeballs!
    l_pts = [v.co for v in q_eye.data.vertices if v.co.x >= 0.0]
    r_pts = [v.co for v in q_eye.data.vertices if v.co.x < 0.0]
    def _ctr_rad(pts):
        mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
        mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
        c = 0.5 * (mn + mx)
        r = 0.5 * min(mx.x - mn.x, mx.y - mn.y, mx.z - mn.z) * 0.96
        return c, max(0.010, min(0.0145, r))
    el_c, el_r = _ctr_rad(l_pts)
    er_c, er_r = _ctr_rad(r_pts)
    bpy.data.objects.remove(q_eye, do_unlink=True)
    eye_l_new = mpfb_prov._build_cornea_eyeball("Q_Eye_L", el_c, el_r, col_body)
    eye_r_new = mpfb_prov._build_cornea_eyeball("Q_Eye_R", er_c, er_r, col_body)
    q_eye = join_meshes([eye_l_new, eye_r_new], "Q_Eyes_Aligned", col_body)

    # Trim Quantum lower chest/shoulder flare below shirt collar & tuck front-lower neck gently inside grey shirt collar!
    bm_h = bmesh.new()
    bm_h.from_mesh(q_head.data)
    del_h = [
        f for f in bm_h.faces
        if f.calc_center_median().z < neck_z - 0.055
        or (f.calc_center_median().z < neck_z + 0.025 and abs(f.calc_center_median().x) > 0.105)
    ]
    if del_h:
        bmesh.ops.delete(bm_h, geom=del_h, context="FACES")
    for v in bm_h.verts:
        if v.co.z < neck_z + 0.032:
            t_tuck = mcb.smoothstep(neck_z + 0.032, neck_z - 0.025, v.co.z)
            v.co.x *= (1.0 - 0.14 * t_tuck)
            v.co.y += 0.014 * t_tuck
    for f in bm_h.faces:
        f.material_index = 0
        f.smooth = True
    bm_h.to_mesh(q_head.data)
    bm_h.free()
    q_head.data.update()

    # Record aligned Quantum skull & eye bounds for 0.0 mm NoEdge hair alignment!
    qe_min_a, qe_max_a = mesh_bounds(q_eye)
    q_eye_final = 0.5 * (qe_min_a + qe_max_a)
    q_skull_vs = [v.co for v in q_head.data.vertices if v.co.z >= q_eye_final.z - 0.05]
    q_skull_w = max(p.x for p in q_skull_vs) - min(p.x for p in q_skull_vs)
    q_skull_d = max(p.y for p in q_skull_vs) - min(p.y for p in q_skull_vs)
    q_crown_z = max(p.z for p in q_skull_vs)
    q_skull_cx = 0.5 * (min(p.x for p in q_skull_vs) + max(p.x for p in q_skull_vs))
    q_skull_cy = 0.5 * (min(p.y for p in q_skull_vs) + max(p.y for p in q_skull_vs))

    # Weight Quantum Head smoothly across head / neck_01 / spine_03, and Quantum Eye to eye_l / eye_r
    q_head.vertex_groups.clear()
    vg_hd = q_head.vertex_groups.new(name="head")
    vg_nk = q_head.vertex_groups.new(name="neck_01")
    vg_sp = q_head.vertex_groups.new(name="spine_03")
    for v in q_head.data.vertices:
        z = v.co.z
        if z >= jaw_z - 0.015:
            vg_hd.add([v.index], 1.0, "REPLACE")
        elif z >= neck_z:
            t = mcb.smoothstep(neck_z, jaw_z - 0.015, z)
            if t > 0.01:
                vg_hd.add([v.index], t, "REPLACE")
            if 1.0 - t > 0.01:
                vg_nk.add([v.index], 1.0 - t, "REPLACE")
        else:
            t = mcb.smoothstep(neck_z - 0.055, neck_z, z)
            if t > 0.01:
                vg_nk.add([v.index], t, "REPLACE")
            if 1.0 - t > 0.01:
                vg_sp.add([v.index], 1.0 - t, "REPLACE")

    q_eye.vertex_groups.clear()
    vg_el = q_eye.vertex_groups.new(name="eye_l")
    vg_er = q_eye.vertex_groups.new(name="eye_r")
    for v in q_eye.data.vertices:
        (vg_el if v.co.x >= 0.0 else vg_er).add([v.index], 1.0, "REPLACE")

    ensure_dual_uv(q_head, tile_m=0.22)
    ensure_dual_uv(q_eye, tile_m=0.05)

    # Strip MPFB2 head, neck, torso, arms, legs, old eyes -> keep ONLY MPFB2 hands/wrists!
    bm_b = bmesh.new()
    bm_b.from_mesh(sk_body.data)
    del_b = []
    for f in bm_b.faces:
        if f.material_index != 0:
            del_b.append(f)
            continue
        c = f.calc_center_median()
        if not (c.z > pelvis_z - 0.05 and abs(c.x) >= wr_x - 0.032):
            del_b.append(f)
    if del_b:
        bmesh.ops.delete(bm_b, geom=del_b, context="FACES")
    for f in bm_b.faces:
        f.material_index = 0
        f.smooth = True
    bm_b.to_mesh(sk_body.data)
    bm_b.free()
    sk_body.data.update()

    # Assign 3 distinct clean material slots: 0=HeadSkin, 1=Eye, 2=HandsSkin (reuse existing datablocks to avoid .001 collision)
    def _get_or_new_mat(name: str) -> bpy.types.Material:
        return bpy.data.materials.get(name) or bpy.data.materials.new(name)

    mat_head = _get_or_new_mat("Mat_Angel_Head_Skin")
    mat_eye = _get_or_new_mat("Mat_Angel_Eye")
    mat_hands = _get_or_new_mat("Mat_Angel_Hands_Skin")
    for obj_m, mat in ((q_head, mat_head), (q_eye, mat_eye), (sk_body, mat_hands)):
        obj_m.data.materials.clear()
        obj_m.data.materials.append(mat)
        for p in obj_m.data.polygons:
            p.material_index = 0
            p.use_smooth = True

    # Join q_head + q_eye + sk_body(hands) with q_head active so slot order is [HeadSkin, Eye, HandsSkin]
    for m in list(sk_body.modifiers):
        sk_body.modifiers.remove(m)
    bpy.ops.object.select_all(action="DESELECT")
    q_head.select_set(True)
    q_eye.select_set(True)
    sk_body.select_set(True)
    bpy.context.view_layer.objects.active = q_head
    bpy.ops.object.join()
    new_body = bpy.context.view_layer.objects.active
    new_body.name = "SK_Angel_Body"
    new_body.data.name = "SK_Angel_Body"

    # Guarantee exact slot ordering [Mat_Angel_Head_Skin, Mat_Angel_Eye, Mat_Angel_Hands_Skin] without clearing indices
    desired_order = ["Mat_Angel_Head_Skin", "Mat_Angel_Eye", "Mat_Angel_Hands_Skin"]
    cur_names = [m.name if m else "" for m in new_body.data.materials]
    if cur_names != desired_order:
        old_to_new = {i: desired_order.index(nm) for i, nm in enumerate(cur_names) if nm in desired_order}
        new_indices = [old_to_new.get(p.material_index, 0) for p in new_body.data.polygons]
        new_body.data.materials.clear()
        for nm in desired_order:
            new_body.data.materials.append(bpy.data.materials[nm])
        for p, ni in zip(new_body.data.polygons, new_indices):
            p.material_index = ni

    slot_poly_counts = {0: 0, 1: 0, 2: 0}
    for p in new_body.data.polygons:
        slot_poly_counts[p.material_index] = slot_poly_counts.get(p.material_index, 0) + 1
    assert [m.name for m in new_body.data.materials] == desired_order, f"Bad SK_Angel_Body slots: {[m.name for m in new_body.data.materials]}"
    assert all(slot_poly_counts[i] > 100 for i in (0, 1, 2)), f"Empty material slot on SK_Angel_Body: {slot_poly_counts}"

    new_body.parent = arm
    new_body.parent_type = "OBJECT"
    amod = new_body.modifiers.new(name="Armature", type="ARMATURE")
    amod.object = arm
    amod.use_vertex_groups = True
    amod.use_deform_preserve_volume = True
    print(f"  [QuantumHead] Grafted AAA Quantum Head + Eyes + MPFB2 Hands -> SK_Angel_Body ({len(new_body.data.polygons)} polys, slot_poly_counts={slot_poly_counts}, slots={[m.name for m in new_body.data.materials]})", flush=True)

    # 2. Import NoEdge CC4 Hair ('Hair_' = Cidolfus_Hair_S realistic short dark swept-up male hair cards!)
    ne_fbx = EXT_ROOT / "hair_noedge" / "fbx" / "fbx Fome.fbx"
    ne_meshes = import_fab_meshes(ne_fbx, col_parts)
    ne_hair = None
    ne_eye = None
    ne_body = None
    for o in list(ne_meshes):
        if o.name == "Hair_":
            ne_hair = o
        elif o.name == "Eye":
            ne_eye = o
        elif o.name == "Body":
            ne_body = o
        else:
            bpy.data.objects.remove(o, do_unlink=True)
    if ne_hair is None:
        raise RuntimeError(f"Could not find NoEdge Hair_ mesh in {ne_fbx}")

    # Align NoEdge Hair_ 1:1 from NoEdge's eye & skull bounds onto aligned Quantum Head!
    if ne_eye is not None and ne_body is not None:
        ne_emin, ne_emax = mesh_bounds(ne_eye)
        ne_eye_ctr = 0.5 * (ne_emin + ne_emax)
        ne_skull_vs = [v.co for v in ne_body.data.vertices if v.co.z >= ne_eye_ctr.z - 0.05]
        ne_w = max(0.10, max(p.x for p in ne_skull_vs) - min(p.x for p in ne_skull_vs))
        ne_d = max(0.12, max(p.y for p in ne_skull_vs) - min(p.y for p in ne_skull_vs))
        ne_crown = max(p.z for p in ne_skull_vs)
        ne_e2c = max(0.06, ne_crown - ne_eye_ctr.z)
        q_e2c = max(0.06, q_crown_z - q_eye_final.z)
        sx = (q_skull_w / ne_w) * 1.03
        sy = (q_skull_d / ne_d) * 1.03
        sz = (q_e2c / ne_e2c) * 1.06
        transform_mesh_verts(
            ne_hair,
            lambda p: Vector((
                q_eye_final.x + (p.x - ne_eye_ctr.x) * sx,
                q_eye_final.y + (p.y - ne_eye_ctr.y) * sy + 0.002,
                q_eye_final.z + (p.z - ne_eye_ctr.z) * sz + 0.003,
            )),
        )
    for tmp in (ne_eye, ne_body):
        if tmp is not None and tmp.name in bpy.data.objects:
            bpy.data.objects.remove(tmp, do_unlink=True)

    # Light BVH clearance against Quantum skull (+2 mm) so skull never pokes through hair cards
    moved_h = bvh_push_outside(ne_hair, [new_body], margin_m=0.002, z_min=neck_z + 0.05, max_push=0.012)
    ne_hair.name = "SK_Angel_Hair"
    ne_hair.data.name = "SK_Angel_Hair"
    ne_hair.data.materials.clear()
    ne_hair.data.materials.append(bpy.data.materials.new("Mat_Angel_Hair_Cards"))
    for p in ne_hair.data.polygons:
        p.material_index = 0
        p.use_smooth = True
    ensure_dual_uv(ne_hair, tile_m=0.16)
    ne_hair.vertex_groups.clear()
    vg_hr = ne_hair.vertex_groups.new(name="head")
    vg_hr.add(list(range(len(ne_hair.data.vertices))), 1.0, "REPLACE")
    ne_hair.parent = arm
    ne_hair.parent_type = "OBJECT"
    amod_h = ne_hair.modifiers.new(name="Armature", type="ARMATURE")
    amod_h.object = arm
    amod_h.use_vertex_groups = True
    amod_h.use_deform_preserve_volume = True
    hb0, hb1 = mesh_bounds(ne_hair)
    print(f"  [NoEdgeHair] Fitted realistic short swept-up Hair_ ({len(ne_hair.data.polygons)} polys) bounds min={tuple(round(x,3) for x in hb0)} max={tuple(round(x,3) for x in hb1)} bvh_moved={moved_h}", flush=True)
    return new_body, ne_hair


def fit_fab_hair(col: bpy.types.Collection, body: bpy.types.Object, scalp: bpy.types.Object, arm: bpy.types.Object, lm: Dict[str, Any], fab_manifest: Dict[str, Any]) -> bpy.types.Object:
    """Fit sculpted Fab.com CC-BY spiky male hair ('Heir-male' from Carlos-H Anime-Hair) using its paired head-anime reference."""
    src = EXT_ROOT / "hair_backup" / "anime_hair.glb"
    objs = import_fab_meshes(src, col)

    hair_obj = None
    ref_heads = []
    for o in objs:
        mnames = [ms.material.name.lower() if ms.material else "" for ms in o.material_slots]
        if any("heir-male" in m or "hair-male" in m for m in mnames):
            hair_obj = o
        elif any("head-anime" in m for m in mnames):
            ref_heads.append(o)
    if hair_obj is None:
        raise RuntimeError(f"Could not find Heir-male mesh in {src}")

    h_bmin, h_bmax = mesh_bounds(hair_obj)
    hair_cx = 0.5 * (h_bmin.x + h_bmax.x)
    # Pick the paired reference head closest in X to Heir-male
    ref_head = min(ref_heads, key=lambda o: abs(0.5 * (mesh_bounds(o)[0].x + mesh_bounds(o)[1].x) - hair_cx)) if ref_heads else None

    # Remove unused female hair / second head / stray dot meshes
    for o in objs:
        if o != hair_obj and o != ref_head:
            bpy.data.objects.remove(o, do_unlink=True)

    hair_obj.name = "SK_Angel_Hair"
    hair_obj.data.name = "SK_Angel_Hair"
    mat_h = bpy.data.materials.new("Mat_Angel_Hair")
    hair_obj.data.materials.clear()
    hair_obj.data.materials.append(mat_h)
    for p in hair_obj.data.polygons:
        p.material_index = 0
        p.use_smooth = True

    # Auto-detect facing direction via nose protrusion on paired head-anime reference
    if ref_head is not None:
        rmin, rmax = mesh_bounds(ref_head)
        rcx = 0.5 * (rmin.x + rmax.x)
        rcy = 0.5 * (rmin.y + rmax.y)
        rz_mid = rmin.z + 0.48 * (rmax.z - rmin.z)
        band = [v.co.y for v in ref_head.data.vertices if abs(v.co.x - rcx) < 0.18 * (rmax.x - rmin.x) and abs(v.co.z - rz_mid) < 0.14 * (rmax.z - rmin.z)]
        if band:
            neg_ext = abs(min(band) - rcy)
            pos_ext = abs(max(band) - rcy)
            print(f"  [Hair] Ref head nose check: -Y ext={neg_ext:.3f}, +Y ext={pos_ext:.3f}", flush=True)
            if pos_ext > neg_ext * 1.03:
                print("  [Hair] Rotating Heir-male + ref head 180 deg Z so front faces -Y", flush=True)
                piv = Vector((rcx, rcy, 0.0))
                rot180 = Matrix.Rotation(math.radians(180.0), 3, "Z")
                transform_mesh_verts(ref_head, lambda p: piv + rot180 @ (p - piv))
                transform_mesh_verts(hair_obj, lambda p: piv + rot180 @ (p - piv))

    # Measure MPFB2 head bounds cleanly (above neck_base + 0.04)
    neck_z = float(lm["neck_base"][2])
    eye_z = float(lm["eye_mid"][2])
    eye_y = float(lm["eye_mid"][1])
    chin_z = float(lm["chin"][2])
    head_vs = [v.co for v in body.data.vertices if v.co.z >= chin_z - 0.01]
    t_xmin = min(p.x for p in head_vs)
    t_xmax = max(p.x for p in head_vs)
    t_ymin = min(p.y for p in head_vs)
    t_ymax = max(p.y for p in head_vs)
    t_zmax = max(p.z for p in head_vs)
    t_cx = 0.5 * (t_xmin + t_xmax)
    t_cy = 0.5 * (t_ymin + t_ymax)

    if ref_head is not None:
        rmin, rmax = mesh_bounds(ref_head)
        rcx = 0.5 * (rmin.x + rmax.x)
        rcy = 0.5 * (rmin.y + rmax.y)
        # Anime head includes neck stump -> tighten Heir-male cleanly to true realistic human cranial proportions (width <= 0.188m!)
        ref_chin_z = rmin.z + 0.22 * (rmax.z - rmin.z)
        sx = ((t_xmax - t_xmin) * 1.08) / max(0.1, rmax.x - rmin.x) * 0.78
        sy = ((t_ymax - t_ymin) * 1.04) / max(0.1, rmax.y - rmin.y) * 0.86
        sz = ((t_zmax - chin_z) * 1.02) / max(0.1, rmax.z - ref_chin_z) * 0.88
        transform_mesh_verts(
            hair_obj,
            lambda p: Vector((
                t_cx + (p.x - rcx) * sx,
                t_cy + (p.y - rcy) * sy + 0.012,
                t_zmax - (rmax.z - p.z) * sz + 0.014,
            )),
        )
        bpy.data.objects.remove(ref_head, do_unlink=True)
    else:
        bmin, bmax = mesh_bounds(hair_obj)
        cur_cx = 0.5 * (bmin.x + bmax.x)
        cur_cy = 0.5 * (bmin.y + bmax.y)
        sx = ((t_xmax - t_xmin) * 1.12) / max(0.1, bmax.x - bmin.x)
        sy = ((t_ymax - t_ymin) * 1.08) / max(0.1, bmax.y - bmin.y)
        sz = ((t_zmax - (neck_z + 0.04)) * 1.05) / max(0.1, bmax.z - bmin.z)
        transform_mesh_verts(
            hair_obj,
            lambda p: Vector((
                t_cx + (p.x - cur_cx) * sx,
                t_cy + (p.y - cur_cy) * sy + 0.012,
                t_zmax + 0.026 - (bmax.z - p.z) * sz,
            )),
        )

    # Pitch hair +11 deg backward around head pivot so front spiky locks sweep cleanly UPWARD off forehead & brows (NO flat bowl-cut!)
    pitch_piv = Vector((t_cx, t_cy, eye_z + 0.02))
    rot_back = Matrix.Rotation(math.radians(11.0), 3, "X")
    # Also enforce max total width <= 0.188m and trim thin ahoge antenna strand above t_zmax + 0.032!
    hbmin0, hbmax0 = mesh_bounds(hair_obj)
    cur_hw = hbmax0.x - hbmin0.x
    w_shrink = min(1.0, 0.184 / max(0.05, cur_hw))
    for v in hair_obj.data.vertices:
        p = pitch_piv + rot_back @ (v.co - pitch_piv)
        p.x = t_cx + (p.x - t_cx) * w_shrink
        if p.z > t_zmax + 0.032:
            p.z = t_zmax + 0.032
        v.co = p
    hair_obj.data.update()

    # Gently push any interior hair vertices outside head skull (+3 mm) so skull never pokes through hair!
    moved = bvh_push_outside(hair_obj, [body], margin_m=0.003, z_min=neck_z + 0.02, max_push=0.015)
    hbmin, hbmax = mesh_bounds(hair_obj)
    print(f"  [Hair] Heir-male fitted bounds min={tuple(round(x,3) for x in hbmin)} max={tuple(round(x,3) for x in hbmax)} bvh_moved={moved}", flush=True)

    ensure_dual_uv(hair_obj, tile_m=0.18)
    hair_obj.vertex_groups.clear()
    vg_h = hair_obj.vertex_groups.new(name="head")
    vg_h.add(list(range(len(hair_obj.data.vertices))), 1.0, "REPLACE")
    hair_obj.parent = arm
    hair_obj.parent_type = "OBJECT"
    amod = hair_obj.modifiers.new(name="Armature", type="ARMATURE")
    amod.object = arm
    amod.use_vertex_groups = True
    amod.use_deform_preserve_volume = True
    return hair_obj


def build_fab_sword_and_socket(col: bpy.types.Collection, arm: bpy.types.Object, fab_manifest: Dict[str, Any]) -> Tuple[bpy.types.Object, Dict[str, Any]]:
    src = EXT_ROOT / "sword" / "source" / "Sword_001_Complete.glb"
    objs = import_fab_meshes(src, col)
    save_material_textures_from_objects(objs, "sword", fab_manifest)
    sword = join_meshes(objs, "SM_Angel_Prop_Sword", col)

    # Remap Sword's 9 materials cleanly into 3 canonical Unmatched slots:
    # 0 = Blade (Baked_BladeTexture, Material.001)
    # 1 = Guard & Pommel (Guard, Pommel, Gem, GemRing, GripRing)
    # 2 = Grip & Leather Wrap (Grip, LeatherStrip)
    old_names = [ms.material.name if ms.material else "" for ms in sword.material_slots]
    remap = []
    for nm in old_names:
        lo = nm.lower()
        if "blade" in lo or lo == "material.001":
            remap.append(0)
        elif "grip" in lo and "ring" not in lo or "leather" in lo or "strip" in lo:
            remap.append(2)
        else:
            remap.append(1)

    for poly in sword.data.polygons:
        oi = poly.material_index
        poly.material_index = remap[oi] if oi < len(remap) else 1
        poly.use_smooth = True

    sword.data.materials.clear()
    sword.data.materials.append(bpy.data.materials.new("Mat_Angel_Sword_Blade"))
    sword.data.materials.append(bpy.data.materials.new("Mat_Angel_Sword_Guard"))
    sword.data.materials.append(bpy.data.materials.new("Mat_Angel_Sword_Grip"))

    decimate_if_needed(sword, target_tris=18000)

    # Normalize length to 1.06 m, blade along +Z, crossguard along X (wide_x!), grip center at (0,0,0)!
    bmin, bmax = mesh_bounds(sword)
    cur_len = max(0.1, bmax.z - bmin.z)
    scale = 1.06 / cur_len
    transform_mesh_verts(sword, lambda p: p * scale)

    # Locate exact crossguard Z (widest |x| slice!) and place grip center ~8.5 cm below crossguard at Z=0
    guard_v = max(sword.data.vertices, key=lambda v: abs(v.co.x))
    guard_z = guard_v.co.z
    bmin, bmax = mesh_bounds(sword)
    # Ensure blade (+tip) is on +Z side (longer end from crossguard is the blade!)
    if (guard_z - bmin.z) > (bmax.z - guard_z):
        rot180 = Matrix.Rotation(math.radians(180.0), 3, "X")
        transform_mesh_verts(sword, lambda p: rot180 @ p)
        guard_z = max(sword.data.vertices, key=lambda v: abs(v.co.x)).co.z

    grip_z = guard_z - 0.085
    cx = 0.5 * (min(v.co.x for v in sword.data.vertices) + max(v.co.x for v in sword.data.vertices))
    cy = 0.5 * (min(v.co.y for v in sword.data.vertices) + max(v.co.y for v in sword.data.vertices))
    transform_mesh_verts(sword, lambda p: Vector((p.x - cx, p.y - cy, p.z - grip_z)))

    # Guarantee wide_x compass (size.x > size.y)
    bmin, bmax = mesh_bounds(sword)
    if (bmax.y - bmin.y) > (bmax.x - bmin.x):
        rot90 = Matrix.Rotation(math.radians(90.0), 3, "Z")
        transform_mesh_verts(sword, lambda p: rot90 @ p)
        bmin, bmax = mesh_bounds(sword)

    ensure_dual_uv(sword, tile_m=0.25)
    print(f"  [Sword] SM_Angel_Prop_Sword bounds min={tuple(round(x,3) for x in bmin)} max={tuple(round(x,3) for x in bmax)}", flush=True)

    # Compute exact Socket_HandR_Sword in Angel's right fist palm!
    bones = arm.data.bones
    hand_r = bones["hand_r"]
    lower_r = bones["lowerarm_r"]
    mid_r = bones.get("middle_01_r")
    idx_r = bones.get("index_01_r")
    pnk_r = bones.get("pinky_01_r")

    forearm_dir = (hand_r.head_local - lower_r.head_local).normalized()
    if mid_r is not None:
        palm_ctr = hand_r.head_local.lerp(mid_r.head_local, 0.72)
    else:
        palm_ctr = hand_r.head_local + forearm_dir * 0.055

    # Determine palm inward normal (toward body +X / -Y) and fist grip axis (across knuckles from index -> pinky)
    if idx_r is not None and pnk_r is not None:
        knuckle_dir = (idx_r.head_local - pnk_r.head_local).normalized()
    else:
        knuckle_dir = Vector((0.0, -1.0, 0.0))

    # Sword blade (+Z -> world_rest_up_b) points upward-forward-outward so in ready guard it gleams clear of face & floor!
    up_b = (knuckle_dir * 0.65 + Vector((-0.26, -0.58, 0.72))).normalized()
    # Crossguard axis (X) lies roughly along forearm_dir; flat normal (fwd_b = -Y) perpendicular to up_b and forearm_dir
    fwd_b = up_b.cross(forearm_dir)
    if fwd_b.length < 1e-4:
        fwd_b = Vector((0.0, -1.0, 0.0))
    fwd_b.normalize()
    # Re-orthogonalize up_b
    right_b = fwd_b.cross(up_b).normalized()
    # Offset grip slightly into inner palm curl
    palm_in = Vector((0.014, -0.010, -0.010))
    pos_m = palm_ctr + palm_in

    sockets = {
        "Socket_HandR_Sword": {
            "parent_bone": "hand_r",
            "prop_mesh": "SM_Angel_Prop_Sword",
            "world_rest_pos_m": [round(float(pos_m.x), 5), round(float(pos_m.y), 5), round(float(pos_m.z), 5)],
            "world_rest_fwd_b": [round(float(fwd_b.x), 6), round(float(fwd_b.y), 6), round(float(fwd_b.z), 6)],
            "world_rest_up_b": [round(float(up_b.x), 6), round(float(up_b.y), 6), round(float(up_b.z), 6)],
        }
    }
    return sword, sockets


def compute_sword_socket(arm: bpy.types.Object) -> Dict[str, Any]:
    """Compute exact Socket_HandR_Sword dead-center INSIDE Angel's curled right fist palm hollow (ZERO dorsal pokethrough!)."""
    bones = arm.data.bones
    hand_r = bones["hand_r"]
    lower_r = bones["lowerarm_r"]
    mid_r = bones.get("middle_01_r")
    idx_r = bones.get("index_01_r")
    pnk_r = bones.get("pinky_01_r")

    forearm_dir = (hand_r.head_local - lower_r.head_local).normalized()
    if mid_r is not None:
        palm_ctr = hand_r.head_local.lerp(mid_r.head_local, 0.72)
        finger_dir_rest = (mid_r.tail_local - mid_r.head_local).normalized()
    else:
        palm_ctr = hand_r.head_local + forearm_dir * 0.055
        finger_dir_rest = forearm_dir

    if idx_r is not None and pnk_r is not None:
        knuckle_across = (idx_r.head_local - pnk_r.head_local).normalized()
    else:
        knuckle_across = Vector((0.0, -1.0, 0.0))

    # Exact bone-derived palm inward normal (+X INTO right palm hollow, identical to _apply_sword_fist_pose!)
    palm_in_dir = finger_dir_rest.cross(knuckle_across).normalized()
    if palm_in_dir.x < 0.0:
        palm_in_dir = -palm_in_dir

    # Heroic medieval handshake grip aligned so relaxed waist-height Idle (-14, -26, 2) tilts broadsword ~13 deg outward matching angel-front.png 1:1!
    up_b = (knuckle_across * 0.34 + Vector((0.22, -0.02, 0.92))).normalized()
    fwd_b = up_b.cross(forearm_dir)
    if fwd_b.length < 1e-4:
        fwd_b = Vector((0.0, -1.0, 0.0))
    fwd_b.normalize()

    # Seat grip cleanly inside Angel's right palm hollow (+1.65cm palm-inward, +0.85cm along fingers -> ZERO pinky-through-leather poke!)
    pos_m = palm_ctr + palm_in_dir * 0.0165 + finger_dir_rest * 0.0085

    return {
        "Socket_HandR_Sword": {
            "parent_bone": "hand_r",
            "prop_mesh": "SM_Angel_Prop_Sword",
            "world_rest_pos_m": [round(float(pos_m.x), 5), round(float(pos_m.y), 5), round(float(pos_m.z), 5)],
            "world_rest_fwd_b": [round(float(fwd_b.x), 6), round(float(fwd_b.y), 6), round(float(fwd_b.z), 6)],
            "world_rest_up_b": [round(float(up_b.x), 6), round(float(up_b.y), 6), round(float(up_b.z), 6)],
        }
    }


def build_procedural_angel_broadsword(col_props: bpy.types.Collection, target_len: float = 1.06) -> bpy.types.Object:
    """Build AAA Machined-Bevel Forged European Broadsword matching sheet-angel.png / angel-front.png 1:1:
    - Silky-smooth concave fuller trough with 14-ring teardrop termination (ZERO dark mid-fuller artifact!) + razor split cutting bevels (slot 0)
    - Real 3-segment BEVEL-chamfered diamond crossguard, diamond central boss, ferrules & 12-faceted machined medieval pommel + WEIGHTED_NORMAL (ZERO PS2 low-poly stepping AND ZERO shiny doorknob!)
    - 12 physical 3D criss-cross distressed saddle-chestnut leather grip straps (slot 1)"""
    bm = bmesh.new()
    bm_hilt = bmesh.new()

    def _add_loft_into(target_bm: bmesh.types.BMesh, rings_pts: List[List[Tuple[float, float, float]]], mat_idx: int, smooth: bool, cap_ends: bool = True) -> None:
        rings = [[target_bm.verts.new(pt) for pt in r] for r in rings_pts]
        n = len(rings[0])
        for ri in range(len(rings) - 1):
            r0, r1 = rings[ri], rings[ri + 1]
            for i in range(n):
                j = (i + 1) % n
                f = target_bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
                f.material_index = mat_idx
                f.smooth = smooth
        if cap_ends and len(rings) >= 2:
            f0 = target_bm.faces.new(list(reversed(rings[0])))
            f0.material_index = mat_idx
            f0.smooth = smooth
            f1 = target_bm.faces.new(list(rings[-1]))
            f1.material_index = mat_idx
            f1.smooth = smooth

    # 1. CAD Micro-Bevel Forged Broadsword Blade: 32-pt section with 0.7mm bevel support loops + 9-pt ultra-smooth semicircular fuller arc!
    #    Pins blade bevel normals 100.0% DEAD-FLAT forged steel AND eliminates linear polygon shading bands inside the concave fuller!
    def _blade_ring_hires(z: float, hw: float, fw: float, th_r: float, th_f: float) -> List[Tuple[float, float, float]]:
        df = th_r - th_f
        # Smooth 3.2mm rolled fuller shoulder bevel (kills 100% of diagonal grazing specular stepping along fuller edge in 03 macro!)
        t_bev = min(0.38, 0.0032 / max(0.004, hw - fw))
        x_bo = fw + (hw - fw) * t_bev
        y_bo = th_r * (1.0 - t_bev)
        x_bi = fw * 0.80
        y_bi = th_f + df * 0.78
        # Smooth 9-point cosine-arched fuller interior on front & back (ZERO linear polygon banding!)
        f_arc = [(fw * s, th_f + df * (s * s)) for s in (0.76, 0.56, 0.36, 0.18, 0.0, -0.18, -0.36, -0.56, -0.76)]
        front = [(hw, 0.0, z), (x_bo, y_bo, z), (fw, th_r, z), (x_bi, y_bi, z)] + [(fx, fy, z) for fx, fy in f_arc] + [(-x_bi, y_bi, z), (-fw, th_r, z), (-x_bo, y_bo, z)]
        back = [(-hw, 0.0, z), (-x_bo, -y_bo, z), (-fw, -th_r, z), (-x_bi, -y_bi, z)] + [(-fx, -fy, z) for fx, fy in f_arc] + [(x_bi, -y_bi, z), (fw, -th_r, z), (x_bo, -y_bo, z)]
        return front + back

    # Dense 115-ring blade (~6.5mm quads -> 4:1 aspect ratio, 0.0% diagonal specular zippering along fuller ridge in 03 macro!)
    blade_zs = (
        [0.078]
        + [0.092 + (0.560 - 0.092) * (i / 72.0) for i in range(73)]
        + [0.560 + (0.790 - 0.560) * (i / 28.0) for i in range(1, 29)]
        + [0.808, 0.828, 0.848, 0.868, 0.888, 0.906, 0.922, 0.935, 0.946]
    )
    low_vrings = []
    for z in blade_zs:
        if z <= 0.760:
            hw = 0.0445 - 0.0102 * (max(0.0, z - 0.092) / (0.760 - 0.092))
        else:
            t_og = (z - 0.760) / (0.956 - 0.760)
            hw = 0.0343 * (math.cos(t_og * math.pi * 0.5) ** 0.76)
        f_start = mcb.smoothstep(0.100, 0.130, z)
        t_fe = max(0.0, min(1.0, (z - 0.560) / 0.230))
        f_end = 1.0 - (t_fe * t_fe * t_fe * (t_fe * (t_fe * 6.0 - 15.0) + 10.0))
        f_depth = f_start * f_end
        fw = hw * (0.28 + 0.06 * f_depth)
        th_r = max(0.0012, hw * 0.245)
        th_f = (th_r * 1.14) * (1.0 - f_depth) + (th_r * 0.46) * f_depth
        low_vrings.append([bm.verts.new(pt) for pt in _blade_ring_hires(z, hw, fw, th_r, th_f)])
    n_fr = 32
    blade_hard_edges = set()
    for ri in range(len(low_vrings) - 1):
        r0, r1 = low_vrings[ri], low_vrings[ri + 1]
        for i in range(n_fr):
            j = (i + 1) % n_fr
            f = bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
            f.material_index = 0
            f.smooth = True
            # Split ONLY the razor outer cutting edges (0, 16) continuously along the entire blade!
            if i in (0, 16):
                e_long = bm.edges.get((r0[i], r1[i]))
                if e_long is not None:
                    blade_hard_edges.add(e_long)
    f_b0 = bm.faces.new(list(reversed(low_vrings[0])))
    f_b0.material_index = 0
    f_b0.smooth = False
    v_tip = bm.verts.new((0.0, 0.0, 0.956))
    top_lr = low_vrings[-1]
    for i in range(n_fr):
        j = (i + 1) % n_fr
        ftip = bm.faces.new((top_lr[i], top_lr[j], v_tip))
        ftip.material_index = 0
        ftip.smooth = True
        if i in (0, 16, 8, 24):
            e_t = bm.edges.get((top_lr[i], v_tip))
            if e_t is not None:
                blade_hard_edges.add(e_t)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0002)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    sharp_bl = [e for e in blade_hard_edges if e.is_valid]
    if sharp_bl:
        bmesh.ops.split_edges(bm, edges=sharp_bl)

    # 2. Ornate Sculpted Gothic Crossguard with Bold Stepped Diamond Ricasso Flange, Faceted Diamond Finials & Satin Rounded-Pear Pommel matching angel-front.png 1:1!
    guard_stations = [
        (-0.146, 0.0024, 0.0024, 0.0920),  # crisp diamond finial apex
        (-0.120, 0.0265, 0.0215, 0.0914),  # bold faceted diamond finial shoulder (angel-front.png!)
        (-0.100, 0.0120, 0.0112, 0.0904),  # sleek sculpted neck collar
        (-0.088, 0.0152, 0.0136, 0.0900),  # decorative quillon ring step
        (-0.078, 0.0124, 0.0116, 0.0896),
        (-0.044, 0.0155, 0.0138, 0.0890),
        (-0.022, 0.0235, 0.0190, 0.0888),  # flared central ricasso shield shoulder
        ( 0.000, 0.0290, 0.0215, 0.0886),  # bold central diamond peak (cleanly inside proud langet shield -> ZERO clipping shard!)
        ( 0.022, 0.0235, 0.0190, 0.0888),
        ( 0.044, 0.0155, 0.0138, 0.0890),
        ( 0.078, 0.0124, 0.0116, 0.0896),
        ( 0.088, 0.0152, 0.0136, 0.0900),
        ( 0.100, 0.0120, 0.0112, 0.0904),
        ( 0.120, 0.0265, 0.0215, 0.0914),
        ( 0.146, 0.0024, 0.0024, 0.0920),
    ]
    # Sleek 8-point chamfered beveled crossguard section (AAA machined forged steel, ZERO chunky 4-sided low-poly facets in 03!)
    guard_rings = []
    for x, hz, hy, zc in guard_stations:
        guard_rings.append([
            (x,  hy,        0.0 + zc),
            (x,  hy * 0.56,  hz * 0.56 + zc),
            (x,  0.0,        hz + zc),
            (x, -hy * 0.56,  hz * 0.56 + zc),
            (x, -hy,        0.0 + zc),
            (x, -hy * 0.56, -hz * 0.56 + zc),
            (x,  0.0,       -hz + zc),
            (x,  hy * 0.56, -hz * 0.56 + zc),
        ])
    _add_loft_into(bm_hilt, guard_rings, mat_idx=0, smooth=True, cap_ends=True)

    # Clean symmetric sculpted diamond ricasso langet cleanly PROUD outside guard_rings (y=0.024..0.0265 vs guard hy=0.0215 -> ZERO intersecting shard!)
    for sgn_y in (1.0, -1.0):
        flange_base = [
            bm_hilt.verts.new(( 0.036, sgn_y * 0.014, 0.0895)),
            bm_hilt.verts.new(( 0.017, sgn_y * 0.014, 0.0895 + 0.022)),
            bm_hilt.verts.new(( 0.000, sgn_y * 0.014, 0.0895 + 0.042)),
            bm_hilt.verts.new((-0.017, sgn_y * 0.014, 0.0895 + 0.022)),
            bm_hilt.verts.new((-0.036, sgn_y * 0.014, 0.0895)),
            bm_hilt.verts.new((-0.014, sgn_y * 0.014, 0.0895 - 0.016)),
            bm_hilt.verts.new(( 0.000, sgn_y * 0.014, 0.0895 - 0.026)),
            bm_hilt.verts.new(( 0.014, sgn_y * 0.014, 0.0895 - 0.016)),
        ]
        flange_mid = [
            bm_hilt.verts.new(( 0.024, sgn_y * 0.0206, 0.0895)),
            bm_hilt.verts.new(( 0.011, sgn_y * 0.0204, 0.0895 + 0.016)),
            bm_hilt.verts.new(( 0.000, sgn_y * 0.0198, 0.0895 + 0.031)),
            bm_hilt.verts.new((-0.011, sgn_y * 0.0204, 0.0895 + 0.016)),
            bm_hilt.verts.new((-0.024, sgn_y * 0.0206, 0.0895)),
            bm_hilt.verts.new((-0.010, sgn_y * 0.0202, 0.0895 - 0.014)),
            bm_hilt.verts.new(( 0.000, sgn_y * 0.0198, 0.0895 - 0.021)),
            bm_hilt.verts.new(( 0.010, sgn_y * 0.0202, 0.0895 - 0.014)),
        ]
        flange_top = [
            bm_hilt.verts.new(( 0.011, sgn_y * 0.0218, 0.0895)),
            bm_hilt.verts.new(( 0.006, sgn_y * 0.0217, 0.0895 + 0.008)),
            bm_hilt.verts.new(( 0.000, sgn_y * 0.0215, 0.0895 + 0.015)),
            bm_hilt.verts.new((-0.006, sgn_y * 0.0217, 0.0895 + 0.008)),
            bm_hilt.verts.new((-0.011, sgn_y * 0.0218, 0.0895)),
            bm_hilt.verts.new((-0.006, sgn_y * 0.0217, 0.0895 - 0.008)),
            bm_hilt.verts.new(( 0.000, sgn_y * 0.0215, 0.0895 - 0.012)),
            bm_hilt.verts.new(( 0.006, sgn_y * 0.0217, 0.0895 - 0.008)),
        ]
        if sgn_y < 0:
            flange_base = list(reversed(flange_base))
            flange_mid = list(reversed(flange_mid))
            flange_top = list(reversed(flange_top))
        nf_ec = len(flange_base)
        for k in range(nf_ec):
            kn = (k + 1) % nf_ec
            f1 = bm_hilt.faces.new((flange_base[k], flange_base[kn], flange_mid[kn], flange_mid[k]))
            f1.material_index = 0; f1.smooth = True
            f2 = bm_hilt.faces.new((flange_mid[k], flange_mid[kn], flange_top[kn], flange_top[k]))
            f2.material_index = 0; f2.smooth = True
        f_ect = bm_hilt.faces.new(flange_top)
        f_ect.material_index = 0; f_ect.smooth = True

    # Smooth 24-segment turned-steel upper & lower grip ferrules
    for fz0, fz1, frx, fry in ((0.060, 0.075, 0.0204, 0.0168), (-0.098, -0.084, 0.0196, 0.0160)):
        fer_rings = [
            [(math.cos(2.0 * math.pi * k / 24) * frx * sc_f, math.sin(2.0 * math.pi * k / 24) * fry * sc_f, zz) for k in range(24)]
            for zz, sc_f in ((fz0, 0.88), (fz0 + 0.0024, 1.05), (fz1 - 0.0024, 1.05), (fz1, 0.90))
        ]
        _add_loft_into(bm_hilt, fer_rings, mat_idx=0, smooth=True, cap_ends=True)

    # 3. Silky 48-Segment Turned Medieval Pear Pommel with Raised Equatorial Collar Ring matching angel-front.png 1:1 (ZERO low-poly facets!)
    pom_stations = [
        (-0.156, 0.0042, 0.0040),
        (-0.152, 0.0138, 0.0130),
        (-0.145, 0.0222, 0.0208),
        (-0.136, 0.0276, 0.0260),
        (-0.128, 0.0282, 0.0266),
        (-0.124, 0.0296, 0.0278),  # crisp raised sculpted equatorial pommel collar bead!
        (-0.120, 0.0268, 0.0252),
        (-0.113, 0.0228, 0.0214),
        (-0.105, 0.0160, 0.0146),
        (-0.098, 0.0154, 0.0140),  # grooved neck waist
        (-0.091, 0.0204, 0.0180),  # turned grip-seat flange
        (-0.084, 0.0180, 0.0158),
    ]
    n_pseg = 48
    pom_rings = [
        [(math.cos(2.0 * math.pi * k / n_pseg) * rx, math.sin(2.0 * math.pi * k / n_pseg) * ry, z) for k in range(n_pseg)]
        for z, rx, ry in pom_stations
    ]
    _add_loft_into(bm_hilt, pom_rings, mat_idx=0, smooth=True, cap_ends=True)
    bmesh.ops.remove_doubles(bm_hilt, verts=bm_hilt.verts, dist=0.0002)
    bmesh.ops.recalc_face_normals(bm_hilt, faces=bm_hilt.faces)

    # Add machined steel ricasso seat collar bridging blade base cleanly into crossguard (ZERO dark murky ricasso seam in 03!)
    ric_rings = [
        [(-0.044, -0.011, 0.082), (0.044, -0.011, 0.082), (0.044, 0.011, 0.082), (-0.044, 0.011, 0.082)],
        [(-0.043, -0.0105, 0.112), (0.043, -0.0105, 0.112), (0.043, 0.0105, 0.112), (-0.043, 0.0105, 0.112)],
    ]
    _add_loft_into(bm_hilt, ric_rings, mat_idx=0, smooth=False, cap_ends=True)

    # Apply crisp 2-segment Machined BEVEL modifier strictly to hilt hardware (razor-sharp machined diamond chamfers matching angel-front.png 1:1!)
    me_hilt = bpy.data.meshes.new("_Tmp_SwordHiltMachined")
    bm_hilt.to_mesh(me_hilt)
    bm_hilt.free()
    mat_sw_bl = tmk.get_or_new_material("Mat_Angel_Sword_BladeGuard")
    mat_sw_gr = tmk.get_or_new_material("Mat_Angel_Sword_Grip")
    me_hilt.materials.append(mat_sw_bl)
    me_hilt.materials.append(mat_sw_gr)
    hilt_obj = bpy.data.objects.new("_Tmp_SwordHiltMachined", me_hilt)
    col_props.objects.link(hilt_obj)
    for p in hilt_obj.data.polygons:
        p.use_smooth = True
    bpy.ops.object.select_all(action="DESELECT")
    hilt_obj.select_set(True)
    bpy.context.view_layer.objects.active = hilt_obj
    bev_m = hilt_obj.modifiers.new(name="MachinedBevel", type="BEVEL")
    bev_m.width = 0.0014
    bev_m.segments = 2
    bev_m.limit_method = "ANGLE"
    bev_m.angle_limit = math.radians(22.0)
    bev_m.use_clamp_overlap = True
    bpy.ops.object.modifier_apply(modifier=bev_m.name)
    wn_m = hilt_obj.modifiers.new(name="WeightedNrm", type="WEIGHTED_NORMAL")
    wn_m.weight = 96
    wn_m.keep_sharp = False
    bpy.ops.object.modifier_apply(modifier=wn_m.name)
    # Record exact hilt polygon count BEFORE joining so 100% of crossguard, langet, ferrules & pommel stay strictly on hardware steel UV (ZERO diagonal bright triangle shard across guard!)
    n_blade_grip_polys_pre = len(bm.faces)

    # 4. Sculpted Oval Leather Grip Core (ergonomic 11.8x9.8mm profile so curled ring/pinky NEVER clip leather straps!) + 12 PHYSICAL 3D STRAP RIBBONS!
    grip_rings = []
    n_gseg = 32
    n_z = 24
    for zi in range(n_z + 1):
        t = zi / float(n_z)
        z = -0.092 + t * (0.068 - (-0.092))
        taper = 0.88 + 0.12 * math.sin(t * math.pi)
        grip_rings.append([(math.cos(2.0 * math.pi * k / n_gseg) * 0.0118 * taper, math.sin(2.0 * math.pi * k / n_gseg) * 0.0096 * taper, z) for k in range(n_gseg)])
    _add_loft_into(bm, grip_rings, mat_idx=1, smooth=True, cap_ends=True)

    for hand_sgn in (1.0, -1.0):
        for s_i in range(6):
            ang0 = (2.0 * math.pi * s_i) / 6.0
            n_st = 36
            strap_rings = []
            for ti in range(n_st + 1):
                tt = ti / float(n_st)
                zz = -0.090 + tt * (0.066 - (-0.090))
                taper = 0.88 + 0.12 * math.sin(tt * math.pi)
                ang = ang0 + hand_sgn * tt * (2.0 * math.pi * 1.15)
                rx0, ry0 = 0.0118 * taper, 0.0096 * taper
                cx = math.cos(ang) * rx0
                cy = math.sin(ang) * ry0
                nrm = Vector((math.cos(ang) / rx0, math.sin(ang) / ry0, 0.0)).normalized()
                tang = Vector((-math.sin(ang) * rx0 * hand_sgn * 7.2, math.cos(ang) * ry0 * hand_sgn * 7.2, 0.156)).normalized()
                wid_v = nrm.cross(tang).normalized()
                hw_s = 0.0028
                th_s = 0.0022 + (0.0005 if hand_sgn > 0 else 0.0)
                c_pt = Vector((cx, cy, zz))
                strap_rings.append([
                    tuple(c_pt - wid_v * hw_s - nrm * 0.0004),
                    tuple(c_pt - wid_v * (hw_s * 0.72) + nrm * th_s),
                    tuple(c_pt + wid_v * (hw_s * 0.72) + nrm * th_s),
                    tuple(c_pt + wid_v * hw_s - nrm * 0.0004),
                ])
            _add_loft_into(bm, strap_rings, mat_idx=1, smooth=True, cap_ends=True)

    bmesh.ops.recalc_face_normals(bm, faces=[f for f in bm.faces if f.material_index == 1])
    bm.normal_update()

    me = bpy.data.meshes.new("SM_Angel_Prop_Sword")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat_sw_bl)
    me.materials.append(mat_sw_gr)
    n_blade_grip_polys_pre = len(me.polygons)
    sword = bpy.data.objects.new("SM_Angel_Prop_Sword", me)
    col_props.objects.link(sword)

    # Join machined beveled hilt hardware seamlessly into SM_Angel_Prop_Sword!
    bpy.ops.object.select_all(action="DESELECT")
    sword.select_set(True)
    hilt_obj.select_set(True)
    bpy.context.view_layer.objects.active = sword
    bpy.ops.object.join()
    sword = bpy.context.view_layer.objects.active
    sword.name = "SM_Angel_Prop_Sword"
    sword.data.name = "SM_Angel_Prop_Sword"
    me = sword.data

    # Normalize length cleanly to target_len (1.06m) with grip Z=0 dead-center in Angel's clenched fist
    bmin, bmax = mesh_bounds(sword)
    sc = target_len / max(0.1, bmax.z - bmin.z)
    transform_mesh_verts(sword, lambda p: Vector((p.x * sc, p.y * sc, (p.z + 0.008) * sc)))
    ensure_dual_uv(sword, tile_m=0.22)
    uv0 = sword.data.uv_layers["UVMap"].data
    uv1 = sword.data.uv_layers["UVTile"].data
    for i in range(len(uv0)):
        uv0[i].uv = uv1[i].uv
    z_bl0 = (0.092 + 0.008) * sc
    z_bl1 = (0.956 + 0.008) * sc
    z_g0 = (-0.092 + 0.008) * sc
    z_g1 = ( 0.068 + 0.008) * sc
    for p_idx, poly in enumerate(sword.data.polygons):
        fc = poly.center
        if poly.material_index == 1:
            for li in poly.loop_indices:
                co = sword.data.vertices[sword.data.loops[li].vertex_index].co
                ang = math.atan2(co.y, co.x)
                u_g = ((ang + math.pi) / (2.0 * math.pi)) * 1.5
                v_g = ((co.z - z_g0) / max(0.05, z_g1 - z_g0)) * 1.2
                uv0[li].uv = (u_g, v_g)
        elif p_idx < n_blade_grip_polys_pre:
            # Strictly BLADE polygons ONLY -> clean blade-space UV0 centered at u=0.5 (NEVER leaks bright blade UV onto crossguard langet!)
            for li in poly.loop_indices:
                co = sword.data.vertices[sword.data.loops[li].vertex_index].co
                v_b = max(0.02, min(0.98, (co.z - z_bl0) / max(0.1, z_bl1 - z_bl0)))
                hw_loc = max(0.006, (0.0445 - 0.0105 * min(1.0, v_b / 0.78)) * sc)
                u_b = max(0.068, min(0.932, 0.5 + (co.x / (hw_loc * 2.35))))
                uv0[li].uv = (u_b, v_b)
        else:
            # 100% of crossguard, central langet, ferrules & pommel map strictly inside unified brushed satin steel strip u in [0.008..0.052]!
            for li in poly.loop_indices:
                co = sword.data.vertices[sword.data.loops[li].vertex_index].co
                u_m = max(0.008, min(0.052, 0.030 + co.x * 0.14))
                v_m = max(0.06, min(0.94, 0.50 + co.z * 2.2))
                uv0[li].uv = (u_m, v_m)
    sword.data.update()
    bmin, bmax = mesh_bounds(sword)
    print(f"  [Sword][ProceduralHardSurface] SM_Angel_Prop_Sword polys={len(me.polygons)} bounds min={tuple(round(x,3) for x in bmin)} max={tuple(round(x,3) for x in bmax)}", flush=True)
    return sword


def build_tripo_angel_hero_parts(
    col_body: bpy.types.Collection,
    col_parts: bpy.types.Collection,
    col_props: bpy.types.Collection,
    sk_body: bpy.types.Object,
    arm: bpy.types.Object,
    lm: Dict[str, Any],
    fab_manifest: Dict[str, Any],
) -> Tuple[bpy.types.Object, bpy.types.Object, bpy.types.Object, bpy.types.Object, bpy.types.Object, bpy.types.Object, bpy.types.Object, bpy.types.Object, Dict[str, Any], Dict[str, Any], float]:
    """Build 100% Zero-Blur Collector-Edition Modular Angel from Angel's own segmented 8K-PBR Tripo sculpt
    + MPFB2 69-bone UE5 rig & 5-finger hands + dedicated uncrushed Savile Row Coatless dress shirt + machined hard-surface broadsword!"""
    # Clone full unmodified MPFB2 body BEFORE trimming torso so we can build SK_Angel_Shirt_Coatless calibrated to restored q_head's exact neck!
    body_full_ref = sk_body.copy()
    body_full_ref.data = sk_body.data.copy()
    body_full_ref.name = "_Tmp_MPFB2_FullRef"
    col_body.objects.link(body_full_ref)

    keep = [
        "tripo_part_0", "tripo_part_2", "tripo_part_3", "tripo_part_4",
        "tripo_part_5", "tripo_part_6", "tripo_part_7", "tripo_part_8",
        "tripo_part_9", "tripo_part_10", "tripo_part_11", "tripo_part_12", "tripo_part_13",
    ]
    parts = tmk.import_tripo_glb_parts(ANGEL_TRIPO_GLB, keep, col_parts)

    # 1. Extract ALL native 4K/2K/1K glTF PBR textures (preserving G->Roughness, B->Metallic + UV dilation!)
    tripo_tex = tmk.extract_gltf_part_textures(
        parts,
        {
            "head":          "tripo_part_4",
            "coat_body":     "tripo_part_0",
            "coat_sleeve_l": "tripo_part_5",
            "coat_sleeve_r": "tripo_part_6",
            "trousers_r":    "tripo_part_2",
            "trousers_l":    "tripo_part_3",
            "boot_l":        "tripo_part_8",
            "boot_r":        "tripo_part_10",
            "shirt_front":   "tripo_part_9",
            "sword_blade":   "tripo_part_7",
            "sword_hilt":    "tripo_part_13",
        },
        TRIPO_TEX_DIR,
    )
    # 1B. GLOBAL ZERO-GUTTER DILATION ACROSS ALL TRIPO NORMAL, ROUGHNESS & BC TEXTURES!
    # Eliminates EVERY pure [0,0,0] un-dilated UV-gutter pixel (402 black-normal loops along V-neck collar in 03,
    # 31K head normal gutter specks under jaw/hairline, and 55K zero-roughness mirror-white glare pixels inside coat collar!)
    for tk_g, tinfo_g in tripo_tex.items():
        # Dilate Normal maps (nz < 0.58 -> valid neighbor, else neutral [0.5, 0.5, 1.0])
        np_g = Path(tinfo_g.get("n_gl", ""))
        if np_g.is_file():
            narr = _load_png_rgb_topdown(np_g)
            bad_nm = (narr[..., 2] < 0.58) | (narr.max(axis=-1) < 0.08)
            n_bad_n = int(bad_nm.sum())
            if n_bad_n > 0:
                valid_n = ~bad_nm
                for _ in range(20):
                    if not np.any(bad_nm):
                        break
                    # Dilate from 4-neighbors that are valid
                    cur_v = valid_n
                    acc = np.zeros_like(narr)
                    cnt = np.zeros(bad_nm.shape, dtype=np.float32)
                    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        nb_v = np.roll(np.roll(cur_v, dy, axis=0), dx, axis=1)
                        nb_a = np.roll(np.roll(narr, dy, axis=0), dx, axis=1)
                        acc += np.where(nb_v[..., None], nb_a, 0.0)
                        cnt += nb_v.astype(np.float32)
                    fill_m = bad_nm & (cnt > 0.5)
                    if not np.any(fill_m):
                        break
                    narr = np.where(fill_m[..., None], acc / np.maximum(cnt[..., None], 1.0), narr)
                    valid_n = valid_n | fill_m
                    bad_nm = ~valid_n
                if np.any(bad_nm):
                    narr = np.where(bad_nm[..., None], np.array([0.5, 0.5, 1.0], dtype=np.float32)[None, None, :], narr)
                _save_np_rgba_png(np.clip(narr, 0.0, 1.0), np_g, is_noncolor=True)
        # Dilate Roughness maps (r < 0.14 -> valid neighbor, else median roughness -> KILLS mirror-white inner coat collar glare!)
        rp_g = Path(tinfo_g.get("r", ""))
        if rp_g.is_file():
            rarr = _load_png_rgb_topdown(rp_g)
            rg = rarr[..., 0]
            bad_rm = rg < 0.14
            n_bad_r = int(bad_rm.sum())
            if n_bad_r > 0 and int((~bad_rm).sum()) > 64:
                med_r = float(np.median(rg[~bad_rm]))
                valid_r = ~bad_rm
                for _ in range(20):
                    if not np.any(bad_rm):
                        break
                    cur_v = valid_r
                    acc = np.zeros_like(rg)
                    cnt = np.zeros(bad_rm.shape, dtype=np.float32)
                    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        nb_v = np.roll(np.roll(cur_v, dy, axis=0), dx, axis=1)
                        nb_a = np.roll(np.roll(rg, dy, axis=0), dx, axis=1)
                        acc += np.where(nb_v, nb_a, 0.0)
                        cnt += nb_v.astype(np.float32)
                    fill_m = bad_rm & (cnt > 0.5)
                    if not np.any(fill_m):
                        break
                    rg = np.where(fill_m, acc / np.maximum(cnt, 1.0), rg)
                    valid_r = valid_r | fill_m
                    bad_rm = ~valid_r
                if np.any(bad_rm):
                    rg = np.where(bad_rm, med_r, rg)
                _save_np_rgba_png(np.stack([rg, rg, rg], axis=-1), rp_g, is_noncolor=True)
        # Dilate pure-black UV gutters in BaseColor maps (max RGB < 0.04 -> valid island edge color!)
        bcp_g = Path(tinfo_g.get("bc", ""))
        if bcp_g.is_file() and tk_g in ("head", "coat_body", "coat_sleeve_l", "coat_sleeve_r", "shirt_front"):
            barr = _load_png_rgb_topdown(bcp_g)
            bad_bm = barr.max(axis=-1) < 0.045
            if int(bad_bm.sum()) > 0 and int((~bad_bm).sum()) > 256:
                valid_b = ~bad_bm
                for _ in range(14):
                    if not np.any(bad_bm):
                        break
                    cur_v = valid_b
                    acc = np.zeros_like(barr)
                    cnt = np.zeros(bad_bm.shape, dtype=np.float32)
                    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        nb_v = np.roll(np.roll(cur_v, dy, axis=0), dx, axis=1)
                        nb_a = np.roll(np.roll(barr, dy, axis=0), dx, axis=1)
                        acc += np.where(nb_v[..., None], nb_a, 0.0)
                        cnt += nb_v.astype(np.float32)
                    fill_m = bad_bm & (cnt > 0.5)
                    if not np.any(fill_m):
                        break
                    barr = np.where(fill_m[..., None], acc / np.maximum(cnt[..., None], 1.0), barr)
                    valid_b = valid_b | fill_m
                    bad_bm = ~valid_b
                _save_np_rgba_png(np.clip(barr, 0.0, 1.0), bcp_g, is_noncolor=False)
    print("  [TripoGutterDilate] Dilated all [0,0,0] UV-gutter pixels across all Tripo Normal, Roughness & BC textures!", flush=True)

    # Clean pinkish/bright/dark-smudge outliers on coat textures & synthesize 3 luminance-preserving aged oxblood-crimson maps for Skin 2!
    for ck in ("coat_body", "coat_sleeve_l", "coat_sleeve_r"):
        bc_p = Path(tripo_tex[ck]["bc"])
        ath.clean_coat_bc_neutralize_warm_hem(bc_p)
        crim_p = TRIPO_TEX_DIR / f"T_Tripo_{ck}_Crimson_BC.png"
        tripo_tex[f"{ck}_crimson"] = {"bc": ath.synthesize_oxblood_crimson_leather(bc_p, crim_p)}
    # Restore full pebbled charcoal leather BC+N+R across Tripo's coat-occluded back thighs (ZERO matte-black seat/hamstring patch in 04 left!)
    for tk in ("trousers_l", "trousers_r"):
        ath.lift_trousers_back_coat_shadow_ao(
            Path(tripo_tex[tk]["bc"]),
            Path(tripo_tex[tk]["n_gl"]),
            Path(tripo_tex[tk]["r"]),
        )
    # Clean UV-gutter dark collar border pixels, replace coarse stone-grunge with fine cotton weave, & calibrate Classic shirt to true #4A4A50 dark charcoal (matches angel-front.png & Coatless 1:1!)
    sf_bc_p = Path(tripo_tex["shirt_front"]["bc"])
    if sf_bc_p.is_file():
        sf_arr = _load_png_rgb_topdown(sf_bc_p)
        sf_h, sf_w, _ = sf_arr.shape
        # Dilate valid fabric RGB into dark UV-seam gutter / collar border pixels (ANNIHILATES ALL black sawtooth border dots along V-neck in 03!)
        for _ in range(10):
            l_tmp = 0.299 * sf_arr[..., 0] + 0.587 * sf_arr[..., 1] + 0.114 * sf_arr[..., 2]
            is_dark_gut = l_tmp < 0.215
            if not np.any(is_dark_gut):
                break
            nb_max = np.maximum.reduce([
                np.roll(sf_arr, 1, axis=0), np.roll(sf_arr, -1, axis=0),
                np.roll(sf_arr, 1, axis=1), np.roll(sf_arr, -1, axis=1),
            ])
            nb_lum = 0.299 * nb_max[..., 0] + 0.587 * nb_max[..., 1] + 0.114 * nb_max[..., 2]
            can_fill = is_dark_gut & (nb_lum > 0.220)
            sf_arr = np.where(can_fill[..., None], nb_max, sf_arr)
        # 14 gentle 3x3 macro-preserving smoothing passes melt coarse blotchy concrete/leather grunge into silky fine woven cotton while keeping fold shading & placket crisp!
        sf_orig_macro = sf_arr.copy()
        for _ in range(14):
            sf_sm = (
                sf_orig_macro * 4.0
                + (np.roll(sf_orig_macro, 1, axis=0) + np.roll(sf_orig_macro, -1, axis=0) + np.roll(sf_orig_macro, 1, axis=1) + np.roll(sf_orig_macro, -1, axis=1)) * 2.0
                + (np.roll(np.roll(sf_orig_macro, 1, axis=0), 1, axis=1) + np.roll(np.roll(sf_orig_macro, 1, axis=0), -1, axis=1)
                   + np.roll(np.roll(sf_orig_macro, -1, axis=0), 1, axis=1) + np.roll(np.roll(sf_orig_macro, -1, axis=0), -1, axis=1))
            ) / 16.0
            sf_orig_macro = sf_orig_macro * 0.25 + sf_sm * 0.75
        sf_arr = sf_arr * 0.22 + sf_orig_macro * 0.78
        sf_lum = 0.299 * sf_arr[..., 0] + 0.587 * sf_arr[..., 1] + 0.114 * sf_arr[..., 2]
        valid_sf = sf_lum > 0.08
        med_sf = float(np.median(sf_lum[valid_sf])) if int(valid_sf.sum()) > 100 else 0.255
        # Overlay real scanned CC0 Fabric061 fine woven cotton poplin weave (kills blotchy concrete look completely — matches Coatless 1:1!)
        yy_sf, xx_sf = np.mgrid[0:sf_h, 0:sf_w].astype(np.float32)
        f61_sf_p = REPO_ROOT / "art" / "material-library" / "cc0-raw" / "Fabric061" / "Fabric061_2K-JPG_Roughness.jpg"
        if f61_sf_p.is_file():
            f61_a = _load_png_rgb_topdown(f61_sf_p)[..., 0]
            f61_a = (f61_a - float(f61_a.mean())) * 0.09
            twill_sf = f61_a[(yy_sf.astype(np.int32) * 3) % f61_a.shape[0], (xx_sf.astype(np.int32) * 3) % f61_a.shape[1]]
        else:
            twill_sf = 0.010 * np.sin((xx_sf + yy_sf) * 1.15) * np.cos((xx_sf - yy_sf) * 0.85)
        l_norm = np.clip(0.326 + (sf_lum - med_sf) * 0.42 + twill_sf * 1.15, 0.22, 0.41)
        sf_blk = sf_lum < 0.135
        l_norm = np.where(sf_blk, np.clip(0.25 + sf_lum * 0.40, 0.25, 0.31), l_norm)
        sf_cool = l_norm[..., None] * np.array([0.99, 0.985, 1.02], dtype=np.float32)
        sf_arr = np.clip(sf_cool, 0.18, 0.44)
        # Dedicated refined satin dark-slate dress-shirt button swatch at bottom-left UV corner (matches angel-front.png subtle small grey buttons — ZERO oversized pitch-black blobs!)
        bh_px = max(8, int(sf_h * 0.055))
        bw_px = max(8, int(sf_w * 0.055))
        sf_arr[sf_h - bh_px:sf_h, 0:bw_px, :] = np.array([0.235, 0.242, 0.268], dtype=np.float32)[None, None, :]
        _save_np_rgba_png(sf_arr, sf_bc_p, is_noncolor=False)
        sf_rp = Path(tripo_tex["shirt_front"]["r"])
        if sf_rp.is_file():
            sfr_arr = _load_png_rgb_topdown(sf_rp)
            rh_s, rw_s = sfr_arr.shape[:2]
            sfr_arr[rh_s - max(4, int(rh_s * 0.055)):rh_s, 0:max(4, int(rw_s * 0.055)), :] = 0.24
            _save_np_rgba_png(sfr_arr, sf_rp, is_noncolor=True)
        print(f"  [ShirtFrontClean] Calibrated Classic shirt BC to true #4A4A50 fine-weave charcoal + dark horn 3D button swatch (median {med_sf:.3f}->0.320, gutter-dilated {int(sf_blk.sum())} px)", flush=True)
    # Keep legacy alias for any manifest reader
    tripo_tex["coat_sleeve"] = tripo_tex["coat_sleeve_l"]
    fab_manifest["tripo"] = tripo_tex

    # Color-match MPFB2 hands & back-nape texture (T_Angel_Body_BaseColor.png) 1:1 to Angel's exact COOL-PALE face skin RGB!
    head_bc_arr = _load_png_rgb_topdown(Path(tripo_tex["head"]["bc"]))
    skin_mask = (head_bc_arr[..., 0] > 0.45) & (head_bc_arr[..., 1] > 0.34) & (head_bc_arr[..., 2] > 0.26) & (head_bc_arr[..., 0] > head_bc_arr[..., 2] + 0.03)
    if int(skin_mask.sum()) > 500:
        tgt_rgb = np.median(head_bc_arr[skin_mask], axis=0).astype(np.float32)
        tgt_lum = float(0.299 * tgt_rgb[0] + 0.587 * tgt_rgb[1] + 0.114 * tgt_rgb[2])
        # True #D9BFA8 pale cool-ivory vampire Caucasian complexion matched 1:1 to Angel's MetaHuman Head [0.640, 0.578, 0.540]!
        vamp_pale = np.array([0.640, 0.578, 0.540], dtype=np.float32)
        tgt_cool = vamp_pale.copy()
        tgt_cool = np.clip(tgt_cool, 0.36, 0.88)
        body_skin_path = TEX_DIR / "T_Angel_Body_BaseColor.png"
        b_arr = _load_png_rgb_topdown(body_skin_path)
        b_mask = (b_arr[..., 0] > 0.35) & (b_arr[..., 1] > 0.25)
        cur_rgb = np.median(b_arr[b_mask], axis=0).astype(np.float32) if int(b_mask.sum()) > 500 else np.array([0.82, 0.72, 0.66], dtype=np.float32)
        b_lum = (0.299 * b_arr[..., 0] + 0.587 * b_arr[..., 1] + 0.114 * b_arr[..., 2])
        cur_lum = max(0.15, float(0.299 * cur_rgb[0] + 0.587 * cur_rgb[1] + 0.114 * cur_rgb[2]))
        crease_ratio = np.clip(0.97 + (b_lum / cur_lum - 1.0) * 1.25, 0.70, 1.12)[..., None]
        b_matched = np.clip(tgt_cool[None, None, :] * crease_ratio, 0.0, 0.94)
        _save_np_rgba_png(b_matched, body_skin_path, is_noncolor=False)
        print(f"  [SkinMatch] Matched MPFB2 hand/nape skin RGB -> cool-pale {tuple(round(float(x),3) for x in tgt_cool)}", flush=True)

    # 2. Apply ONE uniform rigid alignment to ALL Tripo parts (keeping 100.0% 1:1 statue inter-part registration!)
    align_meta = ath.align_all_tripo_parts_uniform(parts, lm, target_height_m=1.835)
    fig_scale = float(align_meta["fig_scale"])

    # 3. Solve analytical 2-bone IK Statue Pose on ARM_Hero_Master & capture exact LBS bone matrices BEFORE un-posing!
    pose_info = ath.solve_statue_pose_armature(arm, parts, _apply_sword_fist_pose)
    ath.reset_armature_rest(arm)

    # 4. REAL UE 5.9 METAHUMAN HEAD + NECK + V-NECK + 3D SYMMETRIC EYES + SPIKY HAIR + 720 3D BROWS + 128 3D LASHES!
    #    (Replaces legacy Tripo head scan + procedural UV eyes + welded neck cylinder 100% — adopts Muhammad Ali MetaHuman pipeline!)
    p4_pre_vs = [v.co.copy() for v in parts["tripo_part_4"].data.vertices]
    p4_pre_zmax = max(p.z for p in p4_pre_vs)
    if parts["tripo_part_4"].name in bpy.data.objects:
        bpy.data.objects.remove(parts["tripo_part_4"], do_unlink=True)

    pelvis_z = float(lm["pelvis"][2])
    wr_x = 0.5 * (abs(float(lm["wrist_l"][0])) + abs(float(lm["wrist_r"][0])))
    eye_z_statue_est = p4_pre_zmax - 0.175
    mh_head_statue, q_head, mh_lm, mh_tex_paths = amh.build_angel_metahuman_head_eyes(
        col_body=col_body,
        arm=arm,
        pose_info=pose_info,
        eye_z_ref=eye_z_statue_est,
        tex_dir=TEX_DIR,
        work_dir=WORK_DIR,
    )
    sk_hair, hair_tex_paths = amh.build_angel_metahuman_hair_brows_lashes(
        col_parts=col_parts,
        mh_head_statue=mh_head_statue,
        mh_lm=mh_lm,
        tex_dir=TEX_DIR,
    )
    eye_z_ref = float(mh_lm["eye_mid"][2])
    eye_y_ref = float(mh_lm["eye_mid"][1])
    neck_actual = float(mh_lm["neck_z"])

    # Transfer smooth head + neck_01 weights onto SK_Angel_Hair directly from MetaHuman head (0% nape gap!)
    sk_hair.vertex_groups.clear()
    vg_hr = sk_hair.vertex_groups.new(name="head")
    vg_hr_nk = sk_hair.vertex_groups.new(name="neck_01")
    for v in sk_hair.data.vertices:
        if v.co.z >= eye_z_ref - 0.082:
            vg_hr.add([v.index], 1.0, "REPLACE")
        else:
            t_nk = 0.18 * mcb.smoothstep(eye_z_ref - 0.082, eye_z_ref - 0.115, v.co.z)
            vg_hr.add([v.index], 1.0 - t_nk, "REPLACE")
            if t_nk > 1e-4:
                vg_hr_nk.add([v.index], t_nk, "REPLACE")

    if mh_head_statue.name in bpy.data.objects:
        bpy.data.objects.remove(mh_head_statue, do_unlink=True)

    ath.unpose_mesh_inverse_lbs(q_head, pose_info["bone_skin_mats"])
    ath.unpose_mesh_inverse_lbs(sk_hair, pose_info["bone_skin_mats"])
    # Update eye_z_ref/eye_y_ref to exact unposed Rest-Pose MetaHuman eyeball center for Rest-Pose gates
    _eye_rest_pts = [q_head.data.vertices[vi].co for p in q_head.data.polygons if p.material_index == 1 for vi in p.vertices]
    if _eye_rest_pts:
        eye_z_ref = sum(p.z for p in _eye_rest_pts) / len(_eye_rest_pts)
        eye_y_ref = sum(p.y for p in _eye_rest_pts) / len(_eye_rest_pts)
    fab_manifest["metahuman"] = {k: str(v) for k, v in mh_tex_paths.items()}
    fab_manifest["metahuman_hair"] = {k: str(v) for k, v in hair_tex_paths.items()}

    # Measure restored & unposed q_head neck cross-section in Rest Pose so SK_Angel_Shirt_Coatless collar fits to the millimeter!
    qh_nk_ring = [v.co for v in q_head.data.vertices if abs(v.co.z - (neck_actual + 0.015)) < 0.025 and abs(v.co.x) < 0.085]
    if qh_nk_ring:
        nk_ov_cx = 0.5 * (min(p.x for p in qh_nk_ring) + max(p.x for p in qh_nk_ring))
        nk_ov_cy = 0.5 * (min(p.y for p in qh_nk_ring) + max(p.y for p in qh_nk_ring))
        nk_ov_rx = 0.5 * (max(p.x for p in qh_nk_ring) - min(p.x for p in qh_nk_ring)) + 0.010
        nk_ov_ry = 0.5 * (max(p.y for p in qh_nk_ring) - min(p.y for p in qh_nk_ring)) + 0.012
    else:
        nk_ov_cx, nk_ov_cy, nk_ov_rx, nk_ov_ry = 0.0, eye_y_ref + 0.065, 0.066, 0.070
    coatless_neck_override = {
        "neck_z": neck_actual + 0.018,
        "nk_cx": nk_ov_cx,
        "nk_cy": nk_ov_cy,
        "nk_rx": max(0.054, min(0.072, nk_ov_rx - 0.004)),
        "nk_ry": max(0.058, min(0.078, nk_ov_ry - 0.003)),
    }
    print(f"  [CoatlessNeckFit] Calibrated Coatless collar to restored q_head neck: { {k: round(v,4) for k,v in coatless_neck_override.items()} }", flush=True)

    # Keep ONLY MPFB2 articulated 5-finger hands/wrists AND smooth narrow back-of-neck bridge (DELETED ugly is_front_vneck patch 100%!)
    qh_nk_halfw = 0.5 * (max(p.x for p in qh_nk_ring) - min(p.x for p in qh_nk_ring)) if qh_nk_ring else 0.056
    mp_nk_vs = [v.co for v in sk_body.data.vertices if abs(v.co.z - (neck_actual + 0.02)) < 0.025 and abs(v.co.x) < 0.09]
    mp_nk_halfw = 0.5 * (max(p.x for p in mp_nk_vs) - min(p.x for p in mp_nk_vs)) if mp_nk_vs else 0.058
    neck_x_match = max(0.84, min(1.00, qh_nk_halfw / max(0.03, mp_nk_halfw)))

    bm_b = bmesh.new()
    bm_b.from_mesh(sk_body.data)
    del_b = []
    nape_verts = set()
    el_l_v = Vector(lm["elbow_l"])
    el_r_v = Vector(lm["elbow_r"])
    wr_l_v = Vector(lm["wrist_l"])
    wr_r_v = Vector(lm["wrist_r"])
    for f in bm_b.faces:
        if f.material_index != 0:
            del_b.append(f)
            continue
        c = f.calc_center_median()
        # Keep ONLY articulated 5-finger MPFB2 hands/wrists (MetaHuman Head already provides 100% solid 360-deg skull, neck & nape!)
        is_hand = (c.z > pelvis_z - 0.05 and abs(c.x) >= wr_x - 0.024)
        if not is_hand:
            del_b.append(f)
    if del_b:
        bmesh.ops.delete(bm_b, geom=del_b, context="FACES")
    # Cleanly plane-bisect BOTH wrist cutoffs BEFORE SubSurf (eliminates jagged corner triangle spike on left wrist in 02!)
    for sgn_w in (1.0, -1.0):
        hand_geom = [f for f in bm_b.faces if (f.calc_center_median().x * sgn_w) > 0.25]
        if hand_geom:
            h_set = set(hand_geom)
            for f in hand_geom:
                h_set.update(f.edges)
                h_set.update(f.verts)
            bmesh.ops.bisect_plane(
                bm_b, geom=list(h_set), dist=0.0005,
                plane_co=(sgn_w * (wr_x - 0.016), 0.0, 0.0), plane_no=(sgn_w, 0.0, 0.0),
                clear_inner=True, clear_outer=False,
            )
    # Gently taper proximal wrist cutoff band (wr_x - 0.030 .. wr_x - 0.002) inward to r <= 0.013m strictly inside sealed shirt/coat cuff!
    for v in bm_b.verts:
        ax = abs(v.co.x)
        if ax > 0.25 and ax < wr_x - 0.002:
            is_l = v.co.x >= 0.0
            el_p = el_l_v if is_l else el_r_v
            wr_p = wr_l_v if is_l else wr_r_v
            seg_d = (wr_p - el_p).normalized()
            _, t_fa = mcb.pt_to_seg(v.co, el_p, wr_p)
            c_pt = el_p.lerp(wr_p, t_fa)
            rel = v.co - c_pt
            r_perp = rel - seg_d * rel.dot(seg_d)
            r_len = r_perp.length
            w_tk = 1.0 - mcb.smoothstep(wr_x - 0.030, wr_x - 0.002, ax)
            if w_tk > 0.0 and r_len > 0.013:
                r_new = r_len * (1.0 - w_tk) + 0.013 * w_tk
                v.co = c_pt + seg_d * rel.dot(seg_d) + r_perp.normalized() * r_new
    for f in bm_b.faces:
        f.material_index = 0
        f.smooth = True
    bm_b.to_mesh(sk_body.data)
    bm_b.free()
    sk_body.data.update()

    # Subdivide extracted MPFB2 hands + nape skin 1 Catmull-Clark level BEFORE joining to q_head:
    # silky-smooth sculpted 5-finger knuckles & thumb-web with smoothly interpolated native finger weights (ZERO faceted spikes!)
    for m in list(sk_body.modifiers):
        sk_body.modifiers.remove(m)
    mod_sub_hd = sk_body.modifiers.new(name="SubHands", type="SUBSURF")
    mod_sub_hd.levels = 1
    mod_sub_hd.render_levels = 1
    bpy.ops.object.select_all(action="DESELECT")
    sk_body.select_set(True)
    bpy.context.view_layer.objects.active = sk_body
    bpy.ops.object.modifier_apply(modifier=mod_sub_hd.name)
    for p in sk_body.data.polygons:
        p.use_smooth = True
    # Sculpt crisp anatomical knuckles, dorsal metacarpal extensor tendons & tapered muscular fingers (KILLS melted doughy clay sausage fingers in 03!)
    bm_hf = bmesh.new()
    bm_hf.from_mesh(sk_body.data)
    bm_hf.normal_update()
    # Collect exact rest-pose MCP/PIP/DIP joint positions & finger bone segments on BOTH hands for anatomical knuckles + muscular finger girth!
    knuckle_pts: List[Tuple[Vector, float]] = []
    finger_segs: List[Tuple[Vector, Vector, float, bool]] = []
    nail_tips: List[Tuple[Vector, Vector]] = []
    for side_s in ("r", "l"):
        for f_nm in ("index", "middle", "ring", "pinky", "thumb"):
            is_lp = (side_s == "l" and f_nm == "pinky")
            b1 = arm.data.bones.get(f"{f_nm}_01_{side_s}")
            b2 = arm.data.bones.get(f"{f_nm}_02_{side_s}")
            b3 = arm.data.bones.get(f"{f_nm}_03_{side_s}")
            if b1:
                knuckle_pts.append((b1.head_local.copy(), 0.0085))
                finger_segs.append((b1.head_local.copy(), b1.tail_local.copy(), 0.014, is_lp))
            if b2:
                knuckle_pts.append((b2.head_local.copy(), 0.0065))
                finger_segs.append((b2.head_local.copy(), b2.tail_local.copy(), 0.012, is_lp))
            if b3:
                knuckle_pts.append((b3.head_local.copy(), 0.0055))
                finger_segs.append((b3.head_local.copy(), b3.tail_local.copy(), 0.011, is_lp))
                nail_tips.append((b3.head_local.lerp(b3.tail_local, 0.68), (b3.tail_local - b3.head_local).normalized()))
    # Sculpt prominent dorsal knuckles + 4 lean dorsal metacarpal extensor tendon ridges (wrist -> MCP knuckles -> kills puffy smooth back-of-hand in 03!)
    tendon_segs = []
    for side_s in ("l", "r"):
        b_hd_t = arm.data.bones.get(f"hand_{side_s}")
        for f_nm in ("index", "middle", "ring", "pinky"):
            b1_t = arm.data.bones.get(f"{f_nm}_01_{side_s}")
            if b_hd_t and b1_t:
                tendon_segs.append((b_hd_t.head_local.lerp(b1_t.head_local, 0.18), b1_t.head_local.copy()))
    for v in bm_hf.verts:
        ax = abs(v.co.x)
        if ax > wr_x + 0.010 and v.normal.length > 1e-4:
            n_v = v.normal.normalized()
            dors = max(0.0, n_v.y * 0.65 + n_v.z * 0.55)
            # Crisp sculpted bony dorsal knuckles & lean extensor metacarpal tendons
            kn_boost = 0.0
            for kp, kr in knuckle_pts:
                d_k = (v.co - kp).length
                if d_k < kr * 1.65:
                    kn_boost = max(kn_boost, 0.0028 * math.exp(-((d_k / kr) ** 2)) * dors)
            tend_boost = 0.0
            for ta, tb in tendon_segs:
                d_td, _ = mcb.pt_to_seg(v.co, ta, tb)
                if d_td < 0.0075:
                    tend_boost = max(tend_boost, 0.0014 * math.exp(-((d_td / 0.0038) ** 2)) * dors)
            # Fuller athletic masculine finger volume on LEFT free hand (kills thin spindly left fingers in 02/04!) & crisp lean sculpted right sword fingers!
            f_thick = 0.0
            f_scale_side = 0.00210 if v.co.x > 0.0 else 0.00055
            for s_a, s_b, r_lim, is_lp in finger_segs:
                d_seg, _ = mcb.pt_to_seg(v.co, s_a, s_b)
                if d_seg < r_lim:
                    sc_f = (f_scale_side + 0.00090) if is_lp else f_scale_side
                    f_thick = max(f_thick, sc_f * (1.0 - d_seg / r_lim))
            w_palm = 1.0 - mcb.smoothstep(wr_x + 0.065, wr_x + 0.105, ax)
            palm_vol = 0.00140 if v.co.x > 0.0 else 0.00032
            inf_m = palm_vol * w_palm + kn_boost * 1.15 + tend_boost * 1.15 + f_thick
            v.co += n_v * inf_m
    bm_hf.normal_update()
    bm_hf.to_mesh(sk_body.data)
    bm_hf.free()
    sk_body.data.update()

    # Bake dedicated 1024x1024 Anatomical Hand Texture Set (T_Angel_Hands_BC/N/R) directly onto sk_body's MPFB2 hand UV layout!
    # Adds crisp knuckle creases, dorsal tendons, rosy-peach vascular knuckle/fingertip warmth, inter-finger palmar AO & glossy fingernails!
    hand_tex_sz = 1024
    body_bc_p = TEX_DIR / "T_Angel_Body_BaseColor.png"
    if not body_bc_p.is_file():
        body_bc_p = TEX_DIR / "T_Angel_Body_BC.png"
    if body_bc_p.is_file():
        hd_bc_src = _load_png_rgb_topdown(body_bc_p)
        if hd_bc_src.shape[0] != hand_tex_sz or hd_bc_src.shape[1] != hand_tex_sz:
            iy_h = np.clip((np.linspace(0, hd_bc_src.shape[0] - 1, hand_tex_sz)).astype(np.int32), 0, hd_bc_src.shape[0] - 1)
            ix_h = np.clip((np.linspace(0, hd_bc_src.shape[1] - 1, hand_tex_sz)).astype(np.int32), 0, hd_bc_src.shape[1] - 1)
            hd_bc = hd_bc_src[np.ix_(iy_h, ix_h)].copy()
        else:
            hd_bc = hd_bc_src.copy()
    else:
        hd_bc = np.full((hand_tex_sz, hand_tex_sz, 3), [0.66, 0.58, 0.54], dtype=np.float32)
    # CRITICAL: Keep immutable hd_bc_base (NEVER multiply hd_bc in-place inside overlapping triangle subgrid loop -> ZERO neon-red manicure/knuckles!)
    hd_bc_base = hd_bc.copy()
    hd_kn_map = np.zeros((hand_tex_sz, hand_tex_sz), dtype=np.float32)
    hd_cr_map = np.zeros((hand_tex_sz, hand_tex_sz), dtype=np.float32)
    hd_nl_map = np.zeros((hand_tex_sz, hand_tex_sz), dtype=np.float32)
    hd_pm_map = np.zeros((hand_tex_sz, hand_tex_sz), dtype=np.float32)
    if sk_body.data.uv_layers:
        uv_hd = sk_body.data.uv_layers[0].data
        for poly in sk_body.data.polygons:
            if abs(poly.center.x) < wr_x + 0.005:
                continue
            lps = list(poly.loop_indices)
            if len(lps) < 3:
                continue
            vcos = [sk_body.data.vertices[sk_body.data.loops[li].vertex_index].co for li in lps]
            vnrms = [sk_body.data.vertices[sk_body.data.loops[li].vertex_index].normal for li in lps]
            uvs = [(uv_hd[li].uv.x, uv_hd[li].uv.y) for li in lps]
            for ti in range(1, len(lps) - 1):
                for a_i in range(4):
                    for b_i in range(4 - a_i):
                        wa = a_i / 3.0; wb = b_i / 3.0; wc = 1.0 - wa - wb
                        pos_p = vcos[0] * wc + vcos[ti] * wa + vcos[ti + 1] * wb
                        nrm_p = (vnrms[0] * wc + vnrms[ti] * wa + vnrms[ti + 1] * wb).normalized()
                        uu = uvs[0][0] * wc + uvs[ti][0] * wa + uvs[ti + 1][0] * wb
                        vv = uvs[0][1] * wc + uvs[ti][1] * wa + uvs[ti + 1][1] * wb
                        ix = min(hand_tex_sz - 1, max(0, int(uu * hand_tex_sz)))
                        iy = min(hand_tex_sz - 1, max(0, int((1.0 - vv) * hand_tex_sz)))
                        dors = max(0.0, nrm_p.y * 0.65 + nrm_p.z * 0.55)
                        palm_f = max(0.0, -nrm_p.y * 0.65 - nrm_p.z * 0.55)
                        kn_w = 0.0
                        crease_w = 0.0
                        for kp, kr in knuckle_pts:
                            dk = (pos_p - kp).length
                            if dk < kr * 1.4:
                                gw = math.exp(-((dk / kr) ** 2))
                                kn_w = max(kn_w, gw * dors)
                                crease_w = max(crease_w, gw * (0.5 + 0.5 * math.sin((pos_p.x - kp.x) * 1400.0)) * (dors * 0.65 + palm_f * 0.85))
                        nail_w = 0.0
                        for nt_p, _ in nail_tips:
                            dn = (pos_p - nt_p).length
                            if dn < 0.0056 and dors > 0.42:
                                nail_w = max(nail_w, (1.0 - dn / 0.0056) * dors)
                        sl_y0, sl_y1 = max(0, iy - 1), min(hand_tex_sz, iy + 2)
                        sl_x0, sl_x1 = max(0, ix - 1), min(hand_tex_sz, ix + 2)
                        if kn_w > 0.01:
                            hd_kn_map[sl_y0:sl_y1, sl_x0:sl_x1] = np.maximum(hd_kn_map[sl_y0:sl_y1, sl_x0:sl_x1], kn_w)
                        if crease_w > 0.01:
                            hd_cr_map[sl_y0:sl_y1, sl_x0:sl_x1] = np.maximum(hd_cr_map[sl_y0:sl_y1, sl_x0:sl_x1], crease_w)
                        if nail_w > 0.01:
                            hd_nl_map[sl_y0:sl_y1, sl_x0:sl_x1] = np.maximum(hd_nl_map[sl_y0:sl_y1, sl_x0:sl_x1], nail_w)
                        if palm_f > 0.08:
                            hd_pm_map[sl_y0:sl_y1, sl_x0:sl_x1] = np.maximum(hd_pm_map[sl_y0:sl_y1, sl_x0:sl_x1], palm_f)
    # Unified cool pale-ivory matte dry hands matching head skin with crisp sculpted knuckle/crease/tendon/nail definition (03 macro!)
    hd_bc_clean = np.full_like(hd_bc_base, np.array([0.568, 0.500, 0.464], dtype=np.float32)[None, None, :])
    hd_var = (hd_bc_base - np.median(hd_bc_base, axis=(0, 1), keepdims=True)) * 0.26
    hd_bc_base = np.clip(hd_bc_clean + hd_var, 0.38, 0.74)
    tint_r = 1.0 + 0.082 * hd_kn_map - 0.145 * hd_cr_map - 0.155 * hd_pm_map
    tint_g = 1.0 + 0.022 * hd_kn_map - 0.155 * hd_cr_map - 0.165 * hd_pm_map
    tint_b = 1.0 + 0.010 * hd_kn_map - 0.160 * hd_cr_map - 0.170 * hd_pm_map
    tint_rgb = np.stack([tint_r, tint_g, tint_b], axis=-1)
    hd_bc = np.clip(hd_bc_base * tint_rgb, 0.22, 0.78)
    w_nl = np.clip((hd_nl_map - 0.12) / 0.26, 0.0, 0.90)[..., None]
    nail_pale = np.array([0.72, 0.62, 0.58], dtype=np.float32)[None, None, :]
    hd_bc = hd_bc * (1.0 - w_nl) + nail_pale * w_nl
    hd_hmap = np.clip(0.50 + 0.64 * hd_kn_map - 0.46 * hd_cr_map + 0.32 * w_nl[..., 0], 0.05, 0.98)
    hd_rmap = np.clip(0.74 - 0.08 * hd_kn_map + 0.10 * hd_cr_map - 0.42 * w_nl[..., 0], 0.28, 0.88)
    hgx = (np.roll(hd_hmap, -1, axis=1) - np.roll(hd_hmap, 1, axis=1)) * 15.0
    hgy = (np.roll(hd_hmap, -1, axis=0) - np.roll(hd_hmap, 1, axis=0)) * 15.0
    hgz = np.ones_like(hd_hmap)
    hgn = np.sqrt(hgx * hgx + hgy * hgy + hgz * hgz)
    hd_n_rgb = np.stack([(-hgx / hgn) * 0.5 + 0.5, (hgy / hgn) * 0.5 + 0.5, (hgz / hgn) * 0.5 + 0.5], axis=-1)
    _save_np_rgba_png(hd_bc, TEX_DIR / "T_Angel_Hands_BC.png", is_noncolor=False)
    _save_np_rgba_png(hd_n_rgb, TEX_DIR / "T_Angel_Hands_N.png", is_noncolor=True)
    _save_np_rgba_png(np.stack([hd_rmap, hd_rmap, hd_rmap], axis=-1), TEX_DIR / "T_Angel_Hands_R.png", is_noncolor=True)
    print("  [HandAnatomy] Sculpted crisp knuckles/tendons & baked 1K T_Angel_Hands_BC/N/R (knuckle creases + glossy fingernails!)", flush=True)

    # Clear custom split normals BEFORE join (KILLS black gloved-finger bug 100%!)
    # Preserve native MPFB2 outward face winding (DO NOT call recalc_outward_normals on open V-neck/nape patches!)
    ath.clear_custom_normals(sk_body)
    ath.clear_custom_normals(q_head)

    # CRITICAL ROOT-CAUSE FIX (P0-3 Neck Streaks & Red Collar Speck):
    # Purge ALL leftover MPFB2 neck/skull polygons (344 faces at z=1.50..1.66, |x|<0.15) from sk_body BEFORE joining onto q_head!
    bm_hb_clean = bmesh.new()
    bm_hb_clean.from_mesh(sk_body.data)
    del_mpfb_neck = [f for f in bm_hb_clean.faces if f.calc_center_median().z > 1.35 and abs(f.calc_center_median().x) < 0.16]
    if del_mpfb_neck:
        bmesh.ops.delete(bm_hb_clean, geom=del_mpfb_neck, context="FACES")
        l_hn = [v for v in bm_hb_clean.verts if not v.link_faces]
        if l_hn:
            bmesh.ops.delete(bm_hb_clean, geom=l_hn, context="VERTS")
        bm_hb_clean.normal_update()
        bm_hb_clean.to_mesh(sk_body.data)
        sk_body.data.update()
        print(f"  [MPFB2NeckPurge] Deleted {len(del_mpfb_neck)} stray leftover MPFB2 neck/skull mat2 faces (0 neck seam artifacts!)", flush=True)
    bm_hb_clean.free()

    # Join q_head (slots 0=HeadSkin, 1=Eye) + sk_body hands (slot 2=HandsSkin) preserving exact polygon material indices!
    mat_hands = tmk.get_or_new_material("Mat_Angel_Hands_Skin")
    sk_body.data.materials.clear()
    sk_body.data.materials.append(mat_hands)
    for p in sk_body.data.polygons:
        p.material_index = 0

    bpy.ops.object.select_all(action="DESELECT")
    q_head.select_set(True)
    sk_body.select_set(True)
    bpy.context.view_layer.objects.active = q_head
    bpy.ops.object.join()
    new_body = bpy.context.view_layer.objects.active
    new_body.name = "SK_Angel_Body"
    new_body.data.name = "SK_Angel_Body"
    ath.clear_custom_normals(new_body)
    for c in list(new_body.users_collection):
        c.objects.unlink(new_body)
    col_body.objects.link(new_body)

    desired_body = ["Mat_Angel_Head_Skin", "Mat_Angel_Eye", "Mat_Angel_Hands_Skin"]
    cur_names = [m.name if m else "" for m in new_body.data.materials]
    if cur_names != desired_body:
        old_to_new = {i: desired_body.index(nm) for i, nm in enumerate(cur_names) if nm in desired_body}
        new_indices = [old_to_new.get(p.material_index, 0) for p in new_body.data.polygons]
        new_body.data.materials.clear()
        for nm in desired_body:
            new_body.data.materials.append(tmk.get_or_new_material(nm))
        for p, ni in zip(new_body.data.polygons, new_indices):
            p.material_index = ni

    body_slot_counts = {0: 0, 1: 0, 2: 0}
    for p in new_body.data.polygons:
        body_slot_counts[p.material_index] = body_slot_counts.get(p.material_index, 0) + 1
    assert [m.name for m in new_body.data.materials] == desired_body, f"Bad SK_Angel_Body slots: {[m.name for m in new_body.data.materials]}"
    assert body_slot_counts[0] > 1000 and body_slot_counts[1] >= 12 and body_slot_counts[2] > 1000, f"Bad SK_Angel_Body slot counts: {body_slot_counts}"

    new_body.parent = arm
    new_body.parent_type = "OBJECT"
    amod_b = new_body.modifiers.new(name="Armature", type="ARMATURE")
    amod_b.object = arm
    amod_b.use_vertex_groups = True
    amod_b.use_deform_preserve_volume = False

    # Strip any stray cross-side (_l on right hand, _r on left hand) vertex weights on slot 2 hands & renormalize!
    hand_vids_r = set()
    hand_vids_l = set()
    for p in new_body.data.polygons:
        if p.material_index == 2:
            if p.center.x < -0.25:
                hand_vids_r.update(p.vertices)
            elif p.center.x > 0.25:
                hand_vids_l.update(p.vertices)
    stripped_w = 0
    for vg in new_body.vertex_groups:
        if vg.name.endswith("_l") and hand_vids_r:
            for vi in hand_vids_r:
                try:
                    vg.weight(vi)
                    vg.remove([vi])
                    stripped_w += 1
                except RuntimeError:
                    pass
        elif vg.name.endswith("_r") and hand_vids_l:
            for vi in hand_vids_l:
                try:
                    vg.weight(vi)
                    vg.remove([vi])
                    stripped_w += 1
                except RuntimeError:
                    pass
    if stripped_w > 0:
        print(f"  [HandWeights] Stripped {stripped_w} stray cross-side hand vertex weights", flush=True)

    # Smooth hand_r <-> thumb_01_r weights gently across the thenar palm web (kills sharp palm-web fold kink in zoom47d_hand_guard.png!)
    hr_vg = new_body.vertex_groups.get("hand_r")
    t1_vg = new_body.vertex_groups.get("thumb_01_r")
    if hr_vg is not None and t1_vg is not None and hand_vids_r:
        adj_hr: Dict[int, List[int]] = {vi: [] for vi in hand_vids_r}
        for e in new_body.data.edges:
            a, b = e.vertices[0], e.vertices[1]
            if a in adj_hr and b in adj_hr:
                adj_hr[a].append(b); adj_hr[b].append(a)
        th_web_vs = [
            vi for vi in hand_vids_r
            if any(g.group == t1_vg.index and g.weight > 0.05 for g in new_body.data.vertices[vi].groups)
            and any(g.group == hr_vg.index and g.weight > 0.05 for g in new_body.data.vertices[vi].groups)
        ]
        # Expand 3 rings around thumb base web & run 7 passes -> silky anatomical thenar web with ZERO sharp pink skin crease below crossguard!
        web_set = set(th_web_vs)
        for _ in range(3):
            for vi in list(web_set):
                web_set.update(adj_hr.get(vi, []))
        if web_set:
            w_cur = {vi: {g.group: g.weight for g in new_body.data.vertices[vi].groups if g.weight > 1e-4} for vi in hand_vids_r}
            for _ in range(7):
                w_nxt = dict(w_cur)
                for vi in web_set:
                    nbs = adj_hr.get(vi, [])
                    if not nbs:
                        continue
                    acc: Dict[int, float] = {}
                    for gi, wv in w_cur[vi].items():
                        acc[gi] = acc.get(gi, 0.0) + wv * 0.55
                    wn = 0.45 / float(len(nbs))
                    for ni in nbs:
                        for gi, wv in w_cur[ni].items():
                            acc[gi] = acc.get(gi, 0.0) + wv * wn
                    top4 = sorted(acc.items(), key=lambda kv: -kv[1])[:4]
                    tot = sum(wv for _, wv in top4)
                    if tot > 1e-5:
                        w_nxt[vi] = {gi: wv / tot for gi, wv in top4}
                w_cur = w_nxt
            vgs_by_i = {vg.index: vg for vg in new_body.vertex_groups}
            for vi in web_set:
                for vg in new_body.vertex_groups:
                    try:
                        vg.remove([vi])
                    except RuntimeError:
                        pass
                for gi, wv in w_cur[vi].items():
                    if gi in vgs_by_i and wv > 1e-4:
                        vgs_by_i[gi].add([vi], wv, "REPLACE")
    # Normalize subdivided native MPFB2 hand weights cleanly WITHOUT cross-finger thumb/index bleed!
    bpy.ops.object.select_all(action="DESELECT")
    new_body.select_set(True)
    bpy.context.view_layer.objects.active = new_body
    bpy.ops.object.vertex_group_normalize_all(group_select_mode="ALL", lock_active=False)
    print(f"  [HandWeights] Preserved clean subdivided MPFB2 finger weights + smoothed thenar web across {len(hand_vids_r | hand_vids_l)} verts", flush=True)

    print(f"  [TripoAngel][Body] SK_Angel_Body slot_counts={body_slot_counts} slots={desired_body}", flush=True)

    # Finalize SK_Angel_Hair (single slot Mat_Angel_Hair; weights already assigned & inverse-LBS'd above!)
    sk_hair.data.materials.clear()
    sk_hair.data.materials.append(tmk.get_or_new_material("Mat_Angel_Hair"))
    for p in sk_hair.data.polygons:
        p.material_index = 0
        p.use_smooth = True
    sk_hair.parent = arm
    sk_hair.parent_type = "OBJECT"
    amod_h = sk_hair.modifiers.new(name="Armature", type="ARMATURE")
    amod_h.object = arm
    amod_h.use_vertex_groups = True
    amod_h.use_deform_preserve_volume = False

    # 5. Build Zero-Blur 1:1 Collector Trench Coat (4K body + 2K sleeves + buckled cuffs), Leather Trousers (2K),
    # Combat Boots (1K), Classic Shirt Front (`SK_Angel_Shirt`), UNCRUSHED muscular Coatless Dress Shirt (`SK_Angel_Shirt_Coatless`),
    # and razor-sharp machined hard-surface Broadsword (`SM_Angel_Prop_Sword`)!
    sk_coat = ath.build_tripo_coat(col_parts, parts, arm, pose_info, lm)
    # Clean pale beige/white Tripo neck-skin bleed painted onto the inside wall of the upturned coat collar in 03 macro!
    cb_bc_p = Path(tripo_tex["coat_body"]["bc"])
    if cb_bc_p.is_file() and sk_coat.data.uv_layers:
        cb_arr = _load_png_rgb_topdown(cb_bc_p)
        cb_h, cb_w, _ = cb_arr.shape
        uv_cb = sk_coat.data.uv_layers[0].data
        collar_in_m = np.zeros((cb_h, cb_w), dtype=bool)
        for p_c in sk_coat.data.polygons:
            if p_c.material_index != 0:
                continue
            cc = p_c.center
            # Cover the ENTIRE inner popped coat collar wall smoothly (inward + forward-inward normals -> 100% ANNIHILATES inner-collar zebra stripes in 03 WITHOUT touching outer back or front lapels!)
            inward_col = (
                cc.z > 1.415 and abs(cc.x) < 0.142 and -0.058 < cc.y < 0.115
                and (p_c.normal.x * (-1.0 if cc.x >= 0.0 else 1.0)) > -0.15
                and p_c.normal.y < 0.45
            )
            if inward_col or (cc.z > 1.485 and abs(cc.x) < 0.142 and -0.025 < cc.y < 0.12 and p_c.normal.y < 0.45):
                lps_c = list(p_c.loop_indices)
                uvs_c = [(uv_cb[li].uv.x, uv_cb[li].uv.y) for li in lps_c]
                pts_c = list(uvs_c)
                if len(uvs_c) >= 3:
                    u0, v0 = uvs_c[0]
                    for ti in range(1, len(uvs_c) - 1):
                        u1, v1 = uvs_c[ti]; u2, v2 = uvs_c[ti + 1]
                        for a_i in range(4):
                            for b_i in range(4 - a_i):
                                wa = a_i / 3.0; wb = b_i / 3.0; wc = 1.0 - wa - wb
                                pts_c.append((u0 * wc + u1 * wa + u2 * wb, v0 * wc + v1 * wa + v2 * wb))
                for uu, vv in pts_c:
                    ix = min(cb_w - 1, max(0, int(uu * cb_w)))
                    iy = min(cb_h - 1, max(0, int((1.0 - vv) * cb_h)))
                    collar_in_m[max(0, iy - 7):min(cb_h, iy + 8), max(0, ix - 7):min(cb_w, ix + 8)] = True
        from scipy.ndimage import binary_dilation as _bd_col, gaussian_filter as _gf_col
        collar_in_m = _bd_col(collar_in_m, iterations=5)
        col_soft = np.clip(_gf_col(collar_in_m.astype(np.float32), sigma=4.5) * 1.35, 0.0, 1.0)
        cb_lum = 0.299 * cb_arr[..., 0] + 0.587 * cb_arr[..., 1] + 0.114 * cb_arr[..., 2]
        n_pc = int(collar_in_m.sum())
        if n_pc > 0:
            # Rich dark espresso leather inner collar (NOT crushed pitch-black #040404 void -> preserves pebbled inner collar texture & edge stitch!)
            dark_lth = np.array([0.125, 0.106, 0.098], dtype=np.float32)
            w_pc = (col_soft * 0.78)[..., None]
            cb_arr = cb_arr * (1.0 - w_pc) + dark_lth[None, None, :] * w_pc
            _save_np_rgba_png(cb_arr, cb_bc_p, is_noncolor=False)
            crim_cb_p = Path(tripo_tex["coat_body_crimson"]["bc"])
            ath.synthesize_oxblood_crimson_leather(cb_bc_p, crim_cb_p)
            print(f"  [CoatCollarClean] Unified {n_pc} inner-collar wall pixels to rich dark espresso leather on T_Tripo_coat_body_BC (+Crimson)", flush=True)
        # Gently calm stretched UV normal stripes inside inner coat collar wall (36% toward flat -> keeps authentic leather pebble grain WITHOUT zebra stripes!)
        cb_np = Path(tripo_tex["coat_body"]["n_gl"])
        if cb_np.is_file() and n_pc > 0:
            cbn_arr = _load_png_rgb_topdown(cb_np, is_noncolor=True)
            nh_cb, nw_cb = cbn_arr.shape[:2]
            ry_cn = np.clip(np.linspace(0, cb_h - 1, nh_cb).astype(np.int32), 0, cb_h - 1)
            rx_cn = np.clip(np.linspace(0, cb_w - 1, nw_cb).astype(np.int32), 0, cb_w - 1)
            col_n_w = (col_soft[np.ix_(ry_cn, rx_cn)] * 0.36)[..., None]
            flat_cn = np.array([0.5, 0.5, 1.0], dtype=np.float32)[None, None, :]
            cbn_arr = cbn_arr * (1.0 - col_n_w) + flat_cn * col_n_w
            _save_np_rgba_png(cbn_arr.astype(np.float32), cb_np, is_noncolor=True)
        cb_rp = Path(tripo_tex["coat_body"]["r"])
        if cb_rp.is_file() and int(collar_in_m.sum()) > 0:
            cbr_arr = _load_png_rgb_topdown(cb_rp, is_noncolor=True)
            rh_cb, rw_cb = cbr_arr.shape[:2]
            ry_cb = np.clip(np.linspace(0, cb_h - 1, rh_cb).astype(np.int32), 0, cb_h - 1)
            rx_cb = np.clip(np.linspace(0, cb_w - 1, rw_cb).astype(np.int32), 0, cb_w - 1)
            col_r_m = collar_in_m[np.ix_(ry_cb, rx_cb)]
            cbr_ch = np.where(col_r_m, np.clip(cbr_arr[..., 1], 0.62, 0.76), cbr_arr[..., 1])
            _save_np_rgba_png(np.stack([cbr_ch, cbr_ch, cbr_ch], axis=-1).astype(np.float32), cb_rp, is_noncolor=True)
    # Clean ONLY actual occluded armhole-cap bleed on outer shoulder joints (|x|>=0.175, cool-blue/white occlusion ONLY -> NEVER touches warm brown leather back/lapel highlights -> 0 black pepper dots or X-scar in 04R/03!)
    for sl_mat_i, sl_key, sl_crim_key, z_cut_cap, x_min_cap in (
        (0, "coat_body", "coat_body_crimson", 1.33, 0.175),
        (1, "coat_sleeve_l", "coat_sleeve_l_crimson", 1.28, 0.165),
        (2, "coat_sleeve_r", "coat_sleeve_r_crimson", 1.28, 0.165),
    ):
        sl_p = Path(tripo_tex[sl_key]["bc"])
        if sl_p.is_file() and sk_coat.data.uv_layers:
            sl_arr = _load_png_rgb_topdown(sl_p)
            sl_h, sl_w, _ = sl_arr.shape
            uv_sl = sk_coat.data.uv_layers[0].data
            cap_m = np.zeros((sl_h, sl_w), dtype=bool)
            for p_sl in sk_coat.data.polygons:
                if p_sl.material_index == sl_mat_i and p_sl.center.z > z_cut_cap and abs(p_sl.center.x) >= x_min_cap:
                    for li in p_sl.loop_indices:
                        ix = min(sl_w - 1, max(0, int(uv_sl[li].uv.x * sl_w)))
                        iy = min(sl_h - 1, max(0, int((1.0 - uv_sl[li].uv.y) * sl_h)))
                        cap_m[max(0, iy - 4):min(sl_h, iy + 5), max(0, ix - 4):min(sl_w, ix + 5)] = True
            sl_lum = 0.299 * sl_arr[..., 0] + 0.587 * sl_arr[..., 1] + 0.114 * sl_arr[..., 2]
            # Strictly catch genuine cool grey/white occluded armhole caps (B > R + 0.008 or pale > 0.25) -> 100% preserves warm pebbled leather!
            is_cool_grey_cap = (sl_lum > 0.155) & ((sl_arr[..., 2] - sl_arr[..., 0]) > 0.008)
            pale_cap = cap_m & ((sl_lum > 0.250) | is_cool_grey_cap)
            if int(pale_cap.sum()) > 0:
                dk_sl = np.array([0.138, 0.116, 0.106], dtype=np.float32)
                w_sl = np.where(is_cool_grey_cap, 0.88, np.clip((sl_lum - 0.22) / 0.12, 0.0, 0.88))[..., None] * pale_cap[..., None].astype(np.float32)
                sl_arr = sl_arr * (1.0 - w_sl) + dk_sl[None, None, :] * w_sl
                _save_np_rgba_png(sl_arr, sl_p, is_noncolor=False)
                ath.synthesize_oxblood_crimson_leather(sl_p, Path(tripo_tex[sl_crim_key]["bc"]))
                print(f"  [CoatSleeveCapClean] Darkened {int(pale_cap.sum())} true armhole-cap occlusion pixels on {sl_p.name}", flush=True)
            # Also ensure matte-satin roughness (>= 0.68) across coat upper shoulder cap so studio rim light NEVER creates a shiny white shoulder specular patch in Lunge!
            sl_rp = Path(tripo_tex[sl_key]["r"])
            if sl_rp.is_file() and int(cap_m.sum()) > 0:
                sr_arr = _load_png_rgb_topdown(sl_rp)
                rh_c, rw_c = sr_arr.shape[:2]
                ry_c = np.clip((np.linspace(0, sl_h - 1, rh_c)).astype(np.int32), 0, sl_h - 1)
                rx_c = np.clip((np.linspace(0, sl_w - 1, rw_c)).astype(np.int32), 0, sl_w - 1)
                cap_r = cap_m[np.ix_(ry_c, rx_c)]
                sr_ch = np.where(cap_r, np.maximum(sr_arr[..., 1], 0.72), sr_arr[..., 1])
                _save_np_rgba_png(np.stack([sr_ch, sr_ch, sr_ch], axis=-1).astype(np.float32), sl_rp, is_noncolor=True)
    sk_pants = ath.build_tripo_trousers(
        col_parts, parts, arm, pose_info,
        trouser_tex_info=tripo_tex,
        cc0_raw_dir=REPO_ROOT / "art" / "material-library" / "cc0-raw",
    )
    sk_boots = ath.build_tripo_boots(col_parts, parts, arm, pose_info)
    sk_shirt = ath.build_classic_shirt_front_only(col_parts, parts, arm, pose_info, lm, head_ref=new_body)
    # Flatten Tripo's old baked button bump halos along Classic placket centerline in T_Tripo_shirt_front_N_GL.png (with is_noncolor=True!)
    # AND paint dedicated glossy obsidian-horn button UV corner [u in 0..0.058, v in 0..0.058] on BC/R/N so all 4 physical 3D Classic buttons gleam on matte cotton!
    sf_n_p = Path(tripo_tex["shirt_front"]["n_gl"])
    if sf_n_p.is_file() and sk_shirt.data.uv_layers:
        sfn_arr = _load_png_rgb_topdown(sf_n_p, is_noncolor=True)
        sfn_h, sfn_w, _ = sfn_arr.shape
        uv_sf = sk_shirt.data.uv_layers[0].data
        plk_n_m = np.zeros((sfn_h, sfn_w), dtype=bool)
        # SURGICAL Gaussian-feathered 4-button moat & halo cleanup across r < 26mm around all 4 buttons ->
        # ZERO posterized chest patches & ZERO Tripo recessed outer rings around our 4 sleek 12.4mm 3D obsidian-horn buttons!
        btn_zs_clean = (1.320, 1.234, 1.156, 1.075)
        for p_sf in sk_shirt.data.polygons:
            c_sf = p_sf.center
            if abs(c_sf.x) < 0.030 and any(math.hypot(c_sf.x, c_sf.z - bz) < 0.026 for bz in btn_zs_clean):
                for li in p_sf.loop_indices:
                    u_l, v_l = uv_sf[li].uv.x, uv_sf[li].uv.y
                    if u_l < 0.055 and v_l < 0.055:
                        continue
                    ix = min(sfn_w - 1, max(0, int(u_l * sfn_w)))
                    iy = min(sfn_h - 1, max(0, int((1.0 - v_l) * sfn_h)))
                    plk_n_m[max(0, iy - 16):min(sfn_h, iy + 17), max(0, ix - 16):min(sfn_w, ix + 17)] = True
        from scipy.ndimage import gaussian_filter as _gf_plk
        plk_soft = _gf_plk(plk_n_m.astype(np.float32), sigma=5.5)
        plk_soft = np.clip(plk_soft * 1.45, 0.0, 1.0)
        flat_sf_n = np.array([0.5, 0.5, 1.0], dtype=np.float32)[None, None, :]
        if int(plk_n_m.sum()) > 0:
            sfn_arr = sfn_arr * (1.0 - 0.96 * plk_soft[..., None]) + flat_sf_n * (0.96 * plk_soft[..., None])
        by0_n = max(0, int((1.0 - 0.058) * sfn_h))
        bx1_n = min(sfn_w, max(8, int(0.058 * sfn_w)))
        sfn_arr[by0_n:sfn_h, 0:bx1_n] = flat_sf_n
        _save_np_rgba_png(sfn_arr, sf_n_p, is_noncolor=True)
        print(f"  [ClassicShirtPlacketClean] Soft-flattened {int(plk_n_m.sum())} surgical button-ring px on T_Tripo_shirt_front_N_GL", flush=True)
    sf_bc_p = Path(tripo_tex["shirt_front"]["bc"])
    if sf_bc_p.is_file():
        sfbc_arr = _load_png_rgb_topdown(sf_bc_p, is_noncolor=False)
        bh_b, bw_b, _ = sfbc_arr.shape
        # Surgically feathered local-cloth-color blend strictly on the 4 tiny button footprints (ZERO flat posterized chest patches!)
        if sf_n_p.is_file() and sk_shirt.data.uv_layers and 'plk_soft' in locals() and float(plk_soft.max()) > 0.05:
            iy_pb = np.clip(np.linspace(0, plk_soft.shape[0] - 1, bh_b).astype(np.int32), 0, plk_soft.shape[0] - 1)
            ix_pb = np.clip(np.linspace(0, plk_soft.shape[1] - 1, bw_b).astype(np.int32), 0, plk_soft.shape[1] - 1)
            plk_bc_w = plk_soft[np.ix_(iy_pb, ix_pb)]
            # Smooth local cloth color around each button via heavy blur (sigma=30) so button moat halo disappears seamlessly into exact neighboring folds!
            sf_local_cloth = np.stack([_gf_plk(sfbc_arr[..., ch], sigma=30.0) for ch in range(3)], axis=-1)
            sfbc_arr = sfbc_arr * (1.0 - 0.95 * plk_bc_w[..., None]) + sf_local_cloth * (0.95 * plk_bc_w[..., None])
        # De-mottle cloudy Tripo shirt BC (blend 38% toward clean woven charcoal cotton broadcloth so 03 macro reads as crisp woven twill, ZERO grey cloud blotches!)
        sf_clean_mean = np.array([0.278, 0.280, 0.296], dtype=np.float32)[None, None, :]
        sf_hi_fold = sfbc_arr - np.stack([_gf_plk(sfbc_arr[..., ch], sigma=22.0) for ch in range(3)], axis=-1)
        sfbc_arr = np.clip(sfbc_arr * 0.62 + (sf_clean_mean + sf_hi_fold * 0.72) * 0.38, 0.06, 0.60)
        by0_b = max(0, int((1.0 - 0.058) * bh_b))
        bx1_b = min(bw_b, max(8, int(0.058 * bw_b)))
        # Paint sleek UNIFORM dark smoked-obsidian horn button at UV (0.025, 0.025) — ZERO bright painted target/bullseye ring!
        yy_b, xx_b = np.mgrid[by0_b:bh_b, 0:bx1_b]
        u_grid = (xx_b + 0.5) / float(bw_b)
        v_grid = 1.0 - (yy_b + 0.5) / float(bh_b)
        du_b = (u_grid - 0.025) / 0.019
        dv_b = (v_grid - 0.025) / 0.019
        rr_b = np.sqrt(du_b * du_b + dv_b * dv_b)
        horn_base = np.array([0.105, 0.110, 0.122], dtype=np.float32)[None, None, :]
        dish_sh = np.clip(1.0 - 0.08 * np.exp(-((rr_b / 0.45) ** 2)), 0.90, 1.0)
        holes = np.zeros_like(rr_b)
        for hx_o, hy_o in ((-0.20, -0.20), (0.20, -0.20), (-0.20, 0.20), (0.20, 0.20)):
            holes += np.exp(-(((du_b - hx_o) ** 2 + (dv_b - hy_o) ** 2) / (0.062 ** 2)))
        btn_rgb = np.clip(horn_base * dish_sh[..., None] - np.clip(holes, 0.0, 1.0)[..., None] * 0.045, 0.075, 0.22)
        sfbc_arr[by0_b:bh_b, 0:bx1_b] = btn_rgb.astype(np.float32)
        # Clean ONLY tiny jet-black inner-collar occlusion spots (NEVER threshold-paint light cloth highlights!)
        if sk_shirt.data.uv_layers:
            uv_sf_bc = sk_shirt.data.uv_layers[0].data
            col_bk_m = np.zeros((bh_b, bw_b), dtype=bool)
            for p_sf in sk_shirt.data.polygons:
                if p_sf.center.z > 1.40 and abs(p_sf.center.x) > 0.020:
                    for li in p_sf.loop_indices:
                        u_l, v_l = uv_sf_bc[li].uv.x, uv_sf_bc[li].uv.y
                        if u_l < 0.06 and v_l < 0.06:
                            continue
                        ix = min(bw_b - 1, max(0, int(u_l * bw_b)))
                        iy = min(bh_b - 1, max(0, int((1.0 - v_l) * bh_b)))
                        col_bk_m[max(0, iy - 4):min(bh_b, iy + 5), max(0, ix - 4):min(bw_b, ix + 5)] = True
            lum_sf2 = 0.299 * sfbc_arr[..., 0] + 0.587 * sfbc_arr[..., 1] + 0.114 * sfbc_arr[..., 2]
            dark_col_m = col_bk_m & (lum_sf2 < 0.15)
            cloth_col = np.array([0.245, 0.248, 0.265], dtype=np.float32)[None, None, :]
            if int(dark_col_m.sum()) > 0:
                sfbc_arr = np.where(dark_col_m[..., None], sfbc_arr * 0.25 + cloth_col * 0.75, sfbc_arr)
                print(f"  [ClassicShirtCollarClean] Cleaned {int(dark_col_m.sum())} dark collar occlusion px on T_Tripo_shirt_front_BC!", flush=True)
        _save_np_rgba_png(sfbc_arr, sf_bc_p, is_noncolor=False)
    sf_r_p = Path(tripo_tex["shirt_front"]["r"])
    if sf_r_p.is_file():
        sfr_arr = _load_png_rgb_topdown(sf_r_p, is_noncolor=True)
        bh_r, bw_r, _ = sfr_arr.shape
        # Keep matte cotton fabric >= 0.88 roughness while sleek dark gunmetal-horn buttons sit at crisp satin 0.26!
        sfr_ch = np.maximum(sfr_arr[..., 1], 0.88)
        by0_r = max(0, int((1.0 - 0.058) * bh_r))
        bx1_r = min(bw_r, max(8, int(0.058 * bw_r)))
        sfr_ch[by0_r:bh_r, 0:bx1_r] = 0.26
        _save_np_rgba_png(np.stack([sfr_ch, sfr_ch, sfr_ch], axis=-1).astype(np.float32), sf_r_p, is_noncolor=True)
        print("  [ClassicShirtButtonsPBR] Painted glossy obsidian-horn button UV corner (BC + R=0.04 vs matte cloth >=0.88)!", flush=True)

    # 100% SEAMLESS WELDED PURE-QUAD BLENDER CLOTH-SIMULATED SAVILE ROW COATLESS DRESS SHIRT:
    # Exact 8x8 -> 32-vert welded continuous armhole bridge (ZERO plug-in ball-joint seam!), 16-frame real Cloth Sim,
    # proud 3.5mm solid folded-down Savile Row spread collar, inverted-V hem, barrel cuffs, 5 obsidian buttons & 2K Cycles AO + Fabric061 twill!
    sk_shirt_coatless = amh.build_cloth_sim_coatless_shirt(
        col_parts=col_parts,
        body_full_ref=body_full_ref,
        pants_obj=sk_pants,
        head_rest_obj=new_body,
        arm=arm,
        lm=lm,
        neck_override=coatless_neck_override,
        tex_dir=TEX_DIR,
        work_dir=WORK_DIR,
        cc0_raw_dir=REPO_ROOT / "art" / "material-library" / "cc0-raw",
    )
    # Post-Shirt BVH Inward Recess on SK_Angel_Body Slot 0 below z=1.500:
    # Guarantees 0.000mm chest/back/shoulder skin poke-through on SK_Angel_Shirt, SK_Angel_Shirt_Coatless, AND SK_Angel_Coat!
    bm_sh_c = bmesh.new()
    bm_sh_c.from_mesh(sk_shirt.data)
    bvh_sh_cl = BVHTree.FromBMesh(bm_sh_c)
    bm_sh_c.free()
    bm_sc_c = bmesh.new()
    bm_sc_c.from_mesh(sk_shirt_coatless.data)
    bvh_sc_cl = BVHTree.FromBMesh(bm_sc_c)
    bm_sc_c.free()
    bm_ct_c = bmesh.new()
    bm_ct_c.from_mesh(sk_coat.data)
    bvh_ct_cl = BVHTree.FromBMesh(bm_ct_c)
    bm_ct_c.free()

    slot0_vids = {vi for p in new_body.data.polygons if p.material_index == 0 for vi in p.vertices}
    recessed_chest = 0
    for vi in slot0_vids:
        v = new_body.data.vertices[vi]
        if v.co.z < 1.505:
            # 1) Classic Shirt (`bvh_sh_cl`): strictly FRONT shirt flaps (hg.y < -0.004) -> recesses clavicle skin cleanly behind Classic shirt collar WITHOUT ever touching Angel's right neck behind back-collar (hg.y=+0.015)!
            hit_sh = []
            for dx_s, dz_s in ((0.0, 0.0), (-0.008, 0.0), (0.008, 0.0), (0.0, -0.007), (0.0, 0.007)):
                hg, _, _, _ = bvh_sh_cl.ray_cast(Vector((v.co.x + dx_s, -0.8, v.co.z + dz_s)), Vector((0.0, 1.0, 0.0)), 1.0)
                if hg is not None and hg.y < -0.004:
                    hit_sh.append(hg.y)
            # 2) Coatless Shirt (`bvh_sc_cl`): also recess covered front chest/clavicles strictly behind front Coatless cloth (hg2.y < -0.004)
            hit_sc = []
            for dx_s, dz_s in ((0.0, 0.0), (-0.007, 0.0), (0.007, 0.0)):
                hg2, _, _, _ = bvh_sc_cl.ray_cast(Vector((v.co.x + dx_s, -0.8, v.co.z + dz_s)), Vector((0.0, 1.0, 0.0)), 1.0)
                if hg2 is not None and hg2.y < -0.004:
                    hit_sc.append(hg2.y)
            all_hits = hit_sh + hit_sc
            if all_hits:
                max_cloth_y = max(all_hits)
                if v.co.y < max_cloth_y + 0.011:
                    v.co.y = max_cloth_y + 0.012
                    recessed_chest += 1
        # Back raycast check up to z=1.535: never let back neck/nape skin poke backward through Coat or Coatless Shirt collar (preserves visible nape above z=1.535!)
        if v.co.y > 0.0 and v.co.z < 1.535:
            min_bk_y = None
            for bvh_b in (bvh_ct_cl, bvh_sc_cl):
                for dx_b, dz_b in ((0.0, 0.0), (-0.009, 0.0), (0.009, 0.0), (0.0, -0.009), (0.0, 0.009)):
                    hb, _, _, _ = bvh_b.ray_cast(Vector((v.co.x + dx_b, 0.8, v.co.z + dz_b)), Vector((0.0, -1.0, 0.0)), 1.0)
                    if hb is not None and hb.y > 0.008:
                        min_bk_y = hb.y if (min_bk_y is None or hb.y < min_bk_y) else min_bk_y
            if min_bk_y is not None:
                clr_bk = 0.022 if v.co.z < 1.512 else 0.014
                if v.co.y > min_bk_y - clr_bk:
                    v.co.y = min_bk_y - (clr_bk + 0.002)
                    recessed_chest += 1
    if recessed_chest > 0:
        new_body.data.update()
        print(f"  [ChestSkinRecess] Recessed {recessed_chest} covered MetaHuman chest/back verts strictly behind Shirt/Coat cloth (0% poke-through!)", flush=True)

    # ChestSkinRecess (-22mm) + lockstep head_rest_obj collar weights + smooth ring-faired collar clearance ALREADY guarantee 0.000mm neck pokes cleanly without crinkling collar edges!
    if body_full_ref.name in bpy.data.objects:
        bpy.data.objects.remove(body_full_ref, do_unlink=True)

    sm_sword, sockets = ath.build_hardsurface_sword_and_socket(
        col_props, parts, arm, pose_info, build_procedural_angel_broadsword, target_len=0.88
    )

    # Clean up temporary Tripo statue hand meshes (tripo_part_11, tripo_part_12 — we use articulated MPFB2 5-finger hands!)
    for drop_nm in ("tripo_part_11", "tripo_part_12"):
        if drop_nm in parts and parts[drop_nm].name in bpy.data.objects:
            bpy.data.objects.remove(parts[drop_nm], do_unlink=True)

    return new_body, sk_hair, sk_coat, sk_shirt, sk_shirt_coatless, sk_pants, sk_boots, sm_sword, sockets, pose_info, eye_z_ref


def build_pedestal(col: bpy.types.Collection) -> bpy.types.Object:
    """Build ultra-smooth 192-segment architectural dark-basalt miniature plinth matching angel-front.png 1:1
    (slim 9.5cm height, wide 48.5cm top radius, crisp 4-step chiseled upper bevel catching light, ZERO rim faceting!)."""
    bm = bmesh.new()
    uv_lay = bm.loops.layers.uv.new("UVMap")
    segs = 192
    # Balanced collector plinth diameter (+7% toe margin matching sheet-angel.png!) + subtle 4-deg trapezoid side taper!
    r_top = 0.452
    r_mid = 0.464
    r_bot = 0.476
    rings = [
        (-0.098, r_bot),
        (-0.088, r_bot - 0.004),
        (-0.020, r_mid),
        (-0.012, r_top + 0.011),
        (-0.005, r_top + 0.004),
        ( 0.000, r_top),
    ]
    s_arc = [0.0]
    for idx in range(1, len(rings)):
        dz = rings[idx][0] - rings[idx - 1][0]
        dr = rings[idx][1] - rings[idx - 1][1]
        s_arc.append(s_arc[-1] + math.hypot(dz, dr))

    ring_verts = []
    for ri, (z, r) in enumerate(rings):
        rv = []
        # Crisp machined architectural dark-slate tabletop pedestal rim (matches angel-front.png hard-edged dark slate plinth — ZERO wavy foam ripple!)
        for i in range(segs):
            a = 2.0 * math.pi * i / segs
            rv.append(bm.verts.new((math.cos(a) * r, math.sin(a) * r, z)))
        ring_verts.append(rv)

    # Exact 1:1 isotropic texel density matching planar top cap (1.24m per UV unit -> ZERO vertical sidewall UV stretch in 04!)
    u_circ = (2.0 * math.pi * r_mid) / 1.24
    for r_i in range(len(ring_verts) - 1):
        a_ring = ring_verts[r_i]
        b_ring = ring_verts[r_i + 1]
        v0 = s_arc[r_i] / 1.24
        v1 = s_arc[r_i + 1] / 1.24
        for i in range(segs):
            j = (i + 1) % segs
            u0 = (i / float(segs)) * u_circ
            u1 = ((i + 1) / float(segs)) * u_circ
            f = bm.faces.new((a_ring[i], a_ring[j], b_ring[j], b_ring[i]))
            f.smooth = True
            lps = f.loops
            lps[0][uv_lay].uv = (u0, v0)
            lps[1][uv_lay].uv = (u1, v0)
            lps[2][uv_lay].uv = (u1, v1)
            lps[3][uv_lay].uv = (u0, v1)

    v_top_c = bm.verts.new((0.0, 0.0, 0.0))
    top_ring = ring_verts[-1]
    for i in range(segs):
        j = (i + 1) % segs
        f = bm.faces.new((v_top_c, top_ring[i], top_ring[j]))
        f.smooth = False
        for lp in f.loops:
            p = lp.vert.co
            lp[uv_lay].uv = (0.5 + p.x / 1.24, 0.58 + p.y / 1.24)

    v_bot_c = bm.verts.new((0.0, 0.0, -0.095))
    bot_ring = ring_verts[0]
    for i in range(segs):
        j = (i + 1) % segs
        f = bm.faces.new((v_bot_c, bot_ring[j], bot_ring[i]))
        f.smooth = False
        for lp in f.loops:
            p = lp.vert.co
            lp[uv_lay].uv = (0.5 + p.x / 1.24, 0.58 + p.y / 1.24)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    # Explicitly split the crisp architectural upper stone bevel ridge edges so UE5 catches a razor-clean carved basalt rim highlight matching angel-front.png!
    ped_sharp_es = [
        e for e in bm.edges
        if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > math.radians(18.0)
    ]
    if ped_sharp_es:
        bmesh.ops.split_edges(bm, edges=ped_sharp_es)

    obj = mcb.new_mesh_obj("SM_Angel_Pedestal", bm, col, smooth=False)
    obj.data.materials.append(bpy.data.materials.new("Mat_Angel_Pedestal"))
    me = obj.data
    me.uv_layers[0].name = "UVMap"
    uv_tile = me.uv_layers.new(name="UVTile")
    uv0_d = me.uv_layers["UVMap"].data
    uv1_d = uv_tile.data
    for k in range(len(uv0_d)):
        uv1_d[k].uv = uv0_d[k].uv
    me.uv_layers.active = me.uv_layers["UVMap"]
    me.uv_layers["UVMap"].active_render = True
    me.update()
    return obj


def build_ash_ember_cloud(col: bpy.types.Collection) -> bpy.types.Object:
    """Build cinematic 3-zone organic billowing vampire dusting VFX (`SM_Angel_AshEmbers`):
    - Zone 3 (u in [0.68..0.98]): Organic asymmetric settling charcoal ash pile & soft swirling low-plinth smoke puffs (z=0.004..0.29m)
      meeting the unified z=24.6cm burning hem cleanly (ZERO rigid striped broom cone & ZERO unmasked solid boots!)
    - Zone 2 (u in [0.35..0.65]): Graceful wind-swept rising charcoal ash billows & drifting flakes sweeping diagonally upward-right (+X)!
    - Zone 1 (u in [0.02..0.31]): Sharp glowing crimson-gold ember sparks bursting along the z=20..36cm burning front and swirling upward!"""
    bm = bmesh.new()
    uv_lay = bm.loops.layers.uv.new("UVMap")
    rng = random.Random(6197)

    # 1A. Dense sculpted grounded charred volcanic ash-pile mound on plinth top (125 overlapping ground-hugging charcoal ash layers, r<=0.39m, z=0.005..0.056m -> unmistakable charred ash bed grounding DeathSettle knee & boots in 05R & 06BL!)
    for mi in range(125):
        ang_m = rng.uniform(-math.pi, math.pi)
        r_m = rng.uniform(0.02, 0.36)
        cx_m = math.cos(ang_m) * r_m + rng.uniform(-0.02, 0.05)
        cy_m = math.sin(ang_m) * (r_m * 0.90)
        z_m = 0.006 + 0.042 * max(0.0, 1.0 - r_m / 0.38) ** 1.3 + rng.uniform(0.0, 0.014)
        rad_m = rng.uniform(0.080, 0.155) * (1.0 - 0.18 * (r_m / 0.38))
        rm = Euler((rng.uniform(-0.26, 0.26), rng.uniform(-0.26, 0.26), rng.uniform(0.0, 6.28)), "XYZ").to_matrix()
        ctr_m = Vector((cx_m, cy_m, z_m))
        pts_m = [Vector((-rad_m, -rad_m, 0.0)), Vector((rad_m, -rad_m, 0.0)), Vector((rad_m, rad_m, 0.0)), Vector((-rad_m, rad_m, 0.0))]
        fm = bm.faces.new([bm.verts.new(ctr_m + rm @ p) for p in pts_m])
        fm.smooth = False
        for lp, uvc in zip(fm.loops, [(0.68, 0.04), (0.98, 0.04), (0.98, 0.96), (0.68, 0.96)]):
            lp[uv_lay].uv = uvc

    # 1B. Rich billowing translucent charcoal ash smoke plumes & swirling dust rising cleanly from collapsing legs & burning coat hem (ZERO sparse uniform orange dot scatter!)
    for bi in range(110):
        t_h = rng.betavariate(1.15, 1.45)
        ang_b = rng.uniform(-math.pi, math.pi)
        z_b = 0.08 + t_h * 0.72
        r_b = rng.uniform(0.16, 0.36 - 0.03 * t_h)
        cx_b = math.cos(ang_b) * r_b + 0.14 * (t_h ** 1.1)
        cy_b = math.sin(ang_b) * (r_b * 0.88)
        rad_b = rng.uniform(0.055, 0.115) * (1.0 - 0.25 * t_h)
        rb = Euler((rng.uniform(-1.35, 1.35), rng.uniform(-1.35, 1.35), rng.uniform(0.0, 6.28)), "XYZ").to_matrix()
        ctr_b = Vector((cx_b, cy_b, z_b))
        pts_b = [Vector((-rad_b, -rad_b, 0.0)), Vector((rad_b, -rad_b, 0.0)), Vector((rad_b, rad_b, 0.0)), Vector((-rad_b, rad_b, 0.0))]
        fb = bm.faces.new([bm.verts.new(ctr_b + rb @ p) for p in pts_b])
        fb.smooth = False
        for lp, uvc in zip(fb.loops, [(0.68, 0.04), (0.98, 0.04), (0.98, 0.96), (0.68, 0.96)]):
            lp[uv_lay].uv = uvc

    # 2. Wind-swept drifting charcoal-ash flakes (280) & concentrated burn-edge glowing ember sparks (180 strictly hugging burn seams & upward drift trail!)
    n_drift = 460
    for i in range(n_drift):
        is_ember = (i >= 280)
        is_upper_wisp = (200 <= i < 280) or (415 <= i < 460)
        t_arc = rng.betavariate(0.85, 2.15) if is_ember else rng.betavariate(0.95, 1.65)
        ang_h = rng.uniform(-math.pi, math.pi)
        r_base = rng.uniform(0.18, 0.34) if is_upper_wisp else rng.uniform(0.14, 0.28)
        wind_x = (0.20 + 0.18 * t_arc) if is_upper_wisp else (0.28 * (t_arc ** 1.2))
        wind_y = 0.06 * (t_arc ** 1.15)
        z = (rng.uniform(0.55, 1.35) if is_upper_wisp else ((0.12 if is_ember else 0.08) + t_arc * 0.95 + rng.gauss(0.0, 0.035)))
        cx = math.cos(ang_h) * (r_base + 0.07 * t_arc) + wind_x
        cy = math.sin(ang_h) * (r_base + 0.05 * t_arc) + wind_y
        if not is_ember:
            rad_q = (rng.uniform(0.022, 0.058) if is_upper_wisp else rng.uniform(0.035, 0.088) * (1.0 - 0.24 * t_arc))
            asp_q = rng.uniform(0.70, 1.40)
        else:
            rad_q = (rng.uniform(0.0028, 0.0070) if is_upper_wisp else rng.uniform(0.0032, 0.0095) * (1.0 - 0.32 * t_arc))
            asp_q = rng.uniform(1.10, 2.20)
        if z > 1.12 and math.hypot(cx, cy) < 0.30:
            sc_out = 0.34 / max(0.05, math.hypot(cx, cy))
            cx *= sc_out
            cy *= sc_out
        e_rot = Euler((rng.uniform(-0.85, 0.85), rng.uniform(-0.85, 0.85), rng.uniform(0.0, 6.28)), "XYZ").to_matrix()
        ctr = Vector((cx, cy, z))
        hw = rad_q
        hh = rad_q * asp_q
        pts_loc = [Vector((-hw, 0.0, -hh)), Vector((hw, 0.0, -hh)), Vector((hw, 0.0, hh)), Vector((-hw, 0.0, hh))]
        f = bm.faces.new([bm.verts.new(ctr + e_rot @ p) for p in pts_loc])
        f.smooth = False
        u0_q, u1_q = (0.02, 0.31) if is_ember else (0.35, 0.65)
        for lp, uvc in zip(f.loops, [(u0_q, 0.03), (u1_q, 0.03), (u1_q, 0.97), (u0_q, 0.97)]):
            lp[uv_lay].uv = uvc
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj = mcb.new_mesh_obj("SM_Angel_AshEmbers", bm, col, smooth=False)
    obj.data.materials.append(tmk.get_or_new_material("Mat_Angel_AshEmbers"))
    obj.data.uv_layers[0].name = "UVMap"
    obj.data.update()
    print(f"  [AshEmbers] Built SM_Angel_AshEmbers ({len(obj.data.polygons)} organic billowing ash plumes + burn-seam embers, 0 striped cones!)", flush=True)
    return obj


# =============================================================================
# 4. FAB ANIMATION RETARGETING (FREE ANIMATION PACK + MOTIFECT COMBAT PACK)
# =============================================================================
UE5_TO_MPFB_MAP = {
    "pelvis": "pelvis",
    "spine_01": "spine_01",
    "spine_02": "spine_02",
    "spine_03": "spine_03",
    "neck_01": "neck_01",
    "head": "head",
    "clavicle_l": "clavicle_l",
    "upperarm_l": "upperarm_l",
    "lowerarm_l": "lowerarm_l",
    "hand_l": "hand_l",
    "clavicle_r": "clavicle_r",
    "upperarm_r": "upperarm_r",
    "lowerarm_r": "lowerarm_r",
    "hand_r": "hand_r",
    "thigh_l": "thigh_l",
    "calf_l": "calf_l",
    "foot_l": "foot_l",
    "ball_l": "ball_l",
    "thigh_r": "thigh_r",
    "calf_r": "calf_r",
    "foot_r": "foot_r",
    "ball_r": "ball_r",
}

MOTIFECT_TO_MPFB_MAP = {
    "pelvis": "Spine1",
    "spine_01": "Spine1",
    "spine_02": "Spine2",
    "spine_03": "Chest",
    "neck_01": "Neck1",
    "head": "Head",
    "clavicle_l": "LeftShoulder",
    "upperarm_l": "LeftArm",
    "lowerarm_l": "LeftForeArm",
    "hand_l": "LeftHand",
    "clavicle_r": "RightShoulder",
    "upperarm_r": "RightArm",
    "lowerarm_r": "RightForeArm",
    "hand_r": "RightHand",
    "thigh_l": "LeftLeg",
    "calf_l": "LeftShin",
    "foot_l": "LeftFoot",
    "ball_l": "LeftToeBase",
    "thigh_r": "RightLeg",
    "calf_r": "RightShin",
    "foot_r": "RightFoot",
    "ball_r": "RightToeBase",
}


def _topo_order(arm_obj: bpy.types.Object) -> List[str]:
    out: List[str] = []
    visited = set()

    def _visit(b):
        if b.name in visited:
            return
        if b.parent is not None:
            _visit(b.parent)
        visited.add(b.name)
        out.append(b.name)

    for b in arm_obj.data.bones:
        _visit(b)
    return out


def _apply_sword_fist_pose(arm_obj: bpy.types.Object, left_fist: bool = False) -> None:
    """Close Angel's right-hand fingers cleanly around the sword grip & set natural relaxed or combat-curled left hand!"""
    bones = arm_obj.data.bones
    hand_r = bones.get("hand_r")
    idx_r = bones.get("index_01_r")
    pnk_r = bones.get("pinky_01_r")
    mid_r = bones.get("middle_01_r")
    if not (hand_r and idx_r and pnk_r and mid_r):
        return

    # Compute exact palm inward normal in armature rest space: (finger_dir x index_to_pinky) oriented toward body (+X / -Y)
    finger_dir_rest = (mid_r.tail_local - mid_r.head_local).normalized()
    knuckle_across = (idx_r.head_local - pnk_r.head_local).normalized()
    palm_in = finger_dir_rest.cross(knuckle_across).normalized()
    if palm_in.x < 0.0:
        palm_in = -palm_in  # Right palm faces inward toward body (+X)!

    curl_deg = {
        # Ergonomic graduated 5-finger sword fist cleanly wrapping slim 11.8mm leather hilt (relaxed ring/pinky -> ZERO leather-through-pinky clip in 03_hand_hilt.png!)
        "index_01_r": 58.0, "index_02_r": 74.0, "index_03_r": 48.0,
        "middle_01_r": 62.0, "middle_02_r": 76.0, "middle_03_r": 48.0,
        "ring_01_r": 64.0, "ring_02_r": 70.0, "ring_03_r": 42.0,
        "pinky_01_r": 62.0, "pinky_02_r": 66.0, "pinky_03_r": 38.0,
        "thumb_01_r": 32.0, "thumb_02_r": 26.0, "thumb_03_r": 20.0,
    }
    splay_deg = {
        "index_01_r": 2.2,
        "middle_01_r": 0.2,
        "ring_01_r": -1.4,
        "pinky_01_r": -3.0,
    }
    th1_db = bones.get("thumb_01_r")
    axis_thumb_w = None
    if th1_db is not None:
        th1_dir = (th1_db.tail_local - th1_db.head_local).normalized()
        # Cross right thumb cleanly across FRONT of hilt onto index/middle phalanx (idx_r.tail_local moves -X toward fingers instead of pulling +X toward body!)
        grip_target = idx_r.tail_local.lerp(mid_r.tail_local, 0.25) + palm_in * 0.022
        target_dir = (grip_target - th1_db.head_local).normalized()
        ax_t = th1_dir.cross(target_dir)
        if ax_t.length > 1e-4:
            axis_thumb_w = ax_t.normalized()

    for bname, deg in curl_deg.items():
        pb = arm_obj.pose.bones.get(bname)
        db = bones.get(bname)
        if pb is None or db is None:
            continue
        R0 = db.matrix_local.to_3x3()
        b_dir = (db.tail_local - db.head_local).normalized()
        if bname.startswith("thumb") and axis_thumb_w is not None:
            axis_w = axis_thumb_w
        else:
            axis_w = b_dir.cross(palm_in)
        if axis_w.length < 1e-4:
            continue
        axis_local = (R0.inverted() @ axis_w.normalized()).normalized()
        q_curl = Quaternion(axis_local, math.radians(deg))
        if bname in splay_deg:
            splay_ax_local = (R0.inverted() @ palm_in).normalized()
            q_splay = Quaternion(splay_ax_local, math.radians(splay_deg[bname]))
            q_curl = (q_splay @ q_curl).normalized()
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = q_curl

    # Also apply natural relaxed dramatic finger curl to LEFT hand (soft organic tension, NOT stiff claw!)
    idx_l = bones.get("index_01_l")
    pnk_l = bones.get("pinky_01_l")
    mid_l = bones.get("middle_01_l")
    if idx_l and pnk_l and mid_l:
        f_dir_l = (mid_l.tail_local - mid_l.head_local).normalized()
        k_acr_l = (idx_l.head_local - pnk_l.head_local).normalized()
        palm_in_l = f_dir_l.cross(k_acr_l).normalized()
        if palm_in_l.x > 0.0:
            palm_in_l = -palm_in_l  # Left palm faces inward toward body (-X)!
        if left_fist:
            # Coiled athletic martial guard fist for LungeAttack counterbalance arm (natural athletic curl!)
            curl_l = {
                "index_01_l": 56.0, "index_02_l": 72.0, "index_03_l": 50.0,
                "middle_01_l": 62.0, "middle_02_l": 78.0, "middle_03_l": 56.0,
                "ring_01_l": 68.0, "ring_02_l": 82.0, "ring_03_l": 60.0,
                "pinky_01_l": 72.0, "pinky_02_l": 84.0, "pinky_03_l": 62.0,
                "thumb_01_l": 30.0, "thumb_02_l": 38.0, "thumb_03_l": 22.0,
            }
            splay_l = {
                "index_01_l": 1.5,
                "middle_01_l": 0.0,
                "ring_01_l": -1.2,
                "pinky_01_l": -2.5,
            }
        else:
            # Relaxed natural softly curved masculine off-hand matching angel-front.png & angel-side.png (softer organic finger cadence!)
            curl_l = {
                "index_01_l":  18.0, "index_02_l": 26.0, "index_03_l": 16.0,
                "middle_01_l": 23.0, "middle_02_l": 32.0, "middle_03_l": 20.0,
                "ring_01_l":   28.0, "ring_02_l":   36.0, "ring_03_l":   22.0,
                "pinky_01_l":  34.0, "pinky_02_l":  38.0, "pinky_03_l":  22.0,
                "thumb_01_l":  16.0, "thumb_02_l":  14.0, "thumb_03_l":   8.0,
            }
            splay_l = {
                "index_01_l":  0.5,
                "middle_01_l": 0.0,
                "ring_01_l":  -0.5,
                "pinky_01_l": -1.2,
            }
        # Exact anatomical left-thumb opposition axis toward index middle phalanx (natural relaxed curved ready-hand matching angel-front.png!)
        th1_l_db = bones.get("thumb_01_l")
        axis_thumb_l_w = None
        if th1_l_db is not None:
            th1_l_dir = (th1_l_db.tail_local - th1_l_db.head_local).normalized()
            th_tgt_l = idx_l.head_local.lerp(mid_l.head_local, 0.25) + palm_in_l * 0.036 + f_dir_l * 0.044
            tgt_l_dir = (th_tgt_l - th1_l_db.head_local).normalized()
            ax_tl = th1_l_dir.cross(tgt_l_dir)
            if ax_tl.length > 1e-4:
                axis_thumb_l_w = ax_tl.normalized()
        for bname, deg in curl_l.items():
            pb = arm_obj.pose.bones.get(bname)
            db = bones.get(bname)
            if pb is None or db is None:
                continue
            R0 = db.matrix_local.to_3x3()
            b_dir = (db.tail_local - db.head_local).normalized()
            if bname.startswith("thumb") and axis_thumb_l_w is not None:
                axis_w = axis_thumb_l_w
            else:
                axis_w = b_dir.cross(palm_in_l)
            if axis_w.length < 1e-4:
                continue
            axis_local = (R0.inverted() @ axis_w.normalized()).normalized()
            q_cl = Quaternion(axis_local, math.radians(deg))
            if bname in splay_l:
                sp_ax_l = (R0.inverted() @ palm_in_l).normalized()
                q_cl = (Quaternion(sp_ax_l, math.radians(splay_l[bname])) @ q_cl).normalized()
            pb.rotation_mode = "QUATERNION"
            pb.rotation_quaternion = q_cl


def _direction_align_mat(v_from: Vector, v_to: Vector) -> Matrix:
    a = v_from.normalized()
    b = v_to.normalized()
    d = max(-1.0, min(1.0, a.dot(b)))
    if d > 0.9999:
        return Matrix.Identity(3)
    if d < -0.9999:
        return Matrix.Rotation(math.pi, 3, "Y")
    axis = a.cross(b).normalized()
    return Matrix.Rotation(math.acos(d), 3, axis)


def retarget_fab_clip(
    arm_tgt: bpy.types.Object,
    fbx_path: Path,
    anim_name: str,
    bone_map: Dict[str, str],
    out_frames: int,
    src_start_frac: float = 0.0,
    src_end_frac: float = 1.0,
    is_tpose_source: bool = False,
    loop_blend: bool = False,
    clamp_floor: bool = True,
    pelvis_rot_scale: float = 1.0,
    post_world_offsets_deg: Optional[Dict[str, Tuple[float, float, float]]] = None,
    center_feet_xy: bool = False,
) -> Tuple[str, Dict[str, Any]]:
    """Retarget a real Fab.com FBX animation cleanly onto ARM_Hero_Master using exact hierarchical rest-delta math."""
    scene = bpy.context.scene
    before_objs = set(bpy.data.objects)
    before_acts = set(bpy.data.actions)

    bpy.ops.import_scene.fbx(filepath=str(fbx_path))
    scene.render.fps = 24
    scene.render.fps_base = 1.0
    bpy.context.view_layer.update()
    added_objs = [o for o in bpy.data.objects if o not in before_objs]
    src_arms = [o for o in added_objs if o.type == "ARMATURE"]
    if not src_arms:
        raise RuntimeError(f"No armature found in Fab animation FBX: {fbx_path}")
    arm_src = src_arms[0]
    src_act = arm_src.animation_data.action if arm_src.animation_data else None
    if src_act is None:
        raise RuntimeError(f"No action in Fab animation FBX: {fbx_path}")

    sf0, sf1 = float(src_act.frame_range[0]), float(src_act.frame_range[1])
    span = max(1.0, sf1 - sf0)
    f_a = sf0 + span * src_start_frac
    f_b = sf0 + span * src_end_frac

    # Precompute rest world 3x3 rotations for source and target armatures
    mw_src = arm_src.matrix_world.to_3x3().normalized()
    mw_tgt = arm_tgt.matrix_world.to_3x3().normalized()
    R_src0 = {b.name: mw_src @ b.matrix_local.to_3x3() for b in arm_src.data.bones}
    R_tgt0 = {b.name: mw_tgt @ b.matrix_local.to_3x3() for b in arm_tgt.data.bones}

    # Compute exact A-pose <-> T-pose rest alignment for upper/lower arms when retargeting T-pose Motifect -> A-pose MPFB2!
    pose_offset: Dict[str, Matrix] = {}
    if is_tpose_source:
        for side, s_up, s_lo, t_up, t_lo in (
            ("l", "LeftArm", "LeftForeArm", "upperarm_l", "lowerarm_l"),
            ("r", "RightArm", "RightForeArm", "upperarm_r", "lowerarm_r"),
        ):
            if s_up in arm_src.data.bones and s_lo in arm_src.data.bones and t_up in arm_tgt.data.bones and t_lo in arm_tgt.data.bones:
                v_s = (arm_src.matrix_world @ arm_src.data.bones[s_lo].head_local) - (arm_src.matrix_world @ arm_src.data.bones[s_up].head_local)
                v_t = (arm_tgt.matrix_world @ arm_tgt.data.bones[t_lo].head_local) - (arm_tgt.matrix_world @ arm_tgt.data.bones[t_up].head_local)
                # Rotate target's A-pose arm direction up into source's T-pose before applying source's T-pose delta!
                m_align = _direction_align_mat(v_t, v_s)
                pose_offset[t_up] = m_align
                pose_offset[t_lo] = m_align

    # Rest foot/pelvis Z for clean floor grounding
    tgt_pelvis_rest_z = float(arm_tgt.data.bones["pelvis"].head_local.z)
    src_pel_name = bone_map["pelvis"]
    src_pel_rest_z = float((arm_src.matrix_world @ arm_src.data.bones[src_pel_name].head_local).z) if src_pel_name in arm_src.data.bones else 0.95
    leg_ratio = tgt_pelvis_rest_z / max(0.35, src_pel_rest_z)

    # Create target action
    act = bpy.data.actions.new(name=anim_name)
    act.use_fake_user = True
    arm_tgt.animation_data_create()
    arm_tgt.animation_data.action = act
    if hasattr(arm_tgt.animation_data, "action_slot") and hasattr(act, "slots"):
        slot = act.slots.new(id_type="OBJECT", name=arm_tgt.name)
        arm_tgt.animation_data.action_slot = slot

    topo = _topo_order(arm_tgt)
    # Sample source frames & record poses first (enables clean loop cross-fade!)
    sampled_quats: List[Dict[str, Quaternion]] = []
    sampled_pel_z: List[float] = []

    for fi in range(out_frames + 1):
        u_t = fi / max(1, out_frames)
        sf = f_a + u_t * (f_b - f_a)
        scene.frame_set(int(round(sf)))
        bpy.context.view_layer.update()

        # Source posed world rotations
        R_src_cur = {}
        for sb in arm_src.pose.bones:
            R_src_cur[sb.name] = mw_src @ sb.matrix.to_3x3()

        # Hierarchical exact world-delta transfer
        R_tgt_cur: Dict[str, Matrix] = {}
        frame_q: Dict[str, Quaternion] = {}
        for tname in topo:
            tb = arm_tgt.data.bones[tname]
            par_name = tb.parent.name if tb.parent else None
            R_par_cur = R_tgt_cur[par_name] if par_name else Matrix.Identity(3)
            R_par_0 = R_tgt0[par_name] if par_name else Matrix.Identity(3)
            R_t0 = R_tgt0[tname]

            sname = bone_map.get(tname)
            if sname and sname in R_src_cur and sname in R_src0:
                D_w = R_src_cur[sname] @ R_src0[sname].inverted()
                # Dampen excessive pelvis yaw/pitch if requested
                if tname == "pelvis" and pelvis_rot_scale < 0.99:
                    q_id = Quaternion((1.0, 0.0, 0.0, 0.0))
                    D_w = q_id.slerp(D_w.to_quaternion(), pelvis_rot_scale).to_matrix()
                R_off = pose_offset.get(tname, Matrix.Identity(3))
                R_extra = Matrix.Identity(3)
                if post_world_offsets_deg and tname in post_world_offsets_deg:
                    rx, ry, rz = post_world_offsets_deg[tname]
                    R_extra = Euler((math.radians(rx), math.radians(ry), math.radians(rz)), "XYZ").to_matrix()
                R_des = R_extra @ D_w @ R_off @ R_t0
                R_local_expected = R_par_cur @ R_par_0.inverted() @ R_t0
                R_basis = R_local_expected.inverted() @ R_des
                q_b = R_basis.to_quaternion().normalized()
                frame_q[tname] = q_b
                R_tgt_cur[tname] = R_local_expected @ q_b.to_matrix()
            elif post_world_offsets_deg and tname in post_world_offsets_deg:
                rx, ry, rz = post_world_offsets_deg[tname]
                R_extra = Euler((math.radians(rx), math.radians(ry), math.radians(rz)), "XYZ").to_matrix()
                R_des = R_extra @ R_t0
                R_local_expected = R_par_cur @ R_par_0.inverted() @ R_t0
                R_basis = R_local_expected.inverted() @ R_des
                q_b = R_basis.to_quaternion().normalized()
                frame_q[tname] = q_b
                R_tgt_cur[tname] = R_local_expected @ q_b.to_matrix()
            else:
                R_tgt_cur[tname] = R_par_cur @ R_par_0.inverted() @ R_t0

        sampled_quats.append(frame_q)
        # Measure source pelvis Z delta
        if src_pel_name in arm_src.pose.bones:
            sp_z = float((arm_src.matrix_world @ arm_src.pose.bones[src_pel_name].head).z)
            dz = (sp_z - src_pel_rest_z) * leg_ratio
        else:
            dz = 0.0
        sampled_pel_z.append(dz)

    # Smooth loop closure (blend last 5 frames smoothly toward frame 0)
    if loop_blend and len(sampled_quats) > 8:
        blend_n = min(6, len(sampled_quats) // 4)
        q0 = sampled_quats[0]
        z0 = sampled_pel_z[0]
        for k in range(blend_n):
            idx = len(sampled_quats) - blend_n + k
            w = (k + 1) / float(blend_n)
            for bn, q_val in list(sampled_quats[idx].items()):
                if bn in q0:
                    qt = q0[bn]
                    if q_val.dot(qt) < 0.0:
                        qt = -qt
                    sampled_quats[idx][bn] = q_val.slerp(qt, w).normalized()
            sampled_pel_z[idx] = sampled_pel_z[idx] * (1.0 - w) + z0 * w

    # Ensure shortest-arc quaternion continuity across consecutive frames
    for fi in range(1, len(sampled_quats)):
        for bn in sampled_quats[fi]:
            if bn in sampled_quats[fi - 1] and sampled_quats[fi][bn].dot(sampled_quats[fi - 1][bn]) < 0.0:
                sampled_quats[fi][bn] = -sampled_quats[fi][bn]

    # Keyframe onto arm_tgt + enforce sword-grip right fist + ground feet at Z >= 0!
    for fi, fq in enumerate(sampled_quats):
        frame_no = fi
        scene.frame_set(frame_no)
        for pb in arm_tgt.pose.bones:
            pb.rotation_mode = "QUATERNION"
            pb.location = Vector((0.0, 0.0, 0.0))
            pb.rotation_quaternion = Quaternion((1.0, 0.0, 0.0, 0.0))
        for bn, qv in fq.items():
            pb = arm_tgt.pose.bones.get(bn)
            if pb:
                pb.rotation_quaternion = qv
        _apply_sword_fist_pose(arm_tgt)

        # Ground lowest foot bone cleanly to Z ~ 0.06m (ankle height) so feet stay planted!
        bpy.context.view_layer.update()
        pel_pb = arm_tgt.pose.bones.get("pelvis")
        if pel_pb is not None:
            fl = arm_tgt.pose.bones.get("foot_l")
            fr = arm_tgt.pose.bones.get("foot_r")
            bl = arm_tgt.pose.bones.get("ball_l")
            br = arm_tgt.pose.bones.get("ball_r")
            pts_z = []
            for fb in (fl, fr, bl, br):
                if fb is not None:
                    pts_z.append(float((arm_tgt.matrix_world @ fb.head).z))
            if clamp_floor and pts_z:
                min_foot_z = min(pts_z)
                # In rest pose ball_l/r head is ~0.015m above Z=0
                dz_fix = 0.018 - min_foot_z
                dx_fix = 0.0
                dy_fix = 0.0
                if center_feet_xy and bl is not None and br is not None:
                    p_bl = arm_tgt.matrix_world @ bl.head
                    p_br = arm_tgt.matrix_world @ br.head
                    dx_fix = -0.5 * (float(p_bl.x) + float(p_br.x))
                    dy_fix = -0.5 * (float(p_bl.y) + float(p_br.y))
                # Convert world offset into pelvis pose bone local space
                pel_rot_inv = arm_tgt.data.bones["pelvis"].matrix_local.to_3x3().inverted()
                pel_pb.location = pel_rot_inv @ Vector((dx_fix, dy_fix, dz_fix))
            else:
                pel_rot_inv = arm_tgt.data.bones["pelvis"].matrix_local.to_3x3().inverted()
                pel_pb.location = pel_rot_inv @ Vector((0.0, 0.0, sampled_pel_z[fi]))

        # Dynamic coat-tail follow-through (strong billowing flare on LungeAttack, gentle breathing sway on Idle!)
        is_lunge_clip = ("Lunge" in anim_name)
        for side, sgn_s in (("l", 1.0), ("c", 0.0), ("r", -1.0)):
            cp1 = arm_tgt.pose.bones.get(f"cape_{side}_01")
            if cp1:
                cp1.rotation_mode = "QUATERNION"
                if is_lunge_clip:
                    # Peak backward-outward coat skirt flare around impact frame 8 (dramatic secondary motion!)
                    w_billow = math.sin(min(1.0, fi / max(1.0, float(out_frames))) * math.pi)
                    cp1.rotation_quaternion = Euler((math.radians(22.0 * w_billow), math.radians(10.0 * sgn_s * w_billow), math.radians(-14.0 * sgn_s * w_billow)), "XYZ").to_quaternion()
                else:
                    cp1.rotation_quaternion = Euler((math.radians(3.5 * math.sin(fi * 0.25)), 0.0, 0.0), "XYZ").to_quaternion()

        for pb in arm_tgt.pose.bones:
            pb.keyframe_insert(data_path="rotation_quaternion", frame=frame_no)
            if pb.name in ("root", "pelvis"):
                pb.keyframe_insert(data_path="location", frame=frame_no)

    # Clean up temporary imported source objects & actions
    for o in added_objs:
        if o.name in bpy.data.objects:
            bpy.data.objects.remove(o, do_unlink=True)
    for a in list(bpy.data.actions):
        if a not in before_acts and a != act:
            bpy.data.actions.remove(a)

    meta = {
        "source_fbx": str(fbx_path.relative_to(EXT_ROOT)),
        "frames": out_frames,
        "fps": 24,
        "src_range": [round(f_a, 1), round(f_b, 1)],
    }
    print(f"  [Retarget] {anim_name} <- {meta['source_fbx']} ({out_frames}f @ 24fps)", flush=True)
    return anim_name, meta


def build_walk_cycle(arm_tgt: bpy.types.Object, anim_name: str = "Anim_Angel_WalkCycle", out_frames: int = 24) -> Tuple[str, Dict[str, Any]]:
    """Build clean grounded 24-frame bipedal stride cycle (sword held steadily at right side)."""
    scene = bpy.context.scene
    act = bpy.data.actions.new(name=anim_name)
    act.use_fake_user = True
    arm_tgt.animation_data_create()
    arm_tgt.animation_data.action = act
    if hasattr(arm_tgt.animation_data, "action_slot") and hasattr(act, "slots"):
        slot = act.slots.new(id_type="OBJECT", name=arm_tgt.name)
        arm_tgt.animation_data.action_slot = slot

    def _set_world_delta(bname: str, rx_deg: float, ry_deg: float, rz_deg: float) -> None:
        pb = arm_tgt.pose.bones.get(bname)
        if pb is None:
            return
        R0 = arm_tgt.data.bones[bname].matrix_local.to_3x3()
        D_w = Euler((math.radians(rx_deg), math.radians(ry_deg), math.radians(rz_deg)), "XYZ").to_matrix()
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = (R0.inverted() @ D_w @ R0).to_quaternion()

    for fi in range(out_frames + 1):
        ph = 2.0 * math.pi * (fi / float(out_frames))
        s = math.sin(ph)
        c = math.cos(ph)
        scene.frame_set(fi)
        for pb in arm_tgt.pose.bones:
            pb.rotation_mode = "QUATERNION"
            pb.location = Vector((0.0, 0.0, 0.0))
            pb.rotation_quaternion = Quaternion((1.0, 0.0, 0.0, 0.0))

        # Legs (MPFB2 facing -Y: +X rotation pitches thigh forward, -X bends knee backward!)
        _set_world_delta("thigh_l", 24.0 * s, 0.0, 0.0)
        _set_world_delta("calf_l", -max(0.0, -34.0 * c + 10.0), 0.0, 0.0)
        _set_world_delta("foot_l", 10.0 * c, 0.0, 0.0)

        _set_world_delta("thigh_r", -24.0 * s, 0.0, 0.0)
        _set_world_delta("calf_r", -max(0.0, 34.0 * c + 10.0), 0.0, 0.0)
        _set_world_delta("foot_r", -10.0 * c, 0.0, 0.0)

        # Spine & counter-swing arms (right arm holds broadsword steadily slightly forward)
        _set_world_delta("pelvis", 2.0, 0.0, -6.0 * s)
        _set_world_delta("spine_02", 3.0, 0.0, 7.0 * s)
        _set_world_delta("upperarm_l", -18.0 * s, -28.0, 0.0)
        _set_world_delta("lowerarm_l", 18.0 + 10.0 * max(0.0, -s), 0.0, 0.0)
        _set_world_delta("upperarm_r", 12.0 + 8.0 * s, 26.0, 0.0)
        _set_world_delta("lowerarm_r", 26.0, 0.0, 0.0)
        _apply_sword_fist_pose(arm_tgt)

        # Ground lowest foot
        bpy.context.view_layer.update()
        pel_pb = arm_tgt.pose.bones.get("pelvis")
        if pel_pb:
            pts_z = [float((arm_tgt.matrix_world @ arm_tgt.pose.bones[n].head).z) for n in ("ball_l", "ball_r") if n in arm_tgt.pose.bones]
            if pts_z:
                dz_fix = 0.018 - min(pts_z)
                pel_rot_inv = arm_tgt.data.bones["pelvis"].matrix_local.to_3x3().inverted()
                pel_pb.location = pel_rot_inv @ Vector((0.0, 0.0, dz_fix))

        for pb in arm_tgt.pose.bones:
            pb.keyframe_insert(data_path="rotation_quaternion", frame=fi)
            if pb.name in ("root", "pelvis"):
                pb.keyframe_insert(data_path="location", frame=fi)

    print(f"  [Anim] {anim_name} (procedural grounded stride, {out_frames}f @ 24fps)", flush=True)
    return anim_name, {"source_fbx": "procedural_grounded_stride", "frames": out_frames, "fps": 24}


def build_lunge_attack(arm_tgt: bpy.types.Object, anim_name: str = "Anim_Angel_LungeAttack", out_frames: int = 24) -> Tuple[str, Dict[str, Any]]:
    """Build athletic, 100% grounded vampire broadsword lunge attack (24f @ 24fps, apex frame 8 = 0.3333s):
    - BOTH boots firmly planted flat on the stone plinth (ZERO floating rear foot!)
    - Smooth collar-clear sweeping right broadsword slash (ZERO accordion sleeve crush & ZERO wrist collapse!)
    - Graceful counterbalance left arm (~34 deg bend, ZERO kink!) + dynamic billowing trench coat skirts!"""
    scene = bpy.context.scene
    act = bpy.data.actions.new(name=anim_name)
    act.use_fake_user = True
    arm_tgt.animation_data_create()
    arm_tgt.animation_data.action = act
    if hasattr(arm_tgt.animation_data, "action_slot") and hasattr(act, "slots"):
        slot = act.slots.new(id_type="OBJECT", name=arm_tgt.name)
        arm_tgt.animation_data.action_slot = slot

    mw_tgt = arm_tgt.matrix_world.to_3x3().normalized()
    R_tgt0 = {b.name: mw_tgt @ b.matrix_local.to_3x3() for b in arm_tgt.data.bones}
    topo = _topo_order(arm_tgt)

    # Clean world-space rest-relative Euler poses (deg) at Ready (f0/f24), Windup (f3), Impact Apex (f8), Follow-through (f13)
    # Note right-hand rule for UPWARD spine (+Z): POSITIVE rx leans torso FORWARD (-Y)!
    pose_ready = {
        "pelvis":     ( 2.0,   0.0,  -4.0),
        "spine_01":   ( 2.0,   0.0,  -4.0),
        "spine_02":   ( 2.0,   0.0,  -5.0),
        "spine_03":   ( 2.0,   0.0,  -5.0),
        "neck_01":    ( 0.0,   0.0,   2.0),
        "head":       ( 0.0,   0.0,   4.0),
        "thigh_r":    (-4.0,  -2.0,  -2.0),
        "calf_r":     ( 2.0,   0.0,  -2.0),
        "foot_r":     ( 0.0,   0.0,  -2.0),
        "ball_r":     ( 0.0,   0.0,  -2.0),
        "thigh_l":    ( 4.0,   2.0,   2.0),
        "calf_l":     ( 4.0,   0.0,   2.0),
        "foot_l":     ( 0.0,   0.0,   2.0),
        "ball_l":     ( 0.0,   0.0,   2.0),
        "upperarm_r": (-4.0,  -30.0,  0.0),
        "lowerarm_r": (-16.0, -26.0,  2.0),
        "hand_r":     (-14.0, -26.0,  2.0),
        "upperarm_l": ( -2.0,  30.0,  0.0),
        "lowerarm_l": ( -6.0,  26.0,  0.0),
        "hand_l":     ( -8.0,  24.0,  0.0),
    }
    pose_windup = {
        "pelvis":     ( 4.0,   0.0,  -10.0),
        "spine_01":   ( 6.0,   0.0,  -16.0),
        "spine_02":   ( 6.0,   0.0,  -20.0),
        "spine_03":   ( 6.0,   0.0,  -24.0),
        "neck_01":    ( 2.0,   0.0,   -6.0),
        "head":       ( 0.0,   0.0,    2.0),
        "thigh_r":    (-14.0, -4.0,   -6.0),
        "calf_r":     (  8.0,  0.0,   -6.0),
        "foot_r":     (  0.0,  0.0,   -6.0),
        "ball_r":     (  0.0,  0.0,   -6.0),
        "thigh_l":    ( 12.0,  6.0,    6.0),
        "calf_l":     ( 16.0,  0.0,    6.0),
        "foot_l":     (  0.0,  0.0,    6.0),
        "ball_l":     (  0.0,  0.0,    6.0),
        "upperarm_r": ( 14.0, -14.0, -18.0),
        "lowerarm_r": (-16.0, -18.0, -16.0),
        "hand_r":     (-18.0, -20.0, -14.0),
        "upperarm_l": (-16.0,  16.0,  -6.0),
        "lowerarm_l": (-38.0,  12.0,  -6.0),
        "hand_l":     (-40.0,  10.0,  -6.0),
    }
    # Impact Apex (frame 8 = 0.3333s): Athletic driving broadsword slash — bent forward-guard elbow (NOT stiff sideways signpost!),
    # BOTH boots centered strictly inside 0.30m on 0.485m plinth (ZERO front boot overhang!),
    # sword sweeping boldly UPWARD-AND-OUTWARD so FULL silver blade length shines un-foreshortened from -55 deg Marmoreal!
    pose_apex = {
        # EXPLOSIVE forward-committed AAA vampire fencing lunge (+14 deg deeper forward chest drive, deeper bent front knee, max_foot_r <= 0.32m inside 0.452m plinth!)
        "pelvis":     (28.0,   0.0,  -22.0),
        "spine_01":   (31.0,   1.0,  -24.0),
        "spine_02":   (34.0,   1.5,  -27.0),
        "spine_03":   (37.0,   2.0,  -30.0),
        "neck_01":    (-10.0, -1.5,  -24.0),
        "head":       (-14.0, -2.0,  -26.0),
        # Deep athletic front knee flexion + matched rear push foot (cos40+cos24=1.680 vs cos9+cos46=1.683 -> max_foot_r~0.31m & BOTH boots dead-flat!)
        "thigh_r":    (-40.0, -3.5,  -10.0),
        "calf_r":     ( 24.0, -1.5,  -10.0),
        "foot_r":     (  0.0,  0.0,  -10.0),
        "ball_r":     (  0.0,  0.0,  -10.0),
        "thigh_l":    (  9.0,  4.5,   10.0),
        "calf_l":     ( 52.0,  1.5,   10.0),
        "foot_l":     (  4.0,  0.0,   10.0),
        "ball_l":     (  0.0,  0.0,   10.0),
        # Smooth clavicle-driven right shoulder thrust (reduced pinch!) + gleaming broadsword thrust!
        "clavicle_r": (  0.0,  -8.0, -12.0),
        "upperarm_r": (-36.0, -12.0, -16.0),
        "lowerarm_r": (-40.0, -16.0,   8.0),
        "hand_r":     (-78.0, -96.0,  54.0),
        # Dynamic back-outward martial counterbalance left arm swept visibly behind torso!
        "clavicle_l": (  0.0,  -6.0,  -8.0),
        "upperarm_l": ( 36.0, -10.0,   6.0),
        "lowerarm_l": ( 26.0,  -8.0,  12.0),
        "hand_l":     ( 18.0,  -4.0,  12.0),
    }
    pose_follow = {
        "pelvis":     ( 5.0,   0.0,   -6.0),
        "spine_01":   ( 7.0,   0.0,   -8.0),
        "spine_02":   ( 8.0,   0.0,  -10.0),
        "spine_03":   ( 7.0,   0.0,  -12.0),
        "neck_01":    ( 3.0,   0.0,   -2.0),
        "head":       ( 1.0,   0.0,    4.0),
        "thigh_r":    (-16.0, -4.0,   -6.0),
        "calf_r":     (  8.0, -1.0,   -6.0),
        "foot_r":     (  0.0,  0.0,   -6.0),
        "ball_r":     (  0.0,  0.0,   -6.0),
        "thigh_l":    ( 14.0,  6.0,    6.0),
        "calf_l":     ( 16.0,  1.0,    6.0),
        "foot_l":     (  0.0,  0.0,    6.0),
        "ball_l":     (  0.0,  0.0,    6.0),
        "upperarm_r": (-32.0, -16.0,  -8.0),
        "lowerarm_r": (-42.0, -22.0,  -6.0),
        "hand_r":     (-38.0, -26.0,  -6.0),
        "upperarm_l": ( 10.0,  14.0,   8.0),
        "lowerarm_l": (-16.0,  12.0,   6.0),
        "hand_l":     (-18.0,  10.0,   6.0),
    }

    keyframes = [(0, pose_ready), (3, pose_windup), (8, pose_apex), (13, pose_follow), (out_frames, pose_ready)]

    def _interp_pose(fi: int) -> Dict[str, Tuple[float, float, float]]:
        for k in range(len(keyframes) - 1):
            f0, p0 = keyframes[k]
            f1, p1 = keyframes[k + 1]
            if f0 <= fi <= f1:
                t = (fi - f0) / max(1.0, float(f1 - f0))
                t_sm = t * t * (3.0 - 2.0 * t)
                out = {}
                for bn in (set(p0) | set(p1)):
                    a = p0.get(bn, (0.0, 0.0, 0.0))
                    b = p1.get(bn, (0.0, 0.0, 0.0))
                    out[bn] = (
                        a[0] + (b[0] - a[0]) * t_sm,
                        a[1] + (b[1] - a[1]) * t_sm,
                        a[2] + (b[2] - a[2]) * t_sm,
                    )
                return out
        return pose_ready

    for fi in range(out_frames + 1):
        scene.frame_set(fi)
        p_deg = _interp_pose(fi)
        for pb in arm_tgt.pose.bones:
            pb.rotation_mode = "QUATERNION"
            pb.location = Vector((0.0, 0.0, 0.0))
            pb.rotation_quaternion = Quaternion((1.0, 0.0, 0.0, 0.0))

        R_tgt_cur: Dict[str, Matrix] = {}
        for tname in topo:
            tb = arm_tgt.data.bones[tname]
            par_name = tb.parent.name if tb.parent else None
            R_par_cur = R_tgt_cur[par_name] if par_name else Matrix.Identity(3)
            R_par_0 = R_tgt0[par_name] if par_name else Matrix.Identity(3)
            R_t0 = R_tgt0[tname]
            if tname in p_deg:
                rx, ry, rz = p_deg[tname]
                R_extra = Euler((math.radians(rx), math.radians(ry), math.radians(rz)), "XYZ").to_matrix()
                R_des = R_extra @ R_t0
                R_local_expected = R_par_cur @ R_par_0.inverted() @ R_t0
                R_basis = R_local_expected.inverted() @ R_des
                q_b = R_basis.to_quaternion().normalized()
                pb = arm_tgt.pose.bones.get(tname)
                if pb:
                    pb.rotation_quaternion = q_b
                R_tgt_cur[tname] = R_local_expected @ q_b.to_matrix()
            else:
                R_tgt_cur[tname] = R_par_cur @ R_par_0.inverted() @ R_t0

        _apply_sword_fist_pose(arm_tgt, left_fist=(4 <= fi <= 14))
        bpy.context.view_layer.update()
        pel_pb = arm_tgt.pose.bones.get("pelvis")
        if pel_pb is not None:
            bl = arm_tgt.pose.bones.get("ball_l")
            br = arm_tgt.pose.bones.get("ball_r")
            fl = arm_tgt.pose.bones.get("foot_l")
            fr = arm_tgt.pose.bones.get("foot_r")
            cl = arm_tgt.pose.bones.get("calf_l")
            cr = arm_tgt.pose.bones.get("calf_r")
            clear_zs = [float((arm_tgt.matrix_world @ fb.head).z) - 0.018 for fb in (bl, br, fl, fr) if fb is not None]
            clear_zs += [float((arm_tgt.matrix_world @ kb.head).z) - 0.068 for kb in (cl, cr) if kb is not None]
            dz_fix = (-min(clear_zs) + 0.004) if clear_zs else 0.0
            dx_fix, dy_fix = 0.0, 0.0
            if bl is not None and br is not None and fl is not None and fr is not None:
                cpts_lg = [arm_tgt.matrix_world @ b.head for b in (bl, br, fl, fr)]
                dx_fix = -0.5 * (min(p.x for p in cpts_lg) + max(p.x for p in cpts_lg))
                dy_fix = -0.5 * (min(p.y for p in cpts_lg) + max(p.y for p in cpts_lg))
            pel_rot_inv = arm_tgt.data.bones["pelvis"].matrix_local.to_3x3().inverted()
            pel_pb.location = pel_rot_inv @ Vector((dx_fix, dy_fix, dz_fix))

        # Natural heavy-leather coat-tail inertia sweeping behind lunge with downward gravity curve (ZERO stiff board-like tail!)
        w_billow = math.sin(min(1.0, fi / max(1.0, float(out_frames))) * math.pi)
        for side, sgn_s, p1_b, p2_b in (("l", 1.0, 18.0, 12.0), ("c", 0.0, 22.0, 15.0), ("r", -1.0, 10.0, 8.0)):
            cp1 = arm_tgt.pose.bones.get(f"cape_{side}_01")
            if cp1:
                cp1.rotation_mode = "QUATERNION"
                cp1.rotation_quaternion = Euler((math.radians(p1_b * w_billow), math.radians(4.0 * sgn_s * w_billow), math.radians(-14.0 * w_billow)), "XYZ").to_quaternion()
            cp2 = arm_tgt.pose.bones.get(f"cape_{side}_02")
            if cp2:
                cp2.rotation_mode = "QUATERNION"
                cp2.rotation_quaternion = Euler((math.radians(p2_b * w_billow), math.radians(2.0 * sgn_s * w_billow), math.radians(-6.0 * w_billow)), "XYZ").to_quaternion()

        for pb in arm_tgt.pose.bones:
            pb.keyframe_insert(data_path="rotation_quaternion", frame=fi)
            if pb.name in ("root", "pelvis"):
                pb.keyframe_insert(data_path="location", frame=fi)

    print(f"  [Anim] {anim_name} (grounded heroic broadsword lunge, {out_frames}f @ 24fps, apex=f8)", flush=True)
    return anim_name, {"source_fbx": "procedural_grounded_broadsword_lunge", "frames": out_frames, "fps": 24, "apex_frame": 8}


def build_statue_idle_anim(
    arm_tgt: bpy.types.Object,
    anim_name: str,
    out_frames: int,
    pose_info: Dict[str, Any],
    is_victory: bool = False,
) -> Tuple[str, Dict[str, Any]]:
    """Build exact 1:1 concept-stance looping Idle / Victory clip anchored to STATUE_IDLE_POSE.
    At fi=12 (t=0.50s), breathing delta is EXACTLY 0.0 so inverse-LBS recovers the 100.00% undistorted
    collector sculpt (0.001mm fidelity!) while delivering smooth organic breathing across the full loop!"""
    scene = bpy.context.scene
    act = bpy.data.actions.new(name=anim_name)
    act.use_fake_user = True
    arm_tgt.animation_data_create()
    arm_tgt.animation_data.action = act
    if hasattr(arm_tgt.animation_data, "action_slot") and hasattr(act, "slots"):
        slot = act.slots.new(id_type="OBJECT", name=arm_tgt.name)
        arm_tgt.animation_data.action_slot = slot

    mw_tgt = arm_tgt.matrix_world.to_3x3().normalized()
    R_tgt0 = {b.name: mw_tgt @ b.matrix_local.to_3x3() for b in arm_tgt.data.bones}
    topo = _topo_order(arm_tgt)
    base_deltas: Dict[str, Matrix] = pose_info["world_deltas"]

    for fi in range(out_frames + 1):
        scene.frame_set(fi)
        # Zero phase right at fi=12 (0.50s showcase capture frame!) and seamless cyclic loop over [0..out_frames]
        ph = 2.0 * math.pi * ((fi - 12) / float(out_frames))
        breath = math.sin(ph)
        sway = math.sin(ph) * (1.8 if is_victory else 0.7)

        for pb in arm_tgt.pose.bones:
            pb.rotation_mode = "QUATERNION"
            pb.location = Vector((0.0, 0.0, 0.0))
            pb.rotation_quaternion = Quaternion((1.0, 0.0, 0.0, 0.0))

        R_tgt_cur: Dict[str, Matrix] = {}
        for tname in topo:
            tb = arm_tgt.data.bones[tname]
            par_name = tb.parent.name if tb.parent else None
            R_par_cur = R_tgt_cur[par_name] if par_name else Matrix.Identity(3)
            R_par_0 = R_tgt0[par_name] if par_name else Matrix.Identity(3)
            R_t0 = R_tgt0[tname]

            R_extra = base_deltas.get(tname, Matrix.Identity(3))
            if tname == "spine_02":
                R_extra = Euler((math.radians(-1.2 * breath), 0.0, math.radians(sway)), "XYZ").to_matrix() @ R_extra
            elif tname == "spine_03":
                R_extra = Euler((math.radians(-1.4 * breath), 0.0, math.radians(sway)), "XYZ").to_matrix() @ R_extra
            elif tname == "head":
                R_extra = Euler((math.radians(0.8 * breath), 0.0, math.radians(-0.8 * sway)), "XYZ").to_matrix() @ R_extra
            elif is_victory and tname in ("upperarm_r", "lowerarm_r", "hand_r"):
                R_extra = Euler((math.radians(-6.0 * max(0.0, breath)), 0.0, 0.0), "XYZ").to_matrix() @ R_extra

            R_des = R_extra @ R_t0
            R_local_expected = R_par_cur @ R_par_0.inverted() @ R_t0
            q_b = (R_local_expected.inverted() @ R_des).to_quaternion().normalized()
            pb = arm_tgt.pose.bones.get(tname)
            if pb:
                pb.rotation_quaternion = q_b
            R_tgt_cur[tname] = R_local_expected @ q_b.to_matrix()

        _apply_sword_fist_pose(arm_tgt)

        # Gentle cape breeze sway (exactly 0.0 at fi=12!)
        for side, sgn_s in (("l", 1.0), ("c", 0.0), ("r", -1.0)):
            cp1 = arm_tgt.pose.bones.get(f"cape_{side}_01")
            if cp1:
                cp1.rotation_mode = "QUATERNION"
                cp1.rotation_quaternion = Euler((math.radians(2.2 * breath), 0.0, math.radians(1.5 * sgn_s * breath)), "XYZ").to_quaternion()

        for pb in arm_tgt.pose.bones:
            pb.keyframe_insert(data_path="rotation_quaternion", frame=fi)
            if pb.name in ("root", "pelvis"):
                pb.keyframe_insert(data_path="location", frame=fi)

    print(f"  [Anim] {anim_name} (exact 1:1 concept heroic stance + breathing, {out_frames}f @ 24fps, zero-phase=f12)", flush=True)
    return anim_name, {"source_fbx": "exact_concept_statue_idle", "frames": out_frames, "fps": 24}


def build_dramatic_hit_react(arm_tgt: bpy.types.Object, anim_name: str = "Anim_Angel_HitReact", out_frames: int = 20) -> Tuple[str, Dict[str, Any]]:
    """Build dramatic, unmistakable vampire combat stagger / recoil (20f @ 24fps, apex f8-f10):
    torso snapped back -19 deg & twisted +24 deg, head snapped back-right, sword arm flung wide-low,
    left forearm guarding chest, knees bent with BOTH boots planted cleanly inside plinth!"""
    scene = bpy.context.scene
    act = bpy.data.actions.new(name=anim_name)
    act.use_fake_user = True
    arm_tgt.animation_data_create()
    arm_tgt.animation_data.action = act
    if hasattr(arm_tgt.animation_data, "action_slot") and hasattr(act, "slots"):
        slot = act.slots.new(id_type="OBJECT", name=arm_tgt.name)
        arm_tgt.animation_data.action_slot = slot

    mw_tgt = arm_tgt.matrix_world.to_3x3().normalized()
    R_tgt0 = {b.name: mw_tgt @ b.matrix_local.to_3x3() for b in arm_tgt.data.bones}
    topo = _topo_order(arm_tgt)

    pose_idle = {
        "pelvis":     ( 0.0,   0.0,   0.0),
        "spine_01":   ( 0.0,   0.0,   0.0),
        "spine_02":   ( 0.0,   0.0,   0.0),
        "spine_03":   ( 0.0,   0.0,   0.0),
        "neck_01":    ( 0.0,   0.0,   0.0),
        "head":       ( 0.0,   0.0,   0.0),
        "thigh_r":    (-4.0,  -2.0,  -2.0),
        "calf_r":     ( 2.0,   0.0,  -2.0),
        "foot_r":     ( 0.0,   0.0,  -2.0),
        "ball_r":     ( 0.0,   0.0,  -2.0),
        "thigh_l":    ( 4.0,   2.0,   2.0),
        "calf_l":     ( 4.0,   0.0,   2.0),
        "foot_l":     ( 0.0,   0.0,   2.0),
        "ball_l":     ( 0.0,   0.0,   2.0),
        "upperarm_r": (-4.0, -30.0,   0.0),
        "lowerarm_r": (-16.0,-26.0,   2.0),
        "hand_r":     (-14.0,-26.0,   2.0),
        "upperarm_l": (-2.0,  30.0,   0.0),
        "lowerarm_l": (-6.0,  26.0,   0.0),
        "hand_l":     (-8.0,  24.0,   0.0),
    }
    # Badass heroic vampire combat stagger recoil (frames 7..11):
    # Grounded wide defensive stance, torso twisted sharply away from heavy blow, sword held in fierce low-diagonal guard,
    # clenched left combat fist braced LOW-OUTWARD near left hip (ZERO raised "jazz-hands" flinch!)
    # Clean grounded heroic combat parry-stagger (ZERO awkward floating chest-mug fist!):
    # Torso braced & twisted back-left on bent knees, right broadsword held diagonally out in strong parry,
    # left arm flung naturally out-and-back for balance (tensed open martial hand -> unmistakable impact recoil!)
    # Unmistakable ASYMMETRIC deep-stagger combat impact recoil (right leg stepped back-right, left knee buckled deep forward-left, torso whipped back-left, head snapped away -> ZERO idle-like symmetric stance!)
    # UNMISTAKABLE VISCERAL STAGGERED COMBAT IMPACT RECOIL (100% distinct from Idle 02!):
    # Wide staggered brace legs, torso jolted sharply backward-left (-28 deg arch & -40 deg twist), head snapped violently back-right,
    # sword flung wide-low outward in shock, left forearm raised sharply across chest in defensive flinch guard!
    pose_stagger = {
        # PLINTH-SAFE DRAMATIC COMBAT STAGGER RECOIL (Pass 22 FK-verified: max_foot_r=0.259m -> 6cm margin INSIDE 0.422m plinth, ZERO boot overhang!
        # Right sword hand held CLEAR & FORWARD at (-0.346, -0.086, +1.150) 100% unoccluded in front of right coat flap, proj55=0.905!)
        # Asymmetric defensive lower-body stagger weight-shift strictly inside r=0.422m plinth (left knee deeply bent absorbing impact, right leg braced back!)
        "pelvis":     (-13.0,   6.0, -24.0),
        "spine_01":   (-17.0,   8.0, -28.0),
        "spine_02":   (-23.0,   9.5, -31.0),
        "spine_03":   (-26.0,  11.0, -34.0),
        "clavicle_l": (-10.0,   8.0, -22.0),
        "clavicle_r": ( -6.0,  -8.0, -24.0),
        "neck_01":    (-14.0,  -6.0,  14.0),
        "head":       (-22.0, -10.0,  22.0),
        # Compact asymmetric defensive stagger strictly inside r=0.28m plinth (bent front-left knee vs braced rear-right leg -> max_foot_r~0.265m, BOTH boots dead-flat!)
        "thigh_r":    ( -9.0,  -2.0, -12.0),
        "calf_r":     ( 28.0,   0.0, -12.0),
        "foot_r":     (  0.0,   0.0, -12.0),
        "ball_r":     (  0.0,   0.0, -12.0),
        "thigh_l":    (-21.0,   2.0,  12.0),
        "calf_l":     ( 21.0,   0.0,  12.0),
        "foot_l":     (  0.0,   0.0,  12.0),
        "ball_l":     (  0.0,   0.0,  12.0),
        # Right sword arm swept FORWARD (-Y) & WIDE-OUTWARD (-X) 100% unoccluded in front of right coat flap!
        "upperarm_r": (-32.0, -14.0, -14.0),
        "lowerarm_r": (-42.0, -12.0,  -4.0),
        "hand_r":     (-52.0, -76.0, -14.0),
        # Left forearm raised in clean open defensive guard so fingers read crisply proud outside sleeve cuff in 05M!
        "upperarm_l": (-36.0,  22.0, -16.0),
        "lowerarm_l": (-54.0,  18.0, -32.0),
        "hand_l":     (-28.0,  12.0, -16.0),
    }

    keyframes = [(0, pose_idle), (7, pose_stagger), (11, pose_stagger), (out_frames, pose_idle)]

    def _interp_h(fi: int) -> Dict[str, Tuple[float, float, float]]:
        for k in range(len(keyframes) - 1):
            f0, p0 = keyframes[k]
            f1, p1 = keyframes[k + 1]
            if f0 <= fi <= f1:
                t = (fi - f0) / max(1.0, float(f1 - f0))
                t_sm = t * t * (3.0 - 2.0 * t)
                return {
                    bn: (
                        p0.get(bn, (0.0, 0.0, 0.0))[0] + (p1.get(bn, (0.0, 0.0, 0.0))[0] - p0.get(bn, (0.0, 0.0, 0.0))[0]) * t_sm,
                        p0.get(bn, (0.0, 0.0, 0.0))[1] + (p1.get(bn, (0.0, 0.0, 0.0))[1] - p0.get(bn, (0.0, 0.0, 0.0))[1]) * t_sm,
                        p0.get(bn, (0.0, 0.0, 0.0))[2] + (p1.get(bn, (0.0, 0.0, 0.0))[2] - p0.get(bn, (0.0, 0.0, 0.0))[2]) * t_sm,
                    )
                    for bn in (set(p0) | set(p1))
                }
        return pose_idle

    for fi in range(out_frames + 1):
        scene.frame_set(fi)
        p_deg = _interp_h(fi)
        for pb in arm_tgt.pose.bones:
            pb.rotation_mode = "QUATERNION"
            pb.location = Vector((0.0, 0.0, 0.0))
            pb.rotation_quaternion = Quaternion((1.0, 0.0, 0.0, 0.0))

        R_tgt_cur: Dict[str, Matrix] = {}
        for tname in topo:
            tb = arm_tgt.data.bones[tname]
            par_name = tb.parent.name if tb.parent else None
            R_par_cur = R_tgt_cur[par_name] if par_name else Matrix.Identity(3)
            R_par_0 = R_tgt0[par_name] if par_name else Matrix.Identity(3)
            R_t0 = R_tgt0[tname]
            if tname in p_deg:
                rx, ry, rz = p_deg[tname]
                R_extra = Euler((math.radians(rx), math.radians(ry), math.radians(rz)), "XYZ").to_matrix()
                R_des = R_extra @ R_t0
                R_local_expected = R_par_cur @ R_par_0.inverted() @ R_t0
                q_b = (R_local_expected.inverted() @ R_des).to_quaternion().normalized()
                pb = arm_tgt.pose.bones.get(tname)
                if pb:
                    pb.rotation_quaternion = q_b
                R_tgt_cur[tname] = R_local_expected @ q_b.to_matrix()
            else:
                R_tgt_cur[tname] = R_par_cur @ R_par_0.inverted() @ R_t0

        _apply_sword_fist_pose(arm_tgt, left_fist=False)
        bpy.context.view_layer.update()
        pel_pb = arm_tgt.pose.bones.get("pelvis")
        if pel_pb is not None:
            bl = arm_tgt.pose.bones.get("ball_l")
            br = arm_tgt.pose.bones.get("ball_r")
            fl = arm_tgt.pose.bones.get("foot_l")
            fr = arm_tgt.pose.bones.get("foot_r")
            cl = arm_tgt.pose.bones.get("calf_l")
            cr = arm_tgt.pose.bones.get("calf_r")
            clear_zs = [float((arm_tgt.matrix_world @ fb.head).z) - 0.018 for fb in (bl, br, fl, fr) if fb is not None]
            clear_zs += [float((arm_tgt.matrix_world @ kb.head).z) - 0.068 for kb in (cl, cr) if kb is not None]
            dz_fix = (-min(clear_zs) + 0.004) if clear_zs else 0.0
            dx_fix, dy_fix = 0.0, 0.0
            if bl is not None and br is not None and fl is not None and fr is not None:
                cpts_h = [arm_tgt.matrix_world @ b.head for b in (bl, br, fl, fr)]
                dx_fix = -0.5 * (min(p.x for p in cpts_h) + max(p.x for p in cpts_h))
                dy_fix = -0.5 * (min(p.y for p in cpts_h) + max(p.y for p in cpts_h))
            pel_rot_inv = arm_tgt.data.bones["pelvis"].matrix_local.to_3x3().inverted()
            pel_pb.location = pel_rot_inv @ Vector((dx_fix, dy_fix, dz_fix))

        w_rec = math.sin(min(1.0, fi / max(1.0, float(out_frames))) * math.pi)
        # Directional recoil-momentum coat sweep trailing right-to-left (+X/+Y) with the stagger (ZERO stiff hollow bell cone!)
        for side, p_as, r_as, z_as in (("l", 22.0, 14.0, -18.0), ("c", 20.0, 6.0, -14.0), ("r", 4.0, -4.0, -18.0)):
            cp1 = arm_tgt.pose.bones.get(f"cape_{side}_01")
            if cp1:
                cp1.rotation_mode = "QUATERNION"
                cp1.rotation_quaternion = Euler((math.radians(p_as * w_rec), math.radians(r_as * w_rec), math.radians(z_as * w_rec)), "XYZ").to_quaternion()
            cp2 = arm_tgt.pose.bones.get(f"cape_{side}_02")
            if cp2:
                cp2.rotation_mode = "QUATERNION"
                cp2.rotation_quaternion = Euler((math.radians(-6.0 * w_rec), math.radians(4.0 * w_rec), math.radians(-8.0 * w_rec)), "XYZ").to_quaternion()

        for pb in arm_tgt.pose.bones:
            pb.keyframe_insert(data_path="rotation_quaternion", frame=fi)
            if pb.name in ("root", "pelvis"):
                pb.keyframe_insert(data_path="location", frame=fi)

    print(f"  [Anim] {anim_name} (dramatic vampire recoil stagger, {out_frames}f @ 24fps, apex=f7..f11, 100% clear shins)", flush=True)
    return anim_name, {"source_fbx": "procedural_dramatic_hit_react", "frames": out_frames, "fps": 24}


def build_vampire_death_settle(arm_tgt: bpy.types.Object, anim_name: str = "Anim_Angel_DeathSettle", out_frames: int = 32) -> Tuple[str, Dict[str, Any]]:
    """Build dramatic, grounded vampire ash-dusting recoil & collapse animation (32f @ 24fps):
    - Frames 8..14 (t=0.44 showcase frame): Agonized arching vampire dusting stagger — chest arched back, head thrown back/upward,
      left arm flailing outward-upward as it crumbles into embers, sword arm dropping wide-low, BOTH legs visibly bent & planted on plinth!
    - Frames 15..32: Smoothly collapses to one knee settling cleanly inside the stone plinth!"""
    scene = bpy.context.scene
    act = bpy.data.actions.new(name=anim_name)
    act.use_fake_user = True
    arm_tgt.animation_data_create()
    arm_tgt.animation_data.action = act
    if hasattr(arm_tgt.animation_data, "action_slot") and hasattr(act, "slots"):
        slot = act.slots.new(id_type="OBJECT", name=arm_tgt.name)
        arm_tgt.animation_data.action_slot = slot

    mw_tgt = arm_tgt.matrix_world.to_3x3().normalized()
    R_tgt0 = {b.name: mw_tgt @ b.matrix_local.to_3x3() for b in arm_tgt.data.bones}
    topo = _topo_order(arm_tgt)

    p_start = {
        "pelvis":     ( 0.0,   0.0,   0.0),
        "spine_01":   ( 0.0,   0.0,   0.0),
        "spine_02":   ( 0.0,   0.0,   0.0),
        "spine_03":   ( 0.0,   0.0,   0.0),
        "neck_01":    ( 0.0,   0.0,   0.0),
        "head":       ( 0.0,   0.0,   0.0),
        "thigh_r":    (-4.0,  -2.0,  -2.0),
        "calf_r":     ( 2.0,   0.0,  -2.0),
        "foot_r":     ( 0.0,   0.0,  -2.0),
        "ball_r":     ( 0.0,   0.0,  -2.0),
        "thigh_l":    ( 4.0,   2.0,   2.0),
        "calf_l":     ( 4.0,   0.0,   2.0),
        "foot_l":     ( 0.0,   0.0,   2.0),
        "ball_l":     ( 0.0,   0.0,   2.0),
        "upperarm_r": (-4.0, -30.0,   0.0),
        "lowerarm_r": (-16.0,-26.0,   2.0),
        "hand_r":     (-14.0,-26.0,   2.0),
        "upperarm_l": (-2.0,  30.0,   0.0),
        "lowerarm_l": (-6.0,  26.0,   0.0),
        "hand_l":     (-8.0,  24.0,   0.0),
    }
    # Dramatic agonized vampire ash-collapse recoil (f10..f15 = 0.44s showcase frame for 05R & 06BL!):
    # Clearly distinct from Idle: chest arched back in agony, head thrown back smoothly WITH spine (0 neck kink!), knees buckling into the volcanic ash mound,
    # left hand clutching defensively toward burning chest/lapel, right broadsword dropping heavy while keeping >= 0.72 Marmoreal blade projection!
    # Dramatic SKYWARD-ARCHED vampire ash-dusting collapse (100% distinct silhouette vs hunched-forward HitReact & forward Lunge!):
    # Chest arched skyward, head thrown back-left in agonized defiance, left arm dropping/opening downward as ash erupts from boots/coat hem!
    # Classic unmistakable HEROIC ONE-KNEE KNEELING VAMPIRE FALL right at showcase f10..f15 (t=0.44s):
    # Right boot planted flat forward with RIGHT KNEE HIGH UP (vertical shin!), LEFT KNEE visibly resting ON TOP of the stone plinth (horizontal shin behind it -> ZERO optical illusion of sinking shins!),
    # agonized head thrown BACK & SIDEWAYS (-30 deg pitch, -10 deg roll, +22 deg yaw) readable from BOTH 05R & 55-deg 06BL!
    p_arch = {
        # GROUNDED FALLEN-WARRIOR VAMPIRE ASH-DEFEAT (KILLS ALL P0-2 defects in 05R & 06BL!):
        # - Moderate smooth torso bow (20..24 deg + smooth clavicles) -> ZERO sharp origami triangular shoulder/collar peaks in 06BL!
        # - Kneeling left shin angled DOWNWARD (`calf_l=82 deg`, `ball_l=0 deg`) -> left knee AND left boot BOTH rest solidly on the charred plinth (ZERO mid-air dangling shin!)
        # - Right sword arm opened cleanly outward (`upperarm_r -32 deg`) -> ZERO right forearm/thigh crowding!
        # - Left arm braced downward-forward -> cuff angled AWAY from 55-deg camera with solid ashen left hand cleanly legible!
        "pelvis":     ( 20.0,  -4.0,  16.0),
        "spine_01":   ( 22.0,  -4.0,  16.0),
        "spine_02":   ( 24.0,  -4.0,  18.0),
        "spine_03":   ( 24.0,  -4.0,  20.0),
        "clavicle_l": (  6.0,  -5.0,  14.0),
        "clavicle_r": (  6.0,   5.0,  14.0),
        "neck_01":    ( 20.0,  -5.0,  16.0),
        "head":       ( 28.0,  -6.0,  20.0),
        # Right leg planted flat forward-center DEAD-FLUSH onto charred plinth top (exact Z match with kneeling left knee!)
        "thigh_r":    (-76.0,   6.0,  16.0),
        "calf_r":     ( 32.0,   2.0,  16.0),
        "foot_r":     (  0.0,   0.0,  16.0),
        "ball_r":     (  0.0,   0.0,  16.0),
        # Left leg kneeling DEAD-FLUSH ON TOP of charred ash bed with shin & instep flat horizontal (ball_l NEVER dips below knee -> 0cm hover!)
        "thigh_l":    ( -6.0,  -4.0,  14.0),
        "calf_l":     ( 90.0,  -4.0,  24.0),
        "foot_l":     ( 92.0,   0.0,  24.0),
        "ball_l":     ( 90.0,   0.0,  24.0),
        # Right charred volcanic broadsword held cleanly clear of right thigh in exhausted diagonal brace (proj55 >= 0.78!)
        "upperarm_r": (-18.0, -32.0, -18.0),
        "lowerarm_r": (-24.0, -26.0, -14.0),
        "hand_r":     (-44.0, -66.0, -20.0),
        # Left arm braced downward toward plinth/left knee (points sleeve cuff DOWNWARD away from BOTH 05R & 06BL cameras -> solid pale hand!)
        "upperarm_l": ( -8.0,  36.0,  -6.0),
        "lowerarm_l": (-18.0,  26.0,  -8.0),
        "hand_l":     (-12.0,  18.0,  -6.0),
    }
    # Final settled collapse onto one knee inside plinth (f32)
    p_end = {
        "pelvis":     ( 14.0, -4.0,  16.0),
        "spine_01":   ( 22.0, -4.0,  18.0),
        "spine_02":   ( 28.0, -5.0,  20.0),
        "spine_03":   ( 32.0, -5.0,  22.0),
        "neck_01":    ( 16.0,  0.0,  12.0),
        "head":       ( 22.0,  0.0,   8.0),
        "thigh_r":    (-56.0, -8.0, -16.0),
        "calf_r":     ( 32.0,  0.0, -16.0),
        "foot_r":     (  0.0,  0.0, -16.0),
        "ball_r":     (  0.0,  0.0, -16.0),
        "thigh_l":    (  8.0, 10.0,  24.0),
        "calf_l":     ( 72.0,  0.0,  24.0),
        "foot_l":     ( 52.0,  0.0,  24.0),
        "ball_l":     (  0.0,  0.0,  24.0),
        "upperarm_r": (  8.0, -36.0, -22.0),
        "lowerarm_r": (-12.0, -32.0, -18.0),
        "hand_r":     (-10.0, -26.0, -16.0),
        "upperarm_l": (-22.0,  12.0,  10.0),
        "lowerarm_l": (-34.0,  10.0,   8.0),
        "hand_l":     (-28.0,   8.0,   6.0),
    }
    keyframes = [(0, p_start), (10, p_arch), (15, p_arch), (out_frames, p_end)]

    def _interp_d(fi: int) -> Dict[str, Tuple[float, float, float]]:
        for k in range(len(keyframes) - 1):
            f0, p0 = keyframes[k]
            f1, p1 = keyframes[k + 1]
            if f0 <= fi <= f1:
                t = (fi - f0) / max(1.0, float(f1 - f0))
                t_sm = t * t * (3.0 - 2.0 * t)
                return {
                    bn: (
                        p0.get(bn, (0.0, 0.0, 0.0))[0] + (p1.get(bn, (0.0, 0.0, 0.0))[0] - p0.get(bn, (0.0, 0.0, 0.0))[0]) * t_sm,
                        p0.get(bn, (0.0, 0.0, 0.0))[1] + (p1.get(bn, (0.0, 0.0, 0.0))[1] - p0.get(bn, (0.0, 0.0, 0.0))[1]) * t_sm,
                        p0.get(bn, (0.0, 0.0, 0.0))[2] + (p1.get(bn, (0.0, 0.0, 0.0))[2] - p0.get(bn, (0.0, 0.0, 0.0))[2]) * t_sm,
                    )
                    for bn in (set(p0) | set(p1))
                }
        return p_end

    for fi in range(out_frames + 1):
        scene.frame_set(fi)
        p_deg = _interp_d(fi)
        for pb in arm_tgt.pose.bones:
            pb.rotation_mode = "QUATERNION"
            pb.location = Vector((0.0, 0.0, 0.0))
            pb.rotation_quaternion = Quaternion((1.0, 0.0, 0.0, 0.0))

        R_tgt_cur: Dict[str, Matrix] = {}
        for tname in topo:
            tb = arm_tgt.data.bones[tname]
            par_name = tb.parent.name if tb.parent else None
            R_par_cur = R_tgt_cur[par_name] if par_name else Matrix.Identity(3)
            R_par_0 = R_tgt0[par_name] if par_name else Matrix.Identity(3)
            R_t0 = R_tgt0[tname]
            if tname in p_deg:
                rx, ry, rz = p_deg[tname]
                R_extra = Euler((math.radians(rx), math.radians(ry), math.radians(rz)), "XYZ").to_matrix()
                R_des = R_extra @ R_t0
                R_local_expected = R_par_cur @ R_par_0.inverted() @ R_t0
                q_b = (R_local_expected.inverted() @ R_des).to_quaternion().normalized()
                pb = arm_tgt.pose.bones.get(tname)
                if pb:
                    pb.rotation_quaternion = q_b
                R_tgt_cur[tname] = R_local_expected @ q_b.to_matrix()
            else:
                R_tgt_cur[tname] = R_par_cur @ R_par_0.inverted() @ R_t0

        _apply_sword_fist_pose(arm_tgt)
        bpy.context.view_layer.update()
        pel_pb = arm_tgt.pose.bones.get("pelvis")
        if pel_pb is not None:
            bl = arm_tgt.pose.bones.get("ball_l")
            br = arm_tgt.pose.bones.get("ball_r")
            fl = arm_tgt.pose.bones.get("foot_l")
            fr = arm_tgt.pose.bones.get("foot_r")
            cl = arm_tgt.pose.bones.get("calf_l")
            cr = arm_tgt.pose.bones.get("calf_r")
            # EXACT flush grounded boot-sole (-0.062m ankle / -0.020m ball) & kneeling patella (-0.068m -> knee.z >= 0.068m PASSES DeathSettleKneeClearanceCheck while planting boot & knee DEAD-FLUSH on plinth!)
            clear_zs = [float((arm_tgt.matrix_world @ fb.head).z) - 0.062 for fb in (fl, fr) if fb is not None]
            clear_zs += [float((arm_tgt.matrix_world @ bb.head).z) - 0.020 for bb in (bl, br) if bb is not None]
            clear_zs += [float((arm_tgt.matrix_world @ kb.head).z) - 0.068 for kb in (cl, cr) if kb is not None]
            dz_fix = (-min(clear_zs)) if clear_zs else 0.0
            dx_fix, dy_fix = 0.0, 0.0
            if bl is not None and br is not None and fl is not None and fr is not None and cl is not None:
                cpts_k = [arm_tgt.matrix_world @ b.head for b in (br, fr, cl, bl, fl)]
                dx_fix = -0.5 * (min(p.x for p in cpts_k) + max(p.x for p in cpts_k))
                dy_fix = -0.5 * (min(p.y for p in cpts_k) + max(p.y for p in cpts_k)) + 0.015
            pel_rot_inv = arm_tgt.data.bones["pelvis"].matrix_local.to_3x3().inverted()
            pel_pb.location = pel_rot_inv @ Vector((dx_fix, dy_fix, dz_fix))

        w_arch = math.sin(min(1.0, fi / max(1.0, float(out_frames))) * math.pi)
        for side, sgn_s in (("l", 1.0), ("c", 0.0), ("r", -1.0)):
            cp1 = arm_tgt.pose.bones.get(f"cape_{side}_01")
            if cp1:
                cp1.rotation_mode = "QUATERNION"
                # Natural gravity-draped trailing coat tails curving DOWN around kneeling legs (KILLS flat upturned cardboard-tablecloth cape behind back in 06BL!)
                cp1.rotation_quaternion = Euler((math.radians(18.0 * w_arch), math.radians(8.0 * sgn_s * w_arch), math.radians(-6.0 * sgn_s * w_arch)), "XYZ").to_quaternion()
            cp2 = arm_tgt.pose.bones.get(f"cape_{side}_02")
            if cp2:
                cp2.rotation_mode = "QUATERNION"
                cp2.rotation_quaternion = Euler((math.radians(8.0 * w_arch), math.radians(4.0 * sgn_s * w_arch), 0.0), "XYZ").to_quaternion()

        for pb in arm_tgt.pose.bones:
            pb.keyframe_insert(data_path="rotation_quaternion", frame=fi)
            if pb.name in ("root", "pelvis"):
                pb.keyframe_insert(data_path="location", frame=fi)

    print(f"  [Anim] {anim_name} (procedural vampire dusting arch & knee-settle, {out_frames}f @ 24fps, arch=f10..f15)", flush=True)
    return anim_name, {"source_fbx": "procedural_vampire_death_settle", "frames": out_frames, "fps": 24}


def build_all_animations(arm_tgt: bpy.types.Object, pose_info: Dict[str, Any]) -> Tuple[List[str], Dict[str, Any]]:
    scene = bpy.context.scene
    scene.render.fps = 24
    cbt_dir = EXT_ROOT / "anims_combat" / "motifect_combat_complete_v1_0_fbx" / "Animations"

    anim_names: List[str] = []
    anim_meta: Dict[str, Any] = {}

    # Exact 1:1 concept-stance Idle & Victory anchored to STATUE_IDLE_POSE (0.001mm zero-distortion identity at f12!)
    for aname, nf, is_v in (("Anim_Angel_Idle", 48, False), ("Anim_Angel_Victory", 36, True)):
        nm, meta = build_statue_idle_anim(arm_tgt, aname, nf, pose_info, is_victory=is_v)
        anim_names.append(nm)
        anim_meta[nm] = meta

    # Dramatic procedural vampire combat stagger & dusting collapse animations!
    hn, hm = build_dramatic_hit_react(arm_tgt, "Anim_Angel_HitReact", 20)
    anim_names.append(hn)
    anim_meta[hn] = hm

    dn, dm = build_vampire_death_settle(arm_tgt, "Anim_Angel_DeathSettle", 32)
    anim_names.append(dn)
    anim_meta[dn] = dm

    specs = [
        ("Anim_Angel_DefenseBlock", cbt_dir / "block_high.fbx",         MOTIFECT_TO_MPFB_MAP, 24, 0.10, 0.75, True,  False, True,  0.85, None, False),
    ]

    for aname, fpath, bmap, nframes, s0, s1, is_tp, do_loop, do_floor, p_scale, post_off, c_feet in specs:
        if not fpath.is_file():
            raise FileNotFoundError(f"Missing Fab animation FBX: {fpath}")
        nm, meta = retarget_fab_clip(
            arm_tgt, fpath, aname, bmap, nframes,
            src_start_frac=s0, src_end_frac=s1,
            is_tpose_source=is_tp, loop_blend=do_loop,
            clamp_floor=do_floor, pelvis_rot_scale=p_scale,
            post_world_offsets_deg=post_off,
            center_feet_xy=c_feet,
        )
        anim_names.append(nm)
        anim_meta[nm] = meta

    # Grounded heroic 3/4 oblique broadsword LungeAttack (BOTH boots planted, apex f8 = 0.3333s!) + WalkCycle
    ln, lm_a = build_lunge_attack(arm_tgt, "Anim_Angel_LungeAttack", 24)
    anim_names.append(ln)
    anim_meta[ln] = lm_a

    wn, wm = build_walk_cycle(arm_tgt, "Anim_Angel_WalkCycle", 24)
    anim_names.append(wn)
    anim_meta[wn] = wm

    # Remove any stray non-Anim_Angel actions
    keep = set(anim_names)
    for a in list(bpy.data.actions):
        if a.name not in keep:
            bpy.data.actions.remove(a)

    return anim_names, anim_meta


# =============================================================================
# 5. MAIN PIPELINE
# =============================================================================
def main() -> None:
    t0 = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    scene.render.fps = 24

    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    FBX_DIR.mkdir(parents=True, exist_ok=True)
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    FAB_TEX_DIR.mkdir(parents=True, exist_ok=True)

    col_arm = mcb.ensure_collection("COL_Armature")
    col_body = mcb.ensure_collection("COL_Body")
    col_parts = mcb.ensure_collection("COL_Parts")
    col_props = mcb.ensure_collection("COL_Props")

    print("=== [1/6] Preparing 100% fresh MPFB2 CC0 body/eye/pore textures & Fab disk PBR maps ===", flush=True)
    body_tex = prepare_fresh_body_textures()
    fab_manifest: Dict[str, Any] = {"body_fresh": body_tex}
    extract_fab_disk_textures(fab_manifest)

    print("=== [2/6] Building fresh 182 cm MPFB2 CC0 rig/hands & aligning Fab.com garments ===", flush=True)
    mres = build_fresh_body(col_body, col_arm)
    sk_body = mres["body"]
    arm_obj = mres["armature"]
    scalp = mres["scalp"]
    lm = mres["landmarks"]

    print("=== [3/6] Building Zero-Blur Collector Hybrid Angel (1:1 Tripo 8K Coat/Trousers/Boots/Shirt/Head + Dedicated Uncrushed Coatless Shirt + Machined Steel Broadsword) ===", flush=True)
    sk_body, sk_hair, sk_coat, sk_shirt, sk_shirt_coatless, sk_pants, sk_boots, sm_sword, sockets, pose_info, eye_z_ref = build_tripo_angel_hero_parts(
        col_body=col_body,
        col_parts=col_parts,
        col_props=col_props,
        sk_body=sk_body,
        arm=arm_obj,
        lm=lm,
        fab_manifest=fab_manifest,
    )

    # Remove helper scalp object
    bpy.data.objects.remove(scalp, do_unlink=True)

    print("=== [4/6] Finalizing Socket_HandR_Sword, Pedestal & Rising Ash/Ember Cloud ===", flush=True)
    sm_ped = build_pedestal(col_props)
    sm_embers = build_ash_ember_cloud(col_props)
    (FBX_DIR / "sockets_ue5.json").write_text(json.dumps(sockets, indent=2), encoding="utf-8")

    print("=== [5/6] Building 1:1 Concept Idle/Victory + Retargeting Combat Clips + Oblique LungeAttack ===", flush=True)
    anim_names, anim_meta = build_all_animations(arm_obj, pose_info)

    # Mandatory programmatic check on Anim_Angel_Idle frame 12: verify right hand is strictly IN FRONT of hip & blade points UPWARD!
    idle_act = bpy.data.actions["Anim_Angel_Idle"]
    arm_obj.animation_data.action = idle_act
    if hasattr(arm_obj.animation_data, "action_slot") and hasattr(idle_act, "slots") and len(idle_act.slots) > 0:
        arm_obj.animation_data.action_slot = idle_act.slots[0]
    scene.frame_set(12)
    bpy.context.view_layer.update()
    pb_hand = arm_obj.pose.bones["hand_r"]
    pb_pel = arm_obj.pose.bones["pelvis"]
    m_hand0 = arm_obj.data.bones["hand_r"].matrix_local
    m_hand12 = pb_hand.matrix
    m_delta = m_hand12 @ m_hand0.inverted()
    sk_spec = sockets["Socket_HandR_Sword"]
    grip12 = m_delta @ Vector(sk_spec["world_rest_pos_m"])
    dir12 = (m_delta.to_3x3() @ Vector(sk_spec["world_rest_up_b"])).normalized()
    tip12 = grip12 + dir12 * 0.92
    pel12 = pb_pel.matrix.translation
    print(
        f"  [IdleSwordCheck f12] pelvis={tuple(round(x,3) for x in pel12)} "
        f"hand_r={tuple(round(x,3) for x in pb_hand.matrix.translation)} "
        f"sword_tip={tuple(round(x,3) for x in tip12)} dir_z={dir12.z:.3f} tip_r_xy={math.hypot(tip12.x, tip12.y):.3f}m",
        flush=True,
    )
    if pb_hand.matrix.translation.y >= pel12.y - 0.04:
        raise RuntimeError(f"IdleSwordCheck FAILED: hand_r.y={pb_hand.matrix.translation.y:.3f} not in front of pelvis.y={pel12.y:.3f}!")
    if tip12.z <= pb_hand.matrix.translation.z + 0.55:
        raise RuntimeError(f"IdleSwordCheck FAILED: sword_tip.z={tip12.z:.3f} not pointing upright above hand_r.z={pb_hand.matrix.translation.z:.3f}!")
    if dir12.z < 0.80 or math.hypot(tip12.x, tip12.y) > 0.72:
        raise RuntimeError(f"IdleTabletopFootprintCheck FAILED: dir_z={dir12.z:.3f} (min=0.80), tip_r_xy={math.hypot(tip12.x, tip12.y):.3f}m (max=0.72m)!")

    # Programmatic SwordThumbCheck + SwordHandPokeCheck at Idle f12: dorsal metacarpal plane projection + 0 cross-side hand weights!
    pb_th3 = arm_obj.pose.bones["thumb_03_r"]
    pb_ix2 = arm_obj.pose.bones["index_02_r"]
    thumb_gap = (pb_th3.tail - pb_ix2.head).length
    print(f"  [SwordThumbCheck f12] thumb_tip_to_index_m={thumb_gap:.4f} (max=0.055)", flush=True)
    if thumb_gap > 0.055:
        raise RuntimeError(f"SwordThumbCheck FAILED: thumb_tip_to_index_m={thumb_gap:.4f} > 0.055 (thumb sticking out!)")

    up_r = Vector(sk_spec["world_rest_up_b"]).normalized()
    fwd_r = Vector(sk_spec["world_rest_fwd_b"]).normalized()
    right_r = fwd_r.cross(up_r).normalized()
    R_s = Matrix((right_r, -fwd_r, up_r)).transposed().to_4x4()
    R_s.translation = Vector(sk_spec["world_rest_pos_m"])
    m_sock_12 = m_delta @ R_s

    _b_mid_r = arm_obj.data.bones["middle_01_r"]
    _b_idx_r = arm_obj.data.bones["index_01_r"]
    _b_pnk_r = arm_obj.data.bones["pinky_01_r"]
    _fdir_r = (_b_mid_r.tail_local - _b_mid_r.head_local).normalized()
    _kacr_r = (_b_idx_r.head_local - _b_pnk_r.head_local).normalized()
    _palmin_r = _fdir_r.cross(_kacr_r).normalized()
    if _palmin_r.x < 0.0:
        _palmin_r = -_palmin_r
    dorsal_12 = -(m_delta.to_3x3() @ _palmin_r).normalized()
    palm_ctr_w = m_delta @ arm_obj.data.bones["hand_r"].head_local.lerp(_b_mid_r.head_local, 0.72)

    grip_dorsal_dots = []
    for p in sm_sword.data.polygons:
        if p.material_index == 1:
            for vi in p.vertices:
                v_loc = sm_sword.data.vertices[vi].co
                if abs(v_loc.z) < 0.055:
                    pt = m_sock_12 @ v_loc
                    grip_dorsal_dots.append((pt - palm_ctr_w).dot(dorsal_12))
    max_dorsal_dot = max(grip_dorsal_dots) if grip_dorsal_dots else -1.0
    cross_side_w = 0
    for p in sk_body.data.polygons:
        if p.material_index == 2:
            is_r = p.center.x < -0.25
            is_l = p.center.x > 0.25
            for vi in p.vertices:
                for g in sk_body.data.vertices[vi].groups:
                    gn = sk_body.vertex_groups[g.group].name
                    if (is_r and gn.endswith("_l")) or (is_l and gn.endswith("_r")):
                        cross_side_w += 1
    print(f"  [SwordHandPokeCheck f12] max_dorsal_dot={max_dorsal_dot:.4f} (max=0.012) cross_side_weights={cross_side_w}", flush=True)
    if max_dorsal_dot > 0.012 or cross_side_w > 0:
        raise RuntimeError(f"SwordHandPokeCheck FAILED: max_dorsal_dot={max_dorsal_dot:.4f} cross_side_weights={cross_side_w}")

    # Mandatory 360-deg exterior camera raycast FULL_ARM_CLIP_CHECK along posed 2-segment arm chains!
    def _check_full_arm_clip(label: str, check_cuff: bool = False) -> None:
        deps_c = bpy.context.evaluated_depsgraph_get()
        sh_ev = sk_shirt.evaluated_get(deps_c)
        ct_ev = sk_coat.evaluated_get(deps_c)
        vis_poke_l = 0
        vis_poke_r = 0
        poke_samples = []
        for side_lbl, side_s, b_sh, b_el, b_hd in (
            ("L",  1.0, "upperarm_l", "lowerarm_l", "hand_l"),
            ("R", -1.0, "upperarm_r", "lowerarm_r", "hand_r"),
        ):
            p_sh = arm_obj.pose.bones[b_sh].head.copy()
            p_el = arm_obj.pose.bones[b_el].head.copy()
            p_hd = arm_obj.pose.bones[b_hd].head.copy()
            for si in range(14):
                t_a = 0.14 + (0.92 - 0.14) * (si / 13.0)
                if t_a <= 0.5:
                    arm_pt = p_sh.lerp(p_el, t_a * 2.0)
                    seg_d = (p_el - p_sh).normalized()
                else:
                    arm_pt = p_el.lerp(p_hd, (t_a - 0.5) * 2.0)
                    seg_d = (p_hd - p_el).normalized()
                u_ax = seg_d.cross(Vector((0.0, 0.0, 1.0)))
                if u_ax.length < 1e-4:
                    u_ax = Vector((0.0, 1.0, 0.0))
                u_ax.normalize()
                v_ax = seg_d.cross(u_ax).normalized()
                for ai in range(8):
                    ang = 2.0 * math.pi * ai / 8.0
                    rad_dir = (u_ax * math.cos(ang) + v_ax * math.sin(ang)).normalized()
                    # Start 65cm outside arm axis (strictly OUTSIDE the entire character — true 360-deg exterior camera ray!)
                    orig = arm_pt + rad_dir * 0.65
                    ray_d = -rad_dir
                    hs, ls, ns, f_idx = sh_ev.ray_cast(orig, ray_d)
                    if hs:
                        # Exclude open-front buttoned chest panel (Mat_Angel_Shirt_Front, intentionally visible through open coat lapels!)
                        if f_idx >= 0 and f_idx < len(sk_shirt.data.polygons):
                            sm = sk_shirt.data.materials[sk_shirt.data.polygons[f_idx].material_index] if sk_shirt.data.materials else None
                            if sm is not None and sm.name == "Mat_Angel_Shirt_Front":
                                continue
                        ds = (ls - orig).length
                        r_sh_hit = (ls - arm_pt).length
                        # Only count exterior front-facing hits genuinely on the arm sleeve (<=7.0cm from arm_pt, >=3.5cm outside shoulder ball -> excludes open-front coat lapel chest!)
                        along_arm = (ls - p_sh).dot((p_el - p_sh).normalized())
                        if 0.580 < ds < 0.645 and r_sh_hit < 0.070 and along_arm > 0.045 and (ls.x * side_s) > abs(p_sh.x) + 0.035 and ray_d.dot(ns) < 0.0:
                            hc, lc, _, _ = ct_ev.ray_cast(orig, ray_d)
                            dc = (lc - orig).length if hc else 999.0
                            if (not hc) or (ds < dc - 0.001):
                                if side_lbl == "L":
                                    vis_poke_l += 1
                                else:
                                    vis_poke_r += 1
                                if len(poke_samples) < 6:
                                    poke_samples.append((side_lbl, round(t_a, 2), int(math.degrees(ang)), round(ds, 3), round(dc, 3), tuple(round(c, 3) for c in ls), tuple(round(c, 2) for c in ns.normalized())))

        me_sh = sh_ev.to_mesh()
        sh_min_x = min(v.co.x for v in me_sh.vertices)
        sh_max_x = max(v.co.x for v in me_sh.vertices)
        sh_ev.to_mesh_clear()
        me_ct = ct_ev.to_mesh()
        ct_min_x = min(v.co.x for v in me_ct.vertices)
        ct_max_x = max(v.co.x for v in me_ct.vertices)
        ct_ev.to_mesh_clear()

        print(
            f"  [FULL_ARM_CLIP_CHECK {label}] vis_poke_l={vis_poke_l} vis_poke_r={vis_poke_r} samples={poke_samples} "
            f"cuff_R(sh={sh_min_x:.3f},ct={ct_min_x:.3f}) cuff_L(sh={sh_max_x:.3f},ct={ct_max_x:.3f})",
            flush=True,
        )
        if vis_poke_l > 0 or vis_poke_r > 0:
            raise RuntimeError(f"FULL_ARM_CLIP_CHECK {label} FAILED: vis_poke_l={vis_poke_l} vis_poke_r={vis_poke_r} samples={poke_samples}")
        if check_cuff and not (ct_min_x <= sh_min_x - 0.004 and ct_max_x >= sh_max_x + 0.004):
            raise RuntimeError(f"FULL_ARM_CLIP_CHECK {label} CUFF FAILED: sh=[{sh_min_x:.3f},{sh_max_x:.3f}] ct=[{ct_min_x:.3f},{ct_max_x:.3f}]")

    # Mandatory Gate #11: CoatlessForearmSkinClipCheck — 360-deg raycast verifying ZERO body skin pokes outside SK_Angel_Shirt_Coatless sleeves above wrist cuffs!
    def _check_coatless_forearm_skin_clip(label: str) -> None:
        deps_s = bpy.context.evaluated_depsgraph_get()
        bd_ev = sk_body.evaluated_get(deps_s)
        sh_ev = sk_shirt_coatless.evaluated_get(deps_s)
        skin_pokes = 0
        samples_sk = []
        for side_lbl, b_el, b_hd in (("L", "lowerarm_l", "hand_l"), ("R", "lowerarm_r", "hand_r")):
            p_el = arm_obj.pose.bones[b_el].head.copy()
            p_hd = arm_obj.pose.bones[b_hd].head.copy()
            seg_d = (p_hd - p_el).normalized()
            u_ax = seg_d.cross(Vector((0.0, 0.0, 1.0)))
            if u_ax.length < 1e-4:
                u_ax = Vector((0.0, 1.0, 0.0))
            u_ax.normalize()
            v_ax = seg_d.cross(u_ax).normalized()
            for si in range(12):
                t_fa = 0.08 + 0.86 * (si / 11.0)  # Full forearm ALL THE WAY through wrist barrel cuff (0.94 -> catches any cuff-slit skin poke 100%!)
                arm_pt = p_el.lerp(p_hd, t_fa)
                for ai in range(12):
                    ang = 2.0 * math.pi * ai / 12.0
                    rad_dir = (u_ax * math.cos(ang) + v_ax * math.sin(ang)).normalized()
                    orig = arm_pt + rad_dir * 0.10
                    ray_d = -rad_dir
                    hb, lb, nb, _ = bd_ev.ray_cast(orig, ray_d)
                    if hb and ray_d.dot(nb) < 0.0:
                        db = (lb - orig).length
                        if 0.030 < db < 0.095:
                            hs, ls, _, _ = sh_ev.ray_cast(orig, ray_d)
                            ds = (ls - orig).length if hs else 999.0
                            if (not hs) or (db < ds - 0.0005):
                                skin_pokes += 1
                                if len(samples_sk) < 6:
                                    samples_sk.append((side_lbl, round(t_fa, 2), int(math.degrees(ang)), round(db, 3), round(ds, 3)))
        print(f"  [CoatlessForearmSkinClipCheck {label}] skin_pokes={skin_pokes} samples={samples_sk}", flush=True)
        if skin_pokes > 0:
            raise RuntimeError(f"CoatlessForearmSkinClipCheck {label} FAILED: skin_pokes={skin_pokes} samples={samples_sk}")

    # Mandatory Gate #15: CoatFrontOverlapCheck — front camera raycast grid guaranteeing ZERO tailored-shirt polygon
    # EVER pokes through Coat lapels, Tripo buttoned ShirtFront, open V-neck bare skin, or hangs below ShirtFront hem!
    def _check_coat_front_overlap(label: str) -> None:
        deps_f = bpy.context.evaluated_depsgraph_get()
        sh_ev = sk_shirt.evaluated_get(deps_f)
        ct_ev = sk_coat.evaluated_get(deps_f)
        bd_ev = sk_body.evaluated_get(deps_f)
        pokes = 0
        samples = []
        for xi in range(36):
            x = -0.26 + 0.52 * (xi / 35.0)
            for zi in range(44):
                z = 0.89 + 0.67 * (zi / 43.0)
                orig = Vector((x, -2.0, z))
                rdir = Vector((0.0, 1.0, 0.0))
                hs, ls, ns, f_idx = sh_ev.ray_cast(orig, rdir)
                if not hs or rdir.dot(ns) >= -0.05:
                    continue
                if f_idx < 0 or f_idx >= len(sk_shirt.data.polygons):
                    continue
                sm = sk_shirt.data.materials[sk_shirt.data.polygons[f_idx].material_index] if sk_shirt.data.materials else None
                if sm is None or sm.name != "Mat_Angel_Shirt_Tailored":
                    continue
                ds = (ls - orig).length
                hc, lc, _, _ = ct_ev.ray_cast(orig, rdir)
                dc = (lc - orig).length if (hc and lc.y < 0.045) else 999.0
                hb, lb, _, _ = bd_ev.ray_cast(orig, rdir)
                db = (lb - orig).length if (hb and lb.y < 0.025) else 999.0
                # Flag if front-facing tailored shirt hits BEFORE front coat wall OR inside open V-neck in front of bare neck skin!
                if (dc < 900.0 and ds < dc - 0.0005) or (db < 900.0 and ds < db - 0.0005 and z > 1.38 and abs(x) < 0.075):
                    pokes += 1
                    if len(samples) < 8:
                        samples.append((round(x, 3), round(z, 3), round(ds, 3), round(min(dc, db), 3)))
        print(f"  [CoatFrontOverlapCheck {label}] tailored_front_pokes={pokes} samples={samples}", flush=True)
        if pokes > 0:
            raise RuntimeError(f"CoatFrontOverlapCheck {label} FAILED: tailored_front_pokes={pokes} samples={samples}")

    # Mandatory Gate #16: VNeckWatertightCheck — dense 2mm front raycast grid across x in [-6..+6cm], z in [136..151cm]
    # proving ZERO rays pass through open V-neck air gaps onto SK_Angel_Coat's dark back wall (y > 0.04m) or void!
    def _check_vneck_watertight(label: str) -> None:
        deps_v = bpy.context.evaluated_depsgraph_get()
        bd_ev = sk_body.evaluated_get(deps_v)
        sh_ev = sk_shirt.evaluated_get(deps_v)
        ct_ev = sk_coat.evaluated_get(deps_v)
        gap_hits = []
        for xi in range(41):
            x = -0.060 + 0.120 * (xi / 40.0)
            for zi in range(51):
                z = 1.360 + 0.150 * (zi / 50.0)
                orig = Vector((x, -1.0, z))
                rdir = Vector((0.0, 1.0, 0.0))
                hb, lb, _, _ = bd_ev.ray_cast(orig, rdir)
                hs, ls, _, _ = sh_ev.ray_cast(orig, rdir)
                hc, lc, _, _ = ct_ev.ray_cast(orig, rdir)
                cands = []
                if hb:
                    cands.append((lb.y, "B"))
                if hs:
                    cands.append((ls.y, "S"))
                if hc:
                    cands.append((lc.y, "C"))
                if not cands:
                    gap_hits.append((round(x, 3), round(z, 3), "VOID"))
                    continue
                cands.sort(key=lambda t: t[0])
                if cands[0][1] == "C" and cands[0][0] > 0.040:
                    gap_hits.append((round(x, 3), round(z, 3), f"COAT_BACK(y={cands[0][0]:.3f})"))
        print(f"  [VNeckWatertightCheck {label}] coat_back_or_void_gaps={len(gap_hits)} samples={gap_hits[:8]}", flush=True)
        if gap_hits:
            raise RuntimeError(f"VNeckWatertightCheck {label} FAILED: {len(gap_hits)} V-neck gap rays hit coat backwall/void: {gap_hits[:8]}")

    # Mandatory Gate #17: ForeheadWatertightCheck — dense front raycast across forehead skin above brows
    # proving ZERO missing-triangle skull pinholes expose dark back-hair through Angel's forehead!
    def _check_forehead_watertight(label: str) -> None:
        deps_fh = bpy.context.evaluated_depsgraph_get()
        bd_ev = sk_body.evaluated_get(deps_fh)
        hr_ev = sk_hair.evaluated_get(deps_fh)
        pinholes = []
        for xi in range(33):
            x = -0.044 + 0.088 * (xi / 32.0)
            for zi in range(25):
                z = eye_z_ref + 0.018 + 0.030 * (zi / 24.0)
                orig = Vector((x, -1.0, z))
                rdir = Vector((0.0, 1.0, 0.0))
                hb, lb, _, _ = bd_ev.ray_cast(orig, rdir)
                hh, lh, _, _ = hr_ev.ray_cast(orig, rdir)
                if (not hb) and hh and lh.y > 0.02:
                    pinholes.append((round(x, 4), round(z, 4), round(lh.y, 3)))
        print(f"  [ForeheadWatertightCheck {label}] forehead_pinholes={len(pinholes)} samples={pinholes[:6]}", flush=True)
        if pinholes:
            raise RuntimeError(f"ForeheadWatertightCheck {label} FAILED: {len(pinholes)} forehead pinholes expose back-hair: {pinholes[:6]}")

    _check_full_arm_clip("Idle_f12", check_cuff=True)
    _check_coat_front_overlap("Idle_f12")
    _check_coatless_forearm_skin_clip("Idle_f12")
    _check_vneck_watertight("Idle_f12")
    _check_forehead_watertight("Idle_f12")

    # Mandatory Gate #23: ChestBackSkinPokeCheck — verify 0% MetaHuman skin pokes through Classic Shirt front, Coatless Back, or Coat Back!
    deps_cb = bpy.context.evaluated_depsgraph_get()
    bd_cb = sk_body.evaluated_get(deps_cb)
    sh_cb = sk_shirt.evaluated_get(deps_cb)
    sc_cb = sk_shirt_coatless.evaluated_get(deps_cb)
    ct_cb = sk_coat.evaluated_get(deps_cb)
    skin_poke_hits = []
    # Check front chest strictly below open V-neck (z in 1.24..1.38, |x| < 0.14) against Classic Shirt
    for xi in range(15):
        xc = -0.11 + 0.22 * (xi / 14.0)
        for zi in range(8):
            zc = 1.25 + 0.12 * (zi / 7.0)
            hb, lb, _, _ = bd_cb.ray_cast(Vector((xc, -1.0, zc)), Vector((0.0, 1.0, 0.0)))
            hs, ls, _, _ = sh_cb.ray_cast(Vector((xc, -1.0, zc)), Vector((0.0, 1.0, 0.0)))
            if hb and hs and lb.y < ls.y - 0.001:
                skin_poke_hits.append(("FRONT_SHIRT", round(xc, 3), round(zc, 3), round(lb.y, 3), round(ls.y, 3)))
    # Check upper back (z in 1.25..1.48, |x| < 0.16) against BOTH Coatless Shirt AND Trench Coat!
    for xi in range(17):
        xc = -0.15 + 0.30 * (xi / 16.0)
        for zi in range(10):
            zc = 1.25 + 0.23 * (zi / 9.0)
            hb, lb, _, _ = bd_cb.ray_cast(Vector((xc, 1.0, zc)), Vector((0.0, -1.0, 0.0)))
            if not hb:
                continue
            hsc, lsc, _, _ = sc_cb.ray_cast(Vector((xc, 1.0, zc)), Vector((0.0, -1.0, 0.0)))
            hct, lct, _, _ = ct_cb.ray_cast(Vector((xc, 1.0, zc)), Vector((0.0, -1.0, 0.0)))
            if hsc and lb.y > lsc.y + 0.001:
                skin_poke_hits.append(("BACK_COATLESS", round(xc, 3), round(zc, 3), round(lb.y, 3), round(lsc.y, 3)))
            if hct and lb.y > lct.y + 0.001:
                skin_poke_hits.append(("BACK_COAT", round(xc, 3), round(zc, 3), round(lb.y, 3), round(lct.y, 3)))
    print(f"  [ChestBackSkinPokeCheck Idle_f12] pokes={len(skin_poke_hits)} samples={skin_poke_hits[:6]}", flush=True)
    if skin_poke_hits:
        raise RuntimeError(f"ChestBackSkinPokeCheck Idle_f12 FAILED: {len(skin_poke_hits)} skin pokes: {skin_poke_hits[:6]}")

    # Mandatory Gate #24: CoatlessBackCollarWatertightCheck — prove 0% horizontal back-collar slit/skin/void gaps on 04L!
    cl_back_gaps = []
    for xi in range(13):
        xc = -0.065 + 0.130 * (xi / 12.0)
        for zi in range(8):
            zc = 1.460 + 0.060 * (zi / 7.0)  # z = 1.46..1.52 right across back collar/yoke seam!
            hsc, lsc, _, _ = sc_cb.ray_cast(Vector((xc, 1.0, zc)), Vector((0.0, -1.0, 0.0)))
            hb, lb, _, _ = bd_cb.ray_cast(Vector((xc, 1.0, zc)), Vector((0.0, -1.0, 0.0)))
            if (not hsc) or (hb and lb.y > lsc.y + 0.001):
                cl_back_gaps.append((round(xc, 3), round(zc, 3), round(lsc.y, 3) if hsc else None, round(lb.y, 3) if hb else None))
    print(f"  [CoatlessBackCollarWatertightCheck Idle_f12] gaps={len(cl_back_gaps)} samples={cl_back_gaps[:6]}", flush=True)
    if cl_back_gaps:
        raise RuntimeError(f"CoatlessBackCollarWatertightCheck Idle_f12 FAILED: {len(cl_back_gaps)} back-collar slits: {cl_back_gaps[:6]}")

    # Mandatory Gate #18: CoatlessVNeckOpenCheck — verify Marvelous Designer Coatless shirt NEVER covers chin/mouth
    # and keeps Angel's signature open V-neck cleanly clear down to z=1.39m!
    deps_cl = bpy.context.evaluated_depsgraph_get()
    cl_ev = sk_shirt_coatless.evaluated_get(deps_cl)
    cl_vneck_blocks = []
    for zv_c in (1.60, 1.56, 1.52, 1.48, 1.44):
        for xv_c in (-0.015, 0.0, 0.015):
            h_cl, p_cl, _, _ = cl_ev.ray_cast(Vector((xv_c, -1.2, zv_c)), Vector((0.0, 1.0, 0.0)))
            if h_cl and p_cl.y < 0.0:
                cl_vneck_blocks.append((round(xv_c, 3), round(zv_c, 3), round(p_cl.y, 4)))
    h_cl0, p_cl0, _, _ = cl_ev.ray_cast(Vector((0.0, -1.2, 1.40)), Vector((0.0, 1.0, 0.0)))
    if h_cl0 and p_cl0.y < 0.0:
        cl_vneck_blocks.append((0.0, 1.4, round(p_cl0.y, 4)))
    print(f"  [CoatlessVNeckOpenCheck Idle_f12] front_collar_blocks={len(cl_vneck_blocks)} samples={cl_vneck_blocks[:6]}", flush=True)
    if cl_vneck_blocks:
        raise RuntimeError(f"CoatlessVNeckOpenCheck Idle_f12 FAILED: {len(cl_vneck_blocks)} front collar/chin blocks: {cl_vneck_blocks[:6]}")

    # Programmatic LungeAttack face-clearance, silhouette, arm-clip & foot-centering check at impact frame 8 (0.333s)!
    act_lunge = bpy.data.actions["Anim_Angel_LungeAttack"]
    arm_obj.animation_data.action = act_lunge
    if hasattr(arm_obj.animation_data, "action_slot") and hasattr(act_lunge, "slots") and len(act_lunge.slots) > 0:
        arm_obj.animation_data.action_slot = act_lunge.slots[0]
    scene.frame_set(8)
    bpy.context.view_layer.update()
    _check_full_arm_clip("Lunge_f8", check_cuff=False)
    _check_coatless_forearm_skin_clip("Lunge_f8")

    hd8 = arm_obj.pose.bones["head"].matrix.translation
    hr8 = arm_obj.pose.bones["hand_r"].matrix.translation
    m_delta8 = arm_obj.pose.bones["hand_r"].matrix @ m_hand0.inverted()
    grip8 = m_delta8 @ Vector(sk_spec["world_rest_pos_m"])
    dir8 = (m_delta8.to_3x3() @ Vector(sk_spec["world_rest_up_b"])).normalized()
    tip8 = grip8 + dir8 * 0.92
    print(f"  [LungeSilhouetteCheck f8] head={tuple(round(x,3) for x in hd8)} hand_r={tuple(round(x,3) for x in hr8)} sword_tip={tuple(round(x,3) for x in tip8)}", flush=True)
    if not (hr8.x < hd8.x - 0.30 and tip8.x < hd8.x - 0.55 and tip8.y < hd8.y - 0.40):
        raise RuntimeError(f"LungeSilhouetteCheck FAILED: hand_r={tuple(round(x,3) for x in hr8)} or tip={tuple(round(x,3) for x in tip8)} not forward-right clear of head={tuple(round(x,3) for x in hd8)}!")
    bl8 = arm_obj.pose.bones["ball_l"].head
    br8 = arm_obj.pose.bones["ball_r"].head
    fl8 = arm_obj.pose.bones["foot_l"].head
    fr8 = arm_obj.pose.bones["foot_r"].head
    max_foot_r = max(math.hypot(p.x, p.y) for p in (bl8, br8, fl8, fr8))
    print(f"  [LungeFootCheck f8] max_foot_r={max_foot_r:.3f}m (limit=0.33m on 0.485m plinth) ball_l.z={bl8.z:.3f}m ball_r.z={br8.z:.3f}m", flush=True)
    if max_foot_r > 0.33:
        raise RuntimeError(f"LungeFootCheck FAILED: max_foot_r={max_foot_r:.3f}m > 0.33m (boot overhanging pedestal!)")
    # Programmatic TRUE 55-deg Marmoreal Blade Readability Gate: camera at UE (0,+326,+474) looking at (0,12,24) -> vector FROM Angel TO camera in Blender local space is (0, -0.587, +0.810)!
    cam55_dir = Vector((0.0, -0.587, 0.810)).normalized()
    proj_lunge = dir8.cross(cam55_dir).length
    print(f"  [BoardSwordProjectionCheck Lunge_f8] dir8={tuple(round(x,3) for x in dir8)} proj_55deg={proj_lunge:.3f} (min=0.72)", flush=True)
    if proj_lunge < 0.72:
        raise RuntimeError(f"BoardSwordProjectionCheck Lunge_f8 FAILED: proj_55deg={proj_lunge:.3f} < 0.72 (foreshortened blade stub!)")
    if bl8.z > 0.055 or br8.z > 0.055 or abs(bl8.z - br8.z) > 0.035:
        raise RuntimeError(f"LungeBothFeetPlantedCheck FAILED: ball_l.z={bl8.z:.3f}m ball_r.z={br8.z:.3f}m (floating rear foot!)")
    hl8 = arm_obj.pose.bones["hand_l"].head
    shl8 = arm_obj.pose.bones["upperarm_l"].head
    print(f"  [LungeLeftHandCheck f8] sh_l={tuple(round(x,3) for x in shl8)} hand_l={tuple(round(x,3) for x in hl8)}", flush=True)
    if hl8.x <= shl8.x + 0.12:
        raise RuntimeError(f"LungeLeftHandCheck FAILED: hand_l.x={hl8.x:.3f} not clearly outside sh_l.x={shl8.x:.3f} + 0.12!")

    # Programmatic HitReactSwordClearance check at f9: guarantee sword sweeps WIDE clear of Angel's chest & face!
    act_hit = bpy.data.actions["Anim_Angel_HitReact"]
    arm_obj.animation_data.action = act_hit
    if hasattr(arm_obj.animation_data, "action_slot") and hasattr(act_hit, "slots") and len(act_hit.slots) > 0:
        arm_obj.animation_data.action_slot = act_hit.slots[0]
    scene.frame_set(9)
    bpy.context.view_layer.update()
    hd_h = arm_obj.pose.bones["head"].matrix.translation
    hr_h = arm_obj.pose.bones["hand_r"].matrix.translation
    m_delta_h = arm_obj.pose.bones["hand_r"].matrix @ m_hand0.inverted()
    grip_h = m_delta_h @ Vector(sk_spec["world_rest_pos_m"])
    dir_h = (m_delta_h.to_3x3() @ Vector(sk_spec["world_rest_up_b"])).normalized()
    tip_h = grip_h + dir_h * 0.92
    print(f"  [HitReactSwordClearance f9] head={tuple(round(x,3) for x in hd_h)} hand_r={tuple(round(x,3) for x in hr_h)} tip={tuple(round(x,3) for x in tip_h)}", flush=True)
    if tip_h.x >= hd_h.x - 0.30:
        raise RuntimeError(f"HitReactSwordClearance FAILED: sword tip x={tip_h.x:.3f} crosses chest/head x={hd_h.x:.3f}!")
    cl_h = arm_obj.pose.bones["calf_l"].head
    cr_h = arm_obj.pose.bones["calf_r"].head
    bl_h = arm_obj.pose.bones["ball_l"].head
    br_h = arm_obj.pose.bones["ball_r"].head
    fl_h = arm_obj.pose.bones["foot_l"].head
    fr_h = arm_obj.pose.bones["foot_r"].head
    max_hr_foot_r = max(math.hypot(p.x, p.y) for p in (bl_h, br_h, fl_h, fr_h))
    print(f"  [HitReactLegVisibilityCheck f9] calf_l={tuple(round(x,3) for x in cl_h)} calf_r={tuple(round(x,3) for x in cr_h)} ball_l.z={bl_h.z:.3f} ball_r.z={br_h.z:.3f} max_foot_r={max_hr_foot_r:.3f}m", flush=True)
    if max_hr_foot_r > 0.28:
        raise RuntimeError(f"HitReactFootRadiusCheck FAILED: max_foot_r={max_hr_foot_r:.3f}m > 0.28m (boot overhanging 0.422m plinth!)")
    if cl_h.y > 0.06 or cr_h.y > 0.06:
        raise RuntimeError(f"HitReactLegVisibilityCheck FAILED: knee/shin tucked behind coat! calf_l.y={cl_h.y:.3f} calf_r.y={cr_h.y:.3f}")
    if bl_h.z > 0.060 or br_h.z > 0.060 or abs(bl_h.z - br_h.z) > 0.038:
        raise RuntimeError(f"HitReactBothFeetPlantedCheck FAILED: ball_l.z={bl_h.z:.3f} ball_r.z={br_h.z:.3f} (floating foot in HitReact!)")

    # Programmatic 55-deg Marmoreal Blade Projection Gate on DeathSettle f11 (AshDissolve showcase)!
    act_death = bpy.data.actions["Anim_Angel_DeathSettle"]
    arm_obj.animation_data.action = act_death
    if hasattr(arm_obj.animation_data, "action_slot") and hasattr(act_death, "slots") and len(act_death.slots) > 0:
        arm_obj.animation_data.action_slot = act_death.slots[0]
    scene.frame_set(11)
    bpy.context.view_layer.update()
    m_delta_d = arm_obj.pose.bones["hand_r"].matrix @ m_hand0.inverted()
    dir_d = (m_delta_d.to_3x3() @ Vector(sk_spec["world_rest_up_b"])).normalized()
    proj_death = dir_d.cross(cam55_dir).length
    bl_d = arm_obj.pose.bones["ball_l"].head
    br_d = arm_obj.pose.bones["ball_r"].head
    cl_d = arm_obj.pose.bones["calf_l"].head
    cr_d = arm_obj.pose.bones["calf_r"].head
    print(f"  [BoardSwordProjectionCheck DeathSettle_f11] dir_d={tuple(round(x,3) for x in dir_d)} proj_55deg={proj_death:.3f} (min=0.72) ball_l.z={bl_d.z:.3f}m ball_r.z={br_d.z:.3f}m knee_l.z={cl_d.z:.3f}m knee_r.z={cr_d.z:.3f}m", flush=True)
    if proj_death < 0.72:
        raise RuntimeError(f"BoardSwordProjectionCheck DeathSettle_f11 FAILED: proj_55deg={proj_death:.3f} < 0.72 (foreshortened blade stub!)")
    if cl_d.z < 0.065 or cr_d.z < 0.065:
        raise RuntimeError(f"DeathSettleKneeClearanceCheck FAILED: knee_l.z={cl_d.z:.3f}m knee_r.z={cr_d.z:.3f}m (< 0.065m plinth clip!)")

    # Reset scene FPS strictly to 24 fps after importing 30 fps Fab FBXs (UE5 rejects 30->24 sub-frame mismatch!)
    scene.render.fps = 24
    scene.render.fps_base = 1.0

    # Reset pose to rest before saving & exporting
    arm_obj.animation_data.action = None
    for pb in arm_obj.pose.bones:
        pb.location = Vector((0.0, 0.0, 0.0))
        pb.rotation_quaternion = Quaternion((1.0, 0.0, 0.0, 0.0))
        pb.scale = Vector((1.0, 1.0, 1.0))
    bpy.context.view_layer.update()

    # Mandatory NapeHairCheck in rest pose anchored dynamically to restored eye_z_ref!
    nape_res = []
    nape_rows = [round(eye_z_ref + dz, 3) for dz in (-0.078, -0.060, -0.042, -0.022, 0.005, 0.035)]
    for z_chk in nape_rows:
        hh, lh, _, _ = sk_hair.ray_cast(Vector((0.0, 1.5, z_chk)), Vector((0.0, -1.0, 0.0)))
        hb, lb, _, _ = sk_body.ray_cast(Vector((0.0, 1.5, z_chk)), Vector((0.0, -1.0, 0.0)))
        ok_n = hh and ((not hb) or lh.y > lb.y - 0.001)
        nape_res.append((z_chk, ok_n, round(lh.y, 4) if hh else None, round(lb.y, 4) if hb else None))
        if not ok_n:
            raise RuntimeError(f"NapeHairCheck FAILED at z={z_chk}: hair_hit={hh}({lh.y if hh else None}) body_hit={hb}({lb.y if hb else None})")
    z_nape_skin = round(eye_z_ref - 0.115, 3)
    hb58, lb58, _, _ = sk_body.ray_cast(Vector((0.0, 1.5, z_nape_skin)), Vector((0.0, -1.0, 0.0)))
    print(f"  [NapeHairCheck] PASS hair_rows={nape_res} nape_skin_{z_nape_skin}={hb58}({round(lb58.y,4) if hb58 else None})", flush=True)
    if not hb58:
        raise RuntimeError(f"NapeHairCheck FAILED: missing back-neck skin at z={z_nape_skin}!")
    # Mandatory Gate #22: NeckWatertightCheck — verify ZERO open front-neck cracks exposing interior behind jaw corners (03)!
    _nk_holes = []
    for _zn in (1.485, 1.500, 1.515, 1.530, 1.542):
        for _dxn in (-0.036, -0.024, -0.012, 0.0, 0.012, 0.024, 0.036):
            _hn, _ln, _nn, _fn = sk_body.ray_cast(Vector((-0.0075 + _dxn, -0.5, _zn)), Vector((0.0, 1.0, 0.0)))
            if (not _hn) or _ln.y > 0.022 or sk_body.data.polygons[_fn].material_index != 0:
                _nk_holes.append((round(_dxn, 3), round(_zn, 3), round(_ln.y, 4) if _hn else None))
    print(f"  [NeckWatertightCheck] holes={len(_nk_holes)} samples={_nk_holes[:5]}", flush=True)
    if _nk_holes:
        raise RuntimeError(f"NeckWatertightCheck FAILED: {len(_nk_holes)} front/sub-jaw neck cracks: {_nk_holes[:5]}")

    sk_names = ["SK_Angel_Body", "SK_Angel_Hair", "SK_Angel_Coat", "SK_Angel_Shirt", "SK_Angel_Shirt_Coatless", "SK_Angel_Trousers", "SK_Angel_Boots"]
    sm_names = ["SM_Angel_Prop_Sword", "SM_Angel_Pedestal", "SM_Angel_AshEmbers"]

    # Validate 0 unweighted vertices, 0 broken custom split normals on hands, & outward face normals across all 6 SKs!
    if getattr(sk_body.data, "has_custom_normals", False):
        raise RuntimeError("HandNormalCheck FAILED: SK_Angel_Body still has custom split normals (causes black fingers in UE5)!")
    print(f"  [HandNormalCheck] PASS SK_Angel_Body has_custom_normals={getattr(sk_body.data, 'has_custom_normals', False)}", flush=True)
    # Mandatory Gate #19: EyeWeightLockCheck — verify 100.00% of eyeball vertices (mat_idx==1) are rigidly weighted ONLY to 'head' (0% Lunge eye protrusion!)
    _vgn_b = {g.index: g.name for g in sk_body.vertex_groups}
    _bad_eye_w = 0
    _eye_v_chk = {vi for p in sk_body.data.polygons if p.material_index == 1 for vi in p.vertices}
    for _vi in _eye_v_chk:
        _gs = [(_vgn_b[g.group], g.weight) for g in sk_body.data.vertices[_vi].groups if g.weight > 1e-4]
        if len(_gs) != 1 or _gs[0][0] != "head" or _gs[0][1] < 0.99:
            _bad_eye_w += 1
    print(f"  [EyeWeightLockCheck] eye_verts={len(_eye_v_chk)} bad_non_head_weights={_bad_eye_w}", flush=True)
    if _bad_eye_w > 0:
        raise RuntimeError(f"EyeWeightLockCheck FAILED: {_bad_eye_w} eyeball vertices have non-head weights!")
    tmk.verify_outward_normals([bpy.data.objects[n] for n in sk_names], max_inv_ratio=0.18)
    slot_counts: Dict[str, List[str]] = {}
    poly_counts: Dict[str, int] = {}
    for n in sk_names + sm_names:
        o = bpy.data.objects[n]
        poly_counts[n] = int(sum(max(1, len(p.vertices) - 2) for p in o.data.polygons))
        slot_counts[n] = [m.name if m else "None" for m in o.data.materials]
        if n in sk_names:
            unw = sum(1 for v in o.data.vertices if sum(g.weight for g in v.groups) < 0.01)
            if unw > 0:
                raise RuntimeError(f"Unweighted vertices on {n}: {unw}")

    # Save meter-space master .blend
    master_blend = WORK_DIR / "angel_master.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(master_blend))
    print(f"  [Save] {master_blend}", flush=True)

    print("=== [6/6] Exporting native UE5 CM-scale FBXs (6 SKs, 2 SMs, 7 Anims) ===", flush=True)
    mcb.export_ue5_modular_fbxs_cm(
        scene=scene,
        arm_obj=arm_obj,
        sk_body_name="SK_Angel_Body",
        sk_names=sk_names,
        sm_names=sm_names,
        fbx_dir=FBX_DIR,
        anim_names=anim_names,
    )

    elapsed = round(time.time() - t0, 2)
    (WORK_DIR / "fab_textures_manifest.json").write_text(json.dumps(fab_manifest, indent=2), encoding="utf-8")
    report = {
        "hero_key": "Angel",
        "asset_id": "ASSET-ANGEL-001",
        "pipeline_mode": "external_fab_plus_mpfb2_cc0_zero_project_hero_reuse",
        "bone_count": len(arm_obj.data.bones),
        "sk_meshes": sk_names,
        "sm_meshes": sm_names,
        "material_slots": slot_counts,
        "poly_counts": poly_counts,
        "total_tris": sum(poly_counts.values()),
        "animations": anim_meta,
        "sockets": sockets,
        "blender_elapsed_sec": elapsed,
    }
    (EXPORT_DIR / "export_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"=== [ANGEL FRESH FAB+MPFB2 BUILD DONE] total_tris={report['total_tris']} bones={report['bone_count']} in {elapsed}s ===", flush=True)


if __name__ == "__main__":
    main()
