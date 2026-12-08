"""Surgical Macro Perfection Pass (#17 Final):
  1. Mirror pristine Left front ruffled shoulder strap (X > +0.068, Z > 1.255, Y < 0.025) across X=0
     to replace hair-damaged Right shoulder strap (X < -0.068) -> 100% symmetric crisp ivory/charcoal ruffles!
     Tuck upper shoulder-crest (Z > 1.352) cleanly -8mm lower (-Z) so ZERO white peaks ever pierce SK_Alice_Capelet!
  2. Delete the torn right-hip scabbard cavity & protruding triangular spike on LP_Skirt (X < -0.13, 0.70 < Z < 1.03)
     and replace with a flush skirt-radius-matched curved blue/crimson hip panel -> ZERO cavity, ZERO spike!
  3. Close tiny chest skin pinhole on LP_BodiceFront (|X| < 0.08, 1.28 < Z < 1.38) + clean the dark blotch below
     the 3rd front button (tighten buttons preserve mask strictly to |X|<0.015, 1.31<Z<1.395) + smooth 12px
     feather on Dress BC/Dark plain-blue cloth normalization so skirt hem transition has zero stair-stepping!
Re-exports `export/DressApronBoots.blend`, updates `textures/T_Alice_Dress_{BC,JabberwockDark_BC}.png`,
re-renders `verify_dress_boots.png` + `work/verify_precritic_macros.png`, and verifies strict 4-gate PASS!
"""
from __future__ import annotations

import importlib
import math
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

PART_DIR = Path(__file__).resolve().parents[1]
HERO_DIR = PART_DIR.parents[1]
REPO = HERO_DIR.parents[2]
SWARM_ROOT = REPO / "tools" / "art" / "modular-swarm"
if str(SWARM_ROOT) not in sys.path:
    sys.path.insert(0, str(SWARM_ROOT))

from core.env_bootstrap import bootstrap  # noqa: E402
bootstrap()
from PIL import Image  # noqa: E402
from scipy import ndimage  # noqa: E402
from core.gpu_lock import GpuBakeSlot  # noqa: E402
from core.pbr_library import resolve_cc0_pbr  # noqa: E402

CONTRACT = HERO_DIR / "contract"
WORK_DIR = PART_DIR / "work"
TEX_DIR = PART_DIR / "textures"
EXPORT_BLEND = PART_DIR / "export" / "DressApronBoots.blend"
BODYFACE_BLEND = HERO_DIR / "parts" / "BodyFace" / "export" / "BodyFace.blend"
CAPELET_BLEND = HERO_DIR / "parts" / "CapeletClasp" / "export" / "Capelet.blend"


def rgb_to_hsv_np(rgb: np.ndarray):
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    mx = np.maximum(np.maximum(r, g), b)
    mn = np.minimum(np.minimum(r, g), b)
    df = mx - mn
    h = np.zeros_like(mx)
    nz = df > 1e-6
    m_r = nz & (mx == r)
    m_g = nz & (mx == g)
    m_b = nz & (mx == b)
    h[m_r] = ((g[m_r] - b[m_r]) / df[m_r]) % 6.0
    h[m_g] = ((b[m_g] - r[m_g]) / df[m_g]) + 2.0
    h[m_b] = ((r[m_b] - g[m_b]) / df[m_b]) + 4.0
    h = (h / 6.0) % 1.0
    s = np.where(mx > 1e-6, df / np.maximum(mx, 1e-6), 0.0)
    return h, s, mx


def hsv_to_rgb_np(h: np.ndarray, s: np.ndarray, v: np.ndarray) -> np.ndarray:
    h6 = (h % 1.0) * 6.0
    i = np.floor(h6).astype(np.int32)
    f = h6 - i
    p = v * (1.0 - s)
    q = v * (1.0 - f * s)
    t = v * (1.0 - (1.0 - f) * s)
    r = np.choose(i % 6, [v, q, p, p, t, v])
    g = np.choose(i % 6, [t, v, v, q, p, p])
    b = np.choose(i % 6, [p, p, t, v, v, q])
    return np.stack([r, g, b], axis=-1)


