"""Packaged live pair runner (cmd_run) for ART-004 live K2."""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import shutil
import subprocess
import threading
import time
from pathlib import Path

from .config import (
    API,
    ART_BOARDS,
    DEFAULT_GUS,
    DEMO,
    MESH,
    NO_WINDOW,
    RAW_ROOT,
    REPO,
    SIDECAR_SCHEMA,
    STAGED_CSV,
    STAGED_GUS,
    STAGED_LOGS,
    load_json,
    now_local,
    registered_art_board,
    rel,
    sha256_file,
    write_json,
)
from .perf import (
    Samplers,
    parse_gpu_csv,
    parse_perf,
    parse_pmon,
    parse_timing,
    stats,
    write_csv_summary,
)
from .system import find_client_pids, ini_value, listeners, load_backend_env, process_info


def cmd_run(a) -> int:
    art_board = registered_art_board(a.board_id)
    if art_board is None:
        print(f"REFUSED: board id {a.board_id!r} is not a registered art board ({rel(ART_BOARDS)} boards[].match.boardIds)")
        return 2
    evidence = Path(a.evidence_dir).resolve()
    evidence.mkdir(parents=True, exist_ok=True)
    work = Path(a.work).resolve() / f"{a.label}-{dt.datetime.now():%Y%m%d-%H%M%S}"
    work.mkdir(parents=True, exist_ok=True)
    backend = listeners(3120)
    if len(backend) != 1:
        print(f"REFUSED: expected exactly one backend listener on :3120, got {backend}")
        return 2
    env = os.environ.copy()
    benv = load_backend_env()
    for k in ("S08_DEMO_HOST_EMAIL", "S08_DEMO_HOST_PASSWORD", "S08_DEMO_JOINER_EMAIL", "S08_DEMO_JOINER_PASSWORD"):
        env[k] = benv[k]  # environment only, never argv
    cmd = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(DEMO),
           "-Api", API, "-EvidenceDir", str(evidence), "-ArtPreviewBoardId", a.board_id,
           "-RunSeconds", str(a.run_seconds), "-ClientFps", str(a.client_fps),
           "-ArtPreviewShotAfter", str(a.shot_after), "-ClientPerf", "-ClientCsvFrames", str(a.csv_frames)]
    if a.zoom:
        cmd += ["-ArtPreviewFocusZoom", str(a.zoom)]
    if a.variant != "none":
        cmd += ["-ArtPreviewMedusaVariant", a.variant]
    # T2.2: extra run-phase2-demo.ps1 parameters, one token per occurrence
    # (--demo-arg=-ArtPreviewAllMedusa --demo-arg=-ArtPreviewIconSize --demo-arg=24).
    cmd += list(a.demo_arg or [])
    record = {"schema": "unmatched.art004-live-run/1", "label": a.label, "startedLocal": now_local(),
              "argv": [c if not c.startswith(str(REPO)) else rel(Path(c)) for c in cmd],
              "credentials": "S08_DEMO_* from backend/.env injected into the child environment only (not argv)",
              "backend": {"port": 3120, "pid": backend[0], "process": process_info(backend[0])},
              "variantFlag": a.variant, "expectedMesh": MESH.get(a.variant if a.variant != "none" else "face-neck-v2"),
              "zoom": a.zoom, "shotAfter": a.shot_after, "runSeconds": a.run_seconds, "clientFps": a.client_fps,
              "artBoard": {"boardId": a.board_id, "profile": art_board.get("id"),
                           "size": f"{art_board['match'].get('width')}x{art_board['match'].get('height')}",
                           "light": art_board.get("light"), "artFixture": bool(art_board.get("artFixture")),
                           "registry": rel(ART_BOARDS), "registrySha256": sha256_file(ART_BOARDS)}}
    samplers = Samplers(work)
    t_start = time.time()
    samplers.start()
    time.sleep(2)
    seen_pids: dict[int, dict] = {}
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env, cwd=str(REPO),
                            creationflags=NO_WINDOW)
    # poll the client PIDs while the pair runs (per-process GPU attribution)
    out_chunks = []

    def reader():
        for line in iter(proc.stdout.readline, b""):
            out_chunks.append(line)
    th = threading.Thread(target=reader, daemon=True)
    th.start()
    while proc.poll() is None:
        for c in find_client_pids(t_start):
            seen_pids.setdefault(c["pid"], c)
        time.sleep(2)
    th.join(10)
    time.sleep(2)
    samplers.stop()
    t_end = time.time()
    stdout = b"".join(out_chunks).decode("utf-8", errors="replace")
    (work / "demo.stdout.txt").write_text(stdout, encoding="utf-8", newline="\n")
    record["demoExit"] = proc.returncode
    record["finishedLocal"] = now_local()
    record["durationS"] = round(t_end - t_start, 1)
    m = re.search(r"published evidence run dir: (.+?) \(pointer", stdout)
    run_dir = Path(m.group(1).strip()) if m else None
    staging = re.search(r"staging: (\S+)", stdout)
    record["staging"] = staging.group(1) if staging else None
    record["roomAborted"] = bool(re.search(r"cleanup: aborted THIS run's game id=\S+ status=ABORTED \(verified\)", stdout))
    record["cleanupLine"] = next((x for x in stdout.splitlines() if x.startswith("cleanup:")), None)
    if run_dir is None:
        run_dir = evidence / f"failed-{dt.datetime.now():%Y%m%d-%H%M%S}"
        run_dir.mkdir(parents=True, exist_ok=True)
        if record["staging"] and Path(record["staging"]).is_dir():
            for f in Path(record["staging"]).iterdir():
                if f.is_file():
                    shutil.copy2(f, run_dir / f.name)
    record["runDir"] = rel(run_dir)
    # client logs: copy right away (the next package step cleans the stage dir)
    logs_dir = run_dir / "client-logs"
    logs_dir.mkdir(exist_ok=True)
    copied = []
    for f in sorted(STAGED_LOGS.glob("Unmatched*.log")) if STAGED_LOGS.is_dir() else []:
        if f.stat().st_mtime >= t_start - 1:
            shutil.copy2(f, logs_dir / f.name)
            copied.append({"name": f.name, "bytes": f.stat().st_size, "sha256": sha256_file(logs_dir / f.name)})
    record["clientLogs"] = copied
    # CSV profiler captures (per-frame FrameTime / GPU busy per pass), one per client
    raw_dir = RAW_ROOT / run_dir.name
    csv_dir = raw_dir / "client-csv"
    csvs = []
    for f in sorted(STAGED_CSV.glob("*.csv")) if STAGED_CSV.is_dir() else []:
        if f.stat().st_mtime >= t_start - 1:
            text = f.read_text(encoding="utf-8", errors="replace")
            role = "host" if "phase2-client-host" in text else "joiner" if "phase2-client-joiner" in text else "unknown"
            csv_dir.mkdir(parents=True, exist_ok=True)
            dst = csv_dir / f"{role}-{f.name.replace('(', '-').replace(')', '')}"
            shutil.copy2(f, dst)
            csvs.append({"role": role, "path": rel(dst), "bytes": dst.stat().st_size, "sha256": sha256_file(dst)})
    record["clientCsv"] = csvs
    for f in (work / "demo.stdout.txt", samplers.gpu_csv):
        shutil.copy2(f, run_dir / f.name)
    raw_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(samplers.pmon_txt, raw_dir / samplers.pmon_txt.name)
    record["rawOutsideGit"] = csvs + [{"path": rel(raw_dir / samplers.pmon_txt.name),
                                       "bytes": samplers.pmon_txt.stat().st_size,
                                       "sha256": sha256_file(samplers.pmon_txt)}]
    # crash evidence (expected in the -NoLiveCoding A/B leg)
    crash = []
    for c in copied:
        for ln in (logs_dir / c["name"]).read_text(encoding="utf-8-sig", errors="replace").splitlines():
            if "Unhandled Exception" in ln or "[Callstack]" in ln or "Fatal error" in ln:
                crash.append(f"{c['name']}: {ln.strip()}")
    record["crashLines"] = crash[:40]
    record["clientProcesses"] = list(seen_pids.values())
    # perf
    traces = {role: run_dir / f"phase2-client-{role}.trace.log" for role in ("host", "joiner")}
    gpu = parse_gpu_csv(samplers.gpu_csv)
    pmon = parse_pmon(samplers.pmon_txt)
    client_pids = {c["pid"] for c in seen_pids.values()}
    both_alive = []
    if pmon:
        by_t: dict = {}
        for r in pmon:
            by_t.setdefault(r["t"], []).append(r)
        for t, rows in sorted(by_t.items()):
            present = [r for r in rows if r["pid"] in client_pids]
            if len(present) >= 2:
                both_alive.append(t)
    win = (min(both_alive), max(both_alive)) if both_alive else None
    in_win = [r for r in gpu if win and win[0] <= r["t"] <= win[1]]
    per_proc = {}
    for r in pmon:
        if r["pid"] in client_pids or r["name"].lower().startswith(("unrealeditor", "blender", "dwm")):
            per_proc.setdefault(f"{r['name']}#{r['pid']}", []).append(r["sm"])
    perf = {"schema": "unmatched.art004-perf/1", "status": getattr(a, "perf_status", None) or "измерено",
            "scope": "текущий ПК разработки (RTX 4090), не целевой ПК D-07; ACC-022 не заявляется",
            "clientFpsCap": a.client_fps, "clients": {},
            "gpuTotal": {"window": [win[0].isoformat(), win[1].isoformat()] if win else None,
                         "windowRule": "seconds where nvidia-smi pmon lists both packaged client processes",
                         "utilizationPct": stats([r["gpu"] for r in in_win]),
                         "memUsedMiB": stats([r["memUsedMiB"] for r in in_win]),
                         "powerW": stats([r["powerW"] for r in in_win])},
            "perProcessSmPct": {k: stats(v) for k, v in sorted(per_proc.items())},
            "concurrentGpuUsers": getattr(a, "concurrent_gpu_users", None) or (
                "UnrealEditor PID 19540 (main checkout, orchestrator, idle viewport) and Blender MCP "
                "sessions 9876/9877 were running; see perProcessSmPct and gpu-baseline.json")}
    for role, tp in traces.items():
        if tp.is_file():
            perf["clients"][role] = parse_perf(tp)
    frl = {"defaultGameUserSettings": ini_value(DEFAULT_GUS, "FrameRateLimit"),
           "stagedGameUserSettings": ini_value(STAGED_GUS, "FrameRateLimit"),
           "stagedGameUserSettingsExists": STAGED_GUS.is_file(),
           "perClientTrace": {r: (perf["clients"].get(r) or {}).get("config") for r in traces}}
    perf["frameRateLimit"] = frl
    write_json(run_dir / "perf.json", perf)
    write_csv_summary(run_dir, status=getattr(a, "perf_status", None))
    timing = {role: parse_timing(tp) for role, tp in traces.items() if tp.is_file()}
    write_json(run_dir / "timing.json", timing)
    record["timing"] = timing
    # sidecars (strict grade) for published frames
    build = load_json(Path(a.build_record)) if a.build_record else {}
    pkg = load_json(Path(a.package_record)) if a.package_record else {}
    for png in sorted(run_dir.glob("phase2-board-*-1920x1080.png")):
        side = {"schema": SIDECAR_SCHEMA, "class": "packaged-live", "frame": png.name, "frameSha256": sha256_file(png),
                "build": {"label": build.get("label"), "result": build.get("result"), "flags": build.get("flags"),
                          "log": build.get("log"), "withLiveCoding": build.get("withLiveCodingValues"),
                          "exeSha256": (pkg.get("exe") or {}).get("binariesSha256"),
                          "stagedInnerExeSha256": (pkg.get("exe") or {}).get("stagedInnerSha256"),
                          "buildRecord": rel(Path(a.build_record)) if a.build_record else None,
                          "packageRecord": rel(Path(a.package_record)) if a.package_record else None},
                "run": {"boardId": a.board_id, "roomStatus": "ABORTED" if record["roomAborted"] else None,
                        "variantFlag": a.variant, "zoom": a.zoom, "shotAfter": a.shot_after,
                        "runSeconds": a.run_seconds, "clientFps": a.client_fps, "cleanupLine": record["cleanupLine"]},
                "status": "измерено (кадр с HUD и boardState; художественная приёмка лица не выполнялась)"}
        write_json(png.with_name(png.stem + ".evidence.json"), side)
    write_json(run_dir / "run-record.json", record)
    # extend the run manifest with everything added after publish
    man = run_dir / "manifest.json"
    if man.is_file():
        doc = load_json(man)
        listed = {e["name"] for e in doc["files"]}
        extra = []
        for f in sorted(run_dir.rglob("*")):
            if f.is_file() and f.name != "manifest.json":
                name = f.relative_to(run_dir).as_posix()
                if name not in listed:
                    extra.append({"name": name, "bytes": f.stat().st_size, "sha256": sha256_file(f)})
        doc["files"] += extra
        doc["extendedBy"] = "tools/art/art004_live_k2.py run (client logs, perf, timing, sidecars, nvidia-smi, stdout)"
        write_json(man, doc)
    print(json.dumps({"label": a.label, "demoExit": proc.returncode, "runDir": record["runDir"],
                      "roomAborted": record["roomAborted"], "clientLogs": [c["name"] for c in copied],
                      "crashLines": len(crash)}, ensure_ascii=False))
    tail = [x for x in stdout.splitlines() if re.search(r"throw|Exception|trace missing|exited before|FAILED|missing", x)]
    for x in tail[:8]:
        print("  |", x[:300])
    if a.expect_crash:
        return 0 if proc.returncode != 0 and crash else 1
    return proc.returncode
