"""Fail-closed process inspection and PID-reuse-safe process matching."""
from __future__ import annotations

import datetime as _dt
import json
import os
import re
import subprocess
from pathlib import Path
from typing import Any, Iterable


class ProcessListUnavailable(RuntimeError):
    """Raised when running processes cannot be enumerated reliably (fail-closed)."""


def _norm_path(value: str | None) -> str:
    if not value:
        return ""
    return str(value).replace("\\", "/").strip().lower()


def _parse_cim_date(raw: Any) -> float | None:
    """Parse PowerShell ConvertTo-Json DateTime ('/Date(1700000000000)/' or ISO-8601) into epoch seconds."""
    if raw is None:
        return None
    if isinstance(raw, (int, float)):
        return float(raw)
    text = str(raw).strip()
    if not text:
        return None
    m = re.match(r"^/Date\((-?\d+)(?:[+-]\d+)?\)/$", text)
    if m:
        return int(m.group(1)) / 1000.0
    try:
        dt = _dt.datetime.fromisoformat(text.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=_dt.timezone.utc)
        return dt.timestamp()
    except ValueError:
        return None


def _ps_cim_processes(pid: int | None = None) -> list[dict[str, Any]]:
    """Windows fallback using Get-CimInstance Win32_Process. Raises ProcessListUnavailable on failure."""
    if os.name != "nt":
        raise ProcessListUnavailable("psutil unavailable and Win32_Process CIM fallback is Windows-only")
    filter_arg = f" -Filter 'ProcessId = {int(pid)}'" if pid is not None else ""
    cmd = (
        f"Get-CimInstance Win32_Process{filter_arg} | "
        "Select-Object ProcessId,Name,ExecutablePath,CommandLine,CreationDate | "
        "ConvertTo-Json -Compress"
    )
    try:
        res = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", cmd],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
    except Exception as exc:
        raise ProcessListUnavailable(f"Win32_Process query failed: {exc}") from exc
    if res.returncode != 0:
        raise ProcessListUnavailable(
            f"Win32_Process query exited {res.returncode}: {(res.stderr or '').strip()[:200]}"
        )
    raw = (res.stdout or "").strip()
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
    except ValueError as exc:
        raise ProcessListUnavailable(f"Win32_Process returned invalid JSON: {exc}") from exc
    rows = [parsed] if isinstance(parsed, dict) else parsed if isinstance(parsed, list) else []
    out: list[dict[str, Any]] = []
    for r in rows:
        if not isinstance(r, dict) or r.get("ProcessId") is None:
            continue
        out.append(
            {
                "pid": int(r["ProcessId"]),
                "name": str(r.get("Name") or ""),
                "exe": str(r.get("ExecutablePath") or ""),
                "cmdline": str(r.get("CommandLine") or ""),
                "create_time_utc": _parse_cim_date(r.get("CreationDate")),
            }
        )
    return out


def list_processes(
    names: Iterable[str] | None = None,
    *,
    allow_powershell_fallback: bool = True,
) -> list[dict[str, Any]]:
    """Enumerate running processes. Fail-closed: raises ProcessListUnavailable if inspection fails."""
    wanted = {n.lower() for n in names} if names is not None else None
    try:
        import psutil  # noqa: PLC0415
    except ImportError as exc:
        if not allow_powershell_fallback:
            raise ProcessListUnavailable("psutil is not installed") from exc
        rows = _ps_cim_processes()
        if wanted is None:
            return rows
        return [r for r in rows if r["name"].lower() in wanted]

    out: list[dict[str, Any]] = []
    for pr in psutil.process_iter(["pid", "name", "exe", "cmdline", "create_time"]):
        try:
            info = pr.info
            name = str(info.get("name") or "")
            if wanted is not None and name.lower() not in wanted:
                continue
            cmdline = info.get("cmdline")
            cmd_str = " ".join(cmdline) if isinstance(cmdline, list) else str(cmdline or "")
            ctime = info.get("create_time")
            out.append(
                {
                    "pid": int(info["pid"]),
                    "name": name,
                    "exe": str(info.get("exe") or ""),
                    "cmdline": cmd_str,
                    "create_time_utc": float(ctime) if ctime is not None else None,
                }
            )
        except Exception:  # noqa: BLE001 - process vanished or access denied
            continue
    return out


def get_process_identity(
    pid: int,
    *,
    allow_powershell_fallback: bool = True,
) -> dict[str, Any] | None:
    """Return {pid, name, exe, cmdline, create_time_utc} for PID, or None if not running.

    Raises ProcessListUnavailable when process inspection itself cannot run.
    """
    pid = int(pid)
    if pid <= 0:
        return None
    try:
        import psutil  # noqa: PLC0415
    except ImportError as exc:
        if not allow_powershell_fallback:
            raise ProcessListUnavailable("psutil is not installed") from exc
        rows = _ps_cim_processes(pid=pid)
        return rows[0] if rows else None

    try:
        pr = psutil.Process(pid)
        if not pr.is_running() or pr.status() == psutil.STATUS_ZOMBIE:
            return None
        try:
            exe = pr.exe() or ""
        except Exception:  # noqa: BLE001
            exe = ""
        try:
            cmd = " ".join(pr.cmdline() or [])
        except Exception:  # noqa: BLE001
            cmd = ""
        try:
            ctime = float(pr.create_time())
        except Exception:  # noqa: BLE001
            ctime = None
        return {
            "pid": pid,
            "name": pr.name() or "",
            "exe": exe,
            "cmdline": cmd,
            "create_time_utc": ctime,
        }
    except psutil.NoSuchProcess:
        return None
    except psutil.AccessDenied:
        # Process exists, cannot inspect details — return minimal identity so callers can fail-closed on mismatch.
        return {"pid": pid, "name": "", "exe": "", "cmdline": "", "create_time_utc": None}


def process_matches(
    pid: int,
    *,
    exe: str | None = None,
    create_time_utc: float | None = None,
    time_tol_s: float = 2.0,
    identity: dict[str, Any] | None = None,
) -> bool:
    """Verify PID is alive and matches the expected executable and creation time (fail-closed)."""
    info = get_process_identity(pid) if identity is None else identity
    if info is None:
        return False
    if exe:
        want = _norm_path(exe)
        got = _norm_path(info.get("exe"))
        got_name = _norm_path(info.get("name"))
        want_name = Path(want).name
        if not got and not got_name:
            return False
        if got:
            if got != want and Path(got).name != want_name:
                return False
        elif got_name != want_name:
            return False
    if create_time_utc is not None:
        got_time = info.get("create_time_utc")
        if got_time is None:
            return False
        if abs(float(got_time) - float(create_time_utc)) > time_tol_s:
            return False
    return True
