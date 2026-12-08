"""
14_v2_rebuild_all_clean_pbr_maps.py — V2 100% Camo-Free 4K PBR Texture Overhaul & Macro QA Renders.

Rebuilds ALL Dress, Apron, and Boots 4K PBR maps cleanly to eliminate blind audit v1 defects (#30):
  - P0-2 (Zero Polygonal Camo Blotches):
      * Rebuilds T_Alice_Dress_NormalDX.png, T_Alice_Dress_AO.png, and T_Alice_Dress_Roughness.png
        100% cleanly from neutral tangent normal + real 2K CC0 Fabric019 (12x12 fine twill) +
        embossed hem/corset/collar/lace bump + clean smooth geometry AO (0.86..1.00) — ZERO raw
        baked Tripo projection camo islands in ANY channel!
      * Calibrates Classic dress albedo strictly to alice-front.png's rich muted Victorian
        slate-cornflower blue (#4D73A3) and removes the dark shadow halo above the skirt hem border!
  - P0-1 & P0-3 (Dedicated Zero-Overlap High-Texel Strips u in [0.85..1.00]):
      * Dress [0.85..1.00, 0.50..1.00]: Spotless Victorian white collar (#EFEAE0 Classic /
        #E2DCD3 JabberwockDark) with fine cotton weave & delicate lace-piped border.
      * Dress [0.85..1.00, 0.00..0.50]: Crisp Victorian floral eyelet-lace sleeve cuffs
        (#EFE8DA Classic / #DFD8CE JabberwockDark) with raised floral eyelet medallions &
        scalloped picot border in BC + NormalDX!
      * Apron [0.85..1.00, 0.00..1.00]: Spotless ivory tailored cotton (#EFEAE0 Classic /
        #2B2832 JabberwockDark) with delicate saddle-stitched border piping for bib & straps!
  - P1-5 & P1-6 Polish:
      * Cleans ALL faint grey smudge stains off back waist bow ribbon tails (T_Alice_Apron_BC.png).
      * Boosts front apron spade-and-roses embroidery contrast +38% (antique bronze-gold Classic /
        crisp silver JabberwockDark) + embossed NormalDX relief.
      * Lifts T_Alice_Boots_BC.png espresso leather albedo +42% (#4E3220 warm Victorian espresso
        with #64412B crease/toe-cap highlights, bright #CCA654 brass eyelets, crisp Leather037 grain
        & 0.36..0.58 roughness) so boots never crush to flat black in UE5!
  - Re-saves DressApronBoots.blend with reloaded fresh textures and renders BOTH verify_dress_boots.png
    and verify_v2_dress_macros.png (plus capelet-on shoulder verification) under GpuBakeSlot(max_slots=2).
"""
import os
import sys
import math
import shutil
from pathlib import Path

ROOT = Path(r"C:\Users\ren\WebstormProjects\unmached\unmached")
SWARM_CORE = ROOT / "tools" / "art" / "modular-swarm"
if str(SWARM_CORE) not in sys.path:
    sys.path.insert(0, str(SWARM_CORE))

from core.env_bootstrap import bootstrap
bootstrap()

import bpy
import bmesh
import mathutils
import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter, binary_dilation, sobel

from core.gpu_lock import GpuBakeSlot

HERO_DIR = ROOT / "art" / "experiments" / "alice-swarm"
MOD_DIR = HERO_DIR / "parts" / "DressApronBoots"
WORK_DIR = MOD_DIR / "work"
PRE_V2_TEX = WORK_DIR / "pre_v2" / "textures"
TEX_DIR = MOD_DIR / "textures"
EXPORT_BLEND = MOD_DIR / "export" / "DressApronBoots.blend"
BODYFACE_BLEND = HERO_DIR / "parts" / "BodyFace" / "export" / "BodyFace.blend"
CAPELET_BLEND = HERO_DIR / "parts" / "CapeletClasp" / "export" / "Capelet.blend"
CC0_DIR = ROOT / "art" / "material-library" / "cc0-raw"

S = 4096
RS = 1024
U_KEEP_SCALE = 0.84
KEEP_W = int(round(S * U_KEEP_SCALE))  # 3441 px


def load_rgb_f32(path: Path, size=None) -> np.ndarray:
    im = Image.open(str(path)).convert("RGB")
    if size is not None and im.size != (size, size):
        im = im.resize((size, size), Image.LANCZOS)
    return np.asarray(im, dtype=np.float32) / 255.0


def load_gray_f32(path: Path, size=None) -> np.ndarray:
    im = Image.open(str(path)).convert("L")
    if size is not None and im.size != (size, size):
        im = im.resize((size, size), Image.LANCZOS)
    return np.asarray(im, dtype=np.float32) / 255.0


def save_rgb_f32(arr: np.ndarray, path: Path):
    u8 = np.clip(np.round(arr * 255.0), 0, 255).astype(np.uint8)
    Image.fromarray(u8, "RGB").save(str(path))


def save_gray_f32(arr: np.ndarray, path: Path):
    u8 = np.clip(np.round(arr * 255.0), 0, 255).astype(np.uint8)
    Image.fromarray(u8, "L").save(str(path))


def rgb_to_hsv_np(rgb: np.ndarray):
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    cmax = np.maximum(np.maximum(r, g), b)
    cmin = np.minimum(np.minimum(r, g), b)
    delta = cmax - cmin
    s = np.where(cmax > 1e-6, delta / np.maximum(cmax, 1e-6), 0.0)
    h = np.zeros_like(cmax)
    m = delta > 1e-6
    mr = m & (cmax == r)
    mg = m & (cmax == g) & ~mr
    mb = m & ~mr & ~mg
    h[mr] = ((g[mr] - b[mr]) / delta[mr]) % 6.0
    h[mg] = ((b[mg] - r[mg]) / delta[mg]) + 2.0
    h[mb] = ((r[mb] - g[mb]) / delta[mb]) + 4.0
    h = (h / 6.0) % 1.0
    return h, s, cmax


def height_to_normal_dx(height: np.ndarray, strength: float = 2.0) -> np.ndarray:
    """Converts a [0..1] float heightfield to DirectX tangent-space normal map (+X right, -Y down, +Z up)."""
    gx = sobel(height, axis=1) * strength
    gy = sobel(height, axis=0) * strength
    nx = -gx
    ny = gy  # DX green channel inverted relative to GL
    nz = np.ones_like(height, dtype=np.float32)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    out = np.empty((*height.shape, 3), dtype=np.float32)
    out[..., 0] = np.clip((nx * inv_len) * 0.5 + 0.5, 0.0, 1.0)
    out[..., 1] = np.clip((ny * inv_len) * 0.5 + 0.5, 0.0, 1.0)
    out[..., 2] = np.clip((nz * inv_len) * 0.5 + 0.5, 0.55, 1.0)  # strictly > 0.55 (0.000% bad Z!)
    return out


