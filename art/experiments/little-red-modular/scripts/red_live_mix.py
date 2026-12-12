"""Verify actual UE board mixer output against all 33 Little Red effects."""

from red_output import write_text
import argparse
import json
from pathlib import Path
import re
import shutil

import numpy as np
from scipy import signal
from scipy.io import wavfile

from red_audio import REPORT, ROOT, DEST, SOUNDS, SR
from red_mix import digest, meter


def locate(recording, source):
    # Normalize at each offset. A louder adjacent take must not win by volume alone.
    count = len(source)
    power = np.r_[0.0, np.cumsum(recording * recording)]
    local = np.sqrt(np.maximum(power[count:] - power[:-count], 1e-10))
    dots = signal.correlate(recording, source, mode="valid", method="fft")
    normalized = dots / (np.linalg.norm(source) * local)
    i = int(np.argmax(normalized))
    radius = SR // 10
    second = max(
        float(normalized[: max(i - radius, 0)].max(initial=0)),
        float(normalized[i + radius :].max(initial=0)),
    )
    if second >= 0.9:
        raise ValueError("Duplicate take in recorded PCM")
    return i, float(normalized[i]), second


def check(folder):
    capture = folder / "board-mix.wav"
    raw = (folder / "client.log").read_text(encoding="utf-8-sig", errors="replace")
    packaged = 'Mounted IoStore container "../../../Unmatched/Content/Paks/Unmatched-Windows.utoc"' in raw
    if not (
        "-S08AudioRecord=" in raw and "-Bench" in raw and "LogInit: Build Configuration: Development" in raw
    ):
        raise ValueError("Expected an isolated Development bench")
    if re.search(r"Fatal error|Assertion failed|Ensure condition failed|Unhandled Exception", raw, re.I):
        raise ValueError("Engine failure while recording")
    report = json.loads((folder / "mixreport/index.json").read_text(encoding="utf-8-sig"))
    tests = [t for t in report["tests"] if t["fullTestPath"].startswith("Unmatched.S08.Audio.LittleRedMix")]
    if len(tests) != 1 or tests[0]["state"] != "Success" or tests[0]["warnings"] or tests[0]["errors"]:
        raise ValueError("The live mixer run did not pass")
    trace = (folder / "bench.trace.log").read_text(encoding="utf-8-sig", errors="replace")
    if trace.count("AUDIO-REC start") != 1 or trace.count("AUDIO-REC stop") != 1:
        raise ValueError("Expected exactly one recording")
    if "AUDIO-REC stop why=LittleRed ok=1" not in trace:
        raise ValueError("No successful main submix recording")
    # A requested bank can still fall back or get throttled. Tie each trace
    # to one actual matched waveform and reject duplicate snapshot effects.
    trace = trace.split("AUDIO-REC start", 1)[-1].split("AUDIO-REC stop", 1)[0]
    routed = []
    for line in trace.splitlines():
        tokens = dict(re.findall(r"(\w+)=([^ ]+)", line))
        bank = tokens.get("bank", "")
        if bank not in {row[0] for row in SOUNDS.values()}:
            continue
        if tokens.get("result", "played") != "played" or not tokens.get("sound", "").startswith("SW_"):
            raise ValueError("Failed routing: " + line)
        if tokens.get("class") != "SFX" or not 0 < float(tokens["gain"]) <= 1:
            raise ValueError("Incorrect mixer bus: " + line)
        if "due" in tokens and abs(int(tokens["due"]) - int(tokens["t"])) > 50:
            raise ValueError("Late or early dispatch: " + line)
        routed.append(tokens)
    if len(routed) != 33 or [r.get("edge") for r in routed[:5]] != ["1/1"] * 4 + ["snap"]:
        raise ValueError(("Missing or repeated events", routed))
    triggers = ["CUE-007"] * 5 + ["lunge"] * 3 + ["CUE-011"] * 5 + ["CUE-013"] * 2 + ["CUE-014"] * 3
    triggers += ["idle"] * 2 + ["reaction"] * 3 + ["result"] * 4 + ["card"] * 4 + ["CUE-006"] * 2
    if [r.get("id", r.get("tag")) for r in routed] != triggers:
        raise ValueError("Wrong trigger for a personal bank")
    if any(r.get("subject") != "f-1-hero" or "due" not in r for r in routed[:5]):
        raise ValueError("Wrong step owner or missing edge time")
    if any(r.get("subject") != "f-0-hero" for r in routed[8:11]):
        raise ValueError("Damage did not target the opponent")
    if any(r.get("subject") != "f-1-hero" for r in routed[11:18]):
        raise ValueError("Wrong defender, death or basket sound owner")
    dissolve = [
        dict(re.findall(r"(\w+)=([^ ]+)", line))
        for line in trace.splitlines()
        if "SFX bank=DTH-DISSOLVE " in line
    ]
    if len(dissolve) != 2 or {r.get("sound") for r in dissolve} != {
        "SW_DTH_DISSOLVE_01",
        "SW_DTH_DISSOLVE_02",
    }:
        raise ValueError("Missing ash sound")
    if any(
        r.get("tag") != "dissolve" or r.get("class") != "SFX" or not 0 < float(r["gain"]) <= 1
        for r in dissolve
    ):
        raise ValueError("Dissolve cue inaudible or incorrectly routed")
    info = [entry["event"]["message"] for entry in tests[0]["entries"]]
    events = [m.groups() for line in info if (m := re.search(r"Foley (\S+) take=(\d+) t=([\d.]+)", line))]
    requested = [(bank, str(i + 1)) for bank, n, _, _ in SOUNDS.values() for i in range(n)]
    if [(bank, take) for bank, take, _ in events] != requested:
        raise ValueError(("Unexpected command sequence", events))
    sr, samples = wavfile.read(capture)
    if samples.dtype != np.int16 or sr <= 0 or samples.size == 0 or not np.any(samples):
        raise ValueError("Missing non-silent signed PCM")
    n_channels = samples.shape[1] if samples.ndim == 2 else 1
    x = samples.astype(np.float64).reshape(-1, n_channels) / 32768
    if np.abs(x).max() >= 32767 / 32768:
        raise ValueError("Full-scale samples found in main submix")
    if packaged and n_channels != 2:
        raise ValueError("Expected stereo output from this packaged reference bench")
    if sr != SR:
        x = signal.resample_poly(x, SR, sr, axis=0)
    mono = x.mean(axis=1)
    intensity, peak = meter(mono)
    source_manifest = json.loads(REPORT.read_bytes())
    hits = []
    for bank, n, _, _ in SOUNDS.values():
        for j in range(n):
            p = DEST / f"{bank}_{j + 1:02d}.wav"
            if digest(p) != source_manifest["banks"][bank][j]["sha256"]:
                raise ValueError("Stale source: " + str(p))
            freq, sample = wavfile.read(p)
            if freq != SR or sample.ndim != 1:
                raise ValueError(p)
            reference = sample.astype(np.float64) / 32768
            pos, corr, second = locate(mono, reference)
            if corr < 0.9:
                raise ValueError(("Missing or mismatched take", p.name, corr))
            # Correlation alone cannot catch a silent channel or a near-muted event.
            # Estimate the centred one-shot level independently in each channel.
            gains = (reference @ x[pos : pos + len(sample)]) / (reference @ reference)
            if not np.all(np.isfinite(gains)) or gains.min() < 0.10 or gains.max() > 1.25:
                raise ValueError(("Lost or over-amplified channel", p.name, gains.tolist()))
            if 20 * np.log10(gains.max() / gains.min()) > 2:
                raise ValueError(("Off-centre one-shot", p.name))
            hits.append(
                dict(
                    bank=bank,
                    file=p.name,
                    seconds=round(pos / SR, 6),
                    correlation=round(corr, 6),
                    second_peak=round(second, 6),
                    channel_gains=np.round(gains, 6).tolist(),
                )
            )
    hits.sort(key=lambda h: h["seconds"])
    for i, hit in enumerate(hits):
        print(hit["file"], hit["seconds"], hit["correlation"])
        if hit["bank"] != events[i][0] or hit["correlation"] < 0.90:
            raise ValueError(("Missing or mismatched take", hit, events[i]))
        if i and hits[i - 1]["seconds"] + 0.2 > hit["seconds"]:
            raise ValueError("Two sources assigned to the same playback")
        event = routed[i]
        if event["bank"] != hit["bank"] or event["sound"] != "SW_" + Path(hit["file"]).stem.replace(
            "-", "_"
        ):
            raise ValueError(("Route does not match recorded waveform", event, hit))
        hit["command_seconds"] = float(events[i][2])
        hit["subject"] = event.get("subject", "f-1-hero")
        hit["trigger"] = event.get("id", event.get("tag"))
        hit["gain"] = float(event["gain"])
        if min(hit["channel_gains"]) < 0.30 * hit["gain"]:
            raise ValueError(("Unexpected attenuation", hit))
        hit["dispatch_delta_ms"] = int(event["t"]) - int(event.get("due", event["t"]))
    offsets = np.array([h["seconds"] - h["command_seconds"] for h in hits])
    if not (len(hits) == 33 and -60 < intensity < 0 and peak < 0):
        raise ValueError((len(hits), intensity, peak))
    export = ROOT / "export/little_red_live_foley.wav"
    export.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(capture, export)
    if digest(export) != digest(capture):
        raise ValueError("Incomplete capture copy")
    proof = {
        "build": json.loads((folder / "staged.json").read_bytes()) if packaged else None,
        "status": "PASS",
        "test": tests[0]["fullTestPath"],
        "method": "Isolated game. Board steps, individual combat stage events, death, basket changes, cloth reaction, delayed result, card accents and scheme through the game mode. Card accents are isolated from the slam. Main submix before speaker mute.",
        "routed_hero_sounds": len(routed),
        "additional_dissolve_events": len(dissolve),
        "dissolve_routes": [r["sound"] for r in dissolve],
        "secondary_peak_exclusion_ms": 100,
        "max_secondary_correlation": max(h["second_peak"] for h in hits),
        "duplicate_basket_events": 0,
        "board_row": "f-1-hero",
        "runtime": "packaged Windows Development" if packaged else "UnrealEditor -game Development",
        "report_sha256": digest(folder / "mixreport/index.json"),
        "trace_sha256": digest(folder / "bench.trace.log"),
        "game_dispatch_tolerance_ms": 50,
        "wave_clock_note": "The recording starts on the audio thread. Offsets to automation wall time are not hardware latency measurements.",
        "recording_sha256": digest(export),
        "banks_sha256": digest(REPORT),
        "sample_rate": sr,
        "channels": n_channels,
        "duration_seconds": round(len(samples) / sr, 6),
        "mono_downmix_lufs_i": intensity,
        "mono_downmix_dbtp": peak,
        "peak_dbfs_any_channel": round(float(20 * np.log10(np.max(np.abs(x)))), 4),
        "min_normalized_correlation": min(h["correlation"] for h in hits),
        "offset_range_seconds": [round(float(v), 5) for v in (offsets.min(), offsets.max())],
        "matches": hits,
    }
    write_text(
        (ROOT / "work/runtime_audio_qa.json"),
        json.dumps(proof, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print("PASS", len(hits), "matched.", intensity, "LUFS-I", peak, "dBTP (downmix)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("folder", type=Path, help="Bench folder with board-mix.wav and mixreport/index.json")
    check(ap.parse_args().folder)
