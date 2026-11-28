"""Fit and test a ten-bone anchored-spirit rig on the exact Kakodaemon draft GLB."""

import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
import sys

sys.dont_write_bytecode = True

import bpy
from mathutils import Vector
import numpy as np


SOURCE_HASH = "c3f8ba0568679a7f226d0eea102bbca504a3f1aaf6db1e8666b9b811b1d01cbb"
SOURCE_TRIANGLES = 1889326
PIN_TOP = 0.285
WEIGHT_QUANTA = 1024
BASE_CENTER = (-0.00721, 0.0)
BASE_TOP_ESTIMATE = 0.07
LIMBS = {
    "R": ((-.145, .046, .775), (-.276, -.037, .652), (-.226, -.193, .575), (-.170, -.249, .520)),
    "L": ((.107, .089, .775), (.226, .143, .657), (.293, .088, .540), (.314, .068, .421)),
}
BONE_DEFS = [
    ("root", None, (*BASE_CENTER, 0.0), (*BASE_CENTER, .112)),
    ("smoke", "root", (-.077, -.028, .285), (-.013, .094, .535)),
    ("spine", "smoke", (-.013, .094, .535), (-.016, .044, .784)),
    ("head", "spine", (-.016, .044, .784), (-.009, -.099, .935)),
]
for side, (shoulder, elbow, wrist, fingers) in LIMBS.items():
    upper, lower, hand = (f"{name}.{side}" for name in ("arm_upper", "arm_lower", "hand"))
    BONE_DEFS += [(upper, "spine", shoulder, elbow), (lower, upper, elbow, wrist), (hand, lower, wrist, fingers)]

POSES = {
    "rest": (),
    "open-right": (("arm_upper.R", (0, 0, 1), -12), ("arm_lower.R", (0, 0, 1), -8), ("hand.R", (1, 0, 0), -5)),
    "open-left": (("arm_upper.L", (0, 0, 1), -12), ("arm_lower.L", (1, 0, 0), 7), ("hand.L", (0, 1, 0), 5)),
    "lean": (("smoke", (0, 1, 0), 7), ("spine", (0, 1, 0), -6), ("head", (0, 0, 1), 9)),
    "low-hold": (("smoke", (1, 0, 0), 9), ("spine", (1, 0, 0), 9), ("head", (1, 0, 0), -7)),
    "return-rest": (),
}


def digest(path):
    with path.open("rb") as handle:
        return sha256(handle.read()).hexdigest()


def points(obj, evaluated=False):
    if evaluated:
        bpy.context.view_layer.update()
        obj = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = obj.data
    values = np.empty(len(mesh.vertices) * 3, dtype=np.float32)
    mesh.vertices.foreach_get("co", values)
    matrix = np.asarray(obj.matrix_world, dtype=np.float32)
    return values.reshape(-1, 3) @ matrix[:3, :3].T + matrix[:3, 3]


def topology(obj):
    indices = np.empty(len(obj.data.polygons) * 3, dtype=np.int32)
    obj.data.polygons.foreach_get("vertices", indices)
    return indices.reshape(-1, 3)


def smoothstep(start, end, value):
    ratio = np.clip((value - start) / (end - start), 0., 1.)
    return ratio * ratio * (3 - 2 * ratio)


def point_to_segment(points_array, a, b):
    span = b - a
    factor = np.clip((points_array - a) @ span / (span @ span), 0., 1.)
    return np.linalg.norm(points_array - a - factor[:, None] * span, axis=1)


def joint_progress(points_array, joints, band):
    a, b, c = joints
    before = (b - a) / np.linalg.norm(b - a)
    after = (c - b) / np.linalg.norm(c - b)
    direction = before + after
    direction /= np.linalg.norm(direction)
    return smoothstep(-band, band, (points_array - b) @ direction)


