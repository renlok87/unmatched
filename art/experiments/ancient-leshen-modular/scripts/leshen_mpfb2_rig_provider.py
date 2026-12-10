"""CC0 Offline Parametric Anatomy Provider powered by MPFB2 (MakeHuman 2) in Blender 5.2.

Produces a genuine, artist-authored anatomical human body + face + hands + feet +
scalp emitter + 3D eyeballs + UE5 Mannequin-named skeleton with pre-painted
anatomical skin weights — 100% offline, deterministic, and CC0-licensed.
"""
from __future__ import annotations

import importlib
import math
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import bmesh
import bpy
from mathutils import Matrix, Vector


def _dynamic_import_mpfb(module_suffix: str, symbol: str):
    """Import an MPFB2 service across Blender 4.2+/5.x extension scoping."""
    for mod_name in list(sys.modules):
        if mod_name.endswith(module_suffix):
            mod = importlib.import_module(mod_name)
            return getattr(mod, symbol)
    # Enable extension once if not yet loaded
    try:
        bpy.ops.preferences.addon_enable(module="bl_ext.blender_org.mpfb")
    except Exception:
        pass
    for mod_name in list(sys.modules):
        if mod_name.endswith(module_suffix):
            mod = importlib.import_module(mod_name)
            return getattr(mod, symbol)
    raise ImportError(
        f"MPFB2 extension not installed/enabled in Blender 5.2 (missing {module_suffix}.{symbol}). "
        "Run: blender --online-mode --command extension install mpfb --enable"
    )


def _vg_center(obj: bpy.types.Object, vg_name: str) -> Optional[Vector]:
    vg = obj.vertex_groups.get(vg_name)
    if vg is None:
        return None
    idx = vg.index
    acc = Vector((0.0, 0.0, 0.0))
    cnt = 0
    for v in obj.data.vertices:
        for g in v.groups:
            if g.group == idx and g.weight > 0.5:
                acc += v.co
                cnt += 1
                break
    return (acc / cnt) if cnt > 0 else None


def _build_cornea_eyeball(name: str, center: Vector, radius: float, col: bpy.types.Collection) -> bpy.types.Object:
    """Build anatomical 3D eyeball oriented toward -Y with subtle corneal dome bulge and spherical iris UV."""
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=28, v_segments=18, radius=radius)
    # Rotate sphere pole from +Z to -Y so iris UV maps radially around front -Y pole
    bmesh.ops.rotate(bm, verts=bm.verts, cent=(0.0, 0.0, 0.0), matrix=Matrix.Rotation(math.radians(90.0), 3, "X"))
    for v in bm.verts:
        # Subtle anatomical corneal protrusion at the anterior pole (-Y)
        ny = -v.co.y / max(radius, 1e-6)
        if ny > 0.72:
            bulge = ((ny - 0.72) / 0.28) ** 2 * (radius * 0.09)
            v.co.y -= bulge
        v.co += center

    uv_layer = bm.loops.layers.uv.verify()
    for f in bm.faces:
        f.smooth = True
        for loop in f.loops:
            d = (loop.vert.co - center).normalized()
            # Planar front-hemisphere projection centered on -Y so iris fills center [0.2..0.8]
            u = 0.5 + d.x * 0.45
            v_uv = 0.5 + d.z * 0.45
            if d.y > 0.0:
                u = 0.5 + (0.45 if d.x >= 0 else -0.45)
            loop[uv_layer].uv = (max(0.01, min(0.99, u)), max(0.01, min(0.99, v_uv)))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    col.objects.link(obj)
    return obj


