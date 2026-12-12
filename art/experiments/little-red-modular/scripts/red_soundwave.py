"""Import and round-trip the dedicated SoundWaves in the local UE content tree."""

from array import array
import hashlib
import json
import re
import wave

import unreal as u
from red_design import ROOT, UE

DEST = UE + "/Audio"
SRC = ROOT / "export/audio"
BANK = ROOT.parents[2] / "unreal/Unmatched/Source/Unmatched/S08/S08AudioBankData.inl"
VOICE_DEST = "/Game/Audio/VO/LittleRed"
COUNTS = {
    "BRD-STEP-LITTLERED": 5,
    "CMB-LUNGE-LITTLERED": 3,
    "CMB-HIT-LITTLERED": 3,
    "CMB-BLOCK-LITTLERED": 2,
    "DTH-LITTLERED": 2,
    "FX-LITTLERED-BASKET": 3,
    "FX-LITTLERED-IDLE": 2,
    "CMB-REACT-LITTLERED": 3,
    "FX-LITTLERED-VICTORY": 2,
    "FX-LITTLERED-DEFEAT": 2,
    "FX-LITTLERED-CARD-BASKET": 2,
    "FX-LITTLERED-CARD-EYES": 2,
    "FX-LITTLERED-SCHEME": 2,
}
SFX_COUNT = sum(COUNTS.values())
NEW_VO_COUNT = 33
VOICE_COUNT = 42 + NEW_VO_COUNT


def packet():
    report = json.loads((ROOT / "work/foley.json").read_bytes())
    if report["ue_dest"] != DEST or report["external_samples"] != SFX_COUNT or report["rate_hz"] != 48000:
        raise ValueError("Incorrect Foley source")
    bank = (BANK.parent / "S08LittleRedAudioBankData.inl").read_text(encoding="utf-8")
    includes = (BANK.parent / "S08AudioBank.cpp").read_text(encoding="utf-8")
    if includes.count('#include "S08LittleRedAudioBankData.inl"') != 1:
        raise ValueError("Little Red Foley is not registered exactly once")
    rows = {}
    for key, n in COUNTS.items():
        group = report["banks"][key]
        if len(group) != n:
            raise ValueError(key)
        paths = []
        for j, meta in enumerate(group, 1):
            name = f"SW_{key.replace('-', '_')}_{j:02d}"
            path = SRC / f"{key}_{j:02d}.wav"
            if name != meta["name"] or hashlib.sha256(path.read_bytes()).hexdigest() != meta["sha256"]:
                raise ValueError(name)
            rows[name] = (path, meta)
            paths.append(f"{DEST}/{name}.{name}")
        token = f'S08_AUDIO_BANK(TEXT("{key}"), TEXT("{"|".join(paths)}"))'
        if bank.count(token) != 1 or bank.count(f'S08_AUDIO_BANK(TEXT("{key}"),') != 1:
            raise ValueError(f"Missing or conflicting registered bank: {key}")
    manifest = json.loads((ROOT / "audio/performance.json").read_bytes())
    for item in manifest["takes"]:
        if item["kind"] != "VO":
            continue
        name = item["name"]
        if (
            not re.fullmatch(r"SW_VO_LITTLERED_[A-Z0-9_]+_[0-9]{2}", name)
            or item["package"] != f"{VOICE_DEST}/{name}"
        ):
            raise ValueError("Voice outside the Little Red cast: " + name)
        file = ROOT / "audio/VO" / (name + ".wav")
        if hashlib.sha256(file.read_bytes()).hexdigest() != item["sha256"]:
            raise ValueError("Changed voice master: " + name)
        rows[name] = (file, item)
    if len(rows) != SFX_COUNT + NEW_VO_COUNT or len({m["sha256"] for _, m in rows.values()}) != len(rows):
        raise ValueError("Missing or duplicate wave")
    return rows


def sound_path(name):
    root = VOICE_DEST if name.startswith("SW_VO_LITTLERED_") else DEST
    return f"{root}/{name}"


def unpack(p):
    with wave.open(str(p), "rb") as f:
        if (f.getframerate(), f.getnchannels(), f.getsampwidth()) != (48000, 1, 2):
            raise ValueError(p)
        return f.readframes(f.getnframes())


