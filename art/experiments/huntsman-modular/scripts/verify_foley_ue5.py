"""Read back the real SoundWaves in a new UE process. Does not import or save any asset."""

from pathlib import Path
import json
import unreal as ue

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "export/audio/readback"


def inspect_wave(package):
    wave = ue.EditorAssetLibrary.load_asset(package)
    if not isinstance(wave, ue.SoundWave) or wave.get_editor_property("looping"):
        raise ValueError(package)
    output = OUT / (wave.get_name() + ".wav")
    task = ue.AssetExportTask()
    task.object = wave
    task.filename = str(output)
    task.automated = True
    task.prompt = False
    task.replace_identical = True
    task.write_empty_files = False
    if not ue.Exporter.run_asset_export_task(task) or not output.stat().st_size:
        raise RuntimeError(f"Cannot export {package}: {task.errors}")
    return {"package": package, "seconds": wave.get_editor_property("duration"), "file": output.name}


def main():
    OUT.mkdir(exist_ok=True, parents=True)
    banks = {
        "Combat/SW_CMB_LUNGE_HUNTSMAN": 3,
        "Combat/SW_CMB_HIT_HUNTSMAN": 3,
        "Combat/SW_CMB_BLOCK_HUNTSMAN": 2,
        "Death/SW_DTH_HUNTSMAN": 2,
        "Board/SW_BRD_STEP": 4,
        "Combat/SW_CMB_HIT_BLADE": 1,
        "Death/SW_DTH_DISSOLVE": 1,
    }
    export = [inspect_wave(f"/Game/Audio/{base}_{i:02d}") for base, n in banks.items() for i in range(1, n + 1)]
    (OUT / "waves.json").write_text(json.dumps(export, indent=2) + "\n", encoding="utf-8")
    ue.log(f"[Huntsman] Read back {len(export)} non-looping SoundWaves")


if __name__ == "__main__":
    main()
