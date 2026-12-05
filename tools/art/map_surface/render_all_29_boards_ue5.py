#!/usr/bin/env python3
"""All-29-Boards Live UE5 K1/K2 Render Capture, Quantitative Gate Measurement & Contact Sheets.

Exclusive UE5 scene/render harness for Unmatched (UE 5.9, DX12 SM6, High, Lumen, TSR 100%, 1920x1080).
Runs UnrealEditor.exe -game -Bench strictly serially (checking UE_PROCESSES=0 and holding
C:/tmp/unmatched-gpu.lock), reading live worktree S08ArtBoardProfiles.json, EnvLayouts/*.layout.json,
and /Game/ .uassets without requiring a full packaged rebuild between visual iterations.

Subcommands:
  fixtures  --out <dir> [--maps all|phase1|...]
  render    --out <dir> [--maps phase1|wave1|wave2|all|slug1,slug2] [--views K1]
            [--wave1-views K1+K2x1.6] [--warmup 14] [--settle 3] [--skip-existing]
            [--extra=-NoHeroLight] [--dry-run]
  measure   --in <dir> [--off-dir <dir>] [--maps ...] [--json <out.json>] [--md <out.md>]
  sheet     --in <dir> --out <out.jpg> [--view K1] [--cols 3] [--maps ...] [--metrics <metrics.json>]
"""
from __future__ import annotations

import argparse
import collections
import datetime as dt
import itertools
import json
import math
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFont

REPO = Path(__file__).resolve().parents[3]
UPROJECT = REPO / "unreal" / "Unmatched" / "Unmatched.uproject"
UE_EDITOR = Path(os.environ.get("UE_ROOT", r"C:\Program Files\Epic Games\UE_5.9")) / "Engine/Binaries/Win64/UnrealEditor.exe"
PROFILES_PATH = REPO / "unreal" / "Unmatched" / "Config" / "ArtBoards" / "S08ArtBoardProfiles.json"
TOPO_DIR = REPO / "backend" / "prisma" / "fixtures" / "boards"
BENCH_DIR = REPO / "unreal" / "Unmatched" / "Config" / "Bench"
TEMPLATE_FIXTURE = BENCH_DIR / "S08BenchMarmoreal.json"
RENDER_REF_PATH = REPO / "docs" / "art-pipeline" / "render-reference.json"
GPU_LOCK = Path(os.environ.get("UNMATCHED_GPU_LOCK", r"C:\tmp\unmatched-gpu.lock"))

NO_WINDOW = 0x08000000
W709 = np.array([0.2126, 0.7152, 0.0722], dtype=np.float64)
HUD_RECTS = [(1880, 0, 1920, 30), (940, 1055, 980, 1080)]

CANONICAL_FIXTURES = {
    "marmoreal": BENCH_DIR / "S08BenchMarmoreal.json",
    "sarpedon": BENCH_DIR / "S08BenchSarpedon.json",
    "baskerville-manor": BENCH_DIR / "S08BenchBaskervilleManor.json",
    "sherwood-forest": BENCH_DIR / "S08BenchSherwoodForest.json",
    "soho": BENCH_DIR / "S08BenchSoho.json",
}

WAVE_GROUPS = {
    "gold": ["marmoreal"],
    "wave1": ["soho", "baskerville-manor", "sherwood-forest", "sarpedon"],
    "wave2": ["azuchi-castle", "venice", "globe-theatre", "yukon", "yukon-1900"],
    "phase1": [
        "marmoreal",
        "soho",
        "baskerville-manor",
        "sherwood-forest",
        "sarpedon",
        "azuchi-castle",
        "venice",
        "globe-theatre",
        "yukon",
        "yukon-1900",
    ],
    "wave12": [
        "soho",
        "baskerville-manor",
        "sherwood-forest",
        "sarpedon",
        "azuchi-castle",
        "venice",
        "globe-theatre",
        "yukon",
        "yukon-1900",
    ],
    "wave3a": [
        "heorot",
        "hanging-gardens",
        "king-solomons-mine",
        "raptor-paddock",
        "t-rex-paddock",
        "hells-kitchen",
        "helicarrier",
        "navy-pier",
        "sanctum-sanctorum",
        "the-raft",
    ],
    "wave3b": [
        "kaer-morhen",
        "fayrlund-forest",
        "streets-of-novigrad",
        "naglfar",
        "sunnydale-high",
        "the-bronze",
        "santas-workshop",
    ],
    "wave4": ["mcminnville-or", "point-pleasant"],
}

ALL_29_SLUGS = (
    WAVE_GROUPS["gold"]
    + WAVE_GROUPS["wave1"]
    + WAVE_GROUPS["wave2"]
    + WAVE_GROUPS["wave3a"]
    + WAVE_GROUPS["wave3b"]
    + WAVE_GROUPS["wave4"]
)


def resolve_maps(spec: str) -> list[str]:
    if not spec or spec == "all":
        return list(ALL_29_SLUGS)
    out: list[str] = []
    for tok in [t.strip() for t in spec.split(",") if t.strip()]:
        if tok == "all":
            items = ALL_29_SLUGS
        elif tok == "wave34":
            items = WAVE_GROUPS["wave3a"] + WAVE_GROUPS["wave3b"] + WAVE_GROUPS["wave4"]
        elif tok in WAVE_GROUPS:
            items = WAVE_GROUPS[tok]
        else:
            items = [tok]
        for s in items:
            if s not in out:
                out.append(s)
    return out


# --------------------------------------------------------------------------- UE process & lock guards
def count_ue_processes() -> list[dict[str, Any]]:
    ps = (
        "Get-CimInstance Win32_Process | "
        "Where-Object { $_.Name -match 'UnrealEditor|Unmatched\\.exe|UnrealBuildTool|UBT|ShaderCompile' } | "
        "Select-Object ProcessId,Name,CommandLine | ConvertTo-Json -Compress"
    )
    res = subprocess.run(
        ["powershell", "-NoProfile", "-Command", ps],
        capture_output=True,
        text=True,
        creationflags=NO_WINDOW,
    )
    raw = (res.stdout or "").strip()
    if not raw:
        return []
    parsed = json.loads(raw)
    return parsed if isinstance(parsed, list) else [parsed]


def assert_no_ue_processes(context: str, wait_sec: float = 600.0) -> None:
    t0 = time.time()
    while True:
        procs = count_ue_processes()
        if not procs:
            return
        if time.time() - t0 > wait_sec:
            lines = [f"  PID={p.get('ProcessId')} {p.get('Name')}" for p in procs]
            raise RuntimeError(f"UE_PROCESSES={len(procs)} during {context} (refusing overlapping UE5):\n" + "\n".join(lines))
        print(f"  waiting for UE_PROCESSES=0 ({len(procs)} active, {context})...", flush=True)
        time.sleep(5.0)


