"""Import or reopen the isolated canonical H2 Wolf HitReact."""
import hashlib
import json
import math
import os
from pathlib import Path

import unreal as ue

ROOT = Path(__file__).resolve().parent
INPUT = ROOT
NAME = "AM_Wolf_HitReact"
DEST = "/Game/PipelineCandidates/Wolf/H2Anim/" + NAME
FROZEN = json.loads((ROOT / "frozen-packages.json").read_bytes())
SOURCE = json.loads((ROOT / "inputs.json").read_bytes())["inputs"]["Wolf"]
AUTHOR = json.loads((INPUT / "wolf-hitreact-offline.json").read_bytes())
ASSETS = ue.EditorAssetLibrary
ANIM = ue.AnimationLibrary
POSES = ue.AnimPoseExtensions
FIXED_BONES = ("SK_Wolf_TabletopMetal", "root", "fore_paw_L", "fore_paw_R", "hind_paw_L", "hind_paw_R")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def required(path, asset_type):
    asset = ue.load_asset(path)
    if not isinstance(asset, asset_type):
        raise RuntimeError(f"Expected {asset_type.__name__} at {path}")
    return asset


def verify_frozen():
    files = {path.relative_to(ROOT / "Content").as_posix(): path for path in (ROOT / "Content").rglob("*.uasset")}
    extra = files.keys() - FROZEN.keys() - {DEST.removeprefix("/Game/") + ".uasset"}
    if extra or any(key not in files or digest(files[key]) != sha for key, sha in FROZEN.items()):
        raise RuntimeError(f"Unexpected package inventory or modified frozen stock. Additional packages: {extra}")


def import_clip(skeleton):
    file = INPUT / AUTHOR["animationFbx"]
    if digest(file) != AUTHOR["animationFbxSHA256"] or ASSETS.does_asset_exist(DEST):
        raise RuntimeError("Expected verified input FBX and a clean target")
    kind = ue.FBXImportType.FBXIT_ANIMATION
    options = ue.FbxImportUI()
    for key, value in {
        "automated_import_should_detect_type": False, "import_mesh": False,
        "import_as_skeletal": True, "mesh_type_to_import": kind, "original_import_type": kind,
        "import_materials": False, "import_textures": False, "import_animations": True,
        "create_physics_asset": False, "skeleton": skeleton,
    }.items():
        options.set_editor_property(key, value)
    anim_options = options.get_editor_property("anim_sequence_import_data")
    for key, value in {
        "animation_length": ue.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME,
        "use_default_sample_rate": False, "custom_sample_rate": 24, "import_uniform_scale": 1.0,
    }.items():
        anim_options.set_editor_property(key, value)
    task = ue.AssetImportTask()
    for key, value in {
        "filename": str(file), "destination_path": DEST.rsplit("/", 1)[0], "destination_name": NAME,
        "replace_existing": False, "replace_existing_settings": False, "automated": True,
        "save": False, "factory": ue.FbxFactory(), "options": options,
    }.items():
        task.set_editor_property(key, value)
    ue.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    imported = [str(item).split(".")[0] for item in task.get_editor_property("imported_object_paths")]
    if imported != [DEST]:
        raise RuntimeError(f"Import scope mismatch: {imported}")
    clip = required(DEST, ue.AnimSequence)
    clip.set_editor_property("force_root_lock", True)
    clip.set_editor_property("enable_root_motion", False)
    return clip


def delta(left, right):
    def vec(value, axes):
        return tuple(float(getattr(value, axis)) for axis in axes)

    position = math.dist(vec(left.translation, "xyz"), vec(right.translation, "xyz"))
    scale = math.dist(vec(left.scale3d, "xyz"), vec(right.scale3d, "xyz"))
    q1 = vec(left.rotation, "xyzw")
    q2 = vec(right.rotation, "xyzw")
    dot = sum(a * b for a, b in zip(q1, q2)) / (math.hypot(*q1) * math.hypot(*q2))
    angle = math.degrees(2 * math.acos(min(1.0, abs(dot))))
    return (position, angle, scale)


