"""Install the articulated casts and original stings in the Unreal editor.

Run with -run=pythonscript -script="<script> <authoring output> <expected Unreal project directory>".
"""

from hashlib import sha256
import json
import math
from pathlib import Path
import runpy
import sys

import unreal as u


ART = Path(__file__).resolve().parent
RECIPE = runpy.run_path(str(ART / "adapt_pilot_ue.py"))
IMPORT_OPTIONS = runpy.run_path(str(ART / "import_source_cast_batch_ue.py"))["import_options"]
ASSETS = u.EditorAssetLibrary
LIB = u.AnimationLibrary
KEYS = ("Dracula", "InvisibleMan", "SisterWife")


def checked_source(path, expected):
    if sha256(path.read_bytes()).hexdigest() != expected:
        raise RuntimeError(f"Source digest differs for {path}")
    return path


def import_asset(source, destination, options=None):
    folder, name = destination.rsplit("/", 1)
    task = u.AssetImportTask()
    for key, value in {
        "filename": source.as_posix(), "destination_path": folder, "destination_name": name,
        "replace_existing": True, "replace_existing_settings": True, "automated": True, "save": False,
    }.items():
        task.set_editor_property(key, value)
    if options:
        task.set_editor_property("factory", u.FbxFactory())
        task.set_editor_property("options", options)
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    imported = {str(path).partition(".")[0] for path in task.get_editor_property("imported_object_paths")}
    if destination not in imported:
        raise RuntimeError(f"{source} did not import to {destination}: {sorted(imported)}")
    return ASSETS.load_asset(destination)


def rotation_distance(a, b):
    dot = abs(a.x * b.x + a.y * b.y + a.z * b.z + a.w * b.w)
    return math.degrees(2 * math.acos(min(1.0, dot)))


def validate_clip(clip, skeleton, bones, duration, name):
    if clip.get_editor_property("skeleton") != skeleton:
        raise RuntimeError(f"{clip.get_name()} does not use the cast skeleton")
    seconds = LIB.get_sequence_length(clip)
    keys = LIB.get_num_keys(clip)
    tracks = [str(track) for track in LIB.get_animation_track_names(clip)]
    if abs(seconds - duration) > .001 or keys != round(duration * 24) + 1 or {track.lower() for track in tracks} != {bone.lower() for bone in bones}:
        raise RuntimeError(f"{clip.get_name()} has unexpected duration, sample count or tracks: {seconds}, {keys}, {tracks}")
    reference = u.AnimPoseExtensions.get_reference_pose(skeleton)
    max_rotation = 0.0
    for bone in bones:
        rest = u.AnimPoseExtensions.get_ref_bone_pose(reference, bone, u.AnimPoseSpaces.LOCAL)
        first = LIB.get_bone_pose_for_frame(clip, bone, 0, False)
        if ((rest.translation - first.translation).length() > .03
                or (rest.scale3d - first.scale3d).length() > .001
                or rotation_distance(rest.rotation, first.rotation) > .1):
            raise RuntimeError(f"{clip.get_name()} changed the bind transform of {bone}")
        for frame in range(keys):
            pose = LIB.get_bone_pose_for_frame(clip, bone, frame, False)
            angle = rotation_distance(first.rotation, pose.rotation)
            if bone in ("root", "SKEL_UM_Humanoid") and (angle > .1 or (pose.translation - first.translation).length() > .001):
                raise RuntimeError(f"{clip.get_name()} moved its anchored root")
            if frame == keys - 1 and name != "DeathSettle" and angle > .1:
                raise RuntimeError(f"{clip.get_name()} does not return to neutral")
            max_rotation = max(max_rotation, angle)
    if max_rotation < 2:
        raise RuntimeError(f"{clip.get_name()} did not import animated bone motion")
    return {"path": clip.get_path_name(), "durationSeconds": round(seconds, 5), "keys": keys,
            "tracks": tracks, "maxTrackRotationDegrees": round(max_rotation, 3)}


