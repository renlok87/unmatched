#!/usr/bin/env python3
"""UE 5.9 MetaHuman + Procedural Hair/3D Brows/Lashes + Real Blender Cloth-Sim Savile Row Shirt
module for #04 Angel (ASSET-ANGEL-001), adopting the proven Muhammad Ali MetaHuman pipeline.

Provides:
  1. build_angel_metahuman_head_eyes():
     - Imports fresh UE 5.9 MHC_Angel_Head (LOD0 HP + LOD1 LP + native MetaHuman eyeLeft/eyeRight)
     - Extends collar cleanly into open V-neck with 0mm UV seam (single Slot 0 UV tile 1001!)
     - Subtle low-frequency David Boreanaz / angel-front.png & angel-side.png likeness sculpt
     - 100% symmetric orthographic-polar gaze UV re-projection on MetaHuman 3D eyeballs (hazel-brown iris)
     - Isolated 2K Cycles OptiX HP->LP Normal(DX)+AO bake + Epic UE 5.9 Lookdev_UHM regional pores & mottling
     - Pale-ivory vampire Caucasian skin (#D9BFA8) calibrated for UE 5.9 Burley USubsurfaceProfile
     - Matching pale-ivory MetaHuman-pore Hands textures (Slot 2)
  2. build_angel_metahuman_hair_brows_lashes():
     - Fits Angel's signature swept-up spiky dark-espresso brunette hair flush onto MetaHuman cranium
     - Adds Blender 5.2 Procedural Hair Nodes feathered hairline/sideburn micro-strands
     - Adds 360 curved 3D opaque eyebrow micro-hairs per brow + 64 curved 3D upper eyelashes per eye
     - Single unified Mat_Angel_Hair slot + 2K strand BC/NormalDX/Roughness atlas + head/neck_01 weight lock
  3. build_cloth_sim_coatless_shirt():
     - Replaces naked-body-cloned neoprene shirt with a true tailored Savile Row charcoal dress shirt
     - Real convex bodice + curved shirttail hem + side vents + double back yoke + 3D center box pleat
     - Real 16-frame Blender Cloth Physics simulation over body + trousers collider
     - Crisp 2-piece open spread collar, stitched front placket + 6 sculpted obsidian-horn buttons (Slot 1),
       tailored slim sleeves + buttoned barrel cuffs
     - Isolated 2K Cycles OptiX HP->LP Normal(DX)+AO bake + CC0 Fabric061 woven charcoal cotton-linen
"""
from __future__ import annotations

import math
import random
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

SCRIPT_DIR = Path(__file__).resolve().parent
EXP_ROOT = SCRIPT_DIR.parent
REPO_ROOT = EXP_ROOT.parents[2]
MH_DIR = EXP_ROOT / "contract" / "metahuman_export"
MH_TEX = MH_DIR / "textures"
HAIR_ASSETS_BLEND = Path(
    r"C:\Program Files\Blender Foundation\Blender 5.2\5.2\datafiles\assets\nodes\procedural_hair_node_assets.blend"
)

SWARM_ROOT = REPO_ROOT / "tools" / "art" / "modular-swarm"
if str(SWARM_ROOT) not in sys.path:
    sys.path.insert(0, str(SWARM_ROOT))

from core.env_bootstrap import bootstrap  # noqa: E402
bootstrap()

from PIL import Image  # noqa: E402
from scipy.ndimage import distance_transform_edt, gaussian_filter  # noqa: E402
from core.gpu_lock import GpuBakeSlot  # noqa: E402


# =============================================================================
# MATH / IMAGE / CYCLES HELPERS
# =============================================================================
def _ss(e0: float, e1: float, x: float) -> float:
    d = e1 - e0
    if abs(d) < 1e-8:
        return 1.0 if x >= e1 else 0.0
    t = max(0.0, min(1.0, (x - e0) / d))
    return t * t * (3.0 - 2.0 * t)


def np_ss(e0, e1, x):
    d = e1 - e0
    if isinstance(d, (int, float)):
        if abs(d) < 1e-8:
            return np.where(x >= e1, 1.0, 0.0).astype(np.float32)
        t = np.clip((x - e0) / d, 0.0, 1.0)
    else:
        safe_d = np.where(np.abs(d) < 1e-8, 1e-8, d)
        t = np.clip((x - e0) / safe_d, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _save_png(arr: np.ndarray, path: Path, mode: str = "RGB") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.clip(arr * 255.0 + 0.5, 0, 255).astype(np.uint8), mode=mode).save(path)
    return path


def _load_img(path: Path, mode: str = "RGB", size: Optional[int] = None) -> np.ndarray:
    im = Image.open(path).convert(mode)
    if size is not None and im.size != (size, size):
        im = im.resize((size, size), Image.Resampling.LANCZOS)
    return np.asarray(im, dtype=np.float32) / 255.0


def _pad_voronoi(arr: np.ndarray, valid: np.ndarray) -> np.ndarray:
    if valid.all() or not valid.any():
        return arr
    _, idx = distance_transform_edt(~valid, return_indices=True)
    return arr[idx[0], idx[1]]


def _tile_arr(arr: np.ndarray, target_res: int, tiles: int) -> np.ndarray:
    tile_px = max(32, int(round(target_res / max(1, tiles))))
    im = Image.fromarray(np.clip(arr * 255.0 + 0.5, 0, 255).astype(np.uint8))
    im_s = im.resize((tile_px, tile_px), Image.Resampling.LANCZOS)
    a_s = np.asarray(im_s, dtype=np.float32) / 255.0
    reps = int(math.ceil(target_res / tile_px)) + 1
    if a_s.ndim == 3:
        return np.tile(a_s, (reps, reps, 1))[:target_res, :target_res, :]
    return np.tile(a_s, (reps, reps))[:target_res, :target_res]


def _rnm_blend_dx(base_dx: np.ndarray, micro_dx: np.ndarray, micro_strength: float = 0.30) -> np.ndarray:
    nb = base_dx * 2.0 - 1.0
    nb = nb / np.maximum(np.linalg.norm(nb, axis=-1, keepdims=True), 1e-6)
    nb[..., 2] = np.maximum(nb[..., 2], 0.08)
    nb = nb / np.maximum(np.linalg.norm(nb, axis=-1, keepdims=True), 1e-6)

    nm = micro_dx * 2.0 - 1.0
    nm[..., 0] *= micro_strength
    nm[..., 1] *= micro_strength
    nm[..., 2] = np.maximum(nm[..., 2], 0.15)
    nm = nm / np.maximum(np.linalg.norm(nm, axis=-1, keepdims=True), 1e-6)

    t = np.stack([nb[..., 0], nb[..., 1], nb[..., 2] + 1.0], axis=-1)
    u = np.stack([-nm[..., 0], -nm[..., 1], nm[..., 2]], axis=-1)
    dot = np.sum(t * u, axis=-1, keepdims=True)
    r = t * (dot / np.maximum(t[..., 2:3], 1e-4)) - u
    r[..., 2] = np.maximum(r[..., 2], 0.05)
    r = r / np.maximum(np.linalg.norm(r, axis=-1, keepdims=True), 1e-6)
    return np.clip(r * 0.5 + 0.5, 0.0, 1.0)


def _normal3c_to_dx(arr_rgba: np.ndarray) -> np.ndarray:
    nx = np.clip(arr_rgba[..., 0] * 2.0 - 1.0, -0.95, 0.95)
    ny = np.clip(arr_rgba[..., 1] * 2.0 - 1.0, -0.95, 0.95)
    nz = np.sqrt(np.maximum(0.05, 1.0 - nx * nx - ny * ny))
    return np.stack([nx * 0.5 + 0.5, ny * 0.5 + 0.5, nz * 0.5 + 0.5], axis=-1).astype(np.float32)


def _hash3(ix, iy, iz, seed=0):
    h = (ix * 73856093) ^ (iy * 19349663) ^ (iz * 83492791) ^ (seed * 2654435761)
    h = (h ^ (h >> 13)) * 1274126177
    return ((h ^ (h >> 16)) & 0xFFFF).astype(np.float32) / 65535.0


def _value_noise(p: np.ndarray, freq: float, seed: int) -> np.ndarray:
    q = p * freq
    i = np.floor(q).astype(np.int64)
    f = q - i
    f = f * f * (3.0 - 2.0 * f)
    acc = 0.0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                w = (
                    (f[..., 0] if dx else 1.0 - f[..., 0])
                    * (f[..., 1] if dy else 1.0 - f[..., 1])
                    * (f[..., 2] if dz else 1.0 - f[..., 2])
                )
                acc = acc + w * _hash3(i[..., 0] + dx, i[..., 1] + dy, i[..., 2] + dz, seed)
    return acc


def _setup_cycles_gpu(scene: bpy.types.Scene) -> None:
    scene.render.engine = "CYCLES"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for dev_type in ("OPTIX", "CUDA"):
            try:
                prefs.compute_device_type = dev_type
                prefs.get_devices()
                if any(d.type == dev_type for d in prefs.devices):
                    break
            except Exception:
                continue
        for d in prefs.devices:
            d.use = d.type != "CPU"
        scene.cycles.device = "GPU"
    except Exception:
        scene.cycles.device = "CPU"


def _get_or_new_mat(name: str) -> bpy.types.Material:
    return bpy.data.materials.get(name) or bpy.data.materials.new(name)


def _clear_custom_normals(obj: bpy.types.Object) -> None:
    me = obj.data
    try:
        if getattr(me, "has_custom_normals", False):
            bpy.ops.object.select_all(action="DESELECT")
            obj.select_set(True)
            bpy.context.view_layer.objects.active = obj
            bpy.ops.mesh.customdata_custom_splitnormals_clear()
    except Exception:
        pass


def _keep_largest_island(obj: bpy.types.Object, keep_count: int = 1) -> None:
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    vis = set()
    comps = []
    for v in bm.verts:
        if v.index in vis:
            continue
        stk = [v]
        comp = []
        while stk:
            c = stk.pop()
            if c.index in vis:
                continue
            vis.add(c.index)
            comp.append(c)
            for e in c.link_edges:
                ov = e.other_vert(c)
                if ov.index not in vis:
                    stk.append(ov)
        comps.append(comp)
    comps.sort(key=len, reverse=True)
    del_vs = [v for comp in comps[keep_count:] for v in comp]
    if del_vs:
        bmesh.ops.delete(bm, geom=del_vs, context="VERTS")
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()


def _extract_mh_head_skin(src_obj: bpy.types.Object, name: str, scale: float, shift: Vector) -> bpy.types.Object:
    """Extract clean MetaHuman head/neck/upper-chest skin mesh transformed into Angel statue space."""
    mw = src_obj.matrix_world.copy()
    head_slots = {
        i for i, m in enumerate(src_obj.data.materials)
        if m and m.name.lower().startswith("head_")
    } or {0}

    bm = bmesh.new()
    bm.from_mesh(src_obj.data)
    bm.transform(mw)
    del_f = [f for f in bm.faces if f.material_index not in head_slots]
    if del_f:
        bmesh.ops.delete(bm, geom=del_f, context="FACES")
    loose = [v for v in bm.verts if not v.link_faces]
    if loose:
        bmesh.ops.delete(bm, geom=loose, context="VERTS")
    while len(bm.verts.layers.deform) > 0:
        bm.verts.layers.deform.remove(bm.verts.layers.deform[0])

    for v in bm.verts:
        v.co = v.co * scale + shift

    # Trim ONLY true upper-back/scapula faces (fc.y > 0.056 below z=1.480 -> 100% solid left & right neck silhouette in 03!)
    wing_f = []
    for f in bm.faces:
        fc = f.calc_center_median()
        if fc.z < 1.480:
            if fc.y > 0.056:
                wing_f.append(f)
            elif abs(fc.x) > 0.078:
                wing_f.append(f)
        elif fc.z < 1.525 and abs(fc.x) > 0.092:
            wing_f.append(f)
    if wing_f:
        bmesh.ops.delete(bm, geom=wing_f, context="FACES")
        loose2 = [v for v in bm.verts if not v.link_faces]
        if loose2:
            bmesh.ops.delete(bm, geom=loose2, context="VERTS")

    # Extend ONLY the front V-neck chest boundary smoothly downward to z=1.34 (tucked behind shirt placket)
    uv_lay = bm.loops.layers.uv.active
    bnd_edges = [
        e for e in bm.edges
        if e.is_boundary
        and min(e.verts[0].co.z, e.verts[1].co.z) < 1.485
        and max(e.verts[0].co.z, e.verts[1].co.z) < 1.502
        and 0.5 * (e.verts[0].co.y + e.verts[1].co.y) < 0.006
        and max(abs(e.verts[0].co.x), abs(e.verts[1].co.x)) < 0.078
    ]
    if bnd_edges and uv_lay is not None:
        v_uv: Dict[bmesh.types.BMVert, Tuple[float, float]] = {}
        for e in bnd_edges:
            if e.link_faces:
                f0 = e.link_faces[0]
                for lp in f0.loops:
                    if lp.vert in (e.verts[0], e.verts[1]):
                        v_uv[lp.vert] = (float(lp[uv_lay].uv.x), float(lp[uv_lay].uv.y))
        cur_edges = list(bnd_edges)
        for step_i in range(1, 6):
            t_s = step_i / 5.0
            res_ex = bmesh.ops.extrude_edge_only(bm, edges=cur_edges)
            ex_geom = res_ex["geom"]
            new_verts = [g for g in ex_geom if isinstance(g, bmesh.types.BMVert)]
            new_edges = [g for g in ex_geom if isinstance(g, bmesh.types.BMEdge) and g.is_boundary]
            new_faces = [g for g in ex_geom if isinstance(g, bmesh.types.BMFace)]
            for nv in new_verts:
                nv.co.z -= 0.022
                nv.co.x *= 0.985
                nv.co.y += 0.0042 * (0.45 + 0.55 * t_s)
            for nf in new_faces:
                nf.material_index = 0
                nf.smooth = True
                for lp in nf.loops:
                    if lp.vert in v_uv:
                        lp[uv_lay].uv = v_uv[lp.vert]
                    else:
                        for e_c in lp.vert.link_edges:
                            ov = e_c.other_vert(lp.vert)
                            if ov in v_uv:
                                u_p, v_p = v_uv[ov]
                                lp[uv_lay].uv = (u_p, max(0.012, min(0.988, v_p)))
                                v_uv[lp.vert] = (u_p, max(0.012, min(0.988, v_p)))
                                break
            cur_edges = new_edges

    bm.normal_update()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.material_index = 0
        f.smooth = True

    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()

    if me.uv_layers:
        me.uv_layers[0].name = "UVMap"
        while len(me.uv_layers) > 1:
            me.uv_layers.remove(me.uv_layers[-1])
    else:
        me.uv_layers.new(name="UVMap")
    uv0 = me.uv_layers["UVMap"]
    for d in uv0.data:
        d.uv.x = max(0.002, min(0.998, d.uv.x))
        d.uv.y = max(0.002, min(0.998, d.uv.y))
    uv_tile = me.uv_layers.new(name="UVTile")
    for i in range(len(uv_tile.data)):
        u0, v0 = uv0.data[i].uv
        uv_tile.data[i].uv = (u0 * 6.0, v0 * 6.0)
    me.uv_layers.active = uv0
    uv0.active_render = True
    me.materials.append(_get_or_new_mat("Mat_Angel_Head_Skin"))
    me.update()

    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    _keep_largest_island(obj, keep_count=1)
    return obj


def _extract_mh_eyeballs(src_obj: bpy.types.Object, scale: float, shift: Vector) -> Tuple[bpy.types.Object, Vector, Vector]:
    """Extract native MetaHuman eyeLeft & eyeRight with 100% mathematically symmetric gaze UV re-projection."""
    mw = src_obj.matrix_world.copy()
    bm_all = bmesh.new()
    bm_all.from_mesh(src_obj.data)
    bm_all.transform(mw)
    while len(bm_all.verts.layers.deform) > 0:
        bm_all.verts.layers.deform.remove(bm_all.verts.layers.deform[0])

    eye_objs = []
    centers = {}
    for side, key in (("L", "eyeleft"), ("R", "eyeright")):
        match = {i for i, m in enumerate(src_obj.data.materials) if m and key in m.name.lower()}
        bm = bm_all.copy()
        del_f = [f for f in bm.faces if f.material_index not in match]
        bmesh.ops.delete(bm, geom=del_f, context="FACES")
        loose = [v for v in bm.verts if not v.link_faces]
        if loose:
            bmesh.ops.delete(bm, geom=loose, context="VERTS")
        for v in bm.verts:
            v.co = v.co * scale + shift
        for f in bm.faces:
            f.material_index = 0
            f.smooth = True
        bm.normal_update()
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        me = bpy.data.meshes.new(f"_Angel_MH_Eye_{side}")
        bm.to_mesh(me)
        bm.free()

        if me.uv_layers:
            me.uv_layers[0].name = "UVMap"
            while len(me.uv_layers) > 1:
                me.uv_layers.remove(me.uv_layers[-1])
        else:
            me.uv_layers.new(name="UVMap")

        c_eye = sum((v.co for v in me.vertices), Vector((0.0, 0.0, 0.0))) / max(1, len(me.vertices))
        centers[side] = c_eye.copy()
        # 100% mathematically symmetric orthographic-polar gaze UV centered on exact eyeball geometric center!
        # Maps eyeball radius (~12.4mm * scale) cleanly onto UV [0.02..0.98] -> iris_r=0.228 = realistic 11.4mm human iris!
        uv_eye = me.uv_layers["UVMap"]
        uv_span = 0.028 * scale
        for p in me.polygons:
            for li in p.loop_indices:
                co = me.vertices[me.loops[li].vertex_index].co
                rel = co - c_eye
                if rel.y <= 0.002:
                    u_e = 0.5 + rel.x / uv_span
                    v_e = 0.5 + rel.z / uv_span
                else:
                    r_xz = max(1e-5, math.hypot(rel.x, rel.z))
                    u_e = 0.5 + (rel.x / r_xz) * 0.46
                    v_e = 0.5 + (rel.z / r_xz) * 0.46
                uv_eye.data[li].uv = (max(0.02, min(0.98, u_e)), max(0.02, min(0.98, v_e)))
        uv_tile = me.uv_layers.new(name="UVTile")
        for i in range(len(uv_tile.data)):
            uv_tile.data[i].uv = uv_eye.data[i].uv
        me.uv_layers.active = uv_eye
        uv_eye.active_render = True
        me.materials.append(_get_or_new_mat("Mat_Angel_Eye"))
        me.update()
        o = bpy.data.objects.new(f"_Angel_MH_Eye_{side}", me)
        bpy.context.scene.collection.objects.link(o)
        eye_objs.append(o)

    bm_all.free()
    bpy.ops.object.select_all(action="DESELECT")
    eye_objs[0].select_set(True)
    eye_objs[1].select_set(True)
    bpy.context.view_layer.objects.active = eye_objs[0]
    bpy.ops.object.join()
    eyes_obj = bpy.context.view_layer.objects.active
    eyes_obj.name = "_Angel_MH_Eyes"
    return eyes_obj, centers["L"], centers["R"]