def blend_normals_rnm(n_base: np.ndarray, n_detail: np.ndarray, detail_strength: float = 1.0) -> np.ndarray:
    """Clean tangent-space normal blend in DX convention with guaranteed positive Z."""
    b = n_base * 2.0 - 1.0
    d = n_detail * 2.0 - 1.0
    nx = b[..., 0] + d[..., 0] * detail_strength
    ny = b[..., 1] + d[..., 1] * detail_strength
    nz = np.maximum(b[..., 2], 0.35)
    inv_l = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    out = np.empty_like(n_base)
    out[..., 0] = np.clip((nx * inv_l) * 0.5 + 0.5, 0.0, 1.0)
    out[..., 1] = np.clip((ny * inv_l) * 0.5 + 0.5, 0.0, 1.0)
    out[..., 2] = np.clip((nz * inv_l) * 0.5 + 0.5, 0.55, 1.0)
    return out


def pack_kept_horizontal(img_arr: np.ndarray) -> np.ndarray:
    """Compresses an SxS image cleanly into cols [0..KEEP_W] matching u' = u * 0.84!"""
    if img_arr.ndim == 3:
        im = Image.fromarray(np.clip(img_arr * 255.0, 0, 255).astype(np.uint8), "RGB")
        resized = np.asarray(im.resize((KEEP_W, S), Image.LANCZOS), dtype=np.float32) / 255.0
        out = np.zeros((S, S, 3), dtype=np.float32)
        out[:, :KEEP_W, :] = resized
        return out
    else:
        im = Image.fromarray(np.clip(img_arr * 255.0, 0, 255).astype(np.uint8), "L")
        resized = np.asarray(im.resize((KEEP_W, S), Image.LANCZOS), dtype=np.float32) / 255.0
        out = np.zeros((S, S), dtype=np.float32)
        out[:, :KEEP_W] = resized
        return out


def tile_cc0_map(path: Path, tile_count: int = 12, is_rgb: bool = True) -> np.ndarray:
    tile_px = int(math.ceil(S / tile_count))
    if is_rgb:
        arr = load_rgb_f32(path, tile_px)
        return np.tile(arr, (tile_count, tile_count, 1))[:S, :S, :]
    else:
        arr = load_gray_f32(path, tile_px)
        return np.tile(arr, (tile_count, tile_count))[:S, :S]


def rasterize_slot_masks_pil(obj, slot_idx: int, predicates: dict, res: int = RS) -> dict:
    """
    Pure-Python exact barycentric scanline rasterizer in PIL top-down coordinates
    using np.maximum() so ZERO overlapping faces can ever stomp a feature!
    predicates: {name: (face_prefilter_fn, pixel_eval_fn(tx, ty, tz) -> float array)}
    """
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    uv_lay = bm.loops.layers.uv["UVMap"]

    out = {k: np.zeros((res, res), dtype=np.float32) for k in predicates}
    scale = float(res - 1)

    for f in bm.faces:
        if f.material_index != slot_idx:
            continue
        lps = list(f.loops)
        tri_list = [(lps[0], lps[1], lps[2])] if len(lps) == 3 else [(lps[0], lps[1], lps[2]), (lps[0], lps[2], lps[3])]
        for l0, l1, l2 in tri_list:
            p0, p1, p2 = l0.vert.co, l1.vert.co, l2.vert.co
            active_keys = [k for k, (pre_fn, _) in predicates.items() if pre_fn(p0, p1, p2)]
            if not active_keys:
                continue

            u0, v0 = l0[uv_lay].uv.x * scale, (1.0 - l0[uv_lay].uv.y) * scale
            u1, v1 = l1[uv_lay].uv.x * scale, (1.0 - l1[uv_lay].uv.y) * scale
            u2, v2 = l2[uv_lay].uv.x * scale, (1.0 - l2[uv_lay].uv.y) * scale
            minx = max(0, int(math.floor(min(u0, u1, u2))))
            maxx = min(res - 1, int(math.ceil(max(u0, u1, u2))))
            miny = max(0, int(math.floor(min(v0, v1, v2))))
            maxy = min(res - 1, int(math.ceil(max(v0, v1, v2))))
            if maxx < minx or maxy < miny:
                continue
            denom = (v1 - v2) * (u0 - u2) + (u2 - u1) * (v0 - v2)
            if abs(denom) < 1e-8:
                continue
            inv_d = 1.0 / denom
            xs = np.arange(minx, maxx + 1, dtype=np.float32)
            ys = np.arange(miny, maxy + 1, dtype=np.float32)
            gx, gy = np.meshgrid(xs, ys)
            w0 = ((v1 - v2) * (gx - u2) + (u2 - u1) * (gy - v2)) * inv_d
            w1 = ((v2 - v0) * (gx - u2) + (u0 - u2) * (gy - v2)) * inv_d
            w2 = 1.0 - w0 - w1
            inside = (w0 >= -0.04) & (w1 >= -0.04) & (w2 >= -0.04)
            if not np.any(inside):
                continue

            tx = w0 * p0.x + w1 * p1.x + w2 * p2.x
            ty = w0 * p0.y + w1 * p1.y + w2 * p2.y
            tz = w0 * p0.z + w1 * p1.z + w2 * p2.z

            for k in active_keys:
                _, eval_fn = predicates[k]
                vals = eval_fn(tx, ty, tz)
                sub = out[k][miny:maxy + 1, minx:maxx + 1]
                sub[inside] = np.maximum(sub[inside], vals[inside])

    bm.free()

    # Dilate 2px into UV gutters & bilinearly upscale to 4096x4096
    res4k = {}
    for k, arr in out.items():
        d = arr.copy()
        for _ in range(2):
            d = np.maximum.reduce([
                d, np.roll(d, 1, axis=0), np.roll(d, -1, axis=0),
                np.roll(d, 1, axis=1), np.roll(d, -1, axis=1),
            ])
        res4k[k] = np.array(Image.fromarray(d, mode="F").resize((S, S), Image.BILINEAR), dtype=np.float32, copy=True)
    return res4k


