"""Isolate import and independent reopen of the Kakodaemon LungeAttack trial."""
import hashlib
import json
import math
import os
from pathlib import Path

import unreal as ue

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT.parent
NAME = "AM_Kakodaemon_LungeAttack_FlowCueTrial"
PREFIX = "/Game/PipelineCandidates/Kakodaemon/"
DEST = PREFIX + "H2Anim/" + NAME
CONTENT = ROOT / "Content"
PACKAGES = {
    "TabletopMetal/Meshes/SK_Kakodaemon_TabletopMetal": "afb41f7c18a2a657f7e30474d0fdaac3b2606d6e676f222b42d66b2f81327e02",
    "Rig/SK_Kakodaemon_Skeleton": "654814ce51b29a44e861b80ea9d5495561d0d92396a20023e85ff6dcf347b69f",
    "H2Anim/AM_Kakodaemon_Idle": "751cf7827b00dd77e5a9f167048fe5e805b1f3ce14c9e36e855756872bacc36e",
}
FBX = SOURCE / (NAME + ".fbx")
FBX_SHA = json.loads((SOURCE / "handoff.json").read_bytes())["files"][FBX.name]["sha256"]
BONES = ("root", "smoke", "spine", "head", "arm_upper_R", "arm_lower_R", "hand_R", "arm_upper_L", "arm_lower_L", "hand_L")
FIXED = ("root", "smoke", "spine", "head", "arm_upper_L", "arm_lower_L", "hand_L")
STRIKE = ("arm_upper_R", "arm_lower_R", "hand_R")
ANIM = ue.AnimationLibrary
POSES = ue.AnimPoseExtensions
ASSETS = ue.EditorAssetLibrary


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def package_path(path):
    return path.removeprefix("/Game/") + ".uasset"


def freeze_check(stage):
    expected = {package_path(PREFIX + key): value for key, value in PACKAGES.items()}
    actual = {path.relative_to(CONTENT).as_posix(): digest(path) for path in CONTENT.rglob("*.uasset")}
    if stage == "after-save" or stage == "readback":
        assert package_path(DEST) in actual, list(actual)
        trial_sha = actual.pop(package_path(DEST))
    else:
        trial_sha = None
    assert actual == expected, (expected, actual)
    return trial_sha


def require(path, asset_type):
    asset = ue.load_asset(path)
    if not isinstance(asset, asset_type):
        raise RuntimeError(f"Expected {asset_type.__name__} at {path}")
    return asset


def import_trial(skeleton):
    assert digest(FBX) == FBX_SHA
    assert not ASSETS.does_asset_exist(DEST)
    kind = ue.FBXImportType.FBXIT_ANIMATION
    options = ue.FbxImportUI()
    for name, value in {
        "automated_import_should_detect_type": False, "import_mesh": False,
        "import_as_skeletal": True, "mesh_type_to_import": kind, "original_import_type": kind,
        "import_materials": False, "import_textures": False, "import_animations": True,
        "create_physics_asset": False, "skeleton": skeleton,
    }.items():
        options.set_editor_property(name, value)
    data = options.get_editor_property("anim_sequence_import_data")
    for name, value in {
        "animation_length": ue.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME,
        "use_default_sample_rate": False, "custom_sample_rate": 24, "import_uniform_scale": 1.0,
    }.items():
        data.set_editor_property(name, value)
    task = ue.AssetImportTask()
    for name, value in {
        "filename": str(FBX), "destination_path": DEST.rsplit("/", 1)[0], "destination_name": NAME,
        "replace_existing": False, "replace_existing_settings": False, "automated": True,
        "save": False, "factory": ue.FbxFactory(), "options": options,
    }.items():
        task.set_editor_property(name, value)
    ue.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    paths = [str(item).split(".")[0] for item in task.get_editor_property("imported_object_paths")]
    if paths != [DEST]:
        raise RuntimeError(f"Import scope mismatch: {paths}")
    clip = require(DEST, ue.AnimSequence)
    clip.set_editor_property("force_root_lock", True)
    clip.set_editor_property("enable_root_motion", False)
    return clip


def axes(value, names):
    return tuple(float(getattr(value, name)) for name in names)