def build_weights(rest):
    x, y, z = rest.T
    mobile = smoothstep(PIN_TOP, .43, z)
    chest = smoothstep(.47, .68, z)
    neck_vertical = smoothstep(.785, .858, z)
    chin_front = (1. - smoothstep(-.146, -.077, y)) * smoothstep(.746, .826, z)
    head = np.maximum(neck_vertical, chin_front)
    trunk = np.column_stack((1. - mobile, mobile * (1. - chest),
                             mobile * chest * (1. - head), mobile * chest * head))
    hands = []
    arm_total = np.zeros(len(rest), dtype=np.float32)
    for side, joints in LIMBS.items():
        joints = np.asarray(joints, dtype=np.float32)
        nearest = np.minimum.reduce([point_to_segment(rest, a, b) for a, b in zip(joints, joints[1:])])
        lateral = smoothstep(.095, .175, x if side == "L" else -x)
        if side == "R":
            # Real draft sections separate this arm from the torso by depth at the fingers
            # and by lateral clearance at the elbow. Follow those gaps up to the shoulder.
            border = np.interp(z, (.49, .55, .58, .61, .64, .67, .70, .735),
                               (-.180, -.180, -.147, -.153, -.188, -.182, -.171, -.133))
            shoulder_band = .009 + .049 * smoothstep(.685, .729, z)
            outer = 1. - smoothstep(border - shoulder_band, border + shoulder_band, x)
            depth_gate = (1. - smoothstep(-.121, -.041, y)) * (1. - smoothstep(.615, .685, z))
            in_front = depth_gate * (1. - smoothstep(-.073, -.024, x))
            influence = np.maximum(outer, in_front) * smoothstep(.397, .450, z) * (1. - smoothstep(.719, .832, z))
        else:
            segment_weight = (1. - smoothstep(.052, .095, nearest)) * lateral
            influence = segment_weight * smoothstep(.368, .41, z) * (1. - smoothstep(.79, .86, z))
        elbow = joint_progress(rest, joints[:3], .035)
        wrist = joint_progress(rest, joints[1:], .021)
        arm_total += influence
        hands.append(np.column_stack((influence * (1. - elbow),
                                      influence * elbow * (1. - wrist),
                                      influence * elbow * wrist)))
    assert float(arm_total.max()) <= 1.00001
    weights = np.column_stack((trunk * (1. - arm_total[:, None]), *hands))
    # Keep the four strongest groups, with exact binary-fraction normalization.
    strongest = np.argpartition(weights, -4, axis=1)[:, -4:]
    kept = np.take_along_axis(weights, strongest, axis=1)
    kept /= kept.sum(axis=1, keepdims=True)
    quantized = np.rint(kept * WEIGHT_QUANTA).astype(np.int16)
    quantized[np.arange(len(kept)), kept.argmax(axis=1)] += WEIGHT_QUANTA - quantized.sum(axis=1)
    result = np.zeros(weights.shape, dtype=np.int16)
    np.put_along_axis(result, strongest, quantized, axis=1)
    assert (result.sum(axis=1) == WEIGHT_QUANTA).all() and (result >= 0).all()
    assert (result[rest[:, 2] <= PIN_TOP, 0] == WEIGHT_QUANTA).all()
    return result


