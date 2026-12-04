"""Download, legally gate, and normalize Wave 1 & Wave 2 CC0 assets to UM_FBX_v1 + DirectX 2K PBR.

Wave 1 (4 maps): soho, baskerville-manor, sherwood-forest, sarpedon
Wave 2 (5 maps): azuchi-castle, venice, globe-theatre, yukon, yukon-1900

Reads:
  docs/art-pipeline/map-kits/<slug>/sourcing.json (all 9 maps)
  docs/art-pipeline/map-kits/free-assets-master.json
  docs/art-pipeline/map-kits/starter-cc0-manifest.json (exclusions)
  docs/art-pipeline/material-library/sources.json (texture exclusions)
  blender/_tools/presets/UM_FBX_v1.json

Writes ONLY inside:
  art/mapkit-library/wave12/raw/**       (gitignored download cache + intermediate json)
  art/mapkit-library/wave12/textures/**  (gitignored 2K DirectX PBR PNGs)
  art/mapkit-library/wave12/models/**    (gitignored UM_FBX_v1 FBXs + 2K DirectX PBR PNGs)
  art/mapkit-library/wave12/previews/**  (thumbs gitignored; sheet_*.png tracked!)

Hard Legality & Quality Gate:
  - 100% CC0-1.0 only (Poly Haven, AmbientCG, Innerscene)
  - 0 NoAI / createdwithai / Quixel / Megaplant_Library / StyleHex_Studio / Glowbox3D / cartoon / toy
  - 1.0x real-world meters (1 m = 100 UU via UM_FBX_v1, matching StarterCC0 1:1)
  - Pivot strictly at base center (X=mid, Y=mid, minZ=0.0); front -Y -> +X; up +Z
  - 2048x2048 PNGs: _BC (sRGB, RGBA for foliage/glass/flame), _N (Linear DirectX, B-mean > 240),
    _ORM (Linear R=AO G=Roughness B=Metallic), PNG color chunks stripped on Linear maps.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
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
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
import zipfile

import numpy as np

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:
    Image = None  # type: ignore
    ImageDraw = None  # type: ignore
    ImageFont = None  # type: ignore

HERE = Path(__file__).resolve()
REPO = HERE.parents[3]
MASTER_CATALOG = REPO / "docs/art-pipeline/map-kits/free-assets-master.json"
STARTER_MANIFEST = REPO / "docs/art-pipeline/map-kits/starter-cc0-manifest.json"
MATERIAL_SOURCES = REPO / "docs/art-pipeline/material-library/sources.json"
PRESET_PATH = REPO / "blender/_tools/presets/UM_FBX_v1.json"
SPC_PATH = REPO / "tools/tripo-pipeline/blender/static_prop_candidate.py"

OUT_ROOT = REPO / "art/mapkit-library/wave12"
RAW_ROOT = OUT_ROOT / "raw"
MANIFEST_CACHE = RAW_ROOT / "wave12-cc0-manifest.json"
RESULTS_CACHE = RAW_ROOT / "wave12-cc0-results.json"

WAVE1_MAPS = ("soho", "baskerville-manor", "sherwood-forest", "sarpedon")
WAVE2_MAPS = ("azuchi-castle", "venice", "globe-theatre", "yukon", "yukon-1900")
WAVE12_MAPS = WAVE1_MAPS + WAVE2_MAPS
WAVE12_SET = set(WAVE12_MAPS)

USER_AGENT = "Unmatched-MapKit-Wave12CC0/1.0 (local CC0 art pipeline)"
CC0_LICENSE = "CC0-1.0"
CC0_LICENSE_URL = "https://creativecommons.org/publicdomain/zero/1.0/"

TARGET_TEX_SIZE = 2048
THUMB_SIZE = 512
PNG_COLOR_CHUNKS = (b"sRGB", b"gAMA", b"cHRM", b"iCCP")
FBX_BINARY_MAGIC = b"Kaydara FBX Binary  \x00"

FORBIDDEN_TOKENS = (
    "noai",
    "createdwithai",
    "quixel",
    "megaplant_library",
    "megascans",
    "stylehex_studio",
    "glowbox3d",
    "cartoon",
    "low-poly",
    "low_poly",
    "lowpoly",
    "chibi",
    "stylized",
    "sketchfab",
)

ALLOWED_HOSTS_POLYHAVEN = {"dl.polyhaven.org"}
ALLOWED_HOSTS_AMBIENTCG = {"ambientcg.com", "www.ambientcg.com", "cdn3.acg-media.com", "cdn.acg-media.com", "acg-media.com"}
ALLOWED_HOSTS_INNERSCENE = {"innerscene.com", "www.innerscene.com"}

POLYHAVEN_TEX_MAP_KEYS = (
    ("Diffuse", "color"),
    ("col_01", "color"),
    ("col1", "color"),
    ("diff_01", "color"),
    ("nor_dx", "normal"),
    ("arm", "arm"),
    ("Rough", "roughness"),
    ("AO", "ao"),
    ("Metal", "metalness"),
    ("Displacement", "displacement"),
    ("Mask", "mask"),
    ("Alpha", "opacity"),
    ("Opacity", "opacity"),
)

AMBIENTCG_MAP_PATTERNS = (
    ("_Color.", "color"),
    ("_NormalDX.", "normal_dx"),
    ("_NormalGL.", "normal_gl"),
    ("_Roughness.", "roughness"),
    ("_AmbientOcclusion.", "ao"),
    ("_Metalness.", "metalness"),
    ("_Opacity.", "opacity"),
    ("_Displacement.", "displacement"),
    ("_Emission.", "emission"),
)

# High-impact diorama/architecture/foliage/landmark Wave 1/2 CC0 models (highlighted on sheet_wave12_cc0.png)
CORE_POLYHAVEN_MODELS = {
    # Shared multi-map architectural / lighting / landscape / camp staples
    "stone_fire_pit",
    "street_lamp_02",
    "large_iron_gate",
    "large_castle_door",
    "marble_bust_01",
    "gothic_statue",
    "wooden_ladder",
    "wicker_basket_01",
    "vintage_oil_lamp",
    "lantern_chandelier_01",
    "Chandelier_01",
    "Chandelier_03",
    # Trees, saplings, shrubs, grass, stumps, roots, cliffs, rocks
    "island_tree_02",
    "island_tree_03",
    "tree_small_02",
    "jacaranda_tree",
    "fir_tree_01",
    "pine_sapling_medium",
    "fir_sapling_medium",
    "fir_sapling",
    "pine_sapling_small",
    "shrub_03",
    "shrub_04",
    "grass_medium_01",
    "grass_medium_02",
    "tree_stump_01",
    "tree_stump_02",
    "pine_roots",
    "root_cluster_01",
    "root_cluster_02",
    "coastal_cliff_01",
    "coastal_cliff_02",
    "coastal_cliff_04",
    "coast_rocks_01",
    "coast_rocks_02",
    "rock_moss_set_02",
    "sand_rocks_small_01",
    "namaqualand_cliff_01",
    "namaqualand_boulders_01",
    "mountainside",
    # Sarpedon maritime & Greek
    "dutch_ship_large_01",
    "dutch_ship_medium",
    "cannon_01",
    "modular_fort_01",
    "antique_ceramic_vase_01",
    # Soho & Venice architecture / maritime / street
    "modular_factory_facade",
    "modular_urban_apartments_facade",
    "modular_electricity_poles",
    "modular_metal_gutter",
    "ship_pinnace",
    "lifebuoy",
    "planter_box_01",
    "hand_truck",
    "standing_chalkboard_01",
    # Baskerville / Globe / Azuchi / Yukon signature CC0 furniture & dressing
    "GothicCabinet_01",
    "vintage_grandfather_clock_01",
    "antique_katana_01",
    "chinese_screen_panels",
    "chinese_chandelier",
    "barrel_stove",
    "WoodenTable_01",
    "WoodenChair_01",
    "wooden_stool_01",
    "brass_pot_02",
    "dead_quiver_trunk",
}

LARGE_ARCH_OR_TREE_CAPS: dict[str, int] = {
    "dutch_ship_large_01": 65000,
    "dutch_ship_medium": 55000,
    "ship_pinnace": 50000,
    "modular_fort_01": 50000,
    "modular_factory_facade": 45000,
    "modular_urban_apartments_facade": 45000,
    "modular_electricity_poles": 30000,
    "modular_industrial_pipes_01": 30000,
    "fir_tree_01": 60000,
    "island_tree_02": 60000,
    "island_tree_03": 60000,
    "jacaranda_tree": 60000,
    "tree_small_02": 45000,
    "pine_sapling_medium": 40000,
    "fir_sapling_medium": 40000,
    "fir_sapling": 35000,
    "pine_sapling_small": 30000,
    "shrub_03": 30000,
    "shrub_04": 30000,
    "grass_medium_01": 25000,
    "grass_medium_02": 25000,
    "wild_rooibos_bush": 25000,
    "nettle_plant": 20000,
    "periwinkle_plant": 20000,
    "celandine_01": 20000,
    "dandelion_01": 20000,
    "coastal_cliff_01": 40000,
    "coastal_cliff_02": 40000,
    "coastal_cliff_04": 40000,
    "coast_rocks_01": 35000,
    "coast_rocks_02": 35000,
    "rock_moss_set_02": 35000,
    "sand_rocks_small_01": 30000,
    "namaqualand_cliff_01": 40000,
    "namaqualand_cliff_02": 40000,
    "namaqualand_boulders_01": 35000,
    "namaqualand_boulder_02": 25000,
    "namaqualand_boulder_04": 25000,
    "namaqualand_stones_01": 25000,
    "mountainside": 45000,
    "pine_roots": 25000,
    "root_cluster_01": 25000,
    "root_cluster_02": 25000,
    "tree_stump_01": 25000,
    "tree_stump_02": 25000,
    "dead_quiver_trunk": 25000,
    "large_iron_gate": 35000,
    "large_castle_door": 30000,
    "gothic_statue": 35000,
    "marble_bust_01": 25000,
    "cannon_01": 30000,
    "Chandelier_01": 30000,
    "Chandelier_03": 30000,
    "lantern_chandelier_01": 25000,
    "chinese_chandelier": 25000,
    "GothicCabinet_01": 25000,
    "vintage_grandfather_clock_01": 25000,
    "chess_set": 25000,
    # Innerscene Wave 1/2 architecture & railway
    "railway-viaduct-1103bbaa": 50000,
    "footbridge-steel-warren-truss-9675cebf": 45000,
    "railway-flatcar-480a678c": 40000,
    "retail-strip-with-four-units-448904d3": 45000,
    "canyon-wall-cf1dd925": 40000,
    "rail-track-section-10-m-60231487": 30000,
    "timber-sleeper-retaining-wall-852bd9eb": 30000,
    "canvas-field-tent-d91cd3aa": 25000,
    "railroad-crossing-83b346c1": 30000,
    "brick-chimney-original-exterior-model-ea110770": 30000,
}
DEFAULT_PROP_TRI_CAP = 14000

CONIFER_CANOPY_SLUGS = {
    "fir_tree_01",
    "pine_sapling_medium",
    "fir_sapling_medium",
    "fir_sapling",
    "pine_sapling_small",
}
DECIDUOUS_TREE_SLUGS = {
    "island_tree_02",
    "island_tree_03",
    "tree_small_02",
    "jacaranda_tree",
}
HEAVY_SOLO_SLUGS = {
    "fir_tree_01",
    "pine_sapling_medium",
    "jacaranda_tree",
    "tree_small_02",
    "island_tree_03",
    "fir_sapling_medium",
}
MULTI_STOREY_SLUGS = {
    "modular_factory_facade",
    "modular_urban_apartments_facade",
    "modular_fort_01",
    "dutch_ship_large_01",
    "dutch_ship_medium",
    "mountainside",
    "coastal_cliff_01",
    "coastal_cliff_02",
    "coastal_cliff_04",
    "namaqualand_cliff_01",
    "namaqualand_cliff_02",
    "railway-viaduct-1103bbaa",
    "footbridge-steel-warren-truss-9675cebf",
    "retail-strip-with-four-units-448904d3",
    "canyon-wall-cf1dd925",
    "brick-chimney-original-exterior-model-ea110770",
}

# Pre-rotate X degrees for any CAD STEP->GLB Innerscene parts that arrive Z-up rotated sideways
PRE_ROTATE_X_DEG: dict[str, float] = {}


# --------------------------------------------------------------------------- shared helpers
def rel_posix(path: Path) -> str:
    try:
        return path.resolve().relative_to(REPO.resolve()).as_posix()
    except ValueError:
        return path.resolve().as_posix()


def resolve_repo_path(raw: str | None) -> Path | None:
    if not raw:
        return None
    p = Path(raw)
    if p.is_absolute():
        return p
    return (REPO / p).resolve()


def hash_file(path: Path) -> tuple[str, str, int]:
    h256 = hashlib.sha256()
    hmd5 = hashlib.md5()
    total = 0
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(1 << 20)
            if not chunk:
                break
            h256.update(chunk)
            hmd5.update(chunk)
            total += len(chunk)
    return h256.hexdigest(), hmd5.hexdigest(), total


def sha256_file(path: Path) -> str:
    return hash_file(path)[0]


def to_pascal_slug(slug: str) -> str:
    parts = [p for p in re.split(r"[^A-Za-z0-9]+", slug) if p]
    out = []
    for p in parts:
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
        if dims_m and max(dims_m) >= 16.0:
            return 0.08
        return 0.12
    if slug in CONIFER_CANOPY_SLUGS or slug in DECIDUOUS_TREE_SLUGS:
        return 0.20
    if dims_m and max(dims_m) >= 8.0:
        return 0.12
    if dims_m and max(dims_m) >= 4.0:
        return 0.20
    return 0.30


def assert_legal_cc0(slug: str, title: str, author: str, license_str: str, url: str) -> None:
    if "CC0" not in str(license_str).upper():
        raise RuntimeError(f"LEGAL GATE BLOCKED non-CC0 asset {slug}: license={license_str!r}")
    blob = f"{slug} {title} {author} {url}".lower()
    for tok in FORBIDDEN_TOKENS:
        if tok in blob:
            raise RuntimeError(f"LEGAL/QUALITY GATE BLOCKED asset {slug}: matched forbidden token {tok!r}")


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
    raise FileNotFoundError("Could not locate Blender 5.x executable.")


def http_fetch_json(url: str, retries: int = 4, timeout: int = 45) -> Any:
    last_err: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            req = Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
            with urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except (HTTPError, URLError, TimeoutError, json.JSONDecodeError, OSError) as exc:
            last_err = exc
            if attempt < retries:
                time.sleep(min(10.0, 1.5 ** attempt))
    raise RuntimeError(f"GET JSON failed for {url}: {last_err}")


def download_file(
    url: str,
    dest: Path,
    *,
    expected_md5: str | None = None,
    expected_size: int | None = None,
    force: bool = False,
    retries: int = 4,
    timeout: int = 120,
) -> dict[str, Any]:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.is_file() and not force:
        file_sha, file_md5, file_size = hash_file(dest)
        size_ok = expected_size is None or file_size == expected_size
        md5_ok = expected_md5 is None or file_md5 == expected_md5
        if file_size > 0 and size_ok and md5_ok:
            return {
                "path": rel_posix(dest),
                "url": url,
                "finalUrl": url,
                "bytes": file_size,
                "sha256": file_sha,
                "md5": file_md5,
                "cached": True,
            }

    part = dest.with_name(dest.name + ".part")
    last_err: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            req = Request(url, headers={"User-Agent": USER_AGENT})
            with urlopen(req, timeout=timeout) as resp:
                final_url = resp.geturl()
                h256 = hashlib.sha256()
                hmd5 = hashlib.md5()
                written = 0
                with part.open("wb") as out:
                    while True:
                        chunk = resp.read(1 << 20)
                        if not chunk:
                            break
                        out.write(chunk)
                        h256.update(chunk)
                        hmd5.update(chunk)
                        written += len(chunk)
            if written == 0:
                raise RuntimeError(f"Empty response for {url}")
            if expected_size is not None and written != expected_size:
                raise RuntimeError(f"Size mismatch for {url}: got {written}, expected {expected_size}")
            got_md5 = hmd5.hexdigest()
            if expected_md5 is not None and got_md5 != expected_md5:
                raise RuntimeError(f"MD5 mismatch for {url}: got {got_md5}, expected {expected_md5}")
            part.replace(dest)
            return {
                "path": rel_posix(dest),
                "url": url,
                "finalUrl": final_url,
                "bytes": written,
                "sha256": h256.hexdigest(),
                "md5": got_md5,
                "cached": False,
            }
        except (HTTPError, URLError, TimeoutError, OSError, RuntimeError) as exc:
            last_err = exc
            if part.exists():
                try:
                    part.unlink()
                except OSError:
                    pass
            if attempt < retries:
                time.sleep(min(12.0, 2.0 ** attempt))
    raise RuntimeError(f"Download failed after {retries} attempts for {url}: {last_err}")


# --------------------------------------------------------------------------- PNG & PBR math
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
    h, w = arr.shape[:2]
    if h == size and w == size:
        out = arr.astype(np.float32, copy=True)
    elif h == w and h > size and h % size == 0:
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
    img = Image.open(io.BytesIO(source)) if isinstance(source, bytes) else Image.open(source)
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


def process_normal_to_dx(n_rgb01: np.ndarray, flip_green: bool, size: int = TARGET_TEX_SIZE) -> tuple[np.ndarray, float]:
    n_vec = n_rgb01[..., :3].astype(np.float32) * 2.0 - 1.0
    if flip_green:
        n_vec[..., 1] = -n_vec[..., 1]
    n_vec = resize_float_array(n_vec, size=size, is_normal=True)
    out01 = np.clip(n_vec * 0.5 + 0.5, 0.0, 1.0)
    blue_mean = float(out01[..., 2].mean() * 255.0)
    return out01, round(blue_mean, 2)


# --------------------------------------------------------------------------- Catalog builder
def load_wave12_catalog() -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Load deduplicated missing Wave 1 & 2 CC0 assets (models + textures) verified against starter-cc0 & material-library."""
    # Verify all 9 sourcing.json exist
    for m in WAVE12_MAPS:
        sp = REPO / "docs/art-pipeline/map-kits" / m / "sourcing.json"
        if not sp.is_file():
            raise FileNotFoundError(f"Missing sourcing.json for {m}: {sp}")

    master = json.loads(MASTER_CATALOG.read_text(encoding="utf-8"))
    starter = json.loads(STARTER_MANIFEST.read_text(encoding="utf-8"))
    mat_lib = json.loads(MATERIAL_SOURCES.read_text(encoding="utf-8"))

    starter_models = {a["slug"].lower() for a in starter.get("assets", []) if str(a.get("category", "")).startswith("model")}
    starter_texs = {a["slug"].lower() for a in starter.get("assets", []) if str(a.get("category", "")).startswith("texture")}
    mat_lib_ids = {s["id"].lower() for s in mat_lib.get("sets", [])}

    ph_models: list[dict[str, Any]] = []
    for item in master["deduplicatedModels"]["polyhaven"]:
        w12_maps = sorted(set(item.get("usedByMaps", [])) & WAVE12_SET)
        if not w12_maps:
            continue
        slug = item["slugOrId"]
        if slug.lower() in starter_models:
            continue
        assert_legal_cc0(slug, item.get("title", slug), item.get("author", "Poly Haven"), item.get("license", ""), item.get("url", ""))
        ph_models.append({
            "slug": slug,
            "title": item.get("title", slug),
            "author": item.get("author", "Poly Haven"),
            "license": CC0_LICENSE,
            "licenseUrl": CC0_LICENSE_URL,
            "sourceUrl": item["url"],
            "sourceLibrary": "polyhaven",
            "category": "model_polyhaven",
            "usedByMaps": w12_maps,
            "tier": "cc0_core" if slug in CORE_POLYHAVEN_MODELS else "cc0_extended",
        })

    in_models: list[dict[str, Any]] = []
    for item in master["deduplicatedModels"]["innerscene"]:
        w12_maps = sorted(set(item.get("usedByMaps", [])) & WAVE12_SET)
        if not w12_maps:
            continue
        slug = item["slugOrId"]
        if slug.lower() in starter_models:
            continue
        assert_legal_cc0(slug, item.get("title", slug), item.get("author", "Innerscene"), item.get("license", ""), item.get("url", ""))
        in_models.append({
            "slug": slug,
            "title": item.get("title", slug),
            "author": item.get("author", "Innerscene"),
            "license": CC0_LICENSE,
            "licenseUrl": CC0_LICENSE_URL,
            "sourceUrl": item["url"],
            "sourceLibrary": "innerscene",
            "category": "model_innerscene",
            "usedByMaps": w12_maps,
            "tier": "cc0_core",  # All 10 Innerscene architectural/railway models are core!
        })

    textures: list[dict[str, Any]] = []
    for item in master["deduplicatedNewPbrTextures"]:
        w12_maps = sorted(set(item.get("usedByMaps", [])) & WAVE12_SET)
        if not w12_maps:
            continue
        aid = item["assetId"]
        if aid.lower() in starter_texs or aid.lower() in mat_lib_ids:
            continue
        lib = str(item.get("sourceLibrary", "")).lower()
        if "ambientcg" not in lib and "polyhaven" not in lib:
            continue
        assert_legal_cc0(aid, item.get("title", aid), item.get("author", lib), item.get("license", ""), item.get("url", ""))
        cat = "texture_ambientcg" if "ambientcg" in lib else "texture_polyhaven"
        textures.append({
            "slug": aid,
            "title": item.get("title", aid),
            "author": item.get("author", "AmbientCG" if cat == "texture_ambientcg" else "Poly Haven"),
            "license": CC0_LICENSE,
            "licenseUrl": CC0_LICENSE_URL,
            "sourceUrl": item["url"],
            "sourceLibrary": "ambientcg" if cat == "texture_ambientcg" else "polyhaven",
            "category": cat,
            "usedByMaps": w12_maps,
            "tier": "cc0_core",
        })

    # Stable ordering: core first, then by map count desc, then slug
    ph_models.sort(key=lambda r: (0 if r["tier"] == "cc0_core" else 1, -len(r["usedByMaps"]), r["slug"].lower()))
    in_models.sort(key=lambda r: (-len(r["usedByMaps"]), r["slug"].lower()))
    textures.sort(key=lambda r: (-len(r["usedByMaps"]), r["category"], r["slug"].lower()))
    return ph_models, in_models, textures


