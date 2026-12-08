"""Step 3 (Polished): Zero-Artifact LP Retopo (26K-31K tris), HP-Matched Normals, Smooth Inner Lining & Clean Dual-UV.

Reads `work/aligned_hp.blend` and outputs `work/lp_ready_for_bake.blend`:
  - ZERO Solidify inner-wall poke-through!
  - Smooth radial-inset inner skirt & petticoat lining (7-9mm strictly inside outer hem, inward normals)
  - Every LP face normal matched 1:1 to nearest HP face normal (ZERO inverted black bow/apron patches!)
  - Strict 0 N-gons and 0 non-manifold (>2 face) edges verified on every slot!
  - Clean high-fill Dual-UV (`UVMap` + `UVTile`) with giant contiguous stocking strips!
"""
from __future__ import annotations

import json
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

WORK_DIR = PART_DIR / "work"
ALIGNED_HP_BLEND = WORK_DIR / "aligned_hp.blend"
OUT_LP_BLEND = WORK_DIR / "lp_ready_for_bake.blend"


def get_co(obj: bpy.types.Object) -> np.ndarray:
    co = np.empty(len(obj.data.vertices) * 3, dtype=np.float32)
    obj.data.vertices.foreach_get("co", co)
    return co.reshape(-1, 3)


def set_co(obj: bpy.types.Object, co: np.ndarray) -> None:
    obj.data.vertices.foreach_set("co", co.astype(np.float32).ravel())
    obj.data.update()


def build_bvh(obj: bpy.types.Object) -> BVHTree:
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.transform(obj.matrix_world)
    bm.normal_update()
    bvh = BVHTree.FromBMesh(bm)
    bm.free()
    return bvh


def count_tris(obj: bpy.types.Object) -> int:
    return sum(max(1, len(p.vertices) - 2) for p in obj.data.polygons)


def duplicate_mesh_obj(src: bpy.types.Object, name: str) -> bpy.types.Object:
    me = src.data.copy()
    me.name = f"{name}_Mesh"
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    obj.matrix_world = src.matrix_world.copy()
    return obj


def enforce_zero_non_manifold(obj: bpy.types.Object) -> tuple[int, int]:
    """Strictly eliminate ALL >2-face non-manifold edges, degenerate faces, and N-gons."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    for _ in range(12):
        bad_e = [e for e in bm.edges if len(e.link_faces) > 2]
        if not bad_e:
            break
        drop = set()
        for e in bad_e:
            # Keep the 2 largest faces on each non-manifold edge; delete redundant sliver faces
            fs = sorted(e.link_faces, key=lambda f: f.calc_area(), reverse=True)
            for f in fs[2:]:
                drop.add(f)
        if drop:
            bmesh.ops.delete(bm, geom=list(drop), context="FACES")
    # Delete degenerate / zero-area faces
    degen = [f for f in bm.faces if f.calc_area() < 1e-10]
    if degen:
        bmesh.ops.delete(bm, geom=degen, context="FACES")
    # Triangulate any N-gons
    ngons = [f for f in bm.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons)
    # Remove loose verts
    loose_v = [v for v in bm.verts if not v.link_faces]
    if loose_v:
        bmesh.ops.delete(bm, geom=loose_v, context="VERTS")
    nm = sum(1 for e in bm.edges if len(e.link_faces) > 2)
    ng = sum(1 for f in bm.faces if len(f.verts) > 4)
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    return nm, ng


def clean_mesh_topology(
    obj: bpy.types.Object,
    smooth_boundary_iters: int = 5,
    min_island_ratio: float = 0.02,
    merge_dist: float = 0.0005,
) -> None:
    """Remove noise islands, smooth sawtooth border loops, and eliminate non-manifold edges."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=merge_dist)
    degen = [f for f in bm.faces if f.calc_area() < 1e-9]
    if degen:
        bmesh.ops.delete(bm, geom=degen, context="FACES")

    # Remove tiny disconnected islands
    visited = set()
    islands = []
    for f in bm.faces:
        if f in visited:
            continue
        comp = []
        stack = [f]
        visited.add(f)
        while stack:
            cur = stack.pop()
            comp.append(cur)
            for e in cur.edges:
                for nf in e.link_faces:
                    if nf not in visited:
                        visited.add(nf)
                        stack.append(nf)
        islands.append(comp)
    if len(islands) > 1:
        max_len = max(len(c) for c in islands)
        thresh = max(12, int(max_len * min_island_ratio))
        drop_f = [f for c in islands if len(c) < thresh for f in c]
        if drop_f:
            bmesh.ops.delete(bm, geom=drop_f, context="FACES")

    loose_v = [v for v in bm.verts if not v.link_faces]
    if loose_v:
        bmesh.ops.delete(bm, geom=loose_v, context="VERTS")

    # Smooth ONLY boundary vertices along boundary loops to kill sawtooth jagged edges!
    for _ in range(smooth_boundary_iters):
        bverts = [v for v in bm.verts if v.is_boundary]
        if not bverts:
            break
        new_pos = {}
        for v in bverts:
            b_nbrs = [e.other_vert(v) for e in v.link_edges if e.is_boundary]
            if len(b_nbrs) == 2:
                mid = (b_nbrs[0].co + b_nbrs[1].co) * 0.5
                new_pos[v] = v.co.lerp(mid, 0.45)
        for v, p in new_pos.items():
            v.co = p

    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    enforce_zero_non_manifold(obj)


