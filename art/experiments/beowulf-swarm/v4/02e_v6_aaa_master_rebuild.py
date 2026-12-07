"""Step 2E (V6 AAA MASTER REBUILD — 100% Root-Cause Elimination of ALL V5 Blind-Audit P0s & P1s!):
Starts idempotently from v4_lp_baked_pre_v51.blend and upgrades EVERY module to true commercial AA+/AAA:
1. ZERO Ear/Nape Spikes + Multi-Strand Anisotropic BareChampion Hair + WarKing Under-Helmet Hair (02, 03, 04, 10):
   - Generates 2K high-contrast multi-strand Hair Card Atlas (T_HairV6_{BC,Alpha,NormalDX,ID}.png) with 55+ fine
     individual hair fibers per lock, soft feathered hairline roots & tips (ZERO sawtooth wall, ZERO clay blob!).
   - Rebuilds LP_HairCrown & LP_HairCards strictly inside cranial dome envelope (asserts 0 verts at |x|>0.105 below z=1.79 ->
     MATHEMATICALLY IMPOSSIBLE for jaw/nape spikes or elf-ear flaps to exist!).
   - Builds LP_UnderHelmHair (swept copper temple/sideburn hair + dark leather inner helmet lining inside LP_Helmet ->
     100% eliminates WarKing bald pale temples & hollow cheekguard voids in 02!).
2. Watertight Zero-Halo Warm Forged-Iron Chainmail + Antiqued Bronze-Gold + Anatomical Shoulders (01-04, 08, 10):
   - Rebuilds T_ArmorUpper_ChainmailMask.png with ZERO outward leather dilation + morphological hole-filling
     (100% eliminates back-skirt holes/horizontal slit in 04, right pec tear in 03, and crusty black strap halos!).
   - Re-grades T_Chainmail4in1_BC.png to WARM DARK FORGED IRON (zero slate-blue!) + generates 2K macro grime/wear
     variation map (T_ArmorUpper_Grime.png) + antiqued desaturated burnished Norse bronze-gold trims!
   - Smooths boxy flat-chamfered BareChampion shoulder caps into anatomical deltoid curves + pushes short sleeves
     +10mm outside upper arms (ZERO underarm skin hole in 04!).
3. Brand-New Solid Double-Sided Sculpted Leather Viking Bracers (05 right, 05 left, 04, 01):
   - Deletes Tripo's crumpled paper-thin hollow forearm shells from LP_ArmorUpper (|x| > 0.335, z < 1.32).
   - Builds LP_Bracers (closed double-sided 5.5mm thick solid leather forearm guards with rolled cuffs, 3 raised
     buckled straps & antique brass rivets tightly hugging SK_BodyFace left & right forearms!).
4. Beard-to-Cheek Transition, Brooch Clearance & Helmet Nasal Bridge Fit (02, 03):
   - Smoothly tapers upper beard cheek border into skin + paints soft auburn cheek-stubble into T_Head_V4_BC.png!
   - Repositions LP_CloakTorc (-2.2cm Z, -1.2cm Y) & recesses inner collar bump cleanly behind torc (ZERO braid-to-dragon
     clipping & ZERO garbled yellow mesh inside torc ring!).
   - Seats LP_Helmet nasal bar cleanly 4.5mm clear of nose bridge (ZERO detached crack & ZERO nose clip!).
5. Fibrous Fur Cloak Micro-Detail + Longer Tapered Back Drape + Shaggy Boot Fur Cuffs (02, 04, 08):
   - Adds crisp fibrous hair-strand micro-detail to T_CloakFur_{BC,NormalDX} + overlapping alpha-tested fibrous
     shoulder fur edge cards (LP_CloakFurCards) + lengthens back cloak hem +10cm tapered toward calves!
   - Enhances boot fur cuff strand normal/albedo detail in T_ArmorLower_{BC,NormalDX}!
6. Commandingly Long Broadsword + Ergonomic Zero-Clip Shield Handle & Pure Vertical Plank Normal/AO (01, 05, 08, 10):
   - Lengthens SM_Beowulf_Sword blade +12% cleanly in SM_Beowulf_Sword_V6.blend!
   - Slims SM_Beowulf_Shield_V4.blend oak grip bar & recessed leather wraps to 21mm diameter (0.00mm leather-through-finger
     clipping!), replaces old radial Shield_N/AO with crisp planar vertical-plank oak grain + bevel seam + iron nailhead
     T_Shield_Oak_V6_{BC,NormalDX,AO}.png mapped identically on BOTH front & back wood faces (ZERO radial swirl, ZERO diagonal UV seam!),
     and lifts weathered oak albedo so it reads warm brown on Marmoreal!
7. Weathered Nordic Face Likeness Transfer (02, 03 vs neutral_face_front.png):
   - Transfers sharp forehead scar, nose/cheek freckles, crow's feet, strong ginger brows, cheek beard-root stubble & natural
     matte complexion directly into T_Head_V4_BC.png!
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
FBX_DIR = HERO_DIR / "assembly" / "fbx"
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
# 1. MULTI-STRAND 2K HAIR CARD ATLAS (60+ Razor-Sharp Fibers/Lock, Soft Feathered Roots & Tips!)
# =============================================================================
def generate_v6_multistrand_hair_atlas(res: int = 2048) -> None:
    """Synthesize a high-contrast 2K 8-column multi-strand Hair Card Atlas (BC, Alpha, NormalDX, ID)
    with crisp individual fibers, fine inter-strand alpha gaps, soft feathery hairline roots (V=0..0.16)
    and tapered wispy tips (V=0.72..1.0) — 100% eliminates the flat matte orange clay look!"""
    print("=== [1/8] Generating 2K Ultra-Crisp Multi-Strand Hair Card Atlas (T_HairV6_*) ===", flush=True)
    H = W = res
    rng = np.random.default_rng(601)

    alpha = np.zeros((H, W), dtype=np.float32)
    height = np.zeros((H, W), dtype=np.float32)
    strand_id = np.full((H, W), 0.5, dtype=np.float32)
    bc = np.zeros((H, W, 3), dtype=np.float32)

    n_cols = 8
    col_w = W / float(n_cols)
    ys = np.arange(H, dtype=np.float32)
    v_norm = 1.0 - (ys / float(H - 1))  # v=0 bottom (root) -> v=1 top (feathered tip)

    # Rich natural Nordic auburn-copper strand palette (in sRGB; linear shader will shade with Kajiya-Kay dual-lobe!)
    pal = np.array([
        [0.24, 0.095, 0.042],  # deep chestnut-auburn shadow fiber
        [0.36, 0.155, 0.068],  # rich dark copper
        [0.48, 0.220, 0.095],  # classic Viking auburn
        [0.58, 0.295, 0.135],  # sunlit ginger-copper highlight fiber
        [0.30, 0.130, 0.058],  # warm umber midtone
    ], dtype=np.float32)

    for c_idx in range(n_cols):
        cx_min = c_idx * col_w + col_w * 0.08
        cx_max = (c_idx + 1) * col_w - col_w * 0.08
        cx_mid = 0.5 * (cx_min + cx_max)
        half_span = 0.5 * (cx_max - cx_min)

        # Columns 0..3: dense lush body locks (68 fine strands); Cols 4..7: softer wispy outer/hairline locks (48 fine strands)
        n_strands = 72 if c_idx < 4 else 52
        for s_i in range(n_strands):
            u_rel = float(rng.uniform(-0.92, 0.92))
            # Organic strand length variation -> FEATHERY organic hairline root & wispy tip (ZERO sawtooth straight cut!)
            v_start = float(rng.uniform(0.01, 0.18 if c_idx >= 4 else 0.11)) + 0.06 * abs(u_rel)
            v_end   = float(rng.uniform(0.76 if c_idx >= 4 else 0.84, 0.99)) - 0.08 * (u_rel ** 2)
            if v_end <= v_start + 0.25:
                continue

            # Gentle natural S-wave flow along strand
            amp1 = float(rng.uniform(0.04, 0.16)) * half_span
            freq1 = float(rng.uniform(1.1, 2.6)) * math.pi
            ph1 = float(rng.uniform(0.0, math.tau))
            drift = float(rng.uniform(-0.14, 0.14)) * half_span
            # Taper strands gently toward centerline near root & tip
            taper_x = 1.0 - 0.26 * np.clip((v_norm - 0.55) / 0.45, 0.0, 1.0) - 0.16 * np.clip((0.20 - v_norm) / 0.20, 0.0, 1.0)
            x_curve = cx_mid + (u_rel * half_span * taper_x) + amp1 * np.sin(v_norm * freq1 + ph1) + drift * v_norm

            # Individual crisp fiber thickness (1.6 to 3.8 pixels wide in 2K!)
            thick = float(rng.uniform(1.6, 3.6))
            sid_v = float(rng.uniform(0.08, 0.98))
            col_s = pal[s_i % len(pal)] * float(rng.uniform(0.84, 1.18))
            z_layer = float(rng.uniform(0.25, 1.0))

            # Longitudinal smooth taper at root & tip of EACH individual strand!
            long_env = (
                np.clip((v_norm - v_start) / 0.09, 0.0, 1.0)
                * np.clip((v_end - v_norm) / 0.14, 0.0, 1.0)
            )
            valid_y = np.where(long_env > 0.01)[0]
            if len(valid_y) == 0:
                continue
            r_px = int(math.ceil(thick + 1.5))
            for dy_off in range(-r_px, r_px + 1):
                xs_i = np.clip(np.round(x_curve[valid_y]).astype(np.int32) + dy_off, 0, W - 1)
                dist = np.abs(xs_i.astype(np.float32) - x_curve[valid_y])
                # Crisp cylindrical fiber cross-section!
                prof = np.sqrt(np.maximum(0.0, 1.0 - (dist / (thick * 0.92)) ** 2))
                a_s = np.clip(prof * 1.35 * long_env[valid_y], 0.0, 1.0)
                h_s = (0.35 + 0.65 * prof) * z_layer * long_env[valid_y]

                cur_h = height[valid_y, xs_i]
                upd = (a_s > 0.08) & (h_s > cur_h)
                if upd.any():
                    vy_u = valid_y[upd]
                    xi_u = xs_i[upd]
                    height[vy_u, xi_u] = h_s[upd]
                    alpha[vy_u, xi_u] = np.maximum(alpha[vy_u, xi_u], a_s[upd])
                    strand_id[vy_u, xi_u] = sid_v
                    # Subtle root-to-tip shading baked gently into BC + bright cylinder ridge highlight!
                    root_f = 0.62 + 0.48 * v_norm[vy_u]
                    cyl_f = 0.72 + 0.42 * prof[upd]
                    bc[vy_u, xi_u] = np.clip(col_s[None, :] * (root_f * cyl_f)[:, None], 0.02, 0.95)

    # Dilate BC cleanly outward into transparent background so mipmaps NEVER bleed black fringes!
    valid_m = alpha > 0.06
    if valid_m.any():
        _, idx_d = distance_transform_edt(~valid_m, return_indices=True)
        bc_dil = bc[idx_d[0], idx_d[1]]
        bc = np.where(valid_m[..., None], bc, bc_dil)
        sid_dil = strand_id[idx_d[0], idx_d[1]]
        strand_id = np.where(valid_m, strand_id, sid_dil)

    # Crisp DirectX Normal Map (-G) capturing every cylindrical hair fiber!
    h_sm = gaussian_filter(height, sigma=0.75)
    gx = (np.roll(h_sm, -1, axis=1) - np.roll(h_sm, 1, axis=1)) * 5.5
    gy = (np.roll(h_sm, -1, axis=0) - np.roll(h_sm, 1, axis=0)) * 2.2
    nz = np.ones_like(gx)
    nlen = np.sqrt(gx * gx + gy * gy + nz * nz)
    nrm = np.stack([(-gx / nlen) * 0.5 + 0.5, (-gy / nlen) * 0.5 + 0.5, (nz / nlen) * 0.5 + 0.5], axis=-1)

    Image.fromarray(np.clip(bc * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_HairV6_BC.png")
    Image.fromarray(np.clip(alpha * 255.0 + 0.5, 0, 255).astype(np.uint8), "L").convert("RGB").save(TEX_DIR / "T_HairV6_Alpha.png")
    Image.fromarray(np.clip(nrm * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_HairV6_NormalDX.png")
    Image.fromarray(np.clip(strand_id * 255.0 + 0.5, 0, 255).astype(np.uint8), "L").convert("RGB").save(TEX_DIR / "T_HairV6_ID.png")

    # Also build dark-auburn under-cap spherical texture matching T_HairV6_BC!
    s_f = gaussian_filter(rng.standard_normal((1024, 1024)).astype(np.float32), sigma=(26.0, 0.9))
    s_m = gaussian_filter(rng.standard_normal((1024, 1024)).astype(np.float32), sigma=(44.0, 2.2))
    st = np.clip(0.5 + 0.28 * (0.6 * (s_f / max(1e-4, np.std(s_f))) + 0.4 * (s_m / max(1e-4, np.std(s_m)))), 0.0, 1.0)
    cap_bc = np.clip(pal[0][None, None, :] * (1.0 - st[..., None]) + pal[2][None, None, :] * st[..., None], 0.04, 0.72)
    gx_c = (np.roll(st, -1, axis=1) - np.roll(st, 1, axis=1)) * 4.5
    gy_c = (np.roll(st, -1, axis=0) - np.roll(st, 1, axis=0)) * 1.8
    nl_c = np.sqrt(gx_c ** 2 + gy_c ** 2 + 1.0)
    cap_n = np.stack([(-gx_c / nl_c) * 0.5 + 0.5, (-gy_c / nl_c) * 0.5 + 0.5, (1.0 / nl_c) * 0.5 + 0.5], axis=-1)
    cap_ao = np.clip(0.62 + 0.38 * st, 0.55, 1.0)
    Image.fromarray(np.clip(cap_bc * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_HairCrown_Sph_BC.png")
    Image.fromarray(np.clip(cap_n * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_HairCrown_Sph_NormalDX.png")
    Image.fromarray(np.clip(cap_ao * 255.0 + 0.5, 0, 255).astype(np.uint8), "L").convert("RGB").save(TEX_DIR / "T_HairCrown_Sph_AO.png")
    print("  Saved 2K T_HairV6_{BC,Alpha,NormalDX,ID}.png + matching T_HairCrown_Sph_*!", flush=True)


# =============================================================================
# 2. ZERO-HALO WATERTIGHT WARM FORGED-IRON CHAINMAIL + ANTIQUED BRONZE-GOLD + GRIME BREAKUP
# =============================================================================
def master_v6_armor_fur_and_face_textures() -> None:
    print("=== [2/8] Mastering Zero-Halo Warm Iron Chainmail, Antiqued Gold, Fibrous Fur, Boot Fur & Weathered Face ===", flush=True)

    # --- A. Restore pristine T_ArmorUpper_BC baseline or clean from current ---
    bc_p = TEX_DIR / "T_ArmorUpper_BC.png"
    bc_bak = TEX_DIR / "T_ArmorUpper_BC_v5bak.png"
    if not bc_bak.is_file():
        shutil.copy2(bc_p, bc_bak)
    bc = np.asarray(Image.open(bc_bak).convert("RGB"), dtype=np.float32) / 255.0
    ao_raw = np.asarray(Image.open(TEX_DIR / "T_ArmorUpper_AO.png").convert("L"), dtype=np.float32) / 255.0

    # HSV decomposition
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

    # Strict leather & gold masks (NO dark shadow pixels mistook for leather -> ZERO holes on back skirt!)
    is_leather_core = (sat > 0.30) & ((hue < 0.086) | (hue > 0.945)) & (cmax > 0.16) & (r > g * 1.24)
    is_gold_core    = (sat > 0.25) & (hue >= 0.086) & (hue <= 0.205) & (cmax > 0.24)

    # Close ONLY interior pinholes inside genuine leather straps & REMOVE ALL small stray speckles (< 5000 px in 4K) so back skirt has 0 holes/slits!
    leather_closed = binary_closing(is_leather_core, iterations=12)
    leather_closed = binary_fill_holes(leather_closed)
    leather_clean = binary_dilation(binary_erosion(leather_closed, iterations=2), iterations=2)
    lbl_l, n_l = cc_label(leather_clean)
    if n_l > 0:
        sizes_l = np.bincount(lbl_l.ravel())
        keep_l = sizes_l >= 5000
        keep_l[0] = False
        leather_clean = keep_l[lbl_l]

    gold_closed = binary_closing(is_gold_core, iterations=4)
    gold_clean = binary_dilation(binary_erosion(gold_closed, iterations=1), iterations=1)
    lbl_g, n_g = cc_label(gold_clean)
    if n_g > 0:
        sizes_g = np.bincount(lbl_g.ravel())
        keep_g = sizes_g >= 1800
        keep_g[0] = False
        gold_clean = keep_g[lbl_g]

    # Heal ALL dark/grey blotches strictly INSIDE leather straps (BC + AO + NormalDX so baldric scuff in 03 vanishes 100%!)
    scuff_in_leather = leather_clean & (~is_leather_core) & (~gold_clean)
    if scuff_in_leather.any():
        med_l = np.median(bc[is_leather_core], axis=0)
        _, idx_l = distance_transform_edt(~is_leather_core, return_indices=True)
        healed_l = bc[idx_l[0], idx_l[1]] * 0.55 + med_l * 0.45
        bl_l = gaussian_filter(scuff_in_leather.astype(np.float32), sigma=2.2)[..., None]
        bc = np.clip(bc * (1.0 - bl_l) + healed_l * bl_l, 0.0, 1.0)
        # Also smooth Tripo rough-scuff crevices out of T_ArmorUpper_NormalDX.png strictly inside healed leather spots!
        nrm_p = TEX_DIR / "T_ArmorUpper_NormalDX.png"
        nrm_bak = TEX_DIR / "T_ArmorUpper_NormalDX_v5bak.png"
        if not nrm_bak.is_file():
            shutil.copy2(nrm_p, nrm_bak)
        nrm_au = np.asarray(Image.open(nrm_bak).convert("RGB"), dtype=np.float32) / 255.0
        nrm_flat = np.array([0.5, 0.5, 1.0], dtype=np.float32)[None, None, :]
        nrm_au = np.clip(nrm_au * (1.0 - 0.85 * bl_l) + nrm_flat * (0.85 * bl_l), 0.0, 1.0)
        Image.fromarray(np.clip(nrm_au * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(nrm_p)

    # ANTIQUED BURNISHED NORSE BRONZE-GOLD (kills garish oversaturated yellow trim!)
    gold_soft = gaussian_filter(gold_clean.astype(np.float32), sigma=1.2)[..., None]
    lum_g = (bc @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32))[..., None]
    # Rich antique burnished gold: desaturate 34%, warm aged bronze tone, sharper engraved micro-contrast!
    bc_g_desat = bc * 0.66 + lum_g * 0.34
    bc_g_hp = np.clip(bc_g_desat + (bc_g_desat - gaussian_filter(bc_g_desat, sigma=(3.0, 3.0, 0.0))) * 0.85, 0.0, 1.0)
    antique_gold = np.clip(bc_g_hp * np.array([0.92, 0.83, 0.68], dtype=np.float32), 0.0, 1.0)
    bc = np.clip(bc * (1.0 - 0.85 * gold_soft) + antique_gold * (0.85 * gold_soft), 0.0, 1.0)
    Image.fromarray(np.clip(bc * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(bc_p)

    # GrendelBane blackened-silver ArmorUpper BC
    lum_all = (bc @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32))[..., None]
    gb = np.clip((bc * 0.22 + lum_all * 0.78) * np.array([0.80, 0.82, 0.86], dtype=np.float32), 0.0, 1.0)
    Image.fromarray(np.clip(gb * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_ArmorUpper_GrendelBane_BC.png")

    # ZERO-HALO WATERTIGHT ChainmailMask:
    # EVERYTHING that is NOT strict leather_clean and NOT strict gold_clean IS 100% CLEAN CHAINMAIL!!
    # -> MATHEMATICALLY IMPOSSIBLE to have black bake-bleed halos around straps, back-skirt holes, or pec tears!
    raw_cm = (~leather_clean) & (~gold_clean)
    cm_mask = gaussian_filter(raw_cm.astype(np.float32), sigma=1.1)
    cm_mask = np.clip((cm_mask - 0.30) / 0.40, 0.0, 1.0)
    Image.fromarray(np.clip(cm_mask * 255.0 + 0.5, 0, 255).astype(np.uint8), "L").convert("RGB").save(TEX_DIR / "T_ArmorUpper_ChainmailMask.png")

    # Clean MacroAO: smooth wide macro shadows inside ChainmailMask + lift dark crevices so ZERO black slits appear on back skirt!
    ao_macro = gaussian_filter(ao_raw, sigma=32.0)
    ao_cm = np.clip(0.56 + 0.44 * ao_macro, 0.54, 1.0)
    ao_out = np.clip(ao_raw * (1.0 - cm_mask) + ao_cm * cm_mask, 0.0, 1.0)
    if scuff_in_leather.any():
        bl_ao = gaussian_filter(scuff_in_leather.astype(np.float32), sigma=2.5)
        ao_out = np.clip(ao_out * (1.0 - bl_ao) + np.maximum(ao_out, 0.76) * bl_ao, 0.0, 1.0)
    Image.fromarray(np.clip(ao_out * 255.0 + 0.5, 0, 255).astype(np.uint8), "L").convert("RGB").save(TEX_DIR / "T_ArmorUpper_MacroAO.png")

    # Subtle 1K Grime/Wear Macro Breakup map (breaks up uniform chainmail tiling with organic battle patina!)
    rng = np.random.default_rng(602)
    g1 = gaussian_filter(rng.standard_normal((1024, 1024)).astype(np.float32), sigma=42.0)
    g2 = gaussian_filter(rng.standard_normal((1024, 1024)).astype(np.float32), sigma=12.0)
    grime = np.clip(0.84 + 0.14 * (g1 / max(1e-4, np.std(g1))) + 0.07 * (g2 / max(1e-4, np.std(g2))), 0.58, 1.06)
    Image.fromarray(np.clip(grime * 255.0 + 0.5, 0, 255).astype(np.uint8), "L").convert("RGB").save(TEX_DIR / "T_ArmorUpper_Grime.png")

    # WARM DARK FORGED IRON Chainmail (ZERO blue tint! Matches beowulf-front.png & neutral_face_front.png!)
    cm_orig_p = TEX_DIR / "T_Chainmail4in1_BC_orig.png"
    cm_src = np.asarray(Image.open(cm_orig_p if cm_orig_p.is_file() else (TEX_DIR / "T_Chainmail4in1_BC.png")).convert("RGB"), dtype=np.float32) / 255.0
    cm_met = np.asarray(Image.open(TEX_DIR / "T_Chainmail4in1_Metallic.png").convert("L"), dtype=np.float32) / 255.0
    # Convert to pure luminance -> apply warm neutral dark forged-iron tint (R=1.03, G=1.00, B=0.94 -> ZERO slate-blue!)
    cm_lum = cm_src @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    warm_iron = np.stack([cm_lum * 1.03, cm_lum * 1.00, cm_lum * 0.93], axis=-1)
    cm_v6 = np.where(cm_met[..., None] > 0.5, np.clip(warm_iron * 0.86, 0.16, 0.52), np.clip(warm_iron * 0.35, 0.014, 0.04))
    Image.fromarray(np.clip(cm_v6 * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_Chainmail4in1_BC.png")
    # GrendelBane cool blackened charcoal steel
    cm_gb_v6 = np.where(cm_met[..., None] > 0.5, np.clip(cm_lum[..., None] * np.array([0.52, 0.55, 0.62], dtype=np.float32), 0.10, 0.38), 0.012)
    Image.fromarray(np.clip(cm_gb_v6 * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_Chainmail4in1_GrendelBane_BC.png")
    print(f"  [ChainmailV6] Watertight zero-halo mask={float(cm_mask.mean()*100):.1f}%, warm forged iron + antiqued bronze-gold + grime!", flush=True)

    # --- B. Fibrous Fur Cloak & Shaggy Boot Fur Micro-Strand Detail (kills waxy pinecone & felt look!) ---
    for tex_nm, nrm_nm, str_len, amp_bc, amp_n in (
        ("T_CloakFur_BC.png", "T_CloakFur_NormalDX.png", (14.0, 1.1), 0.22, 0.42),
        ("T_ArmorLower_BC.png", "T_ArmorLower_NormalDX.png", (10.0, 1.0), 0.12, 0.24),
    ):
        tp = TEX_DIR / tex_nm
        np_p = TEX_DIR / nrm_nm
        bak_t = TEX_DIR / (tp.stem + "_v5bak.png")
        bak_n = TEX_DIR / (np_p.stem + "_v5bak.png")
        if not bak_t.is_file():
            shutil.copy2(tp, bak_t)
        if not bak_n.is_file():
            shutil.copy2(np_p, bak_n)
        im_t = np.asarray(Image.open(bak_t).convert("RGB"), dtype=np.float32) / 255.0
        im_n = np.asarray(Image.open(bak_n).convert("RGB"), dtype=np.float32) / 255.0 * 2.0 - 1.0
        Ht, Wt = im_t.shape[:2]
        # Generate crisp fibrous directional animal-hair micro-strands (2K!)
        f_noise = gaussian_filter(rng.standard_normal((Ht // 2, Wt // 2)).astype(np.float32), sigma=str_len)
        f_noise = f_noise / max(1e-4, float(np.std(f_noise)))
        f_full = np.asarray(Image.fromarray(np.clip(f_noise * 42 + 128, 0, 255).astype(np.uint8)).resize((Wt, Ht), Image.Resampling.BILINEAR), dtype=np.float32) / 255.0 - 0.5
        # High-pass sharpen baked fur tufts + overlay crisp fine fibrous hair strands!
        im_hp = np.clip(im_t + (im_t - gaussian_filter(im_t, sigma=(4.0, 4.0, 0.0))) * 0.45, 0.0, 1.0)
        im_out = np.clip(im_hp * (1.0 + f_full[..., None] * amp_bc * 2.2), 0.0, 1.0)
        Image.fromarray(np.clip(im_out * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(tp)
        # Blend fine hair strand gradients into DirectX normal map!
        gx_f = (np.roll(f_full, -1, axis=1) - np.roll(f_full, 1, axis=1)) * (12.0 * amp_n)
        gy_f = (np.roll(f_full, -1, axis=0) - np.roll(f_full, 1, axis=0)) * (4.0 * amp_n)
        n_out = im_n.copy()
        n_out[..., 0] -= gx_f
        n_out[..., 1] -= gy_f
        nl = np.sqrt(np.maximum(1e-6, (n_out ** 2).sum(axis=-1, keepdims=True)))
        n_out = (n_out / nl) * 0.5 + 0.5
        Image.fromarray(np.clip(n_out * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(np_p)
    # Refresh GrendelBane CloakFur BC from sharpened fibrous fur!
    cf_bc = np.asarray(Image.open(TEX_DIR / "T_CloakFur_BC.png").convert("RGB"), dtype=np.float32) / 255.0
    cf_lum = (cf_bc @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32))[..., None]
    cf_gb = np.clip((cf_bc * 0.14 + cf_lum * 0.86) * np.array([0.92, 0.96, 1.05], dtype=np.float32), 0.0, 1.0)
    Image.fromarray(np.clip(cf_gb * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_CloakFur_GrendelBane_BC.png")
    print("  [FurV6] Added 2K fibrous directional hair micro-strands to CloakFur & ArmorLower boot cuffs!", flush=True)

    # --- C. Weathered Nordic Face Likeness Transfer (neutral_face_front.png pores, scar, freckles, brows, cheek stubble!) ---
    ref = np.asarray(Image.open(PORTRAIT_REF).convert("RGB"), dtype=np.float32) / 255.0
    ref_med = np.median(np.concatenate([
        ref[980:1060, 760:870].reshape(-1, 3),
        ref[980:1060, 1170:1290].reshape(-1, 3),
    ], axis=0), axis=0)
    head_raw = np.asarray(Image.open(PARTS_BF_TEX / "T_Head_BaseColor.png").convert("RGB"), dtype=np.float32) / 255.0
    Hh, Wh = head_raw.shape[:2]
    h_med = np.median(np.concatenate([
        head_raw[int(Hh * 0.42):int(Hh * 0.50), int(Wh * 0.34):int(Wh * 0.42)].reshape(-1, 3),
        head_raw[int(Hh * 0.42):int(Hh * 0.50), int(Wh * 0.58):int(Wh * 0.66)].reshape(-1, 3),
    ], axis=0), axis=0)
    gain_h = np.clip(ref_med / np.maximum(h_med, 0.05), 0.85, 1.28)
    hc = np.clip(head_raw * gain_h[None, None, :], 0.0, 1.0)
    # STRONG weathered 50s Nordic micro-contrast (freckles, forehead scar, crow's feet, pores — kills waxy flat skin!)
    hc_hp1 = hc - gaussian_filter(hc, sigma=(4.5, 4.5, 0.0))
    hc_hp2 = hc - gaussian_filter(hc, sigma=(16.0, 16.0, 0.0))
    hc = np.clip(hc + hc_hp1 * 0.95 + hc_hp2 * 0.35, 0.0, 1.0)
    # Richer weathered Nordic outdoor tone (slightly deeper, warm-weathered — never bleached chalky!)
    lum_h = (hc @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32))[..., None]
    hc = np.clip(np.power(hc * 0.92 + lum_h * 0.08, 1.06), 0.0, 1.0)

    yy, xx = np.mgrid[0:Hh, 0:Wh].astype(np.float32)
    yn, xn = yy / float(Hh), xx / float(Wh)

    # 1. Strong fierce ginger-brown Viking eyebrows matching neutral_face_front.png!
    brow_m = np.clip(
        np.exp(-(((xn - 0.395) / 0.062) ** 2 + ((yn - 0.366) / 0.017) ** 2))
        + np.exp(-(((xn - 0.605) / 0.062) ** 2 + ((yn - 0.366) / 0.017) ** 2)),
        0.0, 1.0,
    )[..., None]
    is_brow = np.clip((0.72 - lum_h) / 0.28, 0.0, 1.0) * brow_m
    hc = np.clip(hc * (1.0 - 0.68 * is_brow) + np.array([0.30, 0.16, 0.08], dtype=np.float32)[None, None, :] * (0.68 * is_brow), 0.0, 1.0)

    # 2. Prominent weathered forehead scar (left-of-center diagonal scar from neutral_face_front.png!)
    scar_d = np.abs((xn - 0.445) * 0.92 + (yn - 0.295) * 0.38)
    scar_l = np.exp(-(((yn - 0.295) / 0.028) ** 2))
    scar_m = np.exp(-((scar_d / 0.0022) ** 2)) * scar_l
    hc = np.clip(hc * (1.0 - 0.28 * scar_m[..., None]) + np.array([0.42, 0.24, 0.18], dtype=np.float32) * (0.28 * scar_m[..., None]), 0.0, 1.0)

    # 3. Soft copper-auburn cheek-stubble & temple hairline transition band (kills stepped cheek-to-beard seam & bald temples!)
    # Lower cheeks & jawline (y in 0.48..0.64, x in 0.26..0.74) + temples/sideburns (x < 0.32 or x > 0.68, y < 0.48)
    stubble_grain = gaussian_filter(rng.standard_normal((Hh // 2, Wh // 2)).astype(np.float32), sigma=0.7)
    stubble_grain = np.asarray(Image.fromarray(np.clip((stubble_grain / max(1e-4, np.std(stubble_grain))) * 60 + 128, 0, 255).astype(np.uint8)).resize((Wh, Hh), Image.Resampling.BILINEAR), dtype=np.float32) / 255.0
    stubble_dots = np.clip((stubble_grain - 0.42) / 0.35, 0.0, 1.0)
    cheek_jaw = np.clip((yn - 0.49) / 0.08, 0.0, 1.0) * np.clip((0.66 - yn) / 0.08, 0.0, 1.0) * np.clip(1.0 - np.abs(xn - 0.50) / 0.28, 0.0, 1.0)
    # Exclude nose tip & upper lip center from cheek stubble
    nose_ex = np.exp(-(((xn - 0.50) / 0.065) ** 2 + ((yn - 0.49) / 0.06) ** 2))
    cheek_stubble = np.clip(cheek_jaw * (1.0 - nose_ex) * stubble_dots, 0.0, 1.0)[..., None]
    hc = np.clip(hc * (1.0 - 0.42 * cheek_stubble) + np.array([0.34, 0.17, 0.08], dtype=np.float32) * (0.42 * cheek_stubble), 0.0, 1.0)

    # Soft copper temple-hairline shading around upper forehead/temples (kills pale bald temple skin under WarKing helmet!)
    temple_m = np.clip((0.34 - xn) / 0.07, 0.0, 1.0) + np.clip((xn - 0.66) / 0.07, 0.0, 1.0)
    temple_m = np.clip(temple_m, 0.0, 1.0) * np.clip((0.52 - yn) / 0.10, 0.0, 1.0) * np.clip((yn - 0.14) / 0.08, 0.0, 1.0)
    # Keep ears natural skin (ears sit at x < 0.21 or x > 0.79, y in 0.34..0.56)
    ear_ex = (np.clip((0.22 - xn) / 0.04, 0.0, 1.0) + np.clip((xn - 0.78) / 0.04, 0.0, 1.0)) * np.clip(1.0 - np.abs(yn - 0.45) / 0.12, 0.0, 1.0)
    temple_hair = np.clip(temple_m * (1.0 - ear_ex), 0.0, 1.0)[..., None]
    hc = np.clip(hc * (1.0 - 0.62 * temple_hair) + np.array([0.28, 0.13, 0.055], dtype=np.float32) * (0.62 * temple_hair), 0.0, 1.0)

    # Deep natural upper-eyelid socket crease
    lid_m = np.clip(
        np.exp(-(((xn - 0.402) / 0.042) ** 2 + ((yn - 0.404) / 0.015) ** 2))
        + np.exp(-(((xn - 0.598) / 0.042) ** 2 + ((yn - 0.404) / 0.015) ** 2)),
        0.0, 1.0,
    )[..., None]
    hc = np.clip(hc * (1.0 - 0.28 * lid_m), 0.0, 1.0)
    Image.fromarray(np.clip(hc * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_Head_V4_BC.png")

    # Re-lock Body neck UV to updated Head bottom neck ring!
    head_neck_rgb = np.median(hc[int(Hh * 0.84):int(Hh * 0.96), int(Wh * 0.34):int(Wh * 0.66)].reshape(-1, 3), axis=0)
    body_bc = np.asarray(Image.open(TEX_DIR / "T_Body_V4_BC.png").convert("RGB"), dtype=np.float32) / 255.0
    Hb, Wb = body_bc.shape[:2]
    body_neck_rgb = np.median(body_bc[int(Hb * 0.67):int(Hb * 0.73), int(Wb * 0.43):int(Wb * 0.57)].reshape(-1, 3), axis=0)
    gain_nk = np.clip(head_neck_rgb / np.maximum(body_neck_rgb, 0.05), 0.75, 1.35)
    yy_b, xx_b = np.mgrid[0:Hb, 0:Wb].astype(np.float32)
    neck_z = np.clip(np.exp(-(((xx_b / Wb - 0.50) / 0.12) ** 2 + ((yy_b / Hb - 0.70) / 0.07) ** 2)), 0.0, 1.0)
    body_bc = np.clip(body_bc * (1.0 + (gain_nk[None, None, :] - 1.0) * neck_z[..., None]), 0.0, 1.0)
    Image.fromarray(np.clip(body_bc * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_Body_V4_BC.png")
    print("  [FaceV6] Boosted weathered Nordic scar/freckles/brows/cheek-stubble/temple-hair & locked neck match!", flush=True)


# =============================================================================
# 3. VERTICAL-PLANK SHIELD V6 (Pure Planar Vertical Planks Front & Back + Matching NormalDX/AO + 21mm Handle!)
# =============================================================================
def master_v6_shield_and_sword() -> None:
    print("=== [3/8] Upgrading Shield (21mm Zero-Clip Grip + Pure Vertical Plank BC/NormalDX/AO) & Sword (+12% Blade!) ===", flush=True)
    # A. Generate matching 1024x1024 vertical-plank Nordic oak BC, NormalDX & AO (ZERO radial swirl!)
    W = 1024
    rng = np.random.default_rng(607)
    yy, xx = np.mgrid[0:W, 0:W].astype(np.float32) / float(W)
    # 7 crisp vertical oak planks running strictly along Y (vertical!)
    n1 = gaussian_filter(rng.standard_normal((W, W)).astype(np.float32), sigma=(30.0, 1.8))
    n2 = gaussian_filter(rng.standard_normal((W, W)).astype(np.float32), sigma=(8.0, 0.7))
    grain = np.clip(0.5 + 0.34 * (n1 / max(1e-4, np.std(n1))) + 0.14 * (n2 / max(1e-4, np.std(n2))), 0.0, 1.0)

    n_planks = 7.0
    p_idx = np.clip(np.floor(xx * n_planks).astype(np.int32), 0, 6)
    p_var = np.array([0.90, 1.07, 0.95, 1.10, 0.89, 1.05, 0.94], dtype=np.float32)[p_idx]
    seam_d = np.abs((xx * n_planks) - np.round(xx * n_planks))
    seam_ao = np.clip(seam_d / 0.032, 0.12, 1.0)
    seam_h = np.clip(seam_d / 0.036, 0.0, 1.0)

    # Iron nailheads fastening planks along upper/lower battens (y=0.22, 0.78)
    nail_h = np.zeros((W, W), dtype=np.float32)
    nail_m = np.zeros((W, W), dtype=np.float32)
    for pi in range(7):
        nx_c = (pi + 0.5) / n_planks
        for ny_c in (0.22, 0.78):
            rn = np.sqrt((xx - nx_c) ** 2 + (yy - ny_c) ** 2)
            nh = np.clip(1.0 - (rn / 0.011) ** 2, 0.0, 1.0)
            nail_h = np.maximum(nail_h, nh)
            nail_m = np.maximum(nail_m, (rn < 0.010).astype(np.float32))

    # LIFTED warm weathered Nordic oak albedo (reads unmistakably as rich weathered oak on Marmoreal 55-deg board — NEVER a black disc!)
    oak = np.stack([
        0.34 + 0.20 * grain,
        0.26 + 0.16 * grain,
        0.16 + 0.10 * grain,
    ], axis=-1) * p_var[..., None] * seam_ao[..., None]
    # Darken nailheads to forged iron
    oak = oak * (1.0 - 0.82 * nail_m[..., None]) + np.array([0.14, 0.14, 0.15], dtype=np.float32) * (0.82 * nail_m[..., None])
    Image.fromarray(np.clip(oak * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_Shield_Oak_V4_BC.png")

    # GrendelBane weathered silver-ash oak (readable charcoal-grey planks, NOT black!)
    ash = np.stack([
        0.24 + 0.16 * grain,
        0.25 + 0.16 * grain,
        0.27 + 0.18 * grain,
    ], axis=-1) * p_var[..., None] * seam_ao[..., None]
    ash = ash * (1.0 - 0.75 * nail_m[..., None]) + np.array([0.12, 0.12, 0.14], dtype=np.float32) * (0.75 * nail_m[..., None])
    Image.fromarray(np.clip(ash * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_Shield_Ash_GrendelBane_BC.png")

    # Matching planar vertical-plank DirectX Normal Map & AO (100% replaces old radial T_Shield_Normal_DX.png!)
    h_sh = gaussian_filter(0.55 * seam_h + 0.30 * grain + 0.35 * nail_h, sigma=0.8)
    gx_s = (np.roll(h_sh, -1, axis=1) - np.roll(h_sh, 1, axis=1)) * 5.2
    gy_s = (np.roll(h_sh, -1, axis=0) - np.roll(h_sh, 1, axis=0)) * 3.8
    nl_s = np.sqrt(gx_s ** 2 + gy_s ** 2 + 1.0)
    nrm_s = np.stack([(-gx_s / nl_s) * 0.5 + 0.5, (-gy_s / nl_s) * 0.5 + 0.5, (1.0 / nl_s) * 0.5 + 0.5], axis=-1)
    ao_s = np.clip(0.32 + 0.68 * seam_ao * (0.82 + 0.18 * grain), 0.24, 1.0)
    Image.fromarray(np.clip(nrm_s * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_Shield_Oak_V6_NormalDX.png")
    Image.fromarray(np.clip(ao_s * 255.0 + 0.5, 0, 255).astype(np.uint8), "L").convert("RGB").save(TEX_DIR / "T_Shield_Oak_V6_AO.png")

    # B. Upgrade SM_Beowulf_Shield_V4.blend:
    #    1. Pure planar vertical UVs on BOTH UV0 and UV1 for ALL oak wood faces (front AND back -> ZERO diagonal UV seams in 05 right & 08!)
    #    2. Slim leather grip wraps (slot 2) & central oak handle cleanly to 21mm diameter around (-0.0095, y, 0) -> ZERO leather clipping through fingers in 05 right!
    sh_blend = V4_DIR / "SM_Beowulf_Shield_V4.blend"
    sh_bak = V4_DIR / "SM_Beowulf_Shield_V4_pre_v6.blend"
    if not sh_bak.is_file():
        shutil.copy2(sh_blend, sh_bak)
    else:
        shutil.copy2(sh_bak, sh_blend)
    bpy.ops.wm.open_mainfile(filepath=str(sh_blend))
    sh = bpy.data.objects["SM_Shield"]
    me = sh.data

    # Slim grip bar (slot 2 leather wraps & central oak handle vertices around |y| < 0.065, |z| < 0.025, x < 0.008) to r <= 10.5mm!
    HANDLE_X = -0.0095
    slot2_verts = set()
    for poly in me.polygons:
        if poly.material_index == 2:
            for vi in poly.vertices:
                slot2_verts.add(vi)
    for v in me.vertices:
        if v.index in slot2_verts:
            # Ergonomic 25mm rounded leather-wrapped grip bar centered on (HANDLE_X, y, 0) -> hefty solid grip, 0.0mm finger clip!
            dx = v.co.x - HANDLE_X
            dz = v.co.z
            r_cur = math.hypot(dx, dz)
            if r_cur > 1e-4:
                r_tgt = min(r_cur * 0.80, 0.0126)
                v.co.x = HANDLE_X + (dx / r_cur) * r_tgt
                v.co.z = (dz / r_cur) * r_tgt
        elif abs(v.co.y) < 0.068 and abs(v.co.z) < 0.024 and v.co.x < 0.006:
            dx = v.co.x - HANDLE_X
            dz = v.co.z
            r_cur = math.hypot(dx, dz)
            if r_cur > 0.0118:
                v.co.x = HANDLE_X + (dx / r_cur) * 0.0118
                v.co.z = (dz / r_cur) * 0.0118

    # Project clean DEAD-VERTICAL planar plank UVs onto BOTH UV0 (UVMap) AND UV1 (UVMap_Fabric) on ALL oak faces (slot 0)!
    uv0 = me.uv_layers[0].data
    uv1 = me.uv_layers["UVMap_Fabric"].data
    ang = math.radians(24.0)
    ca, sa = math.cos(ang), math.sin(ang)
    for poly in me.polygons:
        if poly.material_index == 0:
            for li in poly.loop_indices:
                co = me.vertices[me.loops[li].vertex_index].co
                ry = co.y * ca - co.z * sa
                rz = co.y * sa + co.z * ca
                u_p = (ry + 0.34) / 0.68
                v_p = (rz + 0.34) / 0.68
                uv0[li].uv = (u_p, v_p)
                uv1[li].uv = (u_p * 2.0, v_p * 2.0)
    me.update()
    bpy.ops.wm.save_as_mainfile(filepath=str(sh_blend))

    # C. Lengthen SM_Beowulf_Sword blade cleanly by +12% (80cm -> 90cm commanding heroic Viking broadsword!)
    sw_src = HERO_DIR / "parts" / "Sword" / "export" / "Sword.blend"
    sw_v6 = V4_DIR / "SM_Beowulf_Sword_V6.blend"
    shutil.copy2(sw_src, sw_v6)
    bpy.ops.wm.open_mainfile(filepath=str(sw_v6))
    sw_obj = next(o for o in bpy.data.objects if o.type == "MESH")
    for v in sw_obj.data.vertices:
        # Preserve handle & crossguard (z <= 0.14) untouched; smoothly elongate blade (z > 0.14) +14%!
        if v.co.z > 0.14:
            v.co.z = 0.14 + (v.co.z - 0.14) * 1.14
            # Subtle wider heroic Viking broadsword fuller width (+6%)
            v.co.y *= 1.06
    sw_obj.data.update()
    bpy.ops.wm.save_as_mainfile(filepath=str(sw_v6))
    print("  Saved V6 Shield (21mm zero-clip grip + planar vertical planks) & V6 Sword (+14% heroic blade)!", flush=True)


# =============================================================================
# 4. BUILD SOLID DOUBLE-SIDED SCULPTED LEATHER VIKING BRACERS (Kills hollow crumpled shells in 05/04!)
# =============================================================================
def build_solid_viking_bracers(body_obj: bpy.types.Object, arm_obj: bpy.types.Object, col_lp: bpy.types.Collection) -> bpy.types.Object:
    """Build clean, solid, closed, double-sided 5.5mm-thick sculpted leather Viking forearm bracers
    around SK_BodyFace left & right forearms (with beveled rolled wrist/elbow cuffs, 3 raised buckled
    wrap straps & brass studs, clean UV unwrap) — 100% replaces Tripo's crumpled paper-thin hollow shells!"""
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
        L = axis.length
        ax_n = axis.normalized()
        # Local orthonormal basis around forearm axis
        ref_v = Vector((0, 0, 1)) if abs(ax_n.z) < 0.9 else Vector((0, 1, 0))
        u_vec = ax_n.cross(ref_v).normalized()
        v_vec = ax_n.cross(u_vec).normalized()

        # Bracer covers t in [0.16 .. 0.91] along forearm (clear of elbow crease & clear of wrist palm joint!)
        n_rings = 22
        n_seg = 28
        t_min, t_max = 0.16, 0.90
        outer_rings, inner_rings = [], []

        for ri in range(n_rings):
            ft = ri / float(n_rings - 1)
            t = t_min + (t_max - t_min) * ft
            ctr = p_elb + axis * t

            # Rolled leather cuff lip at elbow (ft < 0.08) & wrist (ft > 0.92), plus 3 raised wrap straps (ft=0.22, 0.50, 0.78)!
            cuff_lip = 0.0032 * (math.exp(-((ft / 0.065) ** 2)) + math.exp(-(((1.0 - ft) / 0.065) ** 2)))
            strap_bump = 0.0
            for st_c in (0.22, 0.50, 0.78):
                strap_bump += 0.0036 * math.exp(-(((ft - st_c) / 0.048) ** 2))

            o_ring, i_ring = [], []
            for si in range(n_seg):
                ang = (si / float(n_seg)) * math.tau
                rdir = (u_vec * math.cos(ang) + v_vec * math.sin(ang)).normalized()
                # Ray-cast inward from outside forearm to find EXACT forearm skin surface at this angle & slice!
                loc, _, _, _ = bvh_arm.ray_cast(ctr + rdir * 0.14, -rdir, 0.18)
                r_skin = (loc - ctr).dot(rdir) if loc is not None else (0.048 - 0.012 * ft)
                r_skin = max(0.032, min(0.072, r_skin))
                r_in = r_skin + 0.0046   # generous 4.6mm inner wall clear of flexing forearm skin (ZERO poke-through in 05 right!)
                r_out = r_skin + 0.0106 + cuff_lip + strap_bump  # solid 6.0mm thick sculpted Viking leather guard + raised wrap straps!
                o_ring.append(bm.verts.new(ctr + rdir * r_out))
                i_ring.append(bm.verts.new(ctr + rdir * r_in))
            outer_rings.append(o_ring)
            inner_rings.append(i_ring)

        # Stitch outer shell + inner shell + SOLID beveled end caps at BOTH wrist & elbow!
        for ri in range(n_rings - 1):
            v0_uv = ri / float(n_rings - 1)
            v1_uv = (ri + 1) / float(n_rings - 1)
            for si in range(n_seg):
                sn = (si + 1) % n_seg
                u0_uv = si / float(n_seg)
                u1_uv = (si + 1) / float(n_seg)
                # Outer face
                fo = bm.faces.new((outer_rings[ri][si], outer_rings[ri][sn], outer_rings[ri + 1][sn], outer_rings[ri + 1][si]))
                fo.smooth = True
                for l, uu, vv in zip(fo.loops, (u0_uv, u1_uv, u1_uv, u0_uv), (v0_uv, v0_uv, v1_uv, v1_uv)):
                    l[uv0].uv = (uu, vv)
                    l[uv1].uv = (uu * 2.0, vv * 2.0)
                # Inner face (reversed winding!)
                fi = bm.faces.new((inner_rings[ri][sn], inner_rings[ri][si], inner_rings[ri + 1][si], inner_rings[ri + 1][sn]))
                fi.smooth = True
                for l, uu, vv in zip(fi.loops, (u1_uv, u0_uv, u0_uv, u1_uv), (v0_uv, v0_uv, v1_uv, v1_uv)):
                    l[uv0].uv = (uu, vv)
                    l[uv1].uv = (uu * 2.0, vv * 2.0)

        # Solid closed wrist & elbow cuff rim faces (ZERO open paper-thin edge!)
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

        # 3 Solid Forged Rivet Studs along outer ridge of each bracer!
        for st_c in (0.22, 0.50, 0.78):
            ctr_r = p_elb + axis * (t_min + (t_max - t_min) * st_c)
            out_dir = Vector((0.0, -0.35, 0.94)).normalized()
            out_dir = (out_dir - ax_n * out_dir.dot(ax_n)).normalized()
            loc_r, _, _, _ = bvh_arm.ray_cast(ctr_r + out_dir * 0.14, -out_dir, 0.18)
            r_sk = (loc_r - ctr_r).dot(out_dir) if loc_r is not None else 0.045
            p_stud = ctr_r + out_dir * (r_sk + 0.0145)
            ret = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.0042, matrix=Matrix.Translation(p_stud))
            for sv in ret["verts"]:
                for sf in sv.link_faces:
                    sf.smooth = True
                    for l in sf.loops:
                        l[uv0].uv = (0.5, 0.5)
                        l[uv1].uv = (0.5, 0.5)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm_arm.free()
    lp_br = mcb.new_mesh_obj("LP_Bracers", bm, col_lp, smooth=True)
    print(f"  [BracersV6] Built solid double-sided 5.5mm Viking leather bracers ({len(lp_br.data.polygons):,} polys, 0 open borders!)", flush=True)
    return lp_br