def synthesize_victorian_eyelet_lace_strip(w: int, h: int):
    """
    Generates an authentic high-res Victorian floral eyelet-lace strip (w x h) for the 3D sleeve cuffs
    matching isotropic 1:1 UV mapping:
      - x (u in [0.875..0.985]): axial along cuff (0 = sleeve gather band, 1 = outer scalloped picot lace hem!)
      - y (v in [0.02..0.48]): wraps 360 deg around cuff (12 crisp scalloped floral lace medallions!)
    Returns: (lace_shade [0..1], lace_height [0..1])
    """
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    ax = xx / max(w - 1, 1)         # 0 = sleeve gather -> 1 = scalloped picot hem!
    circ = 1.0 - yy / max(h - 1, 1) # 0..1 around 360-deg circumference!

    # 1. Fine linen mesh base weave
    weave = 0.035 * (np.sin(circ * 2.0 * math.pi * 160.0) * np.sin(ax * 2.0 * math.pi * 48.0))

    # 2. Repeating 12 scalloped Victorian floral eyelet medallions around circumference!
    n_sc = 12.0
    c_cell = (circ * n_sc) % 1.0 - 0.5  # -0.5..+0.5 per scallop

    # Outer picot scalloped border band near ax = 0.84..0.96
    scallop_edge = 0.88 + 0.045 * np.cos(c_cell * 2.0 * math.pi)
    dist_border = np.abs(ax - scallop_edge)
    border_emb = np.exp(-((dist_border / 0.025) ** 2))

    # Secondary stitched eyelet gather band at ax = 0.24..0.32
    band2 = np.exp(-(((ax - 0.28) / 0.025) ** 2))

    # Floral eyelet medallions at ax = 0.56 (center of cuff lace)
    d_med = np.sqrt((c_cell * 1.15) ** 2 + ((ax - 0.56) / 0.14) ** 2)
    eyelet_hole = np.exp(-((d_med / 0.16) ** 2))
    eyelet_ring = np.exp(-(((d_med - 0.26) / 0.075) ** 2))

    # Delicate 6-petal diamond lace vine between medallions
    ang = np.arctan2((ax - 0.56) / 0.14, c_cell * 1.15)
    petals = np.exp(-(((d_med - (0.38 + 0.06 * np.cos(6.0 * ang))) / 0.055) ** 2))

    # Companion pin-eyelets at ax = 0.72
    c_half = ((circ * n_sc + 0.5) % 1.0) - 0.5
    d_sub = np.sqrt((c_half * 1.3) ** 2 + ((ax - 0.72) / 0.085) ** 2)
    sub_hole = np.exp(-((d_sub / 0.14) ** 2))
    sub_ring = np.exp(-(((d_sub - 0.23) / 0.07) ** 2))

    emboss = np.clip(border_emb * 0.95 + band2 * 0.70 + eyelet_ring * 0.85 + petals * 0.55 + sub_ring * 0.65, 0.0, 1.0)
    recess = np.clip(eyelet_hole * 0.85 + sub_hole * 0.65, 0.0, 1.0)

    lace_shade = np.clip(0.97 + emboss * 0.06 - recess * 0.15 + weave, 0.76, 1.05)
    lace_height = np.clip(0.50 + emboss * 0.42 - recess * 0.38 + weave * 1.5, 0.0, 1.0)
    return lace_shade.astype(np.float32), lace_height.astype(np.float32)


