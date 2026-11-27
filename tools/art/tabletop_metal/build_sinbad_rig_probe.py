"""Restore the H2LD skin weights on the published, welded Sinbad tabletop cast.

Run in background Blender with -- --output <probe folder>. The original game
mesh and pedestal files remain in place.
"""

import argparse
from collections import Counter
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Matrix, Vector, kdtree
import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_source_cast_batch import CASTS, PRESET, preview, seat  # noqa: E402
from rig_probe_common import (  # noqa: E402
    digest, import_geometry, mesh_points, pose, render_trials, topology, weight_readback,
)

ROOT = preview.REPO
EVIDENCE = ROOT / "docs/art-pipeline/evidence/tabletop-metal-miniatures-2026-11-27"
CAST_DIR = EVIDENCE / "batch-03/exports/Sinbad"
BODY_PART = "SK_Sinbad_H2_Body"
SWORD_PART = "SK_Sinbad_H2_Scimitar"
BOARD_RADIUS_LIMIT_UU = 33.6
WELD_NEIGHBORHOOD_UU = 0.0023
POSES = {
    "neutral": [],
    "sword_arm": [
        ("arm_upper.R", (1, 0, 0), -4),
        ("arm_lower.R", (0, 1, 0), -7),
        ("hand.R", (0, 0, 1), 5),
    ],
    "free_arm": [
        ("arm_upper.L", (0, 1, 0), 6),
        ("arm_lower.L", (1, 0, 0), 5),
        ("head", (0, 0, 1), 8),
    ],
    "torso": [
        ("spine", (0, 0, 1), 7),
        ("head", (0, 1, 0), -5),
        ("arm_lower.R", (0, 1, 0), -4),
    ],
}
OUTSIDE_BOARD_CONTROL = {
    "outward_torso": [
        ("spine", (0, 0, 1), 7),
        ("head", (0, 1, 0), -5),
        ("arm_lower.R", (0, 1, 0), 4),
    ],
}


def import_parts(scene, path):
    before = set(scene.objects)
    bpy.ops.import_scene.fbx(filepath=str(path), use_anim=False)
    return sorted(set(scene.objects) - before, key=lambda obj: obj.name)


def checked_source(path, expected):
    if digest(path) != expected:
        raise ValueError(f"Unexpected revision of {path}")
    return path


def reference_skin(scene, receipt, rotation):
    sources = receipt["sources"]
    original = import_parts(scene, checked_source(ROOT / sources["body"]["path"], sources["body"]["sha256"]))
    source_rig, = (obj for obj in original if obj.type == "ARMATURE")
    meshes = {obj.name: obj for obj in original if obj.type == "MESH"}
    assert set(meshes) == {BODY_PART, SWORD_PART}

    source_base = import_parts(scene, checked_source(ROOT / sources["base"]["path"], sources["base"]["sha256"]))
    pedestal, = (obj for obj in source_base if obj.type == "MESH")
    authored_base = rotation.inverted() @ pedestal.matrix_world
    coordinates = np.asarray([tuple(authored_base @ v.co) for v in pedestal.data.vertices], dtype=np.float32)
    center = preview.bounds(coordinates).mean(axis=0)[:2]

    authored = {}
    weights = {}
    for name, mesh in meshes.items():
        proxy = mesh.copy()
        proxy.data = mesh.data.copy()
        proxy.data.transform(rotation.inverted() @ mesh.matrix_world)
        authored[name] = proxy
        weights[name] = weight_readback(mesh)
        assert all(1 <= len(row) <= 4 and abs(sum(row.values()) - 1) < 1e-6 for row in weights[name])
        if name == SWORD_PART:
            assert all(row == {"weapon.R": 1.0} for row in weights[name])

    top = max(float(preview.points(obj)[:, 2].max()) for obj in authored.values())
    bottom = min(float(preview.points(obj)[:, 2].min()) for obj in authored.values())
    _, shifts, scale = seat(authored, center, top, CASTS["Sinbad"])
    assert abs(scale - receipt["scale"]) < 1e-8 and shifts == receipt["contact_shifts_uu"]
    top_of_pedestal = CASTS["Sinbad"]["base_top_uu"] / 100
    placement = Matrix.Translation(Vector((-scale * center[0], -scale * center[1], top_of_pedestal - scale * bottom)))
    placement = rotation @ placement @ Matrix.Scale(scale, 4) @ rotation.inverted()

    samples = []
    for name, proxy in authored.items():
        samples.extend(
            (name, row, 100 * (rotation @ Vector(point)))
            for row, point in zip(weights[name], preview.points(proxy))
        )
        bpy.data.objects.remove(proxy)
    return source_rig, placement, samples, original + source_base


