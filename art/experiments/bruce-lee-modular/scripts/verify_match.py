"""Read-only verification of Bruce Lee in a fresh checkout (Python 3.11+).
The release checks deliberately do not require the private Blender caches.
"""

import argparse
import csv
import hashlib
import json
import re
import statistics
import wave
from pathlib import Path

from ensemble import CLIPS, ROOT, SKINS, SPEC, UE_ROOT, triangle_budget
from match_manifest import (
    packed,
    BOARD,
    CONTENT,
    HERO,
    MESHES_GAME,
    WORK,
    get,
    published_board,
    require,
    sha,
    studio_inventory,
    totals,
)


REPO = ROOT.parents[2]
GAME = CONTENT.parent
CODE = GAME / "Source/Unmatched/S08"
PACK = ROOT / "gameplay"
EXPECTED = {
    "BRD-STEP-BRUCELEE": 5,
    "CMB-LUNGE-BRUCELEE": 4,
    "CMB-HIT-BRUCELEE": 4,
    "CMB-BLOCK-BRUCELEE": 3,
    "DTH-BRUCELEE": 3,
    "FX-BRUCELEE-JKD": 3,
    "FX-BRUCELEE-WATER": 3,
    "FX-BRUCELEE-INCH": 2,
}


def read(p):
    return json.loads(p.read_bytes())


def bank(table):
    raw = (CODE / table).read_text(encoding="utf-8-sig")
    pairs = re.findall(r'S08_AUDIO_BANK\(TEXT\("([^"]+)"\), TEXT\("([^"]+)"\)\)', raw)
    return {k: v.split("|") for k, v in pairs}


def ensure_asset(name):
    path = name.split(".", 1)[0]
    require(path.startswith("/Game/") and ".." not in path, "Non-project reference")
    f = CONTENT / (path[6:] + ".uasset")
    require(f.is_file() and f.stat().st_size > 512, path)
    return path


def retained_audio():
    vo = {
        ensure_asset(p)
        for key, paths in bank("S08AudioBankData.inl").items()
        if key.startswith("VO-BRUCELEE-")
        for p in paths
    }
    music = {
        ensure_asset(p)
        for key, paths in bank("S08StageMagicAudioBankData.inl").items()
        if key in {"STG-SELECT-BRUCELEE", "STG-WIN-BRUCELEE", "STG-LOSE-BRUCELEE"}
        for p in paths
    }
    lines = (CODE / "S08VoLinesData.inl").read_text(encoding="utf8").splitlines()
    lines = [s for s in lines if 'TEXT("BRUCELEE")' in s and s.startswith("S08_VO_LINE(")]
    require(len(vo) == len(lines) == 42 and len(music) == 3, "Retained audio")
    require(
        {ensure_asset(re.findall('TEXT\\("(/Game/Audio/VO/BruceLee/.+?)"\\)', s)[0]) for s in lines} == vo,
        "VO mismatch",
    )
    require(sum('TEXT(""), TEXT("")' in s for s in lines) == 4, "Expected four wordless efforts")
    return vo, music


def dialogue_script():
    vo, _ = retained_audio()
    rows = (CODE / "S08VoLinesData.inl").read_text(encoding="utf-8-sig").splitlines()
    result = {}
    for line in rows:
        if not line.startswith('S08_VO_LINE(TEXT("BRUCELEE-'):
            continue
        terms = re.findall(r'TEXT\(("(?:[^"\\]|\\.)*")\)', line)
        k, speaker, evt, en, ru, path = map(json.loads, terms)
        asset, name = path.split(".")
        require(k not in result and speaker == "BRUCELEE" and asset in vo and asset.endswith("/" + name), k)
        result[k] = dict(event=evt, en=en, ru=ru, wave=name)
    require(
        len(result) == 42 and sum(bool(i["ru"]) and bool(i["en"]) for i in result.values()) == 38,
        "Dialogue rows",
    )
    return result


