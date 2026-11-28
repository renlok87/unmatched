"""Synthesize original one-shot cues for Jekyll/Hyde and Yennenga."""

import argparse
import json
from pathlib import Path

import numpy as np

from cobble_and_fog_stings import SETTINGS, render
from loop import lufs, write_wav
from sketch import SR, freq, midi, tone


SCORES = {
    "DRJEKYLL": {
        "notes": ("Eb4", "B3", "D4", "G3", "C4"), "bass": "C2",
        "harmonics": [1.0, .38, .24, .06, .12], "attack": .055, "decay": 1.15,
    },
    "YENNENGA": {
        "notes": ("G4", "Bb4", "D5", "F5", "G5"), "bass": "G2",
        "harmonics": [1.0, .31, .22, .23, .08, .05], "attack": .035, "decay": .8,
    },
}


def fallen_archer():
    seconds = 1.55
    stereo = np.zeros((2, round(seconds * SR)))
    for start, note, gain, pan, decay in ((0, "G3", .6, -.18, 6), (.12, "D4", .48, .2, 4), (.30, "Bb3", .36, 0, 3)):
        sample = tone(freq(midi(note)), .42, [1, .28, .12, .2], adsr=(.012, .04, .42, .45), decay=decay)
        offset = round(start * SR)
        stereo[:, offset:offset + len(sample)] += np.array([[1 - pan], [1 + pan]]) * gain * sample
    stats = lufs(stereo, SR)
    stereo *= 10 ** (min(-18 - stats["I"], -1 - stats["TP"]) / 20)
    return stereo, seconds, lufs(stereo, SR)


def main(out):
    out.mkdir(parents=True, exist_ok=True)
    manifest, report = [], {}

    def save(bank, sample, seconds, loudness):
        asset = "SW_" + bank.replace("-", "_")
        source = out / f"{asset}.wav"
        write_wav(source, sample, SR, 16)
        manifest.append({"src": source.resolve().as_posix(), "dest": "/Game/Audio/Stings", "name": asset})
        report[bank] = {"seconds": seconds, **loudness}

    for key, score in SCORES.items():
        for event, settings in SETTINGS.items():
            sample, loudness = render(score, event)
            save(f"STG-{event}-{key}", sample, settings[0], loudness)
    save("STG-SIDEKICK-DOWN-YENNENGA", *fallen_archer())
    (out / "import-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    (out / "sting-measurements.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    main(parser.parse_args().output)