def acquire_gpu_lock(tag: str, timeout: float = 300.0) -> None:
    GPU_LOCK.parent.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    while True:
        try:
            fd = os.open(str(GPU_LOCK), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, f"owner=UE5-RENDER-29 pid={os.getpid()} {dt.datetime.now().isoformat(timespec='seconds')} {tag}\n".encode())
            os.close(fd)
            return
        except FileExistsError:
            if time.time() - t0 > timeout:
                txt = GPU_LOCK.read_text(errors="replace").strip() if GPU_LOCK.exists() else ""
                raise RuntimeError(f"GPU lock busy > {timeout:.0f}s: {GPU_LOCK} ({txt})")
            time.sleep(2.0)


def release_gpu_lock() -> None:
    try:
        if GPU_LOCK.exists() and GPU_LOCK.read_text(errors="replace").startswith("owner=UE5-RENDER-29 "):
            GPU_LOCK.unlink()
    except OSError:
        pass


# --------------------------------------------------------------------------- Bench fixture generator
def load_profiles_index() -> dict[str, dict[str, Any]]:
    doc = json.loads(PROFILES_PATH.read_text(encoding="utf-8"))
    by_slug: dict[str, dict[str, Any]] = {}
    for b in doc["boards"]:
        fx = str(b.get("fixture") or "")
        slug = Path(fx).name.replace(".topology.json", "") if fx else b["id"]
        by_slug[slug] = {
            "board": b,
            "light": doc["lightProfiles"].get(b.get("light", ""), {}),
        }
    return by_slug


def build_bench_fixture_for_map(slug: str, out_path: Path) -> Path:
    """Create a deterministic -Bench fixture JSON for any of the 29 maps from its topology.json."""
    if slug in CANONICAL_FIXTURES and CANONICAL_FIXTURES[slug].is_file():
        return CANONICAL_FIXTURES[slug]

    topo_path = TOPO_DIR / f"{slug}.topology.json"
    if not topo_path.is_file():
        raise FileNotFoundError(f"Missing topology fixture: {topo_path}")
    topo = json.loads(topo_path.read_text(encoding="utf-8"))
    tmpl = json.loads(TEMPLATE_FIXTURE.read_text(encoding="utf-8"))
    tmpl_state = json.loads(tmpl["raw"]["data"]["gameState"]["state"])

    w = int(topo["lattice"]["width"])
    h = int(topo["lattice"]["height"])
    # Build 2D boardState.cells[y][x] exactly like GameInitializationService.buildBoardState
    grid: list[list[dict[str, Any]]] = [[{"type": "obstacle", "x": x, "y": y} for x in range(w)] for y in range(h)]
    spaces_by_xy: dict[tuple[int, int], dict[str, Any]] = {}
    start_spaces: dict[int, tuple[int, int]] = {}
    for c in topo["cells"]:
        cx, cy = int(c["x"]), int(c["y"])
        if c.get("isObstacle"):
            grid[cy][cx] = {"type": "obstacle", "x": cx, "y": cy}
            continue
        zones = list(c.get("zones") or [])
        cell: dict[str, Any] = {
            "type": "normal",
            "x": cx,
            "y": cy,
            "zones": zones,
            "zone": zones[0] if zones else "gray",
            "spaceId": c["spaceId"],
            "layout": c["layout"],
            "links": c.get("links") or [],
        }
        if c.get("start") is not None:
            cell["start"] = int(c["start"])
            start_spaces[int(c["start"])] = (cx, cy)
        grid[cy][cx] = cell
        spaces_by_xy[(cx, cy)] = cell

    # Pick deterministic start spaces for seat 0 (start 1) & seat 1 (start 2)
    ordered_starts = [start_spaces[k] for k in sorted(start_spaces)]
    all_xy = sorted(spaces_by_xy.keys())
    s0 = start_spaces.get(1) or (ordered_starts[0] if ordered_starts else all_xy[0])
    s1 = start_spaces.get(2) or (ordered_starts[1] if len(ordered_starts) > 1 else all_xy[-1])
    if s1 == s0 and len(all_xy) > 1:
        s1 = all_xy[-1]

    def bfs_place(origin: tuple[int, int], count: int, occupied: set[tuple[int, int]]) -> list[tuple[int, int]]:
        origin_zones = set(spaces_by_xy[origin].get("zones") or [])
        q = collections.deque([origin])
        seen = {origin}
        in_zone: list[tuple[int, int]] = []
        fallback: list[tuple[int, int]] = []
        while q:
            cur = q.popleft()
            if cur not in occupied:
                if origin_zones & set(spaces_by_xy[cur].get("zones") or []):
                    in_zone.append(cur)
                else:
                    fallback.append(cur)
            for ln in spaces_by_xy[cur].get("links") or []:
                nxt = (int(ln["x"]), int(ln["y"]))
                if nxt in spaces_by_xy and nxt not in seen:
                    seen.add(nxt)
                    q.append(nxt)
        picks: list[tuple[int, int]] = []
        for cand in in_zone + fallback + [xy for xy in all_xy if xy not in seen]:
            if cand not in occupied and cand not in picks:
                picks.append(cand)
                if len(picks) >= count:
                    break
        return picks

    occupied: set[tuple[int, int]] = {s0, s1}
    seat0_sk = bfs_place(s0, 3, occupied)
    occupied.update(seat0_sk)
    seat1_sk = bfs_place(s1, 1, occupied)
    occupied.update(seat1_sk)

    pos_map = {
        "f-0-hero": s0,
        "f-0-sk0": seat0_sk[0],
        "f-0-sk1": seat0_sk[1],
        "f-0-sk2": seat0_sk[2],
        "f-1-hero": s1,
        "f-1-sk0": seat1_sk[0],
    }
    fighters = []
    for f in tmpl_state["fighters"]:
        nf = dict(f)
        px, py = pos_map[f["id"]]
        nf["position"] = {"x": px, "y": py}
        fighters.append(nf)

    src_size = topo.get("source", {}).get("size") or [1337, 866]
    new_state = dict(tmpl_state)
    new_state["boardState"] = {
        "width": w,
        "height": h,
        "cells": grid,
        "doors": [],
        "fog": [],
        "tokens": [],
        "layoutFrame": {
            "srcSize": [int(src_size[0]), int(src_size[1])],
            "uuPerPx": float(topo.get("uuPerPx") or (2.0 / 3.0)),
            "spaceRadiusPx": float(topo.get("spaceRadiusPx") or 63.0),
        },
    }
    new_state["fighters"] = fighters

    gs = dict(tmpl["raw"]["data"]["gameState"])
    gs["state"] = json.dumps(new_state, separators=(",", ":"))
    doc = {
        "kind": tmpl["kind"],
        "httpStatus": tmpl["httpStatus"],
        "source": f"Generated 29-board UE5 render bench fixture for {slug} (board {topo['boardId']}) from {topo_path.name}",
        "benchViewerId": tmpl["benchViewerId"],
        "benchBoardId": topo["boardId"],
        "raw": {"data": {"gameState": gs}},
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return out_path


# --------------------------------------------------------------------------- Color / Camera / Metrics
def srgb_to_lin(c: np.ndarray) -> np.ndarray:
    c = np.clip(np.asarray(c, dtype=np.float64) / 255.0, 0.0, 1.0)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def srgb_to_lab(rgb8: np.ndarray) -> np.ndarray:
    lin = srgb_to_lin(rgb8)
    m = np.array(
        [[0.4124564, 0.3575761, 0.1804375], [0.2126729, 0.7151522, 0.0721750], [0.0193339, 0.1191920, 0.9503041]],
        dtype=np.float64,
    )
    xyz = (lin @ m.T) / np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > 216.0 / 24389.0, np.cbrt(xyz), (24389.0 / 27.0 * xyz + 16.0) / 116.0)
    L = 116.0 * f[..., 1] - 16.0
    a = 500.0 * (f[..., 0] - f[..., 1])
    b = 200.0 * (f[..., 1] - f[..., 2])
    return np.stack([L, a, b], axis=-1)


