"""Synthesize original game cues for Wukong, Houdini and Genie."""

import argparse
import json
from pathlib import Path

import numpy as np

from cobble_and_fog_stings import SETTINGS, render
from loop import lufs, write_wav
from sketch import SR, freq, midi, tone

SCORES = {
    "SUNWUKONG": {"notes": ("D4", "F4", "G4", "A4", "C5"), "bass": "D2",
                 "harmonics": [1, .42, .09, .18, .06], "attack": .025, "decay": 1.2},
    "HARRYHOUDINI": {"notes": ("B3", "C4", "F#4", "G4", "E4"), "bass": "E2",
                     "harmonics": [1, .28, .16, .09, .12], "attack": .03, "decay": 1.05},
    "THEGENIE": {"notes": ("A3", "Bb3", "E4", "F4", "A4"), "bass": "A2",
                 "harmonics": [1, .36, .28, .06, .11], "attack": .06, "decay": .72},
}


def sidekick_cue(notes, harmonics):
    seconds = 1.55
    stereo = np.zeros((2, round(seconds * SR)))
    for when, note, gain, pan in zip((0, .11, .30), notes, (.59, .45, .29), (-.18, .21, 0)):
        sample = tone(freq(midi(note)), .53, harmonics, adsr=(.008, .04, .35, .53), decay=4.8)
        start = round(when * SR)
        stereo[:, start:start + len(sample)] += np.array([[1 - pan], [1 + pan]]) * gain * sample
    measured = lufs(stereo, SR)
    stereo *= 10 ** (min(-18 - measured["I"], -1 - measured["TP"]) / 20)
    return stereo, seconds, lufs(stereo, SR)


SIDEKICK_SCORES = {
    "SUNWUKONG": (("A4", "G4", "D4"), [1, .4, .17, .09]),
    "HARRYHOUDINI": (("F#4", "C4", "B3"), [1, .19, .12, .24]),
}


def main(out, scores=SCORES, sidekick_scores=SIDEKICK_SCORES):
    out.mkdir(parents=True, exist_ok=True)
    manifest, report = [], {}

    def save(bank, sample, seconds, loudness):
        name = "SW_" + bank.replace("-", "_")
        source = out / f"{name}.wav"
        write_wav(source, sample, SR, 16)
        manifest.append({"src": source.resolve().as_posix(), "dest": "/Game/Audio/Stings", "name": name})
        report[bank] = {"seconds": seconds, **loudness}

    for key, score in scores.items():
        for event, settings in SETTINGS.items():
            sample, loudness = render(score, event)
            save(f"STG-{event}-{key}", sample, settings[0], loudness)
    for key, (notes, harmonics) in sidekick_scores.items():
        save(f"STG-SIDEKICK-DOWN-{key}", *sidekick_cue(notes, harmonics))

    (out / "import-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    (out / "sting-measurements.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    main(parser.parse_args().output)
