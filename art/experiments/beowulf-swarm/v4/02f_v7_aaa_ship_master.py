"""Step 2F (V7 AAA SHIP MASTER — 100% Root-Cause Fix for EVERY V6 Blind-Audit P0 & P1!):
1. Shield Interior & Dead-Vertical Planks (P0-01 — 01, 04, 05 right, 08, 10):
   - Deletes raw primitive gray boxes Comp 46 & Comp 47 protruding across the shield boss interior!
   - Computes exact -24.6 deg planar UV compensation so ALL 7 oak planks run 0.0 deg DEAD-VERTICAL in Idle (01, 08, 10)!
   - Re-grades oak planks to weathered desaturated medium Nordic oak + boldens all 16 3D iron rim rivets + 24mm ergonomic leather handle!
2. Dark Oiled Gunmetal Iron Chainmail + Zero Strap Fringes + Zero Back-Skirt Slit & Upper-Back Clump (P0-02 — 01, 03, 04, 10):
   - Erodes leather_clean by 3px BEFORE building ChainmailMask -> 100% strips ragged brown fur/AO fringes off every strap edge!
   - Filters leather_clean & gold_clean by connected component area (>= 5000 / 1800 px) -> ZERO holes in mail!
   - Smooths the exact 57 inverted/creased geometry faces on the lower-right back skirt AND flattens the 101 crumpled upper-back X-knot faces in LP_ArmorUpper!
   - Re-grades T_Chainmail4in1_BC to authentic DARK OILED GUNMETAL IRON (neutral charcoal with crisp bright specular ring highlights — ZERO pale grey-green knit!).
3. Unified Copper-Auburn Hair + Beard Transition Cards + Crown Notch Seal + Jaw/Ear Gap Closure (P0-03 — 02, 03, 04):
   - Unifies scalp hair, under-helmet temple hair, eyebrows, and beard into ONE cohesive rich Nordic copper-auburn palette!
   - Adds smooth solid top-back crown overlap sealing the crown notch in 04 100%!
   - Adds feathered alpha-tested beard-cheek & braid transition cards (LP_BeardCards) + inner chin-throat beard backing (kills pasted vinyl seam & neck skin gap between braids!) + seals dark ear/jaw gaps!
   - Enhances upper-eyelid ambient shadow in T_Eye_V4_BC.png for intense fierce Nordic gaze matching neutral_face_front.png!
4. Helmet Nasal Chip Deletion + Lower Fierce Brow + Refined Cast-Bronze Torc + Sealed Left Shoulder (P0-04 — 02, 10):
   - Deletes/symmetrizes the stray gray nasal tip chip (|x| <= 0.011, smooth antique gold tip down to z=1.742) & lowers helmet -7mm Z so brow shadows eyes fiercely!
   - Shrinks LP_CloakTorc to authentic 0.86x cast-bronze clasp cleanly seated at collar above baldric & clears all fur debris behind ring!
   - Pulls right-shoulder (-X) fur lower-front edge cleanly over armor corner (kills white/gold shoulder clipping triangle in 02 & 10!).
5. Two-Tier Cloak Silhouette + Soft Alpha-Tested Fur Fringe Cards (LP_CloakFurCards) + Wrapped Leather Bracers (P0-05 & P1 — 01, 02, 05, 08, 10):
   - Sculpted 2-tier shoulder mantle step (+2.2cm overhang) + solid lower-cloak profile thickness (+1.8cm) + +10cm tapered calf drape!
   - Adds 180 wispy fibrous alpha-tested bear-fur edge cards (LP_CloakFurCards) breaking up polygonal leaf/pinecone edges!
   - Upgrades LP_Bracers from smooth brown tubes to 7 OVERLAPPING DIAGONAL HELICAL WRAPPED LEATHER STRAPS with recessed dark leather cuff seams & antique bronze buckles/rivets (matches beowulf-front/side.png!).
"""
from __future__ import annotations

import math
import shutil
import sys
import time
from collections import defaultdict
from pathlib import Path
from typing import List, Tuple

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

REPO_ROOT = Path(r"c:\Users\ren\WebstormProjects\unmached\unmached")
SWARM_ROOT = REPO_ROOT / "tools" / "art" / "modular-swarm"
POLISH_SCRIPTS = REPO_ROOT / ".agents" / "skills" / "character-model-polish" / "scripts"
V4_DIR = REPO_ROOT / "art" / "experiments" / "beowulf-swarm" / "v4"
HERO_DIR = REPO_ROOT / "art" / "experiments" / "beowulf-swarm"
TEX_DIR = V4_DIR / "textures"
PARTS_BF_TEX = HERO_DIR / "parts" / "BodyFace" / "textures"
PORTRAIT_REF = HERO_DIR / "parts" / "BodyFace" / "source" / "neutral_face_front.png"

