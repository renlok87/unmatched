"""Build and verify an offline deformation candidate for the silver Genie cast."""

import argparse
from collections import Counter, deque
from hashlib import sha256
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Quaternion, Vector
from mathutils.kdtree import KDTree


REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "tools/tripo-pipeline/blender"))
from candidate_build import core

EXPORTS = REPO / "docs/art-pipeline/evidence/tabletop-metal-miniatures-2026-11-27/batch-04/exports/TheGenie"
BODY = EXPORTS / "SK_TheGenie_TabletopMetal.fbx"
BASE = EXPORTS / "SM_TheGenie_TabletopMetal_Base.fbx"
PRESET = REPO / "blender/_tools/presets/UM_FBX_v1.json"
POSES = {
    "rest": (),
    "open-right": (("arm_upper.R", (0, 0, 1), 12), ("arm_lower.R", (0, 1, 0), -10), ("hand.R", (0, 0, 1), 5)),
    "open-left": (("arm_upper.L", (1, 0, 0), 8), ("arm_lower.L", (0, 1, 0), -12), ("hand.L", (0, 0, 1), -7)),
    "lean": (("smoke", (0, 1, 0), 8), ("spine", (1, 0, 0), -6), ("head", (0, 0, 1), 12)),
}
# Placement is measured against the cast in Blender axes. One unit here means one Unreal centimetre.
SPINE = [(-0.2, -7.3, 15.1), (-0.7, -0.4, 28.7), (-1.5, 0.0, 45.1), (-2.0, 0.0, 53.5)]
LIMBS = {
    "R": [(-2.7, -6.2, 41.1), (-1.9, -8.1, 35.7), (3.7, -11.6, 36.8), (8.0, -15.5, 39.5)],
    "L": [(-2.5, 6.2, 41.0), (-1.3, 8.2, 35.6), (1.9, 12.1, 30.5), (3.2, 15.7, 27.0)],
}
BOARD_RADIUS_LIMIT_UU = 33.6
FIGHTER_SCALE = 1.6


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def smoothstep(start, end, value):
    t = max(0.0, min(1.0, (value - start) / (end - start)))
    return t * t * (3.0 - 2.0 * t)


def cast_weights(p, limbs):
    _, y, z = p
    # Below the horizontal cut lies the lamp body. A raised cap over its handle and lid
    # preserves the lamp shape while the spout-side smoke can begin to flex above it.
    lamp_mask = smoothstep(-5.0, -3.5, y)
    anchor_top = 13.8 + 3.1 * lamp_mask
    anchored = 1.0 - smoothstep(anchor_top, anchor_top + 5.0, z)
    chest = smoothstep(25.5, 32.0, z)
    head = smoothstep(44.0, 50.0, z)
    weights = {
        "root": anchored,
        "smoke": (1.0 - anchored) * (1.0 - chest),
        "spine": (1.0 - anchored) * chest * (1.0 - head),
        "head": (1.0 - anchored) * chest * head,
    }
    side = "R" if y < 0 else "L"
    points = limbs[side]
    distance = min(point_to_segment(p, a, b) for a, b in zip(points, points[1:]))
    lateral_start = 4.6 + 3.2 * (1.0 - smoothstep(29.0, 40.0, z))
    lateral = smoothstep(lateral_start, lateral_start + 2.8, abs(y))
    near_arm = 1.0 - smoothstep(3.4, 5.4, distance)
    arm = lateral * near_arm * (1.0 - anchored)
    elbow = joint_progress(p, points[0:3], 2.4)
    wrist = joint_progress(p, points[1:4], 1.8)
    weights = {name: weight * (1.0 - arm) for name, weight in weights.items()}
    weights[f"arm_upper.{side}"] = arm * (1.0 - elbow)
    weights[f"arm_lower.{side}"] = arm * elbow * (1.0 - wrist)
    weights[f"hand.{side}"] = arm * elbow * wrist
    strongest = sorted(weights.items(), key=lambda item: item[1], reverse=True)[:4]
    keep = [(n, w) for n, w in strongest if w > 1e-5]
    total = sum(w for _, w in keep)
    return {name: weight / total for name, weight in keep}


def point_to_segment(p, a, b):
    span = b - a
    t = max(0.0, min(1.0, (p - a).dot(span) / span.length_squared))
    return (p - a - t * span).length


def joint_progress(p, points, band):
    before, joint, after = points
    direction = ((joint - before).normalized() + (after - joint).normalized()).normalized()
    return smoothstep(-band, band, (p - joint).dot(direction))


