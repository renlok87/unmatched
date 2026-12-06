#!/usr/bin/env python3
"""UE 5.9 Live Weather System QA Sweep & Multi-State Auditor (Phase W4).

Runs REAL Unreal Engine 5.9 (-game, WITH real Audio Mixer — NO -NoSound! Speakers muted during
WAV capture via LiveTune audioqa) to verify the 29-map Weather System (VFX + Shader + Audio):

  1. Deep Multi-State Verification (--mode deep | both) across 8 representative maps covering ALL
     architectures & enclosure modes:
       - marmoreal         (paste / outdoor / overcast_breeze + anomaly:arcane_maelstrom)
       - sarpedon          (lit3d / outdoor / overcast_breeze + thunderstorm)
       - baskerville-manor (paste / semi_open / thunderstorm + flash + ReducedMotion=1)
       - sanctum-sanctorum (paste / indoor_windowed / light_rain + thunderstorm + LPF + 0 canopy)
       - king-solomons-mine(paste / underground / heavy_fog + thunderstorm + LPF + 0 canopy + 0 flash)
       - naglfar           (paste / outdoor winter / blizzard + anomaly:wild_hunt_aurora)
       - mcminnville-or    (paste / outdoor T2-LG / overcast_breeze + anomaly:ufo_ion_storm)
       - soho              (paste / outdoor / heavy_fog + thunderstorm)
     Checks:
       - -Bench starts cleanly in `clear` when -S08Weather= is absent
       - clear vs defaultPreset vs extreme/anomaly K1 readability gates:
           minAdjZoneDE76 >= 23.0, sur/map <= 0.78, mapClipPct <= 0.5%, ringDL50 PASS
       - Visual activity & enclosure isolation (0 canopy over board on indoor_windowed/underground)
       - ReducedMotion=1 photosensitivity guard (reported flash == 0 AND 0 visual flash spike)
       - Real UE 5.9 WAV DSP audit (EBU R128 LUFS-I, true peak <= -1.0 dBTP, 0 NaN/clipping, L/R balance)
       - Engine log scan (0 errors in LogNiagara/LogMaterial/LogAudio/LogS08*/LogJson/...)

  2. Full 29-Map Default-Weather + Active-Weather Sweep (--mode all29 | both):
     Verifies all 29 maps from S08WeatherProfiles.json:
       - Readability gates (dE76 >= 23.0, sur/map <= 0.78, mapClipPct <= 0.5%, ringDL50 PASS)
       - Weather VFX visibly active on outdoor/semi_open/windowed maps, 0 canopy leak on indoor/underground
       - Real UE 5.9 audioqa WAV DSP audit + weather bed playback + LPF contract
       - 0 errors in ue5-engine.log
       - Generates sheet_weather_all29.jpg, sheet_weather_active_all29.jpg,
         sheet_weather_motion_all29.jpg, and weather-qa-report.json.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import wave
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(REPO / "tools/art/map_surface"))
sys.path.insert(0, str(REPO / "tools/audio"))
sys.path.insert(0, str(HERE))

import capture_all_29_live_and_bench as LIVE  # noqa: E402
import capture_29_diorama_proofs as DIO  # noqa: E402
import render_all_29_boards_ue5 as R  # noqa: E402
import run_full_29_qa_sweep as FULL_QA  # noqa: E402
import loop as AUDIO_LOOP  # noqa: E402

MAIN_UPROJECT = REPO / "unreal/Unmatched/Unmatched.uproject"
WEATHER_PROFILES_PATH = REPO / "unreal/Unmatched/Config/ArtBoards/S08WeatherProfiles.json"
SPECS_PATH = REPO / "docs/art-pipeline/map-vfx-interactivity-29/map-vfx-specs.json"
DEFAULT_OUT = REPO / "docs/art-pipeline/evidence/weather-qa-2026-12-06"
CLEAN_AUDIO_BASELINE_DIR = REPO / "docs/art-pipeline/evidence/all-29-maps-review-2026-12-05/qa-pass-1"
UE_CMD_LOCK = Path(r"C:\tmp\unmatched-ue-cmd.lock")

# 8 representative maps covering paste, lit3d, outdoor, semi_open, indoor_windowed, underground, winter, T2-LG
DEEP_MAP_PLANS: list[dict[str, Any]] = [
    {
        "slug": "marmoreal",
        "tag": "paste/outdoor/anomaly",
        "presets": ["clear", "overcast_breeze", "anomaly"],
        "flashPreset": "anomaly",
        "audioPreset": "anomaly",
    },
    {
        "slug": "sarpedon",
        "tag": "lit3d/outdoor/storm",
        "presets": ["clear", "overcast_breeze", "thunderstorm"],
        "flashPreset": "thunderstorm",
        "audioPreset": "thunderstorm",
    },
    {
        "slug": "baskerville-manor",
        "tag": "paste/semi_open/thunderstorm",
        "presets": ["clear", "thunderstorm"],
        "flashPreset": "thunderstorm",
        "audioPreset": "thunderstorm",
    },
    {
        "slug": "sanctum-sanctorum",
        "tag": "paste/indoor_windowed/rain+anomaly+LPF",
        "presets": ["clear", "light_rain", "thunderstorm", "anomaly"],
        "flashPreset": "thunderstorm",
        "audioPreset": "thunderstorm",
    },
    {
        "slug": "king-solomons-mine",
        "tag": "paste/underground/fog+LPF",
        "presets": ["clear", "heavy_fog", "thunderstorm"],
        "flashPreset": "thunderstorm",
        "audioPreset": "heavy_fog",
    },
    {
        "slug": "naglfar",
        "tag": "paste/winter/blizzard",
        "presets": ["clear", "blizzard", "anomaly"],
        "flashPreset": "blizzard",
        "audioPreset": "blizzard",
    },
    {
        "slug": "mcminnville-or",
        "tag": "paste/T2-LG/ufo_ion_storm",
        "presets": ["clear", "overcast_breeze", "anomaly"],
        "flashPreset": "anomaly",
        "audioPreset": "anomaly",
    },
    {
        "slug": "soho",
        "tag": "paste/outdoor/heavy_fog",
        "presets": ["clear", "heavy_fog", "thunderstorm"],
        "flashPreset": "thunderstorm",
        "audioPreset": "heavy_fog",
    },
]

# Preferred non-clear showcase preset when a map's defaultPreset is "clear"
ACTIVE_PRESET_PRIORITY = (
    "thunderstorm",
    "blizzard",
    "heavy_fog",
    "snowfall",
    "light_rain",
    "anomaly",
    "overcast_breeze",
)

WEATHER_LOG_WATCH_CATS = FULL_QA.LOG_WATCH_CATS + (
    "LogS08Weather",
    "LogJson",
)


def wait_for_ue_cmd_lock(context: str, timeout_s: float = 600.0) -> None:
    """Respect C:\\tmp\\unmatched-ue-cmd.lock so we never collide with UnrealEditor-Cmd."""
    t0 = time.time()
    warned = False
    while UE_CMD_LOCK.exists():
        # Treat very old lock (> 45 min) with no running UE process as stale, but never delete another worker's active lock.
        if time.time() - t0 > timeout_s:
            raise TimeoutError(f"Timed out waiting for {UE_CMD_LOCK} ({context})")
        if not warned:
            print(f"  [lock] waiting for {UE_CMD_LOCK} ({context})...", flush=True)
            warned = True
        time.sleep(2.0)


def load_weather_profiles(path: Path) -> dict[str, Any]:
    doc = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(doc.get("maps"), list):
        by_slug = {m["slug"]: m for m in doc["maps"] if isinstance(m, dict) and "slug" in m}
    elif isinstance(doc.get("maps"), dict):
        by_slug = {}
        for slug, cfg in doc["maps"].items():
            entry = dict(cfg)
            entry.setdefault("slug", slug)
            by_slug[slug] = entry
    else:
        raise ValueError(f"Unsupported maps container in {path}")
    return {
        "raw": doc,
        "enclosureRules": doc.get("enclosureRules") or {},
        "presets": doc.get("presets") or {},
        "anomalies": doc.get("anomalies") or {},
        "maps": by_slug,
    }


def _ripple_preset_and_anomaly_ids(weather_profiles: dict[str, Any]) -> tuple[set[str], set[str]]:
    ripple_presets: set[str] = set()
    ripple_anomalies: set[str] = set()
    for pid, pcfg in (weather_profiles.get("presets") or {}).items():
        for layer in (pcfg.get("vfx") or []):
            if "RainRipples" in str(layer.get("system") or "") or str(layer.get("placement") or "") == "water_only":
                ripple_presets.add(str(pid))
                break
    for aid, acfg in (weather_profiles.get("anomalies") or {}).items():
        for layer in (acfg.get("vfx") or []):
            if "RainRipples" in str(layer.get("system") or "") or str(layer.get("placement") or "") == "water_only":
                ripple_anomalies.add(str(aid))
                break
    if not ripple_presets:
        ripple_presets = {"light_rain", "thunderstorm"}
    if not ripple_anomalies:
        ripple_anomalies = {"abyssal_surge"}
    return ripple_presets, ripple_anomalies


def pick_rain_check_preset(
    map_cfg: dict[str, Any],
    active_preset: str,
    weather_profiles: dict[str, Any],
) -> str | None:
    """Return a precipitation preset to visually verify NS_Weather_RainRipples on hasWater maps
    whose activePreset does not already spawn rain ripples; None if not needed."""
    if not map_cfg.get("hasWater") or not (map_cfg.get("waterBounds") or []):
        return None
    ripple_presets, ripple_anomalies = _ripple_preset_and_anomaly_ids(weather_profiles)
    if active_preset in ripple_presets:
        return None
    anom_id = str(map_cfg.get("anomalyVariant") or map_cfg.get("anomaly") or "")
    if active_preset == "anomaly" and anom_id in ripple_anomalies:
        return None
    allowed = [str(x) for x in (map_cfg.get("allowed") or [])]
    if "thunderstorm" in allowed:
        return "thunderstorm"
    if "light_rain" in allowed:
        return "light_rain"
    if "anomaly" in allowed and anom_id in ripple_anomalies:
        return "anomaly"
    return "light_rain"


def pick_active_preset(map_cfg: dict[str, Any]) -> str:
    default_p = str(map_cfg.get("defaultPreset") or "clear")
    if default_p != "clear":
        return default_p
    allowed = [str(x) for x in (map_cfg.get("allowed") or []) if str(x) != "clear"]
    for pref in ACTIVE_PRESET_PRIORITY:
        if pref in allowed:
            return pref
    return allowed[0] if allowed else "clear"


def compute_board_and_surround_masks(slug: str, width: int, height: int) -> tuple[np.ndarray, np.ndarray]:
    profs = R.load_profiles_index()
    board = profs[slug]["board"]
    mi = board.get("mapImage") or {}
    src_w, src_h = mi.get("srcSize") or [1337, 866]
    uu = float(mi.get("uuPerPx") or (2.0 / 3.0))
    hx, hy = src_w * uu / 2.0, src_h * uu / 2.0
    fhx, fhy = hx + 24.0, hy + 24.0

    sys.path.insert(0, str(REPO / "tools/art/concept_paste"))
    import build_universal_concept_paste as cp  # noqa: E402

    size_class = "lg" if src_w > 1500 else ("compact" if src_h < 800 else "std")
    k1_cam = cp.PinholeCam(cp.BOARD_CLASSES[size_class]["dK1UU"], w=width, h=height)
    pts_board = np.array(
        [[-hx + 8, -hy + 8, 0], [hx - 8, -hy + 8, 0], [hx - 8, hy - 8, 0], [-hx + 8, hy - 8, 0]],
        dtype=np.float64,
    )
    pts_frame = np.array(
        [[-fhx - 6, -fhy - 6, 0], [fhx + 6, -fhy - 6, 0], [fhx + 6, fhy + 6, 0], [-fhx - 6, fhy + 6, 0]],
        dtype=np.float64,
    )
    px_b, _ = k1_cam.project(pts_board)
    px_f, _ = k1_cam.project(pts_frame)

    def _poly_mask(poly: np.ndarray) -> np.ndarray:
        im = Image.new("L", (width, height), 0)
        ImageDraw.Draw(im).polygon([(float(x), float(y)) for x, y in poly], fill=255)
        return np.asarray(im) > 0

    m_board = _poly_mask(px_b)
    m_sur = ~_poly_mask(px_f)
    for x0, y0, x1, y1 in R.HUD_RECTS:
        m_sur[y0:y1, x0:x1] = False
    return m_board, m_sur


def analyze_frame_pair_diff(
    slug: str,
    ref_png: Path,
    cmp_png: Path,
    out_jpg: Path | None = None,
    title: str = "",
) -> dict[str, Any]:
    im_a = np.asarray(Image.open(ref_png).convert("RGB"), dtype=np.float32)
    im_b = np.asarray(Image.open(cmp_png).convert("RGB"), dtype=np.float32)
    H, W = im_a.shape[:2]
    m_board, m_sur = compute_board_and_surround_masks(slug, W, H)

    diff = np.abs(im_b - im_a).mean(axis=-1)
    luma_a = 0.2126 * im_a[..., 0] + 0.7152 * im_a[..., 1] + 0.0722 * im_a[..., 2]
    luma_b = 0.2126 * im_b[..., 0] + 0.7152 * im_b[..., 1] + 0.0722 * im_b[..., 2]

    sur_d = diff[m_sur]
    brd_d = diff[m_board]

    res = {
        "surroundMeanDiff": round(float(sur_d.mean()), 3),
        "surroundP99Diff": round(float(np.percentile(sur_d, 99.0)), 2),
        "surroundMaxDiff": round(float(sur_d.max()), 2),
        "surroundChangedPctGe4": round(100.0 * float((sur_d >= 4.0).mean()), 3),
        "surroundChangedPctGe8": round(100.0 * float((sur_d >= 8.0).mean()), 3),
        "playfieldMeanDiff": round(float(brd_d.mean()), 3),
        "playfieldP99Diff": round(float(np.percentile(brd_d, 99.0)), 2),
        "playfieldMaxDiff": round(float(brd_d.max()), 2),
        "deltaSurroundLuma": round(float(luma_b[m_sur].mean() - luma_a[m_sur].mean()), 3),
        "deltaPlayfieldLuma": round(float(luma_b[m_board].mean() - luma_a[m_board].mean()), 3),
    }

    if out_jpg is not None:
        base_rgb = (im_b * 0.38).astype(np.float32)
        heat = np.clip(diff / 22.0, 0.0, 1.0)
        ov = np.zeros_like(base_rgb)
        ov[..., 0] = np.clip(heat * 255.0 * 1.15, 0, 255)
        ov[..., 1] = np.clip((heat ** 1.15) * 215.0, 0, 255)
        ov[..., 2] = np.clip((heat ** 0.85) * 255.0, 0, 255)
        vis = Image.fromarray(np.clip(base_rgb + ov, 0, 255).astype(np.uint8), "RGB").resize(
            (960, 540), Image.Resampling.LANCZOS
        )
        dr = ImageDraw.Draw(vis)
        dr.rectangle([0, 0, 960, 24], fill=(10, 12, 18))
        label = title or f"{slug} DIFF"
        dr.text(
            (8, 5),
            f"{label} | surMean={res['surroundMeanDiff']} surMax={res['surroundMaxDiff']} "
            f"dSurY={res['deltaSurroundLuma']:+.1f} brdMean={res['playfieldMeanDiff']} dBrdY={res['deltaPlayfieldLuma']:+.1f}",
            fill=(235, 245, 255),
        )
        vis.save(out_jpg, format="JPEG", quality=88)

    return res


def analyze_temporal_motion(
    slug: str,
    frame_paths: list[Path],
    out_jpg: Path | None = None,
    title: str = "",
) -> dict[str, Any]:
    imgs = [np.asarray(Image.open(p).convert("RGB"), dtype=np.float32) for p in frame_paths]
    H, W = imgs[0].shape[:2]
    m_board, m_sur = compute_board_and_surround_masks(slug, W, H)

    max_diff = np.zeros((H, W), dtype=np.float32)
    for i in range(1, len(imgs)):
        d = np.abs(imgs[i] - imgs[0]).mean(axis=-1)
        max_diff = np.maximum(max_diff, d)

    sur_vals = max_diff[m_sur]
    brd_vals = max_diff[m_board]
    mov_px4 = int((sur_vals >= 4.0).sum())
    mov_px8 = int((sur_vals >= 8.0).sum())
    mov_pct4 = round(100.0 * mov_px4 / max(1, int(m_sur.sum())), 3)
    mov_pct8 = round(100.0 * mov_px8 / max(1, int(m_sur.sum())), 3)
    brd_px8 = int((brd_vals >= 8.0).sum())
    brd_pct8 = round(100.0 * brd_px8 / max(1, int(m_board.sum())), 3)

    res = {
        "frames": len(frame_paths),
        "surroundMovingPxGe4": mov_px4,
        "surroundMovingPxGe8": mov_px8,
        "surroundMovingPctGe4": mov_pct4,
        "surroundMovingPctGe8": mov_pct8,
        "surroundMaxDiff": round(float(sur_vals.max()), 2),
        "surroundP99Diff": round(float(np.percentile(sur_vals, 99.0)), 2),
        "surroundMeanDiff": round(float(sur_vals.mean()), 3),
        "playfieldMeanDiff": round(float(brd_vals.mean()), 3),
        "playfieldP99Diff": round(float(np.percentile(brd_vals, 99.0)), 2),
        "playfieldMovingPctGe8": brd_pct8,
    }

    if out_jpg is not None:
        base_rgb = (imgs[0] * 0.35).astype(np.float32)
        heat = np.clip(max_diff / 18.0, 0.0, 1.0)
        ov = np.zeros_like(base_rgb)
        ov[..., 0] = np.clip(heat * 255.0 * 1.1, 0, 255)
        ov[..., 1] = np.clip((heat ** 1.15) * 225.0, 0, 255)
        ov[..., 2] = np.clip((heat ** 0.8) * 255.0, 0, 255)
        vis = Image.fromarray(np.clip(base_rgb + ov, 0, 255).astype(np.uint8), "RGB").resize(
            (960, 540), Image.Resampling.LANCZOS
        )
        dr = ImageDraw.Draw(vis)
        dr.rectangle([0, 0, 960, 24], fill=(10, 12, 18))
        label = title or f"{slug} WEATHER MOTION"
        dr.text(
            (8, 5),
            f"{label} | surMax={res['surroundMaxDiff']} mov4={mov_pct4}% brdMean={res['playfieldMeanDiff']} brdMov8={brd_pct8}%",
            fill=(235, 245, 255),
        )
        vis.save(out_jpg, format="JPEG", quality=88)

    return res


def _spectral_window_stats(mono: np.ndarray, sr: int) -> dict[str, Any]:
    """Compute RMS dBFS, spectral band power shares, >2 kHz energy, and power-weighted centroid."""
    if mono.size < 64 or sr <= 0:
        return {
            "samples": int(mono.size),
            "rmsDb": -120.0,
            "lowSubPct": 0.0,
            "midPct": 0.0,
            "hi2kPct": 0.0,
            "hi2kRelDb": -120.0,
            "hi2kRmsDb": -120.0,
            "hi6kPct": 0.0,
            "centroidHz": 0.0,
        }
    rms_sq = float(np.mean(mono ** 2))
    rms_db = round(10.0 * math.log10(max(rms_sq, 1e-18)), 2)
    win = mono * np.hanning(mono.size)
    mag = np.abs(np.fft.rfft(win))
    pwr = mag ** 2
    freqs = np.fft.rfftfreq(mono.size, 1.0 / sr)
    tot = float(np.sum(pwr)) + 1e-20

    low_frac = float(np.sum(pwr[freqs < 250.0])) / tot
    mid_frac = float(np.sum(pwr[(freqs >= 250.0) & (freqs < 2000.0)])) / tot
    hi2k_frac = float(np.sum(pwr[freqs >= 2000.0])) / tot
    hi6k_frac = float(np.sum(pwr[(freqs >= 6000.0) & (freqs <= 20000.0)])) / tot

    hi2k_rel_db = round(10.0 * math.log10(max(hi2k_frac, 1e-12)), 2)
    hi2k_rms_db = round(10.0 * math.log10(max(rms_sq * hi2k_frac, 1e-18)), 2)
    centroid_hz = round(float(np.sum(freqs * pwr) / tot), 1)
    return {
        "samples": int(mono.size),
        "rmsDb": rms_db,
        "lowSubPct": round(100.0 * low_frac, 2),
        "midPct": round(100.0 * mid_frac, 2),
        "hi2kPct": round(100.0 * hi2k_frac, 2),
        "hi2kRelDb": hi2k_rel_db,
        "hi2kRmsDb": hi2k_rms_db,
        "hi6kPct": round(100.0 * hi6k_frac, 2),
        "centroidHz": centroid_hz,
    }


def analyze_weather_wav(wav_path: Path) -> dict[str, Any]:
    """Full WAV DSP audit: sample checks + real EBU R128 LUFS-I & True Peak (dBTP) + >2 kHz spectral energy."""
    base = FULL_QA.analyze_ue5_wav(wav_path)
    if not base.get("exists"):
        return base

    # Check explicitly for NaN/Inf + true peak via ffmpeg ebur128 + spectral >2 kHz energy
    issues = list(base.get("issues") or [])
    spectral_full: dict[str, Any] = {}
    spectral_tail: dict[str, Any] = {}
    spectral_quiet_tail: dict[str, Any] = {}
    try:
        arr_ch, sr = AUDIO_LOOP.read_wav(wav_path)
        nan_count = int(np.sum(~np.isfinite(arr_ch)))
        if nan_count > 0:
            issues.append(f"NON_FINITE_SAMPLES({nan_count})")
        ebur = AUDIO_LOOP.lufs(arr_ch, sr)
        lufs_i = round(float(ebur["I"]), 2)
        lra = round(float(ebur["LRA"]), 2)
        true_peak_db = round(float(ebur["TP"]), 2)

        mono = arr_ch.mean(axis=0)
        n = mono.size
        spectral_full = _spectral_window_stats(mono, sr)
        tail_start = int(1.8 * sr) if n > int(2.2 * sr) else int(0.4 * sr)
        spectral_tail = _spectral_window_stats(mono[tail_start:], sr)
        quiet_start = int(3.0 * sr) if n > int(3.3 * sr) else max(0, n - int(0.8 * sr))
        spectral_quiet_tail = _spectral_window_stats(mono[quiet_start:], sr)
    except Exception as exc:
        nan_count = -1
        lufs_i = None
        lra = None
        true_peak_db = None
        issues.append(f"EBUR128_ERROR({exc})")

    if true_peak_db is not None and true_peak_db > -1.0:
        issues.append(f"TRUE_PEAK_HOT({true_peak_db}dBTP > -1.0)")
    if lufs_i is not None:
        if lufs_i < -36.0:
            issues.append(f"LUFS_TOO_QUIET({lufs_i}LUFS < -36.0)")
        elif lufs_i > -14.0:
            issues.append(f"LUFS_TOO_LOUD({lufs_i}LUFS > -14.0)")

    # Tighten true peak / peak check to <= -1.0 dBFS as well
    if base.get("peakDb") is not None and float(base["peakDb"]) > -1.0:
        tag = f"SAMPLE_PEAK_HOT({base['peakDb']}dBFS > -1.0)"
        if tag not in issues:
            issues.append(tag)

    out = dict(base)
    out.update({
        "nanCount": nan_count,
        "lufsI": lufs_i,
        "lra": lra,
        "truePeakDb": true_peak_db,
        "tail18RmsDb": spectral_tail.get("rmsDb"),
        "tailHi2kPct": spectral_tail.get("hi2kPct"),
        "tailHi2kRelDb": spectral_tail.get("hi2kRelDb"),
        "tailHi2kRmsDb": spectral_tail.get("hi2kRmsDb"),
        "tailHi6kPct": spectral_tail.get("hi6kPct"),
        "tailCentroidHz": spectral_tail.get("centroidHz"),
        "quietTailRmsDb": spectral_quiet_tail.get("rmsDb"),
        "quietTailHi2kRelDb": spectral_quiet_tail.get("hi2kRelDb"),
        "quietTailHi2kRmsDb": spectral_quiet_tail.get("hi2kRmsDb"),
        "quietTailCentroidHz": spectral_quiet_tail.get("centroidHz"),
        "spectralFull": spectral_full,
        "spectralTail": spectral_tail,
        "spectralQuietTail": spectral_quiet_tail,
        "issues": issues,
        "pass": len(issues) == 0,
    })
    return out


def compare_clear_vs_weather_wav(clear_wav: dict[str, Any], weather_wav: dict[str, Any]) -> dict[str, Any]:
    """Compare clear vs active-weather UE 5.9 audioqa WAVs to measure weather-bed audibility and LPF shift."""
    if not (clear_wav.get("exists") and weather_wav.get("exists")):
        return {"valid": False}

    def _delta(k: str) -> float | None:
        a = clear_wav.get(k)
        b = weather_wav.get(k)
        if a is None or b is None:
            return None
        return round(float(b) - float(a), 2)

    d_lufs = _delta("lufsI")
    d_tail_rms = _delta("tail18RmsDb")
    d_quiet_rms = _delta("quietTailRmsDb")
    d_hi2k_rms = _delta("tailHi2kRmsDb")
    d_hi2k_rel = _delta("tailHi2kRelDb")
    d_quiet_hi2k_rms = _delta("quietTailHi2kRmsDb")
    d_quiet_hi2k_rel = _delta("quietTailHi2kRelDb")
    d_cent = _delta("tailCentroidHz")
    d_quiet_cent = _delta("quietTailCentroidHz")

    audible = any(
        (v is not None and abs(v) >= thr)
        for v, thr in (
            (d_quiet_rms, 0.35),
            (d_tail_rms, 0.30),
            (d_quiet_hi2k_rms, 0.50),
            (d_hi2k_rms, 0.50),
            (d_lufs, 0.25),
        )
    )
    return {
        "valid": True,
        "clearLufsI": clear_wav.get("lufsI"),
        "weatherLufsI": weather_wav.get("lufsI"),
        "deltaLufsI": d_lufs,
        "deltaTail18RmsDb": d_tail_rms,
        "deltaQuietTailRmsDb": d_quiet_rms,
        "deltaTailHi2kRmsDb": d_hi2k_rms,
        "deltaTailHi2kRelDb": d_hi2k_rel,
        "deltaQuietTailHi2kRmsDb": d_quiet_hi2k_rms,
        "deltaQuietTailHi2kRelDb": d_quiet_hi2k_rel,
        "deltaTailCentroidHz": d_cent,
        "deltaQuietTailCentroidHz": d_quiet_cent,
        "audibleShift": audible,
    }


def evaluate_luma_balance(vs_clear: dict[str, Any] | None, k1m: dict[str, Any] | None = None) -> dict[str, Any]:
    """Check dBrdY vs dSurY figure-ground balance so weather never darkens the 3D board 2x+ more than surround."""
    if not vs_clear:
        return {}
    d_brd = float(vs_clear.get("deltaPlayfieldLuma", 0.0))
    d_sur = float(vs_clear.get("deltaSurroundLuma", 0.0))
    brd_dark = max(0.0, -d_brd)
    sur_dark = max(0.0, -d_sur)
    if sur_dark >= 0.5:
        ratio = round(brd_dark / sur_dark, 2)
    elif brd_dark >= 0.5:
        ratio = round(brd_dark / 0.5, 2)
    else:
        ratio = 1.0
    inverted = bool(brd_dark > 5.0 and brd_dark > sur_dark * 1.5)
    excessive_drop = bool(d_brd < -7.5)
    return {
        "dBrdY": round(d_brd, 3),
        "dSurY": round(d_sur, 3),
        "mapY": (k1m or {}).get("mapY"),
        "boardDarken": round(brd_dark, 3),
        "surroundDarken": round(sur_dark, 3),
        "boardOverSurroundDarkenRatio": ratio,
        "invertedDarkening": inverted,
        "excessiveBoardDrop": excessive_drop,
        "pass": (not inverted) and (not excessive_drop),
    }


def check_luma_balance_bugs(luma_balance: dict[str, Any], prefix: str) -> list[dict[str, Any]]:
    bugs: list[dict[str, Any]] = []
    if not luma_balance:
        return bugs
    d_brd = float(luma_balance.get("dBrdY", 0.0))
    d_sur = float(luma_balance.get("dSurY", 0.0))
    brd_dark = float(luma_balance.get("boardDarken", 0.0))
    sur_dark = float(luma_balance.get("surroundDarken", 0.0))
    ratio = luma_balance.get("boardOverSurroundDarkenRatio")
    if d_brd < -8.0:
        bugs.append({
            "sev": "P1",
            "cat": "visual.luma_balance",
            "msg": f"{prefix}: excessive playfield darkening dBrdY={d_brd:+.2f} < -8.0 (dSurY={d_sur:+.2f}, ratio={ratio}x)",
        })
    elif brd_dark > 6.0 and brd_dark > sur_dark * 1.75:
        bugs.append({
            "sev": "P1",
            "cat": "visual.luma_balance",
            "msg": f"{prefix}: inverted board/surround darkening dBrdY={d_brd:+.2f} vs dSurY={d_sur:+.2f} (ratio={ratio}x)",
        })
    elif luma_balance.get("invertedDarkening"):
        bugs.append({
            "sev": "P2",
            "cat": "visual.luma_balance",
            "msg": f"{prefix}: mild board/surround darkening imbalance dBrdY={d_brd:+.2f} vs dSurY={d_sur:+.2f} (ratio={ratio}x)",
        })
    return bugs


def scan_weather_engine_log(log_path: Path) -> dict[str, Any]:
    errors: list[str] = []
    warnings: list[str] = []
    if not log_path.is_file():
        return {"logFound": False, "errorCount": 1, "warningCount": 0, "errors": ["ENGINE_LOG_MISSING"], "warnings": []}
    for line in log_path.read_text(encoding="utf-8", errors="replace").splitlines():
        if any(b in line for b in FULL_QA.BENIGN_LOG_PATTERNS):
            continue
        is_err = ": Error:" in line or "Fatal error" in line or "Ensure condition failed" in line
        is_warn = ": Warning:" in line
        if not (is_err or is_warn):
            continue
        watched = any(c in line for c in WEATHER_LOG_WATCH_CATS)
        if is_err:
            if len(errors) < 30:
                errors.append(line.strip()[:260])
        elif is_warn and watched:
            if len(warnings) < 30:
                warnings.append(line.strip()[:260])
    return {
        "logFound": True,
        "errorCount": len(errors),
        "warningCount": len(warnings),
        "errors": errors,
        "warnings": warnings,
    }


def extract_weather_state(resp: dict[str, Any]) -> dict[str, Any]:
    """Normalize weather info from LiveTune done-<seq>.json (weather / state / audioqa)."""
    state = resp.get("state") if isinstance(resp.get("state"), dict) else {}
    weather = (
        resp.get("weather")
        if isinstance(resp.get("weather"), dict)
        else (state.get("weather") if isinstance(state.get("weather"), dict) else {})
    )
    merged: dict[str, Any] = {}
    merged.update(weather)
    for k in (
        "map",
        "preset",
        "enclosure",
        "active",
        "intensity",
        "flash",
        "wetness",
        "reducedMotion",
        "frozen",
        "muffled",
        "lpfCutoffHz",
        "allowCanopy",
        "emitters",
        "canopyEmitters",
        "liveParticles",
        "source",
        "summary",
        "audioBeds",
        "weatherPreset",
        "weatherEnclosure",
        "weatherMuffled",
        "weatherLpfHz",
        "weatherBedsExpected",
        "weatherBedsLoaded",
        "weatherBedsPlaying",
        "weatherBedsMissing",
    ):
        if k in resp and k not in merged:
            merged[k] = resp[k]
        elif k in state and k not in merged:
            merged[k] = state[k]
    return merged


def parse_weather_trace_lines(trace_path: Path) -> list[dict[str, str]]:
    """Extract all ARTPREVIEW weather ... lines from session trace log."""
    rows: list[dict[str, str]] = []
    if not trace_path.is_file():
        return rows
    for ln in trace_path.read_text(encoding="utf-8", errors="replace").splitlines():
        if "ARTPREVIEW weather " in ln or "WEATHER " in ln:
            kv = dict(re.findall(r"([A-Za-z0-9_]+)=([^\s]+)", ln))
            if kv:
                kv["_raw"] = ln.strip()[:260]
                rows.append(kv)
    return rows


def check_k1_readability_bugs(k1m: dict[str, Any], prefix: str) -> list[dict[str, Any]]:
    bugs: list[dict[str, Any]] = []
    if not k1m:
        bugs.append({"sev": "P0", "cat": "visual.metrics", "msg": f"{prefix}: K1 metrics missing"})
        return bugs
    if float(k1m.get("minAdjZoneDE76", 99.0)) < 23.0:
        bugs.append({
            "sev": "P0",
            "cat": "visual.readability",
            "msg": f"{prefix}: minAdjZoneDE76={k1m['minAdjZoneDE76']} < 23.0 ({k1m.get('minAdjZonePair')})",
        })
    if float(k1m.get("surroundOverMap", 0.0)) > 0.78:
        bugs.append({
            "sev": "P1",
            "cat": "visual.lighting",
            "msg": f"{prefix}: sur/map={k1m['surroundOverMap']} > 0.78",
        })
    if float(k1m.get("mapClipPct", 0.0)) > 0.5:
        bugs.append({
            "sev": "P1",
            "cat": "visual.exposure",
            "msg": f"{prefix}: mapClipPct={k1m['mapClipPct']}% > 0.5%",
        })
    if not k1m.get("ringDLPass", True):
        bugs.append({
            "sev": "P1",
            "cat": "visual.readability",
            "msg": f"{prefix}: ringDL50={k1m.get('ringDL50')} FAIL",
        })
    return bugs


def summarize_k1(k1m: dict[str, Any]) -> dict[str, Any]:
    return {
        k: k1m.get(k)
        for k in (
            "mapY",
            "surroundOverMap",
            "minAdjZoneDE76",
            "minAdjZonePair",
            "ringDL50",
            "ringDLPass",
            "mapClipPct",
            "figLocalContrast",
        )
    }


def launch_ue_session(
    slug: str,
    fixture_path: Path,
    session_dir: Path,
    uproject: Path,
    trace_path: Path,
    log_path: Path,
    warmup: float,
) -> subprocess.Popen:
    args = [
        str(LIVE.UE_EDITOR),
        str(uproject),
        "/Game/S08/S08Arena?game=/Script/Unmatched.S08FlowGameMode",
        "-game",
        "-windowed",
        "-resx=1920",
        "-resy=1080",
        "-ForceRes",
        "-RenderOffScreen",
        "-nosplash",
        "-unattended",
        "-ArtPreview",
        "-ArtPreviewDiorama",
        "-ArtPreviewHeroesV2",
        "-Bench",
        "-EnvFxLive",
        f"-BenchFixture={fixture_path.resolve()}",
        f"-ArtLiveTune={session_dir}",
        f"-ArtLiveTuneWarmup={warmup:g}",
        f"-BenchOut={session_dir}",
        "-BenchViews=K1",
        f"-BenchWarmup={warmup:g}",
        "-BenchSettle=1",
        "-BenchMeasure=0.1",
        "-BenchNoProfileGPU",
        "-BenchFps=60",
        "-S08RenderPreset=High",
        f"-S08Trace={trace_path}",
        f"-abslog={log_path}",
        "-ExecCmds=DisableAllScreenMessages",
    ]
    proc = subprocess.Popen(
        args,
        cwd=str(LIVE.UE_EDITOR.parent),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=LIVE.NO_WINDOW,
    )
    ready = session_dir / "ready.json"
    tw = time.time()
    while not ready.exists():
        if proc.poll() is not None:
            raise RuntimeError(f"UE5 exited before ready.json for {slug} (code={proc.returncode}); log={log_path}")
        if time.time() - tw > 180.0:
            raise TimeoutError(f"UE5 ready.json timeout for {slug}")
        time.sleep(0.25)
    return proc


def send_weather_cmd(
    session_dir: Path,
    proc: subprocess.Popen,
    seq: int,
    preset: str,
    intensity: float = 1.0,
    flash: float = 0.0,
    reduced_motion: int = 0,
    instant: bool = True,
) -> dict[str, Any]:
    return LIVE._send_cmd(
        session_dir,
        proc,
        seq,
        {
            "action": "weather",
            "preset": preset,
            "intensity": intensity,
            "flash": flash,
            "reducedMotion": reduced_motion,
            "instant": instant,
        },
        timeout=60.0,
    )


def capture_k1_frames(
    session_dir: Path,
    proc: subprocess.Popen,
    seq: int,
    out_parent: Path,
    count: int = 3,
    first_settle: float = 1.2,
    step_settle: float = 0.55,
) -> tuple[int, list[Path]]:
    paths: list[Path] = []
    for i in range(count):
        fdir = out_parent / f"f{i:02d}"
        fdir.mkdir(parents=True, exist_ok=True)
        res = LIVE._send_cmd(
            session_dir,
            proc,
            seq,
            {
                "action": "shot",
                "views": "K1",
                "out": str(fdir.resolve()).replace("\\", "/"),
                "clock": "free",
                "fresh": False,
                "settle": first_settle if i == 0 else step_settle,
                "measure": 0.0,
                "post": 0.0,
            },
            timeout=120.0,
        )
        seq += 1
        if not res.get("ok"):
            raise RuntimeError(f"K1 shot failed: {res.get('errors')}")
        paths.append(fdir / "bench-K1-1920x1080.png")
    return seq, paths


def query_weather_state(
    session_dir: Path,
    proc: subprocess.Popen,
    seq: int,
    base_state: dict[str, Any] | None = None,
) -> tuple[int, dict[str, Any]]:
    """Query post-settle LiveTune state so liveParticles/emitters reflect steady-state rendered frames."""
    resp = LIVE._send_cmd(session_dir, proc, seq, {"action": "state"}, timeout=30.0)
    seq += 1
    post = extract_weather_state(resp)
    merged = dict(base_state or {})
    if base_state and "liveParticles" in base_state and "liveParticles" in post:
        if base_state["liveParticles"] != post["liveParticles"]:
            merged["cmdLiveParticles"] = base_state["liveParticles"]
    merged.update(post)
    return seq, merged


def _resolve_preset_vfx_layers(
    preset: str,
    map_cfg: dict[str, Any] | None,
    weather_profiles: dict[str, Any] | None,
) -> list[dict[str, Any]]:
    if not weather_profiles:
        return []
    cfg = None
    if preset == "anomaly" and map_cfg:
        anom = str(map_cfg.get("anomalyVariant") or map_cfg.get("anomaly") or "")
        cfg = (weather_profiles.get("anomalies") or {}).get(anom)
    else:
        cfg = (weather_profiles.get("presets") or {}).get(preset)
    if not isinstance(cfg, dict):
        return []
    return [layer for layer in (cfg.get("vfx") or []) if isinstance(layer, dict)]


def _preset_has_underground_safe_vfx(
    preset: str,
    map_cfg: dict[str, Any] | None,
    weather_profiles: dict[str, Any] | None,
) -> bool:
    for layer in _resolve_preset_vfx_layers(preset, map_cfg, weather_profiles):
        if layer.get("undergroundSafe") or layer.get("bUndergroundSafe"):
            return True
    return False


def _preset_has_indoor_window_safe_vfx(
    preset: str,
    map_cfg: dict[str, Any] | None,
    weather_profiles: dict[str, Any] | None,
) -> bool:
    for layer in _resolve_preset_vfx_layers(preset, map_cfg, weather_profiles):
        if layer.get("indoorWindowSafe") or layer.get("bIndoorWindowSafe"):
            return True
    return False


def verify_enclosure_invariants(
    enclosure: str,
    preset: str,
    w_state: dict[str, Any],
    prefix: str,
    map_cfg: dict[str, Any] | None = None,
    weather_profiles: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    bugs: list[dict[str, Any]] = []
    if preset == "clear":
        return bugs
    canopy = w_state.get("canopyEmitters")
    emitters = w_state.get("emitters")
    allow_canopy = w_state.get("allowCanopy")
    cfg_allow_canopy = (map_cfg or {}).get("allowBoardCanopy")
    if enclosure in ("indoor_windowed", "underground") or cfg_allow_canopy is False or allow_canopy is False:
        if canopy is not None and int(canopy) > 0:
            bugs.append({
                "sev": "P0",
                "cat": "weather.enclosure",
                "msg": f"{prefix}: enclosure={enclosure} (allowBoardCanopy={cfg_allow_canopy}) MUST have canopyEmitters=0, got {canopy}",
            })
    if enclosure in ("indoor_windowed", "underground"):
        if allow_canopy is True:
            bugs.append({
                "sev": "P0",
                "cat": "weather.enclosure",
                "msg": f"{prefix}: enclosure={enclosure} MUST have allowCanopy=False",
            })
        lpf_en = w_state.get("muffled", w_state.get("weatherMuffled"))
        lpf_hz = w_state.get("lpfCutoffHz", w_state.get("weatherLpfHz"))
        lpf_max = 2600.0 if enclosure == "indoor_windowed" else 1800.0
        if lpf_en is not True:
            bugs.append({
                "sev": "P0",
                "cat": "weather.lpf",
                "msg": f"{prefix}: enclosure={enclosure} MUST enable audio LPF (muffled={lpf_en})",
            })
        if lpf_hz is None or float(lpf_hz) <= 100.0 or float(lpf_hz) > lpf_max:
            bugs.append({
                "sev": "P1",
                "cat": "weather.lpf",
                "msg": f"{prefix}: enclosure={enclosure} lpfCutoffHz={lpf_hz} outside (100, {lpf_max:g}] Hz",
            })
    elif enclosure == "semi_open":
        semi_rule = ((weather_profiles or {}).get("enclosureRules") or {}).get("semi_open") or {}
        expect_lpf = (map_cfg or {}).get("lpfEnabled", semi_rule.get("lpfEnabled", False))
        if expect_lpf:
            lpf_en = w_state.get("muffled", w_state.get("weatherMuffled"))
            lpf_hz = w_state.get("lpfCutoffHz", w_state.get("weatherLpfHz"))
            if lpf_en is not True:
                bugs.append({
                    "sev": "P1",
                    "cat": "weather.lpf",
                    "msg": f"{prefix}: semi_open expected LPF enabled (muffled={lpf_en})",
                })
            elif lpf_hz is None or float(lpf_hz) <= 100.0 or float(lpf_hz) > 5000.0:
                bugs.append({
                    "sev": "P1",
                    "cat": "weather.lpf",
                    "msg": f"{prefix}: semi_open lpfCutoffHz={lpf_hz} outside (100, 5000] Hz",
                })

    if enclosure in ("outdoor", "semi_open"):
        if emitters is not None and int(emitters) <= 0:
            bugs.append({
                "sev": "P1",
                "cat": "weather.vfx",
                "msg": f"{prefix}: enclosure={enclosure} active preset '{preset}' spawned 0 weather emitters",
            })
        lp = w_state.get("liveParticles")
        if lp is not None and int(lp) <= 0:
            bugs.append({
                "sev": "P0",
                "cat": "weather.vfx",
                "msg": f"{prefix}: enclosure={enclosure} active preset '{preset}' has 0 liveParticles (Niagara culled!)",
            })
    elif enclosure == "indoor_windowed":
        expects_window_vfx = (
            preset in ("light_rain", "thunderstorm", "snowfall", "blizzard")
            or _preset_has_indoor_window_safe_vfx(preset, map_cfg, weather_profiles)
        )
        if expects_window_vfx:
            if emitters is not None and int(emitters) <= 0:
                bugs.append({
                    "sev": "P1",
                    "cat": "weather.vfx",
                    "msg": f"{prefix}: indoor_windowed '{preset}' spawned 0 window-slot emitters",
                })
            lp = w_state.get("liveParticles")
            if lp is not None and int(lp) <= 0:
                bugs.append({
                    "sev": "P0",
                    "cat": "weather.vfx",
                    "msg": f"{prefix}: indoor_windowed '{preset}' has 0 liveParticles in window slots",
                })
        elif emitters is not None and int(emitters) > 0:
            lp = w_state.get("liveParticles")
            if lp is not None and int(lp) <= 0:
                bugs.append({
                    "sev": "P0",
                    "cat": "weather.vfx",
                    "msg": f"{prefix}: indoor_windowed '{preset}' spawned {emitters} emitters but 0 liveParticles",
                })
    elif enclosure == "underground":
        has_ug_vfx = _preset_has_underground_safe_vfx(preset, map_cfg, weather_profiles)
        if has_ug_vfx:
            if emitters is not None and int(emitters) <= 0:
                bugs.append({
                    "sev": "P1",
                    "cat": "weather.vfx",
                    "msg": f"{prefix}: underground '{preset}' has undergroundSafe VFX configured but spawned 0 emitters",
                })
            lp = w_state.get("liveParticles")
            if lp is not None and int(lp) <= 0:
                bugs.append({
                    "sev": "P0",
                    "cat": "weather.vfx",
                    "msg": f"{prefix}: underground '{preset}' has 0 liveParticles for undergroundSafe VFX",
                })
        elif emitters is not None and int(emitters) > 0:
            lp = w_state.get("liveParticles")
            if lp is not None and int(lp) <= 0:
                bugs.append({
                    "sev": "P0",
                    "cat": "weather.vfx",
                    "msg": f"{prefix}: underground '{preset}' spawned {emitters} emitters but 0 liveParticles",
                })
    return bugs


def verify_weather_audioqa(
    enclosure: str,
    audio_done: dict[str, Any],
    prefix: str,
) -> list[dict[str, Any]]:
    bugs: list[dict[str, Any]] = []
    if not audio_done.get("ok"):
        for e in (audio_done.get("errors") or ["audioqa_failed"]):
            bugs.append({"sev": "P0", "cat": "audio.runtime", "msg": f"{prefix}: {e}"})
    exp = int(audio_done.get("weatherBedsExpected", 0))
    loaded = int(audio_done.get("weatherBedsLoaded", 0))
    playing = int(audio_done.get("weatherBedsPlaying", 0))
    missing = int(audio_done.get("weatherBedsMissing", 0))
    if missing > 0:
        bugs.append({"sev": "P0", "cat": "audio.weather_beds", "msg": f"{prefix}: weatherBedsMissing={missing}"})
    if loaded != exp or playing != exp:
        bugs.append({
            "sev": "P0",
            "cat": "audio.weather_beds",
            "msg": f"{prefix}: weatherBeds loaded={loaded} playing={playing} != expected={exp}",
        })
    if enclosure in ("indoor_windowed", "underground") and exp > 0:
        if not audio_done.get("weatherMuffled"):
            bugs.append({"sev": "P0", "cat": "audio.weather_lpf", "msg": f"{prefix}: audioqa weatherMuffled=False on {enclosure}"})
        lpf_hz = float(audio_done.get("weatherLpfHz", 0.0))
        lpf_max = 2600.0 if enclosure == "indoor_windowed" else 1800.0
        if lpf_hz <= 100.0 or lpf_hz > lpf_max:
            bugs.append({"sev": "P1", "cat": "audio.weather_lpf", "msg": f"{prefix}: audioqa weatherLpfHz={lpf_hz} outside (100, {lpf_max:g}] on {enclosure}"})
    return bugs


def run_deep_map(
    plan: dict[str, Any],
    out_root: Path,
    fixtures_dir: Path,
    uproject: Path,
    weather_profiles: dict[str, Any],
    profs_index: dict[str, dict[str, Any]],
    warmup: float,
) -> dict[str, Any]:
    slug = plan["slug"]
    map_cfg = weather_profiles["maps"][slug]
    enclosure = str(map_cfg.get("enclosure") or "outdoor")
    out_dir = out_root / "deep" / slug
    out_dir.mkdir(parents=True, exist_ok=True)

    canon = R.CANONICAL_FIXTURES.get(slug)
    fixture_path = canon if (canon and canon.is_file()) else R.build_bench_fixture_for_map(slug, fixtures_dir / f"{slug}.json")

    session_dir = Path(tempfile.mkdtemp(prefix=f"unmatched-wqa-deep-{slug}-"))
    trace_path = session_dir / "session.trace.log"
    log_path = (out_dir / "ue5-engine.log").resolve()
    wav_path = (out_dir / "ue5-weather-audio-mix.wav").resolve()

    wait_for_ue_cmd_lock(f"deep weather qa {slug}")
    LIVE._assert_no_conflicting_ue(f"before deep weather qa {slug}")
    R.acquire_gpu_lock(f"deep weather qa {slug}")
    t0 = time.time()
    proc = None
    bugs: list[dict[str, Any]] = []
    try:
        proc = launch_ue_session(slug, fixture_path, session_dir, uproject, trace_path, log_path, warmup)
        seq = 1

        # 0. Verify -Bench starts cleanly in `clear` when -S08Weather= is not passed
        init_resp = LIVE._send_cmd(session_dir, proc, seq, {"action": "state"}, timeout=30.0)
        seq += 1
        init_weather = extract_weather_state(init_resp)
        init_preset = str(init_weather.get("preset") or init_weather.get("weatherPreset") or "")
        bench_default_clear_ok = (init_preset.lower() in ("clear", "off", ""))
        if init_preset and init_preset.lower() != "clear":
            bugs.append({
                "sev": "P0",
                "cat": "weather.bench_default",
                "msg": f"-Bench without -S08Weather= started with preset='{init_preset}', expected 'clear'",
            })

        # 1. Capture each preset in plan["presets"]
        preset_results: dict[str, Any] = {}
        clear_png: Path | None = None
        prof_entry = profs_index[slug]

        for preset in plan["presets"]:
            w_resp = send_weather_cmd(session_dir, proc, seq, preset=preset, intensity=1.0, flash=0.0, reduced_motion=0)
            seq += 1
            if not w_resp.get("ok"):
                bugs.append({"sev": "P0", "cat": "weather.livetune", "msg": f"{preset}: weather cmd failed: {w_resp.get('errors')}"})
            w_state = extract_weather_state(w_resp)

            n_frames = 1 if preset == "clear" else 3
            seq, fpaths = capture_k1_frames(
                session_dir, proc, seq, session_dir / f"preset_{preset}",
                count=n_frames, first_settle=1.6 if preset != "clear" else 0.9, step_settle=0.55,
            )
            if preset != "clear":
                seq, w_state = query_weather_state(session_dir, proc, seq, w_state)
            bugs.extend(verify_enclosure_invariants(enclosure, preset, w_state, f"deep:{slug}:{preset}", map_cfg, weather_profiles))
            if preset == "clear":
                clear_png = fpaths[0]

            # Save full-res 1920x1080 K1 JPG
            k1_jpg = out_dir / f"k1-{preset}-1920x1080.jpg"
            Image.open(fpaths[0]).convert("RGB").save(k1_jpg, format="JPEG", quality=92)

            # Readability metrics
            shot_meta = R.parse_trace_summary(trace_path)
            k1_shot = (shot_meta.get("shots") or {}).get("K1") or {}
            k1m = R.measure_board_view(slug, fpaths[0], k1_shot, prof_entry) if k1_shot.get("cam") else {}
            bugs.extend(check_k1_readability_bugs(k1m, f"deep:{slug}:{preset}"))

            # Diff vs clear + luma balance + temporal motion
            vs_clear = None
            luma_balance: dict[str, Any] = {}
            if clear_png is not None and preset != "clear":
                vs_clear = analyze_frame_pair_diff(
                    slug,
                    clear_png,
                    fpaths[0],
                    out_jpg=out_dir / f"diff-clear-vs-{preset}-960x540.jpg",
                    title=f"{slug} clear vs {preset} ({enclosure}) lp={w_state.get('liveParticles')}",
                )
                luma_balance = evaluate_luma_balance(vs_clear, k1m)
                bugs.extend(check_luma_balance_bugs(luma_balance, f"deep:{slug}:{preset}"))
                # Weather must actually change the rendered frame (grading, fog, or VFX)
                if vs_clear["surroundMeanDiff"] < 0.25 and vs_clear["surroundMaxDiff"] < 4.0:
                    bugs.append({
                        "sev": "P1",
                        "cat": "weather.visibility",
                        "msg": f"{preset}: negligible visual difference vs clear (surMean={vs_clear['surroundMeanDiff']}, surMax={vs_clear['surroundMaxDiff']})",
                    })

            motion = None
            if len(fpaths) >= 2:
                motion = analyze_temporal_motion(
                    slug,
                    fpaths,
                    out_jpg=out_dir / f"motion-{preset}-960x540.jpg",
                    title=f"{slug} {preset} LIVE ({enclosure}) lp={w_state.get('liveParticles')}",
                )
                if enclosure in ("indoor_windowed", "underground") and motion["playfieldMovingPctGe8"] > 1.5:
                    bugs.append({
                        "sev": "P1",
                        "cat": "weather.enclosure_leak",
                        "msg": f"{preset}: high playfield motion ({motion['playfieldMovingPctGe8']}%) on {enclosure} map",
                    })

            preset_results[preset] = {
                "state": w_state,
                "k1Metrics": summarize_k1(k1m),
                "vsClear": vs_clear,
                "lumaBalance": luma_balance,
                "motion": motion,
                "k1Jpg": k1_jpg.name,
            }

        # 2. Photosensitivity & Lightning Flash Audit (ReducedMotion=0 vs ReducedMotion=1)
        flash_preset = plan["flashPreset"]
        flash_on_resp = send_weather_cmd(session_dir, proc, seq, preset=flash_preset, intensity=1.0, flash=0.30, reduced_motion=0)
        seq += 1
        flash_on_state = extract_weather_state(flash_on_resp)
        seq, flash_on_frames = capture_k1_frames(
            session_dir, proc, seq, session_dir / "flash_rm0", count=1, first_settle=0.45
        )
        flash_on_val = flash_on_state.get("flash", flash_on_state.get("weatherFlash"))
        if enclosure == "underground" and flash_on_val is not None and float(flash_on_val) > 1e-4:
            bugs.append({
                "sev": "P0",
                "cat": "weather.enclosure_flash",
                "msg": f"underground map allowed flash={flash_on_val} > 0",
            })

        # ReducedMotion=1 with flash=0.0 baseline
        rm_base_resp = send_weather_cmd(session_dir, proc, seq, preset=flash_preset, intensity=1.0, flash=0.0, reduced_motion=1)
        seq += 1
        seq, rm_base_frames = capture_k1_frames(
            session_dir, proc, seq, session_dir / "rm1_base", count=1, first_settle=0.6
        )

        # ReducedMotion=1 requesting flash=0.30 -> MUST clamp flash strictly to 0.0!
        rm_flash_resp = send_weather_cmd(session_dir, proc, seq, preset=flash_preset, intensity=1.0, flash=0.30, reduced_motion=1)
        seq += 1
        rm_flash_state = extract_weather_state(rm_flash_resp)
        seq, rm_flash_frames = capture_k1_frames(
            session_dir, proc, seq, session_dir / "rm1_flash", count=1, first_settle=0.45
        )
        rm_reported_flash = rm_flash_state.get("flash", rm_flash_state.get("weatherFlash"))
        rm_diff = analyze_frame_pair_diff(slug, rm_base_frames[0], rm_flash_frames[0])

        if rm_reported_flash is not None and float(rm_reported_flash) > 1e-4:
            bugs.append({
                "sev": "P0",
                "cat": "weather.reduced_motion",
                "msg": f"ReducedMotion=1 MUST force flash==0, got {rm_reported_flash}",
            })
        if abs(rm_diff["deltaSurroundLuma"]) > 3.5 or abs(rm_diff["deltaPlayfieldLuma"]) > 2.5:
            bugs.append({
                "sev": "P0",
                "cat": "weather.reduced_motion",
                "msg": f"ReducedMotion=1 visual flash detected (dSurY={rm_diff['deltaSurroundLuma']}, dBrdY={rm_diff['deltaPlayfieldLuma']})",
            })

        # Check flash pulse readability when outdoor/semi_open
        flash_on_k1m = {}
        if enclosure in ("outdoor", "semi_open"):
            shot_meta_fl = R.parse_trace_summary(trace_path)
            k1_shot_fl = (shot_meta_fl.get("shots") or {}).get("K1") or {}
            if k1_shot_fl.get("cam"):
                flash_on_k1m = R.measure_board_view(slug, flash_on_frames[0], k1_shot_fl, prof_entry)
                if float(flash_on_k1m.get("mapClipPct", 0.0)) > 1.0:
                    bugs.append({
                        "sev": "P1",
                        "cat": "weather.flash_exposure",
                        "msg": f"Lightning flash clipped board (mapClipPct={flash_on_k1m['mapClipPct']}% > 1.0%)",
                    })

        # 3. Restore active weather preset (ReducedMotion=0, flash=0.0) and run real UE 5.9 audioqa WAV recording!
        audio_preset = plan["audioPreset"]
        audio_w_resp = send_weather_cmd(session_dir, proc, seq, preset=audio_preset, intensity=1.0, flash=0.0, reduced_motion=0)
        seq += 1
        audio_done = LIVE._send_cmd(
            session_dir,
            proc,
            seq,
            {
                "action": "audioqa",
                "out": str(wav_path.resolve()).replace("\\", "/"),
                "duration": 4.0,
            },
            timeout=60.0,
        )
        seq += 1

        try:
            LIVE._send_cmd(session_dir, proc, seq, {"action": "quit"}, timeout=15.0)
        except Exception:
            pass
        try:
            proc.wait(timeout=15.0)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=5.0)

        shutil.copy2(trace_path, out_dir / "deep.trace.log")
        weather_trace = parse_weather_trace_lines(out_dir / "deep.trace.log")
        wav_audit = analyze_weather_wav(wav_path)
        baseline_wav = CLEAN_AUDIO_BASELINE_DIR / slug / "ue5-audio-mix.wav"
        baseline_wav_audit = analyze_weather_wav(baseline_wav) if baseline_wav.is_file() else {"exists": False}
        audio_clear_vs_weather = compare_clear_vs_weather_wav(baseline_wav_audit, wav_audit)
        log_audit = scan_weather_engine_log(log_path)

        bugs.extend(verify_weather_audioqa(enclosure, audio_done, f"deep:{slug}:{audio_preset}"))
        for wiss in wav_audit.get("issues", []):
            sev = "P0" if any(k in wiss for k in ("SILENT", "MISSING", "CLIP", "NON_FINITE", "TRUE_PEAK")) else "P1"
            bugs.append({"sev": sev, "cat": "audio.weather_mix", "msg": wiss})
        if log_audit.get("errorCount", 0) > 0:
            bugs.append({
                "sev": "P0",
                "cat": "engine.log",
                "msg": f"{log_audit['errorCount']} UE5 log errors: {log_audit['errors'][0]}",
            })
        if log_audit.get("warningCount", 0) > 0:
            bugs.append({
                "sev": "P1",
                "cat": "engine.log",
                "msg": f"{log_audit['warningCount']} UE5 watched log warnings: {log_audit['warnings'][0]}",
            })

        secs = round(time.time() - t0, 1)
        rec = {
            "slug": slug,
            "tag": plan["tag"],
            "enclosure": enclosure,
            "seconds": secs,
            "pass": not any(b["sev"] in ("P0", "P1") for b in bugs),
            "p0p1Count": sum(1 for b in bugs if b["sev"] in ("P0", "P1")),
            "bugCount": len(bugs),
            "bugs": bugs,
            "benchDefaultClearOk": bench_default_clear_ok,
            "initialWeatherState": init_weather,
            "presets": preset_results,
            "photosensitivity": {
                "flashPreset": flash_preset,
                "rm0State": flash_on_state,
                "rm0FlashK1": summarize_k1(flash_on_k1m) if flash_on_k1m else {},
                "rm1State": rm_flash_state,
                "rm1BaseState": extract_weather_state(rm_base_resp),
                "rm1PixelDelta": rm_diff,
            },
            "audioPreset": audio_preset,
            "audioWeatherState": extract_weather_state(audio_w_resp),
            "audioRuntime": audio_done,
            "audioWav": wav_audit,
            "audioClearVsWeather": audio_clear_vs_weather,
            "weatherTraceLines": weather_trace[-12:],
            "engineLog": log_audit,
        }
        (out_dir / "deep-weather-report.json").write_text(
            json.dumps(rec, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
        )
        return rec
    finally:
        if proc is not None and proc.poll() is None:
            proc.kill()
            proc.wait(timeout=5.0)
        R.release_gpu_lock()
        shutil.rmtree(session_dir, ignore_errors=True)


def run_all29_one_map(
    slug: str,
    out_root: Path,
    fixtures_dir: Path,
    uproject: Path,
    weather_profiles: dict[str, Any],
    profs_index: dict[str, dict[str, Any]],
    warmup: float,
) -> dict[str, Any]:
    map_cfg = weather_profiles["maps"][slug]
    enclosure = str(map_cfg.get("enclosure") or "outdoor")
    default_preset = str(map_cfg.get("defaultPreset") or "clear")
    active_preset = pick_active_preset(map_cfg)
    out_dir = out_root / "maps" / slug
    out_dir.mkdir(parents=True, exist_ok=True)

    canon = R.CANONICAL_FIXTURES.get(slug)
    fixture_path = canon if (canon and canon.is_file()) else R.build_bench_fixture_for_map(slug, fixtures_dir / f"{slug}.json")

    session_dir = Path(tempfile.mkdtemp(prefix=f"unmatched-wqa29-{slug}-"))
    trace_path = session_dir / "session.trace.log"
    log_path = (out_dir / "ue5-engine.log").resolve()
    wav_path = (out_dir / "ue5-weather-audio-mix.wav").resolve()

    wait_for_ue_cmd_lock(f"all29 weather qa {slug}")
    LIVE._assert_no_conflicting_ue(f"before all29 weather qa {slug}")
    R.acquire_gpu_lock(f"all29 weather qa {slug}")
    t0 = time.time()
    proc = None
    bugs: list[dict[str, Any]] = []
    prof_entry = profs_index[slug]

    try:
        proc = launch_ue_session(slug, fixture_path, session_dir, uproject, trace_path, log_path, warmup)
        seq = 1

        # 0. Capture clear baseline frame when defaultPreset != clear so every map has dBrdY vs dSurY balance!
        clear_png: Path | None = None
        if default_preset != "clear":
            seq, clr_frames = capture_k1_frames(
                session_dir, proc, seq, session_dir / "clear_ref", count=1, first_settle=0.45
            )
            clear_png = clr_frames[0]

        # 1. Default preset verification
        def_resp = send_weather_cmd(session_dir, proc, seq, preset=default_preset, intensity=1.0, flash=0.0, reduced_motion=0)
        seq += 1
        if not def_resp.get("ok"):
            bugs.append({"sev": "P0", "cat": "weather.livetune", "msg": f"default {default_preset} failed: {def_resp.get('errors')}"})
        def_state = extract_weather_state(def_resp)

        def_count = 3 if active_preset == default_preset else 1
        seq, def_frames = capture_k1_frames(
            session_dir,
            proc,
            seq,
            session_dir / "default_frames",
            count=def_count,
            first_settle=1.6 if default_preset != "clear" else 0.8,
            step_settle=0.55,
        )
        if default_preset != "clear":
            seq, def_state = query_weather_state(session_dir, proc, seq, def_state)
        else:
            clear_png = def_frames[0]
        bugs.extend(verify_enclosure_invariants(enclosure, default_preset, def_state, f"all29:{slug}:{default_preset}", map_cfg, weather_profiles))

        def_jpg = out_dir / "bench-K1-weather-1920x1080.jpg"
        Image.open(def_frames[0]).convert("RGB").save(def_jpg, format="JPEG", quality=92)

        shot_meta = R.parse_trace_summary(trace_path)
        k1_shot = (shot_meta.get("shots") or {}).get("K1") or {}
        def_k1m = R.measure_board_view(slug, def_frames[0], k1_shot, prof_entry) if k1_shot.get("cam") else {}
        bugs.extend(check_k1_readability_bugs(def_k1m, f"all29:{slug}:default({default_preset})"))

        # 2. Active preset verification: ALWAYS capture weather-motion-diff-960x540.jpg on activePreset (NEVER clear!)
        active_k1m = def_k1m
        active_state = def_state
        def_motion: dict[str, Any] | None = None
        active_jpg = out_dir / "bench-K1-active-weather-1920x1080.jpg"
        active_frame0 = def_frames[0]

        if active_preset != default_preset:
            act_resp = send_weather_cmd(session_dir, proc, seq, preset=active_preset, intensity=1.0, flash=0.0, reduced_motion=0)
            seq += 1
            if not act_resp.get("ok"):
                bugs.append({"sev": "P0", "cat": "weather.livetune", "msg": f"active {active_preset} failed: {act_resp.get('errors')}"})
            active_state = extract_weather_state(act_resp)

            seq, act_frames = capture_k1_frames(
                session_dir, proc, seq, session_dir / "active_frames", count=3, first_settle=1.6, step_settle=0.55
            )
            seq, active_state = query_weather_state(session_dir, proc, seq, active_state)
            bugs.extend(verify_enclosure_invariants(enclosure, active_preset, active_state, f"all29:{slug}:{active_preset}", map_cfg, weather_profiles))

            active_frame0 = act_frames[0]
            Image.open(active_frame0).convert("RGB").save(active_jpg, format="JPEG", quality=92)
            shot_meta_act = R.parse_trace_summary(trace_path)
            k1_shot_act = (shot_meta_act.get("shots") or {}).get("K1") or {}
            active_k1m = R.measure_board_view(slug, active_frame0, k1_shot_act, prof_entry) if k1_shot_act.get("cam") else {}
            bugs.extend(check_k1_readability_bugs(active_k1m, f"all29:{slug}:active({active_preset})"))
            active_motion = analyze_temporal_motion(
                slug,
                act_frames,
                out_jpg=out_dir / "weather-motion-diff-960x540.jpg",
                title=f"{slug} [{active_preset} / {enclosure}] lp={active_state.get('liveParticles')}",
            )
        else:
            shutil.copy2(def_jpg, active_jpg)
            active_motion = analyze_temporal_motion(
                slug,
                def_frames,
                out_jpg=out_dir / "weather-motion-diff-960x540.jpg",
                title=f"{slug} [{active_preset} / {enclosure}] lp={active_state.get('liveParticles')}",
            )
            def_motion = active_motion

        if active_preset != "clear" and enclosure in ("indoor_windowed", "underground") and active_motion["playfieldMovingPctGe8"] > 1.5:
            bugs.append({
                "sev": "P1",
                "cat": "weather.enclosure_leak",
                "msg": f"{active_preset}: playfield motion {active_motion['playfieldMovingPctGe8']}% > 1.5% on {enclosure}",
            })

        # Clear vs activePreset diff + dBrdY vs dSurY balance check on ALL 29 maps
        active_vs_clear: dict[str, Any] | None = None
        active_luma_balance: dict[str, Any] = {}
        if clear_png is not None and active_preset != "clear":
            active_vs_clear = analyze_frame_pair_diff(slug, clear_png, active_frame0)
            active_luma_balance = evaluate_luma_balance(active_vs_clear, active_k1m)
            bugs.extend(check_luma_balance_bugs(active_luma_balance, f"all29:{slug}:active({active_preset})"))

        # 3. Live UE 5.9 Audio Mixer QA with active weather running
        audio_done = LIVE._send_cmd(
            session_dir,
            proc,
            seq,
            {
                "action": "audioqa",
                "out": str(wav_path.resolve()).replace("\\", "/"),
                "duration": 3.8,
            },
            timeout=60.0,
        )
        seq += 1

        # 4. Precipitation verification frame on every hasWater map whose activePreset isn't already rain!
        rain_check: dict[str, Any] | None = None
        rain_check_jpg = out_dir / "bench-K1-rain-check-1920x1080.jpg"
        rain_check_preset = pick_rain_check_preset(map_cfg, active_preset, weather_profiles)
        if rain_check_preset is not None:
            rc_resp = send_weather_cmd(
                session_dir, proc, seq, preset=rain_check_preset, intensity=1.0, flash=0.0, reduced_motion=0, instant=True
            )
            seq += 1
            if not rc_resp.get("ok"):
                bugs.append({"sev": "P0", "cat": "weather.livetune", "msg": f"rain-check {rain_check_preset} failed: {rc_resp.get('errors')}"})
            rc_state = extract_weather_state(rc_resp)
            seq, rc_frames = capture_k1_frames(
                session_dir, proc, seq, session_dir / "rain_check_frames", count=1, first_settle=1.6
            )
            seq, rc_state = query_weather_state(session_dir, proc, seq, rc_state)
            bugs.extend(verify_enclosure_invariants(enclosure, rain_check_preset, rc_state, f"all29:{slug}:rain_check({rain_check_preset})", map_cfg, weather_profiles))
            Image.open(rc_frames[0]).convert("RGB").save(rain_check_jpg, format="JPEG", quality=92)
            shot_meta_rc = R.parse_trace_summary(trace_path)
            k1_shot_rc = (shot_meta_rc.get("shots") or {}).get("K1") or {}
            rc_k1m = R.measure_board_view(slug, rc_frames[0], k1_shot_rc, prof_entry) if k1_shot_rc.get("cam") else {}
            bugs.extend(check_k1_readability_bugs(rc_k1m, f"all29:{slug}:rain_check({rain_check_preset})"))
            rain_check = {
                "preset": rain_check_preset,
                "jpg": rain_check_jpg.name,
                "coveredByActive": False,
                "state": rc_state,
                "k1Metrics": summarize_k1(rc_k1m),
            }
        else:
            if rain_check_jpg.is_file():
                rain_check_jpg.unlink()
            if map_cfg.get("hasWater") and (map_cfg.get("waterBounds") or []):
                rain_check = {
                    "preset": active_preset,
                    "jpg": active_jpg.name,
                    "coveredByActive": True,
                }

        try:
            LIVE._send_cmd(session_dir, proc, seq, {"action": "quit"}, timeout=15.0)
        except Exception:
            pass
        try:
            proc.wait(timeout=15.0)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=5.0)

        shutil.copy2(trace_path, out_dir / "live.trace.log")
        trace_info = DIO._parse_diorama_trace(out_dir / "live.trace.log")
        weather_trace = parse_weather_trace_lines(out_dir / "live.trace.log")
        wav_audit = analyze_weather_wav(wav_path)
        baseline_wav = CLEAN_AUDIO_BASELINE_DIR / slug / "ue5-audio-mix.wav"
        baseline_wav_audit = analyze_weather_wav(baseline_wav) if baseline_wav.is_file() else {"exists": False}
        audio_vs_baseline = compare_clear_vs_weather_wav(baseline_wav_audit, wav_audit)
        log_audit = scan_weather_engine_log(log_path)

        if int(trace_info.get("missingFx", 0)) > 0:
            bugs.append({"sev": "P0", "cat": "visual.vfx", "msg": f"missingFx={trace_info['missingFx']}"})
        if int(trace_info.get("userMissing", 0)) > 0:
            bugs.append({"sev": "P0", "cat": "visual.vfx", "msg": f"userMissing={trace_info['userMissing']}"})
        bugs.extend(verify_weather_audioqa(enclosure, audio_done, f"all29:{slug}:{active_preset}"))
        for wiss in wav_audit.get("issues", []):
            sev = "P0" if any(k in wiss for k in ("SILENT", "MISSING", "CLIP", "NON_FINITE", "TRUE_PEAK")) else "P1"
            bugs.append({"sev": sev, "cat": "audio.weather_mix", "msg": wiss})
        if log_audit.get("errorCount", 0) > 0:
            bugs.append({
                "sev": "P0",
                "cat": "engine.log",
                "msg": f"{log_audit['errorCount']} UE5 log errors: {log_audit['errors'][0]}",
            })
        if log_audit.get("warningCount", 0) > 0:
            bugs.append({
                "sev": "P1",
                "cat": "engine.log",
                "msg": f"{log_audit['warningCount']} UE5 watched log warnings: {log_audit['warnings'][0]}",
            })

        secs = round(time.time() - t0, 1)
        rec = {
            "slug": slug,
            "enclosure": enclosure,
            "hasWater": bool(map_cfg.get("hasWater")),
            "defaultPreset": default_preset,
            "activePreset": active_preset,
            "seconds": secs,
            "pass": not any(b["sev"] in ("P0", "P1") for b in bugs),
            "p0p1Count": sum(1 for b in bugs if b["sev"] in ("P0", "P1")),
            "bugCount": len(bugs),
            "bugs": bugs,
            "defaultState": def_state,
            "activeState": active_state,
            "defaultK1": summarize_k1(def_k1m),
            "activeK1": summarize_k1(active_k1m),
            "defaultMotion": def_motion,
            "activeMotion": active_motion,
            "activeVsClear": active_vs_clear,
            "activeLumaBalance": active_luma_balance,
            "rainCheck": rain_check,
            "audioRuntime": audio_done,
            "audioWav": wav_audit,
            "audioVsClearBaseline": audio_vs_baseline,
            "trace": trace_info,
            "weatherTraceLines": weather_trace[-8:],
            "engineLog": log_audit,
        }
        (out_dir / "weather-map-report.json").write_text(
            json.dumps(rec, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
        )
        return rec
    finally:
        if proc is not None and proc.poll() is None:
            proc.kill()
            proc.wait(timeout=5.0)
        R.release_gpu_lock()
        shutil.rmtree(session_dir, ignore_errors=True)


def build_weather_contact_sheet(
    maps_root: Path,
    slugs: list[str],
    results_by_slug: dict[str, Any],
    rel_file: str,
    dest_path: Path,
    preset_field: str = "defaultPreset",
    k1_field: str = "defaultK1",
    state_field: str | None = None,
) -> Path | None:
    tiles = []
    for s in slugs:
        p = maps_root / s / rel_file
        if not p.is_file():
            continue
        im = Image.open(p).convert("RGB").resize((640, 360), Image.Resampling.LANCZOS)
        rec = results_by_slug.get(s) or {}
        preset = rec.get(preset_field, "?")
        enc = rec.get("enclosure", "?")
        k1 = rec.get(k1_field) or {}
        lp_str = ""
        if state_field:
            st = rec.get(state_field) or {}
            if "liveParticles" in st:
                lp_str = f" lp={st['liveParticles']}"
        status = "PASS" if rec.get("pass") else "FAIL"
        col = (120, 255, 160) if status == "PASS" else (255, 95, 95)
        dr = ImageDraw.Draw(im)
        dr.rectangle([0, 0, 640, 22], fill=(8, 10, 16))
        dr.text(
            (6, 5),
            f"{s} | {preset} ({enc}) | dE={k1.get('minAdjZoneDE76')} sur={k1.get('surroundOverMap')}{lp_str} | {status}",
            fill=col,
        )
        tiles.append(im)
    if not tiles:
        return None
    cols = 5 if len(tiles) >= 10 else min(len(tiles), 2)
    tw, th = 640, 360
    rows = (len(tiles) + cols - 1) // cols
    canvas = Image.new("RGB", (cols * tw, rows * th), (8, 10, 14))
    for i, im in enumerate(tiles):
        canvas.paste(im, ((i % cols) * tw, (i // cols) * th))
    canvas.save(dest_path, format="JPEG", quality=88)
    return dest_path


def build_water_rain_check_sheet(
    maps_root: Path,
    slugs: list[str],
    results_by_slug: dict[str, Any],
    dest_path: Path,
) -> Path | None:
    """Build a dedicated contact sheet of every hasWater map under rain so NS_Weather_RainRipples is 100% auditable."""
    tiles = []
    for s in slugs:
        rec = results_by_slug.get(s) or {}
        rc = rec.get("rainCheck")
        if not isinstance(rc, dict) or not rc.get("jpg"):
            continue
        p = maps_root / s / str(rc["jpg"])
        if not p.is_file():
            continue
        im = Image.open(p).convert("RGB").resize((640, 360), Image.Resampling.LANCZOS)
        preset = rc.get("preset", "?")
        src_tag = "active" if rc.get("coveredByActive") else "rain-check"
        st = rc.get("state") or rec.get("activeState") or {}
        lp = st.get("liveParticles", "?")
        status = "PASS" if rec.get("pass") else "FAIL"
        col = (120, 255, 160) if status == "PASS" else (255, 95, 95)
        dr = ImageDraw.Draw(im)
        dr.rectangle([0, 0, 640, 22], fill=(8, 14, 22))
        dr.text(
            (6, 5),
            f"{s} | {preset} ({src_tag}) | lp={lp} | {status}",
            fill=col,
        )
        tiles.append(im)
    if not tiles:
        return None
    cols = 4 if len(tiles) >= 8 else min(len(tiles), 3)
    tw, th = 640, 360
    rows = (len(tiles) + cols - 1) // cols
    canvas = Image.new("RGB", (cols * tw, rows * th), (8, 10, 14))
    for i, im in enumerate(tiles):
        canvas.paste(im, ((i % cols) * tw, (i // cols) * th))
    canvas.save(dest_path, format="JPEG", quality=88)
    return dest_path


def export_timeline_screenshots(out_root: Path, timeline_dir: Path) -> list[dict[str, str]]:
    timeline_dir.mkdir(parents=True, exist_ok=True)
    candidates = [
        ("baskerville-manor", "thunderstorm", "baskerville-manor-thunderstorm-K1.jpg", "Baskerville Manor Round-2 storm with outdoor-only rain"),
        ("naglfar", "blizzard", "naglfar-blizzard-K1.jpg", "Naglfar Round-2 polar blizzard with layered snow flurries"),
        ("soho", "heavy_fog", "soho-heavy-fog-K1.jpg", "Soho Round-2 Victorian fog banks and crisp board"),
        ("sarpedon", "thunderstorm", "sarpedon-lit3d-storm-K1.jpg", "Sarpedon Round-2 coastal storm with flat ocean ripples"),
    ]
    exported: list[dict[str, str]] = []
    for slug, preset, dst_name, caption in candidates:
        src_deep = out_root / "deep" / slug / f"k1-{preset}-1920x1080.jpg"
        src_29 = out_root / "maps" / slug / "bench-K1-active-weather-1920x1080.jpg"
        src = src_deep if src_deep.is_file() else (src_29 if src_29.is_file() else None)
        if src is not None:
            dst = timeline_dir / dst_name
            shutil.copy2(src, dst)
            exported.append({"slug": slug, "preset": preset, "path": str(dst.resolve()), "caption": caption})
    return exported


def build_metrics_summary(
    ordered_deep: dict[str, Any],
    ordered_29: dict[str, Any],
) -> dict[str, Any]:
    live_by_map: dict[str, Any] = {}
    zero_lp_maps: list[str] = []
    lp_values: list[int] = []

    luma_per_map: dict[str, Any] = {}
    inverted_maps: list[str] = []
    worst_brd_drop = 0.0

    by_enc: dict[str, list[dict[str, Any]]] = {}
    water_checks: dict[str, Any] = {}
    all29_audio_ab: dict[str, Any] = {}

    for slug, r in ordered_29.items():
        enc = str(r.get("enclosure") or "outdoor")
        act_st = r.get("activeState") or {}
        lp = act_st.get("liveParticles")
        live_by_map[slug] = {
            "activePreset": r.get("activePreset"),
            "enclosure": enc,
            "emitters": act_st.get("emitters"),
            "canopyEmitters": act_st.get("canopyEmitters"),
            "liveParticles": lp,
        }
        if lp is not None:
            lp_int = int(lp)
            lp_values.append(lp_int)
            if lp_int <= 0 and r.get("activePreset") != "clear":
                zero_lp_maps.append(slug)

        lb = r.get("activeLumaBalance") or {}
        if lb:
            luma_per_map[slug] = {
                "activePreset": r.get("activePreset"),
                "dBrdY": lb.get("dBrdY"),
                "dSurY": lb.get("dSurY"),
                "ratio": lb.get("boardOverSurroundDarkenRatio"),
                "pass": lb.get("pass"),
            }
            if float(lb.get("dBrdY", 0.0)) < worst_brd_drop:
                worst_brd_drop = float(lb.get("dBrdY", 0.0))
            if lb.get("invertedDarkening") or lb.get("excessiveBoardDrop"):
                inverted_maps.append(slug)

        aw = r.get("audioWav") or {}
        if aw.get("exists"):
            by_enc.setdefault(enc, []).append(aw)

        rc = r.get("rainCheck")
        if isinstance(rc, dict):
            water_checks[slug] = {
                "activePreset": r.get("activePreset"),
                "rainCheckPreset": rc.get("preset"),
                "jpg": rc.get("jpg"),
                "coveredByActive": bool(rc.get("coveredByActive")),
            }

        ab29 = r.get("audioVsClearBaseline") or {}
        if ab29.get("valid"):
            all29_audio_ab[slug] = {
                "enclosure": enc,
                "activePreset": r.get("activePreset"),
                "deltaLufsI": ab29.get("deltaLufsI"),
                "deltaTail18RmsDb": ab29.get("deltaTail18RmsDb"),
                "deltaQuietTailRmsDb": ab29.get("deltaQuietTailRmsDb"),
                "deltaTailHi2kRmsDb": ab29.get("deltaTailHi2kRmsDb"),
                "deltaTailHi2kRelDb": ab29.get("deltaTailHi2kRelDb"),
                "deltaTailCentroidHz": ab29.get("deltaTailCentroidHz"),
                "audibleShift": ab29.get("audibleShift"),
            }

    def _mean(rows: list[dict[str, Any]], key: str) -> float | None:
        vals = [float(x[key]) for x in rows if x.get(key) is not None]
        return round(sum(vals) / len(vals), 2) if vals else None

    enc_spectral: dict[str, Any] = {}
    for enc, rows in by_enc.items():
        enc_spectral[enc] = {
            "count": len(rows),
            "meanLufsI": _mean(rows, "lufsI"),
            "meanTail18RmsDb": _mean(rows, "tail18RmsDb"),
            "meanQuietTailRmsDb": _mean(rows, "quietTailRmsDb"),
            "meanTailHi2kPct": _mean(rows, "tailHi2kPct"),
            "meanTailHi2kRelDb": _mean(rows, "tailHi2kRelDb"),
            "meanTailHi2kRmsDb": _mean(rows, "tailHi2kRmsDb"),
            "meanTailCentroidHz": _mean(rows, "tailCentroidHz"),
            "meanQuietTailCentroidHz": _mean(rows, "quietTailCentroidHz"),
        }

    out_hi2k = (enc_spectral.get("outdoor") or {}).get("meanTailHi2kRelDb")
    ind_hi2k = (enc_spectral.get("indoor_windowed") or {}).get("meanTailHi2kRelDb")
    ug_hi2k = (enc_spectral.get("underground") or {}).get("meanTailHi2kRelDb")
    enc_deltas = {
        "indoorMinusOutdoorHi2kRelDb": round(ind_hi2k - out_hi2k, 2) if (out_hi2k is not None and ind_hi2k is not None) else None,
        "undergroundMinusOutdoorHi2kRelDb": round(ug_hi2k - out_hi2k, 2) if (out_hi2k is not None and ug_hi2k is not None) else None,
    }

    deep_audio_ab: dict[str, Any] = {}
    deep_luma_issues: list[str] = []
    for slug, r in ordered_deep.items():
        ab = r.get("audioClearVsWeather") or {}
        if ab.get("valid"):
            deep_audio_ab[slug] = {
                "enclosure": r.get("enclosure"),
                "audioPreset": r.get("audioPreset"),
                "deltaLufsI": ab.get("deltaLufsI"),
                "deltaTail18RmsDb": ab.get("deltaTail18RmsDb"),
                "deltaQuietTailRmsDb": ab.get("deltaQuietTailRmsDb"),
                "deltaTailHi2kRmsDb": ab.get("deltaTailHi2kRmsDb"),
                "deltaTailHi2kRelDb": ab.get("deltaTailHi2kRelDb"),
                "deltaTailCentroidHz": ab.get("deltaTailCentroidHz"),
                "audibleShift": ab.get("audibleShift"),
            }
        for pname, pres in (r.get("presets") or {}).items():
            lb = pres.get("lumaBalance") or {}
            if lb and not lb.get("pass", True):
                deep_luma_issues.append(f"{slug}:{pname}(dBrdY={lb.get('dBrdY')},dSurY={lb.get('dSurY')})")

    return {
        "liveParticles": {
            "minActive": min(lp_values) if lp_values else None,
            "maxActive": max(lp_values) if lp_values else None,
            "zeroLiveParticleMaps": zero_lp_maps,
            "byMap": live_by_map,
        },
        "lumaBalance": {
            "worstBoardLumaDelta": round(worst_brd_drop, 3),
            "imbalancedMaps29": inverted_maps,
            "imbalancedDeepPresets": deep_luma_issues,
            "byMap": luma_per_map,
        },
        "audioSpectralByEnclosure": enc_spectral,
        "audioEnclosureHi2kDeltas": enc_deltas,
        "deepAudioClearVsWeather": deep_audio_ab,
        "all29AudioVsClearBaseline": all29_audio_ab,
        "waterRainCheckMaps": water_checks,
    }


def save_combined_report(
    out_root: Path,
    deep_results: dict[str, Any],
    all29_results: dict[str, Any],
    timeline_exports: list[dict[str, str]],
) -> dict[str, Any]:
    ordered_29 = {s: all29_results[s] for s in R.ALL_29_SLUGS if s in all29_results}
    ordered_deep = {p["slug"]: deep_results[p["slug"]] for p in DEEP_MAP_PLANS if p["slug"] in deep_results}
    summary = {
        "schema": "unmatched.weather-qa-report/2",
        "deep": {
            "totalMaps": len(ordered_deep),
            "passCount": sum(1 for r in ordered_deep.values() if r["pass"]),
            "failCount": sum(1 for r in ordered_deep.values() if not r["pass"]),
            "totalP0P1Bugs": sum(r["p0p1Count"] for r in ordered_deep.values()),
            "maps": ordered_deep,
        },
        "all29": {
            "totalMaps": len(ordered_29),
            "passCount": sum(1 for r in ordered_29.values() if r["pass"]),
            "failCount": sum(1 for r in ordered_29.values() if not r["pass"]),
            "totalP0P1Bugs": sum(r["p0p1Count"] for r in ordered_29.values()),
            "maps": ordered_29,
        },
        "metricsSummary": build_metrics_summary(ordered_deep, ordered_29),
        "timelineScreenshots": timeline_exports,
    }
    (out_root / "weather-qa-report.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    return summary


def main() -> int:
    ap = argparse.ArgumentParser(description="UE 5.9 Live Weather System QA Sweep (Phase W4)")
    ap.add_argument("--mode", choices=("deep", "all29", "both"), default="both")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--maps", default="all", help="Subset for all29 mode (e.g. all, wave1, marmoreal,soho)")
    ap.add_argument("--deep-maps", default="all", help="Subset for deep mode (slugs comma-separated or all)")
    ap.add_argument("--uproject", type=Path, default=MAIN_UPROJECT)
    ap.add_argument("--weather-profiles", type=Path, default=WEATHER_PROFILES_PATH)
    ap.add_argument("--warmup", type=float, default=4.5)
    ap.add_argument("--skip-existing", action="store_true")
    ap.add_argument("--timeline-dir", type=Path, default=None)
    args = ap.parse_args()

    if not args.weather_profiles.is_file():
        print(f"ERROR: weather profiles not found: {args.weather_profiles}", file=sys.stderr)
        return 2

    weather_profiles = load_weather_profiles(args.weather_profiles)
    profs_index = R.load_profiles_index()

    args.out.mkdir(parents=True, exist_ok=True)
    fixtures_dir = args.out / "_fixtures"
    fixtures_dir.mkdir(parents=True, exist_ok=True)

    # Preserve existing incremental progress only when resuming/running subsets
    report_path = args.out / "weather-qa-report.json"
    deep_results: dict[str, Any] = {}
    all29_results: dict[str, Any] = {}
    full_fresh_run = (
        not args.skip_existing
        and args.mode == "both"
        and args.maps == "all"
        and args.deep_maps == "all"
    )
    if report_path.is_file() and not full_fresh_run:
        try:
            prev = json.loads(report_path.read_text(encoding="utf-8"))
            deep_results.update((prev.get("deep") or {}).get("maps") or {})
            all29_results.update((prev.get("all29") or {}).get("maps") or {})
        except Exception:
            pass

    # Phase A: Deep Multi-State Verification (8 representative maps)
    if args.mode in ("deep", "both"):
        if args.deep_maps == "all":
            plans = list(DEEP_MAP_PLANS)
        else:
            want = {s.strip() for s in args.deep_maps.split(",") if s.strip()}
            plans = [p for p in DEEP_MAP_PLANS if p["slug"] in want]

        for idx, plan in enumerate(plans, 1):
            slug = plan["slug"]
            existing_file = args.out / "deep" / slug / "deep-weather-report.json"
            if args.skip_existing and existing_file.is_file():
                rec = json.loads(existing_file.read_text(encoding="utf-8"))
                deep_results[slug] = rec
                print(f"[DEEP {idx}/{len(plans)}] {slug}: SKIP (pass={rec['pass']})", flush=True)
                continue

            print(f"[DEEP {idx}/{len(plans)}] {slug} ({plan['tag']}): presets={plan['presets']} + RM=1 + audioqa(clear+weather)...", flush=True)
            rec = run_deep_map(plan, args.out, fixtures_dir, args.uproject, weather_profiles, profs_index, args.warmup)
            deep_results[slug] = rec
            aw = rec["audioWav"]
            ab = rec.get("audioClearVsWeather") or {}
            tag = "PASS" if rec["pass"] else f"FAIL({rec['p0p1Count']} P0/P1)"
            print(
                f"  -> {rec['seconds']:4.1f}s | {tag:14s} | benchClear={rec['benchDefaultClearOk']} "
                f"LUFS={aw.get('lufsI')} hi2k={aw.get('tailHi2kRelDb')}dB dQuiet={ab.get('deltaQuietTailRmsDb')}dB "
                f"TP={aw.get('truePeakDb')}dBTP logE={rec['engineLog'].get('errorCount')} logW={rec['engineLog'].get('warningCount')}",
                flush=True,
            )
            for b in rec["bugs"]:
                print(f"     [{b['sev']}] {b['cat']}: {b['msg']}", flush=True)
            save_combined_report(args.out, deep_results, all29_results, [])

    # Phase B: Full 29-Map Default-Weather + Active-Weather Sweep
    if args.mode in ("all29", "both"):
        slugs = R.resolve_maps(args.maps)
        for idx, slug in enumerate(slugs, 1):
            existing_file = args.out / "maps" / slug / "weather-map-report.json"
            if args.skip_existing and existing_file.is_file():
                rec = json.loads(existing_file.read_text(encoding="utf-8"))
                all29_results[slug] = rec
                print(f"[29 {idx}/{len(slugs)}] {slug}: SKIP (pass={rec['pass']})", flush=True)
                continue

            mcfg = weather_profiles["maps"][slug]
            act_p = pick_active_preset(mcfg)
            rc_p = pick_rain_check_preset(mcfg, act_p, weather_profiles)
            rc_note = f", rainCheck={rc_p}" if rc_p else ""
            print(
                f"[29 {idx}/{len(slugs)}] {slug} ({mcfg.get('enclosure')}, default={mcfg.get('defaultPreset')}, "
                f"active={act_p}{rc_note})...",
                flush=True,
            )
            rec = run_all29_one_map(slug, args.out, fixtures_dir, args.uproject, weather_profiles, profs_index, args.warmup)
            all29_results[slug] = rec
            ak1 = rec["activeK1"]
            aw = rec["audioWav"]
            am = rec.get("activeMotion") or {}
            lb = rec.get("activeLumaBalance") or {}
            lp = (rec.get("activeState") or {}).get("liveParticles")
            tag = "PASS" if rec["pass"] else f"FAIL({rec['p0p1Count']} P0/P1)"
            print(
                f"  -> {rec['seconds']:4.1f}s | {tag:14s} | dE={ak1.get('minAdjZoneDE76')} sur={ak1.get('surroundOverMap')} "
                f"clip={ak1.get('mapClipPct')}% lp={lp} mov4={am.get('surroundMovingPctGe4')}% "
                f"dBrdY={lb.get('dBrdY')} dSurY={lb.get('dSurY')} hi2k={aw.get('tailHi2kRelDb')}dB "
                f"LUFS={aw.get('lufsI')} logE={rec['engineLog'].get('errorCount')} logW={rec['engineLog'].get('warningCount')}",
                flush=True,
            )
            for b in rec["bugs"]:
                print(f"     [{b['sev']}] {b['cat']}: {b['msg']}", flush=True)
            save_combined_report(args.out, deep_results, all29_results, [])

        present_slugs = [s for s in R.ALL_29_SLUGS if s in all29_results]
        build_weather_contact_sheet(
            args.out / "maps",
            present_slugs,
            all29_results,
            "bench-K1-weather-1920x1080.jpg",
            args.out / "sheet_weather_all29.jpg",
            preset_field="defaultPreset",
            k1_field="defaultK1",
        )
        build_weather_contact_sheet(
            args.out / "maps",
            present_slugs,
            all29_results,
            "bench-K1-active-weather-1920x1080.jpg",
            args.out / "sheet_weather_active_all29.jpg",
            preset_field="activePreset",
            k1_field="activeK1",
            state_field="activeState",
        )
        DIO._build_sheet(args.out / "maps", present_slugs, "weather-motion-diff-960x540.jpg", "sheet_weather_motion_all29.jpg")
        # Copy motion sheet up to out root for clean layout
        motion_src = args.out / "maps" / "sheet_weather_motion_all29.jpg"
        if motion_src.is_file():
            shutil.move(str(motion_src), str(args.out / "sheet_weather_motion_all29.jpg"))
        build_water_rain_check_sheet(
            args.out / "maps",
            present_slugs,
            all29_results,
            args.out / "sheet_weather_water_rain_check.jpg",
        )

    timeline_exports = export_timeline_screenshots(args.out, args.timeline_dir) if args.timeline_dir else []
    summary = save_combined_report(args.out, deep_results, all29_results, timeline_exports)

    print(
        f"DONE WEATHER QA | DEEP: {summary['deep']['passCount']}/{summary['deep']['totalMaps']} PASS "
        f"(P0/P1={summary['deep']['totalP0P1Bugs']}) | "
        f"ALL29: {summary['all29']['passCount']}/{summary['all29']['totalMaps']} PASS "
        f"(P0/P1={summary['all29']['totalP0P1Bugs']})",
        flush=True,
    )
    ok = summary["deep"]["failCount"] == 0 and summary["all29"]["failCount"] == 0
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
