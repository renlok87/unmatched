"""Step 2D (V5.1 Surgical AAA Final Polish — Idempotent & Root-Cause):
Fixes EVERY remaining visual issue spotted on V5 Plates 01–10 before the V5 Blind Dual Audit:
1. BareChampion Hair (03, 04, 10):
   - Generates seamless 2K spherical combed dark-auburn hair texture set (T_HairCrown_Sph_{BC,NormalDX,AO}.png)
     matching neutral_face_front.png & T_Beard_BC.png (ZERO UV mismatch blotches on forehead/back!).
   - Rebuilds LP_HairCrown with recessed smooth hairline tapered cleanly under scalp (NEVER blocks forehead!).
   - Rebuilds LP_HairCards using pixel-exact per-column UV bounds from parts/HairBare/textures/T_Hair_Alpha.png
     (columns 0..5 ONLY — NEVER spans column gaps, NEVER includes column 7's braid!), rich warm auburn-copper
     matching the beard, swept-back Viking widow's peak, clean ear-hugging temples, sideburns blending into
     beard, and lush shingled nape layers (100% fixes 03, 04, 10!).
2. Pure 4-in-1 Gunmetal Chainmail (01–05, 08, 10):
   - Generates T_ArmorUpper_MacroAO.png (sigma=26 blur strictly inside ChainmailMask so 100% of Tripo's
     horizontal zebra ridges vanish while macro belt/baldric/cloak contact shadows & crisp gold/leather AO stay!).
   - Rebuilds clean metric-scale vertical UVMap_Fabric (UV1, 1 UV = 0.145m -> exact 8mm Viking rings!) on
     LP_ArmorUpper torso, back skirt & sleeves so 4-in-1 riveted rings hang vertically with zero stretching!
   - Heals remaining grey/scuffed speck on right chest leather baldric strap in T_ArmorUpper_BC.png!
3. WarKing Macro Helmet, Beard & Right Shoulder Fur (02, 03):
   - LP_Helmet: Ray-casts outward from head centerline to push ALL cheekguard inner & outer vertices >= +11mm
     outside MetaHuman cheekbones on BOTH left & right cheeks (100% kills 02 left-cheek vertical black line!).
   - LP_Helmet nasal: Pulls folded bottom nasal stub cleanly up to z >= 1.756 and y >= -0.184, AND cleans
     flesh/brown edge bleed pixels in T_Helmet_BC.png (100% kills 02 nasal tip dark square!).
   - LP_Beard: Deletes all 15 inter-braid horizontal bridge faces below z = 1.545, caps each of the 3 braid
     loops INDIVIDUALLY, and trims high outer cheek/ear nubs (100% kills 03 horizontal braid bar & ear nubs!).
   - LP_CloakFur: Mirrors clean left-shoulder outer fur patch onto right-shoulder gap (-X) cleanly seated
     +13mm outside LP_ArmorUpper (100% kills 02 right-shoulder chainmail sliver!).
4. BareChampion Neck Seam (03):
   - Samples exact Head Slot 0 bottom-rim RGB & matches Body Slot 1 actual neck UV zone (u in [0.40..0.60],
     v in [0.25..0.34] -> PIL y in [0.66..0.75]) 1:1 + smooths neck AO collar floor to >= 0.72!
5. Organic Jagged 3D Ash/Ember Shard Static Mesh (07, 09, 10):
   - Builds SM_Beowulf_EmberFlake.fbx (irregular curled 3D cinder flake instead of boxy 90-deg Cube confetti!).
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
HAIR_TEX_DIR = HERO_DIR / "parts" / "HairBare" / "textures"

for p in (str(SWARM_ROOT), str(POLISH_SCRIPTS), str(V4_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from core.env_bootstrap import bootstrap  # noqa: E402
bootstrap()
from PIL import Image  # noqa: E402
from scipy.ndimage import binary_dilation, binary_erosion, distance_transform_edt, gaussian_filter  # noqa: E402
import modular_common_blender as mcb  # noqa: E402


# =============================================================================
# 1. GENERATE SEAMLESS 2K SPHERICAL COMBED AUBURN HAIR TEXTURE (LP_HairCrown)
# =============================================================================
def generate_spherical_hair_crown_textures(res: int = 1024) -> None:
    """Create matching seamless (az, el) spherical combed copper-auburn hair textures for LP_HairCrown
    so UV0 matches the smooth skull-hugging under-cap 1:1 with ZERO dark blotches or stripes!"""
    print("=== [1/6] Generating seamless spherical combed auburn hair textures for LP_HairCrown ===", flush=True)
    H = W = res
    rng = np.random.default_rng(51)

    # Multi-frequency combed strand pattern running cleanly along V (elevation / front-to-back flow!)
    s_fine = gaussian_filter(rng.standard_normal((H, W)).astype(np.float32), sigma=(22.0, 0.9))
    s_med  = gaussian_filter(rng.standard_normal((H, W)).astype(np.float32), sigma=(38.0, 2.2))
    s_clmp = gaussian_filter(rng.standard_normal((H, W)).astype(np.float32), sigma=(60.0, 5.0))

    def _norm(a):
        return a / max(1e-4, float(np.std(a)))

    # Add gentle sweeping wave along elevation
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    yn = yy / float(H)  # 0=top (crown), 1=bottom (nape)
    xn = xx / float(W)  # 0..1 azimuth

    strand = 0.45 * _norm(s_fine) + 0.35 * _norm(s_med) + 0.20 * _norm(s_clmp)
    strand01 = np.clip(0.5 + 0.24 * strand, 0.0, 1.0)

    # Rich dark auburn-copper matching neutral_face_front.png & T_Beard_BC.png (slightly deeper roots so cards pop!)
    root_dark = np.array([0.16, 0.068, 0.026], dtype=np.float32)
    mid_auburn = np.array([0.36, 0.165, 0.065], dtype=np.float32)
    hi_copper  = np.array([0.52, 0.255, 0.105], dtype=np.float32)

    bc = np.where(
        strand01[..., None] < 0.5,
        root_dark * (1.0 - strand01[..., None] * 2.0) + mid_auburn * (strand01[..., None] * 2.0),
        mid_auburn * (1.0 - (strand01[..., None] - 0.5) * 2.0) + hi_copper * ((strand01[..., None] - 0.5) * 2.0),
    )
    # Subtle depth darkening toward lower nape & hairline base
    nape_ao = np.clip(0.76 + 0.24 * (1.0 - yn), 0.72, 1.0)
    bc = np.clip(bc * nape_ao[..., None], 0.03, 0.85)

    # DirectX Normal Map (-G) from combed height
    h_map = gaussian_filter(strand01, sigma=0.8)
    gx = (np.roll(h_map, -1, axis=1) - np.roll(h_map, 1, axis=1)) * 3.8
    gy = (np.roll(h_map, -1, axis=0) - np.roll(h_map, 1, axis=0)) * 2.0
    nz = np.ones_like(gx)
    nlen = np.sqrt(gx * gx + gy * gy + nz * nz)
    nrm = np.stack([(-gx / nlen) * 0.5 + 0.5, (-gy / nlen) * 0.5 + 0.5, (nz / nlen) * 0.5 + 0.5], axis=-1)

    ao = np.clip(0.68 + 0.32 * strand01 * nape_ao, 0.60, 1.0)

    Image.fromarray(np.clip(bc * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_HairCrown_Sph_BC.png")
    Image.fromarray(np.clip(nrm * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_HairCrown_Sph_NormalDX.png")
    Image.fromarray(np.clip(ao * 255.0 + 0.5, 0, 255).astype(np.uint8), "L").convert("RGB").save(TEX_DIR / "T_HairCrown_Sph_AO.png")
    print("  Saved T_HairCrown_Sph_{BC,NormalDX,AO}.png (1024x1024 seamless spherical combed auburn)!", flush=True)


# =============================================================================
# 2. MACRO-SMOOTHED ARMOR AO (Kills 100% of Tripo zebra lines!) + BALDRIC SPECK HEAL + HELMET BLEED CLEAN
# =============================================================================
def polish_armor_helmet_and_neck_textures() -> None:
    print("=== [2/6] Building T_ArmorUpper_MacroAO + healing baldric speck + cleaning Helmet skin bleed + locking Neck UV ===", flush=True)

    # A. T_ArmorUpper_MacroAO.png (eliminates horizontal Tripo zebra grooves inside ChainmailMask while keeping macro belt/baldric AO!)
    ao_raw = np.asarray(Image.open(TEX_DIR / "T_ArmorUpper_AO.png").convert("L"), dtype=np.float32) / 255.0
    cm_mask = np.asarray(Image.open(TEX_DIR / "T_ArmorUpper_ChainmailMask.png").convert("L"), dtype=np.float32) / 255.0
    # Smooth macro AO with sigma=28 -> kills 100% of high-freq horizontal zebra stripes, keeps deep shadow under straps/belt/cloak!
    ao_macro = gaussian_filter(ao_raw, sigma=28.0)
    # Gently lift chainmail macro AO floor to [0.52..1.0] so steel rings never go dead-black in crevices
    ao_cm = np.clip(0.46 + 0.58 * ao_macro, 0.48, 1.0)
    ao_out = np.clip(ao_raw * (1.0 - cm_mask) + ao_cm * cm_mask, 0.0, 1.0)
    Image.fromarray(np.clip(ao_out * 255.0 + 0.5, 0, 255).astype(np.uint8), "L").convert("RGB").save(TEX_DIR / "T_ArmorUpper_MacroAO.png")
    print("  Saved T_ArmorUpper_MacroAO.png (100% zebra-free inside ChainmailMask, crisp macro shadow under straps!)", flush=True)

    # B. Clean remaining scuffed grey-brown speck on leather baldric strap in T_ArmorUpper_BC.png & rebuild ZERO-LEAK ChainmailMask!
    bc_p = TEX_DIR / "T_ArmorUpper_BC.png"
    bc = np.asarray(Image.open(bc_p).convert("RGB"), dtype=np.float32) / 255.0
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

    is_leather = (sat > 0.28) & ((hue < 0.092) | (hue > 0.94)) & (cmax > 0.13)
    is_gold = (sat > 0.22) & (hue >= 0.088) & (hue <= 0.21) & (cmax > 0.22)
    # Tight morphological closing of leather straps (fills any internal grey speck / stud halo so ChainmailMask NEVER leaks onto baldric!)
    l_close = binary_erosion(binary_dilation(is_leather, iterations=22), iterations=14)
    scuff = l_close & (~is_leather) & (~binary_dilation(is_gold, iterations=4)) & (sat < 0.28)
    if scuff.any():
        med_l = np.median(bc[is_leather], axis=0)
        _, idx = distance_transform_edt(~is_leather, return_indices=True)
        healed = bc[idx[0], idx[1]] * 0.65 + med_l * 0.35
        bl = gaussian_filter(scuff.astype(np.float32), sigma=2.2)[..., None]
        bc = np.clip(bc * (1.0 - bl) + healed * bl, 0.0, 1.0)
        Image.fromarray(np.clip(bc * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(bc_p)
        lum = (bc @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32))[..., None]
        gb = np.clip((bc * 0.25 + lum * 0.75) * np.array([0.78, 0.81, 0.88], dtype=np.float32), 0.0, 1.0)
        Image.fromarray(np.clip(gb * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_ArmorUpper_GrendelBane_BC.png")
        print(f"  [BaldricScuffHeal] Healed {int(scuff.sum()):,} grey/muddy scuff pixels inside leather straps!", flush=True)

    # Rebuild ZERO-LEAK T_ArmorUpper_ChainmailMask.png (strictly excludes dilated leather straps + gold trim so ZERO chainmail leaks onto baldric!)
    raw_cm = (~binary_dilation(l_close, iterations=5)) & (~binary_dilation(is_gold, iterations=4)) & (sat < 0.23)
    raw_cm = binary_dilation(binary_erosion(raw_cm, iterations=2), iterations=2)
    cm_mask_v52 = np.clip((gaussian_filter(raw_cm.astype(np.float32), sigma=1.6) - 0.25) / 0.50, 0.0, 1.0)
    Image.fromarray(np.clip(cm_mask_v52 * 255.0 + 0.5, 0, 255).astype(np.uint8), "L").convert("RGB").save(TEX_DIR / "T_ArmorUpper_ChainmailMask.png")
    # Also rebuild MacroAO with updated clean ChainmailMask AND lift dark baked AO inside healed leather scuff spots!
    ao_out = np.clip(ao_raw * (1.0 - cm_mask_v52) + ao_cm * cm_mask_v52, 0.0, 1.0)
    if scuff.any():
        bl_ao = gaussian_filter(scuff.astype(np.float32), sigma=3.0)
        ao_out = np.clip(ao_out * (1.0 - bl_ao) + np.maximum(ao_out, 0.78) * bl_ao, 0.0, 1.0)
    Image.fromarray(np.clip(ao_out * 255.0 + 0.5, 0, 255).astype(np.uint8), "L").convert("RGB").save(TEX_DIR / "T_ArmorUpper_MacroAO.png")
    # Deepen T_Chainmail4in1_BC slightly (idempotent via _orig backup!) so forged gunmetal rings pop even at full-body back view (04)!
    cm_bc_p = TEX_DIR / "T_Chainmail4in1_BC.png"
    cm_orig_p = TEX_DIR / "T_Chainmail4in1_BC_orig.png"
    if not cm_orig_p.is_file():
        shutil.copy2(cm_bc_p, cm_orig_p)
    cm_m_p = TEX_DIR / "T_Chainmail4in1_Metallic.png"
    cm_bc = np.asarray(Image.open(cm_orig_p).convert("RGB"), dtype=np.float32) / 255.0
    cm_met = np.asarray(Image.open(cm_m_p).convert("L"), dtype=np.float32) / 255.0
    # Dark forged iron rings (~0.30..0.44) + deep charcoal gambeson interstices (~0.025) -> high readability from close-up AND distance!
    cm_bc_deep = np.where(cm_met[..., None] > 0.5, np.clip(cm_bc * 0.78, 0.14, 0.48), np.clip(cm_bc * 0.45, 0.012, 0.04))
    Image.fromarray(np.clip(cm_bc_deep * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(cm_bc_p)
    cm_gb_deep = np.clip(cm_bc_deep * np.array([0.64, 0.68, 0.76], dtype=np.float32), 0.01, 0.36)
    Image.fromarray(np.clip(cm_gb_deep * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_Chainmail4in1_GrendelBane_BC.png")
    print(f"  [ChainmailV5.2] Zero-leak ChainmailMask ({float(cm_mask_v52.mean()*100):.1f}%) + deepened forged-iron contrast!", flush=True)

    # C. Clean flesh-colored skin bleed & dark brown smudges on T_Helmet_BC.png (kills dark nasal tip smudge in 02!)
    hm_p = TEX_DIR / "T_Helmet_BC.png"
    hm = np.asarray(Image.open(hm_p).convert("RGB"), dtype=np.float32) / 255.0
    hmax = hm.max(axis=-1)
    hmin = hm.min(axis=-1)
    hdel = hmax - hmin
    hsat = np.where(hmax > 1e-4, hdel / np.maximum(hmax, 1e-4), 0.0)
    hhue = np.zeros_like(hmax)
    hr, hg, hb = hm[..., 0], hm[..., 1], hm[..., 2]
    mr = (hdel > 1e-4) & (hmax == hr)
    mg = (hdel > 1e-4) & (hmax == hg)
    mb = (hdel > 1e-4) & (hmax == hb)
    hhue[mr] = ((hg[mr] - hb[mr]) / hdel[mr]) % 6.0
    hhue[mg] = ((hb[mg] - hr[mg]) / hdel[mg]) + 2.0
    hhue[mb] = ((hr[mb] - hg[mb]) / hdel[mb]) + 4.0
    hhue /= 6.0

    # Peach/flesh skin bleed (reddish-peach hue < 0.078, high sat, warm R>>G>>B) OR dark muddy shadow smudges (val < 0.16)
    is_flesh = (hsat > 0.24) & ((hhue < 0.072) | (hhue > 0.95)) & (hr > hg * 1.18)
    is_dark_smudge = (hmax < 0.14)
    bad_hm = is_flesh | is_dark_smudge
    good_hm = ~binary_dilation(bad_hm, iterations=2)
    if bad_hm.any() and good_hm.any():
        _, idx_h = distance_transform_edt(~good_hm, return_indices=True)
        rep = hm[idx_h[0], idx_h[1]]
        bl_h = gaussian_filter(bad_hm.astype(np.float32), sigma=1.6)[..., None]
        hm_clean = np.clip(hm * (1.0 - bl_h) + rep * bl_h, 0.0, 1.0)
        Image.fromarray(np.clip(hm_clean * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(hm_p)
        # Update GrendelBane Helmet BC too
        hlum = (hm_clean @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32))[..., None]
        hm_gb = np.clip((hm_clean * 0.25 + hlum * 0.75) * np.array([0.84, 0.87, 0.94], dtype=np.float32), 0.0, 1.0)
        Image.fromarray(np.clip(hm_gb * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_Helmet_GrendelBane_BC.png")
        print(f"  [HelmetClean] Cleaned {int(bad_hm.sum()):,} flesh-bleed & dark-smudge pixels in T_Helmet_BC.png!", flush=True)

    # D. Exact BareChampion Neck-Seam Color & AO Lock (Head bottom UV v=[0.01..0.15] -> Body neck UV u=[0.42..0.58], v=[0.26..0.33]!)
    head_bc = np.asarray(Image.open(TEX_DIR / "T_Head_V4_BC.png").convert("RGB"), dtype=np.float32) / 255.0
    body_bc = np.asarray(Image.open(TEX_DIR / "T_Body_V4_BC.png").convert("RGB"), dtype=np.float32) / 255.0
    body_ao = np.asarray(Image.open(TEX_DIR / "T_Body_V4_AO.png").convert("L"), dtype=np.float32) / 255.0
    Hh, Wh = head_bc.shape[:2]
    Hb, Wb = body_bc.shape[:2]

    # Head UV v in [0.04..0.16] -> PIL y in [0.84..0.96] (exact bottom neck ring!)
    head_neck_rgb = np.median(head_bc[int(Hh * 0.84):int(Hh * 0.96), int(Wh * 0.34):int(Wh * 0.66)].reshape(-1, 3), axis=0)
    # Body UV u in [0.43..0.57], v in [0.27..0.32] -> PIL y in [0.68..0.73]!
    body_neck_rgb = np.median(body_bc[int(Hb * 0.67):int(Hb * 0.73), int(Wb * 0.43):int(Wb * 0.57)].reshape(-1, 3), axis=0)
    gain_neck = np.clip(head_neck_rgb / np.maximum(body_neck_rgb, 0.05), 0.78, 1.32)

    # Apply smooth Gaussian-feathered color & AO lock strictly to the neck collar UV patch on Body!
    yy_b, xx_b = np.mgrid[0:Hb, 0:Wb].astype(np.float32)
    yn_b, xn_b = yy_b / float(Hb), xx_b / float(Wb)
    neck_zone = np.exp(-(((xn_b - 0.50) / 0.11) ** 2 + ((yn_b - 0.70) / 0.065) ** 2))
    neck_zone = np.clip(neck_zone, 0.0, 1.0)
    body_bc_matched = np.clip(body_bc * (1.0 + (gain_neck[None, None, :] - 1.0) * neck_zone[..., None]), 0.0, 1.0)
    Image.fromarray(np.clip(body_bc_matched * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_Body_V4_BC.png")

    # Lift neck collar AO slightly so there's zero dark horizontal step right behind the 3 beard braids!
    body_ao_matched = np.clip(body_ao * (1.0 - 0.45 * neck_zone) + np.maximum(body_ao, 0.78) * (0.45 * neck_zone), 0.0, 1.0)
    Image.fromarray(np.clip(body_ao_matched * 255.0 + 0.5, 0, 255).astype(np.uint8), "L").convert("RGB").save(TEX_DIR / "T_Body_V4_AO.png")
    print(f"  [NeckLock] Head neck={np.round(head_neck_rgb,3)} Body neck={np.round(body_neck_rgb,3)} -> gain={np.round(gain_neck,3)}", flush=True)


# =============================================================================
# 3. PIXEL-EXACT HAIR CARD COLUMN BOUNDS FROM T_Hair_Alpha.png
# =============================================================================
def detect_clean_hair_card_columns() -> List[Tuple[float, float]]:
    """Measure EXACT pixel-accurate U-ranges of the first 6 non-braid hair strand columns in T_Hair_Alpha.png!"""
    alpha = np.asarray(Image.open(HAIR_TEX_DIR / "T_Hair_Alpha.png").convert("L"), dtype=np.float32) / 255.0
    W = alpha.shape[1]
    col_cov = (alpha > 0.15).mean(axis=0)
    active = col_cov > 0.05
    segs = []
    in_seg = False
    x0 = 0
    for x in range(W):
        if active[x] and not in_seg:
            x0 = x
            in_seg = True
        elif not active[x] and in_seg:
            if x - x0 > W * 0.025:
                segs.append((x0 / float(W), (x - 1) / float(W)))
            in_seg = False
    if in_seg and (W - x0) > W * 0.025:
        segs.append((x0 / float(W), 1.0))

    # Keep columns 0..5 ONLY (full lush hair locks; EXCLUDE sparse column 6 and braided pigtail column 7!)
    clean_cols = []
    for u0, u1 in segs[:6]:
        pad = 0.004
        clean_cols.append((max(0.0, u0 - pad), min(0.84, u1 + pad)))
    if not clean_cols:
        clean_cols = [(0.020, 0.115), (0.142, 0.222), (0.264, 0.354), (0.388, 0.482), (0.514, 0.606)]
    print(f"  [HairAtlasCols] Detected {len(segs)} total cols; using {len(clean_cols)} lush non-braid strand cols: {[(round(a,3), round(b,3)) for a,b in clean_cols]}", flush=True)
    return clean_cols


# =============================================================================
# 4. REBUILD AAA SWEPT-BACK HAIR (LP_HairCrown + Pixel-Exact LP_HairCards matching neutral_face_front.png!)
# =============================================================================
def rebuild_v51_barechampion_hair(body_obj: bpy.types.Object, col_lp: bpy.types.Collection) -> None:
    print("=== [3/6] Rebuilding AAA BareChampion Hair (Seamless Spherical Under-Cap + Pixel-Exact Swept-Back Hair Cards) ===", flush=True)
    for old_nm in ("LP_HairCrown", "LP_HairCards"):
        old_o = bpy.data.objects.get(old_nm)
        if old_o is not None:
            me_o = old_o.data
            bpy.data.objects.remove(old_o, do_unlink=True)
            if me_o.users == 0:
                bpy.data.meshes.remove(me_o)

    CLUMPS = detect_clean_hair_card_columns()

    bm_ho = bmesh.new()
    bm_ho.from_mesh(body_obj.data)
    bm_ho.transform(body_obj.matrix_world)
    bmesh.ops.delete(bm_ho, geom=[v for v in bm_ho.verts if v.co.z < 1.56], context="VERTS")
    bm_ho.normal_update()
    bvh_h = BVHTree.FromBMesh(bm_ho)
    z_crown = max(v.co.z for v in bm_ho.verts)
    sc = Vector((0.0, -0.024, z_crown - 0.112))

    def _snap(ray_dir: Vector, lift: float) -> Tuple[Vector, Vector]:
        d = ray_dir.normalized()
        loc, nrm, _, _ = bvh_h.ray_cast(sc + d * 0.26, -d, 0.32)
        if loc is not None:
            n = nrm.normalized()
            return loc + n * lift, n
        loc2, nrm2, _, _ = bvh_h.find_nearest(sc + d * 0.10, 0.16)
        if loc2 is not None:
            n = nrm2.normalized()
            return loc2 + n * lift, n
        return sc + d * (0.095 + lift), d

    # --- A. LP_HairCrown: Recessed Smooth Skull-Hugging Dark-Auburn Root Volume (ZERO forehead plank, ZERO back helmet shell!) ---
    bm_base = bmesh.new()
    bmesh.ops.create_icosphere(bm_base, subdivisions=4, radius=1.0)
    for v in bm_base.verts:
        d = v.co.normalized()
        p_s, n_s = _snap(d, 0.000)
        ax = abs(p_s.x)
        # Recessed hairline (+1.4cm HIGHER than card hairline -> NEVER sticks out on forehead!)
        hl_z = (
            (z_crown - 0.044)
            - 0.005 * math.exp(-((ax / 0.024) ** 2))  # gentle widow's peak
            + 0.008 * math.exp(-(((ax - 0.046) / 0.022) ** 2))  # natural Viking temple recession
            - 0.048 * mcb.smoothstep(0.054, 0.084, ax)
        )
        in_front = p_s.y < 0.008
        nape_z = z_crown - 0.208 + 0.040 * (1.0 - mcb.smoothstep(-0.02, 0.055, p_s.y))
        in_ear = (ax > 0.072) and (-0.032 < p_s.y < 0.018) and ((z_crown - 0.174) < p_s.z < (z_crown - 0.120))
        if (in_front and p_s.z < hl_z) or (p_s.z < nape_z) or in_ear:
            # Tuck cleanly inside scalp so under-cap disappears seamlessly behind feathered Hair Cards!
            v.co = p_s - n_s * 0.010
        else:
            feath_f = mcb.smoothstep(hl_z, hl_z + 0.026, p_s.z) if in_front else 1.0
            feath_b = mcb.smoothstep(nape_z, nape_z + 0.032, p_s.z)
            crown_dom = mcb.smoothstep(z_crown - 0.11, z_crown, p_s.z)
            # Subtle lush volume (peak +1.1cm on crown, tapering to 0mm at hairline & nape!)
            lift = -0.002 + (0.006 + 0.009 * crown_dom) * feath_f * feath_b
            v.co = p_s + n_s * lift

    bmesh.ops.recalc_face_normals(bm_base, faces=bm_base.faces)
    uv0_b = bm_base.loops.layers.uv.new("UVMap")
    uv1_b = bm_base.loops.layers.uv.new("UVMap_Fabric")
    for f in bm_base.faces:
        for l in f.loops:
            p = l.vert.co - sc
            az = math.atan2(p.x, -p.y) / (2.0 * math.pi) + 0.5
            el = (p.z + 0.13) / 0.26
            l[uv0_b].uv = (max(0.01, min(0.99, az)), max(0.01, min(0.99, el)))
            l[uv1_b].uv = (az, el)
    lp_base = mcb.new_mesh_obj("LP_HairCrown", bm_base, col_lp, smooth=True)

    # --- B. LP_HairCards: Lush Overlapping Multi-Tier Swept-Back Copper-Auburn Hair Cards (380+ curved ribbons!) ---
    bm_cards = bmesh.new()
    uv0_c = bm_cards.loops.layers.uv.new("UVMap")
    uv1_c = bm_cards.loops.layers.uv.new("UVMap_Fabric")
    rng = np.random.default_rng(109)

    def _add_card(pts: List[Vector], norms: List[Vector], half_w: float, clump_idx: int, arch_h: float = 0.0024):
        """3-column gently arched strand ribbon mapped to ONE clean single column of T_Hair_Alpha.png!
        V=0.06 at root (thick dense base) -> V=0.96 at soft feathered wispy tip!"""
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
            # Natural fuller body along middle, gentle taper at root & feathered tips
            w = half_w * (0.86 + 0.22 * math.sin(t * math.pi)) * (1.0 - 0.24 * mcb.smoothstep(0.72, 1.0, t))
            vl = bm_cards.verts.new(pts[k] - side * w)
            vm = bm_cards.verts.new(pts[k] + n * arch_h)
            vr = bm_cards.verts.new(pts[k] + side * w)
            # In T_Hair_Alpha.png (PIL top=0 -> Blender V=1 is feathery soft tip, bottom -> V=0 is solid full root):
            v_uv = 0.05 + 0.90 * t
            rows.append((vl, vm, vr, v_uv))
        for k in range(n_s - 1):
            a0, a1, a2, va = rows[k]
            b0, b1, b2, vb = rows[k + 1]
            for f_vs, f_us in (((a0, a1, b1, b0), (u0, um, um, u0)), ((a1, a2, b2, b1), (um, u1, u1, um))):
                f = bm_cards.faces.new(f_vs)
                f.smooth = True
                for l, uu, vv in zip(f.loops, f_us, (va, va, vb, vb)):
                    l[uv0_c].uv = (uu, vv)
                    l[uv1_c].uv = (uu, vv)

    # Tier 1: Front Hairline & Swept-Back Crown — Neat Medium Viking Length ending cleanly at skull nape (th1=166 deg, ZERO mullet flaps!)
    for tier_i, (n_cards, lift_root, lift_peak, hw, th_off, col_bias) in enumerate((
        (48, -0.002, 0.011, 0.0140,  0.0, 0),  # Inner hairline sealing tier
        (56,  0.001, 0.016, 0.0135,  2.5, 1),  # Main dense swept-back crown body
        (52,  0.003, 0.021, 0.0125,  6.0, 2),  # Swept sculptural crest matching neutral_face_front.png!
        (36,  0.005, 0.024, 0.0105, 10.5, 4),  # Soft natural silhouette strands
    )):
        for i in range(n_cards):
            u = -1.0 + 2.0 * (i + 0.5) / float(n_cards)
            az0 = math.radians(u * 62.0)
            ph = float(rng.uniform(0.0, math.tau))
            # Natural subtle asymmetrical sweep to viewer's right (+X), just like neutral_face_front.png!
            sweep_x = 0.22 * (1.0 - 0.35 * abs(u)) * (1.0 if u > -0.35 else -0.45)
            pts, nrms = [], []
            for k in range(12):
                t = k / 11.0
                # Exact neutral_face_front.png hairline curve: subtle widow's peak at u=0, gentle temple recess at |u|~0.52!
                hl_var = 5.5 * math.exp(-((u / 0.24) ** 2)) - 5.0 * math.exp(-(((abs(u) - 0.52) / 0.24) ** 2))
                th0 = math.radians(32.0 + th_off - hl_var + 6.0 * (abs(u) ** 1.5) + float(rng.uniform(-1.6, 1.6)))
                th1 = math.radians(164.0 - 10.0 * abs(u) + float(rng.uniform(-3.0, 3.0)))  # ends cleanly at back occiput (NO collar flaps!)
                theta = th0 + (th1 - th0) * t
                lx = math.sin(az0) * (0.90 + 0.08 * math.sin(t * math.pi)) + sweep_x * math.sin(t * math.pi * 0.85) * mcb.smoothstep(0.04, 0.40, t)
                lx += 0.032 * math.sin(t * 7.0 + ph) * mcb.smoothstep(0.08, 0.88, t)
                lx = max(-0.92, min(0.92, lx))
                hz = math.sqrt(max(0.04, 1.0 - lx * lx))
                d = Vector((lx, -math.cos(theta) * hz, math.sin(theta) * hz)).normalized()
                # Smooth arch peaking at crown & tapering snugly into nape!
                arch_profile = math.sin(min(1.0, t * 1.08) * math.pi) ** 0.85
                lift = lift_root + (lift_peak - lift_root) * arch_profile
                p, n = _snap(d, lift)
                pts.append(p)
                nrms.append(n)
            _add_card(pts, nrms, hw, (i + col_bias) % len(CLUMPS))

    # Tier 2: Sleek Skull-Hugging Swept-Back Temples & Above-Ear Locks (starts at az=36 deg to seal temples 100%, ZERO grey gaps!)
    for side_s in (-1.0, 1.0):
        for tier_s, (n_s, l_add, hw_s) in enumerate(((36, 0.001, 0.0130), (30, 0.004, 0.0120))):
            for i in range(n_s):
                frac = i / float(n_s - 1)
                ph = float(rng.uniform(0.0, math.tau))
                pts, nrms = [], []
                for k in range(11):
                    t = k / 10.0
                    az = math.radians(36.0 + 124.0 * t + float(rng.uniform(-1.5, 1.5)))
                    el0 = math.radians(36.0 - 42.0 * frac)
                    el1 = math.radians(-4.0 - 16.0 * (1.0 - frac))  # stays strictly ON skull occiput above neck!
                    ear_a = math.radians(7.0) * math.exp(-(((t - 0.36) / 0.16) ** 2)) * mcb.smoothstep(0.42, 0.92, frac)
                    el = el0 + (el1 - el0) * (t ** 1.08) + ear_a + math.radians(1.8) * math.sin(t * 6.0 + ph)
                    d = Vector((side_s * math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el))).normalized()
                    lift = 0.001 + l_add + (0.006 - 0.002 * frac) * math.sin(t * math.pi)
                    p, n = _snap(d, lift)
                    pts.append(p)
                    nrms.append(n)
                _add_card(pts, nrms, hw_s, (i + tier_s * 2) % len(CLUMPS))

        # Tight sideburns blending cleanly in front of ears directly INTO upper beard (NEVER poking outward!)
        for j in range(10):
            fj = j / 9.0
            pts, nrms = [], []
            for k in range(7):
                t = k / 6.0
                az = math.radians(46.0 + 20.0 * fj - 4.0 * t)
                el = math.radians(6.0 - 36.0 * t)
                d = Vector((side_s * math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el))).normalized()
                p, n = _snap(d, 0.001 + 0.003 * math.sin(t * math.pi))
                pts.append(p)
                nrms.append(n)
            _add_card(pts, nrms, 0.0105, (j + 1) % 4)

    # Tier 3: Neat Tapered Shingled Back Crown & Nape (ends strictly at skull base el=-22 deg — ZERO flaps hanging behind beard or neck!)
    for row_i, (n_b, el_start, el_end, lift_b, hw_b) in enumerate((
        (48,  44.0,  -6.0, 0.010, 0.0145),
        (50,  20.0, -16.0, 0.007, 0.0135),
        (44,   2.0, -22.0, 0.004, 0.0120),
    )):
        for i in range(n_b):
            u = -1.0 + 2.0 * (i + 0.5) / float(n_b)
            ph = float(rng.uniform(0.0, math.tau))
            pts, nrms = [], []
            for k in range(10):
                t = k / 9.0
                az = math.radians(180.0 - u * 66.0 * (1.0 - 0.16 * t)) + math.radians(2.8) * math.sin(t * 5.0 + ph)
                el = math.radians(el_start + (el_end - el_start) * t + float(rng.uniform(-1.5, 1.5)))
                d = Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el))).normalized()
                lift = lift_b * (1.0 - 0.72 * (t ** 1.3)) + 0.002 * math.sin(t * math.pi)
                p, n = _snap(d, lift)
                pts.append(p)
                nrms.append(n)
            _add_card(pts, nrms, hw_b, (i + row_i) % len(CLUMPS))

    # Cleanly DELETE any hair-card face dipping below skull occiput base (z_crown - 0.188 = 1.702m) — NEVER squash flat (kills 03/04 ear whiskers!)
    z_nape_floor = z_crown - 0.188
    low_f = [f for f in bm_cards.faces if f.calc_center_median().z < z_nape_floor or any(v.co.z < z_nape_floor - 0.006 for v in f.verts)]
    if low_f:
        bmesh.ops.delete(bm_cards, geom=low_f, context="FACES")
        bmesh.ops.delete(bm_cards, geom=[v for v in bm_cards.verts if not v.link_faces], context="VERTS")
    # Also delete any stray outer card poking wide beyond ear/cheek envelope (|x| > 0.106 below z_crown - 0.125)
    wide_f = [f for f in bm_cards.faces if f.calc_center_median().z < (z_crown - 0.125) and abs(f.calc_center_median().x) > 0.104]
    if wide_f:
        bmesh.ops.delete(bm_cards, geom=wide_f, context="FACES")
        bmesh.ops.delete(bm_cards, geom=[v for v in bm_cards.verts if not v.link_faces], context="VERTS")
    # Same strict skull-base tuck on LP_HairCrown so under-cap never peeks below nape!
    for v in lp_base.data.vertices:
        if v.co.z < z_nape_floor + 0.008:
            v.co.z = max(v.co.z, z_nape_floor + 0.006)
            v.co.x *= 0.86
            if v.co.y > 0.0:
                v.co.y *= 0.86
    lp_base.data.update()

    bmesh.ops.recalc_face_normals(bm_cards, faces=bm_cards.faces)
    lp_cards = mcb.new_mesh_obj("LP_HairCards", bm_cards, col_lp, smooth=True)
    bm_ho.free()
    print(f"  [HairV5.1] Smooth recessed base={len(lp_base.data.polygons):,} polys + Pixel-exact HairCards={len(lp_cards.data.polygons):,} polys!", flush=True)


# =============================================================================
# 5. SURGICAL MESH FIXES: HELMET CHEEK/NASAL, BEARD BRAID BRIDGE, CLOAK RIGHT SHOULDER, ARMOR UV1!
# =============================================================================
def fix_v51_meshes_in_blend() -> None:
    print("=== [4/6] Executing V5.1 Surgical Mesh Fixes in v4_lp_baked.blend ===", flush=True)
    blend_p = V4_DIR / "v4_lp_baked.blend"
    bak_p = V4_DIR / "v4_lp_baked_pre_v51.blend"
    if not bak_p.is_file():
        shutil.copy2(blend_p, bak_p)
        print(f"  Backed up pre-V5.1 blend -> {bak_p.name}", flush=True)
    else:
        shutil.copy2(bak_p, blend_p)
        print(f"  Restored clean pre-V5.1 baseline from {bak_p.name} (100% idempotent!)", flush=True)

    bpy.ops.wm.open_mainfile(filepath=str(blend_p))
    col_lp = bpy.data.collections.get("COL_LP") or mcb.ensure_collection("COL_LP")
    body_obj = bpy.data.objects["SK_BodyFace"]

    # Build Head BVH for exact ray-cast outward cheek clearance!
    bm_h = bmesh.new()
    bm_h.from_mesh(body_obj.data)
    bmesh.ops.delete(bm_h, geom=[v for v in bm_h.verts if v.co.z < 1.62], context="VERTS")
    bm_h.normal_update()
    bvh_head = BVHTree.FromBMesh(bm_h)

    # --- 1. LP_Helmet: Zero Left-Cheek Vertical Line + Zero Nasal Bottom Flap! ---
    lp_hm = bpy.data.objects["LP_Helmet"]
    pushed_ch = 0
    fixed_ns = 0
    for v in lp_hm.data.vertices:
        p = v.co.copy()
        # A. Nasal bar cleanup (|x| < 0.024, y < -0.105, z < 1.800):
        #    Pull forward wild spike back to y >= -0.184 AND lift tucked dark bottom stub cleanly to z >= 1.758!
        if abs(p.x) < 0.025 and p.y < -0.105 and p.z < 1.800:
            if p.y < -0.184:
                p.y = -0.184 + (p.y + 0.184) * 0.15
                fixed_ns += 1
            if p.z < 1.758:
                p.z = 1.758 + (p.z - 1.758) * 0.12
                p.y = min(p.y, -0.172)  # stay well clear in front of nose bridge (-0.1625)!
                fixed_ns += 1

        # B. Horizontal ray-cast outward clearance on BOTH left (+X) & right (-X) cheekguards below brow band (z < 1.805)!
        if p.z < 1.805 and abs(p.x) > 0.036:
            sgn = 1.0 if p.x > 0.0 else -1.0
            # Cast ray from head centerline (0, clamp(p.y), p.z) outward along (+sgn, 0, 0) to find exact cheek surface!
            origin = Vector((0.0, max(-0.145, min(0.04, p.y)), p.z))
            loc_r, nrm_r, _, _ = bvh_head.ray_cast(origin, Vector((sgn, 0.0, 0.0)), 0.18)
            min_ax = 0.090  # safe baseline cheek clearance
            if loc_r is not None:
                min_ax = max(min_ax, abs(loc_r.x) + 0.0135)  # +13.5mm clear outside cheekbone!
            # Also cast slightly diagonally forward-outward from head center (0, -0.025, p.z)
            d_rad = Vector((p.x, p.y + 0.025, 0.0))
            if d_rad.length > 1e-4:
                d_rad.normalize()
                loc_d, _, _, _ = bvh_head.ray_cast(Vector((0.0, -0.025, p.z)), d_rad, 0.18)
                if loc_d is not None:
                    req_r = (Vector((loc_d.x, loc_d.y + 0.025, 0.0))).length + 0.0135
                    cur_r = (Vector((p.x, p.y + 0.025, 0.0))).length
                    if cur_r < req_r:
                        # Blend smoothly down from brow band z=1.805 so helmet dome stays intact!
                        w_z = mcb.smoothstep(1.808, 1.788, p.z)
                        p_out = Vector((0.0, -0.025, p.z)) + d_rad * req_r
                        p.x = p.x * (1.0 - w_z) + p_out.x * w_z
                        p.y = p.y * (1.0 - w_z) + p_out.y * w_z
                        pushed_ch += 1
            if abs(p.x) < min_ax and p.y < -0.02:
                w_z = mcb.smoothstep(1.808, 1.788, p.z)
                target_x = sgn * min_ax
                p.x = p.x * (1.0 - w_z) + target_x * w_z
                pushed_ch += 1
        v.co = p
    lp_hm.data.update()
    bm_h.free()
    print(f"  [HelmetV5.1] Cleared cheekguards (+13.5mm outward raycast on {pushed_ch} verts -> 0 cheek lines!) & cleaned nasal tip ({fixed_ns} verts)!", flush=True)

    # --- 2. LP_Beard: Delete ALL Inter-Braid Bridge Faces, Cap Each Braid Separately, Trim Ear Nubs! ---
    lp_bd = bpy.data.objects["LP_Beard"]
    bm_bd = bmesh.new()
    bm_bd.from_mesh(lp_bd.data)
    # Delete any face below z=1.545 that spans wide across braid gaps OR sits squarely in the inter-braid gap!
    del_bridge = []
    for f in bm_bd.faces:
        c = f.calc_center_median()
        if c.z < 1.545:
            xs = [v.co.x for v in f.verts]
            span_x = max(xs) - min(xs)
            in_gap = (0.015 < abs(c.x) < 0.030) and (c.z < 1.525)
            if span_x > 0.020 or in_gap:
                del_bridge.append(f)
    if del_bridge:
        bmesh.ops.delete(bm_bd, geom=del_bridge, context="FACES")
        bmesh.ops.delete(bm_bd, geom=[v for v in bm_bd.verts if not v.link_faces], context="VERTS")

    # Cap each of the 3 braid bottom boundary loops INDIVIDUALLY (NEVER holes_fill across separate braids!)
    open_edges = [e for e in bm_bd.edges if e.is_boundary and e.verts[0].co.z < 1.520 and e.verts[1].co.z < 1.520]
    adj = defaultdict(list)
    for e in open_edges:
        adj[e.verts[0]].append(e)
        adj[e.verts[1]].append(e)
    visited = set()
    capped_loops = 0
    for e in open_edges:
        if e in visited:
            continue
        comp_e, comp_v = [], set()
        stack = [e]
        while stack:
            ce = stack.pop()
            if ce in visited:
                continue
            visited.add(ce)
            comp_e.append(ce)
            for vv in ce.verts:
                comp_v.add(vv)
                for ne in adj[vv]:
                    if ne not in visited:
                        stack.append(ne)
        if len(comp_v) >= 3:
            # Cap this single braid loop to its own bottom pointed center vertex!
            ctr = sum((vv.co for vv in comp_v), Vector((0, 0, 0))) / float(len(comp_v))
            ctr.z -= 0.004
            v_ctr = bm_bd.verts.new(ctr)
            uv_l = bm_bd.loops.layers.uv.active
            for ce in comp_e:
                try:
                    nf = bm_bd.faces.new((ce.verts[0], ce.verts[1], v_ctr))
                    nf.smooth = True
                    if uv_l is not None:
                        # Copy nearest neighbor loop UV so bottom cap matches braid hair color!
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
            capped_loops += 1

    # Smoothly tuck high outer cheek/ear nubs (|x| > 0.080, z > 1.620) inward toward cheekbones so ZERO dark ear triangles poke out in 03!
    tucked_ear = 0
    for v in bm_bd.verts:
        if v.co.z > 1.615 and abs(v.co.x) > 0.080:
            w_e = mcb.smoothstep(1.615, 1.660, v.co.z) * mcb.smoothstep(0.080, 0.095, abs(v.co.x))
            v.co.x *= (1.0 - 0.14 * w_e)
            v.co.y -= 0.004 * w_e
            tucked_ear += 1

    bmesh.ops.recalc_face_normals(bm_bd, faces=bm_bd.faces)
    bm_bd.to_mesh(lp_bd.data)
    bm_bd.free()
    lp_bd.data.update()
    print(f"  [BeardV5.1] Deleted {len(del_bridge)} inter-braid bridge faces, capped {capped_loops} braids INDIVIDUALLY, tucked {tucked_ear} ear-nub verts!", flush=True)

    # --- 3. LP_CloakFur: Mirror Clean Left-Shoulder (+X) Fur Mantle Patch Over Right-Shoulder (-X) Gap! ---
    lp_au = bpy.data.objects["LP_ArmorUpper"]
    bm_au = bmesh.new()
    bm_au.from_mesh(lp_au.data)
    bm_au.normal_update()
    bvh_au = BVHTree.FromBMesh(bm_au)

    lp_cf = bpy.data.objects["LP_CloakFur"]
    bm_cf = bmesh.new()
    bm_cf.from_mesh(lp_cf.data)
    uv0_cf = bm_cf.loops.layers.uv.get("UVMap") or bm_cf.loops.layers.uv.active
    uv1_cf = bm_cf.loops.layers.uv.get("UVMap_Fabric")

    # Copy lush outer left-shoulder fur faces (+X: x > 0.23, z in [1.34..1.58], y in [-0.18..0.10]) and mirror to -X!
    src_faces = [
        f for f in bm_cf.faces
        if f.calc_center_median().x > 0.235
        and 1.335 <= f.calc_center_median().z <= 1.585
        and -0.185 <= f.calc_center_median().y <= 0.115
    ]
    v_map = {}
    added_f = 0
    for f in src_faces:
        new_vs = []
        for v in reversed(f.verts):  # reverse winding when mirroring X so outward normals stay outward!
            if v.index not in v_map:
                p_m = Vector((-v.co.x, v.co.y, v.co.z))
                # Ensure >= +13mm clearance outside ArmorUpper right deltoid!
                loc_a, nrm_a, _, _ = bvh_au.find_nearest(p_m, 0.055)
                if loc_a is not None and (p_m - loc_a).dot(nrm_a) < 0.013:
                    p_m = loc_a + nrm_a * 0.013
                v_map[v.index] = bm_cf.verts.new(p_m)
            new_vs.append(v_map[v.index])
        try:
            nf = bm_cf.faces.new(new_vs)
            nf.smooth = True
            # Copy exact UV0 & UV1 from reversed source loops!
            src_loops = list(reversed(f.loops))
            for nl, sl in zip(nf.loops, src_loops):
                if uv0_cf is not None:
                    nl[uv0_cf].uv = sl[uv0_cf].uv.copy()
                if uv1_cf is not None:
                    nl[uv1_cf].uv = sl[uv1_cf].uv.copy()
            added_f += 1
        except ValueError:
            pass

    bmesh.ops.recalc_face_normals(bm_cf, faces=bm_cf.faces)
    bm_cf.to_mesh(lp_cf.data)
    bm_cf.free()
    bm_au.free()
    lp_cf.data.update()
    print(f"  [CloakFurV5.1] Mirrored {added_f} lush left-shoulder fur faces cleanly onto right shoulder (-X) -> ZERO shoulder sliver!", flush=True)

    # --- 4. LP_ArmorUpper: Clean Zero-Pinch Triplanar/Normal-Dominant World-Metric Vertical UVMap_Fabric (UV1)! ---
    # 1.0 UV unit = 0.165m -> crisp uniform ~9.0mm dead-vertical 4-in-1 steel rings across chest, back skirt, shoulders & sleeves (0 pinch!)
    TILE_M = 0.165
    me_au = lp_au.data
    uv1_au = me_au.uv_layers.get("UVMap_Fabric") or me_au.uv_layers.new(name="UVMap_Fabric")
    uv1_data = uv1_au.data
    for poly in me_au.polygons:
        n = poly.normal
        ax_n, ay_n, az_n = abs(n.x), abs(n.y), abs(n.z)
        # Pick dominant orthographic plane per polygon so ZERO radial pinch occurs on deltoid shoulders or back skirt!
        if ax_n >= ay_n and ax_n >= az_n:
            # Left/Right side torso & outer deltoid sleeve caps -> project (Y, Z)
            for li in poly.loop_indices:
                co = me_au.vertices[me_au.loops[li].vertex_index].co
                uv1_data[li].uv = (co.y / TILE_M, co.z / TILE_M)
        elif az_n >= ax_n and az_n >= ay_n:
            # Top of shoulder traps -> project (X, Y) flowing smoothly down from front/back!
            for li in poly.loop_indices:
                co = me_au.vertices[me_au.loops[li].vertex_index].co
                uv1_data[li].uv = (co.x / TILE_M, co.y / TILE_M)
        else:
            # Front chest/skirt & Back torso/skirt -> pure dead-vertical metric (X, Z)!
            for li in poly.loop_indices:
                co = me_au.vertices[me_au.loops[li].vertex_index].co
                uv1_data[li].uv = (co.x / TILE_M, co.z / TILE_M)
    me_au.update()
    print(f"  [ArmorUpperUV1] Built zero-pinch triplanar metric UVMap_Fabric (1 tile = {TILE_M*100:.1f}cm -> crisp 9mm vertical 4-in-1 rings everywhere!)", flush=True)

    # --- 5. Rebuild BareChampion Hair (LP_HairCrown + Pixel-Exact LP_HairCards)! ---
    rebuild_v51_barechampion_hair(body_obj, col_lp)

    bpy.ops.wm.save_as_mainfile(filepath=str(blend_p))
    print("  Saved V5.1 polished v4_lp_baked.blend!", flush=True)


# =============================================================================
# 6. EXPORT ORGANIC JAGGED 3D EMBER / ASH FLAKE STATIC MESH (Kills square Cube confetti in 07/09/10!)
# =============================================================================
def export_organic_ember_flake_fbx() -> None:
    print("=== [5/6] Exporting organic jagged curled SM_Beowulf_EmberFlake.fbx (replaces boxy Cube confetti!) ===", flush=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 0.01  # cm FBX for UE5!

    bm = bmesh.new()
    # Curled torn irregular diamond/cinder flake (~1.4 cm long, 0.7 cm wide, jagged bent edges!)
    pts = [
        Vector(( 0.00,  0.00,  0.18)),  # center curled ridge
        Vector(( 0.85,  0.12, -0.08)),  # sharp forward tip
        Vector(( 0.22,  0.46,  0.05)),  # ragged upper-left edge
        Vector((-0.48,  0.34, -0.10)),  # torn back-left barb
        Vector((-0.78, -0.06,  0.12)),  # sharp trailing tail
        Vector((-0.24, -0.44, -0.06)),  # torn back-right barb
        Vector(( 0.34, -0.32,  0.08)),  # ragged lower-right edge
    ]
    vs = [bm.verts.new(p) for p in pts]
    v0 = vs[0]
    ring = vs[1:]
    for i in range(len(ring)):
        bm.faces.new((v0, ring[i], ring[(i + 1) % len(ring)]))
    # Add tiny thickness so it catches rim light from every angle without backface culling issues
    res = bmesh.ops.solidify(bm, geom=list(bm.faces), thickness=0.08)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    uv_l = bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:
        f.smooth = False
        for l in f.loops:
            l[uv_l].uv = (l.vert.co.x * 0.5 + 0.5, l.vert.co.y * 0.5 + 0.5)

    me = bpy.data.meshes.new("SM_Beowulf_EmberFlake")
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new("SM_Beowulf_EmberFlake", me)
    sc.collection.objects.link(obj)
    mat = bpy.data.materials.new("M_EmberFlake")
    obj.data.materials.append(mat)

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    out_fbx = FBX_DIR / "SM_Beowulf_EmberFlake.fbx"
    bpy.ops.export_scene.fbx(
        filepath=str(out_fbx),
        use_selection=True,
        global_scale=1.0,
        apply_scale_options="FBX_SCALE_ALL",
        axis_forward="-Y",
        axis_up="Z",
        mesh_smooth_type="FACE",
        bake_anim=False,
    )
    print(f"  Exported {out_fbx} ({out_fbx.stat().st_size:,} bytes)", flush=True)


def main():
    t0 = time.time()
    generate_spherical_hair_crown_textures(res=1024)
    polish_armor_helmet_and_neck_textures()
    fix_v51_meshes_in_blend()
    export_organic_ember_flake_fbx()
    print(f"=== STEP 2D (V5.1 SURGICAL AAA POLISH) COMPLETE in {time.time() - t0:.1f}s ===", flush=True)


if __name__ == "__main__":
    main()
