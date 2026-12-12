"""Check individual Little Red lines by real submix playback, independently of the dispatch log."""

from __future__ import annotations
import argparse
import hashlib
import json
import re
from pathlib import Path

import numpy as np
from scipy.io import wavfile

from red_live_mix import locate
from red_output import write_text
from red_registry import ROOT, WORK, load
from red_audio_check import check_lines


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def validate_signal(pcm, rate, ref, command, last, key):
    # Start with a window on the recorder clock around this utterance. The device may have
    # buffered several callbacks after dispatch. Search by the waveform, never assume alignment.
    left = max(0, round((command - 0.6) * rate))
    right = min(len(pcm), round((command + 1.1) * rate) + len(ref))
    if rate != 48000 or left < 0 or left + len(ref) > right or not np.any(ref):
        raise ValueError(("Missing recording", key))
    source = ref.astype(np.float64) / 32768.0
    window = pcm[left:right].astype(np.float64) / 32768.0
    at, similarity, secondary = locate(window.mean(axis=1), source)
    start = left + at
    if start < last or similarity < 0.90:
        raise ValueError(("Missing, overlapping or incorrect line", key, similarity, start - last))
    signal = window[at : at + len(ref)]
    if len(signal) != len(ref):
        raise ValueError("Truncated line")
    gains = (signal.T @ source) / (source @ source)
    if (
        not np.all(np.isfinite(gains))
        or np.min(gains) < 0.10
        or np.max(gains) > 1.25
        or np.max(gains) / np.min(gains) > 10**0.1
    ):
        raise ValueError(("Weak or unbalanced voice", key, gains.tolist()))
    channel = (signal.T @ source) / np.linalg.norm(source) / np.linalg.norm(signal, axis=0)
    if np.min(channel) < 0.90:
        raise ValueError(("Mismatched voice channel", key))
    return dict(
        sample=start,
        samples=len(source),
        gap_samples=start - last,
        correlation=round(similarity, 6),
        secondary_peak=round(secondary, 6),
        channel_correlation=np.round(channel, 6).tolist(),
        gains=np.round(gains, 6).tolist(),
        offset_ms=round((start / rate - command) * 1000, 2),
    )


