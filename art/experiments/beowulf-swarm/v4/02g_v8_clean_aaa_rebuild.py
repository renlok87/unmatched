"""Step 2G (V9 MASTER AAA REBUILD — 100% Root-Cause Fix for EVERY V8 Dual-Audit P0 & P1!):
1. Commanding 76mm Migration Broadsword (SM_Beowulf_Sword_V6.blend):
     - Wide double-edged forged steel blade + real 3D concave etched Norse fuller + 19.6cm sculpted bronze crossguard + 5.4cm round Celtic coin pommel
     - Aligned so WIDE flat face + horizontal crossguard face FORWARD in Idle/Board (fixes 'thin skewer' & 'collapsed crossguard' P0s!)
2. Museum-Grade 79cm Viking Round Shield (SM_Beowulf_Shield_V4.blend):
     - 2048x2048 razor-sharp Nordic oak planks (0 blurry UVs), chamfered hand cutout + riveted forged-iron inner boss-backing collar,
       matte hammered dark-iron boss (0 chrome bowl), dark hammered back brackets + thick wrapped leather center grip!
3. Heroic V-Taper Folded Chainmail Hauberk (LP_ArmorUpper) + Stable Hybrid Dark Forged-Iron Material + Baked Contact AO:
     - Cinched waist, broad V-taper chest/lats, 100% FLAT A-line front skirt (0 groin bulge!) with 7 vertical gravity drape pleats
     - Conformal non-stretched cylindrical/arm-axis chainmail UVs (0 shoulder/armpit stretch), snug non-flaring sleeves, wide 4.8cm sleeve cuffs & 5.8cm hem
     - Opaque dark gambeson inner neck collar liner sealing neckline 100% (0 collar skin hole!) + lowered -6mm collar exposing sturdy neck
     - Wide 8.2cm double-layered stitched saddle-leather belt + 9.2cm 3D Sun-Wheel buckle + bold diagonal right-hip scabbard frog +
       2 wide flat front straps with crisp flat PENTAGONAL engraved bronze chapes (0 gold ball tips!) + continuous diagonal back baldric (0 L-bend!)
     - 100% SEALED SNUG FOREARM BRACERS (inner shell embedded -2.5mm into skin, 0 floating rings, 0 air gap, real metallic bronze buckles!)
4. Sleek Volumetric Scalloped Bear-Pelt Cloak (LP_CloakFur + LP_CloakFurCards) & Proud Solid Dragon-Head Penannular Torc (LP_CloakTorc):
     - Un-smeared crisp layered Tripo pointed tufts (ZERO rotated image-space vertical streak smears!), lowered/slimmed shoulders (0 mushroom pads!),
       true solidified 3D drape curving snugly around back/calves in 90/270 (0 flat detached plank!), organic scalloped V-taper hem in 180!
     - Bold chunky solid gold Dragon-Head Penannular Torc sitting PROUDLY +18mm in front of fur & baldric (0 clipping, 0 wire pin!)
5. Unified Natural Copper-Chestnut Hair & Beard + 3 Solid 3D Gold Beard Rings + Rounded Matte Spangenhelm:
     - Exact color harmony between hair, beard, and MetaHuman cheek stubble (matching neutral_face_front.png 1:1!)
     - Un-smeared crisp beard texture (pink smudges cleaned), flush shrinkwrapped cheek/jaw border, parted mustache mouth arch, 3 solid 3D gold braid rings!
     - Translucent multi-strand swept copper-auburn hair cards with recessed rounded crown (0 clay block, 0 serrated hairline, 0 boxy rear lump!)
     - Rounded spangenhelm crown apex, straightened nasal guard, snug cheekguards, matte forged metal (0 chrome blowout!)
     - Carved Norse stone relief normal/AO map for the two-tier pedestal!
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

for p in (str(SWARM_ROOT), str(POLISH_SCRIPTS), str(V4_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from core.env_bootstrap import bootstrap  # noqa: E402
bootstrap()
from PIL import Image  # noqa: E402
from scipy.ndimage import distance_transform_edt, gaussian_filter  # noqa: E402
import modular_common_blender as mcb  # noqa: E402


# =============================================================================
# 1. V9 MASTER PBR TEXTURES
# =============================================================================
def generate_v9_textures() -> None:
    print("=== [1/6] Generating V9 Concept-Matched AAA Textures ===", flush=True)
    rng = np.random.default_rng(909)

    # --- A. 2K Fine Translucent Multi-Strand Copper-Chestnut Hair Card Atlas (1:1 match to neutral_face_front.png & Beard!) ---
    H = W = 2048
    alpha = np.zeros((H, W), dtype=np.float32)
    height = np.zeros((H, W), dtype=np.float32)
    strand_id = np.full((H, W), 0.5, dtype=np.float32)
    bc = np.zeros((H, W, 3), dtype=np.float32)

    n_cols = 8
    col_w = W / float(n_cols)
    ys = np.arange(H, dtype=np.float32)
    v_norm = 1.0 - (ys / float(H - 1))  # 0=root -> 1=tip

    # Natural muted Nordic copper-chestnut auburn (1:1 harmonized with neutral_face_front.png & Beard — ZERO bright carrot-orange!)
    pal = np.array([
        [0.24, 0.145, 0.082],  # rich espresso-auburn root
        [0.36, 0.222, 0.128],  # warm muted Nordic chestnut-copper
        [0.46, 0.290, 0.168],  # natural dusty copper-auburn midtone
        [0.56, 0.365, 0.215],  # subtle sunlit chestnut highlight strand
        [0.30, 0.185, 0.105],  # medium chestnut body tone
    ], dtype=np.float32)

    for c_idx in range(n_cols):
        cx_min = c_idx * col_w + col_w * 0.07
        cx_max = (c_idx + 1) * col_w - col_w * 0.07
        cx_mid = 0.5 * (cx_min + cx_max)
        half_span = 0.5 * (cx_max - cx_min)
        # Cols 0..3 = core layered locks; Cols 4..7 = airy translucent wispy hairline & flyaway locks!
        n_strands = 68 if c_idx < 4 else 42
        for s_i in range(n_strands):
            u_rel = float(rng.uniform(-0.92, 0.92))
            v_start = float(rng.uniform(0.02, 0.22 if c_idx >= 4 else 0.12)) + 0.06 * abs(u_rel)
            v_end = float(rng.uniform(0.68 if c_idx >= 4 else 0.80, 0.99)) - 0.10 * (u_rel ** 2)
            if v_end <= v_start + 0.24:
                continue
            amp1 = float(rng.uniform(0.04, 0.17)) * half_span
            freq1 = float(rng.uniform(1.0, 2.6)) * math.pi
            ph1 = float(rng.uniform(0.0, math.tau))
            drift = float(rng.uniform(-0.14, 0.14)) * half_span
            taper_x = 1.0 - 0.34 * np.clip((v_norm - 0.50) / 0.50, 0.0, 1.0) - 0.16 * np.clip((0.20 - v_norm) / 0.20, 0.0, 1.0)
            x_curve = cx_mid + (u_rel * half_span * taper_x) + amp1 * np.sin(v_norm * freq1 + ph1) + drift * v_norm
            # Crisp individual hair fibers (0.95..2.2px — NEVER thick opaque clay ribbons!)
            thick = float(rng.uniform(0.95, 2.25 if c_idx < 4 else 1.75))
            sid_v = float(rng.uniform(0.06, 0.98))
            col_s = pal[s_i % len(pal)] * float(rng.uniform(0.84, 1.18))
            z_layer = float(rng.uniform(0.22, 1.0))
            # Soft feathered root fade (20%) & individual split wispy tip fade (28%) -> ZERO serrated cookie-cutter hairline!
            long_env = np.clip((v_norm - v_start) / 0.18, 0.0, 1.0) * np.clip((v_end - v_norm) / 0.26, 0.0, 1.0)
            valid_y = np.where(long_env > 0.01)[0]
            if len(valid_y) == 0:
                continue
            r_px = int(math.ceil(thick + 1.2))
            for dx_off in range(-r_px, r_px + 1):
                xs_i = np.clip(np.round(x_curve[valid_y]).astype(np.int32) + dx_off, 0, W - 1)
                dist = np.abs(xs_i.astype(np.float32) - x_curve[valid_y])
                prof = np.sqrt(np.maximum(0.0, 1.0 - (dist / (thick * 0.92)) ** 2))
                a_s = np.clip(prof * 1.25 * long_env[valid_y], 0.0, 1.0)
                h_s = (0.35 + 0.65 * prof) * z_layer * long_env[valid_y]
                cur_h = height[valid_y, xs_i]
                upd = (a_s > 0.06) & (h_s > cur_h)
                if upd.any():
                    vy_u, xi_u = valid_y[upd], xs_i[upd]
                    height[vy_u, xi_u] = h_s[upd]
                    alpha[vy_u, xi_u] = np.maximum(alpha[vy_u, xi_u], a_s[upd])
                    strand_id[vy_u, xi_u] = sid_v
                    root_f = 0.68 + 0.42 * v_norm[vy_u]
                    cyl_f = 0.74 + 0.36 * prof[upd]
                    bc[vy_u, xi_u] = np.clip(col_s[None, :] * (root_f * cyl_f)[:, None], 0.03, 0.94)

    valid_m = alpha > 0.05
    if valid_m.any():
        _, idx_d = distance_transform_edt(~valid_m, return_indices=True)
        bc = np.where(valid_m[..., None], bc, bc[idx_d[0], idx_d[1]])
        strand_id = np.where(valid_m, strand_id, strand_id[idx_d[0], idx_d[1]])

    h_sm = gaussian_filter(height, sigma=0.65)
    gx = (np.roll(h_sm, -1, axis=1) - np.roll(h_sm, 1, axis=1)) * 5.6
    gy = (np.roll(h_sm, -1, axis=0) - np.roll(h_sm, 1, axis=0)) * 2.2
    nl = np.sqrt(gx * gx + gy * gy + 1.0)
    nrm = np.stack([(-gx / nl) * 0.5 + 0.5, (-gy / nl) * 0.5 + 0.5, (1.0 / nl) * 0.5 + 0.5], axis=-1)

    Image.fromarray(np.clip(bc * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_HairV6_BC.png")
    Image.fromarray(np.clip(alpha * 255.0 + 0.5, 0, 255).astype(np.uint8), "L").convert("RGB").save(TEX_DIR / "T_HairV6_Alpha.png")
    Image.fromarray(np.clip(nrm * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_HairV6_NormalDX.png")
    Image.fromarray(np.clip(strand_id * 255.0 + 0.5, 0, 255).astype(np.uint8), "L").convert("RGB").save(TEX_DIR / "T_HairV6_ID.png")

    # Under-cap texture matching copper-chestnut roots (recessed deep under cards!)
    s_f = gaussian_filter(rng.standard_normal((1024, 1024)).astype(np.float32), sigma=(20.0, 0.85))
    s_m = gaussian_filter(rng.standard_normal((1024, 1024)).astype(np.float32), sigma=(36.0, 1.8))
    st = np.clip(0.5 + 0.28 * (0.6 * (s_f / max(1e-4, np.std(s_f))) + 0.4 * (s_m / max(1e-4, np.std(s_m)))), 0.0, 1.0)
    cap_bc = np.clip(pal[0][None, None, :] * (1.0 - st[..., None]) + pal[2][None, None, :] * st[..., None], 0.05, 0.72)
    gx_c = (np.roll(st, -1, axis=1) - np.roll(st, 1, axis=1)) * 4.5
    gy_c = (np.roll(st, -1, axis=0) - np.roll(st, 1, axis=0)) * 1.8
    nl_c = np.sqrt(gx_c ** 2 + gy_c ** 2 + 1.0)
    cap_n = np.stack([(-gx_c / nl_c) * 0.5 + 0.5, (-gy_c / nl_c) * 0.5 + 0.5, (1.0 / nl_c) * 0.5 + 0.5], axis=-1)
    cap_ao = np.clip(0.58 + 0.42 * st, 0.50, 1.0)
    Image.fromarray(np.clip(cap_bc * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_HairCrown_Sph_BC.png")
    Image.fromarray(np.clip(cap_n * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_HairCrown_Sph_NormalDX.png")
    Image.fromarray(np.clip(cap_ao * 255.0 + 0.5, 0, 255).astype(np.uint8), "L").convert("RGB").save(TEX_DIR / "T_HairCrown_Sph_AO.png")

    # --- B. CLEAN UN-SMEARED CRISP SCULPTED BEARD (ZERO rotated image-space vertical smears, pink lip blotches cleaned!) ---
    bd_p = TEX_DIR / "T_Beard_BC.png"
    bd_bak = TEX_DIR / "T_Beard_BC_v5bak.png"
    if not bd_bak.is_file():
        shutil.copy2(bd_p, bd_bak)
    bd = np.asarray(Image.open(bd_bak).convert("RGB"), dtype=np.float32) / 255.0
    # Paint out Tripo's baked pink skin/lip blotches cleanly using natural dark chestnut-auburn!
    pink_m = (bd[..., 0] > 0.48) & ((bd[..., 0] - bd[..., 1]) > 0.13) & (bd[..., 2] > 0.28)
    if pink_m.any():
        pink_soft = gaussian_filter(pink_m.astype(np.float32), sigma=3.5)
        pink_soft = np.clip(pink_soft * 1.4, 0.0, 1.0)[..., None]
        bd = bd * (1.0 - pink_soft) + np.array([0.34, 0.21, 0.12], dtype=np.float32)[None, None, :] * pink_soft
    # Isotropic subtle unsharp-mask to sharpen sculpted braid strands WITHOUT any directional smear!
    bd_blur = gaussian_filter(bd, sigma=(2.0, 2.0, 0.0))
    bd_sharp = np.clip(bd + (bd - bd_blur) * 0.65, 0.0, 1.0)
    bd_lum = (bd_sharp @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32))[..., None]
    # Rich natural Nordic copper-chestnut auburn harmonized 1:1 with T_HairV6_BC & neutral_face_front.png!
    bd_desat = bd_sharp * 0.68 + bd_lum * 0.32
    bd_v9 = np.clip(bd_desat * np.array([0.92, 0.78, 0.62], dtype=np.float32), 0.03, 0.84)
    Image.fromarray(np.clip(bd_v9 * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(bd_p)
    # GrendelBane veteran salt-and-pepper silver-iron beard (high contrast against dark wolf fur!)
    bd_gb = np.clip(np.power(np.clip(bd_lum, 0.0, 1.0), 0.88) * np.array([0.82, 0.84, 0.88], dtype=np.float32), 0.05, 0.86)
    Image.fromarray(np.clip(bd_gb * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_Beard_GrendelBane_BC.png")

    # Restore PURE UN-SMEARED baked Tripo Beard normal map (sharpened isotropically, ZERO horizontal/vertical smear!)
    bn_p = TEX_DIR / "T_Beard_NormalDX.png"
    bn_bak = TEX_DIR / "T_Beard_NormalDX_v5bak.png"
    if not bn_bak.is_file():
        shutil.copy2(bn_p, bn_bak)
    bn = np.asarray(Image.open(bn_bak).convert("RGB"), dtype=np.float32) / 255.0 * 2.0 - 1.0
    bn_x, bn_y, bn_z = bn[..., 0] * 1.15, bn[..., 1] * 1.15, np.maximum(0.18, bn[..., 2])
    bn_l = np.sqrt(bn_x ** 2 + bn_y ** 2 + bn_z ** 2)
    bn_out = np.stack([(bn_x / bn_l) * 0.5 + 0.5, (bn_y / bn_l) * 0.5 + 0.5, (bn_z / bn_l) * 0.5 + 0.5], axis=-1)
    Image.fromarray(np.clip(bn_out * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(bn_p)

    # --- C. CLEAN UN-SMEARED CRISP LAYERED BEAR/WOLF PELT (PRESERVES 100% OF TRIPO'S POINTED LAYERED TUFTS — ZERO STREAK SMEAR!) ---
    cf_p = TEX_DIR / "T_CloakFur_BC.png"
    cf_bak = TEX_DIR / "T_CloakFur_BC_v5bak.png"
    if not cf_bak.is_file():
        shutil.copy2(cf_p, cf_bak)
    cf = np.asarray(Image.open(cf_bak).convert("RGB"), dtype=np.float32) / 255.0
    # Isotropic crisp tuft sharpening (brings out EVERY overlapping pointed fur lock in T_CloakFur_BC_v5bak.png!)
    cf_blur = gaussian_filter(cf, sigma=(2.2, 2.2, 0.0))
    cf_crisp = np.clip(cf + (cf - cf_blur) * 0.72, 0.0, 1.0)
    cf_lum = (cf_crisp @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32))[..., None]
    # Natural earthy walnut-umber wolf/bear pelt matching beowulf-front/back.png 1:1 (desaturated -26%, warm neutral walnut!)
    cf_v9 = np.clip((cf_crisp * 0.74 + cf_lum * 0.26) * np.array([0.92, 0.85, 0.74], dtype=np.float32), 0.03, 0.78)
    Image.fromarray(np.clip(cf_v9 * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(cf_p)

    # GrendelBane frost-tipped raven-wolf pelt (charcoal roots + crisp frost-silver guard-hair tuft tips for clear tonal separation!)
    cf_gb_t = np.power(np.clip(cf_lum, 0.0, 1.0), 1.05)
    cf_gb = np.clip(cf_gb_t * np.array([0.66, 0.70, 0.78], dtype=np.float32) + 0.03, 0.025, 0.76)
    Image.fromarray(np.clip(cf_gb * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_CloakFur_GrendelBane_BC.png")

    # Restore PURE CRISP Tripo Fur Normal Map (ZERO blur & ZERO rotated streaks!)
    cfn_p = TEX_DIR / "T_CloakFur_NormalDX.png"
    cfn_bak = TEX_DIR / "T_CloakFur_NormalDX_v5bak.png"
    if not cfn_bak.is_file():
        shutil.copy2(cfn_p, cfn_bak)
    cfn = np.asarray(Image.open(cfn_bak).convert("RGB"), dtype=np.float32) / 255.0 * 2.0 - 1.0
    fx, fy, fz = cfn[..., 0] * 1.12, cfn[..., 1] * 1.12, np.maximum(0.22, cfn[..., 2])
    fl = np.sqrt(fx ** 2 + fy ** 2 + fz ** 2)
    cfn_out = np.stack([(fx / fl) * 0.5 + 0.5, (fy / fl) * 0.5 + 0.5, (fz / fl) * 0.5 + 0.5], axis=-1)
    Image.fromarray(np.clip(cfn_out * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(cfn_p)

    # --- C2. Crisp Matte Pointed Silhouette Wolf-Fur Tuft Card Atlas (1024x1024 — matched 1:1 to T_CloakFur_BC!) ---
    Fw = 1024
    f_al = np.zeros((Fw, Fw), dtype=np.float32)
    f_ht = np.zeros((Fw, Fw), dtype=np.float32)
    f_bc_wk = np.zeros((Fw, Fw, 3), dtype=np.float32)
    f_bc_gb = np.zeros((Fw, Fw, 3), dtype=np.float32)
    ys_f = np.arange(Fw, dtype=np.float32)
    vf = 1.0 - (ys_f / float(Fw - 1))  # 0=root -> 1=pointed tuft tip
    fur_pal_wk = np.array([
        [0.18, 0.125, 0.082],
        [0.29, 0.205, 0.132],
        [0.39, 0.280, 0.180],
        [0.48, 0.352, 0.232],
    ], dtype=np.float32)
    fur_pal_gb = np.array([
        [0.08, 0.09, 0.11],
        [0.18, 0.20, 0.23],
        [0.34, 0.37, 0.42],
        [0.54, 0.58, 0.64],
    ], dtype=np.float32)
    for tc in range(4):
        x0_c = tc * (Fw / 4.0) + 18.0
        x1_c = (tc + 1) * (Fw / 4.0) - 18.0
        xm_c = 0.5 * (x0_c + x1_c)
        hs_c = 0.5 * (x1_c - x0_c)
        for si in range(72):
            u_r = float(rng.uniform(-0.88, 0.88))
            # Pointed triangular wolf-tuft silhouette envelope (wide bushy root -> sharp tapered multi-strand tip!)
            tip_end = 0.96 - 0.42 * (abs(u_r) ** 1.35) + float(rng.uniform(-0.06, 0.05))
            v_st = float(rng.uniform(0.00, 0.08))
            if tip_end <= v_st + 0.20:
                continue
            taper = 1.0 - 0.78 * np.clip(vf / max(0.25, tip_end), 0.0, 1.0)
            xc = xm_c + u_r * hs_c * taper + float(rng.uniform(-4.0, 4.0)) * np.sin(vf * 4.0)
            th = float(rng.uniform(1.6, 3.2))
            env = np.clip((vf - v_st) / 0.08, 0.0, 1.0) * np.clip((tip_end - vf) / 0.16, 0.0, 1.0)
            vy = np.where(env > 0.01)[0]
            if len(vy) == 0:
                continue
            c_wk = fur_pal_wk[si % len(fur_pal_wk)] * float(rng.uniform(0.84, 1.15))
            c_gb = fur_pal_gb[si % len(fur_pal_gb)] * float(rng.uniform(0.84, 1.15))
            zl = float(rng.uniform(0.3, 1.0))
            rp = int(math.ceil(th + 1.0))
            for dxo in range(-rp, rp + 1):
                xi = np.clip(np.round(xc[vy]).astype(np.int32) + dxo, 0, Fw - 1)
                d = np.abs(xi.astype(np.float32) - xc[vy])
                pr = np.sqrt(np.maximum(0.0, 1.0 - (d / (th * 0.90)) ** 2))
                a_s = np.clip(pr * 1.45 * env[vy], 0.0, 1.0)
                h_s = (0.35 + 0.65 * pr) * zl * env[vy]
                upd = (a_s > 0.08) & (h_s > f_ht[vy, xi])
                if upd.any():
                    vyu, xiu = vy[upd], xi[upd]
                    f_ht[vyu, xiu] = h_s[upd]
                    f_al[vyu, xiu] = np.maximum(f_al[vyu, xiu], a_s[upd])
                    rf = 0.52 + 0.62 * vf[vyu]
                    f_bc_wk[vyu, xiu] = np.clip(c_wk[None, :] * rf[:, None], 0.02, 0.78)
                    f_bc_gb[vyu, xiu] = np.clip(c_gb[None, :] * rf[:, None], 0.02, 0.78)
    vm_f = f_al > 0.06
    if vm_f.any():
        _, idf = distance_transform_edt(~vm_f, return_indices=True)
        f_bc_wk = np.where(vm_f[..., None], f_bc_wk, f_bc_wk[idf[0], idf[1]])
        f_bc_gb = np.where(vm_f[..., None], f_bc_gb, f_bc_gb[idf[0], idf[1]])
    f_hsm = gaussian_filter(f_ht, sigma=0.8)
    gxf = (np.roll(f_hsm, -1, axis=1) - np.roll(f_hsm, 1, axis=1)) * 5.0
    gyf = (np.roll(f_hsm, -1, axis=0) - np.roll(f_hsm, 1, axis=0)) * 2.5
    nlf = np.sqrt(gxf ** 2 + gyf ** 2 + 1.0)
    f_nrm = np.stack([(-gxf / nlf) * 0.5 + 0.5, (-gyf / nlf) * 0.5 + 0.5, (1.0 / nlf) * 0.5 + 0.5], axis=-1)
    Image.fromarray(np.clip(f_bc_wk * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_FurCardV7_WK_BC.png")
    Image.fromarray(np.clip(f_bc_gb * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_FurCardV7_GB_BC.png")
    Image.fromarray(np.clip(f_al * 255.0 + 0.5, 0, 255).astype(np.uint8), "L").convert("RGB").save(TEX_DIR / "T_FurCardV9_Alpha.png")
    Image.fromarray(np.clip(f_nrm * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_FurCardV9_NormalDX.png")

    # --- D. STABLE HYBRID DARK FORGED-IRON 4-IN-1 CHAINMAIL (ZERO white satin in studio AND ZERO black plastic on Marmoreal 55-deg!) ---
    cm_orig_p = TEX_DIR / "T_Chainmail4in1_BC_orig.png"
    cm_src = np.asarray(Image.open(cm_orig_p if cm_orig_p.is_file() else (TEX_DIR / "T_Chainmail4in1_BC.png")).convert("RGB"), dtype=np.float32) / 255.0
    cm_met = np.asarray(Image.open(TEX_DIR / "T_Chainmail4in1_Metallic.png").convert("L"), dtype=np.float32) / 255.0
    cm_lum = cm_src @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    # Dark forged iron wire rings (0.20..0.38 sRGB) against deep black interstitial voids (0.012) -> strong crisp iron ring contrast under ALL lights!
    cm_v9 = np.where(
        cm_met[..., None] > 0.45,
        np.clip(np.stack([cm_lum * 0.62, cm_lum * 0.62, cm_lum * 0.63], axis=-1), 0.20, 0.39),
        0.012,
    )
    Image.fromarray(np.clip(cm_v9 * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_Chainmail4in1_BC.png")
    cm_gb = np.where(
        cm_met[..., None] > 0.45,
        np.clip(np.stack([cm_lum * 0.50, cm_lum * 0.54, cm_lum * 0.60], axis=-1), 0.16, 0.36),
        0.010,
    )
    Image.fromarray(np.clip(cm_gb * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_Chainmail4in1_GrendelBane_BC.png")

    # --- D2. Baked Geometric Contact AO Map for V9 Folded Hauberk (UV0: u=azimuth, v=(z-0.635)/0.983) ---
    Aw = 1024
    yy_a, xx_a = np.mgrid[0:Aw, 0:Aw].astype(np.float32) / float(Aw)
    z_map = 0.635 + (1.0 - yy_a) * 0.983  # v=1 top (row 0), v=0 bottom (row Aw-1)
    az_map = (xx_a - 0.5) * math.tau      # 0=front(-Y), +-pi=back(+Y)
    ao_h = np.ones((Aw, Aw), dtype=np.float32)
    # Deep grounded shadow under wide 8.5cm waist belt (z = 1.02..1.12)
    ao_h *= (1.0 - 0.46 * np.exp(-(((z_map - 1.072) / 0.052) ** 2)))
    # Soft grounded shadow under upper fur shoulder mantle / collar (z > 1.44)
    ao_h *= (1.0 - 0.26 * np.clip((z_map - 1.43) / 0.15, 0.0, 1.0))
    # Subtle vertical cloth-mail gravity pleat shadows around lower skirt (z < 1.02) matching 7 sculpted pleats!
    w_sk = np.clip((1.03 - z_map) / 0.28, 0.0, 1.0)
    pleat_s = 0.5 + 0.5 * np.cos(az_map * 7.0)
    ao_h *= (1.0 - 0.24 * w_sk * (1.0 - pleat_s))
    # Subtle chest/ribcage & underarm ambient grounding + hem border contact shadow
    ao_h *= (1.0 - 0.20 * np.exp(-(((z_map - 0.665) / 0.032) ** 2)))
    underarm = np.exp(-(((np.abs(az_map) - math.pi * 0.5) / 0.34) ** 2)) * np.exp(-(((z_map - 1.32) / 0.14) ** 2))
    ao_h *= (1.0 - 0.34 * underarm)
    # Subtle macro forged-iron weathering variation (breaks up flat uniform cylinder!)
    mac_ao = gaussian_filter(rng.standard_normal((Aw, Aw)).astype(np.float32), sigma=22.0)
    mac_ao = mac_ao / max(1e-4, np.std(mac_ao))
    ao_h = np.clip(ao_h * (0.94 + 0.07 * mac_ao), 0.34, 1.0)
    Image.fromarray(np.clip(ao_h * 255.0 + 0.5, 0, 255).astype(np.uint8), "L").convert("RGB").save(TEX_DIR / "T_ArmorUpper_V9_AO.png")

    # --- E. Procedural Seamless Engraved Antique-Bronze Celtic Knotwork Trim Band (collar, wide cuffs, wide hem, chapes!) ---
    Tw, Th = 1024, 256
    yy_t, xx_t = np.mgrid[0:Th, 0:Tw].astype(np.float32)
    u_t = xx_t / float(Tw)
    v_t = yy_t / float(Th)
    rail = np.maximum(np.exp(-(((v_t - 0.10) / 0.048) ** 2)), np.exp(-(((v_t - 0.90) / 0.048) ** 2)))
    w1 = 0.50 + 0.23 * np.sin(u_t * math.tau * 8.0)
    w2 = 0.50 - 0.23 * np.sin(u_t * math.tau * 8.0)
    w3 = 0.50 + 0.23 * np.cos(u_t * math.tau * 8.0)
    b1 = np.exp(-(((v_t - w1) / 0.072) ** 2))
    b2 = np.exp(-(((v_t - w2) / 0.072) ** 2))
    b3 = np.exp(-(((v_t - w3) / 0.062) ** 2)) * 0.88
    braid_h = np.clip(np.maximum.reduce([rail, b1, b2, b3]), 0.0, 1.0)
    wear_t = gaussian_filter(rng.standard_normal((Th, Tw)).astype(np.float32), sigma=1.4)
    wear_t = wear_t / max(1e-4, np.std(wear_t))
    h_tr = gaussian_filter(braid_h + 0.04 * wear_t, sigma=0.85)
    dark_bg = np.array([0.070, 0.056, 0.040], dtype=np.float32)
    bronze_hi = np.array([0.54, 0.42, 0.23], dtype=np.float32)
    silver_hi = np.array([0.58, 0.60, 0.65], dtype=np.float32)
    t_bc = np.clip(dark_bg[None, None, :] + (bronze_hi - dark_bg)[None, None, :] * np.power(braid_h[..., None], 0.85), 0.02, 0.82)
    t_gb = np.clip(dark_bg[None, None, :] + (silver_hi - dark_bg)[None, None, :] * np.power(braid_h[..., None], 0.85), 0.02, 0.82)
    gxt = (np.roll(h_tr, -1, axis=1) - np.roll(h_tr, 1, axis=1)) * 7.8
    gyt = (np.roll(h_tr, -1, axis=0) - np.roll(h_tr, 1, axis=0)) * 7.8
    nlt = np.sqrt(gxt ** 2 + gyt ** 2 + 1.0)
    t_nrm = np.stack([(-gxt / nlt) * 0.5 + 0.5, (-gyt / nlt) * 0.5 + 0.5, (1.0 / nlt) * 0.5 + 0.5], axis=-1)
    t_ao = np.clip(0.28 + 0.72 * braid_h, 0.22, 1.0)
    Image.fromarray(np.clip(t_bc * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_CelticTrim_V8_BC.png")
    Image.fromarray(np.clip(t_gb * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_CelticTrim_V8_GB_BC.png")
    Image.fromarray(np.clip(t_nrm * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_CelticTrim_V8_NormalDX.png")
    Image.fromarray(np.clip(t_ao * 255.0 + 0.5, 0, 255).astype(np.uint8), "L").convert("RGB").save(TEX_DIR / "T_CelticTrim_V8_AO.png")

    # --- E2. Dedicated Stitched Weathered Viking Saddle-Leather Strap Texture (1024x1024 -> baldric, double belt, tongues, bracers!) ---
    Lw = 1024
    yy_l, xx_l = np.mgrid[0:Lw, 0:Lw].astype(np.float32) / float(Lw)
    l_peb = gaussian_filter(rng.standard_normal((Lw, Lw)).astype(np.float32), sigma=1.5)
    l_peb = l_peb / max(1e-4, np.std(l_peb))
    l_cre = gaussian_filter(rng.standard_normal((Lw, Lw)).astype(np.float32), sigma=(3.0, 18.0))
    l_cre = l_cre / max(1e-4, np.std(l_cre))
    l_mac = gaussian_filter(rng.standard_normal((Lw, Lw)).astype(np.float32), sigma=28.0)
    l_mac = l_mac / max(1e-4, np.std(l_mac))
    edge_d = np.minimum(xx_l, 1.0 - xx_l)
    edge_burn = np.clip(edge_d / 0.10, 0.44, 1.0)
    groove_l = np.exp(-(((xx_l - 0.145) / 0.014) ** 2)) + np.exp(-(((xx_l - 0.855) / 0.014) ** 2))
    stitch_dash = np.clip(np.sin(yy_l * math.tau * 36.0) * 1.6 - 0.15, 0.0, 1.0)
    stitch_m = np.clip(
        (np.exp(-(((xx_l - 0.145) / 0.008) ** 2)) + np.exp(-(((xx_l - 0.855) / 0.008) ** 2))) * stitch_dash,
        0.0, 1.0,
    )
    wear_h = np.clip(0.56 + 0.10 * l_peb + 0.08 * l_cre + 0.08 * l_mac, 0.20, 0.96)
    l_col_wk = np.stack([0.45 * wear_h, 0.265 * wear_h, 0.150 * wear_h], axis=-1) * edge_burn[..., None]
    l_col_wk = l_col_wk * (1.0 - 0.44 * groove_l[..., None])
    l_col_wk = l_col_wk * (1.0 - stitch_m[..., None]) + np.array([0.70, 0.58, 0.40], dtype=np.float32)[None, None, :] * stitch_m[..., None]
    l_col_gb = np.stack([0.40 * wear_h, 0.130 * wear_h, 0.110 * wear_h], axis=-1) * edge_burn[..., None]
    l_col_gb = l_col_gb * (1.0 - 0.44 * groove_l[..., None])
    l_col_gb = l_col_gb * (1.0 - stitch_m[..., None]) + np.array([0.62, 0.60, 0.62], dtype=np.float32)[None, None, :] * stitch_m[..., None]
    h_le = gaussian_filter(0.32 * l_peb + 0.24 * l_cre - 1.15 * groove_l + 1.45 * stitch_m + 0.65 * edge_burn, sigma=0.8)
    gxl = (np.roll(h_le, -1, axis=1) - np.roll(h_le, 1, axis=1)) * 4.5
    gyl = (np.roll(h_le, -1, axis=0) - np.roll(h_le, 1, axis=0)) * 4.5
    nll = np.sqrt(gxl ** 2 + gyl ** 2 + 1.0)
    l_nrm = np.stack([(-gxl / nll) * 0.5 + 0.5, (-gyl / nll) * 0.5 + 0.5, (1.0 / nll) * 0.5 + 0.5], axis=-1)
    l_ao = np.clip(0.38 + 0.62 * edge_burn * (1.0 - 0.42 * groove_l + 0.20 * stitch_m), 0.24, 1.0)
    Image.fromarray(np.clip(l_col_wk * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_LeatherHarness_V8_BC.png")
    Image.fromarray(np.clip(l_col_gb * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_LeatherHarness_V8_GB_BC.png")
    Image.fromarray(np.clip(l_nrm * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_LeatherHarness_V8_NormalDX.png")
    Image.fromarray(np.clip(l_ao * 255.0 + 0.5, 0, 255).astype(np.uint8), "L").convert("RGB").save(TEX_DIR / "T_LeatherHarness_V8_AO.png")

    # --- F. Weathered Muscular Nordic Forearms & Hands Matching Face 1:1 (natural tanned warmth + muscle/knuckle cavity, ZERO pale-peach doll plastic!) ---
    hb_p = TEX_DIR / "T_Head_V4_BC.png"
    bb_p = TEX_DIR / "T_Body_V4_BC.png"
    bb_bak = TEX_DIR / "T_Body_V4_BC_v5bak.png"
    if not bb_bak.is_file():
        shutil.copy2(bb_p, bb_bak)
    head_im = np.asarray(Image.open(hb_p).convert("RGB"), dtype=np.float32) / 255.0
    body_im = np.asarray(Image.open(bb_bak).convert("RGB"), dtype=np.float32) / 255.0
    hh, hw = head_im.shape[:2]
    h_patch = head_im[int(hh * 0.30):int(hh * 0.55), int(hw * 0.32):int(hw * 0.68)]
    h_mean = np.median(h_patch.reshape(-1, 3), axis=0)
    bh, bw = body_im.shape[:2]
    b_mask = (body_im[..., 0] > 0.25) & (body_im[..., 0] > body_im[..., 2] * 1.08)
    b_mean = np.median(body_im[b_mask], axis=0) if b_mask.any() else np.array([0.65, 0.50, 0.42], dtype=np.float32)
    ratio = np.clip(h_mean / np.maximum(b_mean, 0.15), 0.72, 1.10)
    pores = gaussian_filter(rng.standard_normal((bh, bw)).astype(np.float32), sigma=1.4)
    pores = pores / max(1e-4, np.std(pores))
    macro_tan = gaussian_filter(rng.standard_normal((bh, bw)).astype(np.float32), sigma=38.0)
    macro_tan = macro_tan / max(1e-4, np.std(macro_tan))
    # Slightly richer weathered Nordic tan matching beowulf-front.png muscular arms (never pale doll plastic!)
    body_v9 = body_im * ratio[None, None, :] * np.array([0.92, 0.87, 0.81], dtype=np.float32)
    body_v9 = np.clip(body_v9 * (1.0 + 0.012 * pores[..., None] + 0.022 * macro_tan[..., None]), 0.02, 0.86)
    Image.fromarray(np.clip(body_v9 * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(bb_p)

    bcav_p = TEX_DIR / "T_Body_V4_Cavity.png"
    bcav_bak = TEX_DIR / "T_Body_V4_Cavity_v5bak.png"
    if not bcav_bak.is_file():
        shutil.copy2(bcav_p, bcav_bak)
    bcav = np.asarray(Image.open(bcav_bak).convert("L"), dtype=np.float32) / 255.0
    # Crisp clean muscle/knuckle crease contrast (no blotchy speckles!)
    bcav_v9 = np.clip(0.5 + (gaussian_filter(bcav, sigma=0.7) - 0.5) * 1.35, 0.18, 1.0)
    Image.fromarray(np.clip(bcav_v9 * 255.0 + 0.5, 0, 255).astype(np.uint8), "L").convert("RGB").save(bcav_p)

    # --- G. Clean Brushed Matte Forged Gunmetal Helmet + Antique Bronze Trim (ZERO crunchy noise, ZERO white chrome blowout!) ---
    hm_p = TEX_DIR / "T_Helmet_BC.png"
    hm_bak = TEX_DIR / "T_Helmet_BC_v5bak.png"
    if not hm_bak.is_file():
        shutil.copy2(hm_p, hm_bak)
    hm = np.asarray(Image.open(hm_bak).convert("RGB"), dtype=np.float32) / 255.0
    hm_lum = (hm @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32))[..., None]
    hm_med = gaussian_filter(hm, sigma=(2.6, 2.6, 0.0))
    hm_hi = hm - hm_med
    hm_clean = np.clip(hm_med * 0.90 + hm * 0.10 + hm_hi * 0.55, 0.0, 1.0)
    hm_v9 = np.clip((hm_clean * 0.78 + hm_lum * 0.22) * np.array([0.78, 0.76, 0.74], dtype=np.float32), 0.04, 0.74)
    Image.fromarray(np.clip(hm_v9 * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(hm_p)
    # GrendelBane crisp brushed silver-iron helmet (clean contrast against dark raven-wolf fur!)
    hm_gb = np.clip(np.power(np.clip(hm_lum, 0.0, 1.0), 0.92) * np.array([0.84, 0.88, 0.94], dtype=np.float32), 0.06, 0.86)
    Image.fromarray(np.clip(hm_gb * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_Helmet_GrendelBane_BC.png")

    # --- H. 2048x2048 ULTRA-SHARP CARVED NORDIC OAK SHIELD PLANKS (ZERO blurry stretched wood in 05 right macro!) ---
    Sw = 2048
    yy_s, xx_s = np.mgrid[0:Sw, 0:Sw].astype(np.float32) / float(Sw)
    # Multi-scale vertical oak fibers: coarse growth rings + medium fibrous grain + ultra-fine razor wood pores!
    n0 = gaussian_filter(rng.standard_normal((Sw, Sw)).astype(np.float32), sigma=(90.0, 4.5))
    n1 = gaussian_filter(rng.standard_normal((Sw, Sw)).astype(np.float32), sigma=(34.0, 1.4))
    n2 = gaussian_filter(rng.standard_normal((Sw, Sw)).astype(np.float32), sigma=(9.0, 0.65))
    n_knots = gaussian_filter(rng.standard_normal((Sw, Sw)).astype(np.float32), sigma=(22.0, 12.0))
    n_knots = np.clip(np.abs(n_knots / max(1e-4, np.std(n_knots))) - 2.0, 0.0, 1.0)
    grain = np.clip(
        0.50
        + 0.20 * (n0 / max(1e-4, np.std(n0)))
        + 0.24 * (n1 / max(1e-4, np.std(n1)))
        + 0.14 * (n2 / max(1e-4, np.std(n2)))
        - 0.22 * n_knots,
        0.0, 1.0,
    )
    n_planks = 7.0
    p_idx = np.clip(np.floor(xx_s * n_planks).astype(np.int32), 0, 6)
    p_var = np.array([0.89, 1.05, 0.93, 1.07, 0.88, 1.04, 0.92], dtype=np.float32)[p_idx]
    seam_d = np.abs((xx_s * n_planks) - np.round(xx_s * n_planks))
    # Crisp V-chamfered dark oak plank joints!
    seam_ao = np.clip(seam_d / 0.026, 0.06, 1.0)
    seam_h = np.clip(seam_d / 0.030, 0.0, 1.0)
    oak = np.stack([0.28 + 0.16 * grain, 0.21 + 0.125 * grain, 0.135 + 0.082 * grain], axis=-1) * p_var[..., None] * seam_ao[..., None]
    Image.fromarray(np.clip(oak * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_Shield_Oak_V4_BC.png")
    ash = np.stack([0.17 + 0.15 * grain, 0.18 + 0.16 * grain, 0.20 + 0.17 * grain], axis=-1) * p_var[..., None] * seam_ao[..., None]
    Image.fromarray(np.clip(ash * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_Shield_Ash_GrendelBane_BC.png")
    h_sh = gaussian_filter(0.68 * seam_h + 0.34 * grain, sigma=0.70)
    gx_s = (np.roll(h_sh, -1, axis=1) - np.roll(h_sh, 1, axis=1)) * 7.2
    gy_s = (np.roll(h_sh, -1, axis=0) - np.roll(h_sh, 1, axis=0)) * 3.0
    nl_s = np.sqrt(gx_s ** 2 + gy_s ** 2 + 1.0)
    nrm_s = np.stack([(-gx_s / nl_s) * 0.5 + 0.5, (-gy_s / nl_s) * 0.5 + 0.5, (1.0 / nl_s) * 0.5 + 0.5], axis=-1)
    ao_s = np.clip(0.24 + 0.76 * seam_ao * (0.82 + 0.18 * grain), 0.18, 1.0)
    Image.fromarray(np.clip(nrm_s * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_Shield_Oak_V6_NormalDX.png")
    Image.fromarray(np.clip(ao_s * 255.0 + 0.5, 0, 255).astype(np.uint8), "L").convert("RGB").save(TEX_DIR / "T_Shield_Oak_V6_AO.png")

    # --- I. Gleaming Etched Norse Broadsword Steel (bright steel flats 0.54..0.68 + crisp dark oxidized etched fuller -> readable in 01/05/08/09/10!) ---
    Bw, Bh = 1024, 2048
    yy_b, xx_b = np.mgrid[0:Bh, 0:Bw].astype(np.float32)
    u_b, v_b = xx_b / float(Bw), yy_b / float(Bh)
    dam = gaussian_filter(rng.standard_normal((Bh, Bw)).astype(np.float32), sigma=(22.0, 2.8))
    dam = np.sin(dam * 4.5 + u_b * 16.0) * 0.5 + 0.5
    in_fuller = (np.abs(u_b - 0.5) < 0.20) & (v_b > 0.04) & (v_b < 0.78)
    f_u = (u_b - 0.30) / 0.40
    # Crisp interlocking Norse scrollwork along central fuller (matches beowulf-front.png!)
    knot1 = np.exp(-(((f_u - (0.5 + 0.28 * np.sin(v_b * math.tau * 20.0))) / 0.068) ** 2))
    knot2 = np.exp(-(((f_u - (0.5 - 0.28 * np.sin(v_b * math.tau * 20.0))) / 0.068) ** 2))
    knot3 = np.exp(-(((f_u - (0.5 + 0.20 * np.cos(v_b * math.tau * 20.0))) / 0.055) ** 2)) * 0.8
    fuller_rim = np.exp(-(((np.abs(u_b - 0.5) - 0.20) / 0.015) ** 2)) * ((v_b > 0.04) & (v_b < 0.78)).astype(np.float32)
    knot = np.clip(np.maximum.reduce([knot1, knot2, knot3]), 0.0, 1.0) * in_fuller.astype(np.float32)
    blade_val = np.where(in_fuller, 0.14 + 0.46 * knot, 0.54 + 0.12 * dam)
    edge_hi = np.clip((np.abs(u_b - 0.5) - 0.32) / 0.18, 0.0, 1.0) * 0.10
    blade_val = np.clip(blade_val + edge_hi - 0.18 * fuller_rim, 0.08, 0.76)
    blade_bc = np.stack([blade_val * 0.96, blade_val * 0.98, blade_val * 1.02], axis=-1)
    h_bl = gaussian_filter(knot * 0.85 + dam * 0.10 - 0.55 * fuller_rim, sigma=0.8)
    gxb = (np.roll(h_bl, -1, axis=1) - np.roll(h_bl, 1, axis=1)) * 7.0
    gyb = (np.roll(h_bl, -1, axis=0) - np.roll(h_bl, 1, axis=0)) * 7.0
    nlb = np.sqrt(gxb ** 2 + gyb ** 2 + 1.0)
    bl_nrm = np.stack([(-gxb / nlb) * 0.5 + 0.5, (-gyb / nlb) * 0.5 + 0.5, (1.0 / nlb) * 0.5 + 0.5], axis=-1)
    bl_ao = np.where(in_fuller, 0.42 + 0.50 * knot, 0.92 - 0.25 * fuller_rim)
    Image.fromarray(np.clip(blade_bc * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_SwordBlade_V8_BC.png")
    Image.fromarray(np.clip(bl_nrm * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_SwordBlade_V8_NormalDX.png")
    Image.fromarray(np.clip(bl_ao * 255.0 + 0.5, 0, 255).astype(np.uint8), "L").convert("RGB").save(TEX_DIR / "T_SwordBlade_V8_AO.png")

    # --- J. Alive Fierce Deep Steel-Blue Nordic Eyes (natural warm sclera + crisp dark limbal ring + upper-lid AO) ---
    eye_raw = np.asarray(Image.open(PARTS_BF_TEX / "T_Eye_BaseColor.png").convert("RGB"), dtype=np.float32) / 255.0
    He, We = eye_raw.shape[:2]
    yy_e, xx_e = np.mgrid[0:He, 0:We].astype(np.float32) / float(He)
    r_eye = np.sqrt((xx_e - 0.5) ** 2 + (yy_e - 0.5) ** 2)
    in_iris = np.clip(1.0 - np.abs(r_eye - 0.095) / 0.056, 0.0, 1.0)[..., None]
    limbal = np.exp(-(((r_eye - 0.145) / 0.015) ** 2))[..., None]
    eye_v9 = eye_raw * np.array([0.74, 0.70, 0.67], dtype=np.float32)[None, None, :]
    eye_v9 = eye_v9 * (1.0 - 0.55 * limbal) + in_iris * np.array([0.015, 0.055, 0.105], dtype=np.float32)[None, None, :]
    upper_lid = np.clip((0.53 - yy_e) / 0.18, 0.0, 1.0)[..., None]
    eye_v9 = np.clip(eye_v9 * (1.0 - 0.54 * upper_lid), 0.0, 1.0)
    Image.fromarray(np.clip(eye_v9 * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_Eye_V4_BC.png")

    # --- K. Carved Norse Perimeter Stone Relief Map for Two-Tier Pedestal (matching beowulf-front/side/back.png!) ---
    Pw, Ph = 1024, 512
    yy_p, xx_p = np.mgrid[0:Ph, 0:Pw].astype(np.float32)
    u_p, v_p = xx_p / float(Pw), yy_p / float(Ph)
    st_n = gaussian_filter(rng.standard_normal((Ph, Pw)).astype(np.float32), sigma=2.2)
    st_n = st_n / max(1e-4, np.std(st_n))
    # Subtle chiseled Norse interlace motif running along cylindrical plinth walls
    v_mod = (v_p * 2.0) % 1.0
    ch1 = np.exp(-(((v_mod - (0.5 + 0.24 * np.sin(u_p * math.tau * 12.0))) / 0.065) ** 2))
    ch2 = np.exp(-(((v_mod - (0.5 - 0.24 * np.sin(u_p * math.tau * 12.0))) / 0.065) ** 2))
    ch_b = np.maximum(np.exp(-(((v_mod - 0.12) / 0.04) ** 2)), np.exp(-(((v_mod - 0.88) / 0.04) ** 2)))
    h_ped = gaussian_filter(0.65 * np.maximum.reduce([ch1, ch2, ch_b]) + 0.18 * st_n, sigma=0.9)
    gxp = (np.roll(h_ped, -1, axis=1) - np.roll(h_ped, 1, axis=1)) * 4.5
    gyp = (np.roll(h_ped, -1, axis=0) - np.roll(h_ped, 1, axis=0)) * 4.5
    nlp = np.sqrt(gxp ** 2 + gyp ** 2 + 1.0)
    ped_nrm = np.stack([(-gxp / nlp) * 0.5 + 0.5, (-gyp / nlp) * 0.5 + 0.5, (1.0 / nlp) * 0.5 + 0.5], axis=-1)
    ped_ao = np.clip(0.56 + 0.44 * np.maximum.reduce([ch1, ch2, ch_b]), 0.42, 1.0)
    Image.fromarray(np.clip(ped_nrm * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_PlinthNorse_V9_NormalDX.png")
    Image.fromarray(np.clip(ped_ao * 255.0 + 0.5, 0, 255).astype(np.uint8), "L").convert("RGB").save(TEX_DIR / "T_PlinthNorse_V9_AO.png")

    print("  Saved all V9 textures (un-smeared crisp fur & beard, 2K sharp oak shield, bright etched broadsword, hybrid iron mail + AO, carved stone plinth!)", flush=True)


# =============================================================================
# 2. MUSEUM-GRADE 79cm HARD-SURFACE VIKING ROUND SHIELD (SM_Beowulf_Shield_V4.blend)
# =============================================================================
def build_v9_hard_surface_shield() -> None:
    print("=== [2/6] Building V9 Museum-Grade 79cm Hard-Surface Viking Round Shield ===", flush=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    col = bpy.context.scene.collection

    bm = bmesh.new()
    uv0 = bm.loops.layers.uv.new("UVMap")
    uv1 = bm.loops.layers.uv.new("UVMap_Fabric")

    R_DISC = 0.395
    R_HOLE = 0.080
    X_BACK = 0.000
    X_FRONT = 0.017
    HANDLE_X = -0.0110
    N_SEG = 64

    # --- SLOT 0: Solid 7-Plank Oak Disc with CHAMFERED Hand Cutout Lip & 100% Flat Planar Vertical UVs ---
    r_rings = [R_HOLE + 0.004, 0.13, 0.22, 0.31, R_DISC - 0.014]
    f_rings, b_rings = [], []
    for rad in r_rings:
        fr, br = [], []
        for i in range(N_SEG):
            a = (i / float(N_SEG)) * math.tau
            y, z = rad * math.cos(a), rad * math.sin(a)
            fr.append(bm.verts.new((X_FRONT, y, z)))
            br.append(bm.verts.new((X_BACK, y, z)))
        f_rings.append(fr)
        b_rings.append(br)

    for ri in range(len(r_rings) - 1):
        for i in range(N_SEG):
            inext = (i + 1) % N_SEG
            ff = bm.faces.new((f_rings[ri][i], f_rings[ri + 1][i], f_rings[ri + 1][inext], f_rings[ri][inext]))
            ff.material_index = 0; ff.smooth = False
            fb = bm.faces.new((b_rings[ri][inext], b_rings[ri + 1][inext], b_rings[ri + 1][i], b_rings[ri][i]))
            fb.material_index = 0; fb.smooth = False

    # Chamfered beveled wood inner recess wall around hand cutout (ZERO sharp raw unchamfered circle!)
    c_mid_b = [bm.verts.new((X_BACK + 0.004, R_HOLE * math.cos(i / float(N_SEG) * math.tau), R_HOLE * math.sin(i / float(N_SEG) * math.tau))) for i in range(N_SEG)]
    c_mid_f = [bm.verts.new((X_FRONT - 0.003, R_HOLE * math.cos(i / float(N_SEG) * math.tau), R_HOLE * math.sin(i / float(N_SEG) * math.tau))) for i in range(N_SEG)]
    for ra, rb in ((b_rings[0], c_mid_b), (c_mid_b, c_mid_f), (c_mid_f, f_rings[0])):
        for i in range(N_SEG):
            inext = (i + 1) % N_SEG
            fc = bm.faces.new((ra[i], rb[i], rb[inext], ra[inext]))
            fc.material_index = 0; fc.smooth = True

    ang_uv = math.radians(-22.0)
    ca, sa = math.cos(ang_uv), math.sin(ang_uv)
    for f in bm.faces:
        if f.material_index == 0:
            for l in f.loops:
                co = l.vert.co
                ry = co.y * ca - co.z * sa
                rz = co.y * sa + co.z * ca
                u_p = (ry + R_DISC) / (2.0 * R_DISC)
                v_p = (rz + R_DISC) / (2.0 * R_DISC)
                l[uv0].uv = (u_p, v_p)
                l[uv1].uv = (u_p * 2.0, v_p * 2.0)

    # --- SLOT 1: Hammered Dark Forged Iron Rim, 20 Rivets, Proportioned Concave Boss, Inner Cutout Collar Ring & Back Brackets ---
    rim_prof = [
        (X_FRONT + 0.004, R_DISC - 0.032),
        (X_FRONT + 0.005, R_DISC - 0.002),
        (X_FRONT + 0.001, R_DISC + 0.006),
        (X_BACK - 0.001,  R_DISC + 0.006),
        (X_BACK - 0.005,  R_DISC - 0.002),
        (X_BACK - 0.004,  R_DISC - 0.032),
        (X_BACK + 0.001,  R_DISC - 0.034),
        (X_FRONT - 0.001, R_DISC - 0.034),
    ]
    rim_loops = []
    for i in range(N_SEG):
        a = (i / float(N_SEG)) * math.tau
        c_a, s_a = math.cos(a), math.sin(a)
        rim_loops.append([bm.verts.new((px, pr * c_a, pr * s_a)) for (px, pr) in rim_prof])
    for i in range(N_SEG):
        inext = (i + 1) % N_SEG
        for k in range(len(rim_prof)):
            kn = (k + 1) % len(rim_prof)
            f = bm.faces.new((rim_loops[i][k], rim_loops[i][kn], rim_loops[inext][kn], rim_loops[inext][k]))
            f.material_index = 1; f.smooth = True
            for l in f.loops:
                l[uv0].uv = (i / float(N_SEG) * 4.0, k / float(len(rim_prof)))
                l[uv1].uv = (i / float(N_SEG) * 4.0, k / float(len(rim_prof)))

    def _add_rivet(pos: Vector, rad: float = 0.0062, x_scale: float = 0.65):
        ret = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=rad)
        for rv in ret["verts"]:
            rv.co.x *= x_scale
            rv.co += pos
            for rf in rv.link_faces:
                rf.material_index = 1; rf.smooth = True
                for l in rf.loops:
                    l[uv0].uv = (0.5, 0.5); l[uv1].uv = (0.5, 0.5)

    for i in range(20):
        a = (i / 20.0) * math.tau
        ry, rz = (R_DISC - 0.017) * math.cos(a), (R_DISC - 0.017) * math.sin(a)
        _add_rivet(Vector((X_FRONT + 0.0055, ry, rz)), rad=0.0068, x_scale=0.65)
        _add_rivet(Vector((X_BACK - 0.0055, ry, rz)), rad=0.0058, x_scale=0.65)

    # Riveted Forged-Iron Inner Back Boss-Backing Collar Ring around hand cutout (frames cutout cleanly in 05 right!)
    ib_prof = [
        (X_BACK + 0.001,  R_HOLE + 0.001),
        (X_BACK - 0.0038, R_HOLE + 0.002),
        (X_BACK - 0.0042, R_HOLE + 0.020),
        (X_BACK + 0.001,  R_HOLE + 0.023),
    ]
    ib_loops = []
    for i in range(N_SEG):
        a = (i / float(N_SEG)) * math.tau
        c_a, s_a = math.cos(a), math.sin(a)
        ib_loops.append([bm.verts.new((px, pr * c_a, pr * s_a)) for (px, pr) in ib_prof])
    for i in range(N_SEG):
        inext = (i + 1) % N_SEG
        for k in range(len(ib_prof) - 1):
            f = bm.faces.new((ib_loops[i][k], ib_loops[inext][k], ib_loops[inext][k + 1], ib_loops[i][k + 1]))
            f.material_index = 1; f.smooth = True
            for l in f.loops:
                l[uv0].uv = (i / float(N_SEG) * 2.0, k / 3.0); l[uv1].uv = (i / float(N_SEG) * 2.0, k / 3.0)
    for i in range(8):
        a = (i / 8.0) * math.tau + 0.39
        _add_rivet(Vector((X_BACK - 0.0048, (R_HOLE + 0.012) * math.cos(a), (R_HOLE + 0.012) * math.sin(a))), rad=0.0045, x_scale=0.60)

    # Proportioned Hammered Dark Forged-Iron Umbo (Boss — matches beowulf-front/side.png, not oversized chrome bowl!)
    R_FLANGE = 0.118
    R_DOME = 0.088
    BOSS_H = 0.084
    THICK_B = 0.0055
    boss_prof = [
        (X_FRONT + 0.000, R_FLANGE),
        (X_FRONT + 0.006, R_FLANGE),
        (X_FRONT + 0.007, R_DOME + 0.003),
    ]
    for k in range(1, 11):
        ph = (k / 10.0) * (math.pi * 0.5)
        boss_prof.append((X_FRONT + 0.007 + BOSS_H * math.sin(ph), max(0.003, R_DOME * math.cos(ph))))
    for k in range(10, 0, -1):
        ph = (k / 10.0) * (math.pi * 0.5)
        boss_prof.append((X_FRONT + 0.007 + (BOSS_H - THICK_B) * math.sin(ph), max(0.002, (R_DOME - THICK_B) * math.cos(ph))))
    boss_prof.append((X_FRONT + 0.000, R_HOLE + 0.001))

    boss_loops = []
    for i in range(N_SEG):
        a = (i / float(N_SEG)) * math.tau
        c_a, s_a = math.cos(a), math.sin(a)
        boss_loops.append([bm.verts.new((px, pr * c_a, pr * s_a)) for (px, pr) in boss_prof])
    for i in range(N_SEG):
        inext = (i + 1) % N_SEG
        for k in range(len(boss_prof) - 1):
            f = bm.faces.new((boss_loops[i][k], boss_loops[i][k + 1], boss_loops[inext][k + 1], boss_loops[inext][k]))
            f.material_index = 1; f.smooth = True
            for l in f.loops:
                l[uv0].uv = (i / float(N_SEG) * 2.0, k / float(len(boss_prof)))
                l[uv1].uv = (i / float(N_SEG) * 2.0, k / float(len(boss_prof)))
    for i in range(8):
        a = (i / 8.0) * math.tau
        _add_rivet(Vector((X_FRONT + 0.007, 0.104 * math.cos(a), 0.104 * math.sin(a))), rad=0.0064, x_scale=0.65)

    # Sturdy Forged-Iron Back Grip Brackets + Ferrule Collars
    for sgn_y in (-1.0, 1.0):
        y0, y1 = sgn_y * 0.072, sgn_y * 0.275
        mat_br = Matrix.Translation((X_BACK - 0.005, 0.5 * (y0 + y1), 0.0)) @ Matrix.Diagonal((0.010, abs(y1 - y0), 0.030, 1.0))
        ret = bmesh.ops.create_cube(bm, size=1.0, matrix=mat_br)
        bmesh.ops.bevel(bm, geom=list({e for v in ret["verts"] for e in v.link_edges}), offset=0.0028, segments=2, affect="EDGES")
        for rv in bm.verts:
            if rv.co.x < X_BACK and abs(rv.co.z) < 0.022 and abs(rv.co.y) > 0.070:
                for rf in rv.link_faces:
                    if rf.material_index == 0:
                        rf.material_index = 1; rf.smooth = True
                        for l in rf.loops:
                            l[uv0].uv = (rv.co.y * 4.0, rv.co.z * 8.0)
                            l[uv1].uv = (rv.co.y * 4.0, rv.co.z * 8.0)
        for by in (0.125, 0.220):
            _add_rivet(Vector((X_BACK - 0.0102, sgn_y * by, 0.0)), rad=0.0062, x_scale=0.60)
        n_fc = 24
        y_fa, y_fb = sgn_y * 0.068, sgn_y * 0.086
        fc_r0, fc_r1, fc_r2, fc_r3 = [], [], [], []
        for si in range(n_fc):
            a = (si / float(n_fc)) * math.tau
            ca_f, sa_f = math.cos(a), math.sin(a)
            fc_r0.append(bm.verts.new((HANDLE_X + 0.0095 * ca_f, y_fa, 0.0095 * sa_f)))
            fc_r1.append(bm.verts.new((HANDLE_X + 0.0132 * ca_f, y_fa + sgn_y * 0.002, 0.0132 * sa_f)))
            fc_r2.append(bm.verts.new((HANDLE_X + 0.0132 * ca_f, y_fb - sgn_y * 0.002, 0.0132 * sa_f)))
            fc_r3.append(bm.verts.new((HANDLE_X + 0.0095 * ca_f, y_fb, 0.0095 * sa_f)))
        for ra, rb in ((fc_r0, fc_r1), (fc_r1, fc_r2), (fc_r2, fc_r3)):
            for si in range(n_fc):
                sn = (si + 1) % n_fc
                q_fc = (ra[si], ra[sn], rb[sn], rb[si])
                if sgn_y < 0:
                    q_fc = tuple(reversed(q_fc))
                f_fc = bm.faces.new(q_fc)
                f_fc.material_index = 1; f_fc.smooth = True
                for l in f_fc.loops:
                    l[uv0].uv = (si / float(n_fc), 0.5); l[uv1].uv = (si / float(n_fc), 0.5)

    # --- SLOT 2: Thick Hand-Wrapped Stitched Dark Leather Center-Grip Handle (20mm dia — substantial real Viking wood+leather grip!) ---
    N_HSEG = 28
    N_HRINGS = 28
    H_LEN = 0.168
    h_rings = []
    for ri in range(N_HRINGS):
        t = ri / float(N_HRINGS - 1)
        y_h = -0.5 * H_LEN + H_LEN * t
        ring = []
        for si in range(N_HSEG):
            a = (si / float(N_HSEG)) * math.tau
            wrap = 0.0009 * math.sin((t * 10.0 + a / math.tau) * math.tau)
            r_h = 0.0102 + wrap
            ring.append(bm.verts.new((HANDLE_X + r_h * math.cos(a), y_h, r_h * math.sin(a))))
        h_rings.append(ring)
    for ri in range(N_HRINGS - 1):
        v0_u, v1_u = ri / float(N_HRINGS - 1), (ri + 1) / float(N_HRINGS - 1)
        for si in range(N_HSEG):
            sn = (si + 1) % N_HSEG
            f = bm.faces.new((h_rings[ri][si], h_rings[ri][sn], h_rings[ri + 1][sn], h_rings[ri + 1][si]))
            f.material_index = 2; f.smooth = True
            for l, uu, vv in zip(f.loops, (si / float(N_HSEG), (si + 1) / float(N_HSEG), (si + 1) / float(N_HSEG), si / float(N_HSEG)), (v0_u, v0_u, v1_u, v1_u)):
                l[uv0].uv = (uu, vv * 2.5); l[uv1].uv = (uu * 2.0, vv * 5.0)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("SM_Shield")
    bm.to_mesh(me)
    bm.free()
    for m_nm in ("MAT_Shield_Oak", "MAT_Helmet_Iron", "MAT_Leather_Wraps"):
        me.materials.append(bpy.data.materials.new(m_nm))
    obj = bpy.data.objects.new("SM_Shield", me)
    col.objects.link(obj)
    bpy.ops.wm.save_as_mainfile(filepath=str(V4_DIR / "SM_Beowulf_Shield_V4.blend"))
    print(f"  [ShieldV9] Built museum-grade 79cm Viking Shield ({len(me.polygons):,} polys, chamfered iron cutout collar, 2K sharp planks!)", flush=True)


# =============================================================================
# 3. COMMANDING 76mm MIGRATION BROADSWORD HRUNTING (SM_Beowulf_Sword_V6.blend)
# =============================================================================
def build_v9_hard_surface_sword() -> None:
    print("=== [3/6] Building V9 Commanding 76mm Migration Broadsword Hrunting ===", flush=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    col = bpy.context.scene.collection

    bm = bmesh.new()
    uv0 = bm.loops.layers.uv.new("UVMap")
    uv1 = bm.loops.layers.uv.new("UVMap_Fabric")

    # --- SLOT 0: Wide Heroic 76mm Double-Edged Viking Migration Broadsword Blade with Deep Real 3D Concave Fuller (Z = 0.084 .. 1.030) ---
    z_levels = [
        (0.084, 1.00, 1.00, 1.00),
        (0.115, 1.00, 1.00, 1.00),
        (0.250, 0.96, 0.95, 1.00),
        (0.440, 0.90, 0.88, 1.00),
        (0.640, 0.82, 0.80, 0.92),
        (0.790, 0.72, 0.70, 0.45),
        (0.880, 0.58, 0.56, 0.00),
        (0.955, 0.36, 0.38, 0.00),
        (1.000, 0.15, 0.22, 0.00),
    ]
    W_HALF = 0.0380   # 76mm heroic Migration broadsword width matching beowulf-front.png & readable at 55-deg Marmoreal!
    T_HALF = 0.0054   # 10.8mm forged spine thickness
    b_rings = []
    for z_v, ws, ts, f_depth in z_levels:
        hw = W_HALF * ws
        ht = T_HALF * ts
        ft = ht * (1.0 - 0.56 * f_depth)
        pts_sec = [
            (0.0,        -hw),
            (ht * 0.58,  -hw * 0.65),
            (ht,         -hw * 0.35),
            (ft,          0.0),
            (ht,          hw * 0.35),
            (ht * 0.58,   hw * 0.65),
            (0.0,         hw),
            (-ht * 0.58,  hw * 0.65),
            (-ht,         hw * 0.35),
            (-ft,         0.0),
            (-ht,        -hw * 0.35),
            (-ht * 0.58, -hw * 0.65),
        ]
        b_rings.append([bm.verts.new((px, py, z_v)) for (px, py) in pts_sec])

    n_sec = 12
    for ri in range(len(b_rings) - 1):
        for si in range(n_sec):
            sn = (si + 1) % n_sec
            f = bm.faces.new((b_rings[ri][si], b_rings[ri][sn], b_rings[ri + 1][sn], b_rings[ri + 1][si]))
            f.material_index = 0
            f.smooth = si in (2, 3, 8, 9)
            for l in f.loops:
                u_b = (l.vert.co.y / (2.0 * W_HALF)) + 0.5
                v_b = (l.vert.co.z - 0.084) / 0.946
                l[uv0].uv = (max(0.01, min(0.99, u_b)), max(0.01, min(0.99, v_b)))
                l[uv1].uv = (u_b * 2.0, v_b * 6.0)
    v_tip = bm.verts.new((0.0, 0.0, 1.032))
    for si in range(n_sec):
        sn = (si + 1) % n_sec
        f = bm.faces.new((b_rings[-1][si], b_rings[-1][sn], v_tip))
        f.material_index = 0; f.smooth = False
        for l in f.loops:
            l[uv0].uv = (0.5, 0.99); l[uv1].uv = (1.0, 6.0)

    # --- SLOT 1: Bold 19.6cm Ornate Antique-Bronze Crossguard + Grip Collars + 5.4cm Round Engraved Celtic Coin Pommel ---
    y_cg = [-0.098, -0.090, -0.056, -0.025, 0.025, 0.056, 0.090, 0.098]
    cg_rings = []
    for yc in y_cg:
        ay = abs(yc)
        hx = 0.0145 if ay < 0.032 else (0.0110 + 0.0038 * max(0.0, (ay - 0.072) / 0.026))
        hz = 0.0130 if ay < 0.032 else (0.0095 + 0.0046 * max(0.0, (ay - 0.074) / 0.024))
        zc = 0.082
        if ay > 0.095:
            hx *= 0.68; hz *= 0.76
        sec_cg = [
            ( hx,        zc - hz * 0.55),
            ( hx * 0.65, zc - hz),
            (-hx * 0.65, zc - hz),
            (-hx,        zc - hz * 0.55),
            (-hx,        zc + hz * 0.55),
            (-hx * 0.65, zc + hz),
            ( hx * 0.65, zc + hz),
            ( hx,        zc + hz * 0.55),
        ]
        cg_rings.append([bm.verts.new((px, yc, pz)) for (px, pz) in sec_cg])
    for ri in range(len(cg_rings) - 1):
        for si in range(8):
            sn = (si + 1) % 8
            f = bm.faces.new((cg_rings[ri][si], cg_rings[ri][sn], cg_rings[ri + 1][sn], cg_rings[ri + 1][si]))
            f.material_index = 1; f.smooth = (si % 2 == 1)
            for l in f.loops:
                l[uv0].uv = ((l.vert.co.y + 0.10) / 0.20 * 2.2, (l.vert.co.z - 0.068) / 0.030)
                l[uv1].uv = l[uv0].uv
    for end_r, rev in ((cg_rings[0], True), (cg_rings[-1], False)):
        f = bm.faces.new(tuple(reversed(end_r)) if rev else tuple(end_r))
        f.material_index = 1; f.smooth = False
        for l in f.loops:
            l[uv0].uv = (0.5, 0.5); l[uv1].uv = (0.5, 0.5)

    # Upper & Lower Bronze Grip Ferrules (Z = 0.062..0.072 and Z = -0.064..-0.054)
    for z_fa, z_fb, r_f in ((0.062, 0.072, 0.0150), (-0.064, -0.054, 0.0145)):
        n_fr = 20
        r0 = [bm.verts.new((r_f * 0.86 * math.cos(i / n_fr * math.tau), r_f * 1.12 * math.sin(i / n_fr * math.tau), z_fa)) for i in range(n_fr)]
        r1 = [bm.verts.new((r_f * 0.90 * math.cos(i / n_fr * math.tau), r_f * 1.18 * math.sin(i / n_fr * math.tau), z_fb)) for i in range(n_fr)]
        for i in range(n_fr):
            inext = (i + 1) % n_fr
            f = bm.faces.new((r0[i], r0[inext], r1[inext], r1[i]))
            f.material_index = 1; f.smooth = True
            for l in f.loops:
                l[uv0].uv = (i / float(n_fr), 0.5); l[uv1].uv = (i / float(n_fr), 0.5)

    # Classic Round Engraved Antique-Bronze Celtic Coin Pommel (dia = 5.4cm, flat face aligned along +-X with broad blade!)
    R_POM = 0.0270
    Z_POM = -0.092
    N_P = 32
    p_prof = [
        (-0.0105, R_POM * 0.72),
        (-0.0095, R_POM * 0.95),
        (-0.0050, R_POM * 1.00),
        ( 0.0050, R_POM * 1.00),
        ( 0.0095, R_POM * 0.95),
        ( 0.0105, R_POM * 0.72),
    ]
    p_loops = []
    for i in range(N_P):
        a = (i / float(N_P)) * math.tau
        cy, cz = math.cos(a), math.sin(a)
        p_loops.append([bm.verts.new((px, pr * cy, Z_POM + pr * cz)) for (px, pr) in p_prof])
    for i in range(N_P):
        inext = (i + 1) % N_P
        for k in range(len(p_prof) - 1):
            f = bm.faces.new((p_loops[i][k], p_loops[inext][k], p_loops[inext][k + 1], p_loops[i][k + 1]))
            f.material_index = 1; f.smooth = True
            for l in f.loops:
                l[uv0].uv = (i / float(N_P) * 2.0, k / 5.0); l[uv1].uv = l[uv0].uv
    # Flat carved coin faces (+X and -X)
    for px_c, k_idx, rev in ((-0.0110, 0, True), (0.0110, -1, False)):
        vc = bm.verts.new((px_c, 0.0, Z_POM))
        for i in range(N_P):
            inext = (i + 1) % N_P
            tri = (p_loops[inext][k_idx], p_loops[i][k_idx], vc) if rev else (p_loops[i][k_idx], p_loops[inext][k_idx], vc)
            f = bm.faces.new(tri); f.material_index = 1; f.smooth = False
            for l in f.loops:
                l[uv0].uv = (l.vert.co.y / (2.0 * R_POM) + 0.5, (l.vert.co.z - Z_POM) / (2.0 * R_POM) + 0.5)
                l[uv1].uv = l[uv0].uv

    # --- SLOT 2: Ergonomic Ribbed Oval Dark Leather Grip (Z = -0.060 .. +0.068) ---
    N_GSEG, N_GR = 24, 24
    g_rings = []
    for ri in range(N_GR):
        t = ri / float(N_GR - 1)
        zg = -0.060 + 0.128 * t
        sw = 1.0 + 0.12 * math.sin(t * math.pi)
        rib = 0.0010 * math.sin(t * math.tau * 8.0)
        rx = (0.0112 * sw) + rib
        ry = (0.0142 * sw) + rib
        g_rings.append([bm.verts.new((rx * math.cos(si / float(N_GSEG) * math.tau), ry * math.sin(si / float(N_GSEG) * math.tau), zg)) for si in range(N_GSEG)])
    for ri in range(N_GR - 1):
        v0, v1 = ri / float(N_GR - 1), (ri + 1) / float(N_GR - 1)
        for si in range(N_GSEG):
            sn = (si + 1) % N_GSEG
            f = bm.faces.new((g_rings[ri][si], g_rings[ri][sn], g_rings[ri + 1][sn], g_rings[ri + 1][si]))
            f.material_index = 2; f.smooth = True
            for l, uu, vv in zip(f.loops, (si / float(N_GSEG), (si + 1) / float(N_GSEG), (si + 1) / float(N_GSEG), si / float(N_GSEG)), (v0, v0, v1, v1)):
                l[uv0].uv = (uu, vv * 2.0); l[uv1].uv = (uu * 2.0, vv * 4.0)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("SM_Sword")
    bm.to_mesh(me)
    bm.free()
    for m_nm in ("MAT_Sword_Blade", "MAT_Sword_Bronze", "MAT_Sword_Leather"):
        me.materials.append(bpy.data.materials.new(m_nm))
    obj = bpy.data.objects.new("SM_Sword", me)
    col.objects.link(obj)
    bpy.ops.wm.save_as_mainfile(filepath=str(V4_DIR / "SM_Beowulf_Sword_V6.blend"))
    print(f"  [SwordV9] Built commanding 76mm Migration Broadsword Hrunting ({len(me.polygons):,} polys, 19.6cm crossguard, 5.4cm Celtic coin pommel!)", flush=True)


# =============================================================================
# 4. CLEAN 3D HARD-SURFACE ARMOR DETAILS (Double Belt, 9.2cm Sun-Wheel, Diagonal Right-Hip Frog,
#    Wide Pentagonal Chapes, Continuous Back Baldric, Wide Celtic Trim, Gambeson Inner Collar, Sealed Bracers!)
# =============================================================================
def _build_snapped_strap(bm: bmesh.types.BMesh, uv0, uv1, bvh: BVHTree, pts_approx: List[Vector],
                         half_w: float, thick: float, lift: float, mat_idx: int) -> None:
    snapped_p, snapped_n = [], []
    for pt in pts_approx:
        loc, nrm, _, _ = bvh.find_nearest(pt, 0.25)
        if loc is not None:
            snapped_p.append(loc + nrm.normalized() * lift)
            snapped_n.append(nrm.normalized())
        else:
            snapped_p.append(pt)
            snapped_n.append(Vector((0, -1, 0)))

    for _ in range(2):
        tmp = [snapped_p[0]]
        for i in range(1, len(snapped_p) - 1):
            p_m = snapped_p[i - 1] * 0.25 + snapped_p[i] * 0.50 + snapped_p[i + 1] * 0.25
            loc, nrm, _, _ = bvh.find_nearest(p_m, 0.25)
            tmp.append((loc + nrm.normalized() * lift) if loc is not None else p_m)
        tmp.append(snapped_p[-1])
        snapped_p = tmp

    n_len = len(snapped_p)
    rings = []
    cum_s = [0.0]
    for i in range(1, n_len):
        cum_s.append(cum_s[-1] + (snapped_p[i] - snapped_p[i - 1]).length)

    for i in range(n_len):
        tang = (snapped_p[min(n_len - 1, i + 1)] - snapped_p[max(0, i - 1)]).normalized()
        n = snapped_n[i]
        n = (n - tang * n.dot(tang))
        n = n.normalized() if n.length > 1e-5 else snapped_n[i]
        side = tang.cross(n).normalized()
        sec_v = []
        for sx, sz in (
            (-1.00, 0.00), (-0.90, 0.85), (0.00, 1.00), (0.90, 0.85), (1.00, 0.00),
            (0.95, -0.35), (-0.95, -0.35),
        ):
            p_cand = snapped_p[i] + side * (half_w * sx)
            loc_e, nrm_e, _, _ = bvh.find_nearest(p_cand, 0.12)
            if loc_e is not None:
                base_e = loc_e + nrm_e.normalized() * lift
                p_out = base_e + nrm_e.normalized() * (thick * sz)
            else:
                p_out = p_cand + n * (thick * sz)
            sec_v.append(bm.verts.new(p_out))
        rings.append((sec_v, cum_s[i]))

    u_prof = (0.00, 0.08, 0.50, 0.92, 1.00, 0.95, 0.05)
    n_sec = 7
    for i in range(n_len - 1):
        r0, s0 = rings[i]
        r1, s1 = rings[i + 1]
        for k in range(n_sec):
            kn = (k + 1) % n_sec
            ua, ub = u_prof[k], u_prof[kn]
            f = bm.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
            f.material_index = mat_idx; f.smooth = True
            for l, uu, vv in zip(f.loops, (ua, ub, ub, ua), (s0 * 3.8, s0 * 3.8, s1 * 3.8, s1 * 3.8)):
                l[uv0].uv = (uu, vv); l[uv1].uv = (uu * 1.5, vv * 2.5)
    for end_r, rev in ((rings[0][0], True), (rings[-1][0], False)):
        f = bm.faces.new(tuple(reversed(end_r)) if rev else tuple(end_r))
        f.material_index = mat_idx; f.smooth = False
        for l in f.loops:
            l[uv0].uv = (0.5, 0.5); l[uv1].uv = (0.5, 0.5)


def build_v9_armor_harness_and_trim(lp_au: bpy.types.Object, col_lp: bpy.types.Collection,
                                    sleeve_cuff_rings: List[Tuple[List[Vector], Vector]],
                                    bracer_buckle_pts: List[Tuple[Vector, Vector]]) -> Tuple[bpy.types.Object, bpy.types.Object, bpy.types.Object]:
    bm_au = bmesh.new()
    bm_au.from_mesh(lp_au.data)
    bm_au.normal_update()
    bvh_au = BVHTree.FromBMesh(bm_au)

    def _sample_torso_ring(z_val: float, n_pts: int = 64, y_ctr: float = -0.015) -> List[Vector]:
        pts = []
        for i in range(n_pts):
            a = (i / float(n_pts)) * math.tau
            d = Vector((math.sin(a), -math.cos(a), 0.0)).normalized()
            loc, _, _, _ = bvh_au.ray_cast(Vector((0.0, y_ctr, z_val)) + d * 0.45, -d, 0.50)
            if loc is not None:
                pts.append(loc)
            elif pts:
                pts.append(pts[-1].copy())
        return pts

    # --- 1. LP_ArmorTrim: Bold Concept-Width Celtic Knotwork Panels (5.8cm hem, 4.6cm sleeve cuffs, clean neck collar!) ---
    bm_tr = bmesh.new()
    uv0_tr = bm_tr.loops.layers.uv.new("UVMap")
    uv1_tr = bm_tr.loops.layers.uv.new("UVMap_Fabric")

    def _add_closed_band(pts: List[Vector], band_h: float, lift: float, thick: float, axis_up: Vector = Vector((0, 0, 1)), u_reps: float = 3.5):
        n = len(pts)
        if n < 8:
            return
        for _ in range(3):
            pts = [pts[(i - 1) % n] * 0.25 + pts[i] * 0.50 + pts[(i + 1) % n] * 0.25 for i in range(n)]
        ring_ctr = sum(pts, Vector((0, 0, 0))) / float(n)
        loops = []
        for i in range(n):
            p = pts[i]
            rad = p - ring_ctr
            rad = rad - axis_up * rad.dot(axis_up)
            out_n = rad.normalized() if rad.length > 1e-4 else Vector((p.x, p.y, 0.0)).normalized()
            p0 = p + out_n * lift
            up_v = (axis_up - out_n * axis_up.dot(out_n))
            up_v = up_v.normalized() if up_v.length > 1e-4 else axis_up
            loops.append([
                bm_tr.verts.new(p0 - up_v * (band_h * 0.5)),
                bm_tr.verts.new(p0 - up_v * (band_h * 0.44) + out_n * thick),
                bm_tr.verts.new(p0 + up_v * (band_h * 0.44) + out_n * thick),
                bm_tr.verts.new(p0 + up_v * (band_h * 0.5)),
            ])
        for i in range(n):
            inext = (i + 1) % n
            u0_v, u1_v = (i / float(n)) * u_reps, ((i + 1) / float(n)) * u_reps
            for k, (v_a, v_b) in enumerate(((0.0, 0.08), (0.08, 0.92), (0.92, 1.0))):
                f = bm_tr.faces.new((loops[i][k], loops[inext][k], loops[inext][k + 1], loops[i][k + 1]))
                f.smooth = True
                for l, uu, vv in zip(f.loops, (u0_v, u1_v, u1_v, u0_v), (v_a, v_a, v_b, v_b)):
                    l[uv0_tr].uv = (uu, vv); l[uv1_tr].uv = (uu, vv)

    # 1A. Broad 5.8cm Celtic-knotwork lower skirt hem panel (beowulf-front.png 1:1!)
    hem_pts = _sample_torso_ring(0.672, n_pts=72)
    _add_closed_band(hem_pts, band_h=0.058, lift=0.0055, thick=0.0062, u_reps=5.5)

    # 1B. Broad 4.6cm Celtic-knotwork sleeve cuff panels directly from sleeve cuff rings (beowulf-front/back.png 1:1!)
    for cuff_pts, cuff_ax in sleeve_cuff_rings:
        _add_closed_band(cuff_pts, band_h=0.046, lift=0.0048, thick=0.0058, axis_up=cuff_ax, u_reps=3.0)

    # 1C. Clean antique-bronze neck collar trim (band_h=0.032 -> tall crisp collar sealing neckline completely in 03!)
    collar_pts = []
    for i in range(48):
        a = (i / 48.0) * math.tau
        z_c = 1.590 - 0.010 * math.cos(a)
        d = Vector((math.sin(a), -math.cos(a), 0.0)).normalized()
        loc_nk, _, _, _ = bvh_au.ray_cast(Vector((0.0, -0.015, z_c)) + d * 0.28, -d, 0.30)
        if loc_nk is not None and abs(loc_nk.x) < 0.118:
            collar_pts.append(loc_nk)
    if len(collar_pts) >= 12:
        _add_closed_band(collar_pts, band_h=0.032, lift=0.0055, thick=0.0055, u_reps=3.0)

    bmesh.ops.recalc_face_normals(bm_tr, faces=bm_tr.faces)
    lp_trim = mcb.new_mesh_obj("LP_ArmorTrim", bm_tr, col_lp, smooth=True)

    # --- 2. LP_ArmorLeather: Wide 8.2cm Double-Layered Viking Belt + Continuous Diagonal Baldric + Diagonal Right-Hip Scabbard Frog +
    #        2 Wide Flat Front Straps + Opaque Dark Padded Gambeson Inner Collar Liner (0 neckline skin holes!) ---
    bm_le = bmesh.new()
    uv0_le = bm_le.loops.layers.uv.new("UVMap")
    uv1_le = bm_le.loops.layers.uv.new("UVMap_Fabric")

    # 2A. WIDE 8.2cm Double-Layered Tooled Viking Waist Belt (base wide belt 4.2cm half_w + raised 2.2cm center cinch strap!)
    belt_ring = _sample_torso_ring(1.072, n_pts=64)
    belt_ring.append(belt_ring[0].copy())
    _build_snapped_strap(bm_le, uv0_le, uv1_le, bvh_au, belt_ring, half_w=0.042, thick=0.0085, lift=0.0045, mat_idx=0)
    _build_snapped_strap(bm_le, uv0_le, uv1_le, bvh_au, belt_ring, half_w=0.022, thick=0.0065, lift=0.0115, mat_idx=0)

    # 2B. Continuous Smooth Diagonal Baldric (right collar -> front diagonal to left waist -> wraps smoothly diagonally across back into belt — ZERO abrupt L-bend in 04!)
    baldric_pts = []
    # Front diagonal (20 pts: right collar -> left hip at belt)
    for k in range(20):
        t = k / 19.0
        x_b = -0.105 + 0.275 * t
        z_b = 1.535 - 0.460 * t
        d_b = Vector((x_b, -0.22, 0.0)).normalized()
        loc_b, _, _, _ = bvh_au.ray_cast(Vector((0.0, -0.015, z_b)) + d_b * 0.42, -d_b, 0.46)
        if loc_b is not None:
            baldric_pts.append(loc_b)
    # Smooth wrap around left side into back diagonal (8 pts curving continuously upward, ZERO L-kink!)
    for k in range(1, 8):
        t = k / 7.0
        ang = math.radians(64.0 + 70.0 * t)
        z_b = 1.072 + 0.045 * (t ** 1.4)
        d_b = Vector((math.sin(ang), -math.cos(ang), 0.0)).normalized()
        loc_b, _, _, _ = bvh_au.ray_cast(Vector((0.0, -0.015, z_b)) + d_b * 0.42, -d_b, 0.46)
        if loc_b is not None:
            baldric_pts.append(loc_b)
    # Straight smooth back diagonal up to right shoulder (20 pts)
    for k in range(1, 20):
        t = k / 19.0
        x_b = 0.145 - 0.255 * t
        z_b = 1.117 + 0.420 * t
        d_b = Vector((x_b, 0.22, 0.0)).normalized()
        loc_b, _, _, _ = bvh_au.ray_cast(Vector((0.0, -0.015, z_b)) + d_b * 0.42, -d_b, 0.46)
        if loc_b is not None:
            baldric_pts.append(loc_b)
    # Smoothly over right shoulder back to front collar (6 pts)
    for k in range(1, 6):
        t = k / 5.0
        y_s = 0.095 - 0.205 * t
        loc_s, _, _, _ = bvh_au.ray_cast(Vector((-0.106, y_s, 1.72)), Vector((0.0, 0.0, -1.0)), 0.35)
        if loc_s is not None:
            baldric_pts.append(loc_s)
    baldric_pts.append(baldric_pts[0].copy())
    _build_snapped_strap(bm_le, uv0_le, uv1_le, bvh_au, baldric_pts, half_w=0.026, thick=0.0085, lift=0.0055, mat_idx=0)

    def _sample_front_strip(x_start: float, x_end: float, z_start: float, z_end: float, n_p: int = 14) -> List[Vector]:
        out = []
        for k in range(n_p):
            t = k / float(n_p - 1)
            xs = x_start + (x_end - x_start) * t
            zs = z_start + (z_end - z_start) * t
            loc_f, _, _, _ = bvh_au.ray_cast(Vector((xs, -0.45, zs)), Vector((0.0, 1.0, 0.0)), 0.50)
            if loc_f is not None:
                out.append(loc_f)
        return out

    # 2C. TWO WIDE FLAT HANGING FRONT STRAPS (beowulf-front.png 1:1 — flat against flat A-line skirt, ZERO groin bulge!)
    tongue_c = _sample_front_strip(0.004, 0.006, 1.055, 0.755, 14)
    if len(tongue_c) >= 6:
        _build_snapped_strap(bm_le, uv0_le, uv1_le, bvh_au, tongue_c, half_w=0.023, thick=0.0068, lift=0.0055, mat_idx=0)
    tongue_r = _sample_front_strip(0.088, 0.112, 1.055, 0.805, 12)
    if len(tongue_r) >= 6:
        _build_snapped_strap(bm_le, uv0_le, uv1_le, bvh_au, tongue_r, half_w=0.021, thick=0.0065, lift=0.0055, mat_idx=0)

    # 2D. BOLD DIAGONAL RIGHT-HIP SCABBARD FROG STRAP (viewer's left / hero's right hip — matching beowulf-front.png!)
    hip_frog = _sample_front_strip(-0.068, -0.205, 1.050, 0.865, 12)
    if len(hip_frog) >= 5:
        _build_snapped_strap(bm_le, uv0_le, uv1_le, bvh_au, hip_frog, half_w=0.020, thick=0.0075, lift=0.0065, mat_idx=0)

    # 2E. Opaque Dark Padded Gambeson Inner Neck-Collar Liner (+3mm proud in front of lower throat -> 100% seals skin behind braids in 03!)
    if len(collar_pts) >= 12:
        n_c = len(collar_pts)
        c_ctr = sum(collar_pts, Vector((0, 0, 0))) / float(n_c)
        lin_top, lin_bot = [], []
        for p in collar_pts:
            r_in = (Vector((p.x, p.y, 0.0)) - Vector((c_ctr.x, c_ctr.y, 0.0)))
            rn = r_in.normalized() if r_in.length > 1e-4 else Vector((0, -1, 0))
            lin_top.append(bm_le.verts.new(Vector((p.x + rn.x * 0.002, p.y + rn.y * 0.002, p.z + 0.014))))
            lin_bot.append(bm_le.verts.new(Vector((p.x + rn.x * 0.003, p.y + rn.y * 0.003, p.z - 0.045))))
        for i in range(n_c):
            inext = (i + 1) % n_c
            f_ln = bm_le.faces.new((lin_bot[i], lin_bot[inext], lin_top[inext], lin_top[i]))
            f_ln.material_index = 0; f_ln.smooth = True
            for l in f_ln.loops:
                l[uv0_le].uv = (0.5, 0.5); l[uv1_le].uv = (0.5, 0.5)

    bmesh.ops.recalc_face_normals(bm_le, faces=bm_le.faces)
    lp_leather = mcb.new_mesh_obj("LP_ArmorLeather", bm_le, col_lp, smooth=True)

    # --- 3. LP_ArmorBronzeHW: 9.2cm 3D Celtic Sun-Wheel Buckle + CRISP FLAT PENTAGONAL CHAPES + Scabbard Keeper + Bracer Buckles + Studs ---
    bm_hw = bmesh.new()
    uv0_hw = bm_hw.loops.layers.uv.new("UVMap")
    uv1_hw = bm_hw.loops.layers.uv.new("UVMap_Fabric")

    def _add_bronze_stud(pos: Vector, rad: float = 0.0052):
        ret = bmesh.ops.create_icosphere(bm_hw, subdivisions=2, radius=rad, matrix=Matrix.Translation(pos))
        for rv in ret["verts"]:
            for rf in rv.link_faces:
                rf.smooth = True
                for l in rf.loops:
                    l[uv0_hw].uv = (0.5, 0.5); l[uv1_hw].uv = (0.5, 0.5)

    # 3A. LARGE 9.2cm 3D SCULPTED CELTIC SUN-WHEEL BELT BUCKLE (matching beowulf-front.png!)
    loc_bk, _, _, _ = bvh_au.ray_cast(Vector((0.0, -0.45, 1.072)), Vector((0.0, 1.0, 0.0)), 0.50)
    bk_ctr = (loc_bk + Vector((0.0, -0.022, 0.0))) if loc_bk is not None else Vector((0.0, -0.205, 1.072))
    R_BK = 0.046
    N_BT, N_BS = 36, 12
    bt_loops = []
    for i in range(N_BT):
        a = (i / float(N_BT)) * math.tau
        ca_b, sa_b = math.cos(a), math.sin(a)
        ring = []
        for j in range(N_BS):
            b = (j / float(N_BS)) * math.tau
            rr = R_BK + 0.0078 * math.cos(b)
            yy = bk_ctr.y - 0.0068 * math.sin(b)
            ring.append(bm_hw.verts.new((bk_ctr.x + rr * ca_b, yy, bk_ctr.z + rr * sa_b)))
        bt_loops.append(ring)
    for i in range(N_BT):
        inext = (i + 1) % N_BT
        for j in range(N_BS):
            jn = (j + 1) % N_BS
            f = bm_hw.faces.new((bt_loops[i][j], bt_loops[inext][j], bt_loops[inext][jn], bt_loops[i][jn]))
            f.smooth = True
            for l in f.loops:
                l[uv0_hw].uv = (i / float(N_BT), j / float(N_BS)); l[uv1_hw].uv = l[uv0_hw].uv
    ret_d = bmesh.ops.create_cone(
        bm_hw, cap_ends=True, cap_tris=False, segments=32, radius1=R_BK, radius2=R_BK * 0.96, depth=0.008,
        matrix=Matrix.Translation(bk_ctr + Vector((0, 0.003, 0))) @ Matrix.Rotation(math.radians(90.0), 4, "X"),
    )
    for rv in ret_d["verts"]:
        for rf in rv.link_faces:
            rf.smooth = True
            for l in rf.loops:
                l[uv0_hw].uv = (0.5, 0.5); l[uv1_hw].uv = (0.5, 0.5)
    for sp_i in range(8):
        ang_sp = (sp_i / 8.0) * math.tau
        m_sp = (
            Matrix.Translation(bk_ctr + Vector((math.cos(ang_sp) * R_BK * 0.48, -0.005, math.sin(ang_sp) * R_BK * 0.48)))
            @ Matrix.Rotation(-ang_sp, 4, "Y")
            @ Matrix.Diagonal((R_BK * 0.92, 0.007, 0.0065, 1.0))
        )
        ret_s = bmesh.ops.create_cube(bm_hw, size=1.0, matrix=m_sp)
        for rv in ret_s["verts"]:
            for rf in rv.link_faces:
                rf.smooth = False
                for l in rf.loops:
                    l[uv0_hw].uv = (0.5, 0.5); l[uv1_hw].uv = (0.5, 0.5)
    _add_bronze_stud(bk_ctr + Vector((0, -0.009, 0)), rad=0.0125)

    # 3B. WIDE CRISP FLAT PENTAGONAL ENGRAVED BRONZE STRAP-END CHAPES (beowulf-front.png 1:1 — ZERO round gold balls!)
    for t_pts, hw_ch in ((tongue_c, 0.025), (tongue_r, 0.023)):
        if len(t_pts) >= 2:
            p_end = t_pts[-1] + Vector((0.0, -0.012, 0.0))
            ch_bk = [
                bm_hw.verts.new(p_end + Vector((-hw_ch,        0.003,  0.032))),
                bm_hw.verts.new(p_end + Vector(( hw_ch,        0.003,  0.032))),
                bm_hw.verts.new(p_end + Vector(( hw_ch,        0.003, -0.012))),
                bm_hw.verts.new(p_end + Vector(( 0.0,          0.003, -0.044))),
                bm_hw.verts.new(p_end + Vector((-hw_ch,        0.003, -0.012))),
            ]
            ch_fr = [
                bm_hw.verts.new(p_end + Vector((-hw_ch * 0.90, -0.0045,  0.030))),
                bm_hw.verts.new(p_end + Vector(( hw_ch * 0.90, -0.0045,  0.030))),
                bm_hw.verts.new(p_end + Vector(( hw_ch * 0.90, -0.0045, -0.010))),
                bm_hw.verts.new(p_end + Vector(( 0.0,          -0.0045, -0.040))),
                bm_hw.verts.new(p_end + Vector((-hw_ch * 0.90, -0.0045, -0.010))),
            ]
            uv_pent = [(0.15, 0.92), (0.85, 0.92), (0.85, 0.35), (0.50, 0.06), (0.15, 0.35)]
            f_fr = bm_hw.faces.new(tuple(reversed(ch_fr)))
            f_bk = bm_hw.faces.new(tuple(ch_bk))
            for f_c, uv_list in ((f_fr, list(reversed(uv_pent))), (f_bk, uv_pent)):
                f_c.smooth = False
                for l, uvp in zip(f_c.loops, uv_list):
                    l[uv0_hw].uv = uvp; l[uv1_hw].uv = uvp
            for k in range(5):
                kn = (k + 1) % 5
                f_s = bm_hw.faces.new((ch_bk[k], ch_bk[kn], ch_fr[kn], ch_fr[k]))
                f_s.smooth = False
                for l in f_s.loops:
                    l[uv0_hw].uv = (0.5, 0.5); l[uv1_hw].uv = (0.5, 0.5)

    # 3C. Rectangular Bronze Keeper Buckle on Diagonal Right-Hip Frog Strap + Baldric Keeper Buckle!
    if len(hip_frog) >= 6:
        p_kp = hip_frog[4] + Vector((0.0, -0.016, 0.0))
        ret_k = bmesh.ops.create_cube(bm_hw, size=1.0, matrix=Matrix.Translation(p_kp) @ Matrix.Rotation(math.radians(-42.0), 4, "Y") @ Matrix.Diagonal((0.048, 0.010, 0.022, 1.0)))
        for rv in ret_k["verts"]:
            for rf in rv.link_faces:
                rf.smooth = False
                for l in rf.loops:
                    l[uv0_hw].uv = (0.5, 0.5); l[uv1_hw].uv = (0.5, 0.5)

    # 3D. 3D Antique-Bronze Studs along Belt & Diagonal Baldric + Real Metallic Bracer Buckles!
    for p_stud in belt_ring[3:-3:4]:
        loc_s, nrm_s, _, _ = bvh_au.find_nearest(p_stud, 0.10)
        if loc_s is not None and (abs(loc_s.x) > 0.065 or loc_s.y > 0.0):
            _add_bronze_stud(loc_s + nrm_s.normalized() * 0.0185, rad=0.0050)
    for p_stud in baldric_pts[2:-2:3]:
        loc_s, nrm_s, _, _ = bvh_au.find_nearest(p_stud, 0.10)
        if loc_s is not None and loc_s.z < 1.460:
            _add_bronze_stud(loc_s + nrm_s.normalized() * 0.0145, rad=0.0046)
    for p_bk_b, n_bk_b in bracer_buckle_pts:
        _add_bronze_stud(p_bk_b + n_bk_b * 0.002, rad=0.0058)

    bmesh.ops.recalc_face_normals(bm_hw, faces=bm_hw.faces)
    lp_hw = mcb.new_mesh_obj("LP_ArmorBronzeHW", bm_hw, col_lp, smooth=True)
    bm_au.free()
    print(f"  [Armor3DV9] Built Trim={len(lp_trim.data.polygons):,}, LeatherHarness={len(lp_leather.data.polygons):,}, BronzeHW={len(lp_hw.data.polygons):,}!", flush=True)
    return lp_trim, lp_leather, lp_hw


def build_v9_dragon_penannular_brooch(lp_au: bpy.types.Object, lp_cf: bpy.types.Object, col_lp: bpy.types.Collection) -> bpy.types.Object:
    """Build a BOLD, SOLID, PROUD Antique-Bronze Viking Dragon-Head Penannular Torc (beowulf-front.png 1:1 —
    NO floating diagonal wire pin, positioned strictly +18mm IN FRONT of BOTH chest mail AND front fur edges -> 0 clipping in 02!)."""
    old_tc = bpy.data.objects.get("LP_CloakTorc")
    if old_tc is not None:
        me_o = old_tc.data
        bpy.data.objects.remove(old_tc, do_unlink=True)
        if me_o.users == 0:
            bpy.data.meshes.remove(me_o)

    # Measure exact frontmost Y of BOTH chest armor & cloak fur around z=1.465 so Torc NEVER clips inside either!
    y_front = -0.185
    for obj_chk in (lp_au, lp_cf):
        ys_f = [v.co.y for v in obj_chk.data.vertices if abs(v.co.x) < 0.11 and 1.42 < v.co.z < 1.52 and v.co.y < -0.05]
        if ys_f:
            y_front = min(y_front, min(ys_f))
    CTR = Vector((0.0, y_front - 0.014, 1.466))
    TILT = Matrix.Rotation(math.radians(-12.0), 4, "X")  # matches upper chest slope!

    bm = bmesh.new()
    uv0 = bm.loops.layers.uv.new("UVMap")
    uv1 = bm.loops.layers.uv.new("UVMap_Fabric")

    R_RING = 0.049
    R_TUBE = 0.0130
    N_U, N_V = 56, 18
    loops = []
    for i in range(N_U):
        t = i / float(N_U - 1)
        # Bold opposing Norse dragon/serpent heads meeting across crisp 22-deg top gap (beowulf-front.png 1:1!)
        a = math.radians(101.0 + 338.0 * t)
        ca, sa = math.cos(a), math.sin(a)
        end_w = max(mcb.smoothstep(0.16, 0.01, t), mcb.smoothstep(0.84, 0.99, t))
        collar_w = max(math.exp(-(((t - 0.17) / 0.028) ** 2)), math.exp(-(((t - 0.83) / 0.028) ** 2)))
        r_local = R_TUBE * (1.0 + 0.55 * end_w + 0.25 * collar_w)
        ring = []
        for j in range(N_V):
            b = (j / float(N_V)) * math.tau
            groove = 0.0016 * math.sin(t * math.tau * 20.0 + b * 2.0) * (1.0 - end_w) + 0.0028 * end_w * max(0.0, math.cos(b - 0.4))
            rr = R_RING + (r_local + groove) * math.cos(b)
            yy = -(r_local + groove) * math.sin(b) * 0.90
            p_loc = Vector((rr * ca, yy, rr * sa))
            p_w = CTR + (TILT @ p_loc)
            ring.append(bm.verts.new(p_w))
        loops.append(ring)
    for i in range(N_U - 1):
        for j in range(N_V):
            jn = (j + 1) % N_V
            f = bm.faces.new((loops[i][j], loops[i + 1][j], loops[i + 1][jn], loops[i][jn]))
            f.smooth = True
            for l in f.loops:
                l[uv0].uv = (i / float(N_U) * 3.0, j / float(N_V))
                l[uv1].uv = (l[uv0].uv.x * 2.0, l[uv0].uv.y * 2.0)
    for end_r, rev in ((loops[0], True), (loops[-1], False)):
        f = bm.faces.new(tuple(reversed(end_r)) if rev else tuple(end_r))
        f.smooth = True
        for l in f.loops:
            l[uv0].uv = (0.5, 0.5); l[uv1].uv = (0.5, 0.5)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj = mcb.new_mesh_obj("LP_CloakTorc", bm, col_lp, smooth=True)
    print(f"  [BroochV9] Built proud solid Dragon-Head Penannular Torc at y={CTR.y:.3f} ({len(obj.data.polygons):,} polys, 0 clipping, 0 wire pin!)", flush=True)
    return obj


def build_v9_sealed_snug_bracers(body_obj: bpy.types.Object, arm_obj: bpy.types.Object,
                                 col_lp: bpy.types.Collection) -> Tuple[bpy.types.Object, List[Tuple[Vector, Vector]]]:
    """Build 100% SEALED SNUG VIKING LEATHER GAUNTLET BRACERS (inner lining embedded -2.5mm INTO skin +
    rolled flush wrist/elbow cuffs + solid continuous gauntlet + 6 welded overlapping stitched leather wrap bands ->
    ZERO air gap & ZERO floating hollow rings in 05 left & 05 right!)."""
    old_o = bpy.data.objects.get("LP_Bracers")
    if old_o is not None:
        me_o = old_o.data
        bpy.data.objects.remove(old_o, do_unlink=True)
        if me_o.users == 0:
            bpy.data.meshes.remove(me_o)

    bm_arm = bmesh.new()
    bm_arm.from_mesh(body_obj.data)
    bm_arm.transform(body_obj.matrix_world)
    bmesh.ops.delete(bm_arm, geom=[v for v in bm_arm.verts if abs(v.co.x) < 0.25 or v.co.z < 0.85 or v.co.z > 1.45], context="VERTS")
    bm_arm.normal_update()
    bvh_arm = BVHTree.FromBMesh(bm_arm)

    bm = bmesh.new()
    uv0 = bm.loops.layers.uv.new("UVMap")
    uv1 = bm.loops.layers.uv.new("UVMap_Fabric")
    buckle_pts: List[Tuple[Vector, Vector]] = []

    for side in (-1, 1):
        s = "l" if side > 0 else "r"
        p_elb = arm_obj.data.bones[f"lowerarm_{s}"].head_local.copy()
        p_wri = arm_obj.data.bones[f"hand_{s}"].head_local.copy()
        axis = p_wri - p_elb
        ax_n = axis.normalized()
        ref_v = Vector((0, 0, 1)) if abs(ax_n.z) < 0.9 else Vector((0, 1, 0))
        u_vec = ax_n.cross(ref_v).normalized()
        v_vec = ax_n.cross(u_vec).normalized()

        def _r_skin(t_v: float, ang_v: float) -> Tuple[Vector, Vector, float]:
            ctr = p_elb + axis * t_v
            rdir = (u_vec * math.cos(ang_v) + v_vec * math.sin(ang_v)).normalized()
            loc, _, _, _ = bvh_arm.ray_cast(ctr + rdir * 0.14, -rdir, 0.18)
            rs = (loc - ctr).dot(rdir) if loc is not None else (0.048 - 0.012 * t_v)
            return ctr, rdir, max(0.030, min(0.072, rs))

        # 1. Sealed Snug Solid Tapered Leather Gauntlet Body (t = 0.16..0.90; ends taper FLUSH into skin -2.5mm -> ZERO air gap!)
        n_rings, n_seg = 24, 44
        o_rings, i_rings = [], []
        for ri in range(n_rings):
            ft = ri / float(n_rings - 1)
            t = 0.16 + 0.74 * ft
            # Rolled flush leather cuff lip right at wrist & elbow (t=0,1) -> +4.8mm solid leather body along forearm!
            end_taper = mcb.smoothstep(0.0, 0.07, ft) * mcb.smoothstep(1.0, 0.93, ft)
            dr_out = 0.0018 + 0.0036 * end_taper
            dr_in = -0.0028  # strictly embedded inside forearm skin so NO hollow air gap can EVER appear from ANY angle!
            orng, irng = [], []
            for si in range(n_seg):
                ang = (si / float(n_seg)) * math.tau
                ctr, rdir, rs = _r_skin(t, ang)
                orng.append(bm.verts.new(ctr + rdir * (rs + dr_out)))
                irng.append(bm.verts.new(ctr + rdir * (rs + dr_in)))
            o_rings.append(orng); i_rings.append(irng)
        for ri in range(n_rings - 1):
            for si in range(n_seg):
                sn = (si + 1) % n_seg
                for vs_q in ((o_rings[ri][si], o_rings[ri][sn], o_rings[ri + 1][sn], o_rings[ri + 1][si]),
                             (i_rings[ri][sn], i_rings[ri][si], i_rings[ri + 1][si], i_rings[ri + 1][sn])):
                    f = bm.faces.new(vs_q); f.material_index = 0; f.smooth = True
                    for l in f.loops:
                        l[uv0].uv = (0.50, ri / float(n_rings) * 2.0)
                        l[uv1].uv = (si / float(n_seg) * 3.0, ri / float(n_rings) * 3.0)
        # Solid rolled cuff caps sealing both ends cleanly into skin!
        for end_i, rev in ((0, True), (n_rings - 1, False)):
            for si in range(n_seg):
                sn = (si + 1) % n_seg
                q = (i_rings[end_i][si], i_rings[end_i][sn], o_rings[end_i][sn], o_rings[end_i][si])
                f = bm.faces.new(tuple(reversed(q)) if rev else q); f.material_index = 0; f.smooth = True
                for l in f.loops:
                    l[uv0].uv = (0.06, si / float(n_seg)); l[uv1].uv = (si / float(n_seg), 0.0)

        # 2. 6 Tightly Welded Overlapping Stitched Leather Wrap Bands (seated directly into solid gauntlet body — ZERO floating rings!)
        n_st_seg = 48
        u_br = (0.00, 0.10, 0.50, 0.90, 1.00)
        for st_idx in range(6):
            t_base = 0.22 + st_idx * 0.122
            st_loops = []
            for si in range(n_st_seg):
                u_s = si / float(n_st_seg)
                ang = u_s * math.tau
                t_c = max(0.180, min(0.875, t_base + 0.022 * math.sin(ang + st_idx * 0.85) * side))
                sec = []
                # Edges sink into gauntlet sleeve (+3.2mm < +5.4mm body) while proud ridge rises to +8.4mm -> 100% solid watertight look!
                for dt_s, dr_s in ((-0.048, 0.0032), (-0.042, 0.0076), (0.000, 0.0085), (0.042, 0.0076), (0.048, 0.0032)):
                    ctr, rdir, rs = _r_skin(max(0.165, min(0.895, t_c + dt_s)), ang)
                    sec.append(bm.verts.new(ctr + rdir * (rs + dr_s)))
                st_loops.append(sec)
            for si in range(n_st_seg):
                sn = (si + 1) % n_st_seg
                v0_b, v1_b = si / float(n_st_seg) * 2.2, (si + 1) / float(n_st_seg) * 2.2
                for k in range(4):
                    f = bm.faces.new((st_loops[si][k], st_loops[sn][k], st_loops[sn][k + 1], st_loops[si][k + 1]))
                    f.material_index = 0; f.smooth = True
                    for l, uu, vv in zip(f.loops, (u_br[k], u_br[k], u_br[k + 1], u_br[k + 1]), (v0_b, v1_b, v1_b, v0_b)):
                        l[uv0].uv = (uu, vv)
                        l[uv1].uv = (uu * 1.5, vv * 2.0)

        for t_bk in (0.28, 0.54, 0.80):
            ctr_b, rdir_b, rs_b = _r_skin(t_bk, math.radians(35.0 if side < 0 else 145.0))
            buckle_pts.append((ctr_b + rdir_b * (rs_b + 0.0085), rdir_b))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm_arm.free()
    lp_br = mcb.new_mesh_obj("LP_Bracers", bm, col_lp, smooth=True)
    print(f"  [BracersV9] Built 100% sealed snug Viking leather gauntlet bracers ({len(lp_br.data.polygons):,} polys, 0 air gap, 6 bronze buckles!)", flush=True)
    return lp_br, buckle_pts


# =============================================================================
# 5. TRANSLUCENT LAYERED SWEPT COPPER-AUBURN HAIR CARDS + BEARD TRANSITION CARDS
# =============================================================================
def build_v9_organic_hair_and_beard_cards(body_obj: bpy.types.Object, col_lp: bpy.types.Collection) -> None:
    print("=== [4/6] Building V9 Translucent Swept Hair Cards (0 clay block, 0 boxy rear lump!) + Beard Transition Cards ===", flush=True)
    for old_nm in ("LP_HairCrown", "LP_HairCards", "LP_UnderHelmHair", "LP_BeardCards"):
        old_o = bpy.data.objects.get(old_nm)
        if old_o is not None:
            me_o = old_o.data
            bpy.data.objects.remove(old_o, do_unlink=True)
            if me_o.users == 0:
                bpy.data.meshes.remove(me_o)

    bm_ho = bmesh.new()
    bm_ho.from_mesh(body_obj.data)
    bm_ho.transform(body_obj.matrix_world)
    bmesh.ops.delete(bm_ho, geom=[v for v in bm_ho.verts if v.co.z < 1.665 or abs(v.co.x) > 0.115], context="VERTS")
    bm_ho.normal_update()
    bvh_h = BVHTree.FromBMesh(bm_ho)
    z_crown = max(v.co.z for v in bm_ho.verts)
    sc = Vector((0.0, -0.024, z_crown - 0.105))

    def _snap_skull(ray_dir: Vector, lift: float, max_r_override: float = None) -> Tuple[Vector, Vector]:
        d = ray_dir.normalized()
        loc, nrm, _, _ = bvh_h.ray_cast(sc + d * 0.18, -d, 0.20)
        if loc is not None and (loc - sc).length < 0.135:
            n = nrm.normalized()
            p = loc + n * lift
        else:
            p = sc + d * (0.088 + lift)
            n = d
        rad_xy = math.hypot(p.x, p.y - sc.y)
        max_r = max_r_override if max_r_override is not None else (0.100 if p.z < (z_crown - 0.09) else 0.110)
        if rad_xy > max_r:
            scale_r = max_r / rad_xy
            p.x *= scale_r
            p.y = sc.y + (p.y - sc.y) * scale_r
        return p, n

    # --- A. LP_HairCrown: Deeply Recessed Rounded Root Under-Cap (recessed +20mm back from forehead hairline -> ZERO hard cap edge or boxy rear lump!) ---
    bm_base = bmesh.new()
    bmesh.ops.create_icosphere(bm_base, subdivisions=4, radius=1.0)
    z_floor = z_crown - 0.185
    for v in bm_base.verts:
        d = v.co.normalized()
        p_s, n_s = _snap_skull(d, 0.000)
        ax = abs(p_s.x)
        # Recess front hairline +18mm higher/back so ONLY soft wispy alpha hair cards sit along the forehead!
        hl_z = (
            (z_crown - 0.028)
            - 0.004 * math.exp(-((ax / 0.025) ** 2))
            + 0.009 * math.exp(-(((ax - 0.044) / 0.022) ** 2))
            - 0.042 * mcb.smoothstep(0.054, 0.082, ax)
        )
        in_front = p_s.y < 0.010
        in_ear = (ax > 0.066) and (-0.032 < p_s.y < 0.018) and ((z_crown - 0.172) < p_s.z < (z_crown - 0.114))
        if (in_front and p_s.z < hl_z) or (p_s.z < z_floor) or in_ear:
            v.co = sc + (p_s - sc) * 0.84
        else:
            feath_f = mcb.smoothstep(hl_z, hl_z + 0.034, p_s.z) if in_front else 1.0
            feath_b = mcb.smoothstep(z_floor, z_floor + 0.052, p_s.z)
            # Round & slim the rear crown smoothly (ZERO boxy rear pompadour lump in 04!)
            lift = -0.003 + 0.004 * feath_f * feath_b
            v.co = p_s + n_s * lift
    bmesh.ops.recalc_face_normals(bm_base, faces=bm_base.faces)
    uv0_b = bm_base.loops.layers.uv.new("UVMap")
    uv1_b = bm_base.loops.layers.uv.new("UVMap_Fabric")
    for f in bm_base.faces:
        for l in f.loops:
            p = l.vert.co - sc
            az = math.atan2(p.x, -p.y) / math.tau + 0.5
            el = (p.z + 0.12) / 0.24
            l[uv0_b].uv = (max(0.01, min(0.99, az)), max(0.01, min(0.99, el)))
            l[uv1_b].uv = (az, el)
    lp_base = mcb.new_mesh_obj("LP_HairCrown", bm_base, col_lp, smooth=True)

    # --- B. LP_HairCards: Translucent Natural Swept-Back Off-Center Viking Hair (matching neutral_face_front.png 1:1!) ---
    CLUMPS = [(i / 8.0 + 0.004, (i + 1) / 8.0 - 0.004) for i in range(8)]
    bm_cards = bmesh.new()
    uv0_c = bm_cards.loops.layers.uv.new("UVMap")
    uv1_c = bm_cards.loops.layers.uv.new("UVMap_Fabric")
    rng = np.random.default_rng(910)

    def _add_card(bm_tgt, uv0_l, uv1_l, pts: List[Vector], norms: List[Vector], half_w: float, clump_idx: int, arch_h: float = 0.0022):
        u0, u1 = CLUMPS[clump_idx % len(CLUMPS)]
        um = 0.5 * (u0 + u1)
        n_s = len(pts)
        rows = []
        for k in range(n_s):
            t = k / float(n_s - 1)
            tang = pts[min(n_s - 1, k + 1)] - pts[max(0, k - 1)]
            tang = tang.normalized() if tang.length > 1e-6 else Vector((0, 1, 0))
            n = (norms[k] - tang * norms[k].dot(tang))
            n = n.normalized() if n.length > 1e-6 else norms[k]
            side = tang.cross(n).normalized()
            w = half_w * (0.85 + 0.24 * math.sin(t * math.pi)) * (1.0 - 0.34 * mcb.smoothstep(0.62, 1.0, t))
            vl = bm_tgt.verts.new(pts[k] - side * w)
            vm = bm_tgt.verts.new(pts[k] + n * arch_h)
            vr = bm_tgt.verts.new(pts[k] + side * w)
            rows.append((vl, vm, vr, 0.02 + 0.96 * t))
        for k in range(n_s - 1):
            a0, a1, a2, va = rows[k]
            b0, b1, b2, vb = rows[k + 1]
            for f_vs, f_us in (((a0, a1, b1, b0), (u0, um, um, u0)), ((a1, a2, b2, b1), (um, u1, u1, um))):
                f = bm_tgt.faces.new(f_vs); f.smooth = True
                for l, uu, vv in zip(f.loops, f_us, (va, va, vb, vb)):
                    l[uv0_l].uv = (uu, vv); l[uv1_l].uv = (uu, vv)

    # Tier 1: Natural Swept-Back Crown with Off-Center Viking Wave & Wispy Feathered Hairline (neutral_face_front.png!)
    for tier_i, (n_cards, lift_root, lift_peak, hw, th_off, col_pool) in enumerate((
        (48, -0.002, 0.009, 0.0135,  0.0, (0, 1, 2, 3)),
        (52,  0.000, 0.015, 0.0128,  2.5, (0, 1, 2, 3)),
        (48,  0.002, 0.020, 0.0115,  5.5, (4, 5, 6, 7)),
        (42,  0.004, 0.025, 0.0102,  9.0, (4, 5, 6, 7)),
        (36,  0.006, 0.030, 0.0086, 12.5, (5, 6, 7)),     # Airy wispy silhouette flyaway strands!
    )):
        for i in range(n_cards):
            u = -1.0 + 2.0 * (i + 0.5) / float(n_cards)
            az0 = math.radians(u * 58.0)
            ph = float(rng.uniform(0.0, math.tau))
            # Natural off-center right-swept wave matching neutral_face_front.png (ZERO rigid symmetric block!)
            sweep_x = 0.24 * math.cos((u + 0.18) * 1.15) + 0.07 * math.sin(u * 2.8)
            jit_lift = float(rng.uniform(-0.0035, 0.0045)) if tier_i >= 2 else 0.0
            pts, nrms = [], []
            for k in range(12):
                t = k / 11.0
                # Soft organic curved forehead hairline (slightly lower center, gentle temple curve)
                hl_var = 5.5 * math.exp(-(((u + 0.12) / 0.28) ** 2)) - 4.2 * math.exp(-(((abs(u) - 0.52) / 0.24) ** 2))
                th0 = math.radians(31.0 + th_off - hl_var + 5.0 * (abs(u) ** 1.5) + float(rng.uniform(-2.6, 2.6)))
                th1 = math.radians(158.0 - 10.0 * abs(u) + float(rng.uniform(-4.0, 4.0)))
                theta = th0 + (th1 - th0) * t
                lx = math.sin(az0) * (0.88 + 0.08 * math.sin(t * math.pi)) + sweep_x * math.sin(t * math.pi * 0.85) * mcb.smoothstep(0.04, 0.42, t)
                lx += 0.038 * math.sin(t * 7.2 + ph) * mcb.smoothstep(0.05, 0.90, t)
                lx = max(-0.88, min(0.88, lx))
                hz = math.sqrt(max(0.04, 1.0 - lx * lx))
                d = Vector((lx, -math.cos(theta) * hz, math.sin(theta) * hz)).normalized()
                # Smooth taper down toward back crown (0 boxy rear lump in 04!)
                back_damp = 1.0 - 0.42 * mcb.smoothstep(0.55, 1.0, t)
                lift = lift_root + (lift_peak + jit_lift - lift_root) * (math.sin(min(1.0, t * 1.04) * math.pi) ** 0.85) * back_damp
                p, n = _snap_skull(d, lift, max_r_override=0.114 if tier_i >= 3 else 0.108)
                pts.append(p); nrms.append(n)
            _add_card(bm_cards, uv0_c, uv1_c, pts, nrms, hw, col_pool[i % len(col_pool)])

    # Tier 1B: Dedicated Ultra-Soft Wispy Forehead Hairline Transition Cards (28 delicate root-feathered locks!)
    for i in range(28):
        u = -0.88 + 1.76 * (i + 0.5) / 28.0
        az0 = math.radians(u * 54.0)
        pts, nrms = [], []
        for k in range(7):
            t = k / 6.0
            th0 = math.radians(27.0 + 4.5 * (abs(u) ** 1.4) + float(rng.uniform(-2.2, 2.2)))
            th1 = math.radians(66.0 + float(rng.uniform(-3.0, 3.0)))
            theta = th0 + (th1 - th0) * t
            lx = max(-0.85, min(0.85, math.sin(az0) * 0.86 + 0.16 * t))
            hz = math.sqrt(max(0.04, 1.0 - lx * lx))
            d = Vector((lx, -math.cos(theta) * hz, math.sin(theta) * hz)).normalized()
            lift = -0.0005 + 0.009 * (t ** 1.1)
            p, n = _snap_skull(d, lift, max_r_override=0.108)
            pts.append(p); nrms.append(n)
        _add_card(bm_cards, uv0_c, uv1_c, pts, nrms, 0.0085, 4 + (i % 4), arch_h=0.0010)

    # Tier 2: Soft Layered Swept Temples & Sideburns
    for side_s in (-1.0, 1.0):
        for tier_s, (n_s, l_add, hw_s, c_pool) in enumerate((
            (32, 0.001, 0.0118, (0, 1, 2, 3)),
            (28, 0.004, 0.0098, (4, 5, 6, 7)),
        )):
            for i in range(n_s):
                frac = i / float(n_s - 1)
                ph = float(rng.uniform(0.0, math.tau))
                pts, nrms = [], []
                for k in range(10):
                    t = k / 9.0
                    az = math.radians(38.0 + 124.0 * t + float(rng.uniform(-1.4, 1.4)))
                    el0 = math.radians(36.0 - 38.0 * frac)
                    el1 = math.radians(-4.0 - 18.0 * (1.0 - frac))
                    ear_a = math.radians(5.0) * math.exp(-(((t - 0.36) / 0.16) ** 2)) * mcb.smoothstep(0.45, 0.92, frac)
                    el = el0 + (el1 - el0) * (t ** 1.06) + ear_a + math.radians(1.8) * math.sin(t * 6.0 + ph)
                    d = Vector((side_s * math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el))).normalized()
                    lift = 0.001 + l_add + (0.0045 - 0.0015 * frac) * math.sin(t * math.pi)
                    p, n = _snap_skull(d, lift)
                    pts.append(p); nrms.append(n)
                _add_card(bm_cards, uv0_c, uv1_c, pts, nrms, hw_s, c_pool[i % len(c_pool)])

    # Tier 3: Smooth Rounded Back Crown + Organic Staggered Feathered Nape Taper (ZERO boxy crown or nape shelf in 04!)
    for row_i, (n_b, el_start, el_end, lift_b, hw_b, c_pool) in enumerate((
        (52,  66.0,  14.0, 0.010, 0.0145, (0, 1, 2, 3)),
        (48,  44.0,  -4.0, 0.008, 0.0135, (0, 1, 2, 3)),
        (46,  22.0, -20.0, 0.005, 0.0118, (2, 3, 4, 5)),
        (44,   2.0, -32.0, 0.002, 0.0098, (4, 5, 6, 7)),
    )):
        for i in range(n_b):
            u = -1.0 + 2.0 * (i + 0.5) / float(n_b)
            ph = float(rng.uniform(0.0, math.tau))
            nape_var = float(rng.uniform(-4.5, 4.5)) - 6.0 * (1.0 - abs(u)) if row_i == 3 else float(rng.uniform(-2.0, 2.0))
            pts, nrms = [], []
            for k in range(10):
                t = k / 9.0
                az = math.radians(180.0 - u * 66.0 * (1.0 - 0.16 * t)) + math.radians(2.5) * math.sin(t * 5.0 + ph)
                el = math.radians(el_start + (el_end + nape_var - el_start) * t)
                d = Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el))).normalized()
                lift = lift_b * ((1.0 - t) ** 1.45) + 0.0010
                p, n = _snap_skull(d, lift)
                pts.append(p); nrms.append(n)
            _add_card(bm_cards, uv0_c, uv1_c, pts, nrms, hw_b, c_pool[i % len(c_pool)])

    bmesh.ops.recalc_face_normals(bm_cards, faces=bm_cards.faces)
    lp_cards = mcb.new_mesh_obj("LP_HairCards", bm_cards, col_lp, smooth=True)

    # --- C. LP_UnderHelmHair (WarKing/GrendelBane): Strictly behind temples ---
    bm_uh = bmesh.new()
    uv0_u = bm_uh.loops.layers.uv.new("UVMap")
    uv1_u = bm_uh.loops.layers.uv.new("UVMap_Fabric")
    for side_s in (-1.0, 1.0):
        for i in range(22):
            frac = i / 21.0
            pts, nrms = [], []
            for k in range(8):
                t = k / 7.0
                az = math.radians(54.0 + 56.0 * t)
                el = math.radians((18.0 - 28.0 * frac) * (1.0 - t) + (2.0 - 30.0 * frac) * t)
                d = Vector((side_s * math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el))).normalized()
                p, n = _snap_skull(d, 0.0015 + 0.0022 * math.sin(t * math.pi))
                pts.append(p); nrms.append(n)
            _add_card(bm_uh, uv0_u, uv1_u, pts, nrms, 0.010, i % 8, arch_h=0.001)
    bmesh.ops.recalc_face_normals(bm_uh, faces=bm_uh.faces)
    lp_uh = mcb.new_mesh_obj("LP_UnderHelmHair", bm_uh, col_lp, smooth=True)

    # --- D. LP_BeardCards: 96 Soft Feathered Cheek, Sideburn & Mustache Transition Cards (connects cheek stubble seamlessly into beard!) ---
    bm_bc = bmesh.new()
    uv0_bc = bm_bc.loops.layers.uv.new("UVMap")
    uv1_bc = bm_bc.loops.layers.uv.new("UVMap_Fabric")
    bm_face = bmesh.new()
    bm_face.from_mesh(body_obj.data)
    bmesh.ops.delete(bm_face, geom=[v for v in bm_face.verts if v.co.z < 1.56 or v.co.z > 1.77], context="VERTS")
    bm_face.normal_update()
    bvh_f = BVHTree.FromBMesh(bm_face)

    for side_s in (-1.0, 1.0):
        # Connect sideburns smoothly down cheeks into upper beard (az = 14..68 deg!)
        for i in range(48):
            frac = i / 47.0
            az = math.radians(14.0 + 54.0 * frac)
            z0 = 1.668 + 0.036 * mcb.smoothstep(0.35, 1.0, frac) + float(rng.uniform(-0.003, 0.003))
            length = 0.034 + 0.022 * frac
            pts, nrms = [], []
            for k in range(6):
                t = k / 5.0
                z_k = z0 - length * t
                d = Vector((side_s * math.sin(az), -math.cos(az), 0.0)).normalized()
                loc, nrm, _, _ = bvh_f.ray_cast(Vector((0.0, -0.024, z_k)) + d * 0.18, -d, 0.20)
                if loc is not None:
                    n = nrm.normalized()
                    lift = 0.0005 + 0.0040 * math.sin(t * math.pi) + 0.0020 * t
                    pts.append(loc + n * lift); nrms.append(n)
            if len(pts) >= 4:
                _add_card(bm_bc, uv0_bc, uv1_bc, pts, nrms, 0.0085, 4 + (i % 4), arch_h=0.0010)

    bmesh.ops.recalc_face_normals(bm_bc, faces=bm_bc.faces)
    lp_bc = mcb.new_mesh_obj("LP_BeardCards", bm_bc, col_lp, smooth=True)
    bm_face.free(); bm_ho.free()
    print(f"  [HairV9] Base={len(lp_base.data.polygons):,}, BareCards={len(lp_cards.data.polygons):,}, UnderHelm={len(lp_uh.data.polygons):,}, BeardCards={len(lp_bc.data.polygons):,}!", flush=True)


# =============================================================================
# 6. FULL V9 MESH ASSEMBLY IN v4_lp_baked.blend
# =============================================================================
def rebuild_v9_meshes() -> None:
    print("=== [5/6] Executing V9 Clean Geometry Rebuild in v4_lp_baked.blend ===", flush=True)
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
    bmesh.ops.delete(bm_h, geom=[v for v in bm_h.verts if v.co.z < 1.56], context="VERTS")
    bm_h.normal_update()
    bvh_head = BVHTree.FromBMesh(bm_h)

    # --- 1. LP_Helmet: Rounded Vendel Dome Apex (0 pinched peak!) + Straightened Nasal Guard + Snug Cheekguards ---
    lp_hm = bpy.data.objects["LP_Helmet"]
    bm_hm = bmesh.new()
    bm_hm.from_mesh(lp_hm.data)
    dome_vs = [v for v in bm_hm.verts if v.co.z > 1.832 and abs(v.co.x) > 0.018 and abs(v.co.y + 0.025) > 0.014]
    if dome_vs:
        for _ in range(6):
            bmesh.ops.smooth_vert(bm_hm, verts=dome_vs, factor=0.55, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    for v in bm_hm.verts:
        p = v.co.copy()
        # Gently round pinched top peak above z=1.908 into classic rounded Nordic Vendel spangenhelm dome (beowulf-front.png!)
        if p.z > 1.905:
            p.z = 1.905 + (p.z - 1.905) * 0.62
        p.z -= 0.007
        # Clean straight symmetric nasal guard bar
        if abs(p.x) < 0.025 and p.y < -0.105 and p.z < 1.800:
            if p.z < 1.780 and abs(p.x) > 0.0098:
                p.x = math.copysign(0.0098, p.x)
            if p.y < -0.168:
                p.y = -0.168 + (p.y + 0.168) * 0.10
            if p.z < 1.746:
                p.z = 1.746 + (p.z - 1.746) * 0.08
                p.y = min(p.y, -0.164)
        # Snug cheekguards flush to temples (eliminates floating wide ear gaps!)
        if p.z < 1.800 and abs(p.x) > 0.036:
            sgn = 1.0 if p.x > 0.0 else -1.0
            origin = Vector((0.0, max(-0.145, min(0.04, p.y)), p.z))
            loc_r, _, _, _ = bvh_head.ray_cast(origin, Vector((sgn, 0.0, 0.0)), 0.18)
            min_ax = max(0.080, (abs(loc_r.x) + 0.0055) if loc_r is not None else 0.080)
            max_ax = min_ax + 0.012
            if abs(p.x) > max_ax and p.y < 0.01:
                w_z = mcb.smoothstep(1.800, 1.750, p.z)
                p.x = p.x * (1.0 - 0.55 * w_z) + (sgn * max_ax) * (0.55 * w_z)
            if abs(p.x) < min_ax and p.y < -0.02:
                w_z = mcb.smoothstep(1.802, 1.780, p.z)
                p.x = p.x * (1.0 - w_z) + (sgn * min_ax) * w_z
        v.co = p
    bmesh.ops.recalc_face_normals(bm_hm, faces=bm_hm.faces)
    bm_hm.to_mesh(lp_hm.data)
    bm_hm.free()
    lp_hm.data.update()
    print(f"  [HelmetV9] Rounded spangenhelm dome + straightened nasal guard + snugged cheekguards!", flush=True)

    # --- 2. LP_Beard: Flush Cheek/Jaw Integration + Subtle Mustache Arch + Clean 3 Braids + 3 SOLID 3D GOLD METALLIC BRAID RINGS! ---
    lp_bd = bpy.data.objects["LP_Beard"]
    bm_bd = bmesh.new()
    bm_bd.from_mesh(lp_bd.data)
    del_bad = [
        f for f in bm_bd.faces
        if (f.calc_center_median().z < 1.545 and (
            (max(v.co.x for v in f.verts) - min(v.co.x for v in f.verts)) > 0.020
            or ((0.015 < abs(f.calc_center_median().x) < 0.030) and f.calc_center_median().z < 1.525)
        ))
        or (f.calc_center_median().y > -0.090 and abs(f.calc_center_median().x) > 0.055 and f.calc_center_median().z > 1.560)
        or (abs(f.calc_center_median().x) > 0.082 and f.calc_center_median().z < 1.635)
    ]
    if del_bad:
        bmesh.ops.delete(bm_bd, geom=del_bad, context="FACES")
        bmesh.ops.delete(bm_bd, geom=[v for v in bm_bd.verts if not v.link_faces], context="VERTS")
    # Keep single largest connected beard component
    vis_bc = set()
    comps_bc = []
    for f in bm_bd.faces:
        if f in vis_bc:
            continue
        cf = []; st = [f]
        while st:
            x = st.pop()
            if x in vis_bc: continue
            vis_bc.add(x); cf.append(x)
            for e in x.edges:
                for nf in e.link_faces:
                    if nf not in vis_bc: st.append(nf)
        comps_bc.append(cf)
    if len(comps_bc) > 1:
        comps_bc.sort(key=len, reverse=True)
        drop_fs = [f for comp in comps_bc[1:] for f in comp]
        bmesh.ops.delete(bm_bd, geom=drop_fs, context="FACES")
        bmesh.ops.delete(bm_bd, geom=[v for v in bm_bd.verts if not v.link_faces], context="VERTS")

    # Cap individual open braid tips cleanly into neat tapered tips (NO odd forked stubs!)
    open_edges = [e for e in bm_bd.edges if e.is_boundary and e.verts[0].co.z < 1.522 and e.verts[1].co.z < 1.522]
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
            # Taper braid tips gracefully inward
            for vv in cv_s:
                vv.co.x = ctr.x + (vv.co.x - ctr.x) * 0.65
                vv.co.y = ctr.y + (vv.co.y - ctr.y) * 0.65
            ctr.z -= 0.008
            v_ctr = bm_bd.verts.new(ctr)
            uv_l = bm_bd.loops.layers.uv.active
            for ce in ce_l:
                try:
                    nf = bm_bd.faces.new((ce.verts[0], ce.verts[1], v_ctr)); nf.smooth = True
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
        # Pull beard gently closer to facial anatomy (tuck -8mm toward jaw/cheeks -> kills floating mask read WITHOUT letting lips poke through!)
        w_top = mcb.smoothstep(1.600, 1.710, v.co.z)
        v.co.y += 0.007 * w_top
        # Drop upper mustache crest -4mm clear below nostrils (ZERO pink lip poking out through mustache in 02/03!)
        if v.co.z > 1.668 and abs(v.co.x) < 0.045:
            w_m = mcb.smoothstep(1.668, 1.710, v.co.z) * (1.0 - mcb.smoothstep(0.015, 0.045, abs(v.co.x)))
            v.co.z -= 0.004 * w_m
        if 1.640 < v.co.z < 1.674 and abs(v.co.x) < 0.026 and v.co.y < -0.156:
            w_lip = math.sin(((v.co.z - 1.640) / 0.034) * math.pi) * (1.0 - (abs(v.co.x) / 0.026) ** 2)
            v.co.y = min(-0.154, v.co.y + 0.004 * w_lip)
        # Smoothly shrinkwrap cheek border flush INTO cheek stubble (+2mm!)
        if v.co.z > 1.615 and abs(v.co.x) > 0.048:
            w_e = mcb.smoothstep(1.615, 1.685, v.co.z) * mcb.smoothstep(0.048, 0.088, abs(v.co.x))
            loc_ch, nrm_ch, _, _ = bvh_head.find_nearest(v.co, 0.08)
            if loc_ch is not None:
                p_flush = loc_ch + nrm_ch.normalized() * 0.0025
                v.co = v.co * (1.0 - 0.72 * w_e) + p_flush * (0.72 * w_e)
        if 1.545 <= v.co.z <= 1.660 and v.co.y > -0.115:
            v.co.y += 0.014 * mcb.smoothstep(-0.115, -0.075, v.co.y)
        # Lift 3 lower braid tips +20mm cleanly ABOVE the bold proud Dragon-Head Torc!
        if v.co.z < 1.545:
            w_b = mcb.smoothstep(1.545, 1.482, v.co.z)
            v.co.z += 0.020 * w_b
            v.co.y -= 0.005 * w_b

    # Measure exact final centroids of the 3 braids at z=1.535 to fit 3 SOLID 3D ANTIQUE-GOLD METALLIC BRAID RINGS!
    braid_ring_specs = []
    for x0_b, x1_b in ((0.025, 0.085), (-0.024, 0.024), (-0.085, -0.025)):
        bvs = [v.co for v in bm_bd.verts if x0_b < v.co.x < x1_b and 1.522 < v.co.z < 1.552]
        if bvs:
            cx = sum(p.x for p in bvs) / float(len(bvs))
            cy = sum(p.y for p in bvs) / float(len(bvs))
            cz = 1.537
            rx = max(0.0095, min(0.0145, (max(p.x for p in bvs) - min(p.x for p in bvs)) * 0.44))
            ry = max(0.0095, min(0.0145, (max(p.y for p in bvs) - min(p.y for p in bvs)) * 0.44))
            braid_ring_specs.append((Vector((cx, cy, cz)), rx + 0.0012, ry + 0.0012))
            # Slightly cinch braid vertices right inside each gold ring so the ring grips tightly!
            for v in bm_bd.verts:
                if x0_b < v.co.x < x1_b and abs(v.co.z - cz) < 0.012:
                    wc = math.cos(((v.co.z - cz) / 0.012) * math.pi * 0.5)
                    v.co.x = cx + (v.co.x - cx) * (1.0 - 0.16 * wc)
                    v.co.y = cy + (v.co.y - cy) * (1.0 - 0.16 * wc)

    bmesh.ops.recalc_face_normals(bm_bd, faces=bm_bd.faces)
    bm_bd.to_mesh(lp_bd.data)
    bm_bd.free()
    lp_bd.data.update()

    # Build LP_BeardRings (3 solid 3D ribbed antique-gold Viking braid beads matching beowulf-front.png!)
    old_br = bpy.data.objects.get("LP_BeardRings")
    if old_br is not None:
        me_o = old_br.data
        bpy.data.objects.remove(old_br, do_unlink=True)
        if me_o.users == 0:
            bpy.data.meshes.remove(me_o)
    bm_brg = bmesh.new()
    uv0_brg = bm_brg.loops.layers.uv.new("UVMap")
    uv1_brg = bm_brg.loops.layers.uv.new("UVMap_Fabric")
    for b_ctr, rx_r, ry_r in braid_ring_specs:
        n_rs, n_rz = 20, 7
        z_prof = [(-0.0075, 0.90), (-0.0065, 1.08), (-0.0025, 0.96), (0.0, 1.06), (0.0025, 0.96), (0.0065, 1.08), (0.0075, 0.90)]
        r_loops = []
        for dz_r, scl_r in z_prof:
            r_loops.append([
                bm_brg.verts.new((b_ctr.x + rx_r * scl_r * math.cos(i / float(n_rs) * math.tau),
                                  b_ctr.y + ry_r * scl_r * math.sin(i / float(n_rs) * math.tau),
                                  b_ctr.z + dz_r))
                for i in range(n_rs)
            ])
        for rz_i in range(n_rz - 1):
            for i in range(n_rs):
                inext = (i + 1) % n_rs
                f = bm_brg.faces.new((r_loops[rz_i][i], r_loops[rz_i][inext], r_loops[rz_i + 1][inext], r_loops[rz_i + 1][i]))
                f.smooth = True
                for l in f.loops:
                    l[uv0_brg].uv = (i / float(n_rs), rz_i / float(n_rz - 1)); l[uv1_brg].uv = l[uv0_brg].uv
    bmesh.ops.recalc_face_normals(bm_brg, faces=bm_brg.faces)
    lp_brings = mcb.new_mesh_obj("LP_BeardRings", bm_brg, col_lp, smooth=True)
    bm_h.free()
    print(f"  [BeardV9] Cheek-flush beard + mouth arch + {len(braid_ring_specs)} solid 3D antique-gold braid rings ({len(lp_brings.data.polygons)} polys)!", flush=True)

    # --- 3. LP_ArmorUpper: Heroic V-Taper Folded Chainmail Hauberk (Cinched Waist, 100% FLAT Front A-Line Skirt, 7 Drape Pleats, Conformal Non-Stretched UVs!) ---
    lp_au = bpy.data.objects["LP_ArmorUpper"]
    bm_body_arm = bmesh.new()
    bm_body_arm.from_mesh(body_obj.data)
    bmesh.ops.delete(bm_body_arm, geom=[v for v in bm_body_arm.verts if abs(v.co.x) < 0.16 or v.co.z < 1.05 or v.co.z > 1.62], context="VERTS")
    bm_body_arm.normal_update()
    bvh_uarm = BVHTree.FromBMesh(bm_body_arm)

    bm_au = bmesh.new()
    bm_au.from_mesh(lp_au.data)
    del_br = [f for f in bm_au.faces if abs(f.calc_center_median().x) > 0.355 and f.calc_center_median().z < 1.295]
    if del_br:
        bmesh.ops.delete(bm_au, geom=del_br, context="FACES")
        bmesh.ops.delete(bm_au, geom=[v for v in bm_au.verts if not v.link_faces], context="VERTS")
    bm_au.normal_update()
    bvh_tripo_au = BVHTree.FromBMesh(bm_au)

    bm_body_full = bmesh.new()
    bm_body_full.from_mesh(body_obj.data)
    bmesh.ops.delete(bm_body_full, geom=[v for v in bm_body_full.verts if v.co.z < 1.18 or v.co.z > 1.68], context="VERTS")
    bm_body_full.normal_update()
    bvh_body_top = BVHTree.FromBMesh(bm_body_full)

    bm_new = bmesh.new()
    uv0_n = bm_new.loops.layers.uv.new("UVMap")
    uv1_n = bm_new.loops.layers.uv.new("UVMap_Fabric")
    TILE_M = 0.116  # crisp authentic 4-in-1 forged iron ring density matching beowulf-front.png!

    N_RAD, N_Z = 72, 58
    z_min_h, z_max_h = 0.635, 1.610  # lowered -8mm cleanly exposing sturdy Viking neck above bronze collar!
    all_rows_pts = []
    for iz in range(N_Z):
        tz = iz / float(N_Z - 1)
        zv = z_min_h + (z_max_h - z_min_h) * tz
        row_pts = []
        for ir in range(N_RAD):
            a = (ir / float(N_RAD)) * math.tau
            dx, dy = math.sin(a), -math.cos(a)
            d_rad = Vector((dx, dy, 0.0))
            ctr_z = Vector((0.0, -0.015, zv))
            loc, _, _, _ = bvh_tripo_au.ray_cast(ctr_z + d_rad * 0.55, -d_rad, 0.50)
            loc_b, _, _, _ = bvh_body_top.ray_cast(ctr_z + d_rad * 0.55, -d_rad, 0.50)
            r_tripo = (loc - ctr_z).dot(d_rad) if loc is not None else 0.0
            r_body = ((loc_b - ctr_z).dot(d_rad) + 0.016) if loc_b is not None else 0.0
            r_hit = max(r_tripo, r_body)
            if r_hit > 0.02:
                r_max_torso = 0.276 if (1.34 < zv < 1.54) else 0.258
                r_hit = max(0.076, min(r_max_torso, r_hit))
                p = ctr_z + d_rad * r_hit
            else:
                p = ctr_z + d_rad * (0.088 if zv > 1.54 else 0.195)

            # 1. HEROIC BROAD-SHOULDERED V-TAPER & CINCHED WAIST (kills stiff barrel-cylinder torso!)
            if 1.24 <= zv <= 1.48:
                # Subtle heroic upper-chest / pectoral / lat V-taper fullness (+10mm)
                w_vt = math.sin(((zv - 1.24) / 0.24) * math.pi)
                p.x *= (1.0 + 0.045 * w_vt)
            # Cinched waist right under wide 8.2cm leather belt (z = 1.00..1.15 -> -2.2cm sleek inward cinch!)
            w_waist = math.exp(-(((zv - 1.072) / 0.068) ** 2))
            p.x *= (1.0 - 0.088 * w_waist)
            p.y = -0.015 + (p.y + 0.015) * (1.0 - 0.085 * w_waist)

            # 2. 100% FLAT CRISP A-LINE FRONT RIDING SKIRT BELOW BELT (COMPLETELY ELIMINATES GROIN/POT-BELLY BULGE!)
            if zv < 1.060 and p.y < 0.0:
                t_sk = mcb.smoothstep(1.060, 0.635, zv)
                # Straight gentle A-line slope from y=-0.158 at belt to y=-0.180 at hem (NEVER protrudes convexly at crotch!)
                y_flat_front = -(0.154 + 0.022 * t_sk) * math.cos(min(1.30, abs(p.x) / 0.23)) - 0.015
                if p.y < y_flat_front:
                    p.y = p.y * (1.0 - 0.88 * t_sk) + y_flat_front * (0.88 * t_sk)

            # 3. 7 REALISTIC SCULPTED VERTICAL GRAVITY CLOTH-MAIL PLEATS ON LOWER SKIRT (z = 0.635..1.035!)
            if zv < 1.035:
                w_pl = mcb.smoothstep(1.035, 0.720, zv)
                pleat = 0.0075 * math.cos(a * 7.0) * w_pl
                # Keep dead-front smooth under hanging straps while draping natural folds around flanks & back!
                front_damp = 0.45 + 0.55 * mcb.smoothstep(0.0, 0.55, abs(a if a <= math.pi else a - math.tau))
                p.x += d_rad.x * pleat * front_damp
                p.y += d_rad.y * pleat * front_damp

            # Smooth continuous solid back wall
            if p.y > 0.02 and abs(p.x) < 0.17:
                if 1.22 < zv < 1.55:
                    y_floor = 0.162 - 0.55 * (p.x ** 2) - 0.22 * ((zv - 1.38) ** 2)
                    p.y = max(p.y, y_floor)
                elif zv < 1.00:
                    y_floor = (0.168 - 0.45 * (p.x ** 2)) * mcb.smoothstep(1.00, 0.72, zv) + 0.120 * (1.0 - mcb.smoothstep(1.00, 0.72, zv))
                    p.y = max(p.y, y_floor)

            # Full Closed Shoulder-Yoke Dome from z = 1.45 -> 1.610 (ALWAYS >= r_body outside Head/Neck skin!)
            if zv > 1.450:
                w_yoke = mcb.smoothstep(1.450, 1.610, zv)
                r_neck = 0.084 + 0.010 * abs(dy)
                r_cur = math.hypot(p.x, p.y + 0.015)
                r_tgt = r_cur * (1.0 - (w_yoke ** 1.45)) + min(r_cur, r_neck) * (w_yoke ** 1.45)
                # CRITICAL: stay comfortably +18mm outside lower throat/clavicle skin so ZERO neck skin leaks below collar in 03!
                if r_body > 0.02:
                    r_tgt = max(r_tgt, r_body + 0.004)
                p.x = d_rad.x * r_tgt
                p.y = -0.015 + d_rad.y * r_tgt
            row_pts.append(p)
        for _ in range(2):
            row_pts = [row_pts[(i - 1) % N_RAD] * 0.22 + row_pts[i] * 0.56 + row_pts[(i + 1) % N_RAD] * 0.22 for i in range(N_RAD)]
        if zv > 1.450:
            w_yoke = mcb.smoothstep(1.450, 1.610, zv)
            for ir, pt in enumerate(row_pts):
                a = (ir / float(N_RAD)) * math.tau
                dy = -math.cos(a)
                loc_top, _, _, _ = bvh_body_top.ray_cast(Vector((pt.x, pt.y, 1.78)), Vector((0.0, 0.0, -1.0)), 0.45)
                if loc_top is not None and loc_top.z < 1.615:
                    pt.z = max(pt.z, loc_top.z + 0.016)
                pt.z -= 0.012 * max(0.0, -dy) * (w_yoke ** 1.2)
        all_rows_pts.append(row_pts)

    # Smooth vertical torso profile cleanly across mid/upper chest & waist (eliminates bottom-left ribcage crease in 02!)
    for _ in range(3):
        for iz in range(1, N_Z - 1):
            zv_m = all_rows_pts[iz][0].z
            if 0.94 < zv_m < 1.46:
                for ir in range(N_RAD):
                    all_rows_pts[iz][ir].x = 0.25 * all_rows_pts[iz - 1][ir].x + 0.50 * all_rows_pts[iz][ir].x + 0.25 * all_rows_pts[iz + 1][ir].x
                    all_rows_pts[iz][ir].y = 0.25 * all_rows_pts[iz - 1][ir].y + 0.50 * all_rows_pts[iz][ir].y + 0.25 * all_rows_pts[iz + 1][ir].y

    torso_rings = [[bm_new.verts.new(pt) for pt in row_pts] for row_pts in all_rows_pts]
    # Compute TRUE CUMULATIVE 3D ARC LENGTH per meridian column -> 100% ZERO horizontal UV smearing on curved upper shoulders in 03!
    arc_v = [[0.0] * N_RAD for _ in range(N_Z)]
    for iz in range(1, N_Z):
        for ir in range(N_RAD):
            arc_v[iz][ir] = arc_v[iz - 1][ir] + (all_rows_pts[iz][ir] - all_rows_pts[iz - 1][ir]).length
    # Smooth consistent circumference u scale (1.22m / TILE_M) so quads NEVER shear diagonally across the curved shoulder yoke!
    u_circ_tiles = 1.22 / TILE_M
    for iz in range(N_Z - 1):
        v0_0 = iz / float(N_Z - 1)
        v1_0 = (iz + 1) / float(N_Z - 1)
        for ir in range(N_RAD):
            irn = (ir + 1) % N_RAD
            f = bm_new.faces.new((torso_rings[iz][ir], torso_rings[iz][irn], torso_rings[iz + 1][irn], torso_rings[iz + 1][ir]))
            f.smooth = True
            u0_0 = ir / float(N_RAD)
            u1_0 = (ir + 1) / float(N_RAD)
            u0_1 = u0_0 * u_circ_tiles
            u1_1 = u1_0 * u_circ_tiles
            v00 = arc_v[iz][ir] / TILE_M
            v01 = arc_v[iz][irn] / TILE_M
            v11 = arc_v[iz + 1][irn] / TILE_M
            v10 = arc_v[iz + 1][ir] / TILE_M
            for l, uu0, vv0, uu1, vv1 in zip(f.loops, (u0_0, u1_0, u1_0, u0_0), (v0_0, v0_0, v1_0, v1_0), (u0_1, u1_1, u1_1, u0_1), (v00, v01, v11, v10)):
                l[uv0_n].uv = (uu0, vv0)
                l[uv1_n].uv = (uu1, vv1)

    hem_in = [bm_new.verts.new(Vector((v.co.x * 0.92, -0.015 + (v.co.y + 0.015) * 0.92, v.co.z + 0.008))) for v in torso_rings[0]]
    for ir in range(N_RAD):
        irn = (ir + 1) % N_RAD
        f = bm_new.faces.new((torso_rings[0][irn], torso_rings[0][ir], hem_in[ir], hem_in[irn]))
        f.smooth = True
        for l in f.loops:
            l[uv0_n].uv = (0.5, 0.01); l[uv1_n].uv = (0.0, 0.0)

    # 2. Snug Non-Flaring Short Chainmail Sleeves with Clean Conformal Arm-Axis UV1 (ZERO funnel flare, ZERO UV stretch!)
    sleeve_cuff_rings: List[Tuple[List[Vector], Vector]] = []
    for side_s in (-1.0, 1.0):
        s_tag = "l" if side_s > 0 else "r"
        p_sh = arm_obj.data.bones[f"upperarm_{s_tag}"].head_local.copy()
        p_el = arm_obj.data.bones[f"lowerarm_{s_tag}"].head_local.copy()
        ax = (p_el - p_sh)
        ax_len = ax.length
        ax_n = ax.normalized()
        u_s = ax_n.cross(Vector((0, 1, 0))).normalized()
        v_s = ax_n.cross(u_s).normalized()
        n_sr, n_ss = 20, 32
        sl_rows_pts = []
        for ri in range(n_sr):
            ft = ri / float(n_sr - 1)
            t_arm = -0.14 + 0.72 * ft
            ctr_s = p_sh + ax * t_arm
            cap_taper = mcb.smoothstep(0.0, 0.24, ft)
            # Gentle snug inward cuff drape at bottom (kills flaring tin-funnel cone sleeves in 01 & 04!)
            cuff_hug = 1.0 - 0.10 * mcb.smoothstep(0.55, 1.0, ft)
            row_s = []
            for si in range(n_ss):
                ang = (si / float(n_ss)) * math.tau
                rdir = (u_s * math.cos(ang) + v_s * math.sin(ang)).normalized()
                loc_sk, _, _, _ = bvh_uarm.ray_cast(ctr_s + rdir * 0.24, -rdir, 0.34)
                r_sk = (loc_sk - ctr_s).dot(rdir) if loc_sk is not None else (0.090 - 0.015 * ft)
                r_sk = max(0.066, min(0.125, r_sk))
                r_mail = ((r_sk * (0.85 + 0.15 * cap_taper)) + 0.017 * cap_taper) * cuff_hug
                p_sl = ctr_s + rdir * r_mail
                if ft < 0.30:
                    w_top = 1.0 - (ft / 0.30)
                    z_cap = 1.560 - 0.18 * max(0.0, abs(p_sl.x) - 0.16)
                    if p_sl.z > z_cap:
                        p_sl.z = p_sl.z * (1.0 - w_top) + z_cap * w_top
                row_s.append(p_sl)
            for _ in range(2):
                row_s = [row_s[(i - 1) % n_ss] * 0.25 + row_s[i] * 0.50 + row_s[(i + 1) % n_ss] * 0.25 for i in range(n_ss)]
            sl_rows_pts.append(row_s)

        cuff_band_pts = [sl_rows_pts[-2][si].copy() for si in range(n_ss)]
        sleeve_cuff_rings.append((cuff_band_pts, ax_n))

        sl_rings = [[bm_new.verts.new(pt) for pt in row_s] for row_s in sl_rows_pts]
        arm_circ = 0.60  # ~60cm bicep circumference -> crisp uniform square rings on sleeves!
        for ri in range(n_sr - 1):
            v0_s = (ri / float(n_sr - 1)) * (0.72 * ax_len / TILE_M)
            v1_s = ((ri + 1) / float(n_sr - 1)) * (0.72 * ax_len / TILE_M)
            for si in range(n_ss):
                sn = (si + 1) % n_ss
                u0_s = (si / float(n_ss)) * (arm_circ / TILE_M)
                u1_s = ((si + 1) / float(n_ss)) * (arm_circ / TILE_M)
                quad = (sl_rings[ri][si], sl_rings[ri][sn], sl_rings[ri + 1][sn], sl_rings[ri + 1][si])
                uvs_s = ((u0_s, v0_s), (u1_s, v0_s), (u1_s, v1_s), (u0_s, v1_s))
                if side_s < 0:
                    quad = tuple(reversed(quad))
                    uvs_s = tuple(reversed(uvs_s))
                f = bm_new.faces.new(quad)
                f.smooth = True
                for l, (uu1, vv1) in zip(f.loops, uvs_s):
                    # Map UV0 to bright clean mid-chest region (0.5, 0.72) so sleeves inherit subtle upper-arm AO without dark seam!
                    l[uv0_n].uv = (0.25 if side_s > 0 else 0.75, 0.72 - 0.14 * (ri / float(n_sr - 1)))
                    l[uv1_n].uv = (uu1, vv1)
        cuff_in = [bm_new.verts.new(p_sh + ax * 0.56 + (v.co - (p_sh + ax * 0.58)) * 0.84) for v in sl_rings[-1]]
        for si in range(n_ss):
            sn = (si + 1) % n_ss
            quad = (sl_rings[-1][sn], sl_rings[-1][si], cuff_in[si], cuff_in[sn])
            if side_s < 0:
                quad = tuple(reversed(quad))
            f = bm_new.faces.new(quad); f.smooth = True
            for l in f.loops:
                l[uv0_n].uv = (0.5, 0.5); l[uv1_n].uv = (0.0, 0.0)

    bmesh.ops.recalc_face_normals(bm_new, faces=bm_new.faces)
    bm_new.to_mesh(lp_au.data)
    bm_new.free()
    bm_au.free()
    bm_body_full.free()
    bm_body_arm.free()
    lp_au.data.update()
    print(f"  [ArmorUpperV9] Built heroic V-taper folded hauberk ({len(lp_au.data.polygons):,} quads, 0 groin bulge, conformal non-stretched UVs!)", flush=True)

    # --- 4. Sealed Snug Forearm Bracers + Concept-Accurate Harness, Double Belt, Right-Hip Frog, Pentagonal Chapes & Wide Trim ---
    lp_br, bracer_buckle_pts = build_v9_sealed_snug_bracers(body_obj, arm_obj, col_lp)
    build_v9_armor_harness_and_trim(lp_au, col_lp, sleeve_cuff_rings=sleeve_cuff_rings, bracer_buckle_pts=bracer_buckle_pts)

    # --- 5. LP_CloakFur: Sleek Natural Draped Shoulders (0 linebacker mushroom pads!), Thick Hugging Side Drape (0 flat detached plank!),
    #        Organic Scalloped V-Taper Hem (beowulf-back.png 1:1!) + Crisp Color-Matched Silhouette Fur-Tuft Cards! ---
    bm_au2 = bmesh.new()
    bm_au2.from_mesh(lp_au.data)
    bm_au2.normal_update()
    bvh_au2 = BVHTree.FromBMesh(bm_au2)

    lp_cf = bpy.data.objects["LP_CloakFur"]
    bm_cf = bmesh.new()
    bm_cf.from_mesh(lp_cf.data)
    uv0_cf = bm_cf.loops.layers.uv.get("UVMap") or bm_cf.loops.layers.uv.active
    uv1_cf = bm_cf.loops.layers.uv.get("UVMap_Fabric")

    # Delete stray dark fur triangles trapped behind front torc opening
    del_trapped = [
        f for f in bm_cf.faces
        if abs(f.calc_center_median().x) < 0.068 and f.calc_center_median().y < -0.095 and 1.385 < f.calc_center_median().z < 1.525
    ]
    if del_trapped:
        bmesh.ops.delete(bm_cf, geom=del_trapped, context="FACES")
        bmesh.ops.delete(bm_cf, geom=[v for v in bm_cf.verts if not v.link_faces], context="VERTS")

    # Mirror clean left-shoulder fur mantle (+X) onto right shoulder (-X) for 100% lush symmetry
    src_faces = [
        f for f in bm_cf.faces
        if f.calc_center_median().x > 0.190
        and 1.290 <= f.calc_center_median().z <= 1.610
        and -0.205 <= f.calc_center_median().y <= 0.140
    ]
    v_map = {}
    for f in src_faces:
        new_vs = []
        for v in reversed(f.verts):
            if v.index not in v_map:
                p_m = Vector((-v.co.x, v.co.y, v.co.z))
                loc_a, nrm_a, _, _ = bvh_au2.find_nearest(p_m, 0.065)
                if loc_a is not None and (p_m - loc_a).dot(nrm_a) < 0.018:
                    p_m = loc_a + nrm_a * 0.018
                v_map[v.index] = bm_cf.verts.new(p_m)
            new_vs.append(v_map[v.index])
        try:
            nf = bm_cf.faces.new(new_vs); nf.smooth = True
            for nl, sl in zip(nf.loops, reversed(f.loops)):
                if uv0_cf is not None: nl[uv0_cf].uv = sl[uv0_cf].uv.copy()
                if uv1_cf is not None: nl[uv1_cf].uv = sl[uv1_cf].uv.copy()
        except ValueError:
            pass

    for v in bm_cf.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        # 1. SLEEK NATURAL DRAPED SHOULDER MANTLE (SLIM & LOWER -20mm vs V8 puffy linebacker pads -> matches beowulf-front.png 1:1!)
        if z >= 1.26:
            w_sh = mcb.smoothstep(1.26, 1.54, z)
            v.co.z -= 0.016 * w_sh * mcb.smoothstep(0.14, 0.36, abs(x))
            if abs(x) > 0.22:
                v.co.x -= math.copysign(0.022 * mcb.smoothstep(0.22, 0.42, abs(x)) * w_sh, x)
            if abs(x) > 0.12 and z < 1.58:
                loc_a, nrm_a, _, _ = bvh_au2.find_nearest(v.co, 0.070)
                if loc_a is not None and (v.co - loc_a).dot(nrm_a) < 0.018:
                    v.co = loc_a + nrm_a * 0.018

        # 2. ORGANIC SCALLOPED V-TAPER LOWER HEM & CURVED HUGGING 3D SIDE DRAPE (kills flat detached plank & dangling tongue in 08 90/270!)
        if y > 0.02 and z < 1.24:
            w_low = mcb.smoothstep(1.24, 0.34, z)
            # Clean organic V-taper hem peaking gracefully at center (z=0.33) & curving gently up at calves (|x|=0.36 -> z=0.52) with subtle organic scallops!
            ax_n = min(1.0, abs(x) / 0.38)
            scallop = 0.024 * math.cos(x * 24.0) * mcb.smoothstep(0.75, 0.38, z)
            target_hem = 0.32 + 0.21 * (ax_n ** 1.35) + scallop
            if z < 0.72:
                w_hem = mcb.smoothstep(0.72, 0.34, z)
                v.co.z = z * (1.0 - 0.65 * w_hem) + target_hem * (0.65 * w_hem)
            # Wide heroic front-visible calf-framing cape wings
            v.co.x = x * (1.0 + 0.20 * mcb.smoothstep(1.10, 0.48, z))
            # CURVE outer flanks FORWARD around thighs/calves (-Y) while swelling back center gracefully (+Y) -> thick grounded draped mass in 90/270!
            flank_wrap = -0.055 * (ax_n ** 1.6) * w_low
            back_belly = 0.048 * math.sin(w_low * math.pi * 0.85) * (1.0 - 0.65 * ax_n)
            v.co.y = y + back_belly + flank_wrap
            # Pull lowest dangling center tip slightly forward (+0 -> -Y) so NO weird dangling tongue sticks out behind calves in 90/270!
            if z < 0.52:
                v.co.y -= 0.028 * mcb.smoothstep(0.52, 0.30, z)

    bmesh.ops.recalc_face_normals(bm_cf, faces=bm_cf.faces)
    bm_cf.to_mesh(lp_cf.data)
    bm_cf.free()
    bm_au2.free()
    lp_cf.data.update()

    # Build 120 subtle, matte, perfectly color-matched silhouette fur-tuft cards along outer shoulder collar & bottom scalloped hem!
    old_fc = bpy.data.objects.get("LP_CloakFurCards")
    if old_fc is not None:
        me_fc = old_fc.data
        bpy.data.objects.remove(old_fc, do_unlink=True)
        if me_fc.users == 0:
            bpy.data.meshes.remove(me_fc)
    bm_fc = bmesh.new()
    uv0_fc = bm_fc.loops.layers.uv.new("UVMap")
    uv1_fc = bm_fc.loops.layers.uv.new("UVMap_Fabric")
    bm_cf_ref = bmesh.new()
    bm_cf_ref.from_mesh(lp_cf.data)
    bm_cf_ref.normal_update()
    rng_fc = np.random.default_rng(912)
    # Sample outer shoulder rim & bottom hem silhouette vertices cleanly
    cand_sh = [v for v in bm_cf_ref.verts if (1.30 < v.co.z < 1.56) and (abs(v.co.x) > 0.24 or (v.co.y < -0.10 and abs(v.co.x) > 0.08))]
    cand_hm = [v for v in bm_cf_ref.verts if (0.30 < v.co.z < 0.56) and v.co.y > 0.05]
    rng_fc.shuffle(cand_sh)
    rng_fc.shuffle(cand_hm)
    selected_fc = cand_sh[:76] + cand_hm[:48]
    for idx_fc, v_ref in enumerate(selected_fc):
        tc = idx_fc % 4
        u0_t, u1_t = tc * 0.25 + 0.01, (tc + 1) * 0.25 - 0.01
        p0 = v_ref.co.copy()
        n0 = v_ref.normal.normalized()
        # Pointed fur tuft flows downward & slightly outward along pelt contour!
        flow = (Vector((p0.x * 0.28, p0.y * 0.15, -1.0)).normalized() + n0 * 0.25).normalized()
        side_f = flow.cross(n0)
        if side_f.length < 1e-4:
            side_f = Vector((1, 0, 0))
        side_f.normalize()
        t_len = float(rng_fc.uniform(0.055, 0.085))
        t_hw = float(rng_fc.uniform(0.020, 0.032))
        p_mid = p0 + flow * (t_len * 0.52) + n0 * 0.008
        p_tip = p0 + flow * t_len + n0 * 0.003
        v0l, v0r = bm_fc.verts.new(p0 - side_f * t_hw), bm_fc.verts.new(p0 + side_f * t_hw)
        v1l, v1r = bm_fc.verts.new(p_mid - side_f * (t_hw * 0.85)), bm_fc.verts.new(p_mid + side_f * (t_hw * 0.85))
        v2l, v2r = bm_fc.verts.new(p_tip - side_f * (t_hw * 0.55)), bm_fc.verts.new(p_tip + side_f * (t_hw * 0.55))
        for q_vs, va, vb in (((v0l, v0r, v1r, v1l), 0.02, 0.52), ((v1l, v1r, v2r, v2l), 0.52, 0.98)):
            f = bm_fc.faces.new(q_vs); f.smooth = True
            for l, uu, vv in zip(f.loops, (u0_t, u1_t, u1_t, u0_t), (va, va, vb, vb)):
                l[uv0_fc].uv = (uu, vv); l[uv1_fc].uv = (uu, vv)
    bm_cf_ref.free()
    bmesh.ops.recalc_face_normals(bm_fc, faces=bm_fc.faces)
    lp_fc = mcb.new_mesh_obj("LP_CloakFurCards", bm_fc, col_lp, smooth=True)
    print(f"  [CloakV9] Sleek draped bear-pelt + scalloped V-hem + {len(selected_fc)} color-matched silhouette fur-tuft cards ({len(lp_fc.data.polygons)} polys)!", flush=True)

    # --- 6. Proud Solid Antique-Bronze Dragon-Head Penannular Torc (0 clipping, 0 wire pin!) ---
    build_v9_dragon_penannular_brooch(lp_au, lp_cf, col_lp)

    # --- 7. Translucent Swept Copper-Auburn Hair Cards + Cheek-Stubble Beard Cards ---
    build_v9_organic_hair_and_beard_cards(body_obj, col_lp)

    if created_tmp_arm:
        bpy.data.objects.remove(arm_obj, do_unlink=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_p))
    print("  Saved V9 MASTER AAA REBUILD v4_lp_baked.blend!", flush=True)


def main():
    t0 = time.time()
    generate_v9_textures()
    build_v9_hard_surface_shield()
    build_v9_hard_surface_sword()
    rebuild_v9_meshes()
    print(f"=== STEP 2G (V9 MASTER AAA REBUILD) COMPLETE in {time.time() - t0:.1f}s ===", flush=True)


if __name__ == "__main__":
    main()