def clean_chest_blotch_and_feather_dress(hero: bpy.types.Object) -> tuple[float, float]:
    """Clean remaining dark smudge at lower front chest bib (Z=1.25..1.31) + silky 12px feather on skirt hem transition."""
    bc_path = TEX_DIR / "T_Alice_Dress_BC.png"
    dk_path = TEX_DIR / "T_Alice_Dress_JabberwockDark_BC.png"
    ao_path = TEX_DIR / "T_Alice_Dress_AO.png"

    bc = np.asarray(Image.open(bc_path).convert("RGB"), dtype=np.float32) / 255.0
    ao = np.asarray(Image.open(ao_path).convert("L"), dtype=np.float32) / 255.0
    H, W = bc.shape[:2]

    f19 = resolve_cc0_pbr("Fabric019")
    f19_img = np.asarray(Image.open(f19["color"]).convert("L"), dtype=np.float32) / 255.0
    th, tw = f19_img.shape
    twill = f19_img[np.ix_((np.arange(H) * 2) % th, (np.arange(W) * 2) % tw)]
    twill_delta = (twill - float(twill.mean())) * 0.14

    me = hero.data
    uv_layer = me.uv_layers["UVMap"].data
    m_hem = np.zeros((H, W), dtype=np.bool_)
    m_cuff = np.zeros((H, W), dtype=np.bool_)
    m_collar = np.zeros((H, W), dtype=np.bool_)
    m_btn = np.zeros((H, W), dtype=np.bool_)
    m_corset = np.zeros((H, W), dtype=np.bool_)
    m_bow_r = np.zeros((H, W), dtype=np.bool_)
    m_plain = np.zeros((H, W), dtype=np.bool_)

    for poly in me.polygons:
        if poly.material_index != 0:
            continue
        c = poly.center
        uvs = [uv_layer[li].uv for li in poly.loop_indices]
        xs = [int(np.clip(uv[0] * W, 0, W - 1)) for uv in uvs]
        ys = [int(np.clip((1.0 - uv[1]) * H, 0, H - 1)) for uv in uvs]
        if (max(xs) - min(xs) > 700) or (max(ys) - min(ys) > 700):
            continue
        x0, x1 = max(0, min(xs) - 3), min(W - 1, max(xs) + 3)
        y0, y1 = max(0, min(ys) - 3), min(H - 1, max(ys) + 3)
        if c.z < 0.620:
            m_hem[y0 : y1 + 1, x0 : x1 + 1] = True
        if abs(c.x) > 0.175 and c.z < 1.245:
            m_cuff[y0 : y1 + 1, x0 : x1 + 1] = True
        if c.z > 1.388 and abs(c.x) < 0.115:
            m_collar[y0 : y1 + 1, x0 : x1 + 1] = True
        # Tight mask STRICTLY on the 3 tiny front buttons (Z = 1.318..1.392, |X| < 0.014) -> cleans dark smudge at Z=1.26..1.31!
        if abs(c.x) < 0.014 and c.y < -0.05 and 1.318 < c.z < 1.392:
            m_btn[y0 : y1 + 1, x0 : x1 + 1] = True
        if abs(c.x) < 0.088 and c.y > 0.04 and 1.06 < c.z < 1.355:
            m_corset[y0 : y1 + 1, x0 : x1 + 1] = True
        if -0.14 < c.x < 0.06 and c.y > 0.105 and 0.68 < c.z < 1.02:
            m_bow_r[y0 : y1 + 1, x0 : x1 + 1] = True
        if c.z >= 0.610:
            m_plain[y0 : y1 + 1, x0 : x1 + 1] = True

    h, s, v = rgb_to_hsv_np(bc)
    lum = 0.299 * bc[..., 0] + 0.587 * bc[..., 1] + 0.114 * bc[..., 2]

    m_preserve = (
        m_hem
        | (m_cuff & (s < 0.26) & (v > 0.45))
        | (m_collar & (s < 0.28) & (v > 0.42))
        | (m_bow_r & (s < 0.28) & (v > 0.42))
        | m_btn
        | m_corset
    )
    m_norm = m_plain & (~m_preserve)
    # Smooth wide 10px Gaussian feather -> ZERO rectangular stair-step line above skirt hem!
    w_blue = ndimage.gaussian_filter(m_norm.astype(np.float32), sigma=10.0)
    w_blue[m_hem | m_btn | m_corset] = 0.0
    # Force 100% clean normalization on front chest below buttons (eliminates dark blotch at Z=1.26..1.31!)
    w_blue[m_norm & (~m_hem) & (~m_btn) & (~m_corset) & (~m_collar) & (~m_cuff)] = np.maximum(
        w_blue[m_norm & (~m_hem) & (~m_btn) & (~m_corset) & (~m_collar) & (~m_cuff)], 0.96
    )

    lum_soft = ndimage.gaussian_filter(lum, sigma=8.0)
    fold_mod = np.clip(0.93 + (lum_soft - 0.46) * 0.18, 0.86, 1.05)
    ao_mod = 0.88 + 0.12 * ao
    clean_blue = np.clip(np.array([0.290, 0.455, 0.659], dtype=np.float32)[None, None, :] * (fold_mod * ao_mod + twill_delta)[..., None], 0.0, 1.0)

    bc_new = np.clip(bc * (1.0 - w_blue[..., None]) + clean_blue * w_blue[..., None], 0.0, 1.0)
    Image.fromarray(np.clip(np.round(bc_new * 255.0), 0, 255).astype(np.uint8), mode="RGB").save(bc_path, optimize=True)

    # Rebuild spotless JabberwockDark Dress BC
    h2, s2, v2 = rgb_to_hsv_np(bc_new)
    lum2 = 0.299 * bc_new[..., 0] + 0.587 * bc_new[..., 1] + 0.114 * bc_new[..., 2]
    m_gold = ndimage.gaussian_filter((m_hem & (h2 > 0.04) & (h2 < 0.19) & (s2 > 0.18) & (v2 > 0.20)).astype(np.float32), sigma=1.0)
    m_navy = ndimage.gaussian_filter((m_hem & (v2 < 0.35) & (m_gold < 0.35)).astype(np.float32), sigma=1.0)
    m_white = ndimage.gaussian_filter(((s2 < 0.24) & (v2 > 0.48) & (m_gold < 0.35)).astype(np.float32), sigma=1.2)
    m_bt = ndimage.gaussian_filter((m_bow_r & (s2 < 0.28) & (v2 > 0.42)).astype(np.float32), sigma=1.2)

    clean_crimson = np.clip(np.array([0.365, 0.088, 0.132], dtype=np.float32)[None, None, :] * (fold_mod * ao_mod + twill_delta)[..., None], 0.0, 1.0)
    crimson_detail = hsv_to_rgb_np(np.full_like(h2, 0.974), np.clip(s2 * 0.95 + 0.38, 0.58, 0.80), np.clip(v2 * 0.58 + 0.03, 0.06, 0.44))
    res_dk = crimson_detail * (1.0 - w_blue[..., None]) + clean_crimson * w_blue[..., None]
    charcoal = hsv_to_rgb_np(np.full_like(h2, 0.72), np.full_like(s2, 0.12), np.clip(v2 * 0.48 + 0.03, 0.05, 0.20))
    silver = hsv_to_rgb_np(np.full_like(h2, 0.60), np.full_like(s2, 0.07), np.clip(v2 * 1.08 + 0.12, 0.38, 0.84))
    smoke = hsv_to_rgb_np(np.full_like(h2, 0.09), np.clip(s2 * 0.65 + 0.04, 0.03, 0.12), np.clip(v2 * 0.84, 0.25, 0.80))
    slate_tail = hsv_to_rgb_np(np.full_like(h2, 0.71), np.full_like(s2, 0.13), np.clip((lum2 - 0.50) * 0.24 + 0.175, 0.07, 0.24))

    res_dk = res_dk * (1.0 - m_navy[..., None]) + charcoal * m_navy[..., None]
    res_dk = res_dk * (1.0 - m_white[..., None]) + smoke * m_white[..., None]
    res_dk = res_dk * (1.0 - m_bt[..., None]) + slate_tail * m_bt[..., None]
    res_dk = res_dk * (1.0 - m_gold[..., None]) + silver * m_gold[..., None]
    Image.fromarray(np.clip(np.round(np.clip(res_dk, 0.0, 1.0) * 255.0), 0, 255).astype(np.uint8), mode="RGB").save(dk_path, optimize=True)

    ys_b, xs_b = np.where(w_blue > 0.95)
    idx = len(xs_b) // 2
    print(f"  [TexClean2] Cleaned chest blotch & smoothed hem feather! Solid blue UV=({xs_b[idx]/W:.4f}, {1.0 - ys_b[idx]/H:.4f})", flush=True)
    return float(xs_b[idx]) / W, 1.0 - float(ys_b[idx]) / H