def hex_to_rgb(h: str) -> np.ndarray:
    h = h.lstrip("#")
    return np.array([int(h[i : i + 2], 16) for i in (0, 2, 4)], dtype=np.float64)


def luma8(rgb8: np.ndarray) -> np.ndarray:
    return rgb8[..., 0] * 0.2126 + rgb8[..., 1] * 0.7152 + rgb8[..., 2] * 0.0722


class Cam:
    def __init__(self, pos, pitch, yaw, w=1920, h=1080, hfov=35.0):
        p, y = math.radians(pitch), math.radians(yaw)
        self.pos = np.array(pos, dtype=np.float64)
        self.fwd = np.array([math.cos(p) * math.cos(y), math.cos(p) * math.sin(y), math.sin(p)])
        self.right = np.array([-math.sin(y), math.cos(y), 0.0])
        self.up = np.array([-math.sin(p) * math.cos(y), -math.sin(p) * math.sin(y), math.cos(p)])
        self.tan_h = math.tan(math.radians(hfov / 2.0))
        self.tan_v = self.tan_h / (w / h)
        self.w, self.h = w, h

    def project(self, pts) -> np.ndarray:
        v = np.asarray(pts, dtype=np.float64) - self.pos
        z = v @ self.fwd
        sx = (v @ self.right) / z / self.tan_h
        sy = (v @ self.up) / z / self.tan_v
        return np.c_[(sx + 1.0) / 2.0 * self.w, (1.0 - sy) / 2.0 * self.h]


def bilinear(img: np.ndarray, xy: np.ndarray) -> np.ndarray:
    h, w = img.shape[:2]
    x = np.clip(xy[:, 0] - 0.5, 0.0, w - 1.001)
    y = np.clip(xy[:, 1] - 0.5, 0.0, h - 1.001)
    x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
    fx, fy = (x - x0)[:, None], (y - y0)[:, None]
    return (
        (img[y0, x0] * (1.0 - fx) + img[y0, x0 + 1] * fx) * (1.0 - fy)
        + (img[y0 + 1, x0] * (1.0 - fx) + img[y0 + 1, x0 + 1] * fx) * fy
    )


def poly_mask(size: tuple[int, int], poly: list[tuple[float, float]]) -> np.ndarray:
    im = Image.new("L", size, 0)
    ImageDraw.Draw(im).polygon(poly, fill=255)
    return np.asarray(im) > 0


def parse_trace_summary(trace_path: Path) -> dict[str, Any]:
    lines = trace_path.read_text(encoding="utf-8", errors="replace").splitlines()
    shots: dict[str, dict[str, Any]] = {}
    ctx = None
    fighters_cur: list[dict[str, Any]] = []
    info: dict[str, Any] = {
        "done": False,
        "failed": None,
        "profile": None,
        "backdrop": None,
        "envLayout": None,
        "missingMeshes": 0,
        "missingFx": 0,
        "intrusions": 0,
        "renderRefOk": None,
        "renderRefReasons": [],
        "shots": shots,
    }
    sys.path.insert(0, str(REPO / "tools" / "art"))
    try:
        import render_fingerprint as RF  # type: ignore

        ref = RF.load_reference(RENDER_REF_PATH)
    except Exception:
        RF = None
        ref = None

    for ln in lines:
        if "BENCH done" in ln:
            info["done"] = True
        elif "BENCH FAILED" in ln:
            info["failed"] = ln.strip()
        elif "ARTPREVIEW board profile=" in ln:
            m = re.search(r"profile=(\S+)", ln)
            if m:
                info["profile"] = m.group(1)
        elif "ARTLOOK board" in ln:
            m = re.search(r"backdrop=(\S+)", ln)
            if m:
                info["backdrop"] = m.group(1)
        elif "ARTPREVIEW envlayout " in ln and "status=" in ln and "ground " not in ln:
            info["envLayout"] = ln.strip()
            for key, pat in (("missingMeshes", r"missing=(\d+)"), ("missingFx", r"fxMissing=(\d+)"), ("intrusions", r"intrusions=(\d+)")):
                m = re.search(pat, ln)
                if m:
                    info[key] = int(m.group(1))
        m_ctx = re.search(r"SHOT ctx .*cam=\(([-\d.]+),([-\d.]+),([-\d.]+)\) rot=\(([-\d.]+),([-\d.]+),([-\d.]+)\)", ln)
        if m_ctx:
            vals = [float(x) for x in m_ctx.groups()]
            ctx = (vals[:3], vals[3], vals[4])
            fighters_cur = []
            continue
        m_fig = re.search(r"SHOT fighter (?:id=)?(\S+).*screen=\(([-\d.]+),([-\d.]+)\)", ln)
        if m_fig:
            fighters_cur.append({"id": m_fig.group(1), "sx": float(m_fig.group(2)), "sy": float(m_fig.group(3))})
            continue
        m_head = re.search(r"SHOT head fighter=(\S+).*screen=\(([-\d.]+),([-\d.]+)\).*headPx=([-\d.]+)", ln)
        if m_head:
            fighters_cur.append(
                {
                    "id": m_head.group(1),
                    "sx": float(m_head.group(2)),
                    "sy": float(m_head.group(3)),
                    "headPx": float(m_head.group(4)),
                }
            )
            continue
        m_cap = re.search(r"SHOT captured file=(\S+)", ln)
        if m_cap and ctx is not None:
            fname = m_cap.group(1)
            view = fname[len("bench-") : -len("-1920x1080.png")] if fname.startswith("bench-") else fname
            shots[view] = {"file": fname, "cam": ctx, "fighters": list(fighters_cur)}
            ctx = None
            fighters_cur = []

    if RF is not None and ref is not None and shots:
        fps = RF.shot_fingerprints(lines)
        reasons_all: list[str] = []
        ok_all = True
        for b in fps:
            if not b.get("shot"):
                continue
            ok, why = RF.check(b["render"], ref)
            if not ok:
                ok_all = False
                reasons_all.extend(f"{b['shot']}:{w}" for w in why)
        info["renderRefOk"] = ok_all
        info["renderRefReasons"] = reasons_all
    return info


