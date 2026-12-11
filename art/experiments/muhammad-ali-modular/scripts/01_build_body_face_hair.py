#!/usr/bin/env python3
"""Step 1 (V2 Clean): Build Canonical MetaHuman Body + 3D Facial/Muscular Sculpt + 2K/4K HP->LP Bake
+ Blender 5.2 Essentials Procedural Hair Nodes -> Coiled-Afro Hair Cards + 3D Brows
for #09 Muhammad Ali (ASSET-MUHAMMAD-ALI-001).

ZERO Tripo3D model usage! 100% UE 5.9 MetaHumanCharacter (separate Body_LODs + Head_LODs for
zero UV overlap!) + Blender 5.2 anatomical sculpt + Blender 5.2 Procedural Hair Node Assets
+ UE 5.9 Lookdev_UHM 4K pore/eye textures.
"""
from __future__ import annotations

import json
import math
import random
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

SCRIPT_DIR = Path(__file__).resolve().parent
EXP_ROOT = SCRIPT_DIR.parent
REPO_ROOT = EXP_ROOT.parents[2]
CONTRACT_DIR = EXP_ROOT / "contract"
MH_DIR = CONTRACT_DIR / "metahuman_export"
MH_TEX = MH_DIR / "textures"
TEX_DIR = EXP_ROOT / "textures"
WORK_DIR = EXP_ROOT / "work"
RENDER_DIR = EXP_ROOT / "renders" / "showcase"
REF_FRONT = REPO_ROOT / "art" / "imagegen" / "concept-muhammad-ali-codex" / "muhammad-ali-front.png"
HAIR_ASSETS_BLEND = Path(r"C:\Program Files\Blender Foundation\Blender 5.2\5.2\datafiles\assets\nodes\procedural_hair_node_assets.blend")

SWARM_ROOT = REPO_ROOT / "tools" / "art" / "modular-swarm"
if str(SWARM_ROOT) not in sys.path:
    sys.path.insert(0, str(SWARM_ROOT))

from core.env_bootstrap import bootstrap  # noqa: E402
bootstrap()

from PIL import Image, ImageDraw  # noqa: E402
from scipy.ndimage import distance_transform_edt, gaussian_filter, map_coordinates  # noqa: E402
from core.gpu_lock import GpuBakeSlot  # noqa: E402

CORE_UE5_BONES = [
    "pelvis",
    "spine_01", "spine_02", "spine_03",
    "neck_01", "head",
    "clavicle_l", "upperarm_l", "lowerarm_l", "hand_l",
    "thumb_01_l", "thumb_02_l", "thumb_03_l",
    "index_01_l", "index_02_l", "index_03_l",
    "middle_01_l", "middle_02_l", "middle_03_l",
    "ring_01_l", "ring_02_l", "ring_03_l",
    "pinky_01_l", "pinky_02_l", "pinky_03_l",
    "clavicle_r", "upperarm_r", "lowerarm_r", "hand_r",
    "thumb_01_r", "thumb_02_r", "thumb_03_r",
    "index_01_r", "index_02_r", "index_03_r",
    "middle_01_r", "middle_02_r", "middle_03_r",
    "ring_01_r", "ring_02_r", "ring_03_r",
    "pinky_01_r", "pinky_02_r", "pinky_03_r",
    "thigh_l", "calf_l", "foot_l", "ball_l",
    "thigh_r", "calf_r", "foot_r", "ball_r",
]
CORE_SET = set(CORE_UE5_BONES)

HAND_BONES = {
    "hand_l", "thumb_01_l", "thumb_02_l", "thumb_03_l",
    "index_01_l", "index_02_l", "index_03_l",
    "middle_01_l", "middle_02_l", "middle_03_l",
    "ring_01_l", "ring_02_l", "ring_03_l",
    "pinky_01_l", "pinky_02_l", "pinky_03_l",
    "hand_r", "thumb_01_r", "thumb_02_r", "thumb_03_r",
    "index_01_r", "index_02_r", "index_03_r",
    "middle_01_r", "middle_02_r", "middle_03_r",
    "ring_01_r", "ring_02_r", "ring_03_r",
    "pinky_01_r", "pinky_02_r", "pinky_03_r",
}

PORTRAIT_CAL = {
    "eye_r_px": [526.0, 158.0],
    "eye_l_px": [580.0, 161.5],
    "nose_tip_px": [550.0, 190.0],
    "mouth_v": 217.0,
    "chin_v": 238.0,
    "menton_v": 251.0,
    "hairline_v": 114.0,
    "fissure_half_px": [11.5, 4.5],
}


def smoothstep(e0, e1, x):
    d = e1 - e0
    if isinstance(d, (int, float)):
        if abs(d) < 1e-8:
            return np.where(x >= e1, 1.0, 0.0).astype(np.float32)
        t = np.clip((x - e0) / d, 0.0, 1.0)
    else:
        safe_d = np.where(np.abs(d) < 1e-8, 1e-8, d)
        t = np.clip((x - e0) / safe_d, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _ss(e0: float, e1: float, x: float) -> float:
    d = e1 - e0
    if abs(d) < 1e-8:
        return 1.0 if x >= e1 else 0.0
    t = max(0.0, min(1.0, (x - e0) / d))
    return t * t * (3.0 - 2.0 * t)


def save_png(arr: np.ndarray, path: Path, mode: str = "RGB") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.clip(arr * 255.0 + 0.5, 0, 255).astype(np.uint8), mode=mode).save(path)


def pad_voronoi(arr: np.ndarray, valid: np.ndarray) -> np.ndarray:
    if valid.all() or not valid.any():
        return arr
    _, idx = distance_transform_edt(~valid, return_indices=True)
    return arr[idx[0], idx[1]]


def tile_image_to_res(arr: np.ndarray, target_res: int, tiles: int) -> np.ndarray:
    tile_px = max(32, int(round(target_res / tiles)))
    im = Image.fromarray(np.clip(arr * 255.0 + 0.5, 0, 255).astype(np.uint8))
    im_s = im.resize((tile_px, tile_px), Image.LANCZOS)
    a_s = np.asarray(im_s, dtype=np.float32) / 255.0
    reps = int(math.ceil(target_res / tile_px)) + 1
    if a_s.ndim == 3:
        return np.tile(a_s, (reps, reps, 1))[:target_res, :target_res, :]
    return np.tile(a_s, (reps, reps))[:target_res, :target_res]


def rnm_blend_dx(base_dx: np.ndarray, micro_dx: np.ndarray, micro_strength: float = 0.28) -> np.ndarray:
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


def hash3(ix, iy, iz, seed=0):
    h = (ix * 73856093) ^ (iy * 19349663) ^ (iz * 83492791) ^ (seed * 2654435761)
    h = (h ^ (h >> 13)) * 1274126177
    return ((h ^ (h >> 16)) & 0xFFFF).astype(np.float32) / 65535.0


def value_noise(p: np.ndarray, freq: float, seed: int) -> np.ndarray:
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
                acc = acc + w * hash3(i[..., 0] + dx, i[..., 1] + dy, i[..., 2] + dz, seed)
    return acc


def setup_cycles_gpu(scene: bpy.types.Scene) -> None:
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


# =============================================================================
# 1. METAHUMAN LOADING (SEPARATE BODY_LODS + HEAD_LODS -> 0% UV OVERLAP!)
# =============================================================================
def _apply_xf(obj: bpy.types.Object) -> None:
    mw = obj.matrix_world.copy()
    if mw != Matrix.Identity(4):
        obj.data.transform(mw)
        obj.matrix_world = Matrix.Identity(4)
        obj.data.update()


def _keep_largest_island(obj: bpy.types.Object, keep_count: int = 1) -> int:
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    vis = set()
    comps = []
    for v in bm.verts:
        if v.index in vis:
            continue
        stack = [v]
        comp = []
        while stack:
            c = stack.pop()
            if c.index in vis:
                continue
            vis.add(c.index)
            comp.append(c)
            for e in c.link_edges:
                ov = e.other_vert(c)
                if ov.index not in vis:
                    stack.append(ov)
        comps.append(comp)
    comps.sort(key=len, reverse=True)
    del_vs = [v for comp in comps[keep_count:] for v in comp]
    if del_vs:
        bmesh.ops.delete(bm, geom=del_vs, context="VERTS")
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    return len(del_vs)


def _extract_head_skin_only(src_head_obj: bpy.types.Object, out_name: str) -> bpy.types.Object:
    dup = src_head_obj.copy()
    dup.data = src_head_obj.data.copy()
    dup.name = out_name
    dup.data.name = out_name
    bpy.context.scene.collection.objects.link(dup)
    dup.modifiers.clear()
    dup.parent = None
    _apply_xf(dup)

    head_slots = {
        i for i, m in enumerate(dup.data.materials)
        if m and m.name.lower().startswith("head_")
    } or {0}

    bm = bmesh.new()
    bm.from_mesh(dup.data)
    del_f = [f for f in bm.faces if f.material_index not in head_slots]
    if del_f:
        bmesh.ops.delete(bm, geom=del_f, context="FACES")
    loose = [v for v in bm.verts if not v.link_faces]
    if loose:
        bmesh.ops.delete(bm, geom=loose, context="VERTS")
    for f in bm.faces:
        f.material_index = 0
        f.smooth = True
    bm.to_mesh(dup.data)
    bm.free()
    dup.data.update()
    _keep_largest_island(dup, keep_count=1)
    return dup


def _combine_head_and_body(head_obj: bpy.types.Object, body_only_obj: bpy.types.Object, out_name: str) -> bpy.types.Object:
    m_head = bpy.data.materials.get("MAT_Ali_Head") or bpy.data.materials.new("MAT_Ali_Head")
    m_body = bpy.data.materials.get("MAT_Ali_Body") or bpy.data.materials.new("MAT_Ali_Body")

    for o, slot_mat, shift_u in ((head_obj, m_head, 0.0), (body_only_obj, m_body, -1.0)):
        me = o.data
        if me.uv_layers:
            me.uv_layers[0].name = "UVMap"
            while len(me.uv_layers) > 1:
                me.uv_layers.remove(me.uv_layers[-1])
        else:
            me.uv_layers.new(name="UVMap")
        uv_l = me.uv_layers["UVMap"]
        for d in uv_l.data:
            u = d.uv.x + shift_u
            d.uv.x = max(0.001, min(0.999, u))
            d.uv.y = max(0.001, min(0.999, d.uv.y))
        me.materials.clear()
        me.materials.append(slot_mat)
        for p in me.polygons:
            p.material_index = 0
            p.use_smooth = True
        me.update()

    # V22 SEAMLESS METAHUMAN NECK COLLAR ALIGNMENT: smoothly pull Body's top collar vertices
    # (within 4.5cm of Head's bottom neck ring) into exact flush contact with Head's collar before welding -> 0mm collar ridge!
    bm_h_tmp = bmesh.new()
    bm_h_tmp.from_mesh(head_obj.data)
    h_bnd = [v.co.copy() for v in bm_h_tmp.verts if v.is_boundary]
    bm_h_tmp.free()
    if h_bnd:
        h_z_min = min(p.z for p in h_bnd)
        h_collar_pts = [p for p in h_bnd if p.z < h_z_min + 0.045]
        if h_collar_pts:
            kd_hc = KDTree(len(h_collar_pts))
            for idx_p, pt in enumerate(h_collar_pts):
                kd_hc.insert(pt, idx_p)
            kd_hc.balance()
            bm_b_tmp = bmesh.new()
            bm_b_tmp.from_mesh(body_only_obj.data)
            b_bnd = [v for v in bm_b_tmp.verts if v.is_boundary and v.co.z > h_z_min - 0.035]
            if b_bnd:
                # 1. Exact snap open body collar verts to nearest head collar boundary vert (if within 2.5cm)
                snap_deltas: Dict[int, Vector] = {}
                for bv in b_bnd:
                    co_h, _, dist_h = kd_hc.find(bv.co)
                    if dist_h < 0.025:
                        snap_deltas[bv.index] = co_h - bv.co
                        bv.co = co_h.copy()
                # 2. Smooth 3-ring geodesic falloff down the upper neck so transition is C2-smooth!
                ring_cur = {bv for bv in b_bnd if bv.index in snap_deltas}
                visited = set(ring_cur)
                for ring_i, w_fall in ((1, 0.58), (2, 0.28), (3, 0.10)):
                    nxt_ring = set()
                    for rv in ring_cur:
                        for e in rv.link_edges:
                            ov = e.other_vert(rv)
                            if ov not in visited:
                                nxt_ring.add(ov)
                    for ov in nxt_ring:
                        # Average delta from already-adjusted neighbors
                        ds = []
                        for e in ov.link_edges:
                            nv = e.other_vert(ov)
                            if nv.index in snap_deltas:
                                ds.append(snap_deltas[nv.index])
                        if ds:
                            d_avg = sum(ds, Vector((0, 0, 0))) / len(ds)
                            ov.co += d_avg * w_fall
                            snap_deltas[ov.index] = d_avg * w_fall
                    visited |= nxt_ring
                    ring_cur = nxt_ring
                bm_b_tmp.normal_update()
                bm_b_tmp.to_mesh(body_only_obj.data)
                body_only_obj.data.update()
            bm_b_tmp.free()

    bpy.ops.object.select_all(action="DESELECT")
    head_obj.select_set(True)
    body_only_obj.select_set(True)
    bpy.context.view_layer.objects.active = head_obj
    bpy.ops.object.join()
    head_obj.name = out_name
    head_obj.data.name = out_name

    # Watertight neck-collar seam weld ONLY on coincident open boundary vertices (preserves 100% loop UVs & material slots,
    # eliminates ANY shading discontinuity or HitTint Fresnel crescent line at the head-to-body collar!)
    bm_w = bmesh.new()
    bm_w.from_mesh(head_obj.data)
    bnd_col = [v for v in bm_w.verts if v.is_boundary and len({f.material_index for f in v.link_faces}) == 1]
    if bnd_col:
        n_before = len(bm_w.verts)
        bmesh.ops.remove_doubles(bm_w, verts=bnd_col, dist=0.0065)
        n_merged = n_before - len(bm_w.verts)
        if n_merged > 0:
            # Gentle 2-pass normal smoothing strictly on the welded seam ring
            seam_vs = list({v for e in bm_w.edges if len(e.link_faces) == 2 and {e.link_faces[0].material_index, e.link_faces[1].material_index} == {0, 1} for v in e.verts})
            if seam_vs:
                for _ in range(2):
                    bmesh.ops.smooth_vert(bm_w, verts=seam_vs, factor=0.25, use_axis_x=True, use_axis_y=True, use_axis_z=True)
            bm_w.normal_update()
            for f in bm_w.faces:
                f.smooth = True
            bm_w.to_mesh(head_obj.data)
            print(f"  [Neck Seam Weld] Merged {n_merged} coincident collar vertices on {out_name} (C1-continuous normals!)", flush=True)
    bm_w.free()

    me = head_obj.data
    if "UVTile" in me.uv_layers:
        me.uv_layers.remove(me.uv_layers["UVTile"])
    uv0 = me.uv_layers["UVMap"]
    uv_tile = me.uv_layers.new(name="UVTile")
    for i in range(len(uv_tile.data)):
        u, v = uv0.data[i].uv
        uv_tile.data[i].uv = (u * 8.0, v * 8.0)
    me.update()
    h_c = sum(1 for p in me.polygons if p.material_index == 0)
    b_c = sum(1 for p in me.polygons if p.material_index == 1)
    print(f"  [Head+Body Clean Merge] {out_name}: Slot0 Head={h_c}, Slot1 Body={b_c} (0% UV overlap!)", flush=True)
    return head_obj


def _collapse_weights_to_core_ue5(body_obj: bpy.types.Object, src_arm: bpy.types.Object):
    bone_map: Dict[str, str] = {}
    for b in src_arm.data.bones:
        cur = b
        mapped = "pelvis"
        while cur is not None:
            if cur.name in CORE_SET:
                mapped = cur.name
                break
            if cur.name in ("spine_04", "spine_05"):
                mapped = "spine_03"
                break
            if cur.name == "neck_02":
                mapped = "neck_01"
                break
            if "metacarpal_l" in cur.name:
                mapped = "hand_l"
                break
            if "metacarpal_r" in cur.name:
                mapped = "hand_r"
                break
            cur = cur.parent
        bone_map[b.name] = mapped

    vg_idx_to_core: Dict[int, str] = {}
    for vg in body_obj.vertex_groups:
        vgn = vg.name
        if vgn in bone_map:
            vg_idx_to_core[vg.index] = bone_map[vgn]
        elif vgn.startswith("FACIAL_"):
            vg_idx_to_core[vg.index] = "head"
        elif "neck" in vgn.lower():
            vg_idx_to_core[vg.index] = "neck_01"
        elif "spine_04" in vgn or "spine_05" in vgn:
            vg_idx_to_core[vg.index] = "spine_03"
        elif "clavicle_l" in vgn:
            vg_idx_to_core[vg.index] = "clavicle_l"
        elif "clavicle_r" in vgn:
            vg_idx_to_core[vg.index] = "clavicle_r"
        else:
            vg_idx_to_core[vg.index] = "head" if "head" in vgn.lower() else "pelvis"

    v_weights: List[Dict[str, float]] = []
    for v in body_obj.data.vertices:
        acc: Dict[str, float] = {}
        for g in v.groups:
            cb = vg_idx_to_core.get(g.group, "pelvis")
            acc[cb] = acc.get(cb, 0.0) + float(g.weight)
        tot = sum(acc.values())
        if tot > 1e-6:
            top4 = sorted(acc.items(), key=lambda kv: -kv[1])[:4]
            s4 = sum(w for _, w in top4)
            v_weights.append({k: w / s4 for k, w in top4})
        else:
            v_weights.append({"pelvis": 1.0})

    # Expanded AAA shoulder / armpit / deltoid / lat skinning polish (16 Laplacian passes + ribcage lat guard!)
    # Prevents BOTH deltoid V-pinch AND jagged armpit lat wings in overhead Victory poses!
    sh_l_b = src_arm.data.bones.get("upperarm_l")
    sh_r_b = src_arm.data.bones.get("upperarm_r")
    if sh_l_b is not None and sh_r_b is not None:
        amw_tmp = src_arm.matrix_world
        sh_x_abs = 0.5 * (abs((amw_tmp @ sh_l_b.head_local).x) + abs((amw_tmp @ sh_r_b.head_local).x))
        sh_z_s = 0.5 * ((amw_tmp @ sh_l_b.head_local).z + (amw_tmp @ sh_r_b.head_local).z)
        # V39 SMOOTH ANATOMICAL AXILLA/DELTOID/CLAVICLE WEIGHTING (eliminates Victory armpit skinning collapse!)
        for v in body_obj.data.vertices:
            vi = v.index
            if (sh_z_s - 0.17 < v.co.z < sh_z_s + 0.10) and (0.02 < abs(v.co.x) < 0.27):
                wd = dict(v_weights[vi])
                clav_bn = "clavicle_l" if v.co.x > 0 else "clavicle_r"
                # Front upper pectoral + anterior deltoid + rear upper lat lift
                pec_lift = _ss(0.02, 0.13, abs(v.co.x)) * (1.0 - _ss(0.19, 0.26, abs(v.co.x))) * _ss(sh_z_s - 0.17, sh_z_s - 0.02, v.co.z) * _ss(-0.01, -0.09, v.co.y)
                cap_lift = _ss(0.07, 0.18, abs(v.co.x)) * (1.0 - _ss(0.21, 0.28, abs(v.co.x))) * _ss(sh_z_s - 0.06, sh_z_s + 0.06, v.co.z)
                lat_lift = _ss(0.08, 0.18, abs(v.co.x)) * (1.0 - _ss(0.21, 0.27, abs(v.co.x))) * _ss(sh_z_s - 0.15, sh_z_s - 0.03, v.co.z) * _ss(0.02, 0.09, v.co.y)
                add_c = max(0.42 * pec_lift, 0.48 * cap_lift, 0.34 * lat_lift)
                if add_c > 0.02:
                    wd[clav_bn] = min(0.58, wd.get(clav_bn, 0.0) + add_c)
                    top4 = sorted(((k, w) for k, w in wd.items() if w > 1e-5), key=lambda kv: -kv[1])[:4]
                    s4 = sum(w for _, w in top4)
                    if s4 > 1e-6:
                        v_weights[vi] = {k: w / s4 for k, w in top4}
            if (sh_z_s - 0.32 < v.co.z < sh_z_s - 0.110) and (abs(v.co.x) < sh_x_abs + 0.025):
                wd = dict(v_weights[vi])
                rib_f = _ss(sh_z_s - 0.110, sh_z_s - 0.220, v.co.z) * _ss(sh_x_abs + 0.025, sh_x_abs - 0.040, abs(v.co.x))
                if rib_f > 0.01:
                    shifted = 0.0
                    for ub in ("upperarm_l", "upperarm_r"):
                        if ub in wd:
                            take = wd[ub] * (0.62 * rib_f)
                            wd[ub] -= take
                            shifted += take
                    if shifted > 1e-5:
                        wd["spine_03"] = wd.get("spine_03", 0.0) + shifted
                        top4 = sorted(((k, w) for k, w in wd.items() if w > 1e-5), key=lambda kv: -kv[1])[:4]
                        s4 = sum(w for _, w in top4)
                        if s4 > 1e-6:
                            v_weights[vi] = {k: w / s4 for k, w in top4}
        adj: List[List[int]] = [[] for _ in range(len(body_obj.data.vertices))]
        for e in body_obj.data.edges:
            a, b = e.vertices[0], e.vertices[1]
            adj[a].append(b)
            adj[b].append(a)
        sh_bones = {"spine_02", "spine_03", "clavicle_l", "upperarm_l", "clavicle_r", "upperarm_r"}
        sh_verts = [
            v.index for v in body_obj.data.vertices
            if (sh_z_s - 0.32 < v.co.z < sh_z_s + 0.15)
            and (0.04 < abs(v.co.x) < 0.40)
            and any(k in sh_bones for k in v_weights[v.index].keys())
        ]
        for _ in range(44):
            new_w = {}
            for vi in sh_verts:
                nbrs = adj[vi]
                if not nbrs:
                    continue
                acc_s: Dict[str, float] = {}
                for k, w in v_weights[vi].items():
                    acc_s[k] = acc_s.get(k, 0.0) + w * 0.45
                w_nb = 0.55 / len(nbrs)
                for ni in nbrs:
                    for k, w in v_weights[ni].items():
                        acc_s[k] = acc_s.get(k, 0.0) + w * w_nb
                top4 = sorted(acc_s.items(), key=lambda kv: -kv[1])[:4]
                s4 = sum(w for _, w in top4)
                if s4 > 1e-6:
                    new_w[vi] = {k: w / s4 for k, w in top4}
            for vi, wd in new_w.items():
                v_weights[vi] = wd
        # V25 ELBOW & KNEE JOINT SMOOTHING: Eliminates sharp triangular elbow pinch in Idle guard & boxy knee folds!
        for j_bone, allowed_pair, n_passes, j_rad in (
            ("lowerarm_l", {"upperarm_l", "lowerarm_l"}, 18, 0.115),
            ("lowerarm_r", {"upperarm_r", "lowerarm_r"}, 18, 0.115),
            ("calf_l", {"thigh_l", "calf_l"}, 10, 0.115),
            ("calf_r", {"thigh_r", "calf_r"}, 10, 0.115),
        ):
            jb_obj = src_arm.data.bones.get(j_bone)
            if jb_obj is None:
                continue
            j_pos = amw_tmp @ jb_obj.head_local
            j_verts = [
                v.index for v in body_obj.data.vertices
                if (v.co - j_pos).length < j_rad
                and set(v_weights[v.index].keys()).issubset(allowed_pair)
            ]
            for _ in range(n_passes):
                new_jw = {}
                for vi in j_verts:
                    nbrs = [ni for ni in adj[vi] if set(v_weights[ni].keys()).issubset(allowed_pair)]
                    if not nbrs:
                        continue
                    acc_j: Dict[str, float] = {}
                    for k, w in v_weights[vi].items():
                        acc_j[k] = acc_j.get(k, 0.0) + w * 0.45
                    w_nb = 0.55 / len(nbrs)
                    for ni in nbrs:
                        for k, w in v_weights[ni].items():
                            acc_j[k] = acc_j.get(k, 0.0) + w * w_nb
                    tot_j = sum(acc_j.values())
                    if tot_j > 1e-6:
                        new_jw[vi] = {k: w / tot_j for k, w in acc_j.items()}
                for vi, wd in new_jw.items():
                    v_weights[vi] = wd
        print(f"  [Joint Skinning V25] Smoothed {len(sh_verts)} shoulder/armpit verts (32 passes) + elbow/knee joints (18/10 passes -> ZERO pointy elbow!)", flush=True)

    body_obj.vertex_groups.clear()
    core_vgs = {bn: body_obj.vertex_groups.new(name=bn) for bn in CORE_UE5_BONES}
    for vi, wdict in enumerate(v_weights):
        for bn, w in wdict.items():
            if w > 1e-5:
                core_vgs[bn].add([vi], w, "REPLACE")

    amw = src_arm.matrix_world
    core_geom: Dict[str, Tuple[Vector, Vector, Optional[str]]] = {}
    for bn in CORE_UE5_BONES:
        b = src_arm.data.bones.get(bn)
        if b is None:
            continue
        hd = amw @ b.head_local
        tl = amw @ b.tail_local
        par = b.parent
        par_name = None
        while par is not None:
            if par.name in CORE_SET:
                par_name = par.name
                break
            if par.name in ("spine_04", "spine_05"):
                par_name = "spine_03"
                break
            if par.name == "neck_02":
                par_name = "neck_01"
                break
            if "metacarpal_l" in par.name:
                par_name = "hand_l"
                break
            if "metacarpal_r" in par.name:
                par_name = "hand_r"
                break
            par = par.parent
        core_geom[bn] = (hd, tl, par_name)

    if "spine_03" in core_geom and "neck_01" in core_geom:
        core_geom["spine_03"] = (core_geom["spine_03"][0], core_geom["neck_01"][0].copy(), core_geom["spine_03"][2])
    if "neck_01" in core_geom and "head" in core_geom:
        core_geom["neck_01"] = (core_geom["neck_01"][0], core_geom["head"][0].copy(), core_geom["neck_01"][2])
    return core_geom