def _extract_scalp_object(human_obj: bpy.types.Object, col: bpy.types.Collection) -> bpy.types.Object:
    """Extract clean scalp emitter mesh from MPFB2's anatomical 'scalp' vertex group."""
    vg = human_obj.vertex_groups.get("scalp")
    src = human_obj.data
    bm = bmesh.new()
    bm.from_mesh(src)
    bm.verts.ensure_lookup_table()
    if vg is not None:
        idx = vg.index
        keep_ids = {
            v.index
            for v in src.vertices
            if any(g.group == idx and g.weight > 0.25 for g in v.groups)
        }
        del_verts = [v for v in bm.verts if v.index not in keep_ids]
        bmesh.ops.delete(bm, geom=del_verts, context="VERTS")
    else:
        # Fallback: top of head above eye height
        max_z = max(v.co.z for v in bm.verts)
        del_verts = [v for v in bm.verts if v.co.z < max_z - 0.14]
        bmesh.ops.delete(bm, geom=del_verts, context="VERTS")

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = True
    me = bpy.data.meshes.new("Mannequin_Scalp")
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new("Mannequin_Scalp", me)
    col.objects.link(obj)
    return obj


def _strip_helper_geometry(human_obj: bpy.types.Object) -> None:
    """Permanently delete MPFB2 helper/joint-cube vertices so only pure anatomical body remains."""
    for mod in list(human_obj.modifiers):
        if mod.type == "MASK":
            human_obj.modifiers.remove(mod)
    body_vg = human_obj.vertex_groups.get("body")
    if body_vg is None:
        return
    bidx = body_vg.index
    keep_ids = {
        v.index
        for v in human_obj.data.vertices
        if any(g.group == bidx and g.weight > 0.5 for g in v.groups)
    }
    bm = bmesh.new()
    bm.from_mesh(human_obj.data)
    bm.verts.ensure_lookup_table()
    del_verts = [v for v in bm.verts if v.index not in keep_ids]
    if del_verts:
        bmesh.ops.delete(bm, geom=del_verts, context="VERTS")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = True
    bm.to_mesh(human_obj.data)
    bm.free()
    # Remove helper-only vertex groups to keep clean UE5 skinning table
    for vg in list(human_obj.vertex_groups):
        if vg.name.startswith(("helper-", "joint-", "HelperGeometry", "JointCubes")):
            human_obj.vertex_groups.remove(vg)


def _extend_armature_unmatched(arm_obj: bpy.types.Object, landmarks: Dict[str, Any]) -> None:
    """Normalize MPFB2 game_engine rig to Unmatched UE5 contract:
    - Root -> root (bones[0] == 'root')
    - Add jaw, eye_l, eye_r, cape_{l,c,r}_01..03, skirt_{f,b}_01..02
    """
    bpy.context.view_layer.objects.active = arm_obj
    arm_obj.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_obj.data.edit_bones

    if "Root" in eb and "root" not in eb:
        eb["Root"].name = "root"

    # Helper to create an edit bone safely
    def _add_bone(name: str, head: Vector, tail: Vector, parent_name: str, use_connect: bool = False):
        if name in eb:
            return eb[name]
        b = eb.new(name)
        b.head = head
        b.tail = tail
        if parent_name in eb:
            b.parent = eb[parent_name]
            b.use_connect = use_connect
        return b

    eye_l = Vector(landmarks["eye_l"])
    eye_r = Vector(landmarks["eye_r"])
    jaw_p = Vector(landmarks["jaw"])
    chin_p = Vector(landmarks["chin"])
    neck_p = Vector(landmarks["neck_base"])
    pelvis_p = Vector(landmarks["pelvis"])
    sh_l = Vector(landmarks["shoulder_l"])
    sh_r = Vector(landmarks["shoulder_r"])

    _add_bone("eye_l", eye_l, eye_l + Vector((0.0, -0.035, 0.0)), "head")
    _add_bone("eye_r", eye_r, eye_r + Vector((0.0, -0.035, 0.0)), "head")
    _add_bone("jaw", jaw_p, chin_p, "head")

    # Cloak / Cape 3-chain x 3-segment physics-ready bone chains (parented to spine_03)
    sh_z = (sh_l.z + sh_r.z) * 0.5
    sh_half_x = abs(sh_l.x) * 0.78
    cape_y = max(sh_l.y, sh_r.y) + 0.11
    for tag, sx in (("l", 1.0), ("c", 0.0), ("r", -1.0)):
        cx = sx * sh_half_x
        p0 = Vector((cx, cape_y, sh_z + 0.02))
        p1 = Vector((cx * 1.15, cape_y + 0.05, sh_z - 0.34))
        p2 = Vector((cx * 1.28, cape_y + 0.09, sh_z - 0.72))
        p3 = Vector((cx * 1.38, cape_y + 0.12, max(0.14, sh_z - 1.08)))
        _add_bone(f"cape_{tag}_01", p0, p1, "spine_03", False)
        _add_bone(f"cape_{tag}_02", p1, p2, f"cape_{tag}_01", True)
        _add_bone(f"cape_{tag}_03", p2, p3, f"cape_{tag}_02", True)

    # Skirt / Pteruges front & back chains (parented to pelvis)
    for tag, sy in (("f", -0.14), ("b", 0.14)):
        s0 = Vector((0.0, pelvis_p.y + sy, pelvis_p.z - 0.02))
        s1 = Vector((0.0, pelvis_p.y + sy * 1.15, pelvis_p.z - 0.24))
        s2 = Vector((0.0, pelvis_p.y + sy * 1.25, pelvis_p.z - 0.44))
        _add_bone(f"skirt_{tag}_01", s0, s1, "pelvis", False)
        _add_bone(f"skirt_{tag}_02", s1, s2, f"skirt_{tag}_01", True)

    bpy.ops.object.mode_set(mode="OBJECT")
    # Also rename Root vertex group if present
    arm_obj.name = "ARM_Hero_Master"
    arm_obj.data.name = "ARM_Hero_Master"


