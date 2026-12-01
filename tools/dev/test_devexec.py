"""Unit tests for tools/dev/devexec.py safety invariants (AUD-P0-12, AUD-P1-15)."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

TOOLS_DEV = Path(__file__).resolve().parent
if str(TOOLS_DEV) not in sys.path:
    sys.path.insert(0, str(TOOLS_DEV))

import devexec  # noqa: E402


def test_alive_rejects_reused_pid_with_wrong_exe_or_create_time():
    # Current Python process is alive, but does not match UnrealEditor.exe
    fake_session = {
        "pid": os.getpid(),
        "exe": r"C:\Program Files\Epic Games\UE_5.9\Engine\Binaries\Win64\UnrealEditor.exe",
        "create_time_utc": 1.0,
    }
    assert devexec.alive(fake_session) is False


def test_cmd_stop_never_kills_reused_pid(tmp_path, monkeypatch):
    monkeypatch.setattr(devexec, "DIR", tmp_path)
    monkeypatch.setattr(devexec, "SESSION", tmp_path / "session.json")
    monkeypatch.setattr(devexec, "LOG", tmp_path / "client.log")
    devexec.SESSION.write_text(
        json.dumps(
            {
                "pid": os.getpid(),
                "exe": r"C:\Program Files\Epic Games\UE_5.9\Engine\Binaries\Win64\UnrealEditor.exe",
                "create_time_utc": 1.0,
            }
        ),
        encoding="utf-8",
    )
    killed = []
    monkeypatch.setattr(devexec.subprocess, "run", lambda *a, **kw: killed.append(a))
    rc = devexec.cmd_stop(None)
    assert rc == 0
    assert killed == []
    assert not devexec.SESSION.exists()


def test_read_log_from_missing_file_returns_empty(tmp_path, monkeypatch):
    monkeypatch.setattr(devexec, "LOG", tmp_path / "missing.log")
    assert devexec.read_log_from(0) == ""