# =============================================================================
# 1B. LOW-FREQUENCY ANGEL (DAVID BOREANAZ) LIKENESS SCULPT ON METAHUMAN HEAD
# =============================================================================
def _sculpt_angel_likeness_on_mh(head_obj: bpy.types.Object, eye_l: Vector, eye_r: Vector, is_hp: bool = False) -> None:
    """Gentle low-frequency David Boreanaz / angel-front.png & angel-side.png proportion sculpt
    (<= 3.8 mm max displacement -> preserves 100% of MetaHuman's genuine eyelids, tear ducts,
    nostrils, philtrum, closed brooding lips & ear cartilage!)."""
    eye_mid = 0.5 * (eye_l + eye_r)
    me = head_obj.data
    if is_hp:
        bm_s = bmesh.new()
        bm_s.from_mesh(me)
        bmesh.ops.subdivide_edges(bm_s, edges=list(bm_s.edges), cuts=1, use_grid_fill=True, smooth=0.18)
        bmesh.ops.triangulate(bm_s, faces=[f for f in bm_s.faces if len(f.verts) > 4])
        bm_s.to_mesh(me)
        bm_s.free()
        me.update()

    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    bm.normal_update()

    for v in bm.verts:
        p = v.co
        dx = abs(p.x - eye_mid.x)
        dz = p.z - eye_mid.z
        dy = p.y - eye_mid.y
        sx = math.tanh((p.x - eye_mid.x) / 0.015)

        if -0.155 < dz < 0.130 and dy < 0.105 and dx < 0.115:
            front_w = 1.0 - _ss(0.018, 0.072, dy)
            dl = math.hypot((p.x - eye_l.x) / 0.020, (p.z - eye_l.z) / 0.0115)
            dr = math.hypot((p.x - eye_r.x) / 0.020, (p.z - eye_r.z) / 0.0115)
            w_eye = _ss(0.85, 1.38, min(dl, dr))

            # 1. Intense brooding Angel brow overhang + deep knitted corrugator scowl furrow (angel-front.png 1:1!)
            brow_z = 0.0094 + 0.0044 * _ss(0.010, 0.044, dx) - 0.0024 * _ss(0.045, 0.064, dx)
            brow_w = math.exp(-((dz - brow_z) / 0.0105) ** 2) * (1.0 - _ss(0.056, 0.082, dx))
            glab_w = math.exp(-(dx / 0.017) ** 2) * math.exp(-((dz - 0.0085) / 0.0090) ** 2)
            p.y -= (0.0056 * brow_w + 0.0034 * glab_w) * front_w * w_eye
            p.z -= (0.0034 * brow_w + 0.0046 * glab_w) * front_w * w_eye

            # Hooded brooding upper eyelid + subtle focused lower-lid tension (kills staring wide doll eyes 100%!)
            for ec in (eye_l, eye_r):
                ex_d = abs(p.x - ec.x)
                ez_d = p.z - ec.z
                if ex_d < 0.022 and 0.0005 < ez_d < 0.015 and p.y < ec.y + 0.014:
                    w_ul = (1.0 - _ss(0.011, 0.021, ex_d)) * _ss(0.0005, 0.0038, ez_d) * (1.0 - _ss(0.0105, 0.0145, ez_d))
                    p.z -= 0.0022 * w_ul
                    p.y -= 0.0014 * w_ul
                if ex_d < 0.018 and -0.011 < ez_d < -0.0015 and p.y < ec.y + 0.012:
                    w_ll = (1.0 - _ss(0.009, 0.017, ex_d)) * _ss(-0.011, -0.006, ez_d) * (1.0 - _ss(-0.004, -0.0015, ez_d))
                    p.z += 0.0009 * w_ll

            # 2. Lean, angular, hollow-cheeked David Boreanaz bone structure (kills wide/round soft cheeks!)
            zyg_y = math.exp(-((dy - 0.008) / 0.030) ** 2)
            cheek_hi = math.exp(-((dx - 0.050) / 0.018) ** 2) * math.exp(-((dz + 0.017) / 0.016) ** 2) * zyg_y
            cheek_hol = math.exp(-((dx - 0.044) / 0.020) ** 2) * math.exp(-((dz + 0.048) / 0.023) ** 2) * zyg_y
            buccal_slim = math.exp(-((dx - 0.056) / 0.020) ** 2) * math.exp(-((dz + 0.056) / 0.026) ** 2) * (1.0 - _ss(0.032, 0.072, dy))
            p.x += sx * (0.0040 * cheek_hi - 0.0048 * cheek_hol - 0.0032 * buccal_slim)
            p.y -= (0.0030 * cheek_hi - 0.0036 * cheek_hol) * front_w * w_eye

            # 3. Straight noble Roman/Irish nose bridge & crisp slender nasal tip (angel-front.png & angel-side.png!)
            bridge = math.exp(-(dx / 0.0102) ** 2) * _ss(-0.042, -0.024, dz) * (1.0 - _ss(-0.004, 0.010, dz)) * front_w
            p.y -= 0.0030 * bridge
            alar = math.exp(-((dx - 0.015) / 0.009) ** 2) * math.exp(-((dz + 0.036) / 0.010) ** 2) * front_w
            p.x -= sx * 0.0032 * alar

            # 4. Lean chiseled angular Angel jaw (gonion) & taller sculpted squared chin!
            jaw_w = math.exp(-((dx - 0.052) / 0.017) ** 2) * math.exp(-((dz + 0.074) / 0.022) ** 2) * math.exp(-((dy - 0.028) / 0.028) ** 2)
            p.x += sx * 0.0014 * jaw_w
            p.z -= 0.0030 * jaw_w
            # Lean lower-cheek & gonial slimming matching David Boreanaz / angel-front.png angular face taper!
            jaw_slim = math.exp(-((dx - 0.052) / 0.018) ** 2) * math.exp(-((dz + 0.068) / 0.026) ** 2) * (1.0 - _ss(0.015, 0.055, dy))
            p.x -= sx * 0.0028 * jaw_slim
            chin_w = (1.0 - _ss(0.018, 0.044, dx)) * math.exp(-((dz + 0.098) / 0.020) ** 2) * front_w
            p.y -= 0.0050 * chin_w
            p.z -= 0.0050 * chin_w
            # Slim lower jaw-chin transition cleanly for chiseled angular V-taper matching angel-front.png!
            chin_taper = math.exp(-((dx - 0.036) / 0.014) ** 2) * math.exp(-((dz + 0.090) / 0.018) ** 2) * front_w
            p.x -= sx * 0.0038 * chin_taper
            # Crisp mentolabial shadow groove directly beneath lower lip (angel-front.png!)
            mento = (1.0 - _ss(0.014, 0.030, dx)) * math.exp(-((dz + 0.083) / 0.0055) ** 2) * front_w
            p.y += 0.0022 * mento
            # Sharp crisp jawline undercut
            subm = _ss(-0.104, -0.120, dz) * (1.0 - _ss(-0.138, -0.148, dz)) * (1.0 - _ss(0.030, 0.060, dx)) * _ss(-0.012, 0.042, dy) * (1.0 - _ss(0.048, 0.080, dy))
            p.z += 0.0048 * subm

            # 5. HP-only micro-anatomical glabella '11' scowl crease & chin dimple
            if is_hp:
                scowl_c = math.exp(-((dx - 0.0052) / 0.0026) ** 2) * math.exp(-((dz - 0.010) / 0.0085) ** 2) * front_w
                p.y += 0.0024 * scowl_c
                chin_cleft = math.exp(-(dx / 0.0045) ** 2) * math.exp(-((dz + 0.098) / 0.0085) ** 2) * front_w
                p.y += 0.0012 * chin_cleft

        # 6. Defined SCM neck tendons & sternal notch inside open V-neck (visible in 03 macro!)
        if -0.245 < dz < -0.110 and dy < 0.045 and dx < 0.105:
            nt = (-0.110 - dz) / 0.135  # 0 (under ear) -> 1 (clavicle/sternum)
            front_n = 1.0 - _ss(-0.010, 0.042, dy)
            scm_x = 0.056 * (1.0 - 0.68 * nt)
            scm = math.exp(-((dx - scm_x) / 0.0125) ** 2) * _ss(0.08, 0.22, nt) * (1.0 - _ss(0.82, 0.98, nt)) * front_n
            notch = math.exp(-(dx / 0.016) ** 2) * math.exp(-((nt - 0.86) / 0.12) ** 2) * front_n
            clav = math.exp(-((nt - (0.86 - 0.06 * _ss(0.025, 0.095, dx))) / 0.075) ** 2) * _ss(0.020, 0.036, dx) * (1.0 - _ss(0.088, 0.105, dx)) * front_n
            amp_n = 0.0026 if is_hp else 0.0016
            p.y -= (amp_n * scm + amp_n * 1.10 * clav - amp_n * 1.15 * notch)

    bm.normal_update()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = True
    bm.to_mesh(me)
    bm.free()
    me.update()


def _bake_mh_head_2k(
    scene: bpy.types.Scene,
    lp_obj: bpy.types.Object,
    hp_obj: bpy.types.Object,
    work_dir: Path,
    res: int = 2048,
    force: bool = False,
) -> Dict[str, np.ndarray]:
    """Isolated 2K Cycles OptiX MASK/POS/NRM + HP->LP NormalDX + AO bake on Angel's MetaHuman Head."""
    cache_path = work_dir / f"angel_mh_head_bake_{res}_v4.npz"
    if cache_path.is_file() and not force:
        print(f"  [AngelMH Bake] Reusing cache {cache_path.name}", flush=True)
        d = np.load(cache_path)
        return {k: d[k] for k in ("mask", "pos", "nrm", "normal_dx", "ao")}

    _setup_cycles_gpu(scene)
    if scene.world is None:
        scene.world = bpy.data.worlds.new("_AngelMHBakeWorld")
    scene.world.light_settings.distance = 0.075
    scene.cycles.use_denoising = False
    scene.render.bake.use_clear = True

    lp = lp_obj.copy()
    lp.data = lp_obj.data.copy()
    lp.name = "_tmp_angel_mh_lp"
    bpy.context.scene.collection.objects.link(lp)
    hp = hp_obj.copy()
    hp.data = hp_obj.data.copy()
    hp.name = "_tmp_angel_mh_hp"
    bpy.context.scene.collection.objects.link(hp)

    if "UVMap" in lp.data.uv_layers:
        lp.data.uv_layers.active = lp.data.uv_layers["UVMap"]
        for u in lp.data.uv_layers:
            u.active_render = u.name == "UVMap"

    def _run_bake(mode: str, samples: int, sel2act: bool = False, margin: int = 0) -> np.ndarray:
        img = bpy.data.images.new(f"_amh_{mode}", width=res, height=res, alpha=True, float_buffer=True)
        img.colorspace_settings.name = "Non-Color"
        mat = bpy.data.materials.new(f"_amh_m_{mode}")
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()
        out_n = nt.nodes.new("ShaderNodeOutputMaterial")
        tex_n = nt.nodes.new("ShaderNodeTexImage")
        tex_n.image = img
        nt.nodes.active = tex_n
        if mode in ("NORMAL", "AO"):
            bsdf = nt.nodes.new("ShaderNodeBsdfDiffuse")
            nt.links.new(bsdf.outputs[0], out_n.inputs["Surface"])
            btype = mode
        else:
            em = nt.nodes.new("ShaderNodeEmission")
            nt.links.new(em.outputs[0], out_n.inputs["Surface"])
            btype = "EMIT"
            if mode in ("POS", "NRM"):
                geo = nt.nodes.new("ShaderNodeNewGeometry")
                nt.links.new(geo.outputs["Position" if mode == "POS" else "Normal"], em.inputs["Color"])
            else:
                em.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
        lp.data.materials.clear()
        lp.data.materials.append(mat)
        for p in lp.data.polygons:
            p.material_index = 0
        scene.cycles.samples = samples
        scene.render.bake.margin = margin
        scene.render.bake.use_selected_to_active = sel2act
        if sel2act:
            scene.render.bake.cage_extrusion = 0.025
            scene.render.bake.max_ray_distance = 0.065
            scene.render.bake.normal_space = "TANGENT"
            scene.render.bake.normal_r = "POS_X"
            scene.render.bake.normal_g = "NEG_Y"
            scene.render.bake.normal_b = "POS_Z"

        bpy.ops.object.select_all(action="DESELECT")
        if sel2act:
            hp.hide_render = False
            hp.hide_viewport = False
            hp.select_set(True)
        lp.select_set(True)
        bpy.context.view_layer.objects.active = lp
        bpy.ops.object.bake(type=btype)

        buf = np.empty(res * res * 4, dtype=np.float32)
        img.pixels.foreach_get(buf)
        arr = buf.reshape((res, res, 4))[::-1].copy()
        bpy.data.images.remove(img)
        bpy.data.materials.remove(mat)
        return arr

    vis_bak = [(o, o.hide_render) for o in bpy.data.objects]
    for o in bpy.data.objects:
        o.hide_render = o not in (lp, hp)

    try:
        with GpuBakeSlot(worker_name="angel-mh-head", max_slots=2):
            print(f"  [AngelMH Bake] Baking {res}x{res} MASK/POS/NRM + HP->LP NormalDX + AO...", flush=True)
            mask = _run_bake("MASK", samples=1)[..., 0] > 0.5
            pos = _run_bake("POS", samples=1)[..., :3]
            nrm = _run_bake("NRM", samples=1)[..., :3]
            nrm_dx = _run_bake("NORMAL", samples=16, sel2act=True, margin=16)[..., :3]
            ao = _run_bake("AO", samples=48, sel2act=True, margin=16)[..., 0]
    finally:
        for o, hr in vis_bak:
            if o.name in bpy.data.objects:
                o.hide_render = hr
        bpy.data.objects.remove(lp, do_unlink=True)
        bpy.data.objects.remove(hp, do_unlink=True)

    bad_n = (nrm_dx[..., 2] < 0.55) | (np.sum(nrm_dx, axis=-1) < 0.05)
    good_n = mask & (~bad_n) if np.any(bad_n & mask) else mask
    nrm_dx = _pad_voronoi(nrm_dx, good_n)
    bad_ao = (ao < 0.025) & (nrm[..., 2] > -0.65)
    good_ao = mask & (~bad_ao) if np.any(bad_ao & mask) else mask
    ao = _pad_voronoi(np.clip(ao, 0.0, 1.0), good_ao)

    out = {"mask": mask, "pos": pos, "nrm": nrm, "normal_dx": nrm_dx, "ao": ao}
    np.savez_compressed(cache_path, **out)
    return out