def import_geometry(path):
    previous = set(bpy.context.scene.objects)
    bpy.ops.import_scene.fbx(filepath=str(path), use_anim=False)
    result = set(bpy.context.scene.objects) - previous
    body = next(obj for obj in result if obj.type == "MESH")
    arm = next((obj for obj in result if obj.type == "ARMATURE"), None)
    return body, arm


def set_joints(arm, points):
    spine = [Vector(p) for p in SPINE]
    specs = [
        ("smoke", "root", spine[0], spine[1]),
        ("spine", "smoke", spine[1], spine[2]),
        ("head", "spine", spine[2], spine[3]),
    ]
    for side, (shoulder, elbow, wrist, fingers) in points.items():
        specs.extend([
            (f"arm_upper.{side}", "spine", shoulder, elbow),
            (f"arm_lower.{side}", f"arm_upper.{side}", elbow, wrist),
            (f"hand.{side}", f"arm_lower.{side}", wrist, fingers),
        ])
    inverse = arm.matrix_world.inverted()
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = arm
    arm.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    for name, parent, head, tail in specs:
        bone = arm.data.edit_bones.new(name)
        bone.head = inverse @ (head / 100.0)
        bone.tail = inverse @ (tail / 100.0)
        bone.parent = arm.data.edit_bones[parent]
    bpy.ops.object.mode_set(mode="OBJECT")


def mesh_points(obj):
    bpy.context.view_layer.update()
    evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = evaluated.to_mesh()
    try:
        return [100.0 * (evaluated.matrix_world @ vertex.co) for vertex in mesh.vertices]
    finally:
        evaluated.to_mesh_clear()


def weight_readback(body):
    return [
        {body.vertex_groups[g.group].name: g.weight for g in v.groups if g.weight > 0.0}
        for v in body.data.vertices
    ]


def pose(arm, rotations):
    for bone in arm.pose.bones:
        bone.rotation_mode = "QUATERNION"
        bone.rotation_quaternion = Quaternion()
    for name, axis, degrees in rotations:
        bone = arm.pose.bones[name]
        local_axis = (arm.matrix_world @ bone.bone.matrix_local).to_3x3().inverted() @ Vector(axis)
        bone.rotation_quaternion = Quaternion(local_axis.normalized(), math.radians(degrees))


def topology(body):
    adjacency = [[] for _ in body.data.vertices]
    for edge in body.data.edges:
        a, b = edge.vertices
        adjacency[a].append(b)
        adjacency[b].append(a)
    remaining = set(range(len(adjacency)))
    components = []
    while remaining:
        root = remaining.pop()
        queue = deque([root])
        count = 1
        while queue:
            for neighbor in adjacency[queue.popleft()]:
                if neighbor in remaining:
                    remaining.remove(neighbor)
                    queue.append(neighbor)
                    count += 1
        components.append(count)
    return sorted(components, reverse=True)


def trial_report(rest, moved, indices, arm_points, edges, limit, contact_z):
    def motion(index):
        return (moved[index] - rest[index]).length

    radial = max(math.hypot(p.x, p.y) for p in moved) * FIGHTER_SCALE
    min_z = min(p.z for p in moved)
    lamp_drift = max(motion(i) for i in indices)
    severe = 0
    max_growth = 0.0
    for a, b, length in edges:
        growth = (moved[a] - moved[b]).length - length
        max_growth = max(max_growth, growth)
        if growth > 0.55 and growth > 0.25 * length:
            severe += 1
    assert radial <= limit, f"Board radius {radial:.3f} exceeds {limit} UU"
    assert min_z >= contact_z - 0.015, f"Body penetrates the pedestal at {min_z:.4f} UU"
    assert lamp_drift < 0.001, f"Lamp moved {lamp_drift:.6f} UU"
    assert severe == 0, f"{severe} edges exceed the probe elongation threshold"
    return {
        "scaledBodyRadiusUU": round(radial, 6),
        "bottomUU": round(min_z, 6),
        "lampMaxDriftUU": round(lamp_drift, 8),
        "probePointMotionUU": {name: round(motion(i), 6) for name, i in arm_points.items()},
        "largestEdgeGrowthUU": round(max_growth, 6),
        "edgesGrowingOver055UUAndFinalLengthOver125Percent": severe,
    }


