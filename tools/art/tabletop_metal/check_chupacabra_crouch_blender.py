"""Probe two-foot IK and board clearance on the exported Chupacabra rig."""

import argparse
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Quaternion, Vector

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO / "tools/tripo-pipeline/anim"))
from clip_author import Poser
from build_chupacabra_rig_probe import surface_overlaps
from rig_probe_common import digest, import_geometry, mesh_points, render_trials, weight_readback

PACK = REPO / "art/pipeline-candidates/ASSET-CHUPACABRA-001/20261128-cast-rig-probe"
LOWER = ("leg_lower.L", "leg_lower.R")
FEET = ("foot.L", "foot.R")
PELVIS_TARGETS_UU = {
    "crouch": (1.05, 0.0, -2.35),
    "shift-left": (0.92, 0.72, -1.1),
    "shift-right": (0.92, -0.72, -1.1),
}
SAMPLE_COUNT = 25


def inputs():
    existing = json.loads((PACK / "rig-probe.json").read_bytes())
    spec = existing["candidateFbx"]
    body_fbx = PACK / spec["file"]
    base_fbx = REPO / existing["publishedBase"]["path"]
    if digest(body_fbx) != spec["sha256"] or digest(base_fbx) != existing["publishedBase"]["sha256"]:
        raise ValueError("Chupacabra body or base differs from its verified probe")
    return existing, body_fbx, base_fbx


def collision_faces(body, rest, weights):
    tail = {i for i, p in enumerate(rest)
            if p.x < -8.0 and sum(w for b, w in weights[i].items() if b.startswith("tail_")) >= 0.8}
    legs = {i for i, table in enumerate(weights)
            if sum(w for bone, w in table.items() if bone.startswith(("leg_", "foot."))) >= 0.8}
    groups = [
        [tuple(poly.vertices) for poly in body.data.polygons if all(i in mask for i in poly.vertices)]
        for mask in (tail, legs)
    ]
    if min(map(len, groups)) <= 100:
        raise ValueError("Insufficient distal tail or rear leg faces for the contact probe")
    return groups


def bone_matrix(arm, name):
    return arm.matrix_world @ arm.pose.bones[name].matrix


def armature_at(arm, solver, pelvis_uu):
    # The FBX encodes centimetre-valued bone data at an object scale of 1/100.
    shift = arm.matrix_world.to_3x3().inverted() @ (Vector(pelvis_uu) / 100.0)
    leg_weights = {side: 1.0 for side in ("L", "R")} if shift.length > 1e-8 else {}
    local_delta, _, _, info = solver.pose({}, shift, leg_weights, {}, {}, [])
    if any(not leg["reached"] for leg in info.values()):
        raise ValueError(f"Planted IK could not reach both rest ankles for {pelvis_uu}")
    for name in solver.names:
        rotation, position = solver.basis(name, local_delta, shift)
        bone = arm.pose.bones[name]
        bone.rotation_mode = "QUATERNION"
        bone.rotation_quaternion = rotation
        bone.location = position
    bpy.context.view_layer.update()


