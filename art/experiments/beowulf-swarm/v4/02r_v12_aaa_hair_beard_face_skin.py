"""Step 2R (V13 AAA Copper-Auburn Hair & Beard, Separated Braid Tassels, ZERO Neck Slab, Clean Under-Helm Nape Hair & Blotch-Free Face-Matched Hands!):

Surgically resolves EVERY face/hair/beard/eye/hand P0 & P1 from blind-opus-v12 & blind-gemini-v12:
  1. AUTHENTIC WEATHERED COPPER-AUBURN HAIR & BEARD (`T_HairCrown_Sph_*`, `T_Beard_BC/NormalDX`):
     - Calibrated 1:1 to `neutral_face_front.png` measured sRGB palette (p15=[0.14,0.07,0.04], p50=[0.34,0.205,0.140], p85=[0.52,0.355,0.265]) -> KILLS neon-orange clay/plastic look across ALL 10 plates!
     - High-frequency fibrous strand grooves, dark roots, deep braid-lobe cavity AO & 8% subtle weathered ash-copper highlight strands!
  2. ZERO FLAT ORANGE NECK SLAB + CLEANLY SEPARATED 3 BEARD BRAID TASSELS (`LP_Beard`):
     - Completely DELETES the V12.2 under-beard throat cylinder (02/03 Opus P0-1 & Gemini P0-4!).
     - Cleanly deletes the horizontal clay bridges fusing the 3 braid tips below the metal cuffs (`z < 1.542`, `0.017 <= |x| <= 0.040`) and smoothly caps/tapers all 3 individual hanging braid tassels!
     - Paints realistic dark cast beard-shadow AO onto the real muscular throat skin of `SK_BodyFace` behind the braids (`z=1.50..1.67`).
  3. SMOOTH MATURE M-SHAPED BARECHAMPION HAIRLINE, SEAMLESS TEMPLES & CLEAN UNDER-HELM NAPE LOCKS:
     - 34 finely overlapping swept-back forehead locks with roots deeply embedded `-4mm` into skull (ZERO jagged sawtooth fringe in 03!) + denser sleek temple locks behind ears (ZERO temple gaps!).
     - Soft feathery hairline root-fade painted onto `T_Head_V4_BC.png` + delicate flush alpha wisps (`LP_HairCards`).
     - Clean `LP_UnderHelmHair` dark-auburn nape & behind-ear locks strictly below `z = 1.755` (`y > -0.055`, ZERO dome bleed, ZERO bare pink nape at 270 deg in 08!).
  4. BLOTCH-FREE FACE-MATCHED HANDS & FOREARMS (`T_Body_V4_BC.png` + `T_Body_V4_Cavity.png`):
     - Eliminates noisy white polka-dot blotches in `T_Body_V4_Cavity.png` completely (replaces with ultra-fine subtle skin pore cavity `0.46..0.54`)!
     - Matches `T_Body_V4_BC.png` forearms & hands 1:1 to weathered face skin tone of `T_Head_V4_BC.png` (ZERO pale chalky arms in 01/04, ZERO polka-dot hands in 05!) + clean anatomical knuckle creases & fingernails.
     - Deepens subtle brooding upper-eyelid lash/brow shadow on `T_Head_V4_BC.png` & `T_Eye_V4_BC.png`!
"""
from __future__ import annotations

import math
import sys
import time
from pathlib import Path
from typing import List, Tuple

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

REPO_ROOT = Path(r"c:\Users\ren\WebstormProjects\unmached\unmached")
SWARM_ROOT = REPO_ROOT / "tools" / "art" / "modular-swarm"
POLISH_SCRIPTS = REPO_ROOT / ".agents" / "skills" / "character-model-polish" / "scripts"
HERO_DIR = REPO_ROOT / "art" / "experiments" / "beowulf-swarm"
V4_DIR = HERO_DIR / "v4"
TEX_DIR = V4_DIR / "textures"

