"""UE Python, read only. Recover the pre-cook PCM for comparing actual mixer recordings."""

import json
import os
from pathlib import Path
import sys
import wave

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from match_manifest import ROOT, CONTENT, require, sha
from verify_match import bank, retained_audio


def main():
    folder = Path(os.getenv("BRUCE_MIX_REFERENCES", ROOT / "scratch/mix-references"))
    voices, stings = retained_audio()
    # CUE-010 plays a shared slam alongside the character's card Foley.
    # Its two sources are needed only here, for measuring the overlap.
    table = bank("S08AudioBankData.inl")
    slam = {p.partition(".")[0] for p in table["CMB-SLAM"]}
    require(len(slam) == 2 and len(voices) == 42, "Missing source audio")
    folder.mkdir(parents=True, exist_ok=False)
    results = {}
    for path in sorted(voices | slam | stings):
        name = path.rsplit("/", 1)[1]
        before = sha(CONTENT / (path[6:] + ".uasset"))
        sound = unreal.load_asset(path)
        require(isinstance(sound, unreal.SoundWave), path)
        dest = folder / (name + ".wav")
        task = unreal.AssetExportTask()
        task.object = sound
        task.filename = str(dest)
        task.automated = True
        task.prompt = False
        task.replace_identical = False
        require(unreal.Exporter.run_asset_export_task(task), name)
        with wave.open(str(dest), "rb") as wav:
            require(
                wav.getsampwidth() == 2
                and wav.getnchannels() in (1, 2)
                and abs(wav.getnframes() / wav.getframerate() - sound.get_editor_property("duration"))
                < 0.001,
                name,
            )
            results[name] = dict(
                path=path, source=before, wave=sha(dest), samples=wav.getnframes(), rate=wav.getframerate()
            )
        require(before == sha(CONTENT / (path[6:] + ".uasset")), path + " was modified")
    require(len({item["wave"] for item in results.values()}) == 47, "Duplicate reference")
    (folder / "reference.json").write_text(
        json.dumps(results, indent=2) + "\n", encoding="utf8", newline="\n"
    )
    unreal.log("Bruce Lee PASS 42 dialogue, 3 stings and 2 shared slam references")


if __name__ == "__main__":
    main()
