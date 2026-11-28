"""Measure the archived and optionally corrected poses on the Kakodaemon draft FBX."""

import argparse
import importlib.util
import json
import math
from pathlib import Path
import sys

sys.dont_write_bytecode = True

import bpy
from mathutils import Quaternion, Vector
import numpy as np


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("repo", type=Path)
parser.add_argument("output", type=Path)
parser.add_argument("--corrections", type=Path)
args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
repo, output = args.repo.resolve(), args.output.resolve()
corrections = json.loads(args.corrections.read_text(encoding="utf-8")) if args.corrections else {}
probe_dir = repo / "art/pipeline-candidates/ASSET-KAKODAEMON-001/20261128-draft-rig-probe"
contract_dir = repo / "docs/art-pipeline/rig/tabletop-creature-contract-r3-review"
receipt = json.loads((probe_dir / "rig-probe.json").read_text(encoding="utf-8"))
contract_receipt = json.loads((contract_dir / "readback.json").read_text(encoding="utf-8"))
source = probe_dir / receipt["fbx"]["path"]

spec = importlib.util.spec_from_file_location("original_kakodaemon_probe", probe_dir / "reproduce/build_and_readback.py")
probe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)
sys.path.insert(0, str(repo / "tools/art/tabletop_metal"))
from rig_probe_common import pose

assert probe.digest(source) == receipt["fbx"]["sha256"]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(source), use_anim=False)
mesh, = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
arm, = [obj for obj in bpy.context.scene.objects if obj.type == "ARMATURE"]
hierarchy = {item.name: item.parent.name if item.parent else None for item in arm.data.bones}
assert hierarchy == receipt["hierarchy"]
assert len(mesh.data.polygons) == receipt["source"]["triangles"]

pose(arm, ())
rest = probe.points(mesh, evaluated=True)
assert len(rest) == receipt["source"]["vertices"]
pinned = rest[:, 2] <= probe.PIN_TOP
assert int(pinned.sum()) == receipt["pinned_vertices"], "Imported Z no longer selects the original pinned vertices"
rest_pinned = rest[pinned]
center = np.array(probe.BASE_CENTER, dtype=np.float64)
root = arm.matrix_world @ arm.data.bones["root"].head_local
assert np.linalg.norm(np.array(root[:2]) - center) <= 1e-6
radius_limit = contract_receipt["normalized"]["footprintRadiusUU"]
normalization = next(row for row in contract_receipt["normalized"]["cases"] if row["character"] == "Kakodaemon")
neutral_scale = normalization["sourceCoordinateToCentimetres"]

quaternions = {}
assert set(corrections) <= {"open-right", "lean"}, "Only the two overreaching poses may change"
for name, rotations in probe.POSES.items():
    pose(arm, rotations)
    for joint, axis, degrees in corrections.get(name, []):
        bone = arm.pose.bones[joint]
        world_basis = (arm.matrix_world @ bone.bone.matrix_local).to_3x3()
        local_axis = (world_basis.inverted() @ Vector(axis)).normalized()
        bone.rotation_quaternion = bone.rotation_quaternion @ Quaternion(local_axis, math.radians(degrees))
    quaternions[name] = {bone.name: bone.rotation_quaternion.copy() for bone in arm.pose.bones}

segments = [
    ("rest", "open-right"),
    ("rest", "open-left"),
    ("rest", "lean"),
    ("lean", "low-hold"),
    ("low-hold", "return-rest"),
]
steps = 32 if corrections else 16
wrist_indices = {side: data["index"] for side, data in receipt["wrist_surface_probes"].items()}
wrist_rest = {side: np.array(arm.matrix_world @ arm.data.bones[f"hand.{side}"].head_local) for side in wrist_indices}
head_rest = arm.matrix_world @ arm.data.bones["head"].head_local
if corrections:
    indices = np.empty(len(mesh.data.edges) * 2, dtype=np.int32)
    mesh.data.edges.foreach_get("vertices", indices)
    edge_start, edge_end = indices.reshape(-1, 2).T
    rest_lengths = np.linalg.norm(rest[edge_start] - rest[edge_end], axis=1)


