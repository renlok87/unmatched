"""29-Map Diorama Interactive SFX & Ambience Production Pipeline.

Synthesizes 31 interactive diorama SFX banks x 2 anti-repeat variations (62 mono
48 kHz / 16-bit WAVs) and 10 seamless stereo looping ambience beds (18.0 s, 48 kHz /
16-bit stereo WAVs) using deterministic physical-modeling DSP (numpy, scipy.signal,
ffmpeg EBU R128 loudness normalization), imports all 72 SoundWaves into UE 5.9 under
a concurrency lockfile, exports compact web gallery MP3 previews, and generates the
full loudness & contract verification audit report.

Usage:
    python tools/audio/diorama_audio_build.py --build [--only DIO-UFO-HUM ...]
    python tools/audio/diorama_audio_build.py --import-ue
    python tools/audio/diorama_audio_build.py --previews
    python tools/audio/diorama_audio_build.py --audit
    python tools/audio/diorama_audio_build.py --all
"""
from __future__ import annotations

import argparse
import ctypes
import hashlib
import json
import os
import re
import struct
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
from loop import lufs as loop_lufs, seam_metrics, write_wav  # noqa: E402

SR = 48000
REPO_ROOT = Path(__file__).resolve().parents[2]
SPECS_PATH = REPO_ROOT / "docs/art-pipeline/map-vfx-interactivity-29/map-vfx-specs.json"
INL_PATH = REPO_ROOT / "unreal/Unmatched/Source/Unmatched/S08/S08DioramaAudioBankData.inl"
AUDIT_PATH = REPO_ROOT / "docs/art-pipeline/map-vfx-interactivity-29/diorama-audio-audit.json"
PREVIEW_DIR = REPO_ROOT / "docs/art-pipeline/evidence/all-29-maps-review-2026-12-05/audio-previews"
CONTENT_ROOT = REPO_ROOT / "unreal/Unmatched/Content"
UPROJECT_PATH = REPO_ROOT / "unreal/Unmatched/Unmatched.uproject"
UE_IMPORT_SCRIPT = REPO_ROOT / "tools/audio/ue_import_audio.py"
UE_VERIFY_SCRIPT = REPO_ROOT / "tools/audio/ue_verify_audio.py"

DEFAULT_OUT_DIR = Path("C:/tmp/audio-src/diorama-final")
DEFAULT_MANIFEST = Path("C:/tmp/audio-src/diorama-ue-import.json")
UE_CMD_LOCK = Path("C:/tmp/unmatched-ue-cmd.lock")

SFX_MIN_DUR_S = 0.35
SFX_MAX_DUR_S = 2.20
AMB_TARGET_LUFS = -38.0


# ------------------------------------------------------------------ deterministic DSP core
def rng_for(key: str) -> np.random.Generator:
    return np.random.default_rng(zlib.crc32(key.encode("utf-8")) & 0xFFFFFFFF)


def time_axis(seconds: float) -> np.ndarray:
    return np.arange(int(round(seconds * SR)), dtype=np.float64) / SR


def note_hz(name: str) -> float:
    semis = {"C": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3, "E": 4, "F": 5,
             "F#": 6, "Gb": 6, "G": 7, "G#": 8, "Ab": 8, "A": 9, "A#": 10, "Bb": 10, "B": 11}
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
    """Click-free block-wise time-varying Butterworth/biquad sweep with continuous filter state."""
    n = len(x)
    out = np.zeros(n, dtype=np.float64)
    nyq = 0.45 * SR
    zi = None
    bw_ratio = max(1.18, 1.0 + 1.0 / max(0.5, q))
    for i in range(0, n, blk):
        j = min(n, i + blk)
        fc = float(np.clip(np.mean(f_curve[i:j]), 30.0, nyq))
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


def slow_lfo(n: int, period_s: float, seed: str, depth: float = 1.0, loop_s: float | None = None) -> np.ndarray:
    """Smooth random modulation in [1-depth, 1]. If loop_s is set, strictly periodic over loop_s!"""
    if loop_s is not None and loop_s > 0.0:
        r = rng_for(seed)
        tt = np.arange(n, dtype=np.float64) / SR
        max_k = max(2, min(8, int(round(loop_s / max(1.0, period_s))) + 1))
        y = np.zeros(n, dtype=np.float64)
        for k in range(1, max_k + 1):
            amp = r.uniform(0.35, 1.0) / (k ** 0.75)
            ph = r.uniform(0.0, 2.0 * np.pi)
            y += amp * np.sin(2.0 * np.pi * k * tt / loop_s + ph)
        y = (y - np.min(y)) / (np.max(y) - np.min(y) + 1e-12)
        return 1.0 - depth + depth * y
    pts = max(5, int(n / SR / period_s) + 3)
    r = rng_for(seed).uniform(0.0, 1.0, pts)
    x = np.linspace(0.0, pts - 3.0, n)
    idx = np.floor(x).astype(int)
    frac = x - idx
    y = r[idx] * (1.0 - frac) ** 2 * 0.5 + r[idx + 1] * (0.5 + frac - frac * frac) + r[idx + 2] * frac * frac * 0.5
    return 1.0 - depth + depth * y


def soft_sat(x: np.ndarray, drive: float = 2.0) -> np.ndarray:
    d = max(0.05, float(drive))
    return np.tanh(x * d) / np.tanh(d)


def mix_layers(*layers: tuple[np.ndarray, float, float]) -> np.ndarray:
    """Mix mono layers: (signal, gain_db, offset_s)."""
    total = max(int(round(off * SR)) + len(sig) for sig, _, off in layers)
    out = np.zeros(total, dtype=np.float64)
    for sig, gain_db, off in layers:
        idx = int(round(off * SR))
        out[idx:idx + len(sig)] += sig * (10.0 ** (gain_db / 20.0))
    return out


def env_ad(tt: np.ndarray, attack_s: float, decay_s: float) -> np.ndarray:
    att = np.minimum(1.0, tt / max(1e-4, attack_s))
    dec = np.exp(-np.maximum(0.0, tt - attack_s) / max(1e-4, decay_s))
    return att * dec


def fade_mono(x: np.ndarray, fin_s: float = 0.003, fout_s: float = 0.03) -> np.ndarray:
    y = x.copy()
    a = min(len(y), int(round(fin_s * SR)))
    b = min(len(y), int(round(fout_s * SR)))
    if a > 1:
        y[:a] *= np.sin(np.linspace(0.0, np.pi * 0.5, a)) ** 2
    if b > 1:
        y[-b:] *= np.cos(np.linspace(0.0, np.pi * 0.5, b)) ** 2
    return y


def trim_mono(x: np.ndarray, top_db: float = 54.0, pre_ms: float = 3.0, post_ms: float = 25.0) -> np.ndarray:
    if len(x) == 0:
        return x
    peak = float(np.max(np.abs(x)))
    if peak < 1e-12:
        return x
    thr = peak * (10.0 ** (-top_db / 20.0))
    idx = np.where(np.abs(x) > thr)[0]
    if len(idx) == 0:
        return x
    s0 = max(0, int(idx[0]) - int(pre_ms * 0.001 * SR))
    s1 = min(len(x), int(idx[-1]) + 1 + int(post_ms * 0.001 * SR))
    return x[s0:s1]


def algo_reverb(x: np.ndarray, seconds: float = 0.75, wet: float = 0.25, damp_hz: float = 4200.0,
                seed: str = "rv") -> np.ndarray:
    """Natural acoustic room/outdoor reverb with discrete early reflections and warm damped tail."""
    r = rng_for(seed)
    n_ir = int(round(seconds * SR))
    tt = np.arange(n_ir, dtype=np.float64) / SR
    ir = r.standard_normal(n_ir) * np.exp(-tt * (6.2 / max(0.12, seconds)))
    # Darken the tail organically
    ir_lo = filt(ir, "lowpass", min(damp_hz, 5500.0), 2)
    ir_hi = filt(ir, "bandpass", [1200.0, min(damp_hz * 1.6, 8500.0)], 2) * np.exp(-tt * (11.0 / max(0.12, seconds)))
    ir = ir_lo + 0.35 * ir_hi
    # Discrete early reflections (14..68 ms)
    for tap_ms, amp in ((14.0, 0.55), (23.0, -0.45), (37.0, 0.38), (51.0, -0.28), (67.0, 0.20)):
        idx = int(tap_ms * 0.001 * SR)
        if idx < n_ir:
            ir[idx] += amp * float(np.std(ir[:min(n_ir, 4096)]) * 4.0 + 1e-6)
    ir = filt(ir, "highpass", 65.0, 2)
    ir /= np.sqrt(np.sum(ir ** 2)) + 1e-12
    tail_len = min(int(round(seconds * 0.65 * SR)), n_ir)
    conv = signal.fftconvolve(x, ir)[:len(x) + tail_len]
    dry = np.pad(x, (0, len(conv) - len(x)))
    return dry * (1.0 - wet) + conv * (wet * 1.9)


def modal_strike(f0: float, partials: list[tuple[float, float, float]], dur: float,
                 strike_hz: tuple[float, float] = (800.0, 4200.0), strike_gain: float = 0.25,
                 pitch_drop_pct: float = 0.0, beat_hz: float = 0.0, seed: str = "ms") -> np.ndarray:
    """Modal synthesis with realistic impact transient and optional cast-metal beating / tension bend."""
    tt = time_axis(dur)
    y = np.zeros_like(tt)
    r = rng_for(seed)
    for idx, (ratio, amp, tau_s) in enumerate(partials):
        f_base = f0 * ratio
        if f_base >= 0.44 * SR:
            continue
        if pitch_drop_pct:
            f_t = f_base * (1.0 + pitch_drop_pct * np.exp(-tt * 14.0))
            ph = 2.0 * np.pi * np.cumsum(f_t) / SR
        else:
            ph = 2.0 * np.pi * f_base * tt
        ph0 = r.uniform(0.0, 2.0 * np.pi)
        env = np.exp(-tt / max(0.012, tau_s))
        if beat_hz > 0.0 and idx >= 1:
            df = beat_hz * (0.6 + 0.5 * (idx % 3))
            sig = 0.55 * np.sin(ph + ph0) + 0.45 * np.sin(ph + 2.0 * np.pi * df * tt + ph0 + 0.9)
        else:
            sig = np.sin(ph + ph0)
        y += amp * sig * env
    att = max(2, int(0.0025 * SR))
    y[:att] *= np.linspace(0.0, 1.0, att)
    # Mallet/clapper transient
    n_st = min(len(tt), int(0.035 * SR))
    st_t = tt[:n_st]
    imp = filt(r.standard_normal(n_st), "bandpass", list(strike_hz), 2) * np.exp(-st_t * 165.0)
    imp /= np.max(np.abs(imp)) + 1e-12
    y[:n_st] += imp * strike_gain * (np.max(np.abs(y)) + 1e-9)
    return y


def ks_string(f0: float, dur: float, damp: float = 0.9965, brightness: float = 0.55,
              pluck_pos: float = 0.22, seed: str = "ks") -> np.ndarray:
    """Karplus-Strong plucked acoustic string with fractional delay & pluck-position comb."""
    n = int(round(dur * SR))
    period_f = SR / max(40.0, f0)
    p = max(2, int(np.floor(period_f)))
    frac = period_f - p
    r = rng_for(seed)
    exc = r.uniform(-1.0, 1.0, p)
    exc -= np.mean(exc)
    # Smooth pick excitation
    exc = filt(np.tile(exc, 3), "lowpass", min(11000.0, 1400.0 + brightness * 7500.0), 2)[p:2 * p]
    # Pluck-position comb filter
    comb_shift = max(1, int(round(p * pluck_pos)))
    exc = exc - 0.65 * np.roll(exc, comb_shift)
    buf = exc.astype(np.float64).copy()
    out = np.zeros(n, dtype=np.float64)
    a_lp = 0.5 * (1.0 - brightness * 0.35)
    b_lp = 1.0 - a_lp
    prev_out = 0.0
    for i in range(n):
        idx = i % p
        nxt = (idx + 1) % p
        # Linear fractional delay interpolation
        val = (1.0 - frac) * buf[idx] + frac * buf[nxt]
        out[i] = val
        buf[idx] = damp * (b_lp * val + a_lp * prev_out)
        prev_out = val
    return out


def water_bubble(f0: float, f1: float, dur: float, seed: str = "bub") -> np.ndarray:
    """Minnaert rising-pitch bubble chirp."""
    tt = time_axis(dur)
    u = tt / max(1e-4, dur)
    freq = f0 * ((f1 / max(20.0, f0)) ** (u ** 1.15))
    ph = 2.0 * np.pi * np.cumsum(freq) / SR + rng_for(seed).uniform(0.0, 2.0 * np.pi)
    env = np.minimum(1.0, u / 0.12) * np.exp(-u * 4.2) * np.sin(np.pi * np.clip(u, 0.0, 1.0)) ** 0.35
    return (np.sin(ph) + 0.14 * np.sin(2.0 * ph)) * env


def bandlimited_saw(f_curve: np.ndarray, max_harmonics: int = 18, phase0: float = 0.0) -> np.ndarray:
    ph = 2.0 * np.pi * np.cumsum(f_curve) / SR + phase0
    f_peak = float(np.max(f_curve))
    n_h = max(1, min(max_harmonics, int(0.42 * SR / max(20.0, f_peak))))
    out = np.zeros_like(f_curve)
    for h in range(1, n_h + 1):
        out += ((-1.0) ** (h + 1)) * np.sin(h * ph) / h
    return out * (2.0 / np.pi)


def wrap_loop_stereo(x: np.ndarray, loop_n: int, fade_n: int) -> np.ndarray:
    """Fold overhang [loop_n : loop_n + fade_n] into start [0 : fade_n] with equal-power crossfade."""
    # Equal-power cosine/sine curve preserves constant RMS energy for decorrelated noise/ambience
    theta = np.linspace(0.0, np.pi * 0.5, fade_n, dtype=np.float64)
    w_in = np.sin(theta)
    w_out = np.cos(theta)
    y = x[:, :loop_n].copy()
    y[:, :fade_n] = x[:, loop_n:loop_n + fade_n] * w_out + y[:, :fade_n] * w_in
    return y


# ------------------------------------------------------------------ loudness & IO
def write_wav16_mono(path: Path, x: np.ndarray) -> None:
    pcm = np.round(np.clip(x, -1.0, 1.0) * 32767.0).astype("<i2").tobytes()
    head = (b"RIFF" + struct.pack("<I", 36 + len(pcm)) + b"WAVEfmt "
            + struct.pack("<IHHIIHH", 16, 1, 1, SR, SR * 2, 2, 16)
            + b"data" + struct.pack("<I", len(pcm)))
    path.write_bytes(head + pcm)


def measure_sfx_ebur128(x: np.ndarray) -> dict[str, float]:
    """Measure EBU R128 momentary max (400 ms window, padded 0.5 s), integrated I, and true peak."""
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "m.wav"
        write_wav16_mono(p, np.concatenate([x, np.zeros(int(0.5 * SR), dtype=np.float64)]))
        err = subprocess.run(
            [ffmpeg(), "-hide_banner", "-nostats", "-v", "verbose", "-i", str(p),
             "-af", "ebur128=framelog=verbose:peak=true", "-f", "null", "-"],
            capture_output=True, text=True, encoding="utf-8", errors="replace", check=False
        ).stderr
    m_vals = [float(v) for v in re.findall(r"M:\s*(-?[\d.]+)", err)]
    m_max = max(m_vals) if m_vals else -120.0
    summ = err[err.rfind("Summary:"):] if "Summary:" in err else err

    def grab(key: str) -> float:
        m = re.search(key + r":\s+(-?[\d.]+|-inf)", summ)
        if not m:
            return -120.0
        return -120.0 if m.group(1) == "-inf" else float(m.group(1))

    return {"m_max": m_max, "I": grab("I"), "TP": grab("Peak")}


