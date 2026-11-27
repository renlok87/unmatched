"""Rig the existing Chupacabra cast from the original segmented surface."""

import argparse
from collections import Counter
import json
import math
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(ROOT / "tools/tripo-pipeline/blender"))
from candidate_build import core
from rig_probe_common import (
    digest, import_geometry, joint_progress, mesh_points, pose, render_trials,
    smoothstep, topology, weight_readback,
)

EXPORTS = ROOT / "docs/art-pipeline/evidence/tabletop-metal-miniatures-2026-11-27/batch-05/exports/Chupacabra"
PRESET = ROOT / "blender/_tools/presets/UM_FBX_v1.json"
REGISTRY = ROOT / "unreal/Unmatched/Config/Heroes/S08HeroesV2.json"
BOARD_LIMIT_UU = 33.6
# Local refinement of the left thigh seam found by the planted-IK crouch probe.
HIP_REFINEMENT = {
    "centerUU": (-1.24, 4.9, 26.2),
    "falloffUU": (1.4, 3.6),
    "neighborMix": 0.82,
    "passes": 9,
}
# Joints are measured in the reimported cast's +X-facing axes, using UU.
UPPER = [(-1.8, 0.0, 27.9), (-0.1, 0.0, 34.2), (1.5624, -0.0485, 43.4080), (10.6, 0.0, 47.0)]
TAIL = [
    (-3.9425, -0.4803, 29.1251), (-9.0, -0.4648, 23.4035),
    (-15.0, 3.2789, 17.7985), (-19.55, 13.86, 11.62),
]
CHAINS = {
    "arm.L": ((1.9623, 3.8638, 39.8389), (.2595, 7.7582, 33.8747),
              (4.9863, 11.2166, 29.8816), (8.4, 12.8, 23.7)),
    "arm.R": ((3.6519, -4.7402, 40.0937), (2.2841, -8.7159, 34.0799),
              (6.6301, -11.6661, 30.1181), (10.0, -12.8, 23.7)),
    "leg.L": ((1.6679, 1.7907, 27.8973), (3.5111, 6.1007, 19.6366),
              (-2.5286, 6.1577, 12.4506), (5.8, 7.1, 6.6)),
    "leg.R": ((.7048, -3.2689, 28.9921), (3.5927, -5.9021, 19.6814),
              (-2.5456, -6.3385, 12.4302), (5.8, -6.8, 6.6)),
}
PART_CHAINS = {
    **{p: "arm.L" for p in (12, 14, 8)},
    **{p: "arm.R" for p in (13, 15, 9)},
    **{p: "leg.L" for p in (4, 10, 7)},
    **{p: "leg.R" for p in (5, 11, 6)},
}
TESTS = {
    "rest": (),
    "right-claw": (("arm_upper.R", (0, 0, 1), 8), ("arm_lower.R", (0, 1, 0), -11), ("hand.R", (0, 1, 0), -5)),
    "left-claw": (("arm_upper.L", (0, 0, 1), -8), ("arm_lower.L", (0, 1, 0), -11), ("hand.L", (0, 1, 0), -5)),
    "head-and-spine": (("spine", (0, 1, 0), -8), ("head", (0, 0, 1), 12)),
    "tail-inward": (("tail_01", (0, 0, 1), -10), ("tail_02", (0, 0, 1), -4), ("tail_03", (0, 1, 0), 3)),
    "tail-outward": (("tail_01", (0, 0, 1), 4),),
}


def chain_names(chain):
    limb, side = chain.split(".")
    end = "hand" if limb == "arm" else "foot"
    return [f"{limb}_upper.{side}", f"{limb}_lower.{side}", f"{end}.{side}"]


