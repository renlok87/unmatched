"""Exercise stock UM_FBX_v1 animated export on the validated tabletop draft motions."""

import argparse
import hashlib
import json
from pathlib import Path
import sys

import bpy
from mathutils import Matrix
import numpy as np

RIG = Path("docs/art-pipeline/rig")
PRESET = Path("blender/_tools/presets/UM_FBX_v1.json")
OVERLAY = RIG / "tabletop-creature-contract-r3-review/overlay-rig-contract.json"
SKELETON = "UM_TABLETOP_QUADRUPED_18_DRAFT_v1"
LIMIT = 33.6
CHECK_FRAMES = {0, 30, 60, 61, 113, 160, 162, 176, 177, 196, 199, 236}
CASES = {
    "Wolf": (RIG / "wolf-draft-envelope/motion-readback.json",
             "art/pipeline-candidates/ASSET-WOLF-001/20261128-draft-rig-probe/SK_Wolf_1bInCellProbe.fbx"),
    "TheJackalope": (RIG / "jackalope-draft-envelope/motion-readback.json",
                     "art/pipeline-candidates/ASSET-THE-JACKALOPE-001/20261128-draft-hind-clearance/rig/SK_TheJackalope_1bInCellProbe.fbx"),
}


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def load(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(path), use_anim=True, anim_offset=0.0)
    scene = bpy.context.scene
    arm, = [obj for obj in scene.objects if obj.type == "ARMATURE"]
    meshes = sorted((obj for obj in scene.objects if obj.type == "MESH"), key=lambda obj: obj.name)
    assert len(meshes) == 2
    action = arm.animation_data.action
    start, end = map(round, action.frame_range)
    assert end - start == 59, action.frame_range
    return scene, arm, meshes, start


def points(meshes):
    graph = bpy.context.evaluated_depsgraph_get()
    blocks = []
    for mesh in meshes:
        obj = mesh.evaluated_get(graph)
        coords = np.empty(len(obj.data.vertices) * 3, dtype=np.float32)
        obj.data.vertices.foreach_get("co", coords)
        matrix = np.asarray(obj.matrix_world, dtype=np.float64)
        blocks.append(coords.reshape(-1, 3) @ matrix[:3, :3].T + matrix[:3, 3])
    return np.concatenate(blocks)


def capture(scene, arm, meshes, start, convert, capture_motion=False):
    source_rest_inverse = {bone.name: (arm.matrix_world @ bone.matrix_local).inverted() for bone in arm.data.bones}
    matrix = np.asarray(convert, dtype=np.float64)
    motion = []
    radii = []
    landmark_shapes = {}
    roots = []
    for sample in range(237):
        frame, quarter = divmod(sample, 4)
        scene.frame_set(start + frame, subframe=quarter / 4)
        vertices = points(meshes) @ matrix[:3, :3].T + matrix[:3, 3]
        radii.append(float(np.linalg.norm(vertices[:, :2], axis=1).max()))
        pose_root = arm.matrix_world @ arm.pose.bones["root"].head
        roots.append(tuple(convert @ pose_root))
        if sample in CHECK_FRAMES:
            landmark_shapes[sample] = vertices
        if capture_motion and quarter == 0:
            motion.append({bone.name: arm.matrix_world @ bone.matrix @ source_rest_inverse[bone.name]
                           for bone in arm.pose.bones})
    return radii, landmark_shapes, roots, motion


def rekey(scene, arm, motions, convert):
    arm.animation_data_clear()
    rest = {bone.name: bone.matrix_local.copy() for bone in arm.data.bones}
    inv = convert.inverted()
    last_rotation = {}
    scene.frame_start, scene.frame_end = 1, len(motions)
    for frame, source in enumerate(motions, start=1):
        target = {name: convert @ delta @ inv @ rest[name] for name, delta in source.items()}
        for pose in arm.pose.bones:
            bone = pose.bone
            parent = pose.parent
            options = {"parent_matrix": target[parent.name], "parent_matrix_local": rest[parent.name]} if parent else {}
            pose.rotation_mode = "QUATERNION"
            local = bone.convert_local_to_pose(target[pose.name], rest[pose.name], invert=True, **options)
            pose.location, rotation, pose.scale = local.decompose()
            if pose.name in last_rotation:
                rotation.make_compatible(last_rotation[pose.name])
            last_rotation[pose.name] = rotation.copy()
            pose.rotation_quaternion = rotation
            for field in ("location", "rotation_quaternion", "scale"):
                pose.keyframe_insert(field, frame=frame, group=pose.name)
    action = arm.animation_data.action
    slot = arm.animation_data.action_slot
    for layer in action.layers:
        for strip in layer.strips:
            for curve in strip.channelbag(slot).fcurves:
                for point in curve.keyframe_points:
                    point.interpolation = "LINEAR"
    scene.frame_set(1)