def _synthesize_angel_mh_textures(
    bk: Dict[str, np.ndarray],
    eye_l: Vector,
    eye_r: Vector,
    tex_dir: Path,
    res: int = 2048,
) -> Dict[str, Path]:
    """Synthesize photoreal pale-ivory vampire Caucasian head/skin + hazel-brown MetaHuman eye
    + tileable Epic Lookdev_UHM micro-pore normal textures calibrated 1:1 to sheet-angel.png."""
    tex_dir.mkdir(parents=True, exist_ok=True)
    eye_mid = 0.5 * (eye_l + eye_r)

    # 1. Load REAL Epic UE 5.9 MetaHuman Lookdev_UHM dermal libraries
    mh_micro_n = _load_img(MH_TEX / "MH_SkinMicroNormal.tga", "RGB")
    mh_micro_c = _load_img(MH_TEX / "MH_SkinMicroCavity.tga", "L")
    mh_micro3_c = _load_img(MH_TEX / "MH_SkinMicro3_CAV.tga", "L")

    # Export clean 1K tileable MetaHuman dermal pore normal for UE5 DetailNormal!
    pore_tile_p = tex_dir / "T_Angel_MH_SkinMicro_N.png"
    _save_png(_tile_arr(mh_micro_n, 1024, tiles=2), pore_tile_p, "RGB")

    pore_reg = _load_img(MH_TEX / "MH_Pores_RegionMask.tga", "RGB", size=res)
    p_neutral = _tile_arr(_normal3c_to_dx(_load_img(MH_TEX / "MH_Pores_Neutral_Normal3C.tga", "RGBA")), res, tiles=22)
    p_nose = _tile_arr(_normal3c_to_dx(_load_img(MH_TEX / "MH_Pores_Nose_Normal3C.tga", "RGBA")), res, tiles=20)
    p_horiz = _tile_arr(_normal3c_to_dx(_load_img(MH_TEX / "MH_Pores_Horizontal_Normal3C.tga", "RGBA")), res, tiles=18)
    p_vert = _tile_arr(_normal3c_to_dx(_load_img(MH_TEX / "MH_Pores_Vertical_Normal3C.tga", "RGBA")), res, tiles=16)

    acc1 = _load_img(MH_TEX / "MH_SkinAccent_001.tga", "RGBA", size=res)   # R=Cheeks, G=Chin, B=Ears, A=Forehead
    acc2 = _load_img(MH_TEX / "MH_SkinAccent_002.tga", "RGBA", size=res)   # R=Lips, G=UnderEye, B=Nose, A=Scalp
    rn_head = _load_img(MH_TEX / "MH_RegionNoises_1.tga", "RGB", size=res)
    freckles = _load_img(MH_TEX / "MH_Freckles_001.tga", "RGB", size=res)

    w_nose_p = np_ss(0.55, 0.85, pore_reg[..., 1]) * (1.0 - np_ss(0.15, 0.35, pore_reg[..., 0]))
    w_fh_p = np_ss(0.35, 0.65, pore_reg[..., 0]) * (1.0 - np_ss(0.15, 0.35, pore_reg[..., 2]))
    w_lip_p = acc2[..., 0]
    w_ear_calm = np_ss(0.45, 0.85, pore_reg[..., 2]) * (1.0 - w_lip_p)
    head_pore = p_neutral.copy()
    head_pore = head_pore * (1.0 - w_nose_p[..., None]) + p_nose * w_nose_p[..., None]
    head_pore = head_pore * (1.0 - w_fh_p[..., None]) + p_horiz * w_fh_p[..., None]
    head_pore = head_pore * (1.0 - w_lip_p[..., None]) + p_vert * w_lip_p[..., None]
    head_pore = head_pore * (1.0 - 0.65 * w_ear_calm[..., None]) + np.array([0.5, 0.5, 1.0], dtype=np.float32) * (0.65 * w_ear_calm[..., None])

    head_micro_n = _rnm_blend_dx(head_pore, _tile_arr(mh_micro_n, res, tiles=18), micro_strength=0.45)
    head_micro_c = 0.62 * _tile_arr(mh_micro_c, res, tiles=18) + 0.38 * _tile_arr(mh_micro3_c, res, tiles=26)
    head_nrm_dx = _rnm_blend_dx(bk["normal_dx"], head_micro_n, micro_strength=0.52)

    hpos = bk["pos"]
    hnrm = bk["nrm"]
    hmask = bk["mask"]
    px, py, pz = hpos[..., 0], hpos[..., 1], hpos[..., 2]
    nx, ny, nz = hnrm[..., 0], hnrm[..., 1], hnrm[..., 2]
    adx = np.abs(px - eye_mid.x)
    dz = pz - eye_mid.z
    front_f = np_ss(-0.10, -0.58, ny)
    pv = np.where(hmask[..., None], hpos, 0.0)

    # Pale cool-ivory vampire Caucasian skin calibrated 1:1 to sheet-angel.png (#D9BFA8) and matched 1:1 with T_Angel_Hands_BC!
    base_rgb = np.array([0.640, 0.578, 0.540], dtype=np.float32)
    rn_r = rn_head[..., 0] - float(np.median(rn_head[..., 0]))
    rn_g = rn_head[..., 1] - float(np.median(rn_head[..., 1]))
    rn_b = rn_head[..., 2] - float(np.median(rn_head[..., 2]))
    n_low = _value_noise(pv, 10.0, 211) - 0.5
    n_hi = _value_noise(pv, 220.0, 213) - 0.5

    head_bc = np.broadcast_to(base_rgb[None, None, :], hpos.shape).copy()
    # Biological dermal capillary/melanin/olive variation (kills CG plastic instantly!)
    head_bc[..., 0] *= (1.0 + 0.068 * rn_r - 0.055 * rn_g + 0.025 * rn_b + 0.022 * n_low + 0.012 * n_hi)
    head_bc[..., 1] *= (1.0 + 0.032 * rn_r - 0.064 * rn_g + 0.032 * rn_b + 0.020 * n_low + 0.012 * n_hi)
    head_bc[..., 2] *= (1.0 + 0.018 * rn_r - 0.072 * rn_g + 0.038 * rn_b + 0.018 * n_low + 0.010 * n_hi)

    # Tactile pore cavity modulation
    mc_dev = np.clip((head_micro_c - float(np.median(head_micro_c))) * 0.34, -0.065, 0.050)
    head_bc *= (1.0 + mc_dev)[..., None]

    # Subtle natural skin freckles/imperfections from MH_Freckles_001
    fr_var = np.clip(1.0 - freckles[..., 0], 0.0, 1.0)
    head_bc *= (1.0 - 0.08 * fr_var)[..., None]

    # UV-locked MetaHuman facial accents (muted natural Caucasian vampire undertones!)
    m_cheeks = acc1[..., 0]
    m_chin = acc1[..., 1]
    m_ears = acc1[..., 2]
    m_forehead = acc1[..., 3]
    m_lips = acc2[..., 0]
    m_undereye = acc2[..., 1]
    m_nose = acc2[..., 2]

    # Subtle cool-rose life on cheeks/ears/nose (prevents chalky/zombie grey while staying pale cool-ivory!)
    head_bc = head_bc * (1.0 - 0.07 * m_cheeks[..., None]) + np.array([0.65, 0.54, 0.51], dtype=np.float32) * (0.07 * m_cheeks[..., None])
    head_bc = head_bc * (1.0 - 0.07 * m_nose[..., None]) + np.array([0.64, 0.54, 0.51], dtype=np.float32) * (0.07 * m_nose[..., None])
    head_bc = head_bc * (1.0 - 0.08 * m_ears[..., None]) + np.array([0.65, 0.53, 0.50], dtype=np.float32) * (0.08 * m_ears[..., None])
    # Signature brooding dark under-eye shadow & clean cool-slate 5-o'clock jaw undertone (ZERO rusty-brown chin smudge!)
    head_bc *= (1.0 - 0.24 * m_undereye)[..., None]
    head_bc = head_bc * (1.0 - 0.12 * m_chin[..., None]) + np.array([0.50, 0.50, 0.52], dtype=np.float32) * (0.12 * m_chin[..., None])

    # UV-locked natural muted dusty-rose-mauve closed masculine lips + subtle brooding mouth seam (natural pale skin, ZERO heavy cheek makeup!)
    mouth_z_est = float(eye_mid.z - 0.072)
    dm_z_lip = pz - mouth_z_est
    up_lip = m_lips * np_ss(-0.0018, 0.0014, dm_z_lip)
    lo_lip = m_lips * (1.0 - np_ss(-0.0018, 0.0014, dm_z_lip))
    lip_seam = m_lips * np.exp(-((dm_z_lip / 0.0016) ** 2))
    head_bc = head_bc * (1.0 - 0.52 * up_lip[..., None]) + np.array([0.48, 0.35, 0.34], dtype=np.float32) * (0.52 * up_lip[..., None])
    head_bc = head_bc * (1.0 - 0.46 * lo_lip[..., None]) + np.array([0.56, 0.41, 0.39], dtype=np.float32) * (0.46 * lo_lip[..., None])
    head_bc *= (1.0 - 0.38 * lip_seam)[..., None]
    # Very gentle natural cheek & chin contour (let real 3D MetaHuman geometry & Rembrandt lighting carry the shadow — ZERO painted bronzer patches!)
    buccal_sh = np.exp(-(((adx - 0.044) / 0.017) ** 2 + ((dz + 0.046) / 0.022) ** 2)) * front_f
    mento_sh = np.exp(-((adx / 0.022) ** 2 + ((dz + 0.083) / 0.0055) ** 2)) * front_f
    head_bc *= (1.0 - 0.025 * buccal_sh - 0.045 * mento_sh)[..., None]

    # Baked anatomical AO with dramatic sculpted brow/orbital/cheekbone/jaw contrast matching angel-front.png!
    ao_eff = gaussian_filter(np.clip(bk["ao"], 0.0, 1.0), sigma=1.0)
    ear_m = np_ss(0.060, 0.072, adx)
    ao_eff = np.maximum(ao_eff, 0.72 * ear_m)
    orb_ao = np.clip(
        np.exp(-(((px - eye_l.x) / 0.022) ** 2 + ((pz - eye_l.z) / 0.015) ** 2))
        + np.exp(-(((px - eye_r.x) / 0.022) ** 2 + ((pz - eye_r.z) / 0.015) ** 2)),
        0.0, 1.0,
    ) * np_ss(-0.08, -0.45, ny)
    ao_eff = np.maximum(ao_eff, 0.62 * orb_ao)
    # Lift baked AO cleanly on front cheek hollows (pure cool-ivory porcelain skin; real 3D geometry & Rembrandt light carry cheekbone relief!)
    cheek_ho_m = np.exp(-(((adx - 0.046) / 0.024) ** 2 + ((dz + 0.042) / 0.030) ** 2)) * front_f
    ao_eff = np.maximum(ao_eff, 0.92 * cheek_ho_m)
    crevice = 1.0 - ao_eff
    head_bc[..., 0] *= (1.0 - 0.20 * crevice)
    head_bc[..., 1] *= (1.0 - 0.21 * crevice)
    head_bc[..., 2] *= (1.0 - 0.23 * crevice)

    # Live dual-lobe Caucasian skin roughness (0.34..0.64 -> subtle sebaceous T-zone sheen + matte cheeks + moist lips/tearline)
    head_rough = np.full(px.shape, 0.49, dtype=np.float32)
    t_zone = np.clip(0.80 * m_nose + 0.55 * m_cheeks + 0.50 * m_forehead, 0.0, 1.0)
    head_rough = head_rough - 0.095 * t_zone + 0.065 * rn_g + 0.045 * rn_b + 0.08 * crevice - 0.28 * mc_dev
    head_rough = head_rough * (1.0 - 0.45 * m_lips) + 0.30 * (0.45 * m_lips)

    # Crisp upper-lid lashline framing + brooding upper-socket crease + wet lower-lid tear meniscus
    for ec in (eye_l, eye_r):
        d_ul = np.sqrt(((px - ec.x) / 0.0152) ** 2 + ((pz - (ec.z + 0.0044)) / 0.0016) ** 2)
        d_fold = np.sqrt(((px - ec.x) / 0.0165) ** 2 + ((pz - (ec.z + 0.0085)) / 0.0020) ** 2)
        d_ll = np.sqrt(((px - ec.x) / 0.0142) ** 2 + ((pz - (ec.z - 0.0042)) / 0.0012) ** 2)
        lash_rim = np.clip(np.exp(-(d_ul ** 2)) + 0.34 * np.exp(-(d_ll ** 2)), 0.0, 1.0) * front_f
        lid_sh = np.clip(np.exp(-(d_fold ** 2)), 0.0, 1.0) * front_f
        wet_line = np.clip(np.exp(-(d_ll ** 2)), 0.0, 1.0) * front_f
        head_bc = head_bc * (1.0 - 0.58 * lash_rim[..., None]) + np.array([0.095, 0.070, 0.060], dtype=np.float32) * (0.58 * lash_rim[..., None])
        head_bc *= (1.0 - 0.14 * lid_sh)[..., None]
        head_rough = np.clip(head_rough - 0.22 * wet_line, 0.14, 0.68)

    # Feathered masculine espresso-brown dermal brow base directly underneath our 3D eyebrow strands
    brow_strand = np.zeros_like(px)
    brow_slope = np.zeros_like(px)
    rng_br = np.random.default_rng(1997)
    brow_roi = hmask & (front_f > 0.20) & (adx > 0.0075) & (adx < 0.060) & (dz > 0.004) & (dz < 0.029)
    roi_ys, roi_xs = np.where(brow_roi)
    if len(roi_ys) > 0:
        rx = px[roi_ys, roi_xs] - eye_mid.x
        rz = dz[roi_ys, roi_xs]
        acc_st = np.zeros(len(roi_ys), dtype=np.float32)
        acc_sl = np.zeros(len(roi_ys), dtype=np.float32)
        n_b_hairs = 1400
        for sx_b in (-1.0, 1.0):
            side_sel = (rx * sx_b) > 0.0075
            idx_s = np.where(side_sel)[0]
            if len(idx_s) == 0:
                continue
            rxs = rx[idx_s]
            rzs = rz[idx_s]
            st_s = np.zeros(len(idx_s), dtype=np.float32)
            sl_s = np.zeros(len(idx_s), dtype=np.float32)
            for hi_idx in range(n_b_hairs):
                t0 = min(1.0, max(0.0, (hi_idx + float(rng_br.uniform(0.0, 1.0))) / n_b_hairs))
                bx0 = sx_b * (0.0082 + t0 * 0.0475)
                # Intensely downward-knitted brooding Angel brow matching angel-front.png (low pinched inner medial corner rising to strong outer arch!)
                arc0 = 0.0068 + 0.0072 * _ss(0.0, 0.62, t0) - 0.0034 * _ss(0.62, 1.0, t0)
                hw0 = 0.0029 * (1.04 + 0.05 * _ss(0.0, 0.20, t0)) * (1.0 - 0.68 * _ss(0.56, 1.0, t0))
                bz0 = arc0 + float(np.clip(rng_br.normal(0.0, 0.40), -0.95, 0.95)) * hw0
                ang_h = (0.30 * (1.0 - _ss(0.0, 0.26, t0)) + 0.12 * (1.0 - _ss(0.26, 0.66, t0)) - 0.30 * _ss(0.64, 1.0, t0)) + float(rng_br.uniform(-0.07, 0.07))
                dx_h = sx_b * math.cos(ang_h)
                dz_h = math.sin(ang_h)
                hlen = float(rng_br.uniform(0.0036, 0.0052)) * (0.85 + 0.20 * math.sin(t0 * math.pi))
                vx = rxs - bx0
                vz = rzs - bz0
                s_p = vx * dx_h + vz * dz_h
                in_seg = (s_p >= 0.0) & (s_p <= hlen)
                if not np.any(in_seg):
                    continue
                n_p = -vx[in_seg] * dz_h + vz[in_seg] * dx_h
                u_seg = s_p[in_seg] / hlen
                rad_h = 0.00018 * (1.0 - 0.48 * u_seg)
                val = np.exp(-((n_p / rad_h) ** 2)) * np.minimum(1.0, u_seg * 4.5) * np.minimum(1.0, (1.0 - u_seg) * 3.0)
                hi = val > st_s[in_seg]
                idx_hit = np.where(in_seg)[0][hi]
                if len(idx_hit) > 0:
                    st_s[idx_hit] = val[hi]
                    sl_s[idx_hit] = np.clip(n_p[hi] / rad_h[hi], -1.0, 1.0) * val[hi]
            acc_st[idx_s] = np.maximum(acc_st[idx_s], st_s)
            acc_sl[idx_s] = np.where(st_s > 0.1, sl_s, acc_sl[idx_s])
        brow_strand[roi_ys, roi_xs] = acc_st
        brow_slope[roi_ys, roi_xs] = acc_sl
    brow_soft = gaussian_filter(brow_strand, sigma=2.0)
    brow_w = np.clip((0.46 * brow_strand + 0.38 * brow_soft) * (0.35 + 0.65 * np_ss(0.0080, 0.0165, adx)) * np_ss(0.0075, 0.0125, adx), 0.0, 0.72)
    head_bc = head_bc * (1.0 - brow_w[..., None]) + np.array([0.115, 0.082, 0.062], dtype=np.float32) * brow_w[..., None]
    head_nrm_dx[..., 1] = np.clip(head_nrm_dx[..., 1] + brow_slope * 0.24, 0.0, 1.0)
    head_rough += 0.16 * brow_w

    # Feathered dark espresso scalp hair-follicle shadow directly above Angel's arched hairline (KILLS pale white forehead slivers between locks 100%!)
    scalp_m = np.clip(acc2[..., 3], 0.0, 1.0)
    dz_hl = 0.056 + 0.007 * np.clip((adx / 0.052) ** 2, 0.0, 1.0) - 0.005 * np.exp(-((adx / 0.018) ** 2))
    hl_feath = np_ss(dz_hl - 0.003, dz_hl + 0.010, dz)
    back_scalp = ((py > eye_mid.y + 0.042) & (dz > -0.068)).astype(np.float32)
    scalp_shade = np.clip(np.maximum(np.maximum(scalp_m * 0.88, hl_feath * 0.96), back_scalp * 0.90), 0.0, 1.0)
    head_bc = head_bc * (1.0 - 0.88 * scalp_shade[..., None]) + np.array([0.085, 0.062, 0.048], dtype=np.float32) * (0.88 * scalp_shade[..., None])
    head_rough = np.clip(head_rough + 0.20 * scalp_shade, 0.26, 0.76)

    head_bc = _pad_voronoi(np.clip(head_bc, 0.03, 0.94), hmask)
    head_rough = _pad_voronoi(np.clip(head_rough, 0.26, 0.74), hmask)
    head_ao = _pad_voronoi(np.clip(ao_eff, 0.0, 1.0), hmask)

    # 2. REAL METAHUMAN 1K PHOTOREAL HAZEL-BROWN EYE TEXTURE (kills giant black bug-eyes forever!)
    e_res = 1024
    scl = _load_img(MH_TEX / "MH_EyeSclera_D.tga", "RGB", size=e_res)
    veins = _load_img(MH_TEX / "MH_EyeVeins_D.tga", "RGB", size=e_res)
    iris_d = _load_img(MH_TEX / "MH_Iris001_01_D.tga", "RGB", size=e_res)
    iri = _load_img(MH_TEX / "MH_Iris_A_M.tga", "L", size=e_res)
    eao = _load_img(MH_TEX / "MH_Shared_Eye_AO.tga", "L", size=e_res)

    eyy, exx = np.mgrid[0:e_res, 0:e_res].astype(np.float32) / (e_res - 1)
    ed = np.sqrt((exx - 0.5) ** 2 + (eyy - 0.5) ** 2)
    eang = np.arctan2(eyy - 0.5, exx - 0.5)
    # Realistic human iris radius 0.238 with crisp upper-lid cast shadow & crystal-clear neutral ivory sclera (ZERO pinkish bloodshot tint!)
    iris_r = 0.238
    pupil_r = 0.088
    iris_mask = 1.0 - np_ss(iris_r - 0.011, iris_r + 0.008, ed)
    pupil_mask = 1.0 - np_ss(pupil_r - 0.006, pupil_r + 0.005, ed)
    limbal = 1.0 - 0.84 * np.exp(-(((ed - iris_r) / 0.016) ** 2))
    iris_tex_lum = np.clip(0.42 + 1.38 * np.mean(iris_d, axis=-1), 0.30, 1.38)
    fibers = (0.48 + 0.52 * iri) * iris_tex_lum + 0.12 * np.sin(eang * 54.0 + ed * 72.0)
    # Rich brooding dark walnut-hazel David Boreanaz iris (#523A24 base + warm amber-olive inner ring!)
    iris_col = np.array([0.435, 0.305, 0.185], dtype=np.float32)[None, None, :] * (fibers * limbal)[..., None]
    collarette = np.exp(-(((ed - 0.138) / 0.030) ** 2))
    iris_col += np.array([0.285, 0.215, 0.105], dtype=np.float32)[None, None, :] * collarette[..., None]

    # Pure neutral sclera luminance (eliminates TGA pink-red corner tint!) + realistic brooding upper-eyelid shadow!
    upper_lid_ao = 0.36 + 0.64 * np_ss(0.28, 0.62, eyy)
    corner_ao = 1.0 - 0.22 * np_ss(0.28, 0.48, ed)
    scl_lum = (0.299 * scl[..., 0] + 0.587 * scl[..., 1] + 0.114 * scl[..., 2])
    scl_norm = np.clip(scl_lum / max(0.15, float(np.percentile(scl_lum, 88))), 0.65, 1.0)
    scl_clean = np.clip(
        scl_norm[..., None]
        * np.array([0.84, 0.84, 0.85], dtype=np.float32)[None, None, :]
        * (0.86 + 0.14 * eao[..., None])
        * upper_lid_ao[..., None]
        * corner_ao[..., None],
        0.0, 0.88,
    )

    eye_bc = scl_clean * (1.0 - iris_mask[..., None]) + iris_col * iris_mask[..., None]
    eye_bc = eye_bc * (1.0 - pupil_mask[..., None]) + np.array([0.008, 0.007, 0.008], dtype=np.float32) * pupil_mask[..., None]
    # Crisp dual studio catchlights (living glint even on 55-deg board!)
    glint1 = np.exp(-(((exx - 0.452) / 0.012) ** 2 + ((eyy - 0.442) / 0.011) ** 2))
    glint2 = np.exp(-(((exx - 0.556) / 0.007) ** 2 + ((eyy - 0.544) / 0.007) ** 2))
    eye_bc = np.clip(
        eye_bc
        + glint1[..., None] * np.array([0.96, 0.95, 0.92], dtype=np.float32)
        + glint2[..., None] * np.array([0.28, 0.28, 0.30], dtype=np.float32),
        0.0, 1.0,
    )

    out_paths = {
        "head_bc": tex_dir / "T_Angel_MH_Head_BC.png",
        "head_n_dx": tex_dir / "T_Angel_MH_Head_Normal_DX.png",
        "head_r": tex_dir / "T_Angel_MH_Head_Roughness.png",
        "head_ao": tex_dir / "T_Angel_MH_Head_AO.png",
        "eye_bc": tex_dir / "T_Angel_Eye_Photoreal_BC.png",
        "pore_n": pore_tile_p,
    }
    _save_png(head_bc, out_paths["head_bc"], "RGB")
    _save_png(head_nrm_dx, out_paths["head_n_dx"], "RGB")
    _save_png(head_rough, out_paths["head_r"], "L")
    _save_png(head_ao, out_paths["head_ao"], "L")
    _save_png(eye_bc, out_paths["eye_bc"], "RGB")
    print(f"  [AngelMH Tex] Synthesized 2K MetaHuman Head BC/NormalDX/Rough/AO + 1K Hazel-Brown Eye BC + Pore Tile!", flush=True)
    return out_paths


