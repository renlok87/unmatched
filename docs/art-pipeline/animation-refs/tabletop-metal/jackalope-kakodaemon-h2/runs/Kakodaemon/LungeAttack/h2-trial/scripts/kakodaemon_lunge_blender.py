"""Author and re-read the bounded Kakodaemon LungeAttack on the approved H2 rig."""
import argparse
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree
import numpy as np

parser = argparse.ArgumentParser()
parser.add_argument("phase", choices=("author", "readback"))
parser.add_argument("--repo", type=Path, required=True)
parser.add_argument("--out", type=Path, required=True)
parser.add_argument("--review", type=Path, required=True)
parser.add_argument("--region-weight", type=float, default=.85, choices=(.85, .70))
args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
repo, out = args.repo.resolve(strict=True), args.out.resolve(strict=True)
if out.is_relative_to(repo):
    raise ValueError("Use an isolated scratch directory for all Blender outputs")
sys.dont_write_bytecode = True
sys.path.insert(0, str(repo / "tools/art/tabletop_metal"))
sys.path.insert(0, str(repo / "tools/tripo-pipeline/anim"))
from author_cobble_and_fog_casts import core
from clip_author import export_clip
from measure_creature_probe_transitions import positions, sha, track_local_quaternions
from rig_probe_common import import_geometry, smoothstep, weight_readback

name = "AM_Kakodaemon_LungeAttack_FlowCueTrial"
blend = out / f"{name}.blend"
fbx = out / f"{name}.fbx"
scale = 1.56521737575531
fps, last, hold, contact = 24, 14, 13, 7
source_body = repo / "art/pipeline-candidates/ASSET-KAKODAEMON-001/20261128-h2-seam-repair/export/SK_Kakodaemon_TabletopMetal.fbx"
source_base = repo / "art/pipeline-candidates/ASSET-KAKODAEMON-001/20261128-h2-tripo/export/SM_Kakodaemon_TabletopMetal_Base.fbx"
review_path = args.review.resolve(strict=True)
review = json.loads(review_path.read_bytes())
cue = review["boundedConcept"]
assert review["decision"] == "retake" and review["winner"] is None
assert cue["variant"] == "A" and cue["motionCues"][0]["frames"] == [62, 68]
reference = repo / cue["video"]
expected = {
    source_body: "c099d133cf26084488e9a00ce9c5d351b4251562d1c7d4a9ce6a7b71de8e7afe",
    source_base: "df2729809e26547fbde1339b54b77955aa2bc7076ff85b5840e75664665d1e51",
    reference: cue["sha256"],
}
for file, expected_hash in expected.items():
    assert sha(file) == expected_hash, file


def write_json(filename, data):
    (out / filename).write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8", newline="\n")


def pulse(frame, begin, peak, end):
    return smoothstep(begin, peak, frame) * (1.0 - smoothstep(peak, end, frame))


def frame_set(scene, frame):
    whole = math.floor(frame)
    scene.frame_set(whole, subframe=frame - whole)


def tracks(arm):
    data = arm.animation_data
    return tuple(data.action.layers[0].strips[0].channelbag(data.action_slot).fcurves)


def prepare():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    body, arm = import_geometry(source_body)
    base, base_arm = import_geometry(source_base)
    assert arm is not None and base_arm is None and len(arm.data.bones) == 10
    return body, arm, base


