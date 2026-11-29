"""Import or reopen the Jackalope Lunge timing probe on the exact isolated H2 packages."""
import hashlib
import json
import math
import os
from pathlib import Path

import unreal as ue

ROOT = (Path(os.environ["JACKALOPE_LUNGE_RUN_DIR"]).resolve(strict=True) / "ue-project").resolve(strict=True)
if ROOT.parent.is_relative_to(Path(__file__).resolve().parent.parent):
    raise ValueError("Replay output must be a separate scratch directory")
NAME = "AM_TheJackalope_LungeAttack_FlowCueTrial"
FOLDER = "/Game/PipelineCandidates/TheJackalope/H2Anim"
CLIP = FOLDER + "/" + NAME
BODY = "/Game/PipelineCandidates/TheJackalope/TabletopMetal/Meshes/SK_TheJackalope_TabletopMetal"
SKELETON = "/Game/PipelineCandidates/TheJackalope/Rig/SK_TheJackalope_Skeleton"
IDLE = FOLDER + "/AM_TheJackalope_Idle"
BLENDER = json.loads((ROOT.parent / "blender-roundtrip.json").read_bytes())
CANONICAL = json.loads((ROOT / "source-preview.json").read_bytes())
LIB = ue.EditorAssetLibrary
ANIM = ue.AnimationLibrary
POSES = ue.AnimPoseExtensions
FIXED = ("root", "pelvis", "tail", "fore_paw_L", "fore_paw_R", "hind_paw_L", "hind_paw_R")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def asset(path, expected_type):
    obj = ue.load_asset(path)
    if not isinstance(obj, expected_type):
        raise RuntimeError(f"Expected {expected_type.__name__}: {path}")
    return obj


def options_set(target, pairs):
    for key, val in pairs.items():
        target.set_editor_property(key, val)


def package(name):
    return ROOT / "Content" / (name.removeprefix("/Game/") + ".uasset")


def frozen_check():
    expected = {package(name): item["sha256"] for name, item in CANONICAL["packages"].items()}
    actual = set((ROOT / "Content").rglob("*.uasset"))
    if actual - set(expected) - {package(CLIP)} or any(sha(path) != digest for path, digest in expected.items()):
        raise RuntimeError("Frozen package inventory or hash changed")
    return len(expected)


def import_clip(skeleton, preserve_local=False):
    file = ROOT.parent / (NAME + ".fbx")
    if sha(file) != BLENDER["animationFbxSHA256"] or LIB.does_asset_exist(CLIP):
        raise RuntimeError("Expected verified FBX and a clean temporary destination")
    kind = ue.FBXImportType.FBXIT_ANIMATION
    config = ue.FbxImportUI()
    options_set(config, {
        "automated_import_should_detect_type": False, "import_mesh": False, "import_as_skeletal": True,
        "mesh_type_to_import": kind, "original_import_type": kind, "import_animations": True,
        "import_materials": False, "import_textures": False, "create_physics_asset": False, "skeleton": skeleton,
    })
    options_set(config.get_editor_property("anim_sequence_import_data"), {
        "animation_length": ue.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME,
        "use_default_sample_rate": False, "custom_sample_rate": 24, "import_uniform_scale": 1.0, "preserve_local_transform": preserve_local,
    })
    task = ue.AssetImportTask()
    options_set(task, {
        "filename": str(file), "destination_path": FOLDER, "destination_name": CLIP.rsplit("/", 1)[1], "replace_existing": False,
        "replace_existing_settings": False, "automated": True, "save": False, "factory": ue.FbxFactory(), "options": config,
    })
    ue.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    names = [str(path).split(".")[0] for path in task.get_editor_property("imported_object_paths")]
    if names != [CLIP]:
        raise RuntimeError(f"Wrong scope of Animation-only import: {names}")
    result = asset(CLIP, ue.AnimSequence)
    options_set(result, {"force_root_lock": True, "enable_root_motion": False, "loop": False})
    return result


def delta(left, right):
    def vector(obj, axes):
        return tuple(float(getattr(obj, axis)) for axis in axes)
    translation = math.dist(vector(left.translation, "xyz"), vector(right.translation, "xyz"))
    scale = math.dist(vector(left.scale3d, "xyz"), vector(right.scale3d, "xyz"))
    a, b = vector(left.rotation, "xyzw"), vector(right.rotation, "xyzw")
    dot = abs(sum(x * y for x, y in zip(a, b))) / (math.hypot(*a) * math.hypot(*b))
    return translation, math.degrees(2 * math.acos(min(1, dot))), scale