def corrected_metrics(moved):
    lengths = np.linalg.norm(moved[edge_start] - moved[edge_end], axis=1)
    growth = lengths - rest_lengths
    return {
        "wrist_joint_motion_m": {
            side: float(np.linalg.norm(np.array(arm.matrix_world @ arm.pose.bones[f"hand.{side}"].head) - position))
            for side, position in wrist_rest.items()
        },
        "head_joint_motion_m": ((arm.matrix_world @ arm.pose.bones["head"].head) - head_rest).length,
        "upper_torso_world_m": list(arm.matrix_world @ arm.pose.bones["spine"].tail),
        "maximum_edge_growth_m": float(growth.max()),
        "edges_growing_over_2mm_and_25pct": int(((growth > 0.002) & (growth > 0.25 * rest_lengths)).sum()),
        "edges_over_2x_and_absolute_1mm": int(((lengths > 2 * rest_lengths) & (growth > 0.001)).sum()),
    }


results = {}
endpoint_radii = {}
for start, end in segments:
    samples = []
    for frame in range(steps + 1):
        fraction = frame / steps
        for bone in arm.pose.bones:
            bone.rotation_quaternion = quaternions[start][bone.name].slerp(quaternions[end][bone.name], fraction)
        moved = probe.points(mesh, evaluated=True)
        relative = moved[:, :2] - center
        distance_squared = np.einsum("ij,ij->i", relative, relative)
        outermost = int(distance_squared.argmax())
        radius = float(np.sqrt(distance_squared[outermost]))
        drift = float(np.linalg.norm(moved[pinned] - rest_pinned, axis=1).max())
        sample = {
            "sample": frame,
            "fraction": fraction,
            "radius_m": radius,
            "at_neutral_scale_uu": radius * neutral_scale,
            "radial_vertex": outermost,
            "radial_vertex_position_m": moved[outermost].tolist(),
            "pinned_drift_m": drift,
            "min_mobile_height_m": float(moved[~pinned, 2].min()),
            "min_mesh_height_m": float(moved[:, 2].min()),
            "wrist_surface_motion_m": {
                side: float(np.linalg.norm(moved[index] - rest[index]))
                for side, index in wrist_indices.items()
            },
        }
        if corrections:
            sample.update(corrected_metrics(moved))
        samples.append(sample)
    endpoint_radii[start] = samples[0]["radius_m"]
    endpoint_radii[end] = samples[-1]["radius_m"]
    label = f"{start} to {end}"
    results[label] = {
        "worst_radius": max(samples, key=lambda sample: sample["radius_m"]),
        "max_pinned_drift_m": max(sample["pinned_drift_m"] for sample in samples),
        "min_mobile_height_m": min(sample["min_mobile_height_m"] for sample in samples),
        "min_mesh_height_m": min(sample["min_mesh_height_m"] for sample in samples),
        "samples": samples,
    }
    print(label, results[label]["worst_radius"]["at_neutral_scale_uu"], flush=True)

endpoint_error = max(abs(value - receipt["trials"][name]["maximum_radial_extent_m"])
                     for name, value in endpoint_radii.items() if name not in corrections)