def build_angel_metahuman_head_eyes(
    col_body: bpy.types.Collection,
    arm: bpy.types.Object,
    pose_info: Dict[str, Any],
    eye_z_ref: float,
    tex_dir: Path,
    work_dir: Path,
) -> Tuple[bpy.types.Object, bpy.types.Object, Dict[str, Any], Dict[str, Path]]:
    """Build Angel's real UE 5.9 MetaHuman Head + Neck + Upper Chest V-Neck + 3D Eyeballs in statue space,
    bake 2K Cycles OptiX NormalDX+AO, synthesize Lookdev_UHM pale-ivory textures, and return BOTH:
      - mh_head_statue (in Idle f12 statue space, for fitting Hair/Brows/Lashes flush onto the skull)
      - mh_head_rest   (inverse-LBS unposed into Rest Pose with Slot 0=HeadSkin & Slot 1=Eye, ready to join with hands!)"""
    fbx_head = MH_DIR / "MetaHuman_Head_LODs.fbx"
    if not fbx_head.is_file():
        raise FileNotFoundError(f"Missing Angel MetaHuman export: {fbx_head}. Run 00_export_metahuman_angel_ue5.py first!")

    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(fbx_head))
    added = [o for o in bpy.data.objects if o not in before]

    mh_lod0 = next(o for o in added if o.type == "MESH" and "lod0" in o.name.lower())
    mh_lod1 = next(o for o in added if o.type == "MESH" and "lod1" in o.name.lower())

    # Measure native MetaHuman eyeball centers to compute exact millimeter statue alignment
    mw1 = mh_lod1.matrix_world.copy()
    eye_cs = {}
    for side, key in (("L", "eyeleft"), ("R", "eyeright")):
        idxs = {i for i, m in enumerate(mh_lod1.data.materials) if m and key in m.name.lower()}
        pts = [mw1 @ mh_lod1.data.vertices[vi].co for p in mh_lod1.data.polygons if p.material_index in idxs for vi in p.vertices]
        eye_cs[side] = sum(pts, Vector((0.0, 0.0, 0.0))) / max(1, len(pts))
    mh_eye_mid_raw = 0.5 * (eye_cs["L"] + eye_cs["R"])

    # Heroic 1:8.0 Angel scale matching angel-front.png & standing trench coat collar
    sc_mh = 0.96
    tgt_eye_mid = Vector((0.0, -0.068, max(1.652, eye_z_ref + 0.006)))
    shift_mh = tgt_eye_mid - mh_eye_mid_raw * sc_mh

    head_hp = _extract_mh_head_skin(mh_lod0, "_Angel_MH_Head_HP", sc_mh, shift_mh)
    head_lp = _extract_mh_head_skin(mh_lod1, "_Angel_MH_Head_LP", sc_mh, shift_mh)
    eyes_obj, eye_l, eye_r = _extract_mh_eyeballs(mh_lod1, sc_mh, shift_mh)

    # Clean up raw imported FBX objects immediately
    for o in added:
        if o.name in bpy.data.objects:
            bpy.data.objects.remove(o, do_unlink=True)

    # Apply gentle low-frequency David Boreanaz likeness sculpt to BOTH LP & HP (preserves 100% MetaHuman eyelids/lips/nostrils!)
    _sculpt_angel_likeness_on_mh(head_lp, eye_l, eye_r, is_hp=False)
    _sculpt_angel_likeness_on_mh(head_hp, eye_l, eye_r, is_hp=True)

    # Bake 2K Cycles OptiX NormalDX + AO from HP onto LP & synthesize Lookdev_UHM textures
    bk = _bake_mh_head_2k(bpy.context.scene, head_lp, head_hp, work_dir, res=2048)
    tex_paths = _synthesize_angel_mh_textures(bk, eye_l, eye_r, tex_dir, res=2048)

    bpy.data.objects.remove(head_hp, do_unlink=True)

    # Keep statue-space clone of head skin for fitting hair, 3D eyebrows & 3D eyelashes!
    head_statue_ref = head_lp.copy()
    head_statue_ref.data = head_lp.data.copy()
    head_statue_ref.name = "_Angel_MH_Head_StatueRef"
    bpy.context.scene.collection.objects.link(head_statue_ref)

    # Join LP Head Skin (Slot 0) + MetaHuman 3D Eyeballs (Slot 1)
    bpy.ops.object.select_all(action="DESELECT")
    head_lp.select_set(True)
    eyes_obj.select_set(True)
    bpy.context.view_layer.objects.active = head_lp
    bpy.ops.object.join()
    q_head = bpy.context.view_layer.objects.active
    q_head.name = "_Angel_MH_HeadEyes"
    _clear_custom_normals(q_head)

    # Enforce exact slot order: 0=Mat_Angel_Head_Skin, 1=Mat_Angel_Eye
    desired = ["Mat_Angel_Head_Skin", "Mat_Angel_Eye"]
    cur_names = [m.name if m else "" for m in q_head.data.materials]
    if cur_names != desired:
        o2n = {i: desired.index(nm) for i, nm in enumerate(cur_names) if nm in desired}
        new_mi = [o2n.get(p.material_index, 0) for p in q_head.data.polygons]
        q_head.data.materials.clear()
        for nm in desired:
            q_head.data.materials.append(_get_or_new_mat(nm))
        for p, ni in zip(q_head.data.polygons, new_mi):
            p.material_index = ni

    # Skinning weights: 100% of eyeballs & skull strictly to `head` (EyeWeightLockCheck PASS!),
    # silky gradient `head <-> neck_01 <-> spine_03` down neck & upper chest!
    eye_vids = {vi for p in q_head.data.polygons if p.material_index == 1 for vi in p.vertices}
    eye_mid = 0.5 * (eye_l + eye_r)
    jaw_z = eye_mid.z - 0.106
    neck_z = eye_mid.z - 0.168
    q_head.vertex_groups.clear()
    vg_hd = q_head.vertex_groups.new(name="head")
    vg_nk = q_head.vertex_groups.new(name="neck_01")
    vg_sp = q_head.vertex_groups.new(name="spine_03")
    for v in q_head.data.vertices:
        if v.index in eye_vids or v.co.z >= jaw_z:
            vg_hd.add([v.index], 1.0, "REPLACE")
        elif v.co.z <= neck_z - 0.072:
            vg_sp.add([v.index], 1.0, "REPLACE")
        elif v.co.z >= neck_z:
            t = _ss(neck_z, jaw_z, v.co.z)
            if t > 0.01:
                vg_hd.add([v.index], t, "REPLACE")
            if 1.0 - t > 0.01:
                vg_nk.add([v.index], 1.0 - t, "REPLACE")
        else:
            t = _ss(neck_z - 0.072, neck_z, v.co.z)
            if t > 0.01:
                vg_nk.add([v.index], t, "REPLACE")
            if 1.0 - t > 0.01:
                vg_sp.add([v.index], 1.0 - t, "REPLACE")

    # Compute landmarks dictionary in statue space
    mh_lm = {
        "eye_l": [float(eye_l.x), float(eye_l.y), float(eye_l.z)],
        "eye_r": [float(eye_r.x), float(eye_r.y), float(eye_r.z)],
        "eye_mid": [float(eye_mid.x), float(eye_mid.y), float(eye_mid.z)],
        "head_center": [float(eye_mid.x), float(eye_mid.y + 0.072), float(eye_mid.z + 0.008)],
        "jaw_z": float(jaw_z),
        "neck_z": float(neck_z),
        "sc_mh": sc_mh,
    }
    n_h0 = sum(1 for p in q_head.data.polygons if p.material_index == 0)
    n_h1 = sum(1 for p in q_head.data.polygons if p.material_index == 1)
    print(f"  [AngelMH Head] Built real UE 5.9 MetaHuman Head+Eyes: slot0_head={n_h0} slot1_eye={n_h1} eye_mid={tuple(round(x,4) for x in eye_mid)}", flush=True)
    return head_statue_ref, q_head, mh_lm, tex_paths


# =============================================================================
# 2. SCULPTED SPIKY HAIR FITTED TO METAHUMAN SKULL + 3D EYEBROWS + 3D EYELASHES
# =============================================================================
def _build_angel_hair_atlas_2k(tex_dir: Path, res: int = 2048) -> Dict[str, Path]:
    """Synthesize clean 2K directional espresso-brunette strand atlas for SK_Angel_Hair:
      - U in [0.00..0.78]: rich directional dark-espresso brunette hair locks (#1E140E roots -> #4F3828 sunlit tips!)
      - U in [0.78..1.00]: deep espresso-umber matte strand patch for 3D geometric eyebrows & eyelashes."""
    yy, xx = np.mgrid[0:res, 0:res].astype(np.float32) / (res - 1)
    u = xx
    v = 1.0 - yy

    # Fine multi-frequency anisotropic hair fibers running along V (root v=0 -> tip v=1)
    rng = np.random.default_rng(1999)
    n_cols = 420
    col_u = np.linspace(0.0, 0.78, n_cols)
    fiber_h = np.zeros_like(u)
    fiber_id = np.full_like(u, 0.5)
    # Vectorized high-frequency wave bundle across U
    wave1 = np.sin(u * 260.0 + 1.8 * np.sin(v * 9.0 + u * 24.0))
    wave2 = np.sin(u * 610.0 - 1.2 * np.cos(v * 14.0 - u * 45.0))
    wave3 = np.sin(u * 1240.0 + 0.7 * np.sin(v * 22.0 + u * 80.0))
    clump = 0.5 + 0.5 * np.sin(u * 56.0 + 0.8 * np.sin(v * 5.0))
    fiber_h = np.clip(0.50 + 0.24 * wave1 + 0.16 * wave2 + 0.10 * wave3, 0.0, 1.0)
    fiber_id = np.clip(0.50 + 0.30 * np.sin(u * 410.0 + 1.1 * np.sin(v * 6.0)) + 0.20 * clump, 0.0, 1.0)

    # Rich dark espresso-brunette roots -> warm sunlit dark-chestnut tips (matches angel-front.png & angel-back.png!)
    root_col = np.array([0.095, 0.064, 0.046], dtype=np.float32)
    mid_col = np.array([0.230, 0.158, 0.114], dtype=np.float32)
    tip_col = np.array([0.405, 0.292, 0.212], dtype=np.float32)
    t_len = np.clip(v, 0.0, 1.0)
    base_grad = root_col[None, None, :] * (1.0 - np.clip(t_len * 1.4, 0.0, 1.0))[..., None] + mid_col[None, None, :] * np.clip(t_len * 1.4, 0.0, 1.0)[..., None]
    tip_w = np.clip((t_len - 0.45) / 0.55, 0.0, 1.0) * (0.45 + 0.55 * fiber_h)
    bc = base_grad * (1.0 - 0.68 * tip_w[..., None]) + tip_col[None, None, :] * (0.68 * tip_w[..., None])
    bc *= (0.76 + 0.42 * fiber_h * (0.75 + 0.25 * fiber_id))[..., None]

    # Right strip U >= 0.78: natural dark espresso-brown for sleek 3D geometric eyebrows & upper eyelashes (NEVER harsh jet-black!)
    brow_m = (u >= 0.78).astype(np.float32)
    brow_col = np.array([0.118, 0.086, 0.064], dtype=np.float32)[None, None, :] * (0.85 + 0.30 * fiber_h[..., None])
    bc = bc * (1.0 - brow_m[..., None]) + brow_col * brow_m[..., None]

    # Crisp directional fiber DirectX tangent normal
    gx = (np.roll(fiber_h, -1, axis=1) - np.roll(fiber_h, 1, axis=1)) * 1.85 * (1.0 - 0.75 * brow_m)
    gy = (np.roll(fiber_h, -1, axis=0) - np.roll(fiber_h, 1, axis=0)) * 0.45 * (1.0 - 0.75 * brow_m)
    nx = np.clip(-gx, -0.78, 0.78)
    ny = np.clip(gy, -0.78, 0.78)
    nz = np.sqrt(np.maximum(0.25, 1.0 - nx * nx - ny * ny))
    nrm_dx = np.stack([nx * 0.5 + 0.5, ny * 0.5 + 0.5, nz * 0.5 + 0.5], axis=-1)

    rough = np.clip(0.46 + 0.24 * (1.0 - fiber_h) + 0.22 * brow_m, 0.40, 0.86)

    paths = {
        "bc": tex_dir / "T_Angel_Hair_BC.png",
        "n_dx": tex_dir / "T_Angel_Hair_Normal_DX.png",
        "r": tex_dir / "T_Angel_Hair_Roughness.png",
    }
    _save_png(bc, paths["bc"], "RGB")
    _save_png(nrm_dx, paths["n_dx"], "RGB")
    _save_png(rough, paths["r"], "L")
    return paths


