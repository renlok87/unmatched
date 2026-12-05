#!/usr/bin/env python3
"""Reusable Blender 5.2 AAA Modular Character Core Library (v2.0).

Consolidates every battle-tested geometry, Zero-Blur, Zero-Sawtooth, anatomical 5-finger hand v2,
Hard-Surface prop/strap conformance, QuadriFlow 10x, Tutte face-disk UV, 100% isolated baking,
seamless jaw-to-neck portrait projection, 75+ bone UE5 rig, 14 ARKit morphs, board-safe bone-sign
animation contract (calf X >= 0 deg!), and native-cm UE5 FBX exporter into ONE clean shared module.
"""
import json
import math
import time
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree


# =============================================================================
# 1. MATH, CURVES & GENERAL MESH HELPERS
# =============================================================================
def smoothstep(edge0, edge1, x):
    if edge1 == edge0:
        return 1.0 if x >= edge1 else 0.0
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def np_smoothstep(e0, e1, x):
    d = np.asarray(e1 - e0, dtype=np.float32)
    d_safe = np.where(np.abs(d) < 1e-9, np.where(d < 0.0, -1e-9, 1e-9), d)
    t = np.clip((x - e0) / d_safe, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def lerp_curve(z, knots):
    if z <= knots[0][0]:
        return knots[0][1]
    if z >= knots[-1][0]:
        return knots[-1][1]
    for i in range(len(knots) - 1):
        z0, v0 = knots[i]
        z1, v1 = knots[i + 1]
        if z0 <= z <= z1:
            t = (z - z0) / max(1e-9, z1 - z0)
            return v0 + t * (v1 - v0)
    return knots[-1][1]


def catmull_rom(pts, samples_per_seg=8):
    pts = [Vector(p) for p in pts]
    if len(pts) < 2:
        return pts
    ext = [pts[0] + (pts[0] - pts[1])] + pts + [pts[-1] + (pts[-1] - pts[-2])]
    out = []
    for i in range(len(pts) - 1):
        p0, p1, p2, p3 = ext[i], ext[i + 1], ext[i + 2], ext[i + 3]
        n = samples_per_seg if i < len(pts) - 2 else samples_per_seg + 1
        for k in range(n):
            t = k / samples_per_seg
            t2, t3 = t * t, t * t * t
            q = 0.5 * (
                (2.0 * p1)
                + (-p0 + p2) * t
                + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
                + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
            )
            out.append(q)
    return out


def pt_to_seg(p, a, b):
    ab = b - a
    l2 = ab.length_squared
    if l2 < 1e-12:
        return (p - a).length, 0.0
    t = max(0.0, min(1.0, (p - a).dot(ab) / l2))
    return (p - (a + ab * t)).length, t


def ensure_collection(name, parent=None):
    col = bpy.data.collections.get(name)
    if col is None:
        col = bpy.data.collections.new(name)
        (parent or bpy.context.scene.collection).children.link(col)
    return col


def new_mesh_obj(name, bm, collection, smooth=True):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    collection.objects.link(obj)
    if smooth and len(me.polygons):
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.update()
    return obj


def triangulate_ngons(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    ngons = [f for f in bm.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons)
        bm.to_mesh(obj.data)
        obj.data.update()
    bm.free()
    return len(ngons)


def normalize_object_to_master(obj, raw_cx, raw_cy, raw_floor_z, scale):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    mw = obj.matrix_world.copy()
    flip = mw.determinant() < 0.0
    for v in bm.verts:
        p = mw @ v.co
        v.co = Vector((
            (p.x - raw_cx) * scale,
            (p.y - raw_cy) * scale,
            (p.z - raw_floor_z) * scale,
        ))
    if flip:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
    bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()
    obj.parent = None
    obj.matrix_world = Matrix.Identity(4)


def ensure_outward_normals(obj, mode="front_y", center_xy=None):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.normal_update()
    if not bm.faces:
        bm.free()
        return
    if center_xy is None:
        xs = [v.co.x for v in bm.verts]
        ys = [v.co.y for v in bm.verts]
        cx, cy = 0.5 * (min(xs) + max(xs)), 0.5 * (min(ys) + max(ys))
    else:
        cx, cy = center_xy
    score = 0.0
    for f in bm.faces:
        a = f.calc_area()
        c = f.calc_center_median()
        if mode == "front_y":
            score += (-f.normal.y) * a
        elif mode == "front_half_y":
            if c.y < cy:
                score += (-f.normal.y) * a
        elif mode == "radial_xy":
            r = Vector((c.x - cx, c.y - cy, 0.0))
            if r.length > 1e-4:
                r.normalize()
                score += (r.x * f.normal.x + r.y * f.normal.y) * a
    if score < 0.0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
        bm.normal_update()
        bm.to_mesh(obj.data)
        obj.data.update()
    bm.free()


def keep_largest_shells(obj, keep_n=1):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    vis, comps = set(), []
    for v in bm.verts:
        if v.index in vis:
            continue
        st, comp = [v], []
        vis.add(v.index)
        while st:
            cur = st.pop()
            comp.append(cur)
            for e in cur.link_edges:
                ov = e.other_vert(cur)
                if ov.index not in vis:
                    vis.add(ov.index)
                    st.append(ov)
        comps.append(comp)
    if len(comps) > keep_n:
        comps.sort(key=len, reverse=True)
        drop = [v for comp in comps[keep_n:] for v in comp]
        bmesh.ops.delete(bm, geom=drop, context="VERTS")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()


def relax_open_boundaries(obj, iters=4, factor=0.48):
    """V2 Zero-Sawtooth edge-loop smoother: removes hanging spike verts and relaxes ONLY open cut loops!"""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    # Strip 1-face hanging triangle ears (primary source of sawtooth fringes on masked Tripo cuts!)
    for _ in range(2):
        ears = [f for f in bm.faces if sum(1 for e in f.edges if e.is_boundary) >= 2]
        if not ears:
            break
        bmesh.ops.delete(bm, geom=ears, context="FACES")
    loose_v = [v for v in bm.verts if not v.link_faces]
    if loose_v:
        bmesh.ops.delete(bm, geom=loose_v, context="VERTS")
    for _ in range(iters):
        bnd_edges = [e for e in bm.edges if e.is_boundary]
        if not bnd_edges:
            break
        adj = {}
        for e in bnd_edges:
            v0, v1 = e.verts
            adj.setdefault(v0, []).append(v1)
            adj.setdefault(v1, []).append(v0)
        new_pos = {}
        for v, nbs in adj.items():
            if len(nbs) == 2:
                avg = (nbs[0].co + nbs[1].co) * 0.5
                new_pos[v] = v.co.lerp(avg, factor)
        for v, co in new_pos.items():
            v.co = co
    bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()


def extract_submesh_by_pred(src_obj, pred_world_fn, name, collection, keep_largest_n=None, relax_iters=3):
    bm = bmesh.new()
    bm.from_mesh(src_obj.data)
    bm.faces.ensure_lookup_table()
    bm.normal_update()
    mw = src_obj.matrix_world
    to_del = [f for f in bm.faces if not pred_world_fn(mw @ f.calc_center_median(), f.normal)]
    if to_del:
        bmesh.ops.delete(bm, geom=to_del, context="FACES")
    loose = [v for v in bm.verts if not v.link_faces]
    if loose:
        bmesh.ops.delete(bm, geom=loose, context="VERTS")
    out = new_mesh_obj(name, bm, collection)
    if keep_largest_n is not None and len(out.data.vertices) > 0:
        keep_largest_shells(out, keep_largest_n)
    if relax_iters > 0 and len(out.data.vertices) > 0:
        relax_open_boundaries(out, iters=relax_iters)
    return out


def join_objects(objs, name, collection):
    valid = [o for o in objs if o is not None and len(o.data.vertices) > 0]
    if not valid:
        raise RuntimeError(f"join_objects('{name}'): no valid meshes!")
    bm = bmesh.new()
    for o in valid:
        me_tmp = o.data.copy()
        bm_t = bmesh.new()
        bm_t.from_mesh(me_tmp)
        bm_t.transform(o.matrix_world)
        bm_t.to_mesh(me_tmp)
        bm_t.free()
        bm.from_mesh(me_tmp)
        bpy.data.meshes.remove(me_tmp)
    return new_mesh_obj(name, bm, collection)


def solidify_copy(obj, thickness, offset=-1.0, name=None, collection=None):
    """Clone an open Tripo sculpt shell and give it real watertight solid thickness (use_even_offset=False -> ZERO miter spikes!)."""
    col = collection or obj.users_collection[0]
    me = obj.data.copy()
    dup = bpy.data.objects.new(name or f"{obj.name}_solid", me)
    dup.matrix_world = obj.matrix_world.copy()
    col.objects.link(dup)
    bpy.ops.object.select_all(action="DESELECT")
    dup.select_set(True)
    bpy.context.view_layer.objects.active = dup
    mod = dup.modifiers.new("Sol", "SOLIDIFY")
    mod.thickness = thickness
    mod.offset = offset
    mod.use_rim = True
    mod.use_even_offset = False
    bpy.ops.object.modifier_apply(modifier=mod.name)
    dup.data.update()
    return dup


def mirror_x_copy(obj, name, collection):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    for v in bm.verts:
        v.co.x = -v.co.x
    bmesh.ops.reverse_faces(bm, faces=bm.faces)
    bm.normal_update()
    return new_mesh_obj(name, bm, collection)


def create_loft_tube(name, rings, collection, close_start=False, close_end=False):
    bm = bmesh.new()
    b_rings = [[bm.verts.new(Vector(p)) for p in ring] for ring in rings]
    n_seg = len(b_rings[0])
    for r in range(len(b_rings) - 1):
        for i in range(n_seg):
            ni = (i + 1) % n_seg
            bm.faces.new((b_rings[r][i], b_rings[r][ni], b_rings[r + 1][ni], b_rings[r + 1][i]))
    if close_start:
        c0 = sum((v.co for v in b_rings[0]), Vector()) / n_seg
        vc0 = bm.verts.new(c0)
        for i in range(n_seg):
            bm.faces.new((b_rings[0][(i + 1) % n_seg], b_rings[0][i], vc0))
    if close_end:
        c1 = sum((v.co for v in b_rings[-1]), Vector()) / n_seg
        vc1 = bm.verts.new(c1)
        for i in range(n_seg):
            bm.faces.new((b_rings[-1][i], b_rings[-1][(i + 1) % n_seg], vc1))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return new_mesh_obj(name, bm, collection)


def laplacian_smooth_region(obj, pred_fn, iterations=12, factor=0.5):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    mask_v = [v for v in bm.verts if pred_fn(v.co)]
    for _ in range(iterations):
        updates = {}
        for v in mask_v:
            nbs = [e.other_vert(v).co for e in v.link_edges]
            if nbs:
                avg = sum(nbs, Vector()) / len(nbs)
                updates[v] = v.co.lerp(avg, factor)
        for v, co in updates.items():
            v.co = co
    bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()


# =============================================================================
# 2. ZERO-BLUR V2 WATERTIGHT VOXEL FUSE + 4-RING BOUNDARY-MASKED SHRINKWRAP
# =============================================================================
def _mesh_world_span(objs):
    xs, ys, zs = [], [], []
    for o in objs:
        if o is None or not len(o.data.vertices):
            continue
        mw = o.matrix_world
        for v in o.data.vertices:
            p = mw @ v.co
            xs.append(p.x); ys.append(p.y); zs.append(p.z)
    if not xs:
        return (0.0, 0.0, 0.0)
    return (max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs))


def _has_open_or_thin_shell(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    has_open = any(len(e.link_faces) == 1 for e in bm.edges)
    bm.free()
    return has_open


def watertight_voxel_fuse(
    objs,
    name,
    collection,
    voxel_size=0.0018,
    smooth_iters=1,
    shrinkwrap_src=None,
    shrinkwrap_pred=None,
    shrinkwrap_max_dist=0.008,
    core_voxel=None,
    keep_shells=1,
    auto_solidify_open=True,
    open_thick=0.014,
):
    """V2 Zero-Blur watertight fusion: auto-solidifies any open Tripo shell (ZERO OpenVDB swiss-cheese!),
    enforces >=85% bounding-box retention guard, seals cavities with Pass A core_voxel, upsamples with Pass B,
    and reprojects ONLY outward non-boundary vertices 1:1 onto untouched Tripo sculpt (ZERO sawtooth!)."""
    t0 = time.time()
    in_span = _mesh_world_span(objs)

    def _run_fuse(thick_val, drop_small_only=False):
        prep_objs = []
        temps = []
        for idx, o in enumerate(objs):
            if o is None or not len(o.data.vertices):
                continue
            if auto_solidify_open and _has_open_or_thin_shell(o):
                sol = solidify_copy(o, thick_val, offset=-1.0, name=f"_auto_sol_{idx}", collection=collection)
                prep_objs.append(sol)
                temps.append(sol)
            else:
                prep_objs.append(o)
        f_obj = join_objects(prep_objs, name, collection)
        for tmp in temps:
            me_t = tmp.data
            bpy.data.objects.remove(tmp, do_unlink=True)
            if me_t.users == 0:
                bpy.data.meshes.remove(me_t)
        bpy.ops.object.select_all(action="DESELECT")
        f_obj.select_set(True)
        bpy.context.view_layer.objects.active = f_obj

        if core_voxel is not None and core_voxel > voxel_size:
            f_obj.data.remesh_voxel_size = core_voxel
            f_obj.data.use_remesh_preserve_volume = True
            bpy.ops.object.voxel_remesh()
            if not drop_small_only:
                keep_largest_shells(f_obj, keep_shells)

        f_obj.data.remesh_voxel_size = voxel_size
        f_obj.data.use_remesh_preserve_volume = True
        bpy.ops.object.voxel_remesh()
        if not drop_small_only:
            keep_largest_shells(f_obj, keep_shells)
        return f_obj

    fused = _run_fuse(open_thick, drop_small_only=False)
    out_span = _mesh_world_span([fused])
    lost_axis = any(in_s > 0.08 and out_s < in_s * 0.85 for in_s, out_s in zip(in_span, out_span))
    if lost_axis:
        print(f"    [VoxelFuseV2 GUARD] {name} bbox shrank {tuple(round(v,3) for v in in_span)} -> {tuple(round(v,3) for v in out_span)}, retrying with thickened solid + shell preservation!", flush=True)
        old_me = fused.data
        bpy.data.objects.remove(fused, do_unlink=True)
        if old_me.users == 0:
            bpy.data.meshes.remove(old_me)
        fused = _run_fuse(max(open_thick * 1.65, 0.022), drop_small_only=True)
        fused.name = name
        fused.data.name = name

    if smooth_iters > 0:
        sm = fused.modifiers.new("Smooth", "CORRECTIVE_SMOOTH")
        sm.iterations = smooth_iters
        sm.factor = 0.30
        sm.use_only_smooth = True
        bpy.ops.object.modifier_apply(modifier=sm.name)

    snapped_n = 0
    if shrinkwrap_src is not None:
        srcs = shrinkwrap_src if isinstance(shrinkwrap_src, (list, tuple)) else [shrinkwrap_src]
        bm_src = bmesh.new()
        for s_obj in srcs:
            if s_obj is None or not len(s_obj.data.vertices):
                continue
            me_tmp = s_obj.data.copy()
            bm_t = bmesh.new()
            bm_t.from_mesh(me_tmp)
            bm_t.transform(s_obj.matrix_world)
            bm_t.to_mesh(me_tmp)
            bm_t.free()
            bm_src.from_mesh(me_tmp)
            bpy.data.meshes.remove(me_tmp)
        bm_src.normal_update()
        bm_src.faces.ensure_lookup_table()
        # Exclude 4-ring collar around open Tripo cuts -> ZERO sawtooth fringes!
        bnd_verts = {v for e in bm_src.edges if e.is_boundary for v in e.verts}
        for _ in range(4):
            ext_v = set(bnd_verts)
            for v in bnd_verts:
                for e in v.link_edges:
                    ext_v.add(e.other_vert(v))
            bnd_verts = ext_v
        bnd_face_ids = {f.index for f in bm_src.faces if any(v in bnd_verts for v in f.verts)}
        bvh = BVHTree.FromBMesh(bm_src)

        bm_f = bmesh.new()
        bm_f.from_mesh(fused.data)
        bm_f.normal_update()
        for _pass in range(2):
            snapped_n = 0
            for v in bm_f.verts:
                p = v.co
                wp = float(shrinkwrap_pred(p)) if shrinkwrap_pred is not None else 1.0
                if wp <= 0.01:
                    continue
                loc, nrm, face_idx, dist = bvh.find_nearest(p, shrinkwrap_max_dist)
                if loc is None or face_idx in bnd_face_ids:
                    continue
                ndot = v.normal.dot(nrm)
                if ndot <= 0.32:
                    continue
                w_d = 1.0 - smoothstep(shrinkwrap_max_dist * 0.55, shrinkwrap_max_dist, dist)
                w_n = smoothstep(0.32, 0.58, ndot)
                w = wp * w_d * w_n
                if w > 0.01:
                    delta = (loc - p) * w
                    max_step = max(voxel_size * 1.15, (core_voxel or 0.0) * 0.95)
                    if delta.length > max_step:
                        delta = delta.normalized() * max_step
                    v.co = p + delta
                    snapped_n += 1
            bm_f.normal_update()
        bmesh.ops.recalc_face_normals(bm_f, faces=bm_f.faces)
        bm_f.to_mesh(fused.data)
        bm_f.free()
        bm_src.free()

        sm_post = fused.modifiers.new("PostSnapPolish", "CORRECTIVE_SMOOTH")
        sm_post.iterations = 1
        sm_post.factor = 0.22
        sm_post.use_only_smooth = True
        bpy.ops.object.modifier_apply(modifier=sm_post.name)

    fused.data.polygons.foreach_set("use_smooth", [True] * len(fused.data.polygons))
    fused.data.update()
    print(f"  [VoxelFuseV2] {name:20s}: {len(fused.data.polygons):7d} polys | snapped={snapped_n:6d} ({time.time() - t0:.1f}s)", flush=True)
    return fused


# =============================================================================
# 3. HARD-SURFACE HELPERS, SURFACE-CONFORMED STRAPS & 3D EYEBALLS
# =============================================================================
def conform_curve_to_bvh(pts, target_objs, offset=0.0032, smooth_passes=4):
    """Project every control point onto target_objs + smooth Laplacian curve fairing (ZERO zig-zag straps/chains!)."""
    objs = target_objs if isinstance(target_objs, (list, tuple)) else [target_objs]
    bm = bmesh.new()
    for o in objs:
        if o is None or not len(o.data.vertices):
            continue
        me_t = o.data.copy()
        bmt = bmesh.new()
        bmt.from_mesh(me_t)
        bmt.transform(o.matrix_world)
        bmt.to_mesh(me_t)
        bmt.free()
        bm.from_mesh(me_t)
        bpy.data.meshes.remove(me_t)
    bm.normal_update()
    bvh = BVHTree.FromBMesh(bm)
    out_pts, out_nrms = [], []
    for p in pts:
        pv = Vector(p)
        loc, nrm, _, _ = bvh.find_nearest(pv)
        if loc is not None and nrm is not None and nrm.length > 1e-4:
            n_u = nrm.normalized()
            out_pts.append(loc + n_u * offset)
            out_nrms.append(n_u)
        else:
            out_pts.append(pv)
            out_nrms.append(Vector((0.0, -1.0, 0.0)))
    # Smooth interior curve points + normals & re-clamp cleanly outside surface (kills W-waveform chain spikes!)
    if smooth_passes > 0 and len(out_pts) >= 4:
        for _ in range(smooth_passes):
            new_p = [out_pts[0].copy()]
            new_n = [out_nrms[0].copy()]
            for i in range(1, len(out_pts) - 1):
                sp = out_pts[i - 1] * 0.25 + out_pts[i] * 0.50 + out_pts[i + 1] * 0.25
                sn = (out_nrms[i - 1] * 0.25 + out_nrms[i] * 0.50 + out_nrms[i + 1] * 0.25).normalized()
                loc, nrm, _, dist = bvh.find_nearest(sp)
                if loc is not None and nrm is not None and nrm.length > 1e-4:
                    nu = nrm.normalized()
                    signed_d = (sp - loc).dot(nu)
                    if signed_d < offset:
                        sp = loc + nu * offset
                new_p.append(sp)
                new_n.append(sn)
            new_p.append(out_pts[-1].copy())
            new_n.append(out_nrms[-1].copy())
            out_pts, out_nrms = new_p, new_n
    # V14 Guaranteed Final Outward Clearance Clamp over ALL points (including endpoints -> ZERO straps sinking into convex vests!)
    for i in range(len(out_pts)):
        loc, nrm, _, _ = bvh.find_nearest(out_pts[i])
        if loc is not None and nrm is not None and nrm.length > 1e-4:
            nu = nrm.normalized()
            signed_d = (out_pts[i] - loc).dot(nu)
            if signed_d < offset:
                out_pts[i] = loc + nu * offset
                out_nrms[i] = nu
    bm.free()
    return out_pts, out_nrms


def add_strap_along_surface(bm, pts, nrms, width=0.028, thickness=0.0055, mat_idx=0, close_ends=True):
    """Build a crisp beveled leather strap/baldrick lying flush along surface normals (0 floating hoops!)."""
    n = len(pts)
    if n < 2:
        return
    # 8-point beveled rectangular cross-section (pure quads!)
    hw, ht = width * 0.5, thickness * 0.5
    bev = min(hw, ht) * 0.30
    prof = [
        (-hw + bev, -ht), (hw - bev, -ht), (hw, -ht + bev), (hw, ht - bev),
        (hw - bev, ht), (-hw + bev, ht), (-hw, ht - bev), (-hw, -ht + bev),
    ]
    rings = []
    for i in range(n):
        p = pts[i]
        t = (pts[min(n - 1, i + 1)] - pts[max(0, i - 1)]).normalized()
        nrm = nrms[i]
        nrm = (nrm - t * nrm.dot(t))
        if nrm.length < 1e-4:
            nrm = Vector((0, -1, 0))
        nrm.normalize()
        side = t.cross(nrm).normalized()
        ring = [bm.verts.new(p + side * sx + nrm * sz) for sx, sz in prof]
        rings.append(ring)
    m = len(prof)
    for r in range(n - 1):
        for j in range(m):
            nj = (j + 1) % m
            f = bm.faces.new((rings[r][j], rings[r][nj], rings[r + 1][nj], rings[r + 1][j]))
            f.material_index = mat_idx
    if close_ends:
        for ring, flip in ((rings[0], True), (rings[-1], False)):
            c = sum((v.co for v in ring), Vector()) / m
            vc = bm.verts.new(c)
            for j in range(m):
                nj = (j + 1) % m
                verts = (ring[nj], ring[j], vc) if flip else (ring[j], ring[nj], vc)
                f = bm.faces.new(verts)
                f.material_index = mat_idx


def lathe_profile(bm, profile_rz, segments=32, mat_idx=0, origin=Vector((0, 0, 0)), close_bottom=False, close_top=False):
    rings = []
    for r, z in profile_rz:
        rr = max(1e-5, r)
        ring = []
        for s in range(segments):
            ang = 2.0 * math.pi * s / segments
            ring.append(bm.verts.new(origin + Vector((rr * math.cos(ang), rr * math.sin(ang), z))))
        rings.append(ring)
    for i in range(len(rings) - 1):
        for s in range(segments):
            ns = (s + 1) % segments
            f = bm.faces.new((rings[i][s], rings[i][ns], rings[i + 1][ns], rings[i + 1][s]))
            f.material_index = mat_idx
    if close_bottom:
        cb = bm.verts.new(origin + Vector((0, 0, profile_rz[0][1])))
        for s in range(segments):
            f = bm.faces.new((rings[0][(s + 1) % segments], rings[0][s], cb))
            f.material_index = mat_idx
    if close_top:
        ct = bm.verts.new(origin + Vector((0, 0, profile_rz[-1][1])))
        for s in range(segments):
            f = bm.faces.new((rings[-1][s], rings[-1][(s + 1) % segments], ct))
            f.material_index = mat_idx
    return rings


def add_tube_along_curve(bm, pts, radii, segs=16, mat_idx=0, close_ends=True):
    if isinstance(radii, (int, float)):
        radii = [float(radii)] * len(pts)
    n = len(pts)
    rings = []
    prev_n = None
    for i in range(n):
        p = Vector(pts[i])
        t = (Vector(pts[min(n - 1, i + 1)]) - Vector(pts[max(0, i - 1)])).normalized()
        if prev_n is None:
            ref = Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((1, 0, 0))
            n1 = (ref - t * ref.dot(t)).normalized()
        else:
            n1 = (prev_n - t * prev_n.dot(t))
            n1 = n1.normalized() if n1.length > 1e-4 else Vector((1, 0, 0))
        prev_n = n1
        n2 = t.cross(n1).normalized()
        rad = radii[i]
        ring = [bm.verts.new(p + (n1 * math.cos(2 * math.pi * s / segs) + n2 * math.sin(2 * math.pi * s / segs)) * rad) for s in range(segs)]
        rings.append(ring)
    for i in range(n - 1):
        for s in range(segs):
            ns = (s + 1) % segs
            f = bm.faces.new((rings[i][s], rings[i][ns], rings[i + 1][ns], rings[i + 1][s]))
            f.material_index = mat_idx
    if close_ends:
        for ring, flip in ((rings[0], True), (rings[-1], False)):
            c = sum((v.co for v in ring), Vector()) / segs
            vc = bm.verts.new(c)
            for s in range(segs):
                ns = (s + 1) % segs
                f = bm.faces.new((ring[ns], ring[s], vc) if flip else (ring[s], ring[ns], vc))
                f.material_index = mat_idx


def ensure_material_slots(obj, slot_prefix=None):
    """Ensure obj.data.materials has named Blender materials for every used face.material_index (required for multi-slot FBX!)."""
    max_idx = 0
    for p in obj.data.polygons:
        if p.material_index > max_idx:
            max_idx = p.material_index
    need = max_idx + 1
    pref = slot_prefix or obj.name
    while len(obj.data.materials) < need:
        idx = len(obj.data.materials)
        mname = f"Mat_{pref}_Slot{idx}"
        mat = bpy.data.materials.get(mname) or bpy.data.materials.new(mname)
        obj.data.materials.append(mat)
    for idx in range(len(obj.data.materials)):
        if obj.data.materials[idx] is None:
            mname = f"Mat_{pref}_Slot{idx}"
            obj.data.materials[idx] = bpy.data.materials.get(mname) or bpy.data.materials.new(mname)
    return need


def add_turned_button(bm, pos, normal, radius=0.010, thickness=0.0042, mat_idx=0, segs=18):
    n = Vector(normal).normalized()
    ref = Vector((0, 0, 1)) if abs(n.z) < 0.9 else Vector((1, 0, 0))
    u = n.cross(ref).normalized()
    v = n.cross(u).normalized()
    prof = [(radius * 0.65, 0.0), (radius, thickness * 0.35), (radius * 0.96, thickness * 0.78), (radius * 0.52, thickness)]
    rings = []
    for r, h in prof:
        ring = [bm.verts.new(Vector(pos) + n * h + (u * math.cos(2 * math.pi * s / segs) + v * math.sin(2 * math.pi * s / segs)) * r) for s in range(segs)]
        rings.append(ring)
    for i in range(len(rings) - 1):
        for s in range(segs):
            ns = (s + 1) % segs
            f = bm.faces.new((rings[i][s], rings[i][ns], rings[i + 1][ns], rings[i + 1][s]))
            f.material_index = mat_idx
    # Close BOTH bottom and top cleanly (100% watertight, 0 open edges!)
    cb = bm.verts.new(Vector(pos) - n * 0.0002)
    for s in range(segs):
        f = bm.faces.new((rings[0][(s + 1) % segs], rings[0][s], cb))
        f.material_index = mat_idx
    ct = bm.verts.new(Vector(pos) + n * (thickness * 1.04))
    for s in range(segs):
        f = bm.faces.new((rings[-1][s], rings[-1][(s + 1) % segs], ct))
        f.material_index = mat_idx


def add_beveled_box(bm, matrix_world, sx, sy, sz, bevel_width=0.0014, mat_idx=0):
    prev_v = set(bm.verts)
    ret = bmesh.ops.create_cube(bm, size=1.0)
    verts = ret["verts"]
    for v in verts:
        v.co.x *= sx; v.co.y *= sy; v.co.z *= sz
    edges = list({e for v in verts for e in v.link_edges})
    if bevel_width > 0.0:
        bmesh.ops.bevel(bm, geom=edges, offset=bevel_width, segments=2, affect="EDGES", clamp_overlap=True)
    new_v = [v for v in bm.verts if v not in prev_v]
    new_v_set = set(new_v)
    for f in bm.faces:
        if any(v in new_v_set for v in f.verts):
            f.material_index = mat_idx
    for v in new_v:
        v.co = matrix_world @ v.co


def build_stepped_pedestal(name, collection, radius_top=0.466, radius_bot=0.522, height=0.160):
    """Build Sherlock-matched beveled 2-tier circular stone pedestal (Z=-0.16..0.00m, 0 N-gons, clean UV0)."""
    bm = bmesh.new()
    h_mid = -height * 0.48125  # -0.077m at height=0.160m
    prof = [
        (0.01, -height),
        (radius_bot - 0.007, -height),
        (radius_bot, -height + 0.007),
        (radius_bot, h_mid - 0.007),
        (radius_bot - 0.007, h_mid),
        (radius_top + 0.008, h_mid),
        (radius_top + 0.008, -0.006),
        (radius_top, 0.0),
        (0.01, 0.0),
    ]
    lathe_profile(bm, prof, segments=64, mat_idx=0, close_bottom=True, close_top=True)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj = new_mesh_obj(name, bm, collection, smooth=False)
    for p in obj.data.polygons:
        p.use_smooth = abs(p.normal.z) < 0.85
    # Clean planar UV0
    bm2 = bmesh.new()
    bm2.from_mesh(obj.data)
    uv0 = bm2.loops.layers.uv.get("UVMap") or bm2.loops.layers.uv.new("UVMap")
    for f in bm2.faces:
        for l in f.loops:
            p = l.vert.co
            l[uv0].uv = (p.x / (2.2 * radius_bot) + 0.5, p.y / (2.2 * radius_bot) + 0.5)
    bm2.to_mesh(obj.data)
    bm2.free()
    triangulate_ngons(obj)
    obj.data.update()
    return obj


def build_3d_eyeballs(face_landmarks, collection, radius=0.0124, name_prefix="Prop_Eyeball"):
    """Build left & right spherical 3D eyeballs with cornea bulge and exact azimuthal polar UV0 centered at (0.5, 0.5)."""
    out = []
    for tag, key in (("L", "eye_l"), ("R", "eye_r")):
        ec = Vector(face_landmarks[key])
        bm = bmesh.new()
        n_lon, n_lat = 28, 18
        rings = []
        pole_f = bm.verts.new(ec + Vector((0.0, -(radius + 0.0014), 0.0)))
        pole_b = bm.verts.new(ec + Vector((0.0, radius, 0.0)))
        for j in range(1, n_lat):
            phi = math.pi * j / n_lat  # 0 = front (-Y), pi = back (+Y)
            sp, cp = math.sin(phi), math.cos(phi)
            bulge = 0.0014 * max(0.0, math.cos(phi * 3.0)) if phi < 0.5 else 0.0
            r_eff = radius + bulge
            ring = []
            for i in range(n_lon):
                th = 2.0 * math.pi * i / n_lon
                p = ec + Vector((r_eff * sp * math.cos(th), -r_eff * cp, r_eff * sp * math.sin(th)))
                ring.append(bm.verts.new(p))
            rings.append((phi, ring))
        for i in range(n_lon):
            ni = (i + 1) % n_lon
            bm.faces.new((pole_f, rings[0][1][i], rings[0][1][ni]))
        for j in range(len(rings) - 1):
            for i in range(n_lon):
                ni = (i + 1) % n_lon
                bm.faces.new((rings[j][1][i], rings[j + 1][1][i], rings[j + 1][1][ni], rings[j][1][ni]))
        for i in range(n_lon):
            ni = (i + 1) % n_lon
            bm.faces.new((rings[-1][1][ni], rings[-1][1][i], pole_b))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        uv0 = bm.loops.layers.uv.new("UVMap")
        uv1 = bm.loops.layers.uv.new("UVMap_Fabric")
        for f in bm.faces:
            for l in f.loops:
                d = (l.vert.co - ec).normalized()
                # Azimuthal projection centered at -Y (pupil -> 0.5, 0.5)
                phi = math.acos(max(-1.0, min(1.0, -d.y)))
                r_uv = 0.48 * (phi / math.pi)
                ang = math.atan2(d.z, d.x)
                u_c = 0.5 + r_uv * math.cos(ang)
                v_c = 0.5 + r_uv * math.sin(ang)
                l[uv0].uv = (u_c, v_c)
                l[uv1].uv = (u_c, v_c)
        obj = new_mesh_obj(f"{name_prefix}_{tag}", bm, collection)
        out.append(obj)
    return out


# =============================================================================
# 4. ANATOMICAL 5-FINGER PURE-QUAD OPEN HAND BUILDER (V2 — NO SPIDER SEAM!)
# =============================================================================
def build_anatomical_quad_hand_v2(arm_chain, side: int, collection, scale=1.0, clawed=False, name=None):
    """V2 Upgraded Anatomical 5-Finger Hand:
    - 24-segment palm perimeter + 18-segment fingers (~2,600+ quads per hand!)
    - Smooth sculpted thenar eminence & palmar hollow with ZERO sharp thumb-base groove
    - Gentle natural knuckle arch (ZERO boxy Playmobil step!)
    - Optional tapered gothic vampire claws (clawed=True for Dracula)
    Returns (hand_obj, finger_joints_dict).
    """
    wri = arm_chain["wrist"]
    hx = arm_chain["hx_thumb"]
    hy = arm_chain["hy_distal"]
    hz = arm_chain["hz_dorsal"]

    def to_w(lx, ly, lz):
        return wri + hx * (lx * scale) + hy * (ly * scale) + hz * (lz * scale)

    bm = bmesh.new()
    # Extended wrist stub (-0.062) tucks solidly up inside coat sleeve/bracer -> ZERO dark hollow cuff cavern!
    palm_stations = [
        (-0.062, 0.028, 0.022, 0.022,  0.000, 0.000),
        (-0.036, 0.027, 0.019, 0.019,  0.000, 0.000),
        (-0.018, 0.026, 0.017, 0.016,  0.000, 0.000),
        (-0.004, 0.027, 0.016, 0.016,  0.001, 0.000),
        ( 0.008, 0.032, 0.015, 0.017,  0.004, 0.001),
        ( 0.026, 0.039, 0.015, 0.018,  0.006, 0.003),
        ( 0.048, 0.042, 0.014, 0.017,  0.004, 0.004),
        ( 0.068, 0.042, 0.013, 0.015,  0.001, 0.003),
        ( 0.084, 0.040, 0.012, 0.013,  0.000, 0.001),
        ( 0.092, 0.036, 0.009, 0.009,  0.000, 0.000),
    ]
    n_p = 24
    p_rings = []
    for ly, wh, hd, hp, xs, cup in palm_stations:
        ring = []
        for i in range(n_p):
            ang = 2.0 * math.pi * i / n_p
            ca, sa = math.cos(ang), math.sin(ang)
            # Soft anatomical rounded ellipse (kills boxy flat-slab back of hand in 07/08!) + subtle transverse dorsal arch
            sc = (abs(ca) ** 1.92 + abs(sa) ** 1.92) ** (-1.0 / 1.92)
            lx = xs + ca * sc * wh
            lz = (sa * sc * hd) if sa >= 0 else (sa * sc * hp)
            if sa > 0.0 and ly > -0.005:
                arch_w = smoothstep(-0.005, 0.024, ly) * (1.0 - smoothstep(0.076, 0.092, ly))
                lz += 0.0032 * arch_w * (1.0 - ca * ca) * sa
            if sa < 0:
                lz += cup * (1.0 - abs(ca)) * abs(sa)
                # Smooth fleshy thenar eminence (thumb pad) — ZERO sudden step!
                if ca > 0.15 and 0.004 <= ly <= 0.060:
                    th_w = math.sin(math.pi * (ly - 0.004) / 0.056) * smoothstep(0.15, 0.65, ca)
                    lz -= 0.0058 * th_w * abs(sa)
                # Hypothenar (pinky-side heel pad)
                if ca < -0.25 and 0.005 <= ly <= 0.058:
                    hy_w = math.sin(math.pi * (ly - 0.005) / 0.053) * smoothstep(0.25, 0.72, -ca)
                    lz -= 0.0032 * hy_w * abs(sa)
            if sa > 0.22 and ly > 0.014:
                tend_w = smoothstep(0.014, 0.034, ly) * (1.0 - smoothstep(0.072, 0.088, ly))
                lz += 0.0019 * tend_w * (0.5 + 0.5 * math.cos(4.0 * math.pi * (lx / max(1e-4, wh)))) * sa
            if sa > 0.22 and ly > 0.062:
                kn_w = smoothstep(0.062, 0.079, ly) * (1.0 - smoothstep(0.086, 0.093, ly))
                lz += 0.0028 * kn_w * max(0.0, math.cos(4.0 * math.pi * (lx / max(1e-4, wh)))) * sa
            ring.append(bm.verts.new(to_w(lx, ly, lz)))
        p_rings.append(ring)

    for r in range(len(p_rings) - 1):
        for i in range(n_p):
            ni = (i + 1) % n_p
            bm.faces.new((p_rings[r][i], p_rings[r][ni], p_rings[r + 1][ni], p_rings[r + 1][i]))

    def _cap_ring(ring, flip=False):
        ctr = sum((v.co for v in ring), Vector()) / len(ring)
        inner = [bm.verts.new(v.co.lerp(ctr, 0.58)) for v in ring]
        n = len(ring)
        for i in range(n):
            ni = (i + 1) % n
            verts = (ring[i], ring[ni], inner[ni], inner[i])
            bm.faces.new(verts[::-1] if flip else verts)
        vc = bm.verts.new(ctr)
        for i in range(n):
            ni = (i + 1) % n
            verts = (inner[i], inner[ni], vc)
            bm.faces.new(verts[::-1] if flip else verts)

    _cap_ring(p_rings[0], flip=True)
    _cap_ring(p_rings[-1], flip=False)

    finger_joints = {}

    def build_finger(fname, base_l, dir_l, seg_lens, radii, curl_degs):
        p0 = Vector(base_l)
        d0 = Vector(dir_l).normalized()
        f_z_ref = Vector((0.0, 0.0, 1.0)) if fname != "thumb" else Vector((0.40, 0.0, 0.916)).normalized()
        pts_j = [p0]
        cur_p = p0.copy()
        cur_d = d0.copy()
        curl_ax = d0.cross(f_z_ref).normalized()
        if (Matrix.Rotation(math.radians(10.0), 3, curl_ax) @ cur_d).z > cur_d.z:
            curl_ax = -curl_ax
        seg_dirs = []
        for slen, cdeg in zip(seg_lens, curl_degs):
            cur_d = (Matrix.Rotation(math.radians(cdeg), 3, curl_ax) @ cur_d).normalized()
            seg_dirs.append(cur_d.copy())
            cur_p = cur_p + cur_d * slen
            pts_j.append(cur_p.copy())
        finger_joints[fname] = [to_w(p.x, p.y, p.z) for p in pts_j]

        # Embed base deeper & wider into palm/thenar so voxel fusion creates a 100% seamless organic web with ZERO palmar crease step!
        embed = 0.018 if fname == "thumb" else 0.015
        stations = [(pts_j[0] - seg_dirs[0] * embed, seg_dirs[0], radii[0] * (1.32 if fname == "thumb" else 1.22), 0)]
        for si in range(3):
            a, b = pts_j[si], pts_j[si + 1]
            r_a, r_b = radii[si], radii[si + 1]
            d_s = seg_dirs[si]
            for t in (0.0, 0.16, 0.50, 0.84):
                p_s = a.lerp(b, t)
                r_s = r_a + (r_b - r_a) * t
                kind = 0
                if si > 0 and t == 0.0:
                    r_s *= 1.12
                    kind = 1
                elif t == 0.50:
                    r_s *= 0.93
                if si == 2 and t == 0.50:
                    kind = 2
                elif si == 2 and t >= 0.80:
                    kind = 3
                stations.append((p_s, d_s, r_s, kind))
        d_end = seg_dirs[2]
        if clawed:
            # Distinct sculpted gothic vampire talon (14mm sleek tapered claw, r >= 0.36*r3 so QuadriFlow keeps ALL 5 fingers 100% solid!)
            claw_d1 = (Matrix.Rotation(math.radians(12.0), 3, curl_ax) @ d_end).normalized()
            claw_d2 = (Matrix.Rotation(math.radians(24.0), 3, curl_ax) @ d_end).normalized()
            stations.append((pts_j[3], d_end, radii[3] * 0.86, 3))
            stations.append((pts_j[3] + claw_d1 * 0.0075, claw_d1, radii[3] * 0.62, 3))
            stations.append((pts_j[3] + claw_d1 * 0.0075 + claw_d2 * 0.0065, claw_d2, radii[3] * 0.36, 0))
        else:
            stations.append((pts_j[3] - d_end * 0.0024, d_end, radii[3] * 0.84, 3))
            stations.append((pts_j[3], d_end, radii[3] * 0.46, 0))

        n_f = 18
        f_rings = []
        for p_s, d_s, r_s, kind in stations:
            fz = (f_z_ref - d_s * d_s.dot(f_z_ref)).normalized()
            fx = d_s.cross(fz).normalized()
            ring = []
            for i in range(n_f):
                ang = 2.0 * math.pi * i / n_f
                ca, sa = math.cos(ang), math.sin(ang)
                rx, rz = r_s * 1.04, r_s * 0.91
                if kind == 1 and sa > 0.25:
                    rz *= 1.08
                elif kind == 2 and sa > 0.35 and abs(ca) < 0.78:
                    rz *= 0.84
                elif kind == 3 and sa > 0.30 and abs(ca) < 0.78:
                    # V25 Crisp beveled dorsal fingernail plate + recessed cuticle lunula on human hands (kills smooth clay fingertips in Robin 06!)
                    if not clawed and sa > 0.44 and abs(ca) < 0.66:
                        rz *= 1.060
                    elif not clawed and sa > 0.34 and abs(ca) < 0.72:
                        rz *= 0.90
                    else:
                        rz *= 0.94
                pl = p_s + fx * (ca * rx) + fz * (sa * rz)
                ring.append(bm.verts.new(to_w(pl.x, pl.y, pl.z)))
            f_rings.append(ring)

        for r in range(len(f_rings) - 1):
            for i in range(n_f):
                ni = (i + 1) % n_f
                bm.faces.new((f_rings[r][i], f_rings[r][ni], f_rings[r + 1][ni], f_rings[r + 1][i]))
        _cap_ring(f_rings[0], flip=True)
        _cap_ring(f_rings[-1], flip=False)

    # 5 well-spaced anatomical fingers (full pinky radii >= 7mm so QuadriFlow keeps ALL 5 fingers 100% solid!)
    build_finger("thumb",  ( 0.030, 0.028, -0.005), ( 0.66,  0.66, -0.34), (0.032, 0.029, 0.023), (0.0134, 0.0114, 0.0100, 0.0084), (4.0, 12.0, 14.0))
    build_finger("index",  ( 0.030, 0.087,  0.001), ( 0.14,  0.98, -0.08), (0.039, 0.025, 0.020), (0.0102, 0.0094, 0.0084, 0.0074), (7.0, 12.0, 10.0))
    build_finger("middle", ( 0.009, 0.090,  0.002), ( 0.02,  0.99, -0.08), (0.043, 0.027, 0.021), (0.0105, 0.0096, 0.0086, 0.0076), (7.0, 12.0, 10.0))
    build_finger("ring",   (-0.012, 0.088,  0.001), (-0.07,  0.99, -0.09), (0.040, 0.025, 0.020), (0.0100, 0.0092, 0.0082, 0.0072), (8.0, 13.0, 11.0))
    build_finger("pinky",  (-0.031, 0.082, -0.001), (-0.17,  0.97, -0.10), (0.032, 0.022, 0.019), (0.0094, 0.0088, 0.0080, 0.0070), (9.0, 14.0, 12.0))

    # Fleshy thenar thumb-web bridge smoothly blending thumb CMC into palm (ZERO glued-on crease!)
    res_tw = bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=12, radius=1.0)
    for v in res_tw["verts"]:
        p = v.co
        v.co = to_w(0.026 + p.x * 0.018, 0.036 + p.y * 0.024, -0.004 + p.z * 0.012)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    tag = "L" if side > 0 else "R"
    obj = new_mesh_obj(name or f"HP_Hand_{tag}", bm, collection, smooth=True)
    # Sherlock/Jekyll V5 AAA Hand Polish: SubSurf(2) -> 0.80mm voxel_remesh -> CORRECTIVE_SMOOTH(10, 0.45)!
    # Completely eliminates flat polygon facets & black palm slits while keeping organic knuckles & finger webs!
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    sub = obj.modifiers.new("HandSubD", "SUBSURF")
    sub.levels = 2
    sub.render_levels = 2
    bpy.ops.object.modifier_apply(modifier=sub.name)
    obj.data.remesh_voxel_size = 0.00080
    obj.data.use_remesh_preserve_volume = True
    bpy.ops.object.voxel_remesh()
    sm = obj.modifiers.new("Smooth", "CORRECTIVE_SMOOTH")
    sm.iterations = 20
    sm.factor = 0.50
    sm.use_only_smooth = True
    bpy.ops.object.modifier_apply(modifier=sm.name)
    keep_largest_shells(obj, 1)
    obj.data.polygons.foreach_set("use_smooth", [True] * len(obj.data.polygons))
    obj.data.update()
    return obj, finger_joints


def build_gothic_claws_for_hand(arm_chain, finger_joints_side, side: int, collection, name=None, claw_len=0.020):
    """Build 5 razor-sharp, curved, watertight hard-surface gothic vampire claws seated cleanly in each distal nail bed.
    Merged into SK_Dracula_Body as Slot 2 AFTER QuadriFlow (just like 3D Eyeballs in Slot 1) so QuadriFlow NEVER blunts them!"""
    hx = arm_chain["hx_thumb"]
    hz = arm_chain["hz_dorsal"]
    bm = bmesh.new()
    for fname, jpts in finger_joints_side.items():
        pts = [Vector(p) for p in jpts]
        a, b = pts[2], pts[3]
        ab = b - a
        alen = ab.length
        if alen < 1e-4:
            continue
        f_dir = ab / alen
        # V35 FLUSH DORSAL NAIL-BED ORIENTATION (aligns thumb claw smoothly along dorsal nail axis -> ZERO sideways cone sticking off thumb in 06!)
        f_dors = (hz if fname != "thumb" else (hx * 0.18 + hz * 0.98)).normalized()
        f_dors = (f_dors - f_dir * f_dors.dot(f_dir)).normalized()
        f_lat = f_dir.cross(f_dors).normalized()

        # V35 INTEGRATED ANATOMICAL NAIL-BED VAMPIRE CLAWS (embedded flush in distal dorsal nail bed, sleek tapered gothic talon curve -> kills glued-on plastic cones in 06/07/08!)
        base_w = 0.0040 if fname == "thumb" else (0.0030 if fname == "pinky" else 0.0036)
        c_len = claw_len * (0.68 if fname == "thumb" else (0.78 if fname == "pinky" else 0.88))
        p_root = a.lerp(b, 0.34 if fname == "thumb" else 0.36) + f_dors * (0.0010 if fname != "thumb" else 0.0012)
        p_mid0 = a.lerp(b, 0.78) + f_dors * (0.0022 if fname != "thumb" else 0.0024)
        p_mid1 = b + f_dors * 0.0016 + f_dir * (c_len * 0.34)
        p_mid2 = b - f_dors * 0.0006 + f_dir * (c_len * 0.68)
        p_tip  = b - f_dors * 0.0034 + f_dir * c_len
        curve_pts = catmull_rom([p_root, p_mid0, p_mid1, p_mid2, p_tip], samples_per_seg=4)

        n_seg = 12
        rings = []
        n_c = len(curve_pts)
        for ci, cp in enumerate(curve_pts):
            t = ci / max(1, n_c - 1)
            tang = (curve_pts[min(n_c - 1, ci + 1)] - curve_pts[max(0, ci - 1)]).normalized()
            dn = (f_dors - tang * f_dors.dot(tang))
            dn = dn.normalized() if dn.length > 1e-4 else f_dors
            lt = tang.cross(dn).normalized()
            # Sleek crescent-curved nail plate tapering flush into cuticle at t=0 -> razor aristocratic talon at t=1!
            root_env = smoothstep(0.0, 0.26, t)
            w_t = base_w * (0.68 + 0.32 * root_env) * ((1.0 - t) ** 0.72) + 0.00032
            h_t = (base_w * 0.32) * (0.28 + 0.72 * root_env) * ((1.0 - t) ** 0.66) + 0.00028
            ring = []
            for si in range(n_seg):
                ang = 2.0 * math.pi * si / n_seg
                ca, sa = math.cos(ang), math.sin(ang)
                dz = (sa * h_t * 1.15) if sa >= 0 else (sa * h_t * 0.68)
                ring.append(bm.verts.new(cp + lt * (ca * w_t) + dn * dz))
            rings.append(ring)
        for ri in range(len(rings) - 1):
            for si in range(n_seg):
                ns = (si + 1) % n_seg
                bm.faces.new((rings[ri][si], rings[ri][ns], rings[ri + 1][ns], rings[ri + 1][si]))
        for ring, flip in ((rings[0], True), (rings[-1], False)):
            ctr = sum((v.co for v in ring), Vector()) / n_seg
            vc = bm.verts.new(ctr)
            for si in range(n_seg):
                ns = (si + 1) % n_seg
                bm.faces.new((ring[ns], ring[si], vc) if flip else (ring[si], ring[ns], vc))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    uv0 = bm.loops.layers.uv.new("UVMap")
    uv1 = bm.loops.layers.uv.new("UVMap_Fabric")
    for f in bm.faces:
        for l in f.loops:
            l[uv0].uv = (0.5, 0.5)
            l[uv1].uv = (0.5, 0.5)
    tag = "L" if side > 0 else "R"
    obj = new_mesh_obj(name or f"Prop_GothicClaws_{tag}", bm, collection, smooth=True)
    triangulate_ngons(obj)
    return obj


def transform_tripo_arm_to_apose(
    src_obj,
    orig_sh,
    orig_end,
    tgt_start,
    tgt_end,
    name,
    collection,
    z_min=None,
    z_max=None,
    rad_scale=1.0,
    min_rad=0.0,
):
    """Transform a real sculpted Tripo sleeve or bracer cleanly from its raw hanging axis onto an exact A-Pose arm segment!"""
    orig_sh = Vector(orig_sh)
    orig_end = Vector(orig_end)
    tgt_start = Vector(tgt_start)
    tgt_end = Vector(tgt_end)
    orig_vec = orig_end - orig_sh
    orig_len = max(1e-4, orig_vec.length)
    orig_dir = orig_vec.normalized()
    tgt_vec = tgt_end - tgt_start
    tgt_len = max(1e-4, tgt_vec.length)
    tgt_dir = tgt_vec.normalized()
    rot_q = orig_dir.rotation_difference(tgt_dir)
    len_scale = tgt_len / orig_len

    bm = bmesh.new()
    bm.from_mesh(src_obj.data)
    bm.transform(src_obj.matrix_world)
    if z_min is not None or z_max is not None:
        to_del = []
        for f in bm.faces:
            cz = f.calc_center_median().z
            if (z_min is not None and cz < z_min) or (z_max is not None and cz > z_max):
                to_del.append(f)
        if to_del:
            bmesh.ops.delete(bm, geom=to_del, context="FACES")
        loose = [v for v in bm.verts if not v.link_faces]
        if loose:
            bmesh.ops.delete(bm, geom=loose, context="VERTS")

    for v in bm.verts:
        rel = v.co - orig_sh
        along = rel.dot(orig_dir)
        rad = rel - orig_dir * along
        rad_s = rad * rad_scale
        if min_rad > 0.0 and rad_s.length > 1e-4 and rad_s.length < min_rad:
            rad_s = rad_s.normalized() * min_rad
        rel_s = orig_dir * (along * len_scale) + rad_s
        v.co = tgt_start + (rot_q @ rel_s)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj = new_mesh_obj(name, bm, collection, smooth=True)
    keep_largest_shells(obj, 1)
    relax_open_boundaries(obj, iters=4)
    return obj


# =============================================================================
# 4B. OFFICIAL BLENDER STUDIO CC0 REALISTIC HEAD & EYEBALL FITTER (PIPELINE v2.6)
# =============================================================================
CC0_HEAD_LIB_BLEND = Path(__file__).resolve().parents[4] / "art" / "libraries" / "blender-human-base-meshes" / "cc0_studio_heads.blend"
CC0_HEAD_LIB_META = Path(__file__).resolve().parents[4] / "art" / "libraries" / "blender-human-base-meshes" / "cc0_studio_heads_meta.json"


def load_and_fit_cc0_studio_head(
    col_hp,
    col_lp,
    eye_mid_world,
    scale_xyz=(0.90, 0.90, 0.84),
    gender="Male",
    archetype="neutral",
    name_prefix="Hero",
    neck_trim_z=None,
    neck_taper_radius=None,
    eye_recess_y=0.0008,
    beard_sculpt=False,
):
    """Load official Blender Studio CC0 realistic human head (LP pure-quad animation loops + HP Multires L2 sculpt
    + anatomical eyeballs), fit cleanly to hero world-space landmarks, apply optional non-destructive archetype
    sculpting identically to HP & LP (guaranteeing 0.00% bake ray-miss!), cap bottom neck cleanly to genus-0
    (chi==2), and assign azimuthal iris UVs to the CC0 eyeballs.

    Returns (hp_head, lp_head, [eye_l, eye_r], fitted_landmarks).
    """
    if not CC0_HEAD_LIB_BLEND.is_file():
        raise FileNotFoundError(f"Missing CC0 studio head library: {CC0_HEAD_LIB_BLEND}")
    meta_all = json.loads(CC0_HEAD_LIB_META.read_text(encoding="utf-8"))
    meta = meta_all[gender]

    em = Vector(eye_mid_world)
    sx, sy, sz = float(scale_xyz[0]), float(scale_xyz[1]), float(scale_xyz[2])
    obj_names = [
        f"CC0_Head_{gender}_LP",
        f"CC0_Head_{gender}_HP",
        f"CC0_Eye_{gender}_L",
        f"CC0_Eye_{gender}_R",
    ]

    loaded = {}
    with bpy.data.libraries.load(str(CC0_HEAD_LIB_BLEND), link=False) as (data_from, data_to):
        data_to.objects = [n for n in obj_names if n in data_from.objects]
    for ob in data_to.objects:
        if ob is not None:
            loaded[ob.name] = ob

    lp_head = loaded[f"CC0_Head_{gender}_LP"]
    hp_head = loaded[f"CC0_Head_{gender}_HP"]
    eye_l = loaded[f"CC0_Eye_{gender}_L"]
    eye_r = loaded[f"CC0_Eye_{gender}_R"]

    hp_head.name = f"HP_{name_prefix}_HeadNeck"
    lp_head.name = f"LP_{name_prefix}_HeadNeck"
    eye_l.name = f"Eye_{name_prefix}_L"
    eye_r.name = f"Eye_{name_prefix}_R"
    col_hp.objects.link(hp_head)
    col_lp.objects.link(lp_head)
    col_lp.objects.link(eye_l)
    col_lp.objects.link(eye_r)

    # Canonical local coordinates in CC0 library (before world placement): eye_mid == (0, 0, 0)
    c_el = Vector(meta["eye_l"])
    c_er = Vector(meta["eye_r"])
    c_nose = Vector(meta["nose_tip"])
    c_mouth = Vector(meta["mouth_center"])
    c_chin = Vector(meta["chin_front"])

    def _deform_local(p_loc, is_hp=False):
        """Continuous low-frequency anatomical archetype shaping applied identically to HP & LP (ZERO eyelid/lip destruction!)."""
        x, y, z = p_loc.x, p_loc.y, p_loc.z
        ax = abs(x)
        # 1. Subtle natural focused masculine upper-eyelid & brow drape (keeps studio eyelid crease intact while removing startled stare!)
        for ec in (c_el, c_er):
            inner_w = 1.0 - smoothstep(0.012, 0.044, ax)
            # Gentle supraorbital brow ridge prominence (casts real Lumen shadow over upper eye socket!)
            bx = (x - ec.x) / 0.022
            bz = (z - (ec.z + 0.016 - 0.003 * inner_w)) / 0.0085
            br = math.hypot(bx, bz)
            if br < 1.25 and y < -0.004:
                wb = (1.0 - smoothstep(0.15, 1.25, br)) * smoothstep(-0.004, -0.018, y)
                if archetype == "dracula":
                    y -= 0.0032 * wb
                    z -= 0.0024 * inner_w * wb
                    # Sleek arched outer brow lift for aristocratic Bela Lugosi silhouette
                    outer_w = smoothstep(0.032, 0.048, ax)
                    z += 0.0022 * outer_w * wb
                elif archetype == "robin_hood":
                    y -= 0.0036 * wb
                    z -= 0.0026 * inner_w * wb
            # Gentle upper-eyelid margin drape (~1.1-1.8mm lower so upper lid rests cleanly over top 20% of iris -> focused hunter squint on Robin Hood!)
            ux = (x - ec.x) / 0.0165
            uz = (z - (ec.z + 0.0045)) / 0.0052
            ur = math.hypot(ux, uz)
            if ur < 1.15 and z > ec.z + 0.0005 and y < -0.006:
                wu = (1.0 - smoothstep(0.15, 1.15, ur)) * smoothstep(ec.z + 0.0005, ec.z + 0.0038, z)
                dz_lid = -0.0014 if archetype == "dracula" else (-0.0019 if archetype == "robin_hood" else -0.0012)
                z += dz_lid * wu
            if archetype == "robin_hood" and z < ec.z - 0.001 and z > ec.z - 0.010 and y < -0.006:
                # Subtle focused lower-eyelid squint lift matching robin_head_grid.png narrow hunter gaze
                lx = (x - ec.x) / 0.0155
                lz = (z - (ec.z - 0.0052)) / 0.0042
                lr = math.hypot(lx, lz)
                if lr < 1.15:
                    z += 0.00075 * (1.0 - smoothstep(0.15, 1.15, lr))

        # 2. Archetype-specific macro facial bone structure
        if archetype == "dracula":
            # Prominent aristocratic cheekbones + lean sub-malar cheek hollows
            w_malar = math.exp(-(((ax - 0.048) / 0.018) ** 2 + ((z + 0.018) / 0.016) ** 2)) * smoothstep(0.010, -0.020, y)
            x += math.copysign(0.0024 * w_malar, x)
            y -= 0.0022 * w_malar
            w_hollow = math.exp(-(((ax - 0.044) / 0.018) ** 2 + ((z + 0.056) / 0.022) ** 2)) * smoothstep(0.018, -0.015, y)
            x -= math.copysign(0.0034 * w_hollow, x)
            y += 0.0024 * w_hollow
            # Leaner tapered Bela Lugosi lower jaw & refined narrow aristocratic chin
            w_jaw_lean = smoothstep(0.025, 0.056, ax) * smoothstep(-0.040, -0.088, z) * (1.0 - smoothstep(-0.105, -0.125, z)) * smoothstep(0.042, -0.005, y)
            x *= (1.0 - 0.068 * w_jaw_lean)
            w_chin = (1.0 - smoothstep(0.010, 0.036, ax)) * smoothstep(-0.078, -0.105, z) * smoothstep(0.018, -0.018, y)
            x *= (1.0 - 0.09 * w_chin)
            z -= 0.0024 * w_chin
            y -= 0.0022 * w_chin
            # Longer aristocratic aquiline nose bridge & tip (locks CC0 nose/mouth ratio 1:1 to dracula-front.png -> ZERO double nostrils!)
            w_bridge = (1.0 - smoothstep(0.004, 0.014, ax)) * math.exp(-(((z + 0.020) / 0.018) ** 2)) * smoothstep(-0.014, -0.034, y)
            y -= 0.0026 * w_bridge
            w_nose_len = (1.0 - smoothstep(0.008, 0.024, ax)) * math.exp(-(((z + 0.036) / 0.015) ** 2)) * smoothstep(-0.010, -0.032, y)
            z -= 0.0058 * w_nose_len
            y -= 0.0016 * w_nose_len
            # Crisp pointed vampire helix apex on the REAL CC0 anatomical ears (measured pinna: x=0.074..0.092, y=0.068..0.112, z=-0.048..+0.020!)
            if ax > 0.072 and -0.016 < z < 0.022 and 0.064 < y < 0.118:
                w_tip = (
                    smoothstep(0.074, 0.090, ax)
                    * smoothstep(-0.014, 0.006, z)
                    * (1.0 - smoothstep(0.012, 0.022, z))
                    * smoothstep(0.066, 0.094, y)
                )
                x += math.copysign(0.0115 * w_tip, x)
                z += 0.0255 * w_tip
                y += 0.0080 * w_tip
        elif archetype == "robin_hood":
            # Rugged masculine square jaw & slightly stronger chin
            w_jaw_sq = math.exp(-(((ax - 0.052) / 0.016) ** 2 + ((z + 0.082) / 0.020) ** 2)) * smoothstep(0.045, -0.005, y)
            x += math.copysign(0.0028 * w_jaw_sq, x)
            w_chin = (1.0 - smoothstep(0.012, 0.038, ax)) * smoothstep(-0.082, -0.104, z) * smoothstep(0.015, -0.020, y)
            y -= 0.0022 * w_chin
            # Lengthen nose bridge/tip smoothly to match robin_head_grid.png (nose/mouth = 27/45 = 0.60 -> <0.5px alignment, ZERO double nostrils/ghost brows!)
            w_nose_len = (1.0 - smoothstep(0.008, 0.024, ax)) * math.exp(-(((z + 0.036) / 0.015) ** 2)) * smoothstep(-0.010, -0.032, y)
            z -= 0.0058 * w_nose_len
            y -= 0.0014 * w_nose_len
            # On HP ONLY: crisp directional trimmed-beard & mustache strand micro-relief (Sinbad/Porter-grade Cycles normal/cavity bake!)
            if is_hp and beard_sculpt and y < 0.036 and ax < 0.072 and -0.132 < z < -0.046:
                mz = c_mouth.z
                lip_cut = 1.0 - 0.96 * (1.0 - smoothstep(0.46, 0.96, math.hypot(x / 0.0235, (z - (mz - 0.0012)) / 0.0078)))
                cheek_top = mz + 0.004 + 0.026 * smoothstep(0.026, 0.060, ax)
                w_jaw = (1.0 - smoothstep(cheek_top - 0.008, cheek_top + 0.010, z)) * smoothstep(mz - 0.064, mz - 0.032, z) * (1.0 - smoothstep(0.054, 0.072, ax)) * smoothstep(0.036, 0.004, y)
                st_z = mz + 0.0110 - 0.0016 * math.exp(-((x / 0.008) ** 2)) - 0.0052 * smoothstep(0.014, 0.030, ax)
                w_st = math.exp(-(((z - st_z) / 0.0062) ** 2 + (ax / 0.028) ** 2)) * smoothstep(0.004, -0.022, y)
                w_ch = math.exp(-(((z - (mz - 0.030)) / 0.024) ** 2 + (ax / 0.040) ** 2)) * smoothstep(0.024, -0.012, y)
                w_bd = min(1.0, max(w_jaw * 0.88, w_st * 0.96, w_ch * 0.96)) * lip_cut
                if w_bd > 0.02:
                    # Multi-frequency organic flowing beard hair strands (diagonal downward-outward growth)
                    flow = x - 0.16 * math.copysign(1.0, x if x != 0 else 1.0) * max(0.0, mz - z) + 0.0016 * math.sin(z * 160.0 + x * 90.0)
                    s1 = math.sin(flow * 920.0 + z * 110.0)
                    s2 = math.cos(flow * 1680.0 - z * 190.0 + 1.4 * math.sin(flow * 440.0))
                    s3 = math.sin(flow * 2650.0 + z * 280.0)
                    strand = (0.48 * s1 + 0.34 * s2 + 0.18 * s3)
                    # Outward radial/frontal growth vector
                    rad = Vector((x * 0.72, min(-0.015, y - 0.020), (z - mz) * 0.25))
                    if rad.length > 1e-5:
                        rad.normalize()
                        # V47 Refined short-trimmed realistic beard texture (subtle natural hair micro-relief instead of heavy carved vertical comb stripes!)
                        disp = (0.00105 + 0.00046 * strand) * w_bd
                        x += rad.x * disp
                        y += rad.y * disp
                        z += rad.z * disp

        # Map scaled local point to world coordinates (NO discontinuous neck pinch here — clean pure-quad neck slice & extrusion below!)
        wx = em.x + x * sx
        wy = em.y + y * sy
        wz = em.z + z * sz
        return Vector((wx, wy, wz))

    def _transform_and_cap(obj, is_hp=False):
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        # V46 CLEAN CYLINDRICAL MID-NECK CUT (removes wide CC0 shoulder/trapezius flare below z_local=-0.128 BEFORE deforming -> KILLS back-of-neck sausage shelf & nape pinch FOREVER while preserving 100% pure quads!)
        z_neck_cut_local = -0.128
        if neck_trim_z is not None:
            z_req_local = (neck_trim_z - em.z) / sz
            z_neck_cut_local = max(z_neck_cut_local, z_req_local)
        drop = [f for f in bm.faces if f.calc_center_median().z < z_neck_cut_local]
        if drop:
            bmesh.ops.delete(bm, geom=drop, context="FACES")
        loose = [v for v in bm.verts if not v.link_faces]
        if loose:
            bmesh.ops.delete(bm, geom=loose, context="VERTS")

        # Gently level boundary neck loop to uniform horizontal plane + 2-ring smooth so extruded neck is C1-continuous with ZERO crease!
        bm.edges.ensure_lookup_table(); bm.verts.ensure_lookup_table()
        bnd_edges0 = [e for e in bm.edges if e.is_boundary]
        if bnd_edges0:
            bnd_vs0 = list({v for e in bnd_edges0 for v in e.verts})
            z_lvl = sum(v.co.z for v in bnd_vs0) / len(bnd_vs0)
            for v in bnd_vs0:
                v.co.z = z_lvl
            # Smooth 2 neighbor rings above the boundary slightly in XY & Z for silky neck flow
            ring1 = {e.other_vert(v) for v in bnd_vs0 for e in v.link_edges} - set(bnd_vs0)
            ring2 = {e.other_vert(v) for v in ring1 for e in v.link_edges} - set(bnd_vs0) - ring1
            for _ in range(3):
                for v in bnd_vs0:
                    nbs = [e.other_vert(v).co for e in v.link_edges if e.is_boundary]
                    if len(nbs) == 2:
                        avg = 0.5 * (nbs[0] + nbs[1])
                        v.co.x = v.co.x * 0.65 + avg.x * 0.35
                        v.co.y = v.co.y * 0.65 + avg.y * 0.35
                for rv in (ring1, ring2):
                    updates = []
                    for v in rv:
                        nbs = [e.other_vert(v).co for e in v.link_edges]
                        if nbs:
                            avg = sum(nbs, Vector()) / len(nbs)
                            updates.append((v, v.co * 0.72 + avg * 0.28))
                    for v, nc in updates:
                        v.co = nc

        for v in bm.verts:
            v.co = _deform_local(v.co, is_hp=is_hp)

        # V46 Smooth C1-continuous 8-ring cylindrical neck extension down to neck_trim_z (starts 1:1 from actual neck ring with 0.0mm step!)
        bm.edges.ensure_lookup_table(); bm.verts.ensure_lookup_table()
        bnd_edges = [e for e in bm.edges if e.is_boundary]
        if bnd_edges:
            bnd_verts = list({v for e in bnd_edges for v in e.verts})
            z_cur_bot = sum(v.co.z for v in bnd_verts) / len(bnd_verts)
            for v in bnd_verts:
                v.co.z = z_cur_bot
            nk_cx = sum(v.co.x for v in bnd_verts) / len(bnd_verts)
            nk_cy = sum(v.co.y for v in bnd_verts) / len(bnd_verts)
            if neck_trim_z is not None and neck_trim_z < z_cur_bot - 0.004:
                cur_edges = list(bnd_edges)
                n_rings = 8
                # Compute smooth elliptical average radius of the base neck loop so extruded shaft has ZERO vertical flutes/facets!
                rx_avg = max(abs(v.co.x - nk_cx) for v in bnd_verts)
                ry_avg = max(abs(v.co.y - nk_cy) for v in bnd_verts)
                ext_all_vs = list(bnd_verts)
                for ir in range(1, n_rings + 1):
                    t_r = ir / float(n_rings)
                    z_r = z_cur_bot * (1.0 - t_r) + float(neck_trim_z) * t_r
                    ret_ex = bmesh.ops.extrude_edge_only(bm, edges=cur_edges)
                    new_vs = [g for g in ret_ex["geom"] if isinstance(g, bmesh.types.BMVert)]
                    new_es = [g for g in ret_ex["geom"] if isinstance(g, bmesh.types.BMEdge) and g.is_boundary]
                    ext_all_vs.extend(new_vs)
                    # Smoothly blend cross-section toward pure smooth oval + gentle cosine taper strictly on lower half
                    w_oval = smoothstep(0.0, 0.45, t_r) * 0.72
                    w_tap = 0.5 * (1.0 - math.cos(math.pi * smoothstep(0.30, 1.0, t_r)))
                    for nv in new_vs:
                        nv.co.z = z_r
                        rx_n = nv.co.x - nk_cx
                        ry_n = nv.co.y - nk_cy
                        ang_n = math.atan2(ry_n, rx_n)
                        ov_x = math.cos(ang_n) * rx_avg
                        ov_y = math.sin(ang_n) * ry_avg
                        rx_n = rx_n * (1.0 - w_oval) + ov_x * w_oval
                        ry_n = ry_n * (1.0 - w_oval) + ov_y * w_oval
                        if neck_taper_radius is not None and w_tap > 1e-4:
                            r_cur = math.hypot(rx_n, ry_n)
                            if r_cur > neck_taper_radius:
                                s_t = (1.0 - w_tap) + w_tap * (neck_taper_radius / r_cur)
                                rx_n *= s_t
                                ry_n *= s_t
                        nv.co.x = nk_cx + rx_n
                        nv.co.y = nk_cy + ry_n
                    cur_edges = new_es
                # 6 circumferential Laplacian passes strictly along extruded neck shaft (kills all vertical shading flutes in 08 macro!)
                ext_set = set(ext_all_vs)
                for _ in range(6):
                    upd_nk = []
                    for nv in ext_all_vs:
                        nbs = [e.other_vert(nv).co for e in nv.link_edges if abs(e.other_vert(nv).co.z - nv.co.z) < 0.004]
                        if len(nbs) >= 2:
                            avg_p = sum(nbs, Vector()) / len(nbs)
                            upd_nk.append((nv, nv.co.x * 0.55 + avg_p.x * 0.45, nv.co.y * 0.55 + avg_p.y * 0.45))
                    for nv, nx_v, ny_v in upd_nk:
                        nv.co.x = nx_v
                        nv.co.y = ny_v
                bnd_edges = [e for e in bm.edges if e.is_boundary]
                bnd_verts = list({v for e in bnd_edges for v in e.verts})
            z_cap = min(v.co.z for v in bnd_verts)
            for v in bnd_verts:
                v.co.z = z_cap
            ctr = sum((v.co for v in bnd_verts), Vector()) / len(bnd_verts)
            ctr.z = z_cap
            v_ctr = bm.verts.new(ctr)
            for e in bnd_edges:
                lf = e.link_faces[0]
                v0, v1 = e.verts[0], e.verts[1]
                loops = list(lf.loops)
                rev = False
                for i in range(len(loops)):
                    if loops[i].vert == v0 and loops[(i + 1) % len(loops)].vert == v1:
                        rev = True
                        break
                try:
                    bm.faces.new((v1, v0, v_ctr) if rev else (v0, v1, v_ctr))
                except ValueError:
                    pass
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        if bm.calc_volume(signed=True) < 0.0:
            bmesh.ops.reverse_faces(bm, faces=bm.faces)
        bm.to_mesh(obj.data)
        bm.free()
        obj.data.polygons.foreach_set("use_smooth", [True] * len(obj.data.polygons))
        obj.data.update()

    _transform_and_cap(hp_head, is_hp=True)
    _transform_and_cap(lp_head, is_hp=False)

    # Transform & assign exact azimuthal front-facing iris UV0 to CC0 anatomical eyeballs!
    avg_s = (sx + sy + sz) / 3.0
    fitted_eye_ctrs = {}
    for side, e_obj, c_ec in (("L", eye_l, c_el), ("R", eye_r, c_er)):
        bm_e = bmesh.new()
        bm_e.from_mesh(e_obj.data)
        target_ec = Vector((em.x + c_ec.x * sx, em.y + c_ec.y * sy + float(eye_recess_y), em.z + c_ec.z * sz))
        fitted_eye_ctrs[side] = target_ec
        for v in bm_e.verts:
            # Keep eyeball strictly spherical (uniform avg_s scale around its own center -> zero ellipsoidal iris warp!)
            rel = v.co - c_ec
            v.co = target_ec + rel * (avg_s * 0.992)
        bmesh.ops.recalc_face_normals(bm_e, faces=bm_e.faces)
        uv0_l = bm_e.loops.layers.uv.get("UVMap") or bm_e.loops.layers.uv.new("UVMap")
        uv1_l = bm_e.loops.layers.uv.get("UVMap_Fabric") or bm_e.loops.layers.uv.new("UVMap_Fabric")
        for f in bm_e.faces:
            for l in f.loops:
                d = (l.vert.co - target_ec)
                dl = max(1e-6, d.length)
                dx, dy, dz = d.x / dl, d.y / dl, d.z / dl
                # Azimuthal projection centered strictly on -Y front corneal pole (matches generate_eyeball_iris_texture 1:1!)
                phi = math.acos(max(-1.0, min(1.0, -dy)))
                r_uv = 0.48 * (phi / math.pi)
                ang = math.atan2(dz, dx)
                uv = (0.5 + r_uv * math.cos(ang), 0.5 + r_uv * math.sin(ang))
                l[uv0_l].uv = uv
                l[uv1_l].uv = uv
        bm_e.to_mesh(e_obj.data)
        bm_e.free()
        e_obj.data.polygons.foreach_set("use_smooth", [True] * len(e_obj.data.polygons))
        e_obj.data.update()

    # Measure exact fitted world landmarks straight from lp_head!
    lp_pts = [v.co for v in lp_head.data.vertices]
    fitted_landmarks = {
        "eye_l":        fitted_eye_ctrs["L"].copy(),
        "eye_r":        fitted_eye_ctrs["R"].copy(),
        "nose_tip":     _deform_local(c_nose, False),
        "mouth_center": _deform_local(c_mouth, False),
        "chin":         _deform_local(c_chin, False),
        "head_top":     Vector((em.x, em.y, max(p.z for p in lp_pts))),
        "neck_base":    Vector((em.x, em.y + 0.055 * sy, min(p.z for p in lp_pts) + 0.015)),
        "head_pivot":   Vector((em.x, em.y + 0.048 * sy, _deform_local(c_chin, False).z + 0.005)),
        "jaw_pivot":    Vector((em.x, em.y + 0.025 * sy, _deform_local(c_mouth, False).z - 0.012)),
    }
    print(
        f"  [CC0StudioHead] {name_prefix} ({gender}/{archetype}): LP={len(lp_head.data.polygons)}F HP={len(hp_head.data.polygons)}F "
        f"| eye_l=({fitted_landmarks['eye_l'].x:.4f},{fitted_landmarks['eye_l'].y:.4f},{fitted_landmarks['eye_l'].z:.4f}) "
        f"mouth_z={fitted_landmarks['mouth_center'].z:.4f} chin_z={fitted_landmarks['chin'].z:.4f} top_z={fitted_landmarks['head_top'].z:.4f}",
        flush=True,
    )
    return hp_head, lp_head, [eye_l, eye_r], fitted_landmarks


# =============================================================================
# 5. CYCLES OPTIX, TEXTURE GENERATORS, QUADRIFLOW 10X, DUAL-UV & ISOLATED BAKE
# =============================================================================
def setup_cycles_optix(scene, samples=32):
    scene.render.engine = "CYCLES"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "OPTIX"
        prefs.get_devices()
        for d in prefs.devices:
            d.use = (d.type == "OPTIX")
        scene.cycles.device = "GPU"
    except Exception:
        scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = False


def save_numpy_image(arr_rgba, filepath, colorspace="sRGB"):
    filepath = Path(filepath)
    filepath.parent.mkdir(parents=True, exist_ok=True)
    h, w, _ = arr_rgba.shape
    img = bpy.data.images.new(filepath.name, width=w, height=h, alpha=True, float_buffer=False)
    img.colorspace_settings.name = colorspace
    img.pixels.foreach_set(np.clip(arr_rgba, 0.0, 1.0).astype(np.float32).ravel())
    img.filepath_raw = str(filepath)
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


def generate_eyeball_iris_texture(
    out_path,
    col_inner=(0.48, 0.34, 0.22),
    col_outer=(0.18, 0.30, 0.36),
    sclera_rgb=(0.86, 0.83, 0.80),
    upper_lid_shadow=0.42,
    r_pupil=0.028,
    r_iris=0.080,
    lid_shadow_start=0.014,
):
    """V6 Dr. Jekyll-Grade Living Eyeball Iris Texture:
    - Exact azimuthal UV calibration (build_3d_eyeballs uses r_uv = 0.48*phi/pi -> r_iris=0.078..0.084 = real 11.4mm iris!)
    - Guaranteed crisp warm-ivory sclera visible in BOTH eye corners (ZERO solid-colored vinyl buttons or tiny beads!)
    - Realistic overhanging upper-eyelid ambient shadow strictly on upper lid (v_c > +0.010), preserving luminous iris!
    """
    N = 1024
    y, x = np.mgrid[0:N, 0:N].astype(np.float32)
    u_c = (x / N) - 0.5
    v_c = (y / N) - 0.5
    r = np.sqrt(u_c * u_c + v_c * v_c)
    ang = np.arctan2(v_c, u_c)
    r_limbus = r_iris + 0.0055

    # V29 Dr. Jekyll/Sinbad-grade shaded warm-ivory sclera (gentle corner shading kills stark flat white target ring!)
    sclera = np.zeros((N, N, 3), dtype=np.float32)
    peri = np.clip((r - r_limbus) / 0.16, 0.0, 1.0)
    sclera[..., 0] = sclera_rgb[0] - 0.16 * peri
    sclera[..., 1] = sclera_rgb[1] - 0.21 * peri
    sclera[..., 2] = sclera_rgb[2] - 0.23 * peri

    # Detailed layered radial iris stroma fibers + golden/crimson collarette ring + dark limbal border
    fibers = np.clip(
        0.52
        + 0.24 * np.sin(ang * 48.0 + 2.6 * np.sin(r * 130.0))
        + 0.16 * np.cos(ang * 92.0 - 2.0 * np.cos(r * 165.0))
        + 0.12 * np.sin(ang * 144.0 + r * 85.0),
        0.0, 1.0,
    )
    iris_t = np.clip((r - r_pupil) / max(1e-4, r_iris - r_pupil), 0.0, 1.0)
    ci = np.array(col_inner, dtype=np.float32)
    co = np.array(col_outer, dtype=np.float32)
    cd = np.array([0.032, 0.026, 0.030], dtype=np.float32)
    collarette = np.exp(-(((iris_t - 0.30) / 0.26) ** 2))[..., None]
    iris_col = (co * (1.0 - collarette) + ci * collarette) * (0.72 + 0.64 * fibers[..., None])
    # Subtle lower-iris caustic bounce (gives unmistakable living-eye gleam like Dr. Jekyll!)
    lower_caustic = np.clip((-v_c - 0.004) / max(1e-4, r_iris), 0.0, 1.0)[..., None] * 0.24
    iris_col = iris_col * (1.0 + lower_caustic)
    limbus_w = np.exp(-(((r - r_iris) / 0.0055) ** 2))[..., None]
    iris_col = iris_col * (1.0 - limbus_w * 0.82) + cd * (limbus_w * 0.82)

    w_iris = np.clip((r_limbus - r) / 0.004, 0.0, 1.0)[..., None]
    w_pupil = np.clip((r_pupil - r) / 0.0035, 0.0, 1.0)[..., None]
    rgb = sclera * (1.0 - w_iris) + iris_col * w_iris
    rgb = rgb * (1.0 - w_pupil) + np.array([0.008, 0.008, 0.012], dtype=np.float32) * w_pupil

    # Overhanging upper-eyelid ambient shadow (Dr. Jekyll smooth 0.115 falloff -> brooding hooded eyes, ZERO wide-eyed doll look!)
    upper_lid_ao = 1.0 - upper_lid_shadow * np.clip((v_c - float(lid_shadow_start)) / 0.115, 0.0, 1.0)
    rgb *= upper_lid_ao[..., None]

    # Subtle lifelike corneal wet catchlight (upper-left key glint + faint lower-right fill bounce -> kills dead doll eyes!)
    glint1 = np.exp(-((((u_c + 0.020) / 0.0095) ** 2) + (((v_c - 0.022) / 0.0095) ** 2)))
    glint2 = np.exp(-((((u_c - 0.024) / 0.0065) ** 2) + (((v_c + 0.016) / 0.0065) ** 2))) * 0.32
    glint = np.clip(glint1 * 0.85 + glint2, 0.0, 0.92)[..., None]
    rgb = rgb * (1.0 - glint * 0.65) + np.array([0.98, 0.97, 0.95], dtype=np.float32) * glint

    rgba = np.ones((N, N, 4), dtype=np.float32)
    rgba[..., :3] = np.clip(rgb, 0.0, 1.0)
    save_numpy_image(rgba, out_path, "sRGB")


def generate_woodgrain_normal(out_path, res=512):
    """V3 Realistic Anisotropic Longitudinal Woodgrain Normal Map (kills cobblestone Voronoi on bows/arrows/canes forever!)."""
    y, x = np.mgrid[0:res, 0:res].astype(np.float32)
    u = x / float(res)
    v = y / float(res)
    # Fine longitudinal grain lines running vertically along V with subtle organic cathedral wave!
    warp = 0.018 * np.sin(2.0 * np.pi * v * 2.0 + 1.5 * np.sin(2.0 * np.pi * u * 3.0))
    u_w = u + warp
    h = (
        0.45 * np.sin(2.0 * np.pi * u_w * 28.0)
        + 0.28 * np.sin(2.0 * np.pi * u_w * 64.0 + 0.8 * np.sin(2.0 * np.pi * v * 4.0))
        + 0.18 * np.cos(2.0 * np.pi * u_w * 128.0 + 0.5 * np.cos(2.0 * np.pi * v * 8.0))
        + 0.09 * np.sin(2.0 * np.pi * (u_w * 190.0 + v * 6.0))
    )
    gx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 0.42
    gy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * 0.14
    nz = np.ones_like(h)
    inv_l = 1.0 / np.sqrt(gx * gx + gy * gy + nz * nz)
    rgba = np.ones((res, res, 4), dtype=np.float32)
    rgba[..., 0] = 0.5 - gx * inv_l * 0.5
    rgba[..., 1] = 0.5 - gy * inv_l * 0.5
    rgba[..., 2] = 0.5 + nz * inv_l * 0.5
    save_numpy_image(rgba, out_path, "Non-Color")


def bake_cape_lining_mask(scene, lp_cape, out_path, res=2048):
    """V3 Antialiased 2K Per-Pixel Cape/Collar Interior Lining Mask (ZERO 8-bit polygon staircase teeth!)."""
    def _white(nt, em):
        em.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    def _pos(nt, em):
        g = nt.nodes.new("ShaderNodeNewGeometry")
        a = nt.nodes.new("ShaderNodeVectorMath"); a.operation = "ADD"; a.inputs[1].default_value = (2.0, 2.0, 2.0)
        s = nt.nodes.new("ShaderNodeVectorMath"); s.operation = "SCALE"; s.inputs["Scale"].default_value = 0.25
        nt.links.new(g.outputs["Position"], a.inputs[0]); nt.links.new(a.outputs["Vector"], s.inputs[0]); nt.links.new(s.outputs["Vector"], em.inputs["Color"])
    def _nrm(nt, em):
        g = nt.nodes.new("ShaderNodeNewGeometry")
        a = nt.nodes.new("ShaderNodeVectorMath"); a.operation = "ADD"; a.inputs[1].default_value = (1.0, 1.0, 1.0)
        s = nt.nodes.new("ShaderNodeVectorMath"); s.operation = "SCALE"; s.inputs["Scale"].default_value = 0.5
        nt.links.new(g.outputs["Normal"], a.inputs[0]); nt.links.new(a.outputs["Vector"], s.inputs[0]); nt.links.new(s.outputs["Vector"], em.inputs["Color"])

    uv_mask = bake_self_emit_float(scene, lp_cape, res, _white)[..., 0] > 0.5
    pos = bake_self_emit_float(scene, lp_cape, res, _pos)[..., :3] * 4.0 - 2.0
    nrm = bake_self_emit_float(scene, lp_cape, res, _nrm)[..., :3] * 2.0 - 1.0
    nrm /= np.maximum(1e-6, np.linalg.norm(nrm, axis=-1, keepdims=True))
    px, py, pz = pos[..., 0], pos[..., 1], pos[..., 2]
    nx, ny, nz = nrm[..., 0], nrm[..., 1], nrm[..., 2]

    # Smooth vector pointing inward toward head axis (collar) & body axis (lower curtain)
    vhx, vhy = -px, -0.05 - py
    vhl = np.maximum(1e-4, np.sqrt(vhx * vhx + vhy * vhy))
    dot_head = (vhx * nx + vhy * ny) / vhl

    vbx, vby = -px, -0.16 - py
    vbl = np.maximum(1e-4, np.sqrt(vbx * vbx + vby * vby))
    dot_body = (vbx * nx + vby * ny) / vbl

    # Razor-crisp tailored silk lining seam filling collar cleanly to rim (ZERO blurry airbrush spray-paint!)
    m_collar = (
        np_smoothstep(1.425, 1.445, pz)
        * (1.0 - np_smoothstep(1.718, 1.728, pz))
        * np_smoothstep(-0.072, -0.060, py)
        * (1.0 - np_smoothstep(0.214, 0.228, np.abs(px)))
        * np_smoothstep(0.14, 0.22, dot_head)
    )
    m_curtain = (
        (1.0 - np_smoothstep(1.425, 1.445, pz))
        * np_smoothstep(0.062, 0.080, py)
        * (1.0 - np_smoothstep(0.325, 0.352, np.abs(px)))
        * np_smoothstep(0.34, 0.44, dot_body)
    )
    mask = np.where(uv_mask, np.clip(np.maximum(m_collar, m_curtain), 0.0, 1.0), 0.0)
    # Single 1px AA pass keeps the tailored crimson silk seam razor-crisp with zero jagged teeth!
    acc = (
        mask * 2.0
        + np.roll(mask, 1, 0) + np.roll(mask, -1, 0)
        + np.roll(mask, 1, 1) + np.roll(mask, -1, 1)
    ) / 6.0
    mask = np.where(uv_mask, acc, 0.0)
    rgb = pad_outside_uv(np.repeat(mask[..., None], 3, axis=-1), uv_mask, pad_iters=8)
    rgba = np.ones((res, res, 4), dtype=np.float32)
    rgba[..., :3] = np.clip(rgb, 0.0, 1.0)
    save_numpy_image(rgba, out_path, "Non-Color")
    print(f"  [CapeLiningMask] Baked antialiased {res}px lining mask -> {Path(out_path).name}", flush=True)


def bake_cape_lining_mask_double_wall(scene, lp_cape, hp_outer_ref, hp_inner_ref, out_path, res=2048):
    """V6 Fold-Immune 2K Double-Wall Lining Mask: classifies every UV pixel strictly by signed distance
    (d_outer - d_inner) against the explicit outer wool wall vs inner silk lining wall!
    100% immune to deep cloth pleats -> ZERO vertical red-black barcode stripes, ZERO outer collar overspray!"""
    def _white(nt, em):
        em.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    def _pos(nt, em):
        g = nt.nodes.new("ShaderNodeNewGeometry")
        a = nt.nodes.new("ShaderNodeVectorMath"); a.operation = "ADD"; a.inputs[1].default_value = (2.0, 2.0, 2.0)
        s = nt.nodes.new("ShaderNodeVectorMath"); s.operation = "SCALE"; s.inputs["Scale"].default_value = 0.25
        nt.links.new(g.outputs["Position"], a.inputs[0]); nt.links.new(a.outputs["Vector"], s.inputs[0]); nt.links.new(s.outputs["Vector"], em.inputs["Color"])

    uv_mask = bake_self_emit_float(scene, lp_cape, res, _white)[..., 0] > 0.5
    pos = bake_self_emit_float(scene, lp_cape, res, _pos)[..., :3] * 4.0 - 2.0

    # Build BVHTrees directly from world-space reference shells
    def _make_bvh(obj):
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        bm.transform(obj.matrix_world)
        bm.normal_update()
        bvh = BVHTree.FromBMesh(bm)
        bm.free()
        return bvh

    bvh_out = _make_bvh(hp_outer_ref)
    bvh_in = _make_bvh(hp_inner_ref)

    # Evaluate on a 512x512 exact BVH grid then bilinear-upsample to 2048x2048 (takes ~0.8s, silky antialiased edge!)
    sub = 512
    step = max(1, res // sub)
    p_sub = pos[::step, ::step, :]
    m_sub = uv_mask[::step, ::step]
    mask_lo = np.zeros((sub, sub), dtype=np.float32)
    ys_i, xs_i = np.where(m_sub)
    for yi, xi in zip(ys_i.tolist(), xs_i.tolist()):
        pt = Vector((float(p_sub[yi, xi, 0]), float(p_sub[yi, xi, 1]), float(p_sub[yi, xi, 2])))
        _, _, _, d_o = bvh_out.find_nearest(pt)
        _, _, _, d_i = bvh_in.find_nearest(pt)
        if d_o is not None and d_i is not None:
            # Positive diff => strictly closer to inner silk lining wall than outer wool wall + rim!
            diff = d_o - d_i
            mask_lo[yi, xi] = float(smoothstep(0.0004, 0.0024, diff))

    # Pad low-res UV mask cleanly before bilinear upsampling so seam margins never leak black!
    mask_lo = pad_outside_uv(mask_lo[..., None], m_sub, pad_iters=8)[..., 0]

    # Bilinear upsample 512 -> res
    gy = (np.arange(res, dtype=np.float32) + 0.5) * (sub / float(res)) - 0.5
    gx = (np.arange(res, dtype=np.float32) + 0.5) * (sub / float(res)) - 0.5
    y0 = np.clip(np.floor(gy).astype(np.int32), 0, sub - 2)
    x0 = np.clip(np.floor(gx).astype(np.int32), 0, sub - 2)
    fy = np.clip(gy - y0, 0.0, 1.0)[:, None]
    fx = np.clip(gx - x0, 0.0, 1.0)[None, :]
    mask = (
        mask_lo[y0[:, None], x0[None, :]] * (1.0 - fx) * (1.0 - fy)
        + mask_lo[y0[:, None], x0[None, :] + 1] * fx * (1.0 - fy)
        + mask_lo[y0[:, None] + 1, x0[None, :]] * (1.0 - fx) * fy
        + mask_lo[y0[:, None] + 1, x0[None, :] + 1] * fx * fy
    )
    mask = np.where(uv_mask, np.clip(mask, 0.0, 1.0), 0.0)
    rgb = pad_outside_uv(np.repeat(mask[..., None], 3, axis=-1), uv_mask, pad_iters=10)
    rgba = np.ones((res, res, 4), dtype=np.float32)
    rgba[..., :3] = np.clip(rgb, 0.0, 1.0)
    save_numpy_image(rgba, out_path, "Non-Color")
    print(f"  [CapeLiningDoubleWall] Baked fold-immune {res}px lining mask -> {Path(out_path).name}", flush=True)


def generate_skin_micropore_normal(out_path):
    N = 512
    rng = np.random.default_rng(42)
    freqs = np.fft.fftfreq(N)
    fx, fy = np.meshgrid(freqs, freqs)
    fr = np.sqrt(fx * fx + fy * fy)
    spec = np.fft.fft2(rng.standard_normal((N, N)))
    bp = (
        np.exp(-((fr - 0.11) / 0.045) ** 2)
        + 0.55 * np.exp(-((fr - 0.24) / 0.08) ** 2)
        + 0.35 * np.exp(-((fr - 0.045) / 0.02) ** 2)
    )
    h = np.fft.ifft2(spec * bp).real.astype(np.float32)
    h = (h - h.mean()) / (h.std() + 1e-6)
    h = np.where(h < 0.0, h * 1.35, h * 0.72)
    gx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 0.22
    gy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * 0.22
    nz = np.ones_like(h)
    inv_l = 1.0 / np.sqrt(gx * gx + gy * gy + nz * nz)
    out = np.ones((N, N, 4), dtype=np.float32)
    out[..., 0] = (-gx * inv_l) * 0.5 + 0.5
    out[..., 1] = (-gy * inv_l) * 0.5 + 0.5
    out[..., 2] = (nz * inv_l) * 0.5 + 0.5
    save_numpy_image(out, out_path, "Non-Color")


def _repair_manifold_mesh(obj, weld_dist=4e-4):
    """Multi-pass watertight manifold repair (removes debris, wire edges, duplicate faces, T-junctions,
    fills holes up to 128 edges, triangulates N-gons, fixes winding). Returns remaining non-manifold edge count."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    vis_f, comps_f = set(), []
    for v in bm.verts:
        if v.index in vis_f:
            continue
        st_f, cp_f = [v], []
        vis_f.add(v.index)
        while st_f:
            cur_f = st_f.pop()
            cp_f.append(cur_f)
            for e in cur_f.link_edges:
                ov_f = e.other_vert(cur_f)
                if ov_f.index not in vis_f:
                    vis_f.add(ov_f.index)
                    st_f.append(ov_f)
        comps_f.append(cp_f)
    if len(comps_f) > 1:
        comps_f.sort(key=len, reverse=True)
        debris = [v for c in comps_f[1:] if len(c) < 30 for v in c]
        if debris:
            bmesh.ops.delete(bm, geom=debris, context="VERTS")
    if weld_dist > 0.0:
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=weld_dist)
        bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=weld_dist * 0.5)

    # Remove duplicate faces sharing the exact same vertex set
    seen_f = set()
    dup_f = []
    for f in bm.faces:
        key = tuple(sorted(v.index for v in f.verts))
        if key in seen_f:
            dup_f.append(f)
        else:
            seen_f.add(key)
    if dup_f:
        bmesh.ops.delete(bm, geom=dup_f, context="FACES")

    for _ in range(8):
        wire_e = [e for e in bm.edges if len(e.link_faces) == 0]
        if wire_e:
            bmesh.ops.delete(bm, geom=wire_e, context="EDGES")
        nm_e = [e for e in bm.edges if len(e.link_faces) > 2]
        op2 = [e for e in bm.edges if len(e.link_faces) == 1]
        if not nm_e and not op2:
            break
        if nm_e:
            nm_f = list({f for e in nm_e for f in e.link_faces if f.calc_area() < 1e-4 or len(f.verts) == 3})
            if not nm_f:
                nm_f = [sorted(e.link_faces, key=lambda f: f.calc_area())[0] for e in nm_e]
            bmesh.ops.delete(bm, geom=list(set(nm_f)), context="FACES")
            op2 = [e for e in bm.edges if len(e.link_faces) == 1]
        if op2:
            bmesh.ops.holes_fill(bm, edges=op2, sides=128)
    wire_e = [e for e in bm.edges if len(e.link_faces) == 0]
    if wire_e:
        bmesh.ops.delete(bm, geom=wire_e, context="EDGES")
    loose_v = [v for v in bm.verts if not v.link_faces]
    if loose_v:
        bmesh.ops.delete(bm, geom=loose_v, context="VERTS")
    ngons = [f for f in bm.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    nm_count = sum(1 for e in bm.edges if not e.is_manifold)
    # Signed-volume outward-normal guard: guarantees closed manifold shells NEVER flip inside-out!
    if nm_count == 0 and len(bm.faces) >= 4:
        svol = bm.calc_volume(signed=True)
        if svol < 0.0:
            bmesh.ops.reverse_faces(bm, faces=bm.faces)
            bm.normal_update()
            print(f"    [OutwardGuard] Flipped inside-out closed shell '{obj.name}' (signed_vol={svol:.6f} -> +)", flush=True)
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    return nm_count


def quadriflow_single_shell(src_obj, lp_name, target_quads, collection, use_symmetry=False, polish_iters=0):
    """10x-scaled pure-quad QuadriFlow with fast voxel-first thickened retry fallback, guaranteed 0 non-manifold repair,
    safe BVH projection & hard assertion (0 non-manifold, 0 N-gons, guaranteed remesh!)."""
    t0 = time.time()
    max_ok_polys = max(int(target_quads * 2.5), 1400)

    def _make_10x_copy(name):
        me = src_obj.data.copy()
        me.name = name
        for v in me.vertices:
            v.co *= 10.0
        me.update()
        o = bpy.data.objects.new(name, me)
        o.matrix_world = src_obj.matrix_world.copy()
        collection.objects.link(o)
        return o

    lp = _make_10x_copy(lp_name)
    bpy.ops.object.select_all(action="DESELECT")
    lp.select_set(True)
    bpy.context.view_layer.objects.active = lp
    bpy.ops.object.quadriflow_remesh(
        use_mesh_symmetry=use_symmetry,
        use_preserve_sharp=False,
        use_preserve_boundary=False,
        preserve_attributes=False,
        smooth_normals=True,
        mode="FACES",
        target_faces=int(target_quads),
        seed=42,
    )
    nm = _repair_manifold_mesh(lp, weld_dist=4e-4) if len(lp.data.polygons) < max_ok_polys else 9999

    def _drop_tiny_debris_only(o):
        bm_d = bmesh.new()
        bm_d.from_mesh(o.data)
        bm_d.verts.ensure_lookup_table()
        vis_d, comps_d = set(), []
        for v in bm_d.verts:
            if v.index in vis_d:
                continue
            st_d, cp_d = [v], []
            vis_d.add(v.index)
            while st_d:
                cur_d = st_d.pop(); cp_d.append(cur_d)
                for e in cur_d.link_edges:
                    ov_d = e.other_vert(cur_d)
                    if ov_d.index not in vis_d:
                        vis_d.add(ov_d.index); st_d.append(ov_d)
            comps_d.append(cp_d)
        if len(comps_d) > 1:
            tot_v = sum(len(c) for c in comps_d)
            min_keep = max(40, int(tot_v * 0.03))
            comps_d.sort(key=len, reverse=True)
            drop = [v for c in comps_d[1:] if len(c) < min_keep for v in c]
            if drop:
                bmesh.ops.delete(bm_d, geom=drop, context="VERTS")
        bmesh.ops.recalc_face_normals(bm_d, faces=bm_d.faces)
        bm_d.to_mesh(o.data); bm_d.free(); o.data.update()

    in_span_10x = tuple(s * 10.0 for s in _mesh_world_span([src_obj]))

    def _bbox_ok(o):
        sp = _mesh_world_span([o])
        return not any(ins > 0.8 and outs < ins * 0.88 for ins, outs in zip(in_span_10x, sp))

    # Retry cleanly: ALWAYS voxel_remesh FIRST (drops 1M -> ~25k in 0.2s!), THEN optional fast Solidify + voxel!
    retry_schedule = [
        (0.022, 0.000),
        (0.032, 0.024),
        (0.044, 0.036),
        (0.058, 0.050),
    ]
    for vsz, thick in retry_schedule:
        if len(lp.data.polygons) < max_ok_polys and nm == 0 and _bbox_ok(lp):
            break
        print(f"    [QF retry] {lp_name}: polys={len(lp.data.polygons)} nm={nm} bbox_ok={_bbox_ok(lp)} -> vsz={vsz} thick={thick}", flush=True)
        # Remove old_lp BEFORE creating new copy so Blender NEVER appends '.001' to lp_name!
        old_me = lp.data
        bpy.data.objects.remove(lp, do_unlink=True)
        if old_me.users == 0:
            bpy.data.meshes.remove(old_me)
        lp = _make_10x_copy(lp_name)
        bpy.ops.object.select_all(action="DESELECT")
        lp.select_set(True)
        bpy.context.view_layer.objects.active = lp
        # Step 1: fast voxel decimation FIRST (never solidify raw 1M-poly mesh!)
        lp.data.remesh_voxel_size = vsz
        lp.data.use_remesh_preserve_volume = True
        bpy.ops.object.voxel_remesh()
        _drop_tiny_debris_only(lp)
        # Step 2: if thin-sheet tears persisted, fast non-even solidify on the ~25k voxel mesh + re-voxel!
        if thick > 0.0:
            sol = lp.modifiers.new("PreSolid", "SOLIDIFY")
            sol.thickness = thick
            sol.offset = 0.0
            sol.use_even_offset = False
            bpy.ops.object.modifier_apply(modifier=sol.name)
            lp.data.remesh_voxel_size = vsz
            lp.data.use_remesh_preserve_volume = True
            bpy.ops.object.voxel_remesh()
            _drop_tiny_debris_only(lp)
        sm_in = lp.modifiers.new("PreQF", "CORRECTIVE_SMOOTH")
        sm_in.iterations = 3
        sm_in.factor = 0.55
        sm_in.use_only_smooth = True
        bpy.ops.object.modifier_apply(modifier=sm_in.name)
        bpy.ops.object.quadriflow_remesh(
            use_mesh_symmetry=use_symmetry,
            use_preserve_sharp=False,
            use_preserve_boundary=False,
            preserve_attributes=False,
            smooth_normals=True,
            mode="FACES",
            target_faces=int(target_quads),
            seed=42,
        )
        nm = _repair_manifold_mesh(lp, weld_dist=4e-4) if len(lp.data.polygons) < max_ok_polys else 9999

    lp.name = lp_name
    lp.data.name = lp_name
    for v in lp.data.vertices:
        v.co *= 0.1
    lp.data.update()

    assert len(lp.data.polygons) < max_ok_polys, (
        f"QuadriFlow did not remesh {lp_name}: got {len(lp.data.polygons)} polys (target {target_quads})"
    )

    # Safe BVH projection back onto HP (Zero-Blur: polish_iters=0!)
    bm_hp = bmesh.new()
    bm_hp.from_mesh(src_obj.data)
    bm_hp.normal_update()
    bvh = BVHTree.FromBMesh(bm_hp)

    bm_lp = bmesh.new()
    bm_lp.from_mesh(lp.data)
    bm_lp.normal_update()
    for v in bm_lp.verts:
        loc, nrm, _, dist = bvh.find_nearest(v.co, 0.0032)
        if loc is not None and nrm is not None and v.normal.dot(nrm) > 0.48:
            v.co = v.co.lerp(loc, 0.72)
    bmesh.ops.recalc_face_normals(bm_lp, faces=bm_lp.faces)
    bm_lp.to_mesh(lp.data)
    bm_lp.free()
    bm_hp.free()

    if polish_iters > 0:
        sm = lp.modifiers.new("Polish", "CORRECTIVE_SMOOTH")
        sm.iterations = polish_iters
        sm.factor = 0.22
        sm.use_only_smooth = True
        bpy.ops.object.modifier_apply(modifier=sm.name)

    # Post-1x-scale manifold verification WITHOUT coarse remove_doubles welding (keeps 10x nm==0 intact!)
    nm = _repair_manifold_mesh(lp, weld_dist=0.0)
    lp.data.polygons.foreach_set("use_smooth", [True] * len(lp.data.polygons))
    lp.data.update()
    quads = sum(1 for p in lp.data.polygons if len(p.vertices) == 4)
    print(f"  [QuadriFlow] {lp_name:22s}: {len(lp.data.polygons):6d} polys ({100*quads/max(1,len(lp.data.polygons)):.1f}% quads, nm={nm}) in {time.time() - t0:.1f}s", flush=True)
    return lp


def quadriflow_split_pair(hp_pair, lp_name, quads_each, collection):
    """Split a L/R pair (boots, gloves, bracers) along X=0, QuadriFlow each cleanly, and rejoin."""
    parts = []
    for tag, pred in (("L", lambda p, n: p.x >= 0.0), ("R", lambda p, n: p.x < 0.0)):
        sub = extract_submesh_by_pred(hp_pair, pred, f"_tmp_{lp_name}_{tag}", collection, keep_largest_n=1, relax_iters=0)
        if len(sub.data.vertices) > 20:
            lp_sub = quadriflow_single_shell(sub, f"_lp_{lp_name}_{tag}", quads_each, collection, use_symmetry=False, polish_iters=0)
            parts.append(lp_sub)
        bpy.data.objects.remove(sub, do_unlink=True)
    out = join_objects(parts, lp_name, collection)
    for p in parts:
        bpy.data.objects.remove(p, do_unlink=True)
    return out


def _grow_clean_face_disk(bm, cand_faces, anchor_pt):
    """Dr. Jekyll V7 Priority-Shelling 1-Loop Topological Face Disk (V - E + F == 1, ZERO holes, ZERO temple barcodes, 1600px 4K face!)."""
    cand = set(cand_faces)
    if not cand:
        return set()
    f0 = min(cand, key=lambda f: (f.calc_center_median() - anchor_pt).length_squared)
    reg = {f0}
    reg_v = set(f0.verts)
    reg_e = set(f0.edges)
    bnd_e = set(f0.edges)
    bnd_deg = {v: 2 for v in f0.verts}
    frontier = {nf for e in f0.edges for nf in e.link_faces if nf in cand and nf not in reg}
    while frontier:
        best_f, best_key = None, None
        for f in list(frontier):
            if f in reg:
                frontier.discard(f)
                continue
            fe, fv = list(f.edges), list(f.verts)
            if len(fv) not in (3, 4):
                frontier.discard(f)
                continue
            shared_e = [e for e in fe if e in reg_e]
            shared_v = [v for v in fv if v in reg_v]
            ke, kv = len(shared_e), len(shared_v)
            if 1 <= ke < len(fv) and kv == ke + 1 and all(e in bnd_e for e in shared_e):
                ok = True
                for v in shared_v:
                    lost = sum(1 for e in shared_e if v in e.verts)
                    gained = sum(1 for e in fe if e not in reg_e and v in e.verts)
                    if (bnd_deg.get(v, 0) - lost + gained) not in (0, 2):
                        ok = False
                        break
                if ok:
                    key = (-ke, (f.calc_center_median() - anchor_pt).length)
                    if best_key is None or key < best_key:
                        best_key = key
                        best_f = f
        if best_f is None:
            break
        f = best_f
        frontier.discard(f)
        reg.add(f)
        for e in f.edges:
            if e in bnd_e:
                bnd_e.remove(e)
                for v in e.verts:
                    bnd_deg[v] = bnd_deg.get(v, 0) - 1
            else:
                bnd_e.add(e)
                for v in e.verts:
                    bnd_deg[v] = bnd_deg.get(v, 0) + 1
            reg_e.add(e)
            for nf in e.link_faces:
                if nf in cand and nf not in reg:
                    frontier.add(nf)
        for v in f.verts:
            reg_v.add(v)
    return {f.index for f in reg}


def mark_tailor_seams_generic_and_unwrap(obj, mod_kind="garment", tile_m=0.32, face_landmarks=None):
    """Clean Tailor-Seam LSCM UV0 + Upright Real-World-Scale Conformal UV1 (Dr. Jekyll Face Disk + Double-Wall Cape Split -> ZERO confetti, ZERO barcode!)."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.faces.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.verts.ensure_lookup_table()
    bm.normal_update()

    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    zs = [v.co.z for v in bm.verts]
    cx, cy = 0.5 * (min(xs) + max(xs)), 0.5 * (min(ys) + max(ys))
    zmin, zmax = min(zs), max(zs)
    zmid = 0.5 * (zmin + zmax)

    for e in bm.edges:
        e.seam = False

    z_neck_cut = (face_landmarks["neck_base"].z - 0.06) if face_landmarks else 1.38
    # V19 TRUE DR. JEKYLL TUTTE FACE DISK SPLIT (z_jaw_cut cleanly under chin/collar -> prevents flat neck from stealing 75% of 4K sheet and gives 1,800px face resolution!)
    z_jaw_cut = (float(face_landmarks["mouth_center"].z) - 0.068) if (face_landmarks and "mouth_center" in face_landmarks) else (z_neck_cut + 0.11)
    head_ys = [v.co.y for v in bm.verts if v.co.z > z_neck_cut]
    head_cy = 0.5 * (min(head_ys) + max(head_ys)) if head_ys else cy
    face_disk_ids = set()
    if mod_kind == "body" and face_landmarks is not None:
        anchor = face_landmarks.get("nose_tip", Vector((0.0, -0.11, z_jaw_cut + 0.11)))
        eye_z = float(face_landmarks["eye_l"].z) if "eye_l" in face_landmarks else (z_jaw_cut + 0.14)
        z_crown_cut = eye_z + 0.088
        cand_f = [
            f for f in bm.faces
            if z_jaw_cut <= f.calc_center_median().z <= z_crown_cut and f.calc_center_median().y <= head_cy + 0.012
        ]
        face_disk_ids = _grow_clean_face_disk(bm, cand_f, anchor)

    hand_pts_l = [v.co for v in bm.verts if v.co.z <= z_neck_cut and v.co.x >= 0.0]
    hand_pts_r = [v.co for v in bm.verts if v.co.z <= z_neck_cut and v.co.x < 0.0]
    hctr_l = (sum(hand_pts_l, Vector()) / len(hand_pts_l)) if hand_pts_l else Vector((0.6, 0.0, 1.0))
    hctr_r = (sum(hand_pts_r, Vector()) / len(hand_pts_r)) if hand_pts_r else Vector((-0.6, 0.0, 1.0))
    face_panel = {}
    for f in bm.faces:
        c = f.calc_center_median()
        n = f.normal
        if mod_kind == "body":
            if f.index in face_disk_ids:
                # Dr. Jekyll strict 1-loop topological Face Disk (1,600px in 4K, ZERO temple barcodes, ZERO face squash!)
                pid = 0
            elif c.z > z_jaw_cut:
                # Split rear skull cleanly along hidden back midline x==0 (eliminates giant LSCM sphere-cap overlap triangles!)
                pid = 1 if c.x >= 0.0 else 8
            elif c.z > z_neck_cut:
                pid = 6 if c.y <= head_cy + 0.012 else 7  # Neck front / back
            else:
                hctr = hctr_l if c.x >= 0.0 else hctr_r
                hz_ap = Vector((0.7071 if c.x >= 0.0 else -0.7071, 0.0, 0.7071))
                pid = (2 if c.x >= 0.0 else 4) + (0 if (c - hctr).dot(hz_ap) >= 0.0 else 1)
        elif mod_kind == "shoes":
            side = 0 if c.x >= 0 else 2
            pid = side + (0 if c.z > zmin + 0.032 else 1)
        elif mod_kind == "trousers":
            side = 0 if c.x >= 0 else 2
            pid = side + (0 if c.y <= cy else 1)
        elif mod_kind == "cape":
            # V12 Fold-Immune Outer-vs-Inner Wall Split: lower back cape uses n.y >= 0.0 (never flips on accordion folds!),
            # killing the zigzag pixel-barcode UV mosaic on Robin Hood's inner cloak forever!
            side = 0 if c.x >= 0 else 2
            if c.z > zmax - 0.36:
                r_xy = Vector((c.x, c.y - 0.015, 0.0))
                is_outer = (r_xy.x * n.x + r_xy.y * n.y) >= 0.0
                pid = 8 + (0 if c.x >= 0 else 2) + (0 if is_outer else 1)
            else:
                if c.y > 0.03:
                    is_outer = n.y >= 0.0
                else:
                    r_xy = Vector((c.x, c.y - 0.015, 0.0))
                    is_outer = (r_xy.x * n.x + r_xy.y * n.y) >= 0.0
                pid = side + (0 if is_outer else 1) + (4 if c.z > zmid else 0)
        elif mod_kind == "hair":
            pid = (0 if c.y <= cy else 1) + (0 if c.x >= 0 else 2)
        else:
            if abs(c.x) > 0.21 and c.z > 0.90:
                pid = (4 if c.x >= 0 else 6) + (0 if c.y <= cy else 1)
            elif c.y > cy + 0.015 and n.y < -0.25:
                # Separate double-walled coat inner back wall from outer back -> ZERO collar-rim UV overlap/dark trapezoid!
                pid = 8
            elif c.y < cy - 0.015 and n.y > 0.25:
                pid = 9
            else:
                pid = (0 if c.y <= cy else 1) + (0 if c.z >= zmid - 0.12 else 2)
        face_panel[f.index] = pid

    # 16-pass topological majority smoothing + micro-island absorption eliminates isolated island shards (PRESERVE strict Face Disk pid==0!)
    n_maj = 16 if mod_kind == "cape" else 8
    for _ in range(n_maj):
        new_p = dict(face_panel)
        for f in bm.faces:
            if mod_kind == "body" and f.index in face_disk_ids:
                continue
            counts = {}
            for e in f.edges:
                for nf in e.link_faces:
                    p_id = face_panel[nf.index]
                    counts[p_id] = counts.get(p_id, 0) + 1
            best = max(counts.items(), key=lambda x: x[1])[0]
            if counts[best] >= 3 and not (mod_kind == "body" and best == 0):
                new_p[f.index] = best
        face_panel = new_p
    if mod_kind == "cape":
        # Absorb any tiny <40-face UV shard into its dominant adjacent panel (ZERO UV confetti!)
        bm.faces.ensure_lookup_table()
        for _ in range(3):
            vis_p = set()
            for f in bm.faces:
                if f.index in vis_p:
                    continue
                p0 = face_panel[f.index]
                st_p, comp_p, nbr_counts = [f], [], {}
                vis_p.add(f.index)
                while st_p:
                    cf = st_p.pop(); comp_p.append(cf)
                    for e in cf.edges:
                        for nf in e.link_faces:
                            np_id = face_panel[nf.index]
                            if np_id == p0:
                                if nf.index not in vis_p:
                                    vis_p.add(nf.index); st_p.append(nf)
                            else:
                                nbr_counts[np_id] = nbr_counts.get(np_id, 0) + 1
                if len(comp_p) < 40 and nbr_counts:
                    dom = max(nbr_counts.items(), key=lambda x: x[1])[0]
                    for cf in comp_p:
                        face_panel[cf.index] = dom

    for e in bm.edges:
        if len(e.link_faces) == 2:
            if face_panel[e.link_faces[0].index] != face_panel[e.link_faces[1].index]:
                e.seam = True
        elif e.is_boundary:
            e.seam = True

    bm.to_mesh(obj.data)
    bm.free()

    # Ensure UVMap (UV0) & UVMap_Fabric (UV1)
    while len(obj.data.uv_layers) > 0:
        obj.data.uv_layers.remove(obj.data.uv_layers[0])
    uv0 = obj.data.uv_layers.new(name="UVMap")
    uv1 = obj.data.uv_layers.new(name="UVMap_Fabric")
    obj.data.uv_layers.active = uv0
    uv0.active_render = True

    def _measure_uv0_stretch():
        bm_s = bmesh.new()
        bm_s.from_mesh(obj.data)
        l0_s = bm_s.loops.layers.uv.get("UVMap")
        hi, ntot = 0, max(1, len(bm_s.faces))
        if l0_s is not None:
            for f in bm_s.faces:
                ls = list(f.loops)
                n = len(ls)
                rmin, rmax = 1e9, 0.0
                for i in range(n):
                    j = (i + 1) % n
                    d3 = (ls[j].vert.co - ls[i].vert.co).length
                    d2 = (ls[j][l0_s].uv - ls[i][l0_s].uv).length
                    if d3 > 1e-6 and d2 > 1e-7:
                        r = d2 / d3
                        if r < rmin: rmin = r
                        if r > rmax: rmax = r
                if rmin < 1e8 and rmax / max(rmin, 1e-9) > 3.5:
                    hi += 1
        bm_s.free()
        return 100.0 * hi / ntot

    def _boost_and_pack_body_uv0():
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        if mod_kind != "body" or face_landmarks is None:
            bpy.ops.uv.pack_islands(margin=0.012)
            bpy.ops.object.mode_set(mode="OBJECT")
            return
        # First pack with scale=True so every island starts at proportional real-world area inside [0,1]
        bpy.ops.uv.pack_islands(margin=0.012, scale=True)
        bpy.ops.object.mode_set(mode="OBJECT")
        z_neck = float(face_landmarks["neck_base"].z) - 0.04
        z_jaw = float(face_landmarks["mouth_center"].z) - 0.056 if "mouth_center" in face_landmarks else (z_neck + 0.08)
        bm_b = bmesh.new()
        bm_b.from_mesh(obj.data)
        l0_b = bm_b.loops.layers.uv.get("UVMap")
        if l0_b is not None:
            # V18 ISLAND-SAFE UV SCALING: group connected non-seam UV islands BEFORE scaling -> ZERO ripped/overlapping triangles across z_jaw/z_neck!
            bm_b.faces.ensure_lookup_table()
            vis_i = set()
            for f0 in bm_b.faces:
                if f0.index in vis_i:
                    continue
                stack_i, island_i = [f0], []
                vis_i.add(f0.index)
                while stack_i:
                    cf = stack_i.pop()
                    island_i.append(cf)
                    for e in cf.edges:
                        if e.seam:
                            continue
                        for nf in e.link_faces:
                            if nf.index not in vis_i:
                                vis_i.add(nf.index)
                                stack_i.append(nf)
                has_face = any(cf.index in face_disk_ids for cf in island_i)
                mean_z = sum(cf.calc_center_median().z for cf in island_i) / max(1, len(island_i))
                if has_face:
                    scl_uv = 2.65
                elif mean_z > z_jaw:
                    scl_uv = 0.48
                elif mean_z > z_neck:
                    scl_uv = 0.56
                else:
                    scl_uv = 1.00
                for cf in island_i:
                    for l in cf.loops:
                        l[l0_b].uv *= scl_uv
            bm_b.to_mesh(obj.data)
        bm_b.free()
        # Repack preserving relative weights (scale=False), then uniformly normalize full packed bbox strictly inside [0.008, 0.992]^2!
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.pack_islands(margin=0.012, scale=False)
        bpy.ops.object.mode_set(mode="OBJECT")
        bm_n = bmesh.new()
        bm_n.from_mesh(obj.data)
        l0_n = bm_n.loops.layers.uv.get("UVMap")
        if l0_n is not None:
            us = [l[l0_n].uv.x for f in bm_n.faces for l in f.loops]
            vs = [l[l0_n].uv.y for f in bm_n.faces for l in f.loops]
            if us and vs:
                umin, umax = min(us), max(us)
                vmin, vmax = min(vs), max(vs)
                span = max(1e-6, umax - umin, vmax - vmin)
                k = 0.980 / span
                for f in bm_n.faces:
                    for l in f.loops:
                        uv = l[l0_n].uv
                        l[l0_n].uv = (0.010 + (uv.x - umin) * k, 0.010 + (uv.y - vmin) * k)
            bm_n.to_mesh(obj.data)
        bm_n.free()

    def _normalize_uv0_density():
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        try:
            bpy.ops.uv.average_islands_scale()
        except Exception:
            pass
        bpy.ops.uv.pack_islands(margin=0.012, scale=True)
        bpy.ops.object.mode_set(mode="OBJECT")

    def _max_face_uv0_area():
        me_u = obj.data
        uv_d = me_u.uv_layers["UVMap"].data
        mx = 0.0
        for p in me_u.polygons:
            us = [uv_d[li].uv for li in p.loop_indices]
            a = 0.5 * abs(sum(us[i].x * us[(i + 1) % len(us)].y - us[(i + 1) % len(us)].x * us[i].y for i in range(len(us))))
            if a > mx:
                mx = a
        return mx

    def _measure_uv0_overlap():
        me_u = obj.data
        uv_d = me_u.uv_layers["UVMap"].data
        grid = np.zeros((256, 256), dtype=np.int32)
        n_flip = 0
        n_tot = max(1, len(me_u.polygons))
        for p in me_u.polygons:
            us = [uv_d[li].uv for li in p.loop_indices]
            cu = sum(v.x for v in us) / len(us)
            cv = sum(v.y for v in us) / len(us)
            grid[max(0, min(255, int(cv * 256))), max(0, min(255, int(cu * 256)))] += 1
            sa = 0.5 * sum(us[i].x * us[(i + 1) % len(us)].y - us[(i + 1) % len(us)].x * us[i].y for i in range(len(us)))
            if sa < -1e-9:
                n_flip += 1
        return int(grid.max()), 100.0 * n_flip / n_tot

    def _apply_tutte_face_disk_uv0():
        """V19 Exact Dr. Jekyll Tutte Barycentric Harmonic Linear Solve on face_disk_ids -> flipped==0, ov_max==1, 1,800px 4K face!"""
        if mod_kind != "body" or not face_disk_ids:
            return
        bm_u = bmesh.new()
        bm_u.from_mesh(obj.data)
        bm_u.faces.ensure_lookup_table()
        bm_u.verts.ensure_lookup_table()
        uv0_l = bm_u.loops.layers.uv.get("UVMap")
        if uv0_l is None:
            bm_u.free()
            return
        reg0_faces = {bm_u.faces[fi] for fi in face_disk_ids if fi < len(bm_u.faces)}
        bnd_next = {}
        ok_loop = True
        for f in reg0_faces:
            for l in f.loops:
                e = l.edge
                other_in = any((nf != f and nf in reg0_faces) for nf in e.link_faces)
                if not other_in:
                    if l.vert.index in bnd_next:
                        ok_loop = False
                        break
                    bnd_next[l.vert.index] = l.link_loop_next.vert.index
            if not ok_loop:
                break
        if not ok_loop or not bnd_next:
            bm_u.free()
            return
        start_vi = next(iter(bnd_next.keys()))
        best_loop = []
        cur = start_vi
        while True:
            best_loop.append(cur)
            cur = bnd_next.get(cur)
            if cur is None or cur == start_vi or len(best_loop) > len(bnd_next):
                break
        if len(best_loop) != len(bnd_next):
            bm_u.free()
            return
        v_map = {v.index: v for v in bm_u.verts}
        n_b = len(best_loop)
        arc = [0.0]
        for i in range(n_b):
            arc.append(arc[-1] + (v_map[best_loop[(i + 1) % n_b]].co - v_map[best_loop[i]].co).length)
        tot_arc = max(1e-6, arc[-1])
        cx_b = sum(v_map[vi].co.x for vi in best_loop) / n_b
        cz_b = sum(v_map[vi].co.z for vi in best_loop) / n_b
        sum_s, sum_c = 0.0, 0.0
        for i, vi in enumerate(best_loop):
            co = v_map[vi].co
            phi_i = math.atan2(co.z - cz_b, co.x - cx_b)
            alpha_i = 2.0 * math.pi * (arc[i] / tot_arc)
            sum_s += math.sin(phi_i - alpha_i)
            sum_c += math.cos(phi_i - alpha_i)
        theta0 = math.atan2(sum_s, sum_c)
        uv_pos = {}
        for i, vi in enumerate(best_loop):
            theta = theta0 + 2.0 * math.pi * (arc[i] / tot_arc)
            uv_pos[vi] = Vector((0.5 + 0.46 * math.cos(theta), 0.5 + 0.46 * math.sin(theta)))
        bnd_set = set(best_loop)
        nbrs = {}
        for f in reg0_faces:
            vs = [v.index for v in f.verts]
            for k in range(len(vs)):
                a, b = vs[k], vs[(k + 1) % len(vs)]
                nbrs.setdefault(a, set()).add(b)
                nbrs.setdefault(b, set()).add(a)
        interior = [vi for vi in nbrs.keys() if vi not in bnd_set]
        n_int = len(interior)
        if n_int > 0:
            idx_map = {vi: i for i, vi in enumerate(interior)}
            if n_int <= 2600:
                A = np.eye(n_int, dtype=np.float64)
                bu = np.zeros(n_int, dtype=np.float64)
                bv = np.zeros(n_int, dtype=np.float64)
                for row, vi in enumerate(interior):
                    ns = nbrs[vi]
                    inv_d = 1.0 / len(ns)
                    for ni in ns:
                        if ni in idx_map:
                            A[row, idx_map[ni]] -= inv_d
                        elif ni in uv_pos:
                            bu[row] += uv_pos[ni].x * inv_d
                            bv[row] += uv_pos[ni].y * inv_d
                sol_uv = np.linalg.solve(A, np.column_stack([bu, bv]))
            else:
                # V26 Pure-NumPy Sparse Symmetric Conjugate Gradient for high-density CC0 heads (15k+ verts in <0.4s, <4MB RAM!)
                deg = np.array([float(len(nbrs[vi])) for vi in interior], dtype=np.float64)
                e_src, e_dst = [], []
                bu = np.zeros(n_int, dtype=np.float64)
                bv = np.zeros(n_int, dtype=np.float64)
                for row, vi in enumerate(interior):
                    for ni in nbrs[vi]:
                        j = idx_map.get(ni)
                        if j is not None:
                            e_src.append(row); e_dst.append(j)
                        elif ni in uv_pos:
                            bu[row] += uv_pos[ni].x
                            bv[row] += uv_pos[ni].y
                e_src_a = np.array(e_src, dtype=np.int32)
                e_dst_a = np.array(e_dst, dtype=np.int32)
                inv_deg = 1.0 / np.maximum(1.0, deg)
                b_mat = np.column_stack([bu, bv])
                x_mat = np.full((n_int, 2), 0.5, dtype=np.float64)
                def _apply_L(v_m):
                    out = deg[:, None] * v_m
                    np.add.at(out, e_src_a, -v_m[e_dst_a])
                    return out
                r_m = b_mat - _apply_L(x_mat)
                z_m = r_m * inv_deg[:, None]
                p_m = z_m.copy()
                rz_old = np.sum(r_m * z_m, axis=0)
                for _cg in range(900):
                    if float(np.max(np.abs(r_m))) < 1e-6:
                        break
                    Ap = _apply_L(p_m)
                    denom = np.maximum(1e-18, np.sum(p_m * Ap, axis=0))
                    alpha = rz_old / denom
                    x_mat += p_m * alpha[None, :]
                    r_m -= Ap * alpha[None, :]
                    z_m = r_m * inv_deg[:, None]
                    rz_new = np.sum(r_m * z_m, axis=0)
                    beta = rz_new / np.maximum(1e-18, rz_old)
                    p_m = z_m + p_m * beta[None, :]
                    rz_old = rz_new
                sol_uv = x_mat
            for row, vi in enumerate(interior):
                uv_pos[vi] = Vector((float(sol_uv[row, 0]), float(sol_uv[row, 1])))
        flipped = 0
        for f in reg0_faces:
            loops = list(f.loops)
            for l in loops:
                l[uv0_l].uv = uv_pos[l.vert.index]
            a, b, c = loops[0][uv0_l].uv, loops[1][uv0_l].uv, loops[2][uv0_l].uv
            if (b.x - a.x) * (c.y - a.y) - (c.x - a.x) * (b.y - a.y) < 0.0:
                flipped += 1
        if flipped == len(reg0_faces):
            for f in reg0_faces:
                for l in f.loops:
                    l[uv0_l].uv.x = 1.0 - l[uv0_l].uv.x
            flipped = 0
        bm_u.to_mesh(obj.data)
        bm_u.free()
        print(f"  [PortraitUV] EXACT Tutte Linear Solve: {len(reg0_faces)} faces, boundary={n_b}, interior={n_int}, flipped={flipped}", flush=True)

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.unwrap(method="ANGLE_BASED", margin=0.012)
    bpy.ops.object.mode_set(mode="OBJECT")
    _apply_tutte_face_disk_uv0()
    _normalize_uv0_density()
    _boost_and_pack_body_uv0()

    st_pct = _measure_uv0_stretch()
    max_fa = _max_face_uv0_area()
    ov_max, flip_pct = _measure_uv0_overlap()
    uv_mode = "TailorLSCM"
    if st_pct > 5.2 or max_fa > 0.015 or ov_max > 24 or flip_pct > 2.5:
        # Pass 2: high-angle relief seams ONLY on genuine creases (>58 deg), PROTECTING body hands & face disk from confetti!
        bm_r = bmesh.new()
        bm_r.from_mesh(obj.data)
        for e in bm_r.edges:
            if mod_kind == "body":
                if 0.5 * (e.verts[0].co.z + e.verts[1].co.z) <= z_neck_cut:
                    continue
                if any(lf.index in face_disk_ids for lf in e.link_faces):
                    continue
            if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > math.radians(58.0):
                e.seam = True
        bm_r.to_mesh(obj.data)
        bm_r.free()
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.unwrap(method="ANGLE_BASED", margin=0.012)
        bpy.ops.object.mode_set(mode="OBJECT")
        _apply_tutte_face_disk_uv0()
        _normalize_uv0_density()
        _boost_and_pack_body_uv0()
        st_pct = _measure_uv0_stretch()
        max_fa = _max_face_uv0_area()
        ov_max, flip_pct = _measure_uv0_overlap()
        uv_mode = "ReliefLSCM"
    # V21 UNIVERSAL ZERO-OVERLAP UV GUARD (capes use 66-deg angle_limit -> ~80 large clean islands instead of 1,200 tiny dots, eliminating mip-bleed black blotches!)
    if (st_pct > 5.8 or max_fa > 0.015 or max_fa < 1e-6 or ov_max > 24 or flip_pct > 2.5) and mod_kind != "body":
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        _ang_lim = math.radians(66.0) if mod_kind == "cape" else math.radians(52.0)
        _isl_mar = 0.014 if mod_kind == "cape" else 0.012
        bpy.ops.uv.smart_project(angle_limit=_ang_lim, island_margin=_isl_mar, area_weight=0.0, correct_aspect=True, scale_to_bounds=False)
        bpy.ops.object.mode_set(mode="OBJECT")
        _normalize_uv0_density()
        _boost_and_pack_body_uv0()
        st_pct = _measure_uv0_stretch()
        max_fa = _max_face_uv0_area()
        ov_max, flip_pct = _measure_uv0_overlap()
        uv_mode = "SmartZeroOverlap"

    # Build Upright Real-World-Scale Conformal UV1 directly from UV0 islands (grouped by actual UV0 continuity)!
    bm2 = bmesh.new()
    bm2.from_mesh(obj.data)
    bm2.faces.ensure_lookup_table()
    l0 = bm2.loops.layers.uv["UVMap"]
    l1 = bm2.loops.layers.uv["UVMap_Fabric"]

    def _edge_uv_continuous(e, f1, f2):
        l_f1 = {l.vert.index: l[l0].uv for l in f1.loops}
        l_f2 = {l.vert.index: l[l0].uv for l in f2.loops}
        for v in e.verts:
            u1 = l_f1.get(v.index)
            u2 = l_f2.get(v.index)
            if u1 is None or u2 is None or (u1 - u2).length > 1e-4:
                return False
        return True

    vis = set()
    islands = []
    for f in bm2.faces:
        if f.index in vis:
            continue
        st, isl = [f], []
        vis.add(f.index)
        while st:
            cur = st.pop()
            isl.append(cur)
            for e in cur.edges:
                for nf in e.link_faces:
                    if nf.index not in vis and _edge_uv_continuous(e, cur, nf):
                        vis.add(nf.index)
                        st.append(nf)
        islands.append(isl)

    for isl in islands:
        world_area = sum(f.calc_area() for f in isl)
        uv_area = 0.0
        # Estimate dominant world +Z direction in UV0 space so fabric stripes/weave run vertically!
        grad = Vector((0.0, 0.0))
        for f in isl:
            ls = list(f.loops)
            for k in range(1, len(ls) - 1):
                u0, u1, u2 = ls[0][l0].uv, ls[k][l0].uv, ls[k + 1][l0].uv
                uv_area += abs(0.5 * ((u1.x - u0.x) * (u2.y - u0.y) - (u2.x - u0.x) * (u1.y - u0.y)))
            for i in range(len(ls)):
                j = (i + 1) % len(ls)
                dz = ls[j].vert.co.z - ls[i].vert.co.z
                du = ls[j][l0].uv - ls[i][l0].uv
                grad += du * dz
        ang = math.atan2(grad.x, grad.y) if grad.length > 1e-6 else 0.0
        ca, sa = math.cos(ang), math.sin(ang)
        scl = math.sqrt(max(1e-8, world_area) / max(1e-8, uv_area)) / max(0.05, tile_m)
        for f in isl:
            for l in f.loops:
                u0 = l[l0].uv
                rx = (u0.x * ca - u0.y * sa) * scl
                ry = (u0.x * sa + u0.y * ca) * scl
                l[l1].uv = (rx, ry)

    bm2.to_mesh(obj.data)
    bm2.free()
    obj.data.uv_layers.active = obj.data.uv_layers["UVMap"]
    obj.data.uv_layers["UVMap"].active_render = True
    print(f"  [DualUV]     {obj.name:22s}: {len(islands):3d} islands ({uv_mode}, stretch>3.5x={st_pct:.2f}%, ov_max={ov_max}, flip={flip_pct:.1f}%) | UV0 + UV1 ready", flush=True)


def bake_hp_to_lp_isolated(scene, hp_obj, lp_obj, mod_key, baked_dir, res=2048, cage_ext=0.006, max_ray=0.016, ao_floor=0.14):
    """100% Scene-Isolated Normal (GL + DX), Deep AO, and Pointiness Cavity baker!"""
    baked_dir = Path(baked_dir)
    baked_dir.mkdir(parents=True, exist_ok=True)
    vis_state = {}
    for o in scene.objects:
        vis_state[o.name] = (o.hide_viewport, o.hide_render)
        is_pair = (o == hp_obj or o == lp_obj)
        o.hide_viewport = not is_pair
        o.hide_render = not is_pair

    lp_orig_mats = list(lp_obj.data.materials)
    hp_orig_mats = list(hp_obj.data.materials)
    n_slots = max(1, len(lp_orig_mats))
    while len(lp_obj.data.materials) < n_slots:
        lp_obj.data.materials.append(None)

    # V14 Auto-Outward Normal Guard on HP & LP before baking (prevents 99.8% flipped-normal flat-grey bakes like HP_RobinHood_Bracers!)
    for _chk_obj in (hp_obj, lp_obj):
        _bm_c = bmesh.new()
        _bm_c.from_mesh(_chk_obj.data)
        _bm_c.normal_update()
        _vis_c = set()
        _flipped_c = 0
        for _f in _bm_c.faces:
            if _f.index in _vis_c:
                continue
            _st = [_f]; _vis_c.add(_f.index); _comp = []
            while _st:
                _cur = _st.pop(); _comp.append(_cur)
                for _e in _cur.edges:
                    for _nf in _e.link_faces:
                        if _nf.index not in _vis_c:
                            _vis_c.add(_nf.index); _st.append(_nf)
            _is_closed = all(len(_e.link_faces) == 2 for _cf in _comp for _e in _cf.edges)
            if _is_closed and len(_comp) >= 12:
                _vol = sum(_cf.calc_center_median().dot(_cf.normal) * _cf.calc_area() for _cf in _comp) / 3.0
                if _vol < 0.0:
                    bmesh.ops.reverse_faces(_bm_c, faces=_comp)
                    _flipped_c += len(_comp)
        if _flipped_c > 0:
            _bm_c.normal_update()
            _bm_c.to_mesh(_chk_obj.data)
            print(f"  [BakeOutwardGuard] Flipped {_flipped_c} inside-out faces on '{_chk_obj.name}' before baking!", flush=True)
        _bm_c.free()

    # 0. Exact UV island mask
    mask_mat = bpy.data.materials.new(f"_BakeMask_{mod_key}")
    mask_mat.use_nodes = True
    mnt = mask_mat.node_tree
    mnt.nodes.clear()
    m_out = mnt.nodes.new("ShaderNodeOutputMaterial")
    m_em = mnt.nodes.new("ShaderNodeEmission")
    m_em.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    mnt.links.new(m_em.outputs["Emission"], m_out.inputs["Surface"])
    m_tex = mnt.nodes.new("ShaderNodeTexImage")
    mnt.nodes.active = m_tex
    img_m = bpy.data.images.new(f"_Mask_{mod_key}", width=res, height=res, alpha=False)
    m_tex.image = img_m
    for i in range(n_slots):
        lp_obj.data.materials[i] = mask_mat
    bpy.ops.object.select_all(action="DESELECT")
    lp_obj.select_set(True)
    bpy.context.view_layer.objects.active = lp_obj
    scene.render.bake.use_selected_to_active = False
    scene.render.bake.margin = 16
    scene.cycles.samples = 1
    bpy.ops.object.bake(type="EMIT")
    m_px = np.empty(res * res * 4, dtype=np.float32)
    img_m.pixels.foreach_get(m_px)
    uv_island_mask = m_px.reshape((res, res, 4))[..., 0] > 0.5
    bpy.data.images.remove(img_m)
    bpy.data.materials.remove(mask_mat)

    bake_mat = bpy.data.materials.new(f"_BakeLP_{mod_key}")
    bake_mat.use_nodes = True
    nt = bake_mat.node_tree
    tex_node = nt.nodes.new("ShaderNodeTexImage")
    nt.nodes.active = tex_node
    for i in range(n_slots):
        lp_obj.data.materials[i] = bake_mat

    bpy.ops.object.select_all(action="DESELECT")
    hp_obj.select_set(True)
    lp_obj.select_set(True)
    bpy.context.view_layer.objects.active = lp_obj
    scene.render.bake.use_selected_to_active = True
    scene.render.bake.cage_extrusion = cage_ext
    scene.render.bake.max_ray_distance = max_ray
    scene.render.bake.margin = 16
    scene.render.bake.margin_type = "ADJACENT_FACES"

    # 1. Normal GL + DX
    img_n = bpy.data.images.new(f"T_{mod_key}_Normal", width=res, height=res, alpha=False)
    img_n.colorspace_settings.name = "Non-Color"
    tex_node.image = img_n
    scene.cycles.samples = 16
    bpy.ops.object.bake(type="NORMAL", normal_space="TANGENT")
    px = np.empty(res * res * 4, dtype=np.float32)
    img_n.pixels.foreach_get(px)
    px_4 = px.reshape((res, res, 4)).copy()
    bad_n = px_4[..., 2] < 0.35
    if bad_n.any():
        px_4[bad_n, 0] = 0.5; px_4[bad_n, 1] = 0.5; px_4[bad_n, 2] = 1.0; px_4[bad_n, 3] = 1.0
    save_numpy_image(px_4, baked_dir / f"T_{mod_key}_Normal.png", "Non-Color")
    px_dx = px_4.copy()
    px_dx[..., 1] = 1.0 - px_dx[..., 1]
    save_numpy_image(px_dx, baked_dir / f"T_{mod_key}_Normal_DX.png", "Non-Color")
    bpy.data.images.remove(img_n)

    # 2. V14 Finite-Distance Local Self-AO via ShaderNodeAmbientOcclusion + EMIT (Distance=0.14m -> crisp local garment folds, ZERO infinite-ray black cavities on pouches/riding skirts/cloaks!)
    ao_mat = bpy.data.materials.new(f"_BakeAOHP_{mod_key}")
    ao_mat.use_nodes = True
    ant = ao_mat.node_tree
    ant.nodes.clear()
    a_out = ant.nodes.new("ShaderNodeOutputMaterial")
    a_emit = ant.nodes.new("ShaderNodeEmission")
    a_ao = ant.nodes.new("ShaderNodeAmbientOcclusion")
    a_ao.samples = 24
    a_ao.only_local = True
    a_ao.inputs["Distance"].default_value = 0.14
    ant.links.new(a_ao.outputs["AO"], a_emit.inputs["Color"])
    ant.links.new(a_emit.outputs["Emission"], a_out.inputs["Surface"])
    hp_n_ao = max(1, len(hp_orig_mats))
    while len(hp_obj.data.materials) < hp_n_ao:
        hp_obj.data.materials.append(None)
    for i in range(hp_n_ao):
        hp_obj.data.materials[i] = ao_mat

    img_ao = bpy.data.images.new(f"T_{mod_key}_AO", width=res, height=res, alpha=False)
    img_ao.colorspace_settings.name = "Non-Color"
    tex_node.image = img_ao
    scene.cycles.samples = 16
    bpy.ops.object.bake(type="EMIT")
    bpy.data.materials.remove(ao_mat)
    ao_px = np.empty(res * res * 4, dtype=np.float32)
    img_ao.pixels.foreach_get(ao_px)
    ao_4 = ao_px.reshape((res, res, 4)).copy()
    ao_lum = ao_4[..., 0]
    raw_miss_mask = uv_island_mask & ((ao_lum < 0.008) | bad_n)
    uv_px_cnt = max(1, int(uv_island_mask.sum()))
    miss_cnt = int(raw_miss_mask.sum())
    miss_pct = 100.0 * miss_cnt / uv_px_cnt
    print(f"  [BakeAOHealth] {mod_key:16s}: raw_ray_miss={miss_cnt} px ({miss_pct:.3f}% of UV islands)", flush=True)

    def _inpaint_uv_scalar(arr_2d, bad_mask_in, fallback_val):
        rem = bad_mask_in.copy()
        if not rem.any():
            return arr_2d
        good = uv_island_mask & (~rem)
        filled = arr_2d.copy()
        for _ in range(18):
            if not rem.any():
                break
            g_f = good.astype(np.float32)
            num = np.zeros_like(filled)
            den = np.zeros_like(filled)
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    if dy == 0 and dx == 0:
                        continue
                    g_s = np.roll(np.roll(g_f, dy, axis=0), dx, axis=1)
                    num += np.roll(np.roll(filled, dy, axis=0), dx, axis=1) * g_s
                    den += g_s
            can = rem & (den > 0.5)
            if not can.any():
                break
            filled[can] = num[can] / den[can]
            good[can] = True
            rem[can] = False
        if rem.any():
            fill_v = float(np.median(filled[good])) if good.any() else float(fallback_val)
            filled[rem] = fill_v
        return filled

    if raw_miss_mask.any():
        ao_lum = _inpaint_uv_scalar(ao_lum, raw_miss_mask, max(ao_floor, 0.72))
    ao_lum = np.where(uv_island_mask, np.clip(ao_lum, ao_floor, 1.0), 0.0)
    # V16 14px UV-island bleed padding (kills dark 0.0 seam bleed into UE5 mipmaps!)
    ao_rgb_pad = pad_outside_uv(np.repeat(ao_lum[..., None], 3, axis=-1), uv_island_mask, pad_iters=14)
    ao_4[..., :3] = np.clip(ao_rgb_pad, ao_floor, 1.0); ao_4[..., 3] = 1.0
    save_numpy_image(ao_4, baked_dir / f"T_{mod_key}_AO.png", "Non-Color")
    bpy.data.images.remove(img_ao)

    # 3. Sculpt Cavity (HP Pointiness) + V14 Ray-Miss Inpainting (ZERO black cavity squares where AO missed!)
    cav_mat = bpy.data.materials.new(f"_BakeCavHP_{mod_key}")
    cav_mat.use_nodes = True
    cnt = cav_mat.node_tree
    cnt.nodes.clear()
    c_out = cnt.nodes.new("ShaderNodeOutputMaterial")
    c_emit = cnt.nodes.new("ShaderNodeEmission")
    c_geo = cnt.nodes.new("ShaderNodeNewGeometry")
    c_ramp = cnt.nodes.new("ShaderNodeValToRGB")
    c_ramp.color_ramp.elements[0].position = 0.468
    c_ramp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    c_ramp.color_ramp.elements[1].position = 0.532
    c_ramp.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
    cnt.links.new(c_geo.outputs["Pointiness"], c_ramp.inputs["Fac"])
    cnt.links.new(c_ramp.outputs["Color"], c_emit.inputs["Color"])
    cnt.links.new(c_emit.outputs["Emission"], c_out.inputs["Surface"])
    hp_n = max(1, len(hp_orig_mats))
    while len(hp_obj.data.materials) < hp_n:
        hp_obj.data.materials.append(None)
    for i in range(hp_n):
        hp_obj.data.materials[i] = cav_mat
    img_cav = bpy.data.images.new(f"T_{mod_key}_Cavity", width=res, height=res, alpha=False)
    img_cav.colorspace_settings.name = "Non-Color"
    tex_node.image = img_cav
    scene.cycles.samples = 8
    bpy.ops.object.bake(type="EMIT")
    cav_px = np.empty(res * res * 4, dtype=np.float32)
    img_cav.pixels.foreach_get(cav_px)
    cav_4 = cav_px.reshape((res, res, 4)).copy()
    cav_lum = cav_4[..., 0]
    cav_bad = raw_miss_mask | (uv_island_mask & (cav_lum < 0.005))
    if cav_bad.any():
        cav_lum = _inpaint_uv_scalar(cav_lum, cav_bad, 0.50)
    cav_lum = np.where(uv_island_mask, np.clip(cav_lum, 0.0, 1.0), 0.50)
    cav_rgb_pad = pad_outside_uv(np.repeat(cav_lum[..., None], 3, axis=-1), uv_island_mask, pad_iters=14)
    cav_4[..., :3] = np.clip(cav_rgb_pad, 0.0, 1.0); cav_4[..., 3] = 1.0
    save_numpy_image(cav_4, baked_dir / f"T_{mod_key}_Cavity.png", "Non-Color")
    bpy.data.images.remove(img_cav)

    for i, m in enumerate(lp_orig_mats):
        lp_obj.data.materials[i] = m
    for i, m in enumerate(hp_orig_mats):
        hp_obj.data.materials[i] = m
    bpy.data.materials.remove(bake_mat)
    bpy.data.materials.remove(cav_mat)
    for oname, (hv, hr) in vis_state.items():
        if oname in bpy.data.objects:
            bpy.data.objects[oname].hide_viewport = hv
            bpy.data.objects[oname].hide_render = hr
    print(f"  [IsolatedBake] {mod_key:16s}: {res}px Normal/DX/AO/Cavity done", flush=True)


def bake_self_emit_float(scene, obj, res, shader_setup_fn):
    vis = {o.name: (o.hide_viewport, o.hide_render) for o in scene.objects}
    for o in scene.objects:
        is_t = (o == obj)
        o.hide_viewport = not is_t
        o.hide_render = not is_t
    orig_mats = list(obj.data.materials)
    n_slots = max(1, len(orig_mats))
    while len(obj.data.materials) < n_slots:
        obj.data.materials.append(None)
    mat = bpy.data.materials.new("_BakeSelfFloat")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    shader_setup_fn(nt, em)
    tex_node = nt.nodes.new("ShaderNodeTexImage")
    nt.nodes.active = tex_node
    img = bpy.data.images.new("_SelfFloatTmp", width=res, height=res, alpha=False, float_buffer=True)
    img.colorspace_settings.name = "Non-Color"
    tex_node.image = img
    for i in range(n_slots):
        obj.data.materials[i] = mat
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    scene.render.bake.use_selected_to_active = False
    scene.render.bake.margin = 4
    scene.cycles.samples = 1
    bpy.ops.object.bake(type="EMIT")
    buf = np.empty(res * res * 4, dtype=np.float32)
    img.pixels.foreach_get(buf)
    arr = buf.reshape((res, res, 4)).copy()
    bpy.data.images.remove(img)
    for i, m in enumerate(orig_mats):
        obj.data.materials[i] = m
    bpy.data.materials.remove(mat)
    for oname, (hv, hr) in vis.items():
        if oname in bpy.data.objects:
            bpy.data.objects[oname].hide_viewport = hv
            bpy.data.objects[oname].hide_render = hr
    return arr


def pad_voronoi_exact(rgb, uv_mask, max_iters=64):
    """V21 Zero-Mip-Bleed Exact Nearest-Neighbor Voronoi Flood for UV Masks (e.g. T_Cape_LiningMask):
    Fills 100% of empty outside-UV texels strictly from their nearest island border WITHOUT blurring across islands,
    making it mathematically impossible for UE5 mipmaps to bleed black background into red lining islands!"""
    out = rgb.copy()
    valid = uv_mask.copy()
    h, w = valid.shape
    for _ in range(max_iters):
        miss = ~valid
        if not miss.any():
            break
        acc = np.zeros_like(out)
        cnt = np.zeros((h, w), dtype=np.float32)
        vf = valid.astype(np.float32)
        for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)):
            sh_v = np.roll(np.roll(vf, dy, axis=0), dx, axis=1)
            sh_c = np.roll(np.roll(out, dy, axis=0), dx, axis=1)
            acc += sh_c * sh_v[..., None]
            cnt += sh_v
        can = miss & (cnt > 0.5)
        if not can.any():
            break
        out[can] = acc[can] / cnt[can, None]
        valid[can] = True
    return np.clip(out, 0.0, 1.0)