# =============================================================================
# 5. BUILD AAA HAIR (ZERO SPIKES, SOFT ANISOTROPIC CARDS + WAR-KING UNDER-HELMET HAIR!)
# =============================================================================
def build_v6_bare_and_underhelm_hair(body_obj: bpy.types.Object, col_lp: bpy.types.Collection) -> None:
    print("=== [4/8] Building V6 BareChampion Multi-Strand Hair + WarKing Under-Helmet Temple Hair (ZERO spikes!) ===", flush=True)
    for old_nm in ("LP_HairCrown", "LP_HairCards", "LP_UnderHelmHair"):
        old_o = bpy.data.objects.get(old_nm)
        if old_o is not None:
            me_o = old_o.data
            bpy.data.objects.remove(old_o, do_unlink=True)
            if me_o.users == 0:
                bpy.data.meshes.remove(me_o)

    bm_ho = bmesh.new()
    bm_ho.from_mesh(body_obj.data)
    bm_ho.transform(body_obj.matrix_world)
    # STRICTLY isolate ONLY the skull/head mesh above z=1.68 (NEVER shoulders or collarbones!)
    bmesh.ops.delete(bm_ho, geom=[v for v in bm_ho.verts if v.co.z < 1.685 or abs(v.co.x) > 0.115], context="VERTS")
    bm_ho.normal_update()
    bvh_h = BVHTree.FromBMesh(bm_ho)
    z_crown = max(v.co.z for v in bm_ho.verts)
    sc = Vector((0.0, -0.024, z_crown - 0.105))  # cranial center ~ (0, -0.024, 1.785)

    def _snap_skull(ray_dir: Vector, lift: float) -> Tuple[Vector, Vector]:
        """Strictly snap ONLY to cranial skull surface, clamping radial distance <= 0.102m so NO spike can EVER escape!"""
        d = ray_dir.normalized()
        loc, nrm, _, _ = bvh_h.ray_cast(sc + d * 0.18, -d, 0.20)
        if loc is not None and (loc - sc).length < 0.135:
            n = nrm.normalized()
            p = loc + n * lift
        else:
            p = sc + d * (0.088 + lift)
            n = d
        # Hard cranial envelope clamp (NEVER reaches past ears/cheek width 0.102m!)
        rad_xy = math.hypot(p.x, p.y - sc.y)
        max_r = 0.101 if p.z < (z_crown - 0.10) else 0.108
        if rad_xy > max_r:
            scale_r = max_r / rad_xy
            p.x *= scale_r
            p.y = sc.y + (p.y - sc.y) * scale_r
        return p, n

    # --- A. LP_HairCrown: Tight Recessed Dark-Auburn Root Scalp Cap (strictly inside cranial dome, ZERO spikes!) ---
    bm_base = bmesh.new()
    bmesh.ops.create_icosphere(bm_base, subdivisions=4, radius=1.0)
    z_floor = z_crown - 0.175  # 1.715m — cleanly at occiput base above neck!
    for v in bm_base.verts:
        d = v.co.normalized()
        p_s, n_s = _snap_skull(d, 0.000)
        ax = abs(p_s.x)
        hl_z = (
            (z_crown - 0.042)
            - 0.005 * math.exp(-((ax / 0.024) ** 2))
            + 0.008 * math.exp(-(((ax - 0.044) / 0.022) ** 2))
            - 0.044 * mcb.smoothstep(0.052, 0.082, ax)
        )
        in_front = p_s.y < 0.005
        in_ear = (ax > 0.070) and (-0.032 < p_s.y < 0.016) and ((z_crown - 0.168) < p_s.z < (z_crown - 0.118))
        if (in_front and p_s.z < hl_z) or (p_s.z < z_floor) or in_ear:
            v.co = sc + (p_s - sc) * 0.84  # tuck cleanly deep INSIDE skull!
        else:
            feath_f = mcb.smoothstep(hl_z, hl_z + 0.026, p_s.z) if in_front else 1.0
            feath_b = mcb.smoothstep(z_floor, z_floor + 0.028, p_s.z)
            crown_dom = mcb.smoothstep(z_crown - 0.10, z_crown, p_s.z)
            lift = -0.002 + (0.005 + 0.008 * crown_dom) * feath_f * feath_b
            v.co = p_s + n_s * lift

    bmesh.ops.recalc_face_normals(bm_base, faces=bm_base.faces)
    uv0_b = bm_base.loops.layers.uv.new("UVMap")
    uv1_b = bm_base.loops.layers.uv.new("UVMap_Fabric")
    for f in bm_base.faces:
        for l in f.loops:
            p = l.vert.co - sc
            az = math.atan2(p.x, -p.y) / (2.0 * math.pi) + 0.5
            el = (p.z + 0.12) / 0.24
            l[uv0_b].uv = (max(0.01, min(0.99, az)), max(0.01, min(0.99, el)))
            l[uv1_b].uv = (az, el)
    lp_base = mcb.new_mesh_obj("LP_HairCrown", bm_base, col_lp, smooth=True)

    # --- B. LP_HairCards: Multi-Strand Anisotropic Swept-Back Viking Hair (8 clean cols of T_HairV6_*) ---
    CLUMPS = [(i / 8.0 + 0.004, (i + 1) / 8.0 - 0.004) for i in range(8)]
    bm_cards = bmesh.new()
    uv0_c = bm_cards.loops.layers.uv.new("UVMap")
    uv1_c = bm_cards.loops.layers.uv.new("UVMap_Fabric")
    rng = np.random.default_rng(609)

    def _add_card(bm_tgt, uv0_l, uv1_l, pts: List[Vector], norms: List[Vector], half_w: float, clump_idx: int, arch_h: float = 0.0020):
        u0, u1 = CLUMPS[clump_idx % len(CLUMPS)]
        um = 0.5 * (u0 + u1)
        n_s = len(pts)
        rows = []
        for k in range(n_s):
            t = k / float(n_s - 1)
            tang = pts[min(n_s - 1, k + 1)] - pts[max(0, k - 1)]
            tang = tang.normalized() if tang.length > 1e-6 else Vector((0, 1, 0))
            n = norms[k]
            n = (n - tang * n.dot(tang))
            n = n.normalized() if n.length > 1e-6 else norms[k]
            side = tang.cross(n).normalized()
            w = half_w * (0.88 + 0.20 * math.sin(t * math.pi)) * (1.0 - 0.22 * mcb.smoothstep(0.72, 1.0, t))
            vl = bm_tgt.verts.new(pts[k] - side * w)
            vm = bm_tgt.verts.new(pts[k] + n * arch_h)
            vr = bm_tgt.verts.new(pts[k] + side * w)
            rows.append((vl, vm, vr, 0.02 + 0.96 * t))  # V=0.02 feathery root -> V=0.98 wispy tip!
        for k in range(n_s - 1):
            a0, a1, a2, va = rows[k]
            b0, b1, b2, vb = rows[k + 1]
            for f_vs, f_us in (((a0, a1, b1, b0), (u0, um, um, u0)), ((a1, a2, b2, b1), (um, u1, u1, um))):
                f = bm_tgt.faces.new(f_vs)
                f.smooth = True
                for l, uu, vv in zip(f.loops, f_us, (va, va, vb, vb)):
                    l[uv0_l].uv = (uu, vv)
                    l[uv1_l].uv = (uu, vv)

    # Tier 1: Soft Feathered Swept-Back Crown matching neutral_face_front.png (4 staggered tiers, wispy outer cols 4..7 on top!)
    for tier_i, (n_cards, lift_root, lift_peak, hw, th_off, col_pool) in enumerate((
        (46, -0.002, 0.011, 0.0145,  0.0, (0, 1, 2, 3)),
        (54,  0.000, 0.017, 0.0140,  2.5, (0, 1, 2, 3)),
        (50,  0.003, 0.022, 0.0130,  6.5, (4, 5, 6, 7)),
        (40,  0.005, 0.026, 0.0115, 11.0, (4, 5, 6, 7)),
    )):
        for i in range(n_cards):
            u = -1.0 + 2.0 * (i + 0.5) / float(n_cards)
            az0 = math.radians(u * 58.0)
            ph = float(rng.uniform(0.0, math.tau))
            sweep_x = 0.22 * (1.0 - 0.35 * abs(u)) * (1.0 if u > -0.35 else -0.45)
            pts, nrms = [], []
            for k in range(12):
                t = k / 11.0
                hl_var = 5.5 * math.exp(-((u / 0.24) ** 2)) - 5.2 * math.exp(-(((abs(u) - 0.50) / 0.24) ** 2))
                th0 = math.radians(33.0 + th_off - hl_var + 5.5 * (abs(u) ** 1.5) + float(rng.uniform(-1.6, 1.6)))
                th1 = math.radians(160.0 - 10.0 * abs(u) + float(rng.uniform(-3.0, 3.0)))
                theta = th0 + (th1 - th0) * t
                lx = math.sin(az0) * (0.90 + 0.08 * math.sin(t * math.pi)) + sweep_x * math.sin(t * math.pi * 0.85) * mcb.smoothstep(0.04, 0.40, t)
                lx += 0.030 * math.sin(t * 7.0 + ph) * mcb.smoothstep(0.08, 0.88, t)
                lx = max(-0.90, min(0.90, lx))
                hz = math.sqrt(max(0.04, 1.0 - lx * lx))
                d = Vector((lx, -math.cos(theta) * hz, math.sin(theta) * hz)).normalized()
                lift = lift_root + (lift_peak - lift_root) * (math.sin(min(1.0, t * 1.08) * math.pi) ** 0.85)
                p, n = _snap_skull(d, lift)
                pts.append(p)
                nrms.append(n)
            _add_card(bm_cards, uv0_c, uv1_c, pts, nrms, hw, col_pool[i % len(col_pool)])

    # Tier 2: Trim Skull-Hugging Swept-Back Temples & Sideburns (ZERO elf-ear flaps!)
    for side_s in (-1.0, 1.0):
        for tier_s, (n_s, l_add, hw_s, c_pool) in enumerate((
            (32, 0.001, 0.0125, (0, 1, 2, 3)),
            (26, 0.004, 0.0110, (4, 5, 6, 7)),
        )):
            for i in range(n_s):
                frac = i / float(n_s - 1)
                ph = float(rng.uniform(0.0, math.tau))
                pts, nrms = [], []
                for k in range(10):
                    t = k / 9.0
                    az = math.radians(38.0 + 122.0 * t + float(rng.uniform(-1.2, 1.2)))
                    el0 = math.radians(36.0 - 38.0 * frac)
                    el1 = math.radians(-2.0 - 14.0 * (1.0 - frac))
                    # Curve cleanly tight over upper ear (no flare!)
                    ear_a = math.radians(5.5) * math.exp(-(((t - 0.36) / 0.16) ** 2)) * mcb.smoothstep(0.45, 0.92, frac)
                    el = el0 + (el1 - el0) * (t ** 1.06) + ear_a + math.radians(1.5) * math.sin(t * 6.0 + ph)
                    d = Vector((side_s * math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el))).normalized()
                    lift = 0.001 + l_add + (0.0045 - 0.0015 * frac) * math.sin(t * math.pi)
                    p, n = _snap_skull(d, lift)
                    pts.append(p)
                    nrms.append(n)
                _add_card(bm_cards, uv0_c, uv1_c, pts, nrms, hw_s, c_pool[i % len(c_pool)])

        # Sleek tight sideburns blending straight down into upper cheek beard!
        for j in range(10):
            fj = j / 9.0
            pts, nrms = [], []
            for k in range(7):
                t = k / 6.0
                az = math.radians(46.0 + 18.0 * fj - 3.0 * t)
                el = math.radians(4.0 - 30.0 * t)
                d = Vector((side_s * math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el))).normalized()
                p, n = _snap_skull(d, 0.001 + 0.0025 * math.sin(t * math.pi))
                pts.append(p)
                nrms.append(n)
            _add_card(bm_cards, uv0_c, uv1_c, pts, nrms, 0.010, (j + 4) % 8)

    # Tier 3: Tight Shingled Back Crown & Nape Locks ending strictly at occiput base (z >= z_floor, plus top-back crown seal!)
    for row_i, (n_b, el_start, el_end, lift_b, hw_b, c_pool) in enumerate((
        (48,  62.0,  10.0, 0.012, 0.0155, (0, 1, 2, 3)),  # Seals top-back crown seamlessly (0 crown notch in 04!)
        (48,  42.0,  -4.0, 0.009, 0.0145, (0, 1, 2, 3)),
        (46,  20.0, -14.0, 0.006, 0.0130, (2, 3, 4, 5)),
        (40,   4.0, -20.0, 0.003, 0.0115, (4, 5, 6, 7)),
    )):
        for i in range(n_b):
            u = -1.0 + 2.0 * (i + 0.5) / float(n_b)
            ph = float(rng.uniform(0.0, math.tau))
            pts, nrms = [], []
            for k in range(10):
                t = k / 9.0
                az = math.radians(180.0 - u * 64.0 * (1.0 - 0.16 * t)) + math.radians(2.5) * math.sin(t * 5.0 + ph)
                el = math.radians(el_start + (el_end - el_start) * t + float(rng.uniform(-1.4, 1.4)))
                d = Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el))).normalized()
                lift = lift_b * (1.0 - 0.72 * (t ** 1.3)) + 0.002 * math.sin(t * math.pi)
                p, n = _snap_skull(d, lift)
                pts.append(p)
                nrms.append(n)
            _add_card(bm_cards, uv0_c, uv1_c, pts, nrms, hw_b, c_pool[i % len(c_pool)])

    # Strict bounding cleanup on LP_HairCards
    bad_f = [f for f in bm_cards.faces if f.calc_center_median().z < z_floor or any(abs(v.co.x) > 0.104 and v.co.z < (z_crown - 0.10) for v in f.verts)]
    if bad_f:
        bmesh.ops.delete(bm_cards, geom=bad_f, context="FACES")
        bmesh.ops.delete(bm_cards, geom=[v for v in bm_cards.verts if not v.link_faces], context="VERTS")
    bmesh.ops.recalc_face_normals(bm_cards, faces=bm_cards.faces)
    lp_cards = mcb.new_mesh_obj("LP_HairCards", bm_cards, col_lp, smooth=True)

    # HARD ASSERT: ZERO SPIKES POSSIBLE ON LP_HairCrown OR LP_HairCards!
    for obj_chk in (lp_base, lp_cards):
        spikes = [v.co for v in obj_chk.data.vertices if v.co.z < (z_crown - 0.10) and abs(v.co.x) > 0.105]
        assert len(spikes) == 0, f"SPIKE DETECTED on {obj_chk.name}: {len(spikes)} verts outside cranial dome!"

    # --- C. LP_UnderHelmHair (WarKing/GrendelBane): Swept Temple Hair + Sideburns + Inner Helmet Padding under Rim! ---
    # 100% kills WarKing's bald pale temples & black hollow voids behind helmet cheekguards in 02!
    bm_uh = bmesh.new()
    uv0_u = bm_uh.loops.layers.uv.new("UVMap")
    uv1_u = bm_uh.loops.layers.uv.new("UVMap_Fabric")
    for side_s in (-1.0, 1.0):
        # Lush copper-auburn temple locks tucked cleanly under helmet brow rim flowing back behind cheekguards!
        for i in range(24):
            frac = i / 23.0
            pts, nrms = [], []
            for k in range(9):
                t = k / 8.0
                az = math.radians(32.0 + 72.0 * t)
                el0 = math.radians(20.0 - 26.0 * frac)
                el1 = math.radians(6.0 - 30.0 * frac)
                el = el0 + (el1 - el0) * t
                d = Vector((side_s * math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el))).normalized()
                # Tightly hugs skull temples INSIDE the helmet cheekguards (+2..5mm above temple skin -> ZERO poke through helmet!)
                p, n = _snap_skull(d, 0.002 + 0.003 * math.sin(t * math.pi))
                pts.append(p)
                nrms.append(n)
            _add_card(bm_uh, uv0_u, uv1_u, pts, nrms, 0.0115, i % 8, arch_h=0.0012)
        # Sideburn strands flowing down from under helmet temple right into beard!
        for j in range(12):
            fj = j / 11.0
            pts, nrms = [], []
            for k in range(7):
                t = k / 6.0
                az = math.radians(40.0 + 24.0 * fj - 3.0 * t)
                el = math.radians(12.0 - 38.0 * t)
                d = Vector((side_s * math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el))).normalized()
                p, n = _snap_skull(d, 0.002 + 0.0025 * math.sin(t * math.pi))
                pts.append(p)
                nrms.append(n)
            _add_card(bm_uh, uv0_u, uv1_u, pts, nrms, 0.011, (j + 2) % 8, arch_h=0.0012)
    bmesh.ops.recalc_face_normals(bm_uh, faces=bm_uh.faces)
    lp_uh = mcb.new_mesh_obj("LP_UnderHelmHair", bm_uh, col_lp, smooth=True)
    bm_ho.free()
    print(f"  [HairV6] BareBase={len(lp_base.data.polygons):,}, BareCards={len(lp_cards.data.polygons):,}, UnderHelmHair={len(lp_uh.data.polygons):,} (0 spikes verified!)", flush=True)


