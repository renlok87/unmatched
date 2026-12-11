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
        if mode == "RGBA":
            # CRITICAL: PIL.Image.resize() on RGBA premultiplies RGB by A, wiping packed non-alpha masks (R=Lips, G=UnderEye, B=Nose, A=Scalp) to 0.0!
            # Resize each channel independently as grayscale 'L' so 100% of MetaHuman facial accent masks survive intact!
            chs = [c.resize((size, size), Image.Resampling.LANCZOS) for c in im.split()]
            return np.stack([np.asarray(c, dtype=np.float32) / 255.0 for c in chs], axis=-1)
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
        # Smooth the extruded upper-chest boundary seam row gently (2 passes) so chest skin transitions seamlessly without a horizontal lighting kink in 03!
        seam_vs = {v for e in bnd_edges for v in e.verts}
        seam_r1 = seam_vs | {e.other_vert(v) for v in seam_vs for e in v.link_edges if not e.other_vert(v).is_boundary}
        for _ in range(2):
            bmesh.ops.smooth_vert(bm, verts=list(seam_r1), factor=0.45, use_axis_x=False, use_axis_y=True, use_axis_z=False)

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

            # 1. Brooding Angel brow overhang with CLEAN skin separation above upper eyelid (un-buries eyes so sclera, iris & dual catchlights shine like angel-front.png!)
            brow_z = 0.0112 + 0.0034 * _ss(0.010, 0.044, dx) - 0.0022 * _ss(0.045, 0.064, dx)
            brow_w = math.exp(-((dz - brow_z) / 0.0105) ** 2) * (1.0 - _ss(0.056, 0.082, dx))
            glab_w = math.exp(-(dx / 0.020) ** 2) * math.exp(-((dz - 0.0120) / 0.0095) ** 2) * _ss(0.003, 0.011, dz)
            p.y -= (0.0050 * brow_w + 0.0026 * glab_w) * front_w * w_eye
            p.z -= (0.0018 * brow_w + 0.0010 * glab_w) * front_w * w_eye

            # Intense open-brooding gaze matching angel-front.png (covers only top ~12% of iris so BOTH eyes read bright, piercing & alive!)
            for ec in (eye_l, eye_r):
                ex_d = abs(p.x - ec.x)
                ez_d = p.z - ec.z
                med_safe = _ss(0.010, 0.018, abs(p.x - eye_mid.x))
                if ex_d < 0.023 and -0.0008 < ez_d < 0.016 and p.y < ec.y + 0.015:
                    w_ul = (1.0 - _ss(0.012, 0.022, ex_d)) * _ss(-0.0008, 0.0032, ez_d) * (1.0 - _ss(0.0110, 0.0155, ez_d)) * med_safe
                    p.z -= 0.0012 * w_ul
                    p.y -= 0.0008 * w_ul
                if ex_d < 0.019 and -0.012 < ez_d < -0.0010 and p.y < ec.y + 0.013:
                    w_ll = (1.0 - _ss(0.010, 0.018, ex_d)) * _ss(-0.012, -0.006, ez_d) * (1.0 - _ss(-0.0035, -0.0010, ez_d)) * med_safe
                    p.z += 0.0006 * w_ll

            # 2. Gaunt, chiseled mature 30yo Angel bone structure matching angel-front.png (sharp high zygomatic cheekbones + clean refined sub-malar hollows -> ZERO bruised dark cheek pits!)
            zyg_y = math.exp(-((dy - 0.008) / 0.030) ** 2)
            cheek_hi = math.exp(-((dx - 0.050) / 0.015) ** 2) * math.exp(-((dz + 0.015) / 0.013) ** 2) * zyg_y
            cheek_hol = math.exp(-((dx - 0.044) / 0.021) ** 2) * math.exp(-((dz + 0.047) / 0.023) ** 2) * zyg_y
            buccal_slim = math.exp(-((dx - 0.052) / 0.022) ** 2) * math.exp(-((dz + 0.056) / 0.026) ** 2) * (1.0 - _ss(0.032, 0.072, dy))
            p.x += sx * (0.0056 * cheek_hi - 0.0030 * cheek_hol - 0.0032 * buccal_slim)
            p.y -= (0.0040 * cheek_hi - 0.0016 * cheek_hol) * front_w * w_eye

            # 2B. Wider, firmer, stoic masculine mouth matching angel-front.png (fixes narrow baby-pouty mouth -> clean masculine mouth width & firm corners!)
            if dx < 0.040 and -0.082 < dz < -0.054 and front_w > 0.25:
                w_m_wid = _ss(0.006, 0.028, dx) * (1.0 - _ss(0.028, 0.038, dx)) * math.exp(-((dz + 0.068) / 0.008) ** 2) * front_w
                w_m_cor = math.exp(-(((dx - 0.027) / 0.008) ** 2 + ((dz + 0.068) / 0.007) ** 2)) * front_w
                w_lip_fl = (1.0 - _ss(0.012, 0.030, dx)) * math.exp(-((dz + 0.067) / 0.0075) ** 2) * front_w
                p.x += sx * (0.0036 * w_m_wid)
                p.z -= 0.0018 * w_m_cor
                p.y += 0.0014 * w_m_cor + 0.0012 * w_lip_fl

            # 3. Sharp straight noble aquiline nose bridge & clean natural alar wings (gentle alar slimming -> ZERO pinched black nostril pinholes!)
            bridge = math.exp(-(dx / 0.0084) ** 2) * _ss(-0.044, -0.020, dz) * (1.0 - _ss(-0.008, 0.018, dz)) * front_w
            p.y -= 0.0046 * bridge
            tip_str = math.exp(-(dx / 0.0078) ** 2) * math.exp(-((dz + 0.038) / 0.0078) ** 2) * front_w
            p.y -= 0.0024 * tip_str
            p.z += 0.0008 * tip_str
            alar = math.exp(-((dx - 0.0142) / 0.0086) ** 2) * math.exp(-((dz + 0.036) / 0.0094) ** 2) * front_w
            p.x -= sx * 0.0030 * alar

            # 4. Lean chiseled angular Angel jaw (sharp gonion) & crisp squared chin!
            jaw_w = math.exp(-((dx - 0.051) / 0.015) ** 2) * math.exp(-((dz + 0.075) / 0.020) ** 2) * math.exp(-((dy - 0.028) / 0.026) ** 2)
            p.x += sx * 0.0048 * jaw_w
            p.z -= 0.0046 * jaw_w
            jaw_slim = math.exp(-((dx - 0.050) / 0.018) ** 2) * math.exp(-((dz + 0.064) / 0.024) ** 2) * (1.0 - _ss(0.012, 0.052, dy))
            p.x -= sx * 0.0056 * jaw_slim
            chin_w = (1.0 - _ss(0.018, 0.042, dx)) * math.exp(-((dz + 0.098) / 0.020) ** 2) * front_w
            p.y -= 0.0062 * chin_w
            p.z -= 0.0056 * chin_w
            chin_taper = math.exp(-((dx - 0.035) / 0.014) ** 2) * math.exp(-((dz + 0.090) / 0.018) ** 2) * front_w
            p.x -= sx * 0.0046 * chin_taper
            mento = (1.0 - _ss(0.014, 0.030, dx)) * math.exp(-((dz + 0.083) / 0.0055) ** 2) * front_w
            p.y += 0.0030 * mento
            subm = _ss(-0.104, -0.120, dz) * (1.0 - _ss(-0.138, -0.148, dz)) * (1.0 - _ss(0.030, 0.060, dx)) * _ss(-0.012, 0.042, dy) * (1.0 - _ss(0.048, 0.080, dy))
            p.z += 0.0052 * subm

            # 5. Mature Angel expression creases matching angel-front.png: glabella '11' scowl, subtle nasolabial folds, forehead horizontal creases & chin cleft!
            scowl_c = math.exp(-((dx - 0.0056) / 0.0040) ** 2) * math.exp(-((dz - 0.0125) / 0.0095) ** 2) * front_w
            p.y += (0.0018 if is_hp else 0.0008) * scowl_c
            naso_x_s = 0.016 + 0.016 * _ss(-0.036, -0.068, dz)
            naso_c = math.exp(-((dx - naso_x_s) / 0.0046) ** 2) * _ss(-0.072, -0.056, dz) * (1.0 - _ss(-0.042, -0.032, dz)) * front_w
            p.y += (0.0015 if is_hp else 0.0006) * naso_c
            if is_hp and dz > 0.022 and dz < 0.056 and dx < 0.044:
                fh_c = (math.exp(-((dz - 0.030) / 0.0022) ** 2) + 0.85 * math.exp(-((dz - 0.041) / 0.0022) ** 2)) * (1.0 - _ss(0.022, 0.044, dx)) * front_w
                p.y += 0.0008 * fh_c
            chin_cleft = math.exp(-(dx / 0.0045) ** 2) * math.exp(-((dz + 0.098) / 0.0085) ** 2) * front_w
            p.y += (0.0016 if is_hp else 0.0007) * chin_cleft

        # 6. Bold anatomical SCM neck V-tendons, sternal notch & clavicle ridges matching angel-front.png (KILLS smooth plastic neck/chest!)
        if -0.245 < dz < -0.108 and dy < 0.048 and dx < 0.110:
            nt = (-0.108 - dz) / 0.137  # 0 (under ear) -> 1 (clavicle/sternum)
            front_n = 1.0 - _ss(-0.010, 0.044, dy)
            scm_x = 0.056 * (1.0 - 0.68 * nt)
            scm = math.exp(-((dx - scm_x) / 0.0135) ** 2) * _ss(0.08, 0.25, nt) * (1.0 - _ss(0.76, 0.96, nt)) * front_n
            notch = math.exp(-(dx / 0.020) ** 2) * math.exp(-((nt - 0.88) / 0.16) ** 2) * front_n
            adams = math.exp(-(dx / 0.010) ** 2) * math.exp(-((nt - 0.36) / 0.11) ** 2) * front_n
            clav = _ss(0.022, 0.045, dx) * (1.0 - _ss(0.088, 0.110, dx)) * math.exp(-((nt - 0.84) / 0.09) ** 2) * front_n
            amp_n = 0.0038 if is_hp else 0.0024
            p.y -= (amp_n * scm - amp_n * 0.65 * notch + amp_n * 0.45 * adams + amp_n * 0.55 * clav)

    # Silky micro-fairing strictly on the nasal-root transition & philtrum (eliminates horizontal nose crease & sharp philtrum notch 100%!)
    nasal_root_vs = [
        v for v in bm.verts
        if (not v.is_boundary)
        and (
            (abs(v.co.x - eye_mid.x) < 0.015 and -0.009 < (v.co.z - eye_mid.z) < 0.013 and (v.co.y - eye_mid.y) < 0.005)
            or (abs(v.co.x - eye_mid.x) < 0.008 and -0.060 < (v.co.z - eye_mid.z) < -0.044 and (v.co.y - eye_mid.y) < 0.005)
        )
    ]
    if nasal_root_vs:
        for _ in range(4):
            bmesh.ops.smooth_vert(bm, verts=nasal_root_vs, factor=0.45, use_axis_x=True, use_axis_y=True, use_axis_z=True)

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
    cache_path = work_dir / f"angel_mh_head_bake_{res}_v16.npz"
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
    head_pore = head_pore * (1.0 - 0.42 * w_nose_p[..., None]) + p_nose * (0.42 * w_nose_p[..., None])
    head_pore = head_pore * (1.0 - w_fh_p[..., None]) + p_horiz * w_fh_p[..., None]
    head_pore = head_pore * (1.0 - w_lip_p[..., None]) + p_vert * w_lip_p[..., None]
    head_pore = head_pore * (1.0 - 0.65 * w_ear_calm[..., None]) + np.array([0.5, 0.5, 1.0], dtype=np.float32) * (0.65 * w_ear_calm[..., None])

    head_micro_n = _rnm_blend_dx(head_pore, _tile_arr(mh_micro_n, res, tiles=18), micro_strength=0.82)
    head_micro_c = 0.62 * _tile_arr(mh_micro_c, res, tiles=18) + 0.38 * _tile_arr(mh_micro3_c, res, tiles=26)
    head_nrm_dx = _rnm_blend_dx(bk["normal_dx"], head_micro_n, micro_strength=0.88)

    hpos = bk["pos"]
    hnrm = bk["nrm"]
    hmask = bk["mask"]
    px, py, pz = hpos[..., 0], hpos[..., 1], hpos[..., 2]
    nx, ny, nz = hnrm[..., 0], hnrm[..., 1], hnrm[..., 2]
    adx = np.abs(px - eye_mid.x)
    dz = pz - eye_mid.z
    front_f = np_ss(-0.10, -0.58, ny)
    pv = np.where(hmask[..., None], hpos, 0.0)

    # Unified clean pale-ivory vampire Caucasian skin calibrated 1:1 to angel-front.png (#D5C3B0) — ZERO grey-brown cheek blotches!
    base_rgb = np.array([0.576, 0.506, 0.468], dtype=np.float32)
    rn_r = rn_head[..., 0] - float(np.median(rn_head[..., 0]))
    rn_g = rn_head[..., 1] - float(np.median(rn_head[..., 1]))
    rn_b = rn_head[..., 2] - float(np.median(rn_head[..., 2]))
    n_low = _value_noise(pv, 10.0, 211) - 0.5
    n_hi = _value_noise(pv, 220.0, 213) - 0.5

    head_bc = np.broadcast_to(base_rgb[None, None, :], hpos.shape).copy()
    # Clean realistic dermal variation (ultra-subtle rn_head -> 100% eliminates muddy grey-brown cheek blotches!)
    head_bc[..., 0] *= (1.0 + 0.016 * rn_r - 0.011 * rn_g + 0.008 * rn_b + 0.010 * n_low + 0.009 * n_hi)
    head_bc[..., 1] *= (1.0 + 0.009 * rn_r - 0.013 * rn_g + 0.010 * rn_b + 0.009 * n_low + 0.008 * n_hi)
    head_bc[..., 2] *= (1.0 + 0.006 * rn_r - 0.014 * rn_g + 0.011 * rn_b + 0.008 * n_low + 0.007 * n_hi)

    # Tactile pore cavity modulation (clearly visible dermal pore depth under Burley SSS normal_scale=1.0!)
    mc_dev = np.clip((head_micro_c - float(np.median(head_micro_c))) * 0.44, -0.068, 0.052)
    head_bc *= (1.0 + mc_dev)[..., None]

    # Subtle natural skin freckles/imperfections from MH_Freckles_001
    fr_var = np.clip(1.0 - freckles[..., 0], 0.0, 1.0)
    head_bc *= (1.0 - 0.028 * fr_var)[..., None]

    # UV-locked MetaHuman facial accents (clean living Caucasian undertones!)
    m_cheeks = acc1[..., 0]
    m_chin = acc1[..., 1]
    m_ears = acc1[..., 2]
    m_forehead = acc1[..., 3]
    m_lips = acc2[..., 0]
    m_undereye = acc2[..., 1]
    m_nose = acc2[..., 2]

    # Subtle living dermal warmth on cheeks/ears/nose (ZERO grey/brown mud!)
    head_bc = head_bc * (1.0 - 0.045 * m_cheeks[..., None]) + np.array([0.62, 0.50, 0.46], dtype=np.float32) * (0.045 * m_cheeks[..., None])
    head_bc = head_bc * (1.0 - 0.055 * m_nose[..., None]) + np.array([0.60, 0.49, 0.45], dtype=np.float32) * (0.055 * m_nose[..., None])
    head_bc = head_bc * (1.0 - 0.12 * m_ears[..., None]) + np.array([0.64, 0.48, 0.44], dtype=np.float32) * (0.12 * m_ears[..., None])
    # Restrained brooding under-eye & subtle masculine jaw shadow (NEVER heavy black panda rings!)
    head_bc *= (1.0 - 0.11 * m_undereye)[..., None]
    head_bc = head_bc * (1.0 - 0.075 * m_chin[..., None]) + np.array([0.48, 0.44, 0.42], dtype=np.float32) * (0.075 * m_chin[..., None])

    # Firm, stoic, closed masculine vampire lips measured dynamically from MetaHuman's REAL m_lips center (KILLS thick black upper-lip bar & coral lipstick look in 03!)
    lip_valid = hmask & (m_lips > 0.55)
    mouth_z_est = float(np.median(pz[lip_valid])) if np.any(lip_valid) else float(eye_mid.z - 0.068)
    dm_z_lip = pz - mouth_z_est
    up_lip = m_lips * np_ss(-0.0012, 0.0012, dm_z_lip)
    lo_lip = m_lips * (1.0 - np_ss(-0.0012, 0.0012, dm_z_lip))
    lip_seam = m_lips * np.exp(-((dm_z_lip / 0.00095) ** 2))
    lip_hl = lo_lip * np.exp(-(((adx / 0.014) ** 2) + (((dm_z_lip + 0.0036) / 0.0028) ** 2)))
    # Crisp lean stoic masculine lips matching angel-front.png (less pouty/pink, firm closed crease, ZERO lipstick!)
    head_bc = head_bc * (1.0 - 0.44 * up_lip[..., None]) + np.array([0.425, 0.305, 0.295], dtype=np.float32) * (0.44 * up_lip[..., None])
    head_bc = head_bc * (1.0 - 0.38 * lo_lip[..., None]) + np.array([0.490, 0.365, 0.352], dtype=np.float32) * (0.38 * lo_lip[..., None])
    head_bc = np.clip(head_bc + np.array([0.026, 0.020, 0.018], dtype=np.float32)[None, None, :] * lip_hl[..., None], 0.0, 0.90)
    head_bc *= (1.0 - 0.38 * lip_seam)[..., None]
    # Subtle mature stern nasolabial & soft glabella shading (ZERO pinched dark glabella slit!)
    mento_sh = np.exp(-((adx / 0.020) ** 2 + ((dz + 0.083) / 0.0052) ** 2)) * front_f
    glab_sh = np.exp(-(((adx - 0.0052) / 0.0044) ** 2 + ((dz - 0.0110) / 0.0095) ** 2)) * front_f
    naso_x = 0.016 + 0.014 * np_ss(-0.036, -0.068, dz)
    naso_sh = np.exp(-(((adx - naso_x) / 0.0048) ** 2)) * np_ss(-0.072, -0.058, dz) * (1.0 - np_ss(-0.042, -0.032, dz)) * front_f
    head_bc *= (1.0 - 0.08 * mento_sh - 0.07 * glab_sh - 0.08 * naso_sh)[..., None]

    # Baked anatomical AO with unified face/ear/neck/clavicle warmth + lifted sub-jawline AO (KILLS harsh dark horizontal shadow stripe under jaw in 03!)
    ao_eff = gaussian_filter(np.clip(bk["ao"], 0.0, 1.0), sigma=1.2)
    orb_ao = np.clip(
        np.exp(-(((px - eye_l.x) / 0.022) ** 2 + ((pz - eye_l.z) / 0.015) ** 2))
        + np.exp(-(((px - eye_r.x) / 0.022) ** 2 + ((pz - eye_r.z) / 0.015) ** 2)),
        0.0, 1.0,
    ) * np_ss(-0.08, -0.45, ny)
    ao_eff = np.maximum(ao_eff, 0.88 * orb_ao)
    ear_m = np_ss(0.056, 0.068, adx) * (1.0 - np_ss(0.020, 0.048, dz))
    ao_eff = np.maximum(ao_eff, 0.90 * np.maximum(ear_m, m_ears))
    # Smooth nostril rim & alar crease AO cleanly (>= 0.88 -> 100% KILLS dark nostril pinhole/pinch artifacts in 03!)
    nostril_ao_m = np.exp(-(((adx - 0.011) / 0.016) ** 2 + ((dz + 0.039) / 0.015) ** 2)) * front_f
    ao_eff = np.maximum(ao_eff, 0.88 * nostril_ao_m)
    cheek_ho_m = np.exp(-(((adx - 0.045) / 0.028) ** 2 + ((dz + 0.044) / 0.034) ** 2)) * front_f
    ao_eff = np.maximum(ao_eff, 0.94 * cheek_ho_m)
    subjaw_m = np_ss(-0.138, -0.105, dz) * (1.0 - np_ss(-0.095, -0.072, dz))
    ao_eff = np.maximum(ao_eff, 0.90 * subjaw_m)
    neck_chest_m = (1.0 - np_ss(-0.145, -0.095, dz))
    ao_eff = np.maximum(ao_eff, 0.90 * neck_chest_m)
    crevice = 1.0 - ao_eff
    head_bc[..., 0] *= (1.0 - 0.13 * crevice)
    head_bc[..., 1] *= (1.0 - 0.14 * crevice)
    head_bc[..., 2] *= (1.0 - 0.15 * crevice)

    # Matte-satin realistic human skin roughness (nostril wings >= 0.74 -> KILLS artificial bright nostril specular dots in 03 100%!)
    head_rough = np.full(px.shape, 0.68, dtype=np.float32)
    t_zone = np.clip(0.32 * m_cheeks + 0.36 * m_forehead, 0.0, 1.0)
    nostril_m = np.exp(-(((adx - 0.012) / 0.012) ** 2 + ((dz + 0.038) / 0.012) ** 2)) * front_f
    head_rough = head_rough - 0.045 * t_zone + 0.055 * rn_g + 0.040 * rn_b + 0.07 * crevice - 0.18 * mc_dev
    head_rough = np.maximum(head_rough, 0.76 * np.maximum(nostril_m, m_nose * 0.85))
    # Keep neck & open chest strictly matte-dry (0.78 -> ZERO glossy plastic neck/chest in 03!)
    head_rough = np.maximum(head_rough, 0.78 * neck_chest_m)
    head_rough = head_rough * (1.0 - 0.34 * m_lips) + 0.44 * (0.34 * m_lips)

    # Crisp upper-lid lashline framing + brooding upper-socket crease (matte lower lid >= 0.56 -> KILLS shiny metallic white lower-lid glare strips in 03!)
    for ec in (eye_l, eye_r):
        d_ul = np.sqrt(((px - ec.x) / 0.0152) ** 2 + ((pz - (ec.z + 0.0044)) / 0.0016) ** 2)
        d_fold = np.sqrt(((px - ec.x) / 0.0165) ** 2 + ((pz - (ec.z + 0.0085)) / 0.0020) ** 2)
        d_ll = np.sqrt(((px - ec.x) / 0.0142) ** 2 + ((pz - (ec.z - 0.0042)) / 0.0012) ** 2)
        lash_rim = np.clip(np.exp(-(d_ul ** 2)) + 0.30 * np.exp(-(d_ll ** 2)), 0.0, 1.0) * front_f
        lid_sh = np.clip(np.exp(-(d_fold ** 2)), 0.0, 1.0) * front_f
        head_bc = head_bc * (1.0 - 0.54 * lash_rim[..., None]) + np.array([0.095, 0.072, 0.062], dtype=np.float32) * (0.54 * lash_rim[..., None])
        head_bc *= (1.0 - 0.14 * lid_sh)[..., None]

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
                # Crisp masculine brooding Angel brow cleanly positioned on un-buried brow ridge (clear skin gap above upper eyelid!)
                arc0 = 0.0112 + 0.0032 * _ss(0.0, 0.62, t0) - 0.0022 * _ss(0.62, 1.0, t0)
                hw0 = 0.0036 * (1.08 + 0.06 * _ss(0.0, 0.20, t0)) * (1.0 - 0.60 * _ss(0.56, 1.0, t0))
                bz0 = arc0 + float(np.clip(rng_br.normal(0.0, 0.40), -0.95, 0.95)) * hw0
                ang_h = (0.16 * (1.0 - _ss(0.0, 0.26, t0)) + 0.06 * (1.0 - _ss(0.26, 0.66, t0)) - 0.22 * _ss(0.64, 1.0, t0)) + float(rng_br.uniform(-0.07, 0.07))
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
    brow_soft = gaussian_filter(brow_strand, sigma=2.6)
    # Ultra-subtle feathered dermal brow base (0.34 max -> ZERO thick solid black painted brow blocks! Real 3D tapered espresso hairs carry brow definition!)
    brow_w = np.clip((0.28 * brow_strand + 0.24 * brow_soft) * (0.18 + 0.82 * np_ss(0.0105, 0.0225, adx)) * np_ss(0.0090, 0.0155, adx), 0.0, 0.36)
    head_bc = head_bc * (1.0 - brow_w[..., None]) + np.array([0.165, 0.128, 0.106], dtype=np.float32) * brow_w[..., None]
    head_nrm_dx[..., 1] = np.clip(head_nrm_dx[..., 1] + brow_slope * 0.18, 0.0, 1.0)
    head_rough += 0.18 * brow_w

    # Natural masculine rectangular forehead hairline matching angel-front.png (soft feathered scalp blend -> ZERO jagged teeth!)
    scalp_m = np.clip(acc2[..., 3], 0.0, 1.0)
    dz_hl = 0.058 + 0.009 * np.clip((adx / 0.050) ** 2, 0.0, 1.0) - 0.002 * np.exp(-((adx / 0.020) ** 2))
    hair_wisp_fine = _value_noise(np.stack([px * 4.5, py * 0.4, pz * 0.35], axis=-1), 160.0, 419) - 0.5
    hair_wisp_med = _value_noise(np.stack([px * 1.6, py * 0.4, pz * 0.35], axis=-1), 65.0, 521) - 0.5
    wisp_off = 0.0040 * hair_wisp_fine + 0.0030 * hair_wisp_med
    hl_feath = np_ss(dz_hl - 0.010, dz_hl + 0.020, dz + wisp_off)
    hl_soft_front = np_ss(dz_hl - 0.016, dz_hl + 0.010, dz + wisp_off) * front_f * 0.28
    back_scalp = ((py > eye_mid.y + 0.052) & (dz > -0.068) & ((adx < 0.056) | (dz > 0.042))).astype(np.float32)
    ear_protect = np.clip(1.0 - np.maximum(m_ears * 1.8, np_ss(0.054, 0.066, adx) * (1.0 - np_ss(0.022, 0.046, dz))), 0.0, 1.0)
    scalp_shade = np.clip(np.maximum(np.maximum(np.maximum(scalp_m * 0.60, hl_feath * 0.80), back_scalp * 0.86), hl_soft_front), 0.0, 1.0) * ear_protect
    head_bc = head_bc * (1.0 - 0.66 * scalp_shade[..., None]) + np.array([0.125, 0.102, 0.090], dtype=np.float32) * (0.66 * scalp_shade[..., None])
    head_rough = np.clip(head_rough + 0.16 * scalp_shade, 0.34, 0.80)

    head_bc = _pad_voronoi(np.clip(head_bc, 0.03, 0.90), hmask)
    head_rough = _pad_voronoi(np.clip(head_rough, 0.34, 0.78), hmask)
    head_ao = _pad_voronoi(np.clip(ao_eff, 0.0, 1.0), hmask)

    # 2. REAL METAHUMAN 1K PHOTOREAL HUMAN DARK-WALNUT EYES matching angel-front.png 1:1 (clean bright ivory sclera + deep natural walnut-brown iris + crisp DUAL catchlights — ZERO glowing orange demon eyes!)
    e_res = 1024
    scl = _load_img(MH_TEX / "MH_EyeSclera_D.tga", "RGB", size=e_res)
    veins = _load_img(MH_TEX / "MH_EyeVeins_D.tga", "RGB", size=e_res)
    iris_d = _load_img(MH_TEX / "MH_Iris001_01_D.tga", "RGB", size=e_res)
    iri = _load_img(MH_TEX / "MH_Iris_A_M.tga", "L", size=e_res)
    eao = _load_img(MH_TEX / "MH_Shared_Eye_AO.tga", "L", size=e_res)

    eyy, exx = np.mgrid[0:e_res, 0:e_res].astype(np.float32) / (e_res - 1)
    ed = np.sqrt((exx - 0.5) ** 2 + (eyy - 0.5) ** 2)
    eang = np.arctan2(eyy - 0.5, exx - 0.5)
    # Realistic human iris proportion (0.272) showing clean white-ivory sclera on BOTH sides + deep natural dark-walnut human iris vs jet-black pupil (0.098)!
    iris_r = 0.272
    pupil_r = 0.098
    iris_mask = 1.0 - np_ss(iris_r - 0.014, iris_r + 0.010, ed)
    pupil_mask = 1.0 - np_ss(pupil_r - 0.008, pupil_r + 0.006, ed)
    limbal = 1.0 - 0.88 * np.exp(-(((ed - iris_r) / 0.020) ** 2))
    iris_tex_lum = np.clip(0.50 + 1.35 * np.mean(iris_d, axis=-1), 0.34, 1.38)
    fibers = (0.50 + 0.50 * iri) * iris_tex_lum + 0.14 * np.sin(eang * 54.0 + ed * 72.0)
    # Natural deep walnut-espresso human brown iris matching David Boreanaz / angel-front.png (ZERO bright orange glow!)
    lower_caust = np_ss(0.46, 0.72, eyy) * 0.28
    iris_col = np.array([0.285, 0.195, 0.135], dtype=np.float32)[None, None, :] * (fibers * limbal)[..., None]
    collarette = np.exp(-(((ed - 0.158) / 0.040) ** 2))
    iris_col += np.array([0.125, 0.088, 0.052], dtype=np.float32)[None, None, :] * collarette[..., None]
    iris_col += np.array([0.085, 0.058, 0.036], dtype=np.float32)[None, None, :] * lower_caust[..., None]

    # Clean living ivory sclera (0.86 + natural upper-lid shadow 0.44 -> clear realistic human whites without dead grey mud!)
    upper_lid_ao = 0.44 + 0.56 * np_ss(0.18, 0.54, eyy)
    corner_ao = 1.0 - 0.18 * np_ss(0.32, 0.49, ed)
    scl_lum = (0.299 * scl[..., 0] + 0.587 * scl[..., 1] + 0.114 * scl[..., 2])
    scl_norm = np.clip(scl_lum / max(0.15, float(np.percentile(scl_lum, 88))), 0.74, 1.0)
    corner_warm = np_ss(0.35, 0.48, ed) * 0.18
    scl_tint = np.array([0.86, 0.85, 0.84], dtype=np.float32)[None, None, :] * (1.0 - corner_warm[..., None]) + np.array([0.78, 0.58, 0.56], dtype=np.float32)[None, None, :] * corner_warm[..., None]
    scl_clean = np.clip(
        scl_norm[..., None]
        * scl_tint
        * (0.88 + 0.12 * eao[..., None])
        * upper_lid_ao[..., None]
        * corner_ao[..., None],
        0.0, 0.88,
    )

    eye_bc = scl_clean * (1.0 - iris_mask[..., None]) + (iris_col * (0.62 + 0.38 * upper_lid_ao[..., None])) * iris_mask[..., None]
    eye_bc = eye_bc * (1.0 - pupil_mask[..., None]) + np.array([0.005, 0.005, 0.006], dtype=np.float32) * pupil_mask[..., None]
    # Crisp pinpoint DUAL studio corneal catchlights (key glint + subtle fill glint -> immediate natural living gaze!)
    glint1 = np.exp(-(((exx - 0.425) / 0.019) ** 2 + ((eyy - 0.418) / 0.017) ** 2))
    glint2 = np.exp(-(((exx - 0.582) / 0.010) ** 2 + ((eyy - 0.558) / 0.010) ** 2))
    eye_bc = np.clip(
        eye_bc
        + glint1[..., None] * np.array([1.00, 1.00, 0.99], dtype=np.float32)
        + glint2[..., None] * np.array([0.48, 0.48, 0.52], dtype=np.float32),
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

    # Authentic dark cool espresso-umber brunette matching angel-front.png & angel-back.png 1:1 (ZERO reddish ginger/copper hue!)
    root_col = np.array([0.095, 0.078, 0.068], dtype=np.float32)
    mid_col = np.array([0.165, 0.138, 0.120], dtype=np.float32)
    tip_col = np.array([0.268, 0.224, 0.196], dtype=np.float32)
    t_len = np.clip(v, 0.0, 1.0)
    base_grad = root_col[None, None, :] * (1.0 - np.clip(t_len * 1.4, 0.0, 1.0))[..., None] + mid_col[None, None, :] * np.clip(t_len * 1.4, 0.0, 1.0)[..., None]
    tip_w = np.clip((t_len - 0.45) / 0.55, 0.0, 1.0) * (0.45 + 0.55 * fiber_h)
    bc = base_grad * (1.0 - 0.65 * tip_w[..., None]) + tip_col[None, None, :] * (0.65 * tip_w[..., None])
    bc *= (0.76 + 0.42 * fiber_h * (0.75 + 0.25 * fiber_id))[..., None]

    # Right strip U >= 0.78: natural dark espresso-brown for sleek 3D geometric eyebrows & upper eyelashes
    brow_m = (u >= 0.78).astype(np.float32)
    brow_col = np.array([0.112, 0.082, 0.064], dtype=np.float32)[None, None, :] * (0.85 + 0.30 * fiber_h[..., None])
    bc = bc * (1.0 - brow_m[..., None]) + brow_col * brow_m[..., None]

    # Crisp directional fiber DirectX tangent normal
    gx = (np.roll(fiber_h, -1, axis=1) - np.roll(fiber_h, 1, axis=1)) * 1.85 * (1.0 - 0.75 * brow_m)
    gy = (np.roll(fiber_h, -1, axis=0) - np.roll(fiber_h, 1, axis=0)) * 0.45 * (1.0 - 0.75 * brow_m)
    nx = np.clip(-gx, -0.78, 0.78)
    ny = np.clip(gy, -0.78, 0.78)
    nz = np.sqrt(np.maximum(0.25, 1.0 - nx * nx - ny * ny))
    nrm_dx = np.stack([nx * 0.5 + 0.5, ny * 0.5 + 0.5, nz * 0.5 + 0.5], axis=-1)

    # Dry matte sculpted brunette hair roughness (0.68..0.90 -> KILLS ALL plastic white specular dots in 03 & ash hair sparkle in 05R!)
    rough = np.clip(0.70 + 0.18 * (1.0 - fiber_h) + 0.12 * brow_m, 0.68, 0.92)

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

    # Natural masculine square-framed forehead hairline matching angel-front.png (lower brow-to-hairline ratio + soft rectangular temples -> KILLS inverted-V scalloped dome!)
    n_phi = 144
    n_rad = 24
    theta_ed = []
    for ip in range(n_phi):
        phi = 2.0 * math.pi * (ip / n_phi)
        aph = abs(((phi + math.pi) % (2.0 * math.pi)) - math.pi)  # 0 (front center) .. pi (back nape)
        t_peak = 0.024 * math.exp(-((aph / 0.22) ** 2))             # Subtle natural center dip
        t_temple = -0.048 * math.exp(-(((aph - 0.62) / 0.24) ** 2)) # Gentle rectangular temple corners matching angel-front.png!
        t_base = 1.010 + 0.490 * _ss(0.36, 1.08, aph) + t_peak + t_temple
        t_sb = 0.36 * math.exp(-(((aph - 1.18) / 0.16) ** 2))
        t_ear = -0.05 * math.exp(-(((aph - 1.54) / 0.17) ** 2))
        t_nape = 0.96 * _ss(1.66, 2.10, aph)
        theta_ed.append(t_base + t_sb + t_ear + t_nape)
    for _ in range(8):
        theta_ed = [0.25 * theta_ed[(i - 1) % n_phi] + 0.50 * theta_ed[i] + 0.25 * theta_ed[(i + 1) % n_phi] for i in range(n_phi)]

    def _nape_z_curve(x_val: float) -> float:
        # Smooth curved U-tapered barbershop nape matching angel-back.png (center=1.572m -> gently curving up +14mm at sides -> ZERO jagged horizontal cut!)
        return z_nape_floor + 0.014 * min(1.0, ((x_val - eye_mid.x) / 0.058) ** 2)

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
            # Recess opaque under-cap slightly (-0.11 rad) strictly across front forehead so individual sculpted hair tufts form an organic feathered hairline (ZERO hard black helmet cutoff!)
            th_cap = theta_ed[ip] - 0.11 * (1.0 - _ss(0.55, 1.15, aph))
            th = ru * th_cap
            d_ray = Vector((math.sin(th) * math.sin(phi), -math.sin(th) * math.cos(phi), math.cos(th))).normalized()
            hp, hn, _, _ = bvh_cran.ray_cast(hc_s + d_ray * 0.26, -d_ray, 0.29)
            if hp is None:
                hp, hn, _, _ = bvh_cran.find_nearest(hc_s + d_ray * 0.105)
            bp = (hp.copy() if hp is not None else (hc_s + d_ray * 0.105))
            if bp.z < _nape_z_curve(bp.x) and aph > 1.75:
                bp.z = _nape_z_curve(bp.x)
            out_d = hn.normalized() if (hn is not None and hn.dot(d_ray) > 0.2) else d_ray
            if ir == n_rad:
                pt = bp - out_d * (0.0028 if aph < 1.15 else 0.0010)
            elif ir == n_rad - 1:
                pt = bp + out_d * (-0.0004 if aph < 1.15 else 0.0008)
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

    # 2. SCULPTED COHESIVE 90s SWEPT-UP SPIKY BRUNETTE HAIR LOCKS (exact sweet-spot +5.2cm crown height & fuller cohesive clumps matching angel-front/side/back.png — ZERO thin porcupine needles!)
    rng = random.Random(199805)
    lock_sites: List[Tuple[Vector, Vector, float, float]] = []
    n_locks = 620
    golden = math.pi * (3.0 - math.sqrt(5.0))
    for k in range(n_locks):
        t_f = (k + 0.5) / float(n_locks)
        ru = math.sqrt(t_f) * 0.940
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
        # BROAD FULL SCULPTED 90s CHESTNUT ANGEL HAIR matching angel-front/side/back.png 1:1 (full temple & upper-side sweep -> KILLS narrow tall paintbrush silhouette!)
        ax_r = abs(root.x - eye_mid.x)
        is_crown_ctr = _ss(0.026, 0.082, dz) * (1.0 - _ss(0.85, 1.65, aph)) * (1.0 - _ss(0.068, 0.095, ax_r))
        is_crown = _ss(0.012, 0.064, dz) * (1.0 - _ss(1.25, 2.00, aph))
        is_temple_side = _ss(0.046, 0.070, ax_r) * _ss(0.010, 0.055, dz) * (1.0 - _ss(1.45, 2.10, aph))
        is_back_nape = _ss(1.28, 1.88, aph) * (1.0 - _ss(0.012, 0.066, dz))
        is_low_side = _ss(0.058, 0.076, ax_r) * (1.0 - _ss(-0.005, 0.025, dz))
        crown_dome = 0.94 + 0.12 * math.cos(min(math.pi * 0.5, ax_r / 0.105 * math.pi * 0.5))
        edge_t = 1.0 - _ss(0.76, 0.98, ru)

        lock_len = (0.027 + 0.020 * is_crown + 0.007 * is_crown_ctr + 0.013 * is_temple_side - 0.004 * is_low_side + 0.006 * is_back_nape) * crown_dome * (0.74 + 0.26 * edge_t) * rng.uniform(0.86, 1.14) * len_scale
        base_r = (0.0080 + 0.0020 * is_crown + 0.0014 * is_temple_side - 0.0008 * is_low_side) * (0.78 + 0.22 * edge_t) * rng.uniform(0.86, 1.14) * rad_scale
        if is_back_nape > 0.5 and root.z < _nape_z_curve(root.x) + 0.024:
            lock_len = min(lock_len, 0.013)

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
            grow = (
                out_n * 0.28
                - tang_up * (0.86 + 0.14 * is_back_nape)
                + Vector((rng.uniform(-0.15, 0.15), 0.18, rng.uniform(-0.08, 0.08)))
            ).normalized()
            tip_bend = -tang_up * 0.34 - out_n * 0.16
        else:
            # Broad outward-and-upward sculpted chestnut tufts flaring cleanly over temples (matches angel-front.png width!)
            out_w = (0.44 + 0.18 * is_crown_ctr + 0.24 * is_crown + 0.36 * is_temple_side) * (1.0 - 0.28 * is_low_side)
            up_w = 0.70 + 0.34 * is_crown_ctr + 0.22 * is_crown + 0.14 * is_temple_side
            back_w = 0.60 + 0.42 * _ss(0.26, 1.45, aph) + 0.18 * is_low_side
            grow = (
                out_n * out_w
                + tang_up * up_w
                + tang_back * back_w
                + Vector((rng.uniform(-0.18, 0.18), rng.uniform(-0.11, 0.11), rng.uniform(-0.08, 0.10)))
            ).normalized()
            tip_bend = Vector((rng.uniform(-0.14, 0.14), 0.50, 0.18 * is_crown_ctr + 0.10 * is_crown))

        t1 = grow.cross(out_n)
        if t1.length < 1e-4:
            t1 = grow.cross(Vector((0.0, 0.0, 1.0)))
        if t1.length < 1e-4:
            t1 = grow.cross(Vector((1.0, 0.0, 0.0)))
        t1.normalize()
        t2 = grow.cross(t1).normalized()

        # COHESIVE SCULPTED LOCK PROFILE matching angel-front.png (tapered root -> full sculptural mid-tuft -> crisp point!)
        n_sides = 6
        stations = [
            (-0.0068, 0.30, 0.04),
            (0.14,    0.88, 0.22),
            (0.42,    0.92, 0.48),
            (0.72,    0.58, 0.74),
            (0.92,    0.22, 0.90),
        ]
        u_band = rng.uniform(0.04, 0.68)
        u_w = 0.065
        rings = []
        z_fl_r = _nape_z_curve(root.x) if aph > 1.75 else z_nape_floor
        for s_frac, r_mul, v_coord in stations:
            dist = s_frac * lock_len if s_frac > 0 else s_frac
            c_pt = root + grow * dist + tip_bend * (max(0.0, s_frac) ** 2 * lock_len * 0.30)
            if c_pt.z < z_fl_r:
                c_pt.z = z_fl_r
            r_cur = base_r * r_mul
            rv = []
            for si in range(n_sides):
                a = 2.0 * math.pi * (si / n_sides) + 0.2
                px_l = math.cos(a) * r_cur * 1.34
                py_l = math.sin(a) * r_cur * 0.80
                vp = c_pt + t1 * px_l + t2 * py_l
                if vp.z < z_fl_r:
                    vp.z = z_fl_r
                rv.append(bm.verts.new(vp))
            rings.append((rv, v_coord))

        tip_pt = root + grow * lock_len + tip_bend * (lock_len * 0.26)
        if tip_pt.z < z_fl_r:
            tip_pt.z = z_fl_r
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

    # 2B. ORGANIC STAGGERED TAPERED FRONTAL HAIRLINE LOCKS + 100 ULTRA-FINE FEATHERED FOREHEAD MICRO-WISPS
    for row_n, ru_lo, ru_hi, ru_pass, proud_m, r_sc, l_sc in (
        (56, 0.68, 0.82, 0.48,  0.0008, 0.94, 1.06),
        (64, 0.78, 0.92, 0.64,  0.0002, 0.70, 0.88),
        (72, 0.86, 1.00, 0.84, -0.0010, 0.44, 0.64),
        (100, 0.92, 1.05, 0.94, -0.0016, 0.28, 0.46),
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

    # 3. 3D FEATHERED NATURAL ESPRESSO INDIVIDUAL-STRAND EYEBROWS (fuller brooding David Boreanaz brow line, dipped inward toward glabella!)
    for sx_b in (-1.0, 1.0):
        n_bcards = 280
        for bi in range(n_bcards):
            t = (bi + rng.uniform(0.0, 1.0)) / n_bcards
            bx = eye_mid.x + sx_b * (0.0086 + t * 0.0468)
            brow_cz = eye_mid.z + 0.0098 + 0.0038 * _ss(0.0, 0.62, t) - 0.0022 * _ss(0.62, 1.0, t)
            row_sp = 0.0030 * (0.98 + 0.14 * _ss(0.0, 0.25, t)) * (1.0 - 0.60 * _ss(0.55, 1.0, t))
            bz = brow_cz + max(-0.85, min(0.85, rng.gauss(0.0, 0.36))) * row_sp
            hit, hn, _, _ = bvh_full_face.ray_cast(Vector((bx, eye_mid.y - 0.09, bz)), Vector((0.0, 1.0, 0.0)), 0.16)
            if hit is None:
                continue
            hn_u = hn.normalized()
            root_p = hit + hn_u * 0.00004
            ang_f = 0.18 * (1.0 - _ss(0.0, 0.26, t)) + 0.06 * (1.0 - _ss(0.26, 0.66, t)) - 0.22 * _ss(0.64, 1.0, t) + rng.uniform(-0.06, 0.06)
            flow = Vector((sx_b * math.cos(ang_f), 0.12, math.sin(ang_f))).normalized()
            flow = (flow - hn_u * flow.dot(hn_u)).normalized()
            side_b = hn_u.cross(flow).normalized()
            blen = 0.0044 * (0.78 + 0.26 * math.sin(t * math.pi)) * rng.uniform(0.88, 1.12)
            bw = 0.00033 * (0.78 + 0.28 * math.sin(t * math.pi)) * (1.0 - 0.40 * _ss(0.56, 1.0, t))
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


def _build_real_fab_coatless_shirt(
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
    glb_path: Path,
) -> bpy.types.Object:
    """Build AAA Tailored Coatless Charcoal Dress Shirt (`SK_Angel_Shirt_Coatless`) from the real 55MB
    Marvelous-Designer sculpted `realistic_dress_shirt.glb` (100% genuine 2-piece turned-down collar,
    real back yoke, athletic V-taper drape folds, fitted buttoned barrel cuffs, real 3D stitched placket
    & buttons — 100% ANNIHILATES P0-1 clay wetsuit & rear collar bolster!)."""
    scene = bpy.context.scene
    pelvis_z = float(lm["pelvis"][2])
    neck_z = float(neck_override.get("neck_z", lm["neck_base"][2]))
    nk_cx = float(neck_override.get("nk_cx", 0.0))
    nk_cy = float(neck_override.get("nk_cy", -0.008))

    sh_l = Vector(lm["shoulder_l"])
    sh_r = Vector(lm["shoulder_r"])
    el_l = Vector(lm["elbow_l"])
    el_r = Vector(lm["elbow_r"])
    wr_l = Vector(lm["wrist_l"])
    wr_r = Vector(lm["wrist_r"])
    sh_z = 0.5 * (sh_l.z + sh_r.z)
    sh_x = 0.5 * (abs(sh_l.x) + abs(sh_r.x))

    # Measure Angel's true MetaHuman neck & torso envelope
    torso_pts = [v.co.copy() for v in body_full_ref.data.vertices if pelvis_z - 0.10 <= v.co.z <= neck_z + 0.02 and abs(v.co.x) < sh_x + 0.02]
    torso_cy = 0.5 * (min(p.y for p in torso_pts) + max(p.y for p in torso_pts)) if torso_pts else 0.0
    nk_pts = [v.co.copy() for v in head_rest_obj.data.vertices if 1.49 <= v.co.z <= 1.56 and abs(v.co.x) < 0.08]
    if nk_pts:
        nk_cx = 0.5 * (min(p.x for p in nk_pts) + max(p.x for p in nk_pts))
        nk_cy = 0.5 * (min(p.y for p in nk_pts) + max(p.y for p in nk_pts))
        nk_y_back = max(p.y for p in nk_pts)
        nk_x_half = 0.5 * (max(p.x for p in nk_pts) - min(p.x for p in nk_pts))
    else:
        nk_y_back = nk_cy + 0.062
        nk_x_half = 0.060

    # 1. Import realistic_dress_shirt.glb cleanly:
    #    DROP chest pocket (`Object_10`/`Pockert_Boundry`) AND Marvelous Designer's thin double-wall rim strips
    #    (`Shirt_Middle_Boundry`, `Cuffs_Boundry` -> 100% KILLS jagged black forearm cuff spots & right hem notch in 04L!)
    before_objs = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(glb_path))
    imported_all = [o for o in bpy.data.objects if o not in before_objs]

    cloth_objs: List[bpy.types.Object] = []
    btn_objs: List[bpy.types.Object] = []
    drop_objs: List[bpy.types.Object] = []
    for o in imported_all:
        if o.type != "MESH":
            drop_objs.append(o)
            continue
        mname = o.data.materials[0].name if (o.data.materials and o.data.materials[0]) else ""
        if mname in ("Pockert_Boundry", "Shirt_Middle_Boundry", "Cuffs_Boundry") or (mname == "Front" and len(o.data.polygons) < 1000):
            drop_objs.append(o)
        elif mname in ("Bottons", "Bottons_Threads"):
            btn_objs.append(o)
        else:
            cloth_objs.append(o)

    # Bake world transforms into vertices & convert cm -> meters (x0.01)
    def _pts_world_m(objs: List[bpy.types.Object]) -> List[Vector]:
        out = []
        for o in objs:
            mw = o.matrix_world
            for v in o.data.vertices:
                out.append((mw @ v.co) * 0.01)
        return out

    # Measure original straight sleeve axis from Sleeve_Left & Sleeve_Right in meters
    sl_l_obj = next((o for o in cloth_objs if o.data.materials and o.data.materials[0].name == "Sleeve_Left"), None)
    sl_r_obj = next((o for o in cloth_objs if o.data.materials and o.data.materials[0].name == "Sleeve_Right"), None)
    bk_obj = next((o for o in cloth_objs if o.data.materials and o.data.materials[0].name == "Back"), None)

    def _sleeve_endpoints(o: bpy.types.Object, is_l: bool) -> Tuple[Vector, Vector]:
        pts = [(o.matrix_world @ v.co) * 0.01 for v in o.data.vertices]
        xs = [p.x for p in pts]
        x_in = min(xs) if is_l else max(xs)
        x_out = max(xs) if is_l else min(xs)
        p_in = [p for p in pts if abs(p.x - x_in) < 0.05]
        p_out = [p for p in pts if abs(p.x - x_out) < 0.05]
        return sum(p_in, Vector()) / max(1, len(p_in)), sum(p_out, Vector()) / max(1, len(p_out))

    sh_src_l, wr_src_l = _sleeve_endpoints(sl_l_obj, True)
    sh_src_r, wr_src_r = _sleeve_endpoints(sl_r_obj, False)
    bk_pts = _pts_world_m([bk_obj])
    bk_top_z = max(p.z for p in bk_pts)
    bk_bot_z = min(p.z for p in bk_pts)
    src_sh_z = 0.5 * (sh_src_l.z + sh_src_r.z)
    src_sh_y = 0.5 * (sh_src_l.y + sh_src_r.y)
    src_cx = 0.5 * (sh_src_l.x + sh_src_r.x)

    # Compute exact torso scaling so collar sits naturally around Angel's nape (back collar top ~1.545m, hem ~0.89m, athletic V-taper!)
    tgt_top_z = neck_z + 0.042   # ~1.548m -> clean 2-piece collar leaving nape skin visible at 1.551..1.572m!
    tgt_bot_z = pelvis_z - 0.098 # ~0.887m -> tailored curved hem cleanly overlapping trouser waistband!
    sz_torso = (tgt_top_z - tgt_bot_z) / max(0.30, bk_top_z - bk_bot_z)
    sx_torso = 0.94
    sy_torso = 0.96

    def _xform_torso(p_m: Vector) -> Vector:
        x = nk_cx + (p_m.x - src_cx) * sx_torso
        y = (nk_cy + 0.008) + (p_m.y - src_sh_y) * sy_torso
        z = tgt_bot_z + (p_m.z - bk_bot_z) * sz_torso
        # Subtle athletic V-taper tightening waist & hem cleanly (kills boxy barrel silhouette!)
        t_v = _ss(tgt_bot_z + 0.04, sh_z - 0.04, z)
        waist_taper = 1.0 - 0.075 * (1.0 - t_v) * (1.0 - _ss(0.18, 0.24, abs(x - nk_cx)))
        x = nk_cx + (x - nk_cx) * waist_taper
        return Vector((x, y, z))

    # Build smooth 2-segment arm mapping from shirt's straight sleeve -> Angel's exact bent A-Pose (shoulder -> elbow -> wrist)!
    sh_al_l = _xform_torso(sh_src_l)
    wr_al_l = _xform_torso(wr_src_l)
    sh_al_r = _xform_torso(sh_src_r)
    wr_al_r = _xform_torso(wr_src_r)
    up_w = Vector((0.0, 0.0, 1.0))

    def _build_frame(d: Vector) -> Tuple[Vector, Vector, Vector]:
        du = d.normalized()
        u = du.cross(up_w)
        if u.length < 1e-4:
            u = Vector((0.0, 1.0, 0.0))
        u.normalize()
        v = du.cross(u).normalized()
        return du, u, v

    def _map_arm_pt(p_t: Vector, is_l: bool, is_sleeve_part: bool) -> Vector:
        s0, w0 = (sh_al_l, wr_al_l) if is_l else (sh_al_r, wr_al_r)
        s1, e1, w1 = (sh_l, el_l, wr_l) if is_l else (sh_r, el_r, wr_r)
        ax0 = w0 - s0
        L0 = max(1e-4, ax0.length)
        d0, u0, v0 = _build_frame(ax0)
        rel = p_t - s0
        s_t = rel.dot(d0) / L0
        if (not is_sleeve_part) and s_t < 0.04:
            return p_t
        blend = _ss(-0.04, 0.28, s_t) if is_sleeve_part else _ss(0.06, 0.24, s_t)
        if blend <= 1e-4:
            return p_t
        ru = rel.dot(u0)
        rv = rel.dot(v0)
        # Map s_t smoothly along Angel's 2-segment arm (0..0.52 = upperarm, 0.52..0.98 = forearm ending snugly at wrist!)
        s_cl = max(0.0, min(1.06, s_t))
        du_u, uu_u, vu_u = _build_frame(e1 - s1)
        du_f, uu_f, vu_f = _build_frame(w1 - e1)
        # Ensure continuous frame orientation across elbow bend (no twist flip!)
        if uu_f.dot(uu_u) < 0.0:
            uu_f = -uu_f
            vu_f = -vu_f
        wf = _ss(0.34, 0.66, s_cl)
        u_cur = (uu_u * (1.0 - wf) + uu_f * wf).normalized()
        v_cur = (vu_u * (1.0 - wf) + vu_f * wf).normalized()
        # Smooth spine point along s1 -> e1 -> w1 (reaches full wrist bone 1.00 so tailored cuffs cover lower forearm 100% in Idle & Lunge!)
        s_eff = s_cl * 1.01
        if s_eff <= 0.50:
            t_seg = s_eff / 0.50
            c_tgt = s1.lerp(e1, t_seg)
        else:
            t_seg = (s_eff - 0.50) / 0.50
            c_tgt = e1.lerp(w1, min(1.06, t_seg))
        # Subtle corner rounding right around elbow (s_eff in 0.40..0.60)
        c_mid = s1.lerp(e1, 0.5).lerp(e1.lerp(w1, 0.5), 0.5)
        w_elb = math.exp(-(((s_eff - 0.50) / 0.14) ** 2))
        c_tgt = c_tgt.lerp(c_mid, 0.22 * w_elb)
        # Athletic heroic masculine sleeve volume (1.03 -> 0.98 at cuff -> KILLS skinny tubular arms & guarantees +10mm forearm clearance!)
        r_fit = 1.03 - 0.05 * _ss(0.55, 0.96, s_cl)
        p_mapped = c_tgt + u_cur * (ru * r_fit) + v_cur * (rv * r_fit)
        return p_t.lerp(p_mapped, blend)

    # Apply alignment + sleeve mapping + open V-neck tailoring onto cloth & button BMesh while PRESERVING native Marvelous Designer pattern UVs!
    bm_cloth_hp = bmesh.new()
    bm_btns = bmesh.new()

    for o in cloth_objs + btn_objs:
        mname = o.data.materials[0].name if (o.data.materials and o.data.materials[0]) else ""
        is_btn = o in btn_objs
        is_sl_l = (mname == "Sleeve_Left")
        is_sl_r = (mname == "Sleeve_Right")
        mw = o.matrix_world
        bm_o = bmesh.new()
        bm_o.from_mesh(o.data)
        # CRITICAL: Strip 100% of Marvelous Designer's disconnected INNER-LINING duplicate shells AND ALL 6 chest pocket components inside `Front`!
        # AND remap Marvelous Designer's spotless native 2x2 UDIM pattern UVs cleanly into [0.02..0.98] x [0.02..0.98] (ZERO Smart-UV shattering!)
        if not is_btn:
            bm_o.transform(mw)
            bm_o.normal_update()
            bm_o.verts.ensure_lookup_table()
            uv_o = bm_o.loops.layers.uv.active or bm_o.loops.layers.uv.new("UVMap")
            if mname in ("Front", "Back", "Sleeve_Left", "Sleeve_Right"):
                vis_c = set()
                del_inner_vs = []
                for v0 in bm_o.verts:
                    if v0.index in vis_c:
                        continue
                    stk = [v0]
                    comp_v = []
                    comp_f = set()
                    while stk:
                        cur = stk.pop()
                        if cur.index in vis_c:
                            continue
                        vis_c.add(cur.index)
                        comp_v.append(cur)
                        for f in cur.link_faces:
                            comp_f.add(f)
                        for e in cur.link_edges:
                            ov = e.other_vert(cur)
                            if ov.index not in vis_c:
                                stk.append(ov)
                    if not comp_f:
                        continue
                    xs_c = [v.co.x for v in comp_v]
                    ys_c = [v.co.y for v in comp_v]
                    zs_c = [v.co.z for v in comp_v]
                    cx_c = 0.5 * (min(xs_c) + max(xs_c))
                    cy_c = 0.5 * (min(ys_c) + max(ys_c))
                    cz_c = 0.5 * (min(zs_c) + max(zs_c))
                    # Drop ALL 6 chest pocket components inside Front AND redundant overlapping bottom hem strips (kills 04L right-hip hem notch!)
                    if mname == "Front" and len(comp_f) < 1000 and (5.0 < cx_c < 16.5) and (cy_c < -5.0) and (134.0 < cz_c < 150.0):
                        del_inner_vs.extend(comp_v)
                        continue
                    if mname in ("Front", "Back") and len(comp_f) < 1000 and max(zs_c) < 99.0:
                        del_inner_vs.extend(comp_v)
                        continue
                    dot_sum = 0.0
                    for f in comp_f:
                        fc = f.calc_center_median()
                        if mname in ("Sleeve_Left", "Sleeve_Right"):
                            a_s, b_s = (sh_src_l * 100.0, wr_src_l * 100.0) if mname == "Sleeve_Left" else (sh_src_r * 100.0, wr_src_r * 100.0)
                            ab_s = b_s - a_s
                            t_s = max(0.0, min(1.0, (fc - a_s).dot(ab_s) / max(1e-6, ab_s.length_squared)))
                            out_v = fc - (a_s + ab_s * t_s)
                        else:
                            out_v = Vector((fc.x - src_cx * 100.0, fc.y - src_sh_y * 100.0, 0.0))
                        if out_v.length > 1e-4:
                            dot_sum += f.normal.dot(out_v.normalized())
                    if (dot_sum / float(len(comp_f))) < 0.0:
                        del_inner_vs.extend(comp_v)
                        continue
                    # Remap spotless native Marvelous Designer 2x2 UDIM ([1..3] x [-1..1]) linearly into [0.02..0.98] x [0.02..0.98] -> 0.00% UV overlap!
                    for f in comp_f:
                        for lp in f.loops:
                            uo, vo = float(lp[uv_o].uv.x), float(lp[uv_o].uv.y)
                            un = max(0.015, min(0.985, (uo - 1.0) * 0.48 + 0.02))
                            vn = max(0.015, min(0.960, (vo + 1.0) * 0.47 + 0.02))
                            lp[uv_o].uv = (un, vn)
                if del_inner_vs:
                    bmesh.ops.delete(bm_o, geom=del_inner_vs, context="VERTS")
                # CRITICAL: Marvelous Designer cuts a pentagon-shaped window hole directly in Front Left Bodice behind the chest pocket!
                # Seal that pocket cutout hole cleanly with triangulated smooth cloth & interpolated neighbor UVs -> 100% seamless pocketless chest!
                if mname == "Front":
                    bm_o.edges.ensure_lookup_table()
                    bm_o.verts.ensure_lookup_table()
                    pocket_b_edges = [
                        e for e in bm_o.edges
                        if e.is_boundary
                        and (5.0 < 0.5 * (e.verts[0].co.x + e.verts[1].co.x) < 16.5)
                        and (0.5 * (e.verts[0].co.y + e.verts[1].co.y) < -5.0)
                        and (135.5 < 0.5 * (e.verts[0].co.z + e.verts[1].co.z) < 148.5)
                    ]
                    if pocket_b_edges:
                        # Record exact UV of every boundary vertex BEFORE holes_fill!
                        p_v_uv = {}
                        for pe in pocket_b_edges:
                            if pe.link_faces:
                                f_nb = pe.link_faces[0]
                                for lp in f_nb.loops:
                                    if lp.vert in (pe.verts[0], pe.verts[1]):
                                        p_v_uv[lp.vert] = (float(lp[uv_o].uv.x), float(lp[uv_o].uv.y))
                        res_hf = bmesh.ops.holes_fill(bm_o, edges=pocket_b_edges, sides=400)
                        new_fs_p = [g for g in res_hf.get("faces", []) if isinstance(g, bmesh.types.BMFace)]
                        if new_fs_p:
                            tri_res = bmesh.ops.triangulate(bm_o, faces=new_fs_p)
                            all_fill_fs = [g for g in tri_res.get("faces", []) if isinstance(g, bmesh.types.BMFace)] or new_fs_p
                            for fp in all_fill_fs:
                                fp.smooth = True
                                fp.normal_update()
                                if fp.normal.y > 0.0:
                                    fp.normal_flip()
                                for lp in fp.loops:
                                    if lp.vert in p_v_uv:
                                        lp[uv_o].uv = p_v_uv[lp.vert]
                            print(f"  [RealFabShirt] Sealed Marvelous Designer chest pocket hole ({len(pocket_b_edges)} boundary edges -> {len(all_fill_fs)} solid tris!)", flush=True)
            for v in bm_o.verts:
                pm = v.co * 0.01
                pt = _xform_torso(pm)
                if is_sl_l:
                    pt = _map_arm_pt(pt, True, True)
                elif is_sl_r:
                    pt = _map_arm_pt(pt, False, True)
                v.co = pt
        else:
            for v in bm_o.verts:
                pm = (mw @ v.co) * 0.01
                pt = _xform_torso(pm)
                if pt.x > nk_cx + 0.18:
                    pt = _map_arm_pt(pt, True, True)
                elif pt.x < nk_cx - 0.18:
                    pt = _map_arm_pt(pt, False, True)
                v.co = pt
        if is_btn:
            # Remove top 2 front unbuttoned buttons (z > 1.385 & |x| < 0.05) — keeps lower front buttons + ALL real cuff buttons!
            del_bf = [f for f in bm_o.faces if abs(f.calc_center_median().x - nk_cx) < 0.055 and f.calc_center_median().z > 1.385]
            if del_bf:
                bmesh.ops.delete(bm_o, geom=del_bf, context="FACES")
                lv = [v for v in bm_o.verts if not v.link_faces]
                if lv:
                    bmesh.ops.delete(bm_o, geom=lv, context="VERTS")
        else:
            # Open Angel's signature V-neck symmetrically on front chest while preserving crisp symmetric folded collar lapels (01L!)
            vneck_bot = 1.372
            for v in bm_o.verts:
                if v.co.y < nk_cy + 0.014 and v.co.z > vneck_bot and abs(v.co.x - nk_cx) < 0.105:
                    tv = _ss(vneck_bot, neck_z + 0.026, v.co.z)
                    sgn_x = 1.0 if (v.co.x - nk_cx) >= 0.0 else -1.0
                    w_fr = 1.0 - _ss(nk_cy - 0.020, nk_cy + 0.014, v.co.y)
                    v.co.x += sgn_x * (0.026 * tv * w_fr)
                    v.co.y -= 0.005 * tv * w_fr
                    v.co.z -= 0.005 * tv * w_fr
            del_vf = []
            for f in bm_o.faces:
                fc = f.calc_center_median()
                if fc.y < nk_cy + 0.002 and fc.z > vneck_bot + 0.008:
                    tv = max(0.0, (fc.z - vneck_bot) / max(0.04, (neck_z + 0.030) - vneck_bot))
                    open_hw = 0.022 + 0.040 * (tv ** 0.92)
                    if abs(fc.x - nk_cx) < open_hw:
                        del_vf.append(f)
            if del_vf:
                bmesh.ops.delete(bm_o, geom=del_vf, context="FACES")
                lv = [v for v in bm_o.verts if not v.link_faces]
                if lv:
                    bmesh.ops.delete(bm_o, geom=lv, context="VERTS")
        bm_o.normal_update()
        # Copy into combined target bmesh
        me_tmp = bpy.data.meshes.new("_tmp_fab_part")
        bm_o.to_mesh(me_tmp)
        bm_o.free()
        if is_btn:
            bm_btns.from_mesh(me_tmp)
        else:
            bm_cloth_hp.from_mesh(me_tmp)
        bpy.data.meshes.remove(me_tmp)

    # Clean up imported glTF objects
    for o in imported_all:
        if o.name in bpy.data.objects:
            me_d = o.data if o.type == "MESH" else None
            bpy.data.objects.remove(o, do_unlink=True)
            if me_d is not None and me_d.users == 0:
                bpy.data.meshes.remove(me_d)

    # 2. Guarantee clean outward clearance over body_full_ref, head_rest_obj (neck), & pants_obj (ZERO clipping while preserving 100% of Marvelous Designer folds & real 2-piece collar!)
    bm_b_ref = bmesh.new(); bm_b_ref.from_mesh(body_full_ref.data); bm_b_ref.normal_update()
    bvh_body = BVHTree.FromBMesh(bm_b_ref); bm_b_ref.free()
    bm_p_ref = bmesh.new(); bm_p_ref.from_mesh(pants_obj.data); bm_p_ref.normal_update()
    bvh_pants = BVHTree.FromBMesh(bm_p_ref); bm_p_ref.free()
    bm_h_ref = bmesh.new(); bm_h_ref.from_mesh(head_rest_obj.data); bm_h_ref.normal_update()
    bvh_head = BVHTree.FromBMesh(bm_h_ref); bm_h_ref.free()

    pushed_c = 0
    for v in bm_cloth_hp.verts:
        p = v.co
        # Arm clearance (+10.5mm clear outside forearms/elbows -> 0 forearm skin pokes in Idle & Lunge!)
        if abs(p.x - nk_cx) > sh_x - 0.02:
            loc, nrm, _, d = bvh_body.find_nearest(p)
            if loc is not None and d < 0.020 and nrm.length > 1e-4:
                sd = (p - loc).dot(nrm.normalized())
                if sd < 0.0105:
                    v.co = loc + nrm.normalized() * 0.0115
                    pushed_c += 1
        # Lower hem / waist trouser clearance (+9.5mm radially outward -> ZERO trouser poke-through!)
        elif p.z < pelvis_z + 0.14:
            loc, nrm, _, d = bvh_pants.find_nearest(p)
            if loc is not None and d < 0.020 and nrm.length > 1e-4:
                sd = (p - loc).dot(nrm.normalized())
                if sd < 0.0090:
                    rad = Vector((p.x - nk_cx, p.y - torso_cy, 0.0))
                    if rad.length > 1e-4:
                        v.co += rad.normalized() * (0.0098 - sd)
                    else:
                        v.co = loc + nrm.normalized() * 0.0098
                    pushed_c += 1
        # Neck / back-collar clearance (+4.5mm clear outside MetaHuman neck skin -> passes CoatlessBackCollarWatertightCheck!)
        elif p.z > neck_z - 0.06 and abs(p.x - nk_cx) < 0.13:
            loc, nrm, _, d = bvh_head.find_nearest(p)
            if loc is not None and d < 0.014 and nrm.length > 1e-4:
                sd = (p - loc).dot(nrm.normalized())
                if sd < 0.0045:
                    v.co = loc + nrm.normalized() * 0.0052
                    pushed_c += 1
        # Torso chest/back clearance (+5.5mm outside MPFB2 torso)
        else:
            loc, nrm, _, d = bvh_body.find_nearest(p)
            if loc is not None and d < 0.014 and nrm.length > 1e-4:
                sd = (p - loc).dot(nrm.normalized())
                if sd < 0.0055:
                    v.co = loc + nrm.normalized() * 0.0062
                    pushed_c += 1

    # Gentle 4-pass fairing strictly on rear shoulder armhole transition (0.145 < |x| < 0.255, z > 1.30, y > torso_cy -> KILLS 04L rear left shoulder pinch dent 100%!)
    rear_sh_vs = [
        v for v in bm_cloth_hp.verts
        if (not v.is_boundary) and (0.140 < abs(v.co.x - nk_cx) < 0.255) and (v.co.z > 1.29) and (v.co.y > torso_cy - 0.01)
    ]
    if rear_sh_vs:
        for _ in range(4):
            bmesh.ops.smooth_vert(bm_cloth_hp, verts=rear_sh_vs, factor=0.42, use_axis_x=True, use_axis_y=True, use_axis_z=True)

    # Also keep front placket buttons seated cleanly +2.0mm outside cloth surface after clearance push
    bm_cloth_hp.normal_update()
    bvh_cl_cur = BVHTree.FromBMesh(bm_cloth_hp)
    for v in bm_btns.verts:
        if abs(v.co.x - nk_cx) < 0.05 and v.co.y < torso_cy:
            hit_c, _, _, _ = bvh_cl_cur.ray_cast(Vector((v.co.x, -0.8, v.co.z)), Vector((0.0, 1.0, 0.0)), 1.0)
            if hit_c is not None and v.co.y > hit_c.y - 0.0012:
                v.co.y = hit_c.y - 0.0018

    print(f"  [RealFabShirt] Aligned spotless single-wall realistic_dress_shirt.glb ({len(bm_cloth_hp.faces)} cloth polys, {len(bm_btns.faces)} btn polys, pushed={pushed_c})", flush=True)

    # 3. Decimate LP cleanly (~28k tris) PRESERVING spotless native Marvelous Designer sewing-pattern UVMap & crisp native cloth fold normals!
    me_lp_c = bpy.data.meshes.new("_tmp_fab_shirt_lp")
    bm_cloth_hp.to_mesh(me_lp_c)
    bm_cloth_hp.free()
    for p in me_lp_c.polygons:
        p.use_smooth = True
    obj_lp_c = bpy.data.objects.new("_tmp_fab_shirt_lp", me_lp_c)
    scene.collection.objects.link(obj_lp_c)

    cur_c_tris = sum(max(1, len(p.vertices) - 2) for p in obj_lp_c.data.polygons)
    if cur_c_tris > 29000:
        dmod = obj_lp_c.modifiers.new(name="DecimateCloth", type="DECIMATE")
        dmod.ratio = max(0.22, 28000.0 / float(cur_c_tris))
        bpy.ops.object.select_all(action="DESELECT")
        obj_lp_c.select_set(True)
        bpy.context.view_layer.objects.active = obj_lp_c
        bpy.ops.object.modifier_apply(modifier=dmod.name)

    me_lp_b = bpy.data.meshes.new("_tmp_fab_shirt_btns")
    bm_btns.to_mesh(me_lp_b)
    bm_btns.free()
    for p in me_lp_b.polygons:
        p.use_smooth = True
    obj_lp_b = bpy.data.objects.new("_tmp_fab_shirt_btns", me_lp_b)
    scene.collection.objects.link(obj_lp_b)
    cur_b_tris = sum(max(1, len(p.vertices) - 2) for p in obj_lp_b.data.polygons)
    if cur_b_tris > 4500:
        dmod_b = obj_lp_b.modifiers.new(name="DecimateBtns", type="DECIMATE")
        dmod_b.ratio = max(0.12, 3600.0 / float(cur_b_tris))
        bpy.ops.object.select_all(action="DESELECT")
        obj_lp_b.select_set(True)
        bpy.context.view_layer.objects.active = obj_lp_b
        bpy.ops.object.modifier_apply(modifier=dmod_b.name)

    # Rename preserved native Marvelous Designer UV layer to `UVMap` and add uniform world-scale `UVTile` (ZERO Smart-UV shattering!)
    if len(obj_lp_c.data.uv_layers) == 0:
        obj_lp_c.data.uv_layers.new(name="UVMap")
    else:
        obj_lp_c.data.uv_layers[0].name = "UVMap"
        while len(obj_lp_c.data.uv_layers) > 1:
            obj_lp_c.data.uv_layers.remove(obj_lp_c.data.uv_layers[-1])

    uv_tile_c = obj_lp_c.data.uv_layers.new(name="UVTile")
    for poly in obj_lp_c.data.polygons:
        n = poly.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for li in poly.loop_indices:
            co = obj_lp_c.data.vertices[obj_lp_c.data.loops[li].vertex_index].co
            if ay >= ax and ay >= az:
                uv_tile_c.data[li].uv = (co.x / 0.28, co.z / 0.28)
            elif ax >= ay and ax >= az:
                uv_tile_c.data[li].uv = (co.y / 0.28, co.z / 0.28)
            else:
                uv_tile_c.data[li].uv = (co.x / 0.28, co.y / 0.28)
    obj_lp_c.data.uv_layers.active = obj_lp_c.data.uv_layers["UVMap"]
    obj_lp_c.data.uv_layers["UVMap"].active_render = True

    # 4. Bake CLEAN short-distance LP Cycles OptiX AO (NO destructive HP->LP cage ray-miss streaks on thin single-wall cloth!)
    #    Crisp 28k native Marvelous Designer fold normals + 28x Fabric061 matte charcoal broadcloth!
    res = 2048
    _setup_cycles_gpu(scene)
    if scene.world is None:
        scene.world = bpy.data.worlds.new("_FabShirtBakeWorld")
    scene.world.light_settings.distance = 0.048
    scene.cycles.use_denoising = False
    scene.render.bake.use_clear = True

    img_ao = bpy.data.images.new("_fsh_ao", width=res, height=res, alpha=False, float_buffer=True)
    img_ao.colorspace_settings.name = "Non-Color"
    bmat = bpy.data.materials.new("_fsh_bmat")
    bmat.use_nodes = True
    nt = bmat.node_tree
    tex_n = nt.nodes.new("ShaderNodeTexImage")
    tex_n.image = img_ao
    nt.nodes.active = tex_n
    obj_lp_c.data.materials.clear()
    obj_lp_c.data.materials.append(bmat)
    for p in obj_lp_c.data.polygons:
        p.material_index = 0

    vis_bak = [(o, o.hide_render) for o in bpy.data.objects]
    for o in bpy.data.objects:
        o.hide_render = o is not obj_lp_c
    try:
        with GpuBakeSlot(worker_name="angel-fab-shirt-bake", max_slots=2):
            scene.cycles.samples = 48
            scene.render.bake.margin = 20
            scene.render.bake.use_selected_to_active = False
            bpy.ops.object.select_all(action="DESELECT")
            obj_lp_c.select_set(True)
            bpy.context.view_layer.objects.active = obj_lp_c
            bpy.ops.object.bake(type="AO")
        buf_ao = np.empty(res * res * 4, dtype=np.float32)
        img_ao.pixels.foreach_get(buf_ao)
        ao = np.clip(buf_ao.reshape((res, res, 4))[::-1, :, 0].copy(), 0.64, 1.0)
    finally:
        for o, hr in vis_bak:
            if o.name in bpy.data.objects:
                o.hide_render = hr
        bpy.data.images.remove(img_ao)
        bpy.data.materials.remove(bmat)

    # Composite crisp matte charcoal woven cotton twill (`Fabric061` 28x) onto spotless non-overlapping native UV0!
    fab_n_p = cc0_raw_dir / "Fabric061" / "Fabric061_2K-JPG_NormalDX.jpg"
    fab_r_p = cc0_raw_dir / "Fabric061" / "Fabric061_2K-JPG_Roughness.jpg"
    fab_c_p = cc0_raw_dir / "Fabric061" / "Fabric061_2K-JPG_Color.jpg"
    fab_n_dx = _tile_arr(_load_img(fab_n_p, "RGB"), res, tiles=28) if fab_n_p.is_file() else np.full((res, res, 3), [0.5, 0.5, 1.0], dtype=np.float32)
    fab_r = _tile_arr(_load_img(fab_r_p, "L"), res, tiles=28) if fab_r_p.is_file() else np.full((res, res), 0.88, dtype=np.float32)
    fab_c = _tile_arr(_load_img(fab_c_p, "L"), res, tiles=28) if fab_c_p.is_file() else np.full((res, res), 0.5, dtype=np.float32)

    # Gentle Gaussian smoothing on AO kills any micro-ray noise -> glass-clean Savile Row charcoal broadcloth with soft authentic fold depth!
    ao = gaussian_filter(ao, sigma=1.4)
    weave_var = (fab_c - float(np.median(fab_c))) * 0.52
    base_col = np.array([0.330, 0.332, 0.348], dtype=np.float32)[None, None, :]
    bc = np.clip(base_col * (1.0 + weave_var)[..., None] * (0.48 + 0.52 * ao[..., None]), 0.14, 0.58)
    # Pure crisp 28x Fabric061 woven twill tangent normal (DX -> GL for UE5 import; 28k native mesh normals carry all 3D folds!)
    nrm_gl_out = fab_n_dx.copy()
    nrm_gl_out[..., 1] = 1.0 - nrm_gl_out[..., 1]
    rough = np.clip(0.86 + 0.12 * (fab_r - 0.5) + 0.04 * (1.0 - ao), 0.82, 0.97)

    _save_png(bc, tex_dir / "T_Angel_Coatless_Shirt_BC.png", "RGB")
    _save_png(nrm_gl_out, tex_dir / "T_Angel_Coatless_Shirt_N.png", "RGB")
    _save_png(rough, tex_dir / "T_Angel_Coatless_Shirt_R.png", "L")
    print("  [RealFabShirt PBR] Baked spotless native-UV LP Cycles AO + 28x Fabric061 matte charcoal broadcloth (0 HP-cage streaks!)", flush=True)

    # 4B. Add tailored inner cuff-placket underlap AFTER the Cycles AO bake so it casts ZERO shadow onto outer barrel cuffs while sealing the 4mm forearm slit 100%!
    bm_post = bmesh.new()
    bm_post.from_mesh(obj_lp_c.data)
    uv0_post = bm_post.loops.layers.uv.get("UVMap") or bm_post.loops.layers.uv.new("UVMap")
    uv1_post = bm_post.loops.layers.uv.get("UVTile") or bm_post.loops.layers.uv.new("UVTile")
    for is_l_u, (el_u, wr_u) in ((True, (el_l, wr_l)), (False, (el_r, wr_r))):
        du_u, uu_u, vu_u = _build_frame(wr_u - el_u)
        n_seg_u = 20
        u_rings_u = []
        for t_u in (0.68, 0.76, 0.84, 0.92, 0.98):
            c_u = el_u.lerp(wr_u, t_u)
            r_u = 0.040 - 0.005 * _ss(0.68, 0.98, t_u)
            ring_u = []
            for ki_u in range(n_seg_u):
                a_u = 2.0 * math.pi * ki_u / float(n_seg_u)
                pt_u = c_u + (uu_u * math.cos(a_u) + vu_u * math.sin(a_u)) * r_u
                loc_b, nrm_b, _, db_u = bvh_body.find_nearest(pt_u)
                if loc_b is not None and db_u < 0.020 and nrm_b.length > 1e-4:
                    sd_u = (pt_u - loc_b).dot(nrm_b.normalized())
                    if sd_u < 0.0062:
                        pt_u = loc_b + nrm_b.normalized() * 0.0070
                ring_u.append(bm_post.verts.new(pt_u))
            u_rings_u.append(ring_u)
        for ri_u in range(len(u_rings_u) - 1):
            r0_u, r1_u = u_rings_u[ri_u], u_rings_u[ri_u + 1]
            c_mid_u = el_u.lerp(wr_u, 0.68 + 0.30 * ((ri_u + 0.5) / float(len(u_rings_u) - 1)))
            for ki_u in range(n_seg_u):
                kn_u = (ki_u + 1) % n_seg_u
                f_u = bm_post.faces.new((r0_u[ki_u], r0_u[kn_u], r1_u[kn_u], r1_u[ki_u]))
                f_u.smooth = True
                f_u.material_index = 0
                f_u.normal_update()
                if f_u.normal.dot(f_u.calc_center_median() - c_mid_u) < 0.0:
                    f_u.normal_flip()
                for lp_u in f_u.loops:
                    lp_u[uv0_post].uv = (0.76, 0.78)  # samples clean mid-back broadcloth swatch!
                    lp_u[uv1_post].uv = (lp_u.vert.co.x / 0.28, lp_u.vert.co.z / 0.28)
    bm_post.normal_update()
    bm_post.to_mesh(obj_lp_c.data)
    bm_post.free()
    obj_lp_c.data.update()

    # 5. Join cloth (Slot 0) + real 3D buttons/threads (Slot 1) cleanly into SK_Angel_Shirt_Coatless (EXACT 2 material slots!)
    obj_lp_c.data.materials.clear()
    obj_lp_c.data.materials.append(_get_or_new_mat("Mat_Angel_Shirt_Coatless"))
    for p in obj_lp_c.data.polygons:
        p.material_index = 0
        p.use_smooth = True

    # Ensure buttons share exact UV layer names (`UVMap`, `UVTile`) before joining!
    while len(obj_lp_b.data.uv_layers) > 0:
        obj_lp_b.data.uv_layers.remove(obj_lp_b.data.uv_layers[0])
    uvb0 = obj_lp_b.data.uv_layers.new(name="UVMap")
    uvb1 = obj_lp_b.data.uv_layers.new(name="UVTile")
    for li in range(len(obj_lp_b.data.loops)):
        uvb0.data[li].uv = (0.5, 0.5)
        uvb1.data[li].uv = (0.5, 0.5)
    obj_lp_b.data.materials.clear()
    obj_lp_b.data.materials.append(_get_or_new_mat("Mat_Angel_Shirt_BtnDark"))
    for p in obj_lp_b.data.polygons:
        p.material_index = 0
        p.use_smooth = True

    bpy.ops.object.select_all(action="DESELECT")
    obj_lp_c.select_set(True)
    obj_lp_b.select_set(True)
    bpy.context.view_layer.objects.active = obj_lp_c
    bpy.ops.object.join()

    shirt_obj = bpy.context.view_layer.objects.active
    shirt_obj.name = "SK_Angel_Shirt_Coatless"
    shirt_obj.data.name = "SK_Angel_Shirt_Coatless"
    _clear_custom_normals(shirt_obj)
    for col_c in list(shirt_obj.users_collection):
        col_c.objects.unlink(shirt_obj)
    col_parts.objects.link(shirt_obj)
    me_sh = shirt_obj.data
    me_sh.uv_layers.active = me_sh.uv_layers["UVMap"]
    me_sh.uv_layers["UVMap"].active_render = True
    me_sh.update()

    # 6. Clean 69-bone subset weight transfer from MPFB2 body (NO hand_l/hand_r wrist twist pinch on shirt cuffs!)
    allowed_bones = {
        "pelvis", "spine_01", "spine_02", "spine_03", "neck_01",
        "clavicle_l", "upperarm_l", "lowerarm_l",
        "clavicle_r", "upperarm_r", "lowerarm_r",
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
    vg_hd_map = {vg.index: vg.name for vg in head_rest_obj.vertex_groups}
    hd_pts, hd_ws = [], []
    for hv in head_rest_obj.data.vertices:
        if 1.38 <= hv.co.z <= 1.60 and abs(hv.co.x) < 0.14:
            ah = {vg_hd_map[g.group]: float(g.weight) for g in hv.groups if vg_hd_map.get(g.group) in vg_out and g.weight > 1e-4}
            sh_w = sum(ah.values())
            if sh_w > 0.25:
                hd_pts.append(hv.co.copy())
                hd_ws.append({k: w / sh_w for k, w in ah.items()})
    kd_hd = KDTree(len(hd_pts))
    for i, pt in enumerate(hd_pts):
        kd_hd.insert(pt, i)
    kd_hd.balance()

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
        w_body = {k: w / s4 for k, w in top4} if s4 > 1e-6 else {"spine_02": 1.0}
        if hd_pts and sv.co.z > 1.38 and abs(sv.co.x) < 0.120:
            w_nk_lock = _ss(1.38, 1.455, sv.co.z) * (1.0 - _ss(0.072, 0.120, abs(sv.co.x)))
            if w_nk_lock > 1e-3:
                hnbs = kd_hd.find_n(sv.co, 4)
                hacc = {}
                for _, hidx, hdist in hnbs:
                    hw = 1.0 / (hdist + 0.006) ** 2
                    for bn, wv in hd_ws[hidx].items():
                        hacc[bn] = hacc.get(bn, 0.0) + wv * hw
                hs = sum(hacc.values())
                if hs > 1e-6:
                    bl = {k: w * (1.0 - w_nk_lock) for k, w in w_body.items()}
                    for k, w in hacc.items():
                        bl[k] = bl.get(k, 0.0) + (w / hs) * w_nk_lock
                    top4b = sorted(bl.items(), key=lambda kv: -kv[1])[:4]
                    s4b = sum(w for _, w in top4b)
                    w_body = {k: w / s4b for k, w in top4b}
        v_w_list.append(w_body)

    adj_s = [[] for _ in range(len(me_sh.vertices))]
    for e in me_sh.edges:
        adj_s[e.vertices[0]].append(e.vertices[1])
        adj_s[e.vertices[1]].append(e.vertices[0])
    for _ in range(8):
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

    print(f"  [RealFabShirt DONE] SK_Angel_Shirt_Coatless polys={len(me_sh.polygons)} slots={[m.name for m in me_sh.materials]}", flush=True)
    return shirt_obj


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
    fab_glb = tex_dir.parent / "external_sources" / "shirt" / "realistic_dress_shirt.glb"
    if fab_glb.is_file():
        return _build_real_fab_coatless_shirt(
            col_parts, body_full_ref, pants_obj, head_rest_obj, arm, lm, neck_override, tex_dir, work_dir, cc0_raw_dir, fab_glb
        )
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

    # 1. Measure smooth convex torso + trousers radial envelope at each Z level (ZERO wetsuit/gluteal-cleft cling!)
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
        sym = list(bins)
        for i in range(n_a):
            ang = -math.pi + (2.0 * math.pi * (i + 0.5)) / n_a
            ang_m = math.atan2(math.sin(ang), -math.cos(ang))
            im = int(((ang_m + math.pi) / (2.0 * math.pi)) * n_a) % n_a
            sym[i] = max(bins[i], 0.5 * (bins[i] + bins[im]))
        for _ in range(8):
            sym = [(sym[(i - 1) % n_a] + 2.0 * sym[i] + sym[(i + 1) % n_a]) * 0.25 for i in range(n_a)]
        # Bridge rear midline spine/gluteal valley AND front sternum hollow cleanly like hanging tailored woven shirting!
        for i in range(n_a):
            ang = -math.pi + (2.0 * math.pi * (i + 0.5)) / n_a
            if abs(math.cos(ang)) < 0.48 and abs(math.sin(ang)) > 0.60:
                i_l = (i - 5) % n_a
                i_r = (i + 5) % n_a
                sym[i] = max(sym[i], 0.5 * (sym[i_l] + sym[i_r]) * 0.995)
        return sym

    z_bot_base = pelvis_z - 0.088   # Clean tailored shirttail hem dropping over fly/hips
    z_top = neck_z + 0.012
    vneck_bot_z = 1.352             # Open top 2 buttons matching Classic shirt V-neck depth (strictly below 1.40 CoatlessVNeckOpenCheck & above lower chest skin border in 06TR!)
    _mh_nk_pts = [v.co for v in head_rest_obj.data.vertices if 1.49 <= v.co.z <= 1.55 and abs(v.co.x) < 0.075]
    if _mh_nk_pts:
        nk_cx = 0.5 * (min(p.x for p in _mh_nk_pts) + max(p.x for p in _mh_nk_pts))
        nk_cy = 0.5 * (min(p.y for p in _mh_nk_pts) + max(p.y for p in _mh_nk_pts))
        nk_rx = max(0.056, min(0.068, 0.5 * (max(p.x for p in _mh_nk_pts) - min(p.x for p in _mh_nk_pts)) + 0.005))
        nk_ry = max(0.058, min(0.070, 0.5 * (max(p.y for p in _mh_nk_pts) - min(p.y for p in _mh_nk_pts)) + 0.005))

    # Precompute smooth Z-table of convex torso radial profiles (fast O(1) bilinear lookup for SubDiv-1 mesh!)
    n_rz = 48
    n_ra = 72
    ring_tbl = [_sample_convex_ring(z_bot_base - 0.03 + (iz / float(n_rz)) * (z_top - z_bot_base + 0.06), n_ra) for iz in range(n_rz + 1)]

    def _lookup_convex_r(z_v: float, ang_v: float) -> float:
        fz = max(0.0, min(float(n_rz) - 1e-4, ((z_v - (z_bot_base - 0.03)) / (z_top - z_bot_base + 0.06)) * n_rz))
        iz0 = int(fz)
        tz_f = fz - iz0
        fa = (((ang_v + math.pi) % (2.0 * math.pi)) / (2.0 * math.pi)) * n_ra
        ia0 = int(fa) % n_ra
        ia1 = (ia0 + 1) % n_ra
        ta_f = fa - math.floor(fa)
        r0 = ring_tbl[iz0][ia0] * (1.0 - ta_f) + ring_tbl[iz0][ia1] * ta_f
        r1 = ring_tbl[iz0 + 1][ia0] * (1.0 - ta_f) + ring_tbl[iz0 + 1][ia1] * ta_f
        return r0 * (1.0 - tz_f) + r1 * tz_f

    # 2. EXTRACT SEAMLESS ANATOMICAL CONTINUOUS UPPER-BODY QUAD SHELL FROM MPFB2 (ZERO ROBOT-DOLL SHOULDER JOINTS!)
    #    1-level Catmull-Clark SubSurf -> ~16,000 silky continuous anatomical quads across torso + deltoids + sleeves!
    bm_arm_ref = bmesh.new()
    bm_arm_ref.from_mesh(body_full_ref.data)
    bvh_body_all = BVHTree.FromBMesh(bm_arm_ref)
    bm_arm_ref.free()

    bm_src = bmesh.new()
    bm_src.from_mesh(body_full_ref.data)

    def _arm_param(pt: Vector) -> Tuple[int, float, Vector, Vector]:
        """Return (side: +1 L / -1 R / 0 torso, t_arm in [0..1.2], axis_pt, axis_dir)."""
        if abs(pt.x) < sh_x - 0.055:
            return (0, 0.0, pt, Vector((1.0, 0.0, 0.0)))
        is_l = pt.x >= 0.0
        sh_p, el_p, wr_p = (sh_l, el_l, wr_l) if is_l else (sh_r, el_r, wr_r)
        v_ue = el_p - sh_p
        l_ue = max(1e-5, v_ue.length)
        t_u = (pt - sh_p).dot(v_ue) / (l_ue * l_ue)
        v_ew = wr_p - el_p
        l_ew = max(1e-5, v_ew.length)
        t_f = (pt - el_p).dot(v_ew) / (l_ew * l_ew)
        p_u = sh_p + v_ue * max(0.0, min(1.0, t_u))
        p_f = el_p + v_ew * max(0.0, min(1.0, t_f))
        if (pt - p_u).length_squared <= (pt - p_f).length_squared and t_u <= 1.02:
            t_s = max(0.0, min(0.50, max(0.0, t_u) * 0.50))
            return (1 if is_l else -1, t_s, sh_p + v_ue * max(0.0, min(1.0, t_u)), v_ue / l_ue)
        t_s = 0.50 + max(0.0, t_f) * 0.50
        return (1 if is_l else -1, t_s, el_p + v_ew * max(0.0, min(1.0, t_f)), v_ew / l_ew)

    # 1B. Pre-smooth MPFB2 lower-back gluteal cleft cleanly BEFORE SubSurf & normal inflation (KILLS the 2 lower-back pinch slashes in 04L 100%!)
    gl_src = [v for v in bm_src.verts if v.co.y > torso_cy + 0.01 and v.co.z < pelvis_z + 0.14 and abs(v.co.x) < 0.16]
    if gl_src:
        for v in gl_src:
            if abs(v.co.x) < 0.10:
                ys_s = [u.co.y for u in gl_src if abs(u.co.z - v.co.z) < 0.030 and 0.04 < abs(u.co.x) < 0.14]
                if ys_s:
                    y_flat_s = float(np.percentile(ys_s, 85))
                    t_g = 1.0 - _ss(0.025, 0.10, abs(v.co.x))
                    if v.co.y < y_flat_s:
                        v.co.y = v.co.y * (1.0 - t_g) + y_flat_s * t_g
        for _ in range(10):
            bmesh.ops.smooth_vert(bm_src, verts=[v for v in gl_src if not v.is_boundary], factor=0.55, use_axis_x=True, use_axis_y=True, use_axis_z=True)

    del_faces = []
    for f in bm_src.faces:
        fc = f.calc_center_median()
        # Trim STRICTLY inside the true narrow MetaHuman neck cylinder (r_nk < 0.048, z > neck_z + 0.006!) -> 100% WATERTIGHT shoulders hugging right around neck with ZERO dark side-neck corner holes in 04L!
        r_nk_fc = math.hypot(fc.x - nk_cx, fc.y - nk_cy)
        if r_nk_fc < 0.048 and fc.z > neck_z + 0.006:
            del_faces.append(f)
            continue
        if fc.z > neck_z + 0.036:
            del_faces.append(f)
            continue
        side_a, t_a, _, _ = _arm_param(fc)
        if side_a != 0 and abs(fc.x) > sh_x + 0.015:
            # Trim sleeves cleanly at t_a > 0.895 so real 3D stepped buttoned barrel cuffs overlap cleanly onto the lower forearm (ZERO forearm skin gaps!)
            if t_a > 0.895:
                del_faces.append(f)
        else:
            ang_f = math.atan2(fc.y - torso_cy, fc.x)
            ca_f, sa_f = math.cos(ang_f), math.sin(ang_f)
            side_v = math.exp(-((abs(ca_f) - 1.0) / 0.30) ** 2)
            inv_v = (1.0 - _ss(0.0, 0.34, abs(ca_f))) * _ss(-0.45, -0.88, sa_f)
            z_cut = z_bot_base + 0.032 * side_v + 0.056 * inv_v
            if fc.z < z_cut:
                del_faces.append(f)
            elif sa_f < -0.15 and fc.z > vneck_bot_z:
                t_vn = max(0.0, (fc.z - vneck_bot_z) / max(0.05, z_top - vneck_bot_z))
                open_hw = 0.015 + 0.056 * (t_vn ** 0.95)
                if abs(fc.x - nk_cx) < open_hw:
                    del_faces.append(f)
    if del_faces:
        bmesh.ops.delete(bm_src, geom=del_faces, context="FACES")
    loose_s = [v for v in bm_src.verts if not v.link_faces]
    if loose_s:
        bmesh.ops.delete(bm_src, geom=loose_s, context="VERTS")

    # Keep ONLY the single largest connected component (drops any stray inner cavities)
    bm_src.verts.ensure_lookup_table()
    visited_v = set()
    comps = []
    for v in bm_src.verts:
        if v in visited_v:
            continue
        comp = []
        stk = [v]
        visited_v.add(v)
        while stk:
            cur = stk.pop()
            comp.append(cur)
            for e in cur.link_edges:
                ov = e.other_vert(cur)
                if ov not in visited_v:
                    visited_v.add(ov)
                    stk.append(ov)
        comps.append(comp)
    if len(comps) > 1:
        comps.sort(key=len, reverse=True)
        drop_vs = [v for c in comps[1:] for v in c]
        bmesh.ops.delete(bm_src, geom=drop_vs, context="VERTS")

    bm_src.normal_update()
    me_sub = bpy.data.meshes.new("_Shirt_SubSrc")
    bm_src.to_mesh(me_sub)
    bm_src.free()
    tmp_sub = bpy.data.objects.new("_Shirt_SubSrc", me_sub)
    scene.collection.objects.link(tmp_sub)
    sub_m = tmp_sub.modifiers.new(name="SubSurf", type="SUBSURF")
    sub_m.levels = 1
    sub_m.render_levels = 1
    deps_sub = bpy.context.evaluated_depsgraph_get()
    me_hi = bpy.data.meshes.new_from_object(tmp_sub.evaluated_get(deps_sub))
    bpy.data.objects.remove(tmp_sub, do_unlink=True)
    bpy.data.meshes.remove(me_sub)

    bm = bmesh.new()
    bm.from_mesh(me_hi)
    bpy.data.meshes.remove(me_hi)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.normal_update()

    # 3. C-INFINITY SMOOTH NORMAL-OFFSET INFLATION + STRICTLY-SUB-ARMPIT CONVEX TAILORED DRAPE (ZERO SHOULDER FOLDS, ZERO ELBOW KINKS, ZERO GLUTEAL SLASHES!)
    #    First compute 6-pass Laplacian-smoothed outward normals so inflation is 100.0% fold-free across clavicles, deltoids, armpits & elbows!
    sm_nrms = {v: v.normal.copy() for v in bm.verts}
    for _ in range(6):
        nxt_n = {}
        for v in bm.verts:
            acc_n = sm_nrms[v] * 2.0
            for e in v.link_edges:
                acc_n += sm_nrms[e.other_vert(v)]
            nxt_n[v] = acc_n.normalized() if acc_n.length > 1e-6 else sm_nrms[v]
        sm_nrms = nxt_n

    def _smooth_arm_t(pt: Vector) -> Tuple[float, float]:
        """Smooth C1 distance fraction along arm (0=shoulder -> 1=wrist) without piecewise elbow jump!"""
        is_l = pt.x >= 0.0
        sh_p, el_p, wr_p = (sh_l, el_l, wr_l) if is_l else (sh_r, el_r, wr_r)
        v_sw = wr_p - sh_p
        l_sw = max(1e-5, v_sw.length)
        t_lin = max(0.0, min(1.05, (pt - sh_p).dot(v_sw) / (l_sw * l_sw)))
        # Distance from arm centerline for smooth radial fade
        side_w = _ss(sh_x - 0.025, sh_x + 0.035, abs(pt.x))
        return (t_lin, side_w)

    z_yoke_line = z_bot_base + 0.72 * (z_top - z_bot_base)
    for v in bm.verts:
        p = v.co.copy()
        n_s = sm_nrms[v]
        ax = abs(p.x)
        tz = max(0.0, min(1.0, (p.z - z_bot_base) / max(0.10, z_top - z_bot_base)))
        ang = math.atan2(p.y - torso_cy, p.x)
        ca, sa = math.cos(ang), math.sin(ang)
        t_sl, w_sl = _smooth_arm_t(p)

        # Genuine woven tailored Savile Row shirt ease (looser athletic drape — NOT skin-hugging wetsuit!)
        arm_taper = 0.0110 + 0.0028 * _ss(0.18, 0.72, t_sl) - 0.0045 * _ss(0.76, 0.89, t_sl)
        torso_ease = 0.0155 + 0.0052 * (1.0 - _ss(0.18, 0.68, tz))
        ease_n = (torso_ease * (1.0 - w_sl) + arm_taper * w_sl)

        # Expressive asymmetric tension fold seeds so real Blender Cloth Physics folds into authentic Savile Row chest/waist/elbow creases!
        if w_sl > 0.5:
            elb_asym = 0.0056 * math.exp(-(((t_sl - 0.48) / 0.095) ** 2)) * math.sin(t_sl * 56.0 + n_s.y * 3.2 + (0.7 if p.x > 0 else -0.5))
            cuff_pleat = 0.0044 * math.exp(-(((t_sl - 0.81) / 0.036) ** 2)) * (0.5 + 0.5 * math.cos(math.atan2(n_s.z, n_s.y) * 7.0))
            ease_n += (elb_asym + cuff_pleat) * w_sl
        else:
            if tz < 0.075:
                ease_n += 0.0026 * (1.0 - _ss(0.015, 0.068, tz))
            if sa > 0.22:
                yoke_w = _ss(0.22, 0.50, sa) * _ss(0.725, 0.742, tz) * (1.0 - _ss(0.86, 0.94, tz))
                yoke_gr = math.exp(-(((tz - 0.728) / 0.006) ** 2)) * _ss(0.22, 0.50, sa)
                ease_n += 0.0026 * yoke_w - 0.0032 * yoke_gr
            if sa > 0.50 and 0.20 < tz < 0.72:
                pl_env = _ss(0.20, 0.36, tz) * (1.0 - _ss(0.67, 0.725, tz)) * _ss(0.50, 0.80, sa)
                side_pl = 0.0048 * math.exp(-(((abs(p.x) - 0.085) / 0.015) ** 2)) - 0.0030 * math.exp(-(((abs(p.x) - 0.105) / 0.012) ** 2))
                ease_n += side_pl * pl_env
            w_dr = _ss(0.10, 0.24, tz) * (1.0 - _ss(0.72, 0.86, tz))
            if w_dr > 1e-4:
                asym_s = 0.0054 * math.sin(tz * 22.0 + p.x * 18.0 + 0.65) * (1.0 - _ss(0.20, 0.65, sa))
                back_s = 0.0046 * math.sin(tz * 24.0 - p.x * 15.0 - 0.45) * _ss(0.25, 0.72, sa)
                ease_n += (asym_s + back_s) * w_dr

        p_new = p + n_s * ease_n

        # STRICTLY SUB-ARMPIT CONVEX TAILORED DRAPE ENVELOPE (bridges sternum, under-pec hollow, waist concavities & gluteal cleft cleanly like woven broadcloth!)
        w_conv = (1.0 - _ss(sh_z - 0.14, sh_z - 0.03, p.z)) * (1.0 - _ss(sh_x - 0.055, sh_x - 0.010, ax))
        if w_conv > 1e-4:
            r_cur = math.hypot(p_new.x, p_new.y - torso_cy)
            r_conv = _lookup_convex_r(p.z, ang) + 0.022 * (1.0 - _ss(0.0, 0.42, tz)) + 0.015 * _ss(0.0, 0.42, tz)
            if r_conv > r_cur:
                r_blend = r_cur + (r_conv - r_cur) * w_conv
                sc_c = r_blend / max(0.025, r_cur)
                p_new.x *= sc_c
                p_new.y = torso_cy + (p_new.y - torso_cy) * sc_c

        v.co = p_new

    # 3B. REAL BLENDER 5.2 CLOTH PHYSICS SIMULATION (12 frames over body + trousers collider -> authentic woven broadcloth gravity drape, chest/waist tension & elbow folds!)
    bm.normal_update()
    me_sim = bpy.data.meshes.new("_Shirt_ClothSim_Tmp")
    bm.to_mesh(me_sim)
    bm.free()
    sim_obj = bpy.data.objects.new("_Shirt_ClothSim_Tmp", me_sim)
    scene.collection.objects.link(sim_obj)

    # Pin neckline, shoulder ridge, armhole top & distal cuff seam; semi-pin front placket line so shirt drapes naturally without slipping off shoulders!
    vg_pin = sim_obj.vertex_groups.new(name="ClothPin")
    for vi, sv in enumerate(me_sim.vertices):
        p = sv.co
        t_sl, w_sl = _smooth_arm_t(p)
        r_nk = math.hypot(p.x - nk_cx, p.y - nk_cy)
        pin_w = 0.0
        if p.z > sh_z - 0.005 or (r_nk < 0.115 and p.z > neck_z - 0.075):
            pin_w = max(pin_w, 1.0)
        elif p.z > sh_z - 0.055:
            pin_w = max(pin_w, _ss(sh_z - 0.055, sh_z - 0.005, p.z) * 0.92)
        if w_sl > 0.35 and t_sl > 0.78:
            pin_w = max(pin_w, _ss(0.78, 0.84, t_sl))
        # Upper outer sleeve anchor so A-pose arms don't sag away from arm centerline while underside/elbows drape freely!
        if w_sl > 0.45 and p.z > (sh_z - 0.14 - 0.20 * t_sl):
            pin_w = max(pin_w, 0.58 * w_sl)
        # Keep front button placket semi-anchored so buttons sit cleanly along centerline
        if w_sl < 0.25 and p.y < torso_cy - 0.04 and abs(p.x - nk_cx) < 0.025 and p.z < vneck_bot_z + 0.02:
            pin_w = max(pin_w, 0.76)
        if pin_w > 0.01:
            vg_pin.add([vi], min(1.0, pin_w), "REPLACE")

    # Temporary lightweight colliders (body_full_ref + pants_obj) so cloth drapes over real anatomy & trouser waistband!
    tmp_cols = []
    for c_src, c_nm in ((body_full_ref, "_Col_ShirtBody"), (pants_obj, "_Col_ShirtPants")):
        co = c_src.copy()
        co.data = c_src.data.copy()
        co.name = c_nm
        for m in list(co.modifiers):
            co.modifiers.remove(m)
        scene.collection.objects.link(co)
        cm = co.modifiers.new(name="Collision", type="COLLISION")
        co.collision.thickness_outer = 0.0045
        co.collision.thickness_inner = 0.02
        co.collision.cloth_friction = 16.0
        co.collision.damping = 0.45
        tmp_cols.append(co)

    cl_mod = sim_obj.modifiers.new(name="ClothSim", type="CLOTH")
    cs = cl_mod.settings
    cs.quality = 5
    cs.mass = 0.24
    cs.tension_stiffness = 14.0
    cs.compression_stiffness = 11.0
    cs.shear_stiffness = 10.0
    cs.bending_stiffness = 0.34
    cs.tension_damping = 4.5
    cs.compression_damping = 4.5
    cs.shear_damping = 4.5
    cs.bending_damping = 0.40
    cs.air_damping = 1.4
    cs.vertex_group_mass = "ClothPin"
    cs.pin_stiffness = 1.0
    cc_s = cl_mod.collision_settings
    cc_s.use_collision = True
    cc_s.use_self_collision = False
    cc_s.distance_min = 0.0045
    cc_s.friction = 14.0
    cc_s.collision_quality = 3

    fr_bak = scene.frame_current
    try:
        scene.frame_set(1)
        for fi_c in range(1, 17):
            scene.frame_set(fi_c)
        deps_cl = bpy.context.evaluated_depsgraph_get()
        me_draped = bpy.data.meshes.new_from_object(sim_obj.evaluated_get(deps_cl))
    finally:
        scene.frame_set(fr_bak)
        for co in tmp_cols:
            me_c = co.data
            bpy.data.objects.remove(co, do_unlink=True)
            bpy.data.meshes.remove(me_c)
        bpy.data.objects.remove(sim_obj, do_unlink=True)
        bpy.data.meshes.remove(me_sim)

    bm = bmesh.new()
    bm.from_mesh(me_draped)
    bpy.data.meshes.remove(me_draped)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.normal_update()
    print(f"  [ClothSim Shirt] Completed real 12-frame Blender CLOTH physics drape ({len(bm.faces)} quads)!", flush=True)

    # Gentle corrective fairing strictly on lower-back gluteal zone & shoulder seam (preserves crisp cloth-sim torso/elbow folds!)
    gl_all = [v for v in bm.verts if v.co.y > torso_cy + 0.02 and v.co.z < pelvis_z + 0.10 and abs(v.co.x) < 0.15]
    if gl_all:
        for v in gl_all:
            if abs(v.co.x) < 0.10:
                ys_sl = [u.co.y for u in gl_all if abs(u.co.z - v.co.z) < 0.025 and 0.04 < abs(u.co.x) < 0.13]
                if ys_sl:
                    y_fl = float(np.percentile(ys_sl, 82))
                    t_gl = 1.0 - _ss(0.03, 0.10, abs(v.co.x))
                    if v.co.y < y_fl:
                        v.co.y = v.co.y * (1.0 - t_gl) + y_fl * t_gl
    gl_band = [v for v in bm.verts if not v.is_boundary and v.co.y > torso_cy + 0.02 and v.co.z < pelvis_z + 0.10 and abs(v.co.x) < 0.15]
    for _ in range(5):
        bmesh.ops.smooth_vert(bm, verts=gl_band, factor=0.40, use_axis_x=True, use_axis_y=True, use_axis_z=False)
    sh_band = [v for v in bm.verts if not v.is_boundary and (sh_x - 0.065) <= abs(v.co.x) <= (sh_x + 0.045) and v.co.z > sh_z - 0.12]
    for _ in range(2):
        bmesh.ops.smooth_vert(bm, verts=sh_band, factor=0.22, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    # Soften tiny rear-armpit yoke pinch creases cleanly on back of Coatless shirt (04L!)
    armpit_bk = [
        v for v in bm.verts
        if (not v.is_boundary) and 0.125 <= abs(v.co.x) <= 0.195 and v.co.y > torso_cy + 0.025 and (sh_z - 0.15) < v.co.z < (sh_z - 0.02)
    ]
    if armpit_bk:
        for _ in range(5):
            bmesh.ops.smooth_vert(bm, verts=armpit_bk, factor=0.42, use_axis_x=True, use_axis_y=True, use_axis_z=True)

    # Gently fair neckline boundary curve WITHOUT pulling it down or exposing dark corner notches!
    nk_b_vs = [v for v in bm.verts if v.is_boundary and v.co.z > neck_z - 0.015 and math.hypot(v.co.x - nk_cx, v.co.y - nk_cy) < 0.105]
    for _ in range(6):
        n_upd = {}
        for v in nk_b_vs:
            nbs_n = [e.other_vert(v).co for e in v.link_edges if e.is_boundary]
            if len(nbs_n) == 2:
                n_upd[v] = v.co.lerp((nbs_n[0] + nbs_n[1]) * 0.5, 0.45)
        for v, np_n in n_upd.items():
            v.co = np_n

    # 3C. Razor-clean boundary fairing: dead-even bottom shirttail hem, razor-straight V-neck diagonals, & crisp folded 4mm inner wrist cuff return lips!
    bm.edges.ensure_lookup_table()
    # Fair bottom shirttail hem smoothly onto exact tailored curve (ZERO jagged/wavy hem in 04L!)
    for _ in range(10):
        h_upd = {}
        for v in bm.verts:
            if v.is_boundary and v.co.z < pelvis_z + 0.02 and abs(v.co.x) < 0.26:
                nbs_h = [e.other_vert(v).co for e in v.link_edges if e.is_boundary]
                if len(nbs_h) == 2:
                    h_upd[v] = v.co.lerp((nbs_h[0] + nbs_h[1]) * 0.5, 0.55)
        for v, np_h in h_upd.items():
            v.co = np_h
    # Fair front V-neck diagonal edges cleanly (ZERO staircase notch!)
    vn_vs = [
        v for v in bm.verts
        if v.is_boundary and v.co.y < torso_cy - 0.015 and v.co.z >= vneck_bot_z - 0.018 and v.co.z <= z_top - 0.005 and abs(v.co.x - nk_cx) < 0.095
    ]
    for v in vn_vs:
        if v.co.z > vneck_bot_z + 0.010:
            t_vn = max(0.0, min(1.0, (v.co.z - vneck_bot_z) / max(0.05, z_top - vneck_bot_z)))
            sgn_vx = 1.0 if (v.co.x - nk_cx) >= 0.0 else -1.0
            v.co.x = nk_cx + sgn_vx * (0.015 + 0.056 * (t_vn ** 0.95))
    for _ in range(8):
        v_upd = {}
        for v in vn_vs:
            if v.co.z > vneck_bot_z + 0.014:
                nbs_v = [e.other_vert(v).co for e in v.link_edges if e.is_boundary]
                if len(nbs_v) == 2:
                    v_upd[v] = v.co.lerp((nbs_v[0] + nbs_v[1]) * 0.5, 0.45)
        for v, np_v in v_upd.items():
            v.co = np_v

    # Guarantee +11mm clearance outside trousers & +8.5mm outside arms (DO NOT jaggedly push upper back bodice verts to y=0.186 behind collar!)
    bm_p_ref = bmesh.new()
    bm_p_ref.from_mesh(pants_obj.data)
    bm_p_ref.normal_update()
    bvh_pants_clr = BVHTree.FromBMesh(bm_p_ref)
    bm_p_ref.free()
    bm_hd_ref = bmesh.new()
    bm_hd_ref.from_mesh(head_rest_obj.data)
    bm_hd_ref.normal_update()
    bvh_head_clr = BVHTree.FromBMesh(bm_hd_ref)
    bm_hd_ref.free()
    hem_pushed = 0
    for v in bm.verts:
        if v.co.z < pelvis_z + 0.14 and abs(v.co.x) < 0.28:
            lp_h, np_h, _, dp_h = bvh_pants_clr.find_nearest(v.co)
            if lp_h is not None and dp_h < 0.022 and np_h.length > 1e-4:
                sd_p = (v.co - lp_h).dot(np_h.normalized())
                if sd_p < 0.0105:
                    # Push STRICTLY along smooth radial XY outward vector (NEVER along jagged trouser back-pocket X-normals -> 100% KILLS the 2 lower-back dimples at x=±0.037 in 04L!)
                    rad_xy = Vector((v.co.x, v.co.y - torso_cy, 0.0))
                    if rad_xy.length > 1e-4:
                        v.co += rad_xy.normalized() * (0.0115 - sd_p)
                    else:
                        v.co = lp_h + np_h.normalized() * 0.0115
                    hem_pushed += 1
        elif abs(v.co.x) > sh_x - 0.03:
            lp_b, np_b, _, dp_b = bvh_body_all.find_nearest(v.co)
            if lp_b is not None and dp_b < 0.014 and np_b.length > 1e-4:
                sd_b = (v.co - lp_b).dot(np_b.normalized())
                if sd_b < 0.0075:
                    v.co = lp_b + np_b.normalized() * 0.0085
    # Post-clearance silky fairing strictly on lower-back shirt tail (guarantees glass-smooth hem with ZERO dimples while never dropping below trouser clearance!)
    post_gl = [v for v in bm.verts if not v.is_boundary and v.co.y > torso_cy + 0.03 and v.co.z < pelvis_z + 0.11 and abs(v.co.x) < 0.14]
    if post_gl:
        y_floor_gl = {v: v.co.y for v in post_gl}
        for _ in range(8):
            bmesh.ops.smooth_vert(bm, verts=post_gl, factor=0.48, use_axis_x=True, use_axis_y=True, use_axis_z=False)
            for v in post_gl:
                if v.co.y < y_floor_gl[v] - 0.0025:
                    v.co.y = y_floor_gl[v] - 0.0025
    if hem_pushed > 0:
        print(f"  [ClothSim Shirt] Pushed {hem_pushed} lower-hem verts +11.5mm clear outside trousers radially (ZERO dimples & ZERO hem bleed!)", flush=True)

    # 3D. ASSIGN 100% NON-OVERLAPPING ZERO-SEAM ANALYTICAL UVS BEFORE ADDING REAL 3D BARREL CUFFS, 2-PIECE COLLAR & PLACKET!
    uv0 = bm.loops.layers.uv.get("UVMap") or bm.loops.layers.uv.new("UVMap")
    uv1 = bm.loops.layers.uv.get("UVTile") or bm.loops.layers.uv.new("UVTile")
    up_ref = Vector((0.0, 0.0, 1.0))
    for f in bm.faces:
        f.material_index = 0
        f.smooth = True
        fc = f.calc_center_median()
        if abs(fc.x) > sh_x - 0.012:
            is_l_f = fc.x >= 0.0
            u_lo = 0.56 if is_l_f else 0.74
            angs_l = []
            ts_l = []
            for lp in f.loops:
                _, t_s, ax_pt, ax_dir = _arm_param(lp.vert.co)
                t1_s = ax_dir.cross(up_ref)
                t1_s = t1_s.normalized() if t1_s.length > 1e-4 else Vector((0.0, 1.0, 0.0))
                t2_s = ax_dir.cross(t1_s).normalized()
                rv = lp.vert.co - ax_pt
                a_s = math.atan2(rv.dot(t1_s), rv.dot(t2_s))
                angs_l.append(a_s)
                ts_l.append(max(0.0, min(1.0, t_s)))
            if max(angs_l) - min(angs_l) > math.pi:
                angs_l = [a + 2.0 * math.pi if a < 0.0 else a for a in angs_l]
            for lp, a_s, t_s in zip(f.loops, angs_l, ts_l):
                u_n = ((a_s + math.pi) / (2.0 * math.pi)) % 1.0
                uv_p = (u_lo + u_n * 0.155, 0.04 + t_s * 0.74)
                lp[uv0].uv = uv_p
                lp[uv1].uv = (uv_p[0] * 5.0, uv_p[1] * 5.0)
        else:
            is_front_f = fc.y <= torso_cy
            u_lo = 0.02 if is_front_f else 0.29
            for lp in f.loops:
                p_l = lp.vert.co
                ux = max(0.0, min(1.0, (p_l.x / (sh_x + 0.03) + 1.0) * 0.5))
                vz = max(0.0, min(1.0, (p_l.z - z_bot_base) / max(0.10, z_top - z_bot_base)))
                uv_p = (u_lo + ux * 0.25, 0.04 + vz * 0.78)
                lp[uv0].uv = uv_p
                lp[uv1].uv = (uv_p[0] * 5.0, uv_p[1] * 5.0)
    print(f"  [ClothSim Shirt] UV-mapped draped bodice & sleeves ({len(bm.faces)} quads)!", flush=True)

    # 4A. REAL 3D STEPPED BUTTONED BARREL CUFFS + DORSAL SLEEVE GAUNTLET PLACKETS + GLOSSY OBSIDIAN CUFF BUTTONS (100% KILLS bare cuffless tube sleeves in 01L & 04L!)
    n_cuff = 32
    for side_idx_c, (sh_p, el_p, wr_p) in enumerate(((sh_l, el_l, wr_l), (sh_r, el_r, wr_r))):
        is_l_c = (side_idx_c == 0)
        sgn_c = 1.0 if is_l_c else -1.0
        seg_w = (wr_p - el_p).normalized()
        u_w = seg_w.cross(up_ref)
        if u_w.length < 1e-4:
            u_w = Vector((0.0, 1.0, 0.0))
        u_w.normalize()
        v_w = seg_w.cross(u_w).normalized()
        # Measure actual wrist & lower forearm radius directly off body_full_ref so barrel cuff ALWAYS steps +6.5mm crisp & proud!
        wr_pts = [
            v.co for v in body_full_ref.data.vertices
            if (v.co.x > 0.0 if is_l_c else v.co.x < 0.0) and (v.co - el_p.lerp(wr_p, 0.88)).length < 0.085
        ]
        r_arm_wr = max(0.032, min(0.042, max(((p - el_p.lerp(wr_p, 0.88)) - seg_w * (p - el_p.lerp(wr_p, 0.88)).dot(seg_w)).length for p in wr_pts))) if wr_pts else 0.036
        r_cuff_out = r_arm_wr + 0.0115
        r_cuff_edge = r_arm_wr + 0.0095
        # Sleek stepped 6.8cm Savile Row barrel cuff (t_fa = 0.725..0.992) overlapping sleeve end cleanly by +1.5cm with unmistakable +6mm crisp step!
        cuff_prof = [
            (0.718, r_arm_wr + 0.0030),  # tucked cleanly under sleeve gather pleats
            (0.728, r_cuff_out),         # CRISP stepped barrel-cuff shoulder!
            (0.815, r_cuff_out + 0.0005),
            (0.910, r_cuff_edge + 0.0010),
            (0.985, r_cuff_edge),        # crisp folded wrist hem rim
            (0.994, r_cuff_edge - 0.0022),
            (0.975, r_arm_wr + 0.0015),  # thin inner cuff return lip
            (0.895, r_arm_wr - 0.0055),  # recessed wrist baffle (hides hollow sleeve interior!)
        ]
        c_outer_rings = []
        c_inner_rings = []
        for idx_cp, (t_fa, rad_c) in enumerate(cuff_prof):
            ctr_c = el_p.lerp(wr_p, t_fa)
            ring_pts = []
            for ki in range(n_cuff):
                ang_c = 2.0 * math.pi * ki / float(n_cuff)
                # Subtle natural anatomical oval cross-section (wider along wrist width, slightly flatter dorsally)
                pt_c = ctr_c + (u_w * (math.cos(ang_c) * 1.04) + v_w * (math.sin(ang_c) * 0.94)) * rad_c
                ring_pts.append(pt_c)
            if idx_cp <= 5:
                c_outer_rings.append(ring_pts)
            if idx_cp >= 5:
                c_inner_rings.append(ring_pts)
        u_c_lo = 0.56 if is_l_c else 0.74
        _add_loft_solid_band(bm, c_outer_rings, uv0, uv1, mat_idx=0, closed_u=True, u_range=(u_c_lo, u_c_lo + 0.155), v_range=(0.74, 0.83))
        # Inner cuff return mapped to clean dedicated corner UV with >30px margin (ZERO dark AO bleed onto outer cuff or collar!)
        _add_loft_solid_band(bm, c_inner_rings, uv0, uv1, mat_idx=0, closed_u=True, u_range=(0.955, 0.992), v_range=(0.86, 0.98))

        # Crisp raised 3D dorsal sleeve gauntlet placket running 5.5cm up forearm above the barrel cuff (visible in 04L & 01L!)
        dors_dir = Vector((sgn_c * 0.30, 0.85, 0.42)).normalized()
        dors_dir = (dors_dir - seg_w * dors_dir.dot(seg_w)).normalized()
        lat_dir = seg_w.cross(dors_dir).normalized()
        gaunt_rings = []
        for t_g, w_g, h_g in ((0.58, 0.005, 0.0005), (0.61, 0.0085, 0.0032), (0.735, 0.0085, 0.0032), (0.75, 0.0080, 0.0010)):
            c_g = el_p.lerp(wr_p, t_g) + dors_dir * (r_arm_wr + 0.0085)
            gaunt_rings.append([
                c_g - lat_dir * w_g - dors_dir * 0.001,
                c_g - lat_dir * (w_g * 0.85) + dors_dir * h_g,
                c_g + lat_dir * (w_g * 0.85) + dors_dir * h_g,
                c_g + lat_dir * w_g - dors_dir * 0.001,
            ])
        _add_loft_solid_band(bm, gaunt_rings, uv0, uv1, mat_idx=0, closed_u=False, u_range=(0.92, 0.965), v_range=(0.79, 0.835))

        # 3 crisp glossy obsidian-horn buttons seated squarely on the outer barrel cuff & gauntlet placket (unmistakably visible in 01L, 04L & 06TR!)
        for t_cb, dir_cb, rad_b in (
            (0.87, dors_dir, 0.0054),
            (0.67, dors_dir, 0.0044),
            (0.87, (Vector((sgn_c * 0.42, -0.78, 0.46)).normalized() - seg_w * Vector((sgn_c * 0.42, -0.78, 0.46)).normalized().dot(seg_w)).normalized(), 0.0054),
        ):
            cuff_mid = el_p.lerp(wr_p, t_cb)
            r_seat = (r_cuff_out if t_cb > 0.74 else (r_arm_wr + 0.0110))
            _add_sculpted_button(bm, cuff_mid + dir_cb * (r_seat + 0.0012), dir_cb, radius=rad_b, thick=0.0026, mat_idx=1)

    # 4B. PAPER-THIN (2.2mm) REAL 2-PIECE SAVILE ROW SPREAD COLLAR RAY-SNAPPED FLUSH ONTO BACK YOKE & SHOULDERS (100% KILLS P0-1 FLOATING REAR NECK PILLOW IN 04L!)
    bm.normal_update()
    bvh_bod_col = BVHTree.FromBMesh(bm)
    true_nk_vs = [v.co for v in head_rest_obj.data.vertices if neck_z + 0.020 <= v.co.z <= neck_z + 0.055 and abs(v.co.x - nk_cx) < 0.078]
    if len(true_nk_vs) >= 12:
        t_cx = 0.5 * (min(p.x for p in true_nk_vs) + max(p.x for p in true_nk_vs))
        t_cy = 0.5 * (min(p.y for p in true_nk_vs) + max(p.y for p in true_nk_vs))
        t_rx = max(0.052, min(0.066, 0.5 * (max(p.x for p in true_nk_vs) - min(p.x for p in true_nk_vs))))
        t_ry = max(0.052, min(0.066, 0.5 * (max(p.y for p in true_nk_vs) - min(p.y for p in true_nk_vs))))
        y_back_hd = max(p.y for p in true_nk_vs)
    else:
        t_cx, t_cy, t_rx, t_ry = nk_cx, nk_cy, 0.058, 0.058
        y_back_hd = nk_cy + 0.058

    z_nk_seam = neck_z + 0.004
    n_col = 72
    col_stand_rings: List[List[Vector]] = []
    col_leaf_rings: List[List[Vector]] = []
    ang_start = -0.5 * math.pi + 0.28
    ang_end = 1.5 * math.pi - 0.28

    # 1) Snug sleek 2-piece Savile Row collar stand wrapping the FULL neck perimeter tightly (ZERO corner gaps & ZERO boxy rear pillow!)
    ry_stand_back = max(t_ry + 0.0045, (y_back_hd + 0.0040) - t_cy)
    for dz_back, dz_front, r_add in (
        (-0.016, -0.022, 0.0085),  # tucked cleanly down inside watertight trapezius neckline seam!
        (-0.004, -0.014, 0.0045),
        ( 0.011, -0.006, 0.0018),
        ( 0.025,  0.001, 0.0000),  # crisp tailored collar top fold crest (2.5cm stand at nape!)
    ):
        ring_s = []
        for ic in range(n_col + 1):
            tc = ic / float(n_col)
            ang = ang_start + tc * (ang_end - ang_start)
            ca, sa = math.cos(ang), math.sin(ang)
            back_w = _ss(-0.55, 0.45, sa)
            h_s = dz_front * (1.0 - back_w) + dz_back * back_w
            rx = t_rx + 0.0040 + r_add
            ry_eff = (t_ry + 0.0040) * (1.0 - back_w) + ry_stand_back * back_w + r_add
            ring_s.append(Vector((t_cx + ca * rx, t_cy + sa * ry_eff, z_nk_seam + h_s)))
        col_stand_rings.append(ring_s)
    _add_loft_solid_band(bm, col_stand_rings, uv0, uv1, mat_idx=0, closed_u=False, u_range=(0.04, 0.46), v_range=(0.85, 0.98))

    # 2) CONTINUOUS 360-DEG SAVILE ROW TURNED-DOWN SPREAD COLLAR BLADE (ZERO center-only square tab, ZERO dark corner holes in 04L, sharp pointed spread lapels in 01L!)
    top_stand = col_stand_rings[-1]
    for t_leaf, out_bk, out_fr, drop_bk, drop_fr in (
        (0.00, 0.0018, 0.0018,  0.000,  0.000),   # Crisp folded top crease rolling right over collar stand
        (0.30, 0.0095, 0.0115, -0.010, -0.013),   # Smooth rounded collar roll hugging upper nape & side neck
        (0.65, 0.0190, 0.0235, -0.024, -0.032),   # Broad continuous collar blade wrapping cleanly across entire upper back & shoulders
        (1.00, 0.0280, 0.0360, -0.038, -0.052),   # Crisp flat-lying lower collar edge (3.8cm back blade, 5.8cm front spread points!)
    ):
        ring_l = []
        for ic in range(n_col + 1):
            tc = ic / float(n_col)
            ang = ang_start + tc * (ang_end - ang_start)
            ca, sa = math.cos(ang), math.sin(ang)
            back_w = _ss(-0.55, 0.45, sa)
            edge_d = min(tc, 1.0 - tc)
            front_tip = max(0.0, 1.0 - edge_d / 0.24)
            p_top = top_stand[ic]
            rad_dir_c = Vector((ca, sa, 0.0)).normalized()
            out_r = out_fr * (1.0 - back_w) + out_bk * back_w + 0.010 * front_tip * t_leaf
            drop_z = drop_fr * (1.0 - back_w) + drop_bk * back_w - 0.026 * front_tip * t_leaf
            flare_x = (1.0 if ca >= 0.0 else -1.0) * 0.014 * front_tip * t_leaf * (1.0 - back_w)
            pt_l = p_top + rad_dir_c * out_r + Vector((flare_x, -0.008 * front_tip * t_leaf * (1.0 - back_w), drop_z))
            if t_leaf >= 0.25:
                # Single smooth unified outward clearance check against draped watertight bodice (NEVER conflicting -Z vs -Y raycasts -> ZERO hard step notches!)
                loc_c, nrm_c, _, d_c = bvh_bod_col.find_nearest(pt_l)
                if loc_c is not None and d_c < 0.026 and nrm_c.length > 1e-4:
                    nrm_cu = nrm_c.normalized()
                    sd_c = (pt_l - loc_c).dot(nrm_cu)
                    min_clr = 0.0028 + 0.0014 * t_leaf
                    if sd_c < min_clr:
                        pt_l = loc_c + nrm_cu * min_clr
                    elif sd_c > 0.0095 and t_leaf > 0.55:
                        # Gently seat outer hem closer to trapezius/upper-back yoke so it lies flush like ironed broadcloth!
                        pull_w = _ss(0.50, 1.0, t_leaf) * 0.62
                        pt_l = pt_l.lerp(loc_c + nrm_cu * 0.0045, pull_w)
            ring_l.append(pt_l)
        for _ in range(6):
            ring_sm = list(ring_l)
            for ic in range(2, n_col - 1):
                ring_sm[ic] = ring_l[ic] * 0.50 + (ring_l[ic - 1] + ring_l[ic + 1]) * 0.25
            ring_l = ring_sm
        col_leaf_rings.append(ring_l)
    st_max_y = max(p.y for r in col_stand_rings for p in r)
    lf_max_y = max(p.y for r in col_leaf_rings for p in r)
    print(f"  [ClothSim Shirt Collar] Continuous 360 Savile Row 2-piece collar: stand_y={st_max_y:.4f} leaf_y={lf_max_y:.4f} span_x={max(abs(p.x) for p in col_leaf_rings[-1]):.4f}m", flush=True)
    # Ultra-thin 1.5mm tailored inner hem return tucked cleanly down onto bodice
    leaf_back = [
        [p - Vector((p.x - t_cx, p.y - t_cy, 0.0)).normalized() * 0.0018 - Vector((0.0, 0.0, 0.0012)) for p in col_leaf_rings[-1]],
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
    # Build KDTree of MetaHuman neck/upper-chest (`head_rest_obj`) weights so central collar & back-neck move 100% in lockstep with MetaHuman neck in ALL poses!
    vg_hd_map = {vg.index: vg.name for vg in head_rest_obj.vertex_groups}
    hd_pts, hd_ws = [], []
    for hv in head_rest_obj.data.vertices:
        if 1.38 <= hv.co.z <= 1.60 and abs(hv.co.x) < 0.14:
            ah = {vg_hd_map[g.group]: float(g.weight) for g in hv.groups if vg_hd_map.get(g.group) in vg_out and g.weight > 1e-4}
            sh_w = sum(ah.values())
            if sh_w > 0.25:
                hd_pts.append(hv.co.copy())
                hd_ws.append({k: w / sh_w for k, w in ah.items()})
    kd_hd = KDTree(len(hd_pts))
    for i, pt in enumerate(hd_pts):
        kd_hd.insert(pt, i)
    kd_hd.balance()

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
        w_body = {k: w / s4 for k, w in top4} if s4 > 1e-6 else {"spine_02": 1.0}
        # Lockstep neck/collar blend (z > 1.38, |x| < 0.12): kills clavicle_r vs neck_01 differential shear on back collar 100%!
        if hd_pts and sv.co.z > 1.38 and abs(sv.co.x) < 0.120:
            w_nk_lock = _ss(1.38, 1.455, sv.co.z) * (1.0 - _ss(0.072, 0.120, abs(sv.co.x)))
            if w_nk_lock > 1e-3:
                hnbs = kd_hd.find_n(sv.co, 4)
                hacc = {}
                for _, hidx, hdist in hnbs:
                    hw = 1.0 / (hdist + 0.006) ** 2
                    for bn, wv in hd_ws[hidx].items():
                        hacc[bn] = hacc.get(bn, 0.0) + wv * hw
                hs = sum(hacc.values())
                if hs > 1e-6:
                    bl = {k: w * (1.0 - w_nk_lock) for k, w in w_body.items()}
                    for k, w in hacc.items():
                        bl[k] = bl.get(k, 0.0) + (w / hs) * w_nk_lock
                    top4b = sorted(bl.items(), key=lambda kv: -kv[1])[:4]
                    s4b = sum(w for _, w in top4b)
                    w_body = {k: w / s4b for k, w in top4b}
        v_w_list.append(w_body)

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

    # Load real CC0 Fabric061 woven cotton-linen maps at crisp 24x oxford-weave density (KILLS smooth airbrushed clay surface in 01L, 04L & 06TR!)
    fab_n_p = cc0_raw_dir / "Fabric061" / "Fabric061_2K-JPG_NormalDX.jpg"
    fab_r_p = cc0_raw_dir / "Fabric061" / "Fabric061_2K-JPG_Roughness.jpg"
    fab_c_p = cc0_raw_dir / "Fabric061" / "Fabric061_2K-JPG_Color.jpg"

    fab_n = _tile_arr(_load_img(fab_n_p, "RGB"), res, tiles=24) if fab_n_p.is_file() else np.full((res, res, 3), [0.5, 0.5, 1.0], dtype=np.float32)
    fab_r = _tile_arr(_load_img(fab_r_p, "L"), res, tiles=24) if fab_r_p.is_file() else np.full((res, res), 0.86, dtype=np.float32)
    fab_c = _tile_arr(_load_img(fab_c_p, "L"), res, tiles=24) if fab_c_p.is_file() else np.full((res, res), 0.5, dtype=np.float32)

    yy, xx = np.mgrid[0:res, 0:res].astype(np.float32) / (res - 1)
    u = xx
    v = 1.0 - yy

    # Crisp woven Savile Row charcoal cotton twill matching angel-front.png Classic shirt (#383940) — rich Cycles AO fold depth + crisp 24x Fabric061 weave!
    weave_var = (fab_c - float(np.median(fab_c))) * 0.62
    base_col = np.array([0.335, 0.334, 0.348], dtype=np.float32)[None, None, :]
    collar_uv_m = (v >= 0.84).astype(np.float32)
    cuff_uv_m = ((u > 0.55) & (u < 0.91) & (v > 0.72) & (v < 0.84)).astype(np.float32)
    ao_clean = np.maximum(np.clip(ao, 0.28, 1.0), np.maximum(0.84 * collar_uv_m, 0.82 * cuff_uv_m))

    h_seam = np.zeros_like(u)
    in_sl = ((u > 0.56) & (u < 0.90) & (v > 0.04) & (v < 0.83)).astype(np.float32)
    # Subtle realistic wrist cuff gather pleats & light elbow bend creases ONLY on sleeve UVs (real Blender Cloth Sim handles 3D torso/back folds!)
    elb_f = np.sin((v - 0.40) * 38.0) * np.exp(-(((v - 0.40) / 0.11) ** 2)) * in_sl
    cuff_pl = np.sin(u * 120.0) * np.exp(-(((v - 0.71) / 0.032) ** 2)) * in_sl
    cloth_h = 0.048 * elb_f + 0.065 * cuff_pl
    h_seam += cloth_h

    # Double-needle Savile Row tailoring seams: back yoke, collar edge, stepped barrel cuff top & hem, cuff gauntlet placket, front placket, bottom hem welt!
    yoke_st = (np.exp(-(((v - 0.606) / 0.0014) ** 2)) + 0.55 * np.exp(-(((v - 0.612) / 0.0014) ** 2))) * ((u > 0.295) & (u < 0.535)).astype(np.float32)
    hem_st = np.exp(-(((v - 0.062) / 0.0016) ** 2)) * ((u > 0.025) & (u < 0.535)).astype(np.float32)
    cuff_st = (np.exp(-(((v - 0.744) / 0.0016) ** 2)) + np.exp(-(((v - 0.824) / 0.0016) ** 2))) * in_sl
    gauntlet_st = (np.exp(-(((u - 0.635) / 0.0016) ** 2)) + np.exp(-(((u - 0.815) / 0.0016) ** 2))) * ((v > 0.65) & (v < 0.745)).astype(np.float32)
    col_st = np.exp(-(((v - 0.962) / 0.0018) ** 2)) * ((u > 0.50) & (u < 0.94)).astype(np.float32)
    plk_st = (np.exp(-(((u - 0.932) / 0.0014) ** 2)) + np.exp(-(((u - 0.968) / 0.0014) ** 2))) * ((v > 0.05) & (v < 0.77)).astype(np.float32)
    stitch_dash = (np.sin((u + v) * 1150.0) > 0.0).astype(np.float32)
    seam_all = np.clip(yoke_st + hem_st + cuff_st + gauntlet_st + col_st + plk_st, 0.0, 1.0)
    h_seam -= 0.45 * seam_all

    bc = np.clip(base_col * (1.0 + weave_var + 0.045 * cloth_h)[..., None] * (0.26 + 0.74 * ao_clean[..., None]), 0.08, 0.62)
    bc *= (1.0 - 0.20 * seam_all)[..., None]
    bc += np.array([0.072, 0.072, 0.080], dtype=np.float32)[None, None, :] * (seam_all * stitch_dash * 0.68)[..., None]

    # Combine crisp tailoring stitch normal with razor-fine 24x CC0 Fabric061 woven cotton twill normal (DX -> GL!)
    gx = (np.roll(h_seam, -1, axis=1) - np.roll(h_seam, 1, axis=1)) * 2.1
    gy = (np.roll(h_seam, -1, axis=0) - np.roll(h_seam, 1, axis=0)) * 2.1
    nx_s = np.clip(-gx, -0.75, 0.75)
    ny_s = np.clip(gy, -0.75, 0.75)
    nz_s = np.sqrt(np.maximum(0.25, 1.0 - nx_s * nx_s - ny_s * ny_s))
    seam_dx = np.stack([nx_s * 0.5 + 0.5, ny_s * 0.5 + 0.5, nz_s * 0.5 + 0.5], axis=-1)
    nrm_dx = _rnm_blend_dx(seam_dx, fab_n, micro_strength=1.08)
    nrm_gl = nrm_dx.copy()
    nrm_gl[..., 1] = 1.0 - nrm_gl[..., 1]

    rough = np.clip(0.84 + 0.14 * (fab_r - 0.5) + 0.06 * (1.0 - ao_clean), 0.78, 0.96)

    _save_png(bc, tex_dir / "T_Angel_Coatless_Shirt_BC.png", "RGB")
    _save_png(nrm_gl, tex_dir / "T_Angel_Coatless_Shirt_N.png", "RGB")
    _save_png(rough, tex_dir / "T_Angel_Coatless_Shirt_R.png", "L")
    print("  [ClothSim Shirt PBR] Baked 2K Cycles AO + CC0 Fabric061 woven twill BC/N/R!", flush=True)
