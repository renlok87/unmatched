"""Verify a reduced Kakodaemon from the reimported FBXs and original probe clip."""

import argparse
from collections import defaultdict
from hashlib import file_digest
import json
from pathlib import Path
import sys

import bmesh
import bpy
import numpy as np

ENVELOPE = Path("docs/art-pipeline/rig/kakodaemon-draft-envelope")
BODY_BUDGET = 45000
BASE_BUDGET = 2500
UU = 100
LIMIT = 33.6


def coordinates(obj):
    values = np.empty((len(obj.data.vertices), 3), dtype=np.float32)
    obj.data.vertices.foreach_get("co", values.ravel())
    matrix = np.asarray(obj.matrix_world, np.float64)
    return values @ matrix[:3, :3].T + matrix[:3, 3]


def load(path, animation):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(path), use_anim=animation, anim_offset=0)
    scene = bpy.context.scene
    (mesh,) = [obj for obj in scene.objects if obj.type == "MESH"]
    (arm,) = [obj for obj in scene.objects if obj.type == "ARMATURE"] or [None]
    return scene, arm, mesh


def sha(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def pose(scene, at):
    integer = int(at)
    scene.frame_set(integer, subframe=at - integer)


def rig_signature(arm):
    return {
        bone.name: bone.parent.name if bone.parent else None for bone in arm.data.bones
    }


def bone_points(arm, names):
    return np.array([arm.matrix_world @ arm.pose.bones[name].head for name in names])


def topology(mesh):
    mesh.data.calc_loop_triangles()
    triangles = np.empty((len(mesh.data.loop_triangles), 3), np.int32)
    mesh.data.loop_triangles.foreach_get("vertices", triangles.ravel())
    pairs = np.empty((len(mesh.data.edges), 2), np.int32)
    mesh.data.edges.foreach_get("vertices", pairs.ravel())
    return triangles, pairs


def mesh_parts(mesh):
    graph = bmesh.new()
    try:
        graph.from_mesh(mesh.data)
        boundary = sum(not edge.is_manifold for edge in graph.edges)
        remaining = set(graph.verts)
        sizes = []
        while remaining:
            todo = [remaining.pop()]
            size = 0
            while todo:
                vertex = todo.pop()
                size += 1
                for edge in vertex.link_edges:
                    neighbour = edge.other_vert(vertex)
                    if neighbour in remaining:
                        remaining.remove(neighbour)
                        todo.append(neighbour)
            sizes.append(size)
        return sorted(sizes, reverse=True), boundary
    finally:
        graph.free()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    repo, source, out = (arg.resolve() for arg in (args.repo, args.source, args.out))
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(repo / ENVELOPE))
    from check_joint_clearance import controls, joint_faces, scan_joint

    expected = json.loads((repo / ENVELOPE / "motion-fbx-readback.json").read_bytes())
    build = json.loads((out / "build-readback.json").read_bytes())
    assert sha(source) == expected["export_sha256"] == build["source_sha256"]
    for name, digest in build["files"].items():
        assert sha(out / name) == digest
    frames = np.arange(
        *[expected["action_frame_range"][0], expected["action_frame_range"][1] + 0.5],
        0.5
    ).tolist()
    assert len(frames) == expected["sample_count"]
    scene, arm, mesh = load(source, True)
    signature = rig_signature(arm)
    names = list(signature)
    mesh.hide_viewport = True
    captured = []
    for frame in frames:
        pose(scene, frame)
        captured.append(bone_points(arm, names))
    captured = np.asarray(captured)
    loaded_basis = np.array(
        [arm.matrix_world @ bone.head_local for bone in arm.data.bones]
    )
    controls()

    scene, _, pedestal = load(out / "SM_Kakodaemon_BudgetProbe_Base.fbx", False)
    pedestal_faces, _ = topology(pedestal)
    pedestal_points = coordinates(pedestal)
    base_min, base_top = pedestal_points[:, 2].min(), pedestal_points[:, 2].max()
    base_radius = np.linalg.norm(pedestal_points[:, :2], axis=1).max() * UU
    base_parts, base_nonmanifold = mesh_parts(pedestal)
    scene, arm, body = load(out / "SK_Kakodaemon_BudgetProbe.fbx", False)
    assert arm.animation_data is None or arm.animation_data.action is None
    assert rig_signature(arm) == signature
    skeletal_reference = coordinates(body)
    skeletal_faces, _ = topology(body)
    assert len(skeletal_faces) == build["body_triangles"]
    source_bind_bones = np.array(
        [arm.matrix_world @ arm.data.bones[name].head_local for name in names]
    )
    bind_error = float(
        np.linalg.norm(source_bind_bones - loaded_basis, axis=1).max() * UU
    )

    scene, arm, body = load(out / "AM_Kakodaemon_BudgetProbe.fbx", True)
    assert rig_signature(arm) == signature
    assert tuple(arm.animation_data.action.frame_range) == tuple(
        expected["action_frame_range"]
    )
    assert scene.render.fps / scene.render.fps_base == expected["fps"]
    faces, edges = topology(body)
    regions = joint_faces(body, faces)
    body_parts, nonmanifold = mesh_parts(body)
    neutral = coordinates(body)
    assert np.array_equal(faces, skeletal_faces) and np.array_equal(
        neutral, skeletal_reference
    )
    root = body.vertex_groups["root"].index
    pin = neutral[:, 2] <= build["anchor_ceiling_uu"] / UU
    assert sum(pin) == build["anchor_vertices"]
    basis = np.asarray(arm.matrix_world @ arm.data.bones["root"].head_local)
    min_seat = float((neutral[:, 2].min() - base_top) * UU)
    cap = abs(neutral[:, 2] - base_top) <= 0.000001
    assert (
        cap.any()
        and np.linalg.norm(neutral[cap, :2], axis=1).max() * UU < base_radius - 1.0
    )
    counts = [len(vertex.groups) for vertex in body.data.vertices]
    total_error = max(
        abs(sum(group.weight for group in vertex.groups) - 1)
        for vertex in body.data.vertices
    )
    assert all(
        [
            (v.groups[0].group, v.groups[0].weight) == (root, 1.0)
            for v in body.data.vertices
            if pin[v.index]
        ]
    )

    rest_edge = np.linalg.norm(neutral[edges[:, 0]] - neutral[edges[:, 1]], axis=1)
    h = np.ptp(neutral[:, 2])
    measured = []
    for index, frame in enumerate(frames):
        pose(scene, frame)
        evaluated = body.evaluated_get(bpy.context.evaluated_depsgraph_get())
        points = coordinates(evaluated)
        radial = max(
            base_radius,
            float(np.linalg.norm(points[:, :2] - basis[None, :2], axis=1).max() * UU),
        )
        edge_spans = points[edges[:, 0]] - points[edges[:, 1]]
        length = np.linalg.norm(edge_spans, axis=1)
        warn = ((length > 3 * rest_edge) & ((length - rest_edge) > 0.01 * h)).sum()
        min_span = np.abs(edge_spans).max(axis=0) + 0.000001
        joints = {}
        for name, ids in regions.items():
            candidates, crossing = scan_joint(points, faces, ids, min_span)
            joints[name] = {"bvh_pairs": candidates, "straddling_pairs": len(crossing)}
        measured.append(
            {
                "frame": frame,
                "radius_uu": radial,
                "anchored_drift_uu": float(
                    np.linalg.norm(points[pin] - neutral[pin], axis=1).max() * UU
                ),
                "max_bone_delta_uu": float(
                    np.linalg.norm(
                        bone_points(arm, names) - captured[index], axis=1
                    ).max()
                    * UU
                ),
                "edge_warnings": int(warn),
                "joint_intersections": joints,
            }
        )
    radius = max(row["radius_uu"] for row in measured)
    pins = max(row["anchored_drift_uu"] for row in measured)
    track_error = max(row["max_bone_delta_uu"] for row in measured)
    warnings = max(row["edge_warnings"] for row in measured)
    straddle = max(
        j["straddling_pairs"]
        for row in measured
        for j in row["joint_intersections"].values()
    )
    bvh_pairs = max(
        j["bvh_pairs"] for row in measured for j in row["joint_intersections"].values()
    )
    checks = {
        "triangle_budgets": len(faces) <= BODY_BUDGET
        and len(pedestal_faces) <= BASE_BUDGET,
        "closed_single_components": nonmanifold == base_nonmanifold == 0
        and len(body_parts) == len(base_parts) == 1,
        "contact": abs(min_seat) < 0.001
        and abs(base_min * UU) < 0.001
        and pins < 0.001,
        "game_radius": radius <= LIMIT,
        "weights": min(counts) > 0 and max(counts) <= 4 and total_error < 1e-6,
        "bones": bind_error < 0.001 and track_error < 0.001,
        "edge_stretch": warnings == 0,
        "joint_transitions": bvh_pairs == 0,
    }
    report = {
        "schema": "unmatched.kakodaemon-budget-probe/1",
        "source_sha256": build["source_sha256"],
        "files": build["files"],
        "checks": checks,
        "passed": all(checks.values()),
        "samples": measured,
        "body_triangles": len(faces),
        "base_triangles": len(pedestal_faces),
        "base_radius_uu": base_radius,
        "body_components": body_parts,
        "base_components": base_parts,
        "anchored_vertices": int(pin.sum()),
        "cap_vertices_on_contact_plane": int(cap.sum()),
        "min_seat_gap_uu": min_seat,
        "base_top_uu": float(base_top * UU),
        "maximum_influences": max(counts),
        "weights_max_error": total_error,
        "bind_bone_drift_uu": bind_error,
        "motion_bone_drift_uu": track_error,
        "maximum_radius_uu": radius,
        "maximum_anchor_drift_uu": pins,
        "maximum_edge_warnings": warnings,
        "maximum_joint_raw_pairs": bvh_pairs,
        "maximum_joint_straddles": straddle,
    }
    (out / "budget-verify.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    print(
        json.dumps({key: val for key, val in report.items() if key != "samples"}),
        flush=True,
    )


if __name__ == "__main__":
    main()