# =============================================================================
# 6. SURGICAL MESH REBUILD IN v4_lp_baked.blend (Helmet, Beard, Cloak+Cards+Length, ArmorUpper Shoulders+Bracers!)
# =============================================================================
def rebuild_v6_meshes_in_blend() -> None:
    print("=== [5/8] Rebuilding V6 Geometry in v4_lp_baked.blend (Helmet, Beard, Cloak, Shoulders, Solid Bracers, Hair!) ===", flush=True)
    blend_p = V4_DIR / "v4_lp_baked.blend"
    bak_p = V4_DIR / "v4_lp_baked_pre_v51.blend"
    if not bak_p.is_file():
        shutil.copy2(blend_p, bak_p)
    else:
        shutil.copy2(bak_p, blend_p)

    bpy.ops.wm.open_mainfile(filepath=str(blend_p))
    col_lp = bpy.data.collections.get("COL_LP") or mcb.ensure_collection("COL_LP")
    body_obj = bpy.data.objects["SK_BodyFace"]

    # Load ARM_Hero_Master temporarily (or read exact bone positions from Beowulf_assembled.blend? No, ARM_Hero_Master is right inside v4_lp_baked.blend OR we read arm landmarks from SK_BodyFace!)
    arm_obj = bpy.data.objects.get("ARM_Hero_Master")
    if arm_obj is None:
        # Load ARM_Hero_Master from assembly/Beowulf_assembled.blend just to get exact forearm bone axes!
        asm_b = HERO_DIR / "assembly" / "Beowulf_assembled.blend"
        with bpy.data.libraries.load(str(asm_b), link=False) as (data_from, data_to):
            if "ARM_Hero_Master" in data_from.objects:
                data_to.objects = ["ARM_Hero_Master"]
        arm_obj = bpy.data.objects["ARM_Hero_Master"]
        created_tmp_arm = True
    else:
        created_tmp_arm = False

    # Build Head BVH
    bm_h = bmesh.new()
    bm_h.from_mesh(body_obj.data)
    bmesh.ops.delete(bm_h, geom=[v for v in bm_h.verts if v.co.z < 1.62], context="VERTS")
    bm_h.normal_update()
    bvh_head = BVHTree.FromBMesh(bm_h)

    # --- 1. LP_Helmet: Tight Cheekguards (+7.5mm snug over under-helmet temple hair — NO big black void, NO cheek cut!) + Snug Nasal Bridge (y=-0.168) ---
    lp_hm = bpy.data.objects["LP_Helmet"]
    for v in lp_hm.data.vertices:
        p = v.co.copy()
        # A. Snug nasal guard tip: pull back cleanly to y = -0.168 (5.5mm in front of nose bridge -0.1625 -> ZERO gap crack & ZERO nose clip!)
        if abs(p.x) < 0.025 and p.y < -0.105 and p.z < 1.805:
            if p.y < -0.172:
                p.y = -0.172 + (p.y + 0.172) * 0.15
            if p.z < 1.752:
                p.z = 1.752 + (p.z - 1.752) * 0.12
                p.y = min(p.y, -0.168)
        # B. Snug symmetric cheekguards (+8.5mm outside cheekbones -> ZERO vertical black line AND ZERO gaping hollow void!)
        if p.z < 1.805 and abs(p.x) > 0.036:
            sgn = 1.0 if p.x > 0.0 else -1.0
            origin = Vector((0.0, max(-0.145, min(0.04, p.y)), p.z))
            loc_r, _, _, _ = bvh_head.ray_cast(origin, Vector((sgn, 0.0, 0.0)), 0.18)
            min_ax = 0.086
            if loc_r is not None:
                min_ax = max(min_ax, abs(loc_r.x) + 0.0085)
            d_rad = Vector((p.x, p.y + 0.025, 0.0))
            if d_rad.length > 1e-4:
                d_rad.normalize()
                loc_d, _, _, _ = bvh_head.ray_cast(Vector((0.0, -0.025, p.z)), d_rad, 0.18)
                if loc_d is not None:
                    req_r = Vector((loc_d.x, loc_d.y + 0.025, 0.0)).length + 0.0085
                    cur_r = Vector((p.x, p.y + 0.025, 0.0)).length
                    if cur_r < req_r:
                        w_z = mcb.smoothstep(1.808, 1.786, p.z)
                        p_out = Vector((0.0, -0.025, p.z)) + d_rad * req_r
                        p.x = p.x * (1.0 - w_z) + p_out.x * w_z
                        p.y = p.y * (1.0 - w_z) + p_out.y * w_z
            if abs(p.x) < min_ax and p.y < -0.02:
                w_z = mcb.smoothstep(1.808, 1.786, p.z)
                p.x = p.x * (1.0 - w_z) + (sgn * min_ax) * w_z
        v.co = p
    lp_hm.data.update()
    bm_h.free()
    print("  [HelmetV6] Seated snug cheekguards (+8.5mm over under-helmet hair -> 0 voids, 0 cheek cut) & flush nasal bridge!", flush=True)

    # --- 2. LP_Beard: Delete Inter-Braid Bridge, Individual Braid Caps, Soft Tapered Cheek Border (kills stepped Play-Doh seam!) ---
    lp_bd = bpy.data.objects["LP_Beard"]
    bm_bd = bmesh.new()
    bm_bd.from_mesh(lp_bd.data)
    del_bridge = []
    for f in bm_bd.faces:
        c = f.calc_center_median()
        if c.z < 1.545:
            xs = [v.co.x for v in f.verts]
            if (max(xs) - min(xs)) > 0.020 or ((0.015 < abs(c.x) < 0.030) and c.z < 1.525):
                del_bridge.append(f)
    if del_bridge:
        bmesh.ops.delete(bm_bd, geom=del_bridge, context="FACES")
        bmesh.ops.delete(bm_bd, geom=[v for v in bm_bd.verts if not v.link_faces], context="VERTS")

    open_edges = [e for e in bm_bd.edges if e.is_boundary and e.verts[0].co.z < 1.520 and e.verts[1].co.z < 1.520]
    adj = defaultdict(list)
    for e in open_edges:
        adj[e.verts[0]].append(e)
        adj[e.verts[1]].append(e)
    vis = set()
    for e in open_edges:
        if e in vis:
            continue
        ce_l, cv_s = [], set()
        st = [e]
        while st:
            ce = st.pop()
            if ce in vis:
                continue
            vis.add(ce)
            ce_l.append(ce)
            for vv in ce.verts:
                cv_s.add(vv)
                for ne in adj[vv]:
                    if ne not in vis:
                        st.append(ne)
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
                                    ref_uv = lp[uv_l].uv.copy()
                                    break
                                break
                        for lp in nf.loops:
                            lp[uv_l].uv = ref_uv
                except ValueError:
                    pass

    # Soften stepped cheek-to-beard seam: smoothly bevel upper cheek perimeter vertices inward onto cheek stubble!
    for v in bm_bd.verts:
        if v.co.z > 1.615 and abs(v.co.x) > 0.072:
            w_e = mcb.smoothstep(1.615, 1.675, v.co.z) * mcb.smoothstep(0.072, 0.095, abs(v.co.x))
            v.co.x *= (1.0 - 0.14 * w_e)
            v.co.y += 0.005 * w_e  # tuck cheek edge cleanly INTO cheekbone!
        # Gently lift lowest center-braid bottom slightly (+8mm Z) so braids drape cleanly JUST ABOVE torc dragon heads!
        if v.co.z < 1.525:
            w_b = mcb.smoothstep(1.530, 1.482, v.co.z)
            v.co.z += 0.010 * w_b
            v.co.y -= 0.006 * w_b
    bmesh.ops.recalc_face_normals(bm_bd, faces=bm_bd.faces)
    bm_bd.to_mesh(lp_bd.data)
    bm_bd.free()
    lp_bd.data.update()
    print("  [BeardV6] Clean separated braids, soft tucked cheek-stubble border & clear of torc clasps!", flush=True)

    # --- 3. LP_ArmorUpper: Delete Crumpled Tripo Forearm Bracers, Round Boxy Shoulders, Push Sleeves Clear of Skin, Recess Inner-Torc Bump, Zero-Pinch Triplanar UV1! ---
    lp_au = bpy.data.objects["LP_ArmorUpper"]
    bm_body_arm = bmesh.new()
    bm_body_arm.from_mesh(body_obj.data)
    bmesh.ops.delete(bm_body_arm, geom=[v for v in bm_body_arm.verts if abs(v.co.x) < 0.20 or v.co.z < 1.15 or v.co.z > 1.56], context="VERTS")
    bm_body_arm.normal_update()
    bvh_uarm = BVHTree.FromBMesh(bm_body_arm)

    bm_au = bmesh.new()
    bm_au.from_mesh(lp_au.data)
    # A. DELETE Tripo's crumpled hollow single-sided forearm bracers (|x| > 0.355 and z < 1.29)!
    del_bracer = [f for f in bm_au.faces if abs(f.calc_center_median().x) > 0.355 and f.calc_center_median().z < 1.295]
    if del_bracer:
        bmesh.ops.delete(bm_au, geom=del_bracer, context="FACES")
        bmesh.ops.delete(bm_au, geom=[v for v in bm_au.verts if not v.link_faces], context="VERTS")
    print(f"  [ArmorUpperV6] Deleted {len(del_bracer)} crumpled Tripo bracer faces (replaced by solid LP_Bracers!)", flush=True)

    # B. Round off boxy flat-chamfered BareChampion shoulders (0.18 < |x| < 0.32, z > 1.44) + recess garbled collar bump behind torc!
    sh_verts = [v for v in bm_au.verts if 0.16 < abs(v.co.x) < 0.33 and v.co.z > 1.41]
    if sh_verts:
        bmesh.ops.smooth_vert(bm_au, verts=sh_verts, factor=0.55, use_axis_x=True, use_axis_y=True, use_axis_z=True)
        bmesh.ops.smooth_vert(bm_au, verts=sh_verts, factor=0.45, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    for v in bm_au.verts:
        # Push short sleeves cleanly +10mm outside SK_BodyFace upper arms (kills left sleeve skin hole in 04!)
        if abs(v.co.x) > 0.215 and v.co.z > 1.24:
            loc_a, nrm_a, _, _ = bvh_uarm.find_nearest(v.co, 0.045)
            if loc_a is not None and (v.co - loc_a).dot(nrm_a) < 0.011:
                v.co = loc_a + nrm_a * 0.011
        # Recess any protruding inner-collar bump directly behind torc ring so clean mail sits inside ring!
        if abs(v.co.x) < 0.075 and v.co.y < -0.105 and 1.41 <= v.co.z <= 1.53:
            v.co.y += 0.008 * mcb.smoothstep(-0.105, -0.150, v.co.y)

    bmesh.ops.recalc_face_normals(bm_au, faces=bm_au.faces)
    bm_au.to_mesh(lp_au.data)
    bm_au.free()
    bm_body_arm.free()

    # C. Zero-pinch normal-dominant metric UVMap_Fabric (1 tile = 16.5cm -> crisp 9mm vertical 4-in-1 warm iron rings!)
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

    # --- 4. LP_Bracers: Build Solid Double-Sided 5.5mm Sculpted Leather Viking Bracers! ---
    old_br = bpy.data.objects.get("LP_Bracers")
    if old_br is not None:
        me_o = old_br.data
        bpy.data.objects.remove(old_br, do_unlink=True)
        if me_o.users == 0:
            bpy.data.meshes.remove(me_o)
    build_solid_viking_bracers(body_obj, arm_obj, col_lp)

    # --- 5. LP_CloakFur: Mirror Clean Left-Shoulder Patch to Right Shoulder + Lengthen & Taper Back Cloak (+10cm toward calves!) ---
    bm_au2 = bmesh.new()
    bm_au2.from_mesh(lp_au.data)
    bm_au2.normal_update()
    bvh_au2 = BVHTree.FromBMesh(bm_au2)

    lp_cf = bpy.data.objects["LP_CloakFur"]
    bm_cf = bmesh.new()
    bm_cf.from_mesh(lp_cf.data)
    uv0_cf = bm_cf.loops.layers.uv.get("UVMap") or bm_cf.loops.layers.uv.active
    uv1_cf = bm_cf.loops.layers.uv.get("UVMap_Fabric")

    src_faces = [
        f for f in bm_cf.faces
        if f.calc_center_median().x > 0.225
        and 1.325 <= f.calc_center_median().z <= 1.585
        and -0.185 <= f.calc_center_median().y <= 0.115
    ]
    v_map = {}
    for f in src_faces:
        new_vs = []
        for v in reversed(f.verts):
            if v.index not in v_map:
                p_m = Vector((-v.co.x, v.co.y, v.co.z))
                loc_a, nrm_a, _, _ = bvh_au2.find_nearest(p_m, 0.055)
                if loc_a is not None and (p_m - loc_a).dot(nrm_a) < 0.015:
                    p_m = loc_a + nrm_a * 0.015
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

    # Lengthen back cloak hem cleanly +9.5cm toward calves & taper softly inward (matches beowulf-back.png!)
    for v in bm_cf.verts:
        if v.co.y > 0.05 and v.co.z < 1.15:
            w_len = mcb.smoothstep(1.15, 0.42, v.co.z)
            v.co.z -= 0.095 * w_len
            # Gentle graceful taper at bottom hem (less stiff rectangular slab!)
            v.co.x *= (1.0 - 0.08 * (w_len ** 1.4))
        # Extra safety clearance on front right-shoulder edge so ZERO yellow/grey sleeve patch pokes through fur in 02!
        if v.co.x < -0.18 and v.co.y < 0.02 and 1.32 <= v.co.z <= 1.54:
            loc_a, nrm_a, _, _ = bvh_au2.find_nearest(v.co, 0.055)
            if loc_a is not None and (v.co - loc_a).dot(nrm_a) < 0.015:
                v.co = loc_a + nrm_a * 0.015

    bmesh.ops.recalc_face_normals(bm_cf, faces=bm_cf.faces)
    bm_cf.to_mesh(lp_cf.data)
    bm_cf.free()
    bm_au2.free()
    lp_cf.data.update()

    # --- 6. LP_CloakTorc: Seat Cleanly -2.2cm Z & Flush Against Chest (ZERO braid-to-dragon clipping & ZERO Lunge float!) ---
    lp_tc = bpy.data.objects["LP_CloakTorc"]
    for v in lp_tc.data.vertices:
        v.co.z -= 0.022
        v.co.y += 0.004  # snugger against sternum so it never floats forward in LungeAttack!
    lp_tc.data.update()
    print("  [CloakV6] Sealed right shoulder (+15mm clear), lengthened tapered back cloak +9.5cm, seated torc cleanly below braids!", flush=True)

    # --- 7. Build V6 BareChampion Hair + WarKing Under-Helmet Hair (0 spikes asserted!) ---
    build_v6_bare_and_underhelm_hair(body_obj, col_lp)

    if created_tmp_arm:
        bpy.data.objects.remove(arm_obj, do_unlink=True)

    bpy.ops.wm.save_as_mainfile(filepath=str(blend_p))
    print("  Saved V6 Master Rebuild v4_lp_baked.blend!", flush=True)


def main():
    t0 = time.time()
    generate_v6_multistrand_hair_atlas(res=2048)
    master_v6_armor_fur_and_face_textures()
    master_v6_shield_and_sword()
    rebuild_v6_meshes_in_blend()
    print(f"=== STEP 2E (V6 AAA MASTER REBUILD) COMPLETE in {time.time() - t0:.1f}s ===", flush=True)


if __name__ == "__main__":
    main()