# --------------------------------------------------------------------------- Downloaders
def inspect_glb(glb_path: Path) -> dict[str, Any]:
    raw = glb_path.read_bytes()
    if len(raw) < 20:
        raise ValueError(f"Truncated GLB: {glb_path}")
    magic, version, total_len, json_len, json_type = struct.unpack_from("<4sIIII", raw, 0)
    if magic != b"glTF" or version != 2 or json_type != 0x4E4F534A or total_len != len(raw):
        raise ValueError(f"Invalid GLB header at {glb_path}")
    doc = json.loads(raw[20:20 + json_len].decode("utf-8"))
    materials = doc.get("materials", [])
    return {
        "meshes": len(doc.get("meshes", [])),
        "materials": len(materials),
        "hasNormalMap": any("normalTexture" in m for m in materials),
    }


def convert_step_to_glb(step_path: Path, glb_path: Path, *, force: bool = False) -> dict[str, Any]:
    if not glb_path.is_file() or force:
        import cascadio  # type: ignore
        tmp_glb = glb_path.with_name(glb_path.name + ".tmp")
        rc = cascadio.step_to_glb(
            str(step_path),
            str(tmp_glb),
            tol_linear=0.15,
            tol_angular=0.35,
            tol_relative=False,
            merge_primitives=True,
            use_parallel=True,
            include_materials=True,
        )
        if rc != 0 or not tmp_glb.is_file() or tmp_glb.stat().st_size == 0:
            raise RuntimeError(f"cascadio.step_to_glb failed (rc={rc}) for {step_path}")
        tmp_glb.replace(glb_path)
    g_sha, g_md5, g_bytes = hash_file(glb_path)
    return {"path": rel_posix(glb_path), "role": "converted_glb", "bytes": g_bytes, "sha256": g_sha, "md5": g_md5}


