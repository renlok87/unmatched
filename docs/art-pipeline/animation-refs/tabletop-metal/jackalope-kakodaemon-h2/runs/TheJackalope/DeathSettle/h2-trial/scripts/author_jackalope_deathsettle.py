"""Author and independently re-read the bounded Jackalope DeathSettle cue on the corrected H2 rig."""
import hashlib
import json
import math
import os
from pathlib import Path
import sys

import bpy
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree
import numpy as np

ROOT = Path(os.environ["JACKALOPE_DEATHSETTLE_RUN_DIR"]).resolve(strict=True)
MAIN = Path(os.environ["UNMATCHED_REPO_ROOT"]).resolve(strict=True)
if Path(__file__).resolve().parent.name == "scripts" and ROOT.is_relative_to(Path(__file__).resolve().parent.parent):
    raise ValueError("Replay output must be a separate scratch directory")
sys.dont_write_bytecode = True
sys.path.insert(0, str(MAIN / "tools/tripo-pipeline/anim"))
sys.path.insert(0, str(MAIN / "tools/art/tabletop_metal"))
from clip_author import export_clip
from measure_creature_probe_transitions import clearance

solver = (MAIN / "docs/art-pipeline/rig/quadruped-probe-2026-11-28/probe_quadruped.py").read_text(encoding="utf-8")
exec(solver[solver.index("def aim("):solver.index("def pulse(")], globals())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path, with_animation=False):
    old = set(bpy.context.scene.objects)
    bpy.ops.import_scene.fbx(filepath=str(path), use_anim=with_animation)
    objects = set(bpy.context.scene.objects) - old
    mesh, = [obj for obj in objects if obj.type == "MESH"]
    rig = next((obj for obj in objects if obj.type == "ARMATURE"), None)
    return mesh, rig


def points(obj):
    evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = evaluated.to_mesh()
    try:
        coords = np.empty(3 * len(mesh.vertices), dtype=np.float32)
        mesh.vertices.foreach_get("co", coords)
        matrix = np.asarray(evaluated.matrix_world, dtype=np.float64)
        return coords.reshape((-1, 3)) @ matrix[:3, :3].T + matrix[:3, 3]
    finally:
        evaluated.to_mesh_clear()


def ease(frame, start, end):
    t = max(0.0, min(1.0, (frame - start) / (end - start)))
    return t * t * (3.0 - 2.0 * t)


MOTION_ROOT = Path(os.environ.get("JACKALOPE_DEATHSETTLE_SOURCE_ROOT", MAIN)).resolve(strict=True)
PLAN = MOTION_ROOT / "docs/art-pipeline/animation-refs/tabletop-metal/jackalope-kakodaemon-h2/video-plan.json"
REVIEW = PLAN.parent / "runs/TheJackalope/DeathSettle/review.json"
FIGURE = next(row for row in json.loads(PLAN.read_bytes())["figures"] if row["key"] == "TheJackalope")
DONOR = FIGURE["ueHandoff"]["rigDonor"]
BODY = next(root / DONOR["body"]["path"] for root in (MOTION_ROOT, MAIN) if (root / DONOR["body"]["path"]).is_file())
BASE = next(root / DONOR["base"]["path"] for root in (MOTION_ROOT, MAIN) if (root / DONOR["base"]["path"]).is_file())
BODY_SHA = "a26be724ec9de0d8d70783d3507ad8c773f45cd5ff1ed5cb4e13f80442778fc3"
BASE_SHA = "fe2c651360c4bf7256c8f3300caebb03438754a61c32ebbfcfe9e5bbd16ad85b"
SCALE = 1.60
TO_UU = 100 * SCALE
RADIUS_LIMIT = 33.60
FPS, LAST = 24, 21
ONSET, ACCENT, HOLD = 0, 16, 16
SAMPLES = [i / 4 for i in range(LAST * 4 + 1)]
PAWS = ("fore_paw.L", "fore_paw.R", "hind_paw.L", "hind_paw.R")
FIXED = ("root", *PAWS)
NAME = "AM_TheJackalope_DeathSettle_FlowCueTrial"
BLEND = ROOT / (NAME + ".blend")
FBX = ROOT / (NAME + ".fbx")


