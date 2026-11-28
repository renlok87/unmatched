"""Exercise the proposed 24-bone Jabberwock hierarchy on a weighted proxy."""

import argparse
import json
import math
from pathlib import Path
import runpy
import sys

import bpy
from mathutils import Matrix, Vector

RADIUS = 0.8 * 84 / 2
TOLERANCE = 0.05
SIDES = ("L", "R")
CORE = (
    ("root", None, (0, 0, 0), (0, 0, 5)),
    ("pelvis", "root", (0, 8, 19), (0, 1, 22)),
    ("chest", "pelvis", (0, 0, 25), (0, -4, 30)),
    ("neck_lower", "chest", (0, -3, 31), (0, -8, 42)),
    ("neck_upper", "neck_lower", (0, -8, 42), (0, -11, 51)),
    ("head", "neck_upper", (0, -11, 51), (0, -21, 51)),
    ("tail_base", "pelvis", (0, 10, 18), (0, 21, 9)),
    ("tail_tip", "tail_base", (0, 21, 9), (3, 28, 5)),
)
CLIPS = {"Idle": range(1, 25), "LungeAttack": range(25, 65),
         "HitReact": range(65, 89), "DeathSettle": range(89, 121)}


def hierarchy():
    result = list(CORE)
    for side, sign in zip(SIDES, (1, -1)):
        def rig_point(x, y, z):
            return (sign * x, y, z)

        for branch, parent, points in (
            ("fore", "chest", [(8, -3, 26), (16, -7, 19), (13, -16, 17), (13, -20, 15)]),
            ("hind", "pelvis", [(7, 8, 19), (20, 5, 11), (19, 10, 3), (19, 5, 3)]),
            ("wing", "chest", [(8, 4, 27), (16, 8, 43), (26, 11, 23)]),
        ):
            segments = ("upper", "tip") if branch == "wing" else ("upper", "lower", "paw")
            for segment, head, tail in zip(segments, points, points[1:]):
                name = f"{branch}_{segment}.{side}"
                result.append((name, parent, rig_point(*head), rig_point(*tail)))
                parent = name
    return result