def transfer_skin(body, rest, samples):
    source_tree = kdtree.KDTree(len(samples))
    for index, (_, _, point) in enumerate(samples):
        source_tree.insert(point, index)
    source_tree.balance()

    assignments = []
    weights = []
    distances = []
    ambiguous_grip = set()
    for index, point in enumerate(rest):
        nearby = source_tree.find_range(point, WELD_NEIGHBORHOOD_UU)
        if not nearby:
            raise ValueError(f"No source vertex at cast vertex {index}")
        _, nearest, distance = min(nearby, key=lambda hit: (hit[2], hit[1]))
        name, row, _ = samples[nearest]
        assignments.append(name)
        weights.append(row)
        distances.append(distance)
        if any(samples[other][0] != name for _, other, _ in nearby):
            assert all(
                samples[other][1] == ({"weapon.R": 1.0} if samples[other][0] == SWORD_PART else {"hand.R": 1.0})
                for _, other, _ in nearby
            )
            ambiguous_grip.add(index)

    mixed_faces = [face for face in body.data.polygons if len({assignments[i] for i in face.vertices}) > 1]
    for face in mixed_faces:
        assert set(face.vertices) & ambiguous_grip
        assert all(weights[i] in ({"weapon.R": 1.0}, {"hand.R": 1.0}) for i in face.vertices)
    return weights, {
        "nearestSourceUU": {"p99": float(np.quantile(distances, .99)), "max": max(distances)},
        "closestSourcePartVertices": dict(Counter(assignments)),
        "handSwordWeldNeighborhoodVertices": len(ambiguous_grip),
        "handSwordMixedTriangles": len(mixed_faces),
        "bodySourceVerticesWeightedToWeapon": sum(
            name == BODY_PART and "weapon.R" in row for name, row, _ in samples),
        "weaponMustRetainRestTransformRelativeToHand": True,
    }


def adopt_skeleton(arm, source, placement):
    bones = source.data.bones
    assert len(bones) == 17 and bones["weapon.R"].parent.name == "hand.R"
    transform = arm.matrix_world.inverted() @ placement @ source.matrix_world
    preview.select_active(bpy.context.scene, (arm,), arm)
    bpy.ops.object.mode_set(mode="EDIT")
    edit = arm.data.edit_bones
    root = edit["root"]
    root_rest = (root.head.copy(), root.tail.copy())
    for source_bone in bones:
        if source_bone.name == "root":
            continue
        bone = edit.new(source_bone.name)
        bone.head = transform @ source_bone.head_local
        bone.tail = transform @ source_bone.tail_local
        bone.align_roll((transform @ source_bone.matrix_local).to_3x3() @ Vector((0, 0, 1)))
        bone.use_deform = source_bone.use_deform
    for source_bone in bones:
        if source_bone.parent:
            edit[source_bone.name].parent = edit[source_bone.parent.name]
    assert root.head == root_rest[0] and root.tail == root_rest[1]
    bpy.ops.object.mode_set(mode="OBJECT")