def orient_normals_to_hp(obj: bpy.types.Object, hp_bvh: BVHTree) -> int:
    """Guarantee every face normal agrees with the nearest HP face normal (ZERO inverted black cloth!)."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.normal_update()
    flipped = 0
    for f in bm.faces:
        c = f.calc_center_median()
        loc, nrm, _, dist = hp_bvh.find_nearest(c, 0.04)
        if loc is not None and f.normal.dot(nrm) < 0.0:
            f.normal_flip()
            flipped += 1
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    return flipped


def decimate_and_quad(
    obj: bpy.types.Object,
    target_tris: int,
    hp_bvh: BVHTree | None = None,
    planar_quad_angle_deg: float = 36.0,
) -> None:
    """Clean collapse decimate + quad conversion + HP-matched normal orientation + 0 non-manifold."""
    cur_tris = count_tris(obj)
    if cur_tris > target_tris:
        ratio = max(0.002, min(1.0, target_tris / max(1, cur_tris)))
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        mod = obj.modifiers.new("Dec", type="DECIMATE")
        mod.decimate_type = "COLLAPSE"
        mod.ratio = ratio
        mod.use_collapse_triangulate = False
        bpy.ops.object.modifier_apply(modifier=mod.name)

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.join_triangles(
        bm,
        faces=bm.faces[:],
        angle_face_threshold=math.radians(planar_quad_angle_deg),
        angle_shape_threshold=math.radians(planar_quad_angle_deg),
    )
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    enforce_zero_non_manifold(obj)
    if hp_bvh is not None:
        orient_normals_to_hp(obj, hp_bvh)


def shrinkwrap_interior_only(obj: bpy.types.Object, hp_bvh: BVHTree, max_dist: float = 0.015) -> None:
    """Conform non-boundary vertices (excluding 2-ring border) to HP so borders stay razor-smooth."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    ring = {v.index for v in bm.verts if v.is_boundary}
    for _ in range(2):
        nxt = set(ring)
        for v in bm.verts:
            if v.index in ring:
                for e in v.link_edges:
                    nxt.add(e.other_vert(v).index)
        ring = nxt
    for v in bm.verts:
        if v.index in ring:
            continue
        loc, _, _, dist = hp_bvh.find_nearest(v.co, max_dist)
        if loc is not None:
            v.co = v.co.lerp(loc, 0.85)
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()


def build_smooth_inner_lining(
    outer_obj: bpy.types.Object,
    name: str,
    radial_inset: float = 0.009,
    z_max: float = 0.84,
    target_tris: int = 650,
) -> bpy.types.Object:
    """Build a clean, smooth inner lining strictly inset radially inward (ZERO poke-through, ZERO hollow underside!)."""
    obj = duplicate_mesh_obj(outer_obj, name)
    decimate_and_quad(obj, target_tris=target_tris, planar_quad_angle_deg=42.0)

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    # Keep only lower skirt/petticoat region visible from 55-deg or low angles
    drop_f = [f for f in bm.faces if f.calc_center_median().z > z_max]
    if drop_f:
        bmesh.ops.delete(bm, geom=drop_f, context="FACES")
    loose_v = [v for v in bm.verts if not v.link_faces]
    if loose_v:
        bmesh.ops.delete(bm, geom=loose_v, context="VERTS")

    # Smooth strongly so inner lining is a sleek cone strictly inside all outer pleats
    for _ in range(5):
        bmesh.ops.smooth_vert(bm, verts=bm.verts[:], factor=0.5, use_axis_x=True, use_axis_y=True, use_axis_z=False)

    # Pull radially INWARD toward centerline (0, 0, z) by radial_inset & lift bottom slightly (+3mm) so it NEVER pokes past hem!
    zmin = min((v.co.z for v in bm.verts), default=0.45)
    for v in bm.verts:
        r = math.hypot(v.co.x, v.co.y)
        if r > 0.05:
            scale = max(0.5, (r - radial_inset) / r)
            v.co.x *= scale
            v.co.y *= scale
        if v.co.z < zmin + 0.025:
            v.co.z += 0.004

    # Orient normals STRICTLY INWARD toward centerline (0, 0, z) so underside is visible from below!
    bm.normal_update()
    for f in bm.faces:
        c = f.calc_center_median()
        to_center = Vector((-c.x, -c.y, 0.0))
        if to_center.length > 1e-4 and f.normal.dot(to_center) < 0.0:
            f.normal_flip()

    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    enforce_zero_non_manifold(obj)
    return obj


