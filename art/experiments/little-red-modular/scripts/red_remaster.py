"""Reproduce selected take mastering from a local ElevenLabs PCM archive. Offline, read-only."""

import argparse
import hashlib
import json
import math
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from scipy.ndimage import uniform_filter1d, maximum_filter1d
from scipy import signal
import red_audio as red

SR = red.SR
ROOT = red.ROOT
sys.path.insert(0, str(ROOT.parents[2] / "tools/audio"))
from elevenlabs_vo import finish_and_measure  # noqa: E402


def sha(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()


def soft(x, n0, n1):
    x[:n0] *= np.sin(np.linspace(0, math.pi / 2, n0)) ** 2
    x[-n1:] *= np.cos(np.linspace(0, math.pi / 2, n1)) ** 2
    return x


def master(x, target, kind):
    y = x / red.amplitude(x)
    if kind in ("impact", "settle", "parry"):
        # smooth a sharply changing envelope before a lookahead peak limiter
        peak = maximum_filter1d(abs(y), int(0.011 * SR), mode="nearest")
        env = np.sqrt(np.maximum(0, uniform_filter1d(y * y, round(0.022 * SR), mode="nearest")))
        level = uniform_filter1d(np.maximum(peak * 0.31, env), round(0.007 * SR), mode="nearest")
        y = y / np.maximum(level, 0.023) ** (0.44 if kind != "parry" else 0.30)
    val, _ = red.loudness(y)
    y *= 10 ** ((target - val) / 20)
    for i in range(12):
        # smooth anticipatory gain, then remeasure rather than saturating the attack
        p = maximum_filter1d(np.abs(y), round(0.005 * SR), mode="nearest")
        control = uniform_filter1d(
            np.minimum(1, 0.635 / np.maximum(1e-7, p)), round(0.004 * SR), mode="nearest"
        )
        y = y * control
        val, pk = red.loudness(y)
        if abs(val - target) <= 0.14 and pk <= -2.55:
            break
        y *= 10 ** (np.clip(target - val, -5.0, 2.5) / 20)
    if abs(val - target) > 0.52 or pk > -2.12:
        raise ValueError(("crest target", kind, val, pk))
    return np.rint(y * 32767).astype("<i2")


def sound(item, originals, origin, dst):
    # V3 returned two channels. A decorrelated signal uses the more energetic
    # channel instead of averaging it with a possible phase-inverted copy.
    key, stem, target = item["key"], item["id"], item["target"]
    idx = int(stem[-2:]) - 1
    secs = item["samples"] / SR
    sr, buf = wavfile.read(origin)
    assert sr == 48000 and buf.shape[1] == 2 and buf.dtype == np.int16
    a = buf.astype(float) / 32768
    cross = float(np.corrcoef(a.T)[0, 1])
    channel = "mid"
    y = a.mean(axis=1)
    if cross < 0.05:
        channel = int(np.argmax((a * a).sum(axis=0)))
        y = a[:, channel]
    y = signal.sosfilt(
        signal.butter(
            2, 46 if key not in ("idle", "card_eyes") else 110, btype="highpass", fs=SR, output="sos"
        ),
        y,
    )
    crop, lead, blend = item["crop_ms"], item["lead_ms"], item["layer_db"]
    size = round(secs * sr)
    start = round(crop * sr / 1000)
    off = round(lead * sr / 1000)
    x = np.zeros(size, dtype=float)
    n = min(len(y) - start, size - off)
    x[off : off + n] = y[start : start + n]
    soft(x[off : off + n], 24 if key in ["parry", "impact"] else 92, min(round(n * 0.23), 3168))
    assert channel == item["downmix"]
    if blend is not None and key != "reaction":
        layer = red.Sound(secs, stem)
        if key == "settle":
            layer.cloth(0.0, 0.4, 0.18)
            layer.ring(0.058 if idx else 0.130, 111, 0.44, 0.146, [1, 1.41, 2.17], 0.014, 0.1)
            layer.air(0.02, 0.51, 100, 620, 0.11, 0.22)
            layer.cloth(0.26, 0.623, 0.118)
            layer.air(0.470, 0.515, 300, 1650, 0.052, 0.33, 0.55)
            layer.air(0.670, 0.195, 700, 6700, 0.034, 0.07, 0.56)
            layer.ring(0.665, 138, 0.092, 0.068, [1, 1.336, 3.67, 6.22], 0.0019, 0.15)
            low = layer.mix
        else:
            low = layer.render(key)
        x += low * (red.rms(x) / red.rms(low)) * 10 ** (blend / 20)
    if key == "settle":
        _, reed = wavfile.read(originals / f"FX-LITTLERED-BASKET_{2 if idx == 0 else 3:02}.wav")
        trail = reed.astype(float).mean(axis=1) / 32768
        start_reed = (562 if idx == 0 else 663) * 48
        trail = trail[: len(x) - start_reed]
        x[start_reed : start_reed + len(trail)] += trail * red.rms(x) / red.rms(trail) * 0.089
    if key == "reaction":
        # Punctuate the first few milliseconds even when the cloth trail is quiet.
        action = red.Sound(secs, stem)
        action.clasp(0.004, 0.098, 0.1)
        action.cloth(0.015, 0.18, 0.12)
        x += action.mix * (red.rms(x) / red.rms(action.mix)) * 10 ** (blend / 20)
    if key in ("impact", "settle"):
        x = signal.sosfilt(
            signal.butter(2, 6300 if key == "impact" else 5200, btype="lowpass", fs=SR, output="sos"), x
        )
        ratio = 0.56 if key == "impact" else 0.40
        tail = signal.sosfilt(signal.butter(2, 940, btype="lowpass", fs=SR, output="sos"), x)
        x = (1 - ratio) * x + ratio * tail
    if key in ("basket", "card_basket", "reaction"):
        x = signal.sosfilt(signal.butter(2, 7700, btype="lowpass", fs=SR, output="sos"), x)
    if key in ("victory", "card_eyes") and idx == 0:
        x = signal.sosfilt(signal.butter(2, 6500, btype="lowpass", fs=SR, output="sos"), x)
    x = soft(x, 18, 512)
    out = master(x, target, key)
    wavfile.write(dst, sr, out)

    red.measure(dst, target)


def voice(item, origin, dst):
    pcm = origin
    if item["crop_ms"]:
        rate, data = wavfile.read(origin)
        a, b = item["crop_ms"]
        pcm = dst.with_suffix(".cut.wav")
        wavfile.write(pcm, rate, data[round(a * rate / 1000) : round(b * rate / 1000)])
    # The longer pause in the second new idle line is part of the selected reading.
    limit = 2.0 if item["id"] == "LITTLERED-IDLE-04" else 1.96
    finish_and_measure(pcm, dst, 3 if item["key"] in {"VICTORY", "DEFEAT"} else limit)


def verify(originals):
    rows = json.loads((ROOT / "audio/performance.json").read_bytes())["takes"]
    if not __debug__ or len(rows) != 66 or len({t["chosen"] for t in rows}) != 66:
        raise ValueError("Run with the 66 selected takes and assertions enabled")
    with tempfile.TemporaryDirectory(prefix="lr23-remaster-") as private:

        def check(t):
            path = originals / (t["chosen"] + ".wav")
            dst = Path(private) / (t["name"] + ".wav")
            assert sha(path) == t["source_sha256"], path
            if t["kind"] == "VO":
                voice(t, path, dst)
            else:
                sound(t, originals, path, dst)
            assert sha(dst) == t["sha256"] == sha(ROOT / "audio" / t["file"]), t["id"]

        with ThreadPoolExecutor(max_workers=3) as pool:
            list(pool.map(check, rows))
    print("PASS. Reproduced all 66 masters byte for byte.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "originals", type=Path, help="Local folder containing the original stereo SFX and mono voice WAVs"
    )
    verify(parser.parse_args().originals)
