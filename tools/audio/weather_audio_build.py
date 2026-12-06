"""Weather Audio Production Pipeline (Phase W0 — 29-Map Unmatched Weather System).

Synthesizes 20 seamless stereo looping weather beds (18.0 s, 48 kHz / 16-bit stereo WAVs,
mastered to -30.5 +/- 0.5 LUFS-I, true peak <= -4.0 dBTP, seam delta <= 0.5 dB, L/R diff <= 0.5 dB)
and 3 stereo weather spot banks x 3 anti-repeat variants (9 stereo non-looping WAVs, 1.5-4.5 s,
48 kHz / 16-bit stereo WAVs, WTH-THUNDER-CLOSE mastered to -22.0 +/- 1.0 LUFS-I with punchy 2-7 kHz
whip-crack transient, WTH-THUNDER-DIST / WTH-BLIZZARD-GUST to -23.0 +/- 1.0 LUFS-I, TP <= -2.0 dBTP) using
deterministic physical-modeling DSP (numpy, scipy.signal, ffmpeg EBU R128), generates
`S08WeatherAudioBankData.inl`, imports & verifies all 29 SoundWaves into UE 5.9 under the shared
commandlet lockfile, and writes `docs/art-pipeline/weather-audio-audit.json`.

Usage:
    python tools/audio/weather_audio_build.py --build [--only WTH-RAIN-HEAVY ...]
    python tools/audio/weather_audio_build.py --import-ue
    python tools/audio/weather_audio_build.py --audit
    python tools/audio/weather_audio_build.py --all
"""
from __future__ import annotations

import argparse
import ctypes
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Callable

import numpy as np
from scipy import ndimage, signal

sys.path.insert(0, str(Path(__file__).parent))
from analyze import ffmpeg  # noqa: E402
from loop import read_wav, seam_metrics, write_wav  # noqa: E402

SR = 48000
REPO_ROOT = Path(__file__).resolve().parents[2]
INL_PATH = REPO_ROOT / "unreal/Unmatched/Source/Unmatched/S08/S08WeatherAudioBankData.inl"
AUDIT_PATH = REPO_ROOT / "docs/art-pipeline/weather-audio-audit.json"
CONTENT_ROOT = REPO_ROOT / "unreal/Unmatched/Content"
UPROJECT_PATH = REPO_ROOT / "unreal/Unmatched/Unmatched.uproject"
UE_IMPORT_SCRIPT = REPO_ROOT / "tools/audio/ue_import_audio.py"
UE_VERIFY_SCRIPT = REPO_ROOT / "tools/audio/ue_verify_audio.py"

DEFAULT_OUT_DIR = Path("C:/tmp/audio-src/weather-final")
DEFAULT_MANIFEST = Path("C:/tmp/audio-src/weather-ue-import.json")
UE_CMD_LOCK = Path("C:/tmp/unmatched-ue-cmd.lock")

UE_DEST = "/Game/Audio/Weather"

BED_SECONDS = 18.0
BED_TARGET_LUFS = -30.5
BED_LUFS_TOL = 0.5
BED_MAX_TP = -4.0
BED_MAX_SEAM_DB = 0.5
BED_MAX_LR_DB = 0.5

SPOT_TARGET_LUFS = -23.0
SPOT_TARGET_LUFS_BY_BANK: dict[str, float] = {
    "WTH-THUNDER-CLOSE": -22.0,
    "WTH-THUNDER-DIST": -23.0,
    "WTH-BLIZZARD-GUST": -23.0,
}
SPOT_LUFS_TOL = 1.0
SPOT_MAX_TP = -2.0
SPOT_MAX_LR_DB = 0.5
SPOT_MIN_DUR_S = 1.5
SPOT_MAX_DUR_S = 4.5
SPOT_VARIANTS = 3

BED_SPECS: list[tuple[str, str]] = [
    ("WTH-WIND-BREEZE", "Gentle outdoor breeze drifting through open air and foliage"),
    ("WTH-WIND-STORM", "Strong storm gale with surging low-end buffeting and sweeping formants"),
    ("WTH-RAIN-LIGHT", "Gentle steady drizzle with fine soft raindrop patter"),
    ("WTH-RAIN-HEAVY", "Dense storm downpour with surging sheets and heavy splash impacts"),
    ("WTH-RAIN-ROOF", "Cozy rain drumming on wooden/tiled roof with hollow timber resonance"),
    ("WTH-RAIN-GLASS", "Delicate rain tapping and trickling on shelter window panes"),
    ("WTH-RAIN-FOREST", "Lush rain pattering across broad forest leaves with branch drips"),
    ("WTH-RAIN-URBAN", "Nocturnal rain on wet cobblestone streets and storm-drain runoff"),
    ("WTH-RAIN-WATER", "Rain falling onto open canal/lake water with crisp bubble plops"),
    ("WTH-RAIN-METAL", "Driving rain pinging and drumming across steel deck plates"),
    ("WTH-FOG-LOW", "Dense muffled low-lying fog with damp still air and hollow hush"),
    ("WTH-SNOW-SOFT", "Hushed serene snowfall with muffled winter air and delicate frost drift"),
    ("WTH-BLIZZARD-HOWL", "Fierce polar blizzard with twin-band howling wind and driving sleet"),
    ("WTH-UNDERGROUND-DRIP", "Deep subterranean cavern draft with echoing limestone water drips"),
    ("WTH-ABYSS-PRESSURE", "Deep-sea submarine hull pressure, ocean weight, and metallic stress groans"),
    ("WTH-ANOMALY-HELLMOUTH", "Ominous crimson Hellmouth low pulse, dark arch draft, and ash whisper"),
    ("WTH-ANOMALY-UFO", "1950s emerald ion storm with electromagnetic hum and ionosphere shimmer"),
    ("WTH-ANOMALY-ARCANE", "Mystical arcane maelstrom with astral breeze and crystalline harmonic shimmer"),
    ("WTH-ANOMALY-FROST", "Wild Hunt polar aurora with crystalline arctic wind and singing frost sheen"),
    ("WTH-ANOMALY-MOTHMAN", "Appalachian Ohio River Mothman crimson mist with hollow bridge-truss wind hum and eerie nocturnal wing flutter"),
]

SPOT_SPECS: list[tuple[str, str]] = [
    ("WTH-THUNDER-CLOSE", "Sharp close lightning crack with explosive air-tear and rolling stereo thunder"),
    ("WTH-THUNDER-DIST", "Deep muffled rolling thunder echoing across the distant horizon"),
    ("WTH-BLIZZARD-GUST", "Sweeping icy blizzard wind gust with howling resonant crest and sleet lash"),
]


# ------------------------------------------------------------------ deterministic DSP core
def rng_for(key: str) -> np.random.Generator:
    return np.random.default_rng(zlib.crc32(key.encode("utf-8")) & 0xFFFFFFFF)


def time_axis(seconds: float) -> np.ndarray:
    return np.arange(int(round(seconds * SR)), dtype=np.float64) / SR


def quantize_loop_hz(freq_hz: float, loop_s: float = BED_SECONDS) -> float:
    """Snap a frequency to the nearest integer cycle count over loop_s for mathematically exact looping."""
    cycles = max(1, int(round(freq_hz * loop_s)))
    return cycles / loop_s


def note_hz(name: str) -> float:
    semis = {
        "C": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3, "E": 4, "F": 5,
        "F#": 6, "Gb": 6, "G": 7, "G#": 8, "Ab": 8, "A": 9, "A#": 10, "Bb": 10, "B": 11,
    }
    pitch_cls = name[:-1]
    octave = int(name[-1])
    midi = semis[pitch_cls] + 12 * (octave + 1)
    return 440.0 * (2.0 ** ((midi - 69) / 12.0))


def white(n: int, seed: str) -> np.ndarray:
    return rng_for(seed).standard_normal(n)


def pink(n: int, seed: str) -> np.ndarray:
    w = np.fft.rfft(white(n, seed))
    f = np.fft.rfftfreq(n, 1.0 / SR)
    scale = np.where(f > 0, 1.0 / np.sqrt(np.maximum(f, 20.0)), 0.0)
    y = np.fft.irfft(w * scale, n)
    return y / (np.sqrt(np.mean(y ** 2)) + 1e-12)


def brown(n: int, seed: str) -> np.ndarray:
    w = np.fft.rfft(white(n, seed))
    f = np.fft.rfftfreq(n, 1.0 / SR)
    scale = np.where(f > 0, 1.0 / np.maximum(f, 22.0), 0.0)
    y = np.fft.irfft(w * scale, n)
    return y / (np.sqrt(np.mean(y ** 2)) + 1e-12)


def filt(x: np.ndarray, kind: str, freq, order: int = 2) -> np.ndarray:
    nyq = 0.48 * SR
    if isinstance(freq, (list, tuple)):
        lo = max(10.0, min(float(freq[0]), nyq * 0.92))
        hi = max(lo + 10.0, min(float(freq[1]), nyq))
        wn = [lo, hi]
    else:
        wn = max(10.0, min(float(freq), nyq))
    sos = signal.butter(order, wn, btype=kind, fs=SR, output="sos")
    return signal.sosfilt(sos, x)


def resonator(x: np.ndarray, f0: float, q: float = 6.0) -> np.ndarray:
    f_clamped = max(25.0, min(float(f0), 0.45 * SR))
    b, a = signal.iirpeak(f_clamped, max(0.5, float(q)), fs=SR)
    return signal.lfilter(b, a, x)


def formant_bank(x: np.ndarray, formants: list[tuple[float, float, float]]) -> np.ndarray:
    out = np.zeros_like(x)
    for f0, q, gain in formants:
        out += resonator(x, f0, q) * gain
    return out


def svf_sweep(x: np.ndarray, f_curve: np.ndarray, q: float = 1.6, mode: str = "bandpass", blk: int = 512) -> np.ndarray:
    """Click-free block-wise time-varying Butterworth sweep with continuous filter state."""
    n = len(x)
    out = np.zeros(n, dtype=np.float64)
    nyq = 0.45 * SR
    zi = None
    bw_ratio = max(1.12, 1.0 + 1.0 / max(0.5, q))
    for i in range(0, n, blk):
        j = min(n, i + blk)
        fc = float(np.clip(np.mean(f_curve[i:j]), 28.0, nyq))
        if mode == "bandpass":
            lo = max(22.0, fc / bw_ratio)
            hi = min(nyq, fc * bw_ratio)
            if hi <= lo + 12.0:
                hi = min(nyq, lo + 24.0)
            sos = signal.butter(2, [lo, hi], btype="bandpass", fs=SR, output="sos")
        else:
            sos = signal.butter(2, fc, btype=mode, fs=SR, output="sos")
        if zi is None:
            zi = signal.sosfilt_zi(sos) * 0.0
        out[i:j], zi = signal.sosfilt(sos, x[i:j], zi=zi)
    return out


def slow_lfo(n: int, period_s: float, seed: str, depth: float = 1.0, loop_s: float = BED_SECONDS) -> np.ndarray:
    """Smooth random modulation in [1 - depth, 1], strictly periodic over loop_s."""
    r = rng_for(seed)
    tt = np.arange(n, dtype=np.float64) / SR
    max_k = max(2, min(8, int(round(loop_s / max(1.0, period_s))) + 1))
    y = np.zeros(n, dtype=np.float64)
    for k in range(1, max_k + 1):
        amp = r.uniform(0.35, 1.0) / (k ** 0.8)
        ph = r.uniform(0.0, 2.0 * np.pi)
        y += amp * np.sin(2.0 * np.pi * k * tt / loop_s + ph)
    y = (y - np.min(y)) / (np.max(y) - np.min(y) + 1e-12)
    return 1.0 - depth + depth * y


def soft_sat(x: np.ndarray, drive: float = 2.0) -> np.ndarray:
    d = max(0.05, float(drive))
    return np.tanh(x * d) / np.tanh(d)


def water_bubble(f0: float, f1: float, dur: float, seed: str = "bub") -> np.ndarray:
    """Minnaert rising-pitch water bubble chirp."""
    tt = time_axis(dur)
    u = tt / max(1e-4, dur)
    freq = f0 * ((f1 / max(20.0, f0)) ** (u ** 1.15))
    ph = 2.0 * np.pi * np.cumsum(freq) / SR + rng_for(seed).uniform(0.0, 2.0 * np.pi)
    env = np.minimum(1.0, u / 0.12) * np.exp(-u * 4.4) * np.sin(np.pi * np.clip(u, 0.0, 1.0)) ** 0.35
    return (np.sin(ph) + 0.12 * np.sin(2.0 * ph)) * env


def modal_grain(f0: float, partials: list[tuple[float, float, float]], dur: float,
                strike_hz: tuple[float, float] = (900.0, 4000.0), strike_gain: float = 0.25,
                seed: str = "mg") -> np.ndarray:
    """Short damped modal impact grain (for glass, roof tile, metal deck, chime)."""
    tt = time_axis(dur)
    y = np.zeros_like(tt)
    r = rng_for(seed)
    for ratio, amp, tau_s in partials:
        f = f0 * ratio
        if f >= 0.44 * SR:
            continue
        ph0 = r.uniform(0.0, 2.0 * np.pi)
        y += amp * np.sin(2.0 * np.pi * f * tt + ph0) * np.exp(-tt / max(0.004, tau_s))
    att = max(2, int(0.0018 * SR))
    y[:att] *= np.linspace(0.0, 1.0, att)
    n_st = min(len(tt), int(0.014 * SR))
    if n_st >= 16 and strike_gain > 0.0:
        imp = filt(r.standard_normal(n_st), "bandpass", list(strike_hz), 2) * np.exp(-tt[:n_st] * 260.0)
        imp /= np.max(np.abs(imp)) + 1e-12
        y[:n_st] += imp * strike_gain * (np.max(np.abs(y)) + 1e-9)
    fade_end = min(len(y), int(0.006 * SR))
    if fade_end > 1:
        y[-fade_end:] *= np.cos(np.linspace(0.0, np.pi * 0.5, fade_end)) ** 2
    return y


def circular_add(buf: np.ndarray, grain: np.ndarray, idx: int) -> None:
    """Add a 1D grain into a 1D loop buffer wrapping cleanly modulo len(buf) (zero seam jump!)."""
    n = len(buf)
    m = len(grain)
    pos = idx % n
    first = min(m, n - pos)
    buf[pos:pos + first] += grain[:first]
    if first < m:
        rem = m - first
        buf[:rem] += grain[first:first + rem]


def circular_reverb_mono(x: np.ndarray, seconds: float = 1.2, wet: float = 0.45,
                         damp_hz: float = 2800.0, seed: str = "crv") -> np.ndarray:
    """Circularly convolved warm room/cavern reverb for exact seamless looping."""
    n = len(x)
    r = rng_for(seed)
    n_ir = min(n, int(round(seconds * SR)))
    tt = np.arange(n_ir, dtype=np.float64) / SR
    ir = r.standard_normal(n_ir) * np.exp(-tt * (6.4 / max(0.15, seconds)))
    ir_lo = filt(ir, "lowpass", min(damp_hz, 5200.0), 2)
    ir_hi = filt(ir, "bandpass", [900.0, min(damp_hz * 1.5, 7200.0)], 2) * np.exp(-tt * (11.5 / max(0.15, seconds)))
    ir = ir_lo + 0.28 * ir_hi
    for tap_ms, amp in ((17.0, 0.48), (29.0, -0.40), (43.0, 0.32), (61.0, -0.24), (83.0, 0.16)):
        ti = int(tap_ms * 0.001 * SR)
        if ti < n_ir:
            ir[ti] += amp * float(np.std(ir[:min(n_ir, 4096)]) * 3.5 + 1e-6)
    ir = filt(ir, "highpass", 55.0, 2)
    ir /= np.sqrt(np.sum(ir ** 2)) + 1e-12
    # Exact circular convolution via FFT of length n
    ir_pad = np.zeros(n, dtype=np.float64)
    ir_pad[:n_ir] = ir
    conv = np.fft.irfft(np.fft.rfft(x) * np.fft.rfft(ir_pad), n)
    return x * (1.0 - wet) + conv * (wet * 1.6)


