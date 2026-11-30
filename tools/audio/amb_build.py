"""Map ambience: beds (seamless stereo loops) and spot one-shots (cards AUC-A01, AUC-A02; 02 §4.8).

    python tools/audio/amb_build.py --kenney C:/tmp/audio-src/kenney --out C:/tmp/audio-src/final/amb [--only ID ...]

Beds are synthesised (sea, surf, waterfall, fire, night insects, wind in leaves): rights-clean and loopable by
construction - each bed is rendered longer than its loop and the overhang is folded into the start (wrapped tail).
Spots mix synthesis with CC0 Kenney foley (creaks, cloth, metal). Targets (02 §5.3): beds -38 LUFS-I, spots momentary
max -30 LUFS. Output 48 kHz / 16 bit: beds stereo, spots stereo with a fixed pan; amb.json lists files and loudness.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from scipy import signal

sys.path.insert(0, str(Path(__file__).parent))
import sfx_build as sb  # noqa: E402
from loop import lufs, write_wav  # noqa: E402

SR = sb.SR


def noise(n: int, seed: str) -> np.ndarray:
    return sb.rng_for(seed).standard_normal(n)


def pink(n: int, seed: str) -> np.ndarray:
    w = np.fft.rfft(noise(n, seed))
    f = np.maximum(np.fft.rfftfreq(n, 1 / SR), 20)
    return np.fft.irfft(w / np.sqrt(f), n)


def slow_lfo(n: int, period_s: float, seed: str, depth: float = 1.0) -> np.ndarray:
    """Smooth random modulation 0..1 with a typical period (cubic interpolation of random points)."""
    pts = max(4, int(n / SR / period_s) + 3)
    r = sb.rng_for(seed).uniform(0, 1, pts)
    x = np.linspace(0, pts - 3, n)
    i = np.floor(x).astype(int)
    f = x - i
    y = r[i] * (1 - f) ** 2 * 0.5 + r[i + 1] * (0.5 + f - f * f) + r[i + 2] * f * f * 0.5
    return 1 - depth + depth * y


def wrap_loop(x: np.ndarray, loop_n: int, fade_n: int) -> np.ndarray:
    """x has loop_n + fade_n samples (per channel); fold the overhang into the start."""
    w = np.sin(np.linspace(0, np.pi / 2, fade_n)) ** 2
    y = x[..., :loop_n].copy()
    y[..., :fade_n] = x[..., loop_n: loop_n + fade_n] * (1 - w) + y[..., :fade_n] * w
    return y


def stereo(l: np.ndarray, r: np.ndarray) -> np.ndarray:
    return np.stack([l, r])


# ------------------------------------------------------------------ beds
def bed_sea(seconds: float) -> np.ndarray:
    n = int((seconds + 4) * SR)
    chans = []
    for ch in ("L", "R"):
        base = pink(n, f"sea{ch}")
        swell = np.zeros(n)
        r = sb.rng_for(f"waves{ch}")
        t0 = 0.0
        while t0 < seconds + 4:  # waves every 5-9 s: slow rise, crash, long wash
            a, dur = int(t0 * SR), r.uniform(4.5, 7.5)
            tt = np.arange(int(dur * SR)) / SR
            env = (np.minimum(1, tt / (dur * 0.35)) ** 2) * np.exp(-np.maximum(0, tt - dur * 0.35) * 1.1)
            swell[a: a + len(env)] += env[: max(0, n - a)] * r.uniform(0.6, 1.0)
            t0 += r.uniform(5.0, 9.0)
        cutoff = 300 + 2500 * np.clip(swell, 0, 1)
        # time-varying low-pass: filter in blocks with the block's cutoff
        out = np.zeros(n)
        blk = 2048
        zi = None
        for i in range(0, n, blk):
            sos = signal.butter(2, float(np.mean(cutoff[i: i + blk])), "lowpass", fs=SR, output="sos")
            if zi is None:
                zi = signal.sosfilt_zi(sos) * 0
            out[i: i + blk], zi = signal.sosfilt(sos, base[i: i + blk], zi=zi)
        chans.append(out * (0.25 + swell))
    x = stereo(*chans)
    return wrap_loop(x, int(seconds * SR), int(4 * SR))


def bed_waterfall(seconds: float) -> np.ndarray:
    n = int((seconds + 2) * SR)
    chans = []
    for ch in ("L", "R"):
        x = sb.filt(pink(n, f"falls{ch}"), "bandpass", [180, 7000]) * slow_lfo(n, 1.5, f"fl{ch}", 0.25)
        x += sb.filt(noise(n, f"fallsh{ch}"), "highpass", 2500) * 0.08 * slow_lfo(n, 0.4, f"fh{ch}", 0.5)
        chans.append(x)
    return wrap_loop(stereo(*chans), int(seconds * SR), int(2 * SR))


def bed_fire(seconds: float, size: float, seed: str) -> np.ndarray:
    n = int((seconds + 2) * SR)
    chans = []
    for ch in ("L", "R"):
        roar = sb.filt(pink(n, f"{seed}roar{ch}"), "lowpass", 350 * size + 150) * slow_lfo(n, 0.7, f"{seed}r{ch}", 0.5)
        cr = np.zeros(n)
        r = sb.rng_for(f"{seed}cr{ch}")
        for _ in range(int((seconds + 2) * 9 * size)):
            a = r.integers(0, n - 2000)
            m = int(r.uniform(80, 900))
            c = r.standard_normal(m) * np.exp(-np.arange(m) / (m / 5)) * r.uniform(0.2, 1.0) ** 2
            cr[a: a + m] += sb.filt(c, "highpass", r.uniform(1200, 4000)) if m > 30 else c
        chans.append(roar * 0.6 + cr * 0.9)
    return wrap_loop(stereo(*chans), int(seconds * SR), int(2 * SR))


def bed_night(seconds: float) -> np.ndarray:
    n = int((seconds + 3) * SR)
    t = np.arange(n) / SR
    chans = []
    for ch in ("L", "R"):
        leaves = sb.filt(pink(n, f"leaves{ch}"), "bandpass", [600, 6000]) * slow_lfo(n, 6.0, f"lv{ch}", 0.7) * 0.5
        cliff = sb.filt(pink(n, f"cliff{ch}"), "lowpass", 220) * slow_lfo(n, 9.0, f"cl{ch}", 0.4) * 0.8
        crick = np.zeros(n)
        r = sb.rng_for(f"crick{ch}")
        for v in range(3):  # three distant crickets, each its own pitch and rhythm
            f = r.uniform(3900, 4800)
            rate = r.uniform(2.2, 3.2)
            gate = (np.sin(2 * np.pi * rate * t + r.uniform(0, 6)) > 0.55).astype(float)
            chirp = np.sin(2 * np.pi * f * t) * (0.5 + 0.5 * np.sin(2 * np.pi * 45 * t)) * gate
            crick += chirp * slow_lfo(n, 12.0, f"cg{ch}{v}", 0.8) * 0.05
        chans.append(leaves + cliff + sb.filt(crick, "bandpass", [3000, 6000]))
    return wrap_loop(stereo(*chans), int(seconds * SR), int(3 * SR))


def bed_banner(cycles: int = 10) -> np.ndarray:
    period = 1 / 0.35
    seconds = cycles * period
    n = int((seconds + 1) * SR)
    t = np.arange(n) / SR
    flap_env = np.clip(np.sin(2 * np.pi * 0.35 * t), 0, 1) ** 1.5
    chans = []
    for ch in ("L", "R"):
        x = np.zeros(n)
        r = sb.rng_for(f"flag{ch}")
        tt = 0.0
        while tt < seconds + 1:
            a = int(tt * SR)
            c = sb.k(f"cloth{r.integers(1, 5)}")
            c = sb.pitch(sb.trim(c), r.uniform(-3, 1))[: int(0.18 * SR)]
            g = flap_env[min(a, n - 1)]
            x[a: a + len(c)] += c[: max(0, n - a)] * g
            tt += r.uniform(0.07, 0.16) if g > 0.3 else 0.3
        x += sb.filt(noise(n, f"flagw{ch}"), "bandpass", [300, 2500]) * flap_env * 0.05
        chans.append(x)
    return wrap_loop(stereo(*chans), int(seconds * SR), int(1 * SR))


# ------------------------------------------------------------------ spots
def gull(seed: str) -> np.ndarray:
    r = sb.rng_for(seed)
    calls = []
    for j in range(int(r.integers(2, 4))):
        dur = r.uniform(0.25, 0.45)
        tt = np.arange(int(dur * SR)) / SR
        f = r.uniform(1100, 1400) * (1 - 0.35 * (tt / dur) ** 0.7) * (1 + 0.02 * np.sin(2 * np.pi * 28 * tt))
        ph = 2 * np.pi * np.cumsum(f) / SR
        saw = sum(np.sin(h * ph) / h for h in range(1, 9))
        x = sb.filt(saw, "bandpass", [900, 3500]) * np.sin(np.pi * tt / dur) ** 0.7
        calls.append((x, -j * 2.0, j * r.uniform(0.35, 0.55)))
    return sb.reverb(sb.mix(*calls), 1.0, 0.35, seed)


def owl(seed: str) -> np.ndarray:
    r = sb.rng_for(seed)
    hoots = []
    for j in range(2):
        dur = 0.35 if j == 0 else 0.6
        tt = np.arange(int(dur * SR)) / SR
        f = r.uniform(360, 420) * (1 - 0.06 * tt / dur)
        x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * tt / dur) ** 1.5
        x = sb.filt(x + 0.05 * noise(len(x), seed + str(j)), "lowpass", 1500)
        hoots.append((x, 0, j * 0.55))
    return sb.reverb(sb.mix(*hoots), 1.5, 0.45, seed)


def gust(seed: str) -> np.ndarray:
    r = sb.rng_for(seed)
    dur = r.uniform(2.0, 3.6)
    n = int(dur * SR)
    tt = np.arange(n) / SR
    env = np.sin(np.pi * tt / dur) ** 2
    body = sb.filt(pink(n, seed), "bandpass", [250, 1800]) * env
    rustle = sb.filt(noise(n, seed + "r"), "bandpass", [2500, 9000]) * env ** 1.5 * slow_lfo(n, 0.15, seed, 0.8)
    return body * 0.7 + rustle * 0.6


def petals(seed: str) -> np.ndarray:
    dur = sb.rng_for(seed).uniform(1.5, 2.8)
    g = sb.grains(dur, 70, seed)
    return sb.filt(g, "bandpass", [3000, 10000]) * np.sin(np.pi * np.arange(len(g)) / len(g)) ** 0.8


def lantern(seed: str) -> np.ndarray:
    r = sb.rng_for(seed)
    x = np.zeros(int(0.8 * SR))
    for _ in range(int(r.integers(3, 8))):
        a = int(r.uniform(0, 0.7) * SR)
        m = int(r.uniform(60, 500))
        c = r.standard_normal(m) * np.exp(-np.arange(m) / (m / 5))
        x[a: a + m] += c * r.uniform(0.3, 1.0)
    return sb.filt(x, "highpass", 1500)


def creak(i: int, semis: float) -> np.ndarray:
    return sb.pitch(sb.trim(sb.k(f"creak{i}")), semis)


def chain(seed: str) -> np.ndarray:
    r = sb.rng_for(seed)
    parts = [(sb.pitch(sb.trim(sb.k(n)), r.uniform(-2, 3)), r.uniform(-6, 0), j * r.uniform(0.06, 0.14))
             for j, n in enumerate(("metalLatch", "metalClick", "handleCoins", "metalClick"))]
    return sb.mix(*parts)


# ------------------------------------------------------------------ Phase 3 arena beds & spots (100% synthesised, rights-clean)
def bed_moor_rain(seconds: float) -> np.ndarray:
    """Baskerville Manor: sweeping Dartmoor moorland wind + steady midnight rain on stone/glass."""
    n = int((seconds + 4) * SR)
    chans = []
    for ch in ("L", "R"):
        wind_lo = sb.filt(pink(n, f"bm_wlo{ch}"), "bandpass", [110, 480]) * slow_lfo(n, 7.5, f"bm_wl{ch}", 0.65)
        wind_howl = sb.filt(pink(n, f"bm_whi{ch}"), "bandpass", [520, 1250]) * slow_lfo(n, 11.0, f"bm_wh{ch}", 0.75) * 0.28
        rain = sb.filt(noise(n, f"bm_rn{ch}"), "bandpass", [900, 7200]) * slow_lfo(n, 3.2, f"bm_rl{ch}", 0.22) * 0.32
        chans.append(wind_lo * 0.9 + wind_howl + rain)
    return wrap_loop(stereo(*chans), int(seconds * SR), int(4 * SR))


def bed_woodland(seconds: float) -> np.ndarray:
    """Sherwood Forest: warm sunlit ancient oak canopy breeze + soft high leaf shimmer."""
    n = int((seconds + 4) * SR)
    chans = []
    for ch in ("L", "R"):
        canopy = sb.filt(pink(n, f"sh_can{ch}"), "bandpass", [320, 3400]) * slow_lfo(n, 6.5, f"sh_cl{ch}", 0.55)
        air = sb.filt(pink(n, f"sh_air{ch}"), "lowpass", 240) * slow_lfo(n, 10.0, f"sh_al{ch}", 0.35) * 0.55
        shimmer = sb.filt(noise(n, f"sh_sh{ch}"), "bandpass", [3200, 8200]) * slow_lfo(n, 4.0, f"sh_sl{ch}", 0.6) * 0.14
        chans.append(canopy * 0.75 + air + shimmer)
    return wrap_loop(stereo(*chans), int(seconds * SR), int(4 * SR))


def bed_brook(seconds: float) -> np.ndarray:
    """Sherwood Forest: gentle babbling forest stream over stones."""
    n = int((seconds + 3) * SR)
    chans = []
    for ch in ("L", "R"):
        base = sb.filt(pink(n, f"brk_b{ch}"), "bandpass", [260, 4800]) * slow_lfo(n, 2.1, f"brk_l{ch}", 0.3)
        bub = np.zeros(n)
        r = sb.rng_for(f"brk_g{ch}")
        for _ in range(int((seconds + 3) * 14)):
            a = r.integers(0, n - 3000)
            m = int(r.uniform(500, 2200))
            tt = np.arange(m) / SR
            f0 = r.uniform(420, 1450)
            f1 = f0 * r.uniform(1.15, 1.55)
            ph = 2 * np.pi * np.cumsum(np.linspace(f0, f1, m)) / SR
            bub[a: a + m] += np.sin(ph) * np.sin(np.pi * tt / (m / SR)) ** 2 * r.uniform(0.08, 0.25)
        chans.append(base * 0.65 + bub * 0.5)
    return wrap_loop(stereo(*chans), int(seconds * SR), int(3 * SR))


def bed_soho_night(seconds: float) -> np.ndarray:
    """Soho: foggy Victorian London night air + light drizzle on wet cobblestones."""
    n = int((seconds + 4) * SR)
    chans = []
    for ch in ("L", "R"):
        city = sb.filt(pink(n, f"so_cty{ch}"), "lowpass", 190) * slow_lfo(n, 13.0, f"so_cl{ch}", 0.3) * 0.85
        alley = sb.filt(pink(n, f"so_aly{ch}"), "bandpass", [220, 950]) * slow_lfo(n, 8.0, f"so_al{ch}", 0.5) * 0.45
        drizzle = sb.filt(noise(n, f"so_drz{ch}"), "bandpass", [1400, 8000]) * slow_lfo(n, 4.5, f"so_dl{ch}", 0.25) * 0.24
        chans.append(city + alley + drizzle)
    return wrap_loop(stereo(*chans), int(seconds * SR), int(4 * SR))


def bed_gaslamp(seconds: float) -> np.ndarray:
    """Soho: subtle warm Victorian gaslamp mantle hiss + gentle flame flutter."""
    n = int((seconds + 2) * SR)
    chans = []
    for ch in ("L", "R"):
        hiss = sb.filt(noise(n, f"gas_h{ch}"), "bandpass", [1800, 7500]) * slow_lfo(n, 0.9, f"gas_hl{ch}", 0.18) * 0.4
        warm = sb.filt(pink(n, f"gas_w{ch}"), "bandpass", [160, 620]) * slow_lfo(n, 1.4, f"gas_wl{ch}", 0.35) * 0.5
        chans.append(hiss + warm)
    return wrap_loop(stereo(*chans), int(seconds * SR), int(2 * SR))


def hound_howl(seed: str) -> np.ndarray:
    r = sb.rng_for(seed)
    dur = r.uniform(2.0, 2.8)
    n = int(dur * SR)
    tt = np.arange(n) / SR
    u = tt / dur
    f0 = r.uniform(255, 315)
    pitch_curve = f0 * (0.78 + 0.36 * np.sin(np.pi * np.clip(u / 0.85, 0, 1)) ** 0.7 - 0.16 * np.maximum(0, u - 0.65))
    pitch_curve *= 1.0 + 0.015 * np.sin(2 * np.pi * 5.2 * tt)
    ph = 2 * np.pi * np.cumsum(pitch_curve) / SR
    voice = (np.sin(ph) + 0.42 * np.sin(2 * ph) + 0.18 * np.sin(3 * ph) + 0.08 * np.sin(4 * ph))
    breath = sb.filt(noise(n, seed + "b"), "bandpass", [500, 1800]) * 0.15
    env = (np.sin(np.pi * u) ** 1.1) * np.exp(-0.5 * u)
    x = sb.filt((voice + breath) * env, "bandpass", [220, 1650])
    return sb.reverb(x, 2.2, 0.55, seed)


def wood_creak(seed: str) -> np.ndarray:
    r = sb.rng_for(seed)
    dur = r.uniform(0.7, 1.35)
    n = int(dur * SR)
    tt = np.arange(n) / SR
    u = tt / dur
    rate = r.uniform(24, 48) * (1.15 - 0.45 * u + 0.12 * np.sin(2 * np.pi * 2.5 * u))
    ph = 2 * np.pi * np.cumsum(rate) / SR
    pulses = np.maximum(0.0, np.sin(ph)) ** 7
    f_res = r.uniform(320, 680)
    body = sb.filt(pulses * (1.0 + 0.4 * noise(n, seed + "n")), "bandpass", [f_res * 0.6, f_res * 2.4])
    x = body * np.sin(np.pi * u) ** 0.7
    return sb.reverb(x, 0.9, 0.35, seed)


def distant_thunder(seed: str) -> np.ndarray:
    r = sb.rng_for(seed)
    dur = r.uniform(3.2, 4.6)
    n = int(dur * SR)
    tt = np.arange(n) / SR
    env = (np.minimum(1.0, tt / 0.35) ** 1.5) * np.exp(-np.maximum(0.0, tt - 0.35) * 0.95)
    roll = env * (0.65 + 0.35 * slow_lfo(n, 0.45, seed + "r", 0.9))
    sub = sb.filt(pink(n, seed + "s"), "lowpass", 130) * roll
    mid = sb.filt(pink(n, seed + "m"), "bandpass", [130, 480]) * roll * 0.45
    return sb.reverb(sub + mid, 2.4, 0.5, seed)


def woodland_bird(seed: str) -> np.ndarray:
    r = sb.rng_for(seed)
    notes = []
    t_off = 0.0
    for j in range(int(r.integers(3, 6))):
        dur = r.uniform(0.11, 0.22)
        m = int(dur * SR)
        tt = np.arange(m) / SR
        u = tt / dur
        f_start = r.uniform(2100, 3600)
        f_end = f_start * r.uniform(0.75, 1.32)
        f = f_start + (f_end - f_start) * u + 95 * np.sin(2 * np.pi * 24 * tt)
        ph = 2 * np.pi * np.cumsum(f) / SR
        sig = (np.sin(ph) + 0.16 * np.sin(2 * ph)) * np.sin(np.pi * u) ** 1.2
        notes.append((sig, r.uniform(-3.0, 0.0), t_off))
        t_off += dur + r.uniform(0.06, 0.16)
    return sb.reverb(sb.mix(*notes), 1.3, 0.4, seed)


def forest_horn(seed: str) -> np.ndarray:
    r = sb.rng_for(seed)
    base = r.uniform(220.0, 262.0)  # A3..C4 hunting horn
    notes = []
    for j, ratio in enumerate((1.0, 1.5, 1.25)):
        dur = 0.55 if j < 2 else 1.2
        m = int(dur * SR)
        tt = np.arange(m) / SR
        u = tt / dur
        f = base * ratio * (1.0 + 0.006 * np.sin(2 * np.pi * 4.5 * tt))
        ph = 2 * np.pi * np.cumsum(f) / SR
        brass = sum(np.sin(h * ph) / (h ** 1.25) for h in range(1, 7))
        env = np.minimum(1.0, u / 0.14) * np.exp(-np.maximum(0.0, u - 0.55) * 2.2) * np.minimum(1.0, (1.0 - u) / 0.12)
        notes.append((sb.filt(brass * env, "lowpass", 1400), -j * 1.2, j * 0.52))
    return sb.reverb(sb.mix(*notes), 2.5, 0.6, seed)


def carriage_cobbles(seed: str) -> np.ndarray:
    r = sb.rng_for(seed)
    dur = r.uniform(2.6, 3.6)
    n = int(dur * SR)
    tt = np.arange(n) / SR
    pass_env = np.sin(np.pi * tt / dur) ** 1.4
    wheels = sb.filt(pink(n, seed + "w"), "bandpass", [180, 1100]) * pass_env * 0.45
    hooves = np.zeros(n)
    t = 0.15
    step = r.uniform(0.17, 0.22)
    while t < dur - 0.15:
        for sub_off, amp in ((0.0, 1.0), (step * 0.36, 0.72)):
            a = int((t + sub_off) * SR)
            m = int(0.045 * SR)
            if a + m < n:
                hit = sb.filt(r.standard_normal(m) * np.exp(-np.arange(m) / (0.008 * SR)), "bandpass", [450, 2600])
                hooves[a: a + m] += hit * amp * pass_env[a]
        t += step * 1.85
    return sb.reverb(wheels + hooves * 0.9, 1.2, 0.4, seed)


def london_chime(seed: str) -> np.ndarray:
    r = sb.rng_for(seed)
    # Distant muffled Westminster-style four-bell cadence in fog
    freqs = [329.63, 293.66, 261.63, 196.0] if int(r.integers(0, 2)) == 0 else [261.63, 329.63, 293.66, 196.0]
    bells = []
    for j, f0 in enumerate(freqs):
        dur = 1.6 if j < 3 else 2.6
        m = int(dur * SR)
        tt = np.arange(m) / SR
        bell = (
            np.sin(2 * np.pi * f0 * tt) * np.exp(-tt * 1.3)
            + 0.45 * np.sin(2 * np.pi * f0 * 2.0 * tt) * np.exp(-tt * 2.2)
            + 0.22 * np.sin(2 * np.pi * f0 * 2.4 * tt) * np.exp(-tt * 3.0)
            + 0.12 * np.sin(2 * np.pi * f0 * 3.0 * tt) * np.exp(-tt * 4.2)
        )
        bell = sb.filt(bell * np.minimum(1.0, tt / 0.015), "lowpass", 1500)
        bells.append((bell, -j * 0.4, j * 0.62))
    return sb.reverb(sb.mix(*bells), 2.6, 0.58, seed)


def thames_foghorn(seed: str) -> np.ndarray:
    r = sb.rng_for(seed)
    dur = r.uniform(2.6, 3.4)
    n = int(dur * SR)
    tt = np.arange(n) / SR
    u = tt / dur
    f0 = r.uniform(86.0, 102.0)
    ph = 2 * np.pi * f0 * tt
    horn = (np.sin(ph) + 0.6 * np.sin(2 * ph) + 0.35 * np.sin(3 * ph) + 0.18 * np.sin(4 * ph))
    env = np.minimum(1.0, u / 0.18) * np.minimum(1.0, (1.0 - u) / 0.28)
    x = sb.filt(horn * env, "lowpass", 460)
    return sb.reverb(x, 2.8, 0.6, seed)


BEDS = {
    "AMB-MARMOREAL-BED": lambda: bed_night(96.0),
    "AMB-SARPEDON-BED": lambda: bed_sea(96.0),
    "AMB-SARPEDON-FALLS": lambda: bed_waterfall(45.0),
    "AMB-SARPEDON-FIRE-FORT": lambda: bed_fire(30.0, 1.0, "fort"),
    "AMB-SARPEDON-FIRE-BRAZIER": lambda: bed_fire(30.0, 0.5, "brazier"),
    "AMB-SARPEDON-BANNER": lambda: bed_banner(10),
    "AMB-BASKERVILLEMANOR-BED": lambda: bed_moor_rain(96.0),
    "AMB-BASKERVILLEMANOR-FIREPLACE": lambda: bed_fire(30.0, 0.75, "baskerville"),
    "AMB-SHERWOODFOREST-BED": lambda: bed_woodland(96.0),
    "AMB-SHERWOODFOREST-BROOK": lambda: bed_brook(45.0),
    "AMB-SOHO-BED": lambda: bed_soho_night(96.0),
    "AMB-SOHO-GASLAMP": lambda: bed_gaslamp(30.0),
}
SPOTS = {
    "AMB-MARMOREAL-GUST": lambda: [gust(f"gust{i}") for i in range(4)],
    "AMB-MARMOREAL-PETALS": lambda: [petals(f"pet{i}") for i in range(3)],
    "AMB-MARMOREAL-LANTERN": lambda: [lantern(f"lan{i}") for i in range(4)],
    "AMB-MARMOREAL-BIRD": lambda: [owl(f"owl{i}") for i in range(3)],
    "AMB-SARPEDON-RIGGING": lambda: [creak(1, 0), creak(2, -2), creak(3, 0), creak(1, -4)],
    "AMB-SARPEDON-GULLS": lambda: [gull(f"gull{i}") for i in range(3)],
    "AMB-SARPEDON-CHAIN": lambda: [chain(f"chain{i}") for i in range(2)],
    "AMB-BASKERVILLEMANOR-HOUND": lambda: [hound_howl(f"bm_hound{i}") for i in range(3)],
    "AMB-BASKERVILLEMANOR-CREAK": lambda: [wood_creak(f"bm_creak{i}") for i in range(4)],
    "AMB-BASKERVILLEMANOR-THUNDER": lambda: [distant_thunder(f"bm_thun{i}") for i in range(3)],
    "AMB-SHERWOODFOREST-BIRDS": lambda: [woodland_bird(f"sh_bird{i}") for i in range(4)],
    "AMB-SHERWOODFOREST-RUSTLE": lambda: [gust(f"sh_rustle{i}") for i in range(4)],
    "AMB-SHERWOODFOREST-HORN": lambda: [forest_horn(f"sh_horn{i}") for i in range(2)],
    "AMB-SOHO-CARRIAGE": lambda: [carriage_cobbles(f"so_car{i}") for i in range(3)],
    "AMB-SOHO-CHIME": lambda: [london_chime(f"so_chm{i}") for i in range(3)],
    "AMB-SOHO-FOGHORN": lambda: [thames_foghorn(f"so_fog{i}") for i in range(2)],
}
# Fixed screen positions (the camera does not move, D-10): constant-power pan -1 (left) .. +1 (right). Spots get one
# pan per variant (lanterns alternate sides); beds get a balance toward their source (the Sarpedon falls, the fires).
SPOT_PAN = {
    "AMB-MARMOREAL-GUST": [0.0, -0.3, 0.3, 0.0], "AMB-MARMOREAL-PETALS": [0.2, -0.2, 0.0],
    "AMB-MARMOREAL-LANTERN": [-0.6, 0.6, -0.4, 0.4], "AMB-MARMOREAL-BIRD": [-0.7, -0.5, 0.6],
    "AMB-SARPEDON-RIGGING": [0.5, 0.4, 0.6, 0.3], "AMB-SARPEDON-GULLS": [-0.6, 0.7, -0.2],
    "AMB-SARPEDON-CHAIN": [-0.4, 0.4],
    "AMB-BASKERVILLEMANOR-HOUND": [-0.7, 0.7, -0.5],
    "AMB-BASKERVILLEMANOR-CREAK": [-0.5, 0.5, -0.3, 0.4],
    "AMB-BASKERVILLEMANOR-THUNDER": [-0.6, 0.5, 0.0],
    "AMB-SHERWOODFOREST-BIRDS": [-0.6, 0.6, -0.3, 0.4],
    "AMB-SHERWOODFOREST-RUSTLE": [-0.4, 0.4, -0.2, 0.5],
    "AMB-SHERWOODFOREST-HORN": [-0.7, 0.7],
    "AMB-SOHO-CARRIAGE": [-0.6, 0.6, -0.4],
    "AMB-SOHO-CHIME": [0.6, 0.5, -0.5],
    "AMB-SOHO-FOGHORN": [-0.7, 0.6],
}
BED_BALANCE = {
    "AMB-SARPEDON-FALLS": -0.5, "AMB-SARPEDON-FIRE-FORT": 0.5, "AMB-SARPEDON-FIRE-BRAZIER": -0.4,
    "AMB-SARPEDON-BANNER": 0.3,
    "AMB-BASKERVILLEMANOR-FIREPLACE": 0.4,
    "AMB-SHERWOODFOREST-BROOK": -0.4,
    "AMB-SOHO-GASLAMP": 0.3,
}


def pan_gains(pan: float) -> tuple[float, float]:
    a = (pan + 1) * np.pi / 4
    return float(np.cos(a)), float(np.sin(a))


BED_TARGET = {
    "AMB-SARPEDON-FIRE-BRAZIER": -42.0, "AMB-SARPEDON-BANNER": -42.0, "AMB-SARPEDON-FIRE-FORT": -40.0,
    "AMB-SARPEDON-FALLS": -40.0,
    "AMB-BASKERVILLEMANOR-FIREPLACE": -40.0,
    "AMB-SHERWOODFOREST-BROOK": -40.0,
    "AMB-SOHO-GASLAMP": -42.0,
}


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--kenney", default=str(sb.KENNEY))
    ap.add_argument("--out", required=True)
    ap.add_argument("--only", nargs="*")
    args = ap.parse_args(argv)
    sb.KENNEY = Path(args.kenney)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    report = []
    for uid, fn in BEDS.items():
        if args.only and uid not in args.only:
            continue
        x = fn()
        if uid in BED_BALANCE:
            gl, gr = pan_gains(BED_BALANCE[uid])
            x = np.stack([x[0] * gl * np.sqrt(2), x[1] * gr * np.sqrt(2)])
        target = BED_TARGET.get(uid, -38.0)
        loud = lufs(x, SR)
        x = x * 10 ** ((target - loud["I"]) / 20)
        write_wav(out / f"{uid}.wav", x, SR, 16)
        rep = {"id": uid, "kind": "bed", "seconds": round(x.shape[1] / SR, 3), "target_I": target, **lufs(x, SR)}
        report.append(rep)
        print(json.dumps(rep))
    for uid, fn in SPOTS.items():
        if args.only and uid not in args.only:
            continue
        files = []
        for i, v in enumerate(fn(), start=1):
            v = sb.fade(sb.trim(np.asarray(v, float), 60), 0.005, 0.05)
            v = v / (np.max(np.abs(v)) + 1e-9) * 0.5
            v = sb.limit(v * 10 ** ((-30.0 - sb.momentary_max(v)) / 20))
            name = f"{uid}_{i:02d}.wav"
            pans = SPOT_PAN.get(uid, [0.0])
            gl, gr = pan_gains(pans[(i - 1) % len(pans)])
            write_wav(out / name, np.stack([v * gl * np.sqrt(2), v * gr * np.sqrt(2)]) * 0.89 / max(gl, gr) / np.sqrt(2),
                      SR, 16)
            files.append({"file": name, "seconds": round(len(v) / SR, 2), "m_max": round(sb.momentary_max(v), 1)})
        rep = {"id": uid, "kind": "spot", "target_m_max": -30.0, "variants": files}
        report.append(rep)
        print(json.dumps(rep))
    (out / "amb.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
