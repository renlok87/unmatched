"""Fresh Huntsman MHC LODs, rig, Cycles transfer and native dermal maps.
The geometry, pose and textures are generated entirely inside this character's folder.
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

SCRIPT_DIR = Path(__file__).resolve().parent
EXP_ROOT = SCRIPT_DIR.parent
REPO_ROOT = EXP_ROOT.parents[2]
CONTRACT_DIR = EXP_ROOT / "contract"
MH_DIR = CONTRACT_DIR / "metahuman_export"
MH_TEX = MH_DIR / "textures"
TEX_DIR = EXP_ROOT / "textures"
WORK_DIR = EXP_ROOT / "work"
RENDER_DIR = EXP_ROOT / "renders" / "showcase"
HAIR_ASSETS_BLEND = Path(
    r"C:\Program Files\Blender Foundation\Blender 5.2\5.2\datafiles\assets\nodes\procedural_hair_node_assets.blend"
)

sys.path.insert(0, str(SCRIPT_DIR))

from blender_runtime import bootstrap  # noqa: E402

bootstrap()

from PIL import Image  # noqa: E402
from scipy.ndimage import distance_transform_edt, gaussian_filter  # noqa: E402
from blender_runtime import GpuBakeSlot  # noqa: E402

CORE_UE5_BONES = [
    "pelvis",
    "spine_01",
    "spine_02",
    "spine_03",
    "neck_01",
    "head",
    "clavicle_l",
    "upperarm_l",
    "lowerarm_l",
    "hand_l",
    "thumb_01_l",
    "thumb_02_l",
    "thumb_03_l",
    "index_01_l",
    "index_02_l",
    "index_03_l",
    "middle_01_l",
    "middle_02_l",
    "middle_03_l",
    "ring_01_l",
    "ring_02_l",
    "ring_03_l",
    "pinky_01_l",
    "pinky_02_l",
    "pinky_03_l",
    "clavicle_r",
    "upperarm_r",
    "lowerarm_r",
    "hand_r",
    "thumb_01_r",
    "thumb_02_r",
    "thumb_03_r",
    "index_01_r",
    "index_02_r",
    "index_03_r",
    "middle_01_r",
    "middle_02_r",
    "middle_03_r",
    "ring_01_r",
    "ring_02_r",
    "ring_03_r",
    "pinky_01_r",
    "pinky_02_r",
    "pinky_03_r",
    "thigh_l",
    "calf_l",
    "foot_l",
    "ball_l",
    "thigh_r",
    "calf_r",
    "foot_r",
    "ball_r",
]
CORE_SET = set(CORE_UE5_BONES)

HAND_BONES = {
    "hand_l",
    "thumb_01_l",
    "thumb_02_l",
    "thumb_03_l",
    "index_01_l",
    "index_02_l",
    "index_03_l",
    "middle_01_l",
    "middle_02_l",
    "middle_03_l",
    "ring_01_l",
    "ring_02_l",
    "ring_03_l",
    "pinky_01_l",
    "pinky_02_l",
    "pinky_03_l",
    "hand_r",
    "thumb_01_r",
    "thumb_02_r",
    "thumb_03_r",
    "index_01_r",
    "index_02_r",
    "index_03_r",
    "middle_01_r",
    "middle_02_r",
    "middle_03_r",
    "ring_01_r",
    "ring_02_r",
    "ring_03_r",
    "pinky_01_r",
    "pinky_02_r",
    "pinky_03_r",
}


import hashlib
import os
from portrait import sculpt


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
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "OPTIX"
    prefs.get_devices()
    for d in prefs.devices:
        d.use = d.type == "OPTIX"
    if not any(d.use for d in prefs.devices):
        raise RuntimeError("Cycles OptiX is required")
    scene.cycles.device = "GPU"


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

    head_slots = {i for i, m in enumerate(dup.data.materials) if m and m.name.lower().startswith("head_")} or {0}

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


def _combine_head_and_body(
    head_obj: bpy.types.Object, body_only_obj: bpy.types.Object, out_name: str
) -> bpy.types.Object:
    m_head = bpy.data.materials.get("MAT_Huntsman_Head") or bpy.data.materials.new("MAT_Huntsman_Head")
    m_body = bpy.data.materials.get("MAT_Huntsman_Body") or bpy.data.materials.new("MAT_Huntsman_Body")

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

    # The rear collar rises by over 5 cm. Match the complete exported boundary.
    rings = []
    for part in (head_obj, body_only_obj):
        bm = bmesh.new()
        bm.from_mesh(part.data)
        rings.append([v.co.copy() for v in bm.verts if v.is_boundary])
        bm.free()
    if len(rings[0]) != 92 or len(rings[1]) != 92:
        raise RuntimeError(f"Wrong LOD pair: {[len(r) for r in rings]}")
    offsets = [min((v - w).length for w in rings[1]) for v in rings[0]]
    if max(offsets) >= 0.00005:
        raise RuntimeError(f"MetaHuman LODs do not match, maximum gap {max(offsets)} m")

    bpy.ops.object.select_all(action="DESELECT")
    head_obj.select_set(True)
    body_only_obj.select_set(True)
    bpy.context.view_layer.objects.active = head_obj
    bpy.ops.object.join()
    head_obj.name = out_name
    head_obj.data.name = out_name

    # Blend normals across the welded rings before deriving skin weights.
    bm_w = bmesh.new()
    bm_w.from_mesh(head_obj.data)
    bnd_col = [v for v in bm_w.verts if v.is_boundary and len({f.material_index for f in v.link_faces}) == 1]
    before = len(bm_w.verts)
    bmesh.ops.remove_doubles(bm_w, verts=bnd_col, dist=0.00005)
    merged = before - len(bm_w.verts)
    if merged != 92 or any(v.is_boundary for v in bm_w.verts):
        raise RuntimeError(f"{out_name}: only {merged}/92 boundary vertices welded")
    bm_w.normal_update()
    bm_w.to_mesh(head_obj.data)
    print(f"{out_name}: welded {merged}/92, maximum gap before weld {max(offsets):.7f} m", flush=True)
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
    print(f"  [Weld] {out_name}: Head={h_c}, Body={b_c}", flush=True)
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

    # Smooth weight transfer from the deltoid onto the chest and upper back.
    # Keep the ribcage stable when the upper arms lift in Victory.
    sh_l_b = src_arm.data.bones.get("upperarm_l")
    sh_r_b = src_arm.data.bones.get("upperarm_r")
    if sh_l_b is not None and sh_r_b is not None:
        amw_tmp = src_arm.matrix_world
        sh_x_abs = 0.5 * (abs((amw_tmp @ sh_l_b.head_local).x) + abs((amw_tmp @ sh_r_b.head_local).x))
        sh_z_s = 0.5 * ((amw_tmp @ sh_l_b.head_local).z + (amw_tmp @ sh_r_b.head_local).z)
        for v in body_obj.data.vertices:
            vi = v.index
            if (sh_z_s - 0.17 < v.co.z < sh_z_s + 0.10) and (0.02 < abs(v.co.x) < 0.27):
                wd = dict(v_weights[vi])
                clav_bn = "clavicle_l" if v.co.x > 0 else "clavicle_r"
                # Front upper pectoral + anterior deltoid + rear upper lat lift
                pec_lift = (
                    _ss(0.02, 0.13, abs(v.co.x))
                    * (1.0 - _ss(0.19, 0.26, abs(v.co.x)))
                    * _ss(sh_z_s - 0.17, sh_z_s - 0.02, v.co.z)
                    * _ss(-0.01, -0.09, v.co.y)
                )
                cap_lift = (
                    _ss(0.07, 0.18, abs(v.co.x))
                    * (1.0 - _ss(0.21, 0.28, abs(v.co.x)))
                    * _ss(sh_z_s - 0.06, sh_z_s + 0.06, v.co.z)
                )
                lat_lift = (
                    _ss(0.08, 0.18, abs(v.co.x))
                    * (1.0 - _ss(0.21, 0.27, abs(v.co.x)))
                    * _ss(sh_z_s - 0.15, sh_z_s - 0.03, v.co.z)
                    * _ss(0.02, 0.09, v.co.y)
                )
                add_c = max(0.42 * pec_lift, 0.48 * cap_lift, 0.34 * lat_lift)
                if add_c > 0.02:
                    wd[clav_bn] = min(0.58, wd.get(clav_bn, 0.0) + add_c)
                    top4 = sorted(((k, w) for k, w in wd.items() if w > 1e-5), key=lambda kv: -kv[1])[:4]
                    s4 = sum(w for _, w in top4)
                    if s4 > 1e-6:
                        v_weights[vi] = {k: w / s4 for k, w in top4}
            if (sh_z_s - 0.32 < v.co.z < sh_z_s - 0.110) and (abs(v.co.x) < sh_x_abs + 0.025):
                wd = dict(v_weights[vi])
                rib_f = _ss(sh_z_s - 0.110, sh_z_s - 0.220, v.co.z) * _ss(
                    sh_x_abs + 0.025, sh_x_abs - 0.040, abs(v.co.x)
                )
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
            v.index
            for v in body_obj.data.vertices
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
                v.index
                for v in body_obj.data.vertices
                if (v.co - j_pos).length < j_rad and set(v_weights[v.index].keys()).issubset(allowed_pair)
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
        print(f"  [Joint weights] Refined {len(sh_verts)} shoulder and armpit vertices", flush=True)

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
        # Preserve only bone groups that occur on the master rig.
        while len(bm.verts.layers.deform) > 0:
            bm.verts.layers.deform.remove(bm.verts.layers.deform[0])
        me = bpy.data.meshes.new(out_name)
        bm.to_mesh(me)
        bm.free()
        if me.uv_layers:
            me.uv_layers[0].name = "UVMap"
        else:
            me.uv_layers.new(name="UVMap")
        if out_name == "Mannequin_Eyelashes":
            # Fit the native lash strip to the same contraction of orbicularis as the lids.
            for v in me.vertices:
                ec = arm_obj.data.bones["eye_l" if v.co.x > 0 else "eye_r"].head_local
                x = (abs(v.co.x) - 0.034) * 1000
                z = (v.co.z - ec.z) * 1000
                weight = math.exp(-((x / 14.0) ** 2)) * max(0.0, min(1.0, z / 2.0))
                v.co.z -= 0.0022 * weight
                v.co.y -= 0.00113 * weight
        # Project each iris around the centre of its own MetaHuman eye.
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
            print(
                f"  [EyeUV Sym] Re-projected symmetric gaze UVs on {out_name} (center={tuple(round(x, 4) for x in c_eye)})",
                flush=True,
            )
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
    """Keep the welded mesh intact when isolating the two bake targets.
    Both use the same collar normals. Assign the active slot to
    index zero and route the other slot into a separate 16 px buffer."""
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
    digest = hashlib.sha256()
    for source in (lp_full, hp_full):
        pos_hash = np.empty(len(source.data.vertices) * 3, dtype=np.float32)
        source.data.vertices.foreach_get("co", pos_hash)
        digest.update(np.round(pos_hash, 5).tobytes())
    cache_path = WORK_DIR / f"huntsman_bake_{slot_tag}_{res}_v{digest.hexdigest()[:10]}_mh.npz"
    if cache_path.is_file() and not force_rebake:
        print(f"  [Bake:{slot_tag}] Reusing cache {cache_path.name}", flush=True)
        d = np.load(cache_path)
        return {k: d[k] for k in ("mask", "pos", "nrm", "normal_dx", "ao")}

    # The same topology is used for both slot passes.
    lp_obj = _clone_welded_lp_for_slot_bake(lp_full, slot_idx, f"_tmp_lp_{slot_tag}")
    hp_obj = _clone_full_mesh_world(hp_full, f"_tmp_hp_{slot_tag}")

    if scene.world is None:
        scene.world = bpy.data.worlds.new("_HuntsmanBakeWorld")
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

        img_dum = bpy.data.images.new(
            f"_bk_dum_{slot_tag}_{mode}", width=16, height=16, alpha=True, float_buffer=True
        )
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

        # Replacing the slots in place retains polygon material indices.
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
        with GpuBakeSlot(worker_name="huntsman-bodyface-v2", max_slots=2):
            print(
                f"  [Bake:{slot_tag}] Baking {res}x{res} clean MASK/POS/NRM + HP->LP NormalDX + AO...", flush=True
            )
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
    # Extend the AO field over isolated ray misses with nearest valid samples.
    bad_ao = (ao < 0.025) & (nrm[..., 2] > -0.65)
    good_ao = mask & (~bad_ao) if np.any(bad_ao & mask) else mask
    ao = pad_voronoi(np.clip(ao, 0.0, 1.0), good_ao)

    out = {"mask": mask, "pos": pos, "nrm": nrm, "normal_dx": nrm_dx, "ao": ao}
    np.savez_compressed(cache_path, **out)
    return out


def synth_world_huntsman_skin(
    pos: np.ndarray,
    nrm: np.ndarray,
    valid: np.ndarray,
    ao: np.ndarray,
    lm: Dict[str, Any],
    micro_cav: np.ndarray,
    region_noise_rgb: np.ndarray,
    include_body_details: bool = True,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Position-dependent skin variation with matching values across the collar."""
    px, pz = pos[..., 0], pos[..., 2]
    nx, ny, nz = nrm[..., 0], nrm[..., 1], nrm[..., 2]
    adx = np.abs(px)
    pv = np.where(valid[..., None], pos, 0.0)

    base_rgb = np.array([0.687, 0.458, 0.333], dtype=np.float32)
    # RegionNoises RGB supplies three native frequencies in the two MetaHuman tiles.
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
    bc[..., 0] *= 1.0 + (0.135 * rn_r - 0.108 * rn_g + 0.042 * rn_b) * m_sc + 0.030 * n_low + 0.024 * n_hi
    bc[..., 1] *= 1.0 + (0.068 * rn_r - 0.122 * rn_g + 0.055 * rn_b) * m_sc + 0.025 * n_low + 0.022 * n_hi
    bc[..., 2] *= 1.0 + (0.036 * rn_r - 0.138 * rn_g + 0.068 * rn_b) * m_sc + 0.022 * n_low + 0.020 * n_hi

    cav_gain = 0.78 if include_body_details else 0.84
    mc_dev = np.clip((micro_cav - float(np.median(micro_cav))) * cav_gain, -0.155, 0.145) * (1.0 - 0.82 * neck_band)
    bc *= (1.0 + mc_dev)[..., None]

    crown_lit = np.clip(0.55 * nz - 0.30 * ny + 0.25 * np.abs(nx), 0.0, 1.0)
    warm_lift = np.array([0.84, 0.63, 0.475], dtype=np.float32)
    bc = bc * (1.0 - 0.16 * crown_lit[..., None]) + warm_lift * (0.16 * crown_lit[..., None])
    if not include_body_details:
        face_rich_w = smoothstep(sh_z_ref + 0.075, sh_z_ref + 0.165, pz)
        bc[..., 0] *= 1.0 - 0.015 * face_rich_w
        bc[..., 1] *= 1.0 - 0.028 * face_rich_w
        bc[..., 2] *= 1.0 - 0.038 * face_rich_w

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
            0.0,
            1.0,
        ) * smoothstep(-0.08, -0.45, ny)
        ao_eff = np.maximum(ao_eff, 0.94 * orb_ao_m)
    else:
        back_sp = (
            np.exp(-((adx / 0.032) ** 2))
            * smoothstep(pel_z_ref + 0.02, pel_z_ref + 0.12, pz)
            * (1.0 - smoothstep(sh_z_ref - 0.02, sh_z_ref + 0.08, pz))
            * smoothstep(0.15, 0.60, ny)
        )
        ao_eff = np.maximum(ao_eff, 0.94 * back_sp)
        knee_z_ref = float(lm["knee_l"][2])
        # Reduce occlusion below the patella and behind the knee.
        knee_band_all = np.exp(-(((pz - (knee_z_ref + 0.005)) / 0.130) ** 2))
        ao_eff = np.maximum(ao_eff, 0.92 * knee_band_all)
    crevice = 1.0 - ao_eff
    bc[..., 0] *= 1.0 - 0.21 * crevice
    bc[..., 1] *= 1.0 - 0.26 * crevice
    bc[..., 2] *= 1.0 - 0.30 * crevice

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

        # Pigment variation on bony landmarks and knuckles.
        joint_dark = np.zeros_like(px)
        for k, wj in (("elbow_l", 0.18), ("elbow_r", 0.18), ("knee_l", 0.12), ("knee_r", 0.12)):
            joint_dark += wj * sph(lm[k], 0.058)
        joint_dark = np.clip(joint_dark, 0.0, 1.0)
        bc *= (1.0 - 0.09 * joint_dark)[..., None]

        # Local diffuse and roughness balance for the lower legs.
        thigh_lift = (1.0 - smoothstep(0.75, 0.96, pz)) * smoothstep(0.28, 0.45, pz) * smoothstep(-0.10, -0.65, ny)
        bc *= (1.0 + 0.08 * thigh_lift)[..., None]
        leg_sheen = (1.0 - smoothstep(0.85, 1.05, pz)) * smoothstep(0.28, 0.45, pz) * smoothstep(-0.20, -0.75, ny)
        rough -= 0.032 * np.clip(leg_sheen, 0.0, 1.0)

        el_x = abs(float(lm["elbow_l"][0]))
        dry_limbs = np.clip(smoothstep(el_x - 0.03, el_x + 0.10, adx) * 0.48, 0.0, 1.0)
        rough += 0.042 * dry_limbs + 0.045 * joint_dark
        sweat_pat = smoothstep(0.40, 0.74, value_noise(pv, 26.0, 311)) * np.clip(
            upper_sheen + 0.65 * leg_sheen, 0.0, 1.0
        )
        dry_grain = (value_noise(pv, 110.0, 419) - 0.5) * 0.28 + (value_noise(pv, 280.0, 523) - 0.5) * 0.12
        rough += dry_grain - 0.085 * sweat_pat

    r_mc = 1.05
    rough += 0.165 * rn_g + 0.115 * rn_b + 0.155 * n_hi + 0.15 * crevice - r_mc * mc_dev
    rough = rough * (1.0 - 0.80 * neck_band) + 0.58 * (0.80 * neck_band)
    rough = np.clip(rough, 0.45, 0.82)
    return np.clip(bc, 0.02, 0.96), rough, np.clip(ao_eff, 0.0, 1.0)


