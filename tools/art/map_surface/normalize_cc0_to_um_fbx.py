"""Normalize the Starter CC0 Pool (35 3D models + 20 2K PBR texture sets) to UM_FBX_v1 + DirectX PBR.

Reads:
  docs/art-pipeline/map-kits/starter-cc0-manifest.json  (schema unmatched.map-kit.starter-cc0/1)
  blender/_tools/presets/UM_FBX_v1.json                 (verified repo FBX contract)

Produces:
  art/mapkit-library/starter-cc0/models/<slug>/SM_MK_<PascalSlug>.fbx
  art/mapkit-library/starter-cc0/models/<slug>/T_MK_<PascalSlug>[_<Slot>]_{BC,N,ORM}.png
  art/mapkit-library/starter-cc0/textures/<id>/T_MK_<id>_{BC,N,ORM}.png
  art/mapkit-library/starter-cc0/previews/sheet_models_polyhaven.png
  art/mapkit-library/starter-cc0/previews/sheet_models_innerscene.png
  art/mapkit-library/starter-cc0/previews/sheet_textures_pbr.png
  docs/art-pipeline/map-kits/starter-cc0-build-report.json  (unmatched.map-kit.starter-cc0-build/1)

Contract (verified against tools/art/env_kit/, tools/tripo-pipeline/blender/static_prop_candidate.py,
tools/art/map_surface/build_mapkit_library.py, and unreal/Unmatched/Config/ArtBoards/EnvLayouts/soho.layout.json):
  - Shared MapKitLibrary FBXs export at 1.0x real-world meters (1 m = 100 uu via UM_FBX_v1:
    temporary_data_scale=100.0, export_space_rotation_z_degrees=90.0, UnitScaleFactor patched to 1.0,
    mesh_smooth_type='FACE', apply_scale_options='FBX_SCALE_UNITS', use_triangles=True, no camera/lamp/armature).
    Board layouts apply tabletop scale (0.3x props, 0.2x trees, 0.07-0.15x multi-storey architecture).
  - Pivot strictly at base center (X=mid, Y=mid, minZ=0.0). Front is -Y in Blender -> +X in FBX/UE, Up is +Z.
  - Textures normalized to 2048x2048 PNG:
      _BC.png   sRGB (RGBA when opacity/alpha mask exists)
      _N.png    Linear DirectX tangent-space normal (G flipped strictly from OpenGL nor_gl; nor_dx stays unflipped;
                PNG sRGB/gAMA/cHRM/iCCP chunks stripped)
      _ORM.png  Linear packed R=AO (default 255), G=Roughness, B=Metallic (default 0); color chunks stripped.

Usage (system Python, launches headless Blender 5.x workers with no console windows):
  python tools/art/map_surface/normalize_cc0_to_um_fbx.py
  python tools/art/map_surface/normalize_cc0_to_um_fbx.py --only textures
  python tools/art/map_surface/normalize_cc0_to_um_fbx.py --only models --workers 3
  python tools/art/map_surface/normalize_cc0_to_um_fbx.py --slug wooden_crate_02,Lantern_01
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile
import time
import zipfile
from typing import Any

import numpy as np

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:  # Headless Blender --factory-startup does not need PIL (uses bpy.data.images + numpy)
    Image = None  # type: ignore
    ImageDraw = None  # type: ignore
    ImageFont = None  # type: ignore

HERE = Path(__file__).resolve()
REPO = HERE.parents[3]
DEFAULT_MANIFEST = REPO / "docs/art-pipeline/map-kits/starter-cc0-manifest.json"
DEFAULT_REPORT = REPO / "docs/art-pipeline/map-kits/starter-cc0-build-report.json"
DEFAULT_OUT_ROOT = REPO / "art/mapkit-library/starter-cc0"
PRESET_PATH = REPO / "blender/_tools/presets/UM_FBX_v1.json"
SPC_PATH = REPO / "tools/tripo-pipeline/blender/static_prop_candidate.py"

SCHEMA_VERSION = "unmatched.map-kit.starter-cc0-build/1"
TARGET_TEX_SIZE = 2048
THUMB_SIZE = 512
PNG_COLOR_CHUNKS = (b"sRGB", b"gAMA", b"cHRM", b"iCCP")
FBX_BINARY_MAGIC = b"Kaydara FBX Binary  \x00"

# Category triangle caps matching UM_FBX_v1 diorama budgets (props <= 12k, large arch/trees <= 45k-80k).
LARGE_ARCH_OR_TREE_CAPS: dict[str, int] = {
    # Large Poly Haven trees / dense foliage / rock-cliff formations / piers
    "island_tree_01": 60000,
    "pine_tree_01": 60000,
    "tree_small_02": 45000,
    "fern_02": 25000,
    "shrub_01": 30000,
    "shrub_02": 30000,
    "moss_01": 25000,
    "rock_moss_set_01": 35000,
    "rock_face_01": 35000,
    "rock_face_02": 35000,
    "dead_tree_trunk": 25000,
    "dead_tree_trunk_02": 25000,
    "modular_wooden_pier": 35000,
    # Large Innerscene architecture / wire fence
    "heritage-brick-factory-block-with-chimney-bc93e137": 45000,
    "detailed-facade-building-classic-brick-6-storeys-83165656": 45000,
    "row-of-three-townhouses-c954dc27": 45000,
    "water-tower-f497060c": 45000,
    "3d-v-mesh-fence-panel-2500-x-2030-with-posts-5831d227": 45000,
}
DEFAULT_PROP_TRI_CAP = 12000

TREE_SLUGS = {"island_tree_01", "pine_tree_01", "tree_small_02"}
MULTI_STOREY_SLUGS = {
    "heritage-brick-factory-block-with-chimney-bc93e137",
    "detailed-facade-building-classic-brick-6-storeys-83165656",
    "row-of-three-townhouses-c954dc27",
    "water-tower-f497060c",
}
# CAD STEP -> GLB exports keep Z-up axes; glTF import rotates +90X, laying them sideways/downward.
# Undoing with -90X restores upright orientation (4m post upright along +Z; bulkhead light facing -Y/+X front).
PRE_ROTATE_X_DEG: dict[str, float] = {
    "4-m-post-top-area-light-1657b1f7": -90.0,
    "250-mm-guarded-bulkhead-light-7581d647": -90.0,
}


# --------------------------------------------------------------------------- shared helpers
def rel_posix(path: Path) -> str:
    try:
        return path.resolve().relative_to(REPO.resolve()).as_posix()
    except ValueError:
        return path.resolve().as_posix()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def to_pascal_slug(slug: str) -> str:
    parts = [p for p in re.split(r"[^A-Za-z0-9]+", slug) if p]
    out = []
    for p in parts:
        # Preserve interior camelCase if already mixed (e.g. ArmChair), capitalize first char
        if any(c.islower() for c in p) and any(c.isupper() for c in p):
            out.append(p[0].upper() + p[1:])
        else:
            out.append(p[0].upper() + p[1:].lower() if len(p) > 1 else p.upper())
    return "".join(out) or "Asset"


def clean_tag(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9]+", "_", name).strip("_")
    return cleaned[:32] or "Mat"


def budget_cap_for(slug: str) -> int:
    return LARGE_ARCH_OR_TREE_CAPS.get(slug, DEFAULT_PROP_TRI_CAP)


def recommended_tabletop_scale(slug: str, dims_m: list[float] | None) -> float:
    if slug in MULTI_STOREY_SLUGS:
        return 0.08
    if slug in TREE_SLUGS:
        return 0.20
    if dims_m and max(dims_m) >= 8.0:
        return 0.12
    return 0.30


def find_blender(explicit: str | None = None) -> Path:
    candidates: list[Path] = []
    if explicit:
        candidates.append(Path(explicit))
    env_b = os.environ.get("BLENDER")
    if env_b:
        candidates.append(Path(env_b))
    bf_root = Path(r"C:\Program Files\Blender Foundation")
    if bf_root.is_dir():
        for d in sorted(bf_root.glob("Blender 5.*"), reverse=True):
            candidates.append(d / "blender.exe")
        for d in sorted(bf_root.glob("Blender *"), reverse=True):
            candidates.append(d / "blender.exe")
    for c in candidates:
        if c.is_file():
            return c.resolve()
    raise FileNotFoundError("Could not locate Blender 5.x executable. Pass --blender or set BLENDER env var.")


def load_manifest(manifest_path: Path) -> list[dict[str, Any]]:
    doc = json.loads(manifest_path.read_text(encoding="utf-8"))
    if isinstance(doc, list):
        return doc
    for key in ("assets", "items", "entries"):
        if isinstance(doc.get(key), list):
            return doc[key]
    combined: list[dict[str, Any]] = []
    for key in ("models", "textures"):
        if isinstance(doc.get(key), list):
            combined.extend(doc[key])
    if combined:
        return combined
    raise ValueError(f"Unsupported manifest structure in {manifest_path}: keys={list(doc.keys())}")


def resolve_repo_path(raw: str | None) -> Path | None:
    if not raw:
        return None
    p = Path(raw)
    if p.is_absolute():
        return p
    return (REPO / p).resolve()


# --------------------------------------------------------------------------- PNG & PBR math (PIL + NumPy)
def strip_png_color_chunks(path: Path) -> list[str]:
    data = path.read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise RuntimeError(f"Not a valid PNG: {path}")
    pos = 8
    kept: list[bytes] = []
    removed: list[str] = []
    while pos < len(data):
        length = struct.unpack(">I", data[pos:pos + 4])[0]
        ctype = data[pos + 4:pos + 8]
        end = pos + 12 + length
        if ctype in PNG_COLOR_CHUNKS:
            removed.append(ctype.decode("ascii", errors="replace"))
        else:
            kept.append(data[pos:end])
        pos = end
    if removed:
        path.write_bytes(data[:8] + b"".join(kept))
    return sorted(set(removed))


def srgb_to_linear(x: np.ndarray) -> np.ndarray:
    x = np.clip(x, 0.0, 1.0)
    return np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)


def linear_to_srgb(x: np.ndarray) -> np.ndarray:
    x = np.clip(x, 0.0, 1.0)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * (x ** (1.0 / 2.4)) - 0.055)


def resize_float_array(arr: np.ndarray, size: int, is_normal: bool = False, is_srgb: bool = False) -> np.ndarray:
    """Resize HxW or HxWxC float32 array in [0, 1] (or [-1, 1] if is_normal) to size x size."""
    h, w = arr.shape[:2]
    if h == size and w == size:
        out = arr.astype(np.float32, copy=True)
    elif h == w and h > size and h % size == 0:
        # Exact box downsample preserves seamless wrap borders
        f = h // size
        if is_srgb:
            lin = srgb_to_linear(arr[..., :3])
            lin_ds = lin.reshape(size, f, size, f, 3).mean(axis=(1, 3))
            out_rgb = linear_to_srgb(lin_ds)
            if arr.ndim == 3 and arr.shape[2] == 4:
                a_ds = arr[..., 3].reshape(size, f, size, f).mean(axis=(1, 3))
                out = np.concatenate([out_rgb, a_ds[..., None]], axis=-1).astype(np.float32)
            else:
                out = out_rgb.astype(np.float32)
        elif arr.ndim == 2:
            out = arr.reshape(size, f, size, f).mean(axis=(1, 3)).astype(np.float32)
        else:
            out = arr.reshape(size, f, size, f, arr.shape[2]).mean(axis=(1, 3)).astype(np.float32)
    else:
        if is_normal:
            # Convert [-1, 1] -> [0, 255] uint8 per channel via PIL Lanczos, then re-decode & renormalize
            u8 = np.clip(np.round((arr * 0.5 + 0.5) * 255.0), 0, 255).astype(np.uint8)
            pil = Image.fromarray(u8, mode="RGB").resize((size, size), Image.Resampling.LANCZOS)
            out = (np.asarray(pil, dtype=np.float32) / 255.0) * 2.0 - 1.0
        elif arr.ndim == 2:
            u8 = np.clip(np.round(arr * 255.0), 0, 255).astype(np.uint8)
            pil = Image.fromarray(u8, mode="L").resize((size, size), Image.Resampling.LANCZOS)
            out = np.asarray(pil, dtype=np.float32) / 255.0
        else:
            ch = arr.shape[2]
            if is_srgb:
                # Resize in linear light for accurate albedo energy
                lin = srgb_to_linear(arr[..., :3])
                res_ch = []
                for c in range(3):
                    pil_f = Image.fromarray(lin[..., c].astype(np.float32), mode="F").resize(
                        (size, size), Image.Resampling.LANCZOS
                    )
                    res_ch.append(np.asarray(pil_f, dtype=np.float32))
                rgb = linear_to_srgb(np.stack(res_ch, axis=-1))
                if ch == 4:
                    pil_a = Image.fromarray(arr[..., 3].astype(np.float32), mode="F").resize(
                        (size, size), Image.Resampling.LANCZOS
                    )
                    a = np.clip(np.asarray(pil_a, dtype=np.float32), 0.0, 1.0)
                    out = np.concatenate([rgb, a[..., None]], axis=-1).astype(np.float32)
                else:
                    out = rgb.astype(np.float32)
            else:
                mode = "RGBA" if ch == 4 else "RGB"
                u8 = np.clip(np.round(arr * 255.0), 0, 255).astype(np.uint8)
                pil = Image.fromarray(u8, mode=mode).resize((size, size), Image.Resampling.LANCZOS)
                out = np.asarray(pil, dtype=np.float32) / 255.0

    if is_normal:
        out[..., 2] = np.maximum(out[..., 2], 1e-4)
        norm = np.linalg.norm(out, axis=-1, keepdims=True)
        out = out / np.maximum(norm, 1e-6)
    return out


def save_rgb_png(arr01: np.ndarray, out_path: Path, linear: bool) -> dict[str, Any]:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if arr01.ndim == 2:
        arr01 = np.repeat(arr01[..., None], 3, axis=-1)
    ch = arr01.shape[2]
    mode = "RGBA" if ch == 4 else "RGB"
    u8 = np.clip(np.round(arr01 * 255.0), 0, 255).astype(np.uint8)
    img = Image.fromarray(u8, mode=mode)
    img.save(out_path, format="PNG", compress_level=6)
    if linear:
        strip_png_color_chunks(out_path)
    return {
        "path": rel_posix(out_path),
        "width": int(u8.shape[1]),
        "height": int(u8.shape[0]),
        "channels": int(ch),
        "colorspace": "Linear" if linear else "sRGB",
        "sha256": sha256_file(out_path),
        "bytes": out_path.stat().st_size,
    }


def load_pil_image(source: Path | bytes) -> Image.Image:
    if isinstance(source, bytes):
        img = Image.open(io.BytesIO(source))
    else:
        img = Image.open(source)
    img.load()
    return img


def pil_to_rgb01(img: Image.Image) -> np.ndarray:
    return np.asarray(img.convert("RGB"), dtype=np.float32) / 255.0


def pil_to_rgba01(img: Image.Image) -> np.ndarray:
    return np.asarray(img.convert("RGBA"), dtype=np.float32) / 255.0


def pil_to_gray01(img: Image.Image) -> np.ndarray:
    if img.mode in ("I;16", "I", "F"):
        arr = np.asarray(img, dtype=np.float32)
        if arr.max() > 255.0:
            arr = arr / 65535.0
        elif arr.max() > 1.0:
            arr = arr / 255.0
        return np.clip(arr, 0.0, 1.0)
    return np.asarray(img.convert("L"), dtype=np.float32) / 255.0


def process_normal_to_dx(
    n_rgb01: np.ndarray,
    flip_green: bool,
    size: int = TARGET_TEX_SIZE,
) -> tuple[np.ndarray, float]:
    """Convert [0,1] normal map to size x size DirectX normal [0,1] and return (arr01, blue_mean_255)."""
    n_vec = n_rgb01[..., :3].astype(np.float32) * 2.0 - 1.0
    if flip_green:
        n_vec[..., 1] = -n_vec[..., 1]
    n_vec = resize_float_array(n_vec, size=size, is_normal=True)
    out01 = np.clip(n_vec * 0.5 + 0.5, 0.0, 1.0)
    blue_mean = float(out01[..., 2].mean() * 255.0)
    return out01, round(blue_mean, 2)


def normal_dx_height_correlation(n_dx01: np.ndarray, disp01: np.ndarray) -> float | None:
    """Verify DirectX convention: N.y should positively correlate with -d(height)/drow."""
    try:
        h = resize_float_array(disp01, size=256)
        n = resize_float_array(n_dx01 * 2.0 - 1.0, size=256, is_normal=True)
        dh_drow = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * 0.5
        a = n[..., 1].ravel()
        b = (-dh_drow).ravel()
        a = a - a.mean()
        b = b - b.mean()
        denom = float(np.sqrt((a * a).sum() * (b * b).sum()))
        if denom < 1e-8:
            return None
        return round(float((a * b).sum() / denom), 4)
    except Exception:
        return None


# --------------------------------------------------------------------------- 20 PBR texture sets
def collect_texture_files(raw_path: Path, item: dict[str, Any]) -> dict[str, Path | bytes]:
    """Return mapping filename_lower -> Path or raw bytes from a directory, zip, or manifest file list."""
    found: dict[str, Path | bytes] = {}
    img_exts = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".webp", ".bmp"}

    if raw_path.is_dir():
        zips = sorted(raw_path.glob("*.zip"))
        for f in sorted(raw_path.rglob("*")):
            if f.is_file() and f.suffix.lower() in img_exts:
                found[f.name] = f
        if not found and zips:
            with zipfile.ZipFile(zips[0], "r") as zf:
                for info in zf.infolist():
                    if not info.is_dir() and Path(info.filename).suffix.lower() in img_exts:
                        found[Path(info.filename).name] = zf.read(info.filename)
    elif raw_path.is_file() and raw_path.suffix.lower() == ".zip":
        with zipfile.ZipFile(raw_path, "r") as zf:
            for info in zf.infolist():
                if not info.is_dir() and Path(info.filename).suffix.lower() in img_exts:
                    found[Path(info.filename).name] = zf.read(info.filename)
    elif raw_path.is_file() and raw_path.suffix.lower() in img_exts:
        for f in sorted(raw_path.parent.glob("*")):
            if f.is_file() and f.suffix.lower() in img_exts:
                found[f.name] = f

    # Also inspect explicit file list in manifest if present
    for key in ("files", "rawFiles", "localFiles"):
        flist = item.get(key)
        if isinstance(flist, list):
            for entry in flist:
                p_str = entry if isinstance(entry, str) else (entry.get("localPath") or entry.get("path"))
                p = resolve_repo_path(p_str)
                if p and p.is_file() and p.suffix.lower() in img_exts:
                    found[p.name] = p
        elif isinstance(flist, dict):
            for entry in flist.values():
                p_str = entry if isinstance(entry, str) else (entry.get("localPath") or entry.get("path"))
                p = resolve_repo_path(p_str)
                if p and p.is_file() and p.suffix.lower() in img_exts:
                    found[p.name] = p

    return found


def pick_map(files: dict[str, Path | bytes], patterns: list[str], exclude: list[str] | None = None) -> tuple[str | None, Path | bytes | None]:
    exclude_re = [re.compile(e, re.IGNORECASE) for e in (exclude or [])]
    # Prefer PNG over JPG if both match the same pattern
    names = sorted(files.keys(), key=lambda n: (0 if Path(n).suffix.lower() == ".png" else 1, len(n), n.lower()))
    for pat in patterns:
        rx = re.compile(pat, re.IGNORECASE)
        for name in names:
            if any(ex.search(name) for ex in exclude_re):
                continue
            if rx.search(name):
                return name, files[name]
    return None, None


def normalize_pbr_texture_set(item: dict[str, Any], out_root: Path) -> dict[str, Any]:
    slug = str(item["slug"])
    category = str(item.get("category", "texture_pbr"))
    manifest_maps = item.get("maps") if isinstance(item.get("maps"), dict) else {}

    def map_from_manifest(*keys: str) -> tuple[str | None, Path | None]:
        for k in keys:
            v = manifest_maps.get(k)
            if isinstance(v, str) and v:
                p = resolve_repo_path(v)
                if p and p.is_file():
                    return p.name, p
        return None, None

    raw_path = resolve_repo_path(
        item.get("extractedDir") or item.get("rawDir") or item.get("rawLocalPath") or item.get("alreadyInRepoPath")
    )
    files: dict[str, Path | bytes] = {}
    if raw_path and raw_path.exists():
        files = collect_texture_files(raw_path, item)

    # Filter out AmbientCG preview thumbnails like "<id>.png" or "*_PREVIEW*"
    map_files = {
        k: v for k, v in files.items()
        if not re.fullmatch(rf"{re.escape(slug)}\.(png|jpg|jpeg)", k, re.IGNORECASE)
        and "preview" not in k.lower()
        and "sphere" not in k.lower()
    }
    if not map_files:
        map_files = files

    bc_name, bc_src = map_from_manifest("color", "diffuse", "albedo", "basecolor")
    if bc_src is None:
        bc_name, bc_src = pick_map(
            map_files,
            [r"(_color|color\.)", r"_diff_", r"_albedo", r"_basecolor", r"_bc\."],
            exclude=[r"normal", r"nor_", r"rough", r"metal", r"disp", r"height", r"ao", r"arm", r"opacity", r"alpha", r"mask"],
        )
    opacity_name, opacity_src = map_from_manifest("opacity", "alpha", "mask")
    if opacity_src is None:
        opacity_name, opacity_src = pick_map(map_files, [r"_opacity", r"_alpha", r"_mask_", r"opacity\.", r"alpha\."])

    ndx_name, ndx_src = map_from_manifest("normal_dx")
    if ndx_src is None:
        ndx_name, ndx_src = pick_map(map_files, [r"normaldx", r"nor_dx"])
    ngl_name, ngl_src = map_from_manifest("normal_gl")
    if ngl_src is None:
        ngl_name, ngl_src = pick_map(map_files, [r"normalgl", r"nor_gl"])
    ngen_name, ngen_src = map_from_manifest("normal")
    if ngen_src is None:
        ngen_name, ngen_src = pick_map(map_files, [r"_normal", r"_nor_"], exclude=[r"normaldx", r"nor_dx", r"normalgl", r"nor_gl"])
    arm_name, arm_src = map_from_manifest("arm", "orm")
    if arm_src is None:
        arm_name, arm_src = pick_map(map_files, [r"_arm_", r"_orm_", r"_arm\.", r"_orm\."])
    ao_name, ao_src = map_from_manifest("ao", "ambient_occlusion", "ambientOcclusion")
    if ao_src is None:
        ao_name, ao_src = pick_map(map_files, [r"ambientocclusion", r"_ao_", r"_ao\.", r"occlusion"])
    rough_name, rough_src = map_from_manifest("roughness")
    if rough_src is None:
        rough_name, rough_src = pick_map(map_files, [r"roughness", r"_rough_", r"_rough\."])
    metal_name, metal_src = map_from_manifest("metalness", "metallic")
    if metal_src is None:
        metal_name, metal_src = pick_map(map_files, [r"metalness", r"metallic", r"_metal_", r"_metal\."])
    disp_name, disp_src = map_from_manifest("displacement", "height")
    if disp_src is None:
        disp_name, disp_src = pick_map(map_files, [r"displacement", r"_disp_", r"_height"])

    if bc_src is None:
        raise RuntimeError(f"{slug}: could not locate base color map in {sorted(map_files.keys())}")

    # --- Base Color (2048x2048 sRGB; RGBA if opacity present)
    bc_pil = load_pil_image(bc_src)
    if opacity_src is not None:
        bc_rgb = pil_to_rgb01(bc_pil)
        op_g = pil_to_gray01(load_pil_image(opacity_src))
        bc_rgb = resize_float_array(bc_rgb, TARGET_TEX_SIZE, is_srgb=True)
        op_g = resize_float_array(op_g, TARGET_TEX_SIZE)
        bc_arr = np.concatenate([bc_rgb, op_g[..., None]], axis=-1)
    elif bc_pil.mode in ("RGBA", "LA"):
        bc_rgba = pil_to_rgba01(bc_pil)
        if float(bc_rgba[..., 3].min()) < 0.995:
            bc_arr = resize_float_array(bc_rgba, TARGET_TEX_SIZE, is_srgb=True)
        else:
            bc_arr = resize_float_array(bc_rgba[..., :3], TARGET_TEX_SIZE, is_srgb=True)
    else:
        bc_arr = resize_float_array(pil_to_rgb01(bc_pil), TARGET_TEX_SIZE, is_srgb=True)

    # --- Normal (2048x2048 Linear DirectX — NEVER flip nor_dx; ALWAYS flip nor_gl!)
    manifest_conv = str(item.get("normalConvention", "")).lower()
    if ndx_src is not None:
        n_src_name, n_src_data = ndx_name, ndx_src
        normal_flipped = False
        normal_source_kind = "dx_native"
    elif ngl_src is not None:
        n_src_name, n_src_data = ngl_name, ngl_src
        normal_flipped = True
        normal_source_kind = "gl_flipped_to_dx"
    elif ngen_src is not None:
        n_src_name, n_src_data = ngen_name, ngen_src
        normal_flipped = manifest_conv != "dx"
        normal_source_kind = "gl_flipped_to_dx" if normal_flipped else "dx_native"
    else:
        n_src_name, n_src_data = None, None
        normal_flipped = False
        normal_source_kind = "flat_default"

    if n_src_data is not None:
        n_raw = pil_to_rgb01(load_pil_image(n_src_data))
        n_arr, blue_mean = process_normal_to_dx(n_raw, flip_green=normal_flipped, size=TARGET_TEX_SIZE)
    else:
        n_arr = np.zeros((TARGET_TEX_SIZE, TARGET_TEX_SIZE, 3), dtype=np.float32)
        n_arr[..., 0] = 0.5
        n_arr[..., 1] = 0.5
        n_arr[..., 2] = 1.0
        blue_mean = 255.0

    dx_corr = None
    if disp_src is not None and n_src_data is not None:
        dx_corr = normal_dx_height_correlation(n_arr, pil_to_gray01(load_pil_image(disp_src)))

    # --- ORM (2048x2048 Linear: R=AO [default 255], G=Roughness, B=Metallic [default 0])
    arm_rgb = resize_float_array(pil_to_rgb01(load_pil_image(arm_src)), TARGET_TEX_SIZE) if arm_src is not None else None
    orm_sources: dict[str, str] = {}

    if ao_src is not None:
        ao_ch = resize_float_array(pil_to_gray01(load_pil_image(ao_src)), TARGET_TEX_SIZE)
        orm_sources["R"] = str(ao_name)
    elif arm_rgb is not None:
        ao_ch = arm_rgb[..., 0]
        orm_sources["R"] = f"{arm_name}:R"
    else:
        ao_ch = np.ones((TARGET_TEX_SIZE, TARGET_TEX_SIZE), dtype=np.float32)
        orm_sources["R"] = "default_255"

    if rough_src is not None:
        rough_ch = resize_float_array(pil_to_gray01(load_pil_image(rough_src)), TARGET_TEX_SIZE)
        orm_sources["G"] = str(rough_name)
    elif arm_rgb is not None:
        rough_ch = arm_rgb[..., 1]
        orm_sources["G"] = f"{arm_name}:G"
    else:
        rough_ch = np.full((TARGET_TEX_SIZE, TARGET_TEX_SIZE), 0.75, dtype=np.float32)
        orm_sources["G"] = "default_0.75"

    if metal_src is not None:
        metal_ch = resize_float_array(pil_to_gray01(load_pil_image(metal_src)), TARGET_TEX_SIZE)
        orm_sources["B"] = str(metal_name)
    elif arm_rgb is not None:
        metal_ch = arm_rgb[..., 2]
        orm_sources["B"] = f"{arm_name}:B"
    else:
        metal_ch = np.zeros((TARGET_TEX_SIZE, TARGET_TEX_SIZE), dtype=np.float32)
        orm_sources["B"] = "default_0"

    orm_arr = np.stack([ao_ch, rough_ch, metal_ch], axis=-1)

    tex_dir = out_root / "textures" / slug
    tex_dir.mkdir(parents=True, exist_ok=True)
    prefix = f"T_MK_{slug}"
    bc_info = save_rgb_png(bc_arr, tex_dir / f"{prefix}_BC.png", linear=False)
    n_info = save_rgb_png(n_arr, tex_dir / f"{prefix}_N.png", linear=True)
    n_info["normalBlueMean"] = blue_mean
    n_info["normalSource"] = n_src_name or "flat_default"
    n_info["normalSourceKind"] = normal_source_kind
    n_info["normalFlipped"] = normal_flipped
    orm_info = save_rgb_png(orm_arr, tex_dir / f"{prefix}_ORM.png", linear=True)
    orm_info["channels"] = orm_sources

    textures_normalized = [
        {"slot": "surface", "kind": "BC", **bc_info},
        {"slot": "surface", "kind": "N", **n_info},
        {"slot": "surface", "kind": "ORM", **orm_info},
    ]

    return {
        "key": item.get("key", slug),
        "slug": slug,
        "category": category,
        "title": item.get("title", slug),
        "license": item.get("license", "CC0-1.0"),
        "fbxPath": None,
        "fbxSha256": None,
        "trisBefore": None,
        "trisAfter": None,
        "boundsM": None,
        "pivotMinZ": None,
        "uvChannels": [],
        "materialSlots": 0,
        "texturesNormalized": textures_normalized,
        "normalFlipped": normal_flipped,
        "normalSourceKind": normal_source_kind,
        "normalBlueMean": blue_mean,
        "normalDxHeightCorr": dx_corr,
        "ormSources": orm_sources,
        "hasOpacity": opacity_src is not None or bc_arr.shape[2] == 4,
        "status": "ok",
        "notes": [],
    }


# --------------------------------------------------------------------------- Contact sheets (PIL)
def load_font(size: int) -> ImageFont.ImageFont | ImageFont.FreeTypeFont:
    for candidate in (
        r"C:\Windows\Fonts\consolab.ttf",
        r"C:\Windows\Fonts\consola.ttf",
        r"C:\Windows\Fonts\segoeui.ttf",
        r"C:\Windows\Fonts\arial.ttf",
    ):
        if Path(candidate).is_file():
            try:
                return ImageFont.truetype(candidate, size=size)
            except Exception:
                pass
    return ImageFont.load_default()


def compose_model_contact_sheet(
    title: str,
    records: list[dict[str, Any]],
    out_path: Path,
    cols: int = 5,
    tile_w: int = 440,
    tile_h: int = 440,
) -> dict[str, Any]:
    if not records:
        raise ValueError(f"No model records for contact sheet {out_path}")
    rows = math.ceil(len(records) / cols)
    pad = 16
    header_h = 64
    footer_h = 62
    cell_w = tile_w
    cell_h = tile_h + footer_h
    sheet_w = pad + cols * (cell_w + pad)
    sheet_h = header_h + pad + rows * (cell_h + pad)

    canvas = Image.new("RGB", (sheet_w, sheet_h), (18, 21, 27))
    draw = ImageDraw.Draw(canvas)
    f_header = load_font(26)
    f_title = load_font(16)
    f_meta = load_font(14)

    draw.rectangle((0, 0, sheet_w, header_h), fill=(26, 31, 40))
    draw.text((pad, 18), f"{title}  ({len(records)} assets | UM_FBX_v1 1.0x real-world m | DirectX PBR)", fill=(236, 240, 246), font=f_header)

    for idx, rec in enumerate(records):
        r_idx = idx // cols
        c_idx = idx % cols
        x0 = pad + c_idx * (cell_w + pad)
        y0 = header_h + pad + r_idx * (cell_h + pad)

        # Card background & border
        border_col = (72, 178, 120) if rec.get("status") == "ok" else (220, 72, 72)
        draw.rectangle((x0 - 2, y0 - 2, x0 + cell_w + 1, y0 + cell_h + 1), fill=border_col)
        draw.rectangle((x0, y0, x0 + cell_w - 1, y0 + cell_h - 1), fill=(28, 32, 40))

        thumb_rel = rec.get("thumbnailPath")
        thumb_path = resolve_repo_path(thumb_rel) if thumb_rel else None
        if thumb_path and thumb_path.is_file():
            im = Image.open(thumb_path).convert("RGB").resize((tile_w, tile_h), Image.Resampling.LANCZOS)
            canvas.paste(im, (x0, y0))
        else:
            draw.rectangle((x0, y0, x0 + tile_w, y0 + tile_h), fill=(90, 24, 48))
            draw.text((x0 + 20, y0 + tile_h // 2), "NO RENDER", fill=(255, 220, 220), font=f_header)

        # Footer text
        fy = y0 + tile_h + 6
        slug = str(rec["slug"])
        label_slug = slug if len(slug) <= 38 else slug[:35] + "..."
        draw.text((x0 + 8, fy), f"#{idx + 1:02d} {label_slug}", fill=(242, 245, 250), font=f_title)

        tris_b = rec.get("trisBefore")
        tris_a = rec.get("trisAfter")
        tris_txt = f"{tris_a:,} tris" if tris_a is not None else "n/a"
        if rec.get("decimated") and tris_b is not None:
            tris_txt = f"{tris_b:,}->{tris_a:,}t"
        dims = rec.get("boundsM")
        dims_txt = f"{dims[0]:.2f}x{dims[1]:.2f}x{dims[2]:.2f}m" if dims else "n/a"
        mats_n = rec.get("materialSlots", 0)
        line2 = f"{tris_txt} | {dims_txt} | M:{mats_n}"
        draw.text((x0 + 8, fy + 26), line2, fill=(166, 184, 206), font=f_meta)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path, format="PNG", compress_level=6)
    return {
        "path": rel_posix(out_path),
        "width": sheet_w,
        "height": sheet_h,
        "count": len(records),
        "sha256": sha256_file(out_path),
        "bytes": out_path.stat().st_size,
    }


def checkerboard_bg(w: int, h: int, cell: int = 16) -> Image.Image:
    yy, xx = np.mgrid[0:h, 0:w]
    pat = (((xx // cell) + (yy // cell)) % 2).astype(np.uint8)
    arr = np.where(pat[..., None] == 0, 62, 108).astype(np.uint8)
    return Image.fromarray(np.repeat(arr, 3, axis=-1), mode="RGB")


def compose_texture_contact_sheet(
    records: list[dict[str, Any]],
    out_path: Path,
    cols: int = 5,
    tile_w: int = 440,
    tile_h: int = 330,
) -> dict[str, Any]:
    if not records:
        raise ValueError(f"No texture records for contact sheet {out_path}")
    rows = math.ceil(len(records) / cols)
    pad = 16
    header_h = 64
    footer_h = 62
    cell_w = tile_w
    cell_h = tile_h + footer_h
    sheet_w = pad + cols * (cell_w + pad)
    sheet_h = header_h + pad + rows * (cell_h + pad)

    canvas = Image.new("RGB", (sheet_w, sheet_h), (18, 21, 27))
    draw = ImageDraw.Draw(canvas)
    f_header = load_font(26)
    f_title = load_font(16)
    f_meta = load_font(14)
    f_badge = load_font(12)

    draw.rectangle((0, 0, sheet_w, header_h), fill=(26, 31, 40))
    draw.text(
        (pad, 18),
        f"Starter CC0 PBR Textures ({len(records)} sets | 2048x2048 | Left: BC, Top-Right: N DirectX, Bot-Right: ORM)",
        fill=(236, 240, 246),
        font=f_header,
    )

    bc_w = int(tile_w * 0.64)
    side_w = tile_w - bc_w
    side_h = tile_h // 2

    for idx, rec in enumerate(records):
        r_idx = idx // cols
        c_idx = idx % cols
        x0 = pad + c_idx * (cell_w + pad)
        y0 = header_h + pad + r_idx * (cell_h + pad)

        border_col = (72, 178, 120) if rec.get("status") == "ok" else (220, 72, 72)
        draw.rectangle((x0 - 2, y0 - 2, x0 + cell_w + 1, y0 + cell_h + 1), fill=border_col)
        draw.rectangle((x0, y0, x0 + cell_w - 1, y0 + cell_h - 1), fill=(28, 32, 40))

        by_kind = {t["kind"]: resolve_repo_path(t["path"]) for t in rec.get("texturesNormalized", [])}

        # Left large BC swatch (composite over checkerboard if RGBA)
        bc_p = by_kind.get("BC")
        if bc_p and bc_p.is_file():
            bc_im = Image.open(bc_p)
            if bc_im.mode == "RGBA":
                bg = checkerboard_bg(bc_w, tile_h)
                fg = bc_im.resize((bc_w, tile_h), Image.Resampling.LANCZOS)
                bg.paste(fg, (0, 0), fg)
                canvas.paste(bg, (x0, y0))
            else:
                canvas.paste(bc_im.convert("RGB").resize((bc_w, tile_h), Image.Resampling.LANCZOS), (x0, y0))

        # Top-right Normal (DirectX) swatch
        n_p = by_kind.get("N")
        if n_p and n_p.is_file():
            n_im = Image.open(n_p).convert("RGB").resize((side_w, side_h), Image.Resampling.LANCZOS)
            canvas.paste(n_im, (x0 + bc_w, y0))
            draw.rectangle((x0 + bc_w + 4, y0 + 4, x0 + bc_w + 54, y0 + 20), fill=(16, 20, 28))
            draw.text((x0 + bc_w + 8, y0 + 5), "N(DX)", fill=(160, 195, 255), font=f_badge)

        # Bottom-right ORM swatch
        orm_p = by_kind.get("ORM")
        if orm_p and orm_p.is_file():
            orm_im = Image.open(orm_p).convert("RGB").resize((side_w, tile_h - side_h), Image.Resampling.LANCZOS)
            canvas.paste(orm_im, (x0 + bc_w, y0 + side_h))
            draw.rectangle((x0 + bc_w + 4, y0 + side_h + 4, x0 + bc_w + 44, y0 + side_h + 20), fill=(16, 20, 28))
            draw.text((x0 + bc_w + 8, y0 + side_h + 5), "ORM", fill=(210, 240, 170), font=f_badge)

        # Crisp divider lines
        draw.line((x0 + bc_w, y0, x0 + bc_w, y0 + tile_h), fill=(18, 21, 27), width=2)
        draw.line((x0 + bc_w, y0 + side_h, x0 + tile_w, y0 + side_h), fill=(18, 21, 27), width=2)

        # Footer
        fy = y0 + tile_h + 6
        src_tag = "ACG" if "ambientcg" in str(rec.get("category", "")).lower() else "PH"
        draw.text((x0 + 8, fy), f"#{idx + 1:02d} {rec['slug']}  [{src_tag}]", fill=(242, 245, 250), font=f_title)
        n_tag = "N:GL->DX" if rec.get("normalFlipped") else "N:DX"
        b_mean = rec.get("normalBlueMean", 0.0)
        orm_src = rec.get("ormSources") or {}
        ao_tag = "AO" if orm_src.get("R") != "default_255" else "AO=1"
        m_tag = "M" if orm_src.get("B") != "default_0" else "M=0"
        op_tag = " +A" if rec.get("hasOpacity") else ""
        draw.text(
            (x0 + 8, fy + 26),
            f"2048px | {n_tag} (B={b_mean:.0f}) | {ao_tag} R {m_tag}{op_tag}",
            fill=(166, 184, 206),
            font=f_meta,
        )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path, format="PNG", compress_level=6)
    return {
        "path": rel_posix(out_path),
        "width": sheet_w,
        "height": sheet_h,
        "count": len(records),
        "sha256": sha256_file(out_path),
        "bytes": out_path.stat().st_size,
    }


# --------------------------------------------------------------------------- Blender worker (3D models)
def run_blender_worker_main(argv: list[str]) -> int:
    """Runs inside headless Blender 5.x (`blender -b --factory-startup --python ... -- --blender-worker <job.json>`)."""
    import bmesh  # type: ignore
    import bpy  # type: ignore
    from mathutils import Matrix, Vector  # type: ignore

    parser = argparse.ArgumentParser()
    parser.add_argument("--blender-worker", required=True, type=Path)
    args = parser.parse_args(argv)
    job = json.loads(args.blender_worker.read_text(encoding="utf-8"))
    item = job["item"]
    out_root = Path(job["out_root"])
    result_path = Path(job["result_path"])
    skip_render = bool(job.get("skip_render", False))

    # Reuse exact verified UM_FBX_v1 export helpers from static_prop_candidate.py
    def load_spc() -> dict[str, Any]:
        body = SPC_PATH.read_text(encoding="utf-8").rstrip()
        if not body.endswith("main()"):
            raise RuntimeError(f"Unexpected ending in {SPC_PATH}")
        ns: dict[str, Any] = {"__file__": str(SPC_PATH), "__name__": "static_prop_candidate_um"}
        exec(compile(body[: body.rfind("main()")], str(SPC_PATH), "exec"), ns)
        return ns

    SPC = load_spc()
    preset = json.loads(PRESET_PATH.read_text(encoding="utf-8"))

    slug = str(item["slug"])
    pascal = to_pascal_slug(slug)
    sm_name = f"SM_MK_{pascal}"
    tex_prefix = f"T_MK_{pascal}"
    model_dir = out_root / "models" / slug
    thumb_dir = out_root / "previews" / "thumbs"
    model_dir.mkdir(parents=True, exist_ok=True)
    thumb_dir.mkdir(parents=True, exist_ok=True)

    raw_path = resolve_repo_path(item.get("rawLocalPath") or item.get("alreadyInRepoPath"))
    if not raw_path or not raw_path.exists():
        raise FileNotFoundError(f"Raw model path missing for {slug}: {raw_path}")

    # Locate the actual .gltf or .glb file if rawLocalPath is a directory
    if raw_path.is_dir():
        gltfs = sorted(list(raw_path.glob("*.glb")) + list(raw_path.glob("*.gltf")))
        if not gltfs:
            gltfs = sorted(list(raw_path.rglob("*.glb")) + list(raw_path.rglob("*.gltf")))
        if not gltfs:
            raise FileNotFoundError(f"No .gltf/.glb inside {raw_path} for {slug}")
        # Prefer 2k gltf over 1k/4k if multiple exist
        gltfs.sort(key=lambda p: (0 if "2k" in p.name.lower() else 1, 0 if p.suffix.lower() == ".glb" else 1, p.name))
        gltf_path = gltfs[0]
    else:
        gltf_path = raw_path

    # --- Parse glTF/GLB JSON + optional binary chunk for exact material/texture metadata
    # Uses pure bpy.data.images + numpy (zero PIL dependency inside --factory-startup Blender!)
    tmp_img_dir = Path(job["tmp_img_dir"])
    tmp_img_dir.mkdir(parents=True, exist_ok=True)

    def parse_gltf_doc(path: Path) -> tuple[dict[str, Any], bytes | None]:
        raw = path.read_bytes()
        if path.suffix.lower() == ".glb":
            magic, _ver, total = struct.unpack_from("<4sII", raw, 0)
            if magic != b"glTF":
                raise RuntimeError(f"Invalid GLB magic in {path}")
            jlen, jtype = struct.unpack_from("<II", raw, 12)
            if jtype != 0x4E4F534A:
                raise RuntimeError(f"Invalid GLB JSON chunk in {path}")
            doc = json.loads(raw[20:20 + jlen].decode("utf-8"))
            bin_off = 20 + jlen
            bin_bytes = None
            if bin_off + 8 <= len(raw):
                blen, btype = struct.unpack_from("<II", raw, bin_off)
                if btype == 0x004E4942:
                    bin_bytes = raw[bin_off + 8:bin_off + 8 + blen]
            return doc, bin_bytes
        return json.loads(raw.decode("utf-8")), None

    gltf_doc, glb_bin = parse_gltf_doc(gltf_path)

    # Pre-extract embedded GLB images to temp files BEFORE read_factory_settings()
    extracted_img_files: dict[int, tuple[Path, str]] = {}
    for img_idx, im_def in enumerate(gltf_doc.get("images") or []):
        label = im_def.get("name") or im_def.get("uri") or f"embedded_{img_idx:02d}"
        if "uri" in im_def:
            uri = im_def["uri"]
            if uri.startswith("data:"):
                import base64
                header, b64 = uri.split(",", 1)
                ext = ".png" if "png" in header.lower() else (".webp" if "webp" in header.lower() else ".jpg")
                out_f = tmp_img_dir / f"img_{img_idx:03d}{ext}"
                out_f.write_bytes(base64.b64decode(b64))
                extracted_img_files[img_idx] = (out_f, label)
            else:
                img_p = (gltf_path.parent / uri).resolve()
                if img_p.is_file():
                    extracted_img_files[img_idx] = (img_p, uri)
        elif "bufferView" in im_def and glb_bin is not None:
            bv = gltf_doc["bufferViews"][im_def["bufferView"]]
            start = bv.get("byteOffset", 0)
            end = start + bv["byteLength"]
            mime = str(im_def.get("mimeType", "image/png")).lower()
            ext = ".png" if "png" in mime else (".webp" if "webp" in mime else ".jpg")
            out_f = tmp_img_dir / f"img_{img_idx:03d}{ext}"
            out_f.write_bytes(glb_bin[start:end])
            extracted_img_files[img_idx] = (out_f, label)

    def load_bpy_image_rgba01(img_path: Path, target_size: int, is_srgb: bool) -> np.ndarray | None:
        """Load image via Blender's native imbuf, resize cleanly to target_size x target_size, return HxWx4 float32 (row 0=bottom)."""
        if not img_path.is_file():
            return None
        bimg = bpy.data.images.load(str(img_path), check_existing=False)
        bimg.colorspace_settings.name = "sRGB" if is_srgb else "Non-Color"
        w, h = bimg.size[0], bimg.size[1]
        if w <= 0 or h <= 0:
            bpy.data.images.remove(bimg)
            return None
        if w == h and w > target_size and w % target_size == 0:
            # Exact box downsample in numpy (preserves seamlessness & linear energy)
            arr = SPC["image_array"](bimg)
            f = w // target_size
            if is_srgb:
                lin = srgb_to_linear(arr[..., :3])
                rgb = linear_to_srgb(lin.reshape(target_size, f, target_size, f, 3).mean(axis=(1, 3)))
                alp = arr[..., 3].reshape(target_size, f, target_size, f).mean(axis=(1, 3))
                out = np.concatenate([rgb, alp[..., None]], axis=-1).astype(np.float32)
            else:
                out = arr.reshape(target_size, f, target_size, f, 4).mean(axis=(1, 3)).astype(np.float32)
        else:
            if w != target_size or h != target_size:
                bimg.scale(target_size, target_size)
            out = SPC["image_array"](bimg).astype(np.float32, copy=True)
        bpy.data.images.remove(bimg)
        return out

    def save_bpy_png(arr01: np.ndarray, out_path: Path, linear: bool, has_alpha: bool = False) -> dict[str, Any]:
        """Save HxWxC float32 array (row 0 = bottom, Blender convention) to 8-bit PNG via bpy.data.images."""
        out_path.parent.mkdir(parents=True, exist_ok=True)
        h, w = arr01.shape[0], arr01.shape[1]
        bimg = bpy.data.images.new(out_path.stem + "__save", w, h, alpha=has_alpha, float_buffer=False)
        bimg.colorspace_settings.name = "Non-Color" if linear else "sRGB"
        rgba = np.ones((h, w, 4), dtype=np.float32)
        c = arr01.shape[2] if arr01.ndim == 3 else 1
        if arr01.ndim == 2:
            rgba[..., 0] = rgba[..., 1] = rgba[..., 2] = arr01
        else:
            rgba[..., :min(c, 4)] = arr01[..., :min(c, 4)]
        if not has_alpha:
            rgba[..., 3] = 1.0
        bimg.pixels.foreach_set(np.clip(rgba, 0.0, 1.0).ravel())
        bimg.filepath_raw = str(out_path)
        bimg.file_format = "PNG"
        bimg.save()
        bpy.data.images.remove(bimg)
        if linear:
            strip_png_color_chunks(out_path)
        return {
            "path": rel_posix(out_path),
            "width": int(w),
            "height": int(h),
            "channels": 4 if has_alpha else 3,
            "colorspace": "Linear" if linear else "sRGB",
            "sha256": sha256_file(out_path),
            "bytes": out_path.stat().st_size,
        }

    def get_tex_slot(slot_dict: dict[str, Any] | None) -> dict[str, Any] | None:
        if not slot_dict:
            return None
        tex_idx = slot_dict.get("index")
        if tex_idx is None:
            return None
        textures = gltf_doc.get("textures") or []
        if tex_idx >= len(textures):
            return None
        tex_def = textures[tex_idx]
        src_idx = tex_def.get("source")
        if src_idx is None:
            src_idx = (tex_def.get("extensions") or {}).get("KHR_texture_basisu", {}).get("source")
        if src_idx is None:
            return None
        tr = (slot_dict.get("extensions") or {}).get("KHR_texture_transform") or {}
        return {
            "source_index": src_idx,
            "uv": int(tr.get("texCoord", slot_dict.get("texCoord", 0))),
            "scale": [float(v) for v in tr.get("scale", [1.0, 1.0])],
            "offset": [float(v) for v in tr.get("offset", [0.0, 0.0])],
            "rotation": float(tr.get("rotation", 0.0)),
        }

    # Collect companion alpha/opacity textures from manifest + textures/ folder
    sidecar_alphas: list[Path] = []
    for p_str in item.get("companionAlphaMaps") or []:
        p = resolve_repo_path(p_str)
        if p and p.is_file() and p not in sidecar_alphas:
            sidecar_alphas.append(p)
    if (gltf_path.parent / "textures").is_dir():
        for p in sorted(
            list((gltf_path.parent / "textures").glob("*alpha*"))
            + list((gltf_path.parent / "textures").glob("*opacity*"))
        ):
            if p.is_file() and p not in sidecar_alphas:
                sidecar_alphas.append(p)

    # Build lookup of glTF material definitions by material name + index
    gltf_mats = gltf_doc.get("materials") or []
    gltf_mat_by_name: dict[str, tuple[int, dict[str, Any]]] = {}
    for mi, mdef in enumerate(gltf_mats):
        mname = mdef.get("name") or f"Material_{mi}"
        gltf_mat_by_name[mname] = (mi, mdef)

    # --- Fresh Blender scene & glTF import
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0

    bpy.ops.import_scene.gltf(filepath=str(gltf_path))

    # Remove cameras, lights, armatures, empties (preserving world transforms on meshes first!)
    all_meshes = [o for o in scene.objects if o.type == "MESH" and len(o.data.polygons) > 0]
    if not all_meshes:
        raise RuntimeError(f"{slug}: glTF import yielded 0 non-empty mesh objects ({gltf_path})")

    notes: list[str] = []

    # Detect and drop stacked LOD duplicates (keep best LOD per base mesh group)
    lod_re = re.compile(r"^(.*?)_LOD(\d+)$", re.IGNORECASE)
    lod_groups: dict[str, list[tuple[int, Any]]] = {}
    non_lod: list[Any] = []
    for o in all_meshes:
        m = lod_re.match(o.name)
        if m:
            lod_groups.setdefault(m.group(1), []).append((int(m.group(2)), o))
        else:
            non_lod.append(o)

    kept_meshes = list(non_lod)
    budget_cap = budget_cap_for(slug)
    for base_name, entries in sorted(lod_groups.items()):
        entries.sort(key=lambda pair: pair[0])
        if len(entries) == 1:
            kept_meshes.append(entries[0][1])
            continue
        # If LOD0 is vastly over budget (>2x) and a clean LOD1 exists within/near budget, choose LOD1 to preserve leaf cards
        chosen = entries[0][1]
        lod0_tris = SPC["triangles"](entries[0][1])
        if lod0_tris > budget_cap * 2:
            for lod_idx, cand in entries[1:]:
                cand_tris = SPC["triangles"](cand)
                if cand_tris >= 500 and cand_tris <= budget_cap:
                    chosen = cand
                    notes.append(f"Selected {cand.name} ({cand_tris} tris) over {entries[0][1].name} ({lod0_tris} tris)")
                    break
        kept_meshes.append(chosen)
        dropped = [e[1].name for e in entries if e[1] is not chosen]
        if dropped:
            notes.append(f"Dropped duplicate LOD siblings for {base_name}: {dropped}")

    # Bake world transforms, ensure UVMap exists before join, flip winding on mirrored transforms
    def ensure_uvmap(me) -> None:
        if len(me.uv_layers) == 0:
            uv_layer = me.uv_layers.new(name="UVMap")
            # Box-project UVs cleanly in bmesh (works 100% headless with no UI context)
            bm = bmesh.new()
            bm.from_mesh(me)
            uv_lay = bm.loops.layers.uv.verify()
            for f in bm.faces:
                n = f.normal
                ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
                for loop in f.loops:
                    co = loop.vert.co
                    if az >= ax and az >= ay:
                        loop[uv_lay].uv = (co.x, co.y)
                    elif ax >= ay:
                        loop[uv_lay].uv = (co.y, co.z)
                    else:
                        loop[uv_lay].uv = (co.x, co.z)
            bm.to_mesh(me)
            bm.free()
            me.update()
            notes.append(f"Generated box-projected UVMap for untextured submesh {me.name}")
        else:
            me.uv_layers[0].name = "UVMap"
            me.uv_layers.active_index = 0

    kept_set = set(kept_meshes)
    baked_transforms = {o: o.matrix_world.copy() for o in kept_meshes}

    for o in list(scene.objects):
        if o not in kept_set:
            bpy.data.objects.remove(o, do_unlink=True)

    for o in kept_meshes:
        tf = baked_transforms[o]
        o.parent = None
        o.data = o.data.copy()
        ensure_uvmap(o.data)
        o.data.transform(tf)
        o.matrix_world = Matrix.Identity(4)
        if tf.determinant() < 0.0:
            bm = bmesh.new()
            bm.from_mesh(o.data)
            bmesh.ops.reverse_faces(bm, faces=bm.faces)
            bm.to_mesh(o.data)
            bm.free()
            o.data.update()
            notes.append(f"Fixed mirrored winding on negative-scale node {o.name}")

    # Helper: dilate valid normals 12px around alpha foreground and neutralize far alpha==0 pixels to (128,128,255)
    def pad_and_neutralize_alpha_normal(n_vec: np.ndarray, alpha01: np.ndarray, pad_px: int = 12) -> np.ndarray:
        fg = alpha01 > 0.02
        if not fg.any() or float((~fg).mean()) <= 0.05:
            return n_vec
        out = n_vec.copy()
        valid = fg.copy()
        h, w = valid.shape
        for _ in range(pad_px):
            acc = np.zeros_like(out)
            cnt = np.zeros((h, w), dtype=np.float32)
            for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)):
                sy0, sy1 = max(0, -dy), h - max(0, dy)
                sx0, sx1 = max(0, -dx), w - max(0, dx)
                ty0, ty1 = max(0, dy), h - max(0, -dy)
                tx0, tx1 = max(0, dx), w - max(0, -dx)
                v_slice = valid[sy0:sy1, sx0:sx1]
                acc[ty0:ty1, tx0:tx1] += out[sy0:sy1, sx0:sx1] * v_slice[..., None]
                cnt[ty0:ty1, tx0:tx1] += v_slice
            grow = (~valid) & (cnt > 0)
            if not grow.any():
                break
            out[grow] = acc[grow] / cnt[grow][..., None]
            valid |= grow
        out[~valid] = (0.0, 0.0, 1.0)
        out[..., 2] = np.maximum(out[..., 2], 1e-4)
        out /= np.maximum(np.linalg.norm(out, axis=-1, keepdims=True), 1e-6)
        return out

    # Helper: foliage-preserving LOD builder for ultra-dense needle-cloud conifers (pine_tree_01: 17.2M tris).
    # Separates wood slots (clean collapse to ~18k tris) from the 16.9M-tri micro-needle cloud, then builds
    # ~9,200 crossed green pine-bough cards (~36.8k tris) at exact raw canopy positions mapped to the
    # zero-bleed green pine sprig built into pine_tree_01_twig_diff_2k/alpha_2k.
    def rebuild_dense_conifer_canopy(meshes_list: list[Any], cap: int) -> bool:
        total_raw = sum(SPC["triangles"](o) for o in meshes_list)
        if slug != "pine_tree_01" or total_raw < 1_000_000:
            return False

        rng = np.random.default_rng(42)
        twig_slot_name = "pine_tree_01_twig"
        # Verified zero-bleed UV rect on pine_tree_01_twig_alpha_2k.png (corners=[0,0,0,0], T/L/R edges=0)
        u0, u1 = 0.0269, 0.2222
        v0, v1 = 0.6777, 0.9634

        canopy_anchors: list[tuple[np.ndarray, np.ndarray, float]] = []
        wood_budget = min(18000, int(cap * 0.30))
        foliage_budget = max(12000, cap - wood_budget - 2000)

        # Capture the shared pine_tree_01_twig material BEFORE edit-mode deletion / separate(MATERIAL) drops unused slots!
        twig_mat = None
        for o in meshes_list:
            for m in o.data.materials:
                if m and twig_slot_name in m.name:
                    twig_mat = m
                    break
            if twig_mat is not None:
                break

        twig_counts = []
        wood_counts = []
        for o in meshes_list:
            twig_idx = next((i for i, m in enumerate(o.data.materials) if m and twig_slot_name in m.name), None)
            if twig_idx is None:
                twig_counts.append((None, 0))
                wood_counts.append(SPC["triangles"](o))
                continue
            mat_arr = np.empty(len(o.data.polygons), dtype=np.int32)
            o.data.polygons.foreach_get("material_index", mat_arr)
            t_twig = int((mat_arr == twig_idx).sum())
            twig_counts.append((twig_idx, t_twig))
            wood_counts.append(max(1, len(o.data.polygons) - t_twig))

        total_wood = max(1, sum(wood_counts))

        for o, (twig_idx, t_twig), w_tris in zip(meshes_list, twig_counts, wood_counts):
            if twig_idx is None or t_twig == 0:
                continue

            me = o.data
            n_verts = len(me.vertices)
            v_co = np.empty(n_verts * 3, dtype=np.float32)
            me.vertices.foreach_get("co", v_co)
            v_co = v_co.reshape(-1, 3)

            z_lo, z_hi = float(v_co[:, 2].min()), float(v_co[:, 2].max())
            z_span = max(z_hi - z_lo, 1.0)
            trunk_mask = v_co[:, 2] < (z_lo + z_span * 0.25)
            trunk_xy = v_co[trunk_mask, :2].mean(axis=0) if trunk_mask.any() else v_co[:, :2].mean(axis=0)

            n_polys = len(me.polygons)
            p_mat = np.empty(n_polys, dtype=np.int32)
            me.polygons.foreach_get("material_index", p_mat)
            twig_poly_ids = np.flatnonzero(p_mat == twig_idx)
            step = max(1, len(twig_poly_ids) // 120000)
            cand_polys = twig_poly_ids[::step]
            p_loop_start = np.empty(n_polys, dtype=np.int32)
            me.polygons.foreach_get("loop_start", p_loop_start)
            l_vert = np.empty(len(me.loops), dtype=np.int32)
            me.loops.foreach_get("vertex_index", l_vert)
            pts = v_co[l_vert[p_loop_start[cand_polys]]]

            pts = pts[pts[:, 2] > (z_lo + z_span * 0.14)]
            voxel_size = 0.36
            vox = np.floor(pts / voxel_size).astype(np.int32)
            _, uniq_idx = np.unique(vox, axis=0, return_index=True)
            anchors = pts[uniq_idx]
            for pt in anchors:
                rad = np.array([pt[0] - trunk_xy[0], pt[1] - trunk_xy[1], 0.0], dtype=np.float32)
                rlen = float(np.linalg.norm(rad))
                if rlen > 1e-3:
                    out_dir = rad / rlen
                else:
                    ang = float(rng.uniform(0.0, 2.0 * math.pi))
                    out_dir = np.array([math.cos(ang), math.sin(ang), 0.0], dtype=np.float32)
                h_frac = float((pt[2] - z_lo) / z_span)
                canopy_anchors.append((pt.copy(), out_dir, h_frac))

            bpy.ops.object.select_all(action="DESELECT")
            o.select_set(True)
            bpy.context.view_layer.objects.active = o
            bpy.ops.object.mode_set(mode="EDIT")
            bpy.ops.mesh.select_all(action="DESELECT")
            o.active_material_index = twig_idx
            bpy.ops.object.material_slot_select()
            bpy.ops.mesh.delete(type="FACE")
            bpy.ops.mesh.select_all(action="SELECT")
            bpy.ops.mesh.delete_loose(use_verts=True, use_edges=True, use_faces=False)
            bpy.ops.object.mode_set(mode="OBJECT")

            # Separate remaining wood by material so smooth trunks (trunk_a/b/c) are decimated independently
            # from gnarled branch bark (prevents global QEM decimation from crushing smooth trunk cylinders).
            bpy.ops.object.select_all(action="DESELECT")
            o.select_set(True)
            bpy.context.view_layer.objects.active = o
            bpy.ops.object.mode_set(mode="EDIT")
            bpy.ops.mesh.select_all(action="SELECT")
            bpy.ops.mesh.separate(type="MATERIAL")
            bpy.ops.object.mode_set(mode="OBJECT")
            parts = [p for p in bpy.context.selected_objects if p.type == "MESH"]
            tree_wood_share = max(3500, int(wood_budget * (w_tris / float(total_wood))))
            for part in parts:
                if len(part.data.polygons) == 0:
                    continue
                p_mat_idx = part.data.polygons[0].material_index
                p_mat_name = (part.data.materials[p_mat_idx].name if p_mat_idx < len(part.data.materials) and part.data.materials[p_mat_idx] else "").lower()
                cur_p = SPC["triangles"](part)
                if "trunk" in p_mat_name:
                    tgt_p = max(2400, int(tree_wood_share * 0.45))
                elif "dead" in p_mat_name:
                    tgt_p = max(500, int(tree_wood_share * 0.12))
                else:
                    tgt_p = max(1800, int(tree_wood_share * 0.43))
                if cur_p > tgt_p:
                    bpy.ops.object.select_all(action="DESELECT")
                    part.select_set(True)
                    bpy.context.view_layer.objects.active = part
                    mod = part.modifiers.new("UM_WoodPartDecimate", "DECIMATE")
                    mod.decimate_type = "COLLAPSE"
                    mod.ratio = max(0.02, min(0.98, tgt_p / float(cur_p)))
                    mod.use_collapse_triangulate = True
                    bpy.ops.object.modifier_apply(modifier=mod.name)
            # Rejoin separated wood parts back into `o`
            bpy.ops.object.select_all(action="DESELECT")
            for part in parts:
                part.select_set(True)
            bpy.context.view_layer.objects.active = o
            if len(parts) > 1:
                bpy.ops.object.join()

        max_clusters = max(1000, foliage_budget // 4)
        if len(canopy_anchors) > max_clusters:
            pick = rng.choice(len(canopy_anchors), size=max_clusters, replace=False)
            canopy_anchors = [canopy_anchors[int(i)] for i in sorted(pick)]

        if twig_mat is None:
            twig_mat = bpy.data.materials.get(twig_slot_name)

        verts_f: list[tuple[float, float, float]] = []
        faces_f: list[tuple[int, int, int, int]] = []
        uvs_f: list[float] = []

        for pt, out_dir, h_frac in canopy_anchors:
            length = float(rng.uniform(0.75, 1.18) * (1.12 - 0.38 * h_frac))
            width = length * 0.72
            yaw_j = float(rng.uniform(-0.45, 0.45))
            cy, sy = math.cos(yaw_j), math.sin(yaw_j)
            fwd = np.array([
                out_dir[0] * cy - out_dir[1] * sy,
                out_dir[0] * sy + out_dir[1] * cy,
                float(rng.uniform(-0.28, 0.22) + (0.28 if h_frac > 0.85 else 0.0)),
            ], dtype=np.float32)
            fwd /= max(float(np.linalg.norm(fwd)), 1e-6)
            up_ref = np.array([0.0, 0.0, 1.0], dtype=np.float32)
            side = np.cross(fwd, up_ref)
            slen = float(np.linalg.norm(side))
            if slen < 1e-4:
                side = np.array([1.0, 0.0, 0.0], dtype=np.float32)
            else:
                side /= slen
            ortho_up = np.cross(side, fwd)

            base_pt = pt - fwd * (length * 0.25)
            tip_pt = base_pt + fwd * length
            for roll_deg in (-38.0, 38.0):
                rr = math.radians(roll_deg + float(rng.uniform(-10.0, 10.0)))
                axis_w = side * math.cos(rr) + ortho_up * math.sin(rr)
                hw = axis_w * (width * 0.5)
                bi = len(verts_f)
                v_bl = base_pt - hw
                v_br = base_pt + hw
                v_tr = tip_pt + hw
                v_tl = tip_pt - hw
                verts_f.extend([
                    (float(v_bl[0]), float(v_bl[1]), float(v_bl[2])),
                    (float(v_br[0]), float(v_br[1]), float(v_br[2])),
                    (float(v_tr[0]), float(v_tr[1]), float(v_tr[2])),
                    (float(v_tl[0]), float(v_tl[1]), float(v_tl[2])),
                ])
                faces_f.append((bi, bi + 1, bi + 2, bi + 3))
                uvs_f.extend([u0, v0, u1, v0, u1, v1, u0, v1])

        fol_me = bpy.data.meshes.new("PineCanopyCards")
        fol_me.from_pydata(verts_f, [], faces_f)
        fol_me.update()
        uvl = fol_me.uv_layers.new(name="UVMap")
        uvl.data.foreach_set("uv", uvs_f)
        fol_me.uv_layers.active_index = 0
        if twig_mat is not None:
            fol_me.materials.append(twig_mat)
        fol_obj = bpy.data.objects.new("PineCanopyCards", fol_me)
        scene.collection.objects.link(fol_obj)
        meshes_list.append(fol_obj)
        notes.append(
            f"Conifer foliage-preserving LOD: wood decimated to {sum(SPC['triangles'](o) for o in meshes_list[:-1])} tris + "
            f"{len(canopy_anchors)} crossed green pine bough clusters ({len(faces_f) * 2} tris) from pine_tree_01_twig sprig atlas"
        )
        return True

    # Pre-decimate ultra-dense meshes (>200k tris, e.g. pine_tree_01 17M / island_tree_01 1.6M) per-object in C++
    # BEFORE joining and bmesh cleanup so peak RAM and runtime stay fast and clean.
    tris_before = sum(SPC["triangles"](o) for o in kept_meshes)
    decimated = False
    if tris_before > 200000 and tris_before > budget_cap:
        decimated = True
        if not rebuild_dense_conifer_canopy(kept_meshes, budget_cap):
            scale_ratio = (budget_cap * 0.94) / float(tris_before)
            for o in kept_meshes:
                ot = SPC["triangles"](o)
                if ot <= 2000:
                    continue
                target_o = max(500, int(ot * scale_ratio))
                for attempt in range(2):
                    cur_o = SPC["triangles"](o)
                    if cur_o <= target_o * 1.05:
                        break
                    r_mod = max(0.002, min(0.98, target_o / float(cur_o)))
                    mod = o.modifiers.new(f"UM_PreDecimate_{attempt}", "DECIMATE")
                    mod.decimate_type = "COLLAPSE"
                    mod.ratio = r_mod
                    mod.use_collapse_triangulate = True
                    bpy.context.view_layer.objects.active = o
                    bpy.ops.object.modifier_apply(modifier=mod.name)
                    if SPC["triangles"](o) >= cur_o:
                        break
            notes.append(f"Pre-decimated dense source per-mesh: {tris_before} -> {sum(SPC['triangles'](o) for o in kept_meshes)} tris")

    # Join all kept mesh objects into one StaticMesh
    bpy.ops.object.select_all(action="DESELECT")
    for o in kept_meshes:
        o.select_set(True)
    obj = kept_meshes[0]
    bpy.context.view_layer.objects.active = obj
    if len(kept_meshes) > 1:
        bpy.ops.object.join()

    # Apply CAD Z-up orientation fix when needed (STEP->GLB conversions)
    if slug in PRE_ROTATE_X_DEG:
        deg = PRE_ROTATE_X_DEG[slug]
        obj.data.transform(Matrix.Rotation(math.radians(deg), 4, "X"))
        obj.data.update()
        notes.append(f"Applied CAD Z-up orientation fix: rotate {deg:+.1f} deg X")

    obj.name = sm_name
    obj.data.name = sm_name
    obj.data.uv_layers[0].name = "UVMap"
    obj.data.uv_layers.active_index = 0

    # Clean loose verts / wire edges / degenerate faces + fix strictly inside-out closed shells
    def clean_and_fix_closed_shells(mesh_obj) -> dict[str, int]:
        bm = bmesh.new()
        bm.from_mesh(mesh_obj.data)
        loose = [v for v in bm.verts if not v.link_faces]
        if loose:
            bmesh.ops.delete(bm, geom=loose, context="VERTS")
        wire = [e for e in bm.edges if not e.link_faces]
        if wire:
            bmesh.ops.delete(bm, geom=wire, context="EDGES")
        degen = [f for f in bm.faces if f.calc_area() < 1e-12]
        if degen:
            bmesh.ops.delete(bm, geom=degen, context="FACES_ONLY")

        # Identify connected shells; reverse ONLY closed shells with negative signed volume
        bm.faces.ensure_lookup_table()
        bm.faces.index_update()
        visited = set()
        reversed_faces: list[Any] = []
        for f in bm.faces:
            if f.index in visited:
                continue
            shell = []
            stack = [f]
            visited.add(f.index)
            has_open = False
            while stack:
                cur = stack.pop()
                shell.append(cur)
                for e in cur.edges:
                    if e.is_boundary or not e.is_manifold:
                        has_open = True
                    for nf in e.link_faces:
                        if nf.index not in visited:
                            visited.add(nf.index)
                            stack.append(nf)
            if not has_open and len(shell) >= 4:
                vol = 0.0
                for sf in shell:
                    vs = [v.co for v in sf.verts]
                    for i in range(1, len(vs) - 1):
                        vol += vs[0].dot(vs[i].cross(vs[i + 1])) / 6.0
                if vol < -1e-9:
                    reversed_faces.extend(shell)
        if reversed_faces:
            bmesh.ops.reverse_faces(bm, faces=reversed_faces)
            notes.append(f"Flipped {len(reversed_faces)} faces on inverted closed shell(s)")

        bm.to_mesh(mesh_obj.data)
        bm.free()
        mesh_obj.data.update()
        return {
            "looseVertsRemoved": len(loose),
            "wireEdgesRemoved": len(wire),
            "degenerateFacesRemoved": len(degen),
            "invertedClosedShellFacesFixed": len(reversed_faces),
        }

    cleanup_stats = clean_and_fix_closed_shells(obj)

    # Triangle budget check & UV-preserving decimation ONLY when over category cap
    if SPC["triangles"](obj) > budget_cap:
        decimated = True
        # Weld coincident seam vertices (1e-4 m) BEFORE decimation so split-vertex glTF scans
        # (like boulder_01) collapse smoothly while preserving per-loop UV seams cleanly.
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        v_before = len(bm.verts)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
        bm.to_mesh(obj.data)
        bm.free()
        obj.data.update()
        if len(obj.data.vertices) < v_before:
            notes.append(f"Welded coincident vertices ({v_before} -> {len(obj.data.vertices)}) before decimation")

        for attempt in range(3):
            cur_tris = SPC["triangles"](obj)
            if cur_tris <= budget_cap:
                break
            ratio = max(0.005, min(0.98, (budget_cap * 0.96) / float(cur_tris)))
            mod = obj.modifiers.new(f"UM_BudgetDecimate_{attempt}", "DECIMATE")
            mod.decimate_type = "COLLAPSE"
            mod.ratio = ratio
            mod.use_collapse_triangulate = True
            bpy.context.view_layer.objects.active = obj
            bpy.ops.object.modifier_apply(modifier=mod.name)
            if SPC["triangles"](obj) >= cur_tris:
                break
        notes.append(f"Decimated {tris_before} -> {SPC['triangles'](obj)} tris (cap {budget_cap})")

    tris_after = SPC["triangles"](obj)

    # Ensure at least one material slot exists
    if len(obj.data.materials) == 0:
        fallback_mat = bpy.data.materials.new(f"M_MK_{pascal}")
        fallback_mat.use_nodes = True
        obj.data.materials.append(fallback_mat)

    # Remove unused material slots while STRICTLY preserving per-polygon material_index
    # (Blender's mesh.materials.clear() zeroes all polygon material_index values if not saved & restored!)
    used_indices = sorted({p.material_index for p in obj.data.polygons})
    if len(used_indices) < len(obj.data.materials):
        old_poly_mats = [p.material_index for p in obj.data.polygons]
        old_mats = list(obj.data.materials)
        remap = {old_i: new_i for new_i, old_i in enumerate(used_indices)}
        new_mats = [old_mats[i] for i in used_indices]
        obj.data.materials.clear()
        for m in new_mats:
            obj.data.materials.append(m)
        obj.data.polygons.foreach_set("material_index", [remap[i] for i in old_poly_mats])
        obj.data.update()

    # --- Place pivot strictly at base center (X=mid, Y=mid, minZ=0.0) in meters
    # Note: glTF +Y up / +Z front imports to Blender +Z up / -Y front.
    # UM_FBX_v1 rotates +90Z on export -> +X front / +Z up in FBX/UE!
    lo, hi = SPC["world_bounds"]([obj])
    pivot = Vector(((lo.x + hi.x) * 0.5, (lo.y + hi.y) * 0.5, lo.z))
    obj.data.transform(Matrix.Translation(-pivot))
    obj.data.update()
    lo, hi = SPC["world_bounds"]([obj])
    dims = hi - lo
    bounds_m = [round(float(dims.x), 4), round(float(dims.y), 4), round(float(dims.z), 4)]
    bounds_min_m = [round(float(lo.x), 6), round(float(lo.y), 6), round(float(lo.z), 6)]
    bounds_max_m = [round(float(hi.x), 6), round(float(hi.y), 6), round(float(hi.z), 6)]
    pivot_min_z = round(float(lo.z), 6)

    # --- Extract & normalize PBR textures per material slot + rebind clean Blender materials
    textures_normalized: list[dict[str, Any]] = []
    any_normal_flipped = False
    new_materials: list[Any] = []
    material_names: list[str] = []
    n_slots = len(obj.data.materials)
    emitted_any_texture_set = False

    def find_gltf_mat_def(mat_obj, slot_idx: int) -> dict[str, Any]:
        if mat_obj is None:
            return gltf_mats[slot_idx] if slot_idx < len(gltf_mats) else {}
        if mat_obj.name in gltf_mat_by_name:
            return gltf_mat_by_name[mat_obj.name][1]
        base = re.sub(r"\.\d{3}$", "", mat_obj.name)
        if base in gltf_mat_by_name:
            return gltf_mat_by_name[base][1]
        if slot_idx < len(gltf_mats):
            return gltf_mats[slot_idx]
        return {}

    def blender_image_fallback_rgba01(mat_obj, input_name: str, target_size: int) -> np.ndarray | None:
        if mat_obj is None or not mat_obj.use_nodes:
            return None
        nt = mat_obj.node_tree
        bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if bsdf is None or input_name not in bsdf.inputs:
            return None
        visited_nodes = set()
        stack = [link.from_node for link in bsdf.inputs[input_name].links]
        while stack:
            node = stack.pop()
            if node in visited_nodes:
                continue
            visited_nodes.add(node)
            if node.type == "TEX_IMAGE" and node.image is not None and node.image.size[0] > 0:
                bimg = node.image.copy()
                if bimg.size[0] != target_size or bimg.size[1] != target_size:
                    bimg.scale(target_size, target_size)
                arr = SPC["image_array"](bimg).astype(np.float32, copy=True)
                bpy.data.images.remove(bimg)
                return arr
            for inp in node.inputs:
                for lk in inp.links:
                    stack.append(lk.from_node)
        return None

    for slot_idx, orig_mat in enumerate(list(obj.data.materials)):
        mdef = find_gltf_mat_def(orig_mat, slot_idx)
        pbr = mdef.get("pbrMetallicRoughness") or {}
        orig_name = (orig_mat.name if orig_mat else None) or mdef.get("name") or f"Slot{slot_idx}"
        slot_tag = clean_tag(orig_name)
        mat_name = f"M_MK_{pascal}" if n_slots == 1 else f"M_MK_{pascal}_{slot_idx:02d}_{slot_tag}"
        tex_base = tex_prefix if n_slots == 1 else f"{tex_prefix}_{slot_idx:02d}_{slot_tag}"

        bc_slot = get_tex_slot(pbr.get("baseColorTexture"))
        mr_slot = get_tex_slot(pbr.get("metallicRoughnessTexture"))
        n_slot = get_tex_slot(mdef.get("normalTexture"))
        ao_slot = get_tex_slot(mdef.get("occlusionTexture"))
        emissive_slot = get_tex_slot(mdef.get("emissiveTexture"))
        emissive_factor = [float(v) for v in mdef.get("emissiveFactor", [0.0, 0.0, 0.0])]

        bc_factor = [float(v) for v in pbr.get("baseColorFactor", [1.0, 1.0, 1.0, 1.0])]
        # CAD STEP->GLB converters omit both roughnessFactor & metallicFactor on dielectric paint/opal parts;
        # defaulting metallic=0.0, roughness=0.45 prevents unlit pitch-black metallic-1.0 artifacts.
        if (
            "roughnessFactor" not in pbr
            and "metallicFactor" not in pbr
            and mr_slot is None
            and bc_slot is None
        ):
            rough_factor = 0.45
            metal_factor = 0.0
        else:
            rough_factor = float(pbr.get("roughnessFactor", 1.0))
            metal_factor = float(pbr.get("metallicFactor", 1.0))
        alpha_mode = str(mdef.get("alphaMode", "OPAQUE")).upper()
        alpha_cutoff = float(mdef.get("alphaCutoff", 0.5))
        is_emissive_flame = emissive_slot is not None and alpha_mode == "BLEND"

        def load_slot_rgba(slot_info: dict[str, Any] | None, is_srgb: bool) -> np.ndarray | None:
            if not slot_info:
                return None
            rec_img = extracted_img_files.get(slot_info["source_index"])
            if not rec_img:
                return None
            return load_bpy_image_rgba01(rec_img[0], TARGET_TEX_SIZE, is_srgb=is_srgb)

        bc_arr_in = load_slot_rgba(bc_slot, is_srgb=True)
        mr_arr_in = load_slot_rgba(mr_slot, is_srgb=False)
        n_arr_in = load_slot_rgba(n_slot, is_srgb=False)
        ao_arr_in = load_slot_rgba(ao_slot, is_srgb=False)
        if bc_arr_in is None and emissive_slot is not None:
            bc_arr_in = load_slot_rgba(emissive_slot, is_srgb=True)

        # Fallback to Blender-loaded textures (e.g. compressed KTX2/BasisU or packed glTF images)
        if bc_arr_in is None and bc_slot is not None:
            bc_arr_in = blender_image_fallback_rgba01(orig_mat, "Base Color", TARGET_TEX_SIZE)
        if mr_arr_in is None and mr_slot is not None:
            mr_arr_in = blender_image_fallback_rgba01(orig_mat, "Roughness", TARGET_TEX_SIZE)
        if n_arr_in is None and n_slot is not None:
            n_arr_in = blender_image_fallback_rgba01(orig_mat, "Normal", TARGET_TEX_SIZE)

        # Check alpha mask: embedded alpha OR companionAlphaMaps matched by slot/material name
        alpha_ch: np.ndarray | None = None
        if alpha_mode in ("MASK", "BLEND") and bc_arr_in is not None and float(bc_arr_in[..., 3].min()) < 0.99:
            alpha_ch = np.clip(bc_arr_in[..., 3], 0.0, 1.0)
        if alpha_ch is None and sidecar_alphas:
            # Match companion alpha map specifically to this material slot (e.g. leaves, twig, glass)
            slot_low = orig_name.lower()
            slug_low = slug.lower()
            matched_alpha: Path | None = None
            if n_slots == 1:
                matched_alpha = sidecar_alphas[0]
            else:
                # Look for specific sub-part token (e.g. 'twig', 'leaves', 'glass') present in both slot name and filename
                slot_tokens = [t for t in re.split(r"[^a-z0-9]+", slot_low) if t and t not in slug_low.split("_")]
                for cand in sidecar_alphas:
                    cname = cand.stem.lower()
                    if any(tok in cname for tok in slot_tokens if len(tok) >= 3):
                        matched_alpha = cand
                        break
                if matched_alpha is None and alpha_mode in ("MASK", "BLEND"):
                    # Fallback for BLEND/MASK slot (e.g. street_lamp_01_glass + street_lamp_01_opacity_2k.png)
                    matched_alpha = sidecar_alphas[0]
            if matched_alpha is not None:
                # Never apply glass/opacity mask to an explicitly OPAQUE non-foliage brass/metal frame
                is_foliage_alpha = any(k in matched_alpha.stem.lower() for k in ("alpha", "leaf", "leaves", "twig"))
                if is_foliage_alpha or alpha_mode in ("MASK", "BLEND"):
                    a_loaded = load_bpy_image_rgba01(matched_alpha, TARGET_TEX_SIZE, is_srgb=False)
                    if a_loaded is not None:
                        alpha_ch = np.clip(a_loaded[..., 0], 0.0, 1.0)
                        if alpha_mode == "OPAQUE" and is_foliage_alpha:
                            alpha_mode = "MASK"
                            alpha_cutoff = 0.46

        has_any_tex = any(x is not None for x in (bc_arr_in, mr_arr_in, n_arr_in, ao_arr_in, alpha_ch))
        should_emit_pngs = has_any_tex or (slot_idx == 0 and not any(
            get_tex_slot((find_gltf_mat_def(m, i).get("pbrMetallicRoughness") or {}).get("baseColorTexture"))
            or get_tex_slot(find_gltf_mat_def(m, i).get("normalTexture"))
            or get_tex_slot((find_gltf_mat_def(m, i).get("pbrMetallicRoughness") or {}).get("metallicRoughnessTexture"))
            for i, m in enumerate(obj.data.materials)
        ))

        bc_path = n_path = orm_path = None
        if should_emit_pngs:
            emitted_any_texture_set = True
            # --- BC (2048x2048 sRGB)
            if bc_arr_in is not None:
                bc_rgb = bc_arr_in[..., :3].copy()
                if any(abs(c - 1.0) > 1e-4 for c in bc_factor[:3]):
                    bc_lin = srgb_to_linear(bc_rgb) * np.array(bc_factor[:3], dtype=np.float32)
                    bc_rgb = linear_to_srgb(bc_lin)
            else:
                bc_srgb = linear_to_srgb(np.array(bc_factor[:3], dtype=np.float32))
                bc_rgb = np.broadcast_to(bc_srgb, (TARGET_TEX_SIZE, TARGET_TEX_SIZE, 3)).copy()

            if alpha_ch is None and alpha_mode == "BLEND":
                if is_emissive_flame:
                    # Derive smooth flame alpha from emissive RGB brightness so black card borders disappear cleanly
                    max_rgb = bc_rgb.max(axis=-1)
                    alpha_ch = np.clip((max_rgb - 0.02) / 0.45, 0.0, 1.0).astype(np.float32)
                    notes.append(f"Derived emissive BLEND alpha from RGB for {mat_name}")
                elif bc_factor[3] < 0.99:
                    alpha_ch = np.full((TARGET_TEX_SIZE, TARGET_TEX_SIZE), float(np.clip(bc_factor[3], 0.15, 0.98)), dtype=np.float32)
                    notes.append(f"Packed baseColorFactor alpha ({bc_factor[3]:.2f}) into RGBA _BC for {mat_name}")
                elif any(k in orig_name.lower() for k in ("glass", "glazing", "window", "pane", "crystal")):
                    alpha_ch = np.full((TARGET_TEX_SIZE, TARGET_TEX_SIZE), 0.30, dtype=np.float32)
                    notes.append(f"Packed translucent glass alpha (0.30) into RGBA _BC for {mat_name}")

            if alpha_ch is not None:
                bc_out = np.concatenate([bc_rgb, alpha_ch[..., None]], axis=-1)
            else:
                bc_out = bc_rgb

            # --- Normal (2048x2048 Linear DirectX — glTF is ALWAYS OpenGL, so flip green!)
            if n_arr_in is not None:
                n_vec = n_arr_in[..., :3].astype(np.float32) * 2.0 - 1.0
                n_vec[..., 1] = -n_vec[..., 1]  # OpenGL -> DirectX
                n_vec[..., 2] = np.maximum(n_vec[..., 2], 1e-4)
                n_vec /= np.maximum(np.linalg.norm(n_vec, axis=-1, keepdims=True), 1e-6)
                if alpha_ch is not None and alpha_mode in ("MASK", "BLEND") and float((alpha_ch <= 0.02).mean()) > 0.05:
                    # Preserve 12px mipmap padding around foreground leaves & neutralize far alpha==0 pixels to (128,128,255)
                    n_vec = pad_and_neutralize_alpha_normal(n_vec, alpha_ch, pad_px=12)
                n_out = np.clip(n_vec * 0.5 + 0.5, 0.0, 1.0)
                blue_mean = round(float(n_out[..., 2].mean() * 255.0), 2)
                slot_flipped = True
                any_normal_flipped = True
            else:
                n_out = np.zeros((TARGET_TEX_SIZE, TARGET_TEX_SIZE, 3), dtype=np.float32)
                n_out[..., 0] = 0.5
                n_out[..., 1] = 0.5
                n_out[..., 2] = 1.0
                blue_mean = 255.0
                slot_flipped = False

            # --- ORM (2048x2048 Linear: R=AO, G=Roughness * factor, B=Metallic * factor)
            if ao_arr_in is not None:
                ao_ch = np.clip(ao_arr_in[..., 0], 0.0, 1.0)
            else:
                ao_ch = np.ones((TARGET_TEX_SIZE, TARGET_TEX_SIZE), dtype=np.float32)

            if mr_arr_in is not None:
                rough_ch = np.clip(mr_arr_in[..., 1] * rough_factor, 0.0, 1.0)
                metal_ch = np.clip(mr_arr_in[..., 2] * metal_factor, 0.0, 1.0)
            else:
                rough_ch = np.full((TARGET_TEX_SIZE, TARGET_TEX_SIZE), np.clip(rough_factor, 0.0, 1.0), dtype=np.float32)
                metal_ch = np.full((TARGET_TEX_SIZE, TARGET_TEX_SIZE), np.clip(metal_factor, 0.0, 1.0), dtype=np.float32)

            orm_out = np.stack([ao_ch, rough_ch, metal_ch], axis=-1)

            bc_path = model_dir / f"{tex_base}_BC.png"
            n_path = model_dir / f"{tex_base}_N.png"
            orm_path = model_dir / f"{tex_base}_ORM.png"

            bc_meta = save_bpy_png(bc_out, bc_path, linear=False, has_alpha=(alpha_ch is not None))
            n_meta = save_bpy_png(n_out, n_path, linear=True, has_alpha=False)
            n_meta["normalBlueMean"] = blue_mean
            n_meta["normalFlipped"] = slot_flipped
            orm_meta = save_bpy_png(orm_out, orm_path, linear=True, has_alpha=False)

            textures_normalized.extend([
                {"slot": mat_name, "kind": "BC", **bc_meta},
                {"slot": mat_name, "kind": "N", **n_meta},
                {"slot": mat_name, "kind": "ORM", **orm_meta},
            ])

        # --- Build clean Blender Principled BSDF material (using normalized PNGs or exact PBR factors)
        mat = bpy.data.materials.new(mat_name)
        mat.use_nodes = True
        nt = mat.node_tree
        nodes, links = nt.nodes, nt.links
        bsdf = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")

        def make_uv_vec(slot_info: dict[str, Any] | None):
            if not slot_info:
                return None
            sx, sy = slot_info.get("scale", [1.0, 1.0])
            ox, oy = slot_info.get("offset", [0.0, 0.0])
            rot = slot_info.get("rotation", 0.0)
            if (sx, sy, ox, oy, rot) == (1.0, 1.0, 0.0, 0.0, 0.0):
                return None
            uvn = nodes.new("ShaderNodeUVMap")
            uvn.uv_map = "UVMap"
            mp = nodes.new("ShaderNodeMapping")
            mp.inputs["Scale"].default_value = (sx, sy, 1.0)
            mp.inputs["Location"].default_value = (ox, 1.0 - sy - oy, 0.0)
            mp.inputs["Rotation"].default_value = (0.0, 0.0, -rot)
            links.new(uvn.outputs["UV"], mp.inputs["Vector"])
            return mp.outputs["Vector"]

        if bc_path and n_path and orm_path and has_any_tex:
            t_bc = nodes.new("ShaderNodeTexImage")
            t_bc.image = bpy.data.images.load(str(bc_path), check_existing=True)
            t_bc.image.colorspace_settings.name = "sRGB"
            uv_bc = make_uv_vec(bc_slot)
            if uv_bc is not None:
                links.new(uv_bc, t_bc.inputs["Vector"])
            links.new(t_bc.outputs["Color"], bsdf.inputs["Base Color"])
            if alpha_ch is not None:
                if alpha_mode == "MASK":
                    gt = nodes.new("ShaderNodeMath")
                    gt.operation = "GREATER_THAN"
                    gt.inputs[1].default_value = alpha_cutoff
                    links.new(t_bc.outputs["Alpha"], gt.inputs[0])
                    links.new(gt.outputs[0], bsdf.inputs["Alpha"])
                else:
                    links.new(t_bc.outputs["Alpha"], bsdf.inputs["Alpha"])
            elif alpha_mode == "BLEND" and bc_factor[3] < 0.99:
                bsdf.inputs["Alpha"].default_value = float(np.clip(bc_factor[3], 0.15, 1.0))

            if is_emissive_flame or (emissive_slot is not None and any(c > 0.01 for c in emissive_factor)):
                links.new(t_bc.outputs["Color"], bsdf.inputs["Emission Color"])
                bsdf.inputs["Emission Strength"].default_value = 3.0 if is_emissive_flame else 1.5

            t_orm = nodes.new("ShaderNodeTexImage")
            t_orm.image = bpy.data.images.load(str(orm_path), check_existing=True)
            t_orm.image.colorspace_settings.name = "Non-Color"
            uv_orm = make_uv_vec(mr_slot or ao_slot)
            if uv_orm is not None:
                links.new(uv_orm, t_orm.inputs["Vector"])
            sep = nodes.new("ShaderNodeSeparateColor")
            links.new(t_orm.outputs["Color"], sep.inputs["Color"])
            links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
            links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

            t_n = nodes.new("ShaderNodeTexImage")
            t_n.image = bpy.data.images.load(str(n_path), check_existing=True)
            t_n.image.colorspace_settings.name = "Non-Color"
            uv_n = make_uv_vec(n_slot)
            if uv_n is not None:
                links.new(uv_n, t_n.inputs["Vector"])
            # Flip DirectX G back to OpenGL inside Blender preview shader
            sepn = nodes.new("ShaderNodeSeparateColor")
            inv = nodes.new("ShaderNodeMath")
            inv.operation = "SUBTRACT"
            inv.inputs[0].default_value = 1.0
            comb = nodes.new("ShaderNodeCombineColor")
            nmap = nodes.new("ShaderNodeNormalMap")
            links.new(t_n.outputs["Color"], sepn.inputs["Color"])
            links.new(sepn.outputs["Red"], comb.inputs["Red"])
            links.new(sepn.outputs["Green"], inv.inputs[1])
            links.new(inv.outputs[0], comb.inputs["Green"])
            links.new(sepn.outputs["Blue"], comb.inputs["Blue"])
            links.new(comb.outputs["Color"], nmap.inputs["Color"])
            links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
        else:
            # Pure PBR factor material (common on Innerscene architectural glass/metal/painted trim)
            bsdf.inputs["Base Color"].default_value = (bc_factor[0], bc_factor[1], bc_factor[2], 1.0)
            bsdf.inputs["Roughness"].default_value = float(np.clip(rough_factor, 0.02, 1.0))
            bsdf.inputs["Metallic"].default_value = float(np.clip(metal_factor, 0.0, 1.0))
            if alpha_mode == "BLEND" and bc_factor[3] < 0.99:
                bsdf.inputs["Alpha"].default_value = float(np.clip(bc_factor[3], 0.15, 1.0))

        new_materials.append(mat)
        material_names.append(mat_name)

    # Replace material slots IN PLACE so every polygon keeps its exact material_index!
    for slot_idx, m in enumerate(new_materials):
        obj.data.materials[slot_idx] = m

    if not emitted_any_texture_set:
        notes.append("Factor-only PBR material model")

    # Purge orphaned data blocks before export
    bpy.ops.outliner.orphans_purge(do_local_ids=True, do_linked_ids=False, do_recursive=True)

    # --- Export deterministic binary UM_FBX_v1 FBX
    fbx_path = model_dir / f"{sm_name}.fbx"
    # Restrict object_types to MESH only (no camera/lamp/armature)
    orig_fbx_kwargs = SPC["fbx_kwargs"]

    def mesh_only_fbx_kwargs(pr):
        kw = orig_fbx_kwargs(pr)
        kw["object_types"] = {"MESH"}
        return kw

    SPC["fbx_kwargs"] = mesh_only_fbx_kwargs
    SPC["export_fbx"](obj, fbx_path, preset)
    SPC["fbx_kwargs"] = orig_fbx_kwargs

    fbx_header_ok = fbx_path.read_bytes()[:len(FBX_BINARY_MAGIC)] == FBX_BINARY_MAGIC
    fbx_sha = sha256_file(fbx_path)
    fbx_bytes = fbx_path.stat().st_size

    # --- Render 512x512 3/4 Studio Thumbnail (Cycles CPU, denoised, ground disc at Z=0)
    thumb_path = thumb_dir / f"{slug}.png"
    if not skip_render:
        scene.render.engine = "CYCLES"
        scene.cycles.device = "CPU"
        scene.cycles.samples = 16
        scene.cycles.use_denoising = True
        scene.cycles.max_bounces = 4
        scene.cycles.diffuse_bounces = 2
        scene.cycles.glossy_bounces = 2
        scene.cycles.transparent_max_bounces = 8
        scene.render.threads_mode = "FIXED"
        scene.render.threads = 4
        scene.render.resolution_x = THUMB_SIZE
        scene.render.resolution_y = THUMB_SIZE
        scene.render.resolution_percentage = 100
        scene.render.image_settings.file_format = "PNG"
        vts = [i.identifier for i in scene.view_settings.bl_rna.properties["view_transform"].enum_items]
        scene.view_settings.view_transform = "AgX" if "AgX" in vts else "Standard"
        scene.view_settings.exposure = 0.25

        # Neutral slate studio world
        world = bpy.data.worlds.new("StudioWorld")
        scene.world = world
        world.use_nodes = True
        bg = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
        bg.inputs["Color"].default_value = (0.14, 0.16, 0.20, 1.0)
        bg.inputs["Strength"].default_value = 0.55

        # Ground contact plane at Z = 0.0
        max_dim = max(float(dims.x), float(dims.y), float(dims.z), 0.1)
        bpy.ops.mesh.primitive_circle_add(vertices=64, radius=max_dim * 3.5, fill_type="NGON", location=(0.0, 0.0, -0.0005))
        ground = bpy.context.active_object
        gmat = bpy.data.materials.new("StudioGround")
        gmat.use_nodes = True
        gbsdf = next(n for n in gmat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        gbsdf.inputs["Base Color"].default_value = (0.16, 0.18, 0.21, 1.0)
        gbsdf.inputs["Roughness"].default_value = 0.88
        ground.data.materials.append(gmat)

        # 3-point neutral studio sun/area lighting
        def add_sun(name: str, direction: tuple[float, float, float], energy: float, color: tuple[float, float, float], angle_deg: float):
            ld = bpy.data.lights.new(name, "SUN")
            ld.energy = energy
            ld.color = color
            ld.angle = math.radians(angle_deg)
            lo_obj = bpy.data.objects.new(name, ld)
            lo_obj.rotation_euler = Vector(direction).normalized().to_track_quat("-Z", "Y").to_euler()
            scene.collection.objects.link(lo_obj)

        add_sun("Key", (-0.55, 0.55, -0.75), 3.0, (1.0, 0.97, 0.92), 6.0)
        add_sun("Fill", (0.70, 0.45, -0.45), 1.15, (0.82, 0.90, 1.0), 18.0)
        add_sun("Rim", (0.25, -0.85, -0.45), 1.35, (0.95, 0.97, 1.0), 10.0)

        # Auto-framed 3/4 camera looking from front-right-above (-Y is front in Blender)
        cam_data = bpy.data.cameras.new("StudioCam")
        cam_data.lens = 50.0
        cam_data.sensor_width = 36.0
        cam_obj = bpy.data.objects.new("StudioCam", cam_data)
        scene.collection.objects.link(cam_obj)
        scene.camera = cam_obj

        center = Vector((0.0, 0.0, float(hi.z) * 0.48))
        view_dir = Vector((0.62, -0.72, 0.38)).normalized()
        up_world = Vector((0.0, 0.0, 1.0))
        cam_right = up_world.cross(view_dir).normalized()
        cam_up = view_dir.cross(cam_right).normalized()

        corners = [
            Vector((cx, cy, cz)) - center
            for cx in (lo.x, hi.x)
            for cy in (lo.y, hi.y)
            for cz in (lo.z, hi.z)
        ]
        half_fov = math.atan(18.0 / 50.0)  # sensor_width=36, lens=50 -> tan(half_fov)=0.36
        tan_hf = math.tan(half_fov) * 0.78  # leave crisp ~11% margin around object
        req_dist = 0.25
        for c in corners:
            proj_r = abs(c.dot(cam_right))
            proj_u = abs(c.dot(cam_up))
            proj_f = c.dot(view_dir)  # positive = closer to camera
            req_dist = max(req_dist, proj_f + max(proj_r, proj_u) / tan_hf)

        cam_obj.location = center + view_dir * req_dist
        cam_obj.rotation_euler = (center - cam_obj.location).to_track_quat("-Z", "Y").to_euler()
        cam_data.clip_start = max(0.002, req_dist * 0.005)
        cam_data.clip_end = max(100.0, req_dist * 20.0)

        scene.render.filepath = str(thumb_path)
        bpy.ops.render.render(write_still=True)

    # --- Independent Round-Trip Verification of the exported FBX in a fresh empty scene
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(fbx_path))
    rt_meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    rt_arms = [o for o in bpy.context.scene.objects if o.type == "ARMATURE"]
    rt_tris = sum(SPC["triangles"](o) for o in rt_meshes)
    rt_uv = [l.name for l in rt_meshes[0].data.uv_layers] if rt_meshes else []
    rt_mats = [m.name if m else None for m in rt_meshes[0].data.materials] if rt_meshes else []
    rt_lo, rt_hi = SPC["world_bounds"](rt_meshes) if rt_meshes else (Vector((0, 0, 0)), Vector((0, 0, 0)))

    rt_ok = (
        fbx_header_ok
        and len(rt_meshes) == 1
        and len(rt_arms) == 0
        and rt_tris > 0
        and rt_tris <= budget_cap
        and len(rt_uv) >= 1
        and len(rt_mats) >= 1
        and abs(float(rt_lo.z)) <= 0.002
    )

    result = {
        "key": item.get("key", slug),
        "slug": slug,
        "category": item.get("category", "model"),
        "title": item.get("title", slug),
        "license": item.get("license", "CC0-1.0"),
        "fbxName": sm_name,
        "fbxPath": rel_posix(fbx_path),
        "fbxSha256": fbx_sha,
        "fbxBytes": fbx_bytes,
        "fbxBinaryValid": fbx_header_ok,
        "trisBefore": int(tris_before),
        "trisAfter": int(tris_after),
        "roundtripTris": int(rt_tris),
        "budgetCap": int(budget_cap),
        "decimated": bool(decimated),
        "boundsM": bounds_m,
        "boundsMinM": bounds_min_m,
        "boundsMaxM": bounds_max_m,
        "pivotMinZ": pivot_min_z,
        "roundtripPivotMinZ": round(float(rt_lo.z), 6),
        "uvChannels": rt_uv,
        "materialSlots": len(rt_mats),
        "materialNames": rt_mats,
        "texturesNormalized": textures_normalized,
        "normalFlipped": any_normal_flipped,
        "cleanupStats": cleanup_stats,
        "recommendedTabletopScale": recommended_tabletop_scale(slug, bounds_m),
        "thumbnailPath": rel_posix(thumb_path) if thumb_path.is_file() else None,
        "roundtripPassed": bool(rt_ok),
        "blenderVersion": bpy.app.version_string,
        "status": "ok" if rt_ok else "failed",
        "notes": notes,
    }
    result_path.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"[UM_FBX] {slug}: {tris_before}->{tris_after} tris, dims={bounds_m}m, minZ={pivot_min_z}, ok={rt_ok}", flush=True)
    return 0 if rt_ok else 1


# --------------------------------------------------------------------------- System-Python Orchestrator
def run_model_via_blender(
    blender_exe: Path,
    item: dict[str, Any],
    out_root: Path,
    skip_render: bool,
) -> dict[str, Any]:
    slug = str(item["slug"])
    with tempfile.TemporaryDirectory(prefix=f"um_norm_{slug}_") as tmp_dir:
        tmp = Path(tmp_dir)
        job_path = tmp / "job.json"
        res_path = tmp / "result.json"
        job_path.write_text(
            json.dumps({
                "item": item,
                "out_root": str(out_root),
                "result_path": str(res_path),
                "tmp_img_dir": str(tmp / "imgs"),
                "skip_render": skip_render,
            }),
            encoding="utf-8",
        )
        cmd = [
            str(blender_exe),
            "-b",
            "--factory-startup",
            "--python-exit-code",
            "1",
            "--python",
            str(HERE),
            "--",
            "--blender-worker",
            str(job_path),
        ]
        creationflags = 0x08000000 if os.name == "nt" else 0  # CREATE_NO_WINDOW
        proc = subprocess.run(
            cmd,
            cwd=str(REPO),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            creationflags=creationflags,
            timeout=900,
        )
        if res_path.is_file():
            rec = json.loads(res_path.read_text(encoding="utf-8"))
            if proc.returncode != 0 and rec.get("status") == "ok":
                rec["status"] = "failed"
                rec.setdefault("notes", []).append(f"Blender exited {proc.returncode}")
            return rec
        tail = "\n".join((proc.stdout + "\n" + proc.stderr).splitlines()[-25:])
        return {
            "key": item.get("key", slug),
            "slug": slug,
            "category": item.get("category", "model"),
            "title": item.get("title", slug),
            "license": item.get("license", "CC0-1.0"),
            "fbxPath": None,
            "fbxSha256": None,
            "trisBefore": None,
            "trisAfter": None,
            "boundsM": None,
            "pivotMinZ": None,
            "uvChannels": [],
            "materialSlots": 0,
            "texturesNormalized": [],
            "normalFlipped": False,
            "status": "failed",
            "notes": [f"Blender worker failed (rc={proc.returncode}): {tail}"],
        }


def orchestrate(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Normalize Starter CC0 Pool to UM_FBX_v1 + DirectX PBR.")
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    parser.add_argument("--out-root", type=Path, default=DEFAULT_OUT_ROOT)
    parser.add_argument("--only", choices=("all", "models", "polyhaven", "innerscene", "textures"), default="all")
    parser.add_argument("--slug", default="", help="Comma-separated slugs to process (merges into existing report).")
    parser.add_argument("--workers", type=int, default=3, help="Parallel headless Blender workers (default 3).")
    parser.add_argument("--blender", default=None, help="Path to blender.exe.")
    parser.add_argument("--skip-renders", action="store_true", help="Skip 3/4 Cycles thumbnails & model contact sheets.")
    args = parser.parse_args(argv)

    t0 = time.time()
    manifest_items = load_manifest(args.manifest)
    slug_filter = {s.strip() for s in args.slug.split(",") if s.strip()}

    def matches_only(item: dict[str, Any]) -> bool:
        cat = str(item.get("category", "")).lower()
        if slug_filter and str(item.get("slug")) not in slug_filter:
            return False
        if args.only == "all":
            return True
        if args.only == "models":
            return cat.startswith("model")
        if args.only == "polyhaven":
            return cat == "model_polyhaven"
        if args.only == "innerscene":
            return cat == "model_innerscene"
        if args.only == "textures":
            return cat.startswith("texture")
        return True

    selected = [it for it in manifest_items if matches_only(it)]
    model_items = [it for it in selected if str(it.get("category", "")).lower().startswith("model")]
    tex_items = [it for it in selected if str(it.get("category", "")).lower().startswith("texture")]

    print(
        f"Loaded {len(manifest_items)} manifest items; selected {len(model_items)} models + {len(tex_items)} PBR texture sets.",
        flush=True,
    )

    # Load existing report results when doing partial reruns so unselected assets stay intact
    existing_by_slug: dict[str, dict[str, Any]] = {}
    if args.report.is_file() and (args.only != "all" or slug_filter):
        prev = json.loads(args.report.read_text(encoding="utf-8"))
        for rec in prev.get("assets", []):
            existing_by_slug[str(rec["slug"])] = rec

    results_by_slug: dict[str, dict[str, Any]] = dict(existing_by_slug)
    blender_version = None

    # 1. Process PBR texture sets (fast PIL + NumPy)
    for idx, it in enumerate(tex_items, 1):
        slug = str(it["slug"])
        try:
            rec = normalize_pbr_texture_set(it, args.out_root)
            print(
                f"[TEX {idx:02d}/{len(tex_items):02d}] {slug}: {rec['normalSourceKind']} (B={rec['normalBlueMean']}) OK",
                flush=True,
            )
        except Exception as exc:
            rec = {
                "key": it.get("key", slug),
                "slug": slug,
                "category": it.get("category", "texture"),
                "title": it.get("title", slug),
                "license": it.get("license", "CC0-1.0"),
                "fbxPath": None,
                "fbxSha256": None,
                "trisBefore": None,
                "trisAfter": None,
                "boundsM": None,
                "pivotMinZ": None,
                "uvChannels": [],
                "materialSlots": 0,
                "texturesNormalized": [],
                "normalFlipped": False,
                "status": "failed",
                "notes": [str(exc)],
            }
            print(f"[TEX {idx:02d}/{len(tex_items):02d}] {slug}: FAILED - {exc}", flush=True)
        results_by_slug[slug] = rec

    # 2. Process 3D models via headless Blender workers (run huge >100MB glTFs solo to avoid RAM spikes)
    if model_items:
        blender_exe = find_blender(args.blender)
        heavy_slugs = {"pine_tree_01", "island_tree_01"}
        light_models = [it for it in model_items if str(it["slug"]) not in heavy_slugs]
        heavy_models = [it for it in model_items if str(it["slug"]) in heavy_slugs]
        print(
            f"Using Blender: {blender_exe} (light={len(light_models)} @ {max(1, args.workers)} workers, heavy={len(heavy_models)} solo)",
            flush=True,
        )
        done_cnt = 0
        if light_models:
            with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
                futs = {
                    pool.submit(run_model_via_blender, blender_exe, it, args.out_root, args.skip_renders): it
                    for it in light_models
                }
                for fut in as_completed(futs):
                    done_cnt += 1
                    it = futs[fut]
                    rec = fut.result()
                    results_by_slug[str(it["slug"])] = rec
                    if rec.get("blenderVersion"):
                        blender_version = rec["blenderVersion"]
                    print(
                        f"[MDL {done_cnt:02d}/{len(model_items):02d}] {rec['slug']}: status={rec['status']} "
                        f"tris={rec.get('trisBefore')}->{rec.get('trisAfter')} dims={rec.get('boundsM')}",
                        flush=True,
                    )
        for it in heavy_models:
            done_cnt += 1
            rec = run_model_via_blender(blender_exe, it, args.out_root, args.skip_renders)
            results_by_slug[str(it["slug"])] = rec
            if rec.get("blenderVersion"):
                blender_version = rec["blenderVersion"]
            print(
                f"[MDL {done_cnt:02d}/{len(model_items):02d}] {rec['slug']}: status={rec['status']} "
                f"tris={rec.get('trisBefore')}->{rec.get('trisAfter')} dims={rec.get('boundsM')}",
                flush=True,
            )

    # Preserve manifest ordering
    ordered_assets = [results_by_slug[str(it["slug"])] for it in manifest_items if str(it["slug"]) in results_by_slug]

    # 3. Compose multi-asset contact sheets
    previews_dir = args.out_root / "previews"
    contact_sheets: dict[str, Any] = {}
    ph_models = [r for r in ordered_assets if r.get("category") == "model_polyhaven"]
    in_models = [r for r in ordered_assets if r.get("category") == "model_innerscene"]
    pbr_textures = [r for r in ordered_assets if str(r.get("category", "")).startswith("texture")]

    if ph_models and not args.skip_renders:
        contact_sheets["modelsPolyhaven"] = compose_model_contact_sheet(
            "Starter CC0 Models — Poly Haven", ph_models, previews_dir / "sheet_models_polyhaven.png", cols=5
        )
    if in_models and not args.skip_renders:
        contact_sheets["modelsInnerscene"] = compose_model_contact_sheet(
            "Starter CC0 Models — Innerscene", in_models, previews_dir / "sheet_models_innerscene.png", cols=5
        )
    if pbr_textures:
        contact_sheets["texturesPbr"] = compose_texture_contact_sheet(
            pbr_textures, previews_dir / "sheet_textures_pbr.png", cols=5
        )

    passed = sum(1 for r in ordered_assets if r.get("status") == "ok")
    failed = sum(1 for r in ordered_assets if r.get("status") != "ok")

    report = {
        "schema": SCHEMA_VERSION,
        "generator": rel_posix(HERE),
        "manifestPath": rel_posix(args.manifest),
        "fbxPreset": rel_posix(PRESET_PATH),
        "blenderVersion": blender_version or "5.2.2 LTS",
        "contracts": {
            "unitsAndScale": "1.0x real-world meters (1 m = 100 uu via UM_FBX_v1 UnitScaleFactor=1.0; EnvLayouts apply tabletop scale 0.3x props / 0.2x trees / 0.08x multi-storey)",
            "pivotAndAxes": "base center (X=mid, Y=mid, minZ=0.0); front -Y in Blender -> +X in FBX/UE (+90 deg Z export rotation); up +Z",
            "pbrTextures": "2048x2048 PNG: _BC (sRGB), _N (Linear DirectX, G flipped strictly from OpenGL nor_gl; nor_dx unflipped), _ORM (Linear R=AO G=Roughness B=Metallic; PNG color chunks stripped)",
            "triangleBudgets": {"defaultProp": DEFAULT_PROP_TRI_CAP, "largeArchOrTreeOverrides": LARGE_ARCH_OR_TREE_CAPS},
        },
        "summary": {
            "total": len(ordered_assets),
            "modelsPolyhaven": len(ph_models),
            "modelsInnerscene": len(in_models),
            "texturesPbr": len(pbr_textures),
            "passed": passed,
            "failed": failed,
            "decimatedCount": sum(1 for r in ordered_assets if r.get("decimated")),
            "normalFlippedCount": sum(1 for r in ordered_assets if r.get("normalFlipped")),
            "elapsedSeconds": round(time.time() - t0, 1),
        },
        "contactSheets": contact_sheets,
        "assets": ordered_assets,
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(
        f"Build report written: {rel_posix(args.report)} | passed={passed}/{len(ordered_assets)} failed={failed} "
        f"({report['summary']['elapsedSeconds']}s)",
        flush=True,
    )
    return 0 if failed == 0 else 1


def main() -> int:
    if "--" in sys.argv:
        extra = sys.argv[sys.argv.index("--") + 1:]
        if "--blender-worker" in extra:
            return run_blender_worker_main(extra)
        return orchestrate(extra)
    return orchestrate(sys.argv[1:])


if __name__ == "__main__":
    raise SystemExit(main())
