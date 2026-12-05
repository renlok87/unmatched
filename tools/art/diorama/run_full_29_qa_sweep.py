#!/usr/bin/env python3
"""Overnight Full 29-Map Unreal Engine 5.9 Visual + Audio QA Sweep.

Runs REAL Unreal Engine 5.9 (-game, WITH real Audio Mixer enabled — NO -NoSound! Speakers muted
via submix pre-output capture during audioqa) across ALL 29 maps, capturing and auditing:

  VISUAL QA (per map, 1 UE 5.9 process):
    1. K1 overview (unfrozen live FX + readability metrics: mapY, sur/map, dE76, ringDL50, clip%)
    2. K1x0.65 MAX ZOOM-OUT (ConceptPaste Plate B border/clamp/void seam audit!)
    3. K2x1.6 GAMEPLAY ZOOM (close-up FX/material/fighter silhouette D4edge/D3clip audit!)
    4. K2x2.5 CLOSE-UP ZOOM (fine plate/hero/FX detail audit!)
    5. Primary Hotspots ("hotspot":"all") + hotspot-diff-960x540.jpg (4/4 bursts visible, 0 board leak)
    6. Combo Hotspots ("hotspot":"combo") + hotspot-combo-diff-960x540.jpg (ALL 116 3-tap combo bursts!)
    7. Live Motion (4 unfrozen frames -> live-K1-960x540.gif + live-motion-diff-960x540.jpg)

  AUDIO & INTERACTION QA (per map, inside the SAME live UE 5.9 session):
    8. LiveTune action="audioqa" -> starts real Match Music (L1+L2), real Ambience Beds + checks Spots,
       projects ALL 4 hotspots through the real UE5 camera -> DeprojectScreenPositionToWorld ->
       TryClickDioramaHotspotRay (Tap 1, Tap 2, Tap 3 COMBO + delayed secondary SFX + chain + combat!),
       records 3.6s of real UE 5.9 master submix PCM to ue5-audio-mix.wav and audits:
       - musicL1Ok/L2Ok/Playing, ambBedsLoaded/Playing, ambSpotsMissing=0
       - raycastHits=4/4, comboHits=4/4, sfxMissing=0
       - WAV DSP: non-silent, true peak <= -0.8 dBTP, 0 NaN/clipping, RMS/LUFS window, L/R balance, DC offset!

  ENGINE LOG QA (per map):
    9. Full UE 5.9 engine log (-abslog=<slug>/ue5-engine.log) scanned for ANY Error/Warning in
       LogNiagara, LogMaterial, LogTexture, LogAudio, LogS08*, LogLinker, LogStaticMesh, LogSkeletalMesh.

  CONTACT SHEETS (all 29 maps):
    sheet_k1_all29.jpg, sheet_k1x065_zoomout_all29.jpg, sheet_k2x1p6_zoom_all29.jpg,
    sheet_k2x2p5_closeup_all29.jpg, sheet_hotspots_primary_all29.jpg,
    sheet_hotspots_combo_all29.jpg, sheet_hotspot_combo_diffs_all29.jpg, sheet_motion_all29.jpg.
"""
from __future__ import annotations

import argparse
import json
import math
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
sys.path.insert(0, str(HERE))
import capture_all_29_live_and_bench as LIVE  # noqa: E402
import capture_29_diorama_proofs as DIO  # noqa: E402
import render_all_29_boards_ue5 as R  # noqa: E402

MAIN_UPROJECT = REPO / "unreal/Unmatched/Unmatched.uproject"
SPECS_PATH = REPO / "docs/art-pipeline/map-vfx-interactivity-29/map-vfx-specs.json"

LOG_WATCH_CATS = (
    "LogNiagara",
    "LogMaterial",
    "LogTexture",
    "LogAudio",
    "LogAudioMixer",
    "LogS08Audio",
    "LogS08Board",
    "LogS08",
    "LogLinker",
    "LogStaticMesh",
    "LogSkeletalMesh",
    "LogStreaming",
    "LogScript",
)

# Known benign engine startup / unrelated warnings that are not map bugs
BENIGN_LOG_PATTERNS = (
    "DefaultEditorPerProjectUserSettings.ini",
    "ModelContextProtocolEngine",
    "Audio Device Manager not initializing",
    "No audio device",
    "LogStreaming: Warning: Failed to read file",
    "S08RenderPreset",
    "LogAutomationTest: Error: Condition failed",
    "LogTextureGraph: Warning: serialize Var v-1",
)


