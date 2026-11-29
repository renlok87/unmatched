"""Small H2 Wolf lunge and quarter-frame FBX skinned readback audit."""
import json
import math
from pathlib import Path
import sys
import bpy
from mathutils import Matrix, Quaternion, Vector
import numpy as np

ROOT = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT))
from wolf_death_pose import BASE, FIGURE, MAIN, SOURCE, aim, digest, ease, export_clip, load, points, solve_knee

NAME = "AM_Wolf_LungeAttack_R2_TimingProbe"
CUE = MAIN / "art/animation-refs/ASSET-WOLF-001/tabletop-metal/Wolf/h2-preview/LungeAttack-Flow-R2/A/ref.mp4"
SOURCE_SHA = "e1347b7663dc163378e23a9aa2c090591bd27142e2807a93497a4185aefd2b23"
BASE_SHA = "968d8485eb56725e4aca51c2ea300465fa2f7ed975681d20ea3133d0c0323fa8"
CUE_SHA = "a5f92eef35c320fbd75974f9034916abac3c69f36f9e526f91f06b22c69b8ddf"
FPS, ACCENT, LAST = 24, 7, 14
TO_UU = 100 * FIGURE["scale"]
RADIUS = 33.60
SAMPLES = [quarter / 4 for quarter in range(4 * LAST + 1)]
POSE_NAMES = ("fore_paw.L", "fore_paw.R", "hind_paw.L", "hind_paw.R")


def pulse(frame):
    distance = 1 - abs(frame - ACCENT) / ACCENT
    return .72 * distance + .28 * ease(distance, 0, 1)


def set_frame(scene, frame):
    integer = math.floor(frame)
    scene.frame_set(integer, subframe=frame - integer)


def world_pose(rig):
    return {bone.name: rig.matrix_world @ bone.matrix for bone in rig.pose.bones}


def hierarchy(rig):
    return {bone.name: bone.parent.name if bone.parent else None for bone in rig.data.bones}


class Author:
    def __init__(self, rig):
        self.rig = rig
        self.rest = {bone.name: bone.matrix_local.copy() for bone in rig.data.bones}
        self.basis_left = {}
        self.world_inverse = rig.matrix_world.inverted()
        self.world_to_rig = self.world_inverse.to_3x3()
        self.axis = (self.world_to_rig @ Vector((0, 1, 0))).normalized()
        for bone in rig.pose.bones:
            bone.rotation_mode = "QUATERNION"
            parent = bone.parent
            local_rest = self.rest[parent.name].inverted() @ self.rest[bone.name] if parent else self.rest[bone.name]
            self.basis_left[bone.name] = local_rest.inverted()

    def shift(self, forward, down):
        return Matrix.Translation(self.world_to_rig @ (Vector((forward, 0, -down)) / TO_UU))

    def pitch(self, point, degrees):
        rotation = Quaternion(self.axis, math.radians(degrees)).to_matrix().to_4x4()
        return Matrix.Translation(point) @ rotation @ Matrix.Translation(-point)

    def matrices(self, progress, head_forward, head_degrees):
        rest = self.rest
        if progress == 0:
            return rest
        chest = self.shift(.52 * progress, .86 * progress)
        neck = self.shift(.33 * progress, 1.02 * progress)
        head = self.shift(head_forward, 1.95 * progress)
        mapped = dict(rest)
        mapped["chest"] = chest @ rest["chest"]
        mapped["neck"] = neck @ self.pitch(rest["neck"].translation, 1.6 * progress) @ rest["neck"]
        mapped["head"] = head @ self.pitch(rest["head"].translation, head_degrees * progress) @ rest["head"]
        for side in ("L", "R"):
            upper, lower, paw = (f"fore_{part}.{side}" for part in ("upper", "lower", "paw"))
            a, k, p = (rest[name].translation for name in (upper, lower, paw))
            start = chest @ a
            knee = solve_knee(start, p, (k - a).length, (p - k).length, chest @ k)
            mapped[upper] = aim(rest[upper], start, knee)
            mapped[lower] = aim(rest[lower], knee, p)
        return mapped

    def apply(self, mapped, frame=None, previous=None):
        for bone in self.rig.pose.bones:
            name = bone.name
            basis = self.basis_left[name]
            if bone.parent:
                basis = basis @ mapped[bone.parent.name].inverted()
            location, rotation, scale = (basis @ mapped[name]).decompose()
            rotation.normalize()
            if frame is not None:
                if name in previous:
                    rotation.make_compatible(previous[name])
                previous[name] = rotation.copy()
                if pulse(frame) == 0:
                    location = Vector((0, 0, 0))
                    rotation = Quaternion((1, 0, 0, 0))
                    scale = Vector((1, 1, 1))
            bone.location, bone.rotation_quaternion, bone.scale = location, rotation, scale
            if frame is not None:
                for channel in ("location", "rotation_quaternion", "scale"):
                    bone.keyframe_insert(data_path=channel, frame=frame)
        bpy.context.view_layer.update()