def rebase_tracks(clip, seed, body):
    """Carry measured world-space motion from the FBX rest onto the exact UE bind."""
    parents = CANONICAL["boneParents"]
    names = list(parents)
    config = ue.AnimPoseEvaluationOptions()
    options_set(config, {"optional_skeletal_mesh": body, "should_retarget": False,
                         "extract_root_motion": False, "incorporate_root_motion_into_pose": True,
                         "evaluation_type": ue.AnimDataEvalType.RAW})
    world = ue.AnimPoseSpaces.WORLD

    def frames(asset, index):
        pose = POSES.get_anim_pose_at_frame(asset, index, config)
        if not POSES.is_valid(pose):
            raise RuntimeError(f"Invalid raw imported pose at frame {index}")
        return {name: POSES.get_bone_pose(pose, name, world) for name in names}

    reference = frames(seed, 0)
    imported_neutral = frames(clip, 0)
    before = {name: delta(reference[name], imported_neutral[name]) for name in names}
    if max(row[0] for row in before.values()) > .10 or max(row[1] for row in before.values()) > .50:
        raise RuntimeError(f"Unexpected large mismatch with the exact neutral target: {before}")
    keys = {name: [] for name in names}
    for frame in range(15):
        sample = frames(clip, frame)
        poses = {}
        for name in names:
            anchor = reference[name]
            if frame in (0, 14) or name in FIXED:
                poses[name] = anchor
            else:
                neutral = imported_neutral[name]
                decoded = sample[name]
                target = ue.Transform()
                target.translation = anchor.translation + (decoded.translation - neutral.translation)
                target.rotation = decoded.rotation.multiply(neutral.rotation.inversed()).multiply(anchor.rotation)
                target.scale3d = anchor.scale3d
                poses[name] = target
        for name, parent in parents.items():
            keys[name].append(poses[name].make_relative(poses[parent]) if parent else poses[name])
    controller = clip.get_editor_property("controller")
    controller.open_bracket("Rebase exact Jackalope neutral", False)
    try:
        for name, values in keys.items():
            if not controller.set_bone_track_keys(name, [v.translation for v in values],
                                                   [v.rotation for v in values], [v.scale3d for v in values], False):
                raise RuntimeError(f"Could not write rebased motion for {name}")
    finally:
        controller.close_bracket(False)
    return {
        "sourceRelativeToOwnFrame0": True,
        "exactNeutralTarget": IDLE,
        "maxUnrebasedNeutralDelta": [max(delta_[axis] for delta_ in before.values()) for axis in range(3)],
        "method": "Transport the source world rotation and translation deltas, preserve scale, pin fixed bones, and convert each world pose to animation tracks against its parent.",
    }


