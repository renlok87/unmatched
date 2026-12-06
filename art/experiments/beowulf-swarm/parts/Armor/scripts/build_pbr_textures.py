"""Compose crisp export PBR texture sets into parts/Armor/export/textures/ (numpy + PIL).

Combines real CC0 PBR scans from art/material-library/cc0-raw/ with our procedural 4-in-1 chainmail,
3-strand Norse knotwork trim, 5M-face Tripo buckle bake, and shaggy directional bear-fur strands.
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from PIL import Image

PART = Path(__file__).resolve().parents[1]
REPO = PART.parents[4]
CC0 = REPO / "art/material-library/cc0-raw"
SRC_TEX = PART / "textures"
OUT = PART / "export/textures"
OUT.mkdir(parents=True, exist_ok=True)


def load_rgb(path: Path, size=None) -> np.ndarray:
    im = Image.open(path).convert("RGB")
    if size and im.size != size:
        im = im.resize(size, Image.LANCZOS)
    return np.asarray(im, dtype=np.float32) / 255.0


def load_gray(path: Path, size=None) -> np.ndarray:
    im = Image.open(path).convert("L")
    if size and im.size != size:
        im = im.resize(size, Image.LANCZOS)
    return np.asarray(im, dtype=np.float32) / 255.0


def save_rgb(arr: np.ndarray, path: Path) -> None:
    Image.fromarray(np.clip(arr * 255.0 + 0.5, 0, 255).astype(np.uint8)).save(path)


def save_gray(arr: np.ndarray, path: Path) -> None:
    Image.fromarray(np.clip(arr * 255.0 + 0.5, 0, 255).astype(np.uint8)).save(path)


def hex_rgb(h: str) -> np.ndarray:
    h = h.lstrip("#")
    return np.array([int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4)], dtype=np.float32)


def blend_normals_rnm(n1: np.ndarray, n2: np.ndarray, w2: float = 0.35) -> np.ndarray:
    """Blend two OpenGL tangent-space normals [0..1] keeping unit length and Z > 0."""
    a = n1 * 2.0 - 1.0
    b = (n2 * 2.0 - 1.0) * np.array([w2, w2, 1.0], dtype=np.float32)
    b[..., 2] = np.sqrt(np.clip(1.0 - b[..., 0] ** 2 - b[..., 1] ** 2, 0.01, 1.0))
    # Reoriented normal mapping (simplified UDN for tile overlays)
    out = np.stack([a[..., 0] + b[..., 0], a[..., 1] + b[..., 1], np.maximum(0.15, a[..., 2] * b[..., 2])], axis=-1)
    ln = np.sqrt(np.sum(out * out, axis=-1, keepdims=True)) + 1e-6
    return np.clip((out / ln) * 0.5 + 0.5, 0.0, 1.0)


def gl_to_dx(n_gl: np.ndarray) -> np.ndarray:
    n_dx = n_gl.copy()
    n_dx[..., 1] = 1.0 - n_dx[..., 1]
    return n_dx


def height_to_normal_gl(h: np.ndarray, strength: float) -> np.ndarray:
    dx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 0.5
    dy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * 0.5
    nx = -dx * strength
    ny = dy * strength
    nz = np.ones_like(h)
    ln = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-6
    return np.stack([nx / ln * 0.5 + 0.5, ny / ln * 0.5 + 0.5, nz / ln * 0.5 + 0.5], axis=-1)


def build_chainmail():
    res = (2048, 2048)
    cm_n = load_rgb(SRC_TEX / "T_Chainmail_N.png", res)
    cm_h = load_gray(SRC_TEX / "T_Chainmail_H.png", res)
    cm_m = load_gray(SRC_TEX / "T_Chainmail_Mask.png", res)
    cc_c = load_rgb(CC0 / "Metal049A/Metal049A_2K-JPG_Color.jpg", res)
    cc_n = load_rgb(CC0 / "Metal049A/Metal049A_2K-JPG_NormalGL.jpg", res)
    cc_r = load_gray(CC0 / "Metal049A/Metal049A_2K-JPG_Roughness.jpg", res)

    # V3.1 Authentic Dark Forged Riveted Iron Chainmail (matches beowulf-front.png gunmetal iron, zero pale washout!)
    cc_var = cc_c / (np.mean(cc_c, axis=(0, 1), keepdims=True) + 1e-5)
    h_shaped = np.power(np.clip(cm_h, 0.0, 1.0), 0.85)
    ring_dark = hex_rgb("#26292D")
    ring_bright = hex_rgb("#74797E")
    ring_col = np.clip(
        (ring_dark * (1.0 - h_shaped[..., None]) + ring_bright * h_shaped[..., None]) * (0.76 + 0.24 * cc_var),
        0.0,
        1.0,
    )
    gap_col = np.array([0.012, 0.013, 0.015], dtype=np.float32)
    m3 = cm_m[..., None]
    bc = ring_col * m3 + gap_col * (1.0 - m3)
    ao = np.clip(0.02 + 0.98 * cm_m * (0.24 + 0.76 * h_shaped), 0.0, 1.0)
    rough = np.clip((0.24 + 0.16 * cc_r + 0.12 * (1.0 - h_shaped)) * cm_m + 0.96 * (1.0 - cm_m), 0.22, 0.97)
    # Boost ring cylindrical normal XY by 1.85x so individual iron links gleam crisply even at 55-deg Board View!
    cn_v = cm_n * 2.0 - 1.0
    cn_v[..., 0] *= 1.85
    cn_v[..., 1] *= 1.85
    cn_v[..., 2] = np.maximum(0.18, cn_v[..., 2])
    cn_v /= np.sqrt(np.sum(cn_v * cn_v, axis=-1, keepdims=True)) + 1e-6
    n_gl = blend_normals_rnm(cn_v * 0.5 + 0.5, cc_n, w2=0.25)

    save_rgb(bc, OUT / "T_Armor_Chainmail_BC.png")
    save_rgb(n_gl, OUT / "T_Armor_Chainmail_N_GL.png")
    save_rgb(gl_to_dx(n_gl), OUT / "T_Armor_Chainmail_N_DX.png")
    save_gray(rough, OUT / "T_Armor_Chainmail_R.png")
    save_gray(ao, OUT / "T_Armor_Chainmail_AO.png")
    print("INFO built T_Armor_Chainmail_*")


def build_gold_trim():
    res = (2048, 512)
    kn_n = load_rgb(SRC_TEX / "T_Knotwork_N.png", res)
    kn_h = load_gray(SRC_TEX / "T_Knotwork_H.png", res)
    # Tile CC0 Metal009 cleanly across 4:1 aspect
    cc_c_sq = load_rgb(CC0 / "Metal009/Metal009_2K-JPG_Color.jpg", (512, 512))
    cc_n_sq = load_rgb(CC0 / "Metal009/Metal009_2K-JPG_NormalGL.jpg", (512, 512))
    cc_r_sq = load_gray(CC0 / "Metal009/Metal009_2K-JPG_Roughness.jpg", (512, 512))
    cc_c = np.tile(cc_c_sq, (1, 4, 1))
    cc_n = np.tile(cc_n_sq, (1, 4, 1))
    cc_r = np.tile(cc_r_sq, (1, 4))

    cc_var = cc_c / (np.mean(cc_c, axis=(0, 1), keepdims=True) + 1e-5)
    # Harmonized aged antique bronze-gold matching Helmet & Tripo buckle (desaturated, zero bright yellow!)
    gold_hi = hex_rgb("#8C6F3B") * (0.76 + 0.24 * cc_var)
    gold_lo = hex_rgb("#1E160B")
    relief = np.clip((kn_h - 0.10) / 0.78, 0.0, 1.0)
    bc = np.clip(gold_lo * (1.0 - relief[..., None]) + gold_hi * (0.50 + 0.54 * relief[..., None]) * relief[..., None], 0.0, 1.0)
    ao = np.clip(0.16 + 0.84 * (relief ** 0.8), 0.0, 1.0)
    rough = np.clip((0.34 + 0.14 * cc_r) * relief + 0.68 * (1.0 - relief), 0.32, 0.76)
    n_gl = blend_normals_rnm(kn_n, cc_n, w2=0.20)

    save_rgb(bc, OUT / "T_Armor_GoldTrim_BC.png")
    save_rgb(n_gl, OUT / "T_Armor_GoldTrim_N_GL.png")
    save_rgb(gl_to_dx(n_gl), OUT / "T_Armor_GoldTrim_N_DX.png")
    save_gray(rough, OUT / "T_Armor_GoldTrim_R.png")
    save_gray(ao, OUT / "T_Armor_GoldTrim_AO.png")
    print("INFO built T_Armor_GoldTrim_*")


def build_buckle():
    res = (2048, 2048)
    bc = load_rgb(SRC_TEX / "T_Buckle_BaseColor.png", res)
    n_gl = load_rgb(SRC_TEX / "T_Buckle_Normal_GL.png", res)
    ao = load_gray(SRC_TEX / "T_Buckle_AO.png", res)
    rough = load_gray(SRC_TEX / "T_Buckle_Roughness.png", res)

    # Renormalize & sharpen resampled normal map (1.25x XY) so Norse sun-wheel carving pops at 55-deg Board View!
    nv = n_gl * 2.0 - 1.0
    nv[..., 0] *= 1.25
    nv[..., 1] *= 1.25
    nv[..., 2] = np.maximum(0.18, nv[..., 2])
    nv /= np.sqrt(np.sum(nv * nv, axis=-1, keepdims=True)) + 1e-6
    n_gl = np.clip(nv * 0.5 + 0.5, 0.0, 1.0)

    # Lift antique bronze-gold midtones (+12%) so buckle reads brightly under Marmoreal 55-deg board lighting
    bc_out = np.clip(bc * np.array([1.36, 1.28, 1.06], dtype=np.float32) * (0.42 + 0.58 * ao[..., None]), 0.0, 1.0)
    rough_out = np.clip(0.24 + 0.30 * rough, 0.22, 0.60)

    save_rgb(bc_out, OUT / "T_Armor_Buckle_BC.png")
    save_rgb(n_gl, OUT / "T_Armor_Buckle_N_GL.png")
    save_rgb(gl_to_dx(n_gl), OUT / "T_Armor_Buckle_N_DX.png")
    save_gray(rough_out, OUT / "T_Armor_Buckle_R.png")
    save_gray(ao, OUT / "T_Armor_Buckle_AO.png")
    print("INFO built T_Armor_Buckle_*")


def build_bear_fur():
    res = 1024
    rng = np.random.default_rng(42)
    yy, xx = np.mgrid[0:res, 0:res].astype(np.float32)
    # Multi-layer shaggy downward-hanging fur tufts (tileable)
    H = np.zeros((res, res), dtype=np.float32)
    # 1. Coarse overlapping fur clumps
    for _ in range(180):
        cx = rng.uniform(0, res)
        cy = rng.uniform(0, res)
        rx = rng.uniform(18, 42)
        ry = rng.uniform(65, 130)
        dx = (xx - cx + res / 2) % res - res / 2
        dy = (yy - cy + res / 2) % res - res / 2
        # Taper tuft toward bottom tip (positive dy in image coords)
        taper = np.clip(1.0 - 0.55 * (dy / ry), 0.28, 1.35)
        u = dx / (rx * taper)
        v = dy / ry
        d2 = u * u + v * v
        tuft = np.where(d2 < 1.0, np.sqrt(np.clip(1.0 - d2, 0, 1)) * (0.65 + 0.35 * (dy / ry + 0.5)), 0.0)
        H = np.maximum(H, tuft * rng.uniform(0.65, 1.05))
    # 2. Fine vertical combed fur strands modulated over clumps
    ang_u = xx / res * 2.0 * math.pi
    ang_v = yy / res * 2.0 * math.pi
    strands = (
        0.50 * np.sin(ang_u * 48.0 + 1.8 * np.sin(ang_v * 3.0))
        + 0.30 * np.sin(ang_u * 96.0 - 1.2 * np.cos(ang_v * 5.0 + 1.1))
        + 0.20 * np.sin(ang_u * 170.0 + 0.7 * np.sin(ang_v * 7.0 + 2.3))
    )
    H = np.clip(H * 0.78 + (strands * 0.5 + 0.5) * 0.28 * (0.35 + 0.65 * H), 0.0, 1.0)
    H = (H - H.min()) / (H.max() - H.min() + 1e-6)
    n_gl = height_to_normal_gl(H, strength=9.5)

    cc_c = load_rgb(CC0 / "Fabric062/Fabric062_2K-JPG_Color.jpg", (res, res))
    cc_var = cc_c / (np.mean(cc_c, axis=(0, 1), keepdims=True) + 1e-5)
    dark_root = hex_rgb("#352416")
    warm_tip = hex_rgb("#8B6947")
    bc = np.clip((dark_root * (1.0 - H[..., None]) + warm_tip * H[..., None]) * (0.80 + 0.20 * cc_var), 0.0, 1.0)
    ao = np.clip(0.22 + 0.78 * (H ** 0.75), 0.0, 1.0)
    rough = np.clip(0.86 + 0.11 * (1.0 - H), 0.85, 0.98)

    save_rgb(bc, OUT / "T_Armor_BearFur_BC.png")
    save_rgb(n_gl, OUT / "T_Armor_BearFur_N_GL.png")
    save_rgb(gl_to_dx(n_gl), OUT / "T_Armor_BearFur_N_DX.png")
    save_gray(rough, OUT / "T_Armor_BearFur_R.png")
    save_gray(ao, OUT / "T_Armor_BearFur_AO.png")
    print("INFO built T_Armor_BearFur_*")


def _tileable_fbm(res: int, seed: int, freqs=(3, 7, 15, 31)) -> np.ndarray:
    """Fast tileable periodic fBM noise via FFT-filtered Gaussian noise."""
    rng = np.random.default_rng(seed)
    acc = np.zeros((res, res), dtype=np.float32)
    yy, xx = np.mgrid[0:res, 0:res].astype(np.float32)
    u = xx / res * 2.0 * math.pi
    v = yy / res * 2.0 * math.pi
    w_tot = 0.0
    for idx, f in enumerate(freqs):
        amp = 0.55 ** idx
        w_tot += amp
        for _ in range(3):
            kx = int(rng.integers(1, f + 1)) * (1 if rng.random() > 0.5 else -1)
            ky = int(rng.integers(1, f + 1)) * (1 if rng.random() > 0.5 else -1)
            ph = float(rng.uniform(0, 2 * math.pi))
            acc += amp * np.sin(kx * u + ky * v + ph) / 3.0
    acc /= max(1e-5, w_tot)
    return (acc - acc.min()) / (acc.max() - acc.min() + 1e-6)


def build_leather_set(prefix: str, cc0_folder: str, dark_hex: str, mid_hex: str, hi_hex: str, rough_lo: float, rough_hi: float, seed: int):
    """Build tactile weathered Viking leather PBR set from real CC0 scan + amplified creases, patina & scuffs."""
    res = (2048, 2048)
    cc_c = load_rgb(CC0 / f"{cc0_folder}/{cc0_folder}_2K-JPG_Color.jpg", res)
    cc_n = load_rgb(CC0 / f"{cc0_folder}/{cc0_folder}_2K-JPG_NormalGL.jpg", res)
    cc_r = load_gray(CC0 / f"{cc0_folder}/{cc0_folder}_2K-JPG_Roughness.jpg", res)
    disp_p = CC0 / f"{cc0_folder}/{cc0_folder}_2K-JPG_Displacement.jpg"
    cc_d = load_gray(disp_p, res) if disp_p.is_file() else cc_r

    # Amplify real CC0 leather grain & crease contrast so it reads crisply at both macro & 55-deg board view
    cc_luma = 0.299 * cc_c[..., 0] + 0.587 * cc_c[..., 1] + 0.114 * cc_c[..., 2]
    grain = np.clip(0.5 + (cc_luma - np.mean(cc_luma)) * 3.8, 0.0, 1.0)
    disp_c = np.clip(0.5 + (cc_d - np.mean(cc_d)) * 3.2, 0.0, 1.0)

    # Organic weathered patina blotches + subtle leather stress creases + fine scuffs
    patina = _tileable_fbm(res[0], seed=seed, freqs=(2, 5, 11, 23))
    crease_n = _tileable_fbm(res[0], seed=seed + 17, freqs=(6, 14, 28))
    # Sharp dark leather fold lines where crease_n crosses 0.5
    creases = np.clip(1.0 - np.abs(crease_n - 0.5) * 14.0, 0.0, 1.0) ** 2.0

    # Combine real CC0 grain + patina + creases into rich tonal leather color
    t_val = np.clip(0.45 * grain + 0.35 * patina + 0.20 * disp_c - 0.32 * creases, 0.0, 1.0)
    c_dk, c_md, c_hi = hex_rgb(dark_hex), hex_rgb(mid_hex), hex_rgb(hi_hex)
    lo_t = np.clip(t_val * 2.0, 0.0, 1.0)[..., None]
    hi_t = np.clip((t_val - 0.5) * 2.0, 0.0, 1.0)[..., None]
    bc = np.where(t_val[..., None] < 0.5, c_dk * (1.0 - lo_t) + c_md * lo_t, c_md * (1.0 - hi_t) + c_hi * hi_t)
    bc = np.clip(bc, 0.0, 1.0)

    # Bold roughness breakup: burnished worn leather catches soft highlights (rough_lo), creases/scuffs stay matte (rough_hi)
    r_cc = np.clip(0.5 + (cc_r - np.mean(cc_r)) * 2.8, 0.0, 1.0)
    rough = np.clip(rough_lo + (rough_hi - rough_lo) * (0.45 * r_cc + 0.35 * (1.0 - patina) + 0.20 * creases), 0.30, 0.94)
    ao = np.clip(0.32 + 0.68 * (0.60 * disp_c + 0.40 * grain) * (1.0 - 0.55 * creases), 0.15, 1.0)

    # Boosted CC0 leather pebble normal + leather crease/patina macro height normal
    h_macro = np.clip(0.55 * disp_c + 0.30 * patina - 0.35 * creases, 0.0, 1.0)
    n_macro = height_to_normal_gl(h_macro, strength=7.5)
    # Boost CC0 normal XY by 1.8x before RNM blend
    cn_v = cc_n * 2.0 - 1.0
    cn_v[..., 0] *= 1.8
    cn_v[..., 1] *= 1.8
    cn_v[..., 2] = np.maximum(0.25, cn_v[..., 2])
    cn_v /= np.sqrt(np.sum(cn_v * cn_v, axis=-1, keepdims=True)) + 1e-6
    n_gl = blend_normals_rnm(cn_v * 0.5 + 0.5, n_macro, w2=0.65)

    save_rgb(bc, OUT / f"{prefix}_BC.png")
    save_rgb(n_gl, OUT / f"{prefix}_N_GL.png")
    save_rgb(gl_to_dx(n_gl), OUT / f"{prefix}_N_DX.png")
    save_gray(rough, OUT / f"{prefix}_R.png")
    save_gray(ao, OUT / f"{prefix}_AO.png")
    print(f"INFO built {prefix}_*")


def build_trousers_wool():
    """Build weathered ash-linen / Rus wool PBR set from real CC0 Fabric030 with visible coarse weave & tone."""
    res = (2048, 2048)
    cc_c = load_rgb(CC0 / "Fabric030/Fabric030_2K-JPG_Color.jpg", res)
    cc_n = load_rgb(CC0 / "Fabric030/Fabric030_2K-JPG_NormalGL.jpg", res)
    cc_r = load_gray(CC0 / "Fabric030/Fabric030_2K-JPG_Roughness.jpg", res)
    cc_ao = load_gray(CC0 / "Fabric030/Fabric030_2K-JPG_AmbientOcclusion.jpg", res)

    # V3 Heavy Rus Wool Twill: crisp diagonal wool weave + multi-scale directional cloth-fold normal & AO!
    luma = 0.299 * cc_c[..., 0] + 0.587 * cc_c[..., 1] + 0.114 * cc_c[..., 2]
    weave = np.clip(0.5 + (luma - np.mean(luma)) * 4.2, 0.0, 1.0)
    yy, xx = np.mgrid[0:res[0], 0:res[1]].astype(np.float32)
    u = xx / res[0] * 2.0 * math.pi
    v = yy / res[1] * 2.0 * math.pi
    # Crisp 45-degree coarse wool twill ribs + subtle slub threads
    twill = 0.5 + 0.35 * np.sin((u + v) * 96.0) + 0.15 * np.sin((u - v) * 48.0)
    patina = _tileable_fbm(res[0], seed=91, freqs=(2, 5, 11, 21))
    fold_n = _tileable_fbm(res[0], seed=137, freqs=(3, 7, 15))
    # Pinch cloth crease troughs for tactile heavy-wool fold breakup
    creases = np.clip(1.0 - np.abs(fold_n - 0.5) * 11.0, 0.0, 1.0) ** 1.8

    # Calibrated weathered ash-linen/wool (#6D6257 bible target with deep fold crevices & dry matte highlights)
    c_dk = hex_rgb("#3C352E")
    c_md = hex_rgb("#73685C")
    c_hi = hex_rgb("#9B9081")
    t_val = np.clip(0.42 * weave + 0.22 * twill + 0.36 * patina - 0.28 * creases, 0.0, 1.0)
    lo_t = np.clip(t_val * 2.0, 0.0, 1.0)[..., None]
    hi_t = np.clip((t_val - 0.5) * 2.0, 0.0, 1.0)[..., None]
    bc = np.where(t_val[..., None] < 0.5, c_dk * (1.0 - lo_t) + c_md * lo_t, c_md * (1.0 - hi_t) + c_hi * hi_t)
    bc = np.clip(bc, 0.0, 1.0)

    ao = np.clip(0.32 + 0.68 * cc_ao * (0.58 + 0.42 * weave) * (1.0 - 0.52 * creases), 0.16, 1.0)
    rough = np.clip(0.84 + 0.13 * cc_r + 0.03 * creases, 0.82, 0.98)

    # Boost Fabric030 weave normal 2.6x + crisp wool twill + cloth crease normal!
    fn_v = cc_n * 2.0 - 1.0
    fn_v[..., 0] *= 2.6
    fn_v[..., 1] *= 2.6
    fn_v[..., 2] = np.maximum(0.22, fn_v[..., 2])
    fn_v /= np.sqrt(np.sum(fn_v * fn_v, axis=-1, keepdims=True)) + 1e-6
    h_cloth = np.clip(0.50 * patina + 0.25 * twill - 0.38 * creases, 0.0, 1.0)
    n_wrinkle = height_to_normal_gl(h_cloth, strength=7.2)
    n_gl = blend_normals_rnm(fn_v * 0.5 + 0.5, n_wrinkle, w2=0.58)

    save_rgb(bc, OUT / "T_Armor_Trousers_BC.png")
    save_rgb(n_gl, OUT / "T_Armor_Trousers_N_GL.png")
    save_rgb(gl_to_dx(n_gl), OUT / "T_Armor_Trousers_N_DX.png")
    save_gray(rough, OUT / "T_Armor_Trousers_R.png")
    save_gray(ao, OUT / "T_Armor_Trousers_AO.png")
    print("INFO built T_Armor_Trousers_*")


if __name__ == "__main__":
    build_chainmail()
    build_gold_trim()
    build_buckle()
    build_bear_fur()
    build_leather_set("T_Armor_LeatherBelt", "Leather037", "#2B180C", "#54341F", "#7A5132", 0.36, 0.80, seed=21)
    build_leather_set("T_Armor_LeatherWraps", "Leather026", "#331F12", "#624027", "#885F3E", 0.42, 0.86, seed=37)
    build_trousers_wool()
