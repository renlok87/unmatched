"""An offline geometric fixture for the proposed 18-bone Wolf hierarchy."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Matrix, Quaternion, Vector

PAWS = ("fore.L", "fore.R", "hind.L", "hind.R")
CONTACT_TOL = 0.35
ROUNDTRIP_TOL = 0.05
BASE_RADIUS = 33.60
BALANCE = range(1, 31)
GESTURE = range(31, 61)

# Probe units correspond to intended UU for contact arithmetic.
# Blender authoring axes: +X is the figure's left, -Y forward, +Z up.
CORE = [
    ("root", None, (0, 0, 0), (0, 0, 5)),
    ("pelvis", "root", (0, 15, 22), (0, 6, 23)),
    ("chest", "pelvis", (0, -13, 24), (0, -21, 25)),
    ("neck", "chest", (0, -20, 25), (0, -24, 30)),
    ("head", "neck", (0, -24, 30), (0, -29, 30)),
    ("tail", "pelvis", (0, 18, 22), (0, 27, 13)),
]


def names(paw):
    front_back, side = paw.split(".")
    return [f"{front_back}_{segment}.{side}" for segment in ("upper", "lower", "paw")]


def bone_specs():
    specs = list(CORE)
    for label in PAWS:
        x = 9 if label.endswith(".L") else -9
        fore = label.startswith("fore.")
        y = -17 if fore else 18
        shoulder = (x, y, 23 if fore else 22)
        elbow = (x, y + 6, 11) if fore else (x, y - 6, 11)
        ankle = (x, y, 3)
        toe = (x, y - 3, 3)
        upper, lower, paw = names(label)
        specs.extend([
            (upper, "chest" if fore else "pelvis", shoulder, elbow),
            (lower, upper, elbow, ankle),
            (paw, lower, ankle, toe),
        ])
    return specs


def build_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.frame_end = 60
    scene.render.fps = 30
    armature = bpy.data.armatures.new("WolfQuadrupedProxy")
    rig = bpy.data.objects.new("WolfQuadrupedProxy", armature)
    scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    for name, parent, head, tail in bone_specs():
        bone = armature.edit_bones.new(name)
        bone.head, bone.tail = head, tail
        if parent:
            bone.parent = armature.edit_bones[parent]
    bpy.ops.object.mode_set(mode="OBJECT")

    vertices, faces, weights = [], [], []

    def box(center, half_size, groups):
        first = len(vertices)
        for z in (-1, 1):
            for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                vertices.append(tuple(Vector(center) + Vector((x * half_size[0], y * half_size[1], z * half_size[2]))))
                weights.append(groups)
        faces.extend([
            tuple(first + i for i in face)
            for face in ((3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4),
                         (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7))
        ])

    box((0, 0, 23), (6, 13, 4), {"pelvis": 0.4, "chest": 0.6})
    for name, _, head, tail in bone_specs():
        if name == "root":
            continue
        if "_paw." in name:
            box((head[0], head[1] - 1, 1.5), (2.3, 3.2, 1.5), {name: 1.0})
        else:
            center = (Vector(head) + Vector(tail)) / 2
            box(center, (2, 2, 2.5), {name: 1.0})
    data = bpy.data.meshes.new("WeightedContactGeometry")
    data.from_pydata(vertices, [], faces)
    data.update()
    body = bpy.data.objects.new("WeightedContactGeometry", data)
    scene.collection.objects.link(body)
    for name in sorted({name for row in weights for name in row}):
        body.vertex_groups.new(name=name)
    for index, row in enumerate(weights):
        for name, fraction in row.items():
            body.vertex_groups[name].add([index], fraction, "REPLACE")
    skin = body.modifiers.new("WolfProxySkin", "ARMATURE")
    skin.object = rig
    body.parent = rig
    return rig, body


def topology(rig):
    return {bone.name: bone.parent.name if bone.parent else None for bone in rig.data.bones}


def aim(rest, start, end):
    rotate = (rest.to_3x3() @ Vector((0, 1, 0))).rotation_difference((end - start).normalized())
    result = (rotate.to_matrix() @ rest.to_3x3()).to_4x4()
    result.translation = start
    return result


def solve_knee(start, end, length_1, length_2, preferred_knee):
    along = end - start
    distance = along.length
    if not abs(length_1 - length_2) < distance < length_1 + length_2:
        raise ValueError(f"Target requires stretching: start={start}, target={end}, distance={distance}")
    along.normalize()
    projection = (length_1 ** 2 - length_2 ** 2 + distance ** 2) / (2 * distance)
    bend = preferred_knee - start
    bend = (bend - along * bend.dot(along)).normalized()
    return start + along * projection + bend * math.sqrt(length_1 ** 2 - projection ** 2)


def pulse(frame, first, last):
    if first < frame < last:
        return math.sin(math.pi * (frame - first) / (last - first)) ** 2
    return 0.0


def pose_for(frame, bones):
    balance = pulse(frame, 1, 30)
    gesture = pulse(frame, 31, 60)
    turn = Quaternion((0, 0, 1), 0.075 * balance).to_matrix().to_4x4()
    tip = Quaternion((1, 0, 0), 0.18 * gesture).to_matrix().to_4x4()
    hips = Matrix.Translation((1.2 * balance, 0.8 * balance, -1.5 * balance - 0.8 * gesture)) @ turn
    chest_delta = Matrix.Translation((-1.1 * balance, -0.9 * balance - 2.0 * gesture, -1.9 * balance + 1.0 * gesture))
    chest_origin = bones["chest"].head_local
    chest = chest_delta @ Matrix.Translation(chest_origin) @ turn.inverted() @ tip @ Matrix.Translation(-chest_origin)
    world = {"root": bones["root"].matrix_local, "pelvis": hips @ bones["pelvis"].matrix_local,
             "chest": chest @ bones["chest"].matrix_local}
    for label in PAWS:
        upper, lower, paw = (bones[name] for name in names(label))
        torso = chest if label.startswith("fore.") else hips
        start = torso @ upper.head_local
        end = paw.head_local.copy()
        if label == "fore.L":
            amount = pulse(frame, 32, 50)
            end += Vector((1.3, -3.2, 3.0)) * amount
        if label == "fore.R":
            amount = pulse(frame, 41, 59)
            end += Vector((-1.1, -2.5, 2.5)) * amount
        knee = solve_knee(start, end, upper.length, lower.length, torso @ lower.head_local)
        world[upper.name] = aim(upper.matrix_local, start, knee)
        world[lower.name] = aim(lower.matrix_local, knee, end)
        world[paw.name] = paw.matrix_local.copy()
        world[paw.name].translation = end
    return world


def bake(rig):
    for frame in range(1, 61):
        world = pose_for(frame, rig.data.bones)
        for name, matrix in world.items():
            bone = rig.pose.bones[name]
            rest = bone.bone.matrix_local
            if bone.parent:
                relative = bone.parent.bone.matrix_local.inverted() @ rest
                bone.matrix_basis = relative.inverted() @ world[bone.parent.name].inverted() @ matrix
            else:
                bone.matrix_basis = rest.inverted() @ matrix
            for prop in ("location", "rotation_quaternion", "scale"):
                bone.keyframe_insert(prop, frame=frame, group=name)


def centroid(vertices):
    return sum(vertices, Vector()) / len(vertices)


def sample_scene(rig, mesh):
    scene = bpy.context.scene
    scene.frame_set(1)
    groups = {name: mesh.vertex_groups[names(name)[-1]].index for name in PAWS}
    soles = {}
    for name in PAWS:
        candidates = [
            vertex for vertex in mesh.data.vertices
            if any(group.group == groups[name] and group.weight > 0.99 for group in vertex.groups)
        ]
        plane = min((mesh.matrix_world @ vertex.co).z for vertex in candidates)
        soles[name] = [vertex.index for vertex in candidates if abs((mesh.matrix_world @ vertex.co).z - plane) < 0.001]
        if len(soles[name]) != 4:
            raise ValueError(f"Expected a single four-vertex contact quad for {name}: {soles[name]}")
    result = {}
    for frame in range(1, 61):
        scene.frame_set(frame)
        depsgraph = bpy.context.evaluated_depsgraph_get()
        evaluated = mesh.evaluated_get(depsgraph)
        geometry = evaluated.to_mesh()
        vertices = {
            name: [evaluated.matrix_world @ geometry.vertices[index].co for index in indices]
            for name, indices in soles.items()
        }
        evaluated.to_mesh_clear()
        poses = {bone.name: rig.matrix_world @ bone.matrix for bone in rig.pose.bones}
        result[frame] = (vertices, poses)
    return result


def weight_report(mesh):
    totals = [sum(group.weight for group in vertex.groups) for vertex in mesh.data.vertices]
    return {"vertices": len(totals), "max_sum_error": max(abs(total - 1) for total in totals),
            "unweighted_vertices": sum(total == 0 for total in totals),
            "blended_vertices": sum(len(vertex.groups) > 1 for vertex in mesh.data.vertices)}


def mesh_metrics(sample):
    baseline, pose = sample[1]
    summary = {}
    for label, frames, planted in (("diagonal_balance", BALANCE, PAWS), ("fore_gesture", GESTURE, PAWS[2:])):
        report = {}
        for paw in PAWS:
            origin = centroid(baseline[paw])
            centers = {frame: centroid(sample[frame][0][paw]) for frame in frames}
            peak_frame = max(centers, key=lambda frame: centers[frame].z)
            report[paw] = {
                "planted": paw in planted,
                "max_xy_drift_uu": max((centers[frame] - origin).xy.length for frame in frames),
                "max_abs_z_from_base_uu": max(abs(vertex.z) for frame in frames for vertex in sample[frame][0][paw]),
                "max_sole_vertex_displacement_uu": max(
                    (vertex - initial).length for frame in frames
                    for vertex, initial in zip(sample[frame][0][paw], baseline[paw])
                ),
                "start_error_uu": (centers[frames.start] - origin).length,
                "return_error_uu": (centers[frames.stop - 1] - origin).length,
                "peak_lift_uu": centers[peak_frame].z - origin.z,
                "peak_lift_frame": peak_frame,
                "min_z_uu": min(vertex.z for frame in frames for vertex in sample[frame][0][paw]),
            }
        summary[label] = {
            "frames_inclusive": [frames.start, frames.stop - 1],
            "paws": report,
            "max_chest_translation_uu": max(
                (sample[frame][1]["chest"].translation - pose["chest"].translation).length for frame in frames),
            "max_root_translation_uu": max(
                (sample[frame][1]["root"].translation - pose["root"].translation).length for frame in frames),
            "max_root_rotation_degrees": max(
                math.degrees(pose["root"].to_quaternion().rotation_difference(
                    sample[frame][1]["root"].to_quaternion()).angle) for frame in frames),
            "max_pose_start_or_return_uu": max(
                (sample[frame][1][bone].translation - matrix.translation).length
                for frame in (frames.start, frames.stop - 1) for bone, matrix in pose.items()),
        }
    return summary


def stance_report(sample):
    paws = sample[1][0]
    centers = {label: centroid(vertices) for label, vertices in paws.items()}
    outline = [centers[key] for key in ("fore.L", "fore.R", "hind.R", "hind.L")]
    area = abs(sum(first.x * second.y - second.x * first.y
                   for first, second in zip(outline, outline[1:] + outline[:1]))) / 2
    separations = [(centers[a] - centers[b]).xy.length for a in PAWS for b in PAWS if a < b]
    return {
        "centers_uu": {name: list(value) for name, value in centers.items()},
        "support_area_uu2": area,
        "min_centroid_separation_uu": min(separations),
        "max_sole_vertex_radius_uu": max(vertex.xy.length for vertices in paws.values() for vertex in vertices),
        "fore_hind_ordered": max(centers[paw].y for paw in PAWS[:2]) < min(centers[paw].y for paw in PAWS[2:]),
        "left_right_ordered": all(centers[f"{end}.L"].x > centers[f"{end}.R"].x for end in ("fore", "hind")),
    }


def section(rig, mesh, sample, check_topology):
    anim = mesh_metrics(sample)
    stance = stance_report(sample)
    weights = weight_report(mesh)
    topo_status, topo_details = check_topology(topology(rig))
    all_paw_metrics = [paw for scenario in anim.values() for paw in scenario["paws"].values()]
    peaks = anim["fore_gesture"]["paws"]
    checks = {
        "strict_18_bone_topology": topo_status == "pass" and len(rig.data.bones) == 18,
        "normalized_vertex_weights": weights["max_sum_error"] <= 0.0001 and weights["unweighted_vertices"] == 0,
        "four_distinct_sole_patches": stance["min_centroid_separation_uu"] > 0.70
        and stance["fore_hind_ordered"] and stance["left_right_ordered"]
        and stance["support_area_uu2"] > 0 and stance["max_sole_vertex_radius_uu"] <= BASE_RADIUS,
        "all_designated_plants_stable": all(
            max(paw["max_sole_vertex_displacement_uu"], paw["max_abs_z_from_base_uu"]) <= CONTACT_TOL
            for paw in all_paw_metrics if paw["planted"]),
        "no_sole_penetration": all(paw["min_z_uu"] >= -CONTACT_TOL for paw in all_paw_metrics),
        "independent_fore_lift": peaks["fore.L"]["peak_lift_uu"] >= 2 and peaks["fore.R"]["peak_lift_uu"] >= 2
        and peaks["fore.L"]["peak_lift_frame"] + 5 < peaks["fore.R"]["peak_lift_frame"],
        "nontrivial_torso_motion": all(value["max_chest_translation_uu"] >= 1 for value in anim.values()),
        "root_stays_fixed": all(value["max_root_translation_uu"] <= 0.005
                               and value["max_root_rotation_degrees"] <= 0.05 for value in anim.values()),
        "starts_and_returns_to_rest": all(value["max_pose_start_or_return_uu"] <= 0.01 for value in anim.values())
        and all(max(paw["start_error_uu"], paw["return_error_uu"]) <= 0.01 for paw in all_paw_metrics),
    }
    return {"checks": checks, "bone_count": len(rig.data.bones), "topology": topo_details, "stance": stance,
            "weights": weights, "animation": anim}


def roundtrip(rig, mesh, path):
    bpy.ops.object.select_all(action="DESELECT")
    rig.select_set(True)
    mesh.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.export_scene.fbx(
        filepath=str(path), use_selection=True, object_types={"ARMATURE", "MESH"}, add_leaf_bones=False,
        bake_anim=True, bake_anim_use_all_bones=True, bake_anim_use_nla_strips=False,
        bake_anim_use_all_actions=False, bake_anim_simplify_factor=0, bake_anim_step=1)
    bpy.data.objects.remove(mesh, do_unlink=True)
    bpy.data.objects.remove(rig, do_unlink=True)
    bpy.ops.import_scene.fbx(filepath=str(path), use_anim=True, anim_offset=0.0)
    imported_rig = next(obj for obj in bpy.context.scene.objects if obj.type == "ARMATURE")
    imported_mesh = next(obj for obj in bpy.context.scene.objects if obj.type == "MESH")
    return imported_rig, imported_mesh


def run():
    arguments = argparse.ArgumentParser(description=__doc__)
    arguments.add_argument("--repo", type=Path, required=True)
    arguments.add_argument("--out", type=Path, required=True)
    args = arguments.parse_args(sys.argv[sys.argv.index("--") + 1:])
    rules = args.repo / "tools" / "tripo-pipeline" / "anim"
    sys.path.insert(0, str(rules))
    sys.dont_write_bytecode = True
    import rig_rules

    expected = {name: parent for name, parent, _, _ in bone_specs()}

    def check_topology(value):
        return rig_rules.skeleton_contract_verdict(value, expected, {}, strict_bones=True)

    wrong_parent = dict(expected, **{"fore_paw.L": "hind_lower.L"})
    missing = {key: value for key, value in expected.items() if key != "hind_paw.R"}
    extra = dict(expected, unsupported_leaf="tail")
    negatives = {
        name: {"rejected": status == "fail", **details}
        for name, (status, details) in (
            ("wrong_parent", check_topology(wrong_parent)), ("missing_paw", check_topology(missing)),
            ("unexpected_leaf", check_topology(extra)))
    }
    rig, mesh = build_scene()
    bake(rig)
    pre_sample = sample_scene(rig, mesh)
    report = {
        "scope": "Geometric offline hypothesis fixture. No production mesh, Unreal, or pipeline acceptance.",
        "blender": bpy.app.version_string,
        "units": "Probe units for distances. Base reference plane z=0; radius 33.60.",
        "contact_tolerance_uu": CONTACT_TOL,
        "candidate_topology": expected,
        "rig_rules_sha256": hashlib.sha256((rules / "rig_rules.py").read_bytes()).hexdigest(),
        "negative_topology_controls": negatives,
        "source": section(rig, mesh, pre_sample, check_topology),
    }
    args.out.mkdir(parents=True, exist_ok=True)
    fbx = args.out / "weighted-proxy.fbx"
    rig, mesh = roundtrip(rig, mesh, fbx)
    post_sample = sample_scene(rig, mesh)
    report["fbx_reimport"] = section(rig, mesh, post_sample, check_topology)
    differences = {
        paw: max(
            (centroid(pre_sample[frame][0][paw]) - centroid(post_sample[frame][0][paw])).length
            for frame in range(1, 61)
        ) for paw in PAWS
    }
    report["fbx_roundtrip_centroid_error_uu"] = differences
    report["fbx_roundtrip_centroids_preserved"] = max(differences.values()) <= ROUNDTRIP_TOL
    report["fbx_sha256"] = hashlib.sha256(fbx.read_bytes()).hexdigest()
    report["pass"] = all(control["rejected"] for control in negatives.values()) and all(
        all(report[key]["checks"].values()) for key in ("source", "fbx_reimport")
    ) and report["fbx_roundtrip_centroids_preserved"]
    report_file = args.out / "probe-results.json"
    report_file.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"WOLF_QUADRUPED_PROBE {'PASS' if report['pass'] else 'FAIL'}: {report_file}")
    if not report["pass"]:
        raise RuntimeError("One or more fixture checks failed")


if __name__ == "__main__":
    run()