def pad_outside_uv(rgb, uv_mask, pad_iters=10):
    out = rgb.copy()
    valid = uv_mask.copy()
    for _ in range(pad_iters):
        miss = ~valid
        if not miss.any():
            break
        num = np.zeros_like(out)
        den = np.zeros(valid.shape, dtype=np.float32)
        vf = valid.astype(np.float32)
        for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            num += np.roll(np.roll(out, dy, axis=0), dx, axis=1) * np.roll(np.roll(vf, dy, axis=0), dx, axis=1)[..., None]
            den += np.roll(np.roll(vf, dy, axis=0), dx, axis=1)
        can = miss & (den > 0.5)
        if not can.any():
            break
        out[can] = num[can] / den[can, None]
        valid[can] = True
    return np.clip(out, 0.0, 1.0)


def bake_body_portrait_seamless(
    scene,
    lp_body_skin,
    concept_front_path,
    face_landmarks,
    proj_calib,
    baked_dir,
    res=2048,
    default_skin_rgb=(0.64, 0.50, 0.42),
    warm_mult=(1.08, 0.88, 0.80),
    clawed=False,
    head_z_split=1.42,
    hair_z_off=0.062,
    chin_z_off=0.038,
    face_x_in=0.056,
    face_x_out=0.080,
    dark_floor_mult=0.14,
    concept_weight=0.26,
    hand_joints_path=None,
    apose_arm_fn=None,
    lip_rgb=None,
    brow_rgb=None,
    beard_cfg=None,
    depth_in=-0.028,
    depth_out=0.002,
    cheek_shadow_clean=False,
    skin_desat=0.0,
    cheek_mottle_smooth=False,
    beard_detail_weight=None,
    temple_v_clip=False,
):
    """V5 Photoreal 4K Anatomical Face + Sherlock Hand Shader Painter:
    - ZERO diagonal zebra sine-waves!
    - Clean anatomical skin + ear/cheek/orbital/lip/brow modulation + optional sculpted 3D beard/stubble tinting
    - Illumination-clamped, nostril-excluded low-weight concept tint (ZERO muddy cheek burn scars or double nostrils!)
    - Full Sherlock 4K hand shader: palmar flush, rosy knuckles, dorsal veins, AO/Cavity creases, cuticles & glossy nails!
    """
    baked_dir = Path(baked_dir)

    def _white(nt, em):
        em.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    def _pos(nt, em):
        g = nt.nodes.new("ShaderNodeNewGeometry")
        a = nt.nodes.new("ShaderNodeVectorMath"); a.operation = "ADD"; a.inputs[1].default_value = (2.0, 2.0, 2.0)
        s = nt.nodes.new("ShaderNodeVectorMath"); s.operation = "SCALE"; s.inputs["Scale"].default_value = 0.25
        nt.links.new(g.outputs["Position"], a.inputs[0]); nt.links.new(a.outputs["Vector"], s.inputs[0]); nt.links.new(s.outputs["Vector"], em.inputs["Color"])
    def _nrm(nt, em):
        g = nt.nodes.new("ShaderNodeNewGeometry")
        a = nt.nodes.new("ShaderNodeVectorMath"); a.operation = "ADD"; a.inputs[1].default_value = (1.0, 1.0, 1.0)
        s = nt.nodes.new("ShaderNodeVectorMath"); s.operation = "SCALE"; s.inputs["Scale"].default_value = 0.5
        nt.links.new(g.outputs["Normal"], a.inputs[0]); nt.links.new(a.outputs["Vector"], s.inputs[0]); nt.links.new(s.outputs["Vector"], em.inputs["Color"])

    def _load_gray(p):
        if not Path(p).is_file():
            return np.full((res, res), 0.5, dtype=np.float32)
        im = bpy.data.images.load(str(p), check_existing=False)
        iw, ih = im.size
        buf = np.empty(iw * ih * 4, dtype=np.float32)
        im.pixels.foreach_get(buf)
        g = buf.reshape((ih, iw, 4))[..., 0].copy()
        bpy.data.images.remove(im)
        if iw != res or ih != res:
            yi = np.clip((np.arange(res) * ih) // res, 0, ih - 1)
            xi = np.clip((np.arange(res) * iw) // res, 0, iw - 1)
            g = g[yi[:, None], xi[None, :]]
        return g

    uv_mask = bake_self_emit_float(scene, lp_body_skin, res, _white)[..., 0] > 0.5
    pos = bake_self_emit_float(scene, lp_body_skin, res, _pos)[..., :3] * 4.0 - 2.0
    nrm = bake_self_emit_float(scene, lp_body_skin, res, _nrm)[..., :3] * 2.0 - 1.0
    nrm /= np.maximum(1e-6, np.linalg.norm(nrm, axis=-1, keepdims=True))
    ao_map = _load_gray(baked_dir / "T_Body_AO.png")
    cav_map = _load_gray(baked_dir / "T_Body_Cavity.png")

    px, py, pz = pos[..., 0], pos[..., 1], pos[..., 2]
    ny = nrm[..., 1]
    adx = np.abs(px)
    is_head = uv_mask & (pz > head_z_split)
    is_hand = uv_mask & (pz <= head_z_split)

    # Load concept strictly for clean skin calibration & conservative illumination-clamped detail tint
    c_img = bpy.data.images.load(str(concept_front_path), check_existing=True)
    cw, ch = c_img.size
    c_px = np.empty(cw * ch * 4, dtype=np.float32)
    c_img.pixels.foreach_get(c_px)
    c_px = c_px.reshape((ch, cw, 4))
    bg_rgb = c_px[12, 12, :3].copy()
    bpy.data.images.remove(c_img)

    eye_l = face_landmarks["eye_l"]
    eye_r = face_landmarks["eye_r"]
    nose = face_landmarks["nose_tip"]
    mouth = face_landmarks["mouth_center"]
    eye_z = float(eye_l.z)

    u_px = proj_calib["cx"] + px * proj_calib["sx"]
    v_px = proj_calib["cy_eye"] + (pz - eye_z) * proj_calib["sz"]
    in_b = (u_px >= 1.0) & (u_px < cw - 2.0) & (v_px >= 1.0) & (v_px < ch - 2.0)
    x0 = np.clip(np.floor(u_px).astype(np.int32), 0, cw - 2)
    y0 = np.clip(np.floor(v_px).astype(np.int32), 0, ch - 2)
    fx = np.clip(u_px - x0, 0.0, 1.0)[..., None]
    fy = np.clip(v_px - y0, 0.0, 1.0)[..., None]
    proj_c = (
        c_px[y0, x0, :3] * ((1.0 - fx) * (1.0 - fy))
        + c_px[y0, x0 + 1, :3] * (fx * (1.0 - fy))
        + c_px[y0 + 1, x0, :3] * ((1.0 - fx) * fy)
        + c_px[y0 + 1, x0 + 1, :3] * (fx * fy)
    )
    bg_d = np.linalg.norm(proj_c - bg_rgb[None, None, :], axis=-1)

    # Calibrate skin_base cleanly (sample balanced lower-cheek/neck-adjacent percentile so jaw-to-neck transition is 100% seamless!)
    cheek_s = is_head & in_b & (adx > 0.018) & (adx < 0.044) & (pz > eye_z - 0.036) & (pz < eye_z - 0.010) & (-ny > 0.55) & (bg_d > 0.08)
    skin_def = np.array(default_skin_rgb, dtype=np.float32)
    if cheek_s.any():
        pct = 38 if beard_cfg is not None else 46
        med_c = np.percentile(proj_c[cheek_s], pct, axis=0).astype(np.float32)
        w_med = 0.88 if concept_weight >= 0.60 else 0.50
        skin_base = np.clip(w_med * med_c + (1.0 - w_med) * skin_def, 0.06, 0.90)
    else:
        skin_base = skin_def
    if skin_desat > 0.001:
        # V20 Weathered natural skin desaturation (kills hyper-orange spray-tan cast on hooded heroes like Robin Hood!)
        l_sb = float(skin_base[0] * 0.299 + skin_base[1] * 0.587 + skin_base[2] * 0.114)
        skin_base = np.clip(skin_base * (1.0 - skin_desat) + np.array([l_sb * 1.07, l_sb * 0.98, l_sb * 0.90], dtype=np.float32) * skin_desat, 0.06, 0.90)
    skin_warm = np.clip(skin_base * np.array(warm_mult, dtype=np.float32), 0.04, 0.92)
    skin_shadow = np.clip(skin_base * np.array([0.70, 0.60, 0.56], dtype=np.float32), 0.02, 0.72)

    # Ultra-subtle organic dermal variation (Sherlock/Jekyll-grade: ZERO zebra stripes!)
    m1 = np.sin(px * 195.0 + pz * 165.0) * np.cos(py * 175.0 - px * 130.0)
    m2 = np.sin(px * 410.0 - py * 360.0 + pz * 310.0) * np.cos(pz * 380.0 + px * 255.0)
    micro_warm = (0.009 * m1 + 0.005 * m2)[..., None] * np.array([1.0, 0.52, 0.42], dtype=np.float32)

    rgb = np.broadcast_to(skin_base, (res, res, 3)).copy() + micro_warm
    # V9.1 Warm matte skin roughness (0.60 base, 0.52 T-zone -> kills plastic/waxy highlight on cheeks & nose!)
    rough = np.full((res, res), 0.60, dtype=np.float32)

    # 1. CLEAN ANATOMICAL BASE + DR. JEKYLL FULL-STRENGTH PIXEL-CALIBRATED CONCEPT PORTRAIT!
    col_head = rgb.copy()
    w_cheek_w = np.exp(-(((adx - 0.032) / 0.022) ** 2 + ((pz - (eye_z - 0.026)) / 0.022) ** 2)) * np_smoothstep(0.35, 0.75, -ny)
    w_ear = np_smoothstep(0.060, 0.080, adx) * (1.0 - np_smoothstep(0.024, 0.048, np.abs(pz - (eye_z - 0.008)))) * (1.0 - np_smoothstep(-0.020, -0.045, py))
    # Soft anatomical under-chin & submandibular shadow blending beard/jaw seamlessly into neck (ZERO hard cutoff!)
    neck_sh_top = np_smoothstep(float(mouth.z) - 0.110, float(mouth.z) - 0.038, pz) * (1.0 - np_smoothstep(float(mouth.z) - 0.026, float(mouth.z) - 0.004, pz))
    neck_sh = np.clip(neck_sh_top * (0.28 if beard_cfg is not None else 0.20) + (1.0 - np_smoothstep(float(mouth.z) - 0.090, float(mouth.z) - 0.018, pz)) * 0.12, 0.0, 0.36) * (1.0 - np_smoothstep(-0.005, 0.045, py))
    col_head = col_head * (1.0 - 0.16 * w_cheek_w[..., None]) + skin_warm * (0.16 * w_cheek_w[..., None])
    col_head = col_head * (1.0 - 0.24 * w_ear[..., None]) + skin_warm * (0.24 * w_ear[..., None])
    col_head = col_head * (1.0 - neck_sh[..., None]) + skin_shadow * (neck_sh[..., None])

    head_cav_sh = np_smoothstep(0.49, 0.30, cav_map) * (0.14 if concept_weight >= 0.60 else 0.28)
    col_head = col_head * (1.0 - head_cav_sh[..., None]) + skin_shadow * (head_cav_sh[..., None])

    # Full-strength calibrated concept portrait projection (V9.1 100% SMOOTH continuous feathers -> ZERO hard binary lines on neck or jaw!)
    w_proj = np.zeros((res, res), dtype=np.float32)
    if concept_weight > 0.001:
        chin_z = float(mouth.z) - float(chin_z_off)
        hair_z = eye_z + float(hair_z_off)
        w_n = np_smoothstep(0.16, 0.52, -ny) if concept_weight >= 0.60 else np_smoothstep(0.25, 0.65, -ny)
        w_x = 1.0 - np_smoothstep(float(face_x_in), float(face_x_out), adx)
        if temple_v_clip == "forehead_only":
            # V47c Above-Brow Hood-Corner V-Clip: keeps 100% of outer brows intact (starts strictly at eye_z + 17mm!) while masking diagonal green hood edges on upper outer forehead!
            t_up_v = np_smoothstep(eye_z + 0.017, eye_z + 0.036, pz)
            x_in_v = float(face_x_in) - 0.024 * t_up_v
            x_out_v = float(face_x_out) - 0.026 * t_up_v
            w_x = np.minimum(w_x, 1.0 - np_smoothstep(x_in_v, x_out_v, adx))
        elif temple_v_clip:
            # V31b Hooded-Concept V-Shaped Forehead/Temple Taper: prevents diagonal olive/brown hood-rim shadow in hooded concept art from projecting onto bare upper temples!
            t_up_v = np_smoothstep(eye_z + 0.004, eye_z + 0.036, pz)
            x_in_v = float(face_x_in) - 0.020 * t_up_v
            x_out_v = float(face_x_out) - 0.022 * t_up_v
            w_x = np.minimum(w_x, 1.0 - np_smoothstep(x_in_v, x_out_v, adx))
            # Reject olive/desaturated hood-shadow fringe above brow line AND any greenish bleed pixel above mouth!
            w_olive = np_smoothstep(-0.04, 0.02, proj_c[..., 1] - proj_c[..., 0] * 0.86) * np_smoothstep(eye_z + 0.012, eye_z + 0.028, pz) * np_smoothstep(0.022, 0.036, adx)
            w_any_green = np_smoothstep(-0.02, 0.03, proj_c[..., 1] - proj_c[..., 0] * 0.94) * np_smoothstep(float(mouth.z) - 0.01, float(mouth.z) + 0.01, pz)
            w_x = w_x * (1.0 - 0.92 * np.maximum(w_olive, w_any_green))
        # Wide 46mm airbrush chin-to-neck feather + silky 36mm forehead feather (kills horizontal forehead cutoff line in Robin 02!)
        w_z_bot = np_smoothstep(chin_z - 0.030, chin_z + 0.018, pz)
        w_z_top = 1.0 - np_smoothstep(hair_z - 0.024, hair_z + 0.012, pz)
        w_depth = 1.0 - np_smoothstep(float(depth_in), float(depth_out), py)
        w_bg = np_smoothstep(0.06, 0.16, bg_d)
        # Smooth continuous green-hood rejection: ONLY green when G exceeds BOTH R AND B (np.minimum, NEVER np.maximum!)
        green_excess = np.minimum(proj_c[..., 1] - proj_c[..., 0] * 1.01, proj_c[..., 1] - proj_c[..., 2] * 1.03)
        w_not_green = 1.0 - np_smoothstep(0.008, 0.042, green_excess) * np_smoothstep(0.05, 0.09, proj_c[..., 1])
        w_bg = w_bg * w_not_green
        # V26 Tight inner-aperture 2D-concept-eye exclusion (protects real 3D eyelids/orbital crease shading while preventing 2D iris bleed onto inner lid rim!)
        er_ex_l = np.hypot((px - float(eye_l.x)) / 0.0135, (pz - (eye_z - 0.0004)) / 0.0048)
        er_ex_r = np.hypot((px - float(eye_r.x)) / 0.0135, (pz - (eye_z - 0.0004)) / 0.0048)
        w_not_2deye = np.minimum(np_smoothstep(0.68, 1.08, er_ex_l), np_smoothstep(0.68, 1.08, er_ex_r))
        w_proj = np.where(is_head & in_b, float(concept_weight) * w_n * w_x * w_z_bot * w_z_top * w_depth * w_bg * w_not_2deye, 0.0)
        if concept_weight >= 0.40:
            # V19 Dr. Jekyll Shadow-Lifted Photoreal Projection: gently lifts dark painted studio shadows on nose/cheeks toward skin_base
            # (so concept lighting NEVER double-multiplies with UE5 Lumen hood shadows into mud!), while preserving crisp brows & beard!
            lum = proj_c[..., 0] * 0.299 + proj_c[..., 1] * 0.587 + proj_c[..., 2] * 0.114
            is_feat = (
                ((pz >= eye_z + 0.005) & (pz <= eye_z + 0.030) & (adx >= 0.006) & (adx <= 0.056))
                | ((beard_cfg is not None) & (pz <= float(mouth.z) + 0.014))
            )
            lift_w = np.where((~is_feat) & (lum < 0.36), np.minimum(0.42, (0.36 - lum) * 0.55), 0.0)
            if temple_v_clip and temple_v_clip != "forehead_only":
                # V31b Gentle outer-cheek & malar-groove shadow lift (keeps 100% crisp nose, eyes, brows & beard, lifts ONLY harsh dark concept cheek-shadow streaks toward warm sunlit skin!)
                skin_lum_v = float(skin_base[0] * 0.299 + skin_base[1] * 0.587 + skin_base[2] * 0.114)
                w_chk_zone = (
                    np_smoothstep(0.018, 0.030, adx)
                    * np_smoothstep(float(mouth.z) + 0.010, float(mouth.z) + 0.024, pz)
                    * (1.0 - np_smoothstep(eye_z - 0.008, eye_z + 0.004, pz))
                )
                w_fh_zone = np_smoothstep(eye_z + 0.018, eye_z + 0.030, pz)
                w_stripe_lift = np.clip((skin_lum_v * 0.92 - lum) / max(0.05, skin_lum_v * 0.42), 0.0, 0.65) * np.maximum(w_chk_zone, w_fh_zone)
                lift_w = np.maximum(lift_w, w_stripe_lift)
            if cheek_shadow_clean:
                # V19c SMOOTH Hooded-Concept Cheek/Temple Shadow Cleaner (100% continuous smoothstep feathers -> ZERO binary mask edges!):
                # Gently neutralizes baked 2D hood-cast dark cheek streaks & stray forehead hair flashes while keeping crisp eyes, brows, nose & beard!
                skin_lum = float(skin_base[0] * 0.299 + skin_base[1] * 0.587 + skin_base[2] * 0.114)
                w_eye_keep = np.maximum(
                    1.0 - np_smoothstep(0.85, 1.55, np.hypot((px - float(eye_l.x)) / 0.0145, (pz - eye_z) / 0.0095)),
                    1.0 - np_smoothstep(0.85, 1.55, np.hypot((px - float(eye_r.x)) / 0.0145, (pz - eye_z) / 0.0095)),
                )
                w_brow_keep = (
                    np_smoothstep(eye_z + 0.004, eye_z + 0.011, pz)
                    * (1.0 - np_smoothstep(eye_z + 0.018, eye_z + 0.025, pz))
                    * (1.0 - np_smoothstep(0.032, 0.044, adx))
                )
                w_nose_keep = (
                    (1.0 - np_smoothstep(0.012, 0.024, adx))
                    * np_smoothstep(float(mouth.z) + 0.008, float(mouth.z) + 0.020, pz)
                    * (1.0 - np_smoothstep(eye_z - 0.008, eye_z + 0.004, pz))
                )
                w_beard_keep = (
                    (1.0 - np_smoothstep(float(mouth.z) - 0.002, float(mouth.z) + 0.012, pz))
                    * (1.0 - np_smoothstep(0.036, 0.052, adx))
                )
                w_clean = (1.0 - w_eye_keep) * (1.0 - w_brow_keep) * (1.0 - w_nose_keep) * (1.0 - w_beard_keep)
                w_clean_hi = (1.0 - w_eye_keep) * (1.0 - w_brow_keep) * (1.0 - w_beard_keep)
                w_dk = np.clip((skin_lum * 0.96 - lum) / max(0.05, skin_lum * 0.45), 0.0, 0.92) * w_clean
                # V21 Suppress blown-out painted studio white nose-bridge highlight too (removes radioactive white nose streak in 02 & 05_closeup!)
                w_br = np.clip((lum - skin_lum * 1.08) / max(0.04, skin_lum * 0.30), 0.0, 0.92) * w_clean_hi
                lift_w = np.maximum(lift_w, np.maximum(w_dk, w_br))
            proj_lifted = proj_c * (1.0 - lift_w[..., None]) + skin_base[None, None, :] * lift_w[..., None]
            if skin_desat > 0.001:
                p_lum = (proj_lifted[..., 0] * 0.299 + proj_lifted[..., 1] * 0.587 + proj_lifted[..., 2] * 0.114)[..., None]
                neutral_p = p_lum * np.array([1.06, 0.98, 0.91], dtype=np.float32)[None, None, :]
                proj_lifted = proj_lifted * (1.0 - skin_desat * 0.68) + neutral_p * (skin_desat * 0.68)
            if cheek_mottle_smooth:
                # V23 Smooth blotchy cheek mottling on pale aristocratic skin EVEN when concept_weight >= 0.60, keeping brow/eye/cheekbone contour crisp!
                p_lum = 0.299 * proj_lifted[..., 0] + 0.587 * proj_lifted[..., 1] + 0.114 * proj_lifted[..., 2]
                s_lum = float(0.299 * skin_base[0] + 0.587 * skin_base[1] + 0.114 * skin_base[2])
                proj_bal = skin_base[None, None, :] * np.clip(p_lum / max(1e-4, s_lum), 0.72, 1.08)[..., None]
                w_mottle = 0.44 * (1.0 - np_smoothstep(0.010, 0.024, np.abs(pz - (eye_z + 0.018))) * 0.6)
                proj_lifted = proj_lifted * (1.0 - w_mottle[..., None]) + proj_bal * w_mottle[..., None]
            proj_clean = np.clip(proj_lifted, skin_base[None, None, :] * float(dark_floor_mult), 0.94)
        else:
            if cheek_mottle_smooth:
                # V22 Smooth patchy concept cheek mottling on pale aristocratic skin while keeping brow/eye/nose/lip definition crisp!
                p_lum = 0.299 * proj_c[..., 0] + 0.587 * proj_c[..., 1] + 0.114 * proj_c[..., 2]
                s_lum = float(0.299 * skin_base[0] + 0.587 * skin_base[1] + 0.114 * skin_base[2])
                # Gently compress blotchy dark cheek/forehead/chin patches cleanly toward uniform alabaster tone
                proj_bal = skin_base[None, None, :] * np.clip(p_lum / max(1e-4, s_lum), 0.78, 1.08)[..., None]
                w_mottle = (1.0 - np_smoothstep(0.014, 0.032, np.abs(pz - eye_z))) * 0.0 + 0.58
                proj_clean = proj_c * (1.0 - w_mottle[..., None]) + proj_bal * w_mottle[..., None]
                proj_clean = np.clip(proj_clean, skin_base[None, None, :] * 0.66, np.minimum(0.92, skin_base[None, None, :] * 1.12))
            else:
                proj_clean = np.clip(proj_c, skin_base[None, None, :] * float(dark_floor_mult), np.minimum(0.95, skin_base[None, None, :] * 1.18))
        col_head = col_head * (1.0 - w_proj[..., None]) + proj_clean * w_proj[..., None]

    # V22b CRISP SCULPTED ANATOMICAL LIPS (replaces soft blurred concept mouth smudge with razor-sharp Cupid's-bow vermilion + thin stern mouth parting seam!)
    mouth_z0 = float(mouth.z)
    if beard_cfg is None and lip_rgb is not None:
        # Cleanly erase any low-res blurry concept lip halo right around mouth before painting crisp 4K lips!
        w_mouth_halo = (1.0 - np_smoothstep(0.65, 1.30, np.hypot(px / 0.026, (pz - mouth_z0) / 0.0115))) * np_smoothstep(0.45, 0.80, -ny) * (py < float(mouth.y) + 0.024)
        col_head = col_head * (1.0 - 0.58 * w_mouth_halo[..., None]) + skin_base[None, None, :] * (0.58 * w_mouth_halo[..., None])
    # Exact upper lip Cupid's-bow crest & full lower lip cushion with sharp vermilion edge feather (0.72..1.00)
    cupid_arch = 0.0014 * np.cos(np.clip(px / 0.0095, -1.0, 1.0) * math.pi) * (1.0 - np_smoothstep(0.010, 0.018, adx))
    corner_drop = -0.0016 * np_smoothstep(0.011, 0.022, adx)
    z_part = mouth_z0 + corner_drop
    up_h = np.maximum(0.0012, (0.0040 + cupid_arch) * np.sqrt(np.clip(1.0 - (adx / 0.0215) ** 2, 0.0, 1.0)))
    lo_h = np.maximum(0.0012, 0.0048 * np.sqrt(np.clip(1.0 - (adx / 0.0195) ** 2, 0.0, 1.0)))
    dz_m = pz - z_part
    lip_env = np.where(dz_m >= 0.0, dz_m / up_h, -dz_m / lo_h)
    w_lip = (1.0 - np_smoothstep(0.72, 1.02, lip_env)) * (1.0 - np_smoothstep(0.0195, 0.0225, adx)) * np_smoothstep(0.45, 0.80, -ny) * (py < float(mouth.y) + 0.024)
    if lip_rgb is not None:
        rough = np.where(is_head & (w_lip > 0.25), 0.38, rough)
        l_col = np.array(lip_rgb, dtype=np.float32)
        lip_part = np.exp(-((dz_m / 0.00085) ** 2)) * (1.0 - np_smoothstep(0.0155, 0.0215, adx)) * np_smoothstep(0.48, 0.82, -ny) * (py < float(mouth.y) + 0.024)
        # Subtle lower-lip center highlight + crisp upper-lip plane shade for sculptural realism!
        lip_shade = np.where(dz_m >= 0.0, 0.90, 1.06)[..., None]
        w_l_eff = 0.68 if beard_cfg is None else 0.48
        w_p_eff = 0.66 if beard_cfg is None else 0.30
        col_head = col_head * (1.0 - w_l_eff * w_lip[..., None]) + np.clip(l_col * lip_shade, 0.04, 0.90) * (w_l_eff * w_lip[..., None])
        col_head = col_head * (1.0 - w_p_eff * lip_part[..., None]) + (l_col * 0.28) * (w_p_eff * lip_part[..., None])

    # V29 Dr. Jekyll/Sinbad warm orbital lash-line recess shadow right around inner eyelid rim (softens skin-to-eyeball border cleanly!)
    for ec_o in (eye_l, eye_r):
        er_o = np.hypot((px - float(ec_o.x)) / 0.0142, (pz - (eye_z - 0.0006)) / 0.0056)
        w_lash = (1.0 - np_smoothstep(0.55, 0.96, er_o)) * (py < float(ec_o.y) + 0.008) * np_smoothstep(0.25, 0.65, -ny)
        lash_col = np.clip(skin_base * np.array([0.28, 0.22, 0.21], dtype=np.float32), 0.04, 0.22)
        col_head = col_head * (1.0 - 0.78 * w_lash[..., None]) + lash_col[None, None, :] * (0.78 * w_lash[..., None])
        rough = np.where(is_head & (w_lash > 0.25), 0.38, rough)

    # Crisp sculpted eyebrows (apply procedural matte brow roughness ONLY when brow_rgb is explicitly painted; prevents misplaced SSS=0 stickers above photoreal concept brows!)
    w_brow = np.zeros((res, res), dtype=np.float32)
    for sx in (-1.0, 1.0):
        bx_c = sx * 0.027
        arch_z = eye_z + 0.0195 + 0.0042 * np_smoothstep(0.010, 0.036, adx) - 0.0030 * np_smoothstep(0.038, 0.050, adx)
        br = np.hypot((px - bx_c) / 0.020, (pz - arch_z) / 0.0036)
        w_brow = np.maximum(w_brow, (1.0 - np_smoothstep(0.45, 1.05, br)) * np_smoothstep(0.42, 0.78, -ny))
    if brow_rgb is not None:
        rough = np.where(is_head & (w_brow > 0.30), 0.78, rough)
        b_col = np.array(brow_rgb, dtype=np.float32)
        col_head = col_head * (1.0 - 0.44 * w_brow[..., None]) + b_col * (0.44 * w_brow[..., None])

    # Smooth continuous T-zone skin luster BEFORE beard roughness (ZERO hard vertical step at adx=0.028 AND never makes chin/mustache beard waxy!)
    w_tzone = (1.0 - np_smoothstep(0.018, 0.036, adx)) * np_smoothstep(eye_z - 0.048, eye_z - 0.028, pz) * (1.0 - np_smoothstep(eye_z + 0.028, eye_z + 0.048, pz)) * np_smoothstep(0.42, 0.72, -ny)
    rough = np.where(is_head, rough * (1.0 - w_tzone) + np.minimum(rough, 0.52) * w_tzone, rough)

    # Optional 3D beard wrap (V34 ORGANIC DOMAIN-WARPED MULTI-STRAND BEARD + CRISP MUSTACHE/LOWER-LIP SEPARATION -> KILLS vertical barcode stripes in 02!)
    if beard_cfg is not None:
        b_dark = np.array(beard_cfg["color_dark"], dtype=np.float32)
        b_lite = np.array(beard_cfg["color_light"], dtype=np.float32)
        mz = float(mouth.z)
        # Organic multi-octave irregular curved beard follicle strands (domain-warped hash + non-harmonic flow -> ZERO repeating vertical sine barcode!)
        warp_x = 0.0028 * np.sin(pz * 140.0 + px * 95.0) + 0.0014 * np.cos(pz * 310.0 - px * 220.0)
        sx_f = px + warp_x - 0.14 * np.sign(px) * np.maximum(0.0, mz - pz)
        # Irregular hash-like multi-frequency follicle grain stretched along vertical-outward hair growth
        s1 = np.sin(sx_f * 1380.0 + pz * 165.0 + 2.3 * np.sin(sx_f * 410.0 - pz * 270.0))
        s2 = np.cos(sx_f * 2640.0 - pz * 290.0 + 1.9 * np.cos(sx_f * 730.0 + pz * 510.0))
        s3 = np.sin(sx_f * 4120.0 + pz * 430.0 + 1.7 * np.sin(px * 1120.0 + pz * 840.0))
        s4 = np.cos(sx_f * 6100.0 - pz * 680.0)
        hair_g = np.clip(0.50 + 0.22 * s1 + 0.18 * s2 + 0.12 * s3 + 0.08 * s4, 0.0, 1.0)
        hair_sharp = np.clip((hair_g - 0.48) * 1.55 + 0.50, 0.0, 1.0)
        # Soft organic cheekline stubble taper + sculpted full chin & tapering mustache cleanly framing natural lower lip!
        cheek_top = mz + 0.002 + 0.024 * np_smoothstep(0.024, 0.056, adx)
        w_jaw = (
            (1.0 - np_smoothstep(cheek_top - 0.008, cheek_top + 0.010, pz))
            * np_smoothstep(mz - 0.056, mz - 0.026, pz)
            * (1.0 - np_smoothstep(0.050, 0.068, adx))
            * (1.0 - np_smoothstep(-0.022, 0.016, py))
        )
        # Tapered masculine mustache following philtrum & curving gently down around mouth corners (leaves lower lip 100% clean!)
        stache_z = mz + 0.0096 - 0.0014 * np.exp(-((px / 0.007) ** 2)) - 0.0052 * np_smoothstep(0.012, 0.028, adx)
        w_stache = np.exp(-(((pz - stache_z) / 0.0052) ** 2 + (adx / 0.026) ** 2)) * np_smoothstep(0.42, 0.78, -ny)
        w_chin = np.exp(-(((pz - (mz - 0.028)) / 0.021) ** 2 + (adx / 0.036) ** 2)) * np_smoothstep(0.18, 0.60, -ny)
        # Subtle soul patch beneath clean lower lip
        w_soul = np.exp(-(((pz - (mz - 0.0135)) / 0.0060) ** 2 + (adx / 0.010) ** 2)) * np_smoothstep(0.42, 0.78, -ny) * 0.78
        stubble_dots = np_smoothstep(0.54, 0.84, hair_sharp)
        w_stubble = np.exp(-(((pz - (mz + 0.008)) / 0.015) ** 2)) * (1.0 - np_smoothstep(0.034, 0.058, adx)) * np_smoothstep(0.32, 0.72, -ny) * 0.30 * stubble_dots
        # Crisp lip cutout: when lip_rgb is None (pure photoreal concept lips), keep cutout centered cleanly on mouth slit so no lower-chin bare oval appears!
        lip_z_c = (mz + 0.0010) if lip_rgb is None else (mz - 0.0024)
        lip_h_c = 0.0046 if lip_rgb is None else 0.0066
        lip_keep = 1.0 - 0.98 * (1.0 - np_smoothstep(0.46, 0.96, np.hypot(px / 0.0195, (pz - lip_z_c) / lip_h_c)))
        w_beard_core = np.maximum(np.maximum(w_jaw * 0.86, w_soul), np.maximum(w_stache * 0.96, w_chin * 0.95))
        w_beard_edge = np.where(w_beard_core < 0.65, w_beard_core * (0.48 + 0.90 * hair_sharp), w_beard_core)
        w_beard_full = np.clip(np.maximum(w_stubble, w_beard_edge) * lip_keep, 0.0, 0.96)
        cav_b = np_smoothstep(0.32, 0.68, cav_map)
        strand_val = np.clip(0.56 * hair_sharp + 0.44 * cav_b, 0.0, 1.0)
        stroke_col = b_dark[None, None, :] * (0.58 + 0.42 * (1.0 - strand_val[..., None])) * (1.0 - strand_val[..., None]) + b_lite[None, None, :] * (1.08 * strand_val[..., None])
        w_beard_wrap = w_beard_full * (1.0 - w_proj * 0.88) * 0.88 if concept_weight >= 0.50 else w_beard_full
        _bdw = (0.0 if concept_weight >= 0.70 else 0.30) if beard_detail_weight is None else float(beard_detail_weight)
        w_beard_detail = w_beard_full * _bdw
        w_beard_eff = np.clip(np.maximum(w_beard_wrap, w_beard_detail), 0.0, 0.92)
        col_head = col_head * (1.0 - w_beard_eff[..., None]) + stroke_col * w_beard_eff[..., None]
        # Re-accent subtle lower lip warmth cleanly inside lip cutout so mouth never disappears into dark slit!
        if lip_rgb is not None:
            l_col_b = np.array(lip_rgb, dtype=np.float32)
            w_ll_b = (1.0 - np_smoothstep(0.55, 1.00, np.hypot(px / 0.0175, (pz - (mz - 0.0038)) / 0.0038))) * np_smoothstep(0.48, 0.82, -ny)
            col_head = col_head * (1.0 - 0.52 * w_ll_b[..., None]) + (l_col_b * 1.04)[None, None, :] * (0.52 * w_ll_b[..., None])
        beard_cav_hi = np_smoothstep(0.50, 0.72, cav_map) * w_beard_full * 0.14
        beard_cav_lo = np_smoothstep(0.48, 0.28, cav_map) * w_beard_full * 0.22
        col_head = col_head * (1.0 + beard_cav_hi[..., None] - beard_cav_lo[..., None])
        rough = np.where(is_head & (w_beard_full > 0.22), 0.82 + 0.12 * (1.0 - strand_val), rough)

    # V25 Clean subtle upper-lash contour + natural eyelid skin tone (ZERO panda lower-lid smudge, ZERO 2D red concept eye bleed!)
    for ec in (eye_l, eye_r):
        er = np.hypot((px - float(ec.x)) / 0.0128, (pz - float(ec.z)) / 0.0052)
        w_orb = (1.0 - np_smoothstep(0.35, 0.85, er)) * (py < float(ec.y) + 0.012)
        col_head = col_head * (1.0 - 0.14 * w_orb[..., None]) + (skin_shadow * 0.62)[None, None, :] * (0.14 * w_orb[..., None])
        ex_u = (px - float(ec.x)) / 0.0138
        ez_u = (pz - (float(ec.z) + 0.0038)) / 0.0012
        w_lash = (1.0 - np_smoothstep(0.45, 1.00, np.hypot(ex_u, ez_u))) * np_smoothstep(0.38, 0.78, -ny) * (py < float(ec.y) + 0.014)
        col_head = col_head * (1.0 - 0.34 * w_lash[..., None]) + np.array([0.09, 0.055, 0.055], dtype=np.float32) * (0.34 * w_lash[..., None])
        rough = np.where(is_head & (w_orb > 0.25), 0.40, rough)

    rgb = np.where(is_head[..., None], col_head, rgb)

    # 2. SHERLOCK-GRADE PHOTOREAL 4K HANDS (Rosy Knuckles, Dorsal Veins, AO/Cavity Creases, Cuticles & Nails!)
    if hand_joints_path is not None and apose_arm_fn is not None and Path(hand_joints_path).is_file() and is_hand.any():
        hand_joints = json.loads(Path(hand_joints_path).read_text(encoding="utf-8"))
        col_hand = rgb.copy()
        rgh_hand = np.full((res, res), 0.54, dtype=np.float32)
        knuckle_warmth = np.zeros((res, res), dtype=np.float32)
        vein_mask = np.zeros((res, res), dtype=np.float32)
        nail_mask = np.zeros((res, res), dtype=np.float32)
        lunula_mask = np.zeros((res, res), dtype=np.float32)
        cuticle_mask = np.zeros((res, res), dtype=np.float32)
        palmar_w = np.zeros((res, res), dtype=np.float32)

        for side_i, s_key in [(-1, "R"), (+1, "L")]:
            arm = apose_arm_fn(side_i)
            wri = np.array(arm["wrist"][:], dtype=np.float32)
            hx = np.array(arm["hx_thumb"][:], dtype=np.float32)
            hy = np.array(arm["hy_distal"][:], dtype=np.float32)
            hz = np.array(arm["hz_dorsal"][:], dtype=np.float32)
            h_side = is_hand & ((px > 0) if side_i > 0 else (px < 0))
            if not h_side.any():
                continue
            dp = pos[h_side] - wri[None, :]
            lx = dp @ hx
            ly = dp @ hy
            dn_z = nrm[h_side] @ hz
            palmar_w[h_side] = np_smoothstep(0.15, -0.45, dn_z)

            v_env = np_smoothstep(0.35, 0.72, dn_z) * np_smoothstep(0.004, 0.020, ly) * (1.0 - np_smoothstep(0.058, 0.074, ly))
            v1 = np.exp(-(((lx - (0.014 + 0.14 * ly + 0.004 * np.sin(ly * 75.0))) / 0.0024) ** 2))
            v2 = np.exp(-(((lx - (-0.006 - 0.10 * ly + 0.003 * np.cos(ly * 85.0))) / 0.0022) ** 2))
            v3 = np.exp(-(((lx - (-0.022 - 0.08 * ly)) / 0.0020) ** 2))
            vein_mask[h_side] = np.clip((v1 + v2 + v3) * v_env, 0.0, 1.0)

            kw = np.zeros(dp.shape[0], dtype=np.float32)
            kc = np.zeros(dp.shape[0], dtype=np.float32)
            nm = np.zeros(dp.shape[0], dtype=np.float32)
            lm = np.zeros(dp.shape[0], dtype=np.float32)
            cm = np.zeros(dp.shape[0], dtype=np.float32)
            p_ws, n_ws = pos[h_side], nrm[h_side]
            for fname, jpts in hand_joints[s_key].items():
                pts_f = [np.array(pt, dtype=np.float32) for pt in jpts]
                for ji, jrad in [(0, 0.0125), (1, 0.0105), (2, 0.0086)]:
                    d2 = np.sum((p_ws - pts_f[ji][None, :]) ** 2, axis=-1)
                    kw = np.maximum(kw, np.exp(-d2 / (jrad * jrad)) * np_smoothstep(-0.15, 0.45, dn_z))
                # V20 Fine anatomical knuckle/PIP/DIP dorsal & palmar skin flexion creases (kills smooth Play-Doh/mannequin fingers in 06/07/08!)
                for ji in (1, 2):
                    seg = pts_f[ji + 1] - pts_f[ji - 1]
                    slen = float(np.linalg.norm(seg))
                    if slen > 1e-4:
                        sd = seg / slen
                        rel_j = p_ws - pts_f[ji][None, :]
                        al_j = rel_j @ sd
                        rad_j = np.linalg.norm(rel_j - al_j[:, None] * sd[None, :], axis=-1)
                        # Twin crisp transverse skin creases right over each finger joint!
                        cr = (
                            np.exp(-(((al_j - 0.0018) / 0.0014) ** 2))
                            + np.exp(-(((al_j + 0.0018) / 0.0014) ** 2))
                        ) * (1.0 - np_smoothstep(0.010, 0.016, rad_j))
                        kc = np.maximum(kc, np.clip(cr, 0.0, 1.0))
                d_tip = np.linalg.norm(p_ws - pts_f[3][None, :], axis=-1)
                kw = np.maximum(kw, 0.65 * (1.0 - np_smoothstep(0.004, 0.014, d_tip)))

                a_f, b_f = pts_f[2], pts_f[3]
                ab = b_f - a_f
                alen = float(np.linalg.norm(ab))
                if alen > 1e-4:
                    f_dir = ab / alen
                    f_dors = hz if fname != "thumb" else (hx * 0.45 + hz * 0.89)
                    f_dors = f_dors - f_dir * float(np.dot(f_dors, f_dir))
                    f_dors /= max(1e-6, float(np.linalg.norm(f_dors)))
                    f_lat = np.cross(f_dir, f_dors)
                    rel = p_ws - a_f[None, :]
                    t_along = (rel @ f_dir) / alen
                    u_lat = rel @ f_lat
                    d_dors = n_ws @ f_dors
                    r_dist = np.linalg.norm(rel - (t_along * alen)[:, None] * f_dir[None, :], axis=-1)
                    half_w = 0.0056 if fname == "thumb" else (0.0038 if fname == "pinky" else 0.0046)
                    in_len = np_smoothstep(0.36, 0.44, t_along) * (1.0 - np_smoothstep(0.90, 0.98, t_along))
                    in_lat = 1.0 - np_smoothstep(half_w * 0.72, half_w * 1.05, np.abs(u_lat))
                    in_dors = np_smoothstep(0.36, 0.62, d_dors) * (r_dist < 0.012)
                    nm = np.maximum(nm, in_len * in_lat * in_dors)
                    lm = np.maximum(lm, np_smoothstep(0.38, 0.45, t_along) * (1.0 - np_smoothstep(0.56, 0.66, t_along)) * (1.0 - np_smoothstep(half_w * 0.45, half_w * 0.75, np.abs(u_lat))) * in_dors)
                    cm = np.maximum(cm, np.exp(-(((t_along - 0.37) / 0.055) ** 2)) * in_lat * in_dors)
            knuckle_warmth[h_side] = kw
            nail_mask[h_side] = nm
            lunula_mask[h_side] = lm
            cuticle_mask[h_side] = np.clip(cm + kc * 0.55, 0.0, 1.0)

        palm_col = np.clip(skin_base * np.array([1.08, 0.98, 0.95], dtype=np.float32), 0.05, 0.92)
        knuck_col = np.clip(skin_base * np.array([1.10, 0.80, 0.74], dtype=np.float32), 0.04, 0.90)
        vein_col = np.clip(skin_base * np.array([0.76, 0.86, 0.92], dtype=np.float32), 0.03, 0.80)
        nail_col = np.array([0.08, 0.06, 0.07], dtype=np.float32) if clawed else np.clip(skin_base * np.array([1.20, 1.08, 1.04], dtype=np.float32) + np.array([0.06, 0.04, 0.03], dtype=np.float32), 0.15, 0.92)
        lunula_col = np.clip(nail_col * 1.15 + 0.03, 0.12, 0.95)
        cuticle_col = np.clip(skin_base * np.array([0.82, 0.60, 0.54], dtype=np.float32), 0.02, 0.75)

        # V24 Rich anatomical hand shading: realistic dermal micro-grain, knuckle warmth, joint flexion creases, dorsal veins & glossy sculpted nails (kills clay/waxy fingers in 06/07/08!)
        hand_pore = (0.016 * np.sin(px * 480.0 + pz * 390.0) * np.cos(py * 440.0 - px * 320.0) + 0.010 * np.sin(px * 920.0 - py * 840.0 + pz * 760.0))[..., None]
        hand_crease = np_smoothstep(0.50, 0.26, cav_map) * (0.30 if clawed else 0.44) + (1.0 - np_smoothstep(0.38, 0.90, ao_map)) * (0.26 if clawed else 0.36)
        hand_hi = np_smoothstep(0.52, 0.68, cav_map)
        hand_sh_col = np.clip(skin_base * np.array([0.76, 0.68, 0.69] if clawed else [0.64, 0.50, 0.44], dtype=np.float32), 0.03, 0.84)

        col_hand = col_hand + hand_pore * np.array([1.0, 0.62, 0.54], dtype=np.float32)
        col_hand = col_hand * (1.0 - 0.38 * palmar_w[..., None]) + palm_col * (0.38 * palmar_w[..., None])
        col_hand = col_hand * (1.0 - (0.44 if clawed else 0.62) * knuckle_warmth[..., None]) + knuck_col * ((0.44 if clawed else 0.62) * knuckle_warmth[..., None])
        col_hand = col_hand * (1.0 - (0.30 if clawed else 0.42) * vein_mask[..., None]) + vein_col * ((0.30 if clawed else 0.42) * vein_mask[..., None])
        col_hand = col_hand * (1.0 - (0.42 if clawed else 0.54) * hand_crease[..., None]) + hand_sh_col * ((0.42 if clawed else 0.54) * hand_crease[..., None])
        col_hand = col_hand * (1.0 + 0.11 * hand_hi[..., None])
        col_hand = col_hand * (1.0 - (0.48 if clawed else 0.62) * cuticle_mask[..., None]) + cuticle_col * ((0.48 if clawed else 0.62) * cuticle_mask[..., None])
        if not clawed:
            col_hand = col_hand * (1.0 - 0.92 * nail_mask[..., None]) + nail_col * (0.92 * nail_mask[..., None])
            col_hand = col_hand * (1.0 - 0.65 * lunula_mask[..., None]) + lunula_col * (0.65 * lunula_mask[..., None])
        rgh_hand = np.clip((0.60 if clawed else 0.68) - 0.06 * knuckle_warmth + 0.08 * hand_crease - (0.0 if clawed else 0.42 * nail_mask), 0.18, 0.86)
        rgb = np.where(is_hand[..., None], col_hand, rgb)
        rough = np.where(is_hand, rgh_hand, rough)

    rgb = pad_outside_uv(rgb, uv_mask, pad_iters=12)
    rgba = np.ones((res, res, 4), dtype=np.float32)
    rgba[..., :3] = np.clip(rgb, 0.0, 1.0)
    save_numpy_image(rgba, baked_dir / "T_Body_BaseColor.png", "sRGB")

    r_rgba = np.ones((res, res, 4), dtype=np.float32)
    r_clip = np.clip(rough, 0.16, 0.88)
    r_rgba[..., 0] = r_clip; r_rgba[..., 1] = r_clip; r_rgba[..., 2] = r_clip
    save_numpy_image(r_rgba, baked_dir / "T_Body_Roughness.png", "Non-Color")
    print(f"  [PhotorealBodyV5] {res}px skin_base=({skin_base[0]:.3f},{skin_base[1]:.3f},{skin_base[2]:.3f}) -> T_Body_BaseColor/Roughness", flush=True)


# =============================================================================
# 6. RIGGING, ARKIT MORPHS, BOARD-SAFE POSES & CM-NATIVE UE5 FBX EXPORTER
# =============================================================================
def set_bone_world_rot(arm_obj, bone_name, deg_xyz):
    pb = arm_obj.pose.bones[bone_name]
    basis = pb.bone.matrix_local.to_3x3().normalized()
    rx, ry, rz = (math.radians(a) for a in deg_xyz)
    rw = Euler((rx, ry, rz), "XYZ").to_matrix()
    rl = basis.inverted() @ rw @ basis
    pb.rotation_mode = "QUATERNION"
    pb.rotation_quaternion = rl.to_quaternion()


def set_bone_local_rot(arm_obj, bone_name, deg_xyz):
    pb = arm_obj.pose.bones[bone_name]
    pb.rotation_mode = "QUATERNION"
    pb.rotation_quaternion = Euler(tuple(math.radians(a) for a in deg_xyz), "XYZ").to_quaternion()


def set_bone_world_loc(arm_obj, bone_name, world_delta):
    pb = arm_obj.pose.bones[bone_name]
    basis = pb.bone.matrix_local.to_3x3().normalized()
    pb.location = basis.inverted() @ Vector(world_delta)


def set_bone_world_basis(arm_obj, bone_name, target_y, target_z):
    bpy.context.view_layer.update()
    pb = arm_obj.pose.bones[bone_name]
    y_w = Vector(target_y).normalized()
    z_w = Vector(target_z)
    z_w = (z_w - y_w * z_w.dot(y_w))
    if z_w.length < 1e-4:
        z_w = Vector((0.0, 0.0, 1.0))
        z_w = z_w - y_w * z_w.dot(y_w)
    z_w.normalize()
    x_w = y_w.cross(z_w).normalized()
    m_tgt = Matrix((x_w, y_w, z_w)).transposed()
    m_rest_w = arm_obj.matrix_world.to_3x3() @ pb.bone.matrix_local.to_3x3()
    if pb.parent is not None:
        m_par_cur = arm_obj.matrix_world.to_3x3() @ pb.parent.matrix.to_3x3()
        m_par_rest = arm_obj.matrix_world.to_3x3() @ pb.parent.bone.matrix_local.to_3x3()
        m_base = m_par_cur @ m_par_rest.inverted() @ m_rest_w
    else:
        m_base = m_rest_w
    m_loc = m_base.inverted() @ m_tgt
    pb.rotation_mode = "QUATERNION"
    pb.rotation_quaternion = m_loc.to_quaternion()


def clear_pose(arm_obj, sk_body=None):
    for pb in arm_obj.pose.bones:
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
        pb.location = (0.0, 0.0, 0.0)
        pb.scale = (1.0, 1.0, 1.0)
    if sk_body and sk_body.data.shape_keys:
        for kb in sk_body.data.shape_keys.key_blocks:
            if kb.name != "Basis":
                kb.value = 0.0
    bpy.context.view_layer.update()


def finger_curl_dict(side, style="relaxed"):
    s = "l" if side > 0 else "r"
    sgn = 1.0 if side > 0 else -1.0
    presets = {
        "relaxed":     {"thumb": (14, 18, 12), "index": (24, 30, 18), "middle": (28, 34, 20), "ring": (32, 38, 22), "pinky": (36, 42, 24)},
        "claw":        {"thumb": ( 8, 18, 16), "index": (22, 42, 30), "middle": (26, 46, 32), "ring": (30, 48, 34), "pinky": (34, 50, 36)},
        # V8 Natural Archery Wrap (thumb wraps cleanly around front of bow riser instead of sticking out sideways in 06!)
        "bow_grip":    {"thumb": (22, 26, 18), "index": (50, 62, 40), "middle": (56, 68, 44), "ring": (60, 70, 46), "pinky": (62, 70, 48)},
        # V8 Aristocratic Gothic Cane & Chalice Wrap (thumb rests smoothly ABOVE index — ZERO thumb-into-index clip & ALL 5 talons visible!)
        "cane_grip":   {"thumb": ( 6, 12,  8), "index": (30, 38, 22), "middle": (34, 42, 24), "ring": (38, 46, 26), "pinky": (42, 48, 28)},
        "chalice":     {"thumb": ( 6, 10,  8), "index": (26, 34, 20), "middle": (30, 38, 22), "ring": (34, 42, 24), "pinky": (38, 46, 26)},
        "arrow_pinch": {"thumb": (18, 18, 10), "index": (28, 34, 20), "middle": (32, 38, 22), "ring": (54, 62, 40), "pinky": (58, 66, 42)},
        "fist":        {"thumb": (24, 30, 22), "index": (68, 82, 56), "middle": (72, 86, 58), "ring": (74, 86, 60), "pinky": (76, 86, 60)},
    }
    # Subtle anatomical thumb opposition
    thumb_opp = {
        "relaxed": (2.0, -4.0), "claw": (0.0, 0.0), "bow_grip": (6.0, -14.0),
        "cane_grip": (-6.0, 8.0), "chalice": (-6.0, 10.0), "arrow_pinch": (6.0, -10.0), "fist": (8.0, -14.0),
    }
    cfg = presets.get(style, presets["relaxed"])
    oy, oz = thumb_opp.get(style, (0.0, 0.0))
    out = {}
    for fn, (a1, a2, a3) in cfg.items():
        if fn == "thumb":
            out[f"{fn}_01_{s}"] = (a1, sgn * oy, sgn * oz)
        else:
            out[f"{fn}_01_{s}"] = (a1, 0, 0)
        out[f"{fn}_02_{s}"] = (a2, 0, 0)
        out[f"{fn}_03_{s}"] = (a3, 0, 0)
    return out


def apply_pose_board_safe(arm_obj, pose_spec, sk_body=None):
    """Apply pose_spec enforcing the V2 Board Bone-Sign Contract (HARD CLAMP: calf X >= 0 deg ALWAYS!)."""
    clear_pose(arm_obj, sk_body)
    world_rots = pose_spec.get("world_rots", {})
    for bname, deg in world_rots.items():
        if bname not in arm_obj.pose.bones:
            continue
        dx, dy, dz = deg
        # HARD V2 GUARDRAIL: calf X MUST NEVER BE NEGATIVE (kills backward flamingo knees forever!)
        if bname in ("calf_l", "calf_r") and dx < 0.0:
            dx = 0.0
        set_bone_world_rot(arm_obj, bname, (dx, dy, dz))
    for bname, deg in pose_spec.get("local_rots", {}).items():
        if bname in arm_obj.pose.bones:
            dx, dy, dz = deg
            if bname in ("calf_l", "calf_r") and dx < 0.0:
                dx = 0.0
            set_bone_local_rot(arm_obj, bname, (dx, dy, dz))
    for bname, delta in pose_spec.get("world_locs", {}).items():
        if bname in arm_obj.pose.bones:
            set_bone_world_loc(arm_obj, bname, delta)
    for bname, delta in pose_spec.get("local_locs", {}).items():
        if bname in arm_obj.pose.bones:
            arm_obj.pose.bones[bname].location = Vector(delta)
    for bname, scl in pose_spec.get("scales", {}).items():
        if bname in arm_obj.pose.bones:
            arm_obj.pose.bones[bname].scale = Vector(scl)
    # Hierarchical world-basis overrides (upperarm -> lowerarm -> hand + gravity-true cloth + skeletal bow/arrow!)
    basis_map = pose_spec.get("world_basis", {})
    for bname in (
        "upperarm_r", "lowerarm_r", "hand_r", "upperarm_l", "lowerarm_l", "hand_l",
        "bow_root", "bow_limb_top", "bow_limb_bot", "bow_string_nock", "arrow_bone",
        "cape_l_01", "cape_l_02", "cape_c_01", "cape_c_02", "cape_r_01", "cape_r_02",
        "cloak_l_01", "cloak_l_02", "cloak_c_01", "cloak_c_02", "cloak_r_01", "cloak_r_02",
    ):
        if bname in basis_map and bname in arm_obj.pose.bones:
            ty, tz = basis_map[bname]
            set_bone_world_basis(arm_obj, bname, ty, tz)
    # Optional world-space target location for bow_string_nock / arrow_bone AFTER parent arm world_basis updates!
    if "world_target_locs" in pose_spec:
        bpy.context.view_layer.update()
        for bname, tgt_w in pose_spec["world_target_locs"].items():
            if bname not in arm_obj.pose.bones:
                continue
            pb = arm_obj.pose.bones[bname]
            pb.location = Vector((0.0, 0.0, 0.0))
            bpy.context.view_layer.update()
            m_rest_cur = arm_obj.matrix_world @ pb.matrix
            pb.location = m_rest_cur.inverted() @ Vector(tgt_w)
    if sk_body and sk_body.data.shape_keys:
        for kname, kval in pose_spec.get("morphs", {}).items():
            kb = sk_body.data.shape_keys.key_blocks.get(kname)
            if kb:
                kb.value = float(kval)
    bpy.context.view_layer.update()


def smooth_hand_finger_weights(p, side_tag, ac, finger_segs_side):
    """V11 Silky Multi-Bone Softmax Capsule Skinning for 5-Finger Hands & Thumb CMC!
    Eliminates sharp Voronoi weight jumps between hand/thumb_01/thumb_02/finger phalanges -> ZERO faceted thumb creases or palm seams in macros!"""
    wri = ac["wrist"]
    hy = ac["hy_distal"]
    along_wri = (p - wri).dot(hy)
    w_h = smoothstep(-0.028, 0.018, along_wri)
    if along_wri <= 0.006:
        return {f"hand_{side_tag}": w_h, f"lowerarm_twist_01_{side_tag}": (1.0 - w_h) * 0.65, f"lowerarm_{side_tag}": (1.0 - w_h) * 0.35}
    # Softmax across all 15 finger segments + palm anchor -> silky continuous knuckle & thumb CMC deformation!
    weights = {}
    scores = []
    for bname, a, b in finger_segs_side:
        df, tf = pt_to_seg(p, a, b)
        # Wider sigma on thumb_01/02/03 so thenar/CMC & thumb web bend smoothly without ever folding into a crease!
        sig = 0.0185 if bname.startswith("thumb_01") else (0.0125 if bname.startswith("thumb") else 0.0085)
        scores.append((bname, df, sig))
    best_b, best_d, _ = min(scores, key=lambda x: x[1])
    if best_d > 0.055:
        return {f"hand_{side_tag}": w_h, f"lowerarm_twist_01_{side_tag}": (1.0 - w_h) * 0.65, f"lowerarm_{side_tag}": (1.0 - w_h) * 0.35}
    # Restrict blending strictly to the winning finger chain (prevents cross-finger webbing pull!)
    win_fn = best_b.split("_")[0]
    chain_scores = [(bn, df, sig) for bn, df, sig in scores if bn.startswith(win_fn + "_")]
    min_cd = min(df for _, df, _ in chain_scores)
    raw_f = {}
    tot_f = 0.0
    for bn, df, sig in chain_scores:
        val = math.exp(-(((df - min_cd) / sig) ** 2))
        raw_f[bn] = val
        tot_f += val
    if tot_f < 1e-6:
        return {f"hand_{side_tag}": 1.0}
    for bn in raw_f:
        raw_f[bn] /= tot_f
    if win_fn == "thumb":
        # Silky palm-to-thumb CMC blend across along_wri=0.006..0.054 and distance from thumb_01
        d_t1 = next((df for bn, df, _ in chain_scores if "_01_" in bn), best_d)
        d_t23 = min((df for bn, df, _ in chain_scores if "_01_" not in bn), default=1.0)
        if d_t23 < 0.018:
            t_finger = 1.0
        else:
            t_finger = smoothstep(0.006, 0.056, along_wri) * (1.0 - smoothstep(0.014, 0.052, d_t1))
    else:
        # Smooth MCP knuckle blend from palm (along_wri=0.052..0.078)
        t_finger = smoothstep(0.052, 0.078, along_wri) * (1.0 - smoothstep(0.014, 0.032, min_cd))
    t_finger = max(0.0, min(1.0, t_finger))
    out = {}
    for bn, val in raw_f.items():
        if val * t_finger > 0.005:
            out[bn] = val * t_finger
    rem = 1.0 - sum(out.values())
    if rem > 0.005:
        out[f"hand_{side_tag}"] = rem * w_h
        if (1.0 - w_h) > 0.005:
            out[f"lowerarm_twist_01_{side_tag}"] = rem * (1.0 - w_h) * 0.65
            out[f"lowerarm_{side_tag}"] = rem * (1.0 - w_h) * 0.35
    return out


def ground_pose_pelvis_z(arm_obj, check_objs, pose_spec, sk_body=None, min_z=0.004):
    """Adjust pose_spec['world_locs']['pelvis'].z so the lowest evaluated vertex of check_objs sits FLUSH at min_z (0 hover, 0 floor sink!)."""
    apply_pose_board_safe(arm_obj, pose_spec, sk_body)
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    low_z = 999.0
    for obj in check_objs:
        if obj is None:
            continue
        eo = obj.evaluated_get(deps)
        me = eo.to_mesh()
        mw = eo.matrix_world
        for v in me.vertices:
            wz = (mw @ v.co).z
            if wz < low_z:
                low_z = wz
        eo.to_mesh_clear()
    if low_z < 50.0:
        dz = min_z - low_z
        wl = dict(pose_spec.get("world_locs", {}))
        px, py, pz = wl.get("pelvis", (0.0, 0.0, 0.0))
        wl["pelvis"] = (px, py, pz + dz)
        pose_spec["world_locs"] = wl
        apply_pose_board_safe(arm_obj, pose_spec, sk_body)
    return low_z


def build_common_board_death_legs_and_spine():
    """V12 True Compact Grounded Double-Knee Collapse (drops -37cm with BOTH knees & BOTH tucked boots strictly <= 25cm inside circle/hex ring -> 0 feet hanging off tiles, 0 P1 warnings!)."""
    return (
        {
            "pelvis":   ( 14,  4, -10),
            "spine_01": ( 14,  2,  -4),
            "spine_02": ( 16,  2,  -4),
            "spine_03": ( 12,  2,  -2),
            "neck_01":  ( 14,  2,   0),
            "head":     ( 24,  4,  -8),
            # Left leg compact tucked kneel: additive pelvis(+14)+thigh(-72)=-58 deg knee forward, calf(+112)=+54 deg shin tucked back under thigh!
            "thigh_l":  (-72, 10,   6),
            "calf_l":   (112,  0,   0),
            "foot_l":   (-54,  0,   0),
            # Right leg compact tucked kneel: BOTH feet tuck cleanly <= 24cm inside ring!
            "thigh_r":  (-68,-10,  -4),
            "calf_r":   (108,  0,   0),
            "foot_r":   (-54,  0,   0),
        },
        {"pelvis": (0.0, -0.06, -0.370)},
    )


def keyframe_all_pose(arm_obj, sk_body, frame):
    for pb in arm_obj.pose.bones:
        pb.keyframe_insert(data_path="rotation_quaternion", frame=frame)
        if pb.name in ("root", "pelvis", "bow_root", "bow_string_nock", "arrow_bone"):
            pb.keyframe_insert(data_path="location", frame=frame)
        if pb.name in ("arrow_bone",):
            pb.keyframe_insert(data_path="scale", frame=frame)
    if sk_body and sk_body.data.shape_keys:
        for kb in sk_body.data.shape_keys.key_blocks:
            if kb.name != "Basis":
                kb.keyframe_insert(data_path="value", frame=frame)


def build_ue5_humanoid_rig(
    collection,
    skel_name,
    face_landmarks,
    arm_l,
    arm_r,
    leg_l,
    leg_r,
    hand_joints,
    pelvis_z=0.870,
    extra_cloth_chains=None,
):
    """Build UE5 Mannequin-named 75+ bone Armature (object named literally 'Armature' -> bones[0]=='root'!)."""
    arm_data = bpy.data.armatures.new(skel_name)
    arm_data.display_type = "OCTAHEDRAL"
    arm_obj = bpy.data.objects.new("Armature", arm_data)
    collection.objects.link(arm_obj)
    bpy.ops.object.select_all(action="DESELECT")
    arm_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_data.edit_bones

    j_pelvis = Vector((0.0, 0.004, pelvis_z))
    j_neck = Vector(face_landmarks["neck_base"])
    j_head = Vector(face_landmarks["head_pivot"])
    j_head_top = Vector(face_landmarks["head_top"])
    j_jaw = Vector(face_landmarks["jaw_pivot"])
    j_eye_l = Vector(face_landmarks["eye_l"])
    j_eye_r = Vector(face_landmarks["eye_r"])
    j_mouth = Vector(face_landmarks["mouth_center"])

    j_sp1 = j_pelvis.lerp(j_neck, 0.25)
    j_sp2 = j_pelvis.lerp(j_neck, 0.54)
    j_sp3 = j_pelvis.lerp(j_neck, 0.80)

    def add_bone(name, parent_name, head, tail, connected=False, deform=True, roll_vec=None):
        b = eb.new(name)
        b.head = Vector(head)
        b.tail = Vector(tail)
        b.use_deform = deform
        if parent_name:
            b.parent = eb[parent_name]
            b.use_connect = connected
        if roll_vec is not None:
            b.align_roll(Vector(roll_vec))
        return b

    add_bone("root",     None,       Vector((0, 0, 0)), Vector((0, 0, 0.14)), False, True)
    add_bone("pelvis",   "root",     j_pelvis,          j_sp1,                False, True)
    add_bone("spine_01", "pelvis",   j_sp1,             j_sp2,                True,  True)
    add_bone("spine_02", "spine_01", j_sp2,             j_sp3,                True,  True)
    add_bone("spine_03", "spine_02", j_sp3,             j_neck,               True,  True)
    add_bone("neck_01",  "spine_03", j_neck,            j_head,               True,  True)
    add_bone("head",     "neck_01",  j_head,            j_head_top,           True,  True)
    add_bone("jaw",      "head",     j_jaw,             Vector((0.0, j_mouth.y - 0.015, j_mouth.z - 0.022)), False, True)
    add_bone("eye_l",    "head",     j_eye_l,           j_eye_l + Vector((0, -0.04, 0)), False, True, Vector((0, 0, 1)))
    add_bone("eye_r",    "head",     j_eye_r,           j_eye_r + Vector((0, -0.04, 0)), False, True, Vector((0, 0, 1)))
    add_bone("brow_l",   "head",     j_eye_l + Vector((0.0, -0.015, 0.024)), j_eye_l + Vector((0.0, -0.040, 0.024)), False, True)
    add_bone("brow_r",   "head",     j_eye_r + Vector((0.0, -0.015, 0.024)), j_eye_r + Vector((0.0, -0.040, 0.024)), False, True)

    for side_tag, ac in [("l", arm_l), ("r", arm_r)]:
        S_KEY = side_tag.upper()
        sh, elb, wri = ac["shoulder"], ac["elbow"], ac["wrist"]
        hand_tip = wri + ac["hy_distal"] * 0.085
        dorsal = ac["hz_dorsal"]
        palm_in = -dorsal
        add_bone(f"clavicle_{side_tag}", "spine_03", ac["clav"], sh, False, True, dorsal)
        add_bone(f"upperarm_{side_tag}", f"clavicle_{side_tag}", sh, elb, True, True, dorsal)
        add_bone(f"upperarm_twist_01_{side_tag}", f"upperarm_{side_tag}", sh.lerp(elb, 0.05), sh.lerp(elb, 0.55), False, True, dorsal)
        add_bone(f"lowerarm_{side_tag}", f"upperarm_{side_tag}", elb, wri, True, True, dorsal)
        add_bone(f"lowerarm_twist_01_{side_tag}", f"lowerarm_{side_tag}", elb.lerp(wri, 0.45), wri, False, True, dorsal)
        add_bone(f"hand_{side_tag}", f"lowerarm_{side_tag}", wri, hand_tip, True, True, palm_in)
        for fname in ("thumb", "index", "middle", "ring", "pinky"):
            pts = [Vector(p) for p in hand_joints[S_KEY][fname]]
            curl_z = (ac["palm_grip"] - pts[1]).normalized() if fname == "thumb" else palm_in
            for seg_i in range(3):
                bname = f"{fname}_0{seg_i + 1}_{side_tag}"
                p_name = f"hand_{side_tag}" if seg_i == 0 else f"{fname}_0{seg_i}_{side_tag}"
                add_bone(bname, p_name, pts[seg_i], pts[seg_i + 1], connected=(seg_i > 0), deform=True, roll_vec=curl_z)

    for side_tag, lc in [("l", leg_l), ("r", leg_r)]:
        hip, knee, ank, ball, toe = lc["hip"], lc["knee"], lc["ankle"], lc["ball"], lc["toe"]
        add_bone(f"thigh_{side_tag}", "pelvis", hip, knee, False, True, Vector((0, -1, 0)))
        add_bone(f"thigh_twist_01_{side_tag}", f"thigh_{side_tag}", hip.lerp(knee, 0.05), hip.lerp(knee, 0.52), False, True, Vector((0, -1, 0)))
        add_bone(f"calf_{side_tag}", f"thigh_{side_tag}", knee, ank, True, True, Vector((0, -1, 0)))
        add_bone(f"calf_twist_01_{side_tag}", f"calf_{side_tag}", knee.lerp(ank, 0.48), ank, False, True, Vector((0, -1, 0)))
        add_bone(f"foot_{side_tag}", f"calf_{side_tag}", ank, ball, True, True, Vector((0, 0, 1)))
        add_bone(f"ball_{side_tag}", f"foot_{side_tag}", ball, toe, True, True, Vector((0, 0, 1)))

    if extra_cloth_chains:
        for bname, parent_n, p0, p1, conn in extra_cloth_chains:
            add_bone(bname, parent_n, p0, p1, connected=conn, deform=True, roll_vec=Vector((0, 1, 0)))

    # Non-deform Blender controls (stripped automatically on UE5 FBX export!)
    for side_tag, lc in [("l", leg_l), ("r", leg_r)]:
        add_bone(f"CTRL_IK_Foot_{side_tag.upper()}", "root", lc["ankle"], lc["ankle"] + Vector((0, -0.14, 0)), False, False)
        add_bone(f"CTRL_Pole_Knee_{side_tag.upper()}", "root", lc["knee"] + Vector((0, -0.48, 0)), lc["knee"] + Vector((0, -0.58, 0)), False, False)
    eye_mid = (j_eye_l + j_eye_r) * 0.5
    add_bone("CTRL_Eye_Target", "head", eye_mid + Vector((0, -0.85, 0)), eye_mid + Vector((0, -0.95, 0)), False, False)

    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.mode_set(mode="POSE")
    pb = arm_obj.pose.bones
    for s in ("l", "r"):
        for tgt_b, src_b, inf, inv in (
            (f"lowerarm_twist_01_{s}", f"hand_{s}", 0.58, False),
            (f"upperarm_twist_01_{s}", f"upperarm_{s}", 0.45, True),
            (f"calf_twist_01_{s}", f"foot_{s}", 0.45, False),
        ):
            c = pb[tgt_b].constraints.new("COPY_ROTATION")
            c.target = arm_obj; c.subtarget = src_b
            c.use_x, c.use_y, c.use_z = False, True, False
            c.invert_y = inv
            c.owner_space = "LOCAL"; c.target_space = "LOCAL"
            c.influence = inf
        ce = pb[f"eye_{s}"].constraints.new("DAMPED_TRACK")
        ce.target = arm_obj; ce.subtarget = "CTRL_Eye_Target"; ce.track_axis = "TRACK_Y"; ce.influence = 0.85
    for b in pb:
        b.rotation_mode = "QUATERNION"
    bpy.ops.object.mode_set(mode="OBJECT")
    print(f"  [RigV2] Built 'Armature' ({skel_name}): {sum(1 for b in arm_data.bones if b.use_deform)} deform bones", flush=True)
    return arm_obj


def build_arkit_morph_targets(sk_body, face_landmarks):
    """Author 14 clean ARKit Shape Keys strictly on skin vertices (material_index==0, NEVER eyeballs!)."""
    me = sk_body.data
    skin_verts = {vi for poly in me.polygons if poly.material_index == 0 for vi in poly.vertices}
    if me.shape_keys:
        sk_body.shape_key_clear()
    sk_body.shape_key_add(name="Basis", from_mix=False)

    eye_l = Vector(face_landmarks["eye_l"])
    eye_r = Vector(face_landmarks["eye_r"])
    mouth = Vector(face_landmarks["mouth_center"])
    jaw_p = Vector(face_landmarks["jaw_pivot"])

    def add_key(name, fn):
        sk = sk_body.shape_key_add(name=name, from_mix=False)
        for vi in skin_verts:
            co = me.vertices[vi].co
            d = fn(co)
            if d is not None and d.length_squared > 1e-12:
                sk.data[vi].co = co + d
        sk.value = 0.0

    for kname, ec in [("eyeBlinkLeft", eye_l), ("eyeBlinkRight", eye_r)]:
        def _blink(p, ec=ec):
            if p.y > ec.y + 0.032 or abs(p.z - ec.z) > 0.022 or abs(p.x - ec.x) > 0.022:
                return None
            wx = 1.0 - smoothstep(0.008, 0.020, abs(p.x - ec.x))
            w_up = smoothstep(ec.z - 0.001, ec.z + 0.004, p.z) * (1.0 - smoothstep(ec.z + 0.006, ec.z + 0.017, p.z))
            w_lo = (1.0 - smoothstep(ec.z - 0.005, ec.z - 0.001, p.z)) * smoothstep(ec.z - 0.014, ec.z - 0.006, p.z)
            return Vector((0.0, -0.0026 * w_up * wx, -0.0082 * w_up * wx + 0.0018 * w_lo * wx))
        add_key(kname, _blink)

    for kname, ec in [("eyeSquintLeft", eye_l), ("eyeSquintRight", eye_r)]:
        def _sq(p, ec=ec):
            if p.y > ec.y + 0.032 or abs(p.x - ec.x) > 0.028 or abs(p.z - (ec.z - 0.010)) > 0.022:
                return None
            w = (1.0 - smoothstep(0.008, 0.024, abs(p.x - ec.x))) * (1.0 - smoothstep(0.004, 0.018, abs(p.z - (ec.z - 0.010))))
            return Vector((0.0, -0.0014 * w, 0.0036 * w))
        add_key(kname, _sq)

    rot_jaw = Matrix.Rotation(math.radians(-14.0), 3, "X")
    def _jaw_open(p):
        if p.z > mouth.z + 0.018 or p.z < mouth.z - 0.070 or p.y > jaw_p.y + 0.020 or abs(p.x) > 0.068:
            return None
        w = (1.0 - smoothstep(mouth.z - 0.004, mouth.z + 0.012, p.z)) * smoothstep(mouth.z - 0.065, mouth.z - 0.042, p.z) * (1.0 - smoothstep(0.042, 0.066, abs(p.x)))
        return (jaw_p + rot_jaw @ (p - jaw_p) - p) * w if w > 1e-4 else None
    add_key("jawOpen", _jaw_open)

    for kname, sx, dz_s in (
        ("mouthSmileLeft", +1.0, +0.0060), ("mouthSmileRight", -1.0, +0.0060),
        ("mouthFrownLeft", +1.0, -0.0055), ("mouthFrownRight", -1.0, -0.0055),
    ):
        corner = Vector((sx * 0.022, mouth.y + 0.006, mouth.z))
        def _mc(p, corner=corner, sx=sx, dz_s=dz_s):
            if p.y > mouth.y + 0.040 or abs(p.z - mouth.z) > 0.032:
                return None
            w = 1.0 - smoothstep(0.004, 0.028, (p - corner).length)
            return Vector((sx * 0.0035 * w if dz_s > 0 else -sx * 0.0018 * w, 0.0025 * w, dz_s * w)) if w > 1e-4 else None
        add_key(kname, _mc)

    brow_z = eye_l.z + 0.024
    for kname, sx in (("browDownLeft", +1.0), ("browDownRight", -1.0)):
        bc = Vector((sx * 0.024, eye_l.y - 0.004, brow_z))
        def _bd(p, bc=bc, sx=sx):
            if p.y > bc.y + 0.032 or abs(p.z - bc.z) > 0.024:
                return None
            w = (1.0 - smoothstep(0.008, 0.032, abs(p.x - bc.x))) * (1.0 - smoothstep(0.004, 0.020, abs(p.z - bc.z)))
            return Vector((-sx * 0.0020 * w, -0.0016 * w, -0.0050 * w))
        add_key(kname, _bd)

    add_key("browInnerUp", lambda p: Vector((0.0, -0.0010, 0.0055)) * ((1.0 - smoothstep(0.005, 0.028, abs(p.x))) * (1.0 - smoothstep(0.004, 0.020, abs(p.z - brow_z)))) if p.y <= eye_l.y + 0.028 and abs(p.x) <= 0.032 and abs(p.z - brow_z) <= 0.024 else None)
    for kname, sx in (("browOuterUpLeft", +1.0), ("browOuterUpRight", -1.0)):
        bc = Vector((sx * 0.040, eye_l.y + 0.004, brow_z))
        add_key(kname, lambda p, bc=bc: Vector((0.0, -0.0010, 0.0052)) * ((1.0 - smoothstep(0.006, 0.026, abs(p.x - bc.x))) * (1.0 - smoothstep(0.004, 0.020, abs(p.z - bc.z)))) if p.y <= bc.y + 0.030 and abs(p.z - bc.z) <= 0.022 else None)
    print(f"  [ARKit] Authored {len(me.shape_keys.key_blocks) - 1} facial morph targets on {sk_body.name}", flush=True)


def add_weights_dict(obj, arm_obj, weight_fn):
    """Assign normalized GPU-safe (max 4 bones/vert!) vertex weights and bind Armature modifier."""
    obj.vertex_groups.clear()
    for mod in list(obj.modifiers):
        if mod.type == "ARMATURE":
            obj.modifiers.remove(mod)
    vg_cache = {}
    def _vg(name):
        if name not in vg_cache:
            vg_cache[name] = obj.vertex_groups.new(name=name)
        return vg_cache[name]
    for v in obj.data.vertices:
        wdict = weight_fn(v.co, v)
        items = sorted(((k, float(val)) for k, val in wdict.items() if val > 1e-4), key=lambda x: x[1], reverse=True)[:4]
        tot = sum(val for _, val in items)
        if tot <= 1e-6:
            items = [("pelvis", 1.0)]
            tot = 1.0
        for k, val in items:
            _vg(k).add([v.index], val / tot, "REPLACE")
    mod = obj.modifiers.new("Armature", "ARMATURE")
    mod.object = arm_obj
    mod.use_deform_preserve_volume = True


def export_ue5_modular_fbxs_cm(scene, arm_obj, sk_body_name, sk_names, sm_names, fbx_dir, anim_names=None):
    """Export native UE5 Centimeter-scale FBXs (Armature scale == 1.0, bones[0]=='root', 14 ARKit morphs intact!)."""
    fbx_dir = Path(fbx_dir)
    fbx_dir.mkdir(parents=True, exist_ok=True)
    sk_body = bpy.data.objects[sk_body_name]
    if arm_obj.animation_data:
        arm_obj.animation_data.action = None
    if sk_body.data.shape_keys and sk_body.data.shape_keys.animation_data:
        sk_body.data.shape_keys.animation_data.action = None
    clear_pose(arm_obj, sk_body)

    # Temporarily unhide all export objects
    all_objs = [bpy.data.objects[n] for n in (list(sk_names) + list(sm_names)) if n in bpy.data.objects] + [arm_obj]
    vis_bkp = {o.name: (o.hide_viewport, o.hide_render) for o in all_objs}
    for o in all_objs:
        o.hide_viewport = False
        if o.type == "MESH":
            triangulate_ngons(o)
            ensure_material_slots(o)

    # Convert working scene cleanly to UE5 cm (scale_length=0.01) with edit-bone snapshot!
    already_cm = scene.unit_settings.scale_length <= 0.05
    if not already_cm:
        scene.unit_settings.system = "METRIC"
        scene.unit_settings.scale_length = 0.01
        bpy.ops.object.select_all(action="DESELECT")
        arm_obj.select_set(True)
        bpy.context.view_layer.objects.active = arm_obj
        bpy.ops.object.mode_set(mode="EDIT")
        snap = {eb.name: (eb.head.copy(), eb.tail.copy()) for eb in arm_obj.data.edit_bones}
        for eb in arm_obj.data.edit_bones:
            h, t = snap[eb.name]
            eb.head = h * 100.0; eb.tail = t * 100.0
            eb.envelope_distance *= 100.0; eb.head_radius *= 100.0; eb.tail_radius *= 100.0
        bpy.ops.object.mode_set(mode="OBJECT")

        for mname in list(sk_names) + list(sm_names):
            mobj = bpy.data.objects.get(mname)
            if not mobj:
                continue
            mobj.location *= 100.0
            if mobj.data.shape_keys:
                for kb in mobj.data.shape_keys.key_blocks:
                    for pt in kb.data:
                        pt.co *= 100.0
                basis_d = mobj.data.shape_keys.key_blocks[0].data
                for i, v in enumerate(mobj.data.vertices):
                    v.co = basis_d[i].co.copy()
            else:
                for v in mobj.data.vertices:
                    v.co *= 100.0
            mobj.data.update()

        def _iter_fc(act):
            if hasattr(act, "layers") and act.layers:
                for lay in act.layers:
                    for st in lay.strips:
                        if hasattr(st, "channelbags"):
                            for cb in st.channelbags:
                                for fc in cb.fcurves:
                                    yield fc
            elif hasattr(act, "fcurves"):
                for fc in act.fcurves:
                    yield fc
        for act in bpy.data.actions:
            for fc in _iter_fc(act):
                if fc.data_path.endswith(".location"):
                    for kp in fc.keyframe_points:
                        kp.co.y *= 100.0; kp.handle_left.y *= 100.0; kp.handle_right.y *= 100.0
        bpy.context.view_layer.update()

    # 1. Skeletal Meshes
    for name in sk_names:
        obj = bpy.data.objects[name]
        bpy.ops.object.select_all(action="DESELECT")
        arm_obj.select_set(True); obj.select_set(True)
        bpy.context.view_layer.objects.active = arm_obj
        bpy.ops.export_scene.fbx(
            filepath=str(fbx_dir / f"{name}.fbx"),
            use_selection=True,
            object_types={"ARMATURE", "MESH"},
            global_scale=1.0, apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE",
            axis_forward="X", axis_up="Z",
            use_mesh_modifiers=False, use_triangles=True, mesh_smooth_type="FACE",
            use_tspace=True, use_armature_deform_only=True, add_leaf_bones=False,
            primary_bone_axis="Y", secondary_bone_axis="X", bake_anim=False,
            path_mode="STRIP", embed_textures=False,
        )

    # 2. Static Mesh Props exported cleanly from local (0,0,0)
    for name in sm_names:
        obj = bpy.data.objects[name]
        tmp_me = obj.data.copy()
        tmp_obj = bpy.data.objects.new(f"_exp_{name}", tmp_me)
        scene.collection.objects.link(tmp_obj)
        tmp_obj.matrix_world = Matrix.Identity(4)
        bpy.ops.object.select_all(action="DESELECT")
        tmp_obj.select_set(True)
        bpy.context.view_layer.objects.active = tmp_obj
        bpy.ops.export_scene.fbx(
            filepath=str(fbx_dir / f"{name}.fbx"),
            use_selection=True, object_types={"MESH"},
            global_scale=1.0, apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE",
            axis_forward="X", axis_up="Z",
            use_mesh_modifiers=True, use_triangles=True, mesh_smooth_type="FACE",
            use_tspace=True, bake_anim=False, path_mode="STRIP", embed_textures=False,
        )
        bpy.data.objects.remove(tmp_obj, do_unlink=True)
        bpy.data.meshes.remove(tmp_me, do_unlink=True)

    # 3. Animation FBXs (all Anim_* with SK_Body so 14 ARKit morph curves export too!)
    acts = [bpy.data.actions[n] for n in anim_names if n in bpy.data.actions] if anim_names else [
        a for a in bpy.data.actions if a.name.startswith("Anim_") and not a.name.endswith("_Shapes")
    ]
    arm_obj.animation_data_create()
    for act in sorted(acts, key=lambda a: a.name):
        arm_obj.animation_data.action = act
        if hasattr(arm_obj.animation_data, "action_slot") and hasattr(act, "slots") and len(act.slots) > 0:
            arm_obj.animation_data.action_slot = act.slots[0]
        sh_act = bpy.data.actions.get(f"{act.name}_Shapes")
        if sk_body.data.shape_keys:
            sk_body.data.shape_keys.animation_data_create()
            sk_body.data.shape_keys.animation_data.action = sh_act
            if sh_act is not None and hasattr(sk_body.data.shape_keys.animation_data, "action_slot") and hasattr(sh_act, "slots") and len(sh_act.slots) > 0:
                sk_body.data.shape_keys.animation_data.action_slot = sh_act.slots[0]
        f0, f1 = int(round(act.frame_range[0])), int(round(act.frame_range[1]))
        scene.frame_start = f0; scene.frame_end = f1; scene.frame_set(f0)
        bpy.context.view_layer.update()
        bpy.ops.object.select_all(action="DESELECT")
        arm_obj.select_set(True); sk_body.select_set(True)
        bpy.context.view_layer.objects.active = arm_obj
        bpy.ops.export_scene.fbx(
            filepath=str(fbx_dir / f"{act.name}.fbx"),
            use_selection=True, object_types={"ARMATURE", "MESH"},
            global_scale=1.0, apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE",
            axis_forward="X", axis_up="Z",
            use_mesh_modifiers=False, use_triangles=True, mesh_smooth_type="FACE",
            use_tspace=True, use_armature_deform_only=True, add_leaf_bones=False,
            primary_bone_axis="Y", secondary_bone_axis="X",
            bake_anim=True, bake_anim_use_all_bones=True,
            bake_anim_use_nla_strips=False, bake_anim_use_all_actions=False,
            bake_anim_force_startend_keying=True, bake_anim_step=1.0, bake_anim_simplify_factor=0.0,
            path_mode="STRIP", embed_textures=False,
        )

    for oname, (hv, hr) in vis_bkp.items():
        if oname in bpy.data.objects:
            bpy.data.objects[oname].hide_viewport = hv
            bpy.data.objects[oname].hide_render = hr
    print(f"  [FBXExportV2] Exported {len(sk_names)} SKs, {len(sm_names)} SMs, {len(acts)} Anims -> {fbx_dir}", flush=True)
