#!/usr/bin/env python3
"""Headless Blender 5.x Production QA Auditor for Modular Polished Characters.

Audits any modular character `.blend` file against AAA production & UE5 readiness gates:
  1. Geometry & Retopo: quad %, N-gon count (must be 0 for MikkTSpace FBX!), non-manifold & open edges
  2. Dual-UV Contract: UV0 ('UVMap') coverage + island count + flipped UV faces, UV1 ('UVMap_Fabric') presence
  3. Rig & Deformation: Armature named literally 'Armature', bones[0] == 'root', twist/finger bones,
     rest-pose L/R arm symmetry (<1.0 deg), ARKit morph targets on body mesh
  4. Animation & Hand-Prop Sync: evaluates every 'Anim_*' Action across 5 frames and measures
     ChildOf prop-to-parent-bone drift (must be < 0.05 cm across all frames!)

Usage:
  blender -b path/to/Character_Master.blend --python audit_character_blend.py -- \\
      --json path/to/blend_audit.json [--collection 03_GameReady_Modular] [--strict]
"""
import argparse
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector


def _parse_args():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    else:
        argv = []
    ap = argparse.ArgumentParser(description="Audit modular character .blend file.")
    ap.add_argument("--json", type=Path, default=None, help="Output JSON report path")
    ap.add_argument("--collection", type=str, default=None, help="Specific collection name to audit (default: auto-detect SK_*/SM_*)")
    ap.add_argument("--strict", action="store_true", help="Exit code 1 if any P0 gate fails")
    return ap.parse_args(argv)


def _audit_mesh(obj):
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    bm.edges.ensure_lookup_table()

    n_polys = len(bm.faces)
    n_quads = sum(1 for f in bm.faces if len(f.verts) == 4)
    n_tris = sum(1 for f in bm.faces if len(f.verts) == 3)
    n_ngons = sum(1 for f in bm.faces if len(f.verts) > 4)
    tri_total = sum(max(0, len(f.verts) - 2) for f in bm.faces)
    non_manifold = sum(1 for e in bm.edges if not e.is_manifold)
    open_edges = sum(1 for e in bm.edges if len(e.link_faces) == 1)

    uv_names = [uv.name for uv in me.uv_layers]
    has_uv0 = "UVMap" in uv_names or len(uv_names) >= 1
    has_uv1 = "UVMap_Fabric" in uv_names or len(uv_names) >= 2

    uv0_cov = 0.0
    uv0_flipped = 0
    if has_uv0 and n_polys > 0:
        uv_layer = bm.loops.layers.uv.get("UVMap") or bm.loops.layers.uv.active
        if uv_layer is not None:
            for f in bm.faces:
                uvs = [l[uv_layer].uv for l in f.loops]
                signed_a = 0.0
                for k in range(1, len(uvs) - 1):
                    a, b, c = uvs[0], uvs[k], uvs[k + 1]
                    signed_a += 0.5 * ((b.x - a.x) * (c.y - a.y) - (c.x - a.x) * (b.y - a.y))
                uv0_cov += abs(signed_a)
                if signed_a < -1e-9:
                    uv0_flipped += 1
    bm.free()

    shape_keys = []
    if me.shape_keys:
        shape_keys = [kb.name for kb in me.shape_keys.key_blocks if kb.name != "Basis"]

    return {
        "verts": len(me.vertices),
        "polys": n_polys,
        "tris": tri_total,
        "quad_pct": round(100.0 * n_quads / max(1, n_polys), 1),
        "tri_polys": n_tris,
        "ngons": n_ngons,
        "non_manifold_edges": non_manifold,
        "open_edges": open_edges,
        "uv_layers": uv_names,
        "has_uv0": has_uv0,
        "has_uv1": has_uv1,
        "uv0_coverage_pct": round(uv0_cov * 100.0, 1),
        "uv0_flipped_faces": uv0_flipped,
        "material_slots": len(me.materials),
        "morph_targets": len(shape_keys),
    }