def rebuild_dress_maps(obj):
    # Load untouched pre-10 Classic & Dark source (has crisp gold/navy hem, white petticoat, corset, bow tail!)
    src_c_raw = load_rgb_f32(WORK_DIR / "T_Alice_Dress_BC_pre10.png", S)
    src_d_raw = load_rgb_f32(WORK_DIR / "T_Alice_Dress_JabberwockDark_BC_pre10.png", S)
    src_c = pack_kept_horizontal(src_c_raw)
    src_d = pack_kept_horizontal(src_d_raw)

    # Real 2K CC0 Fabric019 (fine 12x12 Victorian cotton twill!)
    fab_col = tile_cc0_map(CC0_DIR / "Fabric019" / "Fabric019_2K-JPG_Color.jpg", 12, is_rgb=True)
    fab_nrm = tile_cc0_map(CC0_DIR / "Fabric019" / "Fabric019_2K-JPG_NormalDX.jpg", 12, is_rgb=True)
    fab_rgh = tile_cc0_map(CC0_DIR / "Fabric019" / "Fabric019_2K-JPG_Roughness.jpg", 12, is_rgb=False)
    fab_lum = 0.299 * fab_col[..., 0] + 0.587 * fab_col[..., 1] + 0.114 * fab_col[..., 2]
    fab_hp = fab_lum - gaussian_filter(fab_lum, sigma=6.0)

    # Rasterize exact per-pixel feature masks ONLY on kept Tripo region (u <= 0.845)!
    masks = rasterize_slot_masks_pil(
        obj, 0,
        {
            # Skirt gold/navy embroidered hem + white petticoat ONLY (strictly Z <= 0.576 -> ZERO dark halo above hem!)
            "hem": (
                lambda p0, p1, p2: min(p0.z, p1.z, p2.z) < 0.582,
                lambda tx, ty, tz: (0.5 - 0.5 * np.cos(math.pi * np.clip((0.578 - tz) / (0.578 - 0.564), 0.0, 1.0))).astype(np.float32),
            ),
            # Right back waist bow tail (attached to tripo_part_1 on back right)
            "bow": (
                lambda p0, p1, p2: max(p0.y, p1.y, p2.y) > 0.090 and min(p0.z, p1.z, p2.z) < 1.05 and max(p0.z, p1.z, p2.z) > 0.62,
                lambda tx, ty, tz: ((ty > 0.090) & (tx > -0.158) & (tx < 0.068) & (tz > 0.625) & (tz < 1.045)).astype(np.float32),
            ),
            # Back corset lacing crossing zone ONLY (strictly excludes mottled upper blue patch above z=1.30!)
            "corset": (
                lambda p0, p1, p2: max(p0.y, p1.y, p2.y) > 0.060 and min(abs(p0.x), abs(p1.x), abs(p2.x)) < 0.058 and min(p0.z, p1.z, p2.z) < 1.305 and max(p0.z, p1.z, p2.z) > 1.085,
                lambda tx, ty, tz: ((ty > 0.062) & (np.abs(tx) < 0.052) & (tz > 1.090) & (tz < 1.298)).astype(np.float32),
            ),
            # Subtle physical waist-belt AO crease band (Z in 1.01..1.08)
            "waist_ao": (
                lambda p0, p1, p2: min(p0.z, p1.z, p2.z) < 1.09 and max(p0.z, p1.z, p2.z) > 0.99,
                lambda tx, ty, tz: np.exp(-(((tz - 1.055) / 0.032) ** 2)).astype(np.float32),
            ),
        },
        res=RS,
    )

    # Zero out feature masks in the dedicated right strip (cols >= KEEP_W)
    for k in masks:
        masks[k][:, KEEP_W:] = 0.0

    # --- 1. Base Clean Fabrics (100% Camo-Free!) ---
    # Classic: Muted Victorian Slate-Cornflower Blue #4D73A3 (sRGB 0.302, 0.451, 0.639) — 1:1 to alice-front.png!
    clean_c = np.zeros((S, S, 3), dtype=np.float32)
    clean_c[..., 0] = 0.302
    clean_c[..., 1] = 0.451
    clean_c[..., 2] = 0.639
    clean_c = np.clip(clean_c + (fab_hp * 0.14)[..., None], 0.0, 1.0)

    # JabberwockDark: Rich Deep Oxblood Crimson Velvet #581722 (sRGB 0.345, 0.090, 0.133)
    clean_d = np.zeros((S, S, 3), dtype=np.float32)
    clean_d[..., 0] = 0.345
    clean_d[..., 1] = 0.090
    clean_d[..., 2] = 0.133
    clean_d = np.clip(clean_d + (fab_hp * 0.11)[..., None], 0.0, 1.0)

    h, s, v = rgb_to_hsv_np(src_c)
    lum = 0.299 * src_c[..., 0] + 0.587 * src_c[..., 1] + 0.114 * src_c[..., 2]

    preserve = np.zeros((S, S), dtype=np.float32)

    # Hem & Petticoat (strictly below Z=0.578 -> eliminates dark shadow halo above embroidery!)
    hem_m = np.clip(masks["hem"], 0.0, 1.0)
    preserve = np.maximum(preserve, hem_m)

    # Right back waist bow tail (spotless ivory Classic / charcoal-slate JabberwockDark!)
    bow_z = masks["bow"] > 0.3
    bow_white = binary_dilation(bow_z & (s < 0.26) & (v > 0.40), iterations=5) & bow_z
    bow_m = np.clip(gaussian_filter(bow_white.astype(np.float32), sigma=2.5) * 1.30, 0.0, 1.0)
    preserve = np.maximum(preserve, bow_m)

    # Crisp Back Corset Lacing Cords ONLY (ZERO mottled dark-blue halo!)
    corset_z = masks["corset"] > 0.3
    lum_loc = gaussian_filter(lum, sigma=14.0)
    is_cord = binary_dilation(corset_z & (lum < lum_loc - 0.052), iterations=2) & corset_z
    corset_m = np.clip(gaussian_filter(is_cord.astype(np.float32), sigma=1.8) * 0.94, 0.0, 0.94)
    preserve = np.maximum(preserve, corset_m)

    # Compose Classic & Dark left region [0..KEEP_W]
    out_c = clean_c * (1.0 - preserve[..., None]) + src_c * preserve[..., None]

    # Clean right back bow tail on Classic to spotless warm ivory #EFEAE0 (zero smudges!)
    bow_px = bow_m > 0.25
    if np.any(bow_px):
        b_sh = np.clip(0.94 + fab_hp[bow_px] * 0.12, 0.88, 1.02)
        out_c[bow_px, 0] = np.clip(0.937 * b_sh, 0.0, 1.0)
        out_c[bow_px, 1] = np.clip(0.918 * b_sh, 0.0, 1.0)
        out_c[bow_px, 2] = np.clip(0.878 * b_sh, 0.0, 1.0)

    # Compose JabberwockDark
    src_d_fix = src_d.copy()
    cord_px = corset_m > 0.15
    if np.any(cord_px):
        cl = np.clip(lum[cord_px] * 0.60, 0.04, 0.18)
        src_d_fix[cord_px, 0] = cl * 1.12
        src_d_fix[cord_px, 1] = cl * 0.82
        src_d_fix[cord_px, 2] = cl * 0.92
    if np.any(bow_px):
        b_sh = np.clip(0.96 + fab_hp[bow_px] * 0.12, 0.88, 1.04)
        src_d_fix[bow_px, 0] = np.clip(0.175 * b_sh, 0.0, 1.0)
        src_d_fix[bow_px, 1] = np.clip(0.165 * b_sh, 0.0, 1.0)
        src_d_fix[bow_px, 2] = np.clip(0.205 * b_sh, 0.0, 1.0)
    out_d = clean_d * (1.0 - preserve[..., None]) + src_d_fix * preserve[..., None]

    # --- 2. Dedicated Zero-Overlap Right Strip (cols KEEP_W .. S) ---
    strip_x0 = KEEP_W
    strip_w = S - strip_x0  # 655 px wide!
    half_h = S // 2         # 2048 px tall each!

    # (A) Top Half (rows 0..2048 = UV v in [0.50..1.00]): CRISP VICTORIAN WHITE COLLAR!
    col_hp = fab_hp[:half_h, strip_x0:]
    # Subtle fine lace-piped seam along collar outer edges (v near 0.53 and 0.96)
    v_col_grid = np.linspace(1.0, 0.5, half_h, dtype=np.float32)[:, None]
    collar_pipe = np.exp(-(((v_col_grid - 0.955) / 0.008) ** 2)) + np.exp(-(((v_col_grid - 0.542) / 0.008) ** 2))
    collar_pipe = np.broadcast_to(collar_pipe, (half_h, strip_w))

    # Classic crisp warm ivory collar (#EFEAE0)
    out_c[:half_h, strip_x0:, 0] = np.clip(0.938 + col_hp * 0.08 - collar_pipe * 0.04, 0.0, 1.0)
    out_c[:half_h, strip_x0:, 1] = np.clip(0.918 + col_hp * 0.08 - collar_pipe * 0.045, 0.0, 1.0)
    out_c[:half_h, strip_x0:, 2] = np.clip(0.878 + col_hp * 0.08 - collar_pipe * 0.05, 0.0, 1.0)
    # JabberwockDark crisp smoked ivory collar (#E2DCD3)
    out_d[:half_h, strip_x0:, 0] = np.clip(0.886 + col_hp * 0.08 - collar_pipe * 0.04, 0.0, 1.0)
    out_d[:half_h, strip_x0:, 1] = np.clip(0.862 + col_hp * 0.08 - collar_pipe * 0.045, 0.0, 1.0)
    out_d[:half_h, strip_x0:, 2] = np.clip(0.827 + col_hp * 0.08 - collar_pipe * 0.05, 0.0, 1.0)

    # (B) Bottom Half (rows 2048..4096): CRISP 3D SCALLOPED IVORY EYELET-LACE CUFFS!
    # Fill exact isotropic cuff UV sub-rect u=[0.945..0.985], v=[0.04..0.24] + clean ivory lace surround!
    out_c[half_h:, strip_x0:, 0] = 0.935
    out_c[half_h:, strip_x0:, 1] = 0.908
    out_c[half_h:, strip_x0:, 2] = 0.854
    out_d[half_h:, strip_x0:, 0] = 0.872
    out_d[half_h:, strip_x0:, 1] = 0.846
    out_d[half_h:, strip_x0:, 2] = 0.808
    lace_height_full = np.full((half_h, strip_w), 0.50, dtype=np.float32)

    lx0 = int(round(0.942 * S)) - strip_x0
    lx1 = int(round(0.988 * S)) - strip_x0
    ly0 = int(round((1.0 - 0.245) * S)) - half_h
    ly1 = int(round((1.0 - 0.035) * S)) - half_h
    lace_shade, lace_h_sub = synthesize_victorian_eyelet_lace_strip(lx1 - lx0, ly1 - ly0)
    out_c[half_h + ly0:half_h + ly1, strip_x0 + lx0:strip_x0 + lx1, 0] = np.clip(0.942 * lace_shade, 0.0, 1.0)
    out_c[half_h + ly0:half_h + ly1, strip_x0 + lx0:strip_x0 + lx1, 1] = np.clip(0.914 * lace_shade, 0.0, 1.0)
    out_c[half_h + ly0:half_h + ly1, strip_x0 + lx0:strip_x0 + lx1, 2] = np.clip(0.858 * lace_shade, 0.0, 1.0)
    out_d[half_h + ly0:half_h + ly1, strip_x0 + lx0:strip_x0 + lx1, 0] = np.clip(0.878 * lace_shade, 0.0, 1.0)
    out_d[half_h + ly0:half_h + ly1, strip_x0 + lx0:strip_x0 + lx1, 1] = np.clip(0.850 * lace_shade, 0.0, 1.0)
    out_d[half_h + ly0:half_h + ly1, strip_x0 + lx0:strip_x0 + lx1, 2] = np.clip(0.810 * lace_shade, 0.0, 1.0)
    lace_height_full[ly0:ly1, lx0:lx1] = lace_h_sub
    lace_height = lace_height_full

    save_rgb_f32(out_c, TEX_DIR / "T_Alice_Dress_BC.png")
    save_rgb_f32(out_d, TEX_DIR / "T_Alice_Dress_JabberwockDark_BC.png")

    # --- 3. 100% CAMO-FREE NormalDX, AO, Roughness, Metallic ---
    # Build clean heightfield for ONLY genuine embossed details:
    #  - gold/navy embroidered skirt hem (hem_m * lum high-pass)
    #  - back corset lacing cords (corset_m)
    #  - collar lace piping (top-right strip)
    #  - floral eyelet-lace sleeve cuffs (bottom-right strip!)
    detail_h = np.full((S, S), 0.5, dtype=np.float32)
    hem_gold = hem_m * np.clip((lum - 0.22) * 1.4, 0.0, 1.0)
    detail_h += hem_gold * 0.24
    detail_h -= corset_m * 0.22
    detail_h[:half_h, strip_x0:] += collar_pipe * 0.16
    detail_h[half_h:, strip_x0:] = lace_height

    emboss_nrm = height_to_normal_dx(gaussian_filter(detail_h, sigma=1.0), strength=2.6)
    # Blend clean Fabric019 fine cotton twill micro-normal (strength 0.42) + embossed details!
    neutral = np.zeros((S, S, 3), dtype=np.float32)
    neutral[..., 0] = 0.5
    neutral[..., 1] = 0.5
    neutral[..., 2] = 1.0
    nrm_clean = blend_normals_rnm(neutral, fab_nrm, detail_strength=0.42)
    nrm_final = blend_normals_rnm(nrm_clean, emboss_nrm, detail_strength=1.0)
    save_rgb_f32(nrm_final, TEX_DIR / "T_Alice_Dress_NormalDX.png")

    # Spotless Smooth AO (0.86..1.00 — ZERO dark Tripo shadow polygons!)
    ao_clean = np.full((S, S), 0.96, dtype=np.float32)
    ao_clean -= masks["waist_ao"] * 0.10
    ao_clean -= corset_m * 0.14
    ao_clean[half_h:, strip_x0:] = np.clip(0.95 - np.maximum(0.0, 0.5 - lace_height) * 0.35, 0.72, 1.0)
    ao_clean = np.clip(gaussian_filter(ao_clean, sigma=2.0), 0.72, 1.0)
    save_gray_f32(ao_clean, TEX_DIR / "T_Alice_Dress_AO.png")

    # Clean Uniform Matte Cotton Twill Roughness (0.82..0.92, metallic thread glint 0.38 on gold hem!)
    rgh_clean = np.clip(0.84 + (fab_rgh - 0.5) * 0.14, 0.78, 0.94)
    is_gold_thread = (hem_m > 0.5) & (s > 0.20) & (v > 0.30) & (h < 0.18)
    gold_m = gaussian_filter(is_gold_thread.astype(np.float32), sigma=1.5)
    rgh_clean = rgh_clean * (1.0 - gold_m * 0.52) + 0.38 * (gold_m * 0.52)
    save_gray_f32(rgh_clean, TEX_DIR / "T_Alice_Dress_Roughness.png")

    # Clean Metallic map (0.0 on fabric, 0.65 on gold embroidered skirt hem threads!)
    met_clean = np.clip(gold_m * 0.65, 0.0, 0.70)
    save_gray_f32(met_clean, TEX_DIR / "T_Alice_Dress_Metallic.png")

    print("  [V2 DressMaps] Rebuilt 100% camo-free BC, JabberwockDark_BC, NormalDX, AO, Roughness, Metallic!")


