"""Prepare the exact anchored region and a pedestal surface from the accepted draft FBX."""

import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys

import bpy
from mathutils import Matrix
import numpy as np


MOTION_RECEIPT = Path("docs/art-pipeline/rig/kakodaemon-draft-envelope/motion-fbx-readback.json")
PRESET = Path("blender/_tools/presets/UM_FBX_v1.json")
NATIVE_PIN_CEILING = 0.285
NATIVE_BASE_TOP_ESTIMATE = 0.07


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path, report):
    path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")


def coordinates(obj):
    values = np.empty(len(obj.data.vertices) * 3, dtype=np.float32)
    obj.data.vertices.foreach_get("co", values)
    transform = np.array(obj.matrix_world, dtype=np.float64)
    return values.reshape(-1, 3) @ transform[:3, :3].T + transform[:3, 3]


def triangles(mesh):
    mesh.calc_loop_triangles()
    indices = np.empty(len(mesh.loop_triangles) * 3, dtype=np.int32)
    mesh.loop_triangles.foreach_get("vertices", indices)
    return indices.reshape(-1, 3)


def imported(path, include_motion=False):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(path), use_anim=include_motion, anim_offset=0.0)
    scene = bpy.context.scene
    bpy.context.view_layer.update()
    mesh, = (obj for obj in scene.objects if obj.type == "MESH")
    return scene, mesh


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--draft-root", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    repo, draft_root, source, out = (path.resolve() for path in
                                    (args.repo, args.draft_root, args.source, args.out))
    assert bpy.app.background and not out.is_relative_to(repo)
    out.mkdir(parents=True, exist_ok=True)
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(repo / "tools/tripo-pipeline/blender"))
    from candidate_build import core

    receipt = read_json(repo / MOTION_RECEIPT)
    assert sha256(source) == receipt["export_sha256"]
    original = draft_root / receipt["source_file"]
    assert sha256(original) == receipt["source_sha256"]
    source_scene, source_mesh = imported(original)
    source_arm, = (obj for obj in source_scene.objects if obj.type == "ARMATURE")
    for bone in source_arm.pose.bones:
        bone.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()
    depsgraph = bpy.context.evaluated_depsgraph_get()
    source_z = coordinates(source_mesh)[:, 2]
    evaluated_z = coordinates(source_mesh.evaluated_get(depsgraph))[:, 2]
    anchor = evaluated_z <= NATIVE_PIN_CEILING
    assert np.array_equal(anchor, source_z <= NATIVE_PIN_CEILING)
    assert int(anchor.sum()) == receipt["pinned_vertices"]

    scene, body = imported(source, include_motion=True)
    arm, = (obj for obj in scene.objects if obj.type == "ARMATURE")
    first_frame, last_frame = tuple(map(int, arm.animation_data.action.frame_range))
    assert [first_frame, last_frame] == receipt["action_frame_range"]
    body_name = body.name
    # Match the validator's native vectors and reference transform before sampling.
    stock_rest_z = np.array([(body.matrix_world @ vertex.co).z for vertex in body.data.vertices])
    scene.frame_set(first_frame)
    rest = coordinates(body)
    assert len(rest) == len(source_z) == receipt["geometry_vertices"]
    mapped_z = (source_z - source_z.min()) * receipt["scale_uu_per_source_m"] / 100
    assert float(np.max(np.abs(rest[:, 2] - mapped_z))) < 1e-6
    body_height = float(np.ptp(rest[:, 2]))

    root_group = body.vertex_groups["root"].index
    full_root_weight = np.array([
        any(item.group == root_group and item.weight == 1.0 for item in vertex.groups)
        for vertex in body.data.vertices
    ])
    floor_limit = (float(rest[anchor, 2].max()) + float(rest[~anchor, 2].min())) / 2
    floor_band = (floor_limit - float(rest[full_root_weight, 2].min())) / body_height
    stock_floor_limit = float(stock_rest_z[full_root_weight].min()) + floor_band * float(np.ptp(stock_rest_z))
    anchor_from_spec = full_root_weight & (stock_rest_z <= stock_floor_limit)
    assert np.array_equal(anchor, anchor_from_spec)

    source_faces = triangles(body.data)
    base_faces = source_faces[np.all(source_z[source_faces] <= NATIVE_BASE_TOP_ESTIMATE, axis=1)]
    base_indices, inverse = np.unique(base_faces, return_inverse=True)
    compact_faces = inverse.reshape(-1, 3)
    source_base_points = rest[base_indices]
    assert len(base_faces) > 10000
    geometry = bpy.data.meshes.new("KakodaemonDraftPedestalSurface")
    geometry.from_pydata(source_base_points.tolist(), [], compact_faces.tolist())
    static_base = bpy.data.objects.new("SM_Kakodaemon_DraftPedestalSurface", geometry)
    scene.collection.objects.link(static_base)
    geometry.transform(Matrix.Scale(100.0, 4))
    preset = core.load_preset(repo / PRESET)
    pedestal = out / "SM_Kakodaemon_DraftPedestalSurface.fbx"
    reset_export_time = core.make_fbx_deterministic()
    try:
        core.export_fbx(scene, pedestal, [static_base], static_base, {"MESH"}, preset)
    finally:
        reset_export_time()

    _, imported_base = imported(pedestal)
    displacement = float(np.linalg.norm(coordinates(imported_base) - source_base_points,
                                       axis=1).max())
    assert displacement < 1e-7
    assert np.array_equal(triangles(imported_base.data), compact_faces)
    assert imported_base.animation_data is None and not imported_base.modifiers

    clip = "DraftAnchoredGesture"
    terminal_frame = last_frame - first_frame
    spec = {"hero": "Kakodaemon",
            "target": {"base_fbx": pedestal.as_posix(), "sk_fbx": source.as_posix()},
            "meshes": {"body": body_name}, "fps": receipt["fps"],
            "clips": {clip: {"frames": terminal_frame, "role": "oneshot", "contact": {
                "supports": {"root": {"pin_frames": [[0, terminal_frame]], "minimum_weight": 1.0,
                                      "floor_band_of_height": floor_band}}
            }}}}
    write_json(out / "clip-contact-spec.json", spec)
    negative = deepcopy(spec)
    right_gesture_frame = next(frame for frame, pose in receipt["pose_keys"] if pose == "open-right")
    negative["clips"][clip]["contact"]["supports"]["hand.R"] = {
        "pin_frames": [[right_gesture_frame-first_frame, right_gesture_frame-first_frame]],
        "minimum_weight": 0.95,
    }
    write_json(out / "clip-contact-spec-negative.json", negative)
    report = {
        "schema": "unmatched.kakodaemon-draft-stock-contact-input/1",
        "source_sha256": receipt["export_sha256"],
        "body": body_name,
        "native_frames": [first_frame, last_frame],
        "fps": receipt["fps"],
        "body_height_m": body_height,
        "body_includes_fused_pedestal": True,
        "anchors_identical_to_export_probe": True,
        "anchor_count": int(anchor_from_spec.sum()),
        "anchor_ceiling_m": floor_limit,
        "anchor_vertices_above_pedestal_cut": int((anchor & (source_z > NATIVE_BASE_TOP_ESTIMATE)).sum()),
        "all_frames_support_bone": "root",
        "negative": {"bone": "hand.R", "native_frame": right_gesture_frame,
                     "frame_index": right_gesture_frame-first_frame},
        "pedestal_surface": {
            "source_cut_ceiling_m": NATIVE_BASE_TOP_ESTIMATE,
            "note": "Exact subset of the fused source triangles; no cap was added at the cut.",
            "vertices": len(base_indices),
            "triangles": len(compact_faces),
            "sha256": sha256(pedestal),
            "topology_unchanged": True,
            "maximum_export_displacement_m": displacement,
        },
    }
    write_json(out / "prep-readback.json", report)
    print(json.dumps(report), flush=True)


if __name__ == "__main__":
    main()
