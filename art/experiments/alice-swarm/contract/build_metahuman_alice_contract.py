"""Build canonical Wave 1 Contract for Alice (ASSET-ALICE-001) from REAL UE 5.9 MetaHumanCharacter
female body (168cm, masculine/feminine=+2.0) + delicate feminine head sculpting matching
neutral_face_front.png + REAL MetaHuman 3D eyes/eyeshell/eyeEdge/eyelashes + native UE5 69-bone ARM_Hero_Master.

Run in headless Blender 5.2:
    blender --background --python-exit-code 1 --python \
        art/experiments/alice-swarm/contract/build_metahuman_alice_contract.py
"""
from __future__ import annotations

import hashlib
import json
import math
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import bmesh
import bpy
from mathutils import Matrix, Vector

CONTRACT_DIR = Path(__file__).resolve().parent
HERO_DIR = CONTRACT_DIR.parent
REPO_ROOT = HERO_DIR.parents[2]
MH_DIR = CONTRACT_DIR / "metahuman_export"
BREAKDOWN_PATH = CONTRACT_DIR / "character_breakdown.json"
BIBLE_PATH = CONTRACT_DIR / "lookdev_bible.json"

SWARM_ROOT = REPO_ROOT / "tools" / "art" / "modular-swarm"
if str(SWARM_ROOT) not in sys.path:
    sys.path.insert(0, str(SWARM_ROOT))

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


def _sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for ch in iter(lambda: f.read(65536), b""):
            h.update(ch)
    return h.hexdigest()


def _ensure_col(name: str, parent=None) -> bpy.types.Collection:
    c = bpy.data.collections.get(name)
    if c is None:
        c = bpy.data.collections.new(name)
        (parent or bpy.context.scene.collection).children.link(c)
    return c


def _apply_object_transform_to_mesh(obj: bpy.types.Object) -> None:
    mw = obj.matrix_world.copy()
    if mw != Matrix.Identity(4):
        obj.data.transform(mw)
        obj.matrix_world = Matrix.Identity(4)
        obj.data.update()


def _keep_largest_skin_island(obj: bpy.types.Object, keep_count: int = 1) -> int:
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
    del_verts = [v for comp in comps[keep_count:] for v in comp]
    n_del = len(del_verts)
    if del_verts:
        bmesh.ops.delete(bm, geom=del_verts, context="VERTS")
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    return n_del


def _extract_head_skin_only(src_head_obj: bpy.types.Object, out_name: str) -> bpy.types.Object:
    dup = src_head_obj.copy()
    dup.data = src_head_obj.data.copy()
    dup.name = out_name
    dup.data.name = out_name
    bpy.context.scene.collection.objects.link(dup)
    dup.modifiers.clear()
    dup.parent = None
    _apply_object_transform_to_mesh(dup)

    head_slots = {
        i for i, m in enumerate(dup.data.materials)
        if m and m.name.lower().startswith("head_shader")
    }
    if not head_slots:
        head_slots = {0}

    bm = bmesh.new()
    bm.from_mesh(dup.data)
    del_faces = [f for f in bm.faces if f.material_index not in head_slots]
    if del_faces:
        bmesh.ops.delete(bm, geom=del_faces, context="FACES")
    loose = [v for v in bm.verts if not v.link_faces]
    if loose:
        bmesh.ops.delete(bm, geom=loose, context="VERTS")
    for f in bm.faces:
        f.material_index = 0
        f.smooth = True
    bm.to_mesh(dup.data)
    bm.free()
    dup.data.update()
    _keep_largest_skin_island(dup, keep_count=1)
    return dup