def hierarchy(arm):
    return {bone.name: bone.parent.name if bone.parent else None for bone in arm.data.bones}


def probe_poses(rig, body, rest, base_points, weights, fighter_scale):
    soles = {}
    for side in ("L", "R"):
        dedicated = [i for i, row in enumerate(weights) if row == {f"foot.{side}": 1.0}]
        bottom = min(rest[i].z for i in dedicated)
        assert abs(bottom - 6) < .001
        soles[side] = [i for i in dedicated if rest[i].z <= bottom + .25]

    grip = [i for i, row in enumerate(weights) if row in ({"weapon.R": 1.0}, {"hand.R": 1.0})]
    hand = rig.pose.bones["hand.R"]
    weapon = rig.pose.bones["weapon.R"]
    rest_hand = rig.matrix_world @ hand.bone.matrix_local
    rest_relation = hand.bone.matrix_local.inverted() @ weapon.bone.matrix_local
    board_base_radius = max(math.hypot(v.x, v.y) for v in base_points) * fighter_scale
    report = {}
    for name, rotations in (POSES | OUTSIDE_BOARD_CONTROL).items():
        max_radius = board_base_radius
        max_sole_drift = max_sword_grip_error = max_displacement = 0
        for step in range(9):
            pose(rig, [(bone, axis, degrees * step / 8) for bone, axis, degrees in rotations])
            points = mesh_points(body)
            assert min(v.z for v in points) >= 5.999
            max_radius = max(max_radius, max(math.hypot(v.x, v.y) for v in points) * fighter_scale)
            max_sole_drift = max(max_sole_drift, max(
                (points[i] - rest[i]).length for indices in soles.values() for i in indices))
            relation = hand.matrix.inverted() @ weapon.matrix
            assert max(abs(a - b) for row, ref in zip(relation, rest_relation) for a, b in zip(row, ref)) < .0001
            hand_motion = (rig.matrix_world @ hand.matrix) @ rest_hand.inverted()
            max_sword_grip_error = max(max_sword_grip_error, max(
                (points[i] - 100 * (hand_motion @ (rest[i] / 100))).length for i in grip))
            max_displacement = max(max_displacement, max((p - base).length for p, base in zip(points, rest)))

        inside_board = max_radius <= BOARD_RADIUS_LIMIT_UU
        if inside_board != (name in POSES) or max_sole_drift > .001 or max_sword_grip_error > .002:
            raise ValueError(f"{name}: radius {max_radius}, sole drift {max_sole_drift}, grip error {max_sword_grip_error}")
        report[name] = {
            "withinBoardLimit": inside_board,
            "sampleCount": 9, "peakBoardRadiusUU": max_radius,
            "maxSoleDriftUU": max_sole_drift, "maxSwordRigidGripErrorUU": max_sword_grip_error,
            "maxMeshDisplacementUU": max_displacement,
        }
    return report, {side: len(indices) for side, indices in soles.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--render", action="store_true")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    receipt = json.loads((CAST_DIR / "build-report.json").read_text(encoding="utf-8"))
    contract = receipt["ue_import_contract"]
    body_path = checked_source(CAST_DIR / contract["body"]["file"], contract["body"]["sha256"])
    base_path = checked_source(CAST_DIR / contract["base"]["file"], contract["base"]["sha256"])
    rows = json.loads((EVIDENCE / "scale-80/scaled-preview-rows.json").read_text(encoding="utf-8"))
    row, = (row for row in rows if row["key"] == "Sinbad")
    fighter_scale = row["budgetUU"] / row["figureTopUU"]

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    preset = preview.core.load_preset(PRESET)
    source, placement, samples, reference_objects = reference_skin(scene, receipt, preview.core.export_rotation(preset))
    body, arm = import_geometry(body_path)
    assert list(arm.data.bones.keys()) == ["root"]
    rest = mesh_points(body)
    faces = [tuple(face.vertices) for face in body.data.polygons]
    connected = topology(body)
    assert len(rest) == receipt["mesh"]["welded_vertices"] and len(faces) == receipt["mesh"]["cast_triangles"]
    weights, matching = transfer_skin(body, rest, samples)
    original_hierarchy = hierarchy(source)
    adopt_skeleton(arm, source, placement)
    assert hierarchy(arm) == original_hierarchy
    for obj in reference_objects:
        bpy.data.objects.remove(obj, do_unlink=True)

    body.name = body.data.name = "SK_Sinbad_TabletopMetalRigProbe"
    body.vertex_groups.clear()
    groups = {name: body.vertex_groups.new(name=name) for name in original_hierarchy}
    for index, row in enumerate(weights):
        for name, weight in row.items():
            groups[name].add([index], weight, "REPLACE")

    fbx = output / f"{body.name}.fbx"
    restore = preview.core.make_fbx_deterministic()
    original_scale = arm.scale.copy()
    arm.scale = original_scale * 100
    bpy.context.view_layer.update()
    try:
        preview.core.export_fbx(scene, fbx, (arm, body), arm, {"ARMATURE", "MESH"}, preset)
    finally:
        arm.scale = original_scale
        restore()
        bpy.context.view_layer.update()

    imported, rig = import_geometry(fbx)
    readback = mesh_points(imported)
    assert len(readback) == len(rest)
    assert faces == [tuple(face.vertices) for face in imported.data.polygons]
    assert topology(imported) == connected
    assert [m.name for m in body.data.materials] == [m.name.split(".")[0] for m in imported.data.materials]
    assert hierarchy(rig) == original_hierarchy
    rest_drift = max((a - b).length for a, b in zip(rest, readback))
    assert rest_drift < .001
    bone_drift = max(
        100 * (rig.matrix_world @ bone.head_local - arm.matrix_world @ arm.data.bones[bone.name].head_local).length
        for bone in rig.data.bones
    )
    assert bone_drift < .001
    reread = weight_readback(imported)
    assert all(1 <= len(row) <= 4 and abs(sum(row.values()) - 1) < 1e-6 for row in reread)
    weight_drift = max(
        abs(a.get(name, 0) - b.get(name, 0)) for a, b in zip(weights, reread) for name in a.keys() | b.keys())
    assert weight_drift < 1e-6
    base, _ = import_geometry(base_path)
    tests, sole_vertices = probe_poses(rig, imported, readback, mesh_points(base), reread, fighter_scale)
    report = {
        "status": "offline_deformation_candidate", "blender": bpy.app.version_string,
        "source": receipt["sources"], "publishedBody": contract["body"], "publishedBase": contract["base"],
        "castReceipt": (CAST_DIR / "build-report.json").relative_to(ROOT).as_posix(),
        "candidateFbx": {"file": fbx.name, "sha256": digest(fbx)},
        "boardRadiusLimitUU": BOARD_RADIUS_LIMIT_UU, "fighterScale": fighter_scale,
        "transfer": matching, "boneParents": original_hierarchy, "soleVertices": sole_vertices,
        "mesh": {"vertices": len(readback), "triangles": len(faces), "componentSizes": connected,
                 "maxRestDriftUU": rest_drift, "maxBoneHeadRoundtripDriftUU": bone_drift,
                 "maxWeightRoundtripDrift": weight_drift, "maxWeightsPerVertex": max(map(len, reread)),
                 "orientedTrianglesPreserved": True},
        "probeRotations": POSES | OUTSIDE_BOARD_CONTROL, "probes": tests,
    }
    (output / "rig-probe.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    if args.render:
        body.hide_render = True
        render_trials(scene, rig, base, output, POSES, camera_axis=(1, -1.5, .25))
    print(f"Sinbad cast rig: {len(readback)} vertices, {len(faces)} triangles, {len(rig.data.bones)} bones")


if __name__ == "__main__":
    main()