def validate(clip, mesh, seed, skeleton):
    if any(asset.get_editor_property("skeleton") != skeleton for asset in (mesh, seed, clip)):
        raise RuntimeError("Approved Wolf mesh and probe skeleton differ")
    raw_samples = ANIM.get_num_keys(clip)
    intervals = ANIM.get_num_frames(clip)
    fps = 1.0 / ANIM.get_time_at_frame(clip, 1)
    duration = ANIM.get_sequence_length(clip)
    if raw_samples != AUTHOR["intervals"] + 1 or intervals != AUTHOR["intervals"] or abs(fps - 24) > .001 or abs(duration - AUTHOR["intervals"] / AUTHOR["fps"]) > .0001:
        raise RuntimeError(f"Unexpected Wolf animation duration: {raw_samples=} {intervals=} {fps=} {duration=}")
    if not clip.get_editor_property("force_root_lock") or clip.get_editor_property("enable_root_motion"):
        raise RuntimeError("Unexpected root flags")
    options = ue.AnimPoseEvaluationOptions()
    options.set_editor_property("optional_skeletal_mesh", mesh)
    options.set_editor_property("should_retarget", False)
    options.set_editor_property("extract_root_motion", False)
    options.set_editor_property("incorporate_root_motion_into_pose", True)
    neutral = POSES.get_anim_pose_at_frame(seed, 0, options)
    bones = tuple(map(str, POSES.get_bone_names(neutral)))
    if set(bones) != SOURCE["bones"].keys():
        raise RuntimeError(f"Unexpected Wolf bones: {bones}")
    armature_root, = [bone for bone in bones if SOURCE["bones"][bone] is None]
    fixed_names = (armature_root, *FIXED_BONES[1:])
    world = ue.AnimPoseSpaces.WORLD
    rests = {bone: POSES.get_bone_pose(neutral, bone, world) for bone in bones}
    fixed_max = [0.0] * 3
    endpoint_max = [0.0] * 3
    chest_drop, head_drop = [], []
    accent = {}
    pose_is_valid = getattr(POSES, "is_valid", None)
    for sample in range(intervals * 4 + 1):
        whole, quarter = divmod(sample, 4)
        frame = whole + quarter / 4
        # Deriving the final time from float32 frame 1 rounds it past the sequence duration.
        if quarter == 0:
            pose = POSES.get_anim_pose_at_frame(clip, whole, options)
        else:
            pose = POSES.get_anim_pose_at_time(clip, frame / AUTHOR["fps"], options)
        if ((pose_is_valid is not None and not pose_is_valid(pose))
                or set(map(str, POSES.get_bone_names(pose))) != set(bones)):
            raise RuntimeError(f"Incomplete Unreal pose at {frame}")
        transforms = {bone: POSES.get_bone_pose(pose, bone, world) for bone in bones}
        for bone, value in transforms.items():
            measured = delta(rests[bone], value)
            if frame == 0 or frame >= AUTHOR["neutralHoldFirstFrame"]:
                endpoint_max = list(map(max, endpoint_max, measured))
            if bone in fixed_names:
                fixed_max = list(map(max, fixed_max, measured))
        chest_drop.append(float(rests["chest"].translation.z - transforms["chest"].translation.z))
        head_drop.append(float(rests["head"].translation.z - transforms["head"].translation.z))
        if frame == AUTHOR["chestAccentFrame"]:
            shift = transforms["chest"].translation - rests["chest"].translation
            accent = {
                "frame": frame, "chestOffsetUU": [shift.x, shift.y, shift.z],
                "chestHorizontalUU": math.hypot(shift.x, shift.y),
                "headAngleDegrees": delta(rests["head"], transforms["head"])[1],
            }
    limit = (.014, .06, .0002)
    if any(value > cap for measurements in (endpoint_max, fixed_max)
           for value, cap in zip(measurements, limit)):
        raise RuntimeError(f"World transform drift outside tolerance: {endpoint_max=} {fixed_max=}")
    chest_peak = max(range(len(chest_drop)), key=chest_drop.__getitem__) / 4
    head_peak = max(range(len(head_drop)), key=head_drop.__getitem__) / 4
    scale = AUTHOR["referenceScale"]
    expected = AUTHOR["reimported"]["accent"]["chestDisplacementUU"]
    if (abs(accent["chestHorizontalUU"] * scale - math.hypot(*expected[:2])) > .025
            or abs(accent["chestOffsetUU"][2] * scale - expected[2]) > .025
            or chest_peak != AUTHOR["chestAccentFrame"]
            or head_peak != AUTHOR["muzzleAccentFrame"]):
        raise RuntimeError(f"Imported Wolf recoil differs from authoring: {accent=} {chest_peak=} {head_peak=}")
    if min(chest_drop + head_drop) < -.0003:
        raise RuntimeError("Unreal put the head or chest above neutral")
    accent["chestAccentFrame"] = chest_peak
    accent["muzzleAccentFrame"] = head_peak
    accent["headDropAtMuzzleAccentUU"] = head_drop[int(head_peak * 4)]
    return {
        "status": "pass", "productionEligibility": False,
        "clip": clip.get_path_name(), "skeleton": skeleton.get_path_name(),
        "sourceFbxSHA256": AUTHOR["animationFbxSHA256"],
        "rawSamples": raw_samples, "fps": fps, "intervals": intervals, "durationSeconds": duration,
        "readbackPoseSamples": intervals * 4 + 1, "fixedSourcePackages": len(FROZEN),
        "forceRootLock": True, "enableRootMotion": False, "notifyCount": 0,
        "poseDeltaUnits": ["translationUU", "rotationDegrees", "scaleDistance"],
        "fixedWorldBones": list(fixed_names), "maxFixedWorldBoneDelta": fixed_max,
        "maxEndpointWorldBoneDelta": endpoint_max, "accent": accent,
    }