def joints(arm, chains):
    specs = [
        ("hips", "root", UPPER[0], UPPER[1]),
        ("spine", "hips", UPPER[1], UPPER[2]),
        ("head", "spine", UPPER[2], UPPER[3]),
    ]
    for chain, points in chains.items():
        parent = "spine" if chain.startswith("arm.") else "hips"
        for name, head, tail in zip(chain_names(chain), points, points[1:]):
            specs.append((name, parent, head, tail))
            parent = name
    for index, (head, tail) in enumerate(zip(TAIL, TAIL[1:]), 1):
        parent = "hips" if index == 1 else f"tail_{index - 1:02}"
        specs.append((f"tail_{index:02}", parent, head, tail))
    inverse = arm.matrix_world.inverted()
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = arm
    arm.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    for name, parent, head, tail in specs:
        bone = arm.data.edit_bones.new(name)
        bone.head = inverse @ (Vector(head) / 100.0)
        bone.tail = inverse @ (Vector(tail) / 100.0)
        bone.parent = arm.data.edit_bones[parent]
    bpy.ops.object.mode_set(mode="OBJECT")


def source_tree(path, receipt):
    before = set(bpy.context.scene.objects)
    bpy.ops.import_scene.gltf(filepath=str(path))
    imported = set(bpy.context.scene.objects) - before
    source = {}
    for obj in imported:
        if obj.type != "MESH":
            continue
        part = int(obj.name.removeprefix("tripo_part_"))
        raw = np.zeros(3 * len(obj.data.vertices), dtype=np.float32)
        obj.data.vertices.foreach_get("co", raw)
        matrix = np.array(obj.matrix_world)
        source[part] = raw.reshape((-1, 3)) @ matrix[:3, :3].T + matrix[:3, 3]
    assert set(source) == set(range(17)), f"Source part IDs differ: {sorted(source)}"
    base = source.pop(3)
    center = (np.min(base[:, :2], axis=0) + np.max(base[:, :2], axis=0)) / 2
    h2 = receipt["h2_geometry"]
    floor = h2["source_support_min_z_m"]["left_foot"]
    scale = receipt["scale"] * 100
    tree = KDTree(sum(len(points) for points in source.values()))
    labels = []
    for part, raw in sorted(source.items()):
        for x, y, z in raw:
            height = (z - floor) * scale + 6.0
            if part == 6:
                low = (h2["source_support_min_z_m"]["right_foot"] - floor) * scale + 6.0
                height += receipt["contact_shifts_uu"]["right_foot"] * (1.0 - smoothstep(low, low + 2.4, height))
            tree.insert((-(y - center[1]) * scale, (x - center[0]) * scale, height), len(labels))
            labels.append(part)
    tree.balance()
    for obj in sorted(imported, key=lambda o: o.type == "EMPTY"):
        bpy.data.objects.remove(obj, do_unlink=True)
    return tree, labels


def unpack_part(point, part, chains):
    x, _, z = point
    chain = PART_CHAINS.get(part)
    if chain:
        upper, lower, paw = chain_names(chain)
        points = chains[chain]
        upper_angle = (points[1] - points[0]).normalized()
        reach = smoothstep(-1.1, 2.4, (point - points[0]).dot(upper_angle))
        mid = joint_progress(point, points[0:3], 2.1)
        end = joint_progress(point, points[1:4], 1.55)
        parent = "spine" if chain.startswith("arm.") else "hips"
        result = {parent: 1 - reach, upper: reach * (1 - mid),
                  lower: reach * mid * (1 - end), paw: reach * mid * end}
    elif part == 2:
        blend = 1.0 - smoothstep(-7.0, -3.0, x)
        second = 1.0 - smoothstep(-11.0, -7.0, x)
        third = 1.0 - smoothstep(-17.0, -12.0, x)
        result = {"hips": 1 - blend, "tail_01": blend * (1 - second),
                  "tail_02": blend * second * (1 - third), "tail_03": blend * second * third}
    elif part == 16:
        result = {"hips": 1.0}
    else:
        spine = smoothstep(27.0, 36.5, z)
        head = smoothstep(41.4 if part == 1 else 43.8, 46.0, z)
        result = {"hips": 1 - spine, "spine": spine * (1 - head), "head": spine * head}
    return result


def strongest(weights):
    ordered = sorted(weights.items(), key=lambda kv: (-kv[1], kv[0]))
    valid = [(n, w) for n, w in ordered[:4] if w > 1e-6]
    total = sum(w for _, w in valid)
    return {name: weight / total for name, weight in valid}