def audit_audio():
    name = "S08BruceLeeAudioBankData.inl"
    raw = (CODE / name).read_text(encoding="utf8")
    require(
        (CODE / "S08AudioBank.cpp").read_text(encoding="utf8").count('#include "' + name + '"') == 1,
        "Bank include",
    )
    groups = bank(name)
    require(
        {k: len(v) for k, v in groups.items()} == EXPECTED and raw.count("S08_AUDIO_BANK(") == len(groups),
        "Foley bank",
    )
    doc = get("foley.json")
    waves = get("soundwaves.json")
    require(
        waves["source_hash"] == sha(WORK / "foley.json") and waves["status"] == "PASS", "Mismatched UE report"
    )
    require(doc["sample_rate"] == 48000 and doc["channels"] == 1 and doc["bits"] == 16, "Master format")
    require(set(doc["banks"]) == set(groups), "Unregistered cue")
    table = REPO / "docs/game-design/audio/03-sound-registry.csv"
    with table.open(encoding="utf-8-sig", newline="") as f:
        entries = [r for r in csv.DictReader(f) if r["id"] in groups]
    require(len(entries) == len(groups), "Unregistered row")
    cue_sheet = {row["id"]: row for row in entries}
    records = {}
    for code, paths in groups.items():
        details = doc["banks"][code]
        row = cue_sheet[code]
        require(
            int(row["variations"]) == len(paths)
            and row["source_plan"] == "local-synthesis"
            and row["status"] == "in-game",
            code,
        )
        for ordinal, (item, path) in enumerate(zip(details["waves"], paths, strict=True), 1):
            k = "SW_" + code.replace("-", "_") + f"_{ordinal:02d}"
            asset = UE_ROOT + "/Audio/" + k
            require(
                item["name"] == k
                and item["asset"] == asset
                and path == asset + "." + k
                and row["file"] == asset[:-2] + "*"
                and int(row["duration_ms"]) * 48 == item["samples"],
                "Sound path " + k,
            )
            sound = waves["soundwaves"][k]
            require(
                sound["peak_error_lsb"] <= 1
                and sound["loading"] == "ForceInline"
                and sound["compression"] == "PCM"
                and sound["source"] == item["pcm_sha256"]
                and item["samples"] == sound["samples"]
                and sound["package_sha256"] == sha(CONTENT / (asset[6:] + ".uasset")),
                k + " PCM match",
            )
            require(
                abs(details["target_lufs"] - item["momentary_lufs"]) <= 1 and item["true_peak_dbtp"] <= -1.35,
                k + " level",
            )
            if details["event"] == "lunge":
                require(130 < item["peak_window_ms"] < 249, "Lunge peak outside hand acceleration")
            records[k] = (code, item)
    require(
        len(records)
        == len({v["source"] for v in waves["soundwaves"].values()})
        == len({v["export"] for v in waves["soundwaves"].values()})
        == 27,
        "Duplicate PCM",
    )
    preview = PACK / "bruce_lee_foley.wav"
    require(sha(preview) == doc["preview"]["sha256"], "Preview digest")
    with wave.open(str(preview), "rb") as wav:
        require(wav.getparams()[:3] == (1, 2, 48000), "Review format")
        require([s["name"] for s in doc["preview"]["sequence"]] == list(records), "Review order")
        for s in doc["preview"]["sequence"]:
            k = s["name"]
            wav.setpos(s["start_sample"])
            content = wav.readframes(records[k][1]["samples"])
            require(hashlib.sha256(content).hexdigest() == records[k][1]["pcm_sha256"], k + " reel mismatch")
    vo, music = retained_audio()
    print(len(records), "individual effects,", len(vo), "ElevenLabs takes,", len(music), "music stings")
    return records