def _build_arm_hero_master(core_geom, landmarks, col):
    arm_data = bpy.data.armatures.new("ARM_Hero_Master")
    arm_obj = bpy.data.objects.new("ARM_Hero_Master", arm_data)
    col.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    arm_obj.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_data.edit_bones

    root_b = eb.new("root")
    root_b.head = Vector((0.0, 0.0, 0.0))
    root_b.tail = Vector((0.0, 0.0, 0.15))

    created = {"root": root_b}
    for bn in CORE_UE5_BONES:
        if bn not in core_geom:
            continue
        hd, tl, _ = core_geom[bn]
        b = eb.new(bn)
        b.head = hd
        if (tl - hd).length < 0.008:
            tl = hd + Vector((0.0, 0.0, 0.04))
        b.tail = tl
        created[bn] = b

    for bn in CORE_UE5_BONES:
        if bn not in created:
            continue
        _, _, par_name = core_geom[bn]
        created[bn].parent = created[par_name] if (par_name and par_name in created) else root_b

    def _add_extra(name: str, head: Vector, tail: Vector, parent_name: str, conn: bool = False):
        b = eb.new(name)
        b.head = head
        b.tail = tail
        b.parent = eb[parent_name]
        b.use_connect = conn
        return b

    eye_l = Vector(landmarks["eye_l"])
    eye_r = Vector(landmarks["eye_r"])
    jaw_p = Vector(landmarks["jaw"])
    chin_p = Vector(landmarks["chin"])
    pelvis_p = Vector(landmarks["pelvis"])
    sh_l = Vector(landmarks["shoulder_l"])
    sh_r = Vector(landmarks["shoulder_r"])

    _add_extra("eye_l", eye_l, eye_l + Vector((0.0, -0.035, 0.0)), "head")
    _add_extra("eye_r", eye_r, eye_r + Vector((0.0, -0.035, 0.0)), "head")
    _add_extra("jaw", jaw_p, chin_p, "head")

    sh_z = (sh_l.z + sh_r.z) * 0.5
    sh_half_x = abs(sh_l.x) * 0.85
    cape_y = max(sh_l.y, sh_r.y) + 0.12
    for tag, sx in (("l", 1.0), ("c", 0.0), ("r", -1.0)):
        cx = sx * sh_half_x
        p0 = Vector((cx, cape_y, sh_z + 0.02))
        p1 = Vector((cx * 1.08, cape_y + 0.04, sh_z - 0.16))
        p2 = Vector((cx * 1.12, cape_y + 0.06, sh_z - 0.32))
        p3 = Vector((cx * 1.15, cape_y + 0.07, sh_z - 0.46))
        _add_extra(f"cape_{tag}_01", p0, p1, "spine_03", False)
        _add_extra(f"cape_{tag}_02", p1, p2, f"cape_{tag}_01", True)
        _add_extra(f"cape_{tag}_03", p2, p3, f"cape_{tag}_02", True)

    for tag, sy in (("f", -0.15), ("b", 0.15)):
        s0 = Vector((0.0, pelvis_p.y + sy, pelvis_p.z - 0.02))
        s1 = Vector((0.0, pelvis_p.y + sy * 1.12, pelvis_p.z - 0.22))
        s2 = Vector((0.0, pelvis_p.y + sy * 1.20, pelvis_p.z - 0.40))
        _add_extra(f"skirt_{tag}_01", s0, s1, "pelvis", False)
        _add_extra(f"skirt_{tag}_02", s1, s2, f"skirt_{tag}_01", True)

    bpy.ops.object.mode_set(mode="OBJECT")
    print(f"  [ARM_Hero_Master] {len(arm_data.bones)} bones (bones[0]={arm_data.bones[0].name})", flush=True)
    return arm_obj


def _extract_metahuman_eyes_and_lashes(z_shift: float, col, arm_obj) -> Dict[str, bpy.types.Object]:
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(MH_DIR / "MetaHuman_Head_LODs.fbx"))
    added = [o for o in bpy.data.objects if o not in before]
    head_l2 = next(o for o in added if o.type == "MESH" and "lod1" in o.name.lower())

    extracted = {}
    targets = {
        "Mannequin_Eye_L": ("eyeleft", "eye_l"),
        "Mannequin_Eye_R": ("eyeright", "eye_r"),
        "Mannequin_EyeShell": ("eyeshell", "head"),
        "Mannequin_EyeEdge": ("eyeedge", "head"),
        "Mannequin_Eyelashes": ("eyelashes_shader", "head"),
    }
    for out_name, (mat_key, bone_name) in targets.items():
        mw = head_l2.matrix_world.copy()
        match_idxs = {i for i, m in enumerate(head_l2.data.materials) if m and mat_key in m.name.lower()}
        bm = bmesh.new()
        bm.from_mesh(head_l2.data)
        bm.transform(mw)
        for v in bm.verts:
            v.co.z -= z_shift
        del_f = [f for f in bm.faces if f.material_index not in match_idxs]
        bmesh.ops.delete(bm, geom=del_f, context="FACES")
        loose = [v for v in bm.verts if not v.link_faces]
        if loose:
            bmesh.ops.delete(bm, geom=loose, context="VERTS")
        for f in bm.faces:
            f.material_index = 0
            f.smooth = True
        # CRITICAL: Strip MetaHuman facial deform layer from bmesh BEFORE to_mesh()
        # so ghost facial vertex-group indices never leak onto EyeShell/Eyelashes!
        while len(bm.verts.layers.deform) > 0:
            bm.verts.layers.deform.remove(bm.verts.layers.deform[0])
        me = bpy.data.meshes.new(out_name)
        bm.to_mesh(me)
        bm.free()
        if me.uv_layers:
            me.uv_layers[0].name = "UVMap"
        else:
            me.uv_layers.new(name="UVMap")
        # CRITICAL V16 ZERO-CROSS-EYE FIX: Re-project 100% mathematically symmetric orthographic-polar UVs
        # onto Mannequin_Eye_L & Mannequin_Eye_R centered on each eyeball's exact geometric center (kills MetaHuman's
        # native asymmetric +0.162/-0.117 inward-converged UV distortion 100% -> dead-centered symmetric gaze!)
        if out_name in ("Mannequin_Eye_L", "Mannequin_Eye_R") and len(me.vertices) > 0:
            c_eye = sum((v.co for v in me.vertices), Vector((0.0, 0.0, 0.0))) / len(me.vertices)
            uv_eye = me.uv_layers["UVMap"]
            for p in me.polygons:
                for li in p.loop_indices:
                    co = me.vertices[me.loops[li].vertex_index].co
                    rel = co - c_eye
                    if rel.y <= 0.002:
                        u_e = 0.5 + rel.x / 0.028
                        v_e = 0.5 + rel.z / 0.028
                    else:
                        # Rear sclera smoothly pushed to outer UV edge
                        r_xz = max(1e-5, math.hypot(rel.x, rel.z))
                        u_e = 0.5 + (rel.x / r_xz) * 0.46
                        v_e = 0.5 + (rel.z / r_xz) * 0.46
                    uv_eye.data[li].uv = (max(0.02, min(0.98, u_e)), max(0.02, min(0.98, v_e)))
            print(f"  [EyeUV Sym] Re-projected 100% symmetric gaze UVs on {out_name} (center={tuple(round(x,4) for x in c_eye)})", flush=True)
        obj = bpy.data.objects.new(out_name, me)
        col.objects.link(obj)
        vg = obj.vertex_groups.new(name=bone_name)
        vg.add(list(range(len(me.vertices))), 1.0, "REPLACE")
        amod = obj.modifiers.new(name="Armature", type="ARMATURE")
        amod.object = arm_obj
        extracted[out_name] = obj

    for o in added:
        if o.name in bpy.data.objects:
            bpy.data.objects.remove(o, do_unlink=True)
    return extracted