def _add_semantic_region_vgs(body_obj: bpy.types.Object, landmarks: Dict[str, Any]) -> None:
    """Create locked semantic body region vertex groups for BodyHideMask & seamless modular joints."""
    neck_z = float(landmarks["neck_base"][2])
    pelvis_z = float(landmarks["pelvis"][2])
    knee_z = float(landmarks["knee_l"][2])
    ankle_z = float(landmarks["ankle_l"][2])
    sh_x = abs(float(landmarks["shoulder_l"][0]))
    el_x = abs(float(landmarks["elbow_l"][0]))
    wr_x = abs(float(landmarks["wrist_l"][0]))

    regions = {
        "VG_NeckSeam": lambda p: abs(p.z - (neck_z + 0.01)) < 0.018 and abs(p.x) < 0.095,
        "VG_HeadRegion": lambda p: p.z >= neck_z - 0.01 and abs(p.x) < 0.13,
        "VG_TorsoRegion": lambda p: pelvis_z - 0.04 <= p.z <= neck_z + 0.03 and abs(p.x) < sh_x + 0.035,
        "VG_PelvisRegion": lambda p: pelvis_z - 0.14 <= p.z <= pelvis_z + 0.08 and abs(p.x) < sh_x * 1.05,
        "VG_UpperArms": lambda p: p.z > pelvis_z and sh_x * 0.92 <= abs(p.x) <= el_x + 0.02,
        "VG_Forearms": lambda p: p.z > pelvis_z - 0.15 and el_x - 0.01 <= abs(p.x) <= wr_x + 0.01,
        "VG_Hands": lambda p: abs(p.x) > wr_x - 0.01,
        "VG_Thighs": lambda p: knee_z <= p.z < pelvis_z - 0.04 and abs(p.x) < sh_x * 1.15,
        "VG_Shins": lambda p: ankle_z <= p.z < knee_z + 0.02 and abs(p.x) < sh_x * 1.20,
        "VG_Feet": lambda p: p.z < ankle_z + 0.015,
    }
    for name, pred in regions.items():
        vg = body_obj.vertex_groups.get(name) or body_obj.vertex_groups.new(name=name)
        ids = [v.index for v in body_obj.data.vertices if pred(v.co)]
        if ids:
            vg.add(ids, 1.0, "REPLACE")