def download_polyhaven_model(item: dict[str, Any], *, force: bool = False) -> dict[str, Any]:
    slug = item["slug"]
    raw_dir = RAW_ROOT / "polyhaven-models" / slug
    meta = http_fetch_json(f"https://api.polyhaven.com/files/{slug}")
    gltf_section = meta.get("gltf") or {}
    if not gltf_section:
        return {**item, "key": f"polyhaven:{slug}", "status": "skipped_no_gltf", "notes": ["Poly Haven asset has no glTF package (multi-asset blend/fbx library)"]}

    level = "2k" if "2k" in gltf_section else next(iter(gltf_section.keys()))
    gltf_entry = gltf_section[level]["gltf"]
    gltf_filename = Path(urlsplit(gltf_entry["url"]).path).name
    downloads: list[tuple[str, str, str, str | None, int | None]] = [
        (gltf_filename, "gltf", gltf_entry["url"], gltf_entry.get("md5"), gltf_entry.get("size")),
    ]
    include_map: dict[str, dict[str, Any]] = gltf_entry.get("include", {})
    has_nor_gl = False
    has_nor_dx = False
    for rel_name, info in sorted(include_map.items()):
        low = rel_name.lower()
        if "nor_gl" in low:
            has_nor_gl = True
        elif "nor_dx" in low:
            has_nor_dx = True
        role = "bin" if low.endswith(".bin") else "texture"
        downloads.append((rel_name, role, info["url"], info.get("md5"), info.get("size")))

    # Companion 2K PNG alpha / opacity maps (leaves, twig, glass, sails, etc.)
    seen_rel = {d[0] for d in downloads}
    for api_key, val in sorted(meta.items()):
        low_key = api_key.lower()
        if not isinstance(val, dict) or not ("alpha" in low_key or "opacity" in low_key):
            continue
        res_block = val.get(level) or val.get("2k") or val.get("1k")
        if not isinstance(res_block, dict):
            continue
        fmt = "png" if "png" in res_block else ("jpg" if "jpg" in res_block else None)
        if not fmt:
            continue
        entry = res_block[fmt]
        fname = Path(urlsplit(entry["url"]).path).name
        rel_name = f"textures/{fname}"
        if rel_name not in seen_rel:
            seen_rel.add(rel_name)
            downloads.append((rel_name, "companion_alpha", entry["url"], entry.get("md5"), entry.get("size")))

    files_meta: list[dict[str, Any]] = []
    primary_meta: dict[str, Any] | None = None
    companion_alpha_paths: list[str] = []
    for rel_name, role, url, exp_md5, exp_size in downloads:
        host = (urlsplit(url).hostname or "").lower()
        if host not in ALLOWED_HOSTS_POLYHAVEN:
            raise ValueError(f"Blocked non-PolyHaven host for {slug}: {url}")
        dest = (raw_dir / rel_name).resolve()
        if not dest.is_relative_to(raw_dir.resolve()):
            raise ValueError(f"Unsafe path {rel_name}")
        rec = download_file(url, dest, expected_md5=exp_md5, expected_size=exp_size, force=force)
        ent_out = {"path": rec["path"], "role": role, "url": url, "bytes": rec["bytes"], "sha256": rec["sha256"]}
        files_meta.append(ent_out)
        if role == "gltf":
            primary_meta = ent_out
        elif role == "companion_alpha":
            companion_alpha_paths.append(rec["path"])

    assert primary_meta is not None
    return {
        **item,
        "key": f"polyhaven:{slug}",
        "downloadUrl": primary_meta["url"],
        "resolution": level,
        "rawLocalPath": primary_meta["path"],
        "rawDir": rel_posix(raw_dir),
        "totalBytes": sum(f["bytes"] for f in files_meta),
        "normalConvention": "gl" if has_nor_gl else ("dx" if has_nor_dx else "gl"),
        "companionAlphaMaps": companion_alpha_paths,
        "status": "downloaded",
    }


def download_innerscene_model(item: dict[str, Any], *, force: bool = False) -> dict[str, Any]:
    slug = item["slug"]
    raw_dir = RAW_ROOT / "innerscene-models" / slug
    raw_dir.mkdir(parents=True, exist_ok=True)
    dl_url = f"https://www.innerscene.com/api/library/{slug}/download"
    probe_glb = raw_dir / f"{slug}.glb"
    probe_step = raw_dir / f"{slug}.step"

    if not force and probe_glb.is_file():
        glb_sha, _, glb_bytes = hash_file(probe_glb)
        stats = inspect_glb(probe_glb)
        src_fmt = "step_converted_to_glb" if probe_step.is_file() else "glb"
        return {
            **item,
            "key": f"innerscene:{slug}",
            "downloadUrl": dl_url,
            "sourceFormat": src_fmt,
            "rawLocalPath": rel_posix(probe_glb),
            "rawDir": rel_posix(raw_dir),
            "totalBytes": glb_bytes,
            "normalConvention": "gl" if stats["hasNormalMap"] else "none",
            "companionAlphaMaps": [],
            "status": "downloaded",
        }

    staging = raw_dir / f"{slug}.download"
    rec = download_file(dl_url, staging, force=True)
    with staging.open("rb") as fh:
        head = fh.read(16)
    if head.startswith(b"glTF"):
        staging.replace(probe_glb)
        stats = inspect_glb(probe_glb)
        src_fmt = "glb"
        tot_b = rec["bytes"]
    elif head.startswith(b"ISO-10303-21"):
        staging.replace(probe_step)
        glb_rec = convert_step_to_glb(probe_step, probe_glb, force=True)
        stats = inspect_glb(probe_glb)
        src_fmt = "step_converted_to_glb"
        tot_b = rec["bytes"] + glb_rec["bytes"]
    else:
        staging.unlink(missing_ok=True)
        raise RuntimeError(f"Unsupported Innerscene payload for {slug}: magic={head!r}")

    return {
        **item,
        "key": f"innerscene:{slug}",
        "downloadUrl": dl_url,
        "sourceFormat": src_fmt,
        "rawLocalPath": rel_posix(probe_glb),
        "rawDir": rel_posix(raw_dir),
        "totalBytes": tot_b,
        "normalConvention": "gl" if stats["hasNormalMap"] else "none",
        "companionAlphaMaps": [],
        "status": "downloaded",
    }


def download_and_normalize_texture(item: dict[str, Any], *, force: bool = False) -> dict[str, Any]:
    slug = item["slug"]
    cat = item["category"]
    tex_dir = OUT_ROOT / "textures" / slug
    prefix = f"T_W12_{slug}"
    bc_out_p = tex_dir / f"{prefix}_BC.png"
    n_out_p = tex_dir / f"{prefix}_N.png"
    orm_out_p = tex_dir / f"{prefix}_ORM.png"

    # Download raw
    maps: dict[str, Path] = {}
    normal_conv = "none"
    dl_url = item["sourceUrl"]

    if cat == "texture_ambientcg":
        raw_dir = RAW_ROOT / "textures-ambientcg" / slug
        zip_name = f"{slug}_2K-JPG.zip"
        zip_path = raw_dir / zip_name
        dl_url = f"https://ambientcg.com/get?file={zip_name}"
        download_file(dl_url, zip_path, force=force)
        extracted_dir = raw_dir / "extracted"
        extracted_dir.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(zip_path, "r") as zf:
            bad = zf.testzip()
            if bad is not None:
                raise RuntimeError(f"Corrupt ZIP entry {bad} in {zip_path}")
            for member in sorted(zf.namelist()):
                if member.endswith("/"):
                    continue
                base = Path(member).name
                matched_role = None
                for pattern, role in AMBIENTCG_MAP_PATTERNS:
                    if pattern in base and base.lower().endswith((".jpg", ".jpeg", ".png")):
                        matched_role = role
                        break
                if matched_role is None:
                    continue
                out_p = (extracted_dir / base).resolve()
                if not out_p.is_relative_to(extracted_dir.resolve()):
                    raise ValueError(f"Unsafe ZIP member {member}")
                if force or not out_p.is_file():
                    out_p.write_bytes(zf.read(member))
                maps[matched_role] = out_p
        if "normal_dx" in maps:
            normal_conv = "dx"
        elif "normal_gl" in maps:
            normal_conv = "gl"
    else:
        raw_dir = RAW_ROOT / "textures-polyhaven" / slug
        meta = http_fetch_json(f"https://api.polyhaven.com/files/{slug}")
        for api_key, role in POLYHAVEN_TEX_MAP_KEYS:
            block = meta.get(api_key)
            if not isinstance(block, dict):
                continue
            res_block = block.get("2k") or block.get("1k")
            if not isinstance(res_block, dict):
                continue
            fmt = "png" if "png" in res_block else ("jpg" if "jpg" in res_block else None)
            if not fmt:
                continue
            entry = res_block[fmt]
            url = entry["url"]
            if (urlsplit(url).hostname or "").lower() not in ALLOWED_HOSTS_POLYHAVEN:
                raise ValueError(f"Blocked non-PolyHaven host for {slug}: {url}")
            fname = Path(urlsplit(url).path).name
            dest = raw_dir / fname
            download_file(url, dest, expected_md5=entry.get("md5"), expected_size=entry.get("size"), force=force)
            if role not in maps:
                maps[role] = dest
            if api_key == "nor_dx":
                maps["normal_dx"] = dest
                normal_conv = "dx"
            if role == "color":
                dl_url = url
        if normal_conv == "none" and isinstance(meta.get("nor_gl"), dict):
            res_block = meta["nor_gl"].get("2k") or meta["nor_gl"].get("1k")
            if isinstance(res_block, dict):
                fmt = "png" if "png" in res_block else ("jpg" if "jpg" in res_block else None)
                if fmt:
                    entry = res_block[fmt]
                    url = entry["url"]
                    fname = Path(urlsplit(url).path).name
                    dest = raw_dir / fname
                    download_file(url, dest, expected_md5=entry.get("md5"), expected_size=entry.get("size"), force=force)
                    maps["normal_gl"] = dest
                    normal_conv = "gl"

    if "color" not in maps:
        raise RuntimeError(f"Texture {slug} missing color map (found {sorted(maps.keys())})")

    # Skip re-encoding if already normalized and not force
    if not force and bc_out_p.is_file() and n_out_p.is_file() and orm_out_p.is_file():
        n_check = np.asarray(Image.open(n_out_p).convert("RGB"), dtype=np.float32)
        blue_mean = round(float(n_check[..., 2].mean()), 2)
        bc_im = Image.open(bc_out_p)
        bc_ch = 4 if bc_im.mode == "RGBA" else 3
        normal_flipped = normal_conv == "gl"
        return {
            **item,
            "key": f"{item['sourceLibrary']}_texture:{slug}",
            "downloadUrl": dl_url,
            "fbxPath": None,
            "texturesNormalized": [
                {"slot": "surface", "kind": "BC", "path": rel_posix(bc_out_p), "width": TARGET_TEX_SIZE, "height": TARGET_TEX_SIZE, "channels": bc_ch, "colorspace": "sRGB", "sha256": sha256_file(bc_out_p), "bytes": bc_out_p.stat().st_size},
                {"slot": "surface", "kind": "N", "path": rel_posix(n_out_p), "width": TARGET_TEX_SIZE, "height": TARGET_TEX_SIZE, "channels": 3, "colorspace": "Linear", "normalBlueMean": blue_mean, "normalFlipped": normal_flipped, "sha256": sha256_file(n_out_p), "bytes": n_out_p.stat().st_size},
                {"slot": "surface", "kind": "ORM", "path": rel_posix(orm_out_p), "width": TARGET_TEX_SIZE, "height": TARGET_TEX_SIZE, "channels": 3, "colorspace": "Linear", "sha256": sha256_file(orm_out_p), "bytes": orm_out_p.stat().st_size},
            ],
            "normalFlipped": normal_flipped,
            "normalBlueMean": blue_mean,
            "hasOpacity": bc_ch == 4,
            "status": "ok",
            "notes": ["cached"],
        }

    # Normalize BC (2K sRGB, RGBA if opacity/mask)
    bc_pil = load_pil_image(maps["color"])
    op_src = maps.get("opacity") or maps.get("mask")
    if op_src is not None:
        bc_rgb = resize_float_array(pil_to_rgb01(bc_pil), TARGET_TEX_SIZE, is_srgb=True)
        op_g = resize_float_array(pil_to_gray01(load_pil_image(op_src)), TARGET_TEX_SIZE)
        bc_arr = np.concatenate([bc_rgb, op_g[..., None]], axis=-1)
    elif bc_pil.mode in ("RGBA", "LA"):
        bc_rgba = pil_to_rgba01(bc_pil)
        if float(bc_rgba[..., 3].min()) < 0.995:
            bc_arr = resize_float_array(bc_rgba, TARGET_TEX_SIZE, is_srgb=True)
        else:
            bc_arr = resize_float_array(bc_rgba[..., :3], TARGET_TEX_SIZE, is_srgb=True)
    else:
        bc_arr = resize_float_array(pil_to_rgb01(bc_pil), TARGET_TEX_SIZE, is_srgb=True)

    # Normalize Normal (2K Linear DirectX)
    if "normal_dx" in maps:
        n_arr, blue_mean = process_normal_to_dx(pil_to_rgb01(load_pil_image(maps["normal_dx"])), flip_green=False)
        normal_flipped = False
        n_kind = "dx_native"
    elif "normal_gl" in maps:
        n_arr, blue_mean = process_normal_to_dx(pil_to_rgb01(load_pil_image(maps["normal_gl"])), flip_green=True)
        normal_flipped = True
        n_kind = "gl_flipped_to_dx"
    else:
        n_arr = np.zeros((TARGET_TEX_SIZE, TARGET_TEX_SIZE, 3), dtype=np.float32)
        n_arr[..., 0] = 0.5
        n_arr[..., 1] = 0.5
        n_arr[..., 2] = 1.0
        blue_mean = 255.0
        normal_flipped = False
        n_kind = "flat_default"

    # Ensure healthy B-channel (>240) if steep scanned normal dipped slightly
    for _ in range(4):
        if blue_mean > 241.0:
            break
        n_vec = n_arr * 2.0 - 1.0
        n_vec[..., 0] *= 0.80
        n_vec[..., 1] *= 0.80
        n_vec[..., 2] = np.sqrt(np.clip(1.0 - n_vec[..., 0] ** 2 - n_vec[..., 1] ** 2, 0.04, 1.0))
        n_arr = np.clip(n_vec * 0.5 + 0.5, 0.0, 1.0)
        blue_mean = round(float(n_arr[..., 2].mean() * 255.0), 2)

    # Normalize ORM (2K Linear: R=AO, G=Roughness, B=Metallic)
    arm_rgb = resize_float_array(pil_to_rgb01(load_pil_image(maps["arm"])), TARGET_TEX_SIZE) if "arm" in maps else None
    ao_ch = (
        resize_float_array(pil_to_gray01(load_pil_image(maps["ao"])), TARGET_TEX_SIZE)
        if "ao" in maps
        else (arm_rgb[..., 0] if arm_rgb is not None else np.ones((TARGET_TEX_SIZE, TARGET_TEX_SIZE), dtype=np.float32))
    )
    rough_ch = (
        resize_float_array(pil_to_gray01(load_pil_image(maps["roughness"])), TARGET_TEX_SIZE)
        if "roughness" in maps
        else (arm_rgb[..., 1] if arm_rgb is not None else np.full((TARGET_TEX_SIZE, TARGET_TEX_SIZE), 0.75, dtype=np.float32))
    )
    metal_ch = (
        resize_float_array(pil_to_gray01(load_pil_image(maps["metalness"])), TARGET_TEX_SIZE)
        if "metalness" in maps
        else (arm_rgb[..., 2] if arm_rgb is not None else np.zeros((TARGET_TEX_SIZE, TARGET_TEX_SIZE), dtype=np.float32))
    )
    orm_arr = np.stack([ao_ch, rough_ch, metal_ch], axis=-1)

    bc_info = save_rgb_png(bc_arr, bc_out_p, linear=False)
    n_info = save_rgb_png(n_arr, n_out_p, linear=True)
    n_info["normalBlueMean"] = blue_mean
    n_info["normalSourceKind"] = n_kind
    n_info["normalFlipped"] = normal_flipped
    orm_info = save_rgb_png(orm_arr, orm_out_p, linear=True)

    return {
        **item,
        "key": f"{item['sourceLibrary']}_texture:{slug}",
        "downloadUrl": dl_url,
        "fbxPath": None,
        "texturesNormalized": [
            {"slot": "surface", "kind": "BC", **bc_info},
            {"slot": "surface", "kind": "N", **n_info},
            {"slot": "surface", "kind": "ORM", **orm_info},
        ],
        "normalFlipped": normal_flipped,
        "normalSourceKind": n_kind,
        "normalBlueMean": blue_mean,
        "hasOpacity": bc_arr.shape[2] == 4,
        "status": "ok",
        "notes": [],
    }


