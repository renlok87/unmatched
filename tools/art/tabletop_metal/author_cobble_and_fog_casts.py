"""Articulate the three accepted Batch 09 casts and export their gameplay clips.

Run from any directory with Blender --background --python-exit-code 1
--python <this file> -- <output directory> [--render].
"""

import argparse
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Matrix, Vector
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(ROOT / "tools/tripo-pipeline/blender"))
from candidate_build import core, rig
from rig_probe_common import digest, import_geometry, mesh_points, point_to_segment, render_trials, smoothstep


SOURCE = ROOT / "docs/art-pipeline/evidence/tabletop-metal-miniatures-2026-11-27/batch-09/exports"
FPS = 24
IDENTITY = (0, 0, 0, 0, 0, 0, 0)
# Authored coordinates in UU, +X to the character's left and -Y forward.
# (chest height, neck height, (elbow, hand, outer radius) for each side).
LANDMARKS = {
    "Dracula": (27, 47, ((-8.0, 0.2, 39.0), (-12.6, -6.4, 38.2), 4.6),
                ((8.0, 0, 38.3), (10.8, -4.8, 32.8), 3.9)),
    "InvisibleMan": (27, 46.8, ((-8.8, -2.0, 36.4), (-7.2, -7.3, 36.0), 3.7),
                     ((8.4, -0.4, 33.3), (10.8, -3.0, 28.3), 3.4)),
    "SisterWife": (23, 37.5, ((-6.1, -1.3, 32.7), (-10.6, -4.9, 34.1), 3.4),
                   ((6.7, -1.8, 29.4), (10.3, -4.5, 27.8), 3.5)),
}
# Chest pitch, yaw, roll, head pitch, head yaw, right and left forearm pitch.
# These poses keep the cape, coat and gown supported by the original casting.
MOTIONS = {
    "Dracula": {
        "Idle": {16: (-2, 1, 0, -4, -4, -4, 2), 34: (-1, -2, 1, -2, 3, -1, -3), 56: IDENTITY},
        "LungeAttack": {3: (-5, -7, -2, 3, 7, -9, 5), 7: (10, 10, 3, 1, -8, 19, -8),
                        9: (7, 7, 3, 3, -4, 13, -6), 14: IDENTITY},
        "HitReact": {2: (-10, -9, -7, -6, 9, -15, 6), 5: (-5, -4, -3, -2, 4, -7, 3), 10: IDENTITY},
        "DeathSettle": {3: (-7, -3, -4, -5, -4, -8, 4), 13: (14, 3, -4, 10, -4, -9, -6),
                        18: (15, 3, -3, 13, -6, -11, -7), 21: (15, 3, -3, 13, -6, -11, -7)},
    },
    "InvisibleMan": {
        "Idle": {13: (1, -2, -2, 3, -9, 3, 0), 37: (-1, 2, 2, 1, 8, 0, -3), 56: IDENTITY},
        "LungeAttack": {3: (-4, -9, -3, 3, 8, -7, -8), 7: (10, 14, 5, 2, -10, 17, 7),
                        10: (6, 9, 3, 0, -7, 11, 4), 14: IDENTITY},
        "HitReact": {2: (-9, 12, 6, -8, -5, -9, -17), 5: (-4, 6, 2, -4, -2, -4, -8), 10: IDENTITY},
        "DeathSettle": {3: (-6, 7, 4, -4, -3, -6, -7), 12: (18, -6, 7, 12, 5, -15, -5),
                        18: (22, -7, 8, 16, 5, -17, -8), 21: (22, -7, 8, 16, 5, -17, -8)},
    },
    "SisterWife": {
        "Idle": {15: (1, 2, 2, 4, 3, -6, 2), 36: (-2, -2, -1, -3, -6, 4, -5), 56: IDENTITY},
        "LungeAttack": {3: (-4, -7, -4, -1, 6, -9, 5), 7: (10, 12, 5, 0, -9, 21, -7),
                        9: (7, 8, 4, 1, -6, 13, -3), 14: IDENTITY},
        "HitReact": {2: (-11, 9, 8, -6, -7, 7, -14), 5: (-5, 5, 4, -2, -4, 4, -8), 10: IDENTITY},
        "DeathSettle": {4: (-5, 7, 5, -8, -3, 7, -8), 13: (12, -4, -4, 11, 2, -12, -8),
                        18: (15, -4, -5, 14, 4, -15, -10), 21: (15, -4, -5, 14, 4, -15, -10)},
    },
}