def make_proxy(specs):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps = 30
    scene.frame_end = 120
    rig = bpy.data.objects.new("SKEL_UM_JabberwockProxy", bpy.data.armatures.new("JabberwockProxy"))
    scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    for name, parent, head, tail in specs:
        bone = rig.data.edit_bones.new(name)
        bone.head, bone.tail = head, tail
        if parent:
            bone.parent = rig.data.edit_bones[parent]
    bpy.ops.object.mode_set(mode="OBJECT")

    vertices, faces, weights = [], [], []

    def box(center, half_size, groups):
        start = len(vertices)
        for z in (-1, 1):
            for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                vertices.append(tuple(Vector(center) + Vector((x * half_size[0], y * half_size[1], z * half_size[2]))))
                weights.append(groups)
        for face in ((3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
            faces.append(tuple(start + index for index in face))

    box((0, 3, 22), (7, 8, 5), {"pelvis": 0.5, "chest": 0.5})
    for name, _, head, tail in specs[1:]:
        center = (Vector(head) + Vector(tail)) / 2
        half_size = (2, 2, 2)
        if name.startswith("hind_paw."):
            center.z = 1.5
            half_size = (3, 4, 1.5)
        elif name.startswith("wing_tip."):
            center = Vector(tail)
            half_size = (1.8, 2, 2.5)
        elif name == "head":
            half_size = (5, 4, 4)
        box(center, half_size, {name: 1.0})

    data = bpy.data.meshes.new("JabberwockWeightedProxy")
    data.from_pydata(vertices, [], faces)
    data.update()
    mesh = bpy.data.objects.new(data.name, data)
    scene.collection.objects.link(mesh)
    for name in sorted({name for row in weights for name in row}):
        mesh.vertex_groups.new(name=name)
    for index, row in enumerate(weights):
        for name, weight in row.items():
            mesh.vertex_groups[name].add([index], weight, "REPLACE")
    modifier = mesh.modifiers.new("Skin", "ARMATURE")
    modifier.object = rig
    mesh.parent = rig
    return rig, mesh


def animate(rig, specs, pulse, aim, solve_knee):
    bones = rig.data.bones
    rest = {bone.name: bone.matrix_local for bone in bones}
    for frame in range(1, 121):
        idle = pulse(frame, 1, 24)
        reach = {"L": pulse(frame, 25, 37), "R": pulse(frame, 38, 50)}
        lunge = pulse(frame, 51, 64)
        hit = pulse(frame, 65, 88)
        settle = min(1.0, max(0.0, (frame - 89) / 18))
        settle = settle * settle * (3 - 2 * settle)
        hips = Matrix.Translation((0, 0, -0.4 * idle - 0.7 * lunge - 3.0 * settle))
        chest = Matrix.Translation((0.7 * hit, -2 * lunge + 0.9 * hit, 0.7 * idle + 0.8 * lunge - 4.0 * settle))
        world = {"root": rest["root"], "pelvis": hips @ rest["pelvis"], "chest": chest @ rest["chest"]}
        for side, sign in zip(SIDES, (1, -1)):
            for branch, torso in (("fore", chest), ("hind", hips)):
                upper, lower, paw = (bones[f"{branch}_{segment}.{side}"] for segment in ("upper", "lower", "paw"))
                start = torso @ upper.head_local
                end = paw.head_local.copy()
                if branch == "fore":
                    end = chest @ end + Vector((0.6 * sign, -3.5, 2.3)) * reach[side]
                knee = solve_knee(start, end, upper.length, lower.length, torso @ lower.head_local)
                world[upper.name] = aim(rest[upper.name], start, knee)
                world[lower.name] = aim(rest[lower.name], knee, end)
                world[paw.name] = rest[paw.name].copy()
                world[paw.name].translation = end

        for name, parent, *_ in specs:
            if name not in world:
                world[name] = world[parent] @ rest[parent].inverted() @ rest[name]
            if name.startswith("wing_upper."):
                angle = 0.23 * hit if name.endswith(".L") else -0.05 * pulse(frame, 73, 88)
                hinge = world[name].translation
                world[name] = Matrix.Translation(hinge) @ Matrix.Rotation(angle, 4, "Y") @ Matrix.Translation(-hinge) @ world[name]
            pose = rig.pose.bones[name]
            parent_rest = rest[parent] if parent else Matrix.Identity(4)
            parent_world = world[parent] if parent else Matrix.Identity(4)
            pose.matrix_basis = rest[name].inverted() @ parent_rest @ parent_world.inverted() @ world[name]
            for field in ("location", "rotation_quaternion", "scale"):
                pose.keyframe_insert(field, frame=frame, group=name)


def sample(rig, mesh):
    scene = bpy.context.scene
    scene.frame_set(1)
    group_vertices = {group.name: [] for group in mesh.vertex_groups}
    for vertex in mesh.data.vertices:
        for weight in vertex.groups:
            if weight.weight > 0.99:
                group_vertices[mesh.vertex_groups[weight.group].name].append(vertex.index)
    soles = {side: [i for i in group_vertices[f"hind_paw.{side}"] if abs((mesh.matrix_world @ mesh.data.vertices[i].co).z) < 0.01]
             for side in SIDES}
    assert all(len(indices) >= 4 for indices in soles.values()), soles
    result = {}
    for frame in range(1, 121):
        scene.frame_set(frame)
        evaluated = mesh.evaluated_get(bpy.context.evaluated_depsgraph_get())
        geometry = evaluated.to_mesh()
        points = [evaluated.matrix_world @ vertex.co for vertex in geometry.vertices]
        evaluated.to_mesh_clear()
        result[frame] = (points, (rig.matrix_world @ rig.pose.bones["root"].matrix).translation)
    return result, group_vertices, soles


def metrics(samples, groups, soles):
    baseline, root = samples[1]

    def displacement(frame, indices):
        return max((samples[frame][0][i] - baseline[i]).length for i in indices)

    def box_gap(frame, first, second):
        points = samples[frame][0]
        areas = ([points[index] for index in first], [points[index] for index in second])
        intervals = [[(min(point[axis] for point in area), max(point[axis] for point in area)) for axis in range(3)] for area in areas]
        return math.sqrt(sum(max(0.0, a[0] - b[1], b[0] - a[1]) ** 2 for a, b in zip(*intervals)))

    clips = {name: {
        "max_radius_uu": max(point.xy.length for frame in frames for point in samples[frame][0]),
        "max_hind_drift_uu": {side: max(displacement(frame, soles[side]) for frame in frames) for side in SIDES},
        "max_root_drift_uu": max((samples[frame][1] - root).length for frame in frames),
        "end_delta_uu": displacement(frames.stop - 1, range(len(baseline))),
    } for name, frames in CLIPS.items()}
    for side, frames in zip(SIDES, (range(25, 38), range(38, 51))):
        clips["LungeAttack"][f"{side}_hand_reach_uu"] = max(displacement(frame, groups[f"fore_paw.{side}"]) for frame in frames)
        clips["LungeAttack"][f"{side}_wing_drift_during_reach_uu"] = max(displacement(frame, groups[f"wing_tip.{side}"]) for frame in frames)
        clips["HitReact"][f"{side}_wing_peak_uu"] = max(displacement(frame, groups[f"wing_tip.{side}"]) for frame in CLIPS["HitReact"])
    clips["DeathSettle"]["hold_drift_uu"] = max((point - samples[107][0][index]).length for frame in range(107, 121) for index, point in enumerate(samples[frame][0]))
    clips["DeathSettle"]["head_lowered_uu"] = max(baseline[index].z - samples[120][0][index].z for index in groups["head"])
    gaps = {}
    for side in SIDES:
        wing = groups[f"wing_tip.{side}"] + groups[f"wing_upper.{side}"]
        for other in (f"fore_paw.{side}", "head", "tail_tip"):
            gaps[f"wing.{side}/{other}"] = min(box_gap(frame, wing, groups[other]) for frame in samples)
    return clips, gaps


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    helpers = runpy.run_path(str(args.repo / "docs/art-pipeline/rig/quadruped-probe-2026-11-28/probe_quadruped.py"))
    specs = hierarchy()
    expected = {name: parent for name, parent, *_ in specs}
    assert len(expected) == 24
    rig, mesh = make_proxy(specs)
    animate(rig, specs, helpers["pulse"], helpers["aim"], helpers["solve_knee"])
    assert helpers["topology"](rig) == expected
    original, _ = metrics(*sample(rig, mesh))
    args.out.mkdir(parents=True, exist_ok=True)
    fbx = args.out / "weighted-proxy.fbx"
    bpy.ops.export_scene.fbx(filepath=str(fbx), object_types={"ARMATURE", "MESH"}, add_leaf_bones=False,
                             bake_anim=True, bake_anim_use_nla_strips=False, bake_anim_use_all_actions=False,
                             bake_anim_simplify_factor=0.0)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(fbx), anim_offset=0.0)
    rig, = [obj for obj in bpy.context.scene.objects if obj.type == "ARMATURE"]
    mesh, = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
    assert helpers["topology"](rig) == expected
    clips, gaps = metrics(*sample(rig, mesh))
    weight = helpers["weight_report"](mesh)
    checks = {
        "normalized_weights": weight["unweighted_vertices"] == 0 and weight["max_sum_error"] < 0.001,
        "hind_contacts_and_root": all(max(row["max_hind_drift_uu"].values()) < TOLERANCE and row["max_root_drift_uu"] < TOLERANCE for row in clips.values()),
        "radius": all(row["max_radius_uu"] <= RADIUS for row in clips.values()),
        "fore_wing_independence": all(clips["LungeAttack"][f"{side}_hand_reach_uu"] > 3 and clips["LungeAttack"][f"{side}_wing_drift_during_reach_uu"] < TOLERANCE for side in SIDES),
        "wing_asymmetry": clips["HitReact"]["L_wing_peak_uu"] - clips["HitReact"]["R_wing_peak_uu"] > 2,
        "proxy_clearance": min(gaps.values()) > 0,
        "loops_and_low_hold": all(clips[name]["end_delta_uu"] < TOLERANCE for name in ("Idle", "LungeAttack", "HitReact")) and clips["DeathSettle"]["hold_drift_uu"] < TOLERANCE and clips["DeathSettle"]["head_lowered_uu"] > 3,
        "fbx_motion_readback": all(
            abs(value - original[name][metric]) < TOLERANCE
            for name, row in clips.items() for metric, value in row.items() if isinstance(value, float)
        ),
    }
    report = {"asset_id": "ASSET-THE-JABBERWOCK-001", "production_eligible": False,
              "basis": "weighted proxy, one Blender FBX round-trip, 120 integer frames",
              "hierarchy": expected, "radius_limit_uu": RADIUS, "weight": weight,
              "fbx_readback": clips, "min_proxy_aabb_gap_uu": gaps, "checks": checks}
    (args.out / "probe-results.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    if not all(checks.values()):
        raise RuntimeError(f"Proxy checks failed: {[name for name, passed in checks.items() if not passed]}")


if __name__ == "__main__":
    main()