assert endpoint_error < 2e-6, "Archived endpoints that were left unchanged differ from their receipt"
worst_segment = max(results, key=lambda label: results[label]["worst_radius"]["radius_m"])
worst_radius = results[worst_segment]["worst_radius"]
max_drift = max(segment["max_pinned_drift_m"] for segment in results.values())
min_mobile_height = min(segment["min_mobile_height_m"] for segment in results.values())
return_error = float(np.linalg.norm(moved - rest, axis=1).max())
recommended_ceiling = (radius_limit - 0.001) / worst_radius["radius_m"]
report = {
    "asset": receipt["asset_id"],
    "blender": bpy.app.version_string,
    "source_fbx": source.relative_to(repo).as_posix(),
    "source_fbx_sha256": receipt["fbx"]["sha256"],
    "mesh_vertices": len(rest),
    "mesh_triangles": len(mesh.data.polygons),
    "pinned_vertices": int(pinned.sum()),
    "pinned_region_top_m": probe.PIN_TOP,
    "pedestal_top_estimate_m": probe.BASE_TOP_ESTIMATE,
    "radius_center_xy_m": list(probe.BASE_CENTER),
    "samples_including_shared_endpoints": len(segments) * (steps + 1),
    "method": f"Slerp at 1/{steps} intervals between checked bone-local endpoint rotations on the imported original draft FBX; measure evaluated full-mesh vertices around the root center. Reversing a segment traverses the same samples.",
    "neutral_scale_uu_per_m": neutral_scale,
    "radius_limit_uu": radius_limit,
    "worst_segment": worst_segment,
    "worst_radius": worst_radius,
    "sampled_limit_scale_uu_per_m_with_epsilon": recommended_ceiling,
    "sampled_limit_fraction_of_neutral_scale": recommended_ceiling / neutral_scale,
    "max_pinned_drift_m": max_drift,
    "min_mobile_height_m": min_mobile_height,
    "return_to_rest_max_drift_m": return_error,
    "max_endpoint_radius_difference_from_published_m": endpoint_error,
    "checks": {
        "pins_fixed_within_probe_limits": max_drift < 0.00001,
        "mobile_region_clear_of_pedestal_top_plane": min_mobile_height > probe.BASE_TOP_ESTIMATE,
        "return_to_neutral_within_probe_limits": return_error < 0.00001,
        "neutral_scale_fits_all_sampled_poses": worst_radius["at_neutral_scale_uu"] <= radius_limit,
    },
    "limitations": [
        "Draft proof only. Linear-time quaternion interpolation ignores future animation curves, combined gestures and actor movement.",
        "Fixed lower region and clearance from the pedestal-top plane measured. No face/face self-intersection tests or Unreal contacts.",
        "Sampled envelope leaves 0.001 UU numerical margin; final production clips need their own denser envelope and clearance check.",
    ],
    "endpoint_radii_m": endpoint_radii,
    "segments": results,
}
if corrections:
    def independent_gesture(side, still, samples):
        fields = ("wrist_joint_motion_m", "wrist_surface_motion_m")
        return all(
            samples[-1][field][side] > 0.02 and max(sample[field][still] for sample in samples) < 0.00001
            for field in fields
        )

    def torso_travel(samples):
        return math.dist(samples[0]["upper_torso_world_m"], samples[-1]["upper_torso_world_m"])

    all_samples = [sample for data in results.values() for sample in data["samples"]]
    report["pose_corrections"] = corrections
    report["production_eligible"] = False
    report["checks"].update({
        "right_gesture_preserves_independent_wrist_motion": independent_gesture(
            "R", "L", results["rest to open-right"]["samples"]
        ),
        "left_gesture_preserves_independent_wrist_motion": independent_gesture(
            "L", "R", results["rest to open-left"]["samples"]
        ),
        "active_torso": all(torso_travel(results[name]["samples"]) > 0.015
                            for name in ("rest to lean", "lean to low-hold")),
        "edge_stretch_within_archived_thresholds": all(
            not sample["edges_growing_over_2mm_and_25pct"] and not sample["edges_over_2x_and_absolute_1mm"]
            for sample in all_samples
        ),
    })
    report["mesh_edges"] = len(edge_start)
    report["max_edge_growth_m"] = max(sample["maximum_edge_growth_m"] for sample in all_samples)
    report["original_report"] = "docs/art-pipeline/rig/kakodaemon-draft-envelope/report.json"

output.mkdir(parents=True, exist_ok=True)
(output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
print(json.dumps({key: report[key] for key in ("worst_segment", "worst_radius", "sampled_limit_scale_uu_per_m_with_epsilon", "max_pinned_drift_m", "min_mobile_height_m", "checks")}), flush=True)
if corrections and not all(report["checks"].values()):
    raise RuntimeError("Corrected poses failed one or more draft checks. See the measured report.")