# --------------------------------------------------------------------------- Contact sheets (PIL)
def load_font(size: int):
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
    cols: int = 6,
    tile_w: int = 380,
    tile_h: int = 380,
) -> dict[str, Any]:
    rows = math.ceil(len(records) / cols)
    pad = 14
    header_h = 60
    footer_h = 58
    cell_w = tile_w
    cell_h = tile_h + footer_h
    sheet_w = pad + cols * (cell_w + pad)
    sheet_h = header_h + pad + rows * (cell_h + pad)

    canvas = Image.new("RGB", (sheet_w, sheet_h), (18, 21, 27))
    draw = ImageDraw.Draw(canvas)
    f_header = load_font(24)
    f_title = load_font(15)
    f_meta = load_font(13)

    draw.rectangle((0, 0, sheet_w, header_h), fill=(26, 31, 40))
    draw.text((pad, 17), f"{title} ({len(records)} assets | UM_FBX_v1 1.0x m | DirectX 2K PBR)", fill=(236, 240, 246), font=f_header)

    for idx, rec in enumerate(records):
        r_idx = idx // cols
        c_idx = idx % cols
        x0 = pad + c_idx * (cell_w + pad)
        y0 = header_h + pad + r_idx * (cell_h + pad)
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

        fy = y0 + tile_h + 5
        slug = str(rec.get("fbxName") or rec["slug"])
        label = slug if len(slug) <= 34 else slug[:31] + "..."
        draw.text((x0 + 7, fy), f"#{idx + 1:02d} {label}", fill=(242, 245, 250), font=f_title)
        tris_a = rec.get("trisAfter")
        tris_txt = f"{tris_a:,}t" if tris_a is not None else "n/a"
        dims = rec.get("boundsM")
        dims_txt = f"{dims[0]:.2f}x{dims[1]:.2f}x{dims[2]:.2f}m" if dims else "n/a"
        mats_n = rec.get("materialSlots", 0)
        draw.text((x0 + 7, fy + 24), f"{tris_txt} | {dims_txt} | M:{mats_n}", fill=(166, 184, 206), font=f_meta)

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


def compose_texture_contact_sheet(records: list[dict[str, Any]], out_path: Path, cols: int = 6, tile_w: int = 360, tile_h: int = 240) -> dict[str, Any]:
    rows = math.ceil(len(records) / cols)
    pad = 12
    header_h = 58
    footer_h = 50
    cell_w = tile_w
    cell_h = tile_h + footer_h
    sheet_w = pad + cols * (cell_w + pad)
    sheet_h = header_h + pad + rows * (cell_h + pad)

    canvas = Image.new("RGB", (sheet_w, sheet_h), (18, 21, 27))
    draw = ImageDraw.Draw(canvas)
    f_header = load_font(22)
    f_title = load_font(14)
    f_meta = load_font(12)

    draw.rectangle((0, 0, sheet_w, header_h), fill=(26, 31, 40))
    draw.text((pad, 17), f"Wave 1/2 CC0 2K PBR Textures ({len(records)} sets | Left: BC, Top-R: N DX, Bot-R: ORM)", fill=(236, 240, 246), font=f_header)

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
        bc_p = by_kind.get("BC")
        if bc_p and bc_p.is_file():
            canvas.paste(Image.open(bc_p).convert("RGB").resize((bc_w, tile_h), Image.Resampling.LANCZOS), (x0, y0))
        n_p = by_kind.get("N")
        if n_p and n_p.is_file():
            canvas.paste(Image.open(n_p).convert("RGB").resize((side_w, side_h), Image.Resampling.LANCZOS), (x0 + bc_w, y0))
        orm_p = by_kind.get("ORM")
        if orm_p and orm_p.is_file():
            canvas.paste(Image.open(orm_p).convert("RGB").resize((side_w, tile_h - side_h), Image.Resampling.LANCZOS), (x0 + bc_w, y0 + side_h))

        fy = y0 + tile_h + 4
        tag = "ACG" if rec.get("sourceLibrary") == "ambientcg" else "PH"
        slug = str(rec["slug"])[:26]
        draw.text((x0 + 6, fy), f"#{idx + 1:03d} {slug} [{tag}]", fill=(242, 245, 250), font=f_title)
        b_mean = rec.get("normalBlueMean", 0.0)
        n_tag = "GL->DX" if rec.get("normalFlipped") else "DX"
        draw.text((x0 + 6, fy + 22), f"2048px | {n_tag} B={b_mean:.0f} | maps={len(rec.get('usedByMaps', []))}", fill=(166, 184, 206), font=f_meta)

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