def delta(first, second):
    qa = axes(first.rotation,"xyzw")
    qb = axes(second.rotation,"xyzw")
    inner = abs(sum(a*b for a,b in zip(qa,qb))) / (math.hypot(*qa)*math.hypot(*qb))
    return (
        math.dist(axes(first.translation,"xyz"), axes(second.translation,"xyz")),
        math.degrees(2.0*math.acos(min(1.0, inner))),
        math.dist(axes(first.scale3d,"xyz"), axes(second.scale3d,"xyz")),
    )


def validate(clip, mesh, seed, skeleton):
    assert all(asset.get_editor_property("skeleton") == skeleton for asset in (mesh, seed, clip))
    keys = ANIM.get_num_keys(clip)
    intervals = ANIM.get_num_frames(clip)
    duration = ANIM.get_sequence_length(clip)
    fps = 1.0 / ANIM.get_time_at_frame(clip, 1)
    assert (keys, intervals) == (15, 14) and abs(duration - 14 / 24) < .00001 and abs(fps - 24) < .001
    events = ANIM.get_animation_notify_events(clip)
    assert not events and clip.get_editor_property("force_root_lock") and not clip.get_editor_property("enable_root_motion")
    tracks = tuple(map(str, ANIM.get_animation_track_names(clip)))
    assert {name.lower() for name in tracks} == {name.lower() for name in BONES}, tracks
    options = ue.AnimPoseEvaluationOptions()
    options.set_editor_property("optional_skeletal_mesh", mesh)
    options.set_editor_property("should_retarget", False)
    options.set_editor_property("extract_root_motion", False)
    options.set_editor_property("incorporate_root_motion_into_pose", True)

    def transforms(pose, space=ue.AnimPoseSpaces.WORLD):
        assert set(map(str, POSES.get_bone_names(pose))) == set(BONES), POSES.get_bone_names(pose)
        return {bone: POSES.get_bone_pose(pose, bone, space) for bone in BONES}

    def max_delta(values):
        return list(map(max, zip(*values)))

    seed_pose = POSES.get_anim_pose_at_frame(seed, 0, options)
    clip_start = POSES.get_anim_pose_at_frame(clip, 0, options)
    neutral = transforms(seed_pose)
    origin = transforms(clip_start)
    local_origin = transforms(clip_start, ue.AnimPoseSpaces.LOCAL)
    start_errors = {bone: delta(neutral[bone], origin[bone]) for bone in BONES}
    locked_world = []
    locked_local = []
    hold_deltas = []
    samples = []
    for index in range(intervals * 4 + 1):
        frame = index / 4
        if index % 4 == 0:
            pose = POSES.get_anim_pose_at_frame(clip, int(frame), options)
        else:
            pose = POSES.get_anim_pose_at_time(clip, duration * (index / (intervals * 4)), options)
        world = transforms(pose)
        local = transforms(pose, ue.AnimPoseSpaces.LOCAL)
        locked_world.extend(delta(origin[bone], world[bone]) for bone in FIXED)
        locked_local.extend(delta(local_origin[bone], local[bone]) for bone in BONES if bone not in STRIKE)
        if frame >= 13:
            hold_deltas.extend(delta(origin[bone], world[bone]) for bone in BONES)
        strike = world["hand_R"].translation
        initial = origin["hand_R"].translation
        samples.append({"gameplayFrame": frame,
                        "rightHandWorldDeltaUU": [float(getattr(strike, axis) - getattr(initial, axis)) for axis in "xyz"],
                        "upperArmLocalRotationDegrees": delta(local_origin["arm_upper_R"], local["arm_upper_R"])[1],
                        "lowerArmLocalRotationDegrees": delta(local_origin["arm_lower_R"], local["arm_lower_R"])[1]})

    maxima = [max_delta(group) for group in (start_errors.values(), locked_world, locked_local, hold_deltas)]
    accent = min(samples, key=lambda item: item["rightHandWorldDeltaUU"][2])
    report = {"status": "measured", "clip": clip.get_path_name(), "skeleton": skeleton.get_path_name(),
              "mesh": mesh.get_path_name(), "neutralSeed": seed.get_path_name(), "sourceFbxSHA256": FBX_SHA,
              "rawSamples": keys, "intervals": intervals, "fps": fps, "durationSeconds": duration,
              "rawTrackNames": tracks, "samplesChecked": len(samples), "sampleStepFrames": .25,
              "forceRootLock": True, "rootMotionEnabled": False, "notifyCount": len(events),
              "fixedWorldBones": FIXED, "neutralHoldGameFrameRange": [13, 14],
              "poseDeltaUnits": ["translationUU", "rotationDegrees", "scaleDistance"],
              "maximumNeutralStartDelta": maxima[0], "maximumFixedWorldBoneDelta": maxima[1],
              "maximumUnanimatedLocalBoneDelta": maxima[2], "maximumNeutralHoldDelta": maxima[3],
              "contactPoseFrame": 7, "rightHandAccent": accent, "samples": samples}
    (ROOT / "measurement-last.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")
    assert all(x <= cap for x, cap in zip(maxima[0], (.014, .06, .0002))), maxima
    assert all(x <= cap for group in maxima[1:] for x, cap in zip(group, (.002, .012, .0002))), maxima
    assert accent["gameplayFrame"] == 7, accent
    # Compare joint transforms with the corresponding authored joints. The
    # larger, display-scaled median skin displacement is a different metric.
    witness_path = SOURCE / "wrist-joint-axis-readback.json"
    witness = json.loads(witness_path.read_bytes())
    assert witness["source"]["fbxSHA256"] == FBX_SHA
    authored = witness["authored"]
    assert len(authored) == len(samples)
    wrist_errors = []
    rotation_errors = []
    for observed, expected in zip(samples, authored, strict=True):
        assert observed["gameplayFrame"] == expected["gameplayFrame"]
        wrist_errors.append(math.dist(observed["rightHandWorldDeltaUU"], expected["ueAxisJointDeltaUU"]))
        angles = expected["boneDeltaRelativeToF0InBlenderLocalBasis"]
        rotation_errors.extend((
            abs(observed["upperArmLocalRotationDegrees"] - angles["arm_upper.R"]["angleDegrees"]),
            abs(observed["lowerArmLocalRotationDegrees"] - angles["arm_lower.R"]["angleDegrees"]),
        ))
    report["authoredWristComparison"] = {
        "sourceSHA256": digest(witness_path),
        "sampleCount": len(samples),
        "maximumUEWorldJointErrorUU": max(wrist_errors),
        "maximumArmLocalAngleErrorDegrees": max(rotation_errors),
    }
    assert max(wrist_errors) < .001 and max(rotation_errors) < .001, report["authoredWristComparison"]
    return report