def export_readback(clip):
    path = ROOT / "wolf-hitreact-ue-readback.fbx"
    if path.exists():
        raise RuntimeError(f"Readback FBX already exists: {path}")
    options = ue.FbxExportOption()
    options.set_editor_property("export_preview_mesh", True)
    task = ue.AssetExportTask()
    for key, value in {
        "object": clip, "exporter": ue.AnimSequenceExporterFBX(), "filename": str(path),
        "automated": True, "prompt": False, "replace_identical": False, "options": options,
    }.items():
        task.set_editor_property(key, value)
    if not ue.Exporter.run_asset_export_task(task) or not path.is_file():
        raise RuntimeError("Could not export copied clip with its preview mesh")
    return digest(path)


def main():
    descriptor = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.get_project_file_path())).resolve()
    if descriptor != ROOT / "CreatureMotionPreview.uproject" or ROOT.parent.name != "creature-wolf-hitreact-h2":
        raise RuntimeError(f"Wrong Unreal target: {descriptor}")
    verify_frozen()
    mesh = required(SOURCE["body"], ue.SkeletalMesh)
    skeleton = required(SOURCE["skeleton"], ue.Skeleton)
    seed = required(SOURCE["neutralTarget"], ue.AnimSequence)
    if mesh.get_editor_property("skeleton") != skeleton or seed.get_editor_property("skeleton") != skeleton:
        raise RuntimeError("Canonical neutral and body must use the expected skeleton")
    readback = os.environ.get("CREATURE_WOLF_HIT_PASS") == "readback"
    clip = required(DEST, ue.AnimSequence) if readback else import_clip(skeleton)
    if ANIM.get_animation_notify_events(clip):
        raise RuntimeError("HitReact timing probe must not contain animation notifications")
    report = validate(clip, mesh, seed, skeleton)
    if readback:
        report["unrealExportWithPreviewMeshSHA256"] = export_readback(clip)
    elif not ASSETS.save_loaded_asset(clip, only_if_is_dirty=False):
        raise RuntimeError("Could not save exact new Unreal package")
    verify_frozen()
    report["packageSHA256"] = digest(ROOT / "Content" / (DEST.removeprefix("/Game/") + ".uasset"))
    label = "readback" if readback else "import"
    (ROOT / f"wolf-hitreact-{label}.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    ue.log(f"WOLF_HITREACT_H2_{label.upper()}_PASSED")


if __name__ == "__main__":
    main()
