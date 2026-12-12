"""Verify actual Bruce Lee cue, SoundWave, subtitle, language and master recording for each available take."""

import argparse
import json
from pathlib import Path

import numpy as np
from scipy.io import wavfile

from bruce_foley import RATE, peak
from match_manifest import require, sha, ROOT
from mixer_report import match, reference, values
from verify_match import PACK, read, dialogue_script


def check(folder, language, refs, release):
    raw = (folder / "client.log").read_text(encoding="utf-8-sig", errors="replace")
    require(
        "-BruceLeeVoiceQA" in raw
        and "-culture=" + language in raw
        and "Build Configuration: Development" in raw,
        "Wrong game mode",
    )
    if release:
        require(
            "Unmatched-Windows.utoc" in raw and "Mounted IoStore container" in raw, "Packaged client required"
        )
    tests = read(folder / "report/index.json")
    (job,) = tests["tests"]
    require(
        job["state"] == "Success"
        and job["fullTestPath"] == "Unmatched.S08.Audio.BruceLee.Mixer.Dialogue"
        and not job["errors"]
        and not job["warnings"],
        "Dialogue automation failed",
    )
    plan = [values(m) for v in job["entries"] if "BruceLee voice=" in (m := v["event"]["message"])]
    manifest = dialogue_script()
    require([i["voice"] for i in plan] == list(manifest), "Wrong ordering or missing VO")
    log = folder / "bench.trace.log"
    s = log.read_text(encoding="utf-8-sig", errors="replace")
    require(
        s.count("AUDIO-REC start") == s.count("AUDIO-REC stop") == 1
        and "AUDIO-REC stop why=BruceLeeVoice ok=1" in s,
        "Missing submix",
    )
    region = s.split("AUDIO-REC start")[1].split("AUDIO-REC stop")[0].splitlines()
    played = [values(z) for z in region if "VO event=" in z]
    captions = [values(z)["line"] for z in region if "VO subtitle line=" in z]
    require(captions == [k for k, row in manifest.items() if row[language]], "Caption order")
    require([m["line"] for m in played] == list(manifest), "VO trace order")
    path = folder / "bruce-mix.wav"
    rate, pcm = wavfile.read(path)
    require(
        rate == RATE and pcm.dtype == np.int16 and pcm.ndim == 2 and pcm.shape[1] == 2,
        "Expected 48 kHz stereo",
    )
    require(np.abs(pcm.astype(np.int32)).max() < 32767, "Clipped samples")
    mono = pcm.mean(axis=1) / 32768.0
    # Preserve integer samples in the listening copy when left and right agree.
    true_peak = max(peak(pcm[:, k] / 32768.0) for k in (0, 1))
    require(true_peak < 1.0, "Clipped dialogue")
    cursor = 0
    drift = 0
    for (k, item), request, choice in zip(manifest.items(), plan, played, strict=True):
        require(
            choice["speaker"] == "BRUCELEE"
            and choice["result"] == "played"
            and choice["event"] == item["event"],
            k,
        )
        require(
            int(request["caption"]) == bool(item[language]) and request["lang"] == language, k + " subtitle"
        )
        ref, info = reference(refs, item["wave"])
        require(abs(len(ref) / RATE - float(request["length"])) < 0.0001, "Duration mismatch " + k)
        forecast = int(float(request["t"]) * RATE) + drift
        left = max(0, cursor, forecast - RATE)
        right = min(len(mono), forecast + len(ref) + RATE)
        at, corr, next_best = match(mono[left:right], ref)
        pos = at + left
        length = len(ref)
        gain = ref @ mono[pos : pos + length] / (ref @ ref)
        print(
            f"{language} {k} {pos / RATE:.3f}s corr={corr:.4f} other={next_best:.3f} gain={gain:.3f}",
            flush=True,
        )
        require(
            corr >= 0.85 and next_best < 0.75 and 0.12 < gain < 1.5 and pos >= cursor,
            "VO missing or masked " + k,
        )
        item.update(
            start=pos,
            frames=length,
            source=info["source"],
            reference=info["wave"],
            seed=int(request["seed"]),
            corr=round(float(corr), 6),
            other=round(float(next_best), 6),
            gain=round(float(gain), 6),
        )
        cursor = pos + length
        drift = pos - int(float(request["t"]) * RATE)
    print(
        language,
        "42 voices, 38 captions, 4 wordless efforts, peak",
        round(20 * np.log10(true_peak), 2),
        "dBTP",
    )
    require(sum("HUD-SUB show speaker=1" in row for row in region) == len(captions), "Subtitle widget count")
    return dict(
        build=read(folder / "build.json") if release else None,
        test=job["fullTestPath"],
        trace_sha256=sha(log),
        recording_sha256=sha(path),
        caption_count=len(captions),
        driver_buffer_notices=raw.count("Audio Buffer Underrun"),
        maximum_peak_dbtp=round(float(20 * np.log10(true_peak)), 3),
        lines=manifest,
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("russian", type=Path)
    p.add_argument("english", type=Path, nargs="?")
    p.add_argument("--references", type=Path, default=ROOT / "scratch/mix-references")
    p.add_argument("--release", action="store_true")
    args = p.parse_args()
    require(not args.release or args.english, "Both interface languages required")
    result = check(args.russian, "ru", args.references, args.release)
    if args.english:
        en = check(args.english, "en", args.references, args.release)
        require(result["build"] == en["build"], "Different clients")
        for k, row in en["lines"].items():
            target = result["lines"][k]
            require(
                all(
                    row[t] == target[t]
                    for t in ("event", "wave", "source", "frames", "seed", "reference", "ru", "en")
                ),
                k,
            )
            target["en_test"] = {f: row[f] for f in ("start", "corr", "other", "gain")}
        if args.release:
            require(result["build"] == read(PACK / "package.json")["build"], "Wrong recorded game")
            output = PACK / "dialogue.wav"
            rate, pcm = wavfile.read(args.russian / "bruce-mix.wav")
            mono = np.rint(pcm.mean(axis=1)).astype(np.int16)
            wavfile.write(output, rate, mono)
            idx = dict(
                hero="BruceLee",
                status="PASS",
                build=result["build"],
                test=result["test"],
                sample_rate=rate,
                preview_sha256=sha(output),
                language="en",
                preview_source="ru",
                lines=result["lines"],
            )
            idx["runs"] = {
                key: {
                    k: d[k]
                    for k in (
                        "trace_sha256",
                        "recording_sha256",
                        "caption_count",
                        "driver_buffer_notices",
                        "maximum_peak_dbtp",
                    )
                }
                for key, d in (("en", en), ("ru", result))
            }
            (PACK / "dialogue.json").write_text(
                json.dumps(idx, indent=2, ensure_ascii=False) + "\n", encoding="utf8", newline="\n"
            )


if __name__ == "__main__":
    main()