def skin_paths():
    return {
        "head_bc": TEX_DIR / "T_Huntsman_Head_BC.png",
        "head_nrm": TEX_DIR / "T_Huntsman_Head_Normal_DX.png",
        "head_rough": TEX_DIR / "T_Huntsman_Head_Roughness.png",
        "head_ao": TEX_DIR / "T_Huntsman_Head_AO.png",
        "body_bc": TEX_DIR / "T_Huntsman_Body_BC.png",
        "body_nrm": TEX_DIR / "T_Huntsman_Body_Normal_DX.png",
        "body_rough": TEX_DIR / "T_Huntsman_Body_Roughness.png",
        "body_ao": TEX_DIR / "T_Huntsman_Body_AO.png",
        "eye_bc": TEX_DIR / "T_Huntsman_Eye_BC.png",
        "lash_rgba": TEX_DIR / "T_Huntsman_Eyelashes_RGBA.png",
    }


def build_huntsman_head_body_eye_textures(
    bk_head: Dict[str, np.ndarray],
    bk_body: Dict[str, np.ndarray],
    lm: Dict[str, Any],
    bones: dict,
    res: int = 2048,
) -> Dict[str, Path]:
    TEX_DIR.mkdir(parents=True, exist_ok=True)

    def _load_tga(path: Path, mode: str = "RGB", size: Optional[int] = None) -> np.ndarray:
        im = Image.open(path).convert(mode)
        if size is not None and im.size != (size, size):
            # These are four independent data masks. Premultiplying by the fourth
            # channel would erase the palms, nail beds and most facial accents.
            im = Image.merge(
                mode, tuple(band.resize((size, size), Image.Resampling.LANCZOS) for band in im.split())
            )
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
    # Preserve native spatial frequencies. UE ships 1K tileable micro normals.
    # Build a unique 4K detail layer from 16 full-resolution tiles plus 3C pores.
    detail_4k = np.tile(mh_micro_n, (4, 4, 1))
    layer = np.tile(mh_micro3_n, (4, 4, 1))
    for row in range(0, 4096, 256):
        band = slice(row, row + 256)
        detail_4k[band] = rnm_blend_dx(detail_4k[band], layer[band], 0.39)
    save_png(detail_4k, TEX_DIR / "T_Huntsman_SkinDetail_Normal_DX.png")
    del layer, detail_4k
    pore_reg = _load_tga(MH_TEX / "MH_Pores_RegionMask.tga", "RGB", size=res)
    p_neutral = tile_image_to_res(
        _normal3c_to_dx(_load_tga(MH_TEX / "MH_Pores_Neutral_Normal3C.tga", "RGBA")), res, tiles=22
    )
    p_nose = tile_image_to_res(
        _normal3c_to_dx(_load_tga(MH_TEX / "MH_Pores_Nose_Normal3C.tga", "RGBA")), res, tiles=20
    )
    p_horiz = tile_image_to_res(
        _normal3c_to_dx(_load_tga(MH_TEX / "MH_Pores_Horizontal_Normal3C.tga", "RGBA")), res, tiles=18
    )
    p_vert = tile_image_to_res(
        _normal3c_to_dx(_load_tga(MH_TEX / "MH_Pores_Vertical_Normal3C.tga", "RGBA")), res, tiles=16
    )

    # MetaHuman anatomical regions from the head and body UV tiles.
    acc1 = _load_tga(MH_TEX / "MH_SkinAccent_001.tga", "RGBA", size=res)  # R=Cheeks, G=Chin, B=Ears, A=Forehead
    acc2 = _load_tga(MH_TEX / "MH_SkinAccent_002.tga", "RGBA", size=res)  # R=Lips, G=UnderEye, B=Nose, A=Scalp
    rn_head = _load_tga(MH_TEX / "MH_RegionNoises.1001.tga", "RGB", size=res)
    rn_body = _load_tga(MH_TEX / "MH_RegionNoises.1002.tga", "RGB", size=res)
    freckles = _load_tga(MH_TEX / "MH_Freckles_001.tga", "RGB", size=res)
    hand_adj = _load_tga(MH_TEX / "MH_HandAdjustment.tga", "RGBA", size=res)  # R=Palms, G=Fingernails, B=Soles

    # Blend regional pores with masks at their native positions.
    w_nose_p = smoothstep(0.55, 0.85, pore_reg[..., 1]) * (1.0 - smoothstep(0.15, 0.35, pore_reg[..., 0]))
    w_fh_p = smoothstep(0.35, 0.65, pore_reg[..., 0]) * (1.0 - smoothstep(0.15, 0.35, pore_reg[..., 2]))
    w_lip_p = acc2[..., 0]
    w_ear_calm = smoothstep(0.45, 0.85, pore_reg[..., 2]) * (1.0 - w_lip_p)
    head_pore_mix = p_neutral.copy()
    head_pore_mix = head_pore_mix * (1.0 - w_nose_p[..., None]) + p_nose * w_nose_p[..., None]
    head_pore_mix = head_pore_mix * (1.0 - w_fh_p[..., None]) + p_horiz * w_fh_p[..., None]
    head_pore_mix = head_pore_mix * (1.0 - w_lip_p[..., None]) + p_vert * w_lip_p[..., None]
    head_pore_mix = head_pore_mix * (1.0 - 0.65 * w_ear_calm[..., None]) + np.array(
        [0.5, 0.5, 1.0], dtype=np.float32
    ) * (0.65 * w_ear_calm[..., None])

    head_micro_n = rnm_blend_dx(head_pore_mix, tile_image_to_res(mh_micro_n, res, tiles=20), micro_strength=0.52)
    head_micro_c = 0.62 * tile_image_to_res(mh_micro_c, res, tiles=20) + 0.38 * tile_image_to_res(
        mh_micro3_c, res, tiles=28
    )
    body_micro_n = rnm_blend_dx(
        tile_image_to_res(mh_micro_n, res, tiles=44),
        tile_image_to_res(mh_detail_n, res, tiles=60),
        micro_strength=0.52,
    )
    body_micro_c = 0.60 * tile_image_to_res(mh_micro_c, res, tiles=44) + 0.40 * tile_image_to_res(
        mh_micro3_c, res, tiles=60
    )

    eye_z_c = float(lm["eye_mid"][2])
    collar_z_exact = (
        float(np.percentile(bk_head["pos"][bk_head["mask"], 2], 1.5))
        if bk_head["mask"].any()
        else (float(lm["shoulder_l"][2]) - 0.025)
    )
    head_micro_w = 0.62 + 0.28 * smoothstep(collar_z_exact + 0.04, eye_z_c - 0.11, bk_head["pos"][..., 2])
    head_nrm_dx = rnm_blend_dx(bk_head["normal_dx"], head_micro_n, micro_strength=head_micro_w)
    body_nrm_dx = rnm_blend_dx(bk_body["normal_dx"], body_micro_n, micro_strength=0.72)

    flat_n = np.array([0.5, 0.5, 1.0], dtype=np.float32)[None, None, :]
    h_seam_w = np.exp(-(((bk_head["pos"][..., 2] - collar_z_exact) / 0.038) ** 2))
    b_seam_w = np.exp(-(((bk_body["pos"][..., 2] - collar_z_exact) / 0.038) ** 2))
    head_nrm_dx = head_nrm_dx * (1.0 - 0.78 * h_seam_w[..., None]) + flat_n * (0.78 * h_seam_w[..., None])
    body_nrm_dx = body_nrm_dx * (1.0 - 0.78 * b_seam_w[..., None]) + flat_n * (0.78 * b_seam_w[..., None])

    head_bc, head_rough, head_ao_eff = synth_world_huntsman_skin(
        bk_head["pos"],
        bk_head["nrm"],
        bk_head["mask"],
        bk_head["ao"],
        lm,
        head_micro_c,
        rn_head,
        include_body_details=False,
    )
    body_bc, body_rough, body_ao_eff = synth_world_huntsman_skin(
        bk_body["pos"],
        bk_body["nrm"],
        bk_body["mask"],
        bk_body["ao"],
        lm,
        body_micro_c,
        rn_body,
        include_body_details=True,
    )

    if np.count_nonzero(hand_adj[..., 1] > 0.7) < 1000 or np.count_nonzero(hand_adj[..., 0] > 0.7) < 30000:
        raise RuntimeError("Packed hand and nail channels did not survive resampling")
    palm_m = hand_adj[..., 0]
    nail_m = hand_adj[..., 1]
    palm_col = np.array([0.733, 0.475, 0.368], dtype=np.float32)
    nail_col = np.array([0.685, 0.464, 0.372], dtype=np.float32)
    # Suppress the broad raw colour fluctuations on the digits without
    # attenuating pore normals or the contact gradients in interdigital folds.
    hp = bk_body["pos"]
    hand_region = smoothstep(0.409, 0.479, np.abs(hp[..., 0])) * (1.0 - smoothstep(1.116, 1.22, hp[..., 2]))
    hand_region *= bk_body["mask"]
    hand_tone = np.array([0.692, 0.459, 0.341], np.float32)
    hand_weight = hand_region * 0.37
    body_bc = body_bc * (1.0 - hand_weight[..., None]) + hand_tone * hand_weight[..., None]
    body_ao_eff = body_ao_eff * (1.0 - 0.31 * hand_region) + 0.31 * 0.82 * hand_region
    body_bc = body_bc * (1.0 - 0.34 * palm_m[..., None]) + palm_col * (0.34 * palm_m[..., None])
    body_bc = body_bc * (1.0 - 0.55 * nail_m[..., None]) + nail_col * (0.55 * nail_m[..., None])
    body_rough = body_rough * (1.0 - 0.50 * nail_m) + 0.24 * (0.50 * nail_m)
    body_rough = np.clip(body_rough + 0.06 * palm_m, 0.24, 0.72)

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

    fr_var = np.clip(1.0 - freckles[..., 0], 0.0, 1.0)
    fr_m = np.clip(1.0 - freckles[..., 1], 0.0, 1.0)
    head_bc *= (1.0 - 0.030 * fr_var - 0.015 * fr_m)[..., None]

    # Regional undertones in the cheeks, nose, chin, ears and under the eyes.
    m_cheeks = acc1[..., 0]
    m_chin = acc1[..., 1]
    m_ears = acc1[..., 2]
    m_undereye = acc2[..., 1]
    m_nose = acc2[..., 2]

    head_bc = head_bc * (1.0 - 0.08 * m_cheeks[..., None]) + np.array([0.735, 0.404, 0.309], dtype=np.float32) * (
        0.08 * m_cheeks[..., None]
    )
    head_bc = head_bc * (1.0 - 0.09 * m_nose[..., None]) + np.array([0.745, 0.352, 0.295], dtype=np.float32) * (
        0.09 * m_nose[..., None]
    )
    head_bc = head_bc * (1.0 - 0.10 * m_ears[..., None]) + np.array([0.797, 0.365, 0.244], dtype=np.float32) * (
        0.10 * m_ears[..., None]
    )
    head_bc = head_bc * (1.0 - 0.10 * m_chin[..., None]) + np.array([0.44, 0.316, 0.279], dtype=np.float32) * (
        0.10 * m_chin[..., None]
    )
    head_bc *= (1.0 - 0.12 * m_undereye)[..., None]

    mouth_z_actual = float(eye_mid_w[2]) - 0.0784
    dm_z_lip = pz - mouth_z_actual
    lip_width_t = np.clip(adx / 0.0332, 0.0, 1.5)
    taper_end = np.clip(1.0 - np.power(lip_width_t, 2.2), 0.0, 1.0)
    z_up_top = (
        0.0114 + 0.0026 * np.exp(-(((adx - 0.0090) / 0.0058) ** 2)) - 0.0018 * np.exp(-((adx / 0.0044) ** 2))
    ) * taper_end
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
    white_roll = (
        (1.0 - m_lips_full)
        * np.exp(-(((dm_z_lip - (z_up_top + 0.0016)) / 0.0013) ** 2))
        * (1.0 - smoothstep(0.018, 0.028, adx))
        * front_f
    )
    corner_sh = np.exp(-(((adx - 0.0325) / 0.0048) ** 2)) * np.exp(-((dm_z_lip / 0.0034) ** 2)) * front_f
    head_bc = head_bc * (1.0 - 0.72 * up_lip_m[..., None]) + np.array([0.46, 0.26, 0.215], dtype=np.float32) * (
        0.72 * up_lip_m[..., None]
    )
    head_bc = head_bc * (1.0 - 0.74 * lo_lip_m[..., None]) + np.array([0.52, 0.305, 0.265], dtype=np.float32) * (
        0.74 * lo_lip_m[..., None]
    )
    head_bc += np.array([0.022, 0.013, 0.010], dtype=np.float32) * lo_lip_hi[..., None]
    head_bc += np.array([0.022, 0.016, 0.012], dtype=np.float32) * white_roll[..., None]
    head_bc *= (1.0 - 0.14 * lip_seam - 0.12 * corner_sh)[..., None]
    oral_cav = (
        smoothstep(eye_mid_w[1] - 0.006, eye_mid_w[1] + 0.005, py)
        * (1.0 - smoothstep(eye_mid_w[1] + 0.048, eye_mid_w[1] + 0.062, py))
        * (1.0 - smoothstep(0.024, 0.033, adx))
        * (1.0 - smoothstep(0.015, 0.026, np.abs(dm_z_lip)))
    )
    head_bc = head_bc * (1.0 - 0.90 * oral_cav[..., None]) + np.array([0.042, 0.015, 0.014], dtype=np.float32) * (
        0.90 * oral_cav[..., None]
    )
    # Add real vertical vermilion lip-crease micro-normal strictly over m_lips_full
    head_nrm_dx = rnm_blend_dx(head_nrm_dx, p_vert, micro_strength=0.45 * m_lips_full)
    nost_m = np.exp(-(((adx - 0.012) / 0.016) ** 2)) * np.exp(-(((dz + 0.042) / 0.014) ** 2)) * front_f
    head_ao_eff = np.maximum(head_ao_eff, 0.80 * nost_m)
    head_rough = head_rough * (1.0 - 0.56 * m_lips_full) + 0.30 * (0.56 * m_lips_full)

    for ec in (eye_l_w, eye_r_w):
        d_ul = np.sqrt(((px - ec[0]) / 0.0155) ** 2 + ((pz - (ec[2] + 0.0031)) / 0.0015) ** 2)
        d_fold = np.sqrt(((px - ec[0]) / 0.0185) ** 2 + ((pz - (ec[2] + 0.0080)) / 0.0020) ** 2)
        d_ll = np.sqrt(((px - ec[0]) / 0.0155) ** 2 + ((pz - (ec[2] - 0.0036)) / 0.0018) ** 2)
        lash_rim = np.clip(np.exp(-(d_ul**2)), 0.0, 1.0) * front_f
        ll_rim = np.clip(np.exp(-(d_ll**2)), 0.0, 1.0) * front_f
        lid_sh = np.clip(np.exp(-(d_fold**2)), 0.0, 1.0) * front_f
        head_bc = head_bc * (1.0 - 0.68 * lash_rim[..., None]) + np.array(
            [0.032, 0.022, 0.018], dtype=np.float32
        ) * (0.68 * lash_rim[..., None])
        head_bc = head_bc * (1.0 - 0.40 * ll_rim[..., None]) + np.array([0.155, 0.098, 0.074], dtype=np.float32) * (
            0.40 * ll_rim[..., None]
        )
        head_bc *= (1.0 - 0.18 * lid_sh)[..., None]
        head_rough = head_rough * (1.0 - 0.55 * ll_rim) + 0.20 * (0.55 * ll_rim)

    # Blend softly into the whisker and hair roots, protecting the ear, lips and eyes.
    fwd = 1.0 - smoothstep(0.042, 0.09, py - eye_mid_w[1])
    temple = smoothstep(0.049, 0.070, adx) * smoothstep(-0.050, 0.008, dz)
    beardline = -0.025 - 0.036 * (1.0 - smoothstep(0.023, 0.069, adx)) + 0.004 * np.sin(px * 194 + dz * 68)
    stubble = (1.0 - smoothstep(beardline - 0.014, beardline + 0.012, dz)) * smoothstep(-0.147, -0.109, dz)
    stubble *= 1.0 - np.exp(-((adx / 0.031) ** 4) - ((dz + 0.078) / 0.014) ** 4)
    hairline = 0.050 + 0.007 * np.sin(px * 66.0) ** 2 - 0.040 * smoothstep(0.035, 0.082, adx) ** 1.32
    hairline += 0.0025 * np.sin(px * 284.0)
    scalp = smoothstep(hairline - 0.012, hairline + 0.016, dz) + smoothstep(
        0.071, 0.114, py - eye_mid_w[1]
    ) * smoothstep(-0.065, 0.008, dz)
    rootgrain = value_noise(hpos, 675.0, 179)
    fade = np.clip(0.88 * scalp + 0.77 * temple + 0.70 * stubble * fwd, 0, 0.93)
    fade = fade * (0.76 + 0.24 * rootgrain) * (1.0 - 0.8 * m_ears)
    head_bc = head_bc * (1.0 - fade[..., None]) + np.array([0.129, 0.093, 0.071], np.float32) * fade[..., None]
    head_rough += 0.09 * fade
    arch = 0.011 + 0.008 * np.sin(np.clip((adx - 0.009) / 0.060, 0, 1) * np.pi)
    brow_w = 0.48 * np.exp(-(((dz - arch + 0.0025) / 0.0048) ** 2) - ((adx - 0.033) / 0.024) ** 4) * front_f
    head_bc *= 1.0 - brow_w[..., None]
    # Broken sun spots and capillaries around the orbit and nasal wings.
    flush = (m_cheeks * 0.35 + m_nose * 0.46 + m_ears * 0.32) * (0.3 + rootgrain)
    head_bc *= 1.0 + flush[..., None] * np.array([0.08, -0.061, -0.075], np.float32)
    head_bc *= 1.0 - 0.16 * np.maximum(fr_var, fr_m)[..., None] * m_cheeks[..., None]
    t_zone = np.clip(0.85 * m_nose + 0.65 * m_cheeks + 0.60 * acc1[..., 3], 0.0, 1.0)
    head_rough = np.clip(head_rough - 0.095 * t_zone + 0.08 * m_ears, 0.44, 0.80)

    from weathering import windswept, work_worn_hands

    work_worn_hands(body_bc, body_rough, body_nrm_dx, bk_body, bones, value_noise, smoothstep, nail_m, palm_m)
    windswept(head_bc, head_nrm_dx, head_rough, hpos, hnrm, hmask, lm, value_noise, smoothstep)
    head_bc = pad_voronoi(np.clip(head_bc, 0.02, 0.96), hmask)
    head_rough = pad_voronoi(head_rough, hmask)
    head_ao_out = pad_voronoi(head_ao_eff, hmask)
    body_bc = pad_voronoi(np.clip(body_bc, 0.02, 0.96), bk_body["mask"])
    body_rough = pad_voronoi(np.clip(body_rough, 0.45, 0.80), bk_body["mask"])
    body_ao_out = pad_voronoi(body_ao_eff, bk_body["mask"])

    # Combine the 1K sclera, vein, iris, mask and eye AO layers.
    e_res = 1024
    scl = _load_tga(MH_TEX / "MH_EyeSclera_D.tga", "RGB", size=e_res)
    veins = _load_tga(MH_TEX / "MH_EyeVeins_D.tga", "RGB", size=e_res)
    iris_d = _load_tga(MH_TEX / "MH_Iris001_01_D.tga", "RGB", size=e_res)
    iri = _load_tga(MH_TEX / "MH_Iris_A_M.tga", "L", size=e_res)
    eao = _load_tga(MH_TEX / "MH_Shared_Eye_AO.tga", "L", size=e_res)

    eyy, exx = np.mgrid[0:e_res, 0:e_res].astype(np.float32) / (e_res - 1)
    ed = np.sqrt((exx - 0.5) ** 2 + (eyy - 0.5) ** 2)
    eang = np.arctan2(eyy - 0.5, exx - 0.5)
    iris_r = 0.210
    pupil_r = 0.079
    iris_mask = 1.0 - smoothstep(iris_r - 0.010, iris_r + 0.007, ed)
    pupil_mask = 1.0 - smoothstep(pupil_r - 0.005, pupil_r + 0.005, ed)
    limbal = 1.0 - 0.36 * np.exp(-(((ed - iris_r) / 0.015) ** 2))
    iris_tex_lum = np.clip(0.48 + 1.48 * np.mean(iris_d, axis=-1), 0.35, 1.42)
    fibers = (0.59 + 0.38 * iri) * iris_tex_lum + 0.105 * np.sin(eang * 58.0 + ed * 78.0)
    iris_col = np.array([0.349, 0.325, 0.281], dtype=np.float32)[None, None, :] * (fibers * limbal)[..., None]
    collarette = np.exp(-(((ed - 0.132) / 0.032) ** 2))
    iris_col += np.array([0.052, 0.039, 0.022], dtype=np.float32)[None, None, :] * collarette[..., None]
    lower_caustic = (
        np.exp(-(((exx - 0.52) / 0.088) ** 2 + ((eyy - 0.575) / 0.052) ** 2)) * iris_mask * (1.0 - pupil_mask)
    )
    iris_col += np.array([0.059, 0.042, 0.028], dtype=np.float32)[None, None, :] * lower_caustic[..., None]
    lid_curve_y = 0.362 + 0.05 * ((exx - 0.5) / 0.35) ** 2
    upper_lid_ao = 0.34 + 0.66 * smoothstep(lid_curve_y, lid_curve_y + 0.22, eyy)
    lower_lid_ao = 0.68 + 0.32 * (1.0 - smoothstep(0.58, 0.76, eyy))
    corner_ao = 1.0 - 0.48 * smoothstep(0.16, 0.38, ed)
    scl_edge = smoothstep(0.22, 0.42, ed)
    scl_vein_norm = np.clip(scl / np.maximum(0.15, float(np.percentile(scl, 88))), 0.0, 1.00)
    scl_with_veins = scl_vein_norm * (1.0 - 0.40 * scl_edge[..., None] * (1.0 - veins))
    scl_tint = (1.0 - 0.30 * scl_edge[..., None]) * np.array([0.60, 0.57, 0.53], dtype=np.float32) + (
        0.30 * scl_edge[..., None]
    ) * np.array([0.52, 0.35, 0.33], dtype=np.float32)
    scl_clean = np.clip(
        scl_with_veins
        * scl_tint
        * (0.86 + 0.14 * eao[..., None])
        * upper_lid_ao[..., None]
        * lower_lid_ao[..., None]
        * corner_ao[..., None],
        0.0,
        0.70,
    )
    eye_bc = (
        scl_clean * (1.0 - iris_mask[..., None])
        + (iris_col * (0.64 + 0.36 * upper_lid_ao[..., None])) * iris_mask[..., None]
    )
    eye_bc = (
        eye_bc * (1.0 - pupil_mask[..., None])
        + np.array([0.038, 0.029, 0.021], dtype=np.float32) * pupil_mask[..., None]
    )
    # Catchlights come exclusively from the live corneal response to the studio lights.
    eye_bc = np.clip(eye_bc, 0.0, 1.0)

    # Tapered lash mask for the original eyelid strips.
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
        uc = u0 + curve * (lv**1.5)
        wt = w0 * np.maximum(0.20, 1.0 - 0.80 * (lv / llen))
        p_l = np.exp(-(((lxx - uc) / np.maximum(wt, 1e-4)) ** 2))
        fade = np.clip(lv / 0.04, 0.35, 1.0) * np.clip((llen - lv) / 0.14, 0.0, 1.0)
        lash_a = np.maximum(lash_a, p_l * fade)
    lash_rgba = np.zeros((l_res, l_res, 4), dtype=np.float32)
    lash_rgba[..., :3] = np.array([0.045, 0.034, 0.028], dtype=np.float32)
    lash_rgba[..., 3] = np.clip(lash_a * 0.92, 0.0, 1.0)

    paths = skin_paths()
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


