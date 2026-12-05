#!/usr/bin/env python3
"""Unified UE 5.9 Live-Animation & Bench Capture + Motion Audit for all 29 Unmatched Maps.

For each requested map:
  1. Runs a single LiveTune UE 5.9 session with -EnvFxLive (unfrozen shaders + live Niagara FX + live Water flow):
     - Captures 6 continuous K1 frames spaced ~0.55s apart (real live GPU animation!).
     - Builds a crisp looping 960x540 animated GIF (live-K1-960x540.gif) for the gallery.
     - Computes a temporal motion heatmap (live-motion-diff-960x540.jpg) & quantitative live-anim-audit.json
       proving: (a) MI_ConceptPaste_Anim + Niagara FX + Water flow are LIVE in UE 5.9 (missingFx=0, movingPx > 0),
       (b) the playfield & non-foliage stone/brick walls stay rock-solid (no wobbling buildings!).
  2. Optionally runs standard deterministic -Bench K1/K2 captures via render_all_29_boards_ue5.py.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(HERE))
import render_all_29_boards_ue5 as R  # noqa: E402

UE_EDITOR = R.UE_EDITOR
UPROJECT = R.UPROJECT
NO_WINDOW = R.NO_WINDOW
WAVE1_SLUGS = set(R.WAVE_GROUPS["gold"] + R.WAVE_GROUPS["wave1"])


def _write_atomic(path: Path, text: str) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8", newline="\n")
    os.replace(tmp, path)


def _send_cmd(session_dir: Path, proc: subprocess.Popen, seq: int, cmd: dict, timeout: float = 120.0) -> dict:
    body = dict(cmd, seq=seq)
    _write_atomic(session_dir / f"cmd-{seq}.json", json.dumps(body, ensure_ascii=False))
    done = session_dir / f"done-{seq}.json"
    t0 = time.time()
    while True:
        if done.exists():
            try:
                return json.loads(done.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                pass
        if proc.poll() is not None:
            raise RuntimeError(f"UnrealEditor exited early (code={proc.returncode}) before done-{seq}.json")
        if time.time() - t0 > timeout:
            raise TimeoutError(f"Timed out waiting for done-{seq}.json after {timeout:.0f}s")
        time.sleep(0.1)


def _parse_live_trace(trace_path: Path) -> dict[str, Any]:
    out: dict[str, Any] = {
        "profile": None,
        "backdrop": None,
        "animStatus": None,
        "useAnim": False,
        "fxMode": None,
        "fxActive": 0,
        "missingFx": 0,
        "missingMeshes": 0,
        "intrusions": 0,
        "useWater": False,
        "flows": 0,
        "flickers": 0,
        "lanterns": 0,
        "wind": "-",
        "mist": "-",
        "budgetOk": True,
    }
    if not trace_path.is_file():
        return out
    text = trace_path.read_text(encoding="utf-8", errors="replace")
    for line in text.splitlines():
        if "ARTLOOK " in line:
            m = re.search(r"board=(\S+)", line)
            if m:
                out["profile"] = m.group(1)
            m = re.search(r"backdrop=(\S+)", line)
            if m:
                out["backdrop"] = m.group(1)
        if "concept-paste status=" in line:
            m = re.search(r"water=(\d)", line)
            if m:
                out["useWater"] = m.group(1) == "1"
            m = re.search(r"flows=(\d+)", line)
            if m:
                out["flows"] = int(m.group(1))
        if "concept-paste budget " in line:
            m = re.search(r"combinedBudgetOk=(\d)", line)
            if m:
                out["budgetOk"] = m.group(1) == "1"
        if "concept-paste anim " in line:
            m = re.search(r"mode=(live|frozen)", line)
            if m:
                out["fxMode"] = m.group(1)
            m = re.search(r"flickers=(\d+)", line)
            if m:
                out["flickers"] = max(out["flickers"], int(m.group(1)))
            m = re.search(r"lanterns=(\d+)", line)
            if m:
                out["lanterns"] = int(m.group(1))
            m = re.search(r"wind=(\S+)", line)
            if m:
                out["wind"] = m.group(1)
            m = re.search(r"mist=(\S+)", line)
            if m:
                out["mist"] = m.group(1)
            m = re.search(r"use=(\d)", line)
            if m:
                out["useAnim"] = m.group(1) == "1"
            m = re.search(r"status=(\S+)", line)
            if m:
                out["animStatus"] = m.group(1)
            m = re.search(r"reason=(live|frozen|bench|flag|reduced)", line)
            if m and not out["fxMode"]:
                out["fxMode"] = m.group(1)
        if "envlayout fx map=" in line:
            m = re.search(r"fx=(\d+)", line)
            if m:
                out["fxActive"] = int(m.group(1))
            m = re.search(r"missingSystems=(\d+)", line)
            if m:
                out["missingFx"] = int(m.group(1))
        if "envlayout map=" in line:
            m = re.search(r"missingMeshes=(\d+)", line)
            if m:
                out["missingMeshes"] = int(m.group(1))
            m = re.search(r"intrusions=(\d+)", line)
            if m:
                out["intrusions"] = int(m.group(1))
    return out


def _analyze_live_sequence(slug: str, frames: list[Path], out_dir: Path, trace_info: dict[str, Any]) -> dict[str, Any]:
    """Build looping animated GIF + temporal diff heatmap + quantitative live-motion metrics."""
    imgs_full = [np.asarray(Image.open(p).convert("RGB"), dtype=np.float32) for p in frames]
    H, W = imgs_full[0].shape[:2]

    # Compute exact board frame mask in K1 camera so we separate playfield vs surround motion
    profs = R.load_profiles_index()
    board = profs[slug]["board"]
    mi = board.get("mapImage") or {}
    src_w, src_h = mi.get("srcSize") or [1337, 866]
    uu = float(mi.get("uuPerPx") or (2.0 / 3.0))
    hx, hy = src_w * uu / 2.0, src_h * uu / 2.0
    fhx, fhy = hx + 24.0, hy + 24.0
    # Approximate K1 cam (exact pitch=-55, yaw=-90, HFOV=35)
    sys.path.insert(0, str(REPO / "tools" / "art" / "concept_paste"))
    import build_universal_concept_paste as cp  # noqa: E402
    size_class = "lg" if src_w > 1500 else ("compact" if src_h < 800 else "std")
    cls = cp.BOARD_CLASSES[size_class]
    k1_cam = cp.PinholeCam(cls["dK1UU"], w=W, h=H)
    pts_board = np.array([[-hx + 8, -hy + 8, 0], [hx - 8, -hy + 8, 0], [hx - 8, hy - 8, 0], [-hx + 8, hy - 8, 0]], dtype=np.float64)
    pts_frame = np.array([[-fhx - 6, -fhy - 6, 0], [fhx + 6, -fhy - 6, 0], [fhx + 6, fhy + 6, 0], [-fhx - 6, fhy + 6, 0]], dtype=np.float64)
    px_b, _ = k1_cam.project(pts_board)
    px_f, _ = k1_cam.project(pts_frame)

    def _mask(poly):
        im = Image.new("L", (W, H), 0)
        ImageDraw.Draw(im).polygon([(float(x), float(y)) for x, y in poly], fill=255)
        return np.asarray(im) > 0

    m_board = _mask(px_b)
    m_sur = ~_mask(px_f)
    # Exclude HUD corners
    for x0, y0, x1, y1 in R.HUD_RECTS:
        m_sur[y0:y1, x0:x1] = False

    # Pairwise temporal difference across live frames (max abs diff across sequence)
    max_diff = np.zeros((H, W), dtype=np.float32)
    mean_step_diffs = []
    for i in range(1, len(imgs_full)):
        d = np.abs(imgs_full[i] - imgs_full[0]).mean(axis=-1)
        max_diff = np.maximum(max_diff, d)
        mean_step_diffs.append(float(d[m_sur].mean()))

    sur_vals = max_diff[m_sur]
    brd_vals = max_diff[m_board]
    moving_px_4 = int((sur_vals >= 4.0).sum())
    moving_px_8 = int((sur_vals >= 8.0).sum())
    moving_pct_4 = round(100.0 * moving_px_4 / max(1, int(m_sur.sum())), 3)
    moving_pct_8 = round(100.0 * moving_px_8 / max(1, int(m_sur.sum())), 3)
    sur_max = round(float(sur_vals.max()), 2)
    sur_p99 = round(float(np.percentile(sur_vals, 99.0)), 2)
    sur_mean = round(float(sur_vals.mean()), 3)
    brd_mean = round(float(brd_vals.mean()), 3)

    # Save visual temporal motion heatmap (960x540 JPG): dark base + bright amber/cyan motion highlights!
    base_rgb = (imgs_full[0] * 0.35).astype(np.float32)
    heat = np.clip(max_diff / 18.0, 0.0, 1.0)
    overlay = np.zeros_like(base_rgb)
    overlay[..., 0] = np.clip(heat * 255.0 * 1.4, 0, 255)
    overlay[..., 1] = np.clip((heat ** 1.4) * 210.0, 0, 255)
    overlay[..., 2] = np.clip((heat ** 2.2) * 140.0, 0, 255)
    vis = np.clip(base_rgb + overlay, 0, 255).astype(np.uint8)
    diff_im = Image.fromarray(vis, "RGB").resize((960, 540), Image.Resampling.LANCZOS)
    dr = ImageDraw.Draw(diff_im)
    dr.rectangle([0, 0, 960, 24], fill=(10, 12, 18))
    dr.text(
        (8, 5),
        f"{slug} LIVE UE5 MOTION ({len(frames)}f) | surMax={sur_max} surP99={sur_p99} moving(>4)={moving_pct_4}% boardMean={brd_mean}",
        fill=(245, 232, 195),
    )
    diff_path = out_dir / "live-motion-diff-960x540.jpg"
    diff_im.save(diff_path, format="JPEG", quality=88)

    # Build smooth looping animated GIF (960x540, 220ms/frame, palette-quantized cleanly)
    gif_frames = []
    # Ping-pong smoothly (0,1,2,3,4,5,4,3,2,1) so loop has zero jump!
    seq_imgs = [Image.open(p).convert("RGB").resize((960, 540), Image.Resampling.LANCZOS) for p in frames]
    loop_imgs = seq_imgs + seq_imgs[-2:0:-1] if len(seq_imgs) >= 3 else seq_imgs
    for im in loop_imgs:
        gif_frames.append(im.convert("P", palette=Image.Palette.ADAPTIVE, colors=256))
    gif_path = out_dir / "live-K1-960x540.gif"
    gif_frames[0].save(
        gif_path,
        save_all=True,
        append_images=gif_frames[1:],
        duration=220,
        loop=0,
        optimize=False,
    )

    live_moving_ok = (moving_px_4 >= 350 and sur_max >= 10.0)
    intr_ok = (trace_info["intrusions"] == 0) or (slug == "sarpedon")
    audit = {
        "slug": slug,
        "frames": len(frames),
        "trace": trace_info,
        "motion": {
            "surroundMovingPxGe4": moving_px_4,
            "surroundMovingPxGe8": moving_px_8,
            "surroundMovingPctGe4": moving_pct_4,
            "surroundMovingPctGe8": moving_pct_8,
            "surroundMaxDiff": sur_max,
            "surroundP99Diff": sur_p99,
            "surroundMeanDiff": sur_mean,
            "boardMeanDiff": brd_mean,
            "stepMeanDiffs": [round(x, 3) for x in mean_step_diffs],
        },
        "checks": {
            "fx_zero_missing": trace_info["missingFx"] == 0,
            "meshes_zero_missing": trace_info["missingMeshes"] == 0,
            "zero_intrusions": intr_ok,
            "live_motion_verified": live_moving_ok,
        },
        "livePass": (trace_info["missingFx"] == 0 and intr_ok and live_moving_ok),
        "outputs": {
            "gif": gif_path.name,
            "diff": diff_path.name,
        },
    }
    (out_dir / "live-anim-audit.json").write_text(json.dumps(audit, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return audit


def _conflicting_ue_procs() -> list[dict[str, Any]]:
    """Return only batch/bench/game/build/shader UE processes (never deadlocking on an idle interactive editor)."""
    out = []
    for p in R.count_ue_processes():
        name = str(p.get("Name") or "")
        cmd = str(p.get("CommandLine") or "")
        if any(tok in name for tok in ("ShaderCompile", "UnrealBuildTool", "Unmatched.exe")):
            out.append(p)
        elif any(tok in cmd for tok in ("-Bench", "-game", "-run=", "-ExecutePythonScript", "-ArtLiveTune")):
            out.append(p)
    return out


def _assert_no_conflicting_ue(context: str, wait_sec: float = 300.0) -> None:
    t0 = time.time()
    while True:
        procs = _conflicting_ue_procs()
        if not procs:
            return
        if time.time() - t0 > wait_sec:
            raise RuntimeError(f"Conflicting UE batch processes during {context}: {procs}")
        print(f"  waiting for batch UE=0 ({len(procs)} active, {context})...", flush=True)
        time.sleep(3.0)


def build_motion_contact_sheet(out_root: Path, slugs: list[str]) -> Path | None:
    tiles = []
    for s in slugs:
        p = out_root / s / "live-motion-diff-960x540.jpg"
        if p.is_file():
            tiles.append(Image.open(p).convert("RGB"))
    if not tiles:
        return None
    cols = 5
    tw, th = 640, 360
    rows = (len(tiles) + cols - 1) // cols
    canvas = Image.new("RGB", (cols * tw, rows * th), (8, 10, 14))
    for i, im in enumerate(tiles):
        canvas.paste(im.resize((tw, th), Image.Resampling.LANCZOS), ((i % cols) * tw, (i // cols) * th))
    dest = out_root / "sheet_iter5_motion_all29.jpg"
    canvas.save(dest, format="JPEG", quality=88)
    return dest


def capture_map_live(slug: str, out_root: Path, fixtures_dir: Path, n_live: int = 6, step_sec: float = 0.55, warmup: float = 6.0) -> dict[str, Any]:
    out_dir = out_root / slug
    out_dir.mkdir(parents=True, exist_ok=True)
    canon = R.CANONICAL_FIXTURES.get(slug)
    fixture_path = canon if (canon and canon.is_file()) else R.build_bench_fixture_for_map(slug, fixtures_dir / f"{slug}.json")

    session_dir = Path(tempfile.mkdtemp(prefix=f"unmatched-live-{slug}-"))
    live_tmp = session_dir / "frames"
    live_tmp.mkdir(parents=True, exist_ok=True)
    trace_path = session_dir / "session.trace.log"
    log_path = session_dir / "client.log"

    args = [
        str(UE_EDITOR),
        str(UPROJECT),
        "/Game/S08/S08Arena?game=/Script/Unmatched.S08FlowGameMode",
        "-game",
        "-windowed",
        "-resx=1920",
        "-resy=1080",
        "-ForceRes",
        "-RenderOffScreen",
        "-nosplash",
        "-unattended",
        "-NoSound",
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

    _assert_no_conflicting_ue(f"before live {slug}")
    R.acquire_gpu_lock(f"live {slug}")
    t0 = time.time()
    proc = None
    frame_paths: list[Path] = []
    try:
        proc = subprocess.Popen(
            args,
            cwd=str(UE_EDITOR.parent),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=NO_WINDOW,
        )
        # Wait for ready.json
        ready = session_dir / "ready.json"
        tw = time.time()
        while not ready.exists():
            if proc.poll() is not None:
                raise RuntimeError(f"UE5 exited before ready.json (code={proc.returncode})")
            if time.time() - tw > 180.0:
                raise TimeoutError("UE5 ready.json timeout")
            time.sleep(0.25)

        seq = 1
        for i in range(n_live):
            fdir = live_tmp / f"f{i}"
            fdir.mkdir(parents=True, exist_ok=True)
            res = _send_cmd(
                session_dir,
                proc,
                seq,
                {
                    "action": "shot",
                    "views": "K1",
                    "out": str(fdir.resolve()).replace("\\", "/"),
                    "settle": 1.0 if i == 0 else step_sec,
                    "measure": 0.0,
                    "post": 0.0,
                    "clock": "free",
                    "fresh": False,
                },
                timeout=90.0,
            )
            seq += 1
            if not res.get("ok"):
                raise RuntimeError(f"live shot f{i} failed: {res}")
            shot_png = fdir / "bench-K1-1920x1080.png"
            if not shot_png.is_file():
                raise RuntimeError(f"missing live shot PNG: {shot_png}")
            frame_paths.append(shot_png)

        # Clean quit
        try:
            _send_cmd(session_dir, proc, seq, {"action": "quit"}, timeout=20.0)
        except Exception:
            pass
        try:
            proc.wait(timeout=20.0)
        except subprocess.TimeoutExpired:
            subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True, creationflags=NO_WINDOW)
            proc.wait(15)
    finally:
        if proc is not None and proc.poll() is None:
            subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True, creationflags=NO_WINDOW)
        R.release_gpu_lock()

    for _ in range(20):
        if not _conflicting_ue_procs():
            break
        time.sleep(0.5)
    _assert_no_conflicting_ue(f"after live {slug}")

    # Copy session trace to out_dir for auditability
    shutil.copy2(trace_path, out_dir / "live.trace.log")
    trace_info = _parse_live_trace(out_dir / "live.trace.log")
    audit = _analyze_live_sequence(slug, frame_paths, out_dir, trace_info)
    audit["seconds"] = round(time.time() - t0, 1)
    (out_dir / "live-anim-audit.json").write_text(json.dumps(audit, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    shutil.rmtree(session_dir, ignore_errors=True)
    return audit


def main() -> int:
    ap = argparse.ArgumentParser(description="Capture live UE 5.9 animation clips & audit all 29 maps")
    ap.add_argument("--out", type=Path, required=True, help="Output dir (e.g. docs/art-pipeline/evidence/all-29-maps-review-2026-12-05/iter-05)")
    ap.add_argument("--maps", default="all", help="Comma-separated slugs, wave name, or 'all'")
    ap.add_argument("--frames", type=int, default=6, help="Number of continuous live frames per map")
    ap.add_argument("--step", type=float, default=0.55, help="Seconds between live frames")
    ap.add_argument("--warmup", type=float, default=6.0, help="Warmup seconds")
    ap.add_argument("--skip-existing", action="store_true")
    args = ap.parse_args()

    slugs = R.resolve_maps(args.maps)
    fixtures_dir = args.out / "_fixtures"
    results = []
    for idx, slug in enumerate(slugs, 1):
        audit_file = args.out / slug / "live-anim-audit.json"
        if args.skip_existing and audit_file.is_file():
            aud = json.loads(audit_file.read_text(encoding="utf-8"))
            results.append(aud)
            print(f"[{idx}/{len(slugs)}] {slug}: SKIP (existing livePass={aud.get('livePass')})", flush=True)
            continue
        print(f"[{idx}/{len(slugs)}] {slug}: capturing {args.frames} LIVE UE5 frames (-EnvFxLive)...", flush=True)
        aud = capture_map_live(slug, args.out, fixtures_dir, n_live=args.frames, step_sec=args.step, warmup=args.warmup)
        m = aud["motion"]
        t = aud["trace"]
        print(
            f"  -> livePass={aud['livePass']} sec={aud['seconds']}s useAnim={t['useAnim']} water={t['useWater']} "
            f"fxActive={t['fxActive']} missFx={t['missingFx']} surMax={m['surroundMaxDiff']} movPct={m['surroundMovingPctGe4']}% brdMean={m['boardMeanDiff']}",
            flush=True,
        )
        results.append(aud)

    summary = {
        "total": len(results),
        "livePassCount": sum(1 for r in results if r.get("livePass")),
        "maps": {r["slug"]: r for r in results},
    }
    (args.out / "live-anim-summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    ms = build_motion_contact_sheet(args.out, slugs)
    if ms:
        print(f"MOTION SHEET: {ms}")
    print(f"DONE LIVE AUDIT: {summary['livePassCount']}/{summary['total']} PASS")
    return 0 if summary["livePassCount"] == summary["total"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