def build_mpfb2_mannequin(
    anatomy_cfg: Dict[str, Any],
    col_body: bpy.types.Collection,
    col_arm: bpy.types.Collection,
) -> Dict[str, Any]:
    """Generate canonical MPFB2 anatomical mannequin, eyes, scalp, landmarks & UE5 master armature."""
    HS = _dynamic_import_mpfb("mpfb.services.humanservice", "HumanService")
    TS = _dynamic_import_mpfb("mpfb.services.targetservice", "TargetService")
    LS = _dynamic_import_mpfb("mpfb.services.locationservice", "LocationService")

    gender_str = anatomy_cfg.get("gender", "male").lower()
    default_macro = TS.get_default_macro_info_dict()
    default_macro["gender"] = 1.0 if gender_str == "male" else (0.0 if gender_str == "female" else 0.5)
    default_macro["age"] = 0.42
    default_macro["muscle"] = 0.78 if gender_str == "male" else 0.52
    default_macro["weight"] = 0.46
    default_macro["proportions"] = 0.62
    default_macro["height"] = 0.62
    if isinstance(anatomy_cfg.get("mpfb2_macro"), dict):
        for k, v in anatomy_cfg["mpfb2_macro"].items():
            default_macro[k] = v

    human = HS.create_human(
        mask_helpers=True,
        detailed_helpers=True,
        extra_vertex_groups=True,
        feet_on_ground=True,
        scale=0.1,
        macro_detail_dict=default_macro,
    )

    # Apply optional fine anatomical / facial morph targets (relative path under mpfb data/targets)
    targets_root = Path(LS.get_mpfb_data("targets"))
    extra_targets = anatomy_cfg.get("mpfb2_targets") or {}
    applied_targets: List[str] = []
    for rel_key, val in extra_targets.items():
        if abs(float(val)) < 1e-4:
            continue
        cand = targets_root / (rel_key if rel_key.endswith(".target.gz") else f"{rel_key}.target.gz")
        if cand.is_file():
            try:
                TS.load_target(human, str(cand), weight=float(val))
                applied_targets.append(rel_key)
            except Exception as exc:
                print(f"  [MPFB2] Warning: could not apply target '{rel_key}': {exc}", flush=True)

    # Bake MPFB2 shape keys cleanly into rest mesh before rigging
    if human.data.shape_keys:
        try:
            TS.bake_targets(human)
        except Exception:
            bpy.context.view_layer.objects.active = human
            bpy.ops.object.shape_key_remove(all=True, apply_mix=True)

    # Compute exact uniform scale to match target_height_m on visible body mesh
    body_vg = human.vertex_groups.get("body")
    bidx = body_vg.index if body_vg else -1
    b_zs = [
        v.co.z
        for v in human.data.vertices
        if bidx < 0 or any(g.group == bidx and g.weight > 0.5 for g in v.groups)
    ]
    cur_min_z, cur_max_z = min(b_zs), max(b_zs)
    cur_h = max(0.5, cur_max_z - cur_min_z)
    target_h = float(anatomy_cfg.get("target_height_m", 1.83))
    scale_factor = target_h / cur_h

    # Scale & ground body vertices directly in mesh space BEFORE adding builtin rig so rig matches 1:1!
    for v in human.data.vertices:
        v.co.x *= scale_factor
        v.co.y *= scale_factor
        v.co.z = (v.co.z - cur_min_z) * scale_factor
    human.data.update()

    # Attach MPFB2 UE5-named game_engine rig WITH pre-painted anatomical vertex weights
    arm_obj = HS.add_builtin_rig(human, "game_engine", import_weights=True)

    # Extract exact anatomical landmarks from MPFB2 joint-* vertex groups
    eye_l = _vg_center(human, "joint-l-eye") or Vector((0.032, -0.10, target_h * 0.925))
    eye_r = _vg_center(human, "joint-r-eye") or Vector((-0.032, -0.10, target_h * 0.925))
    eye_mid = (eye_l + eye_r) * 0.5
    head_c = _vg_center(human, "joint-head") or Vector((0.0, 0.0, target_h * 0.91))
    neck_p = _vg_center(human, "joint-neck") or Vector((0.0, 0.0, target_h * 0.83))
    jaw_p = _vg_center(human, "joint-jaw") or Vector((0.0, -0.02, eye_mid.z - 0.05))
    mouth_p = _vg_center(human, "joint-mouth") or Vector((0.0, eye_mid.y - 0.015, eye_mid.z - 0.070))

    # Measure front-most nose tip and chin directly on visible body vertices
    front_face_vs = [
        v.co
        for v in human.data.vertices
        if (bidx < 0 or any(g.group == bidx and g.weight > 0.5 for g in v.groups))
        and abs(v.co.x) < 0.018
        and eye_mid.z - 0.055 < v.co.z < eye_mid.z - 0.012
    ]
    nose_tip = min(front_face_vs, key=lambda p: p.y).copy() if front_face_vs else (eye_mid + Vector((0.0, -0.042, -0.034)))
    chin_vs = [
        v.co
        for v in human.data.vertices
        if (bidx < 0 or any(g.group == bidx and g.weight > 0.5 for g in v.groups))
        and abs(v.co.x) < 0.022
        and eye_mid.z - 0.135 < v.co.z < mouth_p.z - 0.015
    ]
    chin_p = min(chin_vs, key=lambda p: p.y).copy() if chin_vs else (mouth_p + Vector((0.0, 0.0, -0.042)))

    def _v3(v: Optional[Vector], fb: Tuple[float, float, float]) -> List[float]:
        p = v if v is not None else Vector(fb)
        return [round(float(p.x), 5), round(float(p.y), 5), round(float(p.z), 5)]

    landmarks: Dict[str, Any] = {
        "provider": "mpfb2_cc0",
        "target_height_m": round(target_h, 4),
        "pedestal_radius_m": float(anatomy_cfg.get("pedestal_radius_m", 0.466)),
        "eye_l": _v3(eye_l, (0.032, -0.10, target_h * 0.925)),
        "eye_r": _v3(eye_r, (-0.032, -0.10, target_h * 0.925)),
        "eye_mid": _v3(eye_mid, (0.0, -0.10, target_h * 0.925)),
        "eye_radius_m": round(0.0122 * (target_h / 1.80), 5),
        "nose_tip": _v3(nose_tip, (0.0, -0.14, target_h * 0.905)),
        "mouth_center": _v3(mouth_p, (0.0, -0.12, target_h * 0.885)),
        "chin": _v3(chin_p, (0.0, -0.11, target_h * 0.86)),
        "jaw": _v3(jaw_p, (0.0, -0.02, target_h * 0.89)),
        "head_center": _v3(head_c, (0.0, 0.0, target_h * 0.91)),
        "neck_base": _v3(neck_p, (0.0, 0.0, target_h * 0.83)),
        "pelvis": _v3(_vg_center(human, "joint-pelvis"), (0.0, 0.0, target_h * 0.52)),
        "shoulder_l": _v3(_vg_center(human, "joint-l-shoulder"), (0.18, 0.0, target_h * 0.80)),
        "shoulder_r": _v3(_vg_center(human, "joint-r-shoulder"), (-0.18, 0.0, target_h * 0.80)),
        "elbow_l": _v3(_vg_center(human, "joint-l-elbow"), (0.32, 0.0, target_h * 0.68)),
        "elbow_r": _v3(_vg_center(human, "joint-r-elbow"), (-0.32, 0.0, target_h * 0.68)),
        "wrist_l": _v3(_vg_center(human, "joint-l-hand"), (0.46, -0.08, target_h * 0.56)),
        "wrist_r": _v3(_vg_center(human, "joint-r-hand"), (-0.46, -0.08, target_h * 0.56)),
        "knee_l": _v3(_vg_center(human, "joint-l-knee"), (0.14, -0.02, target_h * 0.27)),
        "knee_r": _v3(_vg_center(human, "joint-r-knee"), (-0.14, -0.02, target_h * 0.27)),
        "ankle_l": _v3(_vg_center(human, "joint-l-ankle"), (0.18, 0.0, 0.08)),
        "ankle_r": _v3(_vg_center(human, "joint-r-ankle"), (-0.18, 0.0, 0.08)),
        "applied_mpfb2_targets": applied_targets,
    }

    # Extract anatomical scalp & 3D cornea eyeballs BEFORE deleting helper vertices
    scalp_obj = _extract_scalp_object(human, col_body)
    eye_rad = landmarks["eye_radius_m"]
    eye_l_obj = _build_cornea_eyeball("Mannequin_Eye_L", eye_l, eye_rad, col_body)
    eye_r_obj = _build_cornea_eyeball("Mannequin_Eye_R", eye_r, eye_rad, col_body)

    # Strip helper geometry -> pure anatomical watertight body mesh
    _strip_helper_geometry(human)

    # Rename Root vertex group to root to match UE5 contract
    if "Root" in human.vertex_groups and "root" not in human.vertex_groups:
        human.vertex_groups["Root"].name = "root"

    # Optional Catmull-Clark Subdivision for extra-smooth hero anatomical curvature
    subdiv_levels = int(anatomy_cfg.get("subdiv_levels", 0))
    if subdiv_levels > 0:
        mod_sub = human.modifiers.new(name="AnatSubdiv", type="SUBSURF")
        mod_sub.levels = subdiv_levels
        mod_sub.render_levels = subdiv_levels
        bpy.context.view_layer.objects.active = human
        bpy.ops.object.modifier_apply(modifier=mod_sub.name)

    # Ensure Dual-UV (UVMap + UVTile in real-world meters)
    if "UVMap" not in human.data.uv_layers:
        if human.data.uv_layers:
            human.data.uv_layers[0].name = "UVMap"
        else:
            human.data.uv_layers.new(name="UVMap")
    if "UVTile" not in human.data.uv_layers:
        uv_tile = human.data.uv_layers.new(name="UVTile")
        uv_src = human.data.uv_layers["UVMap"]
        # Scale UVTile to ~0.32m tiling density
        for i in range(len(uv_tile.data)):
            u, v = uv_src.data[i].uv
            uv_tile.data[i].uv = (u * 5.0, v * 5.0)

    # Extend master armature with Unmatched facial & cloth chains
    _extend_armature_unmatched(arm_obj, landmarks)
    _add_semantic_region_vgs(human, landmarks)

    # Organize cleanly into contract collections
    human.name = "Mannequin_Body"
    human.data.name = "Mannequin_Body"
    for obj, target_col in ((human, col_body), (arm_obj, col_arm)):
        for c in list(obj.users_collection):
            c.objects.unlink(obj)
        target_col.objects.link(obj)

    # Bind eyeballs & scalp to head bone via vertex groups so they follow poses
    for aux_obj, bname in ((eye_l_obj, "eye_l"), (eye_r_obj, "eye_r"), (scalp_obj, "head")):
        vg = aux_obj.vertex_groups.new(name=bname)
        vg.add(list(range(len(aux_obj.data.vertices))), 1.0, "REPLACE")
        amod = aux_obj.modifiers.new(name="Armature", type="ARMATURE")
        amod.object = arm_obj

    tris = sum(max(1, len(p.vertices) - 2) for p in human.data.polygons)
    print(
        f"  [MPFB2Provider] Built Mannequin_Body ({len(human.data.polygons)} quads / {tris} tris, "
        f"H={target_h:.3f}m, bones={len(arm_obj.data.bones)}, targets={len(applied_targets)})",
        flush=True,
    )
    return {
        "body": human,
        "armature": arm_obj,
        "eye_l": eye_l_obj,
        "eye_r": eye_r_obj,
        "scalp": scalp_obj,
        "landmarks": landmarks,
    }
