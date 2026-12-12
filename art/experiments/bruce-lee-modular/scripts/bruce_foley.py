"""Bruce Lee's mono Foley and card accents. All audio is synthesized locally.

48 kHz rendering, 400 ms K-weighted loudness, short early reflections and an
oversampled peak guard. No recordings, voice models, web service or API keys.
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess

import numpy as np
from scipy import signal
from scipy.io import wavfile

from ensemble import ROOT, UE_ROOT

RATE = 48000
OUT = ROOT / "export/foley"
GAMEPLAY = ROOT / "gameplay"
BANK = ROOT.parents[2] / "unreal/Unmatched/Source/Unmatched/S08/S08BruceLeeAudioBankData.inl"
MIX = ROOT / "work/foley.json"
HZ = 2 * np.pi

# Event, number of unique takes, duration, EBU R128 max momentary loudness.
CUES = {
    "step": ("BRD-STEP-BRUCELEE", 5, 0.218, -24),
    "lunge": ("CMB-LUNGE-BRUCELEE", 4, 0.294, -16),
    "hit": ("CMB-HIT-BRUCELEE", 4, 0.432, -12),
    "block": ("CMB-BLOCK-BRUCELEE", 3, 0.399, -16),
    "death": ("DTH-BRUCELEE", 3, 1.25, -12),
    "jkd": ("FX-BRUCELEE-JKD", 3, 0.387, -17),
    "water": ("FX-BRUCELEE-WATER", 3, 0.617, -17),
    "inch": ("FX-BRUCELEE-INCH", 2, 0.47, -16),
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def unit(x):
    return x / np.maximum(np.sqrt(np.mean(x * x)), 1e-12)


def band(x, lo, hi):
    return signal.sosfilt(signal.butter(3, [lo, hi], btype="bandpass", fs=RATE, output="sos"), x)


def wave(times, hz, phase=0.0):
    return np.sin(phase + (HZ / RATE) * np.cumsum(np.broadcast_to(hz, times.shape)))


class Take:
    def __init__(self, slug, seconds, variant):
        seed = int(sha(("BruceLee/Foley/v1/" + slug).encode())[:16], 16)
        self.rng = np.random.default_rng(seed)
        self.val = self.rng.uniform
        self.take = variant
        self.voice = (1.0, 0.932, 1.074, 0.975, 1.019)[variant - 1] * self.val(0.98, 1.02)
        self.time = np.arange(round(RATE * seconds)) / RATE
        self.sound = np.zeros_like(self.time)

    def noise(self, n, low, high):
        return unit(band(self.rng.normal(size=n), low * self.voice, high * self.voice))

    def pulse(self, at, seconds, gain, generator):
        start = round(at * RATE)
        n = min(len(self.sound) - start, round(seconds * RATE))
        if n < 2:
            raise ValueError("Event outside clip")
        t = self.time[:n]
        a = generator(t)
        # Every layer stops at a zero crossing, even when cut to a game cue.
        self.sound[start : start + n] += gain * a * np.minimum(1, (t[-1] - t) / 0.005)

    def friction(self, at, span, level, hz0, hz1, up, decay, rumple=0.4):
        def sound(t):
            env = (1 - np.exp(-t / up)) * np.exp(-t / decay)
            ridges = np.tanh(self.noise(len(t), 27, 144))
            return self.noise(len(t), hz0, hz1) * env * (1 + rumple * ridges)

        self.pulse(at, span, level, sound)

    def bump(self, at, level, freq, tail, drop=0.65, attack=0.003):
        # Membrane tension relaxes after the first millimetres of travel.
        # Detuned shorter modes and a noisy excitation prevent a pitched tail.
        freq *= self.voice * self.val(0.965, 1.035)

        def tone(t):
            x = np.zeros_like(t)
            for rel, amp, damping in ((1, 1, 1), (1.53, 0.56, 1.53), (2.46, 0.32, 2.48), (3.66, 0.17, 2.83)):
                partial = freq * rel * self.val(0.98, 1.02)
                falling = partial * (1 + drop * np.exp(-t / 0.023))
                x += amp * wave(t, falling, self.val(-0.92, 0.92)) * np.exp(-damping * t / tail)
            x += self.noise(len(t), freq * 0.79, freq * 3.3) * 0.79 * np.exp(-1.43 * t / tail)
            return (1 - np.exp(-t / attack)) * x

        self.pulse(at, 6 * tail, level, tone)

    def rush(self, at, span, level, peak=0.60, tilt=1.0):
        def sound(t):
            u = t / span
            arc = np.interp(u, [0, peak, 1], [0, 0.5, 1])
            env = np.sin(np.pi * arc) ** 1.6
            drift = self.val(0.84, 1.08) * tilt
            tightness = self.val(0.72, 1.2)
            grain = self.rng.normal(size=len(t))
            current = 0
            for pos in np.linspace(0, 1, 11):
                center = drift * (240 + 1250 * (1 - pos) ** 1.7)
                w = np.exp(-(((pos - u) / 0.106) ** 2))
                part = band(grain, center * 0.39, center * (2.1 + tightness))
                current += unit(part) * w
            vortices = self.noise(len(t), 52, 146)
            hiss = self.noise(len(t), 2800, 7950) * np.exp(-(((u - peak + 0.10) / 0.23) ** 2))
            return (current + 0.13 * hiss) * env * (1 + 0.13 * np.tanh(vortices)) + 0.48 * vortices * env**2

        self.pulse(at, span, level, sound)

    def knit(self, at, span, level):
        # A sleeve unrolls in small successive creases. The faster creases
        # have shorter delays and more high-frequency detail.
        self.friction(at, span, level * 0.47, 415, 3300, 0.013, span * 0.45, 0.85)
        for u in np.sort(self.val(0.01, 0.69, 8)):
            self.friction(
                at + span * u,
                span * 0.30,
                level * self.val(0.42, 0.87),
                940,
                7250,
                0.0013,
                self.val(0.005, 0.019),
            )

    def pad(self, at, gain, weight):
        self.bump(at, 1.05 * gain, 112 * weight, 0.069, 0.87)
        self.bump(at + 0.004, 0.71 * gain, 199 * weight, 0.037, 1.21)
        self.friction(at, 0.213, gain, 110, 645, 0.0018, 0.053)
        self.friction(at + 0.004, 0.091, 0.68 * gain, 636, 2600, 0.0007, 0.018)
        self.friction(at + 0.006, 0.085, 0.49 * gain, 2950, 9500, 0.0008, 0.013)

    def step(self):
        # Rubbery soft soles. Keep the little double tap quiet on the board.
        gap = self.val(0.032, 0.069)
        self.friction(0, 0.148, 0.45, 720, 3200, 0.008, 0.046)
        self.bump(0.006, 0.62, 151, 0.031, 0.31)
        self.friction(0.005, 0.082, 0.47, 368, 1240, 0.002, 0.012)
        self.bump(gap, 0.32, 217, 0.035, 0.29)
        self.friction(gap, 0.119, 0.5, 173, 943, 0.008, 0.04)
        self.friction(gap + 0.009, 0.104, 0.23, 1640, 5000, 0.011, 0.027, 0.72)
        if self.take in (2, 5):
            self.friction(0.058, 0.143, 0.47, 705, 1184, 0.015, 0.051, 0.86)
            self.pulse(
                0.09, 0.084, 0.18, lambda t: wave(t, 1050 + np.sin(t * 52) * 156) * np.sin(t * 37.4) ** 4
            )
        if self.take == 3:
            self.knit(0.032, 0.145, 0.29)

    def lunge(self):
        # Right wrist is fastest on frames 4-5. The impact is its own bank
        # and must be absent from a miss. Leave space before 7/24 s.
        self.knit(0.004, 0.129, 0.39)
        self.rush(0.059, 0.23, 1.06, peak=self.val(0.5, 0.696), tilt=self.val(0.82, 1.32))
        self.friction(0.135, 0.148, 0.44, 1140, 4410, 0.027, 0.035, 0.38)
        self.knit(0.17, 0.105, 0.23)

    def hit(self):
        self.pad(0.001, 1.24, (1.06, 0.91, 1.12, 0.94)[self.take - 1])
        open_hand = self.take in (1, 3)
        self.friction(0.009, 0.18, 0.88 if open_hand else 0.29, 430, 6300, 0.001, 0.036)
        self.knit(0.010, 0.188, 0.50)
        self.bump(self.val(0.028, 0.047), 0.41 if open_hand else 0.76, 99, 0.070, 0.5)
        self.friction(0.030, 0.299, 0.43, 80, 440, 0.022, 0.091)
        self.rush(0.055, 0.245, 0.21, 0.18, 0.75)
        if self.take == 4:
            self.friction(0.101, 0.225, 0.289, 312, 1480, 0.010, 0.049)

    def block(self):
        # Palm clap and a soft off-axis brush. No generic shield ring.
        self.friction(0.001, 0.127, 1.14, 950, 5600, 0.0009, 0.017)
        self.bump(0.003, 0.78, 225, 0.031, 0.48)
        self.friction(0.006, 0.12, 1.2, 340, 1700, 0.0016, 0.032)
        self.bump(self.val(0.017, 0.030), 0.68, 172, 0.035, 0.78)
        self.knit(0.026, 0.17, 0.81)
        self.rush(0.044, 0.271, 0.42, 0.22, 1.48)

    def death(self):
        # React, plant, and lower the centre of mass. The hips drop through
        # frames 12-23 and the cloth settles on frames 24-30.
        self.friction(0.002, 0.39, 0.43, 260, 2540, 0.009, 0.110)
        self.bump(0.013, 0.41, 177, 0.053)
        self.knit(0.064, 0.355, 0.32)
        self.rush(0.225, 0.531, 0.30, 0.73, 0.76)
        self.knit(0.407, 0.39, 0.70)
        self.friction(0.469, 0.313, 0.47, 146, 1030, 0.063, 0.091)
        self.bump(0.591, 1.04, 92, 0.091, 0.65)
        self.friction(0.586, 0.33, 0.67, 93, 811, 0.007, 0.09)
        self.knit(0.643, 0.487, 0.49)
        self.bump(self.val(0.78, 0.83), 0.75, 125, 0.071, 0.35)
        self.friction(0.795, 0.408, 0.44, 103, 2200, 0.009, 0.104)

    def jkd(self):
        # Two brisk fabric stops at reveal, softer than the combat contact.
        for j, start in enumerate((0.0, self.val(0.093, 0.165))):
            self.rush(start, 0.177, 0.73 + j * 0.32, 0.48, 1.51 - 0.23 * j)
            self.knit(start + 0.033, 0.131, 0.63)
            self.bump(start + 0.079, 0.58, 216 - 68 * j, 0.035, 0.24)

    def water(self):
        self.rush(0, 0.540, 0.33, 0.37, 1.91)
        self.friction(0.012, 0.59, 0.43, 2020, 11500, 0.098, 0.181, 0.41)
        self.friction(0.112, 0.48, 0.45, 245, 1590, 0.06, 0.122, 0.46)
        # Individual rising resonances of small air pockets above the wash.
        for u in np.sort(self.rng.beta(1.85, 2.92, 219)):
            pitch = self.val(721, 4330)
            a = 0.012 + 0.51 * u

            def bubble(t, base=pitch):
                return wave(t, base * (1 + t * 6.2)) * np.exp(-t * base / 18) * (1 - np.exp(-t * 1900))

            self.pulse(a, 0.105, self.val(0.139, 0.422) * np.sqrt(1640 / pitch), bubble)

    def inch(self):
        self.knit(0, 0.109, 0.41)
        self.rush(0.031, 0.123, 0.69, 0.69, 1.4)
        self.pad(0.133, 1.24, 0.89)
        self.bump(0.136, 1.04, 87, 0.063, 1.01)
        self.friction(0.146, 0.308, 0.3, 190, 1860, 0.004, 0.08, 0.7)

    def render(self, action):
        getattr(self, action)()
        x = band(self.sound, 42, 15600)
        # Scattered short room returns add body on headphones, leaving the
        # release clear for the next cue. Keep the steps dry.
        room = 0.37 if action == "step" else 1.0
        wet = signal.sosfilt(signal.butter(2, 5300, fs=RATE, output="sos"), x)
        for seconds, gain in (
            (0.012, 0.152),
            (0.023, -0.106),
            (0.035, 0.085),
            (0.063, 0.067),
            (0.081, -0.049),
        ):
            offset = round(self.val(0.94, 1.06) * seconds * RATE)
            x[offset:] += wet[:-offset] * gain * room
        start = np.clip(self.time / 0.005, 0, 1)
        end = np.clip((self.time[-1] - self.time) / 0.023, 0, 1)
        fade = np.sin(start * np.pi / 2) ** 2 * np.sin(end * np.pi / 2) ** 2
        return (x - np.average(x, weights=fade)) * fade


def meter(x):
    # R128 pads short cues for the fixed 400 ms integration window.
    pcm = np.pad(x, (0, RATE // 2)).astype("<f4").tobytes()
    result = subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-nostats",
            "-v",
            "verbose",
            "-f",
            "f32le",
            "-ar",
            str(RATE),
            "-ac",
            "1",
            "-i",
            "pipe:0",
            "-af",
            "ebur128=framelog=verbose:peak=true",
            "-f",
            "null",
            "-",
        ],
        input=pcm,
        check=True,
        capture_output=True,
    )
    data = result.stderr.decode(errors="replace")
    return max(map(float, re.findall(r"\bM:\s+(-?[\d.]+)", data))), float(
        re.findall(r"\bPeak:\s+(-?[\d.]+) dBFS", data)[-1]
    )


def peak(x):
    return np.max(abs(signal.resample_poly(x, 4, 1, window=("kaiser", 10.8))))


def master(raw, target):
    # Use as much transient headroom as possible within the mix budget.
    # Oversample both the saturator and the inter-sample peak measurement.
    detail = signal.resample_poly(raw / peak(raw), 4, 1)
    for drive in (1.05, 1.7, 2.45, 3.75, 5.5, 7.9, 11.0):
        curved = signal.resample_poly(np.tanh(detail * drive), 1, 4)
        curved -= np.mean(curved)
        curved[:240] *= np.linspace(0, 1, 240)
        curved[-240:] *= np.linspace(1, 0, 240)
        volume, _ = meter(curved)
        scaled = curved * 10 ** ((target - volume) / 20)
        if peak(scaled) < 0.842:
            break
    else:
        scaled *= 0.842 / peak(scaled)
    pcm = np.rint(scaled * 32767).astype("<i2")
    x = pcm / 32768.0
    vol, tp = meter(x)
    if abs(vol - target) > 1 or tp > -1.35 or not np.any(pcm) or pcm[0] or pcm[-1]:
        raise ValueError(("Master check", vol, tp, target))
    size = RATE // 100
    energy = signal.fftconvolve(x * x, np.ones(size) / size, mode="valid")
    return pcm, {
        "momentary_lufs": vol,
        "true_peak_dbtp": tp,
        "drive": drive,
        "crest_db": round(float(20 * np.log10(peak(x) / np.sqrt(np.mean(x * x)))), 2),
        "peak_window_ms": round((int(np.argmax(energy)) + size / 2) / 48, 2),
    }


def bank_source(entries):
    lines = ["// Generated by art/experiments/bruce-lee-modular/scripts/bruce_foley.py."]
    for key, info in entries.items():
        refs = "|".join(rec["asset"] + "." + rec["name"] for rec in info["waves"])
        lines.append(f'S08_AUDIO_BANK(TEXT("{key}"), TEXT("{refs}"))')
    return "\n".join(lines) + "\n"


def generate():
    OUT.mkdir(exist_ok=True, parents=True)
    GAMEPLAY.mkdir(exist_ok=True, parents=True)
    known = set()
    banks = {}
    preview = []
    listing = []
    cursor = 0
    for action, (key, count, span, loudness) in CUES.items():
        rows = []
        waves = []
        banks[key] = {"event": action, "target_lufs": loudness, "waves": rows}
        for i in range(1, count + 1):
            label = "SW_" + key.replace("-", "_") + f"_{i:02d}"
            take = Take(label, span, i)
            audio, metrics = master(take.render(action), loudness)
            if action == "lunge" and not 130 < metrics["peak_window_ms"] < 249:
                raise ValueError((label, "peak outside the lead window", metrics))
            path = OUT / (label + ".wav")
            wavfile.write(path, RATE, audio)
            pcm = sha(audio.tobytes())
            if pcm in known:
                raise ValueError("Repeated PCM")
            known.add(pcm)
            waves.append(audio.astype(float))
            rows.append(
                {
                    "name": label,
                    "asset": UE_ROOT + "/Audio/" + label,
                    "samples": len(audio),
                    "pcm_sha256": pcm,
                    "wav_sha256": sha(path.read_bytes()),
                    **metrics,
                }
            )
            listing.append({"start_sample": cursor, "name": label})
            gap = np.zeros(round(RATE * (0.18 if i < count else 0.41)), dtype=np.int16)
            preview.extend((audio, gap))
            cursor += len(audio) + len(gap)
        corr = np.corrcoef(np.array(waves))
        match = float(np.abs(np.tril(corr, k=-1)).max())
        if match > 0.76:
            raise ValueError("Insufficient variation in " + key)
        banks[key]["max_pair_correlation"] = round(match, 5)
        print(
            key,
            count,
            "takes",
            [(r["momentary_lufs"], r["true_peak_dbtp"], r["drive"]) for r in rows],
            flush=True,
        )
    music = GAMEPLAY / "bruce_lee_foley.wav"
    wavfile.write(music, RATE, np.concatenate(preview))
    data = {
        "hero": "BruceLee",
        "source": "Original procedural Foley and sound design, no third-party audio",
        "sample_rate": RATE,
        "bits": 16,
        "channels": 1,
        "banks": banks,
        "preview": {"file": music.name, "sha256": sha(music.read_bytes()), "sequence": listing},
    }
    BANK.write_text(bank_source(banks), encoding="utf8", newline="\n")
    MIX.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf8", newline="\n")


if __name__ == "__main__":
    generate()