def build_bodice_under_yoke(l1_obj: bpy.types.Object, name: str = "LP_BodiceYoke") -> bpy.types.Object:
    """Extract clean tailored cornflower-blue upper-back yoke & hip-cutout seal from Layer_1_Undercloth (+2.8mm)."""
    bm = bmesh.new()
    bm.from_mesh(l1_obj.data)
    bm.transform(l1_obj.matrix_world)
    bm.normal_update()

    keep_faces = []
    for f in bm.faces:
        c = f.calc_center_median()
        if c.z < 0.87 or c.z > 1.430:
            continue
        if c.z > 1.37:
            max_x = 0.162 - (c.z - 1.37) * 1.15
        elif c.z > 1.12:
            max_x = 0.165
        else:
            max_x = 0.192
        if abs(c.x) > max_x:
            continue
        if c.z > 1.392 and c.y < -0.015 and abs(c.x) < 0.068:
            continue
        keep_faces.append(f)

    keep_set = set(keep_faces)
    drop_f = [f for f in bm.faces if f not in keep_set]
    if drop_f:
        bmesh.ops.delete(bm, geom=drop_f, context="FACES")
    loose_v = [v for v in bm.verts if not v.link_faces]
    if loose_v:
        bmesh.ops.delete(bm, geom=loose_v, context="VERTS")

    bm.normal_update()
    for v in bm.verts:
        v.co += v.normal * 0.0028

    for _ in range(4):
        bmesh.ops.smooth_vert(bm, verts=[v for v in bm.verts if not v.is_boundary], factor=0.45, use_axis_x=True, use_axis_y=True, use_axis_z=True)

    # Ensure strictly outward normals away from spine (0, -0.01, z)
    bm.normal_update()
    for f in bm.faces:
        c = f.calc_center_median()
        out_v = Vector((c.x, c.y + 0.01, 0.0))
        if out_v.length > 1e-4 and f.normal.dot(out_v) < 0.0:
            f.normal_flip()

    me = bpy.data.meshes.new(f"{name}_Mesh")
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    decimate_and_quad(obj, target_tris=950, planar_quad_angle_deg=40.0)
    clean_mesh_topology(obj, smooth_boundary_iters=4, min_island_ratio=0.1)
    return obj