def receipt(path, data):
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def verify_inputs():
    review = json.loads(REVIEW.read_bytes())
    cue = review["boundedConcept"]
    if (review["decision"] != "retake" or cue["variant"] != "A" or cue["motionCues"][0]["frames"] != [24, 36]
            or digest(MOTION_ROOT / cue["video"]) != cue["sha256"] or digest(BODY) != BODY_SHA
            or digest(BASE) != BASE_SHA or DONOR["scale"] != SCALE):
        raise ValueError("Unexpected Jackalope source package, gameplay scale or reviewed motion cue")
    return {"reviewSHA256": digest(REVIEW), "fullReferenceDecision": "retake", **cue}


def frame_set(scene, time):
    index = math.floor(time)
    scene.frame_set(index, subframe=time - index)


def world_pose(rig):
    return {bone.name: rig.matrix_world @ bone.matrix for bone in rig.pose.bones}


def hierarchy(rig):
    return {bone.name: bone.parent.name if bone.parent else None for bone in rig.data.bones}


def progress(frame):
    u = max(0.0, min(1.0, (frame - ONSET) / (HOLD - ONSET)))
    return .68 * u + .32 * ease(u, 0, 1)


class Controls:
    def __init__(self, rig):
        self.rig = rig
        self.inverse = rig.matrix_world.inverted()
        self.metric = self.inverse.to_3x3()
        self.pitch_axis = (self.metric @ Vector((0, 1, 0))).normalized()
        self.rest = {bone.name: bone.matrix_local.copy() for bone in rig.data.bones}
        self.local_rest_inverse = {
            bone.name: (self.rest[bone.parent.name].inverted() @ self.rest[bone.name]).inverted()
            if bone.parent else self.rest[bone.name].inverted()
            for bone in rig.data.bones
        }
        for bone in rig.pose.bones:
            bone.rotation_mode = "QUATERNION"

    def displacement(self, forward, height):
        return Matrix.Translation(self.metric @ Vector((forward / TO_UU, 0, height / TO_UU)))

    def around_pivot(self, name, angle):
        pivot = self.rest[name].translation
        turn = Quaternion(self.pitch_axis, math.radians(angle)).to_matrix().to_4x4()
        return Matrix.Translation(pivot) @ turn @ Matrix.Translation(-pivot)

    def target(self, amount):
        if amount == 0:
            return self.rest
        result = dict(self.rest)
        chest = self.displacement(-.14 * amount, -2.20 * amount)
        pelvis = self.displacement(0, -1.30 * amount)
        result["chest"] = chest @ self.rest["chest"]
        result["pelvis"] = pelvis @ self.rest["pelvis"]
        result["tail"] = pelvis @ self.rest["tail"]
        for name, forward, height, pitch in (("neck", -.22, -2.66, 2.80), ("head", -.55, -3.20, 5.40)):
            result[name] = self.displacement(forward * amount, height * amount) @ self.around_pivot(name, pitch * amount) @ self.rest[name]
        for pair, offset in (("fore", chest), ("hind", pelvis)):
            for side in ("L", "R"):
                upper, lower, paw = (f"{pair}_{part}.{side}" for part in ("upper", "lower", "paw"))
                a, k, p = (self.rest[name].translation for name in (upper, lower, paw))
                start = offset @ a
                knee = solve_knee(start, p, (k - a).length, (p - k).length, offset @ k)
                result[upper] = aim(self.rest[upper], start, knee)
                result[lower] = aim(self.rest[lower], knee, p)
        return result

    def apply(self, transforms, frame=None):
        for bone in self.rig.pose.bones:
            name = bone.name
            if transforms is self.rest:
                bone.location = (0, 0, 0)
                bone.rotation_quaternion = (1, 0, 0, 0)
                bone.scale = (1, 1, 1)
            else:
                left = self.local_rest_inverse[name]
                if bone.parent:
                    left = left @ transforms[bone.parent.name].inverted()
                bone.location, bone.rotation_quaternion, bone.scale = (left @ transforms[name]).decompose()
                bone.rotation_quaternion.normalize()
            if frame is not None:
                for prop in ("location", "rotation_quaternion", "scale"):
                    bone.keyframe_insert(data_path=prop, frame=frame, group=name)
        bpy.context.view_layer.update()