def checked_file(directory, item):
    path = directory / item["file"]
    if digest(path) != item["sha256"]:
        raise ValueError(f"The cast source has changed: {path}")
    return path


def authored_mesh(obj, inverse_rotation):
    obj.data.transform(inverse_rotation @ obj.matrix_world)
    obj.parent = None
    obj.matrix_world = Matrix.Identity(4)


def make_skin(scene, body, key, landmarks=None, root_lock=None):
    waist, neck, right, left = landmarks or LANDMARKS[key]
    upright = [
        ("root", None, (0, 0, 0), (0, 0, 1)),
        ("chest", "root", (0, 1, waist), (0, 1, neck)),
        ("head", "chest", (0, 0, neck), (0, 0, neck + 4)),
    ]
    limbs = [("forearm_r", *right), ("forearm_l", *left)]
    bones = upright + [(name, "chest", elbow, hand) for name, elbow, hand, _ in limbs]
    profile = {"armature": {"object": "Armature", "bones": [
        [name, parent, [x / 100 for x in start], [x / 100 for x in end]] for name, parent, start, end in bones
    ]}}
    arm, _ = rig.make_armature(scene, profile)
    groups = {bone.name: body.vertex_groups.new(name=bone.name) for bone in arm.data.bones}
    segments = [(name, Vector(start), Vector(end), radius) for name, start, end, radius in limbs]
    for v in body.data.vertices:
        p = v.co * 100
        upper = smoothstep(waist - 15, waist + 9, p.z)
        if root_lock:
            upper *= 1 - root_lock(p)
        head = smoothstep(neck - 4, neck + 3.7, p.z)
        # Dracula's tall collar belongs to the cape. Taper the head movement
        # at the sides of the neck, leaving the crown fully attached.
        if key == "Dracula":
            head *= 1 - smoothstep(2.2, 4.3, abs(p.x)) * (1 - smoothstep(50, 53, p.z))
        weights = {"root": 1 - upper, "head": upper * head}
        remainder = upper - weights["head"]
        for name, elbow, hand, radius in segments:
            side = 1 if hand.x > 0 else -1
            locality = 1 - smoothstep(radius * .40, radius + 1.8, point_to_segment(p, elbow, hand))
            wristward = smoothstep(-1.8, 4.1, (p - elbow).dot((hand - elbow).normalized()))
            strength = locality * wristward * smoothstep(3.5, 6, side * p.x)
            weights[name] = remainder * strength
        weights["chest"] = 1 - sum(weights.values())
        for name, weight in weights.items():
            if weight > 1e-7:
                groups[name].add([v.index], weight, "REPLACE")
    modifier = body.modifiers.new("Cast skin", "ARMATURE")
    modifier.object = arm
    body.parent = arm
    return arm


def rotations(pose):
    pitch, yaw, roll, head_pitch, head_yaw, right, left = pose
    return {
        "chest": (pitch, roll, yaw),
        "head": (head_pitch, 0, head_yaw),
        "forearm_r": (right, 0, 0),
        "forearm_l": (left, 0, 0),
    }


def set_pose(arm, angles):
    for name, values in angles.items():
        bone = arm.pose.bones[name]
        basis = bone.bone.matrix_local.to_3x3().normalized()
        x, y, z = (math.radians(value) for value in values)
        rotation = Matrix.Rotation(z, 3, "Z") @ Matrix.Rotation(y, 3, "Y") @ Matrix.Rotation(x, 3, "X")
        bone.rotation_mode = "QUATERNION"
        bone.rotation_quaternion = (basis.inverted() @ rotation @ basis).to_quaternion()


