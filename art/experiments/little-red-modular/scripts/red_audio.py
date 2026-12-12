"""Little Red Foley. Deterministic synthesis from noise, damped modes and impulses.
No stock samples or other fighters' sounds are required.
"""

from __future__ import annotations

from red_output import write_text
import hashlib
import json
from pathlib import Path
import re
import subprocess
import zlib

import numpy as np
from scipy import signal
from scipy.io import wavfile

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "export/audio"
REPORT = ROOT / "work/foley.json"
BANK = ROOT.parents[2] / "unreal/Unmatched/Source/Unmatched/S08/S08LittleRedAudioBankData.inl"
UE = "/Game/Experiments/LittleRedModular/Audio"
SR = 48000
# Bank ID, variations, length in seconds, EBU R128 momentary max target.
SOUNDS = {
    "step": ("BRD-STEP-LITTLERED", 5, 0.223, -24),
    "swing": ("CMB-LUNGE-LITTLERED", 3, 0.337, -16),
    "impact": ("CMB-HIT-LITTLERED", 3, 0.553, -12),
    "parry": ("CMB-BLOCK-LITTLERED", 2, 0.482, -16),
    "settle": ("DTH-LITTLERED", 2, 1.286, -12),
    "basket": ("FX-LITTLERED-BASKET", 3, 0.459, -17),
}


def seed(key):
    return np.random.default_rng(zlib.crc32(("red-willow/" + key).encode()))


def rate(x):
    return signal.resample_poly(x, 4, 1, window=("kaiser", 10.0))


def amplitude(x):
    return max(np.max(np.abs(x)), 1e-12)


def rms(x):
    return max(float(np.mean(x * x)) ** 0.5, 1e-10)