def fast_limit(x: np.ndarray, ceiling: float = 0.88, max_gr_db: float = 6.5) -> np.ndarray:
    """Fast vectorized look-ahead peak limiter (2 ms lookahead, 55 ms smooth release)."""
    look = int(0.002 * SR)
    need = np.maximum(1.0, np.abs(x) / ceiling)
    need = np.minimum(need, 10.0 ** (max_gr_db / 20.0))
    held = ndimage.maximum_filter1d(need, size=2 * look + 1, mode="nearest")
    # Smooth exponential release envelope using scipy lfilter approximation + max clamp
    rel = np.exp(-1.0 / (0.055 * SR))
    # One-pole decay envelope tracking peaks cleanly
    g = np.empty_like(held)
    cur = 1.0
    for i in range(len(held)):
        h = held[i]
        if h > cur:
            cur = h
        else:
            cur = h + (cur - h) * rel
        g[i] = cur
    y = x / g
    peak = float(np.max(np.abs(y)))
    if peak > ceiling:
        y = y * (ceiling / peak)
    return y


def finalize_sfx_variant(raw: np.ndarray, target_lufs: float, hp_hz: float = 26.0) -> tuple[np.ndarray, dict[str, float]]:
    """Trim, duration-clamp to [0.35s, 2.18s], fade, and normalize to exact momentary-max target."""
    v = np.asarray(raw, dtype=np.float64)
    v = filt(v, "highpass", hp_hz, 2)
    v = trim_mono(v, top_db=52.0, pre_ms=3.0, post_ms=28.0)
    max_n = int(round(2.16 * SR))
    min_n = int(round(0.38 * SR))
    if len(v) > max_n:
        v = fade_mono(v[:max_n], 0.002, 0.14)
    elif len(v) < min_n:
        v = np.pad(v, (0, min_n - len(v)))
    v = fade_mono(v, 0.003, 0.035)
    peak = float(np.max(np.abs(v)))
    if peak < 1e-12:
        raise ValueError("Synthesized SFX is silent")
    v = v / peak * 0.50

    # Iterative EBU R128 momentary-max normalization (up to 2 passes for +/-0.35 LU precision)
    metrics = measure_sfx_ebur128(v)
    for _ in range(2):
        delta_db = target_lufs - metrics["m_max"]
        if abs(delta_db) <= 0.25:
            break
        v = fast_limit(v * (10.0 ** (delta_db / 20.0)), ceiling=0.87, max_gr_db=7.0)
        metrics = measure_sfx_ebur128(v)
    return v, metrics


# ------------------------------------------------------------------ 31 Interactive Diorama SFX Recipes
SFX_RECIPES: dict[str, Callable[[], list[np.ndarray]]] = {}


def sfx_recipe(bank_id: str):
    def deco(fn: Callable[[], list[np.ndarray]]):
        SFX_RECIPES[bank_id] = fn
        return fn
    return deco


@sfx_recipe("DIO-TORCH-FLARE")
def _dio_torch_flare() -> list[np.ndarray]:
    """Bandpass pink noise whoosh + resonant flame body + sharp highpass ember crackles."""
    out = []
    for v in range(2):
        r = rng_for(f"DIO-TORCH-FLARE:{v}")
        dur = 1.25 + 0.16 * v
        tt = time_axis(dur)
        u = tt / dur
        # 1) Sweeping pink-noise flame whoosh
        f_sweep = (190.0 + 30.0 * v) + (780.0 - 90.0 * v) * np.sin(np.pi * np.clip(u / 0.62, 0.0, 1.0)) ** 1.4
        whoosh_env = np.minimum(1.0, u / (0.10 + 0.04 * v)) * np.exp(-np.maximum(0.0, u - 0.14) * 3.4)
        whoosh = svf_sweep(pink(len(tt), f"tf_w{v}"), f_sweep, q=1.5, mode="bandpass") * whoosh_env
        # 2) Resonant flame body with rapid flame flicker LFO
        flick = 0.55 + 0.45 * np.sin(2.0 * np.pi * (11.5 + 3.0 * v) * tt + 0.8 * np.sin(2.0 * np.pi * 3.7 * tt))
        body = filt(brown(len(tt), f"tf_b{v}"), "bandpass", [85.0, 340.0], 2) * flick * np.exp(-u * 2.6)
        body = resonator(body, 145.0 + 20.0 * v, 3.0)
        # 3) Sharp resin ember crackles (highpass pops)
        crackle = np.zeros(len(tt))
        for j in range(18 + 5 * v):
            t0 = r.uniform(0.06, dur * 0.86)
            idx = int(t0 * SR)
            m = int(r.uniform(90, 420))
            if idx + m >= len(tt):
                continue
            cr = r.standard_normal(m) * np.exp(-np.arange(m) / (m * 0.18))
            cr = filt(cr, "highpass", r.uniform(2400.0, 6200.0), 2)
            crackle[idx:idx + m] += cr * (r.uniform(0.35, 1.15) ** 1.4)
        sig = mix_layers((whoosh, 0.0, 0.0), (body, -3.5, 0.0), (crackle, -2.5, 0.0))
        out.append(algo_reverb(sig, 0.45, 0.14, 3400.0, f"tf_rv{v}"))
    return out


@sfx_recipe("DIO-LANTERN-CLINK")
def _dio_lantern_clink() -> list[np.ndarray]:
    """Inharmonic brass/glass modal pings + soft warm flame flutter."""
    out = []
    for v in range(2):
        dur = 0.85 + 0.12 * v
        tt = time_axis(dur)
        # Glass pane modal ping
        glass_f = 1860.0 if v == 0 else 2120.0
        glass1 = modal_strike(glass_f, [(1.0, 1.0, 0.24), (2.29, 0.52, 0.16), (3.81, 0.28, 0.10), (5.08, 0.14, 0.06)],
                              0.55, strike_hz=(2400.0, 7200.0), strike_gain=0.35, beat_hz=3.5, seed=f"lc_g1{v}")
        # Brass bail / ring clink
        brass_f = 1140.0 if v == 0 else 1280.0
        brass1 = modal_strike(brass_f, [(1.0, 1.0, 0.36), (2.74, 0.55, 0.22), (4.86, 0.25, 0.12)],
                              0.65, strike_hz=(1400.0, 5200.0), strike_gain=0.30, beat_hz=2.2, seed=f"lc_b1{v}")
        # Secondary settle tap as lantern swings
        brass2 = modal_strike(brass_f * (1.03 if v == 0 else 0.96),
                              [(1.0, 0.9, 0.26), (2.72, 0.45, 0.16), (4.82, 0.18, 0.09)],
                              0.48, strike_hz=(1600.0, 5600.0), strike_gain=0.25, seed=f"lc_b2{v}")
        # Warm inner oil-flame flutter
        fl_env = np.sin(np.pi * np.clip(tt / dur, 0.0, 1.0)) ** 1.3
        flutter = filt(pink(len(tt), f"lc_fl{v}"), "bandpass", [140.0, 560.0], 2) * fl_env * (
            0.55 + 0.45 * np.sin(2.0 * np.pi * (14.0 + 3.0 * v) * tt)
        )
        t_off2 = 0.16 if v == 0 else 0.11
        sig = mix_layers((glass1, 0.0, 0.0), (brass1, -2.5, 0.018), (brass2, -7.0, t_off2), (flutter, -11.0, 0.02))
        out.append(algo_reverb(sig, 0.42, 0.16, 4800.0, f"lc_rv{v}"))
    return out


@sfx_recipe("DIO-CHIMNEY-PUFF")
def _dio_chimney_puff() -> list[np.ndarray]:
    """Low-passed air bellows thump + dusty soot swoosh."""
    out = []
    for v in range(2):
        dur = 1.05 + 0.15 * v
        tt = time_axis(dur)
        u = tt / dur
        # Hollow brick flue bellows thump
        f_thump = (92.0 - 8.0 * v) * np.exp(-tt * 7.5) + 46.0
        thump = np.sin(2.0 * np.pi * np.cumsum(f_thump) / SR) * np.minimum(1.0, tt / 0.018) * np.exp(-tt * 6.5)
        thump = resonator(thump + 0.25 * filt(brown(len(tt), f"cp_th{v}"), "lowpass", 180.0, 2) * np.exp(-tt * 8.0),
                          155.0 + 18.0 * v, 3.2)
        # Dusty soot draft swoosh (single swell in v0, double puff in v1)
        if v == 0:
            env = np.minimum(1.0, u / 0.14) * np.exp(-np.maximum(0.0, u - 0.14) * 3.8)
        else:
            env = (np.minimum(1.0, u / 0.10) * np.exp(-np.maximum(0.0, u - 0.10) * 5.2)
                   + 0.72 * np.exp(-((u - 0.36) / 0.14) ** 2))
        fc = 240.0 + 1050.0 * np.clip(env, 0.0, 1.2)
        soot = svf_sweep(pink(len(tt), f"cp_s{v}"), fc, q=1.4, mode="bandpass") * env
        grit = filt(white(len(tt), f"cp_g{v}"), "bandpass", [1800.0, 5200.0], 2) * (env ** 1.4) * 0.22
        sig = mix_layers((thump, 0.0, 0.0), (soot, 1.5, 0.02), (grit, -5.0, 0.03))
        out.append(algo_reverb(sig, 0.65, 0.24, 2400.0, f"cp_rv{v}"))
    return out


@sfx_recipe("DIO-WATER-SPLASH")
def _dio_water_splash() -> list[np.ndarray]:
    """Classic bubble upward pitch-chirp harmonics + filtered splash spray burst + soft ripple tail."""
    out = []
    for v in range(2):
        r = rng_for(f"DIO-WATER-SPLASH:{v}")
        # 1) Plunge cavity plop (upward chirp + muted water impact)
        plop = water_bubble(190.0 if v == 0 else 155.0, 580.0 if v == 0 else 470.0, 0.075, f"ws_p{v}")
        imp_t = time_axis(0.18)
        imp = filt(pink(len(imp_t), f"ws_i{v}"), "bandpass", [110.0, 420.0], 2) * np.exp(-imp_t * 22.0)
        # 2) Splash spray crown burst
        sp_dur = 0.55 + 0.10 * v
        sp_t = time_axis(sp_dur)
        sp_env = np.minimum(1.0, sp_t / 0.018) * np.exp(-sp_t * 7.2)
        fc_sp = 3600.0 * np.exp(-sp_t * 3.5) + 950.0
        spray = svf_sweep(white(len(sp_t), f"ws_sp{v}"), fc_sp, q=1.2, mode="bandpass") * sp_env
        # 3) Classic rising Minnaert secondary bubbles
        layers: list[tuple[np.ndarray, float, float]] = [(plop, 1.5, 0.0), (imp, -3.0, 0.0), (spray, -1.5, 0.012)]
        n_bub = 6 if v == 0 else 8
        for b in range(n_bub):
            t_b = 0.055 + b * r.uniform(0.045, 0.075) + r.uniform(0.0, 0.02)
            f_start = r.uniform(420.0, 1250.0)
            f_end = f_start * r.uniform(1.65, 2.35)
            b_dur = r.uniform(0.032, 0.078)
            layers.append((water_bubble(f_start, f_end, b_dur, f"ws_b{v}_{b}"), r.uniform(-7.0, -1.0), t_b))
        # 4) Soft lapping ripple tail
        rip_dur = 0.92 + 0.14 * v
        rip_t = time_axis(rip_dur)
        rip_env = np.sin(np.pi * rip_t / rip_dur) ** 1.5 * (0.65 + 0.35 * np.sin(2.0 * np.pi * 6.5 * rip_t))
        ripple = filt(pink(len(rip_t), f"ws_r{v}"), "bandpass", [320.0, 1850.0], 2) * rip_env
        layers.append((ripple, -8.5, 0.10))
        sig = mix_layers(*layers)
        out.append(algo_reverb(sig, 0.55, 0.22, 4200.0, f"ws_rv{v}"))
    return out


@sfx_recipe("DIO-BELL-TOLL")
def _dio_bell_toll() -> list[np.ndarray]:
    """Authentic bronze church bell modal partials [0.5, 1.0, 1.183, 1.506, 2.0, 2.514, 3.011] with warm decay."""
    out = []
    # Exact church bell modal ratios (hum, prime, minor 3rd tierce, quint, nominal, decime, duodecime)
    partials = [
        (0.500, 0.52, 1.75),
        (1.000, 1.00, 1.50),
        (1.183, 0.78, 1.25),
        (1.506, 0.58, 0.96),
        (2.000, 0.84, 0.90),
        (2.514, 0.44, 0.62),
        (3.011, 0.36, 0.48),
    ]
    for v, f0 in enumerate((220.0, 196.0)):  # A3 and G3 resonant church tower bells
        bell = modal_strike(
            f0, partials, dur=2.05,
            strike_hz=(700.0, 4200.0), strike_gain=0.34 - 0.04 * v,
            beat_hz=0.95 + 0.25 * v, seed=f"bt_{v}"
        )
        bell = filt(bell, "lowpass", 4600.0, 2)
        bell = algo_reverb(bell, 0.85, 0.26, 3000.0, f"bt_rv{v}")
        out.append(fade_mono(bell[:int(2.12 * SR)], 0.002, 0.24))
    return out


@sfx_recipe("DIO-ELECTRIC-ZAP")
def _dio_electric_zap() -> list[np.ndarray]:
    """60/120 Hz sawtooth hum + rapid stochastic high-voltage impulse arcs + crisp capacitor snap."""
    out = []
    for v in range(2):
        r = rng_for(f"DIO-ELECTRIC-ZAP:{v}")
        dur = 0.78 + 0.12 * v
        tt = time_axis(dur)
        u = tt / dur
        # 1) Crisp capacitor snap attack
        n_snap = int(0.025 * SR)
        snap = filt(r.standard_normal(n_snap), "bandpass", [1600.0, 9500.0], 2) * np.exp(-tt[:n_snap] * 260.0)
        snap[min(12, n_snap - 1)] += 2.2
        # 2) 60/120 Hz band-limited sawtooth transformer buzz
        hum60 = bandlimited_saw(np.full_like(tt, 60.0), max_harmonics=24)
        hum120 = bandlimited_saw(np.full_like(tt, 120.0), max_harmonics=22)
        if v == 0:
            gate = np.minimum(1.0, tt / 0.008) * np.exp(-u * 3.8)
        else:
            gate = (np.minimum(1.0, tt / 0.008) * np.exp(-u * 6.0)
                    + 0.85 * np.exp(-((u - 0.42) / 0.14) ** 2))
        buzz = filt(0.55 * hum60 + 0.85 * hum120, "bandpass", [110.0, 4400.0], 2) * gate
        # 3) Rapid stochastic high-voltage impulse arcs
        arcs = np.zeros(len(tt))
        for _ in range(36 + 14 * v):
            t_arc = r.uniform(0.004, dur * 0.82)
            idx = int(t_arc * SR)
            m = int(r.uniform(35, 220))
            if idx + m >= len(tt):
                continue
            amp = r.choice([-1.0, 1.0]) * r.uniform(0.4, 1.3) * gate[idx]
            spike = r.standard_normal(m) * np.exp(-np.arange(m) / (m * 0.22))
            arcs[idx:idx + m] += spike * amp
        arcs = filt(arcs, "highpass", 1900.0, 2)
        sig = mix_layers((snap, 3.0, 0.0), (buzz, -2.0, 0.004), (arcs, 1.0, 0.0))
        sig = soft_sat(sig, 2.2)
        out.append(algo_reverb(sig, 0.35, 0.12, 5200.0, f"ez_rv{v}"))
    return out


