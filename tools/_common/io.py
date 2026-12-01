"""Atomic JSON and streaming SHA-256 helpers shared across tools."""
from __future__ import annotations

import hashlib
import json
import os
import time
import uuid
from pathlib import Path
from typing import Any


def sha256_file(path: Path | str, chunk_size: int = 1 << 20) -> str:
    """Compute hex SHA-256 of a file using fixed-size streaming reads."""
    h = hashlib.sha256()
    with Path(path).open("rb") as fh:
        for chunk in iter(lambda: fh.read(chunk_size), b""):
            h.update(chunk)
    return h.hexdigest()


def load_json(path: Path | str) -> Any:
    """Load UTF-8 JSON (tolerating an optional UTF-8 BOM)."""
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def write_json_atomic(
    path: Path | str,
    data: Any,
    *,
    indent: int = 2,
    trailing_newline: bool = True,
    ensure_ascii: bool = False,
    sort_keys: bool = False,
    default: Any = None,
    newline: str | None = "\n",
) -> None:
    """Write UTF-8 JSON (without BOM) atomically via a unique temp file + os.replace."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_name(f".{target.name}.tmp.{os.getpid()}.{uuid.uuid4().hex[:8]}")
    payload = json.dumps(data, ensure_ascii=ensure_ascii, indent=indent, sort_keys=sort_keys, default=default)
    if trailing_newline:
        payload += "\n"
    try:
        tmp.write_text(payload, encoding="utf-8", newline=newline)
        for attempt in range(6):
            try:
                os.replace(tmp, target)
                break
            except PermissionError:
                if attempt == 5:
                    raise
                time.sleep(0.02 * (attempt + 1))
    except Exception:
        tmp.unlink(missing_ok=True)
        raise
