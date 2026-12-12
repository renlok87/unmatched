"""Blender 5.2 Python packages and the project's shared two-slot OptiX queue.

The art tools are installed locally in some checkouts. A source-only checkout
must still participate in exactly the same queue. Never issue an unlocked bake.
"""

from contextlib import contextmanager
import json
import os
from pathlib import Path
import site
import sys
import tempfile
import time

SWARM = Path(__file__).resolve().parents[4] / "tools/art/modular-swarm"
QUEUE = Path(tempfile.gettempdir()) / "unmatched_modular_swarm_gpu_locks"


def bootstrap():
    if (SWARM / "core/env_bootstrap.py").is_file():
        sys.path.insert(0, str(SWARM))
        from core.env_bootstrap import bootstrap as configure

        configure()
    else:
        packages = site.getusersitepackages()
        if packages and Path(packages).is_dir() and packages not in sys.path:
            sys.path.append(packages)


@contextmanager
def _locked_slot(worker_name, max_slots, directory=QUEUE, timeout=900):
    """Same exclusive files and owner records as core.gpu_lock. Release only our own record."""
    if max_slots != 2:
        raise ValueError("Expected the shared two-slot GPU queue")
    directory.mkdir(parents=True, exist_ok=True)
    until = time.monotonic() + timeout
    while True:
        for slot in range(max_slots):
            path = directory / f"gpu_slot_{slot}.lock"
            owner = json.dumps(dict(pid=os.getpid(), worker=worker_name, acquired_at=time.time(), slot=slot))
            try:
                file = path.open("x", encoding="utf-8")
            except FileExistsError:
                continue
            with file:
                file.write(owner)
            try:
                yield slot
            finally:
                if path.is_file() and path.read_text(encoding="utf-8") == owner:
                    path.unlink()
            return
        if time.monotonic() >= until:
            raise TimeoutError("Both shared OptiX slots are occupied")
        time.sleep(0.5)


def GpuBakeSlot(*, worker_name, max_slots):
    if (SWARM / "core/gpu_lock.py").is_file():
        if str(SWARM) not in sys.path:
            sys.path.insert(0, str(SWARM))
        from core.gpu_lock import GpuBakeSlot as ProjectSlot

        return ProjectSlot(worker_name=worker_name, max_slots=max_slots)
    return _locked_slot(worker_name, max_slots)
