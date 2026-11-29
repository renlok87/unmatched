"""Author and re-read the bounded Kakodaemon Idle on the approved H2 rig."""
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
args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
repo, out = args.repo.resolve(strict=True), args.out.resolve(strict=True)
if out.is_relative_to(repo):
    raise ValueError("Use an isolated scratch directory for all Blender outputs")
sys.dont_write_bytecode = True
sys.path.insert(0, str(repo / "tools/art/tabletop_metal"))
sys.path.insert(0, str(repo / "tools/tripo-pipeline/anim"))
from author_cobble_and_fog_casts import core
from clip_author import export_clip
from measure_creature_probe_transitions import clearance as deck_clearance, positions, sha, track_local_quaternions
from rig_probe_common import import_geometry, smoothstep, weight_readback

name = "AM_Kakodaemon_Idle_FlowCueTrial"
blend = out / f"{name}.blend"
fbx = out / f"{name}.fbx"
scale = 1.56521737575531
fps, last, hold = 24, 60, 47
begin, peak = 4, 24
source_body = repo / "art/pipeline-candidates/ASSET-KAKODAEMON-001/20261128-h2-seam-repair/export/SK_Kakodaemon_TabletopMetal.fbx"
source_base = repo / "art/pipeline-candidates/ASSET-KAKODAEMON-001/20261128-h2-tripo/export/SM_Kakodaemon_TabletopMetal_Base.fbx"
reference = repo / "docs/art-pipeline/animation-refs/tabletop-metal/jackalope-kakodaemon-h2/runs/Kakodaemon/Idle/A/ref.mp4"
expected = {
    source_body: "c099d133cf26084488e9a00ce9c5d351b4251562d1c7d4a9ce6a7b71de8e7afe",
    source_base: "df2729809e26547fbde1339b54b77955aa2bc7076ff85b5840e75664665d1e51",
    reference: "fd0441d954d4a40b037bebd95f11a72aef065756cdd79f481c15855ed83b9c2c",
}
for file, expected_hash in expected.items():
    assert sha(file) == expected_hash, file
review = json.loads(reference.parents[1].joinpath("review.json").read_bytes())
cue = review["boundedConcept"]
assert review["decision"] == "retake" and review["winner"] is None
assert cue["variant"] == "A" and repo / cue["video"] == reference
assert cue["sha256"] == expected[reference] and cue["motionCues"][0]["frames"] == [8, 12]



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
    spine = arm.pose.bones["spine"]
    spine_to_local = (arm.matrix_world @ spine.bone.matrix_local).to_3x3().inverted()
    for frame in range(last + 1):
        scene.frame_set(frame + 1)
        for bone in arm.pose.bones:
            bone.rotation_mode = "QUATERNION"
            bone.rotation_quaternion = Quaternion()
            bone.location = (0, 0, 0)
            bone.scale = (1, 1, 1)
        breath = pulse(frame, begin, peak, hold)
        spine.location = spine_to_local @ Vector((0, 0, .30 * breath / (100 * scale)))
        # The head cancels the chest pitch in world space. Wrist and arm
        # locals stay at neutral for a relaxed shoulder-led opening.
        rotations = [("spine", (0, 1, 0), -1.0 * breath), ("head", (0, 1, 0), 1.0 * breath)]
        for bone, rotation in track_local_quaternions(arm, rotations).items():
            arm.pose.bones[bone].rotation_quaternion = rotation
        for bone in arm.pose.bones:
            for path in ("location", "rotation_quaternion", "scale"):
                bone.keyframe_insert(data_path=path, frame=frame + 1, group=bone.name)

    curves = tracks(arm)
    assert len(curves) == 100
    for curve in curves:
        assert len(curve.keyframe_points) == last + 1
        values = [key.co.y for key in curve.keyframe_points]
        assert all(value == values[0] for value in values[hold:])
        for key in curve.keyframe_points:
            key.interpolation = "LINEAR"
        curve.update()
    action.use_cyclic = True
    scene.frame_set(1)
    arm["source_cue"] = "Flow A f8–12: small shoulder and chest opening with stationary lower smoke."
    arm["neutral_hold_first_game_frame"] = hold
    bpy.context.preferences.filepaths.save_version = 0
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
        "reference": {**cue, "reviewSHA256": sha(reference.parents[1] / "review.json"), "fullDecision": "retake"},
        "keys": last + 1, "intervals": last, "fps": fps, "durationSeconds": last / fps,
        "loop": True, "productionEligibility": False,
        "neutralHoldFrames": [hold, last], "breathOnsetFrame": begin, "breathPeakFrame": peak,
        "spineLocalTranslationDisplayUU": .30, "spinePitchDegrees": -1.0, "headCounterPitchDegrees": 1.0,
        "fbxSha256": sha(fbx), "blendSha256": sha(blend),
        "objects": {"skeletalMesh": body.name, "armature": arm.name, "pedestal": base.name},
    })
    print("KAKODAEMON_IDLE_EXPORTED", sha(fbx), flush=True)


