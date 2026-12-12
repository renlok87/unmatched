"""Import the new one-shots or re-export their PCM from clean UE 5.9 packages."""

import array
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import wave

import unreal as ue

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ensemble import ROOT, UE_ROOT

TARGET = UE_ROOT + "/Audio"
CODE = ROOT.parents[2] / "unreal/Unmatched/Source/Unmatched/S08"
CONTENT = CODE.parents[2] / "Content"
ASSETS = ue.EditorAssetLibrary
TAG = "BruceLeeSourcePCM"
REPORT = ROOT / "work/foley.json"
OUT = ROOT / "work/soundwaves.json"


def check(value, message):
    if not value:
        raise RuntimeError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def sources():
    report = json.loads(REPORT.read_bytes())
    check(
        report["hero"] == "BruceLee"
        and report["channels"] == 1
        and report["bits"] == 16
        and report["sample_rate"] == 48000,
        "Wrong cue sheet",
    )
    bank = (CODE / "S08BruceLeeAudioBankData.inl").read_text(encoding="utf8")
    check(
        (CODE / "S08AudioBank.cpp")
        .read_text(encoding="utf8")
        .count('#include "S08BruceLeeAudioBankData.inl"')
        == 1,
        "Bank inclusion",
    )
    items = {}
    for key, group in report["banks"].items():
        paths = []
        for i, item in enumerate(group["waves"], 1):
            name = "SW_" + key.replace("-", "_") + f"_{i:02d}"
            check(
                name == item["name"] and item["asset"] == TARGET + "/" + name and "BRUCELEE" in name,
                "Foreign cue path",
            )
            paths.append(item["asset"] + "." + name)
            items[name] = item
        check(bank.count(f'S08_AUDIO_BANK(TEXT("{key}"), TEXT("{"|".join(paths)}"))') == 1, key)
    check(len(items) == len({i["pcm_sha256"] for i in items.values()}) == 27, "Foley cue count")
    sampler = ROOT / "gameplay/bruce_lee_foley.wav"
    check(sha(sampler.read_bytes()) == report["preview"]["sha256"], "Review reel changed")
    samples = {}
    with wave.open(str(sampler), "rb") as f:
        check(f.getparams()[:3] == (1, 2, 48000), "Wrong review encoding")
        for cue in report["preview"]["sequence"]:
            name = cue["name"]
            f.setpos(cue["start_sample"])
            sample = f.readframes(items[name]["samples"])
            check(sha(sample) == items[name]["pcm_sha256"], name + " source mismatch")
            samples[name] = sample
    check(samples.keys() == items.keys(), "Cue sheet incomplete")
    return items, samples


def import_new(items, samples):
    tasks = {}
    folder = ROOT / "export/foley"
    folder.mkdir(exist_ok=True, parents=True)
    for name, meta in items.items():
        src = folder / (name + ".wav")
        if not src.is_file():
            with wave.open(str(src), "wb") as f:
                f.setparams((1, 2, 48000, 0, "NONE", "not compressed"))
                f.writeframes(samples[name])
        check(sha(src.read_bytes()) == meta["wav_sha256"], "Stale WAV " + name)
        if ASSETS.does_asset_exist(meta["asset"]):
            old = ue.load_asset(meta["asset"])
            check(
                isinstance(old, ue.SoundWave) and ASSETS.get_metadata_tag(old, TAG), "Unowned asset " + name
            )
            if ASSETS.get_metadata_tag(old, TAG) == meta["pcm_sha256"]:
                continue
        task = ue.AssetImportTask()
        task.filename = str(src)
        task.destination_name = name
        task.destination_path = TARGET
        task.automated = True
        task.replace_existing = True
        task.save = False
        tasks[name] = task
    if not tasks:
        return
    ue.AssetToolsHelpers.get_asset_tools().import_asset_tasks(list(tasks.values()))
    for name, task in tasks.items():
        sound = ue.load_asset(items[name]["asset"])
        check(isinstance(sound, ue.SoundWave) and sound in task.get_objects(), "Wrong import " + name)
        sound.set_editor_property("looping", False)
        ASSETS.set_metadata_tag(sound, TAG, items[name]["pcm_sha256"])
        check(ASSETS.save_loaded_asset(sound, only_if_is_dirty=False), "Save failed " + name)


def checked_sound(asset):
    sound = ue.load_asset(asset)
    check(
        isinstance(sound, ue.SoundWave)
        and not sound.get_editor_property("looping")
        and sound.get_editor_property("duration") > 0,
        "One-shot expected " + asset,
    )
    return sound