def inspect(folder, lang, proof, build, rows, refs):
    if json.loads((folder / "staged.json").read_bytes()) != build:
        raise ValueError("Different client build")
    log = (folder / "client.log").read_text(encoding="utf-8-sig", errors="replace")
    if "Mounted IoStore container" not in log or "-S08LittleRedVoQA" not in log or "-Bench" not in log:
        raise ValueError("No packaged playback")
    if re.search(r"Fatal error|Assertion failed|Ensure condition failed|Unhandled Exception", log, re.I):
        raise ValueError("Engine failure")
    report = folder / "voice/index.json"
    data = json.loads(report.read_text(encoding="utf-8-sig"))
    suite = [t for t in data["tests"] if t["fullTestPath"] == "Unmatched.S08.Audio.LittleRedVoice.Playback"]
    if (
        len(suite) != 1
        or data["notRun"]
        or data["failed"]
        or suite[0]["state"] != "Success"
        or suite[0]["warnings"]
        or suite[0]["errors"]
    ):
        raise ValueError(("Unexpected voice test", lang, [t["fullTestPath"] for t in data["tests"]]))
    trace = folder / "bench.trace.log"
    raw = trace.read_text(encoding="utf-8-sig", errors="replace")
    if (
        "ARTPREVIEW heroesV2 fighter=f-1-hero modular=1 skin=classic" not in raw
        or raw.count("AUDIO-REC start") != 1
        or raw.count("AUDIO-REC stop why=little-red-vo ok=1") != 1
    ):
        raise ValueError("Missing recording, model or board")
    matches = re.findall(
        r"LITTLERED-VO take=(\S+) seconds=([\d.]+) start=([\d.]+) lang=(\w+) subtitle=([01])", raw
    )
    if (
        len(matches) != len(rows)
        or {m[0] for m in matches} != set(rows)
        or {m[3] for m in matches} != {lang}
    ):
        raise ValueError(("Missing line, repeated line or incorrect language", lang, len(matches)))
    board = "Marmoreal" if lang == "ru" else "Sarpedon"
    if not re.search(r"ARTPREVIEW board active profile=[^\n]+ map=" + board + r"\b", raw):
        raise ValueError(("Unexpected board", lang))
    # Compare the game director and actual caption dispatch against the test
    # loop independently. A test's own take marker cannot prove selection.
    runtime = raw.split("AUDIO-REC start", 1)[1].split("AUDIO-REC stop", 1)[0]
    events = re.findall(
        r" VO event=(\S+) speaker=LITTLERED t=(\d+) result=played line=(\S+) prio=(\d+)", runtime
    )
    if [(e, k) for e, _, k, _ in events] != [(rows[m[0]]["event"], m[0]) for m in matches]:
        raise ValueError(("Unexpected VO dispatch", lang))
    captions = re.findall(r" VO subtitle line=(LITTLERED-[^ ]+) until=(\d+)", runtime)
    if [k for k, _ in captions] != [m[0] for m in matches if rows[m[0]][lang]]:
        raise ValueError(("Unexpected subtitle dispatch", lang))
    dispatched = {key: (int(ms), int(prio)) for _, ms, key, prio in events}
    until = {k: int(ms) for k, ms in captions}
    capture = folder / "little-red.wav"
    rate, pcm = wavfile.read(capture)
    if rate != 48000 or pcm.ndim != 2 or pcm.dtype != np.int16 or pcm.shape[1] != 2:
        raise ValueError("Wrong recording format")
    peak = np.max(abs(pcm.astype(np.int32)))
    if peak >= 32767 or peak == 0:
        raise ValueError("Clipped or empty voice recording")
    records = {}
    last = 0
    for key, seconds, issued, language, caption in matches:
        entry = rows[key]
        if bool(entry[lang]) != (caption == "1"):
            raise ValueError(("Caption mismatch", key))
        name = entry["name"]
        recorded = proof["voice_reference"][name]
        sr, sample = wavfile.read(refs / (name + ".wav"))
        if (
            sr != rate
            or sample.ndim != 1
            or sample.dtype != np.int16
            or len(sample) != recorded["samples"]
            or abs(len(sample) / sr - float(seconds)) > 0.00011
            or hashlib.sha256(sample.tobytes()).hexdigest() != recorded["pcm_sha256"]
        ):
            raise ValueError(("Reference mismatch", key))
        signal = validate_signal(pcm, rate, sample, float(issued), last, key)
        last = signal["sample"] + signal["samples"]
        timestamp, priority = dispatched[key]
        if key in until and until[key] - timestamp < 1000 * float(seconds):
            raise ValueError(("Premature subtitle", key))
        records[key] = dict(
            issued_s=float(issued),
            subtitle=bool(int(caption)),
            priority=priority,
            dispatch_ms=timestamp,
            caption_until_ms=until.get(key),
            **signal,
        )
    return dict(
        lang=lang,
        board=board,
        report_sha256=sha(report),
        trace_sha256=sha(trace),
        recording_sha256=sha(capture),
        events=len(records),
        captioned=sum(int(q["subtitle"]) for q in records.values()),
        seconds=round(len(pcm) / rate, 5),
        peak_dbfs=round(float(20 * np.log10(peak / 32768)), 2),
        underruns=sum("buffer underrun" in t.lower() for t in log.splitlines()),
        min_correlation=min(r["correlation"] for r in records.values()),
        min_channel_correlation=min(min(r["channel_correlation"]) for r in records.values()),
        min_gap_ms=round(min(r["gap_samples"] for r in list(records.values())[1:]) / 48, 3),
        takes=records,
    )


def main():
    if not __debug__:
        raise SystemExit("Run without -O")
    ap = argparse.ArgumentParser()
    ap.add_argument("ru", type=Path)
    ap.add_argument("en", type=Path)
    ap.add_argument("--references", type=Path, default=ROOT / "scratch/voice-reference")
    args = ap.parse_args()
    build = json.loads((args.ru / "staged.json").read_bytes())
    master = load("performance_import.json")
    rows = check_lines()
    variants = {}
    for lang in ("ru", "en"):
        r = inspect(getattr(args, lang), lang, master, build, rows, args.references)
        print(
            lang,
            {
                k: v
                for k, v in r.items()
                if k not in ("takes", "report_sha256", "trace_sha256", "recording_sha256")
            },
        )
        variants[lang] = r
    evidence = dict(
        status="PASS",
        build=build,
        rate=48000,
        channels=2,
        method="Real game mix. Resolve each take through a reproducible shuffled draw, allow the component to finish. Compare the two recorded channels with the editor PCM. English VO with Russian or English subtitles.",
        locales=variants,
    )
    write_text(WORK / "voice_qa.json", json.dumps(evidence, indent=2) + "\n", encoding="utf8", newline="\n")


if __name__ == "__main__":
    main()
