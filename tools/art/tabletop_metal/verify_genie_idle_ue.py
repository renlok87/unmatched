"""Read back the saved Genie Idle without writing UE assets. Run on a private copy."""

import hashlib
import json
import math
from pathlib import Path

import unreal as ue


PROJECT_FILENAME = "GenieMotionPreview.uproject"
BODY_PATH = "/Game/RigImportProbe/TheGenie/TheGenie_body"
BASE_PATH = "/Game/RigImportProbe/TheGenie/TheGenie_base"
SKELETON_PATH = BODY_PATH + "_Skeleton"
CLIP_PATH = "/Game/GenieMotionPreview/AM_TheGenie_Idle"
FPS = 24
INTERVALS = 60
DURATION = INTERVALS / FPS
PARENTS = {
    "root": None, "smoke": "root", "spine": "smoke", "head": "spine",
    "arm_upper_L": "spine", "arm_lower_L": "arm_upper_L", "hand_L": "arm_lower_L",
    "arm_upper_R": "spine", "arm_lower_R": "arm_upper_R", "hand_R": "arm_lower_R",
}
REST_TOLERANCE = {"translationUU": 0.001, "rotationDeg": 0.05, "scaleDistance": 0.0001}
MEASURABLE_MOTION = {"translationUU": 0.01, "rotationDeg": 0.1}


def load_asset(path, asset_type):
    asset = ue.load_asset(path)
    if not isinstance(asset, asset_type):
        raise RuntimeError(f"Expected {asset_type.__name__} at {path}")
    return asset


def xyz(vector):
    return tuple(getattr(vector, name) for name in "xyz")


def delta(expected, actual):
    expected_rotation = tuple(getattr(expected.rotation, name) for name in "xyzw")
    actual_rotation = tuple(getattr(actual.rotation, name) for name in "xyzw")
    dot = sum(a * b for a, b in zip(expected_rotation, actual_rotation))
    lengths = math.hypot(*expected_rotation) * math.hypot(*actual_rotation)
    cosine = abs(dot / lengths)
    result = {
        "translationUU": math.dist(xyz(expected.translation), xyz(actual.translation)),
        "rotationDeg": math.degrees(2 * math.acos(min(1.0, cosine))),
        "scaleDistance": math.dist(xyz(expected.scale3d), xyz(actual.scale3d)),
    }
    if not all(math.isfinite(v) for v in result.values()):
        raise RuntimeError("Non-finite evaluated transform delta")
    return result


def exceeds(delta_values, limits):
    return any(delta_values[key] > limit for key, limit in limits.items())


def package_sha(project, object_path):
    relative = object_path.removeprefix("/Game/")
    asset = project / "Content" / (relative + ".uasset")
    return hashlib.sha256(asset.read_bytes()).hexdigest()


def hierarchy(mesh):
    component = ue.SkeletalMeshComponent()
    component.set_skeletal_mesh_asset(mesh)
    result = {}
    for i in range(component.get_num_bones()):
        name = component.get_bone_name(i)
        parent = str(component.get_parent_bone(name))
        result[str(name)] = None if parent.lower() in ("", "none") else parent
    return result