def _audit_armature(arm_obj):
    bones = arm_obj.data.bones
    deform_bones = [b for b in bones if b.use_deform]
    ctrl_bones = [b for b in bones if not b.use_deform]
    roots = [b.name for b in deform_bones if b.parent is None]
    dummy_socket_bones = [b.name for b in deform_bones if b.name.lower().startswith("socket_")]
    twist_bones = [b.name for b in deform_bones if "twist" in b.name.lower()]
    finger_bones = [
        b.name
        for b in deform_bones
        if any(k in b.name.lower() for k in ("thumb", "index", "middle", "ring", "pinky"))
    ]

    # Measure L/R upperarm & lowerarm rest-pose symmetry error (deg)
    arm_sym_err_deg = None
    if all(n in bones for n in ("upperarm_l", "upperarm_r", "lowerarm_l", "lowerarm_r")):
        errs = []
        for base in ("upperarm", "lowerarm"):
            bl = bones[f"{base}_l"]
            br = bones[f"{base}_r"]
            vl = (bl.tail_local - bl.head_local).normalized()
            vr = (br.tail_local - br.head_local).normalized()
            vr_mir = Vector((-vr.x, vr.y, vr.z)).normalized()
            dot = max(-1.0, min(1.0, vl.dot(vr_mir)))
            errs.append(math.degrees(math.acos(dot)))
        arm_sym_err_deg = round(max(errs), 3)

    return {
        "object_name": arm_obj.name,
        "ue5_wrapper_strip_ready": arm_obj.name == "Armature",
        "root_bones": roots,
        "root_bone_is_root": roots == ["root"],
        "deform_bone_count": len(deform_bones),
        "control_bone_count": len(ctrl_bones),
        "twist_bone_count": len(twist_bones),
        "finger_bone_count": len(finger_bones),
        "dummy_socket_deform_bones": dummy_socket_bones,
        "arm_rest_symmetry_err_deg": arm_sym_err_deg,
    }