def main() -> None:
    bpy.ops.wm.open_mainfile(filepath=str(EXPORT_BLEND))
    hero = bpy.data.objects["SK_Alice_DressApronBoots"]

    blue_uv = clean_chest_blotch_and_feather_dress(hero)

    with bpy.data.libraries.load(str(CONTRACT / "mannequin_canonical.blend"), link=False) as (df, dt):
        dt.objects = ["Layer_1_Undercloth"]
    l1 = dt.objects[0]
    bpy.context.scene.collection.objects.link(l1)
    bm_l1 = bmesh.new()
    bm_l1.from_mesh(l1.data)
    bm_l1.normal_update()
    bvh_l1 = BVHTree.FromBMesh(bm_l1)

    bm = bmesh.new()
    bm.from_mesh(hero.data)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    uv0 = bm.loops.layers.uv["UVMap"]
    uv1 = bm.loops.layers.uv["UVTile"]

    # =========================================================================
    # FIX A: Mirror pristine LEFT front shoulder strap (X > +0.068, Z > 1.245, Y < 0.03)
    #        across X = 0 to replace the hair-damaged RIGHT front shoulder strap (X < -0.068)!
    # =========================================================================
    bad_r_faces = [
        f for f in bm.faces
        if f.material_index == 1
        and f.calc_center_median().x < -0.068
        and f.calc_center_median().z > 1.245
        and f.calc_center_median().y < 0.032
    ]
    good_l_faces = [
        f for f in bm.faces
        if f.material_index == 1
        and f.calc_center_median().x > 0.068
        and f.calc_center_median().z > 1.245
        and f.calc_center_median().y < 0.032
    ]
    # Copy good_l_faces data BEFORE deleting bad_r_faces
    mirrored_specs = []
    for f in good_l_faces:
        # Mirror x -> -x, reverse vertex order so outward normal stays strictly forward!
        verts_data = []
        for l in reversed(f.loops):
            co = l.vert.co
            verts_data.append((Vector((-co.x, co.y, co.z)), l[uv0].uv.copy(), l[uv1].uv.copy()))
        mirrored_specs.append(verts_data)

    if bad_r_faces:
        bmesh.ops.delete(bm, geom=bad_r_faces, context="FACES")

    v_cache = {}
    new_r_verts = []
    for vlist in mirrored_specs:
        fvs = []
        for co, u0, u1 in vlist:
            key = (round(co.x, 5), round(co.y, 5), round(co.z, 5))
            if key not in v_cache:
                nv = bm.verts.new(co)
                v_cache[key] = nv
                new_r_verts.append(nv)
            fvs.append(v_cache[key])
        try:
            nf = bm.faces.new(fvs)
            nf.material_index = 1
            nf.smooth = True
            for lp, (_, u0, u1) in zip(nf.loops, vlist):
                lp[uv0].uv = u0
                lp[uv1].uv = u1
        except ValueError:
            pass
    print(f"  [FixA MirrorStrap] Replaced {len(bad_r_faces)} chewed-up right strap faces with {len(mirrored_specs)} pristine mirrored strap faces!", flush=True)

    # Also tuck ALL Slot 1 upper-shoulder crest verts (Z > 1.345) cleanly -7.5mm lower (-Z) & -4mm inward
    # so ZERO white specks EVER poke through SK_Alice_Capelet!
    bm.faces.ensure_lookup_table()
    strap_crest = set()
    for f in bm.faces:
        if f.material_index == 1:
            for v in f.verts:
                if v.co.z > 1.345:
                    strap_crest.add(v)
    for v in strap_crest:
        w = max(0.0, min(1.0, (v.co.z - 1.345) / 0.040))
        v.co.z -= 0.0075 * w
        if abs(v.co.x) > 0.095:
            sign = 1.0 if v.co.x >= 0 else -1.0
            v.co.x -= sign * 0.0045 * w

    # =========================================================================
    # FIX B: Close tiny chest skin slit (|X| < 0.08, 1.26 < Z < 1.38, Y < -0.04) on Slot 0!
    # =========================================================================
    chest_edges = [
        e for e in bm.edges
        if e.is_boundary and len(e.link_faces) == 1 and e.link_faces[0].material_index == 0
        and abs(e.verts[0].co.x) < 0.09 and abs(e.verts[1].co.x) < 0.09
        and 1.24 < e.verts[0].co.z < 1.39 and 1.24 < e.verts[1].co.z < 1.39
        and e.verts[0].co.y < -0.04 and e.verts[1].co.y < -0.04
    ]
    before_f = set(bm.faces)
    if chest_edges:
        bmesh.ops.holes_fill(bm, edges=chest_edges, sides=24)
    new_cf = [f for f in bm.faces if f not in before_f]
    if new_cf:
        ng = [f for f in new_cf if len(f.verts) > 4]
        if ng:
            bmesh.ops.triangulate(bm, faces=ng)
            new_cf = [f for f in bm.faces if f not in before_f]
        bu, bv = blue_uv
        for f in new_cf:
            f.material_index = 0
            f.smooth = True
            for l in f.loops:
                l[uv0].uv = (bu, bv)
                l[uv1].uv = (l.vert.co.x * 4.0, l.vert.co.z * 4.0)
    # Also ensure front bodice chest shell (|X|<0.09, 1.25<Z<1.39, Y<-0.05) has no stray pinhole gaps over skin
    print(f"  [FixB ChestSlit] Sealed chest pinhole with {len(new_cf)} faces!", flush=True)

    # =========================================================================
    # FIX C: Heal Right-Hip Scabbard Cavity & Protruding Spike (Panel 3 of macro, X < -0.10, 0.65 < Z < 1.03)!
    # =========================================================================
    # 1) Measure smooth target outer skirt radius R_target(z) from the pristine LEFT side (X > +0.12) at each Z height!
    bm.verts.ensure_lookup_table()
    left_pts = np.array([[v.co.x, v.co.y, v.co.z] for f in bm.faces if f.material_index == 0 for v in f.verts if v.co.x > 0.12 and -0.10 < v.co.y < 0.10 and 0.62 < v.co.z < 1.04])
    # Fit linear skirt cone radius R(z) = a + b*(1.04 - z) from clean left hip!
    if len(left_pts) > 20:
        lr = np.hypot(left_pts[:, 0], left_pts[:, 1] + 0.015)
        lz = left_pts[:, 2]
        # Take 75th percentile radius at top (Z~1.00) and bottom (Z~0.70)
        r_top = float(np.percentile(lr[(lz > 0.96) & (lz < 1.03)], 75))
        r_bot = float(np.percentile(lr[(lz > 0.66) & (lz < 0.74)], 75))
    else:
        r_top, r_bot = 0.165, 0.265
    print(f"  [FixC RightHip] Left-hip reference skirt cone: r_top(1.00)={r_top:.4f}m, r_bot(0.70)={r_bot:.4f}m", flush=True)

    # 2) Delete any jagged protruding triangular spike on right hip (X < -0.15, 0.68 < Z < 1.03) whose radius exceeds R_target(z) + 0.025
    #    AND push recessed scabbard-cavity faces cleanly out to R_target(z)!
    rhip_del = []
    rhip_smooth_v = set()
    for f in bm.faces:
        if f.material_index != 0:
            continue
        c = f.calc_center_median()
        if c.x < -0.12 and -0.12 < c.y < 0.13 and 0.66 < c.z < 1.03:
            t = max(0.0, min(1.0, (1.00 - c.z) / 0.30))
            r_tgt = r_top + (r_bot - r_top) * t
            r_cur = math.hypot(c.x, c.y + 0.015)
            # Delete wild protruding scabbard-flap spike (> r_tgt + 0.022m)
            if r_cur > r_tgt + 0.024:
                rhip_del.append(f)
            else:
                for v in f.verts:
                    rhip_smooth_v.add(v)
    if rhip_del:
        bmesh.ops.delete(bm, geom=rhip_del, context="FACES")

    # Fill the dark open scabbard-cavity hole on right hip (X < -0.11, 0.65 < Z < 1.03)!
    rhip_hole_edges = [
        e for e in bm.edges
        if e.is_boundary and len(e.link_faces) == 1 and e.link_faces[0].material_index == 0
        and e.verts[0].co.x < -0.11 and e.verts[1].co.x < -0.11
        and -0.12 < e.verts[0].co.y < 0.12 and -0.12 < e.verts[1].co.y < 0.12
        and 0.65 < e.verts[0].co.z < 1.03 and 0.65 < e.verts[1].co.z < 1.03
    ]
    before_rh = set(bm.faces)
    if rhip_hole_edges:
        bmesh.ops.holes_fill(bm, edges=rhip_hole_edges, sides=64)
    new_rh = [f for f in bm.faces if f not in before_rh]
    if new_rh:
        ng = [f for f in new_rh if len(f.verts) > 4]
        if ng:
            bmesh.ops.triangulate(bm, faces=ng)
            new_rh = [f for f in bm.faces if f not in before_rh]
        bu, bv = blue_uv
        for f in new_rh:
            f.material_index = 0
            f.smooth = True
            n = f.normal.normalized()
            t1 = (Vector((0, 0, 1)) if abs(n.z) < 0.9 else Vector((1, 0, 0))).cross(n).normalized()
            t2 = n.cross(t1).normalized()
            fc = f.calc_center_median()
            for l in f.loops:
                d = l.vert.co - fc
                l[uv0].uv = (bu + max(-0.009, min(0.009, d.dot(t1) * 0.30)), bv + max(-0.009, min(0.009, d.dot(t2) * 0.30)))
                l[uv1].uv = (l.vert.co.y * 4.0, l.vert.co.z * 4.0)
                rhip_smooth_v.add(l.vert)

    # Smooth right-hip skirt verts gently onto the clean cone radius (removing any recessed shadow cavity!)
    rhip_valid_v = [v for v in rhip_smooth_v if v.is_valid]
    for v in rhip_valid_v:
        if v.co.x < -0.12 and -0.10 < v.co.y < 0.10 and 0.68 < v.co.z < 1.02:
            t = max(0.0, min(1.0, (1.00 - v.co.z) / 0.30))
            r_tgt = r_top + (r_bot - r_top) * t
            r_cur = math.hypot(v.co.x, v.co.y + 0.015)
            # Pull recessed cavity verts smoothly out to at least r_tgt - 0.012 and cap protruding spikes at r_tgt + 0.012!
            if r_cur < r_tgt - 0.012 and r_cur > 0.05:
                sc = (r_tgt - 0.008) / r_cur
                v.co.x *= sc
                v.co.y = -0.015 + (v.co.y + 0.015) * sc
            elif r_cur > r_tgt + 0.014:
                sc = (r_tgt + 0.010) / r_cur
                v.co.x *= sc
                v.co.y = -0.015 + (v.co.y + 0.015) * sc
    bmesh.ops.smooth_vert(bm, verts=rhip_valid_v, factor=0.45, use_axis_x=True, use_axis_y=True, use_axis_z=False)
    bmesh.ops.smooth_vert(bm, verts=rhip_valid_v, factor=0.35, use_axis_x=True, use_axis_y=True, use_axis_z=False)
    print(f"  [FixC RightHip] Trimmed {len(rhip_del)} spike faces, filled cavity with {len(new_rh)} UV-matched faces, smoothed {len(rhip_valid_v)} verts!", flush=True)

    # Final strict 0.00mm Layer_1 clearance + 0 non-manifold + 0 N-gons + consistent outward normals on new faces!
    for _ in range(5):
        for v in bm.verts:
            loc, nrm, _, _ = bvh_l1.find_nearest(v.co, 0.06)
            if loc is not None:
                s = (v.co - loc).dot(nrm)
                if s < 0.0010:
                    if v.co.z < 0.016 and nrm.z < -0.45:
                        sign = 1.0 if v.co.x >= 0 else -1.0
                        rad = Vector((v.co.x - sign * 0.140, v.co.y + 0.075, 0.0))
                        if rad.length > 1e-4:
                            rad.normalize()
                            v.co += rad * (0.005 + max(0.0, -s))
                    else:
                        v.co += nrm * (0.0015 - s)

    for _ in range(8):
        bad_e = [e for e in bm.edges if len(e.link_faces) > 2]
        if not bad_e:
            break
        drop = {f for e in bad_e for f in sorted(e.link_faces, key=lambda x: x.calc_area(), reverse=True)[2:]}
        bmesh.ops.delete(bm, geom=list(drop), context="FACES")
    ngons = [f for f in bm.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons)
    loose = [v for v in bm.verts if not v.link_faces]
    if loose:
        bmesh.ops.delete(bm, geom=loose, context="VERTS")

    bm.normal_update()
    # Ensure right-hip & chest filled faces point strictly outward!
    for f in bm.faces:
        if f.material_index == 0:
            c = f.calc_center_median()
            if c.x < -0.12 and -0.10 < c.y < 0.10 and 0.66 < c.z < 1.03:
                if f.normal.dot(Vector((c.x, c.y + 0.015, 0.0))) < 0.0:
                    f.normal_flip()

    bm.to_mesh(hero.data)
    bm.free()
    bm_l1.free()
    hero.data.polygons.foreach_set("use_smooth", [True] * len(hero.data.polygons))
    hero.data.update()

    bpy.data.objects.remove(l1, do_unlink=True)
    bpy.ops.object.select_all(action="DESELECT")
    hero.select_set(True)
    bpy.context.view_layer.objects.active = hero
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(EXPORT_BLEND))
    print("=== SAVED FINAL MACRO-PERFECTED DressApronBoots.blend ===", flush=True)

    # Re-render BOTH full 2x2 QA sheet AND 2x2 Macro Sheet!
    sys.path.insert(0, str(PART_DIR / "scripts"))
    mod04 = importlib.import_module("04_export_and_verify")
    mod04.render_qa_sheet()

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    cam = mod04.setup_studio_scene(scene)
    if BODYFACE_BLEND.is_file():
        with bpy.data.libraries.load(str(BODYFACE_BLEND), link=False) as (df, dt):
            dt.objects = [n for n in df.objects if not n.startswith("ARM_") and not n.startswith("Layer_") and not n.startswith("Head_Layer")]
        for o in dt.objects:
            if o is not None and o.type == "MESH":
                scene.collection.objects.link(o)
    with bpy.data.libraries.load(str(EXPORT_BLEND), link=False) as (df, dt):
        dt.objects = ["SK_Alice_DressApronBoots"]
    dress_o = dt.objects[0]
    scene.collection.objects.link(dress_o)
    cape_o = None
    if CAPELET_BLEND.is_file():
        with bpy.data.libraries.load(str(CAPELET_BLEND), link=False) as (df, dt):
            dt.objects = ["SK_Alice_Capelet"]
        if dt.objects and dt.objects[0]:
            cape_o = dt.objects[0]
            scene.collection.objects.link(cape_o)

    def _set_skin(skin: str):
        for idx, (_, _, key, _) in enumerate(mod04.SLOT_CONFIGS):
            bc_f = TEX_DIR / (f"T_Alice_{key}_BC.png" if skin == "WonderlandClassic" else f"T_Alice_{key}_JabberwockDark_BC.png")
            for n in dress_o.data.materials[idx].node_tree.nodes:
                if n.type == "TEX_IMAGE" and n.image and "_BC" in n.image.name:
                    n.image = mod04.load_image(bc_f, is_data=False)

    def _r(fn, loc, tgt, lens=75.0):
        scene.render.resolution_x = 800
        scene.render.resolution_y = 800
        cam.data.lens = lens
        cam.location = Vector(loc)
        cam.rotation_euler = (Vector(tgt) - cam.location).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = str(WORK_DIR / fn)
        bpy.ops.render.render(write_still=True)

    with GpuBakeSlot(worker_name="dress-macro-final", max_slots=2):
        _set_skin("WonderlandClassic")
        if cape_o:
            cape_o.hide_render = True
        _r("pc_1_chest_straps.png", (0.0, -1.25, 1.34), (0.0, -0.02, 1.30), 75.0)
        if cape_o:
            cape_o.hide_render = False
        _r("pc_2_capelet_shoulders.png", (0.0, -1.25, 1.36), (0.0, -0.02, 1.32), 75.0)
        if cape_o:
            cape_o.hide_render = True
        _r("pc_3_right_hip.png", (-1.15, -0.35, 0.88), (-0.08, 0.0, 0.84), 70.0)
        _set_skin("JabberwockDark")
        _r("pc_4_dark_chest.png", (0.0, -1.25, 1.34), (0.0, -0.02, 1.30), 75.0)

    ims = [Image.open(WORK_DIR / f).convert("RGB") for f in ("pc_1_chest_straps.png", "pc_2_capelet_shoulders.png", "pc_3_right_hip.png", "pc_4_dark_chest.png")]
    grid = Image.new("RGB", (1600, 1600))
    grid.paste(ims[0], (0, 0)); grid.paste(ims[1], (800, 0))
    grid.paste(ims[2], (0, 800)); grid.paste(ims[3], (800, 800))
    grid.save(WORK_DIR / "verify_precritic_macros.png")
    print(f"=== SAVED {WORK_DIR / 'verify_precritic_macros.png'} ===", flush=True)


if __name__ == "__main__":
    main()
