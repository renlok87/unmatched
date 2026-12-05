#!/usr/bin/env python3
"""Unified UE 5.9 Single-Session Capture & Audit for all 29 Diorama Maps (Iter-06+).

In ONE LiveTune (-EnvFxLive) UE 5.9 session per map, captures:
  1. 6 continuous live K1 frames -> bench-K1-1920x1080.jpg + live-K1-960x540.gif + live-motion-diff-960x540.jpg
  2. Clean K2x1.6 shot -> bench-K2x1.6-1920x1080.jpg (+ K2x2.5 on Wave 0/1)
  3. Interactive Hotspot Burst proof (LiveTune hotspot="all") -> bench-Hotspots-1920x1080.jpg
     + hotspot-diff-960x540.jpg (visual diff vs clean K1 with hotspot target circles)
     + hotspot-proof-audit.json (per-hotspot burst visibility + playfield zero-leak check!)
  4. Full readability metrics (metrics.json: sur/map, dE76, D4edge, D3, mapClipPct, fxActive, missingFx, userMissing, intrusions)
  5. Contact sheets: sheet_k1_all29.jpg, sheet_hotspots_all29.jpg, sheet_hotspot_diffs_all29.jpg, sheet_motion_all29.jpg.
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
sys.path.insert(0, str(REPO / "tools/art/map_surface"))
import capture_all_29_live_and_bench as LIVE  # noqa: E402
import render_all_29_boards_ue5 as R  # noqa: E402

DEFAULT_UPROJECT = Path(r"C:\tmp\um-diorama-build\unreal\Unmatched\Unmatched.uproject")
SPECS_PATH = REPO / "docs/art-pipeline/map-vfx-interactivity-29/map-vfx-specs.json"
WAVE1_SLUGS = set(R.WAVE_GROUPS["gold"] + R.WAVE_GROUPS["wave1"])


def _parse_diorama_trace(trace_path: Path) -> dict[str, Any]:
    base = LIVE._parse_live_trace(trace_path)
    base["userMissing"] = 0
    base["hotspotsLoaded"] = 0
    base["hotspotsBenchSpawned"] = 0
    base["hotspotsBenchIds"] = []
    if not trace_path.is_file():
        return base
    text = trace_path.read_text(encoding="utf-8", errors="replace")
    for line in text.splitlines():
        if "envlayout fx map=" in line:
            m = re.search(r"userMissing=(\d+)", line)
            if m:
                base["userMissing"] = max(base["userMissing"], int(m.group(1)))
        if "DIORAMA hotspots " in line or "DIORAMA load " in line:
            m = re.search(r"(?:count|hotspots)=(\d+)", line)
            if m:
                base["hotspotsLoaded"] = max(base["hotspotsLoaded"], int(m.group(1)))
        if "DIORAMA bench-hotspot " in line:
            m = re.search(r"spawned=(\d+)", line)
            if m:
                base["hotspotsBenchSpawned"] = max(base["hotspotsBenchSpawned"], int(m.group(1)))
            mi = re.search(r"ids=(\S+)", line)
            if mi:
                base["hotspotsBenchIds"] = [x for x in mi.group(1).split(",") if x and x != "-"]
    return base


def _analyze_hotspot_proof(
    slug: str,
    clean_png: Path,
    hot_png: Path,
    out_dir: Path,
    map_spec: dict[str, Any],
    trace_info: dict[str, Any],
) -> dict[str, Any]:
    im_clean = np.asarray(Image.open(clean_png).convert("RGB"), dtype=np.float32)
    im_hot = np.asarray(Image.open(hot_png).convert("RGB"), dtype=np.float32)
    H, W = im_clean.shape[:2]
    diff = np.abs(im_hot - im_clean).mean(axis=-1)

    # Playfield vs surround mask (same K1 projection as LIVE._analyze_live_sequence)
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

    # Measure visible burst activity inside each hotspot's projected circle (R=95 px on 1920x1080)
    yy, xx = np.ogrid[:H, :W]
    per_hs = []
    visible_count = 0
    for hs in map_spec["hotspots"]:
        u, v = hs["screenUV"]
        cx, cy = u * W, v * H
        reg = (xx - cx) ** 2 + (yy - cy) ** 2 <= 95.0 ** 2
        vals = diff[reg]
        max_d = round(float(vals.max()), 2) if vals.size else 0.0
        px_ge6 = int((vals >= 6.0).sum()) if vals.size else 0
        px_ge12 = int((vals >= 12.0).sum()) if vals.size else 0
        vis = (max_d >= 12.0 and px_ge6 >= 40)
        if vis:
            visible_count += 1
        per_hs.append({
            "id": hs["id"],
            "labelRu": hs["labelRu"],
            "screenUV": hs["screenUV"],
            "maxDiff": max_d,
            "activePxGe6": px_ge6,
            "activePxGe12": px_ge12,
            "visible": vis,
        })

    # Visual hotspot burst heatmap overlay (960x540 JPG) with golden/green target circles
    base_rgb = (im_hot * 0.42).astype(np.float32)
    heat = np.clip(diff / 22.0, 0.0, 1.0)
    ov = np.zeros_like(base_rgb)
    ov[..., 0] = np.clip(heat * 255.0 * 1.5, 0, 255)
    ov[..., 1] = np.clip((heat ** 1.1) * 230.0, 0, 255)
    ov[..., 2] = np.clip((heat ** 1.8) * 180.0, 0, 255)
    vis_im = Image.fromarray(np.clip(base_rgb + ov, 0, 255).astype(np.uint8), "RGB").resize((960, 540), Image.Resampling.LANCZOS)
    dr = ImageDraw.Draw(vis_im)
    for i, ph in enumerate(per_hs, 1):
        px, py = ph["screenUV"][0] * 960.0, ph["screenUV"][1] * 540.0
        col = (70, 255, 130) if ph["visible"] else (255, 80, 80)
        r = 26
        dr.ellipse([px - r, py - r, px + r, py + r], outline=col, width=2)
        tag = f"{i}:{ph['id'].split('-', 2)[-1]} ({ph['maxDiff']:.0f})"
        tx = min(max(4, px - 36), 960 - 150)
        ty = min(max(24, py - r - 14), 540 - 16)
        dr.rectangle([tx - 2, ty - 1, tx + len(tag) * 6 + 4, ty + 12], fill=(8, 10, 16))
        dr.text((tx, ty), tag, fill=col)
    dr.rectangle([0, 0, 960, 24], fill=(10, 12, 18))
    dr.text(
        (8, 5),
        f"{slug} HOTSPOT BURSTS | spawned={trace_info['hotspotsBenchSpawned']}/4 vis={visible_count}/4 brdDiff={playfield_mean_diff}",
        fill=(245, 232, 195),
    )
    diff_path = out_dir / "hotspot-diff-960x540.jpg"
    vis_im.save(diff_path, format="JPEG", quality=88)

    # Save full-res bench-Hotspots-1920x1080.jpg
    hot_jpg = out_dir / "bench-Hotspots-1920x1080.jpg"
    Image.open(hot_png).convert("RGB").save(hot_jpg, format="JPEG", quality=92)

    hs_pass = (
        trace_info["hotspotsBenchSpawned"] == 4
        and visible_count >= 3
        and playfield_mean_diff <= 2.5
    )
    audit = {
        "slug": slug,
        "spawned": trace_info["hotspotsBenchSpawned"],
        "visibleCount": visible_count,
        "playfieldMeanDiff": playfield_mean_diff,
        "playfieldP99Diff": playfield_p99_diff,
        "hotspots": per_hs,
        "hotspotPass": hs_pass,
        "outputs": {"hotspotsJpg": hot_jpg.name, "diffJpg": diff_path.name},
    }
    (out_dir / "hotspot-proof-audit.json").write_text(json.dumps(audit, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return audit


def capture_one_map(
    slug: str,
    out_root: Path,
    fixtures_dir: Path,
    uproject: Path,
    map_spec: dict[str, Any],
    profs_index: dict[str, dict[str, Any]],
    n_live: int = 6,
    step_sec: float = 0.55,
    warmup: float = 5.5,
) -> dict[str, Any]:
    out_dir = out_root / slug
    out_dir.mkdir(parents=True, exist_ok=True)
    canon = R.CANONICAL_FIXTURES.get(slug)
    fixture_path = canon if (canon and canon.is_file()) else R.build_bench_fixture_for_map(slug, fixtures_dir / f"{slug}.json")

    session_dir = Path(tempfile.mkdtemp(prefix=f"unmatched-diorama-{slug}-"))
    live_tmp = session_dir / "frames"
    live_tmp.mkdir(parents=True, exist_ok=True)
    trace_path = session_dir / "session.trace.log"
    log_path = session_dir / "client.log"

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

    LIVE._assert_no_conflicting_ue(f"before diorama {slug}")
    R.acquire_gpu_lock(f"diorama {slug}")
    t0 = time.time()
    proc = None
    frame_paths: list[Path] = []
    hot_png: Path | None = None
    k2_png: Path | None = None
    k25_png: Path | None = None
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
        # 1. Capture 6 continuous LIVE frames
        for i in range(n_live):
            fdir = live_tmp / f"f{i}"
            fdir.mkdir(parents=True, exist_ok=True)
            res = LIVE._send_cmd(
                session_dir, proc, seq,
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

        # 2. Capture Interactive Hotspot Bursts (LiveTune hotspot="all")
        hdir = live_tmp / "hotspots"
        hdir.mkdir(parents=True, exist_ok=True)
        res_h = LIVE._send_cmd(
            session_dir, proc, seq,
            {
                "action": "shot",
                "views": "K1",
                "hotspot": "all",
                "out": str(hdir.resolve()).replace("\\", "/"),
                "settle": 0.35,
                "measure": 0.0,
                "post": 0.0,
                "clock": "free",
                "fresh": False,
            },
            timeout=90.0,
        )
        seq += 1
        if not res_h.get("ok"):
            raise RuntimeError(f"hotspot shot failed: {res_h}")
        hot_png = hdir / "bench-K1-1920x1080.png"
        if not hot_png.is_file():
            raise RuntimeError(f"missing hotspot shot PNG: {hot_png}")

        # 3. Capture K2x1.6 (+ K2x2.5 on Wave 0/1) in same session!
        k2dir = live_tmp / "k2"
        k2dir.mkdir(parents=True, exist_ok=True)
        k2_views = "K2x1.6+K2x2.5" if slug in WAVE1_SLUGS else "K2x1.6"
        res_k2 = LIVE._send_cmd(
            session_dir, proc, seq,
            {
                "action": "shot",
                "views": k2_views,
                "out": str(k2dir.resolve()).replace("\\", "/"),
                "settle": 1.2,
                "measure": 0.0,
                "post": 0.0,
                "clock": "free",
                "fresh": False,
            },
            timeout=90.0,
        )
        seq += 1
        if res_k2.get("ok"):
            p16 = k2dir / "bench-K2x1.6-1920x1080.png"
            if p16.is_file():
                k2_png = p16
            p25 = k2dir / "bench-K2x2.5-1920x1080.png"
            if p25.is_file():
                k25_png = p25

        try:
            LIVE._send_cmd(session_dir, proc, seq, {"action": "quit"}, timeout=20.0)
        except Exception:
            pass
        try:
            proc.wait(timeout=20.0)
        except subprocess.TimeoutExpired:
            subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True, creationflags=LIVE.NO_WINDOW)
            proc.wait(15)
    finally:
        if proc is not None and proc.poll() is None:
            subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True, creationflags=LIVE.NO_WINDOW)
        R.release_gpu_lock()

    for _ in range(20):
        if not LIVE._conflicting_ue_procs():
            break
        time.sleep(0.5)
    LIVE._assert_no_conflicting_ue(f"after diorama {slug}")

    # Copy trace & save clean K1 + K2 JPEGs
    shutil.copy2(trace_path, out_dir / "live.trace.log")
    trace_info = _parse_diorama_trace(out_dir / "live.trace.log")

    k1_jpg = out_dir / "bench-K1-1920x1080.jpg"
    Image.open(frame_paths[0]).convert("RGB").save(k1_jpg, format="JPEG", quality=92)
    if k2_png:
        Image.open(k2_png).convert("RGB").save(out_dir / "bench-K2x1.6-1920x1080.jpg", format="JPEG", quality=92)
    if k25_png:
        Image.open(k25_png).convert("RGB").save(out_dir / "bench-K2x2.5-1920x1080.jpg", format="JPEG", quality=92)

    # Readability metrics on K1
    shot_meta = R.parse_trace_summary(out_dir / "live.trace.log")
    smeta_k1 = (shot_meta.get("shots") or {}).get("K1")
    if smeta_k1:
        view_m = R.measure_board_view(slug, frame_paths[0], smeta_k1, profs_index[slug])
    else:
        view_m = {}
    metrics_doc = {
        "slug": slug,
        "trace": shot_meta,
        "dioramaTrace": trace_info,
        "views": {"K1": view_m},
    }
    (out_dir / "metrics.json").write_text(json.dumps(metrics_doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")

    # Live animation audit + GIF + motion diff
    live_audit = LIVE._analyze_live_sequence(slug, frame_paths, out_dir, trace_info)
    # Hotspot burst proof audit + diff
    hs_audit = _analyze_hotspot_proof(slug, frame_paths[-1], hot_png, out_dir, map_spec, trace_info)

    elapsed = round(time.time() - t0, 1)
    live_audit["seconds"] = elapsed
    live_audit["hotspotAudit"] = hs_audit
    (out_dir / "live-anim-audit.json").write_text(json.dumps(live_audit, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")

    shutil.rmtree(session_dir, ignore_errors=True)
    return {
        "slug": slug,
        "seconds": elapsed,
        "livePass": live_audit["livePass"],
        "hotspotPass": hs_audit["hotspotPass"],
        "trace": trace_info,
        "motion": live_audit["motion"],
        "hotspot": hs_audit,
        "readability": view_m.get("gates") or {},
        "ratios": view_m.get("ratios") or {},
        "delta": view_m.get("delta") or {},
    }


def _build_sheet(out_root: Path, slugs: list[str], rel_file: str, dest_name: str, label_prefix: str = "") -> Path | None:
    tiles = []
    for s in slugs:
        p = out_root / s / rel_file
        if p.is_file():
            im = Image.open(p).convert("RGB").resize((640, 360), Image.Resampling.LANCZOS)
            if label_prefix:
                dr = ImageDraw.Draw(im)
                dr.rectangle([0, 0, 220, 20], fill=(8, 10, 16))
                dr.text((6, 4), f"{label_prefix}{s}", fill=(245, 232, 195))
            tiles.append(im)
    if not tiles:
        return None
    cols = 5 if len(tiles) >= 10 else min(len(tiles), 2)
    tw, th = 640, 360
    rows = (len(tiles) + cols - 1) // cols
    canvas = Image.new("RGB", (cols * tw, rows * th), (8, 10, 14))
    for i, im in enumerate(tiles):
        canvas.paste(im, ((i % cols) * tw, (i // cols) * th))
    dest = out_root / dest_name
    canvas.save(dest, format="JPEG", quality=88)
    return dest


def main() -> int:
    ap = argparse.ArgumentParser(description="Single-session UE 5.9 Diorama Live + Hotspot Burst Capture & Audit")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--maps", default="all")
    ap.add_argument("--uproject", type=Path, default=DEFAULT_UPROJECT)
    ap.add_argument("--frames", type=int, default=6)
    ap.add_argument("--step", type=float, default=0.55)
    ap.add_argument("--warmup", type=float, default=5.5)
    ap.add_argument("--skip-existing", action="store_true")
    args = ap.parse_args()

    if not args.uproject.is_file():
        print(f"ERROR: uproject not found: {args.uproject}", file=sys.stderr)
        return 2

    specs_doc = json.loads(SPECS_PATH.read_text(encoding="utf-8"))
    specs_by_slug = {m["slug"]: m for m in specs_doc["maps"]}
    profs_index = R.load_profiles_index()
    slugs = R.resolve_maps(args.maps)
    fixtures_dir = args.out / "_fixtures"
    args.out.mkdir(parents=True, exist_ok=True)

    results = []
    for idx, slug in enumerate(slugs, 1):
        hs_file = args.out / slug / "hotspot-proof-audit.json"
        la_file = args.out / slug / "live-anim-audit.json"
        if args.skip_existing and hs_file.is_file() and la_file.is_file():
            la = json.loads(la_file.read_text(encoding="utf-8"))
            ha = json.loads(hs_file.read_text(encoding="utf-8"))
            results.append({"slug": slug, "livePass": la.get("livePass"), "hotspotPass": ha.get("hotspotPass"),
                            "trace": la.get("trace", {}), "motion": la.get("motion", {}), "hotspot": ha})
            print(f"[{idx}/{len(slugs)}] {slug}: SKIP (live={la.get('livePass')} hs={ha.get('hotspotPass')})", flush=True)
            continue

        print(f"[{idx}/{len(slugs)}] {slug}: capturing LIVE + HOTSPOTS + K2 in UE 5.9...", flush=True)
        res = capture_one_map(
            slug, args.out, fixtures_dir, args.uproject, specs_by_slug[slug], profs_index,
            n_live=args.frames, step_sec=args.step, warmup=args.warmup,
        )
        t = res["trace"]
        m = res["motion"]
        h = res["hotspot"]
        print(
            f"  -> {res['seconds']}s | live={res['livePass']} hs={res['hotspotPass']} "
            f"fx={t['fxActive']} missFx={t['missingFx']} uMiss={t['userMissing']} "
            f"hsSpawn={h['spawned']}/4 hsVis={h['visibleCount']}/4 brdDiff={h['playfieldMeanDiff']} "
            f"surMax={m['surroundMaxDiff']} mov={m['surroundMovingPctGe4']}%",
            flush=True,
        )
        results.append(res)

    summary = {
        "total": len(results),
        "livePassCount": sum(1 for r in results if r.get("livePass")),
        "hotspotPassCount": sum(1 for r in results if r.get("hotspotPass")),
        "zeroMissingFx": all(r.get("trace", {}).get("missingFx", 0) == 0 for r in results),
        "zeroUserMissing": all(r.get("trace", {}).get("userMissing", 0) == 0 for r in results),
        "maps": {r["slug"]: r for r in results},
    }
    (args.out / "diorama-proof-summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    _build_sheet(args.out, slugs, "bench-K1-1920x1080.jpg", "sheet_k1_all29.jpg", "K1: ")
    _build_sheet(args.out, slugs, "bench-Hotspots-1920x1080.jpg", "sheet_hotspots_all29.jpg", "HS: ")
    _build_sheet(args.out, slugs, "hotspot-diff-960x540.jpg", "sheet_hotspot_diffs_all29.jpg")
    _build_sheet(args.out, slugs, "live-motion-diff-960x540.jpg", "sheet_motion_all29.jpg")

    print(
        f"DONE DIORAMA PROOFS: live={summary['livePassCount']}/{summary['total']} "
        f"hotspots={summary['hotspotPassCount']}/{summary['total']} "
        f"zeroMissFx={summary['zeroMissingFx']} zeroUserMiss={summary['zeroUserMissing']}",
        flush=True,
    )
    return 0 if (summary["livePassCount"] == summary["total"] and summary["hotspotPassCount"] == summary["total"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