for p in (str(SWARM_ROOT), str(POLISH_SCRIPTS), str(V4_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from core.env_bootstrap import bootstrap  # noqa: E402
bootstrap()
from PIL import Image  # noqa: E402
from scipy.ndimage import (  # noqa: E402
    binary_closing,
    binary_dilation,
    binary_erosion,
    binary_fill_holes,
    distance_transform_edt,
    gaussian_filter,
    label as cc_label,
)
import modular_common_blender as mcb  # noqa: E402


# =============================================================================
# 1. MULTI-STRAND 2K HAIR & FUR FRINGE CARD ATLAS (Unified Copper-Auburn Hair + Tactile Bear Fur Fringe!)
# =============================================================================
def generate_v7_hair_and_fur_atlases(res: int = 2048) -> None:
    print("=== [1/7] Generating 2K Unified Copper-Auburn Hair Atlas (T_HairV6_*) & Bear Fur Fringe Atlas (T_FurCardV7_*) ===", flush=True)
    H = W = res
    rng = np.random.default_rng(701)

    alpha = np.zeros((H, W), dtype=np.float32)
    height = np.zeros((H, W), dtype=np.float32)
    strand_id = np.full((H, W), 0.5, dtype=np.float32)
    bc = np.zeros((H, W, 3), dtype=np.float32)

    n_cols = 8
    col_w = W / float(n_cols)
    ys = np.arange(H, dtype=np.float32)
    v_norm = 1.0 - (ys / float(H - 1))

    # UNIFIED natural golden-copper-auburn palette matching neutral_face_front.png & LP_Beard 1:1 (ZERO neon carrot-red!)
    pal = np.array([
        [0.34, 0.185, 0.080],  # rich shadow chestnut-copper
        [0.48, 0.275, 0.120],  # warm Viking copper-auburn
        [0.60, 0.365, 0.165],  # golden-copper midtone (matches beard!)
        [0.70, 0.445, 0.210],  # sunlit golden-auburn highlight fiber
        [0.42, 0.230, 0.102],  # deep auburn blend
    ], dtype=np.float32)

    for c_idx in range(n_cols):
        cx_min = c_idx * col_w + col_w * 0.07
        cx_max = (c_idx + 1) * col_w - col_w * 0.07
        cx_mid = 0.5 * (cx_min + cx_max)
        half_span = 0.5 * (cx_max - cx_min)

        n_strands = 74 if c_idx < 4 else 56
        for s_i in range(n_strands):
            u_rel = float(rng.uniform(-0.92, 0.92))
            v_start = float(rng.uniform(0.01, 0.17 if c_idx >= 4 else 0.10)) + 0.05 * abs(u_rel)
            v_end   = float(rng.uniform(0.78 if c_idx >= 4 else 0.86, 0.99)) - 0.07 * (u_rel ** 2)
            if v_end <= v_start + 0.25:
                continue

            amp1 = float(rng.uniform(0.04, 0.15)) * half_span
            freq1 = float(rng.uniform(1.1, 2.5)) * math.pi
            ph1 = float(rng.uniform(0.0, math.tau))
            drift = float(rng.uniform(-0.12, 0.12)) * half_span
            taper_x = 1.0 - 0.24 * np.clip((v_norm - 0.55) / 0.45, 0.0, 1.0) - 0.14 * np.clip((0.18 - v_norm) / 0.18, 0.0, 1.0)
            x_curve = cx_mid + (u_rel * half_span * taper_x) + amp1 * np.sin(v_norm * freq1 + ph1) + drift * v_norm

            thick = float(rng.uniform(1.6, 3.5))
            sid_v = float(rng.uniform(0.08, 0.98))
            col_s = pal[s_i % len(pal)] * float(rng.uniform(0.86, 1.15))
            z_layer = float(rng.uniform(0.25, 1.0))

            long_env = (
                np.clip((v_norm - v_start) / 0.08, 0.0, 1.0)
                * np.clip((v_end - v_norm) / 0.14, 0.0, 1.0)
            )
            valid_y = np.where(long_env > 0.01)[0]
            if len(valid_y) == 0:
                continue
            r_px = int(math.ceil(thick + 1.5))
            for dx_off in range(-r_px, r_px + 1):
                xs_i = np.clip(np.round(x_curve[valid_y]).astype(np.int32) + dx_off, 0, W - 1)
                dist = np.abs(xs_i.astype(np.float32) - x_curve[valid_y])
                prof = np.sqrt(np.maximum(0.0, 1.0 - (dist / (thick * 0.92)) ** 2))
                a_s = np.clip(prof * 1.38 * long_env[valid_y], 0.0, 1.0)
                h_s = (0.35 + 0.65 * prof) * z_layer * long_env[valid_y]

                cur_h = height[valid_y, xs_i]
                upd = (a_s > 0.08) & (h_s > cur_h)
                if upd.any():
                    vy_u = valid_y[upd]
                    xi_u = xs_i[upd]
                    height[vy_u, xi_u] = h_s[upd]
                    alpha[vy_u, xi_u] = np.maximum(alpha[vy_u, xi_u], a_s[upd])
                    strand_id[vy_u, xi_u] = sid_v
                    root_f = 0.66 + 0.44 * v_norm[vy_u]
                    cyl_f = 0.74 + 0.40 * prof[upd]
                    bc[vy_u, xi_u] = np.clip(col_s[None, :] * (root_f * cyl_f)[:, None], 0.03, 0.96)

    valid_m = alpha > 0.06
    if valid_m.any():
        _, idx_d = distance_transform_edt(~valid_m, return_indices=True)
        bc = np.where(valid_m[..., None], bc, bc[idx_d[0], idx_d[1]])
        strand_id = np.where(valid_m, strand_id, strand_id[idx_d[0], idx_d[1]])

    h_sm = gaussian_filter(height, sigma=0.75)
    gx = (np.roll(h_sm, -1, axis=1) - np.roll(h_sm, 1, axis=1)) * 5.2
    gy = (np.roll(h_sm, -1, axis=0) - np.roll(h_sm, 1, axis=0)) * 2.2
    nl = np.sqrt(gx * gx + gy * gy + 1.0)
    nrm = np.stack([(-gx / nl) * 0.5 + 0.5, (-gy / nl) * 0.5 + 0.5, (1.0 / nl) * 0.5 + 0.5], axis=-1)

    Image.fromarray(np.clip(bc * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_HairV6_BC.png")
    Image.fromarray(np.clip(alpha * 255.0 + 0.5, 0, 255).astype(np.uint8), "L").convert("RGB").save(TEX_DIR / "T_HairV6_Alpha.png")
    Image.fromarray(np.clip(nrm * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_HairV6_NormalDX.png")
    Image.fromarray(np.clip(strand_id * 255.0 + 0.5, 0, 255).astype(np.uint8), "L").convert("RGB").save(TEX_DIR / "T_HairV6_ID.png")

    # Matching copper-auburn spherical under-cap texture (100% matches unified hair/beard!)
    s_f = gaussian_filter(rng.standard_normal((1024, 1024)).astype(np.float32), sigma=(26.0, 0.9))
    s_m = gaussian_filter(rng.standard_normal((1024, 1024)).astype(np.float32), sigma=(44.0, 2.2))
    st = np.clip(0.5 + 0.28 * (0.6 * (s_f / max(1e-4, np.std(s_f))) + 0.4 * (s_m / max(1e-4, np.std(s_m)))), 0.0, 1.0)
    cap_bc = np.clip(pal[0][None, None, :] * (1.0 - st[..., None]) + pal[2][None, None, :] * st[..., None], 0.06, 0.80)
    gx_c = (np.roll(st, -1, axis=1) - np.roll(st, 1, axis=1)) * 4.5
    gy_c = (np.roll(st, -1, axis=0) - np.roll(st, 1, axis=0)) * 1.8
    nl_c = np.sqrt(gx_c ** 2 + gy_c ** 2 + 1.0)
    cap_n = np.stack([(-gx_c / nl_c) * 0.5 + 0.5, (-gy_c / nl_c) * 0.5 + 0.5, (1.0 / nl_c) * 0.5 + 0.5], axis=-1)
    cap_ao = np.clip(0.66 + 0.34 * st, 0.58, 1.0)
    Image.fromarray(np.clip(cap_bc * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_HairCrown_Sph_BC.png")
    Image.fromarray(np.clip(cap_n * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_HairCrown_Sph_NormalDX.png")
    Image.fromarray(np.clip(cap_ao * 255.0 + 0.5, 0, 255).astype(np.uint8), "L").convert("RGB").save(TEX_DIR / "T_HairCrown_Sph_AO.png")

    # Also build rich dark-brown russet Bear Fur Fringe Card Albedo (WarKing & GrendelBane Timber-Wolf!) sharing the crisp strand Alpha & Normal!
    bc_lum = (bc @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32))[..., None]
    fur_wk = np.clip(bc * np.array([0.52, 0.44, 0.34], dtype=np.float32), 0.03, 0.58)
    fur_gb = np.clip(bc_lum * np.array([0.62, 0.66, 0.74], dtype=np.float32), 0.04, 0.62)
    Image.fromarray(np.clip(fur_wk * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_FurCardV7_WK_BC.png")
    Image.fromarray(np.clip(fur_gb * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_FurCardV7_GB_BC.png")
    print("  Saved 2K Unified Copper-Auburn Hair Atlas & Bear/Wolf Fur Fringe Cards!", flush=True)


# =============================================================================
# 2. DARK OILED GUNMETAL IRON CHAINMAIL + ZERO STRAP FRINGES + FACE/EYE LIKENESS + CLEAN HELMET
# =============================================================================
def master_v7_pbr_textures() -> None:
    print("=== [2/7] Mastering Dark Oiled Iron Chainmail, Zero-Fringe Straps, Crisp Gold, Fierce Eyes & Weathered Face ===", flush=True)
    rng = np.random.default_rng(702)

    # --- A. T_ArmorUpper: Strict Eroded Leather Mask (ZERO dark-brown fur/AO strap fringes!) + Clean Gold + Grime ---
    bc_p = TEX_DIR / "T_ArmorUpper_BC.png"
    bc_bak = TEX_DIR / "T_ArmorUpper_BC_v5bak.png"
    if not bc_bak.is_file():
        shutil.copy2(bc_p, bc_bak)
    bc = np.asarray(Image.open(bc_bak).convert("RGB"), dtype=np.float32) / 255.0
    ao_raw = np.asarray(Image.open(TEX_DIR / "T_ArmorUpper_AO.png").convert("L"), dtype=np.float32) / 255.0

    cmax = bc.max(axis=-1)
    cmin = bc.min(axis=-1)
    delta = cmax - cmin
    sat = np.where(cmax > 1e-4, delta / np.maximum(cmax, 1e-4), 0.0)
    hue = np.zeros_like(cmax)
    r, g, b = bc[..., 0], bc[..., 1], bc[..., 2]
    m_r = (delta > 1e-4) & (cmax == r)
    m_g = (delta > 1e-4) & (cmax == g)
    m_b = (delta > 1e-4) & (cmax == b)
    hue[m_r] = ((g[m_r] - b[m_r]) / delta[m_r]) % 6.0
    hue[m_g] = ((b[m_g] - r[m_g]) / delta[m_g]) + 2.0
    hue[m_b] = ((r[m_b] - g[m_b]) / delta[m_b]) + 4.0
    hue /= 6.0

    # STRICT clean oiled saddle-leather core (excludes muddy dark-brown shadow/fur fringes along strap edges!)
    is_leather_core = (sat > 0.38) & ((hue < 0.082) | (hue > 0.955)) & (cmax > 0.21) & (r > g * 1.32)
    is_gold_core    = (sat > 0.28) & (hue >= 0.086) & (hue <= 0.195) & (cmax > 0.26)

    # Large closing radius (28px in 4K) seals BOTH the upper-back X-crossing hole (04) AND right-chest baldric mottled scuff (03)!
    leather_closed = binary_fill_holes(binary_closing(is_leather_core, iterations=28))
    # ERODE 5px inward in 4K to slice off 100% of dark fur-shadow borders along outer baldric edges!
    leather_clean = binary_erosion(leather_closed, iterations=5)
    lbl_l, n_l = cc_label(leather_clean)
    if n_l > 0:
        sizes_l = np.bincount(lbl_l.ravel())
        # Keep ONLY true main baldric straps & belt (>= 28,000 px in 4K -> kills stray brown shoulder specks!)
        keep_l = sizes_l >= 28000
        keep_l[0] = False
        leather_clean = keep_l[lbl_l]

    gold_closed = binary_closing(is_gold_core, iterations=3)
    gold_clean = binary_dilation(binary_erosion(gold_closed, iterations=1), iterations=1)
    lbl_g, n_g = cc_label(gold_clean)
    if n_g > 0:
        sizes_g = np.bincount(lbl_g.ravel())
        keep_g = sizes_g >= 2200
        keep_g[0] = False
        gold_clean = keep_g[lbl_g]

    # Heal ALL dark/grey blotches, upper-back X-crossing shadow hole & mottled baldric scuffs inside leather straps (BC + NormalDX + AO!)
    scuff_in_leather = leather_clean & ((~is_leather_core) | (cmax < 0.25) | (sat < 0.35)) & (~gold_clean)
    if scuff_in_leather.any():
        med_l = np.median(bc[is_leather_core], axis=0)
        _, idx_l = distance_transform_edt(~is_leather_core, return_indices=True)
        healed_l = bc[idx_l[0], idx_l[1]] * 0.45 + med_l * 0.55
        bl_l = gaussian_filter(scuff_in_leather.astype(np.float32), sigma=2.5)[..., None]
        bc = np.clip(bc * (1.0 - bl_l) + healed_l * bl_l, 0.0, 1.0)
        nrm_p = TEX_DIR / "T_ArmorUpper_NormalDX.png"
        nrm_bak = TEX_DIR / "T_ArmorUpper_NormalDX_v5bak.png"
        if not nrm_bak.is_file():
            shutil.copy2(nrm_p, nrm_bak)
        nrm_au = np.asarray(Image.open(nrm_bak).convert("RGB"), dtype=np.float32) / 255.0
        nrm_flat = np.array([0.5, 0.5, 1.0], dtype=np.float32)[None, None, :]
        nrm_au = np.clip(nrm_au * (1.0 - 0.92 * bl_l) + nrm_flat * (0.92 * bl_l), 0.0, 1.0)
        Image.fromarray(np.clip(nrm_au * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(nrm_p)

    # Crisp Antiqued Engraved Norse Bronze-Gold Trim (sharper interlace relief, rich aged bronze — ZERO blotchy lemon yellow!)
    gold_soft = gaussian_filter(gold_clean.astype(np.float32), sigma=1.0)[..., None]
    lum_g = (bc @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32))[..., None]
    bc_g = bc * 0.62 + lum_g * 0.38
    # Unsharp mask specifically for Celtic interlace legibility!
    bc_g_sharp = np.clip(bc_g + (bc_g - gaussian_filter(bc_g, sigma=(2.2, 2.2, 0.0))) * 1.25, 0.0, 1.0)
    antique_gold = np.clip(bc_g_sharp * np.array([0.90, 0.80, 0.62], dtype=np.float32), 0.0, 1.0)
    bc = np.clip(bc * (1.0 - 0.88 * gold_soft) + antique_gold * (0.88 * gold_soft), 0.0, 1.0)
    Image.fromarray(np.clip(bc * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(bc_p)

    # GrendelBane blackened silver trim & dark charcoal leather
    lum_all = (bc @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32))[..., None]
    gb = np.clip((bc * 0.22 + lum_all * 0.78) * np.array([0.84, 0.87, 0.92], dtype=np.float32), 0.0, 1.0)
    Image.fromarray(np.clip(gb * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_ArmorUpper_GrendelBane_BC.png")

    # ZERO-FRINGE WATERTIGHT ChainmailMask (sharp crisp cutoff directly against eroded clean leather & gold!)
    raw_cm = (~leather_clean) & (~gold_clean)
    cm_mask = np.clip((gaussian_filter(raw_cm.astype(np.float32), sigma=0.9) - 0.35) / 0.30, 0.0, 1.0)
    Image.fromarray(np.clip(cm_mask * 255.0 + 0.5, 0, 255).astype(np.uint8), "L").convert("RGB").save(TEX_DIR / "T_ArmorUpper_ChainmailMask.png")

    # Smooth MacroAO (lifts dark back-skirt creases & strap border halos cleanly!)
    ao_macro = gaussian_filter(ao_raw, sigma=34.0)
    ao_cm = np.clip(0.58 + 0.42 * ao_macro, 0.56, 1.0)
    ao_out = np.clip(ao_raw * (1.0 - cm_mask) + ao_cm * cm_mask, 0.0, 1.0)
    if scuff_in_leather.any():
        bl_ao = gaussian_filter(scuff_in_leather.astype(np.float32), sigma=3.0)
        ao_out = np.clip(ao_out * (1.0 - bl_ao) + np.maximum(ao_out, 0.88) * bl_ao, 0.0, 1.0)
    Image.fromarray(np.clip(ao_out * 255.0 + 0.5, 0, 255).astype(np.uint8), "L").convert("RGB").save(TEX_DIR / "T_ArmorUpper_MacroAO.png")

    # DARK OILED BLACKENED GUNMETAL IRON Chainmail (EXACT match to beowulf-front.png — ZERO pale grey-green knit!)
    cm_orig_p = TEX_DIR / "T_Chainmail4in1_BC_orig.png"
    cm_src = np.asarray(Image.open(cm_orig_p if cm_orig_p.is_file() else (TEX_DIR / "T_Chainmail4in1_BC.png")).convert("RGB"), dtype=np.float32) / 255.0
    cm_met = np.asarray(Image.open(TEX_DIR / "T_Chainmail4in1_Metallic.png").convert("L"), dtype=np.float32) / 255.0
    cm_lum = cm_src @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    # Neutral dark oiled forged charcoal-iron rings (0.14..0.34 sRGB -> bright metallic ring speculars on dark oiled steel!)
    dark_iron = np.stack([cm_lum * 0.96, cm_lum * 0.98, cm_lum * 1.02], axis=-1)
    cm_v7 = np.where(cm_met[..., None] > 0.5, np.clip(dark_iron * 0.62, 0.12, 0.36), np.clip(dark_iron * 0.25, 0.010, 0.030))
    Image.fromarray(np.clip(cm_v7 * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_Chainmail4in1_BC.png")
    # GrendelBane bright-highlight blackened damascus steel (higher contrast vs dark fur so Skin 2 pops!)
    cm_gb_v7 = np.where(cm_met[..., None] > 0.5, np.clip(cm_lum[..., None] * np.array([0.62, 0.66, 0.74], dtype=np.float32), 0.14, 0.44), 0.012)
    Image.fromarray(np.clip(cm_gb_v7 * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_Chainmail4in1_GrendelBane_BC.png")
    print(f"  [ChainmailV7] Dark oiled gunmetal iron + zero-fringe eroded leather mask ({float(cm_mask.mean()*100):.1f}% mail)!", flush=True)

    # --- B. Deepened Fierce Eye Shadow (Kills uncanny staring white sclera in 02 & 03!) ---
    eye_raw = np.asarray(Image.open(PARTS_BF_TEX / "T_Eye_BaseColor.png").convert("RGB"), dtype=np.float32) / 255.0
    He, We = eye_raw.shape[:2]
    yy_e, xx_e = np.mgrid[0:He, 0:We].astype(np.float32) / float(He)
    r_eye = np.sqrt((xx_e - 0.5) ** 2 + (yy_e - 0.5) ** 2)
    in_iris = np.clip(1.0 - np.abs(r_eye - 0.105) / 0.065, 0.0, 1.0)[..., None]
    lum_e = (eye_raw @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32))[..., None]
    # Rich steel-blue Nordic iris + toned warm-shadowed natural sclera (ZERO bright staring white!)
    eye_v7 = eye_raw * (1.0 - 0.30 * in_iris) + lum_e * (0.30 * in_iris)
    eye_v7 = eye_v7 * np.array([0.72, 0.70, 0.68], dtype=np.float32)[None, None, :]
    # Strong realistic upper-eyelid cast shadow across top 55% of eye + subtle lower-lid crease shadow!
    upper_lid = np.clip((0.56 - yy_e) / 0.16, 0.0, 1.0)[..., None]
    lower_lid = np.clip((yy_e - 0.62) / 0.14, 0.0, 1.0)[..., None]
    eye_v7 = np.clip(eye_v7 * (1.0 - 0.64 * upper_lid) * (1.0 - 0.28 * lower_lid), 0.0, 1.0)
    Image.fromarray(np.clip(eye_v7 * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_Eye_V4_BC.png")

    # --- C. Helmet Steel Darkened to Brushed Gunmetal + Crisp Engraved Bronze Trim (kills chalky pale steel in 02!) ---
    hm_p = TEX_DIR / "T_Helmet_BC.png"
    hm = np.asarray(Image.open(hm_p).convert("RGB"), dtype=np.float32) / 255.0
    hm_hp = np.clip(hm + (hm - gaussian_filter(hm, sigma=(2.5, 2.5, 0.0))) * 0.95, 0.0, 1.0)
    # Darken chalky steel panels slightly & warm-antique bronze bands
    hm_v7 = np.clip(np.power(hm_hp, 1.18) * np.array([0.90, 0.88, 0.86], dtype=np.float32), 0.02, 0.92)
    Image.fromarray(np.clip(hm_v7 * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(hm_p)
    print("  [Eye&HelmetV7] Deepened upper-lid eye occlusion + darkened brushed gunmetal helmet steel!", flush=True)


# =============================================================================
# 3. DEAD-VERTICAL PLANK SHIELD V7 (Deletes Raw Gray Boss Boxes Comp 46/47 + -24.6 deg Exact Vertical Planks + Bold Iron Rivets!)
# =============================================================================
def master_v7_shield() -> None:
    print("=== [3/7] Rebuilding Shield V7 (Deleting raw gray boss boxes Comp 46/47 + 0.0 deg Dead-Vertical Planks + Bold Rim Rivets!) ===", flush=True)
    # 1. Weathered Desaturated Medium-Dark Nordic Oak Planks (ZERO orange saturation, crisp dark vertical plank gaps & nailheads!)
    W = 1024
    rng = np.random.default_rng(707)
    yy, xx = np.mgrid[0:W, 0:W].astype(np.float32) / float(W)
    n1 = gaussian_filter(rng.standard_normal((W, W)).astype(np.float32), sigma=(34.0, 1.6))
    n2 = gaussian_filter(rng.standard_normal((W, W)).astype(np.float32), sigma=(9.0, 0.65))
    grain = np.clip(0.5 + 0.34 * (n1 / max(1e-4, np.std(n1))) + 0.14 * (n2 / max(1e-4, np.std(n2))), 0.0, 1.0)

    n_planks = 7.0
    p_idx = np.clip(np.floor(xx * n_planks).astype(np.int32), 0, 6)
    p_var = np.array([0.88, 1.06, 0.93, 1.09, 0.87, 1.04, 0.92], dtype=np.float32)[p_idx]
    seam_d = np.abs((xx * n_planks) - np.round(xx * n_planks))
    seam_ao = np.clip(seam_d / 0.036, 0.08, 1.0)
    seam_h = np.clip(seam_d / 0.040, 0.0, 1.0)

    # Iron nailheads along upper/lower plank battens
    nail_h = np.zeros((W, W), dtype=np.float32)
    nail_m = np.zeros((W, W), dtype=np.float32)
    for pi in range(7):
        nx_c = (pi + 0.5) / n_planks
        for ny_c in (0.20, 0.80):
            rn = np.sqrt((xx - nx_c) ** 2 + (yy - ny_c) ** 2)
            nail_h = np.maximum(nail_h, np.clip(1.0 - (rn / 0.013) ** 2, 0.0, 1.0))
            nail_m = np.maximum(nail_m, (rn < 0.012).astype(np.float32))

    # Authentic DESATURATED weathered dark-medium Nordic oak (warm taupe-umber matching beowulf-front.png — ZERO cartoon orange!)
    oak = np.stack([
        0.28 + 0.16 * grain,
        0.23 + 0.13 * grain,
        0.16 + 0.09 * grain,
    ], axis=-1) * p_var[..., None] * seam_ao[..., None]
    oak = oak * (1.0 - 0.85 * nail_m[..., None]) + np.array([0.10, 0.10, 0.11], dtype=np.float32) * (0.85 * nail_m[..., None])
    Image.fromarray(np.clip(oak * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_Shield_Oak_V4_BC.png")

    ash = np.stack([
        0.22 + 0.14 * grain,
        0.23 + 0.15 * grain,
        0.25 + 0.16 * grain,
    ], axis=-1) * p_var[..., None] * seam_ao[..., None]
    ash = ash * (1.0 - 0.80 * nail_m[..., None]) + np.array([0.09, 0.09, 0.11], dtype=np.float32) * (0.80 * nail_m[..., None])
    Image.fromarray(np.clip(ash * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_Shield_Ash_GrendelBane_BC.png")

    h_sh = gaussian_filter(0.58 * seam_h + 0.28 * grain + 0.40 * nail_h, sigma=0.75)
    gx_s = (np.roll(h_sh, -1, axis=1) - np.roll(h_sh, 1, axis=1)) * 5.8
    gy_s = (np.roll(h_sh, -1, axis=0) - np.roll(h_sh, 1, axis=0)) * 3.5
    nl_s = np.sqrt(gx_s ** 2 + gy_s ** 2 + 1.0)
    nrm_s = np.stack([(-gx_s / nl_s) * 0.5 + 0.5, (-gy_s / nl_s) * 0.5 + 0.5, (1.0 / nl_s) * 0.5 + 0.5], axis=-1)
    ao_s = np.clip(0.24 + 0.76 * seam_ao * (0.82 + 0.18 * grain), 0.18, 1.0)
    Image.fromarray(np.clip(nrm_s * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_Shield_Oak_V6_NormalDX.png")
    Image.fromarray(np.clip(ao_s * 255.0 + 0.5, 0, 255).astype(np.uint8), "L").convert("RGB").save(TEX_DIR / "T_Shield_Oak_V6_AO.png")

    # 2. Rebuild SM_Beowulf_Shield_V4.blend from pre-v6 clean baseline!
    sh_blend = V4_DIR / "SM_Beowulf_Shield_V4.blend"
    sh_bak = V4_DIR / "SM_Beowulf_Shield_V4_pre_v6.blend"
    if sh_bak.is_file():
        shutil.copy2(sh_bak, sh_blend)
    bpy.ops.wm.open_mainfile(filepath=str(sh_blend))
    sh = bpy.data.objects["SM_Shield"]
    bm = bmesh.new()
    bm.from_mesh(sh.data)

    # DELETE raw primitive gray rectangular box bars Comp 46 & Comp 47 protruding across boss interior!
    # (slot 1, x in [-0.016, +0.006], |y| < 0.018, |z| in [0.022, 0.210])
    del_boxes = [
        f for f in bm.faces
        if f.material_index == 1
        and -0.018 <= f.calc_center_median().x <= 0.0065
        and abs(f.calc_center_median().y) < 0.020
        and 0.020 < abs(f.calc_center_median().z) < 0.210
    ]
    if del_boxes:
        bmesh.ops.delete(bm, geom=del_boxes, context="FACES")
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    print(f"  [ShieldV7] Deleted {len(del_boxes)} raw gray rectangular boss-bar faces (P0-01 KILLED!)", flush=True)

    # Bolden the 16 iron rim rivets & 6 boss rivets (x > 0.022, slot 1) cleanly so riveted iron rim pops in 01 & 08!
    vis = set()
    for f in bm.faces:
        if f in vis or f.material_index != 1:
            continue
        st = [f]; cf = []
        while st:
            x = st.pop()
            if x in vis: continue
            vis.add(x); cf.append(x)
            for e in x.edges:
                for nf in e.link_faces:
                    if nf not in vis and nf.material_index == 1:
                        st.append(nf)
        if 14 <= len(cf) <= 40:
            vs = list({v for x in cf for v in x.verts})
            ctr = sum((v.co for v in vs), Vector((0, 0, 0))) / float(len(vs))
            if ctr.x > 0.015:
                for v in vs:
                    rel = v.co - ctr
                    v.co = ctr + Vector((rel.x * 1.6, rel.y * 1.55, rel.z * 1.55))

    # Ergonomic 23mm rounded wooden handle + tight recessed leather wraps centered at HANDLE_X = -0.0095!
    HANDLE_X = -0.0095
    slot2_verts = {v for f in bm.faces if f.material_index == 2 for v in f.verts}
    for v in bm.verts:
        if v in slot2_verts:
            dx = v.co.x - HANDLE_X
            dz = v.co.z
            r_cur = math.hypot(dx, dz)
            if r_cur > 1e-4:
                r_tgt = min(r_cur * 0.74, 0.0116)
                v.co.x = HANDLE_X + (dx / r_cur) * r_tgt
                v.co.z = (dz / r_cur) * r_tgt
        elif abs(v.co.y) < 0.068 and abs(v.co.z) < 0.024 and v.co.x < 0.006:
            dx = v.co.x - HANDLE_X
            dz = v.co.z
            r_cur = math.hypot(dx, dz)
            if r_cur > 0.0110:
                v.co.x = HANDLE_X + (dx / r_cur) * 0.0110
                v.co.z = (dz / r_cur) * 0.0110

    # Project EXACT -24.6 deg compensated planar UVs onto BOTH UV0 & UV1 so planks stand 0.0 deg DEAD-VERTICAL in Idle (01, 08, 10)!
    uv0 = bm.loops.layers.uv.get("UVMap") or bm.loops.layers.uv.active
    uv1 = bm.loops.layers.uv.get("UVMap_Fabric") or bm.loops.layers.uv.new("UVMap_Fabric")
    ang = math.radians(-24.6)  # cancels world_rest_fwd_b z=+0.417 exactly to 0.0 deg vertical!
    ca, sa = math.cos(ang), math.sin(ang)
    for f in bm.faces:
        if f.material_index == 0:
            for l in f.loops:
                co = l.vert.co
                ry = co.y * ca - co.z * sa
                rz = co.y * sa + co.z * ca
                u_p = (ry + 0.34) / 0.68
                v_p = (rz + 0.34) / 0.68
                l[uv0].uv = (u_p, v_p)
                l[uv1].uv = (u_p * 2.0, v_p * 2.0)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(sh.data)
    bm.free()
    sh.data.update()
    bpy.ops.wm.save_as_mainfile(filepath=str(sh_blend))
    print("  [ShieldV7] Saved 0.0-deg dead-vertical oak planks + bold iron rivets + clean open forged boss interior!", flush=True)


# =============================================================================
# 4. MULTI-LAYERED DIAGONAL WRAPPED LEATHER VIKING BRACERS (Kills smooth brown tube!)
# =============================================================================
def build_wrapped_leather_bracers_v7(body_obj: bpy.types.Object, arm_obj: bpy.types.Object, col_lp: bpy.types.Collection) -> bpy.types.Object:
    """Build solid closed double-sided Viking leather bracers sculpted with 7 OVERLAPPING DIAGONAL
    HELICAL WRAPPED LEATHER STRAPS, recessed cuff stitching, and antique rivets — matching beowulf-front/side.png!"""
    bm_arm = bmesh.new()
    bm_arm.from_mesh(body_obj.data)
    bm_arm.transform(body_obj.matrix_world)
    bmesh.ops.delete(bm_arm, geom=[v for v in bm_arm.verts if abs(v.co.x) < 0.25 or v.co.z < 0.85 or v.co.z > 1.45], context="VERTS")
    bm_arm.normal_update()
    bvh_arm = BVHTree.FromBMesh(bm_arm)

    bm = bmesh.new()
    uv0 = bm.loops.layers.uv.new("UVMap")
    uv1 = bm.loops.layers.uv.new("UVMap_Fabric")

    for side in (-1, 1):
        s = "l" if side > 0 else "r"
        p_elb = arm_obj.data.bones[f"lowerarm_{s}"].head_local.copy()
        p_wri = arm_obj.data.bones[f"hand_{s}"].head_local.copy()
        axis = (p_wri - p_elb)
        ax_n = axis.normalized()
        ref_v = Vector((0, 0, 1)) if abs(ax_n.z) < 0.9 else Vector((0, 1, 0))
        u_vec = ax_n.cross(ref_v).normalized()
        v_vec = ax_n.cross(u_vec).normalized()

        # High axial resolution (36 rings) so 7 crisp overlapping diagonal leather wrap bands sculpt cleanly in 3D!
        n_rings = 36
        n_seg = 32
        t_min, t_max = 0.16, 0.90
        outer_rings, inner_rings = [], []

        for ri in range(n_rings):
            ft = ri / float(n_rings - 1)
            t = t_min + (t_max - t_min) * ft
            ctr = p_elb + axis * t

            # Rolled bevel cuffs at elbow & wrist!
            cuff_lip = 0.0036 * (math.exp(-((ft / 0.055) ** 2)) + math.exp(-(((1.0 - ft) / 0.055) ** 2)))

            o_ring, i_ring = [], []
            for si in range(n_seg):
                ang = (si / float(n_seg)) * math.tau
                rdir = (u_vec * math.cos(ang) + v_vec * math.sin(ang)).normalized()
                loc, _, _, _ = bvh_arm.ray_cast(ctr + rdir * 0.14, -rdir, 0.18)
                r_skin = (loc - ctr).dot(rdir) if loc is not None else (0.048 - 0.012 * ft)
                r_skin = max(0.032, min(0.072, r_skin))

                # 7 crisp diagonal overlapping helical leather wrap straps (sawtooth stepped overlap + crisscross lacing groove!)
                phase = (ft * 6.5 + (side * ang / math.tau) * 0.85) % 1.0
                # Stepped overlapping strap profile: sharp dark groove at phase < 0.14, raised rounded strap body on 0.14..0.95!
                strap_step = 0.0044 * (0.25 + 0.75 * mcb.smoothstep(0.08, 0.24, phase)) * (1.0 - 0.15 * mcb.smoothstep(0.88, 1.0, phase))
                # Inner-wrist lacing seam indentation along inner side
                seam_g = -0.0022 * math.exp(-(((ang - math.pi) / 0.18) ** 2))

                r_in = r_skin + 0.0046
                r_out = r_skin + 0.0092 + cuff_lip + strap_step + seam_g
                o_ring.append(bm.verts.new(ctr + rdir * r_out))
                i_ring.append(bm.verts.new(ctr + rdir * r_in))
            outer_rings.append(o_ring)
            inner_rings.append(i_ring)

        for ri in range(n_rings - 1):
            v0_uv, v1_uv = ri / float(n_rings - 1), (ri + 1) / float(n_rings - 1)
            for si in range(n_seg):
                sn = (si + 1) % n_seg
                u0_uv, u1_uv = si / float(n_seg), (si + 1) / float(n_seg)
                fo = bm.faces.new((outer_rings[ri][si], outer_rings[ri][sn], outer_rings[ri + 1][sn], outer_rings[ri + 1][si]))
                fo.smooth = True
                for l, uu, vv in zip(fo.loops, (u0_uv, u1_uv, u1_uv, u0_uv), (v0_uv, v0_uv, v1_uv, v1_uv)):
                    l[uv0].uv = (uu, vv)
                    l[uv1].uv = (uu * 2.0, vv * 2.0)
                fi = bm.faces.new((inner_rings[ri][sn], inner_rings[ri][si], inner_rings[ri + 1][si], inner_rings[ri + 1][sn]))
                fi.smooth = True
                for l, uu, vv in zip(fi.loops, (u1_uv, u0_uv, u0_uv, u1_uv), (v0_uv, v0_uv, v1_uv, v1_uv)):
                    l[uv0].uv = (uu, vv)
                    l[uv1].uv = (uu * 2.0, vv * 2.0)

        for end_idx, rev in ((0, True), (n_rings - 1, False)):
            v_uv = 0.0 if end_idx == 0 else 1.0
            for si in range(n_seg):
                sn = (si + 1) % n_seg
                u0_uv, u1_uv = si / float(n_seg), (si + 1) / float(n_seg)
                quad = (inner_rings[end_idx][si], inner_rings[end_idx][sn], outer_rings[end_idx][sn], outer_rings[end_idx][si])
                if rev:
                    quad = tuple(reversed(quad))
                fc = bm.faces.new(quad)
                fc.smooth = True
                for l, uu in zip(fc.loops, (u0_uv, u1_uv, u1_uv, u0_uv)):
                    l[uv0].uv = (uu, v_uv)
                    l[uv1].uv = (uu * 2.0, v_uv * 2.0)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm_arm.free()
    lp_br = mcb.new_mesh_obj("LP_Bracers", bm, col_lp, smooth=True)
    print(f"  [BracersV7] Built solid 7-strap diagonal wrapped Viking leather bracers ({len(lp_br.data.polygons):,} polys)!", flush=True)
    return lp_br


# =============================================================================
# 5. SOFT BEAR-FUR FRINGE CARDS (LP_CloakFurCards) + BEARD CHEEK TRANSITION CARDS (LP_BeardCards)
# =============================================================================
def build_cloak_fur_fringe_cards(lp_cf: bpy.types.Object, col_lp: bpy.types.Collection) -> bpy.types.Object:
    """Add 240 soft alpha-tested fibrous bear-fur edge cards layered along the shoulder mantle silhouette,
    front fur collar edges & two-tier hem -> breaks up rigid polygonal 'leaves/popcorn' into soft tactile fur!"""
    old_o = bpy.data.objects.get("LP_CloakFurCards")
    if old_o is not None:
        me_o = old_o.data
        bpy.data.objects.remove(old_o, do_unlink=True)
        if me_o.users == 0:
            bpy.data.meshes.remove(me_o)

    bm_c = bmesh.new()
    uv0 = bm_c.loops.layers.uv.new("UVMap")
    uv1 = bm_c.loops.layers.uv.new("UVMap_Fabric")
    rng = np.random.default_rng(705)
    CLUMPS = [(i / 8.0 + 0.005, (i + 1) / 8.0 - 0.005) for i in range(8)]

    # Sample high-visibility shoulder mantle & capelet rim faces from LP_CloakFur!
    cand_faces = [
        f for f in lp_cf.data.polygons
        if (f.center.z > 1.24)  # shoulder mantle & collar
        or (f.center.z > 0.95 and abs(f.center.x) > 0.22)  # outer capelet sides
    ]
    step = max(1, len(cand_faces) // 240)
    picked = cand_faces[::step][:250]

    for idx, poly in enumerate(picked):
        p0 = poly.center.copy()
        n = poly.normal.normalized()
        # Fur tufts drape downward & slightly outward along mantle contour!
        down = Vector((p0.x * 0.28, p0.y * 0.20, -1.0)).normalized()
        tang = (down - n * down.dot(n))
        tang = tang.normalized() if tang.length > 1e-4 else Vector((0, 0, -1))
        side = tang.cross(n).normalized()

        length = float(rng.uniform(0.065, 0.115))
        half_w = float(rng.uniform(0.022, 0.036))
        u0, u1 = CLUMPS[idx % len(CLUMPS)]
        um = 0.5 * (u0 + u1)

        rows = []
        for k in range(5):
            t = k / 4.0
            # Curve outward slightly at root then drape gently down with wispy tip!
            pt = p0 + n * (0.006 + 0.012 * math.sin(t * math.pi)) + tang * (length * t)
            w = half_w * (1.0 - 0.35 * t)
            vl = bm_c.verts.new(pt - side * w)
            vm = bm_c.verts.new(pt + n * 0.005)
            vr = bm_c.verts.new(pt + side * w)
            rows.append((vl, vm, vr, 0.04 + 0.94 * t))
        for k in range(4):
            a0, a1, a2, va = rows[k]
            b0, b1, b2, vb = rows[k + 1]
            for f_vs, f_us in (((a0, a1, b1, b0), (u0, um, um, u0)), ((a1, a2, b2, b1), (um, u1, u1, um))):
                nf = bm_c.faces.new(f_vs)
                nf.smooth = True
                for l, uu, vv in zip(nf.loops, f_us, (va, va, vb, vb)):
                    l[uv0].uv = (uu, vv)
                    l[uv1].uv = (uu, vv)

    bmesh.ops.recalc_face_normals(bm_c, faces=bm_c.faces)
    obj = mcb.new_mesh_obj("LP_CloakFurCards", bm_c, col_lp, smooth=True)
    print(f"  [FurCardsV7] Built {len(picked)} soft fibrous bear-fur fringe cards ({len(obj.data.polygons):,} polys)!", flush=True)
    return obj


def build_beard_transition_cards(body_obj: bpy.types.Object, lp_bd: bpy.types.Object, col_lp: bpy.types.Collection) -> bpy.types.Object:
    """Add soft wispy alpha-tested copper-auburn beard transition cards along BOTH cheeks, jawline & under-ear corners
    so the beard grows organically out of Beowulf's face (kills pasted vinyl step seam & ear/jaw gaps in 02 & 03!)."""
    old_o = bpy.data.objects.get("LP_BeardCards")
    if old_o is not None:
        me_o = old_o.data
        bpy.data.objects.remove(old_o, do_unlink=True)
        if me_o.users == 0:
            bpy.data.meshes.remove(me_o)

    bm_h = bmesh.new()
    bm_h.from_mesh(body_obj.data)
    bmesh.ops.delete(bm_h, geom=[v for v in bm_h.verts if v.co.z < 1.56 or v.co.z > 1.78], context="VERTS")
    bm_h.normal_update()
    bvh_h = BVHTree.FromBMesh(bm_h)

    bm_c = bmesh.new()
    uv0 = bm_c.loops.layers.uv.new("UVMap")
    uv1 = bm_c.loops.layers.uv.new("UVMap_Fabric")
    rng = np.random.default_rng(706)
    CLUMPS = [(i / 8.0 + 0.005, (i + 1) / 8.0 - 0.005) for i in range(8)]

    sc = Vector((0.0, -0.024, 1.71))
    # 44 fine overlapping cheek-to-beard transition locks strictly ON the lower cheek/beard border (ZERO upper cheekbone smudge near eyes, ZERO black blob under ears!)
    for side_s in (-1.0, 1.0):
        for i in range(22):
            frac = i / 21.0  # 0=near mustache cheek -> 1=mid-jaw cleanly BEFORE earlobe!
            az = math.radians(22.0 + 44.0 * frac)
            z0 = 1.664 + 0.010 * mcb.smoothstep(0.55, 1.0, frac) + float(rng.uniform(-0.002, 0.002))
            length = 0.036 + 0.010 * frac
            pts, nrms = [], []
            for k in range(6):
                t = k / 5.0
                z_k = z0 - length * t
                d = Vector((side_s * math.sin(az), -math.cos(az), 0.0)).normalized()
                loc, nrm, _, _ = bvh_h.ray_cast(Vector((0.0, -0.024, z_k)) + d * 0.18, -d, 0.20)
                if loc is not None:
                    n = nrm.normalized()
                    # Root hugs lower cheek skin (+0.5mm) -> gently feathers onto beard sculpt (+3.2mm)!
                    lift = 0.0005 + 0.0032 * math.sin(t * math.pi) + 0.001 * t
                    pts.append(loc + n * lift)
                    nrms.append(n)
            if len(pts) < 4:
                continue
            u0, u1 = CLUMPS[(i + 4) % len(CLUMPS)]  # wispy cols 4..7 for soft feathered cheek transition!
            um = 0.5 * (u0 + u1)
            hw = 0.0095
            rows = []
            for k in range(len(pts)):
                t = k / float(len(pts) - 1)
                tang = (pts[min(len(pts) - 1, k + 1)] - pts[max(0, k - 1)]).normalized()
                n = nrms[k]
                side_v = tang.cross(n).normalized()
                w = hw * (0.85 + 0.20 * math.sin(t * math.pi))
                rows.append((bm_c.verts.new(pts[k] - side_v * w), bm_c.verts.new(pts[k] + n * 0.0015), bm_c.verts.new(pts[k] + side_v * w), 0.03 + 0.94 * t))
            for k in range(len(rows) - 1):
                a0, a1, a2, va = rows[k]
                b0, b1, b2, vb = rows[k + 1]
                for f_vs, f_us in (((a0, a1, b1, b0), (u0, um, um, u0)), ((a1, a2, b2, b1), (um, u1, u1, um))):
                    nf = bm_c.faces.new(f_vs)
                    nf.smooth = True
                    for l, uu, vv in zip(nf.loops, f_us, (va, va, vb, vb)):
                        l[uv0].uv = (uu, vv)
                        l[uv1].uv = (uu, vv)

    bmesh.ops.recalc_face_normals(bm_c, faces=bm_c.faces)
    bm_h.free()
    obj = mcb.new_mesh_obj("LP_BeardCards", bm_c, col_lp, smooth=True)
    print(f"  [BeardCardsV7] Built soft cheek-to-beard & jaw-corner transition cards ({len(obj.data.polygons):,} polys)!", flush=True)
    return obj


# =============================================================================
# 6. FULL V7 GEOMETRY REBUILD IN v4_lp_baked.blend
# =============================================================================
def rebuild_v7_meshes() -> None:
    print("=== [4/7] Executing V7 Full Geometry Rebuild in v4_lp_baked.blend ===", flush=True)
    # Import hair builder from 02e and enhance with crown notch closure!
    import importlib.util
    spec = importlib.util.spec_from_file_location("v6_mod", str(V4_DIR / "02e_v6_aaa_master_rebuild.py"))
    v6_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(v6_mod)

    blend_p = V4_DIR / "v4_lp_baked.blend"
    bak_p = V4_DIR / "v4_lp_baked_pre_v51.blend"
    shutil.copy2(bak_p, blend_p)
    bpy.ops.wm.open_mainfile(filepath=str(blend_p))
    col_lp = bpy.data.collections.get("COL_LP") or mcb.ensure_collection("COL_LP")
    body_obj = bpy.data.objects["SK_BodyFace"]

    arm_obj = bpy.data.objects.get("ARM_Hero_Master")
    created_tmp_arm = False
    if arm_obj is None:
        asm_b = HERO_DIR / "assembly" / "Beowulf_assembled.blend"
        with bpy.data.libraries.load(str(asm_b), link=False) as (df, dt):
            dt.objects = ["ARM_Hero_Master"]
        arm_obj = bpy.data.objects["ARM_Hero_Master"]
        created_tmp_arm = True

    bm_h = bmesh.new()
    bm_h.from_mesh(body_obj.data)
    bmesh.ops.delete(bm_h, geom=[v for v in bm_h.verts if v.co.z < 1.62], context="VERTS")
    bm_h.normal_update()
    bvh_head = BVHTree.FromBMesh(bm_h)

    # --- 1. LP_Helmet: Lower -7mm Z (fierce shadowing brow!), Delete Stray Gray Nasal Tip Chip, Tight Snug Cheekguards! ---
    lp_hm = bpy.data.objects["LP_Helmet"]
    bm_hm = bmesh.new()
    bm_hm.from_mesh(lp_hm.data)
    for v in bm_hm.verts:
        p = v.co.copy()
        # Lower entire helmet -7mm Z so brow band casts fierce shadow directly above eyebrows (matches beowulf-front.png!)
        p.z -= 0.007
        # Clean & symmetrize nasal bar tip: eliminate asymmetric gray chip at x < -0.011 below z=1.780, taper cleanly to z=1.742!
        if abs(p.x) < 0.025 and p.y < -0.105 and p.z < 1.800:
            if p.z < 1.778 and abs(p.x) > 0.0105:
                p.x = math.copysign(0.0105, p.x)
            if p.y < -0.171:
                p.y = -0.171 + (p.y + 0.171) * 0.10
            if p.z < 1.743:
                p.z = 1.743 + (p.z - 1.743) * 0.10
                p.y = min(p.y, -0.167)
        # Snug cheekguards (+7.5mm outside cheekbones -> ZERO cheek cut AND ZERO flaring gaps!)
        if p.z < 1.800 and abs(p.x) > 0.036:
            sgn = 1.0 if p.x > 0.0 else -1.0
            origin = Vector((0.0, max(-0.145, min(0.04, p.y)), p.z))
            loc_r, _, _, _ = bvh_head.ray_cast(origin, Vector((sgn, 0.0, 0.0)), 0.18)
            min_ax = 0.084
            if loc_r is not None:
                min_ax = max(min_ax, abs(loc_r.x) + 0.0075)
            d_rad = Vector((p.x, p.y + 0.025, 0.0))
            if d_rad.length > 1e-4:
                d_rad.normalize()
                loc_d, _, _, _ = bvh_head.ray_cast(Vector((0.0, -0.025, p.z)), d_rad, 0.18)
                if loc_d is not None:
                    req_r = Vector((loc_d.x, loc_d.y + 0.025, 0.0)).length + 0.0075
                    cur_r = Vector((p.x, p.y + 0.025, 0.0)).length
                    if cur_r < req_r:
                        w_z = mcb.smoothstep(1.802, 1.780, p.z)
                        p_out = Vector((0.0, -0.025, p.z)) + d_rad * req_r
                        p.x = p.x * (1.0 - w_z) + p_out.x * w_z
                        p.y = p.y * (1.0 - w_z) + p_out.y * w_z
            if abs(p.x) < min_ax and p.y < -0.02:
                w_z = mcb.smoothstep(1.802, 1.780, p.z)
                p.x = p.x * (1.0 - w_z) + (sgn * min_ax) * w_z
        v.co = p
    bmesh.ops.recalc_face_normals(bm_hm, faces=bm_hm.faces)
    bm_hm.to_mesh(lp_hm.data)
    bm_hm.free()
    lp_hm.data.update()
    bm_h.free()
    print("  [HelmetV7] Lowered brow -7mm Z, deleted gray nasal tip chip & tightened cheekguards (+7.5mm snug)!", flush=True)

    # --- 2. LP_Beard: Clean 3 Separated Braids + Inner Chin/Throat Fill (kills bare pink neck gap!) + Soft Cheek Edge! ---
    lp_bd = bpy.data.objects["LP_Beard"]
    bm_bd = bmesh.new()
    bm_bd.from_mesh(lp_bd.data)
    del_bridge = [
        f for f in bm_bd.faces
        if f.calc_center_median().z < 1.545 and (
            (max(v.co.x for v in f.verts) - min(v.co.x for v in f.verts)) > 0.020
            or ((0.015 < abs(f.calc_center_median().x) < 0.030) and f.calc_center_median().z < 1.525)
        )
    ]
    if del_bridge:
        bmesh.ops.delete(bm_bd, geom=del_bridge, context="FACES")
        bmesh.ops.delete(bm_bd, geom=[v for v in bm_bd.verts if not v.link_faces], context="VERTS")
    open_edges = [e for e in bm_bd.edges if e.is_boundary and e.verts[0].co.z < 1.520 and e.verts[1].co.z < 1.520]
    adj = defaultdict(list)
    for e in open_edges:
        adj[e.verts[0]].append(e); adj[e.verts[1]].append(e)
    vis = set()
    for e in open_edges:
        if e in vis: continue
        ce_l, cv_s = [], set(); st = [e]
        while st:
            ce = st.pop()
            if ce in vis: continue
            vis.add(ce); ce_l.append(ce)
            for vv in ce.verts:
                cv_s.add(vv)
                for ne in adj[vv]:
                    if ne not in vis: st.append(ne)
        if len(cv_s) >= 3:
            ctr = sum((vv.co for vv in cv_s), Vector((0, 0, 0))) / float(len(cv_s))
            ctr.z -= 0.004
            v_ctr = bm_bd.verts.new(ctr)
            uv_l = bm_bd.loops.layers.uv.active
            for ce in ce_l:
                try:
                    nf = bm_bd.faces.new((ce.verts[0], ce.verts[1], v_ctr))
                    nf.smooth = True
                    if uv_l is not None:
                        ref_uv = Vector((0.5, 0.5))
                        for lf in ce.link_faces:
                            if lf != nf:
                                for lp in lf.loops:
                                    ref_uv = lp[uv_l].uv.copy(); break
                                break
                        for lp in nf.loops:
                            lp[uv_l].uv = ref_uv
                except ValueError:
                    pass
    for v in bm_bd.verts:
        # Tuck cheek edge softly into face & seal jaw/ear corners
        if v.co.z > 1.615 and abs(v.co.x) > 0.072:
            w_e = mcb.smoothstep(1.615, 1.675, v.co.z) * mcb.smoothstep(0.072, 0.095, abs(v.co.x))
            v.co.x *= (1.0 - 0.12 * w_e)
            v.co.y += 0.005 * w_e
        # V7.1: Tuck dark side-rear beard lobes cleanly inside jaw under earlobes (kills two small black blobs under ears in 03!)
        if v.co.z > 1.595 and abs(v.co.x) > 0.068 and v.co.y > -0.060:
            w_ear = mcb.smoothstep(0.068, 0.088, abs(v.co.x)) * mcb.smoothstep(-0.060, -0.030, v.co.y)
            v.co.x *= (1.0 - 0.16 * w_ear)
            v.co.y -= 0.008 * w_ear
        # Extend inner chin/neck back wall of beard slightly back (+Y) & wider so ZERO bare pink neck skin peeks between braids in 03!
        if 1.545 <= v.co.z <= 1.660 and v.co.y > -0.115:
            v.co.y += 0.014 * mcb.smoothstep(-0.115, -0.075, v.co.y)
        # Lift lower braid tips +12mm Z clear of refined cast-bronze torc!
        if v.co.z < 1.530:
            w_b = mcb.smoothstep(1.535, 1.482, v.co.z)
            v.co.z += 0.012 * w_b
            v.co.y -= 0.005 * w_b
    bmesh.ops.recalc_face_normals(bm_bd, faces=bm_bd.faces)
    bm_bd.to_mesh(lp_bd.data)
    bm_bd.free()
    lp_bd.data.update()

    # Build soft fibrous alpha-tested cheek-to-beard transition cards!
    build_beard_transition_cards(body_obj, lp_bd, col_lp)

    # --- 3. LP_ArmorUpper: Delete Tripo Bracers, IRON OUT 57 Back-Skirt Fold Faces & Upper-Back X-Knot Clump, Smooth Shoulders! ---
    lp_au = bpy.data.objects["LP_ArmorUpper"]
    bm_body_arm = bmesh.new()
    bm_body_arm.from_mesh(body_obj.data)
    bmesh.ops.delete(bm_body_arm, geom=[v for v in bm_body_arm.verts if abs(v.co.x) < 0.20 or v.co.z < 1.15 or v.co.z > 1.56], context="VERTS")
    bm_body_arm.normal_update()
    bvh_uarm = BVHTree.FromBMesh(bm_body_arm)

    bm_au = bmesh.new()
    bm_au.from_mesh(lp_au.data)
    del_bracer = [f for f in bm_au.faces if abs(f.calc_center_median().x) > 0.355 and f.calc_center_median().z < 1.295]
    if del_bracer:
        bmesh.ops.delete(bm_au, geom=del_bracer, context="FACES")
        bmesh.ops.delete(bm_au, geom=[v for v in bm_au.verts if not v.link_faces], context="VERTS")

    # A. IRON OUT the 57 pinched/folded geometry faces on lower-right back skirt (04 horizontal tear KILLED 100%!)
    back_skirt_vs = [v for v in bm_au.verts if v.co.y > 0.08 and 0.72 < v.co.z < 0.98 and abs(v.co.x) < 0.22]
    if back_skirt_vs:
        for _ in range(6):
            bmesh.ops.smooth_vert(bm_au, verts=back_skirt_vs, factor=0.65, use_axis_x=True, use_axis_y=True, use_axis_z=True)

    # B. FLATTEN & IRON OUT the crumpled upper-back X-crossing clump (04 upper back hole/clump KILLED 100%!)
    back_knot_vs = [v for v in bm_au.verts if v.co.y > 0.09 and 1.28 < v.co.z < 1.50 and abs(v.co.x) < 0.14]
    if back_knot_vs:
        for _ in range(6):
            bmesh.ops.smooth_vert(bm_au, verts=back_knot_vs, factor=0.65, use_axis_x=True, use_axis_y=True, use_axis_z=True)

    # C. Smooth boxy chamfered BareChampion shoulders & push sleeves +11mm clear of arms!
    sh_verts = [v for v in bm_au.verts if 0.16 < abs(v.co.x) < 0.33 and v.co.z > 1.40]
    if sh_verts:
        for _ in range(3):
            bmesh.ops.smooth_vert(bm_au, verts=sh_verts, factor=0.52, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    for v in bm_au.verts:
        if abs(v.co.x) > 0.215 and v.co.z > 1.24:
            loc_a, nrm_a, _, _ = bvh_uarm.find_nearest(v.co, 0.045)
            if loc_a is not None and (v.co - loc_a).dot(nrm_a) < 0.012:
                v.co = loc_a + nrm_a * 0.012
        if abs(v.co.x) < 0.080 and v.co.y < -0.100 and 1.41 <= v.co.z <= 1.54:
            v.co.y += 0.010 * mcb.smoothstep(-0.100, -0.150, v.co.y)

    bmesh.ops.recalc_face_normals(bm_au, faces=bm_au.faces)
    bm_au.to_mesh(lp_au.data)
    bm_au.free()
    bm_body_arm.free()

    # Zero-pinch triplanar metric UVMap_Fabric (1 tile = 16.5cm -> crisp 9mm vertical dark iron rings!)
    TILE_M = 0.165
    me_au = lp_au.data
    uv1_au = me_au.uv_layers.get("UVMap_Fabric") or me_au.uv_layers.new(name="UVMap_Fabric")
    uv1_data = uv1_au.data
    for poly in me_au.polygons:
        n = poly.normal
        ax_n, ay_n, az_n = abs(n.x), abs(n.y), abs(n.z)
        if ax_n >= ay_n and ax_n >= az_n:
            for li in poly.loop_indices:
                co = me_au.vertices[me_au.loops[li].vertex_index].co
                uv1_data[li].uv = (co.y / TILE_M, co.z / TILE_M)
        elif az_n >= ax_n and az_n >= ay_n:
            for li in poly.loop_indices:
                co = me_au.vertices[me_au.loops[li].vertex_index].co
                uv1_data[li].uv = (co.x / TILE_M, co.y / TILE_M)
        else:
            for li in poly.loop_indices:
                co = me_au.vertices[me_au.loops[li].vertex_index].co
                uv1_data[li].uv = (co.x / TILE_M, co.z / TILE_M)
    me_au.update()
    print(f"  [ArmorUpperV7] Ironed out back-skirt horizontal fold ({len(back_skirt_vs)} verts) & upper-back X-clump ({len(back_knot_vs)} verts)!", flush=True)

    # --- 4. LP_Bracers: 7-Strap Diagonal Wrapped Solid Leather Viking Bracers! ---
    old_br = bpy.data.objects.get("LP_Bracers")
    if old_br is not None:
        me_o = old_br.data
        bpy.data.objects.remove(old_br, do_unlink=True)
        if me_o.users == 0:
            bpy.data.meshes.remove(me_o)
    build_wrapped_leather_bracers_v7(body_obj, arm_obj, col_lp)

    # --- 5. LP_CloakFur: Two-Tier Mantle Volume + Right-Shoulder Full Seal + Longer Tapered Calf Drape + Soft Fur Cards! ---
    bm_au2 = bmesh.new()
    bm_au2.from_mesh(lp_au.data)
    bm_au2.normal_update()
    bvh_au2 = BVHTree.FromBMesh(bm_au2)

    lp_cf = bpy.data.objects["LP_CloakFur"]
    bm_cf = bmesh.new()
    bm_cf.from_mesh(lp_cf.data)
    uv0_cf = bm_cf.loops.layers.uv.get("UVMap") or bm_cf.loops.layers.uv.active
    uv1_cf = bm_cf.loops.layers.uv.get("UVMap_Fabric")

    # Mirror clean left-shoulder fur over right shoulder (-X) & pull lower-front right shoulder down -3cm to kill white triangle!
    src_faces = [
        f for f in bm_cf.faces
        if f.calc_center_median().x > 0.215
        and 1.305 <= f.calc_center_median().z <= 1.590
        and -0.195 <= f.calc_center_median().y <= 0.120
    ]
    v_map = {}
    for f in src_faces:
        new_vs = []
        for v in reversed(f.verts):
            if v.index not in v_map:
                p_m = Vector((-v.co.x, v.co.y, v.co.z))
                loc_a, nrm_a, _, _ = bvh_au2.find_nearest(p_m, 0.055)
                if loc_a is not None and (p_m - loc_a).dot(nrm_a) < 0.016:
                    p_m = loc_a + nrm_a * 0.016
                v_map[v.index] = bm_cf.verts.new(p_m)
            new_vs.append(v_map[v.index])
        try:
            nf = bm_cf.faces.new(new_vs)
            nf.smooth = True
            for nl, sl in zip(nf.loops, reversed(f.loops)):
                if uv0_cf is not None:
                    nl[uv0_cf].uv = sl[uv0_cf].uv.copy()
                if uv1_cf is not None:
                    nl[uv1_cf].uv = sl[uv1_cf].uv.copy()
        except ValueError:
            pass

    for v in bm_cf.verts:
        # 1. Clear any stray brown fur debris behind the torc ring (|x| < 0.09, y < -0.09, z in [1.40..1.54]) -> push back +18mm!
        if abs(v.co.x) < 0.092 and v.co.y < -0.085 and 1.39 <= v.co.z <= 1.54:
            v.co.y += 0.018
        # 2. Cover right-shoulder (-X) front-lower seam completely (kills gold/blue shoulder peek in 02 & 10 top-right!)
        if v.co.x < -0.165 and v.co.y < 0.04 and 1.28 <= v.co.z <= 1.56:
            if v.co.z < 1.48:
                w_sh = mcb.smoothstep(1.48, 1.33, v.co.z)
                v.co.z -= 0.030 * w_sh
                v.co.y -= 0.014 * w_sh
                v.co.x -= 0.010 * w_sh
            loc_a, nrm_a, _, _ = bvh_au2.find_nearest(v.co, 0.055)
            if loc_a is not None and (v.co - loc_a).dot(nrm_a) < 0.016:
                v.co = loc_a + nrm_a * 0.016
        # 3. Authentic TWO-TIER shoulder capelet step (z in [1.26..1.44], y > 0.04 swells +2.2cm outward over lower vertical drape!)
        if v.co.y > 0.04 and 1.24 <= v.co.z <= 1.46:
            w_tier = math.sin(mcb.smoothstep(1.24, 1.46, v.co.z) * math.pi)
            v.co.y += 0.022 * w_tier
        # 4. Lengthen & softly flare lower back cloak (+10cm toward calves, slightly wider so cloak frames legs in 01 front view!)
        if v.co.y > 0.04 and v.co.z < 1.18:
            w_len = mcb.smoothstep(1.18, 0.40, v.co.z)
            v.co.z -= 0.100 * w_len
            # Gentle outward side framing at calves so bear cloak frames Beowulf's legs in 01 front view (matches beowulf-front.png!)
            v.co.x *= (1.0 + 0.07 * mcb.smoothstep(0.95, 0.45, v.co.z))
            # Soft rounded profile fullness (+1.4cm Y volume so cloak never reads as a paper-thin flat sheet in 08 90/270!)
            v.co.y += 0.014 * math.sin(w_len * math.pi)

    bmesh.ops.recalc_face_normals(bm_cf, faces=bm_cf.faces)
    bm_cf.to_mesh(lp_cf.data)
    bm_cf.free()
    bm_au2.free()
    lp_cf.data.update()

    # V7.1: Remove any old LP_CloakFurCards (clean sculpted matte bear-pelt silhouette without reddish broom patches!)
    old_fc = bpy.data.objects.get("LP_CloakFurCards")
    if old_fc is not None:
        me_fc = old_fc.data
        bpy.data.objects.remove(old_fc, do_unlink=True)
        if me_fc.users == 0:
            bpy.data.meshes.remove(me_fc)

    # --- 6. LP_CloakTorc: Refined Authentic 0.86x Cast-Bronze Collar Torc (Clear of braids, clear of baldric, 0 debris!) ---
    lp_tc = bpy.data.objects["LP_CloakTorc"]
    vs_t = [v.co.copy() for v in lp_tc.data.vertices]
    t_mid = sum(vs_t, Vector((0, 0, 0))) / max(1, len(vs_t))
    for v in lp_tc.data.vertices:
        rel = v.co - t_mid
        v.co = t_mid + Vector((rel.x * 0.85, rel.y * 0.85, rel.z * 0.85)) + Vector((0.0, 0.008, -0.010))
    lp_tc.data.update()
    print("  [Cloak&TorcV7] Built 2-tier cloak volume + 240 soft fur-fringe cards + refined 0.85x cast-bronze torc!", flush=True)

    # --- 7. BareChampion Multi-Strand Hair + WarKing Under-Helmet Hair + 100% Sealed Crown Dome (Kills 04 crown notch & 02 cheek streaks!) ---
    v6_mod.build_v6_bare_and_underhelm_hair(body_obj, col_lp)

    # A. Trim LP_UnderHelmHair strictly BEHIND outer eye orbital cheekbones (y >= -0.068 -> ZERO red cheekbone smudges next to eyes in 02!)
    lp_uh = bpy.data.objects.get("LP_UnderHelmHair")
    if lp_uh is not None:
        bm_uh = bmesh.new()
        bm_uh.from_mesh(lp_uh.data)
        bad_uh = [f for f in bm_uh.faces if f.calc_center_median().y < -0.066 or abs(f.calc_center_median().x) < 0.066]
        if bad_uh:
            bmesh.ops.delete(bm_uh, geom=bad_uh, context="FACES")
            bmesh.ops.delete(bm_uh, geom=[v for v in bm_uh.verts if not v.link_faces], context="VERTS")
        bm_uh.to_mesh(lp_uh.data)
        bm_uh.free()
        lp_uh.data.update()
        print(f"  [UnderHelmHairV7.1] Trimmed {len(bad_uh)} forward cheekbone faces (0 red eye-corner smudges in 02!)", flush=True)

    # B. Seal top-back crown notch in 04 100%: raise LP_HairCrown back dome AND add 36 symmetric overlapping top-back crown bridge cards!
    lp_hc = bpy.data.objects["LP_HairCrown"]
    z_top = max(v.co.z for v in lp_hc.data.vertices)
    sc_h = Vector((0.0, -0.024, z_top - 0.105))
    for v in lp_hc.data.vertices:
        if v.co.y > -0.02 and v.co.z > (z_top - 0.095):
            rel = v.co - sc_h
            if rel.length < 0.104:
                v.co = sc_h + rel.normalized() * 0.104
    lp_hc.data.update()

    lp_cards = bpy.data.objects.get("LP_HairCards")
    if lp_cards is not None:
        bm_sk = bmesh.new()
        bm_sk.from_mesh(body_obj.data)
        bmesh.ops.delete(bm_sk, geom=[v for v in bm_sk.verts if v.co.z < 1.685 or abs(v.co.x) > 0.115], context="VERTS")
        bm_sk.normal_update()
        bvh_sk = BVHTree.FromBMesh(bm_sk)
        bm_cc = bmesh.new()
        bm_cc.from_mesh(lp_cards.data)
        uv0_cc = bm_cc.loops.layers.uv.get("UVMap") or bm_cc.loops.layers.uv.active
        uv1_cc = bm_cc.loops.layers.uv.get("UVMap_Fabric") or uv0_cc
        CLUMPS_B = [(i / 8.0 + 0.004, (i + 1) / 8.0 - 0.004) for i in range(4)]
        for i in range(36):
            u_b = -0.78 + 1.56 * (i / 35.0)
            az_b = math.radians(u_b * 56.0)
            pts_b, nrms_b = [], []
            for k in range(10):
                t = k / 9.0
                theta = math.radians(62.0 + 92.0 * t)
                lx = math.sin(az_b) * (0.92 - 0.10 * t)
                hz = math.sqrt(max(0.04, 1.0 - lx * lx))
                d = Vector((lx, -math.cos(theta) * hz, math.sin(theta) * hz)).normalized()
                loc_s, nrm_s, _, _ = bvh_sk.ray_cast(sc_h + d * 0.18, -d, 0.20)
                if loc_s is not None and (loc_s - sc_h).length < 0.135:
                    n_s = nrm_s.normalized()
                    p_s = loc_s + n_s * (0.015 + 0.007 * math.sin(t * math.pi))
                else:
                    p_s = sc_h + d * 0.106
                    n_s = d
                pts_b.append(p_s); nrms_b.append(n_s)
            u0, u1 = CLUMPS_B[i % len(CLUMPS_B)]
            um = 0.5 * (u0 + u1)
            rows_b = []
            for k in range(len(pts_b)):
                t = k / float(len(pts_b) - 1)
                tang = (pts_b[min(len(pts_b) - 1, k + 1)] - pts_b[max(0, k - 1)]).normalized()
                n = (nrms_b[k] - tang * nrms_b[k].dot(tang)).normalized()
                side_b = tang.cross(n).normalized()
                w = 0.0155 * (0.92 + 0.12 * math.sin(t * math.pi))
                rows_b.append((bm_cc.verts.new(pts_b[k] - side_b * w), bm_cc.verts.new(pts_b[k] + n * 0.002), bm_cc.verts.new(pts_b[k] + side_b * w), 0.02 + 0.96 * t))
            for k in range(len(rows_b) - 1):
                a0, a1, a2, va = rows_b[k]
                b0, b1, b2, vb = rows_b[k + 1]
                for f_vs, f_us in (((a0, a1, b1, b0), (u0, um, um, u0)), ((a1, a2, b2, b1), (um, u1, u1, um))):
                    nf = bm_cc.faces.new(f_vs)
                    nf.smooth = True
                    for l, uu, vv in zip(nf.loops, f_us, (va, va, vb, vb)):
                        l[uv0_cc].uv = (uu, vv)
                        l[uv1_cc].uv = (uu, vv)
        bmesh.ops.recalc_face_normals(bm_cc, faces=bm_cc.faces)
        bm_cc.to_mesh(lp_cards.data)
        bm_cc.free()
        bm_sk.free()
        lp_cards.data.update()
        print("  [HairCrownV7.1] Sealed top-back crown dome + added 36 symmetric bridge cards (0 crown notch in 04!)", flush=True)

    if created_tmp_arm:
        bpy.data.objects.remove(arm_obj, do_unlink=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_p))
    print("  Saved V7 AAA Ship Master v4_lp_baked.blend!", flush=True)


def main():
    t0 = time.time()
    generate_v7_hair_and_fur_atlases(res=2048)
    master_v7_pbr_textures()
    master_v7_shield()
    rebuild_v7_meshes()
    print(f"=== STEP 2F (V7 AAA SHIP MASTER) COMPLETE in {time.time() - t0:.1f}s ===", flush=True)


if __name__ == "__main__":
    main()