def stereo_reverb(x_st: np.ndarray, seconds: float = 1.6, wet: float = 0.35,
                  damp_hz: float = 2200.0, seed: str = "srv") -> np.ndarray:
    """Outdoor / valley stereo reverb with decorrelated L/R tails and subtle cross-bleed."""
    out_ch = []
    n_in = x_st.shape[1]
    n_ir = int(round(seconds * SR))
    tail_len = min(int(round(seconds * 0.72 * SR)), n_ir)
    out_len = n_in + tail_len
    convs = []
    for c_idx, ch in enumerate(("L", "R")):
        r = rng_for(f"{seed}_{ch}")
        tt = np.arange(n_ir, dtype=np.float64) / SR
        ir = r.standard_normal(n_ir) * np.exp(-tt * (6.2 / max(0.15, seconds)))
        ir_lo = filt(ir, "lowpass", min(damp_hz, 4800.0), 2)
        ir_hi = filt(ir, "bandpass", [700.0, min(damp_hz * 1.6, 6500.0)], 2) * np.exp(-tt * (11.0 / max(0.15, seconds)))
        ir = ir_lo + 0.25 * ir_hi
        taps = ((21.0, 0.42), (37.0, -0.35), (58.0, 0.28), (89.0, -0.22), (132.0, 0.16)) if c_idx == 0 else (
               (26.0, 0.40), (44.0, -0.34), (67.0, 0.27), (98.0, -0.20), (146.0, 0.15))
        for tap_ms, amp in taps:
            ti = int(tap_ms * 0.001 * SR)
            if ti < n_ir:
                ir[ti] += amp * float(np.std(ir[:min(n_ir, 4096)]) * 3.2 + 1e-6)
        ir = filt(ir, "highpass", 32.0, 2)
        ir /= np.sqrt(np.sum(ir ** 2)) + 1e-12
        convs.append(signal.fftconvolve(x_st[c_idx], ir)[:out_len])
    # Natural stereo cross-bleed (18%) between valley reflections
    dry_l = np.pad(x_st[0], (0, out_len - n_in))
    dry_r = np.pad(x_st[1], (0, out_len - n_in))
    wet_l = 0.82 * convs[0] + 0.18 * convs[1]
    wet_r = 0.82 * convs[1] + 0.18 * convs[0]
    out_ch.append(dry_l * (1.0 - wet) + wet_l * (wet * 1.75))
    out_ch.append(dry_r * (1.0 - wet) + wet_r * (wet * 1.75))
    return np.stack(out_ch)


def stereo_crosstalk(x_st: np.ndarray, bleed: float = 0.14, delay_ms: float = 1.1) -> np.ndarray:
    """Gentle interaural cross-bleed so decorrelated L/R beds glue into a cohesive acoustic space."""
    shift = max(1, int(round(delay_ms * 0.001 * SR)))
    l_in, r_in = x_st[0], x_st[1]
    a = np.sqrt(1.0 - bleed * bleed)
    l_out = a * l_in + bleed * np.roll(r_in, shift)
    r_out = a * r_in + bleed * np.roll(l_in, shift)
    return np.stack([l_out, r_out])


def balance_stereo_rms(x_st: np.ndarray) -> np.ndarray:
    """Match L and R integrated RMS energy cleanly so L/R balance stays within ~0.01 dB."""
    rms_l = float(np.sqrt(np.mean(x_st[0] ** 2)) + 1e-12)
    rms_r = float(np.sqrt(np.mean(x_st[1] ** 2)) + 1e-12)
    rms_mid = np.sqrt(rms_l * rms_r)
    return np.stack([x_st[0] * (rms_mid / rms_l), x_st[1] * (rms_mid / rms_r)])


def wrap_loop_stereo_settled(x_st: np.ndarray, loop_n: int, fade_n: int, pre_n: int) -> np.ndarray:
    """Drop pre_n filter warm-up samples, then fold [loop_n : loop_n + fade_n] into [0 : fade_n] equal-power."""
    body = x_st[:, pre_n:pre_n + loop_n + fade_n]
    theta = np.linspace(0.0, np.pi * 0.5, fade_n, dtype=np.float64)
    w_in = np.sin(theta)
    w_out = np.cos(theta)
    y = body[:, :loop_n].copy()
    y[:, :fade_n] = body[:, loop_n:loop_n + fade_n] * w_out + y[:, :fade_n] * w_in
    return y


def stereo_limit(x_st: np.ndarray, ceiling: float = 0.68, max_gr_db: float = 8.0) -> np.ndarray:
    """Stereo-linked look-ahead peak limiter (2.5 ms lookahead, 65 ms smooth release)."""
    look = int(0.0025 * SR)
    linked = np.maximum(np.abs(x_st[0]), np.abs(x_st[1]))
    need = np.maximum(1.0, linked / ceiling)
    need = np.minimum(need, 10.0 ** (max_gr_db / 20.0))
    held = ndimage.maximum_filter1d(need, size=2 * look + 1, mode="nearest")
    rel = np.exp(-1.0 / (0.065 * SR))
    g = np.empty_like(held)
    cur = 1.0
    for i in range(len(held)):
        h = held[i]
        cur = h if h > cur else (h + (cur - h) * rel)
        g[i] = cur
    y = x_st / g[None, :]
    pk = float(np.max(np.abs(y)))
    if pk > ceiling:
        y = y * (ceiling / pk)
    return y


def fade_stereo(x_st: np.ndarray, fin_s: float = 0.006, fout_s: float = 0.08) -> np.ndarray:
    y = x_st.copy()
    n = y.shape[1]
    a = min(n, int(round(fin_s * SR)))
    b = min(n, int(round(fout_s * SR)))
    if a > 1:
        y[:, :a] *= (np.sin(np.linspace(0.0, np.pi * 0.5, a)) ** 2)[None, :]
    if b > 1:
        y[:, -b:] *= (np.cos(np.linspace(0.0, np.pi * 0.5, b)) ** 2)[None, :]
    return y


def trim_stereo(x_st: np.ndarray, top_db: float = 54.0, pre_ms: float = 4.0, post_ms: float = 45.0) -> np.ndarray:
    mag = np.maximum(np.abs(x_st[0]), np.abs(x_st[1]))
    peak = float(np.max(mag))
    if peak < 1e-12:
        return x_st
    thr = peak * (10.0 ** (-top_db / 20.0))
    idx = np.where(mag > thr)[0]
    if len(idx) == 0:
        return x_st
    s0 = max(0, int(idx[0]) - int(pre_ms * 0.001 * SR))
    s1 = min(x_st.shape[1], int(idx[-1]) + 1 + int(post_ms * 0.001 * SR))
    return x_st[:, s0:s1]


# ------------------------------------------------------------------ EBU R128 & acoustic verification
def measure_wav_ebur128(path: Path) -> dict[str, float]:
    """Measure exact EBU R128 Integrated (I), LRA, Momentary Max (M_max), and True Peak (TP) on a WAV file."""
    err = subprocess.run(
        [ffmpeg(), "-hide_banner", "-nostats", "-v", "verbose", "-i", str(path),
         "-af", "ebur128=framelog=verbose:peak=true", "-f", "null", "-"],
        capture_output=True, text=True, encoding="utf-8", errors="replace", check=False,
    ).stderr
    m_vals = [float(v) for v in re.findall(r"M:\s*(-?[\d.]+)", err)]
    m_max = max(m_vals) if m_vals else -120.0
    summ = err[err.rfind("Summary:"):] if "Summary:" in err else err

    def grab(key: str) -> float:
        m = re.search(key + r":\s+(-?[\d.]+|-inf)", summ)
        if not m:
            return -120.0
        return -120.0 if m.group(1) == "-inf" else float(m.group(1))

    return {"I": grab("I"), "LRA": grab("LRA"), "TP": grab("Peak"), "m_max": m_max}


def measure_array_ebur128(x_st: np.ndarray, bits: int = 16) -> dict[str, float]:
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "m.wav"
        write_wav(p, x_st, SR, bits)
        return measure_wav_ebur128(p)


def lr_balance_db(x_st: np.ndarray) -> float:
    rms_l = float(np.sqrt(np.mean(x_st[0] ** 2)) + 1e-12)
    rms_r = float(np.sqrt(np.mean(x_st[1] ** 2)) + 1e-12)
    return round(float(20.0 * np.log10(rms_l / rms_r)), 3)


def detailed_seam_metrics(x_st: np.ndarray) -> dict[str, float]:
    """Compute mono seam_metrics plus per-channel L/R seam RMS delta."""
    base = {k: float(v) for k, v in seam_metrics(x_st, SR).items()}
    n = int(0.1 * SR)
    rms_db = lambda v: 20.0 * np.log10(np.sqrt(np.mean(v ** 2)) + 1e-12)
    l_jump = abs(rms_db(x_st[0, -n:]) - rms_db(x_st[0, :n]))
    r_jump = abs(rms_db(x_st[1, -n:]) - rms_db(x_st[1, :n]))
    base["l_rms_jump_db"] = round(float(l_jump), 2)
    base["r_rms_jump_db"] = round(float(r_jump), 2)
    base["max_ch_rms_jump_db"] = round(float(max(l_jump, r_jump)), 2)
    return base


# ------------------------------------------------------------------ bed & spot finalizers
def _render_bed_buffers(seconds: float = BED_SECONDS, fade_s: float = 4.0, pre_s: float = 1.0):
    loop_n = int(round(seconds * SR))
    fade_n = int(round(fade_s * SR))
    pre_n = int(round(pre_s * SR))
    n = pre_n + loop_n + fade_n
    tt = np.arange(n, dtype=np.float64) / SR
    return loop_n, fade_n, pre_n, n, tt


def align_optimal_seam(x_st: np.ndarray, fade_n: int) -> np.ndarray:
    """Circularly rotate an already-seamless loop so t=0 sits at an acoustically stationary point
    (minimal mono & per-channel 100 ms RMS delta, high 200 ms spectral cosine, tiny sample jump)."""
    loop_n = x_st.shape[1]
    win_rms = int(0.1 * SR)
    win_spec = int(0.2 * SR)
    margin = max(win_spec + 16, int(0.5 * SR))
    lo = min(loop_n - margin - 1, fade_n + margin)
    hi = max(lo + 1, loop_n - margin)
    stride = int(0.010 * SR)  # 10 ms stride -> ~1200 candidates for tight per-channel seam matching
    cands = np.arange(lo, hi, stride, dtype=np.int64)
    if len(cands) == 0:
        return x_st

    mono = x_st.mean(axis=0)
    cs_m = np.concatenate([[0.0], np.cumsum(mono * mono)])
    cs_l = np.concatenate([[0.0], np.cumsum(x_st[0] * x_st[0])])
    cs_r = np.concatenate([[0.0], np.cumsum(x_st[1] * x_st[1])])

    def _jump(cs: np.ndarray) -> np.ndarray:
        prev_e = np.maximum(1e-18, (cs[cands] - cs[cands - win_rms]) / win_rms)
        next_e = np.maximum(1e-18, (cs[cands + win_rms] - cs[cands]) / win_rms)
        return np.abs(10.0 * np.log10(prev_e / next_e))

    m_jump = _jump(cs_m)
    l_jump = _jump(cs_l)
    r_jump = _jump(cs_r)
    ch_jump = np.maximum(l_jump, r_jump)
    s_jump = np.maximum(np.abs(x_st[0, cands] - x_st[0, cands - 1]),
                        np.abs(x_st[1, cands] - x_st[1, cands - 1]))

    # Shortlist top 64 candidates with lowest mono & L/R RMS seam delta (strictly preferring <=0.35 dB per channel)
    strict_mask = (m_jump <= 0.25) & (ch_jump <= 0.35)
    strict_idx = np.where(strict_mask)[0]
    if len(strict_idx) >= 24:
        coarse_cost = m_jump[strict_idx] + 0.65 * ch_jump[strict_idx] + 4.0 * s_jump[strict_idx]
        top_idx = strict_idx[np.argsort(coarse_cost)[:min(80, len(strict_idx))]]
    else:
        coarse_cost = m_jump + 0.65 * ch_jump + 4.0 * s_jump
        top_idx = np.argsort(coarse_cost)[:min(80, len(cands))]
    hann = np.hanning(win_spec)

    best_c = int(cands[top_idx[0]])
    best_score = -1e9
    for ti in top_idx:
        c = int(cands[ti])
        s1 = np.abs(np.fft.rfft(mono[c - win_spec:c] * hann))
        s2 = np.abs(np.fft.rfft(mono[c:c + win_spec] * hann))
        cos = float(np.dot(s1, s2) / (np.linalg.norm(s1) * np.linalg.norm(s2) + 1e-12))
        score = cos - 0.65 * float(m_jump[ti]) - 0.40 * float(ch_jump[ti]) - 5.0 * float(s_jump[ti])
        if score > best_score:
            best_score = score
            best_c = c

    return np.roll(x_st, -best_c, axis=1)


def _finalize_bed(cont_l: np.ndarray, cont_r: np.ndarray, seconds: float = BED_SECONDS,
                  fade_s: float = 4.0, pre_s: float = 1.0, hp_hz: float = 24.0,
                  circular_l: np.ndarray | None = None, circular_r: np.ndarray | None = None,
                  crosstalk: float = 0.14) -> np.ndarray:
    """Wrap continuous settled channels, add exact circular grain/harmonic layers, HPF, glue & balance."""
    loop_n = int(round(seconds * SR))
    fade_n = int(round(fade_s * SR))
    pre_n = int(round(pre_s * SR))
    l_hp = filt(cont_l, "highpass", hp_hz, 2)
    r_hp = filt(cont_r, "highpass", hp_hz, 2)
    bed = wrap_loop_stereo_settled(np.stack([l_hp, r_hp]), loop_n, fade_n, pre_n)
    if circular_l is not None and circular_r is not None:
        # Remove DC/subsonic circularly in frequency domain (zero filter boundary transient!)
        freqs = np.fft.rfftfreq(loop_n, 1.0 / SR)
        hp_mask = (freqs ** 4) / (freqs ** 4 + hp_hz ** 4 + 1e-12)
        hp_mask[0] = 0.0
        cl = np.fft.irfft(np.fft.rfft(circular_l) * hp_mask, loop_n)
        cr = np.fft.irfft(np.fft.rfft(circular_r) * hp_mask, loop_n)
        bed[0] += cl
        bed[1] += cr
    if crosstalk > 0.0:
        bed = stereo_crosstalk(bed, bleed=crosstalk, delay_ms=1.15)
    bed = balance_stereo_rms(bed)
    bed = align_optimal_seam(bed, fade_n)
    return bed