def resident(sound):
    return (
        sound.get_sound_asset_compression_type() == ue.SoundAssetCompressionType.PCM
        and sound.get_editor_property("loading_behavior") == ue.SoundWaveLoadingBehavior.FORCE_INLINE
    )


def prepare_transients(items):
    # Keep the short attacks out of the asynchronous stream cache. The match
    # already preloads these clips, and releases them together when it ends.
    for item in items.values():
        sound = checked_sound(item["asset"])
        check(ASSETS.get_metadata_tag(sound, TAG) == item["pcm_sha256"], "Unexpected wave owner")
        if resident(sound):
            continue
        sound.set_sound_asset_compression_type(ue.SoundAssetCompressionType.PCM)
        sound.set_editor_property("loading_behavior", ue.SoundWaveLoadingBehavior.FORCE_INLINE)
        check(resident(sound) and ASSETS.save_loaded_asset(sound, only_if_is_dirty=False), item["name"])


def verify_pcm(name, item, source, temp):
    sound = checked_sound(item["asset"])
    check(resident(sound), "Expected inline PCM " + name)
    check(
        abs(sound.get_editor_property("duration") - item["samples"] / 48000) < 0.0001,
        "Wrong duration " + name,
    )
    check(ASSETS.get_metadata_tag(sound, TAG) == item["pcm_sha256"], "Stale PCM tag " + name)
    out = temp / (name + ".wav")
    job = ue.AssetExportTask()
    job.object = sound
    job.filename = str(out)
    job.automated = True
    job.prompt = False
    job.replace_identical = False
    check(ue.Exporter.run_asset_export_task(job), "Cannot export PCM " + name)
    with wave.open(str(out), "rb") as f:
        check(f.getparams()[:4] == (1, 2, 48000, item["samples"]), name + " format")
        decoded = f.readframes(item["samples"])
    original = array.array("h", source)
    actual = array.array("h", decoded)
    # The engine's float->PCM16 writer can re-scale positive and negative
    # samples by 32767/32768. Accept just those two exact conversions.
    if actual != original:
        mapped = array.array("f", (s * (32767 / 32768) for s in original))
        check(array.array("h", map(round, mapped)) == actual, "PCM differs from source " + name)
    return {
        "samples": len(actual),
        "peak_error_lsb": max(abs(a - b) for a, b in zip(original, actual)),
        "compression": "PCM",
        "loading": "ForceInline",
        "source": sha(source),
        "export": sha(decoded),
        "package_sha256": sha((CONTENT / (item["asset"][6:] + ".uasset")).read_bytes()),
    }


def verify_existing():
    groups = {}
    for table, expr, count in (
        ("S08AudioBankData", r"VO-BRUCELEE-.+", 42),
        ("S08StageMagicAudioBankData", r"STG-(?:SELECT|WIN|LOSE)-BRUCELEE", 3),
    ):
        text = (CODE / (table + ".inl")).read_text(encoding="utf8")
        waves = {
            path
            for key, paths in re.findall(r'S08_AUDIO_BANK\(TEXT\("([^"]+)"\), TEXT\("([^"]+)"\)\)', text)
            if re.fullmatch(expr, key)
            for path in paths.split("|")
        }
        check(len(waves) == count, "Existing lines missing")
        for path in sorted(waves):
            checked_sound(path)
        groups[table] = len(waves)
    return groups


def main():
    items, samples = sources()
    mode = os.environ.get("BRUCE_BOARD_MODE", "check")
    if mode == "import":
        import_new(items, samples)
        prepare_transients(items)
    check(mode in {"import", "check"}, "Unsupported audio mode")
    folder = CONTENT / TARGET[6:]
    check(
        {p.name for p in folder.iterdir()} == {name + ".uasset" for name in items}, "Unexpected sound assets"
    )
    scratch = ROOT / "scratch"
    scratch.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=scratch) as temp:
        verified = {name: verify_pcm(name, item, samples[name], Path(temp)) for name, item in items.items()}
    check(len({v["export"] for v in verified.values()}) == len(verified), "Duplicate engine PCM")
    preserved = verify_existing()
    if mode == "check":
        data = {
            "hero": "BruceLee",
            "status": "PASS",
            "engine": ue.SystemLibrary.get_engine_version(),
            "source_hash": sha(REPORT.read_bytes()),
            "original_banks": preserved,
            "soundwaves": verified,
        }
        OUT.write_text(json.dumps(data, indent=2) + "\n", encoding="utf8", newline="\n")
    ue.log(
        "Bruce Lee Foley "
        + mode
        + " verified "
        + str(len(verified))
        + " one-shots, preserved "
        + str(preserved)
    )


if __name__ == "__main__":
    main()