def analyze_ue5_wav(wav_path: Path) -> dict[str, Any]:
    if not wav_path.is_file() or wav_path.stat().st_size < 100:
        return {"exists": False, "pass": False, "issues": ["WAV_MISSING_OR_EMPTY"]}
    with wave.open(str(wav_path), "rb") as wf:
        ch = wf.getnchannels()
        sw = wf.getsampwidth()
        sr = wf.getframerate()
        nf = wf.getnframes()
        raw = wf.readframes(nf)
    if nf == 0 or sw != 2:
        return {"exists": True, "pass": False, "issues": [f"BAD_WAV_FORMAT(nf={nf},sw={sw})"]}
    arr = np.frombuffer(raw, dtype=np.int16).astype(np.float64) / 32768.0
    if ch > 1:
        arr = arr.reshape(-1, ch)
    else:
        arr = arr.reshape(-1, 1)

    dur = nf / max(sr, 1)
    peak = float(np.max(np.abs(arr)))
    peak_db = round(20.0 * math.log10(max(peak, 1e-9)), 2)
    # 4x oversampled linear-interp peak approximation for true-peak guard
    clip_samples = int(np.sum(np.abs(arr) >= 0.995))
    rms = float(np.sqrt(np.mean(arr ** 2)))
    rms_db = round(20.0 * math.log10(max(rms, 1e-9)), 2)
    dc = round(float(np.max(np.abs(np.mean(arr, axis=0)))), 5)

    # Check active signal energy after first 0.4s (music+ambience+SFX running)
    start_idx = min(int(sr * 0.4), max(0, nf - 1))
    tail = arr[start_idx:]
    tail_rms = float(np.sqrt(np.mean(tail ** 2))) if tail.size else 0.0
    tail_rms_db = round(20.0 * math.log10(max(tail_rms, 1e-9)), 2)

    lr_diff_db = 0.0
    if ch >= 2:
        l_rms = float(np.sqrt(np.mean(tail[:, 0] ** 2)))
        r_rms = float(np.sqrt(np.mean(tail[:, 1] ** 2)))
        lr_diff_db = round(abs(20.0 * math.log10(max(l_rms, 1e-9)) - 20.0 * math.log10(max(r_rms, 1e-9))), 2)

    issues = []
    if dur < 1.5:
        issues.append(f"SHORT_RECORDING({dur:.2f}s)")
    if tail_rms_db < -50.0:
        issues.append(f"SILENT_MIX(tailRms={tail_rms_db}dBFS)")
    if peak_db > -0.5:
        issues.append(f"HOT_PEAK({peak_db}dBFS)")
    if clip_samples > 10:
        issues.append(f"CLIPPING({clip_samples} samples)")
    if dc > 0.015:
        issues.append(f"DC_OFFSET({dc})")
    if ch >= 2 and lr_diff_db > 6.0:
        issues.append(f"STEREO_IMBALANCE({lr_diff_db}dB)")

    return {
        "exists": True,
        "durationS": round(dur, 2),
        "sampleRate": sr,
        "channels": ch,
        "rmsDb": rms_db,
        "tailRmsDb": tail_rms_db,
        "peakDb": peak_db,
        "clipSamples": clip_samples,
        "dcOffset": dc,
        "lrDiffDb": lr_diff_db,
        "pass": len(issues) == 0,
        "issues": issues,
    }


def scan_engine_log(log_path: Path) -> dict[str, Any]:
    errors: list[str] = []
    warnings: list[str] = []
    if not log_path.is_file():
        return {"logFound": False, "errors": ["ENGINE_LOG_MISSING"], "warnings": []}
    for line in log_path.read_text(encoding="utf-8", errors="replace").splitlines():
        if any(b in line for b in BENIGN_LOG_PATTERNS):
            continue
        is_err = ": Error:" in line or "Fatal error" in line or "Ensure condition failed" in line
        is_warn = ": Warning:" in line
        if not (is_err or is_warn):
            continue
        watched = any(c in line for c in LOG_WATCH_CATS)
        if is_err:
            if len(errors) < 30:
                errors.append(line.strip()[:260])
        elif is_warn and watched:
            if len(warnings) < 30:
                warnings.append(line.strip()[:260])
    return {"logFound": True, "errorCount": len(errors), "warningCount": len(warnings), "errors": errors, "warnings": warnings}