@sfx_recipe("DIO-ARCANE-CHIME")
def _dio_arcane_chime() -> list[np.ndarray]:
    """Shimmering crystalline pentatonic harmonic bell cluster + detuned shimmer tail."""
    out = []
    chords = [
        ["D5", "A5", "E6", "F#6", "A6"],  # V1: ascending D-Lydian crystalline pentatonic
        ["B5", "F#5", "E6", "G#6", "B6"],  # V2: sparkling E-pentatonic cluster
    ]
    for v, notes in enumerate(chords):
        layers = []
        partials = [(1.0, 1.0, 1.15), (2.0, 0.42, 0.78), (2.998, 0.25, 0.55), (4.01, 0.16, 0.36)]
        for j, n in enumerate(notes):
            f = note_hz(n)
            # Paired slightly detuned crystals for lush stereo-like shimmer
            c_a = modal_strike(f, partials, 1.45, strike_hz=(3500.0, 9500.0), strike_gain=0.14,
                               beat_hz=1.8, seed=f"ac_{v}_{j}a")
            c_b = modal_strike(f * (2.0 ** (6.0 / 1200.0)), partials, 1.45, strike_hz=(4000.0, 9500.0),
                               strike_gain=0.08, seed=f"ac_{v}_{j}b")
            off = j * (0.068 if v == 0 else 0.058)
            layers.append((0.6 * c_a + 0.4 * c_b, -j * 1.1, off))
        # Detuned harmonic shimmer tail
        sh_t = time_axis(1.65)
        sh = np.zeros_like(sh_t)
        for idx, n in enumerate(notes[1:]):
            f = note_hz(n) * 2.0
            if f < 0.42 * SR:
                sh += np.sin(2.0 * np.pi * f * sh_t) * (0.55 + 0.45 * np.sin(2.0 * np.pi * (4.8 + idx) * sh_t))
        sh_env = np.minimum(1.0, sh_t / 0.24) * np.exp(-np.maximum(0.0, sh_t - 0.24) * 2.4)
        layers.append((sh * sh_env, -13.0, 0.08))
        # Delicate sparkle dust
        r = rng_for(f"ac_sp{v}")
        sp = np.zeros(int(1.2 * SR))
        for _ in range(28):
            idx = int(r.uniform(0.05, 0.95) * SR)
            m = 240
            if idx + m < len(sp):
                sp[idx:idx + m] += r.standard_normal(m) * np.hanning(m) * r.uniform(0.2, 1.0)
        layers.append((filt(sp, "bandpass", [4800.0, 11500.0], 2), -14.0, 0.04))
        sig = algo_reverb(mix_layers(*layers), 0.95, 0.34, 6800.0, f"ac_rv{v}")
        out.append(fade_mono(sig[:int(1.95 * SR)], 0.004, 0.20))
    return out


@sfx_recipe("DIO-WOOD-CREAK")
def _dio_wood_creak() -> list[np.ndarray]:
    """Stick-slip FM wood friction resonances 180-620 Hz."""
    out = []
    for v in range(2):
        dur = 0.92 + 0.20 * v
        tt = time_axis(dur)
        u = tt / dur
        if v == 0:
            # Slow downward settling timber stair creak
            slip_rate = 44.0 - 22.0 * (u ** 0.85) + 4.5 * np.sin(2.0 * np.pi * 3.1 * u)
            env = np.sin(np.pi * u) ** 0.85
        else:
            # Two-stage old wooden hinge/shutter groan
            slip_rate = 30.0 + 18.0 * np.sin(np.pi * u * 1.6) - 10.0 * u
            env = (np.sin(np.pi * np.clip(u / 0.42, 0.0, 1.0)) ** 0.9 * 0.72
                   + np.sin(np.pi * np.clip((u - 0.32) / 0.68, 0.0, 1.0)) ** 0.8)
        # Organic FM jitter in slip impulses
        jitter = filt(white(len(tt), f"wc_j{v}"), "lowpass", 18.0, 2) * 3.5
        ph = 2.0 * np.pi * np.cumsum(np.maximum(10.0, slip_rate + jitter)) / SR
        # Sharp asymmetric stick-slip pulses
        exc = (np.maximum(0.0, np.sin(ph)) ** 9) * (1.0 + 0.35 * white(len(tt), f"wc_n{v}"))
        # Multi-mode hollow timber body resonances strictly in 180..620 Hz + dry wood overtone
        base_f = 215.0 if v == 0 else 190.0
        body = formant_bank(exc, [
            (base_f, 6.5, 0.70),
            (base_f * 1.78, 7.5, 1.15),
            (min(615.0, base_f * 2.80), 6.5, 1.05),
            (1180.0, 4.5, 0.38),
        ])
        body = filt(body, "bandpass", [150.0, 1650.0], 2) * env
        out.append(algo_reverb(body, 0.50, 0.22, 2400.0, f"wc_rv{v}"))
    return out


@sfx_recipe("DIO-BIRD-FLUTTER")
def _dio_bird_flutter() -> list[np.ndarray]:
    """Rapid rhythmic wingbeat low-mid noise bursts + brief distant melodic chirp."""
    out = []
    for v in range(2):
        r = rng_for(f"DIO-BIRD-FLUTTER:{v}")
        layers = []
        n_flaps = 8 if v == 0 else 7
        t_pos = 0.0
        for j in range(n_flaps):
            f_dur = r.uniform(0.068, 0.095) if v == 0 else r.uniform(0.085, 0.115)
            ft = time_axis(f_dur)
            f_env = np.sin(np.pi * ft / f_dur) ** 1.4
            lo = filt(pink(len(ft), f"bf_l{v}_{j}"), "bandpass", [140.0, 560.0], 2) * f_env
            feath = filt(white(len(ft), f"bf_f{v}_{j}"), "bandpass", [950.0, 3400.0], 2) * (f_env ** 1.8) * 0.45
            # Fade out slightly as startled bird flies away
            gain_db = -j * 1.2 + r.uniform(-1.0, 1.0)
            layers.append((lo + feath, gain_db, t_pos))
            t_pos += (0.078 if v == 0 else 0.098) * (1.0 + 0.03 * j)
        # Brief distant melodic bird chirp
        chirp_off = 0.14 if v == 0 else 0.26
        for c in range(2):
            c_dur = 0.11 if v == 0 else 0.13
            ct = time_axis(c_dur)
            cu = ct / c_dur
            f0 = (2850.0 + 380.0 * c) if v == 0 else (2350.0 - 280.0 * c)
            f1 = f0 * (1.28 if v == 0 else 0.82)
            fc = f0 + (f1 - f0) * (cu ** 0.8) + 85.0 * np.sin(2.0 * np.pi * 26.0 * ct)
            ph = 2.0 * np.pi * np.cumsum(fc) / SR
            chirp = (np.sin(ph) + 0.18 * np.sin(2.0 * ph)) * (np.sin(np.pi * cu) ** 1.3)
            layers.append((chirp, -6.5 - c * 1.5, chirp_off + c * 0.145))
        sig = algo_reverb(mix_layers(*layers), 0.65, 0.25, 4500.0, f"bf_rv{v}")
        out.append(sig)
    return out


@sfx_recipe("DIO-LEAF-GUST")
def _dio_leaf_gust() -> list[np.ndarray]:
    """Sweeping dual-bandpass foliage rustle envelope."""
    out = []
    for v in range(2):
        r = rng_for(f"DIO-LEAF-GUST:{v}")
        dur = 1.42 + 0.18 * v
        tt = time_axis(dur)
        u = tt / dur
        if v == 0:
            env = np.sin(np.pi * u) ** 1.7
        else:
            env = 0.72 * np.sin(np.pi * np.clip(u / 0.62, 0.0, 1.0)) ** 1.6 + 0.92 * np.sin(
                np.pi * np.clip((u - 0.24) / 0.76, 0.0, 1.0)) ** 1.8
        # Sweeping low-mid canopy air
        fc_air = 240.0 + 520.0 * np.clip(env, 0.0, 1.2)
        air = svf_sweep(pink(len(tt), f"lg_a{v}"), fc_air, q=1.5, mode="bandpass") * env
        # Dual-bandpass foliage rustle (mid-leaf + crisp dry upper leaf shimmer)
        mod1 = 0.62 + 0.38 * slow_lfo(len(tt), 0.16, f"lg_m1{v}", 1.0)
        mod2 = 0.55 + 0.45 * slow_lfo(len(tt), 0.11, f"lg_m2{v}", 1.0)
        fc1 = 2100.0 + 1600.0 * np.clip(env, 0.0, 1.1)
        fc2 = 5200.0 + 2600.0 * np.clip(env, 0.0, 1.1)
        band1 = svf_sweep(pink(len(tt), f"lg_b1{v}"), fc1, q=1.8, mode="bandpass") * (env ** 1.2) * mod1
        band2 = svf_sweep(white(len(tt), f"lg_b2{v}"), fc2, q=2.0, mode="bandpass") * (env ** 1.5) * mod2
        # Delicate dry leaf flutter taps
        taps = np.zeros(len(tt))
        for _ in range(36):
            idx = int(r.uniform(0.10, dur - 0.12) * SR)
            m = 180
            if idx + m < len(tt):
                taps[idx:idx + m] += r.standard_normal(m) * np.hanning(m) * env[idx] * r.uniform(0.3, 1.0)
        taps = filt(taps, "bandpass", [3000.0, 8800.0], 2)
        sig = mix_layers((air, -1.5, 0.0), (band1, 0.5, 0.0), (band2, -4.5, 0.0), (taps, -7.0, 0.0))
        out.append(sig)
    return out


@sfx_recipe("DIO-SNOW-CRUNCH")
def _dio_snow_crunch() -> list[np.ndarray]:
    """Granular high-frequency ice-crystal crunch + airy frost wind."""
    out = []
    for v in range(2):
        r = rng_for(f"DIO-SNOW-CRUNCH:{v}")
        dur = 0.78 + 0.14 * v
        tt = time_axis(dur)
        u = tt / dur
        # Compression envelope (boot pressing into sub-zero snowpack)
        if v == 0:
            crunch_env = np.exp(-((tt - 0.14) / 0.095) ** 2) + 0.42 * np.exp(-((tt - 0.29) / 0.075) ** 2)
        else:
            crunch_env = np.exp(-((tt - 0.11) / 0.075) ** 2) + 0.85 * np.exp(-((tt - 0.27) / 0.10) ** 2)
        # Granular high-frequency ice crystals (dense crisp micro-fractures)
        grains = np.zeros(len(tt))
        for _ in range(115 + 25 * v):
            t0 = r.uniform(0.02, 0.44)
            idx = int(t0 * SR)
            m = int(r.uniform(70, 260))
            if idx + m >= len(tt):
                continue
            g = r.standard_normal(m) * np.hanning(m) * crunch_env[idx] * r.uniform(0.35, 1.2)
            grains[idx:idx + m] += g
        ice_hi = filt(grains, "bandpass", [2600.0, 9600.0], 2)
        pack_mid = filt(grains, "bandpass", [650.0, 2200.0], 2)
        # Soft muffled snow-pack compression thump
        thump = filt(brown(len(tt), f"sc_th{v}"), "bandpass", [75.0, 290.0], 2) * crunch_env
        # Airy arctic frost wind whisper tail
        w_env = np.sin(np.pi * u) ** 1.3 * np.exp(-u * 1.1)
        fc_w = 1100.0 + 1800.0 * np.sin(np.pi * u)
        frost_wind = svf_sweep(pink(len(tt), f"sc_w{v}"), fc_w, q=2.2, mode="bandpass") * w_env
        sig = mix_layers((ice_hi, 1.0, 0.0), (pack_mid, -2.5, 0.0), (thump, -4.5, 0.0), (frost_wind, -9.5, 0.03))
        out.append(sig)
    return out


@sfx_recipe("DIO-GOLD-CLINK")
def _dio_gold_clink() -> list[np.ndarray]:
    """Cascading high-Q metallic coin clinks 3.2-7.8 kHz with micro-offsets."""
    out = []
    for v in range(2):
        r = rng_for(f"DIO-GOLD-CLINK:{v}")
        n_coins = 7 if v == 0 else 10
        layers = []
        t_pos = 0.0
        for c in range(n_coins):
            f_base = r.uniform(3250.0, 4450.0)
            # Circular gold disc modal ratios keeping dominant rings inside 3.2..7.8 kHz
            partials = [
                (1.000, 1.00, r.uniform(0.18, 0.34)),
                (1.415, 0.62, r.uniform(0.13, 0.24)),
                (1.745, 0.45, r.uniform(0.09, 0.17)),
                (2.120, 0.22, r.uniform(0.06, 0.11)),
            ]
            coin = modal_strike(f_base, partials, dur=0.52, strike_hz=(3500.0, 8800.0),
                                strike_gain=0.32, beat_hz=r.uniform(4.0, 11.0), seed=f"gc_{v}_{c}")
            coin = filt(coin, "bandpass", [2800.0, 8400.0], 2)
            layers.append((coin, r.uniform(-5.5, 0.0) - c * 0.45, t_pos))
            t_pos += r.uniform(0.032, 0.072) if c < 4 else r.uniform(0.055, 0.105)
        sig = algo_reverb(mix_layers(*layers), 0.40, 0.16, 7200.0, f"gc_rv{v}")
        out.append(sig)
    return out


@sfx_recipe("DIO-STEAM-HISS")
def _dio_steam_hiss() -> list[np.ndarray]:
    """Pressurized high-mid noise burst with valve click attack & smooth exponential release."""
    out = []
    for v in range(2):
        dur = 1.25 + 0.16 * v
        tt = time_axis(dur)
        # 1) Crisp metallic valve click attack
        click = modal_strike(1450.0 + 240.0 * v, [(1.0, 1.0, 0.018), (2.28, 0.6, 0.012), (3.7, 0.3, 0.008)],
                             0.06, strike_hz=(1800.0, 6800.0), strike_gain=0.65, seed=f"sh_c{v}")
        # 2) Pressurized steam jet with sweeping nozzle hiss & smooth exponential depressurization
        jet_env = np.minimum(1.0, tt / 0.028) * np.exp(-np.maximum(0.0, tt - 0.05) * (2.6 - 0.25 * v))
        nz = 0.65 * white(len(tt), f"sh_w{v}") + 0.55 * pink(len(tt), f"sh_p{v}")
        fc_pipe = (2800.0 - 300.0 * v) * np.exp(-tt * 1.4) + 1150.0
        pipe = svf_sweep(nz, fc_pipe, q=1.5, mode="bandpass") * jet_env
        nozzle = filt(white(len(tt), f"sh_h{v}"), "bandpass", [4600.0, 11200.0], 2) * (jet_env ** 1.25)
        pipe_res = resonator(pipe, 1850.0 + 180.0 * v, 4.0) * 0.35
        sig = mix_layers((click, 2.0, 0.0), (pipe + pipe_res, 0.0, 0.008), (nozzle, -3.5, 0.008))
        out.append(algo_reverb(sig, 0.42, 0.15, 5800.0, f"sh_rv{v}"))
    return out