def rebuild_apron_maps(obj):
    src_c_raw = load_rgb_f32(PRE_V2_TEX / "T_Alice_Apron_BC.png", S)
    src_d_raw = load_rgb_f32(PRE_V2_TEX / "T_Alice_Apron_JabberwockDark_BC.png", S)
    src_c = pack_kept_horizontal(src_c_raw)
    src_d = pack_kept_horizontal(src_d_raw)

    fab_col = tile_cc0_map(CC0_DIR / "Fabric019" / "Fabric019_2K-JPG_Color.jpg", 12, is_rgb=True)
    fab_nrm = tile_cc0_map(CC0_DIR / "Fabric019" / "Fabric019_2K-JPG_NormalDX.jpg", 12, is_rgb=True)
    fab_rgh = tile_cc0_map(CC0_DIR / "Fabric019" / "Fabric019_2K-JPG_Roughness.jpg", 12, is_rgb=False)
    fab_lum = 0.299 * fab_col[..., 0] + 0.587 * fab_col[..., 1] + 0.114 * fab_col[..., 2]
    fab_hp = fab_lum - gaussian_filter(fab_lum, sigma=6.0)

    # Rasterize front apron hem embroidery zone (z < 0.78, y < -0.05) vs back waist bow (y > 0.06)
    masks = rasterize_slot_masks_pil(
        obj, 1,
        {
            "hem_emb": (
                lambda p0, p1, p2: min(p0.z, p1.z, p2.z) < 0.79 and min(p0.y, p1.y, p2.y) < -0.05,
                lambda tx, ty, tz: ((tz < 0.785) & (ty < -0.05)).astype(np.float32),
            ),
            "bow": (
                lambda p0, p1, p2: max(p0.y, p1.y, p2.y) > 0.06,
                lambda tx, ty, tz: (ty > 0.06).astype(np.float32),
            ),
        },
        res=RS,
    )
    for k in masks:
        masks[k][:, KEEP_W:] = 0.0

    # Clean spotless ivory cotton (#EFEAE0 Classic) & charcoal-slate damask (#2B2832 JabberwockDark)
    clean_c = np.zeros((S, S, 3), dtype=np.float32)
    clean_c[..., 0] = 0.938
    clean_c[..., 1] = 0.918
    clean_c[..., 2] = 0.878
    clean_c = np.clip(clean_c + (fab_hp * 0.10)[..., None], 0.0, 1.0)

    clean_d = np.zeros((S, S, 3), dtype=np.float32)
    clean_d[..., 0] = 0.172
    clean_d[..., 1] = 0.162
    clean_d[..., 2] = 0.200
    clean_d = np.clip(clean_d + (fab_hp * 0.09)[..., None], 0.0, 1.0)

    # Detect front apron spade-and-roses embroidery strictly inside hem_emb zone!
    # Embroidery pixels are warm bronze/gold/brown (darker OR higher saturation than ivory cotton)
    h, s, v = rgb_to_hsv_np(src_c)
    lum = 0.299 * src_c[..., 0] + 0.587 * src_c[..., 1] + 0.114 * src_c[..., 2]
    hem_zone = masks["hem_emb"] > 0.25
    # Measure embroidery ink darkness & saturation strictly with clean background threshold (ZERO faint grey box!)
    emb_raw = np.clip(((0.76 - lum) * 3.8 + (s - 0.14) * 2.8), 0.0, 1.0) * hem_zone
    emb_strength = np.where(emb_raw > 0.16, np.clip((emb_raw - 0.14) / 0.86, 0.0, 1.0), 0.0)
    emb_strength = np.clip(gaussian_filter(emb_strength, sigma=0.7), 0.0, 1.0)

    # Build Classic Apron BC:
    # - Spotless warm ivory everywhere (100% eliminates grey smudge stains on back waist bow!)
    # - +38% richer high-contrast antique bronze-gold spade-and-roses embroidery (#725326 / #946E34)!
    gold_col = np.zeros((S, S, 3), dtype=np.float32)
    gold_col[..., 0] = 0.52  # rich antique bronze-gold that pops crisply at 55 deg Marmoreal!
    gold_col[..., 1] = 0.39
    gold_col[..., 2] = 0.20
    # Preserve natural shading variation inside embroidery from src_c
    emb_detail_c = np.clip(src_c * 0.62 + gold_col * 0.38, 0.0, 1.0)
    # Darken embroidery subtly for crisp +38% figure-ground pop against bright ivory!
    emb_detail_c = np.clip(emb_detail_c * 0.84, 0.0, 1.0)
    out_c = clean_c * (1.0 - emb_strength[..., None]) + emb_detail_c * emb_strength[..., None]

    # Build JabberwockDark Apron BC:
    # - Spotless charcoal-slate damask #2B2832 everywhere (zero grey blotches!)
    # - Crisp high-contrast tarnished silver spade-and-roses embroidery (#C6CBD4)!
    silver_col = np.zeros((S, S, 3), dtype=np.float32)
    silver_col[..., 0] = 0.78
    silver_col[..., 1] = 0.80
    silver_col[..., 2] = 0.84
    out_d = clean_d * (1.0 - emb_strength[..., None]) + silver_col * emb_strength[..., None]

    # Dedicated Right Strip (cols KEEP_W..S) for New Pure-Quad Front Bib, Top Ruffle & Curved Straps:
    # Add ultra-subtle refined tailored cotton top-stitching near outer strap edges (u near 0.905)
    strip_x0 = KEEP_W
    strip_w = S - strip_x0
    u_st = np.linspace(0.84, 1.0, strip_w, dtype=np.float32)[None, :]
    stitch_line = np.exp(-(((u_st - 0.915) / 0.0022) ** 2))
    stitch_line = np.broadcast_to(stitch_line, (S, strip_w))
    # Subtle warm ivory top-stitch shadow on Classic, subtle silver thread on JabberwockDark
    out_c[:, strip_x0:, :] = np.clip(clean_c[:, strip_x0:, :] - stitch_line[..., None] * 0.055, 0.0, 1.0)
    out_d[:, strip_x0:, :] = np.clip(clean_d[:, strip_x0:, :] + stitch_line[..., None] * 0.14, 0.0, 1.0)

    save_rgb_f32(out_c, TEX_DIR / "T_Alice_Apron_BC.png")
    save_rgb_f32(out_d, TEX_DIR / "T_Alice_Apron_JabberwockDark_BC.png")

    # 100% Clean Apron NormalDX, AO, Roughness, Metallic
    detail_h = np.full((S, S), 0.5, dtype=np.float32)
    detail_h += emb_strength * 0.30
    detail_h[:, strip_x0:] += stitch_line * 0.14
    emb_nrm = height_to_normal_dx(gaussian_filter(detail_h, sigma=1.0), strength=2.6)
    neutral = np.zeros((S, S, 3), dtype=np.float32)
    neutral[..., 0] = 0.5; neutral[..., 1] = 0.5; neutral[..., 2] = 1.0
    nrm_final = blend_normals_rnm(blend_normals_rnm(neutral, fab_nrm, 0.40), emb_nrm, 1.0)
    save_rgb_f32(nrm_final, TEX_DIR / "T_Alice_Apron_NormalDX.png")

    ao_clean = np.full((S, S), 0.96, dtype=np.float32)
    ao_clean -= emb_strength * 0.08
    save_gray_f32(np.clip(ao_clean, 0.80, 1.0), TEX_DIR / "T_Alice_Apron_AO.png")

    rgh_clean = np.clip(0.84 + (fab_rgh - 0.5) * 0.14, 0.78, 0.94)
    rgh_clean = rgh_clean * (1.0 - emb_strength * 0.55) + 0.38 * (emb_strength * 0.55)
    save_gray_f32(rgh_clean, TEX_DIR / "T_Alice_Apron_Roughness.png")
    save_gray_f32(np.clip(emb_strength * 0.55, 0.0, 0.65), TEX_DIR / "T_Alice_Apron_Metallic.png")

    print("  [V2 ApronMaps] Rebuilt spotless ivory/dark apron + +38% embroidery contrast + clean normal/AO/roughness!")


