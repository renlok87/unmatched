"""Unit tests for tools/_common (AUD-ARC-07)."""
from __future__ import annotations

import builtins
import os
import sys
from pathlib import Path

import pytest

TOOLS_DIR = Path(__file__).resolve().parents[1]
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from _common import (  # noqa: E402
    ProcessListUnavailable,
    art_worktree_path,
    get_process_identity,
    list_processes,
    load_json,
    main_checkout_root,
    mcp_client_path,
    process_matches,
    repo_root,
    sha256_file,
    write_json_atomic,
)


def test_repo_root_discovers_checkout_and_respects_env(tmp_path):
    root = repo_root(Path(__file__))
    assert (root / ".git").exists()
    assert repo_root(env={"UNMATCHED_REPO_ROOT": str(tmp_path)}) == tmp_path.resolve()
    assert main_checkout_root(env={"UNMATCHED_MAIN_CHECKOUT": str(tmp_path)}) == tmp_path.resolve()
    assert art_worktree_path(env={}) is None
    assert art_worktree_path(env={"UNMATCHED_ART_WORKTREE": str(tmp_path)}) == tmp_path
    assert mcp_client_path("blender_mcp.py", env={"UNMATCHED_MCP_CLIENTS_DIR": str(tmp_path)}) == tmp_path / "blender_mcp.py"
    assert mcp_client_path("blender_mcp.py", env={}).name == "blender_mcp.py"


def test_io_sha256_and_atomic_json_no_bom(tmp_path):
    p = tmp_path / "sub" / "data.json"
    write_json_atomic(p, {"hello": "мир", "n": 42})
    raw = p.read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf")
    assert raw.endswith(b"\n")
    assert load_json(p) == {"hello": "мир", "n": 42}
    assert len(sha256_file(p)) == 64


def test_process_identity_and_fail_closed_match():
    me = get_process_identity(os.getpid())
    assert me is not None and me["pid"] == os.getpid()
    assert process_matches(os.getpid(), exe=sys.executable, create_time_utc=me["create_time_utc"])
    assert not process_matches(os.getpid(), exe="C:/fake/UnrealEditor.exe", create_time_utc=me["create_time_utc"])
    assert not process_matches(os.getpid(), exe=sys.executable, create_time_utc=(me["create_time_utc"] or 0) - 3600)
    assert not process_matches(os.getpid(), exe=sys.executable, create_time_utc=100.0, identity={"pid": 1, "exe": "", "name": "", "create_time_utc": None})


def test_list_processes_fails_closed_when_psutil_missing_and_fallback_disabled(monkeypatch):
    real_import = builtins.__import__

    def fake_import(name, *args, **kwargs):
        if name == "psutil":
            raise ImportError("blocked for test")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", fake_import)
    with pytest.raises(ProcessListUnavailable):
        list_processes(allow_powershell_fallback=False)