def _combine_head_and_body_two_slots(head_obj: bpy.types.Object, body_only_obj: bpy.types.Object, out_name: str) -> bpy.types.Object:
    m_head = bpy.data.materials.get("MAT_Head_Skin") or bpy.data.materials.new("MAT_Head_Skin")
    m_body = bpy.data.materials.get("MAT_Body_Skin") or bpy.data.materials.new("MAT_Body_Skin")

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
            u = d.uv.x
            if shift_u < 0 and u >= 0.99:
                u = u - 1.0
            d.uv.x = max(0.001, min(0.999, u))
            d.uv.y = max(0.001, min(0.999, d.uv.y))
        me.materials.clear()
        me.materials.append(slot_mat)
        for p in me.polygons:
            p.material_index = 0
            p.use_smooth = True
        me.update()

    bpy.ops.object.select_all(action="DESELECT")
    head_obj.select_set(True)
    body_only_obj.select_set(True)
    bpy.context.view_layer.objects.active = head_obj
    bpy.ops.object.join()
    head_obj.name = out_name
    head_obj.data.name = out_name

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
    print(f"  [Head+Body Merge] {out_name}: MAT_Head_Skin={h_c} tris, MAT_Body_Skin={b_c} tris", flush=True)
    return head_obj


def _sculpt_feminine_alice_face(target_obj: bpy.types.Object, eye_l: Vector, eye_r: Vector, is_hp: bool = False) -> None:
    """Gentle, anatomically authentic young English woman (early 20s) facial refinement on MetaHuman Head,
    matching neutral_face_front.png: soft heart-shaped tapered jawline, smooth feminine forehead,
    delicate refined nasal bridge, subtle high cheekbones, and natural soft lips — strictly protecting
    the eye sockets so MetaHuman 3D eyes/eyeshell/eyeEdge/eyelashes remain 0.0mm exact!"""
    eye_mid = (eye_l + eye_r) * 0.5

    def _smoothstep(e0: float, e1: float, x: float) -> float:
        t = max(0.0, min(1.0, (x - e0) / max(1e-8, e1 - e0)))
        return t * t * (3.0 - 2.0 * t)

    me = target_obj.data
    if is_hp:
        bm_sub = bmesh.new()
        bm_sub.from_mesh(me)
        head_edges = {e for f in bm_sub.faces if f.material_index == 0 for e in f.edges}
        bmesh.ops.subdivide_edges(bm_sub, edges=list(head_edges), cuts=1, use_grid_fill=True, smooth=0.25)
        bmesh.ops.triangulate(bm_sub, faces=[f for f in bm_sub.faces if len(f.verts) > 4])
        bm_sub.to_mesh(me)
        bm_sub.free()
        me.update()
        print(f"  [HP Subdiv] Subdivided MetaHuman Head_LOD0 -> total {len(me.polygons)} polys", flush=True)

    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    bm.normal_update()

    face_z_lo = eye_mid.z - 0.140
    face_z_hi = eye_mid.z + 0.130

    for v in bm.verts:
        p = v.co
        if face_z_lo < p.z < face_z_hi and p.y < eye_mid.y + 0.095 and abs(p.x) < 0.095:
            dx = abs(p.x)
            dz = p.z - eye_mid.z
            dy_eye = p.y - eye_mid.y
            # Smooth odd function (0 at x=0!) — prevents ANY midline chin/nose pinch!
            smooth_sx = math.tanh(p.x / 0.016)

            front_w = 1.0 - _smoothstep(0.015, 0.065, dy_eye)
            # Strictly protect eye sockets & eyelid rims
            dl = math.hypot((p.x - eye_l.x) / 0.022, (p.z - eye_l.z) / 0.013)
            dr = math.hypot((p.x - eye_r.x) / 0.022, (p.z - eye_r.z) / 0.013)
            w_eye = _smoothstep(0.92, 1.48, min(dl, dr))

            # 1. Soften brow ridge slightly inward for smooth youthful female forehead
            brow_soft = math.exp(-((dz - 0.022) / 0.014) ** 2) * (1.0 - _smoothstep(0.042, 0.068, dx))
            p.y += 0.0020 * brow_soft * front_w * w_eye

            # 2. Gentle heart-shaped feminine jawline taper (slender lower jaw & smooth oval chin)
            jaw_taper = (
                math.exp(-((dz + 0.072) / 0.032) ** 2)
                * _smoothstep(0.018, 0.048, dx)
                * (1.0 - _smoothstep(0.072, 0.092, dx))
            )
            p.x -= smooth_sx * 0.0052 * jaw_taper * (1.0 - _smoothstep(0.025, 0.080, dy_eye))

            # Smooth slender feminine chin refinement (zero discontinuity at x=0!)
            chin_w = math.exp(-((dz + 0.098) / 0.020) ** 2) * math.exp(-(dx / 0.028) ** 2) * front_w
            p.x -= smooth_sx * 0.0024 * chin_w
            p.z += 0.0022 * chin_w

            # 3. Delicate refined nose width
            nose_w = math.exp(-((dz + 0.028) / 0.018) ** 2) * math.exp(-((dx - 0.011) / 0.010) ** 2) * front_w * w_eye
            p.x -= smooth_sx * 0.0018 * nose_w
            nose_bridge = math.exp(-((dz + 0.016) / 0.015) ** 2) * math.exp(-(dx / 0.009) ** 2) * front_w * w_eye
            p.y += 0.0010 * nose_bridge

            # 4. Soft youthful apples of cheeks (gentle malar fullness)
            cheek_w = (
                math.exp(-((dx - 0.038) / 0.017) ** 2)
                * math.exp(-((dz + 0.026) / 0.016) ** 2)
                * front_w * w_eye
            )
            p.y -= 0.0022 * cheek_w

            # 5. Subtle natural full rose lips (tiny gentle fullness on upper/lower vermilion)
            lip_w = math.exp(-((dz + 0.064) / 0.010) ** 2) * math.exp(-(dx / 0.020) ** 2) * front_w
            p.y -= 0.0014 * lip_w

    bm.normal_update()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = True
    bm.to_mesh(me)
    bm.free()
    me.update()