class Gauge:
    def __init__(self, body, base, rig):
        self.body = body
        self.rig = rig
        self.neutral = points(body) * TO_UU
        self.pedestal = points(base) * TO_UU
        self.center = (self.pedestal.min(axis=0) + self.pedestal.max(axis=0)) / 2
        self.deck = float(self.pedestal[:, 2].max())
        self.pedestal_radius = self.radius(self.pedestal)
        self.rest_pose = world_pose(rig)
        groups = {group.index: group.name.replace("_L", ".L").replace("_R", ".R") for group in body.vertex_groups}
        weights = [{groups[w.group]: w.weight for w in vertex.groups} for vertex in body.data.vertices]
        self.paws = {
            name: np.array([i for i, w in enumerate(weights) if w.get(name, 0) > .95 and self.neutral[i, 2] <= self.deck + .003 * TO_UU])
            for name in POSE_NAMES
        }
        x_limit = np.quantile(self.neutral[:, 0], .99)
        self.muzzle = np.array([i for i, w in enumerate(weights) if w.get("head", 0) > .99999 and self.neutral[i, 0] > x_limit])
        self.head = np.array([i for i, w in enumerate(weights) if w.get("head", 0) > .99999 and sum(w.values()) < 1.00002])
        self.head_distances = np.linalg.norm(self.neutral[self.head] - self.neutral[self.head[0]], axis=1)
        if len(self.muzzle) < 100 or any(len(ids) < 90 for ids in self.paws.values()):
            raise ValueError("Canonical sole or muzzle regions absent")

    def radius(self, mesh):
        return float(np.hypot(*(mesh[:, :2] - self.center[:2]).T).max())

    def sample(self, frame, pose, skeleton):
        motion = pose - self.neutral
        distances = np.linalg.norm(motion, axis=1)
        head_distances = np.linalg.norm(pose[self.head] - pose[self.head[0]], axis=1)
        max_pinned = max((skeleton[name].translation - self.rest_pose[name].translation).length * TO_UU for name in ("root", "pelvis", *POSE_NAMES))
        return {
            "frame": frame,
            "bodyRadiusUU": self.radius(pose),
            "muzzleMedianDisplacementUU": np.median(motion[self.muzzle], axis=0).tolist(),
            "chestDisplacementUU": list((skeleton["chest"].translation - self.rest_pose["chest"].translation) * TO_UU),
            "maxBodyVertexDisplacementUU": float(distances.max()),
            "deckClearanceUU": float(pose[:, 2].min() - self.deck),
            "maxRigidHeadDistanceDeltaUU": float(np.max(np.abs(head_distances - self.head_distances))),
            "maxPinnedBoneHeadDriftUU": max_pinned,
            "pawDriftUU": {name: float(distances[ids].max()) for name, ids in self.paws.items()},
        }

    def summarize(self, rows):
        accent = rows[ACCENT * 4]
        out = {
            "samples": len(rows),
            "accent": accent,
            "muzzleVertices": len(self.muzzle),
            "rigidHeadVertices": len(self.head),
            "pawVertices": {name: len(ids) for name, ids in self.paws.items()},
            "staticPedestalRadiusUU": self.pedestal_radius,
            "maxBodyRadiusUU": max(row["bodyRadiusUU"] for row in rows),
            "minDeckClearanceUU": min(row["deckClearanceUU"] for row in rows),
            "maxRigidHeadDistanceDeltaUU": max(row["maxRigidHeadDistanceDeltaUU"] for row in rows),
            "maxPinnedBoneHeadDriftUU": max(row["maxPinnedBoneHeadDriftUU"] for row in rows),
            "maxPawDriftUU": {name: max(row["pawDriftUU"][name] for row in rows) for name in self.paws},
            "maxEndpointBodyVertexDriftUU": max(rows[0]["maxBodyVertexDisplacementUU"], rows[-1]["maxBodyVertexDisplacementUU"]),
        }
        return out