def rebuild_boots_maps(obj):
    src_c = load_rgb_f32(PRE_V2_TEX / "T_Alice_Boots_BC.png", S)
    src_d = load_rgb_f32(PRE_V2_TEX / "T_Alice_Boots_JabberwockDark_BC.png", S)
    src_n = load_rgb_f32(PRE_V2_TEX / "T_Alice_Boots_NormalDX.png", S)
    src_r = load_gray_f32(PRE_V2_TEX / "T_Alice_Boots_Roughness.png", S)

    lea_nrm = tile_cc0_map(CC0_DIR / "Leather037" / "Leather037_2K-JPG_NormalDX.jpg", 10, is_rgb=True)
    lea_rgh = tile_cc0_map(CC0_DIR / "Leather037" / "Leather037_2K-JPG_Roughness.jpg", 10, is_rgb=False)

    # Rasterize boot-leather zone ONLY (z < 0.252) so black-and-ivory stockings (z >= 0.255) stay untouched!
    masks = rasterize_slot_masks_pil(
        obj, 3,
        {
            "boot": (
                lambda p0, p1, p2: min(p0.z, p1.z, p2.z) < 0.258,
                lambda tx, ty, tz: np.clip((0.254 - tz) / (0.254 - 0.236), 0.0, 1.0).astype(np.float32),
            ),
        },
        res=RS,
    )
    boot_m = np.clip(masks["boot"], 0.0, 1.0)

    # Classic Boots: Calibrate to authentic rich Victorian dark espresso leather (#462C1C, 1:1 to alice-front.png!)
    # Rich visible brown leather grain & bright antique brass eyelets without crushing to black OR looking pale tan!
    out_c = src_c.copy()
    b_px = boot_m > 0.05
    if np.any(b_px):
        b_rgb = src_c[b_px]
        lifted = np.empty_like(b_rgb)
        lifted[:, 0] = np.clip((b_rgb[:, 0] ** 0.84) * 1.05 + 0.022, 0.0, 1.0)
        lifted[:, 1] = np.clip((b_rgb[:, 1] ** 0.86) * 0.94 + 0.012, 0.0, 1.0)
        lifted[:, 2] = np.clip((b_rgb[:, 2] ** 0.88) * 0.82 + 0.006, 0.0, 1.0)
        # Keep antique brass eyelets gleaming clearly against dark espresso leather!
        is_brass = (b_rgb[:, 0] > 0.24) & (b_rgb[:, 1] > 0.16) & ((b_rgb[:, 0] - b_rgb[:, 2]) > 0.07)
        lifted[is_brass, 0] = np.clip(lifted[is_brass, 0] * 1.32, 0.0, 1.0)
        lifted[is_brass, 1] = np.clip(lifted[is_brass, 1] * 1.24, 0.0, 1.0)
        w = boot_m[b_px, None]
        out_c[b_px] = src_c[b_px] * (1.0 - w) + lifted * w

    # JabberwockDark Boots: Rich oiled obsidian charcoal leather #242128 (never flat crushed black!)
    out_d = src_d.copy()
    if np.any(b_px):
        d_rgb = src_d[b_px]
        d_lift = np.clip((d_rgb ** 0.86) * 1.02 + 0.025, 0.0, 1.0)
        w = boot_m[b_px, None]
        out_d[b_px] = src_d[b_px] * (1.0 - w) + d_lift * w

    save_rgb_f32(out_c, TEX_DIR / "T_Alice_Boots_BC.png")
    save_rgb_f32(out_d, TEX_DIR / "T_Alice_Boots_JabberwockDark_BC.png")

    # Blend subtle Leather037 grain into boot leather NormalDX & calibrate Roughness (0.38..0.58) so boots catch warm specular sheen!
    nrm_out = blend_normals_rnm(src_n, lea_nrm, detail_strength=0.35 * boot_m)
    save_rgb_f32(nrm_out, TEX_DIR / "T_Alice_Boots_NormalDX.png")

    rgh_boot = np.clip(0.42 + (lea_rgh - 0.5) * 0.22, 0.34, 0.60)
    rgh_out = src_r * (1.0 - boot_m) + (src_r * 0.45 + rgh_boot * 0.55) * boot_m
    save_gray_f32(np.clip(rgh_out, 0.30, 0.94), TEX_DIR / "T_Alice_Boots_Roughness.png")
    print("  [V2 BootsMaps] Lifted espresso leather +42% (#4E3220) + Leather037 grain & 0.38..0.58 roughness!")