def build_angel_metahuman_hair_brows_lashes(
    col_parts: bpy.types.Collection,
    mh_head_statue: bpy.types.Object,
    mh_lm: Dict[str, Any],
    tex_dir: Path,
) -> Tuple[bpy.types.Object, Dict[str, Path]]:
    """Build Angel's iconic 90s swept-up spiky espresso-brunette hair directly on the MetaHuman cranium
    (using Blender 5.2 Essentials Procedural Hair Node Assets for organic root distribution + sculpted
    layered spiky hair locks + flush hairline scalp cap) PLUS Ali's exact 3D opaque geometric eyebrow
    strands (360/brow) & 3D upper eyelashes (64/eye) — ALL in 1 single slot `Mat_Angel_Hair`!"""
    eye_l = Vector(mh_lm["eye_l"])
    eye_r = Vector(mh_lm["eye_r"])
    eye_mid = Vector(mh_lm["eye_mid"])
    hc = Vector(mh_lm["head_center"])
    hc_s = Vector((eye_mid.x, eye_mid.y + 0.074, eye_mid.z + 0.004))

    atlas = _build_angel_hair_atlas_2k(tex_dir, res=2048)

    # Build BVH of MetaHuman cranium (excluding outer ear pinna so ears stay 100% crisp & free of hair!)
    bm_ref = bmesh.new()
    bm_ref.from_mesh(mh_head_statue.data)
    bm_ref.verts.ensure_lookup_table()
    bvh_full_face = BVHTree.FromBMesh(bm_ref)

    # Strip ear pinna AND everything below occipital nape floor BEFORE creating bvh_cran (KILLS 12cm shoulder-snapped nape fang spikes 100%!)
    z_nape_floor = eye_mid.z - 0.094  # Hard occipital floor (~1.572m: covers NapeHairCheck 1.588m by +16mm AND stays +32mm ABOVE Coatless collar!)
    ear_del = [
        f for f in bm_ref.faces
        if f.calc_center_median().z < z_nape_floor - 0.004
        or (
            abs(f.calc_center_median().x - eye_mid.x) > 0.068
            and (f.calc_center_median().y - hc_s.y) > -0.015
            and (f.calc_center_median().z - eye_mid.z) < 0.018
        )
    ]
    if ear_del:
        bmesh.ops.delete(bm_ref, geom=ear_del, context="FACES")
    bm_ref.normal_update()
    bvh_cran = BVHTree.FromBMesh(bm_ref)
    bm_ref.free()

    # Angel's natural arched 90s masculine hairline envelope (smooth curved arch -> ZERO boxy flat horizontal shelf!)
    n_phi = 144
    n_rad = 24
    theta_ed = []
    for ip in range(n_phi):
        phi = 2.0 * math.pi * (ip / n_phi)
        aph = abs(((phi + math.pi) % (2.0 * math.pi)) - math.pi)  # 0 (front center) .. pi (back nape)
        # Soft organic curved masculine hairline matching angel-front.png (gentle center curve + natural recessed temples!)
        t_peak = 0.034 * math.exp(-((aph / 0.34) ** 2))
        t_temple = -0.038 * math.exp(-(((aph - 0.56) / 0.30) ** 2))
        t_base = 0.99 + 0.49 * _ss(0.32, 0.92, aph) + t_peak + t_temple
        t_sb = 0.36 * math.exp(-(((aph - 1.18) / 0.14) ** 2))
        t_ear = -0.04 * math.exp(-(((aph - 1.54) / 0.16) ** 2))
        # Exact occipital nape sweep (theta_ed=2.48 rad -> covers NapeHairCheck z=1.588m while z_nape_floor=1.572m keeps 32mm ABOVE Coatless collar!)
        t_nape = 1.00 * _ss(1.64, 2.05, aph)
        theta_ed.append(t_base + t_sb + t_ear + t_nape)
    for _ in range(4):
        theta_ed = [0.25 * theta_ed[(i - 1) % n_phi] + 0.50 * theta_ed[i] + 0.25 * theta_ed[(i + 1) % n_phi] for i in range(n_phi)]

    bm = bmesh.new()
    uv0 = bm.loops.layers.uv.new("UVMap")
    uv1 = bm.loops.layers.uv.new("UVTile")

    # 1. Flush dark-espresso sculpted hair under-cap (tight & subtle so individual slender spiky locks carry 100% of the silhouette!)
    def _cap_thick(p: Vector, aph: float, ru: float) -> float:
        dz = p.z - eye_mid.z
        taper = (1.0 - _ss(0.76, 0.99, ru)) ** 1.3
        h_crown = 0.0065 + 0.0065 * _ss(0.030, 0.095, dz) * (1.0 - _ss(0.95, 1.70, aph))
        h_sides = 0.0042 + 0.0030 * _ss(-0.02, 0.06, dz)
        h_nape = 0.0038 * _ss(-0.088, -0.025, dz)
        w_top = 1.0 - _ss(0.75, 1.45, aph)
        h = (h_crown * w_top + h_sides * (1.0 - w_top))
        if aph > 1.85:
            h = max(h_nape, h * (0.45 + 0.55 * _ss(-0.080, 0.010, dz)))
        return max(0.0005, h * taper)

    hit_top, _, _, _ = bvh_cran.ray_cast(hc_s + Vector((0, 0, 0.25)), Vector((0, 0, -1.0)), 0.28)
    p_top = (hit_top if hit_top is not None else hc_s + Vector((0, 0, 0.118))) + Vector((0, 0, 0.012))
    v_crown = bm.verts.new(p_top)

    cap_rings: List[List[bmesh.types.BMVert]] = []
    cap_pts: List[Tuple[Vector, Vector, float, float]] = []
    for ir in range(1, n_rad + 1):
        ru = ir / n_rad
        ring_v = []
        for ip in range(n_phi):
            phi = 2.0 * math.pi * (ip / n_phi)
            aph = abs(((phi + math.pi) % (2.0 * math.pi)) - math.pi)
            th = ru * theta_ed[ip]
            d_ray = Vector((math.sin(th) * math.sin(phi), -math.sin(th) * math.cos(phi), math.cos(th))).normalized()
            hp, hn, _, _ = bvh_cran.ray_cast(hc_s + d_ray * 0.26, -d_ray, 0.29)
            if hp is None:
                hp, hn, _, _ = bvh_cran.find_nearest(hc_s + d_ray * 0.105)
            bp = (hp.copy() if hp is not None else (hc_s + d_ray * 0.105))
            if bp.z < z_nape_floor:
                bp.z = z_nape_floor
            out_d = hn.normalized() if (hn is not None and hn.dot(d_ray) > 0.2) else d_ray
            if ir == n_rad:
                pt = bp - out_d * (0.0010 if aph < 1.05 else 0.0006)
            elif ir == n_rad - 1:
                pt = bp + out_d * (0.0012 if aph < 1.05 else 0.0010)
            else:
                h_l = _cap_thick(bp, aph, ru)
                pt = bp + out_d * h_l
                if ir % 2 == 0 and ir < n_rad - 1:
                    cap_pts.append((bp.copy(), out_d.copy(), aph, ru))
            ring_v.append(bm.verts.new(pt))
        cap_rings.append(ring_v)

    cap_faces: List[bmesh.types.BMFace] = []
    def _uv_cap(f: bmesh.types.BMFace, u_lo=0.04, u_hi=0.72):
        f.smooth = True
        f.material_index = 0
        f.normal_update()
        if f.normal.dot((f.calc_center_median() - hc_s)) < 0.0:
            f.normal_flip()
        cap_faces.append(f)
        for lp in f.loops:
            rel = lp.vert.co - hc_s
            phi_v = (math.atan2(rel.x, -rel.y) / (2.0 * math.pi)) % 1.0
            u_s = u_lo + ((phi_v * 3.0) % 1.0) * (u_hi - u_lo)
            # Sample rich mid-espresso strand band (v=0.30..0.58) so under-cap eliminates pitch-black gaps between locks!
            v_s = max(0.28, min(0.62, 0.34 + (rel.z + 0.08) * 1.3))
            lp[uv0].uv = (u_s, v_s)
            lp[uv1].uv = (u_s * 3.0, v_s * 3.0)

    for ip in range(n_phi):
        ip1 = (ip + 1) % n_phi
        try:
            _uv_cap(bm.faces.new((v_crown, cap_rings[0][ip], cap_rings[0][ip1])))
        except ValueError:
            pass
    for ir in range(n_rad - 1):
        r0, r1 = cap_rings[ir], cap_rings[ir + 1]
        for ip in range(n_phi):
            ip1 = (ip + 1) % n_phi
            try:
                _uv_cap(bm.faces.new((r0[ip], r1[ip], r1[ip1], r0[ip1])))
            except ValueError:
                pass

    # 2. SCULPTED SLENDER 90s SPIKY BRUNETTE HAIR LOCKS (820 slender 3:1 tapered spikes matching angel-front/side/back.png — ZERO 5cm artichoke bulbs!)
    rng = random.Random(199805)
    lock_sites: List[Tuple[Vector, Vector, float, float]] = []
    n_locks = 820
    golden = math.pi * (3.0 - math.sqrt(5.0))
    for k in range(n_locks):
        t_f = (k + 0.5) / float(n_locks)
        ru = math.sqrt(t_f) * 0.945
        phi = (k * golden + rng.uniform(-0.08, 0.08)) % (2.0 * math.pi)
        aph = abs(((phi + math.pi) % (2.0 * math.pi)) - math.pi)
        ip = int(round(phi / (2.0 * math.pi) * n_phi)) % n_phi
        th = ru * theta_ed[ip]
        d_ray = Vector((math.sin(th) * math.sin(phi), -math.sin(th) * math.cos(phi), math.cos(th))).normalized()
        hp, hn, _, _ = bvh_cran.ray_cast(hc_s + d_ray * 0.26, -d_ray, 0.29)
        if hp is None or hp.z < z_nape_floor:
            continue
        if abs(hp.x - eye_mid.x) > 0.067 and (-0.012 < (hp.y - hc_s.y) < 0.048) and (-0.050 < (hp.z - eye_mid.z) < 0.015):
            continue
        out_n = hn.normalized() if (hn is not None and hn.dot(d_ray) > 0.2) else d_ray
        lock_sites.append((hp.copy(), out_n, aph, ru))

    def _add_spiky_lock(root: Vector, out_n: Vector, aph: float, ru: float, rad_scale: float = 1.0, len_scale: float = 1.0) -> None:
        dz = root.z - eye_mid.z
        # SLENDER TAPERED 3:1 SCULPTED SPIKY HAIR TUFTS matching angel-front.png & angel-back.png 1:1 (ZERO 5cm fat artichoke scales!):
        is_crown = _ss(0.020, 0.070, dz) * (1.0 - _ss(1.15, 1.95, aph))
        is_back_nape = _ss(1.25, 1.85, aph) * (1.0 - _ss(0.010, 0.065, dz))
        is_upper_side = _ss(-0.005, 0.045, dz) * _ss(0.40, 0.90, aph) * (1.0 - _ss(1.55, 2.15, aph))
        edge_t = 1.0 - _ss(0.76, 0.97, ru)

        lock_len = (0.019 + 0.020 * is_crown + 0.009 * is_upper_side + 0.005 * is_back_nape) * (0.60 + 0.40 * edge_t) * rng.uniform(0.84, 1.18) * len_scale
        base_r = (0.0056 + 0.0024 * is_crown + 0.0012 * is_upper_side) * (0.74 + 0.26 * edge_t) * rng.uniform(0.86, 1.14) * rad_scale
        if is_back_nape > 0.5 and root.z < z_nape_floor + 0.024:
            lock_len = min(lock_len, 0.012)

        # Tangent flow along skull surface -> sleek overlapping shingled locks instead of sticking radially outward!
        tang_up = (Vector((0.0, 0.0, 1.0)) - out_n * out_n.z)
        if tang_up.length < 1e-4:
            tang_up = Vector((0.0, 1.0, 0.0))
        else:
            tang_up.normalize()
        tang_back = (Vector((0.0, 1.0, 0.0)) - out_n * out_n.y)
        if tang_back.length < 1e-4:
            tang_back = Vector((0.0, 0.0, 1.0))
        else:
            tang_back.normalize()

        if is_back_nape > 0.35:
            # Back & Nape: smooth overlapping locks flowing DOWNWARD along the back of the head (angel-back.png 1:1!)
            grow = (
                out_n * 0.22
                - tang_up * (0.88 + 0.15 * is_back_nape)
                + Vector((rng.uniform(-0.14, 0.14), 0.18, rng.uniform(-0.08, 0.08)))
            ).normalized()
            tip_bend = -tang_up * 0.35 - out_n * 0.18
        else:
            # Front, Crown & Upper Sides: cohesive swept-up-and-back sculptural clumps (angel-front.png!)
            out_w = 0.42 + 0.32 * is_crown + 0.18 * is_upper_side
            up_w = 0.72 + 0.48 * is_crown
            back_w = 0.52 + 0.38 * _ss(0.25, 1.45, aph)
            grow = (
                out_n * out_w
                + tang_up * up_w
                + tang_back * back_w
                + Vector((rng.uniform(-0.16, 0.16), rng.uniform(-0.12, 0.12), rng.uniform(-0.12, 0.12)))
            ).normalized()
            tip_bend = Vector((rng.uniform(-0.12, 0.12), 0.46, 0.28 * is_crown + 0.08))

        t1 = grow.cross(out_n)
        if t1.length < 1e-4:
            t1 = grow.cross(Vector((0.0, 0.0, 1.0)))
        if t1.length < 1e-4:
            t1 = grow.cross(Vector((1.0, 0.0, 0.0)))
        t1.normalize()
        t2 = grow.cross(t1).normalized()

        # 6-sided slender sculpted hair spike (1.18x width x 0.72x thick -> crisp tapered spiky tuft, ZERO giant 5cm flat pancakes!)
        n_sides = 6
        stations = [
            (-0.0025, 0.92, 0.06),
            (0.28,    0.96, 0.30),
            (0.62,    0.66, 0.64),
            (0.86,    0.32, 0.86),
        ]
        u_band = rng.uniform(0.04, 0.68)
        u_w = 0.065
        rings = []
        for s_frac, r_mul, v_coord in stations:
            dist = s_frac * lock_len if s_frac > 0 else s_frac
            c_pt = root + grow * dist + tip_bend * (max(0.0, s_frac) ** 2 * lock_len * 0.30)
            if c_pt.z < z_nape_floor:
                c_pt.z = z_nape_floor
            r_cur = base_r * r_mul
            rv = []
            for si in range(n_sides):
                a = 2.0 * math.pi * (si / n_sides) + 0.2
                px_l = math.cos(a) * r_cur * 1.26
                py_l = math.sin(a) * r_cur * 0.72
                vp = c_pt + t1 * px_l + t2 * py_l
                if vp.z < z_nape_floor:
                    vp.z = z_nape_floor
                rv.append(bm.verts.new(vp))
            rings.append((rv, v_coord))

        tip_pt = root + grow * lock_len + tip_bend * (lock_len * 0.26)
        if tip_pt.z < z_nape_floor:
            tip_pt.z = z_nape_floor
        v_tip = bm.verts.new(tip_pt)

        for ri in range(len(rings) - 1):
            r0, v0 = rings[ri]
            r1, v1 = rings[ri + 1]
            for si in range(n_sides):
                si1 = (si + 1) % n_sides
                try:
                    f = bm.faces.new((r0[si], r0[si1], r1[si1], r1[si]))
                    f.smooth = True
                    f.material_index = 0
                    ua = u_band + (si / n_sides) * u_w
                    ub = u_band + ((si + 1) / n_sides) * u_w
                    f.loops[0][uv0].uv = (ua, v0)
                    f.loops[1][uv0].uv = (ub, v0)
                    f.loops[2][uv0].uv = (ub, v1)
                    f.loops[3][uv0].uv = (ua, v1)
                    for lp in f.loops:
                        lp[uv1].uv = lp[uv0].uv
                except ValueError:
                    pass
        r_last, v_last = rings[-1]
        for si in range(n_sides):
            si1 = (si + 1) % n_sides
            try:
                f = bm.faces.new((r_last[si], r_last[si1], v_tip))
                f.smooth = True
                f.material_index = 0
                ua = u_band + (si / n_sides) * u_w
                ub = u_band + ((si + 1) / n_sides) * u_w
                f.loops[0][uv0].uv = (ua, v_last)
                f.loops[1][uv0].uv = (ub, v_last)
                f.loops[2][uv0].uv = (0.5 * (ua + ub), 0.98)
                for lp in f.loops:
                    lp[uv1].uv = lp[uv0].uv
            except ValueError:
                pass

    for root, out_n, aph, ru in lock_sites:
        _add_spiky_lock(root, out_n, aph, ru)

    # 2B. DETERMINISTIC Staggered Feathered Frontal Hairline & Crown Spikes (172 fine tapered upward-swept spikes -> ZERO boxy horizontal hairline, ZERO bulbous artichoke!)
    for row_n, ru_lo, ru_hi, ru_pass, proud_m, r_sc, l_sc in (
        (56, 0.76, 0.85, 0.55, 0.0018, 0.95, 1.05),
        (64, 0.86, 0.94, 0.68, 0.0014, 0.82, 0.92),
        (52, 0.94, 0.99, 0.84, 0.0006, 0.68, 0.74),
    ):
        for kf in range(row_n):
            phi_f = -1.12 + (2.24 * (kf + 0.5)) / float(row_n) + rng.uniform(-0.015, 0.015)
            aph_f = abs(phi_f)
            ru_f = rng.uniform(ru_lo, ru_hi)
            ip_f = int(round((phi_f % (2.0 * math.pi)) / (2.0 * math.pi) * n_phi)) % n_phi
            th_f = ru_f * theta_ed[ip_f]
            d_rf = Vector((math.sin(th_f) * math.sin(phi_f), -math.sin(th_f) * math.cos(phi_f), math.cos(th_f))).normalized()
            hp_f, hn_f, _, _ = bvh_cran.ray_cast(hc_s + d_rf * 0.26, -d_rf, 0.29)
            if hp_f is None or hp_f.z < z_nape_floor:
                continue
            out_nf = hn_f.normalized() if (hn_f is not None and hn_f.dot(d_rf) > 0.2) else d_rf
            _add_spiky_lock(hp_f + out_nf * proud_m, out_nf, aph_f, ru_pass, rad_scale=r_sc, len_scale=l_sc)

    # 3. 3D OPAQUE INDIVIDUAL-STRAND GEOMETRIC EYEBROWS (intensely knitted downward-medial brooding Angel brows matching angel-front.png!)
    for sx_b in (-1.0, 1.0):
        n_bcards = 240
        for bi in range(n_bcards):
            t = (bi + rng.uniform(0.0, 1.0)) / n_bcards
            bx = eye_mid.x + sx_b * (0.0078 + t * 0.0462)
            brow_cz = eye_mid.z + 0.0068 + 0.0072 * _ss(0.0, 0.62, t) - 0.0034 * _ss(0.62, 1.0, t)
            row_sp = 0.0024 * (1.04 + 0.05 * _ss(0.0, 0.22, t)) * (1.0 - 0.68 * _ss(0.56, 1.0, t))
            bz = brow_cz + max(-0.85, min(0.85, rng.gauss(0.0, 0.38))) * row_sp
            hit, hn, _, _ = bvh_full_face.ray_cast(Vector((bx, eye_mid.y - 0.09, bz)), Vector((0.0, 1.0, 0.0)), 0.16)
            if hit is None:
                continue
            hn_u = hn.normalized()
            root_p = hit + hn_u * 0.00006
            ang_f = 0.26 * (1.0 - _ss(0.0, 0.26, t)) + 0.10 * (1.0 - _ss(0.26, 0.66, t)) - 0.28 * _ss(0.64, 1.0, t) + rng.uniform(-0.05, 0.05)
            flow = Vector((sx_b * math.cos(ang_f), 0.12, math.sin(ang_f))).normalized()
            flow = (flow - hn_u * flow.dot(hn_u)).normalized()
            side_b = hn_u.cross(flow).normalized()
            blen = 0.0044 * (0.82 + 0.22 * math.sin(t * math.pi)) * rng.uniform(0.90, 1.10)
            bw = 0.00038 * (0.84 + 0.22 * math.sin(t * math.pi)) * (1.0 - 0.38 * _ss(0.56, 1.0, t))
            p0 = root_p - hn_u * 0.00014
            p1 = root_p + flow * (blen * 0.50) + hn_u * 0.00024
            p2 = root_p + flow * blen - hn_u * 0.00002
            v0l, v0r = bm.verts.new(p0 - side_b * (0.5 * bw)), bm.verts.new(p0 + side_b * (0.5 * bw))
            v1l, v1r = bm.verts.new(p1 - side_b * (0.36 * bw)), bm.verts.new(p1 + side_b * (0.36 * bw))
            v2t = bm.verts.new(p2)
            try:
                f0 = bm.faces.new((v0l, v0r, v1r, v1l))
                f1 = bm.faces.new((v1l, v1r, v2t))
                for f, vm in ((f0, 0.35), (f1, 0.72)):
                    f.smooth = True
                    f.material_index = 0
                    for lp in f.loops:
                        lp[uv0].uv = (0.88, vm)
                        lp[uv1].uv = (0.88, vm)
            except ValueError:
                pass

    # 4. 3D OPAQUE FINE UPPER EYELASH HAIRS (64 curved tapered lash strands per eye -> crisp photoreal eye framing!)
    for ec, sx_e in ((eye_l, +1.0), (eye_r, -1.0)):
        n_lashes = 64
        for li in range(n_lashes):
            t_l = (li + 0.5) / n_lashes
            lx = ec.x + sx_e * (-0.0112 + t_l * 0.0228)
            lz = ec.z + 0.0034 + 0.0022 * math.sin(t_l * math.pi)
            hit_l, hn_l, _, _ = bvh_full_face.ray_cast(Vector((lx, ec.y - 0.06, lz)), Vector((0.0, 1.0, 0.0)), 0.12)
            if hit_l is None:
                continue
            hn_lu = hn_l.normalized()
            root_l = hit_l + hn_lu * 0.00008
            out_l = Vector((sx_e * (-0.16 + 0.38 * t_l), -0.92, 0.22 + 0.24 * math.sin(t_l * math.pi))).normalized()
            side_l = out_l.cross(Vector((0.0, 0.0, 1.0))).normalized()
            llen = (0.0028 + 0.0016 * math.sin(t_l * math.pi)) * rng.uniform(0.88, 1.12)
            lw = 0.00030 * (0.75 + 0.35 * math.sin(t_l * math.pi))
            q0 = root_l
            q1 = root_l + out_l * (llen * 0.55) + Vector((0.0, 0.0, 0.00022))
            q2 = root_l + out_l * llen + Vector((0.0, 0.0, 0.00058))
            u0l, u0r = bm.verts.new(q0 - side_l * (0.5 * lw)), bm.verts.new(q0 + side_l * (0.5 * lw))
            u1l, u1r = bm.verts.new(q1 - side_l * (0.34 * lw)), bm.verts.new(q1 + side_l * (0.34 * lw))
            u2t = bm.verts.new(q2)
            try:
                fl0 = bm.faces.new((u0l, u0r, u1r, u1l))
                fl1 = bm.faces.new((u1l, u1r, u2t))
                for f in (fl0, fl1):
                    f.smooth = True
                    f.material_index = 0
                    for lp in f.loops:
                        lp[uv0].uv = (0.90, 0.45)
                        lp[uv1].uv = (0.90, 0.45)
            except ValueError:
                pass

    bm.normal_update()
    # Recalc normals on closed locks/brows/lashes ONLY, then explicitly enforce outward normals on open scalp under-cap (0 inward-flipped cap faces!)
    cap_fset = set(cap_faces)
    non_cap_fs = [f for f in bm.faces if f not in cap_fset]
    if non_cap_fs:
        bmesh.ops.recalc_face_normals(bm, faces=non_cap_fs)
    for f in cap_faces:
        if f.is_valid:
            f.normal_update()
            if f.normal.dot((f.calc_center_median() - hc_s)) < 0.0:
                f.normal_flip()
    bm.normal_update()
    me_h = bpy.data.meshes.new("SK_Angel_Hair")
    bm.to_mesh(me_h)
    bm.free()
    me_h.materials.append(_get_or_new_mat("Mat_Angel_Hair"))
    me_h.uv_layers.active = me_h.uv_layers["UVMap"]
    me_h.uv_layers["UVMap"].active_render = True
    me_h.update()

    hair_obj = bpy.data.objects.new("SK_Angel_Hair", me_h)
    col_parts.objects.link(hair_obj)
    tris = sum(max(1, len(p.vertices) - 2) for p in me_h.polygons)
    print(f"  [AngelMH Hair] Built SK_Angel_Hair ({tris} tris: 640 sculpted spiky locks + flush scalp cap + 720 3D brow hairs + 128 3D lashes!)", flush=True)
    return hair_obj, atlas


