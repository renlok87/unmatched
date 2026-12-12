# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy>=1.26", "scipy>=1.11"]
# ///
"""Locate each original SoundWave in an isolated in-game mix, including Little Red's call."""

import argparse
import json
from pathlib import Path
import re
import wave

import voice_check as voice

CALL = "LITTLERED-TURN-START-03"
ANSWER = "HUNTSMAN-REPLY-01"
PARTNER_FILE = "SW_VO_LITTLERED_TURN_START_03.wav"
RATE = 48000
TEST = "Unmatched.S08.Playtest.HuntsmanVoice"
TAKE = re.compile(r"HUNTSMAN-VO take=(\S+) seconds=([\d.]+) start=([\d.]+) lang=(\w+) subtitle=([01])")
PLAY = re.compile(r"VO event=\S+ speaker=\S+ t=\d+ result=played line=(\S+)")


def samples(path):
    import numpy as np

    with wave.open(str(path), "rb") as wav:
        voice.require(wav.getframerate() == RATE and wav.getsampwidth() == 2, f"Expected PCM16 at 48 kHz: {path}")
        count = wav.getnchannels()
        pcm = np.frombuffer(wav.readframes(wav.getnframes()), "<i2")
        voice.require(count in (1, 2) and len(pcm) == wav.getnframes() * count, f"Truncated or invalid WAV: {path}")
    return pcm.astype("f8").reshape(-1, count).mean(axis=1) / 32768


def locate(track, reference, start):
    """Allow mixer buffering and clock drift. Score the whole clip, including its ending."""
    import numpy as np
    from scipy.signal import fftconvolve

    left = max(0, round((start - 1.6) * RATE))
    region = track[left : round((start + 1.6) * RATE) + len(reference)]
    voice.require(len(region) >= len(reference) > 0, "Missing or truncated recording")
    dot = fftconvolve(region, reference[::-1], mode="valid")
    energy = np.r_[0.0, np.cumsum(region**2)]
    norms = np.sqrt((energy[len(reference) :] - energy[: -len(reference)]) * np.dot(reference, reference))
    scores = dot / np.maximum(norms, 1e-8)
    best = int(np.argmax(scores))
    return round((left + best) / RATE, 5), round(float(scores[best]), 5)


def validate(result, lang, clips):
    """Also works offline on the committed report, without signal-processing dependencies."""
    rows = result["signals"]
    ids = [row["id"] for row in rows]
    voice.require(
        result["state"] == "Success"
        and result["test"] == TEST
        and result["language"] == lang
        and result["partner_calls"] == 1
        and result["subtitles"] == 18
        and ids[:2] == [CALL, ANSWER]
        and ids[1:] == result["played"]
        and len(ids) == len(set(ids)) == 25
        and set(ids[1:]) == set(clips)
        and 0.01 < result["peak"] < 1.0
        and re.fullmatch("[a-f0-9]{64}", result["mix_sha256"]),
        "Wrong mix, language, actor or cue list",
    )
    end = 0
    for row in rows:
        name = row["id"]
        speech = name == CALL or clips[name]["scriptSimilarity"] is not None
        voice.require(
            row["at"] >= end
            and 0.90 <= row["correlation"] <= 1.0
            and row["subtitle"] is speech
            and abs(row["seconds"] - (1.526 if name == CALL else clips[name]["seconds"])) <= 0.001,
            f"Missing, incorrect or overlapping audio or subtitle: {name}",
        )
        end = row["at"] + row["seconds"]
    voice.require(end <= result["seconds"] + 0.001, "The recording cuts off the last voice line")


def check(folder, lang, readback):
    voice.verify()
    clips = {row["id"]: row for row in voice.load(voice.DELIVERY / "voice-production.json")["clips"]}
    report = voice.load(folder / "report/index.json")
    voice.require(len(report["tests"]) == 1 and report["succeeded"] == 1, "Voice automation failed")
    test = report["tests"][0]
    trace = (folder / "trace.log").read_text("utf-8-sig")
    takes = TAKE.findall(trace)
    voice.require([row[0] for row in takes] == PLAY.findall(trace), "Director playback differs from test sequence")
    path = folder / "mix.wav"
    track = samples(path)
    rows = []
    # Device stalls do not add silence to the exported WAV. Follow measured mixer time,
    # while retaining a bounded search around each take and full-length correlation.
    clock_offset = 0.0
    for name, seconds, start, culture, subtitle in takes:
        voice.require(culture == lang, "Wrong game language")
        if name == CALL:
            wav = readback / PARTNER_FILE
        else:
            voice.verify_wave(readback, clips[name], "uePcmSha256")
            wav = readback / clips[name]["source"]
        ref = samples(wav)
        voice.require(abs(len(ref) / RATE - float(seconds)) <= 0.001, f"Unexpected duration for {name}")
        when, score = locate(track, ref, float(start) + clock_offset)
        clock_offset = when - float(start)
        rows.append(
            {"id": name, "at": when, "seconds": float(seconds), "correlation": score, "subtitle": subtitle == "1"}
        )
    result = {
        "test": test["fullTestPath"],
        "state": test["state"],
        "language": lang,
        "played": [row["id"] for row in rows if row["id"] != CALL],
        "partner_calls": sum(row["id"] == CALL for row in rows),
        "subtitles": sum(row["subtitle"] for row in rows if row["id"] != CALL),
        "mix_sha256": voice.sha(path.read_bytes()),
        "seconds": round(len(track) / RATE, 6),
        "peak": round(float(max(abs(track))), 6),
        "signals": rows,
    }
    validate(result, lang, clips)
    return result


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("recording", type=Path)
    args.add_argument("language", choices=("en", "ru"))
    args.add_argument("--readback", type=Path, default=voice.BASE / "export/audio/vo/readback")
    options = args.parse_args()
    result = check(options.recording, options.language, options.readback)
    (options.recording / "signals.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf8")
    print(
        options.language,
        len(result["signals"]),
        "clips located. Minimum correlation",
        min(r["correlation"] for r in result["signals"]),
    )