def choose_and_key(scene, author, gauge):
    # Pitch preserves the closed jaw as one rigid shape and clears the neutral radial extremum.
    # A rigid positive-X translation of the entire head would already breach the cell budget.
    neutral_radius = gauge.radius(gauge.neutral)
    target = min(RADIUS - .00008, neutral_radius - .000035)
    candidates = []
    for degrees in (-2, -3, -4, -5, -6, -7, -8):
        lo, hi = -3.0, 2.0
        for _ in range(15):
            mid = (lo + hi) / 2
            author.apply(author.matrices(1, mid, degrees))
            if gauge.radius(points(gauge.body) * TO_UU) <= target:
                lo = mid
            else:
                hi = mid
        author.apply(author.matrices(1, lo, degrees))
        coords = points(gauge.body) * TO_UU
        muzzle = np.median((coords - gauge.neutral)[gauge.muzzle], axis=0)
        candidates.append((degrees, lo, muzzle.tolist(), gauge.radius(coords)))
    print("PITCH_CANDIDATES", candidates, flush=True)
    viable = [item for item in candidates if item[2][0] >= .022 and item[2][2] <= -.70]
    if not viable:
        raise ValueError("No compact forward/down muzzle compromise on the stocked silhouette")
    degrees, offset, _, _ = max(viable, key=lambda item: item[2][0] if item[2][2] <= -1 else 0)
    previous = {}
    directions = []
    for frame in range(LAST + 1):
        progress = pulse(frame)
        x = offset * progress
        if progress:
            # Solve only when needed. Protect margin for independent translation/rotation interpolation.
            return_margin = .002 * progress
            for _ in range(8):
                author.apply(author.matrices(progress, x, degrees))
                reach = gauge.radius(points(gauge.body) * TO_UU)
                if reach <= target - return_margin:
                    break
                x -= reach - (target - return_margin) + .00008
            else:
                raise ValueError(f"Frame {frame} could not clear radial target")
        author.apply(author.matrices(progress, x, degrees), frame, previous)
        directions.append({"frame": frame, "pulse": progress, "headControlXUU": x, "headPitchDegrees": degrees * progress})
    action = author.rig.animation_data.action
    action.name = NAME
    curves = action.layers[0].strips[0].channelbag(author.rig.animation_data.action_slot).fcurves
    for curve in curves:
        for key in curve.keyframe_points:
            key.interpolation = "LINEAR"
    return directions


def read_fbx(scene, fbx, author, gauge, authored):
    before = set(scene.objects)
    bpy.ops.import_scene.fbx(filepath=str(fbx), use_anim=True)
    objects = set(scene.objects) - before
    if len(objects) != 1:
        raise ValueError("Expected one armature-only animation object")
    rig, = objects
    if hierarchy(author.rig) != hierarchy(rig):
        raise ValueError("Changed H2 hierarchy in animation FBX")
    action = rig.animation_data.action
    first, last = action.frame_range
    if abs(last - first - LAST) > .0001 or scene.render.fps != FPS:
        raise ValueError(f"Unexpected FBX time range {first}..{last} at {scene.render.fps} fps")
    set_frame(scene, first)
    recovered_rest = world_pose(rig)
    names = tuple(gauge.rest_pose)
    original = np.array([list(gauge.rest_pose[name].translation) for name in names])
    recovered = np.array([list(recovered_rest[name].translation) for name in names])
    a, b = recovered - recovered.mean(axis=0), original - original.mean(axis=0)
    u, _, vh = np.linalg.svd(a.T @ b)
    rotation = u @ vh
    if np.linalg.det(rotation) < .99999:
        raise ValueError("Unexpected reflected FBX coordinate system")
    scale = np.sum(a @ rotation * b) / np.sum(a * a)
    offset = original.mean(axis=0) - recovered.mean(axis=0) @ rotation * scale
    author.rig.animation_data.action = None
    max_point_error = 0
    max_position_error = 0
    max_angle_error = 0
    rows = []
    for frame, (target_pose, target_points) in zip(SAMPLES, authored):
        set_frame(scene, first + frame)
        reimported_pose = world_pose(rig)
        mapped = {}
        for name in names:
            observed = reimported_pose[name]
            relative = observed.to_quaternion() @ recovered_rest[name].to_quaternion().inverted()
            transported = rotation.T @ np.asarray(relative.to_matrix()) @ rotation
            expected_rotation = target_pose[name].to_quaternion() @ gauge.rest_pose[name].to_quaternion().inverted()
            norm = np.linalg.norm(transported - np.asarray(expected_rotation.to_matrix()))
            angle = math.degrees(2 * math.asin(min(1, float(norm) / (2 * math.sqrt(2)))))
            max_angle_error = max(max_angle_error, angle)
            world = Matrix(transported.tolist()).to_4x4() @ gauge.rest_pose[name]
            world.translation = Vector((np.asarray(observed.translation) @ rotation * scale + offset).tolist())
            max_position_error = max(max_position_error, (world.translation - target_pose[name].translation).length * TO_UU)
            mapped[name] = author.world_inverse @ world
        author.apply(mapped)
        coords = points(gauge.body) * TO_UU
        max_point_error = max(max_point_error, float(np.linalg.norm(coords - target_points, axis=1).max()))
        rows.append(gauge.sample(frame, coords, world_pose(author.rig)))
    if max_position_error > .006 or max_angle_error > .035 or max_point_error > .008:
        raise ValueError(f"FBX changed authored pose: {max_position_error}, {max_angle_error}, {max_point_error}")
    return rows, {
        "firstFrame": first, "lastFrame": last, "bones": len(names),
        "maxBoneHeadErrorUU": max_position_error, "maxBoneRotationErrorDegrees": max_angle_error,
        "maxSkinnedVertexDisagreementUU": max_point_error,
        "method": "Reimport the animation-only FBX, normalize one proper rest similarity and re-skin the exact source body with each decoded quarter-frame pose.",
    }


