"""Author the verified Jabberwock End pose as a single grounded H2 settle and re-skin its FBX."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree
import numpy as np

parser = argparse.ArgumentParser()
parser.add_argument("phase", choices=("author", "audit", "audit-ue"))
parser.add_argument("--checkout", type=Path, required=True)
parser.add_argument("--review-worktree", type=Path, required=True)
parser.add_argument("--mask", type=Path, required=True)
args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
OUT = Path(__file__).resolve().parent
MAIN, REVIEW_ROOT, MASK = (path.resolve(strict=True) for path in (args.checkout, args.review_worktree, args.mask))
if not OUT.name == "jabberwock-deathset-h2-canonical" or OUT.is_relative_to(MAIN) or OUT.is_relative_to(REVIEW_ROOT):
    raise ValueError("Use the isolated motion scratch directory")
sys.dont_write_bytecode = True
sys.path.insert(0, str(MAIN / "tools/tripo-pipeline/anim"))
from clip_author import export_clip

solver = (MAIN / "docs/art-pipeline/rig/quadruped-probe-2026-11-28/probe_quadruped.py").read_text(encoding="utf-8")
exec(compile(solver[solver.index("def aim("):solver.index("def pulse(")], "project_two_link_ik", "exec"), globals())

PLAN = REVIEW_ROOT / "docs/art-pipeline/animation-refs/tabletop-metal/wolf-jabberwock-h2/flow-video-plan.json"
FIGURE = next(row for row in json.loads(PLAN.read_bytes())["figures"] if row["key"] == "TheJabberwock")
DONOR = FIGURE["ueHandoff"]["rigDonor"]
BODYPATH = MAIN / DONOR["body"]["path"]
BASEPATH = MAIN / DONOR["base"]["path"]
BUILD = json.loads((MAIN / DONOR["report"]).read_bytes())
CLIP = next(row for row in FIGURE["clips"] if row["id"] == "TheJabberwock-H2-DeathSettle-Flow-R2")
REVIEW = REVIEW_ROOT / CLIP["review"]
END = REVIEW_ROOT / CLIP["endFrame"]["path"]
END_PROOF = REVIEW_ROOT / CLIP["endFrame"]["validation"]
MASK_SHA = "3b6fab84117c2104d3820c1f019fe839c5287edaa7b8790bded4b3677cd846b3"
END_PROOF_SHA = "5dfe4eec54e1829af235ec9a1d65c4c9ab71ae34c7fe30d81659470f9a092ccc"
NAME = "AM_TheJabberwock_DeathSettle_TimingProbe"
BLEND, FBX = OUT / (NAME + ".blend"), OUT / (NAME + ".fbx")
SCALE, LIMIT = 1.67451, 33.60
TO_BOARD = SCALE * 100
LAST, HOLD, FPS = 21, 16, 24
QUARTERS = tuple(index / 4 for index in range(LAST * 4 + 1))
REGION_IDS = {"nearWing": 1, "farWing": 2, "tail": 8, "nearForeclaw": 9, "farForeclaw": 10}
PAIRS = (
    ("nearWing", "tail"), ("farWing", "tail"), ("nearForeclaw", "tail"), ("farForeclaw", "tail"),
    ("nearWing", "nearForeclaw"), ("nearWing", "farForeclaw"),
    ("farWing", "nearForeclaw"), ("farWing", "farForeclaw"),
    ("nearWing", "headAndJaw"), ("farWing", "headAndJaw"),
)
FIXED = ("root", "hind_paw.L", "hind_paw.R")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(file, data):
    (OUT / file).write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8", newline="\n")


def verify_sources():
    proof = json.loads(END_PROOF.read_bytes())
    review = json.loads(REVIEW.read_bytes())
    cue = review["boundedConcept"]
    checked = {
        BODYPATH: DONOR["body"]["sha256"], BASEPATH: DONOR["base"]["sha256"], MASK: MASK_SHA,
        END: CLIP["endFrame"]["sha256"], END_PROOF: END_PROOF_SHA, REVIEW_ROOT / cue["video"]: cue["sha256"],
    }
    for path, checksum in checked.items():
        if sha(path) != checksum:
            raise ValueError(f"Source changed: {path}")
    if (review["decision"] != "retake" or cue["variant"] != "A" or cue["motionCues"][0]["frames"] != [16, 24]
            or proof["status"] != "pass" or proof["nativePNG_SHA256"] != sha(END) or proof["stockBoneCount"] != 24
            or proof["sourceBodySHA256"] != sha(BODYPATH) or proof["sourcePedestalSHA256"] != sha(BASEPATH)
            or {proof["boardScale"], DONOR["scale"]} != {SCALE}):
        raise ValueError("The reviewed cue, frozen rig, or End pose is unexpected")
    return proof, {"reviewSHA256": sha(REVIEW), "fullReferenceDecision": review["decision"], **cue}


def import_fbx(path, animated=False):
    scene = bpy.context.scene
    previous = set(scene.objects)
    bpy.ops.import_scene.fbx(filepath=str(path), use_anim=animated, anim_offset=0)
    return set(scene.objects) - previous


def only(objects, kind):
    result, = [obj for obj in objects if obj.type == kind]
    return result


def verify_bones(rig):
    parents = {bone.name.replace(".", "_"): bone.parent.name.replace(".", "_") if bone.parent else None
               for bone in rig.data.bones}
    expected = {name.replace(".", "_"): parent.replace(".", "_") if parent else None
                for name, parent in BUILD["bones"].items()}
    if parents != expected or len(parents) != 24:
        raise ValueError("Source or imported armature changed the H2 bone hierarchy")


def scene_load():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    body_objects = import_fbx(BODYPATH)
    rig, body = only(body_objects, "ARMATURE"), only(body_objects, "MESH")
    base = only(import_fbx(BASEPATH), "MESH")
    verify_bones(rig)
    scene = bpy.context.scene
    scene.render.fps, scene.render.fps_base = FPS, 1
    scene.frame_start, scene.frame_end = 0, LAST
    scene.frame_set(0)
    return scene, rig, body, base


def time_set(scene, frame):
    integral = math.floor(frame)
    scene.frame_set(integral, subframe=frame - integral)


def positions(mesh):
    evaluated = mesh.evaluated_get(bpy.context.evaluated_depsgraph_get())
    data = evaluated.to_mesh()
    try:
        local = np.empty(3 * len(data.vertices), dtype=np.float32)
        data.vertices.foreach_get("co", local)
        world = np.asarray(evaluated.matrix_world, dtype=np.float64)
        return (local.reshape((-1, 3)) @ world[:3, :3].T + world[:3, 3]) * TO_BOARD
    finally:
        evaluated.to_mesh_clear()


def world_pose(rig):
    matrices = {bone.name.replace("_L", ".L").replace("_R", ".R"): rig.matrix_world @ bone.matrix
                for bone in rig.pose.bones}
    if "root" not in matrices and rig.name == "root":
        matrices["root"] = rig.matrix_world.copy()
    return matrices


def smooth(frame, start, end):
    t = min(1., max(0., (frame - start) / (end - start)))
    return t * t * (3 - 2 * t)


def minimum_peak_acceleration(frame, end):
    # Continuous position and velocity, with the least peak acceleration for
    # an equal-length accelerate/decelerate pair at zero endpoint velocity.
    t = min(1., max(0., frame / end))
    return 2 * t * t if t <= .5 else 1 - 2 * (1 - t) * (1 - t)


def angle(first, second):
    q = first.to_quaternion().inverted() @ second.to_quaternion()
    return math.degrees(2 * math.atan2(math.hypot(q.x, q.y, q.z), abs(q.w)))

class RigPose:
    def __init__(self, rig, controls):
        self.rig = rig
        self.controls = controls
        self.rest = {bone.name: bone.matrix_local.copy() for bone in rig.data.bones}
        self.inverse = rig.matrix_world.inverted()
        basis = self.inverse.to_3x3()
        self.gx = (basis @ Vector((1, 0, 0))).normalized()
        self.gy = (basis @ Vector((0, 1, 0))).normalized()
        self.basis = basis
        self.parent_rest_inverses = {
            bone.name: (self.rest[bone.parent.name].inverted() @ self.rest[bone.name]).inverted()
            if bone.parent else self.rest[bone.name].inverted() for bone in rig.data.bones
        }
        for bone in rig.pose.bones:
            bone.rotation_mode = "QUATERNION"

    def translate_z(self, depth):
        return Matrix.Translation(self.basis @ Vector((0, 0, depth / TO_BOARD)))

    def turn(self, pivot_name, axis, degrees):
        pivot = self.rest[pivot_name].translation
        return (Matrix.Translation(pivot) @ Quaternion(axis, math.radians(degrees)).to_matrix().to_4x4()
                @ Matrix.Translation(-pivot))

    def target(self, frame):
        if frame <= 0:
            return self.rest
        pelvis_factor, chest_factor = minimum_peak_acceleration(frame, HOLD), smooth(frame, 0, HOLD)
        neck_factor = smooth(frame, 2, HOLD)
        c, rest = self.controls, self.rest
        pelvis = self.translate_z(-c["hipDropUU"] * pelvis_factor)
        chest = self.translate_z(-c["chestDropUU"] * chest_factor)
        bow = c["neckBowDegrees"] * neck_factor
        neck_lower = chest @ self.turn("neck_lower", self.gy, .35 * bow)
        neck_upper = neck_lower @ self.turn("neck_upper", self.gy, .35 * bow)
        head = neck_upper @ self.turn("head", self.gy, .30 * bow)
        tail = pelvis @ self.turn("tail_base", self.gy, c["tailLiftDegrees"] * pelvis_factor)
        aim_world = dict(rest)
        for name, transform in (("pelvis", pelvis), ("chest", chest), ("neck_lower", neck_lower),
                                ("neck_upper", neck_upper), ("head", head), ("tail_base", tail), ("tail_tip", tail)):
            aim_world[name] = transform @ rest[name]
        for side, sign in (("R", -1), ("L", 1)):
            upper, lower, paw = (f"hind_{kind}.{side}" for kind in ("upper", "lower", "paw"))
            sa, sk, sp = (rest[bone].translation for bone in (upper, lower, paw))
            anchor = pelvis @ sa
            knee = solve_knee(anchor, sp, (sk - sa).length, (sp - sk).length, pelvis @ sk)
            aim_world[upper], aim_world[lower] = aim(rest[upper], anchor, knee), aim(rest[lower], knee, sp)
            fore = chest @ self.turn(f"fore_upper.{side}", self.gy, -4 * chest_factor)
            for kind in ("upper", "lower", "paw"):
                name = f"fore_{kind}.{side}"
                aim_world[name] = fore @ rest[name]
            role = "near" if sign == -1 else "far"
            wing = (chest @ self.translate_z(c["wingLiftRelativeToChestUU"] * chest_factor)
                    @ self.turn(f"wing_upper.{side}", self.gx, c[role + "WingFoldAdjustmentDegrees"] * sign * chest_factor))
            for kind in ("upper", "tip"):
                name = f"wing_{kind}.{side}"
                aim_world[name] = wing @ rest[name]
        return aim_world

    def apply(self, goals, frame=None):
        for bone in self.rig.pose.bones:
            label = bone.name
            if goals is self.rest:
                bone.location, bone.rotation_quaternion, bone.scale = (0, 0, 0), (1, 0, 0, 0), (1, 1, 1)
            else:
                relative = self.parent_rest_inverses[label]
                if bone.parent:
                    relative = relative @ goals[bone.parent.name].inverted()
                bone.location, bone.rotation_quaternion, bone.scale = (relative @ goals[label]).decompose()
                bone.rotation_quaternion.normalize()
            if frame is not None:
                for attr in ("location", "rotation_quaternion", "scale"):
                    bone.keyframe_insert(data_path=attr, frame=frame, group=label)
        bpy.context.view_layer.update()


class Geometry:
    def __init__(self, body, base, rig, vertex_map=None):
        self.body, self.base = body, base
        self.zero, self.origin = positions(body), world_pose(rig)
        self.pedestal = positions(base)
        self.mid = ((self.pedestal.min(axis=0) + self.pedestal.max(axis=0)) / 2)[:2]
        self.deck = float(self.pedestal[:, 2].max())
        self.terminal = None
        mesh = body.data
        mesh.calc_loop_triangles()
        faces = np.asarray([tri.vertices[:] for tri in mesh.loop_triangles], dtype=np.int32)
        with np.load(MASK) as source:
            region_id, pins = source["part_ids"], source["support_ids"]
        if vertex_map is not None:
            region_id = region_id[vertex_map]
            pins = np.flatnonzero(np.isin(vertex_map, pins))
        if len(region_id) != len(self.zero) or len(faces) != 44410 or len(pins) != 661:
            raise ValueError("Expected unmodified H2 mesh with the exact measured support mask")
        group_ids = {g.name.replace("_L", ".L").replace("_R", ".R"): g.index for g in body.vertex_groups}
        weights = [{entry.group: entry.weight for entry in vertex.groups} for vertex in mesh.vertices]
        self.soles = {side: np.array([i for i in pins if weights[i].get(group_ids[f"hind_paw.{side}"], 0) > .9])
                      for side in "LR"}
        if tuple(map(len, self.soles.values())) != (323, 338):
            raise ValueError("Expected both original sole patches")
        self.head = np.array([weight.get(group_ids["head"], 0) >= .55 for weight in weights])
        self.regions = {name: region_id == value for name, value in REGION_IDS.items()}
        self.regions["headAndJaw"] = self.head | (region_id == 4)
        self.part_faces = {}
        for name, mask in self.regions.items():
            full_faces = faces[mask[faces].all(axis=1)]
            ids, relative = np.unique(full_faces, return_inverse=True)
            if not len(full_faces):
                raise ValueError(f"No physical triangles for {name}")
            self.part_faces[name] = (ids, relative.reshape((-1, 3)).tolist())

    def radius(self, xyz):
        return float(np.linalg.norm(xyz[:, :2] - self.mid, axis=1).max())

    def sample(self, frame, bones):
        xyz = positions(self.body)
        delta = np.linalg.norm(xyz - self.zero, axis=1)
        if frame == HOLD:
            self.terminal = xyz.copy()
        trees = {name: BVHTree.FromPolygons(xyz[ids].tolist(), faces, all_triangles=True)
                 for name, (ids, faces) in self.part_faces.items()}
        overlap_counts, clearance = {}, {}
        for first, second in PAIRS:
            one, other = trees[first], trees[second]
            label = f"{first}/{second}"
            overlap_counts[label] = len(one.overlap(other))
            nearest = 100.
            for mask, tree in ((self.regions[first], other), (self.regions[second], one)):
                for p in xyz[mask]:
                    hit = tree.find_nearest(p, nearest)
                    if hit[0] is not None:
                        nearest = min(nearest, hit[3])
            clearance[label] = nearest
        return {
            "frame": frame, "bodyRadiusUU": self.radius(xyz),
            "wholeMeshDeckClearanceUU": float(xyz[:, 2].min() - self.deck),
            "baseSurfaceDriftUU": float(np.linalg.norm(self.pedestal - positions(self.base), axis=1).max()),
            "maxSurfaceMovementUU": float(delta.max()),
            "soleMovementUU": {side: float(delta[ids].max()) for side, ids in self.soles.items()},
            "regionDeckClearanceUU": {name: float(xyz[mask, 2].min() - self.deck)
                                      for name, mask in self.regions.items() if name in REGION_IDS},
            "partOverlapCounts": overlap_counts, "partDistancesUU": clearance,
            "medianHeadDescentUU": float(np.median(self.zero[self.head, 2] - xyz[self.head, 2])),
            "topSilhouetteDescentUU": float(self.zero[:, 2].max() - xyz[:, 2].max()),
            "worldBoneZDescentUU": {name: (self.origin[name].translation.z - bones[name].translation.z) * TO_BOARD
                                    for name in ("pelvis", "chest", "neck_lower", "neck_upper", "head")},
            "fixedBoneWorldHeadDeltaUU": {name: (self.origin[name].translation - bones[name].translation).length * TO_BOARD
                                          for name in FIXED},
            "fixedBoneWorldAngleDegrees": {name: angle(self.origin[name], bones[name]) for name in FIXED},
            "terminalSurfaceDriftUU": None if self.terminal is None
                                      else float(np.linalg.norm(self.terminal - xyz, axis=1).max()),
        }

    def verify(self, rows, proof):
        minimum = lambda name: min(row[name] for row in rows)
        maximum = lambda name: max(row[name] for row in rows)
        compare = rows[HOLD * 4]
        reference = proof["poseAudit"]
        terminal_delta = {
            "bodyRadiusUU": abs(compare["bodyRadiusUU"] - reference["boardBodyRadiusUU"]),
            "medianHeadDescentUU": abs(compare["medianHeadDescentUU"] - reference["medianHeadDescentUU"]),
            "topSilhouetteDescentUU": abs(compare["topSilhouetteDescentUU"] - reference["topSilhouetteDescentUU"]),
            "minimumRegionDeckClearanceUU": max(abs(compare["regionDeckClearanceUU"][name] - reference["regionDeckClearanceUU"][name])
                                                for name in REGION_IDS),
            "maximumRegionSurfaceDistanceUU": max(abs(compare["partDistancesUU"][key] -
                reference["regionBidirectionalVertexToTriangleDistanceUU"][key]) for key in compare["partDistancesUU"]),
        }
        summary = {
            "sampleCount": len(rows), "sampleStepFrames": .25, "maxBodyRadiusUU": maximum("bodyRadiusUU"),
            "baseRadiusUU": self.radius(self.pedestal), "minimumWholeMeshDeckClearanceUU": minimum("wholeMeshDeckClearanceUU"),
            "neutralWholeMeshDeckClearanceUU": rows[0]["wholeMeshDeckClearanceUU"], "maxBaseDriftUU": maximum("baseSurfaceDriftUU"),
            "maxSoleDriftUU": {side: max(row["soleMovementUU"][side] for row in rows) for side in "LR"},
            "maxFixedBoneWorldHeadDriftUU": {name: max(row["fixedBoneWorldHeadDeltaUU"][name] for row in rows) for name in FIXED},
            "maxFixedBoneWorldAngleDegrees": {name: max(row["fixedBoneWorldAngleDegrees"][name] for row in rows) for name in FIXED},
            "minimumRegionDeckClearanceUU": {name: min(row["regionDeckClearanceUU"][name] for row in rows) for name in REGION_IDS},
            "maxRegionOverlapCounts": {key: max(row["partOverlapCounts"][key] for row in rows) for key in compare["partOverlapCounts"]},
            "minimumRegionDistancesUU": {key: min(row["partDistancesUU"][key] for row in rows) for key in compare["partDistancesUU"]},
            "maxSurfaceDriftFromStartUU": maximum("maxSurfaceMovementUU"),
            "neutralStartSurfaceDriftUU": rows[0]["maxSurfaceMovementUU"],
            "maxTerminalHoldDriftUU": max(row["terminalSurfaceDriftUU"] for row in rows[HOLD * 4:]),
            "terminalDifferenceVersusMeasuredControl": terminal_delta,
            "terminal": compare,
        }
        print("JABBERWOCK_DEATHSETTLE_GEOMETRY", json.dumps(summary), flush=True)
        if (len(rows) != 85 or max(summary["maxBodyRadiusUU"], summary["baseRadiusUU"]) > LIMIT
                or max(summary["maxSoleDriftUU"].values()) > .002
                or max(summary["maxFixedBoneWorldHeadDriftUU"].values()) > .002
                or summary["minimumWholeMeshDeckClearanceUU"] < summary["neutralWholeMeshDeckClearanceUU"] - .002
                or summary["maxBaseDriftUU"] != 0 or min(summary["minimumRegionDeckClearanceUU"].values()) <= .15
                or any(summary["maxRegionOverlapCounts"].values()) or min(summary["minimumRegionDistancesUU"].values()) <= .1
                or summary["neutralStartSurfaceDriftUU"] > .0002 or summary["maxTerminalHoldDriftUU"] > .0002
                or max(terminal_delta.values()) >= .002):
            raise ValueError("The clip violates the exact End match, radius, support, or clearance gate")
        for name, descent in {
            **{name: [row["worldBoneZDescentUU"][name] for row in rows] for name in compare["worldBoneZDescentUU"]},
            "medianHeadDescentUU": [row["medianHeadDescentUU"] for row in rows],
        }.items():
            if any(b < a - .001 for a, b in zip(descent, descent[1:])):
                raise ValueError(f"Unexpected rebound for {name}: {descent}")
        return summary


def author(proof, cue):
    scene, rig, body, base = scene_load()
    controls = RigPose(rig, proof["controls"])
    geometry = Geometry(body, base, rig)
    for frame in range(LAST + 1):
        controls.apply(controls.target(frame), frame)
    action = rig.animation_data.action
    action.name = NAME
    action.use_frame_range = True
    action.frame_start, action.frame_end = 0, LAST
    action.use_cyclic = False
    frames = action.layers[0].strips[0].channelbag(rig.animation_data.action_slot).fcurves
    for curve in frames:
        assert (len(curve.keyframe_points) == LAST + 1
                and all(key.co.y == curve.keyframe_points[HOLD].co.y for key in list(curve.keyframe_points)[HOLD:]))
        for key in curve.keyframe_points:
            key.interpolation = "LINEAR"
    assert len(frames) == 240
    for f, label in ((0, "Exact neutral"), (2, "Neck begins"), (HOLD, "Verified End pose"), (LAST, "Terminal hold")):
        scene.timeline_markers.new(label, frame=f)
    rows = []
    for frame in QUARTERS:
        time_set(scene, frame)
        rows.append(geometry.sample(frame, world_pose(rig)))
    summary = geometry.verify(rows, proof)
    scene.frame_set(0)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND), compress=True)
    rig.scale *= 100
    bpy.context.view_layer.update()
    export_clip(rig, [], FBX, json.loads((MAIN / "blender/_tools/presets/UM_FBX_v1.json").read_bytes()))
    write("authoring.json", {
        "status": "pass", "productionEligibility": False, "reference": cue,
        "exactControlImageSHA256": sha(END), "exactControlProofSHA256": sha(END_PROOF),
        "sourceBodySHA256": sha(BODYPATH), "baseSHA256": sha(BASEPATH), "measurementMaskSHA256": sha(MASK),
        "animationFbxSHA256": sha(FBX), "editableBlendSHA256": sha(BLEND),
        "boardScale": SCALE, "fps": FPS, "intervals": LAST, "keys": LAST + 1, "terminalHoldFromFrame": HOLD,
        "neckDelayGameFrames": 2, "pelvisEase": "continuous quadratic acceleration then deceleration", "loop": False, "geometry": summary, "quarterFrames": rows,
    })
    print("JABBERWOCK_DEATHSETTLE_AUTHORED", sha(FBX), flush=True)


def audit(proof, _cue):
    manifest = json.loads((OUT / "authoring.json").read_bytes())
    if manifest["animationFbxSHA256"] != sha(FBX) or manifest["editableBlendSHA256"] != sha(BLEND):
        raise ValueError("Authored assets changed before independent FBX audit")
    scene, rig, body, base = scene_load()
    controls = RigPose(rig, proof["controls"])
    geometry = Geometry(body, base, rig)
    decoded = only(import_fbx(FBX, animated=True), "ARMATURE")
    verify_bones(decoded)
    first, last = decoded.animation_data.action.frame_range
    if last - first != LAST or scene.render.fps / scene.render.fps_base != FPS:
        raise ValueError("Unexpected FBX duration")
    time_set(scene, first)
    rest = world_pose(decoded)
    order = list(geometry.origin)
    wanted = np.array([list(geometry.origin[name].translation) for name in order])
    observed = np.array([list(rest[name].translation) for name in order])
    centered_source, centered_want = observed - observed.mean(axis=0), wanted - wanted.mean(axis=0)
    u, _s, vh = np.linalg.svd(centered_source.T @ centered_want)
    rotation = u @ vh
    if np.linalg.det(rotation) < .99999:
        raise ValueError("FBX imposed a mirrored coordinate map")
    scale = np.sum(centered_source @ rotation * centered_want) / np.sum(centered_source * centered_source)
    offset = wanted.mean(axis=0) - observed.mean(axis=0) @ rotation * scale
    fit_error = float(np.linalg.norm(observed @ rotation * scale + offset - wanted, axis=1).max() * TO_BOARD)
    if fit_error > .0002:
        raise ValueError(f"Decoded neutral does not identify frozen bone positions: {fit_error} UU")
    rows = []
    for frame in QUARTERS:
        time_set(scene, first + frame)
        actual = world_pose(decoded)
        targets = {}
        for name in order:
            recovered = actual[name]
            delta_rot = recovered.to_quaternion() @ rest[name].to_quaternion().inverted()
            normalized = rotation.T @ np.asarray(delta_rot.to_matrix()) @ rotation
            world = Matrix(normalized.tolist()).to_4x4() @ geometry.origin[name]
            world.translation = Vector(np.asarray(recovered.translation) @ rotation * scale + offset)
            targets[name] = controls.inverse @ world
        controls.apply(targets)
        rows.append(geometry.sample(frame, world_pose(rig)))
    summary = geometry.verify(rows, proof)
    maximum_errors = {
        key: max(abs(row[key] - native[key]) for row, native in zip(rows, manifest["quarterFrames"], strict=True))
        for key in ("bodyRadiusUU", "medianHeadDescentUU", "topSilhouetteDescentUU", "wholeMeshDeckClearanceUU")
    }
    if max(maximum_errors.values()) > .001:
        raise ValueError(f"Source motion changed when re-skinning the independent FBX: {maximum_errors}")
    write("blender-roundtrip.json", {
        "status": "pass", "method": "Separate Blender process reimports animation-only FBX and re-skins the exact stock body.",
        "sourceBodySHA256": sha(BODYPATH), "baseSHA256": sha(BASEPATH),
        "animationFbxSHA256": sha(FBX), "editableBlendSHA256": sha(BLEND), "authoringSHA256": sha(OUT / "authoring.json"),
        "fps": FPS, "intervals": LAST, "keys": LAST + 1, "decodedFrameRange": [first, last], "initialHeadFitErrorUU": fit_error,
        "maxAuthoredToReadbackDifference": maximum_errors, "geometry": summary, "quarterFrames": rows,
    })
    print("JABBERWOCK_DEATHSETTLE_READBACK", sha(OUT / "blender-roundtrip.json"), flush=True)


def read_fbx_with_root_weights(export_path):
    """In Blender, retain a UE FBX Root as an actual bone when it carries skin weights."""
    from io_scene_fbx import import_fbx as blender_importer, parse_fbx

    root, version = parse_fbx.parse(str(export_path))
    nodes = {obj.props[0]: obj for obj in next(node for node in root.elems if node.id == b"Objects").elems}
    matches = [uid for uid, obj in nodes.items() if obj.id == b"Model"
               and obj.props[1] == b"root\x00\x01Model"]
    root_id, = matches
    links = next(node for node in root.elems if node.id == b"Connections").elems
    clusters = [nodes[link.props[2]] for link in links if link.props[:2] == [b"OO", root_id]
                and link.props[2] in nodes and nodes[link.props[2]].id == b"Deformer"
                and nodes[link.props[2]].props[2] == b"Cluster"]
    assert len(clusters) <= 1
    indices, weights = (), ()
    if clusters:
        indices = next(node.props[0] for node in clusters[0].elems if node.id == b"Indexes")
        weights = next(node.props[0] for node in clusters[0].elems if node.id == b"Weights")
    assert len(indices) == len(weights)
    change = len(weights) and nodes[root_id].props[2] == b"Root"
    default_constructor = blender_importer.FbxImportHelperNode.__init__

    def protect_helper(node, fbx_elem, data, transform, is_bone):
        if fbx_elem and fbx_elem.id == b"Model" and fbx_elem.props[0] == root_id:
            is_bone = True
        default_constructor(node, fbx_elem, data, transform, is_bone)

    if change:
        blender_importer.FbxImportHelperNode.__init__ = protect_helper
    try:
        recovered = import_fbx(export_path, animated=True)
    finally:
        blender_importer.FbxImportHelperNode.__init__ = default_constructor
    armature, skin = only(recovered, "ARMATURE"), only(recovered, "MESH")
    if weights:
        group_id = skin.vertex_groups["root"].index
        recovered_weights = {vertex.index: record.weight for vertex in skin.data.vertices for record in vertex.groups
                             if record.group == group_id}
        assert set(indices) == recovered_weights.keys()
        difference = max(abs(recovered_weights[index] - weight) for index, weight in zip(indices, weights, strict=True))
        assert difference < 1e-7
    else:
        difference = 0.0
    return armature, skin, {"fbxVersion": version, "rootInfluences": len(indices),
                            "maximumRawToImportedRootWeightDifference": difference}


def map_stock_vertices(candidate, stock):
    tree = KDTree(len(stock))
    for index, point in enumerate(stock):
        tree.insert(point, index)
    tree.balance()
    nearest = [tree.find(point) for point in candidate]
    return np.array([index for _point, index, _distance in nearest]), max(distance for _p, _i, distance in nearest)


def audit_unreal(proof, _cue):
    ue = OUT / "ue"
    before = json.loads((ue / "jabberwock-death-import.json").read_bytes())
    after = json.loads((ue / "jabberwock-death-readback.json").read_bytes())
    path = ue / "jabberwock-death-ue-readback.fbx"
    package = ue / "Content/PipelineCandidates/TheJabberwock/H2Anim/AM_TheJabberwock_DeathSettle.uasset"
    readback = json.loads((OUT / "blender-roundtrip.json").read_bytes())
    assert before["status"] == after["status"] == readback["status"] == "pass"
    assert before["processId"] != after["processId"]
    assert before["packageSHA256"] == after["packageSHA256"] == sha(package)
    assert sha(path) == after["unrealExportWithPreviewMeshSHA256"]
    assert after["sourceFBXSHA256"] == readback["animationFbxSHA256"] == sha(FBX)
    scene, _stock_rig, stock_body, base = scene_load()
    stock = positions(stock_body)
    arm, body, cluster = read_fbx_with_root_weights(path)
    animated = arm.animation_data.action
    first, last = map(float, animated.frame_range)
    assert abs(scene.render.fps / scene.render.fps_base - FPS) < .01
    assert first in (0, 1) and last - first in (LAST, LAST + 1)
    scene.render.fps, scene.render.fps_base = FPS, 1
    scene.frame_set(int(first))
    observed = positions(body)
    correspondence, gap = map_stock_vertices(observed, stock)
    print("UE_SKIN_NEUTRAL", len(observed), len(stock), len(np.unique(correspondence)), gap, first, last, arm.name, body.name, observed.min(axis=0), stock.min(axis=0), cluster, flush=True)
    unique, counts = np.unique(correspondence, return_counts=True)
    assert len(observed) == len(stock) + 3 and len(unique) == len(stock) and gap < .003
    duplicate_groups = {int(index): list(map(int, np.flatnonzero(correspondence == index)))
                        for index, count in zip(unique, counts, strict=True) if count > 1}
    with np.load(MASK) as source:
        supported = set(map(int, source["support_ids"]))
    assert supported.isdisjoint(duplicate_groups)
    print("UE_SKIN_SEAM_SPLITS", duplicate_groups, flush=True)
    assert all(len(group) == 2 for group in duplicate_groups.values())
    bones = world_pose(arm)
    assert set(bones) == set(BUILD["bones"]) and len(bones) == 24
    geometry = Geometry(body, base, arm, vertex_map=correspondence)
    rows = []
    seam_delta = 0.
    seam_pairs = tuple(duplicate_groups.values())
    for frame in QUARTERS:
        time_set(scene, first + frame)
        xyz = positions(body)
        seam_delta = max(seam_delta, *(float(np.linalg.norm(xyz[left] - xyz[right])) for left, right in seam_pairs))
        rows.append(geometry.sample(frame, world_pose(arm)))
    assert seam_delta < .0003, seam_delta
    summary = geometry.verify(rows, proof)
    metrics = ("bodyRadiusUU", "medianHeadDescentUU", "topSilhouetteDescentUU", "wholeMeshDeckClearanceUU")
    difference = {key: max(abs(a[key] - b[key]) for a, b in zip(rows, readback["quarterFrames"], strict=True))
                  for key in metrics}
    assert max(difference.values()) < .003, difference
    padding = None
    if last - first > LAST:
        time_set(scene, last)
        padding = {"frame": last, "insideClip": False,
                   "surfaceDriftFromTerminalUU": float(np.linalg.norm(positions(body) - geometry.terminal, axis=1).max())}
    write("unreal-skinned-readback.json", {
        "status": "pass", "scope": "Direct re-skin of the exact independently reopened UE preview export.",
        "productionEligibility": False, "packageSHA256": sha(package), "unrealPreviewFBXSHA256": sha(path),
        "sourceAnimationFBXSHA256": sha(FBX), "sourceBodySHA256": sha(BODYPATH), "baseSHA256": sha(BASEPATH),
        "exactControlImageSHA256": sha(END), "rootSkinCluster": cluster,
        "fps": FPS, "intervals": LAST, "keys": LAST + 1, "sourceFrameRange": [first, last],
        "runtimeSampledFbxFrameRange": [first, first + LAST], "exporterPadding": padding,
        "frozenMeshVertices": len(stock), "exportedMeshVertices": len(observed),
        "matchedFrozenVertexCount": len(unique), "maxUEToFrozenMeshNeutralGapUU": gap,
        "splitSeamVertexIndices": duplicate_groups, "maxSplitSeamDistanceAcrossClipUU": seam_delta,
        "maxUEToIndependentBlenderMotionDifference": difference, "geometry": summary, "quarterFrames": rows,
    })
    print("JABBERWOCK_DEATHSETTLE_UE_SKIN_PASS", sha(OUT / "unreal-skinned-readback.json"), flush=True)


proof, source_cue = verify_sources()
{"author": author, "audit": audit, "audit-ue": audit_unreal}[args.phase](proof, source_cue)