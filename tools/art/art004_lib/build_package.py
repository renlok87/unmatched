"""Build and package commands for ART-004 live K2."""
from __future__ import annotations

import datetime as dt
import json
import re
import subprocess
import time
from pathlib import Path

from .config import (
    ASSET_REGISTRY,
    BIN_EXE,
    DEFAULT_GUS,
    MESH,
    NO_WINDOW,
    PACKAGE,
    STAGED_GUS,
    STAGED_INNER_EXE,
    STAGED_ROOT_EXE,
    UE_ROOT,
    UPROJECT,
    now_local,
    rel,
    sha256_file,
    write_json,
)
from .system import free_virtual_gb, ini_value, ps, ps_quote, select_string, shared_definitions


def cmd_build(a) -> int:
    out = Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    mem = free_virtual_gb()
    # Error 1455 (paging file too small) hit PCH compiles on 2026-09-28 with XGE and 4 actions. The
    # commit limit, not RAM, is the constraint (4 GB page file): 4 actions only with >= 20 GB free commit.
    par = a.max_parallel or (4 if mem["freeCommitGB"] >= 20 else 2)
    flags = ["-WaitMutex", "-NoXGE", "-NoUBA", f"-MaxParallelActions={par}"] + (a.extra or [])
    log = out / f"{a.label}-game-build.log"
    bat = UE_ROOT / "Engine" / "Build" / "BatchFiles" / "Build.bat"
    arglist = ",".join(ps_quote(x) for x in ["Unmatched", "Win64", "Development", str(UPROJECT)] + flags)
    started = time.time()
    rec = {"schema": "unmatched.art004-build/1", "label": a.label, "target": "Unmatched Win64 Development",
           "startedLocal": now_local(), "flags": flags, "maxParallelActions": par, "memoryBefore": mem,
           "command": f"Build.bat Unmatched Win64 Development <uproject> {' '.join(flags)}",
           "launcher": "powershell Start-Process -WindowStyle Hidden -Wait (no console window)",
           "log": rel(log)}
    r = ps(f"$p = Start-Process -FilePath {ps_quote(bat)} -ArgumentList @({arglist}) -WindowStyle Hidden "
           f"-PassThru -Wait -RedirectStandardOutput {ps_quote(log)} -RedirectStandardError {ps_quote(str(log) + '.err')}; "
           "Write-Output \"EXIT=$($p.ExitCode)\"")
    m = re.search(r"EXIT=(-?\d+)", r.stdout)
    rec["exitCode"] = int(m.group(1)) if m else None
    rec["durationS"] = round(time.time() - started, 1)
    rec["finishedLocal"] = now_local()
    rec["resultLines"] = select_string(log, r"Result: (Succeeded|Failed)")
    rec["errorLines"] = select_string(log, r"error C\d+|error LNK\d+|fatal error|C3859|C1076|1455")[:20]
    rec["result"] = ("Succeeded" if any("Result: Succeeded" in x for x in rec["resultLines"])
                     and not any("Result: Failed" in x for x in rec["resultLines"]) else "Failed")
    defs = shared_definitions()
    rec["sharedDefinitionsWithLiveCoding"] = defs
    rec["withLiveCodingValues"] = sorted({v for v in defs.values() if v is not None})
    rec["exe"] = {"path": rel(BIN_EXE), "sha256": sha256_file(BIN_EXE) if BIN_EXE.is_file() else None,
                  "mtimeLocal": dt.datetime.fromtimestamp(BIN_EXE.stat().st_mtime).astimezone().isoformat(timespec="seconds")
                  if BIN_EXE.is_file() else None}
    mapfile = BIN_EXE.with_suffix(".map")
    if "-MapFile" in flags and mapfile.is_file():
        rec["mapFile"] = {"path": rel(mapfile), "sha256": sha256_file(mapfile)}
    write_json(out / f"{a.label}-build.json", rec)
    print(json.dumps({k: rec[k] for k in ("label", "result", "exitCode", "durationS", "withLiveCodingValues",
                                           "maxParallelActions")}, ensure_ascii=False))
    print("exe sha256", rec["exe"]["sha256"])
    return 0 if rec["result"] == "Succeeded" else 1


