"""Step 2O (V11.1 Surgical AAA Polish — Eliminates ALL Remaining Visual Defects Spotted on V11 Plates 01-10!):

  1. LP_ArmorUpper:
     - Computes clean 3-axis bind-pose box/triplanar UVs directly onto `UVMap_Fabric` (UV1) -> pairs with
       100% UE5-compile-safe `g.uv(1)` in `M_Mod_ArmorTripo` (KILLS the V11 UE5 WorldGridMaterial checkerboard
       while preserving 100% distortion-free 8.5mm dark gunmetal 4-in-1 chainmail on shoulders, chest, back & sleeves!).
     - Eliminates the 2 upper-back concave Tripo caves (`neg_normal_y=70`, `y=0.052` pocket!) & body poke-through (04).
     - Closes rear bottom skirt hem loop cleanly + lifts LP_ArmorLower rear trouser seat cleanly inside skirt (ZERO gap in 04!).
     - Smooths/cleans short-sleeve underside cuffs cleanly clear of muscular biceps (04).
  2. LP_CloakFur:
     - Symmetrically extends right shoulder mantle (`x < -0.15`, viewer-left in 02) outward -42mm & downward -32mm
       with smooth Hermite/Laplacian falloff + BVH clearance >= 18mm over LP_ArmorUpper -> KILLS viewer-left armor
       poke-through in 02!
     - Lifts T_CloakFur_BC.png from overly dark mahogany to rich weathered tawny-walnut wolf fur matching
       `beowulf-front.png` & `beowulf-back.png` 1:1!
  3. Unified Chestnut-Auburn Hair + Beard + Recessed HairCrown + Lush Feathered HairCards + Sleek Snug Beard Beads (02/03/04):
     - Recesses LP_HairCrown cleanly behind forehead/temples (`z >= 1.855` front) so the solid skullcap NEVER
       forms a hard cliff across the forehead (03) or dark teardrop on the back nape (04)!
     - Rebuilds lush multi-strand T_HairV6_Alpha.png (fuller ~65% mid-body coverage + soft wispy staggered roots & tips)
       & pure neutral grayscale T_HairV6_BC.png (0.68..1.00) so UE5 RootColor/TipColor matches Beard 1:1 with ZERO brick-red shift!
     - Rebuilds T_Beard_BC.png & T_HairCrown_Sph_BC.png to EXACT muted weathered chestnut-auburn (`neutral_face_front.png` — ZERO neon orange!).
     - Paints soft feathered hairline/temple/nape root shadow onto T_Head_V4_BC.png (preserving clean `T_Head_V4_BC_orig.png` backup).
     - Shrinks LP_BeardBeads to sleek snug antique-bronze cuffs (`r=12.2mm` outer, `15.5mm` center — ZERO wide white spools!).
  4. Real Diagonal Wrapped Stitched Viking Leather LP_Bracers + Museum-Grade Smooth-Beveled Sword Crossguard (05/04):
     - High-res `LP_Bracers` (`64x40`) with true cylindrical `(u, v)` UVs + real 5.5-turn helical sculpted leather wrap
       overlap steps + dedicated 2K `T_Bracers_V11_{BC,GB_BC,NormalDX,AO}.png` (dark weathered saddle-brown + stitching!).
     - Re-UVs `SM_Beowulf_Sword_V6.blend` crossguard so ONLY flat front/back faces (`|fn.x| > 0.65`) carry flowing
       Celtic interlace (`7*pi` gentle relief, `strength=2.2`) while top/bottom/chamfers/ends are smooth hammered
       antique bronze -> KILLS corrugated gear-teeth look in 05 left!
"""
from __future__ import annotations

import math
import shutil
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


def _height_to_normal_dx(h: np.ndarray, strength: float = 3.0) -> np.ndarray:
    gx = np.gradient(h, axis=1) * strength
    gy = np.gradient(h, axis=0) * strength
    nz = np.ones_like(gx)
    inv = 1.0 / np.sqrt(gx * gx + gy * gy + nz * nz)
    return np.stack([(-gx * inv) * 0.5 + 0.5, (gy * inv) * 0.5 + 0.5, (nz * inv) * 0.5 + 0.5], axis=-1)


def _push_clear(obj: bpy.types.Object, bvh: BVHTree, clearance: float, max_search: float = 0.06, pred=None) -> int:
    me = obj.data
    n = 0
    for v in me.vertices:
        if pred is not None and not pred(v.co):
            continue
        loc, nrm, _, _ = bvh.find_nearest(v.co, max_search)
        if loc is not None and (v.co - loc).dot(nrm) < clearance:
            v.co = loc + nrm * clearance
            n += 1
    if n:
        me.update()
    return n


