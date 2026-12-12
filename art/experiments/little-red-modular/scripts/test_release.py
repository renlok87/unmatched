"""Release checks for the checked-in character. Add --authoring for the local Blender/FBX and media originals."""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import re

import red_registry as registry
from red_automation import sound_registry, existing_sounds
from red_clearance import evaluate as clearance
from red_design import CLIPS, MESH, SKINS, ROOT

REPO = registry.REPO
CONTENT = REPO / "unreal/Unmatched/Content/Experiments/LittleRedModular"


def sha(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def json_sha(path):
    """Git may normalize line endings of text reports. Accept either convention, with identical content."""
    data = path.read_bytes().replace(b"\r\n", b"\n")
    return {hashlib.sha256(d).hexdigest() for d in (data, data.replace(b"\n", b"\r\n"))}


def report(key):
    return json.loads((ROOT / "work" / (key + ".json")).read_bytes())


def validate_package():
    assert __debug__
    blend, ue, blind = map(report, ("blend_qa_audit", "ue5_qa_audit", "blind_qa"))
    sweep, tests, board = map(report, ("interframe_qa", "automation_qa", "board_qa"))
    for item in [blend, ue, sweep]:
        assert item["status"] == "PASS" and item["p0_count"] == 0 and item["p0_failures"] == []
    assert blend["bones"] == 69 and blend["finger_bones"] == 30
    assert len(blend["collision_pairs"]) == 55 and sum(t["samples"] for t in blend["clips"].values()) == 215
    assert all(not c["surface_intersections"] for c in blend["clips"].values())
    assert set(ue["runtime_skins"]) == {s["id"] for s in SKINS}
    assert set(ue["clips"]) == set(CLIPS)
    assert ue["clips"]["LungeAttack"]["contact_frame"] == 7 and ue["live_sockets"]["max_error_cm"] == 0
    assert ue["scaled_top_uu"] == 84.513 and ue["pedestal_z_cm"] == [0, 21]
    assert len(ue["import_diagnostics"]["original_bind_poses"]) == 11
    assert (
        ue["import_diagnostics"]["recreated_bind_poses"] == ue["import_diagnostics"]["shader_errors"] == 0
    )
    assert sweep["master_sha256"] == ue["source_check"]["master_sha256"]
    reopened = report("reopen_qa")
    assert reopened["status"] == "PASS" and reopened["master_sha256"] == sweep["master_sha256"]
    assert not reopened["auto_run_scripts"] and reopened["fps"] == 24 and reopened["bones"] == 69
    assert reopened["default_frame"] == 15 and reopened["sequence"] == [0, 1, 2, 0]
    assert reopened["linked_libraries"] == reopened["unpacked_used_files"] == 0
    assert reopened["packed_images"] == report("blender_preview")["packed_maps"] >= 60
    assert reopened["action_ranges"] == {k: [0, clip["frames"]] for k, clip in CLIPS.items()}
    assert len({state["palette_sha256"] for state in reopened["states"].values()}) == len(SKINS)
    for variant in SKINS:
        state = reopened["states"][variant["id"]]
        assert state["hidden"] == sorted(variant["hiddenParts"])
        assert state["checked_dyes"] >= 29 and state["village_motif"] == (
            variant["id"] == "village_hoodless"
        )
    assert sweep["pair_samples"] == 87 * 839 and sweep["ribbon_panel_samples"] == 839
    assert sweep["skirt_layer_samples"] == 839
    panels = sweep["drape"]
    assert panels["sample_count"] == 839 and panels["self_intersections"] == {}
    assert panels["panel_checks"] == ue["source_check"]["continuous_panel_samples"]
    assert panels["tip_drop_mm"] == ue["source_check"]["tip_drop_mm"]
    assert all(value["self_collision"] for value in blend["cloth"].values())
    assert panels["panel_checks"] == 839 * len(panels["panel_triangles"])
    assert len(panels["panel_triangles"]) >= 35 and min(panels["tip_drop_mm"]) >= 65
    for board_layout in report("board_clearance")["layouts"].values():
        for phase in ("HitReact", "DefenseBlock", "DeathSettle"):
            assert board_layout["lower_bounds_uu"][f"lunge_vs_equal_{phase}"] > 0
    for name in registry.MESH.values():
        item = blend["meshes"][name]
        assert item["min_triangle_mm2"] > 0
        assert (
            item["degenerate_triangles"] == item["duplicate_triangles"] == item["invalid_uv_triangles"] == 0
        )
    active = {
        s["id"]: {
            k: blend["meshes"][m]["tris"]
            for k, m in registry.MESH.items()
            if k not in s["hiddenParts"] + s["hiddenProps"]
        }
        for s in registry.SKINS
    }
    import sys

    sys.path.insert(0, str(REPO / "tools/art/acceptance"))
    from metahuman_budget import evaluate

    profile = evaluate(registry.SPEC, blend["meshes"])
    assert profile == ue["source_check"]["budget"]
    assert profile == blend["budget"] and profile["triangles_by_skin"] == blend["triangles_by_skin"]
    assert profile["base"] == 1440 and profile["peak"] <= profile["figure_tris_max"]
    assert sweep["sample_hz"] == 96 and len(sweep["clips"]) == 7
    assert report("board_clearance") == clearance()
    assert (
        sweep["stitched_attachment_checks"] == 839 * 5 == ue["source_check"]["stitched_attachment_checks"]
    )
    for c in sweep["clips"].values():
        assert len(c["minimum_seam_contacts"]) == 5 and min(c["minimum_seam_contacts"].values()) > 0
    assert sweep["braid_tie_checks"] == 839 * 3 and sweep["facial_clearance_checks"] == 839 * 2
    for name, grip in sweep["grips"].items():
        assert (
            grip["samples"] == 839 and grip["prop_overlap_pairs"] == grip["interdigital_overlap_pairs"] == 0
        )
        assert len(grip["max_contact_gap_mm"]) == 5 and max(grip["max_contact_gap_mm"].values()) < 2, name
    assert sum(max(v["sole_error_mm"]) > 0.1 for v in sweep["clips"].values()) == 0
    reference = report("render_manifest")
    assert len(reference["renders"]) == 6 and len(reference["macro_2x"]) == 18
    photos = {f.name: sha(f) for f in (ROOT / "renders").glob("*.png")}
    assert photos == {k: v["sha256"] for k, v in reference["renders"].items()}
    assert photos == blind["render_sha256"] == ue["render_sha256"]
    fields = ("face_hair", "body_skin_plinth", "gear_fabrics_hands", "animations", "skins", "vfx_board")
    score = round(
        sum(blind["categories"][k] * v for k, v in zip(fields, [0.25, 0.20, 0.15, 0.15, 0.10, 0.15])), 6
    )
    assert score == blind["weighted_score"] and score >= 8.8 and not blind["p0_blockers"]
    assert blind["fresh_context"] and blind["verdict"] == "SHIP"
    config = registry.fighter(json.loads(registry.REGISTRY.read_bytes()))
    assert config["modular"] == registry.modular() and config["modular"]["movementLeanScale"] == 0
    assert registry.check_assets(config["modular"]) == ue["live_asset_paths_verified"] == 88
    (entry,) = [
        x for x in json.loads(registry.DOCS.read_bytes())["models"] if x.get("id") == "little-red-modular"
    ]
    assert entry["reviewStatus"] == "approved" and entry["fighterKey"] == "LittleRed"
    assert blind["reviewer"] in entry["reviewedBy"] and float(entry["reviewedBy"].split("-")[-1]) == score
    files = {
        p.relative_to(CONTENT).as_posix(): sha(p)
        for p in CONTENT.rglob("*")
        if p.suffix in (".uasset", ".umap")
    }
    assert len(files) == ue["packages_dependency_checked"] == 228
    assert (
        hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()
        == board["source_packages_sha256"]
    )
    for mesh in MESH.values():
        assert "Meshes/" + mesh + ".uasset" in files
    ini = (REPO / "unreal/Unmatched/Config/DefaultGame.ini").read_text(encoding="utf-8-sig")
    for part in ["Animations", "Audio", "Materials", "Meshes", "Textures"]:
        assert (
            ini.count('+DirectoriesToAlwaysCook=(Path="/Game/Experiments/LittleRedModular/' + part + '")')
            == 1
        )
    assert board["status"] == "PASS" and board["cooked"]["exports"] == 227
    assert board["cooked"]["by_directory"]["Audio"] == 33 and len(board["cases"]) == 8
    for key, paths in existing_sounds().items():
        measured = board["cooked"]["outside_hero_folder"][key]
        assert sorted(measured) == paths and all(measured.values())
    assert board["captured"] == 25 == sum(v["reference_frames"] for v in board["cases"].values())
    assert board["evidence"] == {p.name: sha(p) for p in (ROOT / "review").glob("*.png")}
    assert len(board["comparisons"]) == 4
    assert board["cases"]["travel"]["travel"]["lean_deg"] == 0
    assert board["cases"]["hit"]["flash_and_rim"] == [1.0, 1.0, 0.35]
    assert board["cases"]["ash"]["skin"] == "classic"
    for result in board["comparisons"].values():
        assert result["frame_sha256"] in board["evidence"].values()
        assert result["max_channel_change_above_45"] >= 100
    # The original 18 effects were remastered and 15 were added. Compare their
    # original capture with its own build and prove that all non-audio assets
    # stayed intact when moving to this new one.
    before = report("pre_performance")
    legacy = report("pre_dialogue_qa")
    assert before["build"] == legacy["frame_comparison"]["build"] != board["build"]
    assert before["source_packages_sha256"] == legacy["source_packages_sha256"]
    assert {k: r["after"] for k, r in legacy["frame_comparison"]["frames"].items()} == before["frames"]
    stable = {k: v for k, v in files.items() if not k.startswith("Audio/")}
    assert (
        len(stable) == 195
        and hashlib.sha256(json.dumps(stable, sort_keys=True).encode()).hexdigest()
        == before["geometry_sha256"]
    )
    assert len(before["previous_foley"]) == 18 and all(
        files[name] != h for name, h in before["previous_foley"].items()
    )
    historical = {**stable, **before["previous_foley"]}
    assert (
        hashlib.sha256(json.dumps(historical, sort_keys=True).encode()).hexdigest()
        == before["source_packages_sha256"]
    )
    current = {
        f"{case}/{name}": digest
        for case, entry in board["cases"].items()
        for name, digest in entry["images"].items()
    }
    assert len(current) == 25 and set(current) == set(before["frames"])
    comparison = report("performance_frames")
    assert comparison["build"] == board["build"] and comparison["previous"] == before["build"]
    assert {k: t["before"] for k, t in comparison["frames"].items()} == before["frames"]
    assert {k: t["after"] for k, t in comparison["frames"].items()} == current
    costs = report("render_cost")
    assert costs["status"] == "PASS" and set(costs["runs"]) == {"Marmoreal", "Sarpedon"}
    assert board["build"] == costs["build"]
    all_trials = list(costs["runs"].values()) + costs["other_passes"]
    assert len({r["pass_id"] for r in all_trials}) == len(all_trials)
    for name, chosen in costs["runs"].items():
        ordered = sorted((v for v in all_trials if v["board"] == name), key=lambda q: q["pass_id"])
        ideal = next(
            (
                r
                for r in ordered
                if not r["concurrency"]["observed"]["samples_with_other_ue"]
                and not r["concurrency"]["observed"]["samples_with_bake"]
            ),
            ordered[0],
        )
        assert ideal["run_sha256"] == chosen["run_sha256"]
    for run in all_trials:
        assert run["exe_sha256"] == costs["build"]["exe_sha256"]
        assert run["mesh"] == "SK_LittleRed_Body"
        assert run["figure_count"] == 6 and run["modular_count"] >= 1
        assert set(run["views"]) == {"K1", "K2x5"} and all(
            c["reference"] for c in run["reference"].values()
        )
        assert run["profile_gpu"] and run["csv"]
        initial, observed = run["concurrency"]["before"], run["concurrency"]["observed"]
        assert initial["other_ue"] == initial["bake_slots"] == 0
        assert 0 <= initial["desktop_gpu_percent"] <= 65 and initial["cpu_percent"] <= 60
        if initial["blender"]:
            assert 0 <= initial["render_engine_percent_sum"] <= 5
        assert observed["samples"] > 0
        for k in ("samples_with_other_ue", "samples_with_bake"):
            assert 0 <= observed[k] <= observed["samples"]
    assert tests["status"] == "PASS" and tests["interframe_sha256"] in json_sha(
        ROOT / "work/interframe_qa.json"
    )
    assert tests["samples_per_run"] == 839 and tests["maximum_socket_error_uu"] == 0
    assert tests["maximum_sole_error_mm"] < 0.1 and tests["maximum_radius_cm"] <= 50
    for key, run in tests["runs"].items():
        assert run["passed"] > 0 and run["not_run"] == run["failed"] == 0
        assert run["render_triangles"] == profile["triangles_by_skin"]
        assert run["mesh_triangles"] == active
        assert run["apron_clear"] == {"samples": 839, "panel": 8096, "ribbon": 2736}
        assert run["visible_arc_samples"] == (0 if key == "reduced_motion" else 23)
        assert (
            run["travel"]["samples"] == 112
            and -0.1 <= run["travel"]["min_mm"] <= run["travel"]["max_mm"] <= 0.1
        )
    audio = ue["audio"]
    assert (
        audio["status"] == "PASS" and audio["existing_voice_lines"] == 75 and audio["existing_stings"] == 4
    )
    assert audio["wave_count"] == 33 and audio["bank_count"] == 13 and not audio["looping"]
    registry_stats = sound_registry()
    assert (
        not registry_stats["hero_errors"]
        and registry_stats["local_banks"] == tests["registry"]["local_banks"]
    )
    foley = report("foley")
    assert foley["external_samples"] == 33 and foley["variations"] == 33 and foley["rate_hz"] == 48000
    cues = [s for values in foley["banks"].values() for s in values]
    assert len({s["sha256"] for s in cues}) == len(cues) == 33
    for cue in cues:
        assert cue["true_peak_dbtp"] <= -2 and 0 <= cue["onset_ms"] < 70
        assert 0 < cue["near_peak_samples"] <= 0.01 * cue["active_samples"]
        assert cue["near_peak_percent"] == round(100 * cue["near_peak_samples"] / cue["active_samples"], 4)
    live = report("runtime_audio_qa")
    assert live["runtime"] == "packaged Windows Development" and live["status"] == "PASS"
    assert live["build"] == board["build"] == costs["build"]
    assert live["banks_sha256"] in json_sha(ROOT / "work/foley.json")
    assert live["routed_hero_sounds"] == len({m["file"] for m in live["matches"]}) == 33
    assert live["min_normalized_correlation"] >= 0.90 and live["peak_dbfs_any_channel"] < 0
    assert live["additional_dissolve_events"] == 2 and live["duplicate_basket_events"] == 0
    assert max(abs(m["dispatch_delta_ms"]) for m in live["matches"]) <= 50
    assert set(live["dissolve_routes"]) == {"SW_DTH_DISSOLVE_01", "SW_DTH_DISSOLVE_02"}
    assert live["channels"] == 2 and live["secondary_peak_exclusion_ms"] == 100
    assert live["max_secondary_correlation"] == max(m["second_peak"] for m in live["matches"]) < 0.90
    for hit in live["matches"]:
        left, right = hit["channel_gains"]
        assert 0.30 * hit["gain"] <= min(left, right) <= max(left, right) <= 1.25
        assert max(left, right) <= min(left, right) * (10 ** (2 / 20))
    pair = report("dialogue_qa")
    assert pair["status"] == "PASS" and pair["build"] == live["build"]
    assert set(pair["locales"]) == {"en", "ru"}
    for lang, run in pair["locales"].items():
        assert run["language"] == lang and run["voice_events"] == 25 and run["captioned_events"] >= 2
        assert run["test"] == "Unmatched.S08.Playtest.HuntsmanVoice"
        call, answer = run["pair"]
        assert (call["id"], answer["id"]) == ("LITTLERED-TURN-START-03", "HUNTSMAN-REPLY-01")
        assert call["command_s"] + call["duration_s"] < answer["command_s"]
        assert run["sample_rate"] == 48000 and run["channels"] == 2
        assert answer["measured_start"] + answer["measured_samples"] <= run["samples"]
        for item in (call, answer):
            assert len(item["channel_rms_dbfs"]) == 2 and min(item["channel_rms_dbfs"]) > -60
            assert len(item["channel_correlation"]) == 2
            assert all(0.9 <= m <= 1.000001 for m in item["channel_correlation"])
            levels = item["channel_delta_db"]
            assert len(levels) == 2 and max(map(abs, levels)) <= 2.0
            assert abs(levels[1] - levels[0]) <= 2.0 and 0 <= item["secondary_peak"] < 0.90
        assert all(0.9 <= item["correlation"] <= 1.000001 for item in (call, answer))
        gap = answer["measured_start"] - call["measured_start"] - call["measured_samples"]
        assert run["measured_gap_ms"] == round(1000 * gap / run["sample_rate"], 3) >= 0
        assert (
            sha(REPO / "docs/game-design/evidence/2026-12-12-huntsman-vo/dialogue.wav")
            == run["reference_sha256"]
        )
    controls = report("fault_checks")
    assert controls["status"] == "PASS" and controls["build"] == board["build"]
    assert controls["source_audio"] == live["recording_sha256"]
    for lang, run in pair["locales"].items():
        assert controls["source_dialogue"][lang] == run["recording_sha256"]
        for problem in (
            "missing_caption",
            "early_reply",
            "weak_voice_left",
            "duplicated_voice",
            "overlapping_voice",
        ):
            assert f"{problem}_{lang}" in controls["rejected"]
    for lang, sample in report("voice_qa")["locales"].items():
        assert controls["source_voice"][lang] == sample["recording_sha256"]
        for problem in (
            "wrong_route",
            "missing_caption_dispatch",
            "caption_lost",
            "stale_caption",
            "missing_event",
            "wrong_language",
            "silent",
            "weak_left",
            "swapped",
            "clipped",
        ):
            assert f"red_{problem}_{lang}" in controls["rejected"]
    assert controls["source_focus"] == tests["runs"]["focus"]["report_sha256"]
    assert (
        len(controls["rejected"]) >= 53
        and {
            "missing_channel",
            "hard_clip",
            "extra_take",
            "attenuated_step",
            "missing_step",
            "repeated_basket",
            "missed_basket",
            "late_contact",
            "wrong_target",
            "wrong_trigger",
            "missing_dissolve",
            "missing_contact_graphic",
            "missing_bulk",
            "swapped_package",
            "same_bulk",
            "sole_below_slate",
            "restored_board_tilt",
            "lost_cloth_samples",
            "import_lost_faces",
            "missing_contact",
            "missing_ash",
            "missing_hover",
            "missing_hit",
        }
        <= controls["rejected"].keys()
    )
    reel = report("reel_qa")
    assert reel["status"] == "PASS" and reel["frame_count"] == 256 and reel["contact_frame"] == 111
    assert sha(ROOT / "review/little_red_elevenlabs.mp4") == reel["mp4_sha256"]
    import wave
    from array import array
    import sys

    channels = {}
    assert set(reel["stems"]) == {"SFX", "VO"}
    for bus, h in {**reel["stems"], "Mix": reel["sha256"]}.items():
        stem = ROOT / "review/stems" / (bus + ".wav")
        assert sha(stem) == h
        with wave.open(str(stem), "rb") as w:
            assert (w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()) == (
                1,
                2,
                48000,
                512000,
            )
            x = array("h", w.readframes(w.getnframes()))
            if sys.byteorder == "big":
                x.byteswap()
            channels[bus] = x
    assert max(abs(a + b - c) for a, b, c in zip(channels["SFX"], channels["VO"], channels["Mix"])) <= 1
    assert sha(ROOT / "review/little_red_live_foley.wav") == live["recording_sha256"]
    assert len(reel["chapter_audio"]) == 7 and reel["source_sha256"] == sweep["master_sha256"]
    assert set(reel["chapter_video"]) == set(profile["triangles_by_skin"])
    for poses in reel["chapter_video"].values():
        assert set(poses) == set(CLIPS)
        assert all(v["unchanged_pairs"] == 0 and v["max_changed_pixels"] >= 200 for v in poses.values())
        walk = poses["WalkCycle"]
        assert walk["active_frames"] == 48 and walk["phase_mae_max"] < walk["adjacent_mae_min"]
        assert walk["loop_join_mae"] <= walk["non_join_peak_mae"] * 1.1
    assert all(abs(v["lag_samples"]) <= 48 for v in reel["chapter_audio"].values())
    assert reel["aac_decoded_peak_dbtp"] <= -1 and -22 <= reel["aac_decoded_lufs_i"] <= -18
    from red_audio_check import client as check_performance

    check_performance()
    distances = report("take_similarity")
    assert distances["manifest_sha256"] == report("performance_import")["manifest_sha256"]
    assert distances["status"] == "PASS" and distances["pairs"] == sum(distances["counts"].values()) == 4917
    assert distances["counts"] == {
        "SFX/SFX": 528,
        "SFX/VO": 1089,
        "SFX/legacy": 1386,
        "VO/VO": 528,
        "VO/legacy": 1386,
    }
    sources = json.loads((ROOT / "audio/performance.json").read_bytes())["takes"]
    assert set(distances["nearest"]) == {t["name"] for t in sources}
    for group in (distances["maxima"], distances["nearest"]):
        assert all(0 < pair["max_abs"] < distances["limit"] == 0.88 for pair in group.values())
    for source in (ROOT / "scripts").glob("*.py"):
        ast.parse(source.read_text(encoding="utf-8"))
    for doc in [*ROOT.glob("*.md"), ROOT / "audio/README.md"]:
        for link in re.findall(r"\]\(([^)]+)\)", doc.read_text(encoding="utf-8")):
            if "://" not in link:
                target = link.partition("#")[0]
                if target:
                    assert (doc.parent / target).is_file(), (doc, target)
    print(
        f"PASS {score:g}/10 | 228 UE packages | 25 bench shots | {tests['runs']['regression']['passed']} tests | 33 live SFX | 75 VO x RU/EN"
    )


def validate_authoring():
    import os
    from pathlib import Path
    from zipfile import ZipFile

    from PIL import Image

    ue = report("ue5_qa_audit")
    for name, crop in report("render_manifest")["macro_2x"].items():
        with (
            Image.open(ROOT / "renders" / (crop["sheet"] + ".png")) as sheet,
            Image.open(ROOT / "scratch" / ("macro_" + name + ".png")) as macro,
        ):
            piece = sheet.crop(crop["pixels"]).convert("RGB")
            assert macro.size == (2 * piece.width, 2 * piece.height)
            assert (
                macro.convert("RGB").tobytes()
                == piece.resize(macro.size, Image.Resampling.NEAREST).tobytes()
            ), name
    mh = ROOT / "contract/metahuman_export"
    native = json.loads((mh / "metahuman_export_report.json").read_bytes())
    assert native["project"] == ue["source_check"]["source_project"] == "TempLittleRedMH.uproject"
    assert native["face_committed"] and native["body_committed"]
    assert len(native["exported_fbx"]) == ue["source_check"]["fbx_verified"] == 6
    assert len(native["native_lookdev_textures"]) == ue["source_check"]["native_lookdev_verified"] == 21
    for name, spec in native["exported_fbx"].items():
        assert spec["ok"] and sha(mh / name) == spec["sha256"], name
    for name, spec in native["native_lookdev_textures"].items():
        assert spec["ok"] and sha(mh / "textures" / (name + ".tga")) == spec["sha256"], name
    archive_dir = Path(os.environ.get("LITTLERED_FAB_DIR", Path.home() / "Downloads"))
    clips = report("animation_metrics")["clips"]
    assert set(clips) == set(CLIPS) and len(clips) == ue["source_check"]["clip_sources_verified"] == 7
    for name, spec in clips.items():
        with ZipFile(archive_dir / spec["archive"]) as archive:
            assert hashlib.sha256(archive.read(spec["source"])).hexdigest() == spec["sha256"], name
    assert registry.approved_entry() in json.loads(registry.DOCS.read_bytes())["models"]
    assert ue["source_check"]["master_sha256"] == sha(ROOT / "work/little_red_dressed_master.blend")
    for rel, h in report("protected_before").items():
        assert sha(REPO / rel) == h.lower(), rel
    folder = ROOT / "export"
    files = {f.name: f.stat().st_size for f in (folder / "fbx").glob("*.fbx")}
    assert len(files) == 23 and files == report("blend_qa_audit")["fbx"]
    assert all("Anim_LittleRed_" + a + ".fbx" in files for a in CLIPS)
    assert (folder / "fbx/sockets_ue5.json").is_file()
    assert sha(ROOT / "textures/T_LittleRed_Micro_Normal_DX.png") == report("dermal_detail")["sha256"]
    reel = report("reel_qa")
    motion = json.loads((folder / "little_red_motion.json").read_bytes())
    assert motion["level_unchanged"] and motion["fps"] == 24 and motion["frames"] == 256
    assert sha(folder / "little_red_motion.mp4") == reel["mp4_sha256"] == motion["mp4_sha256"]
    assert sha(folder / "audio/motion.wav") == reel["sha256"] == motion["audio_sha256"]
    for bus, h in reel["stems"].items():
        assert sha(folder / "audio" / ("motion_" + bus + ".wav")) == h
    assert sha(folder / "little_red_live_foley.wav") == report("runtime_audio_qa")["recording_sha256"]
    for key, variations in report("foley")["banks"].items():
        for i, item in enumerate(variations, 1):
            assert sha(folder / f"audio/{key}_{i:02}.wav") == item["sha256"]
    print("PASS Blender master, sources, protected files, FBX and audiovisual originals")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--authoring", action="store_true")
    options = parser.parse_args()
    validate_package()
    if options.authoring:
        validate_authoring()
