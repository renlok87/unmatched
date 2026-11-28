"""Measure shoulder and elbow intersections on the reimported Kakodaemon draft."""

import argparse
from hashlib import file_digest
import json
from pathlib import Path
import sys

import bpy
from mathutils.bvhtree import BVHTree
import numpy as np

WEIGHT_FLOOR = 0.1
STRADDLE_FLOOR_M = 0.00001
JOINTS = {
    f"{joint}.{side}": (first, second)
    for side in ("L", "R")
    for joint, first, second in (
        (
            "shoulder",
            ("root", "smoke", "spine", "head"),
            (f"arm_upper.{side}", f"arm_lower.{side}", f"hand.{side}"),
        ),
        ("elbow", (f"arm_upper.{side}",), (f"arm_lower.{side}", f"hand.{side}")),
    )
}


def joint_faces(mesh, faces):
    groups = {group.name: group.index for group in mesh.vertex_groups}
    weights = np.zeros((len(mesh.data.vertices), len(groups)), np.float32)
    for vertex in mesh.data.vertices:
        for influence in vertex.groups:
            weights[vertex.index, influence.group] = influence.weight
    result = {}
    for joint, (first, second) in JOINTS.items():
        near = weights[:, [groups[name] for name in first]].sum(axis=1) >= WEIGHT_FLOOR
        far = weights[:, [groups[name] for name in second]].sum(axis=1) >= WEIGHT_FLOOR
        result[joint] = np.flatnonzero((near & far)[faces].any(axis=1))
        assert len(result[joint]) > 0, joint
    return result


def pair_ids(left_faces, right_faces, hits, triangles):
    if not len(hits):
        return np.empty((0, 2), np.int32)
    hits = np.asarray(hits, np.int32)
    left = left_faces[hits[:, 0]]
    right = right_faces[hits[:, 1]]
    same_vertex = (triangles[left, :, None] == triangles[right, None, :]).any(
        axis=(1, 2)
    )
    pairs = np.column_stack((left[~same_vertex], right[~same_vertex]))
    pairs.sort(axis=1)
    return np.unique(pairs, axis=0)


def plane_depth(triangles, against):
    normal = np.cross(against[:, 1] - against[:, 0], against[:, 2] - against[:, 0])
    length = np.linalg.norm(normal, axis=1)
    axes = np.divide(
        normal,
        length[:, None],
        out=np.zeros_like(normal),
        where=length[:, None] > 1e-12,
    )
    distances = np.einsum("ijk,ik->ij", triangles - against[:, :1, :], axes)
    return np.maximum(0, np.minimum(distances.max(axis=1), -distances.min(axis=1)))


def scan_joint(points, triangles, active, max_edge_span):
    patch = points[triangles[active]].reshape(-1, 3)
    lo, hi = patch.min(axis=0), patch.max(axis=0)
    # AABB padding by the maximum edge span guarantees that a triangle reaching the patch has a marked vertex.
    in_range = ((points >= lo - max_edge_span) & (points <= hi + max_edge_span)).all(
        axis=1
    )
    nearby = np.flatnonzero(in_range[triangles].any(axis=1))
    local_ids = np.searchsorted(nearby, active)
    assert np.array_equal(nearby[local_ids], active)
    vertices, faces = np.unique(triangles[nearby], return_inverse=True)
    faces = faces.reshape(-1, 3)
    coords = points[vertices].tolist()
    first = BVHTree.FromPolygons(coords, faces[local_ids].tolist(), all_triangles=True)
    second = BVHTree.FromPolygons(coords, faces.tolist(), all_triangles=True)
    pairs = pair_ids(active, nearby, first.overlap(second), triangles)
    left, right = (
        points[triangles[pairs[:, index]]].astype(np.float64) for index in range(2)
    )
    depth = np.minimum(plane_depth(left, right), plane_depth(right, left))
    selected = {
        tuple(int(v) for v in pair): float(d)
        for pair, d in zip(pairs, depth)
        if d > STRADDLE_FLOOR_M
    }
    return len(pairs), selected


