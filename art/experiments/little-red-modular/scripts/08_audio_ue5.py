"""Standalone audio refresh and PCM export. Run in the editor before step 07.

Use the local ElevenLabs masters and the registered package paths. Leave the
model, showcase level, original 42 voice assets and other heroes read-only.
"""

from pathlib import Path
import hashlib
import json
import re
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
from red_output import write_text
from red_soundwave import BANK, ROOT, VOICE_DEST, import_sounds, unpack


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run():
    if not u.SystemLibrary.get_engine_version().startswith("5.9."):
        raise ValueError("Use UE 5.9")
    work = ROOT / "work"
    content = ROOT.parents[2] / "unreal/Unmatched/Content"
    complete = json.loads((ROOT / "audio/performance.json").read_bytes())
    # Only explicit, checked-in names are eligible for refresh.
    allowed = {s["package"] for s in complete["takes"]}
    voices = {}
    for key, group in re.findall(
        r'S08_AUDIO_BANK\(TEXT\("([^"]+)"\), TEXT\("([^"]+)"\)\)', BANK.read_text(encoding="utf-8-sig")
    ):
        if not key.startswith("VO-LITTLERED-"):
            continue
        for obj in group.split("|"):
            package, name = obj.split(".")
            if (
                not re.fullmatch(r"SW_VO_LITTLERED_[A-Z0-9_]+_\d\d", name)
                or package != f"{VOICE_DEST}/{name}"
                or name in voices
            ):
                raise ValueError(("Not a unique Red line", obj))
            voices[name] = package
    if len(voices) != 75 or len(allowed) != 66 or len(allowed & set(voices.values())) != 33:
        raise ValueError("Missing action or line")
    legacy = {s for s in voices.values() if s not in allowed}

    def hashes(keys):
        return {k: digest(content / (k.removeprefix("/Game/") + ".uasset")) for k in sorted(keys)}

    before = hashes(legacy)
    imported = import_sounds()
    if imported["status"] != "PASS" or len(imported["roundtrip_pcm_sha256"]) != 66:
        raise ValueError("Failed round trip")
    folder = ROOT / "scratch/voice-reference"
    folder.mkdir(parents=True, exist_ok=True)
    data = {}
    for name, path in voices.items():
        sound = u.load_asset(path)
        if not isinstance(sound, u.SoundWave) or sound.get_editor_property("looping"):
            raise ValueError(name)
        dest = folder / (name + ".wav")
        task = u.AssetExportTask()
        task.object = sound
        task.filename = str(dest)
        task.automated = True
        task.prompt = False
        task.replace_identical = True
        if not u.Exporter.run_asset_export_task(task):
            raise RuntimeError("Missing voice export " + name)
        pcm = unpack(dest)
        sha = hashlib.sha256(pcm).hexdigest()
        if not pcm or abs(len(pcm) / 96000 - sound.get_editor_property("duration")) > 0.0001:
            raise ValueError("Invalid voice " + name)
        if path in allowed and sha != imported["roundtrip_pcm_sha256"][name]:
            raise ValueError("Changed voice " + name)
        data[name] = dict(pcm_sha256=sha, samples=len(pcm) // 2)
    if before != hashes(legacy) or len({t["pcm_sha256"] for t in data.values()}) != 75:
        raise ValueError("Original recording changed or duplicate detected")
    audit = work / "ue5_import_audit.json"
    current = json.loads(audit.read_bytes())
    current["audio"] = imported
    proof = dict(
        status="PASS",
        updated=hashes(allowed),
        preserved=before,
        voice_reference=data,
        rate=48000,
        manifest_sha256=hashlib.sha256(
            (ROOT / "audio/performance.json").read_bytes().replace(b"\r\n", b"\n")
        ).hexdigest(),
    )
    write_text(
        work / "performance_import.json", json.dumps(proof, indent=2) + "\n", encoding="utf8", newline="\n"
    )
    write_text(
        audit, json.dumps(current, indent=2, ensure_ascii=False) + "\n", encoding="utf8", newline="\n"
    )
    u.log("LITTLERED-IMPORT PASS 33 effects, 33 new takes, 42 existing voices preserved")


if __name__ == "__main__":
    run()