def main():
    descriptor = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.get_project_file_path())).resolve()
    assert descriptor == ROOT / "CreatureMotionPreview.uproject" and ROOT.parent.name == "kakodaemon-lunge-flow-cue"
    phase = os.environ["KAKODAEMON_LUNGE_PHASE"]
    assert phase in {"import","readback"}
    previous_trial_sha = freeze_check(phase)
    mesh = require(PREFIX+"TabletopMetal/Meshes/SK_Kakodaemon_TabletopMetal", ue.SkeletalMesh)
    skeleton = require(PREFIX+"Rig/SK_Kakodaemon_Skeleton", ue.Skeleton)
    seed = require(PREFIX+"H2Anim/AM_Kakodaemon_Idle", ue.AnimSequence)
    assert mesh.get_editor_property("skeleton") == skeleton and seed.get_editor_property("skeleton") == skeleton
    clip = import_trial(skeleton) if phase == "import" else require(DEST, ue.AnimSequence)
    result = validate(clip, mesh, seed, skeleton)
    if phase == "import" and not ASSETS.save_loaded_asset(clip, only_if_is_dirty=False):
        raise RuntimeError("Could not save isolated trial package")
    trial_sha = freeze_check("after-save")
    if phase == "readback":
        old = json.loads((ROOT / "unreal-import.json").read_bytes())
        assert old["packageSHA256"] == trial_sha == previous_trial_sha
    result.update(status="pass", phase=phase, processId=os.getpid(), packageSHA256=trial_sha,
                  frozenSourcePackages=PACKAGES)
    (ROOT / f"unreal-{phase}.json").write_text(json.dumps(result, indent=2)+"\n", encoding="utf-8")
    ue.log(f"KAKODAEMON_LUNGE_UE_{phase.upper()}_PASSED {trial_sha}")


if __name__ == "__main__":
    main()