def _collapse_weights_to_core_ue5(body_obj: bpy.types.Object, src_arm: bpy.types.Object) -> Dict[str, Tuple[Vector, Vector, Optional[str]]]:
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


def _build_arm_hero_master(core_geom, landmarks, col_arm):
    arm_data = bpy.data.armatures.new("ARM_Hero_Master")
    arm_obj = bpy.data.objects.new("ARM_Hero_Master", arm_data)
    col_arm.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    arm_obj.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_data.edit_bones

    root_b = eb.new("root")
    root_b.head = Vector((0.0, 0.0, 0.0))
    root_b.tail = Vector((0.0, 0.0, 0.14))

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

    _add_extra("eye_l", eye_l, eye_l + Vector((0.0, -0.032, 0.0)), "head")
    _add_extra("eye_r", eye_r, eye_r + Vector((0.0, -0.032, 0.0)), "head")
    _add_extra("jaw", jaw_p, chin_p, "head")

    sh_z = (sh_l.z + sh_r.z) * 0.5
    sh_half_x = abs(sh_l.x) * 0.88
    cape_y = max(sh_l.y, sh_r.y) + 0.11
    for tag, sx in (("l", 1.0), ("c", 0.0), ("r", -1.0)):
        cx = sx * sh_half_x
        p0 = Vector((cx, cape_y, sh_z + 0.02))
        p1 = Vector((cx * 1.12, cape_y + 0.04, sh_z - 0.12))
        p2 = Vector((cx * 1.22, cape_y + 0.06, sh_z - 0.24))
        p3 = Vector((cx * 1.30, cape_y + 0.07, sh_z - 0.34))
        _add_extra(f"cape_{tag}_01", p0, p1, "spine_03", False)
        _add_extra(f"cape_{tag}_02", p1, p2, f"cape_{tag}_01", True)
        _add_extra(f"cape_{tag}_03", p2, p3, f"cape_{tag}_02", True)

    for tag, sy in (("f", -0.15), ("b", 0.15)):
        s0 = Vector((0.0, pelvis_p.y + sy, pelvis_p.z - 0.02))
        s1 = Vector((0.0, pelvis_p.y + sy * 1.22, pelvis_p.z - 0.24))
        s2 = Vector((0.0, pelvis_p.y + sy * 1.40, pelvis_p.z - 0.46))
        _add_extra(f"skirt_{tag}_01", s0, s1, "pelvis", False)
        _add_extra(f"skirt_{tag}_02", s1, s2, f"skirt_{tag}_01", True)

    bpy.ops.object.mode_set(mode="OBJECT")
    print(f"  [ARM_Hero_Master] Built {len(arm_data.bones)} bones (bones[0]={arm_data.bones[0].name})", flush=True)
    return arm_obj


