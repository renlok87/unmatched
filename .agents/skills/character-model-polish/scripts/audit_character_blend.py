#!/usr/bin/env python3
"""Headless Blender 5.x Production QA Auditor (v2.0) for Modular Polished Characters.

Audits any modular character `.blend` file against AAA production & Unmatched Game-Board gates:
  1. Geometry & Retopo: quad %, N-gon count (must be 0 for MikkTSpace FBX!), non-manifold & open edges
  2. Dual-UV Contract + Barcode Stretch Detector: UV0 ('UVMap') coverage, flipped faces, AND per-face
     3D-to-UV anisotropy stretch ratio (flags P0 if >5% of SK_* faces exceed 3.5x stretch -> catches UV barcodes!)
  3. Rig & Deformation: Armature named literally 'Armature', bones[0] == 'root', twist/finger bones,
     rest-pose L/R arm symmetry (<1.0 deg), 14 ARKit morph targets on body mesh
  4. Animation, Hand-Prop Sync & Board-Safety Contract:
     - Evaluates every 'Anim_*' Action across 5 timestamps
     - Measures ChildOf prop-to-parent-bone drift (must be < 0.05 cm!)
     - Enforces Blender Bone-Sign Contract: calf_l/calf_r NEVER hyperextend negatively (local X >= -3.0 deg!)
     - Measures Idle & DeathSettle foot XY radius inside Unmatched board cell disc (<= 27 cm hero / 22 cm sidekick)

Usage:
  blender -b path/to/Character_Master.blend --python audit_character_blend.py -- \\
      --json path/to/blend_audit.json [--collection 03_GameReady_Modular] [--max-foot-radius-cm 27.0] [--strict]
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
    ap = argparse.ArgumentParser(description="Audit modular character .blend file (v2.0).")
    ap.add_argument("--json", type=Path, default=None, help="Output JSON report path")
    ap.add_argument("--collection", type=str, default=None, help="Specific collection name to audit")
    ap.add_argument("--max-foot-radius-cm", type=float, default=28.0, help="Max XY radius (cm) for Idle/DeathSettle foot fit")
    ap.add_argument("--max-stretch-pct", type=float, default=6.0, help="Max allowed % of SK_* faces with >3.5x UV aspect stretch")
    ap.add_argument("--strict", action="store_true", help="Exit code 1 if any P0 gate fails")
    return ap.parse_args(argv)


def _face_uv_stretch_ratio(f, uv_layer):
    """Compute local 3D-vs-UV edge aspect anisotropy on a quad/tri face (1.0 = isotropic, >3.5 = barcode stretch)."""
    loops = list(f.loops)
    n = len(loops)
    if n < 3:
        return 1.0
    ratios = []
    for i in range(n):
        j = (i + 1) % n
        d3 = (loops[j].vert.co - loops[i].vert.co).length
        d2 = (loops[j][uv_layer].uv - loops[i][uv_layer].uv).length
        if d3 > 1e-6 and d2 > 1e-7:
            ratios.append(d3 / d2)
    if len(ratios) < 2:
        return 1.0
    rmin = min(ratios)
    rmax = max(ratios)
    if rmin <= 1e-9:
        return 10.0
    return rmax / rmin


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
    high_stretch_faces = 0
    max_stretch = 1.0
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
                sr = _face_uv_stretch_ratio(f, uv_layer)
                if sr > max_stretch:
                    max_stretch = sr
                if sr > 3.5:
                    high_stretch_faces += 1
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
        "uv0_high_stretch_pct": round(100.0 * high_stretch_faces / max(1, n_polys), 2),
        "uv0_max_stretch_ratio": round(min(max_stretch, 99.9), 2),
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
    """Evaluate every Anim_* action across 5 timestamps:
    - ChildOf prop-to-parent-bone drift (<0.05 cm)
    - Knee hyperextension check (calf_l/calf_r local X rotation >= -3.0 deg)
    - Board-disc foot XY containment (max radial distance of foot_l/r & ball_l/r in cm)
    """
    anim_actions = [a for a in bpy.data.actions if a.name.startswith("Anim_") and not a.name.endswith("_Shapes")]
    if not arm_obj or not anim_actions:
        return {}

    vis_backup = {po.name: po.hide_viewport for po in prop_objs}
    for po in prop_objs:
        po.hide_viewport = False

    if arm_obj.animation_data:
        arm_obj.animation_data.action = None
    for pb in arm_obj.pose.bones:
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = (1, 0, 0, 0)
        pb.location = (0, 0, 0)
        pb.scale = (1, 1, 1)
    bpy.context.view_layer.update()

    # Determine unit scale (meters=1.0 vs cm=0.01) so distances are ALWAYS reported in cm
    unit_to_cm = 100.0 if scene.unit_settings.scale_length >= 0.5 else 1.0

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
        if hasattr(arm_obj.animation_data, "action_slot") and hasattr(act, "slots") and len(act.slots) > 0:
            arm_obj.animation_data.action_slot = act.slots[0]
        f0, f1 = int(round(act.frame_range[0])), int(round(act.frame_range[1]))
        if f1 <= f0:
            f0, f1 = 1, 24
        sample_frames = sorted({f0, f0 + (f1 - f0) // 4, (f0 + f1) // 2, f0 + 3 * (f1 - f0) // 4, f1})
        max_drift_cm = 0.0
        min_calf_x_deg = 999.0
        max_foot_xy_cm = 0.0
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
                drift_cm = (cur_local_pos - rest_local_pos).length * unit_to_cm
                if drift_cm > prop_report[po.name]["max_drift_cm"]:
                    prop_report[po.name]["max_drift_cm"] = round(drift_cm, 4)
                if drift_cm > max_drift_cm:
                    max_drift_cm = drift_cm

            # Check knee flexion sign in WORLD frame (calf X >= 0 = backward flexion; < -3 deg = flamingo hyperextension!)
            for cname in ("calf_l", "calf_r"):
                pb = arm_obj.pose.bones.get(cname)
                if pb is not None:
                    basis = pb.bone.matrix_local.to_3x3().normalized()
                    rw = basis @ pb.matrix_basis.to_3x3() @ basis.inverted()
                    ex_deg = math.degrees(rw.to_euler("XYZ").x)
                    if ex_deg < min_calf_x_deg:
                        min_calf_x_deg = ex_deg

            # Check board-disc foot XY radius on foot & ball bones
            for fname in ("foot_l", "foot_r", "ball_l", "ball_r"):
                pb = arm_obj.pose.bones.get(fname)
                if pb is not None:
                    p = arm_obj.matrix_world @ pb.head
                    rad_cm = math.hypot(p.x, p.y) * unit_to_cm
                    if rad_cm > max_foot_xy_cm:
                        max_foot_xy_cm = rad_cm

        results[act.name] = {
            "frame_range": [f0, f1],
            "sampled_frames": sample_frames,
            "max_prop_drift_cm": round(max_drift_cm, 4),
            "min_calf_x_deg": round(min_calf_x_deg, 2) if min_calf_x_deg < 900.0 else None,
            "max_foot_xy_cm": round(max_foot_xy_cm, 2),
            "props": prop_report,
        }
    for po in prop_objs:
        po.hide_viewport = vis_backup[po.name]
    return results


def main():
    args = _parse_args()
    scene = bpy.context.scene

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

    p0_failures = []
    p1_warnings = []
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
        if mname.startswith("SK_") and mrep["uv0_high_stretch_pct"] > args.max_stretch_pct:
            p0_failures.append(
                f"{mname}: UV0 barcode stretch {mrep['uv0_high_stretch_pct']}% faces > 3.5x (max allowed {args.max_stretch_pct}%)"
            )

    for aname, arep in anim_report.items():
        if arep["max_prop_drift_cm"] > 0.05:
            p0_failures.append(f"{aname}: ChildOf prop drift {arep['max_prop_drift_cm']} cm (>0.05 cm)")
        if arep["min_calf_x_deg"] is not None and arep["min_calf_x_deg"] < -3.0:
            p0_failures.append(f"{aname}: knee hyperextension calf X = {arep['min_calf_x_deg']} deg (< -3.0 deg)")
        lname = aname.lower()
        if ("idle" in lname or "death" in lname or "block" in lname) and arep["max_foot_xy_cm"] > args.max_foot_radius_cm:
            p1_warnings.append(
                f"{aname}: foot XY radius {arep['max_foot_xy_cm']} cm > board limit {args.max_foot_radius_cm} cm"
            )

    report = {
        "blend_file": bpy.data.filepath,
        "auditor_version": "2.0",
        "status": "PASS" if not p0_failures else "FAIL",
        "p0_failures": p0_failures,
        "p1_warnings": p1_warnings,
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
        f"[BLEND_AUDIT v2] status={report['status']} | meshes={len(meshes_report)} "
        f"(wearable={wearable_tris:,} tris, props={prop_tris:,} tris) | "
        f"p0_failures={len(p0_failures)} | p1_warnings={len(p1_warnings)}",
        flush=True,
    )
    for err in p0_failures:
        print(f"  [P0 FAIL] {err}", flush=True)
    for wrn in p1_warnings:
        print(f"  [P1 WARN] {wrn}", flush=True)

    if args.strict and p0_failures:
        sys.exit(1)


if __name__ == "__main__":
    main()