def render_trials(scene, arm, base, output):
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.render.resolution_x = scene.render.resolution_y = 520
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    shade = scene.display.shading
    shade.light = "STUDIO"
    shade.color_type = "SINGLE"
    shade.single_color = (0.73, 0.74, 0.75)
    shade.show_cavity = True
    shade.cavity_type = "BOTH"
    shade.show_shadows = True
    scene.world = bpy.data.worlds.new("Dark studio")
    scene.world.color = (0.13, 0.17, 0.21)
    camera_data = bpy.data.cameras.new("Probe camera")
    camera_data.type = "ORTHO"
    camera_data.ortho_scale = 0.66
    camera = bpy.data.objects.new(camera_data.name, camera_data)
    scene.collection.objects.link(camera)
    scene.camera = camera
    base.hide_render = False
    axis = Vector((1, -0.38, 0.20)).normalized()
    camera.location = Vector((0, 0, 0.27)) + 2 * axis
    camera.rotation_euler = (-axis).to_track_quat("-Z", "Y").to_euler()
    for name, rotations in POSES.items():
        pose(arm, rotations)
        scene.render.filepath = str(output / f"{name}.png")
        bpy.ops.render.render(write_still=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--render", action="store_true")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    output = args.output.resolve()
    output.mkdir(parents=True)
    receipt = json.loads((EXPORTS / "build-report.json").read_text(encoding="utf-8"))
    contract = receipt["ue_import_contract"]
    for path, key in [(BODY, "body"), (BASE, "base")]:
        assert digest(path) == contract[key]["sha256"], f"Unexpected cast input: {path}"
    assert receipt["readback"]["rig"]["bones"] == ["root"]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    original, arm = import_geometry(BODY)
    rest = mesh_points(original)
    components = topology(original)
    assert components == [22492] and len(original.data.polygons) == 45000
    root_matrix = (arm.matrix_world @ arm.data.bones["root"].matrix_local).copy()
    assert list(arm.data.bones.keys()) == ["root"]
    limbs = {side: [Vector(p) for p in points] for side, points in LIMBS.items()}
    set_joints(arm, limbs)
    original.vertex_groups.clear()
    groups = {bone.name: original.vertex_groups.new(name=bone.name) for bone in arm.data.bones}
    for index, point in enumerate(rest):
        for name, weight in cast_weights(point, limbs).items():
            groups[name].add([index], weight, "REPLACE")
    bpy.context.view_layer.update()
    root_delta = arm.matrix_world @ arm.data.bones["root"].matrix_local - root_matrix
    assert max(abs(value) for row in root_delta for value in row) < 1e-6
    fbx = output / "SK_TheGenie_TabletopMetalRigProbe.fbx"
    restore = core.make_fbx_deterministic()
    source_scale = arm.scale.copy()
    # Blender imported the centimetre-numbered data at 1/100. The preset writes
    # that original scale factor into FBX, so remove the import scale for export.
    arm.scale = source_scale * 100.0
    bpy.context.view_layer.update()
    try:
        core.export_fbx(scene, fbx, (arm, original), arm, {"ARMATURE", "MESH"}, core.load_preset(PRESET))
    finally:
        arm.scale = source_scale
        restore()
        bpy.context.view_layer.update()
    original.hide_render = True
    body, candidate = import_geometry(fbx)
    base, _ = import_geometry(BASE)
    base_rest = mesh_points(base)
    contact_z = max(p.z for p in base_rest)
    base_radius = max(math.hypot(p.x, p.y) for p in base_rest) * FIGHTER_SCALE
    assert base_radius <= BOARD_RADIUS_LIMIT_UU
    assert abs(contact_z - contract["base"]["top_uu"]) < 0.001
    assert len(body.data.polygons) == len(original.data.polygons)
    original_faces = {tuple(sorted(face.vertices)) for face in original.data.polygons}
    imported_faces = {tuple(sorted(face.vertices)) for face in body.data.polygons}
    assert imported_faces == original_faces and topology(body) == components
    expected_hierarchy = {b.name: b.parent.name if b.parent else None for b in arm.data.bones}
    actual_hierarchy = {b.name: b.parent.name if b.parent else None for b in candidate.data.bones}
    assert actual_hierarchy == expected_hierarchy
    joints_drift = max(
        (candidate.matrix_world @ bone.head_local - arm.matrix_world @ arm.data.bones[bone.name].head_local).length * 100
        for bone in candidate.data.bones
    )
    assert joints_drift < 0.001, f"FBX changed joint placement by {joints_drift:.6f} UU"
    basis_drift = 0.0
    for bone in candidate.data.bones:
        source = arm.matrix_world @ arm.data.bones[bone.name].matrix_local
        imported = candidate.matrix_world @ bone.matrix_local
        drift = max(
            math.degrees(source.col[i].to_3d().angle(imported.col[i].to_3d()))
            for i in range(3)
        )
        basis_drift = max(basis_drift, drift)
    assert basis_drift < 0.05, f"FBX changed a local axis by {basis_drift:.6f} degrees"
    imported_rest = mesh_points(body)
    assert len(rest) == len(imported_rest)
    rest_drift = max((a - b).length for a, b in zip(rest, imported_rest))
    assert rest_drift < 0.001, f"FBX changed rest pose by {rest_drift:.6f} UU"
    weights = weight_readback(body)
    assert all(1 <= len(row) <= 4 and abs(sum(row.values()) - 1.0) < 1e-5 for row in weights)
    root_only = {i for i, row in enumerate(weights) if row == {"root": 1.0}}
    # Independent bounds measured on front/profile stills for the vessel, spout and lid.
    # The smoke starts continuous with the spout, so this region includes their fixed joint.
    lamp = {
        i for i, (_, y, z) in enumerate(rest)
        if z <= 13.75 or (z <= 16.6 and -3.0 <= y <= 3.1) or (z <= 14.2 and y >= 4.0)
    }
    assert len(lamp) > 100 and lamp <= root_only
    tree = KDTree(len(imported_rest))
    for index, point in enumerate(imported_rest):
        tree.insert(point, index)
    tree.balance()
    anchor_indices = {
        name: tree.find(Vector((xyz[0], -xyz[1], xyz[2])))[1]
        for name, xyz in contract["anchors_uu"].items()
    }
    for name, index in anchor_indices.items():
        x, y, z = contract["anchors_uu"][name]
        assert (imported_rest[index] - Vector((x, -y, z))).length < 0.01
        assert index in lamp
    arm_points = {
        f"hand.{side}": tree.find(points[-1])[1] for side, points in limbs.items()
    }
    arm_points["head"] = tree.find(Vector(SPINE[-1]))[1]
    edges = [(a, b, (imported_rest[a] - imported_rest[b]).length) for a, b in
             (edge.vertices for edge in body.data.edges)]
    trials = {}
    for name, rotations in POSES.items():
        pose(candidate, rotations)
        trials[name] = trial_report(
            imported_rest, mesh_points(body), lamp, arm_points, edges, BOARD_RADIUS_LIMIT_UU, contact_z
        )
    for trial_name, side, opposite in [("open-right", "R", "L"), ("open-left", "L", "R")]:
        trial = trials[trial_name]
        assert trial["probePointMotionUU"][f"hand.{side}"] > 0.5
        assert trial["probePointMotionUU"][f"hand.{opposite}"] < 0.001
    receipt = {
        "status": "offline_deformation_candidate",
        "blender": bpy.app.version_string,
        "sourceBody": {"path": BODY.relative_to(REPO).as_posix(), "sha256": digest(BODY)},
        "sourceBase": {"path": BASE.relative_to(REPO).as_posix(), "sha256": digest(BASE)},
        "candidateFbx": {"path": fbx.name, "sha256": digest(fbx)},
        "vertexCount": len(rest),
        "triangles": len(body.data.polygons),
        "connectedComponentSizes": components,
        "boneParents": actual_hierarchy,
        "maxImportedBoneHeadDriftUU": round(joints_drift, 8),
        "maxImportedBoneAxisDriftDegrees": round(basis_drift, 8),
        "maxImportedRestDriftUU": round(rest_drift, 8),
        "maxWeightsPerVertex": max(map(len, weights)),
        "dominantBoneVertices": dict(sorted(Counter(max(w, key=w.get) for w in weights).items())),
        "pinnedLampRegionVertices": len(lamp),
        "rootOnlyVertices": len(root_only),
        "lampAnchorIndices": anchor_indices,
        "boardRadiusLimitUU": BOARD_RADIUS_LIMIT_UU,
        "scaledBaseRadiusUU": round(base_radius, 6),
        "fighterScale": FIGHTER_SCALE,
        "probeRotations": POSES,
        "probeResults": trials,
    }
    if args.render:
        render_trials(scene, candidate, base, output)
    (output / "rig-probe.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
