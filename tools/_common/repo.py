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


def art_worktree_path(env: Mapping[str, str] | None = None) -> Path | None:
    """Return optional art-foundation worktree path from UNMATCHED_ART_WORKTREE."""
    e = os.environ if env is None else env
    raw = (e.get("UNMATCHED_ART_WORKTREE") or "").strip()
    return Path(raw) if raw else None
