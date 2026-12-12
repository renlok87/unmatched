"""Measure two real boards with the repository's packaged render bench and GPU lock."""

from __future__ import annotations

from red_output import write_text
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time
import tempfile
from pathlib import Path

import psutil

from red_registry import ROOT, REPO, WORK

sys.path.insert(0, str(REPO / "tools/art/material_library"))
from ue_lock import capture_gpu_token  # noqa: E402

STAGED = ROOT / "export/board-client/Windows"
EXE = STAGED / "Unmatched.exe"
BENCH = REPO / "tools/art/render/render_bench.py"


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def peers(own=None):
    """Only count other jobs. A launcher and its game process share the staged directory."""
    editors = blenders = 0
    for task in psutil.process_iter(["name"]):
        n = (task.info["name"] or "").lower()
        if n not in {"blender.exe", "unrealeditor.exe", "unrealeditor-cmd.exe"} and not (
            n.startswith("unmatched") and n.endswith(".exe")
        ):
            continue
        try:
            if n == "blender.exe":
                blenders += 1
            elif n.startswith("unmatched"):
                if own is None or not Path(task.exe()).is_relative_to(own):
                    editors += 1
            elif "-nullrhi" not in {s.lower() for s in task.cmdline()}:
                editors += 1
        except psutil.NoSuchProcess:
            continue
        except psutil.AccessDenied:
            editors += 1
    locks = Path(tempfile.gettempdir()) / "unmatched_modular_swarm_gpu_locks"
    return dict(other_ue=editors, blender=blenders, bake_slots=len(list(locks.glob("gpu_slot_*.lock"))))


def ready():
    """Gate on UE, the two Cycles slots and active Blender engines, not video playback."""
    jobs = peers()
    if jobs["other_ue"] or jobs["bake_slots"]:
        return None
    jobs["cpu_percent"] = round(psutil.cpu_percent(interval=0.85), 1)
    if jobs["cpu_percent"] > 60:
        return None
    try:
        usage = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=utilization.gpu", "--format=csv,noheader,nounits"],
            creationflags=subprocess.CREATE_NO_WINDOW,
            timeout=10,
            text=True,
        )
        jobs["desktop_gpu_percent"] = max(int(x) for x in usage.splitlines())
        if jobs["desktop_gpu_percent"] > 65:
            return None
        if jobs["blender"]:
            # The aggregate figure includes video playback and the desktop compositor.
            # Query all engines, including Compute and Copy. Never store other apps' identifiers.
            command = r"""$ErrorActionPreference='Stop'
$renderIds=@(Get-Process -Name 'blender','UnrealEditor','UnrealEditor-Cmd','Unmatched' -ErrorAction SilentlyContinue|ForEach-Object Id)
$observed=@(Get-CimInstance -ClassName Win32_PerfFormattedData_GPUPerformanceCounters_GPUEngine)
$render=@($observed|Where-Object {$_.UtilizationPercentage -gt 0 -and [int]$_.Name.Split('_')[1] -in $renderIds})
[PSCustomObject]@{
    counters=$observed.Count
    application_load= [int](($render|Measure-Object UtilizationPercentage -Sum).Sum)
    render_processes=$renderIds.Count
} | ConvertTo-Json -Compress"""
            measured = json.loads(
                subprocess.check_output(
                    ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command],
                    creationflags=subprocess.CREATE_NO_WINDOW,
                    timeout=25,
                    text=True,
                )
            )
            if (
                measured["counters"] <= 0
                or measured["render_processes"] < jobs["blender"]
                or measured["application_load"] > 5
            ):
                return None
            jobs["render_engine_percent_sum"] = measured["application_load"]
    except (OSError, subprocess.SubprocessError, ValueError):
        return None
    again = peers()
    if again["other_ue"] or again["bake_slots"] or again["blender"] > jobs["blender"]:
        return None
    return jobs