def create_armature(mesh_obj, weights):
    arm = bpy.data.objects.new("Armature", bpy.data.armatures.new("Kakodaemon_AnchoredSpirit_Pilot"))
    bpy.context.scene.collection.objects.link(arm)
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = arm
    arm.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    for name, parent, head, tail in BONE_DEFS:
        bone = arm.data.edit_bones.new(name)
        bone.head = head
        bone.tail = tail
        if parent:
            bone.parent = arm.data.edit_bones[parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    preserved_world = mesh_obj.matrix_world.copy()
    mesh_obj.parent = arm
    mesh_obj.matrix_world = preserved_world
    for index, (name, _, _, _) in enumerate(BONE_DEFS):
        group = mesh_obj.vertex_groups.new(name=name)
        array = weights[:, index]
        members = np.flatnonzero(array)
        members = members[np.argsort(array[members], kind="stable")]
        grouped_weights = array[members]
        groups = np.split(members, np.flatnonzero(grouped_weights[1:] != grouped_weights[:-1]) + 1)
        for members in groups:
            group.add(members.tolist(), int(array[members[0]]) / WEIGHT_QUANTA, "REPLACE")
    mod = mesh_obj.modifiers.new("Ten-bone anchored spirit", "ARMATURE")
    mod.object = arm
    bpy.context.view_layer.update()
    return arm


def named_pins(indices, rest):
    region = rest[indices]
    groups = {
        "pedestal_left": (region[:, 0], np.argmax),
        "pedestal_right": (region[:, 0], np.argmin),
        "pedestal_front": (region[:, 1], np.argmin),
        "pedestal_back": (region[:, 1], np.argmax),
    }
    base_indices = np.flatnonzero(rest[:, 2] <= BASE_TOP_ESTIMATE)
    pins = {label: int(indices[select(values)]) for label, (values, select) in groups.items()}
    pins.update({
        "pedestal_front": int(base_indices[rest[base_indices, 1].argmin()]),
        "pedestal_back": int(base_indices[rest[base_indices, 1].argmax()]),
        "lower_curl": int(indices[region[:, 2].argmax()]),
    })
    return pins


def wrist_surface_points(rest, weights):
    labels = [name for name, _, _, _ in BONE_DEFS]
    result = {}
    for side in LIMBS:
        wrist = np.array(LIMBS[side][2])
        group = labels.index(f"hand.{side}")
        candidates = np.flatnonzero(weights[:, group] >= 0.60 * WEIGHT_QUANTA)
        result[side] = int(candidates[np.linalg.norm(rest[candidates] - wrist, axis=1).argmin()])
    return result


def point_records(rest, indices):
    return {key: {"index": index, "position_m": rest[index].tolist()} for key, index in indices.items()}


def imported_weights(obj, expected):
    names = [name for name, _, _, _ in BONE_DEFS]
    equivalents = {group.index: names.index(group.name) for group in obj.vertex_groups}
    maximum_error = 0.0
    max_sum_error = 0.0
    max_per_vertex = 0
    for vertex in obj.data.vertices:
        slots = vertex.groups
        max_per_vertex = max(max_per_vertex, len(slots))
        observed = {equivalents[slot.group]: slot.weight for slot in slots}
        max_sum_error = max(max_sum_error, abs(sum(observed.values()) - 1.))
        for i, weight in observed.items():
            maximum_error = max(maximum_error, abs(weight - expected[vertex.index, i] / WEIGHT_QUANTA))
    return {"max_influences": max_per_vertex, "maximum_weight_change": maximum_error,
            "maximum_unit_sum_error": max_sum_error}


def pilot_render(scene, output, mesh_obj, arm, pose_function):
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.render.resolution_x = 600
    scene.render.resolution_y = 710
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.display.render_aa = "8"
    shade = scene.display.shading
    shade.light = "STUDIO"
    shade.color_type = "SINGLE"
    shade.single_color = (0.71, 0.74, 0.79)
    shade.show_cavity = True
    shade.cavity_type = "BOTH"
    shade.show_shadows = True
    scene.world = bpy.data.worlds.new("Slate")
    scene.world.color = (.115, .154, .19)
    scene.view_settings.view_transform = "Standard"
    cam_data = bpy.data.cameras.new("Pose evidence")
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = 1.155
    cam = bpy.data.objects.new("Pose evidence", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam
    center = Vector((*BASE_CENTER, .50))
    views = {"front": (0., -1., .015), "left_three_quarter": (.75, -.90, .09)}
    outputs = []
    for view_name, direction in views.items():
        axis = Vector(direction).normalized()
        cam.location = center + 2.5 * axis
        cam.rotation_euler = (-axis).to_track_quat("-Z", "Y").to_euler()
        for name, rotations in POSES.items():
            if name == "return-rest" or (view_name == "left_three_quarter" and name not in {"rest", "open-left", "low-hold"}):
                continue
            pose_function(arm, rotations)
            target = output / f"{view_name}-{name}.png"
            scene.render.filepath = str(target)
            bpy.ops.render.render(write_still=True)
            outputs.append({"path": target.name, "sha256": digest(target), "view": view_name, "pose": name})
    return outputs


def trial_metrics(rest, moved, pins, moving_names, regions, edges, edge_rest, arm):
    delta = np.linalg.norm(moved - rest, axis=1)
    length = np.linalg.norm(moved[edges[:, 0]] - moved[edges[:, 1]], axis=1)
    edge_growth = length - edge_rest
    center = np.array(BASE_CENTER)
    radius = np.linalg.norm(moved[:, :2] - center, axis=1)
    wrists = {side: list(arm.matrix_world @ arm.pose.bones[f"hand.{side}"].head) for side in LIMBS}
    return {
        "fixed_region_maximum_drift_m": float(delta[regions["pinned"]].max()),
        "fixed_anchor_motion_m": {name: float(delta[index]) for name, index in pins.items()},
        "wrist_surface_motion_m": {name: float(delta[index]) for name, index in moving_names.items()},
        "arm_region_maximum_motion_m": {side: float(delta[regions[side]].max()) for side in LIMBS},
        "wrist_joint_world_m": wrists,
        "maximum_surface_motion_m": float(delta.max()),
        "maximum_radial_extent_m": float(radius.max()),
        "body_minimum_height_m": float(moved[~regions["pinned"], 2].min()),
        "whole_minimum_height_m": float(moved[:, 2].min()),
        "maximum_edge_growth_m": float(edge_growth.max()),
        "maximum_edge_growth_rest_midpoint_m": rest[edges[edge_growth.argmax()]].mean(axis=0).tolist(),
        "edges_growing_over_2mm_and_25pct": int(((edge_growth > .002) & (edge_growth > .25 * edge_rest)).sum()),
        "edges_over_2x_and_absolute_1mm": int(((length > 2 * edge_rest) & (edge_growth > .001)).sum()),
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--repo", type=Path, required=True)
    ap.add_argument("--source", type=Path, required=True)
    ap.add_argument("--output", type=Path, required=True)
    ap.add_argument("--render", action="store_true")
    args = ap.parse_args(sys.argv[sys.argv.index("--") + 1:])
    repo, source, output = args.repo.resolve(), args.source.resolve(), args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    sys.path.insert(0, str(repo / "tools/art/tabletop_metal"))
    from rig_probe_common import pose
    sys.path.insert(0, str(repo / "tools/tripo-pipeline/blender"))
    from candidate_build.core import make_fbx_deterministic

    assert digest(source) == SOURCE_HASH
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(source))
    mesh_obj, = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
    mesh_obj.name = "Kakodaemon_RawTripoDraft"
    rest = points(mesh_obj)
    vertex_count, triangles = len(rest), len(mesh_obj.data.polygons)
    assert triangles == SOURCE_TRIANGLES and 0 <= float(rest[:, 2].min()) < .00001
    original_faces = topology(mesh_obj)
    original_uv_layers = len(mesh_obj.data.uv_layers)
    weights = build_weights(rest)
    counts = np.bincount(weights.argmax(axis=1), minlength=len(BONE_DEFS))
    arm = create_armature(mesh_obj, weights)
    heads = {bone.name: tuple(arm.matrix_world @ bone.head_local) for bone in arm.data.bones}
    matrices = {bone.name: (arm.matrix_world @ bone.matrix_local).copy() for bone in arm.data.bones}
    print("Weighted draft", vertex_count, triangles, counts.tolist(), flush=True)

    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    mesh_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm
    fbx = output / "SK_Kakodaemon_AnchoredSpiritDraftProbe.fbx"
    restore = make_fbx_deterministic()
    try:
        bpy.ops.export_scene.fbx(filepath=str(fbx), use_selection=True, object_types={"ARMATURE", "MESH"},
                                 use_mesh_modifiers=False, add_leaf_bones=False, bake_anim=False,
                                 axis_forward="-Y", axis_up="Z", mesh_smooth_type="OFF")
    finally:
        restore()
    print("Exported", fbx.stat().st_size, digest(fbx), flush=True)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(fbx), use_anim=False)
    mesh_obj, = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
    arm, = [obj for obj in bpy.context.scene.objects if obj.type == "ARMATURE"]
    hierarchy = {bone.name: bone.parent.name if bone.parent else None for bone in arm.data.bones}
    topology_matches = np.array_equal(original_faces, topology(mesh_obj))
    imported_rest = points(mesh_obj, evaluated=True)
    expected_hierarchy = {name: parent for name, parent, _, _ in BONE_DEFS}
    assert hierarchy == expected_hierarchy and len(imported_rest) == vertex_count
    if not topology_matches:
        raise AssertionError("FBX changed ordered triangle vertex indices")
    drift = float(np.linalg.norm(rest - imported_rest, axis=1).max())
    joints = {bone.name: float((arm.matrix_world @ bone.head_local - Vector(heads[bone.name])).length)
              for bone in arm.data.bones}
    basis_drift = max(math.degrees(matrices[bone.name].col[i].to_3d().angle(
        (arm.matrix_world @ bone.matrix_local).col[i].to_3d()))
        for i in range(3) for bone in arm.data.bones)
    assert drift <= .00002, f"FBX changed neutral position by {drift:g} m"
    assert max(joints.values()) <= .00002 and basis_drift <= .05
    readback = imported_weights(mesh_obj, weights)
    assert readback["maximum_weight_change"] <= .00001 and readback["max_influences"] <= 4
    assert readback["maximum_unit_sum_error"] <= .00001
    print("Readback", drift, max(joints.values()), basis_drift, readback, flush=True)

    pinned = rest[:, 2] <= PIN_TOP
    indices = np.flatnonzero(pinned)
    pins = named_pins(indices, imported_rest)
    moving = wrist_surface_points(imported_rest, weights)
    regions = {"pinned": pinned, **{side: weights[:, [i for i, (_, _, _, _) in enumerate(BONE_DEFS)
                                                     if i >= 4 and BONE_DEFS[i][0].endswith(f".{side}")]].sum(axis=1) >= .99 * WEIGHT_QUANTA
                                   for side in LIMBS}}
    assert all(int(region.sum()) > 100 for region in regions.values())
    edge_buffer = np.empty(len(mesh_obj.data.edges) * 2, dtype=np.int32)
    mesh_obj.data.edges.foreach_get("vertices", edge_buffer)
    edges = edge_buffer.reshape(-1, 2)
    edge_rest = np.linalg.norm(imported_rest[edges[:, 0]] - imported_rest[edges[:, 1]], axis=1)
    pilot = {}
    for name, rotations in POSES.items():
        pose(arm, rotations)
        pilot[name] = trial_metrics(imported_rest, points(mesh_obj, evaluated=True), pins, moving, regions, edges, edge_rest, arm)
    for name, trial in pilot.items():
        trial["wrist_joint_motion_m"] = {side: math.dist(pilot["rest"]["wrist_joint_world_m"][side],
                                                        trial["wrist_joint_world_m"][side]) for side in LIMBS}

    def wrist_check(trial, moved, still):
        return (trial["wrist_joint_motion_m"][moved] > .02 and trial["wrist_surface_motion_m"][moved] > .02
                and trial["wrist_joint_motion_m"][still] < .00001 and trial["wrist_surface_motion_m"][still] < .00001
                and trial["arm_region_maximum_motion_m"][still] < .00001)

    thresholds = {
        "base_and_lower_curl_pinned": all(t["fixed_region_maximum_drift_m"] < .00001 for t in pilot.values()),
        "right_arm_independent": wrist_check(pilot["open-right"], "R", "L"),
        "left_arm_independent": wrist_check(pilot["open-left"], "L", "R"),
        "active_torso": pilot["lean"]["maximum_surface_motion_m"] > .015 and pilot["low-hold"]["maximum_surface_motion_m"] > .015,
        "valid_edge_deformation": all(not t["edges_growing_over_2mm_and_25pct"] and not t["edges_over_2x_and_absolute_1mm"] for t in pilot.values()),
        "above_pedestal": all(t["body_minimum_height_m"] > BASE_TOP_ESTIMATE for t in pilot.values()),
        "returns_to_rest": pilot["return-rest"]["maximum_surface_motion_m"] < .00001,
    }
    base_radius = float(np.linalg.norm(rest[rest[:, 2] <= BASE_TOP_ESTIMATE, :2] - np.array(BASE_CENTER), axis=1).max())
    receipt = {
        "schema": "unmatched.tabletop-anchored-draft-pilot/1",
        "asset_id": "ASSET-KAKODAEMON-001",
        "pilot_status": "pass" if all(thresholds.values()) else "fail",
        "engine": bpy.app.version_string,
        "source": {"path": source.relative_to(repo).as_posix(), "sha256": SOURCE_HASH,
                   "bytes": source.stat().st_size, "triangles": triangles, "vertices": vertex_count},
        "fbx": {"path": fbx.name, "sha256": digest(fbx), "bytes": fbx.stat().st_size,
                "contains_animation": False, "production_eligible": False},
        "hierarchy": hierarchy,
        "joint_positions_m": {name: {"head": head, "tail": tail} for name, _, head, tail in BONE_DEFS},
        "source_bounds_m": {"min": rest.min(axis=0).tolist(), "max": rest.max(axis=0).tolist()},
        "source_triangle_order_preserved": topology_matches,
        "source_uv_layers": original_uv_layers,
        "readback_uv_layers": len(mesh_obj.data.uv_layers),
        "max_reimported_rest_drift_m": drift,
        "reimported_joint_head_drift_m": joints,
        "max_local_axis_drift_degrees": basis_drift,
        "readback_weights": readback,
        "dominant_vertex_count": dict(zip(expected_hierarchy, map(int, counts))),
        "pinned_region_top_m": PIN_TOP,
        "pinned_vertices": len(indices),
        "pedestal_top_estimate_m": BASE_TOP_ESTIMATE,
        "measured_pedestal_radius_m": base_radius,
        "pin_probes": point_records(imported_rest, pins),
        "wrist_surface_probes": point_records(imported_rest, moving),
        "pose_rotations": POSES,
        "trials": pilot,
        "thresholds_passed": thresholds,
        "claims": {"art_accepted": False, "unreal_import_verified": False, "game_ready": False},
    }
    print("Trial results", thresholds, flush=True)
    if args.render:
        receipt["renders"] = pilot_render(bpy.context.scene, output, mesh_obj, arm, pose)
    (output / "rig-probe.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8", newline="\n")
    return int(not all(thresholds.values()))


if __name__ == "__main__":
    sys.exit(main())