def master_bed(bed: np.ndarray, fpath: Path) -> tuple[np.ndarray, dict[str, float]]:
    """Master stereo 18.0 s bed to -30.5 +/- 0.15 LUFS-I and True Peak <= -4.0 dBTP."""
    x = balance_stereo_rms(bed)
    m = measure_array_ebur128(x, bits=24)
    for _ in range(4):
        delta = BED_TARGET_LUFS - m["I"]
        if abs(delta) <= 0.08 and m["TP"] <= -4.5:
            break
        x = x * (10.0 ** (delta / 20.0))
        # Soft peak protection strictly below -4.0 dBTP (-5.0 dBFS ~= 0.562)
        if float(np.max(np.abs(x))) > 0.55:
            x = stereo_limit(x, ceiling=0.55, max_gr_db=8.0)
        x = balance_stereo_rms(x)
        m = measure_array_ebur128(x, bits=16)
    if m["TP"] > BED_MAX_TP - 0.2:
        trim_db = (BED_MAX_TP - 0.5) - m["TP"]
        x = x * (10.0 ** (trim_db / 20.0))
    write_wav(fpath, x, SR, 16)
    # Canonical verification directly on the saved 16-bit WAV file
    m_final = measure_wav_ebur128(fpath)
    return x, m_final


def master_spot(raw_st: np.ndarray, fpath: Path, hp_hz: float = 24.0,
                target_lufs: float = SPOT_TARGET_LUFS) -> tuple[np.ndarray, dict[str, float]]:
    """Trim, duration-clamp to [1.5 s, 4.5 s], stereo-balance, and master to target LUFS-I, TP <= -2.0 dBTP."""
    x = np.stack([filt(raw_st[0], "highpass", hp_hz, 2), filt(raw_st[1], "highpass", hp_hz, 2)])
    x = trim_stereo(x, top_db=52.0, pre_ms=4.0, post_ms=55.0)
    max_n = int(round(4.42 * SR))
    min_n = int(round(1.60 * SR))
    if x.shape[1] > max_n:
        x = fade_stereo(x[:, :max_n], 0.004, 0.28)
    elif x.shape[1] < min_n:
        x = np.pad(x, ((0, 0), (0, min_n - x.shape[1])))
    x = fade_stereo(x, 0.002, 0.14)
    x = balance_stereo_rms(x)
    pk = float(np.max(np.abs(x)))
    if pk < 1e-12:
        raise ValueError(f"Synthesized spot {fpath.name} is silent")
    x = x / pk * 0.62

    m = measure_array_ebur128(x, bits=16)
    for _ in range(5):
        delta = target_lufs - m["I"]
        if abs(delta) <= 0.15 and m["TP"] <= -2.3:
            break
        x = x * (10.0 ** (delta / 20.0))
        x = stereo_limit(x, ceiling=0.72, max_gr_db=9.0)
        x = balance_stereo_rms(x)
        m = measure_array_ebur128(x, bits=16)
    if m["TP"] > -2.15:
        trim_db = -2.4 - m["TP"]
        x = x * (10.0 ** (trim_db / 20.0))
    write_wav(fpath, x, SR, 16)
    m_final = measure_wav_ebur128(fpath)
    return x, m_final


def spot_attack_metrics(x_st: np.ndarray, window_ms: float = 120.0) -> dict[str, float]:
    """Measure 0..window_ms attack spectral centroid, >2 kHz energy %, and peak time (ms)."""
    mono = 0.5 * (x_st[0] + x_st[1])
    n_win = min(len(mono), int(round(window_ms * 0.001 * SR)))
    seg = mono[:n_win]
    spec = np.abs(np.fft.rfft(seg * np.hanning(len(seg)))) ** 2
    freqs = np.fft.rfftfreq(len(seg), 1.0 / SR)
    tot = float(np.sum(spec) + 1e-18)
    centroid = float(np.sum(freqs * spec) / tot)
    gt2k_pct = float(100.0 * np.sum(spec[freqs >= 2000.0]) / tot)
    band_2_7k_pct = float(100.0 * np.sum(spec[(freqs >= 2000.0) & (freqs <= 7000.0)]) / tot)
    peak_ms = float(np.argmax(np.abs(mono)) * 1000.0 / SR)
    return {
        "attackCentroidHz": round(centroid, 1),
        "attackGt2kPct": round(gt2k_pct, 1),
        "attackBand2to7kPct": round(band_2_7k_pct, 1),
        "peakTimeMs": round(peak_ms, 1),
    }


# ------------------------------------------------------------------ 19 Weather Bed Recipes
BED_RECIPES: dict[str, Callable[[float], np.ndarray]] = {}


def bed_recipe(bank_id: str):
    def deco(fn: Callable[[float], np.ndarray]):
        BED_RECIPES[bank_id] = fn
        return fn
    return deco


def _scatter_raindrops(loop_n: int, count: int, seed: str,
                       dur_range: tuple[float, float],
                       band_range: tuple[float, float],
                       amp_pow: float = 1.6,
                       decay_k: float = 5.5) -> np.ndarray:
    """Populate a circular buffer with natural filtered raindrop micro-impacts (zero harsh white noise)."""
    buf = np.zeros(loop_n, dtype=np.float64)
    r = rng_for(seed)
    # Build 16 distinct natural drop prototypes and reuse with randomized gain & slight pitch-band variety
    protos: list[np.ndarray] = []
    for p_i in range(16):
        dur = r.uniform(*dur_range)
        m = max(64, int(round(dur * SR)))
        t = np.arange(m, dtype=np.float64) / SR
        u = t / dur
        env = np.minimum(1.0, u / 0.08) * np.exp(-u * decay_k)
        fc = r.uniform(*band_range)
        lo = max(120.0, fc * 0.62)
        hi = min(9200.0, fc * 1.48)
        g = filt(r.standard_normal(m), "bandpass", [lo, hi], 2) * env
        g /= np.sqrt(np.mean(g ** 2)) + 1e-12
        protos.append(g)
    for _ in range(count):
        idx = int(r.integers(0, loop_n))
        g = protos[int(r.integers(0, len(protos)))]
        amp = (r.uniform(0.22, 1.0) ** amp_pow) * r.choice([-1.0, 1.0])
        circular_add(buf, g * amp, idx)
    return buf


@bed_recipe("WTH-WIND-BREEZE")
def _bed_wind_breeze(seconds: float) -> np.ndarray:
    loop_n, fade_n, pre_n, n, _ = _render_bed_buffers(seconds)
    chans = []
    for c_idx, ch in enumerate(("L", "R")):
        breath = slow_lfo(n, 6.0, f"wb_br{ch}", 0.42, loop_s=seconds)
        air_lo = filt(pink(n, f"wb_lo{ch}"), "bandpass", [95.0, 380.0], 2) * breath
        fc1 = 290.0 + 230.0 * slow_lfo(n, 7.2, f"wb_f1{ch}", 1.0, loop_s=seconds)
        fc2 = 760.0 + 460.0 * slow_lfo(n, 5.1, f"wb_f2{ch}", 1.0, loop_s=seconds)
        f1 = svf_sweep(pink(n, f"wb_p1{ch}"), fc1, q=2.1, mode="bandpass") * breath * 0.62
        f2 = svf_sweep(pink(n, f"wb_p2{ch}"), fc2, q=2.4, mode="bandpass") * slow_lfo(n, 4.5, f"wb_l2{ch}", 0.55, loop_s=seconds) * 0.28
        # Soft foliage shimmer rustle (warmly rolled off above 5.4 kHz)
        leaves = filt(pink(n, f"wb_lv{ch}"), "bandpass", [1800.0, 5400.0], 2) * (breath ** 1.3) * 0.14
        chans.append(air_lo * 0.85 + f1 + f2 + leaves)
    return _finalize_bed(chans[0], chans[1], seconds, crosstalk=0.18)


@bed_recipe("WTH-WIND-STORM")
def _bed_wind_storm(seconds: float) -> np.ndarray:
    loop_n, fade_n, pre_n, n, _ = _render_bed_buffers(seconds)
    chans = []
    for ch in ("L", "R"):
        surge = slow_lfo(n, 4.8, f"ws_su{ch}", 0.52, loop_s=seconds)
        sub_gale = filt(brown(n, f"ws_sb{ch}"), "bandpass", [42.0, 195.0], 2) * surge
        buffet = filt(pink(n, f"ws_bf{ch}"), "bandpass", [180.0, 820.0], 2) * slow_lfo(n, 3.2, f"ws_bl{ch}", 0.45, loop_s=seconds) * 0.62
        fc_howl1 = 280.0 + 310.0 * slow_lfo(n, 6.0, f"ws_h1f{ch}", 1.0, loop_s=seconds)
        fc_howl2 = 640.0 + 480.0 * slow_lfo(n, 4.5, f"ws_h2f{ch}", 1.0, loop_s=seconds)
        howl1 = svf_sweep(pink(n, f"ws_h1{ch}"), fc_howl1, q=3.8, mode="bandpass") * surge * 0.55
        howl2 = svf_sweep(pink(n, f"ws_h2{ch}"), fc_howl2, q=4.8, mode="bandpass") * (surge ** 1.4) * 0.24
        shear = filt(pink(n, f"ws_sh{ch}"), "bandpass", [1400.0, 4400.0], 2) * (surge ** 1.6) * 0.14
        chans.append(sub_gale * 0.92 + buffet + howl1 + howl2 + shear)
    return _finalize_bed(chans[0], chans[1], seconds, crosstalk=0.16)


@bed_recipe("WTH-RAIN-LIGHT")
def _bed_rain_light(seconds: float) -> np.ndarray:
    loop_n, fade_n, pre_n, n, _ = _render_bed_buffers(seconds)
    cont, circ = [], []
    for ch in ("L", "R"):
        sw = slow_lfo(n, 6.0, f"rl_sw{ch}", 0.18, loop_s=seconds)
        veil = filt(pink(n, f"rl_v{ch}"), "bandpass", [360.0, 3600.0], 2) * sw * 0.72
        air_hi = filt(pink(n, f"rl_h{ch}"), "bandpass", [2600.0, 6200.0], 2) * sw * 0.22
        ground = filt(brown(n, f"rl_g{ch}"), "bandpass", [85.0, 320.0], 2) * 0.35
        cont.append(veil + air_hi + ground)
        drops = _scatter_raindrops(loop_n, int(seconds * 48), f"rl_d{ch}", (0.008, 0.020), (1100.0, 3800.0), amp_pow=1.7, decay_k=6.0)
        drops = circular_reverb_mono(drops, 0.32, 0.18, 4200.0, f"rl_rv{ch}")
        circ.append(drops * 0.24)
    return _finalize_bed(cont[0], cont[1], seconds, circular_l=circ[0], circular_r=circ[1], crosstalk=0.14)


@bed_recipe("WTH-RAIN-HEAVY")
def _bed_rain_heavy(seconds: float) -> np.ndarray:
    loop_n, fade_n, pre_n, n, _ = _render_bed_buffers(seconds)
    cont, circ = [], []
    for ch in ("L", "R"):
        sw = slow_lfo(n, 4.5, f"rh_sw{ch}", 0.24, loop_s=seconds)
        fc_curtain = 1400.0 + 1100.0 * slow_lfo(n, 6.0, f"rh_fc{ch}", 1.0, loop_s=seconds)
        curtain = svf_sweep(pink(n, f"rh_c{ch}"), fc_curtain, q=1.1, mode="bandpass") * sw * 0.85
        sheet_hi = filt(pink(n, f"rh_hi{ch}"), "bandpass", [2400.0, 6800.0], 2) * sw * 0.34
        runoff = filt(brown(n, f"rh_ro{ch}"), "bandpass", [75.0, 310.0], 2) * slow_lfo(n, 6.0, f"rh_rl{ch}", 0.20, loop_s=seconds) * 0.65
        cont.append(curtain + sheet_hi + runoff)
        splat_mid = _scatter_raindrops(loop_n, int(seconds * 95), f"rh_dm{ch}", (0.009, 0.024), (550.0, 3600.0), amp_pow=1.4, decay_k=5.2)
        splat_lo = _scatter_raindrops(loop_n, int(seconds * 35), f"rh_dl{ch}", (0.014, 0.032), (220.0, 780.0), amp_pow=1.5, decay_k=4.8)
        circ.append((splat_mid * 0.30 + splat_lo * 0.22))
    return _finalize_bed(cont[0], cont[1], seconds, circular_l=circ[0], circular_r=circ[1], crosstalk=0.14)


@bed_recipe("WTH-RAIN-ROOF")
def _bed_rain_roof(seconds: float) -> np.ndarray:
    loop_n, fade_n, pre_n, n, _ = _render_bed_buffers(seconds)
    cont, circ = [], []
    for ch in ("L", "R"):
        sw = slow_lfo(n, 6.0, f"rr_sw{ch}", 0.20, loop_s=seconds)
        # Sheltered warm roof-muffled rain body
        muffled = filt(pink(n, f"rr_m{ch}"), "bandpass", [110.0, 1450.0], 2) * sw * 0.78
        attic = filt(brown(n, f"rr_a{ch}"), "bandpass", [65.0, 240.0], 2) * 0.55
        cont.append(muffled + attic)
        # Hollow timber / clay tile roof drumming
        raw_taps = _scatter_raindrops(loop_n, int(seconds * 52), f"rr_d{ch}", (0.007, 0.018), (450.0, 2200.0), amp_pow=1.5, decay_k=6.2)
        roof_body = formant_bank(raw_taps, [(235.0, 3.8, 0.90), (470.0, 4.4, 0.85), (840.0, 4.8, 0.55), (1380.0, 4.0, 0.28)])
        roof_body = filt(roof_body, "lowpass", 2400.0, 2)
        # Gentle eaves gutter trickle
        gutter = np.zeros(loop_n, dtype=np.float64)
        r = rng_for(f"rr_g{ch}")
        for _ in range(int(seconds * 4.5)):
            f0 = r.uniform(520.0, 1050.0)
            bub = water_bubble(f0, f0 * 1.45, r.uniform(0.025, 0.055), f"rr_gb{ch}{r.integers(0, 999999)}")
            circular_add(gutter, bub * r.uniform(0.06, 0.14), int(r.integers(0, loop_n)))
        circ.append(circular_reverb_mono(roof_body * 0.18 + gutter * 0.25, 0.55, 0.24, 2100.0, f"rr_rv{ch}"))
    return _finalize_bed(cont[0], cont[1], seconds, circular_l=circ[0], circular_r=circ[1], crosstalk=0.16)


@bed_recipe("WTH-RAIN-GLASS")
def _bed_rain_glass(seconds: float) -> np.ndarray:
    loop_n, fade_n, pre_n, n, _ = _render_bed_buffers(seconds)
    cont, circ = [], []
    for ch in ("L", "R"):
        sw = slow_lfo(n, 6.0, f"rg_sw{ch}", 0.18, loop_s=seconds)
        # Quiet sheltered exterior rain heard through glass
        ext = filt(pink(n, f"rg_e{ch}"), "bandpass", [85.0, 1050.0], 2) * sw * 0.75
        frame = filt(brown(n, f"rg_f{ch}"), "bandpass", [55.0, 220.0], 2) * 0.45
        cont.append(ext + frame)
        # Delicate glass pane taps (damped modal pane micro-pings)
        pane = np.zeros(loop_n, dtype=np.float64)
        r = rng_for(f"rg_p{ch}")
        protos = []
        for k in range(14):
            f_base = r.uniform(1150.0, 2950.0)
            g = modal_grain(
                f_base,
                [(1.0, 1.0, 0.011), (1.73, 0.55, 0.008), (2.41, 0.28, 0.006)],
                dur=0.036, strike_hz=(1600.0, 4800.0), strike_gain=0.40, seed=f"rg_m{ch}{k}",
            )
            g /= np.sqrt(np.mean(g ** 2)) + 1e-12
            protos.append(g)
        for _ in range(int(seconds * 34)):
            g = protos[int(r.integers(0, len(protos)))]
            amp = (r.uniform(0.18, 1.0) ** 1.8) * 0.20
            circular_add(pane, g * amp, int(r.integers(0, loop_n)))
        # Soft sliding rivulet beads
        beads = _scatter_raindrops(loop_n, int(seconds * 26), f"rg_b{ch}", (0.012, 0.028), (650.0, 1900.0), amp_pow=1.7, decay_k=5.0)
        circ.append(circular_reverb_mono(pane + beads * 0.16, 0.48, 0.22, 3200.0, f"rg_rv{ch}"))
    return _finalize_bed(cont[0], cont[1], seconds, circular_l=circ[0], circular_r=circ[1], crosstalk=0.15)


