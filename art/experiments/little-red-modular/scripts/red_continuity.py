"""Detect short mutes in audible parts of the captured main submix, including a single lost side."""

from pathlib import Path
import argparse
import hashlib
import json
import numpy as np
from scipy.io import wavfile

from red_output import write_text
from red_registry import ROOT, WORK, load

RATE = 48000
BLOCK = 240
HOP = 120
ACTIVE = 10 ** (-45 / 20)
FLOOR = 10 ** (-18 / 20)


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def read(p, channels=1):
    rate, x = wavfile.read(p)
    if rate != RATE or x.dtype != np.int16 or x.ndim != channels or (channels == 2 and x.shape[1] != 2):
        raise ValueError(p)
    return x


def rms(x):
    energy = np.cumsum((x.astype("float64") / 32768.0) ** 2, axis=0)
    energy = np.vstack((np.zeros((1, x.shape[1])), energy))
    return np.sqrt(np.maximum(0, energy[BLOCK::HOP] - energy[:-BLOCK:HOP]) / BLOCK)


def scan(key, ref, live, gains):
    if len(live) != len(ref) or len(ref) < BLOCK:
        raise ValueError(("Truncated", key))
    level = rms(ref[:, None])[:, 0]
    mask = level > ACTIVE
    if not mask.any():
        raise ValueError(("Empty reference", key))
    observed = rms(live)[mask]
    relative = observed / (level[mask, None] * np.array(gains))
    if not np.all(np.isfinite(relative)) or relative.min() < FLOOR:
        at, ch = np.unravel_index(relative.argmin(), relative.shape)
        raise ValueError(
            ("Short dropout", key, int(np.flatnonzero(mask)[at]) * HOP, int(ch), float(relative.min()))
        )
    return {
        "active": int(mask.sum()),
        "min_relative_db": [round(float(v), 3) for v in 20 * np.log10(relative.min(axis=0))],
    }


def inspect(folder, kind):
    if kind == "sfx":
        meta = load("runtime_audio_qa.json")
        capture = folder / "board-mix.wav"
        rows = [
            (
                Path(m["file"]).stem,
                ROOT / "audio/SFX" / m["file"],
                int(round(m["seconds"] * RATE)),
                m["channel_gains"],
            )
            for m in meta["matches"]
        ]
    else:
        meta = load("voice_qa.json")["locales"][kind]
        capture = folder / "little-red.wav"
        rows = [
            (
                key,
                ROOT / "scratch/voice-reference" / ("SW_VO_" + key.replace("-", "_") + ".wav"),
                m["sample"],
                m["gains"],
            )
            for key, m in meta["takes"].items()
        ]
    if digest(capture) != meta["recording_sha256"] or len(rows) != (33 if kind == "sfx" else 75):
        raise ValueError("Wrong evidence")
    recorded = read(capture, 2)
    log = (folder / "client.log").read_text(encoding="utf-8-sig", errors="replace")
    markers = [
        s.split("LogAudioMixer", 1)[0].strip() for s in log.splitlines() if "buffer underrun" in s.lower()
    ]
    measured = {}
    controls = 0
    for key, master, start, gains in rows:
        ref = read(master)
        segment = recorded[start : start + len(ref)]
        measured[key] = scan(key, ref, segment, gains)
        # A short mute can leave whole-file correlation above threshold. Explicitly
        # prove detection on a disposable copy of every take and each channel.
        at = int(rms(ref[:, None]).argmax()) * HOP
        for side in range(2):
            bad = segment.copy()
            bad[at : at + BLOCK, side] = 0
            try:
                scan(key, ref, bad, gains)
            except ValueError as err:
                if err.args[0][:4] != ("Short dropout", key, at, side):
                    raise
                controls += 1
            else:
                raise ValueError(("Missed 5 ms dropout", key, side))
    return dict(
        recording_sha256=meta["recording_sha256"],
        buffer_messages=markers,
        takes=measured,
        active_windows=sum(m["active"] for m in measured.values()),
        negative_controls=controls,
        min_relative_db=min(min(m["min_relative_db"]) for m in measured.values()),
    )


if __name__ == "__main__":
    cmd = argparse.ArgumentParser(description=__doc__)
    for lang in ("sfx", "ru", "en"):
        cmd.add_argument(lang, type=Path)
    args = cmd.parse_args()
    runs = {}
    build = load("runtime_audio_qa.json")["build"]
    for kind, folder in vars(args).items():
        if json.loads((folder / "staged.json").read_bytes()) != build:
            raise ValueError("Inconsistent executable or package")
        runs[kind] = inspect(folder, kind)
        print(kind, {k: v for k, v in runs[kind].items() if k not in ("recording_sha256", "takes")})
    proof = dict(
        status="PASS",
        build=build,
        rate=RATE,
        block_samples=BLOCK,
        hop_samples=HOP,
        reference_above_dbfs=-45,
        minimum_gain_relative_db=-18,
        scope="Digital main submix only. Treat device starvation log messages separately from recorded missing samples.",
        runs=runs,
    )
    write_text(
        WORK / "audio_continuity.json", json.dumps(proof, indent=2) + "\n", encoding="utf8", newline="\n"
    )
