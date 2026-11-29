"""Import or reopen the isolated H2 Jabberwock DeathSettle probe."""
import hashlib
import json
import math
import os
from pathlib import Path

import unreal as ue

ROOT = Path(__file__).resolve().parent
INPUT = ROOT.parent
NAME = "AM_TheJabberwock_DeathSettle"
DEST = "/Game/PipelineCandidates/TheJabberwock/H2Anim/" + NAME
FROZEN = json.loads((ROOT / "frozen-packages.json").read_bytes())
SOURCE = {
    "body": "/Game/PipelineCandidates/TheJabberwock/TabletopMetal/Meshes/SK_TheJabberwock_TabletopMetal",
    "skeleton": "/Game/PipelineCandidates/TheJabberwock/Rig/SK_TheJabberwock_Skeleton",
    "neutralTarget": "/Game/PipelineCandidates/TheJabberwock/H2Anim/AM_TheJabberwock_Idle",
}
AUTHOR = json.loads((INPUT / "authoring.json").read_bytes())
FBX_PROOF = json.loads((INPUT / "blender-roundtrip.json").read_bytes())
ASSETS = ue.EditorAssetLibrary
ANIM = ue.AnimationLibrary
POSES = ue.AnimPoseExtensions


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
    file = INPUT / "AM_TheJabberwock_DeathSettle_TimingProbe.fbx"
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
        raise RuntimeError("DeathSettle uses an unexpected skeleton")
    assert clip.get_path_name() == f"{DEST}.{NAME}" and FBX_PROOF["status"] == "pass"
    assert FBX_PROOF["animationFbxSHA256"] == AUTHOR["animationFbxSHA256"]
    keys, intervals = ANIM.get_num_keys(clip), ANIM.get_num_frames(clip)
    fps = 1 / ANIM.get_time_at_frame(clip, 1)
    duration = ANIM.get_sequence_length(clip)
    assert keys == 22 and intervals == 21 and abs(fps - 24) < .001 and abs(duration - .875) < 1e-6
    assert clip.get_editor_property("force_root_lock") and not clip.get_editor_property("enable_root_motion")
    events = ANIM.get_animation_notify_events(clip)
    assert not events
    options = ue.AnimPoseEvaluationOptions()
    for key, value in {"optional_skeletal_mesh": mesh, "should_retarget": False,
                       "extract_root_motion": False, "incorporate_root_motion_into_pose": True}.items():
        options.set_editor_property(key, value)
    local, world = ue.AnimPoseSpaces.LOCAL, ue.AnimPoseSpaces.WORLD
    seed0 = POSES.get_anim_pose_at_frame(seed, 0, options)
    zero = POSES.get_anim_pose_at_frame(clip, 0, options)
    bones = tuple(map(str, POSES.get_bone_names(seed0)))
    assert len(bones) == 24 and set(bones) == set(map(str, POSES.get_bone_names(zero)))
    assert {name.lower() for name in bones} == {str(name).lower() for name in ANIM.get_animation_track_names(clip)}
    fixed = ("root", "hind_paw_L", "hind_paw_R")
    phases = ("pelvis", "chest", "neck_lower", "neck_upper", "head")
    sample_count = intervals * 4 + 1
    peak_pose = POSES.get_anim_pose_at_frame(clip, 16, options)

    def pose_space(pose, space):
        return {bone: POSES.get_bone_pose(pose, bone, space) for bone in bones}

    def column_max(errors):
        return list(map(max, zip(*errors, strict=True)))

    neutral_l, neutral_w = (pose_space(seed0, space) for space in (local, world))
    start_l, start_w = (pose_space(zero, space) for space in (local, world))
    peak_l, peak_w = (pose_space(peak_pose, space) for space in (local, world))
    errors_neutral_l = column_max(delta(neutral_l[n], start_l[n]) for n in bones)
    errors_neutral_w = column_max(delta(neutral_w[n], start_w[n]) for n in bones)
    fixed_deltas, hold_deltas, rows = [], [], []
    fbx_samples = FBX_PROOF["quarterFrames"]
    assert len(fbx_samples) == sample_count == 85
    for index, source in enumerate(fbx_samples):
        frame = index / 4
        assert frame == source["frame"]
        pose = (POSES.get_anim_pose_at_frame(clip, index // 4, options) if index % 4 == 0
                else POSES.get_anim_pose_at_time(clip, duration * (index / (intervals * 4)), options))
        loc, glob = (pose_space(pose, space) for space in (local, world))
        fixed_deltas.extend(delta(start_w[name], glob[name]) for name in fixed)
        if frame >= 16:
            for name in bones:
                hold_deltas.extend((delta(peak_l[name], loc[name]), delta(peak_w[name], glob[name])))
        descents = {name: (float(start_w[name].translation.z) - float(glob[name].translation.z)) * AUTHOR["boardScale"]
                    for name in phases}
        errors = {name: abs(value - source["worldBoneZDescentUU"][name]) for name, value in descents.items()}
        rows.append(dict(frame=frame, boardScaledBoneDescentUU=descents, errorAgainstBlenderSourceUU=errors))
    fixed_max, hold_max = map(column_max, (fixed_deltas, hold_deltas))
    authored_error = {name: max(row["errorAgainstBlenderSourceUU"][name] for row in rows) for name in phases}
    for name in phases:
        measure = [row["boardScaledBoneDescentUU"][name] for row in rows]
        assert all(b >= a - .001 for a, b in zip(measure, measure[1:])), name
    assert rows[64]["boardScaledBoneDescentUU"]["head"] > 5.0
    assert peak_w["chest"].translation.z < start_w["chest"].translation.z
    report = {
        "status": "measured", "clip": clip.get_path_name(), "sourceFBXSHA256": AUTHOR["animationFbxSHA256"],
        "skeleton": skeleton.get_path_name(), "mesh": mesh.get_path_name(), "canonicalNeutralSeed": seed.get_path_name(),
        "rawSamples": keys, "intervals": intervals, "fps": fps, "durationSeconds": duration,
        "readbackPoseSamples": sample_count, "fixedSourcePackages": len(FROZEN), "forceRootLock": True,
        "enableRootMotion": False, "notifyCount": 0, "terminalHoldFromFrame": 16,
        "fixedWorldBones": fixed, "poseDeltaUnits": ["translationUU", "rotationDegrees", "scaleDistance"],
        "maxCanonicalNeutralLocalDelta": errors_neutral_l, "maxCanonicalNeutralWorldDelta": errors_neutral_w,
        "maxFixedWorldBoneDelta": fixed_max, "maxTerminalLocalAndWorldDelta": hold_max,
        "maximumBoardScaledBoneDescentErrorVersusIndependentBlenderUU": authored_error,
        "terminal": rows[64], "quarterFrames": rows,
    }
    (ROOT / "measurement-last.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    assert all(a <= b for seq in (errors_neutral_l, errors_neutral_w) for a, b in zip(seq, (.002, .01, .0001), strict=True)), report
    assert all(a <= b for a, b in zip(fixed_max, (.0012, .016, .0001), strict=True)), fixed_max
    assert all(a <= b for a, b in zip(hold_max, (.0002, .0002, .0001), strict=True)), hold_max
    assert max(authored_error.values()) < .003, authored_error
    report["status"] = "pass"
    return report

def export_readback(clip):
    path = ROOT / "jabberwock-death-ue-readback.fbx"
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
    if descriptor != ROOT / "CreatureMotionPreview.uproject" or ROOT.parent.name != "jabberwock-deathset-h2-canonical":
        raise RuntimeError(f"Wrong Unreal target: {descriptor}")
    verify_frozen()
    mesh = required(SOURCE["body"], ue.SkeletalMesh)
    skeleton = required(SOURCE["skeleton"], ue.Skeleton)
    seed = required(SOURCE["neutralTarget"], ue.AnimSequence)
    if mesh.get_editor_property("skeleton") != skeleton or seed.get_editor_property("skeleton") != skeleton:
        raise RuntimeError("Canonical neutral and body must use the expected skeleton")
    readback = os.environ.get("CREATURE_JABBERWOCK_DEATH_PASS") == "readback"
    clip = required(DEST, ue.AnimSequence) if readback else import_clip(skeleton)
    report = validate(clip, mesh, seed, skeleton)
    if readback:
        report["unrealExportWithPreviewMeshSHA256"] = export_readback(clip)
    elif not ASSETS.save_loaded_asset(clip, only_if_is_dirty=False):
        raise RuntimeError("Could not save exact new Unreal package")
    verify_frozen()
    report["packageSHA256"] = digest(ROOT / "Content" / (DEST.removeprefix("/Game/") + ".uasset"))
    label = "readback" if readback else "import"
    report["phase"], report["processId"] = label, os.getpid()
    if readback:
        original = json.loads((ROOT / "jabberwock-death-import.json").read_bytes())
        checks = ("packageSHA256", "clip", "skeleton", "maxFixedWorldBoneDelta", "maxTerminalLocalAndWorldDelta", "quarterFrames")
        assert original["processId"] != os.getpid() and all(original[key] == report[key] for key in checks)
    (ROOT / f"jabberwock-death-{label}.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    ue.log(f"JABBERWOCK_DEATH_PROBE_{label.upper()}_PASSED")


if __name__ == "__main__":
    main()