def author(scene, arm, name, keys, pose_for=rotations):
    arm.animation_data_clear()
    scene.frame_start = 1
    scene.frame_end = max(keys) + 1
    for frame, angles in {0: IDENTITY, **keys}.items():
        set_pose(arm, pose_for(angles))
        for bone in arm.pose.bones:
            bone.rotation_mode = "QUATERNION"
            bone.keyframe_insert(data_path="rotation_quaternion", frame=frame + 1, group=bone.name)
    arm.animation_data.action.name = name
    scene.frame_set(1)


def sample(scene, body, rest, support, radius, edge_indices, samples_per_frame=1):
    max_radius = 0.0
    max_support_drift = 0.0
    min_height = float("inf")
    max_scale_p99 = 1.0
    max_displacement = 0.0
    a, b = edge_indices.T
    lengths = np.linalg.norm(rest[a] - rest[b], axis=1)
    valid = lengths > .2
    start = scene.frame_start * samples_per_frame
    end = scene.frame_end * samples_per_frame
    for sample_index in range(start, end + 1):
        frame, subframe = divmod(sample_index, samples_per_frame)
        scene.frame_set(frame, subframe=subframe / samples_per_frame)
        points = np.asarray(mesh_points(body))
        max_radius = max(max_radius, np.linalg.norm(points[:, :2], axis=1).max())
        drift = np.linalg.norm(points - rest, axis=1)
        if support.any():
            max_support_drift = max(max_support_drift, drift[support].max())
        max_displacement = max(max_displacement, drift.max())
        min_height = min(min_height, points[:, 2].min())
        scale = np.linalg.norm(points[a[valid]] - points[b[valid]], axis=1) / lengths[valid]
        max_scale_p99 = max(max_scale_p99, np.quantile(np.maximum(scale, 1 / scale), .99))
    if max_radius > radius or max_support_drift > .05 or (support.any() and min_height < rest[:, 2].min() - .05):
        raise ValueError(f"Cast motion escaped the support envelope: radius={max_radius:.3f}/{radius}, "
                         f"support drift={max_support_drift:.3f}, minimum Z={min_height:.3f}")
    if max_displacement < .5 or max_scale_p99 > 1.38:
        raise ValueError(f"Cast motion deformation invalid: displacement={max_displacement:.3f}, "
                         f"edge ratio P99={max_scale_p99:.3f}")
    return {
        "durationSeconds": (scene.frame_end - 1) / FPS,
        "maxRadiusUU": round(float(max_radius), 5),
        "plantedVertices": int(support.sum()),
        "supportDriftUU": round(float(max_support_drift), 5),
        "minZUU": round(float(min_height), 5),
        "maxDisplacementUU": round(float(max_displacement), 5),
        "edgeRatioP99": round(float(max_scale_p99), 5),
    }


def export_motion(scene, arm, body, preset, path):
    for obj in scene.objects:
        obj.select_set(obj in (arm, body))
    bpy.context.view_layer.objects.active = arm
    restore = core.make_fbx_deterministic()
    try:
        bpy.ops.export_scene.fbx(
            filepath=str(path), use_selection=True, object_types={"ARMATURE", "MESH"},
            apply_unit_scale=True, apply_scale_options=preset["apply_scale_options"],
            axis_forward=preset["axis_forward"], axis_up=preset["axis_up"], use_triangles=True,
            mesh_smooth_type=preset["mesh_smooth_type"], add_leaf_bones=False,
            primary_bone_axis=preset["primary_bone_axis"], secondary_bone_axis=preset["secondary_bone_axis"],
            bake_anim=True, bake_anim_use_all_bones=True, bake_anim_use_nla_strips=False,
            bake_anim_use_all_actions=False, bake_anim_force_startend_keying=True, bake_anim_simplify_factor=0,
            use_custom_props=False, path_mode="STRIP", embed_textures=False,
        )
    finally:
        restore()
    core.patch_fbx_units(path, preset["patch_fbx_unit_scale_to"])