def measure(body, arm, solver, rest, weights, sole_indices, regions, cast):
    feet_rest = {name: bone_matrix(arm, name).copy() for name in FEET}
    knees_rest = {name: bone_matrix(arm, name).translation.copy() for name in LOWER}
    pelvis_rest = bone_matrix(arm, "hips").translation.copy()
    root_rest = bone_matrix(arm, "root").translation.copy()
    edges = [(a, b, (rest[a] - rest[b]).length) for a, b in
             (edge.vertices for edge in body.data.edges)]
    lowest_at_rest = min(point.z for point in rest)
    trials = {}
    for name, target in PELVIS_TARGETS_UU.items():
        samples = []
        for index in range(SAMPLE_COUNT):
            phase = math.pi * index / (SAMPLE_COUNT - 1)
            factor = math.sin(phase) ** 2
            armature_at(arm, solver, Vector(target) * factor)
            moved = mesh_points(body)
            drift = max((moved[i] - rest[i]).length for i in sole_indices)
            radius = max(math.hypot(p.x, p.y) for p in moved) * cast["fighterScale"]
            lowest = min(p.z for p in moved)
            root_drift = 100 * (bone_matrix(arm, "root").translation - root_rest).length
            pelvis = 100 * (bone_matrix(arm, "hips").translation - pelvis_rest)
            overlap = surface_overlaps(moved, regions)
            edge_growth = [(moved[a] - moved[b]).length - length for a, b, length in edges]
            worst_index = max(range(len(edges)), key=edge_growth.__getitem__)
            growth = edge_growth[worst_index]
            ankle_drift = max(
                100 * (bone_matrix(arm, side).translation - feet_rest[side].translation).length
                for side in FEET
            )
            foot_twist = max(
                math.degrees(bone_matrix(arm, side).to_quaternion().rotation_difference(
                    feet_rest[side].to_quaternion()).angle)
                for side in FEET
            )
            if drift > 0.001 or ankle_drift > 0.001 or foot_twist > 0.01 or root_drift > 0.001:
                raise ValueError(f"{name} pose {index} moved planted bones or soles")
            if radius > cast["boardLimitUU"] or lowest < lowest_at_rest - 0.001 or overlap:
                raise ValueError(f"{name} pose {index}: radius={radius:.6f}, bottom={lowest:.6f}, overlaps={overlap}")
            samples.append({
                "index": index,
                "pelvisDeltaUU": [round(v, 6) for v in pelvis],
                "maxSoleDriftUU": round(drift, 8),
                "maxAnkleDriftUU": round(ankle_drift, 8),
                "maxFootRotationDeg": round(foot_twist, 7),
                "rootDriftUU": round(root_drift, 8),
                "kneeMotionUU": {
                    side: round(100 * (bone_matrix(arm, side).translation - knees_rest[side]).length, 6)
                    for side in LOWER
                },
                "scaledRadiusUU": round(radius, 7),
                "lowestVertexUU": round(lowest, 6),
                "distalTailLegTriangleOverlaps": overlap,
                "maxEdgeGrowthUU": round(growth, 6),
                "mostStretchedEdgeIndex": worst_index,
                "edgesOver055UUGrowthAnd125PercentRestLength": sum(
                    delta > 0.55 and delta > 0.25 * length for delta, (_, _, length) in zip(edge_growth, edges)
                ),
            })
        peak = samples[SAMPLE_COUNT // 2]
        if min(peak["kneeMotionUU"].values()) <= 0.3:
            raise ValueError(f"{name} barely moved one of the knee joints")
        if (Vector(peak["pelvisDeltaUU"]) - Vector(target)).length > 0.001:
            raise ValueError(f"Actual pelvis displacement diverged in {name}")
        worst = max(samples, key=lambda sample: sample["maxEdgeGrowthUU"])
        a, b, length = edges[worst["mostStretchedEdgeIndex"]]
        trials[name] = {
            "worstStretch": {
                "sample": worst["index"],
                "vertices": [a, b],
                "restCoordinatesUU": [[round(v, 5) for v in rest[i]] for i in (a, b)],
                "dominantBones": [max(weights[i], key=weights[i].get) for i in (a, b)],
                "restLengthUU": round(length, 6),
                "growthUU": worst["maxEdgeGrowthUU"],
            },
            "peakControlSample": peak["index"],
            "maxSoleDriftUU": max(s["maxSoleDriftUU"] for s in samples),
            "peakScaledRadiusUU": max(s["scaledRadiusUU"] for s in samples),
            "samples": samples,
        }
    return trials


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--render", action="store_true")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    output = args.output.resolve()
    output.mkdir(parents=True)
    cast, body_fbx, base_fbx = inputs()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    body, arm = import_geometry(body_fbx)
    base, _ = import_geometry(base_fbx)
    rest = mesh_points(body)
    base_top = max(v.z for v in mesh_points(base))
    assert abs(base_top - 6) < 0.001
    assert len(body.data.polygons) == 45000 and len(arm.data.bones) == 19
    weights = weight_readback(body)
    sole_indices = [i for i, point in enumerate(rest) if point.z <= 6.4]
    assert len(sole_indices) == sum(cast["soleVertices"].values())
    assert all(weights[i] == {("foot.L" if rest[i].y > 0 else "foot.R"): 1.0} for i in sole_indices)
    regions = collision_faces(body, rest, weights)
    solver = Poser(arm, {})
    trials = measure(body, arm, solver, rest, weights, sole_indices, regions, cast)
    if args.render:
        render_trials(
            bpy.context.scene, arm, base, output,
            {"rest": (0.0, 0.0, 0.0), **PELVIS_TARGETS_UU},
            camera_axis=(0.70, -1.0, 0.18),
            apply_pose=lambda rig, shift: armature_at(rig, solver, shift),
        )
    report = {
        "status": "offline_ik_probe",
        "blender": bpy.app.version_string,
        "candidateFbxSHA256": cast["candidateFbx"]["sha256"],
        "pedestalSHA256": cast["publishedBase"]["sha256"],
        "fighterScale": cast["fighterScale"],
        "boardLimitUU": cast["boardLimitUU"],
        "soleVertices": len(sole_indices),
        "lowestRestVertexUU": round(min(point.z for point in rest), 6),
        "tailLegOverlapTriangleCounts": dict(zip(("distalTail", "legs"), map(len, regions))),
        "pelvisTargetsUU": PELVIS_TARGETS_UU,
        "trials": trials,
    }
    (output / "crouch-probe.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