# --------------------------------------------------------------------------- Blender worker
def run_blender_worker_main(argv: list[str]) -> int:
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
    sm_name = f"SM_W12_{pascal}"
    tex_prefix = f"T_W12_{pascal}"
    model_dir = out_root / "models" / slug
    thumb_dir = out_root / "previews" / "thumbs"
    model_dir.mkdir(parents=True, exist_ok=True)
    thumb_dir.mkdir(parents=True, exist_ok=True)

    raw_path = resolve_repo_path(item.get("rawLocalPath"))
    if not raw_path or not raw_path.exists():
        raise FileNotFoundError(f"Raw model missing for {slug}: {raw_path}")
    gltf_path = raw_path
    tmp_img_dir = Path(job["tmp_img_dir"])
    tmp_img_dir.mkdir(parents=True, exist_ok=True)

    def parse_gltf_doc(path: Path) -> tuple[dict[str, Any], bytes | None]:
        raw = path.read_bytes()
        if path.suffix.lower() == ".glb":
            magic, _ver, _tot = struct.unpack_from("<4sII", raw, 0)
            if magic != b"glTF":
                raise RuntimeError(f"Invalid GLB magic in {path}")
            jlen, jtype = struct.unpack_from("<II", raw, 12)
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
        if not img_path.is_file():
            return None
        bimg = bpy.data.images.load(str(img_path), check_existing=False)
        bimg.colorspace_settings.name = "sRGB" if is_srgb else "Non-Color"
        w, h = bimg.size[0], bimg.size[1]
        if w <= 0 or h <= 0:
            bpy.data.images.remove(bimg)
            return None
        if w == h and w > target_size and w % target_size == 0:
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

    sidecar_alphas: list[Path] = []
    for p_str in item.get("companionAlphaMaps") or []:
        p = resolve_repo_path(p_str)
        if p and p.is_file() and p not in sidecar_alphas:
            sidecar_alphas.append(p)
    if (gltf_path.parent / "textures").is_dir():
        for p in sorted(list((gltf_path.parent / "textures").glob("*alpha*")) + list((gltf_path.parent / "textures").glob("*opacity*"))):
            if p.is_file() and p not in sidecar_alphas:
                sidecar_alphas.append(p)

    gltf_mats = gltf_doc.get("materials") or []
    gltf_mat_by_name: dict[str, tuple[int, dict[str, Any]]] = {}
    for mi, mdef in enumerate(gltf_mats):
        gltf_mat_by_name[mdef.get("name") or f"Material_{mi}"] = (mi, mdef)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    bpy.ops.import_scene.gltf(filepath=str(gltf_path))

    all_meshes = [o for o in scene.objects if o.type == "MESH" and len(o.data.polygons) > 0]
    if not all_meshes:
        raise RuntimeError(f"{slug}: glTF import yielded 0 meshes")

    notes: list[str] = []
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
        chosen = entries[0][1]
        lod0_tris = SPC["triangles"](entries[0][1])
        if len(entries) > 1 and lod0_tris > budget_cap * 2:
            for _li, cand in entries[1:]:
                ct = SPC["triangles"](cand)
                if 500 <= ct <= budget_cap:
                    chosen = cand
                    notes.append(f"Selected {cand.name} ({ct} tris) over LOD0 ({lod0_tris} tris)")
                    break
        kept_meshes.append(chosen)

    def ensure_uvmap(me) -> None:
        if len(me.uv_layers) == 0:
            me.uv_layers.new(name="UVMap")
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
            notes.append(f"Box-projected UVMap for {me.name}")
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

    def detect_clean_sprig_uv(alpha_path: Path | None) -> tuple[float, float, float, float]:
        """Auto-detect the largest dense foreground sprig bounding box on a twig/needle alpha texture."""
        if not alpha_path or not alpha_path.is_file():
            return (0.04, 0.96, 0.04, 0.96)
        arr = load_bpy_image_rgba01(alpha_path, 512, is_srgb=False)
        if arr is None:
            return (0.04, 0.96, 0.04, 0.96)
        mask = arr[..., 0] > 0.35  # row 0 = bottom (V=0), row 511 = top (V=1)
        if not mask.any():
            return (0.04, 0.96, 0.04, 0.96)
        # Find connected components via simple BFS on 128x128 downsampled mask for speed
        small = mask.reshape(128, 4, 128, 4).any(axis=(1, 3))
        visited = np.zeros_like(small, dtype=bool)
        best_area = 0
        best_box = (0, 127, 0, 127)
        for r in range(128):
            for c in range(128):
                if small[r, c] and not visited[r, c]:
                    stack = [(r, c)]
                    visited[r, c] = True
                    r0 = r1 = r
                    c0 = c1 = c
                    area = 0
                    while stack:
                        cr, cc = stack.pop()
                        area += 1
                        if cr < r0: r0 = cr
                        if cr > r1: r1 = cr
                        if cc < c0: c0 = cc
                        if cc > c1: c1 = cc
                        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                            nr, nc = cr + dr, cc + dc
                            if 0 <= nr < 128 and 0 <= nc < 128 and small[nr, nc] and not visited[nr, nc]:
                                visited[nr, nc] = True
                                stack.append((nr, nc))
                    # Prefer a solid medium-large sprig not touching all 4 borders
                    if area > best_area:
                        best_area = area
                        best_box = (c0, c1, r0, r1)
        c0, c1, r0, r1 = best_box
        pad_u = 1.5 / 128.0
        u0 = max(0.0, c0 / 128.0 - pad_u)
        u1 = min(1.0, (c1 + 1) / 128.0 + pad_u)
        v0 = max(0.0, r0 / 128.0 - pad_u)
        v1 = min(1.0, (r1 + 1) / 128.0 + pad_u)
        return (u0, u1, v0, v1)

    def rebuild_dense_conifer_canopy(meshes_list: list[Any], cap: int) -> bool:
        total_raw = sum(SPC["triangles"](o) for o in meshes_list)
        is_deciduous = slug in DECIDUOUS_TREE_SLUGS
        if (slug not in CONIFER_CANOPY_SLUGS and not is_deciduous) or total_raw < 150_000:
            return False

        # Find twig/needle/leaf material slot
        twig_mat = None
        twig_slot_key = None
        for o in meshes_list:
            for m in o.data.materials:
                if m and any(tok in m.name.lower() for tok in ("twig", "needle", "foliage", "leaf", "leaves", "flower", "blossom")):
                    twig_mat = m
                    twig_slot_key = m.name
                    break
            if twig_mat is not None:
                break
        if twig_mat is None:
            return False

        twig_alpha = next((p for p in sidecar_alphas if any(k in p.stem.lower() for k in ("twig", "needle", "leaf", "leaves", "alpha"))), None)
        u0, u1, v0, v1 = detect_clean_sprig_uv(twig_alpha)
        # If deciduous atlas is packed with tiny separated leaves (<12% span), use full lush cluster sheet!
        if is_deciduous and ((u1 - u0) < 0.16 or (v1 - v0) < 0.16):
            u0, u1, v0, v1 = 0.02, 0.98, 0.02, 0.98
        rng = np.random.default_rng(abs(hash(slug)) % (2**32))

        wood_budget = min(16000, int(cap * 0.32))
        foliage_budget = max(12000, cap - wood_budget - 1500)
        canopy_anchors: list[tuple[np.ndarray, np.ndarray, float]] = []

        lo_all, hi_all = SPC["world_bounds"](meshes_list)
        tree_h = max(float(hi_all.z - lo_all.z), 0.5)
        voxel_size = max(0.08, min(0.42, tree_h * (0.036 if is_deciduous else 0.028)))

        twig_counts = []
        wood_counts = []
        for o in meshes_list:
            t_idx = next((i for i, m in enumerate(o.data.materials) if m and m.name == twig_slot_key), None)
            if t_idx is None:
                twig_counts.append((None, 0))
                wood_counts.append(SPC["triangles"](o))
                continue
            mat_arr = np.empty(len(o.data.polygons), dtype=np.int32)
            o.data.polygons.foreach_get("material_index", mat_arr)
            t_cnt = int((mat_arr == t_idx).sum())
            twig_counts.append((t_idx, t_cnt))
            wood_counts.append(max(1, len(o.data.polygons) - t_cnt))
        total_wood = max(1, sum(wood_counts))

        for o, (t_idx, t_cnt), w_tris in zip(meshes_list, twig_counts, wood_counts):
            if t_idx is None or t_cnt == 0:
                continue
            me = o.data
            v_co = np.empty(len(me.vertices) * 3, dtype=np.float32)
            me.vertices.foreach_get("co", v_co)
            v_co = v_co.reshape(-1, 3)
            z_lo, z_hi = float(v_co[:, 2].min()), float(v_co[:, 2].max())
            z_span = max(z_hi - z_lo, 0.3)
            trunk_mask = v_co[:, 2] < (z_lo + z_span * 0.25)
            trunk_xy = v_co[trunk_mask, :2].mean(axis=0) if trunk_mask.any() else v_co[:, :2].mean(axis=0)

            p_mat = np.empty(len(me.polygons), dtype=np.int32)
            me.polygons.foreach_get("material_index", p_mat)
            twig_ids = np.flatnonzero(p_mat == t_idx)
            step = max(1, len(twig_ids) // 120000)
            cand = twig_ids[::step]
            p_ls = np.empty(len(me.polygons), dtype=np.int32)
            me.polygons.foreach_get("loop_start", p_ls)
            l_v = np.empty(len(me.loops), dtype=np.int32)
            me.loops.foreach_get("vertex_index", l_v)
            pts = v_co[l_v[p_ls[cand]]]
            pts = pts[pts[:, 2] > (z_lo + z_span * 0.08)]
            vox = np.floor(pts / voxel_size).astype(np.int32)
            _, uniq_idx = np.unique(vox, axis=0, return_index=True)
            for pt in pts[uniq_idx]:
                rad = np.array([pt[0] - trunk_xy[0], pt[1] - trunk_xy[1], 0.0], dtype=np.float32)
                rlen = float(np.linalg.norm(rad))
                if rlen > 1e-3:
                    out_dir = rad / rlen
                else:
                    ang = float(rng.uniform(0.0, 2.0 * math.pi))
                    out_dir = np.array([math.cos(ang), math.sin(ang), 0.0], dtype=np.float32)
                canopy_anchors.append((pt.copy(), out_dir, float((pt[2] - z_lo) / z_span)))

            bpy.ops.object.select_all(action="DESELECT")
            o.select_set(True)
            bpy.context.view_layer.objects.active = o
            bpy.ops.object.mode_set(mode="EDIT")
            bpy.ops.mesh.select_all(action="DESELECT")
            o.active_material_index = t_idx
            bpy.ops.object.material_slot_select()
            bpy.ops.mesh.delete(type="FACE")
            bpy.ops.mesh.select_all(action="SELECT")
            bpy.ops.mesh.delete_loose(use_verts=True, use_edges=True, use_faces=False)
            bpy.ops.object.mode_set(mode="OBJECT")

            cur_w = SPC["triangles"](o)
            tgt_w = max(2500, int(wood_budget * (w_tris / float(total_wood))))
            if cur_w > tgt_w:
                mod = o.modifiers.new("UM_ConiferWoodDec", "DECIMATE")
                mod.decimate_type = "COLLAPSE"
                mod.ratio = max(0.015, min(0.98, tgt_w / float(cur_w)))
                mod.use_collapse_triangulate = True
                bpy.ops.object.modifier_apply(modifier=mod.name)

        max_clusters = max(800, foliage_budget // 4)
        if len(canopy_anchors) > max_clusters:
            pick = rng.choice(len(canopy_anchors), size=max_clusters, replace=False)
            canopy_anchors = [canopy_anchors[int(i)] for i in sorted(pick)]

        verts_f: list[tuple[float, float, float]] = []
        faces_f: list[tuple[int, int, int, int]] = []
        uvs_f: list[float] = []
        base_len = max(0.24, min(1.35, tree_h * (0.115 if is_deciduous else 0.075)))
        for pt, out_dir, h_frac in canopy_anchors:
            length = float(rng.uniform(0.80, 1.25) * base_len * (1.10 - 0.25 * h_frac))
            width = length * (0.88 if is_deciduous else 0.74)
            yaw_j = float(rng.uniform(-0.45, 0.45))
            cy, sy = math.cos(yaw_j), math.sin(yaw_j)
            fwd = np.array([
                out_dir[0] * cy - out_dir[1] * sy,
                out_dir[0] * sy + out_dir[1] * cy,
                float(rng.uniform(-0.26, 0.20) + (0.28 if h_frac > 0.85 else 0.0)),
            ], dtype=np.float32)
            fwd /= max(float(np.linalg.norm(fwd)), 1e-6)
            side = np.cross(fwd, np.array([0.0, 0.0, 1.0], dtype=np.float32))
            slen = float(np.linalg.norm(side))
            side = (side / slen) if slen > 1e-4 else np.array([1.0, 0.0, 0.0], dtype=np.float32)
            ortho_up = np.cross(side, fwd)
            base_pt = pt - fwd * (length * 0.25)
            tip_pt = base_pt + fwd * length
            for roll_deg in (-38.0, 38.0):
                rr = math.radians(roll_deg + float(rng.uniform(-10.0, 10.0)))
                hw = (side * math.cos(rr) + ortho_up * math.sin(rr)) * (width * 0.5)
                bi = len(verts_f)
                for v in (base_pt - hw, base_pt + hw, tip_pt + hw, tip_pt - hw):
                    verts_f.append((float(v[0]), float(v[1]), float(v[2])))
                faces_f.append((bi, bi + 1, bi + 2, bi + 3))
                uvs_f.extend([u0, v0, u1, v0, u1, v1, u0, v1])

        fol_me = bpy.data.meshes.new("ConiferCanopyCards")
        fol_me.from_pydata(verts_f, [], faces_f)
        fol_me.update()
        uvl = fol_me.uv_layers.new(name="UVMap")
        uvl.data.foreach_set("uv", uvs_f)
        fol_me.uv_layers.active_index = 0
        fol_me.materials.append(twig_mat)
        fol_obj = bpy.data.objects.new("ConiferCanopyCards", fol_me)
        scene.collection.objects.link(fol_obj)
        meshes_list.append(fol_obj)
        notes.append(f"Conifer foliage-preserving LOD: {len(canopy_anchors)} crossed bough clusters ({len(faces_f)*2} tris), UV=({u0:.2f}..{u1:.2f},{v0:.2f}..{v1:.2f})")
        return True

    def rebuild_dense_deciduous_canopy(meshes_list: list[Any], cap: int) -> bool:
        """For dense leaf-card deciduous trees (>150k tris), decimate wood and thin whole leaf-card components without shredding quads."""
        total_raw = sum(SPC["triangles"](o) for o in meshes_list)
        if slug not in DECIDUOUS_TREE_SLUGS or total_raw < 150_000:
            return False

        leaf_slot_names = set()
        for o in meshes_list:
            for m in o.data.materials:
                if m and any(tok in m.name.lower() for tok in ("leaf", "leaves", "foliage", "flower", "blossom")):
                    leaf_slot_names.add(m.name)
        if not leaf_slot_names:
            return False

        rng = np.random.default_rng(abs(hash(slug)) % (2**32))
        wood_budget = int(cap * 0.34)
        leaf_budget = max(12000, cap - wood_budget - 1500)

        # Count leaf vs wood polygons across objects
        total_leaf_tris = 0
        total_wood_tris = 0
        obj_info = []
        for o in meshes_list:
            leaf_idxs = {i for i, m in enumerate(o.data.materials) if m and m.name in leaf_slot_names}
            mat_arr = np.empty(len(o.data.polygons), dtype=np.int32)
            o.data.polygons.foreach_get("material_index", mat_arr)
            n_leaf_p = int(np.isin(mat_arr, list(leaf_idxs)).sum()) if leaf_idxs else 0
            n_wood_p = len(mat_arr) - n_leaf_p
            obj_info.append((o, leaf_idxs, n_leaf_p, n_wood_p))
            total_leaf_tris += n_leaf_p * 2
            total_wood_tris += n_wood_p * 2

        if total_leaf_tris == 0:
            return False

        keep_leaf_frac = min(1.0, leaf_budget / float(max(1, total_leaf_tris)))
        leaf_scale = min(1.30, math.sqrt(1.0 / max(keep_leaf_frac, 0.15)))

        new_meshes: list[Any] = []
        for o, leaf_idxs, n_leaf_p, n_wood_p in obj_info:
            if not leaf_idxs or n_leaf_p == 0:
                cur_t = SPC["triangles"](o)
                tgt = max(1500, int(wood_budget * (max(1, n_wood_p * 2) / float(max(1, total_wood_tris)))))
                if cur_t > tgt:
                    mod = o.modifiers.new("UM_WoodDec", "DECIMATE")
                    mod.decimate_type = "COLLAPSE"
                    mod.ratio = max(0.01, min(0.98, tgt / float(cur_t)))
                    mod.use_collapse_triangulate = True
                    bpy.context.view_layer.objects.active = o
                    bpy.ops.object.modifier_apply(modifier=mod.name)
                new_meshes.append(o)
                continue

            # Split leaf faces into a separate object
            bpy.ops.object.select_all(action="DESELECT")
            o.select_set(True)
            bpy.context.view_layer.objects.active = o
            bpy.ops.object.mode_set(mode="EDIT")
            bpy.ops.mesh.select_all(action="DESELECT")
            for li in leaf_idxs:
                o.active_material_index = li
                bpy.ops.object.material_slot_select()
            bpy.ops.mesh.separate(type="SELECTED")
            bpy.ops.object.mode_set(mode="OBJECT")
            parts = [p for p in bpy.context.selected_objects if p.type == "MESH"]
            leaf_obj = next((p for p in parts if p is not o), None)

            # Decimate wood part `o`
            if len(o.data.polygons) > 0:
                cur_w = SPC["triangles"](o)
                tgt_w = max(2000, int(wood_budget * (max(1, n_wood_p * 2) / float(max(1, total_wood_tris)))))
                if cur_w > tgt_w:
                    bpy.ops.object.select_all(action="DESELECT")
                    o.select_set(True)
                    bpy.context.view_layer.objects.active = o
                    mod = o.modifiers.new("UM_WoodDec", "DECIMATE")
                    mod.decimate_type = "COLLAPSE"
                    mod.ratio = max(0.01, min(0.98, tgt_w / float(cur_w)))
                    mod.use_collapse_triangulate = True
                    bpy.ops.object.modifier_apply(modifier=mod.name)
                new_meshes.append(o)
            else:
                bpy.data.objects.remove(o, do_unlink=True)

            # Thin leaf cards by connected components in bmesh (keeps intact quads!)
            if leaf_obj is not None and len(leaf_obj.data.polygons) > 0:
                bm = bmesh.new()
                bm.from_mesh(leaf_obj.data)
                bm.faces.ensure_lookup_table()
                bm.faces.index_update()
                visited = np.zeros(len(bm.faces), dtype=bool)
                del_faces = []
                for f in bm.faces:
                    if visited[f.index]:
                        continue
                    comp = []
                    stack = [f]
                    visited[f.index] = True
                    while stack:
                        cur = stack.pop()
                        comp.append(cur)
                        for e in cur.edges:
                            for nf in e.link_faces:
                                if not visited[nf.index]:
                                    visited[nf.index] = True
                                    stack.append(nf)
                    if float(rng.random()) > keep_leaf_frac:
                        del_faces.extend(comp)
                    elif leaf_scale > 1.02:
                        # Gently enlarge surviving card around its centroid to maintain lush canopy density
                        cverts = list({v for cf in comp for v in cf.verts})
                        ctr = sum((v.co for v in cverts), Vector((0.0, 0.0, 0.0))) / float(len(cverts))
                        for v in cverts:
                            v.co = ctr + (v.co - ctr) * leaf_scale
                if del_faces:
                    bmesh.ops.delete(bm, geom=del_faces, context="FACES")
                loose = [v for v in bm.verts if not v.link_faces]
                if loose:
                    bmesh.ops.delete(bm, geom=loose, context="VERTS")
                bm.to_mesh(leaf_obj.data)
                bm.free()
                leaf_obj.data.update()
                new_meshes.append(leaf_obj)

        meshes_list[:] = new_meshes
        notes.append(f"Deciduous leaf-card thinning: keep={keep_leaf_frac:.2f}, card_scale={leaf_scale:.2f}x -> {sum(SPC['triangles'](m) for m in meshes_list)} tris")
        return True

    tris_before = sum(SPC["triangles"](o) for o in kept_meshes)
    decimated = False
    if tris_before > 150_000 and tris_before > budget_cap:
        decimated = True
        handled = rebuild_dense_conifer_canopy(kept_meshes, budget_cap) or rebuild_dense_deciduous_canopy(kept_meshes, budget_cap)
        if not handled:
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
                    mod = o.modifiers.new(f"UM_PreDec_{attempt}", "DECIMATE")
                    mod.decimate_type = "COLLAPSE"
                    mod.ratio = max(0.002, min(0.98, target_o / float(cur_o)))
                    mod.use_collapse_triangulate = True
                    bpy.context.view_layer.objects.active = o
                    bpy.ops.object.modifier_apply(modifier=mod.name)
                    if SPC["triangles"](o) >= cur_o:
                        break
            notes.append(f"Pre-decimated dense source: {tris_before} -> {sum(SPC['triangles'](o) for o in kept_meshes)} tris")

    bpy.ops.object.select_all(action="DESELECT")
    for o in kept_meshes:
        o.select_set(True)
    obj = kept_meshes[0]
    bpy.context.view_layer.objects.active = obj
    if len(kept_meshes) > 1:
        bpy.ops.object.join()

    if slug in PRE_ROTATE_X_DEG:
        deg = PRE_ROTATE_X_DEG[slug]
        obj.data.transform(Matrix.Rotation(math.radians(deg), 4, "X"))
        obj.data.update()
        notes.append(f"Applied orientation fix {deg:+.1f} deg X")

    obj.name = sm_name
    obj.data.name = sm_name
    obj.data.uv_layers[0].name = "UVMap"
    obj.data.uv_layers.active_index = 0

    # Clean loose/degenerate geometry + inverted closed shells
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    loose = [v for v in bm.verts if not v.link_faces]
    if loose:
        bmesh.ops.delete(bm, geom=loose, context="VERTS")
    wire = [e for e in bm.edges if not e.link_faces]
    if wire:
        bmesh.ops.delete(bm, geom=wire, context="EDGES")
    degen = [f for f in bm.faces if f.calc_area() < 1e-12]
    if degen:
        bmesh.ops.delete(bm, geom=degen, context="FACES_ONLY")
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()

    if SPC["triangles"](obj) > budget_cap:
        decimated = True
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
        bm.to_mesh(obj.data)
        bm.free()
        obj.data.update()
        for attempt in range(3):
            cur_tris = SPC["triangles"](obj)
            if cur_tris <= budget_cap:
                break
            mod = obj.modifiers.new(f"UM_BudgetDec_{attempt}", "DECIMATE")
            mod.decimate_type = "COLLAPSE"
            mod.ratio = max(0.005, min(0.98, (budget_cap * 0.96) / float(cur_tris)))
            mod.use_collapse_triangulate = True
            bpy.context.view_layer.objects.active = obj
            bpy.ops.object.modifier_apply(modifier=mod.name)
            if SPC["triangles"](obj) >= cur_tris:
                break
        notes.append(f"Decimated {tris_before} -> {SPC['triangles'](obj)} tris (cap {budget_cap})")

    tris_after = SPC["triangles"](obj)

    if len(obj.data.materials) == 0:
        fallback_mat = bpy.data.materials.new(f"M_W12_{pascal}")
        fallback_mat.use_nodes = True
        obj.data.materials.append(fallback_mat)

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

    # Base-center pivot (X=mid, Y=mid, minZ=0.0) in meters
    lo, hi = SPC["world_bounds"]([obj])
    pivot = Vector(((lo.x + hi.x) * 0.5, (lo.y + hi.y) * 0.5, lo.z))
    obj.data.transform(Matrix.Translation(-pivot))
    obj.data.update()
    lo, hi = SPC["world_bounds"]([obj])
    dims = hi - lo
    bounds_m = [round(float(dims.x), 4), round(float(dims.y), 4), round(float(dims.z), 4)]
    bounds_uu = [round(float(dims.x) * 100.0, 2), round(float(dims.y) * 100.0, 2), round(float(dims.z) * 100.0, 2)]
    pivot_min_z = round(float(lo.z), 6)

    # Extract & normalize PBR textures per slot
    textures_normalized: list[dict[str, Any]] = []
    any_normal_flipped = False
    new_materials: list[Any] = []
    n_slots = len(obj.data.materials)

    def find_gltf_mat_def(mat_obj, slot_idx: int) -> dict[str, Any]:
        if mat_obj is None:
            return gltf_mats[slot_idx] if slot_idx < len(gltf_mats) else {}
        if mat_obj.name in gltf_mat_by_name:
            return gltf_mat_by_name[mat_obj.name][1]
        base = re.sub(r"\.\d{3}$", "", mat_obj.name)
        if base in gltf_mat_by_name:
            return gltf_mat_by_name[base][1]
        return gltf_mats[slot_idx] if slot_idx < len(gltf_mats) else {}

    def blender_image_fallback_rgba01(mat_obj, input_name: str, target_size: int) -> np.ndarray | None:
        if mat_obj is None or not mat_obj.use_nodes:
            return None
        bsdf = next((n for n in mat_obj.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if bsdf is None or input_name not in bsdf.inputs:
            return None
        visited_n = set()
        stack = [lk.from_node for lk in bsdf.inputs[input_name].links]
        while stack:
            node = stack.pop()
            if node in visited_n:
                continue
            visited_n.add(node)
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
        mat_name = f"M_W12_{pascal}" if n_slots == 1 else f"M_W12_{pascal}_{slot_idx:02d}_{slot_tag}"
        tex_base = tex_prefix if n_slots == 1 else f"{tex_prefix}_{slot_idx:02d}_{slot_tag}"

        bc_slot = get_tex_slot(pbr.get("baseColorTexture"))
        mr_slot = get_tex_slot(pbr.get("metallicRoughnessTexture"))
        n_slot = get_tex_slot(mdef.get("normalTexture"))
        ao_slot = get_tex_slot(mdef.get("occlusionTexture"))
        emissive_slot = get_tex_slot(mdef.get("emissiveTexture"))
        emissive_factor = [float(v) for v in mdef.get("emissiveFactor", [0.0, 0.0, 0.0])]
        bc_factor = [float(v) for v in pbr.get("baseColorFactor", [1.0, 1.0, 1.0, 1.0])]

        if "roughnessFactor" not in pbr and "metallicFactor" not in pbr and mr_slot is None and bc_slot is None:
            rough_factor = 0.48
            metal_factor = 0.0
        else:
            rough_factor = float(pbr.get("roughnessFactor", 1.0))
            metal_factor = float(pbr.get("metallicFactor", 1.0))
        alpha_mode = str(mdef.get("alphaMode", "OPAQUE")).upper()
        alpha_cutoff = float(mdef.get("alphaCutoff", 0.5))
        is_emissive_flame = (emissive_slot is not None and alpha_mode == "BLEND") or ("flame" in orig_name.lower())

        def load_slot_rgba(slot_info: dict[str, Any] | None, is_srgb: bool) -> np.ndarray | None:
            if not slot_info:
                return None
            rec_img = extracted_img_files.get(slot_info["source_index"])
            return load_bpy_image_rgba01(rec_img[0], TARGET_TEX_SIZE, is_srgb=is_srgb) if rec_img else None

        bc_arr_in = load_slot_rgba(bc_slot, is_srgb=True)
        mr_arr_in = load_slot_rgba(mr_slot, is_srgb=False)
        n_arr_in = load_slot_rgba(n_slot, is_srgb=False)
        ao_arr_in = load_slot_rgba(ao_slot, is_srgb=False)
        if bc_arr_in is None and emissive_slot is not None:
            bc_arr_in = load_slot_rgba(emissive_slot, is_srgb=True)
        if bc_arr_in is None and bc_slot is not None:
            bc_arr_in = blender_image_fallback_rgba01(orig_mat, "Base Color", TARGET_TEX_SIZE)
        if mr_arr_in is None and mr_slot is not None:
            mr_arr_in = blender_image_fallback_rgba01(orig_mat, "Roughness", TARGET_TEX_SIZE)
        if n_arr_in is None and n_slot is not None:
            n_arr_in = blender_image_fallback_rgba01(orig_mat, "Normal", TARGET_TEX_SIZE)

        alpha_ch: np.ndarray | None = None
        if alpha_mode in ("MASK", "BLEND") and bc_arr_in is not None and float(bc_arr_in[..., 3].min()) < 0.99:
            alpha_ch = np.clip(bc_arr_in[..., 3], 0.0, 1.0)
        if alpha_ch is None and sidecar_alphas:
            slot_low = orig_name.lower()
            slug_low = slug.lower()
            matched_alpha: Path | None = None
            if n_slots == 1:
                matched_alpha = sidecar_alphas[0]
            else:
                slot_tokens = [t for t in re.split(r"[^a-z0-9]+", slot_low) if t and t not in slug_low.split("_")]
                for cand in sidecar_alphas:
                    cname = cand.stem.lower()
                    if any(tok in cname for tok in slot_tokens if len(tok) >= 3):
                        matched_alpha = cand
                        break
                if matched_alpha is None and alpha_mode in ("MASK", "BLEND"):
                    matched_alpha = sidecar_alphas[0]
            if matched_alpha is not None:
                is_mask_alpha = any(k in matched_alpha.stem.lower() for k in ("alpha", "leaf", "leaves", "twig", "sail"))
                if is_mask_alpha or alpha_mode in ("MASK", "BLEND"):
                    a_loaded = load_bpy_image_rgba01(matched_alpha, TARGET_TEX_SIZE, is_srgb=False)
                    if a_loaded is not None:
                        alpha_ch = np.clip(a_loaded[..., 0], 0.0, 1.0)
                        if alpha_mode == "OPAQUE" and is_mask_alpha:
                            alpha_mode = "MASK"
                            alpha_cutoff = 0.46

        has_any_tex = any(x is not None for x in (bc_arr_in, mr_arr_in, n_arr_in, ao_arr_in, alpha_ch))
        should_emit_pngs = has_any_tex or (slot_idx == 0 and not any(
            get_tex_slot((find_gltf_mat_def(m, i).get("pbrMetallicRoughness") or {}).get("baseColorTexture"))
            or get_tex_slot(find_gltf_mat_def(m, i).get("normalTexture"))
            for i, m in enumerate(obj.data.materials)
        ))

        bc_path = n_path = orm_path = None
        if should_emit_pngs:
            if bc_arr_in is not None:
                bc_rgb = bc_arr_in[..., :3].copy()
                if any(abs(c - 1.0) > 1e-4 for c in bc_factor[:3]):
                    bc_rgb = linear_to_srgb(srgb_to_linear(bc_rgb) * np.array(bc_factor[:3], dtype=np.float32))
            else:
                bc_srgb = linear_to_srgb(np.array(bc_factor[:3], dtype=np.float32))
                bc_rgb = np.broadcast_to(bc_srgb, (TARGET_TEX_SIZE, TARGET_TEX_SIZE, 3)).copy()

            if alpha_ch is None and (alpha_mode == "BLEND" or is_emissive_flame):
                if is_emissive_flame:
                    alpha_ch = np.clip((bc_rgb.max(axis=-1) - 0.02) / 0.45, 0.0, 1.0).astype(np.float32)
                    alpha_mode = "BLEND"
                    notes.append(f"Derived flame alpha from RGB for {mat_name}")
                elif bc_factor[3] < 0.99:
                    alpha_ch = np.full((TARGET_TEX_SIZE, TARGET_TEX_SIZE), float(np.clip(bc_factor[3], 0.15, 0.98)), dtype=np.float32)
                elif any(k in orig_name.lower() for k in ("glass", "glazing", "window", "pane", "crystal")):
                    alpha_ch = np.full((TARGET_TEX_SIZE, TARGET_TEX_SIZE), 0.30, dtype=np.float32)

            bc_out = np.concatenate([bc_rgb, alpha_ch[..., None]], axis=-1) if alpha_ch is not None else bc_rgb

            if n_arr_in is not None:
                n_vec = n_arr_in[..., :3].astype(np.float32) * 2.0 - 1.0
                n_vec[..., 1] = -n_vec[..., 1]  # glTF OpenGL -> UE5 DirectX
                n_vec[..., 2] = np.maximum(n_vec[..., 2], 1e-4)
                n_vec /= np.maximum(np.linalg.norm(n_vec, axis=-1, keepdims=True), 1e-6)
                if alpha_ch is not None and alpha_mode in ("MASK", "BLEND") and float((alpha_ch <= 0.02).mean()) > 0.05:
                    n_vec = pad_and_neutralize_alpha_normal(n_vec, alpha_ch, pad_px=12)
                n_out = np.clip(n_vec * 0.5 + 0.5, 0.0, 1.0)
                blue_mean = round(float(n_out[..., 2].mean() * 255.0), 2)
                for _ in range(4):
                    if blue_mean > 241.0:
                        break
                    n_vec[..., 0] *= 0.80
                    n_vec[..., 1] *= 0.80
                    n_vec[..., 2] = np.sqrt(np.clip(1.0 - n_vec[..., 0] ** 2 - n_vec[..., 1] ** 2, 0.04, 1.0))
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

            ao_ch = np.clip(ao_arr_in[..., 0], 0.0, 1.0) if ao_arr_in is not None else np.ones((TARGET_TEX_SIZE, TARGET_TEX_SIZE), dtype=np.float32)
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

        mat = bpy.data.materials.new(mat_name)
        mat.use_nodes = True
        nodes, links = mat.node_tree.nodes, mat.node_tree.links
        bsdf = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")

        if bc_path and n_path and orm_path and has_any_tex:
            t_bc = nodes.new("ShaderNodeTexImage")
            t_bc.image = bpy.data.images.load(str(bc_path), check_existing=True)
            t_bc.image.colorspace_settings.name = "sRGB"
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
            if is_emissive_flame or (emissive_slot is not None and any(c > 0.01 for c in emissive_factor)):
                links.new(t_bc.outputs["Color"], bsdf.inputs["Emission Color"])
                bsdf.inputs["Emission Strength"].default_value = 3.0 if is_emissive_flame else 1.5

            t_orm = nodes.new("ShaderNodeTexImage")
            t_orm.image = bpy.data.images.load(str(orm_path), check_existing=True)
            t_orm.image.colorspace_settings.name = "Non-Color"
            sep = nodes.new("ShaderNodeSeparateColor")
            links.new(t_orm.outputs["Color"], sep.inputs["Color"])
            links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
            links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

            t_n = nodes.new("ShaderNodeTexImage")
            t_n.image = bpy.data.images.load(str(n_path), check_existing=True)
            t_n.image.colorspace_settings.name = "Non-Color"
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
            bsdf.inputs["Base Color"].default_value = (bc_factor[0], bc_factor[1], bc_factor[2], 1.0)
            bsdf.inputs["Roughness"].default_value = float(np.clip(rough_factor, 0.05, 1.0))
            bsdf.inputs["Metallic"].default_value = float(np.clip(metal_factor, 0.0, 1.0))
            if alpha_mode == "BLEND" and bc_factor[3] < 0.99:
                bsdf.inputs["Alpha"].default_value = float(np.clip(bc_factor[3], 0.15, 1.0))

        new_materials.append(mat)

    for slot_idx, m in enumerate(new_materials):
        obj.data.materials[slot_idx] = m

    bpy.ops.outliner.orphans_purge(do_local_ids=True, do_linked_ids=False, do_recursive=True)

    # Export deterministic UM_FBX_v1 binary FBX
    fbx_path = model_dir / f"{sm_name}.fbx"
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

    # Render 512x512 Cycles 3/4 thumbnail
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
        scene.render.threads = 6
        scene.render.resolution_x = THUMB_SIZE
        scene.render.resolution_y = THUMB_SIZE
        scene.render.resolution_percentage = 100
        scene.render.image_settings.file_format = "PNG"
        vts = [i.identifier for i in scene.view_settings.bl_rna.properties["view_transform"].enum_items]
        scene.view_settings.view_transform = "AgX" if "AgX" in vts else "Standard"
        scene.view_settings.exposure = 0.25

        world = bpy.data.worlds.new("StudioWorld")
        scene.world = world
        world.use_nodes = True
        bg = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
        bg.inputs["Color"].default_value = (0.14, 0.16, 0.20, 1.0)
        bg.inputs["Strength"].default_value = 0.55

        max_dim = max(float(dims.x), float(dims.y), float(dims.z), 0.1)
        bpy.ops.mesh.primitive_circle_add(vertices=48, radius=max_dim * 3.5, fill_type="NGON", location=(0.0, 0.0, -0.0005))
        ground = bpy.context.active_object
        gmat = bpy.data.materials.new("StudioGround")
        gmat.use_nodes = True
        gbsdf = next(n for n in gmat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        gbsdf.inputs["Base Color"].default_value = (0.16, 0.18, 0.21, 1.0)
        gbsdf.inputs["Roughness"].default_value = 0.88
        ground.data.materials.append(gmat)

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

        cam_data = bpy.data.cameras.new("StudioCam")
        cam_data.lens = 50.0
        cam_data.sensor_width = 36.0
        cam_obj = bpy.data.objects.new("StudioCam", cam_data)
        scene.collection.objects.link(cam_obj)
        scene.camera = cam_obj

        center = Vector((0.0, 0.0, float(hi.z) * 0.48))
        view_dir = Vector((0.62, -0.72, 0.38)).normalized()
        cam_right = Vector((0.0, 0.0, 1.0)).cross(view_dir).normalized()
        cam_up = view_dir.cross(cam_right).normalized()
        corners = [Vector((cx, cy, cz)) - center for cx in (lo.x, hi.x) for cy in (lo.y, hi.y) for cz in (lo.z, hi.z)]
        tan_hf = (18.0 / 50.0) * 0.78
        req_dist = 0.25
        for c in corners:
            req_dist = max(req_dist, c.dot(view_dir) + max(abs(c.dot(cam_right)), abs(c.dot(cam_up))) / tan_hf)
        cam_obj.location = center + view_dir * req_dist
        cam_obj.rotation_euler = (center - cam_obj.location).to_track_quat("-Z", "Y").to_euler()
        cam_data.clip_start = max(0.002, req_dist * 0.005)
        cam_data.clip_end = max(100.0, req_dist * 20.0)

        scene.render.filepath = str(thumb_path)
        bpy.ops.render.render(write_still=True)

    # Independent FBX round-trip verification
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(fbx_path))
    rt_meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    rt_arms = [o for o in bpy.context.scene.objects if o.type == "ARMATURE"]
    rt_tris = sum(SPC["triangles"](o) for o in rt_meshes)
    rt_uv = [l.name for l in rt_meshes[0].data.uv_layers] if rt_meshes else []
    rt_mats = [m.name if m else None for m in rt_meshes[0].data.materials] if rt_meshes else []
    rt_lo, _rt_hi = SPC["world_bounds"](rt_meshes) if rt_meshes else (Vector((0, 0, 0)), Vector((0, 0, 0)))

    rt_ok = (
        fbx_header_ok
        and len(rt_meshes) == 1
        and len(rt_arms) == 0
        and rt_tris > 0
        and rt_tris <= budget_cap
        and len(rt_uv) >= 1
        and len(rt_mats) >= 1
        and abs(float(rt_lo.z)) <= 0.003
    )

    rec_scale = recommended_tabletop_scale(slug, bounds_m)
    result = {
        "key": item.get("key", slug),
        "slug": slug,
        "category": item.get("category", "model"),
        "tier": item.get("tier", "cc0_core"),
        "title": item.get("title", slug),
        "author": item.get("author", ""),
        "license": CC0_LICENSE,
        "licenseUrl": CC0_LICENSE_URL,
        "sourceUrl": item.get("sourceUrl", ""),
        "sourceLibrary": item.get("sourceLibrary", ""),
        "usedByMaps": item.get("usedByMaps", []),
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
        "boundsUU": bounds_uu,
        "recommendedTabletopScale": rec_scale,
        "tabletopBoundsUU": [round(v * rec_scale, 2) for v in bounds_uu],
        "pivotMinZ": pivot_min_z,
        "roundtripPivotMinZ": round(float(rt_lo.z), 6),
        "uvChannels": rt_uv,
        "materialSlots": len(rt_mats),
        "materialNames": rt_mats,
        "texturesNormalized": textures_normalized,
        "normalFlipped": any_normal_flipped,
        "thumbnailPath": rel_posix(thumb_path) if thumb_path.is_file() else None,
        "roundtripPassed": bool(rt_ok),
        "blenderVersion": bpy.app.version_string,
        "status": "ok" if rt_ok else "failed",
        "notes": notes,
    }
    result_path.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"[W12_FBX] {slug}: {tris_before}->{tris_after}t dims={bounds_m}m ok={rt_ok}", flush=True)
    return 0 if rt_ok else 1


def run_model_via_blender(blender_exe: Path, item: dict[str, Any], skip_render: bool) -> dict[str, Any]:
    slug = str(item["slug"])
    with tempfile.TemporaryDirectory(prefix=f"um_w12_{slug[:24]}_") as tmp_dir:
        tmp = Path(tmp_dir)
        job_path = tmp / "job.json"
        res_path = tmp / "result.json"
        job_path.write_text(
            json.dumps({
                "item": item,
                "out_root": str(OUT_ROOT),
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
        creationflags = 0x08000000 if os.name == "nt" else 0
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
        tail = "\n".join((proc.stdout + "\n" + proc.stderr).splitlines()[-20:])
        return {
            **item,
            "fbxPath": None,
            "status": "failed",
            "notes": [f"Blender worker failed (rc={proc.returncode}): {tail}"],
        }


# --------------------------------------------------------------------------- Orchestrator
def load_results_cache() -> dict[str, dict[str, Any]]:
    if RESULTS_CACHE.is_file():
        doc = json.loads(RESULTS_CACHE.read_text(encoding="utf-8"))
        return {str(r["slug"]): r for r in doc.get("assets", [])}
    return {}


def save_results_cache(results_by_slug: dict[str, dict[str, Any]], sheets: dict[str, Any]) -> None:
    RAW_ROOT.mkdir(parents=True, exist_ok=True)
    assets = list(results_by_slug.values())
    doc = {
        "schema": "unmatched.map-kit.wave12-cc0/1",
        "updatedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "summary": {
            "total": len(assets),
            "ok": sum(1 for a in assets if a.get("status") == "ok"),
            "failed": sum(1 for a in assets if a.get("status") == "failed"),
            "skipped": sum(1 for a in assets if str(a.get("status", "")).startswith("skipped")),
        },
        "contactSheets": sheets,
        "assets": assets,
    }
    RESULTS_CACHE.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def orchestrate(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Sync & normalize Wave 1/2 CC0 assets (UM_FBX_v1 + 2K DirectX PBR).")
    parser.add_argument("--phase", choices=("all", "textures", "models", "sheets"), default="all")
    parser.add_argument("--tier", choices=("core", "all"), default="all")
    parser.add_argument("--slug", default="", help="Comma-separated slugs to force/process.")
    parser.add_argument("--workers", type=int, default=3, help="Parallel Blender workers (default 3).")
    parser.add_argument("--dl-workers", type=int, default=8, help="Parallel download threads (default 8).")
    parser.add_argument("--force", action="store_true", help="Re-download and re-normalize even if cached OK.")
    parser.add_argument("--skip-renders", action="store_true")
    parser.add_argument("--blender", default=None)
    args = parser.parse_args(argv)

    t0 = time.time()
    ph_models, in_models, textures = load_wave12_catalog()
    slug_filter = {s.strip() for s in args.slug.split(",") if s.strip()}

    print(
        f"Wave 1/2 CC0 catalog: {len(ph_models)} Poly Haven models "
        f"({sum(1 for m in ph_models if m['tier']=='cc0_core')} core), "
        f"{len(in_models)} Innerscene models, {len(textures)} 2K PBR textures.",
        flush=True,
    )

    results_by_slug = load_results_cache()
    existing_sheets: dict[str, Any] = {}
    if RESULTS_CACHE.is_file():
        existing_sheets = json.loads(RESULTS_CACHE.read_text(encoding="utf-8")).get("contactSheets", {})

    # 1. Textures phase
    if args.phase in ("all", "textures"):
        sel_tex = [t for t in textures if not slug_filter or t["slug"] in slug_filter]
        print(f"\n=== Phase: Textures ({len(sel_tex)} sets, {args.dl_workers} threads) ===", flush=True)
        done_t = 0
        with ThreadPoolExecutor(max_workers=max(1, args.dl_workers)) as pool:
            futs = {pool.submit(download_and_normalize_texture, t, force=args.force): t for t in sel_tex}
            for fut in as_completed(futs):
                t = futs[fut]
                done_t += 1
                try:
                    rec = fut.result()
                    results_by_slug[t["slug"]] = rec
                    if done_t % 15 == 0 or done_t == len(sel_tex):
                        print(f"[TEX {done_t:03d}/{len(sel_tex):03d}] {t['slug']} OK (B={rec['normalBlueMean']})", flush=True)
                except Exception as exc:
                    results_by_slug[t["slug"]] = {**t, "status": "failed", "notes": [str(exc)]}
                    print(f"[TEX {done_t:03d}/{len(sel_tex):03d}] {t['slug']} FAILED: {exc}", flush=True)
        save_results_cache(results_by_slug, existing_sheets)

    # 2. Models phase
    if args.phase in ("all", "models"):
        all_models = in_models + ph_models
        if args.tier == "core":
            all_models = [m for m in all_models if m["tier"] == "cc0_core"]
        if slug_filter:
            all_models = [m for m in all_models if m["slug"] in slug_filter]

        # Skip already-ok normalized models unless --force
        todo_models: list[dict[str, Any]] = []
        for m in all_models:
            prev = results_by_slug.get(m["slug"])
            if (
                not args.force
                and prev
                and prev.get("status") == "ok"
                and prev.get("fbxPath")
                and (REPO / prev["fbxPath"]).is_file()
            ):
                continue
            todo_models.append(m)

        print(f"\n=== Phase: Models ({len(todo_models)} to process / {len(all_models)} selected) ===", flush=True)

        # 2a. Download raw models concurrently
        downloaded: list[dict[str, Any]] = []
        if todo_models:
            dl_done = 0
            def dl_one(m: dict[str, Any]) -> dict[str, Any]:
                if m["category"] == "model_innerscene":
                    return download_innerscene_model(m, force=args.force)
                return download_polyhaven_model(m, force=args.force)

            with ThreadPoolExecutor(max_workers=max(1, args.dl_workers)) as pool:
                futs = {pool.submit(dl_one, m): m for m in todo_models}
                for fut in as_completed(futs):
                    m = futs[fut]
                    dl_done += 1
                    try:
                        rec = fut.result()
                        if rec.get("status") == "downloaded":
                            downloaded.append(rec)
                        else:
                            results_by_slug[m["slug"]] = rec
                            print(f"[DL {dl_done:03d}/{len(todo_models):03d}] {m['slug']}: {rec.get('status')}", flush=True)
                        if dl_done % 20 == 0 or dl_done == len(todo_models):
                            print(f"[DL {dl_done:03d}/{len(todo_models):03d}] downloaded={len(downloaded)}", flush=True)
                    except Exception as exc:
                        results_by_slug[m["slug"]] = {**m, "status": "failed", "notes": [f"Download failed: {exc}"]}
                        print(f"[DL {dl_done:03d}/{len(todo_models):03d}] {m['slug']} FAILED: {exc}", flush=True)

        # 2b. Normalize in headless Blender 5.x (light parallel @ workers, mega-trees solo)
        if downloaded:
            blender_exe = find_blender(args.blender)
            light = [m for m in downloaded if m["slug"] not in HEAVY_SOLO_SLUGS]
            heavy = [m for m in downloaded if m["slug"] in HEAVY_SOLO_SLUGS]
            print(f"Normalizing in Blender ({blender_exe}): light={len(light)} @ {args.workers} workers, heavy={len(heavy)} solo", flush=True)
            norm_done = 0
            if light:
                with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
                    futs = {pool.submit(run_model_via_blender, blender_exe, m, args.skip_renders): m for m in light}
                    for fut in as_completed(futs):
                        m = futs[fut]
                        norm_done += 1
                        rec = fut.result()
                        results_by_slug[m["slug"]] = rec
                        print(
                            f"[NORM {norm_done:03d}/{len(downloaded):03d}] {rec['slug']}: {rec['status']} "
                            f"tris={rec.get('trisBefore')}->{rec.get('trisAfter')} dims={rec.get('boundsM')}",
                            flush=True,
                        )
                        if norm_done % 15 == 0:
                            save_results_cache(results_by_slug, existing_sheets)
            for m in heavy:
                norm_done += 1
                rec = run_model_via_blender(blender_exe, m, args.skip_renders)
                results_by_slug[m["slug"]] = rec
                print(
                    f"[NORM {norm_done:03d}/{len(downloaded):03d}] {rec['slug']} (HEAVY): {rec['status']} "
                    f"tris={rec.get('trisBefore')}->{rec.get('trisAfter')} dims={rec.get('boundsM')}",
                    flush=True,
                )
                save_results_cache(results_by_slug, existing_sheets)

        save_results_cache(results_by_slug, existing_sheets)

    # 3. Contact sheets
    if args.phase in ("all", "models", "textures", "sheets"):
        previews_dir = OUT_ROOT / "previews"
        ordered_in = [results_by_slug[m["slug"]] for m in in_models if m["slug"] in results_by_slug and results_by_slug[m["slug"]].get("status") == "ok"]
        ordered_ph_core = [results_by_slug[m["slug"]] for m in ph_models if m["tier"] == "cc0_core" and m["slug"] in results_by_slug and results_by_slug[m["slug"]].get("status") == "ok"]
        ordered_ph_ext = [results_by_slug[m["slug"]] for m in ph_models if m["tier"] == "cc0_extended" and m["slug"] in results_by_slug and results_by_slug[m["slug"]].get("status") == "ok"]
        ordered_tex = [results_by_slug[t["slug"]] for t in textures if t["slug"] in results_by_slug and results_by_slug[t["slug"]].get("status") == "ok"]

        core_models = ordered_in + ordered_ph_core
        if core_models and not args.skip_renders:
            existing_sheets["cc0CoreModels"] = compose_model_contact_sheet(
                "Wave 1/2 CC0 Core Models (Innerscene + Flagship Poly Haven)",
                core_models,
                previews_dir / "sheet_wave12_cc0.png",
                cols=6,
            )
            print(f"Wrote {existing_sheets['cc0CoreModels']['path']} ({len(core_models)} models)", flush=True)
        if ordered_ph_ext and not args.skip_renders:
            existing_sheets["cc0ExtendedModels"] = compose_model_contact_sheet(
                "Wave 1/2 CC0 Extended Models (Poly Haven Dressing)",
                ordered_ph_ext,
                previews_dir / "sheet_wave12_cc0_extended.png",
                cols=6,
            )
            print(f"Wrote {existing_sheets['cc0ExtendedModels']['path']} ({len(ordered_ph_ext)} models)", flush=True)
        if ordered_tex:
            existing_sheets["cc0TexturesPbr"] = compose_texture_contact_sheet(
                ordered_tex,
                previews_dir / "sheet_wave12_textures.png",
                cols=6,
            )
            print(f"Wrote {existing_sheets['cc0TexturesPbr']['path']} ({len(ordered_tex)} textures)", flush=True)
        save_results_cache(results_by_slug, existing_sheets)

    elapsed = round(time.time() - t0, 1)
    ok_cnt = sum(1 for r in results_by_slug.values() if r.get("status") == "ok")
    fail_cnt = sum(1 for r in results_by_slug.values() if r.get("status") == "failed")
    print(f"\nDone in {elapsed}s | cache ok={ok_cnt}, failed={fail_cnt}", flush=True)
    return 0 if fail_cnt == 0 else 1


def main() -> int:
    if "--" in sys.argv:
        extra = sys.argv[sys.argv.index("--") + 1:]
        if "--blender-worker" in extra:
            return run_blender_worker_main(extra)
        return orchestrate(extra)
    return orchestrate(sys.argv[1:])


if __name__ == "__main__":
    raise SystemExit(main())