def build(key, out, render, source=None, landmarks=None, clips=None, root_lock=None, *,
          radius_limit=None, samples_per_frame=1):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps = FPS
    preset = core.load_preset(ROOT / "blender/_tools/presets/UM_FBX_v1.json")
    rotation = core.export_rotation(preset)
    source = source or SOURCE / key
    contract = json.loads((source / "build-report.json").read_text(encoding="utf-8"))["ue_import_contract"]
    body, old_arm = import_geometry(checked_file(source, contract["body"]))
    base, _ = import_geometry(checked_file(source, contract["base"]))
    authored_mesh(body, rotation.inverted())
    authored_mesh(base, rotation.inverted())
    bpy.data.objects.remove(old_arm, do_unlink=True)
    body.modifiers.clear()
    body.vertex_groups.clear()
    arm = make_skin(scene, body, key, landmarks, root_lock)
    rest = np.asarray(mesh_points(body))
    support = rest[:, 2] < contract["base"]["top_uu"] + .25
    edges = np.array([tuple(edge.vertices) for edge in body.data.edges], dtype=int)

    reports = {}
    clips = clips or MOTIONS[key]
    radius = contract["base"]["diameter_uu"] / 2 if radius_limit is None else radius_limit
    for clip, keys in clips.items():
        author(scene, arm, clip, keys)
        print(f"Measuring {key} {clip}", flush=True)
        reports[clip] = sample(scene, body, rest, support, radius, edges, samples_per_frame)
    arm.animation_data_clear()
    set_pose(arm, rotations(IDENTITY))
    print(key, json.dumps(reports), flush=True)

    if render:
        trial_poses = {"rest": rotations(IDENTITY)}
        representative_frames = {"Idle": next(iter(clips["Idle"])), "LungeAttack": 7, "HitReact": 2, "DeathSettle": 18}
        for clip, keys in clips.items():
            trial_poses[clip] = rotations(keys[representative_frames[clip]])
        render_trials(scene, arm, base, out, trial_poses, camera_axis=(.32, -1, .22),
                      apply_pose=set_pose)
        set_pose(arm, rotations(IDENTITY))

    # Key in the authored frame before applying the same rigid export transform
    # to the rest bones and mesh. The stored local rotations then remain valid.
    actions = {}
    for clip, keys in clips.items():
        author(scene, arm, clip, keys)
        action = arm.animation_data.action
        actions[clip] = action, arm.animation_data.action_slot
    arm.animation_data.action = None
    set_pose(arm, rotations(IDENTITY))
    core.transform_for_fbx(scene, arm, (body,), Matrix.Scale(preset["temporary_data_scale"], 4) @ rotation)
    export = out / f"SK_{key}_TabletopMetal.fbx"
    restore = core.make_fbx_deterministic()
    try:
        core.export_fbx(scene, export, (arm, body), arm, {"ARMATURE", "MESH"}, preset)
    finally:
        restore()
    for clip, (action, slot) in actions.items():
        arm.animation_data.action = action
        arm.animation_data.action_slot = slot
        scene.frame_end = max(clips[clip]) + 1
        scene.frame_set(1)
        path = out / f"AM_{key}_{clip}.fbx"
        export_motion(scene, arm, body, preset, path)
        reports[clip]["sha256"] = digest(path)
    (out / "motion-report.json").write_text(json.dumps({
        "meshSourceSha256": contract["body"]["sha256"],
        "meshExportSha256": digest(export),
        "bones": {bone.name: bone.parent.name if bone.parent else None for bone in arm.data.bones},
        "clips": reports,
    }, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--render", action="store_true")
    parser.add_argument("--only", choices=LANDMARKS, action="append")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    for key in args.only or LANDMARKS:
        destination = args.output / key
        destination.mkdir(parents=True, exist_ok=True)
        build(key, destination, args.render)