@sfx_recipe("DIO-NEON-BUZZ")
def _dio_neon_buzz() -> list[np.ndarray]:
    """120 Hz fluorescent transformer buzz + intermittent glass flicker pops."""
    out = []
    for v in range(2):
        dur = 1.12 + 0.14 * v
        tt = time_axis(dur)
        u = tt / dur
        # 120 Hz ballast transformer hum + subtle 60 Hz fundamental
        h120 = bandlimited_saw(np.full_like(tt, 120.0), max_harmonics=22)
        h60 = np.sin(2.0 * np.pi * 60.0 * tt) * 0.35 + np.sin(2.0 * np.pi * 180.0 * tt) * 0.20
        hum = filt(h120 + h60, "bandpass", [105.0, 2900.0], 2)
        # Intermittent fluorescent starter flicker gate
        flick_times = [0.02, 0.17, 0.31] if v == 0 else [0.02, 0.14, 0.29, 0.47]
        gate = np.zeros_like(tt)
        pops = np.zeros_like(tt)
        for idx_f, t_st in enumerate(flick_times):
            if idx_f < len(flick_times) - 1:
                w = 0.075 if v == 0 else 0.062
                seg = np.exp(-((tt - (t_st + w * 0.5)) / (w * 0.55)) ** 4)
                gate = np.maximum(gate, seg * 0.85)
            else:
                # Final strike catches and holds briefly then fades
                on = (tt >= t_st).astype(np.float64)
                tail = np.minimum(1.0, np.maximum(0.0, tt - t_st) / 0.015) * np.exp(-np.maximum(0.0, tt - t_st - 0.18) * 3.8)
                gate = np.maximum(gate, on * tail)
            # Crisp thin-glass starter pop at each flicker strike
            pop = modal_strike(4100.0 + 380.0 * idx_f, [(1.0, 1.0, 0.014), (1.78, 0.55, 0.009)],
                               0.045, strike_hz=(3200.0, 9500.0), strike_gain=0.8, seed=f"nb_p{v}_{idx_f}")
            p0 = int(t_st * SR)
            end = min(len(pops), p0 + len(pop))
            pops[p0:end] += pop[:end - p0]
        sig = mix_layers((soft_sat(hum, 1.8) * gate, 0.0, 0.0), (pops, 1.5, 0.0))
        out.append(algo_reverb(sig, 0.35, 0.14, 4200.0, f"nb_rv{v}"))
    return out


@sfx_recipe("DIO-UFO-HUM")
def _dio_ufo_hum() -> list[np.ndarray]:
    """Retro 1950s sci-fi vibrato theremin sine/tri glide + deep throbbing saucer sub-pulse!"""
    out = []
    for v in range(2):
        dur = 1.62 + 0.12 * v
        tt = time_axis(dur)
        u = tt / dur
        # Classic 1950s eerie vibrato theremin pitch contour
        if v == 0:
            # Inquisitive rising-and-hovering saucer theremin
            f_base = 560.0 + 340.0 * np.sin(np.pi * np.clip(u * 1.15, 0.0, 1.0)) ** 0.9 - 90.0 * np.sin(2.0 * np.pi * u)
        else:
            # Descending abduction beam theremin warble
            f_base = 910.0 * np.exp(-u * 0.55) + 140.0 * np.sin(2.0 * np.pi * 1.3 * u)
        vib_rate = 6.8 if v == 0 else 7.4
        f_ther = f_base * (1.0 + 0.038 * np.sin(2.0 * np.pi * vib_rate * tt))
        ph = 2.0 * np.pi * np.cumsum(f_ther) / SR
        # Warm sine + subtle odd triangle harmonics (vacuum-tube theremin timbre)
        theremin = (np.sin(ph) - 0.16 * np.sin(3.0 * ph) + 0.05 * np.sin(5.0 * ph))
        theremin = soft_sat(theremin, 1.35) * np.minimum(1.0, u / 0.12) * np.exp(-np.maximum(0.0, u - 0.55) * 3.2)
        # Deep throbbing rotational saucer sub-pulse
        sub_f = 66.0 if v == 0 else 58.0
        sub_ph = 2.0 * np.pi * sub_f * tt
        wobble = 0.45 + 0.55 * (0.5 + 0.5 * np.sin(2.0 * np.pi * (4.6 + 0.8 * v) * tt))
        saucer = (np.sin(sub_ph) + 0.55 * np.sin(2.0 * sub_ph + 0.4) + 0.25 * np.sin(3.0 * sub_ph)) * wobble
        saucer *= np.sin(np.pi * u) ** 0.75
        sig = mix_layers((theremin, 0.0, 0.0), (saucer, -1.5, 0.0))
        out.append(algo_reverb(sig, 0.72, 0.28, 3800.0, f"ufo_rv{v}"))
    return out


@sfx_recipe("DIO-DINO-RUMBLE")
def _dio_dino_rumble() -> list[np.ndarray]:
    """Deep 35-95 Hz chest-rattling Jurassic ground tremor + filtered low growl formant."""
    out = []
    for v in range(2):
        dur = 1.72 + 0.16 * v
        tt = time_axis(dur)
        u = tt / dur
        # 1) Deep chest-rattling seismic footstep / ground tremor (35-95 Hz)
        f_sub = (86.0 if v == 0 else 74.0) * np.exp(-tt * 5.2) + 37.0
        seismic = np.sin(2.0 * np.pi * np.cumsum(f_sub) / SR) * np.minimum(1.0, tt / 0.025) * np.exp(-tt * 2.4)
        earth = filt(brown(len(tt), f"dr_e{v}"), "bandpass", [34.0, 98.0], 4)
        earth_env = np.minimum(1.0, u / 0.08) * np.exp(-u * 2.1) * (0.75 + 0.25 * slow_lfo(len(tt), 0.22, f"dr_l{v}", 1.0))
        if v == 1:
            # Rolling double-step tremor
            earth_env += 0.65 * np.exp(-((u - 0.34) / 0.16) ** 2)
        tremor = seismic * 0.8 + earth * earth_env * 2.4
        # 2) Filtered low prehistoric growl formant
        f_growl = (56.0 - 6.0 * v) * (1.0 + 0.12 * np.sin(np.pi * u) - 0.15 * u)
        jitter = filt(white(len(tt), f"dr_j{v}"), "lowpass", 35.0, 2) * 3.0
        ph = 2.0 * np.pi * np.cumsum(np.maximum(32.0, f_growl + jitter)) / SR
        glottis = (np.maximum(0.0, np.sin(ph)) ** 3) * 1.4 - 0.35 + 0.25 * filt(pink(len(tt), f"dr_b{v}"), "lowpass", 420.0, 2)
        growl = formant_bank(glottis, [(125.0, 4.5, 1.0), (285.0, 5.0, 0.72), (560.0, 4.5, 0.32)])
        g_env = np.sin(np.pi * np.clip((u - 0.06) / 0.84, 0.0, 1.0)) ** 1.4
        growl = filt(soft_sat(growl, 1.8) * g_env, "lowpass", 720.0, 2)
        # 3) Subtle pebbles rattling on the ground
        peb = filt(white(len(tt), f"dr_p{v}"), "bandpass", [1100.0, 3200.0], 2) * np.exp(-tt * 7.0) * 0.08
        sig = mix_layers((tremor, 2.0, 0.0), (growl, -2.0, 0.08), (peb, -12.0, 0.01))
        out.append(algo_reverb(sig, 0.78, 0.24, 1600.0, f"dr_rv{v}"))
    return out


@sfx_recipe("DIO-GONG-SOFT")
def _dio_gong_soft() -> list[np.ndarray]:
    """Warm eastern temple bronze gong with pitch-bend bloom & rich metallic shimmer."""
    out = []
    for v, f0 in enumerate((110.0, 130.81)):  # A2 and C3 eastern temple bronze gongs
        dur = 2.02
        tt = time_axis(dur)
        # Fundamental body with characteristic downward-then-upward plate tension pitch bloom
        f_bend = f0 * (1.0 - 0.022 * np.exp(-tt * 7.5) + 0.012 * np.exp(-tt * 2.2))
        ph_f = 2.0 * np.pi * np.cumsum(f_bend) / SR
        body = (np.sin(ph_f) * np.exp(-tt * 0.95)
                + 0.42 * np.sin(2.0 * ph_f + 0.5) * np.exp(-tt * 1.35)) * np.minimum(1.0, tt / 0.032)
        # Soft felt-mallet warm thump
        mallet = filt(pink(len(tt), f"gs_m{v}"), "lowpass", 240.0, 2) * np.minimum(1.0, tt / 0.012) * np.exp(-tt * 18.0)
        # Delayed rich inharmonic bronze shimmer bloom (signature tam-tam swell!)
        shimmer_ratios = [1.47, 1.93, 2.39, 2.88, 3.45, 4.11, 5.04, 6.22, 7.68]
        r = rng_for(f"gs_sh{v}")
        shimmer = np.zeros_like(tt)
        for idx, ratio in enumerate(shimmer_ratios):
            fm = f0 * ratio
            ph_m = 2.0 * np.pi * fm * tt + r.uniform(0.0, 2.0 * np.pi)
            bloom_env = ((tt / 0.22) ** 0.75) / (1.0 + (tt / 0.22) ** 0.75) * np.exp(-tt * (1.25 + 0.22 * idx))
            beat = 0.65 + 0.35 * np.sin(2.0 * np.pi * (1.4 + 0.6 * idx) * tt)
            shimmer += (0.55 / (1.0 + 0.32 * idx)) * np.sin(ph_m) * bloom_env * beat
        shimmer = filt(shimmer, "bandpass", [180.0, 4600.0], 2)
        sig = mix_layers((body, -2.5, 0.0), (mallet, -5.0, 0.0), (shimmer, 6.0, 0.01))
        sig = algo_reverb(sig, 0.95, 0.30, 3200.0, f"gs_rv{v}")
        out.append(fade_mono(sig[:int(2.12 * SR)], 0.004, 0.26))
    return out


@sfx_recipe("DIO-SHIP-BELL")
def _dio_ship_bell() -> list[np.ndarray]:
    """Crisp double-strike brass nautical bell."""
    out = []
    partials = [
        (0.50, 0.30, 0.95), (1.00, 1.00, 0.90), (1.19, 0.58, 0.72),
        (1.51, 0.42, 0.58), (2.00, 0.60, 0.54), (2.62, 0.34, 0.36), (3.24, 0.22, 0.25),
    ]
    for v, (f0, gap) in enumerate(((783.99, 0.28), (698.46, 0.24))):  # G5 & F5 brass watch bells
        s1 = modal_strike(f0, partials, 1.25, strike_hz=(1800.0, 7200.0), strike_gain=0.38,
                          beat_hz=2.8, seed=f"sb1_{v}")
        s2 = modal_strike(f0 * 1.002, partials, 1.35, strike_hz=(1900.0, 7400.0), strike_gain=0.42,
                          beat_hz=3.1, seed=f"sb2_{v}")
        # Subtle wooden rigging knock just before bell rings
        kt = time_axis(0.06)
        knock = resonator(filt(white(len(kt), f"sb_k{v}"), "bandpass", [280.0, 1200.0], 2)
                          * np.exp(-kt * 95.0), 420.0, 5.0)
        sig = mix_layers((knock, -12.0, 0.0), (s1, -1.0, 0.02), (s2, 0.5, 0.02 + gap))
        out.append(algo_reverb(sig, 0.55, 0.20, 5200.0, f"sb_rv{v}"))
    return out


@sfx_recipe("DIO-TARGET-THWACK")
def _dio_target_thwack() -> list[np.ndarray]:
    """Bowstring twang + punchy dull thud into straw bullseye."""
    out = []
    for v in range(2):
        # 1) Bowstring Karplus-Strong twang
        twang = ks_string(108.0 - 12.0 * v, 0.28, damp=0.986, brightness=0.45, pluck_pos=0.35, seed=f"tt_tw{v}")
        twang = filt(twang, "bandpass", [85.0, 1800.0], 2) * np.exp(-time_axis(0.28) * 9.5)
        # Brief arrow air zip
        zt = time_axis(0.11)
        zip_sig = svf_sweep(white(len(zt), f"tt_z{v}"), np.linspace(1800.0, 4400.0, len(zt)), q=2.0) * np.sin(np.pi * zt / 0.11) ** 1.5
        # 2) Punchy dull thud into compacted straw bullseye
        dt = time_axis(0.32)
        f_th = (145.0 - 15.0 * v) * np.exp(-dt * 28.0) + 52.0
        thud = np.sin(2.0 * np.pi * np.cumsum(f_th) / SR) * np.exp(-dt * 16.0)
        straw = filt(white(len(dt), f"tt_st{v}"), "bandpass", [650.0, 3100.0], 2) * np.exp(-dt * 42.0)
        # Wooden arrow shaft elastic vibration wobble on stick
        shaft = modal_strike(295.0 + 35.0 * v, [(1.0, 1.0, 0.14), (2.42, 0.35, 0.08)], 0.26,
                             strike_hz=(500.0, 2200.0), strike_gain=0.18, seed=f"tt_sh{v}")
        t_hit = 0.135 + 0.02 * v
        sig = mix_layers(
            (twang, -3.5, 0.0),
            (zip_sig, -10.0, 0.03),
            (thud, 2.0, t_hit),
            (straw, -2.0, t_hit),
            (shaft, -6.5, t_hit + 0.005),
        )
        out.append(algo_reverb(sig, 0.38, 0.14, 3000.0, f"tt_rv{v}"))
    return out


@sfx_recipe("DIO-LUTE-CHORD")
def _dio_lute_chord() -> list[np.ndarray]:
    """Karplus-Strong plucked acoustic strings playing a warm Renaissance D-minor / D-major arpeggiated chord!"""
    out = []
    # V1: warm Renaissance D-minor; V2: bright Elizabethan D-major
    chords = [
        (["D3", "A3", "D4", "F4", "A4"], 0.056),
        (["D3", "A3", "D4", "F#4", "A4", "D5"], 0.048),
    ]
    for v, (notes, step_s) in enumerate(chords):
        layers = []
        for idx, n in enumerate(notes):
            f = note_hz(n)
            s = ks_string(f, dur=1.45, damp=0.9968 - idx * 0.00025, brightness=0.48 + 0.04 * v,
                          pluck_pos=0.19 + 0.02 * (idx % 3), seed=f"lute_{v}_{idx}")
            # Gentle finger/quill warm attack shaping + Renaissance wooden pear-body resonance
            s = filt(s, "lowpass", min(5600.0, f * 9.0), 2)
            body = formant_bank(s, [(128.0, 3.8, 0.38), (272.0, 4.2, 0.30), (540.0, 3.5, 0.18)])
            layers.append((0.72 * s + 0.45 * body, -idx * 0.7, idx * step_s))
        sig = algo_reverb(mix_layers(*layers), 0.75, 0.25, 4200.0, f"lute_rv{v}")
        out.append(fade_mono(sig[:int(1.92 * SR)], 0.002, 0.18))
    return out


@sfx_recipe("DIO-TURBINE-WHINE")
def _dio_turbine_whine() -> list[np.ndarray]:
    """Smooth jet engine turbine harmonic spool-up & air rush."""
    out = []
    for v in range(2):
        dur = 1.48 + 0.16 * v
        tt = time_axis(dur)
        u = tt / dur
        # Smooth VTOL spool-up RPM curve
        if v == 0:
            rpm = 0.35 + 0.65 * np.sin(np.pi * np.clip(u / 0.85, 0.0, 1.0)) ** 0.9
        else:
            rpm = 0.42 + 0.58 * (1.0 - np.exp(-u * 4.5)) * np.exp(-np.maximum(0.0, u - 0.48) * 1.4)
        f_base = (410.0 + 95.0 * v) + (980.0 + 180.0 * v) * rpm
        ph = 2.0 * np.pi * np.cumsum(f_base) / SR
        # Blade-passing turbine harmonic whine (1x, 2x, 3x, 4.5x)
        whine = (0.75 * np.sin(ph) + 0.55 * np.sin(2.0 * ph + 0.3)
                 + 0.28 * np.sin(3.0 * ph + 0.7) + 0.14 * np.sin(4.5 * ph))
        whine_env = np.sin(np.pi * u) ** 0.85
        whine = filt(whine * whine_env, "bandpass", [320.0, 6800.0], 2)
        # Jet intake/exhaust air rush tracking RPM
        air_lo = filt(brown(len(tt), f"tw_lo{v}"), "bandpass", [90.0, 520.0], 2) * whine_env * (0.5 + 0.5 * rpm)
        air_hi = svf_sweep(pink(len(tt), f"tw_hi{v}"), 1100.0 + 3600.0 * rpm, q=1.3, mode="bandpass") * whine_env
        sig = mix_layers((whine, -1.5, 0.0), (air_lo, -3.5, 0.0), (air_hi, -2.5, 0.0))
        out.append(algo_reverb(sig, 0.48, 0.18, 5200.0, f"tw_rv{v}"))
    return out


