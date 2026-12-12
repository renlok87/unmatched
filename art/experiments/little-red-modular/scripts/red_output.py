"""Publish generated reports and reference captures atomically on Windows."""

from contextlib import contextmanager
import os
from pathlib import Path
import tempfile
import time


@contextmanager
def pending_output(target):
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=target.parent, prefix=".red-", suffix=".tmp", delete=False) as f:
        pending = Path(f.name)
    try:
        yield pending
        for i in range(24):
            try:
                os.replace(pending, target)
                return
            except OSError as error:
                if getattr(error, "winerror", None) not in (5, 32, 33, 1224) or i == 23:
                    raise
                time.sleep(0.2)
    finally:
        pending.unlink(missing_ok=True)


def write_text(target, data, encoding="utf-8", newline=None):
    with pending_output(target) as temp:
        temp.write_text(data, encoding=encoding, newline=newline)