def smooth_neighbors(weights, neighbors, mix, passes):
    for _ in range(passes):
        result = []
        for i, current in enumerate(weights):
            adjacent = neighbors[i]
            amount = mix[i]
            if not adjacent or not amount:
                result.append(current)
                continue
            blend = Counter({name: weight * (1.0 - amount) for name, weight in current.items()})
            for index in adjacent:
                blend.update({name: amount * weight / len(adjacent) for name, weight in weights[index].items()})
            result.append(strongest(blend))
        weights = result
    return weights


def skin_weights(body, rest, tree, labels, chains):
    assignments, distances = [], []
    for point in rest:
        _, index, distance = tree.find(point)
        assignments.append(labels[index])
        distances.append(distance)
    assert np.quantile(distances, 0.99) < 0.65, "Source projection drifted from the cast surface."
    feet = {i: ("foot.L" if p.y > 0 else "foot.R") for i, p in enumerate(rest) if p.z <= 6.4}
    sole_counts = Counter(feet.values())
    assert sole_counts["foot.L"] > 50 and sole_counts["foot.R"] > 50
    weights = [
        {feet[i]: 1.0} if i in feet else unpack_part(point, assignments[i], chains)
        for i, point in enumerate(rest)
    ]
    neighbors = [[] for _ in rest]
    for edge in body.data.edges:
        a, b = edge.vertices
        neighbors[a].append(b)
        neighbors[b].append(a)
    weights = smooth_neighbors(weights, neighbors, [0.0 if i in feet else 0.35 for i in range(len(rest))], 3)
    center = Vector(HIP_REFINEMENT["centerUU"])
    inner, outer = HIP_REFINEMENT["falloffUU"]
    hip_mix = [
        HIP_REFINEMENT["neighborMix"] * (1.0 - smoothstep(inner, outer, (point - center).length))
        for point in rest
    ]
    weights = smooth_neighbors(weights, neighbors, hip_mix, HIP_REFINEMENT["passes"])
    return [strongest(entry) for entry in weights], feet, assignments, distances


def nearest_index(rest, point):
    return min(range(len(rest)), key=lambda i: (rest[i] - point).length_squared)


def overlap_regions(body, rest, assignments):
    """Check separated part surfaces and exclude the shared seam at the tail root."""
    tail_zone = {i for i, p in enumerate(rest) if assignments[i] == 2 and p.x < -8.0}
    limbs = {i for i, part in enumerate(assignments) if PART_CHAINS.get(part, "").startswith("leg.")}
    face_groups = [
        [tuple(poly.vertices) for poly in body.data.polygons if all(i in zone for i in poly.vertices)]
        for zone in (tail_zone, limbs)
    ]
    assert min(map(len, face_groups)) > 100
    return face_groups


def surface_overlaps(points, groups):
    tail, legs = (BVHTree.FromPolygons(points, faces, all_triangles=True) for faces in groups)
    return len(tail.overlap(legs))