def verify_summary(stats):
    accent = stats["accent"]
    muzzle_x, _, muzzle_z = accent["muzzleMedianDisplacementUU"]
    chest_x, _, chest_z = accent["chestDisplacementUU"]
    if max(stats["maxBodyRadiusUU"], stats["staticPedestalRadiusUU"]) > RADIUS:
        raise ValueError(f"Exceeded hard board radius: {stats['maxBodyRadiusUU']}")
    if (max(stats["maxPawDriftUU"].values()) > .008 or stats["maxPinnedBoneHeadDriftUU"] > .007
            or stats["minDeckClearanceUU"] < -.003 or stats["maxRigidHeadDistanceDeltaUU"] > .0001
            or stats["maxEndpointBodyVertexDriftUU"] > .0003 or muzzle_x <= .012 or muzzle_z >= -.70
            or chest_x <= .49 or chest_z >= -.80):
        raise ValueError(f"Pose or contact constraints failed: {stats}")


def main():
    for path, expected in ((SOURCE, SOURCE_SHA), (BASE, BASE_SHA), (CUE, CUE_SHA)):
        if digest(path) != expected:
            raise ValueError(f"Changed frozen input: {path}")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    body, rig = load(SOURCE)
    base, _ = load(BASE)
    scene.render.fps, scene.render.fps_base = FPS, 1
    scene.frame_start, scene.frame_end = 0, LAST
    scene.frame_set(0)
    if len(rig.data.bones) != 18 or any("jaw" in bone.name.lower() for bone in rig.data.bones):
        raise ValueError("Expected the canonical 18-bone Wolf with integrated closed jaw")
    gauge = Gauge(body, base, rig)
    author = Author(rig)
    keys = choose_and_key(scene, author, gauge)
    authored = []
    native_rows = []
    for frame in SAMPLES:
        set_frame(scene, frame)
        pose = world_pose(rig)
        coords = points(body) * TO_UU
        authored.append((pose, coords))
        native_rows.append(gauge.sample(frame, coords, pose))
    native_summary = gauge.summarize(native_rows)
    print("NATIVE", json.dumps(native_summary), flush=True)
    verify_summary(native_summary)
    fbx = ROOT / f"{NAME}.fbx"
    preset = json.loads((MAIN / "blender/_tools/presets/UM_FBX_v1.json").read_bytes())
    stock_scale = rig.scale.copy()
    rig.scale *= 100
    bpy.context.view_layer.update()
    export_clip(rig, [], fbx, preset)
    rig.scale = stock_scale
    bpy.context.view_layer.update()
    rows, exchange = read_fbx(scene, fbx, author, gauge, authored)
    exported_summary = gauge.summarize(rows)
    print("READBACK", json.dumps(exported_summary), json.dumps(exchange), flush=True)
    verify_summary(exported_summary)
    for label, samples in (("native", native_rows), ("exported", rows)):
        x = [sample["chestDisplacementUU"][0] for sample in samples]
        if any(a - b > .001 for a, b in zip(x[:28], x[1:29])) or any(b - a > .001 for a, b in zip(x[28:], x[29:])):
            raise ValueError(f"Unexpected additional shoulder impulse in {label}")
    out = {
        "status": "pass",
        "scope": "Offline timing and pose probe on the canonical H2 Wolf. The full Flow reference remains a retake.",
        "productionEligibility": False,
        "reference": {"revision": "e22a517ed", "variant": "A (blind X)", "sha256": CUE_SHA,
                      "frames": [16, 27], "frameBasis": "source native zero-based at 24 fps",
                      "packetId": "07906600a594624bcd8372cbedb7531270402839eefa5ea42e5e89f6463d527c"},
        "sourceBodySHA256": SOURCE_SHA, "sourceBaseSHA256": BASE_SHA, "animationFbxSHA256": digest(fbx),
        "authoredTriangles": len(body.data.polygons), "boardScale": FIGURE["scale"], "radiusLimitUU": RADIUS,
        "fps": FPS, "sampleFrames": LAST + 1, "intervals": LAST, "durationSeconds": LAST / FPS, "accentFrame": ACCENT,
        "keyedHeadControls": keys, "authoredGeometry": native_summary, "fbxReimport": exchange,
        "readbackGeometry": exported_summary, "authoredQuarterFrames": native_rows, "readbackQuarterFrames": rows,
    }
    (ROOT / "wolf-lunge-r2-verification.json").write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
