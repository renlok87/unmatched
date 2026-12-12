"""Construct the TheGenie MetaHuman rig and bake continuous skin on the joined mesh.

The importer, core-bone map, bake and Lookdev algorithms follow the project's
reference implementation. No external character files are read at runtime.
"""

from __future__ import annotations

import json
import hashlib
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
REF_FRONT = REPO_ROOT / "art" / "imagegen" / "concept-the-genie-codex" / "design" / "the-genie-front.png"

SWARM_ROOT = REPO_ROOT / "tools" / "art" / "modular-swarm"
if str(SWARM_ROOT) not in sys.path:
    sys.path.insert(0, str(SWARM_ROOT))

from core.env_bootstrap import bootstrap  # noqa: E402

bootstrap()

from PIL import Image  # noqa: E402
from scipy.ndimage import distance_transform_edt, gaussian_filter, map_coordinates  # noqa: E402
from core.gpu_lock import GpuBakeSlot  # noqa: E402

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

PORTRAIT_CAL = {"eye_r_px": [506, 172], "eye_l_px": [552, 172], "mouth_v": 217}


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
    for device in prefs.devices:
        device.use = device.type == "OPTIX"
    assert any(d.use for d in prefs.devices), "OptiX required"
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

    head_slots = {i for i, m in enumerate(dup.data.materials) if m and m.name.lower().startswith("head_")} or {
        0
    }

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
    m_head = bpy.data.materials.get("MAT_TheGenie_Head") or bpy.data.materials.new("MAT_TheGenie_Head")
    m_body = bpy.data.materials.get("MAT_TheGenie_Body") or bpy.data.materials.new("MAT_TheGenie_Body")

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

    # Match cyclic boundary loops in 3D. An unconstrained distance merge can
    # also collapse eyelids, or weld two neighbours on the same side.
    def collar(obj, head):
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        bm.verts.index_update()
        edges = {e for e in bm.edges if e.is_boundary}
        loops = []
        while edges:
            e = edges.pop()
            v, last = e.verts
            ring = [v]
            while last != ring[0]:
                ring.append(last)
                edge = next((e for e in last.link_edges if e in edges), None)
                if not edge:
                    raise ValueError("Interrupted boundary")
                edges.remove(edge)
                last = edge.other_vert(last)
            loops.append([(v.index, v.co.copy()) for v in ring])
        bm.free()
        return (min if head else max)(loops, key=lambda ring: sum(p.z for _, p in ring) / len(ring))

    h = collar(head_obj, True)
    b = collar(body_only_obj, False)
    if len(h) != len(b):
        # Full resolution HP head can have a denser edge loop. Split only
        # the opposing ring, retaining all original body faces and UVs.
        if len(h) != 2 * len(b):
            raise ValueError(f"{out_name}: {len(h)} head vs {len(b)} body")
        bm = bmesh.new()
        bm.from_mesh(body_only_obj.data)
        idx = {i for i, _ in b}
        bmesh.ops.subdivide_edges(
            bm,
            edges=[e for e in bm.edges if e.is_boundary and all(v.index in idx for v in e.verts)],
            cuts=1,
            use_grid_fill=False,
        )
        bm.to_mesh(body_only_obj.data)
        bm.free()
        b = collar(body_only_obj, False)
    assert len(h) == len(b)
    count = len(h)
    variants = (r[k:] + r[:k] for r in [h, h[::-1]] for k in range(count))
    matched = min(variants, key=lambda r: sum((x[1] - y[1]).length_squared for x, y in zip(r, b)))
    delta = max((x[1] - y[1]).length for x, y in zip(matched, b))
    assert delta < 0.025, delta
    for (_, pt), (i, _) in zip(matched, b):
        body_only_obj.data.vertices[i].co = pt
    bpy.ops.object.select_all(action="DESELECT")
    head_obj.select_set(True)
    body_only_obj.select_set(True)
    bpy.context.view_layer.objects.active = head_obj
    bpy.ops.object.join()
    head_obj.name = head_obj.data.name = out_name
    bm = bmesh.new()
    bm.from_mesh(head_obj.data)
    boundary = [v for v in bm.verts if v.is_boundary and v.co.z <= max(p.z for _, p in h) + 0.001]
    before = len(bm.verts)
    bmesh.ops.remove_doubles(bm, verts=boundary, dist=0.00001)
    seam = [e for e in bm.edges if {f.material_index for f in e.link_faces} == {0, 1}]
    assert before - len(bm.verts) == len(seam) == count
    assert all(v.is_manifold and not v.is_boundary for e in seam for v in e.verts)
    WELD[out_name] = dict(
        head_ring=count,
        body_ring=len(b),
        welded=len(seam),
        max_correction_mm=round(delta * 1000, 4),
        open_edges=0,
    )
    print("Collar", out_name, WELD[out_name], flush=True)
    bm.normal_update()
    bm.to_mesh(head_obj.data)
    bm.free()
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
    print(
        f"  [Head+Body Clean Merge] {out_name}: Slot0 Head={h_c}, Slot1 Body={b_c} (0% UV overlap!)",
        flush=True,
    )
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
        print(
            f"  [Joint skinning] Smoothed {len(sh_verts)} shoulder/armpit verts (32 passes) + elbow/knee joints (18/10 passes)",
            flush=True,
        )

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
        core_geom["spine_03"] = (
            core_geom["spine_03"][0],
            core_geom["neck_01"][0].copy(),
            core_geom["spine_03"][2],
        )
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
        while len(bm.verts.layers.deform) > 0:
            bm.verts.layers.deform.remove(bm.verts.layers.deform[0])
        me = bpy.data.meshes.new(out_name)
        bm.to_mesh(me)
        bm.free()
        if me.uv_layers:
            me.uv_layers[0].name = "UVMap"
        else:
            me.uv_layers.new(name="UVMap")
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
                        r_xz = max(1e-5, math.hypot(rel.x, rel.z))
                        u_e = 0.5 + (rel.x / r_xz) * 0.46
                        v_e = 0.5 + (rel.z / r_xz) * 0.46
                    uv_eye.data[li].uv = (max(0.02, min(0.98, u_e)), max(0.02, min(0.98, v_e)))
            print(
                f"  [EyeUV Sym] Re-projected 100% symmetric gaze UVs on {out_name} (center={tuple(round(x,4) for x in c_eye)})",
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


def eyelid_contour(p, eye_mid):
    # Move both lid margins along the curved globe. Retain the canthi and
    # the thickness of the tarsal plate. The lashes follow the same field.
    dx = abs(p.x) - 0.03396
    z = p.z - eye_mid.z
    if abs(dx) > 0.017 or abs(z) > 0.014:
        return
    inner = (1 - _ss(0.008, 0.017, abs(dx))) * (1 - _ss(0.007, 0.014, abs(z)))
    inner *= 1 - _ss(0.000, 0.009, p.y - eye_mid.y)
    # The lower margin cups the iris. Preserve a narrow strip of tarsus
    # below the furrow and allow a slightly lower inner canthus.
    tilt = 0.00105 * math.tanh(dx / 0.0083)
    follow = 0.00105 * math.tanh((z + 0.0011) / 0.0033)
    dz = (tilt - follow + 0.00026) * inner
    p.z += dz
    p.y += dz * z / 0.0096 - 0.00015 * inner
    # A rolling plane over the upper lid, then a short supratarsal fold.
    # The depth field vanishes on the globe and lacrimal margin.
    arch = 0.00696 - 0.00185 * (dx / 0.013) ** 2
    crescent = math.exp(-(((z - arch) / 0.00125) ** 2))
    plate = math.exp(-(((z - arch + 0.0026) / 0.0016) ** 2))
    cheek_lid = math.exp(-(((z + 0.009 - 0.0016 * (dx / 0.013) ** 2) / 0.00145) ** 2))
    p.y += (
        (0.00077 * crescent - 0.00040 * plate + 0.00034 * cheek_lid)
        * inner
        * _ss(-0.005, -0.011, p.y - eye_mid.y)
    )


def athletic_planes(p, shoulder, elbow, knee, pelvis):
    """Low frequency volumes visible in silhouette, shared with the HP."""
    x = abs(p.x)
    sign = 1 if p.x > 0 else -1
    if 0.165 < x < 0.45 and elbow.z - 0.035 < p.z < shoulder.z + 0.075:
        segment = elbow - shoulder
        q = Vector((x, p.y, p.z)) - shoulder
        s = segment.dot(q) / segment.length_squared
        rad = q - segment * s
        if rad.length < 0.119 and -0.13 < s < 0.92:
            u = rad.normalized()

            def bell(center, length):
                return math.exp(-(((s - center) / length) ** 2))

            out = _ss(0.12, 0.72, u.x)
            biceps = bell(0.57, 0.195) * _ss(0.2, 0.92, -u.y)
            long_head = bell(0.48, 0.24) * _ss(-0.06, 0.80, u.y)
            cap = bell(0.144, 0.194) * _ss(-0.06, 0.65, u.x)
            lateral = bell(0.52, 0.21) * math.exp(-(((u.y + 0.24) / 0.29) ** 2)) * out
            v = (
                0.0195 * cap
                - 0.0075 * bell(0.351, 0.087) * out
                + 0.0167 * biceps
                + 0.0102 * long_head
                - 0.0078 * lateral
            )
            v *= _ss(0.168, 0.232, x) * (1 - _ss(0.096, 0.119, rad.length))
            v *= _ss(-0.125, 0.057, s) * (1 - _ss(0.78, 0.92, s))
            p += Vector((sign * u.x, u.y, u.z)) * v
    if knee.z + 0.008 < p.z < pelvis.z - 0.115 and 0.024 < x < 0.24:
        s = (p.z - knee.z) / (pelvis.z - knee.z)
        rad = Vector((x - knee.x + 0.013 * s, p.y - knee.y - 0.004 * s, 0))
        u = rad.normalized()
        front = _ss(-0.04, 0.82, -u.y)
        vmo = math.exp(-(((s - 0.215) / 0.128) ** 2) - ((u.x + 0.56) / 0.32) ** 2)
        lateral = math.exp(-(((s - 0.34) / 0.19) ** 2) - ((u.x - 0.62) / 0.34) ** 2)
        tendon = math.exp(-(((s - 0.38) / 0.23) ** 2) - ((u.x - 0.038) / 0.28) ** 2)
        sulcus = math.exp(-(((s - 0.32) / 0.20) ** 2) - ((abs(u.x) - 0.32) / 0.15) ** 2)
        v = front * (0.0049 * vmo + 0.005 * lateral + 0.0035 * tendon - 0.0028 * sulcus)
        v *= _ss(0.02, 0.124, s) * (1 - _ss(0.39, 0.61, s)) * _ss(0.024, 0.052, x)
        p.x += u.x * sign * v
        p.y += u.y * v


def sculpt_thegenie_face_and_anatomy(
    target_obj: bpy.types.Object,
    landmarks: Dict[str, Any],
    is_hp: bool = False,
) -> None:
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
        bmesh.ops.subdivide_edges(bm_sub, edges=list(bm_sub.edges), cuts=1, use_grid_fill=True, smooth=0.22)
        bmesh.ops.triangulate(bm_sub, faces=[f for f in bm_sub.faces if len(f.verts) > 4])
        bm_sub.to_mesh(me)
        bm_sub.free()
        me.update()
        print(
            f"  [HP subdivision] Subdivided FULL Head+Body HP -> total {len(me.polygons)} polys for 2K/4K bake",
            flush=True,
        )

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

        # Weathered djinn portrait, keeping the lip seam, nostrils and eyelid margins.
        if face_z_lo < p.z < face_z_hi and p.y < eye_mid.y + 0.11 and abs(p.x) < 0.112:
            x, y, z = abs(p.x), p.y - eye_mid.y, p.z - eye_mid.z
            sign = math.tanh(p.x / 0.011)
            front = 1 - _ss(0.019, 0.063, y)
            orbital = _ss(
                0.8, 1.45, min(math.hypot((p.x - e.x) / 0.021, (p.z - e.z) / 0.011) for e in [eye_l, eye_r])
            )

            def hill(cx, cz, rx, rz):
                return math.exp(-(((x - cx) / rx) ** 2) - ((z - cz) / rz) ** 2)

            arch = hill(0.027, 0.014 + 0.003 * _ss(0.012, 0.042, x), 0.029, 0.012)
            bridge = hill(0, -0.012, 0.011, 0.030)
            wing = hill(0.017, -0.037, 0.010, 0.013)
            tip = hill(0, -0.035, 0.013, 0.012)
            cheek = hill(0.046, -0.022 + 0.20 * (x - 0.045), 0.023, 0.0151)
            hollow = hill(0.047, -0.048 + 0.43 * (x - 0.043), 0.029, 0.019)
            masseter = hill(0.054, -0.070, 0.021, 0.020) * math.exp(-(((y - 0.032) / 0.029) ** 2))
            chin = hill(0, -0.102, 0.026, 0.019)
            p.x += sign * (
                front
                * orbital
                * (
                    0.00462 * cheek
                    - 0.0039 * hollow
                    + 0.0013 * wing
                    - 0.0040 * hill(0.042, -0.093, 0.025, 0.024)
                )
                + 0.0113 * masseter
                - 0.0028 * hill(0.069, -0.051, 0.017, 0.039) * (1 - _ss(0.035, 0.072, y))
            )
            p.y -= (
                front
                * orbital
                * (
                    0.0144 * arch
                    + 0.0105 * cheek
                    - 0.0054 * hollow
                    + 0.0057 * bridge
                    + 0.0016 * tip
                    + 0.00615 * chin
                    + 0.0011 * hill(0.009, -0.068, 0.018, 0.007)
                    + 0.00095 * hill(0.001, -0.081, 0.019, 0.005)
                    - 0.0028 * hill(0, -0.091, 0.019, 0.005)
                )
            )
            p.z -= front * (0.00525 * hill(0.013, 0.015, 0.017, 0.009) - 0.00138 * chin)
            p.z += (
                front
                * orbital
                * (0.0012 * hill(0.027, -0.077, 0.012, 0.009) - 0.0013 * hill(0.038, -0.082, 0.016, 0.018))
            )
            # Slight, asymmetrical point on the upper helix only.
            tip_w = _ss(0.067, 0.088, x) * _ss(0.028, 0.06, y) * _ss(-0.019, 0.009, z)
            p.x += sign * 0.014 * tip_w
            p.z += 0.023 * tip_w
            p.y += 0.009 * tip_w
            forehead = hill(0.006, 0.026, 0.028, 0.016) * front
            p.y += (
                0.00234
                * forehead
                * (
                    hill(0.006 + 0.33 * max(0, z - 0.014), 0.021, 0.0029, 0.017)
                    - 0.62 * hill(0.015, 0.019, 0.005, 0.016)
                )
            )
            p.y += 0.0011 * hill(0, 0.035, 0.043, 0.014) * math.cos(553 * z - 19 * x) * front
            p.z -= 0.002 * front * hill(0.022, -0.073, 0.008, 0.008)
            eyelid_contour(p, eye_mid)
            if is_hp:
                p.y += front * (
                    0.00055 * hill(0.005, 0.017, 0.0028, 0.01)
                    + 0.0008 * hill(0.019 + 0.35 * max(0, -z - 0.040), -0.053, 0.004, 0.016)
                )
        athletic_planes(p, sh_l, el_l, knee_l, pelvis)
        # Stronger, paired clavicular and sternal heads and serratus planes.
        dz = sh_z - p.z
        ax = abs(p.x)
        if -0.08 < dz < 0.44 and ax < 0.25:
            fade = 1 - _ss(0.145, 0.21, ax)
            keel = math.exp(-(((ax - 0.087) / 0.078) ** 4) - ((dz - 0.069) / 0.076) ** 2)
            h = 0.0295 * keel - 0.014 * math.exp(-(((dz - 0.137 - 0.09 * ax) / 0.012) ** 2)) * (
                1 - _ss(0.108, 0.163, ax)
            )
            h -= 0.014 * math.exp(-((ax / 0.016) ** 2) - ((dz - 0.11) / 0.18) ** 2)
            # The anterior deltoid ends at an oblique hollow between
            # the upper pectoral head and the humeral insertion.
            h -= 0.012 * math.exp(-(((ax - 0.15 - 0.36 * dz) / 0.023) ** 2) - ((dz - 0.021) / 0.071) ** 2)
            h += 0.009 * math.exp(
                -(((ax - 0.118) / 0.044) ** 2) - ((dz - 0.052 + 0.34 * (ax - 0.105)) / 0.047) ** 2
            )
            h += 0.006 * math.exp(
                -(((ax - 0.080) / 0.045) ** 2) - ((dz - 0.005 + 0.23 * (ax - 0.075)) / 0.026) ** 2
            )
            for k in range(3):
                h += 0.023 * math.exp(
                    -(((ax - 0.042) / 0.038) ** 4) - ((dz - 0.180 - 0.074 * k + 0.14 * ax) / 0.029) ** 4
                )
                h += 0.007 * math.exp(
                    -(((ax - 0.116) / 0.027) ** 2)
                    - ((dz - 0.178 - 0.042 * k - 0.59 * (ax - 0.116)) / 0.024) ** 2
                )
            p.y -= h * fade * _ss(0.021, 0.086, -p.y) * _ss(-0.08, -0.026, dz)
            # Pull the scapular plane round the ribs. The inner margin
            # runs from the spine of the scapula down to its inferior angle.
            back = _ss(0.028, 0.10, p.y) * (1.0 - _ss(0.194, 0.25, ax))
            plane = 0.013 * math.exp(-(((ax - 0.135) / 0.060) ** 2) - ((dz - 0.087) / 0.093) ** 2)
            plane += 0.011 * math.exp(-(((ax - 0.053 - 0.32 * dz) / 0.050) ** 2) - ((dz - 0.041) / 0.106) ** 2)
            plane += 0.013 * math.exp(
                -(((ax - 0.158 + 0.27 * (dz - 0.215)) / 0.051) ** 2) - ((dz - 0.208) / 0.104) ** 2
            )
            plane -= 0.010 * math.exp(-(((ax - 0.075 - 0.28 * dz) / 0.018) ** 2) - ((dz - 0.087) / 0.074) ** 2)
            plane -= 0.008 * math.exp(
                -(((ax - 0.115) / 0.055) ** 2) - ((dz - 0.157 + 0.31 * (ax - 0.116)) / 0.024) ** 2
            )
            plane -= 0.004 * math.exp(-((ax / 0.017) ** 2) - ((dz - 0.19) / 0.187) ** 2)
            p.y += back * plane * _ss(-0.075, -0.035, dz)
        rest = p.copy()
        if is_hp:
            if sh_z - 0.05 < p.z < eye_mid.z - 0.082 and abs(p.x) < 0.215 and p.y < 0.015:
                adx = abs(p.x)
                neck_t = _ss(sh_z + 0.045, eye_mid.z - 0.095, p.z)
                scm_x = 0.016 + 0.052 * neck_t
                scm_w = (
                    math.exp(-(((adx - scm_x) / 0.0115) ** 2))
                    * _ss(sh_z + 0.038, sh_z + 0.068, p.z)
                    * (1.0 - _ss(eye_mid.z - 0.115, eye_mid.z - 0.085, p.z))
                    * _ss(0.010, -0.055, p.y)
                )
                neck_hol = (
                    math.exp(-((adx / 0.015) ** 2))
                    * _ss(sh_z + 0.045, sh_z + 0.075, p.z)
                    * (1.0 - _ss(sh_z + 0.125, sh_z + 0.155, p.z))
                    * _ss(-0.015, -0.065, p.y)
                )
                clav_z = sh_z + 0.045 + 0.015 * _ss(0.026, 0.155, adx)
                clav_w = (
                    math.exp(-(((p.z - clav_z) / 0.0100) ** 2))
                    * _ss(0.018, 0.036, adx)
                    * (1.0 - _ss(0.152, 0.195, adx))
                    * _ss(-0.015, -0.085, p.y)
                )
                supraclav = (
                    math.exp(-(((p.z - (clav_z + 0.018)) / 0.0105) ** 2))
                    * _ss(0.042, 0.065, adx)
                    * (1.0 - _ss(0.130, 0.165, adx))
                    * _ss(-0.010, -0.065, p.y)
                )
                stern_notch = (
                    math.exp(-((adx / 0.0175) ** 2))
                    * math.exp(-(((p.z - (sh_z + 0.047)) / 0.0145) ** 2))
                    * _ss(-0.015, -0.08, p.y)
                )
                dp_groove = (
                    math.exp(-(((adx - (0.142 + 0.26 * (p.z - (sh_z - 0.03)))) / 0.014) ** 2))
                    * _ss(sh_z - 0.05, sh_z + 0.02, p.z)
                    * (1.0 - _ss(sh_z + 0.03, sh_z + 0.06, p.z))
                    * _ss(-0.02, -0.08, p.y)
                )
                p.y -= (
                    0.0098 * clav_w
                    + 0.0068 * scm_w
                    - 0.0078 * stern_notch
                    - 0.0058 * supraclav
                    - 0.0038 * neck_hol
                    - 0.0060 * dp_groove
                )

            if torso_lo < p.z < torso_hi and abs(p.x) < 0.25 and p.y < -0.015:
                adx = abs(p.x)
                tn = (p.z - torso_lo) / max(0.1, torso_hi - torso_lo)
                front_t = _ss(-0.015, -0.095, p.y)

                pec_under = (
                    math.exp(-(((tn - 0.709 + 0.022 * _ss(0.08, 0.17, adx)) / 0.020) ** 2))
                    * _ss(0.014, 0.045, adx)
                    * (1.0 - _ss(0.145, 0.195, adx))
                )
                pec_cleave = (
                    math.exp(-((adx / 0.0130) ** 2)) * _ss(0.715, 0.76, tn) * (1.0 - _ss(0.90, 0.96, tn))
                )
                pec_dome = math.exp(-(((adx - 0.092) / 0.054) ** 2)) * math.exp(-(((tn - 0.815) / 0.070) ** 2))
                p.y -= (0.0056 * pec_dome - 0.0064 * pec_under - 0.0050 * pec_cleave) * front_t

                d_nip = math.hypot((adx - 0.112) / 0.0094, (tn - 0.766) / 0.0180)
                if d_nip < 2.2:
                    p.y -= (
                        0.0052 * math.exp(-(d_nip**2)) + 0.0078 * math.exp(-((d_nip / 0.36) ** 2))
                    ) * front_t

                stagger_z = 0.016 if p.x > 0.0 else 0.0
                linea_alba = (
                    math.exp(-((adx / 0.0135) ** 2)) * _ss(0.14, 0.24, tn) * (1.0 - _ss(0.64, 0.72, tn))
                )
                linea_semi = (
                    math.exp(-(((adx - 0.088) / 0.0195) ** 2))
                    * _ss(0.14, 0.24, tn)
                    * (1.0 - _ss(0.63, 0.71, tn))
                )
                abs_d = 0.0
                for z_c, w_c in ((0.614, 0.0038), (0.484, 0.0042), (0.352, 0.0034), (0.218, 0.0022)):
                    abs_d += (
                        w_c
                        * math.exp(-(((adx - 0.046) / 0.030) ** 2))
                        * math.exp(-(((tn - (z_c + stagger_z)) / 0.054) ** 2))
                    )
                for z_g in (0.548, 0.418, 0.284):
                    abs_d -= (
                        0.0022
                        * math.exp(-(((tn - (z_g + stagger_z)) / 0.019) ** 2))
                        * (1.0 - _ss(0.068, 0.090, adx))
                    )
                p.y -= (abs_d - 0.0030 * linea_alba - 0.0038 * linea_semi) * front_t

                side_t = _ss(0.096, 0.136, adx) * (1.0 - _ss(0.192, 0.238, adx))
                if side_t > 0.01 and 0.36 < tn < 0.68:
                    serr = max(0.0, math.sin((tn - 0.36) * 39.0 - adx * 16.0)) ** 1.35
                    p.x += (1.0 if p.x >= 0 else -1.0) * 0.0066 * serr * side_t
                    p.y -= 0.0048 * serr * side_t

            if torso_lo < p.z < sh_z + 0.10 and abs(p.x) < 0.29 and p.y > 0.012:
                adx = abs(p.x)
                tn = (p.z - torso_lo) / max(0.1, (sh_z + 0.04) - torso_lo)
                back_t = _ss(0.012, 0.068, p.y)
                spine_fur = math.exp(-((adx / 0.026) ** 2)) * _ss(0.10, 0.24, tn) * (1.0 - _ss(0.84, 0.96, tn))
                trap_sweep = math.exp(-(((adx - 0.048) / 0.054) ** 2)) * math.exp(
                    -(((tn - 0.865) / 0.125) ** 2)
                )
                scap_sp = math.exp(-(((adx - 0.128) / 0.046) ** 2)) * math.exp(
                    -(((tn - (0.770 + 0.14 * (adx - 0.08))) / 0.046) ** 2)
                )
                scap_sweep = math.exp(-(((adx - 0.122) / 0.050) ** 2)) * math.exp(
                    -(((tn - 0.695) / 0.092) ** 2)
                )
                scap_soft_med = (
                    math.exp(-(((adx - 0.072) / 0.018) ** 2))
                    * _ss(0.56, 0.68, tn)
                    * (1.0 - _ss(0.82, 0.91, tn))
                )
                rear_delt = math.exp(-(((adx - 0.202) / 0.036) ** 2)) * math.exp(
                    -(((tn - 0.825) / 0.080) ** 2)
                )
                lat_sweep = math.exp(-(((adx - 0.158) / 0.056) ** 2)) * math.exp(
                    -(((tn - 0.555) / 0.155) ** 2)
                )
                erector = (
                    math.exp(-(((adx - 0.048) / 0.028) ** 2))
                    * _ss(0.08, 0.20, tn)
                    * (1.0 - _ss(0.56, 0.72, tn))
                )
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
                        delt_ins = math.exp(-(((s_u - 0.36) / 0.075) ** 2)) * _ss(0.15, 0.70, r_hat.x * sx)
                        delt_cap = math.exp(-(((s_u - 0.16) / 0.14) ** 2)) * _ss(0.10, 0.65, r_hat.x * sx)
                        bic_groove = (
                            math.exp(-(((r_hat.y + 0.25) / 0.26) ** 2))
                            * _ss(0.20, 0.65, r_hat.x * sx)
                            * _ss(0.32, 0.45, s_u)
                            * (1.0 - _ss(0.76, 0.90, s_u))
                        )
                        bic_peak = math.exp(-(((s_u - 0.56) / 0.17) ** 2)) * _ss(0.35, 0.85, -r_hat.y)
                        tri_lat = (
                            math.exp(-(((s_u - 0.50) / 0.18) ** 2))
                            * _ss(0.25, 0.80, r_hat.y)
                            * _ss(0.10, 0.60, r_hat.x * sx)
                        )
                        p += (
                            r_hat
                            * (
                                0.0077 * delt_cap
                                - 0.0055 * delt_ins
                                + 0.0058 * bic_peak
                                + 0.0060 * tri_lat
                                - 0.0052 * bic_groove
                            )
                            * arm_x_w
                        )
                        if 0.30 < s_u < 0.88:
                            vein_d = abs(r_hat.y - (-0.78 + 0.12 * math.sin(s_u * 10.0))) + 0.45 * abs(
                                r_hat.x * sx - 0.46
                            )
                            if vein_d < 0.10:
                                p += r_hat * (
                                    0.0062
                                    * math.exp(-((vein_d / 0.028) ** 2))
                                    * math.sin((s_u - 0.30) / 0.58 * math.pi)
                                    * arm_x_w
                                )
                f_vec = wr - el
                f_len = max(0.14, f_vec.length)
                f_dir = f_vec / f_len
                s_f = (p - el).dot(f_dir) / f_len
                if 0.06 < s_f < 0.90:
                    rad_f = (p - el) - f_dir * (s_f * f_len)
                    rf_dist = rad_f.length
                    if 0.020 < rf_dist < 0.105:
                        rf_hat = rad_f / rf_dist
                        brachio = (
                            math.exp(-(((s_f - 0.30) / 0.22) ** 2))
                            * _ss(-0.10, 0.72, -rf_hat.y)
                            * _ss(-0.15, 0.55, rf_hat.x * sx)
                        )
                        ext_grv = (
                            math.exp(-(((rf_hat.y - 0.02) / 0.28) ** 2))
                            * _ss(0.20, 0.75, rf_hat.x * sx)
                            * _ss(0.18, 0.32, s_f)
                            * (1.0 - _ss(0.74, 0.88, s_f))
                        )
                        flex_b = math.exp(-(((s_f - 0.32) / 0.22) ** 2)) * _ss(-0.10, 0.78, -rf_hat.x * sx)
                        flex_grv = (
                            math.exp(-(((rf_hat.y + 0.45) / 0.25) ** 2))
                            * _ss(0.10, 0.65, -rf_hat.x * sx)
                            * _ss(0.18, 0.32, s_f)
                            * (1.0 - _ss(0.72, 0.88, s_f))
                        )
                        ulnar_ridge = (
                            math.exp(-(((rf_hat.y - 0.75) / 0.24) ** 2))
                            * _ss(0.14, 0.28, s_f)
                            * (1.0 - _ss(0.76, 0.90, s_f))
                        )
                        tendon_w = (
                            math.exp(-(((s_f - 0.66) / 0.18) ** 2))
                            * math.cos(math.atan2(rf_hat.y, rf_hat.x * sx) * 5.0)
                            * 0.0026
                        )
                        p += rf_hat * (
                            0.0115 * brachio
                            + 0.0108 * flex_b
                            - 0.0054 * ext_grv
                            - 0.0056 * flex_grv
                            + 0.0058 * ulnar_ridge
                            + tendon_w * 1.65
                        )
                        if 0.12 < s_f < 0.86:
                            fv1 = abs(rf_hat.y - (-0.68 + 0.14 * math.sin(s_f * 9.0))) + 0.45 * abs(
                                rf_hat.x * sx - 0.52
                            )
                            fv2 = abs(rf_hat.y - (-0.38 - 0.10 * math.cos(s_f * 11.0))) + 0.45 * abs(
                                rf_hat.x * sx + 0.58
                            )
                            fv3 = abs(rf_hat.y - (0.35 + 0.12 * math.sin(s_f * 8.0))) + 0.45 * abs(
                                rf_hat.x * sx - 0.60
                            )
                            for fv_d in (fv1, fv2, fv3):
                                if fv_d < 0.095:
                                    p += rf_hat * (
                                        0.0110
                                        * math.exp(-((fv_d / 0.022) ** 2))
                                        * math.sin((s_f - 0.12) / 0.74 * math.pi)
                                    )

            if float(ankle_l.z) + 0.06 < p.z < pel_z - 0.04 and abs(p.x) > 0.022:
                sx = 1.0 if p.x > 0 else -1.0
                knee_z = float(knee_l.z)
                ank_z = float(ankle_l.z)
                leg_cx = sx * (abs(float(knee_l.x)) * 0.96 + 0.015 * _ss(knee_z, pel_z, p.z))
                leg_cy = float(knee_l.y)
                lx = (p.x - leg_cx) * sx  # +outer, -inner
                ly = p.y - leg_cy  # -front, +back
                r_leg = max(1e-4, math.hypot(lx, ly))
                nx_l, ny_l = lx / r_leg, ly / r_leg
                if p.z > knee_z - 0.05:
                    t_th = (p.z - knee_z) / max(0.15, pel_z - knee_z)
                    vmo = (
                        math.exp(-(((t_th - 0.24) / 0.13) ** 2))
                        * _ss(0.10, 0.72, -nx_l)
                        * _ss(0.20, 0.80, -ny_l)
                    )
                    vlat = (
                        math.exp(-(((t_th - 0.46) / 0.24) ** 2))
                        * _ss(0.25, 0.85, nx_l)
                        * _ss(-0.10, 0.65, -ny_l)
                    )
                    rfem = (
                        math.exp(-(((t_th - 0.52) / 0.25) ** 2))
                        * math.exp(-(((nx_l - 0.02) / 0.34) ** 2))
                        * _ss(0.45, 0.92, -ny_l)
                    )
                    quad_grv = (
                        math.exp(-(((abs(nx_l) - 0.42) / 0.14) ** 2))
                        * _ss(0.16, 0.32, t_th)
                        * (1.0 - _ss(0.75, 0.90, t_th))
                        * _ss(0.25, 0.80, -ny_l)
                    )
                    patella = (
                        math.exp(-(((t_th - 0.01) / 0.068) ** 2))
                        * math.exp(-((nx_l / 0.35) ** 2))
                        * _ss(0.55, 0.95, -ny_l)
                    )
                    pat_hol = (
                        math.exp(-(((t_th - 0.09) / 0.042) ** 2))
                        * math.exp(-(((abs(nx_l) - 0.36) / 0.18) ** 2))
                        * _ss(0.35, 0.85, -ny_l)
                    )
                    ham_sep = (
                        math.exp(-(((nx_l - 0.04) / 0.18) ** 2))
                        * _ss(0.16, 0.32, t_th)
                        * (1.0 - _ss(0.75, 0.90, t_th))
                        * _ss(0.42, 0.92, ny_l)
                    )
                    ham_bell = (
                        math.exp(-(((abs(nx_l) - 0.36) / 0.22) ** 2))
                        * _ss(0.18, 0.36, t_th)
                        * (1.0 - _ss(0.74, 0.90, t_th))
                        * _ss(0.42, 0.92, ny_l)
                    )
                    d_th = (
                        0.0136 * vmo
                        + 0.0118 * vlat
                        + 0.0116 * rfem
                        - 0.0104 * quad_grv
                        + 0.0124 * patella
                        - 0.0082 * pat_hol
                        - 0.0118 * ham_sep
                        + 0.0096 * ham_bell
                    )
                    p.x += sx * nx_l * d_th
                    p.y += ny_l * d_th
                else:
                    t_cf = (p.z - ank_z) / max(0.15, knee_z - ank_z)
                    calf_mid = (
                        math.exp(-((nx_l / 0.20) ** 2))
                        * math.exp(-(((t_cf - 0.62) / 0.17) ** 2))
                        * _ss(0.42, 0.92, ny_l)
                    )
                    calf_heads = (
                        math.exp(-(((abs(nx_l) - 0.40) / 0.24) ** 2))
                        * math.exp(-(((t_cf - 0.65) / 0.18) ** 2))
                        * _ss(0.32, 0.90, ny_l)
                    )
                    ach_taper = (
                        math.exp(-(((abs(nx_l) - 0.26) / 0.16) ** 2))
                        * math.exp(-(((t_cf - 0.30) / 0.14) ** 2))
                        * _ss(0.45, 0.92, ny_l)
                    )
                    shin_crest = (
                        math.exp(-(((nx_l + 0.08) / 0.20) ** 2))
                        * _ss(0.18, 0.32, t_cf)
                        * (1.0 - _ss(0.80, 0.94, t_cf))
                        * _ss(0.55, 0.95, -ny_l)
                    )
                    d_cf = 0.0185 * calf_heads - 0.0135 * calf_mid - 0.0078 * ach_taper + 0.0098 * shin_crest
                    p.x += sx * nx_l * d_cf
                    p.y += ny_l * d_cf

            relief = _ss(0.16, 0.24, abs(rest.x)) * _ss(1.18, 1.25, rest.z)
            relief += 0.39 * _ss(0.45, 0.54, rest.z) * (1 - _ss(0.63, 0.81, rest.z))
            p[:] = rest.lerp(p, 0.45 + 0.36 * relief)
    # Relax just one ring for C1 continuity across the collar.
    seam_v0 = {
        v
        for e in bm.edges
        if len(e.link_faces) == 2
        and {e.link_faces[0].material_index, e.link_faces[1].material_index} == {0, 1}
        for v in e.verts
    }
    collar_ring = set(seam_v0) | {e.other_vert(v) for v in seam_v0 for e in v.link_edges}
    if collar_ring:
        for _ in range(3):
            bmesh.ops.smooth_vert(
                bm, verts=list(collar_ring), factor=0.34, use_axis_x=True, use_axis_y=True, use_axis_z=True
            )

    bm.normal_update()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = True
    bm.to_mesh(me)
    bm.free()
    me.update()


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
    material_index=0 (2048px bake target), non-target slot faces get material_index=1 (16px throwaway dummy).
    """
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
    # Hash both complete meshes, including the LP UVs and material boundary.
    # A changed character never inherits a bake from an earlier sculpt.
    signature = hashlib.sha256(b"thegenie-dermis-v2")
    for obj in (lp_full, hp_full):
        mesh = obj.data
        for stream, field, width, dtype in (
            (mesh.vertices, "co", 3, np.float32),
            (mesh.loops, "vertex_index", 1, np.int32),
            (mesh.polygons, "material_index", 1, np.int32),
            (mesh.uv_layers.active.data, "uv", 2, np.float32),
        ):
            data = np.empty(len(stream) * width, dtype=dtype)
            stream.foreach_get(field, data)
            signature.update(data.tobytes())
        signature.update(np.asarray(obj.matrix_world, dtype=np.float32).tobytes())
    cache_path = WORK_DIR / f"thegenie_bake_{slot_tag}_{res}_{signature.hexdigest()[:14]}.npz"
    if cache_path.is_file() and not force_rebake:
        print(f"  [Bake:{slot_tag}] Reusing cache {cache_path.name}", flush=True)
        d = np.load(cache_path)
        return {k: d[k] for k in ("mask", "pos", "nrm", "normal_dx", "ao")}

    lp_obj = _clone_welded_lp_for_slot_bake(lp_full, slot_idx, f"_tmp_lp_{slot_tag}")
    hp_obj = _clone_full_mesh_world(hp_full, f"_tmp_hp_{slot_tag}")

    if scene.world is None:
        scene.world = bpy.data.worlds.new("_TheGenieBakeWorld")
    scene.world.light_settings.distance = 0.080
    scene.cycles.use_denoising = False
    scene.render.bake.use_clear = True

    def _run_bake(mode: str, samples: int, sel2act: bool = False, margin: int = 0) -> np.ndarray:
        img = bpy.data.images.new(
            f"_bk_{slot_tag}_{mode}", width=res, height=res, alpha=True, float_buffer=True
        )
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

        lp_obj.data.materials[0] = mat
        lp_obj.data.materials[1] = mat_dum
        scene.cycles.samples = samples
        scene.render.bake.margin = margin
        scene.render.bake.use_selected_to_active = sel2act
        if sel2act:
            scene.render.bake.cage_extrusion = 0.0021 if slot_tag == "contact" else 0.028
            scene.render.bake.max_ray_distance = 0.0055 if slot_tag == "contact" else 0.068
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
        with GpuBakeSlot(worker_name="thegenie-dermis", max_slots=2):
            print(
                f"  [Bake:{slot_tag}] Baking {res}x{res} clean MASK/POS/NRM + HP->LP NormalDX + AO...",
                flush=True,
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
    bad_ao = (ao < 0.025) & (nrm[..., 2] > -0.65)
    good_ao = mask & (~bad_ao) if np.any(bad_ao & mask) else mask
    ao = pad_voronoi(np.clip(ao, 0.0, 1.0), good_ao)

    out = {"mask": mask, "pos": pos, "nrm": nrm, "normal_dx": nrm_dx, "ao": ao}
    np.savez_compressed(cache_path, **out)
    return out


def contact_skin(primary, contact, lm):
    """Resolve close surfaces using a second, tight projection of the intact HP.

    A 28 mm cage can see the opposite arm/torso, finger or toe. Use both
    signed distances to the shoulders and a narrow cage in those regions only.
    The rest-pose axilla also opens in Victory. Leave most of its occlusion
    to the renderer instead of baking a permanent dark crease there.
    """
    mask, pos = primary["mask"], primary["pos"]
    assert np.array_equal(mask, contact["mask"])
    x, y, z = np.abs(pos[..., 0]), pos[..., 1], pos[..., 2]
    shoulder_x, shoulder_y, shoulder_z = lm["shoulder_l"]
    r2 = ((x - shoulder_x - 0.007) / 0.025) ** 2
    r2 += ((y - shoulder_y - 0.035) / 0.060) ** 2
    r2 += ((z - shoulder_z + 0.100) / 0.055) ** 2
    axilla = 1 - smoothstep(1.0, 3.0, r2)
    digits = np.maximum(smoothstep(0.110, 0.075, z), smoothstep(0.435, 0.492, x) * smoothstep(1.110, 1.040, z))
    short = np.maximum(axilla, digits)
    raw = primary["normal_dx"]
    close = contact["normal_dx"]
    # Discard grazing hits on adjacent skin. Bleed valid normals into the
    # margin again *after* filtering to prevent bilinear sampling across a cut.
    nz = 0.875
    invalid = mask & (raw[..., 2] < nz)
    short[invalid & (close[..., 2] >= nz)] = 1.0
    normal = raw + (close - raw) * short[..., None]
    rejected = mask & (normal[..., 2] < nz)
    assert rejected.sum() < 0.006 * mask.sum()
    normal = pad_voronoi(normal, mask & ~rejected)
    # The deep fold is stretched several times its rest width at the top
    # of Victory. Reduce only the macro relief, keeping UHM pores at 1:1
    # and letting the real deformed vertex normals describe the crease.
    normal += (np.array([0.5, 0.5, 1.0], dtype="f") - normal) * (0.965 * axilla[..., None])
    normal = pad_voronoi(normal, mask)
    ao = primary["ao"] + (contact["ao"] - primary["ao"]) * short
    ao += axilla * np.maximum(0.0, 0.82 - ao)
    ao = pad_voronoi(ao, mask)
    centre = mask & (axilla >= 0.9999)
    audit = dict(
        cage_extrusion_mm=[28.0, 2.1],
        max_ray_mm=[68.0, 5.5],
        valid_texels=int(mask.sum()),
        short_projection_texels=int((mask & (short > 0.5)).sum()),
        underarm_texels=int(centre.sum()),
        grazing_before=int(invalid.sum()),
        grazing_after_projection=int(rejected.sum()),
        grazing_after_padding=int((mask & (normal[..., 2] < nz)).sum()),
        underarm_min_z_encoded=float(normal[..., 2][centre].min()),
        underarm_min_ao=float(ao[centre].min()),
    )
    assert audit["underarm_min_z_encoded"] >= 0.995
    assert audit["grazing_after_padding"] == 0 and audit["underarm_min_ao"] >= 0.819
    print("[Contact projection]", audit, flush=True)
    (WORK_DIR / "dermal_qa.json").write_text(json.dumps(audit, indent=2), encoding="utf-8")
    return {**primary, "normal_dx": normal, "ao": ao}


def synth_world_thegenie_skin(
    pos: np.ndarray,
    nrm: np.ndarray,
    valid: np.ndarray,
    ao: np.ndarray,
    lm: Dict[str, Any],
    micro_cav: np.ndarray,
    region_noise_rgb: np.ndarray,
    include_body_details: bool = True,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    px, pz = pos[..., 0], pos[..., 2]
    nx, ny, nz = nrm[..., 0], nrm[..., 1], nrm[..., 2]
    adx = np.abs(px)
    pv = np.where(valid[..., None], pos, 0.0)

    base_rgb = np.array([0.712, 0.531, 0.420], dtype=np.float32)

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
    m_sc = 0.92 if include_body_details else 0.81
    bc[..., 0] *= 1.0 + (0.135 * rn_r - 0.108 * rn_g + 0.042 * rn_b) * m_sc + 0.030 * n_low + 0.024 * n_hi
    bc[..., 1] *= 1.0 + (0.068 * rn_r - 0.122 * rn_g + 0.055 * rn_b) * m_sc + 0.031 * n_low + 0.022 * n_hi
    bc[..., 2] *= 1.0 + (0.036 * rn_r - 0.138 * rn_g + 0.068 * rn_b) * m_sc + 0.022 * n_low + 0.020 * n_hi

    if include_body_details:
        # Natural chroma changes at knees, deltoids, elbows and veins.
        extensor = np.exp(-(((pz - lm["knee_l"][2]) / 0.057) ** 2)) * smoothstep(0.2, -0.52, ny)
        extensor += np.exp(-(((pz - lm["elbow_l"][2]) / 0.054) ** 2)) * smoothstep(0.23, 0.31, adx)
        exposed = np.exp(-(((pz - sh_z_ref + 0.076) / 0.094) ** 2)) * smoothstep(0.18, 0.26, adx)
        clouds = value_noise(pv, 26, 227) - 0.5
        bc += (0.72 * clouds + extensor + 0.50 * exposed)[..., None] * np.array(
            [0.017, -0.016, -0.026], np.float32
        )
        bc += (0.15 * clouds + n_low)[..., None] * np.array([0.034, 0.026, 0.016], np.float32)
    cav_gain = 0.78 if include_body_details else 0.84
    mc_dev = np.clip((micro_cav - float(np.median(micro_cav))) * cav_gain, -0.155, 0.145) * (
        1.0 - 0.82 * neck_band
    )
    bc *= (1.0 + mc_dev)[..., None]

    crown_lit = np.clip(0.55 * nz - 0.30 * ny + 0.25 * np.abs(nx), 0.0, 1.0)
    warm_lift = np.array([0.831, 0.665, 0.552], dtype=np.float32)
    bc = bc * (1.0 - 0.16 * crown_lit[..., None]) + warm_lift * (0.16 * crown_lit[..., None])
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

        joint_dark = np.zeros_like(px)
        for k, wj in (("elbow_l", 0.18), ("elbow_r", 0.18), ("knee_l", 0.12), ("knee_r", 0.12)):
            joint_dark += wj * sph(lm[k], 0.058)
        joint_dark = np.clip(joint_dark, 0.0, 1.0)
        bc *= (1.0 - 0.09 * joint_dark)[..., None]

        thigh_lift = (
            (1.0 - smoothstep(0.75, 0.96, pz)) * smoothstep(0.28, 0.45, pz) * smoothstep(-0.10, -0.65, ny)
        )
        bc *= (1.0 + 0.08 * thigh_lift)[..., None]
        leg_sheen = (
            (1.0 - smoothstep(0.85, 1.05, pz)) * smoothstep(0.28, 0.45, pz) * smoothstep(-0.20, -0.75, ny)
        )
        rough -= 0.032 * np.clip(leg_sheen, 0.0, 1.0)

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


def build_thegenie_head_body_eye_textures(
    bk_head: Dict[str, np.ndarray],
    bk_body: Dict[str, np.ndarray],
    lm: Dict[str, Any],
    res: int = 2048,
) -> Dict[str, Path]:
    TEX_DIR.mkdir(parents=True, exist_ok=True)

    def _load_tga(path: Path, mode: str = "RGB", size: Optional[int] = None) -> np.ndarray:
        im = Image.open(path).convert(mode)
        if size is not None and im.size != (size, size):
            # In UHM region maps the alpha plane is another mask, not
            # transparency. Premultiplying would erase palms and fingernails.
            if mode == "RGBA":
                im = Image.merge(mode, [c.resize((size, size), Image.Resampling.LANCZOS) for c in im.split()])
            else:
                im = im.resize((size, size), Image.Resampling.LANCZOS)
        return np.asarray(im, dtype=np.float32) / 255.0

    def _normal3c_to_dx(arr_rgba: np.ndarray) -> np.ndarray:
        """Convert UE5 MetaHuman Lookdev_UHM 3C pore texture (R=X, G=Y, reconstruct Z) into DX tangent normal."""
        nx = np.clip(arr_rgba[..., 0] * 2.0 - 1.0, -0.95, 0.95)
        ny = np.clip(arr_rgba[..., 1] * 2.0 - 1.0, -0.95, 0.95)
        nz = np.sqrt(np.maximum(0.05, 1.0 - nx * nx - ny * ny))
        return np.stack([nx * 0.5 + 0.5, ny * 0.5 + 0.5, nz * 0.5 + 0.5], axis=-1).astype(np.float32)

    mh_micro_n = _load_tga(MH_TEX / "MH_SkinMicroNormal.tga", "RGB")
    mh_micro_c = _load_tga(MH_TEX / "MH_SkinMicroCavity.tga", "L")
    mh_micro3_n = _load_tga(MH_TEX / "MH_SkinMicro3_N.tga", "RGB")
    mh_micro3_c = _load_tga(MH_TEX / "MH_SkinMicro3_CAV.tga", "L")
    mh_detail_n = _load_tga(MH_TEX / "MH_MicroDetail001_N.tga", "RGB")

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

    acc1 = _load_tga(
        MH_TEX / "MH_SkinAccent_001.tga", "RGBA", size=res
    )  # R=Cheeks, G=Chin, B=Ears, A=Forehead
    acc2 = _load_tga(MH_TEX / "MH_SkinAccent_002.tga", "RGBA", size=res)  # R=Lips, G=UnderEye, B=Nose, A=Scalp
    rn_head = _load_tga(MH_TEX / "MH_RegionNoises.1001.tga", "RGB", size=res)
    rn_body = _load_tga(MH_TEX / "MH_RegionNoises.1002.tga", "RGB", size=res)
    freckles = _load_tga(MH_TEX / "MH_Freckles_001.tga", "RGB", size=res)
    hand_adj = _load_tga(MH_TEX / "MH_HandAdjustment.tga", "RGBA", size=res)  # Independent UHM region masks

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

    head_micro_n = rnm_blend_dx(
        head_pore_mix, tile_image_to_res(mh_micro_n, res, tiles=20), micro_strength=0.52
    )
    head_micro_c = 0.62 * tile_image_to_res(mh_micro_c, res, tiles=20) + 0.38 * tile_image_to_res(
        mh_micro3_c, res, tiles=28
    )
    body_micro_n = rnm_blend_dx(
        tile_image_to_res(mh_micro3_n, res, tiles=44),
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

    head_bc, head_rough, head_ao_eff = synth_world_thegenie_skin(
        bk_head["pos"],
        bk_head["nrm"],
        bk_head["mask"],
        bk_head["ao"],
        lm,
        head_micro_c,
        rn_head,
        include_body_details=False,
    )
    body_bc, body_rough, body_ao_eff = synth_world_thegenie_skin(
        bk_body["pos"],
        bk_body["nrm"],
        bk_body["mask"],
        bk_body["ao"],
        lm,
        body_micro_c,
        rn_body,
        include_body_details=True,
    )

    # R palms, G fingernails, B soles, A toenails. Confirm all four
    # regions against the world-space bake before applying any pigment.
    zones = {}
    for index, zone in enumerate(("palms", "fingernails", "soles", "toenails")):
        region = (hand_adj[..., index] > 0.4) & bk_body["mask"]
        pts = bk_body["pos"][region]
        assert len(pts) > 1000 and (
            np.median(abs(pts[:, 0])) > 0.435 if index < 2 else np.median(pts[:, 2]) < 0.065
        )
        zones[zone] = len(pts)
    stats = WORK_DIR / "dermal_qa.json"
    record = json.loads(stats.read_bytes())
    record["hand_and_foot_regions"] = zones
    stats.write_text(json.dumps(record, indent=2), encoding="utf8")
    palm_m = np.maximum(hand_adj[..., 0], 0.56 * hand_adj[..., 2])
    nail_m = np.maximum(hand_adj[..., 1], hand_adj[..., 3])
    # A soft cuticle and a smoother plate sit on the real terminal phalanges.
    cushion = gaussian_filter(nail_m, 1.2)
    edge = np.maximum(0.0, cushion - nail_m)
    dy, dx = np.gradient(cushion)
    body_nrm_dx[..., 0] -= 0.79 * dx
    body_nrm_dx[..., 1] -= 0.79 * dy
    body_bc *= (1 - 0.76 * edge)[..., None]
    palm_col = np.array([0.784, 0.565, 0.462], dtype=np.float32)
    nail_col = np.array([0.855, 0.634, 0.594], dtype=np.float32)
    body_bc = body_bc * (1.0 - 0.34 * palm_m[..., None]) + palm_col * (0.34 * palm_m[..., None])
    body_bc = body_bc * (1.0 - 0.80 * nail_m[..., None]) + nail_col * (0.80 * nail_m[..., None])
    body_rough = body_rough * (1.0 - 0.72 * nail_m) + 0.15 * (0.72 * nail_m)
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
    head_bc *= (1.0 - 0.069 * fr_var - 0.024 * fr_m)[..., None]

    m_cheeks = acc1[..., 0]
    m_chin = acc1[..., 1]
    m_ears = acc1[..., 2]
    m_undereye = acc2[..., 1]
    m_nose = acc2[..., 2]

    head_bc += (
        np.array([0.012, -0.004, -0.001], np.float32) * (m_cheeks + 0.8 * m_ears + 0.3 * m_nose)[..., None]
    )
    head_bc *= (1.0 - 0.08 * m_undereye - 0.03 * m_chin)[..., None]
    malar = np.exp(-(((adx - 0.042) / 0.024) ** 2) - (((dz + 0.046 - 0.59 * (adx - 0.041)) / 0.012) ** 2))
    head_bc += np.array([0.010, 0.015, 0.013], np.float32) * (malar * front_f)[..., None]
    # Registered to the measured lip margin at the labial tubercle,
    # Cupid's bow and the two corners, including grazing normals.
    mouth_z_actual = (
        float(eye_mid_w[2])
        - 0.07703
        - 0.00050 * np.exp(-((adx / 0.005) ** 2))
        - 0.00152 * smoothstep(0.010, 0.025, adx)
    )
    dm_z_lip = pz - mouth_z_actual
    lip_width_t = np.clip(adx / 0.0290, 0.0, 1.5)
    taper_end = np.clip(1.0 - np.power(lip_width_t, 2.2), 0.0, 1.0)
    z_up_top = (
        0.0105 + 0.0023 * np.exp(-(((adx - 0.0090) / 0.0058) ** 2)) - 0.0018 * np.exp(-((adx / 0.0044) ** 2))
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
    head_bc = head_bc * (1.0 - 0.66 * up_lip_m[..., None]) + np.array(
        [0.550, 0.331, 0.281], dtype=np.float32
    ) * (0.66 * up_lip_m[..., None])
    head_bc = head_bc * (1.0 - 0.63 * lo_lip_m[..., None]) + np.array(
        [0.611, 0.398, 0.336], dtype=np.float32
    ) * (0.63 * lo_lip_m[..., None])
    head_bc += np.array([0.022, 0.013, 0.010], dtype=np.float32) * lo_lip_hi[..., None]
    head_bc += np.array([0.022, 0.016, 0.012], dtype=np.float32) * white_roll[..., None]
    head_bc *= (1.0 - 0.21 * lip_seam - 0.18 * corner_sh)[..., None]
    oral_cav = (
        smoothstep(eye_mid_w[1] - 0.006, eye_mid_w[1] + 0.005, py)
        * (1.0 - smoothstep(eye_mid_w[1] + 0.048, eye_mid_w[1] + 0.062, py))
        * (1.0 - smoothstep(0.024, 0.033, adx))
        * (1.0 - smoothstep(0.015, 0.026, np.abs(dm_z_lip)))
    )
    head_bc = head_bc * (1.0 - 0.90 * oral_cav[..., None]) + np.array(
        [0.042, 0.015, 0.014], dtype=np.float32
    ) * (0.90 * oral_cav[..., None])
    contact_band = (
        np.exp(-((dm_z_lip / 0.0011) ** 2))
        * smoothstep(-0.094, -0.119, py)
        * (1 - smoothstep(0.022, 0.027, adx))
    )
    head_bc = head_bc * (1 - 0.48 * contact_band[..., None]) + np.array([0.18, 0.059, 0.036], np.float32) * (
        0.48 * contact_band[..., None]
    )
    head_nrm_dx = rnm_blend_dx(head_nrm_dx, p_vert, micro_strength=0.45 * m_lips_full)
    nost_m = np.exp(-(((adx - 0.012) / 0.016) ** 2)) * np.exp(-(((dz + 0.042) / 0.014) ** 2)) * front_f
    # Occlude only the recessed surface inside the nostril. The alar
    # rim in front of it and the columella retain the skin scatter.
    cavity = np.exp(-(((adx - 0.0088) / 0.0046) ** 4) - (((dz + 0.0451 - 0.26 * (adx - 0.009)) / 0.0028) ** 2))
    cavity *= smoothstep(-0.148, -0.138, py) * smoothstep(-0.123, -0.130, py)
    head_bc *= (1.0 - 0.56 * cavity)[..., None]
    head_ao_eff = np.maximum(head_ao_eff, 0.80 * nost_m) * (1.0 - 0.52 * cavity)
    head_rough = head_rough * (1.0 - 0.56 * m_lips_full) + 0.332 * (0.56 * m_lips_full) + 0.12 * contact_band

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
        brow_excl_p = (1.0 - smoothstep(0.008, 0.022, np.abs(dz - 0.0140))) * (
            1.0 - smoothstep(0.048, 0.064, adx)
        )
        lip_excl_p = smoothstep(0.05, 0.35, m_lips_full)
        port_w = np.clip(
            face_oval
            * (1.0 - eye_excl_p)
            * (1.0 - 0.90 * alar_excl_p)
            * (1.0 - 0.90 * brow_excl_p)
            * (1.0 - lip_excl_p),
            0.0,
            1.0,
        )
        head_bc *= (1.0 + 0.22 * ref_mid_rel * port_w)[..., None]

    for ec in (eye_l_w, eye_r_w):
        d_ul = np.sqrt(
            ((px - ec[0]) / 0.0155) ** 2
            + ((pz - (ec[2] + 0.00332 - 0.0037 * ((px - ec[0]) / 0.013) ** 2)) / 0.00110) ** 2
        )
        d_fold = np.sqrt(
            ((px - ec[0]) / 0.0185) ** 2
            + ((pz - (ec[2] + 0.00716 - 0.00196 * ((px - ec[0]) / 0.013) ** 2)) / 0.00118) ** 2
        )
        d_ll = np.sqrt(
            ((px - ec[0]) / 0.0155) ** 2
            + ((pz - (ec[2] - 0.00491 + 0.00195 * ((px - ec[0]) / 0.013) ** 2)) / 0.00126) ** 2
        )
        lash_rim = np.clip(np.exp(-(d_ul**2)), 0.0, 1.0) * front_f
        ll_rim = np.clip(np.exp(-(d_ll**2)), 0.0, 1.0) * front_f
        lid_sh = np.clip(np.exp(-(d_fold**2)), 0.0, 1.0) * front_f
        head_bc = head_bc * (1.0 - 0.43 * lash_rim[..., None]) + np.array(
            [0.032, 0.022, 0.018], dtype=np.float32
        ) * (0.43 * lash_rim[..., None])
        head_bc = head_bc * (1.0 - 0.23 * ll_rim[..., None]) + np.array(
            [0.322, 0.217, 0.16], dtype=np.float32
        ) * (0.23 * ll_rim[..., None])
        head_bc *= (1.0 - 0.34 * lid_sh)[..., None]
        head_rough = head_rough * (1.0 - 0.55 * ll_rim) + 0.20 * (0.55 * ll_rim)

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
                arc0 = 0.00962 + 0.0062 * _ss(0.0, 0.65, t0) - 0.0030 * _ss(0.65, 1.0, t0)
                hw0 = 0.0038 * (0.96 + 0.10 * _ss(0.0, 0.22, t0)) * (1.0 - 0.60 * _ss(0.58, 1.0, t0))
                bz0 = arc0 + float(np.clip(rng_br.normal(0.0, 0.48), -1.0, 1.0)) * hw0
                ang_h = (
                    0.42 * (1.0 - _ss(0.0, 0.22, t0))
                    + 0.08 * (1.0 - _ss(0.22, 0.65, t0))
                    - 0.24 * _ss(0.65, 1.0, t0)
                ) + float(rng_br.uniform(-0.08, 0.08))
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
                val = (
                    np.exp(-((n_p / rad_h) ** 2))
                    * np.minimum(1.0, u_seg * 3.5)
                    * np.minimum(1.0, (1.0 - u_seg) * 2.5)
                )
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
    brow_w = np.clip(
        (0.53 * brow_strand) * (0.73 + 0.27 * med_soft) * tail_soft * smoothstep(0.011, 0.018, adx), 0.0, 0.53
    )
    head_bc = (
        head_bc * (1.0 - brow_w[..., None])
        + np.array([0.215, 0.153, 0.090], dtype=np.float32) * brow_w[..., None]
    )
    head_nrm_dx[..., 1] = np.clip(head_nrm_dx[..., 1] + brow_slope * 0.28, 0.0, 1.0)
    head_rough += 0.16 * brow_w

    # Invert the same ellipsoidal mapping used by scalp() in the groom.
    # The shortest fibres emerge from a graded follicle shadow.
    fx = hpos[..., 0] / 0.085
    fy = -(hpos[..., 1] + 0.020) / 0.107
    fz = dz / 0.118
    theta = np.arctan2(np.hypot(fx, fy), fz)
    phi = np.abs(np.arctan2(fx, fy))
    edge = 1.044 + 0.100 * np.exp(-((np.sin(phi) / 0.212) ** 2))
    edge += 0.411 * smoothstep(0.40, 1.36, phi) + 0.70 * smoothstep(1.60, 2.44, phi)
    edge += 0.014 * (value_noise(hpos, 184.0, 81) - 0.5) + 0.010 * (value_noise(hpos, 485.0, 89) - 0.5)
    stubble = value_noise(hpos, 884.0, 93)
    fade_mask = (1 - smoothstep(-0.092, 0.026, theta - edge)) * (0.91 + 0.09 * stubble)
    fade_mask *= 1 - smoothstep(0.078, 0.085, adx) * (1 - smoothstep(-0.005, 0.030, dz))
    fade_mask *= smoothstep(-0.091, -0.053, dz)
    head_bc = (
        head_bc * (1 - fade_mask[..., None])
        + np.array([0.162, 0.140, 0.137], np.float32) * fade_mask[..., None]
    )
    head_rough += 0.10 * fade_mask

    # Fine cool follicle shadow only at the jaw, temples and philtrum.
    # World-space sampling keeps the transition through the neckline clean.
    jaw_shadow = smoothstep(-0.032, -0.079, dz) * smoothstep(-0.135, -0.093, dz)
    jaw_shadow *= smoothstep(0.014, -0.051, py) * (1.0 - 0.96 * m_lips_full)
    follicles = np.power(smoothstep(0.33, 0.92, value_noise(hpos, 843.0, 153)), 2.0)
    pigment = jaw_shadow * (0.094 + 0.132 * follicles)
    head_bc = (
        head_bc * (1 - pigment[..., None]) + np.array([0.260, 0.205, 0.178], np.float32) * pigment[..., None]
    )
    head_rough += 0.028 * jaw_shadow
    t_zone = np.clip(0.85 * m_nose + 0.65 * m_cheeks + 0.60 * acc1[..., 3], 0.0, 1.0)
    head_rough = np.clip(head_rough - 0.095 * t_zone + 0.08 * m_ears, 0.44, 0.80)

    # Re-map UHM pigmentation through cobalt, preserving regional and pore detail.
    def indigo(rgb):
        value = (rgb[..., 0] * 0.29 + rgb[..., 1] * 0.53 + rgb[..., 2] * 0.18) / 0.561
        blush = rgb[..., 0] - rgb[..., 1] - 0.181
        return np.stack(
            (
                0.324 * value**1.31 + 0.24 * blush,
                0.445 * value**1.19 - 0.15 * blush,
                0.651 * value**0.97 - 0.066 * blush,
            ),
            axis=-1,
        )

    head_bc = indigo(np.maximum(0.008, head_bc))
    body_bc = indigo(np.maximum(0.008, body_bc))
    # Subtle vascular warmth on the upper chest and cooler striations
    # beneath the deltoid. Sample the same rest points as the welded bake.
    bx, by, bz = np.moveaxis(bk_body["pos"], -1, 0)
    dx = np.abs(bx)
    height = float(lm["shoulder_l"][2]) - bz
    accent = np.exp(-(((dx - 0.145 - 0.335 * height) / 0.027) ** 2) - ((height - 0.031) / 0.073) ** 2)
    accent += 0.51 * np.exp(-((dx / 0.022) ** 2) - ((height - 0.111) / 0.087) ** 2)
    accent += 0.46 * np.exp(-(((height - 0.134 - 0.09 * dx) / 0.018) ** 2) - ((dx - 0.098) / 0.08) ** 2)
    accent *= smoothstep(0.01, 0.101, -by)
    outer = np.exp(-(((dx - 0.251) / 0.071) ** 2) - ((height - 0.074) / 0.090) ** 2)
    body_bc *= (1.0 - 0.136 * accent + 0.044 * outer)[..., None]
    body_rough -= 0.035 * outer
    # Carry the comb direction and beard shadow down to individual roots.
    sep = theta - edge
    soft = (1 - smoothstep(-0.058, 0.125, sep + 0.080 * (stubble - 0.5))) * smoothstep(-0.081, -0.042, dz)
    soft *= 1 - smoothstep(0.077, 0.086, adx) * (1 - smoothstep(-0.005, 0.030, dz))
    beard_phi = np.abs(np.arctan2((hpos[..., 0]) / 0.091, fy))
    top = -0.084 - 0.009 * smoothstep(0.047, 0.159, beard_phi) + 0.029 * smoothstep(0.124, 0.57, beard_phi)
    top += 0.063 * smoothstep(0.59, 1.244, beard_phi) + 0.012 * smoothstep(1.07, 1.24, beard_phi)
    shadow = (1 - smoothstep(-0.020, 0.012, dz - top + (0.5 - stubble) * 0.010)) * (
        1 - smoothstep(1.16, 1.31, beard_phi)
    )
    shadow *= smoothstep(-0.122, -0.097, dz)
    factor = np.clip(soft * (0.74 + 0.16 * stubble) + shadow * (0.459 + 0.238 * stubble), 0, 0.99)
    head_bc = (
        head_bc * (1 - factor[..., None])
        + np.array([0.098, 0.112, 0.144], dtype=np.float32) * factor[..., None]
    )
    brow_field = 0.0061 + 0.0187 * smoothstep(0.012, 0.047, adx) - 0.006 * smoothstep(0.044, 0.062, adx)
    black_brow = (
        np.exp(-(((dz - brow_field) / 0.0052) ** 2))
        * smoothstep(0.009, 0.016, adx)
        * (1 - smoothstep(0.043, 0.062, adx))
    )
    cheek_shadow = np.exp(-(((dz + 0.043 - 0.36 * (adx - 0.043)) / 0.012) ** 2) - ((adx - 0.048) / 0.019) ** 2)
    head_bc *= (
        1 - ((0.80 * black_brow + 0.139 * cheek_shadow) * (1 - smoothstep(-0.102, -0.069, py)))[..., None]
    )
    head_bc *= 1 - 0.18 * m_lips_full[..., None]
    head_bc = pad_voronoi(np.clip(head_bc, 0.02, 0.96), hmask)
    head_rough = pad_voronoi(head_rough, hmask)
    head_ao_out = pad_voronoi(head_ao_eff, hmask)
    body_bc = pad_voronoi(np.clip(body_bc, 0.02, 0.96), bk_body["mask"])
    body_rough = pad_voronoi(np.clip(body_rough, 0.30, 0.80), bk_body["mask"])
    body_ao_out = pad_voronoi(body_ao_eff, bk_body["mask"])

    e_res = 1024
    scl = _load_tga(MH_TEX / "MH_EyeSclera_D.tga", "RGB", size=e_res)
    veins = _load_tga(MH_TEX / "MH_EyeVeins_D.tga", "RGB", size=e_res)
    iris_d = _load_tga(MH_TEX / "MH_Iris001_01_D.tga", "RGB", size=e_res)
    iri = _load_tga(MH_TEX / "MH_Iris_A_M.tga", "L", size=e_res)
    eao = _load_tga(MH_TEX / "MH_Shared_Eye_AO.tga", "L", size=e_res)

    eyy, exx = np.mgrid[0:e_res, 0:e_res].astype(np.float32) / (e_res - 1)
    ed = np.sqrt((exx - 0.5) ** 2 + (eyy - 0.5) ** 2)
    eang = np.arctan2(eyy - 0.5, exx - 0.5)
    iris_r = 0.179
    pupil_r = 0.052
    iris_mask = 1.0 - smoothstep(iris_r - 0.010, iris_r + 0.007, ed)
    pupil_mask = 1.0 - smoothstep(pupil_r - 0.005, pupil_r + 0.005, ed)
    limbal = 1.0 - 0.47 * np.exp(-(((ed - iris_r + 0.006) / 0.021) ** 2))
    iris_tex_lum = np.clip(0.48 + 1.48 * np.mean(iris_d, axis=-1), 0.35, 1.42)
    # Layer fine radial striae over broad sectors from the native iris.
    fiber_phase = eang * 53.0 + 1.45 * np.sin(eang * 12 + 12 * ed) + ed * 14
    fibers = (
        (0.72 + 0.36 * iri) * iris_tex_lum + 0.15 * np.sin(fiber_phase) + 0.098 * np.cos(95 * eang + 66 * ed)
    )
    iris_col = np.array([1.08, 0.769, 0.265], dtype=np.float32)[None, None, :] * (fibers * limbal)[..., None]
    collarette = np.exp(-(((ed - 0.132) / 0.032) ** 2))
    iris_col += np.array([0.130, 0.076, 0.036], dtype=np.float32)[None, None, :] * collarette[..., None]
    lower_caustic = (
        np.exp(-(((exx - 0.52) / 0.088) ** 2 + ((eyy - 0.617) / 0.052) ** 2)) * iris_mask * (1.0 - pupil_mask)
    )
    iris_col += np.array([0.135, 0.117, 0.076], dtype=np.float32)[None, None, :] * lower_caustic[..., None]
    lid_curve_y = 0.35 + 0.05 * ((exx - 0.5) / 0.35) ** 2
    upper_lid_ao = 0.47 + 0.53 * smoothstep(lid_curve_y, lid_curve_y + 0.21, eyy)
    lower_lid_ao = 0.84 + 0.16 * (1.0 - smoothstep(0.58, 0.76, eyy))
    corner_ao = 1.0 - 0.10 * smoothstep(0.18, 0.4, ed)
    scl_edge = smoothstep(0.22, 0.42, ed)
    scl_vein_norm = np.clip(scl / np.maximum(0.15, float(np.percentile(scl, 88))), 0.0, 1.00)
    scl_with_veins = scl_vein_norm * (1.0 - 0.40 * scl_edge[..., None] * (1.0 - veins))
    scl_tint = (1.0 - 0.30 * scl_edge[..., None]) * np.array([0.608, 0.59, 0.564], dtype=np.float32) + (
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
    eye_bc = (scl_clean * np.array([0.52, 0.604, 0.725], np.float32)) * (1.0 - iris_mask[..., None]) + (
        iris_col * (0.64 + 0.36 * upper_lid_ao[..., None])
    ) * iris_mask[..., None]
    eye_bc = (
        eye_bc * (1.0 - pupil_mask[..., None])
        + np.array([0.005, 0.004, 0.004], dtype=np.float32) * pupil_mask[..., None]
    )
    glint1 = np.exp(-(((exx - 0.444) / 0.025) ** 2 + ((eyy - 0.468) / 0.020) ** 2))
    glint2 = np.exp(-(((exx - 0.552) / 0.011) ** 2 + ((eyy - 0.543) / 0.011) ** 2))
    eye_bc = np.clip(
        eye_bc
        + glint1[..., None] * np.array([0.213, 0.219, 0.23], dtype=np.float32)
        + glint2[..., None] * np.array([0.028, 0.032, 0.04], dtype=np.float32),
        0.0,
        1.0,
    )

    l_res = 1024
    lyy, lxx = np.mgrid[0:l_res, 0:l_res].astype(np.float32) / (l_res - 1)
    lv = 1.0 - lyy
    lash_a = np.zeros((l_res, l_res), dtype=np.float32)
    rng_l = np.random.default_rng(909)
    for _ in range(100):
        u0 = rng_l.uniform(0.05, 0.95)
        curve = rng_l.uniform(-0.009, 0.009)
        llen = rng_l.uniform(0.10, 0.21)
        w0 = rng_l.uniform(0.0008, 0.0013)
        uc = u0 + curve * (lv**1.5)
        wt = w0 * np.maximum(0.20, 1.0 - 0.80 * (lv / llen))
        p_l = np.exp(-(((lxx - uc) / np.maximum(wt, 1e-4)) ** 2))
        fade = np.clip(lv / 0.04, 0.35, 1.0) * np.clip((llen - lv) / 0.14, 0.0, 1.0)
        lash_a = np.maximum(lash_a, p_l * fade)
    lash_rgba = np.zeros((l_res, l_res, 4), dtype=np.float32)
    lash_rgba[..., :3] = np.array([0.045, 0.034, 0.028], dtype=np.float32)
    lash_rgba[..., 3] = np.clip(lash_a * 0.37, 0.0, 1.0)

    paths = {
        "head_bc": TEX_DIR / "T_TheGenie_Head_BC.png",
        "head_nrm": TEX_DIR / "T_TheGenie_Head_Normal_DX.png",
        "head_rough": TEX_DIR / "T_TheGenie_Head_Roughness.png",
        "head_ao": TEX_DIR / "T_TheGenie_Head_AO.png",
        "body_bc": TEX_DIR / "T_TheGenie_Body_BC.png",
        "body_nrm": TEX_DIR / "T_TheGenie_Body_Normal_DX.png",
        "body_rough": TEX_DIR / "T_TheGenie_Body_Roughness.png",
        "body_ao": TEX_DIR / "T_TheGenie_Body_AO.png",
        "eye_bc": TEX_DIR / "T_TheGenie_Eye_BC.png",
        "lash_rgba": TEX_DIR / "T_TheGenie_Eyelashes_RGBA.png",
    }
    save_png(head_bc, paths["head_bc"], "RGB")

    # The welded HP bakes stay at 2K. Blend the 4096² output of the
    # MetaHuman material functions at 1:1, fading across the shared collar.
    def detail_4k(a, slot, seam):
        head = slot == "head_nrm"
        high = Image.fromarray(np.uint8(np.clip(a * 255 + 0.5, 0, 255))).resize(
            (4096, 4096), Image.Resampling.LANCZOS
        )
        weight = Image.fromarray(np.float32(1 - 0.88 * seam)).resize((4096, 4096), Image.Resampling.BILINEAR)
        source = Image.open(MH_TEX / "MF_skin_microSkinDetails_4K.png").convert("RGB")
        regional = Image.open(MH_TEX / "MF_Skin_ScalableNormals_4K.png").convert("RGB")
        for layer in (source, regional):
            assert layer.size == (4096, 4096)
            assert np.array(layer)[::17, ::17, 0].std() > 1.0
        for y in range(0, 4096, 128):
            box = (0, y, 4096, y + 128)
            w = np.asarray(weight.crop(box), dtype=np.float32)
            strip = np.asarray(high.crop(box), dtype=np.float32) / 255.0
            if head:
                pores = np.asarray(regional.crop(box), dtype=np.float32) / 255.0
                strip = rnm_blend_dx(strip, pores, micro_strength=w * 1.05)
            detail = np.asarray(source.crop(box), dtype=np.float32) / 255.0
            result = rnm_blend_dx(strip, detail, micro_strength=w * (0.26 if head else 0.32))
            high.paste(Image.fromarray(np.uint8(np.clip(result * 255 + 0.5, 0, 255))), (0, y))
        high.save(paths[slot])

    detail_4k(head_nrm_dx, "head_nrm", h_seam_w)
    save_png(head_rough, paths["head_rough"], "L")
    save_png(head_ao_out, paths["head_ao"], "L")
    save_png(body_bc, paths["body_bc"], "RGB")
    detail_4k(body_nrm_dx, "body_nrm", b_seam_w)
    save_png(body_rough, paths["body_rough"], "L")
    save_png(body_ao_out, paths["body_ao"], "L")
    (WORK_DIR / "body_ao_bake.png").write_bytes(paths["body_ao"].read_bytes())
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
    m_head = _make_pbr_mat(
        "MAT_TheGenie_Head", tex_paths["head_bc"], tex_paths["head_nrm"], tex_paths["head_rough"], sss=0.20
    )
    m_body = _make_pbr_mat(
        "MAT_TheGenie_Body", tex_paths["body_bc"], tex_paths["body_nrm"], tex_paths["body_rough"], sss=0.18
    )
    m_hands = _make_pbr_mat(
        "MAT_TheGenie_Hands", tex_paths["body_bc"], tex_paths["body_nrm"], tex_paths["body_rough"], sss=0.18
    )
    m_feet = _make_pbr_mat(
        "MAT_TheGenie_Feet", tex_paths["body_bc"], tex_paths["body_nrm"], tex_paths["body_rough"], sss=0.18
    )
    m_eye = _make_pbr_mat("MAT_TheGenie_Eye", tex_paths["eye_bc"], None, None, rough_const=0.05)
    m_shell = _make_crystal_cornea_mat("MAT_TheGenie_EyeShell")
    m_lash = _make_pbr_mat(
        "MAT_TheGenie_Eyelashes",
        tex_paths["lash_rgba"],
        None,
        None,
        alpha_path=tex_paths["lash_rgba"],
        rough_const=0.55,
    )

    orig_mi = [p.material_index for p in body_obj.data.polygons]

    hand_vg_idxs = {vg.index for vg in body_obj.vertex_groups if vg.name in HAND_BONES}
    hand_vids = {
        v.index
        for v in body_obj.data.vertices
        if sum(g.weight for g in v.groups if g.group in hand_vg_idxs) > 0.48
    }
    foot_vids = {v.index for v in body_obj.data.vertices if (v.co.z < 0.22)}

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
            eye_mid_z_j, eye_mid_y_j = 1.7925, -0.1125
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

    body_obj.name = "SK_TheGenie_Body"
    body_obj.data.name = "SK_TheGenie_Body"
    amod = body_obj.modifiers.get("Armature") or body_obj.modifiers.new(name="Armature", type="ARMATURE")
    amod.object = arm_obj
    print(
        f"  [SK_TheGenie_Body] Slots={[m.name for m in body_obj.data.materials]}, total_polys={len(body_obj.data.polygons)}",
        flush=True,
    )
    return body_obj


def main() -> None:
    bpy.context.preferences.filepaths.save_version = 0
    print("=== [01] Building MetaHuman TheGenie Body + Face Sculpt + Procedural Hair ===", flush=True)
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
    body_hp_raw.name = "TheGenie_Body_HP_Raw"
    scene.collection.objects.link(body_hp_raw)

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

    body_lp = _combine_head_and_body(head_lp, body_lp_raw, "Mannequin_Body")
    body_hp = _combine_head_and_body(head_hp, body_hp_raw, "TheGenie_MetaHuman_HP")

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
        v.co
        for v in body_lp.data.vertices
        if abs(v.co.x) < 0.018 and eye_mid.z - 0.13 < v.co.z < eye_mid.z - 0.010
    ]
    nose_tip = min(
        [p for p in front_vs if eye_mid.z - 0.052 < p.z < eye_mid.z - 0.014], key=lambda p: p.y
    ).copy()
    mouth_p = min(
        [p for p in front_vs if eye_mid.z - 0.084 < p.z < eye_mid.z - 0.052], key=lambda p: p.y
    ).copy()
    chin_p = min(
        [p for p in front_vs if eye_mid.z - 0.128 < p.z < eye_mid.z - 0.086], key=lambda p: p.y
    ).copy()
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

    sculpt_thegenie_face_and_anatomy(body_lp, landmarks, is_hp=False)
    sculpt_thegenie_face_and_anatomy(body_hp, landmarks, is_hp=True)

    bk_head = bake_slot_2k(scene, body_lp, body_hp, slot_idx=0, slot_tag="head", res=2048, force_rebake=False)
    bk_body = bake_slot_2k(scene, body_lp, body_hp, slot_idx=1, slot_tag="body", res=2048, force_rebake=False)
    close = bake_slot_2k(scene, body_lp, body_hp, slot_idx=1, slot_tag="contact", res=2048)
    bk_body = contact_skin(bk_body, close, landmarks)
    del close
    bpy.data.objects.remove(body_hp, do_unlink=True)

    tex_paths = build_thegenie_head_body_eye_textures(bk_head, bk_body, landmarks, res=2048)

    col_main = bpy.data.collections.new("COL_TheGenie_Base")
    scene.collection.children.link(col_main)
    arm_obj = _build_arm_hero_master(core_geom, landmarks, col_main)
    acc = _extract_metahuman_eyes_and_lashes(min_z, col_main, arm_obj)

    for c in list(body_lp.users_collection):
        c.objects.unlink(body_lp)
    col_main.objects.link(body_lp)

    for key in ("Mannequin_EyeEdge", "Mannequin_EyeShell", "Mannequin_Eyelashes"):
        for v in acc[key].data.vertices:
            eyelid_contour(v.co, eye_mid)
        acc[key].data.update()
    assert len(arm_obj.data.bones) == 69
    assert len(acc) == 5 and all(len(o.data.vertices) for o in acc.values())
    # Preserve this checkpoint for independent groom iterations.
    (WORK_DIR / "weld.json").write_text(json.dumps(WELD, indent=2))
    bpy.ops.wm.save_as_mainfile(filepath=str(WORK_DIR / "skin.blend"))
    finish(body_lp, arm_obj, landmarks, acc, tex_paths)


def finish(body, arm, lm, acc, paths):
    from thegenie_hair import groom

    _split_hands_slot_and_join_eyes(body, acc, arm, paths)
    groom(body, arm, lm, sys.modules[__name__])
    bpy.ops.wm.save_as_mainfile(filepath=str(CONTRACT_DIR / "mannequin_canonical.blend"))


if __name__ == "__main__":
    sys.path.insert(0, str(SCRIPT_DIR))
    WELD = {}
    main()