@bed_recipe("WTH-RAIN-FOREST")
def _bed_rain_forest(seconds: float) -> np.ndarray:
    loop_n, fade_n, pre_n, n, _ = _render_bed_buffers(seconds)
    cont, circ = [], []
    for ch in ("L", "R"):
        sw = slow_lfo(n, 5.2, f"rf_sw{ch}", 0.26, loop_s=seconds)
        canopy = filt(pink(n, f"rf_c{ch}"), "bandpass", [320.0, 3900.0], 2) * sw * 0.72
        damp_earth = filt(brown(n, f"rf_e{ch}"), "bandpass", [95.0, 360.0], 2) * 0.52
        breeze = filt(pink(n, f"rf_b{ch}"), "bandpass", [180.0, 720.0], 2) * slow_lfo(n, 7.5, f"rf_bl{ch}", 0.45, loop_s=seconds) * 0.34
        cont.append(canopy + damp_earth + breeze)
        # Papery broad-leaf impacts
        leaf_pats = _scatter_raindrops(loop_n, int(seconds * 58), f"rf_l{ch}", (0.010, 0.024), (620.0, 2400.0), amp_pow=1.5, decay_k=5.8)
        leaf_pats = formant_bank(leaf_pats, [(780.0, 2.6, 0.65), (1650.0, 3.0, 0.55)])
        # Slow heavy branch drips onto wet leaves/moss
        drips = np.zeros(loop_n, dtype=np.float64)
        r = rng_for(f"rf_dr{ch}")
        for _ in range(int(seconds * 5.0)):
            f0 = r.uniform(460.0, 1080.0)
            bub = water_bubble(f0, f0 * r.uniform(1.35, 1.85), r.uniform(0.024, 0.052), f"rf_db{ch}{r.integers(0, 999999)}")
            circular_add(drips, bub * r.uniform(0.08, 0.20), int(r.integers(0, loop_n)))
        circ.append(circular_reverb_mono(leaf_pats * 0.16 + drips * 0.30, 0.65, 0.26, 3000.0, f"rf_rv{ch}"))
    return _finalize_bed(cont[0], cont[1], seconds, circular_l=circ[0], circular_r=circ[1], crosstalk=0.16)


@bed_recipe("WTH-RAIN-URBAN")
def _bed_rain_urban(seconds: float) -> np.ndarray:
    loop_n, fade_n, pre_n, n, _ = _render_bed_buffers(seconds)
    cont, circ = [], []
    for ch in ("L", "R"):
        sw = slow_lfo(n, 5.5, f"ru_sw{ch}", 0.20, loop_s=seconds)
        # Hard-surface cobblestone/asphalt sizzle wash
        sizzle = filt(pink(n, f"ru_s{ch}"), "bandpass", [520.0, 5600.0], 2) * sw * 0.72
        # Street canyon low-end & storm drain flow
        canyon = filt(brown(n, f"ru_c{ch}"), "bandpass", [52.0, 220.0], 2) * slow_lfo(n, 9.0, f"ru_cl{ch}", 0.24, loop_s=seconds) * 0.68
        drain = filt(pink(n, f"ru_d{ch}"), "bandpass", [220.0, 950.0], 2) * slow_lfo(n, 2.2, f"ru_dl{ch}", 0.30, loop_s=seconds) * 0.42
        cont.append(sizzle + canyon + drain)
        # Crisp cobblestone ticks + wet street splashes
        stone = _scatter_raindrops(loop_n, int(seconds * 72), f"ru_st{ch}", (0.006, 0.015), (1400.0, 4800.0), amp_pow=1.6, decay_k=6.8)
        puddle = np.zeros(loop_n, dtype=np.float64)
        r = rng_for(f"ru_pd{ch}")
        for _ in range(int(seconds * 6.0)):
            f0 = r.uniform(620.0, 1300.0)
            bub = water_bubble(f0, f0 * 1.5, r.uniform(0.018, 0.042), f"ru_pb{ch}{r.integers(0, 999999)}")
            circular_add(puddle, bub * r.uniform(0.06, 0.14), int(r.integers(0, loop_n)))
        circ.append(circular_reverb_mono(stone * 0.22 + puddle * 0.20, 0.58, 0.22, 3600.0, f"ru_rv{ch}"))
    return _finalize_bed(cont[0], cont[1], seconds, circular_l=circ[0], circular_r=circ[1], crosstalk=0.14)


@bed_recipe("WTH-RAIN-WATER")
def _bed_rain_water(seconds: float) -> np.ndarray:
    loop_n, fade_n, pre_n, n, _ = _render_bed_buffers(seconds)
    cont, circ = [], []
    for ch in ("L", "R"):
        swell = slow_lfo(n, 4.5, f"rw_sw{ch}", 0.55, loop_s=seconds)
        fc_lap = 260.0 + 950.0 * swell
        lapping = svf_sweep(filt(pink(n, f"rw_lp{ch}"), "highpass", 105.0, 2), fc_lap, q=1.3, mode="lowpass") * (0.48 + 0.52 * swell) * 0.65
        surface = filt(pink(n, f"rw_sf{ch}"), "bandpass", [480.0, 4400.0], 2) * slow_lfo(n, 6.0, f"rw_sl{ch}", 0.18, loop_s=seconds) * 0.58
        cont.append(lapping + surface)
        # Signature Minnaert rain-on-water bubble plops!
        plops = np.zeros(loop_n, dtype=np.float64)
        r = rng_for(f"rw_pl{ch}")
        protos = []
        for k in range(18):
            f0 = r.uniform(720.0, 1950.0)
            b = water_bubble(f0, f0 * r.uniform(1.45, 2.05), r.uniform(0.016, 0.036), f"rw_pb{ch}{k}")
            b /= np.sqrt(np.mean(b ** 2)) + 1e-12
            protos.append(b)
        for _ in range(int(seconds * 44)):
            b = protos[int(r.integers(0, len(protos)))]
            amp = (r.uniform(0.20, 1.0) ** 1.7) * 0.16
            circular_add(plops, b * amp, int(r.integers(0, loop_n)))
        circ.append(circular_reverb_mono(plops, 0.42, 0.20, 4000.0, f"rw_rv{ch}"))
    return _finalize_bed(cont[0], cont[1], seconds, circular_l=circ[0], circular_r=circ[1], crosstalk=0.14)


@bed_recipe("WTH-RAIN-METAL")
def _bed_rain_metal(seconds: float) -> np.ndarray:
    loop_n, fade_n, pre_n, n, _ = _render_bed_buffers(seconds)
    cont, circ = [], []
    for ch in ("L", "R"):
        sw = slow_lfo(n, 4.5, f"rm_sw{ch}", 0.24, loop_s=seconds)
        squall = filt(pink(n, f"rm_sq{ch}"), "bandpass", [260.0, 3800.0], 2) * sw * 0.68
        deck_hum = filt(brown(n, f"rm_dh{ch}"), "bandpass", [68.0, 240.0], 2) * 0.62
        cont.append(squall + deck_hum)
        # Damped steel-plate modal raindrop pings (industrial deck character, never musical bells)
        pings = np.zeros(loop_n, dtype=np.float64)
        r = rng_for(f"rm_pg{ch}")
        protos = []
        for k in range(16):
            f_base = r.uniform(360.0, 920.0)
            g = modal_grain(
                f_base,
                [(1.0, 0.85, 0.022), (1.89, 0.72, 0.017), (3.12, 0.50, 0.012), (4.74, 0.28, 0.008)],
                dur=0.055, strike_hz=(1800.0, 5600.0), strike_gain=0.45, seed=f"rm_m{ch}{k}",
            )
            g /= np.sqrt(np.mean(g ** 2)) + 1e-12
            protos.append(g)
        for _ in range(int(seconds * 48)):
            g = protos[int(r.integers(0, len(protos)))]
            amp = (r.uniform(0.20, 1.0) ** 1.6) * 0.17
            circular_add(pings, g * amp, int(r.integers(0, loop_n)))
        circ.append(circular_reverb_mono(pings, 0.45, 0.22, 3400.0, f"rm_rv{ch}"))
    return _finalize_bed(cont[0], cont[1], seconds, circular_l=circ[0], circular_r=circ[1], crosstalk=0.14)


@bed_recipe("WTH-FOG-LOW")
def _bed_fog_low(seconds: float) -> np.ndarray:
    loop_n, fade_n, pre_n, n, _ = _render_bed_buffers(seconds)
    tt_loop = np.arange(loop_n, dtype=np.float64) / SR
    cont, circ = [], []
    for c_idx, ch in enumerate(("L", "R")):
        # Thick damp acoustic fog (deeply rolled off above 1100 Hz)
        damp = filt(brown(n, f"fg_d{ch}"), "bandpass", [48.0, 260.0], 2) * slow_lfo(n, 9.0, f"fg_dl{ch}", 0.26, loop_s=seconds)
        fc_drift = 210.0 + 240.0 * slow_lfo(n, 9.0, f"fg_fc{ch}", 1.0, loop_s=seconds)
        drift = svf_sweep(pink(n, f"fg_dr{ch}"), fc_drift, q=2.2, mode="bandpass") * slow_lfo(n, 6.0, f"fg_drl{ch}", 0.34, loop_s=seconds) * 0.48
        mist_hi = filt(pink(n, f"fg_mh{ch}"), "bandpass", [420.0, 1150.0], 2) * slow_lfo(n, 7.5, f"fg_mhl{ch}", 0.38, loop_s=seconds) * 0.16
        cont.append(damp * 0.90 + drift + mist_hi)
        # Subtle hollow distant misty air-column undertone (exact loop-periodic)
        f1 = quantize_loop_hz(73.4 + (0.11 if c_idx == 0 else -0.11), seconds)
        f2 = quantize_loop_hz(110.0 + (-0.11 if c_idx == 0 else 0.11), seconds)
        under = (0.65 * np.sin(2.0 * np.pi * f1 * tt_loop) + 0.35 * np.sin(2.0 * np.pi * f2 * tt_loop + 0.8))
        under *= slow_lfo(loop_n, 9.0, f"fg_ul{ch}", 0.65, loop_s=seconds) * 0.045
        circ.append(under)
    return _finalize_bed(cont[0], cont[1], seconds, circular_l=circ[0], circular_r=circ[1], crosstalk=0.20)


@bed_recipe("WTH-SNOW-SOFT")
def _bed_snow_soft(seconds: float) -> np.ndarray:
    loop_n, fade_n, pre_n, n, _ = _render_bed_buffers(seconds)
    chans = []
    for ch in ("L", "R"):
        sw = slow_lfo(n, 7.5, f"sn_sw{ch}", 0.30, loop_s=seconds)
        # Acoustic snow-blanket softness (warm cushioned low-mid air)
        hush = filt(brown(n, f"sn_h{ch}"), "bandpass", [58.0, 320.0], 2) * sw * 0.85
        fc_air = 310.0 + 340.0 * slow_lfo(n, 9.0, f"sn_fc{ch}", 1.0, loop_s=seconds)
        cold_air = svf_sweep(pink(n, f"sn_a{ch}"), fc_air, q=2.5, mode="bandpass") * sw * 0.42
        # Gossamer delicate falling snow-crystal whisper (very gentle, silky)
        crystals = filt(pink(n, f"sn_c{ch}"), "bandpass", [2600.0, 6200.0], 2) * slow_lfo(n, 4.5, f"sn_cl{ch}", 0.35, loop_s=seconds) * 0.11
        chans.append(hush + cold_air + crystals)
    return _finalize_bed(chans[0], chans[1], seconds, crosstalk=0.18)


@bed_recipe("WTH-BLIZZARD-HOWL")
def _bed_blizzard_howl(seconds: float) -> np.ndarray:
    loop_n, fade_n, pre_n, n, _ = _render_bed_buffers(seconds)
    cont, circ = [], []
    for c_idx, ch in enumerate(("L", "R")):
        surge = slow_lfo(n, 4.5, f"bz_su{ch}", 0.50, loop_s=seconds)
        gale = filt(brown(n, f"bz_g{ch}"), "bandpass", [48.0, 230.0], 2) * surge * 0.90
        # Twin-band arctic howling pitch contours
        fc1 = 340.0 + 420.0 * slow_lfo(n, 6.0, f"bz_f1{ch}", 1.0, loop_s=seconds)
        fc2 = 760.0 + 620.0 * slow_lfo(n, 4.5, f"bz_f2{ch}", 1.0, loop_s=seconds)
        howl1 = svf_sweep(pink(n, f"bz_h1{ch}"), fc1, q=4.8, mode="bandpass") * surge * 0.56
        howl2 = svf_sweep(pink(n, f"bz_h2{ch}"), fc2, q=6.0, mode="bandpass") * (surge ** 1.35) * 0.25
        # Driving ice-pellet sleet veil
        sleet_veil = filt(pink(n, f"bz_sl{ch}"), "bandpass", [1900.0, 6200.0], 2) * (surge ** 1.4) * 0.22
        cont.append(gale + howl1 + howl2 + sleet_veil)
        # Crisp driven ice-crystal grains
        pellets = _scatter_raindrops(loop_n, int(seconds * 55), f"bz_pl{ch}", (0.005, 0.013), (2200.0, 5800.0), amp_pow=1.7, decay_k=6.5)
        circ.append(pellets * 0.14)
    return _finalize_bed(cont[0], cont[1], seconds, circular_l=circ[0], circular_r=circ[1], crosstalk=0.14)


@bed_recipe("WTH-UNDERGROUND-DRIP")
def _bed_underground_drip(seconds: float) -> np.ndarray:
    loop_n, fade_n, pre_n, n, _ = _render_bed_buffers(seconds)
    cont, circ = [], []
    for c_idx, ch in enumerate(("L", "R")):
        draft = filt(brown(n, f"ud_d{ch}"), "bandpass", [42.0, 175.0], 2) * slow_lfo(n, 9.0, f"ud_dl{ch}", 0.26, loop_s=seconds) * 0.56
        vault = filt(pink(n, f"ud_v{ch}"), "bandpass", [185.0, 560.0], 2) * slow_lfo(n, 6.0, f"ud_vl{ch}", 0.34, loop_s=seconds) * 0.48
        cont.append(draft + vault)
        # Circularly placed echoing cavern water drips (spread evenly across the 18 s loop)
        drips = np.zeros(loop_n, dtype=np.float64)
        r = rng_for(f"ud_dr{ch}")
        n_drips = 13
        for k in range(n_drips):
            t_pos = ((k + 0.35 + 0.25 * c_idx) / n_drips + r.uniform(-0.022, 0.022)) % 1.0
            f0 = r.uniform(680.0, 1520.0)
            bub = water_bubble(f0, f0 * r.uniform(1.45, 2.05), r.uniform(0.028, 0.058), f"ud_b{ch}{k}")
            circular_add(drips, bub * r.uniform(0.32, 0.62), int(t_pos * loop_n))
        # Subtle distant gravel dust trickle
        grit = _scatter_raindrops(loop_n, int(seconds * 5), f"ud_gr{ch}", (0.012, 0.028), (950.0, 2800.0), amp_pow=2.0, decay_k=5.5)
        circ.append(circular_reverb_mono(drips * 0.92 + grit * 0.14, 1.55, 0.58, 2500.0, f"ud_rv{ch}"))
    return _finalize_bed(cont[0], cont[1], seconds, circular_l=circ[0], circular_r=circ[1], crosstalk=0.18)