def scan_poses(arm, obj, rest, feet, landmarks, scale, collision_groups):
    edges = [(a, b, (rest[a] - rest[b]).length) for a, b in (edge.vertices for edge in obj.data.edges)]
    reports = {}
    for name, actions in TESTS.items():
        max_radius, max_contacts, lowest_z, biggest_edge = 0.0, 0.0, float("inf"), 0.0
        allowed_steps = []
        max_overlap = 0
        for step in range(11):
            pose(arm, [(bone, axis, angle * step / 10.0) for bone, axis, angle in actions])
            moved = mesh_points(obj)
            radius = max(math.hypot(v.x, v.y) for v in moved) * scale
            max_radius = max(radius, max_radius)
            max_contacts = max(max_contacts, max((moved[i] - rest[i]).length for i in feet))
            lowest_z = min(lowest_z, min(v.z for v in moved))
            growth = max((moved[a] - moved[b]).length - length for a, b, length in edges)
            biggest_edge = max(biggest_edge, growth)
            max_overlap = max(max_overlap, surface_overlaps(moved, collision_groups))
            if radius <= BOARD_LIMIT_UU:
                allowed_steps.append(step)
        assert (moved[landmarks["foot.L"]] - rest[landmarks["foot.L"]]).length < 0.001
        assert (moved[landmarks["foot.R"]] - rest[landmarks["foot.R"]]).length < 0.001
        reports[name] = {
            "samples": 11,
            "peakScaledRadiusUU": round(max_radius, 7),
            "endScaledRadiusUU": round(radius, 7),
            "withinRadiusSampleIndices": allowed_steps,
            "lowestVertexUU": round(lowest_z, 6),
            "maxSoleDriftUU": round(max_contacts, 8),
            "maxEdgeGrowthUU": round(biggest_edge, 6),
            "maxDistalTailLegTriangleOverlaps": max_overlap,
            "endLandmarkMotionUU": {
                key: round((moved[i] - rest[i]).length, 6) for key, i in landmarks.items()
            },
        }
        assert max_contacts < 0.001 and lowest_z >= 5.99
        if name != "tail-outward":
            assert max_overlap == 0, f"{name} introduced {max_overlap} tail–leg surface overlaps"
    assert all(len(report["withinRadiusSampleIndices"]) == 11 for name, report in reports.items() if name != "tail-outward")
    assert len(reports["tail-outward"]["withinRadiusSampleIndices"]) < 11
    for side, hand, other in [("right", "hand.R", "hand.L"), ("left", "hand.L", "hand.R")]:
        motions = reports[f"{side}-claw"]["endLandmarkMotionUU"]
        assert motions[hand] > 0.6 and motions[other] < 0.001
    return reports


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--render", action="store_true")
    opts = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    receipt = json.loads((EXPORTS / "build-report.json").read_bytes())
    contract = receipt["ue_import_contract"]
    body_source = EXPORTS / contract["body"]["file"]
    base_source = EXPORTS / contract["base"]["file"]
    assert digest(opts.source) == receipt["sources"]["body"]["sha256"], "Unexpected Tripo source."
    assert digest(body_source) == contract["body"]["sha256"] and digest(base_source) == contract["base"]["sha256"]
    game = json.loads(REGISTRY.read_bytes())
    record = next(row for row in game["fighters"] if row["key"] == "Chupacabra")
    scale = record["budgetUU"] / record["figureTopUU"]
    output = opts.output.resolve()
    output.mkdir(parents=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    source_vertices, parts = source_tree(opts.source.resolve(), receipt)
    body, arm = import_geometry(body_source)
    rest = mesh_points(body)
    connected = topology(body)
    assert len(rest) == 22851 and len(body.data.polygons) == 45000 and list(arm.data.bones.keys()) == ["root"]
    chains = {key: [Vector(p) for p in points] for key, points in CHAINS.items()}
    joints(arm, chains)
    weights, feet, assignments, distances = skin_weights(body, rest, source_vertices, parts, chains)
    body.vertex_groups.clear()
    groups = {bone.name: body.vertex_groups.new(name=bone.name) for bone in arm.data.bones}
    for i, table in enumerate(weights):
        for name, weight in table.items():
            groups[name].add([i], weight, "REPLACE")

    fbx = output / "SK_Chupacabra_TabletopMetalRigProbe.fbx"
    restore = core.make_fbx_deterministic()
    source_scale = arm.scale.copy()
    arm.scale = source_scale * 100.0
    bpy.context.view_layer.update()
    try:
        core.export_fbx(scene, fbx, (arm, body), arm, {"ARMATURE", "MESH"}, core.load_preset(PRESET))
    finally:
        arm.scale = source_scale
        restore()
        bpy.context.view_layer.update()
    body.hide_render = True
    imported, rig = import_geometry(fbx)
    base, _ = import_geometry(base_source)
    readback = mesh_points(imported)
    assert len(readback) == len(rest)
    rest_drift = max((a - b).length for a, b in zip(rest, readback))
    assert rest_drift < 0.001 and topology(imported) == connected
    source_faces = [tuple(f.vertices) for f in body.data.polygons]
    assert source_faces == [tuple(f.vertices) for f in imported.data.polygons], "FBX changed the oriented faces."
    parents = {bone.name: bone.parent.name if bone.parent else None for bone in rig.data.bones}
    assert parents == {bone.name: bone.parent.name if bone.parent else None for bone in arm.data.bones}
    joints_delta = max(
        (rig.matrix_world @ b.head_local - arm.matrix_world @ arm.data.bones[b.name].head_local).length * 100
        for b in rig.data.bones
    )
    assert joints_delta < 0.001, f"FBX joints moved {joints_delta:.6f} UU"
    imported_weights = weight_readback(imported)
    assert all(1 <= len(row) <= 4 and abs(sum(row.values()) - 1) < 1e-5 for row in imported_weights)
    weight_delta = max(
        abs(authored.get(bone, 0) - reread.get(bone, 0))
        for authored, reread in zip(weights, imported_weights)
        for bone in authored.keys() | reread.keys()
    )
    assert weight_delta < 0.0001, f"FBX changed skin weight by {weight_delta:.6f}"
    for i, bone in feet.items():
        assert imported_weights[i] == {bone: 1.0}
    dominant = Counter(max(entry, key=entry.get) for entry in imported_weights)
    assert set(dominant) == (set(parents) - {"root"})
    assert abs(max(p.z for p in mesh_points(base)) - 6) < 0.001
    landmarks = {
        "hand.L": nearest_index(rest, chains["arm.L"][-1]), "hand.R": nearest_index(rest, chains["arm.R"][-1]),
        "skull": nearest_index(rest, Vector(UPPER[-1])),
        "tail": max(range(len(rest)), key=lambda i: math.hypot(rest[i].x, rest[i].y)),
    }
    for side, anchor in [("L", "left_foot"), ("R", "right_foot")]:
        x, y, z = contract["anchors_uu"][anchor]
        point = Vector((x, -y, z))
        i = nearest_index(readback, point)
        assert (readback[i] - point).length < 0.01 and feet[i] == f"foot.{side}"
        landmarks[f"foot.{side}"] = i
    collision_groups = overlap_regions(imported, rest, assignments)
    stats = scan_poses(rig, imported, readback, feet, landmarks, scale, collision_groups)
    report = {
        "status": "offline_deformation_candidate",
        "blender": bpy.app.version_string,
        "originalTripoSource": receipt["sources"]["body"],
        "publishedBody": {"path": body_source.relative_to(ROOT).as_posix(), "sha256": contract["body"]["sha256"]},
        "publishedBase": {"path": base_source.relative_to(ROOT).as_posix(), "sha256": contract["base"]["sha256"]},
        "candidateFbx": {"file": fbx.name, "sha256": digest(fbx)},
        "mesh": {
            "vertices": len(rest), "triangles": len(imported.data.polygons), "componentSizes": connected,
            "restDriftUU": rest_drift, "boneHeadDriftUU": joints_delta,
            "maxWeightRoundtripDrift": weight_delta, "maxWeightsPerVertex": max(map(len, imported_weights)),
        },
        "leftHipWeightRefinement": HIP_REFINEMENT,
        "nearestSourcePartVertices": dict(sorted(Counter(assignments).items())),
        "distanceToNearestSourceVertexP99UU": round(float(np.quantile(distances, .99)), 6),
        "boneParents": parents,
        "dominantBoneVertices": dict(sorted(dominant.items())),
        "soleVertices": dict(sorted(Counter(feet.values()).items())),
        "fighterScale": scale,
        "boardLimitUU": BOARD_LIMIT_UU,
        "distalTailLegCollisionTriangleCounts": dict(zip(("distalTail", "legs"), map(len, collision_groups))),
        "probeRotations": TESTS,
        "probes": stats,
    }
    if opts.render:
        safe_poses = {name: moves for name, moves in TESTS.items() if name != "tail-outward"}
        render_trials(scene, rig, base, output, safe_poses, camera_axis=(0.70, -1.0, 0.18))
    (output / "rig-probe.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
