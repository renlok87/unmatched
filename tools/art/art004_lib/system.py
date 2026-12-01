"""Windows PowerShell, process inspection, .env, and INI helpers for ART-004 live K2."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from .config import BACKEND_ENV, GAME_DEFS, NO_WINDOW, PROJECT_DIR


def ps(command: str, timeout: int | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", command],
                          capture_output=True, text=True, encoding="utf-8", errors="replace",
                          timeout=timeout, creationflags=NO_WINDOW)


def ps_quote(s: str) -> str:
    return "'" + str(s).replace("'", "''") + "'"


def select_string(path: Path, pattern: str, simple: bool = False) -> list[str]:
    """Authoritative text search (handles the UTF-16 Build.bat log)."""
    sm = " -SimpleMatch" if simple else ""
    r = ps(f"Select-String -LiteralPath {ps_quote(path)}{sm} -Pattern {ps_quote(pattern)} | "
           "ForEach-Object { $_.Line }")
    return [ln for ln in r.stdout.splitlines() if ln.strip()]


def free_virtual_gb() -> dict:
    r = ps("$os=Get-CimInstance Win32_OperatingSystem; '{0} {1} {2} {3}' -f "
           "$os.TotalVisibleMemorySize,$os.FreePhysicalMemory,$os.TotalVirtualMemorySize,$os.FreeVirtualMemory")
    a = [int(x) for x in r.stdout.split()]
    return {"totalRamGB": round(a[0] / 2**20, 1), "freeRamGB": round(a[1] / 2**20, 1),
            "commitLimitGB": round(a[2] / 2**20, 1), "freeCommitGB": round(a[3] / 2**20, 1)}


def shared_definitions() -> dict:
    out = {}
    for p in sorted(GAME_DEFS.rglob("SharedDefinitions.*.h")):
        m = re.search(rb"#define WITH_LIVE_CODING (\d)", p.read_bytes())
        out[p.relative_to(PROJECT_DIR).as_posix()] = int(m.group(1)) if m else None
    return out


def listeners(port: int) -> list[int]:
    r = subprocess.run(["netstat", "-ano", "-p", "TCP"], capture_output=True, text=True, errors="replace",
                       creationflags=NO_WINDOW)
    pids = set()
    for ln in r.stdout.splitlines():
        parts = ln.split()
        if len(parts) >= 5 and parts[1].endswith(f":{port}") and parts[3].upper() == "LISTENING":
            pids.add(int(parts[4]))
    return sorted(pids)


def process_info(pid: int) -> dict:
    r = ps(f"$p=Get-CimInstance Win32_Process -Filter 'ProcessId={pid}'; if ($p) {{ "
           "[pscustomobject]@{pid=$p.ProcessId; parent=$p.ParentProcessId; name=$p.Name; exe=$p.ExecutablePath; "
           "cmd=$p.CommandLine; created=$p.CreationDate.ToString('o')} | ConvertTo-Json -Compress }")
    try:
        return json.loads(r.stdout.strip() or "{}")
    except ValueError:
        return {"pid": pid, "raw": r.stdout.strip()}


def load_backend_env() -> dict:
    env = {}
    for ln in BACKEND_ENV.read_text(encoding="utf-8").splitlines():
        if "=" in ln and not ln.lstrip().startswith("#"):
            k, v = ln.split("=", 1)
            env[k.strip()] = v.strip()
    return env


def ini_value(p: Path, key: str) -> str | None:
    if not p.is_file():
        return None
    for ln in p.read_text(encoding="utf-8-sig", errors="replace").splitlines():
        if ln.strip().lower().startswith(key.lower() + "="):
            return ln.split("=", 1)[1].strip()
    return None


def find_client_pids(since: float) -> list[dict]:
    r = ps("Get-CimInstance Win32_Process -Filter \"Name='Unmatched.exe'\" | ForEach-Object { "
           "[pscustomobject]@{pid=$_.ProcessId; parent=$_.ParentProcessId; exe=$_.ExecutablePath; "
           "created=$_.CreationDate.ToString('o')} } | ConvertTo-Json -Compress")
    try:
        d = json.loads(r.stdout.strip() or "[]")
    except ValueError:
        return []
    return d if isinstance(d, list) else [d]