def _extract_metahuman_head_accessories(col_body, arm_obj):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(MH_DIR / "MetaHuman_Head_LODs.fbx"))
    added = [o for o in bpy.data.objects if o not in before]
    head_l2 = next((o for o in added if o.type == "MESH" and "lod2" in o.name.lower()), None)
    assert head_l2 is not None, f"Missing Head_LOD2 in {[o.name for o in added]}"

    extracted = {}
    targets = {
        "Mannequin_Eye_L": ("eyeleft", head_l2, "eye_l"),
        "Mannequin_Eye_R": ("eyeright", head_l2, "eye_r"),
        "Mannequin_EyeShell": ("eyeshell", head_l2, "head"),
        "Mannequin_EyeEdge": ("eyeedge", head_l2, "head"),
        "Mannequin_Eyelashes": ("eyelashes_shader", head_l2, "head"),
    }
    for out_name, (mat_key, src_obj, bone_name) in targets.items():
        mw = src_obj.matrix_world.copy()
        match_idxs = {i for i, m in enumerate(src_obj.data.materials) if m and mat_key in m.name.lower()}
        bm = bmesh.new()
        bm.from_mesh(src_obj.data)
        bm.transform(mw)
        del_faces = [f for f in bm.faces if f.material_index not in match_idxs]
        bmesh.ops.delete(bm, geom=del_faces, context="FACES")
        loose = [v for v in bm.verts if not v.link_faces]
        if loose:
            bmesh.ops.delete(bm, geom=loose, context="VERTS")
        for f in bm.faces:
            f.material_index = 0
            f.smooth = True
        me = bpy.data.meshes.new(out_name)
        bm.to_mesh(me)
        bm.free()
        if me.uv_layers:
            me.uv_layers[0].name = "UVMap"
        obj = bpy.data.objects.new(out_name, me)
        col_body.objects.link(obj)
        vg = obj.vertex_groups.new(name=bone_name)
        vg.add(list(range(len(me.vertices))), 1.0, "REPLACE")
        amod = obj.modifiers.new(name="Armature", type="ARMATURE")
        amod.object = arm_obj
        extracted[out_name] = obj
        print(f"  [MetaHuman Acc] {out_name}: {len(me.vertices)} verts, {len(me.polygons)} tris -> {bone_name}", flush=True)

    for o in added:
        if o.name in bpy.data.objects:
            bpy.data.objects.remove(o, do_unlink=True)
    return extracted


def _extract_scalp_mesh(body_obj, eye_mid, col_body):
    bm = bmesh.new()
    bm.from_mesh(body_obj.data)
    bm.verts.ensure_lookup_table()
    keep = set()
    for f in bm.faces:
        c = f.calc_center_median()
        if c.z > eye_mid.z + 0.030 and c.y > eye_mid.y - 0.02:
            keep.add(f)
        elif c.z > eye_mid.z - 0.060 and c.y > eye_mid.y + 0.060:
            keep.add(f)
    del_f = [f for f in bm.faces if f not in keep]
    bmesh.ops.delete(bm, geom=del_f, context="FACES")
    loose = [v for v in bm.verts if not v.link_faces]
    if loose:
        bmesh.ops.delete(bm, geom=loose, context="VERTS")
    for f in bm.faces:
        f.smooth = True
    me = bpy.data.meshes.new("Mannequin_Scalp")
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new("Mannequin_Scalp", me)
    col_body.objects.link(obj)
    return obj