class Geometry:
    def __init__(self, body, rig, base):
        self.body = body
        self.rig = rig
        self.neutral = points(body) * TO_UU
        self.pedestal = points(base) * TO_UU
        self.pose0 = world_pose(rig)
        self.deck = float(self.pedestal[:, 2].max())
        self.surface = BVHTree.FromPolygons(self.pedestal.tolist(), [tuple(face.vertices) for face in base.data.polygons])
        self.base_radius = self.radial(self.pedestal)
        self.neutral_floor = clearance(self.neutral, self.deck, self.surface)
        self.rest_inverse = np.asarray(self.pose0["head"].inverted())
        groups = {group.index: group.name.replace("_L", ".L").replace("_R", ".R") for group in body.vertex_groups}
        weights = [{groups[entry.group]: entry.weight for entry in vertex.groups} for vertex in body.data.vertices]
        floor_selection = self.neutral[:, 2] < self.neutral[:, 2].min() + .3 * SCALE
        self.soles = {name: np.array([i for i, weight in enumerate(weights) if weight.get(name, 0) > .95 and floor_selection[i]]) for name in PAWS}
        self.rigid_head = np.array([i for i, weight in enumerate(weights) if weight.get("head", 0) > .99999])
        crown_floor = self.neutral[:, 2].min() + np.ptp(self.neutral[:, 2]) * .72
        self.crown = np.flatnonzero(self.neutral[:, 2] >= crown_floor)
        self.muzzle = self.rigid_head[self.neutral[self.rigid_head, 2] < crown_floor]
        front = np.quantile(self.neutral[self.muzzle, 0], .91)
        self.muzzle = self.muzzle[self.neutral[self.muzzle, 0] > front]
        self.rest_head_weights = min(weights[i].get("head", 0) for i in self.crown)
        self.terminal = None
        tail = np.array([i for i, weight in enumerate(weights) if weight.get("tail", 0) > .5])
        torso = np.array([i for i, weight in enumerate(weights) if weight.get("chest", 0) + weight.get("pelvis", 0) > .65])
        belly = torso[self.neutral[torso, 2] < np.quantile(self.neutral[torso, 2], .45)]
        self.regions = {"muzzle": self.muzzle, "tail": tail, "belly": belly}
        if any(len(region) < 30 for region in self.regions.values()):
            raise ValueError(f"Missing corrected-rig deck clearance region: { {k: len(v) for k, v in self.regions.items()} }")
        self.head_local = self.transform(self.neutral / TO_UU, self.rest_inverse)
        if not (len(self.rigid_head) > 1000 and len(self.crown) > 100 and len(self.muzzle) > 40 and all(len(ids) > 80 for ids in self.soles.values())):
            raise ValueError("Corrected donor does not expose the expected crown, muzzle and sole regions")

    @staticmethod
    def transform(points_, matrix):
        return points_ @ matrix[:3, :3].T + matrix[:3, 3]

    @staticmethod
    def radial(coords):
        return float(np.hypot(coords[:, 0], coords[:, 1]).max())

    def sample(self, frame, vertices, bones):
        change = vertices - self.neutral
        lengths = np.linalg.norm(change, axis=1)
        rigidity = np.linalg.norm(vertices - self.transform(self.head_local, np.asarray(bones["head"])) * TO_UU, axis=1)
        if frame == HOLD:
            self.terminal = vertices.copy()
        terminal_drift = float(np.linalg.norm(vertices - self.terminal, axis=1).max()) if frame >= HOLD else None
        return {
            "frame": frame, "bodyRadiusUU": self.radial(vertices),
            "deckRegionClearanceUU": {name: float(vertices[ids, 2].min() - self.deck) for name, ids in self.regions.items()},
            "terminalHoldVertexDriftUU": terminal_drift,
            "pelvisOffsetUU": list((bones["pelvis"].translation - self.pose0["pelvis"].translation) * TO_UU), "deckClearanceUU": clearance(vertices, self.deck, self.surface),
            "maxVertexDriftUU": float(lengths.max()),
            "soleDriftUU": {name: float(lengths[ids].max()) for name, ids in self.soles.items()},
            "fixedBoneDriftUU": max((bones[name].translation - self.pose0[name].translation).length * TO_UU for name in FIXED),
            "rigidHeadDeviationUU": float(rigidity[self.rigid_head].max()),
            "crownDeviationUU": float(rigidity[self.crown].max()),
            "chestOffsetUU": list((bones["chest"].translation - self.pose0["chest"].translation) * TO_UU),
            "muzzleMedianOffsetUU": np.median(change[self.muzzle], axis=0).tolist(),
        }

    def summarize(self, rows):
        apex = rows[ACCENT * 4]
        stats = {
            "samples": len(rows), "intervalsBetweenSamples": .25, "neutralDeckClearanceUU": self.neutral_floor,
            "measuredStaticPedestalRadiusUU": self.base_radius,
            "certifiedDesignPedestalRadiusUU": 21 * SCALE,
            "staticPedestalMeasuredExcessOverDesignUU": self.base_radius - 21 * SCALE,
            "maxBodyRadiusUU": max(row["bodyRadiusUU"] for row in rows),
            "bodyRadiusLimitUU": RADIUS_LIMIT,
            "maxSoleDriftUU": {name: max(row["soleDriftUU"][name] for row in rows) for name in PAWS},
            "soleVertexCounts": {name: len(indices) for name, indices in self.soles.items()},
            "worstDeckClearanceUU": min(row["deckClearanceUU"] for row in rows),
            "maxFixedBoneDriftUU": max(row["fixedBoneDriftUU"] for row in rows),
            "maxRigidHeadDeviationUU": max(row["rigidHeadDeviationUU"] for row in rows),
            "maxCrownDeviationUU": max(row["crownDeviationUU"] for row in rows),
            "crownVertexCount": len(self.crown), "crownMinimumHeadWeight": self.rest_head_weights,
            "rigidHeadVertexCount": len(self.rigid_head), "muzzleProxyVertexCount": len(self.muzzle),
            "initialNeutralVertexDriftUU": rows[0]["maxVertexDriftUU"],
            "maxTerminalHoldVertexDriftUU": max(row["terminalHoldVertexDriftUU"] for row in rows if row["frame"] >= HOLD),
            "terminalDisplacementFromNeutralUU": rows[-1]["maxVertexDriftUU"],
            "deckRegionVertexCounts": {name: len(ids) for name, ids in self.regions.items()},
            "minDeckRegionClearanceUU": {name: min(row["deckRegionClearanceUU"][name] for row in rows) for name in self.regions},
            "terminal": apex,
        }
        print("JACKALOPE_GEOMETRY", json.dumps(stats), flush=True)
        if (stats["maxBodyRadiusUU"] > RADIUS_LIMIT or max(stats["maxSoleDriftUU"].values()) > .006
                or stats["maxFixedBoneDriftUU"] > .005 or stats["worstDeckClearanceUU"] < self.neutral_floor - .006
                or stats["maxRigidHeadDeviationUU"] > .0002 or stats["maxCrownDeviationUU"] > .0002
                or stats["initialNeutralVertexDriftUU"] > .0003 or stats["maxTerminalHoldVertexDriftUU"] > .0003
                or stats["terminalDisplacementFromNeutralUU"] < 2.5 or min(stats["minDeckRegionClearanceUU"].values()) <= .02
                or not -2.23 < apex["chestOffsetUU"][2] < -2.17 or not -1.33 < apex["pelvisOffsetUU"][2] < -1.27
                or not -4.2 < apex["muzzleMedianOffsetUU"][2] < -3.3):
            raise ValueError(f"DeathSettle geometry exceeded the corrected H2 bounds: {stats}")
        for channel in ("chestOffsetUU", "pelvisOffsetUU", "muzzleMedianOffsetUU"):
            heights = [row[channel][2] for row in rows]
            if any(b - a > .001 for a, b in zip(heights, heights[1:])):
                raise ValueError(f"Unexpected rebound in {channel}")
        if any(row["chestOffsetUU"][2] - apex["chestOffsetUU"][2] <= .0001 for row in rows[:HOLD * 4]):
            raise ValueError("Lower terminal occurred before the designated hold")
        return stats


