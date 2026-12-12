"""Tie the twenty-seven event selections to distinct waves in the live UE master submix."""

import argparse
import json
from pathlib import Path
import re
import shutil

import numpy as np
from scipy import signal
from scipy.io import wavfile

from bruce_foley import CUES, RATE, peak
from match_manifest import ROOT, CONTENT, get, require, sha


def values(line):
    return dict(re.findall(r"(\w+)=([^ ]+)", line))


def match(mono, pcm):
    # A cross-correlation peak must be strong in an energy-normalized window.
    # The second peak outside a 75 ms guard catches accidental double playback.
    scale = np.linalg.norm(pcm)
    run = np.r_[0.0, np.cumsum(mono * mono)]
    energy = np.sqrt(np.maximum(run[len(pcm) :] - run[: -len(pcm)], 1e-9))
    profile = (
        signal.correlate(mono, pcm, mode="valid", method="fft") / scale / np.maximum(energy, 0.01 * scale)
    )
    index = int(np.argmax(profile))
    best = float(profile[index])
    profile[max(0, index - 3600) : index + 3601] = 0
    return index, best, float(profile.max())


def reference(folder, name):
    path = folder / (name + ".wav")
    info = json.loads((folder / "reference.json").read_bytes())[name]
    src = CONTENT / (info["path"][6:] + ".uasset")
    require(info["wave"] == sha(path) and info["source"] == sha(src), "Wrong export " + name)
    rate, raw = wavfile.read(path)
    require(
        rate == RATE == info["rate"] and raw.dtype == np.int16 and len(raw) == info["samples"],
        name + " format",
    )
    x = raw / 32768.0
    return (x.mean(axis=1) if x.ndim == 2 else x), info