def region_stats(rgb8: np.ndarray, mask: np.ndarray) -> dict[str, Any]:
    px = rgb8[mask].astype(np.float64)
    if px.size == 0:
        return {"n": 0}
    y = luma8(px)
    lb = srgb_to_lab(px)
    hue = (np.degrees(np.arctan2(lb[:, 2], lb[:, 1])) + 360.0) % 360.0
    chroma = np.hypot(lb[:, 1], lb[:, 2])
    warm = (hue > 20.0) & (hue < 100.0) & (chroma > 18.0) & (lb[:, 0] > 30.0)
    cool = lb[:, 2] < -6.0
    return {
        "n": int(px.shape[0]),
        "lumaMean": round(float(y.mean()), 1),
        "lumaP50": round(float(np.median(y)), 1),
        "lumaP90": round(float(np.percentile(y, 90)), 1),
        "warmFrac": round(float(warm.mean()), 3),
        "coolFrac": round(float(cool.mean()), 3),
        "clipPct": round(float((px.max(axis=1) >= 245.0).mean() * 100.0), 3),
    }


def compute_light_jaccard(slug: str, profile_entry: dict[str, Any]) -> dict[str, Any]:
    """Check max Jaccard overlap between each point light's half-radius cell section and any single gameplay zone."""
    topo = json.loads((TOPO_DIR / f"{slug}.topology.json").read_text(encoding="utf-8"))
    board = profile_entry["board"]
    light = profile_entry["light"]
    mi = board.get("mapImage") or {}
    src_w, src_h = mi.get("srcSize") or topo.get("source", {}).get("size") or [1337, 866]
    uu = float(mi.get("uuPerPx") or topo.get("uuPerPx") or (2.0 / 3.0))
    map_w, map_h = src_w * uu, src_h * uu

    spaces = []
    zone_sets: dict[str, set[str]] = {}
    for s in topo["spaces"]:
        wx = (s["layout"]["x"] / src_w - 0.5) * map_w
        wy = (s["layout"]["y"] / src_h - 0.5) * map_h
        spaces.append((s["id"], wx, wy))
        for z in s["zones"]:
            zone_sets.setdefault(z, set()).add(s["id"])

    # Gather active lights: profile points + conceptPaste lights (if default on & hides layoutLights) or layout lights
    lights_xyr: list[tuple[str, float, float, float]] = []
    for p in light.get("points") or []:
        at = p.get("at") or [0, 0, 0]
        lights_xyr.append((f"profile:{p.get('name', '?')}", float(at[0]) * map_w, float(at[1]) * map_h, float(p.get("radiusUU", 0))))
    cp = board.get("conceptPaste") or {}
    cp_hides_layout = cp.get("default") == "on" and "layoutLights" in (cp.get("hide") or [])
    if cp_hides_layout:
        cp_lights = (cp.get("lit3d") or {}).get("lights") if cp.get("mode") == "lit3d" else cp.get("lights")
        for p in cp_lights or []:
            loc = p.get("loc") or [0, 0, 0]
            lights_xyr.append((f"cp:{p.get('id', '?')}", float(loc[0]), float(loc[1]), float(p.get("radius", 0))))
    else:
        env_slug = slug.replace("-", "")
        layout_path = REPO / "unreal/Unmatched/Config/ArtBoards/EnvLayouts" / f"{env_slug}.layout.json"
        if layout_path.is_file():
            lay = json.loads(layout_path.read_text(encoding="utf-8"))
            for p in lay.get("lights") or []:
                loc = p.get("loc") or [0, 0, 0]
                lights_xyr.append((f"layout:{p.get('id', '?')}", float(loc[0]), float(loc[1]), float(p.get("radius", p.get("radiusUU", 0)))))

    max_j = 0.0
    worst = None
    for lname, lx, ly, rad in lights_xyr:
        hr = rad * 0.5
        sec = {sid for sid, sx, sy in spaces if math.hypot(sx - lx, sy - ly) <= hr}
        if not sec:
            continue
        for zk, zset in zone_sets.items():
            j = len(sec & zset) / max(1, len(sec | zset))
            if j > max_j:
                max_j = j
                worst = {"light": lname, "zone": zk, "jaccard": round(j, 3), "secSize": len(sec)}
    return {"maxJaccard": round(max_j, 3), "pass": max_j < 0.5, "worst": worst}