def audit_meshes():
    cfg = published_board()
    registry = read(GAME / "Config/Heroes/S08HeroesV2.json")
    (row,) = [r for r in registry["fighters"] if r["key"] == "BruceLee"]
    require(
        cfg == row["modular"]
        and row["hitType"] == "CLAW"
        and row["audioKey"] == "BRUCELEE"
        and row["budgetUU"] == SPEC["budgetUU"] == 87.999,
        "Inactive game meshes",
    )
    require(cfg["clips"] == get("modular.json")["clips"] and cfg["lungeContactFrame"] == 7, "Replaced motion")
    stages = set(
        re.findall(
            r'^\+DirectoriesToAlwaysCook=\(Path="/Game/Experiments/BruceLeeModular/(.*?)"\)',
            (GAME / "Config/DefaultGame.ini").read_text(encoding="utf8"),
            re.M,
        )
    )
    require(stages == {"Animations", "Audio", "Board", "Materials", "Textures"}, "Cook directories")
    original = get("ue5_qa_audit.json")
    require(
        original["status"] == "PASS" and original["p0"] == 0 and original["missing"] == 0, "Studio status"
    )
    items = studio_inventory(HERO)
    require(
        {p.relative_to(HERO).as_posix() for p in items} == set(original["package_sha256"])
        and len(items) == 130,
        "Studio file count",
    )
    for f in items:
        require(sha(f) == original["package_sha256"][f.relative_to(HERO).as_posix()], str(f))
    result = get("board_unreal.json")
    require(
        result["optional_dragon_wraps"]
        == result["skins"]["enter_the_dragon"]["visible_triangles"]
        + result["meshes"]["WristWraps"]["triangles"]
        <= 80000,
        "Wrapped Dragon cost including base",
    )
    poses = get("board_bench.json")
    require(
        poses["status"] == "PASS"
        and poses["board_unreal_sha256"] == sha(WORK / "board_unreal.json")
        and poses["modular_sha256"] == sha(WORK / "board_runtime.json")
        and set(poses["skins"]) == set(SKINS),
        "Stale board snapshots",
    )
    require(
        set(result["meshes"]) == set(MESHES_GAME)
        and all(v["path"].startswith(BOARD + "/") for v in result["meshes"].values()),
        "High poly fallback",
    )
    for k in CLIPS:
        clip = result["clips"][k]
        intervals = SPEC["animation_library"]["clips"][k]["frames"]
        require(
            clip["rate"] == 24
            and clip["frames"] == intervals
            and all(
                r["poses"] == intervals * 4 + 1
                and r["max_joint_error_mm"] < 1
                and r["max_anchor_shift_mm"] <= 0.25
                for r in clip["playback"].values()
            ),
            "Game motion " + k,
        )
    for s, run in poses["skins"].items():
        require(
            run["skin"] == s
            and run["parts"] == 8
            and not run["props"]
            and set(run["poses"]) == set(CLIPS)
            and abs(run["scale"] - result["scale"]) < 0.0001
            and run["poses"]["LungeAttack"]["frame"] == 7,
            "Editor game view " + s,
        )
    compare = read(PACK / "comparison.json")
    require(
        sha(PACK / "comparison.png") == compare["comparison_sha256"]
        and sha(PACK / "poses.png") == compare["poses_sha256"],
        "Comparison sheets",
    )
    high = totals(triangle_budget(get("blend_qa_audit.json")["meshes"]))
    old_poses = get("bench_runtime.json")["skins"]
    for key, counts in result["skins"].items():
        row = compare["outfits"][key]
        before = high[key]["visible_triangles"]
        after = counts["visible_triangles"]
        require(
            row["before"] == before
            and row["after"] == after
            and row["decrease_percent"] == round((1 - after / before) * 100, 2)
            and row["original_png"] == old_poses[key]["poses"][row["pose"]]["sha256"]
            and row["board_png"] == poses["skins"][key]["poses"][row["pose"]]["sha256"],
            key + " comparison",
        )
        print(key, before, "->", after, "including the two-tier slate")
    return result


