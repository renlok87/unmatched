"""Exercise the existing dialogue cue in the same staged build as Little Red Foley.

Only the editor-independent game test supplies VO and checks the subtitle UI.
There is no new voice asset or dependency of the modular mesh on another hero.
"""

import argparse
import json
from pathlib import Path
import re

import numpy as np
from scipy.io import wavfile

from red_mix import digest
from red_output import write_text
from red_registry import WORK, REPO, load
from red_live_mix import locate

BENCHMARK = REPO / "docs/game-design/evidence/2026-12-12-huntsman-vo"

TEST = "Unmatched.S08.Playtest.HuntsmanVoice"
CALL = "LITTLERED-TURN-START-03"
ANSWER = "HUNTSMAN-REPLY-01"


def inspect(path, lang, build):
    if json.loads((path / "staged.json").read_bytes()) != build:
        raise ValueError("Voice, board and Foley captures are from different builds")
    log = (path / "client.log").read_text(encoding="utf-8-sig", errors="replace")
    if "Mounted IoStore container" not in log or "-S08HuntsmanVoQA" not in log or "-Bench" not in log:
        raise ValueError("Missing packaged client evidence")
    if re.search("Fatal error|Assertion failed|Ensure condition failed|Unhandled Exception", log, re.I):
        raise ValueError("Engine failure")
    report = path / "voice/index.json"
    info = json.loads(report.read_text(encoding="utf-8-sig"))
    (test,) = [t for t in info["tests"] if t["fullTestPath"] == TEST]
    if test["state"] != "Success" or test["errors"] or test["warnings"] or info["notRun"] or info["failed"]:
        raise ValueError(("Voice test or subtitle check", test["state"], lang))
    trace = path / "bench.trace.log"
    raw = trace.read_text(encoding="utf-8-sig", errors="replace")
    if (
        "AUDIO-REC stop why=huntsman-vo ok=1" not in raw
        or "ARTPREVIEW heroesV2 fighter=f-1-hero modular=1 skin=classic" not in raw
    ):
        raise ValueError("No recording or missing modular hero")
    matches = re.findall(
        r"HUNTSMAN-VO take=(\S+) seconds=([\d.]+) start=([\d.]+) lang=(\w+) subtitle=(\d+)", raw
    )
    if len(matches) != 25 or len({m[0] for m in matches}) != 25 or {m[3] for m in matches} != {lang}:
        raise ValueError(("Incomplete voice trace", lang, len(matches), [t[3] for t in matches[:1]]))
    if [m[0] for m in matches[:2]] != [CALL, ANSWER] or not all(m[4] == "1" for m in matches[:2]):
        raise ValueError("Missing partner call, reply or subtitle")
    capture = path / "dialogue.wav"
    sr, pcm = wavfile.read(capture)
    if (
        sr != 48000
        or pcm.ndim != 2
        or pcm.shape[1] != 2
        or pcm.dtype != np.int16
        or np.max(np.abs(pcm.astype(np.int32))) >= 32767
    ):
        raise ValueError("Unexpected or clipped submix")
    # Full registered call and response recorded by the existing game's test.
    # Use them as verification references only. No VO is copied into the model.
    source = json.loads((BENCHMARK / "client.json").read_bytes())
    marker = source["dialogue"]
    audio = BENCHMARK / "dialogue.wav"
    if digest(audio) != marker["sha256"]:
        raise ValueError("Dialogue fixture changed")
    fs, ref = wavfile.read(audio)
    if (
        fs != sr
        or fs != marker["sample_rate"]
        or ref.shape != (marker["frames"], 2)
        or ref.dtype != np.int16
    ):
        raise ValueError("Different mixer format")
    mono = pcm.astype(np.float64).mean(axis=1) / 32768
    spans = source["languages"][marker["language"]]["signals"]
    pair = []
    last = 0
    for i in range(2):
        key, span, start, *_ = matches[i]
        a, b = float(start), float(matches[i + 1][2])
        if b - a < float(span) or not (0 <= a < b <= len(pcm) / sr):
            raise ValueError("Overlapping lines")
        if spans[i]["id"] != key or abs(float(span) - spans[i]["seconds"]) > 0.001:
            raise ValueError(("Unexpected dialogue line", key))
        start = round(spans[i]["at"] * sr) - marker["start_frame"]
        length = round(spans[i]["seconds"] * sr)
        reference = ref[start : start + length].astype(np.float64) / 32768
        snippet = reference.mean(axis=1)
        at, similarity, second = locate(mono, snippet)
        if at < last or similarity < 0.90 or len(snippet) != length:
            raise ValueError(("Overlapping or missing line", key, at, similarity))
        samples = pcm[at : at + length].astype(np.float64) / 32768
        last = at + length
        rms = np.sqrt(np.mean(samples**2, axis=0))
        nominal = np.sqrt(np.mean(reference**2, axis=0))
        if min(rms) < 1e-3 or min(nominal) < 1e-3:
            raise ValueError(("Silent recorded line", key))
        # Mono correlation is scale-independent. A one-sided failure can still
        # score 1.0, so compare both channels against the same in-game fixture.
        delta_db = 20 * np.log10(rms / nominal)
        channel_match = np.mean(samples * reference, axis=0) / (rms * nominal)
        if np.max(np.abs(delta_db)) > 2.0 or np.ptp(delta_db) > 2.0:
            raise ValueError(("Wrong dialogue channel level", key, delta_db))
        if np.min(channel_match) < 0.90:
            raise ValueError(("Mismatched dialogue channel", key, channel_match))
        pair.append(
            dict(
                id=key,
                command_s=a,
                duration_s=float(span),
                measured_start=at,
                measured_samples=length,
                correlation=round(similarity, 6),
                secondary_peak=round(second, 6),
                channel_correlation=np.round(channel_match, 6).tolist(),
                channel_delta_db=np.round(delta_db, 4).tolist(),
                channel_rms_dbfs=np.round(20 * np.log10(rms), 2).tolist(),
            )
        )
    return dict(
        test=TEST,
        voice_events=len(matches),
        language=lang,
        captioned_events=sum(t[4] == "1" for t in matches),
        pair=pair,
        sample_rate=sr,
        channels=pcm.shape[1],
        samples=len(pcm),
        recording_sha256=digest(capture),
        reference_sha256=marker["sha256"],
        measured_gap_ms=round(
            1000
            * (pair[1]["measured_start"] - pair[0]["measured_start"] - pair[0]["measured_samples"])
            / sr,
            3,
        ),
        trace_sha256=digest(trace),
        report_sha256=digest(report),
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("ru", type=Path)
    parser.add_argument("en", type=Path)
    args = parser.parse_args()
    build = load("board_qa.json")["build"]
    if build != load("runtime_audio_qa.json")["build"]:
        raise ValueError("Stale mixer QA")
    variants = {lang: inspect(getattr(args, lang), lang, build) for lang in ("ru", "en")}
    for lang, entry in variants.items():
        print(lang, entry["voice_events"], entry["pair"])
    result = dict(
        status="PASS",
        scope="Existing partner dialogue on the local board. English VO in both runs. RU/EN refer to subtitles. The game test asserts the deferred reply owner, selected SoundWaves and on-screen text. Playback of the queued answer is advanced by the test.",
        build=build,
        locales=variants,
    )
    write_text(
        WORK / "dialogue_qa.json", json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n"
    )


if __name__ == "__main__":
    main()