@bed_recipe("WTH-ABYSS-PRESSURE")
def _bed_abyss_pressure(seconds: float) -> np.ndarray:
    loop_n, fade_n, pre_n, n, _ = _render_bed_buffers(seconds)
    tt_loop = np.arange(loop_n, dtype=np.float64) / SR
    cont, circ = [], []
    for c_idx, ch in enumerate(("L", "R")):
        # Deep hydrostatic ocean weight & bulkhead turbulence
        ocean = filt(brown(n, f"ab_o{ch}"), "bandpass", [34.0, 145.0], 2) * slow_lfo(n, 6.0, f"ab_ol{ch}", 0.32, loop_s=seconds) * 0.66
        fc_surge = 165.0 + 310.0 * slow_lfo(n, 9.0, f"ab_fc{ch}", 1.0, loop_s=seconds)
        surge = svf_sweep(pink(n, f"ab_s{ch}"), fc_surge, q=1.8, mode="bandpass") * 0.54
        cont.append(ocean + surge)
        # Exact loop-periodic submarine hull resonance harmonics
        f1 = quantize_loop_hz(46.0 + (0.11 if c_idx == 0 else -0.11), seconds)
        f2 = quantize_loop_hz(92.0 + (-0.17 if c_idx == 0 else 0.17), seconds)
        f3 = quantize_loop_hz(138.0, seconds)
        hull = (0.50 * np.sin(2.0 * np.pi * f1 * tt_loop)
                + 0.34 * np.sin(2.0 * np.pi * f2 * tt_loop + 0.7)
                + 0.18 * np.sin(2.0 * np.pi * f3 * tt_loop + 1.4)) * slow_lfo(loop_n, 6.0, f"ab_hl{ch}", 0.35, loop_s=seconds) * 0.24
        # Occasional slow pressurized metallic hull stress groans (circularly placed & reverbed)
        groans = np.zeros(loop_n, dtype=np.float64)
        r = rng_for(f"ab_gr{ch}")
        for k in range(4):
            t_pos = ((k + 0.18 + 0.14 * c_idx) / 4.0 + r.uniform(-0.035, 0.035)) % 1.0
            gdur = r.uniform(0.95, 1.45)
            gt = time_axis(gdur)
            gu = gt / gdur
            slip = 26.0 - 11.0 * gu + 3.0 * np.sin(2.0 * np.pi * 2.4 * gu)
            ph = 2.0 * np.pi * np.cumsum(slip) / SR
            exc = (np.maximum(0.0, np.sin(ph)) ** 7) * (np.sin(np.pi * gu) ** 1.2)
            f_m = r.uniform(185.0, 265.0)
            body = formant_bank(exc, [(f_m, 7.5, 0.85), (f_m * 1.92, 8.0, 0.75), (f_m * 3.08, 7.0, 0.42)])
            body = filt(body, "bandpass", [140.0, 1150.0], 2)
            body /= np.sqrt(np.mean(body ** 2)) + 1e-12
            circular_add(groans, body * r.uniform(0.18, 0.30), int(t_pos * loop_n))
        circ.append(hull + circular_reverb_mono(groans, 1.4, 0.55, 1600.0, f"ab_rv{ch}"))
    return _finalize_bed(cont[0], cont[1], seconds, hp_hz=22.0, circular_l=circ[0], circular_r=circ[1], crosstalk=0.18)


@bed_recipe("WTH-ANOMALY-HELLMOUTH")
def _bed_anomaly_hellmouth(seconds: float) -> np.ndarray:
    loop_n, fade_n, pre_n, n, _ = _render_bed_buffers(seconds)
    tt_loop = np.arange(loop_n, dtype=np.float64) / SR
    cont, circ = [], []
    for c_idx, ch in enumerate(("L", "R")):
        # Dark hollow stone-arch wind & ominous crimson mist air
        arch_src = pink(n, f"hm_a{ch}") * slow_lfo(n, 6.0, f"hm_al{ch}", 0.38, loop_s=seconds)
        arch = formant_bank(arch_src, [(165.0, 3.2, 0.85), (360.0, 3.8, 0.65), (740.0, 4.2, 0.35)]) * 0.68
        deep_air = filt(brown(n, f"hm_d{ch}"), "bandpass", [38.0, 155.0], 2) * slow_lfo(n, 4.5, f"hm_dl{ch}", 0.32, loop_s=seconds) * 0.58
        # Rising dry ash/cinder whisper
        ash = filt(pink(n, f"hm_as{ch}"), "bandpass", [1300.0, 4400.0], 2) * slow_lfo(n, 3.6, f"hm_asl{ch}", 0.50, loop_s=seconds) * 0.22
        cont.append(deep_air + arch + ash)
        # Ominous exact loop-periodic beating sub-pulse + subtle dark tritone/minor-2nd dread tension
        f_sub1 = quantize_loop_hz(40.0, seconds)
        f_sub2 = quantize_loop_hz(40.222 if c_idx == 0 else 39.778, seconds)
        f_mid1 = quantize_loop_hz(120.0, seconds)
        f_mid2 = quantize_loop_hz(127.11, seconds)  # eerie subtle minor-2nd tension
        f_hi = quantize_loop_hz(240.0 + (0.167 if c_idx == 0 else -0.167), seconds)
        pulse = (0.48 * np.sin(2.0 * np.pi * f_sub1 * tt_loop)
                 + 0.40 * np.sin(2.0 * np.pi * f_sub2 * tt_loop + 0.5)
                 + 0.24 * np.sin(2.0 * np.pi * f_mid1 * tt_loop + 1.1)
                 + 0.18 * np.sin(2.0 * np.pi * f_mid2 * tt_loop + 2.3)
                 + 0.10 * np.sin(2.0 * np.pi * f_hi * tt_loop + 0.7))
        pulse *= slow_lfo(loop_n, 4.5, f"hm_pl{ch}", 0.45, loop_s=seconds) * 0.24
        # Delicate rising cinder crackles
        cinders = _scatter_raindrops(loop_n, int(seconds * 18), f"hm_cn{ch}", (0.005, 0.015), (1800.0, 4800.0), amp_pow=2.0, decay_k=7.0)
        circ.append(pulse + circular_reverb_mono(cinders * 0.15, 0.85, 0.35, 3000.0, f"hm_rv{ch}"))
    return _finalize_bed(cont[0], cont[1], seconds, hp_hz=22.0, circular_l=circ[0], circular_r=circ[1], crosstalk=0.18)


@bed_recipe("WTH-ANOMALY-UFO")
def _bed_anomaly_ufo(seconds: float) -> np.ndarray:
    loop_n, fade_n, pre_n, n, _ = _render_bed_buffers(seconds)
    tt_loop = np.arange(loop_n, dtype=np.float64) / SR
    cont, circ = [], []
    for c_idx, ch in enumerate(("L", "R")):
        # Nocturnal prairie ion-storm wind + vintage AM radio static drift
        wind = filt(pink(n, f"uf_w{ch}"), "bandpass", [110.0, 720.0], 2) * slow_lfo(n, 6.0, f"uf_wl{ch}", 0.38, loop_s=seconds) * 0.58
        fc_ion = 460.0 + 820.0 * slow_lfo(n, 4.5, f"uf_fc{ch}", 1.0, loop_s=seconds)
        ion_air = svf_sweep(pink(n, f"uf_ia{ch}"), fc_ion, q=3.8, mode="bandpass") * 0.32
        static = filt(pink(n, f"uf_st{ch}"), "bandpass", [1500.0, 4400.0], 2) * slow_lfo(n, 3.0, f"uf_stl{ch}", 0.55, loop_s=seconds) * 0.14
        cont.append(wind + ion_air + static)
        # Exact loop-periodic electromagnetic saucer hum (60/120/180 Hz + slow rotating phase beat)
        f60a = quantize_loop_hz(60.0, seconds)
        f60b = quantize_loop_hz(60.222 if c_idx == 0 else 59.778, seconds)
        f120 = quantize_loop_hz(120.0 + (0.167 if c_idx == 0 else -0.167), seconds)
        f180 = quantize_loop_hz(180.0, seconds)
        em = (0.50 * np.sin(2.0 * np.pi * f60a * tt_loop)
              + 0.38 * np.sin(2.0 * np.pi * f60b * tt_loop + 0.6)
              + 0.28 * np.sin(2.0 * np.pi * f120 * tt_loop + 1.2)
              + 0.14 * np.sin(2.0 * np.pi * f180 * tt_loop + 0.3))
        em *= slow_lfo(loop_n, 4.5, f"uf_eml{ch}", 0.36, loop_s=seconds) * 0.24
        # Ionosphere shimmering harmonic wobble (exact loop-periodic)
        f_sh1 = quantize_loop_hz(440.0 + (0.333 if c_idx == 0 else -0.333), seconds)
        f_sh2 = quantize_loop_hz(660.0 + (-0.278 if c_idx == 0 else 0.278), seconds)
        shimmer = (0.55 * np.sin(2.0 * np.pi * f_sh1 * tt_loop)
                   + 0.45 * np.sin(2.0 * np.pi * f_sh2 * tt_loop + 1.5))
        shimmer *= slow_lfo(loop_n, 6.0, f"uf_shl{ch}", 0.78, loop_s=seconds) * 0.070
        # Soft static-corona micro-sparks
        corona = _scatter_raindrops(loop_n, int(seconds * 14), f"uf_cr{ch}", (0.004, 0.012), (2400.0, 5600.0), amp_pow=2.0, decay_k=7.5)
        circ.append(em + shimmer + corona * 0.085)
    return _finalize_bed(cont[0], cont[1], seconds, circular_l=circ[0], circular_r=circ[1], crosstalk=0.16)


@bed_recipe("WTH-ANOMALY-ARCANE")
def _bed_anomaly_arcane(seconds: float) -> np.ndarray:
    loop_n, fade_n, pre_n, n, _ = _render_bed_buffers(seconds)
    tt_loop = np.arange(loop_n, dtype=np.float64) / SR
    cont, circ = [], []
    chord_notes = ("D3", "A3", "E4", "F#4", "A4")
    for c_idx, ch in enumerate(("L", "R")):
        # Swirling velvety astral breeze
        sw = slow_lfo(n, 6.0, f"ar_sw{ch}", 0.32, loop_s=seconds)
        air_lo = filt(pink(n, f"ar_lo{ch}"), "bandpass", [85.0, 420.0], 2) * sw * 0.65
        fc_vortex = 380.0 + 520.0 * slow_lfo(n, 7.2, f"ar_fc{ch}", 1.0, loop_s=seconds)
        vortex = svf_sweep(pink(n, f"ar_vx{ch}"), fc_vortex, q=2.6, mode="bandpass") * sw * 0.40
        cont.append(air_lo + vortex)
        # Lush exact loop-periodic crystalline Lydian harmonic pad
        pad = np.zeros(loop_n, dtype=np.float64)
        for idx, n_name in enumerate(chord_notes):
            det = (0.167 if c_idx == 0 else -0.167) * (1 + idx * 0.5)
            f = quantize_loop_hz(note_hz(n_name) + det, seconds)
            lfo = slow_lfo(loop_n, 4.5 + 1.5 * idx, f"ar_p{ch}{idx}", 0.75, loop_s=seconds)
            pad += (np.sin(2.0 * np.pi * f * tt_loop + idx * 1.15) / (1.0 + 0.45 * idx)) * lfo
        pad *= 0.145
        # Soft floating mana-crystal sparkles (circularly placed into ethereal reverb)
        sparkles = np.zeros(loop_n, dtype=np.float64)
        r = rng_for(f"ar_sp{ch}")
        spark_notes = [note_hz(x) for x in ("D5", "E5", "F#5", "A5", "B5", "D6")]
        for k in range(16):
            t_pos = ((k + 0.3 * c_idx) / 16.0 + r.uniform(-0.028, 0.028)) % 1.0
            f0 = spark_notes[int(r.integers(0, len(spark_notes)))]
            g = modal_grain(f0, [(1.0, 1.0, 0.24), (2.0, 0.35, 0.14), (3.0, 0.15, 0.08)],
                            dur=0.42, strike_hz=(3200.0, 6800.0), strike_gain=0.06, seed=f"ar_mg{ch}{k}")
            circular_add(sparkles, g * r.uniform(0.055, 0.105), int(t_pos * loop_n))
        circ.append(pad + circular_reverb_mono(sparkles, 1.4, 0.55, 5000.0, f"ar_rv{ch}"))
    return _finalize_bed(cont[0], cont[1], seconds, circular_l=circ[0], circular_r=circ[1], crosstalk=0.18)


@bed_recipe("WTH-ANOMALY-FROST")
def _bed_anomaly_frost(seconds: float) -> np.ndarray:
    loop_n, fade_n, pre_n, n, _ = _render_bed_buffers(seconds)
    tt_loop = np.arange(loop_n, dtype=np.float64) / SR
    cont, circ = [], []
    aurora_notes = ("E4", "B4", "G5", "D6")
    for c_idx, ch in enumerate(("L", "R")):
        surge = slow_lfo(n, 6.0, f"af_su{ch}", 0.38, loop_s=seconds)
        arctic = filt(brown(n, f"af_a{ch}"), "bandpass", [58.0, 260.0], 2) * surge * 0.62
        fc_wh = 440.0 + 540.0 * slow_lfo(n, 7.2, f"af_fc{ch}", 1.0, loop_s=seconds)
        whistle = svf_sweep(pink(n, f"af_wh{ch}"), fc_wh, q=4.2, mode="bandpass") * surge * 0.42
        rime = filt(pink(n, f"af_rm{ch}"), "bandpass", [2200.0, 6200.0], 2) * slow_lfo(n, 4.5, f"af_rml{ch}", 0.42, loop_s=seconds) * 0.19
        cont.append(arctic + whistle + rime)
        # Singing polar aurora glass-ice harmonic sheen (exact loop-periodic)
        sheen = np.zeros(loop_n, dtype=np.float64)
        for idx, n_name in enumerate(aurora_notes):
            det = (0.222 if c_idx == 0 else -0.222) * (1 + idx * 0.4)
            f = quantize_loop_hz(note_hz(n_name) + det, seconds)
            lfo = slow_lfo(loop_n, 4.5 + 1.8 * idx, f"af_sh{ch}{idx}", 0.80, loop_s=seconds)
            sheen += (np.sin(2.0 * np.pi * f * tt_loop + idx * 0.9) / (1.0 + 0.55 * idx)) * lfo
        sheen *= 0.125
        # Distant glacier micro-cracks & frost-crystal pings
        cracks = np.zeros(loop_n, dtype=np.float64)
        r = rng_for(f"af_cr{ch}")
        for k in range(10):
            t_pos = ((k + 0.25 + 0.22 * c_idx) / 10.0 + r.uniform(-0.025, 0.025)) % 1.0
            f0 = r.uniform(1400.0, 3200.0)
            g = modal_grain(f0, [(1.0, 0.9, 0.032), (2.18, 0.5, 0.020), (3.44, 0.25, 0.012)],
                            dur=0.075, strike_hz=(2200.0, 6400.0), strike_gain=0.55, seed=f"af_cg{ch}{k}")
            circular_add(cracks, g * r.uniform(0.095, 0.185), int(t_pos * loop_n))
        circ.append(sheen + circular_reverb_mono(cracks, 1.25, 0.48, 4400.0, f"af_rv{ch}"))
    return _finalize_bed(cont[0], cont[1], seconds, circular_l=circ[0], circular_r=circ[1], crosstalk=0.16)


