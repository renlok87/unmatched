"""I/O, hashing, process, file-inspection, and snapshot utilities for tripo-pipeline."""

from __future__ import annotations

import datetime as _dt
import hashlib
import json
import os
import struct
import sys
import time
from pathlib import Path

from .constants import PipelineError, SNAPSHOT_EXCLUDE, TOOL_DIR

_TOOLS_DIR = TOOL_DIR.parent
if str(_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_TOOLS_DIR))
from _common import load_json, repo_root, sha256_file, write_json_atomic  # noqa: E402


def now_iso() -> str:
    return _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds")


def canonical(data) -> str:
    return json.dumps(data, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def sha256_json(data) -> str:
    return hashlib.sha256(canonical(data).encode("utf-8")).hexdigest()


def dump_json(data) -> str:
    return json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def atomic_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp-%d" % os.getpid())
    with open(tmp, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)
        handle.flush()
        os.fsync(handle.fileno())
    for attempt in range(20):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:  # Windows: a reader (AV, indexer) briefly holds the file
            time.sleep(0.05 * (attempt + 1))
    os.replace(tmp, path)


def rel_posix(path: Path, base: Path) -> str:
    return Path(os.path.relpath(path, base)).as_posix()


def is_within(child: Path, parent: Path) -> bool:
    try:
        child.resolve().relative_to(parent.resolve())
        return True
    except ValueError:
        return False


def pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if os.name == "nt":
        import ctypes

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        handle = kernel32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not handle:
            return ctypes.get_last_error() == 5  # access denied => process exists
        try:
            code = ctypes.c_ulong()
            if not kernel32.GetExitCodeProcess(handle, ctypes.byref(code)):
                return True
            return code.value == 259  # STILL_ACTIVE
        finally:
            kernel32.CloseHandle(handle)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _no_window() -> dict:
    if os.name == "nt":
        return {"creationflags": 0x08000000}  # CREATE_NO_WINDOW
    return {}


# --------------------------------------------------------------- file inspectors

def inspect_glb(path: Path) -> dict:
    """Stdlib-only structural read of a binary glTF (JSON chunk only)."""
    with open(path, "rb") as handle:
        header = handle.read(20)
        if len(header) < 20:
            raise PipelineError("GLB too short: %s" % path)
        magic, version, _length = struct.unpack_from("<4sII", header, 0)
        chunk_length, chunk_type = struct.unpack_from("<I4s", header, 12)
        if magic != b"glTF" or chunk_type != b"JSON":
            raise PipelineError("not a binary glTF: %s" % path)
        doc = json.loads(handle.read(chunk_length).decode("utf-8"))
    accessors = doc.get("accessors", [])
    meshes = []
    modes = set()
    for mesh in doc.get("meshes", []):
        tris = 0
        for prim in mesh.get("primitives", []):
            mode = prim.get("mode", 4)
            modes.add(mode)
            if "indices" in prim:
                count = accessors[prim["indices"]]["count"]
            else:
                count = accessors[prim["attributes"]["POSITION"]]["count"]
            if mode == 4:
                tris += count // 3
        meshes.append({"name": mesh.get("name"), "triangles": tris})
    return {
        "format": "glb",
        "gltf_version": version,
        "generator": doc.get("asset", {}).get("generator"),
        "mesh_count": len(meshes),
        "triangles": sum(m["triangles"] for m in meshes),
        "materials": len(doc.get("materials", [])),
        "images": len(doc.get("images", [])),
        "skins": len(doc.get("skins", [])),
        "animations": len(doc.get("animations", [])),
        "primitive_modes": sorted(modes),
        "meshes": sorted(meshes, key=lambda m: str(m["name"])),
    }


def inspect_png(path: Path) -> dict:
    with open(path, "rb") as handle:
        head = handle.read(33)
    if head[:8] != b"\x89PNG\r\n\x1a\n" or head[12:16] != b"IHDR":
        return {"format": "unknown"}
    width, height, depth, color = struct.unpack(">IIBB", head[16:26])
    return {"format": "png", "pixels": [width, height], "bit_depth": depth, "color_type": color}


def inspect_jpeg(path: Path) -> dict:
    with open(path, "rb") as handle:
        data = handle.read(1 << 20)
    if data[:2] != b"\xff\xd8":
        return {"format": "unknown"}
    i = 2
    while i + 9 < len(data):
        if data[i] != 0xFF:
            i += 1
            continue
        marker = data[i + 1]
        if marker in (0xC0, 0xC1, 0xC2):
            height, width = struct.unpack(">HH", data[i + 5:i + 9])
            return {"format": "jpeg", "pixels": [width, height]}
        seg = struct.unpack(">H", data[i + 2:i + 4])[0]
        i += 2 + seg
    return {"format": "jpeg", "pixels": None}


def inspect_file(path: Path) -> dict:
    suffix = path.suffix.lower()
    if suffix == ".glb":
        return inspect_glb(path)
    if suffix == ".png":
        return inspect_png(path)
    if suffix in (".jpg", ".jpeg"):
        return inspect_jpeg(path)
    return {"format": suffix.lstrip(".") or "unknown"}


def snapshot(run_dir: Path) -> dict:
    files = {}
    for path in sorted(run_dir.rglob("*")):
        rel = rel_posix(path, run_dir)
        if not path.is_file() or rel in SNAPSHOT_EXCLUDE or rel.startswith(".staging/"):
            continue
        st = path.stat()
        files[rel] = {"sha256": sha256_file(path), "bytes": st.st_size, "mtime_ns": st.st_mtime_ns}
    return files
