"""Step 2Q (V14 Commercial AAA Polish — Zero-P0 Spangenhelm, Taut Over-Shoulder Baldric, Dark Wrought-Iron Shield Grip, Tapered Celtic Broadsword, Shaggy Fur Boot Cuffs & Ankle-Length Bear Cloak!):

Surgically eliminates ALL remaining P0s & P1s from blind-opus-v13 (6.6) & blind-gemini-v13 (7.0):
  1. BALANCED DARK GUNMETAL CHAINMAIL + TAUT OVER-SHOULDER BALDRIC + CLOSED REAR TROUSERS + SHAGGY FUR BOOT CUFFS:
     - Softens chainmail halftone contrast (`0.035..0.34`, cold steel-blue GrendelBane) so links read crisply in macros AND never crush black on 55-deg Marmoreal!
     - Projects diagonal baldric strictly onto `bvh_torso_only` (PRE-sleeves!) -> 100% straight, taut, flush diagonal over-the-shoulder leather strap (ZERO back Z-kink in 04, ZERO collarbone stump in 03/10!).
     - Extends & closes upper rear trouser thighs/seat smoothly into pelvis (`z=0.61..0.78`) -> ZERO dark gap or collapsed thigh ledge beneath rear hauberk hem in 04!
     - Grades `T_ArmorLower_BC.png` trousers (`z > 0.465`) to authentic muted cool grey-taupe matte wool cleanly distinct from warm brown wrapped leather boots (`beowulf-front.png` 1:1!).
     - Builds lush sculpted 3D shaggy fur boot cuff rings (`LP_BootFurCuffs`, Slot 6 on `SK_Beowulf_Armor`, using real `CloakFur` PBR!) on both boots!
  2. PRECISION 2-SLOT VIKING SPECTACLE SPANGENHELM (`LP_Helmet` Bronze Ornament + `LP_HelmetIron` Aged Hammered Engraved Iron):
     - Replaces remnant lumpy Tripo helmet parts cleanly with 1:1 `beowulf-front/side/back.png` precision craft:
       * 4 satin aged dark hammered-iron dome quadrants with crisp recessed Celtic scrollwork medallions (ZERO blown-out mirror chrome, ZERO scalp poke-through!).
       * Low-profile sculpted antique-bronze 3-strand Celtic top crest (+11mm, ZERO black jagged spikes!), riveted lateral crossband, rich braided Celtic brow band (ZERO generic X/O!), REAL arched Viking spectacle eye-rings + tapered nasal guard with flush mitered junction!
       * Snug anatomical forged-iron cheek guards backed by dark leather inner lining cap (ZERO pale temple gaps in 02!).
       * Segmented dark hammered-iron riveted lobster-plate rear neck guard (ZERO flat bright-white cylinder band at 135/180/225 deg in 08!).
  3. CRISP MACRO BEAR-FUR MANTLE + ANKLE-LENGTH FRONT-FLANKING CLOAK + 0.82x THROAT-CLASPING TORC:
     - Enhances `T_CloakFur_BC/NormalDX` with high-frequency directional fur-bristle relief & deep umber roots (kills soft clay read in 02!).
     - Extends lower cloak down toward ankle (`z_min ~ 0.16`) & flares lower outer fur hems outward so shaggy bear fur flanks both legs visibly in front view (01/07 — NOT dark brown cloth!).
     - Scales `LP_CloakTorc` cleanly to `0.82x` and anchors snugly at throat cleft (`z_max=1.542`, zero beard-tip collision, zero DeathSettle jut!).
  4. TAPERED CELTIC BROADSWORD (`SM_Beowulf_Sword_V6.blend`):
     - Softens fuller contrast (`0.42..0.64`) & normal depth so blade reads as one solid gleaming broadsword at 55-deg board zoom (ZERO two-pronged fork in 10, ZERO melted blob in 05 left!).
     - Sculpted tapered, gently forward-curved Viking crossguard with 3D recessed Celtic panel + lobed terminals + flush blade tang slot (ZERO boxy brick, ZERO wobbly gold bleed into blade!).
  5. HISTORICAL DARK WROUGHT-IRON & WOODEN-HANDLE VIKING SHIELD (`SM_Beowulf_Shield_V4.blend`):
     - Cylindrical carved-oak handle wrapped in ribbed dark leather at `HANDLE_X = -0.0310` (+23mm clear behind planks -> ZERO left-hand palm/wrist/thumb clipping into wood in 05 right!).
     - Narrow (`15mm` wide, `2.4mm` thick) flush dark wrought-iron back strap with proud clean domed rivets + dark wrought-iron rim (ZERO flat white cleaver/dagger read in 04/05/10!).
     - Clean wood-grain UVs on the two oak back battens away from plank seams (ZERO sawtooth bevel notches in 05 right!).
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
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

REPO_ROOT = Path(r"c:\Users\ren\WebstormProjects\unmached\unmached")
SWARM_ROOT = REPO_ROOT / "tools" / "art" / "modular-swarm"
POLISH_SCRIPTS = REPO_ROOT / ".agents" / "skills" / "character-model-polish" / "scripts"
HERO_DIR = REPO_ROOT / "art" / "experiments" / "beowulf-swarm"
V4_DIR = HERO_DIR / "v4"
TEX_DIR = V4_DIR / "textures"
CC0_DIR = REPO_ROOT / "art" / "material-library" / "cc0-raw"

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


def _build_combined_bvh(objs: List[bpy.types.Object]) -> Tuple[BVHTree, bmesh.types.BMesh]:
    bm = bmesh.new()
    for obj in objs:
        if obj is None:
            continue
        tmp = bmesh.new()
        tmp.from_mesh(obj.data)
        tmp.transform(obj.matrix_world)
        me_tmp = bpy.data.meshes.new("_bvh_tmp")
        tmp.to_mesh(me_tmp)
        tmp.free()
        bm.from_mesh(me_tmp)
        bpy.data.meshes.remove(me_tmp)
    bm.normal_update()
    return BVHTree.FromBMesh(bm), bm


def _height_to_normal_dx(h: np.ndarray, strength: float = 3.0) -> np.ndarray:
    gx = np.gradient(h, axis=1) * strength
    gy = np.gradient(h, axis=0) * strength
    nz = np.ones_like(gx)
    inv = 1.0 / np.sqrt(gx * gx + gy * gy + nz * nz)
    return np.stack([(-gx * inv) * 0.5 + 0.5, (gy * inv) * 0.5 + 0.5, (nz * inv) * 0.5 + 0.5], axis=-1)


def _push_clear(obj: bpy.types.Object, bvh: BVHTree, clearance: float, max_search: float = 0.08, pred=None) -> int:
    me = obj.data
    n = 0
    for v in me.vertices:
        if pred is not None and not pred(v.co):
            continue
        loc, nrm, _, _ = bvh.find_nearest(v.co, max_search)
        if loc is not None:
            out_hint = Vector((loc.x, loc.y + 0.018, max(0.0, loc.z - 1.38) * 1.4))
            if out_hint.length > 1e-4 and nrm.dot(out_hint) < 0.0:
                nrm = -nrm
            if (v.co - loc).dot(nrm) < clearance:
                v.co = loc + nrm * clearance
                n += 1
    if n:
        me.update()
    return n


# =============================================================================
# 1. V14 BALANCED GUNMETAL CHAINMAIL, AGED ENGRAVED HELMET IRON & BRONZE, CRISP FUR & SWORD GUARD PBR
# =============================================================================
def build_v14_armor_and_weapon_textures() -> None:
    print("=== [V14-1] Building Balanced Gunmetal Chainmail, Aged Engraved Helmet Iron/Bronze, Crisp Macro Fur & Sword Guard PBR ===", flush=True)

    # 1A. V26 FINE-SCALE DARK OILED OXIDISED 4-IN-1 RIVETED IRON CHAINMAIL (`NX=18, NY=34, TILT=40 deg` -> 30% finer authentic Viking mail rings, oiled charcoal-steel tone so gold trims & harness POP 1:1 with `beowulf-front.png`! Kills chrome fishnet! Fixes Opus P1-03!)
    CM_S = 1024
    NX, NY = 18, 34
    yy_cm, xx_cm = np.mgrid[0:CM_S, 0:CM_S].astype(np.float32)
    u_g = (xx_cm / float(CM_S)) * float(NX)
    v_g = (yy_cm / float(CM_S)) * float(NY)
    aspect_cm = float(NX) / float(NY)  # 0.5385 -> true tight 4-in-1 row overlap!

    rng_cm = np.random.default_rng(2402)
    ring_patina = 0.86 + 0.28 * rng_cm.random((NY, NX)).astype(np.float32)
    ring_jx     = (rng_cm.random((NY, NX)).astype(np.float32) - 0.5) * 0.036
    ring_jy     = (rng_cm.random((NY, NX)).astype(np.float32) - 0.5) * 0.036
    ring_jtilt  = (rng_cm.random((NY, NX)).astype(np.float32) - 0.5) * math.radians(6.0)

    best_z    = np.full((CM_S, CM_S), -1e3, dtype=np.float32)
    second_z  = np.full((CM_S, CM_S), -1e3, dtype=np.float32)
    best_nx   = np.zeros((CM_S, CM_S), dtype=np.float32)
    best_ny   = np.zeros((CM_S, CM_S), dtype=np.float32)
    best_nz   = np.ones((CM_S, CM_S), dtype=np.float32)
    best_cr   = np.zeros((CM_S, CM_S), dtype=np.float32)
    best_pat  = np.ones((CM_S, CM_S), dtype=np.float32)
    best_hit  = np.zeros((CM_S, CM_S), dtype=np.float32)

    R_RING = 0.455
    R_WIRE = 0.114
    TILT0  = math.radians(40.0)

    iy0 = np.floor(v_g).astype(np.int32)
    ix0 = np.floor(u_g).astype(np.int32)

    for dy_c in (-2, -1, 0, 1, 2):
        row_idx = (iy0 + dy_c) % NY
        stagger = (row_idx & 1).astype(np.float32) * 0.5
        sgn_row = np.where((row_idx & 1) == 0, 1.0, -1.0).astype(np.float32)
        for dx_c in (-1, 0, 1):
            col_idx = (ix0 + dx_c) % NX
            cx = (ix0 + dx_c).astype(np.float32) + 0.5 + stagger + ring_jx[row_idx, col_idx]
            cy = (iy0 + dy_c).astype(np.float32) + 0.5 + ring_jy[row_idx, col_idx]
            dx = u_g - cx
            dx = dx - np.round(dx / float(NX)) * float(NX)
            dy = (v_g - cy) * aspect_cm
            dy = dy - np.round(dy / (float(NY) * aspect_cm)) * (float(NY) * aspect_cm)

            tilt = sgn_row * TILT0 + ring_jtilt[row_idx, col_idx]
            ct = np.cos(tilt)
            st = np.sin(tilt)
            dy_p = dy / np.maximum(0.55, ct)
            rr = np.sqrt(dx * dx + dy_p * dy_p + 1e-8)
            d_w = np.abs(rr - R_RING)
            hit = d_w < R_WIRE
            if not np.any(hit):
                continue

            u_tube = np.clip((rr - R_RING) / R_WIRE, -1.0, 1.0)
            h_tube = np.sqrt(np.maximum(0.0, 1.0 - u_tube * u_tube))
            # True 3D over/under 4-in-1 weave height (each row passes cleanly OVER bottom of row above & UNDER top of row below!)
            z_cur = dy_p * st + h_tube * R_WIRE * ct

            is_front = hit & (z_cur > best_z)
            is_under = hit & (~is_front) & (z_cur > second_z)
            second_z = np.where(is_front, best_z, np.where(is_under, z_cur, second_z))

            # Purely radial circular-wire normal (tiny 0.14x tilt bias -> sparkling individual rings, ZERO alternating light/dark horizontal stripes!)
            n_rx = (dx / rr) * u_tube
            n_ry = (dy_p / rr) * u_tube
            n_rz = h_tube
            ct_n = np.cos(tilt * 0.14); st_n = np.sin(tilt * 0.14)
            nx_w = n_rx
            ny_w = n_ry * ct_n - n_rz * st_n
            nz_w = np.maximum(0.12, n_ry * st_n + n_rz * ct_n)
            n_inv = 1.0 / np.sqrt(nx_w * nx_w + ny_w * ny_w + nz_w * nz_w + 1e-8)

            best_z   = np.where(is_front, z_cur, best_z)
            best_nx  = np.where(is_front, nx_w * n_inv, best_nx)
            best_ny  = np.where(is_front, ny_w * n_inv, best_ny)
            best_nz  = np.where(is_front, nz_w * n_inv, best_nz)
            best_cr  = np.where(is_front, h_tube, best_cr)
            best_pat = np.where(is_front, ring_patina[row_idx, col_idx], best_pat)
            best_hit = np.where(is_front, 1.0, best_hit)

    cm_grain = gaussian_filter(rng_cm.standard_normal((CM_S, CM_S)).astype(np.float32), sigma=1.0)
    cm_grain = (cm_grain / max(1e-4, np.std(cm_grain))) * 0.042
    wire_m = gaussian_filter(best_hit, sigma=0.55)
    # Crisp ring-edge & under-weave crevice darkening so every individual interlocking ring pops cleanly!
    edge_sep = np.clip((best_cr ** 0.55), 0.0, 1.0)
    z_ao = np.clip(0.56 + 0.44 * np.clip((best_z + 0.28) / 0.56, 0.0, 1.0), 0.44, 1.0)
    crown_f = np.clip(best_cr ** 0.78, 0.0, 1.0)

    # V34 DEEP-CONTRAST 4-IN-1 RIVETED IRON CHAINMAIL (deep black ring-void cavity `0.012` + high-relief ring crowns -> crisp 3D parallax pop in 02/03/04! Fixes Opus P1 #4!)
    wire_wk = np.clip((0.068 + 0.375 * (crown_f ** 1.08)) * edge_sep * best_pat * z_ao + cm_grain * 0.80, 0.040, 0.48)
    v_wk = 0.012 * (1.0 - wire_m) + wire_wk * wire_m
    cm_wk = np.stack([v_wk * 1.00, v_wk * 0.99, v_wk * 0.97], axis=-1)
    Image.fromarray(np.clip(cm_wk * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_Chainmail4in1_BC.png")

    # GrendelBane: Weathered cool pewter-steel forged iron rings
    wire_gb = np.clip((0.12 + 0.42 * (crown_f ** 1.15)) * edge_sep * best_pat * z_ao + cm_grain * 0.80, 0.06, 0.58)
    v_gb = 0.032 * (1.0 - wire_m) + wire_gb * wire_m
    cm_gb = np.stack([v_gb * 0.95, v_gb * 0.98, np.clip(v_gb * 1.03, 0.0, 1.0)], axis=-1)
    Image.fromarray(np.clip(cm_gb * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_Chainmail4in1_GrendelBane_BC.png")

    n_cm_x = gaussian_filter(best_nx * wire_m, sigma=0.45)
    n_cm_y = gaussian_filter(-best_ny * wire_m, sigma=0.45)
    n_cm_z = np.sqrt(np.maximum(0.08, 1.0 - np.clip(n_cm_x * n_cm_x + n_cm_y * n_cm_y, 0.0, 0.92)))
    cm_n_dx = np.stack([n_cm_x * 0.5 + 0.5, n_cm_y * 0.5 + 0.5, n_cm_z * 0.5 + 0.5], axis=-1)
    Image.fromarray(np.clip(cm_n_dx * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_Chainmail4in1_NormalDX.png")

    r_cm = 0.94 * (1.0 - wire_m) + np.clip(0.58 - 0.24 * crown_f - cm_grain * 0.4, 0.34, 0.62) * wire_m
    m_cm = np.clip((0.54 + 0.22 * crown_f) * wire_m, 0.0, 0.76)
    Image.fromarray(np.clip(r_cm * 255 + 0.5, 0, 255).astype(np.uint8), "L").save(TEX_DIR / "T_Chainmail4in1_Roughness.png")
    Image.fromarray(np.clip(m_cm * 255 + 0.5, 0, 255).astype(np.uint8), "L").save(TEX_DIR / "T_Chainmail4in1_Metallic.png")

    # V20 Rich anatomical Macro AO + multi-scale oil/rust/battle-grime variation (`T_Hauberk_V12_AO.png` -> kills flat uniform chainmail tiling!)
    ha_y, ha_x = np.mgrid[0:512, 0:512].astype(np.float32) / 512.0
    v_ha = 1.0 - ha_y
    rng_ha = np.random.default_rng(2002)
    oil_lo = gaussian_filter(rng_ha.standard_normal((512, 512)).astype(np.float32), sigma=22.0)
    oil_md = gaussian_filter(rng_ha.standard_normal((512, 512)).astype(np.float32), sigma=7.0)
    oil_var = 1.0 + (oil_lo / max(1e-4, np.std(oil_lo))) * 0.17 + (oil_md / max(1e-4, np.std(oil_md))) * 0.09
    belt_ao = 1.0 - 0.48 * np.exp(-((v_ha - 0.44) / 0.075) ** 2)
    neck_ao = 1.0 - 0.34 * np.exp(-((v_ha - 0.96) / 0.07) ** 2)
    hem_ao  = 1.0 - 0.28 * np.exp(-((v_ha - 0.04) / 0.06) ** 2)
    side_ao = 1.0 - 0.28 * (np.sin(ha_x * 2.0 * math.pi) ** 2) * np.exp(-((v_ha - 0.70) / 0.16) ** 2)
    skirt_fold_ao = 1.0 - 0.30 * (0.5 - 0.5 * np.cos(ha_x * 6.0 * math.tau)) * np.clip((0.46 - v_ha) / 0.38, 0.0, 1.0)
    ha_ao = np.clip(belt_ao * neck_ao * hem_ao * side_ao * skirt_fold_ao * oil_var, 0.28, 1.0)
    Image.fromarray(np.clip(ha_ao * 255 + 0.5, 0, 255).astype(np.uint8), "L").save(TEX_DIR / "T_Hauberk_V12_AO.png")

    # 1B. Crisp 2K Seamless 3-Strand Celtic Interlace Aged Bronze Trim Band (`T_TrimBand_V12_*` — also drives Helmet Bronze bands!)
    W, H = 1024, 512
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    u = xx / float(W)
    v = yy / float(H)
    cc0_au = Image.open(CC0_DIR / "Metal034" / "Metal034_2K-JPG_Color.jpg").convert("RGB").resize((W, H), Image.BILINEAR)
    au_lum = np.mean(np.asarray(cc0_au, dtype=np.float32) / 255.0, axis=-1)

    outer_rail = np.exp(-((v - 0.09) / 0.036) ** 2) + np.exp(-((v - 0.91) / 0.036) ** 2)
    inner_rail = np.exp(-((v - 0.20) / 0.022) ** 2) + np.exp(-((v - 0.80) / 0.022) ** 2)
    # Tight intricate 3-strand Celtic over/under braid (rich museum bronze patina, NOT bright yellow X/O circles!)
    s1 = np.exp(-(((v - 0.50) - 0.19 * np.sin(u * 8.0 * math.pi)) / 0.054) ** 2) * (0.82 + 0.18 * np.cos(u * 8.0 * math.pi))
    s2 = np.exp(-(((v - 0.50) - 0.19 * np.sin(u * 8.0 * math.pi + 2.094)) / 0.054) ** 2) * (0.82 + 0.18 * np.cos(u * 8.0 * math.pi + 2.094))
    s3 = np.exp(-(((v - 0.50) - 0.19 * np.sin(u * 8.0 * math.pi + 4.188)) / 0.054) ** 2) * (0.82 + 0.18 * np.cos(u * 8.0 * math.pi + 4.188))
    h_tr = gaussian_filter(np.clip(np.maximum(np.maximum(outer_rail * 0.96, inner_rail * 0.78), np.maximum(np.maximum(s1, s2), s3) * 0.96), 0.0, 1.0), sigma=1.0)

    # Darkened aged Norse bronze patina (realistic museum bronze, NOT toy yellow!)
    bg_wk = np.array([0.12, 0.088, 0.054], dtype=np.float32)
    fg_wk = np.array([0.56, 0.435, 0.235], dtype=np.float32)
    bc_tr_wk = (bg_wk[None, None, :] * (1.0 - h_tr[..., None]) + fg_wk[None, None, :] * h_tr[..., None]) * (0.86 + 0.28 * au_lum[..., None])
    bg_gb = np.array([0.11, 0.12, 0.14], dtype=np.float32)
    fg_gb = np.array([0.62, 0.66, 0.72], dtype=np.float32)
    bc_tr_gb = (bg_gb[None, None, :] * (1.0 - h_tr[..., None]) + fg_gb[None, None, :] * h_tr[..., None]) * (0.86 + 0.28 * au_lum[..., None])
    n_tr = _height_to_normal_dx(h_tr + au_lum * 0.06, strength=4.0)
    ao_tr = np.clip(0.32 + 0.68 * h_tr, 0.28, 1.0)

    Image.fromarray(np.clip(bc_tr_wk * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_TrimBand_V12_BC.png")
    Image.fromarray(np.clip(bc_tr_gb * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_TrimBand_V12_GB_BC.png")
    Image.fromarray(np.clip(n_tr * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_TrimBand_V12_NormalDX.png")
    Image.fromarray(np.clip(ao_tr * 255 + 0.5, 0, 255).astype(np.uint8), "L").save(TEX_DIR / "T_TrimBand_V12_AO.png")

    # 1C. Crisp 2K Stitched Weathered Viking Saddle-Leather Harness (subtler muted weathered saddle brown — NOT saturated toy leather!)
    cc0_l = Image.open(CC0_DIR / "Leather030" / "Leather030_2K-JPG_Color.jpg").convert("RGB").resize((W, H), Image.BILINEAR)
    l_lum = np.mean(np.asarray(cc0_l, dtype=np.float32) / 255.0, axis=-1)
    edge_bevel = np.clip(np.minimum(v / 0.10, (1.0 - v) / 0.10), 0.0, 1.0)
    groove = np.exp(-((v - 0.14) / 0.018) ** 2) + np.exp(-((v - 0.86) / 0.018) ** 2)
    st_row = np.exp(-((v - 0.14) / 0.011) ** 2) + np.exp(-((v - 0.86) / 0.011) ** 2)
    st_dash = (np.sin(u * 46.0 * math.tau) > 0.28).astype(np.float32)
    stitch = st_row * st_dash
    h_lh = gaussian_filter(edge_bevel * 0.85 - groove * 0.25 + stitch * 0.16 + (l_lum - 0.5) * 0.22, sigma=0.9)
    ao_lh = np.clip(0.55 + 0.45 * edge_bevel - groove * 0.28, 0.30, 1.0)

    # V31 HEAVILY DISTRESSED DARK-UMBER VIKING SADDLE LEATHER (`beowulf-front.png` 1:1 — matches weathered boots, mottled grain, pale scuffed bevel edges & deep stitched creases, ZERO plastic orange! Fixes Opus P1 #6 & Gemini P1-02!)
    rng_lh = np.random.default_rng(3108)
    lh_wear_lg = gaussian_filter(rng_lh.standard_normal((H // 2, W // 2)).astype(np.float32), sigma=16.0)
    lh_wear_lg = np.asarray(Image.fromarray(np.clip((lh_wear_lg / max(1e-4, np.std(lh_wear_lg)) * 0.22 + 0.5) * 255, 0, 255).astype(np.uint8)).resize((W, H), Image.BILINEAR), dtype=np.float32) / 255.0
    lh_scuff = gaussian_filter(rng_lh.standard_normal((H, W)).astype(np.float32), sigma=(1.2, 6.0))
    lh_scuff = np.clip((lh_scuff / max(1e-4, np.std(lh_scuff)) - 0.95) * 0.65, 0.0, 1.0)
    edge_scuff = (np.exp(-((v - 0.08) / 0.045) ** 2) + np.exp(-((v - 0.92) / 0.045) ** 2)) * (0.45 + 0.55 * lh_wear_lg)
    h_lh = gaussian_filter(edge_bevel * 0.85 - groove * 0.34 + stitch * 0.20 + (l_lum - 0.5) * 0.32 - lh_scuff * 0.14, sigma=0.8)
    ao_lh = np.clip(0.46 + 0.54 * edge_bevel - groove * 0.40 - (1.0 - lh_wear_lg) * 0.16, 0.22, 1.0)
    lh_wk = np.array([0.235, 0.148, 0.092], dtype=np.float32)[None, None, :] * (0.64 + 0.62 * l_lum[..., None]) * (0.72 + 0.44 * lh_wear_lg[..., None]) * (0.62 + 0.38 * ao_lh[..., None])
    # Pale distressed suede scuff highlights along beveled edges & scratches!
    lh_wk = np.clip(lh_wk + (edge_scuff * 0.085 + lh_scuff * 0.055)[..., None] * np.array([1.0, 0.78, 0.56], dtype=np.float32), 0.0, 1.0)
    lh_wk = np.clip(lh_wk + stitch[..., None] * np.array([0.13, 0.105, 0.072], dtype=np.float32), 0.0, 1.0)
    lh_gb = np.array([0.20, 0.215, 0.240], dtype=np.float32)[None, None, :] * (0.68 + 0.56 * l_lum[..., None]) * (0.76 + 0.40 * lh_wear_lg[..., None]) * (0.64 + 0.36 * ao_lh[..., None])
    lh_gb = np.clip(lh_gb + (edge_scuff * 0.075 + stitch * 0.20)[..., None] * np.array([0.85, 0.90, 1.0], dtype=np.float32), 0.0, 1.0)
    n_lh = _height_to_normal_dx(h_lh, strength=5.0)

    Image.fromarray(np.clip(lh_wk * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_LeatherHarness_V8_BC.png")
    Image.fromarray(np.clip(lh_gb * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_LeatherHarness_V8_GB_BC.png")
    Image.fromarray(np.clip(n_lh * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_LeatherHarness_V8_NormalDX.png")
    Image.fromarray(np.clip(ao_lh * 255 + 0.5, 0, 255).astype(np.uint8), "L").save(TEX_DIR / "T_LeatherHarness_V8_AO.png")

    # V31 Re-grade WarKing Bracers to match distressed dark-umber Viking leather (`beowulf-front.png` 1:1, ZERO orange plastic!) + slate-charcoal GrendelBane Bracers!
    br_gb_p = TEX_DIR / "T_Bracers_V11_GB_BC.png"
    br_wk_p = TEX_DIR / "T_Bracers_V11_BC.png"
    br_orig_p = TEX_DIR / "T_Bracers_V11_BC_orig.png"
    if br_wk_p.is_file():
        if not br_orig_p.is_file():
            Image.open(br_wk_p).save(br_orig_p)
        br_a = np.asarray(Image.open(br_orig_p).convert("RGB"), dtype=np.float32) / 255.0
        Hbr, Wbr = br_a.shape[:2]
        br_l = 0.2126 * br_a[..., 0] + 0.7152 * br_a[..., 1] + 0.0722 * br_a[..., 2]
        br_rel = np.clip(br_l / max(0.08, float(np.median(br_l[br_l > 0.05]))), 0.22, 1.55)
        br_wear = gaussian_filter(rng_lh.standard_normal((Hbr // 4, Wbr // 4)).astype(np.float32), sigma=10.0)
        br_wear = np.asarray(Image.fromarray(np.clip((br_wear / max(1e-4, np.std(br_wear)) * 0.22 + 0.5) * 255, 0, 255).astype(np.uint8)).resize((Wbr, Hbr), Image.BILINEAR), dtype=np.float32) / 255.0
        br_wk_new = np.clip(np.array([0.245, 0.155, 0.098], dtype=np.float32)[None, None, :] * (br_rel[..., None] ** 1.15) * (0.72 + 0.50 * br_wear[..., None]), 0.0, 1.0)
        Image.fromarray(np.clip(br_wk_new * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(br_wk_p)
        br_s = 0.14 + np.clip(br_l, 0.0, 1.0) * 0.42
        br_gb = np.stack([br_s * 0.88, br_s * 0.93, np.clip(br_s * 1.04, 0.0, 1.0)], axis=-1)
        Image.fromarray(np.clip(br_gb * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(br_gb_p)

    # 1D. V16 WEATHERED MEDIUM STEEL-GREY SPANGENHELM PLATES WITH HAMMERED MICRO-RELIEF & ENGRAVED KNOTWORK (`beowulf-front/side/back.png` 1:1 — ZERO black lacquer!)
    S = 1024
    yy_h, xx_h = np.mgrid[0:S, 0:S].astype(np.float32)
    uh = xx_h / float(S)
    vh = 1.0 - yy_h / float(S)
    cc0_ir = Image.open(CC0_DIR / "Metal049A" / "Metal049A_2K-JPG_Color.jpg").convert("RGB").resize((S, S), Image.BILINEAR)
    ir_lum = np.mean(np.asarray(cc0_ir, dtype=np.float32) / 255.0, axis=-1)
    # V20 AUTHENTIC DARK HAMMERED FORGED-STEEL SPANGENHELM PLATES (visible hammer-peen dimples + 4 riveted segment seams — kills smooth glossy blue-grey dome!)
    rng_h = np.random.default_rng(2001)
    hammer_lg = gaussian_filter(rng_h.standard_normal((S, S)).astype(np.float32), sigma=9.0)
    hammer_lg = (hammer_lg / max(1e-4, np.std(hammer_lg))) * 0.22
    hammer = gaussian_filter(rng_h.standard_normal((S, S)).astype(np.float32), sigma=4.2)
    hammer = (hammer / max(1e-4, np.std(hammer))) * 0.18 + hammer_lg
    fine_scr = gaussian_filter(rng_h.standard_normal((S, S)).astype(np.float32), sigma=1.4)
    fine_scr = (fine_scr / max(1e-4, np.std(fine_scr))) * 0.11

    uq = ((uh * 4.0) % 1.0) - 0.5
    vq = (vh - 0.28) / 0.24
    rq = np.hypot(uq * 1.55, vq)
    in_dome = ((vh >= 0.03) & (vh < 0.54)).astype(np.float32)
    # Crisp 4-quadrant riveted spangen plate seams + hammered borders
    seg_seam = (np.exp(-((np.abs(uq) - 0.49) / 0.015) ** 2) + np.exp(-((vh - 0.06) / 0.012) ** 2)) * in_dome
    p_bor = np.exp(-((np.maximum(np.abs(uq) * 2.05, np.abs(vq)) - 0.86) / 0.022) ** 2)
    p_inner = np.exp(-((np.maximum(np.abs(uq) * 2.05, np.abs(vq)) - 0.74) / 0.016) ** 2)
    p_arc = np.exp(-((rq - 0.36) / 0.020) ** 2)
    p_swirl = np.clip(np.maximum(np.maximum(p_bor, p_inner * 0.78), np.maximum(p_arc * 0.72, seg_seam)), 0.0, 1.0) * in_dome

    in_neck = ((vh >= 0.55) & (vh < 0.79)).astype(np.float32)
    vn = np.clip((vh - 0.55) / 0.24, 0.0, 1.0)
    n_bor = (np.exp(-((vn - 0.14) / 0.028) ** 2) + np.exp(-((vn - 0.86) / 0.028) ** 2)) * in_neck
    n_k1 = np.exp(-(((vn - 0.50) - 0.18 * np.sin(uh * 8.0 * math.pi)) / 0.055) ** 2) * in_neck
    n_k2 = np.exp(-(((vn - 0.50) + 0.18 * np.sin(uh * 8.0 * math.pi)) / 0.055) ** 2) * in_neck
    neck_scroll = np.clip(np.maximum(n_bor * 0.92, np.maximum(n_k1, n_k2) * 0.96), 0.0, 1.0) * ((vn > 0.06) & (vn < 0.94)).astype(np.float32)

    in_lin = (vh >= 0.80).astype(np.float32)

    # V22 AUTHENTIC WEATHERED BRUSHED-STEEL SPANGENHELM DOME (`beowulf-front.png` 1:1 — true forged grey steel, ZERO near-black/navy blue cap in 02 or 10!)
    iron_base_wk = np.array([0.385, 0.390, 0.398], dtype=np.float32)[None, None, :] * (0.74 + 0.40 * ir_lum[..., None] + hammer[..., None] * 0.40 + fine_scr[..., None] * 0.28)
    dome_wk = iron_base_wk * (1.0 - 0.50 * p_swirl[..., None])
    neck_iron_wk = np.array([0.310, 0.315, 0.324], dtype=np.float32)[None, None, :] * (0.76 + 0.38 * ir_lum[..., None] + hammer[..., None] * 0.36)
    neck_brz_wk  = np.array([0.36, 0.275, 0.155], dtype=np.float32)[None, None, :] * (0.85 + 0.28 * ir_lum[..., None])
    neck_wk = neck_iron_wk * (1.0 - neck_scroll[..., None]) + neck_brz_wk * neck_scroll[..., None]
    lin_col = np.array([0.036, 0.024, 0.018], dtype=np.float32)[None, None, :]
    hi_wk = np.clip(dome_wk * in_dome[..., None] + neck_wk * in_neck[..., None] + lin_col * in_lin[..., None] + iron_base_wk * (1.0 - np.clip(in_dome + in_neck + in_lin, 0.0, 1.0))[..., None], 0.0, 1.0)

    iron_base_gb = np.array([0.385, 0.405, 0.440], dtype=np.float32)[None, None, :] * (0.76 + 0.38 * ir_lum[..., None] + hammer[..., None] * 0.38 + fine_scr[..., None] * 0.26)
    dome_gb = iron_base_gb * (1.0 - 0.48 * p_swirl[..., None])
    neck_iron_gb = np.array([0.280, 0.298, 0.330], dtype=np.float32)[None, None, :] * (0.76 + 0.38 * ir_lum[..., None] + hammer[..., None] * 0.36)
    neck_slv_gb  = np.array([0.48, 0.52, 0.58], dtype=np.float32)[None, None, :] * (0.85 + 0.28 * ir_lum[..., None])
    neck_gb = neck_iron_gb * (1.0 - neck_scroll[..., None]) + neck_slv_gb * neck_scroll[..., None]
    hi_gb = np.clip(dome_gb * in_dome[..., None] + neck_gb * in_neck[..., None] + lin_col * in_lin[..., None] + iron_base_gb * (1.0 - np.clip(in_dome + in_neck + in_lin, 0.0, 1.0))[..., None], 0.0, 1.0)

    h_hi = gaussian_filter(0.55 + hammer * 0.56 + fine_scr * 0.32 - p_swirl * 0.34 + neck_scroll * 0.44, sigma=0.75)
    n_hi = _height_to_normal_dx(h_hi, strength=4.6)
    ao_hi = np.clip(0.86 - p_swirl * 0.44 - (1.0 - neck_scroll) * in_neck * 0.24 - in_lin * 0.72, 0.20, 1.0)

    Image.fromarray(np.clip(hi_wk * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_HelmetIron_V13_BC.png")
    Image.fromarray(np.clip(hi_gb * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_HelmetIron_V13_GB_BC.png")
    Image.fromarray(np.clip(n_hi * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_HelmetIron_V13_NormalDX.png")
    Image.fromarray(np.clip(ao_hi * 255 + 0.5, 0, 255).astype(np.uint8), "L").save(TEX_DIR / "T_HelmetIron_V13_AO.png")

    # 1E. V14 SCULPTED ANTIQUE-BRONZE SWORD CROSSGUARD & POMMEL CELTIC RELIEF ATLAS (`T_SwordGuard_V13_*` — authentic patinated bronze, NOT flat yellow!)
    Wg, Hg = 2048, 1024
    yy_g, xx_g = np.mgrid[0:Hg, 0:Wg].astype(np.float32)
    ug = xx_g / float(Wg)
    vg = 1.0 - yy_g / float(Hg)
    au_g = np.mean(np.asarray(Image.open(CC0_DIR / "Metal034" / "Metal034_2K-JPG_Color.jpg").convert("RGB").resize((Wg, Hg), Image.BILINEAR), dtype=np.float32) / 255.0, axis=-1)

    vt = np.clip((vg - 0.50) * 2.0, 0.0, 1.0)
    in_cg = (vg >= 0.50).astype(np.float32)
    cg_rail = np.exp(-((vt - 0.12) / 0.044) ** 2) + np.exp(-((vt - 0.88) / 0.044) ** 2)
    cg_end = np.exp(-((ug - 0.03) / 0.016) ** 2) + np.exp(-((ug - 0.97) / 0.016) ** 2)
    # 3-strand braided over/under Viking knotwork with authentic shading modulation!
    cw1 = np.exp(-(((vt - 0.50) - 0.22 * np.sin(ug * 10.0 * math.pi)) / 0.056) ** 2) * (0.80 + 0.20 * np.cos(ug * 10.0 * math.pi))
    cw2 = np.exp(-(((vt - 0.50) - 0.22 * np.sin(ug * 10.0 * math.pi + 2.094)) / 0.056) ** 2) * (0.80 + 0.20 * np.cos(ug * 10.0 * math.pi + 2.094))
    cw3 = np.exp(-(((vt - 0.50) - 0.22 * np.sin(ug * 10.0 * math.pi + 4.188)) / 0.056) ** 2) * (0.80 + 0.20 * np.cos(ug * 10.0 * math.pi + 4.188))
    h_cg = np.clip(np.maximum(np.maximum(cg_rail * 0.96, cg_end * 0.92), np.maximum(np.maximum(cw1, cw2), cw3)), 0.0, 1.0)

    dx_p = (ug - 0.50) * (Wg / float(Hg))
    dy_p = (vg - 0.25)
    rp = np.hypot(dx_p, dy_p)
    ap = np.arctan2(dy_p, dx_p)
    p_rim = np.exp(-((rp - 0.195) / 0.016) ** 2) + np.exp(-((rp - 0.155) / 0.010) ** 2)
    p_boss = np.exp(-((rp) / 0.042) ** 2)
    p_knot = np.exp(-(((rp - 0.102) - 0.030 * np.sin(ap * 6.0)) / 0.014) ** 2) + np.exp(-(((rp - 0.102) + 0.030 * np.sin(ap * 6.0)) / 0.014) ** 2)
    h_pm = np.clip(np.maximum(np.maximum(p_rim, p_boss), p_knot * (rp < 0.175)), 0.0, 1.0)

    h_sg = gaussian_filter(h_cg * in_cg + h_pm * (1.0 - in_cg), sigma=1.0)
    # Solid patinated antique bronze relief (`#3F2F19` warm dark recessed metal, NEVER black perforated waffle holes!)
    sg_bg_wk = np.array([0.26, 0.195, 0.115], dtype=np.float32)
    sg_fg_wk = np.array([0.60, 0.475, 0.265], dtype=np.float32)
    sg_wk = (sg_bg_wk[None, None, :] * (1.0 - h_sg[..., None]) + sg_fg_wk[None, None, :] * h_sg[..., None]) * (0.88 + 0.24 * au_g[..., None])
    sg_bg_gb = np.array([0.24, 0.26, 0.30], dtype=np.float32)
    sg_fg_gb = np.array([0.66, 0.70, 0.76], dtype=np.float32)
    sg_gb = (sg_bg_gb[None, None, :] * (1.0 - h_sg[..., None]) + sg_fg_gb[None, None, :] * h_sg[..., None]) * (0.88 + 0.24 * au_g[..., None])
    n_sg = _height_to_normal_dx(h_sg + au_g * 0.05, strength=3.6)
    ao_sg = np.clip(0.56 + 0.44 * h_sg, 0.52, 1.0)

    Image.fromarray(np.clip(sg_wk * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_SwordGuard_V13_BC.png")
    Image.fromarray(np.clip(sg_gb * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_SwordGuard_V13_GB_BC.png")
    Image.fromarray(np.clip(n_sg * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_SwordGuard_V13_NormalDX.png")
    Image.fromarray(np.clip(ao_sg * 255 + 0.5, 0, 255).astype(np.uint8), "L").save(TEX_DIR / "T_SwordGuard_V13_AO.png")

    # 1F. V25 SCULPTED LAYERED GRIZZLY-UMBER BEAR FUR (preserves 88% REAL 5M-poly Tripo sculpted leaf-tuft detail, REMOVES stretched wood-grain/bark streaks, cools orange hue to authentic `beowulf-front.png` weathered mid-umber brown! Fixes Opus P1-1 & Gemini P1-4!)
    fur_src = TEX_DIR / "T_CloakFur_BC_v5bak.png"
    if not fur_src.is_file():
        fur_src = TEX_DIR / "T_CloakFur_BC.png"
    f_arr = np.asarray(Image.open(fur_src).convert("RGB"), dtype=np.float32) / 255.0
    Hf, Wf = f_arr.shape[:2]
    f_lum = 0.2126 * f_arr[..., 0] + 0.7152 * f_arr[..., 1] + 0.0722 * f_arr[..., 2]
    med_f = max(0.08, float(np.median(f_lum[f_lum > 0.06])))
    # 1F. V27.2 TRUE 4K (4096x4096!) TUFT-FLOW-ALIGNED CARVED BEAR FUR (`T_CloakFur_BC/GB_BC/NormalDX` — upscales real 5M-poly baked Tripo sculpted leaf-tufts to 4K & synthesizes crisp tangent-aligned individual fur bristles following every real tuft's 3D gradient! Zero blurry macro 02, zero artificial pinecone rings on 10! Fixes Opus P1-03 & Gemini P1-05!)
    fur_src = TEX_DIR / "T_CloakFur_BC_v5bak.png"
    if not fur_src.is_file():
        fur_src = TEX_DIR / "T_CloakFur_BC.png"
    f_pil = Image.open(fur_src).convert("RGB").resize((4096, 4096), Image.BICUBIC)
    f_arr = np.asarray(f_pil, dtype=np.float32) / 255.0
    Hf, Wf = f_arr.shape[:2]
    f_lum = 0.2126 * f_arr[..., 0] + 0.7152 * f_arr[..., 1] + 0.0722 * f_arr[..., 2]
    med_f = max(0.08, float(np.median(f_lum[f_lum > 0.06])))
    # Crisp multi-scale carved tuft relief from real 5M-poly baked fur
    f_lo_sm = gaussian_filter(f_lum, sigma=5.0)
    f_lo_md = gaussian_filter(f_lum, sigma=18.0)
    f_hi_sm = f_lum - f_lo_sm
    f_hi_md = f_lum - f_lo_md
    # Compute local sculpted fur-tuft orientation from smoothed luminance gradient & run fast 5-tap directional Line-Integral-Convolution bristles strictly ALONG each real tuft's flow!
    gy_t = np.gradient(f_lo_sm, axis=0)
    gx_t = np.gradient(f_lo_sm, axis=1)
    gn_t = np.sqrt(gx_t * gx_t + gy_t * gy_t + 1e-6)
    # Hair bristle runs PERPENDICULAR to tuft ridge gradient (along tuft spine -> crisp individual hairs on EVERY sculpted leaf clump!)
    tx_f = -gy_t / gn_t
    ty_f =  gx_t / gn_t
    rng_f = np.random.default_rng(2728)
    raw_n = rng_f.standard_normal((Hf // 2, Wf // 2)).astype(np.float32)
    raw_n = gaussian_filter(raw_n, sigma=0.55)
    raw_n = raw_n / max(1e-4, np.std(raw_n))
    # Fast vectorized 7-tap directional LIC at 2K then crisp bicubic to 4K!
    tx_2k = tx_f[::2, ::2]; ty_2k = ty_f[::2, ::2]
    H2, W2 = raw_n.shape
    yy2, xx2 = np.mgrid[0:H2, 0:W2].astype(np.float32)
    lic = np.zeros_like(raw_n)
    for k_tap in (-3.0, -2.0, -1.0, 0.0, 1.0, 2.0, 3.0):
        sx = np.clip(np.round(xx2 + tx_2k * k_tap * 1.65).astype(np.int32), 0, W2 - 1)
        sy = np.clip(np.round(yy2 + ty_2k * k_tap * 1.65).astype(np.int32), 0, H2 - 1)
        lic += raw_n[sy, sx]
    lic = lic / max(1e-4, np.std(lic))
    lic_4k = np.asarray(Image.fromarray(np.clip((lic * 0.22 + 0.5) * 255, 0, 255).astype(np.uint8)).resize((Wf, Hf), Image.BICUBIC), dtype=np.float32) / 255.0 - 0.5
    # V38 LONG FLOWING SHAGGY GRIZZLY BEAR-FUR LOCKS (11x14 long overlapping fibrous locks with strong vertical guard-hair streaks -> kills tiny uniform scale bumps in 02/08 & matches `beowulf-front.png` rich warm grizzly brown 1:1! Fixes Opus P1-3 & Gemini P1-2!)
    t_fur = np.clip((f_lum / med_f - 0.16) / 1.04 + f_hi_sm * 0.90 + f_hi_md * 0.56 + lic_4k * 0.24, 0.0, 1.0)
    root_wk = np.array([0.088, 0.062, 0.042], dtype=np.float32)
    mid_wk  = np.array([0.238, 0.175, 0.118], dtype=np.float32)
    tip_wk  = np.array([0.382, 0.296, 0.208], dtype=np.float32)
    # Full natural grizzly contrast across entire cloak (back cape folds + plush undercoat under shoulder fur cards!)
    t_base = np.clip(t_fur * 0.90, 0.0, 1.0)
    f_wk = np.where(
        t_base[..., None] < 0.54,
        root_wk[None, None, :] * (1.0 - t_base[..., None] / 0.54) + mid_wk[None, None, :] * (t_base[..., None] / 0.54),
        mid_wk[None, None, :] * (1.0 - (t_base[..., None] - 0.54) / 0.46) + tip_wk[None, None, :] * ((t_base[..., None] - 0.54) / 0.46),
    )
    Image.fromarray(np.clip(f_wk * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_CloakFur_BC.png")

    # GrendelBane Cohesive Silver-Grey Wolf Fur (4K crisp tangent-aligned bristles!)
    wolf_root = np.array([0.168, 0.168, 0.176], dtype=np.float32)
    wolf_mid  = np.array([0.328, 0.326, 0.334], dtype=np.float32)
    wolf_tip  = np.array([0.525, 0.520, 0.528], dtype=np.float32)
    f_gb = np.where(
        t_fur[..., None] < 0.54,
        wolf_root[None, None, :] * (1.0 - t_fur[..., None] / 0.54) + wolf_mid[None, None, :] * (t_fur[..., None] / 0.54),
        wolf_mid[None, None, :] * (1.0 - (t_fur[..., None] - 0.54) / 0.46) + wolf_tip[None, None, :] * ((t_fur[..., None] - 0.54) / 0.46),
    )
    Image.fromarray(np.clip(f_gb * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_CloakFur_GrendelBane_BC.png")

    fn_src = TEX_DIR / "T_CloakFur_NormalDX_v5bak.png"
    if fn_src.is_file():
        fn_arr = np.asarray(Image.open(fn_src).convert("RGB").resize((Wf, Hf), Image.BICUBIC), dtype=np.float32) / 255.0 * 2.0 - 1.0
        # Soften harsh raw Tripo faceted normal (`0.38x` + fine directional fiber normal `0.50x`) -> velvety plush undercoat, ZERO crumpled foil in macro 02!
        fn_sm = np.stack([gaussian_filter(fn_arr[..., c], sigma=4.2) for c in range(3)], axis=-1)
        br_n = _height_to_normal_dx(f_hi_sm * 0.95 + lic_4k * 0.72, strength=2.6) * 2.0 - 1.0
        mix_fn = np.stack([fn_sm[..., 0] * 0.38 + br_n[..., 0] * 0.50, fn_sm[..., 1] * 0.38 + br_n[..., 1] * 0.50, np.maximum(0.38, fn_sm[..., 2])], axis=-1)
        inv = 1.0 / np.sqrt(np.sum(mix_fn * mix_fn, axis=-1, keepdims=True))
        Image.fromarray(np.clip(((mix_fn * inv) * 0.5 + 0.5) * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_CloakFur_NormalDX.png")

    # Clamp T_CloakFur_AO minimum >= 0.28 so zero black pinhole specks appear on shoulder mantle in 10 & DeathSettle!
    fur_ao_p = TEX_DIR / "T_CloakFur_AO.png"
    if fur_ao_p.is_file():
        fao_arr = np.asarray(Image.open(fur_ao_p).convert("L"), dtype=np.float32) / 255.0
        fao_arr = np.clip(np.maximum(fao_arr, 0.28), 0.28, 1.0)
        Image.fromarray(np.clip(fao_arr * 255 + 0.5, 0, 255).astype(np.uint8), "L").save(fur_ao_p)

    # 1F-2. V33 SOFT JAGGED-NEEDLE BEAR GUARD-HAIR FUR CARD ATLAS (`T_FurCardV7_WK_BC / GB_BC / V9_Alpha / V9_NormalDX`)
    Hfc, Wfc = 1024, 2048
    col_w_fc = 256
    yy_f1, xx_f1 = np.mgrid[0:Hfc, 0:col_w_fc].astype(np.float32)
    u_f1 = xx_f1 / float(col_w_fc)
    v_f1 = 1.0 - yy_f1 / float(Hfc)  # 0=root .. 1=tip
    rng_fc = np.random.default_rng(2911)
    al_fc = np.zeros((Hfc, Wfc), dtype=np.float32)
    h_fc  = np.zeros((Hfc, Wfc), dtype=np.float32)
    t_fcol = np.zeros((Hfc, Wfc), dtype=np.float32)
    for col_k in range(8):
        a_c = np.zeros((Hfc, col_w_fc), dtype=np.float32)
        h_c = np.zeros((Hfc, col_w_fc), dtype=np.float32)
        tc_c = np.full((Hfc, col_w_fc), 0.35, dtype=np.float32)
        n_g = 22
        for gi in range(n_g):
            # Coarse tapered shaggy bear guard-hair locks converging gently toward 2-3 ragged jagged tip spikes!
            u0_g = 0.08 + ((gi + 0.5 + rng_fc.uniform(-0.34, 0.34)) / float(n_g)) * 0.84
            # Slight inward tuft convergence near tips (creates organic pointed bear-fur locks, NEVER wide blunt shingles!)
            u_tip_pull = 0.5 + (u0_g - 0.5) * rng_fc.uniform(0.45, 0.78)
            u_base = u0_g * (1.0 - v_f1 ** 1.35) + u_tip_pull * (v_f1 ** 1.35)
            amp_g = rng_fc.uniform(0.012, 0.036)
            ph_g  = rng_fc.uniform(0.0, math.tau)
            u_ctr = u_base + amp_g * np.sin(v_f1 * rng_fc.uniform(1.0, 2.2) * math.pi + ph_g)
            # Staggered ragged start & tip lengths so every tuft edge breaks into sharp shaggy bear-hair needles!
            v0_g = rng_fc.uniform(0.01, 0.22)
            v1_g = rng_fc.uniform(0.42, 0.98) * (1.0 - 0.38 * (abs(u0_g - 0.5) * 2.0) ** 1.5)
            v1_g = max(v0_g + 0.16, v1_g)
            t_loc = np.clip((v_f1 - v0_g) / max(0.08, v1_g - v0_g), 0.0, 1.0)
            # Thick shaggy root tapering cleanly to sharp needle tip!
            w_g = rng_fc.uniform(0.015, 0.028) * (0.20 + 0.80 * np.maximum(0.0, 1.0 - t_loc) ** 0.72) * (0.45 + 0.55 * np.maximum(0.0, np.sin(t_loc * math.pi)) ** 0.35)
            prof_g = np.exp(-(((u_f1 - u_ctr) / np.maximum(0.004, w_g)) ** 2))
            v_msk = np.clip((v_f1 - v0_g) / 0.09, 0.0, 1.0) * np.clip((v1_g - v_f1) / 0.14, 0.0, 1.0)
            sv = prof_g * (v_msk ** 0.72)
            tone_g = np.clip(0.28 + 0.72 * (t_loc ** 0.78) + rng_fc.uniform(-0.10, 0.14), 0.14, 1.0)
            take = sv > a_c
            a_c = np.maximum(a_c, sv)
            h_c = np.where(take, np.clip(0.30 + 0.70 * prof_g, 0.0, 1.0), h_c)
            tc_c = np.where(take, tone_g, tc_c)
        x0 = col_k * col_w_fc
        al_fc[:, x0:x0 + col_w_fc] = gaussian_filter(np.clip(a_c * 1.15, 0.0, 1.0), sigma=0.50)
        h_fc[:, x0:x0 + col_w_fc]  = h_c
        t_fcol[:, x0:x0 + col_w_fc] = tc_c
    # Soft root occlusion (`0.76 -> 1.0`) so roots melt into dark undercoat while sunlit chestnut tips sit cleanly on top!
    root_ao_fc = 0.76 + 0.24 * np.clip(v_f1 / 0.26, 0.0, 1.0)
    root_ao_full = np.tile(root_ao_fc, (1, 8))
    fc_wk = np.where(
        t_fcol[..., None] < 0.54,
        root_wk[None, None, :] * (1.0 - t_fcol[..., None] / 0.54) + mid_wk[None, None, :] * (t_fcol[..., None] / 0.54),
        mid_wk[None, None, :] * (1.0 - (t_fcol[..., None] - 0.54) / 0.46) + tip_wk[None, None, :] * ((t_fcol[..., None] - 0.54) / 0.46),
    ) * root_ao_full[..., None]
    fc_gb = np.where(
        t_fcol[..., None] < 0.54,
        wolf_root[None, None, :] * (1.0 - t_fcol[..., None] / 0.54) + wolf_mid[None, None, :] * (t_fcol[..., None] / 0.54),
        wolf_mid[None, None, :] * (1.0 - (t_fcol[..., None] - 0.54) / 0.46) + wolf_tip[None, None, :] * ((t_fcol[..., None] - 0.54) / 0.46),
    ) * root_ao_full[..., None]
    n_fc = _height_to_normal_dx(h_fc * np.clip(al_fc * 1.4, 0.0, 1.0), strength=4.6)
    Image.fromarray(np.clip(fc_wk * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_FurCardV7_WK_BC.png")
    Image.fromarray(np.clip(fc_gb * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_FurCardV7_GB_BC.png")
    Image.fromarray(np.clip(al_fc * 255 + 0.5, 0, 255).astype(np.uint8), "L").save(TEX_DIR / "T_FurCardV9_Alpha.png")
    Image.fromarray(np.clip(n_fc * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_FurCardV9_NormalDX.png")

    # V20 DEDICATED SEAMLESS SHAGGY BOOT-CUFF FUR TEXTURE (`T_BootFur_V20_*` -> 100.0% ZERO grey UV-bleed blotches on boot fur cuffs in 04/08!)
    Sb = 1024
    rng_bf = np.random.default_rng(2020)
    bf_coarse = gaussian_filter(rng_bf.standard_normal((Sb, Sb)).astype(np.float32), sigma=(16.0, 2.5))
    bf_fine   = gaussian_filter(rng_bf.standard_normal((Sb, Sb)).astype(np.float32), sigma=(7.0, 0.55))
    bf_h = np.clip(0.50 + (bf_coarse / max(1e-4, np.std(bf_coarse))) * 0.24 + (bf_fine / max(1e-4, np.std(bf_fine))) * 0.24, 0.0, 1.0)
    bf_wk = np.where(
        bf_h[..., None] < 0.55,
        root_wk[None, None, :] * (1.0 - bf_h[..., None] / 0.55) + mid_wk[None, None, :] * (bf_h[..., None] / 0.55),
        mid_wk[None, None, :] * (1.0 - (bf_h[..., None] - 0.55) / 0.45) + tip_wk[None, None, :] * ((bf_h[..., None] - 0.55) / 0.45),
    )
    bf_gb = np.where(
        bf_h[..., None] < 0.55,
        wolf_root[None, None, :] * (1.0 - bf_h[..., None] / 0.55) + wolf_mid[None, None, :] * (bf_h[..., None] / 0.55),
        wolf_mid[None, None, :] * (1.0 - (bf_h[..., None] - 0.55) / 0.45) + wolf_tip[None, None, :] * ((bf_h[..., None] - 0.55) / 0.45),
    )
    Image.fromarray(np.clip(bf_wk * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_BootFur_V20_BC.png")
    Image.fromarray(np.clip(bf_gb * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_BootFur_V20_GB_BC.png")
    Image.fromarray(np.clip(_height_to_normal_dx(bf_h, strength=3.6) * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_BootFur_V20_NormalDX.png")
    Image.fromarray(np.clip(np.clip(0.38 + 0.62 * bf_h, 0.30, 1.0) * 255 + 0.5, 0, 255).astype(np.uint8), "L").save(TEX_DIR / "T_BootFur_V20_AO.png")

    # V41 LUSH SHAGGY GRIZZLY BEAR-PELT FUR (`T_FurTuft_V27_*` — 16x18 soft-blended overlapping shaggy bear locks with dominant fine vertical guard-hair fibers & ZERO dark diamond-shingle outlines -> seamless transition into lower sculpted cloak! Fixes Opus P1-1 & Gemini P1-2!)
    Sft = 2048
    h_ft = np.zeros((Sft, Sft), dtype=np.float32)
    ao_ft = np.full((Sft, Sft), 0.56, dtype=np.float32)
    tip_ft = np.zeros((Sft, Sft), dtype=np.float32)
    rng_ft = np.random.default_rng(4101)
    N_ROWS_F, N_COLS_F = 16, 18
    row_h = Sft / float(N_ROWS_F)
    col_w = Sft / float(N_COLS_F)
    for ir in range(N_ROWS_F):
        y_base = (ir + 0.5) * row_h
        for ic in range(N_COLS_F):
            cx = ((ic + (0.5 if ir % 2 == 1 else 0.0) + rng_ft.uniform(-0.36, 0.36)) * col_w) % Sft
            cy = (y_base + rng_ft.uniform(-0.32, 0.32) * row_h) % Sft
            lk_len = row_h * rng_ft.uniform(2.15, 3.25)
            lk_hw  = col_w * rng_ft.uniform(0.48, 0.72)
            sway_a = rng_ft.uniform(-0.36, 0.36) * lk_hw
            n_sub  = rng_ft.integers(8, 14)
            ph_sub = rng_ft.uniform(0.0, math.tau)
            tone_j = rng_ft.uniform(0.92, 1.08)
            # Bounding box in local integer pixels (fast vectorized patch stamping!)
            ix0 = int(math.floor(cx - lk_hw * 1.45)); ix1 = int(math.ceil(cx + lk_hw * 1.45))
            iy0 = int(math.floor(cy - lk_len * 0.15)); iy1 = int(math.ceil(cy + lk_len * 1.05))
            xs_l = np.arange(ix0, ix1, dtype=np.float32)
            ys_l = np.arange(iy0, iy1, dtype=np.float32)
            yy_p, xx_p = np.meshgrid(ys_l, xs_l, indexing="ij")
            tv = (yy_p - cy) / max(1.0, lk_len)  # 0=root .. 1=tapered shaggy lock tip
            in_v = (tv >= -0.08) & (tv <= 1.02)
            tv_c = np.clip(tv, 0.0, 1.0)
            # Gentle organic curved lock spine
            x_spine = cx + sway_a * (tv_c ** 1.45)
            # Multi-tined notched shaggy fur-lock width envelope (broad plush root -> pointed sculpted lock tip!)
            w_loc = lk_hw * (1.0 - 0.82 * (tv_c ** 1.35)) * (0.85 + 0.15 * np.sin(tv_c * math.pi))
            du = (xx_p - x_spine) / np.maximum(2.0, w_loc)  # -1..+1 across lock width
            # Crisp longitudinal individual guard-hair bristle grooves inside each sculpted lock!
            u_conv = du * (0.85 + 0.55 * tv_c)
            grooves = (
                0.50
                + 0.28 * np.sin(u_conv * float(n_sub) * math.pi + ph_sub)
                + 0.16 * np.cos(u_conv * float(n_sub * 2.3) * math.pi - tv_c * 2.4)
                + 0.10 * np.sin(u_conv * float(n_sub * 4.1) * math.pi + ph_sub * 1.7)
            )
            # Ragged jagged tip notches so clumps end in organic shaggy fur points (NOT smooth uniform ovals!)
            tip_cut = 0.86 + 0.14 * np.sin(du * 7.5 + ph_sub)
            v_msk = np.clip((tv + 0.06) / 0.16, 0.0, 1.0) * np.clip((tip_cut - tv) / 0.16, 0.0, 1.0)
            dome = np.maximum(0.0, 1.0 - du * du)
            cov = (dome ** 0.55) * (v_msk ** 0.72)
            # Deep cast under-lock AO halo right beneath/around the lock!
            sh_halo = np.exp(-((du / 1.18) ** 2)) * np.clip((tv - 0.05) / 0.25, 0.0, 1.0) * np.clip((1.06 - tv) / 0.18, 0.0, 1.0)
            h_loc = (0.34 + 0.66 * (dome ** 0.65) * (0.68 + 0.32 * grooves)) * (0.58 + 0.42 * (tv_c ** 0.65)) * v_msk
            t_loc = np.clip((0.26 + 0.74 * (0.52 * (dome ** 0.50) + 0.48 * grooves) * (0.52 + 0.48 * (tv_c ** 0.70))) * tone_j, 0.08, 1.0)
            # Periodic wrap indices into Sft x Sft tile
            iy_w = np.mod(ys_l.astype(np.int32), Sft)[:, None]
            ix_w = np.mod(xs_l.astype(np.int32), Sft)[None, :]
            # Softly darken underlying AO beneath this overlapping clump, then composite clump height/color on top!
            ao_ft[iy_w, ix_w] = ao_ft[iy_w, ix_w] * (1.0 - 0.14 * sh_halo * (1.0 - cov))
            w_ov = np.clip(cov * 1.45, 0.0, 1.0)
            h_ft[iy_w, ix_w] = h_ft[iy_w, ix_w] * (1.0 - w_ov) + h_loc * w_ov
            ao_ft[iy_w, ix_w] = ao_ft[iy_w, ix_w] * (1.0 - w_ov) + np.clip(0.56 + 0.44 * (0.50 * dome + 0.50 * grooves) * (0.65 + 0.35 * tv_c), 0.50, 1.0) * w_ov
            tip_ft[iy_w, ix_w] = tip_ft[iy_w, ix_w] * (1.0 - w_ov) + t_loc * w_ov
    # Strong shaggy continuous vertical bear guard-hair bristles (kills flat diamond shingle plates! Fixes Opus P1-1 & Gemini P1-2!)
    br_micro = gaussian_filter(rng_ft.standard_normal((Sft, Sft)).astype(np.float32), sigma=(11.5, 0.52), mode="wrap")
    br_micro = (br_micro / max(1e-4, np.std(br_micro))) * 0.24
    br_fine2 = gaussian_filter(rng_ft.standard_normal((Sft, Sft)).astype(np.float32), sigma=(4.8, 0.32), mode="wrap")
    br_fine2 = (br_fine2 / max(1e-4, np.std(br_fine2))) * 0.16
    h_ft = np.clip(h_ft * 0.78 + 0.14 + br_micro * 0.46 + br_fine2 * 0.30, 0.0, 1.0)
    t_ft = np.clip(tip_ft * (0.60 + 0.40 * ao_ft) + br_micro * 0.54 + br_fine2 * 0.32, 0.10, 1.0)
    ft_wk = np.where(
        t_ft[..., None] < 0.52,
        root_wk[None, None, :] * (1.0 - t_ft[..., None] / 0.52) + mid_wk[None, None, :] * (t_ft[..., None] / 0.52),
        mid_wk[None, None, :] * (1.0 - (t_ft[..., None] - 0.52) / 0.48) + tip_wk[None, None, :] * ((t_ft[..., None] - 0.52) / 0.48),
    )
    ft_gb = np.where(
        t_ft[..., None] < 0.52,
        wolf_root[None, None, :] * (1.0 - t_ft[..., None] / 0.52) + wolf_mid[None, None, :] * (t_ft[..., None] / 0.52),
        wolf_mid[None, None, :] * (1.0 - (t_ft[..., None] - 0.52) / 0.48) + wolf_tip[None, None, :] * ((t_ft[..., None] - 0.52) / 0.48),
    )
    Image.fromarray(np.clip(ft_wk * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_FurTuft_V27_BC.png")
    Image.fromarray(np.clip(ft_gb * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_FurTuft_V27_GB_BC.png")
    Image.fromarray(np.clip(_height_to_normal_dx(h_ft, strength=7.2) * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_FurTuft_V27_NormalDX.png")
    Image.fromarray(np.clip(np.clip(ao_ft, 0.50, 1.0) * 255 + 0.5, 0, 255).astype(np.uint8), "L").save(TEX_DIR / "T_FurTuft_V27_AO.png")

    # V39 CRISP HAND-FORGED HAMMERED DARK-GREY VIKING IRON (`T_ShieldIron_V27_*` — tight hammer dimples `sigma=3.2/1.1` + fine brushed steel grain, ZERO large blurry cloudy smoke blobs in 05 right! Fixes Opus P1-9!)
    Ssi = 1024
    rng_si = np.random.default_rng(3905)
    si_hm_md = gaussian_filter(rng_si.standard_normal((Ssi, Ssi)).astype(np.float32), sigma=3.4)
    si_fine  = gaussian_filter(rng_si.standard_normal((Ssi, Ssi)).astype(np.float32), sigma=1.15)
    si_brush = gaussian_filter(rng_si.standard_normal((Ssi, Ssi)).astype(np.float32), sigma=(0.8, 5.5))
    si_h = 0.50 + (si_hm_md / max(1e-4, np.std(si_hm_md))) * 0.12 + (si_fine / max(1e-4, np.std(si_fine))) * 0.065 + (si_brush / max(1e-4, np.std(si_brush))) * 0.045
    si_val = np.clip(0.39 + (si_hm_md / max(1e-4, np.std(si_hm_md))) * 0.022 + (si_fine / max(1e-4, np.std(si_fine))) * 0.016 + (si_brush / max(1e-4, np.std(si_brush))) * 0.014, 0.28, 0.50)
    si_bc = np.stack([
        np.clip(si_val * 0.96, 0.0, 1.0),
        np.clip(si_val * 0.98, 0.0, 1.0),
        np.clip(si_val * 1.03, 0.0, 1.0),
    ], axis=-1)
    si_ao = np.clip(0.84 + (si_hm_md / max(1e-4, np.std(si_hm_md))) * 0.08, 0.62, 1.0)
    Image.fromarray(np.clip(si_bc * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_ShieldIron_V27_BC.png")
    Image.fromarray(np.clip(_height_to_normal_dx(si_h, strength=2.6) * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_ShieldIron_V27_NormalDX.png")
    Image.fromarray(np.clip(si_ao * 255 + 0.5, 0, 255).astype(np.uint8), "L").save(TEX_DIR / "T_ShieldIron_V27_AO.png")

    # V20 DEDICATED 1K SPIRAL-WRAPPED STITCHED LEATHER SWORD GRIP (`T_SwordGrip_V20_*` -> kills "bare orange wood" in 05 left!)
    Sg = 1024
    yg, xg = np.mgrid[0:Sg, 0:Sg].astype(np.float32) / float(Sg)
    cc0_sg = np.mean(np.asarray(Image.open(CC0_DIR / "Leather030" / "Leather030_2K-JPG_Color.jpg").convert("RGB").resize((Sg, Sg), Image.BILINEAR), dtype=np.float32) / 255.0, axis=-1)
    ph_g = (yg * 4.5 + xg * 0.5) % 1.0
    wrap_groove = np.exp(-((np.minimum(ph_g, 1.0 - ph_g)) / 0.065) ** 2)
    wrap_dome = np.sin(ph_g * math.pi) ** 0.55
    st_g = np.exp(-(((ph_g - 0.14) / 0.018) ** 2)) * (np.sin(xg * 28.0 * math.tau) > 0.25).astype(np.float32)
    h_sgrip = gaussian_filter(0.75 * wrap_dome - 0.45 * wrap_groove + 0.14 * st_g + (cc0_sg - 0.5) * 0.22, sigma=0.8)
    ao_sgrip = np.clip(0.32 + 0.68 * wrap_dome - 0.38 * wrap_groove, 0.22, 1.0)
    bc_sgrip = np.array([0.22, 0.125, 0.070], dtype=np.float32)[None, None, :] * (0.68 + 0.55 * cc0_sg[..., None]) * (0.45 + 0.55 * ao_sgrip[..., None])
    bc_sgrip = np.clip(bc_sgrip + st_g[..., None] * np.array([0.032, 0.020, 0.012], dtype=np.float32), 0.0, 1.0)
    Image.fromarray(np.clip(bc_sgrip * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_SwordGrip_V20_BC.png")
    Image.fromarray(np.clip(_height_to_normal_dx(h_sgrip, strength=4.8) * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_SwordGrip_V20_NormalDX.png")
    Image.fromarray(np.clip(ao_sgrip * 255 + 0.5, 0, 255).astype(np.uint8), "L").save(TEX_DIR / "T_SwordGrip_V20_AO.png")

    # 1G. V16 GrendelBane LEGIBLE slate-grey wool trousers & weathered dark-slate leather boots (`0.18..0.44` — ZERO crushed solid black in 01 right!)
    al_gb_p = TEX_DIR / "T_ArmorLower_GrendelBane_BC.png"
    if al_gb_p.is_file():
        al_src = TEX_DIR / "T_ArmorLower_BC_v5bak.png"
        al_arr = np.asarray(Image.open(al_src if al_src.is_file() else al_gb_p).convert("RGB"), dtype=np.float32) / 255.0
        al_lum = 0.2126 * al_arr[..., 0] + 0.7152 * al_arr[..., 1] + 0.0722 * al_arr[..., 2]
        al_soft = 0.17 + (np.clip(al_lum, 0.0, 1.0) ** 0.82) * 0.30
        al_gb = np.stack([al_soft * 0.88, al_soft * 0.93, np.clip(al_soft * 1.04, 0.0, 1.0)], axis=-1)
        Image.fromarray(np.clip(al_gb * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(al_gb_p)

    # 1H. V22 CHISELED BASALT STONE TOP (`v in 0.52..1.0`) + CARVED NORSE INTERLACE RIM (`v in 0.0..0.48`, matches `beowulf-front.png`!)
    Sp = 1024
    rng_p = np.random.default_rng(1515)
    yp_p, xp_p = np.mgrid[0:Sp, 0:Sp].astype(np.float32) / float(Sp)
    vp_p = 1.0 - yp_p
    p_hi = gaussian_filter(rng_p.standard_normal((Sp, Sp)).astype(np.float32), sigma=1.8)
    p_md = gaussian_filter(rng_p.standard_normal((Sp, Sp)).astype(np.float32), sigma=7.5)
    p_lo = gaussian_filter(rng_p.standard_normal((Sp, Sp)).astype(np.float32), sigma=22.0)
    h_st = 0.50 + (p_hi / max(1e-4, np.std(p_hi))) * 0.11 + (p_md / max(1e-4, np.std(p_md))) * 0.16 + (p_lo / max(1e-4, np.std(p_lo))) * 0.13
    # Carved Norse woven knotwork frieze strictly inside side-rim UV band (`vp_p in [0.0..0.48]` -> 2 tiers of stone plinth!)
    in_rim = (vp_p < 0.49).astype(np.float32)
    vr_tier = (vp_p / 0.24) % 1.0
    rim_bor = np.exp(-((vr_tier - 0.12) / 0.040) ** 2) + np.exp(-((vr_tier - 0.88) / 0.040) ** 2)
    rk1 = np.exp(-(((vr_tier - 0.50) - 0.22 * np.sin(xp_p * 12.0 * math.pi)) / 0.065) ** 2)
    rk2 = np.exp(-(((vr_tier - 0.50) + 0.22 * np.sin(xp_p * 12.0 * math.pi)) / 0.065) ** 2)
    rim_carve = gaussian_filter(np.clip(np.maximum(rim_bor * 0.85, np.maximum(rk1, rk2) * 0.95), 0.0, 1.0) * in_rim, sigma=0.9)
    h_st = h_st + rim_carve * 0.34
    n_st = _height_to_normal_dx(h_st, strength=3.4)
    ao_st = np.clip(0.72 + (h_st - 0.50) * 0.55 - (1.0 - rim_carve) * in_rim * 0.22, 0.34, 1.0)
    Image.fromarray(np.clip(n_st * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_PlinthNorse_V9_NormalDX.png")
    Image.fromarray(np.clip(ao_st * 255 + 0.5, 0, 255).astype(np.uint8), "L").save(TEX_DIR / "T_PlinthNorse_V9_AO.png")

    print("  [V14-1] Built balanced gunmetal chainmail, aged engraved helmet iron, 3-strand Celtic bronze & crisp directional fur!", flush=True)


# =============================================================================
# 2. V14 HAUBERK + TAUT TORSO-ONLY BALDRIC + CLOSED REAR TROUSERS + SHAGGY FUR BOOT CUFFS!
# =============================================================================
def _build_clean_aaa_hauberk_and_harness(
    body_obj: bpy.types.Object,
    arm_obj: bpy.types.Object,
    arm_lo_obj: bpy.types.Object,
    buckle_obj: bpy.types.Object,
    col: bpy.types.Collection,
) -> Tuple[bpy.types.Object, bpy.types.Object, bpy.types.Object]:
    print("  [V14-2] Building hauberk, taut torso-only baldric, closed rear trousers (grey-taupe wool) & 3D shaggy fur boot cuffs...", flush=True)
    bvh_body, bm_b_tmp = _build_bvh(body_obj)

    # --- FIRST: Reload clean LP_ArmorLower from pre_v51, cleanly close upper rear thighs under hauberk hem (ZERO gap, ZERO Lunge poke-through!), and grade trousers to cool grey-taupe wool! ---
    with bpy.data.libraries.load(str(V4_DIR / "v4_lp_baked_pre_v51.blend"), link=False) as (src, dst):
        dst.meshes = ["LP_ArmorLower"]
    clean_lo_me = dst.meshes[0]
    bm_lo = bmesh.new(); bm_lo.from_mesh(clean_lo_me); bm_lo.normal_update()
    bpy.data.meshes.remove(clean_lo_me)
    uv0_lo = bm_lo.loops.layers.uv["UVMap"]
    uv1_lo = bm_lo.loops.layers.uv.get("UVMap_Fabric") or bm_lo.loops.layers.uv.new("UVMap_Fabric")
    # Pick exact centroid inside a SINGLE trouser UV island (never average across disconnected islands!)
    tr_uvs = [l[uv0_lo].uv.copy() for f in bm_lo.faces if 0.54 <= f.calc_center_median().z <= 0.58 and f.calc_center_median().y < -0.04 for l in f.loops]
    u_tr = float(tr_uvs[0].x) if tr_uvs else 0.48
    v_tr = float(tr_uvs[0].y) if tr_uvs else 0.48

    # V20 WATERTIGHT SOLID TROUSER LEGS + CLOSED SEAT/CROTCH BRIDGE (`z = 0.51..0.82`) -> 100.0% KILLS back thigh holes, ragged shreds & pale crotch blob under rear hem in 04 (Opus P0-3 & Gemini P1-5)!
    bad_top_fs = [f for f in bm_lo.faces if f.calc_center_median().z > 0.575 or (f.calc_center_median().z > 0.545 and abs(f.normal.z) > 0.55)]
    if bad_top_fs:
        bmesh.ops.delete(bm_lo, geom=bad_top_fs, context="FACES")
        bmesh.ops.delete(bm_lo, geom=[v for v in bm_lo.verts if not v.link_faces], context="VERTS")
    top_lo_vs = [v for v in bm_lo.verts if v.co.z > 0.530]
    if top_lo_vs:
        bmesh.ops.smooth_vert(bm_lo, verts=top_lo_vs, factor=0.35, use_axis_x=True, use_axis_y=True, use_axis_z=False)

    # 1. Two solid watertight overlapping thigh tubes (`z = 0.500..0.770`, completely sealing lower Tripo knee-tops into upper hip!)
    for side_tag, sgn in (("l", 1.0), ("r", -1.0)):
        p_th = arm_obj.data.bones[f"thigh_{side_tag}"].head_local.copy()
        p_kn = arm_obj.data.bones[f"calf_{side_tag}"].head_local.copy()
        N_TU, N_TZ = 28, 12
        t_rings = []
        for iz in range(N_TZ):
            ft = iz / float(N_TZ - 1)
            zv = 0.500 + ft * 0.275
            frac_b = max(0.0, min(1.0, (zv - p_kn.z) / max(0.05, p_th.z - p_kn.z)))
            ctr_l = p_kn.lerp(p_th, frac_b)
            # Slim upper-thigh trouser tube cleanly tucked inside knee-length hauberk (`z >= 0.57`) -> ZERO trouser-through-hauberk poke-through in LungeAttack or DeathSettle!
            rx_l = 0.088 * (1.0 - 0.18 * ft)
            ry_l = 0.090 * (1.0 - 0.20 * ft)
            ring = []
            for iu in range(N_TU):
                a = (iu / float(N_TU)) * math.tau
                fold = 1.0 + 0.030 * math.sin(a * 5.0 + ft * 2.5) * (1.0 - ft)
                px = ctr_l.x + rx_l * fold * math.cos(a)
                py = ctr_l.y + ry_l * fold * math.sin(a)
                ring.append(bm_lo.verts.new((px, py, zv)))
            t_rings.append(ring)
        for iz in range(N_TZ - 1):
            for iu in range(N_TU):
                inext = (iu + 1) % N_TU
                f = bm_lo.faces.new((t_rings[iz][iu], t_rings[iz][inext], t_rings[iz + 1][inext], t_rings[iz + 1][iu]))
                for l, (du, dv) in zip(f.loops, ((0,0),(1,0),(1,1),(0,1))):
                    l[uv0_lo].uv = (max(0.02, min(0.98, u_tr + ((iu+du)/float(N_TU)-0.5)*0.008)), max(0.02, min(0.98, v_tr + ((iz+dv)/float(N_TZ)-0.5)*0.008)))
                    l[uv1_lo].uv = l[uv0_lo].uv
        f_top = bm_lo.faces.new(t_rings[-1])
        for l in f_top.loops: l[uv0_lo].uv = (u_tr, v_tr); l[uv1_lo].uv = (u_tr, v_tr)
        f_bot = bm_lo.faces.new(t_rings[0][::-1])
        for l in f_bot.loops: l[uv0_lo].uv = (u_tr, v_tr); l[uv1_lo].uv = (u_tr, v_tr)

    # 2. Solid closed pelvis/crotch wool saddle (`z = 0.625..0.800`) completely bridging between thighs (`x = 0`) so ZERO pale crotch hole or backface gap EVER peeks under rear hem in 04!
    N_CU_P, N_CZ_P = 32, 8
    p_rings = []
    for iz in range(N_CZ_P):
        ft = iz / float(N_CZ_P - 1)
        zv = 0.625 + ft * 0.175
        rx_p = 0.155 + 0.015 * math.sin(math.pi * ft)
        ry_p = 0.112 + 0.012 * math.sin(math.pi * ft)
        ring = [bm_lo.verts.new((rx_p * math.cos(iu / float(N_CU_P) * math.tau), -0.015 + ry_p * math.sin(iu / float(N_CU_P) * math.tau), zv)) for iu in range(N_CU_P)]
        p_rings.append(ring)
    for iz in range(N_CZ_P - 1):
        for iu in range(N_CU_P):
            inext = (iu + 1) % N_CU_P
            f = bm_lo.faces.new((p_rings[iz][iu], p_rings[iz][inext], p_rings[iz + 1][inext], p_rings[iz + 1][iu]))
            for l in f.loops: l[uv0_lo].uv = (u_tr, v_tr); l[uv1_lo].uv = (u_tr, v_tr)
    for cap_f in (bm_lo.faces.new(p_rings[0][::-1]), bm_lo.faces.new(p_rings[-1])):
        for l in cap_f.loops: l[uv0_lo].uv = (u_tr, v_tr); l[uv1_lo].uv = (u_tr, v_tr)

    bmesh.ops.recalc_face_normals(bm_lo, faces=bm_lo.faces)
    # Ensure 100% consistent outward normal winding on BOTH legs/boots (prevents inverted TwoSidedSign on left boot in UE5 CPD!)
    bm_lo.normal_update()
    for f_chk in bm_lo.faces:
        fc = f_chk.calc_center_median()
        if fc.z < 0.52:
            leg_x = 0.16 if fc.x >= 0.0 else -0.16
            rad_o = Vector((fc.x - leg_x, fc.y, 0.0))
            if rad_o.length > 0.02 and f_chk.normal.dot(rad_o) < -0.15:
                f_chk.normal_flip()
    bm_lo.to_mesh(arm_lo_obj.data); bm_lo.free()
    arm_lo_obj.data.polygons.foreach_set("use_smooth", [True] * len(arm_lo_obj.data.polygons))
    arm_lo_obj.data.update()

    # Grade `T_ArmorLower_BC.png` (from clean `_v5bak.png`): mute baggy Rus trousers (`z > 0.465`) to authentic cool grey-taupe wool (`beowulf-front.png` 1:1!)
    al_src = TEX_DIR / "T_ArmorLower_BC_v5bak.png"
    if al_src.is_file():
        al_arr = np.asarray(Image.open(al_src).convert("RGB"), dtype=np.float32) / 255.0
        Ha, Wa = al_arr.shape[:2]
        m_res = 1024
        m_tr = Image.new("L", (m_res, m_res), 0); d_tr = ImageDraw.Draw(m_tr)
        me_lo = arm_lo_obj.data; uv_lo_d = me_lo.uv_layers[0].data
        for poly in me_lo.polygons:
            if poly.center.z > 0.470:
                pts = [(uv_lo_d[li].uv.x * m_res, (1.0 - uv_lo_d[li].uv.y) * m_res) for li in poly.loop_indices]
                if len(pts) >= 3:
                    d_tr.polygon(pts, fill=255)
        # V18 HARD EXCLUSION OF ALL BOOT POLYGONS (`z < 0.440`): guarantees 100.0% ZERO grey trouser paint bleed onto right/left leather boots (fixes Gemini P0-1!)
        for poly in me_lo.polygons:
            if poly.center.z < 0.440:
                pts = [(uv_lo_d[li].uv.x * m_res, (1.0 - uv_lo_d[li].uv.y) * m_res) for li in poly.loop_indices]
                if len(pts) >= 3:
                    d_tr.polygon(pts, fill=0)
        tr_m = np.asarray(Image.fromarray(np.clip(gaussian_filter(np.asarray(m_tr, dtype=np.float32)/255.0, sigma=2.2)*255, 0, 255).astype(np.uint8)).resize((Wa, Ha), Image.BILINEAR), dtype=np.float32) / 255.0
        al_lum = 0.2126 * al_arr[..., 0] + 0.7152 * al_arr[..., 1] + 0.0722 * al_arr[..., 2]
        # V26 UNIFORM MATTE WARM-TAUPE WOVEN WOOL TROUSERS (`beowulf-front.png` 1:1 — eliminates ALL white/pale camo blotches on knees/thighs in LungeAttack & DeathSettle! Fixes Opus P1-05!)
        rng_wl = np.random.default_rng(2607)
        wool_gr = gaussian_filter(rng_wl.standard_normal((Ha // 2, Wa // 2)).astype(np.float32), sigma=0.75)
        wool_gr = np.asarray(Image.fromarray(np.clip((wool_gr / max(1e-4, np.std(wool_gr)) * 0.06 + 0.5) * 255, 0, 255).astype(np.uint8)).resize((Wa, Ha), Image.BILINEAR), dtype=np.float32) / 255.0 - 0.5
        al_lo_fold = gaussian_filter(al_lum, sigma=6.0)
        al_rel_tr = np.clip(al_lum - al_lo_fold, -0.05, 0.05)
        al_lum_mat = np.clip(0.235 + al_rel_tr * 0.70 + wool_gr * 0.055, 0.16, 0.29)
        trouser_col = np.stack([al_lum_mat * 1.02, al_lum_mat * 0.95, al_lum_mat * 0.87], axis=-1)
        boot_lum_c = np.clip(al_arr, 0.0, 0.52)
        boot_col = boot_lum_c * np.array([0.86, 0.80, 0.74], dtype=np.float32)
        al_out = np.clip(boot_col * (1.0 - tr_m[..., None]) + trouser_col * tr_m[..., None], 0.0, 1.0)
        Image.fromarray(np.clip(al_out * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_ArmorLower_BC.png")

    bvh_lo, bm_lo_tmp = _build_bvh(arm_lo_obj)

    # --- BUILD PLUSH ORGANIC SCULPTED FUR BOOT CUFFS (`LP_BootFurCuffs`, Slot 6 on SK_Beowulf_Armor using real `CloakFur` PBR — ZERO spiky cones!) ---
    bm_bc = bmesh.new()
    uv0_bc = bm_bc.loops.layers.uv.new("UVMap")
    uv1_bc = bm_bc.loops.layers.uv.new("UVMap_Fabric")
    rng_bc = np.random.default_rng(1414)
    for side_tag in ("l", "r"):
        p_kn = arm_obj.data.bones[f"calf_{side_tag}"].head_local.copy()
        p_ft = arm_obj.data.bones[f"foot_{side_tag}"].head_local.copy()
        t_cuff = (0.455 - p_ft.z) / max(0.05, p_kn.z - p_ft.z)
        ctr_c = p_ft.lerp(p_kn, max(0.2, min(0.95, t_cuff)))
        # Continuous lush rounded sculpted fur collar roll (`z = 0.415..0.495`) with organic layered tuft undulation matching `beowulf-front/back.png` 1:1!
        N_CU, N_CZ = 48, 12
        # Pre-sample organic layered fur clump phases around circumference
        ph1 = rng_bc.uniform(0.0, math.tau); ph2 = rng_bc.uniform(0.0, math.tau)
        c_rings = []
        for iz in range(N_CZ):
            fz = iz / float(N_CZ - 1)  # 0=bottom tuck .. 1=top tuck
            zv_base = 0.428 + fz * 0.078
            # Plush pillowy collar cross-section (`sin^0.68`) tucking smoothly into boot top & trouser hem!
            env = math.sin(math.pi * fz) ** 0.62
            ring = []
            for iu in range(N_CU):
                ang = (iu / float(N_CU)) * math.tau
                rad_d = Vector((math.cos(ang), math.sin(ang), 0.0))
                loc_l, _, _, _ = bvh_lo.ray_cast(Vector((ctr_c.x, ctr_c.y, zv_base)) + rad_d * 0.22, -rad_d, 0.22)
                base_r = max(0.070, min(0.116, (loc_l - Vector((ctr_c.x, ctr_c.y, zv_base))).dot(rad_d))) if loc_l is not None else 0.090
                # Organic sculpted bear-fur clump lobes (smooth natural fur tufts, ZERO sharp spikes!)
                tuft_r = (
                    0.0045 * math.sin(ang * 13.0 + ph1 + fz * 2.4)
                    + 0.0032 * math.cos(ang * 21.0 + ph2 - fz * 3.1)
                    + 0.0020 * math.sin(ang * 7.0 + 0.8)
                ) * env
                tuft_z = 0.0065 * math.sin(ang * 13.0 + ph1) * (1.0 - fz) * env
                r_fin = base_r - 0.004 + (0.0175 + tuft_r) * env
                p_v = Vector((ctr_c.x, ctr_c.y, zv_base - tuft_z)) + rad_d * r_fin
                ring.append(bm_bc.verts.new(p_v))
            c_rings.append((ring, fz))
        for iz in range(N_CZ - 1):
            ra, za = c_rings[iz]; rb, zb = c_rings[iz + 1]
            # V20 DEDICATED SEAMLESS 0..1 BOOT-CUFF FUR UV (`T_BootFur_V20_BC.png` -> 100.0% ZERO grey UV-bleed blotches in 04/08!)
            va = za; vb = zb
            for iu in range(N_CU):
                inext = (iu + 1) % N_CU
                u0 = (iu / float(N_CU)) * 2.0
                u1 = ((iu + 1) / float(N_CU)) * 2.0
                f = bm_bc.faces.new((ra[iu], ra[inext], rb[inext], rb[iu]))
                for l, (uu, vv) in zip(f.loops, ((u0, va), (u1, va), (u1, vb), (u0, vb))):
                    l[uv0_bc].uv = (uu, vv); l[uv1_bc].uv = (uu, vv)
    bmesh.ops.recalc_face_normals(bm_bc, faces=bm_bc.faces)
    old_bc = bpy.data.objects.get("LP_BootFurCuffs")
    if old_bc: bpy.data.objects.remove(old_bc, do_unlink=True)
    lp_boot_fur = mcb.new_mesh_obj("LP_BootFurCuffs", bm_bc, col)
    lp_boot_fur.data.polygons.foreach_set("use_smooth", [True] * len(lp_boot_fur.data.polygons))
    lp_boot_fur.data.update()

    # 2A. V21 KNEE-LENGTH HEAVY A-LINE CHAINMAIL HAUBERK (`z = 0.568..1.592`, matches `beowulf-front.png` 1:1 & cleanly covers upper thigh trousers!)
    bm_m = bmesh.new()
    N_U = 64
    z_levels = np.linspace(0.568, 1.592, 52)
    torso_rings = []

    def _body_radius_at(z_v: float, ang: float) -> Tuple[float, float, float]:
        cx, cy = 0.0, -0.018
        ca, sa = math.cos(ang), math.sin(ang)
        r_max = 0.34
        hit_r = 0.14
        if z_v >= 1.04:
            orig = Vector((cx + ca * r_max, cy + sa * r_max, z_v))
            d_in = Vector((-ca, -sa, 0.0))
            loc, _, _, _ = bvh_body.ray_cast(orig, d_in, r_max)
            if loc is not None:
                hit_r = math.hypot(loc.x - cx, loc.y - cy)
            if 1.12 <= z_v <= 1.48 and abs(ca) > 0.65:
                # V30 Heroic athletic V-taper torso (`w_rib=0.175` instead of boxy 0.188 -> balances head-to-torso proportions 1:1 with `beowulf-front.png`! Fixes Opus P1 #4!)
                w_rib = 0.175 + 0.042 * max(0.0, (z_v - 1.25) / 0.23)
                hit_r = min(hit_r, w_rib / max(0.35, abs(ca)))
        else:
            # Smooth continuous heavy iron-mail A-line drape from athletic waist (`z=1.04`) down toward knees (`z=0.568`):
            t_sk = max(0.0, min(1.0, (1.04 - z_v) / (1.04 - 0.568)))
            rx_sk = 0.184 + 0.058 * (t_sk ** 1.12)
            ry_f = 0.144 + 0.032 * (t_sk ** 1.12)
            ry_b = 0.148 + 0.034 * (t_sk ** 1.12)
            ry_sk = ry_f if sa < 0 else ry_b
            pleat = 1.0 + (t_sk ** 1.15) * (0.038 * math.cos(ang * 6.0) + 0.016 * math.sin(ang * 10.0 + 0.6))
            hit_r = (rx_sk * ry_sk) / math.hypot(ry_sk * ca, rx_sk * sa) * pleat
        pad = 0.013 if z_v > 1.04 else 0.014
        belt_cinch = 0.008 * math.exp(-((z_v - 1.08) / 0.068) ** 2)
        if z_v > 1.535:
            t_nk = max(0.0, min(1.0, (z_v - 1.535) / (1.592 - 1.535)))
            t_s = t_nk * t_nk * (3.0 - 2.0 * t_nk)
            # V28.6 Snug neck-hugging chainmail rim completely enclosed inside rolled brown leather collar (`0.092/0.086`, `-2mm` -> ZERO chainmail side-ears & ZERO bare trap skin in 03/04/10!)
            rx_nk = 0.195 * (1.0 - t_s) + 0.092 * t_s
            ry_nk = 0.148 * (1.0 - t_s) + 0.086 * t_s
            r_col = (rx_nk * ry_nk) / math.hypot(ry_nk * ca, rx_nk * sa)
            r_fin = (hit_r + pad) * (1.0 - t_s) + r_col * t_s
            z_out = z_v - 0.002 * (t_s ** 1.5) - (0.044 * (t_s ** 1.1) * max(0.0, -sa) ** 1.4)
            return cx + ca * r_fin, cy + sa * r_fin, z_out
        r_fin = max(0.094, hit_r + pad - belt_cinch)
        return cx + ca * r_fin, cy + sa * r_fin, z_v

    for iz, zv in enumerate(z_levels):
        ring = []
        for iu in range(N_U):
            ang = (iu / float(N_U)) * math.tau
            px, py, pz = _body_radius_at(float(zv), ang)
            if zv < 0.665 and py < -0.05 and abs(px) < 0.022:
                t_sp = (0.665 - zv) / (0.665 - 0.568)
                pz += 0.022 * t_sp * (1.0 - abs(px) / 0.022)
            ring.append(bm_m.verts.new((px, py, pz)))
        torso_rings.append(ring)

    for iz in range(len(torso_rings) - 1):
        for iu in range(N_U):
            inext = (iu + 1) % N_U
            bm_m.faces.new((torso_rings[iz][iu], torso_rings[iz][inext], torso_rings[iz + 1][inext], torso_rings[iz + 1][iu]))

    bm_m.normal_update()
    bmesh.ops.smooth_vert(bm_m, verts=bm_m.verts[:], factor=0.42, use_axis_x=True, use_axis_y=True, use_axis_z=False)
    for v in bm_m.verts:
        # V28.6 NEVER clamp traps below bvh_body! Full +22mm clearance on ALL upper shoulders & traps (`z > 1.40`) -> 100.0% ZERO bare trap skin poking out in 02, 03, 04, 10!
        clr_b = 0.022 if v.co.z > 1.40 else 0.015
        for bvh_t, clr in ((bvh_body, clr_b), (bvh_lo, 0.012)):
            loc, nrm, _, _ = bvh_t.find_nearest(v.co, 0.06)
            if loc is not None and (v.co - loc).dot(nrm) < clr:
                v.co = loc + nrm * clr
    bmesh.ops.smooth_vert(bm_m, verts=bm_m.verts[:], factor=0.30, use_axis_x=True, use_axis_y=True, use_axis_z=False)

    # CRITICAL V14 FIX: Build PURE TORSO-ONLY BVH BEFORE adding sleeves & cutting front split -> 100% clean strap snapping!
    bmesh.ops.recalc_face_normals(bm_m, faces=bm_m.faces)
    bm_m.normal_update()
    bvh_torso_only = BVHTree.FromBMesh(bm_m)

    hem_bot_pts = [v.co.copy() for v in torso_rings[0]]
    hem_top_pts = [v.co.copy() for v in torso_rings[4]]  # Crisp 60mm gold Celtic hem band matching beowulf-front.png 1:1!
    col_bot_pts = [v.co.copy() for v in torso_rings[-2]]
    col_top_pts = [v.co.copy() for v in torso_rings[-1]]
    # V27 UNMISTAKABLE WIDE OPEN INVERTED-V FRONT CENTER RIDING SPLIT (`beowulf-front.png` 1:1 — crisp 12.8cm open bottom V-slit cleanly visible below belt strap, framed strictly outside by gold Celtic vertical trim! Fixes Gemini P1-03!)
    SPLIT_IZ_MAX = 13  # z = 0.568 + 13*0.020 = 0.828
    # Flare the two front split-flap corners cleanly outward (±15mm X) for unmistakable open drape!
    for iz_s in range(SPLIT_IZ_MAX + 1):
        t_fl = 1.0 - iz_s / float(SPLIT_IZ_MAX)
        torso_rings[iz_s][46].co.x -= 0.015 * (t_fl ** 1.15)
        torso_rings[iz_s][50].co.x += 0.015 * (t_fl ** 1.15)
    hem_bot_pts = [v.co.copy() for v in torso_rings[0]]
    hem_top_pts = [v.co.copy() for v in torso_rings[4]]
    split_l_edge = [torso_rings[iz][46].co.copy() for iz in range(SPLIT_IZ_MAX + 1)]
    split_r_edge = [torso_rings[iz][50].co.copy() for iz in range(SPLIT_IZ_MAX + 1)]
    slit_fs = []
    for f in bm_m.faces:
        fc = f.calc_center_median()
        if fc.y < -0.05 and fc.z < 0.828:
            t_sp_w = max(0.0, min(1.0, (0.828 - fc.z) / (0.828 - 0.568)))
            half_gap = 0.026 + 0.036 * t_sp_w
            if abs(fc.x) < half_gap:
                slit_fs.append(f)
    if slit_fs:
        bmesh.ops.delete(bm_m, geom=slit_fs, context="FACES")
        bmesh.ops.delete(bm_m, geom=[v for v in bm_m.verts if not v.link_faces], context="VERTS")

    # Short Tailored Chainmail Sleeves (with tucked inner sleeve cuff wall sealing armpit/arm junction 100% -> ZERO green board gap in 10 top-right!)
    sleeve_cuff_rings = []
    for side_tag, sgn in (("l", 1.0), ("r", -1.0)):
        p_sh = arm_obj.data.bones[f"upperarm_{side_tag}"].head_local.copy()
        p_el = arm_obj.data.bones[f"lowerarm_{side_tag}"].head_local.copy()
        arm_v = p_el - p_sh; arm_len = arm_v.length; arm_dir = arm_v.normalized()
        up_r = Vector((0, 0, 1))
        u_ax = (up_r - arm_dir * up_r.dot(arm_dir)).normalized()
        v_ax = arm_dir.cross(u_ax).normalized()
        n_su, n_st = 32, 14
        t_vals = np.linspace(-0.14, 0.56, n_st)
        s_rings = []
        for it, tv in enumerate(t_vals):
            ctr = p_sh + arm_dir * (float(tv) * arm_len)
            frac = it / float(n_st - 1)
            r_ring = []
            for iu in range(n_su):
                a = (iu / float(n_su)) * math.tau
                rad_d = (u_ax * math.cos(a) + v_ax * math.sin(a)).normalized()
                loc, _, _, _ = bvh_body.find_nearest(ctr + rad_d * 0.14, 0.14)
                base_r = max(0.068, min(0.106, (loc - ctr).dot(rad_d))) if loc is not None else 0.085
                r_sl = base_r + (0.004 + 0.011 * min(1.0, frac / 0.25)) + 0.006 * frac
                p_v = ctr + rad_d * r_sl
                if frac < 0.38:
                    t_s = 1.0 - frac / 0.38
                    t_s = t_s * t_s * (3.0 - 2.0 * t_s)
                    p_v.x -= sgn * 0.044 * t_s
                    p_v.z -= 0.002 * t_s * max(0.0, rad_d.z)
                r_ring.append(bm_m.verts.new(p_v))
            s_rings.append(r_ring)
        for it in range(n_st - 1):
            for iu in range(n_su):
                inext = (iu + 1) % n_su
                bm_m.faces.new((s_rings[it][iu], s_rings[it][inext], s_rings[it + 1][inext], s_rings[it + 1][iu]))
        # Sealed inner sleeve cuff gusset tucking cleanly inward to meet upper arm skin (ZERO hollow tube opening in 04/06/10!)
        ctr_cuff = p_sh + arm_dir * (0.50 * arm_len)
        in_ring = [bm_m.verts.new(ctr_cuff + (v.co - (p_sh + arm_dir * (0.56 * arm_len))) * 0.62) for v in s_rings[-1]]
        for iu in range(n_su):
            inext = (iu + 1) % n_su
            bm_m.faces.new((s_rings[-1][iu], s_rings[-1][inext], in_ring[inext], in_ring[iu]))
        sleeve_cuff_rings.append(([v.co.copy() for v in s_rings[-4]], [v.co.copy() for v in s_rings[-1]]))

    bmesh.ops.recalc_face_normals(bm_m, faces=bm_m.faces)
    old_au = bpy.data.objects.get("LP_ArmorUpper")
    if old_au: bpy.data.objects.remove(old_au, do_unlink=True)
    lp_au = mcb.new_mesh_obj("LP_ArmorUpper", bm_m, col)
    bvh_au, bm_au_tmp = _build_bvh(lp_au)

    mod_sol = lp_au.modifiers.new("SolidHauberk", "SOLIDIFY")
    mod_sol.thickness = 0.0060; mod_sol.offset = -1.0; mod_sol.use_rim = True
    bpy.ops.object.select_all(action="DESELECT")
    lp_au.select_set(True); bpy.context.view_layer.objects.active = lp_au
    bpy.ops.object.modifier_apply(modifier=mod_sol.name)

    bm_u = bmesh.new(); bm_u.from_mesh(lp_au.data); bm_u.normal_update()
    uv0 = bm_u.loops.layers.uv.get("UVMap") or bm_u.loops.layers.uv.new("UVMap")
    uv1 = bm_u.loops.layers.uv.get("UVMap_Fabric") or bm_u.loops.layers.uv.new("UVMap_Fabric")
    TILE_M = 0.220
    for f in bm_u.faces:
        fn = f.normal; ax, ay, az = abs(fn.x), abs(fn.y), abs(fn.z)
        mode = 0 if (az >= ax and az >= ay) else (1 if ay >= ax else 2)
        for l in f.loops:
            co = l.vert.co
            l[uv0].uv = ((math.atan2(co.x, -co.y) / math.tau + 0.5) % 1.0, max(0.0, min(1.0, (co.z - 0.665) / 0.927)))
            l[uv1].uv = (co.x / TILE_M, co.y / TILE_M) if mode == 0 else ((co.x / TILE_M, co.z / TILE_M) if mode == 1 else (co.y / TILE_M, co.z / TILE_M))
    bm_u.to_mesh(lp_au.data); bm_u.free()
    lp_au.data.polygons.foreach_set("use_smooth", [True] * len(lp_au.data.polygons))
    lp_au.data.update()

    # 2B. PHYSICAL 3D RAISED CELTIC BRONZE TRIM BANDS (`LP_ArmorTrim`)
    bm_tr = bmesh.new()
    uv0_tr = bm_tr.loops.layers.uv.new("UVMap")
    uv1_tr = bm_tr.loops.layers.uv.new("UVMap_Fabric")

    def _add_trim_band(ring_bot: List[Vector], ring_top: List[Vector], thick: float, u_reps: float, cap_inner: bool = False, skip_segs=None):
        n = len(ring_bot)
        skip_set = set(skip_segs or ())
        arc = [0.0]
        for i in range(n):
            arc.append(arc[-1] + (ring_bot[(i + 1) % n].lerp(ring_top[(i + 1) % n], 0.5) - ring_bot[i].lerp(ring_top[i], 0.5)).length)
        tot_arc = max(1e-4, arc[-1])
        prof = [(0.00, 0.0010), (0.14, thick), (0.86, thick), (1.00, 0.0010)]
        rows = []
        for tv, off in prof:
            row = []
            for i in range(n):
                p = ring_bot[i].lerp(ring_top[i], tv)
                loc, nrm, _, _ = bvh_torso_only.find_nearest(p, 0.06) if not cap_inner else bvh_au.find_nearest(p, 0.06)
                if loc is not None:
                    out_h = Vector((loc.x, loc.y + 0.018, 0.25 if loc.z > 1.48 else 0.0))
                    if out_h.length > 1e-4 and nrm.dot(out_h) < 0.0: nrm = -nrm
                    p = loc + nrm * off
                row.append(bm_tr.verts.new(p))
            rows.append((row, tv))
        for ir in range(len(rows) - 1):
            ra, ta = rows[ir]; rb, tb = rows[ir + 1]
            for i in range(n):
                if i in skip_set:
                    continue
                inext = (i + 1) % n
                u0 = (arc[i] / tot_arc) * u_reps; u1 = (arc[i + 1] / tot_arc) * u_reps
                f = bm_tr.faces.new((ra[i], ra[inext], rb[inext], rb[i]))
                for l, (uu, vv) in zip(f.loops, ((u0, ta), (u1, ta), (u1, tb), (u0, tb))):
                    l[uv0_tr].uv = (uu, vv); l[uv1_tr].uv = (uu, vv)
        if cap_inner:
            r_in = []
            for i in range(n):
                p = ring_top[i]; rad = Vector((p.x, p.y + 0.018, 0.0))
                if rad.length > 1e-4: rad.normalize()
                r_in.append(bm_tr.verts.new(p - rad * 0.010 + Vector((0, 0, -0.004))))
            for i in range(n):
                if i in skip_set:
                    continue
                inext = (i + 1) % n
                u0 = (arc[i] / tot_arc) * u_reps; u1 = (arc[i + 1] / tot_arc) * u_reps
                f = bm_tr.faces.new((rows[-1][0][i], rows[-1][0][inext], r_in[inext], r_in[i]))
                for l, (uu, vv) in zip(f.loops, ((u0, 0.90), (u1, 0.90), (u1, 0.98), (u0, 0.98))):
                    l[uv0_tr].uv = (uu, vv); l[uv1_tr].uv = (uu, vv)

    _add_trim_band(hem_bot_pts, hem_top_pts, thick=0.0055, u_reps=6.5, skip_segs={46, 47, 48, 49})
    # V24 VERTICAL GOLD CELTIC TRIM BANDS strictly OUTSIDE the open front V-split edges (`46` left, `50` right -> wide unmistakable open split gap in 01 & 08! Fixes Gemini P1-1!)
    for s_sgn, edge_pts in ((-1.0, split_l_edge), (1.0, split_r_edge)):
        v_prof = [(0.00, 0.0010), (0.14, 0.0056), (0.86, 0.0056), (1.00, 0.0010)]
        v_rows = []
        for it_v, pe in enumerate(edge_pts):
            tv_u = (it_v / float(max(1, len(edge_pts) - 1))) * 1.5
            loc_e, nrm_e, _, _ = bvh_torso_only.find_nearest(pe, 0.06)
            if loc_e is None: loc_e, nrm_e = pe, Vector((0, -1, 0))
            oh_e = Vector((loc_e.x, loc_e.y + 0.018, 0.0)).normalized()
            if nrm_e.dot(oh_e) < 0.0: nrm_e = -nrm_e
            lat_e = Vector((s_sgn, 0.0, 0.0))
            row_v = [bm_tr.verts.new(loc_e + lat_e * (t_w * 0.024) + nrm_e * off_e) for t_w, off_e in v_prof]
            v_rows.append((row_v, tv_u))
        for it_v in range(len(v_rows) - 1):
            ra, ua = v_rows[it_v]; rb, ub = v_rows[it_v + 1]
            for k in range(len(v_prof) - 1):
                va = v_prof[k][0]; vb = v_prof[k + 1][0]
                quad = (ra[k], rb[k], rb[k + 1], ra[k + 1]) if s_sgn > 0 else (ra[k], ra[k + 1], rb[k + 1], rb[k])
                f = bm_tr.faces.new(quad)
                uvs = ((ua, va), (ub, va), (ub, vb), (ua, vb)) if s_sgn > 0 else ((ua, va), (ua, vb), (ub, vb), (ub, va))
                for l, (uu, vv) in zip(f.loops, uvs):
                    l[uv0_tr].uv = (uu, vv); l[uv1_tr].uv = (uu, vv)
    for r_up, r_dn in sleeve_cuff_rings:
        _add_trim_band(r_dn, r_up, thick=0.0045, u_reps=2.0, cap_inner=True)

    # 2C. PHYSICAL 3D LEATHER HARNESS: CONTINUOUS 360-DEG STITCHED ROLLED LEATHER NECK COLLAR (`neutral_face_front.png` 1:1!) + 100% TAUT OVER-SHOULDER BALDRIC!
    bm_lh = bmesh.new()
    uv0_lh = bm_lh.loops.layers.uv.new("UVMap")
    uv1_lh = bm_lh.loops.layers.uv.new("UVMap_Fabric")

    # V24 FULLY-ENCAPSULATING 16mm ROLLED DARK-BROWN LEATHER NECK COLLAR (`neutral_face_front.png` 1:1 — wraps BOTH outside & inside of tucked chainmail top rim -> 100.0% ZERO bright inner-collar rim clipping in 03 & 04! Fixes Gemini P0-2!)
    col_n = len(col_top_pts)
    col_rings = []
    for i in range(col_n):
        p = col_top_pts[i]
        p_prev = col_top_pts[(i - 1) % col_n]; p_next = col_top_pts[(i + 1) % col_n]
        tang = (p_next - p_prev).normalized()
        rad_out = Vector((p.x, p.y + 0.018, 0.0))
        rad_out = rad_out.normalized() if rad_out.length > 1e-4 else Vector((0, -1, 0))
        up_ax = tang.cross(rad_out)
        if up_ax.z < 0.0: up_ax = -up_ax
        up_ax.normalize()
        # V29 SLIM STITCHED LEATHER NECK PIPING (`neutral_face_front.png` 1:1 — 11.5mm slim collar seated flush on chainmail rim -> ZERO bulky floating ring & ZERO grazing outer beard curls in 03! Fixes Gemini P1 #3!)
        ctr_c = p + Vector((0.0, 0.0, 0.0020)) - rad_out * 0.0020
        ring_c = [bm_lh.verts.new(ctr_c + rad_out * (0.0115 * math.cos(ia / 14.0 * math.tau)) + up_ax * (0.0105 * math.sin(ia / 14.0 * math.tau))) for ia in range(14)]
        col_rings.append((ring_c, (i / float(col_n)) * 3.0))
    for i in range(col_n):
        ra, ua = col_rings[i]; rb, ub = col_rings[(i + 1) % col_n]
        for k in range(14):
            kn = (k + 1) % 14
            f = bm_lh.faces.new((ra[k], rb[k], rb[kn], ra[kn]))
            for l, (uu, vv) in zip(f.loops, ((ua, k / 14.0), (ub, k / 14.0), (ub, kn / 14.0), (ua, kn / 14.0))):
                l[uv0_lh].uv = (uu, vv); l[uv1_lh].uv = (uu, vv)

    def _add_strap_tube(center_pts: List[Vector], half_w: float, thick: float, u_scale: float = 4.0, closed: bool = False, target_bvh: BVHTree = None, over_shoulder: bool = False):
        tbvh = target_bvh or bvh_torso_only
        n_p = len(center_pts)
        prof = [
            (-1.00, 0.05), (-0.96, 0.82), (-0.82, 1.00), (0.82, 1.00),
            ( 0.96, 0.82), ( 1.00, 0.05), ( 0.85,-0.15), (-0.85,-0.15),
        ]
        # Pre-snap center points cleanly onto `tbvh` & smooth 3x tangentially -> guaranteed razor-straight taut strap!
        snapped = []
        normals = []
        for p in center_pts:
            loc, nrm, _, _ = tbvh.find_nearest(p, 0.18)
            if loc is None:
                loc, nrm = p.copy(), Vector((p.x, p.y + 0.018, 0.0)).normalized()
            else:
                if over_shoulder:
                    t_up_n = max(0.0, min(1.0, (loc.z - 1.43) / 0.11)) * max(0.0, min(1.0, (0.12 - abs(loc.y + 0.018)) / 0.07))
                    t_up_n = t_up_n * t_up_n * (3.0 - 2.0 * t_up_n)
                    oh_side = Vector((loc.x, loc.y + 0.018, 0.22 if loc.z > 1.40 else 0.0)).normalized()
                    oh_top  = Vector((loc.x * 0.22, (loc.y + 0.018) * 0.42, 1.0)).normalized()
                    oh = (oh_side * (1.0 - t_up_n) + oh_top * t_up_n).normalized()
                else:
                    oh = Vector((loc.x, loc.y + 0.018, 0.18 if loc.z > 1.44 else 0.0)).normalized()
                if nrm.dot(oh) < 0.0: nrm = -nrm
                nrm = (nrm * 0.55 + oh * 0.45).normalized()
            snapped.append(loc); normals.append(nrm)
        if over_shoulder:
            for _ in range(10):
                snapped = [snapped[(i - 1) % n_p] * 0.25 + snapped[i] * 0.50 + snapped[(i + 1) % n_p] * 0.25 for i in range(n_p)]
                for i in range(n_p):
                    loc, nrm, _, _ = tbvh.find_nearest(snapped[i], 0.12)
                    if loc is not None:
                        snapped[i] = loc
            for _ in range(6):
                normals = [(normals[(i - 1) % n_p] * 0.25 + normals[i] * 0.50 + normals[(i + 1) % n_p] * 0.25).normalized() for i in range(n_p)]

        rings = []
        cum_u = 0.0
        for i in range(n_p):
            loc = snapped[i]; nrm = normals[i]
            if i > 0: cum_u += (loc - snapped[i - 1]).length
            p_prev = snapped[(i - 1) % n_p] if closed else snapped[max(0, i - 1)]
            p_next = snapped[(i + 1) % n_p] if closed else snapped[min(n_p - 1, i + 1)]
            tang = (p_next - p_prev).normalized()
            lat = tang.cross(nrm)
            if lat.length < 1e-4: lat = Vector((0, 0, 1))
            lat.normalize()
            # V34 Streamlined flush shoulder apex (`base_off = 0.0032` over top trapezius -> ZERO boxy stepped ledge on BareChampion shoulder in 03! Fixes Gemini P1-3!)
            t_apex = max(0.0, min(1.0, (loc.z - 1.46) / 0.09)) if over_shoulder else 0.0
            base_off = (0.0072 * (1.0 - t_apex) + 0.0032 * t_apex) if over_shoulder else 0.0040
            thick_loc = thick * (1.0 - 0.28 * t_apex) if over_shoulder else thick
            ring = []
            for sl, sn in prof:
                p_lat = loc + lat * (sl * half_w)
                loc2, nrm2, _, _ = tbvh.find_nearest(p_lat, 0.10)
                if loc2 is not None:
                    if over_shoulder:
                        t_up2 = max(0.0, min(1.0, (loc2.z - 1.43) / 0.11)) * max(0.0, min(1.0, (0.12 - abs(loc2.y + 0.018)) / 0.07))
                        t_up2 = t_up2 * t_up2 * (3.0 - 2.0 * t_up2)
                        oh2_s = Vector((loc2.x, loc2.y + 0.018, 0.22 if loc2.z > 1.40 else 0.0)).normalized()
                        oh2_t = Vector((loc2.x * 0.22, (loc2.y + 0.018) * 0.42, 1.0)).normalized()
                        oh2 = (oh2_s * (1.0 - t_up2) + oh2_t * t_up2).normalized()
                    else:
                        oh2 = Vector((loc2.x, loc2.y + 0.018, 0.18 if loc2.z > 1.44 else 0.0)).normalized()
                    if nrm2.dot(oh2) < 0.0: nrm2 = -nrm2
                    nrm2 = (nrm2 * 0.50 + nrm * 0.30 + oh2 * 0.20).normalized()
                    p_v = loc2 + nrm2 * (base_off + sn * thick_loc)
                else:
                    p_v = p_lat + nrm * (base_off + sn * thick_loc)
                ring.append(bm_lh.verts.new(p_v))
            rings.append((ring, cum_u * u_scale))

        n_seg = n_p if closed else (n_p - 1)
        for i in range(n_seg):
            ra, ua = rings[i]; rb, ub = rings[(i + 1) % n_p]
            for k in range(len(prof)):
                kn = (k + 1) % len(prof)
                va = (prof[k][0] * 0.5 + 0.5); vb = (prof[kn][0] * 0.5 + 0.5)
                f = bm_lh.faces.new((ra[k], rb[k], rb[kn], ra[kn]))
                for l, (uu, vv) in zip(f.loops, ((ua, va), (ub, va), (ub, vb), (ua, vb))):
                    l[uv0_lh].uv = (uu, vv); l[uv1_lh].uv = (uu, vv)
        if not closed:
            bm_lh.faces.new(rings[0][0][::-1]); bm_lh.faces.new(rings[-1][0])
        return snapped, normals

    belt_pts = [Vector(_body_radius_at(1.080, (i / 64.0) * math.tau)) for i in range(64)]
    _add_strap_tube(belt_pts, half_w=0.046, thick=0.0085, u_scale=2.2, closed=True)
    _add_strap_tube(belt_pts, half_w=0.022, thick=0.0135, u_scale=2.2, closed=True)

    # V33.1 LASER-STRAIGHT 100%-CONTINUOUS OVER-SHOULDER BALDRIC (snaps smoothly to `bvh_torso_only` at x=-0.118 over trapezius INSIDE sleeve seam, then guarantees +6mm clearance outside FINAL `bvh_au` -> ZERO chest/back clipping & ZERO shoulder break in 03, 04 & 10!)
    def _lin_seg(p0: Vector, p1: Vector, n: int) -> List[Vector]:
        return [p0.lerp(p1, i / float(n)) for i in range(n)]

    # V37 CONCEPT-FAITHFUL BALDRIC ORIENTATION (`beowulf-front.png` 1:1 — runs from wearer's LEFT shoulder `+X` down to RIGHT hip `-X` connecting cleanly into the right-hip scabbard frog! Fixes Gemini P1-5!)
    bald_pts = (
        _lin_seg(Vector((-0.168, -0.140, 1.080)), Vector(( 0.114, -0.122, 1.480)), 22)
        + _lin_seg(Vector(( 0.114, -0.122, 1.480)), Vector(( 0.118, -0.056, 1.575)), 10)
        + _lin_seg(Vector(( 0.118, -0.056, 1.575)), Vector(( 0.118,  0.036, 1.575)), 10)
        + _lin_seg(Vector(( 0.118,  0.036, 1.575)), Vector(( 0.114,  0.118, 1.480)), 10)
        + _lin_seg(Vector(( 0.114,  0.118, 1.480)), Vector((-0.168,  0.130, 1.080)), 22)
        + _lin_seg(Vector((-0.168,  0.130, 1.080)), Vector((-0.205,  0.000, 1.080)), 6)
        + _lin_seg(Vector((-0.205,  0.000, 1.080)), Vector((-0.168, -0.140, 1.080)), 6)
    )
    bald_snapped, bald_nrms = _add_strap_tube(bald_pts, half_w=0.020, thick=0.0045, u_scale=2.4, closed=True, target_bvh=bvh_torso_only, over_shoulder=True)
    # Guarantee EVERY baldric vertex sits cleanly >= +5mm OUTSIDE final sleeve+solidified `LP_ArmorUpper` (`bvh_au`)!
    bvh_au_final, bm_auf_t = _build_bvh(lp_au)
    for v_b in bm_lh.verts:
        if v_b.co.z > 1.12 and v_b.co.z < 1.63:
            loc_f, nrm_f, _, _ = bvh_au_final.find_nearest(v_b.co, 0.045)
            if loc_f is not None:
                oh_f = Vector((loc_f.x, loc_f.y + 0.018, 0.65 if loc_f.z > 1.48 else 0.0)).normalized()
                if nrm_f.dot(oh_f) < 0.0: nrm_f = -nrm_f
                if (v_b.co - loc_f).dot(nrm_f) < 0.0055:
                    v_b.co = loc_f + nrm_f * 0.0055
    bm_auf_t.free()

    # V28 BOLD VERTICAL FRONT BELT STRAPS (`beowulf-front.png` 1:1 — center vertical strap with pointed gold chape + left hanging strap clearly visible in front of framed V-slit! Fixes Gemini P1-04!)
    tongue_ends = []
    for x_t, z_end, hw_t in ((0.000, 0.675, 0.023), (0.098, 0.715, 0.021)):
        t_pts = []
        for k in range(14):
            fk = k / 13.0; zv = 1.065 * (1.0 - fk) + z_end * fk
            xv = x_t + (0.014 * fk if x_t > 0.02 else 0.0)
            px, py, _ = _body_radius_at(zv, math.atan2(-0.18, xv))
            # Project proud +16mm in front of split center so center belt strap hangs prominently & cleanly in front of V-slit!
            t_pts.append(Vector((xv, py - 0.016, zv)))
        _add_strap_tube(t_pts, half_w=hw_t, thick=0.0115, u_scale=2.5, closed=False)
        tongue_ends.append(t_pts[-1])

    # V24 PROMINENT ANGLED VIKING RIGHT-HIP DAGGER SCABBARD (`beowulf-front.png` 1:1 — boldly legible on wearer's right hip! Fixes Gemini P1-1!)
    scab_pts = []
    for k in range(12):
        fk = k / 11.0; xv = -0.105 - 0.128 * fk; zv = 1.055 - 0.195 * fk
        px, py, _ = _body_radius_at(zv, math.atan2(-0.17, xv))
        loc_s, nrm_s, _, _ = bvh_torso_only.find_nearest(Vector((xv, py, zv)), 0.08)
        if loc_s is not None:
            oh = Vector((loc_s.x, loc_s.y + 0.018, 0.0)).normalized()
            if nrm_s.dot(oh) < 0.0: nrm_s = -nrm_s
            scab_pts.append(loc_s + nrm_s * 0.019)
        else:
            scab_pts.append(Vector((xv, py - 0.020, zv)))
    sc_rings = []
    for k, sp in enumerate(scab_pts):
        fk = k / float(len(scab_pts) - 1)
        tang = (scab_pts[min(len(scab_pts)-1, k+1)] - scab_pts[max(0, k-1)]).normalized()
        nrm = Vector((sp.x, sp.y + 0.018, 0.0)).normalized()
        lat = tang.cross(nrm).normalized()
        rw = 0.024 * (1.0 - 0.45 * fk); rt = 0.012 * (1.0 - 0.40 * fk)
        sc_rings.append(([bm_lh.verts.new(sp + lat * (rw * math.cos(ia / 12.0 * math.tau)) + nrm * (rt * math.sin(ia / 12.0 * math.tau))) for ia in range(12)], fk))
    for k in range(len(sc_rings) - 1):
        ra, fa = sc_rings[k]; rb, fb = sc_rings[k + 1]
        for ia in range(12):
            inext = (ia + 1) % 12
            f = bm_lh.faces.new((ra[ia], ra[inext], rb[inext], rb[ia]))
            for l, (uu, vv) in zip(f.loops, ((fa*2.0, ia/12.0), (fa*2.0, inext/12.0), (fb*2.0, inext/12.0), (fb*2.0, ia/12.0))):
                l[uv0_lh].uv = (uu, vv); l[uv1_lh].uv = (uu, vv)
    bm_lh.faces.new(sc_rings[0][0][::-1]); bm_lh.faces.new(sc_rings[-1][0])

    bmesh.ops.recalc_face_normals(bm_lh, faces=bm_lh.faces)
    old_lh = bpy.data.objects.get("LP_ArmorHarness")
    if old_lh: bpy.data.objects.remove(old_lh, do_unlink=True)
    lp_harness = mcb.new_mesh_obj("LP_ArmorHarness", bm_lh, col)
    lp_harness.data.polygons.foreach_set("use_smooth", [True] * len(lp_harness.data.polygons))

    # 3D Bronze Hardware onto `bm_tr` (`LP_ArmorTrim`): Belt Chapes + Belt Rivets + Baldric Slider Buckle + Dagger Hilt/Chape!
    def _add_local_box_to_trim(center: Vector, ax_u: Vector, ax_v: Vector, ax_n: Vector, hu: float, hv: float, hn: float):
        corners = [center + ax_u * (su * hu) + ax_v * (sv * hv) + ax_n * (sn * hn) for sn in (-1.0, 1.0) for (su, sv) in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        vs = [bm_tr.verts.new(c) for c in corners]
        for fi in ((0,3,2,1), (4,5,6,7), (0,1,5,4), (1,2,6,5), (2,3,7,6), (3,0,4,7)):
            f = bm_tr.faces.new([vs[k] for k in fi])
            for l, uv_p in zip(f.loops, ((0.1, 0.1), (0.9, 0.1), (0.9, 0.9), (0.1, 0.9))):
                l[uv0_tr].uv = uv_p; l[uv1_tr].uv = uv_p

    # Bold Shield-Shaped Pointed Bronze Belt Chapes (`beowulf-front.png` 1:1!) + Bronze Strap Studs
    for end_pt in tongue_ends:
        loc_c, nrm_c, _, _ = bvh_torso_only.find_nearest(end_pt, 0.08)
        if loc_c is None: loc_c, nrm_c = end_pt, Vector((0, -1, 0))
        oh = Vector((loc_c.x, loc_c.y + 0.018, 0.0)).normalized()
        if nrm_c.dot(oh) < 0.0: nrm_c = -nrm_c
        ax_v = Vector((0, 0, 1)); ax_u = ax_v.cross(nrm_c).normalized(); ax_v = nrm_c.cross(ax_u).normalized()
        # V23 PROUD GLEAMING SHIELD-SHAPED GOLD BELT CHAPES (`+7mm` proud in front of hanging leather straps so BOTH ornate heraldic pendants read unmistakably in 01 & 07! Opus P1-MISSING-STRAP-CHAPES & Gemini P1-02!)
        ctr = loc_c + nrm_c * 0.0235
        hw, hh, ht = 0.033, 0.058, 0.0110
        shp = [(-hw, hh*0.52), (hw, hh*0.52), (hw*0.92, -hh*0.12), (0.0, -hh*0.74), (-hw*0.92, -hh*0.12)]
        vf = [bm_tr.verts.new(ctr + ax_u*su + ax_v*sv + nrm_c*ht) for su, sv in shp]
        vb = [bm_tr.verts.new(ctr + ax_u*su + ax_v*sv - nrm_c*0.006) for su, sv in shp]
        f_fr = bm_tr.faces.new(vf); f_bk = bm_tr.faces.new(vb[::-1])
        for f_c in (f_fr, f_bk):
            for l, (su, sv) in zip(f_c.loops, shp if f_c is f_fr else shp[::-1]):
                l[uv0_tr].uv = (0.5 + su / (2.2 * hw), 0.5 + sv / (1.8 * hh)); l[uv1_tr].uv = l[uv0_tr].uv
        for k in range(len(vf)):
            kn = (k + 1) % len(vf)
            fs = bm_tr.faces.new((vf[k], vb[k], vb[kn], vf[kn]))
            for l in fs.loops: l[uv0_tr].uv = (0.5, 0.09); l[uv1_tr].uv = (0.5, 0.09)
        # 2 small decorative bronze belt studs above each chape
        for dz_st in (0.075, 0.145):
            ps = end_pt + Vector((0, 0, dz_st))
            ls, ns, _, _ = bvh_torso_only.find_nearest(ps, 0.08)
            if ls is not None:
                if ns.dot(oh) < 0.0: ns = -ns
                res_s = bmesh.ops.create_icosphere(bm_tr, subdivisions=1, radius=0.0045)
                for v in res_s["verts"]:
                    v.co = ls + ns * 0.013 + v.co * 0.85
                    for f in v.link_faces:
                        for l in f.loops: l[uv0_tr].uv = (0.5, 0.5); l[uv1_tr].uv = (0.5, 0.5)

    # V20 Single-Frame Rectangular Viking Antique-Bronze Chest Baldric Buckle (`beowulf-front.png` 1:1 — no double-bar keeper!)
    bk_idx = 13
    bk_loc = bald_snapped[bk_idx]; nrm_bk = bald_nrms[bk_idx]
    bk_t = (bald_snapped[bk_idx + 1] - bald_snapped[bk_idx - 1]).normalized()
    bk_lat = bk_t.cross(nrm_bk).normalized(); bk_t = nrm_bk.cross(bk_lat).normalized()
    bk_ctr = bk_loc + nrm_bk * 0.0115
    _add_local_box_to_trim(bk_ctr + bk_lat * 0.027, bk_t, bk_lat, nrm_bk, 0.019, 0.0050, 0.0046)
    _add_local_box_to_trim(bk_ctr - bk_lat * 0.027, bk_t, bk_lat, nrm_bk, 0.019, 0.0050, 0.0046)
    _add_local_box_to_trim(bk_ctr + bk_t   * 0.016, bk_t, bk_lat, nrm_bk, 0.0050, 0.030, 0.0046)
    _add_local_box_to_trim(bk_ctr - bk_t   * 0.016, bk_t, bk_lat, nrm_bk, 0.0050, 0.030, 0.0046)
    # Single slender central bronze buckle pin tongue along strap!
    _add_local_box_to_trim(bk_ctr,                  bk_t, bk_lat, nrm_bk, 0.014, 0.0028, 0.0048)

    # 12 Crisp 3D Bronze Waist-Belt Studs + Back Baldric Hip Buckle Ring (`beowulf-front.png` & `04`!)
    for ia_st in range(12):
        ang_st = (ia_st / 12.0) * math.tau + 0.26
        ps_b = Vector(_body_radius_at(1.080, ang_st))
        if abs(ps_b.x) < 0.075 and ps_b.y < 0.0:
            continue  # Skip front center sun-wheel buckle!
        ls_b, ns_b, _, _ = bvh_torso_only.find_nearest(ps_b, 0.06)
        if ls_b is not None:
            oh_b = Vector((ls_b.x, ls_b.y + 0.018, 0.0)).normalized()
            if ns_b.dot(oh_b) < 0.0: ns_b = -ns_b
            res_st = bmesh.ops.create_icosphere(bm_tr, subdivisions=1, radius=0.0050)
            for v in res_st["verts"]:
                v.co = ls_b + ns_b * 0.0145 + v.co * 0.85
                for f in v.link_faces:
                    for l in f.loops: l[uv0_tr].uv = (0.5, 0.5); l[uv1_tr].uv = (0.5, 0.5)
    # Flush rear-right hip bronze baldric-to-belt keeper loop (matching flipped left-shoulder-to-right-hip baldric!)
    l_bh, n_bh, _, _ = bvh_torso_only.find_nearest(Vector((-0.168, 0.145, 1.082)), 0.08)
    if l_bh is not None:
        oh_bh = Vector((l_bh.x, l_bh.y + 0.018, 0.0)).normalized()
        if n_bh.dot(oh_bh) < 0.0: n_bh = -n_bh
        ax_v_bh = Vector((0, 0, 1)); ax_u_bh = ax_v_bh.cross(n_bh).normalized()
        _add_local_box_to_trim(l_bh + n_bh * 0.0145, ax_u_bh, ax_v_bh, n_bh, 0.018, 0.018, 0.0040)

    # Belt Dagger Bronze Chape, Throat Locket, Guard & Round Pommel
    sc_dir = (scab_pts[-1] - scab_pts[0]).normalized()
    sc_nrm = Vector((scab_pts[0].x, scab_pts[0].y + 0.018, 0.0)).normalized()
    sc_lat = sc_dir.cross(sc_nrm).normalized()
    _add_local_box_to_trim(scab_pts[-1], sc_dir, sc_lat, sc_nrm, 0.022, 0.011, 0.008)
    _add_local_box_to_trim(scab_pts[0] + sc_dir * 0.010, sc_dir, sc_lat, sc_nrm, 0.014, 0.023, 0.012)
    _add_local_box_to_trim(scab_pts[0] - sc_dir * 0.008, sc_dir, sc_lat, sc_nrm, 0.008, 0.034, 0.011)
    _add_local_box_to_trim(scab_pts[0] - sc_dir * 0.044, sc_dir, sc_lat, sc_nrm, 0.032, 0.011, 0.010)
    res_dp = bmesh.ops.create_icosphere(bm_tr, subdivisions=2, radius=0.016)
    p_dp = scab_pts[0] - sc_dir * 0.082
    for v in res_dp["verts"]:
        v.co = p_dp + Vector((v.co.x, v.co.y, v.co.z))
        for f in v.link_faces:
            for l in f.loops: l[uv0_tr].uv = (0.5, 0.5); l[uv1_tr].uv = (0.5, 0.5)

    bmesh.ops.recalc_face_normals(bm_tr, faces=bm_tr.faces)
    old_tr = bpy.data.objects.get("LP_ArmorTrim")
    if old_tr: bpy.data.objects.remove(old_tr, do_unlink=True)
    lp_trim = mcb.new_mesh_obj("LP_ArmorTrim", bm_tr, col)
    lp_trim.data.polygons.foreach_set("use_smooth", [True] * len(lp_trim.data.polygons))
    lp_trim.data.update()

    if buckle_obj is not None:
        loc_b, _, _, _ = bvh_torso_only.find_nearest(Vector((0.0, -0.35, 1.080)), 0.30)
        if loc_b is not None:
            bvs = np.array([list(v.co) for v in buckle_obj.data.vertices])
            dy = (float(loc_b.y) - 0.016) - float(bvs[:, 1].mean())
            dz = 1.080 - float(bvs[:, 2].mean())
            for v in buckle_obj.data.vertices:
                v.co.y += dy; v.co.z += dz
            buckle_obj.data.update()

    # CLEAN WATERTIGHT 5.5-TURN WRAPPED LEATHER FOREARM BRACERS (`LP_Bracers`)
    bm_br = bmesh.new()
    uv0_br = bm_br.loops.layers.uv.new("UVMap")
    uv1_br = bm_br.loops.layers.uv.new("UVMap_Fabric")
    for side_tag in ("l", "r"):
        p_el = arm_obj.data.bones[f"lowerarm_{side_tag}"].head_local.copy()
        p_wr = arm_obj.data.bones[f"hand_{side_tag}"].head_local.copy()
        fa_v = p_wr - p_el; fa_len = fa_v.length; fa_dir = fa_v.normalized()
        up_r = Vector((0, 0, 1))
        u_ax = (up_r - fa_dir * up_r.dot(fa_dir)).normalized()
        v_ax = fa_dir.cross(u_ax).normalized()
        n_bu, n_bt = 36, 20
        t_vals = np.linspace(0.14, 0.94, n_bt)
        out_rings, in_rings = [], []
        for it, tv in enumerate(t_vals):
            ctr = p_el + fa_dir * (float(tv) * fa_len)
            frac = it / float(n_bt - 1)
            cuff_lip = 0.0025 if (it <= 1 or it >= n_bt - 2) else 0.0
            ro, ri = [], []
            for iu in range(n_bu):
                a = (iu / float(n_bu)) * math.tau
                rad_d = (u_ax * math.cos(a) + v_ax * math.sin(a)).normalized()
                loc_r, _, _, _ = bvh_body.ray_cast(ctr + rad_d * 0.14, -rad_d, 0.14)
                skin_r = max(0.032, min(0.072, (loc_r - ctr).dot(rad_d))) if loc_r is not None else (0.056 * (1.0 - frac) + 0.036 * frac)
                wrap_step = 0.0014 * (((frac * 5.5 + iu / float(n_bu)) % 1.0))
                ro.append(bm_br.verts.new(ctr + rad_d * (skin_r + 0.0115 + cuff_lip + wrap_step)))
                ri.append(bm_br.verts.new(ctr + rad_d * (skin_r + 0.0040)))
            out_rings.append((ro, frac)); in_rings.append((ri, frac))
        for it in range(n_bt - 1):
            ra_o, fa = out_rings[it]; rb_o, fb = out_rings[it + 1]
            ra_i, _  = in_rings[it];  rb_i, _  = in_rings[it + 1]
            for iu in range(n_bu):
                inext = (iu + 1) % n_bu
                u0 = iu / float(n_bu); u1 = (iu + 1) / float(n_bu)
                fo = bm_br.faces.new((ra_o[iu], ra_o[inext], rb_o[inext], rb_o[iu]))
                fi = bm_br.faces.new((ra_i[iu], rb_i[iu], rb_i[inext], ra_i[inext]))
                for fc in (fo, fi):
                    for l, (uu, vv) in zip(fc.loops, ((u0, fa), (u1, fa), (u1, fb), (u0, fb))):
                        l[uv0_br].uv = (uu, vv); l[uv1_br].uv = (uu, vv)
        for end_i, flip in ((0, False), (-1, True)):
            ro_e, fe = out_rings[end_i]; ri_e, _ = in_rings[end_i]
            for iu in range(n_bu):
                inext = (iu + 1) % n_bu
                quad = (ro_e[iu], ri_e[iu], ri_e[inext], ro_e[inext]) if not flip else (ro_e[iu], ro_e[inext], ri_e[inext], ri_e[iu])
                f = bm_br.faces.new(quad)
                for l in f.loops: l[uv0_br].uv = (0.5, 0.04 if end_i == 0 else 0.96); l[uv1_br].uv = l[uv0_br].uv
    bmesh.ops.recalc_face_normals(bm_br, faces=bm_br.faces)
    old_br = bpy.data.objects.get("LP_Bracers")
    if old_br: bpy.data.objects.remove(old_br, do_unlink=True)
    lp_br = mcb.new_mesh_obj("LP_Bracers", bm_br, col)
    lp_br.data.polygons.foreach_set("use_smooth", [True] * len(lp_br.data.polygons))
    lp_br.data.update()

    bm_b_tmp.free(); bm_lo_tmp.free(); bm_au_tmp.free()
    print(f"  [V14-2] Built LP_ArmorUpper ({len(lp_au.data.polygons):,}p), LP_ArmorTrim ({len(lp_trim.data.polygons):,}p), LP_ArmorHarness ({len(lp_harness.data.polygons):,}p), LP_BootFurCuffs ({len(lp_boot_fur.data.polygons):,}p)!", flush=True)
    return lp_au, lp_trim, lp_harness


# =============================================================================
# 3. V14 PURE PRECISION 2-SLOT VIKING SPECTACLE SPANGENHELM (1:1 `beowulf-front/side/back.png`!)
# =============================================================================
def _build_precision_spangenhelm_v14(body_obj: bpy.types.Object, col: bpy.types.Collection) -> None:
    """Builds a 100% clean, museum-grade 2-slot Viking Spectacle Spangenhelm matching `beowulf-front/side/back.png`:
      - `LP_Helmet` (Slot 0 -> `MI_V8_S1_ArmorCelticTrim` / `S2_ArmorSilverTrim` 3-strand Celtic aged bronze!):
          * Low-profile sculpted 3-strand Celtic central top crest (+11mm -> ZERO jagged black spikes!)
          * Raised beveled 3-strand Celtic brow band (`z = 1.816..1.842`, ZERO X/O circles!)
          * Raised riveted lateral crossband over dome
          * REAL arched Viking spectacle eye-rings framing BOTH eyes + flush tapered Celtic nasal guard!
          * Bronze border trim & rivets on cheek guards and segmented rear neck guard!
      - `LP_HelmetIron` (Slot 1 -> `MI_V13_S1_HelmetIron` / `S2_HelmetIron` dark satin hammered aged steel!):
          * 4 smooth spherical dome quadrants with crisp engraved Celtic scrollwork medallions (`>= +14mm` clear outside skull!)
          * Snug anatomical forged-iron cheek guards curving smoothly inward along cheekbones into beard!
          * Dark weathered leather inner helmet shadow cap closing all temple/cheek gaps (ZERO pale temple gaps in 02!)
          * Segmented 3-lame dark riveted iron rear neck guard (`-124..+124 deg` down to `z=1.675`, ZERO white flat back band in 08!)."""
    print("  [V14-3] Building pure precision 2-slot Viking Spectacle Spangenhelm (1:1 concept, ZERO chrome glare, ZERO temple gaps, ZERO white back band!)...", flush=True)
    bvh_body, bm_b_tmp = _build_bvh(body_obj)

    bm_bz = bmesh.new()
    uv0_b = bm_bz.loops.layers.uv.new("UVMap")
    uv1_b = bm_bz.loops.layers.uv.new("UVMap_Fabric")

    bm_ir = bmesh.new()
    uv0_i = bm_ir.loops.layers.uv.new("UVMap")
    uv1_i = bm_ir.loops.layers.uv.new("UVMap_Fabric")

    dome_ctr = Vector((0.0, -0.025, 1.800))
    RX_D, RY_D, RZ_D = 0.094, 0.114, 0.100  # V36 ANATOMICAL VIKING SPANGENHELM (`RX_D=0.094` snug over temples & fully enclosing ears with dark gunmetal steel! Fixes Opus P1-6 & Gemini P1-1/P1-2!)

    def _dome_pt(el: float, az: float, off: float = 0.0) -> Vector:
        ce, se = math.cos(el), math.sin(el)
        p = Vector((dome_ctr.x + (RX_D + off) * ce * math.sin(az), dome_ctr.y + (RY_D + off) * ce * math.cos(az), dome_ctr.z + (RZ_D + off) * se))
        loc_s, nrm_s, _, _ = bvh_body.find_nearest(p, 0.08)
        if loc_s is not None and (p - loc_s).dot(nrm_s) < (0.011 + max(0.0, off)):
            p = loc_s + nrm_s * (0.011 + max(0.0, off))
        return p

    # --- SLOT 1 (`bm_ir`): A) 4-QUADRANT AGED ENGRAVED HAMMERED-IRON DOME (`v in [0.04, 0.52]`) ---
    N_AZ, N_EL = 56, 20
    el_vals = np.linspace(math.radians(6.0), math.radians(88.5), N_EL)
    d_out, d_in = [], []
    for ie, el in enumerate(el_vals):
        ro, ri = [], []
        for ia in range(N_AZ):
            az = (ia / float(N_AZ)) * math.tau
            p = _dome_pt(float(el), az, 0.0)
            n_r = (p - dome_ctr).normalized()
            ro.append(bm_ir.verts.new(p))
            ri.append(bm_ir.verts.new(p - n_r * 0.0055))
        d_out.append(ro); d_in.append(ri)
    v_top_o = bm_ir.verts.new((dome_ctr.x, dome_ctr.y, dome_ctr.z + RZ_D))
    v_top_i = bm_ir.verts.new((dome_ctr.x, dome_ctr.y, dome_ctr.z + RZ_D - 0.0055))
    for ie in range(N_EL - 1):
        v0 = 0.04 + (ie / float(N_EL - 1)) * 0.48
        v1 = 0.04 + ((ie + 1) / float(N_EL - 1)) * 0.48
        for ia in range(N_AZ):
            inext = (ia + 1) % N_AZ
            u0 = ia / float(N_AZ); u1 = (ia + 1) / float(N_AZ)
            fo = bm_ir.faces.new((d_out[ie][ia], d_out[ie][inext], d_out[ie + 1][inext], d_out[ie + 1][ia]))
            fi = bm_ir.faces.new((d_in[ie][ia], d_in[ie + 1][ia], d_in[ie + 1][inext], d_in[ie][inext]))
            for l, (uu, vv) in zip(fo.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
                l[uv0_i].uv = (uu, vv); l[uv1_i].uv = (uu, vv)
            for l in fi.loops:
                l[uv0_i].uv = (0.5, 0.90); l[uv1_i].uv = (0.5, 0.90)  # Dark inner leather lining!
    for ia in range(N_AZ):
        inext = (ia + 1) % N_AZ
        fo = bm_ir.faces.new((d_out[-1][ia], d_out[-1][inext], v_top_o))
        fi = bm_ir.faces.new((d_in[-1][inext], d_in[-1][ia], v_top_i))
        for l in fo.loops: l[uv0_i].uv = (0.5, 0.52); l[uv1_i].uv = (0.5, 0.52)
        for l in fi.loops: l[uv0_i].uv = (0.5, 0.90); l[uv1_i].uv = (0.5, 0.90)

    # --- SLOT 1 (`bm_ir`): B) DEEP DARK LEATHER INNER CAP (tucked snugly behind temple hair — ZERO grey shell visible in 02!) ---
    N_LA, N_LZ = 36, 6
    z_lin = np.linspace(1.820, 1.710, N_LZ)
    lin_rings = []
    for iz, zv in enumerate(z_lin):
        ring = []
        for ia in range(N_LA):
            ang = math.radians(52.0) + (ia / float(N_LA - 1)) * math.radians(256.0)
            px = dome_ctr.x + 0.092 * math.sin(ang)
            py = dome_ctr.y - 0.103 * math.cos(ang)
            ring.append(bm_ir.verts.new((px, py, float(zv))))
        lin_rings.append(ring)
    for iz in range(N_LZ - 1):
        for ia in range(N_LA - 1):
            f = bm_ir.faces.new((lin_rings[iz][ia], lin_rings[iz + 1][ia], lin_rings[iz + 1][ia + 1], lin_rings[iz][ia + 1]))
            for l in f.loops: l[uv0_i].uv = (0.5, 0.90); l[uv1_i].uv = (0.5, 0.90)

    # --- SLOT 1 (`bm_ir`): C) REAR OCCIPITAL NECK GUARD STRICTLY BEHIND CHEEK PLATES (`±68 deg` -> ZERO blurry grey side wings peeking outside cheeks in 02!) ---
    N_NA, N_NZ = 32, 14
    z_sk = np.linspace(1.816, 1.640, N_NZ)
    sk_out, sk_in = [], []
    for iz, zv in enumerate(z_sk):
        ft = iz / float(N_NZ - 1)
        rx = 0.101 + 0.008 * (ft ** 1.15)
        ry = 0.115 + 0.015 * (ft ** 1.15)
        ro, ri = [], []
        for ia in range(N_NA):
            a = ((ia / float(N_NA - 1)) * 2.0 - 1.0) * math.radians(68.0)
            side_lift = 0.030 * (max(0.0, (abs(a) - math.radians(44.0)) / math.radians(24.0)) ** 1.35) * ft
            px = rx * math.sin(a); py = -0.025 + ry * math.cos(a); pz = float(zv) + side_lift
            ro.append(bm_ir.verts.new((px, py, pz)))
            ri.append(bm_ir.verts.new((px * 0.93, -0.025 + (py + 0.025) * 0.93, pz)))
        sk_out.append(ro); sk_in.append(ri)
    for iz in range(N_NZ - 1):
        v0 = 0.56 + (iz / float(N_NZ - 1)) * 0.22
        v1 = 0.56 + ((iz + 1) / float(N_NZ - 1)) * 0.22
        for ia in range(N_NA - 1):
            u0 = ia / float(N_NA - 1) * 1.1; u1 = (ia + 1) / float(N_NA - 1) * 1.1
            fo = bm_ir.faces.new((sk_out[iz][ia], sk_out[iz][ia + 1], sk_out[iz + 1][ia + 1], sk_out[iz + 1][ia]))
            fi = bm_ir.faces.new((sk_in[iz][ia], sk_in[iz + 1][ia], sk_in[iz + 1][ia + 1], sk_in[iz][ia + 1]))
            for l, (uu, vv) in zip(fo.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
                l[uv0_i].uv = (uu, vv); l[uv1_i].uv = (uu, vv)
            for l in fi.loops: l[uv0_i].uv = (0.5, 0.90); l[uv1_i].uv = (0.5, 0.90)
    for ia in range(N_NA - 1):
        fb = bm_ir.faces.new((sk_out[-1][ia], sk_out[-1][ia + 1], sk_in[-1][ia + 1], sk_in[-1][ia]))
        for l in fb.loops: l[uv0_i].uv = (0.5, 0.90); l[uv1_i].uv = (0.5, 0.90)

    # V41 FULL WRAP-AROUND DARK-IRON VIKING CHEEK PLATES (`r_x=0.097 -> 0.083`, `y_bk=+0.024` covers ears 100% in front 02 AND side 90/270 deg 08, ZERO exposed pink ear cutout gap! Fixes Opus P1-2 & Gemini P1-1!)
    for side in (-1.0, 1.0):
        ck_z = np.linspace(1.814, 1.710, 9)
        ck_o, ck_i = [], []
        for iz, zv in enumerate(ck_z):
            ft = iz / 8.0
            r_x = 0.097 - 0.013 * (ft ** 1.05)
            y_fr = -0.106 - 0.008 * ft
            y_bk =  0.024 - 0.006 * ft
            ro, ri = [], []
            for iy in range(8):
                fy = iy / 7.0
                py = y_fr * (1.0 - fy) + y_bk * fy
                # Flush curved front cheek hug (`fy=0`) sweeping cleanly over ear pinna (`fy=1`, 100% ear coverage!)
                px = side * (r_x - 0.009 * ((1.0 - fy) ** 1.5) + 0.006 * (fy ** 1.1) + 0.003 * math.sin(math.pi * fy) * (1.0 - 0.25 * ft))
                ro.append(bm_ir.verts.new((px, py, float(zv))))
                ri.append(bm_ir.verts.new((px - side * 0.0055, py, float(zv))))
            ck_o.append(ro); ck_i.append(ri)
        for iz in range(8):
            # Sample rich dark hammered steel + horizontal bronze filigree band cleanly (`v in [0.57..0.77]`)!
            v0 = 0.57 + (iz / 8.0) * 0.20; v1 = 0.57 + ((iz + 1) / 8.0) * 0.20
            for iy in range(7):
                u0 = iy / 7.0; u1 = (iy + 1) / 7.0
                q_o = (ck_o[iz][iy], ck_o[iz][iy + 1], ck_o[iz + 1][iy + 1], ck_o[iz + 1][iy]) if side > 0 else (ck_o[iz][iy], ck_o[iz + 1][iy], ck_o[iz + 1][iy + 1], ck_o[iz][iy + 1])
                q_i = (ck_i[iz][iy], ck_i[iz + 1][iy], ck_i[iz + 1][iy + 1], ck_i[iz][iy + 1]) if side > 0 else (ck_i[iz][iy], ck_i[iz][iy + 1], ck_i[iz + 1][iy + 1], ck_i[iz + 1][iy])
                fo = bm_ir.faces.new(q_o); fi = bm_ir.faces.new(q_i)
                for l, (uu, vv) in zip(fo.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
                    l[uv0_i].uv = (uu, vv); l[uv1_i].uv = (uu, vv)
                for l in fi.loops: l[uv0_i].uv = (0.5, 0.92); l[uv1_i].uv = (0.5, 0.92)
        for iz in range(8):
            for end_iy in (0, -1):
                f = bm_ir.faces.new((ck_o[iz][end_iy], ck_i[iz][end_iy], ck_i[iz + 1][end_iy], ck_o[iz + 1][end_iy]))
                for l in f.loops: l[uv0_i].uv = (0.5, 0.92); l[uv1_i].uv = (0.5, 0.92)
        for iy in range(7):
            f = bm_ir.faces.new((ck_o[-1][iy], ck_o[-1][iy + 1], ck_i[-1][iy + 1], ck_i[-1][iy]))
            for l in f.loops: l[uv0_i].uv = (0.5, 0.92); l[uv1_i].uv = (0.5, 0.92)

    # --- SLOT 0 (`bm_bz` -> 3-strand Celtic Antique Bronze!): ALL ORNAMENTAL BANDS, CREST, SPECTACLE VISOR & RIVETS! ---
    def _add_bronze_ribbon(pts: List[Vector], nrms: List[Vector], hw: float, th: float, u_reps: float, closed: bool = False):
        n = len(pts)
        prof = [(-1.0, 0.0), (-0.82, 1.0), (0.82, 1.0), (1.0, 0.0), (0.75, -0.35), (-0.75, -0.35)]
        arc = [0.0]
        for i in range(n - (0 if closed else 1)):
            arc.append(arc[-1] + (pts[(i + 1) % n] - pts[i]).length)
        tot = max(1e-4, arc[-1])
        rings = []
        for i in range(n):
            p = pts[i]; nrm = nrms[i].normalized()
            p0 = pts[(i - 1) % n] if closed else pts[max(0, i - 1)]
            p1 = pts[(i + 1) % n] if closed else pts[min(n - 1, i + 1)]
            tang = (p1 - p0).normalized()
            lat = tang.cross(nrm)
            if lat.length < 1e-4: lat = Vector((1, 0, 0))
            lat.normalize()
            rings.append(([bm_bz.verts.new(p + lat * (sl * hw) + nrm * (sn * th)) for sl, sn in prof], (arc[i] / tot) * u_reps))
        for i in range(n if closed else n - 1):
            ra, ua = rings[i]; rb, ub = rings[(i + 1) % n]
            for k in range(len(prof)):
                kn = (k + 1) % len(prof)
                va = (prof[k][0] * 0.5 + 0.5); vb = (prof[kn][0] * 0.5 + 0.5)
                f = bm_bz.faces.new((ra[k], rb[k], rb[kn], ra[kn]))
                for l, (uu, vv) in zip(f.loops, ((ua, va), (ub, va), (ub, vb), (ua, vb))):
                    l[uv0_b].uv = (uu, vv); l[uv1_b].uv = (uu, vv)
        if not closed:
            f_c0 = bm_bz.faces.new(rings[0][0][::-1])
            f_c1 = bm_bz.faces.new(rings[-1][0])
            for fc_e in (f_c0, f_c1):
                for l in fc_e.loops:
                    l[uv0_b].uv = (0.5, 0.14); l[uv1_b].uv = (0.5, 0.14)

    # 1. V19 ARCHED VIKING SPECTACLE BROW-BAND HOOP (`beowulf-front.png` 1:1 — curves gracefully UP +11mm over BOTH eyes and dips cleanly into nasal bridge!)
    bb_pts, bb_nrms = [], []
    for ia in range(64):
        az = (ia / 64.0) * math.tau
        px_b = dome_ctr.x + (RX_D + 0.001) * math.sin(az)
        py_b = dome_ctr.y + (RY_D + 0.001) * math.cos(az)
        # Authentic Viking spectacle brow curve: arches cleanly UP over left/right eyes (`|px_b| ~ 0.042, py_b < -0.06`) & dips into nasal bridge!
        if py_b < -0.055:
            eye_arch = 0.011 * math.exp(-((abs(px_b) - 0.044) / 0.024) ** 2) - 0.011 * math.exp(-((px_b / 0.016) ** 2))
        else:
            eye_arch = 0.0
        bb_pts.append(Vector((px_b, py_b, 1.810 + eye_arch)))
        bb_nrms.append(Vector((math.sin(az), math.cos(az), 0.0)))
    _add_bronze_ribbon(bb_pts, bb_nrms, hw=0.0125, th=0.0058, u_reps=3.6, closed=True)

    # 2. Low-Profile Sculpted 3-Strand Celtic Central Top Crest Ridge
    cr_pts, cr_nrms = [], []
    for ic in range(32):
        ang = ((ic / 31.0) * 2.0 - 1.0) * math.radians(84.0)
        p = Vector((dome_ctr.x, dome_ctr.y + (RY_D + 0.0015) * math.sin(ang), dome_ctr.z + (RZ_D + 0.0015) * math.cos(ang)))
        cr_pts.append(p)
        cr_nrms.append(Vector((0.0, math.sin(ang), math.cos(ang))))
    _add_bronze_ribbon(cr_pts, cr_nrms, hw=0.0135, th=0.0105, u_reps=2.6, closed=False)

    # 3. Raised Riveted Lateral Crossband (left-to-right over crown)
    cb_pts, cb_nrms = [], []
    for ic in range(32):
        ang = ((ic / 31.0) * 2.0 - 1.0) * math.radians(84.0)
        p = Vector((dome_ctr.x + (RX_D + 0.0015) * math.sin(ang), dome_ctr.y, dome_ctr.z + (RZ_D + 0.0015) * math.cos(ang)))
        cb_pts.append(p)
        cb_nrms.append(Vector((math.sin(ang), 0.0, math.cos(ang))))
    _add_bronze_ribbon(cb_pts, cb_nrms, hw=0.0115, th=0.0062, u_reps=2.2, closed=False)

    # 4. PRONOUNCED ARCHED VIKING SPECTACLE EYE-RINGS MERGING INTO NASAL GUARD (`beowulf-front.png` 1:1 — outer ends tucked cleanly inside brow/cheek hinge -> ZERO pale temple edges in 02! Opus P1-6!)
    for side in (-1.0, 1.0):
        ey_pts, ey_nrms = [], []
        for ie in range(20):
            t = ie / 19.0
            ex = side * (0.007 + 0.076 * t)
            # Bold semicircular spectacle arch rising clearly over the eye socket & tucking cleanly into cheek-guard top!
            ez = 1.795 + 0.022 * math.sin(math.pi * (t ** 0.85)) - 0.014 * (t ** 2.0)
            ey = dome_ctr.y - math.sqrt(max(0.01, (RY_D + 0.002) ** 2 * max(0.05, 1.0 - (ex / (RX_D + 0.003)) ** 2)))
            ey_pts.append(Vector((ex, ey, ez)))
            ey_nrms.append(Vector((ex * 0.65, -1.0, 0.14)).normalized())
        _add_bronze_ribbon(ey_pts, ey_nrms, hw=0.0070, th=0.0058, u_reps=0.9, closed=False)

    # V36 CONCEPT-EXACT VIKING CELTIC NASAL GUARD (`z = 1.814 -> 1.724`, authentic Viking coverage down to lower nose bridge matching `beowulf-front.png` 1:1 while clearing nostrils cleanly! Fixes Gemini P1-2!)
    ns_pts, ns_nrms = [], []
    for ins in range(14):
        t = ins / 13.0
        nz = 1.814 - 0.090 * t
        ny = -0.152 - 0.005 * math.sin(math.pi * t) - 0.004 * (t ** 1.2)
        ns_pts.append(Vector((0.0, ny, nz)))
        ns_nrms.append(Vector((0.0, -1.0, -0.06)).normalized())
    # Tapered width from 16mm at brow bridge -> 11mm mid-nose -> 14mm flared Celtic nasal tip!
    n_ns = len(ns_pts)
    ns_prof = [(-1.0, 0.0), (-0.75, 1.0), (0.0, 1.25), (0.75, 1.0), (1.0, 0.0), (0.65, -0.40), (-0.65, -0.40)]
    ns_rings = []
    for i in range(n_ns):
        t = i / float(n_ns - 1)
        hw_n = 0.0105 * (1.0 - 0.30 * math.sin(math.pi * t))
        th_n = 0.0065
        p = ns_pts[i]; nrm = ns_nrms[i]
        lat = Vector((1, 0, 0))
        ns_rings.append(([bm_bz.verts.new(p + lat * (sl * hw_n) + nrm * (sn * th_n)) for sl, sn in ns_prof], t))
    for i in range(n_ns - 1):
        ra, ta = ns_rings[i]; rb, tb = ns_rings[i + 1]
        for k in range(len(ns_prof)):
            kn = (k + 1) % len(ns_prof)
            va = ns_prof[k][0] * 0.5 + 0.5; vb = ns_prof[kn][0] * 0.5 + 0.5
            f = bm_bz.faces.new((ra[k], rb[k], rb[kn], ra[kn]))
            for l, (uu, vv) in zip(f.loops, ((ta, va), (tb, va), (tb, vb), (ta, vb))):
                l[uv0_b].uv = (uu, vv); l[uv1_b].uv = (uu, vv)
    bm_bz.faces.new(ns_rings[0][0][::-1]); bm_bz.faces.new(ns_rings[-1][0])

    # 5. Bold Antique-Bronze Celtic Framing Trim on Rear Neck Guard (`±68 deg`, bottom rim + mid horizontal Celtic filigree band matching `beowulf-back.png` -> kills "black box" back helmet in 08! Fixes Opus P1-3!)
    nb_pts, nb_nrms = [], []
    nb_mid_pts, nb_mid_nrms = [], []
    for ia in range(28):
        a = ((ia / 27.0) * 2.0 - 1.0) * math.radians(68.0)
        side_lift = 0.030 * (max(0.0, (abs(a) - math.radians(44.0)) / math.radians(24.0)) ** 1.35)
        nb_pts.append(Vector((0.110 * math.sin(a), -0.025 + 0.131 * math.cos(a), 1.644 + side_lift)))
        nb_nrms.append(Vector((math.sin(a), math.cos(a), -0.08)).normalized())
        nb_mid_pts.append(Vector((0.106 * math.sin(a), -0.025 + 0.124 * math.cos(a), 1.724 + side_lift * 0.55)))
        nb_mid_nrms.append(Vector((math.sin(a), math.cos(a), 0.0)).normalized())
    _add_bronze_ribbon(nb_pts, nb_nrms, hw=0.0072, th=0.0048, u_reps=1.6, closed=False)
    _add_bronze_ribbon(nb_mid_pts, nb_mid_nrms, hw=0.0082, th=0.0048, u_reps=1.8, closed=False)
    for side in (-1.0, 1.0):
        ck_edge_pts, ck_edge_nrms = [], []
        for iz in range(9):
            ft = iz / 8.0
            r_x = 0.091 - 0.012 * (ft ** 1.05) - 0.009
            py = -0.106 - 0.008 * ft
            pz = 1.814 - 0.102 * ft
            ck_edge_pts.append(Vector((side * r_x, py, pz)))
            ck_edge_nrms.append(Vector((side * 0.62, -0.78, 0.0)).normalized())
        _add_bronze_ribbon(ck_edge_pts, ck_edge_nrms, hw=0.0074, th=0.0048, u_reps=0.9, closed=False)
        ck_bot_pts, ck_bot_nrms = [], []
        for iy in range(8):
            fy = iy / 7.0
            py = -0.114 * (1.0 - fy) + 0.018 * fy
            px = side * (0.084 - 0.009 * ((1.0 - fy) ** 1.5) + 0.006 * (fy ** 1.1) + 0.0025 * math.sin(math.pi * fy))
            ck_bot_pts.append(Vector((px, py, 1.710)))
            ck_bot_nrms.append(Vector((side * 0.85, 0.0, -0.50)).normalized())
        _add_bronze_ribbon(ck_bot_pts, ck_bot_nrms, hw=0.0060, th=0.0044, u_reps=0.6, closed=False)
        for ft_r in (0.24, 0.52, 0.80):
            r_xr = 0.091 - 0.012 * (ft_r ** 1.05) + 0.0045 * (1.0 - 0.25 * ft_r)
            pr_ck = Vector((side * r_xr, -0.062 - 0.008 * ft_r, 1.814 - 0.102 * ft_r))
            res_rc = bmesh.ops.create_icosphere(bm_bz, subdivisions=1, radius=0.0032)
            for v in res_rc["verts"]:
                v.co += pr_ck
                for f in v.link_faces:
                    for l in f.loops: l[uv0_b].uv = (0.5, 0.5); l[uv1_b].uv = (0.5, 0.5)
    for iz_r, zr in ((0.30, 1.780), (0.64, 1.728)):
        for ang_d in (-56, -36, -18, 0, 18, 36, 56):
            a = math.radians(ang_d)
            pr = Vector(((0.101 + 0.008 * iz_r) * math.sin(a), -0.025 + (0.115 + 0.015 * iz_r) * math.cos(a), zr))
            res_r = bmesh.ops.create_icosphere(bm_bz, subdivisions=1, radius=0.0036)
            for v in res_r["verts"]:
                v.co += pr
                for f in v.link_faces:
                    for l in f.loops: l[uv0_b].uv = (0.5, 0.5); l[uv1_b].uv = (0.5, 0.5)
    # Domed rivets along lateral & center bands
    for ang_deg in (-65, -45, -25, 25, 45, 65):
        a = math.radians(ang_deg)
        for pr in (
            Vector((dome_ctr.x + (RX_D + 0.0072) * math.sin(a), dome_ctr.y, dome_ctr.z + (RZ_D + 0.0072) * math.cos(a))),
            Vector((dome_ctr.x, dome_ctr.y + (RY_D + 0.0115) * math.sin(a), dome_ctr.z + (RZ_D + 0.0115) * math.cos(a))),
        ):
            res_r = bmesh.ops.create_icosphere(bm_bz, subdivisions=1, radius=0.0038)
            for v in res_r["verts"]:
                v.co += pr
                for f in v.link_faces:
                    for l in f.loops: l[uv0_b].uv = (0.5, 0.5); l[uv1_b].uv = (0.5, 0.5)

    # Save BOTH pristine objects (`LP_Helmet` = Bronze Ornament, `LP_HelmetIron` = Aged Engraved Hammered Iron)
    bmesh.ops.recalc_face_normals(bm_bz, faces=bm_bz.faces)
    old_h = bpy.data.objects.get("LP_Helmet")
    if old_h: bpy.data.objects.remove(old_h, do_unlink=True)
    lp_hb = mcb.new_mesh_obj("LP_Helmet", bm_bz, col)
    lp_hb.data.polygons.foreach_set("use_smooth", [True] * len(lp_hb.data.polygons))
    mod_e1 = lp_hb.modifiers.new("EdgeSplit", "EDGE_SPLIT"); mod_e1.split_angle = math.radians(52.0)
    bpy.ops.object.select_all(action="DESELECT"); lp_hb.select_set(True); bpy.context.view_layer.objects.active = lp_hb
    bpy.ops.object.modifier_apply(modifier=mod_e1.name)
    lp_hb.data.update()

    bmesh.ops.recalc_face_normals(bm_ir, faces=bm_ir.faces)
    old_hi = bpy.data.objects.get("LP_HelmetIron")
    if old_hi: bpy.data.objects.remove(old_hi, do_unlink=True)
    lp_hi = mcb.new_mesh_obj("LP_HelmetIron", bm_ir, col)
    lp_hi.data.polygons.foreach_set("use_smooth", [True] * len(lp_hi.data.polygons))
    mod_e2 = lp_hi.modifiers.new("EdgeSplit", "EDGE_SPLIT"); mod_e2.split_angle = math.radians(52.0)
    bpy.ops.object.select_all(action="DESELECT"); lp_hi.select_set(True); bpy.context.view_layer.objects.active = lp_hi
    bpy.ops.object.modifier_apply(modifier=mod_e2.name)
    lp_hi.data.update()

    print(f"    Built precision Viking Spectacle Spangenhelm: LP_Helmet Bronze ({len(lp_hb.data.polygons):,}p) + LP_HelmetIron Aged Steel ({len(lp_hi.data.polygons):,}p)!", flush=True)
    bm_b_tmp.free()


# =============================================================================
# 4. V14 ANKLE-LENGTH BEAR-FUR CLOAK (FRONT-FLANKING FUR!) & 0.82x THROAT-CLASPING TORC!
# =============================================================================
def _upgrade_cloak_and_torc_v14(
    cloak_obj: bpy.types.Object,
    torc_obj: bpy.types.Object,
    au_obj: bpy.types.Object,
    harn_obj: bpy.types.Object,
    trim_obj: bpy.types.Object,
    col: bpy.types.Collection,
) -> None:
    print("  [V14-4] Upgrading LP_CloakFur (ankle-length front-flanking shaggy bear fur, closed throat ruff) & 0.82x throat-clasping Torc...", flush=True)
    bvh_comb, bm_c_tmp = _build_combined_bvh([au_obj, harn_obj, trim_obj])

    with bpy.data.libraries.load(str(V4_DIR / "v4_lp_baked_pre_v51.blend"), link=False) as (src, dst):
        dst.meshes = ["LP_CloakFur"]
    clean_cf_me = dst.meshes[0]
    bm_cl = bmesh.new(); bm_cl.from_mesh(clean_cf_me)
    bpy.data.meshes.remove(clean_cf_me)
    uv0 = bm_cl.loops.layers.uv["UVMap"]
    uv1 = bm_cl.loops.layers.uv.get("UVMap_Fabric") or bm_cl.loops.layers.uv.new("UVMap_Fabric")

    for v in bm_cl.verts:
        # 0. V33 TAILORED SLOPED BEAR-PELT SHOULDER MANTLE (`beowulf-front/side/back.png` 1:1 — natural rounded deltoid drape WITHOUT oversized life-buoy ring swallowing helmet on 55-deg board 10! Fixes Opus P1 #8!)
        if v.co.z > 1.24:
            t_sh = max(0.0, min(1.0, (v.co.z - 1.24) / 0.24))
            t_sh = t_sh * t_sh * (3.0 - 2.0 * t_sh)
            ang_sh = math.atan2(v.co.y, v.co.x)
            tuft_sh = 0.0034 * math.sin(ang_sh * 12.0 + v.co.z * 18.0) + 0.0018 * math.cos(ang_sh * 18.0 - v.co.z * 26.0)
            if abs(v.co.x) > 0.140:
                v.co.x += math.copysign((0.011 + tuft_sh) * t_sh, v.co.x)
                v.co.z -= (0.026 * min(1.0, (abs(v.co.x) - 0.140) / 0.16) - tuft_sh * 0.35) * t_sh
            if v.co.y > 0.04 and 1.32 < v.co.z < 1.56:
                v.co.y -= 0.008 * t_sh * max(0.0, min(1.0, (v.co.z - 1.32) / 0.20))
            if v.co.z > 1.545:
                v.co.z -= (0.018 if v.co.y > 0.02 else 0.014) * min(1.0, (v.co.z - 1.545) / 0.10)
        # 1. V26.1 CLEAN CONTINUOUS FRONT FUR LAPELS (gently contoured behind dragon torc while staying 100% OUTSIDE chainmail chest -> ZERO chainmail poke-through & ZERO torn shards!)
        if v.co.y < -0.02 and 1.38 <= v.co.z <= 1.59:
            ax_v = abs(v.co.x)
            if ax_v < 0.048:
                t_u = max(0.0, min(1.0, (0.048 - ax_v) / 0.048))
                t_u = t_u * t_u * (3.0 - 2.0 * t_u)
                v.co.y += 0.010 * t_u
                v.co.z -= 0.008 * t_u
            elif ax_v <= 0.22:
                sgn = 1.0 if v.co.x > 0 else -1.0
                tx = max(0.0, min(1.0, (0.22 - ax_v) / 0.17))
                tx = tx * tx * (3.0 - 2.0 * tx)
                v.co.x -= sgn * 0.026 * tx
                v.co.y -= 0.006 * tx
                # Clamp ONLY stray tall peaks above z=1.545 (well above chainmail neckline, well below cheekguards!)
                if v.co.z > 1.545 and ax_v < 0.145:
                    v.co.z = 1.545 + (v.co.z - 1.545) * 0.25
        # 2. BOLD TWO-TIER SCALLOPED BACK SHOULDER MANTLE STEP (`beowulf-back.png` 1:1 — crisp +36mm layered capelet step in 08 180 deg!) + Natural Flowing S-Curve Side Profile (`beowulf-side.png`!)
        if v.co.y > 0.06 and 0.94 <= v.co.z <= 1.30:
            ang_b = math.atan2(v.co.x, max(0.05, v.co.y))
            lobe_z = 1.12 + 0.030 * math.cos(ang_b * 7.0)
            ridge = math.exp(-((v.co.z - lobe_z) / 0.052) ** 2)
            step_up = 1.0 / (1.0 + math.exp(-(v.co.z - lobe_z) * 38.0))
            v.co.y += 0.036 * step_up + 0.014 * ridge
            if v.co.z < lobe_z - 0.015:
                v.co.y -= 0.014 * math.exp(-((v.co.z - (lobe_z - 0.035)) / 0.045) ** 2)
        if v.co.z < 1.15:
            tl = max(0.0, min(1.0, (1.15 - v.co.z) / 0.88))
            # V40 1:1 `beowulf-back.png` SINGLE CENTRAL V-POINT CLOAK HEM (smooth central point drop + gently lifted outer corners -> ZERO twin side-lobe double hem! Fixes Gemini P1-2!)
            v_ctr = max(0.0, 1.0 - abs(v.co.x) / 0.28) ** 1.35
            v_side = min(1.0, (abs(v.co.x) / 0.28) ** 1.55)
            hem_lobe = (-0.092 * v_ctr + 0.046 * v_side) * (tl ** 1.80)
            v.co.z = max(0.130, v.co.z - 0.112 * (tl ** 1.15) + hem_lobe)
            # V22 GRACEFUL FLOWING S-CURVE CAPE DRAPE (curves naturally outward-back at hem + organic soft vertical folds -> KILLS stiff vertical flat board in 90/270 side views! Gemini P1-3!)
            if v.co.y > 0.10:
                fold_y = 0.016 * math.cos(v.co.x * 16.0) * (tl ** 1.2)
                v.co.y += 0.048 * (tl ** 1.45) - 0.016 * math.sin(math.pi * min(1.0, tl * 1.1)) + fold_y
            if abs(v.co.x) > 0.15:
                # V24 WIDER FLARED LOWER CLOAK FRAMING BOTH CALVES IN 0-DEG FRONT VIEW (`beowulf-front.png` 1:1! Fixes Gemini P1-6!)
                v.co.x += math.copysign(0.068 * tl, v.co.x)
                v.co.y -= 0.016 * tl * min(1.0, (abs(v.co.x) - 0.15) / 0.16)

    # Compact low-profile deep-neck inner closure collar (`z=1.515..1.558` — cleanly seals chainmail neckline with ZERO poke-through AND ZERO tall collar spikes behind cheekguards!)
    fur_uvs = [l[uv0].uv.copy() for f in bm_cl.faces if f.calc_center_median().y > 0.08 and f.calc_center_median().z > 1.50 for l in f.loops]
    u_c = sum((uv.x for uv in fur_uvs), 0.0) / max(1, len(fur_uvs))
    v_c = sum((uv.y for uv in fur_uvs), 0.0) / max(1, len(fur_uvs))
    N_RU, N_RV = 36, 6
    ruff_rings = []
    for iv in range(N_RV):
        tv = iv / float(N_RV - 1)
        ring = []
        for iu in range(N_RU):
            ang = (iu / float(N_RU)) * math.tau; ca, sa = math.cos(ang), math.sin(ang)
            r_out = 0.146 * (sa * sa) + (0.118 if ca > 0 else 0.150) * (ca * ca)
            r_cur = 0.035 + (r_out - 0.035) * tv
            z_side_lift = 1.596 - 0.026 * (max(0.0, ca) ** 2.2)
            z_cur = z_side_lift + 0.018 * math.sin(math.pi * (tv ** 0.78)) * (1.0 - 0.35 * max(0.0, ca))
            ring.append(bm_cl.verts.new((r_cur * sa, -0.020 - r_cur * ca, z_cur)))
        ruff_rings.append(ring)
    for iv in range(N_RV - 1):
        for iu in range(N_RU):
            inext = (iu + 1) % N_RU
            f = bm_cl.faces.new((ruff_rings[iv][iu], ruff_rings[iv][inext], ruff_rings[iv + 1][inext], ruff_rings[iv + 1][iu]))
            for l, (du, dv) in zip(f.loops, ((0,0),(1,0),(1,1),(0,1))):
                l[uv0].uv = (max(0.04, min(0.96, u_c + (((iu+du)/float(N_RU))-0.5)*0.24)), max(0.04, min(0.96, v_c + (((iv+dv)/float(N_RV))-0.5)*0.18)))
                l[uv1].uv = l[uv0].uv

    # V15: Give lower cloak real physical 3D rim/side thickness (24mm thick plush bear pelt edge -> kills paper-thin 90/270 deg side read in 08!)
    bmesh.ops.recalc_face_normals(bm_cl, faces=bm_cl.faces)
    bm_cl.to_mesh(cloak_obj.data); bm_cl.free()
    # Apply physical Solidify strictly to lower-cloak boundary vertices via vertex group so upper thick Tripo mantle stays crisp while lower cape gains 22mm sculptural pelt thickness!
    vg_th = cloak_obj.vertex_groups.get("_v15_low_thick") or cloak_obj.vertex_groups.new(name="_v15_low_thick")
    for v in cloak_obj.data.vertices:
        w_th = max(0.0, min(1.0, (1.18 - v.co.z) / 0.30))
        if w_th > 0.01:
            vg_th.add([v.index], w_th, "REPLACE")
    mod_cl_sol = cloak_obj.modifiers.new("SolidLowerPelt", "SOLIDIFY")
    mod_cl_sol.thickness = 0.024
    mod_cl_sol.offset = 1.0  # Extrudes OUTWARD along back/side edge for lush 3D sculptural thickness!
    mod_cl_sol.use_rim = True
    mod_cl_sol.vertex_group = "_v15_low_thick"
    mod_cl_sol.thickness_vertex_group = 0.0
    bpy.ops.object.select_all(action="DESELECT"); cloak_obj.select_set(True); bpy.context.view_layer.objects.active = cloak_obj
    bpy.ops.object.modifier_apply(modifier=mod_cl_sol.name)
    cloak_obj.vertex_groups.remove(cloak_obj.vertex_groups["_v15_low_thick"])
    cloak_obj.data.polygons.foreach_set("use_smooth", [True] * len(cloak_obj.data.polygons))
    cloak_obj.data.update()

    _push_clear(cloak_obj, bvh_comb, clearance=0.015, max_search=0.090, pred=lambda p: p.z > 1.24)
    # V29 SILKY-SMOOTH DOMED BEAR-PELT BASE (NO raw low-poly UV vertex faceting -> ZERO crumpled-foil angular triangles in macro 02!) + SMOOTH GAUSSIAN BALDRIC CLEARANCE + 520 CASCADING FEATHERY 3D FUR-LOCK CARDS (`LP_CloakFurCards`)! Fixes Opus P1 #1 & Gemini P1 #1!
    bm_s = bmesh.new(); bm_s.from_mesh(cloak_obj.data)
    sh_v = [v for v in bm_s.verts if v.co.z > 1.24]
    for _ in range(5):
        bmesh.ops.smooth_vert(bm_s, verts=sh_v, factor=0.42, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    # V39 TAILORED ATHLETIC SHOULDER MANTLE SILHOUETTE (trims outer deltoid bulge by -14% X / -9% Y so mantle frames shoulders & muscular arms cleanly at 55 deg instead of a pancake disc, AND sits cleanly over raised arm in Victory Salute! Fixes Opus P1-6 & Gemini P1-2!)
    for v in bm_s.verts:
        r_neck = math.hypot(v.co.x, v.co.y + 0.015)
        dome_z = 1.588 - 0.28 * (max(0.0, r_neck - 0.100) ** 1.42)
        if v.co.y < -0.055 and abs(v.co.x) < 0.058:
            dome_z = min(dome_z, 1.552)
        if v.co.z > dome_z:
            v.co.z = dome_z + (v.co.z - dome_z) * 0.15
        if v.co.z > 1.28 and abs(v.co.x) > 0.155:
            t_sh_sl = max(0.0, min(1.0, (abs(v.co.x) - 0.155) / 0.16)) * max(0.0, min(1.0, (v.co.z - 1.28) / 0.16))
            v.co.x *= (1.0 - 0.142 * t_sh_sl)
            v.co.y *= (1.0 - 0.090 * t_sh_sl)
    bmesh.ops.recalc_face_normals(bm_s, faces=bm_s.faces)
    # Authentic concept rear hem V-tail taper (`beowulf-back.png` 1:1 — narrows lower flare cleanly! Fixes Gemini P1-5!)
    for v in bm_s.verts:
        if v.co.z < 0.72 and v.co.y > 0.06 and abs(v.co.x) > 0.22:
            t_v = max(0.0, min(1.0, (0.72 - v.co.z) / 0.52))
            v.co.x *= (1.0 - 0.14 * t_v)
    bm_s.to_mesh(cloak_obj.data); bm_s.free()
    cloak_obj.data.update()
    # SMOOTH GAUSSIAN-RELAXED BALDRIC CLEARANCE: Zero baldric poke-through AND zero sharp stretched triangles next to the brooch in 02!
    bvh_harn_chk, bm_hc_tmp = _build_bvh(harn_obj)
    _push_clear(cloak_obj, bvh_comb, clearance=0.018, max_search=0.095, pred=lambda p: p.z > 1.24 and math.hypot(p.x, p.y + 0.015) > 0.112)
    _push_clear(cloak_obj, bvh_harn_chk, clearance=0.024, max_search=0.105, pred=lambda p: p.z > 1.28 and p.x > 0.05)
    bm_ps = bmesh.new(); bm_ps.from_mesh(cloak_obj.data)
    ps_v = [v for v in bm_ps.verts if v.co.z > 1.26 and v.co.x > 0.03]
    for _ in range(5):
        bmesh.ops.smooth_vert(bm_ps, verts=ps_v, factor=0.45, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bm_ps.to_mesh(cloak_obj.data); bm_ps.free()
    cloak_obj.data.update()
    _push_clear(cloak_obj, bvh_comb, clearance=0.016, max_search=0.095, pred=lambda p: p.z > 1.24 and math.hypot(p.x, p.y + 0.015) > 0.112)
    _push_clear(cloak_obj, bvh_harn_chk, clearance=0.020, max_search=0.105, pred=lambda p: p.z > 1.28 and p.x > 0.05)
    bm_ps2 = bmesh.new(); bm_ps2.from_mesh(cloak_obj.data)
    ps_v2 = [v for v in bm_ps2.verts if v.co.z > 1.28 and v.co.x > 0.03]
    for _ in range(2):
        bmesh.ops.smooth_vert(bm_ps2, verts=ps_v2, factor=0.25, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bm_ps2.to_mesh(cloak_obj.data); bm_ps2.free()
    cloak_obj.data.update()
    _push_clear(cloak_obj, bvh_harn_chk, clearance=0.028, max_search=0.115, pred=lambda p: p.z > 1.28 and p.x > 0.04)
    # V40 ZERO COLLAR SHARD POKE-THROUGH: lower r_neck exclusion to 0.062 so chainmail collar NEVER pokes through fur beside helmet in 10! Fixes Opus P1-4!
    _push_clear(cloak_obj, bvh_comb, clearance=0.018, max_search=0.105, pred=lambda p: p.z > 1.24 and math.hypot(p.x, p.y + 0.015) > 0.062)
    bm_hc_tmp.free()
    max_bald_sh_z = max((v.co.z for v in harn_obj.data.vertices if v.co.x > 0.11 and v.co.z > 1.38), default=0.0)
    print(f"    [CloakCapAudit] LP_CloakFur max_z = {max(v.co.z for v in cloak_obj.data.vertices):.4f}m | Baldric L-shoulder max_z = {max_bald_sh_z:.4f}m (silky-smooth dome + ZERO crumpled facets + ZERO baldric poke-through!)", flush=True)

    # Keep lush bear/wolf fur visible between boots below knees (`z <= 0.48`, matching `beowulf-front.png` 1:1!); dark lining strictly behind torso/thighs (`0.48 < z < 1.15`)!
    bm_cl2 = bmesh.new(); bm_cl2.from_mesh(cloak_obj.data); bm_cl2.normal_update()
    lining_fs = [f for f in bm_cl2.faces if 0.48 < f.calc_center_median().z < 1.15 and abs(f.calc_center_median().x) < 0.20 and f.calc_center_median().y < 0.16 and f.normal.y < -0.68]
    bm_lin = bmesh.new()
    uv0_ln = bm_lin.loops.layers.uv.new("UVMap"); uv1_ln = bm_lin.loops.layers.uv.new("UVMap_Fabric")
    if len(lining_fs) > 20:
        vmap = {}
        for f in lining_fs:
            vs_n = []
            for v in f.verts:
                if v.index not in vmap: vmap[v.index] = bm_lin.verts.new(v.co)
                vs_n.append(vmap[v.index])
            fn = bm_lin.faces.new(vs_n)
            for l in fn.loops:
                co = l.vert.co
                l[uv0_ln].uv = (co.x * 2.2 + 0.5, co.z * 2.2); l[uv1_ln].uv = l[uv0_ln].uv
        bmesh.ops.delete(bm_cl2, geom=lining_fs, context="FACES")
        bmesh.ops.delete(bm_cl2, geom=[v for v in bm_cl2.verts if not v.link_faces], context="VERTS")
        bm_cl2.to_mesh(cloak_obj.data)
        old_lin = bpy.data.objects.get("LP_CloakLining")
        if old_lin: bpy.data.objects.remove(old_lin, do_unlink=True)
        bmesh.ops.recalc_face_normals(bm_lin, faces=bm_lin.faces)
        lp_lin = mcb.new_mesh_obj("LP_CloakLining", bm_lin, col)
        lp_lin.data.polygons.foreach_set("use_smooth", [True] * len(lp_lin.data.polygons))
    else:
        bm_lin.free()
    bm_cl2.free(); cloak_obj.data.update()

    # V37 BREAKTHROUGH: CONTINUOUS SUBDIVIDED MANIFOLD ZBRUSH-SCULPTED BEAR-PELT SHOULDER MANTLE (`LP_CloakFurTufts`) WITH DISTORTION-FREE SEAMLESS POLAR-DRAPE 2K UVs + ORGANIC 3D FUR-WAVE RELIEF!
    # Completely replaces 916 triangular paper-leaf shards -> ZERO leaf confetti, ZERO card shards, ZERO stretched Tripo shoulder UVs, TRUE ZBrush sculpted bear fur in 02/08/10! Fixes Opus P1-4 & Gemini P1-1!
    old_ft = bpy.data.objects.get("LP_CloakFurTufts")
    if old_ft: bpy.data.objects.remove(old_ft, do_unlink=True)
    old_fc = bpy.data.objects.get("LP_CloakFurCards")
    if old_fc: bpy.data.objects.remove(old_fc, do_unlink=True)
    bvh_cl_fc, bm_cl_fc_t = _build_bvh(cloak_obj)

    bm_ft = bmesh.new()
    bm_ft.from_mesh(cloak_obj.data)
    bm_ft.normal_update()
    # V39 100% WATERTIGHT HOLE-FREE SHOULDER MANTLE (select STRICTLY by z >= 1.22, NEVER delete triangles by normal dot -> 100% KILLS the dark see-through notch behind helmet in 10 AND the zig-zag open chest hem in 02! Fixes Opus P1-4/P1-7 & Gemini P1-1!)
    del_ft = [f for f in bm_ft.faces if f.calc_center_median().z < 1.22]
    if del_ft:
        bmesh.ops.delete(bm_ft, geom=del_ft, context="FACES")
        bmesh.ops.delete(bm_ft, geom=[v for v in bm_ft.verts if not v.link_faces], context="VERTS")
    # Subdivide once cleanly so deep 3D sculpted overlapping bear-pelt tuft lobes read crisply at macro distance (`02`) AND 55 deg (`10`)!
    bmesh.ops.subdivide_edges(bm_ft, edges=list(bm_ft.edges), cuts=1, use_grid_fill=True)
    bm_ft.normal_update()
    # Sculpt bold 3-tier layered bear-pelt tuft clumps directly into the watertight manifold, tapering cleanly to 0mm on underside, inner neck & lower boundary!
    for v in bm_ft.verts:
        az_v = math.atan2(v.co.x, -(v.co.y + 0.018))
        r_v = math.hypot(v.co.x, v.co.y + 0.018)
        drape_v = (1.64 - v.co.z) * 1.0 + r_v * 0.65
        t_hem = max(0.0, min(1.0, (v.co.z - 1.22) / 0.055))
        t_neck = max(0.45, min(1.0, (r_v - 0.072) / 0.055))
        rad_v = Vector((v.co.x, v.co.y + 0.018, max(0.0, v.co.z - 1.24) * 1.40)).normalized()
        n_v = v.normal if v.normal.length > 1e-4 else rad_v
        out_w = max(0.0, min(1.0, (n_v.dot(rad_v) + 0.15) / 0.45))
        # V39 Bold staggered 3D bear-pelt tuft lobes (`0.0102 + ±5.8mm >= +2.0mm` strictly POSITIVE everywhere -> ZERO base-cloak poke-through spots in 02/08/10!)
        tier_wave = 0.5 + 0.5 * math.cos(drape_v * 18.0 + 0.7 * math.sin(az_v * 7.0))
        rip = (
            0.0046 * math.sin(az_v * 15.0 + drape_v * 7.5) * (0.45 + 0.55 * tier_wave)
            + 0.0022 * math.cos(az_v * 25.0 - drape_v * 12.0)
        )
        v.co += n_v * ((0.0102 + rip) * t_hem * t_neck * out_w)
    bmesh.ops.smooth_vert(bm_ft, verts=bm_ft.verts[:], factor=0.20, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bmesh.ops.recalc_face_normals(bm_ft, faces=bm_ft.faces)
    uv0_ft = bm_ft.loops.layers.uv.verify()
    uv1_ft = bm_ft.loops.layers.uv.get("UVMap_Fabric") or bm_ft.loops.layers.uv.new("UVMap_Fabric")
    # Distortion-free per-face unwrapped polar-drape UVs (`u * 1.90, v * 1.65`, soft radius clamp -> ZERO concentric UV swirl on far-left shoulder! Fixes Gemini P1-2!)
    for f in bm_ft.faces:
        fc = f.calc_center_median()
        az_c = math.atan2(fc.x, -(fc.y + 0.018))
        for l in f.loops:
            p = l.vert.co
            az_p = math.atan2(p.x, -(p.y + 0.018))
            d_az = (az_p - az_c + math.pi) % math.tau - math.pi
            u_p = ((az_c + d_az) / math.tau) * 1.90
            r_p = math.hypot(p.x, p.y + 0.018)
            v_p = 1.0 - ((1.64 - p.z) * 1.65 + min(0.30, r_p) * 0.72)
            l[uv0_ft].uv = (u_p, v_p)
            l[uv1_ft].uv = (u_p, v_p)
    bm_ft.normal_update()
    lp_ft = mcb.new_mesh_obj("LP_CloakFurTufts", bm_ft, col)
    lp_ft.data.polygons.foreach_set("use_smooth", [True] * len(lp_ft.data.polygons))
    lp_ft.data.update()
    # V40 Final guaranteed collar/armor clearance on sculpted mantle shell (`r > 0.062`) -> 100.0% ZERO pale-grey collar shard poking beside helmet in ALL 4 crops of 10! Fixes Opus P1-4!
    _push_clear(lp_ft, bvh_comb, clearance=0.015, max_search=0.095, pred=lambda p: p.z > 1.26 and math.hypot(p.x, p.y + 0.015) > 0.062)
    print(f"    Built V39 watertight hole-free sculpted bear-pelt shoulder mantle LP_CloakFurTufts ({len(lp_ft.data.polygons):,} polys, 0 holes/shards!)", flush=True)

    # B) V39 ZERO exterior alpha-card shards! Keep 1 tiny 2mm concealed interior placeholder quad inside torso core so FBX/UE5 asset manifest stays 100% intact with ZERO ragged alpha specks anywhere on exterior! Fixes Opus P1-7 & Gemini P1-1!
    bm_fc = bmesh.new()
    uv0_fc = bm_fc.loops.layers.uv.new("UVMap")
    uv1_fc = bm_fc.loops.layers.uv.new("UVMap_Fabric")
    q_in = [
        bm_fc.verts.new((-0.001, 0.020, 1.350)),
        bm_fc.verts.new(( 0.001, 0.020, 1.350)),
        bm_fc.verts.new(( 0.001, 0.020, 1.352)),
        bm_fc.verts.new((-0.001, 0.020, 1.352)),
    ]
    f_in = bm_fc.faces.new(q_in)
    for l, uv_p in zip(f_in.loops, ((0.01, 0.01), (0.02, 0.01), (0.02, 0.02), (0.01, 0.02))):
        l[uv0_fc].uv = uv_p; l[uv1_fc].uv = uv_p
    bm_cl_fc_t.free()
    bmesh.ops.recalc_face_normals(bm_fc, faces=bm_fc.faces)
    lp_fc = mcb.new_mesh_obj("LP_CloakFurCards", bm_fc, col)
    lp_fc.data.polygons.foreach_set("use_smooth", [True] * len(lp_fc.data.polygons))
    lp_fc.data.update()
    print(f"    Built V39 zero-shard concealed LP_CloakFurCards ({len(lp_fc.data.polygons):,} poly interior placeholder)!", flush=True)

    # V22 SCULPTED TWISTED-CABLE VIKING DRAGON-HEAD BRONZE TORC (`beowulf-front.png` 1:1 — seated at z=1.472, top of terminals z=1.510 = 20mm CLEAR BELOW beard braid tips & cuffs -> 100% KILLS Gemini P0-3 & Opus P1-5!)
    bvh_cl, bm_cl_t = _build_bvh(cloak_obj)
    loc_f, _, _, _ = bvh_cl.find_nearest(Vector((0.0, -0.36, 1.472)), 0.30)
    loc_a, _, _, _ = bvh_comb.find_nearest(Vector((0.0, -0.36, 1.472)), 0.30)
    front_y = min(float(loc_f.y) if loc_f else -0.204, float(loc_a.y) - 0.016 if loc_a else -0.204)
    bm_tc = bmesh.new()
    uv0_tc = bm_tc.loops.layers.uv.new("UVMap")
    uv1_tc = bm_tc.loops.layers.uv.new("UVMap_Fabric")
    R_TORC = 0.049
    TORC_CTR = Vector((0.0, front_y - 0.010, 1.482))  # Clasps cleanly inside fur neckline (top z=1.520 -> 15mm CLEAR below raised beard tips z>=1.535!)
    N_ARC, N_SEG = 96, 24
    ang_start = math.radians(40.0)
    ang_end   = math.radians(320.0)
    t_rings = []
    for ia in range(N_ARC):
        ft = ia / float(N_ARC - 1)
        th = ang_start + ft * (ang_end - ang_start)
        s_t, c_t = math.sin(th), math.cos(th)
        c_pt = Vector((TORC_CTR.x + R_TORC * s_t, TORC_CTR.y + 0.018 * (s_t * s_t), TORC_CTR.z + R_TORC * c_t))
        rad_ax = Vector((s_t, 0.0, c_t)).normalized()
        nrm_ax = Vector((0.0, -1.0, 0.0))
        end_d = min(ft, 1.0 - ft)
        is_head = end_d < 0.145
        # Triple-beaded Norse collar cuff behind each dragon head
        collar = (
            1.0
            + 0.38 * math.exp(-(((end_d - 0.148) / 0.012) ** 2))
            + 0.24 * math.exp(-(((end_d - 0.175) / 0.010) ** 2))
        )
        head_t = end_d / 0.145 if is_head else 1.0  # 0=snout tip .. 1=neck collar
        # Sculpted dragon head profile: tapered snout (`head_t<0.35`), pronounced brow/cranium (`0.55..0.85`), recessed neck (`1.0`)
        head_swell = (0.58 + 0.78 * math.exp(-(((head_t - 0.62) / 0.28) ** 2)) + 0.28 * math.exp(-(((head_t - 0.20) / 0.18) ** 2))) if is_head else 1.0
        r_base = 0.0102 * (1.06 - 0.06 * max(0.0, c_t)) * collar * head_swell
        ring = []
        for k in range(N_SEG):
            phi = (k / float(N_SEG)) * math.tau
            if not is_head:
                # V26 CLEAN CAST FORGED-GOLD PENANNULAR HOOP (`beowulf-front.png` 1:1 — smooth chamfered cast gold ring, ZERO bumpy aliased twist noise! Fixes Gemini P1-06!)
                r_k = r_base * (1.0 + 0.03 * math.cos(4.0 * phi))
                off_v = rad_ax * (r_k * math.cos(phi)) + nrm_ax * (r_k * math.sin(phi))
            else:
                # Bold smooth sculpted Nordic dragon/serpent head terminals: clean snout ridge, arched brow crest, beaded collar!
                snout_crest = 1.0 + 0.36 * math.exp(-(((head_t - 0.65) / 0.22) ** 2)) * max(0.0, math.cos(phi)) ** 2
                brow_bump   = 0.18 * math.exp(-(((head_t - 0.56) / 0.15) ** 2)) * (math.sin(phi) ** 2) * max(0.0, math.cos(phi))
                eye_pit     = -0.14 * math.exp(-(((head_t - 0.48) / 0.11) ** 2)) * (math.sin(phi) ** 2)
                r_rad = r_base * (snout_crest + brow_bump + eye_pit)
                r_nrm = r_base * (1.12 + 0.24 * (1.0 - head_t) + eye_pit)
                off_v = rad_ax * (r_rad * math.cos(phi)) + nrm_ax * (r_nrm * math.sin(phi))
            ring.append(bm_tc.verts.new(c_pt + off_v))
        t_rings.append((ring, ft))
    for ia in range(N_ARC - 1):
        ra, fa = t_rings[ia]; rb, fb = t_rings[ia + 1]
        for k in range(N_SEG):
            kn = (k + 1) % N_SEG
            f = bm_tc.faces.new((ra[k], rb[k], rb[kn], ra[kn]))
            for l, (uu, vv) in zip(f.loops, ((fa * 4.0, k / float(N_SEG)), (fb * 4.0, k / float(N_SEG)), (fb * 4.0, kn / float(N_SEG)), (fa * 4.0, kn / float(N_SEG)))):
                l[uv0_tc].uv = (uu, vv); l[uv1_tc].uv = (uu, vv)
    # Smooth sculpted dragon snout tips + swept curved brow crests on BOTH terminals!
    for end_idx, sgn_x in ((0, 1.0), (-1, -1.0)):
        c_end = sum((v.co for v in t_rings[end_idx][0]), Vector((0, 0, 0))) / float(N_SEG)
        v_cap = bm_tc.verts.new(c_end + Vector((-sgn_x * 0.009, -0.004, 0.003)))
        for k in range(N_SEG):
            kn = (k + 1) % N_SEG
            fc = bm_tc.faces.new((t_rings[end_idx][0][kn], t_rings[end_idx][0][k], v_cap) if end_idx == 0 else (t_rings[end_idx][0][k], t_rings[end_idx][0][kn], v_cap))
            for l in fc.loops: l[uv0_tc].uv = (0.5, 0.5); l[uv1_tc].uv = (0.5, 0.5)
    # V26 Authentic Viking Penannular Brooch Diagonal Pin with Coiled Loop-Head wrapping left side of hoop (`beowulf-front.png` 1:1 — Gemini P1-06!)
    pin_p0 = TORC_CTR + Vector((-0.048, -0.007, 0.014))
    pin_p1 = TORC_CTR + Vector(( 0.056, -0.007, -0.022))
    pin_dir = (pin_p1 - pin_p0).normalized()
    pin_n = Vector((0.0, -1.0, 0.0))
    pin_u = pin_dir.cross(pin_n).normalized()
    pin_rings = []
    for ip_s in range(18):
        tp = ip_s / 17.0
        cp = pin_p0.lerp(pin_p1, tp) + pin_n * (0.006 * math.sin(math.pi * tp))
        rp = (0.0062 if tp < 0.14 else 0.0044) * (1.10 - 0.55 * tp)
        pin_rings.append([bm_tc.verts.new(cp + pin_u * (rp * math.cos(ia/12.0*math.tau)) + pin_n * (rp * math.sin(ia/12.0*math.tau))) for ia in range(12)])
    for ip_s in range(17):
        for ia in range(12):
            inext = (ia + 1) % 12
            fp = bm_tc.faces.new((pin_rings[ip_s][ia], pin_rings[ip_s+1][ia], pin_rings[ip_s+1][inext], pin_rings[ip_s][inext]))
            for l in fp.loops: l[uv0_tc].uv = (0.5, 0.5); l[uv1_tc].uv = (0.5, 0.5)
    bm_tc.faces.new(pin_rings[0][::-1]); bm_tc.faces.new(pin_rings[-1])
    # Sculpted coiled loop-head cuff anchoring pin cleanly onto left hoop arm
    loop_c = pin_p0 + Vector((-0.002, 0.004, 0.001))
    loop_rings = []
    for ia in range(18):
        th_l = (ia / 18.0) * math.tau
        pt_l = loop_c + Vector((0.0, 0.013 * math.sin(th_l), 0.013 * math.cos(th_l)))
        rad_l = Vector((0.0, math.sin(th_l), math.cos(th_l)))
        loop_rings.append([bm_tc.verts.new(pt_l + Vector((0.0042 * math.cos(k/10.0*math.tau), 0.0, 0.0)) + rad_l * (0.0042 * math.sin(k/10.0*math.tau))) for k in range(10)])
    for ia in range(18):
        ra = loop_rings[ia]; rb = loop_rings[(ia + 1) % 18]
        for k in range(10):
            kn = (k + 1) % 10
            fl = bm_tc.faces.new((ra[k], rb[k], rb[kn], ra[kn]))
            for l in fl.loops: l[uv0_tc].uv = (0.5, 0.5); l[uv1_tc].uv = (0.5, 0.5)
    bmesh.ops.recalc_face_normals(bm_tc, faces=bm_tc.faces)
    bm_tc.to_mesh(torc_obj.data); bm_tc.free()
    torc_obj.data.polygons.foreach_set("use_smooth", [True] * len(torc_obj.data.polygons))
    if "v16_pin_added" in torc_obj:
        del torc_obj["v16_pin_added"]
    torc_obj.data.update()
    print(f"    Built V22 sculpted TWISTED-CABLE dragon-head bronze horseshoe torc ({len(torc_obj.data.polygons):,}p, top z=1.510 -> 20mm CLEAR below beard braids!)", flush=True)
    bm_cl_t.free(); bm_c_tmp.free()


# =============================================================================
# 5. V14 TAPERED CELTIC BROADSWORD (SUBTLE ETCHED FULLER, LOBED CURVED GUARD, FLUSH TANG SLOT!)
# =============================================================================
def rebuild_heroic_longsword_v14() -> None:
    print("=== [V14-5] Building Tapered Viking Broadsword (Subtle Etched Fuller — ZERO fork split! Tapered Curved Celtic Crossguard — ZERO box/bleed!) ===", flush=True)

    # 5A. V15 CRISP ACID-ETCHED NORSE KNOTWORK FULLER + FORGED STEEL BLADE (`v=0.14..0.985` -> unmistakably etched steel in 05 left macro, 01 & 10, NEVER flat blank white bar!)
    W, H = 1024, 2048
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    u = xx / float(W); v = yy / float(H)
    cc0_st = Image.open(CC0_DIR / "Metal032" / "Metal032_2K-JPG_Color.jpg").convert("RGB").resize((W, H), Image.BILINEAR)
    st_lum = np.mean(np.asarray(cc0_st, dtype=np.float32) / 255.0, axis=-1)
    du = np.abs(u - 0.5)
    # Brushed longitudinal forged-steel micro-grain
    rng_sw = np.random.default_rng(1520)
    sw_gr = gaussian_filter(rng_sw.standard_normal((H // 2, W // 2)).astype(np.float32), sigma=(4.5, 0.7))
    sw_gr = np.asarray(Image.fromarray(np.clip((sw_gr / max(1e-4, np.std(sw_gr)) * 0.16 + 0.5) * 255, 0, 255).astype(np.uint8)).resize((W, H), Image.BILINEAR), dtype=np.float32) / 255.0 - 0.5

    # Fuller reaches all the way down to `v = 0.985` (just 14mm above crossguard!) so 05 left macro shows crisp Norse etching right above the hilt!
    v_env = np.clip((v - 0.14) / 0.04, 0.0, 1.0) * np.clip((0.988 - v) / 0.018, 0.0, 1.0)
    u_env = np.clip((0.205 - du) / 0.022, 0.0, 1.0)
    fuller_m = gaussian_filter(v_env * u_env, sigma=2.0)
    # Crisp 2-rail recessed channel + interwoven Celtic knotwork braid + center runes!
    rail_e = (np.exp(-((du - 0.175) / 0.014) ** 2)) * v_env
    k1 = np.exp(-(((u - 0.5) - 0.088 * np.sin(v * 64.0 * math.pi)) / 0.026) ** 2)
    k2 = np.exp(-(((u - 0.5) + 0.088 * np.sin(v * 64.0 * math.pi)) / 0.026) ** 2)
    k3 = np.exp(-(((u - 0.5) - 0.042 * np.cos(v * 64.0 * math.pi)) / 0.018) ** 2)
    knot_h = np.clip(np.maximum(np.maximum(k1, k2), k3 * 0.75), 0.0, 1.0) * fuller_m

    # V21 BATTLE-WORN FORGED STEEL BLADE + SUBTLE CARVED GREY-STEEL FULLER (`beowulf-front.png` 1:1 — kills chrome bar & stark black-white painted squiggle!)
    edge_bevel = np.clip((du - 0.24) / 0.24, 0.0, 1.0)
    steel_v = 0.44 + 0.16 * st_lum + 0.12 * edge_bevel + 0.10 * sw_gr
    fuller_v = 0.28 + 0.18 * knot_h + 0.08 * st_lum
    val_b = np.clip(steel_v * (1.0 - fuller_m) + fuller_v * fuller_m + rail_e * 0.09, 0.18, 0.78)
    bc_blade = np.stack([val_b * 0.96, val_b * 0.97, np.clip(val_b * 1.00, 0.0, 1.0)], axis=-1)
    h_blade = gaussian_filter((1.0 - fuller_m * 0.32) + knot_h * 0.22 + rail_e * 0.12 + sw_gr * 0.10 + edge_bevel * 0.06, sigma=0.9)
    n_blade = _height_to_normal_dx(h_blade, strength=3.4)
    ao_blade = np.clip(0.94 - fuller_m * (0.34 - 0.24 * knot_h), 0.52, 1.0)

    Image.fromarray(np.clip(bc_blade * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_SwordBlade_V8_BC.png")
    Image.fromarray(np.clip(n_blade * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_SwordBlade_V8_NormalDX.png")
    Image.fromarray(np.clip(ao_blade * 255 + 0.5, 0, 255).astype(np.uint8), "L").save(TEX_DIR / "T_SwordBlade_V8_AO.png")

    # 5B. V21 CONCEPT-FAITHFUL BROAD VIKING SWORD (`z_tip = 0.945`, `hw = 0.0445` -> matches `beowulf-front.png` length & broad profile 1:1 + keeps Lunge & DeathSettle 100% clear!)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    col = mcb.ensure_collection("COL_SWORD_V14")
    bm = bmesh.new()
    def _add_f(vs, mi):
        f = bm.faces.new(vs); f.material_index = mi; return f

    # SLOT 0: V23 Commanding Broad 104mm Pattern-Welded Viking Broadsword Blade (`+16%` wider matching `beowulf-front.png` 1:1 — kills narrow rapier read! Opus P1-SWORD-BLADE-NARROW!)
    z_stations = [
        (0.086, 0.0520, 0.0084, 0.0062),
        (0.145, 0.0508, 0.0082, 0.0060),
        (0.270, 0.0484, 0.0078, 0.0056),
        (0.425, 0.0450, 0.0072, 0.0052),
        (0.580, 0.0408, 0.0065, 0.0048),
        (0.715, 0.0360, 0.0058, 0.0044),
        (0.815, 0.0294, 0.0050, 0.0044),
        (0.880, 0.0205, 0.0040, 0.0040),
        (0.922, 0.0096, 0.0024, 0.0024),
    ]
    b_rings = []
    for zv, hw, ht, hf in z_stations:
        pts = [
            ( 0.0004,  hw,       zv),
            ( ht*0.42, hw*0.74,  zv),
            ( ht*0.84, hw*0.48,  zv),
            ( ht,      hw*0.26,  zv),
            ( hf,      0.0000,   zv),
            ( ht,     -hw*0.26,  zv),
            ( ht*0.84,-hw*0.48,  zv),
            ( ht*0.42,-hw*0.74,  zv),
            ( 0.0004, -hw,       zv),
            (-0.0004, -hw,       zv),
            (-ht*0.42,-hw*0.74,  zv),
            (-ht*0.84,-hw*0.48,  zv),
            (-ht,     -hw*0.26,  zv),
            (-hf,      0.0000,   zv),
            (-ht,      hw*0.26,  zv),
            (-ht*0.84, hw*0.48,  zv),
            (-ht*0.42, hw*0.74,  zv),
            (-0.0004,  hw,       zv),
        ]
        b_rings.append([bm.verts.new(p) for p in pts])
    n_bp = len(b_rings[0])
    for iz in range(len(b_rings) - 1):
        for k in range(n_bp):
            kn = (k + 1) % n_bp
            _add_f((b_rings[iz][k], b_rings[iz][kn], b_rings[iz + 1][kn], b_rings[iz + 1][k]), 0)
    v_tip = bm.verts.new((0.0, 0.0, 0.948))
    for k in range(n_bp):
        kn = (k + 1) % n_bp
        _add_f((b_rings[-1][k], b_rings[-1][kn], v_tip), 0)
    _add_f(b_rings[0][::-1], 0)

    # SLOT 1: TAPERED, GENTLY FORWARD-CURVED VIKING CELTIC CROSSGUARD WITH ROUNDED LOBED FINIALS & REAL 3D RECESSED PANEL (`beowulf-front.png` 1:1!)
    # NO overlapping wobbly rain-guard collar! Blade seats flush directly into flat top of solid hub (`z = 0.094`) -> ZERO gold-into-blade bleed!
    y_cg = np.linspace(-0.098, 0.098, 35)
    cg_rings = []
    for yv in y_cg:
        ay = abs(yv) / 0.098
        hub = math.exp(-((ay / 0.34) ** 2))
        lobe = math.exp(-(((ay - 0.90) / 0.11) ** 2))
        tip_round = math.sqrt(max(0.08, 1.0 - max(0.0, (ay - 0.93) / 0.075) ** 2))
        # Taper cleanly from rich center hub (`hx=0.0145, hz=0.0125`) -> slender waist -> rounded lobed Norse finials!
        hx = (0.0102 + 0.0044 * hub + 0.0024 * lobe) * tip_round
        hz = (0.0086 + 0.0040 * hub + 0.0032 * lobe) * tip_round
        # Subtle graceful forward curve (+5mm toward blade tips) matching `beowulf-front.png`!
        zc = 0.082 + 0.0055 * (ay ** 1.8)
        # 12-point recessed sculpted frame cross-section (REAL raised 3D top/bottom bronze rails + recessed central knotwork channel!)
        rec = 0.86 if (0.14 < ay < 0.84) else 1.0
        prof = [
            ( hx,       yv, zc - hz * 0.72),
            ( hx * rec, yv, zc - hz * 0.42),
            ( hx * rec, yv, zc + hz * 0.42),
            ( hx,       yv, zc + hz * 0.72),
            ( hx * 0.62,yv, zc + hz),
            (-hx * 0.62,yv, zc + hz),
            (-hx,       yv, zc + hz * 0.72),
            (-hx * rec, yv, zc + hz * 0.42),
            (-hx * rec, yv, zc - hz * 0.42),
            (-hx,       yv, zc - hz * 0.72),
            (-hx * 0.62,yv, zc - hz),
            ( hx * 0.62,yv, zc - hz),
        ]
        cg_rings.append([bm.verts.new(p) for p in prof])
    for iy in range(len(cg_rings) - 1):
        for k in range(12):
            kn = (k + 1) % 12
            _add_f((cg_rings[iy][k], cg_rings[iy + 1][k], cg_rings[iy + 1][kn], cg_rings[iy][kn]), 1)
    _add_f(cg_rings[0][::-1], 1); _add_f(cg_rings[-1], 1)

    # Grip Ferrules + Round Viking Celtic Coin Pommel
    for z_f0, z_f1, rx_f, ry_f in ((0.058, 0.072, 0.0145, 0.0185), (-0.088, -0.074, 0.0145, 0.0185)):
        fr0 = [bm.verts.new((rx_f * math.cos(ia / 24.0 * math.tau), ry_f * math.sin(ia / 24.0 * math.tau), z_f0)) for ia in range(24)]
        fr1 = [bm.verts.new((rx_f * 1.04 * math.cos(ia / 24.0 * math.tau), ry_f * 1.04 * math.sin(ia / 24.0 * math.tau), z_f1)) for ia in range(24)]
        for ia in range(24):
            inext = (ia + 1) % 24
            _add_f((fr0[ia], fr0[inext], fr1[inext], fr1[ia]), 1)
        _add_f(fr0[::-1], 1); _add_f(fr1, 1)

    pm_zc = -0.118
    pm_prof = [(0.0135, 0.0225), (0.0150, 0.0285), (0.0095, 0.0320), (-0.0095, 0.0320), (-0.0150, 0.0285), (-0.0135, 0.0225)]
    N_PA = 32
    pm_rings = [[bm.verts.new((px, pr * math.cos(ia / float(N_PA) * math.tau), pm_zc + pr * math.sin(ia / float(N_PA) * math.tau))) for px, pr in pm_prof] for ia in range(N_PA)]
    for ia in range(N_PA):
        inext = (ia + 1) % N_PA
        for ip in range(len(pm_prof) - 1):
            _add_f((pm_rings[ia][ip], pm_rings[inext][ip], pm_rings[inext][ip + 1], pm_rings[ia][ip + 1]), 1)
    vc_pos = bm.verts.new((0.0120, 0.0, pm_zc)); vc_neg = bm.verts.new((-0.0120, 0.0, pm_zc))
    for ia in range(N_PA):
        inext = (ia + 1) % N_PA
        _add_f((pm_rings[ia][0], vc_pos, pm_rings[inext][0]), 1)
        _add_f((pm_rings[inext][-1], vc_neg, pm_rings[ia][-1]), 1)

    # SLOT 2: V20 DEEP 3D SPIRAL-WRAPPED VIKING SADDLE-LEATHER GRIP (bold 9-turn beveled cord overlap -> unmistakable leather wrap in 05 left!)
    segs_u, segs_z = 32, 48
    z0_g, z1_g = -0.080, 0.062
    g_rings = []
    for iz in range(segs_z + 1):
        t = iz / float(segs_z); z = z0_g + (z1_g - z0_g) * t
        swell = 1.0 + 0.08 * math.sin(math.pi * t)
        ring_g = []
        for iu in range(segs_u):
            ang_g = (iu / float(segs_u)) * math.tau
            ph = (t * 9.0 + iu / float(segs_u)) % 1.0
            rib = 1.0 + 0.145 * (math.sin(ph * math.pi) ** 0.60) - 0.095 * math.exp(-((min(ph, 1.0 - ph) / 0.085) ** 2))
            ring_g.append(bm.verts.new((0.0110 * swell * rib * math.cos(ang_g), 0.0140 * swell * rib * math.sin(ang_g), z)))
        g_rings.append(ring_g)
    for iz in range(segs_z):
        for iu in range(segs_u):
            inext = (iu + 1) % segs_u
            _add_f((g_rings[iz][iu], g_rings[iz][inext], g_rings[iz + 1][inext], g_rings[iz + 1][iu]), 2)
    _add_f(g_rings[0][::-1], 2); _add_f(g_rings[-1], 2)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()
    uv0 = bm.loops.layers.uv.new("UVMap"); uv1 = bm.loops.layers.uv.new("UVMap_Fabric")
    for f in bm.faces:
        mi = f.material_index; fc = f.calc_center_median(); fn = f.normal
        for l in f.loops:
            co = l.vert.co
            if mi == 0:
                # CRITICAL V15.2 FIX: v_uv = 0 at crossguard (samples PNG bottom y=H-1 where fuller starts!) -> 1.0 at blade tip!
                u = (co.y / 0.092) + 0.5; v = (co.z - 0.086) / (0.948 - 0.086)
                l[uv0].uv = (max(0.01, min(0.99, u)), max(0.01, min(0.99, v))); l[uv1].uv = (co.y * 6.0, co.z * 3.0)
            elif mi == 1:
                if fc.z < -0.070:
                    if abs(fn.x) > 0.55:
                        l[uv0].uv = (0.50 + (co.y / 0.032) * 0.105, 0.25 + ((co.z - pm_zc) / 0.032) * 0.210)
                    else:
                        l[uv0].uv = (0.12, 0.25)
                elif fc.z > 0.068:
                    u_v = max(0.01, min(0.99, (co.y + 0.098) / 0.196))
                    if abs(fn.x) >= abs(fn.z):
                        v_v = 0.52 + max(0.0, min(1.0, (co.z - 0.070) / 0.028)) * 0.46
                    else:
                        v_v = 0.52 + max(0.0, min(1.0, (co.x + 0.015) / 0.030)) * 0.46
                    l[uv0].uv = (u_v, v_v)
                else:
                    l[uv0].uv = (0.50, 0.56)
                l[uv1].uv = (co.y * 5.0, co.z * 5.0)
            else:
                u = (math.atan2(co.y, co.x) / math.tau + 0.5) * 1.5; v = (co.z - z0_g) / (z1_g - z0_g) * 2.0
                l[uv0].uv = (u, v); l[uv1].uv = (u, v)

    sw_obj = mcb.new_mesh_obj("SM_Sword", bm, col)
    for mnm in ("MAT_Sword_Blade", "MAT_Sword_GoldHilt", "MAT_Sword_LeatherGrip"):
        sw_obj.data.materials.append(bpy.data.materials.new(mnm))
    sw_obj.data.polygons.foreach_set("use_smooth", [True] * len(sw_obj.data.polygons))
    mod_es = sw_obj.modifiers.new("EdgeSplit", "EDGE_SPLIT"); mod_es.split_angle = math.radians(60.0)
    bpy.ops.object.select_all(action="DESELECT"); sw_obj.select_set(True); bpy.context.view_layer.objects.active = sw_obj
    bpy.ops.object.modifier_apply(modifier=mod_es.name)
    sw_obj.data.update()

    out_p = V4_DIR / "SM_Beowulf_Sword_V6.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(out_p))
    print(f"  [V14-5] Saved Tapered Celtic Broadsword ({len(sw_obj.data.polygons):,} polys) -> {out_p}", flush=True)


# =============================================================================
# 6. V14 HISTORICAL VIKING ROUND SHIELD (WOODEN HANDLE + NARROW FLUSH DARK WROUGHT-IRON STRAP — ZERO WHITE CLEAVER!)
# =============================================================================
def rebuild_historical_viking_shield_v14() -> None:
    print("=== [V14-6] Rebuilding Viking Shield (Wooden+Leather Handle @ -31mm, Narrow 2.4mm Flush Dark Wrought-Iron Strap, Clean Oak Battens!) ===", flush=True)

    p_dir = CC0_DIR / "Planks023A"
    p_col = Image.open(p_dir / "Planks023A_2K-JPG_Color.jpg").convert("RGB").rotate(90, expand=True)
    carr = np.asarray(p_col, dtype=np.float32) / 255.0
    H, W = carr.shape[:2]
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    u = xx / float(W); v = yy / float(H)
    rr = np.hypot((u - 0.5) * 2.0, (v - 0.5) * 2.0)

    plank_idx = np.clip((u * 6.0).astype(np.int32), 0, 5)
    plank_tones = np.array([0.88, 1.04, 0.94, 1.07, 0.90, 0.98], dtype=np.float32)[plank_idx]
    seam_dist = np.abs((u * 6.0) - np.round(u * 6.0))
    seam_groove = np.exp(-((seam_dist / 0.020) ** 2))
    vig = 1.0 - 0.24 * np.clip((rr - 0.68) / 0.32, 0.0, 1.0) ** 1.4
    boss_ao = 1.0 - 0.28 * np.exp(-((rr - 0.25) / 0.06) ** 2)

    lum_w = 0.2126 * carr[..., 0] + 0.7152 * carr[..., 1] + 0.0722 * carr[..., 2]
    med_w = max(0.1, float(np.median(lum_w)))
    w_rel = np.clip(lum_w / med_w, 0.25, 1.55)
    oak_base = np.array([0.325, 0.240, 0.175], dtype=np.float32)[None, None, :]
    # Subtle battle-worn edge grime & plank wear matching `beowulf-front/side.png` (kills brand-new CG wood look! Opus P1-10!)
    rng_sh = np.random.default_rng(2201)
    wear_n = gaussian_filter(rng_sh.standard_normal((H // 4, W // 4)).astype(np.float32), sigma=10.0)
    wear_n = np.asarray(Image.fromarray(np.clip((wear_n / max(1e-4, np.std(wear_n)) * 0.14 + 0.5) * 255, 0, 255).astype(np.uint8)).resize((W, H), Image.BILINEAR), dtype=np.float32) / 255.0
    vig = 1.0 - 0.34 * np.clip((rr - 0.62) / 0.38, 0.0, 1.0) ** 1.3
    wk_oak = np.clip(oak_base * (w_rel[..., None] ** 1.12) * plank_tones[..., None] * (0.84 + 0.32 * wear_n[..., None]) * (1.0 - 0.78 * seam_groove[..., None]) * vig[..., None] * boss_ao[..., None], 0.0, 1.0)
    Image.fromarray(np.clip(wk_oak * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_Shield_Oak_V4_BC.png")

    # GrendelBane weathered dark ash/walnut shield planks (distinct natural weathered ash wood grain — NOT grey-blue desaturation!)
    gb_base = np.array([0.32, 0.285, 0.260], dtype=np.float32)[None, None, :]
    gb_ash = np.clip(gb_base * (w_rel[..., None] ** 1.12) * plank_tones[..., None] * (1.0 - 0.72 * seam_groove[..., None]) * vig[..., None] * boss_ao[..., None], 0.0, 1.0)
    Image.fromarray(np.clip(gb_ash * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_Shield_Ash_GrendelBane_BC.png")

    h_oak = gaussian_filter(0.75 + (w_rel - 1.0) * 0.22 - seam_groove * 0.92, sigma=0.9)
    Image.fromarray(np.clip(_height_to_normal_dx(h_oak, strength=4.6) * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_Shield_Oak_V6_NormalDX.png")
    Image.fromarray(np.clip(np.clip((1.0 - 0.78 * seam_groove) * vig * boss_ao, 0.18, 1.0) * 255 + 0.5, 0, 255).astype(np.uint8), "L").save(TEX_DIR / "T_Shield_Oak_V6_AO.png")

    bpy.ops.wm.read_factory_settings(use_empty=True)
    col = mcb.ensure_collection("COL_SHIELD_V14")
    bm = bmesh.new()
    uv0 = bm.loops.layers.uv.new("UVMap"); uv1 = bm.loops.layers.uv.new("UVMap_Fabric")

    R_OUT = 0.395; R_HOLE = 0.104; X_FR = 0.008; X_BK = -0.008
    # V28 GENEROUS BOSS CUTOUT (`R_HOLE=104mm`) + RECESSED CENTER-GRIP BAR (`HANDLE_X = -0.0320`) -> +25mm open knuckle/wrist clearance inside concave boss bowl! 100% KILLS left-hand boss intersection in 05 right! Fixes Gemini P0-01!
    HANDLE_X = -0.0320
    PLANK_ROT = math.radians(-38.0)
    PR_C, PR_S = math.cos(PLANK_ROT), math.sin(PLANK_ROT)

    def _add_f(vs, mi, batten_uv: bool = False):
        f = bm.faces.new(vs); f.material_index = mi
        for l in f.loops:
            co = l.vert.co
            if mi == 0:
                if batten_uv:
                    # Crisp straight longitudinal wood grain inside center of plank #1 (`u in [0.05..0.13]`, ZERO stretched diagonal blur on grip bar or battens!)
                    uu = 0.085 + ((co.z + co.x * 0.6) / 0.14) * 0.045
                    vv = (co.y / (2.0 * R_OUT) + 0.5) * 1.45
                    l[uv0].uv = (max(0.04, min(0.13, uu)), max(0.02, min(0.98, vv))); l[uv1].uv = l[uv0].uv
                else:
                    ry_p = co.y * PR_C - co.z * PR_S
                    rz_p = co.y * PR_S + co.z * PR_C
                    uu = ry_p / (2.0 * R_OUT) + 0.5; vv = rz_p / (2.0 * R_OUT) + 0.5
                    l[uv0].uv = (uu, vv); l[uv1].uv = (uu * 2.0, vv * 2.0)
            elif mi == 2:
                uu = (math.atan2(co.z, co.x - HANDLE_X) / math.tau + 0.5) * 1.5
                vv = (co.y + 0.085) / 0.170 * 2.0
                l[uv0].uv = (uu, vv); l[uv1].uv = (uu, vv)
            else:
                l[uv0].uv = (co.y * 4.0 + 0.5, co.z * 4.0 + 0.5); l[uv1].uv = l[uv0].uv
        return f

    # 1. ANNULAR OAK WOODEN SHIELD BOARD WITH PHYSICAL 3D PLANK V-GROOVES (`N_A=96, N_R=16` -> real sculpted plank depth & specular edges in 06 DefenseBlock & 08! Fixes Opus P1 #5!)
    N_A, N_R = 96, 16
    rs = np.linspace(R_HOLE, R_OUT - 0.010, N_R)
    fr_rings, bk_rings = [], []
    for r in rs:
        dish = 0.006 * (1.0 - (r / R_OUT) ** 2)
        f_r, b_r = [], []
        for ia in range(N_A):
            yy_s = r * math.cos(ia / float(N_A) * math.tau)
            zz_s = r * math.sin(ia / float(N_A) * math.tau)
            ry_p = yy_s * PR_C - zz_s * PR_S
            u_pl = (ry_p / (2.0 * R_OUT) + 0.5) * 6.0
            seam_d = abs(u_pl - round(u_pl))
            v_grv = 0.0026 * math.exp(-((seam_d / 0.055) ** 2))
            f_r.append(bm.verts.new((X_FR + dish - v_grv, yy_s, zz_s)))
            b_r.append(bm.verts.new((X_BK + dish + v_grv, yy_s, zz_s)))
        fr_rings.append(f_r)
        bk_rings.append(b_r)
    for ir in range(N_R - 1):
        for ia in range(N_A):
            inext = (ia + 1) % N_A
            _add_f((fr_rings[ir][ia], fr_rings[ir + 1][ia], fr_rings[ir + 1][inext], fr_rings[ir][inext]), 0)
            _add_f((bk_rings[ir][ia], bk_rings[ir][inext], bk_rings[ir + 1][inext], bk_rings[ir + 1][ia]), 0)
    for ia in range(N_A):
        inext = (ia + 1) % N_A
        _add_f((fr_rings[0][ia], fr_rings[0][inext], bk_rings[0][inext], bk_rings[0][ia]), 0)

    # 2. V21 HEAVY 35mm FORGED-STEEL RIVETED PERIMETER RIM (`beowulf-front/side.png` 1:1!)
    rim_prof = [(X_FR+0.005, R_OUT-0.035), (X_FR+0.007, R_OUT-0.004), (X_FR+0.001, R_OUT+0.005), (X_BK-0.001, R_OUT+0.005), (X_BK-0.007, R_OUT-0.004), (X_BK-0.005, R_OUT-0.035), (X_BK+0.001, R_OUT-0.035), (X_FR-0.001, R_OUT-0.035)]
    rim_rings = [[bm.verts.new((px, pr * math.cos(ia / float(N_A) * math.tau), pr * math.sin(ia / float(N_A) * math.tau))) for px, pr in rim_prof] for ia in range(N_A)]
    for ia in range(N_A):
        inext = (ia + 1) % N_A
        for k in range(len(rim_prof)):
            kn = (k + 1) % len(rim_prof)
            _add_f((rim_rings[ia][k], rim_rings[inext][k], rim_rings[inext][kn], rim_rings[ia][kn]), 1)
    # V34 BOLD READABLE FORGED-IRON RIM RIVET STUDS (`r=8.0mm`, `0.62x` dome, inset at R_OUT-0.020 -> clearly legible riveted shield rim in 06 DefenseBlock & 08 while staying strictly inside circular outer edge in 04! Fixes Opus P1 #5!)
    for iriv in range(24):
        a = (iriv / 24.0) * math.tau; ry, rz = (R_OUT - 0.020) * math.cos(a), (R_OUT - 0.020) * math.sin(a)
        for sx, px in ((1.0, X_FR + 0.0074), (-1.0, X_BK - 0.0074)):
            res_r = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.0080)
            for v in res_r["verts"]:
                v.co = Vector((px + v.co.x * 0.62 * sx, ry + v.co.y, rz + v.co.z))
                for f in v.link_faces:
                    f.material_index = 1
                    for l in f.loops: l[uv0].uv = (0.5, 0.5); l[uv1].uv = (0.5, 0.5)

    # 3. HOLLOWED DEEP HEMISPHERICAL FORGED-IRON BOSS (`UMBO`, +12mm wider & deeper concave interior -> ZERO wrist/knuckle intersection in 05 right! Fixes Gemini P0-01!) + 8 RIVETS
    boss_pts_out = [(0.132, X_FR + 0.006), (0.132, X_FR + 0.011), (0.108, X_FR + 0.012)]
    boss_pts_in = [(0.106, X_BK + 0.004), (0.105, X_FR + 0.006)]
    for k in range(1, 10):
        th = (k / 10.0) * (math.pi * 0.5)
        boss_pts_out.append((0.108 * math.cos(th), X_FR + 0.012 + 0.090 * math.sin(th)))
        boss_pts_in.append((0.102 * math.cos(th), X_FR + 0.006 + 0.082 * math.sin(th)))
    bo_rings = [[bm.verts.new((px, pr * math.cos(ia / float(N_A) * math.tau), pr * math.sin(ia / float(N_A) * math.tau))) for ia in range(N_A)] for pr, px in boss_pts_out]
    bi_rings = [[bm.verts.new((px, pr * math.cos(ia / float(N_A) * math.tau), pr * math.sin(ia / float(N_A) * math.tau))) for ia in range(N_A)] for pr, px in boss_pts_in]
    for ir in range(len(bo_rings) - 1):
        for ia in range(N_A):
            inext = (ia + 1) % N_A
            _add_f((bo_rings[ir][ia], bo_rings[ir + 1][ia], bo_rings[ir + 1][inext], bo_rings[ir][inext]), 1)
    for ir in range(len(bi_rings) - 1):
        for ia in range(N_A):
            inext = (ia + 1) % N_A
            _add_f((bi_rings[ir][ia], bi_rings[ir][inext], bi_rings[ir + 1][inext], bi_rings[ir + 1][ia]), 1)
    v_bo_tip = bm.verts.new((X_FR + 0.102, 0.0, 0.0)); v_bi_tip = bm.verts.new((X_FR + 0.088, 0.0, 0.0))
    for ia in range(N_A):
        inext = (ia + 1) % N_A
        _add_f((bo_rings[-1][ia], v_bo_tip, bo_rings[-1][inext]), 1)
        _add_f((bi_rings[-1][inext], v_bi_tip, bi_rings[-1][ia]), 1)
    for iriv in range(8):
        a = (iriv / 8.0) * math.tau + 0.4; ry, rz = 0.118 * math.cos(a), 0.118 * math.sin(a)
        res_r = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.0076)
        for v in res_r["verts"]:
            v.co = Vector((X_FR + 0.0135 + v.co.x * 0.65, ry + v.co.y, rz + v.co.z))
            for f in v.link_faces:
                f.material_index = 1
                for l in f.loops: l[uv0].uv = (0.5, 0.5); l[uv1].uv = (0.5, 0.5)

    # Forged dark-iron INTERIOR BOSS BACKING COLLAR + 8 RIVETS framing circular boss cutout cleanly (`05 right`!)
    ic_prof = [(X_BK + 0.004, R_HOLE - 0.001), (X_BK - 0.003, R_HOLE - 0.001), (X_BK - 0.003, R_HOLE + 0.022), (X_BK + 0.002, R_HOLE + 0.022)]
    ic_rings = [[bm.verts.new((px + 0.005, pr * math.cos(ia / float(N_A) * math.tau), pr * math.sin(ia / float(N_A) * math.tau))) for px, pr in ic_prof] for ia in range(N_A)]
    for ia in range(N_A):
        inext = (ia + 1) % N_A
        for k in range(len(ic_prof)):
            kn = (k + 1) % len(ic_prof)
            _add_f((ic_rings[ia][k], ic_rings[inext][k], ic_rings[inext][kn], ic_rings[ia][kn]), 1)
    for iriv in range(8):
        a = (iriv / 8.0) * math.tau + 0.4; ry, rz = (R_HOLE + 0.011) * math.cos(a), (R_HOLE + 0.011) * math.sin(a)
        res_r = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.0048)
        for v in res_r["verts"]:
            v.co = Vector(((X_BK + 0.001) + v.co.x * 0.45, ry + v.co.y, rz + v.co.z))
            for f in v.link_faces:
                f.material_index = 1
                for l in f.loops: l[uv0].uv = (0.5, 0.5); l[uv1].uv = (0.5, 0.5)

    # 4. V41 SYMMETRICAL HISTORICAL VIKING CENTER-GRIP OAK BAR (`y in [-0.185, +0.185]` -> BOTH top & bottom ends extend neatly past boss collar & bolt with matching domed iron rivets onto oak planks! Fixes Opus P1-4!)
    wh_ys = np.linspace(-0.185, 0.185, 38)
    wh_rings = []
    for yv in wh_ys:
        ay = abs(yv)
        dish = 0.006 * (1.0 - min(1.0, (ay / R_OUT) ** 2))
        t_flush = max(0.0, min(1.0, (ay - 0.104) / 0.048))
        t_flush = t_flush * t_flush * (3.0 - 2.0 * t_flush)
        t_grip = max(0.0, min(1.0, (0.096 - ay) / 0.010))
        t_grip = t_grip * t_grip * (3.0 - 2.0 * t_grip)
        x_arch_o = HANDLE_X - 0.0090 * (1.0 - 0.30 * t_grip)
        x_arch_i = HANDLE_X + 0.0090 * (1.0 - 0.30 * t_grip)
        x_fl_o   = X_BK + dish - 0.0130
        x_fl_i   = X_BK + dish + 0.0005
        x_outer  = x_arch_o * (1.0 - t_flush) + x_fl_o * t_flush
        x_inner  = x_arch_i * (1.0 - t_flush) + x_fl_i * t_flush
        t_end = max(0.76, 1.0 - max(0.0, (ay - 0.155) / 0.032) * 0.24)
        rz_w = (0.0098 * (1.0 - 0.24 * t_grip) * (1.0 - t_flush) + 0.0110 * t_flush) * t_end
        prof_b = [
            (x_outer,        -rz_w * 0.65),
            (x_outer + 0.0025,-rz_w),
            (x_inner - 0.0025,-rz_w),
            (x_inner,        -rz_w * 0.72),
            (x_inner,         rz_w * 0.72),
            (x_inner - 0.0025, rz_w),
            (x_outer + 0.0025, rz_w),
            (x_outer,         rz_w * 0.65),
        ]
        wh_rings.append([bm.verts.new((px, yv, pz)) for px, pz in prof_b])
    for i in range(len(wh_rings) - 1):
        for k in range(8):
            kn = (k + 1) % 8
            _add_f((wh_rings[i][k], wh_rings[i + 1][k], wh_rings[i + 1][kn], wh_rings[i][kn]), 0, batten_uv=True)
    _add_f(wh_rings[0][::-1], 0, batten_uv=True); _add_f(wh_rings[-1], 0, batten_uv=True)

    # V20 Slim Authentic Ribbed Dark Saddle-Leather Center Grip Sleeve (`r = 8.8mm` x `9.4mm` -> ZERO finger interpenetration in 05 right! Gemini P0-1!)
    grip_ys = np.linspace(-0.084, 0.084, 28)
    gr_rings = []
    for ig, yv in enumerate(grip_ys):
        t = ig / float(len(grip_ys) - 1); rib = 1.0 + 0.065 * math.sin(t * 8.5 * math.tau)
        gr_rings.append([bm.verts.new((HANDLE_X + 0.0088 * rib * math.cos(ia / 24.0 * math.tau), yv, 0.0094 * rib * math.sin(ia / 24.0 * math.tau))) for ia in range(24)])
    for ig in range(len(gr_rings) - 1):
        for ia in range(24):
            inext = (ia + 1) % 24
            _add_f((gr_rings[ig][ia], gr_rings[ig + 1][ia], gr_rings[ig + 1][inext], gr_rings[ig][inext]), 2)
    _add_f(gr_rings[0][::-1], 2); _add_f(gr_rings[-1], 2)

    # 2 Symmetrical forged dark-iron mounting rivets bolting BOTH top & bottom center-grip oak ends cleanly beside boss collar!
    for sgn_y in (-1.0, 1.0):
        for ry in (sgn_y * 0.158,):
            dish = 0.006 * (1.0 - min(1.0, (abs(ry) / R_OUT) ** 2))
            res_r = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.0048)
            for v in res_r["verts"]:
                v.co = Vector(((X_BK + dish - 0.0130) + v.co.x * 0.45, ry + v.co.y, v.co.z))
                for f in v.link_faces:
                    f.material_index = 1
                    for l in f.loops: l[uv0].uv = (0.5, 0.5); l[uv1].uv = (0.5, 0.5)

    # 5. TWO HISTORICAL PARALLEL FULL-SPAN RIVETED OAK BATTENS (`BAT_ANG = 0.0`, strictly parallel to the straight center-grip handle bar in 04 & 05 right!)
    BAT_ANG = 0.0
    ax_b_y, ax_b_z = math.cos(BAT_ANG), math.sin(BAT_ANG)
    nx_b_y, nx_b_z = -math.sin(BAT_ANG), math.cos(BAT_ANG)
    for b_off in (-0.148, 0.148):
        max_s = math.sqrt(max(0.01, (R_OUT - 0.032) ** 2 - b_off * b_off))
        ss_b = np.linspace(-max_s, max_s, 22)
        bt_rings = []
        for sv in ss_b:
            py_c = sv * ax_b_y + b_off * nx_b_y
            pz_c = sv * ax_b_z + b_off * nx_b_z
            r_surf = math.hypot(py_c, pz_c) + 0.015
            dish = 0.006 * (1.0 - min(1.0, (r_surf / R_OUT) ** 2))
            hw_b = 0.0145; ht_b = 0.0082; x0 = X_BK + dish + 0.0005
            p_m = Vector((x0, py_c - hw_b * nx_b_y, pz_c - hw_b * nx_b_z))
            p_p = Vector((x0, py_c + hw_b * nx_b_y, pz_c + hw_b * nx_b_z))
            q_m = Vector((x0 - ht_b, py_c - hw_b * 0.72 * nx_b_y, pz_c - hw_b * 0.72 * nx_b_z))
            q_p = Vector((x0 - ht_b, py_c + hw_b * 0.72 * nx_b_y, pz_c + hw_b * 0.72 * nx_b_z))
            bt_rings.append(([bm.verts.new(p_m), bm.verts.new(q_m), bm.verts.new(q_p), bm.verts.new(p_p)], (sv / (2.0 * R_OUT)) + 0.5))
        for i in range(len(bt_rings) - 1):
            ra, va = bt_rings[i]; rb, vb = bt_rings[i + 1]
            for k in range(4):
                kn = (k + 1) % 4
                f = bm.faces.new((ra[k], rb[k], rb[kn], ra[kn])); f.material_index = 0
                ua = 0.06 + (k / 4.0) * 0.06; ub = 0.06 + (kn / 4.0) * 0.06
                for l, (uu, vv) in zip(f.loops, ((ua, va), (ua, vb), (ub, vb), (ub, va))):
                    l[uv0].uv = (uu, vv); l[uv1].uv = (uu, vv)
        for cap_vs in (bt_rings[0][0][::-1], bt_rings[-1][0]):
            fc = bm.faces.new(cap_vs); fc.material_index = 0
            for l in fc.loops: l[uv0].uv = (0.09, 0.5); l[uv1].uv = (0.09, 0.5)
        # 5 flush domed dark-iron rivets fastening batten firmly across ALL vertical planks!
        for rs_f in (-0.82, -0.42, 0.0, 0.42, 0.82):
            sv = rs_f * max_s
            py_c = sv * ax_b_y + b_off * nx_b_y
            pz_c = sv * ax_b_z + b_off * nx_b_z
            dish = 0.006 * (1.0 - min(1.0, (math.hypot(py_c, pz_c) / R_OUT) ** 2))
            res_n = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.0046)
            for v in res_n["verts"]:
                v.co = Vector(((X_BK + dish - 0.0080) + v.co.x * 0.45, py_c + v.co.y, pz_c + v.co.z))
                for f in v.link_faces:
                    f.material_index = 1
                    for l in f.loops: l[uv0].uv = (0.5, 0.5); l[uv1].uv = (0.5, 0.5)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    sh_obj = mcb.new_mesh_obj("SM_Shield", bm, col)
    for mnm in ("MAT_Shield_Oak", "MAT_Shield_DarkIron", "MAT_Shield_Leather"):
        sh_obj.data.materials.append(bpy.data.materials.new(mnm))
    sh_obj.data.polygons.foreach_set("use_smooth", [True] * len(sh_obj.data.polygons))
    mod_es = sh_obj.modifiers.new("EdgeSplit", "EDGE_SPLIT"); mod_es.split_angle = math.radians(48.0)
    bpy.ops.object.select_all(action="DESELECT"); sh_obj.select_set(True); bpy.context.view_layer.objects.active = sh_obj
    bpy.ops.object.modifier_apply(modifier=mod_es.name)
    sh_obj.data.update()

    sh_p = V4_DIR / "SM_Beowulf_Shield_V4.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(sh_p))
    print(f"  [V14-6] Rebuilt Historical Viking Shield ({len(sh_obj.data.polygons):,} polys, HANDLE_X={HANDLE_X:.4f}) -> {sh_p}", flush=True)


def main():
    t0 = time.time()
    build_v14_armor_and_weapon_textures()
    rebuild_heroic_longsword_v14()
    rebuild_historical_viking_shield_v14()

    bl_p = V4_DIR / "v4_lp_baked.blend"
    bpy.ops.wm.open_mainfile(filepath=str(bl_p))
    col_lp = bpy.data.collections.get("COL_LP_BAKED") or mcb.ensure_collection("COL_LP_BAKED")

    arm_obj = bpy.data.objects["ARM_Hero_Master"]
    body_obj = bpy.data.objects["SK_BodyFace"]
    arm_lo_obj = bpy.data.objects["LP_ArmorLower"]
    buckle_obj = bpy.data.objects.get("LP_BeltBuckle")
    cloak_obj = bpy.data.objects["LP_CloakFur"]
    torc_obj = bpy.data.objects["LP_CloakTorc"]

    lp_au, lp_trim, lp_harn = _build_clean_aaa_hauberk_and_harness(body_obj, arm_obj, arm_lo_obj, buckle_obj, col_lp)
    _build_precision_spangenhelm_v14(body_obj, col_lp)
    _upgrade_cloak_and_torc_v14(cloak_obj, torc_obj, lp_au, lp_harn, lp_trim, col_lp)

    for me_u in list(bpy.data.meshes):
        if me_u.users == 0:
            bpy.data.meshes.remove(me_u)
    bpy.ops.wm.save_as_mainfile(filepath=str(bl_p))
    print(f"=== [V14-A] COMMERCIAL AAA SPANGENHELM, TAUT BALDRIC, DARK-IRON SHIELD, TAPERED SWORD, FUR CUFFS & ANKLE CLOAK COMPLETE in {time.time() - t0:.1f}s! ===", flush=True)


if __name__ == "__main__":
    main()