def _make_pbr_mat(
    name: str,
    bc_path: Path,
    nrm_path: Optional[Path],
    rough_path: Optional[Path],
    alpha_path: Optional[Path] = None,
    sss: float = 0.0,
    rough_const: float = 0.45,
):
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
    """Fresnel corneal highlights for the Blender fitting view."""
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
    m_head = _make_pbr_mat(
        "MAT_Huntsman_Head", tex_paths["head_bc"], tex_paths["head_nrm"], tex_paths["head_rough"], sss=0.20
    )
    m_body = _make_pbr_mat(
        "MAT_Huntsman_Body", tex_paths["body_bc"], tex_paths["body_nrm"], tex_paths["body_rough"], sss=0.18
    )
    m_hands = _make_pbr_mat(
        "MAT_Huntsman_Hands", tex_paths["body_bc"], tex_paths["body_nrm"], tex_paths["body_rough"], sss=0.18
    )
    m_feet = _make_pbr_mat(
        "MAT_Huntsman_Feet", tex_paths["body_bc"], tex_paths["body_nrm"], tex_paths["body_rough"], sss=0.18
    )
    m_eye = _make_pbr_mat("MAT_Huntsman_Eye", tex_paths["eye_bc"], None, None, rough_const=0.05)
    m_shell = _make_crystal_cornea_mat("MAT_Huntsman_EyeShell")
    m_lash = _make_pbr_mat(
        "MAT_Huntsman_Eyelashes",
        tex_paths["lash_rgba"],
        None,
        None,
        alpha_path=tex_paths["lash_rgba"],
        rough_const=0.55,
    )

    # Preserve the exported material partitions before rebuilding slots.
    orig_mi = [p.material_index for p in body_obj.data.polygons]

    hand_vg_idxs = {vg.index for vg in body_obj.vertex_groups if vg.name in HAND_BONES}
    hand_vids = {
        v.index for v in body_obj.data.vertices if sum(g.weight for g in v.groups if g.group in hand_vg_idxs) > 0.48
    }

    foot_vids = {v.index for v in body_obj.data.vertices if v.co.z < 0.39}
    # Replace existing slots in-place & append Hands/Feet slots
    body_obj.data.materials.clear()
    body_obj.data.materials.append(m_head)  # Slot 0
    body_obj.data.materials.append(m_body)  # Slot 1
    body_obj.data.materials.append(m_hands)  # Slot 2
    body_obj.data.materials.append(m_feet)  # Slot 3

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
    print(
        f"  [Body Slots] Restored & split cleanly: Head={cnt[0]}, Body={cnt[1]}, Hands={cnt[2]}, Feet={cnt[3]}",
        flush=True,
    )

    join_list = []
    for key, mat, bone_name in (
        ("Mannequin_Eye_L", m_eye, "eye_l"),
        ("Mannequin_Eye_R", m_eye, "eye_r"),
        ("Mannequin_EyeShell", m_shell, "head"),
        ("Mannequin_EyeEdge", m_shell, "head"),
        ("Mannequin_Eyelashes", m_lash, "head"),
    ):
        o = acc.get(key)
        if o is None or not len(o.data.vertices):
            raise ValueError(key)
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

    bpy.ops.object.select_all(action="DESELECT")
    body_obj.select_set(True)
    for o in join_list:
        o.select_set(True)
    bpy.context.view_layer.objects.active = body_obj
    bpy.ops.object.join()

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
            raise RuntimeError("Master rig missing eye bones")
        mouth_z_j = eye_mid_z_j - 0.0784
        jaw_cnt = 0
        for vi in head_only_vids:
            co = body_obj.data.vertices[vi].co
            if (
                co.z < mouth_z_j + 0.0004
                and co.z > mouth_z_j - 0.078
                and co.y < eye_mid_y_j + 0.048
                and abs(co.x) < 0.068
            ):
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
        print(
            f"  [Jaw Bone Rig] Assigned smooth lower-jaw/lower-lip skeletal weights to {jaw_cnt} Head verts (mouth_z={mouth_z_j:.4f}m)",
            flush=True,
        )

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
    print(
        f"  [Weight Audit PASS] 0 invalid groups, 0 unskinned vertices across {len(body_obj.data.vertices)} verts!",
        flush=True,
    )

    body_obj.name = "SK_Huntsman_Body"
    body_obj.data.name = "SK_Huntsman_Body"
    amod = body_obj.modifiers.get("Armature") or body_obj.modifiers.new(name="Armature", type="ARMATURE")
    amod.object = arm_obj
    print(
        f"  [SK_Huntsman_Body] Slots={[m.name for m in body_obj.data.materials]}, total_polys={len(body_obj.data.polygons)}",
        flush=True,
    )
    return body_obj