def measure_board_view(slug: str, png_path: Path, shot_meta: dict[str, Any], profile_entry: dict[str, Any]) -> dict[str, Any]:
    img = np.asarray(Image.open(png_path).convert("RGB")).astype(np.float64)
    H, W = img.shape[:2]
    pos, pitch, yaw = shot_meta["cam"]
    cam = Cam(pos, pitch, yaw, W, H)

    topo = json.loads((TOPO_DIR / f"{slug}.topology.json").read_text(encoding="utf-8"))
    board = profile_entry["board"]
    mi = board.get("mapImage") or {}
    src_w, src_h = mi.get("srcSize") or topo.get("source", {}).get("size") or [1337, 866]
    uu = float(mi.get("uuPerPx") or topo.get("uuPerPx") or (2.0 / 3.0))
    frame_uu = float(mi.get("frameUU") or 24.0)
    hx, hy = src_w * uu / 2.0, src_h * uu / 2.0
    fhx, fhy = hx + frame_uu, hy + frame_uu
    space_r_px = float(topo["spaceRadiusPx"])
    vl_path = REPO / "art" / "mapkit-library" / "collector-playfields" / slug / f"{slug}.vector-layer.json"
    if vl_path.is_file():
        try:
            vl_doc = json.loads(vl_path.read_text(encoding="utf-8"))
            rc = (vl_doc.get("ring") or {}).get("r_center_px")
            if rc is not None and float(rc) > 10.0:
                space_r_px = float(rc)
        except Exception:
            pass
    r_uu = space_r_px * uu

    # Tray extents from layout if present
    env_slug = slug.replace("-", "")
    layout_path = REPO / "unreal/Unmatched/Config/ArtBoards/EnvLayouts" / f"{env_slug}.layout.json"
    tray_hx, tray_hy, tray_oy = (880.0, 570.0, -50.0) if src_w > 1500 else (780.0, 470.0, -45.0)
    if layout_path.is_file():
        lay = json.loads(layout_path.read_text(encoding="utf-8"))
        tr = lay.get("tray") or {}
        tray_hx = float(tr.get("halfX", tray_hx))
        tray_hy = float(tr.get("halfY", tray_hy))
        tray_oy = float(tr.get("offsetY", tray_oy))

    def rect_poly(x0, y0, x1, y1, z=0.0):
        return [tuple(p) for p in cam.project([[x0, y0, z], [x1, y0, z], [x1, y1, z], [x0, y1, z]])]

    size = (W, H)
    m_map = poly_mask(size, rect_poly(-hx + 8, -hy + 8, hx - 8, hy - 8))
    m_frame = poly_mask(size, rect_poly(-fhx, -fhy, fhx, fhy, 0.5))
    m_tray = poly_mask(size, rect_poly(-tray_hx, tray_oy - tray_hy, tray_hx, tray_oy + tray_hy, -1.0))
    hud = np.zeros((H, W), bool)
    for x0, y0, x1, y1 in HUD_RECTS:
        hud[y0:y1, x0:x1] = True
    m_sur = (m_tray & ~m_frame) & ~hud
    m_all_sur = (~m_frame) & ~hud

    map_st = region_stats(img, m_map)
    sur_st = region_stats(img, m_sur)
    all_sur_st = region_stats(img, m_all_sur)

    # Circle ring outline contrast dL* + zone separation dE76
    ang = np.linspace(0.0, 2.0 * math.pi, 48, endpoint=False)
    zone_ref_rgb = {z["key"]: hex_to_rgb(z["color"]) for z in topo.get("zones") or []}
    zone_icon = board.get("zoneIconSrgb") or {}
    for zk, hv in zone_icon.items():
        if zk in zone_ref_rgb and isinstance(hv, str) and hv.startswith("#"):
            zone_ref_rgb[zk] = hex_to_rgb(hv)
    zone_ref_lab = {zk: srgb_to_lab(rgb[None])[0] for zk, rgb in zone_ref_rgb.items()}

    # Occupied fighter screen positions (exclude heavily occluded spaces when sampling zone fill)
    fig_pts = [(f["sx"], f["sy"]) for f in shot_meta.get("fighters") or []]
    edge_deltas: list[float] = []
    zone_samples_single: dict[str, list[np.ndarray]] = {}
    zone_samples_any: dict[str, list[np.ndarray]] = {}
    by_id = {s["id"]: s for s in topo["spaces"]}

    for s in topo["spaces"]:
        cx = (s["layout"]["x"] / src_w - 0.5) * hx * 2.0
        cy = (s["layout"]["y"] / src_h - 0.5) * hy * 2.0
        c2 = cam.project([[cx, cy, 0.0]])[0]
        if not (20 < c2[0] < W - 20 and 20 < c2[1] < H - 20):
            continue

        def ring(fracs):
            pts = np.array([[cx + f * r_uu * math.cos(a), cy + f * r_uu * math.sin(a), 0.0] for f in fracs for a in ang])
            xy = cam.project(pts)
            inside = (xy[:, 0] > 1) & (xy[:, 0] < W - 2) & (xy[:, 1] > 1) & (xy[:, 1] < H - 2)
            vals = srgb_to_lab(bilinear(img, xy))
            vals[~inside] = np.nan
            return vals.reshape(len(fracs), len(ang), 3)

        fill = ring([0.45, 0.55, 0.65, 0.75])
        line = ring([0.94, 0.97, 1.0, 1.03, 1.06])
        fill_L = float(np.nanmedian(fill[..., 0]))
        line_L = float(np.nanmedian(np.nanmin(line[..., 0], axis=0)))
        if math.isfinite(fill_L) and math.isfinite(line_L):
            edge_deltas.append(fill_L - line_L)

        # Skip occupied circles for zone color measurement so fighter bases don't skew zone Lab
        near_fig = any(math.hypot(c2[0] - fx, c2[1] - fy) < 34.0 for fx, fy in fig_pts)
        if near_fig:
            continue
        zones = s["zones"]
        valid = fill.reshape(-1, 3)
        valid = valid[np.isfinite(valid[:, 0])]
        if len(valid) < 12:
            continue
        if len(zones) == 1:
            zone_samples_single.setdefault(zones[0], []).append(valid)
            zone_samples_any.setdefault(zones[0], []).append(valid)
        else:
            # Multi-zone space: assign angular wedges to nearest reference zone Lab
            med_by_ang = np.nanmedian(fill, axis=0)  # (48, 3)
            for z in zones:
                if z not in zone_ref_lab:
                    continue
            z_avail = [z for z in zones if z in zone_ref_lab]
            if len(z_avail) == len(zones):
                ref_mat = np.array([zone_ref_lab[z] for z in z_avail])
                # distance in ab chroma + 0.5 L
                for ai in range(len(ang)):
                    if not np.isfinite(med_by_ang[ai, 0]):
                        continue
                    dists = np.linalg.norm((med_by_ang[ai] - ref_mat) * np.array([0.5, 1.0, 1.0]), axis=1)
                    best_z = z_avail[int(np.argmin(dists))]
                    zone_samples_any.setdefault(best_z, []).append(med_by_ang[ai : ai + 1])

    zone_lab: dict[str, np.ndarray] = {}
    for z in [zr["key"] for zr in topo.get("zones") or []]:
        arrs = zone_samples_single.get(z) or zone_samples_any.get(z)
        if arrs:
            zone_lab[z] = np.median(np.concatenate(arrs, axis=0), axis=0)

    adj_pairs = set()
    for s in topo["spaces"]:
        adj_pairs.update(itertools.combinations(sorted(set(s["zones"])), 2))
        for lid in s.get("links") or []:
            other = by_id.get(lid)
            if not other:
                continue
            for a in s["zones"]:
                for b in other["zones"]:
                    if a != b:
                        adj_pairs.add(tuple(sorted((a, b))))

    adj_de = {
        f"{a}-{b}": round(float(np.linalg.norm(zone_lab[a] - zone_lab[b])), 2)
        for a, b in sorted(adj_pairs)
        if a in zone_lab and b in zone_lab
    }
    min_adj = min(adj_de.items(), key=lambda kv: kv[1]) if adj_de else None

    # Single-frame figure region clip + rough local contrast around traced fighters
    fig_clips = []
    fig_contrasts = []
    Y = luma8(img)
    for f in shot_meta.get("fighters") or []:
        sx, sy = int(round(f["sx"])), int(round(f["sy"]))
        if not (40 < sx < W - 40 and 40 < sy < H - 40):
            continue
        inner = img[sy - 14 : sy + 14, sx - 14 : sx + 14]
        outer = Y[sy - 32 : sy + 32, sx - 32 : sx + 32]
        # Exclude near-white HUD labels
        non_lbl = ~((inner.min(-1) >= 200) & ((inner.max(-1) - inner.min(-1)) <= 30))
        if non_lbl.sum() > 20:
            fig_clips.append(float((inner.max(-1)[non_lbl] >= 245.0).mean() * 100.0))
            in_y = float(luma8(inner)[non_lbl].mean())
            fig_contrasts.append(in_y / max(1.0, float(outer.mean())))

    ring_dl50 = round(float(np.median(edge_deltas)), 1) if edge_deltas else None
    sur_ratio = round(sur_st["lumaMean"] / max(1.0, map_st["lumaMean"]), 3) if sur_st.get("n") and map_st.get("n") else None
    all_sur_ratio = round(all_sur_st["lumaMean"] / max(1.0, map_st["lumaMean"]), 3) if all_sur_st.get("n") and map_st.get("n") else None

    return {
        "file": png_path.name,
        "mapY": map_st.get("lumaMean"),
        "surroundY": sur_st.get("lumaMean"),
        "allSurroundY": all_sur_st.get("lumaMean"),
        "surroundOverMap": sur_ratio,
        "allSurroundOverMap": all_sur_ratio,
        "warmFrac": all_sur_st.get("warmFrac"),
        "coolFrac": all_sur_st.get("coolFrac"),
        "mapClipPct": map_st.get("clipPct"),
        "figApproxClipPct": round(float(np.mean(fig_clips)), 3) if fig_clips else None,
        "figLocalContrast": round(float(np.mean(fig_contrasts)), 3) if fig_contrasts else None,
        "ringDL50": ring_dl50,
        "ringDLPass": bool(ring_dl50 is not None and ring_dl50 >= 30.0),
        "minAdjZoneDE76": min_adj[1] if min_adj else None,
        "minAdjZonePair": min_adj[0] if min_adj else None,
        "zoneDEPass": bool(min_adj is not None and min_adj[1] >= 20.0),
        "zoneDE23Pass": bool(min_adj is not None and min_adj[1] >= 23.2),
        "zonesMeasured": len(zone_lab),
        "adjZonePairs": adj_de,
    }