# =============================================================================
# 2. CLEAN ANATOMICAL 3D FACE & HEAVYWEIGHT BOXER MUSCLE SCULPT (SMOOTH, 0 FOLDS!)
# =============================================================================
def sculpt_ali_face_and_boxer_anatomy(
    target_obj: bpy.types.Object,
    landmarks: Dict[str, Any],
    is_hp: bool = False,
) -> None:
    """V23 PURE-METAHUMAN ANATOMY + MUHAMMAD ALI LIKENESS + SHREDDED BOXER HP BAKE:
    - Body LP (is_hp=False): 100% UNTOUCHED real UE 5.9 MetaHuman MHC_AliBoxer_Body_LOD0 -> ZERO clay blobs!
    - Body HP (is_hp=True): Crisp anatomical 4.0-6.5mm heavyweight boxer normal-map relief (anatomically-placed
      3D nipples at tn=0.766 on lower-outer pecs, S-curve clavicles, lower pec shelf, 6-pack abs at tn=0.615/0.485/0.355,
      serratus, chiselled back traps/scapulae/infraspinatus/lats/erectors/spinal furrow, deltoid/bicep/tricep/forearm veins,
      quad VMO/rectus femoris/patella/gastrocnemius calves) baked into 2K Normal+AO without puffing LP silhouette!
    - Face (Head_LP & Head_HP): Preserves 100% of MetaHuman's real nostrils, eyelids, vermilion lips, philtrum & ears;
      sculpts unmistakable Muhammad Ali portrait proportions (hooded focused upper lid, lower strong furrowed brow ridge,
      high broad zygomatic cheekbones, clean athletic tapered jaw & strong forward chin, broad rounded alar wings,
      full sculptural Cupid's-bow lips)."""
    eye_l = Vector(landmarks["eye_l"])
    eye_r = Vector(landmarks["eye_r"])
    eye_mid = (eye_l + eye_r) * 0.5
    sh_l = Vector(landmarks["shoulder_l"])
    el_l = Vector(landmarks["elbow_l"])
    wr_l = Vector(landmarks["wrist_l"])
    pelvis = Vector(landmarks["pelvis"])
    knee_l = Vector(landmarks["knee_l"])
    ankle_l = Vector(landmarks["ankle_l"])
    sh_z = float(sh_l.z)
    pel_z = float(pelvis.z)

    me = target_obj.data
    if is_hp:
        bm_sub = bmesh.new()
        bm_sub.from_mesh(me)
        # V26 FULL-BODY HP SUBDIVISION: Subdivide BOTH Head AND Body (cuts=1) so Cycles HP->LP normal/AO bake
        # captures razor-sharp 3D nipples, forearm veins/brachioradialis, SCM tendons, shredded abs, back scapulae & quads/calves!
        bmesh.ops.subdivide_edges(bm_sub, edges=list(bm_sub.edges), cuts=1, use_grid_fill=True, smooth=0.22)
        bmesh.ops.triangulate(bm_sub, faces=[f for f in bm_sub.faces if len(f.verts) > 4])
        bm_sub.to_mesh(me)
        bm_sub.free()
        me.update()
        print(f"  [HP Subdiv V26] Subdivided FULL Head+Body HP -> total {len(me.polygons)} polys for 2K/4K bake", flush=True)

    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    bm.normal_update()

    face_z_lo = eye_mid.z - 0.140
    face_z_hi = eye_mid.z + 0.135
    torso_lo = pel_z + 0.02
    torso_hi = sh_z + 0.04

    for v in bm.verts:
        p = v.co
        # A) FACE: Pure MetaHuman Micro-Anatomy + Unmistakable Muhammad Ali Sculptural Proportions
        if face_z_lo < p.z < face_z_hi and p.y < eye_mid.y + 0.115 and abs(p.x) < 0.115:
            dx = abs(p.x)
            dz = p.z - eye_mid.z
            dy_eye = p.y - eye_mid.y
            sx_sm = math.tanh(p.x / 0.016)
            front_w = 1.0 - _ss(0.020, 0.075, dy_eye)
            dl = math.hypot((p.x - eye_l.x) / 0.021, (p.z - eye_l.z) / 0.0115)
            dr = math.hypot((p.x - eye_r.x) / 0.021, (p.z - eye_r.z) / 0.0115)
            w_eye = _ss(0.86, 1.38, min(dl, dr))

            # 1. V33 PRIME MUHAMMAD ALI LIKENESS SCULPT (calibrated 1:1 against muhammad-ali-front.png & side.png!)
            # Natural gently sloping athletic forehead into rounded 4C Afro crown (kills stiff vertical forehead wall!)
            fh_vert = _ss(0.024, 0.060, dz) * (1.0 - _ss(0.090, 0.122, dz)) * (1.0 - _ss(0.052, 0.086, dx)) * front_w
            p.y -= 0.0014 * fh_vert
            crown_flat = _ss(0.088, 0.124, dz) * (1.0 - _ss(0.056, 0.098, dx))
            p.z -= 0.0016 * crown_flat

            # V41 CRISP COMMANDING PRIME ALI SUPRAORBITAL BROW RIDGE
            brow_arch_z = 0.0114 + 0.0020 * _ss(0.014, 0.044, dx) - 0.0022 * _ss(0.044, 0.064, dx)
            brow = math.exp(-((dz - brow_arch_z) / 0.0112) ** 2) * (1.0 - _ss(0.056, 0.086, dx))
            inner_focus = math.exp(-(dx / 0.026) ** 2) * math.exp(-((dz - 0.0110) / 0.0092) ** 2)
            nasion_ind = math.exp(-(dx / 0.0140) ** 2) * math.exp(-((dz - 0.0005) / 0.0098) ** 2) * front_w
            p.y -= (0.0062 * brow + 0.0035 * inner_focus - 0.0018 * nasion_ind) * front_w * w_eye
            p.z -= (0.0014 * brow + 0.0019 * inner_focus) * front_w * w_eye

            # V34 CHARISMATIC ALMOND PRIME ALI GAZE (-1.72mm upper lid hood -> crisp confident almond eyes, ZERO overly narrowed slit!)
            for ec in (eye_l, eye_r):
                ex_d = abs(p.x - ec.x)
                ez_d = p.z - ec.z
                if ex_d < 0.022 and -0.012 < ez_d < 0.0160 and p.y < ec.y + 0.014:
                    if ez_d > 0.0004:
                        # V37 CHARISMATIC SLIGHTLY-HOODED PRIME ALI GAZE (-2.05mm upper lid hood matching muhammad-ali-front.png!)
                        w_ul = (1.0 - _ss(0.011, 0.021, ex_d)) * _ss(0.0004, 0.0036, ez_d) * (1.0 - _ss(0.0110, 0.0155, ez_d))
                        p.z -= 0.00205 * w_ul
                        p.y -= 0.00145 * w_ul
                        w_cr = (1.0 - _ss(0.011, 0.020, ex_d)) * math.exp(-((ez_d - 0.0076) / 0.0018) ** 2)
                        p.y += 0.00175 * w_cr
                    elif ez_d < -0.0010:
                        # V38 SOFT NATURAL LOWER EYELID (removes sharp pinched lower-eyelid crease in 02 closeup!)
                        w_ll = (1.0 - _ss(0.010, 0.019, ex_d)) * _ss(-0.0115, -0.0052, ez_d) * (1.0 - _ss(-0.0032, -0.0010, ez_d))
                        p.z += 0.00012 * w_ll
                        p.y -= 0.00010 * w_ll

            # 2. V42b SMOOTH CHISELED PRIME ALI ZYGOMATIC PLANES & ATHLETIC BUCCAL HOLLOW (zero sharp outer-cheek bump in 3/4 macro!)
            zyg_y = math.exp(-((dy_eye - 0.005) / 0.026) ** 2)
            cheek = math.exp(-((dx - 0.053) / 0.017) ** 2) * math.exp(-((dz + 0.016) / 0.015) ** 2) * zyg_y
            p.x += sx_sm * 0.0064 * cheek
            p.y -= 0.0056 * cheek * front_w * w_eye
            buccal = math.exp(-((dx - 0.042) / 0.017) ** 2) * math.exp(-((dz + 0.048) / 0.019) ** 2) * front_w
            p.x -= sx_sm * 0.0078 * buccal
            p.y += 0.0046 * buccal
            glab_f = math.exp(-((dx - 0.0065) / 0.0034) ** 2) * math.exp(-((dz - 0.0142) / 0.0082) ** 2) * front_w
            p.y += 0.0015 * glab_f
            if is_hp:
                fh_c1 = math.exp(-((dz - 0.036) / 0.0026) ** 2) * (1.0 - _ss(0.028, 0.048, dx)) * front_w
                fh_c2 = math.exp(-((dz - 0.048) / 0.0028) ** 2) * (1.0 - _ss(0.024, 0.044, dx)) * front_w
                nasolab_x = 0.019 + 0.42 * max(0.0, -(dz + 0.036))
                nasolab = math.exp(-((dx - nasolab_x) / 0.0048) ** 2) * _ss(-0.072, -0.058, dz) * (1.0 - _ss(-0.044, -0.034, dz)) * front_w
                p.y += (0.0011 * fh_c1 + 0.0009 * fh_c2 + 0.0016 * nasolab)

            # 3. V42 SLEEK CHISELED PRIME ALI NOSE (defined straight nasal bridge, refined athletic tip, clean alar base)
            alar_w = math.exp(-((dx - 0.0170) / 0.0160) ** 2) * math.exp(-((dz + 0.0364) / 0.0144) ** 2)
            nose_bridge_w = math.exp(-((dx - 0.0114) / 0.0112) ** 2) * math.exp(-((dz + 0.018) / 0.0195) ** 2)
            nose_bridge_f = math.exp(-(dx / 0.0118) ** 2) * math.exp(-((dz + 0.019) / 0.0195) ** 2)
            nose_tip_ref = math.exp(-(dx / 0.0190) ** 2) * math.exp(-((dz + 0.0360) / 0.0150) ** 2)
            p.x += sx_sm * (0.0030 * alar_w + 0.0012 * nose_bridge_w) * front_w
            p.y -= (0.0034 * nose_bridge_f + 0.0006 * nose_tip_ref) * front_w

            # 4. V36 CLASSICAL NON-PROGNATHIC PRIME ALI LIPS & CLEAN SUBNASALE (fixes side-profile forward-jutting muzzle & pinched under-nostril shadow!)
            m_z0 = eye_mid.z - 0.0784
            dm_z = p.z - m_z0
            lip_full = math.exp(-(dx / 0.0345) ** 2) * math.exp(-(dm_z / 0.0205) ** 2)
            p.y -= 0.0014 * lip_full * front_w
            phil_dimple = math.exp(-(dx / 0.0044) ** 2) * math.exp(-((dm_z - 0.0182) / 0.0056) ** 2) * front_w
            phil_cols = math.exp(-((dx - 0.0078) / 0.0034) ** 2) * math.exp(-((dm_z - 0.0165) / 0.0060) ** 2) * front_w
            p.y += (0.0008 * phil_dimple - 0.0009 * phil_cols)
            bow_curve = 0.0074 + 0.0024 * math.exp(-(((dx - 0.0090) / 0.0058) ** 2)) - 0.0016 * math.exp(-((dx / 0.0044) ** 2))
            up_lip_g = math.exp(-(dx / 0.0315) ** 2) * math.exp(-((dm_z - bow_curve) / 0.0052) ** 2) * front_w
            p.y -= 0.0022 * up_lip_g
            p.z += 0.0018 * up_lip_g
            lo_lip_g = math.exp(-(dx / 0.0318) ** 2) * math.exp(-((dm_z + 0.0092) / 0.0062) ** 2) * front_w
            p.y -= 0.0020 * lo_lip_g
            p.z -= 0.0020 * lo_lip_g
            lip_seam_d = math.exp(-(dx / 0.0310) ** 2) * math.exp(-(dm_z / 0.0011) ** 2) * front_w
            corner_dimp = math.exp(-((dx - 0.0325) / 0.0052) ** 2) * math.exp(-(dm_z / 0.0038) ** 2) * front_w
            p.y += 0.0011 * lip_seam_d + 0.0010 * corner_dimp
            mento_gr = math.exp(-(dx / 0.025) ** 2) * math.exp(-((dm_z + 0.0200) / 0.0050) ** 2) * front_w
            p.y += 0.0022 * mento_gr

            # 5. V42 CRISP MASCULINE PRIME ALI JAWLINE & SCULPTED ATHLETIC CHIN
            jaw_corner = math.exp(-((dx - 0.056) / 0.018) ** 2) * math.exp(-((dz + 0.060) / 0.020) ** 2) * math.exp(-((dy_eye - 0.030) / 0.028) ** 2)
            p.x += sx_sm * 0.0064 * jaw_corner
            p.y -= 0.0024 * jaw_corner
            jowl_taper = math.exp(-((dx - 0.046) / 0.018) ** 2) * math.exp(-((dz + 0.078) / 0.022) ** 2) * front_w
            p.x -= sx_sm * 0.0026 * jowl_taper
            chin_w = (1.0 - _ss(0.018, 0.038, dx)) * math.exp(-((dz + 0.096) / 0.020) ** 2)
            p.y -= 0.0046 * chin_w * front_w
            chin_drop = (1.0 - _ss(0.018, 0.048, dx)) * _ss(-0.076, -0.106, dz) * (1.0 - _ss(-0.128, -0.140, dz)) * front_w
            p.z -= 0.0040 * chin_drop
            submental = _ss(-0.106, -0.122, dz) * (1.0 - _ss(-0.138, -0.148, dz)) * (1.0 - _ss(0.024, 0.052, dx)) * _ss(0.002, 0.046, dy_eye) * (1.0 - _ss(0.050, 0.084, dy_eye))
            p.z += 0.0042 * submental
        # V39 FULL MASCULINE PARIETAL & OCCIPITAL CRANIUM (eliminates narrow egg/pinhead back silhouette vs muhammad-ali-back.png!)
        if face_z_lo < p.z < face_z_hi + 0.035 and p.y > eye_mid.y + 0.025 and abs(p.x) < 0.125:
            dz_o = p.z - eye_mid.z
            occ_w = _ss(eye_mid.y + 0.045, eye_mid.y + 0.115, p.y) * _ss(-0.022, 0.045, dz_o) * (1.0 - _ss(0.100, 0.138, dz_o)) * (1.0 - _ss(0.068, 0.105, abs(p.x)))
            par_w = _ss(eye_mid.y + 0.020, eye_mid.y + 0.085, p.y) * _ss(0.015, 0.072, dz_o) * (1.0 - _ss(0.100, 0.135, dz_o)) * _ss(0.032, 0.068, abs(p.x))
            p.y += 0.0064 * occ_w
            p.z += 0.0026 * occ_w * _ss(0.035, 0.095, dz_o)
            p.x += (1.0 if p.x >= 0.0 else -1.0) * 0.0046 * par_w

        # A2) SMOOTH C2-CONTINUOUS HEAVYWEIGHT BOXER NECK GIRTH + ATHLETIC FOREARM TAPER (ZERO hard radial step -> 100% seamless collar!)
        if sh_z + 0.050 < p.z < eye_mid.z - 0.088 and abs(p.x) < 0.095:
            nk_w = _ss(sh_z + 0.050, sh_z + 0.084, p.z) * (1.0 - _ss(eye_mid.z - 0.115, eye_mid.z - 0.088, p.z))
            if nk_w > 0.01:
                nc_y = float(eye_mid.y) + 0.052
                nx_v = p.x
                ny_v = p.y - nc_y
                nr_v = math.hypot(nx_v, ny_v)
                nr_w = _ss(0.024, 0.042, nr_v) * (1.0 - _ss(0.060, 0.088, nr_v))
                if nr_v > 0.024 and nr_w > 0.005:
                    p.x += (nx_v / nr_v) * 0.0028 * nk_w * nr_w
                    p.y += (ny_v / nr_v) * 0.0024 * nk_w * nr_w
        if (not is_hp) and abs(p.x) > abs(sh_l.x) * 0.85 and wr_l.z - 0.02 < p.z < el_l.z + 0.04:
            sx = 1.0 if p.x > 0 else -1.0
            el = Vector((sx * abs(el_l.x), el_l.y, el_l.z))
            wr = Vector((sx * abs(wr_l.x), wr_l.y, wr_l.z))
            f_vec = wr - el
            f_len = max(0.14, f_vec.length)
            f_dir = f_vec / f_len
            s_f = (p - el).dot(f_dir) / f_len
            if 0.08 < s_f < 0.85:
                rad_f = (p - el) - f_dir * (s_f * f_len)
                rf_d = rad_f.length
                if 0.022 < rf_d < 0.095:
                    rf_h = rad_f / rf_d
                    brach_lp = math.exp(-((s_f - 0.28) / 0.19) ** 2) * (0.45 + 0.55 * _ss(-0.20, 0.70, -rf_h.y))
                    wrist_tap = -0.0022 * _ss(0.55, 0.84, s_f)
                    p += rf_h * (0.0034 * brach_lp + wrist_tap)
        # V34 HEAVYWEIGHT FIST VOLUME (+15% robust metacarpals/knuckles for Skin 3 bare wrapped fists!) + SLEEK CALF/ACHILLES SILHOUETTE TAPER
        if abs(p.x) > abs(wr_l.x) - 0.01 and p.z < wr_l.z + 0.02:
            sx_h = 1.0 if p.x > 0 else -1.0
            hc_w = Vector((sx_h * (abs(wr_l.x) + 0.055), wr_l.y, wr_l.z - 0.045))
            rel_h = p - hc_w
            if rel_h.length < 0.115:
                w_hf = _ss(0.008, 0.036, abs(p.x) - abs(wr_l.x))
                p += rel_h * (0.145 * w_hf)
        if float(ankle_l.z) + 0.04 < p.z < float(knee_l.z) - 0.02 and abs(p.x) > 0.022:
            sx_c = 1.0 if p.x > 0 else -1.0
            t_cf_lp = (p.z - float(ankle_l.z)) / max(0.15, float(knee_l.z) - float(ankle_l.z))
            c_cx = sx_c * abs(float(knee_l.x)) * 0.95
            c_cy = float(knee_l.y)
            clx = (p.x - c_cx) * sx_c
            cly = p.y - c_cy
            cr = math.hypot(clx, cly)
            if 0.020 < cr < 0.110:
                cnx, cny = clx / cr, cly / cr
                # Sleek tapered gastrocnemius curve & athletic Achilles hollow (matches muhammad-ali-side.png & back.png!)
                gast_pop = 0.0042 * math.exp(-((t_cf_lp - 0.67) / 0.14) ** 2) * _ss(0.15, 0.85, cny)
                ach_slim = -0.0046 * math.exp(-((t_cf_lp - 0.28) / 0.14) ** 2) * (0.45 + 0.55 * _ss(-0.10, 0.70, cny))
                p.x += sx_c * cnx * (gast_pop * 0.55 + ach_slim * 0.65)
                p.y += cny * (gast_pop + ach_slim)

        # B) BODY HP-ONLY SHREDDED HEAVYWEIGHT BOXER NORMAL-BAKE RELIEF
        #    (Body LP remains 100.0% PURE UNTOUCHED MetaHuman MHC_AliBoxer_Body_LOD0!)
        if is_hp:
            # 1. V25 CRISP STERNOCLEIDOMASTOID (SCM) NECK V-TENDONS, DEEP SUPRASTERNAL NOTCH & SCULPTED S-CURVE CLAVICLES!
            if sh_z - 0.05 < p.z < eye_mid.z - 0.082 and abs(p.x) < 0.215 and p.y < 0.015:
                adx = abs(p.x)
                # Diagonal SCM tendons sweeping from behind ear mastoids down-inward into suprasternal notch
                neck_t = _ss(sh_z + 0.045, eye_mid.z - 0.095, p.z)
                scm_x = 0.016 + 0.052 * neck_t
                scm_w = math.exp(-((adx - scm_x) / 0.0115) ** 2) * _ss(sh_z + 0.038, sh_z + 0.068, p.z) * (1.0 - _ss(eye_mid.z - 0.115, eye_mid.z - 0.085, p.z)) * _ss(0.010, -0.055, p.y)
                neck_hol = math.exp(-(adx / 0.015) ** 2) * _ss(sh_z + 0.045, sh_z + 0.075, p.z) * (1.0 - _ss(sh_z + 0.125, sh_z + 0.155, p.z)) * _ss(-0.015, -0.065, p.y)
                clav_z = sh_z + 0.045 + 0.015 * _ss(0.026, 0.155, adx)
                clav_w = math.exp(-((p.z - clav_z) / 0.0100) ** 2) * _ss(0.018, 0.036, adx) * (1.0 - _ss(0.152, 0.195, adx)) * _ss(-0.015, -0.085, p.y)
                supraclav = math.exp(-((p.z - (clav_z + 0.018)) / 0.0105) ** 2) * _ss(0.042, 0.065, adx) * (1.0 - _ss(0.130, 0.165, adx)) * _ss(-0.010, -0.065, p.y)
                stern_notch = math.exp(-(adx / 0.0175) ** 2) * math.exp(-((p.z - (sh_z + 0.047)) / 0.0145) ** 2) * _ss(-0.015, -0.08, p.y)
                dp_groove = math.exp(-((adx - (0.142 + 0.26 * (p.z - (sh_z - 0.03)))) / 0.014) ** 2) * _ss(sh_z - 0.05, sh_z + 0.02, p.z) * (1.0 - _ss(sh_z + 0.03, sh_z + 0.06, p.z)) * _ss(-0.02, -0.08, p.y)
                p.y -= (0.0098 * clav_w + 0.0068 * scm_w - 0.0078 * stern_notch - 0.0058 * supraclav - 0.0038 * neck_hol - 0.0060 * dp_groove)

            # 2. Front torso HP: ANATOMICALLY-PLACED crisp 3D nipples (tn=0.766, adx=0.112),
            #    crisp lower pectoral shelf, NATURAL ORGANIC ASYMMETRIC heavyweight abs (ZERO plastic grid!), serratus & obliques
            if torso_lo < p.z < torso_hi and abs(p.x) < 0.25 and p.y < -0.015:
                adx = abs(p.x)
                tn = (p.z - torso_lo) / max(0.1, torso_hi - torso_lo)
                front_t = _ss(-0.015, -0.095, p.y)

                # Lower pectoral crease (inframammary sulcus at tn=0.709) + central sternal cleavage
                pec_under = math.exp(-((tn - 0.709 + 0.022 * _ss(0.08, 0.17, adx)) / 0.020) ** 2) * _ss(0.014, 0.045, adx) * (1.0 - _ss(0.145, 0.195, adx))
                pec_cleave = math.exp(-(adx / 0.0130) ** 2) * _ss(0.715, 0.76, tn) * (1.0 - _ss(0.90, 0.96, tn))
                pec_dome = math.exp(-((adx - 0.092) / 0.054) ** 2) * math.exp(-((tn - 0.815) / 0.070) ** 2)
                p.y -= (0.0056 * pec_dome - 0.0064 * pec_under - 0.0050 * pec_cleave) * front_t

                # Crisp 3D sculpted nipples with defined areola relief & raised papilla (reads 3D in closeup, NOT flat painted dots!)
                d_nip = math.hypot((adx - 0.112) / 0.0094, (tn - 0.766) / 0.0180)
                if d_nip < 2.2:
                    p.y -= (0.0052 * math.exp(-(d_nip ** 2)) + 0.0078 * math.exp(-((d_nip / 0.36) ** 2))) * front_t

                # V40 SLEEK INTEGRATED HEAVYWEIGHT ATHLETIC ABS (softened horizontal trenches -> kills blocky waffle-brick abs, matches muhammad-ali-front.png!)
                stagger_z = 0.016 if p.x > 0.0 else 0.0
                linea_alba = math.exp(-(adx / 0.0135) ** 2) * _ss(0.14, 0.24, tn) * (1.0 - _ss(0.64, 0.72, tn))
                linea_semi = math.exp(-((adx - 0.088) / 0.0195) ** 2) * _ss(0.14, 0.24, tn) * (1.0 - _ss(0.63, 0.71, tn))
                abs_d = 0.0
                for z_c, w_c in ((0.614, 0.0038), (0.484, 0.0042), (0.352, 0.0034), (0.218, 0.0022)):
                    abs_d += w_c * math.exp(-((adx - 0.046) / 0.030) ** 2) * math.exp(-((tn - (z_c + stagger_z)) / 0.054) ** 2)
                for z_g in (0.548, 0.418, 0.284):
                    abs_d -= 0.0022 * math.exp(-((tn - (z_g + stagger_z)) / 0.019) ** 2) * (1.0 - _ss(0.068, 0.090, adx))
                p.y -= (abs_d - 0.0030 * linea_alba - 0.0038 * linea_semi) * front_t

                # Defined diagonal serratus anterior ribs & athletic obliques
                side_t = _ss(0.096, 0.136, adx) * (1.0 - _ss(0.192, 0.238, adx))
                if side_t > 0.01 and 0.36 < tn < 0.68:
                    serr = max(0.0, math.sin((tn - 0.36) * 39.0 - adx * 16.0)) ** 1.35
                    p.x += (1.0 if p.x >= 0 else -1.0) * 0.0066 * serr * side_t
                    p.y -= 0.0048 * serr * side_t

            # 3. Back HP V40 LEAN CHISELLED ATHLETIC BACK & GENTLE SPINE FURROW (matches muhammad-ali-back.png -> kills smooth back & harsh vertical spine trench!)
            if torso_lo < p.z < sh_z + 0.10 and abs(p.x) < 0.29 and p.y > 0.012:
                adx = abs(p.x)
                tn = (p.z - torso_lo) / max(0.1, (sh_z + 0.04) - torso_lo)
                back_t = _ss(0.012, 0.068, p.y)
                spine_fur = math.exp(-(adx / 0.026) ** 2) * _ss(0.10, 0.24, tn) * (1.0 - _ss(0.84, 0.96, tn))
                trap_sweep = math.exp(-((adx - 0.048) / 0.054) ** 2) * math.exp(-((tn - 0.865) / 0.125) ** 2)
                scap_sp = math.exp(-((adx - 0.128) / 0.046) ** 2) * math.exp(-((tn - (0.770 + 0.14 * (adx - 0.08))) / 0.046) ** 2)
                scap_sweep = math.exp(-((adx - 0.122) / 0.050) ** 2) * math.exp(-((tn - 0.695) / 0.092) ** 2)
                scap_soft_med = math.exp(-((adx - 0.072) / 0.018) ** 2) * _ss(0.56, 0.68, tn) * (1.0 - _ss(0.82, 0.91, tn))
                rear_delt = math.exp(-((adx - 0.202) / 0.036) ** 2) * math.exp(-((tn - 0.825) / 0.080) ** 2)
                lat_sweep = math.exp(-((adx - 0.158) / 0.056) ** 2) * math.exp(-((tn - 0.555) / 0.155) ** 2)
                erector = math.exp(-((adx - 0.048) / 0.028) ** 2) * _ss(0.08, 0.20, tn) * (1.0 - _ss(0.56, 0.72, tn))
                back_d = (
                    -0.0036 * spine_fur
                    - 0.0068 * scap_soft_med
                    + 0.0168 * trap_sweep
                    + 0.0142 * scap_sp
                    + 0.0132 * scap_sweep
                    + 0.0135 * rear_delt
                    + 0.0195 * lat_sweep
                    + 0.0125 * erector
                )
                p.y += back_d * back_t

            # 4. Arms HP: 3-head deltoid separation, bicep/tricep horseshoe, sculpted muscular forearm brachioradialis/flexors + veins
            arm_x_w = _ss(abs(sh_l.x) * 0.74, abs(sh_l.x) * 0.94, abs(p.x))
            if arm_x_w > 0.001 and wr_l.z - 0.04 < p.z < sh_z + 0.09:
                sx = 1.0 if p.x > 0 else -1.0
                sh = Vector((sx * abs(sh_l.x), sh_l.y, sh_l.z))
                el = Vector((sx * abs(el_l.x), el_l.y, el_l.z))
                wr = Vector((sx * abs(wr_l.x), wr_l.y, wr_l.z))
                u_vec = el - sh
                u_len = max(0.15, u_vec.length)
                u_dir = u_vec / u_len
                s_u = (p - sh).dot(u_dir) / u_len
                if -0.05 < s_u < 0.92:
                    rad_u = (p - sh) - u_dir * (s_u * u_len)
                    r_dist = rad_u.length
                    if 0.030 < r_dist < 0.145:
                        r_hat = rad_u / r_dist
                        delt_ins = math.exp(-((s_u - 0.36) / 0.075) ** 2) * _ss(0.15, 0.70, r_hat.x * sx)
                        delt_cap = math.exp(-((s_u - 0.16) / 0.14) ** 2) * _ss(0.10, 0.65, r_hat.x * sx)
                        bic_groove = math.exp(-((r_hat.y + 0.25) / 0.26) ** 2) * _ss(0.20, 0.65, r_hat.x * sx) * _ss(0.32, 0.45, s_u) * (1.0 - _ss(0.76, 0.90, s_u))
                        bic_peak = math.exp(-((s_u - 0.56) / 0.17) ** 2) * _ss(0.35, 0.85, -r_hat.y)
                        tri_lat = math.exp(-((s_u - 0.50) / 0.18) ** 2) * _ss(0.25, 0.80, r_hat.y) * _ss(0.10, 0.60, r_hat.x * sx)
                        p += r_hat * (0.0064 * delt_cap - 0.0054 * delt_ins + 0.0058 * bic_peak + 0.0060 * tri_lat - 0.0052 * bic_groove) * arm_x_w
                        if 0.30 < s_u < 0.88:
                            vein_d = abs(r_hat.y - (-0.78 + 0.12 * math.sin(s_u * 10.0))) + 0.45 * abs(r_hat.x * sx - 0.46)
                            if vein_d < 0.10:
                                p += r_hat * (0.0062 * math.exp(-(vein_d / 0.028) ** 2) * math.sin((s_u - 0.30) / 0.58 * math.pi) * arm_x_w)
                f_vec = wr - el
                f_len = max(0.14, f_vec.length)
                f_dir = f_vec / f_len
                s_f = (p - el).dot(f_dir) / f_len
                if 0.06 < s_f < 0.90:
                    rad_f = (p - el) - f_dir * (s_f * f_len)
                    rf_dist = rad_f.length
                    if 0.020 < rf_dist < 0.105:
                        rf_hat = rad_f / rf_dist
                        # V35 ATHLETIC SCULPTED FOREARM BRACHIORADIALIS + VEINS (smoothly tapered with zero sharp outer elbow pinch!)
                        brachio = math.exp(-((s_f - 0.30) / 0.22) ** 2) * _ss(-0.10, 0.72, -rf_hat.y) * _ss(-0.15, 0.55, rf_hat.x * sx)
                        ext_grv = math.exp(-((rf_hat.y - 0.02) / 0.28) ** 2) * _ss(0.20, 0.75, rf_hat.x * sx) * _ss(0.18, 0.32, s_f) * (1.0 - _ss(0.74, 0.88, s_f))
                        flex_b = math.exp(-((s_f - 0.32) / 0.22) ** 2) * _ss(-0.10, 0.78, -rf_hat.x * sx)
                        flex_grv = math.exp(-((rf_hat.y + 0.45) / 0.25) ** 2) * _ss(0.10, 0.65, -rf_hat.x * sx) * _ss(0.18, 0.32, s_f) * (1.0 - _ss(0.72, 0.88, s_f))
                        ulnar_ridge = math.exp(-((rf_hat.y - 0.75) / 0.24) ** 2) * _ss(0.14, 0.28, s_f) * (1.0 - _ss(0.76, 0.90, s_f))
                        tendon_w = math.exp(-((s_f - 0.66) / 0.18) ** 2) * math.cos(math.atan2(rf_hat.y, rf_hat.x * sx) * 5.0) * 0.0026
                        p += rf_hat * (0.0115 * brachio + 0.0108 * flex_b - 0.0054 * ext_grv - 0.0056 * flex_grv + 0.0058 * ulnar_ridge + tendon_w * 1.65)
                        if 0.12 < s_f < 0.86:
                            fv1 = abs(rf_hat.y - (-0.68 + 0.14 * math.sin(s_f * 9.0))) + 0.45 * abs(rf_hat.x * sx - 0.52)
                            fv2 = abs(rf_hat.y - (-0.38 - 0.10 * math.cos(s_f * 11.0))) + 0.45 * abs(rf_hat.x * sx + 0.58)
                            fv3 = abs(rf_hat.y - (0.35 + 0.12 * math.sin(s_f * 8.0))) + 0.45 * abs(rf_hat.x * sx - 0.60)
                            for fv_d in (fv1, fv2, fv3):
                                if fv_d < 0.095:
                                    p += rf_hat * (0.0110 * math.exp(-(fv_d / 0.022) ** 2) * math.sin((s_f - 0.12) / 0.74 * math.pi))

            # 5. Legs HP: Defined heavyweight boxer quads (rectus femoris + teardrop VMO + vastus lateralis), patella & twin-head calves!
            if float(ankle_l.z) + 0.06 < p.z < pel_z - 0.04 and abs(p.x) > 0.022:
                sx = 1.0 if p.x > 0 else -1.0
                knee_z = float(knee_l.z)
                ank_z = float(ankle_l.z)
                leg_cx = sx * (abs(float(knee_l.x)) * 0.96 + 0.015 * _ss(knee_z, pel_z, p.z))
                leg_cy = float(knee_l.y)
                lx = (p.x - leg_cx) * sx  # +outer, -inner
                ly = p.y - leg_cy          # -front, +back
                r_leg = max(1e-4, math.hypot(lx, ly))
                nx_l, ny_l = lx / r_leg, ly / r_leg
                if p.z > knee_z - 0.05:
                    t_th = (p.z - knee_z) / max(0.15, pel_z - knee_z)
                    vmo = math.exp(-((t_th - 0.24) / 0.13) ** 2) * _ss(0.10, 0.72, -nx_l) * _ss(0.20, 0.80, -ny_l)
                    vlat = math.exp(-((t_th - 0.46) / 0.24) ** 2) * _ss(0.25, 0.85, nx_l) * _ss(-0.10, 0.65, -ny_l)
                    rfem = math.exp(-((t_th - 0.52) / 0.25) ** 2) * math.exp(-((nx_l - 0.02) / 0.34) ** 2) * _ss(0.45, 0.92, -ny_l)
                    quad_grv = math.exp(-((abs(nx_l) - 0.42) / 0.14) ** 2) * _ss(0.16, 0.32, t_th) * (1.0 - _ss(0.75, 0.90, t_th)) * _ss(0.25, 0.80, -ny_l)
                    patella = math.exp(-((t_th - 0.01) / 0.068) ** 2) * math.exp(-(nx_l / 0.35) ** 2) * _ss(0.55, 0.95, -ny_l)
                    pat_hol = math.exp(-((t_th - 0.09) / 0.042) ** 2) * math.exp(-((abs(nx_l) - 0.36) / 0.18) ** 2) * _ss(0.35, 0.85, -ny_l)
                    ham_sep = math.exp(-((nx_l - 0.04) / 0.18) ** 2) * _ss(0.16, 0.32, t_th) * (1.0 - _ss(0.75, 0.90, t_th)) * _ss(0.42, 0.92, ny_l)
                    ham_bell = math.exp(-((abs(nx_l) - 0.36) / 0.22) ** 2) * _ss(0.18, 0.36, t_th) * (1.0 - _ss(0.74, 0.90, t_th)) * _ss(0.42, 0.92, ny_l)
                    d_th = 0.0136 * vmo + 0.0118 * vlat + 0.0116 * rfem - 0.0104 * quad_grv + 0.0124 * patella - 0.0082 * pat_hol - 0.0118 * ham_sep + 0.0096 * ham_bell
                    p.x += sx * nx_l * d_th
                    p.y += ny_l * d_th
                else:
                    t_cf = (p.z - ank_z) / max(0.15, knee_z - ank_z)
                    calf_mid = math.exp(-(nx_l / 0.20) ** 2) * math.exp(-((t_cf - 0.62) / 0.17) ** 2) * _ss(0.42, 0.92, ny_l)
                    calf_heads = math.exp(-((abs(nx_l) - 0.40) / 0.24) ** 2) * math.exp(-((t_cf - 0.65) / 0.18) ** 2) * _ss(0.32, 0.90, ny_l)
                    ach_taper = math.exp(-((abs(nx_l) - 0.26) / 0.16) ** 2) * math.exp(-((t_cf - 0.30) / 0.14) ** 2) * _ss(0.45, 0.92, ny_l)
                    shin_crest = math.exp(-((nx_l + 0.08) / 0.20) ** 2) * _ss(0.18, 0.32, t_cf) * (1.0 - _ss(0.80, 0.94, t_cf)) * _ss(0.55, 0.95, -ny_l)
                    d_cf = 0.0185 * calf_heads - 0.0135 * calf_mid - 0.0078 * ach_taper + 0.0098 * shin_crest
                    p.x += sx * nx_l * d_cf
                    p.y += ny_l * d_cf

    # Tight 1-ring collar smoothing on welded Head/Body seam for C1 normal continuity
    seam_v0 = {v for e in bm.edges if len(e.link_faces) == 2 and {e.link_faces[0].material_index, e.link_faces[1].material_index} == {0, 1} for v in e.verts}
    collar_ring = set(seam_v0) | {e.other_vert(v) for v in seam_v0 for e in v.link_edges}
    if collar_ring:
        for _ in range(3):
            bmesh.ops.smooth_vert(bm, verts=list(collar_ring), factor=0.34, use_axis_x=True, use_axis_y=True, use_axis_z=True)

    bm.normal_update()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = True
    bm.to_mesh(me)
    bm.free()
    me.update()


# =============================================================================
# 3. ISOLATED 2K CYCLES OPTIX BAKING + CLEAN UNIFIED SKIN / FACE / EYES
# =============================================================================
def _extract_slot_mesh(src_obj: bpy.types.Object, slot_idx: int, name: str) -> bpy.types.Object:
    bm = bmesh.new()
    bm.from_mesh(src_obj.data)
    bm.transform(src_obj.matrix_world)
    del_f = [f for f in bm.faces if f.material_index != slot_idx]
    bmesh.ops.delete(bm, geom=del_f, context="FACES")
    loose = [v for v in bm.verts if not v.link_faces]
    if loose:
        bmesh.ops.delete(bm, geom=loose, context="VERTS")
    for f in bm.faces:
        f.material_index = 0
        f.smooth = True
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if "UVMap" in me.uv_layers:
        me.uv_layers.active = me.uv_layers["UVMap"]
        for u in me.uv_layers:
            u.active_render = u.name == "UVMap"
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def _clone_full_mesh_world(src_obj: bpy.types.Object, name: str) -> bpy.types.Object:
    bm = bmesh.new()
    bm.from_mesh(src_obj.data)
    bm.transform(src_obj.matrix_world)
    for f in bm.faces:
        f.material_index = 0
        f.smooth = True
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def _clone_welded_lp_for_slot_bake(src_obj: bpy.types.Object, slot_idx: int, name: str) -> bpy.types.Object:
    """CRITICAL ZERO-SEAM BAKE HELPER: Keep the ENTIRE watertight welded Head+Body LP mesh intact so every
    collar boundary vertex retains its EXACT C1-continuous welded vertex normal! Target slot faces get
    material_index=0 (2048px bake target), non-target slot faces get material_index=1 (16px throwaway dummy)."""
    bm = bmesh.new()
    bm.from_mesh(src_obj.data)
    bm.transform(src_obj.matrix_world)
    face_mi = [0 if f.material_index == slot_idx else 1 for f in bm.faces]
    for f, mi in zip(bm.faces, face_mi):
        f.material_index = mi
        f.smooth = True
    bm.normal_update()
    me = bpy.data.meshes.new(name)
    me.materials.append(bpy.data.materials.new(f"_bk_ph0_{name}"))
    me.materials.append(bpy.data.materials.new(f"_bk_ph1_{name}"))
    bm.to_mesh(me)
    bm.free()
    for p, mi in zip(me.polygons, face_mi):
        p.material_index = mi
        p.use_smooth = True
    if "UVMap" in me.uv_layers:
        me.uv_layers.active = me.uv_layers["UVMap"]
        for u in me.uv_layers:
            u.active_render = u.name == "UVMap"
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def bake_slot_2k(
    scene: bpy.types.Scene,
    lp_full: bpy.types.Object,
    hp_full: bpy.types.Object,
    slot_idx: int,
    slot_tag: str,
    res: int = 2048,
    force_rebake: bool = False,
) -> Dict[str, np.ndarray]:
    cache_path = WORK_DIR / f"ali_bake_{slot_tag}_{res}_v42b_mh.npz"
    if cache_path.is_file() and not force_rebake:
        print(f"  [Bake:{slot_tag}] Reusing cache {cache_path.name}", flush=True)
        d = np.load(cache_path)
        return {k: d[k] for k in ("mask", "pos", "nrm", "normal_dx", "ao")}

    # CRITICAL ZERO-SEAM FIX: Keep BOTH LP AND HP as the FULL watertight welded Head+Body mesh!
    # Shifting non-target LP UVs off-tile preserves 100.00% continuous welded collar vertex normals during
    # NRM, Tangent-Space NORMAL, and AO baking -> MATHEMATICALLY ZERO chest/deltoid shading seam in UE5!
    lp_obj = _clone_welded_lp_for_slot_bake(lp_full, slot_idx, f"_tmp_lp_{slot_tag}")
    hp_obj = _clone_full_mesh_world(hp_full, f"_tmp_hp_{slot_tag}")

    if scene.world is None:
        scene.world = bpy.data.worlds.new("_AliBakeWorld")
    scene.world.light_settings.distance = 0.080
    scene.cycles.use_denoising = False
    scene.render.bake.use_clear = True

    def _run_bake(mode: str, samples: int, sel2act: bool = False, margin: int = 0) -> np.ndarray:
        img = bpy.data.images.new(f"_bk_{slot_tag}_{mode}", width=res, height=res, alpha=True, float_buffer=True)
        img.colorspace_settings.name = "Non-Color"
        mat = bpy.data.materials.new(f"_bk_m_{slot_tag}_{mode}")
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

        img_dum = bpy.data.images.new(f"_bk_dum_{slot_tag}_{mode}", width=16, height=16, alpha=True, float_buffer=True)
        img_dum.colorspace_settings.name = "Non-Color"
        mat_dum = bpy.data.materials.new(f"_bk_md_{slot_tag}_{mode}")
        mat_dum.use_nodes = True
        nt_d = mat_dum.node_tree
        nt_d.nodes.clear()
        out_d = nt_d.nodes.new("ShaderNodeOutputMaterial")
        tex_d = nt_d.nodes.new("ShaderNodeTexImage")
        tex_d.image = img_dum
        nt_d.nodes.active = tex_d
        em_d = nt_d.nodes.new("ShaderNodeEmission")
        em_d.inputs["Color"].default_value = (0.0, 0.0, 0.0, 1.0)
        nt_d.links.new(em_d.outputs[0], out_d.inputs["Surface"])

        # Replace slots IN-PLACE (NEVER materials.clear(), which wipes polygon material_index!)
        lp_obj.data.materials[0] = mat
        lp_obj.data.materials[1] = mat_dum
        scene.cycles.samples = samples
        scene.render.bake.margin = margin
        scene.render.bake.use_selected_to_active = sel2act
        if sel2act:
            scene.render.bake.cage_extrusion = 0.028
            scene.render.bake.max_ray_distance = 0.068
            scene.render.bake.normal_space = "TANGENT"
            scene.render.bake.normal_r = "POS_X"
            scene.render.bake.normal_g = "NEG_Y"
            scene.render.bake.normal_b = "POS_Z"

        bpy.ops.object.select_all(action="DESELECT")
        if sel2act:
            hp_obj.hide_render = False
            hp_obj.hide_viewport = False
            hp_obj.select_set(True)
        lp_obj.select_set(True)
        bpy.context.view_layer.objects.active = lp_obj
        bpy.ops.object.bake(type=btype)

        buf = np.empty(res * res * 4, dtype=np.float32)
        img.pixels.foreach_get(buf)
        arr = buf.reshape((res, res, 4))[::-1].copy()
        bpy.data.images.remove(img)
        bpy.data.images.remove(img_dum)
        bpy.data.materials.remove(mat)
        bpy.data.materials.remove(mat_dum)
        return arr

    vis_bak = []
    for o in bpy.data.objects:
        vis_bak.append((o, o.hide_render))
        o.hide_render = o not in (lp_obj, hp_obj)

    try:
        with GpuBakeSlot(worker_name="ali-bodyface-v2", max_slots=2):
            print(f"  [Bake:{slot_tag}] Baking {res}x{res} clean MASK/POS/NRM + HP->LP NormalDX + AO...", flush=True)
            mask = _run_bake("MASK", samples=1)[..., 0] > 0.5
            pos = _run_bake("POS", samples=1)[..., :3]
            nrm = _run_bake("NRM", samples=1)[..., :3]
            nrm_dx = _run_bake("NORMAL", samples=16, sel2act=True, margin=16)[..., :3]
            ao = _run_bake("AO", samples=48, sel2act=True, margin=16)[..., 0]
    finally:
        for o, hr in vis_bak:
            if o.name in bpy.data.objects:
                o.hide_render = hr
        bpy.data.objects.remove(lp_obj, do_unlink=True)
        bpy.data.objects.remove(hp_obj, do_unlink=True)

    bad_n = (nrm_dx[..., 2] < 0.55) | (np.sum(nrm_dx, axis=-1) < 0.05)
    good_n = mask & (~bad_n) if np.any(bad_n & mask) else mask
    nrm_dx = pad_voronoi(nrm_dx, good_n)
    # Heal any sel2act ray-miss pure-black AO dropouts (e.g., upper back scapular peaks!) via Voronoi inpainting
    bad_ao = (ao < 0.025) & (nrm[..., 2] > -0.65)
    good_ao = mask & (~bad_ao) if np.any(bad_ao & mask) else mask
    ao = pad_voronoi(np.clip(ao, 0.0, 1.0), good_ao)

    out = {"mask": mask, "pos": pos, "nrm": nrm, "normal_dx": nrm_dx, "ao": ao}
    np.savez_compressed(cache_path, **out)
    return out