@sfx_recipe("DIO-SLEIGH-BELLS")
def _dio_sleigh_bells() -> list[np.ndarray]:
    """Bright rhythmic brass jingle cluster 4-9 kHz."""
    out = []
    for v in range(2):
        r = rng_for(f"DIO-SLEIGH-BELLS:{v}")
        shakes = [0.00, 0.16, 0.33] if v == 0 else [0.00, 0.14, 0.28, 0.44]
        layers = []
        for s_idx, t_sh in enumerate(shakes):
            # Each shake triggers a bright cluster of 5-6 spherical brass jingle bells in 4..9 kHz
            accent = 0.0 if s_idx == len(shakes) - 1 else -3.0 + s_idx * 1.0
            for b in range(6):
                f_b = r.uniform(4150.0, 6100.0)
                partials = [
                    (1.00, 1.00, r.uniform(0.11, 0.20)),
                    (1.36, 0.65, r.uniform(0.08, 0.14)),
                    (1.58, 0.40, r.uniform(0.05, 0.10)),
                ]
                bell = modal_strike(f_b, partials, 0.34, strike_hz=(4500.0, 9600.0),
                                    strike_gain=0.28, beat_hz=r.uniform(8.0, 18.0), seed=f"sl_{v}_{s_idx}_{b}")
                bell = filt(bell, "bandpass", [3900.0, 9400.0], 2)
                layers.append((bell, accent + r.uniform(-4.0, 0.0), t_sh + r.uniform(0.0, 0.055)))
            # Subtle leather harness strap brush
            lt = time_axis(0.11)
            leather = filt(pink(len(lt), f"sl_l{v}_{s_idx}"), "bandpass", [320.0, 1300.0], 2) * np.sin(np.pi * lt / 0.11) ** 2
            layers.append((leather, -13.0, t_sh))
        sig = algo_reverb(mix_layers(*layers), 0.45, 0.18, 8200.0, f"sl_rv{v}")
        out.append(sig)
    return out


@sfx_recipe("DIO-SCHOOL-BELL")
def _dio_school_bell() -> list[np.ndarray]:
    """Authentic rapid hammer-on-steel-dome school hallway bell burst."""
    out = []
    for v in range(2):
        # Pressed steel dome modal partials
        dome_f = 1620.0 if v == 0 else 1740.0
        partials = [(1.00, 1.00, 0.26), (1.58, 0.72, 0.20), (2.24, 0.48, 0.14), (3.09, 0.30, 0.10), (4.18, 0.16, 0.07)]
        strike_unit = modal_strike(dome_f, partials, 0.42, strike_hz=(2200.0, 8800.0),
                                   strike_gain=0.55, beat_hz=6.0, seed=f"sch_{v}")
        layers = []
        r = rng_for(f"sch_t{v}")
        rate = 24.5 if v == 0 else 26.5  # rapid electromagnetic striker hammer Hz
        windows = [(0.0, 0.72)] if v == 0 else [(0.0, 0.33), (0.43, 0.78)]
        for w0, w1 in windows:
            t_cur = w0
            while t_cur < w1:
                gain_db = r.uniform(-2.2, 0.5)
                layers.append((strike_unit, gain_db, t_cur))
                t_cur += (1.0 / rate) * r.uniform(0.92, 1.08)
        sig = algo_reverb(mix_layers(*layers), 0.52, 0.22, 6200.0, f"sch_rv{v}")
        out.append(sig)
    return out


@sfx_recipe("DIO-CLUB-SYNTH")
def _dio_club_synth() -> list[np.ndarray]:
    """90s warm analog Juno/indie power-chord synth & sub-bass swell."""
    out = []
    # V1: warm Juno E-minor9 swell; V2: gritty indie A-minor power-chord bloom
    voicings = [
        ("E2", ["E3", "B3", "G4", "D5"], (320.0, 2900.0, 780.0)),
        ("A2", ["A3", "E4", "A4", "C5"], (420.0, 3400.0, 920.0)),
    ]
    for v, (sub_n, chord_ns, (f_lo, f_pk, f_end)) in enumerate(voicings):
        dur = 1.48 + 0.14 * v
        tt = time_axis(dur)
        u = tt / dur
        # Analog Juno detuned saw+pulse chorus voices
        pad = np.zeros_like(tt)
        for idx, n in enumerate(chord_ns):
            f = note_hz(n)
            for det_cents in (-9.0, 0.0, 9.5):
                fd = f * (2.0 ** (det_cents / 1200.0))
                lfo = 1.0 + 0.0025 * np.sin(2.0 * np.pi * (0.9 + 0.25 * idx) * tt + det_cents)
                pad += bandlimited_saw(fd * lfo * np.ones_like(tt), max_harmonics=14, phase0=idx + det_cents) * 0.25
        # Resonant sweeping analog lowpass envelope
        env = np.minimum(1.0, u / (0.14 if v == 0 else 0.06)) * np.exp(-np.maximum(0.0, u - 0.35) * 2.8)
        fc = f_lo + (f_pk - f_lo) * (env ** 1.1) + (f_end - f_lo) * u * 0.25
        pad_f = svf_sweep(pad, fc, q=1.8, mode="lowpass") * env
        pad_f = soft_sat(pad_f, 1.7)
        # Warm sub-bass pulse
        f_sub = note_hz(sub_n)
        sub = (np.sin(2.0 * np.pi * f_sub * tt) + 0.30 * np.sin(4.0 * np.pi * f_sub * tt)) * env
        sig = mix_layers((pad_f, 0.0, 0.0), (sub, -1.5, 0.0))
        out.append(algo_reverb(sig, 0.72, 0.24, 3600.0, f"cs_rv{v}"))
    return out


@sfx_recipe("DIO-ICE-CRACK")
def _dio_ice_crack() -> list[np.ndarray]:
    """Sharp transonic glacier fracture snap + resonant hollow ice-sheet chime."""
    out = []
    for v in range(2):
        r = rng_for(f"DIO-ICE-CRACK:{v}")
        layers = []
        # 1) Micro-stress fracture ticks leading into main snap
        for j in range(4):
            t_pre = j * r.uniform(0.014, 0.025)
            m = 160
            tick = filt(r.standard_normal(m) * np.exp(-np.arange(m) / 28.0), "bandpass", [2200.0, 9500.0], 2)
            layers.append((tick, -7.0 + j * 1.5, t_pre))
        # 2) Transonic brittle glacier fracture snap(s)
        snap_times = [0.075] if v == 0 else [0.065, 0.165]
        for s_i, t_s in enumerate(snap_times):
            st = time_axis(0.09)
            snap = filt(r.standard_normal(len(st)) * np.exp(-st * 95.0), "highpass", 1400.0, 2)
            snap[min(10, len(snap) - 1)] += 2.5
            # Deep glacial cavity thump
            sub = np.sin(2.0 * np.pi * np.cumsum(155.0 * np.exp(-st * 22.0) + 55.0) / SR) * np.exp(-st * 18.0)
            layers.append((snap, 2.5 - s_i * 1.5, t_s))
            layers.append((sub, -3.5, t_s))
        # 3) Dispersive downward-singing frozen lake / glacier sheet chime!
        ct = time_axis(0.95)
        f_disp = (2750.0 - 300.0 * v) * np.exp(-ct * 5.8) + (680.0 + 90.0 * v)
        disp = np.sin(2.0 * np.pi * np.cumsum(f_disp) / SR) * np.minimum(1.0, ct / 0.008) * np.exp(-ct * 3.8)
        hollow = modal_strike(510.0 + 75.0 * v, [(1.0, 1.0, 0.55), (1.64, 0.60, 0.38), (2.68, 0.35, 0.24)],
                              0.95, strike_hz=(1800.0, 6200.0), strike_gain=0.20, beat_hz=2.5, seed=f"ic_h{v}")
        layers.append((disp, -3.0, snap_times[0] + 0.005))
        layers.append((hollow, -5.5, snap_times[0] + 0.01))
        sig = algo_reverb(mix_layers(*layers), 0.78, 0.28, 5400.0, f"ic_rv{v}")
        out.append(sig)
    return out


@sfx_recipe("DIO-MOTH-FLUTTER")
def _dio_moth_flutter() -> list[np.ndarray]:
    """Dark low-mid leathery wingbeats + eerie subtle radio-static flutter."""
    out = []
    for v in range(2):
        r = rng_for(f"DIO-MOTH-FLUTTER:{v}")
        layers = []
        n_flaps = 5 if v == 0 else 6
        t_pos = 0.0
        for j in range(n_flaps):
            f_dur = r.uniform(0.14, 0.18)
            ft = time_axis(f_dur)
            env = np.sin(np.pi * ft / f_dur) ** 1.3
            # Heavy dark leathery membrane flump (low-mid)
            flump = filt(brown(len(ft), f"mf_b{v}_{j}"), "bandpass", [85.0, 320.0], 2) * env
            leather = filt(pink(len(ft), f"mf_l{v}_{j}"), "bandpass", [380.0, 1350.0], 2) * (env ** 1.6) * 0.45
            layers.append((flump + leather, -j * 0.8 + r.uniform(-1.0, 0.5), t_pos))
            t_pos += r.uniform(0.135, 0.175)
        # Eerie subtle Point Pleasant radio-static crackle & ghostly heterodyne flutter
        total_d = t_pos + 0.22
        st = time_axis(total_d)
        stat_gate = (0.5 + 0.5 * np.sin(2.0 * np.pi * (9.5 + 2.5 * v) * st)) ** 3 * np.sin(np.pi * st / total_d)
        static = filt(white(len(st), f"mf_s{v}"), "bandpass", [2200.0, 6800.0], 2) * stat_gate
        hetero_f = (1380.0 - 120.0 * v) - 95.0 * (st / total_d) + 25.0 * np.sin(2.0 * np.pi * 6.0 * st)
        hetero = np.sin(2.0 * np.pi * np.cumsum(hetero_f) / SR) * stat_gate * 0.22
        layers.append((static, -14.5, 0.04))
        layers.append((hetero, -18.5, 0.08))
        sig = algo_reverb(mix_layers(*layers), 0.62, 0.24, 2800.0, f"mf_rv{v}")
        out.append(sig)
    return out


@sfx_recipe("DIO-CAR-HORN-SHORT")
def _dio_car_horn_short() -> list[np.ndarray]:
    """Classic dual-tone F4/A4 automotive horn double-chirp + wet metallic echo."""
    out = []
    # V1: F4/A4 standard dual-shell horn; V2: slightly warmer E4/G#4 pickup horn + tiny radio click
    pairs = [
        (note_hz("F4"), note_hz("A4"), [(0.00, 0.135), (0.245, 0.22)]),
        (note_hz("E4"), note_hz("G#4"), [(0.00, 0.115), (0.205, 0.18)]),
    ]
    for v, (f1, f2, bursts) in enumerate(pairs):
        layers = []
        for idx, (off, b_dur) in enumerate(bursts):
            bt = time_axis(b_dur)
            u = bt / b_dur
            # Slight reed attack scoop
            s1 = bandlimited_saw(f1 * (1.0 - 0.015 * np.exp(-bt * 65.0)) * np.ones_like(bt), max_harmonics=16)
            s2 = bandlimited_saw(f2 * (1.0 - 0.012 * np.exp(-bt * 65.0)) * np.ones_like(bt), max_harmonics=16, phase0=0.8)
            horn = formant_bank(s1 + 0.92 * s2, [(680.0, 3.0, 1.0), (1420.0, 3.8, 0.85), (2550.0, 3.5, 0.45)])
            horn = soft_sat(horn, 2.0)
            env = np.minimum(1.0, bt / 0.012) * np.minimum(1.0, (b_dur - bt) / 0.018)
            layers.append((filt(horn * env, "bandpass", [260.0, 4200.0], 2), 0.0 if idx == 1 else -1.0, off))
        # Wet metallic street/garage slap echo
        dry = mix_layers(*layers)
        slap = filt(dry, "bandpass", [450.0, 2800.0], 2)
        sig = mix_layers((dry, 0.0, 0.0), (slap, -10.5, 0.095), (slap, -16.5, 0.21))
        out.append(algo_reverb(sig, 0.48, 0.20, 3200.0, f"ch_rv{v}"))
    return out


@sfx_recipe("DIO-KLAXON-BEEP")
def _dio_klaxon_beep() -> list[np.ndarray]:
    """Submerged steel-hull sonar ping + muffled security latch."""
    out = []
    for v in range(2):
        # 1) Muffled steel security latch clunk
        lt = time_axis(0.085)
        latch = resonator(filt(pink(len(lt), f"kb_l{v}"), "bandpass", [180.0, 1400.0], 2) * np.exp(-lt * 48.0),
                          340.0 + 40.0 * v, 4.5)
        ct = time_axis(0.018)
        click = filt(white(len(ct), f"kb_c{v}"), "bandpass", [1600.0, 4200.0], 2) * np.exp(-ct * 210.0)
        # 2) Submerged steel-hull active sonar ping(s)
        f_ping = 1318.5 if v == 0 else 1480.0
        ping_partials = [(1.00, 1.00, 0.44), (2.002, 0.22, 0.20), (3.01, 0.08, 0.11)]
        p1 = modal_strike(f_ping, ping_partials, 0.92, strike_hz=(1200.0, 3200.0), strike_gain=0.10,
                          beat_hz=1.6, seed=f"kb_p1{v}")
        layers = [(latch, -3.0, 0.0), (click, -5.0, 0.025), (p1, 1.0, 0.09)]
        if v == 1:
            p2 = modal_strike(f_ping * 1.122, ping_partials, 0.78, strike_hz=(1400.0, 3400.0),
                              strike_gain=0.10, beat_hz=1.8, seed="kb_p2")
            layers.append((p2, 0.0, 0.34))
        # Underwater cavernous hull echo
        sig = algo_reverb(mix_layers(*layers), 0.78, 0.30, 2600.0, f"kb_rv{v}")
        out.append(sig)
    return out


@sfx_recipe("DIO-WAR-HORN")
def _dio_war_horn() -> list[np.ndarray]:
    """Deep brassy Nordic Gjallarhorn / Viking war horn fifth resonance 98/147 Hz!"""
    out = []
    for v in range(2):
        dur = 1.82 + 0.14 * v
        tt = time_axis(dur)
        u = tt / dur
        # Lip-reed pitch scoop into G2 (98.0 Hz) + D3 (146.83 Hz) open fifth
        scoop = 1.0 - (0.045 if v == 0 else 0.075) * np.exp(-tt * 9.5)
        vib = 1.0 + 0.008 * np.sin(2.0 * np.pi * 4.4 * tt) * np.minimum(1.0, u / 0.25)
        f_root = 98.0 * scoop * vib
        f_fifth = 146.83 * scoop * vib
        # Rich lip-buzz brass harmonic spectrum
        ph1 = 2.0 * np.pi * np.cumsum(f_root) / SR
        ph2 = 2.0 * np.pi * np.cumsum(f_fifth) / SR
        brass1 = sum((np.sin(h * ph1) / (h ** 0.92)) for h in range(1, 13))
        brass2 = sum((np.sin(h * ph2 + 0.4) / (h ** 1.02)) for h in range(1, 10))
        if v == 0:
            env = np.minimum(1.0, u / 0.10) * np.exp(-np.maximum(0.0, u - 0.42) * 2.5)
            mix_5 = 0.62
        else:
            # Battle-call swell: root swells then fifth blooms boldly
            env = np.minimum(1.0, u / 0.18) * np.exp(-np.maximum(0.0, u - 0.50) * 2.7)
            mix_5 = 0.25 + 0.55 * np.minimum(1.0, u / 0.32)
        raw_horn = soft_sat((brass1 + mix_5 * brass2) * env, 1.9)
        # Dynamic brass flare lowpass (brightens at peak breath pressure)
        fc = 420.0 + 1350.0 * (env ** 1.2)
        horn = svf_sweep(raw_horn, fc, q=1.5, mode="lowpass")
        breath = filt(pink(len(tt), f"wh_br{v}"), "bandpass", [280.0, 1450.0], 2) * env * 0.14
        sig = algo_reverb(horn + breath, 0.95, 0.32, 2400.0, f"wh_rv{v}")
        out.append(fade_mono(sig[:int(2.12 * SR)], 0.006, 0.22))
    return out