def select_parts(mesh, groups, specification):
    mesh.calc_loop_triangles()
    triangles = np.asarray([tri.vertices[:] for tri in mesh.loop_triangles], dtype=np.int32)
    out_parts = {}
    for part, names in specification.items():
        weight = sum(groups[bone] for bone in names)
        chosen = triangles[(weight[triangles] >= .85).all(axis=1)]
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
    head = groups["head"] >= .80
    chest = groups["spine"] >= .80
    support = (stock[:, 2] < stock[:, 2].min() + .3 * scale) & (groups["root"] > .95)
    assert int(fixed.sum()) == 4482 and int(support.sum()) == 243
    part_groups = {"rightHand": ("hand.R",), "leftHand": ("hand.L",),
                   "rightDistal": ("hand.R", "arm_lower.R"), "leftDistal": ("hand.L", "arm_lower.L"),
                   "lowerSmoke": ("root", "smoke"), "trunk": ("root", "smoke", "spine", "head")}
    parts = select_parts(body.data, groups, part_groups)
    pairs = (("rightHand", "lowerSmoke"), ("leftHand", "lowerSmoke"),
             ("rightDistal", "trunk"), ("leftDistal", "trunk"), ("rightDistal", "leftDistal"))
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
    pedestal_surface = BVHTree.FromPolygons(stock_base.tolist(), [tuple(face.vertices) for face in base.data.polygons])
    stock_minimum_deck = deck_clearance(stock, deck_top, pedestal_surface)
    trace = []
    frame_set(scene, start)
    neutral_bones = {part: np.asarray(imported.matrix_world @ imported.pose.bones[part].matrix).copy() for part in ("root", "smoke")}
    def local_delta(rotation, initial):
        # Computes true shortest angle and avoids acos near the float32 limit.
        offset = initial.inverted() @ rotation
        return math.degrees(2 * math.atan2(math.hypot(offset.x, offset.y, offset.z), abs(offset.w)))

    world_orientation = lambda bone: (imported.matrix_world @ imported.pose.bones[bone].matrix).to_quaternion()
    neutral_head = world_orientation("head")
    neutral_spine = world_orientation("spine")
    probe_bones = {"spine": "spine", "head": "head", "hand_R": "hand.R", "hand_L": "hand.L"}
    def world_bone_UU(bone):
        # mathutils exposes metres. UE bone comparisons deliberately use 1x centimetres.
        return (imported.matrix_world @ imported.pose.bones[bone].matrix).translation * 100.0

    neutral_bones_UU = {key: world_bone_UU(bone) for key, bone in probe_bones.items()}
    initial = positions(body) * scale
    for index, frame in enumerate(frames):
        frame_set(scene, start + frame)
        deformed = positions(body) * scale
        drift = np.linalg.norm(deformed - stock, axis=1)
        off = {part: float(np.max(np.abs(np.asarray(imported.matrix_world @ imported.pose.bones[part].matrix) - matrix)))
               for part, matrix in neutral_bones.items()}
        item = {"frame": frame, "maxSurfaceDeltaUU": float(drift.max()), "maxFixedGroupDriftUU": float(drift[fixed].max()),
                "soleDriftUU": float(drift[support].max()), "baseDriftUU": float(np.linalg.norm(positions(base)*scale-stock_base, axis=1).max()),
                "maxRoundtripDeltaUU": float(np.linalg.norm(deformed - authored[index], axis=1).max()),
                "maxBodyRadiusUU": float(np.linalg.norm(deformed[:, :2], axis=1).max()),
                "minimumHandDeckClearanceUU": min(float(deformed[mask, 2].min()) - deck_top for mask in hand.values()),
                "chestMedianRiseUU": float(np.median(deformed[chest, 2]) - np.median(stock[chest, 2])),
                "headMaxMotionUU": float(drift[head].max()),
                "spineWorldAngleDegrees": local_delta(world_orientation("spine"), neutral_spine),
                "faceWorldAngleDegrees": local_delta(world_orientation("head"), neutral_head),
                "worldBoneDisplacementUnscaledUU": {key: list(world_bone_UU(bone) - neutral_bones_UU[key])
                                                     for key, bone in probe_bones.items()},
                "handMaxMotionUU": {side: float(drift[mask].max()) for side, mask in hand.items()},
                "handMaxHeightMotionUU": {side: float(np.abs(deformed[mask, 2] - stock[mask, 2]).max()) for side, mask in hand.items()},
                "minBodyDeckClearanceUU": deck_clearance(deformed, deck_top, pedestal_surface),
                "fixedBoneMatrixDelta": off}
        trace.append(item)
        measure(parts, pairs, deformed, clearance, frame)
    extrema = {field: max(row[field] for row in trace) for field in (
        "maxRoundtripDeltaUU", "maxFixedGroupDriftUU", "soleDriftUU", "baseDriftUU",
        "maxBodyRadiusUU", "chestMedianRiseUU", "headMaxMotionUU",
        "spineWorldAngleDegrees", "faceWorldAngleDegrees", "maxSurfaceDeltaUU",
    )}
    for field in ("handMaxMotionUU", "handMaxHeightMotionUU"):
        extrema[field] = {side: max(row[field][side] for row in trace) for side in hand}
    extrema["minimumHandDeckClearanceUU"] = min(row["minimumHandDeckClearanceUU"] for row in trace)
    extrema["neutralBodyDeckClearanceUU"] = stock_minimum_deck
    extrema["minimumBodyDeckClearanceUU"] = min(row["minBodyDeckClearanceUU"] for row in trace)
    extrema["holdSurfaceDeltaUU"] = max(row["maxSurfaceDeltaUU"] for row in trace if row["frame"] >= hold)
    extrema["neutralStartDeltaUU"] = trace[0]["maxSurfaceDeltaUU"]
    extrema["seamSurfaceDeltaUU"] = float(np.linalg.norm(positions(body) * scale - initial, axis=1).max())
    extrema["fixedBoneMaxMatrixDelta"] = {part: max(row["fixedBoneMatrixDelta"][part] for row in trace) for part in neutral_bones}
    base_radius = float(np.linalg.norm(stock_base[:, :2], axis=1).max())
    chest_peak = max(trace, key=lambda row: row["chestMedianRiseUU"])
    print("KAKODAEMON_IDLE_GEOMETRY", json.dumps({"extrema": extrema, "baseRadiusUU": base_radius,
              "chestPeakFrame": chest_peak["frame"], "clearance": clearance}), flush=True)
    assert .20 < chest_peak["chestMedianRiseUU"] < .80 and chest_peak["frame"] == peak
    assert .98 < extrema["spineWorldAngleDegrees"] < 1.02
    assert extrema["faceWorldAngleDegrees"] < .01 and extrema["headMaxMotionUU"] < 1.25
    assert max(extrema["handMaxMotionUU"].values()) < .95
    assert max(extrema["handMaxHeightMotionUU"].values()) < .85
    heights = [row["chestMedianRiseUU"] for row in trace]
    assert min(heights) > -.01
    assert all(next_ >= value - .002 for value, next_ in zip(heights[:peak*4], heights[1:peak*4+1]))
    assert all(next_ <= value + .002 for value, next_ in zip(heights[peak*4:], heights[peak*4+1:]))
    assert max(extrema[key] for key in ("maxRoundtripDeltaUU", "holdSurfaceDeltaUU", "neutralStartDeltaUU")) < .01
    assert extrema["seamSurfaceDeltaUU"] < 1e-6
    assert max(extrema[key] for key in ("maxFixedGroupDriftUU", "soleDriftUU", "baseDriftUU")) < .001
    assert max(extrema["fixedBoneMaxMatrixDelta"].values()) < 1e-6
    assert extrema["maxBodyRadiusUU"] < base_radius <= 33.60
    assert extrema["minimumBodyDeckClearanceUU"] >= stock_minimum_deck - .005
    assert extrema["minimumHandDeckClearanceUU"] > 22.0
    assert all(row["triangleOverlapsMax"] == 0 and row["minimumVertexTriangleDistanceUU"] > 1.5
               for row in clearance.values()), clearance
    write_json("blender-roundtrip.json", {"status": "pass", "sampleCount": len(trace), "sampleStepFrames": .25,
               "physicalMesh": {"bodySha256": expected[source_body], "pedestalSha256": expected[source_base],
                                "bodyTriangles": len(body.data.loop_triangles),
                                "fixedLowerSmokeVertices": int(fixed.sum()), "soleVertices": int(support.sum())},
               "displayScale": scale, "neutralHoldFrameRange": [hold, last], "fps": fps, "intervals": last,
               "fbxSha256": sha(fbx), "blendSha256": sha(blend),
               "boneParents": parents, "bindMaximumHeadsDeltaUU": bind_offset, "baseRadiusUU": base_radius,
               "chestPeakFrame": chest_peak["frame"], "extrema": extrema, "clearanceByWeightedRegion": clearance,
               "poseSamples": trace})
    print("KAKODAEMON_IDLE_BLENDER_READBACK_OK", json.dumps(extrema), flush=True)


if args.phase == "author":
    author()
else:
    readback()