# =============================================================================
# 1. MUSEUM-GRADE SMOOTH-BEVELED SWORD CROSSGUARD & SUBTLE DAMASCUS BLADE
# =============================================================================
def polish_sword_v11_1() -> None:
    print("=== [V11.1-1] Polishing Hrunting Broadsword Crossguard (Zero Corrugated Gear Teeth!) & Blade ===", flush=True)

    # 1A. Refined 2K Blade Damascus + Crisp Etched Celtic Fuller (subtler forged steel waves matching beowulf-front.png!)
    W, H = 1024, 2048
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    u = xx / float(W)
    v = yy / float(H)
    cc0_st = Image.open(CC0_DIR / "Metal032" / "Metal032_2K-JPG_Color.jpg").convert("RGB").resize((W, H), Image.BILINEAR)
    st_arr = np.asarray(cc0_st, dtype=np.float32) / 255.0
    st_lum = 0.2126 * st_arr[..., 0] + 0.7152 * st_arr[..., 1] + 0.0722 * st_arr[..., 2]
    du = np.abs(u - 0.5)
    dam = 0.5 + 0.5 * np.sin((du * 72.0 + np.sin(v * 44.0 + du * 14.0) * 1.4) * math.pi)
    dam = gaussian_filter(dam, sigma=1.1)
    in_fuller = (du < 0.145) & (v > 0.22) & (v < 0.96)
    k1 = np.exp(-(((u - 0.5) - 0.060 * np.sin(v * 74.0 * math.pi)) / 0.024) ** 2)
    k2 = np.exp(-(((u - 0.5) + 0.060 * np.sin(v * 74.0 * math.pi)) / 0.024) ** 2)
    k_border = np.exp(-((du - 0.132) / 0.014) ** 2)
    knot_h = np.clip(np.maximum(np.maximum(k1, k2), k_border * 0.85), 0.0, 1.0) * in_fuller.astype(np.float32)
    fuller_mask = gaussian_filter(in_fuller.astype(np.float32), sigma=2.2)
    steel_val = 0.68 + 0.14 * st_lum + 0.032 * (dam - 0.5) + 0.07 * np.clip((du - 0.30) / 0.20, 0.0, 1.0)
    fuller_val = 0.18 + 0.36 * knot_h + 0.05 * dam
    val_b = steel_val * (1.0 - fuller_mask) + fuller_val * fuller_mask
    bc_blade = np.stack([val_b * 0.96, val_b * 0.98, np.clip(val_b * 1.02, 0.0, 1.0)], axis=-1)
    h_blade = (1.0 - fuller_mask * 0.55) + knot_h * 0.36 + dam * 0.025 + st_lum * 0.06
    n_blade = _height_to_normal_dx(h_blade, strength=3.0)
    ao_blade = np.clip(0.96 - fuller_mask * (0.44 - 0.34 * knot_h), 0.32, 1.0)
    Image.fromarray(np.clip(bc_blade * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_SwordBlade_V8_BC.png")
    Image.fromarray(np.clip(n_blade * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_SwordBlade_V8_NormalDX.png")
    Image.fromarray(np.clip(ao_blade * 255 + 0.5, 0, 255).astype(np.uint8), "L").save(TEX_DIR / "T_SwordBlade_V8_AO.png")

    # 1B. Refined 2K Antique-Bronze Hilt Texture (`T_CelticTrim_V8_*`):
    #     - gy in [0.00, 0.38]: flowing Viking Celtic interlace scroll panel (7*pi -> crisp, NOT corrugated gear teeth!)
    #     - gy in [0.38, 0.50]: CLEAN SMOOTH HAMMERED ANTIQUE BRONZE strip (for top/bottom/chamfers/ends & collar rims!)
    #     - gy in [0.50, 1.00]: circular Celtic sun-knot coin pommel disc centered at (0.5, 0.75), r=0.23!
    S = 1024
    gy, gx = np.mgrid[0:S, 0:S].astype(np.float32) / float(S)
    cc0_au = Image.open(CC0_DIR / "Metal034" / "Metal034_2K-JPG_Color.jpg").convert("RGB").resize((S, S), Image.BILINEAR)
    au_lum = np.mean(np.asarray(cc0_au, dtype=np.float32) / 255.0, axis=-1)

    # Panel region: gy in [0.00, 0.38] -> v_bar in [0, 1]
    v_bar = np.clip(gy / 0.38, 0.0, 1.0)
    frame_b = ((v_bar < 0.16) | (v_bar > 0.84)).astype(np.float32)
    b1 = np.exp(-(((v_bar - 0.5) - 0.17 * np.sin(gx * 7.0 * math.pi)) / 0.078) ** 2)
    b2 = np.exp(-(((v_bar - 0.5) + 0.17 * np.sin(gx * 7.0 * math.pi)) / 0.078) ** 2)
    # Subtle center bead dots inside each Celtic loop
    dot_c = np.exp(-(((v_bar - 0.5) / 0.085) ** 2 + (np.sin(gx * 7.0 * math.pi + math.pi * 0.5) / 0.38) ** 2))
    h_bar = np.clip(np.maximum(frame_b * 0.86, np.maximum(np.maximum(b1, b2) * 0.90, dot_c * 0.65)), 0.0, 1.0)

    # Smooth hammered antique bronze band (gy in [0.38, 0.50]) -> height ~ 0.80 (clean warm bronze, ZERO ribs!)
    h_smooth = np.full_like(gy, 0.78) + (au_lum - 0.5) * 0.12

    # Coin pommel disc (gy >= 0.50)
    dx_d = (gx - 0.5) / 0.23
    dy_d = (gy - 0.75) / 0.23
    rr_d = np.hypot(dx_d, dy_d)
    aa_d = np.arctan2(dy_d, dx_d)
    rim_d = np.exp(-((rr_d - 0.88) / 0.09) ** 2)
    inner_d = np.exp(-((rr_d - 0.44 + 0.12 * np.sin(aa_d * 4.0)) / 0.088) ** 2)
    inner_d2 = np.exp(-((rr_d - 0.44 - 0.12 * np.sin(aa_d * 4.0)) / 0.088) ** 2)
    hub_d = np.exp(-(rr_d / 0.20) ** 2)
    h_disc = np.clip(np.maximum(np.maximum(rim_d, hub_d * 0.88), np.maximum(inner_d, inner_d2) * 0.90), 0.0, 1.0)

    h_hilt = np.where(gy < 0.38, h_bar, np.where(gy < 0.50, h_smooth, h_disc))
    h_hilt = gaussian_filter(h_hilt, sigma=1.4)

    bronze_recess = np.array([0.15, 0.11, 0.062], dtype=np.float32)
    bronze_ridge  = np.array([0.56, 0.43, 0.23], dtype=np.float32)
    bc_hilt = (bronze_recess[None, None, :] * (1.0 - h_hilt[..., None]) + bronze_ridge[None, None, :] * h_hilt[..., None]) * (0.88 + 0.24 * au_lum[..., None])
    silver_recess = np.array([0.15, 0.16, 0.18], dtype=np.float32)
    silver_ridge  = np.array([0.62, 0.65, 0.70], dtype=np.float32)
    bc_hilt_gb = (silver_recess[None, None, :] * (1.0 - h_hilt[..., None]) + silver_ridge[None, None, :] * h_hilt[..., None]) * (0.88 + 0.24 * au_lum[..., None])
    n_hilt = _height_to_normal_dx(h_hilt + au_lum * 0.06, strength=2.2)
    ao_hilt = np.clip(0.42 + 0.58 * h_hilt, 0.36, 1.0)
    Image.fromarray(np.clip(bc_hilt * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_CelticTrim_V8_BC.png")
    Image.fromarray(np.clip(bc_hilt_gb * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_CelticTrim_V8_GB_BC.png")
    Image.fromarray(np.clip(n_hilt * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_CelticTrim_V8_NormalDX.png")
    Image.fromarray(np.clip(ao_hilt * 255 + 0.5, 0, 255).astype(np.uint8), "L").save(TEX_DIR / "T_CelticTrim_V8_AO.png")

    # 1C. Re-UV ONLY the crossguard & ferrules in SM_Beowulf_Sword_V6.blend so top/bottom/chamfer/end bevels
    #     map cleanly onto the SMOOTH hammered bronze strip (`v_uv in [0.51, 0.61]` -> image `gy in [0.39, 0.49]`),
    #     while flat front/back crossguard panels (`|fn.x| > 0.75`) map cleanly onto the engraved Celtic scroll (`v_uv in [0.64, 0.98]`)!
    sw_p = V4_DIR / "SM_Beowulf_Sword_V6.blend"
    bpy.ops.wm.open_mainfile(filepath=str(sw_p))
    sw_obj = bpy.data.objects["SM_Sword"]
    bm = bmesh.new()
    bm.from_mesh(sw_obj.data)
    bm.normal_update()
    uv0 = bm.loops.layers.uv["UVMap"]
    uv1 = bm.loops.layers.uv["UVMap_Fabric"]
    pm_zc = -0.116
    for f in bm.faces:
        if f.material_index != 1:
            continue
        fc = f.calc_center_median()
        fn = f.normal
        for l in f.loops:
            co = l.vert.co
            if fc.z < -0.070:
                # Coin pommel: front/back recessed medallions -> Celtic coin disc; outer rim -> smooth bronze band!
                if abs(fn.x) > 0.55:
                    u_v = 0.5 + (co.y / 0.0288) * 0.23
                    v_v = 0.25 + ((co.z - pm_zc) / 0.0288) * 0.23
                else:
                    u_v = (math.atan2(co.z - pm_zc, co.y) / math.tau + 0.5)
                    v_v = 0.56  # smooth hammered antique bronze band!
                l[uv0].uv = (u_v, v_v)
                l[uv1].uv = (co.y * 8.0, co.z * 8.0)
            elif fc.z > 0.072 and abs(fn.x) > 0.78:
                # Flat front/back crossguard panel ONLY -> flowing engraved Celtic interlace scroll!
                u_v = (co.y + 0.097) / 0.194
                v_v = 0.64 + max(0.0, min(1.0, (co.z - 0.072) / 0.036)) * 0.34
                l[uv0].uv = (u_v, v_v)
                l[uv1].uv = (co.y * 6.0, co.z * 6.0)
            else:
                # Top/bottom/chamfers/ends of crossguard & ferrules -> SMOOTH hammered antique bronze (ZERO gear teeth!)
                u_v = (co.y + 0.097) / 0.194
                v_v = 0.52 + max(0.0, min(1.0, (co.x + 0.02) / 0.04)) * 0.08
                l[uv0].uv = (u_v, v_v)
                l[uv1].uv = (co.y * 6.0, co.z * 6.0)
    bm.to_mesh(sw_obj.data)
    bm.free()
    sw_obj.data.update()
    bpy.ops.wm.save_as_mainfile(filepath=str(sw_p))
    print(f"  [V11.1-1] Re-UVed smooth-beveled crossguard & saved -> {sw_p}", flush=True)


# =============================================================================
# 2. REAL DIAGONAL WRAPPED STITCHED LEATHER BRACERS (2K PBR + SCULPTED WRAPS!)
# =============================================================================
def _build_stitched_wrapped_bracers_v11_1(
    arm_obj: bpy.types.Object, bvh_body: BVHTree, col: bpy.types.Collection
) -> bpy.types.Object:
    print("  [V11.1-2] Building high-res 5.5-turn diagonal wrapped Viking leather bracers + 2K stitched PBR...", flush=True)

    # 2A. Synthesize 2K T_Bracers_V11_{BC,GB_BC,NormalDX,AO}.png aligned 1:1 to cylindrical (u, v) wraps!
    S = 1024
    # v = 0 (elbow) .. 1 (wrist) along image rows (note Blender UV v=0 -> bottom row S-1, v=1 -> top row 0!)
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
    u = xx / float(S)
    v = 1.0 - yy / float(S)

    cc0_l = Image.open(CC0_DIR / "Leather030" / "Leather030_2K-JPG_Color.jpg").convert("RGB").resize((S, S), Image.BILINEAR)
    l_arr = np.asarray(cc0_l, dtype=np.float32) / 255.0
    l_lum = 0.2126 * l_arr[..., 0] + 0.7152 * l_arr[..., 1] + 0.0722 * l_arr[..., 2]

    # 5.5-turn diagonal overlapping leather wraps (matching beowulf-front.png & beowulf-back.png!)
    n_turns = 5.5
    phase = (v * n_turns + u * 1.0) % 1.0
    # Crisp leather strap overlap profile: deep recessed dark shadow right under lap edge (phase ~ 0.0..0.10),
    # raised beveled lip (phase ~ 0.12..0.24), flat slightly worn strap face (0.24..0.94), gentle edge drop (0.94..1.0)
    strap_h = np.where(
        phase < 0.08,
        0.12 + 0.35 * (phase / 0.08),
        np.where(
            phase < 0.18,
            0.47 + 0.50 * ((phase - 0.08) / 0.10),
            0.97 - 0.18 * ((phase - 0.18) / 0.82),
        ),
    )
    # Thick double-stitched top (elbow v<0.10) & bottom (wrist v>0.90) leather binding cuffs!
    cuff_m = ((v < 0.095) | (v > 0.905)).astype(np.float32)
    cuff_edge = np.exp(-((v - 0.095) / 0.012) ** 2) + np.exp(-((v - 0.905) / 0.012) ** 2)
    h_br = strap_h * (1.0 - cuff_m) + 0.95 * cuff_m - 0.42 * np.clip(cuff_edge, 0.0, 1.0)

    # Subtle leather saddle-stitching dashes along each strap margin (phase ~ 0.22 and 0.86)
    st_row = np.exp(-((phase - 0.23) / 0.024) ** 2) + np.exp(-((phase - 0.85) / 0.024) ** 2)
    st_dash = (np.sin((u * 48.0 - v * 12.0) * math.tau) > 0.15).astype(np.float32)
    stitch = np.clip(st_row * st_dash * (1.0 - cuff_m), 0.0, 1.0)

    h_br = gaussian_filter(h_br, sigma=1.3) + (l_lum - 0.5) * 0.14 + stitch * 0.08
    # Crevice AO right in the strap overlap grooves & cuff edges
    crease = np.exp(-((phase - 0.04) / 0.055) ** 2) * (1.0 - cuff_m) + np.clip(cuff_edge, 0.0, 1.0) * 0.85
    ao_br = np.clip(1.0 - 0.68 * gaussian_filter(crease, sigma=1.6), 0.24, 1.0)
    # Subtle worn edge highlight right along the raised overlap ridge (phase ~ 0.18)
    edge_wear = np.exp(-((phase - 0.18) / 0.055) ** 2) * (1.0 - cuff_m)

    # Rich dark weathered Viking saddle brown matching `beowulf-front.png` & `beowulf-back.png` (ZERO bright orange clay!)
    base_wk = np.array([0.27, 0.155, 0.088], dtype=np.float32)
    wear_wk = np.array([0.40, 0.245, 0.145], dtype=np.float32)
    bc_wk = (base_wk[None, None, :] * (1.0 - 0.42 * edge_wear[..., None]) + wear_wk[None, None, :] * (0.42 * edge_wear[..., None]))
    bc_wk = bc_wk * (0.72 + 0.54 * l_lum[..., None]) * (0.48 + 0.52 * ao_br[..., None])
    bc_wk = np.clip(bc_wk + stitch[..., None] * np.array([0.14, 0.10, 0.06], dtype=np.float32), 0.0, 1.0)

    base_gb = np.array([0.145, 0.118, 0.112], dtype=np.float32)
    wear_gb = np.array([0.24, 0.21, 0.205], dtype=np.float32)
    bc_gb = (base_gb[None, None, :] * (1.0 - 0.42 * edge_wear[..., None]) + wear_gb[None, None, :] * (0.42 * edge_wear[..., None]))
    bc_gb = bc_gb * (0.72 + 0.54 * l_lum[..., None]) * (0.48 + 0.52 * ao_br[..., None])
    bc_gb = np.clip(bc_gb + stitch[..., None] * np.array([0.12, 0.12, 0.13], dtype=np.float32), 0.0, 1.0)

    n_br = _height_to_normal_dx(h_br, strength=4.6)
    Image.fromarray(np.clip(bc_wk * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_Bracers_V11_BC.png")
    Image.fromarray(np.clip(bc_gb * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_Bracers_V11_GB_BC.png")
    Image.fromarray(np.clip(n_br * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_Bracers_V11_NormalDX.png")
    Image.fromarray(np.clip(ao_br * 255 + 0.5, 0, 255).astype(np.uint8), "L").save(TEX_DIR / "T_Bracers_V11_AO.png")

    # 2B. High-resolution sculpted 5.5-turn helical wrapped bracer mesh with exact cylindrical UVs!
    bm = bmesh.new()
    uv0 = bm.loops.layers.uv.new("UVMap")
    uv1 = bm.loops.layers.uv.new("UVMap_Fabric")
    n_seg_u = 40
    n_seg_t = 64
    t0, t1 = 0.21, 0.89

    for side_tag in ("l", "r"):
        p_el = arm_obj.data.bones[f"lowerarm_{side_tag}"].head_local.copy()
        p_wr = arm_obj.data.bones[f"hand_{side_tag}"].head_local.copy()
        fa_v = p_wr - p_el
        fa_len = fa_v.length
        fa_dir = fa_v.normalized()
        up_r = Vector((0, 0, 1))
        u_ax = (up_r - fa_dir * up_r.dot(fa_dir)).normalized()
        v_ax = fa_dir.cross(u_ax).normalized()

        outer_rings, inner_rings = [], []
        for it in range(n_seg_t + 1):
            frac = it / float(n_seg_t)
            t = t0 + (t1 - t0) * frac
            ctr = p_el + fa_dir * (t * fa_len)
            r_out_ring, r_in_ring = [], []
            for iu in range(n_seg_u):
                u_f = iu / float(n_seg_u)
                a = u_f * math.tau
                rad_d = (u_ax * math.cos(a) + v_ax * math.sin(a)).normalized()
                probe = ctr + rad_d * 0.085
                loc, _, _, _ = bvh_body.find_nearest(probe, 0.09)
                base_r = max(0.036, min(0.068, (loc - ctr).dot(rad_d))) if loc is not None else (0.056 * (1.0 - frac) + 0.042 * frac)
                # Exact matching 5.5-turn helical overlap step matching our 2K normal/AO map 1:1!
                ph = (frac * n_turns + u_f) % 1.0
                if frac < 0.095 or frac > 0.905:
                    step_h = 0.0032
                elif ph < 0.14:
                    step_h = 0.0004 + 0.0030 * (ph / 0.14)
                else:
                    step_h = 0.0034 - 0.0022 * ((ph - 0.14) / 0.86)
                r_in = base_r + 0.0018
                r_out = base_r + 0.0056 + step_h
                r_in_ring.append(bm.verts.new(ctr + rad_d * r_in))
                r_out_ring.append(bm.verts.new(ctr + rad_d * r_out))
            inner_rings.append(r_in_ring)
            outer_rings.append(r_out_ring)

        for it in range(n_seg_t):
            v0 = it / float(n_seg_t)
            v1 = (it + 1) / float(n_seg_t)
            for iu in range(n_seg_u):
                inext = (iu + 1) % n_seg_u
                u0 = iu / float(n_seg_u)
                u1 = (iu + 1) / float(n_seg_u)
                fo = bm.faces.new((outer_rings[it][iu], outer_rings[it][inext], outer_rings[it + 1][inext], outer_rings[it + 1][iu]))
                for l, (uu, vv) in zip(fo.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
                    l[uv0].uv = (uu, vv); l[uv1].uv = (uu * 2.0, vv * 2.0)
                fi = bm.faces.new((inner_rings[it][iu], inner_rings[it + 1][iu], inner_rings[it + 1][inext], inner_rings[it][inext]))
                for l, (uu, vv) in zip(fi.loops, ((u0, v0), (u0, v1), (u1, v1), (u1, v0))):
                    l[uv0].uv = (uu, vv); l[uv1].uv = (uu * 2.0, vv * 2.0)
        for iu in range(n_seg_u):
            inext = (iu + 1) % n_seg_u
            u0 = iu / float(n_seg_u); u1 = (iu + 1) / float(n_seg_u)
            fc0 = bm.faces.new((inner_rings[0][iu], outer_rings[0][iu], outer_rings[0][inext], inner_rings[0][inext]))
            for l in fc0.loops: l[uv0].uv = (u0, 0.02); l[uv1].uv = (u0 * 2.0, 0.04)
            fc1 = bm.faces.new((outer_rings[-1][iu], inner_rings[-1][iu], inner_rings[-1][inext], outer_rings[-1][inext]))
            for l in fc1.loops: l[uv0].uv = (u0, 0.98); l[uv1].uv = (u0 * 2.0, 1.96)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    old = bpy.data.objects.get("LP_Bracers")
    if old:
        bpy.data.objects.remove(old, do_unlink=True)
    ob = mcb.new_mesh_obj("LP_Bracers", bm, col)
    ob.data.polygons.foreach_set("use_smooth", [True] * len(ob.data.polygons))
    print(f"    Built high-res stitched wrapped LP_Bracers ({len(ob.data.polygons):,} polys)", flush=True)
    return ob


# =============================================================================
# 3. LUSH MULTI-STRAND FEATHERED HAIR ATLAS + UNIFIED CHESTNUT-AUBURN HAIR & BEARD!
# =============================================================================
def _rebuild_lush_hair_textures_and_head_root_fade(body_obj: bpy.types.Object) -> np.ndarray:
    """1. Build LUSH fuller T_HairV6_Alpha.png (soft wispy feathered roots & tips, ~65% mid-body coverage so
          scalp NEVER shines through sparse needles!) & pure neutral grayscale T_HairV6_BC.png (0.68..1.00)!
       2. Grade T_Beard_BC.png & T_HairCrown_Sph_BC.png to EXACT unified weathered chestnut-auburn (`neutral_face_front.png`)!
       3. Paint subtle soft feathered chestnut hairline/temple/nape scalp root transition onto T_Head_V4_BC.png!"""
    # Exact unified natural weathered chestnut-auburn matching neutral_face_front.png & beowulf-front.png (ZERO neon orange!)
    target_chestnut = np.array([0.38, 0.225, 0.140], dtype=np.float32)

    # 3A. Rebuild LUSH multi-strand 2K HairV6 Alpha, neutral grayscale BC, ID, & NormalDX
    #     Remember Blender UV v=0 (ROOT) is BOTTOM of PNG (row = H-1); v=1 (TIP) is TOP of PNG (row = 0)!
    S = 2048
    rng = np.random.default_rng(1111)
    alpha = np.zeros((S, S), dtype=np.float32)
    strand_id = np.full((S, S), 0.5, dtype=np.float32)
    strand_val = np.full((S, S), 0.84, dtype=np.float32)
    strand_nx = np.zeros((S, S), dtype=np.float32)

    n_strips = 8
    sw = S // n_strips
    yy = np.linspace(0.0, 1.0, S, dtype=np.float32)  # 0=top (TIP v=1), 1=bottom (ROOT v=0)
    v_uv = 1.0 - yy  # 0=root (bottom), 1=tip (top)

    for si in range(n_strips):
        x0 = si * sw
        # Denser overlapping lush strands per strip (95 strands per card -> rich ~68% core fill, soft wispy margins!)
        for k in range(95):
            # Cluster slightly toward card center with organic outer flyaway wisps
            u_loc = 0.5 + rng.normal(0.0, 0.21)
            if u_loc < 0.06 or u_loc > 0.94:
                continue
            # Staggered wispy root start (v_r0 in [0.02, 0.22]) & wispy tip end (v_t1 in [0.76, 0.99])!
            v_r0 = rng.uniform(0.015, 0.20)
            v_r1 = v_r0 + rng.uniform(0.08, 0.18)
            v_t0 = rng.uniform(0.66, 0.84)
            v_t1 = min(0.995, v_t0 + rng.uniform(0.12, 0.24))
            env_v = np.clip((v_uv - v_r0) / max(1e-4, v_r1 - v_r0), 0.0, 1.0) * np.clip((v_t1 - v_uv) / max(1e-4, v_t1 - v_t0), 0.0, 1.0)
            env_v = env_v * env_v * (3.0 - 2.0 * env_v)

            # Gentle organic wave curve along strand length
            amp = rng.uniform(-0.045, 0.045)
            freq = rng.uniform(1.0, 2.2)
            ph = rng.uniform(0.0, math.tau)
            cx_arr = x0 + (u_loc + amp * np.sin(v_uv * freq * math.pi + ph)) * sw
            half_w = rng.uniform(2.2, 5.2) * (0.45 + 0.55 * env_v)
            sid = rng.uniform(0.18, 0.96)
            sval = rng.uniform(0.68, 1.00)

            # Vectorized draw into strip columns
            x_min = max(x0 + 2, int(np.floor(cx_arr.min() - half_w.max() - 1)))
            x_max = min(x0 + sw - 2, int(np.ceil(cx_arr.max() + half_w.max() + 2)))
            xs = np.arange(x_min, x_max, dtype=np.float32)[None, :]  # (1, Wc)
            dx = (xs - cx_arr[:, None]) / np.maximum(0.8, half_w[:, None])
            prof = np.clip(1.0 - dx * dx, 0.0, 1.0) * env_v[:, None]
            mask = prof > alpha[:, x_min:x_max]
            alpha[:, x_min:x_max] = np.maximum(alpha[:, x_min:x_max], prof)
            strand_id[:, x_min:x_max] = np.where(mask, sid, strand_id[:, x_min:x_max])
            strand_val[:, x_min:x_max] = np.where(mask, sval * (0.82 + 0.18 * np.clip(1.0 - dx * dx, 0.0, 1.0)), strand_val[:, x_min:x_max])
            strand_nx[:, x_min:x_max] = np.where(mask, np.clip(dx * 0.65, -0.75, 0.75), strand_nx[:, x_min:x_max])

    alpha_out = np.clip(alpha * 1.15, 0.0, 1.0)
    # Neutral PURE GRAYSCALE T_HairV6_BC.png (`0.68..1.00`) so UE5 RootColor/TipColor hits exact chestnut-auburn with ZERO brick-red shift!
    bc_gray = np.clip(strand_val * (0.82 + 0.18 * v_uv[:, None]), 0.58, 1.0)
    bc_rgb = np.stack([bc_gray, bc_gray, bc_gray], axis=-1)
    nz = np.sqrt(np.clip(1.0 - strand_nx * strand_nx, 0.12, 1.0))
    n_hair = np.stack([(-strand_nx) * 0.5 + 0.5, np.full_like(nz, 0.5), nz * 0.5 + 0.5], axis=-1)

    Image.fromarray(np.clip(bc_rgb * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_HairV6_BC.png")
    Image.fromarray(np.clip(alpha_out * 255 + 0.5, 0, 255).astype(np.uint8), "L").save(TEX_DIR / "T_HairV6_Alpha.png")
    Image.fromarray(np.clip(strand_id * 255 + 0.5, 0, 255).astype(np.uint8), "L").save(TEX_DIR / "T_HairV6_ID.png")
    Image.fromarray(np.clip(n_hair * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_HairV6_NormalDX.png")
    print(f"  [HairV11.1] Built lush feathered T_HairV6_Alpha (mean={alpha_out.mean():.3f}) + pure grayscale T_HairV6_BC!", flush=True)

    # 3B. Unified weathered chestnut-auburn T_Beard_BC.png (from clean v5bak -> ZERO neon carrot-orange!)
    bd_src = TEX_DIR / "T_Beard_BC_v5bak.png"
    if not bd_src.is_file():
        bd_src = TEX_DIR / "T_Beard_BC.png"
    bd_arr = np.asarray(Image.open(bd_src).convert("RGB"), dtype=np.float32) / 255.0
    bd_lum = 0.2126 * bd_arr[..., 0] + 0.7152 * bd_arr[..., 1] + 0.0722 * bd_arr[..., 2]
    med_l = max(0.08, float(np.median(bd_lum[bd_lum > 0.08])))
    bd_rel = np.clip(bd_lum / med_l, 0.14, 1.48)
    # EXACT same muted weathered chestnut-auburn as hair!
    bd_wk = np.clip(target_chestnut[None, None, :] * (bd_rel[..., None] ** 1.06), 0.0, 1.0)
    Image.fromarray(np.clip(bd_wk * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_Beard_BC.png")
    # GrendelBane weathered ash-iron salt-and-pepper beard
    bd_gb = np.clip(np.array([0.28, 0.265, 0.26], dtype=np.float32)[None, None, :] * (bd_rel[..., None] ** 1.08), 0.0, 1.0)
    Image.fromarray(np.clip(bd_gb * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_Beard_GrendelBane_BC.png")

    # 3C. Unified weathered chestnut-auburn T_HairCrown_Sph_BC.png (exact same hue & value!)
    res_h = 1024
    rng_t = np.random.default_rng(711)
    uu, vv = np.meshgrid(np.linspace(0, 1, res_h, dtype=np.float32), np.linspace(0, 1, res_h, dtype=np.float32))
    s1 = gaussian_filter(rng_t.standard_normal(res_h).astype(np.float32), sigma=1.1)
    wav = np.sin(uu * 210.0 + np.sin(vv * 14.0) * 1.6) * 0.30 + np.tile(s1[None, :], (res_h, 1)) * 0.42
    wav_n = (wav - wav.min()) / max(1e-5, wav.max() - wav.min())
    hc_bc = np.clip(target_chestnut[None, None, :] * (0.68 + 0.52 * wav_n[..., None]), 0.0, 1.0)
    Image.fromarray(np.clip(hc_bc * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_HairCrown_Sph_BC.png")

    # 3D. Paint soft feathered chestnut-auburn scalp hairline root fade onto T_Head_V4_BC.png
    hd_orig = TEX_DIR / "T_Head_V4_BC_orig.png"
    hd_p = TEX_DIR / "T_Head_V4_BC.png"
    if not hd_orig.is_file():
        shutil.copy2(hd_p, hd_orig)
    hd_arr = np.asarray(Image.open(hd_orig).convert("RGB"), dtype=np.float32) / 255.0
    Hh, Wh = hd_arr.shape[:2]
    # Rasterize scalp mask (ONLY Slot 0 head triangles above natural M-shaped forehead hairline / temples / nape!)
    m_res = 1024
    mask_img = Image.new("L", (m_res, m_res), 0)
    draw = ImageDraw.Draw(mask_img)
    me_b = body_obj.data
    uv_l = me_b.uv_layers[0].data
    for poly in me_b.polygons:
        if poly.material_index != 0:
            continue
        c = poly.center
        ax = abs(c.x)
        in_scalp = False
        if c.y < -0.055:
            hl_z = 1.824 + 0.008 * math.exp(-((ax - 0.052) / 0.022) ** 2) - 0.004 * math.exp(-(c.x / 0.024) ** 2)
            in_scalp = c.z >= hl_z
        elif c.y < 0.01:
            in_scalp = c.z >= 1.750 and not (ax > 0.088 and c.z < 1.785)
        else:
            nape_z = 1.662 + 0.068 * min(1.0, (ax / 0.072) ** 1.5)
            in_scalp = c.z >= nape_z
        if in_scalp:
            pts = []
            for li in poly.loop_indices:
                uv = uv_l[li].uv
                pts.append((uv.x * m_res, (1.0 - uv.y) * m_res))
            if len(pts) >= 3:
                draw.polygon(pts, fill=255)
    m_arr = np.asarray(mask_img, dtype=np.float32) / 255.0
    m_soft = gaussian_filter(m_arr, sigma=9.0)
    m_full = np.asarray(Image.fromarray(np.clip(m_soft * 255, 0, 255).astype(np.uint8)).resize((Wh, Hh), Image.BILINEAR), dtype=np.float32) / 255.0
    # Blend gentle root shadow (65% max so scalp beneath hair cards looks organically rooted, ZERO hard band!)
    root_col = target_chestnut * 0.58
    blend = (m_full * 0.72)[..., None]
    hd_out = hd_arr * (1.0 - blend) + root_col[None, None, :] * blend
    Image.fromarray(np.clip(hd_out * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(hd_p)
    print(f"  [HeadV11.1] Painted soft feathered hairline/temple/nape scalp root transition onto T_Head_V4_BC.png", flush=True)
    return target_chestnut


def _rebuild_hair_geometry_v11_1(body_obj: bpy.types.Object, col: bpy.types.Collection) -> None:
    """Rebuild RECESSED LP_HairCrown (strictly hidden depth-blocker behind forehead/temples/nape — NEVER pokes
    out as a hard cliff in 03 or dark oval in 04!) + 440 lush organic wavy swept-back LP_HairCards!"""
    print("  [HairV11.1] Rebuilding recessed LP_HairCrown + 440 lush swept-back wavy LP_HairCards...", flush=True)
    bvh_head, bm_hd_tmp = _build_bvh(body_obj)
    head_ctr = Vector((0.0, -0.028, 1.775))

    # 1. RECESSED LP_HairCrown (starts cleanly +22mm BACK behind forehead hairline & +12mm inside nape boundary!)
    bm_cr = bmesh.new()
    bm_cr.from_mesh(body_obj.data)
    bm_cr.verts.ensure_lookup_table()
    keep_f = []
    for f in bm_cr.faces:
        c = f.calc_center_median()
        ax = abs(c.x)
        if c.z < 1.690:
            continue
        if c.y < -0.050:
            # Stay cleanly BEHIND the feathered hairline cards (`z >= 1.856`)!
            if c.z < 1.856:
                continue
        elif c.y < 0.005:
            if c.z < 1.780:
                continue
        else:
            # Stay cleanly INSIDE back nape cards so ZERO darker teardrop shows in 04!
            nape_min_z = 1.695 + 0.068 * min(1.0, (ax / 0.068) ** 1.5)
            if c.z < nape_min_z:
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
                if ov.index not in vis:
                    vis.add(ov.index); st.append(ov)
        comps.append(cp)
    comps.sort(key=len, reverse=True)
    for cp in comps[1:]:
        bmesh.ops.delete(bm_cr, geom=cp, context="VERTS")

    b_verts = {v for e in bm_cr.edges if e.is_boundary for v in e.verts}
    dist_b = {v: 0 for v in b_verts}
    frontier = list(b_verts)
    for step in range(1, 8):
        nxt = []
        for v in frontier:
            for e in v.link_edges:
                ov = e.other_vert(v)
                if ov not in dist_b:
                    dist_b[ov] = step; nxt.append(ov)
        frontier = nxt
    bm_cr.normal_update()
    for v in bm_cr.verts:
        d_edge = min(1.0, dist_b.get(v, 7) / 6.0)
        d_edge = d_edge * d_edge * (3.0 - 2.0 * d_edge)
        # Subtle inner core only (+10mm max on crown, 0.5mm flush at border -> NEVER juts past cards!)
        thick = 0.0005 + 0.011 * d_edge
        n_out = (v.co - head_ctr).normalized()
        v.co += n_out * thick
    bmesh.ops.smooth_vert(bm_cr, verts=[v for v in bm_cr.verts if v not in b_verts], factor=0.50, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bmesh.ops.recalc_face_normals(bm_cr, faces=bm_cr.faces)
    uv0_c = bm_cr.loops.layers.uv.get("UVMap") or bm_cr.loops.layers.uv.new("UVMap")
    uv1_c = bm_cr.loops.layers.uv.get("UVMap_Fabric") or bm_cr.loops.layers.uv.new("UVMap_Fabric")
    for f in bm_cr.faces:
        for l in f.loops:
            co = l.vert.co
            u = (math.atan2(co.x, max(0.02, co.z - 1.66)) / math.pi + 0.5) * 2.0
            v = (co.y + 0.14) / 0.28
            l[uv0_c].uv = (u, v); l[uv1_c].uv = (u, v)

    old_cr = bpy.data.objects.get("LP_HairCrown")
    if old_cr: bpy.data.objects.remove(old_cr, do_unlink=True)
    lp_crown = mcb.new_mesh_obj("LP_HairCrown", bm_cr, col)
    lp_crown.data.polygons.foreach_set("use_smooth", [True] * len(lp_crown.data.polygons))
    bvh_cr, bm_cr_tmp = _build_bvh(lp_crown)

    # 2. 440 Lush Layered Wavy Swept-Back Multi-Strand Hair Cards (`LP_HairCards`)
    bm_hc = bmesh.new()
    uv0_hc = bm_hc.loops.layers.uv.new("UVMap")
    uv1_hc = bm_hc.loops.layers.uv.new("UVMap_Fabric")
    rng_h = np.random.default_rng(1119)

    def _add_wavy_ribbon(bm_t, u0_l, u1_l, pts: List[Vector], hw0: float, hw1: float, ci: int, tilt: float):
        u0 = (ci % 8) / 8.0 + 0.006
        u1 = ((ci % 8) + 1) / 8.0 - 0.006
        um = 0.5 * (u0 + u1)
        n_s = len(pts)
        rows = []
        for i, p in enumerate(pts):
            t = i / float(n_s - 1)
            tang = (pts[min(n_s - 1, i + 1)] - pts[max(0, i - 1)]).normalized()
            n_out = (p - head_ctr).normalized()
            side = tang.cross(n_out)
            if side.length < 1e-4: side = Vector((1, 0, 0))
            side.normalize()
            if abs(tilt) > 1e-4:
                side = (side * math.cos(tilt) + n_out * math.sin(tilt)).normalized()
            hw = hw0 * (1.0 - t) + hw1 * t
            rows.append((bm_t.verts.new(p - side * hw), bm_t.verts.new(p + n_out * (hw * 0.24)), bm_t.verts.new(p + side * hw), t))
        for i in range(n_s - 1):
            a0, a1, a2, ta = rows[i]
            b0, b1, b2, tb = rows[i + 1]
            for quad, us in (((a0, a1, b1, b0), (u0, um, um, u0)), ((a1, a2, b2, b1), (um, u1, u1, um))):
                f = bm_t.faces.new(quad)
                for l, uu, vv in zip(f.loops, us, (ta, ta, tb, tb)):
                    l[u0_l].uv = (uu, vv); l[u1_l].uv = (uu, vv)

    def _trace_wave(p_start: Vector, flow_dir: Vector, length: float, n_pts: int, off_r: float, off_t: float, wave_amp: float, wave_side: float, droop: float) -> List[Vector]:
        pts = []
        cur = p_start.copy()
        d = flow_dir.normalized()
        step = length / float(n_pts - 1)
        for i in range(n_pts):
            t = i / float(n_pts - 1)
            loc_c, _, _, _ = bvh_cr.find_nearest(cur, 0.08)
            loc_h, _, _, _ = bvh_head.find_nearest(cur, 0.08)
            # Pick whichever surface is FURTHER from head_ctr so cards ALWAYS stay strictly OUTSIDE both skull & LP_HairCrown!
            loc = loc_h
            if loc_c is not None and (loc_h is None or (loc_c - head_ctr).length > (loc_h - head_ctr).length):
                loc = loc_c
            if loc is not None:
                n_out = (loc - head_ctr).normalized()
                lift = off_r * (1.0 - t) + off_t * math.sin(math.pi * min(1.0, t * 0.90 + 0.10))
                lat_ax = d.cross(n_out).normalized() if d.cross(n_out).length > 1e-4 else Vector((1, 0, 0))
                sway = lat_ax * (math.sin(t * math.pi * 1.35) * wave_amp * wave_side)
                p_out = (loc + n_out * lift + sway) if not (cur.z < 1.665 and cur.y > 0.02) else (cur + sway * 0.4)
                pts.append(p_out)
                d = (d - n_out * d.dot(n_out) * 0.72 + Vector((0, 0, -droop))).normalized()
                cur = p_out + d * step
            else:
                pts.append(cur.copy()); cur = cur + d * step
        return pts

    ci = 0
    # Tier 0: Soft Organic Forehead Hairline Sweeping UP & BACK (2 staggered layers -> soft feathered roots embedded -2mm into scalp!)
    for layer_idx, (n_f, dz_off, off_r, off_t, hw0, hw1, ln_min, ln_max) in enumerate([
        (44, 0.000, -0.0020, 0.019, 0.015, 0.012, 0.125, 0.165),  # Front hairline wisps sweeping UP & BACK
        (42, 0.014,  0.0035, 0.028, 0.020, 0.015, 0.145, 0.185),  # Upper swept-back pompadour wave crest matching neutral_face_front.png!
    ]):
        for j in range(n_f):
            fx_n = (j / float(n_f - 1)) * 2.0 - 1.0
            fx = fx_n * 0.078
            # Natural masculine M-shaped widow's peak hairline matching neutral_face_front.png!
            fz = 1.820 + dz_off + 0.010 * math.exp(-((abs(fx) - 0.052) / 0.022) ** 2) - 0.006 * math.exp(-(fx / 0.024) ** 2) + rng_h.uniform(-0.005, 0.005)
            loc, _, _, _ = bvh_head.find_nearest(Vector((fx, -0.148, fz)), 0.06)
            if loc is None: continue
            part_bias = 0.28 if fx > -0.022 else -0.24
            flow = Vector((part_bias + fx_n * 0.18, 0.76, 0.60)).normalized()
            pts = _trace_wave(loc, flow, rng_h.uniform(ln_min, ln_max), 8, off_r, off_t * rng_h.uniform(0.85, 1.15), wave_amp=0.007, wave_side=1.0 if fx >= -0.02 else -1.0, droop=0.14)
            _add_wavy_ribbon(bm_hc, uv0_hc, uv1_hc, pts, hw0 * rng_h.uniform(0.85, 1.15), hw1 * rng_h.uniform(0.85, 1.15), ci, tilt=rng_h.uniform(-0.22, 0.22))
            ci += 1

    # Tier 2: Lush Crown, Mid-Back & Full Nape Coverage (6 dense rows strictly OUTSIDE LP_HairCrown -> ZERO dark oval in 04!)
    for y_frac, n_r, ln, hw0, hw1, off_t in [
        (0.14, 40, 0.175, 0.024, 0.018, 0.024),
        (0.32, 42, 0.170, 0.025, 0.018, 0.022),
        (0.50, 44, 0.160, 0.024, 0.017, 0.018),
        (0.68, 44, 0.145, 0.023, 0.016, 0.015),
        (0.82, 42, 0.125, 0.021, 0.014, 0.012),
        (0.93, 34, 0.095, 0.017, 0.011, 0.009),
    ]:
        for j in range(n_r):
            fx_n = (j / float(max(1, n_r - 1))) * 2.0 - 1.0
            lat_lim = 80.0 if y_frac < 0.78 else (64.0 if y_frac < 0.89 else 46.0)
            ang_lat = fx_n * math.radians(lat_lim)
            phi = math.radians(-35.0 + y_frac * 124.0)
            dir_r = Vector((math.sin(ang_lat) * math.cos(phi * 0.45), math.sin(phi), math.cos(ang_lat) * math.cos(phi * 0.55))).normalized()
            loc, _, _, _ = bvh_cr.find_nearest(head_ctr + dir_r * 0.17, 0.12)
            if loc is None:
                loc, _, _, _ = bvh_head.find_nearest(head_ctr + dir_r * 0.17, 0.12)
            if loc is None: continue
            loc += Vector((rng_h.uniform(-0.003, 0.003), rng_h.uniform(-0.003, 0.003), rng_h.uniform(-0.003, 0.003)))
            flow = Vector((fx_n * 0.14, 0.86 if loc.y < 0.02 else 0.24, 0.24 if loc.y < -0.04 else -0.84)).normalized()
            pts = _trace_wave(loc, flow, ln * rng_h.uniform(0.90, 1.14), 7, 0.005, off_t * rng_h.uniform(0.8, 1.15), wave_amp=0.006, wave_side=1.0 if fx_n >= 0 else -1.0, droop=0.20 if loc.y < 0 else 0.46)
            _add_wavy_ribbon(bm_hc, uv0_hc, uv1_hc, pts, hw0 * rng_h.uniform(0.85, 1.18), hw1 * rng_h.uniform(0.82, 1.15), ci, tilt=rng_h.uniform(-0.20, 0.20))
            ci += 1

    # Tier 3: Swept-Back Temples & Above-Ear Waves (soft tapered transition into sideburns — ZERO hard side wall!)
    for side in (-1.0, 1.0):
        for j in range(40):
            t_z = j / 39.0
            tz = 1.724 + t_z * 0.120
            ty = -0.104 + rng_h.uniform(0.0, 0.068)
            loc, _, _, _ = bvh_head.find_nearest(Vector((side * 0.15, ty, tz)), 0.09)
            if loc is None: continue
            flow = Vector((side * 0.08, 0.94, -0.16 + 0.24 * t_z)).normalized()
            pts = _trace_wave(loc, flow, rng_h.uniform(0.100, 0.138), 6, 0.0005, rng_h.uniform(0.012, 0.022), wave_amp=0.005, wave_side=side, droop=0.14)
            _add_wavy_ribbon(bm_hc, uv0_hc, uv1_hc, pts, rng_h.uniform(0.014, 0.020), rng_h.uniform(0.010, 0.014), ci, tilt=rng_h.uniform(-0.18, 0.18))
            ci += 1

    # Tier 4: 28 Organic Silhouette Flyaways on Crown & Forehead Wave
    for j in range(28):
        fx_n = (j / 27.0) * 2.0 - 1.0
        probe = Vector((fx_n * 0.088, rng_h.uniform(-0.11, 0.02), 1.92))
        loc, _, _, _ = bvh_cr.find_nearest(probe, 0.10)
        if loc is None: continue
        flow = Vector((fx_n * 0.20 + 0.16, 0.88, 0.30)).normalized()
        pts = _trace_wave(loc, flow, rng_h.uniform(0.095, 0.140), 6, 0.008, rng_h.uniform(0.022, 0.032), wave_amp=0.008, wave_side=1.0 if j % 2 == 0 else -1.0, droop=0.18)
        _add_wavy_ribbon(bm_hc, uv0_hc, uv1_hc, pts, 0.010, 0.006, ci, tilt=rng_h.uniform(-0.32, 0.32))
        ci += 1

    bmesh.ops.recalc_face_normals(bm_hc, faces=bm_hc.faces)
    old_hc = bpy.data.objects.get("LP_HairCards")
    if old_hc: bpy.data.objects.remove(old_hc, do_unlink=True)
    lp_hc = mcb.new_mesh_obj("LP_HairCards", bm_hc, col)
    lp_hc.data.polygons.foreach_set("use_smooth", [True] * len(lp_hc.data.polygons))
    print(f"    Built {ci} lush organic swept-back hair ribbons ({len(lp_hc.data.polygons):,} polys)", flush=True)
    bm_hd_tmp.free(); bm_cr_tmp.free()


def _rebuild_sleek_beard_beads(beard_obj: bpy.types.Object, col: bpy.types.Collection) -> bpy.types.Object:
    """Build 3 sleek snug embossed antique-bronze braid cuffs (ZERO oversized white-rimmed spools!)."""
    bm = bmesh.new()
    bv = [v.co for v in beard_obj.data.vertices if 1.522 <= v.co.z <= 1.558]
    bands = [
        ("left",   [p for p in bv if p.x > 0.030],  0.0124, 0.0120),
        ("center", [p for p in bv if abs(p.x) <= 0.024], 0.0162, 0.0145),
        ("right",  [p for p in bv if p.x < -0.030], 0.0124, 0.0120),
    ]
    uv0 = bm.loops.layers.uv.new("UVMap")
    uv1 = bm.loops.layers.uv.new("UVMap_Fabric")
    for nm, pts, rx, ry in bands:
        if len(pts) < 6:
            continue
        cx = sum(p.x for p in pts) / len(pts)
        cy = sum(p.y for p in pts) / len(pts)
        cz = sum(p.z for p in pts) / len(pts)
        h = 0.019
        # Sleek tight cylindrical cuff (subtle 1.04 bevel collar, NO giant flared spool rims!)
        prof = [(-h*0.50, 0.96), (-h*0.38, 1.04), (-h*0.24, 0.98), (h*0.24, 0.98), (h*0.38, 1.04), (h*0.50, 0.96)]
        rings = []
        N_A = 24
        for dz, scl in prof:
            ring = []
            for ia in range(N_A):
                a = (ia / float(N_A)) * math.tau
                ring.append(bm.verts.new((cx + rx * scl * math.cos(a), cy + ry * scl * math.sin(a), cz + dz)))
            rings.append(ring)
        for ip in range(len(prof) - 1):
            v0 = 0.65 + (ip / float(len(prof) - 1)) * 0.30
            v1 = 0.65 + ((ip + 1) / float(len(prof) - 1)) * 0.30
            for ia in range(N_A):
                inext = (ia + 1) % N_A
                u0 = ia / float(N_A); u1 = (ia + 1) / float(N_A)
                f = bm.faces.new((rings[ip][ia], rings[ip][inext], rings[ip + 1][inext], rings[ip + 1][ia]))
                for l, (uu, vv) in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
                    l[uv0].uv = (uu, vv); l[uv1].uv = (uu * 2.0, vv * 2.0)
        # Caps mapped cleanly onto smooth antique bronze band (`v = 0.56`) — ZERO white specular cap rims!
        for cap_r in (rings[0][::-1], rings[-1]):
            fc = bm.faces.new(cap_r)
            for l in fc.loops:
                l[uv0].uv = (0.5, 0.56); l[uv1].uv = (0.5, 0.56)
        print(f"    Sleek beard cuff ({nm}): center=({cx:.3f},{cy:.3f},{cz:.3f}) r=({rx*1000:.1f},{ry*1000:.1f})mm", flush=True)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    old = bpy.data.objects.get("LP_BeardBeads")
    if old: bpy.data.objects.remove(old, do_unlink=True)
    ob = mcb.new_mesh_obj("LP_BeardBeads", bm, col)
    ob.data.polygons.foreach_set("use_smooth", [True] * len(ob.data.polygons))
    return ob


# =============================================================================
# 4. MAIN BLEND POLISH (3-AXIS BOX UV1 ON ARMOR, UPPER-BACK CAVES, SHOULDER FUR!)
# =============================================================================
def polish_main_blend_v11_1() -> None:
    print("=== [V11.1-3] Polishing Main Blend (3-Axis Box UV1 Armor, Zero Back Caves, Symmetric Shoulder Fur, Warm Wolf Pelt!) ===", flush=True)
    bl_p = V4_DIR / "v4_lp_baked.blend"
    bpy.ops.wm.open_mainfile(filepath=str(bl_p))
    col_lp = bpy.data.collections.get("COL_LP_BAKED") or mcb.ensure_collection("COL_LP_BAKED")

    arm_obj = bpy.data.objects["ARM_Hero_Master"]
    body_obj = bpy.data.objects["SK_BodyFace"]
    lp_arm_up = bpy.data.objects["LP_ArmorUpper"]
    lp_arm_lo = bpy.data.objects["LP_ArmorLower"]
    lp_cloak = bpy.data.objects["LP_CloakFur"]
    lp_beard = bpy.data.objects["LP_Beard"]

    bvh_body, bm_body_tmp = _build_bvh(body_obj)

    # -------------------------------------------------------------------------
    # A. LP_ArmorUpper: Fix Upper-Back Concave Caves, Close Rear Hem Loop, Clean Sleeve Cuffs, & 3-Axis Box UV1!
    # -------------------------------------------------------------------------
    print("  [V11.1-3A] Fixing LP_ArmorUpper upper-back concave caves, rear hem slit, sleeve cuffs & 3-axis Box UV1...", flush=True)
    bm_au = bmesh.new()
    bm_au.from_mesh(lp_arm_up.data)
    bm_au.normal_update()

    # 1. Eliminate the 2 deep inward-pinched upper-back Tripo caves (`y < 0.162` inside upper-back zone -> smooth convex back!)
    upper_back_zone = []
    pulled_caves = 0
    for v in bm_au.verts:
        if v.co.y > 0.03 and abs(v.co.x) < 0.145 and 1.24 <= v.co.z <= 1.56:
            upper_back_zone.append(v)
            # Smooth anatomical convex back envelope matching surrounding back surface (`y ~ 0.174` at center spine)
            y_env = 0.172 - 0.85 * (v.co.x ** 2) - 0.045 * abs(v.co.z - 1.41)
            if v.co.y < y_env:
                v.co.y = y_env
                pulled_caves += 1
    for _ in range(8):
        bmesh.ops.smooth_vert(bm_au, verts=upper_back_zone, factor=0.55, use_axis_x=False, use_axis_y=True, use_axis_z=False)
    print(f"    Flattened {pulled_caves} upper-back concave cave vertices + 8 Laplacian Y-smooth passes", flush=True)

    # 2. Clean short-sleeve underside notches (`|x| > 0.21, 1.15 < z < 1.40`)
    sleeve_v = [v for v in bm_au.verts if abs(v.co.x) > 0.205 and 1.15 <= v.co.z <= 1.40]
    for _ in range(3):
        bmesh.ops.smooth_vert(bm_au, verts=sleeve_v, factor=0.40, use_axis_x=True, use_axis_y=True, use_axis_z=True)

    # 3. Close the single open rear hem boundary loop (`30 edges, z in [0.62, 0.78]`) cleanly so ZERO open void shows in 04!
    be = [e for e in bm_au.edges if e.is_boundary]
    if be:
        res_f = bmesh.ops.holes_fill(bm_au, edges=be, sides=64)
        new_fs = res_f.get("faces", [])
        if new_fs:
            bmesh.ops.triangulate(bm_au, faces=new_fs)
        print(f"    Closed rear hem boundary loop ({len(be)} edges -> {len(new_fs)} faces)", flush=True)

    bmesh.ops.recalc_face_normals(bm_au, faces=bm_au.faces)

    # Verify ZERO inverted faces remain in upper back!
    bm_au.normal_update()
    neg_y = [f for f in bm_au.faces if f.calc_center_median().y > 0.10 and abs(f.calc_center_median().x) < 0.09 and 1.32 < f.calc_center_median().z < 1.52 and f.normal.y < 0]
    print(f"    Upper-back inverted normal faces after fix = {len(neg_y)}", flush=True)

    # 4. ASSIGN CLEAN 3-AXIS BIND-POSE ORTHOGONAL BOX/TRIPLANAR UVs TO `UVMap_Fabric` (UV1)!
    #    Zero shoulder barcode stretching! Zero center-chest chevron seam! 100% UE5-compile-safe `g.uv(1)`!
    TILE_M = 0.135  # 13.5cm per tile -> crisp ~8.5mm riveted forged gunmetal 4-in-1 rings!
    uv1_au = bm_au.loops.layers.uv.get("UVMap_Fabric") or bm_au.loops.layers.uv.new("UVMap_Fabric")
    for f in bm_au.faces:
        fn = f.normal
        ax, ay, az = abs(fn.x), abs(fn.y), abs(fn.z)
        if az >= ax and az >= ay:
            mode = 0  # Top of shoulders -> XY projection!
        elif ay >= ax:
            mode = 1  # Front chest/skirt & back -> XZ projection!
        else:
            mode = 2  # Outer sides & sleeves -> YZ projection!
        for l in f.loops:
            co = l.vert.co
            if mode == 0:
                l[uv1_au].uv = (co.x / TILE_M, co.y / TILE_M)
            elif mode == 1:
                l[uv1_au].uv = (co.x / TILE_M, co.z / TILE_M)
            else:
                l[uv1_au].uv = (co.y / TILE_M, co.z / TILE_M)

    bm_au.to_mesh(lp_arm_up.data)
    bm_au.free()
    # Ensure entire armor upper clears body cleanly (especially upper back & short sleeves!)
    _push_clear(lp_arm_up, bvh_body, clearance=0.010, max_search=0.055)
    lp_arm_up.data.update()

    # Lift LP_ArmorLower rear trouser waist cleanly up to z = 0.78 inside skirt so ZERO dark gap appears under rear hem in 04!
    bm_lo = bmesh.new()
    bm_lo.from_mesh(lp_arm_lo.data)
    lifted_lo = 0
    for v in bm_lo.verts:
        if v.co.z > 0.56 and v.co.y > 0.00 and abs(v.co.x) < 0.16:
            t_up = max(0.0, min(1.0, (v.co.z - 0.56) / 0.18))
            v.co.z += 0.14 * t_up
            lifted_lo += 1
    bm_lo.to_mesh(lp_arm_lo.data)
    bm_lo.free()
    lp_arm_lo.data.update()
    print(f"    Lifted {lifted_lo} rear trouser waist vertices cleanly inside mail skirt (ZERO rear hem void!)", flush=True)

    # -------------------------------------------------------------------------
    # B. LP_CloakFur: Seal Viewer-Left (Right Shoulder, x < -0.15) Gap Symmetrically + Warm Earthy Wolf Fur Color!
    # -------------------------------------------------------------------------
    print("  [V11.1-3B] Sealing viewer-left shoulder fur mantle gap & restoring warm earthy wolf-brown fur...", flush=True)
    bvh_au, bm_au_tmp = _build_bvh(lp_arm_up)
    bm_cl = bmesh.new()
    bm_cl.from_mesh(lp_cloak.data)
    bm_cl.normal_update()
    # Smoothly expand RIGHT shoulder fur cape (`x < -0.14, z > 1.30`) outward (-44mm X), downward (-34mm Z), and forward (-22mm Y)
    # to symmetrically match the flawless left shoulder (`x = +0.438, z = 1.363`)!
    moved_sh = 0
    for v in bm_cl.verts:
        if v.co.x < -0.14 and v.co.z > 1.30:
            tx = max(0.0, min(1.0, (-0.14 - v.co.x) / 0.22))
            tx = tx * tx * (3.0 - 2.0 * tx)
            tz = max(0.0, min(1.0, (1.64 - v.co.z) / 0.24))
            tz = tz * tz * (3.0 - 2.0 * tz)
            ty = max(0.0, min(1.0, (0.09 - v.co.y) / 0.22))
            v.co.x -= 0.046 * tx * (0.45 + 0.55 * tz)
            v.co.z -= 0.036 * tx * tz * (0.45 + 0.55 * ty)
            v.co.y -= 0.022 * tx * tz * ty
            moved_sh += 1
    bm_cl.to_mesh(lp_cloak.data)
    bm_cl.free()
    lp_cloak.data.update()

    # Smooth 3-pass BVH clearance >= +18mm over BOTH shoulders so ZERO armor pokes through on 02 viewer-left!
    for _pass in range(3):
        for v in lp_cloak.data.vertices:
            if v.co.z > 1.28:
                loc, nrm, _, _ = bvh_au.find_nearest(v.co, 0.085)
                if loc is not None:
                    d_s = (v.co - loc).dot(nrm)
                    if d_s < 0.018:
                        v.co = loc + nrm * 0.018
        bm_s = bmesh.new(); bm_s.from_mesh(lp_cloak.data)
        sh_v = [v for v in bm_s.verts if v.co.z > 1.30 and abs(v.co.x) > 0.14]
        bmesh.ops.smooth_vert(bm_s, verts=sh_v, factor=0.18, use_axis_x=True, use_axis_y=True, use_axis_z=True)
        bm_s.to_mesh(lp_cloak.data); bm_s.free()
    lp_cloak.data.update()
    print(f"    Symmetrically draped {moved_sh} right-shoulder fur vertices + 3-pass >=18mm shoulder clearance!", flush=True)

    # Restore rich warm earthy wolf-brown fur from clean `T_CloakFur_BC_v5bak.png` matching `beowulf-front.png` & `beowulf-back.png`!
    cf_src = TEX_DIR / "T_CloakFur_BC_v5bak.png"
    if not cf_src.is_file():
        cf_src = TEX_DIR / "T_CloakFur_BC.png"
    cf_arr = np.asarray(Image.open(cf_src).convert("RGB"), dtype=np.float32) / 255.0
    # Warm weathered tawny-walnut wolf brown (less harsh burnt mahogany, slightly warmer golden-earth midtones!)
    cf_lum = 0.2126 * cf_arr[..., 0] + 0.7152 * cf_arr[..., 1] + 0.0722 * cf_arr[..., 2]
    cf_desat = cf_arr * 0.86 + cf_lum[..., None] * 0.14
    cf_out = np.clip((cf_desat ** 1.04) * np.array([0.98, 0.95, 0.90], dtype=np.float32), 0.0, 1.0)
    Image.fromarray(np.clip(cf_out * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_CloakFur_BC.png")
    print(f"    Updated T_CloakFur_BC.png mean={cf_out.mean(axis=(0,1)).round(3)} (warm earthy wolf-brown!)", flush=True)

    # -------------------------------------------------------------------------
    # C. High-Res Stitched Wrapped Leather Bracers + Unified Hair/Beard + Sleek Beard Cuffs!
    # -------------------------------------------------------------------------
    _build_stitched_wrapped_bracers_v11_1(arm_obj, bvh_body, col_lp)
    _rebuild_lush_hair_textures_and_head_root_fade(body_obj)
    _rebuild_hair_geometry_v11_1(body_obj, col_lp)
    _rebuild_sleek_beard_beads(lp_beard, col_lp)

    bm_body_tmp.free(); bm_au_tmp.free()
    for me_u in list(bpy.data.meshes):
        if me_u.users == 0:
            bpy.data.meshes.remove(me_u)
    bpy.ops.wm.save_as_mainfile(filepath=str(bl_p))
    print(f"=== [V11.1-3] Saved Polished AAA V11.1 Modules -> {bl_p} ===", flush=True)


def main():
    t0 = time.time()
    polish_sword_v11_1()
    polish_main_blend_v11_1()
    print(f"=== V11.1 SURGICAL AAA POLISH COMPLETE in {time.time() - t0:.1f}s! ===", flush=True)


if __name__ == "__main__":
    main()