def validate_packaged(matches, records):
    package = read(PACK / "package.json")
    fields = read(PACK / "windows.json")
    dialogue = read(PACK / "dialogue.json")
    mix = read(PACK / "mixer.json")
    tests = read(PACK / "regression.json")
    for doc in (package, fields, dialogue, mix, tests):
        require(
            doc["status"] == "PASS" and doc["hero"] == "BruceLee" and doc["build"] == package["build"],
            "Build identity",
        )
    require(
        set(package["build"]) == {"source", "executable", "container"}
        and all(re.fullmatch("[0-9a-fA-F]{64}", s) for s in package["build"].values()),
        "Build hashes",
    )
    require(
        len(tests["successes"]) >= 52
        and len(set(tests["successes"])) == len(tests["successes"])
        and not tests["failed"]
        and not tests["skipped"]
        and not tests["warnings"]
        and {"Unmatched.S08.Audio.BruceLee.Bank", "Unmatched.S08.Audio.BruceLee.Cards"}
        <= set(tests["successes"]),
        "Automation regression",
    )
    require(
        not package["authoring_maps"]
        and not package["authoring_meshes"]
        and package["modular_sha256"] == matches["runtime_sha256"],
        "Cooked registry",
    )
    groups = package["groups"]
    expected = dict(
        board=10,
        rig=1,
        animations=7,
        materials=44,
        textures=64,
        audio=27,
        lines=42,
        lines_bulk=42,
        stings=3,
        stings_bulk=3,
    )
    require(
        "audio_bulk" not in groups
        and groups["audio"]["inline_pcm_sha256"]
        == packed({k: meta["pcm_sha256"] for k, (_, meta) in records.items()}),
        "Cooked PCM identity",
    )
    for k, n in expected.items():
        group = groups[k]
        require(
            group["count"] == n
            and group["bytes"] >= group["compressed_bytes"] > 0
            and re.fullmatch("[0-9a-f]{64}", group["digest"]),
            "IoStore group " + k,
        )
    require(
        fields["sheet"] == sha(PACK / "fields.png")
        and fields["board_sha256"] == sha(WORK / "board_unreal.json"),
        "Windows images",
    )
    require(
        set(fields["maps"]) == {"Marmoreal", "Sarpedon"}
        and fields["render_reference"] == read(REPO / "docs/art-pipeline/render-reference.json")["requires"],
        "Map settings",
    )
    images = set()
    for arena, runs in fields["maps"].items():
        require(set(runs) == set(SKINS), arena)
        for skin, run in runs.items():
            require(
                run["reference_frames"] == 14
                and run["skin"] == skin
                and run["actor"] == "f-1-hero"
                and 14 <= run["capsule_radius_uu"] <= 22
                and run["parts"] == 8
                and not run["props"]
                and abs(run["scale"] - matches["scale"]) < 0.0001
                and set(run["views"]) == {"K1", "K2x5"},
                arena + " " + skin,
            )
            for view, shots in run["views"].items():
                require(set(shots) == set(CLIPS) and shots["LungeAttack"]["frame"] == 7, "Pose list")
                for key, v in shots.items():
                    x, y, w, h = v["actor_rect_px"]
                    require(
                        abs(v["root_delta_uu"]) < 0.01
                        and abs(v["time"] - v["frame"] / 24) < 0.001
                        and abs(matches["clips"][key]["duration"] - v["duration"]) < 0.001
                        and v["screenshot"].startswith("bench-" + view + "-")
                        and 0 <= x < x + w <= 1920
                        and 0 <= y < y + h <= 1080,
                        key + " pose",
                    )
                    images.add(v["sha256"])
    require(fields["frames"] == len(images) == 84, "Frame count")
    require(
        mix["reference_sha256"] == sha(PACK / "bruce_lee_foley.wav")
        and mix["mix_sha256"] == sha(PACK / "board_mix.wav")
        and mix["maximum_peak_dbtp"] < 0
        and mix["test"] == "Unmatched.S08.Audio.BruceLee.Mixer.Playback",
        "Submix",
    )
    require(
        {v["name"] for v in mix["events"]} == set(records) and len(mix["events"]) == 27, "Every effect played"
    )
    proof = mix["timing"]
    delays = [
        round(
            1000 * (v["offset_samples"] / mix["onsets_rate"] - v["cue_time"])
            - (450 if v["event"] == "inch" else 0),
            3,
        )
        for v in mix["events"]
    ]
    require(
        delays == proof["relative_onsets_ms"]
        and not proof["buffer_underruns"]
        and round(max(delays) - min(delays), 3) == proof["peak_to_peak_ms"] <= 55
        and round(statistics.pstdev(delays), 3) == proof["population_sd_ms"],
        "Transient playback jitter",
    )
    # This A/B run predates the next roster build. Its two captures share a
    # binary, but their timestamps must never be compared to the new capture.
    comparison = read(PACK / "timing_comparison.json")
    require(
        comparison["hero"] == "BruceLee"
        and comparison["reference_sha256"] == mix["reference_sha256"]
        and len(comparison["sequence"]) == len(records)
        and set(comparison["sequence"]) == set(records)
        and comparison["streaming"]["container"] != comparison["inline"]["container"]
        and not comparison["inline"]["buffer_underruns"],
        "A/B cue or package identity",
    )
    for mode in ("streaming", "inline"):
        trial = comparison[mode]
        times = trial["relative_onsets_ms"]
        require(
            len(times) == len(records)
            and round(statistics.pstdev(times), 3) == trial["population_sd_ms"]
            and round(max(times) - min(times), 3) == trial["peak_to_peak_ms"],
            "A/B playback timing " + mode,
        )
    with wave.open(str(PACK / "board_mix.wav"), "rb") as wav:
        require(wav.getparams()[:3] == (2, 2, mix["mix_rate"]), "Recording format")
        end = wav.getnframes() * mix["onsets_rate"] / mix["mix_rate"]
    last = 0
    for v in mix["events"]:
        bank, meta = records[v["name"]]
        require(
            bank == v["bank"]
            and abs(v["dispatch_ms"]) <= 55
            and last < v["offset_samples"] <= end - meta["samples"]
            and min(v["channel_gains"]) > 0.2 * v["gain"],
            v["name"],
        )
        last = v["offset_samples"]
        score = v["correlation"]
        if v["event"] in {"jkd", "water"}:
            layer = v["overlap"]
            require(
                score > 2 * v["runner_up"] and min(layer["isolated_impact"], layer["combined"]) >= 0.9,
                "Impact masking",
            )
            score = layer["isolated_card"]
        require(score >= 0.8 and v["runner_up"] < 0.7, "Wave evidence " + v["name"])
    vo, stings = retained_audio()
    score = read(PACK / "stings.json")
    require(
        score["preview_sha256"] == sha(PACK / "stings.wav")
        and [c["key"] for c in score["clips"]] == ["SELECT", "WIN", "LOSE"],
        "Sting selection",
    )
    require({Path(path).name for path in stings} == {c["name"] for c in score["clips"]}, "Music assets")
    with wave.open(str(PACK / "stings.wav"), "rb") as wav:
        require(wav.getparams()[:3] == (2, 2, 48000), "Sting sampler format")
        for c in score["clips"]:
            require(sha(CONTENT / ("Audio/Stings/" + c["name"] + ".uasset")) == c["source"], c["name"])
            wav.setpos(c["start"])
            require(hashlib.sha256(wav.readframes(c["frames"])).hexdigest() == c["pcm_sha256"], c["name"])
    script = dialogue_script()
    take_ids = set(script)
    require(
        take_ids == set(dialogue["lines"])
        and len(take_ids) == 42
        and dialogue["test"] == "Unmatched.S08.Audio.BruceLee.Mixer.Dialogue"
        and dialogue["preview_sha256"] == sha(PACK / "dialogue.wav")
        and set(dialogue["runs"]) == {"en", "ru"},
        "Voice evidence",
    )
    for r in dialogue["runs"].values():
        require(
            r["caption_count"] == 38 and r["maximum_peak_dbtp"] < 0 and not r["driver_buffer_notices"],
            "Dialogue captions, peak level or audio buffer underrun",
        )
    origins = {Path(path).name: sha(CONTENT / (path[6:] + ".uasset")) for path in vo}
    require(
        len(origins) == 42 and len({s["wave"] for s in dialogue["lines"].values()}) == 42,
        "Dialogue inventory",
    )
    spoken = 0
    last = 0
    with wave.open(str(PACK / "dialogue.wav"), "rb") as wav:
        require(wav.getparams()[:3] == (1, 2, 48000) and dialogue["sample_rate"] == 48000, "Dialogue format")
        for k, item in dialogue["lines"].items():
            require(all(item[key] == value for key, value in script[k].items()), k + " subtitle changed")
            require(origins[item["wave"]] == item["source"] and bool(item["ru"]) == bool(item["en"]), k)
            require(
                last <= item["start"]
                and item["frames"] > 0
                and item["start"] + item["frames"] <= wav.getnframes(),
                k + " order",
            )
            last = item["start"] + item["frames"]
            spoken += bool(item["ru"])
            for rec in [item, item["en_test"]]:
                require(
                    rec["corr"] >= 0.85 and rec["other"] < 0.75 and 0.12 < rec["gain"] < 1.5,
                    k + " voice correlation",
                )
    require(spoken == 38, "Voice captions")
    print(
        len(tests["successes"]),
        "editor tests, 84 Windows frames, 27 live effects, 42 voice takes in both UI languages",
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--packaged", action="store_true", help="Require the released Windows Development evidence"
    )
    args = parser.parse_args()
    matches = audit_meshes()
    records = audit_audio()
    if args.packaged:
        from listening_index import update

        validate_packaged(matches, records)
        update(check=True)
    print("Bruce Lee match assets PASS")


if __name__ == "__main__":
    main()