def author():
    body, arm, base = prepare()
    scene = bpy.context.scene
    scene.render.fps, scene.render.fps_base = fps, 1.0
    scene.frame_start, scene.frame_end = 1, last + 1
    arm.animation_data_create()
    action = bpy.data.actions.new(name)
    arm.animation_data.action = action
    scene.timeline_markers.new("CONTACT_F07", frame=contact + 1)
    for frame in range(last + 1):
        scene.frame_set(frame + 1)
        for bone in arm.pose.bones:
            bone.rotation_mode = "QUATERNION"
            bone.rotation_quaternion = Quaternion()
            bone.location = (0, 0, 0)
            bone.scale = (1, 1, 1)
        load = pulse(frame, 0, 2, 4)
        release = pulse(frame, 3, contact, hold)
        rotations = [
            ("arm_upper.R", (1, 0, 0), -6.0 * release),
            ("arm_upper.R", (0, 1, 0), 4.0 * release),
            ("arm_lower.R", (0, 1, 0), 14.0 * release - 3.0 * load),
        ]
        for bone, rotation in track_local_quaternions(arm, rotations).items():
            arm.pose.bones[bone].rotation_quaternion = rotation
        for bone in arm.pose.bones:
            for path in ("location", "rotation_quaternion", "scale"):
                bone.keyframe_insert(data_path=path, frame=frame + 1, group=bone.name)

    curves = tracks(arm)
    assert len(curves) == 100
    for curve in curves:
        assert len(curve.keyframe_points) == last + 1
        for key in curve.keyframe_points:
            key.interpolation = "LINEAR"
        curve.update()
    scene.frame_set(1)
    arm["source_cue"] = "Flow A f62–68: short one-arm downward release timing only."
    arm["contact_game_frame"] = contact
    arm["striking_arm"] = "R"
    arm["neutral_hold_first_game_frame"] = hold
    bpy.ops.wm.save_as_mainfile(filepath=str(blend), check_existing=False, compress=True)
    matrix = Matrix.Scale(100.0, 4) @ arm.matrix_world.copy()
    units = matrix.to_scale()
    assert max(units) - min(units) < 1e-6 and units.x > 0
    slot = arm.animation_data.action_slot
    arm.animation_data.action = None
    scene.frame_set(1)
    arm.matrix_world = Matrix.Identity(4)
    core.transform_for_fbx(scene, arm, (), matrix)
    for curve in curves:
        if curve.data_path.endswith(".location"):
            for key in curve.keyframe_points:
                key.co.y *= units.x
            curve.update()
    arm.animation_data.action = action
    arm.animation_data.action_slot = slot
    scene.frame_set(1)
    preset = core.load_preset(repo / "blender/_tools/presets/UM_FBX_v1.json")
    export_clip(arm, [], fbx, preset)
    write_json("authoring.json", {
        "status": "exported", "scope": "Isolated animation preview, root and base unchanged",
        "asset": name, "bodySha256": expected[source_body], "baseSha256": expected[source_base],
        "reference": {"sha256": expected[reference], "reviewSha256": sha(review_path),
                      "variant": "A", "frames": [62, 68], "fps": fps, "scope": "release timing only"},
        "keys": last + 1, "intervals": last, "fps": fps, "durationSeconds": last / fps,
        "neutralHoldFrames": [hold, last], "contactGameFrame": contact, "contactBlenderMarkerFrame": contact + 1,
        "strikingArm": "R", "passiveArm": "L",
        "activeBones": ["arm_upper.R", "arm_lower.R"],
        "releaseWorldAxisAngleDegrees": {"upperX": -6.0, "upperY": 4.0, "lowerY": 14.0},
        "loadLowerYDegrees": -3.0,
        "fbxSha256": sha(fbx), "blendSha256": sha(blend),
        "objects": {"skeletalMesh": body.name, "armature": arm.name, "pedestal": base.name},
    })
    print("KAKODAEMON_LUNGE_EXPORTED", sha(fbx), flush=True)


def select_parts(mesh, groups, specification):
    mesh.calc_loop_triangles()
    triangles = np.asarray([tri.vertices[:] for tri in mesh.loop_triangles], dtype=np.int32)
    out_parts = {}
    for part, names in specification.items():
        weight = sum(groups[bone] for bone in names)
        chosen = triangles[(weight[triangles] >= args.region_weight).all(axis=1)]
        unique, indices = np.unique(chosen, return_inverse=True)
        assert len(chosen) and len(unique), part
        out_parts[part] = unique, indices.reshape(-1, 3).tolist()
    return out_parts