def loudness(x):
    # A full 400 ms integration window even for the shortest board movement.
    data = np.pad(x, (0, SR // 2)).astype("<f4").tobytes()
    log = subprocess.run(
        [
            "ffmpeg",
            "-nostats",
            "-v",
            "verbose",
            "-f",
            "f32le",
            "-ar",
            str(SR),
            "-ac",
            "1",
            "-i",
            "pipe:0",
            "-af",
            "ebur128=peak=true:framelog=verbose",
            "-f",
            "null",
            "-",
        ],
        input=data,
        capture_output=True,
        check=True,
    ).stderr.decode(errors="replace")
    ms = re.findall(r"\bM:\s*(-?[0-9.]+)", log)
    pk = re.findall(r"\bPeak:\s*(-?[0-9.]+) dBFS", log)
    if not ms or not pk:
        raise ValueError("No loudness/true peak reading from FFmpeg")
    return max(map(float, ms)), float(pk[-1])


class Sound:
    def __init__(self, duration, identity):
        self.mix = np.zeros(round(duration * SR))
        self.rng = seed(identity)
        self.r = self.rng.uniform
        self.t = np.arange(len(self.mix)) / SR
        self.pitch = self.r(0.85, 1.151)

    def air(self, t0, span, hz0, hz1, level, crest=0.32, grain=0.25):
        # A moving fabric edge has a slow body and a short, brighter leading edge.
        t = self.t - t0
        u = np.clip(t / span, 0, 1)
        nu = np.interp(u, [0, crest, 1], [0, 0.5, 1])
        env = np.sin(np.pi * nu) ** 1.65
        knots = np.arange(0, self.t[-1] + 0.018, 0.007)
        shape = np.interp(self.t, knots, self.r(1 - grain, 1 + grain, len(knots)))
        freqs = (hz0 * self.pitch, min(19300, hz1 * self.pitch))
        noise = signal.sosfilt(
            signal.butter(3, freqs, btype="bandpass", fs=SR, output="sos"), self.rng.standard_normal(len(t))
        )
        self.mix += level * shape * env * noise / rms(noise)

    def ring(self, at, base, level, tail, ratios, attack=0.0012, sag=0):
        t = np.maximum(0, self.t - at)
        ramp = 1 - np.exp(-t / attack)
        for k, rel in enumerate(ratios):
            f = base * self.pitch * rel * self.r(0.985, 1.015)
            phase = 2 * np.pi * f * (t + sag * 0.016 * (1 - np.exp(-t / 0.016)))
            self.mix += (
                level
                * ramp
                * np.sin(phase + self.r(-0.35, 0.35))
                * np.exp(-t * (1 + 0.35 * k) / tail)
                / (1 + 0.59 * k)
            )

    def wicker(self, at, gain, n=5):
        delta = 0
        for _ in range(n):
            g = gain * self.r(0.55, 1.14)
            self.air(at + delta, self.r(0.019, 0.052), 850, 5800, 0.22 * g, 0.11, 0.48)
            self.ring(at + delta, self.r(345, 710), 0.78 * g, 0.017, [1, 1.52, 2.86, 4.78], sag=-0.28)
            delta += self.r(0.012, 0.034)

    def clasp(self, at, level, decay=0.098):
        freq = self.r(1040, 1160)
        self.ring(at, freq, level, decay, [1, 1.469, 2.477, 3.935, 5.992, 8.73])
        self.ring(at + 0.0043, freq * 1.014, 0.43 * level, decay * 0.97, [1, 2.47, 4.12, 6.23])
        self.air(at, 0.032, 2130, 12000, level * 0.57, 0.09)

    def cloth(self, at, length, gain):
        self.air(at, length, 170, 1240, gain, 0.41, 0.35)
        self.air(at + 0.033, length * 0.84, 1250, 4450, gain * 0.39, 0.44, 0.54)
        self.air(at + 0.05, length * 0.76, 5120, 11300, 0.105 * gain, 0.30, 0.43)

    def contact(self, at, gain):
        self.ring(at, 83, gain, 0.079, [1, 1.78, 2.681], 0.002, 0.97)
        self.air(at, 0.169, 48, 366, gain * 0.61, 0.119, 0.18)
        self.air(at, 0.102, 330, 1480, gain * 0.36, 0.097)
        self.ring(at + 0.005, 245, 0.47 * gain, 0.047, [1, 2.15, 3.38, 5.9], 0.001, 0.21)

    def render(self, kind):
        if kind == "step":
            # DE-013 slate/felt moves a single space. No heel strike or double trigger.
            self.air(0, 0.077, 76, 405, 0.24, 0.15)
            self.ring(0.002, self.r(97, 151), 0.78, 0.036, [1, 1.78, 3.266], sag=0.42)
            self.ring(0.003, self.r(348, 443), 0.35, 0.018, [1, 2.37, 5.91], sag=0.08)
            self.air(0.004, 0.105, 680, 2430, 0.084, 0.21, 0.36)
            self.wicker(self.r(0.033, 0.067), self.r(0.028, 0.066), 3)
            self.cloth(0.016, self.r(0.115, 0.177), 0.053)
        elif kind == "swing":
            crest = self.r(0.56, 0.66)
            self.cloth(0, 0.259, 0.295)
            self.air(self.r(0.03, 0.06), 0.252, 96, 521, 0.63, crest, 0.11)
            self.air(0.079, 0.224, 520, 1782, 0.36, crest + 0.053, 0.15)
            self.air(0.095, 0.194, 2220, 7020, 0.154, crest + 0.086, 0.22)
            self.wicker(0.015, 0.092, 3)
            self.clasp(0.036, 0.059, 0.047)
        elif kind == "impact":
            self.contact(0, 1.03)
            self.air(0, 0.055, 1100, 6810, 0.42, 0.081, 0.11)
            self.air(0, 0.025, 4300, 15200, 0.37, 0.075)
            self.ring(0.002, 449, 0.46, 0.064, [1, 1.932, 3.31, 5.28, 8.5], 0.0008, 0.18)
            self.ring(0.007, 1736, 0.14, 0.065, [1, 1.282, 1.943, 3.51, 4.85])
            self.cloth(0.022, 0.223, 0.111)
            # Two staggered resonances and scattered debris extend the body of
            # the cue. Keep its leading transient exactly on the notify.
            self.ring(0.015, 176, 0.27, 0.113, [1, 1.415, 2.48, 3.61], 0.006, 0.08)
            self.air(0.022, 0.188, 94, 511, 0.183, 0.18, 0.32)
            self.air(self.r(0.043, 0.078), 0.172, 720, 2210, 0.076, 0.18, 0.46)
            self.ring(self.r(0.033, 0.043), 901, 0.108, 0.062, [1, 1.606, 2.98], 0.002, 0.034)
            self.cloth(0.071, self.r(0.212, 0.305), 0.139)
            self.wicker(self.r(0.068, 0.121), 0.164, 6)
        elif kind == "parry":
            self.contact(0.003, 0.48)
            self.air(0, 0.076, 1480, 11940, 0.42, 0.058)
            self.ring(0.001, 687, 0.51, 0.121, [1, 1.62, 2.72, 4.63, 6.81, 9.29], 0.0006)
            self.ring(0.004, 1215, 0.32, 0.065, [1, 1.87, 2.78, 4.19, 7.24], 0.0007, -0.09)
            self.clasp(0.034, 0.152, 0.074)
            self.air(0.01, 0.20, 3530, 7810, 0.12, 0.29)
            self.cloth(0.045, 0.237, 0.141)
        elif kind == "basket":
            # The rim rubs, then settles under the folded linen. Separate the
            # short dry reed ticks from the lower hollow response of the basket.
            shift = self.r(0.116, 0.171)
            self.air(0, 0.158, 403, 2360, 0.08, 0.23, 0.54)
            self.air(0.003, 0.152, 3500, 11300, 0.032, 0.28, 0.66)
            self.cloth(0.012, self.r(0.246, 0.353), 0.137)
            for start, count, energy in [(0.011, 6, 0.19), (shift, 4, 0.128), (shift + 0.102, 3, 0.076)]:
                at = start
                for _ in range(count):
                    self.air(at, self.r(0.008, 0.039), 820, 6250, energy * self.r(0.085, 0.35), 0.15, 0.5)
                    self.ring(
                        at,
                        self.r(298, 638),
                        energy * 1.65,
                        self.r(0.008, 0.021),
                        [1, 1.61, 3.05, 4.36],
                        attack=0.0013,
                        sag=-0.12,
                    )
                    at += self.r(0.004, 0.029)
            self.ring(shift, self.r(201, 244), 0.253, 0.026, [1, 1.79, 2.91, 4.22, 6.82], 0.001, 0.15)
            self.air(shift - 0.009, 0.123, 151, 630, 0.084, 0.17)
            self.clasp(shift + 0.052, 0.051, 0.050)
        elif kind == "settle":
            # The fabric begins to move before the lowest pose (frame 25).
            self.cloth(0, 0.553, 0.132)
            self.clasp(0.142, 0.063, 0.099)
            self.wicker(0.305, 0.095)
            self.air(0.30, 0.621, 112, 539, 0.135, 0.61)
            self.cloth(0.449, 0.633, 0.245)
            self.contact(0.773, 0.65)
            self.wicker(0.824, 0.226, 6)
            self.contact(24 / 24, 0.82)
            self.air(1.0, 0.111, 385, 2470, 0.28, 0.091)
            self.clasp(1.031, 0.134, 0.089)
            self.wicker(1.04, 0.198, 6)
        else:
            raise ValueError(kind)
        # Very short early reflections give the mono cue some physical space.
        dry = self.mix.copy()
        for ms, amount in ((6.7, 0.16), (11.4, -0.102), (19.3, 0.086), (37.2, 0.059), (44.8, -0.041)):
            delay = round(self.r(0.85, 1.15) * ms * SR / 1000)
            self.mix[delay:] += dry[:-delay] * amount
        y = signal.sosfilt(signal.butter(2, 41, btype="highpass", output="sos", fs=SR), self.mix)
        y[-1200:] *= np.linspace(1, 0, 1200) ** 2
        y[:21] *= np.linspace(0, 1, 21)
        return y


def master(x, target, kind):
    # Control transients before final PCM quantisation; no hard clipping.
    y = x / amplitude(x)
    # Spread a short, high-crest contact over the decaying room response.
    # A 6 ms look-ahead protects the attack. Local RMS smoothing preserves the grain
    # of the tail instead of pinning the whole transient against a soft clipper.
    if kind == "impact":
        from scipy.ndimage import maximum_filter1d, uniform_filter1d

        peak = maximum_filter1d(abs(y), int(0.012 * SR), mode="nearest")
        env = np.sqrt(np.maximum(0.0, uniform_filter1d(y * y, int(0.016 * SR), mode="nearest")))
        follower = np.maximum(0.37 * peak, env)
        follower = uniform_filter1d(follower, int(0.008 * SR), mode="nearest")
        for floor in (0.027, 0.019, 0.013):
            controlled = y / np.maximum(follower, floor) ** 0.82
            val, _ = loudness(controlled)
            wet = controlled * (10 ** ((target - val) / 20))
            # A continuous knee is engaged only above 0.532. Retain low and
            # medium samples without changing their phase or spectrum.
            excess = np.maximum(abs(wet) - 0.532, 0.0)
            wet = np.sign(wet) * (np.minimum(abs(wet), 0.532) + 0.143 * np.tanh(excess / 0.143))
            val, pk = loudness(wet)

            if pk + target - val <= -2.15:
                wet *= 10 ** ((target - val) / 20)
                return np.rint(wet * 32767).astype("<i2")
        raise ValueError("Extreme contact peak")
    gain = 0.8
    for _ in range(11):
        wet = np.tanh(y * gain)
        wet *= 0.73 / amplitude(rate(wet))
        val, pk = loudness(wet)
        if val >= target - 0.1 and pk + target - val <= -2.5:
            break
        gain *= 1.37
    wet *= 10 ** ((target - val) / 20)
    if amplitude(rate(wet)) > 0.86:
        raise ValueError(f"Cannot meet crest factor goal for {target}")
    return np.rint(wet * 32767).astype("<i2")


def measure(p, target):
    sr, x = wavfile.read(p)
    if sr != SR or x.ndim != 1 or x.dtype != np.int16 or np.abs(x.astype(float)).max() >= 32767:
        raise ValueError(p)
    y = x.astype(float) / 32768
    val, peak = loudness(y)
    if abs(val - target) > 0.6 or peak > -2.0 or np.max(np.abs(y[[0, -1]])) > 0.0001:
        raise ValueError((p, val, peak))
    onset = np.flatnonzero(abs(y) > 0.008)
    if not len(onset) or onset[0] > SR * 0.07:
        raise ValueError(f"Silent lead-in: {p}")
    # Catch flattened transients below full scale as well as PCM overload.
    active = np.count_nonzero(np.abs(x) > 1000)
    near_peak = np.count_nonzero(np.abs(y) >= 0.995 * amplitude(y))
    if active == 0 or near_peak / active > 0.01:
        raise ValueError(("Sustained peak", p, near_peak, active))
    return dict(
        active_samples=int(active),
        near_peak_samples=int(near_peak),
        near_peak_percent=round(float(100 * near_peak / active), 4),
        samples=len(x),
        m_max_lufs=val,
        true_peak_dbtp=peak,
        onset_ms=round(onset[0] * 1000 / SR, 2),
        sha256=hashlib.sha256(p.read_bytes()).hexdigest(),
    )


def build():
    DEST.mkdir(exist_ok=True, parents=True)
    sounds = {}
    rows = []
    imports = []
    audition = []
    for kind, (bank, count, duration, target) in SOUNDS.items():
        data = []
        paths = []
        for i in range(1, count + 1):
            name = f"{bank}_{i:02d}"
            p = DEST / (name + ".wav")
            x = master(Sound(duration, name).render(kind), target, kind)
            wavfile.write(p, SR, x)
            info = measure(p, target)
            ue_name = "SW_" + name.replace("-", "_")
            data.append(dict(name=ue_name, **info))
            paths.append(UE + "/" + ue_name + "." + ue_name)
            imports.append(dict(name=ue_name, src=p.as_posix(), dest=UE, loop=False))
            audition.extend((x, np.zeros(round(0.148 * SR), dtype=x.dtype)))
        sounds[bank] = data
        rows.append(f'S08_AUDIO_BANK(TEXT("{bank}"), TEXT("{"|".join(paths)}"))')
        print(bank, [(i["m_max_lufs"], i["true_peak_dbtp"]) for i in data], flush=True)
    hashes = [v["sha256"] for g in sounds.values() for v in g]
    if len(set(hashes)) != len(hashes):
        raise ValueError("Duplicate variants")
    write_text((DEST / "import.json"), json.dumps(imports, indent=2) + "\n", encoding="utf-8")
    source = "// Generated by art/experiments/little-red-modular/scripts/red_audio.py.\n"
    source += "\n".join(sorted(rows)) + "\n"
    write_text((DEST / "bank.inl"), source, encoding="utf-8", newline="\n")
    if not BANK.is_file() or BANK.read_text(encoding="utf-8") != source:
        raise ValueError(f"Reconcile {DEST / 'bank.inl'} with {BANK} before importing")
    wavfile.write(DEST / "audition.wav", SR, np.concatenate(audition))
    report = dict(
        source="Original local synthesis • red_audio.py",
        external_samples=0,
        rate_hz=SR,
        channels=1,
        pcm_bits=16,
        variations=len(hashes),
        ue_dest=UE,
        banks=sounds,
    )
    write_text(REPORT, json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    build()