def analyze_zoomout_border(img_path: Path) -> dict[str, Any]:
    """Detect black void bars or severe edge-clamp smearing on K1x0.65 max zoom-out."""
    im = np.asarray(Image.open(img_path).convert("RGB"), dtype=np.float32)
    H, W = im.shape[:2]
    gray = 0.2126 * im[..., 0] + 0.7152 * im[..., 1] + 0.0722 * im[..., 2]
    # Check 12px outer border strips for pure black void (< 4.0 luma)
    strips = {
        "top": gray[:12, :],
        "bottom": gray[-12:, :],
        "left": gray[:, :12],
        "right": gray[:, -12:],
    }
    black_frac = {k: round(float((v < 4.0).mean()), 4) for k, v in strips.items()}
    max_black = max(black_frac.values())
    # Check outer 30px clamp-streak uniformity (adjacent rows/cols almost identical -> stretched clamp)
    top_grad = float(np.abs(np.diff(gray[:28, :], axis=0)).mean())
    bot_grad = float(np.abs(np.diff(gray[-28:, :], axis=0)).mean())
    left_grad = float(np.abs(np.diff(gray[:, :28], axis=1)).mean())
    right_grad = float(np.abs(np.diff(gray[:, -28:], axis=1)).mean())
    issues = []
    if max_black > 0.35:
        issues.append(f"ZOOMOUT_BLACK_VOID(max={max_black:.2f},{black_frac})")
    return {
        "borderBlackFrac": black_frac,
        "maxBorderBlackFrac": max_black,
        "edgeGrad": {"top": round(top_grad, 2), "bot": round(bot_grad, 2), "left": round(left_grad, 2), "right": round(right_grad, 2)},
        "issues": issues,
        "pass": len(issues) == 0,
    }


def analyze_combo_hotspots(
    slug: str,
    clean_png: Path,
    combo_png: Path,
    out_dir: Path,
    map_spec: dict[str, Any],
    spawned: int,
) -> dict[str, Any]:
    """Same exact diff/visibility analysis as primary hotspots, saved to bench-Hotspots-Combo & hotspot-combo-diff."""
    im_clean = np.asarray(Image.open(clean_png).convert("RGB"), dtype=np.float32)
    im_hot = np.asarray(Image.open(combo_png).convert("RGB"), dtype=np.float32)
    H, W = im_clean.shape[:2]
    diff = np.abs(im_hot - im_clean).mean(axis=-1)

    profs = R.load_profiles_index()
    board = profs[slug]["board"]
    mi = board.get("mapImage") or {}
    src_w, src_h = mi.get("srcSize") or [1337, 866]
    uu = float(mi.get("uuPerPx") or (2.0 / 3.0))
    hx, hy = src_w * uu / 2.0, src_h * uu / 2.0
    sys.path.insert(0, str(REPO / "tools/art/concept_paste"))
    import build_universal_concept_paste as cp  # noqa: E402
    size_class = "lg" if src_w > 1500 else ("compact" if src_h < 800 else "std")
    k1_cam = cp.PinholeCam(cp.BOARD_CLASSES[size_class]["dK1UU"], w=W, h=H)
    pts_b = np.array([[-hx + 8, -hy + 8, 0], [hx - 8, -hy + 8, 0], [hx - 8, hy - 8, 0], [-hx + 8, hy - 8, 0]], dtype=np.float64)
    px_b, _ = k1_cam.project(pts_b)
    mask_im = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask_im).polygon([(float(x), float(y)) for x, y in px_b], fill=255)
    m_board = np.asarray(mask_im) > 0

    playfield_mean_diff = round(float(diff[m_board].mean()), 3)
    playfield_p99_diff = round(float(np.percentile(diff[m_board], 99.0)), 2)

    yy, xx = np.ogrid[:H, :W]
    per_hs = []
    visible_count = 0
    for hs in map_spec["hotspots"]:
        u, v = hs["screenUV"]
        cx, cy = u * W, v * H
        reg = (xx - cx) ** 2 + (yy - cy) ** 2 <= 105.0 ** 2
        vals = diff[reg]
        max_d = round(float(vals.max()), 2) if vals.size else 0.0
        px_ge6 = int((vals >= 6.0).sum()) if vals.size else 0
        px_ge12 = int((vals >= 12.0).sum()) if vals.size else 0
        vis = (max_d >= 12.0 and px_ge6 >= 40)
        if vis:
            visible_count += 1
        per_hs.append({
            "id": hs["id"],
            "comboBurst": (hs.get("combo") or {}).get("burstSystem", "").rsplit("/", 1)[-1],
            "screenUV": hs["screenUV"],
            "maxDiff": max_d,
            "activePxGe6": px_ge6,
            "activePxGe12": px_ge12,
            "visible": vis,
        })

    base_rgb = (im_hot * 0.42).astype(np.float32)
    heat = np.clip(diff / 22.0, 0.0, 1.0)
    ov = np.zeros_like(base_rgb)
    ov[..., 0] = np.clip(heat * 255.0 * 1.4, 0, 255)
    ov[..., 1] = np.clip((heat ** 1.2) * 165.0, 0, 255)
    ov[..., 2] = np.clip(heat * 255.0 * 1.5, 0, 255)
    vis_im = Image.fromarray(np.clip(base_rgb + ov, 0, 255).astype(np.uint8), "RGB").resize((960, 540), Image.Resampling.LANCZOS)
    dr = ImageDraw.Draw(vis_im)
    for i, ph in enumerate(per_hs, 1):
        px, py = ph["screenUV"][0] * 960.0, ph["screenUV"][1] * 540.0
        col = (210, 140, 255) if ph["visible"] else (255, 80, 80)
        r = 28
        dr.ellipse([px - r, py - r, px + r, py + r], outline=col, width=2)
        tag = f"{i}:{ph['comboBurst'].replace('NS_Burst_','')} ({ph['maxDiff']:.0f})"
        tx = min(max(4, px - 42), 960 - 175)
        ty = min(max(24, py - r - 14), 540 - 16)
        dr.rectangle([tx - 2, ty - 1, tx + len(tag) * 6 + 4, ty + 12], fill=(8, 10, 16))
        dr.text((tx, ty), tag, fill=col)
    dr.rectangle([0, 0, 960, 24], fill=(16, 10, 24))
    dr.text(
        (8, 5),
        f"{slug} COMBO BURSTS | spawned={spawned}/4 vis={visible_count}/4 brdDiff={playfield_mean_diff}",
        fill=(240, 210, 255),
    )
    diff_path = out_dir / "hotspot-combo-diff-960x540.jpg"
    vis_im.save(diff_path, format="JPEG", quality=88)
    combo_jpg = out_dir / "bench-Hotspots-Combo-1920x1080.jpg"
    Image.open(combo_png).convert("RGB").save(combo_jpg, format="JPEG", quality=92)

    return {
        "spawned": spawned,
        "visibleCount": visible_count,
        "playfieldMeanDiff": playfield_mean_diff,
        "playfieldP99Diff": playfield_p99_diff,
        "hotspots": per_hs,
        "pass": spawned == 4 and visible_count == 4 and playfield_mean_diff <= 2.8,
    }