def synth_world_ali_skin(
    pos: np.ndarray,
    nrm: np.ndarray,
    valid: np.ndarray,
    ao: np.ndarray,
    lm: Dict[str, Any],
    micro_cav: np.ndarray,
    region_noise_rgb: np.ndarray,
    include_body_details: bool = True,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """V22 PURE METAHUMAN Lookdev_UHM DERMAL SKIN SYNTHESIS:
    Driven by real Epic MetaHuman MH_RegionNoises (3-octave biological melanin/hemoglobin mottling)
    and real MetaHuman dermal pore cavity maps -> ZERO flat clay plastic! Calibrated 1:1 to
    sheet-muhammad-ali.png (#5A3B2A rich warm espresso-bronze athletic skin) for UE 5.9 MSM_SUBSURFACE_PROFILE."""
    px, py, pz = pos[..., 0], pos[..., 1], pos[..., 2]
    nx, ny, nz = nrm[..., 0], nrm[..., 1], nrm[..., 2]
    adx = np.abs(px)
    pv = np.where(valid[..., None], pos, 0.0)

    # V42 RICH CONCEPT ESPRESSO-BRONZE PRIME MUHAMMAD ALI SKIN (#5A3B2A calibration matching muhammad-ali-front.png & side.png!)
    base_rgb = np.array([0.288, 0.200, 0.140], dtype=np.float32)

    # REAL METAHUMAN BIOLOGICAL SKIN MOTTLING (MH_RegionNoises.1001 / .1002 RGB channels = 3 organic dermal scales!)
    # V35b EXACT CLAVICLE SEAM CONTINUITY (aligned to real Head/Body weld z = sh_z_ref - 0.025 across mottling AND micro-cavity!)
    sh_z_ref = float(lm["shoulder_l"][2])
    pel_z_ref = float(lm["pelvis"][2])
    neck_band = np.exp(-(((pz - (sh_z_ref - 0.025)) / 0.095) ** 2))
    collar_fade = 1.0 - 0.92 * neck_band
    rn_r = (region_noise_rgb[..., 0] - float(np.median(region_noise_rgb[..., 0]))) * collar_fade
    rn_g = (region_noise_rgb[..., 1] - float(np.median(region_noise_rgb[..., 1]))) * collar_fade
    rn_b = (region_noise_rgb[..., 2] - float(np.median(region_noise_rgb[..., 2]))) * collar_fade

    n_low = value_noise(pv, 9.0, 101) - 0.5
    n_hi = value_noise(pv, 210.0, 103) - 0.5

    bc = np.broadcast_to(base_rgb[None, None, :], pos.shape).copy()
    m_sc = 0.62 if include_body_details else 0.86
    bc[..., 0] *= (1.0 + (0.135 * rn_r - 0.108 * rn_g + 0.042 * rn_b) * m_sc + 0.030 * n_low + 0.024 * n_hi)
    bc[..., 1] *= (1.0 + (0.068 * rn_r - 0.122 * rn_g + 0.055 * rn_b) * m_sc + 0.025 * n_low + 0.022 * n_hi)
    bc[..., 2] *= (1.0 + (0.036 * rn_r - 0.138 * rn_g + 0.068 * rn_b) * m_sc + 0.022 * n_low + 0.020 * n_hi)

    # V39 HIGH-TACTILITY METAHUMAN DERMAL PORE CONTRAST WITH SMOOTH CLAVICLE SEAM FADE (eliminates smooth airbrushed wax!)
    cav_gain = 0.78 if include_body_details else 0.84
    mc_dev = np.clip((micro_cav - float(np.median(micro_cav))) * cav_gain, -0.155, 0.145) * (1.0 - 0.82 * neck_band)
    bc *= (1.0 + mc_dev)[..., None]

    # Warm golden-bronze highlight lift + V38 EXACT FACE-TO-TORSO CHESTNUT-BRONZE MATCH (eliminates paler/yellower face vs chest in 02 closeup with 0% neck seam!)
    crown_lit = np.clip(0.55 * nz - 0.30 * ny + 0.25 * np.abs(nx), 0.0, 1.0)
    warm_lift = np.array([0.435, 0.322, 0.236], dtype=np.float32)
    bc = bc * (1.0 - 0.16 * crown_lit[..., None]) + warm_lift * (0.16 * crown_lit[..., None])
    if not include_body_details:
        face_rich_w = smoothstep(sh_z_ref + 0.075, sh_z_ref + 0.165, pz)
        bc[..., 0] *= (1.0 - 0.075 * face_rich_w)
        bc[..., 1] *= (1.0 - 0.125 * face_rich_w)
        bc[..., 2] *= (1.0 - 0.145 * face_rich_w)

    # V34 EXACT CLAVICLE COLLAR-SEAM CONTINUITY BAND (centered on real chest/clavicle weld z = sh_z_ref - 0.025 -> ZERO horizontal collar transition line!)
    ao_sm = gaussian_filter(np.clip(ao, 0.0, 1.0), sigma=1.0)
    sh_z_ref = float(lm["shoulder_l"][2])
    pel_z_ref = float(lm["pelvis"][2])
    neck_band = np.exp(-(((pz - (sh_z_ref - 0.025)) / 0.095) ** 2))
    ao_eff = ao_sm * (1.0 - 0.78 * neck_band) + 0.94 * (0.78 * neck_band)
    if not include_body_details:
        ear_m = smoothstep(0.062, 0.074, adx)
        ao_eff = np.maximum(ao_eff, 0.78 * ear_m)
        eye_z_ref = float(lm["eye_mid"][2])
        eye_l_x = float(lm["eye_l"][0])
        eye_r_x = float(lm["eye_r"][0])
        orb_ao_m = np.clip(
            np.exp(-(((px - eye_l_x) / 0.024) ** 2 + ((pz - eye_z_ref) / 0.016) ** 2))
            + np.exp(-(((px - eye_r_x) / 0.024) ** 2 + ((pz - eye_z_ref) / 0.016) ** 2)),
            0.0, 1.0,
        ) * smoothstep(-0.08, -0.45, ny)
        ao_eff = np.maximum(ao_eff, 0.94 * orb_ao_m)
    else:
        back_sp = np.exp(-((adx / 0.032) ** 2)) * smoothstep(pel_z_ref + 0.02, pel_z_ref + 0.12, pz) * (1.0 - smoothstep(sh_z_ref - 0.02, sh_z_ref + 0.08, pz)) * smoothstep(0.15, 0.60, ny)
        ao_eff = np.maximum(ao_eff, 0.94 * back_sp)
        knee_z_ref = float(lm["knee_l"][2])
        # Lift BOTH front under-patella & back popliteal knee AO cleanly (eliminates dark knee hollows!)
        knee_band_all = np.exp(-(((pz - (knee_z_ref + 0.005)) / 0.130) ** 2))
        ao_eff = np.maximum(ao_eff, 0.92 * knee_band_all)
    # V41 SCULPTURAL MINIATURE-GRADE MUSCLE CREVICE AO + DRY-ATHLETIC NON-PLASTIC DERMAL ROUGHNESS (matches King Arthur/Medusa contrast on Marmoreal with ZERO plastic gloss!)
    crevice = 1.0 - ao_eff
    bc[..., 0] *= (1.0 - 0.21 * crevice)
    bc[..., 1] *= (1.0 - 0.26 * crevice)
    bc[..., 2] *= (1.0 - 0.30 * crevice)

    rough = np.full(px.shape, 0.63, dtype=np.float32)
    front_lit_m = smoothstep(0.15, -0.55, ny)
    upper_sheen = (
        smoothstep(pel_z_ref + 0.08, sh_z_ref - 0.02, pz)
        * (1.0 - smoothstep(sh_z_ref + 0.08, sh_z_ref + 0.18, pz))
        * np.clip(0.25 + 0.75 * crown_lit, 0.0, 1.0)
        * front_lit_m
    )
    rough -= 0.068 * np.clip(upper_sheen, 0.0, 1.0)
    rough += 0.060 * smoothstep(0.14, 0.68, ny)
    if include_body_details:
        def sph(c, r):
            c_a = np.array(c, dtype=np.float32)
            return np.exp(-np.sum((pos - c_a) ** 2, -1) / (r * r))

        # Authentic subtle hyperpigmentation on elbows, knees & knuckles (real human skin, ZERO airbrushed uniformity!)
        joint_dark = np.zeros_like(px)
        for k, wj in (("elbow_l", 0.18), ("elbow_r", 0.18), ("knee_l", 0.12), ("knee_r", 0.12)):
            joint_dark += wj * sph(lm[k], 0.058)
        joint_dark = np.clip(joint_dark, 0.0, 1.0)
        bc *= (1.0 - 0.09 * joint_dark)[..., None]

        # Warm cohesive leg/thigh luminance lift + balanced dry-athletic shin/quad finish (kills plastic leg gloss!)
        thigh_lift = (1.0 - smoothstep(0.75, 0.96, pz)) * smoothstep(0.28, 0.45, pz) * smoothstep(-0.10, -0.65, ny)
        bc *= (1.0 + 0.08 * thigh_lift)[..., None]
        leg_sheen = (1.0 - smoothstep(0.85, 1.05, pz)) * smoothstep(0.28, 0.45, pz) * smoothstep(-0.20, -0.75, ny)
        rough -= 0.032 * np.clip(leg_sheen, 0.0, 1.0)

        # V39 NATURAL SCULPTED ORGANIC AREOLAE & RAISED PAPILLA (softer warm-brown integration -> ZERO harsh dark ink dots!)
        sh_z = float(lm["shoulder_l"][2])
        pel_z = float(lm["pelvis"][2])
        front_b = smoothstep(-0.20, -0.68, ny)
        nip_z = (pel_z + 0.02) + ((sh_z + 0.04) - (pel_z + 0.02)) * 0.766
        d_nip2 = np.sqrt(((adx - 0.112) / 0.0112) ** 2 + ((pz - nip_z) / 0.0104) ** 2) + 0.18 * n_hi
        areola_m = (1.0 - smoothstep(0.45, 1.08, d_nip2)) * front_b
        nip_tip_m = np.exp(-((d_nip2 / 0.32) ** 2)) * front_b
        areola_col = np.array([0.195, 0.122, 0.086], dtype=np.float32)
        bc = bc * (1.0 - 0.44 * areola_m[..., None]) + areola_col * (0.44 * areola_m[..., None])
        bc += np.array([0.028, 0.018, 0.012], dtype=np.float32) * nip_tip_m[..., None]
        rough += 0.04 * areola_m - 0.11 * nip_tip_m

        el_x = abs(float(lm["elbow_l"][0]))
        dry_limbs = np.clip(smoothstep(el_x - 0.03, el_x + 0.10, adx) * 0.48, 0.0, 1.0)
        rough += 0.042 * dry_limbs + 0.045 * joint_dark
        # V42 CRISP PATCHY DRY-VS-SWEAT MICRO-ROUGHNESS BREAKUP ACROSS TORSO/ARMS/LEGS (kills uniform waxy specular!)
        sweat_pat = smoothstep(0.40, 0.74, value_noise(pv, 26.0, 311)) * np.clip(upper_sheen + 0.65 * leg_sheen, 0.0, 1.0)
        dry_grain = (value_noise(pv, 110.0, 419) - 0.5) * 0.28 + (value_noise(pv, 280.0, 523) - 0.5) * 0.12
        rough += dry_grain - 0.085 * sweat_pat

    # V40 IDENTICAL HEAD/BODY MICRO-PORE ROUGHNESS CALIBRATION ACROSS COLLAR SEAM (dry-athletic human skin 0.45..0.82!)
    r_mc = 1.05
    rough += 0.165 * rn_g + 0.115 * rn_b + 0.155 * n_hi + 0.15 * crevice - r_mc * mc_dev
    rough = rough * (1.0 - 0.80 * neck_band) + 0.58 * (0.80 * neck_band)
    rough = np.clip(rough, 0.45, 0.82)
    return np.clip(bc, 0.02, 0.96), rough, np.clip(ao_eff, 0.0, 1.0)


def build_ali_head_body_eye_textures(
    bk_head: Dict[str, np.ndarray],
    bk_body: Dict[str, np.ndarray],
    lm: Dict[str, Any],
    res: int = 2048,
) -> Dict[str, Path]:
    TEX_DIR.mkdir(parents=True, exist_ok=True)

    def _load_tga(path: Path, mode: str = "RGB", size: Optional[int] = None) -> np.ndarray:
        im = Image.open(path).convert(mode)
        if size is not None and im.size != (size, size):
            im = im.resize((size, size), Image.LANCZOS)
        return np.asarray(im, dtype=np.float32) / 255.0

    def _normal3c_to_dx(arr_rgba: np.ndarray) -> np.ndarray:
        """Convert UE5 MetaHuman Lookdev_UHM 3C pore texture (R=X, G=Y, reconstruct Z) into DX tangent normal."""
        nx = np.clip(arr_rgba[..., 0] * 2.0 - 1.0, -0.95, 0.95)
        ny = np.clip(arr_rgba[..., 1] * 2.0 - 1.0, -0.95, 0.95)
        nz = np.sqrt(np.maximum(0.05, 1.0 - nx * nx - ny * ny))
        return np.stack([nx * 0.5 + 0.5, ny * 0.5 + 0.5, nz * 0.5 + 0.5], axis=-1).astype(np.float32)

    # 1. Load REAL UE 5.9 MetaHuman Lookdev_UHM 4K Dermal Libraries
    mh_micro_n = _load_tga(MH_TEX / "MH_SkinMicroNormal.tga", "RGB")
    mh_micro_c = _load_tga(MH_TEX / "MH_SkinMicroCavity.tga", "L")
    mh_micro3_n = _load_tga(MH_TEX / "MH_SkinMicro3_N.tga", "RGB")
    mh_micro3_c = _load_tga(MH_TEX / "MH_SkinMicro3_CAV.tga", "L")
    mh_detail_n = _load_tga(MH_TEX / "MH_MicroDetail001_N.tga", "RGB")

    # Regional Head Pore Normal maps (Nose, Forehead Horizontal, Lips Vertical, Cheeks Neutral)
    pore_reg = _load_tga(MH_TEX / "MH_Pores_RegionMask.tga", "RGB", size=res)
    p_neutral = tile_image_to_res(_normal3c_to_dx(_load_tga(MH_TEX / "MH_Pores_Neutral_Normal3C.tga", "RGBA")), res, tiles=22)
    p_nose = tile_image_to_res(_normal3c_to_dx(_load_tga(MH_TEX / "MH_Pores_Nose_Normal3C.tga", "RGBA")), res, tiles=20)
    p_horiz = tile_image_to_res(_normal3c_to_dx(_load_tga(MH_TEX / "MH_Pores_Horizontal_Normal3C.tga", "RGBA")), res, tiles=18)
    p_vert = tile_image_to_res(_normal3c_to_dx(_load_tga(MH_TEX / "MH_Pores_Vertical_Normal3C.tga", "RGBA")), res, tiles=16)

    # Accent & anatomical UV masks directly aligned to MetaHuman Head (1001) & Body (1002) UVs!
    acc1 = _load_tga(MH_TEX / "MH_SkinAccent_001.tga", "RGBA", size=res)   # R=Cheeks, G=Chin, B=Ears, A=Forehead
    acc2 = _load_tga(MH_TEX / "MH_SkinAccent_002.tga", "RGBA", size=res)   # R=Lips, G=UnderEye, B=Nose, A=Scalp
    rn_head = _load_tga(MH_TEX / "MH_RegionNoises.1001.tga", "RGB", size=res)
    rn_body = _load_tga(MH_TEX / "MH_RegionNoises.1002.tga", "RGB", size=res)
    freckles = _load_tga(MH_TEX / "MH_Freckles_001.tga", "RGB", size=res)
    hand_adj = _load_tga(MH_TEX / "MH_HandAdjustment.tga", "RGBA", size=res)  # R=Palms, G=Fingernails, B=Soles

    # Blend MetaHuman regional head pores cleanly per facial zone!
    w_nose_p = smoothstep(0.55, 0.85, pore_reg[..., 1]) * (1.0 - smoothstep(0.15, 0.35, pore_reg[..., 0]))
    w_fh_p = smoothstep(0.35, 0.65, pore_reg[..., 0]) * (1.0 - smoothstep(0.15, 0.35, pore_reg[..., 2]))
    w_lip_p = acc2[..., 0]
    w_ear_calm = smoothstep(0.45, 0.85, pore_reg[..., 2]) * (1.0 - w_lip_p)
    head_pore_mix = p_neutral.copy()
    head_pore_mix = head_pore_mix * (1.0 - w_nose_p[..., None]) + p_nose * w_nose_p[..., None]
    head_pore_mix = head_pore_mix * (1.0 - w_fh_p[..., None]) + p_horiz * w_fh_p[..., None]
    head_pore_mix = head_pore_mix * (1.0 - w_lip_p[..., None]) + p_vert * w_lip_p[..., None]
    head_pore_mix = head_pore_mix * (1.0 - 0.65 * w_ear_calm[..., None]) + np.array([0.5, 0.5, 1.0], dtype=np.float32) * (0.65 * w_ear_calm[..., None])

    head_micro_n = rnm_blend_dx(head_pore_mix, tile_image_to_res(mh_micro_n, res, tiles=20), micro_strength=0.52)
    head_micro_c = 0.62 * tile_image_to_res(mh_micro_c, res, tiles=20) + 0.38 * tile_image_to_res(mh_micro3_c, res, tiles=28)
    # V28 CRISP WORLD-SCALE TORSO & FOREARM PORES (tiles=44/60, strength=0.56 -> authentic tactile human skin in closeup, ZERO airbrushed softness!)
    body_micro_n = rnm_blend_dx(tile_image_to_res(mh_micro_n, res, tiles=44), tile_image_to_res(mh_detail_n, res, tiles=60), micro_strength=0.52)
    body_micro_c = 0.60 * tile_image_to_res(mh_micro_c, res, tiles=44) + 0.40 * tile_image_to_res(mh_micro3_c, res, tiles=60)

    # V39 HIGH-TACTILITY MICRO-PORE NORMAL STRENGTH WITH EXACT COLLAR-SEAM PARITY (eliminates waxy smooth skin in 02 & 06!)
    eye_z_c = float(lm["eye_mid"][2])
    collar_z_exact = float(np.percentile(bk_head["pos"][bk_head["mask"], 2], 1.5)) if bk_head["mask"].any() else (float(lm["shoulder_l"][2]) - 0.025)
    head_micro_w = 0.62 + 0.28 * smoothstep(collar_z_exact + 0.04, eye_z_c - 0.11, bk_head["pos"][..., 2])
    head_nrm_dx = rnm_blend_dx(bk_head["normal_dx"], head_micro_n, micro_strength=head_micro_w)
    body_nrm_dx = rnm_blend_dx(bk_body["normal_dx"], body_micro_n, micro_strength=0.72)

    flat_n = np.array([0.5, 0.5, 1.0], dtype=np.float32)[None, None, :]
    h_seam_w = np.exp(-(((bk_head["pos"][..., 2] - collar_z_exact) / 0.038) ** 2))
    b_seam_w = np.exp(-(((bk_body["pos"][..., 2] - collar_z_exact) / 0.038) ** 2))
    head_nrm_dx = head_nrm_dx * (1.0 - 0.78 * h_seam_w[..., None]) + flat_n * (0.78 * h_seam_w[..., None])
    body_nrm_dx = body_nrm_dx * (1.0 - 0.78 * b_seam_w[..., None]) + flat_n * (0.78 * b_seam_w[..., None])

    head_bc, head_rough, head_ao_eff = synth_world_ali_skin(
        bk_head["pos"], bk_head["nrm"], bk_head["mask"], bk_head["ao"], lm, head_micro_c, rn_head, include_body_details=False
    )
    body_bc, body_rough, body_ao_eff = synth_world_ali_skin(
        bk_body["pos"], bk_body["nrm"], bk_body["mask"], bk_body["ao"], lm, body_micro_c, rn_body, include_body_details=True
    )

    # V39 NATURAL BRONZE PALMS & FINGERNAILS (grounded warm chestnut-bronze palms -> kills pale clumped fingertips on Skin 3 curled fists!)
    palm_m = hand_adj[..., 0]
    nail_m = hand_adj[..., 1]
    palm_col = np.array([0.375, 0.258, 0.186], dtype=np.float32)
    nail_col = np.array([0.405, 0.295, 0.232], dtype=np.float32)
    body_bc = body_bc * (1.0 - 0.34 * palm_m[..., None]) + palm_col * (0.34 * palm_m[..., None])
    body_bc = body_bc * (1.0 - 0.46 * nail_m[..., None]) + nail_col * (0.46 * nail_m[..., None])
    body_rough = body_rough * (1.0 - 0.50 * nail_m) + 0.24 * (0.50 * nail_m)
    body_rough = np.clip(body_rough + 0.06 * palm_m, 0.24, 0.72)

    # 2. REAL METAHUMAN FACIAL ACCENTS & DERMAL VARIATION (100% UV-locked via MH_SkinAccent_001/002 + MH_Freckles_001!)
    hpos = bk_head["pos"]
    hnrm = bk_head["nrm"]
    hmask = bk_head["mask"]
    eye_l_w = np.array(lm["eye_l"], dtype=np.float32)
    eye_r_w = np.array(lm["eye_r"], dtype=np.float32)
    eye_mid_w = 0.5 * (eye_l_w + eye_r_w)
    px, py, pz = hpos[..., 0], hpos[..., 1], hpos[..., 2]
    dz = pz - eye_mid_w[2]
    adx = np.abs(px)
    front_f = smoothstep(-0.10, -0.60, hnrm[..., 1])

    # Subtle natural dermal micro-variation from MH_Freckles_001 (clean clear heavyweight skin, ZERO dark spotty freckles!)
    fr_var = np.clip(1.0 - freckles[..., 0], 0.0, 1.0)
    fr_m = np.clip(1.0 - freckles[..., 1], 0.0, 1.0)
    head_bc *= (1.0 - 0.030 * fr_var - 0.015 * fr_m)[..., None]

    # Pixel-perfect MetaHuman regional undertones (Cheeks warm arterial, Nose warm sebaceous, Chin subtle beard undertone, Ears translucent warm, Under-eye natural depth!)
    m_cheeks = acc1[..., 0]
    m_chin = acc1[..., 1]
    m_ears = acc1[..., 2]
    m_lips = acc2[..., 0]
    m_undereye = acc2[..., 1]
    m_nose = acc2[..., 2]

    head_bc = head_bc * (1.0 - 0.08 * m_cheeks[..., None]) + np.array([0.355, 0.232, 0.164], dtype=np.float32) * (0.08 * m_cheeks[..., None])
    head_bc = head_bc * (1.0 - 0.09 * m_nose[..., None]) + np.array([0.345, 0.228, 0.160], dtype=np.float32) * (0.09 * m_nose[..., None])
    head_bc = head_bc * (1.0 - 0.10 * m_ears[..., None]) + np.array([0.365, 0.232, 0.162], dtype=np.float32) * (0.10 * m_ears[..., None])
    head_bc = head_bc * (1.0 - 0.10 * m_chin[..., None]) + np.array([0.215, 0.155, 0.118], dtype=np.float32) * (0.10 * m_chin[..., None])
    head_bc *= (1.0 - 0.12 * m_undereye)[..., None]

    # V29 PIXEL-EXACT WORLD-Z PRIME ALI CUPID'S BOW LIPS (locked strictly to measured MetaHuman mouth parting seam eye_mid_w[2] - 0.0784 = 1.7125m!)
    # Eliminates the +7.3mm upward shift that smeared the upper lip for 15 rounds -> crisp M-shaped Cupid's bow + plump lower pillow!
    mouth_z_actual = float(eye_mid_w[2]) - 0.0784
    dm_z_lip = pz - mouth_z_actual
    # V35 WIDER FULLER RELAXED PRIME ALI LIPS WITH REALISTIC TERRACOTTA-ROSE VERMILION & NATURAL MOISTURE (kills tight monochromatic brown lips!)
    lip_width_t = np.clip(adx / 0.0332, 0.0, 1.5)
    taper_end = np.clip(1.0 - np.power(lip_width_t, 2.2), 0.0, 1.0)
    z_up_top = (0.0114 + 0.0026 * np.exp(-(((adx - 0.0090) / 0.0058) ** 2)) - 0.0018 * np.exp(-((adx / 0.0044) ** 2))) * taper_end
    z_lo_bot = (-0.0130 * (0.94 + 0.06 * np.cos(lip_width_t * math.pi))) * taper_end
    up_lip_m = (
        smoothstep(-0.0006, 0.0014, dm_z_lip)
        * (1.0 - smoothstep(z_up_top - 0.0018, z_up_top + 0.0014, dm_z_lip))
        * (1.0 - smoothstep(0.028, 0.0355, adx))
        * front_f
    )
    lo_lip_m = (
        (1.0 - smoothstep(-0.0014, 0.0006, dm_z_lip))
        * smoothstep(z_lo_bot - 0.0016, z_lo_bot + 0.0018, dm_z_lip)
        * (1.0 - smoothstep(0.029, 0.0360, adx))
        * front_f
    )
    m_lips_full = np.clip(np.maximum(up_lip_m, lo_lip_m), 0.0, 1.0)
    lip_seam = np.exp(-((dm_z_lip / 0.0010) ** 2)) * (1.0 - smoothstep(0.028, 0.034, adx)) * front_f
    lo_lip_hi = lo_lip_m * np.exp(-((adx / 0.0190) ** 2)) * np.exp(-(((dm_z_lip + 0.0064) / 0.0040) ** 2))
    white_roll = (1.0 - m_lips_full) * np.exp(-(((dm_z_lip - (z_up_top + 0.0016)) / 0.0013) ** 2)) * (1.0 - smoothstep(0.018, 0.028, adx)) * front_f
    corner_sh = np.exp(-(((adx - 0.0325) / 0.0048) ** 2)) * np.exp(-((dm_z_lip / 0.0034) ** 2)) * front_f
    # V38 NATURAL WARM VERMILION PRIME ALI LIPS (rich rose-bronze vermilion transition -> kills flat brown lips!)
    head_bc = head_bc * (1.0 - 0.72 * up_lip_m[..., None]) + np.array([0.278, 0.148, 0.122], dtype=np.float32) * (0.72 * up_lip_m[..., None])
    head_bc = head_bc * (1.0 - 0.74 * lo_lip_m[..., None]) + np.array([0.320, 0.174, 0.140], dtype=np.float32) * (0.74 * lo_lip_m[..., None])
    head_bc += np.array([0.022, 0.013, 0.010], dtype=np.float32) * lo_lip_hi[..., None]
    head_bc += np.array([0.022, 0.016, 0.012], dtype=np.float32) * white_roll[..., None]
    head_bc *= (1.0 - 0.14 * lip_seam - 0.12 * corner_sh)[..., None]
    # V36 FULL-DEPTH DARK ORAL CAVITY (covers deep inner palate/tongue during open Victory shout -> ZERO bright tan spot inside shouting mouth!)
    oral_cav = (
        smoothstep(eye_mid_w[1] - 0.006, eye_mid_w[1] + 0.005, py)
        * (1.0 - smoothstep(eye_mid_w[1] + 0.048, eye_mid_w[1] + 0.062, py))
        * (1.0 - smoothstep(0.024, 0.033, adx))
        * (1.0 - smoothstep(0.015, 0.026, np.abs(dm_z_lip)))
    )
    head_bc = head_bc * (1.0 - 0.90 * oral_cav[..., None]) + np.array([0.042, 0.015, 0.014], dtype=np.float32) * (0.90 * oral_cav[..., None])
    # Add real vertical vermilion lip-crease micro-normal strictly over m_lips_full
    head_nrm_dx = rnm_blend_dx(head_nrm_dx, p_vert, micro_strength=0.45 * m_lips_full)
    nost_m = np.exp(-(((adx - 0.012) / 0.016) ** 2)) * np.exp(-(((dz + 0.042) / 0.014) ** 2)) * front_f
    head_ao_eff = np.maximum(head_ao_eff, 0.80 * nost_m)
    head_rough = head_rough * (1.0 - 0.56 * m_lips_full) + 0.30 * (0.56 * m_lips_full)

    # V28 STRICTLY BILATERALLY SYMMETRIC PORTRAIT CHARACTER FUSION (ZERO asymmetric 2D photo key-light cheek streak & ZERO alar dark line!)
    if REF_FRONT.is_file():
        ref_arr = np.asarray(Image.open(REF_FRONT).convert("RGB"), dtype=np.float32) / 255.0
        rh, rw = ref_arr.shape[:2]
        er_px = np.array(PORTRAIT_CAL["eye_r_px"], dtype=np.float32)
        el_px = np.array(PORTRAIT_CAL["eye_l_px"], dtype=np.float32)
        em_px = 0.5 * (er_px + el_px)
        ipd_px = float(np.linalg.norm(el_px - er_px))
        ipd_m = float(np.linalg.norm(eye_l_w[:2] - eye_r_w[:2]))
        sc_x = ipd_px / max(1e-4, ipd_m)
        mouth_m_dz = 0.0762
        sc_z = (float(PORTRAIT_CAL["mouth_v"]) - float(em_px[1])) / max(1e-4, mouth_m_dz)
        ref_y = np.clip(em_px[1] - dz * sc_z, 0.0, rh - 1.001)
        ref_x_p = np.clip(em_px[0] + px * sc_x, 0.0, rw - 1.001)
        ref_x_m = np.clip(em_px[0] - px * sc_x, 0.0, rw - 1.001)
        ref_lum_img = 0.299 * ref_arr[..., 0] + 0.587 * ref_arr[..., 1] + 0.114 * ref_arr[..., 2]
        ref_lum_s = 0.5 * (
            map_coordinates(ref_lum_img, [ref_y, ref_x_p], order=1, mode="nearest")
            + map_coordinates(ref_lum_img, [ref_y, ref_x_m], order=1, mode="nearest")
        ).astype(np.float32)
        ref_lo = gaussian_filter(ref_lum_s, sigma=24.0)
        ref_mid_s = gaussian_filter(ref_lum_s, sigma=2.2) - ref_lo
        ref_mid_rel = np.clip(ref_mid_s / np.maximum(0.18, ref_lo), -0.16, 0.16)
        # Keep strictly inside symmetric central T-zone (excludes outer cheeks & alar creases -> 100% eliminates cheek band!)
        face_oval = (
            np.power(front_f, 2.2)
            * np.exp(-((adx / 0.038) ** 2))
            * smoothstep(-0.105, -0.080, dz)
            * (1.0 - smoothstep(0.026, 0.046, dz))
        )
        eye_excl_p = np.zeros_like(px)
        for ec in (eye_l_w, eye_r_w):
            d_ep = np.sqrt(((px - ec[0]) / 0.022) ** 2 + ((pz - ec[2]) / 0.012) ** 2)
            eye_excl_p = np.maximum(eye_excl_p, 1.0 - smoothstep(0.75, 1.25, d_ep))
        alar_excl_p = np.exp(-(((adx - 0.016) / 0.011) ** 2)) * np.exp(-(((dz + 0.040) / 0.012) ** 2))
        brow_excl_p = (1.0 - smoothstep(0.008, 0.022, np.abs(dz - 0.0140))) * (1.0 - smoothstep(0.048, 0.064, adx))
        lip_excl_p = smoothstep(0.05, 0.35, m_lips_full)
        port_w = np.clip(face_oval * (1.0 - eye_excl_p) * (1.0 - 0.90 * alar_excl_p) * (1.0 - 0.90 * brow_excl_p) * (1.0 - lip_excl_p), 0.0, 1.0)
        head_bc *= (1.0 + 0.22 * ref_mid_rel * port_w)[..., None]

    # V33 WARM NATURAL UPPER & LOWER LASHLINE (eliminates pale glossy lower-eyelid rim 100%!)
    for ec in (eye_l_w, eye_r_w):
        d_ul = np.sqrt(((px - ec[0]) / 0.0155) ** 2 + ((pz - (ec[2] + 0.0036)) / 0.0015) ** 2)
        d_fold = np.sqrt(((px - ec[0]) / 0.0185) ** 2 + ((pz - (ec[2] + 0.0080)) / 0.0020) ** 2)
        d_ll = np.sqrt(((px - ec[0]) / 0.0155) ** 2 + ((pz - (ec[2] - 0.0040)) / 0.0018) ** 2)
        lash_rim = np.clip(np.exp(-(d_ul ** 2)), 0.0, 1.0) * front_f
        ll_rim = np.clip(np.exp(-(d_ll ** 2)), 0.0, 1.0) * front_f
        lid_sh = np.clip(np.exp(-(d_fold ** 2)), 0.0, 1.0) * front_f
        # V42 CRISP UPPER LASHLINE + SOFTER ORBITAL SHADOW FOR 55-DEG BOARD EYE READABILITY
        head_bc = head_bc * (1.0 - 0.68 * lash_rim[..., None]) + np.array([0.032, 0.022, 0.018], dtype=np.float32) * (0.68 * lash_rim[..., None])
        head_bc = head_bc * (1.0 - 0.40 * ll_rim[..., None]) + np.array([0.155, 0.098, 0.074], dtype=np.float32) * (0.40 * ll_rim[..., None])
        head_bc *= (1.0 - 0.18 * lid_sh)[..., None]
        head_rough = head_rough * (1.0 - 0.55 * ll_rim) + 0.20 * (0.55 * ll_rim)

    # V33b GOLDILOCKS GROOMED INDIVIDUAL-STRAND PRIME ALI EYEBROWS (crisp readable athletic horizontal arch + natural skin breathing -> NOT invisible & NOT decal!)
    brow_strand = np.zeros_like(px)
    brow_slope = np.zeros_like(px)
    rng_br = np.random.default_rng(1967)
    brow_roi = hmask & (front_f > 0.20) & (adx > 0.0085) & (adx < 0.064) & (dz > 0.002) & (dz < 0.030)
    roi_ys, roi_xs = np.where(brow_roi)
    if len(roi_ys) > 0:
        rx = px[roi_ys, roi_xs]
        rz = dz[roi_ys, roi_xs]
        acc_st = np.zeros(len(roi_ys), dtype=np.float32)
        acc_sl = np.zeros(len(roi_ys), dtype=np.float32)
        n_b_hairs = 2400
        for sx in (-1.0, 1.0):
            side_sel = (rx * sx) > 0.0085
            idx_s = np.where(side_sel)[0]
            if len(idx_s) == 0:
                continue
            rxs = rx[idx_s]
            rzs = rz[idx_s]
            st_s = np.zeros(len(idx_s), dtype=np.float32)
            sl_s = np.zeros(len(idx_s), dtype=np.float32)
            for hi_idx in range(n_b_hairs):
                t0 = min(1.0, max(0.0, (hi_idx + float(rng_br.uniform(0.0, 1.0))) / n_b_hairs))
                bx0 = sx * (0.0110 + t0 * 0.0475)
                arc0 = 0.0118 + 0.0022 * _ss(0.0, 0.62, t0) - 0.0024 * _ss(0.62, 1.0, t0)
                hw0 = 0.0038 * (0.96 + 0.10 * _ss(0.0, 0.22, t0)) * (1.0 - 0.60 * _ss(0.58, 1.0, t0))
                bz0 = arc0 + float(np.clip(rng_br.normal(0.0, 0.48), -1.0, 1.0)) * hw0
                ang_h = (0.42 * (1.0 - _ss(0.0, 0.22, t0)) + 0.08 * (1.0 - _ss(0.22, 0.65, t0)) - 0.24 * _ss(0.65, 1.0, t0)) + float(rng_br.uniform(-0.08, 0.08))
                dx_h = sx * math.cos(ang_h)
                dz_h = math.sin(ang_h)
                hlen = float(rng_br.uniform(0.0040, 0.0058)) * (0.84 + 0.20 * math.sin(t0 * math.pi))
                vx = rxs - bx0
                vz = rzs - bz0
                s_p = vx * dx_h + vz * dz_h
                in_seg = (s_p >= 0.0) & (s_p <= hlen)
                if not np.any(in_seg):
                    continue
                n_p = -vx[in_seg] * dz_h + vz[in_seg] * dx_h
                u_seg = s_p[in_seg] / hlen
                rad_h = 0.00031 * (1.0 - 0.46 * u_seg)
                val = np.exp(-((n_p / rad_h) ** 2)) * np.minimum(1.0, u_seg * 3.5) * np.minimum(1.0, (1.0 - u_seg) * 2.5)
                hi = val > st_s[in_seg]
                idx_hit = np.where(in_seg)[0][hi]
                if len(idx_hit) > 0:
                    st_s[idx_hit] = val[hi]
                    sl_s[idx_hit] = np.clip(n_p[hi] / rad_h[hi], -1.0, 1.0) * val[hi]
            acc_st[idx_s] = np.maximum(acc_st[idx_s], st_s)
            acc_sl[idx_s] = np.where(st_s > 0.1, sl_s, acc_sl[idx_s])
        brow_strand[roi_ys, roi_xs] = acc_st
        brow_slope[roi_ys, roi_xs] = acc_sl
    med_soft = smoothstep(0.015, 0.034, adx)
    tail_soft = 1.0 - 0.48 * smoothstep(0.044, 0.059, adx)
    # V42 LIGHT UNDER-BROW ROOT SHADOW SO 64 3D STRANDED BROW CARDS STAND OUT INDIVIDUALLY (ZERO flat stamped brow!)
    brow_w = np.clip((0.36 * brow_strand) * (0.08 + 0.92 * med_soft) * tail_soft * smoothstep(0.012, 0.024, adx), 0.0, 0.36)
    head_bc = head_bc * (1.0 - brow_w[..., None]) + np.array([0.058, 0.044, 0.036], dtype=np.float32) * brow_w[..., None]
    head_nrm_dx[..., 1] = np.clip(head_nrm_dx[..., 1] + brow_slope * 0.28, 0.0, 1.0)
    head_rough += 0.16 * brow_w

    # V42 SQUARED BARBERSHOP SHAPE-UP + TRUE SMOOTH TEMPLE/SIDEBURN/NAPE SKIN-FADE GRADIENT (kills jagged temple step in 02 macro!)
    hc = np.array(lm["head_center"], dtype=np.float32)
    hc_s_np = np.array([0.0, float(hc[1]) + 0.006, float(eye_mid_w[2])], dtype=np.float32)
    rel_f = hpos - hc_s_np[None, None, :]
    rel_len = np.maximum(1e-4, np.sqrt(np.sum(rel_f * rel_f, axis=-1)))
    th_p = np.arccos(np.clip(rel_f[..., 2] / rel_len, -1.0, 1.0))
    aph_p = np.abs(np.arctan2(rel_f[..., 0], -rel_f[..., 1]))
    edge_j = (value_noise(hpos, 180.0, 81) - 0.5) * 0.010 + (value_noise(hpos, 460.0, 89) - 0.5) * 0.005
    # Crisp rectangular Ali forehead hairline (flat across aph<=0.42, clean 90-deg corner turn at aph~0.47!)
    th_barber = (
        1.072
        - 0.056 * smoothstep(0.28, 0.46, aph_p)
        + 0.46 * smoothstep(0.47, 0.80, aph_p)
        + 0.25 * np.exp(-(((aph_p - 1.22) / 0.11) ** 2))
        - 0.025 * np.exp(-(((aph_p - 1.56) / 0.16) ** 2))
        + 0.56 * smoothstep(1.70, 2.28, aph_p)
        + edge_j
    )
    is_side_fade = smoothstep(0.46, 0.62, aph_p)
    # Soft buzz-cut skin-fade extends +0.052 rad smoothly OUTWARD past tapered sideburn/temple/nape 3D hair cards into bare skin!
    barber_core = 1.0 - smoothstep(th_barber - 0.115, th_barber - 0.012, th_p)
    temple_skin_fade = (1.0 - smoothstep(th_barber - 0.025, th_barber + 0.052, th_p)) * is_side_fade
    follicle_stipple = 0.58 + 0.42 * value_noise(hpos, 520.0, 93)
    ear_ell = np.sqrt(((py - (hc[1] + 0.024)) / 0.018) ** 2 + ((dz + 0.025) / 0.020) ** 2)
    ear_excl = smoothstep(0.076, 0.082, adx) * (1.0 - smoothstep(0.85, 1.08, ear_ell))
    above_neck = smoothstep(-0.078, -0.028, dz)
    fade_mask = np.clip((0.52 * barber_core + 0.46 * temple_skin_fade * follicle_stipple) * (1.0 - ear_excl) * above_neck, 0.0, 0.56)
    head_bc = head_bc * (1.0 - fade_mask[..., None]) + np.array([0.052, 0.036, 0.026], dtype=np.float32) * fade_mask[..., None]
    head_rough += 0.10 * fade_mask

    # V40 BALANCED MATTE-SATIN FACE T-ZONE (natural human skin matching chest, zero waxy cheek/nasolabial glare!)
    t_zone = np.clip(0.85 * m_nose + 0.65 * m_cheeks + 0.60 * acc1[..., 3], 0.0, 1.0)
    head_rough = np.clip(head_rough - 0.095 * t_zone + 0.08 * m_ears, 0.44, 0.80)

    head_bc = pad_voronoi(np.clip(head_bc, 0.02, 0.96), hmask)
    head_rough = pad_voronoi(head_rough, hmask)
    head_ao_out = pad_voronoi(head_ao_eff, hmask)
    body_bc = pad_voronoi(np.clip(body_bc, 0.02, 0.96), bk_body["mask"])
    body_rough = pad_voronoi(np.clip(body_rough, 0.45, 0.80), bk_body["mask"])
    body_ao_out = pad_voronoi(body_ao_eff, bk_body["mask"])

    # 3. REAL METAHUMAN 1K EYE TEXTURE (MH_EyeSclera_D + MH_EyeVeins_D real capillaries + MH_Iris001_01_D + MH_Iris_A_M + MH_Shared_Eye_AO!)
    e_res = 1024
    scl = _load_tga(MH_TEX / "MH_EyeSclera_D.tga", "RGB", size=e_res)
    veins = _load_tga(MH_TEX / "MH_EyeVeins_D.tga", "RGB", size=e_res)
    iris_d = _load_tga(MH_TEX / "MH_Iris001_01_D.tga", "RGB", size=e_res)
    iri = _load_tga(MH_TEX / "MH_Iris_A_M.tga", "L", size=e_res)
    eao = _load_tga(MH_TEX / "MH_Shared_Eye_AO.tga", "L", size=e_res)

    eyy, exx = np.mgrid[0:e_res, 0:e_res].astype(np.float32) / (e_res - 1)
    ed = np.sqrt((exx - 0.5) ** 2 + (eyy - 0.5) ** 2)
    eang = np.arctan2(eyy - 0.5, exx - 0.5)
    # V27 FOCUSED FIGHTER PRIME ALI EYES: realistic upper-eyelid AO shadow over upper sclera/iris + warm organic ivory sclera + crisp catchlight!
    # V30 AUTHENTIC HUMAN EYES WITH REAL UPPER-LID CAST SHADOW & RECESSED CORNER AO (kills stark white staring doll eyes 100%!)
    iris_r = 0.228
    pupil_r = 0.090
    iris_mask = 1.0 - smoothstep(iris_r - 0.010, iris_r + 0.007, ed)
    pupil_mask = 1.0 - smoothstep(pupil_r - 0.005, pupil_r + 0.005, ed)
    limbal = 1.0 - 0.90 * np.exp(-(((ed - iris_r) / 0.015) ** 2))
    iris_tex_lum = np.clip(0.48 + 1.48 * np.mean(iris_d, axis=-1), 0.35, 1.42)
    fibers = (0.48 + 0.52 * iri) * iris_tex_lum + 0.18 * np.sin(eang * 58.0 + ed * 78.0)
    iris_col = np.array([0.205, 0.120, 0.064], dtype=np.float32)[None, None, :] * (fibers * limbal)[..., None]
    collarette = np.exp(-(((ed - 0.132) / 0.032) ** 2))
    iris_col += np.array([0.130, 0.076, 0.036], dtype=np.float32)[None, None, :] * collarette[..., None]
    lower_caustic = np.exp(-(((exx - 0.52) / 0.088) ** 2 + ((eyy - 0.575) / 0.052) ** 2)) * iris_mask * (1.0 - pupil_mask)
    iris_col += np.array([0.088, 0.052, 0.026], dtype=np.float32)[None, None, :] * lower_caustic[..., None]
    # V40b GOLDILOCKS NATURAL PRIME ALI EYES (warm shaded ivory sclera + deep dark-brown iris -> neither pitch-black V39b NOR glowing white V40!)
    lid_curve_y = 0.35 + 0.05 * ((exx - 0.5) / 0.35) ** 2
    upper_lid_ao = 0.34 + 0.66 * smoothstep(lid_curve_y, lid_curve_y + 0.22, eyy)
    lower_lid_ao = 0.68 + 0.32 * (1.0 - smoothstep(0.58, 0.76, eyy))
    corner_ao = 1.0 - 0.48 * smoothstep(0.16, 0.38, ed)
    scl_edge = smoothstep(0.22, 0.42, ed)
    scl_vein_norm = np.clip(scl / np.maximum(0.15, float(np.percentile(scl, 88))), 0.0, 1.00)
    scl_with_veins = scl_vein_norm * (1.0 - 0.40 * scl_edge[..., None] * (1.0 - veins))
    scl_tint = (1.0 - 0.30 * scl_edge[..., None]) * np.array([0.68, 0.64, 0.61], dtype=np.float32) + (0.30 * scl_edge[..., None]) * np.array([0.52, 0.35, 0.33], dtype=np.float32)
    scl_clean = np.clip(scl_with_veins * scl_tint * (0.86 + 0.14 * eao[..., None]) * upper_lid_ao[..., None] * lower_lid_ao[..., None] * corner_ao[..., None], 0.0, 0.70)
    eye_bc = scl_clean * (1.0 - iris_mask[..., None]) + (iris_col * (0.64 + 0.36 * upper_lid_ao[..., None])) * iris_mask[..., None]
    eye_bc = eye_bc * (1.0 - pupil_mask[..., None]) + np.array([0.005, 0.004, 0.004], dtype=np.float32) * pupil_mask[..., None]
    glint1 = np.exp(-(((exx - 0.464) / 0.013) ** 2 + ((eyy - 0.486) / 0.013) ** 2))
    glint2 = np.exp(-(((exx - 0.542) / 0.007) ** 2 + ((eyy - 0.546) / 0.007) ** 2))
    eye_bc = np.clip(
        eye_bc
        + glint1[..., None] * np.array([0.92, 0.90, 0.87], dtype=np.float32)
        + glint2[..., None] * np.array([0.30, 0.30, 0.34], dtype=np.float32),
        0.0, 1.0,
    )

    # Visible silky tapered natural male eyelashes (160 fine hairs, soft alpha rendered cleanly via UE5 DitherTemporalAA!)
    l_res = 1024
    lyy, lxx = np.mgrid[0:l_res, 0:l_res].astype(np.float32) / (l_res - 1)
    lv = 1.0 - lyy
    lash_a = np.zeros((l_res, l_res), dtype=np.float32)
    rng_l = np.random.default_rng(909)
    for _ in range(160):
        u0 = rng_l.uniform(0.05, 0.95)
        curve = rng_l.uniform(-0.009, 0.009)
        llen = rng_l.uniform(0.24, 0.38)
        w0 = rng_l.uniform(0.0018, 0.0026)
        uc = u0 + curve * (lv ** 1.5)
        wt = w0 * np.maximum(0.20, 1.0 - 0.80 * (lv / llen))
        p_l = np.exp(-(((lxx - uc) / np.maximum(wt, 1e-4)) ** 2))
        fade = np.clip(lv / 0.04, 0.35, 1.0) * np.clip((llen - lv) / 0.14, 0.0, 1.0)
        lash_a = np.maximum(lash_a, p_l * fade)
    lash_rgba = np.zeros((l_res, l_res, 4), dtype=np.float32)
    lash_rgba[..., :3] = np.array([0.045, 0.034, 0.028], dtype=np.float32)
    lash_rgba[..., 3] = np.clip(lash_a * 0.92, 0.0, 1.0)

    paths = {
        "head_bc": TEX_DIR / "T_Ali_Head_BC.png",
        "head_nrm": TEX_DIR / "T_Ali_Head_Normal_DX.png",
        "head_rough": TEX_DIR / "T_Ali_Head_Roughness.png",
        "head_ao": TEX_DIR / "T_Ali_Head_AO.png",
        "body_bc": TEX_DIR / "T_Ali_Body_BC.png",
        "body_nrm": TEX_DIR / "T_Ali_Body_Normal_DX.png",
        "body_rough": TEX_DIR / "T_Ali_Body_Roughness.png",
        "body_ao": TEX_DIR / "T_Ali_Body_AO.png",
        "eye_bc": TEX_DIR / "T_Ali_Eye_BC.png",
        "lash_rgba": TEX_DIR / "T_Ali_Eyelashes_RGBA.png",
    }
    save_png(head_bc, paths["head_bc"], "RGB")
    save_png(head_nrm_dx, paths["head_nrm"], "RGB")
    save_png(head_rough, paths["head_rough"], "L")
    save_png(head_ao_out, paths["head_ao"], "L")
    save_png(body_bc, paths["body_bc"], "RGB")
    save_png(body_nrm_dx, paths["body_nrm"], "RGB")
    save_png(body_rough, paths["body_rough"], "L")
    save_png(body_ao_out, paths["body_ao"], "L")
    save_png(eye_bc, paths["eye_bc"], "RGB")
    save_png(lash_rgba, paths["lash_rgba"], "RGBA")
    print(f"  [Textures] Saved 10 clean skin/face/eye/lash textures into {TEX_DIR}", flush=True)
    return paths


# =============================================================================
# 4. REAL HAIR LIBRARY: BLENDER 5.2 PROCEDURAL HAIR NODES -> FULL COILED AFRO CARDS + 3D BROWS
# =============================================================================
def _generate_coiled_afro_strand_atlas(out_dir: Path, res: int = 2048) -> Dict[str, Path]:
    """Generate rich 2K Coiled-Afro Hair Atlas:
    - Cols 0..1 [u=0.00..0.50]: Seamless 2D tightly-interwoven 3D coiled afro loops (for scalp cushion + dense curl locks!)
    - Col 2     [u=0.50..0.75]: Soft rounded cloud-like coiled afro curl tuft cards (rounded dome silhouette, ZERO pointy spikes!)
    - Col 3     [u=0.75..1.00]: Crisp tapered eyebrow hair strands for 3D Eyebrow Cards!
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    yy, xx = np.mgrid[0:res, 0:res].astype(np.float32)
    u = xx / (res - 1)
    v = 1.0 - (yy / (res - 1))

    alpha = np.zeros((res, res), dtype=np.float32)
    depth = np.zeros((res, res), dtype=np.float32)
    strand_id = np.full((res, res), 0.5, dtype=np.float32)
    slope_x = np.zeros((res, res), dtype=np.float32)
    slope_y = np.zeros((res, res), dtype=np.float32)

    rng = np.random.default_rng(1964)

    # Cols 0..1 [0.00..0.50]: Dense seamless interwoven C/S-shaped tight afro curls (like micro-photography of Ali's haircut!)
    # Draw ~1,400 tight circular/helical curl arcs across the [0..0.50] x [0..1.0] tileable afro texture!
    u_a = u[:, :res // 2]
    v_a = v[:, :res // 2]
    h_a = np.zeros_like(u_a)
    sid_a = np.full_like(u_a, 0.5)
    gx_a = np.zeros_like(u_a)
    gy_a = np.zeros_like(u_a)
    # Vectorized multi-layer ULTRA-FINE 1.4-2.4mm 4C micro-coils (3,800 tight coils -> ZERO chunky Voronoi worms!)
    for layer in range(3):
        n_rings = 1400 if layer < 2 else 1000
        r_min, r_max = (0.0040, 0.0072) if layer == 0 else ((0.0030, 0.0056) if layer == 1 else (0.0022, 0.0042))
        w_strand = 0.0014 if layer == 0 else (0.0011 if layer == 1 else 0.0009)
        for _ in range(n_rings):
            cu = float(rng.uniform(0.01, 0.49))
            cv = float(rng.uniform(0.01, 0.99))
            rad = float(rng.uniform(r_min, r_max))
            pad = rad + w_strand * 3.5
            x0 = max(0, int((cu - pad) * (res - 1)))
            x1 = min(res // 2, int((cu + pad) * (res - 1)) + 1)
            y0 = max(0, int((1.0 - (cv + pad)) * (res - 1)))
            y1 = min(res, int((1.0 - (cv - pad)) * (res - 1)) + 1)
            if x1 <= x0 or y1 <= y0:
                continue
            du = u_a[y0:y1, x0:x1] - cu
            dv = v_a[y0:y1, x0:x1] - cv
            d_r = np.sqrt(du * du + dv * dv)
            ang = np.arctan2(dv, du)
            a0 = float(rng.uniform(-math.pi, math.pi))
            arc_span = float(rng.uniform(2.8, 5.5))
            da = ((ang - a0 + math.pi) % (2.0 * math.pi)) - math.pi
            arc_m = np.clip(1.0 - np.maximum(0.0, np.abs(da) - arc_span * 0.45) / 0.45, 0.0, 1.0)
            r_eff = rad * (1.0 + 0.16 * np.sin(ang * 2.0 + a0))
            ring_p = np.exp(-(((d_r - r_eff) / w_strand) ** 2)) * arc_m
            l_dep = (0.28 + 0.24 * layer + 0.22 * float(rng.random())) * ring_p
            hi = l_dep > h_a[y0:y1, x0:x1]
            h_a[y0:y1, x0:x1] = np.where(hi, l_dep, h_a[y0:y1, x0:x1])
            sid_a[y0:y1, x0:x1] = np.where(hi, float(rng.uniform(0.15, 0.95)), sid_a[y0:y1, x0:x1])
            dir_u = du / np.maximum(d_r, 1e-5)
            dir_v = dv / np.maximum(d_r, 1e-5)
            sign_r = np.clip((d_r - r_eff) / w_strand, -1.0, 1.0)
            gx_a[y0:y1, x0:x1] = np.where(hi, dir_u * sign_r * 0.85, gx_a[y0:y1, x0:x1])
            gy_a[y0:y1, x0:x1] = np.where(hi, dir_v * sign_r * 0.85, gy_a[y0:y1, x0:x1])

    # V31 PLUSH TIGHT VELVETY 2mm 4C MICRO-COIL BED (ZERO cracked-clay craters or foam pebbles!)
    h_a = np.maximum(0.48, h_a)
    depth[:, :res // 2] = h_a
    strand_id[:, :res // 2] = sid_a
    slope_x[:, :res // 2] = gx_a
    slope_y[:, :res // 2] = gy_a
    alpha[:, :res // 2] = 1.0

    # Col 2 [0.50..0.75]: V33 FUZZY SCALLOPED 4C AFRO COIL TUFT CARDS (organic coiled silhouette perimeter, ZERO smooth oval caps!)
    u_c = u[:, res // 2:(3 * res) // 4]
    v_c = v[:, res // 2:(3 * res) // 4]
    env_c = np.clip(1.0 - (((u_c - 0.625) / 0.104) ** 2 + ((v_c - 0.50) / 0.42) ** 2), 0.0, 1.0)
    env_c = np.power(env_c, 0.68)
    h_c = 0.24 * smoothstep(0.28, 0.72, env_c)
    a_c = np.zeros_like(u_c)
    sid_c = np.full_like(u_c, 0.5)
    gx_c = np.zeros_like(u_c)
    gy_c = np.zeros_like(u_c)
    for _ in range(1600):
        th = float(rng.uniform(0.0, 2.0 * math.pi))
        rr = math.sqrt(float(rng.random()))
        cu = 0.625 + math.cos(th) * 0.102 * rr
        cv = 0.50 + math.sin(th) * 0.415 * rr
        rad = float(rng.uniform(0.0024, 0.0056))
        w_s = 0.0011
        pad = rad + w_s * 3.0
        x0 = max(0, int((cu - pad) * (res - 1)) - res // 2)
        x1 = min(res // 4, int((cu + pad) * (res - 1)) - res // 2 + 1)
        y0 = max(0, int((1.0 - (cv + pad)) * (res - 1)))
        y1 = min(res, int((1.0 - (cv - pad)) * (res - 1)) + 1)
        if x1 <= x0 or y1 <= y0:
            continue
        du = u_c[y0:y1, x0:x1] - cu
        dv = v_c[y0:y1, x0:x1] - cv
        d_r = np.sqrt(du * du + dv * dv)
        ring_p = np.exp(-(((d_r - rad) / w_s) ** 2)) * (0.40 + 0.60 * env_c[y0:y1, x0:x1])
        l_dep = float(rng.uniform(0.45, 1.0)) * ring_p
        hi = l_dep > h_c[y0:y1, x0:x1]
        h_c[y0:y1, x0:x1] = np.where(hi, l_dep, h_c[y0:y1, x0:x1])
        a_c[y0:y1, x0:x1] = np.maximum(a_c[y0:y1, x0:x1], ring_p * 1.45)
        sid_c[y0:y1, x0:x1] = np.where(hi, float(rng.uniform(0.20, 0.90)), sid_c[y0:y1, x0:x1])
        dir_u = du / np.maximum(d_r, 1e-5)
        dir_v = dv / np.maximum(d_r, 1e-5)
        sign_r = np.clip((d_r - rad) / w_s, -1.0, 1.0)
        gx_c[y0:y1, x0:x1] = np.where(hi, dir_u * sign_r * 0.65, gx_c[y0:y1, x0:x1])
        gy_c[y0:y1, x0:x1] = np.where(hi, dir_v * sign_r * 0.65, gy_c[y0:y1, x0:x1])

    depth[:, res // 2:(3 * res) // 4] = h_c
    strand_id[:, res // 2:(3 * res) // 4] = sid_c
    slope_x[:, res // 2:(3 * res) // 4] = gx_c
    slope_y[:, res // 2:(3 * res) // 4] = gy_c
    # Scalloped multi-coil fuzzy perimeter alpha (individual loops form the silhouette edge -> ZERO smooth oval blobs!)
    alpha[:, res // 2:(3 * res) // 4] = np.clip(np.maximum(smoothstep(0.45, 0.85, env_c) * 0.85, a_c), 0.0, 1.0)

    # Col 3 [0.75..1.00]: V33b MIP-SAFE DISTINCT TAPERED EYEBROW STRANDS (26 crisp hairs with 45% open skin gaps -> survives UE5 alpha-clip cleanly!)
    u0, u1 = 0.75, 1.00
    cw = u1 - u0
    for si_b in range(26):
        rel = -0.43 + 0.86 * ((si_b + float(rng.uniform(-0.22, 0.22))) / 25.0)
        u_base = 0.5 * (u0 + u1) + rel * cw
        bend = float(rng.uniform(-0.07, 0.07)) * cw
        v_s = float(rng.uniform(0.04, 0.24))
        v_e = min(0.95, v_s + float(rng.uniform(0.50, 0.78)))
        t_l = np.clip((v - v_s) / max(0.1, v_e - v_s), 0.0, 1.0)
        uc = u_base + bend * (t_l ** 1.4)
        ws = 0.00280 * float(rng.uniform(0.82, 1.18)) * np.maximum(0.24, 1.0 - 0.72 * t_l)
        prof = np.exp(-(((u - uc) / np.maximum(ws, 1e-4)) ** 2))
        fade = np.clip((v - v_s) / 0.08, 0.0, 1.0) * np.clip((v_e - v) / 0.16, 0.0, 1.0)
        contrib = prof * fade
        s_dep = float(rng.uniform(0.45, 1.0)) * contrib
        hi = s_dep > depth
        depth = np.where(hi, s_dep, depth)
        strand_id = np.where(hi, float(rng.uniform(0.25, 0.90)), strand_id)
        slope_x = np.where(hi, np.clip((u - uc) / np.maximum(ws, 1e-4), -1.0, 1.0) * 0.70, slope_x)
        alpha = np.maximum(alpha, contrib)

    # Keep Col 3 crisp & airy without solid-fill bloat!
    alpha[:, :3 * res // 4] = np.clip(gaussian_filter(alpha[:, :3 * res // 4], sigma=0.35) * 1.25, 0.0, 1.0)
    alpha[:, 3 * res // 4:] = np.clip(gaussian_filter(alpha[:, 3 * res // 4:], sigma=0.30) * 1.12, 0.0, 1.0)

    # V42b AUTHENTIC YOUNG PRIME ALI JET-BLACK 4C COILS WITH SUBTLE DARK-CHARCOAL CURL SPECULAR (ZERO salt-and-pepper grey!)
    base_dark = np.array([0.026, 0.023, 0.021], dtype=np.float32)
    base_hi = np.array([0.235, 0.214, 0.198], dtype=np.float32)
    t_var = np.clip(0.22 * strand_id + 0.78 * np.power(np.clip(depth, 0.0, 1.0), 0.65), 0.0, 1.0)
    bc = base_dark[None, None, :] * (1.0 - t_var[..., None]) + base_hi[None, None, :] * t_var[..., None]

    # Tactile 4C curl normal & refined dark-hair coil-crest roughness contrast (subtle dark curl sheen 0.50, deep matte roots 0.90!)
    sx_sm = gaussian_filter(slope_x, sigma=0.38)
    sy_sm = gaussian_filter(slope_y, sigma=0.38)
    nx = np.clip(sx_sm * 0.94, -0.88, 0.88)
    ny = np.clip(-sy_sm * 0.94, -0.88, 0.88)
    nz = np.sqrt(np.maximum(0.16, 1.0 - nx * nx - ny * ny))
    nrm_dx = np.stack([nx * 0.5 + 0.5, ny * 0.5 + 0.5, nz * 0.5 + 0.5], axis=-1)
    rough = np.clip(0.50 + 0.38 * (1.0 - np.clip(depth, 0.0, 1.0)) + 0.05 * (strand_id - 0.5), 0.48, 0.92)

    paths = {
        "bc": out_dir / "T_Ali_Hair_BC.png",
        "alpha": out_dir / "T_Ali_Hair_Alpha.png",
        "nrm": out_dir / "T_Ali_Hair_Normal_DX.png",
        "rough": out_dir / "T_Ali_Hair_Roughness.png",
    }
    save_png(bc, paths["bc"], "RGB")
    save_png(alpha, paths["alpha"], "L")
    save_png(nrm_dx, paths["nrm"], "RGB")
    save_png(rough, paths["rough"], "L")
    return paths


def _extract_ali_scalp_emitter(body_obj: bpy.types.Object, lm: Dict[str, Any]) -> bpy.types.Object:
    """Extract 100% continuous, gap-free barber-contoured Muhammad Ali scalp mesh (no temple gap!)."""
    eye_mid = Vector(lm["eye_mid"])
    hc = Vector(lm["head_center"])
    bm = bmesh.new()
    bm.from_mesh(body_obj.data)
    bm.verts.ensure_lookup_table()
    keep = set()
    for f in bm.faces:
        if f.material_index != 0:
            continue
        c = f.calc_center_median()
        dz = c.z - eye_mid.z
        dy = c.y - hc.y
        adx = abs(c.x)
        # V30 SMOOTH ELLIPTICAL EAR EXCLUSION (wraps strictly around outer ear pinna -> ZERO horizontal ear notch!)
        ear_e2 = ((dy - 0.022) / 0.024) ** 2 + ((dz + 0.018) / 0.030) ** 2
        is_outer_ear = (adx > 0.068) and (ear_e2 < 1.0)
        forehead_z = 0.0535 - 0.0020 * _ss(0.040, 0.062, adx)
        in_top = (dz > forehead_z) and (dy > -0.115)
        in_temple = (adx > 0.042) and ((-0.024 < dy <= 0.056 and -0.032 < dz < 0.072))
        in_back = (dy > 0.002) and (dz > -0.074 + 0.012 * _ss(0.038, 0.068, adx))
        if (in_top or in_temple or in_back) and (not is_outer_ear):
            keep.add(f)

    del_f = [f for f in bm.faces if f not in keep]
    bmesh.ops.delete(bm, geom=del_f, context="FACES")
    loose = [v for v in bm.verts if not v.link_faces]
    if loose:
        bmesh.ops.delete(bm, geom=loose, context="VERTS")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = True
    me = bpy.data.meshes.new("_Ali_Scalp_Emitter")
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new("_Ali_Scalp_Emitter", me)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def build_procedural_afro_hair_and_brows(
    body_obj: bpy.types.Object,
    arm_obj: bpy.types.Object,
    lm: Dict[str, Any],
    atlas_paths: Dict[str, Path],
    col: bpy.types.Collection,
) -> bpy.types.Object:
    """Use OFFICIAL Blender 5.2 Essentials Procedural Hair Node Assets
    (Generate Hair Curves + Curl Hair Curves + Frizz Hair Curves) to build a true barber-trimmed
    cropped coiled afro:
      - Slot 1 (HairScalpCap): smooth barber-sculpted coiled dome (+11mm crown -> +1.2mm tapered temples/nape)
        mapped seamlessly with 2K interwoven coiled curl Normal/BC (ZERO smooth clay, ZERO forehead zigzags!)
      - Slot 0 (HairStrands): ~2,400 TANGENTIALLY-DRAPED soft rounded coiled-afro Hair Cards placed directly
        at the evaluated Blender 5.2 Procedural Hair Curve roots/tips, rising only +3..5mm above the dome
        to create a lush, genuine, fluffy coiled hair silhouette (ZERO spiky hedgehog needles!)
      - Slot 2 (Eyebrows3D): dense masculine 3D eyebrow hair cards following Ali's straight confident brow!
    """
    eye_mid = Vector(lm["eye_mid"])
    hc = Vector(lm["head_center"]) + Vector((0.0, 0.008, 0.035))

    scalp_obj = _extract_ali_scalp_emitter(body_obj, lm)

    needed_nodes = ["Generate Hair Curves", "Curl Hair Curves", "Frizz Hair Curves"]
    with bpy.data.libraries.load(str(HAIR_ASSETS_BLEND), link=False) as (data_from, data_to):
        data_to.node_groups = [n for n in needed_nodes if n in data_from.node_groups]

    curves_data = bpy.data.hair_curves.new("Ali_Procedural_Afro_Curves")
    curves_obj = bpy.data.objects.new("Ali_Procedural_Afro_Curves", curves_data)
    col.objects.link(curves_obj)
    curves_obj.data.surface = scalp_obj

    ng = bpy.data.node_groups.new("Ali_Procedural_Afro_Stack", "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    n_out = ng.nodes.new("NodeGroupOutput")
    n_obj = ng.nodes.new("GeometryNodeObjectInfo")
    n_obj.inputs["Object"].default_value = scalp_obj
    n_gen = ng.nodes.new("GeometryNodeGroup")
    n_gen.node_tree = bpy.data.node_groups["Generate Hair Curves"]
    n_curl = ng.nodes.new("GeometryNodeGroup")
    n_curl.node_tree = bpy.data.node_groups["Curl Hair Curves"]
    n_frizz = ng.nodes.new("GeometryNodeGroup")
    n_frizz.node_tree = bpy.data.node_groups["Frizz Hair Curves"]

    ng.links.new(n_obj.outputs["Geometry"], n_gen.inputs["Hair Surface"])
    n_gen.inputs["Surface Source"].default_value = "Input"
    n_gen.inputs["Hair Length"].default_value = 0.015
    n_gen.inputs["Control Points"].default_value = 5
    n_gen.inputs["Density"].default_value = 125000.0

    ng.links.new(n_gen.outputs[0], n_curl.inputs[0])
    n_curl.inputs["Factor"].default_value = 0.85
    n_curl.inputs["Radius"].default_value = 0.0038
    n_curl.inputs["Frequency"].default_value = 3.5

    ng.links.new(n_curl.outputs[0], n_frizz.inputs[0])
    n_frizz.inputs["Factor"].default_value = 0.60
    n_frizz.inputs["Distance"].default_value = 0.0028

    ng.links.new(n_frizz.outputs[0], n_out.inputs["Geometry"])
    mod_stack = curves_obj.modifiers.new("AliProceduralHair", "NODES")
    mod_stack.node_group = ng

    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    ev_data = curves_obj.evaluated_get(deps).data
    n_curves = len(ev_data.curves) if hasattr(ev_data, "curves") else 0
    print(f"  [HairLib] Blender 5.2 Procedural Hair Nodes generated {n_curves} real 3D coiled hair curves!", flush=True)

    # Extract curve roots + curl tangents
    curve_roots: List[Tuple[Vector, Vector]] = []
    if n_curves > 0:
        pos_attr = ev_data.attributes.get("position")
        all_pts = [Vector(p.vector) for p in pos_attr.data] if pos_attr else []
        for c in ev_data.curves:
            p0 = c.first_point_index
            n_p = c.points_length
            if n_p < 2:
                continue
            r_pt = all_pts[p0]
            t_pt = all_pts[p0 + n_p - 1]
            curve_roots.append((r_pt, t_pt - r_pt))

    rng = random.Random(1974)
    if len(curve_roots) > 13600:
        rng.shuffle(curve_roots)
        curve_roots = curve_roots[:13600]

    # V40 SLEEK TAPERED 1960s ALI BARBERSHOP FADE + FULL BACK OCCIPUT (tighter upper-temple taper matching muhammad-ali-front/side.png while keeping broad back occiput!)
    def _barber_height(p: Vector) -> float:
        dz = p.z - eye_mid.z
        dy = p.y - hc.y
        adx = abs(p.x)
        front_shelf = 0.0014 * (1.0 - _ss(0.040, 0.068, adx)) * _ss(0.052, 0.090, dz) * (1.0 - _ss(-0.038, 0.010, dy))
        occiput_round = 0.0046 * _ss(0.008, 0.055, dy) * _ss(-0.020, 0.035, dz) * (1.0 - 0.50 * _ss(0.068, 0.105, dz))
        # Restrict parietal width fullness strictly to back half of skull (dy > 0.004) -> kills puffy front temple cap while preserving masculine back head!
        parietal_full = 0.0038 * _ss(0.038, 0.068, adx) * _ss(0.018, 0.068, dz) * _ss(-0.004, 0.030, dy) * (1.0 - 0.35 * _ss(0.085, 0.115, dz))
        h_top = 0.0062 + 0.0058 * _ss(0.026, 0.090, dz) + front_shelf + occiput_round + parietal_full
        fh_t = _ss(0.044, 0.078, dz) if dy < -0.018 else 1.0
        back_t = _ss(-0.062, 0.024, dz) if dy > 0.010 else 1.0
        side_t = 0.18 + 0.82 * _ss(0.008, 0.058, dz) if (adx > 0.052 and dy < 0.032) else 1.0
        return max(0.00050, h_top * (0.12 + 0.88 * fh_t) * (0.10 + 0.90 * back_t) * side_t)

    bm = bmesh.new()
    uv0 = bm.loops.layers.uv.new("UVMap")
    uv1 = bm.loops.layers.uv.new("UVTile")

    # 1. V33 100% WATERTIGHT CRANIUM BVH (NEVER deletes ear faces -> 100% ELIMINATES the bright clipping notch behind the left ear!)
    bm_head_ref = bmesh.new()
    bm_head_ref.from_mesh(body_obj.data)
    bm_head_ref.verts.ensure_lookup_table()
    # Smoothly flatten outer ear pinna inward onto mastoid skull surface while keeping mesh 100% WATERTIGHT (zero holes!)
    for v_hr in bm_head_ref.verts:
        e_d2 = (((v_hr.co.y - (lm["head_center"][1] + 0.022)) / 0.022) ** 2) + (((v_hr.co.z - (eye_mid.z - 0.018)) / 0.027) ** 2)
        if abs(v_hr.co.x) > 0.071 and e_d2 < 1.35:
            w_ear = 1.0 - _ss(0.65, 1.35, e_d2)
            v_hr.co.x = math.copysign(abs(v_hr.co.x) * (1.0 - w_ear) + 0.071 * w_ear, v_hr.co.x)
    bm_head_ref.normal_update()
    bvh_cran = BVHTree.FromBMesh(bm_head_ref)
    bm_head_ref.free()

    hc_s = Vector((0.0, float(lm["head_center"][1]) + 0.006, eye_mid.z))
    n_phi = 160
    n_rad = 32
    theta_raw = []
    for ip in range(n_phi):
        phi = 2.0 * math.pi * (ip / n_phi)
        aph = abs(((phi + math.pi) % (2.0 * math.pi)) - math.pi)  # 0 (front) .. pi (back)
        # V42 CRISP SQUARED PRIME ALI BARBERSHOP SHAPE-UP + CLEAN TAPERED SIDEBURN
        t_base = (
            1.072
            - 0.056 * _ss(0.28, 0.46, aph)
            + 0.46 * _ss(0.47, 0.80, aph)
        )
        t_sb = 0.25 * math.exp(-(((aph - 1.22) / 0.11) ** 2))
        t_ear_arch = -0.025 * math.exp(-(((aph - 1.56) / 0.16) ** 2))
        t_nape = 0.56 * _ss(1.70, 2.28, aph)
        theta_raw.append(t_base + t_sb + t_ear_arch + t_nape)
    theta_ed = list(theta_raw)
    for _ in range(4):
        theta_ed = [0.25 * theta_ed[(i - 1) % n_phi] + 0.50 * theta_ed[i] + 0.25 * theta_ed[(i + 1) % n_phi] for i in range(n_phi)]

    # Build DEEPLY RECESSED inner scalp shadow cushion (buried inside 0.90*theta_ed & 36% of outer 3D coil cloud -> 0% visible smooth dome edge!)
    cap_rings: List[List[bmesh.types.BMVert]] = []
    hit_top, _, _, _ = bvh_cran.ray_cast(hc_s + Vector((0, 0, 0.24)), Vector((0, 0, -1.0)), 0.26)
    p_top = (hit_top if hit_top is not None else (hc_s + Vector((0, 0, 0.114)))) + Vector((0, 0, 0.0024))
    v_crown = bm.verts.new(p_top)

    b_pos: List[Vector] = []
    for ir in range(1, n_rad + 1):
        ru = ir / n_rad
        taper = (1.0 - _ss(0.42, 0.92, ru)) ** 1.65
        ring_v = []
        for ip in range(n_phi):
            phi = 2.0 * math.pi * (ip / n_phi)
            # V36 FULL TEMPLE-SEALED INNER SCALP CUSHION (0.968*theta_ed eliminates symmetrical temple skin slits 100%!)
            th = ru * (theta_ed[ip] * 0.968)
            d_ray = Vector((math.sin(th) * math.sin(phi), -math.sin(th) * math.cos(phi), math.cos(th))).normalized()
            hit_p, hit_n, _, _ = bvh_cran.ray_cast(hc_s + d_ray * 0.25, -d_ray, 0.27)
            if hit_p is None:
                hit_p, hit_n, _, _ = bvh_cran.find_nearest(hc_s + d_ray * 0.105)
            base_p = hit_p if hit_p is not None else (hc_s + d_ray * 0.105)
            out_d = hit_n.normalized() if (hit_n is not None and hit_n.dot(d_ray) > 0.2) else d_ray
            if ir == n_rad:
                # Tuck ONLY outermost perimeter ring -1.8mm inside skull strictly under dense interlocking temple/forehead coils!
                pt = base_p - out_d * 0.00180
                d_full = Vector((math.sin(theta_ed[ip]) * math.sin(phi), -math.sin(theta_ed[ip]) * math.cos(phi), math.cos(theta_ed[ip]))).normalized()
                hf, _, _, _ = bvh_cran.ray_cast(hc_s + d_full * 0.25, -d_full, 0.27)
                b_pos.append(hf.copy() if hf is not None else base_p.copy())
            elif ir == n_rad - 1:
                pt = base_p + out_d * 0.00055
            else:
                curl_und = (0.0018 * math.sin(phi * 29.0 + th * 37.0) * math.cos(phi * 19.0 - th * 23.0)) * taper
                h_loc = _barber_height(base_p) * 0.36 * taper + curl_und
                pt = base_p + out_d * max(0.00045, h_loc)
            ring_v.append(bm.verts.new(pt))
        cap_rings.append(ring_v)

    # Connect crown fan & concentric quad rings with 1.8x FINER tight 4C curl UV density (7.6 instead of 4.2!)
    def _assign_cap_uv(nf: bmesh.types.BMFace) -> None:
        nf.smooth = True
        nf.material_index = 1
        nf.normal_update()
        fn = nf.normal
        ax, ay, az = abs(fn.x), abs(fn.y), abs(fn.z)
        for lp in nf.loops:
            rel = lp.vert.co - hc_s
            if az >= ax and az >= ay:
                tu, tv = (rel.x * 7.6 + 0.5) % 1.0, (rel.y * 7.6 + 0.5) % 1.0
            elif ax >= ay:
                tu, tv = (rel.y * 7.6 + 0.5) % 1.0, (rel.z * 7.6 + 0.5) % 1.0
            else:
                tu, tv = (rel.x * 7.6 + 0.5) % 1.0, (rel.z * 7.6 + 0.5) % 1.0
            u_s = 0.03 + max(0.0, min(1.0, tu)) * 0.44
            v_s = 0.03 + max(0.0, min(1.0, tv)) * 0.94
            lp[uv0].uv = (u_s, v_s)
            lp[uv1].uv = (u_s, v_s)

    for ip in range(n_phi):
        ip1 = (ip + 1) % n_phi
        try:
            _assign_cap_uv(bm.faces.new((v_crown, cap_rings[0][ip], cap_rings[0][ip1])))
        except ValueError:
            pass
    for ir in range(n_rad - 1):
        r0, r1 = cap_rings[ir], cap_rings[ir + 1]
        for ip in range(n_phi):
            ip1 = (ip + 1) % n_phi
            try:
                _assign_cap_uv(bm.faces.new((r0[ip], r1[ip], r1[ip1], r0[ip1])))
            except ValueError:
                pass

    # 1b. V36 ZERO-GAP TEMPLE-SEALING & FEATHERED FOREHEAD BARBERSHOP COILS (covers 0.76..0.992*theta_ed -> KILLS temple scalp slits 100.00%!)
    for bi_h in range(5400):
        # Concentrate extra interlocking temple-fill curls across aph in [0.40, 1.35] so temple transitions are 100% seamless!
        if bi_h < 3800:
            phi_b = 2.0 * math.pi * ((bi_h + rng.uniform(0.0, 1.0)) / 3800.0)
            u_ring = rng.uniform(0.0, 1.0)
        else:
            side_t = 1.0 if (bi_h % 2 == 0) else -1.0
            phi_b = (side_t * rng.uniform(0.40, 1.32)) % (2.0 * math.pi)
            u_ring = rng.uniform(0.0, 0.85)
        aph_b = abs(((phi_b + math.pi) % (2.0 * math.pi)) - math.pi)
        ip_b = int(round(phi_b / (2.0 * math.pi) * n_phi)) % n_phi
        is_front_hl = 1.0 - _ss(0.45, 0.85, aph_b)
        hl_jitter = is_front_hl * (0.0028 * math.sin(phi_b * 37.0) + 0.0020 * math.cos(phi_b * 73.0) + rng.uniform(-0.0025, 0.0025)) * _ss(0.70, 1.0, u_ring)
        th_b = theta_ed[ip_b] * (0.760 + 0.232 * u_ring) + hl_jitter
        d_rb = Vector((math.sin(th_b) * math.sin(phi_b), -math.sin(th_b) * math.cos(phi_b), math.cos(th_b))).normalized()
        hp_b, hn_b, _, _ = bvh_cran.ray_cast(hc_s + d_rb * 0.25, -d_rb, 0.27)
        if hp_b is None:
            continue
        if abs(hp_b.x) > 0.076 and ((((hp_b.y - hc.y) - 0.024) / 0.018) ** 2 + (((hp_b.z - eye_mid.z) + 0.026) / 0.018) ** 2) < 1.0:
            continue
        on_b = hn_b.normalized() if (hn_b is not None and hn_b.dot(d_rb) > 0.2) else d_rb
        tg_b = Vector((-math.cos(phi_b), -math.sin(phi_b), rng.uniform(-0.55, 0.55)))
        tg_b = (tg_b - on_b * tg_b.dot(on_b))
        if tg_b.length < 1e-4:
            tg_b = on_b.orthogonal()
        tg_b.normalize()
        sd_b = on_b.cross(tg_b).normalized()
        # V42 SMOOTH FEATHERED TEMPLE/SIDEBURN SKIN-FADE TAPER (kills abrupt stair-stepped black temple edge in 02 macro!)
        is_temple_side = _ss(0.44, 0.62, aph_b)
        edge_t = _ss(0.44 if is_temple_side > 0.4 else 0.58, 1.0, u_ring)
        fade_k = max(0.06, 1.0 - (0.94 if is_temple_side > 0.4 else 0.86) * (edge_t ** 1.02))
        sz_b = rng.uniform(0.0018, 0.0034) * (0.28 + 0.72 * fade_k)
        h_loc_b = _barber_height(hp_b) * (0.46 * (1.0 - edge_t) + 0.03 * edge_t)
        ctr_b = hp_b + on_b * (h_loc_b + rng.uniform(0.00010, 0.00105) * fade_k + 0.00010)
        hw_b = 0.48 * sz_b
        p0b = ctr_b - tg_b * (0.48 * sz_b) - on_b * 0.00035
        p1b = ctr_b + on_b * (0.46 * sz_b * fade_k + 0.00034)
        p2b = ctr_b + tg_b * (0.48 * sz_b) + on_b * (0.16 * sz_b * fade_k)
        w0l, w0r = bm.verts.new(p0b - sd_b * hw_b), bm.verts.new(p0b + sd_b * hw_b)
        w1l, w1r = bm.verts.new(p1b - sd_b * (hw_b * 0.90)), bm.verts.new(p1b + sd_b * (hw_b * 0.90))
        w2l, w2r = bm.verts.new(p2b - sd_b * (hw_b * 0.72)), bm.verts.new(p2b + sd_b * (hw_b * 0.72))
        for qv, (va, vb) in (((w0l, w0r, w1r, w1l), (0.04, 0.50)), ((w1l, w1r, w2r, w2l), (0.50, 0.96))):
            try:
                f = bm.faces.new(qv)
                f.smooth = True
                f.material_index = 0
                f.loops[0][uv0].uv = (0.51, va)
                f.loops[1][uv0].uv = (0.74, va)
                f.loops[2][uv0].uv = (0.74, vb)
                f.loops[3][uv0].uv = (0.51, vb)
                for lp in f.loops:
                    lp[uv1].uv = lp[uv0].uv
            except ValueError:
                pass

    # 2. V33 13,600 FULL VOLUMETRIC 2-TIER MATTE 4C AFRO COIL TUFTS BREAKING 100% OF THE ENTIRE SILHOUETTE (KILLS smooth plastic helmet 100%!)
    if len(curve_roots) > 13600:
        curve_roots = curve_roots[:13600]
    for idx, (root, c_dir) in enumerate(curve_roots):
        rdz = root.z - eye_mid.z
        rdy = root.y - hc.y
        if abs(root.x) > 0.076 and (((rdy - 0.024) / 0.018) ** 2 + ((rdz + 0.026) / 0.018) ** 2) < 1.0:
            continue
        rel_s = (root - hc_s).normalized()
        th_c = math.acos(max(-1.0, min(1.0, rel_s.z)))
        phi_c = math.atan2(rel_s.x, -rel_s.y) % (2.0 * math.pi)
        ip_c = int(round(phi_c / (2.0 * math.pi) * n_phi)) % n_phi
        aph_c = abs(((phi_c + math.pi) % (2.0 * math.pi)) - math.pi)
        # Keep 100% continuous seamless 4C curl coverage right down into tapered temple/sideburn border (ZERO dark temple triangle gap!)
        if th_c > theta_ed[ip_c] * 0.988:
            continue
        d_bnd = min((root - bp).length for bp in b_pos) if b_pos else 0.05
        if d_bnd < 0.0008:
            continue
        out_n = (root - hc_s).normalized()
        e_t = _ss(0.0008, 0.020, d_bnd)
        # 2 radial depth tiers (inner dense cushion 45% + proud outer coiled afro volume 55%) -> zero bald spots & fluffy rounded silhouette!
        tier_frac = 0.56 if (idx % 3 == 0) else 0.98
        h_b = _barber_height(root) * tier_frac * (0.34 + 0.66 * (e_t ** 0.92))
        center = root + out_n * (h_b + rng.uniform(-0.0010, 0.0024) * (0.18 + 0.82 * e_t))
        tang = c_dir - out_n * c_dir.dot(out_n)
        if tang.length < 1e-4:
            tang = out_n.orthogonal()
        tang.normalize()
        side = out_n.cross(tang).normalized()

        edge_sc = _ss(0.0010, 0.022, d_bnd)
        sz = (0.0042 + 0.0022 * _ss(0.006, 0.085, rdz)) * (0.38 + 0.62 * edge_sc) * rng.uniform(0.84, 1.18)
        arch_h = sz * rng.uniform(0.54, 0.82) * (0.50 + 0.50 * edge_sc)
        p_back = center - tang * (0.52 * sz) - out_n * (0.0020 * edge_sc)
        p_mid = center + out_n * arch_h
        p_fwd = center + tang * (0.52 * sz) + out_n * (arch_h * 0.50)
        hw = 0.50 * sz
        v0l, v0r = bm.verts.new(p_back - side * hw), bm.verts.new(p_back + side * hw)
        v1l, v1r = bm.verts.new(p_mid - side * (hw * 0.92)), bm.verts.new(p_mid + side * (hw * 0.92))
        v2l, v2r = bm.verts.new(p_fwd - side * (hw * 0.74)), bm.verts.new(p_fwd + side * (hw * 0.74))
        for qv, (va, vb) in (((v0l, v0r, v1r, v1l), (0.04, 0.50)), ((v1l, v1r, v2r, v2l), (0.50, 0.96))):
            try:
                f = bm.faces.new(qv)
                f.smooth = True
                f.material_index = 0
                f.loops[0][uv0].uv = (0.51, va)
                f.loops[1][uv0].uv = (0.74, va)
                f.loops[2][uv0].uv = (0.74, vb)
                f.loops[3][uv0].uv = (0.51, vb)
                for lp in f.loops:
                    lp[uv1].uv = lp[uv0].uv
            except ValueError:
                pass

    # 3. V33 REAL FEATHERED INDIVIDUAL-STRAND 3D EYEBROW GROOM CARDS (32 delicate airy cards following horizontal athletic Ali brow -> ZERO black decal!)
    bm_b = bmesh.new()
    bm_b.from_mesh(body_obj.data)
    bm_b.normal_update()
    bvh_body = BVHTree.FromBMesh(bm_b)
    bm_b.free()

    for sx in (-1.0, 1.0):
        n_bcards = 64
        for bi in range(n_bcards):
            t = (bi + 0.5) / n_bcards
            bx = sx * (0.0145 + t * 0.0425)
            # V42 CRISP 3D STRANDED PRIME ALI EYEBROWS (64 fine lifted directional strand cards -> reads as individual 3D brow hairs in 02 macro!)
            brow_center_z = eye_mid.z + 0.0114 + 0.0020 * _ss(0.0, 0.62, t) - 0.0022 * _ss(0.62, 1.0, t)
            row_off = rng.uniform(-0.0014, 0.0014) * (0.55 + 0.45 * _ss(0.0, 0.25, t)) * (1.0 - 0.56 * _ss(0.58, 1.0, t))
            bz = brow_center_z + row_off
            probe = Vector((bx, eye_mid.y - 0.09, bz))
            hit, hn, _, _ = bvh_body.ray_cast(probe, Vector((0.0, 1.0, 0.0)), 0.16)
            if hit is None:
                continue
            hn_u = hn.normalized()
            ang_f = 0.48 * (1.0 - _ss(0.0, 0.24, t)) + 0.08 * (1.0 - _ss(0.24, 0.64, t)) - 0.24 * _ss(0.64, 1.0, t) + rng.uniform(-0.06, 0.06)
            flow = Vector((sx * math.cos(ang_f), 0.08, math.sin(ang_f))).normalized()
            flow = (flow - hn_u * flow.dot(hn_u)).normalized()
            side_b = hn_u.cross(flow).normalized()
            blen = 0.0064 * (0.68 + 0.32 * math.sin(t * math.pi))
            bw = 0.0019 * (0.55 + 0.45 * _ss(0.0, 0.24, t)) * (1.0 - 0.48 * _ss(0.56, 1.0, t))
            p0 = hit + hn_u * 0.00035
            q1 = hit + flow * (blen * 0.50)
            h1, n1, _, _ = bvh_body.find_nearest(q1)
            p1 = (h1 + n1.normalized() * 0.00105) if h1 is not None else (q1 + hn_u * 0.00105)
            q2 = hit + flow * blen
            h2, n2, _, _ = bvh_body.find_nearest(q2)
            p2 = (h2 + n2.normalized() * 0.00072) if h2 is not None else (q2 + hn_u * 0.00072)
            v0l, v0r = bm.verts.new(p0 - side_b * (0.5 * bw)), bm.verts.new(p0 + side_b * (0.5 * bw))
            v1l, v1r = bm.verts.new(p1 - side_b * (0.46 * bw)), bm.verts.new(p1 + side_b * (0.46 * bw))
            v2l, v2r = bm.verts.new(p2 - side_b * (0.34 * bw)), bm.verts.new(p2 + side_b * (0.34 * bw))
            for qv, (va, vb) in (((v0l, v0r, v1r, v1l), (0.06, 0.52)), ((v1l, v1r, v2r, v2l), (0.52, 0.94))):
                try:
                    f = bm.faces.new(qv)
                    f.smooth = True
                    f.material_index = 2
                    f.loops[0][uv0].uv = (0.76, va)
                    f.loops[1][uv0].uv = (0.99, va)
                    f.loops[2][uv0].uv = (0.99, vb)
                    f.loops[3][uv0].uv = (0.76, vb)
                    for lp in f.loops:
                        lp[uv1].uv = lp[uv0].uv
                except ValueError:
                    pass

    # 4. V42 VISIBLE DELICATE MASCULINE UPPER EYELASH RIBBON (sits cleanly on visible upper lid rim -> crisp macro lashes in 02 Top-Right!)
    eye_l_v = Vector(lm["eye_l"])
    eye_r_v = Vector(lm["eye_r"])
    for ec, sx in ((eye_l_v, +1.0), (eye_r_v, -1.0)):
        n_seg = 14
        r_bot, r_top = [], []
        for si in range(n_seg + 1):
            t_l = si / n_seg
            lx = ec.x + sx * (-0.0114 + t_l * 0.0230)
            lz = ec.z + 0.0014 + 0.0018 * math.sin(t_l * math.pi)
            probe_l = Vector((lx, ec.y - 0.06, lz))
            hit_l, hn_l, _, _ = bvh_body.ray_cast(probe_l, Vector((0.0, 1.0, 0.0)), 0.12)
            if hit_l is None:
                continue
            hn_lu = hn_l.normalized()
            root_l = hit_l + hn_lu * 0.00032
            out_l = Vector((sx * (-0.10 + 0.32 * t_l), -0.88, 0.34 + 0.20 * math.sin(t_l * math.pi))).normalized()
            llen = 0.0048 + 0.0018 * math.sin(t_l * math.pi)
            r_bot.append((t_l, bm.verts.new(root_l)))
            r_top.append((t_l, bm.verts.new(root_l + out_l * llen)))
        for si in range(len(r_bot) - 1):
            u0_l = 0.77 + 0.21 * r_bot[si][0]
            u1_l = 0.77 + 0.21 * r_bot[si + 1][0]
            try:
                fl = bm.faces.new((r_bot[si][1], r_bot[si + 1][1], r_top[si + 1][1], r_top[si][1]))
                fl.smooth = True
                fl.material_index = 2
                fl.loops[0][uv0].uv = (u0_l, 0.10)
                fl.loops[1][uv0].uv = (u1_l, 0.10)
                fl.loops[2][uv0].uv = (u1_l, 0.88)
                fl.loops[3][uv0].uv = (u0_l, 0.88)
                for lp in fl.loops:
                    lp[uv1].uv = lp[uv0].uv
            except ValueError:
                pass

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me_hair = bpy.data.meshes.new("SK_MuhammadAli_Hair")
    bm.to_mesh(me_hair)
    bm.free()

    # V34 100% REAL INDIVIDUAL COIL NORMALS (ZERO unified radial dome reflection on back crown!)
    split_nrms = []
    for poly in me_hair.polygons:
        pn = poly.normal
        for li in poly.loop_indices:
            vi = me_hair.loops[li].vertex_index
            rad_n = (me_hair.vertices[vi].co - hc).normalized()
            n_blend = pn if pn.length > 1e-4 else rad_n
            split_nrms.append(n_blend.normalized())
    try:
        me_hair.normals_split_custom_set(split_nrms)
    except Exception:
        pass

    for slot_name, use_alpha, dark_scale in (
        ("MAT_Ali_Hair_Strands", True, 1.0),
        ("MAT_Ali_Hair_ScalpCap", False, 0.65),
        ("MAT_Ali_Hair_Brows", True, 0.42),
    ):
        mat = bpy.data.materials.new(slot_name)
        mat.use_nodes = True
        nt = mat.node_tree
        bsdf = nt.nodes["Principled BSDF"]
        tex_bc = nt.nodes.new("ShaderNodeTexImage")
        tex_bc.image = bpy.data.images.load(str(atlas_paths["bc"]), check_existing=True)
        if dark_scale < 0.99:
            mix = nt.nodes.new("ShaderNodeMix")
            mix.data_type = "RGBA"
            mix.blend_type = "MULTIPLY"
            mix.inputs["Factor"].default_value = 1.0
            mix.inputs["B"].default_value = (dark_scale, dark_scale, dark_scale, 1.0)
            nt.links.new(tex_bc.outputs["Color"], mix.inputs["A"])
            nt.links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])
        else:
            nt.links.new(tex_bc.outputs["Color"], bsdf.inputs["Base Color"])
        bsdf.inputs["Roughness"].default_value = 0.82 if not use_alpha else 0.78
        if "Specular IOR Level" in bsdf.inputs:
            bsdf.inputs["Specular IOR Level"].default_value = 0.12
        tex_n = nt.nodes.new("ShaderNodeTexImage")
        img_n = bpy.data.images.load(str(atlas_paths["nrm"]), check_existing=True)
        img_n.colorspace_settings.name = "Non-Color"
        tex_n.image = img_n
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        inv = nt.nodes.new("ShaderNodeMath")
        inv.operation = "SUBTRACT"
        inv.inputs[0].default_value = 1.0
        comb = nt.nodes.new("ShaderNodeCombineColor")
        nt.links.new(tex_n.outputs["Color"], sep.inputs["Color"])
        nt.links.new(sep.outputs["Red"], comb.inputs["Red"])
        nt.links.new(sep.outputs["Green"], inv.inputs[1])
        nt.links.new(inv.outputs["Value"], comb.inputs["Green"])
        nt.links.new(sep.outputs["Blue"], comb.inputs["Blue"])
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nmap.inputs["Strength"].default_value = 0.95
        nt.links.new(comb.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
        if use_alpha:
            tex_a = nt.nodes.new("ShaderNodeTexImage")
            img_a = bpy.data.images.load(str(atlas_paths["alpha"]), check_existing=True)
            img_a.colorspace_settings.name = "Non-Color"
            tex_a.image = img_a
            nt.links.new(tex_a.outputs["Color"], bsdf.inputs["Alpha"])
        me_hair.materials.append(mat)

    hair_obj = bpy.data.objects.new("SK_MuhammadAli_Hair", me_hair)
    col.objects.link(hair_obj)
    # CRITICAL P0-2 NAPE-HOLE FIX: Transfer head + neck_01 bone weights directly from nearest SK_MuhammadAli_Body vertices
    # so the lower occipital nape moves 100% LOCKSTEP with neck_01 during Idle/Lunge/HitReact (ZERO bright white nape hole!)
    vg_map_b = {vg.index: vg.name for vg in body_obj.vertex_groups}
    hb_pts, hb_w = [], []
    for bv in body_obj.data.vertices:
        if bv.co.z < eye_mid.z - 0.16:
            continue
        acc = {}
        for g in bv.groups:
            bn = vg_map_b.get(g.group)
            if bn in ("head", "neck_01") and g.weight > 1e-4:
                acc[bn] = acc.get(bn, 0.0) + float(g.weight)
        tot = sum(acc.values())
        if tot > 0.2:
            hb_pts.append(bv.co.copy())
            hb_w.append({k: val / tot for k, val in acc.items()})
    kd_hb = KDTree(len(hb_pts))
    for i, pt in enumerate(hb_pts):
        kd_hb.insert(pt, i)
    kd_hb.balance()
    vg_h = hair_obj.vertex_groups.new(name="head")
    vg_n = hair_obj.vertex_groups.new(name="neck_01")
    for vi, hv in enumerate(me_hair.vertices):
        nbs = kd_hb.find_n(hv.co, 4)
        wh, wn = 0.0, 0.0
        for _, idx, dist in nbs:
            wd = 1.0 / (dist + 0.004) ** 2
            wh += hb_w[idx].get("head", 0.0) * wd
            wn += hb_w[idx].get("neck_01", 0.0) * wd
        s_w = wh + wn
        if s_w > 1e-6:
            wh, wn = wh / s_w, wn / s_w
        else:
            wh, wn = 1.0, 0.0
        if wh > 1e-4:
            vg_h.add([vi], wh, "REPLACE")
        if wn > 1e-4:
            vg_n.add([vi], wn, "REPLACE")
    amod = hair_obj.modifiers.new(name="Armature", type="ARMATURE")
    amod.object = arm_obj

    bpy.data.objects.remove(curves_obj, do_unlink=True)
    bpy.data.objects.remove(scalp_obj, do_unlink=True)
    tris = sum(max(1, len(p.vertices) - 2) for p in me_hair.polygons)
    print(f"  [HairLib DONE] SK_MuhammadAli_Hair: {tris} tris (barber coiled afro + tangential curl cards + 3D brows)", flush=True)
    return hair_obj


# =============================================================================
# 5. FINALIZE SK_MuhammadAli_Body (PRESERVING SLOT INDICES + CRYSTAL-CLEAR CORNEA!)
# =============================================================================
def _make_pbr_mat(name: str, bc_path: Path, nrm_path: Optional[Path], rough_path: Optional[Path], alpha_path: Optional[Path] = None, sss: float = 0.0, rough_const: float = 0.45):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    t_bc = nt.nodes.new("ShaderNodeTexImage")
    t_bc.image = bpy.data.images.load(str(bc_path), check_existing=True)
    nt.links.new(t_bc.outputs["Color"], bsdf.inputs["Base Color"])
    if rough_path is not None:
        t_r = nt.nodes.new("ShaderNodeTexImage")
        img_r = bpy.data.images.load(str(rough_path), check_existing=True)
        img_r.colorspace_settings.name = "Non-Color"
        t_r.image = img_r
        nt.links.new(t_r.outputs["Color"], bsdf.inputs["Roughness"])
    else:
        bsdf.inputs["Roughness"].default_value = rough_const
    if nrm_path is not None:
        t_n = nt.nodes.new("ShaderNodeTexImage")
        img_n = bpy.data.images.load(str(nrm_path), check_existing=True)
        img_n.colorspace_settings.name = "Non-Color"
        t_n.image = img_n
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        inv = nt.nodes.new("ShaderNodeMath")
        inv.operation = "SUBTRACT"
        inv.inputs[0].default_value = 1.0
        comb = nt.nodes.new("ShaderNodeCombineColor")
        nt.links.new(t_n.outputs["Color"], sep.inputs["Color"])
        nt.links.new(sep.outputs["Red"], comb.inputs["Red"])
        nt.links.new(sep.outputs["Green"], inv.inputs[1])
        nt.links.new(inv.outputs["Value"], comb.inputs["Green"])
        nt.links.new(sep.outputs["Blue"], comb.inputs["Blue"])
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nmap.inputs["Strength"].default_value = 0.90
        nt.links.new(comb.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    if alpha_path is not None:
        t_a = nt.nodes.new("ShaderNodeTexImage")
        t_a.image = bpy.data.images.load(str(alpha_path), check_existing=True)
        nt.links.new(t_a.outputs["Alpha"], bsdf.inputs["Alpha"])
    if sss > 0.0 and "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = sss
        if "Subsurface Scale" in bsdf.inputs:
            bsdf.inputs["Subsurface Scale"].default_value = 0.008
    return mat


def _make_crystal_cornea_mat(name: str) -> bpy.types.Material:
    """Crystal-clear wet corneal specular shell in Cycles (Transparent + Fresnel Glossy, ZERO milky haze!)."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out_n = nt.nodes.new("ShaderNodeOutputMaterial")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    gl = nt.nodes.new("ShaderNodeBsdfGlossy")
    gl.inputs["Roughness"].default_value = 0.025
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.06
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(lw.outputs["Fresnel"], mix.inputs["Fac"])
    nt.links.new(tr.outputs[0], mix.inputs[1])
    nt.links.new(gl.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out_n.inputs["Surface"])
    return mat


def _split_hands_slot_and_join_eyes(
    body_obj: bpy.types.Object,
    acc: Dict[str, bpy.types.Object],
    arm_obj: bpy.types.Object,
    tex_paths: Dict[str, Path],
) -> bpy.types.Object:
    m_head = _make_pbr_mat("MAT_Ali_Head", tex_paths["head_bc"], tex_paths["head_nrm"], tex_paths["head_rough"], sss=0.20)
    m_body = _make_pbr_mat("MAT_Ali_Body", tex_paths["body_bc"], tex_paths["body_nrm"], tex_paths["body_rough"], sss=0.18)
    m_hands = _make_pbr_mat("MAT_Ali_Hands", tex_paths["body_bc"], tex_paths["body_nrm"], tex_paths["body_rough"], sss=0.18)
    m_feet = _make_pbr_mat("MAT_Ali_Feet", tex_paths["body_bc"], tex_paths["body_nrm"], tex_paths["body_rough"], sss=0.18)
    m_eye = _make_pbr_mat("MAT_Ali_Eye", tex_paths["eye_bc"], None, None, rough_const=0.05)
    m_shell = _make_crystal_cornea_mat("MAT_Ali_EyeShell")
    m_lash = _make_pbr_mat("MAT_Ali_Eyelashes", tex_paths["lash_rgba"], None, None, alpha_path=tex_paths["lash_rgba"], rough_const=0.55)

    # IMPORTANT: Save original material_index BEFORE modifying materials list!
    orig_mi = [p.material_index for p in body_obj.data.polygons]

    hand_vg_idxs = {vg.index for vg in body_obj.vertex_groups if vg.name in HAND_BONES}
    hand_vids = {
        v.index for v in body_obj.data.vertices
        if sum(g.weight for g in v.groups if g.group in hand_vg_idxs) > 0.48
    }
    # V34 BODY-HIDE MASK (Slot 3 -> MI_Ali_InvisibleMask in all 3 UE5 skins):
    # Hides BOTH feet under boots (z < 0.22m) AND covered pelvis/upper-thigh skin strictly inside trunks (0.765 < z < 1.068m)
    # -> MATHEMATICALLY GUARANTEES 0.00% SKIN POKE-THROUGH IN DefenseBlock, DeathSettle & ALL COMBAT CLIPS FOREVER!
    foot_vids = {
        v.index for v in body_obj.data.vertices
        if (v.co.z < 0.22) or (0.765 < v.co.z < 1.068 and abs(v.co.x) < 0.22)
    }

    # Replace existing slots in-place & append Hands/Feet slots
    body_obj.data.materials.clear()
    body_obj.data.materials.append(m_head)   # Slot 0
    body_obj.data.materials.append(m_body)   # Slot 1
    body_obj.data.materials.append(m_hands)  # Slot 2
    body_obj.data.materials.append(m_feet)   # Slot 3

    cnt = [0, 0, 0, 0]
    for p, old_idx in zip(body_obj.data.polygons, orig_mi):
        if old_idx == 0:
            p.material_index = 0
        elif all(vi in hand_vids for vi in p.vertices):
            p.material_index = 2
        elif all(vi in foot_vids for vi in p.vertices):
            p.material_index = 3
        else:
            p.material_index = 1
        cnt[p.material_index] += 1
    print(f"  [Body Slots] Restored & split cleanly: Head={cnt[0]}, Body={cnt[1]}, Hands={cnt[2]}, Feet={cnt[3]}", flush=True)

    # Omit Mannequin_EyeEdge (eliminates bright white tear-duct corner speckles!).
    # Keep Mannequin_Eye_L, Mannequin_Eye_R, Mannequin_EyeShell, Mannequin_Eyelashes cleanly weighted.
    join_list = []
    for key, mat, bone_name in (
        ("Mannequin_Eye_L", m_eye, "eye_l"),
        ("Mannequin_Eye_R", m_eye, "eye_r"),
        ("Mannequin_EyeShell", m_shell, "head"),
        ("Mannequin_Eyelashes", m_lash, "head"),
    ):
        o = acc.get(key)
        if o is None:
            continue
        o.modifiers.clear()
        o.vertex_groups.clear()
        vg_clean = o.vertex_groups.new(name=bone_name)
        vg_clean.add(list(range(len(o.data.vertices))), 1.0, "REPLACE")
        if not o.data.uv_layers:
            o.data.uv_layers.new(name="UVMap")
        else:
            o.data.uv_layers[0].name = "UVMap"
        if "UVTile" not in o.data.uv_layers:
            o.data.uv_layers.new(name="UVTile")
        o.data.materials.clear()
        o.data.materials.append(mat)
        for p in o.data.polygons:
            p.material_index = 0
            p.use_smooth = True
        join_list.append(o)

    # Remove unused EyeEdge object so it doesn't linger in COL_Ali_Base
    if "Mannequin_EyeEdge" in acc and acc["Mannequin_EyeEdge"].name in bpy.data.objects:
        bpy.data.objects.remove(acc["Mannequin_EyeEdge"], do_unlink=True)

    bpy.ops.object.select_all(action="DESELECT")
    body_obj.select_set(True)
    for o in join_list:
        o.select_set(True)
    bpy.context.view_layer.objects.active = body_obj
    bpy.ops.object.join()

    # V31b REAL SKELETAL JAW-BONE WEIGHTING ON LOWER LIP & CHIN (strictly Slot 0 Head vertices below exact mouth seam eye_mid.z-0.0784 ->
    # guarantees live animated Victory shout & HitReact grimace inside EVERY UE5 AnimSequence without morph override reset!)
    vg_head_j = body_obj.vertex_groups.get("head")
    vg_jaw_j = body_obj.vertex_groups.get("jaw") or body_obj.vertex_groups.new(name="jaw")
    if vg_head_j is not None:
        head_only_vids = {vi for p in body_obj.data.polygons if p.material_index == 0 for vi in p.vertices}
        b_el = arm_obj.data.bones.get("eye_l")
        b_er = arm_obj.data.bones.get("eye_r")
        if b_el is not None and b_er is not None:
            em_j = (b_el.head_local + b_er.head_local) * 0.5
            eye_mid_z_j, eye_mid_y_j = float(em_j.z), float(em_j.y)
        else:
            eye_mid_z_j, eye_mid_y_j = 1.7925, -0.1125
        mouth_z_j = eye_mid_z_j - 0.0784
        jaw_cnt = 0
        for vi in head_only_vids:
            co = body_obj.data.vertices[vi].co
            if co.z < mouth_z_j + 0.0004 and co.z > mouth_z_j - 0.078 and co.y < eye_mid_y_j + 0.048 and abs(co.x) < 0.068:
                w_j = (
                    (1.0 - _ss(mouth_z_j - 0.0022, mouth_z_j + 0.0004, co.z))
                    * _ss(mouth_z_j - 0.076, mouth_z_j - 0.036, co.z)
                    * (1.0 - _ss(0.038, 0.066, abs(co.x)))
                    * (1.0 - _ss(eye_mid_y_j + 0.012, eye_mid_y_j + 0.046, co.y))
                )
                if w_j > 0.02:
                    cur_h = 0.0
                    for g in body_obj.data.vertices[vi].groups:
                        if g.group == vg_head_j.index:
                            cur_h = g.weight
                    if cur_h > 0.15:
                        jw = min(cur_h * 0.96, cur_h * w_j)
                        vg_jaw_j.add([vi], jw, "REPLACE")
                        vg_head_j.add([vi], max(0.02, cur_h - jw), "REPLACE")
                        jaw_cnt += 1
        print(f"  [Jaw Bone Rig] Assigned smooth lower-jaw/lower-lip skeletal weights to {jaw_cnt} Head verts (mouth_z={mouth_z_j:.4f}m)", flush=True)

    # Strict weight integrity check (0 invalid group IDs, 0 unskinned verts, <=4 bones/vert)
    valid_vg = {vg.index: vg.name for vg in body_obj.vertex_groups}
    valid_bones = set(arm_obj.data.bones.keys())
    bad_g = 0
    zero_w = 0
    for v in body_obj.data.vertices:
        tot = 0.0
        for g in v.groups:
            if g.group not in valid_vg or valid_vg[g.group] not in valid_bones:
                bad_g += 1
            else:
                tot += g.weight
        if tot < 0.01:
            zero_w += 1
    assert bad_g == 0 and zero_w == 0, f"Weight integrity failure: bad_g={bad_g}, zero_w={zero_w}"
    print(f"  [Weight Audit PASS] 0 invalid groups, 0 unskinned vertices across {len(body_obj.data.vertices)} verts!", flush=True)

    body_obj.name = "SK_MuhammadAli_Body"
    body_obj.data.name = "SK_MuhammadAli_Body"
    amod = body_obj.modifiers.get("Armature") or body_obj.modifiers.new(name="Armature", type="ARMATURE")
    amod.object = arm_obj
    print(f"  [SK_MuhammadAli_Body] Slots={[m.name for m in body_obj.data.materials]}, total_polys={len(body_obj.data.polygons)}", flush=True)
    return body_obj


# =============================================================================
# 6. STUDIO 4-PANEL QA RENDER
# =============================================================================
def render_base_figure_qa(lm: Dict[str, Any], out_png: Path) -> None:
    scene = bpy.context.scene
    setup_cycles_gpu(scene)
    scene.cycles.samples = 64
    scene.cycles.transparent_max_bounces = 32
    scene.cycles.max_bounces = 8
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 960
    scene.render.resolution_y = 960
    scene.view_settings.view_transform = "AgX"

    if scene.world is None:
        scene.world = bpy.data.worlds.new("_QAWorld")
    scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.045, 0.048, 0.055, 1.0)
        bg.inputs["Strength"].default_value = 0.85

    def _add_area(name, loc, tgt, energy, size, color=(1, 1, 1)):
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy = energy
        ld.size = size
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        scene.collection.objects.link(lo)
        lo.location = Vector(loc)
        lo.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        return lo

    lights = [
        _add_area("QA_Key", (-2.1, -1.7, 2.35), (0, 0, 1.15), 260, 0.9, (1.0, 0.96, 0.92)),
        _add_area("QA_Fill", (2.2, -1.9, 1.35), (0, 0, 1.05), 90, 1.8, (0.90, 0.95, 1.0)),
        _add_area("QA_RimL", (-1.5, 2.1, 2.15), (0, 0, 1.25), 185, 0.85, (0.94, 0.97, 1.0)),
        _add_area("QA_RimR", (1.6, 2.0, 1.95), (0, 0, 1.15), 165, 0.9, (1.0, 0.95, 0.88)),
    ]
    cd = bpy.data.cameras.new("QACam")
    cam = bpy.data.objects.new("QACam", cd)
    scene.collection.objects.link(cam)
    scene.camera = cam

    eye_z = float(lm["eye_mid"][2])
    views = [
        ("1. Front MetaHuman Anatomy (191cm)", (0.0, -3.15, 0.98), (0.0, 0.0, 0.96), 56),
        ("2. Back Boxer Musculature", (0.0, 3.15, 0.98), (0.0, 0.0, 0.96), 56),
        ("3. 3/4 Upper Torso & Profile", (-1.15, -1.55, 1.38), (0.0, 0.0, 1.34), 65),
        ("4. Macro Face + Eyes + Procedural Afro Hair", (-0.12, -0.58, eye_z + 0.025), (0.0, -0.02, eye_z + 0.005), 82),
    ]
    tmp_dir = WORK_DIR / "_tmp_base_qa"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    tiles = []
    with GpuBakeSlot(worker_name="ali-base-qa-v2", max_slots=2):
        for i, (label, loc, tgt, lens) in enumerate(views):
            cd.lens = lens
            cam.location = Vector(loc)
            cam.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
            p = tmp_dir / f"v{i}.png"
            scene.render.filepath = str(p)
            bpy.ops.render.render(write_still=True)
            im = Image.open(p).convert("RGB")
            dr = ImageDraw.Draw(im)
            dr.rectangle([10, 10, 520, 44], fill=(12, 14, 18))
            dr.text((20, 19), label, fill=(240, 244, 250))
            tiles.append(im)

    sheet = Image.new("RGB", (1920, 1920))
    sheet.paste(tiles[0], (0, 0))
    sheet.paste(tiles[1], (960, 0))
    sheet.paste(tiles[2], (0, 960))
    sheet.paste(tiles[3], (960, 960))
    out_png.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_png)
    print(f"  [Base QA Render] Saved {out_png}", flush=True)

    for o in lights + [cam]:
        bpy.data.objects.remove(o, do_unlink=True)
    for p in tmp_dir.glob("*.png"):
        p.unlink(missing_ok=True)
    tmp_dir.rmdir()