def check_hierarchy(rig):
    build = "art/pipeline-candidates/ASSET-THE-JACKALOPE-001/20261128-h2-tripo/export/build-report.json"
    expected = json.loads((MAIN / build).read_bytes())["bones"]
    if hierarchy(rig) != expected or len(expected) != 18:
        raise ValueError("Unexpected corrected Jackalope hierarchy")


def author():
    cue = verify_inputs()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    body, rig = load(BODY)
    pedestal, _ = load(BASE)
    scene.render.fps, scene.render.fps_base = FPS, 1
    scene.frame_start, scene.frame_end = 0, LAST
    body.name, pedestal.name = "Jackalope corrected H2 skin", "Frozen gold-band pedestal"
    frame_set(scene, 0)
    check_hierarchy(rig)
    geometry = Geometry(body, rig, pedestal)
    controls = Controls(rig)
    for frame in range(LAST + 1):
        controls.apply(controls.target(progress(frame)), frame)
    action = rig.animation_data.action
    action.name = NAME
    action.use_frame_range = True
    action.frame_start, action.frame_end = 0, LAST
    action.use_cyclic = False
    curves = action.layers[0].strips[0].channelbag(rig.animation_data.action_slot).fcurves
    for curve in curves:
        for key in curve.keyframe_points:
            key.interpolation = "LINEAR"
        if len(curve.keyframe_points) != LAST + 1 or any(
                key.co[1] != curve.keyframe_points[HOLD].co[1] for key in list(curve.keyframe_points)[HOLD:]):
            raise ValueError("DeathSettle channels must keep exact terminal hold keys")
    for frame, label in ((0, "Neutral"), (HOLD, "Lower hold starts"), (LAST, "Lower terminal")):
        scene.timeline_markers.new(label, frame=frame)
    stats = []
    for frame in SAMPLES:
        frame_set(scene, frame)
        stats.append(geometry.sample(frame, points(body) * TO_UU, world_pose(rig)))
    summary = geometry.summarize(stats)
    frame_set(scene, 0)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND), compress=True)
    rig.scale *= 100
    bpy.context.view_layer.update()
    preset = json.loads((MAIN / "blender/_tools/presets/UM_FBX_v1.json").read_bytes())
    export_clip(rig, [], FBX, preset)
    receipt(ROOT / "authoring.json", {
        "status": "pass", "productionEligibility": False, "bodySHA256": BODY_SHA, "baseSHA256": BASE_SHA,
        "animationFbxSHA256": digest(FBX), "editableBlendSHA256": digest(BLEND), "reference": cue,
        "fps": FPS, "frames": LAST + 1, "intervals": LAST, "durationSeconds": LAST / FPS, "loop": False,
        "onsetFrame": ONSET, "terminalHoldFromFrame": HOLD, "displayScale": SCALE,
        "boneCount": len(rig.data.bones), "triangles": len(body.data.polygons), "geometry": summary, "quarterFrames": stats,
    })