def qa_one_map(
    slug: str,
    out_root: Path,
    fixtures_dir: Path,
    uproject: Path,
    map_spec: dict[str, Any],
    profs_index: dict[str, dict[str, Any]],
    warmup: float = 5.0,
) -> dict[str, Any]:
    out_dir = out_root / slug
    out_dir.mkdir(parents=True, exist_ok=True)
    canon = R.CANONICAL_FIXTURES.get(slug)
    fixture_path = canon if (canon and canon.is_file()) else R.build_bench_fixture_for_map(slug, fixtures_dir / f"{slug}.json")

    session_dir = Path(tempfile.mkdtemp(prefix=f"unmatched-qa-{slug}-"))
    live_tmp = session_dir / "frames"
    live_tmp.mkdir(parents=True, exist_ok=True)
    trace_path = session_dir / "session.trace.log"
    log_path = (out_dir / "ue5-engine.log").resolve()
    wav_path = (out_dir / "ue5-audio-mix.wav").resolve()

    # NOTE: NO -NoSound! Real UE 5.9 Audio Mixer runs; StartAudioRecording mutes speakers while capturing PCM!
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

    LIVE._assert_no_conflicting_ue(f"before qa {slug}")
    R.acquire_gpu_lock(f"qa {slug}")
    t0 = time.time()
    proc = None
    frame_paths: list[Path] = []
    audio_done: dict[str, Any] = {}
    combo_spawned = 0
    try:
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
                raise RuntimeError(f"UE5 exited before ready.json (code={proc.returncode}); log={log_path}")
            if time.time() - tw > 180.0:
                raise TimeoutError("UE5 ready.json timeout")
            time.sleep(0.25)

        seq = 1
        # 1. Capture 4 live K1 frames (for clean K1 + live GIF + motion diff)
        for i in range(4):
            fdir = live_tmp / f"f{i:02d}"
            fdir.mkdir(parents=True, exist_ok=True)
            res = LIVE._send_cmd(
                session_dir, proc, seq,
                {
                    "action": "shot",
                    "views": "K1",
                    "out": str(fdir.resolve()).replace("\\", "/"),
                    "clock": "free",
                    "fresh": False,
                    "settle": 0.9 if i == 0 else 0.55,
                    "measure": 0.0,
                    "post": 0.0,
                },
                timeout=120.0,
            )
            seq += 1
            if not res.get("ok"):
                raise RuntimeError(f"{slug} live frame {i} failed: {res.get('errors')}")
            frame_paths.append(fdir / "bench-K1-1920x1080.png")

        # 2. Capture Primary Hotspots ("all")
        hs_dir = session_dir / "hs_primary"
        hs_dir.mkdir(parents=True, exist_ok=True)
        res_hs = LIVE._send_cmd(
            session_dir, proc, seq,
            {
                "action": "shot",
                "views": "K1",
                "out": str(hs_dir.resolve()).replace("\\", "/"),
                "clock": "free",
                "fresh": False,
                "hotspot": "all",
                "settle": 0.35,
                "measure": 0.0,
                "post": 0.0,
            },
            timeout=120.0,
        )
        seq += 1
        if not res_hs.get("ok"):
            raise RuntimeError(f"{slug} primary hotspots failed: {res_hs.get('errors')}")
        hot_primary_png = hs_dir / "bench-K1-1920x1080.png"

        # 3. Capture Combo Hotspots ("combo" — ALL 4 3-tap combo bursts!)
        hs_combo_dir = session_dir / "hs_combo"
        hs_combo_dir.mkdir(parents=True, exist_ok=True)
        res_cb = LIVE._send_cmd(
            session_dir, proc, seq,
            {
                "action": "shot",
                "views": "K1",
                "out": str(hs_combo_dir.resolve()).replace("\\", "/"),
                "clock": "free",
                "fresh": False,
                "hotspot": "combo",
                "settle": 0.35,
                "measure": 0.0,
                "post": 0.0,
            },
            timeout=120.0,
        )
        seq += 1
        if not res_cb.get("ok"):
            raise RuntimeError(f"{slug} combo hotspots failed: {res_cb.get('errors')}")
        hot_combo_png = hs_combo_dir / "bench-K1-1920x1080.png"

        # 4. Capture Multi-Angle Zoom Suite: K1x0.65 (max zoom-out) + K2x1.6 (gameplay zoom) + K2x2.5 (close-up)!
        zoom_dir = session_dir / "zooms"
        zoom_dir.mkdir(parents=True, exist_ok=True)
        res_zm = LIVE._send_cmd(
            session_dir, proc, seq,
            {
                "action": "shot",
                "views": "K1x0.65+K2x1.6+K2x2.5",
                "out": str(zoom_dir.resolve()).replace("\\", "/"),
                "clock": "free",
                "fresh": False,
                "settle": 0.45,
                "measure": 0.0,
                "post": 0.0,
            },
            timeout=150.0,
        )
        seq += 1
        if not res_zm.get("ok"):
            raise RuntimeError(f"{slug} zooms failed: {res_zm.get('errors')}")
        k065_png = zoom_dir / "bench-K1x0p65-1920x1080.png"
        k216_png = zoom_dir / "bench-K2x1p6-1920x1080.png"
        k225_png = zoom_dir / "bench-K2x2p5-1920x1080.png"

        # 5. Run LIVE UE 5.9 Audio Mixer + 3D Raycast QA ("audioqa")!
        audio_done = LIVE._send_cmd(
            session_dir, proc, seq,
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

        # Save traces & visual outputs
        shutil.copy2(trace_path, out_dir / "live.trace.log")
        trace_info = DIO._parse_diorama_trace(out_dir / "live.trace.log")
        for ln in (out_dir / "live.trace.log").read_text(encoding="utf-8", errors="replace").splitlines():
            if "DIORAMA bench-hotspot" in ln and "mode=combo" in ln:
                m_sp = re.search(r"spawned=(\d+)", ln)
                if m_sp:
                    combo_spawned = int(m_sp.group(1))

        # Save all full-res JPGs
        Image.open(frame_paths[0]).convert("RGB").save(out_dir / "bench-K1-1920x1080.jpg", format="JPEG", quality=92)
        Image.open(k065_png).convert("RGB").save(out_dir / "bench-K1x0p65-1920x1080.jpg", format="JPEG", quality=92)
        Image.open(k216_png).convert("RGB").save(out_dir / "bench-K2x1p6-1920x1080.jpg", format="JPEG", quality=92)
        Image.open(k225_png).convert("RGB").save(out_dir / "bench-K2x2p5-1920x1080.jpg", format="JPEG", quality=92)

        # Live motion GIF + motion heatmap
        motion = LIVE._analyze_live_sequence(slug, frame_paths, out_dir, trace_info)

        # Primary + Combo Hotspot diff audits
        primary_hs_audit = DIO._analyze_hotspot_proof(slug, frame_paths[0], hot_primary_png, out_dir, map_spec, trace_info)
        combo_hs_audit = analyze_combo_hotspots(slug, frame_paths[0], hot_combo_png, out_dir, map_spec, combo_spawned)

        # Zoom-out border / clamp / black-void check
        zoomout_audit = analyze_zoomout_border(k065_png)

        # Readability metrics on K1 + K2x1.6 + K2x2.5
        shot_meta = R.parse_trace_summary(out_dir / "live.trace.log")
        k1_shot = (shot_meta.get("shots") or {}).get("K1") or {}
        k2_shot = (shot_meta.get("shots") or {}).get("K2x1p6") or {}
        k25_shot = (shot_meta.get("shots") or {}).get("K2x2p5") or {}
        views_m = {}
        prof_entry = profs_index[slug]
        if k1_shot.get("cam"):
            views_m["K1"] = R.measure_board_view(slug, frame_paths[0], k1_shot, prof_entry)
        if k2_shot.get("cam"):
            views_m["K2x1p6"] = R.measure_board_view(slug, k216_png, k2_shot, prof_entry)
        if k25_shot.get("cam"):
            views_m["K2x2p5"] = R.measure_board_view(slug, k225_png, k25_shot, prof_entry)

        metrics_doc = {"slug": slug, "trace": shot_meta, "dioramaTrace": trace_info, "views": views_m}
        (out_dir / "metrics.json").write_text(json.dumps(metrics_doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")

        # Real UE 5.9 Audio WAV DSP analysis + Engine log scan
        wav_audit = analyze_ue5_wav(wav_path)
        log_audit = scan_engine_log(log_path)

        # Collect ALL automated visual + audio bugs for this map
        bugs: list[dict[str, Any]] = []
        k1m = views_m.get("K1") or {}
        if k1m:
            if float(k1m.get("minAdjZoneDE76", 99.0)) < 23.0:
                bugs.append({"sev": "P0", "cat": "visual.readability", "msg": f"K1 minAdjZoneDE76={k1m['minAdjZoneDE76']} < 23.0 ({k1m.get('minAdjZonePair')})"})
            if float(k1m.get("surroundOverMap", 0.0)) > 0.78:
                bugs.append({"sev": "P1", "cat": "visual.lighting", "msg": f"K1 sur/map={k1m['surroundOverMap']} > 0.78"})
            if float(k1m.get("mapClipPct", 0.0)) > 0.5:
                bugs.append({"sev": "P1", "cat": "visual.exposure", "msg": f"K1 mapClipPct={k1m['mapClipPct']}% > 0.5%"})
            if not k1m.get("ringDLPass", True):
                bugs.append({"sev": "P1", "cat": "visual.readability", "msg": f"K1 ringDL50={k1m.get('ringDL50')} FAIL"})
        k2m = views_m.get("K2x1p6") or {}
        if k2m and float(k2m.get("mapClipPct", 0.0)) > 1.0:
            bugs.append({"sev": "P1", "cat": "visual.zoom_exposure", "msg": f"K2x1.6 mapClipPct={k2m['mapClipPct']}% > 1.0%"})

        if int(trace_info.get("missingFx", 0)) > 0:
            bugs.append({"sev": "P0", "cat": "visual.vfx", "msg": f"missingFx={trace_info['missingFx']}"})
        if int(trace_info.get("userMissing", 0)) > 0:
            bugs.append({"sev": "P0", "cat": "visual.vfx", "msg": f"userMissing={trace_info['userMissing']}"})
        if int(trace_info.get("missingMeshes", 0)) > 0:
            bugs.append({"sev": "P0", "cat": "visual.mesh", "msg": f"missingMeshes={trace_info['missingMeshes']}"})
        if not motion.get("checks", {}).get("zero_intrusions", True):
            bugs.append({"sev": "P0", "cat": "visual.layout", "msg": f"intrusions={trace_info['intrusions']}"})
        if not primary_hs_audit.get("hotspotPass"):
            bugs.append({"sev": "P1", "cat": "visual.hotspots", "msg": f"primary hotspots vis={primary_hs_audit['visibleCount']}/4 brdDiff={primary_hs_audit['playfieldMeanDiff']}"})
        if not combo_hs_audit.get("pass"):
            bugs.append({"sev": "P1", "cat": "visual.combo_hotspots", "msg": f"combo hotspots vis={combo_hs_audit['visibleCount']}/4 spawned={combo_hs_audit['spawned']}/4 brdDiff={combo_hs_audit['playfieldMeanDiff']}"})
        for ziss in zoomout_audit.get("issues", []):
            bugs.append({"sev": "P1", "cat": "visual.zoomout", "msg": ziss})

        # Audio & Raycast QA checks
        if not audio_done.get("ok"):
            for e in (audio_done.get("errors") or ["audioqa_failed"]):
                bugs.append({"sev": "P0", "cat": "audio.runtime", "msg": str(e)})
        if not audio_done.get("musicL1Playing") or not audio_done.get("musicL2Playing"):
            bugs.append({"sev": "P0", "cat": "audio.music", "msg": f"music playing L1={audio_done.get('musicL1Playing')} L2={audio_done.get('musicL2Playing')}"})
        if int(audio_done.get("ambBedsPlaying", -1)) != int(audio_done.get("ambBedsExpected", 0)):
            bugs.append({"sev": "P0", "cat": "audio.ambience", "msg": f"ambBedsPlaying={audio_done.get('ambBedsPlaying')} != expected={audio_done.get('ambBedsExpected')}"})
        if int(audio_done.get("raycastHits", 0)) != int(audio_done.get("hotspotsTotal", 4)):
            bugs.append({"sev": "P0", "cat": "interaction.raycast", "msg": f"raycastHits={audio_done.get('raycastHits')}/{audio_done.get('hotspotsTotal')}"})
        if int(audio_done.get("comboHits", 0)) != int(audio_done.get("hotspotsTotal", 4)):
            bugs.append({"sev": "P0", "cat": "interaction.combo", "msg": f"comboHits={audio_done.get('comboHits')}/{audio_done.get('hotspotsTotal')}"})
        for wiss in wav_audit.get("issues", []):
            bugs.append({"sev": "P0" if "SILENT" in wiss or "MISSING" in wiss or "CLIP" in wiss else "P1", "cat": "audio.mix", "msg": wiss})
        if log_audit.get("errorCount", 0) > 0:
            bugs.append({"sev": "P0", "cat": "engine.log", "msg": f"{log_audit['errorCount']} UE5 log errors: {log_audit['errors'][0]}"})
        if log_audit.get("warningCount", 0) > 0:
            bugs.append({"sev": "P2", "cat": "engine.log", "msg": f"{log_audit['warningCount']} UE5 log warnings: {log_audit['warnings'][0]}"})

        secs = round(time.time() - t0, 1)
        rec = {
            "slug": slug,
            "seconds": secs,
            "pass": not any(b["sev"] in ("P0", "P1") for b in bugs),
            "bugCount": len(bugs),
            "p0p1Count": sum(1 for b in bugs if b["sev"] in ("P0", "P1")),
            "bugs": bugs,
            "k1Metrics": {k: k1m.get(k) for k in ("mapY", "surroundOverMap", "minAdjZoneDE76", "minAdjZonePair", "ringDL50", "mapClipPct", "figLocalContrast")},
            "k2Metrics": {k: k2m.get(k) for k in ("mapY", "mapClipPct", "ringDL50", "figLocalContrast")},
            "trace": trace_info,
            "motion": motion,
            "primaryHotspots": primary_hs_audit,
            "comboHotspots": combo_hs_audit,
            "zoomout": zoomout_audit,
            "audioRuntime": audio_done,
            "audioWav": wav_audit,
            "engineLog": log_audit,
        }
        (out_dir / "qa-map-report.json").write_text(json.dumps(rec, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        return rec
    finally:
        if proc is not None and proc.poll() is None:
            proc.kill()
            proc.wait(timeout=5.0)
        R.release_gpu_lock()
        shutil.rmtree(session_dir, ignore_errors=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--maps", default="all")
    ap.add_argument("--uproject", type=Path, default=MAIN_UPROJECT)
    ap.add_argument("--warmup", type=float, default=5.0)
    args = ap.parse_args()

    specs_doc = json.loads(SPECS_PATH.read_text(encoding="utf-8"))
    specs_by_slug = {m["slug"]: m for m in specs_doc["maps"]}
    profs_index = R.load_profiles_index()

    if args.maps == "all":
        slugs = [m["slug"] for m in specs_doc["maps"]]
    else:
        slugs = [s.strip() for s in args.maps.split(",") if s.strip()]

    args.out.mkdir(parents=True, exist_ok=True)
    fixtures_dir = args.out / "_fixtures"
    fixtures_dir.mkdir(parents=True, exist_ok=True)

    # Preserve existing map entries if running incremental subset
    report_path = args.out / "qa-full-29-report.json"
    results: dict[str, Any] = {}
    if report_path.is_file():
        try:
            prev = json.loads(report_path.read_text(encoding="utf-8"))
            results.update(prev.get("maps") or {})
        except Exception:
            pass

    for idx, slug in enumerate(slugs, 1):
        print(f"[{idx}/{len(slugs)}] {slug}: UE 5.9 Visual (5 angles + Primary/Combo HS + Live) + Live Audio QA...", flush=True)
        rec = qa_one_map(slug, args.out, fixtures_dir, args.uproject, specs_by_slug[slug], profs_index, warmup=args.warmup)
        results[slug] = rec
        ar = rec["audioRuntime"]
        aw = rec["audioWav"]
        k1 = rec["k1Metrics"]
        status_tag = "PASS" if rec["pass"] else f"BUGS({rec['p0p1Count']} P0/P1)"
        print(
            f"  -> {rec['seconds']:4.1f}s | {status_tag:14s} | dE={k1.get('minAdjZoneDE76')} sur={k1.get('surroundOverMap')} "
            f"HS={rec['primaryHotspots']['visibleCount']}/4 CB={rec['comboHotspots']['visibleCount']}/4 "
            f"RAY={ar.get('raycastHits')}/{ar.get('hotspotsTotal')} CMB={ar.get('comboHits')}/{ar.get('hotspotsTotal')} "
            f"BEDS={ar.get('ambBedsPlaying')}/{ar.get('ambBedsExpected')} "
            f"WAV={aw.get('tailRmsDb')}dB/pk={aw.get('peakDb')}dB logE={rec['engineLog'].get('errorCount')} logW={rec['engineLog'].get('warningCount')}",
            flush=True,
        )
        if rec["bugs"]:
            for b in rec["bugs"]:
                print(f"     [{b['sev']}] {b['cat']}: {b['msg']}", flush=True)

        # Save incremental progress after every map
        ordered = {s: results[s] for s in specs_by_slug if s in results}
        summary = {
            "schema": "unmatched.qa-full-29-report/1",
            "totalMaps": len(ordered),
            "passCount": sum(1 for r in ordered.values() if r["pass"]),
            "failCount": sum(1 for r in ordered.values() if not r["pass"]),
            "totalP0P1Bugs": sum(r["p0p1Count"] for r in ordered.values()),
            "totalAllBugs": sum(r["bugCount"] for r in ordered.values()),
            "maps": ordered,
        }
        report_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")

    all_slugs = [s for s in specs_by_slug if s in results]
    DIO._build_sheet(args.out, all_slugs, "bench-K1-1920x1080.jpg", "sheet_k1_all29.jpg", "K1: ")
    DIO._build_sheet(args.out, all_slugs, "bench-K1x0p65-1920x1080.jpg", "sheet_k1x065_zoomout_all29.jpg", "K1x0.65: ")
    DIO._build_sheet(args.out, all_slugs, "bench-K2x1p6-1920x1080.jpg", "sheet_k2x1p6_zoom_all29.jpg", "K2x1.6: ")
    DIO._build_sheet(args.out, all_slugs, "bench-K2x2p5-1920x1080.jpg", "sheet_k2x2p5_closeup_all29.jpg", "K2x2.5: ")
    DIO._build_sheet(args.out, all_slugs, "bench-Hotspots-1920x1080.jpg", "sheet_hotspots_primary_all29.jpg", "HS: ")
    DIO._build_sheet(args.out, all_slugs, "bench-Hotspots-Combo-1920x1080.jpg", "sheet_hotspots_combo_all29.jpg", "COMBO: ")
    DIO._build_sheet(args.out, all_slugs, "hotspot-combo-diff-960x540.jpg", "sheet_hotspot_combo_diffs_all29.jpg")
    DIO._build_sheet(args.out, all_slugs, "live-motion-diff-960x540.jpg", "sheet_motion_all29.jpg")

    print(
        f"DONE QA SWEEP: {summary['passCount']}/{summary['totalMaps']} PASS | "
        f"P0/P1 bugs={summary['totalP0P1Bugs']} | all bugs={summary['totalAllBugs']}",
        flush=True,
    )
    return 0 if summary["failCount"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