@sfx_recipe("DIO-WOLF-HOWL")
def _dio_wolf_howl() -> list[np.ndarray]:
    """Expressive distant mountain wolf vocal formant pitch-contour sweep with alpine reverb."""
    out = []
    for v in range(2):
        dur = 1.88 + 0.12 * v
        tt = time_axis(dur)
        u = tt / dur
        # Expressive lupine pitch contour: low scoop -> mournful high peak -> gentle fall
        if v == 0:
            # Classic soaring timber wolf howl (215 -> 495 -> 310 -> 235 Hz)
            pts_u = np.array([0.0, 0.16, 0.38, 0.64, 0.86, 1.0])
            pts_f = np.array([215.0, 395.0, 495.0, 455.0, 305.0, 235.0])
        else:
            # Deeper ridge wolf call (195 -> 430 -> 395 -> 260 -> 205 Hz)
            pts_u = np.array([0.0, 0.18, 0.44, 0.68, 0.88, 1.0])
            pts_f = np.array([195.0, 360.0, 432.0, 385.0, 255.0, 205.0])
        f_cont = np.interp(u, pts_u, pts_f)
        # Smooth contour and apply emotional vibrato
        f_cont = filt(f_cont, "lowpass", 6.0, 2)
        f_cont = np.maximum(160.0, f_cont) * (1.0 + 0.017 * np.sin(2.0 * np.pi * (4.7 + 0.4 * v) * tt))
        ph = 2.0 * np.pi * np.cumsum(f_cont) / SR
        voice = (np.sin(ph) + 0.52 * np.sin(2.0 * ph + 0.2) + 0.28 * np.sin(3.0 * ph)
                 + 0.14 * np.sin(4.0 * ph) + 0.07 * np.sin(5.0 * ph))
        breath = filt(pink(len(tt), f"wlf_b{v}"), "bandpass", [420.0, 1850.0], 2) * 0.18
        # Wolf vocal-tract "oooo-ahhh-oooo" formant filter
        tr = formant_bank(voice + breath, [(390.0, 4.2, 1.0), (840.0, 4.8, 0.68), (1580.0, 5.0, 0.25)])
        env = np.minimum(1.0, u / 0.14) * np.sin(np.pi * u) ** 0.9 * np.exp(-np.maximum(0.0, u - 0.62) * 2.6)
        dry = filt(tr * env, "bandpass", [180.0, 2200.0], 2)
        # Alpine valley early slap reflections + cold mountain reverb
        echo = mix_layers((dry, 0.0, 0.0), (filt(dry, "lowpass", 1300.0, 2), -11.0, 0.21))
        sig = algo_reverb(echo, 1.05, 0.36, 2200.0, f"wlf_rv{v}")
        out.append(fade_mono(sig[:int(2.14 * SR)], 0.008, 0.24))
    return out


@sfx_recipe("DIO-FAIR-CHIME")
def _dio_fair_chime() -> list[np.ndarray]:
    """Warm nostalgic summer Ferris-wheel / carousel tubular bell triad!"""
    out = []
    # V1: joyful ascending C-major boardwalk triad; V2: nostalgic F-major carousel lilt
    melodies = [
        (["C5", "E5", "G5", "C6"], [0.00, 0.135, 0.27, 0.42]),
        (["F5", "A5", "C6", "G5"], [0.00, 0.145, 0.29, 0.46]),
    ]
    partials = [(0.50, 0.25, 1.15), (1.00, 1.00, 1.10), (2.00, 0.42, 0.72), (2.76, 0.22, 0.45), (3.88, 0.10, 0.26)]
    for v, (notes, offs) in enumerate(melodies):
        layers = []
        for idx, (n, off) in enumerate(zip(notes, offs)):
            f = note_hz(n)
            tube = modal_strike(f, partials, dur=1.25, strike_hz=(900.0, 4200.0),
                                strike_gain=0.18, beat_hz=2.2, seed=f"fc_{v}_{idx}")
            # Warm nostalgic tremolo shimmer like a sunlit carousel organ/vibraphone
            tt = time_axis(len(tube) / SR)
            tube *= 0.88 + 0.12 * np.sin(2.0 * np.pi * 5.2 * tt)
            layers.append((tube, -idx * 0.6, off))
        sig = algo_reverb(mix_layers(*layers), 0.78, 0.26, 4800.0, f"fc_rv{v}")
        out.append(fade_mono(sig[:int(1.92 * SR)], 0.003, 0.20))
    return out


# ------------------------------------------------------------------ 10 Seamless Stereo Ambience Beds
AMB_RECIPES: dict[str, Callable[[float], np.ndarray]] = {}


def amb_recipe(bank_id: str):
    def deco(fn: Callable[[float], np.ndarray]):
        AMB_RECIPES[bank_id] = fn
        return fn
    return deco


def _finalize_bed_wrap(ch_l: np.ndarray, ch_r: np.ndarray, seconds: float, fade_s: float = 4.0) -> np.ndarray:
    l_hp = filt(ch_l, "highpass", 20.0, 2)
    r_hp = filt(ch_r, "highpass", 20.0, 2)
    loop_n = int(round(seconds * SR))
    fade_n = int(round(fade_s * SR))
    return wrap_loop_stereo(np.stack([l_hp, r_hp]), loop_n, fade_n)


@amb_recipe("AMB-DIORAMA-WINTER")
def _amb_winter(seconds: float) -> np.ndarray:
    """Howling arctic/mountain wind & crisp snow frost bed."""
    fade_s = 4.0
    n = int(round((seconds + fade_s) * SR))
    chans = []
    for ch in ("L", "R"):
        gale = filt(pink(n, f"aw_g{ch}"), "bandpass", [65.0, 280.0], 2) * slow_lfo(n, 6.5, f"aw_gl{ch}", 0.45, loop_s=seconds)
        fc_howl = 440.0 + 440.0 * slow_lfo(n, 7.2, f"aw_hf{ch}", 1.0, loop_s=seconds)
        howl = svf_sweep(pink(n, f"aw_h{ch}"), fc_howl, q=4.2, mode="bandpass") * slow_lfo(n, 5.4, f"aw_hl{ch}", 0.65, loop_s=seconds) * 0.42
        frost = filt(white(n, f"aw_f{ch}"), "bandpass", [2800.0, 8200.0], 2) * slow_lfo(n, 3.8, f"aw_fl{ch}", 0.42, loop_s=seconds) * 0.14
        chans.append(gale * 0.90 + howl + frost)
    return _finalize_bed_wrap(chans[0], chans[1], seconds, fade_s)


@amb_recipe("AMB-DIORAMA-CAVERN")
def _amb_cavern(seconds: float) -> np.ndarray:
    """Deep subterranean echo chamber & slow stone water drips."""
    fade_s = 4.0
    n = int(round((seconds + fade_s) * SR))
    chans = []
    for c_idx, ch in enumerate(("L", "R")):
        draft = filt(brown(n, f"acv_d{ch}"), "bandpass", [48.0, 195.0], 2) * slow_lfo(n, 8.5, f"acv_dl{ch}", 0.30, loop_s=seconds)
        cavity = filt(pink(n, f"acv_c{ch}"), "bandpass", [210.0, 520.0], 2) * slow_lfo(n, 10.0, f"acv_cl{ch}", 0.38, loop_s=seconds) * 0.38
        # Sparse cavernous water drips kept well away from seam boundary (t in [1.5 .. seconds-2.0])
        drips = np.zeros(n)
        r = rng_for(f"acv_dr{ch}")
        t_cur = 1.6 + 0.9 * c_idx
        while t_cur < seconds - 2.2:
            f0 = r.uniform(720.0, 1450.0)
            bub = water_bubble(f0, f0 * r.uniform(1.45, 1.95), r.uniform(0.035, 0.065), f"acv_b{ch}{t_cur:.2f}")
            bub_rv = algo_reverb(bub, 1.4, 0.52, 2600.0, f"acv_brv{ch}{t_cur:.2f}")
            idx = int(t_cur * SR)
            end = min(n, idx + len(bub_rv))
            drips[idx:end] += bub_rv[:end - idx] * r.uniform(0.22, 0.48)
            t_cur += r.uniform(2.6, 4.6)
        chans.append(draft * 0.85 + cavity + drips * 0.45)
    return _finalize_bed_wrap(chans[0], chans[1], seconds, fade_s)


@amb_recipe("AMB-DIORAMA-JUNGLE")
def _amb_jungle(seconds: float) -> np.ndarray:
    """Tropical nocturnal rainstorm & dense Jurassic insects/frogs."""
    fade_s = 4.0
    n = int(round((seconds + fade_s) * SR))
    tt = np.arange(n, dtype=np.float64) / SR
    chans = []
    for ch in ("L", "R"):
        canopy_rain = filt(pink(n, f"aj_r{ch}"), "bandpass", [420.0, 5600.0], 2) * slow_lfo(n, 4.2, f"aj_rl{ch}", 0.24, loop_s=seconds)
        wash = filt(brown(n, f"aj_w{ch}"), "bandpass", [110.0, 420.0], 2) * slow_lfo(n, 7.5, f"aj_wl{ch}", 0.26, loop_s=seconds) * 0.55
        # Nocturnal tropical cicada/cricket chorus
        insects = np.zeros(n)
        r = rng_for(f"aj_in{ch}")
        for k_i in range(4):
            f = r.uniform(3650.0, 5400.0)
            rate = r.uniform(2.6, 4.2)
            gate = (np.sin(2.0 * np.pi * rate * tt + r.uniform(0, 6.28)) > 0.35).astype(np.float64)
            insects += np.sin(2.0 * np.pi * f * tt) * (0.5 + 0.5 * np.sin(2.0 * np.pi * 52.0 * tt)) * gate * slow_lfo(
                n, 8.0, f"aj_ig{ch}{k_i}", 0.60, loop_s=seconds)
        insects = filt(insects, "bandpass", [3300.0, 6200.0], 2) * 0.032
        # Gentle distant tree-frogs
        frogs = np.zeros(n)
        t_cur = r.uniform(1.2, 2.4)
        while t_cur < seconds - 1.5:
            fd = r.uniform(0.11, 0.18)
            ft = time_axis(fd)
            f0 = r.uniform(980.0, 1480.0)
            call = np.sin(2.0 * np.pi * np.cumsum(f0 * (1.0 + 0.18 * (ft / fd))) / SR) * np.sin(np.pi * ft / fd) ** 1.5
            call *= 0.65 + 0.35 * np.sin(2.0 * np.pi * 38.0 * ft)
            idx = int(t_cur * SR)
            end = min(n, idx + len(call))
            frogs[idx:end] += call[:end - idx] * r.uniform(0.06, 0.12)
            t_cur += r.uniform(1.8, 3.8)
        chans.append(canopy_rain * 0.72 + wash + insects + frogs)
    return _finalize_bed_wrap(chans[0], chans[1], seconds, fade_s)


@amb_recipe("AMB-DIORAMA-SCIFI")
def _amb_scifi(seconds: float) -> np.ndarray:
    """Low-frequency metallic hull hum, turbine air & radar ambience."""
    fade_s = 4.0
    n = int(round((seconds + fade_s) * SR))
    tt = np.arange(n, dtype=np.float64) / SR
    chans = []
    for c_idx, ch in enumerate(("L", "R")):
        # Deep metallic hull drone (phase-beating subtle harmonics)
        df = 0.15 if c_idx == 0 else -0.15
        hull = (0.85 * np.sin(2.0 * np.pi * (55.0 + df * 0.2) * tt)
                + 0.45 * np.sin(2.0 * np.pi * (110.0 + df) * tt + 0.6)
                + 0.22 * np.sin(2.0 * np.pi * (165.0 - df) * tt + 1.2)
                + 0.10 * np.sin(2.0 * np.pi * (220.0 + 2.0 * df) * tt))
        hull = filt(hull, "lowpass", 320.0, 2) * slow_lfo(n, 7.0, f"asc_hl{ch}", 0.22, loop_s=seconds)
        # Conditioned turbine/ventilation air
        air = filt(pink(n, f"asc_a{ch}"), "bandpass", [260.0, 2600.0], 2) * slow_lfo(n, 5.5, f"asc_al{ch}", 0.20, loop_s=seconds) * 0.35
        # Subtle bridge telemetry/radar shimmer sweeps
        radar = np.zeros(n)
        r = rng_for(f"asc_r{ch}")
        t_cur = 1.4 + 1.5 * c_idx
        while t_cur < seconds - 1.8:
            rd = 0.75
            rt = time_axis(rd)
            f_rad = r.uniform(680.0, 1250.0)
            ping = np.sin(2.0 * np.pi * f_rad * rt) * np.sin(np.pi * rt / rd) ** 2.2
            idx = int(t_cur * SR)
            end = min(n, idx + len(ping))
            radar[idx:end] += ping[:end - idx] * 0.045
            t_cur += r.uniform(3.2, 5.4)
        chans.append(hull * 0.65 + air + radar)
    return _finalize_bed_wrap(chans[0], chans[1], seconds, fade_s)


@amb_recipe("AMB-DIORAMA-URBAN")
def _amb_urban(seconds: float) -> np.ndarray:
    """Distant rainy NYC/city nocturnal street hush & neon buzz."""
    fade_s = 4.0
    n = int(round((seconds + fade_s) * SR))
    tt = np.arange(n, dtype=np.float64) / SR
    chans = []
    for c_idx, ch in enumerate(("L", "R")):
        traffic = filt(brown(n, f"au_t{ch}"), "bandpass", [42.0, 210.0], 2) * slow_lfo(n, 8.5, f"au_tl{ch}", 0.28, loop_s=seconds)
        alley = filt(pink(n, f"au_a{ch}"), "bandpass", [220.0, 920.0], 2) * slow_lfo(n, 6.2, f"au_al{ch}", 0.34, loop_s=seconds) * 0.36
        drizzle = filt(white(n, f"au_d{ch}"), "bandpass", [1300.0, 7400.0], 2) * slow_lfo(n, 4.0, f"au_dl{ch}", 0.20, loop_s=seconds) * 0.16
        # Subtle off-center street neon transformer hum (120 Hz + 240 Hz)
        neon_g = 0.055 if c_idx == 0 else 0.025
        neon = (np.sin(2.0 * np.pi * 120.0 * tt) + 0.45 * np.sin(2.0 * np.pi * 240.0 * tt)
                + 0.20 * np.sin(2.0 * np.pi * 360.0 * tt)) * neon_g * slow_lfo(n, 3.0, f"au_nl{ch}", 0.25, loop_s=seconds)
        chans.append(traffic * 0.90 + alley + drizzle + neon)
    return _finalize_bed_wrap(chans[0], chans[1], seconds, fade_s)


