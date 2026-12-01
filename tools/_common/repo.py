"""Repository root and optional worktree discovery without hardcoded user paths."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Mapping


def repo_root(start: Path | str | None = None, env: Mapping[str, str] | None = None) -> Path:
    """Resolve the repository root via UNMATCHED_REPO_ROOT or upward .git search."""
    e = os.environ if env is None else env
    override = (e.get("UNMATCHED_REPO_ROOT") or "").strip()
    if override:
        return Path(override).resolve()

    anchor = Path(start).resolve() if start is not None else Path(__file__).resolve()
    if anchor.is_file():
        anchor = anchor.parent
    for cand in (anchor, *anchor.parents):
        if (cand / ".git").exists():
            return cand
    return Path(__file__).resolve().parents[2]


def main_checkout_root(start: Path | str | None = None, env: Mapping[str, str] | None = None) -> Path:
    """Resolve the main checkout root (resolving a git worktree's .git file back to its parent checkout)."""
    e = os.environ if env is None else env
    override = (e.get("UNMATCHED_MAIN_CHECKOUT") or "").strip()
    if override:
        return Path(override).resolve()

    root = repo_root(start, env=e)
    dot_git = root / ".git"
    if dot_git.is_file():
        try:
            text = dot_git.read_text(encoding="utf-8", errors="ignore").strip()
            if text.lower().startswith("gitdir:"):
                gitdir = Path(text.split(":", 1)[1].strip())
                if not gitdir.is_absolute():
                    gitdir = (root / gitdir).resolve()
                if gitdir.parent.name == "worktrees" and gitdir.parent.parent.name == ".git":
                    return gitdir.parent.parent.parent
        except OSError:
            pass
    return root


def art_worktree_path(env: Mapping[str, str] | None = None) -> Path | None:
    """Return optional art-foundation worktree path from UNMATCHED_ART_WORKTREE."""
    e = os.environ if env is None else env
    raw = (e.get("UNMATCHED_ART_WORKTREE") or "").strip()
    return Path(raw) if raw else None


def mcp_client_path(name: str, env: Mapping[str, str] | None = None) -> Path:
    """Return path to an MCP client helper under UNMATCHED_MCP_CLIENTS_DIR or ~/.claude/mcp-servers/clients."""
    e = os.environ if env is None else env
    override = (e.get("UNMATCHED_MCP_CLIENTS_DIR") or "").strip()
    base = Path(override) if override else (Path.home() / ".claude" / "mcp-servers" / "clients")
    return base / name
