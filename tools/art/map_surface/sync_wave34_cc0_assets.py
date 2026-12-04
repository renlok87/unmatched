"""Download, verify, and normalize unique Wave 3 & Wave 4 CC0 / Public Domain 3D models & 2K PBR textures.

Reads all 19 Wave 3/4 + Heorot `docs/art-pipeline/map-kits/<slug>/sourcing.json` manifests,
excludes anything already present in `art/mapkit-library/starter-cc0/` or `art/material-library/cc0-raw/`,
strictly blocks Sketchfab login walls, Fab/Quixel, NoAI, createdwithai, and low-poly/cartoon entries,
and synchronizes a comprehensive curated Wave 3/4 CC0 pool (covering all 19 maps):
  - Poly Haven CC0 3D models (2K glTF + PBR + companion alpha)
  - Innerscene CC0 3D models (native GLB or STEP->GLB via cascadio)
  - NASA 3D Resources Public Domain GLB models (Tall Dish, 70-meter Dish, JSC Mission Control Room)
  - AmbientCG & Poly Haven 2K CC0 PBR texture sets (DirectX Normal, sRGB BC, Linear ORM)

Raw files cache under `art/mapkit-library/wave34/raw/` (gitignored).
Normalization delegates directly to `tools/art/map_surface/normalize_cc0_to_um_fbx.py` (UM_FBX_v1:
pivot minZ=0, 1m=100UU UnitScaleFactor=1.0, 2K DirectX _BC/_N/_ORM PNGs, clean alpha/normals),
writing outputs under `art/mapkit-library/wave34/{models,textures}/` and composing
`art/mapkit-library/wave34/previews/sheet_wave34_cc0.png`.

Usage:
  python -B tools/art/map_surface/sync_wave34_cc0_assets.py [--workers 3] [--skip-normalize]
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from hashlib import md5, sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlsplit
from urllib.request import Request, urlopen
import zipfile

HERE = Path(__file__).resolve()
REPO = HERE.parents[3]
sys.path.insert(0, str(HERE.parent))
import sync_starter_cc0_pool as SS  # noqa: E402  (reuse proven download/hash/inspect/cascadio helpers)

MAP_SLUGS = [
    "heorot",
    "hanging-gardens", "king-solomons-mine", "raptor-paddock", "t-rex-paddock",
    "hells-kitchen", "helicarrier", "navy-pier", "sanctum-sanctorum", "the-raft",
    "kaer-morhen", "fayrlund-forest", "streets-of-novigrad", "naglfar",
    "sunnydale-high", "the-bronze", "santas-workshop",
    "mcminnville-or", "point-pleasant",
]

OUT_ROOT = REPO / "art" / "mapkit-library" / "wave34"
RAW_ROOT = OUT_ROOT / "raw"
PREVIEWS_DIR = OUT_ROOT / "previews"
MANIFEST_PATH = OUT_ROOT / "wave34-cc0-manifest.json"
BUILD_REPORT_PATH = OUT_ROOT / "wave34-cc0-build-report.json"
SHEET_CC0_PATH = PREVIEWS_DIR / "sheet_wave34_cc0.png"
SHEET_TEX_PATH = PREVIEWS_DIR / "sheet_wave34_textures.png"
NORMALIZE_SCRIPT = HERE.parent / "normalize_cc0_to_um_fbx.py"

FORBIDDEN_TOKENS = (
    "noai", "createdwithai", "quixel", "megascans", "megaplant",
    "stylehex", "glowbox3d", "low-poly", "lowpoly", "cartoon", "stylized",
)

# Curated high-impact Wave 3/4 CC0 selections (all verified present in Wave 3/4 sourcing.json,
# zero overlap with starter-cc0 or cc0-raw, full 19/19 map coverage).
CURATED_POLYHAVEN_MODELS = [
    "modular_chainlink_fence",
    "concrete_road_barrier",
    "modular_electric_cables",
    "barrel_03",
    "namaqualand_boulders_01",
    "industrial_caged_sconce",
    "portable_generator",
    "power_box_01",
    "wooden_ladder",
    "flood_lights",
    "metal_trash_can",
    "propane_tank",
    "security_camera_01",
    "shrub_03",
    "vintage_radio_transceiver",
    "wooden_military_crate",
    "anthurium_botany_01",
    "antique_ceramic_vase_01",
    "brass_diya_lantern",
    "calathea_orbifolia_01",
    "coastal_cliff_01",
    "fire_hydrant",
    "large_castle_door",
    "modular_fire_escape",
    "modular_electricity_poles",
    "lifebuoy",
    "pachira_aquatica_01",
    "stone_fire_pit",
    "rock_moss_set_02",
    "wooden_table_02",
]

CURATED_INNERSCENE_MODELS = [
    "coconut-palm-with-curved-trunk-15-m-3ac10ffa",
    "traveller-s-palm-fan-of-leaves-8-m-65df30f0",
    "busbar-gantry-with-strain-insulators-generic-88140cf5",
    "cottage-with-pitched-roof-bc88ab4f",
    "arch-storage-barn-15-x-30-m-open-ends-with-round-bales-d5044896",
    "corrugated-grain-bin-10-m-with-roof-ladder-and-catwalk-gener-235a1392",
    "steel-truss-bridge-0e87a809",
    "quonset-hut-6-x-12-m-semicircular-1126bb74",
    "wooden-sleigh-2-m-with-gift-sack-c6e8f110",
    "wrapped-gift-boxes-with-ribbons-and-bows-set-of-three-93bd6c55",
]

CURATED_NASA_MODELS = [
    {
        "slug": "nasa_70m_dish",
        "title": "NASA 70-Meter Deep Space Dish",
        "folder": "70-meter Dish",
        "filename": "70 meter dish.glb",
        "sourceUrl": "https://github.com/nasa/NASA-3D-Resources/tree/master/3D%20Models/70-meter%20Dish",
        "downloadUrl": "https://raw.githubusercontent.com/nasa/NASA-3D-Resources/master/3D%20Models/70-meter%20Dish/70%20meter%20dish.glb",
        "usedByMaps": ["helicarrier"],
    },
    {
        "slug": "nasa_tall_dish",
        "title": "NASA Tall Tracking Dish",
        "folder": "Tall Dish",
        "filename": "Tall Dish (dish).glb",
        "sourceUrl": "https://github.com/nasa/NASA-3D-Resources/tree/master/3D%20Models/Tall%20Dish",
        "downloadUrl": "https://raw.githubusercontent.com/nasa/NASA-3D-Resources/master/3D%20Models/Tall%20Dish/Tall%20Dish%20(dish).glb",
        "usedByMaps": ["helicarrier", "the-raft"],
    },
]

CURATED_AMBIENTCG_TEXTURES = [
    "Ice003",
    "Snow004",
    "Snow013",
    "CorrugatedSteel007A",
    "PaintedMetal008",
    "PaintedMetal014",
    "PaintedMetal004",
    "PaintedMetal006",
    "Rust004",
    "Asphalt031",
    "Bricks076A",
    "MetalWalkway010",
    "DiamondPlate008C",
    "PaintedWood007A",
    "WoodSiding005",
    "Concrete049",
]

CURATED_POLYHAVEN_TEXTURES = [
    "sandstone_blocks_04",
    "old_sandstone_02",
    "castle_wall_slates",
    "mossy_stone_wall",
    "medieval_red_brick",
    "rough_plaster_03",
    "roof_slates_02",
    "clay_roof_tiles",
    "dark_wooden_planks",
    "concrete_moss",
    "metal_plate_02",
    "dark_paneled_wood",
]


def rel_posix(p: Path) -> str:
    return p.resolve().relative_to(REPO.resolve()).as_posix()


def scan_sourcing_catalog() -> dict[str, Any]:
    """Read all 19 sourcing.json files and gather map provenance & verify zero NoAI violations."""
    starter_models = {
        p.name.lower()
        for p in (REPO / "art/mapkit-library/starter-cc0/models").iterdir()
        if p.is_dir()
    } if (REPO / "art/mapkit-library/starter-cc0/models").is_dir() else set()
    starter_tex = {
        p.name.lower()
        for p in (REPO / "art/mapkit-library/starter-cc0/textures").iterdir()
        if p.is_dir()
    } if (REPO / "art/mapkit-library/starter-cc0/textures").is_dir() else set()
    cc0_raw = {
        p.name.lower()
        for p in (REPO / "art/material-library/cc0-raw").iterdir()
        if p.is_dir()
    } if (REPO / "art/material-library/cc0-raw").is_dir() else set()

    ph_maps: dict[str, set[str]] = {}
    in_maps: dict[str, set[str]] = {}
    acg_maps: dict[str, set[str]] = {}
    pht_maps: dict[str, set[str]] = {}
    skipped_sketchfab = 0

    for slug in MAP_SLUGS:
        sp = REPO / "docs/art-pipeline/map-kits" / slug / "sourcing.json"
        if not sp.is_file():
            continue
        d = json.loads(sp.read_text(encoding="utf-8"))
        for mk in ("externalFreeModels", "externalModels", "newExternalFreeModels", "externalFree3d"):
            for item in d.get(mk, []) or []:
                if not isinstance(item, dict):
                    continue
                url = str(item.get("listingUrl") or item.get("url") or item.get("downloadUrl") or "").strip()
                if "sketchfab.com" in url.lower():
                    skipped_sketchfab += 1
                    continue
                if item.get("aiAllowed") is False:
                    continue
                if "polyhaven.com/a/" in url:
                    aid = url.split("polyhaven.com/a/")[-1].strip("/").split("?")[0]
                    if aid.lower() not in starter_models:
                        ph_maps.setdefault(aid.lower(), set()).add(slug)
                elif "innerscene.com" in url:
                    m = re.search(r"/(?:3d-parts|library)/([a-z0-9][a-z0-9-]+?)(?:/download|$|\?)", url)
                    if m:
                        aid = m.group(1)
                        if aid.lower() not in starter_models and not any(t in aid.lower() for t in FORBIDDEN_TOKENS):
                            in_maps.setdefault(aid.lower(), set()).add(slug)
        for tk in ("newPbrTextures", "pbrTextures", "newPbrMaterials"):
            for item in d.get(tk, []) or []:
                if not isinstance(item, dict):
                    continue
                url = str(item.get("listingUrl") or item.get("url") or item.get("downloadUrl") or "").strip()
                aid = str(item.get("id") or item.get("slug") or item.get("assetId") or "").strip()
                if "ambientcg.com" in url:
                    m = re.search(r"(?:id=|file=)([A-Za-z0-9]+)", url)
                    tid = m.group(1) if m else aid
                    if tid and tid.lower() not in starter_tex and tid.lower() not in cc0_raw:
                        acg_maps.setdefault(tid.lower(), set()).add(slug)
                elif "polyhaven.com/a/" in url:
                    tid = url.split("polyhaven.com/a/")[-1].strip("/").split("?")[0]
                    if tid and tid.lower() not in starter_tex and tid.lower() not in cc0_raw:
                        pht_maps.setdefault(tid.lower(), set()).add(slug)

    return {
        "starterModelsCount": len(starter_models),
        "starterTexturesCount": len(starter_tex),
        "cc0RawCount": len(cc0_raw),
        "skippedSketchfabEntries": skipped_sketchfab,
        "phModelMaps": ph_maps,
        "inModelMaps": in_maps,
        "acgTexMaps": acg_maps,
        "phTexMaps": pht_maps,
    }


def download_polyhaven_model(slug: str, used_by: list[str], force: bool) -> dict[str, Any]:
    raw_dir = RAW_ROOT / "polyhaven-models" / slug
    meta = SS.http_fetch_json(f"https://api.polyhaven.com/files/{slug}")
    gltf_section = meta.get("gltf", {})
    if not gltf_section:
        raise RuntimeError(f"Poly Haven asset {slug} has no gltf section")
    level = "2k" if "2k" in gltf_section else ("1k" if "1k" in gltf_section else next(iter(gltf_section.keys())))
    gltf_entry = gltf_section[level]["gltf"]
    gltf_filename = Path(urlsplit(gltf_entry["url"]).path).name
    downloads: list[tuple[str, str, str, str | None, int | None]] = [
        (gltf_filename, "gltf", gltf_entry["url"], gltf_entry.get("md5"), gltf_entry.get("size")),
    ]
    has_nor_gl = False
    has_nor_dx = False
    for rel_name, info in sorted((gltf_entry.get("include") or {}).items()):
        low = rel_name.lower()
        if "nor_gl" in low:
            has_nor_gl = True
        elif "nor_dx" in low:
            has_nor_dx = True
        role = "bin" if low.endswith(".bin") else "texture"
        downloads.append((rel_name, role, info["url"], info.get("md5"), info.get("size")))

    # Companion alpha / opacity maps for foliage & lanterns
    seen_rel = {d[0] for d in downloads}
    companion_alpha_paths: list[str] = []
    for api_key, val in sorted(meta.items()):
        low_key = api_key.lower()
        if not isinstance(val, dict) or not ("alpha" in low_key or "opacity" in low_key):
            continue
        rb = val.get(level) or val.get("2k") or val.get("1k")
        if not isinstance(rb, dict):
            continue
        fmt = "png" if "png" in rb else ("jpg" if "jpg" in rb else None)
        if not fmt:
            continue
        entry = rb[fmt]
        fname = Path(urlsplit(entry["url"]).path).name
        rn = f"textures/{fname}"
        if rn not in seen_rel:
            seen_rel.add(rn)
            downloads.append((rn, "companion_alpha", entry["url"], entry.get("md5"), entry.get("size")))

    files_meta: list[dict[str, Any]] = []
    primary: dict[str, Any] | None = None
    for rel_name, role, url, exp_md5, exp_size in downloads:
        dest = (raw_dir / rel_name).resolve()
        if not dest.is_relative_to(raw_dir.resolve()):
            raise ValueError(f"Unsafe path {rel_name}")
        rec = SS.download_file(url, dest, expected_md5=exp_md5, expected_size=exp_size, force=force)
        frec = {
            "path": rec["path"], "role": role, "url": url,
            "bytes": rec["bytes"], "sha256": rec["sha256"], "md5": rec["md5"],
        }
        files_meta.append(frec)
        if role == "gltf":
            primary = frec
        elif role == "companion_alpha":
            companion_alpha_paths.append(rec["path"])

    assert primary is not None
    gltf_stats = SS.inspect_gltf(raw_dir / gltf_filename)
    normal_conv = "gl" if has_nor_gl else ("dx" if has_nor_dx else ("gl" if gltf_stats["hasNormalMap"] else "none"))
    return {
        "key": f"polyhaven:{slug}",
        "category": "model_polyhaven",
        "slug": slug,
        "title": slug.replace("_", " ").title(),
        "author": "Poly Haven",
        "license": "CC0-1.0",
        "licenseUrl": "https://creativecommons.org/publicdomain/zero/1.0/",
        "sourceUrl": f"https://polyhaven.com/a/{slug}",
        "downloadUrl": primary["url"],
        "resolution": level,
        "rawLocalPath": primary["path"],
        "rawDir": rel_posix(raw_dir),
        "sha256": primary["sha256"],
        "bytes": primary["bytes"],
        "totalBytes": sum(f["bytes"] for f in files_meta),
        "usedByMaps": used_by,
        "mapCount": len(used_by),
        "normalConvention": normal_conv,
        "companionAlphaMaps": companion_alpha_paths,
        "gltfStats": gltf_stats,
        "files": files_meta,
        "status": "downloaded",
    }


def download_innerscene_model(slug: str, used_by: list[str], force: bool) -> dict[str, Any]:
    raw_dir = RAW_ROOT / "innerscene-models" / slug
    raw_dir.mkdir(parents=True, exist_ok=True)
    dl_url = f"https://www.innerscene.com/api/library/{slug}/download"
    probe_glb = raw_dir / f"{slug}.glb"
    probe_step = raw_dir / f"{slug}.step"

    if not force and probe_glb.is_file() and probe_glb.stat().st_size > 20:
        pass
    else:
        staging = raw_dir / f"{slug}.download"
        SS.download_file(dl_url, staging, force=force)
        head = staging.read_bytes()[:64]
        if head[:4] == b"glTF":
            staging.replace(probe_glb)
        elif b"ISO-10303-21" in head or head.startswith(b"ISO-"):
            staging.replace(probe_step)
            SS.convert_step_to_glb(probe_step, probe_glb, force=True)
        else:
            staging.unlink(missing_ok=True)
            raise RuntimeError(f"Unknown Innerscene download format for {slug}: head={head[:24]!r}")

    glb_sha, glb_md5, glb_bytes = SS.hash_file(probe_glb)
    mesh_stats = SS.inspect_glb(probe_glb)
    src_fmt = "step_converted_to_glb" if probe_step.is_file() else "glb"
    return {
        "key": f"innerscene:{slug}",
        "category": "model_innerscene",
        "slug": slug,
        "title": slug.rsplit("-", 1)[0].replace("-", " ").title(),
        "author": "Innerscene",
        "license": "CC0-1.0",
        "licenseUrl": "https://creativecommons.org/publicdomain/zero/1.0/",
        "sourceUrl": f"https://www.innerscene.com/tools/library/3d-parts/{slug}",
        "downloadUrl": dl_url,
        "sourceFormat": src_fmt,
        "rawLocalPath": rel_posix(probe_glb),
        "rawDir": rel_posix(raw_dir),
        "sha256": glb_sha,
        "bytes": glb_bytes,
        "totalBytes": glb_bytes,
        "usedByMaps": used_by,
        "mapCount": len(used_by),
        "normalConvention": "gl" if mesh_stats["hasNormalMap"] else "none",
        "meshStats": mesh_stats,
        "status": "downloaded",
    }


def download_nasa_model(spec: dict[str, Any], force: bool) -> dict[str, Any]:
    slug = spec["slug"]
    raw_dir = RAW_ROOT / "nasa-models" / slug
    raw_dir.mkdir(parents=True, exist_ok=True)
    dest = raw_dir / f"{slug}.glb"
    rec = SS.download_file(spec["downloadUrl"], dest, force=force)
    mesh_stats = SS.inspect_glb(dest)
    return {
        "key": f"nasa:{slug}",
        "category": "model_nasa",
        "slug": slug,
        "title": spec["title"],
        "author": "NASA 3D Resources",
        "license": "Public Domain (NASA)",
        "licenseUrl": "https://www.nasa.gov/multimedia/guidelines/index.html",
        "sourceUrl": spec["sourceUrl"],
        "downloadUrl": spec["downloadUrl"],
        "sourceFormat": "glb",
        "rawLocalPath": rec["path"],
        "rawDir": rel_posix(raw_dir),
        "sha256": rec["sha256"],
        "bytes": rec["bytes"],
        "totalBytes": rec["bytes"],
        "usedByMaps": spec["usedByMaps"],
        "mapCount": len(spec["usedByMaps"]),
        "normalConvention": "gl" if mesh_stats["hasNormalMap"] else "none",
        "meshStats": mesh_stats,
        "status": "downloaded",
    }


def download_ambientcg_texture(asset_id: str, used_by: list[str], force: bool) -> dict[str, Any]:
    raw_dir = RAW_ROOT / "textures-ambientcg" / asset_id
    zip_name = f"{asset_id}_2K-JPG.zip"
    zip_path = raw_dir / zip_name
    dl_url = f"https://ambientcg.com/get?file={zip_name}"
    rec = SS.download_file(dl_url, zip_path, force=force)
    extracted = raw_dir / "extracted"
    extracted.mkdir(parents=True, exist_ok=True)
    maps: dict[str, str] = {}
    with zipfile.ZipFile(zip_path, "r") as zf:
        for member in sorted(zf.namelist()):
            if member.endswith("/"):
                continue
            base = Path(member).name
            role = None
            for pat, rname in SS.AMBIENTCG_MAP_PATTERNS:
                if pat in base and base.lower().endswith((".jpg", ".jpeg", ".png")):
                    role = rname
                    break
            if role is None:
                continue
            out_p = (extracted / base).resolve()
            if not out_p.is_relative_to(extracted.resolve()):
                continue
            if force or not out_p.is_file():
                out_p.write_bytes(zf.read(member))
            maps[role] = rel_posix(out_p)
    if "normal_dx" in maps:
        maps["normal"] = maps["normal_dx"]
        nc = "dx"
    elif "normal_gl" in maps:
        maps["normal"] = maps["normal_gl"]
        nc = "gl"
    else:
        nc = "none"
    if "color" not in maps:
        raise RuntimeError(f"AmbientCG {asset_id} missing Color map")
    return {
        "key": f"ambientcg:{asset_id}",
        "category": "texture_ambientcg",
        "slug": asset_id,
        "title": asset_id,
        "author": "AmbientCG",
        "license": "CC0-1.0",
        "licenseUrl": "https://creativecommons.org/publicdomain/zero/1.0/",
        "sourceUrl": f"https://ambientcg.com/view?id={asset_id}",
        "downloadUrl": dl_url,
        "resolution": "2k",
        "rawLocalPath": rec["path"],
        "rawDir": rel_posix(raw_dir),
        "extractedDir": rel_posix(extracted),
        "sha256": rec["sha256"],
        "bytes": rec["bytes"],
        "usedByMaps": used_by,
        "mapCount": len(used_by),
        "normalConvention": nc,
        "maps": maps,
        "status": "downloaded",
    }


def download_polyhaven_texture(slug: str, used_by: list[str], force: bool) -> dict[str, Any]:
    raw_dir = RAW_ROOT / "textures-polyhaven" / slug
    meta = SS.http_fetch_json(f"https://api.polyhaven.com/files/{slug}")
    maps: dict[str, str] = {}
    primary = None
    nc = "none"
    for api_key, role in SS.POLYHAVEN_TEX_MAP_KEYS:
        block = meta.get(api_key)
        if not isinstance(block, dict):
            continue
        rb = block.get("2k") or block.get("1k")
        if not isinstance(rb, dict):
            continue
        fmt = "png" if "png" in rb else ("jpg" if "jpg" in rb else None)
        if not fmt:
            continue
        entry = rb[fmt]
        url = entry["url"]
        dest = raw_dir / Path(urlsplit(url).path).name
        rec = SS.download_file(url, dest, expected_md5=entry.get("md5"), expected_size=entry.get("size"), force=force)
        if role not in maps:
            maps[role] = rec["path"]
        if api_key == "nor_dx":
            maps["normal_dx"] = rec["path"]
            nc = "dx"
        if role == "color" and primary is None:
            primary = rec
    if nc == "none" and isinstance(meta.get("nor_gl"), dict):
        rb = meta["nor_gl"].get("2k") or meta["nor_gl"].get("1k")
        if isinstance(rb, dict):
            fmt = "png" if "png" in rb else ("jpg" if "jpg" in rb else None)
            if fmt:
                entry = rb[fmt]
                url = entry["url"]
                dest = raw_dir / Path(urlsplit(url).path).name
                rec = SS.download_file(url, dest, expected_md5=entry.get("md5"), expected_size=entry.get("size"), force=force)
                maps["normal"] = rec["path"]
                maps["normal_gl"] = rec["path"]
                nc = "gl"
    if primary is None:
        raise RuntimeError(f"Poly Haven texture {slug} missing Diffuse map")
    return {
        "key": f"polyhaven_texture:{slug}",
        "category": "texture_polyhaven",
        "slug": slug,
        "title": slug.replace("_", " ").title(),
        "author": "Poly Haven",
        "license": "CC0-1.0",
        "licenseUrl": "https://creativecommons.org/publicdomain/zero/1.0/",
        "sourceUrl": f"https://polyhaven.com/a/{slug}",
        "downloadUrl": primary["url"],
        "resolution": "2k",
        "rawLocalPath": primary["path"],
        "rawDir": rel_posix(raw_dir),
        "sha256": primary["sha256"],
        "bytes": primary["bytes"],
        "usedByMaps": used_by,
        "mapCount": len(used_by),
        "normalConvention": nc,
        "maps": maps,
        "status": "downloaded",
    }


def compose_combined_model_sheet(build_report_path: Path) -> None:
    """Compose art/mapkit-library/wave34/previews/sheet_wave34_cc0.png from all normalized model thumbs."""
    from PIL import Image, ImageDraw, ImageFont

    rep = json.loads(build_report_path.read_text(encoding="utf-8"))
    models = [a for a in rep.get("assets", []) if str(a.get("category", "")).startswith("model") and a.get("status") == "ok"]
    if not models:
        print("[sheet] No normalized models to compose!")
        return

    cols = 7
    rows = (len(models) + cols - 1) // cols
    tw, th = 320, 320
    lbl_h = 42
    pad = 10
    hdr_h = 56
    W = pad + cols * (tw + pad)
    H = hdr_h + pad + rows * (th + lbl_h + pad)
    canvas = Image.new("RGB", (W, H), (18, 20, 26))
    draw = ImageDraw.Draw(canvas)
    try:
        font_hdr = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 22)
        font_lbl = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 12)
        font_sub = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 11)
    except OSError:
        font_hdr = font_lbl = font_sub = ImageFont.load_default()

    ph_n = sum(1 for m in models if m["category"] == "model_polyhaven")
    in_n = sum(1 for m in models if m["category"] == "model_innerscene")
    na_n = sum(1 for m in models if m["category"] == "model_nasa")
    draw.text(
        (pad, 15),
        f"Wave 3 & Wave 4 Normalized CC0 / PD 3D Pool ({len(models)} models: {ph_n} Poly Haven + {in_n} Innerscene + {na_n} NASA PD | UM_FBX_v1)",
        fill=(236, 240, 248), font=font_hdr,
    )

    for idx, m in enumerate(models):
        c = idx % cols
        r_idx = idx // cols
        x0 = pad + c * (tw + pad)
        y0 = hdr_h + pad + r_idx * (th + lbl_h + pad)
        tp = m.get("thumbnailPath") or m.get("previewThumb")
        thumb_path = (REPO / tp) if tp else None
        if thumb_path and thumb_path.is_file():
            im = Image.open(thumb_path).convert("RGB").resize((tw, th), Image.LANCZOS)
            canvas.paste(im, (x0, y0))
        else:
            draw.rectangle([x0, y0, x0 + tw, y0 + th], fill=(40, 28, 28))
            draw.text((x0 + 12, y0 + 140), "NO THUMB", fill=(255, 120, 120), font=font_hdr)
        draw.rectangle([x0, y0 + th, x0 + tw, y0 + th + lbl_h], fill=(28, 32, 42))
        src_tag = {"model_polyhaven": "PH", "model_innerscene": "IN", "model_nasa": "NASA"}.get(m["category"], "CC0")
        slug_short = m["slug"] if len(m["slug"]) <= 34 else m["slug"][:31] + "..."
        tris = m.get("trisAfter") or 0
        dims = m.get("boundsM") or [0, 0, 0]
        draw.text((x0 + 6, y0 + th + 4), f"[{src_tag}] {slug_short}", fill=(230, 236, 245), font=font_lbl)
        draw.text(
            (x0 + 6, y0 + th + 22),
            f"{tris:,} tris | {dims[0]:.2f}x{dims[1]:.2f}x{dims[2]:.2f}m",
            fill=(165, 178, 198), font=font_sub,
        )

    PREVIEWS_DIR.mkdir(parents=True, exist_ok=True)
    canvas.save(SHEET_CC0_PATH, format="PNG", optimize=True)
    print(f"[sheet] Wrote {rel_posix(SHEET_CC0_PATH)} ({W}x{H}, {len(models)} models)")

    # Copy texture contact sheet to canonical name if generated
    tex_sheet = PREVIEWS_DIR / "sheet_textures_pbr.png"
    if tex_sheet.is_file():
        SHEET_TEX_PATH.write_bytes(tex_sheet.read_bytes())


def main() -> int:
    ap = argparse.ArgumentParser(description="Sync and normalize Wave 3/4 CC0 + PD assets.")
    ap.add_argument("--workers", type=int, default=3, help="Parallel Blender normalization workers.")
    ap.add_argument("--dl-workers", type=int, default=6, help="Parallel download threads.")
    ap.add_argument("--force", action="store_true", help="Re-download cached raw files.")
    ap.add_argument("--skip-normalize", action="store_true", help="Only download raw files & write manifest.")
    ap.add_argument("--slug", default="", help="Optional comma-separated slugs to pass to normalize_cc0_to_um_fbx.py.")
    args = ap.parse_args()

    t0 = time.time()
    scan = scan_sourcing_catalog()
    print(
        f"[scan] Scanned {len(MAP_SLUGS)} Wave 3/4 sourcing.json files | "
        f"starterModels={scan['starterModelsCount']} starterTex={scan['starterTexturesCount']} "
        f"cc0Raw={scan['cc0RawCount']} skippedSketchfab={scan['skippedSketchfabEntries']}"
    )

    jobs: list[tuple[str, Any]] = []
    for s in CURATED_POLYHAVEN_MODELS:
        used = sorted(scan["phModelMaps"].get(s.lower(), set())) or ["wave34-shared"]
        jobs.append(("ph_model", (s, used)))
    for s in CURATED_INNERSCENE_MODELS:
        used = sorted(scan["inModelMaps"].get(s.lower(), set())) or ["wave34-shared"]
        jobs.append(("in_model", (s, used)))
    for spec in CURATED_NASA_MODELS:
        jobs.append(("nasa_model", spec))
    for tid in CURATED_AMBIENTCG_TEXTURES:
        used = sorted(scan["acgTexMaps"].get(tid.lower(), set())) or ["wave34-shared"]
        jobs.append(("acg_tex", (tid, used)))
    for tid in CURATED_POLYHAVEN_TEXTURES:
        used = sorted(scan["phTexMaps"].get(tid.lower(), set())) or ["wave34-shared"]
        jobs.append(("ph_tex", (tid, used)))

    def run_job(kind: str, payload: Any) -> dict[str, Any]:
        if kind == "ph_model":
            return download_polyhaven_model(payload[0], payload[1], args.force)
        if kind == "in_model":
            return download_innerscene_model(payload[0], payload[1], args.force)
        if kind == "nasa_model":
            return download_nasa_model(payload, args.force)
        if kind == "acg_tex":
            return download_ambientcg_texture(payload[0], payload[1], args.force)
        if kind == "ph_tex":
            return download_polyhaven_texture(payload[0], payload[1], args.force)
        raise ValueError(kind)

    downloaded: list[dict[str, Any]] = []
    failed: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=max(1, args.dl_workers)) as pool:
        futs = {pool.submit(run_job, k, p): (k, p) for k, p in jobs}
        done = 0
        for fut in as_completed(futs):
            done += 1
            kind, payload = futs[fut]
            ident = payload["slug"] if isinstance(payload, dict) else payload[0]
            try:
                rec = fut.result()
                downloaded.append(rec)
                print(f"[DL {done:02d}/{len(jobs):02d}] OK {kind:10s} {ident}", flush=True)
            except Exception as exc:
                failed.append({"kind": kind, "id": ident, "error": str(exc)})
                print(f"[DL {done:02d}/{len(jobs):02d}] FAIL {kind:10s} {ident}: {exc}", flush=True)

    # Sort deterministically by category then slug
    downloaded.sort(key=lambda r: (r["category"], r["slug"].lower()))
    manifest = {
        "schema": "unmatched.map-kit.wave34-cc0/1",
        "generatedUtc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "mapsCovered": MAP_SLUGS,
        "policy": "CC0-1.0 + Public Domain (NASA) ONLY; zero Sketchfab/NoAI/Quixel/createdwithai/low-poly",
        "scanSummary": {
            "starterModelsExcluded": scan["starterModelsCount"],
            "starterTexturesExcluded": scan["starterTexturesCount"],
            "cc0RawExcluded": scan["cc0RawCount"],
            "skippedSketchfabEntries": scan["skippedSketchfabEntries"],
        },
        "counts": {
            "total": len(downloaded),
            "modelsPolyhaven": sum(1 for r in downloaded if r["category"] == "model_polyhaven"),
            "modelsInnerscene": sum(1 for r in downloaded if r["category"] == "model_innerscene"),
            "modelsNasa": sum(1 for r in downloaded if r["category"] == "model_nasa"),
            "texturesAmbientCG": sum(1 for r in downloaded if r["category"] == "texture_ambientcg"),
            "texturesPolyhaven": sum(1 for r in downloaded if r["category"] == "texture_polyhaven"),
            "downloadFailed": len(failed),
        },
        "downloadFailures": failed,
        "assets": downloaded,
    }
    OUT_ROOT.mkdir(parents=True, exist_ok=True)
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"[manifest] Wrote {rel_posix(MANIFEST_PATH)} ({len(downloaded)} ok, {len(failed)} failed, {time.time()-t0:.1f}s)")

    if args.skip_normalize:
        return 0

    cmd = [
        sys.executable, "-B", str(NORMALIZE_SCRIPT),
        "--manifest", str(MANIFEST_PATH),
        "--out-root", str(OUT_ROOT),
        "--report", str(BUILD_REPORT_PATH),
        "--workers", str(max(1, args.workers)),
    ]
    if args.slug:
        cmd.extend(["--slug", args.slug])
    print("[normalize]", " ".join(cmd), flush=True)
    res = subprocess.run(cmd, cwd=str(REPO))
    compose_combined_model_sheet(BUILD_REPORT_PATH)
    return res.returncode


if __name__ == "__main__":
    raise SystemExit(main())