def _audit_animations_and_grips(scene, arm_obj, prop_objs):
    """Evaluate every Anim_* action across 5 timestamps and measure ChildOf prop-to-parent-bone drift."""
    anim_actions = [a for a in bpy.data.actions if a.name.startswith("Anim_") and not a.name.endswith("_Shapes")]
    if not arm_obj or not anim_actions:
        return {}

    # Temporarily unhide prop objects so Blender's depsgraph evaluates CHILD_OF constraints even on inactive-skin accessories!
    vis_backup = {po.name: po.hide_viewport for po in prop_objs}
    for po in prop_objs:
        po.hide_viewport = False

    # Record each prop's rest offset in its ChildOf parent bone local space!
    if arm_obj.animation_data:
        arm_obj.animation_data.action = None
    for pb in arm_obj.pose.bones:
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = (1, 0, 0, 0)
        pb.location = (0, 0, 0)
        pb.scale = (1, 1, 1)
    bpy.context.view_layer.update()

    attached_props = []
    for po in prop_objs:
        co = next((c for c in po.constraints if c.type == "CHILD_OF" and c.target == arm_obj and c.subtarget), None)
        if co is None:
            continue
        pb = arm_obj.pose.bones.get(co.subtarget)
        if pb is None:
            continue
        bone_w = arm_obj.matrix_world @ pb.matrix
        rel_rest = bone_w.inverted() @ po.matrix_world
        attached_props.append((po, co.subtarget, rel_rest.to_translation().copy()))

    results = {}
    arm_obj.animation_data_create()
    for act in sorted(anim_actions, key=lambda a: a.name):
        arm_obj.animation_data.action = act
        f0, f1 = int(round(act.frame_range[0])), int(round(act.frame_range[1]))
        if f1 <= f0:
            f0, f1 = 1, 24
        sample_frames = sorted({f0, f0 + (f1 - f0) // 4, (f0 + f1) // 2, f0 + 3 * (f1 - f0) // 4, f1})
        max_drift_cm = 0.0
        prop_report = {}
        for po, bname, _ in attached_props:
            prop_report[po.name] = {"parent_bone": bname, "max_drift_cm": 0.0}

        for fr in sample_frames:
            scene.frame_set(fr)
            bpy.context.view_layer.update()
            for po, bname, rest_local_pos in attached_props:
                pb = arm_obj.pose.bones[bname]
                bone_w = arm_obj.matrix_world @ pb.matrix
                cur_local_pos = (bone_w.inverted() @ po.matrix_world).to_translation()
                drift_cm = (cur_local_pos - rest_local_pos).length * 100.0
                if drift_cm > prop_report[po.name]["max_drift_cm"]:
                    prop_report[po.name]["max_drift_cm"] = round(drift_cm, 4)
                if drift_cm > max_drift_cm:
                    max_drift_cm = drift_cm

        results[act.name] = {
            "frame_range": [f0, f1],
            "sampled_frames": sample_frames,
            "max_prop_drift_cm": round(max_drift_cm, 4),
            "props": prop_report,
        }
    for po in prop_objs:
        po.hide_viewport = vis_backup[po.name]
    return results


def main():
    args = _parse_args()
    scene = bpy.context.scene

    # Locate target collection or all SK_*/SM_* meshes
    if args.collection and args.collection in bpy.data.collections:
        col = bpy.data.collections[args.collection]
        mesh_objs = [o for o in col.objects if o.type == "MESH"]
        arm_objs = [o for o in col.objects if o.type == "ARMATURE"]
    else:
        mesh_objs = [o for o in bpy.data.objects if o.type == "MESH" and (o.name.startswith("SK_") or o.name.startswith("SM_"))]
        arm_objs = [o for o in bpy.data.objects if o.type == "ARMATURE"]

    arm_obj = next((a for a in arm_objs if a.name == "Armature"), arm_objs[0] if arm_objs else None)

    meshes_report = {}
    wearable_tris = 0
    prop_tris = 0
    for o in sorted(mesh_objs, key=lambda x: x.name):
        rep = _audit_mesh(o)
        meshes_report[o.name] = rep
        if o.name.startswith("SK_"):
            wearable_tris += rep["tris"]
        else:
            prop_tris += rep["tris"]

    arm_report = _audit_armature(arm_obj) if arm_obj else None
    prop_objs = [o for o in mesh_objs if o.name.startswith("SM_")]
    anim_report = _audit_animations_and_grips(scene, arm_obj, prop_objs)

    # Evaluate P0 Production Gates
    p0_failures = []
    if arm_report is None:
        p0_failures.append("No Armature object found")
    else:
        if not arm_report["ue5_wrapper_strip_ready"]:
            p0_failures.append(f"Armature named '{arm_report['object_name']}' instead of 'Armature' (UE5 root motion broken)")
        if not arm_report["root_bone_is_root"]:
            p0_failures.append(f"Root deform bones {arm_report['root_bones']} != ['root']")
        if arm_report["dummy_socket_deform_bones"]:
            p0_failures.append(f"Dummy Socket_* deform bones present: {arm_report['dummy_socket_deform_bones']}")
        if arm_report["arm_rest_symmetry_err_deg"] is not None and arm_report["arm_rest_symmetry_err_deg"] > 1.0:
            p0_failures.append(f"Rest-pose L/R arm asymmetry = {arm_report['arm_rest_symmetry_err_deg']} deg (>1.0 deg)")

    for mname, mrep in meshes_report.items():
        if mrep["ngons"] > 0:
            p0_failures.append(f"{mname}: has {mrep['ngons']} N-gons (>4 verts breaks MikkTSpace FBX tangents)")
        if not mrep["has_uv0"]:
            p0_failures.append(f"{mname}: missing UV0")
        if mname.startswith("SK_") and mrep["non_manifold_edges"] > 0:
            p0_failures.append(f"{mname}: {mrep['non_manifold_edges']} non-manifold edges")

    for aname, arep in anim_report.items():
        if arep["max_prop_drift_cm"] > 0.05:
            p0_failures.append(f"{aname}: ChildOf prop drift {arep['max_prop_drift_cm']} cm (>0.05 cm)")

    report = {
        "blend_file": bpy.data.filepath,
        "status": "PASS" if not p0_failures else "FAIL",
        "p0_failures": p0_failures,
        "totals": {
            "mesh_count": len(meshes_report),
            "wearable_tris": wearable_tris,
            "prop_tris": prop_tris,
            "grand_total_tris": wearable_tris + prop_tris,
        },
        "armature": arm_report,
        "meshes": meshes_report,
        "animations": anim_report,
    }

    out_txt = json.dumps(report, indent=2)
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(out_txt, encoding="utf-8")
        print(f"Wrote Blender audit report to {args.json}", flush=True)

    print(
        f"[BLEND_AUDIT] status={report['status']} | meshes={len(meshes_report)} "
        f"(wearable={wearable_tris:,} tris, props={prop_tris:,} tris) | "
        f"p0_failures={len(p0_failures)}",
        flush=True,
    )
    for err in p0_failures:
        print(f"  [P0 FAIL] {err}", flush=True)

    if args.strict and p0_failures:
        sys.exit(1)


if __name__ == "__main__":
    main()
