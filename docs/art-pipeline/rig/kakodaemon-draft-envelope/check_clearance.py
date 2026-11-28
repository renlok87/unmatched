"""Check selected non-adjacent Kakodaemon surfaces through the corrected draft poses."""

import argparse
import importlib.util
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Quaternion, Vector
from mathutils.bvhtree import BVHTree
import numpy as np

WEIGHT_MIN = 0.95
SEGMENTS = (
    ("rest", "open-right"), ("rest", "open-left"), ("rest", "lean"),
    ("lean", "low-hold"), ("low-hold", "return-rest"),
)
PAIRS = (("R_distal", "body_core"), ("L_distal", "body_core"), ("R_distal", "L_distal"))


def load_module(path):
    spec = importlib.util.spec_from_file_location("draft_probe", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def bvh_test_controls():
    def triangle(points):
        return BVHTree.FromPolygons(points, [(0, 1, 2)], all_triangles=True)

    plane = triangle([(0, 0, 0), (1, 0, 0), (0, 1, 0)])
    crossing = triangle([(0.2, 0.2, -0.1), (0.3, 0.2, 0.1), (0.2, 0.4, 0.1)])
    disjoint = triangle([(0.7, 0.7, -0.1), (1.2, 0.7, 0.1), (0.7, 1.2, 0.1)])
    assert plane.overlap(crossing) == [(0, 0)]
    assert not plane.overlap(disjoint), "Overlapping bounds alone must not register as crossing triangles"


def patch_faces(mesh, faces):
    groups = {"R_distal": ("arm_lower.R", "hand.R"), "L_distal": ("arm_lower.L", "hand.L"),
              "body_core": ("root", "smoke", "spine", "head")}
    owners = {mesh.vertex_groups[name].index: part for part, names in groups.items() for name in names}
    weights = {part: np.zeros(len(mesh.data.vertices), dtype=np.float32) for part in groups}
    for vertex in mesh.data.vertices:
        for influence in vertex.groups:
            part = owners.get(influence.group)
            if part:
                weights[part][vertex.index] += influence.weight
    result = {part: np.flatnonzero((weight[faces] >= WEIGHT_MIN).all(axis=1)) for part, weight in weights.items()}
    assert all(len(indices) > 1000 for indices in result.values()), {part: len(ids) for part, ids in result.items()}
    return groups, result


def part_bounds(points, faces, face_ids):
    p0, p1, p2 = (points[faces[face_ids, axis]] for axis in range(3))
    lo = np.minimum(p0, np.minimum(p1, p2))
    hi = np.maximum(p0, np.maximum(p1, p2))
    return lo, hi, lo.min(axis=0), hi.max(axis=0)


def clipped_tree(points, faces, ids, bounds, lower, upper):
    lo, hi, _, _ = bounds
    candidates = ids[np.flatnonzero(((lo <= upper) & (hi >= lower)).all(axis=1))]
    if not len(candidates):
        return None, candidates
    vertices, indices = np.unique(faces[candidates], return_inverse=True)
    triangles = indices.reshape(-1, 3)
    tree = BVHTree.FromPolygons(points[vertices].tolist(), triangles.tolist(), all_triangles=True)
    return tree, candidates


def pair_scan(points, faces, selections, bounds, first, second):
    a, b = bounds[first], bounds[second]
    lower = np.maximum(a[2], b[2])
    upper = np.minimum(a[3], b[3])
    gap = float(np.linalg.norm(np.maximum(0, lower - upper)))
    if gap > 0:
        return (), gap
    left, ids_left = clipped_tree(points, faces, selections[first], a, lower, upper)
    right, ids_right = clipped_tree(points, faces, selections[second], b, lower, upper)
    if left is None or right is None:
        return (), gap
    return sorted((int(ids_left[i]), int(ids_right[j])) for i, j in left.overlap(right)), gap


def sample_motion(mesh, arm, draft, stage_quaternions, faces, selections, steps):
    manifest = {}
    for start, end in SEGMENTS:
        samples = []
        for number in range(steps + 1):
            fraction = number / steps
            for bone in arm.pose.bones:
                bone.rotation_quaternion = stage_quaternions[start][bone.name].slerp(stage_quaternions[end][bone.name], fraction)
            points = draft.points(mesh, evaluated=True)
            bounds = {part: part_bounds(points, faces, ids) for part, ids in selections.items()}
            row = {"fraction": fraction, "pairs": {}}
            for first, second in PAIRS:
                crossings, bounds_gap = pair_scan(points, faces, selections, bounds, first, second)
                row["pairs"][f"{first} against {second}"] = {"triangle_pairs": crossings, "bounds_gap_m": bounds_gap}
            samples.append(row)
        label = f"{start} to {end}"
        manifest[label] = samples
        print(label, {pair: max(len(sample["pairs"][pair]["triangle_pairs"]) for sample in samples) for pair in samples[0]["pairs"]}, flush=True)
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    sys.dont_write_bytecode = True
    source_dir = args.repo / "art/pipeline-candidates/ASSET-KAKODAEMON-001/20261128-draft-rig-probe"
    evidence = args.repo / "docs/art-pipeline/rig/kakodaemon-draft-envelope"
    receipt = read(source_dir / "rig-probe.json")
    checked = read(evidence / "report-corrected.json")
    corrections = read(evidence / "pose-corrections.json")
    draft = load_module(source_dir / "reproduce/build_and_readback.py")
    sys.path.insert(0, str(args.repo / "tools/art/tabletop_metal"))
    from rig_probe_common import pose

    source = source_dir / receipt["fbx"]["path"]
    assert draft.digest(source) == receipt["fbx"]["sha256"] == checked["source_fbx_sha256"]
    assert corrections == checked["pose_corrections"]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(source), use_anim=False)
    bvh_test_controls()
    mesh, = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
    arm, = [obj for obj in bpy.context.scene.objects if obj.type == "ARMATURE"]
    assert len(mesh.data.vertices) == checked["mesh_vertices"]
    assert len(mesh.data.polygons) == checked["mesh_triangles"]
    faces = draft.topology(mesh)
    groups, selections = patch_faces(mesh, faces)
    print("PATCHES", {part: len(ids) for part, ids in selections.items()}, flush=True)

    report = {"schema": "unmatched.kakodaemon-draft-clearance/1", "blender": bpy.app.version_string,
              "source": source.relative_to(args.repo).as_posix(), "source_sha256": receipt["fbx"]["sha256"],
              "controls": {"triangle_crossing": True, "bounds_overlap_without_crossing": True},
              "patches": {part: {"bones": names, "triangles": len(selections[part])} for part, names in groups.items()},
              "vertex_bone_sum_minimum": WEIGHT_MIN,
              "scope": "Non-adjacent skin patches, direct triangle crossings at sampled times. Shoulder/elbow transition faces, containment without a crossing, full-mesh self-intersections, and unsampled instants are outside this probe."}
    for trial, adjustments in (("original", {}), ("corrected", corrections)):
        stages = {}
        for name, turns in draft.POSES.items():
            pose(arm, turns)
            for joint, axis, degrees in adjustments.get(name, []):
                bone = arm.pose.bones[joint]
                basis = (arm.matrix_world @ bone.bone.matrix_local).to_3x3()
                local_axis = (basis.inverted() @ Vector(axis)).normalized()
                bone.rotation_quaternion = bone.rotation_quaternion @ Quaternion(local_axis, math.radians(degrees))
            stages[name] = {bone.name: bone.rotation_quaternion.copy() for bone in arm.pose.bones}
        print(trial, flush=True)
        report[trial] = sample_motion(mesh, arm, draft, stages, faces, selections, steps=8)

    report["sample_count_per_trial"] = sum(len(samples) for samples in report["original"].values())
    report["maximum_intersecting_pairs_per_sample"] = {
        trial: {pair: max(len(sample["pairs"][pair]["triangle_pairs"]) for samples in report[trial].values() for sample in samples)
                for pair in report[trial]["rest to open-right"][0]["pairs"]}
        for trial in ("original", "corrected")
    }
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "surface-clearance.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    if any(report["maximum_intersecting_pairs_per_sample"]["corrected"].values()):
        raise RuntimeError("Corrected draft poses have intersecting surface patches. See surface-clearance.json.")


if __name__ == "__main__":
    main()