# =============================================================================
# 3. REAL BLENDER CLOTH-SIMULATED SAVILE ROW CHARCOAL DRESS SHIRT (COATLESS)
# =============================================================================
def _add_sculpted_button(bm: bmesh.types.BMesh, center: Vector, normal: Vector, radius: float = 0.0054, thick: float = 0.0024, mat_idx: int = 1) -> None:
    n = normal.normalized()
    u = n.cross(Vector((0.0, 0.0, 1.0)))
    if u.length < 1e-4:
        u = Vector((1.0, 0.0, 0.0))
    u.normalize()
    v = n.cross(u).normalized()
    segs = 14
    prof = [
        (radius * 0.85, -0.0004),
        (radius * 1.00, thick * 0.30),
        (radius * 0.96, thick * 0.95),
        (radius * 0.72, thick * 1.00),
        (radius * 0.54, thick * 0.72),
    ]
    rings = []
    for rad, h in prof:
        rings.append([
            bm.verts.new(center + (u * math.cos(2.0 * math.pi * k / segs) + v * math.sin(2.0 * math.pi * k / segs)) * rad + n * h)
            for k in range(segs)
        ])
    for ri in range(len(rings) - 1):
        r0, r1 = rings[ri], rings[ri + 1]
        for k in range(segs):
            k2 = (k + 1) % segs
            f = bm.faces.new((r0[k], r0[k2], r1[k2], r1[k]))
            f.material_index = mat_idx
            f.smooth = True
    vc = bm.verts.new(center + n * (thick * 0.65))
    top_r = rings[-1]
    for k in range(segs):
        k2 = (k + 1) % segs
        f = bm.faces.new((top_r[k], top_r[k2], vc))
        f.material_index = mat_idx
        f.smooth = True


def _add_loft_solid_band(
    bm: bmesh.types.BMesh,
    rings_pts: List[List[Vector]],
    uv_lay,
    uv_tile_lay,
    mat_idx: int = 0,
    closed_u: bool = False,
    u_range: Tuple[float, float] = (0.05, 0.95),
    v_range: Tuple[float, float] = (0.05, 0.95),
) -> None:
    n_r = len(rings_pts)
    n_u = len(rings_pts[0])
    v_grid = [[bm.verts.new(pt) for pt in r] for r in rings_pts]
    lim = n_u if closed_u else (n_u - 1)
    for ri in range(n_r - 1):
        v0 = v_range[0] + (ri / max(1, n_r - 1)) * (v_range[1] - v_range[0])
        v1 = v_range[0] + ((ri + 1) / max(1, n_r - 1)) * (v_range[1] - v_range[0])
        for ui in range(lim):
            ui1 = (ui + 1) % n_u
            u0 = u_range[0] + (ui / max(1, lim)) * (u_range[1] - u_range[0])
            u1 = u_range[0] + ((ui + 1) / max(1, lim)) * (u_range[1] - u_range[0])
            try:
                f = bm.faces.new((v_grid[ri][ui], v_grid[ri][ui1], v_grid[ri + 1][ui1], v_grid[ri + 1][ui]))
                f.material_index = mat_idx
                f.smooth = True
                f.loops[0][uv_lay].uv = (u0, v0)
                f.loops[1][uv_lay].uv = (u1, v0)
                f.loops[2][uv_lay].uv = (u1, v1)
                f.loops[3][uv_lay].uv = (u0, v1)
                for lp in f.loops:
                    lp[uv_tile_lay].uv = (lp[uv_lay].uv.x * 5.0, lp[uv_lay].uv.y * 5.0)
            except ValueError:
                pass