def _add_semantic_region_vgs(body_obj, landmarks):
    neck_z = float(landmarks["neck_base"][2])
    pelvis_z = float(landmarks["pelvis"][2])
    knee_z = float(landmarks["knee_l"][2])
    ankle_z = float(landmarks["ankle_l"][2])
    sh_x = abs(float(landmarks["shoulder_l"][0]))
    el_x = abs(float(landmarks["elbow_l"][0]))
    wr_x = abs(float(landmarks["wrist_l"][0]))
    regions = {
        "VG_NeckSeam": lambda p: abs(p.z - (neck_z - 0.02)) < 0.022 and abs(p.x) < 0.10,
        "VG_HeadRegion": lambda p: p.z >= neck_z - 0.04 and abs(p.x) < 0.14,
        "VG_TorsoRegion": lambda p: pelvis_z - 0.05 <= p.z <= neck_z + 0.01 and abs(p.x) < sh_x + 0.04,
        "VG_PelvisRegion": lambda p: pelvis_z - 0.15 <= p.z <= pelvis_z + 0.08 and abs(p.x) < sh_x * 1.15,
        "VG_UpperArms": lambda p: p.z > pelvis_z and sh_x * 0.90 <= abs(p.x) <= el_x + 0.025,
        "VG_Forearms": lambda p: p.z > pelvis_z - 0.12 and el_x - 0.015 <= abs(p.x) <= wr_x + 0.015,
        "VG_Hands": lambda p: abs(p.x) > wr_x - 0.015,
        "VG_Thighs": lambda p: knee_z <= p.z < pelvis_z - 0.04 and abs(p.x) < sh_x * 1.25,
        "VG_Shins": lambda p: ankle_z <= p.z < knee_z + 0.02 and abs(p.x) < sh_x * 1.25,
        "VG_Feet": lambda p: p.z < ankle_z + 0.02,
    }
    for name, pred in regions.items():
        vg = body_obj.vertex_groups.get(name) or body_obj.vertex_groups.new(name=name)
        ids = [v.index for v in body_obj.data.vertices if pred(v.co)]
        if ids:
            vg.add(ids, 1.0, "REPLACE")