def separate_card(mono, pos, ref, other, folder):
    # The stock card impact and signature are launched within one game event.
    # Fit the two measured signals on an analysis copy only. Do not subtract
    # anything from the delivered submix. Two gains and two integer lags are
    # the only free parameters; no EQ, stretching or unknown backing track.
    slam, meta = reference(folder, other["sound"])
    start = max(0, pos - RATE // 4)
    end = min(len(mono), pos + len(slam) + RATE // 4)
    lag, raw, _ = match(mono[start:end], slam)
    when = start + lag
    a, b = min(pos, when), max(pos + len(ref), when + len(slam))
    basis = np.zeros((b - a, 2), np.float64)
    basis[pos - a : pos - a + len(ref), 0] = ref
    basis[when - a : when - a + len(slam), 1] = slam
    y = mono[a:b]
    levels, _, rank, _ = np.linalg.lstsq(basis, y, rcond=None)
    require(rank == 2 and min(levels) > 0.15 and max(levels) < 1.25, ("Card gain", levels))

    def cosine(u, v):
        return float(u @ v / (np.linalg.norm(u) * np.linalg.norm(v)))

    own = cosine(basis[:, 0], y - levels[1] * basis[:, 1])
    stock = cosine(basis[:, 1], y - levels[0] * basis[:, 0])
    pair = cosine(y, basis @ levels)
    print(
        f"  + {other['sound']} lag={when - pos} raw={raw:.3f} layered={own:.4f},{stock:.4f} total={pair:.4f}"
    )
    return dict(
        name=other["sound"],
        offset_samples=when,
        reference_sha256=meta["wave"],
        gains=levels.round(6).tolist(),
        isolated_card=round(own, 6),
        isolated_impact=round(stock, 6),
        combined=round(pair, 6),
    )


def timing(events):
    # This clock starts at the fixture, not at the physical output device.
    delays = [
        round(
            1000 * (row["offset_samples"] / RATE - row["cue_time"]) - (450 if row["event"] == "inch" else 0),
            3,
        )
        for row in events
    ]
    return {
        "relative_onsets_ms": delays,
        "population_sd_ms": round(float(np.std(delays)), 3),
        "peak_to_peak_ms": round(max(delays) - min(delays), 3),
    }


def report(folder, release, references, baseline=None):
    source = get("foley.json")
    wav = folder / "bruce-mix.wav"
    raw = (folder / "client.log").read_text(encoding="utf-8-sig", errors="replace")
    packaged = "Unmatched-Windows.utoc" in raw and "Mounted IoStore container" in raw
    require(
        "Build Configuration: Development" in raw and "-BruceLeeMixerQA" in raw and "-Bench " in raw,
        "Unexpected client mode",
    )
    require(not release or packaged, "Use a packaged Development build")
    data = json.loads((folder / "report/index.json").read_text(encoding="utf-8-sig"))
    (test,) = data["tests"]
    require(
        test["fullTestPath"] == "Unmatched.S08.Audio.BruceLee.Mixer.Playback"
        and test["state"] == "Success"
        and not test["errors"]
        and not test["warnings"],
        "Failed automation",
    )
    requested = []
    for entry in test["entries"]:
        command = re.search(r"BruceLee bank=(\S+) take=(\d+) t=([\d.]+)", entry["event"]["message"])
        if command:
            requested.append((command[1], int(command[2]), float(command[3])))
    expect = [(key, n + 1) for key, count, *_ in CUES.values() for n in range(count)]
    require([(k, n) for k, n, t in requested] == expect, "Wrong cue sequence")
    log = folder / "bench.trace.log"
    full = log.read_text(encoding="utf-8-sig", errors="replace")
    require(
        full.count("AUDIO-REC start") == 1
        and full.count("AUDIO-REC stop") == 1
        and "AUDIO-REC stop why=BruceLee ok=1" in full,
        "Missing mixer recording",
    )
    trace = full.split("AUDIO-REC start")[1].split("AUDIO-REC stop")[0]
    records = [values(line) for line in trace.splitlines() if "bank=" in line]
    chosen = [r for r in records if r.get("bank") in source["banks"]]
    require([v.get("bank") for v in chosen] == [k for k, n in expect], "Cue bank trace mismatch")
    require(len({v["sound"] for v in chosen}) == 27, "Repeated take")
    require(sum(v.get("bank") == "DTH-DISSOLVE" for v in records) == 3, "Dissolve count")
    slams = [r for r in records if r["bank"] == "CMB-SLAM"]
    seals = [r for r in records if r["bank"] == "CRD-SCHEME"]
    require(len(slams) == 6 and len(seals) == 2, "Card layers")
    sr, recording = wavfile.read(wav)
    require(
        sr > 0 and recording.dtype == np.int16 and recording.ndim == 2 and recording.shape[1] == 2,
        "Stereo PCM",
    )
    x = recording / 32768.0
    require(np.max(abs(x)) < 0.99999, "Clipped samples")
    if sr != RATE:
        x = signal.resample_poly(x, RATE, sr, axis=0)
    mono = x.mean(axis=1)
    tp = 20 * np.log10(max(peak(x[:, 0]), peak(x[:, 1])))
    require(tp < 0, "Clipped true peak")
    sampler = ROOT / "gameplay" / source["preview"]["file"]
    require(sha(sampler) == source["preview"]["sha256"], "Source reel")
    rate, pcm = wavfile.read(sampler)
    require(rate == RATE and pcm.dtype == np.int16 and pcm.ndim == 1, "Reference WAV")
    starts = {v["name"]: v["start_sample"] for v in source["preview"]["sequence"]}
    results = []
    for req, r in zip(requested, chosen):
        bank = r["bank"]
        require(
            r.get("result", "played") == "played" and r.get("class") == "SFX" and 0 < float(r["gain"]) <= 1, r
        )
        delta = int(r["t"]) - int(r.get("due", r["t"]))
        if bank == "FX-BRUCELEE-INCH":
            delta = int(r["t"]) - int(seals[req[1] - 1]["t"]) - 450
        require(abs(delta) <= 55, ("Late contact", r))
        group = source["banks"][bank]
        event = group["event"]
        if event in {"step", "block", "death", "hit"}:
            require(r["subject"] == ("f-0-hero" if event == "hit" else "f-1-hero"), "Wrong combatant")
        tag = r.get("id", r.get("tag"))
        wanted = {
            "hit": "CUE-011",
            "block": "CUE-011",
            "lunge": "lunge",
            "death": "CUE-013",
            "step": "CUE-007",
            "jkd": "card",
            "water": "card",
            "inch": "scheme",
        }
        require(tag == wanted[event], ("Wrong trigger", r))
        (info,) = [i for i in group["waves"] if i["name"] == r["sound"]]
        start = starts[info["name"]]
        ref = pcm[start : start + info["samples"]] / 32768.0
        pos, corr, second = match(mono, ref)
        gains = ref @ x[pos : pos + len(ref)] / (ref @ ref)
        extra = {}
        if event in ("jkd", "water"):
            (joint,) = [v for v in slams if v["t"] == r["t"]]
            extra["overlap"] = separate_card(mono, pos, ref, joint, references)
        print(
            f"{info['name']}  {pos / RATE:.4f}s  corr={corr:.4f}  second={second:.4f} gain={gains.round(3)}",
            flush=True,
        )
        results.append(
            {
                "event": event,
                "bank": bank,
                "name": info["name"],
                "trigger": tag,
                "owner": r.get("subject"),
                "order": req[1],
                "cue_time": req[2],
                "dispatch_ms": delta,
                "gain": float(r["gain"]),
                "channel_gains": gains.round(6).tolist(),
                "offset_samples": pos,
                "correlation": round(corr, 6),
                "runner_up": round(second, 6),
                **extra,
            }
        )
    require(
        all(b["offset_samples"] - a["offset_samples"] > 0.2 * RATE for a, b in zip(results, results[1:])),
        "Mixed order",
    )
    for wave in results:
        scores = wave["channel_gains"]
        evidence = wave["correlation"]
        if "overlap" in wave:
            pair = wave["overlap"]
            require(
                evidence > 2 * wave["runner_up"] and min(pair["isolated_impact"], pair["combined"]) >= 0.9,
                wave,
            )
            evidence = pair["isolated_card"]
        require(
            evidence >= 0.8
            and wave["runner_up"] < 0.7
            and min(scores) > 0.2 * wave["gain"]
            and max(scores) < 1.25
            and 0 < max(scores) / min(scores) < 1.26,
            wave,
        )
    measured = timing(results)
    measured["buffer_underruns"] = raw.count("Audio Buffer Underrun")
    if release:
        build = json.loads((folder / "build.json").read_text(encoding="utf-8-sig"))
        require(
            build == json.loads((ROOT / "gameplay/package.json").read_bytes())["build"], "Incorrect package"
        )
        require(
            measured["peak_to_peak_ms"] <= 55 and measured["buffer_underruns"] == 0, "Unstable mixer timing"
        )
        capture = ROOT / "gameplay/board_mix.wav"
        shutil.copyfile(wav, capture)
        meta = {
            "status": "PASS",
            "game": "Windows Development",
            "hero": "BruceLee",
            "build": build,
            "timing": measured,
            "trace_sha256": sha(log),
            "test": test["fullTestPath"],
            "maximum_peak_dbtp": round(float(tp), 3),
            "reference_sha256": sha(sampler),
            "mix_sha256": sha(capture),
            "mix_rate": sr,
            "channels": recording.shape[1],
            "onsets_rate": RATE,
            "events": results,
        }
        if baseline:
            earlier = json.loads(baseline.read_bytes())
            require(
                earlier["build"]["executable"] == build["executable"]
                and earlier["build"]["source"] == build["source"]
                and earlier["build"]["container"] != build["container"]
                and [e["name"] for e in earlier["events"]] == [e["name"] for e in results]
                and earlier["reference_sha256"] == meta["reference_sha256"],
                "Different game or cue plan",
            )
            meta["streaming_baseline"] = {
                **timing(earlier["events"]),
                "container": earlier["build"]["container"],
                "trace_sha256": earlier["trace_sha256"],
                "mix_sha256": earlier["mix_sha256"],
            }
        (ROOT / "gameplay/mixer.json").write_text(
            json.dumps(meta, indent=2) + "\n", encoding="utf8", newline="\n"
        )
    print("Verified 27 live one-shots", round(float(tp), 2), "dBTP")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--references", type=Path, default=ROOT / "scratch/mix-references")
    parser.add_argument("--release", action="store_true")
    parser.add_argument(
        "--baseline", type=Path, help="Optional verified submix JSON from the initial streaming cook"
    )
    args = parser.parse_args()
    report(args.folder, args.release, args.references, args.baseline)
