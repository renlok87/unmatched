"""Download, verify, and catalog the MapKitLibrary Starter CC0 Pool (55 assets).

Reads the audited master catalog `docs/art-pipeline/map-kits/free-assets-master.json`
(matching `AUDIT-OVERVIEW.md` sections 3.2-3.4) and synchronizes:
  1. Top-25 Poly Haven CC0 3D models (2K glTF + 2K PBR maps + companion 2K PNG alpha/opacity maps)
  2. Top-20 new 2K CC0 PBR texture sets (15 AmbientCG 2K-JPG ZIPs + 5 Poly Haven 2K PNG sets)
  3. Top-10 shared Innerscene CC0 3D models (native GLB, or STEP CAD converted to GLB via cascadio)

All raw downloaded artifacts live in the gitignored cache `art/mapkit-library/raw/`.
Every file is SHA-256 verified and recorded in `docs/art-pipeline/map-kits/starter-cc0-manifest.json`
(`unmatched.map-kit.starter-cc0/1`). Zero hardcoded secrets; 100% CC0-1.0 only.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from hashlib import md5, sha256
import json
import os
from pathlib import Path
import struct
import sys
import time
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
import zipfile

REPO = Path(__file__).resolve().parents[3]
MASTER_CATALOG = REPO / "docs/art-pipeline/map-kits/free-assets-master.json"
MATERIAL_SOURCES = REPO / "docs/art-pipeline/material-library/sources.json"
SOHO_EXTERNAL = REPO / "docs/art-pipeline/evidence/soho-review-followup-2026-11-28/external-models.json"
MAPKIT_POLYHAVEN = REPO / "tools/art/map_surface/mapkit_polyhaven.json"
RAW_ROOT = REPO / "art/mapkit-library/raw"
MANIFEST_PATH = REPO / "docs/art-pipeline/map-kits/starter-cc0-manifest.json"

POLYHAVEN_TOP_N = 25
TEXTURES_TOP_N = 20
INNERSCENE_TOP_N = 10

USER_AGENT = "Unmatched-MapKit-StarterCC0/1.0 (local CC0 art pipeline)"
CC0_LICENSE = "CC0-1.0"
CC0_LICENSE_URL = "https://creativecommons.org/publicdomain/zero/1.0/"

# Ordered Poly Haven texture map keys to download at 2K PNG (fallback JPG).
# Native `nor_dx` is preferred so DirectX tangent normals require zero channel flip.
POLYHAVEN_TEX_MAP_KEYS = (
    ("Diffuse", "color"),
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

# File suffixes inside AmbientCG ZIPs to extract as PBR image maps.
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


def rel_posix(path: Path) -> str:
    return path.resolve().relative_to(REPO.resolve()).as_posix()


def hash_file(path: Path) -> tuple[str, str, int]:
    h256 = sha256()
    hmd5 = md5()
    total = 0
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(1024 * 1024)
            if not chunk:
                break
            h256.update(chunk)
            hmd5.update(chunk)
            total += len(chunk)
    return h256.hexdigest(), hmd5.hexdigest(), total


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
                time.sleep(min(12.0, 1.5 ** attempt))
    raise RuntimeError(f"GET JSON failed for {url}: {last_err}")


def download_file(
    url: str,
    dest: Path,
    *,
    expected_md5: str | None = None,
    expected_size: int | None = None,
    force: bool = False,
    retries: int = 4,
    timeout: int = 90,
) -> dict[str, Any]:
    """Stream-download `url` to `dest` atomically with retry, resumable skip, and hashing."""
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
                "contentDisposition": None,
            }

    part = dest.with_name(dest.name + ".part")
    last_err: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            req = Request(url, headers={"User-Agent": USER_AGENT})
            with urlopen(req, timeout=timeout) as resp:
                final_url = resp.geturl()
                cd = resp.headers.get("Content-Disposition")
                h256 = sha256()
                hmd5 = md5()
                written = 0
                with part.open("wb") as out:
                    while True:
                        chunk = resp.read(1024 * 1024)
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
                "contentDisposition": cd,
            }
        except (HTTPError, URLError, TimeoutError, OSError, RuntimeError) as exc:
            last_err = exc
            if part.exists():
                try:
                    part.unlink()
                except OSError:
                    pass
            if attempt < retries:
                time.sleep(min(15.0, 2.0 ** attempt))
    raise RuntimeError(f"Download failed after {retries} attempts for {url}: {last_err}")


def inspect_glb(glb_path: Path) -> dict[str, Any]:
    """Validate binary GLB header/chunks and summarize mesh, texture, and normal-map metadata."""
    raw = glb_path.read_bytes()
    if len(raw) < 20:
        raise ValueError(f"Truncated GLB (<20 bytes): {glb_path}")
    magic, version, total_len, json_len, json_type = struct.unpack_from("<4sIIII", raw, 0)
    if magic != b"glTF" or version != 2 or json_type != 0x4E4F534A:
        raise ValueError(f"Invalid GLB header at {glb_path}: magic={magic!r} ver={version}")
    if total_len != len(raw):
        raise ValueError(f"GLB length mismatch at {glb_path}: header={total_len}, file={len(raw)}")
    doc = json.loads(raw[20 : 20 + json_len].decode("utf-8"))

    materials = doc.get("materials", [])
    has_normal_map = any("normalTexture" in m for m in materials)
    has_texcoord0 = False
    tris = 0
    mins = [float("inf"), float("inf"), float("inf")]
    maxs = [float("-inf"), float("-inf"), float("-inf")]

    accessors = doc.get("accessors", [])
    for mesh in doc.get("meshes", []):
        for prim in mesh.get("primitives", []):
            attrs = prim.get("attributes", {})
            if "TEXCOORD_0" in attrs:
                has_texcoord0 = True
            if "POSITION" in attrs:
                pos_acc = accessors[attrs["POSITION"]]
                if "min" in pos_acc and "max" in pos_acc:
                    for i in range(3):
                        mins[i] = min(mins[i], float(pos_acc["min"][i]))
                        maxs[i] = max(maxs[i], float(pos_acc["max"][i]))
            if "indices" in prim:
                tris += int(accessors[prim["indices"]]["count"]) // 3
            elif "POSITION" in attrs:
                tris += int(accessors[attrs["POSITION"]]["count"]) // 3

    bounds_m = (
        [round(maxs[i] - mins[i], 4) for i in range(3)]
        if all(mins[i] < float("inf") and maxs[i] > float("-inf") for i in range(3))
        else None
    )
    return {
        "tris": tris,
        "meshes": len(doc.get("meshes", [])),
        "materials": len(materials),
        "textures": len(doc.get("textures", [])),
        "images": len(doc.get("images", [])),
        "hasNormalMap": has_normal_map,
        "hasTexcoord0": has_texcoord0,
        "boundsM": bounds_m,
    }


def inspect_gltf(gltf_path: Path) -> dict[str, Any]:
    """Validate glTF 2.0 JSON and confirm all referenced buffers and textures exist."""
    doc = json.loads(gltf_path.read_text(encoding="utf-8"))
    if doc.get("asset", {}).get("version") != "2.0":
        raise ValueError(f"Unsupported glTF version in {gltf_path}")
    missing: list[str] = []
    for buf in doc.get("buffers", []):
        uri = buf.get("uri")
        if uri and not uri.startswith("data:") and not (gltf_path.parent / uri).is_file():
            missing.append(uri)
    for img in doc.get("images", []):
        uri = img.get("uri")
        if uri and not uri.startswith("data:") and not (gltf_path.parent / uri).is_file():
            missing.append(uri)
    if missing:
        raise ValueError(f"Missing glTF referenced files for {gltf_path.name}: {missing}")
    materials = doc.get("materials", [])
    has_normal_map = any("normalTexture" in m for m in materials)
    return {
        "meshes": len(doc.get("meshes", [])),
        "materials": len(materials),
        "textures": len(doc.get("textures", [])),
        "images": len(doc.get("images", [])),
        "hasNormalMap": has_normal_map,
    }


def find_existing_repo_paths(category: str, slug: str, soho_ext: dict[str, Any]) -> list[str]:
    """Locate any already-imported UE assets or checked-in repo paths for this asset."""
    hits: list[str] = []
    ue_mk = REPO / "unreal/Unmatched/Content/EnvKit/MapKitLibrary"
    ue_soho_ph = REPO / "unreal/Unmatched/Content/EnvKit/Soho/PolyHaven"

    if category == "model_polyhaven":
        if (ue_mk / slug).exists():
            hits.append(rel_posix(ue_mk / slug))
        if (ue_soho_ph / slug).exists():
            hits.append(rel_posix(ue_soho_ph / slug))
    elif category == "model_innerscene":
        if slug == "arch-arched-entry-door-1c4aca9b" and (ue_mk / "arched_entry_door").exists():
            hits.append(rel_posix(ue_mk / "arched_entry_door"))

    if slug in soho_ext:
        pkg = soho_ext[slug].get("unrealPackage", "")
        if pkg.startswith("/Game/"):
            uasset = REPO / "unreal/Unmatched/Content" / (pkg.removeprefix("/Game/") + ".uasset")
            if uasset.exists():
                p = rel_posix(uasset)
                if p not in hits:
                    hits.append(p)
    return hits


def load_starter_catalog() -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], set[str]]:
    master = json.loads(MASTER_CATALOG.read_text(encoding="utf-8"))
    sources = json.loads(MATERIAL_SOURCES.read_text(encoding="utf-8"))
    existing_tex_ids = {s["id"].lower() for s in sources.get("sets", [])}

    polyhaven = master["deduplicatedModels"]["polyhaven"][:POLYHAVEN_TOP_N]
    textures = master["deduplicatedNewPbrTextures"][:TEXTURES_TOP_N]
    innerscene = master["deduplicatedModels"]["innerscene"][:INNERSCENE_TOP_N]

    if len(polyhaven) != POLYHAVEN_TOP_N:
        raise RuntimeError(f"Expected {POLYHAVEN_TOP_N} Poly Haven models, got {len(polyhaven)}")
    if len(textures) != TEXTURES_TOP_N:
        raise RuntimeError(f"Expected {TEXTURES_TOP_N} textures, got {len(textures)}")
    if len(innerscene) != INNERSCENE_TOP_N:
        raise RuntimeError(f"Expected {INNERSCENE_TOP_N} Innerscene models, got {len(innerscene)}")

    for item in polyhaven + textures + innerscene:
        lic = item.get("license", "")
        if "CC0" not in lic.upper():
            raise RuntimeError(f"Non-CC0 asset blocked: {item}")

    for tex in textures:
        if tex["assetId"].lower() in existing_tex_ids:
            raise RuntimeError(f"Duplicate texture with material-library/sources.json: {tex['assetId']}")

    return polyhaven, textures, innerscene, existing_tex_ids


def sync_polyhaven_model(item: dict[str, Any], soho_ext: dict[str, Any], *, force: bool) -> dict[str, Any]:
    slug = item["slugOrId"]
    existing_paths = find_existing_repo_paths("model_polyhaven", slug, soho_ext)
    raw_dir = RAW_ROOT / "polyhaven-models" / slug

    meta = http_fetch_json(f"https://api.polyhaven.com/files/{slug}")
    gltf_section = meta.get("gltf", {})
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

    # Fetch companion 2K PNG alpha / opacity maps for foliage & lantern glass cutouts.
    companion_alpha_names: list[str] = []
    seen_rel_names = {d[0] for d in downloads}
    for api_key, val in sorted(meta.items()):
        low_key = api_key.lower()
        if not isinstance(val, dict):
            continue
        if not ("alpha" in low_key or "opacity" in low_key):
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
        if rel_name not in seen_rel_names:
            seen_rel_names.add(rel_name)
            downloads.append((rel_name, "companion_alpha", entry["url"], entry.get("md5"), entry.get("size")))
            companion_alpha_names.append(rel_name)

    files_meta: list[dict[str, Any]] = []
    primary_meta: dict[str, Any] | None = None
    companion_alpha_paths: list[str] = []

    for rel_name, role, url, exp_md5, exp_size in downloads:
        dest = (raw_dir / rel_name).resolve()
        if not dest.is_relative_to(raw_dir.resolve()):
            raise ValueError(f"Unsafe relative path {rel_name} for {slug}")
        if urlsplit(url).hostname != "dl.polyhaven.org":
            raise ValueError(f"Unexpected Poly Haven host for {slug}: {url}")
        rec = download_file(url, dest, expected_md5=exp_md5, expected_size=exp_size, force=force)
        entry_out = {
            "path": rec["path"],
            "role": role,
            "url": url,
            "bytes": rec["bytes"],
            "sha256": rec["sha256"],
            "md5": rec["md5"],
        }
        files_meta.append(entry_out)
        if role == "gltf":
            primary_meta = entry_out
        elif role == "companion_alpha":
            companion_alpha_paths.append(rec["path"])

    assert primary_meta is not None
    gltf_stats = inspect_gltf(raw_dir / gltf_filename)
    if has_nor_gl:
        normal_conv = "gl"
    elif has_nor_dx:
        normal_conv = "dx"
    elif gltf_stats["hasNormalMap"]:
        normal_conv = "gl"
    else:
        normal_conv = "none"

    return {
        "key": f"polyhaven:{slug}",
        "category": "model_polyhaven",
        "slug": slug,
        "title": item["title"],
        "author": item.get("author", "Poly Haven"),
        "license": CC0_LICENSE,
        "licenseUrl": CC0_LICENSE_URL,
        "sourceUrl": item["url"],
        "downloadUrl": primary_meta["url"],
        "resolution": level,
        "alreadyInRepoPath": existing_paths[0] if existing_paths else None,
        "alreadyInRepoPaths": existing_paths,
        "rawLocalPath": primary_meta["path"],
        "rawDir": rel_posix(raw_dir),
        "sha256": primary_meta["sha256"],
        "bytes": primary_meta["bytes"],
        "totalBytes": sum(f["bytes"] for f in files_meta),
        "usedByMaps": sorted(item["usedByMaps"]),
        "mapCount": item["mapCount"],
        "normalConvention": normal_conv,
        "companionAlphaMaps": companion_alpha_paths,
        "gltfStats": gltf_stats,
        "files": files_meta,
        "status": "downloaded",
    }


def sync_ambientcg_texture(item: dict[str, Any], *, force: bool) -> dict[str, Any]:
    asset_id = item["assetId"]
    raw_dir = RAW_ROOT / "textures-ambientcg" / asset_id
    zip_name = f"{asset_id}_2K-JPG.zip"
    zip_path = raw_dir / zip_name
    dl_url = f"https://ambientcg.com/get?file={zip_name}"

    rec = download_file(dl_url, zip_path, force=force)

    extracted_dir = raw_dir / "extracted"
    extracted_dir.mkdir(parents=True, exist_ok=True)
    files_meta: list[dict[str, Any]] = [
        {
            "path": rec["path"],
            "role": "archive_zip",
            "url": dl_url,
            "bytes": rec["bytes"],
            "sha256": rec["sha256"],
            "md5": rec["md5"],
        }
    ]
    maps: dict[str, str] = {}

    with zipfile.ZipFile(zip_path, "r") as zf:
        bad = zf.testzip()
        if bad is not None:
            raise RuntimeError(f"Corrupt ZIP entry {bad} in {zip_path}")
        for member in sorted(zf.namelist()):
            if member.endswith("/"):
                continue
            base = Path(member).name
            matched_role: str | None = None
            for pattern, role in AMBIENTCG_MAP_PATTERNS:
                if pattern in base and base.lower().endswith((".jpg", ".jpeg", ".png")):
                    matched_role = role
                    break
            if matched_role is None:
                continue
            out_path = (extracted_dir / base).resolve()
            if not out_path.is_relative_to(extracted_dir.resolve()):
                raise ValueError(f"Unsafe ZIP member {member}")
            if force or not out_path.is_file():
                out_path.write_bytes(zf.read(member))
            f_sha, f_md5, f_bytes = hash_file(out_path)
            rel = rel_posix(out_path)
            maps[matched_role] = rel
            files_meta.append(
                {
                    "path": rel,
                    "role": f"map_{matched_role}",
                    "url": dl_url,
                    "bytes": f_bytes,
                    "sha256": f_sha,
                    "md5": f_md5,
                }
            )

    if "normal_dx" in maps:
        maps["normal"] = maps["normal_dx"]
        normal_conv = "dx"
    elif "normal_gl" in maps:
        maps["normal"] = maps["normal_gl"]
        normal_conv = "gl"
    else:
        normal_conv = "none"

    if "color" not in maps:
        raise RuntimeError(f"AmbientCG texture {asset_id} missing Color map after extract: {maps}")

    return {
        "key": f"ambientcg:{asset_id}",
        "category": "texture_ambientcg",
        "slug": asset_id,
        "title": item.get("title", asset_id),
        "author": item.get("author", "AmbientCG"),
        "license": CC0_LICENSE,
        "licenseUrl": CC0_LICENSE_URL,
        "sourceUrl": item["url"],
        "downloadUrl": dl_url,
        "resolution": "2k",
        "alreadyInRepoPath": None,
        "alreadyInRepoPaths": [],
        "rawLocalPath": rec["path"],
        "rawDir": rel_posix(raw_dir),
        "extractedDir": rel_posix(extracted_dir),
        "sha256": rec["sha256"],
        "bytes": rec["bytes"],
        "totalBytes": sum(f["bytes"] for f in files_meta),
        "usedByMaps": sorted(item["usedByMaps"]),
        "mapCount": item["mapCount"],
        "normalConvention": normal_conv,
        "maps": maps,
        "files": files_meta,
        "status": "downloaded",
    }


def sync_polyhaven_texture(item: dict[str, Any], *, force: bool) -> dict[str, Any]:
    slug = item["assetId"]
    raw_dir = RAW_ROOT / "textures-polyhaven" / slug
    meta = http_fetch_json(f"https://api.polyhaven.com/files/{slug}")

    files_meta: list[dict[str, Any]] = []
    maps: dict[str, str] = {}
    primary_meta: dict[str, Any] | None = None
    normal_conv = "none"

    for api_key, map_role in POLYHAVEN_TEX_MAP_KEYS:
        block = meta.get(api_key)
        if not isinstance(block, dict):
            continue
        res_block = block.get("2k") or block.get("1k")
        if not isinstance(res_block, dict):
            continue
        fmt = "png" if "png" in res_block else ("jpg" if "jpg" in res_block else None)
        if fmt is None:
            continue
        entry = res_block[fmt]
        url = entry["url"]
        if urlsplit(url).hostname != "dl.polyhaven.org":
            raise ValueError(f"Unexpected Poly Haven texture host for {slug}: {url}")
        fname = Path(urlsplit(url).path).name
        dest = raw_dir / fname
        rec = download_file(
            url,
            dest,
            expected_md5=entry.get("md5"),
            expected_size=entry.get("size"),
            force=force,
        )
        file_rec = {
            "path": rec["path"],
            "role": f"map_{map_role}",
            "url": url,
            "bytes": rec["bytes"],
            "sha256": rec["sha256"],
            "md5": rec["md5"],
        }
        files_meta.append(file_rec)
        if map_role not in maps:
            maps[map_role] = rec["path"]
        if api_key == "nor_dx":
            maps["normal_dx"] = rec["path"]
            normal_conv = "dx"
        if map_role == "color" and primary_meta is None:
            primary_meta = file_rec

    # Fallback to nor_gl only if nor_dx was absent.
    if normal_conv == "none" and isinstance(meta.get("nor_gl"), dict):
        res_block = meta["nor_gl"].get("2k") or meta["nor_gl"].get("1k")
        if isinstance(res_block, dict):
            fmt = "png" if "png" in res_block else ("jpg" if "jpg" in res_block else None)
            if fmt:
                entry = res_block[fmt]
                url = entry["url"]
                fname = Path(urlsplit(url).path).name
                rec = download_file(
                    url,
                    raw_dir / fname,
                    expected_md5=entry.get("md5"),
                    expected_size=entry.get("size"),
                    force=force,
                )
                files_meta.append(
                    {
                        "path": rec["path"],
                        "role": "map_normal",
                        "url": url,
                        "bytes": rec["bytes"],
                        "sha256": rec["sha256"],
                        "md5": rec["md5"],
                    }
                )
                maps["normal"] = rec["path"]
                maps["normal_gl"] = rec["path"]
                normal_conv = "gl"

    if primary_meta is None:
        raise RuntimeError(f"Poly Haven texture {slug} missing Diffuse/Color map")

    return {
        "key": f"polyhaven_texture:{slug}",
        "category": "texture_polyhaven",
        "slug": slug,
        "title": item.get("title", slug),
        "author": item.get("author", "Poly Haven"),
        "license": CC0_LICENSE,
        "licenseUrl": CC0_LICENSE_URL,
        "sourceUrl": item["url"],
        "downloadUrl": primary_meta["url"],
        "resolution": "2k",
        "alreadyInRepoPath": None,
        "alreadyInRepoPaths": [],
        "rawLocalPath": primary_meta["path"],
        "rawDir": rel_posix(raw_dir),
        "sha256": primary_meta["sha256"],
        "bytes": primary_meta["bytes"],
        "totalBytes": sum(f["bytes"] for f in files_meta),
        "usedByMaps": sorted(item["usedByMaps"]),
        "mapCount": item["mapCount"],
        "normalConvention": normal_conv,
        "maps": maps,
        "files": files_meta,
        "status": "downloaded",
    }


def convert_step_to_glb(step_path: Path, glb_path: Path, *, force: bool) -> dict[str, Any]:
    """Convert an ISO-10303-21 STEP CAD solid (mm) to a real-world meters GLB via cascadio."""
    if not glb_path.is_file() or force:
        try:
            import cascadio  # type: ignore[import-not-found]
        except ImportError as exc:
            raise RuntimeError(
                f"{step_path.name} is a STEP CAD model requiring `cascadio` to convert to GLB "
                f"(install with: pip install --user cascadio)"
            ) from exc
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
    return {
        "path": rel_posix(glb_path),
        "role": "converted_glb",
        "url": None,
        "bytes": g_bytes,
        "sha256": g_sha,
        "md5": g_md5,
    }


def sync_innerscene_model(item: dict[str, Any], soho_ext: dict[str, Any], *, force: bool) -> dict[str, Any]:
    slug = item["slugOrId"]
    existing_paths = find_existing_repo_paths("model_innerscene", slug, soho_ext)
    raw_dir = RAW_ROOT / "innerscene-models" / slug
    dl_url = f"https://www.innerscene.com/api/library/{slug}/download"

    # Download into a staging file first so we detect GLB vs STEP by magic bytes.
    raw_dir.mkdir(parents=True, exist_ok=True)
    probe_glb = raw_dir / f"{slug}.glb"
    probe_step = raw_dir / f"{slug}.step"

    if not force and probe_glb.is_file():
        # Check if an earlier run already downloaded native GLB or STEP+GLB.
        if probe_step.is_file():
            step_sha, step_md5, step_bytes = hash_file(probe_step)
            glb_sha, glb_md5, glb_bytes = hash_file(probe_glb)
            mesh_stats = inspect_glb(probe_glb)
            files_meta = [
                {
                    "path": rel_posix(probe_step),
                    "role": "source_step",
                    "url": dl_url,
                    "bytes": step_bytes,
                    "sha256": step_sha,
                    "md5": step_md5,
                },
                {
                    "path": rel_posix(probe_glb),
                    "role": "converted_glb",
                    "url": None,
                    "bytes": glb_bytes,
                    "sha256": glb_sha,
                    "md5": glb_md5,
                },
            ]
            return {
                "key": f"innerscene:{slug}",
                "category": "model_innerscene",
                "slug": slug,
                "title": item["title"],
                "author": item.get("author", "Innerscene"),
                "license": CC0_LICENSE,
                "licenseUrl": CC0_LICENSE_URL,
                "sourceUrl": item["url"],
                "downloadUrl": dl_url,
                "sourceFormat": "step_converted_to_glb",
                "extractionNote": (
                    "Innerscene serves this CAD part as ISO-10303-21 STEP (mm); converted to meters-scale "
                    "binary GLB via cascadio.step_to_glb (tol_linear=0.15, tol_angular=0.35, include_materials=True). "
                    "CAD meshes lack TEXCOORD_0 so Blender normalization generates UVMap."
                ),
                "alreadyInRepoPath": existing_paths[0] if existing_paths else None,
                "alreadyInRepoPaths": existing_paths,
                "rawLocalPath": rel_posix(probe_glb),
                "rawDir": rel_posix(raw_dir),
                "sha256": glb_sha,
                "bytes": glb_bytes,
                "totalBytes": step_bytes + glb_bytes,
                "usedByMaps": sorted(item["usedByMaps"]),
                "mapCount": item["mapCount"],
                "normalConvention": "gl" if mesh_stats["hasNormalMap"] else "none",
                "meshStats": mesh_stats,
                "files": files_meta,
                "status": "downloaded",
            }
        else:
            glb_sha, glb_md5, glb_bytes = hash_file(probe_glb)
            mesh_stats = inspect_glb(probe_glb)
            files_meta = [
                {
                    "path": rel_posix(probe_glb),
                    "role": "glb",
                    "url": dl_url,
                    "bytes": glb_bytes,
                    "sha256": glb_sha,
                    "md5": glb_md5,
                }
            ]
            return {
                "key": f"innerscene:{slug}",
                "category": "model_innerscene",
                "slug": slug,
                "title": item["title"],
                "author": item.get("author", "Innerscene"),
                "license": CC0_LICENSE,
                "licenseUrl": CC0_LICENSE_URL,
                "sourceUrl": item["url"],
                "downloadUrl": dl_url,
                "sourceFormat": "glb",
                "extractionNote": None,
                "alreadyInRepoPath": existing_paths[0] if existing_paths else None,
                "alreadyInRepoPaths": existing_paths,
                "rawLocalPath": rel_posix(probe_glb),
                "rawDir": rel_posix(raw_dir),
                "sha256": glb_sha,
                "bytes": glb_bytes,
                "totalBytes": glb_bytes,
                "usedByMaps": sorted(item["usedByMaps"]),
                "mapCount": item["mapCount"],
                "normalConvention": "gl" if mesh_stats["hasNormalMap"] else "none",
                "meshStats": mesh_stats,
                "files": files_meta,
                "status": "downloaded",
            }

    staging = raw_dir / f"{slug}.download"
    rec = download_file(dl_url, staging, force=True)
    with staging.open("rb") as fh:
        head = fh.read(16)

    files_meta = []
    if head.startswith(b"glTF"):
        staging.replace(probe_glb)
        mesh_stats = inspect_glb(probe_glb)
        files_meta.append(
            {
                "path": rel_posix(probe_glb),
                "role": "glb",
                "url": dl_url,
                "finalUrl": rec["finalUrl"],
                "bytes": rec["bytes"],
                "sha256": rec["sha256"],
                "md5": rec["md5"],
            }
        )
        source_format = "glb"
        extraction_note = None
        primary_path = probe_glb
        primary_sha = rec["sha256"]
        primary_bytes = rec["bytes"]
    elif head.startswith(b"ISO-10303-21"):
        staging.replace(probe_step)
        files_meta.append(
            {
                "path": rel_posix(probe_step),
                "role": "source_step",
                "url": dl_url,
                "finalUrl": rec["finalUrl"],
                "bytes": rec["bytes"],
                "sha256": rec["sha256"],
                "md5": rec["md5"],
            }
        )
        glb_rec = convert_step_to_glb(probe_step, probe_glb, force=True)
        mesh_stats = inspect_glb(probe_glb)
        files_meta.append(glb_rec)
        source_format = "step_converted_to_glb"
        extraction_note = (
            "Innerscene serves this CAD part as ISO-10303-21 STEP (mm); converted to meters-scale "
            "binary GLB via cascadio.step_to_glb (tol_linear=0.15, tol_angular=0.35, include_materials=True). "
            "CAD meshes lack TEXCOORD_0 so Blender normalization generates UVMap."
        )
        primary_path = probe_glb
        primary_sha = glb_rec["sha256"]
        primary_bytes = glb_rec["bytes"]
    else:
        staging.unlink(missing_ok=True)
        raise RuntimeError(f"Unsupported Innerscene payload for {slug}: magic={head!r}")

    return {
        "key": f"innerscene:{slug}",
        "category": "model_innerscene",
        "slug": slug,
        "title": item["title"],
        "author": item.get("author", "Innerscene"),
        "license": CC0_LICENSE,
        "licenseUrl": CC0_LICENSE_URL,
        "sourceUrl": item["url"],
        "downloadUrl": dl_url,
        "sourceFormat": source_format,
        "extractionNote": extraction_note,
        "alreadyInRepoPath": existing_paths[0] if existing_paths else None,
        "alreadyInRepoPaths": existing_paths,
        "rawLocalPath": rel_posix(primary_path),
        "rawDir": rel_posix(raw_dir),
        "sha256": primary_sha,
        "bytes": primary_bytes,
        "totalBytes": sum(f["bytes"] for f in files_meta),
        "usedByMaps": sorted(item["usedByMaps"]),
        "mapCount": item["mapCount"],
        "normalConvention": "gl" if mesh_stats["hasNormalMap"] else "none",
        "meshStats": mesh_stats,
        "files": files_meta,
        "status": "downloaded",
    }


def write_manifest(assets: list[dict[str, Any]]) -> dict[str, Any]:
    by_cat: dict[str, int] = {}
    by_status: dict[str, int] = {}
    by_norm: dict[str, int] = {}
    already_in_repo = 0
    total_files = 0
    total_bytes = 0

    for a in assets:
        by_cat[a["category"]] = by_cat.get(a["category"], 0) + 1
        by_status[a["status"]] = by_status.get(a["status"], 0) + 1
        nc = a.get("normalConvention", "none")
        by_norm[nc] = by_norm.get(nc, 0) + 1
        if a.get("alreadyInRepoPath"):
            already_in_repo += 1
        total_files += len(a.get("files", []))
        total_bytes += int(a.get("totalBytes", a.get("bytes", 0)))

    manifest = {
        "schema": "unmatched.map-kit.starter-cc0/1",
        "generatedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "sourceCatalog": "docs/art-pipeline/map-kits/free-assets-master.json",
        "auditReference": "docs/art-pipeline/map-kits/AUDIT-OVERVIEW.md#3",
        "rawRoot": "art/mapkit-library/raw",
        "licensePolicy": (
            "100% CC0-1.0 only (0 NoAI, 0 duplicates with docs/art-pipeline/material-library/sources.json)"
        ),
        "summary": {
            "totalAssets": len(assets),
            "byCategory": by_cat,
            "byStatus": by_status,
            "alreadyInRepoCount": already_in_repo,
            "normalConventionCounts": by_norm,
            "totalFiles": total_files,
            "totalBytes": total_bytes,
            "totalMB": round(total_bytes / (1024 * 1024), 2),
        },
        "assets": assets,
    }
    MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return manifest


def verify_manifest() -> int:
    if not MANIFEST_PATH.is_file():
        print(f"ERROR: Manifest not found: {MANIFEST_PATH}", file=sys.stderr)
        return 1

    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    sources = json.loads(MATERIAL_SOURCES.read_text(encoding="utf-8"))
    existing_tex_ids = {s["id"].lower() for s in sources.get("sets", [])}

    errors: list[str] = []
    if manifest.get("schema") != "unmatched.map-kit.starter-cc0/1":
        errors.append(f"Unexpected schema: {manifest.get('schema')}")

    assets = manifest.get("assets", [])
    expected_total = POLYHAVEN_TOP_N + TEXTURES_TOP_N + INNERSCENE_TOP_N
    if len(assets) != expected_total:
        errors.append(f"Expected {expected_total} assets, found {len(assets)}")

    checked_files = 0
    for item in assets:
        key = item.get("key", "<unknown>")
        if item.get("license") != CC0_LICENSE:
            errors.append(f"{key}: invalid license {item.get('license')!r}")
        if item.get("status") not in ("downloaded", "reused_existing"):
            errors.append(f"{key}: bad status {item.get('status')!r}")
            continue
        if item.get("category") in ("texture_ambientcg", "texture_polyhaven"):
            if item.get("slug", "").lower() in existing_tex_ids:
                errors.append(f"{key}: duplicates material-library/sources.json")
        if item.get("normalConvention") not in ("gl", "dx", "none"):
            errors.append(f"{key}: invalid normalConvention {item.get('normalConvention')!r}")

        raw_path = REPO / item["rawLocalPath"]
        if not raw_path.is_file():
            errors.append(f"{key}: missing rawLocalPath {item['rawLocalPath']}")
            continue
        got_sha, _, got_bytes = hash_file(raw_path)
        if got_sha != item["sha256"] or got_bytes != item["bytes"]:
            errors.append(
                f"{key}: rawLocalPath checksum mismatch (got {got_bytes}B {got_sha[:12]}, "
                f"expected {item['bytes']}B {item['sha256'][:12]})"
            )

        # Format integrity checks
        try:
            if item["category"] == "model_polyhaven":
                inspect_gltf(raw_path)
            elif item["category"] == "model_innerscene":
                inspect_glb(raw_path)
            elif item["category"] == "texture_ambientcg":
                with zipfile.ZipFile(raw_path, "r") as zf:
                    if zf.testzip() is not None:
                        errors.append(f"{key}: corrupt ZIP {item['rawLocalPath']}")
        except Exception as exc:
            errors.append(f"{key}: format check failed: {exc}")

        for f in item.get("files", []):
            fp = REPO / f["path"]
            if not fp.is_file():
                errors.append(f"{key}: missing file {f['path']}")
                continue
            f_sha, _, f_bytes = hash_file(fp)
            if f_sha != f["sha256"] or f_bytes != f["bytes"]:
                errors.append(f"{key}: checksum mismatch on {f['path']}")
            checked_files += 1

    if errors:
        print(f"VERIFY FAILED ({len(errors)} errors):", file=sys.stderr)
        for e in errors[:50]:
            print(f"  - {e}", file=sys.stderr)
        return 1

    s = manifest["summary"]
    print(
        f"VERIFY PASS: {s['totalAssets']} assets ({s['byCategory']}), "
        f"{checked_files} files verified on disk, {s['totalMB']} MB, 100% CC0-1.0, 0 duplicates."
    )
    return 0


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="Print planned downloads without writing files.")
    parser.add_argument("--verify", action="store_true", help="Verify starter-cc0-manifest.json and all files on disk.")
    parser.add_argument(
        "--only",
        choices=("polyhaven", "textures", "innerscene"),
        action="append",
        help="Restrict sync to one or more groups (can be repeated).",
    )
    parser.add_argument("--workers", type=int, default=6, help="Max concurrent download workers (default: 6).")
    parser.add_argument("--force", action="store_true", help="Re-download and re-extract even if cached files match.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.verify:
        return verify_manifest()

    polyhaven, textures, innerscene, _ = load_starter_catalog()
    soho_ext = {
        m["key"]: m
        for m in json.loads(SOHO_EXTERNAL.read_text(encoding="utf-8")).get("models", [])
    }

    selected = set(args.only) if args.only else {"polyhaven", "textures", "innerscene"}

    if args.dry_run:
        print(f"DRY RUN — Master catalog: {rel_posix(MASTER_CATALOG)}")
        print(f"Raw cache root: {rel_posix(RAW_ROOT)}")
        if "polyhaven" in selected:
            print(f"\n[polyhaven] {len(polyhaven)} models (2K glTF + 2K PBR + companion PNG alphas):")
            for i, m in enumerate(polyhaven, 1):
                ex = find_existing_repo_paths("model_polyhaven", m["slugOrId"], soho_ext)
                tag = f" [in-repo: {ex[0]}]" if ex else ""
                print(f"  {i:2d}. {m['slugOrId']} ({m['mapCount']} maps){tag}")
        if "textures" in selected:
            print(f"\n[textures] {len(textures)} new 2K CC0 PBR texture sets (0 duplicates with sources.json):")
            for i, t in enumerate(textures, 1):
                print(f"  {i:2d}. {t['assetId']} ({t['sourceLibrary']}, {t['mapCount']} maps)")
        if "innerscene" in selected:
            print(f"\n[innerscene] {len(innerscene)} shared CC0 models:")
            for i, m in enumerate(innerscene, 1):
                ex = find_existing_repo_paths("model_innerscene", m["slugOrId"], soho_ext)
                tag = f" [in-repo: {ex[0]}]" if ex else ""
                print(f"  {i:2d}. {m['slugOrId']} ({m['mapCount']} maps){tag}")
        return 0

    # Ensure scoped .gitignore exists inside raw cache so raw files stay out of git.
    RAW_ROOT.mkdir(parents=True, exist_ok=True)
    raw_gitignore = RAW_ROOT / ".gitignore"
    if not raw_gitignore.is_file():
        raw_gitignore.write_text(
            "# Raw downloaded CC0 source archives, glTF/GLB/STEP models, and 2K PBR maps.\n"
            "# Reproducible via tools/art/map_surface/sync_starter_cc0_pool.py; SHA-256 hashes live in\n"
            "# docs/art-pipeline/map-kits/starter-cc0-manifest.json (ENV-U3).\n"
            "*\n!.gitignore\n",
            encoding="utf-8",
            newline="\n",
        )

    existing_by_key: dict[str, dict[str, Any]] = {}
    if MANIFEST_PATH.is_file():
        try:
            prev = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
            for a in prev.get("assets", []):
                existing_by_key[a["key"]] = a
        except Exception:
            pass

    # Build ordered work list preserving canonical AUDIT-OVERVIEW §3.2 -> §3.3 -> §3.4 order.
    ordered_specs: list[tuple[str, str, dict[str, Any]]] = []
    for m in polyhaven:
        ordered_specs.append(("polyhaven", f"polyhaven:{m['slugOrId']}", m))
    for t in textures:
        k = f"ambientcg:{t['assetId']}" if t["sourceLibrary"] == "ambientcg" else f"polyhaven_texture:{t['assetId']}"
        ordered_specs.append(("textures", k, t))
    for m in innerscene:
        ordered_specs.append(("innerscene", f"innerscene:{m['slugOrId']}", m))

    results: dict[str, dict[str, Any]] = {}
    jobs: list[tuple[str, str, dict[str, Any]]] = []
    for group, key, item in ordered_specs:
        if group in selected:
            jobs.append((group, key, item))
        elif key in existing_by_key:
            results[key] = existing_by_key[key]

    def run_job(job: tuple[str, str, dict[str, Any]]) -> tuple[str, dict[str, Any]]:
        group, key, item = job
        try:
            if group == "polyhaven":
                return key, sync_polyhaven_model(item, soho_ext, force=args.force)
            if group == "textures":
                if item["sourceLibrary"] == "ambientcg":
                    return key, sync_ambientcg_texture(item, force=args.force)
                return key, sync_polyhaven_texture(item, force=args.force)
            return key, sync_innerscene_model(item, soho_ext, force=args.force)
        except Exception as exc:
            slug = item.get("slugOrId") or item.get("assetId")
            cat = (
                "model_polyhaven"
                if group == "polyhaven"
                else (
                    "model_innerscene"
                    if group == "innerscene"
                    else ("texture_ambientcg" if item["sourceLibrary"] == "ambientcg" else "texture_polyhaven")
                )
            )
            return key, {
                "key": key,
                "category": cat,
                "slug": slug,
                "title": item.get("title", slug),
                "author": item.get("author", ""),
                "license": CC0_LICENSE,
                "licenseUrl": CC0_LICENSE_URL,
                "sourceUrl": item["url"],
                "downloadUrl": None,
                "alreadyInRepoPath": None,
                "rawLocalPath": None,
                "sha256": None,
                "bytes": 0,
                "totalBytes": 0,
                "usedByMaps": sorted(item["usedByMaps"]),
                "mapCount": item["mapCount"],
                "normalConvention": "none",
                "files": [],
                "status": "failed",
                "error": str(exc),
            }

    t0 = time.monotonic()
    done_count = 0
    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        futs = {pool.submit(run_job, job): job for job in jobs}
        for fut in as_completed(futs):
            key, rec = fut.result()
            results[key] = rec
            done_count += 1
            mb = rec.get("totalBytes", 0) / (1024 * 1024)
            st = rec["status"]
            extra = f" ERROR={rec.get('error')}" if st == "failed" else f" {mb:.2f}MB norm={rec['normalConvention']}"
            print(f"[{done_count:2d}/{len(jobs)}] {key:62s} {st}{extra}", flush=True)

    ordered_assets = [results[key] for _, key, _ in ordered_specs if key in results]
    manifest = write_manifest(ordered_assets)
    elapsed = time.monotonic() - t0
    s = manifest["summary"]
    print(
        f"\nCompleted in {elapsed:.1f}s: {s['totalAssets']} assets "
        f"({s['byCategory']}), status={s['byStatus']}, {s['totalFiles']} files, {s['totalMB']} MB."
    )
    print(f"Manifest written to {rel_posix(MANIFEST_PATH)}")
    failed = s["byStatus"].get("failed", 0)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