@amb_recipe("AMB-DIORAMA-ARCANE")
def _amb_arcane(seconds: float) -> np.ndarray:
    """Warm hushed library hall with subtle ethereal resonant shimmer."""
    fade_s = 4.0
    n = int(round((seconds + fade_s) * SR))
    tt = np.arange(n, dtype=np.float64) / SR
    chans = []
    for c_idx, ch in enumerate(("L", "R")):
        room = filt(pink(n, f"aar_r{ch}"), "bandpass", [75.0, 480.0], 2) * slow_lfo(n, 9.0, f"aar_rl{ch}", 0.22, loop_s=seconds)
        air_hi = filt(pink(n, f"aar_h{ch}"), "bandpass", [800.0, 3200.0], 2) * slow_lfo(n, 7.0, f"aar_hl{ch}", 0.30, loop_s=seconds) * 0.14
        # Ethereal slow-breathing crystalline overtones (D4, A4, E5, F#5)
        sh = np.zeros(n)
        for idx, name in enumerate(("D4", "A4", "E5", "F#5")):
            f = note_hz(name) * (1.0 + (0.0018 if c_idx == 0 else -0.0018) * (idx + 1))
            lfo = slow_lfo(n, 5.5 + 1.8 * idx, f"aar_s{ch}{idx}", 0.85, loop_s=seconds)
            sh += (np.sin(2.0 * np.pi * f * tt + idx * 1.1) / (1.0 + 0.55 * idx)) * lfo
        sh = filt(sh, "bandpass", [240.0, 2600.0], 2) * 0.085
        chans.append(room * 0.85 + air_hi + sh)
    return _finalize_bed_wrap(chans[0], chans[1], seconds, fade_s)


@amb_recipe("AMB-DIORAMA-TAVERN")
def _amb_tavern(seconds: float) -> np.ndarray:
    """Cozy hearth crackle, distant timber hall warmth & soft murmur."""
    fade_s = 4.0
    n = int(round((seconds + fade_s) * SR))
    chans = []
    for ch in ("L", "R"):
        # Cozy hearth flame roar + wood ember crackles
        hearth = filt(brown(n, f"atv_f{ch}"), "bandpass", [75.0, 360.0], 2) * slow_lfo(n, 1.5, f"atv_fl{ch}", 0.38, loop_s=seconds)
        cr = np.zeros(n)
        r = rng_for(f"atv_c{ch}")
        for _ in range(int((seconds + fade_s) * 6)):
            idx = int(r.integers(0, n - 1200))
            m = int(r.uniform(70, 520))
            pop = r.standard_normal(m) * np.exp(-np.arange(m) / (m * 0.2)) * (r.uniform(0.25, 1.0) ** 2)
            cr[idx:idx + m] += filt(pop, "highpass", r.uniform(1600.0, 4800.0), 2)
        # Warm timber hall murmur wash (formant-sculpted spectral babble, unintelligible cozy warmth)
        mur_src = pink(n, f"atv_m{ch}") * slow_lfo(n, 2.5, f"atv_ml{ch}", 0.35, loop_s=seconds)
        murmur = formant_bank(mur_src, [(220.0, 2.5, 0.65), (460.0, 3.0, 0.55), (880.0, 3.5, 0.28)]) * 0.35
        chans.append(hearth * 0.72 + cr * 0.42 + murmur)
    return _finalize_bed_wrap(chans[0], chans[1], seconds, fade_s)


@amb_recipe("AMB-DIORAMA-HARBOR")
def _amb_harbor(seconds: float) -> np.ndarray:
    """Gentle canal/lake lapping waves against stone quays & wooden hulls."""
    fade_s = 4.0
    n = int(round((seconds + fade_s) * SR))
    chans = []
    for ch in ("L", "R"):
        r = rng_for(f"ahb_w{ch}")
        # Strictly periodic lapping wave envelope over `seconds` (zero RMS jump across seam!)
        swell = slow_lfo(n, 4.5, f"ahb_sw{ch}", 0.72, loop_s=seconds) ** 1.15
        fc = 280.0 + 1150.0 * np.clip(swell, 0.0, 1.0)
        waves = svf_sweep(filt(pink(n, f"ahb_pk{ch}"), "highpass", 110.0, 2), fc, q=1.2, mode="lowpass") * (0.45 + 0.55 * np.clip(swell, 0.0, 1.0))
        # Soft water-slap quay bubbles (placed cleanly away from wrap seam [0.35 .. seconds-0.35])
        slaps = np.zeros(n)
        lo_i, hi_i = int(0.45 * SR), int((seconds - 0.45) * SR)
        for _ in range(int(seconds * 4)):
            idx = int(r.integers(lo_i, hi_i))
            f0 = r.uniform(320.0, 820.0)
            bub = water_bubble(f0, f0 * 1.45, r.uniform(0.03, 0.065), f"ahb_b{ch}{idx}")
            slaps[idx:idx + len(bub)] += bub * 0.14 * (0.35 + swell[idx])
        night_air = filt(pink(n, f"ahb_a{ch}"), "bandpass", [180.0, 1200.0], 2) * 0.30
        chans.append(waves * 0.85 + slaps + night_air)
    return _finalize_bed_wrap(chans[0], chans[1], seconds, fade_s)


@amb_recipe("AMB-DIORAMA-RURAL")
def _amb_rural(seconds: float) -> np.ndarray:
    """Midnight countryside crickets, pine breeze & eerie radio static hush."""
    fade_s = 4.0
    n = int(round((seconds + fade_s) * SR))
    tt = np.arange(n, dtype=np.float64) / SR
    chans = []
    for ch in ("L", "R"):
        breeze = filt(pink(n, f"aru_b{ch}"), "bandpass", [220.0, 1950.0], 2) * slow_lfo(n, 6.2, f"aru_bl{ch}", 0.45, loop_s=seconds)
        lo_air = filt(pink(n, f"aru_a{ch}"), "bandpass", [60.0, 220.0], 2) * slow_lfo(n, 9.0, f"aru_al{ch}", 0.20, loop_s=seconds) * 0.55
        # Midnight countryside crickets (periodic gate frequencies over 18.0 s)
        crick = np.zeros(n)
        r = rng_for(f"aru_c{ch}")
        for k_i in range(3):
            f = r.uniform(3900.0, 4850.0)
            rate = (38 + 8 * k_i) / seconds  # integer cycles per 18.0 s
            gate = (np.sin(2.0 * np.pi * rate * tt + r.uniform(0, 6.28)) > 0.50).astype(np.float64)
            chirp = np.sin(2.0 * np.pi * f * tt) * (0.5 + 0.5 * np.sin(2.0 * np.pi * 44.0 * tt)) * gate
            crick += chirp * slow_lfo(n, 9.0, f"aru_cg{ch}{k_i}", 0.65, loop_s=seconds) * 0.045
        # Eerie faint distant rural AM radio static whisper
        static = filt(white(n, f"aru_s{ch}"), "bandpass", [1800.0, 5200.0], 2) * slow_lfo(n, 5.2, f"aru_sl{ch}", 0.65, loop_s=seconds) * 0.065
        chans.append(breeze * 0.62 + lo_air + filt(crick, "bandpass", [3200.0, 5800.0], 2) + static)
    return _finalize_bed_wrap(chans[0], chans[1], seconds, fade_s)


@amb_recipe("AMB-DIORAMA-CLUB")
def _amb_club(seconds: float) -> np.ndarray:
    """Muffled low-pass 90s warehouse bass pulse & warm indoor reverb (phase-locked 120 BPM = 36 beats / 18s)."""
    fade_s = 4.0
    n = int(round((seconds + fade_s) * SR))
    # Shift beat phase by +0.25 s so the loop seam lands smoothly in the symmetric groove trough (zero RMS jump!)
    tt = np.arange(n, dtype=np.float64) / SR + 0.25
    # 120.0 BPM => 0.5 s per beat => 36.0 exact beats (9 exact 4-beat bars) in 18.0 s
    beat_phase = (tt / 0.5) % 1.0
    kick_env = np.exp(-beat_phase * 8.0) * np.minimum(1.0, beat_phase / 0.03)
    # Smooth symmetric off-beat bass swell (zero discontinuity at beat_phase = 0.5!)
    bass_env = 0.35 + 0.65 * (0.5 - 0.5 * np.cos(2.0 * np.pi * beat_phase)) ** 1.5
    bar_idx = np.floor(tt / 0.5).astype(int) % 4
    bass_freqs = np.array([55.0, 55.0, 65.41, 49.0])[bar_idx]  # A1, A1, C2, G1 moody 90s club bass
    bass_ph = 2.0 * np.pi * np.cumsum(bass_freqs) / SR
    chans = []
    for c_idx, ch in enumerate(("L", "R")):
        kick_f = 92.0 * np.exp(-beat_phase * 18.0) + 46.0
        kick = np.sin(2.0 * np.pi * np.cumsum(kick_f) / SR) * kick_env
        bass = (np.sin(bass_ph + 0.15 * c_idx) + 0.35 * np.sin(2.0 * bass_ph)) * bass_env
        # Muffled behind heavy brick warehouse walls
        muffled = filt(kick * 0.78 + bass * 0.62, "lowpass", 215.0, 3)
        # Warm dark indoor room reverb & muffled crowd/club wash
        wash = filt(pink(n, f"acl_w{ch}"), "bandpass", [180.0, 680.0], 2) * (0.72 + 0.28 * kick_env) * 0.34
        chans.append(muffled + wash)
    return _finalize_bed_wrap(chans[0], chans[1], seconds, fade_s)


# ------------------------------------------------------------------ contract & concurrency lock
def load_specs() -> tuple[dict, dict]:
    specs = json.loads(SPECS_PATH.read_text(encoding="utf-8"))
    return specs["sfxDioramaCatalog"], specs["ambNewBeds"]


def parse_inl_contract() -> dict[str, list[str]]:
    """Parse S08DioramaAudioBankData.inl into {bank_id: [asset_object_path, ...]}."""
    text = INL_PATH.read_text(encoding="utf-8")
    pat = re.compile(r'^S08_AUDIO_BANK\(TEXT\("([^"]+)"\),\s*TEXT\("([^"]+)"\)\)', re.MULTILINE)
    contract: dict[str, list[str]] = {}
    for m in pat.finditer(text):
        contract[m.group(1)] = [p.strip() for p in m.group(2).split("|") if p.strip()]
    return contract


def verify_manifest_against_inl(manifest_items: list[dict]) -> dict:
    contract = parse_inl_contract()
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
    return {
        "expectedCount": len(expected),
        "actualCount": len(actual),
        "matchedCount": len(set(expected) & set(actual)),
        "missing": missing,
        "extra": extra,
        "ok": len(missing) == 0 and len(extra) == 0 and len(expected) == 72,
    }