def import_sounds():
    if DEST != "/Game/Experiments/LittleRedModular/Audio":
        raise ValueError(DEST)
    rows = packet()
    tasks = []
    for name, (path, meta) in rows.items():
        target = sound_path(name)
        if u.EditorAssetLibrary.does_asset_exist(target):
            old = u.load_asset(target)
            if not isinstance(old, u.SoundWave):
                raise ValueError(target)
            tag = u.EditorAssetLibrary.get_metadata_tag(old, "LittleRedSourceSHA256")
            if tag == meta["sha256"]:
                continue
            if not tag:
                raise ValueError("Refusing to replace an unowned SoundWave: " + target)
        t = u.AssetImportTask()
        for k, v in dict(
            filename=str(path),
            destination_path=target.rsplit("/", 1)[0],
            destination_name=name,
            automated=True,
            replace_existing=True,
            save=False,
        ).items():
            t.set_editor_property(k, v)
        tasks.append(t)
    if tasks:
        u.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)
        for t in tasks:
            name = t.get_editor_property("destination_name")
            sound = u.load_asset(sound_path(name))
            if not isinstance(sound, u.SoundWave) or sound not in t.get_objects():
                raise ValueError("Import failed: " + name)
            sound.set_editor_property("looping", False)
            u.EditorAssetLibrary.set_metadata_tag(sound, "LittleRedSourceSHA256", rows[name][1]["sha256"])
            if not u.EditorAssetLibrary.save_loaded_asset(sound, only_if_is_dirty=False):
                raise RuntimeError("Save failed: " + name)
    return check_sounds()


def check_sounds():
    rows = packet()
    verified = {}
    quantization = {}
    for name, (path, meta) in rows.items():
        wave_asset = u.load_asset(sound_path(name))
        if not isinstance(wave_asset, u.SoundWave) or wave_asset.get_editor_property("looping"):
            raise ValueError("Invalid one-shot: " + name)
        duration = float(wave_asset.get_editor_property("duration"))
        if abs(duration - meta["samples"] / 48000) > 0.0001:
            raise ValueError((name, duration))
        if u.EditorAssetLibrary.get_metadata_tag(wave_asset, "LittleRedSourceSHA256") != meta["sha256"]:
            raise ValueError("Stale wave " + name)
        out = ROOT / "scratch" / (name + ".wav")
        out.unlink(missing_ok=True)
        task = u.AssetExportTask()
        task.object = wave_asset
        task.filename = str(out)
        task.automated = True
        task.prompt = False
        task.replace_identical = True
        if not u.Exporter.run_asset_export_task(task):
            raise RuntimeError(f"Cannot verify PCM for {name}")
        pcm = unpack(out)
        # UE's float import scales signed PCM by 1/32768. Its WAV writer uses
        # round-to-nearest on 32767 * float32. Accept only this exact mapping
        # (or a lossless copy), never an arbitrary +/-1 sample tolerance.
        source = unpack(path)
        if not pcm or len(pcm) != len(source):
            raise ValueError("Truncated PCM: " + name)
        original = array("h", source)
        actual = array("h", pcm)
        if pcm != source:
            expected = array("h", map(round, array("f", (v * (32767 / 32768) for v in original))))
            if expected != actual:
                bad = [
                    (i, a, b, c) for i, (a, b, c) in enumerate(zip(original, expected, actual)) if b != c
                ]
                raise ValueError(("Unexpected PCM change", name, len(bad), bad[:5]))
        quantization[name] = {
            "sample_count": len(actual),
            "changed_samples": sum(a != b for a, b in zip(original, actual)),
            "max_error_lsb": max(abs(a - b) for a, b in zip(original, actual)),
        }
        verified[name] = hashlib.sha256(pcm).hexdigest()
        out.unlink()
    # The public bank for Little Red also carries her voice and four result/selection cues.
    table = BANK.read_text(encoding="utf-8")
    voices = set()
    for key, paths in re.findall(r'S08_AUDIO_BANK\(TEXT\("([^"]+)"\), TEXT\("([^"]+)"\)\)', table):
        if key.startswith("VO-LITTLERED-"):
            voices.update(paths.split("|"))
    if len(voices) != VOICE_COUNT:
        raise ValueError(f"Expected {VOICE_COUNT} Little Red lines, found {len(voices)}")
    table = (BANK.parent / "S08StageMagicAudioBankData.inl").read_text(encoding="utf-8")
    stings = {
        path
        for key, path in re.findall(r'S08_AUDIO_BANK\(TEXT\("([^"]+)"\), TEXT\("([^"]+)"\)\)', table)
        if key in {f"STG-{action}-LITTLERED" for action in ("SELECT", "WIN", "LOSE", "SIDEKICK-DOWN")}
    }
    if len(stings) != 4:
        raise ValueError("Expected four unique stings")
    for path in sorted(voices | stings):
        asset = u.load_asset(path)
        if not isinstance(asset, u.SoundWave) or not asset.get_editor_property("duration") > 0:
            raise ValueError(path)
    return {
        "wave_count": SFX_COUNT,
        "new_voice_count": NEW_VO_COUNT,
        "bank_count": len(COUNTS),
        "roundtrip_pcm_sha256": verified,
        "quantization": quantization,
        "existing_voice_lines": len(voices),
        "existing_stings": len(stings),
        "looping": False,
        "status": "PASS",
    }