def measure(parts, pairs, vertices, observed, frame):
    meshes = {}
    for part, (indices, triangles) in parts.items():
        points = vertices[indices].tolist()
        meshes[part] = BVHTree.FromPolygons(points, triangles, all_triangles=True), points
    for a, b in pairs:
        tree_a, points_a = meshes[a]
        tree_b, points_b = meshes[b]
        result = observed[f"{a}/{b}"]
        clashes = len(tree_a.overlap(tree_b))
        result["triangleOverlapsMax"] = max(clashes, result["triangleOverlapsMax"])
        distance = result["minimumVertexTriangleDistanceUU"]
        if clashes:
            distance = 0.0
        else:
            for points, opposing_tree in ((points_a, tree_b), (points_b, tree_a)):
                for point in points:
                    hit = opposing_tree.find_nearest(point, distance)
                    if hit[0] is not None:
                        distance = min(distance, hit[3])
        if distance < result["minimumVertexTriangleDistanceUU"]:
            result["minimumVertexTriangleDistanceUU"] = distance
            result["nearestFrame"] = frame


def readback():
    meta = json.loads((out / "authoring.json").read_bytes())
    assert meta["blendSha256"] == sha(blend) and meta["fbxSha256"] == sha(fbx)
    bpy.ops.wm.open_mainfile(filepath=str(blend), load_ui=False)
    objects = meta["objects"]
    body, arm, base = (bpy.data.objects[objects[key]] for key in ("skeletalMesh", "armature", "pedestal"))
    scene = bpy.context.scene
    assert scene.render.fps / scene.render.fps_base == fps
    assert tuple(arm.animation_data.action.frame_range) == (1.0, last + 1.0)
    parents = {b.name: b.parent.name if b.parent else None for b in arm.data.bones}
    bind = {b.name: np.asarray(arm.matrix_world @ b.matrix_local) for b in arm.data.bones}
    frames = [i / 4 for i in range(last * 4 + 1)]
    authored = []
    for frame in frames:
        frame_set(scene, 1 + frame)
        authored.append(positions(body) * scale)
    arm.animation_data_clear()
    frame_set(scene, 1.0)
    stock = positions(body) * scale
    stock_base = positions(base) * scale
    weights = weight_readback(body)
    groups = {bone: np.asarray([entry.get(bone, 0.0) for entry in weights]) for bone in parents}
    fixed = groups["root"] + groups["smoke"] >= .9999
    hand = {side: groups[f"hand.{side}"] >= .65 for side in ("R", "L")}
    passive_surface = (groups["hand.L"] + groups["arm_lower.L"] + groups["arm_upper.L"]) >= .9999
    assert int(passive_surface.sum()) > 100
    neutral_strike_center = np.median(stock[hand["R"]], axis=0)
    support = (stock[:, 2] < stock[:, 2].min() + .3 * scale) & (groups["root"] > .95)
    assert int(fixed.sum()) == 4482 and int(support.sum()) == 243
    part_groups = {"rightHand": ("hand.R",), "leftHand": ("hand.L",),
                   "rightDistal": ("hand.R", "arm_lower.R"), "leftDistal": ("hand.L", "arm_lower.L"),
                   "lowerSmoke": ("root", "smoke"), "headWithHorns": ("head",), "chest": ("spine",),
                   "trunk": ("root", "smoke", "spine", "head")}
    parts = select_parts(body.data, groups, part_groups)
    pairs = (("rightHand", "lowerSmoke"), ("rightHand", "headWithHorns"), ("rightHand", "chest"),
             ("rightHand", "trunk"), ("rightHand", "leftHand"), ("rightDistal", "trunk"),
             ("rightDistal", "leftDistal"), ("leftDistal", "trunk"))
    clearance = {f"{a}/{b}": {"triangleOverlapsMax": 0, "minimumVertexTriangleDistanceUU": 100.0} for a, b in pairs}
    before = set(bpy.context.scene.objects)
    bpy.ops.import_scene.fbx(filepath=str(fbx), use_anim=True)
    imported, = set(bpy.context.scene.objects) - before
    assert imported.type == "ARMATURE"
    assert parents == {b.name: b.parent.name if b.parent else None for b in imported.data.bones}
    start, end = imported.animation_data.action.frame_range
    assert end - start == last and scene.render.fps / scene.render.fps_base == fps
    assert all(len(curve.keyframe_points) == last + 1 for curve in tracks(imported))
    for modifier in body.modifiers:
        if modifier.type == "ARMATURE":
            assert modifier.object == arm
            modifier.object = imported
    imported_bind = {b.name: np.asarray(imported.matrix_world @ b.matrix_local) for b in imported.data.bones}
    bind_offset = max(float(np.linalg.norm((imported_bind[b][:3, 3] - bind[b][:3, 3]) * 100 * scale)) for b in parents)
    assert bind_offset < .01, bind_offset
    deck_top = float(stock_base[:, 2].max())
    trace = []
    frame_set(scene, start)
    stationary = ("root", "smoke", "spine", "head", "arm_upper.L", "arm_lower.L", "hand.L")
    neutral_bones = {part: np.asarray(imported.matrix_world @ imported.pose.bones[part].matrix).copy()
                     for part in stationary}
    neutral_surface = positions(body) * scale
    for index, frame in enumerate(frames):
        frame_set(scene, start + frame)
        deformed = positions(body) * scale
        drift = np.linalg.norm(deformed - stock, axis=1)
        off = {part: float(np.max(np.abs(np.asarray(imported.matrix_world @ imported.pose.bones[part].matrix) - matrix)))
               for part, matrix in neutral_bones.items()}
        strike_delta = np.median(deformed[hand["R"]], axis=0) - neutral_strike_center
        wrist_xy = {side: [(imported.matrix_world @ imported.pose.bones[f"hand.{side}"].head)[axis] * 100 * scale
                           for axis in range(2)] for side in ("R", "L")}
        item = {"frame": frame, "maxSurfaceDeltaUU": float(drift.max()), "maxFixedGroupDriftUU": float(drift[fixed].max()),
                "maxPassiveArmSurfaceDeltaUU": float(drift[passive_surface].max()),
                "maxDeltaFromFrame0UU": float(np.linalg.norm(deformed - neutral_surface, axis=1).max()),
                "soleDriftUU": float(drift[support].max()), "baseDriftUU": float(np.linalg.norm(positions(base)*scale-stock_base, axis=1).max()),
                "maxRoundtripDeltaUU": float(np.linalg.norm(deformed - authored[index], axis=1).max()),
                "maxBodyRadiusUU": float(np.linalg.norm(deformed[:, :2], axis=1).max()),
                "minimumHandDeckClearanceUU": min(float(deformed[mask, 2].min()) - deck_top for mask in hand.values()),
                "strikingHandMedianDeltaUU": strike_delta.tolist(),
                "strikingHandDropUU": float(-strike_delta[2]),
                "maxHandsVertexRadiusUU": max(float(np.linalg.norm(deformed[mask, :2], axis=1).max()) for mask in hand.values()),
                "wristRadiiUU": {side: math.hypot(*xy) for side, xy in wrist_xy.items()},
                "fixedBoneMatrixDelta": off}
        trace.append(item)
        measure(parts, pairs, deformed, clearance, frame)
    extrema = {field: max(row[field] for row in trace) for field in (
        "maxRoundtripDeltaUU", "maxFixedGroupDriftUU", "maxPassiveArmSurfaceDeltaUU",
        "soleDriftUU", "baseDriftUU", "maxBodyRadiusUU", "maxHandsVertexRadiusUU", "strikingHandDropUU")}
    extrema["maxWristRadiusUU"] = {side: max(row["wristRadiiUU"][side] for row in trace) for side in ("R", "L")}
    extrema["minimumHandDeckClearanceUU"] = min(row["minimumHandDeckClearanceUU"] for row in trace)
    extrema["holdSurfaceDeltaUU"] = max(row["maxSurfaceDeltaUU"] for row in trace if row["frame"] >= hold)
    extrema["neutralStartDeltaUU"] = trace[0]["maxSurfaceDeltaUU"]
    extrema["f14VersusF0SurfaceDeltaUU"] = trace[-1]["maxDeltaFromFrame0UU"]
    extrema["holdVersusF0SurfaceDeltaUU"] = max(row["maxDeltaFromFrame0UU"] for row in trace if row["frame"] >= hold)
    assert extrema["f14VersusF0SurfaceDeltaUU"] < 1e-6 and extrema["holdVersusF0SurfaceDeltaUU"] < 1e-6
    extrema["fixedBoneMaxMatrixDelta"] = {part: max(row["fixedBoneMatrixDelta"][part] for row in trace) for part in neutral_bones}
    base_radius = float(np.linalg.norm(stock_base[:, :2], axis=1).max())
    peak = max(trace, key=lambda row: row["strikingHandDropUU"])
    extrema["contactStrikeHandDeltaUU"] = peak["strikingHandMedianDeltaUU"]
    assert peak["frame"] == contact and 2.0 < peak["strikingHandDropUU"] < 8.0, peak
    assert peak["strikingHandMedianDeltaUU"][0] > 0.5, peak
    expected_motion = [row["strikingHandDropUU"] for row in trace]
    peak_index = contact * 4
    start_index = 2 * 4
    assert all(y >= x - 1e-4 for x, y in zip(expected_motion[start_index:peak_index], expected_motion[start_index+1:peak_index+1]))
    assert all(y <= x + 1e-4 for x, y in zip(expected_motion[peak_index:-1], expected_motion[peak_index+1:]))
    assert max(extrema[key] for key in ("maxRoundtripDeltaUU", "holdSurfaceDeltaUU", "neutralStartDeltaUU")) < .01
    assert max(extrema[key] for key in ("maxFixedGroupDriftUU", "maxPassiveArmSurfaceDeltaUU", "soleDriftUU", "baseDriftUU")) < .001
    assert max(extrema["fixedBoneMaxMatrixDelta"].values()) < 1e-6
    assert extrema["maxBodyRadiusUU"] < base_radius <= 33.60
    assert max(extrema["maxWristRadiusUU"].values()) < 33.60 and extrema["maxHandsVertexRadiusUU"] < 33.60
    assert extrema["minimumHandDeckClearanceUU"] > 17.0
    cutoff = 1.5 if args.region_weight == .85 else 0.0
    assert all(row["triangleOverlapsMax"] == 0 and row["minimumVertexTriangleDistanceUU"] > cutoff
               for row in clearance.values()), clearance
    receipt_name = "blender-roundtrip.json" if args.region_weight == .85 else "blender-roundtrip-broad.json"
    write_json(receipt_name, {"status": "pass", "sampleCount": len(trace), "sampleStepFrames": .25,
               "displayScale": scale, "neutralHoldFrameRange": [hold, last], "fbxSha256": sha(fbx), "blendSha256": sha(blend),
               "boneParents": parents, "bindMaximumHeadsDeltaUU": bind_offset, "baseRadiusUU": base_radius,
               "contactGameFrame": peak["frame"], "exactNeutralGameFrames": [0, 14],
               "strikingArm": "R", "passiveArm": "L", "weightedRegionMinimum": args.region_weight,
               "weightedRegionTriangleCounts": {part: len(triangles) for part, (_, triangles) in parts.items()},
               "extrema": extrema, "clearanceByWeightedRegion": clearance, "poseSamples": trace})
    print("KAKODAEMON_LUNGE_BLENDER_READBACK_OK", json.dumps(extrema), flush=True)


if args.phase == "author":
    author()
else:
    readback()