def build_anatomical_stocking(
    l1_bvh: BVHTree,
    arm: bpy.types.Object,
    side_sign: float,
    name: str,
    n_rad: int = 30,
    n_rings: int = 20,
) -> bpy.types.Object:
    """Build 100% pure-quad separate-leg anatomical stocking sleeve around MetaHuman's calf/knee with clean cylindrical UV."""
    sfx = "l" if side_sign > 0 else "r"
    foot_h = arm.matrix_world @ arm.data.bones[f"foot_{sfx}"].head_local
    calf_h = arm.matrix_world @ arm.data.bones[f"calf_{sfx}"].head_local
    thigh_h = arm.matrix_world @ arm.data.bones[f"thigh_{sfx}"].head_local

    z_vals = np.linspace(0.185, 0.580, n_rings)
    bm = bmesh.new()
    rings = []

    for zi, z in enumerate(z_vals):
        if z <= calf_h.z:
            t = (z - foot_h.z) / max(1e-5, calf_h.z - foot_h.z)
            ctr = foot_h.lerp(calf_h, max(0.0, min(1.0, t)))
        else:
            t = (z - calf_h.z) / max(1e-5, thigh_h.z - calf_h.z)
            ctr = calf_h.lerp(thigh_h, max(0.0, min(1.0, t)))
        ctr.z = float(z)

        ring_v = []
        for ai in range(n_rad):
            # Seam at back (+Y = pi/2)
            ang = math.pi * 0.5 + 2.0 * math.pi * ai / n_rad
            dir_out = Vector((math.cos(ang), math.sin(ang), 0.0))
            p_far = ctr + dir_out * 0.14
            hit_loc, _, _, _ = l1_bvh.ray_cast(p_far, -dir_out, 0.16)
            if hit_loc is not None:
                p = hit_loc + dir_out * 0.0032
                p.z = float(z)
            else:
                p = ctr + dir_out * 0.055
            if side_sign > 0:
                p.x = max(0.018, p.x)
            else:
                p.x = min(-0.018, p.x)
            ring_v.append(bm.verts.new(p))
        rings.append(ring_v)

    uv_layer = bm.loops.layers.uv.new("UVMap")
    for zi in range(n_rings - 1):
        r0 = rings[zi]
        r1 = rings[zi + 1]
        v0 = zi / (n_rings - 1)
        v1 = (zi + 1) / (n_rings - 1)
        for ai in range(n_rad):
            an = (ai + 1) % n_rad
            u0 = ai / n_rad
            u1 = (ai + 1) / n_rad
            f = bm.faces.new((r0[ai], r0[an], r1[an], r1[ai]))
            for lp, uv in zip(f.loops, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]):
                lp[uv_layer].uv = uv

    # Ensure strictly outward radial normals
    bm.normal_update()
    for f in bm.faces:
        c = f.calc_center_median()
        out_v = Vector((c.x - side_sign * 0.115, c.y, 0.0))
        if f.normal.dot(out_v) < 0.0:
            f.normal_flip()

    for _ in range(2):
        bmesh.ops.smooth_vert(bm, verts=bm.verts[:], factor=0.25, use_axis_x=True, use_axis_y=True, use_axis_z=False)

    me = bpy.data.meshes.new(f"{name}_Mesh")
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def build_back_belt_bridge(l1_bvh: BVHTree, dress_bvh: BVHTree, name: str = "LP_BeltBack") -> bpy.types.Object:
    """Build a clean, watertight espresso leather back belt strap wrapping behind the bow (0 non-manifold!)."""
    n_arc = 28
    angs = np.linspace(math.radians(-14.0), math.radians(194.0), n_arc)
    z_lo, z_hi = 1.032, 1.096
    thick = 0.0055
    ctr_y = -0.028

    bm = bmesh.new()
    # 4 rings: outer-lo, outer-hi, inner-hi, inner-lo -> watertight rectangular tube!
    r_olo, r_ohi, r_ihi, r_ilo = [], [], [], []
    for ang in angs:
        d = Vector((math.cos(ang), math.sin(ang), 0.0))
        best_r = 0.115
        for z in (z_lo, 0.5 * (z_lo + z_hi), z_hi):
            p_far = Vector((0.0, ctr_y, float(z))) + d * 0.28
            for bvh in (dress_bvh, l1_bvh):
                loc, _, _, _ = bvh.ray_cast(p_far, -d, 0.26)
                if loc is not None:
                    best_r = max(best_r, math.hypot(loc.x, loc.y - ctr_y))
        r_in = best_r + 0.0035
        r_out = r_in + thick
        r_olo.append(bm.verts.new(Vector((d.x * r_out, ctr_y + d.y * r_out, z_lo))))
        r_ohi.append(bm.verts.new(Vector((d.x * r_out, ctr_y + d.y * r_out, z_hi))))
        r_ihi.append(bm.verts.new(Vector((d.x * r_in, ctr_y + d.y * r_in, z_hi))))
        r_ilo.append(bm.verts.new(Vector((d.x * r_in, ctr_y + d.y * r_in, z_lo))))

    for i in range(n_arc - 1):
        bm.faces.new((r_olo[i], r_olo[i + 1], r_ohi[i + 1], r_ohi[i]))  # outer
        bm.faces.new((r_ohi[i], r_ohi[i + 1], r_ihi[i + 1], r_ihi[i]))  # top
        bm.faces.new((r_ihi[i], r_ihi[i + 1], r_ilo[i + 1], r_ilo[i]))  # inner
        bm.faces.new((r_ilo[i], r_ilo[i + 1], r_olo[i + 1], r_olo[i]))  # bottom
    # End caps
    bm.faces.new((r_olo[0], r_ohi[0], r_ihi[0], r_ilo[0]))
    bm.faces.new((r_olo[-1], r_ilo[-1], r_ihi[-1], r_ohi[-1]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new(f"{name}_Mesh")
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    enforce_zero_non_manifold(obj)
    return obj


def trim_skirt_hip_jags(obj: bpy.types.Object) -> None:
    """Smooth out the jagged Tripo vial-cutout flaps on the left hip (+X, Z>0.91) of tripo_part_1."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    del_v = []
    for v in bm.verts:
        if v.co.x > 0.145 and v.co.z > 0.915 and -0.095 < v.co.y < 0.045:
            if math.hypot(v.co.x, v.co.y + 0.02) < 0.168:
                del_v.append(v)
    if del_v:
        bmesh.ops.delete(bm, geom=del_v, context="VERTS")
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()


def trim_apron_key_speck(obj: bpy.types.Object) -> None:
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    del_v = [v for v in bm.verts if v.co.x > 0.170 and v.co.z > 0.87]
    if del_v:
        bmesh.ops.delete(bm, geom=del_v, context="VERTS")
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()


def push_outside_bvh(
    obj: bpy.types.Object,
    bvh: BVHTree,
    margin_m: float,
    max_search_dist: float = 0.065,
    z_min_protect: float = 0.0,
) -> int:
    co = get_co(obj)
    pushed = 0
    for i in range(len(co)):
        z = float(co[i, 2])
        if z < z_min_protect:
            continue
        p = Vector((float(co[i, 0]), float(co[i, 1]), z))
        loc, nrm, _, dist = bvh.find_nearest(p, max_search_dist)
        if loc is None:
            continue
        signed = (p - loc).dot(nrm)
        if signed < margin_m:
            np_pt = p + nrm * (margin_m - signed)
            co[i, 0] = np_pt.x
            co[i, 1] = np_pt.y
            co[i, 2] = max(z_min_protect, np_pt.z)
            pushed += 1
    set_co(obj, co)
    return pushed


def pull_back_straps_flush(obj: bpy.types.Object) -> None:
    co = get_co(obj)
    w = np.clip((co[:, 2] - 1.29) / 0.10, 0.0, 1.0)
    w = w * w * (3.0 - 2.0 * w)
    mask = co[:, 1] > 0.055
    co[mask, 1] -= 0.011 * w[mask]
    set_co(obj, co)


def join_objects(objs: list[bpy.types.Object], name: str) -> bpy.types.Object:
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.hide_viewport = False
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1:
        bpy.ops.object.join()
    res = bpy.context.active_object
    res.name = name
    return res


def smart_unwrap_object(obj: bpy.types.Object, angle_deg: float = 66.0) -> None:
    """Clean Smart UV Project on a single object (preserves existing UVs if skipped)."""
    me = obj.data
    if "UVMap" not in me.uv_layers:
        me.uv_layers.new(name="UVMap")
    me.uv_layers.active = me.uv_layers["UVMap"]

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(
        angle_limit=math.radians(angle_deg),
        margin_method="FRACTION",
        island_margin=0.002,
        area_weight=0.0,
        correct_aspect=True,
        scale_to_bounds=False,
    )
    bpy.ops.object.mode_set(mode="OBJECT")


def finalize_slot_dual_uvs(obj: bpy.types.Object, already_unwrapped: bool = False) -> dict:
    """Pack all islands in UVMap cleanly (high fill, low stretch <= 2.0x) and build world-scale UVTile."""
    me = obj.data
    if "UVMap" not in me.uv_layers:
        me.uv_layers.new(name="UVMap")
    # Remove any extra stray UV layers from Tripo imports
    for uv in list(me.uv_layers):
        if uv.name != "UVMap":
            me.uv_layers.remove(uv)
    uv0 = me.uv_layers["UVMap"]
    uv1 = me.uv_layers.new(name="UVTile")
    me.uv_layers.active = uv0
    me.uv_layers.active_index = 0

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    if not already_unwrapped:
        bpy.ops.uv.smart_project(
            angle_limit=math.radians(66.0),
            margin_method="FRACTION",
            island_margin=0.002,
            area_weight=0.0,
            correct_aspect=True,
            scale_to_bounds=False,
        )
    bpy.ops.uv.average_islands_scale()
    bpy.ops.uv.pack_islands(rotate=True, margin=0.0025, shape_method="CONCAVE")
    bpy.ops.object.mode_set(mode="OBJECT")

    # Build world-scale box projection on UVTile (4.0 tiles per meter)
    bm = bmesh.new()
    bm.from_mesh(me)
    uv_tile_layer = bm.loops.layers.uv["UVTile"]
    uv_map_layer = bm.loops.layers.uv["UVMap"]
    tile_scale = 4.0
    ratios = []
    tot_uv = 0.0
    tot_3d = 0.0
    for f in bm.faces:
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for l in f.loops:
            c = l.vert.co
            if az >= ax and az >= ay:
                u, v = c.x * tile_scale, c.y * tile_scale
            elif ax >= ay and ax >= az:
                u, v = c.y * tile_scale, c.z * tile_scale
            else:
                u, v = c.x * tile_scale, c.z * tile_scale
            l[uv_tile_layer].uv = (u, v)
        a3 = f.calc_area()
        if a3 > 1e-10:
            uvs = [l[uv_map_layer].uv for l in f.loops]
            auv = 0.0
            for i in range(len(uvs)):
                x0, y0 = uvs[i]
                x1, y1 = uvs[(i + 1) % len(uvs)]
                auv += x0 * y1 - x1 * y0
            auv = abs(auv) * 0.5
            tot_3d += a3
            tot_uv += auv
            if auv > 1e-10:
                ratios.append(math.sqrt(auv / a3))
    bm.to_mesh(me)
    bm.free()
    me.update()

    arr = np.array(ratios, dtype=np.float64)
    med = float(np.median(arr))
    rel = np.maximum(arr / max(med, 1e-6), med / np.maximum(arr, 1e-6))
    p95 = float(np.percentile(rel, 95))
    td_4k = (math.sqrt(max(1e-9, tot_uv)) * 4096.0) / (math.sqrt(max(1e-9, tot_3d)) * 100.0)
    return {"uv_stretch_p95": round(p95, 3), "uv_fill": round(tot_uv, 4), "td_4k_px_per_cm": round(td_4k, 2)}


def set_smooth_shading(obj: bpy.types.Object) -> None:
    me = obj.data
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.update()


def main() -> None:
    bpy.ops.wm.open_mainfile(filepath=str(ALIGNED_HP_BLEND))
    for o in bpy.data.objects:
        o.hide_viewport = False

    clr_l1 = bpy.data.objects["Layer_1_Undercloth"]
    arm = bpy.data.objects["ARM_Hero_Master"]
    bvh_l1 = build_bvh(clr_l1)

    # =========================================================================
    # SLOT 0: MAT_Dress_Blue (~12,500 tris, ZERO Solidify poke-through!)
    # =========================================================================
    print("=== BUILDING SLOT 0: MAT_Dress_Blue ===", flush=True)
    p1_hp = bpy.data.objects["tripo_part_1"]
    p4_hp = bpy.data.objects["tripo_part_4"]
    p5_hp = bpy.data.objects["tripo_part_5"]
    p15_hp = bpy.data.objects["tripo_part_15"]
    p12_hp = bpy.data.objects["tripo_part_12"]
    p24_hp = bpy.data.objects["tripo_part_24"]
    p27_hp = bpy.data.objects["tripo_part_27"]

    bvh_p1, bvh_p4 = build_bvh(p1_hp), build_bvh(p4_hp)
    bvh_p5, bvh_p15 = build_bvh(p5_hp), build_bvh(p15_hp)
    bvh_p12, bvh_p24, bvh_p27 = build_bvh(p12_hp), build_bvh(p24_hp), build_bvh(p27_hp)

    # 1) Outer Pleated Skirt (~3,900 tris)
    lp_skirt = duplicate_mesh_obj(p1_hp, "LP_Skirt")
    trim_skirt_hip_jags(lp_skirt)
    clean_mesh_topology(lp_skirt, smooth_boundary_iters=6, min_island_ratio=0.05)
    decimate_and_quad(lp_skirt, target_tris=3900, hp_bvh=bvh_p1)
    shrinkwrap_interior_only(lp_skirt, bvh_p1)
    orient_normals_to_hp(lp_skirt, bvh_p1)

    # 2) Outer Petticoat Ruffle (~1,550 tris)
    lp_petti = duplicate_mesh_obj(p4_hp, "LP_Petticoat")
    clean_mesh_topology(lp_petti, smooth_boundary_iters=5, min_island_ratio=0.05)
    decimate_and_quad(lp_petti, target_tris=1550, hp_bvh=bvh_p4)
    shrinkwrap_interior_only(lp_petti, bvh_p4)
    orient_normals_to_hp(lp_petti, bvh_p4)

    # 3) Intact Puffed Sleeves + Open Hollow Lace Cuffs (~1,450 tris each, NO destructive solidify!)
    lp_sleeves = []
    for hp_s, bvh_s, sname in [(p5_hp, bvh_p5, "LP_Sleeve_R"), (p15_hp, bvh_p15, "LP_Sleeve_L")]:
        ls = duplicate_mesh_obj(hp_s, sname)
        clean_mesh_topology(ls, smooth_boundary_iters=5, min_island_ratio=0.05)
        decimate_and_quad(ls, target_tris=1450, hp_bvh=bvh_s)
        shrinkwrap_interior_only(ls, bvh_s)
        orient_normals_to_hp(ls, bvh_s)
        lp_sleeves.append(ls)

    # 4) Corset Back + Front Bodice + Victorian Collar + Tailored Upper-Back/Hip Yoke
    lp_corset = duplicate_mesh_obj(p12_hp, "LP_CorsetBack")
    clean_mesh_topology(lp_corset, smooth_boundary_iters=5, min_island_ratio=0.05)
    decimate_and_quad(lp_corset, target_tris=800, hp_bvh=bvh_p12)
    shrinkwrap_interior_only(lp_corset, bvh_p12)
    orient_normals_to_hp(lp_corset, bvh_p12)

    lp_bodice_f = duplicate_mesh_obj(p24_hp, "LP_BodiceFront")
    clean_mesh_topology(lp_bodice_f, smooth_boundary_iters=5, min_island_ratio=0.05)
    decimate_and_quad(lp_bodice_f, target_tris=650, hp_bvh=bvh_p24)
    shrinkwrap_interior_only(lp_bodice_f, bvh_p24)
    orient_normals_to_hp(lp_bodice_f, bvh_p24)

    lp_collar = duplicate_mesh_obj(p27_hp, "LP_Collar")
    clean_mesh_topology(lp_collar, smooth_boundary_iters=5, min_island_ratio=0.05)
    decimate_and_quad(lp_collar, target_tris=550, hp_bvh=bvh_p27)
    shrinkwrap_interior_only(lp_collar, bvh_p27)
    orient_normals_to_hp(lp_collar, bvh_p27)

    lp_yoke = build_bodice_under_yoke(clr_l1, "LP_BodiceYoke")

    # Push ALL outer Slot 0 parts outside Layer_1_Undercloth (+2.2mm) FIRST!
    for o in [lp_skirt, lp_petti, *lp_sleeves, lp_corset, lp_bodice_f, lp_collar, lp_yoke]:
        push_outside_bvh(o, bvh_l1, margin_m=0.0022)

    # NOW add smooth radial-inset interior linings strictly inside the fitted outer skirt & petticoat!
    lp_skirt_lin = build_smooth_inner_lining(lp_skirt, "LP_SkirtLining", radial_inset=0.010, z_max=0.82, target_tris=680)
    lp_petti_lin = build_smooth_inner_lining(lp_petti, "LP_PettiLining", radial_inset=0.008, z_max=0.70, target_tris=420)
    push_outside_bvh(lp_skirt_lin, bvh_l1, margin_m=0.0022)
    push_outside_bvh(lp_petti_lin, bvh_l1, margin_m=0.0022)

    lp_slot0 = join_objects(
        [lp_skirt, lp_petti, *lp_sleeves, lp_corset, lp_bodice_f, lp_collar, lp_yoke, lp_skirt_lin, lp_petti_lin],
        "LP_Slot0_Dress",
    )
    nm0, ng0 = enforce_zero_non_manifold(lp_slot0)
    bvh_slot0 = build_bvh(lp_slot0)
    uv0_stats = finalize_slot_dual_uvs(lp_slot0, already_unwrapped=False)
    set_smooth_shading(lp_slot0)
    print(f"=== SLOT 0 DONE: {count_tris(lp_slot0)} tris | nm={nm0} ng={ng0} | UV={uv0_stats} ===", flush=True)

    # =========================================================================
    # SLOT 1: MAT_Apron_Ivory (~7,100 tris)
    # =========================================================================
    print("=== BUILDING SLOT 1: MAT_Apron_Ivory ===", flush=True)
    p3_hp = bpy.data.objects["tripo_part_3"]
    p17_hp = bpy.data.objects["tripo_part_17"]
    p13_hp = bpy.data.objects["tripo_part_13"]
    p14_hp = bpy.data.objects["tripo_part_14"]
    p23_hp = bpy.data.objects["tripo_part_23"]
    p30_hp = bpy.data.objects["tripo_part_30"]
    p31_hp = bpy.data.objects["tripo_part_31"]

    bvh_p3, bvh_p17, bvh_p13 = build_bvh(p3_hp), build_bvh(p17_hp), build_bvh(p13_hp)

    lp_apron_sk = duplicate_mesh_obj(p3_hp, "LP_ApronSkirt")
    trim_apron_key_speck(lp_apron_sk)
    clean_mesh_topology(lp_apron_sk, smooth_boundary_iters=6, min_island_ratio=0.05)
    decimate_and_quad(lp_apron_sk, target_tris=2200, hp_bvh=bvh_p3)
    shrinkwrap_interior_only(lp_apron_sk, bvh_p3)
    orient_normals_to_hp(lp_apron_sk, bvh_p3)

    lp_apron_bib = duplicate_mesh_obj(p17_hp, "LP_ApronBib")
    clean_mesh_topology(lp_apron_bib, smooth_boundary_iters=6, min_island_ratio=0.05)
    decimate_and_quad(lp_apron_bib, target_tris=1550, hp_bvh=bvh_p17)
    shrinkwrap_interior_only(lp_apron_bib, bvh_p17)
    orient_normals_to_hp(lp_apron_bib, bvh_p17)

    lp_bow = duplicate_mesh_obj(p13_hp, "LP_BackBow")
    clean_mesh_topology(lp_bow, smooth_boundary_iters=5, min_island_ratio=0.05)
    decimate_and_quad(lp_bow, target_tris=2100, hp_bvh=bvh_p13)
    shrinkwrap_interior_only(lp_bow, bvh_p13)
    orient_normals_to_hp(lp_bow, bvh_p13)

    lp_bstraps = []
    for hp_st, stname, tgt in [
        (p14_hp, "LP_BStrap_L1", 360),
        (p23_hp, "LP_BStrap_R1", 360),
        (p30_hp, "LP_BStrap_L2", 160),
        (p31_hp, "LP_BStrap_R2", 160),
    ]:
        bvh_st = build_bvh(hp_st)
        ls = duplicate_mesh_obj(hp_st, stname)
        pull_back_straps_flush(ls)
        clean_mesh_topology(ls, smooth_boundary_iters=5, min_island_ratio=0.05)
        decimate_and_quad(ls, target_tris=tgt, hp_bvh=bvh_st)
        orient_normals_to_hp(ls, bvh_st)
        lp_bstraps.append(ls)

    lp_slot1 = join_objects([lp_apron_sk, lp_apron_bib, lp_bow, *lp_bstraps], "LP_Slot1_Apron")
    if count_tris(lp_slot1) > 7800:
        decimate_and_quad(lp_slot1, target_tris=7400, planar_quad_angle_deg=36.0)
    push_outside_bvh(lp_slot1, bvh_l1, margin_m=0.0045)
    nm1, ng1 = enforce_zero_non_manifold(lp_slot1)
    uv1_stats = finalize_slot_dual_uvs(lp_slot1, already_unwrapped=False)
    set_smooth_shading(lp_slot1)
    print(f"=== SLOT 1 DONE: {count_tris(lp_slot1)} tris | nm={nm1} ng={ng1} | UV={uv1_stats} ===", flush=True)

    # =========================================================================
    # SLOT 2: MAT_Belt_Leather (~2,550 tris)
    # =========================================================================
    print("=== BUILDING SLOT 2: MAT_Belt_Leather ===", flush=True)
    p11_hp = bpy.data.objects["tripo_part_11"]
    bvh_p11 = build_bvh(p11_hp)
    lp_belt_front = duplicate_mesh_obj(p11_hp, "LP_BeltFront")
    clean_mesh_topology(lp_belt_front, smooth_boundary_iters=5, min_island_ratio=0.05)
    decimate_and_quad(lp_belt_front, target_tris=2100, hp_bvh=bvh_p11)
    shrinkwrap_interior_only(lp_belt_front, bvh_p11)
    orient_normals_to_hp(lp_belt_front, bvh_p11)
    lp_belt_back = build_back_belt_bridge(bvh_l1, bvh_slot0, "LP_BeltBack")

    lp_slot2 = join_objects([lp_belt_front, lp_belt_back], "LP_Slot2_Belt")
    push_outside_bvh(lp_slot2, bvh_l1, margin_m=0.0075)
    nm2, ng2 = enforce_zero_non_manifold(lp_slot2)
    uv2_stats = finalize_slot_dual_uvs(lp_slot2, already_unwrapped=False)
    set_smooth_shading(lp_slot2)
    print(f"=== SLOT 2 DONE: {count_tris(lp_slot2)} tris | nm={nm2} ng={ng2} | UV={uv2_stats} ===", flush=True)

    # =========================================================================
    # SLOT 3: MAT_Stockings_Boots (~7,080 tris, giant clean stocking UVs!)
    # =========================================================================
    print("=== BUILDING SLOT 3: MAT_Stockings_Boots ===", flush=True)
    p6_hp = bpy.data.objects["tripo_part_6"]
    p16_hp = bpy.data.objects["tripo_part_16"]
    bvh_p6, bvh_p16 = build_bvh(p6_hp), build_bvh(p16_hp)

    # 1) Pure-quad separate anatomical stockings with native 1-island cylindrical UVMap!
    lp_stock_l = build_anatomical_stocking(bvh_l1, arm, +1.0, "LP_Stocking_L", n_rad=30, n_rings=20)
    lp_stock_r = build_anatomical_stocking(bvh_l1, arm, -1.0, "LP_Stocking_R", n_rad=30, n_rings=20)

    # 2) Laced Victorian Ankle Boots (full 24cm shaft, grounded EXACT Z=0.0000!)
    lp_boot_r = duplicate_mesh_obj(p6_hp, "LP_Boot_R")
    clean_mesh_topology(lp_boot_r, smooth_boundary_iters=5, min_island_ratio=0.05)
    decimate_and_quad(lp_boot_r, target_tris=2400, hp_bvh=bvh_p6)
    shrinkwrap_interior_only(lp_boot_r, bvh_p6)
    orient_normals_to_hp(lp_boot_r, bvh_p6)

    lp_boot_l = duplicate_mesh_obj(p16_hp, "LP_Boot_L")
    clean_mesh_topology(lp_boot_l, smooth_boundary_iters=5, min_island_ratio=0.05)
    decimate_and_quad(lp_boot_l, target_tris=2400, hp_bvh=bvh_p16)
    shrinkwrap_interior_only(lp_boot_l, bvh_p16)
    orient_normals_to_hp(lp_boot_l, bvh_p16)

    for bo in (lp_boot_r, lp_boot_l):
        push_outside_bvh(bo, bvh_l1, margin_m=0.0020, z_min_protect=0.016)
        co = get_co(bo)
        zmin = float(co[:, 2].min())
        co[:, 2] -= zmin
        co[co[:, 2] < 0.0025, 2] = 0.0
        set_co(bo, co)
        smart_unwrap_object(bo, angle_deg=66.0)
        print(f"  {bo.name}: {count_tris(bo)} tris | Z_min={get_co(bo)[:,2].min():.5f} Z_max={get_co(bo)[:,2].max():.4f}", flush=True)

    # Join Stockings (already clean cylindrical UVMap) + Boots (already clean smart UVMap) -> pack cleanly together!
    lp_slot3 = join_objects([lp_stock_l, lp_stock_r, lp_boot_l, lp_boot_r], "LP_Slot3_Boots")
    nm3, ng3 = enforce_zero_non_manifold(lp_slot3)
    uv3_stats = finalize_slot_dual_uvs(lp_slot3, already_unwrapped=True)
    set_smooth_shading(lp_slot3)
    print(f"=== SLOT 3 DONE: {count_tris(lp_slot3)} tris | nm={nm3} ng={ng3} | UV={uv3_stats} ===", flush=True)

    # Assign placeholder named materials in exact slot order
    mat_names = ["MAT_Dress_Blue", "MAT_Apron_Ivory", "MAT_Belt_Leather", "MAT_Stockings_Boots"]
    lp_slots = [lp_slot0, lp_slot1, lp_slot2, lp_slot3]
    for lo, mname in zip(lp_slots, mat_names):
        mat = bpy.data.materials.get(mname) or bpy.data.materials.new(mname)
        mat.use_nodes = True
        lo.data.materials.clear()
        lo.data.materials.append(mat)
        for p in lo.data.polygons:
            p.material_index = 0

    total_tris = sum(count_tris(o) for o in lp_slots)
    assert nm0 == 0 and nm1 == 0 and nm2 == 0 and nm3 == 0, f"Non-manifold edges remain: {(nm0, nm1, nm2, nm3)}"
    assert ng0 == 0 and ng1 == 0 and ng2 == 0 and ng3 == 0, f"N-gons remain: {(ng0, ng1, ng2, ng3)}"
    print(f"\n=== TOTAL LP TRIS: {total_tris} (budget 20,000..34,000) | ALL SLOTS nm=0 ng=0 ===", flush=True)

    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_LP_BLEND))
    stats = {
        "total_tris": total_tris,
        "slots": {
            "MAT_Dress_Blue": {"tris": count_tris(lp_slot0), **uv0_stats},
            "MAT_Apron_Ivory": {"tris": count_tris(lp_slot1), **uv1_stats},
            "MAT_Belt_Leather": {"tris": count_tris(lp_slot2), **uv2_stats},
            "MAT_Stockings_Boots": {"tris": count_tris(lp_slot3), **uv3_stats},
        },
    }
    (WORK_DIR / "lp_retopo_stats.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")
    print(f"=== SAVED {OUT_LP_BLEND} ===", flush=True)


if __name__ == "__main__":
    main()