def _make_clearance_shell(src_body, name, offset_mm, col, head_only=False, neck_z=1.39):
    bm = bmesh.new()
    bm.from_mesh(src_body.data)
    bm.verts.ensure_lookup_table()
    if head_only:
        del_vs = [v for v in bm.verts if v.co.z < neck_z - 0.03 or abs(v.co.x) > 0.15]
        bmesh.ops.delete(bm, geom=del_vs, context="VERTS")
    bm.normal_update()
    off_m = float(offset_mm) * 0.001
    for v in bm.verts:
        v.co += v.normal * off_m
    if len(bm.verts) > 0:
        bmesh.ops.smooth_vert(bm, verts=list(bm.verts), factor=0.35, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = True
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    col.objects.link(obj)
    obj.display_type = "WIRE"
    return obj


def _render_verify_sheet(body_obj, eye_mid, out_png):
    from core.env_bootstrap import bootstrap
    bootstrap()
    from core.gpu_lock import GpuBakeSlot
    from PIL import Image, ImageDraw

    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "OPTIX"
        prefs.get_devices()
        for d in prefs.devices:
            d.use = (d.type != "CPU")
        scene.cycles.device = "GPU"
    except Exception:
        scene.cycles.device = "CPU"
    scene.cycles.samples = 24
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 768
    scene.render.resolution_y = 768

    clay = bpy.data.materials.new("VerifyClay")
    bsdf = clay.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.42, 0.34, 0.30, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.38

    orig_mats = list(body_obj.data.materials)
    body_obj.data.materials.clear()
    body_obj.data.materials.append(clay)
    body_obj.data.materials.append(clay)

    hide_names = ("Mannequin_Scalp", "Mannequin_EyeShell", "Mannequin_EyeEdge", "Mannequin_Eyelashes")
    prev_hidden = {}
    for nm in hide_names:
        o = bpy.data.objects.get(nm)
        if o:
            prev_hidden[nm] = o.hide_render
            o.hide_render = True
    shells_col = bpy.data.collections.get("COL_ClearanceShells")
    if shells_col:
        shells_col.hide_render = True

    def _add_light(name, loc, target, energy, size):
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy = energy; ld.size = size
        lo = bpy.data.objects.new(name, ld)
        scene.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        return lo

    lights = [
        _add_light("VK", (-2.0, -1.5, 2.2), (0, 0, 1.10), 210, 0.8),
        _add_light("VF", (2.2, -1.8, 1.2), (0, 0, 1.00), 45, 1.8),
        _add_light("VR", (1.3, 2.0, 1.9), (0, 0, 1.15), 145, 0.9),
    ]
    cd = bpy.data.cameras.new("VCam")
    cam = bpy.data.objects.new("VCam", cd)
    scene.collection.objects.link(cam)
    scene.camera = cam

    views = [
        ("1. Front Female Body", (0.0, -2.85, 0.92), (0.0, 0.0, 0.88), 62),
        ("2. Back Female Body", (0.0, 2.85, 0.92), (0.0, 0.0, 0.88), 62),
        ("3. 3/4 Upper Body & Hands", (-1.05, -1.40, 1.28), (0.0, 0.0, 1.22), 68),
        ("4. 3D Sculpted Alice Face", (-0.10, -0.62, eye_mid.z + 0.01), (0.0, -0.05, eye_mid.z - 0.02), 85),
    ]
    tiles = []
    tmp_dir = CONTRACT_DIR / "_tmp_verify"
    tmp_dir.mkdir(exist_ok=True)
    with GpuBakeSlot(max_slots=2):
        for idx, (label, loc, tgt, lens) in enumerate(views):
            cd.lens = lens
            cam.location = Vector(loc)
            cam.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
            p = tmp_dir / f"v{idx}.png"
            scene.render.filepath = str(p)
            bpy.ops.render.render(write_still=True)
            im = Image.open(p).convert("RGB")
            dr = ImageDraw.Draw(im)
            dr.rectangle([8, 8, 340, 36], fill=(15, 18, 22))
            dr.text((16, 15), label, fill=(235, 240, 245))
            tiles.append(im)

    sheet = Image.new("RGB", (1536, 1536))
    sheet.paste(tiles[0], (0, 0))
    sheet.paste(tiles[1], (768, 0))
    sheet.paste(tiles[2], (0, 768))
    sheet.paste(tiles[3], (768, 768))
    sheet.save(out_png)

    body_obj.data.materials.clear()
    for m in orig_mats:
        body_obj.data.materials.append(m)
    for o in lights + [cam]:
        bpy.data.objects.remove(o, do_unlink=True)
    for nm, prev in prev_hidden.items():
        o = bpy.data.objects.get(nm)
        if o:
            o.hide_render = prev
    if shells_col:
        shells_col.hide_render = False
    for p in tmp_dir.glob("*.png"):
        p.unlink(missing_ok=True)
    tmp_dir.rmdir()
    print(f"  [Verify] Saved {out_png}", flush=True)


def main() -> None:
    breakdown = json.loads(BREAKDOWN_PATH.read_text(encoding="utf-8"))
    bpy.ops.wm.read_factory_settings(use_empty=True)

    # 1. Load MetaHuman FullBody LODs
    bpy.ops.import_scene.fbx(filepath=str(MH_DIR / "MetaHuman_FullBody_LODs.fbx"))
    body_lp_raw = next(o for o in bpy.data.objects if o.type == "MESH" and "lod1" in o.name.lower())
    body_hp_raw = next(o for o in bpy.data.objects if o.type == "MESH" and "lod0" in o.name.lower())
    src_arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    for o in list(bpy.data.objects):
        if o.type == "MESH" and o not in (body_lp_raw, body_hp_raw):
            bpy.data.objects.remove(o, do_unlink=True)

    for o in (body_lp_raw, body_hp_raw):
        o.modifiers.clear()
        o.parent = None
        _apply_object_transform_to_mesh(o)
        nd = _keep_largest_skin_island(o, keep_count=1)
        print(f"  [Body Skin Only] {o.name}: kept {len(o.data.polygons)} tris (stripped {nd} verts)", flush=True)

    # 2. Load MetaHuman Head LODs
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(MH_DIR / "MetaHuman_Head_LODs.fbx"))
    tmp_head_objs = [o for o in bpy.data.objects if o not in before]
    mh_h2 = next(o for o in tmp_head_objs if o.type == "MESH" and "lod2" in o.name.lower())
    mh_h0 = next(o for o in tmp_head_objs if o.type == "MESH" and "lod0" in o.name.lower())
    hmw = mh_h2.matrix_world.copy()
    eye_centers = {}
    eye_rad = 0.012
    for side, key in (("eye_l", "eyeleft"), ("eye_r", "eyeright")):
        midx = {i for i, m in enumerate(mh_h2.data.materials) if m and key in m.name.lower()}
        vs = [hmw @ mh_h2.data.vertices[vi].co for p in mh_h2.data.polygons if p.material_index in midx for vi in p.vertices]
        eye_centers[side] = sum(vs, Vector((0, 0, 0))) / len(vs)
        if side == "eye_l":
            eye_rad = max((v - eye_centers[side]).length for v in vs)

    head_lp = _extract_head_skin_only(mh_h2, "Head_Skin_LP")
    head_hp = _extract_head_skin_only(mh_h0, "Head_Skin_HP")
    for o in tmp_head_objs:
        if o.name in bpy.data.objects:
            bpy.data.objects.remove(o, do_unlink=True)

    eye_l, eye_r = eye_centers["eye_l"], eye_centers["eye_r"]
    eye_mid = (eye_l + eye_r) * 0.5
    print(f"  [MetaHuman Eyes] L={tuple(round(x,4) for x in eye_l)} R={tuple(round(x,4) for x in eye_r)} r={eye_rad:.5f}", flush=True)

    body_lp = _combine_head_and_body_two_slots(head_lp, body_lp_raw, "Mannequin_Body")
    body_hp = _combine_head_and_body_two_slots(head_hp, body_hp_raw, "Alice_MetaHuman_HP")

    min_z = min(v.co.z for v in body_lp.data.vertices)
    if abs(min_z) > 1e-6:
        for o in (body_lp, body_hp):
            for v in o.data.vertices:
                v.co.z -= min_z
            o.data.update()
        src_arm.location.z -= min_z
        bpy.context.view_layer.update()
        eye_l.z -= min_z
        eye_r.z -= min_z
        eye_mid.z -= min_z

    _sculpt_feminine_alice_face(body_lp, eye_l, eye_r, is_hp=False)
    _sculpt_feminine_alice_face(body_hp, eye_l, eye_r, is_hp=True)

    hp_blend = MH_DIR / "MetaHuman_Alice_HP.blend"
    bpy.data.libraries.write(str(hp_blend), {body_hp}, fake_user=True)
    print(f"  [HP Source] Saved {hp_blend} ({len(body_hp.data.polygons)} tris)", flush=True)
    bpy.data.objects.remove(body_hp, do_unlink=True)

    core_geom = _collapse_weights_to_core_ue5(body_lp, src_arm)
    bpy.data.objects.remove(src_arm, do_unlink=True)

    front_vs = [v.co for v in body_lp.data.vertices if abs(v.co.x) < 0.018 and eye_mid.z - 0.13 < v.co.z < eye_mid.z - 0.010]
    nose_tip = min([p for p in front_vs if eye_mid.z - 0.052 < p.z < eye_mid.z - 0.014], key=lambda p: p.y).copy()
    mouth_p = min([p for p in front_vs if eye_mid.z - 0.082 < p.z < eye_mid.z - 0.050], key=lambda p: p.y).copy()
    chin_p = min([p for p in front_vs if eye_mid.z - 0.125 < p.z < eye_mid.z - 0.084], key=lambda p: p.y).copy()

    def _v3(v: Vector) -> List[float]:
        return [round(float(v.x), 5), round(float(v.y), 5), round(float(v.z), 5)]

    max_z = max(v.co.z for v in body_lp.data.vertices)
    landmarks: Dict[str, object] = {
        "provider": "metahuman_ue5",
        "target_height_m": round(float(max_z), 4),
        "pedestal_radius_m": 0.42,
        "eye_l": _v3(eye_l),
        "eye_r": _v3(eye_r),
        "eye_mid": _v3(eye_mid),
        "eye_radius_m": round(float(eye_rad), 5),
        "nose_tip": _v3(nose_tip),
        "mouth_center": _v3(mouth_p),
        "chin": _v3(chin_p),
        "jaw": _v3(Vector((0.0, eye_mid.y + 0.042, eye_mid.z - 0.050))),
        "head_center": _v3(core_geom["head"][0] + Vector((0.0, -0.01, 0.040))),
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
        "udim_slots": {"0": "MAT_Head_Skin", "1": "MAT_Body_Skin"},
    }

    col_body = _ensure_col("COL_Mannequin_Body")
    col_arm = _ensure_col("COL_Master_Armature")
    col_shells = _ensure_col("COL_ClearanceShells")

    arm_obj = _build_arm_hero_master(core_geom, landmarks, col_arm)
    body_lp.name = "Mannequin_Body"
    body_lp.data.name = "Mannequin_Body"
    for c in list(body_lp.users_collection):
        c.objects.unlink(body_lp)
    col_body.objects.link(body_lp)
    amod = body_lp.modifiers.new(name="Armature", type="ARMATURE")
    amod.object = arm_obj
    _add_semantic_region_vgs(body_lp, landmarks)

    _extract_metahuman_head_accessories(col_body, arm_obj)
    scalp_obj = _extract_scalp_mesh(body_lp, eye_mid, col_body)
    scalp_obj.hide_render = True
    vg_s = scalp_obj.vertex_groups.new(name="head")
    vg_s.add(list(range(len(scalp_obj.data.vertices))), 1.0, "REPLACE")
    am_s = scalp_obj.modifiers.new(name="Armature", type="ARMATURE")
    am_s.object = arm_obj

    if abs(min_z) > 1e-6:
        for nm in ("Mannequin_Eye_L", "Mannequin_Eye_R", "Mannequin_EyeShell", "Mannequin_EyeEdge", "Mannequin_Eyelashes"):
            o = bpy.data.objects.get(nm)
            if o:
                for v in o.data.vertices:
                    v.co.z -= min_z
                o.data.update()

    neck_z = float(landmarks["neck_base"][2])
    layers_cfg = breakdown.get("clearance_layers_mm", {})
    _make_clearance_shell(body_lp, "Layer_0_Body", 0.0, col_shells, head_only=False)
    for lname, default_mm in (
        ("Layer_1_Undercloth", 4.0),
        ("Layer_2_Armor", 12.0),
        ("Layer_3_Straps", 19.0),
        ("Layer_4_OuterCloth", 26.0),
    ):
        _make_clearance_shell(body_lp, lname, float(layers_cfg.get(lname, default_mm)), col_shells, head_only=False)
    for lname, default_mm in (("Head_Layer_1_HairHelm", 5.0), ("Head_Layer_2_HelmetInner", 10.0)):
        _make_clearance_shell(body_lp, lname, float(layers_cfg.get(lname, default_mm)), col_shells, head_only=True, neck_z=neck_z)

    mannequin_path = CONTRACT_DIR / "mannequin_canonical.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(mannequin_path))
    _render_verify_sheet(body_lp, eye_mid, CONTRACT_DIR / "metahuman_contract_verify.png")

    landmarks_path = CONTRACT_DIR / "landmarks.json"
    landmarks_path.write_text(json.dumps(landmarks, indent=2), encoding="utf-8")

    hashes = {
        "mannequin_canonical.blend": _sha256(mannequin_path),
        "landmarks.json": _sha256(landmarks_path),
        "character_breakdown.json": _sha256(BREAKDOWN_PATH),
        "lookdev_bible.json": _sha256(BIBLE_PATH),
    }
    (CONTRACT_DIR / "contract_hashes.json").write_text(json.dumps(hashes, indent=2), encoding="utf-8")
    print(f"[ALICE_CONTRACT_OK] Body={len(body_lp.data.polygons)} tris, bones={len(arm_obj.data.bones)}, H={max_z:.4f}m, eye_mid={landmarks['eye_mid']}", flush=True)


if __name__ == "__main__":
    main()
