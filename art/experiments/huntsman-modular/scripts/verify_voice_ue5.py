"""Export the registered Huntsman voice clips from saved UE packages without saving or importing."""

from pathlib import Path
import hashlib
import json
import sys

import unreal as ue

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import verify_foley_ue5 as audio

BASE = HERE.parent
REPO = BASE.parents[2]
EVIDENCE = REPO / "docs/game-design/evidence/2026-12-12-huntsman-vo"
DEST = "/Game/Audio/VO/Huntsman/"


def main():
    source = json.loads((EVIDENCE / "voice-production.json").read_text(encoding="utf-8-sig"))
    packages = [c["soundWave"].split(".")[0] for c in source["clips"]]
    folder = REPO / "unreal/Unmatched/Content/Audio/VO/Huntsman"
    files = {DEST + p.stem: p for p in folder.rglob("*.uasset")}
    if set(packages) != set(files) or len(packages) != len(files) or len(files) != 24:
        raise ValueError("Unexpected Huntsman voice inventory")
    before = {k: hashlib.sha256(p.read_bytes()).hexdigest() for k, p in files.items()}
    audio.OUT = BASE / "export/audio/vo/readback"
    audio.OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    for clip, package in zip(source["clips"], packages):
        item = audio.inspect_wave(package)
        sound = ue.EditorAssetLibrary.load_asset(package)
        if sound.get_path_name() != clip["soundWave"] or abs(item["seconds"] - clip["seconds"]) > 1 / 48000:
            raise ValueError(f"Wrong path or duration for {package}")
        if (
            sound.get_editor_property("imported_sample_rate") != 48000
            or sound.get_editor_property("num_channels") != 1
        ):
            raise ValueError(f"Wrong rate or layout for {package}")
        item.update(channels=1, sample_rate=48000, asset_sha256=before[package])
        rows.append(item)
    # This is the existing call heard before the first recorded answer.
    partner = "/Game/Audio/VO/LittleRed/SW_VO_LITTLERED_TURN_START_03"
    audio.inspect_wave(partner)
    if before != {k: hashlib.sha256(p.read_bytes()).hexdigest() for k, p in files.items()}:
        raise ValueError("A voice asset changed during verification")
    (audio.OUT / "waves.json").write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
    ue.log(f"[H17 VO] Verified {len(rows)} speech and effort packages")


if __name__ == "__main__":
    main()
