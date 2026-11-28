"""Render original select, victory and defeat motifs for two tabletop heroes."""

import argparse
import json
from pathlib import Path

import numpy as np

from loop import lufs, write_wav
from sketch import SR, freq, midi, tone


SCORES = {
    "DRACULA": {
        "notes": ("D3", "F3", "Ab3", "E3", "D3"),
        "bass": "D2",
        "harmonics": [1.0, .53, .26, .18, .08, .04],
        "attack": .10,
        "decay": .3,
    },
    "INVISIBLEMAN": {
        "notes": ("D5", "Bb4", "C5", "F#4", "G4"),
        "bass": "G2",
        "harmonics": [1.0, .12, .36, .08, .12],
        "attack": .012,
        "decay": 2.1,
    },
}
SETTINGS = {
    "SELECT": (1.9, (0, .30, .53, .86), (0, 1, 2, 4), .30, 0),
    "WIN": (3.3, (0, .32, .57, .86, 1.43), (0, 1, 2, 3, 4), .54, 12),
    "LOSE": (3.1, (0, .42, .92, 1.36), (2, 1, 3, 4), .58, -12),
}


def render(score, event):
    duration, starts, order, hold, resolution = SETTINGS[event]
    stereo = np.zeros((2, round(duration * SR)))

    def add(start, sample, gain, pan=0.0):
        offset = round(start * SR)
        count = min(len(sample), stereo.shape[1] - offset)
        if count > 0:
            stereo[:, offset:offset + count] += np.array([[1 - pan], [1 + pan]]) * sample[:count] * gain

    adsr = (score["attack"], .07, .73, .42)
    for index, (start, note) in enumerate(zip(starts, order)):
        pitch = midi(score["notes"][note])
        last = index == len(starts) - 1
        phrase = tone(freq(pitch), hold + (.15 if last else 0), score["harmonics"],
                      adsr=adsr, vib=.025, decay=score["decay"])
        add(start, phrase, .62, (-1) ** index * .14)
        add(start + .082, phrase, .13, -.30)
        add(start + .147, phrase, .09, .32)
        if last and resolution:
            counter = tone(freq(pitch + resolution), .42, [1, .22, .07], adsr=(.1, .08, .6, .46))
            add(start + .12, counter, .20)

    anchor = tone(freq(midi(score["bass"])), starts[-1] + .34, [1, .28, .13],
                  adsr=(.12, .16, .7, .44))
    add(0, anchor, .27)
    fade = round(.15 * SR)
    stereo[:, -fade:] *= np.linspace(1.0, 0.0, fade)
    measure = lufs(stereo, SR)
    gain_db = min(-18 - measure["I"], -1 - measure["TP"])
    stereo *= 10 ** (gain_db / 20)
    return stereo, lufs(stereo, SR)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    output = parser.parse_args().output
    output.mkdir(parents=True, exist_ok=True)
    report = {}
    for character, score in SCORES.items():
        for event, settings in SETTINGS.items():
            name = f"STG-{event}-{character}"
            stereo, loudness = render(score, event)
            path = output / f"{name}_16.wav"
            write_wav(path, stereo, SR, 16)
            report[name] = {"seconds": settings[0], **loudness}
    (output / "sting-measurements.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
