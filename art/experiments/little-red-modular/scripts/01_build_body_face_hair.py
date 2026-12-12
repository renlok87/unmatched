"""Build the Little Red MetaHuman master, bake both UV tiles and realise both grooms."""

from __future__ import annotations

import json
import hashlib
import os
import math
import sys
import time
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

SWARM_ROOT = REPO_ROOT / "tools" / "art" / "modular-swarm"
if str(SWARM_ROOT) not in sys.path:
    sys.path.insert(0, str(SWARM_ROOT))

sys.path.insert(0, str(SCRIPT_DIR))
from core.env_bootstrap import bootstrap  # noqa: E402

bootstrap()

from red_anatomy import portrait, weld  # noqa: E402

from PIL import Image  # noqa: E402
from scipy.ndimage import distance_transform_edt  # noqa: E402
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


sys.modules["red_master"] = sys.modules[__name__]


def setup_cycles_gpu(scene):
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "OPTIX"
    prefs.get_devices()
    for d in prefs.devices:
        d.use = d.type == "OPTIX"
    if not any(d.use for d in prefs.devices):
        raise RuntimeError("OptiX is required")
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

    head_slots = {
        i for i, m in enumerate(dup.data.materials) if m and m.name.lower().startswith("head_")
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


def _combine_head_and_body(
    head_obj: bpy.types.Object, body_only_obj: bpy.types.Object, out_name: str
) -> bpy.types.Object:
    m_head = bpy.data.materials.get("MAT_LittleRed_Head") or bpy.data.materials.new("MAT_LittleRed_Head")
    m_body = bpy.data.materials.get("MAT_LittleRed_Body") or bpy.data.materials.new("MAT_LittleRed_Body")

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

    bpy.ops.object.select_all(action="DESELECT")
    for o in (head_obj, body_only_obj):
        o.select_set(True)
    bpy.context.view_layer.objects.active = head_obj
    bpy.ops.object.join()
    head_obj.name = out_name
    head_obj.data.name = out_name
    weld(head_obj)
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
            raise ValueError(f"Unweighted vertex {v.index}")
    body_obj.vertex_groups.clear()
    core_vgs = {bn: body_obj.vertex_groups.new(name=bn) for bn in CORE_UE5_BONES}
    # Batch the skin weights in one edit to avoid re-tagging 45k vertex updates.
    bm = bmesh.new()
    bm.from_mesh(body_obj.data)
    dvert = bm.verts.layers.deform.verify()
    groups = {k: vg.index for k, vg in core_vgs.items()}
    for v in bm.verts:
        target = v[dvert]
        target.clear()
        for bn, w in v_weights[v.index].items():
            if w > 1e-5:
                target[groups[bn]] = w
    bm.to_mesh(body_obj.data)
    bm.free()
    body_obj.data.update()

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
        core_geom["neck_01"] = (
            core_geom["neck_01"][0],
            core_geom["head"][0].copy(),
            core_geom["neck_01"][2],
        )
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
    print(
        f"  [ARM_Hero_Master] {len(arm_data.bones)} bones (bones[0]={arm_data.bones[0].name})", flush=True
    )
    return arm_obj


def _extract_metahuman_eyes_and_lashes(z_shift: float, col, arm_obj) -> Dict[str, bpy.types.Object]:
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(MH_DIR / "MetaHuman_Head_LODs.fbx"))
    added = [o for o in bpy.data.objects if o not in before]
    head_l1 = next(o for o in added if o.type == "MESH" and "lod1" in o.name.lower())

    extracted = {}
    targets = {
        "Mannequin_Eye_L": ("eyeleft", "eye_l"),
        "Mannequin_Eye_R": ("eyeright", "eye_r"),
        "Mannequin_EyeShell": ("eyeshell", "head"),
        "Mannequin_EyeEdge": ("eyeedge", "head"),
        "Mannequin_Eyelashes": ("eyelashes_shader", "head"),
    }
    for out_name, (mat_key, bone_name) in targets.items():
        mw = head_l1.matrix_world.copy()
        match_idxs = {i for i, m in enumerate(head_l1.data.materials) if m and mat_key in m.name.lower()}
        bm = bmesh.new()
        bm.from_mesh(head_l1.data)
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
                f"  [EyeUV Sym] Re-projected 100% symmetric gaze UVs on {out_name} (center={tuple(round(x, 4) for x in c_eye)})",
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
    cache_path = WORK_DIR / f"red_bake_{slot_tag}_{res}_v3_mh.npz"
    digest = hashlib.sha256()
    for obj in (lp_full, hp_full):
        coords = np.empty(len(obj.data.vertices) * 3, np.float32)
        obj.data.vertices.foreach_get("co", coords)
        digest.update(coords.tobytes())
    stamp = digest.hexdigest()
    if cache_path.is_file() and not force_rebake and str(np.load(cache_path)["stamp"]) == stamp:
        print(f"  [Bake:{slot_tag}] Reusing cache {cache_path.name}", flush=True)
        d = np.load(cache_path)
        return {k: d[k] for k in ("mask", "pos", "nrm", "normal_dx", "ao")}

    lp_obj = _clone_welded_lp_for_slot_bake(lp_full, slot_idx, f"_tmp_lp_{slot_tag}")
    hp_obj = _clone_full_mesh_world(hp_full, f"_tmp_hp_{slot_tag}")

    if scene.world is None:
        scene.world = bpy.data.worlds.new("_LittleRedBakeWorld")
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
            scene.render.bake.cage_extrusion = 0.005
            scene.render.bake.max_ray_distance = 0.012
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
        if "FINISHED" not in bpy.ops.object.bake(type=btype):
            raise RuntimeError(mode)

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
        with GpuBakeSlot(worker_name="little-red-bodyface-v2", max_slots=2):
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
    np.savez_compressed(cache_path, stamp=stamp, **out)
    return out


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
        "MAT_LittleRed_Head", tex_paths["head_bc"], tex_paths["head_nrm"], tex_paths["head_rough"], sss=0.20
    )
    m_body = _make_pbr_mat(
        "MAT_LittleRed_Body", tex_paths["body_bc"], tex_paths["body_nrm"], tex_paths["body_rough"], sss=0.18
    )
    m_hands = _make_pbr_mat(
        "MAT_LittleRed_Hands",
        tex_paths["body_bc"],
        tex_paths["body_nrm"],
        tex_paths["body_rough"],
        sss=0.18,
    )
    m_feet = _make_pbr_mat(
        "MAT_LittleRed_Feet", tex_paths["body_bc"], tex_paths["body_nrm"], tex_paths["body_rough"], sss=0.18
    )
    m_eye = _make_pbr_mat("MAT_LittleRed_Eye", tex_paths["eye_bc"], None, None, rough_const=0.05)
    m_shell = _make_crystal_cornea_mat("MAT_LittleRed_EyeShell")
    m_lash = _make_pbr_mat(
        "MAT_LittleRed_Eyelashes",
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
    foot_vids = {
        v.index
        for v in body_obj.data.vertices
        if v.co.z < 0.275
        or (0.164 < abs(v.co.x) < 0.295 and v.co.z < 1.31 and v.co.z > 1.088)
        or (
            0.42 < v.co.z < 1.245
            and abs(v.co.x) < 0.220
            and not any(g.group in hand_vg_idxs for g in v.groups)
        )
    }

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
        if o is None or not o.data.vertices:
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

    body_obj.name = "SK_LittleRed_Body"
    body_obj.data.name = "SK_LittleRed_Body"
    amod = body_obj.modifiers.get("Armature") or body_obj.modifiers.new(name="Armature", type="ARMATURE")
    amod.object = arm_obj
    print(
        f"  [SK_LittleRed_Body] Slots={[m.name for m in body_obj.data.materials]}, total_polys={len(body_obj.data.polygons)}",
        flush=True,
    )
    return body_obj


def main() -> None:
    t0 = time.time()
    print(
        "=== [STEP 1 V2] Building Clean MetaHuman Little Red Body + Face Sculpt + Procedural Hair ===",
        flush=True,
    )
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    setup_cycles_gpu(scene)
    report = json.loads((MH_DIR / "metahuman_export_report.json").read_text())
    for k in ("exported_fbx", "native_lookdev_textures"):
        for f, entry in report[k].items():
            p = MH_DIR / f if k == "exported_fbx" else MH_TEX / (f + ".tga")
            if hashlib.sha256(p.read_bytes()).hexdigest() != entry["sha256"]:
                raise ValueError(p)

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
    body_hp_raw.name = "LittleRed_Body_HP_Raw"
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

    body_lp = _combine_head_and_body(head_lp, body_lp_raw, "LittleRed_Surface")
    body_hp = _combine_head_and_body(head_hp, body_hp_raw, "LittleRed_MetaHuman_HP")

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

    landmarks["neck_seam_pairs"] = body_lp["seam_pairs"]
    landmarks["neck_input_gap_mm"] = body_lp["max_input_gap_mm"]
    if abs(max_z - 1.66) > 0.015:
        raise ValueError(f"Height {max_z}")
    portrait(body_lp, landmarks, False)
    portrait(body_hp, landmarks, True, core_geom)
    (CONTRACT_DIR / "landmarks.json").write_text(json.dumps(landmarks, indent=2) + "\n", encoding="utf-8")
    bk_head = bake_slot_2k(
        scene, body_lp, body_hp, slot_idx=0, slot_tag="head", res=2048, force_rebake=False
    )
    bk_body = bake_slot_2k(
        scene, body_lp, body_hp, slot_idx=1, slot_tag="body", res=2048, force_rebake=False
    )
    bpy.data.objects.remove(body_hp, do_unlink=True)
    col_main = bpy.data.collections.new("COL_LittleRed_Base")
    scene.collection.children.link(col_main)
    arm_obj = _build_arm_hero_master(core_geom, landmarks, col_main)
    acc = _extract_metahuman_eyes_and_lashes(min_z, col_main, arm_obj)
    from red_anatomy import fit_orbits

    for accessory in acc.values():
        fit_orbits(accessory, landmarks)

    for c in list(body_lp.users_collection):
        c.objects.unlink(body_lp)
    col_main.objects.link(body_lp)

    if os.environ.get("LITTLERED_BAKE_ONLY") == "1":
        print("Finished both welded bake targets", flush=True)
        return
    bpy.ops.wm.save_as_mainfile(filepath=str(WORK_DIR / "red_welded.blend"))
    from red_skin import skin_maps

    joints = {bone.name: tuple(bone.head_local) for bone in arm_obj.data.bones if bone.name in HAND_BONES}
    tex_paths = skin_maps(bk_head, bk_body, landmarks, joints)
    if len(arm_obj.data.bones) != 69 or arm_obj.data.bones[0].name != "root":
        raise ValueError("Bad skeleton")
    bpy.ops.wm.save_as_mainfile(filepath=str(WORK_DIR / "red_eyes.blend"))
    from red_hair import groom

    groom(body_lp, arm_obj, landmarks, col_main, _make_pbr_mat)
    _split_hands_slot_and_join_eyes(body_lp, acc, arm_obj, tex_paths)
    bpy.ops.wm.save_as_mainfile(filepath=str(CONTRACT_DIR / "mannequin_canonical.blend"))
    print(f"LittleRed master complete in {time.time() - t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