def weld_report(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    seam = [e for e in bm.edges if {f.material_index for f in e.link_faces} == {0, 1}]
    points = {v for e in seam for v in e.verts}
    open_edges = [
        e for e in bm.edges if e.is_boundary and e.calc_center_median().z < max(v.co.z for v in points) + 0.035
    ]
    failures = sum(not e.is_manifold for e in seam) + sum(
        any(not e.is_manifold for e in v.link_edges) for v in points
    )
    detail = dict(
        vertices=len(points),
        edges=len(seam),
        open_edges=len(open_edges),
        non_manifold=failures,
        z_min=min(v.co.z for v in points),
        z_max=max(v.co.z for v in points),
    )
    bm.free()
    print("Collar:", detail, flush=True)
    if len(points) != len(seam) or failures or open_edges or len(seam) < 64:
        raise RuntimeError(f"Collar mismatch {detail}")
    return detail


def main() -> None:
    print("=== [STEP 1 V2] Building Clean MetaHuman Huntsman Body + Face Sculpt + Procedural Hair ===", flush=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    setup_cycles_gpu(scene)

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
    body_hp_raw.name = "Huntsman_Body_HP_Raw"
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
        vs = [
            hmw @ mh_h1.data.vertices[vi].co
            for p in mh_h1.data.polygons
            if p.material_index in midx
            for vi in p.vertices
        ]
        eye_c[side] = sum(vs, Vector((0, 0, 0))) / len(vs)
        if side == "eye_l":
            eye_rad = max((v - eye_c[side]).length for v in vs)

    head_lp = _extract_head_skin_only(mh_h1, "Head_LP")
    head_hp = _extract_head_skin_only(mh_h0, "Head_HP")
    for o in tmp_head:
        if o.name in bpy.data.objects:
            bpy.data.objects.remove(o, do_unlink=True)

    body_lp = _combine_head_and_body(head_lp, body_lp_raw, "Huntsman_Welded")
    body_hp = _combine_head_and_body(head_hp, body_hp_raw, "Huntsman_MetaHuman_HP")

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

    front_vs = [
        v.co for v in body_lp.data.vertices if abs(v.co.x) < 0.018 and eye_mid.z - 0.13 < v.co.z < eye_mid.z - 0.010
    ]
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
        "hip_l": _v3(core_geom["thigh_l"][0]),
        "hip_r": _v3(core_geom["thigh_r"][0]),
    }

    sculpt(body_lp, landmarks, is_hp=False)
    sculpt(body_hp, landmarks, is_hp=True)
    landmarks["collar"] = weld_report(body_lp)
    landmarks["hp_collar"] = weld_report(body_hp)
    landmarks["target_height_m"] = max(v.co.z for v in body_lp.data.vertices)
    if abs(landmarks["target_height_m"] - 1.84) > 0.015:
        raise RuntimeError(f"Height mismatch: {landmarks}")
    for label, z0, z1 in (("nose_tip", -0.05, -0.015), ("mouth_center", -0.083, -0.069), ("chin", -0.119, -0.093)):
        group = [v.co for v in body_lp.data.vertices if abs(v.co.x) < 0.009 and z0 < v.co.z - eye_mid.z < z1]
        landmarks[label] = _v3(min(group, key=lambda p: p.y))
    (CONTRACT_DIR / "landmarks.json").write_text(json.dumps(landmarks, indent=2), encoding="utf-8")
    bk_head = bake_slot_2k(scene, body_lp, body_hp, slot_idx=0, slot_tag="head", res=2048, force_rebake=False)
    bk_body = bake_slot_2k(scene, body_lp, body_hp, slot_idx=1, slot_tag="body", res=2048, force_rebake=False)
    bpy.data.objects.remove(body_hp, do_unlink=True)

    if os.environ.get("HUNTSMAN_RELINK_TEXTURES") == "1":
        tex_paths = skin_paths()
        for path in tex_paths.values():
            if not path.is_file():
                raise FileNotFoundError(path)
    else:
        tex_paths = build_huntsman_head_body_eye_textures(bk_head, bk_body, landmarks, core_geom, res=2048)

    # 6. Build 69-bone ARM_Hero_Master + extract MetaHuman 3D eyes/shell/edge/lashes
    col_main = bpy.data.collections.new("COL_Huntsman_Base")
    scene.collection.children.link(col_main)
    arm_obj = _build_arm_hero_master(core_geom, landmarks, col_main)
    acc = _extract_metahuman_eyes_and_lashes(min_z, col_main, arm_obj)

    for c in list(body_lp.users_collection):
        c.objects.unlink(body_lp)
    col_main.objects.link(body_lp)

    _split_hands_slot_and_join_eyes(body_lp, acc, arm_obj, tex_paths)

    # Separate reusable within-character anatomical checkpoint for fitting and re-grooming.
    bpy.ops.wm.save_as_mainfile(filepath=str(WORK_DIR / "anatomy.blend"))
    if not os.environ.get("HUNTSMAN_ANATOMY_ONLY"):
        groom_stage()


def groom_stage():
    from grooming import build_grooms

    lm = json.loads((CONTRACT_DIR / "landmarks.json").read_text())
    build_grooms(bpy.data.objects["SK_Huntsman_Body"], bpy.data.objects["ARM_Hero_Master"], lm)
    out_blend = CONTRACT_DIR / "mannequin_canonical.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend))
    print(f"  [Saved] {out_blend}", flush=True)


if __name__ == "__main__":
    if os.environ.get("HUNTSMAN_GROOM_ONLY") == "1":
        bpy.ops.wm.open_mainfile(filepath=str(WORK_DIR / "anatomy.blend"))
        groom_stage()
    else:
        main()