@bed_recipe("WTH-ANOMALY-MOTHMAN")
def _bed_anomaly_mothman(seconds: float) -> np.ndarray:
    """Appalachian Ohio River Mothman crimson mist: hollow steel bridge-truss wind hum,
    deep foggy river valley dread, eerie nocturnal wing-flutter gusts, and soft crimson static."""
    loop_n, fade_n, pre_n, n, _ = _render_bed_buffers(seconds)
    tt_loop = np.arange(loop_n, dtype=np.float64) / SR
    cont, circ = [], []
    for c_idx, ch in enumerate(("L", "R")):
        # Deep damp Ohio River fog bank + hollow iron cantilever bridge wind
        swell = slow_lfo(n, 6.0, f"mm_sw{ch}", 0.36, loop_s=seconds)
        river_sub = filt(brown(n, f"mm_rv{ch}"), "bandpass", [36.0, 145.0], 2) * swell * 0.72
        fc_truss = 190.0 + 185.0 * slow_lfo(n, 9.0, f"mm_fc{ch}", 1.0, loop_s=seconds)
        truss_air = svf_sweep(pink(n, f"mm_ta{ch}"), fc_truss, q=3.1, mode="bandpass") * swell * 0.54
        truss_res = formant_bank(
            pink(n, f"mm_tr{ch}") * slow_lfo(n, 7.2, f"mm_trl{ch}", 0.44, loop_s=seconds),
            [(132.0, 4.5, 0.78), (288.0, 5.2, 0.56), (595.0, 5.5, 0.28)],
        ) * 0.42
        # Soft nocturnal red-eye static / distant radio whisper (warmly rolled off above 4.8 kHz)
        static = filt(pink(n, f"mm_st{ch}"), "bandpass", [1600.0, 4500.0], 2) * slow_lfo(n, 4.5, f"mm_stl{ch}", 0.58, loop_s=seconds) * 0.13
        cont.append(river_sub + truss_air + truss_res + static)

        # Exact loop-periodic eerie steel-cable / fog-valley suspended minor-6th hum
        f1 = quantize_loop_hz(55.0 + (0.111 if c_idx == 0 else -0.111), seconds)
        f2 = quantize_loop_hz(82.41 + (-0.167 if c_idx == 0 else 0.167), seconds)
        f3 = quantize_loop_hz(174.61 + (0.222 if c_idx == 0 else -0.222), seconds)  # eerie F3 over A1/E2
        hum = (
            0.52 * np.sin(2.0 * np.pi * f1 * tt_loop)
            + 0.34 * np.sin(2.0 * np.pi * f2 * tt_loop + 0.9)
            + 0.16 * np.sin(2.0 * np.pi * f3 * tt_loop + 1.8)
        ) * slow_lfo(loop_n, 6.0, f"mm_hl{ch}", 0.50, loop_s=seconds) * 0.19

        # Occasional eerie nocturnal moth-wing flutter bursts + distant bridge-chitter grains
        flutter = np.zeros(loop_n, dtype=np.float64)
        r = rng_for(f"mm_fl{ch}")
        for k in range(6):
            t_pos = ((k + 0.16 + 0.12 * c_idx) / 6.0 + r.uniform(-0.02, 0.02)) % 1.0
            fdur = r.uniform(0.36, 0.58)
            ft = time_axis(fdur)
            fu = ft / fdur
            rate_hz = r.uniform(11.5, 16.5)
            flap_env = (np.sin(np.pi * fu) ** 1.4) * (0.35 + 0.65 * (np.maximum(0.0, np.sin(2.0 * np.pi * rate_hz * ft)) ** 2.0))
            wing = filt(pink(len(ft), f"mm_wg{ch}{k}"), "bandpass", [210.0, 960.0], 2) * flap_env
            wing /= np.sqrt(np.mean(wing ** 2)) + 1e-12
            circular_add(flutter, wing * r.uniform(0.09, 0.15), int(t_pos * loop_n))

        chitter = _scatter_raindrops(loop_n, int(seconds * 10), f"mm_ch{ch}", (0.005, 0.013), (2000.0, 4600.0), amp_pow=2.1, decay_k=7.5)
        circ.append(hum + circular_reverb_mono(flutter + chitter * 0.10, 1.35, 0.50, 2600.0, f"mm_crv{ch}"))
    return _finalize_bed(cont[0], cont[1], seconds, hp_hz=22.0, circular_l=circ[0], circular_r=circ[1], crosstalk=0.22)


# ------------------------------------------------------------------ 3 Weather Spot Bank Recipes (x3 variants each)
SPOT_RECIPES: dict[str, Callable[[], list[np.ndarray]]] = {}


def spot_recipe(bank_id: str):
    def deco(fn: Callable[[], list[np.ndarray]]):
        SPOT_RECIPES[bank_id] = fn
        return fn
    return deco


@spot_recipe("WTH-THUNDER-CLOSE")
def _spot_thunder_close() -> list[np.ndarray]:
    """3 variants of sharp nearby lightning whip-crack (punchy 2-7 kHz transient at t=18-45 ms)
    + explosive air-tear shockwave + rolling stereo thunder tail (3.4-4.1 s)."""
    out = []
    # Distinct leader-crack patterns & rolling echo timings per variant
    patterns = [
        {"dur": 3.55, "cracks": [(0.016, 1.00, 0.022), (0.042, 0.62, 0.028), (0.145, 0.48, 0.045)],
         "rolls": [(0.26, 0.85, 0.55), (0.92, 0.62, 0.72), (1.70, 0.38, 0.85)]},
        {"dur": 3.85, "cracks": [(0.016, 0.85, 0.019), (0.036, 1.00, 0.026), (0.195, 0.46, 0.050)],
         "rolls": [(0.32, 0.90, 0.62), (1.08, 0.68, 0.78), (1.94, 0.40, 0.90)]},
        {"dur": 3.65, "cracks": [(0.016, 1.00, 0.024), (0.052, 0.72, 0.030), (0.175, 0.54, 0.042)],
         "rolls": [(0.28, 0.80, 0.52), (0.86, 0.72, 0.68), (1.56, 0.48, 0.82), (2.20, 0.25, 0.70)]},
    ]
    for v, cfg in enumerate(patterns):
        dur = cfg["dur"]
        tt = time_axis(dur)
        n = len(tt)
        chans_body = []
        chans_whip = []
        for c_idx, ch in enumerate(("L", "R")):
            r = rng_for(f"tc_{v}_{ch}")
            sig_body = np.zeros(n, dtype=np.float64)
            sig_whip = np.zeros(n, dtype=np.float64)
            # 1) Branched lightning whip-cracks (crisp 2-7 kHz air-split) + punchy mid air-tear + shockwave
            for ci, (t0, amp, dec_s) in enumerate(cfg["cracks"]):
                # Tight 2 ms stereo ITD for wide crack localization without L/R energy skew
                t_st = t0 + (0.002 if (ci + c_idx) % 2 == 1 else 0.0)
                dt = np.maximum(0.0, tt - t_st)
                active = (tt >= t_st).astype(np.float64)
                # Razor-sharp 0.8 ms attack, 16-30 ms explosive dielectric whip-crack in 2.0-7.0 kHz
                env_whip = np.minimum(1.0, dt / 0.0008) * np.exp(-dt / dec_s) * active
                whip_hi = filt(white(n, f"tc_wh{v}_{ci}_{ch}"), "bandpass", [2100.0, 6900.0], 3) * env_whip
                # Branched leader-step micro-snaps (2-4.8 kHz crisp electric rip)
                env_snap = np.minimum(1.0, dt / 0.0015) * np.exp(-dt / (dec_s * 1.9)) * active
                snap_mid = filt(white(n, f"tc_sn{v}_{ci}_{ch}"), "bandpass", [1650.0, 4800.0], 2) * env_snap
                # Mid-band air-tear punch + sub-shockwave thump (delayed slightly so crack hits first!)
                dt_body = np.maximum(0.0, dt - 0.012)
                act_body = (dt >= 0.012).astype(np.float64)
                env_tear = np.minimum(1.0, dt_body / 0.010) * np.exp(-dt_body / (dec_s * 4.2)) * act_body
                tear = filt(pink(n, f"tc_tr{v}_{ci}_{ch}"), "bandpass", [220.0, 1750.0], 2) * env_tear
                f_sh = 118.0 * np.exp(-dt_body * 11.0) + 38.0
                shock = np.sin(2.0 * np.pi * np.cumsum(f_sh) / SR + r.uniform(0, 6.28)) * np.exp(-dt_body * 6.0) * act_body
                sig_whip += (whip_hi * 4.40 + snap_mid * 2.20) * amp
                sig_body += (tear * 1.15 + shock * 0.58) * amp
            # 2) Rolling valley thunder echoes sweeping downward in cutoff
            for ri, (t0, amp, rdur) in enumerate(cfg["rolls"]):
                t_st = t0 + (0.032 if (ri + c_idx) % 2 == 1 else 0.0)
                dt = np.maximum(0.0, tt - t_st)
                active = (tt >= t_st).astype(np.float64)
                env_r = np.minimum(1.0, dt / (rdur * 0.25)) * np.exp(-np.maximum(0.0, dt - rdur * 0.22) / rdur) * active
                fc_r = 310.0 * np.exp(-dt * 0.85) + 62.0
                roll = svf_sweep(brown(n, f"tc_rl{v}_{ri}_{ch}"), fc_r, q=1.2, mode="lowpass") * env_r
                mid_r = filt(pink(n, f"tc_rm{v}_{ri}_{ch}"), "bandpass", [95.0, 480.0], 2) * (env_r ** 1.3) * 0.36
                sig_body += (roll * 0.88 + mid_r) * amp
            chans_body.append(soft_sat(sig_body, 1.55))
            chans_whip.append(soft_sat(sig_whip, 1.35))
        # Reverb body darkly (valley thunder), keep whip-crack crisp & bright with short bright reflection!
        st_body = stereo_reverb(np.stack(chans_body), seconds=1.75, wet=0.38, damp_hz=1850.0, seed=f"tc_rv{v}")
        st_whip = stereo_reverb(np.stack(chans_whip), seconds=0.55, wet=0.22, damp_hz=5600.0, seed=f"tc_wrv{v}")
        n_out = int(round((dur + 0.45) * SR))
        st = st_body[:, :n_out].copy()
        wlen = min(n_out, st_whip.shape[1])
        st[:, :wlen] += st_whip[:, :wlen]
        out.append(st)
    return out


@spot_recipe("WTH-THUNDER-DIST")
def _spot_thunder_dist() -> list[np.ndarray]:
    """3 variants of deep muffled rolling thunder from across the horizon (3.6-4.3 s)."""
    out = []
    patterns = [
        {"dur": 3.70, "surges": [(0.08, 0.85, 0.72), (0.78, 1.00, 0.85), (1.72, 0.52, 0.92)]},
        {"dur": 3.95, "surges": [(0.06, 1.00, 0.68), (0.98, 0.78, 0.82), (1.88, 0.65, 0.88), (2.55, 0.32, 0.75)]},
        {"dur": 3.60, "surges": [(0.10, 0.65, 0.58), (0.62, 0.95, 0.82), (1.42, 0.80, 0.95)]},
    ]
    for v, cfg in enumerate(patterns):
        dur = cfg["dur"]
        tt = time_axis(dur)
        n = len(tt)
        chans = []
        for c_idx, ch in enumerate(("L", "R")):
            sig = np.zeros(n, dtype=np.float64)
            for si, (t0, amp, sdur) in enumerate(cfg["surges"]):
                t_st = t0 + (0.048 if (si + c_idx) % 2 == 1 else 0.0)
                dt = np.maximum(0.0, tt - t_st)
                active = (tt >= t_st).astype(np.float64)
                env = np.minimum(1.0, dt / (sdur * 0.35)) * np.exp(-np.maximum(0.0, dt - sdur * 0.28) / sdur) * active
                fc_lo = 195.0 * np.exp(-dt * 0.55) + 52.0
                rumble = svf_sweep(brown(n, f"td_r{v}_{si}_{ch}"), fc_lo, q=1.1, mode="lowpass") * env
                # Distant cloud-body warmth (heavily attenuated above 380 Hz)
                cloud = filt(pink(n, f"td_c{v}_{si}_{ch}"), "bandpass", [65.0, 340.0], 2) * (env ** 1.25) * 0.36
                sig += (rumble * 1.05 + cloud) * amp
            sig = filt(soft_sat(sig, 1.45), "lowpass", 460.0, 2)
            chans.append(sig)
        st = np.stack(chans)
        st = stereo_reverb(st, seconds=1.95, wet=0.42, damp_hz=950.0, seed=f"td_rv{v}")
        st = st[:, :int(round((dur + 0.45) * SR))]
        out.append(st)
    return out


@spot_recipe("WTH-BLIZZARD-GUST")
def _spot_blizzard_gust() -> list[np.ndarray]:
    """3 variants of sweeping icy blizzard wind gust with howling crest and sleet lash (2.5-3.4 s)."""
    out = []
    configs = [
        {"dur": 2.75, "peak_u": 0.32, "f_lo": 320.0, "f_hi": 880.0, "pan_dir": +1.0},
        {"dur": 3.15, "peak_u": 0.38, "f_lo": 280.0, "f_hi": 760.0, "pan_dir": 0.0},
        {"dur": 2.90, "peak_u": 0.28, "f_lo": 360.0, "f_hi": 960.0, "pan_dir": -1.0},
    ]
    for v, cfg in enumerate(configs):
        dur = cfg["dur"]
        tt = time_axis(dur)
        n = len(tt)
        u = tt / dur
        pu = cfg["peak_u"]
        # Asymmetric expressive gust swell (swift rise, long icy tail)
        rise = np.clip(u / pu, 0.0, 1.0)
        fall = np.clip((u - pu) / (1.0 - pu), 0.0, 1.0)
        env = np.where(u <= pu, np.sin(0.5 * np.pi * rise) ** 1.35, np.cos(0.5 * np.pi * fall) ** 1.75)
        if v == 1:
            # Double-crested arctic squall
            env = np.clip(env + 0.42 * np.exp(-((u - 0.62) / 0.14) ** 2), 0.0, 1.15)
        chans = []
        for c_idx, ch in enumerate(("L", "R")):
            # Gentle L<->R crest timing offset (~85 ms) for sweeping spatial motion with balanced energy
            shift_s = cfg["pan_dir"] * (0.045 if c_idx == 1 else -0.045)
            u_ch = np.clip((tt - shift_s) / dur, 0.0, 1.0)
            env_ch = np.interp(u_ch, u, env)
            # Deep icy air wall
            wall = filt(brown(n, f"bg_w{v}_{ch}"), "bandpass", [55.0, 290.0], 2) * env_ch * 0.85
            # Soaring resonant howl arc
            f_howl = cfg["f_lo"] + (cfg["f_hi"] - cfg["f_lo"]) * (env_ch ** 1.15)
            howl = svf_sweep(pink(n, f"bg_h{v}_{ch}"), f_howl, q=4.6, mode="bandpass") * (env_ch ** 1.1) * 0.68
            f_whistle = f_howl * 1.68
            whistle = svf_sweep(pink(n, f"bg_wh{v}_{ch}"), f_whistle, q=5.8, mode="bandpass") * (env_ch ** 1.45) * 0.26
            # Stinging sleet & ice-crystal lash peaking at crest
            sleet = filt(pink(n, f"bg_sl{v}_{ch}"), "bandpass", [1900.0, 6200.0], 2) * (env_ch ** 1.7) * 0.34
            chans.append(wall + howl + whistle + sleet)
        st = stereo_crosstalk(np.stack(chans), bleed=0.14, delay_ms=1.1)
        st = stereo_reverb(st, seconds=0.95, wet=0.22, damp_hz=3200.0, seed=f"bg_rv{v}")
        st = st[:, :int(round((dur + 0.25) * SR))]
        out.append(st)
    return out