def import_cast(directory, name, replace_mesh=True, preserve_skeleton=False, bounds_tolerance=0):
    report = json.loads((directory / "motion-report.json").read_text(encoding="utf-8"))
    root = f"/Game/PipelineCandidates/{name}"
    stage = "TabletopMetal"
    body_path, base_path = RECIPE["mesh_paths"](name, stage)
    existing_body = RECIPE["required_asset"](body_path, u.SkeletalMesh)
    skeleton = existing_body.get_editor_property("skeleton")
    canonical_path = f"{root}/Rig/SK_{name}_Skeleton"
    if not preserve_skeleton and skeleton.get_path_name().partition(".")[0] != canonical_path:
        if ASSETS.does_asset_exist(canonical_path) or not ASSETS.rename_loaded_asset(skeleton, canonical_path):
            raise RuntimeError(f"{name} could not move its skeleton to {canonical_path}")
    bounds = RECIPE["skeletal_bounds"](existing_body)
    mesh = existing_body
    if replace_mesh:
        mesh_name = body_path.rsplit("/", 1)[1]
        mesh_file = checked_source(directory / f"{mesh_name}.fbx", report["meshExportSha256"])
        mesh = import_asset(mesh_file, body_path, IMPORT_OPTIONS("body", skeleton))
    actual_bounds = RECIPE["skeletal_bounds"](mesh)
    if mesh.get_editor_property("skeleton") != skeleton or any(
        abs(a - b) > bounds_tolerance for field in bounds for a, b in zip(bounds[field], actual_bounds[field])
    ):
        raise RuntimeError(f"{name} import changed its skeleton asset or neutral bounds")
    bones = [str(bone) for bone in u.AnimPoseExtensions.get_bone_names(u.AnimPoseExtensions.get_reference_pose(skeleton))]
    expected_bones = report.get("unrealBones", report["bones"])
    if set(bones) != set(expected_bones):
        raise RuntimeError(f"{name} imported unexpected bones: {bones}")
    body_material = RECIPE["required_asset"](RECIPE["material_path"](name, "P1"), u.MaterialInstanceConstant)
    if replace_mesh:
        RECIPE["set_body_material"](mesh, body_material)
    pedestal = RECIPE["required_asset"](base_path, u.StaticMesh)
    master = RECIPE["required_asset"](RECIPE["MASTER"], u.Material)
    materials = RECIPE["read_materials"](name, master, mesh, pedestal)
    changes = [mesh, skeleton] if replace_mesh else []
    clips = {}
    for clip_name, check in report["clips"].items():
        asset_name = f"AM_{name}_{clip_name}"
        source = checked_source(directory / f"{asset_name}.fbx", check["sha256"])
        clip = import_asset(source, f"{root}/H2Anim/{asset_name}", IMPORT_OPTIONS("idle", skeleton))
        clips[clip_name] = validate_clip(clip, skeleton, bones, check["durationSeconds"], clip_name)
        if clip_name == "LungeAttack":
            LIB.remove_animation_notify_events_by_name(clip, "Contact")
            if not LIB.is_valid_anim_notify_track_name(clip, "Contact"):
                LIB.add_animation_notify_track(clip, "Contact", u.LinearColor(1, .25, .2, 1))
            if LIB.add_animation_notify_event(clip, "Contact", 7 / 24, u.S08ContactAnimNotify.static_class()) is None:
                raise RuntimeError(f"{asset_name} could not add its contact notify")
            contacts = [LIB.get_anim_notify_event_trigger_time(event) for event in LIB.get_animation_notify_events(clip)
                        if str(event.get_editor_property("notify_name")) == "Contact"]
            if len(contacts) != 1 or abs(contacts[0] - 7 / 24) > .001:
                raise RuntimeError(f"{asset_name} has invalid contact times {contacts}")
            clips[clip_name]["contactSeconds"] = round(contacts[0], 5)
        ASSETS.set_metadata_tag(clip, "UM_SourceFbxSha256", check["sha256"])
        changes.append(clip)
    if replace_mesh:
        ASSETS.set_metadata_tag(mesh, "UM_SourceFbxSha256", report["meshExportSha256"])
    return changes, {"mesh": mesh.get_path_name(), "skeleton": skeleton.get_path_name(), "bones": bones,
                     "bounds": bounds, "pedestal": pedestal.get_path_name(), "materials": materials, "clips": clips}


def run(path, expected_project, keys=KEYS, keep_mesh=(), shared_skeleton=(), bounds_tolerance=0):
    RECIPE["checked_project"](expected_project)
    changed = []
    figures = {}
    audio = {}
    for name in keys:
        assets, figures[name] = import_cast(
            path / name, name, name not in keep_mesh, name in shared_skeleton, bounds_tolerance,
        )
        changed.extend(assets)
    for item in json.loads((path / "audio/import-manifest.json").read_text(encoding="utf-8")):
        source = Path(item["src"])
        wave = import_asset(source, f"{item['dest']}/{item['name']}")
        seconds = wave.get_editor_property("duration")
        if not isinstance(wave, u.SoundWave) or not 1.5 <= seconds <= 4 or wave.get_editor_property("looping"):
            raise RuntimeError(f"{item['name']} is not a one-shot music cue")
        audio[item["name"]] = {"path": wave.get_path_name(), "seconds": round(seconds, 3)}
        changed.append(wave)
    for asset in changed:
        RECIPE["save"](asset)
    (path / "ue-import-readback.json").write_text(json.dumps({"figures": figures, "audio": audio}, indent=2) + "\n",
                                                 encoding="utf-8")


if __name__ == "__main__":
    run(Path(sys.argv[1]), sys.argv[2])
