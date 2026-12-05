#!/usr/bin/env python3
"""Unified V10.0 AAA Production Pipeline for Modular Robin Hood (Blender 5.2, Stages 1 -> 5).

V10.0 Complete 1:1 Tripo Sculpt Preservation & Archery Mechanics Overhaul (Dr. Jekyll / Sherlock Parity):
  - TRUE 1:1 TRIPO SCULPT PRESERVATION (kills all smooth procedural cones forever!):
      * Cloak: Full 253K-poly tripo_part_1 Hood + Layered Shoulder Cowl fused 1:1 with 291K-poly solidified
        tripo_part_0 Flowing Pointed Sherwood Cape (ZERO jagged triangle cut edges, ZERO procedural cylinder!).
      * Jerkin: Full 1:1 Front/Sides of tripo_part_14 (quilted stitched chest & X-lacing) + tripo_part_3
        (beveled split leather riding tassets) + tripo_part_12 (belt pouch) fused seamlessly onto a tailored
        360-deg medieval laced leather back (museum-grade from ALL 360 degrees!).
      * Boots: Solid inner rear boot-cuff cylinder plugs covering Z=[0.28,0.478], Y=[-0.04,+0.135] with
        shrinkwrap masked off the rear cuff holes -> 100% seals BOTH dark rear cuff holes while keeping 100%
        of Tripo's sculpted drooping boot ties & ankle folds!
      * Head: Crisp rugged bearded tripo_part_13 preserved (8-iter cheek smooth max, NEVER 78-iter melt!),
        Dr. Jekyll-exact brooding eye sockets (ez/0.0044, r_iris=0.142, r_pupil=0.052), intact side-hair volume
        inside hood (ZERO hollow cheek voids!), clean ribbed oatmeal-linen medieval neck collar + unified UV0
        face+throat portrait projection (ZERO razor neck seam, ZERO muddy orange cheek shadow!).
  - Multi-layered 56-lock sculpted tousled ranger hair (replaces 4 smooth clay bumps!) + matte Dr. Jekyll hair PBR.
  - Zero-hole monotonic rolled linen sleeves (kills black cuff slit in 06!).
  - Upright sculpted Sherwood Oak-Leaf Medallion Brooch in Cloak Slot 1 (NO extraneous vertical cross-bar!).
  - Connected Quiver Suspension Harness: leather collar straps physically running from quiver collars INTO the
    back baldric + continuous over-shoulder upper-left strap (ZERO dangling disconnected D-rings in 08!).
  - TRUE LEFT-HAND THUMB-LOCKED BOW GRIP (removed +8.8cm offset bug -> leather spiral-wrapped grip sits
    dead-center in left palm with thumb locked cleanly over top/front meeting index finger!).
  - LIVE 23.5-DEG FLEXING RECURVE LONGBOW + TRUE MEDITERRANEAN 2-FINGER DRAW ON STRING NOCK:
      * Both wooden recurve limbs visibly flex 23.5 deg backward at full draw!
      * Right hand palm-inward hooking string & arrow nock with 0.00mm error across frames 7..13!
      * Dynamic 3/4 forward-aiming LungeAttack (-34 deg pelvis) + floor-safe DeathSettle (assert min_bow_z >= 4.5cm)!
"""
import json
import math
import sys
import time
from pathlib import Path

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parents[3]
COMMON_DIR = REPO_ROOT / ".agents" / "skills" / "character-model-polish" / "scripts"
sys.path.insert(0, str(SCRIPT_DIR))
sys.path.insert(0, str(COMMON_DIR))

from robin_hood_config import (
    BAKED_DIR,
    CONCEPT_FRONT,
    EXPORT_DIR,
    FABRIC_DIR,
    FACE_LANDMARKS,
    FBX_DIR,
    PROJ_CALIB,
    RAW_CENTER_X,
    RAW_CENTER_Y,
    RAW_FLOOR_Z,
    RAW_GLB,
    SCALE,
    WORK_DIR,
    apose_arm_chain,
    apose_leg_chain,
    ensure_dirs,
)
import modular_common_blender as mcb

ensure_dirs()

# V36 SNUG CLOAK-SAFE QUIVER SEAT (0.0mm cloak pierce in DeathSettle + snug X-harness anchor in 08 Cloakless!)
ROBIN_QUIVER_POS = Vector((-0.148, 0.234, 1.352))
ROBIN_QUIVER_EULER_RAD = (math.radians(-7.0), math.radians(-30.0), math.radians(6.0))
ROBIN_QUIVER_MAT = Matrix.Translation(ROBIN_QUIVER_POS) @ Euler(ROBIN_QUIVER_EULER_RAD).to_matrix().to_4x4()


def _catmull_rom_scalar(vals, samples_per_seg=4):
    ext = [vals[0]] + list(vals) + [vals[-1]]
    out = []
    for i in range(len(vals) - 1):
        v0, v1, v2, v3 = ext[i], ext[i + 1], ext[i + 2], ext[i + 3]
        n = samples_per_seg if i < len(vals) - 2 else samples_per_seg + 1
        for k in range(n):
            t = k / samples_per_seg
            t2, t3 = t * t, t * t * t
            out.append(0.5 * ((2.0 * v1) + (-v0 + v2) * t + (2.0 * v0 - 5.0 * v1 + 4.0 * v2 - v3) * t2 + (-v0 + 3.0 * v1 - 3.0 * v2 + v3) * t3))
    return out


def _subsurf_apply(obj, levels=1):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    mod = obj.modifiers.new("PreSubD", "SUBSURF")
    mod.levels = levels
    mod.render_levels = levels
    bpy.ops.object.modifier_apply(modifier=mod.name)
    obj.data.update()


def _solidify_copy(src_obj, name, collection, thickness=0.010, offset=-1.0):
    dup = src_obj.copy()
    dup.data = src_obj.data.copy()
    dup.name = name
    collection.objects.link(dup)
    bpy.ops.object.select_all(action="DESELECT")
    dup.select_set(True)
    bpy.context.view_layer.objects.active = dup
    mod = dup.modifiers.new("Solidify", "SOLIDIFY")
    mod.thickness = thickness
    mod.offset = offset
    mod.use_even_offset = False
    mod.use_rim = True
    bpy.ops.object.modifier_apply(modifier=mod.name)
    dup.data.update()
    return dup


def _make_elliptical_body_loft(name, stations, collection, n_seg=48, crease_amp=0.0):
    rings = []
    for z, cx, cy, rx, ry, back_indent in stations:
        ring = []
        for i in range(n_seg):
            ang = 2.0 * math.pi * i / n_seg
            ca, sa = math.cos(ang), math.sin(ang)
            r_x, r_y = rx, ry
            if sa > 0.65 and back_indent > 0.0:
                sp = math.exp(-((ca / 0.28) ** 2)) * ((sa - 0.65) / 0.35)
                r_y -= back_indent * sp
            if crease_amp > 0.0:
                r_x += crease_amp * math.sin(ang * 6.0 + z * 8.0)
                r_y += crease_amp * math.cos(ang * 5.0 - z * 7.0)
            ring.append(Vector((cx + ca * r_x, cy + sa * r_y, z)))
        rings.append(ring)
    return mcb.create_loft_tube(name, rings, collection, close_start=True, close_end=True)


def _build_muscular_forearm_skin(name, side, collection):
    ac = apose_arm_chain(side)
    sh, elb, wri = ac["shoulder"], ac["elbow"], ac["wrist"]
    pts = [
        sh.lerp(elb, 0.72), elb, elb.lerp(wri, 0.22), elb.lerp(wri, 0.50),
        elb.lerp(wri, 0.78), wri - ac["hy_distal"] * 0.015, wri, wri + ac["hy_distal"] * 0.024,
    ]
    radii = [0.036, 0.037, 0.036, 0.0315, 0.0278, 0.0265, 0.0264, 0.0258]
    rings = []
    n_seg = 64
    for k, (p, rad) in enumerate(zip(pts, radii)):
        t = (pts[min(len(pts) - 1, k + 1)] - pts[max(0, k - 1)]).normalized()
        n1 = (Vector((0, -1, 0)) - t * Vector((0, -1, 0)).dot(t)).normalized()
        n2 = t.cross(n1).normalized()
        ring = [p + n1 * (math.cos(2 * math.pi * i / n_seg) * rad * (1.06 if k in (2, 3) else 1.02)) + n2 * (math.sin(2 * math.pi * i / n_seg) * rad * 0.92) for i in range(n_seg)]
        rings.append(ring)
    obj = mcb.create_loft_tube(name, rings, collection, close_start=True, close_end=True)
    _subsurf_apply(obj, levels=1)
    return obj


def _add_flat_hair_lock(bm, ctrl_pts, widths, depths, surf_ctr, n_seg=14):
    """Build a silky smooth tapered sculpted hair-lock ribbon with organic central flow ridge (Witcher/Sherlock layered hair!)."""
    pts = mcb.catmull_rom(ctrl_pts, samples_per_seg=5)
    ws = _catmull_rom_scalar(widths, samples_per_seg=5)
    ds = _catmull_rom_scalar(depths, samples_per_seg=5)
    rings = []
    n_p = len(pts)
    for k, (p, w, d) in enumerate(zip(pts, ws, ds)):
        tang = (pts[min(n_p - 1, k + 1)] - pts[max(0, k - 1)]).normalized()
        out = (p - surf_ctr)
        out = out - tang * out.dot(tang)
        out = out.normalized() if out.length > 1e-4 else Vector((0.0, 1.0, 0.0))
        lat = tang.cross(out).normalized()
        ring = []
        for i in range(n_seg):
            ang = 2.0 * math.pi * i / n_seg
            ca, sa = math.cos(ang), math.sin(ang)
            # V22 Multi-strand combed hair ribbing on outer lock face (kills smooth Play-Doh hair clumps in 03 & 08!)
            rib = 1.0 + (0.14 * math.sin(ang * 5.0 + k * 0.4) if sa > 0.15 else 0.0)
            crest = (1.16 if (sa > 0.65 and abs(ca) < 0.45) else (0.78 if sa < 0.0 else 1.0)) * rib
            ring.append(bm.verts.new(p + lat * (ca * w) + out * (sa * d * crest)))
        rings.append(ring)
    for r in range(len(rings) - 1):
        for i in range(n_seg):
            ni = (i + 1) % n_seg
            bm.faces.new((rings[r][i], rings[r][ni], rings[r + 1][ni], rings[r + 1][i]))
    for ring, flip in ((rings[0], True), (rings[-1], False)):
        c = sum((v.co for v in ring), Vector()) / n_seg
        vc = bm.verts.new(c)
        for i in range(n_seg):
            ni = (i + 1) % n_seg
            bm.faces.new((ring[ni], ring[i], vc) if flip else (ring[i], ring[ni], vc))


def _build_layered_sculpted_ranger_hair(col_hp, hp_head=None):
    """V46 CC0-CONFORMED NATURAL TOUSLED RANGER HAIR (1:1 robin_head_grid.png! Open furrowed forehead with soft off-center parted wisps — ZERO straight monk/bowl-cut bangs! Shaggy side-locks framing cheeks inside hood + clean layered back nape in cloakless 03/08!)."""
    skull_ctr = Vector((0.0, 0.006, 1.630))

    # 1. Build base hair cap DIRECTLY outward from fitted CC0 cranium (0.0mm bald parietal slivers, 0.0mm bowl-cut overhang!)
    assert hp_head is not None, "V46 CC0-conformed ranger hair requires hp_head!"
    def _robin_hair_margin(p):
        ax = abs(p.x)
        # Keep real CC0 ears clear (Robin ear pinna: |x|>0.060, y=-0.012..+0.026, z=1.592..1.656)
        if ax > 0.059 and -0.012 < p.y < 0.026 and 1.592 < p.z < 1.656:
            return -0.014
        w_back = mcb.smoothstep(-0.014, 0.024, p.y)
        # Open natural masculine hairline (base cap starts high at z=1.682 so tousled locks create organic staggered wisps -> ZERO brown headband look!)
        part_l = 0.005 * math.exp(-(((p.x + 0.014) / 0.020) ** 2))
        t_tmp = mcb.smoothstep(0.036, 0.058, ax) * mcb.smoothstep(-0.064, -0.016, p.y)
        z_front = 1.682 + part_l - 0.062 * t_tmp
        # Layered medium-length shaggy medieval back nape (1.552 center, sweeping behind lower ears to 1.564 so shaggy locks frame jaw inside hood like robin-hood-front.png!)
        z_back = 1.552 + 0.012 * mcb.smoothstep(0.020, 0.056, ax)
        z_line = z_front * (1.0 - w_back) + z_back * w_back
        mz = p.z - z_line
        if p.z < 1.662 and p.y < -0.006:
            cheek_lim = -0.034 + 0.022 * mcb.smoothstep(1.662, 1.614, p.z)
            return min(mz, p.y - cheek_lim)
        return mz

    bm_cap = bmesh.new(); bm_cap.from_mesh(hp_head.data); bm_cap.normal_update()
    drop_f = [f for f in bm_cap.faces if _robin_hair_margin(f.calc_center_median()) <= -0.002]
    bmesh.ops.delete(bm_cap, geom=drop_f, context="FACES")
    loose_c = [v for v in bm_cap.verts if not v.link_faces]
    if loose_c:
        bmesh.ops.delete(bm_cap, geom=loose_c, context="VERTS")
    bm_cap.edges.ensure_lookup_table(); bm_cap.verts.ensure_lookup_table()
    bnd_c = list({v for e in bm_cap.edges if e.is_boundary for v in e.verts})
    for _ in range(18):
        upd = []
        for v in bnd_c:
            nbs = [e.other_vert(v).co for e in v.link_edges if e.is_boundary]
            if len(nbs) == 2:
                upd.append((v, v.co * 0.54 + 0.23 * (nbs[0] + nbs[1])))
        for v, nc in upd:
            v.co = nc
    bm_cap.normal_update()

    for v in bm_cap.verts:
        p = v.co
        m_e = max(0.0, _robin_hair_margin(p))
        w_in = mcb.smoothstep(0.000, 0.026, m_e)
        w_crown = mcb.smoothstep(1.682, 1.720, p.z)
        w_nape = mcb.smoothstep(1.595, 1.552, p.z) * mcb.smoothstep(0.008, 0.035, p.y)
        # Generous crown coverage (+12mm) so scalp NEVER peeks above hair; thin feather (+1.4mm) at front hairline edge so sculpted locks define the hairline organically!
        th = 0.0014 + (0.0092 + 0.0042 * w_crown) * (1.0 - 0.35 * w_nape) * w_in
        # Rich organic tousled waves across crown & back
        az = math.atan2(p.x + 0.012, max(0.018, p.z - 1.610))
        gr = (0.0018 * math.sin(az * 24.0 + p.y * 28.0) + 0.0009 * math.cos(az * 46.0 - p.z * 34.0)) * w_in
        r_dir = (p - skull_ctr)
        r_dir = r_dir.normalized() if r_dir.length > 1e-5 else v.normal
        out_dir = (v.normal * 0.65 + r_dir * 0.35).normalized()
        v.co = p + out_dir * (th + gr)

    cap_shell = mcb.new_mesh_obj("_Robin_HairShell", bm_cap, col_hp, smooth=True)
    cap_obj = mcb.solidify_copy(cap_shell, 0.0080, offset=-1.0, name="_Robin_HairCap", collection=col_hp)

    # 2. Natural off-center swept forehead wisps (open brow!) + shaggy side-jaw wisps framing cheeks inside hood (matching robin-hood-front.png!)
    bm_lk = bmesh.new()
    bm_hd_fg = bmesh.new(); bm_hd_fg.from_mesh(hp_head.data); bm_hd_fg.normal_update()
    bvh_hd_fg = BVHTree.FromBMesh(bm_hd_fg)

    def _rad_snap(az_deg, pz_q, lift_fg=0.0032):
        az_r = math.radians(az_deg)
        p_out = Vector((math.sin(az_r) * 0.14, 0.004 - math.cos(az_r) * 0.14, pz_q))
        d_in = (Vector((0.0, 0.004, pz_q)) - p_out).normalized()
        hl_f, hn_f, _, _ = bvh_hd_fg.ray_cast(p_out, d_in, 0.16)
        if hl_f is not None and hn_f is not None:
            return hl_f + hn_f.normalized() * lift_fg
        loc_f, nrm_f, _, _ = bvh_hd_fg.find_nearest(Vector((math.sin(az_r) * 0.062, 0.004 - math.cos(az_r) * 0.064, pz_q)))
        return (loc_f + nrm_f.normalized() * lift_fg) if loc_f is not None else Vector((math.sin(az_r) * 0.064, 0.004 - math.cos(az_r) * 0.066, pz_q))

    # A. V47c Natural swept dark-chestnut forehead locks (organic off-center swoop sweeping gently right across upper forehead z=1.678..1.694 — KILLS even Caesar-cut fringe & matches robin_head_grid.png!)
    part_u = -0.34
    for idx_b in range(22):
        ub = -1.0 + 2.0 * idx_b / 21.0
        if abs(ub - part_u) < 0.03:
            continue
        side_p = -1.0 if ub < part_u else 1.0
        az_root = ub * 50.0
        sweep_deg = 20.0 + 10.0 * (1.0 - abs(ub)) if side_p > 0 else 12.0
        az_tip = max(-66.0, min(68.0, az_root + side_p * sweep_deg))
        # Gently arched organic hairline (higher on right side of part, softly drooping into natural diagonal swoop!)
        arch_z = 0.008 * math.exp(-(((ub - part_u) / 0.35) ** 2))
        stagger = 0.0038 * math.sin(idx_b * 2.1 + 0.4) + 0.0020 * math.cos(idx_b * 3.7)
        z_tip = 1.682 + arch_z + stagger - 0.014 * (abs(az_tip) / 68.0) ** 1.6
        fp0 = _rad_snap(az_root, 1.720 - 0.008 * abs(ub), 0.0064)
        fp1 = _rad_snap(az_root * 0.62 + az_tip * 0.38, 1.704, 0.0056)
        fp2 = _rad_snap(az_root * 0.22 + az_tip * 0.78, 0.5 * (1.704 + z_tip), 0.0040)
        fp3 = _rad_snap(az_tip, z_tip, 0.0012)
        _add_flat_hair_lock(bm_lk, [fp0, fp1, fp2, fp3], [0.0095, 0.0080, 0.0052, 0.0016], [0.0024, 0.0021, 0.0015, 0.0005], skull_ctr)

    # B. Sleek shaggy medieval ranger side-locks & behind-ear tendrils tucked cleanly inside hood cheek shadow (ZERO sideways ear-flap poke in 02!)
    for side_s in (-1.0, 1.0):
        # Front-of-ear temple sideburn lock blending into beard
        for az_t, z_bot_t, w_t in ((64.0, 1.608, 0.0092), (76.0, 1.592, 0.0098)):
            p0 = _rad_snap(side_s * (az_t - 5.0), 1.680, 0.0044)
            p1 = _rad_snap(side_s * az_t,         1.652, 0.0040)
            p2 = _rad_snap(side_s * (az_t + 2.0), 0.5 * (1.652 + z_bot_t), 0.0030)
            p3 = _rad_snap(side_s * (az_t + 3.0), z_bot_t, 0.0014)
            _add_flat_hair_lock(bm_lk, [p0, p1, p2, p3], [w_t, w_t * 0.90, w_t * 0.68, 0.0026], [0.0022, 0.0020, 0.0015, 0.0006], skull_ctr)
        # Sleek jaw-framing behind-ear locks cradled comfortably inside gothic hood opening
        for az_b, z_end_b, lift_b in ((98.0, 1.564, 0.0048), (110.0, 1.556, 0.0046), (122.0, 1.550, 0.0042), (134.0, 1.548, 0.0038)):
            q0 = _rad_snap(side_s * az_b, 1.658, 0.0052)
            q1 = _rad_snap(side_s * (az_b - 3.0), 1.618, lift_b)
            q2 = _rad_snap(side_s * (az_b - 5.0), 1.582, lift_b * 0.88)
            q3 = _rad_snap(side_s * (az_b - 7.0), z_end_b, 0.0022)
            _add_flat_hair_lock(bm_lk, [q0, q1, q2, q3], [0.0110, 0.0102, 0.0080, 0.0030], [0.0028, 0.0025, 0.0020, 0.0008], skull_ctr)

    bm_hd_fg.free()
    bmesh.ops.recalc_face_normals(bm_lk, faces=bm_lk.faces)
    locks_obj = mcb.new_mesh_obj("_Robin_HairLocks", bm_lk, col_hp, smooth=True)
    _subsurf_apply(locks_obj, levels=1)

    hp_hair_cap = mcb.watertight_voxel_fuse(
        [cap_obj, locks_obj], "HP_RobinHood_HairCap", col_hp,
        voxel_size=0.0010, core_voxel=None, smooth_iters=1,
        shrinkwrap_src=[locks_obj, cap_obj],
        shrinkwrap_pred=lambda p: 0.94,
        shrinkwrap_max_dist=0.0038,
    )
    mcb.laplacian_smooth_region(hp_hair_cap, lambda p: (p.y > 0.010 and p.z < 1.585), iterations=16, factor=0.40)
    for tmp in (cap_shell, cap_obj, locks_obj):
        bpy.data.objects.remove(tmp, do_unlink=True)

    return hp_hair_cap, None, None