# ------------------------------------------------------------------ .inl generation & contract check
def build_expected_inl_lines() -> list[str]:
    lines = ["// Generated by tools/audio/weather_audio_build.py - Weather Ambience Beds & Spot Banks."]
    for bid, _ in BED_SPECS:
        aname = "SW_" + bid.replace("-", "_")
        obj = f"{UE_DEST}/{aname}.{aname}"
        lines.append(f'S08_AUDIO_BANK(TEXT("{bid}"), TEXT("{obj}"))')
    for bid, _ in SPOT_SPECS:
        objs = []
        for idx in range(1, SPOT_VARIANTS + 1):
            aname = "SW_" + f"{bid}_{idx:02d}".replace("-", "_")
            objs.append(f"{UE_DEST}/{aname}.{aname}")
        lines.append(f'S08_AUDIO_BANK(TEXT("{bid}"), TEXT("{"|".join(objs)}"))')
    return lines


def write_weather_inl(inl_path: Path = INL_PATH) -> None:
    inl_path.parent.mkdir(parents=True, exist_ok=True)
    text = "\n".join(build_expected_inl_lines()) + "\n"
    inl_path.write_text(text, encoding="utf-8", newline="\n")


def parse_inl_contract(inl_path: Path = INL_PATH) -> dict[str, list[str]]:
    text = inl_path.read_text(encoding="utf-8")
    pat = re.compile(r'^S08_AUDIO_BANK\(TEXT\("([^"]+)"\),\s*TEXT\("([^"]+)"\)\)', re.MULTILINE)
    contract: dict[str, list[str]] = {}
    for m in pat.finditer(text):
        contract[m.group(1)] = [p.strip() for p in m.group(2).split("|") if p.strip()]
    return contract


def verify_manifest_against_inl(manifest_items: list[dict], inl_path: Path = INL_PATH) -> dict:
    contract = parse_inl_contract(inl_path)
    expected: dict[str, str] = {}
    for bank_id, paths in contract.items():
        for obj in paths:
            pkg = obj.split(".")[0]
            expected[pkg] = bank_id
    actual: dict[str, dict] = {}
    for it in manifest_items:
        pkg = f"{it['dest']}/{it['name']}"
        actual[pkg] = it
    missing = sorted(set(expected) - set(actual))
    extra = sorted(set(actual) - set(expected))
    expected_total = len(BED_SPECS) + len(SPOT_SPECS) * SPOT_VARIANTS
    return {
        "bankCount": len(contract),
        "expectedBankCount": len(BED_SPECS) + len(SPOT_SPECS),
        "expectedCount": len(expected),
        "actualCount": len(actual),
        "matchedCount": len(set(expected) & set(actual)),
        "missing": missing,
        "extra": extra,
        "ok": (
            len(missing) == 0
            and len(extra) == 0
            and len(expected) == expected_total
            and len(contract) == len(BED_SPECS) + len(SPOT_SPECS)
        ),
    }


# ------------------------------------------------------------------ UE 5.9 concurrency lock & runner
def _pid_alive_windows(pid: int) -> bool:
    if pid <= 0:
        return False
    PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
    STILL_ACTIVE = 259
    kernel32 = ctypes.windll.kernel32
    handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, int(pid))
    if not handle:
        err = ctypes.GetLastError()
        return err == 5
    try:
        code = ctypes.c_ulong(0)
        if kernel32.GetExitCodeProcess(handle, ctypes.byref(code)):
            return code.value == STILL_ACTIVE
        return True
    finally:
        kernel32.CloseHandle(handle)


def acquire_ue_lock(lock_path: Path = UE_CMD_LOCK, timeout_s: float = 600.0) -> None:
    """Atomic O_CREAT|O_EXCL lockfile acquisition with stale-PID recovery."""
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    deadline = time.time() + timeout_s
    while True:
        try:
            fd = os.open(str(lock_path), os.O_CREAT | os.O_EXCL | os.O_RDWR)
            try:
                payload = json.dumps({"pid": os.getpid(), "owner": "audio-weather", "ts": time.time()})
                os.write(fd, payload.encode("utf-8"))
            finally:
                os.close(fd)
            return
        except FileExistsError:
            try:
                st = lock_path.stat()
                age = time.time() - st.st_mtime
                if age > 10.0:
                    raw = lock_path.read_text(encoding="utf-8", errors="ignore").strip()
                    owner_pid = None
                    try:
                        data = json.loads(raw)
                        owner_pid = int(data.get("pid", 0))
                    except Exception:
                        m = re.search(r"\b(\d+)\b", raw)
                        if m:
                            owner_pid = int(m.group(1))
                    if (owner_pid and not _pid_alive_windows(owner_pid)) or age > 1800.0:
                        print(f"[lock] removing stale UE lockfile (pid={owner_pid}, age={age:.1f}s)", flush=True)
                        try:
                            lock_path.unlink()
                            continue
                        except OSError:
                            pass
            except OSError:
                pass
            if time.time() >= deadline:
                raise TimeoutError(f"Timed out waiting for UE lockfile {lock_path}")
            print(f"[lock] waiting for {lock_path}...", flush=True)
            time.sleep(1.5)


def release_ue_lock(lock_path: Path = UE_CMD_LOCK) -> None:
    try:
        if lock_path.exists():
            lock_path.unlink()
    except OSError:
        pass


def find_ue_cmd() -> Path:
    candidates = [
        Path("C:/Program Files/Epic Games/UE_5.9/Engine/Binaries/Win64/UnrealEditor-Cmd.exe"),
    ]
    for c in candidates:
        if c.exists():
            return c
    hits = list(Path("C:/Program Files/Epic Games").glob("UE_5*/Engine/Binaries/Win64/UnrealEditor-Cmd.exe"))
    if hits:
        return sorted(hits)[-1]
    raise FileNotFoundError("UnrealEditor-Cmd.exe not found")