def audit():
    verify_inputs()
    manifest = json.loads((ROOT / "authoring.json").read_bytes())
    if digest(FBX) != manifest["animationFbxSHA256"] or digest(BLEND) != manifest["editableBlendSHA256"]:
        raise ValueError("Authoring files changed before the independent import")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    body, rig = load(BODY)
    base, _ = load(BASE)
    scene.render.fps, scene.render.fps_base = FPS, 1
    scene.frame_start, scene.frame_end = 0, LAST
    frame_set(scene, 0)
    check_hierarchy(rig)
    geometry = Geometry(body, rig, base)
    controls = Controls(rig)
    stock = set(scene.objects)
    bpy.ops.import_scene.fbx(filepath=str(FBX), use_anim=True)
    exchanged, = set(scene.objects) - stock
    check_hierarchy(exchanged)
    first, last = exchanged.animation_data.action.frame_range
    if last - first != LAST or scene.render.fps != FPS:
        raise ValueError(f"Wrong FBX coverage: {first=}, {last=}, fps={scene.render.fps}")
    frame_set(scene, first)
    imported_rest = world_pose(exchanged)
    names = tuple(geometry.pose0)
    wanted = np.array([list(geometry.pose0[name].translation) for name in names])
    observed = np.array([list(imported_rest[name].translation) for name in names])
    a, b = observed - observed.mean(axis=0), wanted - wanted.mean(axis=0)
    u, _, vh = np.linalg.svd(a.T @ b)
    align = u @ vh
    if np.linalg.det(align) < .99999:
        raise ValueError("Export uses a mirrored rather than proper stock coordinate transform")
    scale = np.sum(a @ align * b) / np.sum(a * a)
    offset = wanted.mean(axis=0) - observed.mean(axis=0) @ align * scale
    neutral_error = float(np.linalg.norm(observed @ align * scale + offset - wanted, axis=1).max() * TO_UU)
    if neutral_error > .00015:
        raise ValueError(f"Roundtrip FBX f0 differs from stock: {neutral_error} UU")
    rows = []
    for frame in SAMPLES:
        frame_set(scene, first + frame)
        actual = world_pose(exchanged)
        goal = {}
        for name, original in geometry.pose0.items():
            recovered = actual[name]
            rotation = recovered.to_quaternion() @ imported_rest[name].to_quaternion().inverted()
            normalized = align.T @ np.asarray(rotation.to_matrix()) @ align
            world = Matrix(normalized.tolist()).to_4x4() @ original
            world.translation = Vector((np.asarray(recovered.translation) @ align * scale + offset).tolist())
            goal[name] = controls.inverse @ world
        controls.apply(goal)
        rows.append(geometry.sample(frame, points(body) * TO_UU, world_pose(rig)))
    summary = geometry.summarize(rows)
    pairs = tuple(zip(rows, manifest["quarterFrames"], strict=True))
    differences = {
        "maxRadiusDifferenceUU": max(abs(row["bodyRadiusUU"] - native["bodyRadiusUU"]) for row, native in pairs),
        "maxChestDifferenceUU": max(float(np.linalg.norm(np.asarray(row["chestOffsetUU"]) - native["chestOffsetUU"])) for row, native in pairs),
        "maxMuzzleDifferenceUU": max(float(np.linalg.norm(np.asarray(row["muzzleMedianOffsetUU"]) - native["muzzleMedianOffsetUU"])) for row, native in pairs),
    }
    if max(differences.values()) > .001:
        raise ValueError(f"FBX roundtrip changed the authored settling pose: {differences}")
    receipt(ROOT / "blender-roundtrip.json", {
        "status": "pass", "productionEligibility": False, "method": "Independent process reimports the animation-only FBX and reapplies decoded quarter-frame transforms to the exact corrected stock skinned mesh.",
        "animationFbxSHA256": digest(FBX), "editableBlendSHA256": digest(BLEND), "authoringSHA256": digest(ROOT / "authoring.json"),
        "sourceBodySHA256": BODY_SHA, "baseSHA256": BASE_SHA, "reference": manifest["reference"],
        "fps": FPS, "loop": False, "rawFrameRange": [first, last], "keys": LAST + 1,
        "neutralBoneHeadResidualUU": neutral_error, **differences, "geometry": summary, "quarterFrames": rows,
    })


if __name__ == "__main__":
    audit() if "--audit" in sys.argv else author()