def run():
    descriptor = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.get_project_file_path())).resolve()
    if descriptor.name != PROJECT_FILENAME:
        raise RuntimeError(f"Run against a separate {PROJECT_FILENAME} project copy, received {descriptor}")
    project = descriptor.parent
    report_path = project / "genie-idle-verification.json"
    if report_path.exists():
        raise RuntimeError(f"Verification receipt already exists: {report_path}")

    body = load_asset(BODY_PATH, ue.SkeletalMesh)
    load_asset(BASE_PATH, ue.StaticMesh)
    skeleton = load_asset(SKELETON_PATH, ue.Skeleton)
    clip = load_asset(CLIP_PATH, ue.AnimSequence)
    if body.get_editor_property("skeleton") != skeleton or clip.get_editor_property("skeleton") != skeleton:
        raise RuntimeError("Mesh and AnimSequence must use the specific imported Genie Skeleton")
    bones = hierarchy(body)
    if bones != PARENTS or next(iter(bones), None) != "root":
        raise RuntimeError(f"Unexpected Genie mesh hierarchy: {bones}")

    library = ue.AnimationLibrary
    seconds = library.get_sequence_length(clip)
    frames = library.get_num_frames(clip)
    keys = library.get_num_keys(clip)
    time_at_one = library.get_time_at_frame(clip, 1) - library.get_time_at_frame(clip, 0)
    sampled_fps = 1.0 / time_at_one if time_at_one > 0.0 else 0.0
    if frames != INTERVALS or keys != INTERVALS + 1 or abs(seconds - DURATION) > 1e-6 or abs(sampled_fps - FPS) > 1e-4:
        raise RuntimeError(f"Unexpected timing: {seconds}s, {frames} intervals, {keys} keys, {sampled_fps} fps")
    if abs(library.get_time_at_frame(clip, INTERVALS) - DURATION) > 1e-6:
        raise RuntimeError("Sequence end time differs from the final key time")

    force_root_lock = bool(clip.get_editor_property("force_root_lock"))
    enable_root_motion = bool(clip.get_editor_property("enable_root_motion"))
    animation_tracks = [str(name) for name in library.get_animation_track_names(clip)]
    errors = []
    if not force_root_lock or enable_root_motion:
        errors.append("Expected force root lock enabled and root motion disabled")
    if set(animation_tracks) - bones.keys():
        errors.append(f"Unexpected animation tracks: {sorted(set(animation_tracks) - bones.keys())}")

    pose_tools = ue.AnimPoseExtensions
    space = ue.AnimPoseSpaces.LOCAL
    reference_pose = pose_tools.get_reference_pose(skeleton)
    if set(map(str, pose_tools.get_bone_names(reference_pose))) != bones.keys():
        raise RuntimeError("Reference pose does not have exactly the ten Genie bones")
    reference = {name: pose_tools.get_ref_bone_pose(reference_pose, name, space) for name in bones}
    options = ue.AnimPoseEvaluationOptions()
    options.set_editor_property("optional_skeletal_mesh", body)
    options.set_editor_property("should_retarget", False)
    options.set_editor_property("extract_root_motion", False)
    # UE 5.9 uses this option to bypass ForceRootLock when extracting the raw pose.
    options.set_editor_property("incorporate_root_motion_into_pose", True)

    endpoint_deltas = {}
    root_peak = {field: 0.0 for field in REST_TOLERANCE}
    moving_bones = {}
    checkpoints = {}
    for frame in range(keys):
        pose = pose_tools.get_anim_pose_at_frame(clip, frame, options)
        if set(map(str, pose_tools.get_bone_names(pose))) != bones.keys():
            raise RuntimeError(f"Incomplete evaluated mesh pose at frame {frame}")
        offsets = {name: delta(reference[name], pose_tools.get_bone_pose(pose, name, space)) for name in bones}
        for field in root_peak:
            root_peak[field] = max(root_peak[field], offsets["root"][field])
        if frame in (0, INTERVALS):
            endpoint_deltas[str(frame)] = offsets
            bad = [name for name, value in offsets.items() if exceeds(value, REST_TOLERANCE)]
            if bad:
                errors.append(f"Frame {frame} differs from the mesh reference pose: {', '.join(bad)}")
        else:
            for name, value in offsets.items():
                if name == "root" or not exceeds(value, MEASURABLE_MOTION):
                    continue
                previous = moving_bones.get(name, {"translationUU": 0.0, "rotationDeg": 0.0})
                moving_bones[name] = {
                    **{field: max(previous[field], value[field]) for field in MEASURABLE_MOTION},
                    "firstMovingFrame": previous.get("firstMovingFrame", frame),
                    "lastMovingFrame": frame,
                }
        if frame in (0, 12, 24, 30, 44, 60):
            checkpoints[str(frame)] = offsets
    if exceeds(root_peak, REST_TOLERANCE):
        errors.append("Root drifted relative to rest despite the playback root lock setting")
    if not moving_bones:
        errors.append("No measurable non-root motion between the rest endpoints (neutral seed or static bake)")

    report = {
        "status": "failed" if errors else "pass",
        "errors": errors,
        "engine": str(ue.SystemLibrary.get_engine_version()),
        "projectDir": str(project),
        "clip": clip.get_path_name(),
        "body": body.get_path_name(),
        "skeleton": skeleton.get_path_name(),
        "packagesSha256": {role: package_sha(project, path) for role, path in
                           (("clip", CLIP_PATH), ("body", BODY_PATH), ("skeleton", SKELETON_PATH), ("base", BASE_PATH))},
        "durationSeconds": seconds,
        "fps": round(sampled_fps, 5),
        "frameIntervals": frames,
        "sampleCount": keys,
        "boneParents": bones,
        "tracks": animation_tracks,
        "forceRootLock": force_root_lock,
        "enableRootMotion": enable_root_motion,
        "evaluation": {"type": "raw", "retarget": False, "extractRootMotion": False, "ignoreRootLock": True},
        "restTolerance": REST_TOLERANCE,
        "measurableMotionThreshold": MEASURABLE_MOTION,
        "endpointDeltas": endpoint_deltas,
        "rootMaximumDelta": root_peak,
        "movingBones": moving_bones,
        "checkpointDeltas": checkpoints,
    }
    with report_path.open("x", encoding="utf-8") as output:
        output.write(json.dumps(report, indent=2) + "\n")
    if errors:
        raise RuntimeError("GENIE_IDLE_VERIFICATION_FAIL: " + "; ".join(errors))
    ue.log("GENIE_IDLE_VERIFICATION_PASS")


if __name__ == "__main__":
    run()