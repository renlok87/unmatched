"""bpy-free helpers shared by the Blender stages and the system-python stages of the H2 bake."""

import hashlib
import json
from pathlib import Path

import sys
_COMMON_TOOLS_DIR = Path(__file__).resolve().parents[3]
if str(_COMMON_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_COMMON_TOOLS_DIR))
from _common.io import sha256_file as _common_sha256_file, load_json as _common_load_json, write_json_atomic as _common_write_json_atomic  # noqa: E402

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
BLENDER_EXE = "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe"
STAGE_MARKER = "H2_BAKE_STAGE_OK"


def sha256(path):
    return _common_sha256_file(path)


def rel(path):
    """Repository-relative posix path (absolute if outside the repository)."""
    p = Path(path).resolve()
    try:
        return p.relative_to(REPO.resolve()).as_posix()
    except ValueError:
        return p.as_posix()


def load_json(path):
    return _common_load_json(path)


def write_json(path, data):
    _common_write_json_atomic(path, data, indent=2, sort_keys=True, ensure_ascii=False)


def r(value, nd=6):
    return round(float(value), nd)


def rv(values, nd=6):
    return [r(v, nd) for v in values]


def run_paths(run_dir):
    run = Path(run_dir).resolve()
    return {name: run / name for name in ("export", "textures", "reports", "preview", "work", "logs")} | {"run": run}


def repo_path(p):
    return (REPO / p).resolve()
