"""Reproduce the footprint correction of the Achilles terminal clip."""

import argparse
import hashlib
import json
import math
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

sys.dont_write_bytecode = True

ENVELOPE = Path("docs/art-pipeline/evidence/tabletop-metal-miniatures-2026-11-27/scale-80/animation-envelope.json")
FPS = 24
INTERVALS = 21


def hash_file(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def checked(root, record):
    path = root / record["path"]
    assert hash_file(path) == record["sha256"], path
    return path


def write(path, report):
    path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")


def imported(path, animated):
    scene = bpy.context.scene
    before = set(scene.objects)
    bpy.ops.import_scene.fbx(filepath=str(path), use_anim=animated)
    created = set(scene.objects) - before
    arm, = (item for item in created if item.type == "ARMATURE")
    meshes = sorted((item for item in created if item.type == "MESH"), key=lambda m: m.name)
    return arm, meshes, created


def discrepancy(a, b):
    return float(np.max(np.abs(np.asarray(a) - np.asarray(b))))


def compatible(arm, moving):
    assert list(arm.data.bones.keys()) == list(moving.data.bones.keys())
    for original in arm.data.bones:
        other = moving.data.bones[original.name]
        assert (original.parent and original.parent.name) == (other.parent and other.parent.name)
    measured = [discrepancy(arm.matrix_world, moving.matrix_world)]
    measured.extend(discrepancy(bone.matrix_local, moving.data.bones[bone.name].matrix_local)
                    for bone in arm.data.bones)
    assert max(measured) < 1e-4
    return max(measured)


def coordinates(mesh, graph):
    evaluated = mesh.evaluated_get(graph)
    vertices = evaluated.data.vertices
    co = np.empty((len(vertices), 3), dtype=np.float32)
    vertices.foreach_get("co", co.ravel())
    matrix = np.asarray(evaluated.matrix_world, dtype=np.float64)
    return (co @ matrix[:3, :3].T + matrix[:3, 3]) * 100


def vertex_weights(mesh, index):
    return {mesh.vertex_groups[item.group].name: item.weight for item in mesh.data.vertices[index].groups
            if item.weight > 1e-6}


class Cast:
    def __init__(self, source, scale, pedestal):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        self.scene = bpy.context.scene
        self.scene.render.fps = FPS
        self.arm, self.meshes, _ = imported(source, False)
        self.scale = scale
        self.pedestal = pedestal
        self.weapon_points = [
            np.array([vertex.index for vertex in mesh.data.vertices
                      if vertex_weights(mesh, vertex.index).get("weapon.R", 0.0) > 0.9999])
            for mesh in self.meshes
        ]
        assert all(indices.size for indices in self.weapon_points)

    def sample(self, path, samples_per_frame, details=False):
        moving, _, objects = imported(path, True)
        binding_delta = compatible(self.arm, moving)
        animation = moving.animation_data
        start, end = map(float, animation.action.frame_range)
        assert end - start == INTERVALS
        data = self.arm.animation_data_create()
        data.action = animation.action
        data.action_slot = animation.action_slot
        rows = []
        try:
            for index in range(samples_per_frame * INTERVALS + 1):
                offset = index / samples_per_frame
                frame = start + offset
                base = math.floor(frame)
                self.scene.frame_set(base, subframe=frame-base)
                graph = bpy.context.evaluated_depsgraph_get()
                meshes = [coordinates(mesh, graph) for mesh in self.meshes]
                peaks = []
                weapon = np.concatenate([co[mask] for co, mask in zip(meshes, self.weapon_points, strict=True)])
                for mesh, co in zip(self.meshes, meshes, strict=True):
                    distances = np.linalg.norm(co[:, :2], axis=1)
                    extreme = int(distances.argmax())
                    peak = {"mesh": mesh.name, "radiusUU": float(distances[extreme]) * self.scale}
                    if details:
                        peak.update({"index": extreme, "weights": vertex_weights(mesh, extreme),
                                     "pointBeforeScaleUU": co[extreme].tolist()})
                    peaks.append(peak)
                row = {"frame": offset, "radii": peaks,
                       "radiusUU": max(self.pedestal, *(p["radiusUU"] for p in peaks)),
                       "minWeaponZBeforeScaleUU": float(weapon[:, 2].min())}
                if details:
                    arm = self.arm.evaluated_get(graph)
                    row["poses"] = {bone.name: np.asarray(bone.matrix).tolist() for bone in arm.pose.bones}
                    hand = arm.pose.bones["hand.R"].matrix
                    weapon_pose = arm.pose.bones["weapon.R"].matrix
                    row["grip"] = np.asarray(hand.inverted() @ weapon_pose).tolist()
                    row["heelUU"] = meshes[0][HEEL_INDEX].tolist()
                    row["tipUU"] = meshes[1][TIP_INDEX].tolist()
                rows.append(row)
        finally:
            self.arm.animation_data_clear()
            for item in objects:
                bpy.data.objects.remove(item, do_unlink=True)
        return rows, binding_delta


UPPER = "arm_upper.R"
LOWER = "arm_lower.R"
HAND = "hand.R"
WEAPON = "weapon.R"
CHAIN = (UPPER, LOWER, HAND)
MOVED = {*CHAIN, WEAPON}
HEEL_INDEX = 22025
TIP_INDEX = 167


def ease(time):
    value = min(1.0, max(0.0, (time - 7.0) / 7.0))
    return value * value * (3.0 - 2.0 * value)


def heel_point(meshes, graph):
    body, = (mesh for mesh in meshes if mesh.name == "SK_Achilles_H2_Body")
    assert vertex_weights(body, HEEL_INDEX).get(WEAPON) == 1.0
    return Vector(coordinates(body, graph)[HEEL_INDEX]) / 100


def reposition(arm, heel_world, angle):
    original = {bone.name: bone.matrix.copy() for bone in arm.pose.bones}
    world = arm.matrix_world.copy()
    world_inverse = world.inverted()
    shoulder_world = world @ original[UPPER].translation
    rotation = Quaternion((shoulder_world - heel_world).normalized(), angle)
    orientation = world.to_quaternion()
    local_rotation = orientation.inverted() @ rotation @ orientation
    destinations = {}
    for name in CHAIN:
        matrix = original[name]
        original_position = world @ matrix.translation
        position = heel_world + rotation @ (original_position - heel_world)
        destinations[name] = Matrix.LocRotScale(
            world_inverse @ position, local_rotation @ matrix.to_quaternion(), matrix.to_scale()
        )

    for name in CHAIN:
        bone = arm.data.bones[name]
        parent = bone.parent
        arm.pose.bones[name].matrix_basis = bone.convert_local_to_pose(
            destinations[name], bone.matrix_local,
            parent_matrix=destinations.get(parent.name, original[parent.name]),
            parent_matrix_local=parent.matrix_local, invert=True,
        )
    bpy.context.view_layer.update()
    assert (arm.pose.bones[HAND].matrix.translation - destinations[HAND].translation).length < 1e-5
    return (world @ destinations[HAND].translation - world @ original[HAND].translation).length * 100


def action_on_cast(arm, original):
    imported_arm, _, owned = imported(original, True)
    bind = compatible(arm, imported_arm)
    source = imported_arm.animation_data
    data = arm.animation_data_create()
    data.action, data.action_slot = source.action, source.action_slot
    first, last = map(float, source.action.frame_range)
    assert last - first == INTERVALS
    for item in owned:
        bpy.data.objects.remove(item, do_unlink=True)
    return first, bind


def write_keys(cast, action, poses):
    scene, arm = cast.scene, cast.arm
    scene.frame_start, scene.frame_end = 0, INTERVALS
    scene.render.fps = FPS
    scene.render.fps_base = 1.0
    arm.animation_data.action = action
    previous = {}
    for frame, row in enumerate(poses):
        for bone in arm.pose.bones:
            point, rotation, scale = row[bone.name].decompose()
            if bone.name in previous:
                rotation.make_compatible(previous[bone.name])
            previous[bone.name] = rotation.copy()
            bone.rotation_mode = "QUATERNION"
            bone.location = point
            bone.rotation_quaternion = rotation
            bone.scale = scale
            for channel in ("location", "rotation_quaternion", "scale"):
                bone.keyframe_insert(data_path=channel, frame=frame, group=bone.name)
    slot = arm.animation_data.action_slot
    for layer in action.layers:
        for strip in layer.strips:
            for curve in strip.channelbag(slot).fcurves:
                for key in curve.keyframe_points:
                    key.interpolation = "LINEAR"


def stats(before, after):
    fixed_error = []
    grips = []
    for original, candidate in zip(before, after, strict=True):
        assert original["frame"] == candidate["frame"]
        fixed_error.append(max(np.max(np.abs(np.asarray(matrix)-candidate["poses"][name]))
                               for name, matrix in original["poses"].items() if name not in MOVED))
        grips.append(np.max(np.abs(np.asarray(original["grip"])-candidate["grip"])))
    return {"sampleCount": len(after), "peakBeforeUU": max(r["radiusUU"] for r in before),
            "peakAfterUU": max(r["radiusUU"] for r in after),
            "maxUnchangedBoneMatrixDelta": float(max(fixed_error)), "maxGripMatrixDelta": float(max(grips)),
            "maxHeelDeltaUU": max(float(np.linalg.norm(np.asarray(a["heelUU"])-b["heelUU"]))
                                  for a, b in zip(before, after, strict=True))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True, type=Path)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--degrees", required=True, type=float)
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    assert bpy.app.background and args.degrees > 0
    sys.path.insert(0, str(args.repo.resolve() / "tools/tripo-pipeline/anim"))
    from clip_author import PRESET, export_clip

    envelope = json.loads((args.repo / ENVELOPE).read_bytes())
    asset = envelope["figures"]["Achilles"]
    receipt = asset["clips"]["DeathSettle"]
    source = checked(args.assets, asset["body"])
    original = checked(args.assets, {"path": receipt["source"], "sha256": receipt["sha256"]})
    cast = Cast(source, asset["scale"], asset["scaledPedestalRadiusUU"])
    baseline, _ = cast.sample(original, 8, details=True)
    start, baseline_bind = action_on_cast(cast.arm, original)
    poses = []
    planned_hand = []
    for frame in range(INTERVALS+1):
        cast.scene.frame_set(int(start) + frame)
        angle = math.radians(args.degrees) * ease(frame)
        shift = 0
        if angle:
            dgraph = bpy.context.evaluated_depsgraph_get()
            heel = heel_point(cast.meshes, dgraph)
            shift = reposition(cast.arm, heel, angle)
        planned_hand.append({"frame": frame, "angleDegrees": math.degrees(angle), "wristShiftUU": shift})
        poses.append({bone.name: bone.matrix_basis.copy() for bone in cast.arm.pose.bones})

    name = "AM_Achilles_DeathSettle_TabletopFitProbe"
    write_keys(cast, bpy.data.actions.new(name), poses)
    cast.scene.frame_set(0)
    for bone in cast.arm.pose.bones:
        bone.matrix_basis = Matrix.Identity(4)
    out = args.out.resolve()
    target = out / (name + ".fbx")
    if target.exists() or (out / "proof.json").exists():
        raise FileExistsError(f"Use a new output directory to preserve existing outputs: {out}")
    out.mkdir(parents=True, exist_ok=True)
    initial_scale = cast.arm.scale.copy()
    cast.arm.scale = (1., 1., 1.)
    bpy.context.view_layer.update()
    export_clip(cast.arm, cast.meshes, target, json.loads(PRESET.read_bytes()))
    cast.arm.scale = initial_scale
    bpy.context.view_layer.update()

    sampled, returned_bind = cast.sample(target, 8, details=True)
    summary = stats(baseline, sampled)
    summary.update({"baseScale": asset["scale"], "limitUU": envelope["limitUU"],
                    "baseRadiusUU": asset["scaledPedestalRadiusUU"], "armatureBindErrorBefore": baseline_bind,
                    "armatureBindErrorAfter": returned_bind,
                    "peakFootprintSampleFrame": max(sampled, key=lambda row: row["radiusUU"])["frame"],
                    "plannedMaximumRotationDegrees": args.degrees})
    summary["bodyAndWeaponPeakAfterUU"] = max(
        peak["radiusUU"] for row in sampled for peak in row["radii"]
    )
    summary["maxHeelDeltaAtGameScaleUU"] = summary["maxHeelDeltaUU"] * asset["scale"]
    terminal = [row for row in sampled if row["frame"] >= 17]
    summary["settledTipMotionAtGameScaleUU"] = max(
        float(np.linalg.norm(np.asarray(terminal[0]["tipUU"]) - row["tipUU"])) * asset["scale"]
        for row in terminal
    )
    summary["initialPoseMatrixDelta"] = max(
        float(np.max(np.abs(np.asarray(matrix) - sampled[0]["poses"][name])))
        for name, matrix in baseline[0]["poses"].items()
    )
    assert summary["peakAfterUU"] <= summary["limitUU"]
    assert summary["maxHeelDeltaAtGameScaleUU"] < 0.02
    assert summary["initialPoseMatrixDelta"] < 0.001
    assert summary["maxUnchangedBoneMatrixDelta"] < 0.0001
    assert summary["maxGripMatrixDelta"] < 0.0001
    compact = [{"frame": a["frame"], "radiusBeforeUU": a["radiusUU"], "radiusAfterUU": b["radiusUU"],
                "spearHeelBeforeUU": a["heelUU"], "spearHeelAfterUU": b["heelUU"],
                "minimumSpearZBeforeUU": a["minWeaponZBeforeScaleUU"],
                "minimumSpearZAfterUU": b["minWeaponZBeforeScaleUU"]}
               for a, b in zip(baseline, sampled, strict=True)]
    write(out/"proof.json", {"summary": summary, "plannedHand": planned_hand, "samples": compact})
    print("FIT", json.dumps(summary), flush=True)


if __name__ == "__main__":
    main()