def _pid_alive_windows(pid: int) -> bool:
    if pid <= 0:
        return False
    PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
    STILL_ACTIVE = 259
    kernel32 = ctypes.windll.kernel32
    handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, int(pid))
    if not handle:
        err = ctypes.GetLastError()
        # ERROR_ACCESS_DENIED (5) means process exists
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
                payload = json.dumps({"pid": os.getpid(), "owner": "audio-sfx-producer", "ts": time.time()})
                os.write(fd, payload.encode("utf-8"))
            finally:
                os.close(fd)
            return
        except FileExistsError:
            # Inspect for stale lock (only break if lock is >10s old and owner PID is dead, or >30 min old)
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
def build_audio(out_dir: Path, manifest_path: Path, only: list[str] | None = None) -> dict:
    sfx_catalog, amb_catalog = load_specs()
    # Verify recipe registry matches spec 1:1
    if set(SFX_RECIPES) != set(sfx_catalog):
        raise RuntimeError(f"SFX recipe mismatch: missing={set(sfx_catalog) - set(SFX_RECIPES)}, "
                           f"extra={set(SFX_RECIPES) - set(sfx_catalog)}")
    if set(AMB_RECIPES) != set(amb_catalog):
        raise RuntimeError(f"AMB recipe mismatch: missing={set(amb_catalog) - set(AMB_RECIPES)}, "
                           f"extra={set(AMB_RECIPES) - set(amb_catalog)}")

    sfx_dir = out_dir / "sfx"
    amb_dir = out_dir / "amb"
    sfx_dir.mkdir(parents=True, exist_ok=True)
    amb_dir.mkdir(parents=True, exist_ok=True)

    sfx_results: list[dict] = []
    amb_results: list[dict] = []

    def _build_one_sfx(bank_id: str) -> dict:
        spec = sfx_catalog[bank_id]
        target = float(spec["targetLufs"])
        hp = 22.0 if bank_id == "DIO-DINO-RUMBLE" else 26.0
        variants_raw = SFX_RECIPES[bank_id]()
        if len(variants_raw) != int(spec["variants"]):
            raise RuntimeError(f"{bank_id} produced {len(variants_raw)} variants, expected {spec['variants']}")
        v_rows = []
        for idx, raw in enumerate(variants_raw, start=1):
            wav_arr, m = finalize_sfx_variant(raw, target, hp_hz=hp)
            fname = f"{bank_id}_{idx:02d}.wav"
            fpath = sfx_dir / fname
            write_wav16_mono(fpath, wav_arr)
            asset_name = "SW_" + f"{bank_id}_{idx:02d}".replace("-", "_")
            v_rows.append({
                "file": fname,
                "src": str(fpath).replace("\\", "/"),
                "dest": "/Game/Audio/Diorama",
                "name": asset_name,
                "assetPath": f"/Game/Audio/Diorama/{asset_name}.{asset_name}",
                "loop": False,
                "channels": 1,
                "sampleRate": SR,
                "bitDepth": 16,
                "seconds": round(len(wav_arr) / SR, 3),
                "targetLufs": target,
                "mMaxLufs": round(m["m_max"], 2),
                "integratedLufs": round(m["I"], 2),
                "truePeakDbTp": round(m["TP"], 2),
                "sha256": hashlib.sha256(fpath.read_bytes()).hexdigest()[:16],
            })
        return {"id": bank_id, "desc": spec["desc"], "targetLufs": target, "variants": v_rows}

    def _build_one_amb(bank_id: str) -> dict:
        spec = amb_catalog[bank_id]
        secs = float(spec["seconds"])
        bed = AMB_RECIPES[bank_id](secs)
        loud0 = loop_lufs(bed, SR)
        bed = bed * (10.0 ** ((AMB_TARGET_LUFS - loud0["I"]) / 20.0))
        loud1 = loop_lufs(bed, SR)
        if abs(loud1["I"] - AMB_TARGET_LUFS) > 0.12:
            bed = bed * (10.0 ** ((AMB_TARGET_LUFS - loud1["I"]) / 20.0))
            loud1 = loop_lufs(bed, SR)
        # Peak safety guard (should easily be well below -3 dBTP at -38 LUFS-I)
        pk = float(np.max(np.abs(bed)))
        if pk > 0.85:
            bed = bed * (0.85 / pk)
            loud1 = loop_lufs(bed, SR)
        fname = f"{bank_id}.wav"
        fpath = amb_dir / fname
        write_wav(fpath, bed, SR, 16)
        seams = {k: float(v) for k, v in seam_metrics(bed, SR).items()}
        asset_name = "SW_" + bank_id.replace("-", "_")
        return {
            "id": bank_id,
            "desc": spec["desc"],
            "file": fname,
            "src": str(fpath).replace("\\", "/"),
            "dest": "/Game/Audio/Amb",
            "name": asset_name,
            "assetPath": f"/Game/Audio/Amb/{asset_name}.{asset_name}",
            "loop": True,
            "channels": 2,
            "sampleRate": SR,
            "bitDepth": 16,
            "seconds": round(bed.shape[1] / SR, 3),
            "targetLufsI": AMB_TARGET_LUFS,
            "measuredLufsI": round(loud1["I"], 2),
            "lra": round(loud1["LRA"], 2),
            "truePeakDbTp": round(loud1["TP"], 2),
            "seam": seams,
            "sha256": hashlib.sha256(fpath.read_bytes()).hexdigest()[:16],
        }

    sfx_ids = [bid for bid in sfx_catalog if not only or bid in only]
    amb_ids = [bid for bid in amb_catalog if not only or bid in only]

    t0 = time.time()
    with ThreadPoolExecutor(max_workers=6) as pool:
        sfx_futs = [(bid, pool.submit(_build_one_sfx, bid)) for bid in sfx_ids]
        for bid, fut in sfx_futs:
            row = fut.result()
            sfx_results.append(row)
            summary = ", ".join(f"{v['seconds']:.2f}s / M={v['mMaxLufs']} LUFS (TP {v['truePeakDbTp']})" for v in row["variants"])
            print(f"[SFX] {bid} (target {row['targetLufs']}): {summary}", flush=True)

        amb_futs = [(bid, pool.submit(_build_one_amb, bid)) for bid in amb_ids]
        for bid, fut in amb_futs:
            row = fut.result()
            amb_results.append(row)
            print(f"[AMB] {bid}: {row['seconds']:.2f}s / I={row['measuredLufsI']} LUFS (TP {row['truePeakDbTp']}) "
                  f"seam={row['seam']}", flush=True)

    # Build full UE import manifest in exact S08DioramaAudioBankData.inl order
    manifest_items: list[dict] = []
    for bid in sfx_catalog:
        for idx in range(1, int(sfx_catalog[bid]["variants"]) + 1):
            fpath = sfx_dir / f"{bid}_{idx:02d}.wav"
            manifest_items.append({
                "src": str(fpath).replace("\\", "/"),
                "dest": "/Game/Audio/Diorama",
                "name": "SW_" + f"{bid}_{idx:02d}".replace("-", "_"),
                "loop": False,
            })
    for bid in amb_catalog:
        fpath = amb_dir / f"{bid}.wav"
        manifest_items.append({
            "src": str(fpath).replace("\\", "/"),
            "dest": "/Game/Audio/Amb",
            "name": "SW_" + bid.replace("-", "_"),
            "loop": True,
        })

    contract_check = verify_manifest_against_inl(manifest_items)
    if not contract_check["ok"]:
        raise RuntimeError(f"Manifest does not match S08DioramaAudioBankData.inl: {contract_check}")

    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest_items, indent=2) + "\n", encoding="utf-8", newline="\n")

    build_report = {
        "elapsedS": round(time.time() - t0, 2),
        "sfx": sfx_results,
        "amb": amb_results,
        "manifest": str(manifest_path).replace("\\", "/"),
        "manifestCount": len(manifest_items),
        "contractCheck": contract_check,
    }
    build_meta_path = out_dir / "diorama-build.json"
    if only and build_meta_path.exists():
        prev = json.loads(build_meta_path.read_text(encoding="utf-8"))
        prev_sfx = {r["id"]: r for r in prev.get("sfx", [])}
        prev_amb = {r["id"]: r for r in prev.get("amb", [])}
        for r in sfx_results:
            prev_sfx[r["id"]] = r
        for r in amb_results:
            prev_amb[r["id"]] = r
        build_report["sfx"] = [prev_sfx[k] for k in sfx_catalog if k in prev_sfx]
        build_report["amb"] = [prev_amb[k] for k in amb_catalog if k in prev_amb]
    build_meta_path.write_text(json.dumps(build_report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(f"[BUILD] Done in {build_report['elapsedS']}s | manifest={len(manifest_items)} items | contract_ok={contract_check['ok']}", flush=True)
    return build_report


def import_and_verify_ue(manifest_path: Path) -> dict:
    ue_cmd = find_ue_cmd()
    items = json.loads(manifest_path.read_text(encoding="utf-8"))
    contract_check = verify_manifest_against_inl(items)
    if not contract_check["ok"]:
        raise RuntimeError(f"Manifest failed contract check before UE import: {contract_check}")

    manifest_arg = str(manifest_path).replace("\\", "/")
    import_script = str(UE_IMPORT_SCRIPT).replace("\\", "/")
    verify_script = str(UE_VERIFY_SCRIPT).replace("\\", "/")

    acquire_ue_lock()
    try:
        print(f"[UE] Lock acquired. Running ue_import_audio.py on {len(items)} assets...", flush=True)
        cmd_imp = [
            str(ue_cmd), str(UPROJECT_PATH),
            "-run=pythonscript",
            f"-script={import_script} {manifest_arg}",
            "-unattended", "-nosplash", "-nullrhi",
        ]
        res_imp = subprocess.run(cmd_imp, capture_output=True, text=True, encoding="utf-8", errors="replace")
        imp_lines = [ln for ln in (res_imp.stdout + "\n" + res_imp.stderr).splitlines() if "AUDIO-IMPORT" in ln]
        for ln in imp_lines[-10:]:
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
    if verify_data.get("problems", 1) != 0 or verify_data.get("total") != 72 or verify_data.get("loops") != 10:
        raise RuntimeError(f"UE audio verification mismatch: {verify_data}")

    # Verify all 72 .uasset files exist on disk
    missing_disk = []
    for it in items:
        rel = it["dest"].removeprefix("/Game/") + "/" + it["name"] + ".uasset"
        if not (CONTENT_ROOT / rel).exists():
            missing_disk.append(rel)
    if missing_disk:
        raise RuntimeError(f"Missing .uasset files on disk: {missing_disk}")

    print(f"[UE] Verified 72/72 .uasset files on disk | loops={verify_data['loops']} | problems={verify_data['problems']}", flush=True)
    return {"importLogLines": len(imp_lines), "verify": verify_data, "missingDisk": missing_disk}


def export_gallery_previews(out_dir: Path, preview_dir: Path) -> list[dict]:
    """Convert _01 of all 31 DIO-* banks + 6s smooth fade-in/out clips of 10 AMB-DIORAMA-* beds to 96 kbps MP3."""
    sfx_catalog, amb_catalog = load_specs()
    preview_dir.mkdir(parents=True, exist_ok=True)
    ff = ffmpeg()

    jobs: list[tuple[str, str, Path, Path, list[str]]] = []
    for bid in sfx_catalog:
        src = out_dir / "sfx" / f"{bid}_01.wav"
        dst = preview_dir / f"{bid}.mp3"
        # Gentle +5 dB playback lift with peak limiter so browser hotspot previews are crisp & clear
        af = "volume=5dB,alimiter=limit=0.89:attack=2:release=50"
        jobs.append((bid, "sfx", src, dst, [ff, "-v", "error", "-y", "-i", str(src), "-af", af,
                                           "-ac", "1", "-ar", "48000", "-c:a", "libmp3lame", "-b:a", "96k", str(dst)]))
    for bid in amb_catalog:
        src = out_dir / "amb" / f"{bid}.wav"
        dst = preview_dir / f"{bid}.mp3"
        # 6.0 s smooth excerpt (start at 1.0 s), +10 dB web preview lift (-28 LUFS-I), 0.6 s fade-in & 1.0 s fade-out
        af = "atrim=start=1.0:duration=6.0,asetpts=PTS-STARTPTS,volume=10dB,afade=t=in:st=0:d=0.6,afade=t=out:st=5.0:d=1.0,alimiter=limit=0.89"
        jobs.append((bid, "amb", src, dst, [ff, "-v", "error", "-y", "-i", str(src), "-af", af,
                                           "-ac", "2", "-ar", "48000", "-c:a", "libmp3lame", "-b:a", "96k", str(dst)]))

    def _run_job(job: tuple[str, str, Path, Path, list[str]]) -> dict:
        bid, kind, src, dst, cmd = job
        subprocess.run(cmd, check=True)
        return {
            "id": bid,
            "kind": kind,
            "file": dst.name,
            "relPath": str(dst.relative_to(REPO_ROOT)).replace("\\", "/"),
            "sizeBytes": dst.stat().st_size,
            "bitrateKbps": 96,
        }

    results = []
    with ThreadPoolExecutor(max_workers=6) as pool:
        for row in pool.map(_run_job, jobs):
            results.append(row)
    total_kb = sum(r["sizeBytes"] for r in results) / 1024.0
    print(f"[PREVIEWS] Exported {len(results)} MP3 previews ({total_kb:.1f} KB total) to {preview_dir}", flush=True)
    return results


def write_audit_report(out_dir: Path, manifest_path: Path, preview_dir: Path, audit_path: Path) -> dict:
    build_meta = json.loads((out_dir / "diorama-build.json").read_text(encoding="utf-8"))
    manifest_items = json.loads(manifest_path.read_text(encoding="utf-8"))
    verify_json_path = Path(str(manifest_path).replace(".json", "-verify.json"))
    verify_data = json.loads(verify_json_path.read_text(encoding="utf-8")) if verify_json_path.exists() else {}
    ue_durations = verify_data.get("durations", {})

    contract_check = verify_manifest_against_inl(manifest_items)

    # Enrich SFX and AMB entries with on-disk .uasset & UE5 verify data
    sfx_out = []
    sfx_all_ok = True
    sfx_max_err = 0.0
    for bank in build_meta["sfx"]:
        v_list = []
        for v in bank["variants"]:
            pkg = f"{v['dest']}/{v['name']}"
            uasset = CONTENT_ROOT / (pkg.removeprefix("/Game/") + ".uasset")
            exists = uasset.exists()
            ue_dur = round(float(ue_durations.get(pkg, 0.0)), 3)
            err = abs(v["mMaxLufs"] - v["targetLufs"])
            sfx_max_err = max(sfx_max_err, err)
            dur_ok = SFX_MIN_DUR_S <= v["seconds"] <= SFX_MAX_DUR_S
            loud_ok = err <= 0.65 and v["truePeakDbTp"] <= -0.5
            if not (exists and ue_dur > 0.0 and dur_ok and loud_ok):
                sfx_all_ok = False
            v_list.append({
                **v,
                "uassetExists": exists,
                "uassetBytes": uasset.stat().st_size if exists else 0,
                "ueDurationS": ue_dur,
                "durationOk": dur_ok,
                "loudnessOk": loud_ok,
            })
        sfx_out.append({**bank, "variants": v_list})

    amb_out = []
    amb_all_ok = True
    amb_max_err = 0.0
    for bed in build_meta["amb"]:
        pkg = f"{bed['dest']}/{bed['name']}"
        uasset = CONTENT_ROOT / (pkg.removeprefix("/Game/") + ".uasset")
        exists = uasset.exists()
        ue_dur = round(float(ue_durations.get(pkg, 0.0)), 3)
        err = abs(bed["measuredLufsI"] - bed["targetLufsI"])
        amb_max_err = max(amb_max_err, err)
        seam = bed["seam"]
        seam_ok = seam["rms_jump_db"] <= 1.2 and seam["sample_jump"] <= 0.01 and seam["spectral_cos"] >= 0.70
        loud_ok = err <= 0.35 and bed["truePeakDbTp"] <= -2.0
        if not (exists and ue_dur >= 17.9 and seam_ok and loud_ok):
            amb_all_ok = False
        amb_out.append({
            **bed,
            "uassetExists": exists,
            "uassetBytes": uasset.stat().st_size if exists else 0,
            "ueDurationS": ue_dur,
            "ueLooping": True if pkg in ue_durations and verify_data.get("problems", 1) == 0 else False,
            "seamOk": seam_ok,
            "loudnessOk": loud_ok,
        })

    # Inventory MP3 previews
    previews = []
    for p in sorted(preview_dir.glob("*.mp3")):
        previews.append({
            "id": p.stem,
            "kind": "amb" if p.stem.startswith("AMB-") else "sfx",
            "file": p.name,
            "relPath": str(p.relative_to(REPO_ROOT)).replace("\\", "/"),
            "sizeBytes": p.stat().st_size,
            "bitrateKbps": 96,
        })
    previews_ok = len(previews) == 41 and all(r["sizeBytes"] > 2000 for r in previews)

    uasset_present = sum(1 for b in sfx_out for v in b["variants"] if v["uassetExists"]) + sum(
        1 for a in amb_out if a["uassetExists"]
    )
    overall_pass = bool(
        contract_check["ok"]
        and uasset_present == 72
        and verify_data.get("total") == 72
        and verify_data.get("loops") == 10
        and verify_data.get("problems") == 0
        and sfx_all_ok
        and amb_all_ok
        and previews_ok
    )

    report = {
        "schema": "unmatched.diorama-audio-audit/1",
        "status": "PASS" if overall_pass else "FAIL",
        "summary": {
            "sfxBanks": len(sfx_out),
            "sfxVariants": sum(len(b["variants"]) for b in sfx_out),
            "ambBeds": len(amb_out),
            "totalSoundWaves": uasset_present,
            "expectedSoundWaves": 72,
            "ueVerifyTotal": verify_data.get("total", 0),
            "ueVerifyLoops": verify_data.get("loops", 0),
            "ueVerifyProblems": verify_data.get("problems", -1),
            "contractOk": contract_check["ok"],
            "sfxAllOk": sfx_all_ok,
            "sfxMaxLoudnessErrLu": round(sfx_max_err, 2),
            "ambAllOk": amb_all_ok,
            "ambMaxLoudnessErrLu": round(amb_max_err, 2),
            "galleryPreviewsCount": len(previews),
            "galleryPreviewsTotalKb": round(sum(r["sizeBytes"] for r in previews) / 1024.0, 1),
            "galleryPreviewsOk": previews_ok,
        },
        "contractCheck": contract_check,
        "sfx": sfx_out,
        "amb": amb_out,
        "galleryPreviews": previews,
    }
    audit_path.parent.mkdir(parents=True, exist_ok=True)
    audit_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(f"[AUDIT] status={report['status']} | SoundWaves={uasset_present}/72 | previews={len(previews)}/41 | "
          f"sfx_max_err={sfx_max_err:.2f} LU | amb_max_err={amb_max_err:.2f} LU", flush=True)
    return report


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default=str(DEFAULT_OUT_DIR))
    ap.add_argument("--manifest", default=str(DEFAULT_MANIFEST))
    ap.add_argument("--preview-dir", default=str(PREVIEW_DIR))
    ap.add_argument("--audit-out", default=str(AUDIT_PATH))
    ap.add_argument("--only", nargs="*", help="Build only specific bank IDs")
    ap.add_argument("--build", action="store_true", help="Synthesize WAVs and write UE import manifest")
    ap.add_argument("--import-ue", action="store_true", help="Import & verify all 72 SoundWaves in UE 5.9 under lock")
    ap.add_argument("--previews", action="store_true", help="Export 41 compact 96 kbps MP3 gallery previews")
    ap.add_argument("--audit", action="store_true", help="Write diorama-audio-audit.json verification report")
    ap.add_argument("--all", action="store_true", help="Run full pipeline: build -> import-ue -> previews -> audit")
    args = ap.parse_args(argv)

    if not any((args.build, args.import_ue, args.previews, args.audit, args.all)):
        args.build = True

    out_dir = Path(args.out)
    manifest_path = Path(args.manifest)
    preview_dir = Path(args.preview_dir)
    audit_path = Path(args.audit_out)

    if args.all or args.build:
        build_audio(out_dir, manifest_path, only=args.only)
    if args.all or args.import_ue:
        import_and_verify_ue(manifest_path)
    if args.all or args.previews:
        export_gallery_previews(out_dir, preview_dir)
    if args.all or args.audit:
        rep = write_audit_report(out_dir, manifest_path, preview_dir, audit_path)
        if rep["status"] != "PASS":
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