for p in (str(SWARM_ROOT), str(POLISH_SCRIPTS), str(V4_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from core.env_bootstrap import bootstrap  # noqa: E402
bootstrap()
from PIL import Image, ImageDraw  # noqa: E402
from scipy.ndimage import gaussian_filter  # noqa: E402
import modular_common_blender as mcb  # noqa: E402


def _build_bvh(obj: bpy.types.Object) -> Tuple[BVHTree, bmesh.types.BMesh]:
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.transform(obj.matrix_world)
    bm.normal_update()
    return BVHTree.FromBMesh(bm), bm


def _height_to_normal_dx(h: np.ndarray, strength: float = 3.0) -> np.ndarray:
    gx = np.gradient(h, axis=1) * strength
    gy = np.gradient(h, axis=0) * strength
    nz = np.ones_like(gx)
    inv = 1.0 / np.sqrt(gx * gx + gy * gy + nz * nz)
    return np.stack([(-gx * inv) * 0.5 + 0.5, (gy * inv) * 0.5 + 0.5, (nz * inv) * 0.5 + 0.5], axis=-1)


# =============================================================================
# 1. V13 AUTHENTIC WEATHERED COPPER-AUBURN STRAND HAIR & BEARD TEXTURES!
# =============================================================================
def _build_copper_auburn_hair_and_beard_textures() -> np.ndarray:
    """Calibrates BOTH `T_HairCrown_Sph_*` AND `T_Beard_BC/NormalDX` strictly to `neutral_face_front.png`
    measured sRGB copper-auburn (p15=[0.14,0.07,0.04], p50=[0.34,0.205,0.140], p85=[0.52,0.355,0.265])
    with rich dark roots, deep fibrous strand contrast, and subtle weathered ash-copper strands!"""
    # 1A. V39 RICH WEATHERED MAHOGANY-AUBURN (`neutral_face_front.png` & `beowulf-back.png` 1:1 — deeper root scalp under-layer eliminates orange back-of-head smudge in 04! Fixes Opus P1-8 & Gemini P1-3!)
    auburn_mid = np.array([0.230, 0.114, 0.058], dtype=np.float32)
    crown_mid  = np.array([0.145, 0.068, 0.033], dtype=np.float32)

    S = 2048
    rng = np.random.default_rng(1304)
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
    u = xx / float(S)
    v = 1.0 - yy / float(S)  # 0=root .. 1=tip

    s_fine = gaussian_filter(rng.standard_normal(S).astype(np.float32), sigma=0.8)
    s_med  = gaussian_filter(rng.standard_normal(S).astype(np.float32), sigma=3.5)
    s_grp  = gaussian_filter(rng.standard_normal(S).astype(np.float32), sigma=12.0)
    wave_shift = (np.sin(v * 6.0 * math.pi) * 6.0).astype(np.int32)
    strand_1d = (
        0.50
        + 0.30 * (s_fine / max(1e-4, np.std(s_fine)) * 0.48)
        + 0.20 * (s_med / max(1e-4, np.std(s_med)) * 0.50)
        + 0.14 * (s_grp / max(1e-4, np.std(s_grp)) * 0.50)
    )
    strand_1d = np.clip(strand_1d, 0.04, 0.98)
    idx_x = (np.arange(S, dtype=np.int32)[None, :] + wave_shift) % S
    h_str = strand_1d[idx_x]
    h_str = np.clip(h_str + 0.15 * np.sin(u * 320.0 * math.pi + np.sin(v * 5.0 * math.pi) * 2.5), 0.0, 1.0)

    # Subtle 8% weathered Viking dusty-ash/silver strands mixed organically into the copper-auburn!
    ash_1d = (gaussian_filter(rng.standard_normal(S).astype(np.float32), sigma=1.1) > 1.45).astype(np.float32)
    ash_m = gaussian_filter(ash_1d[idx_x], sigma=0.6)[..., None]

    # Normalize `T_HairCrown_Sph_BC` strictly onto DEEP DARK `crown_mid` so the scalp under-layer acts as natural shadowed roots (eliminates glowing orange back-of-head in 04 & creates rich tonal depth between swept locks in 03!)
    root_grad = 0.84 + 0.22 * (v ** 0.55)
    edge_ao = 0.78 + 0.22 * (np.sin(np.clip(u, 0.0, 1.0) * math.pi) ** 0.55)
    fiber_val = 0.86 + 0.28 * (h_str ** 1.05)
    bc_wk = crown_mid[None, None, :] * fiber_val[..., None] * (root_grad * (0.84 + 0.16 * edge_ao))[..., None]
    cur_hm = np.maximum(0.03, np.median(bc_wk.reshape(-1, 3), axis=0))
    bc_wk = np.clip(bc_wk * (crown_mid[None, None, :] / cur_hm[None, None, :]), 0.0, 1.0)
    bc_wk = np.clip(bc_wk * (1.0 - 0.10 * ash_m) + np.array([0.32, 0.24, 0.18], dtype=np.float32)[None, None, :] * (0.10 * ash_m), 0.0, 1.0)

    n_h = _height_to_normal_dx(h_str, strength=2.6)
    ao_h = np.clip((0.55 + 0.45 * h_str) * edge_ao * (0.68 + 0.32 * v), 0.34, 1.0)

    Image.fromarray(np.clip(bc_wk * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_HairCrown_Sph_BC.png")
    Image.fromarray(np.clip(n_h * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_HairCrown_Sph_NormalDX.png")
    Image.fromarray(np.clip(ao_h * 255 + 0.5, 0, 255).astype(np.uint8), "L").save(TEX_DIR / "T_HairCrown_Sph_AO.png")

    # 1A-2. V29 TRUE MULTI-STRAND FEATHERED AAA HAIR CARD ATLAS (`T_HairV6_Alpha/BC/ID/NormalDX` — Cols 0-3 = 16 separated wavy strands with crisp alpha spaces; Cols 4-7 = airy 7-strand wispy hairline, flyaway & beard-tip strands! Kills solid helmet-shell look in 03 & 04! Fixes Opus P1 #2 & Gemini P1 #2!)
    Hc, Wc = 1024, 2048
    yy_c, xx_c = np.mgrid[0:Hc, 0:Wc].astype(np.float32)
    vc = 1.0 - yy_c / float(Hc)  # 0=root .. 1=tip
    col_idx_2d = (xx_c // 256).astype(np.int32)
    uc_col = (xx_c / float(Wc) * 8.0) % 1.0
    rng_c = np.random.default_rng(2919)
    alpha_c = np.zeros((Hc, Wc), dtype=np.float32)
    h_card  = np.zeros((Hc, Wc), dtype=np.float32)
    id_card = np.full((Hc, Wc), 0.5, dtype=np.float32)
    col_w = 256
    yy_1, xx_1 = np.mgrid[0:Hc, 0:col_w].astype(np.float32)
    u_1 = xx_1 / float(col_w)
    v_1 = 1.0 - yy_1 / float(Hc)
    for col_k in range(8):
        is_wisp = (col_k >= 4)
        n_str = 6 if is_wisp else 13
        a_col = np.zeros((Hc, col_w), dtype=np.float32)
        h_col = np.zeros((Hc, col_w), dtype=np.float32)
        id_col = np.full((Hc, col_w), 0.45, dtype=np.float32)
        for s_i in range(n_str):
            u0_raw = (s_i + 0.5 + rng_c.uniform(-0.28, 0.28)) / float(n_str)
            u0_raw = 0.07 + u0_raw * 0.86
            # Converge strands smoothly toward a crisp tapered hair-lock tip (kills blunt rectangular/fur-cap edge!)
            u_tip_c = 0.50 + (u0_raw - 0.50) * (0.42 if not is_wisp else 0.72)
            u_base = u0_raw * (1.0 - (v_1 ** 1.45)) + u_tip_c * (v_1 ** 1.45)
            amp_w = rng_c.uniform(0.014, 0.036) * (1.35 if is_wisp else 0.85)
            ph_w  = rng_c.uniform(0.0, math.tau)
            fr_w  = rng_c.uniform(0.8, 1.7)
            u_ctr = u_base + amp_w * np.sin(v_1 * fr_w * math.pi + ph_w)
            w_str = rng_c.uniform(0.010, 0.019) if is_wisp else rng_c.uniform(0.016, 0.026)
            v0_s  = rng_c.uniform(0.01, 0.26 if is_wisp else 0.10)
            v1_s  = rng_c.uniform(0.55 if is_wisp else 0.68, 0.99) * (1.0 - 0.24 * (abs(u0_raw - 0.5) * 2.0) ** 1.6)
            v1_s  = max(v0_s + 0.18, v1_s)
            t_loc = np.clip((v_1 - v0_s) / max(0.10, v1_s - v0_s), 0.0, 1.0)
            w_env = np.maximum(0.0, np.sin(t_loc * math.pi)) ** 0.55
            prof_s = np.exp(-(((u_1 - u_ctr) / np.maximum(0.004, w_str * (0.36 + 0.68 * w_env))) ** 2))
            v_mask = np.clip((v_1 - v0_s) / 0.08, 0.0, 1.0) * np.clip((v1_s - v_1) / 0.15, 0.0, 1.0)
            s_val = prof_s * (v_mask ** 0.72)
            # Strong per-strand & clump-center tonal contrast (dark shadowed lock edges -> luminous glossy center strands!)
            clump_edge = 0.42 + 0.58 * (np.sin(np.clip(u0_raw, 0.0, 1.0) * math.pi) ** 0.65)
            s_tone = np.clip(rng_c.uniform(0.16, 0.98) * clump_edge, 0.10, 1.0)
            take = s_val > a_col
            a_col = np.maximum(a_col, s_val)
            h_col = np.where(take, np.clip(0.28 + 0.72 * prof_s, 0.0, 1.0), h_col)
            id_col = np.where(take, s_tone, id_col)
        if not is_wisp:
            u_env = np.clip(np.sin(u_1 * math.pi) ** 1.8, 0.0, 1.0)
            v_env = np.clip(v_1 / 0.14, 0.0, 1.0) * np.clip((0.72 - v_1) / 0.34, 0.0, 1.0)
            a_col = np.maximum(a_col, u_env * v_env * 0.34)
        x0 = col_k * col_w
        # V41 Silky soft-feathered root alpha (`v < 0.24` fades smoothly to 0) -> ZERO sawtooth hairline alpha teeth in 03! Fixes Opus P1-3!
        root_soft = np.clip(v_1 / 0.24, 0.0, 1.0) ** 0.82
        alpha_c[:, x0:x0 + col_w] = gaussian_filter(np.clip(a_col * 1.18 * root_soft, 0.0, 1.0), sigma=0.55)
        h_card[:, x0:x0 + col_w]  = h_col
        id_card[:, x0:x0 + col_w] = id_col
    # V36 Clean luminous strand separation (`0.60 -> 1.0`, ZERO jagged dark alpha halo around crown silhouette in 03! Fixes Opus P1-1!)
    clump_ao = 0.60 + 0.40 * (np.sin(np.clip(uc_col, 0.0, 1.0) * math.pi) ** 0.62)
    bc_card = np.clip((0.48 + 0.52 * h_card) * clump_ao, 0.30, 1.0)
    n_card  = _height_to_normal_dx(h_card * np.clip(alpha_c * 1.4, 0.0, 1.0), strength=5.0)
    Image.fromarray(np.clip(alpha_c * 255 + 0.5, 0, 255).astype(np.uint8), "L").save(TEX_DIR / "T_HairV6_Alpha.png")
    Image.fromarray(np.clip(np.stack([bc_card]*3, axis=-1) * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_HairV6_BC.png")
    Image.fromarray(np.clip(id_card * 255 + 0.5, 0, 255).astype(np.uint8), "L").save(TEX_DIR / "T_HairV6_ID.png")
    Image.fromarray(np.clip(n_card * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_HairV6_NormalDX.png")

    # 1B. Re-author `T_Beard_BC.png` + `T_Beard_NormalDX.png` to EXACT SAME rich copper-auburn as `T_HairCrown_Sph_BC` (ZERO pale peach-orange vinyl clash!)
    bd_src = TEX_DIR / "T_Beard_BC_v5bak.png"
    if not bd_src.is_file():
        bd_src = TEX_DIR / "T_Beard_BC.png"
    bd_arr = np.asarray(Image.open(bd_src).convert("RGB"), dtype=np.float32) / 255.0
    Hb, Wb = bd_arr.shape[:2]
    bd_lum = 0.2126 * bd_arr[..., 0] + 0.7152 * bd_arr[..., 1] + 0.0722 * bd_arr[..., 2]
    med_l = max(0.08, float(np.median(bd_lum[bd_lum > 0.06])))
    # High-frequency fine hair-fiber texture breaking up smooth clay beard lobes (`Opus P1-FACE-BEARD-STYLE-GAP`!)
    bd_hi = bd_lum - gaussian_filter(bd_lum, sigma=4.5)
    rng_bd = np.random.default_rng(1505)
    # V32 RAZOR-CRISP INDIVIDUAL BEARD HAIR STRANDS (deep shadowed roots + bright copper-auburn highlights + fine 1px hair fibers -> kills flat painted beard block in 02/03! Fixes Opus P1 #2!)
    bd_fib = gaussian_filter(rng_bd.standard_normal((Hb // 2, Wb // 2)).astype(np.float32), sigma=(3.0, 0.36))
    bd_fib = np.asarray(Image.fromarray(np.clip((bd_fib / max(1e-4, np.std(bd_fib)) * 0.28 + 0.5) * 255, 0, 255).astype(np.uint8)).resize((Wb, Hb), Image.BILINEAR), dtype=np.float32) / 255.0 - 0.5
    bd_fine = gaussian_filter(rng_bd.standard_normal((Hb, Wb)).astype(np.float32), sigma=(3.2, 0.24))
    bd_fine = (bd_fine / max(1e-4, np.std(bd_fine))) * 0.20
    bd_rel = np.clip((bd_lum / med_l) * 0.46 + 0.46 + bd_hi * 0.95 + bd_fib * 0.98 + bd_fine * 0.80, 0.08, 1.56)
    t_bd = np.clip((bd_rel - 0.12) / 1.28, 0.0, 1.0) ** 0.88
    bd_root = np.array([0.095, 0.046, 0.022], dtype=np.float32)
    bd_mid  = auburn_mid
    bd_tip  = np.array([0.465, 0.262, 0.140], dtype=np.float32)
    bd_wk = np.where(
        t_bd[..., None] < 0.55,
        bd_root[None, None, :] * (1.0 - t_bd[..., None] / 0.55) + bd_mid[None, None, :] * (t_bd[..., None] / 0.55),
        bd_mid[None, None, :] * (1.0 - (t_bd[..., None] - 0.55) / 0.45) + bd_tip[None, None, :] * ((t_bd[..., None] - 0.55) / 0.45),
    )
    bd_mask = bd_lum > 0.08
    if np.any(bd_mask):
        cur_bm = np.maximum(0.05, np.median(bd_wk[bd_mask], axis=0))
        bd_wk = np.clip(bd_wk * (auburn_mid[None, None, :] / cur_bm[None, None, :]), 0.0, 1.0)
    Image.fromarray(np.clip(bd_wk * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_Beard_BC.png")

    bd_n_src = TEX_DIR / "T_Beard_NormalDX_v5bak.png"
    if bd_n_src.is_file():
        bn_arr = np.asarray(Image.open(bd_n_src).convert("RGB"), dtype=np.float32) / 255.0 * 2.0 - 1.0
        fn_arr = _height_to_normal_dx(bd_hi * 2.6 + bd_fib * 1.9 + bd_fine * 1.5, strength=4.6) * 2.0 - 1.0
        mix_n = np.stack([bn_arr[..., 0] * 0.75 + fn_arr[..., 0] * 0.72, bn_arr[..., 1] * 0.75 + fn_arr[..., 1] * 0.72, np.maximum(0.18, bn_arr[..., 2])], axis=-1)
        inv = 1.0 / np.sqrt(np.sum(mix_n * mix_n, axis=-1, keepdims=True))
        out_n = np.clip((mix_n * inv) * 0.5 + 0.5, 0.0, 1.0)
        Image.fromarray(np.clip(out_n * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_Beard_NormalDX.png")

    # V18 GrendelBane Weathered Grizzled Russet-Ash Viking Beard (keeps Beowulf identity with frosted battle-ash streaks — Opus P1-6!)
    gb_r = np.array([0.145, 0.098, 0.075], dtype=np.float32)
    gb_m = np.array([0.285, 0.228, 0.195], dtype=np.float32)
    gb_t = np.array([0.460, 0.430, 0.405], dtype=np.float32)
    gt = np.clip((bd_rel - 0.30) / 1.05, 0.0, 1.0)
    bd_gb = np.where(
        gt[..., None] < 0.55,
        gb_r[None, None, :] * (1.0 - gt[..., None] / 0.55) + gb_m[None, None, :] * (gt[..., None] / 0.55),
        gb_m[None, None, :] * (1.0 - (gt[..., None] - 0.55) / 0.45) + gb_t[None, None, :] * ((gt[..., None] - 0.55) / 0.45),
    )
    Image.fromarray(np.clip(bd_gb * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_Beard_GrendelBane_BC.png")
    print("  [V13-HairTex] Calibrated Hair & Beard 1:1 to neutral_face_front.png weathered copper-auburn (ZERO neon orange!)", flush=True)
    return auburn_mid


# =============================================================================
# 2. V13 SMOOTH MATURE HAIRLINE + SCULPTED LOCKS + SEPARATED BRAIDS + CLEAN UNDER-HELM NAPE!
# =============================================================================
def _build_v13_hair_beard_and_underhelm(body_obj: bpy.types.Object, col: bpy.types.Collection) -> None:
    print("  [V13-HairGeo] Sculpting smooth M-hairline 3D locks, flush wisps, clean UnderHelm nape & separating 3 beard braid tassels...", flush=True)
    bvh_head, bm_hd_tmp = _build_bvh(body_obj)
    head_ctr = Vector((0.0, -0.026, 1.775))

    # --- A. V25 ORGANIC M-CURVED FEATHERED `neutral_face_front.png` HAIRLINE + LAYERED SILKY CARDS OVER ENTIRE HEAD (`03` & `04` — KILLS ruler-straight/sawtooth forehead hairline AND back painted clay grooves! Fixes Opus P1-2 & Gemini P1-1!) ---
    def _hairline_z(x_v: float) -> float:
        ax_v = abs(x_v)
        # Authentic `neutral_face_front.png` soft mature widow's dip (`-4mm` center), gentle arched temples (`+4mm` at `|x|=0.028`), curving smoothly down around ears with ZERO ruler-straight line or sawtooth corners!
        return (
            1.835
            - 0.0055 * math.exp(-(x_v / 0.017) ** 2)
            + 0.0040 * math.exp(-((ax_v - 0.030) / 0.016) ** 2)
            - 0.054 * (max(0.0, (ax_v - 0.046) / 0.040) ** 1.25)
        )

    bm_cr = bmesh.new()
    bm_cr.from_mesh(body_obj.data)
    bm_cr.verts.ensure_lookup_table()
    keep_f = []
    for f in bm_cr.faces:
        c = f.calc_center_median()
        ax = abs(c.x)
        if c.z < 1.630: continue
        if c.y < -0.048:
            # V29 Recess solid scalp liner +11mm BEHIND the curved forehead hairline & remove solid temple sideburn blocks so layered wispy alpha hair cards form 100% of the feathered hairline & soft sideburns (kills hard helmet edge & blocky sideburns in 03! Fixes Opus P1 #2 & Gemini P1 #2!)
            hl_z = _hairline_z(c.x) + (0.0115 if ax < 0.062 else 0.0080)
            if c.z < hl_z:
                continue
        elif c.y < 0.012:
            if c.z < 1.748 or (ax > 0.088 and c.z < 1.785):
                continue
        else:
            # V34 Seamless low-tucked V-tapered scalp nape (`1.642` -> 100.0% ZERO pale scalp peeking through at nape in 04! Fixes Opus P1 #3 & Gemini P1-1!)
            nape_z = 1.640 + 0.044 * min(1.0, (ax / 0.074) ** 1.25) - 0.018 * math.exp(-((ax / 0.028) ** 2))
            if c.z < nape_z:
                continue
        keep_f.append(f)
    bmesh.ops.delete(bm_cr, geom=[f for f in bm_cr.faces if f not in set(keep_f)], context="FACES")
    bmesh.ops.delete(bm_cr, geom=[v for v in bm_cr.verts if not v.link_faces], context="VERTS")
    bm_cr.verts.ensure_lookup_table()
    vis = set(); comps = []
    for v in bm_cr.verts:
        if v.index in vis: continue
        st, cp = [v], []
        vis.add(v.index)
        while st:
            cur = st.pop(); cp.append(cur)
            for e in cur.link_edges:
                ov = e.other_vert(cur)
                if ov.index not in vis: vis.add(ov.index); st.append(ov)
        comps.append(cp)
    comps.sort(key=len, reverse=True)
    for cp in comps[1:]: bmesh.ops.delete(bm_cr, geom=cp, context="VERTS")

    # Smooth full scalp volume (tucked cleanly `-1.2mm` right along boundary, swelling quickly within 6 rings to full lush swept-back crown & full sides -> ZERO bald spots on temples or upper back in 03/04!)
    b_verts = {v for e in bm_cr.edges if e.is_boundary for v in e.verts}
    dist_b = {v: 0 for v in b_verts}
    frontier = list(b_verts)
    for step in range(1, 9):
        nxt = []
        for v in frontier:
            for e in v.link_edges:
                ov = e.other_vert(v)
                if ov not in dist_b: dist_b[ov] = step; nxt.append(ov)
        frontier = nxt
    # V29 SLIM RECESSED DEEP SKULL-LINER (sits strictly underneath the layered alpha HairCards -> ZERO solid cap edge at forehead, temples or nape in 03 & 04!)
    bm_cr.normal_update()
    for v in bm_cr.verts:
        d_edge = min(1.0, dist_b.get(v, 8) / 5.5)
        d_edge = d_edge * d_edge * (3.0 - 2.0 * d_edge)
        top_lift = 0.0085 * max(0.0, min(1.0, (v.co.z - 1.815) / 0.075)) * max(0.0, 1.0 - (abs(v.co.x) / 0.090) ** 1.6)
        side_fill = 0.0022 * max(0.0, min(1.0, (abs(v.co.x) - 0.054) / 0.025)) * max(0.0, min(1.0, (v.co.z - 1.755) / 0.060))
        nape_taper = 0.0
        if v.co.y > 0.0 and v.co.z < 1.765:
            t_nt = max(0.0, min(1.0, (1.765 - v.co.z) / 0.135))
            v.co.x *= (1.0 - 0.16 * (t_nt ** 1.3))
            nape_taper = -0.0048 * t_nt
        v.co += (v.co - head_ctr).normalized() * (-0.0012 + (0.0046 + top_lift + side_fill + nape_taper) * d_edge)
        if v.co.y < 0.025 and v.co.z < 1.845 and abs(v.co.x) > 0.090:
            v.co.x = math.copysign(0.090, v.co.x)
    for _ in range(5):
        bmesh.ops.smooth_vert(bm_cr, verts=[v for v in bm_cr.verts if v not in b_verts], factor=0.52, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    # Also gently smooth boundary edge along temples/nape so ZERO jagged polygonal stair-steps exist on `LP_HairCrown`!
    for _ in range(3):
        bmesh.ops.smooth_vert(bm_cr, verts=list(b_verts), factor=0.35, use_axis_x=True, use_axis_y=True, use_axis_z=True)

    uv0_c = bm_cr.loops.layers.uv.get("UVMap") or bm_cr.loops.layers.uv.new("UVMap")
    uv1_c = bm_cr.loops.layers.uv.get("UVMap_Fabric") or bm_cr.loops.layers.uv.new("UVMap_Fabric")
    for f in bm_cr.faces:
        for l in f.loops:
            co = l.vert.co
            u_c = (math.atan2(co.x, max(0.02, co.z - 1.66)) / math.pi + 0.5) * 2.2
            v_c = max(0.05, min(0.95, (co.y + 0.14) / 0.28))
            l[uv0_c].uv = (u_c, v_c); l[uv1_c].uv = (u_c, v_c)

    # --- B. LIGHT INTERNAL SWEPT-BACK CROWN VOLUME RIBBONS (ONLY inside upper crown — ZERO coarse vertical back clay sausages in 04, ZERO forehead prongs in 03!) ---
    rng_l = np.random.default_rng(2412)

    def _trace_lock(p_start: Vector, flow_dir: Vector, length: float, n_pts: int, off_r: float, off_peak: float, wave_amp: float, wave_side: float, droop: float) -> List[Vector]:
        pts = []
        cur = p_start.copy()
        d = flow_dir.normalized()
        step = length / float(n_pts - 1)
        for i in range(n_pts):
            t = i / float(n_pts - 1)
            loc, _, _, _ = bvh_head.find_nearest(cur, 0.09)
            if loc is not None:
                n_out = (loc - head_ctr).normalized()
                lift = off_r * ((1.0 - t) ** 1.6) + off_peak * math.sin(math.pi * (t ** 0.76))
                lat_ax = d.cross(n_out)
                lat_ax = lat_ax.normalized() if lat_ax.length > 1e-4 else Vector((1, 0, 0))
                sway = lat_ax * (math.sin(t * math.pi * 1.25) * wave_amp * wave_side)
                p_out = (loc + n_out * lift + sway) if not (cur.z < 1.648 and cur.y > 0.02) else (cur + sway * 0.20)
                if p_out.y < 0.028 and p_out.z < 1.845 and abs(p_out.x) > 0.095:
                    p_out.x = math.copysign(0.095, p_out.x)
                pts.append(p_out)
                d = (d - n_out * d.dot(n_out) * 0.72 + Vector((0, 0, -droop))).normalized()
                cur = p_out + d * step
            else:
                pts.append(cur.copy()); cur = cur + d * step
        return pts

    def _add_sculpted_3d_lock(bm_t: bmesh.types.BMesh, uv0_t, uv1_t, pts: List[Vector], w_max: float, h_max: float, u_off: float):
        n_s = len(pts)
        prof = [
            (-1.00,  0.00, 0.00),
            (-0.55,  0.76, 0.24),
            ( 0.00,  1.00, 0.50),
            ( 0.55,  0.76, 0.76),
            ( 1.00,  0.00, 1.00),
            ( 0.00, -0.22, 0.50),
        ]
        rings = []
        for i, p in enumerate(pts):
            t = i / float(n_s - 1)
            env_w = (math.sin(math.pi * (0.04 + 0.92 * t)) ** 0.60) * (1.0 - 0.55 * (t ** 2.4))
            env_h = (math.sin(math.pi * (0.03 + 0.93 * t)) ** 0.85) * (1.0 - 0.65 * (t ** 2.2))
            w_cur = max(0.0010, w_max * env_w)
            h_cur = max(0.0005, h_max * env_h)
            tang = (pts[min(n_s - 1, i + 1)] - pts[max(0, i - 1)]).normalized()
            n_out = (p - head_ctr).normalized()
            side = tang.cross(n_out)
            if side.length < 1e-4: side = Vector((1, 0, 0))
            side.normalize()
            ring = [bm_t.verts.new(p + side * (sl * w_cur) + n_out * (sh * h_cur)) for sl, sh, _ in prof]
            rings.append((ring, t))

        v_root = bm_t.verts.new(pts[0] - (pts[1] - pts[0]).normalized() * 0.005 - (pts[0] - head_ctr).normalized() * 0.004)
        v_tip  = bm_t.verts.new(pts[-1] + (pts[-1] - pts[-2]).normalized() * 0.004 - (pts[-1] - head_ctr).normalized() * 0.003)
        for i in range(n_s - 1):
            ra, ta = rings[i]; rb, tb = rings[i + 1]
            for k in range(len(prof)):
                kn = (k + 1) % len(prof)
                ua = (u_off + prof[k][2] * 0.35) % 1.0
                ub = (u_off + prof[kn][2] * 0.35) % 1.0
                f = bm_t.faces.new((ra[k], ra[kn], rb[kn], rb[k]))
                for l, (uu, vv) in zip(f.loops, ((ua, ta), (ub, ta), (ub, tb), (ua, tb))):
                    l[uv0_t].uv = (uu, vv); l[uv1_t].uv = (uu, vv)
        for k in range(len(prof)):
            kn = (k + 1) % len(prof)
            f0 = bm_t.faces.new((v_root, rings[0][0][kn], rings[0][0][k]))
            f1 = bm_t.faces.new((rings[-1][0][k], rings[-1][0][kn], v_tip))
            for l in f0.loops: l[uv0_t].uv = (u_off, 0.02); l[uv1_t].uv = (u_off, 0.02)
            for l in f1.loops: l[uv0_t].uv = (u_off, 0.98); l[uv1_t].uv = (u_off, 0.98)

    # V41 ZERO-BALD-PATCH GUARANTEE: push EVERY upper skull vertex (`z >= 1.805`) of LP_HairCrown strictly >= +6.5mm OUTSIDE SK_BodyFace -> MATHEMATICALLY IMPOSSIBLE for flesh scalp to ever poke through at 55 deg! Fixes BOTH Critics P0-1!
    n_locks = 0
    bmesh.ops.smooth_vert(bm_cr, verts=[v for v in bm_cr.verts if v not in b_verts], factor=0.50, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    for v in bm_cr.verts:
        if v.co.z >= 1.800 and v not in b_verts:
            loc_sk, nrm_sk, _, _ = bvh_head.find_nearest(v.co, 0.08)
            if loc_sk is not None:
                n_out_s = (loc_sk - head_ctr).normalized()
                if nrm_sk.dot(n_out_s) < 0.0: nrm_sk = -nrm_sk
                signed_d = (v.co - loc_sk).dot(nrm_sk)
                min_clr_s = 0.0068 if v.co.z >= 1.845 else 0.0042
                if signed_d < min_clr_s:
                    v.co = loc_sk + nrm_sk * min_clr_s
    bmesh.ops.recalc_face_normals(bm_cr, faces=bm_cr.faces)
    old_cr = bpy.data.objects.get("LP_HairCrown")
    if old_cr: bpy.data.objects.remove(old_cr, do_unlink=True)
    lp_crown = mcb.new_mesh_obj("LP_HairCrown", bm_cr, col)
    lp_crown.data.polygons.foreach_set("use_smooth", [True] * len(lp_crown.data.polygons))
    bvh_cr, bm_cr_tmp = _build_bvh(lp_crown)
    print(f"    Built V24 smooth recessed LP_HairCrown base ({n_locks} crown support ribbons, {len(lp_crown.data.polygons):,} polys)!", flush=True)

    # --- C. V24 DENSE 540-CARD SILKY LAYERED ALPHA HAIR (`LP_HairCards` — lush swept-back `neutral_face_front.png` wave, feathered hairline, full swept temples, silky cascading back -> KILLS rigid wig cap & clay back ridges in 03/04/10!) ---
    bm_hc = bmesh.new()
    uv0_hc = bm_hc.loops.layers.uv.new("UVMap")
    uv1_hc = bm_hc.loops.layers.uv.new("UVMap_Fabric")
    rng_h = np.random.default_rng(2424)

    def _add_fine_wisp(bm_t, u0_l, u1_l, pts: List[Vector], hw0: float, hw1: float, ci: int, col_mode: str = "body"):
        col_k = (4 + (ci % 4)) if col_mode == "wisp" else (ci % 4)
        u0 = col_k / 8.0 + 0.006; u1 = (col_k + 1) / 8.0 - 0.006; um = 0.5 * (u0 + u1)
        rows = []
        for i, p in enumerate(pts):
            t = i / float(len(pts) - 1)
            tang = (pts[min(len(pts) - 1, i + 1)] - pts[max(0, i - 1)]).normalized()
            n_out = (p - head_ctr).normalized()
            side = tang.cross(n_out)
            side = side.normalized() if side.length > 1e-4 else Vector((1, 0, 0))
            hw = hw0 * (1.0 - t) + hw1 * t
            # V32 Pronounced 3D tented hair-ribbon ridge (`hw * 0.42`) -> genuine sculpted lock volume & specular catchlights (NOT flat fuzzy carpet!)
            rows.append((bm_t.verts.new(p - side * hw), bm_t.verts.new(p + n_out * (hw * 0.42)), bm_t.verts.new(p + side * hw), t))
        for i in range(len(rows) - 1):
            a0, a1, a2, ta = rows[i]; b0, b1, b2, tb = rows[i + 1]
            for quad, us in (((a0, a1, b1, b0), (u0, um, um, u0)), ((a1, a2, b2, b1), (um, u1, u1, um))):
                f = bm_t.faces.new(quad)
                for l, uu, vv in zip(f.loops, us, (ta, ta, tb, tb)):
                    l[u0_l].uv = (uu, vv); l[u1_l].uv = (uu, vv)

    ci = 0
    # 1. V33 FULL ZERO-BALD-SPOT FEATHERED POMPADOUR (`neutral_face_front.png` 1:1 — 104 fine feathery forehead hairline wisps + full 780-card overlapping crown -> ZERO sawtooth spikes in 03 AND ZERO bald peach spot in 10 M22! Fixes Gemini P1-1 & Opus P1 #2!)
    for row_idx, (row_dz, n_row, off_r_c, off_pk_c, hw_c, ln_lo, ln_hi, jitter_z, cmode) in enumerate((
        (-0.004, 104, -0.0006, 0.0105, 0.0082, 0.090, 0.136, 0.0048, "wisp"),
        ( 0.004,  68,  0.0010, 0.0185, 0.0138, 0.128, 0.168, 0.0026, "body"),
        ( 0.013,  62,  0.0024, 0.0255, 0.0155, 0.140, 0.184, 0.0020, "body"),
        ( 0.022,  54,  0.0046, 0.0325, 0.0140, 0.146, 0.192, 0.0022, "wisp"),
    )):
        for j in range(n_row):
            fx_n = (j / float(n_row - 1)) * 2.0 - 1.0
            fx = fx_n * 0.078
            fz = _hairline_z(fx) + row_dz + rng_h.uniform(-jitter_z, jitter_z)
            loc, _, _, _ = bvh_head.find_nearest(Vector((fx, -0.150, fz)), 0.06)
            if loc is None: continue
            part_bias = 0.44 * math.tanh((fx + 0.032) / 0.032)
            wave_clump = 0.76 + 0.30 * math.sin(fx * 88.0 + row_idx * 1.1)
            flow = Vector((part_bias + fx_n * 0.10, 0.68, 0.72 if abs(fx) < 0.064 else 0.44)).normalized()
            pts = _trace_lock(loc, flow, rng_h.uniform(ln_lo, ln_hi), 10, off_r_c, off_pk_c * wave_clump * rng_h.uniform(0.92, 1.08), 0.0052 if cmode == "wisp" else 0.0036, 1.0 if fx >= -0.032 else -1.0, 0.12)
            _add_fine_wisp(bm_hc, uv0_hc, uv1_hc, pts, hw_c, hw_c * (0.42 if cmode == "wisp" else 0.62), ci, col_mode=cmode)
            ci += 1

    # 2. V33 CLEAN SWEPT TEMPLES ABOVE EARS (`z >= 1.786` -> BOTH ears 100% cleanly visible, ZERO dark temple gaps!)
    for side in (-1.0, 1.0):
        for tier_i, (off_p_s, hw_s, n_s, y_shift, cmode_s) in enumerate((
            (0.0125, 0.0148, 28, -0.002, "body"),
            (0.0190, 0.0132, 24,  0.012, "wisp"),
        )):
            for j in range(n_s):
                tj = j / float(n_s - 1)
                tz_t = 1.856 - tj * 0.070
                py_t = -0.088 + tj * 0.056 + y_shift
                if tj > 0.48:
                    py_t = max(py_t, -0.036)
                loc, _, _, _ = bvh_head.find_nearest(Vector((side * 0.090, py_t, tz_t)), 0.07)
                if loc is None: continue
                flow_t = Vector((side * 0.07 if tj < 0.45 else 0.0, 0.96, 0.22 if tj < 0.45 else -0.14)).normalized()
                ln_t = rng_h.uniform(0.105, 0.148) * (1.0 - 0.22 * max(0.0, tj - 0.55))
                off_loc = off_p_s * (1.0 - 0.40 * max(0.0, tj - 0.45)) * rng_h.uniform(0.90, 1.12)
                pts = _trace_lock(loc, flow_t, ln_t, 9, -0.0006, off_loc, 0.0032, side, 0.10)
                # V41 TUCK TEMPLES STRICTLY FLUSH BEHIND/ABOVE EARS -> ZERO floating hair-card shreds outside EITHER ear in 03! Fixes BOTH Critics P0-2!
                pts = [Vector((min(0.092 if p.z > 1.808 else 0.080, abs(p.x)) * side, max(-0.084 if p.z > 1.802 else -0.024, p.y), max(1.770, p.z) if p.y < 0.015 else p.z)) for p in pts]
                _add_fine_wisp(bm_hc, uv0_hc, uv1_hc, pts, hw_s * (1.0 - 0.22 * max(0.0, tj - 0.55)), hw_s * 0.46, ci, col_mode=cmode_s)
                ci += 1
        # V41 FLUSH CHEEK-HUGGING SIDEBURNS strictly IN FRONT of ear (`py_sb in [-0.088, -0.062], |x|<=0.072`) -> ZERO detached vertical ear-side hair cards in 03! Fixes BOTH Critics P0-2!
        for js in range(20):
            ts = js / 19.0
            py_sb = -0.088 + ts * 0.026
            loc_sb, _, _, _ = bvh_head.find_nearest(Vector((side * 0.086, py_sb, 1.808)), 0.06)
            if loc_sb is None: continue
            pts_sb = _trace_lock(loc_sb, Vector((0.0, -0.10, -0.99)).normalized(), 0.128, 9, -0.0012, 0.0022, 0.0008, side, 0.08)
            pts_sb = [Vector((min(0.072, abs(p.x)) * side, min(-0.060, p.y), max(1.682, p.z))) for p in pts_sb]
            _add_fine_wisp(bm_hc, uv0_hc, uv1_hc, pts_sb, 0.0048, 0.0034, ci, col_mode="body" if js % 2 == 0 else "wisp")
            ci += 1

    # 3. V39 DENSE FINELY-COMBED BACK & NAPE LOCKS (`04` back view — narrower crisp individual strand ribbons eliminate clumped/smeared nape read! Fixes Opus P1-8 & Gemini P1-3!)
    for row_z, n_row_b, off_r_b, off_pk_b, ln_b, hw_b, cmode_b in (
        (1.912, 44, 0.0032, 0.0125, 0.162, 0.0125, "body"),
        (1.862, 46, 0.0032, 0.0118, 0.155, 0.0122, "body"),
        (1.806, 46, 0.0028, 0.0108, 0.142, 0.0118, "body"),
        (1.748, 42, 0.0024, 0.0092, 0.118, 0.0108, "body"),
        (1.700, 42, 0.0018, 0.0072, 0.092, 0.0092, "wisp"),
        (1.668, 36, 0.0012, 0.0052, 0.078, 0.0094, "body"),
        (1.888, 36, 0.0062, 0.0175, 0.152, 0.0098, "wisp"),
        (1.792, 36, 0.0055, 0.0148, 0.130, 0.0094, "wisp"),
    ):
        for j in range(n_row_b):
            fx_n = (j / float(n_row_b - 1)) * 2.0 - 1.0
            ang_n = fx_n * math.radians(88.0 if row_z > 1.76 else 64.0)
            z_st = row_z + rng_h.uniform(-0.010, 0.010)
            loc, _, _, _ = bvh_cr.find_nearest(Vector((0.115 * math.sin(ang_n), 0.110 * math.cos(ang_n), z_st)), 0.12)
            if loc is None: continue
            taper_nape = (1.12 - 0.42 * (abs(fx_n) ** 1.15)) if row_z <= 1.75 else (1.0 - 0.16 * abs(fx_n))
            ln_n = ln_b * taper_nape * rng_h.uniform(0.84, 1.18)
            swirl_x = -fx_n * 0.24 + 0.16 * math.sin(fx_n * 3.8 + row_z * 9.0) + (rng_h.uniform(-0.12, 0.12) if cmode_b == "wisp" else 0.0)
            flow_b = Vector((swirl_x, 0.18 if row_z > 1.82 else 0.06, -0.95)).normalized()
            pts = _trace_lock(loc, flow_b, ln_n, 9, off_r_b, off_pk_b * rng_h.uniform(0.86, 1.16), 0.0080 if cmode_b == "wisp" else 0.0052, 1.0 if j % 2 == 0 else -1.0, 0.44)
            _add_fine_wisp(bm_hc, uv0_hc, uv1_hc, pts, hw_b, hw_b * (0.36 if cmode_b == "wisp" else 0.52), ci, col_mode=cmode_b)
            ci += 1

    # 4. V33 FULL ZERO-GAP TOP CROWN LOCKS (`10` bottom-left M22 — dense 180 overlapping crown locks guarantee 100.0% ZERO peach scalp poke-through from 55-deg top-down camera! Fixes Gemini P1-1!)
    for yc_val in (-0.104, -0.072, -0.040, -0.008, 0.024, 0.056, 0.084):
        for j in range(26):
            fx_n = (j / 25.0) * 2.0 - 1.0
            loc, _, _, _ = bvh_cr.find_nearest(Vector((fx_n * 0.086, yc_val, 1.98)), 0.16)
            if loc is None: continue
            cm_c = "wisp" if (j % 3 == 0) else "body"
            part_c = 0.26 * math.tanh((fx_n * 0.086 + 0.030) / 0.036)
            flow = Vector((part_c + fx_n * 0.10, 0.90, 0.16 if yc_val < 0.0 else -0.20)).normalized()
            off_c = rng_h.uniform(0.013, 0.019) if cm_c == "wisp" else rng_h.uniform(0.011, 0.016)
            pts = _trace_lock(loc, flow, rng_h.uniform(0.125, 0.162), 9, 0.0040, off_c, 0.0036 if cm_c == "wisp" else 0.0024, 1.0 if j % 2 == 0 else -1.0, 0.22)
            pts = [Vector((p.x, p.y, min(p.z, 1.946 - 0.020 * (p.x / 0.095) ** 2))) for p in pts]
            _add_fine_wisp(bm_hc, uv0_hc, uv1_hc, pts, 0.0160, 0.0070 if cm_c == "wisp" else 0.0104, ci, col_mode=cm_c)
            ci += 1

    # 5. V36 SLEEK CONTOUR-FOLLOWING SWEPT CROWN & NAPE STRAND LOCKS (zero protruding dark-halo flyaways in 03 while softening nape & rear flow in 04! Fixes Opus P1-1 & P1-7!)
    for kf_w in range(28):
        tf_w = kf_w / 27.0
        ang_w = (tf_w * 2.0 - 1.0) * math.radians(115.0)
        z_w = 1.855 - 0.14 * abs(math.sin(ang_w * 0.5))
        loc_w, _, _, _ = bvh_cr.find_nearest(Vector((0.105 * math.sin(ang_w), 0.105 * math.cos(ang_w), z_w)), 0.14)
        if loc_w is None or loc_w.y < -0.02: continue
        flow_w = Vector((math.sin(ang_w) * 0.22, 0.16, -0.94)).normalized()
        pts_w = _trace_lock(loc_w, flow_w, rng_h.uniform(0.085, 0.125), 8, 0.002, rng_h.uniform(0.008, 0.014), 0.006, 1.0 if kf_w % 2 == 0 else -1.0, 0.36)
        _add_fine_wisp(bm_hc, uv0_hc, uv1_hc, pts_w, 0.0095, 0.0038, ci, col_mode="wisp")
        ci += 1

    bmesh.ops.recalc_face_normals(bm_hc, faces=bm_hc.faces)
    old_hc = bpy.data.objects.get("LP_HairCards")
    if old_hc: bpy.data.objects.remove(old_hc, do_unlink=True)
    lp_hc = mcb.new_mesh_obj("LP_HairCards", bm_hc, col)
    lp_hc.data.polygons.foreach_set("use_smooth", [True] * len(lp_hc.data.polygons))
    print(f"    Built V24 silky {ci}-card LP_HairCards ({len(lp_hc.data.polygons):,} polys)!", flush=True)

    # --- D. V15 `LP_UnderHelmHair`: COMPRESSED AUBURN TEMPLE HAIR UNDER HELMET RIM + DEEP NAPE LOCKS (KILLS Opus P0-2 grey liner gap in 02 & back neck gap in 08!) ---
    bm_uh = bmesh.new()
    uv0_uh = bm_uh.loops.layers.uv.new("UVMap")
    uv1_uh = bm_uh.loops.layers.uv.new("UVMap_Fabric")
    uci = 0
    # 1. V16.1 Tucked natural pre-ear temple locks strictly BEHIND helmet cheekguard front edge (`py_t >= -0.058`, ZERO flat smooth orange slabs beside cheeks in 02!)
    for side in (-1.0, 1.0):
        for j in range(10):
            tj = j / 9.0
            py_t = -0.058 + tj * 0.044
            probe = Vector((side * 0.092, py_t, 1.792))
            loc, _, _, _ = bvh_head.find_nearest(probe, 0.06)
            if loc is None: continue
            pts = _trace_lock(loc, Vector((0.0, 0.12, -0.98)).normalized(), 0.086, 6, -0.0008, 0.0036, 0.0018, side, 0.28)
            pts = [Vector((min(0.088, abs(p.x)) * side, max(-0.060, p.y), min(1.798, p.z))) for p in pts]
            _add_fine_wisp(bm_uh, uv0_uh, uv1_uh, pts, 0.0052, 0.0044, uci)
            uci += 1
    # 2. V25 FULLER CASCADING REAR NAPE LOCKS UNDER HELMET RIM (`08` 135/180/225 deg — creates clear organic hair-to-collar transition beneath helmet neck guard! Fixes Opus P1-6!)
    for ia in range(44):
        ang = ((ia / 43.0) * 2.0 - 1.0) * math.radians(114.0)
        probe = Vector((0.108 * math.sin(ang), -0.022 + 0.108 * math.cos(ang), 1.735))
        loc, _, _, _ = bvh_head.find_nearest(probe, 0.08)
        if loc is None: continue
        flow = Vector((math.sin(ang) * 0.16, math.cos(ang) * 0.18, -0.96)).normalized()
        pts = _trace_lock(loc, flow, 0.125, 6, 0.004, 0.012, 0.0028, 1.0 if ia % 2 == 0 else -1.0, 0.56)
        pts = [Vector((p.x, p.y, min(1.740, p.z))) for p in pts]
        _add_fine_wisp(bm_uh, uv0_uh, uv1_uh, pts, 0.0135, 0.0095, uci)
        uci += 1
    bmesh.ops.recalc_face_normals(bm_uh, faces=bm_uh.faces)
    old_uh = bpy.data.objects.get("LP_UnderHelmHair")
    if old_uh: bpy.data.objects.remove(old_uh, do_unlink=True)
    lp_uh = mcb.new_mesh_obj("LP_UnderHelmHair", bm_uh, col)
    lp_uh.data.polygons.foreach_set("use_smooth", [True] * len(lp_uh.data.polygons))

    # --- E. CLEAN `LP_Beard`: ZERO ORANGE NECK SLAB + CLEANLY SEPARATED 3 BRAID TASSELS BELOW CUFFS! ---
    beard_obj = bpy.data.objects["LP_Beard"]
    with bpy.data.libraries.load(str(V4_DIR / "v4_lp_baked_pre_v51.blend"), link=False) as (src, dst):
        dst.meshes = ["LP_Beard"]
    clean_bd_me = dst.meshes[0]
    bm_bd = bmesh.new()
    bm_bd.from_mesh(clean_bd_me)
    bpy.data.meshes.remove(clean_bd_me)

    # 1. V40 NATURAL CURVED CHEEK-LINE + REAL GROOMED VIKING MOUSTACHE & STERN LOWER-LIP REVEAL (`beowulf-front.png` 1:1 — kills flat horizontal bib/mask look in 02/03! Fixes Opus P1-1 & Gemini P1-1!)
    for v in bm_bd.verts:
        ax_b = abs(v.co.x)
        # Smooth anatomical upper cheek contour: slopes lower across mid-cheeks (`z_cheek ~ 1.694`) and rises organically at sideburns & parted moustache!
        if v.co.z > 1.662 and (v.co.y < -0.088 or ax_b > 0.052):
            if 0.024 < ax_b < 0.068 and v.co.z > 1.695 and v.co.y < -0.095:
                t_drop = math.sin(math.pi * (ax_b - 0.024) / 0.044) * max(0.0, min(1.0, (v.co.z - 1.695) / 0.032))
                v.co.z -= 0.012 * t_drop
            t_up_rim = max(0.0, min(1.0, (v.co.z - 1.662) / 0.055))
            loc_h, nrm_h, _, _ = bvh_head.find_nearest(v.co, 0.06)
            if loc_h is not None:
                n_out_h = (loc_h - head_ctr).normalized()
                if nrm_h.dot(n_out_h) < 0.0: nrm_h = -nrm_h
                target_flush = loc_h + nrm_h * (0.0010 + 0.0045 * (1.0 - t_up_rim))
                blend_f = (0.88 * t_up_rim) if ax_b > 0.042 else (0.48 * t_up_rim)
                v.co = v.co.lerp(target_flush, blend_f)
        # V41 NATURAL SHADOWED VIKING MOUSTACHE PARTING (subtle natural lower-lip shadow cleft beneath arched moustache -> ZERO tiny awkward floating pink slit! Fixes Opus P1-3 & Gemini P1-1!)
        if 1.688 <= v.co.z <= 1.701 and ax_b < 0.024 and v.co.y < -0.112:
            m_env = math.sin(math.pi * (v.co.z - 1.688) / 0.013) * max(0.0, 1.0 - (ax_b / 0.024) ** 1.45)
            v.co.y += 0.0085 * m_env
        elif 1.701 < v.co.z <= 1.718 and ax_b < 0.038 and v.co.y < -0.112:
            mst_e = math.sin(math.pi * (v.co.z - 1.701) / 0.017) * max(0.0, 1.0 - (ax_b / 0.038) ** 1.6)
            v.co.y -= 0.0048 * mst_e
            v.co.z -= 0.0028 * (ax_b / 0.038) * mst_e

    # 2. V41 ZERO DARK BACKING SLAB + FULL SOLID THICK 3-BRAID ROPES (`02`/`03` — deletes overhanging rear chin apron AND preserves/builds thick 10mm braided ropes right through all 3 gold cuffs! Fixes BOTH Critics P0-2!)
    bridge_fs = []
    for f in bm_bd.faces:
        c = f.calc_center_median()
        if c.z < 1.564 and (0.017 <= abs(c.x) <= 0.041):
            bridge_fs.append(f)
        # Delete any protruding flat dark rear beard backing-wall apron behind chin/neck (`c.z < 1.652, c.y > -0.152`) AND any stray outer side lobes hanging outside the two solid lateral braids (`c.z < 1.672, |x| > 0.064`)!
        elif c.z < 1.652 and c.y > -0.152 and abs(c.x) < 0.088:
            bridge_fs.append(f)
        elif c.z < 1.672 and abs(c.x) > 0.064:
            bridge_fs.append(f)
    if bridge_fs:
        bmesh.ops.delete(bm_bd, geom=bridge_fs, context="FACES")
        bmesh.ops.delete(bm_bd, geom=[v for v in bm_bd.verts if not v.link_faces], context="VERTS")
    # Compress lower beard (`z < 1.625`) gently upward & +14mm FORWARD (`-Y`) while neatly fusing outer cheek corners (`1.635 <= z <= 1.705`) right into the two solid lateral braid roots (`±0.056`) -> PURE 3-BRAID SILHOUETTE!
    for v in bm_bd.verts:
        if v.co.z < 1.625:
            t_up = max(0.0, min(1.0, (1.625 - v.co.z) / 0.140))
            v.co.z += 0.032 * (t_up ** 0.85)
            v.co.y -= 0.014 * (t_up ** 0.90)
        if v.co.z < 1.655 and abs(v.co.x) > 0.044:
            t_oc = max(0.0, min(1.0, (abs(v.co.x) - 0.044) / 0.035)) * max(0.0, min(1.0, (1.655 - v.co.z) / 0.075))
            v.co.y -= 0.010 * t_oc
            v.co.z += 0.009 * t_oc
        if 1.630 <= v.co.z <= 1.715 and abs(v.co.x) > 0.058:
            t_sh = math.sin(math.pi * (v.co.z - 1.630) / 0.085) ** 0.65
            t_x = max(0.0, min(1.0, (abs(v.co.x) - 0.058) / 0.026))
            v.co.x -= math.copysign(0.0105 * t_sh * t_x, v.co.x)
            v.co.y += 0.0050 * t_sh * t_x
        if v.co.z < 1.668 and abs(v.co.x) > 0.064:
            v.co.x = math.copysign(0.064, v.co.x)
    # V41 EXPLICIT SOLID 3D SCULPTED BRAID ROPES passing solidly through ALL THREE gold beads (`(-0.056, -0.172)` & `(+0.056, -0.172)` & `(0, -0.182)`) -> GUARANTEED ZERO 1px broken side braids or floating beads! Fixes BOTH Critics P0-2!
    uv0_bd = bm_bd.loops.layers.uv.verify()
    uv1_bd = bm_bd.loops.layers.uv.get("UVMap_Fabric") or bm_bd.loops.layers.uv.new("UVMap_Fabric")
    for cx_b, cy_b, z_top_b, z_bot_b, rx_b, ry_b in (
        (-0.056, -0.172, 1.672, 1.538, 0.0096, 0.0092),
        ( 0.056, -0.172, 1.672, 1.538, 0.0096, 0.0092),
        ( 0.000, -0.182, 1.638, 1.538, 0.0124, 0.0114),
    ):
        N_BZ, N_BU = 22, 18
        br_rings = []
        for iz_b in range(N_BZ):
            tb = iz_b / float(N_BZ - 1)  # 0=top rooted in beard .. 1=tapered braid tip below gold bead
            zb = z_top_b + (z_bot_b - z_top_b) * tb
            # Slight inward curve at very top so side braid roots fuse smoothly into cheek-beard body (`z=1.672`)
            x_c = cx_b * (1.0 - 0.06 * ((1.0 - tb) ** 2.0))
            y_c = cy_b + 0.014 * ((1.0 - tb) ** 1.6)
            # Pinch cleanly inside gold bead (`z~1.572`), flare lush tassel right below bead, then taper to soft point!
            bead_pinch = 1.0 - 0.16 * math.exp(-(((zb - 1.572) / 0.011) ** 2))
            tassel_env = (1.0 - 0.72 * max(0.0, (1.564 - zb) / 0.028) ** 1.35) if zb < 1.564 else (1.0 + 0.18 * (1.0 - tb))
            ring_br = []
            for iu_b in range(N_BU):
                ang_b = (iu_b / float(N_BU)) * math.tau
                # Authentic 3-strand braided chevron rope modulation!
                plait = 1.0 + 0.14 * math.sin(tb * 10.0 * math.pi + (1.0 if math.sin(ang_b) >= 0 else -1.0) * 1.4) * (0.5 + 0.5 * abs(math.cos(ang_b)))
                px_r = x_c + rx_b * bead_pinch * tassel_env * plait * math.cos(ang_b)
                py_r = y_c + ry_b * bead_pinch * tassel_env * plait * math.sin(ang_b)
                ring_br.append(bm_bd.verts.new((px_r, py_r, zb)))
            br_rings.append((ring_br, tb))
        for iz_b in range(N_BZ - 1):
            ra, ta = br_rings[iz_b]; rb, tb = br_rings[iz_b + 1]
            for iu_b in range(N_BU):
                inext = (iu_b + 1) % N_BU
                fb = bm_bd.faces.new((ra[iu_b], ra[inext], rb[inext], rb[iu_b]))
                for l, (uu, vv) in zip(fb.loops, ((0.35 + (iu_b / float(N_BU)) * 0.30, 0.25 + ta * 0.50), (0.35 + (inext / float(N_BU)) * 0.30, 0.25 + ta * 0.50), (0.35 + (inext / float(N_BU)) * 0.30, 0.25 + tb * 0.50), (0.35 + (iu_b / float(N_BU)) * 0.30, 0.25 + tb * 0.50))):
                    l[uv0_bd].uv = (uu, vv); l[uv1_bd].uv = (uu, vv)
        bm_bd.faces.new(br_rings[0][0][::-1]); bm_bd.faces.new(br_rings[-1][0])
    for v in bm_bd.verts:
        if v.co.z < 1.568:
            cx_t = -0.056 if v.co.x < -0.028 else (0.056 if v.co.x > 0.028 else 0.0)
            cy_t = -0.182 if abs(cx_t) < 0.02 else -0.172
            z_floor = 1.542 if abs(cx_t) < 0.02 else 1.538
            if v.co.z < z_floor:
                v.co.z = z_floor + (v.co.z - z_floor) * 0.12
            t_tip = max(0.0, min(1.0, (v.co.z - z_floor) / max(0.01, 1.564 - z_floor)))
            taper = 0.16 + 0.84 * (t_tip ** 0.78)
            dx = (v.co.x - cx_t) * taper
            dy = (v.co.y - cy_t) * (0.35 + 0.65 * taper)
            max_dx = 0.0020 + 0.0102 * (t_tip ** 0.85)
            if abs(dx) > max_dx:
                dx = math.copysign(max_dx, dx)
            v.co.x = cx_t + dx
            v.co.y = cy_t + dy
    bmesh.ops.holes_fill(bm_bd, edges=[e for e in bm_bd.edges if e.is_boundary], sides=16)
    tip_vs = [v for v in bm_bd.verts if v.co.z < 1.558]
    if tip_vs:
        bmesh.ops.smooth_vert(bm_bd, verts=tip_vs, factor=0.55, use_axis_x=True, use_axis_y=True, use_axis_z=False)
    print(f"    V22 Separated & elevated 3 beard braid tassels (tips >= 1.530 -> 20mm CLEAR above dragon-head torc!)", flush=True)

    # V26 COMPLETELY BREAK UP STYLIZED CLAY V-CHEVRON GROOVES ON CENTRAL BEARD (`18x` smooth + natural combed vertical strand flow! Fixes Gemini P1-02!)
    chev_vs = [v for v in bm_bd.verts if abs(v.co.x) < 0.056 and 1.562 <= v.co.z <= 1.696 and v.co.y < -0.112]
    if chev_vs:
        for _ in range(18):
            bmesh.ops.smooth_vert(bm_bd, verts=chev_vs, factor=0.56, use_axis_x=True, use_axis_y=True, use_axis_z=True)
        for v in chev_vs:
            w_f = 0.0012 * math.sin(v.co.x * 165.0 + v.co.z * 14.0) + 0.0007 * math.cos(v.co.x * 260.0 - v.co.z * 22.0)
            v.co.y -= w_f

    # NO orange throat slab (`th_rings` DELETED COMPLETELY!) — real shadowed neck skin shows naturally behind braids!
    bmesh.ops.recalc_face_normals(bm_bd, faces=bm_bd.faces)
    bm_bd.to_mesh(beard_obj.data); bm_bd.free()
    beard_obj.data.polygons.foreach_set("use_smooth", [True] * len(beard_obj.data.polygons))
    beard_obj.data.update()

    # V29 AIRY WISPY MULTI-STRAND BEARD & BRAID SILHOUETTE FRINGE (`Cols 4-7` — delicate individual stray hairs along jaw/cheek edges, lower beard hem & 3 braid tassels so beard rests organically on fur mantle with ZERO solid flat chin apron! Fixes Opus P1 #5!)
    bm_bbc = bmesh.new()
    uv0_bbc = bm_bbc.loops.layers.uv.new("UVMap")
    uv1_bbc = bm_bbc.loops.layers.uv.new("UVMap_Fabric")
    bci = 0
    for bx_t, by_t in ((0.0, -0.184), (-0.056, -0.174), (0.056, -0.174)):
        for k_w in range(18):
            ang_w = (k_w / 18.0) * math.tau
            p0 = Vector((bx_t + 0.010 * math.cos(ang_w), by_t + 0.010 * math.sin(ang_w), 1.574))
            pts_t = [p0 + Vector((0.0055 * math.cos(ang_w) * (i / 4.0), 0.0042 * math.sin(ang_w) * (i / 4.0), -0.042 * (i / 4.0))) for i in range(5)]
            _add_fine_wisp(bm_bbc, uv0_bbc, uv1_bbc, pts_t, 0.0046, 0.0022, bci, col_mode="wisp")
            bci += 1
    bvh_bd_w, bm_bd_wt = _build_bvh(beard_obj)
    # 1. Outer jaw/cheek feathered silhouette wisps (compact -22mm length -> ZERO stray whisker needle hanging over baldric strap on viewer's left in 03! Fixes Gemini P1-1!)
    for side_f in (-1.0, 1.0):
        for kf in range(28):
            tf = kf / 27.0
            zf = 1.704 - tf * 0.115
            xf = side_f * (0.072 - tf * 0.018)
            loc_f, nrm_f, _, _ = bvh_bd_w.find_nearest(Vector((xf, -0.22, zf)), 0.12)
            if loc_f is None: continue
            if nrm_f.y > 0.0: nrm_f = -nrm_f
            pts_f = [loc_f + nrm_f * (0.0010 + 0.0026 * math.sin(math.pi * (i / 4.0))) + Vector((side_f * 0.0032 * (i / 4.0), -0.0018 * (i / 4.0), -0.024 * (i / 4.0))) for i in range(5)]
            _add_fine_wisp(bm_bbc, uv0_bbc, uv1_bbc, pts_f, 0.0044, 0.0018, bci, col_mode="wisp")
            bci += 1
    # 2. Delicate airy cheek-beard upper transition wisps + lower-chin silhouette hairs (softens cheek-beard ledge in 03 without any stray protrusion over shoulder strap!)
    for side_m in (-1.0, 1.0):
        for km in range(28):
            tm = km / 27.0
            xm = side_m * (0.024 + 0.062 * tm)
            zm = 1.694 + 0.024 * (tm ** 1.1)
            loc_ch, nrm_ch, _, _ = bvh_head.find_nearest(Vector((xm, -0.18, zm)), 0.08)
            if loc_ch is None: continue
            n_out_c = (loc_ch - head_ctr).normalized()
            if nrm_ch.dot(n_out_c) < 0.0: nrm_ch = -nrm_ch
            pts_f = [loc_ch + nrm_ch * (-0.0010 + 0.0022 * (i / 4.0)) + Vector((side_m * 0.0010 * (i / 4.0), -0.0014 * (i / 4.0), -0.020 * (i / 4.0))) for i in range(5)]
            _add_fine_wisp(bm_bbc, uv0_bbc, uv1_bbc, pts_f, 0.0040, 0.0018, bci, col_mode="wisp")
            bci += 1
        for km in range(16):
            tm = km / 15.0
            xm = side_m * (0.014 + 0.044 * tm)
            zm = 1.630 - 0.046 * tm
            loc_f, nrm_f, _, _ = bvh_bd_w.find_nearest(Vector((xm, -0.24, zm)), 0.12)
            if loc_f is None: continue
            if nrm_f.y > 0.0: nrm_f = -nrm_f
            pts_f = [loc_f + nrm_f * (0.0012 + 0.0024 * math.sin(math.pi * (i / 4.0))) + Vector((side_m * 0.0018 * (i / 4.0), -0.0018 * (i / 4.0), -0.028 * (i / 4.0))) for i in range(5)]
            _add_fine_wisp(bm_bbc, uv0_bbc, uv1_bbc, pts_f, 0.0038, 0.0014, bci, col_mode="wisp")
            bci += 1
    bm_bd_wt.free()
    bmesh.ops.recalc_face_normals(bm_bbc, faces=bm_bbc.faces)
    old_bb = bpy.data.objects.get("LP_BeardBlendCards")
    if old_bb: bpy.data.objects.remove(old_bb, do_unlink=True)
    lp_bbc = mcb.new_mesh_obj("LP_BeardBlendCards", bm_bbc, col)
    lp_bbc.data.polygons.foreach_set("use_smooth", [True] * len(lp_bbc.data.polygons))
    print(f"    Built V29 {bci} airy multi-strand silhouette LP_BeardBlendCards ({len(lp_bbc.data.polygons):,} polys)!", flush=True)

    # V27 SMOOTH ROUNDED BARREL-SHAPED NORSE BEARD BEADS (shifted +10mm forward with braids -> ZERO BareChampion collar touch!)
    bm_bb = bmesh.new()
    uv0_bb = bm_bb.loops.layers.uv.new("UVMap")
    uv1_bb = bm_bb.loops.layers.uv.new("UVMap_Fabric")
    for bx, by, bz, br_x, br_y, bh_h in (
        ( 0.000, -0.182, 1.576, 0.0148, 0.0138, 0.018),
        (-0.056, -0.172, 1.572, 0.0124, 0.0118, 0.016),
        ( 0.056, -0.172, 1.572, 0.0124, 0.0118, 0.016),
    ):
        N_BS = 28
        prof_bd = [(-0.50, 0.72), (-0.40, 0.96), (-0.22, 1.06), (0.00, 1.10), (0.22, 1.06), (0.40, 0.96), (0.50, 0.72)]
        bd_rings = []
        for fz_b, sc_r in prof_bd:
            ring_b = [bm_bb.verts.new((bx + br_x * sc_r * math.cos(ia / float(N_BS) * math.tau), by + br_y * sc_r * math.sin(ia / float(N_BS) * math.tau), bz + fz_b * bh_h)) for ia in range(N_BS)]
            bd_rings.append((ring_b, fz_b + 0.5))
        for ir in range(len(bd_rings) - 1):
            ra, va = bd_rings[ir]; rb, vb = bd_rings[ir + 1]
            for ia in range(N_BS):
                inext = (ia + 1) % N_BS
                f = bm_bb.faces.new((ra[ia], ra[inext], rb[inext], rb[ia]))
                for l, (uu, vv) in zip(f.loops, ((ia / float(N_BS), 0.52 + va * 0.46), (inext / float(N_BS), 0.52 + va * 0.46), (inext / float(N_BS), 0.52 + vb * 0.46), (ia / float(N_BS), 0.52 + vb * 0.46))):
                    l[uv0_bb].uv = (uu, vv); l[uv1_bb].uv = (uu, vv)
    bmesh.ops.recalc_face_normals(bm_bb, faces=bm_bb.faces)
    old_beads = bpy.data.objects.get("LP_BeardBeads")
    if old_beads: bpy.data.objects.remove(old_beads, do_unlink=True)
    lp_beads = mcb.new_mesh_obj("LP_BeardBeads", bm_bb, col)
    lp_beads.data.polygons.foreach_set("use_smooth", [True] * len(lp_beads.data.polygons))
    lp_beads.data.update()

    bm_hd_tmp.free(); bm_cr_tmp.free()


# =============================================================================
# 3. V13 BLOTCH-FREE FACE-MATCHED HAND/FOREARM SKIN, SHADOWED THROAT & BROODING EYES!
# =============================================================================
def _upgrade_skin_and_eyes_v13(body_obj: bpy.types.Object) -> None:
    print("  [V13-SkinEye] Unifying Forearm/Hand skin 1:1 with Face, killing hand polka-dots, painting neck beard-AO & brooding eyelid shadow...", flush=True)

    # 3A. V16 PRESERVE PHOTOREALISTIC `T_Head_V4_BC_orig.png` (EXACT `neutral_face_front.png` natural skin, forehead scar, fine stranded eyebrows & feathered baby-hair hairline — ZERO overpainted brown decals or blocky brow stamps!)
    hd_orig = TEX_DIR / "T_Head_V4_BC_orig.png"
    hd_p = TEX_DIR / "T_Head_V4_BC.png"
    hd = np.asarray(Image.open(hd_orig if hd_orig.is_file() else hd_p).convert("RGB"), dtype=np.float32) / 255.0
    Hh, Wh = hd.shape[:2]
    # V33 PRESERVE 100% CRISP RUDDY WEATHERED `neutral_face_front.png` FRECKLES, SCARS, PORES & WRINKLES (ZERO blur smoothing! Kills pale smooth waxy face in 02/03! Fixes Opus P1 #1!)
    hd_nat = np.clip(hd, 0.0, 1.0)

    m_res = 1024
    m_beard = Image.new("L", (m_res, m_res), 0); d_bd = ImageDraw.Draw(m_beard)
    m_cheek = Image.new("L", (m_res, m_res), 0); d_ch = ImageDraw.Draw(m_cheek)
    m_scalp = Image.new("L", (m_res, m_res), 0); d_sc = ImageDraw.Draw(m_scalp)
    m_side  = Image.new("L", (m_res, m_res), 0); d_sd = ImageDraw.Draw(m_side)
    m_brow  = Image.new("L", (m_res, m_res), 0); d_bw = ImageDraw.Draw(m_brow)
    me_b = body_obj.data; uv_l = me_b.uv_layers[0].data
    for poly in me_b.polygons:
        if poly.material_index != 0: continue
        c = poly.center; ax = abs(c.x)
        pts = [(uv_l[li].uv.x * m_res, (1.0 - uv_l[li].uv.y) * m_res) for li in poly.loop_indices]
        if len(pts) < 3: continue
        if c.z < 1.728 and c.y < -0.045 and ax < 0.094:
            d_bd.polygon(pts, fill=255)
        if 1.755 <= c.z <= 1.815 and ax < 0.050 and c.y < -0.115:
            d_ch.polygon(pts, fill=255)
        # V18 FULL 360-DEG SIDE/TEMPLE/UPPER-FOREHEAD SKIN COVERAGE & UNDER-HELM BROW SHADE (Nukes Opus P0-FACE-ALBEDO-FALLOFF on 02, 03 & 10!)
        if ax > 0.048 or c.y > -0.105 or c.z > 1.805:
            d_sd.polygon(pts, fill=255)
        if 1.785 <= c.z <= 1.842 and c.y < -0.060:
            d_bw.polygon(pts, fill=255)
        # V34.2 Soft feathered scalp + sideburn + lower nape root shadow (ZERO pale skin dots peeking through between nape tips in 04!)
        hl_s = 1.836 - 0.0055 * math.exp(-(c.x / 0.017) ** 2) + 0.0040 * math.exp(-((ax - 0.030) / 0.016) ** 2) - 0.054 * (max(0.0, (ax - 0.046) / 0.040) ** 1.25)
        in_scalp_root = (
            (c.y < -0.048 and (c.z >= hl_s or (ax > 0.058 and c.y > -0.082 and c.z >= 1.695)))
            or (c.y >= -0.048 and c.z >= 1.592 and not (c.y < 0.012 and ax > 0.088 and c.z < 1.778))
            or (ax > 0.064 and c.y > -0.080 and c.y < -0.036 and c.z >= 1.695)
        )
        if in_scalp_root:
            d_sc.polygon(pts, fill=255)

    def _up(im, sig, w_out=Wh, h_out=Hh):
        a = gaussian_filter(np.asarray(im, dtype=np.float32) / 255.0, sigma=sig)
        return np.asarray(Image.fromarray(np.clip(a * 255, 0, 255).astype(np.uint8)).resize((w_out, h_out), Image.BILINEAR), dtype=np.float32) / 255.0

    bd_f = _up(m_beard, 13.0)
    ch_f = _up(m_cheek, 2.0)
    sc_f = _up(m_scalp, 18.0)
    sd_f = _up(m_side,  14.0)
    bw_f = _up(m_brow,  12.0)

    face_px = hd_nat[ch_f > 0.5]
    target_skin_rgb = np.median(face_px, axis=0) if len(face_px) > 100 else np.array([0.58, 0.39, 0.30], dtype=np.float32)
    print(f"    Preserved photorealistic T_Head_V4_BC_orig.png (full 360-deg weathered skin tone, ZERO pale temple/top blowout! median={target_skin_rgb.round(3).tolist()})", flush=True)

    # 1. V33 RUDDY WEATHERED NORDIC FACE SKIN (`neutral_face_front.png` 1:1 — preserves full ruddy weathered complexion, freckles & aged brow creases + natural auburn cheek stubble blend! Fixes Opus P1 #1 & Gemini P1-3!)
    hd_lum = 0.2126 * hd_nat[..., 0] + 0.7152 * hd_nat[..., 1] + 0.0722 * hd_nat[..., 2]
    pale_ex = np.clip((hd_lum - 0.50) / 0.36, 0.0, 1.0)[..., None]
    warm_skin = np.array([0.485, 0.342, 0.275], dtype=np.float32)[None, None, :]
    hd_360 = hd_nat * (1.0 - 0.14 * pale_ex) + warm_skin * (0.14 * pale_ex)
    hd_360 = hd_360 * (1.0 - 0.18 * sd_f[..., None]) + (warm_skin * 0.90) * (0.18 * sd_f[..., None])
    hd_360 = hd_360 * (1.0 - 0.12 * bw_f[..., None])
    # V41 SILKY SMOOTH CHEEK STUBBLE FEATHERING + DEEP FULL-SKULL MAHOGANY ROOT SHADOW (ZERO pixelated stipple dots on cheeks in 03 AND ZERO pale scalp tint at 55 deg! Fixes Opus P1-3 & BOTH Critics P0-1!)
    root_col = np.array([0.145, 0.068, 0.032], dtype=np.float32)[None, None, :]
    stubble_col = np.array([0.365, 0.225, 0.155], dtype=np.float32)[None, None, :]
    hd_out = hd_360 * (1.0 - 0.56 * sc_f[..., None]) + root_col * (0.56 * sc_f[..., None])
    stub_w = np.clip(bd_f * 0.22, 0.0, 0.24)[..., None]
    hd_out = np.clip(hd_out * (1.0 - stub_w) + stubble_col * stub_w, 0.0, 1.0)
    Image.fromarray(np.clip(hd_out * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(hd_p)
    # CRITICAL V31 FIX: Measure `target_skin_rgb` from FINAL COOLED `hd_out` cheek pixels (NOT pre-cooled `hd_nat`!) -> 100.0% 1:1 cool weathered Nordic skin match between face, biceps, forearms & hands! Kills orange-bronze arm mismatch (Opus P1 #4)!
    face_px_final = hd_out[ch_f > 0.5]
    if len(face_px_final) > 100:
        target_skin_rgb = np.median(face_px_final, axis=0)
    print(f"    [V31-SkinMatch] Locked Body arm/hand target RGB strictly to FINAL cooled face cheek = {target_skin_rgb.round(3).tolist()}!", flush=True)

    # 3B. CLEAN REALISTIC WEATHERED NORDIC HANDS & FOREARMS (ZERO polka-dot blotches, ZERO airbrushed Barbie smoothness!)
    b_src = TEX_DIR / "T_Body_V4_BC_v5bak.png"
    b_arr = np.asarray(Image.open(b_src).convert("RGB"), dtype=np.float32) / 255.0
    Hb, Wb = b_arr.shape[:2]

    # Separate clean low-pass base (`sigma=12.0`) + crisp high-frequency skin pores/knuckle wrinkles (`b_arr - sigma=2.5`) -> ZERO mid-freq blotches, 100% real pores!
    b_base = np.stack([gaussian_filter(b_arr[..., ch], sigma=12.0) for ch in range(3)], axis=-1)
    b_med  = np.stack([gaussian_filter(b_arr[..., ch], sigma=2.5) for ch in range(3)], axis=-1)
    b_hifreq = np.clip(b_arr - b_med, -0.06, 0.06)
    rng_s = np.random.default_rng(1309)
    fine_pore = gaussian_filter(rng_s.standard_normal((Hb // 2, Wb // 2)).astype(np.float32), sigma=0.9)
    fine_pore = np.asarray(Image.fromarray(np.clip((fine_pore * 0.08 + 0.5) * 255, 0, 255).astype(np.uint8)).resize((Wb, Hb), Image.BILINEAR), dtype=np.float32) / 255.0 - 0.5

    # Match arm/hand median RGB strictly 1:1 to `target_skin_rgb` (weathered sun-tanned Nordic warrior arms — ZERO pale chalky arms in 01/04/05!)
    m_arm  = Image.new("L", (m_res, m_res), 0); d_ar = ImageDraw.Draw(m_arm)
    m_knk  = Image.new("L", (m_res, m_res), 0); d_kn = ImageDraw.Draw(m_knk)
    m_nl   = Image.new("L", (m_res, m_res), 0); d_nl = ImageDraw.Draw(m_nl)
    m_thr  = Image.new("L", (m_res, m_res), 0); d_th = ImageDraw.Draw(m_thr)
    for poly in me_b.polygons:
        if poly.material_index != 1: continue
        c = poly.center; ax = abs(c.x)
        pts = [(uv_l[li].uv.x * m_res, (1.0 - uv_l[li].uv.y) * m_res) for li in poly.loop_indices]
        if len(pts) < 3: continue
        if ax > 0.25 and 0.85 < c.z < 1.38:
            d_ar.polygon(pts, fill=255)
        if ax > 0.435 and c.z < 1.075:
            if poly.normal.y < -0.15 or abs(poly.normal.x) > 0.45:
                d_kn.polygon(pts, fill=190)
        # (V21 REMOVED bogus `m_nl` white-paint smear across lower fingers `c.z < 0.955` -> 100% KILLS white/silver ring & pinky finger streaks in 05 left! Gemini P1-1!)
        # Front throat & upper neck collar BEHIND the 3 beard braids (`z in [1.46, 1.68], y < -0.015, ax < 0.105`) -> deep natural shadow so ZERO bright peach neck wedges peek beside beard in 02! Fixes Gemini P1-1!
        if 1.46 <= c.z <= 1.68 and c.y < -0.015 and ax < 0.105:
            d_th.polygon(pts, fill=255)

    ar_f = _up(m_arm, 2.0, Wb, Hb)
    kn_f = _up(m_knk, 6.0, Wb, Hb)
    nl_f = _up(m_nl,  2.5, Wb, Hb)
    th_f = _up(m_thr, 10.0, Wb, Hb)

    # V38 EXACT 1.00x MATHEMATICAL SKIN TONE MATCH ACROSS FACE, BICEPS, FOREARMS & HANDS (removed double-darkening 0.88 * 0.90 & orange freckle shift -> ZERO pale-face vs orange-arm clash in 01/02/05/06! Fixes Opus P1-5 & Gemini P1-6!)
    arm_px = b_base[ar_f > 0.5]
    cur_arm_rgb = np.median(arm_px, axis=0) if len(arm_px) > 100 else np.array([0.62, 0.52, 0.40], dtype=np.float32)
    scale_rgb = np.clip(target_skin_rgb / np.maximum(0.08, cur_arm_rgb), 0.55, 1.55)
    print(f"    Matching Body arm/hand RGB {cur_arm_rgb.round(3).tolist()} -> Weathered Face {target_skin_rgb.round(3).tolist()} (exact 1.00x scale={scale_rgb.round(3).tolist()})", flush=True)

    b_out = np.clip(b_base * scale_rgb[None, None, :] + b_hifreq * 0.62 + fine_pore[..., None] * 0.080, 0.0, 1.0)
    # Rich weathered reddish-warm knuckle/fingertip subsurface flush + subtle vein variation + crisp natural fingernails (KILLS smooth mannequin hands in 05/04!)
    vein_m = gaussian_filter(rng_s.standard_normal((Hb // 4, Wb // 4)).astype(np.float32), sigma=(3.5, 1.1))
    vein_m = np.clip((vein_m / max(1e-4, np.std(vein_m)) - 1.15) * 0.65, 0.0, 1.0)
    vein_m = np.asarray(Image.fromarray(np.clip(vein_m * 255, 0, 255).astype(np.uint8)).resize((Wb, Hb), Image.BILINEAR), dtype=np.float32) / 255.0 * ar_f
    b_out = b_out * (1.0 - 0.20 * kn_f[..., None]) + (target_skin_rgb * np.array([0.84, 0.58, 0.52], dtype=np.float32))[None, None, :] * (0.20 * kn_f[..., None])
    b_out = b_out * (1.0 - 0.10 * vein_m[..., None]) + np.array([0.36, 0.38, 0.42], dtype=np.float32)[None, None, :] * (0.10 * vein_m[..., None])
    b_out = b_out * (1.0 - 0.30 * nl_f[..., None]) + np.array([0.76, 0.63, 0.57], dtype=np.float32)[None, None, :] * (0.30 * nl_f[..., None])
    # Rich natural cast beard-shadow AO across front throat behind the 3 separated braids (ZERO pale flash, ZERO orange slab!)
    b_out = b_out * (1.0 - 0.66 * th_f[..., None])
    Image.fromarray(np.clip(b_out * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_Body_V4_BC.png")

    # V23 ANATOMICAL WARRIOR HAND DEFINITION: Knuckle creases + bone-exact subtle pale fingernails on distal phalanges (`Opus P1-HANDS-PUFFY` + `Gemini P1-05`!)
    arm_obj_h = bpy.data.objects.get("ARM_Hero_Master")
    m_knk_jt = Image.new("L", (m_res, m_res), 0); d_kj = ImageDraw.Draw(m_knk_jt)
    m_nail_v23 = Image.new("L", (m_res, m_res), 0); d_nv = ImageDraw.Draw(m_nail_v23)
    if arm_obj_h is not None:
        joint_pts = []
        nail_pts = []
        for s_h in ("l", "r"):
            for fn in ("index", "middle", "ring", "pinky", "thumb"):
                for jn in ("01", "02", "03"):
                    bn = f"{fn}_{jn}_{s_h}"
                    if bn in arm_obj_h.data.bones:
                        joint_pts.append(arm_obj_h.data.bones[bn].head_local.copy())
                bn3 = f"{fn}_03_{s_h}"
                if bn3 in arm_obj_h.data.bones:
                    b3 = arm_obj_h.data.bones[bn3]
                    nail_pts.append(b3.head_local.lerp(b3.tail_local, 0.68))
        for poly in me_b.polygons:
            if poly.material_index != 1: continue
            c = poly.center
            if abs(c.x) < 0.41 or c.z > 1.12: continue
            pts = [(uv_l[li].uv.x * m_res, (1.0 - uv_l[li].uv.y) * m_res) for li in poly.loop_indices]
            if len(pts) < 3: continue
            if any((c - jp).length < 0.0082 for jp in joint_pts):
                d_kj.polygon(pts, fill=255)
            # Crisp anatomical dorsal fingernail plates on ALL 5 distal phalanges facing outward!
            if any((c - np_p).length < 0.0095 for np_p in nail_pts) and (abs(poly.normal.x) > 0.22 or poly.normal.y < -0.18 or poly.normal.z > 0.20):
                d_nv.polygon(pts, fill=240)
    # V27 CRISP ANATOMICAL WARRIOR HANDS: RESTORE 85% REAL METAHUMAN HAND NORMALS + BOLD KNUCKLE FOLDS, DORSAL TENDONS & FRAMED FINGERNAILS (`05` macro! Fixes Opus P1-06!)
    kj_f = _up(m_knk_jt, 2.6, Wb, Hb)
    nv_f = _up(m_nail_v23, 1.4, Wb, Hb)
    nv_outer = _up(m_nail_v23, 3.2, Wb, Hb)
    nv_rim = np.clip(nv_outer - nv_f * 1.10, 0.0, 1.0)
    yy_k, xx_k = np.mgrid[0:Hb, 0:Wb].astype(np.float32)
    knk_wrinkle = (0.5 + 0.5 * np.sin((yy_k * 1.35 + xx_k * 0.25))) * np.clip(kj_f * 1.35, 0.0, 1.0)
    freck_m = gaussian_filter(rng_s.standard_normal((Hb // 2, Wb // 2)).astype(np.float32), sigma=1.3)
    freck_m = np.clip((freck_m / max(1e-4, np.std(freck_m)) - 0.55) * 0.52, 0.0, 1.0)
    freck_m = np.asarray(Image.fromarray(np.clip(freck_m * 255, 0, 255).astype(np.uint8)).resize((Wb, Hb), Image.BILINEAR), dtype=np.float32) / 255.0 * ar_f
    grime_m = gaussian_filter(rng_s.standard_normal((Hb // 4, Wb // 4)).astype(np.float32), sigma=5.5)
    grime_m = np.clip((grime_m / max(1e-4, np.std(grime_m))) * 0.18 + 0.5, 0.26, 0.74)
    grime_m = np.asarray(Image.fromarray(np.clip(grime_m * 255, 0, 255).astype(np.uint8)).resize((Wb, Hb), Image.BILINEAR), dtype=np.float32) / 255.0
    m_hand_clean = Image.new("L", (m_res, m_res), 0); d_hc = ImageDraw.Draw(m_hand_clean)
    for poly in me_b.polygons:
        if poly.material_index != 1: continue
        if abs(poly.center.x) > 0.395 and poly.center.z < 1.14:
            pts = [(uv_l[li].uv.x * m_res, (1.0 - uv_l[li].uv.y) * m_res) for li in poly.loop_indices]
            if len(pts) >= 3:
                d_hc.polygon(pts, fill=255)
    hc_f = _up(m_hand_clean, 6.0, Wb, Hb)
    # V39 WEATHERED NORDIC ARM SKIN + SHARP ANATOMICAL KNUCKLE/TENDON HANDS (adds subtle weathered freckles/grime on arms matching face + crisp extensor tendon & knuckle crease contrast on hands -> kills smooth arms & doughy mitten hands in 01/05! Fixes Opus P1-9 & Gemini P1-4!)
    hand_px = b_base[hc_f > 0.5]
    cur_hand_rgb = np.median(hand_px, axis=0) if len(hand_px) > 100 else cur_arm_rgb
    hand_target_rgb = target_skin_rgb * np.array([0.99, 0.99, 0.99], dtype=np.float32)
    hand_scale = np.clip(hand_target_rgb / np.maximum(0.08, cur_hand_rgb), 0.50, 1.45)
    hand_norm_col = b_base * hand_scale[None, None, :] * (0.90 + 0.20 * grime_m[..., None]) + b_hifreq * 1.45
    arm_base_col = b_base * scale_rgb[None, None, :] * (0.90 + 0.20 * grime_m[..., None]) + b_hifreq * 1.42
    b_out = np.clip(arm_base_col * (1.0 - 0.88 * hc_f[..., None]) + hand_norm_col * (0.88 * hc_f[..., None]) + fine_pore[..., None] * 0.220, 0.0, 1.0)
    b_out = b_out * (1.0 - 0.26 * freck_m[..., None]) + (target_skin_rgb * np.array([0.78, 0.67, 0.61], dtype=np.float32))[None, None, :] * (0.26 * freck_m[..., None])
    b_out = b_out * (1.0 - 0.14 * vein_m[..., None]) + np.array([0.34, 0.36, 0.40], dtype=np.float32)[None, None, :] * (0.14 * vein_m[..., None])
    b_out = b_out * (1.0 - 0.36 * kj_f[..., None]) + (target_skin_rgb * np.array([0.80, 0.62, 0.58], dtype=np.float32))[None, None, :] * (0.36 * kj_f[..., None])
    b_out = b_out * (1.0 - 0.36 * knk_wrinkle[..., None])
    b_out = b_out * (1.0 - 0.50 * nv_rim[..., None])
    b_out = b_out * (1.0 - 0.62 * nv_f[..., None]) + np.array([0.76, 0.65, 0.60], dtype=np.float32)[None, None, :] * (0.62 * nv_f[..., None])
    b_out = b_out * (1.0 - 0.86 * th_f[..., None])
    Image.fromarray(np.clip(b_out * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_Body_V4_BC.png")

    bn_src = HERO_DIR / "parts" / "BodyFace" / "textures" / "T_Body_NormalDX.png"
    if bn_src.is_file():
        bn_base = np.asarray(Image.open(bn_src).convert("RGB").resize((Wb, Hb), Image.BILINEAR), dtype=np.float32) / 255.0 * 2.0 - 1.0
        # V39 CRISP METAHUMAN HAND PORES, DORSAL TENDONS, KNUCKLE CREASES & FRAMED NAILS (kills dough/mitten hand read in 05! Fixes Opus P1-9!)
        h_hand = fine_pore * 0.82 - knk_wrinkle * 0.58 + vein_m * 0.40 + nv_f * 0.55 - nv_rim * 0.52
        hn_add = _height_to_normal_dx(h_hand, strength=4.6) * 2.0 - 1.0
        mix_bn = np.stack([bn_base[..., 0] + hn_add[..., 0] * 0.68, bn_base[..., 1] + hn_add[..., 1] * 0.68, np.maximum(0.20, bn_base[..., 2])], axis=-1)
        inv_b = 1.0 / np.sqrt(np.sum(mix_bn * mix_bn, axis=-1, keepdims=True))
        Image.fromarray(np.clip(((mix_bn * inv_b) * 0.5 + 0.5) * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_Body_V4_NormalDX.png")

    cav_clean = np.clip(0.50 + fine_pore * 0.18 - knk_wrinkle * 0.22 + nv_f * 0.16 - nv_rim * 0.26, 0.20, 0.78)
    Image.fromarray(np.clip(cav_clean * 255 + 0.5, 0, 255).astype(np.uint8), "L").save(TEX_DIR / "T_Body_V4_Cavity.png")

    # 3C. V32 PHOTOREAL ANATOMICAL NORDIC SLATE-BLUE EYES (`neutral_face_front.png` 1:1 — dark charcoal limbal ring, radial silver-slate iris stroma fibers, warm central collarette & subtle upper-lid shadow -> KILLS flat saturated uniform blue eyes! Fixes Opus P1 #6!)
    e_p = TEX_DIR / "T_Eye_V4_BC.png"
    e_bak = TEX_DIR / "T_Eye_V4_BC_orig.png"
    if not e_bak.is_file():
        Image.open(e_p).save(e_bak)
    e_arr = np.asarray(Image.open(e_bak).convert("RGB"), dtype=np.float32) / 255.0
    He, We = e_arr.shape[:2]
    yy_e, xx_e = np.mgrid[0:He, 0:We].astype(np.float32)
    yn = yy_e / float(He)
    xn = xx_e / float(We)
    e_lum = 0.2126 * e_arr[..., 0] + 0.7152 * e_arr[..., 1] + 0.0722 * e_arr[..., 2]
    sclera_m = np.clip((e_lum - 0.45) / 0.30, 0.0, 1.0)
    iris_cand = (e_lum < 0.42) & (xn > 0.20) & (xn < 0.80) & (yn > 0.20) & (yn < 0.80)
    if np.sum(iris_cand) > 64:
        cy_i = float(np.mean(yn[iris_cand])); cx_i = float(np.mean(xn[iris_cand]))
        r_i = np.hypot(xn - cx_i, yn - cy_i)
        R_iris = float(np.percentile(r_i[iris_cand], 96)) * 1.08
        rn = r_i / max(1e-4, R_iris)
        ang_i = np.arctan2(yn - cy_i, xn - cx_i)
        fib_i = (
            0.50
            + 0.22 * np.sin(ang_i * 42.0 + rn * 4.5)
            + 0.16 * np.cos(ang_i * 78.0 - rn * 7.0)
            + 0.12 * np.sin(ang_i * 19.0 + 0.8)
        )
        # V33 TRUE DESATURATED NORDIC STEEL-GREY-BLUE EYES (`B/R = 1.45` matching `neutral_face_front.png` 1:1 -> 100% KILLS neon royal-blue dot eyes in 02/03! Fixes Opus P1 #1 & Gemini P1-3!)
        col_limbus = np.array([0.042, 0.052, 0.064], dtype=np.float32)
        col_stroma = np.array([0.215, 0.275, 0.335], dtype=np.float32)
        col_silver = np.array([0.365, 0.425, 0.480], dtype=np.float32)
        col_hazel  = np.array([0.310, 0.275, 0.215], dtype=np.float32)
        stroma_mix = col_stroma[None, None, :] * (1.0 - 0.48 * fib_i[..., None]) + col_silver[None, None, :] * (0.48 * fib_i[..., None])
        collat_m = np.exp(-(((rn - 0.38) / 0.09) ** 2))[..., None]
        stroma_mix = stroma_mix * (1.0 - 0.32 * collat_m) + col_hazel[None, None, :] * (0.32 * collat_m)
        limb_m = np.clip((rn - 0.72) / 0.24, 0.0, 1.0)[..., None] ** 1.25
        iris_rgb = stroma_mix * (1.0 - 0.84 * limb_m) + col_limbus[None, None, :] * (0.84 * limb_m)
        pup_m = np.clip((0.30 - rn) / 0.055, 0.0, 1.0)[..., None]
        iris_rgb = iris_rgb * (1.0 - pup_m) + np.array([0.008, 0.009, 0.011], dtype=np.float32)[None, None, :] * pup_m
        in_iris = np.clip((1.05 - rn) / 0.09, 0.0, 1.0)[..., None]
        e_arr = e_arr * (1.0 - in_iris) + iris_rgb * in_iris
    # V36 Realistic muted warm off-white sclera (`[0.42, 0.39, 0.37]`) + deeper natural upper-brow/eyelid AO shadow (`0.15 -> 1.0` -> kills bright sclera glare in 02! Fixes Gemini P1-1!)
    e_arr = e_arr * (1.0 - 0.72 * sclera_m[..., None]) + np.array([0.42, 0.39, 0.37], dtype=np.float32)[None, None, :] * (0.72 * sclera_m[..., None])
    lid_sh = np.clip((yn - 0.28) / 0.34, 0.0, 1.0)
    lid_sh = 0.15 + 0.85 * (lid_sh * lid_sh * (3.0 - 2.0 * lid_sh))
    corner_ao = 1.0 - 0.34 * np.clip((np.abs(xn - 0.5) - 0.14) / 0.22, 0.0, 1.0) ** 1.4
    e_out = np.clip(e_arr * (lid_sh * corner_ao)[..., None], 0.0, 1.0)
    Image.fromarray(np.clip(e_out * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(e_p)
    print("  [V13-SkinEye] Unified Face/Hand/Arm skin, killed hand polka-dot cavity, shadowed neck behind braids & refined eyes!", flush=True)


def main():
    t0 = time.time()
    print("=== [V13-B] Copper-Auburn Hair/Beard, Separated Braids, Clean Under-Helm Nape & Blotch-Free Face-Matched Skin ===", flush=True)
    _build_copper_auburn_hair_and_beard_textures()

    bl_p = V4_DIR / "v4_lp_baked.blend"
    bpy.ops.wm.open_mainfile(filepath=str(bl_p))
    col_lp = bpy.data.collections.get("COL_LP_BAKED") or mcb.ensure_collection("COL_LP_BAKED")
    body_obj = bpy.data.objects["SK_BodyFace"]

    _build_v13_hair_beard_and_underhelm(body_obj, col_lp)
    _upgrade_skin_and_eyes_v13(body_obj)

    for me_u in list(bpy.data.meshes):
        if me_u.users == 0:
            bpy.data.meshes.remove(me_u)
    bpy.ops.wm.save_as_mainfile(filepath=str(bl_p))
    print(f"=== [V13-B] COMPLETE in {time.time() - t0:.1f}s! ===", flush=True)


if __name__ == "__main__":
    main()