# --------------------------------------------------------------------------- Render runner
def run_board_capture(
    slug: str,
    fixture_path: Path,
    out_dir: Path,
    views: str,
    warmup: float,
    settle: float,
    measure_sec: float,
    extra: list[str],
    dry_run: bool = False,
) -> dict[str, Any]:
    out_dir = out_dir.resolve()
    trace_path = out_dir / "bench.trace.log"
    log_path = out_dir / "client.log"
    views_ue = "+".join(
        tok.strip().replace("K2x1p6", "K2x1.6").replace("K2x2p5", "K2x2.5")
        for tok in views.replace("+", ",").split(",")
        if tok.strip()
    )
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
        f"-BenchFixture={fixture_path.resolve()}",
        f"-BenchOut={out_dir}",
        f"-BenchViews={views_ue}",
        f"-BenchWarmup={warmup:g}",
        f"-BenchSettle={settle:g}",
        f"-BenchMeasure={measure_sec:g}",
        "-BenchShotDelay=0",
        "-BenchNoProfileGPU",
        "-BenchFps=60",
        "-S08RenderPreset=High",
        f"-S08Trace={trace_path}",
        f"-abslog={log_path}",
        "-ExecCmds=DisableAllScreenMessages",
    ] + list(extra)

    if dry_run:
        return {"slug": slug, "dryRun": True, "views": views, "fixture": str(fixture_path), "cmd": args}

    assert_no_ue_processes(f"before {slug}")
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "cmdline.txt").write_text(subprocess.list2cmdline(args) + "\n", encoding="utf-8", newline="\n")

    acquire_gpu_lock(f"render {slug} {views}")
    t0 = time.time()
    timed_out = False
    try:
        proc = subprocess.Popen(
            args,
            cwd=str(UE_EDITOR.parent),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=NO_WINDOW,
        )
        n_views = max(1, len(views.split("+")))
        timeout = max(240.0, warmup + n_views * (settle + measure_sec + 45.0) + 120.0)
        try:
            proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True, creationflags=NO_WINDOW)
            proc.wait(30)
    finally:
        release_gpu_lock()

    # Wait briefly for Windows to tear down UnrealEditor.exe cleanly
    for _ in range(20):
        if not count_ue_processes():
            break
        time.sleep(0.5)
    assert_no_ue_processes(f"after {slug}")

    elapsed = round(time.time() - t0, 1)
    tr = parse_trace_summary(trace_path) if trace_path.is_file() else {"done": False, "failed": "trace missing"}
    pngs = sorted(p.name for p in out_dir.glob("bench-*-1920x1080.png"))
    for pname in pngs:
        pp = out_dir / pname
        jp = pp.with_suffix(".jpg")
        try:
            Image.open(pp).convert("RGB").save(jp, quality=92, subsampling=1)
        except Exception:
            pass
    rec = {
        "slug": slug,
        "views": views,
        "exitCode": proc.returncode,
        "timedOut": timed_out,
        "seconds": elapsed,
        "done": tr.get("done", False),
        "failed": tr.get("failed"),
        "profile": tr.get("profile"),
        "backdrop": tr.get("backdrop"),
        "missingMeshes": tr.get("missingMeshes", 0),
        "missingFx": tr.get("missingFx", 0),
        "intrusions": tr.get("intrusions", 0),
        "renderRefOk": tr.get("renderRefOk"),
        "renderRefReasons": tr.get("renderRefReasons"),
        "pngs": pngs,
    }
    (out_dir / "capture-summary.json").write_text(json.dumps(rec, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return rec


# --------------------------------------------------------------------------- Contact sheets
def build_contact_sheet(
    in_dir: Path,
    out_path: Path,
    slugs: list[str],
    view: str = "K1",
    cols: int = 2,
    tile_w: int = 960,
    metrics_doc: dict[str, Any] | None = None,
    title: str = "",
) -> dict[str, Any]:
    tile_h = int(round(tile_w * 9 / 16))
    bar_h = 34
    pad = 8
    header_h = 44 if title else 0

    tiles: list[tuple[str, Path]] = []
    for slug in slugs:
        p = in_dir / slug / f"bench-{view}-1920x1080.png"
        if not p.is_file():
            p = in_dir / slug / f"bench-{view}-1920x1080.jpg"
        if p.is_file():
            tiles.append((slug, p))

    if not tiles:
        raise RuntimeError(f"No bench-{view}-1920x1080.png images found under {in_dir}")

    rows = math.ceil(len(tiles) / cols)
    W = cols * (tile_w + pad) + pad
    H = header_h + rows * (tile_h + bar_h + pad) + pad
    canvas = Image.new("RGB", (W, H), (14, 16, 22))
    draw = ImageDraw.Draw(canvas)
    try:
        font = ImageFont.truetype("arial.ttf", 18)
        font_title = ImageFont.truetype("arialbd.ttf", 22)
    except OSError:
        font = ImageFont.load_default()
        font_title = font

    if title:
        draw.text((pad + 4, 10), title, fill=(235, 240, 250), font=font_title)

    by_slug = (metrics_doc or {}).get("boards") or {}
    for idx, (slug, png_path) in enumerate(tiles):
        r, c = divmod(idx, cols)
        x = pad + c * (tile_w + pad)
        y = header_h + pad + r * (tile_h + bar_h + pad)
        im = Image.open(png_path).convert("RGB").resize((tile_w, tile_h), Image.Resampling.LANCZOS)
        canvas.paste(im, (x, y + bar_h))

        # Info bar above image
        draw.rectangle([x, y, x + tile_w, y + bar_h], fill=(24, 28, 38))
        bmet = by_slug.get(slug) or {}
        vmet = (bmet.get("views") or {}).get(view) or {}
        bd = bmet.get("backdrop") or "-"
        de = vmet.get("minAdjZoneDE76")
        dl = vmet.get("ringDL50")
        my = vmet.get("mapY")
        sr = vmet.get("allSurroundOverMap")
        wf = vmet.get("warmFrac")
        parts = [f"{slug} [{bd}]"]
        if my is not None:
            parts.append(f"mapY={my:.0f}")
        if sr is not None:
            parts.append(f"sur/map={sr:.2f}")
        if de is not None:
            parts.append(f"dE={de:.1f}")
        if dl is not None:
            parts.append(f"dL={dl:.1f}")
        if wf is not None:
            parts.append(f"warm={wf*100:.0f}%")
        label = " | ".join(parts)
        draw.text((x + 8, y + 7), label, fill=(235, 240, 250), font=font)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    if out_path.suffix.lower() in (".jpg", ".jpeg"):
        canvas.save(out_path, quality=92)
    else:
        canvas.save(out_path)
    return {"out": str(out_path), "tiles": len(tiles), "size": [W, H]}


# --------------------------------------------------------------------------- CLI Commands
def cmd_fixtures(a: argparse.Namespace) -> int:
    slugs = resolve_maps(a.maps)
    fdir = Path(a.out).resolve()
    built = {}
    for s in slugs:
        p = build_bench_fixture_for_map(s, fdir / f"S08Bench_{s}.json")
        built[s] = str(p)
    print(json.dumps({"ok": True, "count": len(built), "dir": str(fdir)}, indent=2))
    return 0


def cmd_render(a: argparse.Namespace) -> int:
    slugs = resolve_maps(a.maps)
    out_root = Path(a.out).resolve()
    fdir = Path(a.fixtures_dir).resolve() if a.fixtures_dir else (out_root.parent / "_fixtures")
    wave1_set = set(WAVE_GROUPS["wave1"]) | set(WAVE_GROUPS["gold"])
    extra = [x for x in (a.extra or "").split("+") if x]

    results = []
    t_all = time.time()
    for i, slug in enumerate(slugs, 1):
        views = a.wave1_views if (a.wave1_views and slug in wave1_set) else a.views
        bdir = out_root / slug
        expected = [f"bench-{v.replace('.', 'p')}-1920x1080.png" for v in views.split("+")]
        if a.skip_existing and all((bdir / e).is_file() for e in expected) and (bdir / "bench.trace.log").is_file():
            print(f"[{i}/{len(slugs)}] {slug}: skip existing ({views})", flush=True)
            continue
        fx = build_bench_fixture_for_map(slug, fdir / f"S08Bench_{slug}.json")
        print(f"[{i}/{len(slugs)}] {slug}: capturing {views} ...", flush=True)
        rec = run_board_capture(slug, fx, bdir, views, a.warmup, a.settle, a.measure, extra, dry_run=a.dry_run)
        results.append(rec)
        print(
            f"  -> exit={rec.get('exitCode')} done={rec.get('done')} sec={rec.get('seconds')} "
            f"profile={rec.get('profile')} backdrop={rec.get('backdrop')} "
            f"miss={rec.get('missingMeshes')}/{rec.get('missingFx')} intr={rec.get('intrusions')} "
            f"ref={rec.get('renderRefOk')} pngs={rec.get('pngs')}",
            flush=True,
        )

    summary = {
        "schema": "unmatched.render-29-batch/1",
        "timestamp": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "outDir": str(out_root),
        "totalSeconds": round(time.time() - t_all, 1),
        "captured": len(results),
        "results": results,
    }
    if not a.dry_run:
        (out_root / "render-batch-summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    failed = [r["slug"] for r in results if not a.dry_run and (not r.get("done") or not r.get("pngs"))]
    if failed:
        print(f"FAILED BOARDS: {failed}", file=sys.stderr)
        return 1
    return 0


def cmd_measure(a: argparse.Namespace) -> int:
    in_root = Path(a.in_dir).resolve()
    off_root = Path(a.off_dir).resolve() if a.off_dir else None
    slugs = resolve_maps(a.maps)
    profiles = load_profiles_index()

    boards_out: dict[str, Any] = {}
    for slug in slugs:
        bdir = in_root / slug
        trace = bdir / "bench.trace.log"
        if not trace.is_file():
            continue
        tr = parse_trace_summary(trace)
        pentry = profiles.get(slug)
        if not pentry:
            continue
        jacc = compute_light_jaccard(slug, pentry)
        views_out: dict[str, Any] = {}
        for view, smeta in tr["shots"].items():
            png = bdir / smeta["file"]
            if not png.is_file():
                continue
            vm = measure_board_view(slug, png, smeta, pentry)
            # Optional paired -NoHeroLight D3 & D4edge measurement
            if off_root is not None:
                off_png = off_root / slug / smeta["file"]
                if off_png.is_file():
                    sys.path.insert(0, str(REPO / "tools" / "art" / "render"))
                    import hero_light_metrics as HLM  # type: ignore
                    from scipy import ndimage

                    a_img = HLM.load(off_png)
                    b_img = HLM.load(png)
                    diff = np.max(np.abs(b_img - a_img), axis=2)
                    lbl = HLM.label_pixels(a_img)
                    # Pixels brightened by hero light (channel 1)
                    body_approx = ndimage.binary_fill_holes(ndimage.binary_closing((diff > 10.0) & ~lbl, iterations=1))
                    comps = HLM.components(body_approx, min_area=60)
                    if comps:
                        body = np.logical_or.reduce(comps)
                        masks = {"body": body, "fig": body, "ped": np.zeros_like(body), "labels": lbl}
                        hm = HLM.view_metrics(a_img, b_img, masks, view)
                        vm["pairedHeroLight"] = {
                            "D3clipOnPct": hm.get("D3clipOnPct"),
                            "D3Pass": (hm.get("D3clipOnPct") if hm.get("D3clipOnPct") is not None else 99.0) <= 0.5,
                            "D4edge": hm.get("D4edge"),
                            "D4edgePass": (hm.get("D4edge") if hm.get("D4edge") is not None else 0.0) >= 1.15,
                            "gain": hm.get("gain"),
                            "bodyPx": hm.get("bodyPx"),
                        }
            views_out[view] = vm

        boards_out[slug] = {
            "profile": tr.get("profile"),
            "backdrop": tr.get("backdrop"),
            "missingMeshes": tr.get("missingMeshes", 0),
            "missingFx": tr.get("missingFx", 0),
            "intrusions": tr.get("intrusions", 0),
            "renderRefOk": tr.get("renderRefOk"),
            "jaccard": jacc,
            "views": views_out,
        }

    doc = {
        "schema": "unmatched.all-29-ue5-metrics/1",
        "timestamp": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "inDir": str(in_root),
        "boardCount": len(boards_out),
        "boards": boards_out,
    }
    if a.json_out:
        p = Path(a.json_out).resolve()
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")

    # Build Markdown table
    lines = [
        "# Live UE5 Quantitative Gate Report",
        "",
        f"Measured: `{doc['timestamp']}` · Boards: `{len(boards_out)}`",
        "",
        "| Board | Backdrop | Ref | Miss/Intr | K1 mapY | Sur/Map | Warm% | K1 ΔE76 (min adj) | K1 ΔL* | Jaccard | Map Clip% |",
        "|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for slug, bm in boards_out.items():
        k1 = (bm.get("views") or {}).get("K1") or {}
        ref = "OK" if bm.get("renderRefOk") else "WARN"
        mi = f"{bm.get('missingMeshes',0)}/{bm.get('missingFx',0)}/{bm.get('intrusions',0)}"
        my = f"{k1['mapY']:.1f}" if k1.get("mapY") is not None else "-"
        sr = f"{k1['allSurroundOverMap']:.2f}" if k1.get("allSurroundOverMap") is not None else "-"
        wf = f"{k1['warmFrac']*100:.1f}%" if k1.get("warmFrac") is not None else "-"
        de = f"{k1['minAdjZoneDE76']:.1f} ({k1.get('minAdjZonePair','')})" if k1.get("minAdjZoneDE76") is not None else "-"
        dl = f"{k1['ringDL50']:.1f}" if k1.get("ringDL50") is not None else "-"
        jc = f"{bm['jaccard']['maxJaccard']:.3f}" if bm.get("jaccard") else "-"
        cl = f"{k1['mapClipPct']:.2f}%" if k1.get("mapClipPct") is not None else "-"
        lines.append(f"| `{slug}` | `{bm.get('backdrop','-')}` | {ref} | {mi} | {my} | {sr} | {wf} | {de} | {dl} | {jc} | {cl} |")
    md_text = "\n".join(lines) + "\n"
    if a.md_out:
        p = Path(a.md_out).resolve()
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(md_text, encoding="utf-8", newline="\n")
    print(md_text)
    return 0


def cmd_sheet(a: argparse.Namespace) -> int:
    slugs = resolve_maps(a.maps)
    met = json.loads(Path(a.metrics).read_text(encoding="utf-8")) if a.metrics and Path(a.metrics).is_file() else None
    res = build_contact_sheet(
        Path(a.in_dir).resolve(),
        Path(a.out).resolve(),
        slugs,
        view=a.view,
        cols=a.cols,
        tile_w=a.tile_w,
        metrics_doc=met,
        title=a.title or "",
    )
    print(json.dumps(res, indent=2))
    return 0


def main(argv: list[str] | None = None) -> int:
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, "reconfigure"):
            s.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    pf = sub.add_parser("fixtures")
    pf.add_argument("--out", required=True)
    pf.add_argument("--maps", default="all")

    pr = sub.add_parser("render")
    pr.add_argument("--out", required=True)
    pr.add_argument("--maps", default="phase1")
    pr.add_argument("--views", default="K1")
    pr.add_argument("--wave1-views", default="")
    pr.add_argument("--warmup", type=float, default=14.0)
    pr.add_argument("--settle", type=float, default=3.0)
    pr.add_argument("--measure", type=float, default=0.0)
    pr.add_argument("--fixtures-dir", default="")
    pr.add_argument("--extra", default="")
    pr.add_argument("--skip-existing", action="store_true")
    pr.add_argument("--dry-run", action="store_true")

    pm = sub.add_parser("measure")
    pm.add_argument("--in", dest="in_dir", required=True)
    pm.add_argument("--off-dir", default="")
    pm.add_argument("--maps", default="all")
    pm.add_argument("--json", dest="json_out", default="")
    pm.add_argument("--md", dest="md_out", default="")

    ps = sub.add_parser("sheet")
    ps.add_argument("--in", dest="in_dir", required=True)
    ps.add_argument("--out", required=True)
    ps.add_argument("--maps", default="all")
    ps.add_argument("--view", default="K1")
    ps.add_argument("--cols", type=int, default=2)
    ps.add_argument("--tile-w", type=int, default=960)
    ps.add_argument("--metrics", default="")
    ps.add_argument("--title", default="")

    a = ap.parse_args(argv)
    if a.cmd == "fixtures":
        return cmd_fixtures(a)
    if a.cmd == "render":
        return cmd_render(a)
    if a.cmd == "measure":
        return cmd_measure(a)
    return cmd_sheet(a)


if __name__ == "__main__":
    raise SystemExit(main())