# ------------------------------------------------------------------ pipeline phases
def build_audio(out_dir: Path, manifest_path: Path, inl_path: Path = INL_PATH,
                only: list[str] | None = None) -> dict:
    bed_ids_all = [bid for bid, _ in BED_SPECS]
    spot_ids_all = [bid for bid, _ in SPOT_SPECS]
    if set(BED_RECIPES) != set(bed_ids_all):
        raise RuntimeError(f"Bed recipe mismatch: missing={set(bed_ids_all) - set(BED_RECIPES)}, "
                           f"extra={set(BED_RECIPES) - set(bed_ids_all)}")
    if set(SPOT_RECIPES) != set(spot_ids_all):
        raise RuntimeError(f"Spot recipe mismatch: missing={set(spot_ids_all) - set(SPOT_RECIPES)}, "
                           f"extra={set(SPOT_RECIPES) - set(spot_ids_all)}")

    beds_dir = out_dir / "beds"
    spots_dir = out_dir / "spots"
    beds_dir.mkdir(parents=True, exist_ok=True)
    spots_dir.mkdir(parents=True, exist_ok=True)

    bed_desc = dict(BED_SPECS)
    spot_desc = dict(SPOT_SPECS)

    def _build_one_bed(bank_id: str) -> dict:
        bed_raw = BED_RECIPES[bank_id](BED_SECONDS)
        fname = f"{bank_id}.wav"
        fpath = beds_dir / fname
        _, m = master_bed(bed_raw, fpath)
        # Re-read the exact 16-bit WAV from disk so audit reflects the true imported PCM
        disk_arr, disk_sr = read_wav(fpath)
        assert disk_sr == SR and disk_arr.shape[0] == 2
        seams = detailed_seam_metrics(disk_arr)
        lr_db = lr_balance_db(disk_arr)
        asset_name = "SW_" + bank_id.replace("-", "_")
        return {
            "id": bank_id,
            "kind": "bed",
            "desc": bed_desc[bank_id],
            "source": "deterministic-physical-dsp",
            "license": "project-original-zero-debt",
            "file": fname,
            "src": str(fpath).replace("\\", "/"),
            "dest": UE_DEST,
            "name": asset_name,
            "assetPath": f"{UE_DEST}/{asset_name}.{asset_name}",
            "loop": True,
            "channels": 2,
            "sampleRate": SR,
            "bitDepth": 16,
            "seconds": round(disk_arr.shape[1] / SR, 3),
            "targetLufsI": BED_TARGET_LUFS,
            "measuredLufsI": round(m["I"], 2),
            "lra": round(m["LRA"], 2),
            "truePeakDbTp": round(m["TP"], 2),
            "lrDiffDb": lr_db,
            "seam": seams,
            "sha256": hashlib.sha256(fpath.read_bytes()).hexdigest()[:16],
        }

    def _build_one_spot(bank_id: str) -> dict:
        variants_raw = SPOT_RECIPES[bank_id]()
        if len(variants_raw) != SPOT_VARIANTS:
            raise RuntimeError(f"{bank_id} produced {len(variants_raw)} variants, expected {SPOT_VARIANTS}")
        bank_target_lufs = SPOT_TARGET_LUFS_BY_BANK.get(bank_id, SPOT_TARGET_LUFS)
        v_rows = []
        for idx, raw_st in enumerate(variants_raw, start=1):
            fname = f"{bank_id}_{idx:02d}.wav"
            fpath = spots_dir / fname
            hp = 22.0 if "THUNDER" in bank_id else 26.0
            _, m = master_spot(raw_st, fpath, hp_hz=hp, target_lufs=bank_target_lufs)
            disk_arr, disk_sr = read_wav(fpath)
            assert disk_sr == SR and disk_arr.shape[0] == 2
            lr_db = lr_balance_db(disk_arr)
            atk = spot_attack_metrics(disk_arr)
            asset_name = "SW_" + f"{bank_id}_{idx:02d}".replace("-", "_")
            v_rows.append({
                "file": fname,
                "src": str(fpath).replace("\\", "/"),
                "dest": UE_DEST,
                "name": asset_name,
                "assetPath": f"{UE_DEST}/{asset_name}.{asset_name}",
                "loop": False,
                "channels": 2,
                "sampleRate": SR,
                "bitDepth": 16,
                "seconds": round(disk_arr.shape[1] / SR, 3),
                "targetLufsI": bank_target_lufs,
                "measuredLufsI": round(m["I"], 2),
                "mMaxLufs": round(m["m_max"], 2),
                "lra": round(m["LRA"], 2),
                "truePeakDbTp": round(m["TP"], 2),
                "lrDiffDb": lr_db,
                "attack": atk,
                "sha256": hashlib.sha256(fpath.read_bytes()).hexdigest()[:16],
            })
        return {
            "id": bank_id,
            "kind": "spot",
            "desc": spot_desc[bank_id],
            "source": "deterministic-physical-dsp",
            "license": "project-original-zero-debt",
            "targetLufsI": bank_target_lufs,
            "variants": v_rows,
        }

    bed_ids = [bid for bid in bed_ids_all if not only or bid in only]
    spot_ids = [bid for bid in spot_ids_all if not only or bid in only]

    t0 = time.time()
    bed_results: list[dict] = []
    spot_results: list[dict] = []

    with ThreadPoolExecutor(max_workers=6) as pool:
        bed_futs = [(bid, pool.submit(_build_one_bed, bid)) for bid in bed_ids]
        for bid, fut in bed_futs:
            row = fut.result()
            bed_results.append(row)
            print(
                f"[BED]  {bid:<22s} | {row['seconds']:5.2f}s | I={row['measuredLufsI']:6.2f} LUFS | "
                f"TP={row['truePeakDbTp']:6.2f} dBTP | L/R={row['lrDiffDb']:+.3f} dB | "
                f"seam={row['seam']['rms_jump_db']:.2f} dB (chMax={row['seam']['max_ch_rms_jump_db']:.2f}, cos={row['seam']['spectral_cos']:.3f})",
                flush=True,
            )

        spot_futs = [(bid, pool.submit(_build_one_spot, bid)) for bid in spot_ids]
        for bid, fut in spot_futs:
            row = fut.result()
            spot_results.append(row)
            summary = ", ".join(
                f"{v['seconds']:.2f}s/I={v['measuredLufsI']:.1f}/TP={v['truePeakDbTp']:.1f}/LR={v['lrDiffDb']:+.2f}"
                for v in row["variants"]
            )
            print(f"[SPOT] {bid:<22s} | {summary}", flush=True)

    # Generate S08WeatherAudioBankData.inl cleanly
    write_weather_inl(inl_path)

    # Build full UE import manifest in exact S08WeatherAudioBankData.inl order
    manifest_items: list[dict] = []
    for bid in bed_ids_all:
        fpath = beds_dir / f"{bid}.wav"
        manifest_items.append({
            "src": str(fpath).replace("\\", "/"),
            "dest": UE_DEST,
            "name": "SW_" + bid.replace("-", "_"),
            "loop": True,
        })
    for bid in spot_ids_all:
        for idx in range(1, SPOT_VARIANTS + 1):
            fpath = spots_dir / f"{bid}_{idx:02d}.wav"
            manifest_items.append({
                "src": str(fpath).replace("\\", "/"),
                "dest": UE_DEST,
                "name": "SW_" + f"{bid}_{idx:02d}".replace("-", "_"),
                "loop": False,
            })

    contract_check = verify_manifest_against_inl(manifest_items, inl_path)
    if not contract_check["ok"]:
        raise RuntimeError(f"Manifest does not match S08WeatherAudioBankData.inl: {contract_check}")

    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest_items, indent=2) + "\n", encoding="utf-8", newline="\n")

    build_report = {
        "elapsedS": round(time.time() - t0, 2),
        "beds": bed_results,
        "spots": spot_results,
        "manifest": str(manifest_path).replace("\\", "/"),
        "manifestCount": len(manifest_items),
        "inlPath": str(inl_path.relative_to(REPO_ROOT)).replace("\\", "/"),
        "contractCheck": contract_check,
    }
    build_meta_path = out_dir / "weather-build.json"
    if only and build_meta_path.exists():
        prev = json.loads(build_meta_path.read_text(encoding="utf-8"))
        prev_beds = {r["id"]: r for r in prev.get("beds", [])}
        prev_spots = {r["id"]: r for r in prev.get("spots", [])}
        for r in bed_results:
            prev_beds[r["id"]] = r
        for r in spot_results:
            prev_spots[r["id"]] = r
        build_report["beds"] = [prev_beds[k] for k in bed_ids_all if k in prev_beds]
        build_report["spots"] = [prev_spots[k] for k in spot_ids_all if k in prev_spots]
    build_meta_path.write_text(json.dumps(build_report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(
        f"[BUILD] Done in {build_report['elapsedS']}s | manifest={len(manifest_items)} items "
        f"| banks={contract_check['bankCount']} | contract_ok={contract_check['ok']}",
        flush=True,
    )
    return build_report


def import_and_verify_ue(manifest_path: Path, inl_path: Path = INL_PATH) -> dict:
    ue_cmd = find_ue_cmd()
    items = json.loads(manifest_path.read_text(encoding="utf-8"))
    contract_check = verify_manifest_against_inl(items, inl_path)
    if not contract_check["ok"]:
        raise RuntimeError(f"Manifest failed contract check before UE import: {contract_check}")

    expected_total = len(BED_SPECS) + len(SPOT_SPECS) * SPOT_VARIANTS
    expected_loops = len(BED_SPECS)

    manifest_arg = str(manifest_path).replace("\\", "/")
    import_script = str(UE_IMPORT_SCRIPT).replace("\\", "/")
    verify_script = str(UE_VERIFY_SCRIPT).replace("\\", "/")

    acquire_ue_lock()
    try:
        print(f"[UE] Lock acquired. Running ue_import_audio.py on {len(items)} weather assets...", flush=True)
        cmd_imp = [
            str(ue_cmd), str(UPROJECT_PATH),
            "-run=pythonscript",
            f"-script={import_script} {manifest_arg}",
            "-unattended", "-nosplash", "-nullrhi",
        ]
        res_imp = subprocess.run(cmd_imp, capture_output=True, text=True, encoding="utf-8", errors="replace")
        imp_lines = [ln for ln in (res_imp.stdout + "\n" + res_imp.stderr).splitlines() if "AUDIO-IMPORT" in ln]
        for ln in imp_lines[-12:]:
            print(ln, flush=True)
        if res_imp.returncode != 0:
            tail = "\n".join((res_imp.stdout + "\n" + res_imp.stderr).splitlines()[-40:])
            raise RuntimeError(f"UE audio import failed (rc={res_imp.returncode}):\n{tail}")

        print("[UE] Running ue_verify_audio.py...", flush=True)
        cmd_ver = [
            str(ue_cmd), str(UPROJECT_PATH),
            "-run=pythonscript",
            f"-script={verify_script} {manifest_arg}",
            "-unattended", "-nosplash", "-nullrhi",
        ]
        res_ver = subprocess.run(cmd_ver, capture_output=True, text=True, encoding="utf-8", errors="replace")
        ver_lines = [ln for ln in (res_ver.stdout + "\n" + res_ver.stderr).splitlines() if "AUDIO-VERIFY" in ln]
        for ln in ver_lines[-10:]:
            print(ln, flush=True)
        if res_ver.returncode != 0:
            tail = "\n".join((res_ver.stdout + "\n" + res_ver.stderr).splitlines()[-40:])
            raise RuntimeError(f"UE audio verify failed (rc={res_ver.returncode}):\n{tail}")
    finally:
        release_ue_lock()
        print("[UE] Lock released.", flush=True)

    verify_json_path = Path(str(manifest_path).replace(".json", "-verify.json"))
    verify_data = json.loads(verify_json_path.read_text(encoding="utf-8")) if verify_json_path.exists() else {}
    if (
        verify_data.get("problems", 1) != 0
        or verify_data.get("total") != expected_total
        or verify_data.get("loops") != expected_loops
    ):
        raise RuntimeError(f"UE audio verification mismatch: {verify_data}")

    missing_disk = []
    for it in items:
        rel = it["dest"].removeprefix("/Game/") + "/" + it["name"] + ".uasset"
        if not (CONTENT_ROOT / rel).exists():
            missing_disk.append(rel)
    if missing_disk:
        raise RuntimeError(f"Missing .uasset files on disk: {missing_disk}")

    print(
        f"[UE] Verified {expected_total}/{expected_total} .uasset files on disk | "
        f"loops={verify_data['loops']}/{expected_loops} | problems={verify_data['problems']}",
        flush=True,
    )
    return {"importLogLines": len(imp_lines), "verify": verify_data, "missingDisk": missing_disk}


def write_audit_report(out_dir: Path, manifest_path: Path, audit_path: Path,
                       inl_path: Path = INL_PATH) -> dict:
    build_meta = json.loads((out_dir / "weather-build.json").read_text(encoding="utf-8"))
    manifest_items = json.loads(manifest_path.read_text(encoding="utf-8"))
    verify_json_path = Path(str(manifest_path).replace(".json", "-verify.json"))
    verify_data = json.loads(verify_json_path.read_text(encoding="utf-8")) if verify_json_path.exists() else {}
    ue_durations = verify_data.get("durations", {})
    ue_verify_ok = (
        verify_data.get("problems", 1) == 0
        and verify_data.get("total") == len(BED_SPECS) + len(SPOT_SPECS) * SPOT_VARIANTS
        and verify_data.get("loops") == len(BED_SPECS)
    )

    contract_check = verify_manifest_against_inl(manifest_items, inl_path)

    errors: list[str] = []
    beds_out = []
    beds_all_ok = True
    bed_max_lufs_err = 0.0
    bed_max_tp = -120.0
    bed_max_seam_db = 0.0
    bed_max_lr_db = 0.0

    for bed in build_meta["beds"]:
        pkg = f"{bed['dest']}/{bed['name']}"
        uasset = CONTENT_ROOT / (pkg.removeprefix("/Game/") + ".uasset")
        exists = uasset.exists()
        ue_dur = round(float(ue_durations.get(pkg, 0.0)), 3)
        lufs_err = abs(float(bed["measuredLufsI"]) - BED_TARGET_LUFS)
        tp = float(bed["truePeakDbTp"])
        seam = bed["seam"]
        seam_db = float(seam["rms_jump_db"])
        lr_abs = abs(float(bed["lrDiffDb"]))

        bed_max_lufs_err = max(bed_max_lufs_err, lufs_err)
        bed_max_tp = max(bed_max_tp, tp)
        bed_max_seam_db = max(bed_max_seam_db, seam_db)
        bed_max_lr_db = max(bed_max_lr_db, lr_abs)

        dur_ok = abs(float(bed["seconds"]) - BED_SECONDS) <= 0.05
        loud_ok = lufs_err <= BED_LUFS_TOL and tp <= BED_MAX_TP
        seam_ok = (
            seam_db <= BED_MAX_SEAM_DB
            and float(seam.get("max_ch_rms_jump_db", seam_db)) <= BED_MAX_SEAM_DB
            and float(seam["sample_jump"]) <= 0.01
            and float(seam["spectral_cos"]) >= 0.74
        )
        lr_ok = lr_abs <= BED_MAX_LR_DB
        ue_ok = exists and ue_dur >= 17.9 and ue_verify_ok
        item_ok = dur_ok and loud_ok and seam_ok and lr_ok and ue_ok
        if not item_ok:
            beds_all_ok = False
            errors.append(
                f"BED {bed['id']}: dur_ok={dur_ok} loud_ok={loud_ok} seam_ok={seam_ok} lr_ok={lr_ok} ue_ok={ue_ok}"
            )
        beds_out.append({
            **bed,
            "uassetExists": exists,
            "uassetBytes": uasset.stat().st_size if exists else 0,
            "ueDurationS": ue_dur,
            "ueLooping": True if (pkg in ue_durations and ue_verify_ok) else False,
            "durationOk": dur_ok,
            "loudnessOk": loud_ok,
            "seamOk": seam_ok,
            "lrOk": lr_ok,
            "ueLoadedOk": ue_ok,
            "ok": item_ok,
        })

    spots_out = []
    spots_all_ok = True
    spot_max_lufs_err = 0.0
    spot_max_tp = -120.0
    spot_max_lr_db = 0.0

    for bank in build_meta["spots"]:
        v_list = []
        bank_target_lufs = float(bank.get("targetLufsI", SPOT_TARGET_LUFS_BY_BANK.get(bank["id"], SPOT_TARGET_LUFS)))
        for v in bank["variants"]:
            pkg = f"{v['dest']}/{v['name']}"
            uasset = CONTENT_ROOT / (pkg.removeprefix("/Game/") + ".uasset")
            exists = uasset.exists()
            ue_dur = round(float(ue_durations.get(pkg, 0.0)), 3)
            v_target_lufs = float(v.get("targetLufsI", bank_target_lufs))
            lufs_err = abs(float(v["measuredLufsI"]) - v_target_lufs)
            tp = float(v["truePeakDbTp"])
            lr_abs = abs(float(v["lrDiffDb"]))

            spot_max_lufs_err = max(spot_max_lufs_err, lufs_err)
            spot_max_tp = max(spot_max_tp, tp)
            spot_max_lr_db = max(spot_max_lr_db, lr_abs)

            dur_ok = SPOT_MIN_DUR_S <= float(v["seconds"]) <= SPOT_MAX_DUR_S
            loud_ok = lufs_err <= SPOT_LUFS_TOL and tp <= SPOT_MAX_TP
            lr_ok = lr_abs <= SPOT_MAX_LR_DB
            ue_ok = exists and (SPOT_MIN_DUR_S <= ue_dur <= SPOT_MAX_DUR_S) and ue_verify_ok
            item_ok = dur_ok and loud_ok and lr_ok and ue_ok
            if not item_ok:
                spots_all_ok = False
                errors.append(
                    f"SPOT {v['name']}: dur_ok={dur_ok} loud_ok={loud_ok} lr_ok={lr_ok} ue_ok={ue_ok}"
                )
            v_list.append({
                **v,
                "uassetExists": exists,
                "uassetBytes": uasset.stat().st_size if exists else 0,
                "ueDurationS": ue_dur,
                "ueLooping": False if (pkg in ue_durations and ue_verify_ok) else None,
                "durationOk": dur_ok,
                "loudnessOk": loud_ok,
                "lrOk": lr_ok,
                "ueLoadedOk": ue_ok,
                "ok": item_ok,
            })
        spots_out.append({**bank, "variants": v_list})

    expected_total = len(BED_SPECS) + len(SPOT_SPECS) * SPOT_VARIANTS
    uasset_present = sum(1 for b in beds_out if b["uassetExists"]) + sum(
        1 for s in spots_out for v in s["variants"] if v["uassetExists"]
    )

    overall_pass = bool(
        contract_check["ok"]
        and uasset_present == expected_total
        and ue_verify_ok
        and beds_all_ok
        and spots_all_ok
        and len(errors) == 0
    )

    report = {
        "schema": "unmatched.weather-audio-audit/1",
        "status": "PASS" if overall_pass else "FAIL",
        "sourceNote": "No external Sonniss/CC0 weather packs found in C:/tmp/audio-src; synthesized 100% via deterministic physical-modeling DSP (zero license debt).",
        "summary": {
            "totalBanks": len(beds_out) + len(spots_out),
            "bedBanks": len(beds_out),
            "spotBanks": len(spots_out),
            "spotVariants": sum(len(s["variants"]) for s in spots_out),
            "totalSoundWaves": uasset_present,
            "expectedSoundWaves": expected_total,
            "ueVerifyTotal": verify_data.get("total", 0),
            "ueVerifyLoops": verify_data.get("loops", 0),
            "ueVerifyProblems": verify_data.get("problems", -1),
            "contractOk": contract_check["ok"],
            "bedsAllOk": beds_all_ok,
            "bedMaxLufsErrLu": round(bed_max_lufs_err, 2),
            "bedMaxTruePeakDbTp": round(bed_max_tp, 2),
            "bedMaxSeamDeltaDb": round(bed_max_seam_db, 2),
            "bedMaxLrDiffDb": round(bed_max_lr_db, 3),
            "spotsAllOk": spots_all_ok,
            "spotMaxLufsErrLu": round(spot_max_lufs_err, 2),
            "spotMaxTruePeakDbTp": round(spot_max_tp, 2),
            "spotMaxLrDiffDb": round(spot_max_lr_db, 3),
            "errorCount": len(errors),
        },
        "thresholds": {
            "bedTargetLufsI": BED_TARGET_LUFS,
            "bedLufsTolLu": BED_LUFS_TOL,
            "bedMaxTruePeakDbTp": BED_MAX_TP,
            "bedMaxSeamDeltaDb": BED_MAX_SEAM_DB,
            "bedMaxLrDiffDb": BED_MAX_LR_DB,
            "spotTargetLufsI": SPOT_TARGET_LUFS,
            "spotTargetLufsByBank": SPOT_TARGET_LUFS_BY_BANK,
            "spotLufsTolLu": SPOT_LUFS_TOL,
            "spotMaxTruePeakDbTp": SPOT_MAX_TP,
            "spotMaxLrDiffDb": SPOT_MAX_LR_DB,
            "spotDurationRangeS": [SPOT_MIN_DUR_S, SPOT_MAX_DUR_S],
        },
        "inlPath": str(inl_path.relative_to(REPO_ROOT)).replace("\\", "/"),
        "contractCheck": contract_check,
        "errors": errors,
        "beds": beds_out,
        "spots": spots_out,
    }
    audit_path.parent.mkdir(parents=True, exist_ok=True)
    audit_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(
        f"[AUDIT] status={report['status']} | SoundWaves={uasset_present}/{expected_total} "
        f"| banks={report['summary']['totalBanks']} | ueProblems={verify_data.get('problems', -1)} "
        f"| bedMaxErr={bed_max_lufs_err:.2f} LU seam<={bed_max_seam_db:.2f} dB lr<={bed_max_lr_db:.3f} dB TP<={bed_max_tp:.2f} "
        f"| spotMaxErr={spot_max_lufs_err:.2f} LU TP<={spot_max_tp:.2f} | errors={len(errors)}",
        flush=True,
    )
    return report


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default=str(DEFAULT_OUT_DIR))
    ap.add_argument("--manifest", default=str(DEFAULT_MANIFEST))
    ap.add_argument("--inl-out", default=str(INL_PATH))
    ap.add_argument("--audit-out", default=str(AUDIT_PATH))
    ap.add_argument("--only", nargs="*", help="Build only specific bank IDs")
    ap.add_argument("--build", action="store_true", help="Synthesize WAVs, write S08WeatherAudioBankData.inl and UE manifest")
    ap.add_argument("--import-ue", action="store_true", help="Import & verify all 28 SoundWaves in UE 5.9 under lock")
    ap.add_argument("--audit", action="store_true", help="Write docs/art-pipeline/weather-audio-audit.json report")
    ap.add_argument("--all", action="store_true", help="Run full pipeline: build -> import-ue -> audit")
    args = ap.parse_args(argv)

    if not any((args.build, args.import_ue, args.audit, args.all)):
        args.build = True

    out_dir = Path(args.out)
    manifest_path = Path(args.manifest)
    inl_path = Path(args.inl_out)
    audit_path = Path(args.audit_out)

    if args.all or args.build:
        build_audio(out_dir, manifest_path, inl_path=inl_path, only=args.only)
    if args.all or args.import_ue:
        import_and_verify_ue(manifest_path, inl_path=inl_path)
    if args.all or args.audit:
        rep = write_audit_report(out_dir, manifest_path, audit_path, inl_path=inl_path)
        if rep["status"] != "PASS":
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
