"""Import animation-only polished FBX clips from polish_video_ref_clips.py into UE5 without touching meshes or materials.

Run inside UnrealEditor-Cmd.exe:
    UnrealEditor-Cmd.exe <uproject> -run=pythonscript \
        -script="tools/art/tabletop_metal/import_video_ref_polish_ue.py <polish-dir> <unreal-project-dir>" \
        -unattended -nosplash -nullrhi
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
from import_cobble_and_fog_casts_ue import (  # noqa: E402
    ASSETS,
    IMPORT_OPTIONS,
    LIB,
    RECIPE,
    checked_source,
    import_asset,
    validate_clip,
)


def import_figure_clips(fig_dir: Path, name: str) -> tuple[list[u.Object], dict]:
    report = json.loads((fig_dir / "motion-report.json").read_text(encoding="utf-8"))
    root = f"/Game/PipelineCandidates/{name}"
    body_path, _ = RECIPE["mesh_paths"](name, "TabletopMetal")
    existing_body = RECIPE["required_asset"](body_path, u.SkeletalMesh)
    skeleton = existing_body.get_editor_property("skeleton")
    bones = [str(b) for b in u.AnimPoseExtensions.get_bone_names(u.AnimPoseExtensions.get_reference_pose(skeleton))]

    expected_bones = [b for b in report.get("unrealBones", report["bones"]) if b != "Armature" or "Armature" in bones]
    if set(bones) != set(expected_bones):
        raise RuntimeError(f"{name}: skeleton bone mismatch; UE={bones} vs expected={expected_bones}")

    saved: list[u.Object] = []
    clips_out = {}
    for clip_name, check in report["clips"].items():
        asset_name = f"AM_{name}_{clip_name}"
        source = checked_source(fig_dir / f"{asset_name}.fbx", check["sha256"])
        clip = import_asset(source, f"{root}/H2Anim/{asset_name}", IMPORT_OPTIONS("idle", skeleton))
        val = validate_clip(clip, skeleton, bones, check["durationSeconds"], clip_name)
        if clip_name == "LungeAttack":
            LIB.remove_animation_notify_events_by_name(clip, "Contact")
            if not LIB.is_valid_anim_notify_track_name(clip, "Contact"):
                LIB.add_animation_notify_track(clip, "Contact", u.LinearColor(1, 0.25, 0.2, 1))
            if LIB.add_animation_notify_event(clip, "Contact", 7 / 24, u.S08ContactAnimNotify.static_class()) is None:
                raise RuntimeError(f"{asset_name} could not add Contact notify")
            contacts = [
                LIB.get_anim_notify_event_trigger_time(ev)
                for ev in LIB.get_animation_notify_events(clip)
                if str(ev.get_editor_property("notify_name")) == "Contact"
            ]
            if len(contacts) != 1 or abs(contacts[0] - 7 / 24) > 0.001:
                raise RuntimeError(f"{asset_name} invalid contact notify times: {contacts}")
            val["contactSeconds"] = round(contacts[0], 5)
        ASSETS.set_metadata_tag(clip, "UM_SourceFbxSha256", check["sha256"])
        RECIPE["save"](clip)
        saved.append(clip)
        clips_out[clip_name] = {**val, "sourceFbxSha256": check["sha256"], "videoRefCue": check.get("videoRefCue")}
        u.log(f"ANIM-POLISH-IMPORT ok {name}/{asset_name} dur={val['durationSeconds']} maxRot={val['maxTrackRotationDegrees']}")

    return saved, {"skeleton": skeleton.get_path_name(), "bones": bones, "clips": clips_out}


def main(polish_dir: Path, expected_project: str) -> None:
    RECIPE["checked_project"](expected_project)
    manifest = json.loads((polish_dir / "polish-manifest.json").read_text(encoding="utf-8"))
    results = {}
    total = 0
    for key in manifest["figures"]:
        saved, results[key] = import_figure_clips(polish_dir / key, key)
        total += len(saved)
    out_file = polish_dir / "ue-polish-readback.json"
    out_file.write_text(
        json.dumps({"totalImported": total, "figureCount": len(results), "figures": results}, indent=2) + "\n",
        encoding="utf-8",
    )
    u.log(f"ANIM-POLISH-IMPORT summary figures={len(results)} clips={total}")


if __name__ == "__main__":
    main(Path(sys.argv[1]), sys.argv[2])