def controls():
    points = np.asarray(
        [
            (0, 0, 0),
            (1, 0, 0),
            (0, 1, 0),
            (0.2, 0.2, -0.1),
            (0.3, 0.2, 0.1),
            (0.2, 0.4, 0.1),
            (0.7, 0.7, -0.1),
            (0.9, 0.7, 0.1),
            (0.7, 0.9, 0.1),
            (0.1, 0.1, -0.1),
            (0.2, 0.1, 0.1),
        ],
        dtype=np.float32,
    )
    faces = np.asarray([(0, 1, 2), (3, 4, 5), (6, 7, 8), (0, 9, 10)], np.int32)
    count, crossings = scan_joint(points, faces, np.array([0]), np.ones(3))
    assert count == 1 and set(crossings) == {(0, 1)} and crossings[(0, 1)] > 0.01


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--key-only", action="store_true")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :])

    with args.source.open("rb") as handle:
        digest = file_digest(handle, "sha256").hexdigest()
    archive = Path(__file__).resolve().parent
    receipt = json.loads((archive / "motion-fbx-readback.json").read_bytes())
    assert digest == receipt["export_sha256"], digest
    controls()

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(
        filepath=str(args.source.resolve()), use_anim=True, anim_offset=0.0
    )
    scene = bpy.context.scene
    (mesh,) = [obj for obj in scene.objects if obj.type == "MESH"]
    (armature,) = [obj for obj in scene.objects if obj.type == "ARMATURE"]
    assert len(mesh.data.vertices) == receipt["geometry_vertices"]
    assert len(mesh.data.polygons) == receipt["geometry_triangles"]
    assert all(poly.loop_total == 3 for poly in mesh.data.polygons)
    faces = np.empty((len(mesh.data.polygons), 3), np.int32)
    mesh.data.polygons.foreach_get("vertices", faces.ravel())
    patches = joint_faces(mesh, faces)
    print("Patches", {joint: len(ids) for joint, ids in patches.items()}, flush=True)

    first_frame, last_frame = receipt["action_frame_range"]
    assert tuple(armature.animation_data.action.frame_range) == (
        first_frame,
        last_frame,
    )
    assert scene.render.fps / scene.render.fps_base == receipt["fps"]
    scene.frame_set(int(first_frame))
    wrist_at_rest = {
        side: armature.matrix_world @ armature.pose.bones[f"hand.{side}"].head
        for side in ("L", "R")
    }
    motion = {}
    for frame, name in receipt["pose_keys"]:
        if name not in ("open-left", "open-right"):
            continue
        side = name.removeprefix("open-")[0].upper()
        scene.frame_set(frame)
        wrist = armature.matrix_world @ armature.pose.bones[f"hand.{side}"].head
        motion[side] = (wrist - wrist_at_rest[side]).length * 100
        assert (
            abs(motion[side] - receipt["gestures"][side]["active_endpoint_joint_uu"])
            < 0.0001
        )
    assert set(motion) == set(wrist_at_rest)
    frames = (
        [row[0] for row in receipt["pose_keys"]]
        if args.key_only
        else np.arange(first_frame, last_frame + 0.5, 0.5).tolist()
    )
    assert args.key_only or len(frames) == receipt["sample_count"]
    original = {}
    samples = []
    worst = {joint: [] for joint in patches}
    for frame in frames:
        whole_frame = int(frame)
        scene.frame_set(whole_frame, subframe=frame - whole_frame)
        posed = mesh.evaluated_get(bpy.context.evaluated_depsgraph_get())
        values = np.empty((len(posed.data.vertices), 3), np.float32)
        posed.data.vertices.foreach_get("co", values.ravel())
        matrix = np.asarray(posed.matrix_world, dtype=np.float32)
        points = values @ matrix[:3, :3].T + matrix[:3, 3]
        extents = np.max(
            [
                np.abs(points[faces[:, i]] - points[faces[:, (i + 1) % 3]]).max(axis=0)
                for i in range(3)
            ],
            axis=0,
        )
        checks = {}
        for joint, patch in patches.items():
            candidates, significant = scan_joint(
                points, faces, patch, extents + np.float32(0.000001)
            )
            if frame == first_frame:
                original[joint] = set(significant)
            new = significant.keys() - original[joint]
            for pair in new:
                worst[joint].append((significant[pair] * 100, frame, pair))
            checks[joint] = {
                "bvh_pairs": candidates,
                "straddling_pairs": len(significant),
                "new_straddling_pairs": len(new),
                "max_straddle_uu": max(significant.values(), default=0) * 100,
                "max_new_straddle_uu": max(
                    (significant[pair] for pair in new), default=0
                )
                * 100,
            }
        samples.append({"frame": frame, "joints": checks})
        if args.key_only or frame % 5 == 1 or frame == last_frame:
            print(
                frame,
                {joint: row["new_straddling_pairs"] for joint, row in checks.items()},
                flush=True,
            )
    report = {
        "schema": "unmatched.kakodaemon-draft-joint-clearance/1",
        "source": args.source.name,
        "source_sha256": digest,
        "blender": bpy.app.version_string,
        "vertices": len(mesh.data.vertices),
        "triangles": len(faces),
        "wrist_motion_at_gesture_uu": motion,
        "region_minimum_weights": WEIGHT_FLOOR,
        "minimum_two_plane_straddle_uu": STRADDLE_FLOOR_M * 100,
        "scope": "Triangle surface intersections where at least one triangle contains a vertex with at least 10% weight in each of the two joint groups. Compare the sampled positions against the first pose. Pairs sharing a vertex and overlaps below the two-plane threshold are excluded from straddling counts.",
        "patches": {
            joint: {"triangle_count": len(ids), "bone_groups": JOINTS[joint]}
            for joint, ids in patches.items()
        },
        "sample_count": len(samples),
        "summary": {
            joint: {
                "rest_straddling_pairs": len(original[joint]),
                "maximum_bvh_pairs": max(
                    row["joints"][joint]["bvh_pairs"] for row in samples
                ),
                "maximum_straddling_pairs": max(
                    row["joints"][joint]["straddling_pairs"] for row in samples
                ),
                "maximum_new_straddling_pairs": max(
                    row["joints"][joint]["new_straddling_pairs"] for row in samples
                ),
                "worst_new": [
                    {"depth_uu": depth, "frame": frame, "triangles": pair}
                    for depth, frame, pair in sorted(worst[joint], reverse=True)[:10]
                ],
            }
            for joint in patches
        },
        "samples": samples,
    }
    args.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("Saved", args.out, flush=True)


if __name__ == "__main__":
    main()