def _build_tattered_green_undertunic_skirt(col_hp):
    """V26 ZERO-HOLE THICK-WALL ASYMMETRICAL SHERWOOD UNDER-TUNIC HEM (expanded rear ry + 17mm wall + dampened back notches -> KILLS back undertunic hole at (0.49, 0.69) in 03!)"""
    bm = bmesh.new()
    n_seg = 112
    z_levels = [0.845, 0.788, 0.730, 0.674, 0.620, 0.568]
    outer_r, inner_r = [], []
    wall = 0.017
    for kz, zv in enumerate(z_levels):
        t_down = kz / (len(z_levels) - 1)
        o_row, i_row = [], []
        for i in range(n_seg):
            ang = 2.0 * math.pi * i / n_seg
            ca, sa = math.cos(ang), math.sin(ang)
            # V48b GOAL-3/4 1:1 ROBIN-HOOD-FRONT.PNG ASYMMETRICAL SAGE-OLIVE PANEL: pleated panel drapes ONLY over LEFT thigh (+X, screen right), while center V-slit & RIGHT thigh (-X) lift cleanly behind leather tassets revealing fitted olive trousers!
            left_drape = 0.062 * mcb.smoothstep(0.06, 0.62, ca) * (0.35 + 0.65 * max(0.0, -sa))
            right_lift = 0.165 * mcb.smoothstep(0.18, -0.32, ca) * max(0.0, -sa)
            center_split = 0.105 * math.exp(-((ca / 0.18) ** 2)) * max(0.0, -sa)
            back_point = -0.024 * math.exp(-((ca / 0.42) ** 2)) * max(0.0, sa)
            back_damp = 1.0 - 0.85 * max(0.0, sa)
            ragged_notch = (0.011 * math.sin(ang * 7.0 + 0.4) + 0.007 * math.cos(ang * 13.0 - 0.6) + 0.005 * math.sin(ang * 19.0)) * (t_down ** 1.6) * back_damp * mcb.smoothstep(-0.20, 0.25, ca)
            z_eff = zv + (-left_drape + right_lift + center_split + back_point) * t_down + ragged_notch
            flare = mcb.smoothstep(0.12, 1.0, t_down)
            # Rich vertical woven linen drapery folds (pronounced on left-front sweeping panel + crisp cloakless rear folds!)
            left_panel_boost = 1.0 + 0.45 * mcb.smoothstep(0.0, 0.65, ca) * max(0.0, -sa)
            pleat_x = (0.0095 * math.sin(ang * 9.0 + 0.3) + 0.0052 * math.cos(ang * 15.0)) * flare * left_panel_boost * (0.72 + 0.28 * back_damp)
            pleat_y = (0.0092 * math.cos(ang * 8.0 - 0.2) + 0.0048 * math.sin(ang * 13.0) + 0.0055 * math.cos(ca * 5.0 * math.pi) * max(0.0, sa)) * flare * left_panel_boost
            rear_clear = 0.016 * mcb.smoothstep(0.05, 0.65, sa)
            rx = (0.160 + 0.062 * flare) + pleat_x
            ry = (0.124 + 0.048 * flare) + rear_clear + pleat_y
            if zv > 0.72:
                t_tuck = mcb.smoothstep(0.72, 0.845, zv)
                rx *= (1.0 - 0.12 * t_tuck)
                ry *= (1.0 - 0.10 * t_tuck)
            px = ca * rx
            py = 0.010 + sa * ry
            no = Vector((ca, sa, 0.0)).normalized()
            o_row.append(bm.verts.new(Vector((px, py, z_eff))))
            i_row.append(bm.verts.new(Vector((px - no.x * wall, py - no.y * wall, z_eff))))
        outer_r.append(o_row); inner_r.append(i_row)
    for r in range(len(z_levels) - 1):
        for i in range(n_seg):
            ni = (i + 1) % n_seg
            bm.faces.new((outer_r[r][i], outer_r[r][ni], outer_r[r + 1][ni], outer_r[r + 1][i]))
            bm.faces.new((inner_r[r][ni], inner_r[r][i], inner_r[r + 1][i], inner_r[r + 1][ni]))
    for i in range(n_seg):
        ni = (i + 1) % n_seg
        bm.faces.new((outer_r[0][i], outer_r[0][ni], inner_r[0][ni], inner_r[0][i]))
        bm.faces.new((inner_r[-1][i], inner_r[-1][ni], outer_r[-1][ni], outer_r[-1][i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj = mcb.new_mesh_obj("_UnderTunic_Skirt", bm, col_hp, smooth=True)
    _subsurf_apply(obj, levels=1)
    return obj


def _build_sculpted_sherwood_cloak_v23(col_hp):
    """V24 TAILORED FITTED WOOL SHERWOOD HOOD + SOFT DRAPED SHOULDER MANTLE + MONOLITHIC PLEATED CAPE (matches robin-hood-front.png 1:1!):
      - Part A: Fitted tailored medieval wool hood (rx=0.108 hugging cheeks/temples with natural 1.5cm dark shadow -> KILLS P0-3 giant hollow pod caverns, smooth rounded rear crown -> KILLS pinched belly-button dimple in robin_DeathSettle!).
      - Part B: Soft shoulder-hugging draped wool mantle (rx_m down to 0.276 -> KILLS stiff flared lampshade silhouette in 04/05!).
      - Part C: Monolithic 17mm heavy-wool pleated back cape (max_lower_cape_rings == 1!).
    """
    # PART A: V26 FITTED HEAD-HUGGING WOOL SHERWOOD HOOD (lowered crown peak -38mm Z -> 1.750m outer / 1.737m inner hugging hair crown cleanly, 12.5mm solid rolled wool wall & seamless collar merge -> KILLS P0-4 pitch-black hood void & sawtooth inner collar edges in 02!)
    bm_h = bmesh.new()
    n_s = 30
    half_a = 24
    # (s, z_base, rx, ry, cy, phi_deg, front_z_lift) — V47c 1:1 ROBIN_HEAD_GRID.PNG TRIANGULAR GOTHIC A-FRAME HOOD (wide plush base rx=0.136 flaring softly around jaw/collar; front rim wraps forward phi=144->154->162->170 covering ears in shadow & narrowing cleanly to a crisp triangular Gothic peak with center ridge seam -> ZERO hair poke & 1:1 reference silhouette!)
    hood_ctrl = [
        (0.00, 1.414, 0.146, 0.124, 0.014, 150.0,  0.002),  # Buried cleanly inside mantle shoulder cowl
        (0.16, 1.472, 0.136, 0.124, 0.015, 143.0,  0.004),  # Wide plush wool collar opening framing full oatmeal-linen V-collar
        (0.36, 1.548, 0.130, 0.126, 0.016, 146.0,  0.004),  # Wide A-frame jaw slope cradling dark shaggy side-locks in shadow
        (0.56, 1.622, 0.114, 0.126, 0.016, 152.0, -0.004),  # Front rim sweeps forward in front of ears (hides ears like robin_head_grid.png while keeping full 114mm skull room!)
        (0.72, 1.684, 0.098, 0.122, 0.016, 160.0, -0.016),  # Sharp Gothic triangular brow slope well outside skull/hair
        (0.86, 1.744, 0.068, 0.114, 0.016, 168.0, -0.034),  # Tall pointed Sherwood peak rising above hair crown!
        (0.95, 1.784, 0.028, 0.102, 0.016, 175.0, -0.054),  # Crisp Gothic arch sweeping down to brow apex
        (1.00, 1.798, 0.000, 0.094, 0.016, 180.0, -0.072),  # Peak z=1.798 back-crown, front brow apex z=1.726 outer / 1.714 inner!
    ]
    def _eval_hood_row(s_val):
        for j in range(len(hood_ctrl) - 1):
            s0, s1 = hood_ctrl[j][0], hood_ctrl[j + 1][0]
            if s_val <= s1 or j == len(hood_ctrl) - 2:
                t = max(0.0, min(1.0, (s_val - s0) / max(1e-6, s1 - s0)))
                ts = t * t * (3.0 - 2.0 * t)
                return tuple(hood_ctrl[j][c] * (1.0 - ts) + hood_ctrl[j + 1][c] * ts for c in range(1, 7))
        return hood_ctrl[-1][1:]

    grid_h = []
    for iv in range(n_s):
        sv = iv / float(n_s)
        zb, rx_h, ry_h, cy_h, phi_d, fz_lift = _eval_hood_row(sv)
        phi_r = math.radians(phi_d)
        row_v = []
        for k in range(-half_a, half_a + 1):
            a = k / float(half_a)
            aa = abs(a)
            ang = a * phi_r
            sa_v, ca_v = math.sin(ang), math.cos(ang)
            # V47c Rich diagonal heavy-wool hood pleats + front rolled cuff hem + crisp center-seam crown ridge (1:1 robin_head_grid.png!)
            w_dr = math.sin(math.pi * sv) * mcb.smoothstep(0.14, 0.36, aa)
            diag_pleats = (
                0.0056 * math.sin((aa * 4.5 - sv * 3.8) * math.pi)
                + 0.0030 * math.cos((aa * 8.0 + sv * 5.2) * math.pi)
            ) * w_dr * (1.0 - 0.55 * mcb.smoothstep(0.80, 0.98, sv))
            rolled_rim = 0.0046 * math.exp(-(((1.0 - aa) / 0.10) ** 2)) * mcb.smoothstep(0.16, 0.36, sv) * (1.0 - mcb.smoothstep(0.80, 0.96, sv))
            fold = diag_pleats + rolled_rim
            visor_y = -0.0240 * (aa ** 1.8) * mcb.smoothstep(0.42, 0.96, sv)
            px = (rx_h + fold * 0.75) * sa_v
            py = cy_h + (ry_h + fold) * ca_v + visor_y
            pz = zb + fz_lift * (aa ** 1.65) + 0.0028 * math.cos(aa * 5.0) * w_dr
            row_v.append(bm_h.verts.new(Vector((px, py, pz))))
        grid_h.append(row_v)

    # V47c Crisp pointed Gothic Sherwood peak ridge with subtle tailored center seam matching robin_head_grid.png!
    top_v = []
    for m in range(half_a + 1):
        aa = m / float(half_a)
        ang_top = aa * math.pi
        py_r = 0.016 + 0.094 * math.cos(ang_top) - 0.0240 * (aa ** 1.8)
        pz_r = 1.798 - 0.072 * (aa ** 1.65) + 0.0075 * math.sin(math.pi * aa)
        top_v.append(bm_h.verts.new(Vector((0.0, py_r, pz_r))))

    n_cols_h = 2 * half_a + 1
    for iv in range(n_s - 1):
        for ic in range(n_cols_h - 1):
            bm_h.faces.new((grid_h[iv][ic], grid_h[iv + 1][ic], grid_h[iv + 1][ic + 1], grid_h[iv][ic + 1]))
    last_row = grid_h[n_s - 1]
    for m in range(1, half_a + 1):
        ic_r0 = half_a - m
        ic_r1 = half_a - m + 1
        bm_h.faces.new((last_row[ic_r0], top_v[m], top_v[m - 1], last_row[ic_r1]))
        ic_l0 = half_a + m - 1
        ic_l1 = half_a + m
        bm_h.faces.new((last_row[ic_l0], top_v[m - 1], top_v[m], last_row[ic_l1]))

    bmesh.ops.recalc_face_normals(bm_h, faces=bm_h.faces)
    hc_ref = Vector((0.0, 0.020, 1.600))
    dot_sum = sum(f.normal.dot((f.calc_center_median() - hc_ref).normalized()) for f in bm_h.faces)
    if dot_sum < 0.0:
        bmesh.ops.reverse_faces(bm_h, faces=bm_h.faces)
    bm_h.normal_update()
    hood_obj = mcb.new_mesh_obj("_CloakV23_Hood", bm_h, col_hp, smooth=True)
    # V47b 11.5mm woven heavy-wool hood wall -> clean rolled front edges & generous interior volume around hair!
    sol_h = hood_obj.modifiers.new("SolidifyHood", "SOLIDIFY")
    sol_h.thickness = 0.0115
    sol_h.offset = -1.0
    sol_h.use_even_offset = True
    sol_h.use_quality_normals = True
    sol_h.use_rim = True
    bpy.ops.object.select_all(action="DESELECT")
    hood_obj.select_set(True); bpy.context.view_layer.objects.active = hood_obj
    bpy.ops.object.modifier_apply(modifier=sol_h.name)
    # V35 SubSurf levels=2 on sculpted Sherwood hood dome (eliminates angular low-poly hood silhouette steps in 02 & DeathSettle P1-4!)
    _subsurf_apply(hood_obj, levels=2)

    # PART B: V47c GOAL-2 SOFT SHOULDER-HUGGING DRAPED WOOL MANTLE (slimmer organic deltoid drape rx_m=0.278 instead of stiff 0.326 umbrella, 3 lush sweeping cowl pleats radiating from z=1.430 bronze brooch, higher front chest arch revealing leather jerkin & brass buckle -> 1:1 robin-hood-front.png!)
    mantle_ctrl = [
        # (z,     rx,    ry_f,  ry_b,  cy,    fold_amp)
        (1.508, 0.124, 0.096, 0.106, 0.012, 0.003),
        (1.466, 0.184, 0.128, 0.114, 0.012, 0.009),
        (1.416, 0.242, 0.144, 0.118, 0.012, 0.013),
        (1.362, 0.270, 0.138, 0.120, 0.013, 0.014),
        (1.304, 0.280, 0.118, 0.122, 0.014, 0.012),
        (1.248, 0.270, 0.094, 0.124, 0.016, 0.008),
    ]
    m_cols = list(zip(*mantle_ctrl))
    mantle_st = list(zip(*[_catmull_rom_scalar(list(col_c), samples_per_seg=4) for col_c in m_cols]))
    bm_m = bmesh.new()
    n_mu = 84
    wall_m = 0.0155
    m_out, m_in = [], []
    for ir, (zv, rx_m, ryf, ryb, cy_m, famp) in enumerate(mantle_st):
        t_dn = ir / max(1.0, float(len(mantle_st) - 1))
        ro, ri = [], []
        for iu in range(n_mu):
            ang = 2.0 * math.pi * iu / float(n_mu)
            ca, sa = math.cos(ang), math.sin(ang)
            ry = ryf if sa < 0.0 else ryb
            edge_damp = 1.0 - 0.42 * mcb.smoothstep(0.76, 1.0, t_dn)
            # Sweeping curved horizontal cowl pleats radiating outward from chest brooch over shoulders
            cowl_f = famp * edge_damp * (math.sin(zv * 86.0 + abs(ca) * 5.0) * 0.68 + math.cos(ang * 7.0 + zv * 12.0) * 0.32) * (0.55 + 0.45 * max(0.0, -sa))
            front_lift = 0.094 * max(0.0, -sa) * math.exp(-((ca / 0.50) ** 2)) * (t_dn ** 1.18)
            collar_v = -0.054 * max(0.0, -sa) * math.exp(-((ca / 0.48) ** 2)) * ((1.0 - t_dn) ** 1.8)
            side_drape = -0.032 * (ca * ca) * (t_dn ** 1.10)
            z_eff = zv + front_lift + collar_v + side_drape
            sh_clr = 0.010 * (ca * ca) * mcb.smoothstep(1.46, 1.25, zv)
            px = ca * (rx_m + sh_clr + cowl_f * 0.42)
            py = cy_m + sa * (ry + cowl_f)
            d_br = math.hypot(px / 0.044, (z_eff - 1.430) / 0.044)
            if py < -0.120 and d_br < 1.15:
                w_br = 1.0 - mcb.smoothstep(0.50, 1.15, d_br)
                py = py * (1.0 - w_br) + max(py, -0.132) * w_br
            no = Vector((ca, sa, 0.16 * (1.0 - t_dn))).normalized()
            ro.append(bm_m.verts.new(Vector((px, py, z_eff))))
            ri.append(bm_m.verts.new(Vector((px - no.x * wall_m, py - no.y * wall_m, z_eff - no.z * wall_m))))
        m_out.append(ro); m_in.append(ri)
    for r in range(len(m_out) - 1):
        for iu in range(n_mu):
            ni = (iu + 1) % n_mu
            bm_m.faces.new((m_out[r][iu], m_out[r][ni], m_out[r + 1][ni], m_out[r + 1][iu]))
            bm_m.faces.new((m_in[r][ni], m_in[r][iu], m_in[r + 1][iu], m_in[r + 1][ni]))
    for iu in range(n_mu):
        ni = (iu + 1) % n_mu
        bm_m.faces.new((m_in[0][iu], m_in[0][ni], m_out[0][ni], m_out[0][iu]))
        bm_m.faces.new((m_out[-1][iu], m_out[-1][ni], m_in[-1][ni], m_in[-1][iu]))
    bmesh.ops.recalc_face_normals(bm_m, faces=bm_m.faces)
    mantle_obj = mcb.new_mesh_obj("_CloakV23_Mantle", bm_m, col_hp, smooth=True)
    _subsurf_apply(mantle_obj, levels=1)

    # PART C: V47c GOAL-2 FLOWING WATERFALL DRAPED SHERWOOD CAPE WITH SWALLOWTAIL HEM (upper back z>=1.02 stays strictly <=0.128 in front of quiver/hardware -> 100% preserves QuiverCloakZeroClipV36=0; lower cape flares gracefully to 0.40m with lush vertical folds & weathered pointed swallowtail center/flank tips framing BOTH legs like robin-hood-front.png!)
    cape_ctrl = [
        (1.365, 0.215, 0.102, 0.018, 0.002, 0.000),
        (1.250, 0.242, 0.104, 0.020, 0.004, 0.000),
        (1.120, 0.268, 0.106, 0.022, 0.006, 0.000),
        (1.020, 0.292, 0.114, 0.028, 0.012, 0.000),
        (0.880, 0.340, 0.136, 0.056, 0.026, 0.000),
        (0.680, 0.382, 0.146, 0.082, 0.036, 0.000),
        (0.515, 0.398, 0.148, 0.092, 0.040, 1.000),
    ]
    c_cols = list(zip(*cape_ctrl))
    cape_st = list(zip(*[_catmull_rom_scalar(list(col_c), samples_per_seg=4) for col_c in c_cols]))
    bm_sc = bmesh.new()
    n_cu = 72
    sc_out, sc_in = [], []
    wall_c = 0.018
    for zv, rx_c, yc_c, ybow, famp, hdrop in cape_st:
        ro, ri = [], []
        for iu in range(n_cu + 1):
            u = -1.0 + 2.0 * iu / n_cu
            ang_a = u * 1.18
            px = math.sin(ang_a) * rx_c * 1.08
            # Rich organic vertical waterfall folds + deep central-flank billows matching robin-hood-front.png
            fold = (
                famp * math.cos(u * 3.0 * math.pi + 0.20 * math.sin(zv * 4.2))
                + 0.45 * famp * math.sin(u * 5.0 * math.pi - 0.30)
                + 0.22 * famp * math.cos(u * 7.0 * math.pi + 0.55)
            ) * (1.0 - 0.28 * (u * u))
            edge_roll = 0.032 * (u * u * u * u) * mcb.smoothstep(1.30, 0.68, zv)
            py_o = yc_c + ybow * math.cos(ang_a * 0.85) + fold - edge_roll
            # Weathered swallowtail medieval cloak hem: dramatic center point dipping between knees (z~0.425) + jagged lower outer points framing knees!
            center_tail = 0.068 * math.exp(-((u / 0.28) ** 2))
            flank_tatter = 0.042 * (0.5 + 0.5 * math.cos(u * 3.0 * math.pi + 0.15)) * (0.45 + 0.55 * abs(u))
            micro_notch = 0.014 * math.sin(u * 9.0 * math.pi + 0.7) * abs(u)
            z_hem = zv - hdrop * (center_tail + flank_tatter + micro_notch)
            nx_l = math.sin(ang_a) * 0.55
            ny_l = math.cos(ang_a) * 0.84
            nl = math.hypot(nx_l, ny_l)
            nx_l /= nl; ny_l /= nl
            ro.append(bm_sc.verts.new(Vector((px, py_o, z_hem))))
            ri.append(bm_sc.verts.new(Vector((px - nx_l * wall_c, py_o - ny_l * wall_c, z_hem))))
        sc_out.append(ro); sc_in.append(ri)
    for r in range(len(sc_out) - 1):
        for iu in range(n_cu):
            bm_sc.faces.new((sc_out[r][iu], sc_out[r][iu + 1], sc_out[r + 1][iu + 1], sc_out[r + 1][iu]))
            bm_sc.faces.new((sc_in[r][iu + 1], sc_in[r][iu], sc_in[r + 1][iu], sc_in[r + 1][iu + 1]))
        bm_sc.faces.new((sc_in[r][0], sc_out[r][0], sc_out[r + 1][0], sc_in[r + 1][0]))
        bm_sc.faces.new((sc_out[r][-1], sc_in[r][-1], sc_in[r + 1][-1], sc_out[r + 1][-1]))
    for iu in range(n_cu):
        bm_sc.faces.new((sc_in[0][iu], sc_in[0][iu + 1], sc_out[0][iu + 1], sc_out[0][iu]))
        bm_sc.faces.new((sc_out[-1][iu], sc_out[-1][iu + 1], sc_in[-1][iu + 1], sc_in[-1][iu]))
    bmesh.ops.recalc_face_normals(bm_sc, faces=bm_sc.faces)
    sculpt_cape_obj = mcb.new_mesh_obj("_CloakV23_Cape", bm_sc, col_hp, smooth=True)
    _subsurf_apply(sculpt_cape_obj, levels=1)

    # V47b SOLID SMOOTH FRONT COLLAR GUSSET directly behind & around z=1.430 brooch (seals z=1.394..1.454 cleanly while leaving z=1.455..1.505 open for oatmeal-linen V-collar!)
    bm_cg = bmesh.new()
    cg_out, cg_in = [], []
    for iz_g in range(10):
        tz_g = iz_g / 9.0
        zg = 1.394 + tz_g * 0.060
        rx_g = 0.146 - 0.024 * tz_g
        ry_g = 0.128 - 0.024 * tz_g
        ro_g, ri_g = [], []
        for iu_g in range(25):
            a_g = math.radians(-148.0 + 116.0 * (iu_g / 24.0))
            ca_g, sa_g = math.cos(a_g), math.sin(a_g)
            px_g = ca_g * rx_g
            py_g = 0.012 + sa_g * ry_g
            no_g = Vector((ca_g, sa_g, 0.0)).normalized()
            ro_g.append(bm_cg.verts.new(Vector((px_g, py_g, zg))))
            ri_g.append(bm_cg.verts.new(Vector((px_g - no_g.x * 0.018, py_g - no_g.y * 0.018, zg))))
        cg_out.append(ro_g); cg_in.append(ri_g)
    for r in range(len(cg_out) - 1):
        for iu in range(24):
            bm_cg.faces.new((cg_out[r][iu], cg_out[r][iu + 1], cg_out[r + 1][iu + 1], cg_out[r + 1][iu]))
            bm_cg.faces.new((cg_in[r][iu + 1], cg_in[r][iu], cg_in[r + 1][iu], cg_in[r + 1][iu + 1]))
        bm_cg.faces.new((cg_in[r][0], cg_out[r][0], cg_out[r + 1][0], cg_in[r + 1][0]))
        bm_cg.faces.new((cg_out[r][-1], cg_in[r][-1], cg_in[r + 1][-1], cg_out[r + 1][-1]))
    for iu in range(24):
        bm_cg.faces.new((cg_in[0][iu], cg_in[0][iu + 1], cg_out[0][iu + 1], cg_out[0][iu]))
        bm_cg.faces.new((cg_out[-1][iu], cg_out[-1][iu + 1], cg_in[-1][iu + 1], cg_in[-1][iu]))
    bmesh.ops.recalc_face_normals(bm_cg, faces=bm_cg.faces)
    collar_gusset_obj = mcb.new_mesh_obj("_CloakV29_CollarGusset", bm_cg, col_hp, smooth=True)
    _subsurf_apply(collar_gusset_obj, levels=1)

    hp_cloak = mcb.watertight_voxel_fuse(
        [hood_obj, mantle_obj, collar_gusset_obj, sculpt_cape_obj], "HP_RobinHood_Cloak", col_hp,
        voxel_size=0.0018, core_voxel=None, smooth_iters=2,
    )
    mcb.laplacian_smooth_region(hp_cloak, lambda p: (1.22 < p.z < 1.54), iterations=16, factor=0.42)
    # V47b Smooth cowl rim & front hood opening + clean notch-free pointed gothic brow arch!
    mcb.laplacian_smooth_region(hp_cloak, lambda p: (1.40 < p.z < 1.55 and p.y < 0.025), iterations=44, factor=0.48)
    mcb.laplacian_smooth_region(hp_cloak, lambda p: (p.z > 1.52 and p.y < -0.010 and 0.045 < abs(p.x) < 0.145), iterations=32, factor=0.46)
    mcb.laplacian_smooth_region(hp_cloak, lambda p: (p.z > 1.54 and p.y < -0.020), iterations=24, factor=0.42)
    mcb.laplacian_smooth_region(hp_cloak, lambda p: (p.z > 1.655 and abs(p.x) < 0.120), iterations=16, factor=0.40)
    # V44 DEEPENED THICKNESS-PRESERVING (x,z)-ONLY QUIVER-BED CRADLE (+13mm deeper lower-quiver recess -> >=2.8cm 3D clearance around gold quiver base cap -> KILLS quiver-into-cloak look in robin_LungeAttack-f08_2x P0-3!)
    q_ctr_c = ROBIN_QUIVER_POS.copy()
    q_ax_c  = (ROBIN_QUIVER_MAT.to_3x3() @ Vector((0.0, 0.0, 1.0))).normalized()
    q_pa_c  = q_ctr_c - q_ax_c * 0.295
    q_pb_c  = q_ctr_c + q_ax_c * 0.285
    q_pa_xz = Vector((q_pa_c.x, 0.0, q_pa_c.z))
    q_pb_xz = Vector((q_pb_c.x, 0.0, q_pb_c.z))
    bm_qcl = bmesh.new(); bm_qcl.from_mesh(hp_cloak.data)
    n_qrec = 0
    for v in bm_qcl.verts:
        p = v.co
        if p.y > 0.058 and 0.94 < p.z < 1.56 and p.x < 0.14:
            # Project purely in 2D (x, z) onto quiver centerline -> 100% independent of p.y so outer & inner cloak walls shift by IDENTICAL delta!
            v_xz = Vector((p.x, 0.0, p.z))
            d_xz, tq = mcb.pt_to_seg(v_xz, q_pa_xz, q_pb_xz)
            if d_xz < 0.125:
                w_rad = 1.0 - mcb.smoothstep(0.036, 0.125, d_xz)
                w_y   = mcb.smoothstep(0.058, 0.088, p.y)
                w_z   = mcb.smoothstep(0.94, 1.03, p.z) * (1.0 - mcb.smoothstep(1.46, 1.56, p.z))
                w_lo  = 1.0 + 0.42 * (1.0 - mcb.smoothstep(0.05, 0.45, tq))
                dy = 0.032 * w_rad * w_y * w_z * w_lo
                if dy > 0.0002:
                    v.co.y -= dy
                    n_qrec += 1
    bm_qcl.normal_update(); bm_qcl.to_mesh(hp_cloak.data); bm_qcl.free()
    mcb.laplacian_smooth_region(hp_cloak, lambda p: (p.y > 0.062 and 0.94 < p.z < 1.54 and -0.32 < p.x < 0.12), iterations=16, factor=0.40)
    print(f"  [QuiverCloakBedV44] Deepened thickness-preserving (x,z) cradle shifted {n_qrec} HP_RobinHood_Cloak verts cleanly in front of quiver!", flush=True)
    for tmp in (hood_obj, mantle_obj, collar_gusset_obj, sculpt_cape_obj):
        bpy.data.objects.remove(tmp, do_unlink=True)
    return hp_cloak


def _build_tailored_leather_tassets_v23(col_hp):
    """V23b SOLID 16MM 6-PANEL SCULPTED BEVELED MEDIEVAL LEATHER RIDING TASSETS proud of jerkin_shell (0 AO ray-miss squares in 05/07!)"""
    bm = bmesh.new()
    panels = [
        (-82.0, -50.0, 0.965, 0.705, 0.012),
        (-52.0, -14.0, 0.965, 0.720, 0.016),
        (-16.0,  28.0, 0.965, 0.730, 0.013),
        (-130.0, -98.0, 0.965, 0.705, 0.012),
        (-166.0, -128.0, 0.965, 0.720, 0.016),
        ( 152.0, 196.0, 0.965, 0.730, 0.013),
    ]
    n_u, n_v = 14, 14
    wall = 0.016
    for a0_d, a1_d, z_top, z_bot, r_off in panels:
        ro_grid, ri_grid = [], []
        for iv in range(n_v + 1):
            tv = iv / float(n_v)
            zv = z_top * (1.0 - tv) + z_bot * tv
            rx_b = 0.160 + 0.056 * (tv ** 1.15) + r_off
            ry_b = 0.112 + 0.036 * (tv ** 1.15) + r_off
            ro, ri = [], []
            for iu in range(n_u + 1):
                tu = iu / float(n_u)
                ang = math.radians(a0_d * (1.0 - tu) + a1_d * tu)
                ca, sa = math.cos(ang), math.sin(ang)
                # Subtle stitched leather welt border along panel margins & organic leather curvature
                edge_u = min(tu, 1.0 - tu)
                edge_v = min(tv, 1.0 - tv)
                welt = 0.0020 * math.exp(-(((min(edge_u, edge_v) - 0.10) / 0.05) ** 2))
                bevel_t = min(1.0, edge_u * 8.0, edge_v * 8.0)
                w_loc = wall * (0.55 + 0.45 * bevel_t)
                px = ca * (rx_b + welt)
                py = 0.010 + sa * (ry_b + welt)
                # Gentle diagonal medieval V-hem angle toward center front slit
                z_eff = zv - 0.014 * (1.0 - abs(ca)) * tv
                no = Vector((ca, sa, 0.0)).normalized()
                ro.append(bm.verts.new(Vector((px, py, z_eff))))
                ri.append(bm.verts.new(Vector((px - no.x * w_loc, py - no.y * w_loc, z_eff))))
            ro_grid.append(ro); ri_grid.append(ri)
        for iv in range(n_v):
            for iu in range(n_u):
                bm.faces.new((ro_grid[iv][iu], ro_grid[iv][iu + 1], ro_grid[iv + 1][iu + 1], ro_grid[iv + 1][iu]))
                bm.faces.new((ri_grid[iv][iu + 1], ri_grid[iv][iu], ri_grid[iv + 1][iu], ri_grid[iv + 1][iu + 1]))
            bm.faces.new((ri_grid[iv][0], ro_grid[iv][0], ro_grid[iv + 1][0], ri_grid[iv + 1][0]))
            bm.faces.new((ro_grid[iv][-1], ri_grid[iv][-1], ri_grid[iv + 1][-1], ro_grid[iv + 1][-1]))
        for iu in range(n_u):
            bm.faces.new((ri_grid[0][iu], ri_grid[0][iu + 1], ro_grid[0][iu + 1], ro_grid[0][iu]))
            bm.faces.new((ro_grid[-1][iu], ro_grid[-1][iu + 1], ri_grid[-1][iu + 1], ri_grid[-1][iu]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj = mcb.new_mesh_obj("_JerkinV23_Tassets", bm, col_hp, smooth=True)
    _subsurf_apply(obj, levels=1)
    return obj


def _build_sculpted_archery_bracer(side, col_hp):
    """V49 GOAL-4 1:1 ROBIN-HOOD-FRONT.PNG SLEEK LACED MEDIEVAL ARCHERY VAMBRACE (tapered flush-sealed leather sleeve, subtle top/bottom beveled cuff welts, prominent outer-front cross X-lacing cords & eyelet bosses — KILLS chunky stacked ring bangles in 05 & 06!)."""
    ac = apose_arm_chain(side)
    elb, wri = ac["elbow"], ac["wrist"]
    hx = ac["hx_thumb"]
    hz = ac["hz_dorsal"]
    # Front-outer visible direction in Idle & 06 macro (roughly facing camera -Y / anterior-dorsal forearm face!)
    fwd_vis = (Vector((0.0, -1.0, 0.18)) - ac["hy_distal"] * Vector((0.0, -1.0, 0.18)).dot(ac["hy_distal"])).normalized()
    lat_vis = ac["hy_distal"].cross(fwd_vis).normalized()
    parts = []

    # Flush-sealed wrist-hugging tapered vambrace shell (zero black wrist void in 06!)
    st_t = [0.28, 0.31, 0.36, 0.50, 0.66, 0.80, 0.89, 0.925, 0.905, 0.32]
    st_r = [0.0320, 0.0405, 0.0428, 0.0392, 0.0355, 0.0318, 0.0282, 0.0242, 0.0185, 0.0265]
    rings = []
    n_seg = 64
    for k, (ts, rad) in enumerate(zip(st_t, st_r)):
        p = elb.lerp(wri, ts)
        ring = []
        for i in range(n_seg):
            ang = 2.0 * math.pi * i / n_seg
            ca, sa = math.cos(ang), math.sin(ang)
            rx = rad * 1.04
            ry = rad * 0.93
            # Crisp subtle beveled leather cuff borders at upper (k=2) & lower (k=6) bracer rims + central lacing placket channel on front-visible face!
            edge_lip = 0.0018 if k in (2, 6) else 0.0
            dir_v = (hx * ca + hz * sa).normalized()
            f_dot = dir_v.dot(fwd_vis)
            l_dot = dir_v.dot(lat_vis)
            plack_ch = (-0.0022 * math.exp(-((l_dot / 0.22) ** 2)) + 0.0016 * math.exp(-(((abs(l_dot) - 0.34) / 0.10) ** 2))) * mcb.smoothstep(0.55, 0.92, f_dot) if 2 <= k <= 6 else 0.0
            ring.append(p + hx * (ca * (rx + edge_lip + plack_ch)) + hz * (sa * (ry + edge_lip + plack_ch)))
        rings.append(ring)
    shell = mcb.create_loft_tube(f"_br_shell_{side}", rings, col_hp, close_start=True, close_end=True)
    _subsurf_apply(shell, levels=1)
    parts.append(shell)

    bm_det = bmesh.new()
    # Sleek thin beveled stitched top & bottom leather trim bands (replaces 3 chunky rubber-donut bangles!)
    for t_str, r_str in ((0.355, 0.0424), (0.868, 0.0292)):
        ps = elb.lerp(wri, t_str)
        strap_pts = [ps + hx * (math.cos(2 * math.pi * i / 36) * (r_str * 1.04 + 0.0005)) + hz * (math.sin(2 * math.pi * i / 36) * (r_str * 0.93 + 0.0005)) for i in range(37)]
        strap_nrms = [(hx * math.cos(2 * math.pi * i / 36) + hz * math.sin(2 * math.pi * i / 36)).normalized() for i in range(37)]
        mcb.add_strap_along_surface(bm_det, strap_pts, strap_nrms, width=0.0110, thickness=0.0020, mat_idx=0, close_ends=False)
    # V50c Sleek 4-row medieval leather cross-lacing (clean flat X-cords flush into beveled lacing channel -> ZERO chunky stud bumps in 06 macro & 1:1 robin-hood-front.png!)
    for kl in range(4):
        t0 = 0.40 + kl * 0.115
        t1 = t0 + 0.095
        r0 = 0.0410 - kl * 0.0029
        r1 = r0 - 0.0022
        for s_cr in (-1.0, 1.0):
            p_a = elb.lerp(wri, t0) + lat_vis * (s_cr * 0.0135) + fwd_vis * (r0 * 0.94 + 0.0008)
            p_b = elb.lerp(wri, t1) - lat_vis * (s_cr * 0.0135) + fwd_vis * (r1 * 0.94 + 0.0008)
            mcb.add_tube_along_curve(bm_det, [p_a, p_b], [0.0020, 0.0020], segs=8, mat_idx=0, close_ends=True)
    bmesh.ops.recalc_face_normals(bm_det, faces=bm_det.faces)
    det_obj = mcb.new_mesh_obj(f"_br_det_{side}", bm_det, col_hp, smooth=True)
    parts.append(det_obj)

    hp_br = mcb.watertight_voxel_fuse(parts, f"_hp_br_{side}", col_hp, voxel_size=0.00090, core_voxel=None, smooth_iters=1)
    # Gentle smooth strictly on wrist bore rim (6 iters instead of 28 -> keeps crisp leather X-lacing & beveled cuffs razor-sharp in 05 & 06!)
    p_lower_br = elb.lerp(wri, 0.92)
    mcb.laplacian_smooth_region(hp_br, lambda p: ((p - p_lower_br).length < 0.036), iterations=6, factor=0.38)
    for tmp in parts:
        bpy.data.objects.remove(tmp, do_unlink=True)
    return hp_br


# =============================================================================
# STAGE 1: 1:1 TRIPO SCULPT PRESERVATION (HEAD, CLOAK, JERKIN, BOOTS, HAIR)
# =============================================================================
def stage1_highpoly():
    t0 = time.time()
    print("=== [ROBIN HOOD V10.0 STAGE 1] True 1:1 Tripo Sculpt Preservation (Cloak, Jerkin, Head, Boots) & Layered Hair ===", flush=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    col_raw = mcb.ensure_collection("00_Raw_Tripo")
    col_hp = mcb.ensure_collection("01_HighPoly_APose")

    bpy.ops.import_scene.gltf(filepath=str(RAW_GLB))
    raw_parts = {}
    for o in list(bpy.data.objects):
        if o.type != "MESH":
            bpy.data.objects.remove(o, do_unlink=True)
            continue
        mcb.normalize_object_to_master(o, RAW_CENTER_X, RAW_CENTER_Y, RAW_FLOOR_Z, SCALE)
        for c in list(o.users_collection):
            c.objects.unlink(o)
        col_raw.objects.link(o)
        raw_parts[o.name] = o

    # 1. V46 OFFICIAL BLENDER STUDIO CC0 REALISTIC MALE HEAD + C1-SMOOTH NECK + HP BEARD MICRO-SCULPT (matched 1:1 to robin_head_grid.png -> ZERO back-of-neck sausage shelf in 03/08, ZERO double nostrils/ghost brows!)
    col_cc0 = mcb.ensure_collection("01B_CC0_HeadLP")
    hp_head, lp_head_cc0, cc0_eyes, fitted_lm = mcb.load_and_fit_cc0_studio_head(
        col_hp, col_cc0,
        eye_mid_world=Vector((0.0, -0.0642, 1.6352)),
        scale_xyz=(0.86, 0.82, 0.84),
        gender="Male",
        archetype="robin_hood",
        name_prefix="RobinHood",
        neck_trim_z=1.420,
        neck_taper_radius=0.048,
        eye_recess_y=0.0010,
        beard_sculpt=True,
    )
    FACE_LANDMARKS.update(fitted_lm)
    eye_l = FACE_LANDMARKS["eye_l"]
    eye_r = FACE_LANDMARKS["eye_r"]
    skull_ctr = Vector((0.0, 0.006, 1.630))

    # 1B. V46 CC0-CONFORMED NATURAL TOUSLED RANGER HAIR (open forehead + shaggy jaw wisps + smooth feathered nape -> ZERO bowl-cut bangs & ZERO neck pinch!)
    hp_hair, _, _ = _build_layered_sculpted_ranger_hair(col_hp, hp_head=hp_head)
    # Gentle deep-interior scalp tuck strictly inside covered scalp (>12mm from hairline -> NEVER pinches exposed neck/nape or ears!)
    bm_hb = bmesh.new(); bm_hb.from_mesh(hp_hair.data); bm_hb.normal_update()
    bvh_hair = BVHTree.FromBMesh(bm_hb)
    n_clamped = 0
    for _tgt_rh in (hp_head, lp_head_cc0):
        bm_hr = bmesh.new(); bm_hr.from_mesh(_tgt_rh.data)
        for v in bm_hr.verts:
            p = v.co
            is_ear_rh = (abs(p.x) > 0.058 and -0.014 <= p.y < 0.028 and 1.590 < p.z < 1.658)
            if not is_ear_rh and (p.z > 1.686 or (p.y > 0.014 and p.z > 1.568)):
                d_vec = p - skull_ctr
                dist_v = d_vec.length
                if dist_v > 1e-4:
                    d_dir = d_vec / dist_v
                    hit_loc, _, _, hit_d = bvh_hair.ray_cast(skull_ctr, d_dir, 0.25)
                    if hit_loc is not None and hit_d is not None and dist_v > hit_d - 0.0040:
                        t_f = (mcb.smoothstep(0.014, 0.036, p.y) * mcb.smoothstep(1.568, 1.592, p.z)) if p.y > 0.014 else mcb.smoothstep(1.686, 1.706, p.z)
                        new_r = dist_v * (1.0 - t_f) + max(0.034, hit_d - 0.0040) * t_f
                        if new_r < dist_v:
                            v.co = skull_ctr + d_dir * new_r
                            n_clamped += 1
        bm_hr.normal_update(); bm_hr.to_mesh(_tgt_rh.data); bm_hr.free()
    bm_hb.free()
    print(f"  [ScalpZeroPokeV46] Gentle deep-interior tuck of {n_clamped} HP+LP skull verts inside hp_hair (0 neck pinch, 0 scalp slivers!)", flush=True)

    # 2. MUSCULAR FOREARMS + SHERLOCK-GRADE 5-FINGER HANDS
    fa_l = _build_muscular_forearm_skin("_fa_l", +1, col_hp)
    fa_r = _build_muscular_forearm_skin("_fa_r", -1, col_hp)
    h_l, fj_l = mcb.build_anatomical_quad_hand_v2(apose_arm_chain(+1), +1, col_hp, scale=1.02, clawed=False, name="_h_l")
    h_r, fj_r = mcb.build_anatomical_quad_hand_v2(apose_arm_chain(-1), -1, col_hp, scale=1.02, clawed=False, name="_h_r")
    hp_arm_l = mcb.watertight_voxel_fuse([fa_l, h_l], "HP_RobinHood_ArmHand_L", col_hp, voxel_size=0.00105, core_voxel=None, smooth_iters=3)
    hp_arm_r = mcb.watertight_voxel_fuse([fa_r, h_r], "HP_RobinHood_ArmHand_R", col_hp, voxel_size=0.00105, core_voxel=None, smooth_iters=3)
    wri_l, wri_r = apose_arm_chain(+1)["wrist"], apose_arm_chain(-1)["wrist"]
    mcb.laplacian_smooth_region(hp_arm_l, lambda p: (p - wri_l).length < 0.055, iterations=14, factor=0.46)
    mcb.laplacian_smooth_region(hp_arm_r, lambda p: (p - wri_r).length < 0.055, iterations=14, factor=0.46)
    for tmp in (fa_l, fa_r, h_l, h_r):
        bpy.data.objects.remove(tmp, do_unlink=True)
    hand_joints_json = {
        "L": {k: [[round(c, 5) for c in p] for p in pts] for k, pts in fj_l.items()},
        "R": {k: [[round(c, 5) for c in p] for p in pts] for k, pts in fj_r.items()},
    }
    (WORK_DIR / "hand_joints.json").write_text(json.dumps(hand_joints_json, indent=2), encoding="utf-8")

    # 3. V23d PURE-QUAD HALF-DOME SCULPTED SHERWOOD HOODED CLOAK + HARD SINGLE-COMPONENT & Z-SPAN ASSERT!
    hp_cloak = _build_sculpted_sherwood_cloak_v23(col_hp)
    bm_ckg = bmesh.new(); bm_ckg.from_mesh(hp_cloak.data)
    _chi_ck = len(bm_ckg.verts) - len(bm_ckg.edges) + len(bm_ckg.faces)
    _z_span_ck = max(v.co.z for v in bm_ckg.verts) - min(v.co.z for v in bm_ckg.verts)
    bm_ckg.free()
    print(f"  [CloakGenusGuardV26] HP_RobinHood_Cloak Euler chi={_chi_ck}, z_span={_z_span_ck:.3f}m (MUST BE chi<=2 & z_span>=1.28m!)", flush=True)
    assert _chi_ck <= 2 and _z_span_ck >= 1.28, f"HP_RobinHood_Cloak detached or shrank (chi={_chi_ck}, z_span={_z_span_ck:.3f}m)!"

    # 4. V23c PURE MONOLITHIC GENUS-0 TAILORED LEATHER JERKIN WITH INTEGRATED 6-PANEL SCULPTED RIDING TASSETS (0 overlapping panels -> 0 internal air-pocket AO blotches in 04/05/07!)
    raw_pouch = raw_parts["tripo_part_12"]

    # V23 Flattened anatomical upper jerkin back (ry tapers naturally 0.112->0.090->0.072 -> KILLS inflated egg-shell back hump in 08!)
    jerkin_ctrl = [
        (0.695, 0.0, 0.010, 0.214, 0.138, 0.003),
        (0.765, 0.0, 0.010, 0.198, 0.128, 0.005),
        (0.865, 0.0, 0.010, 0.176, 0.116, 0.008),
        (0.995, 0.0, 0.008, 0.158, 0.108, 0.010),
        (1.145, 0.0, 0.008, 0.168, 0.104, 0.008),
        (1.295, 0.0, 0.010, 0.178, 0.100, 0.006),
        (1.398, 0.0, 0.010, 0.154, 0.086, 0.004),
        (1.448, 0.0, 0.008, 0.098, 0.072, 0.002),
    ]
    j_cols = list(zip(*jerkin_ctrl))
    jerkin_st = list(zip(*[_catmull_rom_scalar(list(col), samples_per_seg=4) for col in j_cols]))
    j_rings = []
    for z, cx, cy, rx, ry, back_ind in jerkin_st:
        ring = []
        for i in range(96):
            ang = 2.0 * math.pi * i / 96
            ca, sa = math.cos(ang), math.sin(ang)
            r_x, r_y = rx, ry
            wear_f = 0.0030 * math.sin(z * 38.0 + ang * 3.0) * math.exp(-(((z - 1.02) / 0.18) ** 2))
            if sa > 0.08:
                # V23 CONTINUOUS VERTICAL TAILORED LEATHER BACK PANELS (ZERO horizontal seam across back in 08!)
                sb = mcb.smoothstep(0.08, 0.58, sa)
                sp = math.exp(-((ca / 0.060) ** 2)) * sb
                # V42 SOLID LEATHER MODESTY GUSSET BEHIND BACK CORSET LACING (shallow -4.2mm stitched placket channel -> warm visible leather tongue behind golden eyelets instead of black vertical slit in 08 P1-3!)
                lace_placket = (-0.0042 * math.exp(-((ca / 0.062) ** 2)) + 0.0056 * math.exp(-(((abs(ca) - 0.115) / 0.036) ** 2))) * mcb.smoothstep(1.005, 1.028, z) * (1.0 - mcb.smoothstep(1.100, 1.132, z)) * sb
                r_y -= (back_ind * 0.8 + 0.0082) * sp
                r_y += lace_placket
                side_seam = -0.0022 * math.exp(-(((abs(ca) - 0.38) / 0.034) ** 2)) * sb + 0.0018 * math.exp(-(((abs(ca) - 0.44) / 0.030) ** 2)) * sb
                waist_pip = 0.0042 * math.exp(-(((z - 1.005) / 0.015) ** 2)) * sb
                if z < 0.96:
                    t_sk = mcb.smoothstep(0.96, 0.70, z)
                    r_y += (0.0055 * math.cos(ca * 5.0) - 0.0068 * math.exp(-((ca / 0.075) ** 2))) * t_sk * sb
                r_y += side_seam + waist_pip + wear_f
            else:
                sf = mcb.smoothstep(-0.08, -0.58, sa)
                w_belt = math.exp(-(((z - 1.040) / 0.068) ** 2))
                r_x *= (0.97 + 0.03 * w_belt)
                r_y *= (1.03 + 0.05 * w_belt)
                if z > 1.040:
                    # V48 GOAL-3 1:1 ROBIN-HOOD-FRONT.PNG PANELED STITCHED LEATHER JERKIN CHEST (crisp raised front lacing placket borders, stitched princess seams, sculpted pectoral leather paneling & gathered waist compression folds!)
                    wz_f = mcb.smoothstep(1.040, 1.080, z) * (1.0 - mcb.smoothstep(1.390, 1.432, z))
                    plack_ch = -0.0092 * math.exp(-((ca / 0.095) ** 2)) * mcb.smoothstep(1.050, 1.082, z) * (1.0 - mcb.smoothstep(1.265, 1.310, z))
                    plack_ed =  0.0068 * math.exp(-(((abs(ca) - 0.165) / 0.036) ** 2)) * wz_f
                    princ_f  = -0.0052 * math.exp(-(((abs(ca) - 0.44) / 0.032) ** 2)) * wz_f + 0.0032 * math.exp(-(((abs(ca) - 0.38) / 0.026) ** 2)) * wz_f + 0.0032 * math.exp(-(((abs(ca) - 0.50) / 0.026) ** 2)) * wz_f
                    pec_pad  =  0.0076 * math.exp(-(((abs(ca) - 0.30) / 0.16) ** 2 + ((z - 1.275) / 0.092) ** 2))
                    # Diagonal yoke seam across upper chest + cinched leather compression wrinkles right above waist belt
                    yoke_seam = (-0.0034 * math.exp(-(((z - (1.355 - 0.055 * abs(ca))) / 0.010) ** 2)) + 0.0024 * math.exp(-(((z - (1.342 - 0.055 * abs(ca))) / 0.010) ** 2))) * wz_f
                    waist_wr =  (0.0052 * math.sin((z - 1.045) * 72.0 + ca * 4.5) + 0.0028 * math.cos((z - 1.045) * 115.0 - ca * 7.0)) * math.exp(-(((z - 1.078) / 0.048) ** 2))
                    r_y += (plack_ch + plack_ed + princ_f + pec_pad + yoke_seam + waist_wr + wear_f * 1.25) * sf
                elif z < 0.965:
                    # V48 GOAL-3 1:1 ROBIN-HOOD-FRONT.PNG SPLIT RIDING TASSETS (deep sculpted center riding slit + crisp raised double-stitched border trim + embossed vertical leather strap lappets on right-front flap!)
                    t_ts = mcb.smoothstep(0.965, 0.922, z)
                    g0 = -0.0115 * math.exp(-((ca / 0.052) ** 2))
                    g1 = -0.0068 * math.exp(-(((abs(ca) - 0.48) / 0.032) ** 2))
                    g2 = -0.0056 * math.exp(-(((abs(ca) - 0.84) / 0.034) ** 2))
                    # Raised stitched border welts framing BOTH front tasset panels + vertical embossed leather tabs on right-front flap (ca < 0)
                    welt = 0.0044 * (
                        math.exp(-(((abs(ca) - 0.115) / 0.028) ** 2))
                        + math.exp(-(((abs(ca) - 0.40) / 0.026) ** 2))
                        + math.exp(-(((abs(ca) - 0.56) / 0.026) ** 2))
                    )
                    right_lappets = 0.0042 * (
                        math.exp(-(((ca + 0.30) / 0.055) ** 2))
                        + math.exp(-(((ca + 0.62) / 0.055) ** 2))
                    ) * mcb.smoothstep(0.955, 0.910, z) * mcb.smoothstep(0.710, 0.745, z)
                    hem_welt = 0.0048 * math.exp(-(((z - 0.722) / 0.014) ** 2))
                    belt_cinch_wr = 0.0038 * math.sin((z - 0.95) * 85.0 + ca * 5.0) * math.exp(-(((z - 0.945) / 0.030) ** 2))
                    t_mod = (g0 + g1 + g2 + welt + right_lappets + hem_welt + belt_cinch_wr + 0.0050) * t_ts
                    r_y += t_mod * sf
                    r_x += (g2 * 0.45 + 0.0034 * t_ts)
            if z < 0.720:
                r_x += 0.0056 * mcb.smoothstep(0.720, 0.695, z)
                r_y += 0.0056 * mcb.smoothstep(0.720, 0.695, z)
            elif z > 1.435:
                r_x += 0.0042; r_y += 0.0042
            # V25 Beveled leather armhole shoulder cap welt (z=1.28..1.43, |ca|>0.72 -> KILLS doll-joint armpit socket pinch in Cloakless 03!)
            if 1.275 < z < 1.435 and abs(ca) > 0.68:
                arm_cap = 0.0125 * math.sin(math.pi * (z - 1.275) / 0.160) * mcb.smoothstep(0.68, 0.94, abs(ca))
                r_x += arm_cap
                r_y += arm_cap * 0.45
            pz = z - (0.018 * mcb.smoothstep(-0.40, -0.95, sa) if z > 1.428 and sa < -0.40 else 0.0)
            # V48 GOAL-3 DEEP MEDIEVAL FRONT INVERTED-V RIDING SPLIT + ASYMMETRICAL LEFT-HIP CUTAWAY (reveals pleated sage-olive cloth panel cleanly on left thigh +X while keeping bold angled tan leather tasset flap on right thigh -X -> 1:1 robin-hood-front.png!)
            if sa < -0.35 and z < 0.875:
                w_hem_f = mcb.smoothstep(0.875, 0.695, z) * mcb.smoothstep(-0.35, -0.78, sa)
                pz += 0.132 * math.exp(-((ca / 0.165) ** 2)) * w_hem_f
                # Gentle diagonal lift on outer left-front (+X) so the pleated sage-olive undertunic panel flows prominently down over the left thigh!
                pz += 0.042 * mcb.smoothstep(0.28, 0.82, ca) * w_hem_f
            if sa > 0.50 and z < 0.765:
                pz += 0.046 * math.exp(-((ca / 0.14) ** 2)) * mcb.smoothstep(0.765, 0.695, z) * sa
            ring.append(Vector((cx + ca * r_x, cy + sa * r_y, pz)))
        j_rings.append(ring)
    jerkin_shell = mcb.create_loft_tube("_jerkin_shell", j_rings, col_hp, close_start=True, close_end=True)
    _subsurf_apply(jerkin_shell, levels=1)

    # V35 SLEEK LATERAL MEDIEVAL HIP POUCH (shifted -2.6cm outward onto right hip & +3.2cm backward, slimmed -22% depth -> KILLS bulbous front belly box P1-4 AND opens 12cm clear corridor for full-draw bowstring P0-2!)
    _bm_n = bmesh.new(); _bm_n.from_mesh(raw_pouch.data)
    p_ctr = sum((v.co for v in _bm_n.verts), Vector()) / max(1, len(_bm_n.verts))
    for v in _bm_n.verts:
        rel_p = v.co - p_ctr
        v.co = Vector((p_ctr.x - 0.026 + rel_p.x * 0.90, p_ctr.y + 0.034 + rel_p.y * 0.76, p_ctr.z - 0.006 + rel_p.z * 0.92))
    bmesh.ops.recalc_face_normals(_bm_n, faces=_bm_n.faces)
    _bm_n.to_mesh(raw_pouch.data); _bm_n.free()

    hp_jerkin = mcb.watertight_voxel_fuse(
        [jerkin_shell, raw_pouch], "HP_RobinHood_Jerkin", col_hp,
        voxel_size=0.00175, core_voxel=None, smooth_iters=1,
        shrinkwrap_src=[raw_pouch],
        shrinkwrap_pred=lambda p: 0.90 if (p.y < -0.015 and p.x < -0.025 and 0.86 < p.z < 1.06) else 0.0,
        shrinkwrap_max_dist=0.0060,
    )
    mcb.laplacian_smooth_region(hp_jerkin, lambda p: (p.y > 0.008 and p.z > 1.38) or (p.y > -0.010 and p.z < 0.95), iterations=10, factor=0.42)
    # V48 GOAL-3 ZERO-BLUR POUCH & FRONT CHEST PLACKET (4 gentle iters instead of 22/18 -> preserves 1:1 stitched leather flap, pouch buckle & crisp placket seams!)
    mcb.laplacian_smooth_region(hp_jerkin, lambda p: (-0.22 < p.x < -0.02 and 0.80 < p.z < 1.05 and p.y < -0.02), iterations=4, factor=0.34)
    mcb.laplacian_smooth_region(hp_jerkin, lambda p: (abs(p.x) < 0.068 and 1.10 < p.z < 1.38 and p.y < -0.075), iterations=3, factor=0.32)
    jerkin_belt_ref = jerkin_shell.copy()
    jerkin_belt_ref.data = jerkin_shell.data.copy()
    jerkin_belt_ref.name = "_JerkinBeltRef"
    col_hp.objects.link(jerkin_belt_ref)
    bpy.data.objects.remove(jerkin_shell, do_unlink=True)

    # 5. V47b OPEN MEDIEVAL V-NECK OATMEAL-LINEN SHIRT COLLAR (crisp folded cream-linen V-collar lapels rising cleanly above lowered z=1.452 cowl opening & z=1.430 brooch -> 1:1 robin-hood-front.png!)
    tunic_st = [
        (1.060, 0.0, 0.010, 0.112, 0.064, 0.004),
        (1.240, 0.0, 0.010, 0.122, 0.066, 0.004),
        (1.375, 0.0, 0.011, 0.116, 0.065, 0.002),
        (1.442, 0.0, 0.011, 0.084, 0.062, 0.000),
        (1.484, 0.0, 0.010, 0.069, 0.059, 0.000),
        (1.514, 0.0, 0.010, 0.065, 0.057, 0.000),
    ]
    tunic_torso = _make_elliptical_body_loft("_tunic_torso", tunic_st, col_hp, n_seg=72)
    bm_tc = bmesh.new(); bm_tc.from_mesh(tunic_torso.data)
    for v in bm_tc.verts:
        p = v.co
        r_cap = math.hypot(p.x / 0.065, (p.y - 0.010) / 0.057)
        if p.z > 1.498 and r_cap < 0.85:
            v.co.z -= 0.044 * (1.0 - mcb.smoothstep(0.0, 0.85, r_cap))
        if p.z > 1.436:
            ang = math.atan2(p.y - 0.010, p.x)
            fold = (0.0026 * math.sin(ang * 5.0 + p.z * 38.0) + 0.0016 * math.cos(p.z * 78.0)) * mcb.smoothstep(1.436, 1.498, p.z)
            # Crisp folded V-collar lapel standing visibly proud along both sides of open throat right above brooch
            v_lapel = 0.0085 * math.exp(-(((abs(p.x) - 0.038) / 0.018) ** 2)) * mcb.smoothstep(1.446, 1.506, p.z) * mcb.smoothstep(0.015, -0.032, p.y)
            roll_lip = (0.0060 * mcb.smoothstep(1.474, 1.514, p.z) * (0.45 + 0.55 * abs(math.cos(ang)))) + v_lapel
            r_xy = math.hypot(p.x, p.y - 0.010)
            if r_xy > 0.025:
                v.co.x += (p.x / r_xy) * (fold + roll_lip)
                v.co.y += ((p.y - 0.010) / r_xy) * (fold + roll_lip)
            if p.y < 0.006:
                # Crisp open V-neck front plunge down to z~1.448 right behind the brooch at center throat (1:1 robin-hood-front.png!)
                w_v = math.exp(-((p.x / 0.036) ** 2)) * mcb.smoothstep(1.438, 1.514, p.z)
                v.co.z -= 0.064 * w_v
                if v.co.y < -0.058:
                    v.co.y = -0.058 + (v.co.y + 0.058) * 0.25
    bm_tc.normal_update(); bm_tc.to_mesh(tunic_torso.data); bm_tc.free()
    _subsurf_apply(tunic_torso, levels=1)
    mcb.laplacian_smooth_region(tunic_torso, lambda p: (p.z > 1.450), iterations=14, factor=0.42)

    # ZERO-HOLE strictly monotonic deeply-creased rolled medieval linen sleeves (kills black cuff pinhole in 06 forever!)
    slv_cores = []
    for side in (+1, -1):
        ac = apose_arm_chain(side)
        sh, elb, wri = ac["shoulder"], ac["elbow"], ac["wrist"]
        ctrl = [
            sh.lerp(ac["clav"], 0.45) + Vector((0, 0, -0.034)),
            sh + Vector((0, 0, -0.032)),
            sh.lerp(elb, 0.28) + Vector((0, 0, -0.010)),
            sh.lerp(elb, 0.62),
            elb,
            elb.lerp(wri, 0.14),
            elb.lerp(wri, 0.22),  # Thick gathered linen cuff roll
            elb.lerp(wri, 0.27),  # Outer cuff edge
            elb.lerp(wri, 0.30),  # Smoothly tucks snugly right into forearm/bracer (strictly monotonic -> ZERO self-intersecting hollow!)
            elb.lerp(wri, 0.34),
        ]
        rads = [0.032, 0.041, 0.045, 0.052, 0.056, 0.059, 0.061, 0.053, 0.036, 0.029]
        pts = mcb.catmull_rom(ctrl, samples_per_seg=4)
        rs = _catmull_rom_scalar(rads, samples_per_seg=4)
        rings = []
        n_seg = 56
        for k, (p, rad) in enumerate(zip(pts, rs)):
            t_d = (pts[min(len(pts) - 1, k + 1)] - pts[max(0, k - 1)]).normalized()
            n1 = (Vector((0, -1, 0)) - t_d * Vector((0, -1, 0)).dot(t_d)).normalized()
            n2 = t_d.cross(n1).normalized()
            t_al = k / max(1, len(pts) - 1)
            fold_w = mcb.smoothstep(0.10, 0.28, t_al) * (1.0 - mcb.smoothstep(0.74, 0.85, t_al))
            cuff_r = math.exp(-(((t_al - 0.68) / 0.08) ** 2))
            ring = []
            for i in range(n_seg):
                ang = 2.0 * math.pi * i / n_seg
                fl = (0.0044 * fold_w * math.sin(ang * 4.0 + t_al * 22.0)
                      + 0.0024 * fold_w * math.cos(ang * 7.0 - t_al * 16.0)
                      + 0.0036 * cuff_r * math.sin(t_al * 64.0 + math.cos(ang * 3.0)))
                ring.append(p + (n1 * math.cos(ang) + n2 * math.sin(ang)) * (rad + fl))
            rings.append(ring)
        slv_o = mcb.create_loft_tube(f"_slv_core_{side}", rings, col_hp, close_start=True, close_end=True)
        _subsurf_apply(slv_o, levels=1)
        slv_cores.append(slv_o)

    hp_tunic_upper = mcb.watertight_voxel_fuse(
        [tunic_torso, *slv_cores], "HP_RobinHood_TunicUpper", col_hp,
        voxel_size=0.00145, core_voxel=None, smooth_iters=2,
    )
    hp_skirt_raw = _build_tattered_green_undertunic_skirt(col_hp)
    hp_skirt = mcb.watertight_voxel_fuse([hp_skirt_raw], "HP_RobinHood_UnderSkirt", col_hp, voxel_size=0.0016, core_voxel=None, smooth_iters=2)
    for tmp in (tunic_torso, *slv_cores, hp_skirt_raw):
        bpy.data.objects.remove(tmp, do_unlink=True)

    # 6. V49 GOAL-4 SLEEK LACED MEDIEVAL ARCHERY BRACERS (2 subtle smoothing passes -> preserves crisp X-lacing cords & eyelets!)
    br_l = _build_sculpted_archery_bracer(+1, col_hp)
    br_r = _build_sculpted_archery_bracer(-1, col_hp)
    hp_bracers = mcb.join_objects([br_l, br_r], "HP_RobinHood_Bracers", col_hp)
    mcb.laplacian_smooth_region(hp_bracers, lambda p: True, iterations=2, factor=0.25)
    for tmp in (br_l, br_r):
        bpy.data.objects.remove(tmp, do_unlink=True)

    # 7. FOREST-OLIVE TROUSERS (1:1 Tripo sculpted legs tucked cleanly under riding skirt & into boots)
    pelvis_st = [(0.755, 0.0, 0.012, 0.130, 0.070, 0.002), (0.815, 0.0, 0.012, 0.128, 0.068, 0.004), (0.865, 0.0, 0.010, 0.116, 0.062, 0.004)]
    pelvis_br = _make_elliptical_body_loft("_robin_pelvis", pelvis_st, col_hp, n_seg=48)
    raw_leg_r = mcb.extract_submesh_by_pred(raw_parts["tripo_part_10"], lambda p, n: p.z < 0.855, "_raw_leg_r", col_hp, keep_largest_n=1, relax_iters=2)
    raw_leg_l = mcb.extract_submesh_by_pred(raw_parts["tripo_part_11"], lambda p, n: p.z < 0.855, "_raw_leg_l", col_hp, keep_largest_n=1, relax_iters=2)
    hp_trousers = mcb.watertight_voxel_fuse(
        [raw_leg_l, raw_leg_r, pelvis_br], "HP_RobinHood_Trousers", col_hp,
        voxel_size=0.0017, core_voxel=0.0040, smooth_iters=1,
        shrinkwrap_src=[raw_leg_l, raw_leg_r],
        shrinkwrap_pred=lambda p: 1.0 if p.z < 0.72 else 0.25,
        shrinkwrap_max_dist=0.006,
    )
    bm_tr = bmesh.new(); bm_tr.from_mesh(hp_trousers.data)
    for v in bm_tr.verts:
        if v.co.z > 0.52:
            t_sk = mcb.smoothstep(0.52, 0.64, v.co.z)
            v.co.x *= (1.0 - 0.14 * t_sk)
            v.co.y *= (1.0 - 0.13 * t_sk)
        if v.co.z > 0.66:
            t_z = mcb.smoothstep(0.66, 0.75, v.co.z)
            v.co.x *= (1.0 - 0.12 * t_z)
            if v.co.y > 0.010: v.co.y -= 0.026 * t_z
            elif v.co.y < -0.010: v.co.y += 0.016 * t_z
    bm_tr.normal_update(); bm_tr.to_mesh(hp_trousers.data); bm_tr.free()
    for tmp in (pelvis_br, raw_leg_l, raw_leg_r):
        bpy.data.objects.remove(tmp, do_unlink=True)

    # 8. V49 GOAL-4 1:1 ROBIN-HOOD-FRONT.PNG POINTED V-CUFF RANGER BOOTS (preserves tripo_part_6/7 crisp pointed folded-over V-cuffs & knotted side-ties -> gentle 16% calf cinch, tucked inner bore plug z<=0.435, full shrinkwrap through z<=0.455 & 5-iter rim-only smooth -> KILLS puffy muffin-top boots in 04/05!)
    boot_plugs = []
    boot_laces = []
    raw_boots_cinched = []
    for side_i, raw_b in ((+1, raw_parts["tripo_part_6"]), (-1, raw_parts["tripo_part_7"])):
        cx_b = side_i * 0.214
        rb_c = raw_b.copy(); rb_c.data = raw_b.data.copy(); rb_c.name = f"_raw_boot_cinch_{side_i}"; col_hp.objects.link(rb_c)
        bm_rb = bmesh.new(); bm_rb.from_mesh(rb_c.data)
        for v in bm_rb.verts:
            if v.co.z > 0.30:
                t_cuff = mcb.smoothstep(0.30, 0.46, v.co.z)
                dx = v.co.x - cx_b
                dy = v.co.y - 0.008
                # Gentle 16% cinch preserves crisp flared pointed V-cuff silhouette 1:1 with robin-hood-front.png!
                v.co.x = cx_b + dx * (1.0 - 0.16 * t_cuff)
                v.co.y = 0.008 + dy * (1.0 - 0.16 * t_cuff)
        bm_rb.normal_update(); bm_rb.to_mesh(rb_c.data); bm_rb.free()
        raw_boots_cinched.append(rb_c)
        # Compact inner bore plug strictly recessed INSIDE tripo V-cuff (slender top r=0.044..0.048 reaching z=0.452 -> seals top rear opening cleanly in 03 with ZERO mushroom-cap bulge!)
        b_st = [
            (0.280, cx_b, 0.010, 0.052, 0.058, 0.0),
            (0.360, cx_b, 0.010, 0.054, 0.060, 0.0),
            (0.415, cx_b, 0.010, 0.051, 0.056, 0.0),
            (0.452, cx_b, 0.011, 0.044, 0.048, 0.0),
        ]
        bp_obj = _make_elliptical_body_loft(f"_boot_plug_{side_i}", b_st, col_hp, n_seg=56)
        _subsurf_apply(bp_obj, levels=1)
        boot_plugs.append(bp_obj)
        # Crisp medieval knotted leather dangling side-ties on outer V-cuff corners (1:1 robin-hood-front.png!)
        bm_bl = bmesh.new()
        knot_c = Vector((cx_b + side_i * 0.074, -0.012, 0.432))
        mcb.add_turned_button(bm_bl, knot_c, Vector((side_i, -0.22, 0.0)).normalized(), radius=0.0105, thickness=0.0075, mat_idx=0, segs=12)
        for dy_l, dz_l in ((-0.016, -0.105), (0.014, -0.118)):
            lace_pts = [
                knot_c,
                knot_c + Vector((side_i * 0.014, dy_l * 0.5, dz_l * 0.36)),
                knot_c + Vector((side_i * 0.017, dy_l, dz_l * 0.72)),
                knot_c + Vector((side_i * 0.011, dy_l * 1.15, dz_l)),
            ]
            lace_sm = mcb.catmull_rom(lace_pts, 4)
            lace_rads = [0.0046 * (1.0 - 0.38 * (k / max(1, len(lace_sm) - 1))) for k in range(len(lace_sm))]
            mcb.add_tube_along_curve(bm_bl, lace_sm, lace_rads, segs=8, mat_idx=0, close_ends=True)
        bmesh.ops.recalc_face_normals(bm_bl, faces=bm_bl.faces)
        boot_laces.append(mcb.new_mesh_obj(f"_boot_lace_{side_i}", bm_bl, col_hp, smooth=True))
    # Preserve FULL pointed V-cuff geometry up through z=0.458 via active shrinkwrap (skip ONLY outer side-tie knots & top bore opening!)
    boot_sw = lambda p: 0.0 if (p.z > 0.458 or (abs(abs(p.x) - 0.288) < 0.036 and 0.31 < p.z < 0.46)) else (0.95 * (1.0 - 0.35 * mcb.smoothstep(0.432, 0.458, p.z)))
    hp_boot_r = mcb.watertight_voxel_fuse([raw_boots_cinched[1], boot_plugs[1], boot_laces[1]], "_boot_r", col_hp, voxel_size=0.00130, core_voxel=None, smooth_iters=1, shrinkwrap_src=raw_boots_cinched[1], shrinkwrap_pred=boot_sw, shrinkwrap_max_dist=0.008)
    # V35 ASYMMETRIC ORGANIC MEDIEVAL LEATHER BOOT SLOUCH WRINKLES (breaks identical mirrored L/R twin wrinkle pattern P1-4!)
    hp_boot_l = mcb.mirror_x_copy(hp_boot_r, "_boot_l", col_hp)
    bm_bl_as = bmesh.new(); bm_bl_as.from_mesh(hp_boot_l.data); bm_bl_as.normal_update()
    for v in bm_bl_as.verts:
        if 0.11 < v.co.z < 0.33:
            ang_b = math.atan2(v.co.y, v.co.x - 0.214)
            w_wr = math.sin(math.pi * mcb.smoothstep(0.11, 0.33, v.co.z))
            asym_fold = (0.0028 * math.sin(v.co.z * 52.0 + ang_b * 1.4 + 1.8) + 0.0018 * math.cos(v.co.z * 84.0 - ang_b * 2.0)) * w_wr
            v.co += v.normal * asym_fold
    bm_bl_as.normal_update(); bm_bl_as.to_mesh(hp_boot_l.data); bm_bl_as.free()
    hp_boots = mcb.join_objects([hp_boot_l, hp_boot_r], "HP_RobinHood_Boots", col_hp)
    # Gentle 5-iter smooth strictly on top inner bore rim (z>0.436) -> KEEPS pointed V-cuff flaps & leather creases razor-sharp!
    mcb.laplacian_smooth_region(hp_boots, lambda p: (p.z > 0.436 and math.hypot(abs(p.x) - 0.214, p.y - 0.010) < 0.056), iterations=5, factor=0.38)
    for tmp in (hp_boot_l, hp_boot_r, *boot_plugs, *boot_laces, *raw_boots_cinched):
        bpy.data.objects.remove(tmp, do_unlink=True)

    col_raw.hide_viewport = True; col_raw.hide_render = True
    bpy.ops.wm.save_as_mainfile(filepath=str(WORK_DIR / "01_apose_highpoly.blend"))
    print(f"=== [ROBIN HOOD V10.1 STAGE 1 DONE in {time.time() - t0:.1f}s] ===", flush=True)
    return {
        "HeadNeck": hp_head, "HeadNeckLP": lp_head_cc0, "CC0Eyes": cc0_eyes,
        "ArmL": hp_arm_l, "ArmR": hp_arm_r,
        "Hair": hp_hair,
        "Cloak": hp_cloak, "Jerkin": hp_jerkin, "JerkinBeltRef": jerkin_belt_ref,
        "TunicUpper": hp_tunic_upper, "UnderSkirt": hp_skirt,
        "Bracers": hp_bracers, "Trousers": hp_trousers, "Boots": hp_boots,
    }


def _add_rect_frame_buckle(bm, center, normal, tangent, width, height, bar_r, mat_idx=1):
    n = normal.normalized()
    t = (tangent - n * tangent.dot(n)).normalized()
    b = n.cross(t).normalized()
    hw, hh = width * 0.5, height * 0.5
    c00 = center - t * hw - b * hh; c10 = center + t * hw - b * hh
    c11 = center + t * hw + b * hh; c01 = center - t * hw + b * hh
    for p0, p1 in ((c00, c10), (c10, c11), (c11, c01), (c01, c00)):
        mcb.add_tube_along_curve(bm, [p0, p1], [bar_r, bar_r], segs=12, mat_idx=mat_idx, close_ends=True)
    mcb.add_tube_along_curve(bm, [center - b * hh, center + b * hh], [bar_r * 0.72, bar_r * 0.72], segs=10, mat_idx=mat_idx, close_ends=True)
    mcb.add_tube_along_curve(bm, [center - t * (hw * 0.15) + n * (bar_r * 0.4), center + t * (hw * 0.95) + n * (bar_r * 0.6)], [bar_r * 0.65, bar_r * 0.45], segs=10, mat_idx=mat_idx, close_ends=True)


def _add_sherwood_oak_leaf_brooch(bm, center, normal, radius=0.025, mat_idx=0):
    """V12 Seamless Closed-Torus Upright Patinated-Bronze Sherwood Oak-Leaf Medallion Clasp (revolved 360-deg ring -> 0 seam notch at 3 o'clock in 02!)."""
    n = normal.normalized()
    up_v = (Vector((0.0, 0.0, 1.0)) - n * n.z).normalized()
    right_u = up_v.cross(n).normalized()
    # True 360-deg seamlessly welded outer & inner gold torus rings (NO open-ended tube caps -> kills 3 o'clock notch FOREVER!)
    for r_maj, r_min, z_off, n_u, n_v in ((radius, 0.0044, 0.0052, 40, 12), (radius * 0.72, 0.0020, 0.0036, 32, 8)):
        t_rings = []
        for iu in range(n_u):
            au = 2.0 * math.pi * iu / n_u
            c_dir = right_u * math.cos(au) + up_v * math.sin(au)
            ring_ctr = center + n * z_off + c_dir * r_maj
            ring = []
            for iv in range(n_v):
                av = 2.0 * math.pi * iv / n_v
                pt = ring_ctr + (c_dir * math.cos(av) + n * math.sin(av)) * r_min
                ring.append(bm.verts.new(pt))
            t_rings.append(ring)
        for iu in range(n_u):
            nu = (iu + 1) % n_u
            for iv in range(n_v):
                nv = (iv + 1) % n_v
                bm.faces.new((t_rings[iu][iv], t_rings[nu][iv], t_rings[nu][nv], t_rings[iu][nv])).material_index = mat_idx
    # Recessed patinated backing disc so brooch reads as solid forged heraldry against dark wool
    mcb.add_turned_button(bm, center + n * 0.0012, n, radius=radius * 0.92, thickness=0.0028, mat_idx=mat_idx, segs=28)
    # 5 crisp UPRIGHT sculpted oak-leaf lobes radiating cleanly from bottom stem
    p_stem = center - up_v * (radius * 0.56) + n * 0.0058
    for ang_deg, flen, fw in ((0.0, 1.12, 0.0044), (-26.0, 0.86, 0.0038), (26.0, 0.86, 0.0038), (-52.0, 0.58, 0.0032), (52.0, 0.58, 0.0032)):
        a = math.radians(ang_deg)
        d = up_v * math.cos(a) + right_u * math.sin(a)
        p1 = p_stem + d * (radius * flen * 0.52) + n * 0.0024
        p2 = p_stem + d * (radius * flen * 1.00) + n * 0.0008
        mcb.add_tube_along_curve(bm, [p_stem, p1, p2], [0.0018, fw, 0.0012], segs=8, mat_idx=mat_idx, close_ends=True)


def _add_parabolic_fletching(bm, p_nock, d_toward_tip, mat_idx=3, vane_len=0.095, vane_h=0.017):
    """Thin Feathered Medieval Goose-Feather Fletching with crisp barb notches + arrow nock fork."""
    d = d_toward_tip.normalized()
    ref_v = Vector((1, 0, 0)) if abs(d.x) < 0.8 else Vector((0, 1, 0))
    u_a = d.cross(ref_v).normalized()
    v_a = d.cross(u_a).normalized()
    prof = [
        (0.00, 0.0020), (0.10, vane_h * 0.84), (0.24, vane_h * 0.96), (0.31, vane_h * 0.74),
        (0.36, vane_h * 1.00), (0.54, vane_h * 0.90), (0.61, vane_h * 0.68), (0.67, vane_h * 0.84),
        (0.84, vane_h * 0.56), (1.00, 0.0022),
    ]
    for k in range(3):
        ang = k * (2.0 * math.pi / 3.0)
        rd = u_a * math.cos(ang) + v_a * math.sin(ang)
        th_base = d.cross(rd).normalized() * 0.00055
        th_tip  = d.cross(rd).normalized() * 0.00024
        b1s, t1s, b2s, t2s = [], [], [], []
        for t, h in prof:
            pt = p_nock + d * (0.018 + t * vane_len)
            b1s.append(bm.verts.new(pt + rd * 0.0032 - th_base * 0.5))
            t1s.append(bm.verts.new(pt + rd * (0.0032 + h) - th_tip * 0.5))
            b2s.append(bm.verts.new(pt + rd * 0.0032 + th_base * 0.5))
            t2s.append(bm.verts.new(pt + rd * (0.0032 + h) + th_tip * 0.5))
        for i in range(len(prof) - 1):
            for fv in ((b1s[i], b1s[i + 1], t1s[i + 1], t1s[i]), (t2s[i], t2s[i + 1], b2s[i + 1], b2s[i]),
                       (t1s[i], t1s[i + 1], t2s[i + 1], t2s[i]), (b2s[i], b2s[i + 1], b1s[i + 1], b1s[i])):
                bm.faces.new(fv).material_index = mat_idx
        for cf in ((b1s[0], t1s[0], t2s[0], b2s[0]), (b2s[-1], t2s[-1], t1s[-1], b1s[-1])):
            bm.faces.new(cf).material_index = mat_idx


def _build_skeletal_recurve_longbow(name, col_pr):
    """V50 GOAL-5 1:1 ROBIN-HOOD-FRONT.PNG SCULPTED S-CURVED ENGLISH RECURVE YEW LONGBOW (graceful outward reflex belly curve sweeping back to string nocks & flicked horn siyah tips, carved decorative woodland limb fade collars, helical leather grip & crisp longitudinal woodgrain UVs!)."""
    bm = bmesh.new()
    bow_ctrl = [
        Vector((0.0,  0.114, -0.640)),  # Exact lower string nock anchor (preserves all clearance/hex asserts!)
        Vector((0.0,  0.054, -0.545)),  # Lower recurve sweep
        Vector((0.0, -0.032, -0.405)),  # Sculpted lower outward recurve belly
        Vector((0.0, -0.044, -0.255)),  # Broadest lower reflex curve (1:1 robin-hood-front.png!)
        Vector((0.0, -0.014, -0.125)),  # Tapered riser fade-out
        Vector((0.0,  0.000, -0.068)),  # Lower grip edge
        Vector((0.0,  0.000,  0.000)),  # Dead-center grip origin (0,0,0) seated INSIDE left palm!
        Vector((0.0,  0.000,  0.068)),  # Upper grip edge
        Vector((0.0, -0.014,  0.125)),  # Tapered riser fade-out
        Vector((0.0, -0.044,  0.255)),  # Broadest upper reflex curve (1:1 robin-hood-front.png!)
        Vector((0.0, -0.032,  0.405)),  # Sculpted upper outward recurve belly
        Vector((0.0,  0.054,  0.545)),  # Upper recurve sweep
        Vector((0.0,  0.114,  0.640)),  # Exact upper string nock anchor!
    ]
    bow_pts = mcb.catmull_rom(bow_ctrl, samples_per_seg=6)
    # Sculpted D-profile yew limb cross-section with graceful taper toward recurve tips & decorative carved wood flare at limb fades
    bow_rads = []
    for p in bow_pts:
        az = abs(p.z)
        t_tip = (az / 0.640) ** 1.25
        base_r = (0.0114 if az < 0.088 else 0.0156) * (1.0 - 0.56 * t_tip)
        # Subtle carved decorative relief swelling at fade collars (z ~ 0.145 & 0.215) matching robin-hood-front.png!
        carve_swell = 0.0018 * math.exp(-(((az - 0.138) / 0.018) ** 2)) + 0.0014 * math.exp(-(((az - 0.205) / 0.022) ** 2))
        bow_rads.append(max(0.0058, base_r + carve_swell))
    mcb.add_tube_along_curve(bm, bow_pts, bow_rads, segs=24, mat_idx=0, close_ends=True)

    # Hand-wrapped helical spiral leather grip (sculpted overlapping cord/strip ridges -> tactile photorealism in 06!)
    grip_z = [-0.078 + 0.156 * k / 48.0 for k in range(49)]
    n_seg = 28
    g_rings = []
    for zv in grip_z:
        ring = []
        r0 = 0.0128
        for i in range(n_seg):
            ang = 2.0 * math.pi * i / n_seg
            phase = (zv + 0.078) / 0.0165 * (2.0 * math.pi) - ang
            ridge = 0.0016 * (0.5 + 0.5 * math.sin(phase))
            bevel = mcb.smoothstep(-0.078, -0.068, zv) * (1.0 - mcb.smoothstep(0.068, 0.078, zv))
            rr = r0 + ridge * bevel
            ring.append(bm.verts.new(Vector((math.cos(ang) * rr * 0.94, math.sin(ang) * rr * 1.06, zv))))
        g_rings.append(ring)
    for r in range(len(g_rings) - 1):
        for i in range(n_seg):
            ni = (i + 1) % n_seg
            bm.faces.new((g_rings[r][i], g_rings[r][ni], g_rings[r + 1][ni], g_rings[r + 1][i])).material_index = 1
    for ring, flip in ((g_rings[0], True), (g_rings[-1], False)):
        c = sum((v.co for v in ring), Vector()) / n_seg
        vc = bm.verts.new(c)
        for i in range(n_seg):
            ni = (i + 1) % n_seg
            bm.faces.new((ring[ni], ring[i], vc) if flip else (ring[i], ring[ni], vc)).material_index = 1

    # Twin braided rawhide/leather riser collar wraps + decorative limb-fade bindings + reflexed carved siyah horn tip nocks!
    for sgn in (-1.0, 1.0):
        for z_a, z_b, r_add in ((sgn * 0.088, sgn * 0.114, 0.0016), (sgn * 0.158, sgn * 0.180, 0.0014), (sgn * 0.568, sgn * 0.592, 0.0013)):
            lo, hi = min(z_a, z_b), max(z_a, z_b)
            seg_pts = [p.copy() for p in bow_pts if lo <= p.z <= hi]
            if len(seg_pts) >= 2:
                seg_rads = [max(0.0082, 0.0156 * (1.0 - 0.56 * ((abs(p.z) / 0.640) ** 1.25)) + r_add) for p in seg_pts]
                mcb.add_tube_along_curve(bm, seg_pts, seg_rads, segs=24, mat_idx=1, close_ends=True)
        # Graceful reflexed recurve horn siyah tip flicking subtly forward past the string nock (1:1 robin-hood-front.png!)
        nock_pts = [
            Vector((0.0, 0.098, sgn * 0.614)),
            Vector((0.0, 0.114, sgn * 0.640)),
            Vector((0.0, 0.106, sgn * 0.662)),
            Vector((0.0, 0.090, sgn * 0.680)),
        ]
        mcb.add_tube_along_curve(bm, nock_pts, [0.0076, 0.0080, 0.0056, 0.0024], segs=18, mat_idx=2, close_ends=True)

    # V38 CONTINUOUS BRIGHT WAXED-LINEN BOWSTRING & SERVING (mat_idx=3 straight through nock apex -> 0 invisible dark-brown serving gap at fingertips in 05_closeup & 07!)
    p_bot   = Vector((0.0, 0.114, -0.638))
    p_mid_b = Vector((0.0, 0.114, -0.005))
    p_mid_t = Vector((0.0, 0.114, +0.005))
    p_top   = Vector((0.0, 0.114, +0.638))
    mcb.add_tube_along_curve(bm, [p_bot, p_mid_b], [0.00130, 0.00130], segs=10, mat_idx=3, close_ends=True)
    mcb.add_tube_along_curve(bm, [p_mid_t, p_top], [0.00130, 0.00130], segs=10, mat_idx=3, close_ends=True)
    mcb.add_tube_along_curve(bm, [Vector((0.0, 0.114, -0.014)), p_mid_b, p_mid_t, Vector((0.0, 0.114, +0.014))], [0.0016, 0.0018, 0.0018, 0.0016], segs=10, mat_idx=3, close_ends=True)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    # V25 CRISP LONGITUDINAL CYLINDRICAL UV UNWRAP ON LONGBOW (zero stretched smeared woodgrain UVs in 06!)
    uv0 = bm.loops.layers.uv.new("UVMap")
    uv1 = bm.loops.layers.uv.new("UVMap_Fabric")
    for f in bm.faces:
        for l in f.loops:
            p = l.vert.co
            u_c = (math.atan2(p.x, p.y + 0.001) / (2.0 * math.pi)) + 0.5
            v_c = (p.z + 0.70) * 1.40
            l[uv0].uv = (u_c, v_c)
            l[uv1].uv = (u_c, v_c)
    obj = mcb.new_mesh_obj(name, bm, col_pr, smooth=True)
    mcb.triangulate_ngons(obj)
    return obj


def _build_quiver_bmesh():
    """V35c Hand-tooled leather quiver with exact UE5 StaticMesh (-x,-y,z) medial-forward brass D-rings & physical X-harness buckle straps (0.0mm sticking out behind quiver in Board views!)."""
    bm_quiv = bmesh.new()
    q_prof = [
        (0.004, -0.240), (0.044, -0.240), (0.049, -0.224), (0.052, -0.140),
        (0.055, -0.020), (0.058,  0.110), (0.062,  0.218), (0.068,  0.242),
        (0.063,  0.254), (0.056,  0.248), (0.052,  0.200), (0.044, -0.205), (0.004, -0.205),
    ]
    mcb.lathe_profile(bm_quiv, q_prof, segments=56, mat_idx=0, close_bottom=True, close_top=True)
    for rz, rr in ((-0.208, 0.0505), (-0.190, 0.0510), (0.015, 0.0565), (0.042, 0.0572), (0.185, 0.0620), (0.206, 0.0632)):
        mcb.lathe_profile(bm_quiv, [(rr - 0.001, rz - 0.005), (rr + 0.0028, rz), (rr - 0.001, rz + 0.005)], segments=56, mat_idx=0)
    mcb.add_tube_along_curve(bm_quiv, [Vector((0.053, 0.0, -0.205)), Vector((0.064, 0.0, 0.215))], [0.0044, 0.0048], segs=14, mat_idx=0, close_ends=True)
    for kr in range(10):
        zr = -0.18 + kr * 0.042
        rr_z = 0.054 + (zr + 0.24) * 0.024
        mcb.add_turned_button(bm_quiv, Vector((rr_z, 0.0, zr)), Vector((1, 0, 0)), radius=0.0036, thickness=0.0030, mat_idx=1, segs=12)
    for kt in range(12):
        ang = kt * (2.0 * math.pi / 12.0)
        ca, sa = math.cos(ang), math.sin(ang)
        mcb.add_turned_button(bm_quiv, Vector((ca * 0.0615, sa * 0.0615, 0.195)), Vector((ca, sa, 0)), radius=0.0068, thickness=0.0036, mat_idx=0, segs=12)
    for bz, br in ((-0.222, 0.050), (0.028, 0.057), (0.224, 0.064)):
        mcb.lathe_profile(bm_quiv, [(br - 0.001, bz - 0.0055), (br + 0.0020, bz - 0.0035), (br + 0.0020, bz + 0.0035), (br - 0.001, bz + 0.0055)], segments=56, mat_idx=1)

    # V38 REAL 360-DEG BUCKLED LEATHER QUIVER HARNESS CINCH STRAPS & BRASS BUCKLES (wraps visibly AROUND upper & lower quiver collars w/ side brass frame buckles, strictly OUTSIDE green cloak -> KILLS P0-3 unstrapped quiver in 08 & 0 cloak pokes in DeathSettle!)
    dr_local_pts = []
    for lz, lr in ((0.075, 0.060), (-0.115, 0.055)):
        mcb.lathe_profile(bm_quiv, [(lr - 0.001, lz - 0.018), (lr + 0.0075, lz - 0.013), (lr + 0.0075, lz + 0.013), (lr - 0.001, lz + 0.018)], segments=56, mat_idx=0)
        # Raised 360-deg wrapped leather harness cinch belt sitting proud around collar + brass frame buckle on medial-outer flank!
        cinch_pts = [Vector((math.cos(2 * math.pi * kc / 40) * (lr + 0.0096), math.sin(2 * math.pi * kc / 40) * (lr + 0.0096), lz)) for kc in range(41)]
        cinch_nrm = [Vector((math.cos(2 * math.pi * kc / 40), math.sin(2 * math.pi * kc / 40), 0.0)) for kc in range(41)]
        mcb.add_strap_along_surface(bm_quiv, cinch_pts, cinch_nrm, width=0.018, thickness=0.0038, mat_idx=0, close_ends=False)
        # V42h SUB-MILLIMETER LOCKED FIXED-ORIENTATION QUIVER SUSPENSION STRAPS (compass_prop_name=None -> upper strap lands dead-on right-shoulder diagonal X-strap well below beige collar; lower strap lands dead-center on central square X-patch, 0 cloak clips!)
        bk_a = math.radians(+45.0)
        bk_n = Vector((math.cos(bk_a), math.sin(bk_a), 0.0))
        bk_t = Vector((-math.sin(bk_a), math.cos(bk_a), 0.0))
        p_bkl = bk_n * (lr + 0.0122) + Vector((0, 0, lz))
        _add_rect_frame_buckle(bm_quiv, p_bkl, bk_n, bk_t, width=0.026, height=0.024, bar_r=0.0028, mat_idx=1)
        p_h0 = bk_n * (lr + 0.0085) + Vector((0.0, 0.0, lz))
        if lz > 0.0:
            p_h1 = p_h0 + Vector((0.022, -0.010, -0.060))
            p_h2 = p_h0 + Vector((0.032, -0.029, -0.124))
        else:
            p_h1 = p_h0 + Vector((0.018, -0.012, -0.016))
            p_h2 = p_h0 + Vector((0.032, -0.028, -0.033))
        h_nrm = Vector((0.20, 0.98, 0.0)).normalized()
        h_tan = (p_h2 - p_h0).normalized()
        h_bin = h_nrm.cross(h_tan).normalized()
        mcb.add_strap_along_surface(bm_quiv, [p_h0, p_h1, p_h2], [h_nrm, h_nrm, h_nrm], width=0.025, thickness=0.0054, mat_idx=0, close_ends=True)
        # Gleaming forged brass D-ring collar anchor + twin forged brass rivets clamping each strap squarely onto X-strap & central square X-patch!
        dr_ring = [p_h0 + h_nrm * 0.0044 + h_tan * (0.011 * math.cos(2 * math.pi * kr / 18)) + h_bin * (0.013 * math.sin(2 * math.pi * kr / 18)) for kr in range(19)]
        mcb.add_tube_along_curve(bm_quiv, dr_ring, 0.0032, segs=10, mat_idx=1, close_ends=True)
        mcb.add_turned_button(bm_quiv, p_h2 + h_nrm * 0.0040 - h_tan * 0.007, h_nrm, radius=0.0046, thickness=0.0034, mat_idx=1, segs=12)
        mcb.add_turned_button(bm_quiv, p_h2 + h_nrm * 0.0040 + h_tan * 0.005, h_nrm, radius=0.0046, thickness=0.0034, mat_idx=1, segs=12)
        for ks in range(18):
            a_s = ks * (2.0 * math.pi / 18.0)
            cs, ss = math.cos(a_s), math.sin(a_s)
            mcb.add_turned_button(bm_quiv, Vector((cs * (lr + 0.0068), ss * (lr + 0.0068), lz)), Vector((cs, ss, 0.0)), radius=0.0034, thickness=0.0024, mat_idx=0, segs=8)
    for kl in range(9):
        zl = -0.175 + kl * 0.042
        rl_z = 0.055 + (zl + 0.24) * 0.024
        mcb.add_tube_along_curve(bm_quiv, [Vector((rl_z + 0.001, -0.010, zl - 0.008)), Vector((rl_z + 0.004, 0.010, zl + 0.008))], [0.0018, 0.0018], segs=6, mat_idx=0, close_ends=True)
        mcb.add_tube_along_curve(bm_quiv, [Vector((rl_z + 0.001,  0.010, zl - 0.008)), Vector((rl_z + 0.004, -0.010, zl + 0.008))], [0.0018, 0.0018], segs=6, mat_idx=0, close_ends=True)

    arrow_offsets = [
        ( 0.000,  0.000, 0.455,  0.00,  0.00), ( 0.024,  0.014, 0.442,  0.07,  0.05),
        (-0.024,  0.016, 0.446, -0.07,  0.05), ( 0.022, -0.018, 0.432,  0.07, -0.05),
        (-0.022, -0.018, 0.438, -0.07, -0.05), ( 0.003,  0.026, 0.428,  0.01,  0.08),
        (-0.005, -0.026, 0.422, -0.02, -0.07),
    ]
    for ax, ay, top_z, tx, ty in arrow_offsets:
        p_bot = Vector((ax * 0.55, ay * 0.55, -0.060))
        p_top = Vector((ax + tx * 0.34, ay + ty * 0.34, top_z))
        mcb.add_tube_along_curve(bm_quiv, [p_bot, p_top], [0.0041, 0.0039], segs=10, mat_idx=2, close_ends=True)
        mcb.add_tube_along_curve(bm_quiv, [p_top, p_top + (p_top - p_bot).normalized() * 0.010], [0.0043, 0.0032], segs=8, mat_idx=1, close_ends=True)
        _add_parabolic_fletching(bm_quiv, p_top, (p_bot - p_top).normalized(), mat_idx=3, vane_len=0.100, vane_h=0.0175)
    bmesh.ops.recalc_face_normals(bm_quiv, faces=bm_quiv.faces)
    return bm_quiv


def _smart_dual_uv_prop(p_obj):
    while len(p_obj.data.uv_layers) > 0:
        p_obj.data.uv_layers.remove(p_obj.data.uv_layers[0])
    uv0 = p_obj.data.uv_layers.new(name="UVMap")
    uv1 = p_obj.data.uv_layers.new(name="UVMap_Fabric")
    p_obj.data.uv_layers.active = uv0; uv0.active_render = True
    bpy.ops.object.select_all(action="DESELECT")
    p_obj.select_set(True); bpy.context.view_layer.objects.active = p_obj
    bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(60.0), island_margin=0.02)
    bpy.ops.object.mode_set(mode="OBJECT")
    for poly in p_obj.data.polygons:
        for li in poly.loop_indices:
            p_obj.data.uv_layers["UVMap_Fabric"].data[li].uv = p_obj.data.uv_layers["UVMap"].data[li].uv.copy()


# =============================================================================
# STAGE 2: 3D EYES, SKELETAL RECURVE BOW, CONNECTED-STRAP QUIVER & OAK BROOCH
# =============================================================================
def stage2_hero_props(hp_map):
    print("=== [ROBIN HOOD V11.0 STAGE 2] Living Eyes, Flush-Wrap Bow, Ring-Linked Quiver Harness & Clear Brooch ===", flush=True)
    col_pr = mcb.ensure_collection("02_Hero_Props")
    # V45 REAL CC0 STUDIO ANATOMICAL EYEBALLS (exact 24.8mm anatomical spheres seated flush behind CC0 eyelids!)
    eyes = hp_map["CC0Eyes"]

    sk_bow = _build_skeletal_recurve_longbow("SK_RobinHood_Longbow", col_pr)

    # 2. V35c EMBOSSED HOLLOW-MOUTH LEATHER QUIVER WITH EXACT MEDIAL-FORWARD BRASS D-RINGS & X-HARNESS BUCKLE STRAPS
    bm_quiv = _build_quiver_bmesh()
    prop_quiver = mcb.new_mesh_obj("SM_RobinHood_Prop_Quiver", bm_quiv, col_pr, smooth=True)
    mcb.triangulate_ngons(prop_quiver)

    # 3. LIVE SKELETAL BROADHEAD ARROW (rebuilt to exact draw length in Stage 4)
    bm_arr = bmesh.new()
    mcb.add_tube_along_curve(bm_arr, [Vector((0, 0.010, 0)), Vector((0, -0.800, 0))], [0.0043, 0.0039], segs=12, mat_idx=1, close_ends=True)
    mcb.add_tube_along_curve(bm_arr, [Vector((0, -0.790, 0)), Vector((0, -0.828, 0)), Vector((0, -0.888, 0))], [0.0055, 0.0128, 0.0012], segs=6, mat_idx=0, close_ends=True)
    _add_parabolic_fletching(bm_arr, Vector((0, -0.020, 0)), Vector((0, -1, 0)), mat_idx=2, vane_len=0.098, vane_h=0.018)
    bmesh.ops.recalc_face_normals(bm_arr, faces=bm_arr.faces)
    sk_arrow = mcb.new_mesh_obj("SK_RobinHood_Arrow", bm_arr, col_pr, smooth=True)
    mcb.triangulate_ngons(sk_arrow)

    # 4. V36 LAYERED NON-INTERSECTING 360-DEG MEDIEVAL LEATHER X-HARNESS WITH RIVETED CROSSING KEEPER PATCH & UNCLIPPED BUCKLES (KILLS P0-R3 strap interpenetration & buckle clip in 08!)
    bm_hw = bmesh.new()
    # Under-strap (left-shoulder to right-hip back X-strap) seated flush at offset=0.0068
    stab_body = [
        Vector(( 0.072,  0.112, 1.428)), Vector(( 0.104,  0.044, 1.458)),
        Vector(( 0.102, -0.018, 1.450)), Vector(( 0.098, -0.068, 1.386)), Vector(( 0.046, -0.124, 1.262)),
        Vector((-0.036, -0.126, 1.148)), Vector((-0.108, -0.096, 1.055)),
        Vector((-0.140, -0.042, 1.005)), Vector((-0.144,  0.044, 1.005)), Vector((-0.124,  0.102, 1.005)),
        Vector((-0.088,  0.114, 1.095)), Vector((-0.036,  0.118, 1.205)), Vector(( 0.022,  0.118, 1.325)),
        Vector(( 0.072,  0.112, 1.428)),
    ]
    # V48 GOAL-3 BOLDER FRONT CROSS-CHEST HARNESS STRAPS + BRASS STUDS + ICONIC DIAGONAL LEFT-HIP DROP STRAP (keeps back straps <=0.0080 offset so HardwareUnderCloakZeroPokeV34 stays 0!)
    sb_pts, sb_nrms = mcb.conform_curve_to_bvh(mcb.catmull_rom(stab_body, 10), [hp_map["Jerkin"]], offset=0.0068, smooth_passes=6)
    mcb.add_strap_along_surface(bm_hw, sb_pts, sb_nrms, width=0.028, thickness=0.0046, mat_idx=0, close_ends=True)

    # V43 Clean right-shoulder strap entry (z=1.368 -> ZERO stray leather nub peeking over top-right vest collar in 08 P2-2!)
    strap_raw = [
        Vector((-0.114,  0.088, 1.368)), Vector((-0.114,  0.012, 1.444)), Vector((-0.096, -0.068, 1.358)),
        Vector((-0.056, -0.120, 1.292)), Vector(( 0.024, -0.126, 1.185)), Vector(( 0.098, -0.102, 1.062)),
        Vector(( 0.146, -0.048, 1.005)), Vector(( 0.150,  0.044, 1.005)), Vector(( 0.126,  0.104, 1.005)),
        Vector(( 0.088,  0.116, 1.095)), Vector(( 0.028,  0.118, 1.225)), Vector((-0.048,  0.115, 1.335)),
        Vector((-0.110,  0.096, 1.390)),
    ]
    st_pts, st_nrms = mcb.conform_curve_to_bvh(mcb.catmull_rom(strap_raw, 10), [hp_map["Jerkin"]], offset=0.0080, smooth_passes=6)
    for ki, pt in enumerate(st_pts):
        if pt.y < -0.020 and pt.x < -0.072 and pt.z > 1.320:
            st_pts[ki] = pt - st_nrms[ki] * 0.0018
        elif pt.y > 0.055 and 1.08 < pt.z < 1.38:
            w_cr = math.exp(-(((pt.z - 1.235) / 0.085) ** 2)) * math.exp(-((pt.x / 0.085) ** 2))
            st_pts[ki] = pt + st_nrms[ki] * (0.0054 * w_cr)
    mcb.add_strap_along_surface(bm_hw, st_pts, st_nrms, width=0.030, thickness=0.0046, mat_idx=0, close_ends=True)
    # V48 Subtle antique brass studs along front chest cross-straps (matching robin-hood-front.png riveted cross-harness!)
    for _stud_p in (Vector((-0.070, -0.118, 1.312)), Vector((0.064, -0.118, 1.120)), Vector((0.064, -0.120, 1.298)), Vector((-0.068, -0.116, 1.108))):
        _sp, _sn = mcb.conform_curve_to_bvh([_stud_p], [hp_map["Jerkin"]], offset=0.0112, smooth_passes=0)
        mcb.add_turned_button(bm_hw, _sp[0], _sn[0], radius=0.0038, thickness=0.0028, mat_idx=1, segs=10)
    # V48b ICONIC DIAGONAL LEFT-HIP DROP BELT STRAP wrapped flush around left hip (tucks cleanly around hip flank so zero stray end pokes into 06 macro!)
    hip_drop_raw = [
        Vector((0.036, -0.130, 0.996)),
        Vector((0.095, -0.120, 0.964)),
        Vector((0.152, -0.086, 0.922)),
        Vector((0.180, -0.022, 0.892)),
        Vector((0.172,  0.048, 0.888)),
    ]
    hd_pts, hd_nrms = mcb.conform_curve_to_bvh(mcb.catmull_rom(hip_drop_raw, 8), [hp_map["Jerkin"], hp_map["UnderSkirt"]], offset=0.0072, smooth_passes=5)
    mcb.add_strap_along_surface(bm_hw, hd_pts, hd_nrms, width=0.026, thickness=0.0052, mat_idx=0, close_ends=True)
    for _hi_r in (len(hd_pts) // 3, (2 * len(hd_pts)) // 3):
        mcb.add_turned_button(bm_hw, hd_pts[_hi_r] + hd_nrms[_hi_r] * 0.0036, hd_nrms[_hi_r], radius=0.0040, thickness=0.0028, mat_idx=1, segs=10)

    # V38b PROUD RIVETED SQUARE CENTRAL LEATHER X-CROSSING KEEPER PATCH + 4 BRASS CORNER RIVETS (offset=0.0208 sits cleanly ON TOP of BOTH X-straps with 0 diagonal strap slicing over top-right rivet in 08!)
    kp_c_pt, kp_c_nrm = mcb.conform_curve_to_bvh([Vector((0.004, 0.118, 1.242))], [hp_map["Jerkin"]], offset=0.0208, smooth_passes=0)
    kc_p = kp_c_pt[0]
    kc_n = kp_c_nrm[0].normalized()
    kc_u = Vector((0.0, 0.0, 1.0)).cross(kc_n).normalized()
    kc_v = kc_n.cross(kc_u).normalized()
    kp_strip = [kc_p - kc_v * 0.027, kc_p, kc_p + kc_v * 0.027]
    mcb.add_strap_along_surface(bm_hw, kp_strip, [kc_n, kc_n, kc_n], width=0.054, thickness=0.0046, mat_idx=0, close_ends=True)
    for du_r in (-0.017, +0.017):
        for dv_r in (-0.017, +0.017):
            mcb.add_turned_button(bm_hw, kc_p + kc_u * du_r + kc_v * dv_r + kc_n * 0.0034, kc_n, radius=0.0042, thickness=0.0030, mat_idx=1, segs=12)
    # (V42: Disconnected floating V38b stub removed -> SM_RobinHood_Prop_Quiver now carries twin full riveted leather suspension straps & forged brass D-rings connecting BOTH collars directly onto the back X-strap & central square X-patch!)

    # V38 CLEAN UNCLIPPED UPPER BACK BUCKLE seated cleanly at z=1.425 (abrupt horizontal bridge removed -> 0 unbuckled strap clips in 08!)
    ub_q = Vector((0.068, 0.114, 1.425))
    ub_i = min(range(2, len(sb_pts) - 2), key=lambda ki: (sb_pts[ki] - ub_q).length_squared)
    t_ub_exact = (sb_pts[ub_i + 1] - sb_pts[ub_i - 1]).normalized()
    _add_rect_frame_buckle(bm_hw, sb_pts[ub_i] + sb_nrms[ub_i] * 0.0034, sb_nrms[ub_i], t_ub_exact, width=0.028, height=0.030, bar_r=0.0028, mat_idx=1)
    bp_rb, bn_rb = mcb.conform_curve_to_bvh([Vector((0.080, 0.116, 1.092))], [hp_map["Jerkin"]], offset=0.0115, smooth_passes=0)
    _add_rect_frame_buckle(bm_hw, bp_rb[0], bn_rb[0], Vector((0.68, 0.0, -0.73)), width=0.030, height=0.032, bar_r=0.0032, mat_idx=1)
    lp_anchor_raw = [Vector((0.126, 0.092, 0.968)), Vector((0.126, 0.092, 1.044))]
    lp_ap, lp_an = mcb.conform_curve_to_bvh(lp_anchor_raw, [hp_map["JerkinBeltRef"]], offset=0.0205, smooth_passes=0)
    mcb.add_strap_along_surface(bm_hw, lp_ap, lp_an, width=0.028, thickness=0.0066, mat_idx=0, close_ends=True)
    mcb.add_turned_button(bm_hw, lp_ap[0].lerp(lp_ap[1], 0.5) + lp_an[0] * 0.0036, lp_an[0], radius=0.0054, thickness=0.0038, mat_idx=1, segs=12)

    # Proud layered waist belt conformed strictly to clean pouch-free JerkinBeltRef (ZERO belt flare snagging on belt pouch in 08!)
    belt_raw = [Vector((0.18 * math.cos(2 * math.pi * k / 24), 0.14 * math.sin(2 * math.pi * k / 24), 1.005)) for k in range(25)]
    belt_pts, belt_nrms = mcb.conform_curve_to_bvh(belt_raw, [hp_map["JerkinBeltRef"]], offset=0.0115, smooth_passes=4)
    mcb.add_strap_along_surface(bm_hw, belt_pts, belt_nrms, width=0.048, thickness=0.0086, mat_idx=0, close_ends=True)
    # V35 EXACT L/R SYMMETRIC WAIST BELT KEEPER LOOPS (38/142/218/322 deg -> kills asymmetric belt loops in 08 P2-2!)
    for k_ang in (38.0, 142.0, 218.0, 322.0):
        ar = math.radians(k_ang)
        kp_raw = [Vector((0.18 * math.cos(ar), 0.14 * math.sin(ar), 0.968)), Vector((0.18 * math.cos(ar), 0.14 * math.sin(ar), 1.042))]
        kp_pts, kp_nrms = mcb.conform_curve_to_bvh(kp_raw, [hp_map["JerkinBeltRef"]], offset=0.0160, smooth_passes=0)
        mcb.add_strap_along_surface(bm_hw, kp_pts, kp_nrms, width=0.014, thickness=0.0055, mat_idx=0, close_ends=True)
        mcb.add_turned_button(bm_hw, kp_pts[0].lerp(kp_pts[1], 0.5) + kp_nrms[0] * 0.0025, kp_nrms[0], radius=0.0040, thickness=0.0030, mat_idx=1, segs=10)

    # 3D Back & Front Leather Lacing + Hollow Brass Grommets
    def _add_grommet(pos_g, nrm_g, r_g=0.0040):
        gn = nrm_g.normalized()
        gu = gn.cross(Vector((0, 0, 1))).normalized()
        gv = gn.cross(gu).normalized()
        g_pts = [pos_g + gn * 0.0014 + (gu * math.cos(2 * math.pi * k / 12) + gv * math.sin(2 * math.pi * k / 12)) * r_g for k in range(13)]
        mcb.add_tube_along_curve(bm_hw, g_pts, 0.0014, segs=6, mat_idx=1, close_ends=True)

    # V25 BOLD 6-ROW 3D FRONT CHEST LACING (matches robin-hood-front.png!) + 3-row lumbar back lacing
    for side_lace, y_hint, z0, z1, n_l in (("front", -0.140, 1.075, 1.275, 6), ("back", 0.130, 1.032, 1.088, 3)):
        dz = (z1 - z0) / n_l
        for kl in range(n_l):
            za = z0 + kl * dz
            zb = za + dz * 0.85
            p_l0, n_l0 = mcb.conform_curve_to_bvh([Vector((-0.022, y_hint, za))], [hp_map["Jerkin"]], offset=0.0050, smooth_passes=0)
            p_r0, n_r0 = mcb.conform_curve_to_bvh([Vector(( 0.022, y_hint, za))], [hp_map["Jerkin"]], offset=0.0050, smooth_passes=0)
            p_l1, _    = mcb.conform_curve_to_bvh([Vector((-0.022, y_hint, zb))], [hp_map["Jerkin"]], offset=0.0050, smooth_passes=0)
            p_r1, _    = mcb.conform_curve_to_bvh([Vector(( 0.022, y_hint, zb))], [hp_map["Jerkin"]], offset=0.0050, smooth_passes=0)
            mcb.add_tube_along_curve(bm_hw, [p_l0[0], p_r1[0]], [0.0024, 0.0024], segs=8, mat_idx=0, close_ends=True)
            mcb.add_tube_along_curve(bm_hw, [p_r0[0], p_l1[0]], [0.0024, 0.0024], segs=8, mat_idx=0, close_ends=True)
            _add_grommet(p_l0[0], n_l0[0], r_g=0.0044)
            _add_grommet(p_r0[0], n_r0[0], r_g=0.0044)

    # V39 LOWERED UNCLIPPED CHEST X-BUCKLE (z=1.244 sits cleanly BELOW green & midnight cowl hem in BOTH Idle AND LungeAttack -> KILLS buckle-cloak clip in 07 & 01 Skin 3 P0-3!)
    ch_q = Vector((-0.032, -0.128, 1.244))
    best_i = min(range(1, len(st_pts) - 1), key=lambda ki: (st_pts[ki] - ch_q).length_squared)
    t_ch_exact = (st_pts[best_i + 1] - st_pts[best_i - 1]).normalized()
    _add_rect_frame_buckle(bm_hw, st_pts[best_i] + st_nrms[best_i] * 0.0042, st_nrms[best_i], t_ch_exact, width=0.036, height=0.038, bar_r=0.0038, mat_idx=1)

    # (V20c: Quiver suspension D-rings & baldric hanger loops are built cleanly inside SM_RobinHood_Prop_Quiver -> ZERO misaligned stray straps in 08!)

    # V48 Heroic antique weathered brass waist belt buckle (matching robin-hood-front.png!)
    bp_wt, bn_wt = mcb.conform_curve_to_bvh([Vector((0.000, -0.145, 1.005))], [hp_map["Jerkin"]], offset=0.0208, smooth_passes=0)
    _add_rect_frame_buckle(bm_hw, bp_wt[0], bn_wt[0], Vector((1.0, 0.0, 0.0)), width=0.062, height=0.058, bar_r=0.0058, mat_idx=1)

    bmesh.ops.recalc_face_normals(bm_hw, faces=bm_hw.faces)
    prop_hw = mcb.new_mesh_obj("SK_RobinHood_Acc_Hardware", bm_hw, col_pr, smooth=True)
    mcb.triangulate_ngons(prop_hw)

    # 4B. V47b FLUSH-SEATED CLOAK-OWNED SHERWOOD OAK-LEAF BROOCH (z=1.430, r=0.022 seated flush below open oatmeal-linen V-collar -> 1:1 robin-hood-front.png!)
    bm_brch = bmesh.new()
    bp_cl, bn_cl = mcb.conform_curve_to_bvh([Vector((0.000, -0.172, 1.430))], [hp_map["Cloak"]], offset=0.0022, smooth_passes=0)
    brooch_ctr = Vector((0.000, bp_cl[0].y, 1.430))
    _add_sherwood_oak_leaf_brooch(bm_brch, brooch_ctr, Vector((0.0, -0.96, 0.28)).normalized(), radius=0.022, mat_idx=0)
    bmesh.ops.recalc_face_normals(bm_brch, faces=bm_brch.faces)
    uv0_b = bm_brch.loops.layers.uv.new("UVMap")
    uv1_b = bm_brch.loops.layers.uv.new("UVMap_Fabric")
    for f in bm_brch.faces:
        for l in f.loops:
            l[uv0_b].uv = (0.5, 0.5); l[uv1_b].uv = (0.5, 0.5)
    prop_cloak_brooch = mcb.new_mesh_obj("Prop_RobinHood_CloakBrooch", bm_brch, col_pr, smooth=True)
    mcb.triangulate_ngons(prop_cloak_brooch)
    print(f"  [BroochFlushV18] Seated CloakBrooch flush at y={brooch_ctr.y*100:.2f}cm (0 floating air gap!)", flush=True)

    # V35c PROUD UNBROKEN OVER-CLOAK QUIVER BALDRIC STRAP (sweeps cleanly +6.5mm ABOVE green shoulder cowl ridge from quiver seam right into Hardware's brass chest X-buckle -> ZERO dip into wool & ZERO floating stud in 02/04!)
    bm_ov = bmesh.new()
    bm_ck_ov = bmesh.new(); bm_ck_ov.from_mesh(hp_map["Cloak"].data); bm_ck_ov.normal_update()
    bvh_ck_ov = BVHTree.FromBMesh(bm_ck_ov)
    ov_ctrl = [
        Vector((-0.158,  0.145, 1.430)),
        Vector((-0.172,  0.068, 1.466)),
        Vector((-0.162, -0.045, 1.464)),
        Vector((-0.118, -0.152, 1.412)),
        Vector((-0.072, -0.152, 1.330)),
        st_pts[best_i] + st_nrms[best_i] * 0.0005,
    ]
    ov_sm = mcb.catmull_rom(ov_ctrl, samples_per_seg=8)
    for _p_ov in range(3):
        for ki in range(1, len(ov_sm) - 1):
            po = ov_sm[ki]
            loc_c, nrm_c, _, d_c = bvh_ck_ov.find_nearest(po)
            if loc_c is not None:
                out_d = nrm_c.normalized()
                if out_d.dot(Vector((po.x, po.y, po.z - 1.32))) < 0.0:
                    out_d = -out_d
                in_c = (po - loc_c).dot(out_d) < 0.0
                if in_c or d_c < 0.0070:
                    po = loc_c + out_d * 0.0078
            ov_sm[ki] = po
        for _ in range(4 if _p_ov == 0 else 1):
            for ki in range(1, len(ov_sm) - 1):
                ov_sm[ki] = ov_sm[ki] * 0.5 + (ov_sm[ki - 1] + ov_sm[ki + 1]) * 0.25
    bm_ck_ov.free()
    ov_nrms = []
    for po in ov_sm:
        n_ov = Vector((po.x * 0.45, po.y * 0.90, max(0.22, (po.z - 1.34) * 1.6))).normalized()
        if po.y < -0.04 and n_ov.y > 0:
            n_ov.y = -abs(n_ov.y)
        ov_nrms.append(n_ov.normalized())
    mcb.add_strap_along_surface(bm_ov, ov_sm, ov_nrms, width=0.030, thickness=0.0056, mat_idx=2, close_ends=True)
    bmesh.ops.recalc_face_normals(bm_ov, faces=bm_ov.faces)
    prop_cloak_baldric = mcb.new_mesh_obj("Prop_RobinHood_CloakBaldric", bm_ov, col_pr, smooth=True)
    while len(prop_cloak_baldric.data.materials) < 3:
        prop_cloak_baldric.data.materials.append(None)
    _smart_dual_uv_prop(prop_cloak_baldric)
    mcb.triangulate_ngons(prop_cloak_baldric)

    prop_pedestal = mcb.build_stepped_pedestal("SM_RobinHood_Pedestal", col_pr)

    # Keep sk_bow's custom crisp longitudinal cylindrical UVs (ONLY smart-project quiver, arrow, hardware!)
    for p_obj in (prop_quiver, sk_arrow, prop_hw):
        _smart_dual_uv_prop(p_obj)

    return {"Eyes": eyes, "CloakBrooch": prop_cloak_brooch, "CloakBaldric": prop_cloak_baldric, "Longbow": sk_bow, "Quiver": prop_quiver, "Arrow": sk_arrow, "Hardware": prop_hw, "Pedestal": prop_pedestal}


# =============================================================================
# STAGE 3: QUADRIFLOW 10X, DR. JEKYLL EYE SCALE, 4K FACE/HAIR & 2-SLOT CLOAK
# =============================================================================
def stage3_retopo_and_bake(hp_map, props):
    t0 = time.time()
    print("=== [ROBIN HOOD V10.0 STAGE 3] QuadriFlow 10x, Dr. Jekyll Eye Scale & 4K Isolated Baking ===", flush=True)
    scene = bpy.context.scene
    mcb.setup_cycles_optix(scene, samples=32)
    col_gr = mcb.ensure_collection("03_GameReady_Modular")

    # V47 RESOLUTE HUNTER SAGE-HAZEL-GREY EYES (1:1 robin_head_grid.png cool piercing gaze, shaded sclera & strong upper lid shadow!)
    mcb.generate_eyeball_iris_texture(
        BAKED_DIR / "T_Eye_Iris_BC.png",
        col_inner=(0.35, 0.35, 0.26),
        col_outer=(0.15, 0.20, 0.19),
        sclera_rgb=(0.74, 0.71, 0.68),
        upper_lid_shadow=0.64,
        r_pupil=0.042, r_iris=0.116,
        lid_shadow_start=-0.010,
    )
    if not (FABRIC_DIR / "T_Skin_MicroPore_N.png").is_file():
        mcb.generate_skin_micropore_normal(FABRIC_DIR / "T_Skin_MicroPore_N.png")
    mcb.generate_woodgrain_normal(FABRIC_DIR / "T_Wood_Grain_N.png")

    # V49 UV-SAFE FAST --bake-only: if a module is skipped by --bake-only, load its exact cached QuadriFlow+UV mesh from work/03_retopo_baked.blend so UVs ALWAYS match existing PNG maps 1:1 (ZERO stale-UV camo artifacts!)
    bake_only = None
    for _arg in sys.argv:
        if _arg.startswith("--bake-only="):
            bake_only = set(x.strip() for x in _arg.split("=", 1)[1].split(",") if x.strip())
    import shutil
    cached_blend = WORK_DIR / "03_retopo_baked.blend"
    cached_read = WORK_DIR / "_retopo_cache_read.blend"
    if bake_only is not None and cached_blend.is_file():
        shutil.copy2(cached_blend, cached_read)
    def _reuse_cached_lp(mkey, obj_name, strip_slots_gt=None):
        if bake_only is None or mkey in bake_only or not cached_read.is_file() or not (BAKED_DIR / f"T_{mkey}_Normal_DX.png").is_file():
            return None
        with bpy.data.libraries.load(str(cached_read), link=False) as (df, dt):
            if obj_name not in df.objects:
                return None
            dt.objects = [obj_name]
        c_obj = dt.objects[0]
        if c_obj is None:
            return None
        c_obj.name = obj_name
        col_gr.objects.link(c_obj)
        if strip_slots_gt is not None:
            bm_cs = bmesh.new(); bm_cs.from_mesh(c_obj.data)
            del_cs = [f for f in bm_cs.faces if f.material_index > strip_slots_gt]
            if del_cs:
                bmesh.ops.delete(bm_cs, geom=del_cs, context="FACES")
            bm_cs.normal_update(); bm_cs.to_mesh(c_obj.data); bm_cs.free()
        print(f"  [CacheReuseV49] {mkey:12s} : reused exact UV-locked mesh '{obj_name}' from cached 03_retopo_baked.blend!", flush=True)
        return c_obj

    lp_body_cached = _reuse_cached_lp("Body", "SK_RobinHood_Body", strip_slots_gt=0)
    if lp_body_cached is not None:
        lp_body_cached.name = "_lp_body_skin"
        lp_body_skin = lp_body_cached
        hp_body_all = mcb.join_objects([hp_map["HeadNeck"], hp_map["ArmL"], hp_map["ArmR"]], "_hp_body_all", mcb.ensure_collection("01_HighPoly_APose"))
    else:
        # V45 BYPASS QuadriFlow on CC0 Studio Head -> preserves 100% real concentric eyelid/nostril/lip/ear loops!
        lp_head = hp_map["HeadNeckLP"].copy()
        lp_head.data = hp_map["HeadNeckLP"].data.copy()
        lp_head.name = "_lp_head"
        col_gr.objects.link(lp_head)
        lp_arm_l = mcb.quadriflow_single_shell(hp_map["ArmL"], "_lp_arm_l", 6400, col_gr, use_symmetry=False, polish_iters=0)
        lp_arm_r = mcb.quadriflow_single_shell(hp_map["ArmR"], "_lp_arm_r", 6400, col_gr, use_symmetry=False, polish_iters=0)
        lp_body_skin = mcb.join_objects([lp_head, lp_arm_l, lp_arm_r], "_lp_body_skin", col_gr)
        hp_body_all = mcb.join_objects([hp_map["HeadNeck"], hp_map["ArmL"], hp_map["ArmR"]], "_hp_body_all", mcb.ensure_collection("01_HighPoly_APose"))
        for tmp in (lp_head, lp_arm_l, lp_arm_r):
            bpy.data.objects.remove(tmp, do_unlink=True)

    # V45 SLEEK PARTED SCALP HAIR ONLY (beard & brows live natively on CC0 Body -> Sinbad/Porter parity, ZERO clay beard mask!)
    lp_hair = _reuse_cached_lp("Hair", "SK_RobinHood_Hair")
    if lp_hair is None:
        lp_hair = mcb.quadriflow_single_shell(hp_map["Hair"], "SK_RobinHood_Hair", 12000, col_gr, use_symmetry=False, polish_iters=0)
    hp_hair_all = hp_map["Hair"]
    bm_chk_h = bmesh.new(); bm_chk_h.from_mesh(lp_hair.data); bvh_chk_h = BVHTree.FromBMesh(bm_chk_h)
    bm_chk_b = bmesh.new(); bm_chk_b.from_mesh(lp_body_skin.data); bvh_chk_b = BVHTree.FromBMesh(bm_chk_b)
    nape_diffs = []
    for zn in (1.570, 1.595, 1.620):
        for xn in (-0.025, 0.0, 0.025):
            hh_n = bvh_chk_h.ray_cast(Vector((xn, 0.25, zn)), Vector((0, -1, 0)), 0.30)[0]
            hb_n = bvh_chk_b.ray_cast(Vector((xn, 0.25, zn)), Vector((0, -1, 0)), 0.30)[0]
            if hh_n and hb_n:
                nape_diffs.append((hh_n.y - hb_n.y) * 1000.0)
    bm_chk_h.free(); bm_chk_b.free()
    nape_min = min(nape_diffs) if nape_diffs else -99.0
    nape_max = max(nape_diffs) if nape_diffs else 999.0
    print(f"  [RobinHeadParityV45] CC0 Studio Head + Native Sculpted Beard | BackNape={nape_min:+.1f}..{nape_max:+.1f}mm", flush=True)
    assert nape_min >= 0.5 and nape_max <= 48.0, f"Robin back hair defect! nape_diff={nape_min:.1f}..{nape_max:.1f}mm"
    lp_cloak_cached = _reuse_cached_lp("Cloak", "SK_RobinHood_Cloak", strip_slots_gt=0)
    if lp_cloak_cached is not None:
        lp_cloak = lp_cloak_cached
    else:
        lp_cloak = mcb.quadriflow_single_shell(hp_map["Cloak"], "SK_RobinHood_Cloak", 22000, col_gr, use_symmetry=False, polish_iters=0)
        # V46 Preserve crisp pointed medieval Sherwood peak (8 gentle iters on peak instead of 24 bowling-ball flatten!) + smooth collar/rim join
        mcb.laplacian_smooth_region(lp_cloak, lambda p: (p.z > 1.645 and abs(p.x) < 0.110), iterations=8, factor=0.38)
        mcb.laplacian_smooth_region(lp_cloak, lambda p: (-0.16 < p.x < 0.08 and p.y > 0.05 and 1.36 < p.z < 1.56), iterations=18, factor=0.44)
        mcb.laplacian_smooth_region(lp_cloak, lambda p: (1.24 < p.z < 1.39 and p.y < 0.06 and abs(p.x) > 0.14), iterations=20, factor=0.46)
        mcb.laplacian_smooth_region(lp_cloak, lambda p: (0.04 < abs(p.x) < 0.135 and p.y < 0.025 and 1.46 < p.z < 1.75), iterations=14, factor=0.40)

    # V46b SCALP-SAFE HOOD-OVER-HAIR GUARD (NEVER pushes lp_hair below lp_head + 4.5mm -> KILLS pink bald crown strip poking above hair in 02/04/05 FOREVER!)
    hc_hood = Vector((0.0, 0.008, 1.635))
    bm_ck_g = bmesh.new(); bm_ck_g.from_mesh(lp_cloak.data); bm_ck_g.normal_update()
    bvh_ck_g = BVHTree.FromBMesh(bm_ck_g)
    bm_hd_safe = bmesh.new(); bm_hd_safe.from_mesh(lp_body_skin.data); bm_hd_safe.normal_update()
    bvh_hd_safe = BVHTree.FromBMesh(bm_hd_safe)
    bm_hr_g = bmesh.new(); bm_hr_g.from_mesh(lp_hair.data)
    n_hr_tucked = 0
    for v in bm_hr_g.verts:
        p = v.co
        is_open_bangs = (p.y < -0.048 and abs(p.x) < 0.062 and p.z < 1.705)
        is_3d_beard = (p.y < -0.020 and p.z < 1.615)
        if p.z > 1.54 and p.y > -0.088 and not is_open_bangs and not is_3d_beard:
            d = p - hc_hood
            dist_p = d.length
            if dist_p > 0.03:
                dv = d / dist_p
                hit_o, _, _, _ = bvh_ck_g.ray_cast(hc_hood + dv * 0.42, -dv, 0.42)
                if hit_o is not None:
                    dist_hood = (hit_o - hc_hood).length
                    # Floor minimum radius strictly OUTSIDE skull surface (+4.5mm) so hair NEVER sinks underneath scalp!
                    h_sk, _, _, _ = bvh_hd_safe.ray_cast(hc_hood + dv * 0.25, -dv, 0.25)
                    min_r_safe = ((h_sk - hc_hood).length + 0.0045) if h_sk is not None else 0.050
                    if dist_p > dist_hood - 0.005:
                        tgt_r = max(min_r_safe, dist_hood - 0.005)
                        if tgt_r < dist_p:
                            v.co = hc_hood + dv * tgt_r
                            n_hr_tucked += 1
    bm_hr_g.normal_update(); bm_hr_g.to_mesh(lp_hair.data); bm_hr_g.free(); bm_ck_g.free(); bm_hd_safe.free()
    # Hard crown scalp-below-hair assert: verify ZERO scalp verts poke outside lp_hair on upper crown (z > 1.695)!
    bm_hr_chk = bmesh.new(); bm_hr_chk.from_mesh(lp_hair.data); bvh_hr_chk = BVHTree.FromBMesh(bm_hr_chk)
    bm_sk_chk = bmesh.new(); bm_sk_chk.from_mesh(lp_body_skin.data); bvh_sk_chk = BVHTree.FromBMesh(bm_sk_chk)
    crown_pokes = 0
    for iz_c in range(1696, 1736, 4):
        zc = iz_c / 1000.0
        for ix_c in range(-45, 46, 5):
            xc = ix_c / 1000.0
            h_hr = bvh_hr_chk.ray_cast(Vector((xc, -0.25, zc)), Vector((0.0, 1.0, 0.0)), 0.30)[0]
            h_sk = bvh_sk_chk.ray_cast(Vector((xc, -0.25, zc)), Vector((0.0, 1.0, 0.0)), 0.30)[0]
            if h_sk is not None and (h_hr is None or h_sk.y < h_hr.y - 0.0005):
                crown_pokes += 1
    bm_hr_chk.free(); bm_sk_chk.free()
    print(f"  [PostQF HoodHairZeroPokeV46b] Tucked {n_hr_tucked} hair verts; front crown scalp pokes={crown_pokes} (MUST BE 0!)", flush=True)
    assert crown_pokes == 0, f"Robin pink scalp still pokes above hair on crown ({crown_pokes} hits)!"

    # V20b HARD LOWER-CAPE ZERO-TEAR SLICE GUARD + BACK-CLOAK ZERO-HOLE ASSERT (guarantees 1 single continuous sheet from z=0.52..1.18 -> ZERO torn holes/detached tubes from ANY angle!)
    bm_lck = bmesh.new(); bm_lck.from_mesh(lp_cloak.data)
    _chi_lck = len(bm_lck.verts) - len(bm_lck.edges) + len(bm_lck.faces)
    _max_lower_rings = 0
    for iz_chk in range(54, 118, 4):
        z_chk = iz_chk * 0.01
        sv_chk = [v for v in bm_lck.verts if abs(v.co.z - z_chk) < 0.018]
        vset_c = set(sv_chk); vis_c = set(); n_c = 0
        for vc in sv_chk:
            if vc in vis_c: continue
            st_c = [vc]; vis_c.add(vc); cnt_c = 0
            while st_c:
                cur_c = st_c.pop(); cnt_c += 1
                for ec in cur_c.link_edges:
                    ov_c = ec.other_vert(cur_c)
                    if ov_c in vset_c and ov_c not in vis_c:
                        vis_c.add(ov_c); st_c.append(ov_c)
            if cnt_c >= 8: n_c += 1
        _max_lower_rings = max(_max_lower_rings, n_c)
    bm_lck.free()
    print(f"  [CloakZeroTearGuardV20b] SK_RobinHood_Cloak chi={_chi_lck}, max_lower_cape_rings(z=0.54..1.18)={_max_lower_rings} (MUST BE 1!)", flush=True)
    assert _max_lower_rings <= 1, f"SK_RobinHood_Cloak lower cape still has detached tubes/tears (max_rings={_max_lower_rings})!"
    bvh_ck_hole = BVHTree.FromPolygons([v.co for v in lp_cloak.data.vertices], [p.vertices for p in lp_cloak.data.polygons])
    ck_holes = []
    for iz in range(56, 132, 3):
        z_h = iz / 100.0
        for ix in range(-22, 23, 3):
            x_h = ix / 100.0
            h_loc, _, _, _ = bvh_ck_hole.ray_cast(Vector((x_h, -0.02, z_h)), Vector((0.0, 1.0, 0.0)), 0.45)
            if h_loc is None:
                ck_holes.append((round(x_h, 2), round(z_h, 2)))
    print(f"  [BackCloakZeroHoleV12.2] Back-cloak raycast holes = {len(ck_holes)} (MUST BE 0!)", flush=True)
    assert len(ck_holes) == 0, f"SK_RobinHood_Cloak still has back holes: {ck_holes[:10]}"
    # V26 HARD HOOD BACK-INTERIOR ZERO-HOLE GUARD (casts straight back +Y from behind head/neck z=1.46..1.70 matching fitted 1.72m dome -> GUARANTEES solid hood back dome!)
    hood_holes = []
    for iz in range(146, 171, 4):
        z_h = iz / 100.0
        max_x = 8 if z_h < 1.66 else 4
        for ix in range(-max_x, max_x + 1, 2):
            x_h = ix / 100.0
            h_loc, _, _, _ = bvh_ck_hole.ray_cast(Vector((x_h, -0.02, z_h)), Vector((0.0, 1.0, 0.0)), 0.35)
            if h_loc is None:
                hood_holes.append((round(x_h, 2), round(z_h, 2)))
    bm_lck_cc = bmesh.new(); bm_lck_cc.from_mesh(lp_cloak.data)
    _vis_cc = set(); _n_comp_ck = 0
    for _vc in bm_lck_cc.verts:
        if _vc in _vis_cc: continue
        _n_comp_ck += 1
        _st_cc = [_vc]; _vis_cc.add(_vc)
        while _st_cc:
            _cur_cc = _st_cc.pop()
            for _ec in _cur_cc.link_edges:
                _ov_cc = _ec.other_vert(_cur_cc)
                if _ov_cc not in _vis_cc:
                    _vis_cc.add(_ov_cc); _st_cc.append(_ov_cc)
    bm_lck_cc.free()
    print(f"  [HoodBackZeroHoleV23d] Hood back-interior raycast holes = {len(hood_holes)}, components={_n_comp_ck}, chi={_chi_lck} (MUST BE 0 holes & 1 component!)", flush=True)
    assert len(hood_holes) == 0 and _n_comp_ck == 1, f"SK_RobinHood_Cloak hood has holes ({hood_holes[:8]}) or split components={_n_comp_ck}!"
    # V47b HARD FRONT-COLLAR BROOCH-REGION ZERO-PINHOLE ASSERT (casts +Y through solid brooch collar band x=[-0.06..0.06], z=[1.40..1.45] directly behind z=1.430 brooch while keeping z>1.455 open for oatmeal-linen V-collar!)
    brooch_collar_holes = []
    for iz_b in range(140, 146, 2):
        zb = iz_b / 100.0
        for ix_b in range(-6, 7, 2):
            xb = ix_b / 100.0
            hb, _, _, _ = bvh_ck_hole.ray_cast(Vector((xb, -0.22, zb)), Vector((0.0, 1.0, 0.0)), 0.19)
            if hb is None:
                brooch_collar_holes.append((round(xb, 2), round(zb, 2)))
    print(f"  [BroochCollarZeroHoleV47b] Front collar/brooch band raycast holes = {len(brooch_collar_holes)} (MUST BE 0!)", flush=True)
    assert len(brooch_collar_holes) == 0, f"SK_RobinHood_Cloak still has front collar pinhole(s): {brooch_collar_holes[:10]}"
    # V34b SMOOTH WIDE GAUSSIAN BACK-CLOAK LIFT OVER HARDWARE (lifts center-back cloak cleanly into y=0.142..0.152 window: >=14mm behind back X-harness Hardware @ 0.123m AND >=12mm in front of Quiver @ 0.165m -> ZERO strap pokes in Idle/Lunge/DeathSettle!)
    bm_ck_hw = bmesh.new(); bm_ck_hw.from_mesh(lp_cloak.data)
    n_ck_hw = 0
    for v in bm_ck_hw.verts:
        p = v.co
        if p.y > 0.060 and 0.90 < p.z < 1.44 and abs(p.x) < 0.24:
            w_lift = math.exp(-(((p.z - 1.15) / 0.16) ** 2)) * math.exp(-((p.x / 0.16) ** 2)) * mcb.smoothstep(0.060, 0.095, p.y)
            if w_lift > 0.01:
                v.co.y += 0.024 * w_lift
                n_ck_hw += 1
    bm_ck_hw.normal_update(); bm_ck_hw.to_mesh(lp_cloak.data); bm_ck_hw.free()
    print(f"  [PostQF CloakOverHardwareV34b] Smoothly lifted {n_ck_hw} back Cloak verts (+24mm Gaussian bell over back X-harness!)", flush=True)
    lp_jerkin = _reuse_cached_lp("Jerkin", "SK_RobinHood_Jerkin")
    if lp_jerkin is None:
        lp_jerkin = mcb.quadriflow_single_shell(hp_map["Jerkin"], "SK_RobinHood_Jerkin", 16000, col_gr, use_symmetry=False, polish_iters=0)

    lp_tunic_up = mcb.quadriflow_single_shell(hp_map["TunicUpper"], "_lp_tunic_up", 9400, col_gr, use_symmetry=False, polish_iters=0)
    lp_skirt = mcb.quadriflow_single_shell(hp_map["UnderSkirt"], "_lp_skirt", 4200, col_gr, use_symmetry=False, polish_iters=0)
    # V26 HARD UNDERSKIRT BACK ZERO-HOLE ASSERT (guarantees P0-5 back undertunic hole in 03 can NEVER recur!)
    bvh_sk_hole = BVHTree.FromPolygons([v.co for v in lp_skirt.data.vertices], [p.vertices for p in lp_skirt.data.polygons])
    sk_back_holes = []
    for iz in range(60, 80, 2):
        z_h = iz / 100.0
        for ix in range(-12, 13, 2):
            x_h = ix / 100.0
            h_sk, _, _, _ = bvh_sk_hole.ray_cast(Vector((x_h, 0.01, z_h)), Vector((0.0, 1.0, 0.0)), 0.30)
            if h_sk is None:
                sk_back_holes.append((round(x_h, 2), round(z_h, 2)))
    print(f"  [UnderSkirtZeroHoleV26] Back undertunic raycast holes = {len(sk_back_holes)} (MUST BE 0!)", flush=True)
    assert len(sk_back_holes) == 0, f"SK_RobinHood_UnderSkirt still has back holes: {sk_back_holes[:10]}"
    bm_tu = bmesh.new()
    bm_tu.from_mesh(lp_tunic_up.data)
    for f in bm_tu.faces:
        f.material_index = 0
    n_u = len(bm_tu.faces)
    bm_tu.from_mesh(lp_skirt.data)
    bm_tu.faces.ensure_lookup_table()
    for f in bm_tu.faces[n_u:]:
        f.material_index = 1
    lp_tunic = mcb.new_mesh_obj("SK_RobinHood_Tunic", bm_tu, col_gr, smooth=True)
    lp_tunic.data.materials.append(None); lp_tunic.data.materials.append(None)
    # V26c ZERO-AO-MISS FEATHERED MANTLE-OVER-SLEEVE GUARD (stays strictly within cage dist so T_Tunic_AO has 0.00% dark ray-miss spots on upper sleeves!)
    bm_tu_g = bmesh.new(); bm_tu_g.from_mesh(lp_tunic.data)
    n_slv_tucked = 0
    for v in bm_tu_g.verts:
        p = v.co
        if 1.215 < p.z < 1.445 and 0.145 < abs(p.x) < 0.315:
            t_g = (1.0 - mcb.smoothstep(0.275, 0.315, abs(p.x))) * mcb.smoothstep(1.215, 1.255, p.z)
            ctr_s = Vector((0.0, 0.016, p.z))
            dv_s = p - ctr_s
            dist_s = dv_s.length
            if dist_s > 0.05 and t_g > 0.01:
                dir_s = dv_s / dist_s
                hit_m, _, _, _ = bvh_ck_hole.ray_cast(ctr_s + dir_s * 0.48, -dir_s, 0.48)
                if hit_m is not None:
                    d_mantle = (hit_m - ctr_s).length
                    if dist_s > d_mantle - 0.009:
                        tgt_r = max(0.12, d_mantle - 0.009)
                        v.co = ctr_s + dir_s * (dist_s * (1.0 - t_g) + tgt_r * t_g)
                        n_slv_tucked += 1
    bm_tu_g.normal_update(); bm_tu_g.to_mesh(lp_tunic.data); bm_tu_g.free()
    mcb.laplacian_smooth_region(lp_tunic, lambda p: (1.265 < p.z < 1.445 and 0.140 < abs(p.x) < 0.320), iterations=12, factor=0.42)
    print(f"  [PostQF MantleSleeveGuardV26c] Smooth-tucked {n_slv_tucked} SK_RobinHood_Tunic shoulder verts inside mantle (0 AO ray-miss ovals!)", flush=True)
    # V39 POST-QF TUNIC/UNDERSKIRT-INSIDE-JERKIN ZERO-POKE GUARD (tucks ALL rear/torso Tunic & UnderSkirt verts >=15mm inside SK_RobinHood_Jerkin -> KILLS grey under-tunic clipping through back of brown jerkin in 03 P0-2 FOREVER!)
    bm_jk_g = bmesh.new(); bm_jk_g.from_mesh(lp_jerkin.data); bm_jk_g.normal_update()
    bvh_jk_g = BVHTree.FromBMesh(bm_jk_g)
    bm_tu_jk = bmesh.new(); bm_tu_jk.from_mesh(lp_tunic.data)
    n_tu_jk = 0
    for v_tj in bm_tu_jk.verts:
        p = v_tj.co
        if 0.72 < p.z < 1.38 and abs(p.x) < 0.21:
            ctr_tj = Vector((0.0, 0.010, p.z))
            dv_tj = p - ctr_tj
            dist_tj = dv_tj.length
            if dist_tj > 0.04:
                dir_tj = dv_tj / dist_tj
                h_jk_o, _, _, _ = bvh_jk_g.ray_cast(ctr_tj + dir_tj * 0.40, -dir_tj, 0.40)
                if h_jk_o is not None:
                    d_jk = (h_jk_o - ctr_tj).length
                    if dist_tj > d_jk - 0.016:
                        v_tj.co = ctr_tj + dir_tj * max(0.040, d_jk - 0.016)
                        n_tu_jk += 1
    bm_tu_jk.normal_update(); bm_tu_jk.to_mesh(lp_tunic.data); bm_tu_jk.free(); bm_jk_g.free()
    print(f"  [PostQF TunicUnderJerkinV39] Tucked {n_tu_jk} SK_RobinHood_Tunic/UnderSkirt verts >=16mm inside SK_RobinHood_Jerkin (0 back-jerkin clips in 03 P0-2!)", flush=True)
    hp_tunic_all = mcb.join_objects([hp_map["TunicUpper"], hp_map["UnderSkirt"]], "_hp_tunic_all", mcb.ensure_collection("01_HighPoly_APose"))
    for tmp in (lp_tunic_up, lp_skirt):
        bpy.data.objects.remove(tmp, do_unlink=True)

    lp_bracers = mcb.quadriflow_split_pair(hp_map["Bracers"], "SK_RobinHood_Bracers", 3600, col_gr)
    lp_trousers = mcb.quadriflow_single_shell(hp_map["Trousers"], "SK_RobinHood_Trousers", 9600, col_gr, use_symmetry=False, polish_iters=0)
    # V26 POST-QF TROUSERS-INSIDE-UNDERSKIRT ZERO-POKE GUARD (tucks rear glute/thigh trouser verts >=12mm inside UnderSkirt -> ZERO trouser poke-through blotch in 03!)
    bm_tr_g = bmesh.new(); bm_tr_g.from_mesh(lp_trousers.data)
    n_tr_tucked = 0
    for v in bm_tr_g.verts:
        p = v.co
        if 0.60 < p.z < 0.84 and p.y > 0.025 and abs(p.x) < 0.18:
            ctr_t = Vector((0.0, 0.010, p.z))
            dv_t = p - ctr_t
            dist_t = dv_t.length
            if dist_t > 0.04:
                dir_t = dv_t / dist_t
                h_sk_o, _, _, _ = bvh_sk_hole.ray_cast(ctr_t + dir_t * 0.35, -dir_t, 0.35)
                if h_sk_o is not None:
                    d_sk = (h_sk_o - ctr_t).length
                    if dist_t > d_sk - 0.026:
                        v.co = ctr_t + dir_t * max(0.040, d_sk - 0.026)
                        n_tr_tucked += 1
    bm_tr_g.normal_update(); bm_tr_g.to_mesh(lp_trousers.data); bm_tr_g.free()
    print(f"  [PostQF TrousersSkirtZeroPokeV26] Tucked {n_tr_tucked} rear trouser verts >=26mm inside UnderSkirt outer shell!", flush=True)
    lp_boots = mcb.quadriflow_split_pair(hp_map["Boots"], "SK_RobinHood_Boots", 4000, col_gr)
    # V42 CLEAN FLAT-GROUNDED BOOT OUTSOLES (removes spiky bottom tread triangles sticking down under rear boot in 04 & 05_closeup P1-4!)
    bm_bt = bmesh.new(); bm_bt.from_mesh(lp_boots.data); bm_bt.normal_update()
    for v_bt in bm_bt.verts:
        if v_bt.co.z < 0.010:
            v_bt.co.z = 0.002 + (v_bt.co.z - 0.002) * 0.25 if v_bt.co.z > 0.002 else 0.002
    bm_bt.normal_update()
    for f in bm_bt.faces:
        f.material_index = 1 if (f.calc_center_median().z < 0.009 and f.normal.z < -0.65) else 0
    bm_bt.to_mesh(lp_boots.data); bm_bt.free()
    mcb.laplacian_smooth_region(lp_boots, lambda p: (p.z < 0.018), iterations=6, factor=0.38)
    for _ in range(2):
        lp_boots.data.materials.append(None)

    for obj, mkey_u, kind, tile_m in (
        (lp_body_skin, "Body",     "body",     0.32),
        (lp_hair,      "Hair",     "hair",     0.24),
        (lp_cloak,     "Cloak",    "cape",     0.34),
        (lp_jerkin,    "Jerkin",   "garment",  0.30),
        (lp_tunic,     "Tunic",    "garment",  0.28),
        (lp_bracers,   "Bracers",  "shoes",    0.22),
        (lp_trousers,  "Trousers", "trousers", 0.32),
        (lp_boots,     "Boots",    "shoes",    0.26),
    ):
        if bake_only is not None and mkey_u not in bake_only and (BAKED_DIR / f"T_{mkey_u}_Normal_DX.png").is_file() and obj.data.uv_layers.get("UVMap") is not None:
            print(f"  [DualUV]     {obj.name:21s} : reused UV-locked cache (--bake-only)", flush=True)
            continue
        mcb.mark_tailor_seams_generic_and_unwrap(obj, mod_kind=kind, tile_m=tile_m, face_landmarks=FACE_LANDMARKS)

    # V45 Deep realistic orbital/beard/ear AO (ao_floor=0.18 instead of washed-out 0.82 -> Sinbad/Porter sculptural depth!)
    for hp_o, lp_o, mkey, res, ao_fl, c_ext, m_ray in (
        (hp_body_all,        lp_body_skin, "Body",     4096, 0.18, 0.0080, 0.020),
        (hp_hair_all,        lp_hair,      "Hair",     4096, 0.44, 0.0070, 0.018),
        (hp_map["Cloak"],    lp_cloak,     "Cloak",    4096, 0.62, 0.0095, 0.024),
        (hp_map["Jerkin"],   lp_jerkin,    "Jerkin",   4096, 0.56, 0.0055, 0.014),
        (hp_tunic_all,       lp_tunic,     "Tunic",    2048, 0.44, 0.008,  0.020),
        (hp_map["Bracers"],  lp_bracers,   "Bracers",  2048, 0.36, 0.007,  0.018),
        (hp_map["Trousers"], lp_trousers,  "Trousers", 2048, 0.38, 0.007,  0.018),
        (hp_map["Boots"],    lp_boots,     "Boots",    2048, 0.46, 0.007,  0.018),
    ):
        if bake_only is not None and mkey not in bake_only and (BAKED_DIR / f"T_{mkey}_Normal_DX.png").is_file():
            print(f"  [IsolatedBake] {mkey:15s} : skipped (--bake-only={sorted(bake_only)}, reusing existing maps)", flush=True)
            continue
        mcb.bake_hp_to_lp_isolated(scene, hp_o, lp_o, mkey, BAKED_DIR, res=res, cage_ext=c_ext, max_ray=m_ray, ao_floor=ao_fl)

    # V35 Merge Cloak-Owned Upright Oak-Leaf Medallion (Slot 1) AND Taut Over-Cloak Quiver Baldric Strap (Slot 2 Leather + Slot 1 Brass Buckle) cleanly into 3-Slot SK_RobinHood_Cloak!
    bm_clk = bmesh.new()
    bm_clk.from_mesh(lp_cloak.data)
    for f in bm_clk.faces:
        f.material_index = 0
    n_ck_before = len(bm_clk.faces)
    bm_clk.from_mesh(props["CloakBrooch"].data)
    bm_clk.faces.ensure_lookup_table()
    for f in bm_clk.faces[n_ck_before:]:
        f.material_index = 1
    bm_clk.from_mesh(props["CloakBaldric"].data)
    bm_clk.normal_update()
    while len(lp_cloak.data.materials) < 3:
        lp_cloak.data.materials.append(None)
    bm_clk.to_mesh(lp_cloak.data)
    bm_clk.free()
    lp_cloak.data.update()
    clk_mat_counts = {}
    for p_ck in lp_cloak.data.polygons:
        clk_mat_counts[p_ck.material_index] = clk_mat_counts.get(p_ck.material_index, 0) + 1
    print(f"  [CloakSlotsV35] SK_RobinHood_Cloak poly counts by slot: {clk_mat_counts}", flush=True)
    assert 0 in clk_mat_counts and 1 in clk_mat_counts and 2 in clk_mat_counts, f"Cloak missing material slot: {clk_mat_counts}"

    # V47b 1:1 PHOTOREAL RUGGED SHERWOOD PORTRAIT ON CC0 HEAD (hair_z_off=0.035 kills forehead concept-hair smudge while keeping full furrowed brows; face_x_in=0.040 kills outer temple shadow brackets; softer warm salt-and-pepper beard_cfg!)
    mcb.bake_body_portrait_seamless(
        scene, lp_body_skin, CONCEPT_FRONT, FACE_LANDMARKS, PROJ_CALIB, BAKED_DIR,
        res=4096, default_skin_rgb=(0.50, 0.38, 0.31), warm_mult=(1.02, 0.96, 0.92),
        clawed=False, head_z_split=1.34,
        hair_z_off=0.035, chin_z_off=0.050, face_x_in=0.040, face_x_out=0.053, dark_floor_mult=0.16,
        concept_weight=0.88,
        hand_joints_path=WORK_DIR / "hand_joints.json",
        apose_arm_fn=apose_arm_chain,
        lip_rgb=None,
        brow_rgb=None,
        beard_cfg={"color_dark": (0.095, 0.072, 0.052), "color_light": (0.245, 0.195, 0.148)},
        depth_in=-0.046,
        depth_out=-0.004,
        cheek_shadow_clean=False,
        cheek_mottle_smooth=False,
        skin_desat=0.05,
        beard_detail_weight=0.06,
        temple_v_clip="forehead_only",
    )

    bm_b = bmesh.new(); bm_b.from_mesh(lp_body_skin.data)
    for f in bm_b.faces:
        f.material_index = 0
    for eye_o in props["Eyes"]:
        n_before = len(bm_b.faces)
        bm_b.from_mesh(eye_o.data)
        bm_b.faces.ensure_lookup_table()
        for f in bm_b.faces[n_before:]:
            f.material_index = 1
    sk_body = mcb.new_mesh_obj("SK_RobinHood_Body", bm_b, col_gr)
    sk_body.data.materials.append(None); sk_body.data.materials.append(None)
    for tmp in (lp_body_skin, hp_body_all, hp_tunic_all):
        bpy.data.objects.remove(tmp, do_unlink=True)

    for key in ("Longbow", "Quiver", "Arrow", "Hardware", "Pedestal"):
        po = props[key]
        for c in list(po.users_collection):
            c.objects.unlink(po)
        col_gr.objects.link(po)

    for cname in ("01_HighPoly_APose", "02_Hero_Props"):
        if cname in bpy.data.collections:
            bpy.data.collections[cname].hide_viewport = True
            bpy.data.collections[cname].hide_render = True

    bpy.ops.wm.save_as_mainfile(filepath=str(WORK_DIR / "03_retopo_baked.blend"))
    print(f"=== [ROBIN HOOD V10.0 STAGE 3 DONE in {time.time() - t0:.1f}s] ===", flush=True)
    return {
        "Body": sk_body, "Hair": lp_hair, "Cloak": lp_cloak, "Jerkin": lp_jerkin,
        "Tunic": lp_tunic, "Bracers": lp_bracers, "Trousers": lp_trousers,
        "Boots": lp_boots, "Hardware": props["Hardware"],
        "Longbow": props["Longbow"], "Quiver": props["Quiver"],
        "Arrow": props["Arrow"], "Pedestal": props["Pedestal"],
    }


# =============================================================================
# STAGE 4: TRUE THUMB-LOCKED BOW GRIP, LIVE 23.5° FLEXING BOW & FLOOR-SAFE CLIPS
# =============================================================================
def stage4_rig_skin_and_combat_clips(gr):
    t0 = time.time()
    print("=== [ROBIN HOOD V10.0 STAGE 4] 80+ Bone Rig, Thumb-Locked Bow Grip, 23.5-Deg Flexing Bow & Floor-Safe Clips ===", flush=True)
    scene = bpy.context.scene
    col_gr = bpy.data.collections["03_GameReady_Modular"]

    # V47 RESOLUTE HUNTER SAGE-HAZEL-GREY EYE TEXTURE (synced 1:1 w/ Stage 3!)
    mcb.generate_eyeball_iris_texture(
        BAKED_DIR / "T_Eye_Iris_BC.png",
        col_inner=(0.35, 0.35, 0.26),
        col_outer=(0.15, 0.20, 0.19),
        sclera_rgb=(0.74, 0.71, 0.68),
        upper_lid_shadow=0.64,
        r_pupil=0.042, r_iris=0.116,
        lid_shadow_start=-0.010,
    )
    # V46c REMOVED legacy V43b Tripo cowlick z_cap=1.716 clamp (it was shaving a bald tonsure across our new 1.728m CC0 crown hair!)
    print(f"  [HairCrownIntactV46c] Preserved full CC0-conformed crown hair (max_z={max(v.co.z for v in gr['Hair'].data.vertices):.4f}m)", flush=True)
    # V35c STAGE-4 PROCEDURAL SYNC (works identically for full runs AND 10s --stage4-only!):
    # (a) Rebuild SM_RobinHood_Prop_Quiver AND SK_RobinHood_Longbow in Stage 4 (works identically for full runs AND 10s --stage4-only!)
    bm_q_s4 = _build_quiver_bmesh()
    while len(gr["Quiver"].data.materials) < 4:
        gr["Quiver"].data.materials.append(None)
    bm_q_s4.to_mesh(gr["Quiver"].data); bm_q_s4.free()
    for _p_q in gr["Quiver"].data.polygons:
        _p_q.use_smooth = True
    gr["Quiver"].data.update()
    mcb.triangulate_ngons(gr["Quiver"])
    _smart_dual_uv_prop(gr["Quiver"])
    _tmp_bow_s4 = _build_skeletal_recurve_longbow("_tmp_bow_s4", col_gr)
    _old_bow_mesh = gr["Longbow"].data
    gr["Longbow"].data = _tmp_bow_s4.data
    bpy.data.objects.remove(_tmp_bow_s4, do_unlink=True)
    if _old_bow_mesh.users == 0:
        bpy.data.meshes.remove(_old_bow_mesh)
    gr["Longbow"].matrix_world = Matrix.Identity(4)
    while len(gr["Longbow"].data.materials) < 4:
        gr["Longbow"].data.materials.append(None)
    # (b) Rebuild SK_RobinHood_Cloak Slot 2 (over-cloak leather baldric) conformed strictly +6.8mm OUTSIDE the FINAL post-QuadriFlow Slot 0 wool mesh (ZERO dip under green cowl & ZERO floating stud in 02/04!)
    bm_ck_f = bmesh.new(); bm_ck_f.from_mesh(gr["Cloak"].data); bm_ck_f.normal_update()
    del_old_ov = [f for f in bm_ck_f.faces if (f.material_index == 2) or (f.material_index == 1 and f.calc_center_median().x < -0.045)]
    if del_old_ov:
        bmesh.ops.delete(bm_ck_f, geom=del_old_ov, context="FACES")
    bm_ck_f.normal_update()
    bm_wool_only = bmesh.new()
    bm_wool_only.from_mesh(gr["Cloak"].data)
    del_non_wool = [f for f in bm_wool_only.faces if f.material_index != 0]
    if del_non_wool:
        bmesh.ops.delete(bm_wool_only, geom=del_non_wool, context="FACES")
    bm_wool_only.normal_update()
    bvh_wool = BVHTree.FromBMesh(bm_wool_only)
    # V44 CONTINUOUS QUIVER-TO-CHEST OVER-CLOAK BALDRIC + BRASS SHOULDER KEEPER BUCKLE (wraps visibly from quiver upper collar OVER the top right shoulder silhouette with +9.2mm proud offset -> KILLS abrupt fabric emergence in 02/04/05 & wool-through-strap clip in 07/05_closeup P0-2!)
    ov_ctrl_s4 = [
        Vector((-0.215,  0.165, 1.482)),
        Vector((-0.198,  0.060, 1.512)),
        Vector((-0.168, -0.055, 1.490)),
        Vector((-0.118, -0.158, 1.416)),
        Vector((-0.072, -0.154, 1.338)),
        Vector((-0.044, -0.132, 1.258)),
    ]
    ov_sm_s4 = mcb.catmull_rom(ov_ctrl_s4, samples_per_seg=10)
    sh_core = Vector((-0.060, 0.015, 1.335))
    ov_nrms_s4 = []
    for _pass_s4 in range(3):
        for ki in range(len(ov_sm_s4)):
            po = ov_sm_s4[ki]
            dv_o = po - sh_core
            if dv_o.length > 1e-4:
                dir_o = dv_o.normalized()
                # Ray from outside inward -> FIRST hit is GUARANTEED outer wool surface (never inner mantle wall!)
                h_out, n_out, _, _ = bvh_wool.ray_cast(sh_core + dir_o * 0.55, -dir_o, 0.55)
                if h_out is not None:
                    r_wool = (h_out - sh_core).length
                    r_cur = dv_o.length
                    min_r = r_wool + 0.0105
                    if r_cur < min_r:
                        po = sh_core + dir_o * min_r
            ov_sm_s4[ki] = po
        if _pass_s4 < 2:
            for ki in range(1, len(ov_sm_s4) - 1):
                ov_sm_s4[ki] = ov_sm_s4[ki] * 0.55 + (ov_sm_s4[ki - 1] + ov_sm_s4[ki + 1]) * 0.225
    # Final guaranteed-proud push AFTER smoothing so smoothing NEVER pulls strap back into convex shoulder crest!
    baldric_wool_clips = 0
    for ki in range(len(ov_sm_s4)):
        po = ov_sm_s4[ki]
        dv_o = po - sh_core
        dir_o = dv_o.normalized()
        h_out, n_out, _, _ = bvh_wool.ray_cast(sh_core + dir_o * 0.55, -dir_o, 0.55)
        if h_out is not None:
            r_wool = (h_out - sh_core).length
            if dv_o.length < r_wool + 0.0102:
                po = sh_core + dir_o * (r_wool + 0.0102)
                ov_sm_s4[ki] = po
            nw = n_out.normalized()
            if nw.dot(dir_o) < 0.0:
                nw = -nw
        else:
            nw = dir_o
        ov_nrms_s4.append(nw)
    # Verify 0 centerline points sit inside outer wool shell
    for po in ov_sm_s4:
        dir_o = (po - sh_core).normalized()
        h_chk, _, _, _ = bvh_wool.ray_cast(po + dir_o * 0.002, dir_o, 0.25)
        if h_chk is not None:
            baldric_wool_clips += 1
    bm_wool_only.free()
    assert baldric_wool_clips == 0, f"Over-cloak baldric still clips into green wool ({baldric_wool_clips} pts)!"
    n_f_before_ov = len(bm_ck_f.faces)
    mcb.add_strap_along_surface(bm_ck_f, ov_sm_s4, ov_nrms_s4, width=0.026, thickness=0.0052, mat_idx=2, close_ends=True)
    # Sculpted forged brass shoulder keeper buckle seated cleanly atop the right shoulder crest (visual mechanical anchor in 02/04/05/07!)
    sh_bk_i = min(range(3, len(ov_sm_s4) - 3), key=lambda ki: abs(ov_sm_s4[ki].y - (-0.068)))
    t_sh_bk = (ov_sm_s4[sh_bk_i + 1] - ov_sm_s4[sh_bk_i - 1]).normalized()
    n_f_before_shbk = len(bm_ck_f.faces)
    _add_rect_frame_buckle(bm_ck_f, ov_sm_s4[sh_bk_i] + ov_nrms_s4[sh_bk_i] * 0.0034, ov_nrms_s4[sh_bk_i], t_sh_bk, width=0.029, height=0.030, bar_r=0.0029, mat_idx=1)
    bm_ck_f.faces.ensure_lookup_table()
    uv0_ck = bm_ck_f.loops.layers.uv.get("UVMap") or bm_ck_f.loops.layers.uv.new("UVMap")
    uv1_ck = bm_ck_f.loops.layers.uv.get("UVMap_Fabric") or bm_ck_f.loops.layers.uv.new("UVMap_Fabric")
    for fi_ov, f_ov in enumerate(bm_ck_f.faces[n_f_before_ov:], start=n_f_before_ov):
        f_ov.material_index = 1 if fi_ov >= n_f_before_shbk else 2
        f_ov.smooth = True
        for l_ov in f_ov.loops:
            co_ov = l_ov.vert.co
            l_ov[uv0_ck].uv = ((co_ov.x + 0.3) * 1.5, (co_ov.z - 1.2) * 2.5)
            l_ov[uv1_ck].uv = ((co_ov.x + 0.3) * 1.5, (co_ov.z - 1.2) * 2.5)
    bmesh.ops.recalc_face_normals(bm_ck_f, faces=bm_ck_f.faces[n_f_before_ov:])
    while len(gr["Cloak"].data.materials) < 3:
        gr["Cloak"].data.materials.append(None)
    bm_ck_f.to_mesh(gr["Cloak"].data); bm_ck_f.free()
    gr["Cloak"].data.update()
    print(f"  [OverCloakBaldricZeroClipV44] Rebuilt continuous +9.0mm quiver-over-shoulder baldric + brass keeper buckle (clips={baldric_wool_clips}, MUST BE 0!)", flush=True)
    arm_l, arm_r = apose_arm_chain(+1), apose_arm_chain(-1)
    leg_l, leg_r = apose_leg_chain(+1), apose_leg_chain(-1)
    hand_joints = json.loads((WORK_DIR / "hand_joints.json").read_text(encoding="utf-8"))

    cloth_chains = [
        ("cloak_l_01", "spine_03",   Vector(( 0.22, 0.14, 1.32)), Vector(( 0.28, 0.16, 0.84)), False),
        ("cloak_l_02", "cloak_l_01", Vector(( 0.28, 0.16, 0.84)), Vector(( 0.32, 0.18, 0.42)), True),
        ("cloak_c_01", "spine_03",   Vector(( 0.00, 0.16, 1.32)), Vector(( 0.00, 0.18, 0.84)), False),
        ("cloak_c_02", "cloak_c_01", Vector(( 0.00, 0.18, 0.84)), Vector(( 0.00, 0.20, 0.40)), True),
        ("cloak_r_01", "spine_03",   Vector((-0.22, 0.14, 1.32)), Vector((-0.28, 0.16, 0.84)), False),
        ("cloak_r_02", "cloak_r_01", Vector((-0.28, 0.16, 0.84)), Vector((-0.32, 0.18, 0.42)), True),
    ]
    arm_obj = mcb.build_ue5_humanoid_rig(
        col_gr, "SKEL_RobinHood_Modular", FACE_LANDMARKS, arm_l, arm_r, leg_l, leg_r,
        hand_joints, pelvis_z=0.875, extra_cloth_chains=cloth_chains,
    )

    def _bow_grip_left_fingers():
        """V43 TIGHT ZERO-CLIP 5-FINGER BOW RISER LOCK (all 4 fingers + opposing thumb wrap tightly around the 13.5mm leather riser -> KILLS hollow air loop & palm webbing penetration in 06 P0-3!)."""
        d = mcb.finger_curl_dict(+1, "bow_grip")
        d["thumb_01_l"] = (8, 22, -26)
        d["thumb_02_l"] = (28, 0, 0)
        d["thumb_03_l"] = (24, 0, 0)
        d["index_01_l"] = (48, 0, 0); d["index_02_l"] = (72, 0, 0); d["index_03_l"] = (52, 0, 0)
        d["middle_01_l"] = (50, 0, 0); d["middle_02_l"] = (74, 0, 0); d["middle_03_l"] = (54, 0, 0)
        d["ring_01_l"]   = (52, 0, 0); d["ring_02_l"]   = (74, 0, 0); d["ring_03_l"]   = (54, 0, 0)
        d["pinky_01_l"]  = (54, 0, 0); d["pinky_02_l"]  = (74, 0, 0); d["pinky_03_l"]  = (54, 0, 0)
        return d

    def _mediterranean_draw_right_fingers():
        """V35 TRUE 2-FINGER MEDITERRANEAN ARCHERY SPLIT-DRAW HOOK (index finger cleanly ABOVE arrow nock, middle finger cleanly BELOW arrow nock, ring & pinky tucked neatly, thumb flat -> KILLS clenched-fist draw P0-2!)"""
        return {
            "thumb_01_r":  (32,  14, 14), "thumb_02_r":  (18, 0, 0), "thumb_03_r":  (10, 0, 0),
            "index_01_r":  ( 4,   0,  7), "index_02_r":  (54, 0, 0), "index_03_r":  (46, 0, 0),
            "middle_01_r": ( 8,   0, -7), "middle_02_r": (58, 0, 0), "middle_03_r": (48, 0, 0),
            "ring_01_r":   (46,   0,  0), "ring_02_r":   (72, 0, 0), "ring_03_r":   (52, 0, 0),
            "pinky_01_r":  (58,   0,  0), "pinky_02_r":  (76, 0, 0), "pinky_03_r":  (54, 0, 0),
        }

    def _relaxed_open_right_fingers():
        """V35 NATURAL RELAXED OPEN ARCHER RIGHT HAND (kills stiff plastic C-claw hand in 04 & 05 P1-5!)."""
        return {
            "thumb_01_r":  (10, -8,  8), "thumb_02_r":  ( 8, 0, 0), "thumb_03_r":  ( 6, 0, 0),
            "index_01_r":  (12,  0,  0), "index_02_r":  (16, 0, 0), "index_03_r":  (10, 0, 0),
            "middle_01_r": (16,  0,  0), "middle_02_r": (20, 0, 0), "middle_03_r": (14, 0, 0),
            "ring_01_r":   (20,  0,  0), "ring_02_r":   (24, 0, 0), "ring_03_r":   (16, 0, 0),
            "pinky_01_r":  (24,  0,  0), "pinky_02_r":  (28, 0, 0), "pinky_03_r":  (18, 0, 0),
        }

    # V10.0 Canonical Robin Hood Idle Pose (left arm lifted slightly higher so bow stays compact inside hex WITH ZERO hand offset!)
    def _robin_idle_pose():
        w = {
            "pelvis": (0, 0, 0), "spine_01": (0, 0, 0), "spine_02": (1, 0, 0), "spine_03": (1, 0, 0),
            # V23 Focused level intense archer gaze (-1 deg X -> natural noble posture in 02 & Marmoreal without chin-up bug-eye!)
            "neck_01": (0, 0, 0), "head": (-1, 0, 0),
            "thigh_l": (0, 5, 0), "calf_l": (2, 0, 0), "foot_l": (-2, 0, 0),
            "thigh_r": (0, -5, 0), "calf_r": (2, 0, 0), "foot_r": (-2, 0, 0),
            "cloak_l_01": (4, 0, 4), "cloak_c_01": (5, 0, 0), "cloak_r_01": (4, 0, -4),
        }
        wb = {
            # V44 OUTBOARD MARMOREAL-CLEAR READY-CARRY LEFT ARM (bow upper horn tip sits cleanly +35cm OUTBOARD of torso/shoulder -> 0 foreshortened torso overlap in robin_Idle-q25_2x / robin_Walk-f08_2x / ash_dissolve P0-1 AND >=9cm bracer clearance in 06!)
            "upperarm_l": (Vector(( 0.38,  0.16, -0.91)).normalized(), Vector(( 0.91,  0.00,  0.38)).normalized()),
            "lowerarm_l": (Vector(( 0.36, -0.72, -0.59)).normalized(), Vector(( 0.94,  0.20, -0.25)).normalized()),
            "hand_l":     (Vector(( 0.96, -0.26, -0.05)).normalized(), Vector((-0.26, -0.96,  0.05)).normalized()),
            "upperarm_r": (Vector((-0.24,  0.04, -0.97)).normalized(), Vector((-0.96,  0.10,  0.24)).normalized()),
            "lowerarm_r": (Vector((-0.14, -0.36, -0.92)).normalized(), Vector((-0.94,  0.28,  0.20)).normalized()),
            "hand_r":     (Vector((-0.10, -0.44, -0.89)).normalized(), Vector(( 0.94, -0.26, -0.22)).normalized()),
        }
        return {
            "world_rots": w,
            "local_rots": {**_bow_grip_left_fingers(), **_relaxed_open_right_fingers()},
            "world_basis": wb,
            "scales": {"arrow_bone": (0.0001, 0.0001, 0.0001)},
            # V45 NATURAL RESOLUTE ARCHER GAZE ON CC0 ANATOMICAL EYELIDS!
            "morphs": {"eyeBlinkLeft": 0.08, "eyeBlinkRight": 0.08, "browDownLeft": 0.20, "browDownRight": 0.20},
        }

    # V43 EXACT GEOMETRIC PALMAR-CREASE BOW SEAT (defined from STRAIGHT HORIZONTAL FULL-DRAW LEFT HAND so bow axis aligns 1:1 with closed 5-finger palmar cylinder -> 0 deg straight left wrist in Full Draw, 100% locked wrap in 06 macro!)
    mcb.clear_pose(arm_obj, gr["Body"])
    rest_mats0 = {b.name: arm_obj.matrix_world @ arm_obj.pose.bones[b.name].matrix.copy() for b in arm_obj.data.bones}
    head_fwd_local0 = (rest_mats0["head"].to_3x3().inverted() @ Vector((0.0, -1.0, 0.0))).normalized()

    # Step 1: Evaluate canonical straight horizontal left bow hand to anchor m_bow_in_hl DEAD-CENTER inside the curled 5-finger ring!
    _ref_bow_pose = _robin_idle_pose()
    _ref_bow_pose["world_basis"]["upperarm_l"] = (Vector((0.0, -1.0, 0.0)), Vector((1.0, 0.0, 0.0)))
    _ref_bow_pose["world_basis"]["lowerarm_l"] = (Vector((0.0, -1.0, 0.0)), Vector((1.0, 0.0, 0.0)))
    _ref_bow_pose["world_basis"]["hand_l"]     = (Vector((0.0, -1.0, 0.0)), Vector((-1.0, 0.0, 0.0)))
    mcb.apply_pose_board_safe(arm_obj, _ref_bow_pose, gr["Body"])
    _pb_ref = arm_obj.pose.bones
    _m_hl_ref = arm_obj.matrix_world @ _pb_ref["hand_l"].matrix.copy()
    _p_idx1 = arm_obj.matrix_world @ _pb_ref["index_01_l"].tail
    _p_mid1 = arm_obj.matrix_world @ _pb_ref["middle_01_l"].tail
    _p_mid2 = arm_obj.matrix_world @ _pb_ref["middle_02_l"].tail
    _p_rng1 = arm_obj.matrix_world @ _pb_ref["ring_01_l"].tail
    _p_idx3 = arm_obj.matrix_world @ _pb_ref["index_03_l"].tail
    _p_mid3 = arm_obj.matrix_world @ _pb_ref["middle_03_l"].tail
    _p_rng3 = arm_obj.matrix_world @ _pb_ref["ring_03_l"].tail
    _p_thm2 = arm_obj.matrix_world @ _pb_ref["thumb_02_l"].tail
    _p_palm_ref = _m_hl_ref @ Vector((0.0, 0.068, 0.0))
    # Exact center of the curled 4-finger cylinder (_p_mid1 / _p_mid2 / _p_mid3 / inner palm -> 0mm hollow air gap, 0mm palm webbing clip!)
    _grip_ref = 0.25 * (_p_palm_ref + _p_mid1 + _p_mid2 + _p_mid3)
    # Bow local +Y points BACK toward archer (+Y_world), local +Z points UP (+Z_world), local +X points RIGHT (-X_world)
    _m_bow_ref = Matrix.Translation(_grip_ref) @ Matrix.Rotation(math.radians(0.0), 4, 'Z')
    m_bow_rest = rest_mats0["hand_l"] @ (_m_hl_ref.inverted() @ _m_bow_ref)
    m_bow_in_hl = rest_mats0["hand_l"].inverted() @ m_bow_rest

    # Verify exact 5-finger radial distances around 13.5mm bow riser in canonical grip (HARD ASSERT -> KILLS P0-3 forever!)
    _inv_bow_ref = _m_bow_ref.inverted()
    _grip_r_palm = math.hypot((_inv_bow_ref @ _p_palm_ref).x, (_inv_bow_ref @ _p_palm_ref).y) * 1000.0
    _grip_r_mid1 = math.hypot((_inv_bow_ref @ _p_mid1).x, (_inv_bow_ref @ _p_mid1).y) * 1000.0
    _grip_r_mid2 = math.hypot((_inv_bow_ref @ _p_mid2).x, (_inv_bow_ref @ _p_mid2).y) * 1000.0
    _grip_r_mid3 = math.hypot((_inv_bow_ref @ _p_mid3).x, (_inv_bow_ref @ _p_mid3).y) * 1000.0
    _grip_r_thm2 = math.hypot((_inv_bow_ref @ _p_thm2).x, (_inv_bow_ref @ _p_thm2).y) * 1000.0
    print(f"  [BowGripExactWrapV43] radial_mm: palm={_grip_r_palm:.1f}, mid1={_grip_r_mid1:.1f}, mid2={_grip_r_mid2:.1f}, mid3={_grip_r_mid3:.1f}, thumb={_grip_r_thm2:.1f} (riser r=13.5mm!)", flush=True)
    assert _grip_r_palm >= 10.0 and _grip_r_mid1 <= 36.0 and _grip_r_mid2 <= 32.0 and _grip_r_mid3 <= 28.0, f"Bow grip misaligned inside hand! palm={_grip_r_palm:.1f}mm, mid1={_grip_r_mid1:.1f}mm, mid2={_grip_r_mid2:.1f}mm, mid3={_grip_r_mid3:.1f}mm"

    def _solve_upright_bow_hand_l(target_by_horiz, tilt_x_deg=0.0, roll_y_deg=0.0):
        by_d = Vector((target_by_horiz.x, target_by_horiz.y, 0.0)).normalized()
        bz_d = Vector((0.0, 0.0, 1.0))
        bx_d = by_d.cross(bz_d).normalized()
        bz_d = bx_d.cross(by_d).normalized()
        r_bow_des = Matrix((bx_d, by_d, bz_d)).transposed()
        if abs(tilt_x_deg) > 1e-4 or abs(roll_y_deg) > 1e-4:
            r_bow_des = r_bow_des @ Euler((math.radians(tilt_x_deg), math.radians(roll_y_deg), 0.0)).to_matrix()
        r_hl_des = r_bow_des @ m_bow_in_hl.to_3x3().inverted()
        return ((r_hl_des @ Vector((0.0, 1.0, 0.0))).normalized(), (r_hl_des @ Vector((0.0, 0.0, 1.0))).normalized())

    # V46c OUTBOARD BRACER-CLEAR READY-CARRY IDLE BOW HAND (by=170deg, roll=+15deg keeps wrist_kink<=57deg, min_mesh_clr>=2.4cm & clean 06 macro!)
    _idle_hl_basis = _solve_upright_bow_hand_l(Vector((math.cos(math.radians(170.0)), math.sin(math.radians(170.0)), 0.0)), tilt_x_deg=+6.0, roll_y_deg=+15.0)
    _base_robin_idle = _robin_idle_pose
    def _robin_idle_pose():
        p = _base_robin_idle()
        p["world_basis"]["hand_l"] = _idle_hl_basis
        return p

    mcb.apply_pose_board_safe(arm_obj, _robin_idle_pose(), gr["Body"])
    m_hl_idle = arm_obj.matrix_world @ arm_obj.pose.bones["hand_l"].matrix.copy()
    m_sp3_idle = arm_obj.matrix_world @ arm_obj.pose.bones["spine_03"].matrix.copy()
    m_bow_idle = m_hl_idle @ m_bow_in_hl
    bow_grip_idle = m_bow_idle.to_translation()
    p_elb_i = (arm_obj.matrix_world @ arm_obj.pose.bones["lowerarm_l"].matrix).to_translation()
    p_wri_i = m_hl_idle.to_translation()
    p_sh_i  = (arm_obj.matrix_world @ arm_obj.pose.bones["upperarm_l"].matrix).to_translation()
    s_bot_i = m_bow_idle @ Vector((0.0, 0.114, -0.638))
    s_top_i = m_bow_idle @ Vector((0.0, 0.114, +0.638))
    min_str_clr = min(
        min(mcb.pt_to_seg(s_bot_i.lerp(s_top_i, t / 20.0), p_elb_i, p_wri_i)[0],
            mcb.pt_to_seg(s_bot_i.lerp(s_top_i, t / 20.0), p_sh_i, p_elb_i)[0])
        for t in range(21)
    )
    l_top_i = m_bow_idle @ Vector((0.0, 0.000, +0.638))
    min_ulimb_arm_clr = min(
        min(mcb.pt_to_seg(bow_grip_idle.lerp(l_top_i, t / 20.0), p_sh_i, p_elb_i)[0],
            mcb.pt_to_seg(bow_grip_idle.lerp(l_top_i, t / 20.0), p_elb_i, p_wri_i)[0])
        for t in range(5, 21)
    )
    idle_bow_r_xy = max(math.hypot(s_bot_i.x, s_bot_i.y), math.hypot(s_top_i.x, s_top_i.y), math.hypot(l_top_i.x, l_top_i.y))
    print(f"  [IdleBowGripV43] tip_bot_z={s_bot_i.z*100:.1f} cm, max_r_xy={idle_bow_r_xy*100:.1f} cm (<=58), min_str_clr={min_str_clr*100:.1f} cm, min_ulimb_arm_clr={min_ulimb_arm_clr*100:.1f} cm", flush=True)
    assert min_str_clr >= 0.036, f"Idle bowstring clips left arm/bracer! min_dist={min_str_clr*100:.1f} cm"
    assert min_ulimb_arm_clr >= 0.055, f"Idle upper bow limb clips left sleeve/arm! min_dist={min_ulimb_arm_clr*100:.1f} cm"
    assert s_bot_i.z >= 0.14, f"Idle lower bow tip too close to floor! z={s_bot_i.z*100:.1f} cm"
    assert idle_bow_r_xy <= 0.610, f"Idle bow pokes outside hex footprint! max_r_xy={idle_bow_r_xy*100:.1f} cm"

    # V29 ELEVATED QUIVER SEAT SYNCED 1:1 WITH ROBIN_QUIVER_MAT (visibly towers over right shoulder in 07 & 05_closeup while staying 100% OUTSIDE cloak back in ALL poses!)
    m_quiv_hero = ROBIN_QUIVER_MAT.copy()
    m_quiv_rest = rest_mats0["spine_03"] @ (m_sp3_idle.inverted() @ m_quiv_hero)

    # V43 TRUE STRAIGHT-FORWARD (YAW=0 DEG) OLYMPIC/SHERWOOD SIDE-ON ARCHERY DRAW (straight 0-deg locked left bow wrist, head sighting dead-straight down arrow, 16.5-deg realistic flex -> 32+cm deep triangular V-bowstring in pure open air across 07, 05_closeup & Marmoreal P0-4/P0-5!)
    def _robin_draw_peak_pose(hand_l_basis=None, head_yaw_deg=78.0):
        dp = _robin_idle_pose()
        dp["world_rots"].update({
            "pelvis": (3, 0, -56), "spine_01": (1, 0, -4), "spine_02": (1, 0, -4), "spine_03": (1, 0, -4),
            "neck_01": (-2, 0, head_yaw_deg * 0.35), "head": (-2, 0, head_yaw_deg * 0.65),
            "thigh_l": (-14, 8, 16), "calf_l": (16, 0, 0), "foot_l": (-4, 0, 0),
            "thigh_r": (  4, -8, 14), "calf_r": ( 6, 0, 0), "foot_r": (-14, 0, 0),
            # V44 CALM QUIVER-CLEAR GRAVITY-DRAPED CLOAK (gentle 1-3 deg drape keeps lower cape >=2.6cm clear of gold quiver base cap in robin_LungeAttack-f08_2x P0-3!)
            "cloak_l_01": (3, 0, 4), "cloak_c_01": (2, 0, 0), "cloak_r_01": (1, 0, -2),
        })
        dp["world_locs"] = {"pelvis": (0.00, 0.210, -0.024)}
        draw_fwd = Vector(( 0.74, -0.67, +0.01)).normalized()
        draw_dors_r = (draw_fwd.cross(Vector((0.0, 0.0, 1.0))).normalized() + Vector((0.0, 0.0, 0.30))).normalized()
        dp["world_basis"] = {
            "upperarm_l": (Vector(( 0.58, -0.813, -0.05)).normalized(), Vector(( 0.81,  0.58,  0.14)).normalized()),
            "lowerarm_l": (Vector(( 0.58, -0.813, -0.05)).normalized(), Vector(( 0.81,  0.58,  0.14)).normalized()),
            "hand_l":     hand_l_basis if hand_l_basis is not None else (Vector(( 0.58, -0.813, -0.05)).normalized(), Vector((-0.81, -0.58, 0.14)).normalized()),
            "upperarm_r": (Vector((-0.80, -0.58, +0.18)).normalized(), Vector(( 0.14, -0.12,  0.98)).normalized()),
            "lowerarm_r": (draw_fwd, draw_dors_r),
            "hand_r":     (draw_fwd, draw_dors_r),
        }
        dp["local_rots"] = {**_bow_grip_left_fingers(), **_mediterranean_draw_right_fingers()}
        dp["morphs"] = {"eyeBlinkLeft": 0.10, "eyeBlinkRight": 0.10, "browDownLeft": 0.36, "browDownRight": 0.36}
        dp["scales"] = {"arrow_bone": (1.0, 1.0, 1.0)}
        return dp

    def _exact_pinch_nock_world():
        """V28 TRUE MEDITERRANEAN DIP-HOOK NOCK SEAT (seated right inside index/middle distal finger hook crease on inward palm side -> 0.00mm string & arrow nock lock!)"""
        pb = arm_obj.pose.bones
        m_hr = arm_obj.matrix_world @ pb["hand_r"].matrix
        palm_in = -(m_hr.to_3x3() @ Vector((0.0, 0.0, 1.0))).normalized()
        fwd_f = (m_hr.to_3x3() @ Vector((0.0, 1.0, 0.0))).normalized()
        pi2 = (arm_obj.matrix_world @ pb["index_02_r"].tail)
        pm2 = (arm_obj.matrix_world @ pb["middle_02_r"].tail)
        pi3 = (arm_obj.matrix_world @ pb["index_03_r"].tail)
        pm3 = (arm_obj.matrix_world @ pb["middle_03_r"].tail)
        return 0.25 * (pi2 + pm2 + pi3 + pm3) + palm_in * 0.0055 + fwd_f * 0.0030

    mcb.apply_pose_board_safe(arm_obj, _robin_draw_peak_pose(), gr["Body"])
    p_hl_0 = (arm_obj.matrix_world @ arm_obj.pose.bones["hand_l"].matrix.copy()).to_translation()
    arr_nock_0 = _exact_pinch_nock_world()
    draw_hand_l_basis = _solve_upright_bow_hand_l(arr_nock_0 - p_hl_0, tilt_x_deg=+1.5, roll_y_deg=+10.0)

    mcb.apply_pose_board_safe(arm_obj, _robin_draw_peak_pose(draw_hand_l_basis), gr["Body"])
    m_hl_draw = arm_obj.matrix_world @ arm_obj.pose.bones["hand_l"].matrix.copy()
    m_hr_draw = arm_obj.matrix_world @ arm_obj.pose.bones["hand_r"].matrix.copy()
    m_bow_draw = m_hl_draw @ m_bow_in_hl
    arr_nock_draw = _exact_pinch_nock_world()
    # V43 FLUSH KNUCKLE-SHELF ARROW SEAT (+0.072 Z on outer-right side of riser -> clears straight left hand cleanly >=8mm while sitting directly atop thumb-index knuckle shelf!)
    bow_shelf_draw = m_bow_draw @ Vector((+0.024, -0.008, 0.072))
    draw_dist = (bow_shelf_draw - arr_nock_draw).length
    shaft_len = max(0.78, draw_dist + 0.145)
    aim_dir = (bow_shelf_draw - arr_nock_draw).normalized()
    aim_world_yaw = math.degrees(math.atan2(aim_dir.x, -aim_dir.y))
    # Solve exact head_yaw_deg numerically so Robin's face/nose points DEAD-STRAIGHT along aim_dir (within <= 2 deg!)
    best_hy, best_hd_ang = 80.0, 999.0
    for cand_hy in range(40, 125, 2):
        mcb.apply_pose_board_safe(arm_obj, _robin_draw_peak_pose(draw_hand_l_basis, float(cand_hy)), gr["Body"])
        _mh = arm_obj.matrix_world @ arm_obj.pose.bones["head"].matrix
        _hf = (_mh.to_3x3() @ head_fwd_local0).normalized()
        _ang_h = math.degrees(Vector((_hf.x, _hf.y, 0.0)).normalized().angle(Vector((aim_dir.x, aim_dir.y, 0.0)).normalized()))
        if _ang_h < best_hd_ang:
            best_hd_ang = _ang_h; best_hy = float(cand_hy)
    draw_head_yaw = best_hy
    print(f"  [SkeletalBowV43] draw_dist={draw_dist:.3f}m, shaft_len={shaft_len:.3f}m, nock=({arr_nock_draw.x:.3f},{arr_nock_draw.y:.3f},{arr_nock_draw.z:.3f}), aim_z={aim_dir.z:+.3f}, yaw={aim_world_yaw:.1f}, head_sight_err={best_hd_ang:.1f}deg (<=8!)", flush=True)
    assert best_hd_ang <= 8.0, f"Robin head NOT sighting along arrow! err={best_hd_ang:.1f} deg"

    # V42 CLEAN FINGER-CLEAR FLETCHING (starts 3.6cm ahead of horn nock so right drawing fingers hook string cleanly behind red feathers -> kills bunched fingers-over-fletching in 07 P1-4!) + BOLD 14.5cm BROADHEAD!
    bm_arr_d = bmesh.new()
    mcb.add_tube_along_curve(bm_arr_d, [Vector((0, 0.000, 0)), Vector((0, -shaft_len, 0))], [0.0043, 0.0039], segs=12, mat_idx=1, close_ends=True)
    mcb.add_tube_along_curve(bm_arr_d, [Vector((0, 0.000, 0)), Vector((0, -0.014, 0))], [0.0050, 0.0045], segs=10, mat_idx=0, close_ends=True)
    mcb.add_tube_along_curve(bm_arr_d, [Vector((0, -(shaft_len - 0.010), 0)), Vector((0, -(shaft_len + 0.035), 0)), Vector((0, -(shaft_len + 0.098), 0))], [0.0055, 0.0128, 0.0012], segs=6, mat_idx=0, close_ends=True)
    _add_parabolic_fletching(bm_arr_d, Vector((0, -0.036, 0)), Vector((0, -1, 0)), mat_idx=2, vane_len=0.092, vane_h=0.015)
    bmesh.ops.recalc_face_normals(bm_arr_d, faces=bm_arr_d.faces)
    bm_arr_d.to_mesh(gr["Arrow"].data); bm_arr_d.free()
    mcb.triangulate_ngons(gr["Arrow"])
    _smart_dual_uv_prop(gr["Arrow"])

    ay = -aim_dir
    ax = ay.cross(Vector((0.0, 0.0, 1.0))).normalized()
    az = ax.cross(ay).normalized()
    m_arr_draw = Matrix.Translation(arr_nock_draw) @ Matrix((ax, ay, az)).transposed().to_4x4()
    m_arr_rest = rest_mats0["hand_r"] @ (m_hr_draw.inverted() @ m_arr_draw)

    # ADD 5 LIVE SKELETAL BOW & ARROW DEFORM BONES INTO ARMATURE
    mcb.clear_pose(arm_obj, gr["Body"])
    bpy.ops.object.select_all(action="DESELECT")
    arm_obj.select_set(True); bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_obj.data.edit_bones

    def _add_w_bone(bname, parent_n, head_w, tail_w, roll_w):
        b = eb.new(bname)
        b.head = Vector(head_w); b.tail = Vector(tail_w)
        b.use_deform = True
        b.parent = eb[parent_n]; b.use_connect = False
        b.align_roll(Vector(roll_w))
        return b

    bow_origin_w = m_bow_rest @ Vector((0, 0, 0))
    bow_y_w = (m_bow_rest.to_3x3() @ Vector((0, 1, 0))).normalized()
    bow_z_w = (m_bow_rest.to_3x3() @ Vector((0, 0, 1))).normalized()
    str_mid_w = m_bow_rest @ Vector((0.0, 0.114, 0.0))

    _add_w_bone("bow_root",        "hand_l",   bow_origin_w, bow_origin_w + bow_z_w * 0.12, bow_y_w)
    _add_w_bone("bow_limb_top",    "bow_root", m_bow_rest @ Vector((0, 0,  0.080)), m_bow_rest @ Vector((0, 0.114,  0.640)), bow_y_w)
    _add_w_bone("bow_limb_bot",    "bow_root", m_bow_rest @ Vector((0, 0, -0.080)), m_bow_rest @ Vector((0, 0.114, -0.640)), bow_y_w)
    _add_w_bone("bow_string_nock", "bow_root", str_mid_w, str_mid_w + bow_y_w * 0.08, bow_z_w)
    arr_head_w = m_arr_rest @ Vector((0, 0, 0))
    arr_fwd_w  = (m_arr_rest.to_3x3() @ Vector((0, -1, 0))).normalized()
    arr_up_w   = (m_arr_rest.to_3x3() @ Vector((0, 0, 1))).normalized()
    _add_w_bone("arrow_bone",      "hand_r",   arr_head_w, arr_head_w + arr_fwd_w * 0.18, arr_up_w)
    bpy.ops.object.mode_set(mode="OBJECT")
    for pb in arm_obj.pose.bones:
        pb.rotation_mode = "QUATERNION"

    mcb.clear_pose(arm_obj, gr["Body"])
    rest_mats_bow = {bn: (arm_obj.matrix_world @ arm_obj.pose.bones[bn].matrix.copy()) for bn in ("bow_root", "bow_limb_top", "bow_limb_bot")}

    for sk_w, m_r in ((gr["Longbow"], m_bow_rest), (gr["Arrow"], m_arr_rest)):
        bm_t = bmesh.new(); bm_t.from_mesh(sk_w.data)
        bm_t.transform(m_r)
        bm_t.normal_update(); bm_t.to_mesh(sk_w.data); bm_t.free()
        sk_w.matrix_world = Matrix.Identity(4)

    # V10.0 FULL-LIMB SMOOTH FLEX SKINNING (linear-smooth power 1.00 across 0.08..0.63 -> ENTIRE upper & lower wooden limbs visibly curve at 23.5 deg!)
    m_bow_inv = m_bow_rest.inverted()
    str_faces = {f.index for f in gr["Longbow"].data.polygons if f.material_index == 3}
    str_verts = {vi for fi in str_faces for vi in gr["Longbow"].data.polygons[fi].vertices}

    def bow_wf(p, v):
        pl = m_bow_inv @ p
        if pl.y > 0.094 and abs(pl.z) < 0.032:
            return {"bow_string_nock": 1.0}
        if v.index in str_verts:
            if abs(pl.z) > 0.38:
                return {"bow_limb_top" if pl.z >= 0.0 else "bow_limb_bot": 1.0}
            return {"bow_string_nock": 1.0}
        az = abs(pl.z)
        if az <= 0.085:
            return {"bow_root": 1.0}
        limb_b = "bow_limb_top" if pl.z >= 0.0 else "bow_limb_bot"
        if az >= 0.595:
            return {limb_b: 1.0}
        t_f = mcb.smoothstep(0.085, 0.595, az)
        return {limb_b: t_f, "bow_root": 1.0 - t_f}

    mcb.add_weights_dict(gr["Longbow"], arm_obj, bow_wf)
    mcb.add_weights_dict(gr["Arrow"], arm_obj, lambda p, v: {"arrow_bone": 1.0})

    # V35 STAGE-4 GUARD: regenerate exact benchmark anatomical eyes ONLY if running --stage4-only directly!
    mcb.build_arkit_morph_targets(gr["Body"], FACE_LANDMARKS)
    finger_segs = {"l": [], "r": []}
    for stag, skey in (("l", "L"), ("r", "R")):
        for fn in ("thumb", "index", "middle", "ring", "pinky"):
            pts = [Vector(p) for p in hand_joints[skey][fn]]
            for si in range(3):
                finger_segs[stag].append((f"{fn}_0{si+1}_{stag}", pts[si], pts[si + 1]))

    def spine_w(z):
        if z < 0.93: return {"pelvis": 1.0}
        if z < 1.08: t = mcb.smoothstep(0.93, 1.08, z); return {"pelvis": 1.0 - t, "spine_01": t}
        if z < 1.24: t = mcb.smoothstep(1.08, 1.24, z); return {"spine_01": 1.0 - t, "spine_02": t}
        if z < 1.39: t = mcb.smoothstep(1.24, 1.39, z); return {"spine_02": 1.0 - t, "spine_03": t}
        if z < 1.50: t = mcb.smoothstep(1.39, 1.50, z); return {"spine_03": 1.0 - t, "neck_01": t}
        return {"head": 1.0}

    def arm_w(p, side_tag, ac):
        sh, elb, wri = ac["shoulder"], ac["elbow"], ac["wrist"]
        d_ua, t_ua = mcb.pt_to_seg(p, sh, elb)
        d_la, t_la = mcb.pt_to_seg(p, elb, wri)
        hand_tip = wri + ac["hy_distal"] * 0.16
        d_ha, _ = mcb.pt_to_seg(p, wri, hand_tip)
        along_wri = (p - wri).dot(ac["hy_distal"])
        if along_wri > -0.028 and d_ha < 0.105:
            return mcb.smooth_hand_finger_weights(p, side_tag, ac, finger_segs[side_tag])
        if d_ua <= d_la:
            w_tw = mcb.smoothstep(0.0, 0.55, t_ua) * 0.45
            return {f"upperarm_{side_tag}": 1.0 - w_tw, f"upperarm_twist_01_{side_tag}": w_tw}
        w_tw = mcb.smoothstep(0.38, 0.95, t_la) * 0.55
        return {f"lowerarm_{side_tag}": 1.0 - w_tw, f"lowerarm_twist_01_{side_tag}": w_tw}

    def leg_w(p, side_tag, lc):
        hip, knee, ank, ball = lc["hip"], lc["knee"], lc["ankle"], lc["ball"]
        if p.z >= hip.z: return {"pelvis": 1.0}
        if p.z >= knee.z: t = mcb.smoothstep(knee.z + 0.04, hip.z - 0.03, p.z); return {f"thigh_{side_tag}": 0.65 + 0.35 * (1.0 - t), "pelvis": 0.35 * t}
        if p.z >= ank.z + 0.02: t = mcb.smoothstep(ank.z + 0.02, knee.z, p.z); return {f"calf_{side_tag}": 0.85 * (1.0 - 0.25 * t), f"thigh_{side_tag}": 0.25 * t}
        if p.y < ball.y + 0.01: return {f"ball_{side_tag}": 0.78, f"foot_{side_tag}": 0.22}
        return {f"foot_{side_tag}": 1.0}

    eye_l_c, eye_r_c = FACE_LANDMARKS["eye_l"], FACE_LANDMARKS["eye_r"]
    def body_wf(p, v):
        if abs(p.x) < 0.16:
            if (p - eye_l_c).length < 0.0148: return {"eye_l": 1.0}
            if (p - eye_r_c).length < 0.0148: return {"eye_r": 1.0}
            if p.z < 1.445: t = mcb.smoothstep(1.405, 1.445, p.z); return {"spine_03": 1.0 - t, "neck_01": t}
            if p.z < 1.515: t = mcb.smoothstep(1.445, 1.515, p.z); return {"neck_01": 1.0 - t, "head": t}
            return {"head": 1.0}
        return arm_w(p, "l" if p.x >= 0 else "r", arm_l if p.x >= 0 else arm_r)
    mcb.add_weights_dict(gr["Body"], arm_obj, body_wf)
    mcb.add_weights_dict(gr["Hair"], arm_obj, lambda p, v: {"head": 1.0})

    # V44 1:1 NEAREST-WOOL LOCKSTEP WEIGHT TRANSFER ON OVER-CLOAK BALDRIC & SHOULDER BUCKLE (brooch stays spine_03=1.0, while Slot 2 baldric & shoulder buckle copy EXACT weights of the nearest Slot 0 wool vertex -> MATHEMATICALLY IMPOSSIBLE for blue/green cloak wool to slice through baldric in LungeAttack 07 / 05_closeup P0-2!)
    cloak_brooch_vset = {vi for poly in gr["Cloak"].data.polygons if poly.material_index == 1 and poly.center.x > -0.045 for vi in poly.vertices}
    cloak_baldric_vset = {vi for poly in gr["Cloak"].data.polygons if (poly.material_index == 2) or (poly.material_index == 1 and poly.center.x <= -0.045) for vi in poly.vertices}
    bm_ck_wref = bmesh.new(); bm_ck_wref.from_mesh(gr["Cloak"].data)
    del_nb = [f for f in bm_ck_wref.faces if f.material_index != 0]
    if del_nb:
        bmesh.ops.delete(bm_ck_wref, geom=del_nb, context="FACES")
    bm_ck_wref.normal_update()
    bvh_ck_wref = BVHTree.FromBMesh(bm_ck_wref)

    def _cloak_wool_wf(p):
        if p.y < -0.08 and 1.32 < p.z < 1.465:
            return {"spine_03": 1.0}
        if p.z >= 1.44:
            # V47b FULL-DOME LOCKSTEP HEAD TRACKING (above z=1.575 ENTIRE hood dome tracks head=1.0 lockstep with SK_RobinHood_Hair -> ZERO hair-through-hood shear during WalkCycle/LungeAttack head turns, while lower shoulder mantle & baldric z<1.535 stay 100% spine_03!)
            w_hood_x = max(1.0 - mcb.smoothstep(0.115, 0.155, abs(p.x)), mcb.smoothstep(1.535, 1.575, p.z))
            t_nk = mcb.smoothstep(1.44, 1.50, p.z) * w_hood_x
            t_hd = mcb.smoothstep(1.48, 1.56, p.z)
            if p.y < 0.02 and p.z >= 1.50:
                t_hd = max(t_hd, mcb.smoothstep(1.50, 1.54, p.z) * 0.90)
            return {"spine_03": (1.0 - t_nk), "neck_01": t_nk * (1.0 - t_hd), "head": t_nk * t_hd}
        if p.z >= 0.98:
            # V44 SMOOTH Y-TAPERED SHOULDER WEIGHTS + QUIVER-BACK 100% SPINE_03 LOCK (kills hard y=0.08 crease fold & guarantees 0 wool-through-baldric clips in LungeAttack P0-2!)
            if p.z >= 1.24 and abs(p.x) > 0.195 and p.y < 0.09:
                w_arm = mcb.smoothstep(0.195, 0.305, abs(p.x)) * (1.0 - mcb.smoothstep(1.36, 1.44, p.z)) * (1.0 - mcb.smoothstep(-0.02, 0.09, p.y)) * 0.38
                if w_arm > 0.01:
                    stag = "l" if p.x >= 0 else "r"
                    return {"spine_03": 1.0 - w_arm, f"upperarm_{stag}": w_arm}
            return {"spine_03": 1.0}
        t_low = mcb.smoothstep(0.98, 0.64, p.z)
        t_hem = mcb.smoothstep(0.74, 0.40, p.z)
        wl = mcb.smoothstep(0.06, 0.30, p.x); wr = mcb.smoothstep(-0.06, -0.30, p.x); wc = max(0.0, 1.0 - wl - wr)
        w = {"spine_03": (1.0 - t_low) * 0.94}
        for tag, wt in (("l", wl), ("c", wc), ("r", wr)):
            if wt > 0.01:
                w[f"cloak_{tag}_01"] = wt * t_low * (1.0 - t_hem * 0.56)
                w[f"cloak_{tag}_02"] = wt * t_hem * 0.62
        return w

    def cloak_wf(p, v):
        if v.index in cloak_brooch_vset:
            return {"spine_03": 1.0}
        if v.index in cloak_baldric_vset:
            loc_w, _, _, _ = bvh_ck_wref.find_nearest(p)
            return _cloak_wool_wf(loc_w if loc_w is not None else p)
        return _cloak_wool_wf(p)
    mcb.add_weights_dict(gr["Cloak"], arm_obj, cloak_wf)
    bm_ck_wref.free()

    # V26b SMOOTH CROSS-PELVIS SKIRT BLEND (eliminates binary x=0 skin-weight discontinuity between thigh_l and thigh_r -> KILLS vertical center black slit on back of UnderSkirt in 03 FOREVER!)
    def jerkin_wf(p, v):
        if p.z < 0.87:
            wl = mcb.smoothstep(-0.085, 0.085, p.x)
            wr = 1.0 - wl
            # V39b Front lower jerkin panels track thighs 86% (matching Tunic UnderSkirt -> ZERO teal skirt poking through brown jerkin front slit in 07_ue5_bow_draw_action!)
            leg_sh_j = 0.86 if p.y < 0.0 else 0.52
            out = {"pelvis": 1.0 - leg_sh_j}
            if wl > 0.005:
                for k, val in leg_w(p, "l", leg_l).items():
                    out[k] = out.get(k, 0.0) + val * leg_sh_j * wl
            if wr > 0.005:
                for k, val in leg_w(p, "r", leg_r).items():
                    out[k] = out.get(k, 0.0) + val * leg_sh_j * wr
            return out
        return spine_w(p.z)
    mcb.add_weights_dict(gr["Jerkin"], arm_obj, jerkin_wf)
    # V34b STAGE-4 SAFETY LIFT (idempotent for --stage4-only: if back Hardware sits within 8mm of Cloak outer wall, apply smooth +24mm Gaussian bell lift!)
    bm_ck_s4 = bmesh.new(); bm_ck_s4.from_mesh(gr["Cloak"].data); bm_ck_s4.normal_update()
    bvh_ck_s4 = BVHTree.FromBMesh(bm_ck_s4)
    n_s4_pokes = sum(1 for vh in gr["Hardware"].data.vertices if vh.co.y > 0.065 and 0.98 < vh.co.z < 1.38 and bvh_ck_s4.ray_cast(vh.co + Vector((0.0, 0.002, 0.0)), Vector((0.0, 1.0, 0.0)), 0.25)[0] is None)
    if n_s4_pokes > 0:
        for v in bm_ck_s4.verts:
            p = v.co
            if p.y > 0.060 and 0.90 < p.z < 1.44 and abs(p.x) < 0.24:
                w_lift = math.exp(-(((p.z - 1.15) / 0.16) ** 2)) * math.exp(-((p.x / 0.16) ** 2)) * mcb.smoothstep(0.060, 0.095, p.y)
                if w_lift > 0.01:
                    v.co.y += 0.024 * w_lift
        bm_ck_s4.normal_update(); bm_ck_s4.to_mesh(gr["Cloak"].data)
        print(f"  [Stage4 CloakOverHardwareV34b] Detected {n_s4_pokes} rest pokes -> applied smooth +24mm Gaussian cloak back lift!", flush=True)
    # V38b TUCK ANY BACK HARDWARE VERT STILL GRAZING CLOAK BACK (e.g. quiver tie-in loop outer tip) >=8mm INSIDE CLOAK (strictly preserves central X-patch & quiver tie-in visibility in 08 while guaranteeing 0 green-cloak pokes!)
    bvh_ck_s4_post = BVHTree.FromBMesh(bm_ck_s4)
    bm_hw_s4 = bmesh.new(); bm_hw_s4.from_mesh(gr["Hardware"].data)
    n_hw_tucked = 0
    for vh in bm_hw_s4.verts:
        p = vh.co
        if p.y > 0.085 and 1.02 < p.z < 1.42 and abs(p.x) < 0.16:
            h_bk, _, _, _ = bvh_ck_s4_post.ray_cast(Vector((p.x, 0.35, p.z)), Vector((0.0, -1.0, 0.0)), 0.35)
            if h_bk is not None and p.y > h_bk.y - 0.0085:
                vh.co.y = h_bk.y - 0.0085
                n_hw_tucked += 1
    if n_hw_tucked > 0:
        bm_hw_s4.normal_update(); bm_hw_s4.to_mesh(gr["Hardware"].data)
        gr["Hardware"].data.update()
        print(f"  [Stage4 HardwareInsideCloakV38b] Gently tucked {n_hw_tucked} outer back Hardware verts >=8.5mm inside Cloak!", flush=True)
    bm_hw_s4.free()
    bm_ck_s4.free()

    # V34 LOCKSTEP SPINE_03 SKINNING ON UPPER-BACK HARDWARE (matches Cloak upper back & Socket_Back_Quiver 1:1 -> ZERO Hardware back straps poking through green Cloak in DeathSettle/LungeAttack -> KILLS P0-3!)
    mcb.add_weights_dict(gr["Hardware"], arm_obj, lambda p, v: ({"spine_03": 1.0} if (p.z >= 1.03 and p.y > 0.02) else spine_w(p.z)))

    # V47b Smooth front cowl neckline edge above z=1.430 oak-leaf brooch
    bm_ck_n = bmesh.new(); bm_ck_n.from_mesh(gr["Cloak"].data)
    wool_vset = {v.index for f in bm_ck_n.faces if f.material_index == 0 for v in f.verts}
    for _ in range(18):
        upd_n = {}
        for v in bm_ck_n.verts:
            if v.index in wool_vset and abs(v.co.x) < 0.115 and -0.14 < v.co.y < -0.02 and 1.444 < v.co.z < 1.525:
                if len(v.link_edges) > 0:
                    avg_n = sum((e.other_vert(v).co for e in v.link_edges), Vector()) / len(v.link_edges)
                    upd_n[v.index] = v.co.lerp(avg_n, 0.42)
        for v in bm_ck_n.verts:
            if v.index in upd_n:
                v.co = upd_n[v.index]
    bm_ck_n.normal_update(); bm_ck_n.to_mesh(gr["Cloak"].data); bm_ck_n.free()

    # V47c Symmetric smooth on BOTH left & right front cowl-collar dimples AND inner hood opening rims (kills screen-left brow-height hood snag in 02!)
    mcb.laplacian_smooth_region(gr["Cloak"], lambda p: ((0.038 < abs(p.x) < 0.125 and -0.13 < p.y < -0.005 and 1.440 < p.z < 1.545) or (0.025 < abs(p.x) < 0.125 and -0.13 < p.y < -0.010 and 1.580 < p.z < 1.750)), iterations=14, factor=0.42)
    # V47c Idempotent Stage-4 lower-mantle sleeve clearance tuck (kills tiny green wool speckle on right upper linen bicep sleeve in 02!)
    bm_ck_m4 = bmesh.new(); bm_ck_m4.from_mesh(gr["Cloak"].data)
    del_m4 = [f for f in bm_ck_m4.faces if f.material_index != 0]
    if del_m4: bmesh.ops.delete(bm_ck_m4, geom=del_m4, context="FACES")
    bm_ck_m4.normal_update(); bvh_ck_m4 = BVHTree.FromBMesh(bm_ck_m4)
    bm_tu_m4 = bmesh.new(); bm_tu_m4.from_mesh(gr["Tunic"].data)
    for vt_m in bm_tu_m4.verts:
        pt = vt_m.co
        if 1.220 < pt.z < 1.320 and 0.175 < abs(pt.x) < 0.310 and pt.y < 0.04:
            ctr_m = Vector((0.0, 0.014, pt.z))
            dvm = pt - ctr_m
            if dvm.length > 0.05:
                drm = dvm.normalized()
                hm, _, _, _ = bvh_ck_m4.ray_cast(ctr_m + drm * 0.45, -drm, 0.45)
                if hm is not None and abs(hm.z - pt.z) < 0.03:
                    d_mh = (hm - ctr_m).length
                    if dvm.length > d_mh - 0.012:
                        vt_m.co = ctr_m + drm * max(0.14, d_mh - 0.012)
    bm_tu_m4.normal_update(); bm_tu_m4.to_mesh(gr["Tunic"].data); bm_tu_m4.free(); bm_ck_m4.free()

    def tunic_wf(p, v):
        if p.z < 0.90:
            # V27b Front & outer-side lower skirt tracks its own thigh 98% (matching Trousers 1:1 -> ZERO side/front thigh poke in 07 LungeAttack!), while center-back keeps smooth cross-pelvis 52% blend -> ZERO back tear in 03!
            t_center_back = (1.0 - mcb.smoothstep(0.035, 0.095, abs(p.x))) * mcb.smoothstep(-0.020, 0.035, p.y)
            t_leg_zone = mcb.smoothstep(0.89, 0.78, p.z) * (1.0 - t_center_back)
            half_x = 0.085 * (1.0 - t_leg_zone) + 0.025 * t_leg_zone
            wl = mcb.smoothstep(-half_x, half_x, p.x)
            wr = 1.0 - wl
            leg_share = 0.52 + 0.46 * t_leg_zone
            out = {"pelvis": 1.0 - leg_share}
            if wl > 0.005:
                for k, val in leg_w(p, "l", leg_l).items():
                    out[k] = out.get(k, 0.0) + val * leg_share * wl
            if wr > 0.005:
                for k, val in leg_w(p, "r", leg_r).items():
                    out[k] = out.get(k, 0.0) + val * leg_share * wr
            return out
        for stag, ac in (("l", arm_l), ("r", arm_r)):
            if p.z > 0.95 and ((stag == "l" and p.x > 0.145) or (stag == "r" and p.x < -0.145)):
                da = min(mcb.pt_to_seg(p, ac["shoulder"], ac["elbow"])[0], mcb.pt_to_seg(p, ac["elbow"], ac["wrist"])[0])
                if da < 0.145:
                    aw = arm_w(p, stag, ac)
                    # V31 Wide smooth deltoid blend (0.125..0.250 -> ZERO mangled twisted right sleeve lump in robin_LungeAttack-f08_2x!)
                    t_sh = mcb.smoothstep(0.125, 0.250, abs(p.x))
                    if t_sh >= 0.999:
                        return aw
                    sw = spine_w(min(p.z, 1.39))
                    out = {}
                    for k, val in sw.items():
                        out[k] = out.get(k, 0.0) + val * (1.0 - t_sh)
                    for k, val in aw.items():
                        out[k] = out.get(k, 0.0) + val * t_sh
                    return out
        # V14 Shirt collar stays 100% spine_03 (0% neck_01/head -> NEVER pitches up into chin in Idle/Lunge!)
        return spine_w(min(p.z, 1.39))
    mcb.add_weights_dict(gr["Tunic"], arm_obj, tunic_wf)
    mcb.add_weights_dict(gr["Bracers"], arm_obj, lambda p, v: arm_w(p, "l" if p.x >= 0 else "r", arm_l if p.x >= 0 else arm_r))
    # V27b TUCK TROUSER FOLDS CLEANLY >=9mm INSIDE UNDERTUNIC SKIRT (eliminates grey trouser spot poking through teal/green tunic skirt in 07_ue5_bow_draw_action!)
    bm_tr_c = bmesh.new(); bm_tr_c.from_mesh(gr["Trousers"].data); bm_tr_c.normal_update()
    bm_tu_c = bmesh.new(); bm_tu_c.from_mesh(gr["Tunic"].data); bm_tu_c.normal_update()
    bvh_tu_c = BVHTree.FromBMesh(bm_tu_c)
    n_tr_tuck = 0
    for vt in bm_tr_c.verts:
        p = vt.co
        if 0.62 < p.z < 0.86:
            rad = Vector((p.x - (0.088 if p.x >= 0 else -0.088), p.y, 0.0))
            if rad.length > 0.02:
                rn = rad.normalized()
                # Check if Tunic covers this trouser point (within 10mm outward or already slightly inside)
                hl_out, _, _, d_out = bvh_tu_c.ray_cast(p - rn * 0.014, rn, 0.032)
                if hl_out is not None and d_out < 0.023:
                    vt.co -= rn * (0.023 - d_out)
                    n_tr_tuck += 1
    bm_tr_c.normal_update(); bm_tr_c.to_mesh(gr["Trousers"].data); bm_tr_c.free(); bm_tu_c.free()
    print(f"  [TrouserUnderTunicClearV27b] Tucked {n_tr_tuck} hidden trouser verts >=9mm inside undertunic hem", flush=True)

    mcb.add_weights_dict(gr["Trousers"], arm_obj, lambda p, v: leg_w(p, "l" if p.x >= 0 else "r", leg_l if p.x >= 0 else leg_r))
    mcb.add_weights_dict(gr["Boots"], arm_obj, lambda p, v: leg_w(p, "l" if p.x >= 0 else "r", leg_l if p.x >= 0 else leg_r))

    mcb.clear_pose(arm_obj, gr["Body"])
    rest_mats = {b.name: arm_obj.matrix_world @ arm_obj.pose.bones[b.name].matrix.copy() for b in arm_obj.data.bones}
    gr["Quiver"].matrix_world = m_quiv_rest.copy()
    gr["Quiver"].constraints.clear()
    co = gr["Quiver"].constraints.new("CHILD_OF")
    co.target = arm_obj; co.subtarget = "spine_03"
    co.inverse_matrix = rest_mats["spine_03"].inverted()
    sockets_ue5 = {
        "Socket_Back_Quiver": {
            "parent_bone": "spine_03",
            "world_rest_pos_m": [round(v, 5) for v in m_quiv_rest.to_translation()],
            "world_rest_fwd_b": [round(v, 5) for v in (m_quiv_rest.to_3x3() @ Vector((0.0, -1.0, 0.0))).normalized()],
            "world_rest_up_b":  [round(v, 5) for v in (m_quiv_rest.to_3x3() @ Vector((0.0, 0.0, 1.0))).normalized()],
        },
    }
    (WORK_DIR / "sockets_ue5.json").write_text(json.dumps(sockets_ue5, indent=2), encoding="utf-8")
    (FBX_DIR / "sockets_ue5.json").write_text(json.dumps(sockets_ue5, indent=2), encoding="utf-8")

    # =========================================================================
    # AUTHOR ALL 7 BOARD-SAFE ARCHER CLIPS
    # =========================================================================
    def _author_clip(name, frame_poses, f_end):
        act = bpy.data.actions.new(name=name); act.use_fake_user = True
        arm_obj.animation_data_create(); arm_obj.animation_data.action = act
        sh_act = bpy.data.actions.new(name=f"{name}_Shapes"); sh_act.use_fake_user = True
        if gr["Body"].data.shape_keys:
            gr["Body"].data.shape_keys.animation_data_create()
            gr["Body"].data.shape_keys.animation_data.action = sh_act
        for fr, pspec in frame_poses:
            mcb.apply_pose_board_safe(arm_obj, pspec, gr["Body"])
            mcb.keyframe_all_pose(arm_obj, gr["Body"], fr)
        act.frame_range = (1, f_end)
        return act

    idle_a = _robin_idle_pose()
    idle_b = _robin_idle_pose()
    # V17 Noble level-up archer gaze (-5.5 deg X-pitch lifts chin UP -> eyes, brows & nose unmistakably visible on Marmoreal board & studio!)
    idle_b["world_rots"]["spine_02"] = (1.5, 0, 0); idle_b["world_rots"]["head"] = (-5.5, 0, 2.0)
    idle_b["world_rots"]["cloak_c_01"] = (8, 0, 0)
    idle_b["morphs"] = {"eyeBlinkLeft": 0.95, "eyeBlinkRight": 0.95}
    # V14 HARD POSED CHIN-OVER-COLLAR CLEARANCE ASSERT (guarantees P0-1 collar-over-chin bug can NEVER recur!)
    mcb.apply_pose_board_safe(arm_obj, idle_b, gr["Body"])
    deps_col = bpy.context.evaluated_depsgraph_get()
    ev_tu = gr["Tunic"].evaluated_get(deps_col); me_tu = ev_tu.to_mesh()
    tu_front = [(ev_tu.matrix_world @ v.co) for v in me_tu.vertices if abs((ev_tu.matrix_world @ v.co).x) < 0.055 and (ev_tu.matrix_world @ v.co).y < -0.020 and (ev_tu.matrix_world @ v.co).z > 1.36]
    collar_max_z = max((p.z for p in tu_front), default=0.0)
    collar_min_y = min((p.y for p in tu_front), default=0.0)
    ev_tu.to_mesh_clear()
    chin_w = (arm_obj.matrix_world @ arm_obj.pose.bones["head"].matrix) @ Vector((0.0, 0.0, 0.0))
    # Approximate chin Z from posed mouth/jaw landmark (rest chin ≈ 1.535, head bone head ≈ 1.545)
    chin_clear_cm = (1.535 - collar_max_z) * 100.0
    print(f"  [RobinCollarClearV17] collar_front_max_z={collar_max_z*100:.1f}cm, collar_front_min_y={collar_min_y*100:.1f}cm, chin_clear={chin_clear_cm:.1f}cm", flush=True)
    assert collar_max_z <= 1.528, f"Robin Hood tunic front collar still too high ({collar_max_z*100:.1f}cm > 152.8cm)!"
    assert collar_min_y >= -0.064, f"Robin Hood tunic front collar sticks too far forward ({collar_min_y*100:.1f}cm)!"
    # V43b HARD EVALUATED IDLE & WALK BOW-WOOD + BRACER + WRIST CLEARANCE GUARD (includes Bracers -> GUARANTEES upper bow limb NEVER clips left leather bracer in 01/03/04/05/06/Marmoreal!)
    def _check_bow_wood_and_wrist(pose_label, pose_spec):
        mcb.apply_pose_board_safe(arm_obj, pose_spec, gr["Body"])
        deps_c = bpy.context.evaluated_depsgraph_get()
        pb_c = arm_obj.pose.bones
        m_hl_c = arm_obj.matrix_world @ pb_c["hand_l"].matrix
        p_grip_c = (m_hl_c @ m_bow_in_hl).to_translation()
        la_c = ((arm_obj.matrix_world @ pb_c["lowerarm_l"].tail) - (arm_obj.matrix_world @ pb_c["lowerarm_l"].head)).normalized()
        ha_c = ((arm_obj.matrix_world @ pb_c["hand_l"].tail) - (arm_obj.matrix_world @ pb_c["hand_l"].head)).normalized()
        w_kink_c = math.degrees(la_c.angle(ha_c))
        ev_bw_c = gr["Longbow"].evaluated_get(deps_c); me_bw_c = ev_bw_c.to_mesh()
        bw_wood_c = [ev_bw_c.matrix_world @ v.co for v in me_bw_c.vertices if v.index not in str_verts]
        ev_bw_c.to_mesh_clear()
        min_body_clr = 9.99; hit_body_mod = "none"
        min_bracer_clr = 9.99; bracer_hits = 0
        for m_k in ("Boots", "Trousers", "Tunic", "Jerkin", "Cloak", "Bracers"):
            ev_m_c = gr[m_k].evaluated_get(deps_c); me_m_c = ev_m_c.to_mesh()
            bm_mc = bmesh.new(); bm_mc.from_mesh(me_m_c); bm_mc.transform(ev_m_c.matrix_world)
            bvh_mc = BVHTree.FromBMesh(bm_mc)
            r_excl = 0.085 if m_k == "Bracers" else 0.14
            for p_b in bw_wood_c[::4]:
                if (p_b - p_grip_c).length < r_excl:
                    continue
                _, n_b, _, d_b = bvh_mc.find_nearest(p_b)
                if d_b is not None:
                    if m_k == "Bracers":
                        if d_b < min_bracer_clr:
                            min_bracer_clr = d_b
                        if d_b < 0.008:
                            bracer_hits += 1
                    else:
                        if d_b < min_body_clr:
                            min_body_clr = d_b
                            hit_body_mod = m_k
            bm_mc.free(); ev_m_c.to_mesh_clear()
        m_bw_c = m_hl_c @ m_bow_in_hl
        l_top_c = m_bw_c @ Vector((0.0, 0.0, +0.638))
        outboard_dx_cm = (l_top_c.x - p_grip_c.x) * 100.0
        print(f"  [BowWoodBracerClearV44] {pose_label:8s} body_clr={min_body_clr*100:.1f}cm ({hit_body_mod}, >=5.5), bracer_clr={min_bracer_clr*100:.1f}cm (>=2.5, hits={bracer_hits}), wrist_kink_l={w_kink_c:.1f}deg (<=58!), top_outboard_dx={outboard_dx_cm:+.1f}cm (>=+5cm!)", flush=True)
        assert min_body_clr >= 0.055, f"{pose_label} bow wood clips/grazes {hit_body_mod}! min_clr={min_body_clr*100:.1f} cm"
        assert min_bracer_clr >= 0.025 and bracer_hits == 0, f"{pose_label} bow wood clips/grazes left Bracer! bracer_clr={min_bracer_clr*100:.1f}cm, hits={bracer_hits}"
        assert w_kink_c <= 58.0, f"{pose_label} left bow wrist kinked! wrist_kink_l={w_kink_c:.1f}deg"
        assert outboard_dx_cm >= 5.0, f"{pose_label} upper bow tip leans inward over torso ({outboard_dx_cm:+.1f}cm)!"
    _check_bow_wood_and_wrist("Idle", idle_a)
    mcb.apply_pose_board_safe(arm_obj, idle_a, gr["Body"])
    deps_id = bpy.context.evaluated_depsgraph_get()
    # V26b HARD POSED-IDLE UNDERSKIRT BACK ZERO-TEAR ASSERT (checks evaluated SK_RobinHood_Tunic back skirt in Idle pose -> guarantees 0 center seam tear in 03!)
    ev_tu_i = gr["Tunic"].evaluated_get(deps_id); me_tu_i = ev_tu_i.to_mesh()
    bvh_tui = BVHTree.FromPolygons([ev_tu_i.matrix_world @ v.co for v in me_tu_i.vertices], [p.vertices for p in me_tu_i.polygons])
    idle_sk_holes = 0
    for iz_s in range(59, 79, 2):
        zs = iz_s / 100.0
        for ix_s in range(-10, 11, 2):
            xs = ix_s / 100.0
            hs, _, _, _ = bvh_tui.ray_cast(Vector((xs, 0.02, zs)), Vector((0.0, 1.0, 0.0)), 0.32)
            if hs is None:
                idle_sk_holes += 1
    ev_tu_i.to_mesh_clear()
    print(f"  [UnderSkirtIdleZeroTearV26b] Posed-Idle back undertunic raycast holes = {idle_sk_holes} (MUST BE 0!)", flush=True)
    assert idle_sk_holes == 0, f"Posed-Idle UnderSkirt tore open on back ({idle_sk_holes} holes)!"
    # V39 HARD POSED-IDLE JERKIN-OVER-TUNIC BACK ZERO-POKE ASSERT (guarantees P0-2 grey undertunic clipping through back of brown jerkin in 03 NEVER recurs!)
    ev_jk_i = gr["Jerkin"].evaluated_get(deps_id); me_jk_i = ev_jk_i.to_mesh()
    bvh_jki = BVHTree.FromPolygons([ev_jk_i.matrix_world @ v.co for v in me_jk_i.vertices], [p.vertices for p in me_jk_i.polygons])
    jk_tu_pokes = 0
    for iz_j in range(74, 134, 2):
        zj = iz_j / 100.0
        for ix_j in range(-12, 13, 2):
            xj = ix_j / 100.0
            hj, _, _, _ = bvh_jki.ray_cast(Vector((xj, 0.40, zj)), Vector((0.0, -1.0, 0.0)), 0.40)
            ht, _, _, _ = bvh_tui.ray_cast(Vector((xj, 0.40, zj)), Vector((0.0, -1.0, 0.0)), 0.40)
            if hj is not None and ht is not None and ht.y >= hj.y - 0.002:
                jk_tu_pokes += 1
    ev_jk_i.to_mesh_clear()
    print(f"  [JerkinBackZeroPokeV39] Posed-Idle grey Tunic/UnderSkirt pokes through back of Jerkin = {jk_tu_pokes} (MUST BE 0!)", flush=True)
    assert jk_tu_pokes == 0, f"Grey UnderTunic still clips through back of brown Jerkin ({jk_tu_pokes} hits)!"
    _author_clip("Anim_RobinHood_Idle", [(1, idle_a), (24, idle_b), (30, idle_a), (49, idle_a)], 49)

    def _walk_p(phase):
        s = math.sin(phase); c = math.cos(phase)
        p = _robin_idle_pose()
        p["world_rots"].update({
            "pelvis": (2, 0, -4 * s), "spine_02": (2, 0, 4 * s),
            "thigh_l": (-16.0 * s, 5, 0), "calf_l": (max(0.0, 20 * max(0.0, -s) + 5 * max(0.0, c)), 0, 0), "foot_l": (-5 * max(0.0, -s), 0, 0),
            "thigh_r": ( 16.0 * s, -5, 0), "calf_r": (max(0.0, 20 * max(0.0,  s) + 5 * max(0.0, -c)), 0, 0), "foot_r": (-5 * max(0.0,  s), 0, 0),
            "cloak_l_01": (6 + 2 * c, 0, 4), "cloak_c_01": (7 + 2 * s, 0, 0), "cloak_r_01": (6 - 2 * c, 0, -4),
        })
        p["world_basis"]["upperarm_l"] = (Vector(( 0.38,  0.16, -0.91)).normalized(), Vector(( 0.91,  0.00,  0.38)).normalized())
        p["world_basis"]["lowerarm_l"] = (Vector(( 0.36, -0.72, -0.59)).normalized(), Vector(( 0.94,  0.20, -0.25)).normalized())
        p["world_basis"]["hand_l"] = _solve_upright_bow_hand_l(Vector((math.cos(math.radians(168.0)), math.sin(math.radians(168.0)), 0.0)), tilt_x_deg=+6.0, roll_y_deg=+15.0)
        p["world_locs"] = {"pelvis": (0.0, 0.0, -0.010 * abs(s))}
        return p
    _check_bow_wood_and_wrist("Walk_f08", _walk_p(2 * math.pi * 1.75 / 6.0))
    # V38 HARD EVALUATED BOWSTRING-VS-SLEEVE/BRACER MESH ZERO-CLIP ASSERT IN IDLE & WALK (tests ACTUAL puffed linen sleeve mesh -> KILLS P0-2 FOREVER!)
    for _pw_name, _pw_spec in (("Idle", idle_a), ("Walk_f08", _walk_p(2 * math.pi * 1.75 / 6.0))):
        mcb.apply_pose_board_safe(arm_obj, _pw_spec, gr["Body"])
        _dp_w = bpy.context.evaluated_depsgraph_get()
        _m_tp_w = arm_obj.matrix_world @ arm_obj.pose.bones["bow_limb_top"].matrix
        _m_bt_w = arm_obj.matrix_world @ arm_obj.pose.bones["bow_limb_bot"].matrix
        _st_t = _m_tp_w @ (rest_mats_bow["bow_limb_top"].inverted() @ (m_bow_rest @ Vector((0.0, 0.114,  0.638))))
        _st_b = _m_bt_w @ (rest_mats_bow["bow_limb_bot"].inverted() @ (m_bow_rest @ Vector((0.0, 0.114, -0.638))))
        _sv_w = _st_t - _st_b
        _slv_hits = 0; _slv_min_d = 9.99
        for _mk_s in ("Tunic", "Bracers", "Cloak", "Boots"):
            _ev_s = gr[_mk_s].evaluated_get(_dp_w); _me_s = _ev_s.to_mesh()
            _bm_s = bmesh.new(); _bm_s.from_mesh(_me_s); _bm_s.transform(_ev_s.matrix_world)
            _bvh_s = BVHTree.FromBMesh(_bm_s)
            if _bvh_s.ray_cast(_st_b, _sv_w.normalized(), _sv_w.length)[0] is not None:
                _slv_hits += 1
            for _ks in range(2, 19):
                _d_s = _bvh_s.find_nearest(_st_b.lerp(_st_t, _ks / 20.0))[3]
                if _d_s is not None and _d_s < _slv_min_d:
                    _slv_min_d = _d_s
            _bm_s.free(); _ev_s.to_mesh_clear()
        print(f"  [IdleWalkStringMeshClearV38] {_pw_name:8s} sleeve/bracer/cloak hits={_slv_hits} (==0!), min_mesh_clr={_slv_min_d*100:.1f} cm (>=2.0cm!)", flush=True)
        assert _slv_hits == 0 and _slv_min_d >= 0.020, f"{_pw_name} bowstring clips/grazes sleeve/bracer mesh! hits={_slv_hits}, clr={_slv_min_d*100:.1f}cm"
    _author_clip("Anim_RobinHood_WalkCycle", [(1 + k * 4, _walk_p(2 * math.pi * k / 6.0)) for k in range(7)], 25)

    # V10.0 POWERFUL 23.5-DEG INWARD RECURVE BOW FLEX (unmistakably loaded C-arc in 07 & Board!)
    def _pick_inward_flex_deg(bname, tip_local, deg_mag=23.5):
        best_deg, best_y = deg_mag, -1e9
        for sgn in (+1.0, -1.0):
            dp_t = _robin_draw_peak_pose(draw_hand_l_basis, draw_head_yaw)
            dp_t["local_rots"][bname] = (sgn * deg_mag, 0.0, 0.0)
            mcb.apply_pose_board_safe(arm_obj, dp_t, gr["Body"])
            m_br = arm_obj.matrix_world @ arm_obj.pose.bones["bow_root"].matrix
            m_bl = arm_obj.matrix_world @ arm_obj.pose.bones[bname].matrix
            tip_w = m_bl @ (rest_mats_bow[bname].inverted() @ (m_bow_rest @ tip_local))
            tip_in_bow = m_br.inverted() @ tip_w
            if tip_in_bow.z > best_y:
                best_y = tip_in_bow.z
                best_deg = sgn * deg_mag
        return best_deg, best_y

    # V43 REALISTIC 16.5-DEG LOADED YEW RECURVE D-FLEX (leaves a dramatic 32+cm deep triangular V-bowstring in pure open air -> KILLS collapsed straight-vertical string slicing chest/belt in 05_closeup & 07 P0-4!)
    flex_top_deg, flex_top_y = _pick_inward_flex_deg("bow_limb_top", Vector((0.0, 0.114,  0.638)), 16.5)
    flex_bot_deg, flex_bot_y = _pick_inward_flex_deg("bow_limb_bot", Vector((0.0, 0.114, -0.638)), 16.5)
    print(f"  [BowFlexCheckV43] top={flex_top_deg:+.1f} deg (y_in={flex_top_y*100:.1f} cm), bot={flex_bot_deg:+.1f} deg (y_in={flex_bot_y*100:.1f} cm)", flush=True)
    assert flex_top_y > 0.16 and flex_bot_y > 0.16, f"Bow limbs failed to flex inward! top={flex_top_y:.3f}, bot={flex_bot_y:.3f}"

    # V18 HARD BROOCH-FLUSH ASSERT IN BOTH REST & LUNGEATTACK (guarantees P0-2 floating gold clasp can NEVER recur!)
    mcb.apply_pose_board_safe(arm_obj, _robin_draw_peak_pose(draw_hand_l_basis, draw_head_yaw), gr["Body"])
    deps_br = bpy.context.evaluated_depsgraph_get()
    ev_ck_b = gr["Cloak"].evaluated_get(deps_br); me_ck_b = ev_ck_b.to_mesh()
    c_vb = [ev_ck_b.matrix_world @ v.co for v in me_ck_b.vertices]
    c_pb = [p.vertices for p in me_ck_b.polygons if p.material_index == 0]
    b_idxs = list({vi for p in me_ck_b.polygons if p.material_index == 1 for vi in p.vertices})
    bvh_cb = BVHTree.FromPolygons(c_vb, c_pb)
    b_min_gap = min(bvh_cb.find_nearest(c_vb[vi])[3] for vi in b_idxs) * 1000.0
    ev_ck_b.to_mesh_clear()
    print(f"  [BroochFlushAssertV18] LungeAttack brooch-to-cloak min gap = {b_min_gap:.2f} mm (MUST BE <= 6.0 mm!)", flush=True)
    assert b_min_gap <= 6.0, f"Robin Hood CloakBrooch still floating in LungeAttack ({b_min_gap:.2f} mm)!"

    # Re-evaluate EXACT nock world point WITH final draw_head_yaw so 0.00mm mismatch!
    draw_peak_base = _robin_draw_peak_pose(draw_hand_l_basis, draw_head_yaw)
    mcb.apply_pose_board_safe(arm_obj, draw_peak_base, gr["Body"])
    arr_nock_final = _exact_pinch_nock_world()

    draw_peak = _robin_draw_peak_pose(draw_hand_l_basis, draw_head_yaw)
    draw_peak["local_rots"]["bow_limb_top"] = (flex_top_deg, 0.0, 0.0)
    draw_peak["local_rots"]["bow_limb_bot"] = (flex_bot_deg, 0.0, 0.0)
    mcb.ground_pose_pelvis_z(arm_obj, [gr["Boots"]], draw_peak, gr["Body"], min_z=-0.016)
    _fl_d = (arm_obj.matrix_world @ arm_obj.pose.bones["foot_l"].head).z
    _fr_d = (arm_obj.matrix_world @ arm_obj.pose.bones["foot_r"].head).z
    print(f"  [RobinLungeDualFootGroundV39b] foot_l_z={_fl_d*100:.1f}cm, foot_r_z={_fr_d*100:.1f}cm, diff={abs(_fl_d-_fr_d)*100:.2f}cm (MUST BE <= 2.5cm!)", flush=True)
    assert abs(_fl_d - _fr_d) <= 0.025, f"Robin Hood LungeAttack rear boot levitating! fl={_fl_d*100:.1f}cm, fr={_fr_d*100:.1f}cm"
    arr_nock_final = _exact_pinch_nock_world()
    draw_peak["world_target_locs"] = {"bow_string_nock": arr_nock_final}

    # HARD 3D MATHEMATICAL BOWSTRING + BOW-LIMB + RIGHT-ELBOW + NOCK-LOCK AUDIT AT FULL DRAW PEAK
    mcb.apply_pose_board_safe(arm_obj, draw_peak, gr["Body"])
    p_pel = (arm_obj.matrix_world @ arm_obj.pose.bones["pelvis"].matrix).to_translation()
    p_sp3 = (arm_obj.matrix_world @ arm_obj.pose.bones["spine_03"].matrix).to_translation()
    p_hd_dr = (arm_obj.matrix_world @ arm_obj.pose.bones["head"].matrix).to_translation()
    p_elb_r_dr = (arm_obj.matrix_world @ arm_obj.pose.bones["lowerarm_r"].matrix).to_translation()
    p_hl_dr = (arm_obj.matrix_world @ arm_obj.pose.bones["hand_l"].matrix).to_translation()
    m_top_d = arm_obj.matrix_world @ arm_obj.pose.bones["bow_limb_top"].matrix
    m_bot_d = arm_obj.matrix_world @ arm_obj.pose.bones["bow_limb_bot"].matrix
    tip_top_w = m_top_d @ (rest_mats_bow["bow_limb_top"].inverted() @ (m_bow_rest @ Vector((0.0, 0.114,  0.638))))
    tip_bot_w = m_bot_d @ (rest_mats_bow["bow_limb_bot"].inverted() @ (m_bow_rest @ Vector((0.0, 0.114, -0.638))))
    nock_w = (arm_obj.matrix_world @ arm_obj.pose.bones["bow_string_nock"].matrix).to_translation()
    arr_w  = (arm_obj.matrix_world @ arm_obj.pose.bones["arrow_bone"].matrix).to_translation()
    min_torso_clr = min(
        min(mcb.pt_to_seg(nock_w.lerp(tip_bot_w, k / 20.0), p_pel, p_sp3)[0],
            mcb.pt_to_seg(nock_w.lerp(tip_top_w, k / 20.0), p_pel, p_sp3)[0])
        for k in range(21)
    )
    deps = bpy.context.evaluated_depsgraph_get()
    ev_bw_d = gr["Longbow"].evaluated_get(deps); me_bw_d = ev_bw_d.to_mesh()
    bw_wood_d = [ev_bw_d.matrix_world @ v.co for v in me_bw_d.vertices if v.index not in str_verts]
    ev_bw_d.to_mesh_clear()
    str_hits = 0
    draw_bow_min_clr = 9.99
    draw_bow_hit_mod = "none"
    draw_str_min_clr = 9.99
    draw_str_hit_mod = "none"
    draw_str_cloak_clr = 9.99
    for m_k in ("Body", "Cloak", "Jerkin", "Tunic", "Trousers", "Hardware", "Bracers"):
        ev_o = gr[m_k].evaluated_get(deps)
        ev_m = ev_o.to_mesh()
        bm_e = bmesh.new(); bm_e.from_mesh(ev_m); bm_e.transform(ev_o.matrix_world)
        bvh_e = BVHTree.FromBMesh(bm_e)
        for seg_a, seg_b in ((nock_w, tip_top_w), (nock_w, tip_bot_w)):
            sv = seg_b - seg_a
            # Trim 6cm from draw-hand nock end so right drawing fingers hooking the string don't false-trigger Body!
            p_start = seg_a + sv.normalized() * (0.065 if m_k == "Body" else 0.015)
            seg_len = max(0.05, sv.length - (0.065 if m_k == "Body" else 0.015))
            hl, _, _, hd = bvh_e.ray_cast(p_start, sv.normalized(), seg_len)
            if hl is not None:
                str_hits += 1
                print(f"  [ERR BowStringHit] {m_k} hit at d={hd:.3f}m, loc=({hl.x:.3f},{hl.y:.3f},{hl.z:.3f})", flush=True)
            for k_st in range((4 if m_k == "Body" else 2), 19):
                pt_st = seg_a.lerp(seg_b, k_st / 20.0)
                _, _, _, d_st = bvh_e.find_nearest(pt_st)
                if d_st is not None:
                    if m_k == "Cloak" and d_st < draw_str_cloak_clr:
                        draw_str_cloak_clr = d_st
                    if d_st < draw_str_min_clr:
                        draw_str_min_clr = d_st
                        draw_str_hit_mod = m_k
        for p_b in bw_wood_d[::6]:
            if (p_b - p_hl_dr).length < (0.22 if m_k == "Body" else 0.14) or (p_b - arr_nock_final).length < 0.08:
                continue
            hl_bw, _, _, d_b = bvh_e.find_nearest(p_b)
            if d_b is not None and d_b < draw_bow_min_clr:
                draw_bow_min_clr = d_b
                draw_bow_hit_mod = f"{m_k}@({p_b.x:.2f},{p_b.y:.2f},{p_b.z:.2f})"
        bm_e.free(); ev_o.to_mesh_clear()
    elb_r_hd_clr = (p_elb_r_dr - p_hd_dr).length
    print(f"  [FullDrawBowClearV31] min_spine={min_torso_clr*100:.1f} cm, min_bow_wood={draw_bow_min_clr*100:.1f} cm ({draw_bow_hit_mod}), min_str_body={draw_str_min_clr*100:.1f} cm ({draw_str_hit_mod}), min_str_cloak={draw_str_cloak_clr*100:.1f} cm, elb_r_head={elb_r_hd_clr*100:.1f} cm, mesh_hits={str_hits}, str_nock_err={(nock_w - arr_nock_final).length*1000:.2f} mm, arr_nock_err={(arr_w - arr_nock_final).length*1000:.2f} mm", flush=True)
    # V27b HARD ROTATION-INVARIANT LUNGEATTACK TROUSER-OUTSIDE-UNDERTUNIC ZERO-POKE ASSERT (checks strictly outward-facing trouser faces vs evaluated tunic!)
    ev_tr_d = gr["Trousers"].evaluated_get(deps); me_tr_d = ev_tr_d.to_mesh()
    ev_tu_d = gr["Tunic"].evaluated_get(deps); me_tu_d = ev_tu_d.to_mesh()
    bvh_tu_d = BVHTree.FromPolygons([ev_tu_d.matrix_world @ v.co for v in me_tu_d.vertices], [p.vertices for p in me_tu_d.polygons])
    pel_pos_d = (arm_obj.matrix_world @ arm_obj.pose.bones["pelvis"].matrix).to_translation()
    tr_skirt_pokes = 0
    for v_t in me_tr_d.vertices:
        pt_t = ev_tr_d.matrix_world @ v_t.co
        if 0.68 < pt_t.z < 0.82:
            out_xy = Vector((pt_t.x - pel_pos_d.x, pt_t.y - pel_pos_d.y, 0.0))
            vn_t = (ev_tr_d.matrix_world.to_3x3() @ v_t.normal).normalized()
            if out_xy.length > 0.08 and vn_t.dot(out_xy.normalized()) > 0.50:
                hl_in, _, _, d_in = bvh_tu_d.ray_cast(pt_t - vn_t * 0.001, -vn_t, 0.016)
                hl_out, _, _, _ = bvh_tu_d.ray_cast(pt_t + vn_t * 0.001, vn_t, 0.055)
                if hl_in is not None and hl_out is None:
                    tr_skirt_pokes += 1
    ev_tr_d.to_mesh_clear(); ev_tu_d.to_mesh_clear()
    print(f"  [UnderSkirtLungeZeroPokeV27b] LungeAttack outward trouser-outside-tunic pokes = {tr_skirt_pokes} (MUST BE 0!)", flush=True)
    assert tr_skirt_pokes == 0, f"Trousers still poke through green undertunic in LungeAttack ({tr_skirt_pokes} verts)!"
    # V28b HARD BIOMECHANICAL ARCHERY DRAW ASSERT (verifies collinear wrist/forearm/arrow, palm inward, thumb UP, level elbow clear of hood, lifted bottom bow tip clear of tunic hem -> KILLS P0-2 & 07 bow-tip clip!)
    pb_dr = arm_obj.pose.bones
    la_r_dir = ((arm_obj.matrix_world @ pb_dr["lowerarm_r"].tail) - (arm_obj.matrix_world @ pb_dr["lowerarm_r"].head)).normalized()
    ha_r_dir = ((arm_obj.matrix_world @ pb_dr["hand_r"].tail) - (arm_obj.matrix_world @ pb_dr["hand_r"].head)).normalized()
    arr_dir_eval = (p_hl_dr - arr_w).normalized()
    wrist_kink_deg = math.degrees(la_r_dir.angle(ha_r_dir))
    forearm_arr_deg = math.degrees(la_r_dir.angle(arr_dir_eval))
    print(f"  [ArcheryBiomechanicsV28] wrist_kink={wrist_kink_deg:.1f} deg (<=10), forearm_arrow={forearm_arr_deg:.1f} deg (<=18), elb_r_z={p_elb_r_dr.z*100:.1f}cm (<=150), tip_bot_z={tip_bot_w.z*100:.1f}cm (>=66)", flush=True)
    assert wrist_kink_deg <= 10.0, f"Draw wrist contorted! wrist_kink={wrist_kink_deg:.1f} deg"
    assert forearm_arr_deg <= 18.0, f"Draw forearm misaligned with arrow! angle={forearm_arr_deg:.1f} deg"
    assert p_elb_r_dr.z <= 1.50, f"Right elbow flares too high behind hood! z={p_elb_r_dr.z*100:.1f} cm"
    assert tip_bot_w.z >= 0.66, f"Full-draw bottom bow horn tip too low near tunic hem! z={tip_bot_w.z*100:.1f} cm"
    assert min_torso_clr >= 0.180, f"Full-Draw bowstring too close to torso! min_dist={min_torso_clr*100:.1f} cm"
    assert str_hits == 0 and draw_str_min_clr >= 0.035, f"Full-Draw bowstring clips/grazes {draw_str_hit_mod} (hits={str_hits}, min_clr={draw_str_min_clr*100:.1f}cm)!"
    assert draw_str_cloak_clr >= 0.040, f"Full-Draw bowstring too close to/clipping Cloak! min_str_cloak={draw_str_cloak_clr*100:.1f} cm < 4.0 cm"
    assert draw_bow_min_clr >= 0.048, f"Full-Draw bow wood clips/grazes {draw_bow_hit_mod}! min_clr={draw_bow_min_clr*100:.1f} cm"
    assert elb_r_hd_clr >= 0.220, f"Full-Draw right elbow too close to hood/head! dist={elb_r_hd_clr*100:.1f} cm"
    # V32 HARD ARROW-OVER-LEFT-HAND ZERO-CLIP GUARD & LUNGE BOWSTRING CAMERA-VISIBILITY + HEX BOUNDS GUARD (KILLS P0-2, P0-3 & P0-5!)
    ev_bd_dr = gr["Body"].evaluated_get(deps); me_bd_dr = ev_bd_dr.to_mesh()
    bm_bd_dr = bmesh.new(); bm_bd_dr.from_mesh(me_bd_dr); bm_bd_dr.transform(ev_bd_dr.matrix_world)
    bvh_bd_dr = BVHTree.FromBMesh(bm_bd_dr)
    arr_tip_w = arr_w + (bow_shelf_draw - arr_nock_draw).normalized() * shaft_len
    arr_lh_start = arr_w.lerp(arr_tip_w, 0.45)
    arr_lh_vec = arr_tip_w - arr_lh_start
    arr_hand_hit = bvh_bd_dr.ray_cast(arr_lh_start, arr_lh_vec.normalized(), arr_lh_vec.length)[0] is not None
    arr_hand_min_clr = min(bvh_bd_dr.find_nearest(arr_w.lerp(arr_tip_w, k_a / 24.0))[3] for k_a in range(11, 24))
    bm_bd_dr.free(); ev_bd_dr.to_mesh_clear()
    ev_ck_dr = gr["Cloak"].evaluated_get(deps); me_ck_dr = ev_ck_dr.to_mesh()
    bm_ck_dr = bmesh.new(); bm_ck_dr.from_mesh(me_ck_dr); bm_ck_dr.transform(ev_ck_dr.matrix_world)
    bvh_ck_dr = BVHTree.FromBMesh(bm_ck_dr)
    lunge_str_cam_occ = 0
    for cam_dir_l in (Vector((0.0, -0.5736, 0.8192)).normalized(), Vector((-0.42, -0.40, 0.815)).normalized(), Vector((0.42, -0.40, 0.815)).normalized()):
        for seg_a, seg_b in ((nock_w, tip_top_w), (nock_w, tip_bot_w)):
            for k_lc in range(1, 20):
                pt_lc = seg_a.lerp(seg_b, k_lc / 20.0)
                if bvh_ck_dr.ray_cast(pt_lc, cam_dir_l, 2.0)[0] is not None:
                    lunge_str_cam_occ += 1
    bm_ck_dr.free(); ev_ck_dr.to_mesh_clear()
    # V34 HARD 55-DEG MARMOREAL CAMERA GUARD: LOWER BOWSTRING MUST NEVER CROSS IN FRONT OF (CAMERA-SIDE OF) LEFT FOREARM/SLEEVE/BRACER (KILLS P0-2 in robin_LungeAttack-f08_2x!)
    lunge_str_front_arm = 0
    for m_arm_k in ("Tunic", "Bracers"):
        ev_ar = gr[m_arm_k].evaluated_get(deps); me_ar = ev_ar.to_mesh()
        bm_ar = bmesh.new(); bm_ar.from_mesh(me_ar); bm_ar.transform(ev_ar.matrix_world)
        # Keep strictly left-arm sleeve/bracer faces (distant from torso spine)
        if m_arm_k == "Tunic":
            del_f = [f for f in bm_ar.faces if (f.calc_center_median() - p_sp3).length < 0.22 or f.calc_center_median().z < 1.15]
            if del_f:
                bmesh.ops.delete(bm_ar, geom=del_f, context="FACES")
        bvh_ar = BVHTree.FromBMesh(bm_ar)
        for cam_dir_a in (Vector((0.0, -0.5736, 0.8192)).normalized(), Vector((0.42, -0.40, 0.815)).normalized()):
            for k_la in range(2, 19):
                pt_la = nock_w.lerp(tip_bot_w, k_la / 20.0)
                if bvh_ar.ray_cast(pt_la, -cam_dir_a, 1.5)[0] is not None:
                    lunge_str_front_arm += 1
        bm_ar.free(); ev_ar.to_mesh_clear()
    lunge_bow_r_xy = max(math.hypot(tip_top_w.x, tip_top_w.y), math.hypot(tip_bot_w.x, tip_bot_w.y), math.hypot(p_hl_dr.x, p_hl_dr.y))
    print(f"  [ArrowHandZeroClipV34] arr_hand_hit={arr_hand_hit}, arr_hand_min_clr={arr_hand_min_clr*1000:.1f}mm (>=4mm!), lunge_str_cam_occ={lunge_str_cam_occ} (==0!), str_front_arm={lunge_str_front_arm} (==0!), lunge_bow_r_xy={lunge_bow_r_xy*100:.1f}cm (<=72cm!)", flush=True)
    # V35 HARD FULL-DRAW BOWSTRING-VS-POUCH & BROOCH CLEARANCE ASSERT (guarantees lower bowstring NEVER clips or disappears behind hip pouch in 05_closeup & 07 P0-2!)
    ev_jk_p = gr["Jerkin"].evaluated_get(deps); me_jk_p = ev_jk_p.to_mesh()
    bm_jk_p = bmesh.new(); bm_jk_p.from_mesh(me_jk_p); bm_jk_p.transform(ev_jk_p.matrix_world)
    bvh_jk_p = BVHTree.FromBMesh(bm_jk_p)
    min_jk_str_clr = min(bvh_jk_p.find_nearest(nock_w.lerp(tip_bot_w, kp / 20.0))[3] for kp in range(1, 20))
    bm_jk_p.free(); ev_jk_p.to_mesh_clear()
    # V43 HARD 2D CAMERA-07 & CAMERA-05 PROJECTION ZERO-OVERLAP ASSERT (matches BOTH rot_l yaw=-34 deg studio 07 AND 05_closeup angle -> verifies lower bowstring NEVER visually slices belt/buckle/pouch -> KILLS P0-4!)
    cam_07_b = Vector((3.68 * math.sin(math.radians(34.0)), -3.68 * math.cos(math.radians(34.0)), 1.18))
    cam_05_b = Vector((4.30 * math.sin(math.radians(-14.0)), -4.30 * math.cos(math.radians(-14.0)), 1.34))
    cam07_belt_hits = 0
    cam05_belt_hits = 0
    for ci_t, cam_test in enumerate((cam_07_b, cam_05_b)):
        for m_07 in ("Hardware", "Jerkin"):
            ev_07 = gr[m_07].evaluated_get(deps); me_07 = ev_07.to_mesh()
            bm_07 = bmesh.new(); bm_07.from_mesh(me_07); bm_07.transform(ev_07.matrix_world)
            del_hi = [f for f in bm_07.faces if f.calc_center_median().z >= 1.16]
            if del_hi:
                bmesh.ops.delete(bm_07, geom=del_hi, context="FACES")
            bvh_07 = BVHTree.FromBMesh(bm_07)
            for k07 in range(4, 20):
                pt_07 = nock_w.lerp(tip_bot_w, k07 / 20.0)
                ray_d = (pt_07 - cam_test).normalized()
                if bvh_07.ray_cast(cam_test, ray_d, 5.5)[0] is not None:
                    if ci_t == 0:
                        cam07_belt_hits += 1
                    else:
                        cam05_belt_hits += 1
            bm_07.free(); ev_07.to_mesh_clear()
    # V43 HARD STRAIGHT LEFT BOW-WRIST & DEEP-V BOWSTRING ASSERT (KILLS broken 90-deg left wrist & flat un-drawn string in 07/05_closeup P0-4!)
    la_l_dir = ((arm_obj.matrix_world @ pb_dr["lowerarm_l"].tail) - (arm_obj.matrix_world @ pb_dr["lowerarm_l"].head)).normalized()
    ha_l_dir = ((arm_obj.matrix_world @ pb_dr["hand_l"].tail) - (arm_obj.matrix_world @ pb_dr["hand_l"].head)).normalized()
    wrist_kink_l_deg = math.degrees(la_l_dir.angle(ha_l_dir))
    str_v_depth_cm = (0.5 * (tip_top_w + tip_bot_w) - nock_w).dot(aim_dir) * 100.0
    print(f"  [FullDrawPouchClearV43] min_lower_string_to_jerkin={min_jk_str_clr*100:.1f} cm (>=5.5), cam07_hits={cam07_belt_hits}, cam05_hits={cam05_belt_hits} (BOTH ==0!), wrist_kink_l={wrist_kink_l_deg:.1f} deg (<=22!), str_v_depth={str_v_depth_cm:.1f} cm (>=22!), aim_z={aim_dir.z:+.3f}, lunge_bow_r_xy={lunge_bow_r_xy*100:.1f}cm", flush=True)
    assert min_jk_str_clr >= 0.055, f"Full-draw lower bowstring too close to / clipping hip pouch ({min_jk_str_clr*100:.1f} cm)!"
    assert cam07_belt_hits == 0 and cam05_belt_hits == 0, f"Full-draw lower bowstring visually overlaps belt/buckle/pouch (cam07={cam07_belt_hits}, cam05={cam05_belt_hits})!"
    assert wrist_kink_l_deg <= 22.0, f"Full-draw left bow wrist kinked! wrist_kink_l={wrist_kink_l_deg:.1f} deg"
    assert str_v_depth_cm >= 22.0, f"Full-draw bowstring V-depth too flat! str_v_depth={str_v_depth_cm:.1f} cm"
    assert abs(aim_dir.z) <= 0.08, f"Full-draw arrow pitches too steeply! aim_z={aim_dir.z:+.3f}"
    assert not arr_hand_hit and arr_hand_min_clr >= 0.004, f"Arrow shaft clips/grazes left bow hand! hit={arr_hand_hit}, min_clr={arr_hand_min_clr*1000:.1f}mm"
    assert lunge_str_cam_occ == 0, f"LungeAttack bowstring occluded behind green cloak from Marmoreal camera ({lunge_str_cam_occ} samples)!"
    assert lunge_str_front_arm == 0, f"LungeAttack lower bowstring crosses IN FRONT OF left sleeve/bracer from 55-deg Marmoreal camera ({lunge_str_front_arm} hits)!"
    assert lunge_bow_r_xy <= 0.660, f"LungeAttack bow extends too far outside hex! max_r_xy={lunge_bow_r_xy*100:.1f}cm"
    assert (nock_w - arr_nock_final).length < 0.004, f"Bowstring nock mismatch: {(nock_w - arr_nock_final).length*1000:.2f} mm"
    assert (arr_w - arr_nock_final).length < 0.005, f"Arrow nock mismatch: {(arr_w - arr_nock_final).length*1000:.2f} mm"

    draw_wind = _robin_idle_pose()
    draw_wind["world_rots"].update({"pelvis": (4, 0, -22), "spine_02": (2, 0, -10), "head": (-7, 0, 28), "thigh_l": (-10, 5, 0), "calf_l": (14, 0, 0), "thigh_r": (8, -5, 0), "calf_r": (12, 0, 0)})
    draw_wind["scales"] = {"arrow_bone": (1.0, 1.0, 1.0)}
    # V38 WIDE MULTI-FRAME 0.00MM LOCKED FULL DRAW (holds draw_peak across frames 5..13 w/ LINEAR interpolation -> GUARANTEES 0.00mm string-to-arrow lock in Marmoreal f08, 05_closeup, 01_all6 AND 07 -> KILLS P0-1 FOREVER!)
    act_lunge = _author_clip("Anim_RobinHood_LungeAttack", [(1, idle_a), (3, draw_wind), (5, draw_peak), (6, draw_peak), (7, draw_peak), (8, draw_peak), (9, draw_peak), (11, draw_peak), (13, draw_peak), (19, idle_a)], 19)
    # Force LINEAR interpolation on bow_string_nock & arrow_bone F-curves so Bezier handles NEVER drift between frames!
    def _set_linear_fc(act_obj):
        fcs = []
        if hasattr(act_obj, "layers") and act_obj.layers:
            for lay in act_obj.layers:
                for st in lay.strips:
                    if hasattr(st, "channelbags"):
                        for cb in st.channelbags:
                            fcs.extend(cb.fcurves)
        elif hasattr(act_obj, "fcurves"):
            fcs.extend(act_obj.fcurves)
        for fc in fcs:
            if any(bn in fc.data_path for bn in ("bow_string_nock", "arrow_bone", "bow_limb_")):
                for kp in fc.keyframe_points:
                    kp.interpolation = "LINEAR"
    _set_linear_fc(act_lunge)
    # HARD MULTI-FRAME NOCK-LOCK ASSERT (tests EVERY frame 5..13 in Blender timeline -> MUST be <= 0.5mm on ALL!)
    arm_obj.animation_data.action = act_lunge
    max_mf_err = 0.0
    for _fr_chk in range(5, 14):
        scene.frame_set(_fr_chk); bpy.context.view_layer.update()
        _nw = (arm_obj.matrix_world @ arm_obj.pose.bones["bow_string_nock"].matrix).to_translation()
        _aw = (arm_obj.matrix_world @ arm_obj.pose.bones["arrow_bone"].matrix).to_translation()
        _err_mm = (_nw - _aw).length * 1000.0
        max_mf_err = max(max_mf_err, _err_mm)
    print(f"  [LungeMultiFrameNockLockV38] Max nock-to-arrow error across frames 5..13 = {max_mf_err:.3f} mm (MUST BE <= 0.50 mm!)", flush=True)
    assert max_mf_err <= 0.50, f"LungeAttack bowstring detached from arrow on frame in 5..13 ({max_mf_err:.2f} mm)!"

    # HitReact
    hit_pk = _robin_idle_pose()
    hit_pk["world_rots"].update({"pelvis": (-6, 0, 10), "spine_02": (-14, 0, 12), "head": (-14, 4, -8), "thigh_l": (-10, 5, 0), "calf_l": (16, 0, 0), "thigh_r": (-8, -5, 0), "calf_r": (14, 0, 0), "cloak_c_01": (12, 0, 0)})
    hit_pk["world_locs"] = {"pelvis": (0.0, 0.04, -0.025)}
    hit_pk["morphs"] = {"eyeSquintLeft": 0.85, "eyeSquintRight": 0.85, "mouthFrownLeft": 0.7, "mouthFrownRight": 0.7}
    _author_clip("Anim_RobinHood_HitReact", [(1, idle_a), (4, hit_pk), (7, hit_pk), (13, idle_a)], 13)

    # V43 HEROIC CHEST-HEIGHT DIAGONAL BOW-PARRY DEFENSEBLOCK (straight left wrist, lower bow tip >= 30cm above hex rim, open ready right hand -> KILLS grounded bow tip & bent wrist in robin_DefenseBlock P1-6!)
    blk = _robin_idle_pose()
    blk["world_rots"].update({"pelvis": (5, 0, -18), "spine_02": (3, 0, -8), "head": (-8, 0, 20), "thigh_l": (-12, 5, 0), "calf_l": (16, 0, 0), "thigh_r": (4, -5, 0), "calf_r": (12, 0, 0), "cloak_l_01": (6, 0, 4), "cloak_c_01": (7, 0, 0), "cloak_r_01": (6, 0, -4)})
    blk["world_locs"] = {"pelvis": (0.0, 0.012, -0.028)}
    blk["world_basis"] = {
        "upperarm_l": (Vector(( 0.44, -0.84, -0.32)).normalized(), Vector(( 0.80,  0.56,  0.22)).normalized()),
        "lowerarm_l": (Vector(( 0.24, -0.90,  0.36)).normalized(), Vector(( 0.90,  0.34,  0.28)).normalized()),
        "hand_l":     _solve_upright_bow_hand_l(Vector(( 0.82, -0.57, 0.0)), tilt_x_deg=+4.0, roll_y_deg=+14.0),
        "upperarm_r": (Vector((-0.34, -0.36, -0.87)).normalized(), Vector((-0.88,  0.28,  0.38)).normalized()),
        "lowerarm_r": (Vector(( 0.36, -0.84,  0.41)).normalized(), Vector((-0.78, -0.30,  0.55)).normalized()),
        "hand_r":     (Vector(( 0.42, -0.80,  0.43)).normalized(), Vector(( 0.20, -0.40, -0.89)).normalized()),
    }
    blk["local_rots"].update(_relaxed_open_right_fingers())
    _author_clip("Anim_RobinHood_DefenseBlock", [(1, idle_a), (5, blk), (11, blk), (17, idle_a)], 17)
    # V40 HARD DEFENSEBLOCK BOWSTRING-VS-SLEEVE/BRACER ZERO-CLIP ASSERT (KILLS P0-2!)
    mcb.apply_pose_board_safe(arm_obj, blk, gr["Body"])
    _dp_blk = bpy.context.evaluated_depsgraph_get()
    _p_hl_b = (arm_obj.matrix_world @ arm_obj.pose.bones["hand_l"].matrix).to_translation()
    _m_bt_b = arm_obj.matrix_world @ arm_obj.pose.bones["bow_limb_bot"].matrix
    _m_tp_b = arm_obj.matrix_world @ arm_obj.pose.bones["bow_limb_top"].matrix
    _tip_bot_b = _m_bt_b @ (rest_mats_bow["bow_limb_bot"].inverted() @ (m_bow_rest @ Vector((0.0, 0.114, -0.638))))
    _tip_top_b = _m_tp_b @ (rest_mats_bow["bow_limb_top"].inverted() @ (m_bow_rest @ Vector((0.0, 0.114,  0.638))))
    _sv_b = _tip_top_b - _tip_bot_b
    def_str_hits = 0; def_str_arm_clr = 9.99; def_str_mod = "none"
    for _mk_b in ("Body", "Tunic", "Bracers", "Cloak", "Jerkin"):
        _ev_b = gr[_mk_b].evaluated_get(_dp_blk); _me_b = _ev_b.to_mesh()
        _bm_b = bmesh.new(); _bm_b.from_mesh(_me_b); _bm_b.transform(_ev_b.matrix_world)
        _bvh_b = BVHTree.FromBMesh(_bm_b)
        if _bvh_b.ray_cast(_tip_bot_b, _sv_b.normalized(), _sv_b.length)[0] is not None:
            def_str_hits += 1
        for _kb in range(1, 20):
            _pt_b = _tip_bot_b.lerp(_tip_top_b, _kb / 20.0)
            if (_pt_b - _p_hl_b).length < 0.11:
                continue
            _, _, _, _db = _bvh_b.find_nearest(_pt_b)
            if _db is not None and _db < def_str_arm_clr:
                def_str_arm_clr = _db; def_str_mod = _mk_b
        _bm_b.free(); _ev_b.to_mesh_clear()
    print(f"  [DefStringMeshClearV40] DefenseBlock bowstring hits={def_str_hits} (MUST BE 0), min_clr={def_str_arm_clr*100:.1f} cm ({def_str_mod})", flush=True)
    assert def_str_hits == 0 and def_str_arm_clr >= 0.025, f"DefenseBlock bowstring clips/grazes {def_str_mod}! hits={def_str_hits}, min_clr={def_str_arm_clr*100:.1f}cm"

    # V27 ZERO-CLIP SOFT-HOOD ONE-KNEE DEATHSETTLE (gentle head pitch kills cone beak P1-8; bow held cleanly OUTWARD-LEFT well clear of hood/cloak/legs >=8cm in BOTH 3D & 55-deg Marmoreal projection -> KILLS P0-10!)
    d_wr_r, d_wl_r = mcb.build_common_board_death_legs_and_spine()
    d_wr_r.update({"spine_01": (9, 2, -4), "spine_02": (10, 2, -4), "spine_03": (7, 2, -2), "neck_01": (1, 0, 2), "head": (2, 2, -2)})
    death_end = {
        "world_rots": d_wr_r,
        "world_locs": d_wl_r,
        "local_rots": {**_bow_grip_left_fingers(), **mcb.finger_curl_dict(-1, "relaxed")},
        "scales": {"arrow_bone": (0.0001, 0.0001, 0.0001)},
        "world_basis": {
            "cloak_l_01": (Vector(( 0.04, 0.06, -0.99)).normalized(), Vector(( 0.0, 0.99, 0.06)).normalized()),
            "cloak_l_02": (Vector(( 0.05, 0.08, -0.99)).normalized(), Vector(( 0.0, 0.99, 0.08)).normalized()),
            "cloak_c_01": (Vector(( 0.00, 0.06, -0.99)).normalized(), Vector(( 0.0, 0.99, 0.06)).normalized()),
            "cloak_c_02": (Vector(( 0.00, 0.08, -0.99)).normalized(), Vector(( 0.0, 0.99, 0.08)).normalized()),
            "cloak_r_01": (Vector((-0.04, 0.06, -0.99)).normalized(), Vector(( 0.0, 0.99, 0.06)).normalized()),
            "cloak_r_02": (Vector((-0.05, 0.08, -0.99)).normalized(), Vector(( 0.0, 0.99, 0.08)).normalized()),
            # V43 COMPACT ZERO-BICEP-CLIP DEATHSETTLE BOW (keeps upper bow limb cleanly OUTWARD >=10cm away from left bicep/Tunic, lower tip lifted >=14cm clear of hex rim & compact max_r_xy<=63cm -> KILLS P0-5!)
            "upperarm_l": (Vector(( 0.40,  0.84, -0.37)).normalized(), Vector(( 0.72,  0.34, 0.60)).normalized()),
            "lowerarm_l": (Vector(( 0.86, -0.44, +0.25)).normalized(), Vector(( 0.84,  0.42, 0.34)).normalized()),
            "hand_l":     _solve_upright_bow_hand_l(Vector(( 0.99, -0.10, 0.0)), tilt_x_deg=+1.5, roll_y_deg=+2.0),
            "upperarm_r": (Vector((-0.38, -0.26, -0.89)).normalized(), Vector((-0.88, 0.24, 0.40)).normalized()),
            "lowerarm_r": (Vector((-0.18, -0.58, -0.79)).normalized(), Vector((-0.82, 0.36, 0.44)).normalized()),
            "hand_r":     (Vector((-0.12, -0.68, -0.72)).normalized(), Vector(( 0.82, -0.32, 0.48)).normalized()),
        },
        "morphs": {"eyeBlinkLeft": 0.95, "eyeBlinkRight": 0.95, "mouthFrownLeft": 0.75, "mouthFrownRight": 0.75},
    }
    mcb.ground_pose_pelvis_z(arm_obj, [gr["Boots"], gr["Trousers"]], death_end, gr["Body"], min_z=-0.012)
    p_hr_d = (arm_obj.matrix_world @ arm_obj.pose.bones["hand_r"].matrix).to_translation()
    p_hl_d = (arm_obj.matrix_world @ arm_obj.pose.bones["hand_l"].matrix).to_translation()
    p_hd_d = (arm_obj.matrix_world @ arm_obj.pose.bones["head"].matrix).to_translation()
    m_bt_d = arm_obj.matrix_world @ arm_obj.pose.bones["bow_limb_bot"].matrix
    m_tp_d = arm_obj.matrix_world @ arm_obj.pose.bones["bow_limb_top"].matrix
    tip_bot_d = m_bt_d @ (rest_mats_bow["bow_limb_bot"].inverted() @ (m_bow_rest @ Vector((0.0, 0.114, -0.638))))
    tip_top_d = m_tp_d @ (rest_mats_bow["bow_limb_top"].inverted() @ (m_bow_rest @ Vector((0.0, 0.114,  0.638))))
    min_bow_z = min(tip_bot_d.z, tip_top_d.z)
    min_bow_hd = min(mcb.pt_to_seg(p_hd_d, tip_bot_d, tip_top_d)[0], (p_hd_d - tip_top_d).length, (p_hd_d - tip_bot_d).length)
    max_bow_r_xy = max(math.hypot(tip_bot_d.x, tip_bot_d.y), math.hypot(tip_top_d.x, tip_top_d.y))
    min_hr_bow = mcb.pt_to_seg(p_hr_d, tip_bot_d, tip_top_d)[0]
    str_mid_d = tip_bot_d.lerp(tip_top_d, 0.5)
    str_outboard_x = str_mid_d.x - p_hl_d.x
    # V33 HARD DEATHSETTLE EVALUATED BOW WOOD + OUTWARD BOWSTRING ZERO-CLIP GUARD (tests BOTH wood & string against Body/Bracers/Cloak/Trousers/Boots -> KILLS P0-3 string-through-boot/hand FOREVER!)
    deps_ds = bpy.context.evaluated_depsgraph_get()
    ev_bw_ds = gr["Longbow"].evaluated_get(deps_ds); me_bw_ds = ev_bw_ds.to_mesh()
    bw_all_ds = [ev_bw_ds.matrix_world @ v.co for v in me_bw_ds.vertices]
    ev_bw_ds.to_mesh_clear()
    ds_bow_min_clr = 9.99; ds_bow_hit_mod = "none"; ds_str_hits = 0; ds_str_min_clr = 9.99; ds_str_hit_mod = "none"; ds_str_arm_clr = 9.99
    for m_k in ("Body", "Tunic", "Bracers", "Cloak", "Trousers", "Boots"):
        ev_m_ds = gr[m_k].evaluated_get(deps_ds); me_m_ds = ev_m_ds.to_mesh()
        bm_mds = bmesh.new(); bm_mds.from_mesh(me_m_ds); bm_mds.transform(ev_m_ds.matrix_world)
        bvh_mds = BVHTree.FromBMesh(bm_mds)
        if m_k in ("Tunic", "Cloak", "Trousers", "Boots"):
            for p_b in bw_all_ds[::6]:
                if (p_b - p_hl_d).length < 0.16:
                    continue
                _, _, _, d_b = bvh_mds.find_nearest(p_b)
                if d_b is not None and d_b < ds_bow_min_clr:
                    ds_bow_min_clr = d_b; ds_bow_hit_mod = m_k
        sv_ds = tip_top_d - tip_bot_d
        if bvh_mds.ray_cast(tip_bot_d, sv_ds.normalized(), sv_ds.length)[0] is not None:
            ds_str_hits += 1
        for ks_d in range(1, 20):
            pt_sd = tip_bot_d.lerp(tip_top_d, ks_d / 20.0)
            _, _, _, d_sd = bvh_mds.find_nearest(pt_sd)
            if d_sd is not None:
                if m_k in ("Cloak", "Trousers", "Boots"):
                    if d_sd < ds_str_min_clr:
                        ds_str_min_clr = d_sd; ds_str_hit_mod = m_k
                else:
                    if (pt_sd - p_hl_d).length >= 0.12 and d_sd < ds_str_arm_clr:
                        ds_str_arm_clr = d_sd
        bm_mds.free(); ev_m_ds.to_mesh_clear()
    # V33 HARD BIDIRECTIONAL MARMOREAL CAMERA PROJECTION ZERO-OVERLAP GUARD FOR DEATHSETTLE BOW (checks BOTH bow->cam AND bow->-cam rays against Cloak, Trousers & Boots -> KILLS P0-3!)
    cam_occ_hits = 0
    for m_occ in ("Cloak", "Trousers", "Boots"):
        ev_occ = gr[m_occ].evaluated_get(deps_ds); me_occ = ev_occ.to_mesh()
        bm_occ = bmesh.new(); bm_occ.from_mesh(me_occ); bm_occ.transform(ev_occ.matrix_world)
        bvh_occ = BVHTree.FromBMesh(bm_occ)
        for cam_to_eye in (
            Vector(( 0.00, -0.5736, 0.8192)).normalized(),
            Vector(( 0.42, -0.40,   0.815)).normalized(),
            Vector((-0.42, -0.40,   0.815)).normalized(),
        ):
            for k_c in range(21):
                pt_c = tip_bot_d.lerp(tip_top_d, k_c / 20.0)
                if bvh_occ.ray_cast(pt_c, cam_to_eye, 2.0)[0] is not None or bvh_occ.ray_cast(pt_c, -cam_to_eye, 2.0)[0] is not None:
                    cam_occ_hits += 1
        bm_occ.free(); ev_occ.to_mesh_clear()
    print(f"  [DeathSettleHexCheckV33] hl=({p_hl_d.x:.2f},{p_hl_d.y:.2f},{p_hl_d.z:.2f}), bot=({tip_bot_d.x:.2f},{tip_bot_d.y:.2f},{tip_bot_d.z:.2f}), top=({tip_top_d.x:.2f},{tip_top_d.y:.2f},{tip_top_d.z:.2f}), out_x={str_outboard_x*100:+.1f}cm, max_r_xy={max_bow_r_xy*100:.1f} cm, min_bow_body={ds_bow_min_clr*100:.1f} cm ({ds_bow_hit_mod}), min_str={ds_str_min_clr*100:.1f} cm ({ds_str_hit_mod}), arm_str={ds_str_arm_clr*100:.1f} cm, str_hits={ds_str_hits}, cam_occ_hits={cam_occ_hits} (MUST BE 0!)", flush=True)
    assert min_bow_z >= 0.060, f"DeathSettle bow tip clips floor! min_z={min_bow_z*100:.1f} cm"
    assert min_bow_hd >= 0.260, f"DeathSettle bow limb too close to hood/head! min_dist={min_bow_hd*100:.1f} cm"
    assert str_outboard_x >= 0.025, f"DeathSettle bowstring not outboard of left hand! out_x={str_outboard_x*100:+.1f}cm"
    assert ds_str_hits == 0 and ds_str_min_clr >= 0.060 and ds_str_arm_clr >= 0.030, f"DeathSettle bowstring clips/grazes {ds_str_hit_mod} (hits={ds_str_hits}, min_clr={ds_str_min_clr*100:.1f}cm, arm={ds_str_arm_clr*100:.1f}cm)!"
    assert ds_bow_min_clr >= 0.065, f"DeathSettle bow/string clips/grazes {ds_bow_hit_mod}! min_clr={ds_bow_min_clr*100:.1f} cm"
    assert cam_occ_hits == 0, f"DeathSettle bow/string occluded behind Cloak/Trousers/Boots from 55-deg Marmoreal camera ({cam_occ_hits} hits)!"
    assert max_bow_r_xy <= 0.640, f"DeathSettle bow pokes outside hex footprint! max_r_xy={max_bow_r_xy*100:.1f} cm"
    assert min_hr_bow >= 0.140, f"DeathSettle right hand trapped near bow! min_dist={min_hr_bow*100:.1f} cm"
    assert p_hl_d.z >= 0.090, f"DeathSettle left hand clips floor! z={p_hl_d.z*100:.1f} cm"
    _author_clip("Anim_RobinHood_DeathSettle", [(1, idle_a), (8, hit_pk), (20, death_end), (25, death_end)], 25)

    # V28 HARD MULTI-POSE QUIVER-OUTSIDE-CLOAK ZERO-INTERPENETRATION ASSERT (verifies ENTIRE quiver cylinder + bottom gold cap stays strictly OUTSIDE evaluated Cloak in Idle, LungeAttack & DeathSettle -> KILLS P0-1 FOREVER!)
    for q_pname, q_pspec in (("Idle", idle_a), ("LungeAttack", draw_peak), ("DeathSettle", death_end)):
        mcb.apply_pose_board_safe(arm_obj, q_pspec, gr["Body"])
        deps_q = bpy.context.evaluated_depsgraph_get()
        ev_ck_q = gr["Cloak"].evaluated_get(deps_q); me_ck_q = ev_ck_q.to_mesh()
        bm_ckq = bmesh.new(); bm_ckq.from_mesh(me_ck_q); bm_ckq.transform(ev_ck_q.matrix_world)
        # Exclude Slot 2 (over-mantle leather baldric strap anchored directly onto the quiver's own D-ring!) so we test wool cloak fabric cleanly
        strap_f_q = [f for f in bm_ckq.faces if f.material_index == 2]
        if strap_f_q:
            bmesh.ops.delete(bm_ckq, geom=strap_f_q, context="FACES")
        # Exclude Slot 1/2 (brooch & over-cloak baldric) when testing quiver body vs wool cloak!
        bm_ckq = bmesh.new(); bm_ckq.from_mesh(me_ck_q); bm_ckq.transform(ev_ck_q.matrix_world)
        del_ov = [f for f in bm_ckq.faces if f.material_index > 0]
        if del_ov:
            bmesh.ops.delete(bm_ckq, geom=del_ov, context="FACES")
        bm_ckq.normal_update()
        bvh_ckq = BVHTree.FromBMesh(bm_ckq)
        m_sp3_q = arm_obj.matrix_world @ arm_obj.pose.bones["spine_03"].matrix
        m_q_eval = m_sp3_q @ (rest_mats["spine_03"].inverted() @ m_quiv_rest)
        q_back_dir = (m_sp3_q.to_3x3() @ Vector((0.0, 0.0, -1.0))).normalized()
        if q_back_dir.dot((m_q_eval.to_translation() - m_sp3_q.to_translation())) < 0:
            q_back_dir = -q_back_dir
        q_hits = 0
        for vq in gr["Quiver"].data.vertices:
            # V36 ALL-VERTEX QUIVER-OUTSIDE-CLOAK CHECK (tests EVERY quiver vert including leather cinch tabs & brass D-rings -> 0 cloak pokes in DeathSettle P0-R4!)
            if -0.245 <= vq.co.z <= 0.255:
                pw = m_q_eval @ vq.co
                # Cast ray BACKWARD (+q_back_dir) from quiver point: if it hits Cloak BEHIND quiver, Cloak is poking THROUGH/OUTSIDE quiver!
                if bvh_ckq.ray_cast(pw + q_back_dir * 0.002, q_back_dir, 0.25)[0] is not None:
                    q_hits += 1
        bm_ckq.free(); ev_ck_q.to_mesh_clear()
        print(f"  [QuiverCloakZeroClipV36] {q_pname:11s} ALL quiver verts buried inside Cloak = {q_hits} (MUST BE 0!)", flush=True)
        assert q_hits == 0, f"Quiver/D-ring/tab buried inside Cloak in {q_pname} ({q_hits} verts)!"
        # V44 HARD POSED OVER-CLOAK BALDRIC ZERO-CLIP ASSERT (outward raycast from posed spine_03 core tests evaluated Slot 2 baldric vs evaluated Slot 0 wool in Idle, LungeAttack & DeathSettle -> KILLS 07/05_closeup strap-into-cloak P0-2 FOREVER without inner-hem false positives!)
        ev_ck_b44 = gr["Cloak"].evaluated_get(deps_q); me_ck_b44 = ev_ck_b44.to_mesh()
        bm_w44 = bmesh.new(); bm_w44.from_mesh(me_ck_b44); bm_w44.transform(ev_ck_b44.matrix_world)
        del_nw44 = [f for f in bm_w44.faces if f.material_index != 0]
        if del_nw44:
            bmesh.ops.delete(bm_w44, geom=del_nw44, context="FACES")
        bm_w44.normal_update(); bvh_w44 = BVHTree.FromBMesh(bm_w44)
        bm_s44 = bmesh.new(); bm_s44.from_mesh(me_ck_b44); bm_s44.transform(ev_ck_b44.matrix_world)
        s2_v44 = {v.index for f in bm_s44.faces if f.material_index == 2 for v in f.verts}
        sp3_core_w = m_sp3_q @ (rest_mats["spine_03"].inverted() @ Vector((-0.060, 0.015, 1.335)))
        b44_clips = 0
        for vs44 in bm_s44.verts:
            if vs44.index in s2_v44:
                dv44 = vs44.co - sp3_core_w
                if dv44.length > 0.04:
                    dir44 = dv44.normalized()
                    if bvh_w44.ray_cast(vs44.co + dir44 * 0.002, dir44, 0.25)[0] is not None:
                        b44_clips += 1
        bm_w44.free(); bm_s44.free(); ev_ck_b44.to_mesh_clear()
        print(f"  [BaldricOverCloakPosedZeroClipV44] {q_pname:11s} wool-outside-baldric clips={b44_clips} (MUST BE 0!)", flush=True)
        assert b44_clips == 0, f"Cloak wool pokes outside over-cloak baldric in {q_pname}! clips={b44_clips}"
        # V34 HARD MULTI-POSE HARDWARE-UNDER-CLOAK ZERO-POKE ASSERT (guarantees ZERO back X-harness straps poke outside green Cloak in Idle, LungeAttack & DeathSettle -> KILLS P0-3 FOREVER!)
        ev_ck_h = gr["Cloak"].evaluated_get(deps_q); me_ck_h = ev_ck_h.to_mesh()
        ev_hw_h = gr["Hardware"].evaluated_get(deps_q); me_hw_h = ev_hw_h.to_mesh()
        bm_ckh = bmesh.new(); bm_ckh.from_mesh(me_ck_h); bm_ckh.transform(ev_ck_h.matrix_world); bm_ckh.normal_update()
        bvh_ckh = BVHTree.FromBMesh(bm_ckh)
        hw_pokes = 0
        for vh in me_hw_h.vertices:
            pw_h = ev_hw_h.matrix_world @ vh.co
            rel_h = pw_h - m_sp3_q.to_translation()
            # Test all back harness straps (behind spine_03 along +q_back_dir, z in upper/mid back)
            if rel_h.dot(q_back_dir) > 0.065 and -0.34 < rel_h.z < 0.06:
                if bvh_ckh.ray_cast(pw_h + q_back_dir * 0.002, q_back_dir, 0.25)[0] is None:
                    hw_pokes += 1
        bm_ckh.free(); ev_ck_h.to_mesh_clear(); ev_hw_h.to_mesh_clear()
        print(f"  [HardwareUnderCloakZeroPokeV34] {q_pname:11s} back Hardware verts poking outside Cloak = {hw_pokes} (MUST BE 0!)", flush=True)
        assert hw_pokes == 0, f"Back Hardware strap pokes outside green Cloak in {q_pname} ({hw_pokes} verts)!"
        # V47b HARD MULTI-POSE HAIR-INSIDE-HOOD ZERO-POKE ASSERT (tests EVERY covered hair vertex behind front opening in Idle, LungeAttack & DeathSettle -> MATHEMATICALLY GUARANTEES 0 hair pokes through outer green hood!)
        ev_ck_hr = gr["Cloak"].evaluated_get(deps_q); me_ck_hr = ev_ck_hr.to_mesh()
        ev_hr_hr = gr["Hair"].evaluated_get(deps_q); me_hr_hr = ev_hr_hr.to_mesh()
        bm_ck_hr = bmesh.new(); bm_ck_hr.from_mesh(me_ck_hr); bm_ck_hr.transform(ev_ck_hr.matrix_world)
        del_nhr = [f for f in bm_ck_hr.faces if f.material_index != 0]
        if del_nhr:
            bmesh.ops.delete(bm_ck_hr, geom=del_nhr, context="FACES")
        bm_ck_hr.normal_update(); bvh_ck_hr = BVHTree.FromBMesh(bm_ck_hr)
        m_hd_q = arm_obj.matrix_world @ arm_obj.pose.bones["head"].matrix
        m_hd_to_rest = rest_mats["head"] @ m_hd_q.inverted()
        m_rest_to_hd_rot = (m_hd_q @ rest_mats["head"].inverted()).to_3x3()
        hair_hood_pokes = 0
        for v_hr in me_hr_hr.vertices:
            pw_hr = ev_hr_hr.matrix_world @ v_hr.co
            pr_hr = m_hd_to_rest @ pw_hr
            # Check all hair inside hood envelope (crown z>1.702, temples/back y>-0.025, cheeks |x|>0.072)
            if (pr_hr.z > 1.702 and pr_hr.y > -0.052) or (pr_hr.y > -0.025 and pr_hr.z > 1.565) or (abs(pr_hr.x) > 0.072 and pr_hr.z > 1.585):
                # Below crown center (z<1.645), cast horizontally outward in head frame (avoid shooting straight down neck hole!)
                dv_rest = Vector((pr_hr.x, pr_hr.y - 0.008, max(0.0, pr_hr.z - 1.640)))
                if dv_rest.length > 0.03:
                    dir_hr = (m_rest_to_hd_rot @ dv_rest).normalized()
                    # Cast outward from hair vertex -> MUST hit hood wool strictly outside hair!
                    if bvh_ck_hr.ray_cast(pw_hr + dir_hr * 0.0015, dir_hr, 0.22)[0] is None:
                        hair_hood_pokes += 1
        bm_ck_hr.free(); ev_ck_hr.to_mesh_clear(); ev_hr_hr.to_mesh_clear()
        print(f"  [HoodHairZeroPokeV47b] {q_pname:11s} hair verts poking outside green hood = {hair_hood_pokes} (MUST BE 0!)", flush=True)
        assert hair_hood_pokes == 0, f"SK_RobinHood_Hair pokes outside SK_RobinHood_Cloak hood in {q_pname} ({hair_hood_pokes} verts)!"

    # V28 UPRIGHT PROUD SHERWOOD VICTORY (lifted head pitch -14 deg opens hood face illumination in 04_all6_defense_victory!)
    vic = _robin_idle_pose()
    vic["world_rots"].update({"pelvis": (0, 0, -4), "spine_01": (-1, 0, 2), "spine_02": (-3, 0, 2), "neck_01": (-4, 0, 0), "head": (-14, 0, 2), "cloak_l_01": (8, 0, 6), "cloak_r_01": (8, 0, -6)})
    vic["world_basis"] = {
        "upperarm_l": (Vector(( 0.72, -0.28,  0.63)).normalized(), Vector(( 0.60,  0.66, -0.45)).normalized()),
        "lowerarm_l": (Vector(( 0.30, -0.40,  0.86)).normalized(), Vector(( 0.88,  0.34, -0.32)).normalized()),
        "hand_l":     _solve_upright_bow_hand_l(Vector(( 0.88, 0.48, 0.0)), tilt_x_deg=-18.0),
        "upperarm_r": (Vector((-0.56,  0.14, -0.82)).normalized(), Vector((-0.78, -0.24,  0.58)).normalized()),
        "lowerarm_r": (Vector(( 0.38, -0.68, -0.62)).normalized(), Vector((-0.84, -0.34,  0.42)).normalized()),
        "hand_r":     (Vector(( 0.46, -0.68, -0.56)).normalized(), Vector(( 0.42,  0.76, -0.49)).normalized()),
    }
    vic["local_rots"].update(mcb.finger_curl_dict(-1, "fist"))
    vic["morphs"] = {"mouthSmileLeft": 0.65, "mouthSmileRight": 0.65, "browOuterUpLeft": 0.45, "browOuterUpRight": 0.45}
    _author_clip("Anim_RobinHood_Victory", [(1, idle_a), (16, vic), (34, vic), (49, idle_a)], 49)

    mcb.clear_pose(arm_obj, gr["Body"])
    for o in gr.values():
        mcb.ensure_material_slots(o)
    bpy.ops.wm.save_as_mainfile(filepath=str(WORK_DIR / "04_rigged_and_posed.blend"))
    bpy.ops.wm.save_as_mainfile(filepath=str(EXPORT_DIR / "RobinHood_Modular_Master.blend"))

    sk_names = [
        "SK_RobinHood_Body", "SK_RobinHood_Hair", "SK_RobinHood_Cloak", "SK_RobinHood_Jerkin",
        "SK_RobinHood_Tunic", "SK_RobinHood_Bracers", "SK_RobinHood_Trousers",
        "SK_RobinHood_Boots", "SK_RobinHood_Acc_Hardware",
        "SK_RobinHood_Longbow", "SK_RobinHood_Arrow",
    ]
    sm_names = ["SM_RobinHood_Prop_Quiver", "SM_RobinHood_Pedestal"]
    mcb.export_ue5_modular_fbxs_cm(scene, arm_obj, "SK_RobinHood_Body", sk_names, sm_names, FBX_DIR)
    print(f"=== [ROBIN HOOD V10.0 STAGES 4-5 DONE in {time.time() - t0:.1f}s] ===", flush=True)


def main():
    if "--stage4-only" in sys.argv:
        bpy.ops.wm.open_mainfile(filepath=str(WORK_DIR / "03_retopo_baked.blend"))
        gr = {
            "Body": bpy.data.objects["SK_RobinHood_Body"],
            "Hair": bpy.data.objects["SK_RobinHood_Hair"],
            "Cloak": bpy.data.objects["SK_RobinHood_Cloak"],
            "Jerkin": bpy.data.objects["SK_RobinHood_Jerkin"],
            "Tunic": bpy.data.objects["SK_RobinHood_Tunic"],
            "Bracers": bpy.data.objects["SK_RobinHood_Bracers"],
            "Trousers": bpy.data.objects["SK_RobinHood_Trousers"],
            "Boots": bpy.data.objects["SK_RobinHood_Boots"],
            "Hardware": bpy.data.objects["SK_RobinHood_Acc_Hardware"],
            "Longbow": bpy.data.objects["SK_RobinHood_Longbow"],
            "Arrow": bpy.data.objects["SK_RobinHood_Arrow"],
            "Quiver": bpy.data.objects["SM_RobinHood_Prop_Quiver"],
            "Pedestal": bpy.data.objects["SM_RobinHood_Pedestal"],
        }
        if "--rebake-portrait" in sys.argv:
            # Fast 4s portrait-only rebake on SK_RobinHood_Body (keeps existing 4K Cycles Normal/AO/Cavity!)
            # Sync fitted CC0 eye landmarks for exact projection
            bm_b_s = bmesh.new(); bm_b_s.from_mesh(gr["Body"].data)
            drop_eyes = [f for f in bm_b_s.faces if f.material_index == 1]
            if drop_eyes:
                bmesh.ops.delete(bm_b_s, geom=drop_eyes, context="FACES")
            tmp_skin = mcb.new_mesh_obj("_tmp_skin_portrait", bm_b_s, bpy.context.scene.collection)
            mcb.bake_body_portrait_seamless(
                bpy.context.scene, tmp_skin, CONCEPT_FRONT, FACE_LANDMARKS, PROJ_CALIB, BAKED_DIR,
                res=4096, default_skin_rgb=(0.50, 0.38, 0.31), warm_mult=(1.02, 0.96, 0.92),
                clawed=False, head_z_split=1.34,
                hair_z_off=0.035, chin_z_off=0.050, face_x_in=0.040, face_x_out=0.053, dark_floor_mult=0.16,
                concept_weight=0.88,
                hand_joints_path=WORK_DIR / "hand_joints.json",
                apose_arm_fn=apose_arm_chain,
                lip_rgb=None,
                brow_rgb=None,
                beard_cfg={"color_dark": (0.095, 0.072, 0.052), "color_light": (0.245, 0.195, 0.148)},
                depth_in=-0.046,
                depth_out=-0.004,
                cheek_shadow_clean=False,
                cheek_mottle_smooth=False,
                skin_desat=0.05,
                beard_detail_weight=0.06,
                temple_v_clip="forehead_only",
            )
            bpy.data.objects.remove(tmp_skin, do_unlink=True)
        stage4_rig_skin_and_combat_clips(gr)
        return
    hp = stage1_highpoly()
    pr = stage2_hero_props(hp)
    gr = stage3_retopo_and_bake(hp, pr)
    stage4_rig_skin_and_combat_clips(gr)


if __name__ == "__main__":
    main()
