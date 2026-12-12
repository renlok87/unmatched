"""Deterministic Foley for #17. All sources are synthesized here, no sample packs or voice models."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys
import wave

import numpy as np
from scipy import signal

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT.parents[2] / "tools/audio"))
import sfx_build as fx
from sfx_build import SR, fade, filt, mix, rng_for, t

OUT = ROOT / "export/audio/final/sfx"


def peak(x):
    return x / max(1e-9, np.max(np.abs(x)))


def body(x, drive):
    # Soften attacks before the bank's 2 ms lookahead limiter.
    return np.tanh(peak(x) * drive)


class Foley:
    def __init__(self, key):
        self.r = rng_for("Huntsman/" + key)
        self.tuning = self.r.uniform(0.90, 1.08)

    def friction(self, duration, lo, hi, rise, decay):
        sec = t(duration)
        sound = filt(self.r.standard_normal(len(sec)), "bandpass", [lo, hi])
        return peak(sound * (1 - np.exp(-sec / rise)) * np.exp(-sec / decay))

    def fabric(self, seconds):
        sec = t(seconds)
        # A rippled amplitude envelope yields creases instead of steady white noise.
        grain = np.abs(filt(self.r.normal(size=len(sec)), "lowpass", 105))
        shush = self.friction(seconds, 340, 4400, 0.024, 0.096)
        rub = self.friction(seconds, 155, 780, 0.012, 0.165)
        return peak((shush + 0.65 * rub) * (0.055 + grain))

    def modes(self, seconds, freqs, loss):
        sec = t(seconds)
        y = np.zeros_like(sec)
        for j, freq in enumerate(freqs):
            f = freq * self.tuning * self.r.uniform(0.982, 1.018)
            phase = self.r.uniform(-np.pi, np.pi)
            amp = self.r.uniform(0.73, 1.2) * np.exp(-0.19 * j)
            vibration = np.sin(2 * np.pi * f * sec + phase)
            decay = np.exp(-sec * (1.0 + 0.12 * j) * self.r.uniform(0.79, 1.11) / loss)
            y += amp * vibration * decay
        return peak(y * (1.0 - np.exp(-sec / 0.0013)))

    def brass(self):
        return self.modes(0.19, [1501, 1722, 2451, 4218, 5660], 0.035)

    def wood(self):
        return self.modes(0.235, [222, 338, 537, 732, 1470, 1705, 1873], 0.036)

    def weight(self, seconds, pitch):
        sec = t(seconds)
        sweep = (pitch * self.tuning) * (1.0 + 1.32 * np.exp(-sec * 35))
        pulse = np.sin(2 * np.pi * np.cumsum(sweep) / SR)
        grain = filt(self.r.normal(size=len(sec)), "bandpass", [70, 370])
        return peak((1 - np.exp(-sec / 0.004)) * (pulse + 2.8 * grain) * np.exp(-sec / 0.09))

    def pass_by(self, seconds, freq, peak_time, width):
        sec = t(seconds)
        y = np.zeros_like(sec)
        # Overlapping, progressively lower and wider bands, with a steep leading edge.
        drive = self.r.normal(size=len(sec))
        for position in np.linspace(0, seconds, 14):
            cutoff = freq * (1.18 - 0.67 * position / seconds)
            band = filt(drive, "bandpass", [cutoff * 0.52, cutoff * 1.72])
            y += band * np.exp(-(((sec - position) / 0.024) ** 2))
        return peak(y * np.exp(-(((sec - peak_time) / width) ** 2)))

    def room(self, x, seconds, drive=2.2):
        x = body(filt(x, "highpass", 48), drive)
        tail = filt(x, "lowpass", 4000)
        y = mix((x, 0, 0), (tail, -17, 0.018), (-tail, -19, 0.033), (tail, -24, 0.057))
        y = fx.reverb(y, 0.33, 0.047, "Huntsman-reflections")
        return fade(y[: int(seconds * SR)], 0.001, 0.05)

    def lunge(self):
        # Air passes before contact at 7/24 s. No impact is printed into the swish.
        time = self.r.uniform(0.170, 0.197)
        return self.room(
            mix(
                (self.fabric(0.225), -7, 0),
                (self.brass(), -24, 0.042),
                (self.pass_by(0.32, 366 * self.tuning, time, 0.087), 0, 0.004),
                (self.pass_by(0.31, 1970 * self.tuning, time + 0.026, 0.053), -1, 0.004),
                (self.pass_by(0.31, 4090, time + 0.043, 0.035), -8, 0.004),
            ),
            0.352,
        )

    def hit(self):
        edge = self.modes(0.43, [615, 869, 1394, 1876, 2684, 3011, 4026], 0.071)
        splinters = [
            (self.friction(0.064, 1240, 7160, 0.001, 0.012), self.r.uniform(-19, -9), self.r.uniform(0.034, 0.173))
            for _ in range(11)
        ]
        return self.room(
            mix(
                (self.friction(0.126, 625, 7180, 0.0005, 0.025), 0.0, 0.0),
                (self.wood(), -3, 0.004),
                (self.weight(0.435, 87), -1, 0.009),
                (self.friction(0.39, 160, 1580, 0.017, 0.101), -2, 0.012),
                (self.friction(0.255, 125, 1980, 0.003, 0.051), -2, 0.006),
                (edge, -5, 0.006),
                (self.fabric(0.26), -8, 0.043),
                *splinters,
            ),
            0.525,
            4.2,
        )

    def block(self):
        resonances = self.modes(0.46, [590, 885, 1061, 2172, 2770, 3077, 3549, 4894], 0.082)
        return self.room(
            mix(
                (self.friction(0.126, 1200, 7600, 0.0004, 0.026), 0.0, 0.0),
                (self.wood(), -5, 0.003),
                (resonances, -2, 0.002),
                (self.modes(0.32, [610, 918, 1405, 2276, 3007], 0.064), -5, 0.013),
                (-self.brass(), -9, self.r.uniform(0.022, 0.044)),
                (self.friction(0.164, 1630, 4100, 0.017, 0.055), -6, 0.037),
                (self.weight(0.22, 159), -7, 0.010),
            ),
            0.475,
        )

    def settle(self):
        # Two staggered contacts and a loose buckle. Leave room for the separate dissolve cue.
        fall = self.r.uniform(0.62, 0.685)
        return self.room(
            mix(
                (self.fabric(0.42), -9, 0.0),
                (self.pass_by(0.52, 531, 0.26, 0.16), -12, 0.04),
                (self.brass(), -14, 0.165),
                (self.fabric(0.32), -7, 0.297),
                (self.wood(), -13, 0.355),
                (self.weight(0.36, 95), -7, 0.36),
                (self.fabric(0.39), -5, fall - 0.10),
                (self.weight(0.54, 69), 0.0, fall),
                (self.friction(0.345, 110, 1900, 0.002, 0.089), -3, fall + 0.006),
                (self.wood(), -7, fall + 0.054),
                (self.brass(), -12, fall + 0.097),
                (self.brass(), -18, fall + 0.174),
                (self.fabric(0.35), -12, fall + 0.20),
            ),
            1.283,
            3.15,
        )


BANKS = {
    "CMB-LUNGE-HUNTSMAN": ("combat", 3, Foley.lunge),
    "CMB-HIT-HUNTSMAN": ("combat_hit", 3, Foley.hit),
    "CMB-BLOCK-HUNTSMAN": ("combat", 2, Foley.block),
    "DTH-HUNTSMAN": ("death", 2, Foley.settle),
}


def build():
    OUT.mkdir(exist_ok=True, parents=True)
    report = []
    for bank, (group, count, generate) in BANKS.items():
        variants = [generate(Foley(f"{bank}_{i:02d}")) for i in range(1, count + 1)]
        fx.recipe(bank, group)(lambda batch=variants: batch)
        item = fx.build(bank, OUT)
        for data in item["variants"]:
            file = OUT / data["file"]
            with wave.open(str(file), "rb") as wav:
                assert (wav.getframerate(), wav.getsampwidth(), wav.getnchannels()) == (48000, 2, 1)
                samples = np.frombuffer(wav.readframes(wav.getnframes()), dtype="<i2") / 32768.0
            tp = 20 * np.log10(np.abs(signal.resample_poly(samples, 4, 1)).max())
            # Protect intersample peaks with extra headroom for the UE codec.
            if tp > -1.5:
                fx.write_wav16(file, samples * 10 ** ((-1.5 - tp) / 20))
                with wave.open(str(file), "rb") as wav:
                    samples = np.frombuffer(wav.readframes(wav.getnframes()), dtype="<i2") / 32768.0
                tp = 20 * np.log10(np.abs(signal.resample_poly(samples, 4, 1)).max())
                data["m_max"] = round(fx.momentary_max(samples), 1)
            data["true_peak_4x_db"] = round(float(tp), 2)
            data["sha256"] = hashlib.sha256(file.read_bytes()).hexdigest()
            print(file.name, data["seconds"], data["m_max"], data["true_peak_4x_db"], flush=True)
        report.append(item)
    (OUT / "sfx.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    errors = [
        v["file"]
        for item in report
        for v in item["variants"]
        if abs(v["m_max"] - item["target_m_max"]) > 1.0 or v["true_peak_4x_db"] > -1.0
    ]
    if errors:
        raise ValueError(f"Out of mix tolerance: {errors}")
    return report


if __name__ == "__main__":
    build()