def cmd_package(a) -> int:
    out = Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    log = out / f"{a.label}-package.log"
    started = time.time()
    rec = {"schema": "unmatched.art004-package/1", "label": a.label, "startedLocal": now_local(),
           "mode": "direct-uat-no-guard" if a.direct else "package-client.ps1 -SkipBuild", "log": rel(log),
           "sharedDefinitionsBefore": shared_definitions()}
    if a.direct:
        uat = UE_ROOT / "Engine" / "Build" / "BatchFiles" / "RunUAT.bat"
        args = ["BuildCookRun", f"-project={UPROJECT}", "-noP4", "-platform=Win64", "-clientconfig=Development",
                "-cook", "-stage", "-pak", "-package", "-compressed", "-skipbuild", "-unattended", "-nosplash",
                "-AdditionalCookerArgs=-ini:EditorPerProjectUserSettings:[/Script/ModelContextProtocol."
                "ModelContextProtocolSettings]:bAutoStartServer=False"]
        arglist = ",".join(ps_quote(x) for x in args)
        r = ps(f"$p = Start-Process -FilePath {ps_quote(uat)} -ArgumentList @({arglist}) -WindowStyle Hidden "
               f"-PassThru -Wait -RedirectStandardOutput {ps_quote(log)} -RedirectStandardError {ps_quote(str(log) + '.err')}; "
               "Write-Output \"UAT_EXIT=$($p.ExitCode)\"")
        stdout = r.stdout + r.stderr
    else:
        r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(PACKAGE),
                            "-SkipBuild", "-Log", str(log)], capture_output=True, text=True, encoding="utf-8",
                           errors="replace", creationflags=NO_WINDOW)
        stdout = r.stdout + r.stderr
    (out / f"{a.label}-package.stdout.txt").write_text(stdout, encoding="utf-8", newline="\n")
    m = re.search(r"UAT_EXIT=(-?\d+)", stdout)
    rec["uatExit"] = int(m.group(1)) if m else None
    rec["scriptExit"] = r.returncode
    rec["refusedByGuard"] = "built with -NoLiveCoding" in stdout
    rec["durationS"] = round(time.time() - started, 1)
    rec["finishedLocal"] = now_local()
    rec["buildSuccessful"] = bool(log.is_file() and select_string(log, "BUILD SUCCESSFUL", simple=True))
    reg = {}
    if ASSET_REGISTRY.is_file():
        for name in MESH.values():
            reg[name] = bool(select_string(ASSET_REGISTRY, name, simple=True))
        rec["assetRegistry"] = {"path": rel(ASSET_REGISTRY), "sha256": sha256_file(ASSET_REGISTRY), "contains": reg}
    ok_stage = STAGED_INNER_EXE.is_file() and BIN_EXE.is_file()
    rec["exe"] = {
        "binariesSha256": sha256_file(BIN_EXE) if BIN_EXE.is_file() else None,
        "stagedInnerSha256": sha256_file(STAGED_INNER_EXE) if STAGED_INNER_EXE.is_file() else None,
        "stagedRootStubSha256": sha256_file(STAGED_ROOT_EXE) if STAGED_ROOT_EXE.is_file() else None,
        "stagedInnerPath": rel(STAGED_INNER_EXE),
        "note": "the staged ROOT Unmatched.exe is a launcher stub; only the inner Binaries/Win64 exe is compared"}
    rec["exe"]["innerEqualsBinaries"] = ok_stage and rec["exe"]["binariesSha256"] == rec["exe"]["stagedInnerSha256"]
    rec["frameRateLimit"] = {"defaultGameUserSettings": ini_value(DEFAULT_GUS, "FrameRateLimit"),
                             "stagedGameUserSettings": ini_value(STAGED_GUS, "FrameRateLimit"),
                             "stagedGameUserSettingsExists": STAGED_GUS.is_file()}
    write_json(out / f"{a.label}-package.json", rec)
    print(json.dumps({k: rec.get(k) for k in ("label", "mode", "uatExit", "scriptExit", "refusedByGuard",
                                               "buildSuccessful")}, ensure_ascii=False))
    print(json.dumps(rec.get("assetRegistry", {}).get("contains"), ensure_ascii=False), rec["exe"]["innerEqualsBinaries"])
    if a.expect_refusal:
        return 0 if rec["refusedByGuard"] and rec["scriptExit"] != 0 else 1
    good = rec["buildSuccessful"] and rec["exe"]["innerEqualsBinaries"] and all(reg.values() or [False])
    return 0 if good else 1