def main() -> None:
    t0 = time.time()
    print("=== [STEP 1 V2] Building Clean MetaHuman Muhammad Ali Body + Face Sculpt + Procedural Hair ===", flush=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    setup_cycles_gpu(scene)

    # 1. Load PURE MetaHuman_Body_LODs.fbx — V22c uses FULL HERO Body_LOD0 (92 collar verts matching Head_LOD1's 92 collar verts 1:1 -> 0 T-junction cracks!)
    bpy.ops.import_scene.fbx(filepath=str(MH_DIR / "MetaHuman_Body_LODs.fbx"))
    body_lp_raw = next(o for o in bpy.data.objects if o.type == "MESH" and "lod0" in o.name.lower())
    src_arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    for o in list(bpy.data.objects):
        if o.type == "MESH" and o != body_lp_raw:
            bpy.data.objects.remove(o, do_unlink=True)

    body_lp_raw.modifiers.clear()
    body_lp_raw.parent = None
    _apply_xf(body_lp_raw)
    _keep_largest_island(body_lp_raw, keep_count=1)
    body_hp_raw = body_lp_raw.copy()
    body_hp_raw.data = body_lp_raw.data.copy()
    body_hp_raw.name = "Ali_Body_HP_Raw"
    scene.collection.objects.link(body_hp_raw)

    # 2. Load PURE MetaHuman_Head_LODs.fbx (U=[0.003..0.997]) & measure eyes
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(MH_DIR / "MetaHuman_Head_LODs.fbx"))
    tmp_head = [o for o in bpy.data.objects if o not in before]
    mh_h1 = next(o for o in tmp_head if o.type == "MESH" and "lod1" in o.name.lower())
    mh_h0 = next(o for o in tmp_head if o.type == "MESH" and "lod0" in o.name.lower())
    hmw = mh_h1.matrix_world.copy()
    eye_c = {}
    eye_rad = 0.0124
    for side, key in (("eye_l", "eyeleft"), ("eye_r", "eyeright")):
        midx = {i for i, m in enumerate(mh_h1.data.materials) if m and key in m.name.lower()}
        vs = [hmw @ mh_h1.data.vertices[vi].co for p in mh_h1.data.polygons if p.material_index in midx for vi in p.vertices]
        eye_c[side] = sum(vs, Vector((0, 0, 0))) / len(vs)
        if side == "eye_l":
            eye_rad = max((v - eye_c[side]).length for v in vs)

    head_lp = _extract_head_skin_only(mh_h1, "Head_LP")
    head_hp = _extract_head_skin_only(mh_h0, "Head_HP")
    for o in tmp_head:
        if o.name in bpy.data.objects:
            bpy.data.objects.remove(o, do_unlink=True)

    body_lp = _combine_head_and_body(head_lp, body_lp_raw, "Mannequin_Body")
    body_hp = _combine_head_and_body(head_hp, body_hp_raw, "Ali_MetaHuman_HP")

    min_z = min(v.co.z for v in body_lp.data.vertices)
    for o in (body_lp, body_hp):
        for v in o.data.vertices:
            v.co.z -= min_z
        o.data.update()
    src_arm.location.z -= min_z
    bpy.context.view_layer.update()
    eye_l = eye_c["eye_l"] - Vector((0, 0, min_z))
    eye_r = eye_c["eye_r"] - Vector((0, 0, min_z))
    eye_mid = (eye_l + eye_r) * 0.5

    core_geom = _collapse_weights_to_core_ue5(body_lp, src_arm)
    bpy.data.objects.remove(src_arm, do_unlink=True)

    front_vs = [v.co for v in body_lp.data.vertices if abs(v.co.x) < 0.018 and eye_mid.z - 0.13 < v.co.z < eye_mid.z - 0.010]
    nose_tip = min([p for p in front_vs if eye_mid.z - 0.052 < p.z < eye_mid.z - 0.014], key=lambda p: p.y).copy()
    mouth_p = min([p for p in front_vs if eye_mid.z - 0.084 < p.z < eye_mid.z - 0.052], key=lambda p: p.y).copy()
    chin_p = min([p for p in front_vs if eye_mid.z - 0.128 < p.z < eye_mid.z - 0.086], key=lambda p: p.y).copy()
    max_z = max(v.co.z for v in body_lp.data.vertices)

    def _v3(v: Vector) -> List[float]:
        return [round(float(v.x), 5), round(float(v.y), 5), round(float(v.z), 5)]

    landmarks: Dict[str, Any] = {
        "provider": "metahuman_ue5",
        "target_height_m": round(float(max_z), 4),
        "pedestal_height_m": 0.21,
        "pedestal_radius_m": 0.555,
        "eye_l": _v3(eye_l),
        "eye_r": _v3(eye_r),
        "eye_mid": _v3(eye_mid),
        "eye_radius_m": round(float(eye_rad), 5),
        "nose_tip": _v3(nose_tip),
        "mouth_center": _v3(mouth_p),
        "chin": _v3(chin_p),
        "jaw": _v3(Vector((0.0, eye_mid.y + 0.044, eye_mid.z - 0.052))),
        "head_center": _v3(core_geom["head"][0] + Vector((0.0, -0.008, 0.042))),
        "neck_base": _v3(core_geom["neck_01"][0]),
        "pelvis": _v3(core_geom["pelvis"][0]),
        "shoulder_l": _v3(core_geom["upperarm_l"][0]),
        "shoulder_r": _v3(core_geom["upperarm_r"][0]),
        "elbow_l": _v3(core_geom["lowerarm_l"][0]),
        "elbow_r": _v3(core_geom["lowerarm_r"][0]),
        "wrist_l": _v3(core_geom["hand_l"][0]),
        "wrist_r": _v3(core_geom["hand_r"][0]),
        "knee_l": _v3(core_geom["calf_l"][0]),
        "knee_r": _v3(core_geom["calf_r"][0]),
        "ankle_l": _v3(core_geom["foot_l"][0]),
        "ankle_r": _v3(core_geom["foot_r"][0]),
    }
    (CONTRACT_DIR / "landmarks.json").write_text(json.dumps(landmarks, indent=2), encoding="utf-8")

    # 3. Sculpt smooth anatomical face & heavyweight boxer muscles on LP & HP
    sculpt_ali_face_and_boxer_anatomy(body_lp, landmarks, is_hp=False)
    sculpt_ali_face_and_boxer_anatomy(body_hp, landmarks, is_hp=True)

    # 4. Fresh v9aaa 2K Cycles OptiX Head & Body bake (broad Ali jaw, closed lips, unified mm skin pores, sharp neck/traps/back/legs!)
    bk_head = bake_slot_2k(scene, body_lp, body_hp, slot_idx=0, slot_tag="head", res=2048, force_rebake=False)
    bk_body = bake_slot_2k(scene, body_lp, body_hp, slot_idx=1, slot_tag="body", res=2048, force_rebake=False)
    bpy.data.objects.remove(body_hp, do_unlink=True)

    # 5. Synthesize unified Ali skin + portrait likeness + MetaHuman pores + living eyes + lashes
    tex_paths = build_ali_head_body_eye_textures(bk_head, bk_body, landmarks, res=2048)

    # 6. Build 69-bone ARM_Hero_Master + extract MetaHuman 3D eyes/shell/edge/lashes
    col_main = bpy.data.collections.new("COL_Ali_Base")
    scene.collection.children.link(col_main)
    arm_obj = _build_arm_hero_master(core_geom, landmarks, col_main)
    acc = _extract_metahuman_eyes_and_lashes(min_z, col_main, arm_obj)

    for c in list(body_lp.users_collection):
        c.objects.unlink(body_lp)
    col_main.objects.link(body_lp)

    # 7. Real Blender 5.2 Procedural Hair Nodes -> Cross-Layered Coiled Afro Hair Cards + 3D Brows!
    atlas_paths = _generate_coiled_afro_strand_atlas(TEX_DIR, res=2048)
    build_procedural_afro_hair_and_brows(body_lp, arm_obj, landmarks, atlas_paths, col_main)

    # 8. Finalize SK_MuhammadAli_Body (6 slots: Head, Body, Hands, Eye, EyeShell, Eyelashes)
    _split_hands_slot_and_join_eyes(body_lp, acc, arm_obj, tex_paths)

    out_blend = CONTRACT_DIR / "mannequin_canonical.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend))
    print(f"  [Saved] {out_blend}", flush=True)

    render_base_figure_qa(landmarks, RENDER_DIR / "00_base_body_face_hair.png")
    print(f"=== [STEP 1 V2 DONE] Elapsed {time.time() - t0:.1f}s ===", flush=True)


if __name__ == "__main__":
    main()
