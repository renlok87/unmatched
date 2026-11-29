"""Set the native gameplay Contact on the preserved LungeAttack poses."""
import hashlib
import json
from pathlib import Path
import struct

import unreal as ue

WORK = Path(__file__).resolve().parent
ARGS = json.loads((WORK / "active-run.json").read_bytes())
DESCRIPTOR = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.get_project_file_path())).resolve()
assert DESCRIPTOR == Path(ARGS["uproject"]).resolve()
FRAMES = 14
CONTACT_FRAME = 7
FPS = 24
LIB = ue.AnimationLibrary
POSE = ue.AnimPoseExtensions


def event_records(clip):
    records = []
    for event in LIB.get_animation_notify_events(clip):
        notify = event.get_editor_property("notify")
        records.append({
            "name": str(event.get_editor_property("notify_name")),
            "class": notify.get_class().get_name() if notify else None,
            "seconds": float(LIB.get_anim_notify_event_trigger_time(event)),
        })
    return records


def read_state(clip, skeleton, mesh):
    assert clip.get_editor_property("skeleton") == skeleton
    assert mesh.get_editor_property("skeleton") == skeleton
    assert LIB.get_num_frames(clip) == FRAMES and LIB.get_num_keys(clip) == FRAMES + 1
    assert abs(clip.get_play_length() - FRAMES / FPS) < 1e-6
    options = ue.AnimPoseEvaluationOptions()
    options.set_editor_property("optional_skeletal_mesh", mesh)
    options.set_editor_property("should_retarget", False)
    options.set_editor_property("extract_root_motion", False)
    options.set_editor_property("incorporate_root_motion_into_pose", True)
    reference = POSE.get_reference_pose(skeleton)
    names = sorted(map(str, POSE.get_bone_names(reference)))
    assert len(names) > 4 and "root" in names
    signature = hashlib.sha256()
    for tick in range(FRAMES * 4 + 1):
        frame_pose = POSE.get_anim_pose_at_time(clip, tick / (FPS * 4), options)
        for name in names:
            t = POSE.get_bone_pose(frame_pose, name, ue.AnimPoseSpaces.LOCAL)
            coords = [getattr(t.translation, axis) for axis in "xyz"]
            coords.extend(getattr(t.rotation, axis) for axis in "xyzw")
            coords.extend(getattr(t.scale3d, axis) for axis in "xyz")
            signature.update(struct.pack("<10d", *coords))
    return {
        "frames": FRAMES + 1, "quarterFrameSamples": FRAMES * 4 + 1, "lengthSeconds": clip.get_play_length(), "bones": names,
        "poseTransformsSHA256": signature.hexdigest(), "skeleton": skeleton.get_path_name(),
        "events": event_records(clip),
        "technicalMarker": LIB.is_valid_animation_sync_marker_name(clip, "TechnicalContact"),
    }


def check_gameplay(state):
    assert not state["technicalMarker"] and len(state["events"]) == 1
    event = state["events"][0]
    assert event["name"] == "Contact" and event["class"] == "S08ContactAnimNotify", event
    assert abs(event["seconds"] - CONTACT_FRAME / FPS) < 1e-6, event


def run(key):
    fighter = "/Game/PipelineCandidates/" + key
    CLIP = f"{fighter}/H2Anim/AM_{key}_LungeAttack"
    BODY = f"{fighter}/TabletopMetal/Meshes/SK_{key}_TabletopMetal"
    RIG = f"{fighter}/Rig/SK_{key}_Skeleton"
    clip, mesh, skeleton = (ue.load_asset(path) for path in (CLIP, BODY, RIG))
    assert isinstance(clip, ue.AnimSequence) and isinstance(mesh, ue.SkeletalMesh) and isinstance(skeleton, ue.Skeleton)
    before = read_state(clip, skeleton, mesh)
    if ARGS["mode"] == "author":
        assert not before["events"], before
        if before["technicalMarker"]:
            assert LIB.remove_animation_sync_markers_by_name(clip, "TechnicalContact") == 1
        if not LIB.is_valid_anim_notify_track_name(clip, "Contact"):
            LIB.add_animation_notify_track(clip, "Contact", ue.LinearColor(1.0, .25, .2, 1.0))
        notify_class = ue.S08ContactAnimNotify.static_class()
        native_notify = LIB.add_animation_notify_event(clip, "Contact", CONTACT_FRAME / FPS, notify_class)
        assert native_notify is not None
        after = read_state(clip, skeleton, mesh)
        check_gameplay(after)
        assert before["poseTransformsSHA256"] == after["poseTransformsSHA256"]
        assert ue.EditorAssetLibrary.save_loaded_asset(clip, only_if_is_dirty=False)
        result = {"before": before, "after": after}
    else:
        check_gameplay(before)
        source = json.loads(Path(ARGS["authoringReport"]).read_bytes())
        assert before == source[key]["after"], (before, source[key]["after"])
        result = {"savedState": before, "poseAndNotificationMatchAuthoringReadback": True}
    return result


results = {key: run(key) for key in ARGS["keys"]}
Path(ARGS["report"]).write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
ue.log("CREATURE_NATIVE_CONTACT_PASS")