def uncouple_edit_bone_endpoints(armature):
    # The stock transform visits each edit bone once. Blender otherwise also
    # propagates edits through their shared endpoints, transforming joints twice.
    bpy.context.view_layer.objects.active = armature
    bpy.ops.object.mode_set(mode="EDIT")
    for bone in armature.data.edit_bones:
        bone.use_connect = False
    bpy.ops.object.mode_set(mode="OBJECT")


def process(character, repo, inputs, out, rig, preset, mesh_tools, animation):
    receipt_name, relative = CASES[character]
    receipt = read(repo / receipt_name)
    source = inputs / relative
    expected_hash = receipt.get("output_fbx_sha256") or receipt["corrected_fbx_sha256"]
    assert sha(source) == expected_hash and receipt["pass"], source
    scale = receipt["normalization"]["sourceCoordinateToCentimetres"] if character == "Wolf" else receipt["scale"]
    scene, arm, meshes, start = load(source)
    scene.frame_set(start)
    rest, source_topology = mesh_tools.geometry(meshes)
    center = mesh_tools.root_position(arm)
    center.z = float(rest[:, 2].min())
    yz_rotation = Matrix.Rotation(np.deg2rad(preset["export_space_rotation_z_degrees"]), 4, "Z")
    convert = Matrix.Scale(scale, 4) @ yz_rotation @ Matrix.Translation(-center)
    radii_before, shapes_before, _, motions = capture(scene, arm, meshes, start, convert, capture_motion=True)
    arm.animation_data_clear()
    scene.frame_set(start)
    uncouple_edit_bone_endpoints(arm)
    mesh_tools.move_to_export_frame(scene, arm, meshes, convert)
    arm.name = rig["armature_object"]["name"]
    rekey(scene, arm, motions, convert)
    fps = scene.render.fps / scene.render.fps_base
    fbx = out / f"AM_{character}_DraftMotionProbe.fbx"
    animation.export_clip(arm, meshes, fbx, preset)
    scene, arm, meshes, start = load(fbx)
    scene.frame_set(start)
    _, exported_topology = mesh_tools.geometry(meshes)
    radii, shapes, roots, _ = capture(scene, arm, meshes, start, Matrix.Scale(100.0, 4))
    deviations = {index: float(np.linalg.norm(shapes[index] - expected, axis=1).max())
                  for index, expected in shapes_before.items()}
    max_root_deviation = float(np.linalg.norm(np.asarray(roots), axis=1).max())
    result = {"character": character, "source": relative, "source_sha256": expected_hash,
              "motion_receipt": receipt_name.as_posix(), "output": fbx.name, "output_sha256": sha(fbx),
              "fixed_scale": scale, "fps": fps, "normalized_range": [start, start + 59],
              "samples": len(radii), "input_radius_uu": max(radii_before), "exported_radius_uu": max(radii),
              "max_radius_delta_uu": max(abs(a - b) for a, b in zip(radii_before, radii)),
              "max_root_offset_uu": max_root_deviation, "vertex_delta_at_samples_uu": deviations,
              "input_topology": source_topology, "exported_topology": exported_topology}
    print(json.dumps({key: result[key] for key in ("character", "input_radius_uu", "exported_radius_uu", "max_root_offset_uu", "max_radius_delta_uu", "vertex_delta_at_samples_uu")}), flush=True)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    repo, inputs, out = (path.resolve() for path in (args.repo, args.inputs, args.out))
    sys.dont_write_bytecode = True
    sys.path[:0] = [str(repo / path) for path in ("tools/tripo-pipeline/blender", "tools/tripo-pipeline/anim",
                                                 RIG / "tabletop-creature-export-probe-2026-11-28")]
    from candidate_build import core
    import clip_author
    import export_probe

    out.mkdir(parents=True, exist_ok=True)
    preset = core.load_preset(repo / PRESET)
    rig = read(repo / OVERLAY)["skeletons"][SKELETON]
    results = [process(character, repo, inputs, out, rig, preset, export_probe, clip_author) for character in CASES]
    report = {"schema": "unmatched.draft-tabletop-motion-um-fbx/1", "blender": bpy.app.version_string,
              "production_eligible": False, "preset": PRESET.as_posix(), "overlay": OVERLAY.as_posix(),
              "radius_limit_uu": LIMIT, "results": results}
    (out / "motion-export-report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