def scan(clip, seed, body, skeleton):
    if any(obj.get_editor_property("skeleton") != skeleton for obj in (clip, seed, body)):
        raise RuntimeError("The sequence is not bound to the exact corrected Jackalope skeleton")
    keys, intervals = ANIM.get_num_keys(clip), ANIM.get_num_frames(clip)
    rate = 1.0 / ANIM.get_time_at_frame(clip, 1)
    seconds = ANIM.get_sequence_length(clip)
    if keys != 15 or intervals != 14 or abs(rate - 24) > .001 or abs(seconds - 14/24) > .0001:
        raise RuntimeError(f"Unexpected sampling: {keys=}, {intervals=}, {rate=}, {seconds=}")
    if not clip.get_editor_property("force_root_lock") or clip.get_editor_property("enable_root_motion") or ANIM.get_animation_notify_events(clip):
        raise RuntimeError("Unexpected root flags or animation notifies")
    config = ue.AnimPoseEvaluationOptions()
    options_set(config, {"optional_skeletal_mesh": body, "should_retarget": False,
                         "extract_root_motion": False, "incorporate_root_motion_into_pose": True})
    neutral = POSES.get_anim_pose_at_frame(seed, 0, config)
    names = tuple(map(str, POSES.get_bone_names(neutral)))
    if set(names) != CANONICAL["boneParents"].keys() or len(names) != 18:
        raise RuntimeError("Unexpected neutral skeleton bone set")
    world = ue.AnimPoseSpaces.WORLD
    original = {name: POSES.get_bone_pose(neutral, name, world) for name in names}
    frozen = [0.0] * 3
    stable = [0.0] * 3
    seam = [0.0] * 3
    chest = []
    pose0 = {}
    apex = {}
    for sample in range(intervals * 4 + 1):
        whole, quarter = divmod(sample, 4)
        frame = whole + quarter / 4
        pose = (POSES.get_anim_pose_at_frame(clip, whole, config) if quarter == 0
                else POSES.get_anim_pose_at_time(clip, frame / 24, config))
        if not POSES.is_valid(pose) or set(map(str, POSES.get_bone_names(pose))) != set(names):
            raise RuntimeError(f"Invalid pose at frame {frame}")
        bones = {name: POSES.get_bone_pose(pose, name, world) for name in names}
        if frame == 0:
            pose0 = bones
        for name in names:
            change = delta(original[name], bones[name])
            if name in FIXED:
                frozen = list(map(max, frozen, change))
            if frame in (0, 14):
                stable = list(map(max, stable, change))
            if frame == 14:
                seam = list(map(max, seam, delta(pose0[name], bones[name])))
        lift = float(original["chest"].translation.z - bones["chest"].translation.z)
        chest.append(lift)
        if frame == 7:
            apex = {"frame": frame, "unscaledChestDropUU": lift, "unscaledChestForwardUU": float(bones["chest"].translation.x - original["chest"].translation.x),
                    "headRotationDegrees": delta(original["head"], bones["head"])[1]}
    threshold = (.005, .045, .0002)
    if any(value > cap for measurements in (frozen, stable, seam) for value, cap in zip(measurements, threshold)):
        raise RuntimeError(f"Unexpected drift: {frozen=}, {stable=}, {seam=}")
    apex_frame = max(range(len(chest)), key=chest.__getitem__) / 4
    if apex_frame != 7 or abs(apex["unscaledChestDropUU"] * 1.6 - .39) > .008 or abs(apex["unscaledChestForwardUU"] * 1.6 - .22) > .008 or not 1.53 < apex["headRotationDegrees"] < 1.57:
        raise RuntimeError(f"Unexpected lunge cue: {apex_frame=}, {apex=}")
    return {
        "status": "pass", "productionEligibility": False, "clip": clip.get_path_name(), "skeleton": skeleton.get_path_name(),
        "fps": rate, "keys": keys, "intervals": intervals, "durationSeconds": seconds,
        "poseSamples": len(chest), "loop": bool(clip.get_editor_property("loop")), "rootLock": True, "rootMotion": False, "notifies": 0,
        "deltaUnits": ["translation UU", "rotation degrees", "scale distance"],
        "fixedBones": list(FIXED), "maxFixedDelta": frozen, "maxEndpointRestDelta": stable, "maxEndpointPairDelta": seam,
        "accent": apex, "sourceFbxSHA256": BLENDER["animationFbxSHA256"],
    }


def write_readback(clip):
    output = ROOT / "jackalope-lunge-ue-readback.fbx"
    if output.exists():
        raise RuntimeError("Readback FBX already exists")
    options = ue.FbxExportOption()
    options.set_editor_property("export_preview_mesh", True)
    task = ue.AssetExportTask()
    options_set(task, {
        "object": clip, "exporter": ue.AnimSequenceExporterFBX(), "filename": str(output), "options": options,
        "automated": True, "prompt": False, "replace_identical": False,
    })
    if not ue.Exporter.run_asset_export_task(task) or not output.is_file():
        raise RuntimeError("Failed to save UE FBX readback with corrected preview mesh")
    return sha(output)


def main():
    path = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.get_project_file_path())).resolve()
    if path != ROOT / "CreatureAdmissionPreflight.uproject" or ROOT.parent.name != "jackalope-lunge-flow-cue":
        raise RuntimeError(f"Unexpected Unreal project {path}")
    frozen_check()
    body, seed, skeleton = asset(BODY, ue.SkeletalMesh), asset(IDLE, ue.AnimSequence), asset(SKELETON, ue.Skeleton)
    reload = os.environ.get("JACKALOPE_LUNGE_PHASE") == "readback"
    clip = asset(CLIP, ue.AnimSequence) if reload else import_clip(skeleton)
    basis = json.loads((ROOT / "ue-import.json").read_bytes())["basisCorrection"] if reload else rebase_tracks(clip, seed, body)
    row = scan(clip, seed, body, skeleton)
    row["basisCorrection"] = basis
    if reload:
        row["previewMeshFbxSHA256"] = write_readback(clip)
    elif not LIB.save_loaded_asset(clip, only_if_is_dirty=False):
        raise RuntimeError("UE AnimationSequence did not save")
    label = "readback" if reload else "import"
    row["frozenPackageCount"] = frozen_check()
    row["packageSHA256"] = sha(package(CLIP))
    (ROOT / f"ue-{label}.json").write_text(json.dumps(row, indent=2) + "\n", encoding="utf-8")
    ue.log(f"JACKALOPE_LUNGE_{label.upper()}_PASS")


if __name__ == "__main__":
    main()
