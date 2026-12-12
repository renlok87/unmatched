"""Verify the ten UE imports, audition all variants, and mux a timed demonstration onto the unmodified reel."""

from __future__ import annotations

import hashlib
import os
import json
from pathlib import Path
import subprocess
import wave

import numpy as np
from scipy.signal import resample_poly

BASE = Path(__file__).resolve().parents[1]
CONTENT = BASE.parents[2] / "unreal/Unmatched/Content"
EXPORT = BASE / "export"
AUDIO = EXPORT / "audio"
BOARD = os.environ.get("H17_BOARD_REEL") == "1"
MOVIES = EXPORT / "board" if BOARD else EXPORT
WAVS = AUDIO / "final/sfx"
READBACK = AUDIO / "readback"
RATE = 48000


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def pcm(path):
    with wave.open(str(path), "rb") as raw:
        if (raw.getframerate(), raw.getnchannels(), raw.getsampwidth()) != (RATE, 1, 2):
            raise ValueError(f"Expected 48 kHz mono PCM16: {path}")
        return raw.readframes(raw.getnframes())


def samples(bank, index):
    name = f"SW_{bank.replace('-', '_')}_{index:02d}.wav"
    return np.frombuffer(pcm(READBACK / name), dtype="<i2") / 32768.0


def write(path, sequence):
    peak = np.max(np.abs(resample_poly(sequence, 4, 1)))
    gain = min(1.0, 10 ** (-2 / 20) / peak)
    with wave.open(str(path), "wb") as out:
        out.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
        out.writeframes(np.rint(sequence * gain * 32768).astype("<i2").tobytes())


def audit():
    actual = {v["file"]: v for v in read(READBACK / "waves.json") if "HUNTSMAN" in v["package"]}
    banks = read(WAVS / "sfx.json")
    if len(actual) != 10 or len(banks) != 4:
        raise ValueError("Expected 4 banks and 10 re-exported sounds")
    reel = []
    for bank in banks:
        for index, variant in enumerate(bank["variants"], 1):
            path = WAVS / variant["file"]
            name = "SW_" + path.name.replace("-", "_")
            source = actual.pop(name)
            original = pcm(path)
            # UE converts PCM16 to normalized float32 and back with signed positive full scale.
            # Test every sample with that exact transfer function, including ties at half scale.
            raw = np.frombuffer(original, dtype="<i2").astype(np.float32)
            expected = np.rint(raw / np.float32(32768) * np.float32(32767)).astype("<i2")
            output = pcm(READBACK / name)
            if digest(path) != variant["sha256"] or expected.tobytes() != output:
                raise ValueError(f"Unexpected sample change during import/export: {path}")
            if abs(source["seconds"] - len(original) / (RATE * 2)) > 1 / RATE:
                raise ValueError(f"Unexpected imported length: {name}")
            pkg = CONTENT / (source["package"].removeprefix("/Game/") + ".uasset")
            variant.update(
                package=source["package"],
                package_sha256=digest(pkg),
                pcm_sha256=hashlib.sha256(original).hexdigest(),
                ue_pcm_sha256=hashlib.sha256(output).hexdigest(),
                max_delta_lsb=int(np.max(np.abs(expected - raw))),
                samples=len(original) // 2,
                ue_seconds=round(source["seconds"], 7),
            )
            reel.extend([samples(bank["id"], index), np.zeros(round(RATE * 0.18))])
        reel.append(np.zeros(round(RATE * 0.32)))
    if actual:
        raise ValueError(actual)
    write(AUDIO / "huntsman_cues.wav", np.concatenate(reel))
    return dict(
        source="Original procedural Foley, scripts/foley.py and tools/audio/sfx_build.py. No external samples.",
        format="PCM16 mono 48000 Hz",
        check="Every sample re-exported by UE matches roundEven(float32(pcm16 / 32768) * 32767) before cooking.",
        banks=banks,
    )


def video_hash(path):
    return subprocess.check_output(
        [
            "ffmpeg",
            "-v",
            "error",
            "-i",
            str(path),
            "-map",
            "0:v:0",
            "-c:v",
            "copy",
            "-f",
            "hash",
            "-hash",
            "sha256",
            "-",
        ],
        text=True,
    ).strip()


def preview():
    timing = read(BASE / ("work/board_motion.json" if BOARD else "work/motion_preview.json"))
    source = MOVIES / timing["movie"]
    if digest(source) != timing["sha256"] or timing["fps"] != 24:
        raise ValueError("Stale source reel")
    timeline = {x["name"]: x["from_frame"] for x in timing["timeline"]}
    frames = int(timing["stream"]["nb_read_frames"])
    # A montage with two walk cycles. The game dispatches one step per board edge.
    track = np.zeros(frames * RATE // 24)

    def add(clip, frame, bank, variant, db=0.0):
        pos = (timeline[clip] + frame) * RATE // 24
        take = samples(bank, variant) * 10 ** (db / 20)
        track[pos : pos + len(take)] += take

    for i in range(4):
        add("WalkCycle", 2 + 12 * i, "BRD-STEP", 1 + i, -2)
    add("LungeAttack", 0, "CMB-LUNGE-HUNTSMAN", 1)
    add("LungeAttack", 7, "CMB-HIT-HUNTSMAN", 2)
    add("HitReact", 5, "CMB-HIT-BLADE", 1, -2)
    add("DefenseBlock", 11, "CMB-BLOCK-HUNTSMAN", 1)
    add("DeathSettle", 0, "DTH-HUNTSMAN", 1)
    add("DeathSettle", 32, "DTH-DISSOLVE", 1, -5)
    mix = AUDIO / "reel_mix.wav"
    write(mix, track)
    out = MOVIES / "huntsman_motion_sound.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-y",
            "-i",
            str(source),
            "-i",
            str(mix),
            "-map",
            "0:v:0",
            "-map",
            "1:a:0",
            "-c:v",
            "copy",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-movflags",
            "+faststart",
            str(out),
        ],
        check=True,
    )
    streams = json.loads(
        subprocess.check_output(["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(out)])
    )["streams"]
    if (
        video_hash(source) != video_hash(out)
        or len(streams) != 2
        or streams[1]["codec_name"] != "aac"
        or int(streams[1]["sample_rate"]) != RATE
        or int(streams[0]["nb_frames"]) != frames
        or abs(float(streams[1]["duration"]) - frames / 24) > 0.001
    ):
        raise ValueError("Remux changed the video or duration")
    print(f"{out.name} verified, {frames} unchanged frames with synchronized demo mix")


if __name__ == "__main__":
    report = audit()
    (BASE / "work/soundwaves.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("Verified all ten SoundWaves")
    if (MOVIES / "huntsman_motion.mp4").exists():
        preview()
