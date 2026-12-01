"""Unit tests for fail-closed git_lock.py (AUD-P0-14)."""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import git_lock as gl  # noqa: E402


def test_git_lock_fails_closed_when_process_list_unavailable(tmp_path, monkeypatch):
    git_dir = tmp_path / ".git"
    git_dir.mkdir()
    lock = git_dir / "index.lock"
    lock.write_text("busy", encoding="utf-8")
    old = time.time() - 600
    os.utime(lock, (old, old))

    monkeypatch.setattr(gl, "git_processes", lambda: (_ for _ in ()).throw(gl.ProcessListUnavailable("no psutil")))
    res = gl.inspect(tmp_path, stale_sec=120.0)
    assert res["verdict"] == "unknown"
    assert "error" in res

    rc = gl.main(["--repo", str(tmp_path), "--stale-sec", "120", "--remove-stale", "--json"])
    assert rc == 1
    assert lock.exists()
