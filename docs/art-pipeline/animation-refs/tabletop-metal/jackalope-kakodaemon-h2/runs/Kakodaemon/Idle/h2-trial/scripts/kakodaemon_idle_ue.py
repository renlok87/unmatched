"""Isolate import and independent reopen of the Kakodaemon Idle trial."""
import hashlib
import json
import math
import os
from pathlib import Path

import unreal as ue

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT.parent
NAME = "AM_Kakodaemon_Idle_FlowCueTrial"
PREFIX = "/Game/PipelineCandidates/Kakodaemon/"
DEST = PREFIX + "H2Anim/" + NAME
CONTENT = ROOT / "Content"
PACKAGES = {
    "TabletopMetal/Meshes/SK_Kakodaemon_TabletopMetal": "afb41f7c18a2a657f7e30474d0fdaac3b2606d6e676f222b42d66b2f81327e02",
    "Rig/SK_Kakodaemon_Skeleton": "654814ce51b29a44e861b80ea9d5495561d0d92396a20023e85ff6dcf347b69f",
    "H2Anim/AM_Kakodaemon_Idle": "751cf7827b00dd77e5a9f167048fe5e805b1f3ce14c9e36e855756872bacc36e",
}
FBX = SOURCE / (NAME + ".fbx")
FBX_SHA = json.loads((SOURCE / "authoring.json").read_bytes())["fbxSha256"]
BONES = ("root", "smoke", "spine", "head", "arm_upper_R", "arm_lower_R", "hand_R", "arm_upper_L", "arm_lower_L", "hand_L")
FIXED = ("root", "smoke")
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
    keys, intervals = ANIM.get_num_keys(clip), ANIM.get_num_frames(clip)
    duration = ANIM.get_sequence_length(clip)
    fps = 1.0 / ANIM.get_time_at_frame(clip, 1)
    assert (keys, intervals) == (61, 60) and abs(duration - 2.5) < .00001 and abs(fps - 24) < .001
    events = ANIM.get_animation_notify_events(clip)
    assert not events and clip.get_editor_property("force_root_lock") and not clip.get_editor_property("enable_root_motion")
    tracks = tuple(map(str, ANIM.get_animation_track_names(clip)))
    assert {name.lower() for name in tracks} == {name.lower() for name in BONES}, tracks
    source_proof = SOURCE / "blender-roundtrip.json"
    blender = json.loads(source_proof.read_bytes())
    assert blender["status"] == "pass" and blender["fbxSha256"] == FBX_SHA and blender["sampleCount"] == 241
    options = ue.AnimPoseEvaluationOptions()
    options.set_editor_property("optional_skeletal_mesh", mesh)
    options.set_editor_property("should_retarget", False)
    options.set_editor_property("extract_root_motion", False)
    options.set_editor_property("incorporate_root_motion_into_pose", True)

    def transforms(pose, space=ue.AnimPoseSpaces.WORLD):
        assert set(map(str, POSES.get_bone_names(pose))) == set(BONES), POSES.get_bone_names(pose)
        return {bone: POSES.get_bone_pose(pose, bone, space) for bone in BONES}

    def max_delta(values):
        return list(map(max, zip(*values, strict=True)))

    def assert_limits(actual, caps):
        assert all(value <= cap for value, cap in zip(actual, caps, strict=True)), (actual, caps)

    def position_delta(first, second):
        return [b - a for a, b in zip(axes(first.translation, "xyz"), axes(second.translation, "xyz"), strict=True)]

    seed_pose = POSES.get_anim_pose_at_frame(seed, 0, options)
    clip_start = POSES.get_anim_pose_at_frame(clip, 0, options)
    neutral, origin = transforms(seed_pose), transforms(clip_start)
    local_origin = transforms(clip_start, ue.AnimPoseSpaces.LOCAL)
    start_errors = {bone: delta(neutral[bone], origin[bone]) for bone in BONES}
    locked_world, locked_local, rest_deltas, samples = [], [], [], []
    compare_bones = ("spine", "head", "hand_R", "hand_L")
    for index, source in enumerate(blender["poseSamples"]):
        frame = index / 4
        assert source["frame"] == frame
        if index % 4 == 0:
            pose = POSES.get_anim_pose_at_frame(clip, int(frame), options)
        else:
            pose = POSES.get_anim_pose_at_time(clip, duration * (index / (intervals * 4)), options)
        world = transforms(pose)
        local = transforms(pose, ue.AnimPoseSpaces.LOCAL)
        locked_world.extend(delta(origin[bone], world[bone]) for bone in FIXED)
        locked_local.extend(delta(local_origin[bone], local[bone]) for bone in BONES if bone not in {"spine", "head"})
        if frame <= 4 or frame >= 47:
            rest_deltas.extend(delta(origin[bone], world[bone]) for bone in BONES)
        motion = {bone: position_delta(origin[bone], world[bone]) for bone in compare_bones}
        comparison = {}
        for bone in compare_bones:
            x, y, z = source["worldBoneDisplacementUnscaledUU"][bone]
            comparison[bone] = math.dist(motion[bone], [x, -y, z])
        samples.append({
            "gameplayFrame": frame,
            "worldBoneDisplacementUnscaledUU": motion,
            "sourceBoneDisplacementErrorUU": comparison,
            "localSpineRotationDegrees": delta(local_origin["spine"], local["spine"])[1],
            "localHeadCounterRotationDegrees": delta(local_origin["head"], local["head"])[1],
            "worldHeadRotationDegrees": delta(origin["head"], world["head"])[1],
        })

    endpoint = transforms(POSES.get_anim_pose_at_frame(clip, intervals, options))
    max_seam = max_delta(delta(origin[bone], endpoint[bone]) for bone in BONES)
    maxima = [max_delta(group) for group in (start_errors.values(), locked_world, locked_local, rest_deltas)]
    peak = max(samples, key=lambda item: item["localSpineRotationDegrees"])
    peak_torso_translation = peak["worldBoneDisplacementUnscaledUU"]["spine"][2]
    deviation = {bone: max(row["sourceBoneDisplacementErrorUU"][bone] for row in samples) for bone in compare_bones}
    movement = {bone: max(math.hypot(*row["worldBoneDisplacementUnscaledUU"][bone]) for row in samples)
                for bone in compare_bones}
    hand_vertical = {bone: max(abs(row["worldBoneDisplacementUnscaledUU"][bone][2]) for row in samples)
                     for bone in ("hand_R", "hand_L")}
    world_head_rotation = max(row["worldHeadRotationDegrees"] for row in samples)
    heights = [row["worldBoneDisplacementUnscaledUU"]["spine"][2] for row in samples]
    report = {
        "status": "measured", "productionEligibility": False,
        "clip": clip.get_path_name(), "skeleton": skeleton.get_path_name(), "mesh": mesh.get_path_name(),
        "neutralSeed": seed.get_path_name(), "sourceFbxSHA256": FBX_SHA,
        "blenderBoneProofSHA256": digest(source_proof),
        "rawSamples": keys, "intervals": intervals, "fps": fps, "durationSeconds": duration,
        "rawTrackNames": tracks, "samplesChecked": len(samples), "sampleStepFrames": .25,
        "forceRootLock": True, "rootMotionEnabled": False, "notifyCount": len(events),
        "fixedWorldBones": FIXED, "neutralHoldGameFrameRange": [47, 60], "intendedLoop": True,
        "poseDeltaUnits": ["translationUU", "rotationDegrees", "scaleDistance"],
        "maximumNeutralStartDelta": maxima[0], "maximumFixedWorldBoneDelta": maxima[1],
        "maximumUnanimatedLocalBoneDelta": maxima[2], "maximumNeutralHoldDelta": maxima[3],
        "maxLoopSeamDelta": max_seam, "accent": peak,
        "maximumWorldHeadRotationDegrees": world_head_rotation,
        "boneDisplacementComparison": {
            "units": "unscaled world bone UU; Blender y reflected to UE",
            "maximumSourceErrorUU": deviation, "maximumMovementUU": movement,
            "maximumHandVerticalMovementUU": hand_vertical,
        },
        "samples": samples,
    }
    (ROOT / "measurement-last.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")
    assert_limits(maxima[0], (.0002, .0003, .00001))
    for group in (*maxima[1:], max_seam):
        assert_limits(group, (2e-5, 2e-5, 2e-6))
    assert peak["gameplayFrame"] == 24 and abs(peak_torso_translation - .30 / blender["displayScale"]) < .0003, peak
    assert abs(peak["localSpineRotationDegrees"] - 1) < .002 and abs(peak["localHeadCounterRotationDegrees"] - 1) < .002
    assert len(samples) == 241 and world_head_rotation < .002
    assert max(deviation.values()) < .0005, deviation
    assert all(next_ >= value - .00003 for value, next_ in zip(heights[:96], heights[1:97]))
    assert all(next_ <= value + .00003 for value, next_ in zip(heights[96:], heights[97:]))
    return report

def main():
    descriptor = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.get_project_file_path())).resolve()
    assert descriptor == ROOT / "CreatureMotionPreview.uproject" and ROOT.parent.name == "kakodaemon-idle-flow-cue"
    phase = os.environ["KAKODAEMON_IDLE_PHASE"]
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
    ue.log(f"KAKODAEMON_IDLE_UE_{phase.upper()}_PASSED {trial_sha}")


if __name__ == "__main__":
    main()