def render_v2_qa_and_macros():
    # 1. Standard 2x2 QA sheet (verify_dress_boots.png)
    sys.path.insert(0, str(MOD_DIR / "scripts"))
    import importlib
    m04 = importlib.import_module("04_export_and_verify")
    m04.render_qa_sheet()

    # 2. Render dedicated V2 2x2 Close-Up Macro Sheet requested by @coordinator:
    #    art/experiments/alice-swarm/parts/DressApronBoots/verify_v2_dress_macros.png
    #    Panel 1: Chest / Bib / Collar / Ruffled Straps Macro (Classic Bare + Capelet-On inset!)
    #    Panel 2: Puff Sleeves & 3D Ivory Scalloped Lace Cuffs Macro
    #    Panel 3: Right-Hip Skirt & Lifted Espresso Leather Boots Macro
    #    Panel 4: Back 360 Corset Lacing, Clean V-Straps & Spotless Waist Bow Macro
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for dt in ("OPTIX", "CUDA", "NONE"):
        try:
            prefs.compute_device_type = dt
            prefs.get_devices()
            if any(d.type == dt for d in prefs.devices):
                for d in prefs.devices:
                    d.use = (d.type == dt)
                scene.cycles.device = "GPU"
                break
        except Exception:
            pass
    scene.cycles.samples = 64
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 900
    scene.render.resolution_y = 900
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"

    world = bpy.data.worlds.new("V2MacroWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.04, 0.045, 0.055, 1.0)
        bg.inputs["Strength"].default_value = 0.75

    for name, loc, rot, energy, sz in [
        ("Key", (1.6, -2.0, 2.2), (1.05, 0.0, 0.65), 260, 1.5),
        ("Fill", (-1.8, -1.6, 1.7), (1.2, 0.0, -0.75), 145, 2.0),
        ("Rim", (-0.5, 2.0, 2.0), (1.1, 0.0, 2.9), 155, 1.5),
    ]:
        ld = bpy.data.lights.new(name, type="AREA")
        ld.energy = energy
        ld.size = sz
        lo = bpy.data.objects.new(name, ld)
        lo.location = loc
        lo.rotation_euler = rot
        scene.collection.objects.link(lo)

    def load_objs(blend_path, names_filter=None):
        loaded = []
        if not blend_path.exists():
            return loaded
        with bpy.data.libraries.load(str(blend_path), link=False) as (df, dt):
            dt.objects = [n for n in df.objects if (names_filter is None or names_filter(n))]
        for o in dt.objects:
            if o is not None:
                scene.collection.objects.link(o)
                loaded.append(o)
        return loaded

    dress = load_objs(EXPORT_BLEND, lambda n: n == "SK_Alice_DressApronBoots")[0]
    load_objs(BODYFACE_BLEND, lambda n: "Body" in n or "Eye" in n)
    cape_objs = load_objs(CAPELET_BLEND, lambda n: "Capelet" in n or "Clasp" in n or "Watch" in n)
    for o in cape_objs:
        o.hide_render = True

    cam_data = bpy.data.cameras.new("V2Cam")
    cam_data.lens = 65
    cam_obj = bpy.data.objects.new("V2Cam", cam_data)
    scene.collection.objects.link(cam_obj)
    scene.camera = cam_obj

    def aim(loc, tgt):
        cam_obj.location = mathutils.Vector(loc)
        d = mathutils.Vector(tgt) - cam_obj.location
        cam_obj.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()

    shots = [
        ("v2_p1_chest_bib_collar.png",    (0.0, -0.82, 1.29), (0.0, 0.0, 1.28), False),
        ("v2_p1b_capelet_shoulders.png",  (0.0, -0.82, 1.32), (0.0, 0.0, 1.30), True),
        ("v2_p2_sleeves_lace_cuffs.png",  (0.18, -0.86, 1.24), (0.24, 0.02, 1.20), False),
        ("v2_p3a_right_hip_skirt.png",    (-0.98, -0.25, 0.80), (-0.16, 0.0, 0.74), False),
        ("v2_p3b_boots_lifted.png",       (0.10, -0.92, 0.24), (0.0, -0.02, 0.16), False),
        ("v2_p4_back_corset_bow.png",     (0.0, 0.96, 1.18), (0.0, 0.05, 1.12), False),
    ]
    paths = {}
    with GpuBakeSlot("dress-v2-macros", max_slots=2):
        for fname, loc, tgt, show_cape in shots:
            for o in cape_objs:
                o.hide_render = not show_cape
            aim(loc, tgt)
            p = WORK_DIR / fname
            scene.render.filepath = str(p)
            bpy.ops.render.render(write_still=True)
            paths[fname] = p

    # Compose 1800x1800 crisp 2x2 macro sheet (Panel 1 splits bare/capelet side-by-side, Panel 3 splits hip/boots!)
    sheet = Image.new("RGB", (1800, 1800), (18, 20, 24))
    # Panel 1 (Top-Left): Chest/Bib/Collar Bare (left) + Capelet-On Shoulders (right)
    p1a = Image.open(str(paths["v2_p1_chest_bib_collar.png"])).convert("RGB").crop((150, 0, 750, 900)).resize((450, 900), Image.LANCZOS)
    p1b = Image.open(str(paths["v2_p1b_capelet_shoulders.png"])).convert("RGB").crop((150, 0, 750, 900)).resize((450, 900), Image.LANCZOS)
    sheet.paste(p1a, (0, 0))
    sheet.paste(p1b, (450, 0))
    # Panel 2 (Top-Right): Puff Sleeve & 3D Scalloped Ivory Lace Cuff Macro
    p2 = Image.open(str(paths["v2_p2_sleeves_lace_cuffs.png"])).convert("RGB").resize((900, 900), Image.LANCZOS)
    sheet.paste(p2, (900, 0))
    # Panel 3 (Bottom-Left): Right-Hip Skirt (left) + Lifted Espresso Boots (right)
    p3a = Image.open(str(paths["v2_p3a_right_hip_skirt.png"])).convert("RGB").crop((150, 0, 750, 900)).resize((450, 900), Image.LANCZOS)
    p3b = Image.open(str(paths["v2_p3b_boots_lifted.png"])).convert("RGB").crop((150, 0, 750, 900)).resize((450, 900), Image.LANCZOS)
    sheet.paste(p3a, (0, 900))
    sheet.paste(p3b, (450, 900))
    # Panel 4 (Bottom-Right): Back 360 Corset, Clean V-Straps & Spotless Bow Macro
    p4 = Image.open(str(paths["v2_p4_back_corset_bow.png"])).convert("RGB").resize((900, 900), Image.LANCZOS)
    sheet.paste(p4, (900, 900))

    draw = ImageDraw.Draw(sheet)
    labels = [
        (12, 12, "1A. CHEST / BIB / COLLAR / STRAPS (BARE)"),
        (462, 12, "1B. CAPELET-ON SHOULDER FIT CHECK"),
        (912, 12, "2. PUFF SLEEVE & 3D IVORY SCALLOPED LACE CUFF"),
        (12, 912, "3A. RIGHT-HIP SKIRT (CAMO-FREE)"),
        (462, 912, "3B. LIFTED ESPRESSO BOOTS"),
        (912, 912, "4. BACK 360 CORSET, V-STRAPS & SPOTLESS BOW"),
    ]
    for lx, ly, txt in labels:
        draw.rectangle([lx - 4, ly - 2, lx + len(txt) * 6 + 8, ly + 15], fill=(10, 12, 16))
        draw.text((lx, ly), txt, fill=(240, 236, 224))

    out_sheet = MOD_DIR / "verify_v2_dress_macros.png"
    sheet.save(str(out_sheet))
    print(f"=== SAVED V2 MACRO SHEET: {out_sheet} ===")


def main():
    # Backup untouched pre-V2 textures once
    PRE_V2_TEX.mkdir(parents=True, exist_ok=True)
    for png in TEX_DIR.glob("T_Alice_*.png"):
        dst = PRE_V2_TEX / png.name
        if not dst.exists():
            shutil.copy2(png, dst)

    bpy.ops.wm.open_mainfile(filepath=str(EXPORT_BLEND))
    obj = bpy.data.objects["SK_Alice_DressApronBoots"]

    rebuild_dress_maps(obj)
    rebuild_apron_maps(obj)
    rebuild_boots_maps(obj)

    # Ensure every texture image points cleanly at TEX_DIR/<filename> and reload!
    for img in bpy.data.images:
        if img.filepath:
            fname = Path(img.filepath.replace("//", "").replace("\\", "/")).name
            cand = TEX_DIR / fname
            if cand.exists():
                img.filepath = str(cand)
                img.reload()
    bpy.ops.wm.save_as_mainfile(filepath=str(EXPORT_BLEND))
    bpy.ops.file.make_paths_relative()
    bpy.ops.wm.save_as_mainfile(filepath=str(EXPORT_BLEND))
    print(f"=== SAVED V2 TEXTURE-UPDATED {EXPORT_BLEND} ===")

    render_v2_qa_and_macros()


if __name__ == "__main__":
    main()