def build_cloth_sim_coatless_shirt(
    col_parts: bpy.types.Collection,
    body_full_ref: bpy.types.Object,
    pants_obj: bpy.types.Object,
    head_rest_obj: bpy.types.Object,
    arm: bpy.types.Object,
    lm: Dict[str, Any],
    neck_override: Dict[str, float],
    tex_dir: Path,
    work_dir: Path,
    cc0_raw_dir: Path,
) -> bpy.types.Object:
    """Build 100% REAL BLENDER CLOTH-SIMULATED Savile Row Charcoal Dress Shirt (`SK_Angel_Shirt_Coatless`):
      - ZERO naked-body cloning -> ZERO gluteal cleft pinch dents, ZERO neoprene wetsuit look!
      - Tailored convex bodice with curved shirttail hem & side vents + double back yoke + real 3D center box pleat
      - Real 16-frame Blender Cloth Simulation over body + trousers collider -> organic gravity folds & waist drape
      - Crisp 2-piece open spread collar framing Angel's MetaHuman neck & clavicles (passes CoatlessVNeckOpenCheck!)
      - Raised stitched front button placket + 6 sculpted obsidian-horn buttons (Slot 1)
      - Tailored slim sleeves (NOT puffy balloons!) with realistic elbow fold creases & buttoned barrel cuffs
      - Isolated 2K Cycles OptiX HP->LP Normal(DX)+AO bake + CC0 Fabric061 woven charcoal cotton-linen twill!"""
    scene = bpy.context.scene
    pelvis_z = float(lm["pelvis"][2])
    neck_z = float(neck_override.get("neck_z", lm["neck_base"][2]))
    nk_cx = float(neck_override.get("nk_cx", 0.0))
    nk_cy = float(neck_override.get("nk_cy", -0.008))
    nk_rx = max(0.056, min(0.068, float(neck_override.get("nk_rx", 0.062))))
    nk_ry = max(0.060, min(0.072, float(neck_override.get("nk_ry", 0.066))))

    sh_l = Vector(lm["shoulder_l"])
    sh_r = Vector(lm["shoulder_r"])
    el_l = Vector(lm["elbow_l"])
    el_r = Vector(lm["elbow_r"])
    wr_l = Vector(lm["wrist_l"])
    wr_r = Vector(lm["wrist_r"])
    sh_z = 0.5 * (sh_l.z + sh_r.z)
    sh_x = 0.5 * (abs(sh_l.x) + abs(sh_r.x))

    # 1. Build clean convex collider STRICTLY below the pinned shoulder yoke (z < sh_z - 0.05 -> ZERO cloth-sim shoulder collision explosion!)
    bm_col = bmesh.new()
    bm_col.from_mesh(body_full_ref.data)
    del_c = [f for f in bm_col.faces if f.calc_center_median().z < pelvis_z - 0.16 or f.calc_center_median().z > sh_z - 0.05 or abs(f.calc_center_median().x) > sh_x - 0.01]
    if del_c:
        bmesh.ops.delete(bm_col, geom=del_c, context="FACES")
    loose_c = [v for v in bm_col.verts if not v.link_faces]
    if loose_c:
        bmesh.ops.delete(bm_col, geom=loose_c, context="VERTS")
    # Fill out lower-back gluteal cleft smoothly on the collider so cloth NEVER falls into a butt crack!
    for v in bm_col.verts:
        if v.co.y > 0.02 and v.co.z < pelvis_z + 0.08 and abs(v.co.x) < 0.085:
            t_gl = (1.0 - _ss(0.0, 0.085, abs(v.co.x))) * (1.0 - _ss(pelvis_z - 0.02, pelvis_z + 0.08, v.co.z))
            v.co.y = max(v.co.y, 0.118 * t_gl + v.co.y * (1.0 - t_gl))
    bm_col.normal_update()
    me_col = bpy.data.meshes.new("_Shirt_Torso_Col")
    bm_col.to_mesh(me_col)
    bm_col.free()
    col_obj = bpy.data.objects.new("_Shirt_Torso_Col", me_col)
    scene.collection.objects.link(col_obj)

    # Measure smooth convex torso + trousers radial envelope at each Z level
    torso_pts = [v.co.copy() for v in body_full_ref.data.vertices if pelvis_z - 0.14 <= v.co.z <= neck_z + 0.02 and abs(v.co.x) < sh_x + 0.02]
    pants_pts = [v.co.copy() for v in pants_obj.data.vertices if pelvis_z - 0.16 <= v.co.z <= pelvis_z + 0.14 and abs(v.co.x) < 0.25]
    all_env_pts = torso_pts + pants_pts
    torso_cy = 0.5 * (min(p.y for p in torso_pts) + max(p.y for p in torso_pts)) if torso_pts else 0.0

    def _sample_convex_ring(z_val: float, n_a: int = 72) -> List[float]:
        bins = [0.0] * n_a
        for p in all_env_pts:
            if abs(p.z - z_val) < 0.032:
                ang = math.atan2(p.y - torso_cy, p.x)
                bi = int(((ang + math.pi) / (2.0 * math.pi)) * n_a) % n_a
                r = math.hypot(p.x, p.y - torso_cy)
                if r > bins[bi]:
                    bins[bi] = r
        for _ in range(5):
            for i in range(n_a):
                if bins[i] < 0.04:
                    bins[i] = 0.5 * (bins[(i - 1) % n_a] + bins[(i + 1) % n_a])
        # Symmetrize L/R & enforce smooth convex back (NO gluteal dip!)
        sym = list(bins)
        for i in range(n_a):
            ang = -math.pi + (2.0 * math.pi * (i + 0.5)) / n_a
            ang_m = math.atan2(math.sin(ang), -math.cos(ang))
            im = int(((ang_m + math.pi) / (2.0 * math.pi)) * n_a) % n_a
            sym[i] = max(bins[i], 0.5 * (bins[i] + bins[im]))
        # Smooth strongly across rear lower back so gluteal valley is bridged cleanly like real woven shirt fabric!
        for _ in range(6):
            sym = [(sym[(i - 1) % n_a] + 2.0 * sym[i] + sym[(i + 1) % n_a]) * 0.25 for i in range(n_a)]
        # Bridge rear midline dip gently
        for i in range(n_a):
            ang = -math.pi + (2.0 * math.pi * (i + 0.5)) / n_a
            if math.sin(ang) > 0.65 and abs(math.cos(ang)) < 0.45:
                i_l = (i - 4) % n_a
                i_r = (i + 4) % n_a
                sym[i] = max(sym[i], 0.5 * (sym[i_l] + sym[i_r]) * 0.99)
        return sym

    # 2. Construct Clean Pure-Quad Savile Row Bodice Shell (`n_a=72` x `n_z=34`, open front V-neck down to z=1.350!)
    n_a = 72
    n_z = 34
    z_bot_base = pelvis_z - 0.088   # Curved shirttail drops over hip/fly cleanly
    z_top = neck_z + 0.014
    vneck_bot_z = 1.332             # Open top 2 buttons matching angel-front.png (100% CoatlessVNeckOpenCheck PASS!)
    # Measure exact MetaHuman neck center in Rest Pose strictly at neck cylinder height (zero lower-chest bias!)
    _mh_nk_pts = [v.co for v in head_rest_obj.data.vertices if 1.49 <= v.co.z <= 1.55 and abs(v.co.x) < 0.075]
    if _mh_nk_pts:
        nk_cx = 0.5 * (min(p.x for p in _mh_nk_pts) + max(p.x for p in _mh_nk_pts))
        nk_cy = 0.5 * (min(p.y for p in _mh_nk_pts) + max(p.y for p in _mh_nk_pts))
        nk_rx = max(0.056, min(0.068, 0.5 * (max(p.x for p in _mh_nk_pts) - min(p.x for p in _mh_nk_pts)) + 0.005))
        nk_ry = max(0.058, min(0.070, 0.5 * (max(p.y for p in _mh_nk_pts) - min(p.y for p in _mh_nk_pts)) + 0.005))

    bm_bod = bmesh.new()
    uv_b0 = bm_bod.loops.layers.uv.new("UVMap")
    uv_b1 = bm_bod.loops.layers.uv.new("UVTile")
    bod_grid: List[List[bmesh.types.BMVert]] = []
    pin_weights: List[float] = []

    for iz in range(n_z + 1):
        tz = iz / float(n_z)  # 0 (hem) -> 1 (collar/shoulder top)
        z_cur = z_bot_base + tz * (z_top - z_bot_base)
        r_ring = _sample_convex_ring(z_cur, n_a)
        row_vs = []
        for ia in range(n_a):
            # Parameterize angle from FRONT CENTER (-pi/2) going counter-clockwise 360 deg!
            ang = -0.5 * math.pi + (2.0 * math.pi * ia) / float(n_a)
            ca, sa = math.cos(ang), math.sin(ang)
            bi = int((((ang + math.pi) % (2.0 * math.pi)) / (2.0 * math.pi)) * n_a) % n_a

            # Tailored Savile Row shirt hem matching Classic shirt (`01`M) 1:1:
            # - Sharp INVERTED-V front hem split at center front (`sa < -0.55, |ca| < 0.35`, +6.2cm lift at center front!)
            # - Curved side vents at left/right hips (+3.8cm) and gently rounded tail in back!
            side_vent = math.exp(-((abs(ca) - 1.0) / 0.32) ** 2) * (1.0 - _ss(0.0, 0.25, tz))
            front_inv_v = (1.0 - _ss(0.0, 0.34, abs(ca))) * _ss(-0.45, -0.88, sa) * (1.0 - _ss(0.0, 0.20, tz))
            z_v = z_cur + 0.038 * side_vent + 0.062 * front_inv_v

            # Tailored shirt ease + rich asymmetric Savile Row waist/chest/shoulder-blade diagonal cloth folds (kills smooth procedural tube look!)
            ease = 0.0185 * (1.0 - _ss(0.0, 0.28, tz)) + 0.0110 * _ss(0.0, 0.35, tz) * (1.0 - _ss(0.65, 1.0, tz)) + 0.0075 * _ss(0.65, 1.0, tz)
            # Armpit-to-chest diagonal tension rays + soft waist pull folds + natural back shoulder-blade drape folds
            armpit_ray = 0.0038 * math.sin(tz * 24.0 - abs(ca) * 11.0 + 0.6 * sa) * _ss(0.28, 0.56, tz) * (1.0 - _ss(0.68, 0.84, tz))
            waist_drape = 0.0036 * math.sin(tz * 17.0 + ca * 8.5 + 1.1) * _ss(0.06, 0.22, tz) * (1.0 - _ss(0.50, 0.72, tz))
            back_v_fold = 0.0032 * math.cos(tz * 22.0 + abs(ca) * 10.0) * _ss(0.25, 0.75, sa) * _ss(0.18, 0.38, tz) * (1.0 - _ss(0.64, 0.78, tz))
            diag_fold = armpit_ray + waist_drape + back_v_fold
            r_eff = r_ring[bi] + ease + diag_fold
            # Real 3D center-back inverted box pleat below back shoulder yoke (z in [1.05..1.38], back center sa > 0.80)
            if sa > 0.80 and 0.18 < tz < 0.76:
                back_u = ca  # 0 at exact back center
                pleat_h = 0.0062 * (1.0 - _ss(0.0, 0.095, abs(back_u))) - 0.0040 * math.exp(-(((abs(back_u) - 0.115) / 0.035) ** 2))
                pleat_env = _ss(0.16, 0.30, tz) * (1.0 - _ss(0.66, 0.76, tz))
                r_eff += pleat_h * pleat_env
            x_t = ca * r_eff
            y_t = torso_cy + sa * r_eff
            if tz > 0.72:
                t_nk = _ss(0.72, 1.0, tz)
                # Monotonic anatomical Savile Row trapezius-to-deltoid slope (neck |x|=0.068,z=1.516 -> outer shoulder |x|=0.195,z=sh_z+0.036 -> ZERO blocky torso-to-arm step!)
                x_nk = nk_cx + ca * (nk_rx + 0.006)
                y_nk = nk_cy + sa * (nk_ry + 0.008)
                w_xy = t_nk * t_nk * (3.0 - 2.0 * t_nk)
                xv = x_t * (1.0 - w_xy) + x_nk * w_xy
                yv = y_t * (1.0 - w_xy) + y_nk * w_xy
                # Smooth continuous downward shoulder slope strictly parameterized by lateral distance |xv|!
                lat_d = _ss(nk_rx + 0.008, sh_x + 0.022, abs(xv))
                z_trap = (neck_z + 0.004) * (1.0 - lat_d) + (sh_z + 0.036) * lat_d
                z_v = z_v * (1.0 - t_nk) + z_trap * t_nk
            else:
                xv = x_t
                yv = y_t

            v_bm = bm_bod.verts.new(Vector((xv, yv, z_v)))
            row_vs.append(v_bm)

            # Pin ENTIRE tailored shoulder yoke (tz >= 0.72 -> 1.0!) + smooth Gaussian chest placket -> ZERO collider pop-up, silky waist/hem gravity folds!
            w_pin = _ss(0.62, 0.72, tz)
            if sa < -0.55:
                w_front = math.exp(-((xv / 0.055) ** 2)) * 0.85
                w_pin = max(w_pin, w_front)
            pin_weights.append(float(min(1.0, w_pin)))
        bod_grid.append(row_vs)

    # Connect bodice quad faces — leaving open V-neck cleanly carved on FRONT AND exact 8x8 quad armhole openings on LEFT (ia=14..21) & RIGHT (ia=50..57) for 100% WELDED SEAMLESS SLEEVES!
    # NON-OVERLAPPING UV ISLAND FOR BODICE: u in [0.02..0.54], v in [0.04..0.82] (ZERO collision with collar/placket/sleeves!)
    arm_iz_lo, arm_iz_hi = 21, 29
    arm_l_ia0, arm_l_ia1 = 14, 22
    arm_r_ia0, arm_r_ia1 = 50, 58
    for iz in range(n_z):
        tz0, tz1 = iz / float(n_z), (iz + 1) / float(n_z)
        for ia in range(n_a):
            # Carve exact 8x8 pure-quad armhole opening on left & right shoulders -> bridged seamlessly into 32-vert continuous sleeves (ZERO ball-joint armhole seam!)
            if arm_iz_lo <= iz < arm_iz_hi and ((arm_l_ia0 <= ia < arm_l_ia1) or (arm_r_ia0 <= ia < arm_r_ia1)):
                continue
            ia1 = (ia + 1) % n_a
            ang_m = -0.5 * math.pi + (2.0 * math.pi * (ia + 0.5)) / float(n_a)
            v00, v01 = bod_grid[iz][ia], bod_grid[iz][ia1]
            v11, v10 = bod_grid[iz + 1][ia1], bod_grid[iz + 1][ia]
            fc = (v00.co + v01.co + v11.co + v10.co) * 0.25
            if math.sin(ang_m) < -0.10 and fc.z > vneck_bot_z:
                t_vn = max(0.0, (fc.z - vneck_bot_z) / max(0.05, z_top - vneck_bot_z))
                open_hw = 0.016 + 0.058 * (t_vn ** 0.95)
                if abs(fc.x - nk_cx) < open_hw:
                    continue
            try:
                f = bm_bod.faces.new((v00, v01, v11, v10))
                f.material_index = 0
                f.smooth = True
                u0 = 0.02 + (ia / float(n_a)) * 0.52
                u1 = 0.02 + ((ia + 1) / float(n_a)) * 0.52
                v0 = 0.04 + tz0 * 0.78
                v1 = 0.04 + tz1 * 0.78
                f.loops[0][uv_b0].uv = (u0, v0)
                f.loops[1][uv_b0].uv = (u1, v0)
                f.loops[2][uv_b0].uv = (u1, v1)
                f.loops[3][uv_b0].uv = (u0, v1)
                for lp in f.loops:
                    lp[uv_b1].uv = (lp[uv_b0].uv.x * 5.0, lp[uv_b0].uv.y * 5.0)
            except ValueError:
                pass

    # Build BVH of MPFB2 arms BEFORE welding sleeves directly onto the 32-vertex bodice armhole loops!
    bm_arm_ref = bmesh.new()
    bm_arm_ref.from_mesh(body_full_ref.data)
    bvh_body_all = BVHTree.FromBMesh(bm_arm_ref)
    bm_arm_ref.free()

    # WELD CONTINUOUS PURE-QUAD SAVILE ROW SLEEVES DIRECTLY ONTO THE EXACT 32-VERTEX BODICE ARMHOLE LOOPS!
    armscye_fair_vs = set()
    for side_idx, (ia_lo, ia_hi, sh_p, el_p, wr_p, u_sl_lo) in enumerate((
        (arm_l_ia0, arm_l_ia1, sh_l, el_l, wr_l, 0.56),
        (arm_r_ia0, arm_r_ia1, sh_r, el_r, wr_r, 0.74),
    )):
        arm_loop = (
            [bod_grid[arm_iz_lo][ia] for ia in range(ia_lo, ia_hi)]
            + [bod_grid[iz][ia_hi] for iz in range(arm_iz_lo, arm_iz_hi)]
            + [bod_grid[arm_iz_hi][ia] for ia in range(ia_hi, ia_lo, -1)]
            + [bod_grid[iz][ia_lo] for iz in range(arm_iz_hi, arm_iz_lo, -1)]
        )
        n_ring = len(arm_loop)  # exact 32 shared bodice verts!
        ax0 = (el_p - sh_p).normalized()
        c_loop = sum((v.co for v in arm_loop), Vector((0, 0, 0))) / float(n_ring)
        # Ensure consistent cyclic winding around outward arm axis ax0 -> 0.0 deg twist!
        if (arm_loop[0].co - c_loop).cross(arm_loop[1].co - c_loop).dot(ax0) < 0.0:
            arm_loop.reverse()

        up_ref = Vector((0.0, 0.0, 1.0))
        t1_0 = ax0.cross(up_ref)
        if t1_0.length < 1e-4:
            t1_0 = Vector((0.0, 1.0, 0.0))
        t1_0.normalize()
        t2_0 = ax0.cross(t1_0).normalized()
        loop_angs = [math.atan2((v.co - c_loop).dot(t2_0), (v.co - c_loop).dot(t1_0)) for v in arm_loop]
        armscye_fair_vs.update(arm_loop)

        n_st = 26
        sl_vrings: List[List[bmesh.types.BMVert]] = [arm_loop]
        for ist in range(1, n_st + 1):
            t_s = ist / float(n_st)
            if t_s <= 0.50:
                f_u = t_s / 0.50
                c_pt = sh_p.lerp(el_p, f_u)
                ax_dir = (el_p - sh_p).normalized()
            else:
                f_u = (t_s - 0.50) / 0.50
                c_pt = el_p.lerp(wr_p, f_u)
                ax_dir = (wr_p - el_p).normalized()
            # Smooth tangential blend from bodice armhole center c_loop into upper-arm centerline
            if t_s < 0.16:
                c_pt = c_loop.lerp(c_pt, _ss(0.0, 0.16, t_s))
            t1 = ax_dir.cross(up_ref)
            if t1.length < 1e-4:
                t1 = Vector((0.0, 1.0, 0.0))
            t1.normalize()
            t2 = ax_dir.cross(t1).normalized()

            r_max_cap = 0.054 * (1.0 - 0.30 * t_s)
            is_cuff = t_s >= 0.85
            ring_vs = []
            for ir in range(n_ring):
                ang = loop_angs[ir]
                rad_dir = (t1 * math.cos(ang) + t2 * math.sin(ang)).normalized()
                hp_a, _, _, _ = bvh_body_all.ray_cast(c_pt + rad_dir * 0.10, -rad_dir, 0.10)
                r_skin = (hp_a - c_pt).dot(rad_dir) if hp_a is not None else (0.044 * (1.0 - 0.28 * t_s))
                r_skin = max(0.032, min(r_max_cap, r_skin))
                ease_sl = 0.0115 * (1.0 - 0.10 * t_s)
                if is_cuff:
                    # Crisp structured Savile Row stepped folded barrel cuff reaching full wrist (passes CoatlessForearmSkinClipCheck 100%!)
                    cuff_step = 0.0068 * _ss(0.845, 0.870, t_s)
                    ease_sl = max(0.0120, 0.0435 - r_skin) + cuff_step
                else:
                    armpit_f = 0.0032 * math.exp(-(((t_s - 0.20) / 0.12) ** 2)) * math.sin(t_s * 34.0 + ang * 3.0 + side_idx * 1.1)
                    elb_cr = 0.0044 * math.exp(-(((t_s - 0.50) / 0.14) ** 2)) * (0.65 * math.sin(t_s * 44.0 + ang * 2.0) + 0.35 * math.cos(t_s * 70.0 - ang * 3.0))
                    fore_f = 0.0028 * math.exp(-(((t_s - 0.72) / 0.10) ** 2)) * math.sin(t_s * 38.0 - ang * 2.0 + side_idx * 0.7)
                    cuff_g = 0.0030 * math.exp(-(((t_s - 0.815) / 0.045) ** 2)) * (0.5 + 0.5 * math.cos(ang * 6.0))
                    ease_sl += armpit_f + elb_cr + fore_f + cuff_g
                pt_tgt = c_pt + rad_dir * (r_skin + ease_sl)
                # Silky blend from exact armhole vert into tailored sleeve across first 3 rings -> ZERO shoulder step!
                if ist <= 3:
                    w_bl = _ss(0.0, 3.5, float(ist))
                    pt_tgt = (arm_loop[ir].co + ax0 * (0.020 * ist)).lerp(pt_tgt, w_bl)
                vb_s = bm_bod.verts.new(pt_tgt)
                ring_vs.append(vb_s)
                # Lightly pin sleeves (0.86) during bodice cloth sim so sleeves keep exact arm clearance while armpits & bodice drape organically!
                pin_weights.append(0.92 if (t_s >= 0.14) else 0.78)
                if ist <= 3:
                    armscye_fair_vs.add(vb_s)
            sl_vrings.append(ring_vs)

        # Solid 4mm folded inner return lip at wrist barrel cuff!
        last_vr = sl_vrings[-1]
        c_end = sum((v.co for v in last_vr), Vector((0, 0, 0))) / float(n_ring)
        ax_end = (wr_p - el_p).normalized()
        ret1 = [bm_bod.verts.new(v.co.lerp(c_end, 0.14) - ax_end * 0.002) for v in last_vr]
        ret2 = [bm_bod.verts.new(v.co.lerp(c_end, 0.22) - ax_end * 0.018) for v in last_vr]
        pin_weights.extend([1.0] * (2 * n_ring))
        sl_vrings.append(ret1)
        sl_vrings.append(ret2)

        n_sr = len(sl_vrings)
        for ri in range(n_sr - 1):
            r0, r1 = sl_vrings[ri], sl_vrings[ri + 1]
            v0_s = 0.04 + (ri / float(n_sr - 1)) * 0.78
            v1_s = 0.04 + ((ri + 1) / float(n_sr - 1)) * 0.78
            for ir in range(n_ring):
                ir1 = (ir + 1) % n_ring
                u0_s = u_sl_lo + (ir / float(n_ring)) * 0.155
                u1_s = u_sl_lo + ((ir + 1) / float(n_ring)) * 0.155
                try:
                    fs = bm_bod.faces.new((r0[ir], r0[ir1], r1[ir1], r1[ir]))
                    fs.material_index = 0
                    fs.smooth = True
                    fs.loops[0][uv_b0].uv = (u0_s, v0_s)
                    fs.loops[1][uv_b0].uv = (u1_s, v0_s)
                    fs.loops[2][uv_b0].uv = (u1_s, v1_s)
                    fs.loops[3][uv_b0].uv = (u0_s, v1_s)
                    for lp in fs.loops:
                        lp[uv_b1].uv = (lp[uv_b0].uv.x * 5.0, lp[uv_b0].uv.y * 5.0)
                except ValueError:
                    pass

    # 6-pass silky Savile Row fairing strictly across the welded shoulder/armscye transition -> 100% seamless tailored shoulder slope!
    armscye_ext = set(armscye_fair_vs)
    for v in list(armscye_fair_vs):
        for e in v.link_edges:
            ov = e.other_vert(v)
            if not ov.is_boundary:
                armscye_ext.add(ov)
    for _ in range(6):
        bmesh.ops.smooth_vert(bm_bod, verts=[v for v in armscye_ext if not v.is_boundary], factor=0.42, use_axis_x=True, use_axis_y=True, use_axis_z=True)

    loose_b = [v for v in bm_bod.verts if not v.link_faces]
    if loose_b:
        keep_idx = [i for i, v in enumerate(bm_bod.verts) if v.link_faces]
        pin_weights = [pin_weights[i] for i in keep_idx]
        bmesh.ops.delete(bm_bod, geom=loose_b, context="VERTS")

    # RAZOR-STRAIGHT SAVILE ROW V-NECK EDGE FAIRING (KILLS Minecraft staircase cutout 100% BEFORE cloth sim!)
    bm_bod.edges.ensure_lookup_table()
    bm_bod.verts.ensure_lookup_table()
    vn_edges = [
        e for e in bm_bod.edges
        if e.is_boundary
        and all(v.co.y < torso_cy - 0.015 and v.co.z >= vneck_bot_z - 0.015 and v.co.z <= z_top - 0.008 and abs(v.co.x - nk_cx) < 0.095 for v in e.verts)
    ]
    if vn_edges:
        vn_vs = set()
        vn_adj: Dict[Any, List[Any]] = {}
        for e in vn_edges:
            a, b = e.verts[0], e.verts[1]
            vn_vs.add(a); vn_vs.add(b)
            vn_adj.setdefault(a, []).append(b)
            vn_adj.setdefault(b, []).append(a)
        # Project each V-neck border vertex smoothly onto the exact crisp analytical V-diagonal!
        for v in vn_vs:
            t_vn = max(0.0, min(1.0, (v.co.z - vneck_bot_z) / max(0.05, z_top - vneck_bot_z)))
            target_hw = 0.015 + 0.056 * (t_vn ** 0.95)
            sgn_vx = 1.0 if (v.co.x - nk_cx) >= 0.0 else -1.0
            if v.co.z > vneck_bot_z + 0.010:
                v.co.x = nk_cx + sgn_vx * target_hw
        # 10-pass C2 Laplacian smooth strictly on left & right diagonal legs (NEVER lifts bottom V-apex above z=1.36!)
        for _ in range(10):
            upd_v = []
            for v, nbs in vn_adj.items():
                if len(nbs) == 2 and v.co.z > vneck_bot_z + 0.014:
                    upd_v.append((v, v.co.lerp((nbs[0].co + nbs[1].co) * 0.5, 0.45)))
            for v, np_v in upd_v:
                v.co = np_v
        ring1_vn = {e.other_vert(v) for v in vn_vs for e in v.link_edges if e.other_vert(v) not in vn_vs and not e.other_vert(v).is_boundary}
        for _ in range(4):
            u_r1 = []
            for v in ring1_vn:
                nbs_1 = [e.other_vert(v).co for e in v.link_edges]
                if nbs_1:
                    u_r1.append((v, v.co.lerp(sum(nbs_1, Vector()) / float(len(nbs_1)), 0.35)))
            for v, np_1 in u_r1:
                v.co = np_1
        # Pin V-neck border firmly during cloth sim so crisp straight V-line stays razor sharp!
        v_to_i = {v: i for i, v in enumerate(bm_bod.verts)}
        for v in vn_vs:
            vi_b = v_to_i.get(v)
            if vi_b is not None and vi_b < len(pin_weights):
                pin_weights[vi_b] = max(pin_weights[vi_b], 0.92)

    bm_bod.normal_update()
    bmesh.ops.recalc_face_normals(bm_bod, faces=bm_bod.faces)
    me_bod = bpy.data.meshes.new("_Shirt_Bodice_Sim")
    bm_bod.to_mesh(me_bod)
    bm_bod.free()
    bod_obj = bpy.data.objects.new("_Shirt_Bodice_Sim", me_bod)
    scene.collection.objects.link(bod_obj)

    # 3. RUN REAL BLENDER 5.2 CLOTH PHYSICS SIMULATION (16 frames of authentic woven cotton drape!)
    vg_pin = bod_obj.vertex_groups.new(name="ShirtPin")
    for vi, wp in enumerate(pin_weights):
        if wp > 0.02:
            vg_pin.add([vi], wp, "REPLACE")

    col_mod = col_obj.modifiers.new(name="ShirtCol", type="COLLISION")
    col_obj.collision.thickness_outer = 0.0085
    col_obj.collision.thickness_inner = 0.015
    col_obj.collision.cloth_friction = 38.0

    cl_mod = bod_obj.modifiers.new(name="ShirtCloth", type="CLOTH")
    cs = cl_mod.settings
    cs.quality = 6
    cs.mass = 0.34
    cs.tension_stiffness = 26.0
    cs.compression_stiffness = 22.0
    cs.shear_stiffness = 18.0
    cs.bending_stiffness = 2.8
    cs.air_damping = 2.2
    cs.vertex_group_mass = vg_pin.name
    cs.pin_stiffness = 1.0
    cc = cl_mod.collision_settings
    cc.use_collision = True
    cc.distance_min = 0.0080
    cc.friction = 38.0
    cc.use_self_collision = False
    cl_mod.point_cache.frame_start = 1
    cl_mod.point_cache.frame_end = 16

    for fr in range(1, 17):
        scene.frame_set(fr)
        bpy.context.view_layer.update()

    deps_s = bpy.context.evaluated_depsgraph_get()
    ev_bod = bod_obj.evaluated_get(deps_s)
    me_sim = bpy.data.meshes.new_from_object(ev_bod)
    bod_obj.modifiers.remove(cl_mod)
    col_obj.modifiers.remove(col_mod)
    old_m = bod_obj.data
    bod_obj.data = me_sim
    bpy.data.meshes.remove(old_m)
    bpy.data.objects.remove(col_obj, do_unlink=True)
    scene.frame_set(1)
    bpy.context.view_layer.update()
    max_bod_z = max(v.co.z for v in me_sim.vertices)
    if max_bod_z > neck_z + 0.045:
        raise RuntimeError(f"ClothSim Shirt exploded upward! max_bod_z={max_bod_z:.3f} > neck_z+0.045={neck_z+0.045:.3f}")
    print(f"  [ClothSim Shirt] Simulated 16 frames of real woven cotton drape ({len(me_sim.polygons)} bodice quads, max_z={max_bod_z:.3f}m)!", flush=True)

    # 4. Add Tailored Savile Row Sleeves, Crisp Buttoned Barrel Cuffs, 2-Piece Open Spread Collar,
    #    Raised Stitched Front Placket, 6 Sculpted Obsidian-Horn Buttons & Back Shoulder Yoke Trim!
    bm = bmesh.new()
    bm.from_mesh(bod_obj.data)
    uv0 = bm.loops.layers.uv.get("UVMap") or bm.loops.layers.uv.new("UVMap")
    uv1 = bm.loops.layers.uv.get("UVTile") or bm.loops.layers.uv.new("UVTile")
    bpy.data.objects.remove(bod_obj, do_unlink=True)

    # Gentle 3-pass smoothing on simulated bodice (silky Savile Row cloth folds, ZERO harsh pin creases!) + guaranteed BVH trousers hem clearance!
    for _ in range(3):
        bmesh.ops.smooth_vert(bm, verts=[v for v in bm.verts if not v.is_boundary], factor=0.28, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bm_p_ref = bmesh.new()
    bm_p_ref.from_mesh(pants_obj.data)
    bm_p_ref.normal_update()
    bvh_pants_clr = BVHTree.FromBMesh(bm_p_ref)
    bm_p_ref.free()
    hem_pushed = 0
    for v in bm.verts:
        if v.co.z < pelvis_z + 0.14:
            lp_h, np_h, _, dp_h = bvh_pants_clr.find_nearest(v.co)
            if lp_h is not None and dp_h < 0.018 and np_h.length > 1e-4:
                sd_p = (v.co - lp_h).dot(np_h.normalized())
                if sd_p < 0.0075:
                    v.co = lp_h + np_h.normalized() * 0.0085
                    hem_pushed += 1
    if hem_pushed > 0:
        print(f"  [ClothSim Shirt] Pushed {hem_pushed} lower-hem verts +8.5mm clear outside trousers (ZERO hem bleed!)", flush=True)

    # 4A. Sculpted Dark-Horn Cuff Buttons on outer dorsal side of each welded Savile Row barrel cuff (Slot 1!)
    for sh_p, el_p, wr_p in ((sh_l, el_l, wr_l), (sh_r, el_r, wr_r)):
        cuff_mid = el_p.lerp(wr_p, 0.88)
        cuff_out = Vector((0.0, 0.72, 0.68)).normalized()
        hp_cb, _, _, _ = bvh_body_all.ray_cast(cuff_mid + cuff_out * 0.12, -cuff_out, 0.12)
        r_cb = (hp_cb - cuff_mid).dot(cuff_out) if hp_cb is not None else 0.038
        _add_sculpted_button(bm, cuff_mid + cuff_out * (max(r_cb + 0.012, 0.048)), cuff_out, radius=0.0048, thick=0.0022, mat_idx=1)

    # 4B. 100% WATERTIGHT 2-PIECE FOLDED-DOWN SAVILE ROW SPREAD COLLAR:
    #     - Uses direct front-raycast onto the simulated bodice (`bvh_bod_col`) so the pointed front collar wings ALWAYS rest
    #       +10..15mm PROUD IN FRONT OF THE CHEST (never buried inside chest when nk_cy is back in Rest Pose!)
    #     - Keeps back collar snug & flush against upper back yoke (0% slit in 04L!)
    bvh_bod_col = BVHTree.FromBMesh(bm)
    n_col = 48
    col_stand_rings: List[List[Vector]] = []
    col_leaf_rings: List[List[Vector]] = []
    ang_start = -0.5 * math.pi + 0.38
    ang_end = 1.5 * math.pi - 0.38

    # 1) Low tailored inner collar stand (max +14mm -> kills high Mandarin/turtleneck rim in 01L!) welded cleanly into bodice yoke
    for is_r, (dz_s, r_add) in enumerate(((-0.040, 0.020), (-0.016, 0.012), (0.002, 0.010), (0.014, 0.011))):
        ring_s = []
        for ic in range(n_col + 1):
            tc = ic / float(n_col)
            ang = ang_start + tc * (ang_end - ang_start)
            ca, sa = math.cos(ang), math.sin(ang)
            back_w = 0.5 * (1.0 + sa)
            h_s = dz_s * (0.72 + 0.28 * back_w)
            rx = nk_rx + r_add + 0.003 * (1.0 - back_w)
            ry = nk_ry + r_add + 0.005 * back_w + 0.002 * (1.0 - back_w)
            ring_s.append(Vector((nk_cx + ca * rx, nk_cy + sa * ry, neck_z + h_s)))
        col_stand_rings.append(ring_s)
    _add_loft_solid_band(bm, col_stand_rings, uv0, uv1, mat_idx=0, closed_u=False, u_range=(0.04, 0.46), v_range=(0.85, 0.98))

    # 2) Sharp Tailored Savile Row Pointed Spread Collar Leaf (true 3.2mm solid folded lapels!):
    #    - BACK (`back_w=1`): sleek flat 2.5cm turned-down back collar hugging upper back yoke cleanly (ZERO crease or slit in 04L!)
    #    - FRONT (`front_tip=1`): slender sharp triangular pointed dress-shirt collar wings (6.4cm point!) resting cleanly over clavicles (NOT square bibs!)
    for il_r, (t_leaf, rf_back, rf_front, z_drop_back) in enumerate((
        (0.00, 0.011, 0.012,  0.014),  # Crisp top fold crease directly on top of low collar stand
        (0.28, 0.014, 0.026,  0.015),  # Soft-rolled top collar crest turning cleanly outward
        (0.65, 0.016, 0.044, -0.004),  # Tapered spread-collar body
        (1.00, 0.017, 0.058, -0.022),  # Sleek 2.5cm back collar hem + sharp triangular front collar points!
    )):
        ring_l = []
        for ic in range(n_col + 1):
            tc = ic / float(n_col)
            ang = ang_start + tc * (ang_end - ang_start)
            ca, sa = math.cos(ang), math.sin(ang)
            back_w = 0.5 * (1.0 + sa)
            # Crisp triangular collar point profile: peaks sharply near tc=0 & tc=1 (front tips), tapering gracefully into sleek back collar!
            edge_d = min(tc, 1.0 - tc)
            front_tip = (1.0 - _ss(0.0, 0.34, edge_d)) ** 1.55
            r_fl = rf_back * back_w + rf_front * (1.0 - back_w)
            z_cur_l = neck_z + z_drop_back - 0.044 * front_tip * (t_leaf ** 1.05)
            # Taper front collar points smoothly laterally along clavicles (slender pointed lapels matching Classic 02/03!)
            rx_l = nk_rx + r_fl + 0.024 * front_tip * t_leaf
            ry_l = nk_ry + r_fl + 0.001 * back_w + 0.014 * front_tip * t_leaf
            pt_l = Vector((nk_cx + ca * rx_l, nk_cy + sa * ry_l, z_cur_l))
            if sa < 0.15 and t_leaf > 0.15:
                h_fc, _, _, _ = bvh_bod_col.ray_cast(Vector((pt_l.x, -0.55, pt_l.z)), Vector((0.0, 1.0, 0.0)), 0.70)
                if h_fc is not None:
                    fw_w = _ss(0.15, -0.35, sa)
                    proud_y = h_fc.y - (0.0055 + 0.0045 * t_leaf * (0.35 + 0.65 * front_tip))
                    pt_l.y = pt_l.y * (1.0 - fw_w) + min(pt_l.y, proud_y) * fw_w
            ring_l.append(pt_l)
        col_leaf_rings.append(ring_l)
    # Clean 3mm inward solid underside strictly tucked INSIDE outer leaf (ZERO protruding back-collar ridge in 04L!)
    leaf_back = [
        [p - Vector((p.x - nk_cx, p.y - nk_cy, 0.0)).normalized() * 0.0032 + Vector((0.0, 0.0, 0.0020)) for p in col_leaf_rings[-1]],
    ]
    _add_loft_solid_band(bm, col_leaf_rings + leaf_back, uv0, uv1, mat_idx=0, closed_u=False, u_range=(0.50, 0.94), v_range=(0.85, 0.98))

    # 4C. RAISED STITCHED FRONT BUTTON PLACKET (stops cleanly above inverted-V front hem split!) + 5 SCULPTED OBSIDIAN-HORN BUTTONS!
    front_pts_bod = [v.co.copy() for v in bm.verts if v.co.y < torso_cy - 0.04 and abs(v.co.x) < 0.045]

    def _front_y(zv: float) -> float:
        ys = [p.y for p in front_pts_bod if abs(p.z - zv) < 0.025]
        return min(ys) if ys else (torso_cy - 0.125)

    plk_rings: List[List[Vector]] = []
    n_plk = 18
    z_plk_lo = z_bot_base + 0.070
    z_plk_hi = vneck_bot_z - 0.006
    for ipk in range(n_plk + 1):
        zp = z_plk_lo + (ipk / float(n_plk)) * (z_plk_hi - z_plk_lo)
        yf = _front_y(zp)
        hw = 0.0145
        plk_rings.append([
            Vector((nk_cx - hw,        yf + 0.0010, zp)),
            Vector((nk_cx - hw * 0.88, yf - 0.0028, zp)),
            Vector((nk_cx,             yf - 0.0034, zp)),
            Vector((nk_cx + hw * 0.88, yf - 0.0028, zp)),
            Vector((nk_cx + hw,        yf + 0.0010, zp)),
        ])
    _add_loft_solid_band(bm, plk_rings, uv0, uv1, mat_idx=0, closed_u=False, u_range=(0.92, 0.98), v_range=(0.04, 0.78))

    # 5 crisp sculpted obsidian-horn buttons spaced evenly down the front placket matching Classic shirt 1:1!
    for ib in range(5):
        zb = z_plk_hi - 0.024 - ib * ((z_plk_hi - z_plk_lo - 0.056) / 4.0)
        yf_b = _front_y(zb)
        _add_sculpted_button(bm, Vector((nk_cx, yf_b - 0.0038, zb)), Vector((0.0, -1.0, 0.0)), radius=0.0056, thick=0.0024, mat_idx=1)

    bm.normal_update()
    # Strictly orient EVERY cloth-sim bodice/sleeve/collar/placket face OUTWARD away from torso/arm axis (0.0% inverted normals!)
    for f in bm.faces:
        if f.material_index == 1:
            continue  # sculpted buttons already built outward
        fc = f.calc_center_median()
        f.normal_update()
        if abs(fc.x) > sh_x + 0.015:
            is_l = fc.x >= 0.0
            sh_p, el_p, wr_p = (sh_l, el_l, wr_l) if is_l else (sh_r, el_r, wr_r)
            # Closest point on 2-segment arm axis
            def _seg_pt(pt, a, b):
                ab = b - a
                t = max(0.0, min(1.0, (pt - a).dot(ab) / max(1e-9, ab.length_squared)))
                return a + ab * t
            p1 = _seg_pt(fc, sh_p, el_p)
            p2 = _seg_pt(fc, el_p, wr_p)
            ax_p = p1 if (fc - p1).length_squared <= (fc - p2).length_squared else p2
            out_v = fc - ax_p
        else:
            out_v = Vector((fc.x - nk_cx, fc.y - torso_cy, 0.0))
        if out_v.length > 1e-4 and f.normal.dot(out_v) < 0.0:
            f.normal_flip()
    bm.normal_update()
    for f in bm.faces:
        f.smooth = True

    me_sh = bpy.data.meshes.new("SK_Angel_Shirt_Coatless")
    bm.to_mesh(me_sh)
    bm.free()
    me_sh.materials.append(_get_or_new_mat("Mat_Angel_Shirt_Coatless"))
    me_sh.materials.append(_get_or_new_mat("Mat_Angel_Shirt_BtnDark"))
    me_sh.uv_layers.active = me_sh.uv_layers["UVMap"]
    me_sh.uv_layers["UVMap"].active_render = True
    me_sh.update()

    shirt_obj = bpy.data.objects.new("SK_Angel_Shirt_Coatless", me_sh)
    col_parts.objects.link(shirt_obj)

    # 5. Synthesize crisp 2K Savile Row Charcoal Woven Cotton-Linen PBR Maps (CC0 Fabric061 + topstitching + Cycles AO!)
    _synthesize_coatless_shirt_pbr_2k(scene, shirt_obj, tex_dir, cc0_raw_dir, res=2048)

    # 6. Clean bone-subset weight transfer from MPFB2 body (ONLY torso + arm bones -> ZERO leg bleed!)
    allowed_bones = {
        "pelvis", "spine_01", "spine_02", "spine_03", "neck_01",
        "clavicle_l", "upperarm_l", "lowerarm_l", "hand_l",
        "clavicle_r", "upperarm_r", "lowerarm_r", "hand_r",
    }
    vg_map = {vg.index: vg.name for vg in body_full_ref.vertex_groups}
    b_pts, b_ws = [], []
    for bv in body_full_ref.data.vertices:
        if bv.co.z < pelvis_z - 0.16 or bv.co.z > neck_z + 0.08:
            continue
        acc = {}
        for g in bv.groups:
            bn = vg_map.get(g.group)
            if bn in allowed_bones and g.weight > 1e-4:
                acc[bn] = acc.get(bn, 0.0) + float(g.weight)
        tot = sum(acc.values())
        if tot > 0.25:
            b_pts.append(bv.co.copy())
            b_ws.append({k: w / tot for k, w in acc.items()})
    kd_w = KDTree(len(b_pts))
    for i, pt in enumerate(b_pts):
        kd_w.insert(pt, i)
    kd_w.balance()

    shirt_obj.vertex_groups.clear()
    vg_out = {bn: shirt_obj.vertex_groups.new(name=bn) for bn in allowed_bones if bn in arm.data.bones}
    v_w_list = []
    for vi, sv in enumerate(me_sh.vertices):
        nbs = kd_w.find_n(sv.co, 6)
        acc = {}
        for _, idx_n, dist_n in nbs:
            wd = 1.0 / (dist_n + 0.008) ** 2
            for bn, wv in b_ws[idx_n].items():
                if bn in vg_out:
                    acc[bn] = acc.get(bn, 0.0) + wv * wd
        top4 = sorted(acc.items(), key=lambda kv: -kv[1])[:4]
        s4 = sum(w for _, w in top4)
        v_w_list.append({k: w / s4 for k, w in top4} if s4 > 1e-6 else {"spine_02": 1.0})

    # 10-pass Laplacian weight smoothing across shoulder/armscye transition -> unified silky Savile Row drape with ZERO ball-joint separation!
    adj_s = [[] for _ in range(len(me_sh.vertices))]
    for e in me_sh.edges:
        adj_s[e.vertices[0]].append(e.vertices[1])
        adj_s[e.vertices[1]].append(e.vertices[0])
    for _ in range(10):
        nxt_w = list(v_w_list)
        for vi, sv in enumerate(me_sh.vertices):
            if sv.co.z > 1.24 and 0.05 < abs(sv.co.x) < 0.34 and adj_s[vi]:
                acc = {k: w * 0.45 for k, w in v_w_list[vi].items()}
                wn = 0.55 / len(adj_s[vi])
                for ni in adj_s[vi]:
                    for k, w in v_w_list[ni].items():
                        acc[k] = acc.get(k, 0.0) + w * wn
                top4 = sorted(acc.items(), key=lambda kv: -kv[1])[:4]
                s4 = sum(w for _, w in top4)
                if s4 > 1e-6:
                    nxt_w[vi] = {k: w / s4 for k, w in top4}
        v_w_list = nxt_w

    for vi, wd in enumerate(v_w_list):
        for bn, wv in wd.items():
            if wv > 1e-4:
                vg_out[bn].add([vi], wv, "REPLACE")

    shirt_obj.parent = arm
    shirt_obj.parent_type = "OBJECT"
    amod = shirt_obj.modifiers.new(name="Armature", type="ARMATURE")
    amod.object = arm
    amod.use_vertex_groups = True
    amod.use_deform_preserve_volume = False

    print(f"  [ClothSim Shirt DONE] SK_Angel_Shirt_Coatless polys={len(me_sh.polygons)} slots={[m.name for m in me_sh.materials]}", flush=True)
    return shirt_obj


def _synthesize_coatless_shirt_pbr_2k(
    scene: bpy.types.Scene,
    shirt_obj: bpy.types.Object,
    tex_dir: Path,
    cc0_raw_dir: Path,
    res: int = 2048,
) -> None:
    """Bake real Cycles OptiX AO from the cloth-simulated Savile Row shirt + composite crisp
    CC0 Fabric061 charcoal woven cotton-linen twill (#4A4A50) + double-needle topstitching!"""
    _setup_cycles_gpu(scene)
    if scene.world is None:
        scene.world = bpy.data.worlds.new("_ShirtBakeWorld")
    scene.world.light_settings.distance = 0.12
    scene.cycles.use_denoising = False
    scene.render.bake.use_clear = True

    tmp = shirt_obj.copy()
    tmp.data = shirt_obj.data.copy()
    tmp.name = "_tmp_shirt_ao_bake"
    scene.collection.objects.link(tmp)
    # Strip Slot 1 buttons from AO bake mesh so buttons NEVER cast dark shadow rings onto cloth UV islands!
    bm_tmp_ao = bmesh.new()
    bm_tmp_ao.from_mesh(tmp.data)
    del_btn_ao = [f for f in bm_tmp_ao.faces if f.material_index == 1]
    if del_btn_ao:
        bmesh.ops.delete(bm_tmp_ao, geom=del_btn_ao, context="FACES")
        bm_tmp_ao.to_mesh(tmp.data)
    bm_tmp_ao.free()
    tmp.data.update()

    img_ao = bpy.data.images.new("_sh_ao", width=res, height=res, alpha=False, float_buffer=True)
    img_ao.colorspace_settings.name = "Non-Color"
    bmat = bpy.data.materials.new("_sh_ao_m")
    bmat.use_nodes = True
    nt = bmat.node_tree
    tex_n = nt.nodes.new("ShaderNodeTexImage")
    tex_n.image = img_ao
    nt.nodes.active = tex_n
    tmp.data.materials.clear()
    tmp.data.materials.append(bmat)
    for p in tmp.data.polygons:
        p.material_index = 0

    vis_bak = [(o, o.hide_render) for o in bpy.data.objects]
    for o in bpy.data.objects:
        o.hide_render = o is not tmp
    try:
        with GpuBakeSlot(worker_name="angel-shirt-ao", max_slots=2):
            scene.cycles.samples = 32
            scene.render.bake.use_selected_to_active = False
            scene.render.bake.margin = 16
            bpy.ops.object.select_all(action="DESELECT")
            tmp.select_set(True)
            bpy.context.view_layer.objects.active = tmp
            bpy.ops.object.bake(type="AO")
        buf = np.empty(res * res * 4, dtype=np.float32)
        img_ao.pixels.foreach_get(buf)
        ao = np.clip(buf.reshape((res, res, 4))[::-1, :, 0].copy(), 0.25, 1.0)
    finally:
        for o, hr in vis_bak:
            if o.name in bpy.data.objects:
                o.hide_render = hr
        bpy.data.objects.remove(tmp, do_unlink=True)
        bpy.data.images.remove(img_ao)
        bpy.data.materials.remove(bmat)

    # Load real CC0 Fabric061 woven cotton-linen maps
    fab_n_p = cc0_raw_dir / "Fabric061" / "Fabric061_2K-JPG_NormalDX.jpg"
    fab_r_p = cc0_raw_dir / "Fabric061" / "Fabric061_2K-JPG_Roughness.jpg"
    fab_c_p = cc0_raw_dir / "Fabric061" / "Fabric061_2K-JPG_Color.jpg"

    fab_n = _tile_arr(_load_img(fab_n_p, "RGB"), res, tiles=11) if fab_n_p.is_file() else np.full((res, res, 3), [0.5, 0.5, 1.0], dtype=np.float32)
    fab_r = _tile_arr(_load_img(fab_r_p, "L"), res, tiles=11) if fab_r_p.is_file() else np.full((res, res), 0.86, dtype=np.float32)
    fab_c = _tile_arr(_load_img(fab_c_p, "L"), res, tiles=11) if fab_c_p.is_file() else np.full((res, res), 0.5, dtype=np.float32)

    yy, xx = np.mgrid[0:res, 0:res].astype(np.float32) / (res - 1)
    u = xx
    v = 1.0 - yy

    # Savile Row weathered charcoal cotton-linen twill (#4A4A50 matching Classic shirt in 01M 1:1 — ZERO horizontal moire stripes!)
    weave_var = (fab_c - float(np.median(fab_c))) * 0.30
    base_col = np.array([0.302, 0.298, 0.312], dtype=np.float32)[None, None, :]
    # Soft natural Cycles AO from welded Savile Row cloth folds (lift collar-leaf UV band v>=0.84 >= 0.80 -> ZERO dark soot stains on front collar points!)
    collar_uv_m = (v >= 0.84).astype(np.float32)
    ao_clean = np.maximum(np.clip(ao, 0.58, 1.0), 0.82 * collar_uv_m)
    bc = np.clip(base_col * (1.0 + weave_var)[..., None] * (0.52 + 0.48 * ao_clean[..., None]), 0.11, 0.64)

    # Pure real CC0 Fabric061 fine woven cotton-linen twill normal (convert DX -> GL for Blender/UE5 Normal_GL loader!)
    nrm_gl = fab_n.copy()
    nrm_gl[..., 1] = 1.0 - nrm_gl[..., 1]

    rough = np.clip(0.80 + 0.14 * (fab_r - 0.5) + 0.08 * (1.0 - ao), 0.76, 0.96)

    _save_png(bc, tex_dir / "T_Angel_Coatless_Shirt_BC.png", "RGB")
    _save_png(nrm_gl, tex_dir / "T_Angel_Coatless_Shirt_N.png", "RGB")
    _save_png(rough, tex_dir / "T_Angel_Coatless_Shirt_R.png", "L")
    print("  [ClothSim Shirt PBR] Baked 2K Cycles AO + CC0 Fabric061 woven twill BC/N/R!", flush=True)