def monitor(command, folder, initial):
    counts = dict(samples=0, samples_with_other_ue=0, samples_with_bake=0, max_blender_processes=0)
    with subprocess.Popen(command, cwd=REPO, creationflags=subprocess.CREATE_NO_WINDOW) as proc:
        while True:
            job = peers(STAGED)
            counts["samples"] += 1
            counts["samples_with_other_ue"] += int(job["other_ue"] > 0)
            counts["samples_with_bake"] += int(job["bake_slots"] > 0)
            counts["max_blender_processes"] = max(job["blender"], counts["max_blender_processes"])
            try:
                code = proc.wait(timeout=1.5)
            except subprocess.TimeoutExpired:
                continue
            if code:
                raise subprocess.CalledProcessError(code, command)
            break
    write_text(
        folder / "concurrency.json",
        json.dumps(dict(before=initial, observed=counts), indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )


def inspect(folder, board):
    data = json.loads((folder / "bench-run.json").read_bytes())
    trace = (folder / "bench.trace.log").read_text(encoding="utf-8-sig", errors="replace")
    checks = data["referenceCheck"]
    view = data["trace"]["views"]
    if data["exitCode"] != 0 or not data["trace"]["done"] or data["trace"]["failed"]:
        raise ValueError(("Failed client", folder))
    if set(view) != {"K1", "K2x5"} or len(checks) != 2 or not all(c["reference"] for c in checks.values()):
        raise ValueError((board, checks, view.keys()))
    if "ARTPREVIEW heroesV2 fighter=f-1-hero modular=1 skin=classic parts=10 props=2" not in trace:
        raise ValueError("Little Red missing from the benchmark")
    mesh = re.search(r"click capsule fighter=f-1-hero mesh=(SK_LittleRed_Body) ", trace)
    if not mesh:
        raise ValueError("Missing Little Red click volume")
    if not re.search(r"BENCH view=K2x5 focus hero=f-1-hero", trace):
        raise ValueError("Zoom did not target Little Red")
    if not data["csv"] or not data["profileGpu"]:
        raise ValueError("Incomplete profiler recording")
    for k, h in data["shots"].items():
        if digest(folder / h["file"]) != h["sha256"]:
            raise ValueError(k)
    check = folder / "concurrency.json"
    return dict(
        concurrency=json.loads(check.read_bytes()) if check.is_file() else None,
        board=board,
        mesh=mesh[1],
        figure_count=len(set(re.findall(r"ARTPREVIEW heroesV2 fighter=(\S+)", trace))),
        modular_count=len(set(re.findall(r"ARTPREVIEW heroesV2 fighter=(\S+) modular=1", trace))),
        run_sha256=digest(folder / "bench-run.json"),
        exe_sha256=data["exeSha256"],
        views=view,
        reference=checks,
        images={k: h["sha256"] for k, h in data["shots"].items()},
        profile_gpu=[entry["summary"] for entry in data["profileGpu"]],
        csv=[
            dict(sha256=v["sha256"], frames=v["summary"]["frames"], rhi=v["summary"]["rhi"])
            for v in data["csv"]
        ],
    )


def measured(out, board, build):
    """Accept the first uncontended pass, regardless of FPS. Retain earlier passes for comparison."""
    names = [out / board] + sorted(out.glob(board + "-retry-*"))
    valid = []
    for name in names:
        folder = name / "r1"
        if not (folder / "bench-run.json").is_file():
            continue
        item = inspect(folder, board)
        if item["exe_sha256"] != build["exe_sha256"] or not item["concurrency"]:
            raise ValueError("Unverified build or parallel workload")
        item["pass_id"] = name.name
        valid.append(item)
    return valid


def contended(item):
    r = item["concurrency"]["observed"]
    return bool(r["samples_with_other_ue"] or r["samples_with_bake"])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("label", help="New folder name under scratch")
    parser.add_argument("--inspect-only", action="store_true")
    parser.add_argument(
        "--resume", action="store_true", help="Reuse complete runs of the same staged client"
    )
    parser.add_argument(
        "--retry-contended",
        action="store_true",
        help="With --resume, repeat only boards where a renderer or a bake started during capture",
    )
    args = parser.parse_args()
    if args.retry_contended and not args.resume:
        parser.error("--retry-contended needs --resume")
    exe = EXE
    if not re.fullmatch("[a-zA-Z0-9_-]{1,40}", args.label):
        raise ValueError(args.label)
    out = ROOT / "scratch" / args.label
    result = {}
    # Track both code and cooked assets. A new cook can keep the same executable.
    manifest = out / "staged.json"
    stamp = digest(STAGED / "BuildStamp.json")
    toc = digest(STAGED / "Unmatched/Content/Paks/Unmatched-Windows.utoc")
    build = dict(
        stamp_sha256=stamp,
        container_sha256=toc,
        exe_sha256=digest(STAGED / "Unmatched/Binaries/Win64/Unmatched.exe"),
    )
    if args.resume or args.inspect_only:
        if json.loads(manifest.read_bytes()) != build:
            raise ValueError("Staged client changed between benchmark runs")
    if not args.inspect_only:
        if (out.exists() and not args.resume) or not exe.is_file():
            raise ValueError("Use a fresh label and a staged client")
        out.mkdir(parents=True, exist_ok=args.resume)
        if not args.resume:
            write_text(manifest, json.dumps(build, indent=2) + "\n", encoding="utf-8", newline="\n")
        for board in ("Marmoreal", "Sarpedon"):
            prior = measured(out, board, build)
            if prior and (not args.retry_contended or any(not contended(x) for x in prior)):
                continue
            name = (
                board
                if not (out / board).exists()
                else f"{board}-retry-{len(list(out.glob(board + '-retry-*'))) + 1:03}"
            )
            done = out / name / "r1"
            if done.exists():
                raise ValueError("Choose a fresh benchmark output")
            print("Waiting for GPU for", name, flush=True)
            before = time.monotonic()
            os.environ["UE_CAPTURE_GPU_TOKEN"] = "1"
            while True:
                if time.monotonic() - before > 1800:
                    raise TimeoutError("GPU busy, retry with --resume")
                if not ready():
                    time.sleep(4)
                    continue
                with capture_gpu_token("LittleRed " + board, poll_s=3, wait_timeout_s=1800) as token:
                    if not token["taken"]:
                        raise RuntimeError("GPU token required")
                    # Release the token before waiting when an editor starts in the gap.
                    resources = ready()
                    if not resources:
                        continue
                    fixture = REPO / f"unreal/Unmatched/Config/Bench/S08Bench{board}-Huntsman.json"
                    monitor(
                        [
                            sys.executable,
                            "-B",
                            "-X",
                            "utf8",
                            str(BENCH),
                            "run",
                            "--variant",
                            "dx12-lumen-high-v2",
                            "--exe",
                            str(exe),
                            "--views",
                            "K1+K2x5",
                            "--out",
                            str(out),
                            "--name",
                            name,
                            "--bench-fixture",
                            str(fixture),
                            "--repeats",
                            "1",
                            "--warmup",
                            "6",
                            "--settle",
                            "3",
                            "--measure",
                            "8",
                            "--client-args=-S08ModularNextLevel+-BenchFocusFighter=LittleRed+-BenchModularSkin=LittleRed:classic+-nosound",
                        ],
                        done,
                        resources,
                    )
                    break
    parallel = []
    for board in ("Marmoreal", "Sarpedon"):
        candidates = measured(out, board, build)
        if not candidates:
            raise ValueError(("Incomplete benchmark", board))
        chosen = next((run for run in candidates if not contended(run)), candidates[0])
        result[board] = chosen
        parallel.extend(v for v in candidates if v is not chosen)
        if contended(chosen):
            print("Background overlap", board, "- retry with --resume --retry-contended")
    if any(r["exe_sha256"] != build["exe_sha256"] for r in result.values()):
        raise ValueError("Benchmark changed client executable")
    if (
        digest(STAGED / "BuildStamp.json") != stamp
        or digest(STAGED / "Unmatched/Content/Paks/Unmatched-Windows.utoc") != toc
    ):
        raise ValueError("Staged client changed while benchmarking")
    meta = dict(
        scope="Whole local board, animated idle. Two real maps. No server, audio off. No per-character cost inferred.",
        rendering="Win64 Development, High, 1920x1080, no FPS cap",
        status="PASS",
        runs=result,
        other_passes=parallel,
        selection="First pass without another UE process or occupied bake slot, otherwise the first recorded pass. All passes retained.",
        build=build,
    )
    write_text(
        (WORK / "render_cost.json"), json.dumps(meta, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    print("Verified both performance runs")


if __name__ == "__main__":
    main()
