"""Idempotent Unreal Engine 5.9 importer & verifier for all 55 normalized Starter CC0 assets.

Reads:
  docs/art-pipeline/map-kits/starter-cc0-build-report.json  (unmatched.map-kit.starter-cc0-build/1)
  docs/art-pipeline/map-kits/starter-cc0-manifest.json      (unmatched.map-kit.starter-cc0/1)

Produces under /Game/EnvKit/MapKitLibrary/StarterCC0/:
  Masters/M_MK_StarterPBR
  Masters/M_MK_StarterPBR_Masked
  Masters/M_MK_StarterPBR_Translucent
  Models/<Slug>/SM_MK_<PascalSlug>
  Models/<Slug>/MI_MK_<PascalSlug>[_<Slot>]
  Models/<Slug>/T_MK_<PascalSlug>[_<Slot>]_{BC,N,ORM}
  Materials/<Id>/MI_PBR_<Id>
  Materials/<Id>/T_PBR_<Id>_{BC,N,ORM}

Writes verification report:
  docs/art-pipeline/map-kits/starter-cc0-ue5-import-report.json (unmatched.map-kit.starter-cc0-ue5/1)

Usage:
  Plain Python source pre-check (no UE):
    python -B tools/art/map_surface/import_starter_cc0_ue5.py --check
  Plain Python launcher (invokes headless UnrealEditor-Cmd.exe):
    python -B tools/art/map_surface/import_starter_cc0_ue5.py --run-ue [--slugs a,b] [--force]
  Direct inside UnrealEditor-Cmd.exe:
    UnrealEditor-Cmd.exe <repo>/unreal/Unmatched/Unmatched.uproject -run=pythonscript
        -script="<repo>/tools/art/map_surface/import_starter_cc0_ue5.py" -unattended -nosplash -nullrhi
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import struct
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

try:
    import unreal as u  # type: ignore
except ImportError:
    u = None
if u is not None and not hasattr(u, "EditorAssetLibrary"):
    u = None

HERE = Path(__file__).resolve()
REPO = HERE.parents[3]
UPROJECT = REPO / "unreal" / "Unmatched" / "Unmatched.uproject"
CONTENT_DIR = REPO / "unreal" / "Unmatched" / "Content"
BUILD_REPORT_PATH = REPO / "docs" / "art-pipeline" / "map-kits" / "starter-cc0-build-report.json"
MANIFEST_PATH = REPO / "docs" / "art-pipeline" / "map-kits" / "starter-cc0-manifest.json"
DEFAULT_OUT_REPORT = REPO / "docs" / "art-pipeline" / "map-kits" / "starter-cc0-ue5-import-report.json"

UE_ROOT = "/Game/EnvKit/MapKitLibrary/StarterCC0"
MASTERS_FOLDER = f"{UE_ROOT}/Masters"
MODELS_FOLDER = f"{UE_ROOT}/Models"
MATERIALS_FOLDER = f"{UE_ROOT}/Materials"

MASTER_OPAQUE = f"{MASTERS_FOLDER}/M_MK_StarterPBR"
MASTER_MASKED = f"{MASTERS_FOLDER}/M_MK_StarterPBR_Masked"
MASTER_TRANSLUCENT = f"{MASTERS_FOLDER}/M_MK_StarterPBR_Translucent"

DEFAULT_TEX = {
    "BC": "/Game/UM/Materials/Textures/T_UM_Default_BC",
    "N": "/Game/UM/Materials/Textures/T_UM_Default_N",
    "ORM": "/Game/UM/Materials/Textures/T_UM_Default_ORM",
}

TEX_PARAMS = {"BC": "BaseColorTexture", "N": "NormalTexture", "ORM": "ORMTexture"}

SCHEMA_OUT = "unmatched.map-kit.starter-cc0-ue5/1"
SHA_TAG = "StarterCC0SourceSha256"
SPEC_TAG = "StarterCC0SpecSha256"
GRAPH_TAG = "StarterCC0GraphVersion"
GRAPH_VERSION = "starter-pbr-v1"
IMPORTER_VERSION = "starter-cc0-ue5-v1"

# Max UE package path budget for texture/MI assets so Interchange never silently middle-truncates
# asset names (~160-char UE Interchange clamp) and disk paths stay safely under MAX_PATH.
MAX_AUX_PKG_PATH = 148
MAX_AUX_DISK_PATH = 224

# Fallback UE 5.9 search paths
DEFAULT_UE_CANDIDATES = (
    Path(r"C:\Program Files\Epic Games\UE_5.9\Engine\Binaries\Win64\UnrealEditor-Cmd.exe"),
    Path(r"D:\Program Files\Epic Games\UE_5.9\Engine\Binaries\Win64\UnrealEditor-Cmd.exe"),
)

DEFAULT_MATERIAL_MARKERS = (
    "/Engine/EngineMaterials/WorldGridMaterial",
    "/Engine/EngineMaterials/DefaultMaterial",
    "/Engine/EngineMaterials/DefaultTextMaterialOpaque",
)


# --------------------------------------------------------------------------- pure Python helpers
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


def split_pkg(asset_path: str) -> tuple[str, str]:
    folder, leaf = asset_path.rsplit("/", 1)
    return folder, leaf


def pkg_to_disk(asset_path: str) -> Path:
    assert asset_path.startswith("/Game/"), f"Unexpected package path: {asset_path}"
    return CONTENT_DIR / (asset_path[len("/Game/"):] + ".uasset")


def clean_ident(s: str) -> str:
    return re.sub(r"[^A-Za-z0-9_]+", "_", s).strip("_") or "Slot"


def short_slot_tag(slug: str, raw_tag: str) -> str:
    slug_norm = clean_ident(slug).lower()
    raw_norm = clean_ident(raw_tag)
    if raw_norm.lower().startswith(slug_norm + "_"):
        trimmed = raw_norm[len(slug_norm) + 1:]
        if trimmed:
            return trimmed
    if raw_norm.lower() == slug_norm:
        return "Base"
    return raw_norm


def make_slot_asset_names(slug: str, pascal: str, idx: int, raw_tag: str, n_slots: int) -> tuple[str, str]:
    """Deterministic, collision-free, path-length-safe (MI_leaf, T_base) inside Models/<slug>/."""
    ue_folder = f"{MODELS_FOLDER}/{slug}"
    folder_disk = CONTENT_DIR / "EnvKit" / "MapKitLibrary" / "StarterCC0" / "Models" / slug
    if n_slots == 1:
        mi_leaf = f"MI_MK_{pascal}"
        tex_base = f"T_MK_{pascal}"
    else:
        stag = short_slot_tag(slug, raw_tag)
        mi_leaf = f"MI_MK_{pascal}_{idx:02d}_{stag}"
        tex_base = f"T_MK_{pascal}_{idx:02d}_{stag}"
    pkg_len = len(f"{ue_folder}/{tex_base}_ORM")
    disk_len = len(str(folder_disk / f"{tex_base}_ORM.uasset"))
    if pkg_len > MAX_AUX_PKG_PATH or disk_len > MAX_AUX_DISK_PATH:
        avail_pkg = MAX_AUX_PKG_PATH - len(ue_folder) - 1 - len("T_MK_") - len("_ORM")
        avail_disk = MAX_AUX_DISK_PATH - len(str(folder_disk)) - 1 - len("T_MK_") - len("_ORM.uasset")
        avail = min(avail_pkg, avail_disk)
        stag = short_slot_tag(slug, raw_tag)
        p_cap = min(len(pascal), max(9, min(20, avail // 2)))
        p_short = pascal[:p_cap]
        rem = avail - len(p_short) - 4  # "_{idx:02d}_"
        if rem >= 4:
            t_short = stag[:rem].rstrip("_")
            core = f"{p_short}_{idx:02d}_{t_short}" if t_short else f"{p_short}_{idx:02d}"
        else:
            core = f"{p_short[:max(6, avail - 3)]}_{idx:02d}"
        mi_leaf = f"MI_MK_{core}"
        tex_base = f"T_MK_{core}"
    return mi_leaf, tex_base


def load_gltf_doc(raw_path: Path) -> dict[str, Any]:
    if not raw_path.is_file():
        return {}
    raw = raw_path.read_bytes()
    if raw_path.suffix.lower() == ".glb":
        if len(raw) < 20 or raw[:4] != b"glTF":
            return {}
        jlen, jtype = struct.unpack_from("<II", raw, 12)
        if jtype != 0x4E4F534A:
            return {}
        return json.loads(raw[20:20 + jlen].decode("utf-8"))
    return json.loads(raw.decode("utf-8"))


def extract_gltf_slot_hints(raw_path: Path, n_slots: int, slot_tags: dict[int, str]) -> dict[int, dict[str, Any]]:
    """Read raw glTF/GLB material properties (alphaMode, emissiveFactor, baseColorFactor, KHR_texture_transform)."""
    doc = load_gltf_doc(raw_path)
    gmats = doc.get("materials") or []
    by_clean = {}
    for gi, gm in enumerate(gmats):
        gname = gm.get("name") or f"Material_{gi}"
        by_clean[clean_ident(gname).lower()] = gm
    hints: dict[int, dict[str, Any]] = {}
    for idx in range(n_slots):
        tag = slot_tags.get(idx, "")
        tag_low = clean_ident(tag).lower()
        gm = by_clean.get(tag_low)
        if gm is None and tag_low:
            # Prefix match for truncated clean_tag[:32] from normalize_cc0_to_um_fbx.py
            for cname, cand in by_clean.items():
                if cname.startswith(tag_low) or tag_low.startswith(cname):
                    gm = cand
                    break
        if gm is None and idx < len(gmats):
            gm = gmats[idx]
        if not isinstance(gm, dict):
            hints[idx] = {}
            continue
        pbr = gm.get("pbrMetallicRoughness") or {}
        # Extract UV transform from baseColorTexture -> normalTexture -> metallicRoughnessTexture
        uv_tr = None
        for slot_dict in (
            pbr.get("baseColorTexture"),
            gm.get("normalTexture"),
            pbr.get("metallicRoughnessTexture"),
            gm.get("occlusionTexture"),
        ):
            if isinstance(slot_dict, dict):
                tr = ((slot_dict.get("extensions") or {}).get("KHR_texture_transform"))
                if isinstance(tr, dict):
                    uv_tr = tr
                    break
        hints[idx] = {
            "gltfName": gm.get("name"),
            "alphaMode": str(gm.get("alphaMode", "OPAQUE")).upper(),
            "alphaCutoff": float(gm.get("alphaCutoff", 0.5)),
            "doubleSided": bool(gm.get("doubleSided", False)),
            "baseColorFactor": pbr.get("baseColorFactor"),
            "roughnessFactor": pbr.get("roughnessFactor"),
            "metallicFactor": pbr.get("metallicFactor"),
            "emissiveFactor": gm.get("emissiveFactor"),
            "hasEmissiveTexture": bool(gm.get("emissiveTexture")),
            "uvScale": [float(v) for v in (uv_tr.get("scale", [1.0, 1.0]) if uv_tr else [1.0, 1.0])],
            "uvOffset": [float(v) for v in (uv_tr.get("offset", [0.0, 0.0]) if uv_tr else [0.0, 0.0])],
        }
    return hints


def classify_model_slot(
    slug: str,
    slot_full: str,
    raw_tag: str,
    tex_map: dict[str, dict[str, Any]],
    hint: dict[str, Any],
) -> dict[str, Any]:
    """Determine master material (Opaque/Masked/Translucent) and MI scalar/vector overrides for a model slot."""
    low = f"{slot_full} {raw_tag} {hint.get('gltfName') or ''}".lower()
    bc_info = tex_map.get("BC")
    has_textures = all(k in tex_map for k in ("BC", "N", "ORM"))
    bc_ch = int(bc_info.get("channels", 3)) if bc_info else 3
    alpha_mode = str(hint.get("alphaMode", "OPAQUE")).upper()
    emissive_factor = hint.get("emissiveFactor") or [0.0, 0.0, 0.0]

    scalars: dict[str, float] = {}
    vectors: dict[str, list[float]] = {}

    is_flame = ("flame" in low) or (hint.get("hasEmissiveTexture") and alpha_mode == "BLEND")
    is_glass = any(k in low for k in ("glass", "glazing", "glaz", "pane", "crystal"))
    is_foliage = any(k in low for k in ("leaf", "leaves", "fern", "shrub", "moss", "twig", "foliage", "canopy"))

    if is_flame:
        master = MASTER_TRANSLUCENT
        role = "translucent_emissive_flame"
        vectors["EmissiveColor"] = [1.0, 0.85, 0.55, 1.0]
        scalars["EmissiveIntensity"] = 3.5
        scalars["OpacityScale"] = 1.0
    elif bc_ch == 4 and (is_glass or (alpha_mode == "BLEND" and not is_foliage)):
        master = MASTER_TRANSLUCENT
        role = "translucent_glass"
        scalars["OpacityScale"] = 1.0
    elif bc_ch == 4:
        master = MASTER_MASKED
        role = "masked_foliage_alpha"
    else:
        master = MASTER_OPAQUE
        role = "opaque_pbr"
        if any(float(c) > 0.01 for c in emissive_factor):
            vectors["EmissiveColor"] = [float(emissive_factor[0]), float(emissive_factor[1]), float(emissive_factor[2]), 1.0]
            scalars["EmissiveIntensity"] = 1.5
            role = "opaque_emissive"
        elif "bulb" in low:
            vectors["EmissiveColor"] = [1.0, 0.78, 0.42, 1.0]
            scalars["EmissiveIntensity"] = 2.0
            role = "opaque_emissive_bulb"

    # Factor-only slots (CAD STEP->GLB lights mat_1 / mat_2 with no PNGs emitted)
    if not has_textures:
        bcf = hint.get("baseColorFactor") or [0.5, 0.5, 0.5, 1.0]
        rf = hint.get("roughnessFactor")
        mf = hint.get("metallicFactor")
        rough = 0.45 if (rf is None and mf is None) else float(rf if rf is not None else 0.5)
        metal = 0.0 if (rf is None and mf is None) else float(mf if mf is not None else 0.0)
        vectors["BaseColorTint"] = [float(bcf[0]), float(bcf[1]), float(bcf[2]), 1.0]
        scalars["RoughnessMin"] = rough
        scalars["RoughnessMax"] = rough
        scalars["MetallicMin"] = metal
        scalars["MetallicMax"] = metal
        role = "opaque_factor_only"

    # UV tiling / offset from glTF KHR_texture_transform
    uv_scale = hint.get("uvScale") or [1.0, 1.0]
    uv_offset = hint.get("uvOffset") or [0.0, 0.0]
    if abs(uv_scale[0] - 1.0) > 1e-4:
        scalars["UVTileU"] = float(uv_scale[0])
    if abs(uv_scale[1] - 1.0) > 1e-4:
        scalars["UVTileV"] = float(uv_scale[1])
    if abs(uv_offset[0]) > 1e-4:
        scalars["UVOffsetU"] = float(uv_offset[0])
    if abs(uv_offset[1]) > 1e-4:
        scalars["UVOffsetV"] = float(uv_offset[1])

    return {
        "master": master,
        "role": role,
        "hasTextures": has_textures,
        "bcChannels": bc_ch,
        "scalars": scalars,
        "vectors": vectors,
    }


def build_plan(
    build_report_path: Path = BUILD_REPORT_PATH,
    manifest_path: Path = MANIFEST_PATH,
    slugs_filter: set[str] | None = None,
) -> dict[str, Any]:
    rep = json.loads(build_report_path.read_text(encoding="utf-8"))
    man = json.loads(manifest_path.read_text(encoding="utf-8"))
    man_by_slug = {a["slug"]: a for a in man["assets"]}

    models_plan: list[dict[str, Any]] = []
    materials_plan: list[dict[str, Any]] = []
    errors: list[str] = []

    for asset in rep["assets"]:
        slug = str(asset["slug"])
        if slugs_filter and slug not in slugs_filter:
            continue
        cat = str(asset["category"])
        m_item = man_by_slug.get(slug, {})

        if cat.startswith("model_"):
            fbx_name = str(asset["fbxName"])
            pascal = fbx_name.removeprefix("SM_MK_")
            fbx_rel = str(asset["fbxPath"])
            fbx_abs = (REPO / fbx_rel).resolve()
            fbx_ok = fbx_abs.is_file()
            fbx_sha_disk = sha256_file(fbx_abs) if fbx_ok else None
            if not fbx_ok:
                errors.append(f"{slug}: missing FBX {fbx_rel}")
            elif fbx_sha_disk != asset.get("fbxSha256"):
                errors.append(f"{slug}: FBX sha256 mismatch ({fbx_sha_disk} != {asset.get('fbxSha256')})")

            mat_names = list(asset.get("materialNames") or [])
            n_slots = len(mat_names)
            by_idx: dict[int, dict[str, Any]] = {}
            slot_tags: dict[int, str] = {}
            for t in asset.get("texturesNormalized") or []:
                s = str(t["slot"])
                if n_slots == 1 and s == f"M_MK_{pascal}":
                    idx = 0
                    tag = ""
                else:
                    m = re.match(rf"^M_MK_{re.escape(pascal)}_(\d+)_(.*)$", s)
                    if not m:
                        errors.append(f"{slug}: cannot parse texture slot {s}")
                        continue
                    idx = int(m.group(1))
                    tag = m.group(2)
                slot_tags[idx] = tag
                rec = by_idx.setdefault(idx, {"slotFull": s, "tag": tag, "textures": {}})
                t_abs = (REPO / t["path"]).resolve()
                t_ok = t_abs.is_file()
                if not t_ok:
                    errors.append(f"{slug}: missing texture {t['path']}")
                else:
                    got_sha = sha256_file(t_abs)
                    if got_sha != t.get("sha256"):
                        errors.append(f"{slug}: texture sha256 mismatch for {t['path']}")
                rec["textures"][str(t["kind"])] = {
                    **t,
                    "abs": str(t_abs),
                }

            raw_local = m_item.get("rawLocalPath")
            raw_abs = (REPO / raw_local).resolve() if raw_local else Path("__missing__")
            gltf_hints = extract_gltf_slot_hints(raw_abs, n_slots, slot_tags)

            ue_folder = f"{MODELS_FOLDER}/{slug}"
            ue_mesh = f"{ue_folder}/{fbx_name}"
            slot_plans: list[dict[str, Any]] = []
            for idx in range(n_slots):
                tex_rec = by_idx.get(idx, {"slotFull": mat_names[idx], "tag": f"mat_{idx}", "textures": {}})
                mi_leaf, tex_base = make_slot_asset_names(slug, pascal, idx, tex_rec["tag"], n_slots)
                cls = classify_model_slot(slug, tex_rec["slotFull"], tex_rec["tag"], tex_rec["textures"], gltf_hints.get(idx, {}))
                tex_ue: dict[str, dict[str, Any]] = {}
                for k in ("BC", "N", "ORM"):
                    if k in tex_rec["textures"]:
                        tex_ue[k] = {
                            "uePath": f"{ue_folder}/{tex_base}_{k}",
                            "source": tex_rec["textures"][k],
                            "isDefaultFallback": False,
                        }
                    else:
                        tex_ue[k] = {
                            "uePath": DEFAULT_TEX[k],
                            "source": None,
                            "isDefaultFallback": True,
                        }
                slot_plans.append({
                    "index": idx,
                    "fbxSlotName": mat_names[idx],
                    "fullSlotName": tex_rec["slotFull"],
                    "rawTag": tex_rec["tag"],
                    "miPath": f"{ue_folder}/{mi_leaf}",
                    "master": cls["master"],
                    "role": cls["role"],
                    "hasTextures": cls["hasTextures"],
                    "bcChannels": cls["bcChannels"],
                    "scalars": cls["scalars"],
                    "vectors": cls["vectors"],
                    "textures": tex_ue,
                })

            # Expected UE bounds in uu: UM_FBX_v1 rotates +90Z (Blender -Y front -> UE +X front)
            bm = asset["boundsM"]
            expected_size_uu = [round(float(bm[1]) * 100.0, 2), round(float(bm[0]) * 100.0, 2), round(float(bm[2]) * 100.0, 2)]
            models_plan.append({
                "key": asset["key"],
                "slug": slug,
                "category": cat,
                "title": asset.get("title", slug),
                "license": asset.get("license", "CC0-1.0"),
                "fbxName": fbx_name,
                "fbxPath": fbx_rel,
                "fbxAbs": str(fbx_abs),
                "fbxSha256": asset.get("fbxSha256"),
                "ueFolder": ue_folder,
                "ueMesh": ue_mesh,
                "expectedTris": int(asset["roundtripTris"]),
                "expectedBoundsM": bm,
                "expectedSizeUU": expected_size_uu,
                "expectedMinZ": float(asset.get("pivotMinZ", 0.0)) * 100.0,
                "recommendedTabletopScale": asset.get("recommendedTabletopScale"),
                "slots": slot_plans,
            })
        else:
            # Standalone 2K PBR texture set
            ue_folder = f"{MATERIALS_FOLDER}/{slug}"
            ue_mi = f"{ue_folder}/MI_PBR_{slug}"
            tex_ue = {}
            bc_ch = 3
            for t in asset.get("texturesNormalized") or []:
                k = str(t["kind"])
                t_abs = (REPO / t["path"]).resolve()
                if not t_abs.is_file():
                    errors.append(f"{slug}: missing texture {t['path']}")
                else:
                    got_sha = sha256_file(t_abs)
                    if got_sha != t.get("sha256"):
                        errors.append(f"{slug}: texture sha256 mismatch for {t['path']}")
                if k == "BC":
                    bc_ch = int(t.get("channels", 3))
                tex_ue[k] = {
                    "uePath": f"{ue_folder}/T_PBR_{slug}_{k}",
                    "source": {**t, "abs": str(t_abs)},
                    "isDefaultFallback": False,
                }
            for req_k in ("BC", "N", "ORM"):
                if req_k not in tex_ue:
                    errors.append(f"{slug}: standalone PBR missing {req_k}")
            master = MASTER_MASKED if bc_ch == 4 else MASTER_OPAQUE
            materials_plan.append({
                "key": asset["key"],
                "slug": slug,
                "category": cat,
                "title": asset.get("title", slug),
                "license": asset.get("license", "CC0-1.0"),
                "ueFolder": ue_folder,
                "miPath": ue_mi,
                "master": master,
                "role": "masked_pbr_alpha" if bc_ch == 4 else "opaque_pbr",
                "bcChannels": bc_ch,
                "textures": tex_ue,
            })

    return {
        "models": models_plan,
        "materials": materials_plan,
        "errors": errors,
        "counts": {
            "models": len(models_plan),
            "materials": len(materials_plan),
            "total": len(models_plan) + len(materials_plan),
        },
    }


def check_git_tracking() -> dict[str, Any]:
    gitignore_path = REPO / "unreal" / "Unmatched" / ".gitignore"
    info: dict[str, Any] = {
        "gitignoreFile": rel_posix(gitignore_path),
        "contentIgnoredByGitignore": False,
        "checkIgnoreOutput": "",
        "trackedFilesUnderStarterCC0": 0,
        "trackedFilesUnderMapKitLibrary": 0,
        "note": "",
    }
    try:
        r = subprocess.run(
            ["git", "check-ignore", "-v", "unreal/Unmatched/Content/EnvKit/MapKitLibrary/StarterCC0/probe.uasset"],
            cwd=str(REPO),
            capture_output=True,
            text=True,
            timeout=15,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        out = (r.stdout or "").strip()
        info["checkIgnoreOutput"] = out
        info["contentIgnoredByGitignore"] = (r.returncode == 0)
    except Exception as exc:
        info["checkIgnoreError"] = str(exc)
    try:
        r1 = subprocess.run(
            ["git", "ls-files", "unreal/Unmatched/Content/EnvKit/MapKitLibrary/StarterCC0"],
            cwd=str(REPO),
            capture_output=True,
            text=True,
            timeout=15,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        r2 = subprocess.run(
            ["git", "ls-files", "unreal/Unmatched/Content/EnvKit/MapKitLibrary"],
            cwd=str(REPO),
            capture_output=True,
            text=True,
            timeout=15,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        s1 = [ln for ln in (r1.stdout or "").splitlines() if ln.strip()]
        s2 = [ln for ln in (r2.stdout or "").splitlines() if ln.strip()]
        info["trackedFilesUnderStarterCC0"] = len(s1)
        info["trackedFilesUnderMapKitLibrary"] = len(s2)
    except Exception as exc:
        info["lsFilesError"] = str(exc)

    if info["contentIgnoredByGitignore"]:
        info["note"] = (
            "unreal/Unmatched/.gitignore ignores Content/ (line 8), so .uasset files under "
            "Content/EnvKit/MapKitLibrary/StarterCC0/ are NOT tracked automatically by git "
            f"(existing MapKitLibrary has {info['trackedFilesUnderMapKitLibrary']} force-added .uasset files via git add -f; "
            f"StarterCC0 currently has {info['trackedFilesUnderStarterCC0']} tracked). "
            "DefaultGame.ini already sets +DirectoriesToAlwaysCook=(Path=\"/Game/EnvKit\")."
        )
    else:
        info["note"] = "Content/EnvKit/MapKitLibrary/StarterCC0/ is tracked normally by git."
    return info


# --------------------------------------------------------------------------- UE 5.9 execution side
def setp(obj, prop: str, value) -> bool:
    try:
        obj.set_editor_property(prop, value)
        return True
    except Exception:
        return False


def sm_api():
    sms = None
    try:
        u.load_module("StaticMeshEditor")
        sms = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
    except Exception:
        sms = None
    if sms is None and hasattr(u, "EditorStaticMeshLibrary"):
        sms = u.EditorStaticMeshLibrary
    if sms is None:
        raise RuntimeError("StaticMeshEditorSubsystem unavailable")
    return sms


def texture_settings_for(kind: str) -> dict[str, Any]:
    tcs, grp, mips = u.TextureCompressionSettings, u.TextureGroup, u.TextureMipGenSettings
    if kind == "BC":
        wanted = {
            "compression_settings": tcs.TC_DEFAULT,
            "srgb": True,
            "lod_group": grp.TEXTUREGROUP_WORLD,
        }
    elif kind == "N":
        wanted = {
            "compression_settings": tcs.TC_NORMALMAP,
            "srgb": False,
            "lod_group": grp.TEXTUREGROUP_WORLD_NORMAL_MAP,
            "flip_green_channel": False,  # Already DirectX tangent-space normal
        }
    elif kind == "ORM":
        wanted = {
            "compression_settings": tcs.TC_MASKS,
            "srgb": False,
            "lod_group": grp.TEXTUREGROUP_WORLD,
        }
    else:
        raise KeyError(kind)
    wanted.update({
        "mip_gen_settings": mips.TMGS_FROM_TEXTURE_GROUP,
        "never_stream": False,
        "virtual_texture_streaming": False,
    })
    return wanted


def settings_match(obj, wanted: dict[str, Any]) -> bool:
    for k, v in wanted.items():
        try:
            if obj.get_editor_property(k) != v:
                return False
        except Exception:
            return False
    return True


def _parse_asset_dimensions_tag(pkg_path: str) -> tuple[int, int] | None:
    try:
        ad = u.EditorAssetLibrary.find_asset_data(pkg_path.split(".")[0])
        if ad and ad.is_valid():
            raw = str(ad.get_tag_value("Dimensions") or "")
            m = re.match(r"^\s*(\d+)\s*x\s*(\d+)", raw)
            if m:
                return int(m.group(1)), int(m.group(2))
    except Exception:
        pass
    return None


def describe_texture(tex) -> dict[str, Any]:
    sx = int(tex.blueprint_get_size_x())
    sy = int(tex.blueprint_get_size_y())
    pkg = tex.get_path_name().split(".")[0]
    tag_dims = _parse_asset_dimensions_tag(pkg)
    # In UE 5.9 headless commandlets, blueprint_get_size_x/y can transiently report the 32x32 async-compile
    # placeholder right after loading an already-saved Texture2D; fall back to the saved AssetRegistry Dimensions tag.
    if (sx <= 32 or sy <= 32) and tag_dims is not None and tag_dims[0] > sx:
        sx, sy = tag_dims
    return {
        "path": tex.get_path_name(),
        "sizeX": sx,
        "sizeY": sy,
        "compression": str(tex.get_editor_property("compression_settings")),
        "srgb": bool(tex.get_editor_property("srgb")),
        "flipGreen": bool(tex.get_editor_property("flip_green_channel")),
        "lodGroup": str(tex.get_editor_property("lod_group")),
        "virtualTextureStreaming": bool(tex.get_editor_property("virtual_texture_streaming")),
    }


def _connect_uv(mel, uv_node, sample_node) -> None:
    for pin in ("UVs", "Coordinates"):
        if mel.connect_material_expressions(uv_node, "", sample_node, pin):
            return
    raise RuntimeError(f"Could not connect UV coordinates to {sample_node.get_name()}")


def build_starter_master(path: str, mode: str, force: bool) -> dict[str, Any]:
    """Build or verify M_MK_StarterPBR / M_MK_StarterPBR_Masked / M_MK_StarterPBR_Translucent."""
    eal, mel = u.EditorAssetLibrary, u.MaterialEditingLibrary
    mat = u.load_asset(path) if eal.does_asset_exist(path) else None
    tag_val = f"{GRAPH_VERSION}:{mode}"
    if mat is not None and not force and eal.get_metadata_tag(mat, GRAPH_TAG) == tag_val:
        return {"path": path, "mode": mode, "action": "unchanged"}

    action = "rebuilt" if mat is not None else "created"
    folder, leaf = split_pkg(path)
    if mat is None:
        mat = u.AssetToolsHelpers.get_asset_tools().create_asset(leaf, folder, u.Material, u.MaterialFactoryNew())
    if mat is None:
        raise RuntimeError(f"Could not create master material {path}")

    mel.delete_all_material_expressions(mat)
    mat.set_editor_property("material_domain", u.MaterialDomain.MD_SURFACE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    setp(mat, "used_with_nanite", False)
    setp(mat, "used_with_instanced_static_meshes", True)

    if mode == "opaque":
        mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
        mat.set_editor_property("two_sided", False)
    elif mode == "masked":
        mat.set_editor_property("blend_mode", u.BlendMode.BLEND_MASKED)
        mat.set_editor_property("two_sided", True)
        mat.set_editor_property("opacity_mask_clip_value", 0.45)
    elif mode == "translucent":
        mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
        mat.set_editor_property("two_sided", True)
        tlm = getattr(getattr(u, "TranslucencyLightingMode", None), "TLM_SURFACE_PER_PIXEL_LIGHTING", None)
        if tlm is not None:
            setp(mat, "translucency_lighting_mode", tlm)
    else:
        raise ValueError(mode)

    def mk(cls, x: int, y: int, **props):
        e = mel.create_material_expression(mat, cls, x, y)
        if e is None:
            raise RuntimeError(f"{path}: failed to create {cls}")
        for k, v in props.items():
            e.set_editor_property(k, v)
        return e

    def conn(src, out_pin: str, dst, in_pin: str):
        if not mel.connect_material_expressions(src, out_pin, dst, in_pin):
            raise RuntimeError(f"{path}: failed to connect {src.get_name()}.{out_pin} -> {dst.get_name()}.{in_pin}")

    # UV tiling + offset graph: (UV0 * (UVTileU, UVTileV)) + (UVOffsetU, UVOffsetV)
    uv0 = mk(u.MaterialExpressionTextureCoordinate, -1700, 0, coordinate_index=0)
    tile_u = mk(u.MaterialExpressionScalarParameter, -1700, 120, parameter_name="UVTileU", default_value=1.0)
    tile_v = mk(u.MaterialExpressionScalarParameter, -1700, 210, parameter_name="UVTileV", default_value=1.0)
    tile_vec = mk(u.MaterialExpressionAppendVector, -1480, 150)
    conn(tile_u, "", tile_vec, "A")
    conn(tile_v, "", tile_vec, "B")
    uv_scaled = mk(u.MaterialExpressionMultiply, -1300, 60)
    conn(uv0, "", uv_scaled, "A")
    conn(tile_vec, "", uv_scaled, "B")

    off_u = mk(u.MaterialExpressionScalarParameter, -1700, 320, parameter_name="UVOffsetU", default_value=0.0)
    off_v = mk(u.MaterialExpressionScalarParameter, -1700, 410, parameter_name="UVOffsetV", default_value=0.0)
    off_vec = mk(u.MaterialExpressionAppendVector, -1480, 350)
    conn(off_u, "", off_vec, "A")
    conn(off_v, "", off_vec, "B")
    uv_final = mk(u.MaterialExpressionAdd, -1120, 120)
    conn(uv_scaled, "", uv_final, "A")
    conn(off_vec, "", uv_final, "B")

    # Texture sample parameters with sampler-matched default textures (TBUG-005 cook safety!)
    st = u.MaterialSamplerType
    samples = {}
    for idx, (k, stype, y) in enumerate((
        ("BC", st.SAMPLERTYPE_COLOR, -260),
        ("N", st.SAMPLERTYPE_NORMAL, 100),
        ("ORM", st.SAMPLERTYPE_MASKS, 460),
    )):
        default_tex = u.load_asset(DEFAULT_TEX[k])
        if default_tex is None:
            raise RuntimeError(f"Default texture missing: {DEFAULT_TEX[k]}")
        node = mk(u.MaterialExpressionTextureSampleParameter2D, -860, y, parameter_name=TEX_PARAMS[k], sampler_type=stype)
        node.set_editor_property("texture", default_tex)
        _connect_uv(mel, uv_final, node)
        samples[k] = node

    # BaseColor = BC.RGB * BaseColorTint.RGB
    tint = mk(u.MaterialExpressionVectorParameter, -860, -480, parameter_name="BaseColorTint",
              default_value=u.LinearColor(1.0, 1.0, 1.0, 1.0))
    bc_mul = mk(u.MaterialExpressionMultiply, -480, -320)
    conn(samples["BC"], "RGB", bc_mul, "A")
    conn(tint, "RGB", bc_mul, "B")
    mel.connect_material_property(bc_mul, "", u.MaterialProperty.MP_BASE_COLOR)

    # Emissive = BC.RGB * EmissiveColor.RGB * EmissiveIntensity
    em_col = mk(u.MaterialExpressionVectorParameter, -860, -700, parameter_name="EmissiveColor",
                default_value=u.LinearColor(0.0, 0.0, 0.0, 1.0))
    em_int = mk(u.MaterialExpressionScalarParameter, -860, -560, parameter_name="EmissiveIntensity",
                default_value=0.0)
    em_mul1 = mk(u.MaterialExpressionMultiply, -520, -640)
    conn(samples["BC"], "RGB", em_mul1, "A")
    conn(em_col, "RGB", em_mul1, "B")
    em_mul2 = mk(u.MaterialExpressionMultiply, -300, -600)
    conn(em_mul1, "", em_mul2, "A")
    conn(em_int, "", em_mul2, "B")
    mel.connect_material_property(em_mul2, "", u.MaterialProperty.MP_EMISSIVE_COLOR)

    # Normal = Lerp((0, 0, 1), N.RGB, NormalStrength)
    flat_n = mk(u.MaterialExpressionConstant3Vector, -600, 40, constant=u.LinearColor(0.0, 0.0, 1.0, 0.0))
    n_str = mk(u.MaterialExpressionScalarParameter, -600, 220, parameter_name="NormalStrength", default_value=1.0)
    n_lerp = mk(u.MaterialExpressionLinearInterpolate, -320, 100)
    conn(flat_n, "", n_lerp, "A")
    conn(samples["N"], "RGB", n_lerp, "B")
    conn(n_str, "", n_lerp, "Alpha")
    mel.connect_material_property(n_lerp, "", u.MaterialProperty.MP_NORMAL)

    # Roughness = Lerp(RoughnessMin, RoughnessMax, ORM.G)
    r_min = mk(u.MaterialExpressionScalarParameter, -600, 380, parameter_name="RoughnessMin", default_value=0.0)
    r_max = mk(u.MaterialExpressionScalarParameter, -600, 460, parameter_name="RoughnessMax", default_value=1.0)
    r_lerp = mk(u.MaterialExpressionLinearInterpolate, -320, 420)
    conn(r_min, "", r_lerp, "A")
    conn(r_max, "", r_lerp, "B")
    conn(samples["ORM"], "G", r_lerp, "Alpha")
    mel.connect_material_property(r_lerp, "", u.MaterialProperty.MP_ROUGHNESS)

    # Metallic = Lerp(MetallicMin, MetallicMax, ORM.B)
    m_min = mk(u.MaterialExpressionScalarParameter, -600, 560, parameter_name="MetallicMin", default_value=0.0)
    m_max = mk(u.MaterialExpressionScalarParameter, -600, 640, parameter_name="MetallicMax", default_value=1.0)
    m_lerp = mk(u.MaterialExpressionLinearInterpolate, -320, 600)
    conn(m_min, "", m_lerp, "A")
    conn(m_max, "", m_lerp, "B")
    conn(samples["ORM"], "B", m_lerp, "Alpha")
    mel.connect_material_property(m_lerp, "", u.MaterialProperty.MP_METALLIC)

    # AO = Lerp(AOMin, 1.0, ORM.R) (opaque & masked)
    if mode in ("opaque", "masked"):
        ao_min = mk(u.MaterialExpressionScalarParameter, -600, 740, parameter_name="AOMin", default_value=0.0)
        ao_one = mk(u.MaterialExpressionConstant, -600, 820, r=1.0)
        ao_lerp = mk(u.MaterialExpressionLinearInterpolate, -320, 780)
        conn(ao_min, "", ao_lerp, "A")
        conn(ao_one, "", ao_lerp, "B")
        conn(samples["ORM"], "R", ao_lerp, "Alpha")
        mel.connect_material_property(ao_lerp, "", u.MaterialProperty.MP_AMBIENT_OCCLUSION)

    if mode == "masked":
        mel.connect_material_property(samples["BC"], "A", u.MaterialProperty.MP_OPACITY_MASK)
    elif mode == "translucent":
        op_scale = mk(u.MaterialExpressionScalarParameter, -600, -140, parameter_name="OpacityScale", default_value=1.0)
        op_mul = mk(u.MaterialExpressionMultiply, -400, -140)
        conn(samples["BC"], "A", op_mul, "A")
        conn(op_scale, "", op_mul, "B")
        op_sat = mk(u.MaterialExpressionSaturate, -220, -140)
        conn(op_mul, "", op_sat, "")
        mel.connect_material_property(op_sat, "", u.MaterialProperty.MP_OPACITY)

    mel.recompile_material(mat)
    eal.set_metadata_tag(mat, GRAPH_TAG, tag_val)
    if not eal.save_loaded_asset(mat, False):
        raise RuntimeError(f"Could not save master material {path}")

    return {
        "path": path,
        "mode": mode,
        "action": action,
        "expressions": int(mel.get_num_material_expressions(mat)),
        "textureParams": sorted(str(n) for n in mel.get_texture_parameter_names(mat)),
        "scalarParams": sorted(str(n) for n in mel.get_scalar_parameter_names(mat)),
        "vectorParams": sorted(str(n) for n in mel.get_vector_parameter_names(mat)),
    }


def import_texture_ue(src: dict[str, Any], ue_path: str, kind: str, force: bool) -> dict[str, Any]:
    eal = u.EditorAssetLibrary
    wanted = texture_settings_for(kind)
    tex = u.load_asset(ue_path) if eal.does_asset_exist(ue_path) else None
    if (
        tex is not None
        and isinstance(tex, u.Texture2D)
        and not force
        and eal.get_metadata_tag(tex, SHA_TAG) == src["sha256"]
        and settings_match(tex, wanted)
    ):
        return {"action": "unchanged", **describe_texture(tex)}

    action = "reimported" if tex is not None else "imported"
    folder, leaf = split_pkg(ue_path)
    task = u.AssetImportTask()
    task.filename = src["abs"]
    task.destination_path = folder
    task.destination_name = leaf
    task.automated = True
    task.replace_existing = True
    task.save = False
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])

    tex = u.load_asset(ue_path)
    if tex is None or not isinstance(tex, u.Texture2D):
        raise RuntimeError(f"Texture import failed for {src['path']} -> {ue_path}")

    for prop, value in wanted.items():
        tex.set_editor_property(prop, value)
    eal.set_metadata_tag(tex, SHA_TAG, src["sha256"])
    if not eal.save_loaded_asset(tex, False):
        raise RuntimeError(f"Could not save texture {ue_path}")
    if not settings_match(tex, wanted):
        raise RuntimeError(f"{ue_path}: texture settings did not stick: {describe_texture(tex)}")
    return {"action": action, **describe_texture(tex)}


def ensure_mi_ue(
    mi_path: str,
    master_path: str,
    textures_by_kind: dict[str, Any],
    scalars: dict[str, float],
    vectors: dict[str, list[float]],
    force: bool,
) -> dict[str, Any]:
    eal, mel = u.EditorAssetLibrary, u.MaterialEditingLibrary
    parent = u.load_asset(master_path)
    if parent is None:
        raise RuntimeError(f"Missing master material {master_path}")

    spec_obj = {
        "v": IMPORTER_VERSION,
        "parent": master_path,
        "textures": {k: textures_by_kind[k].get_path_name() for k in ("BC", "N", "ORM")},
        "scalars": {k: round(float(v), 6) for k, v in sorted(scalars.items())},
        "vectors": {k: [round(float(x), 6) for x in v] for k, v in sorted(vectors.items())},
    }
    spec_sha = hashlib.sha256(json.dumps(spec_obj, sort_keys=True).encode("utf-8")).hexdigest()

    mi = u.load_asset(mi_path) if eal.does_asset_exist(mi_path) else None
    action = "updated"
    if mi is None:
        folder, leaf = split_pkg(mi_path)
        mi = u.AssetToolsHelpers.get_asset_tools().create_asset(
            leaf, folder, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew()
        )
        if mi is None:
            raise RuntimeError(f"Could not create MI {mi_path}")
        action = "created"
    elif not force and eal.get_metadata_tag(mi, SPEC_TAG) == spec_sha:
        cur_p = mi.get_editor_property("parent")
        if cur_p is not None and cur_p.get_path_name().split(".")[0] == master_path:
            return {"action": "unchanged", "path": mi_path, "parent": master_path}

    if hasattr(mel, "clear_all_material_instance_parameters"):
        mel.clear_all_material_instance_parameters(mi)
    mel.set_material_instance_parent(mi, parent)
    for k, param in TEX_PARAMS.items():
        mel.set_material_instance_texture_parameter_value(mi, param, textures_by_kind[k])
    for pname, val in scalars.items():
        mel.set_material_instance_scalar_parameter_value(mi, pname, float(val))
    for pname, rgba in vectors.items():
        mel.set_material_instance_vector_parameter_value(
            mi, pname, u.LinearColor(float(rgba[0]), float(rgba[1]), float(rgba[2]), float(rgba[3]))
        )
    mel.update_material_instance(mi)
    eal.set_metadata_tag(mi, SPEC_TAG, spec_sha)
    if not eal.save_loaded_asset(mi, False):
        raise RuntimeError(f"Could not save MI {mi_path}")
    return {"action": action, "path": mi_path, "parent": master_path}


def import_static_mesh_ue(fbx_abs: str, ue_mesh: str, fbx_sha: str, force: bool) -> dict[str, Any]:
    eal = u.EditorAssetLibrary
    mesh = u.load_asset(ue_mesh) if eal.does_asset_exist(ue_mesh) else None
    if (
        mesh is not None
        and isinstance(mesh, u.StaticMesh)
        and not force
        and eal.get_metadata_tag(mesh, SHA_TAG) == fbx_sha
    ):
        return {"action": "unchanged"}

    action = "reimported" if mesh is not None else "imported"
    folder, leaf = split_pkg(ue_mesh)
    o = u.FbxImportUI()
    o.set_editor_property("automated_import_should_detect_type", False)
    o.set_editor_property("import_mesh", True)
    o.set_editor_property("import_as_skeletal", False)
    o.set_editor_property("mesh_type_to_import", u.FBXImportType.FBXIT_STATIC_MESH)
    o.set_editor_property("original_import_type", u.FBXImportType.FBXIT_STATIC_MESH)
    o.set_editor_property("import_materials", False)
    o.set_editor_property("import_textures", False)
    o.set_editor_property("import_animations", False)

    d = o.get_editor_property("static_mesh_import_data")
    d.set_editor_property("combine_meshes", True)
    d.set_editor_property("vertex_color_import_option", u.VertexColorImportOption.IGNORE)
    d.set_editor_property("normal_import_method", u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
    d.set_editor_property("import_uniform_scale", 1.0)
    setp(d, "auto_generate_collision", False)
    setp(d, "build_nanite", False)
    setp(d, "generate_lightmap_u_vs", True)
    setp(d, "generate_lightmap_uvs", True)

    t = u.AssetImportTask()
    t.set_editor_property("filename", fbx_abs)
    t.set_editor_property("destination_path", folder)
    t.set_editor_property("destination_name", leaf)
    t.set_editor_property("replace_existing", True)
    t.set_editor_property("automated", True)
    t.set_editor_property("save", False)
    t.set_editor_property("factory", u.FbxFactory())
    t.set_editor_property("options", o)
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])

    mesh = u.load_asset(ue_mesh)
    if mesh is None or not isinstance(mesh, u.StaticMesh):
        raise RuntimeError(f"FBX import did not produce StaticMesh at {ue_mesh}")
    eal.set_metadata_tag(mesh, SHA_TAG, fbx_sha)
    return {"action": action}


def configure_mesh_ue(mesh, slot_plans: list[dict[str, Any]], mi_objs_by_idx: dict[int, Any]) -> dict[str, Any]:
    """Enforce Nanite OFF, NoCollision, lightmap UVs, and assign exact MI per material slot."""
    sms = sm_api()
    changes: list[str] = []

    nanite = mesh.get_editor_property("nanite_settings")
    if nanite.get_editor_property("enabled"):
        nanite.set_editor_property("enabled", False)
        mesh.set_editor_property("nanite_settings", nanite)
        changes.append("nanite_off")

    if sms.get_simple_collision_count(mesh) > 0:
        sms.remove_collisions(mesh)
        changes.append("simple_collision_removed")

    body = mesh.get_editor_property("body_setup")
    flag = u.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX
    if body is not None and body.get_editor_property("collision_trace_flag") != flag:
        body.set_editor_property("collision_trace_flag", flag)
        changes.append("collision_trace_no_complex")

    # Guarantee lightmap UV generation on LOD0 (UE5 MeshBuildSettings -> builds render UV channel 1)
    try:
        bs = sms.get_lod_build_settings(mesh, 0)
        bs_dirty = False
        lm_prop = "generate_lightmap_u_vs" if hasattr(bs, "generate_lightmap_u_vs") else "generate_lightmap_uvs"
        if not bool(bs.get_editor_property(lm_prop)):
            bs.set_editor_property(lm_prop, True)
            bs_dirty = True
        if int(bs.get_editor_property("src_lightmap_index")) != 0:
            bs.set_editor_property("src_lightmap_index", 0)
            bs_dirty = True
        if int(bs.get_editor_property("dst_lightmap_index")) != 1:
            bs.set_editor_property("dst_lightmap_index", 1)
            bs_dirty = True
        if int(bs.get_editor_property("min_lightmap_resolution")) < 64:
            bs.set_editor_property("min_lightmap_resolution", 64)
            bs_dirty = True
        if bs_dirty:
            sms.set_lod_build_settings(mesh, 0, bs)
            changes.append("lightmap_uvs_enabled")
    except Exception as exc:
        u.log_warning(f"[StarterCC0] {mesh.get_name()}: lod_build_settings check skipped: {exc}")
    try:
        if int(mesh.get_editor_property("light_map_coordinate_index")) != 1:
            mesh.set_editor_property("light_map_coordinate_index", 1)
            changes.append("lightmap_coord_idx_1")
        if int(mesh.get_editor_property("light_map_resolution")) < 64:
            mesh.set_editor_property("light_map_resolution", 64)
            changes.append("lightmap_res_64")
    except Exception:
        pass

    static_mats = list(mesh.get_editor_property("static_materials"))
    if len(static_mats) != len(slot_plans):
        raise RuntimeError(
            f"{mesh.get_path_name()}: slot count mismatch (UE={len(static_mats)} vs plan={len(slot_plans)})"
        )

    # Map each FBX imported_material_slot_name -> slot index (exact full/truncated name match first, index fallback)
    plan_by_slot_name: dict[str, dict[str, Any]] = {}
    for sp in slot_plans:
        plan_by_slot_name[sp["fbxSlotName"]] = sp
        plan_by_slot_name[sp["fullSlotName"]] = sp
    for i, sm_slot in enumerate(static_mats):
        imp_name = str(sm_slot.get_editor_property("imported_material_slot_name"))
        sp = plan_by_slot_name.get(imp_name)
        if sp is not None:
            target_mi = mi_objs_by_idx[sp["index"]]
        else:
            target_mi = mi_objs_by_idx[i]
        cur = mesh.get_material(i)
        if cur is None or cur.get_path_name() != target_mi.get_path_name():
            mesh.set_material(i, target_mi)
            changes.append(f"slot[{i}]->{target_mi.get_name()}")

    return {"changes": changes, "slotCount": len(static_mats)}


# --------------------------------------------------------------------------- In-editor Audit Pass
def audit_texture_ue(ue_path: str, kind: str, expect_2k: bool = True) -> dict[str, Any]:
    tex = u.load_asset(ue_path)
    issues: list[str] = []
    if tex is None or not isinstance(tex, u.Texture2D):
        return {"path": ue_path, "kind": kind, "ok": False, "issues": ["missing_or_not_Texture2D"]}
    desc = describe_texture(tex)
    wanted = texture_settings_for(kind)
    for prop, val in wanted.items():
        got = tex.get_editor_property(prop)
        if got != val:
            issues.append(f"{prop}={got} != {val}")
    if expect_2k and (desc["sizeX"] != 2048 or desc["sizeY"] != 2048):
        issues.append(f"size={desc['sizeX']}x{desc['sizeY']} != 2048x2048")
    return {"ok": len(issues) == 0, "kind": kind, **desc, "issues": issues}


def audit_all_ue(plan: dict[str, Any]) -> dict[str, Any]:
    sms = sm_api()
    mel = u.MaterialEditingLibrary

    # 1. Masters audit
    masters_audit: dict[str, Any] = {}
    for mpath, expected_blend in (
        (MASTER_OPAQUE, u.BlendMode.BLEND_OPAQUE),
        (MASTER_MASKED, u.BlendMode.BLEND_MASKED),
        (MASTER_TRANSLUCENT, u.BlendMode.BLEND_TRANSLUCENT),
    ):
        m = u.load_asset(mpath)
        m_issues: list[str] = []
        if m is None or not isinstance(m, u.Material):
            masters_audit[mpath] = {"ok": False, "issues": ["missing"]}
            continue
        if m.get_editor_property("blend_mode") != expected_blend:
            m_issues.append(f"blend_mode={m.get_editor_property('blend_mode')} != {expected_blend}")
        if bool(m.get_editor_property("used_with_nanite")):
            m_issues.append("used_with_nanite=True")
        tex_p = {str(n) for n in mel.get_texture_parameter_names(m)}
        for req in TEX_PARAMS.values():
            if req not in tex_p:
                m_issues.append(f"missing_tex_param:{req}")
        masters_audit[mpath] = {
            "ok": len(m_issues) == 0,
            "blendMode": str(m.get_editor_property("blend_mode")),
            "twoSided": bool(m.get_editor_property("two_sided")),
            "usedWithNanite": bool(m.get_editor_property("used_with_nanite")),
            "textureParams": sorted(tex_p),
            "issues": m_issues,
        }

    # 2. 35 Models audit
    models_audit: list[dict[str, Any]] = []
    models_passed = 0
    for item in plan["models"]:
        issues: list[str] = []
        mesh = u.load_asset(item["ueMesh"])
        if mesh is None or not isinstance(mesh, u.StaticMesh):
            models_audit.append({
                "key": item["key"],
                "slug": item["slug"],
                "package": item["ueMesh"],
                "ok": False,
                "issues": ["mesh_missing_or_failed_to_load"],
            })
            continue

        # Triangles
        tris = None
        for fn in (lambda: mesh.get_num_triangles(0), lambda: sms.get_number_triangles(mesh, 0)):
            try:
                tris = int(fn())
                break
            except Exception:
                continue
        if tris is None or tris <= 0:
            issues.append(f"invalid_triangles:{tris}")

        # Nanite
        nanite_on = bool(mesh.get_editor_property("nanite_settings").get_editor_property("enabled"))
        if nanite_on:
            issues.append("nanite_enabled")

        # Collision
        simple_col = int(sms.get_simple_collision_count(mesh))
        body = mesh.get_editor_property("body_setup")
        trace_flag = str(body.get_editor_property("collision_trace_flag")) if body else None
        if simple_col != 0:
            issues.append(f"simple_collision={simple_col}")
        if body is None or body.get_editor_property("collision_trace_flag") != u.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX:
            issues.append(f"collision_trace_flag={trace_flag}")

        # Lightmap UVs: check LOD0 MeshBuildSettings + LightMapCoordinateIndex + UV channel counts
        uv_channels = None
        try:
            uv_channels = int(sms.get_num_uv_channels(mesh, 0))
        except Exception:
            uv_channels = None
        gen_lm_uvs = False
        dst_lm_idx = None
        lm_coord_idx = None
        try:
            bs = sms.get_lod_build_settings(mesh, 0)
            lm_prop = "generate_lightmap_u_vs" if hasattr(bs, "generate_lightmap_u_vs") else "generate_lightmap_uvs"
            gen_lm_uvs = bool(bs.get_editor_property(lm_prop))
            dst_lm_idx = int(bs.get_editor_property("dst_lightmap_index"))
        except Exception:
            pass
        try:
            lm_coord_idx = int(mesh.get_editor_property("light_map_coordinate_index"))
        except Exception:
            pass
        if not gen_lm_uvs or dst_lm_idx != 1 or lm_coord_idx != 1:
            issues.append(f"lightmap_uv_not_configured(gen={gen_lm_uvs},dst={dst_lm_idx},coord={lm_coord_idx},uvs={uv_channels})")

        # Bounds vs starter-cc0-build-report.json (100 cm/m with +90Z swap)
        bb = mesh.get_bounding_box()
        bmin = [round(float(bb.min.x), 2), round(float(bb.min.y), 2), round(float(bb.min.z), 2)]
        bmax = [round(float(bb.max.x), 2), round(float(bb.max.y), 2), round(float(bb.max.z), 2)]
        size_uu = [round(float(bb.max.x - bb.min.x), 2), round(float(bb.max.y - bb.min.y), 2), round(float(bb.max.z - bb.min.z), 2)]
        exp_uu = item["expectedSizeUU"]
        # Check either swapped [Y, X, Z] or unswapped [X, Y, Z] match? Strict UM_FBX_v1 expects [Y*100, X*100, Z*100]
        axis_deltas = [round(abs(a - b), 2) for a, b in zip(size_uu, exp_uu)]
        bounds_ok = all(d <= max(1.5, 0.02 * b) for d, b in zip(axis_deltas, exp_uu))
        if not bounds_ok:
            issues.append(f"bounds_mismatch(got={size_uu}, expected={exp_uu}, delta={axis_deltas})")
        if abs(bmin[2]) > 1.0:
            issues.append(f"pivot_minZ_off(minZ={bmin[2]})")

        # Slots & MaterialInstances & bound textures
        static_mats = list(mesh.get_editor_property("static_materials"))
        if len(static_mats) < 1:
            issues.append("zero_material_slots")
        if len(static_mats) != len(item["slots"]):
            issues.append(f"slot_count({len(static_mats)})!=expected({len(item['slots'])})")

        slot_reports: list[dict[str, Any]] = []
        plan_by_slot_name: dict[str, dict[str, Any]] = {}
        for sp in item["slots"]:
            plan_by_slot_name[sp["fbxSlotName"]] = sp
            plan_by_slot_name[sp["fullSlotName"]] = sp
        for i, sm_slot in enumerate(static_mats):
            imp_name = str(sm_slot.get_editor_property("imported_material_slot_name"))
            sp = plan_by_slot_name.get(imp_name) or (item["slots"][i] if i < len(item["slots"]) else None)
            mat = mesh.get_material(i)
            mat_path = mat.get_path_name() if mat else None
            mat_pkg = mat_path.split(".")[0] if mat_path else None
            slot_issues: list[str] = []
            if mat is None:
                slot_issues.append("null_material")
            elif any(mat_pkg == dm for dm in DEFAULT_MATERIAL_MARKERS):
                slot_issues.append(f"default_material:{mat_pkg}")
            elif not isinstance(mat, u.MaterialInstanceConstant):
                slot_issues.append(f"not_MI:{type(mat).__name__}")

            parent_pkg = None
            tex_audit: dict[str, Any] = {}
            if isinstance(mat, u.MaterialInstanceConstant):
                par = mat.get_editor_property("parent")
                parent_pkg = par.get_path_name().split(".")[0] if par else None
                if sp and parent_pkg != sp["master"]:
                    slot_issues.append(f"parent({parent_pkg})!=expected({sp['master']})")
                for k, pname in TEX_PARAMS.items():
                    bound = mel.get_material_instance_texture_parameter_value(mat, pname)
                    if bound is None:
                        slot_issues.append(f"unbound:{pname}")
                    else:
                        bpkg = bound.get_path_name().split(".")[0]
                        is_def = (sp["textures"][k]["isDefaultFallback"] if sp else False)
                        ta = audit_texture_ue(bpkg, k, expect_2k=(not is_def))
                        tex_audit[k] = {
                            "package": bpkg,
                            "size": [ta.get("sizeX"), ta.get("sizeY")],
                            "compression": ta.get("compression"),
                            "srgb": ta.get("srgb"),
                            "flipGreen": ta.get("flipGreen"),
                            "ok": ta["ok"],
                        }
                        if not ta["ok"]:
                            slot_issues.append(f"tex_{k}:{','.join(ta['issues'])}")
            if slot_issues:
                issues.extend([f"slot[{i}]:{x}" for x in slot_issues])
            slot_reports.append({
                "index": i,
                "importedSlotName": imp_name,
                "materialInstance": mat_pkg,
                "parentMaster": parent_pkg,
                "role": sp["role"] if sp else None,
                "textures": tex_audit,
                "ok": len(slot_issues) == 0,
            })

        ok = len(issues) == 0
        if ok:
            models_passed += 1
        models_audit.append({
            "key": item["key"],
            "slug": item["slug"],
            "category": item["category"],
            "package": item["ueMesh"],
            "diskPath": rel_posix(pkg_to_disk(item["ueMesh"])),
            "trianglesLod0": tris,
            "expectedTriangles": item["expectedTris"],
            "naniteEnabled": nanite_on,
            "simpleCollisionCount": simple_col,
            "collisionTraceFlag": trace_flag,
            "uvChannelsLod0": uv_channels,
            "generateLightmapUVs": gen_lm_uvs,
            "dstLightmapIndex": dst_lm_idx,
            "lightMapCoordinateIndex": lm_coord_idx,
            "boundsMinUU": bmin,
            "boundsMaxUU": bmax,
            "boundsSizeUU": size_uu,
            "expectedSizeUU": exp_uu,
            "minZUU": bmin[2],
            "slotCount": len(static_mats),
            "slots": slot_reports,
            "ok": ok,
            "issues": issues,
        })

    # 3. 20 Standalone PBR MaterialInstances audit
    materials_audit: list[dict[str, Any]] = []
    materials_passed = 0
    for item in plan["materials"]:
        issues = []
        mi = u.load_asset(item["miPath"])
        if mi is None or not isinstance(mi, u.MaterialInstanceConstant):
            materials_audit.append({
                "key": item["key"],
                "slug": item["slug"],
                "package": item["miPath"],
                "ok": False,
                "issues": ["mi_missing_or_failed_to_load"],
            })
            continue
        par = mi.get_editor_property("parent")
        parent_pkg = par.get_path_name().split(".")[0] if par else None
        if parent_pkg != item["master"]:
            issues.append(f"parent({parent_pkg})!=expected({item['master']})")
        tex_audit = {}
        for k, pname in TEX_PARAMS.items():
            bound = mel.get_material_instance_texture_parameter_value(mi, pname)
            expected_pkg = item["textures"][k]["uePath"]
            if bound is None:
                issues.append(f"unbound:{pname}")
                continue
            bpkg = bound.get_path_name().split(".")[0]
            if bpkg != expected_pkg:
                issues.append(f"{pname}({bpkg})!=expected({expected_pkg})")
            ta = audit_texture_ue(bpkg, k, expect_2k=True)
            tex_audit[k] = {
                "package": bpkg,
                "size": [ta.get("sizeX"), ta.get("sizeY")],
                "compression": ta.get("compression"),
                "srgb": ta.get("srgb"),
                "flipGreen": ta.get("flipGreen"),
                "ok": ta["ok"],
            }
            if not ta["ok"]:
                issues.extend([f"tex_{k}:{x}" for x in ta["issues"]])

        ok = len(issues) == 0
        if ok:
            materials_passed += 1
        materials_audit.append({
            "key": item["key"],
            "slug": item["slug"],
            "category": item["category"],
            "package": item["miPath"],
            "diskPath": rel_posix(pkg_to_disk(item["miPath"])),
            "parentMaster": parent_pkg,
            "role": item["role"],
            "bcChannels": item["bcChannels"],
            "textures": tex_audit,
            "ok": ok,
            "issues": issues,
        })

    masters_ok = all(v["ok"] for v in masters_audit.values())
    total_assets = len(models_audit) + len(materials_audit)
    total_passed = models_passed + materials_passed
    return {
        "masters": masters_audit,
        "mastersOk": masters_ok,
        "models": models_audit,
        "materials": materials_audit,
        "summary": {
            "total": total_assets,
            "passed": total_passed,
            "failed": total_assets - total_passed,
            "passedRatio": f"{total_passed}/{total_assets}",
            "modelsTotal": len(models_audit),
            "modelsPassed": models_passed,
            "materialsTotal": len(materials_audit),
            "materialsPassed": materials_passed,
            "mastersOk": masters_ok,
        },
    }


def run_ue_pipeline(plan: dict[str, Any], force: bool, audit_only: bool) -> dict[str, Any]:
    project_dir = Path(u.Paths.project_dir()).resolve()
    expected_project_dir = (REPO / "unreal" / "Unmatched").resolve()
    if project_dir != expected_project_dir:
        raise RuntimeError(f"Unexpected UE project dir: {project_dir} != {expected_project_dir}")

    eal = u.EditorAssetLibrary
    t0 = time.time()
    import_errors: list[str] = []
    master_results: dict[str, Any] = {}
    import_counts = {
        "texturesImported": 0,
        "texturesReimported": 0,
        "texturesUnchanged": 0,
        "meshesImported": 0,
        "meshesReimported": 0,
        "meshesUnchanged": 0,
        "misCreated": 0,
        "misUpdated": 0,
        "misUnchanged": 0,
    }

    if not audit_only:
        u.log("[StarterCC0] Step 1/4: Building/verifying 3 Starter CC0 master materials...")
        for mpath, mode in (
            (MASTER_OPAQUE, "opaque"),
            (MASTER_MASKED, "masked"),
            (MASTER_TRANSLUCENT, "translucent"),
        ):
            master_results[mpath] = build_starter_master(mpath, mode, force)
            u.log(f"[StarterCC0] Master {mpath}: {master_results[mpath]['action']}")

        u.log(f"[StarterCC0] Step 2/4: Importing {len(plan['models'])} normalized UM_FBX_v1 models...")
        for idx, item in enumerate(plan["models"], start=1):
            slug = item["slug"]
            try:
                mi_objs_by_idx: dict[int, Any] = {}
                for sp in item["slots"]:
                    tex_objs = {}
                    for k in ("BC", "N", "ORM"):
                        tinfo = sp["textures"][k]
                        if tinfo["isDefaultFallback"]:
                            tex_obj = u.load_asset(tinfo["uePath"])
                            if tex_obj is None:
                                raise RuntimeError(f"Missing default texture {tinfo['uePath']}")
                            tex_objs[k] = tex_obj
                        else:
                            tres = import_texture_ue(tinfo["source"], tinfo["uePath"], k, force)
                            act = tres["action"]
                            if act == "imported":
                                import_counts["texturesImported"] += 1
                            elif act == "reimported":
                                import_counts["texturesReimported"] += 1
                            else:
                                import_counts["texturesUnchanged"] += 1
                            tex_objs[k] = u.load_asset(tinfo["uePath"])

                    mres = ensure_mi_ue(
                        sp["miPath"],
                        sp["master"],
                        tex_objs,
                        sp["scalars"],
                        sp["vectors"],
                        force,
                    )
                    mact = mres["action"]
                    if mact == "created":
                        import_counts["misCreated"] += 1
                    elif mact == "updated":
                        import_counts["misUpdated"] += 1
                    else:
                        import_counts["misUnchanged"] += 1
                    mi_objs_by_idx[sp["index"]] = u.load_asset(sp["miPath"])

                sres = import_static_mesh_ue(item["fbxAbs"], item["ueMesh"], item["fbxSha256"], force)
                sact = sres["action"]
                if sact == "imported":
                    import_counts["meshesImported"] += 1
                elif sact == "reimported":
                    import_counts["meshesReimported"] += 1
                else:
                    import_counts["meshesUnchanged"] += 1

                mesh = u.load_asset(item["ueMesh"])
                cfg = configure_mesh_ue(mesh, item["slots"], mi_objs_by_idx)
                if cfg["changes"] or sact != "unchanged":
                    if not eal.save_loaded_asset(mesh, False):
                        raise RuntimeError(f"Could not save StaticMesh {item['ueMesh']}")

                u.log(f"[StarterCC0] Model {idx:2d}/{len(plan['models'])} {slug}: mesh={sact} slots={cfg['slotCount']} changes={len(cfg['changes'])}")
                if idx % 8 == 0:
                    try:
                        u.SystemLibrary.collect_garbage()
                    except Exception:
                        pass
            except Exception as exc:
                msg = f"model:{slug}: {type(exc).__name__}: {exc}"
                import_errors.append(msg)
                u.log_error(f"[StarterCC0] ERROR {msg}")

        u.log(f"[StarterCC0] Step 3/4: Importing {len(plan['materials'])} standalone 2K PBR texture sets...")
        for idx, item in enumerate(plan["materials"], start=1):
            slug = item["slug"]
            try:
                tex_objs = {}
                for k in ("BC", "N", "ORM"):
                    tinfo = item["textures"][k]
                    tres = import_texture_ue(tinfo["source"], tinfo["uePath"], k, force)
                    act = tres["action"]
                    if act == "imported":
                        import_counts["texturesImported"] += 1
                    elif act == "reimported":
                        import_counts["texturesReimported"] += 1
                    else:
                        import_counts["texturesUnchanged"] += 1
                    tex_objs[k] = u.load_asset(tinfo["uePath"])

                mres = ensure_mi_ue(item["miPath"], item["master"], tex_objs, {}, {}, force)
                mact = mres["action"]
                if mact == "created":
                    import_counts["misCreated"] += 1
                elif mact == "updated":
                    import_counts["misUpdated"] += 1
                else:
                    import_counts["misUnchanged"] += 1

                u.log(f"[StarterCC0] Material {idx:2d}/{len(plan['materials'])} {slug}: mi={mact} parent={item['master'].rsplit('/', 1)[-1]}")
                if idx % 10 == 0:
                    try:
                        u.SystemLibrary.collect_garbage()
                    except Exception:
                        pass
            except Exception as exc:
                msg = f"material:{slug}: {type(exc).__name__}: {exc}"
                import_errors.append(msg)
                u.log_error(f"[StarterCC0] ERROR {msg}")

        # Flush & save any dirty loaded packages cleanly
        try:
            u.EditorLoadingAndSavingUtils.save_dirty_packages(False, True)
        except Exception:
            pass

    u.log("[StarterCC0] Step 4/4: Running full in-editor UE5 verification audit pass...")
    audit = audit_all_ue(plan)
    elapsed = round(time.time() - t0, 1)

    git_info = check_git_tracking()
    ok = (
        len(plan["errors"]) == 0
        and len(import_errors) == 0
        and audit["mastersOk"]
        and audit["summary"]["failed"] == 0
        and audit["summary"]["passed"] == audit["summary"]["total"]
    )

    return {
        "schema": SCHEMA_OUT,
        "tool": "tools/art/map_surface/import_starter_cc0_ue5.py",
        "importerVersion": IMPORTER_VERSION,
        "engine": str(u.SystemLibrary.get_engine_version()),
        "project": rel_posix(UPROJECT),
        "ueContentRoot": UE_ROOT,
        "sourceBuildReport": rel_posix(BUILD_REPORT_PATH),
        "sourceManifest": rel_posix(MANIFEST_PATH),
        "ok": ok,
        "passed": audit["summary"]["passedRatio"],
        "summary": {
            **audit["summary"],
            "importCounts": import_counts,
            "elapsedSeconds": elapsed,
        },
        "gitTracking": git_info,
        "masters": audit["masters"],
        "masterActions": master_results,
        "models": audit["models"],
        "materials": audit["materials"],
        "planErrors": plan["errors"],
        "importErrors": import_errors,
    }


# --------------------------------------------------------------------------- Plain Python UE launcher
def find_ue_cmd(explicit: str | None = None) -> Path:
    cands: list[Path] = []
    if explicit:
        cands.append(Path(explicit))
    env_ue = os.environ.get("UNREAL_EDITOR_CMD")
    if env_ue:
        cands.append(Path(env_ue))
    cands.extend(DEFAULT_UE_CANDIDATES)
    for c in cands:
        if c.is_file():
            return c.resolve()
    raise FileNotFoundError("Could not locate UE 5.9 UnrealEditor-Cmd.exe. Pass --ue-cmd or set UNREAL_EDITOR_CMD.")


def check_blocking_unreal() -> list[str]:
    """Return blocking processes: interactive UnrealEditor, UBT, or competing StarterCC0 import."""
    try:
        r = subprocess.run(
            [
                "powershell",
                "-NoProfile",
                "-Command",
                "Get-CimInstance Win32_Process | Where-Object { $_.Name -match 'UnrealEditor|UnrealBuildTool|UBT' } | "
                "ForEach-Object { \"$($_.ProcessId)|$($_.Name)|$($_.CommandLine)\" }",
            ],
            capture_output=True,
            text=True,
            timeout=15,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        blocking: list[str] = []
        for ln in (r.stdout or "").splitlines():
            ln = ln.strip()
            if not ln:
                continue
            parts = ln.split("|", 2)
            name = parts[1] if len(parts) > 1 else ""
            cmd = parts[2] if len(parts) > 2 else ""
            cmd_low = cmd.lower()
            if "unrealbuildtool" in name.lower() or "ubt" in name.lower():
                blocking.append(ln)
            elif "import_starter_cc0_ue5" in cmd_low:
                blocking.append(ln)
            elif "unmatched.uproject" in cmd_low and "-unattended" not in cmd_low and "-run=" not in cmd_low:
                # Interactive user Unreal Editor holding project locks
                blocking.append(ln)
        return blocking
    except Exception:
        return []


def launch_ue(args) -> int:
    blocking = check_blocking_unreal()
    if blocking:
        print("ERROR: Blocking Unreal/UBT process is running; refusing to launch UnrealEditor-Cmd:")
        for line in blocking:
            print("  " + line)
        return 2

    ue_cmd = find_ue_cmd(args.ue_cmd)
    script_parts = [HERE.as_posix()]
    if args.slugs:
        script_parts.extend(["--slugs", args.slugs])
    if args.force:
        script_parts.append("--force")
    if args.audit_only:
        script_parts.append("--audit-only")
    if args.report:
        script_parts.extend(["--report", Path(args.report).resolve().as_posix()])
    script_arg = " ".join(script_parts)

    log_dir = REPO / "unreal" / "Unmatched" / "Saved" / "Logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    abs_log = log_dir / "StarterCC0Import.log"

    cmd = [
        str(ue_cmd),
        str(UPROJECT),
        "-run=pythonscript",
        f"-script={script_arg}",
        "-unattended",
        "-nosplash",
        "-AllowCommandletRendering",
        "-nosound",
        "-nop4",
        "-ini:EditorPerProjectUserSettings:[/Script/ModelContextProtocol.ModelContextProtocolSettings]:bAutoStartServer=False",
        f"-abslog={abs_log}",
    ]
    print("Launching UE 5.9 headless import:")
    print("  " + " ".join(cmd))
    t0 = time.time()
    proc = subprocess.run(
        cmd,
        cwd=str(REPO),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    dt = round(time.time() - t0, 1)
    for line in (proc.stdout or "").splitlines():
        if "StarterCC0" in line or "STARTERCC0-" in line or "Error:" in line:
            print(line)
    print(f"UnrealEditor-Cmd exited code={proc.returncode} in {dt}s (full log: {rel_posix(abs_log)})")
    return proc.returncode


# --------------------------------------------------------------------------- Entry point
def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Import and verify all 55 Starter CC0 assets in UE 5.9")
    ap.add_argument("--check", action="store_true", help="Plain Python source & path-length pre-check (no UE)")
    ap.add_argument("--run-ue", action="store_true", help="Plain Python: launch headless UnrealEditor-Cmd.exe")
    ap.add_argument("--ue-cmd", default=None, help="Explicit path to UnrealEditor-Cmd.exe")
    ap.add_argument("--slugs", default="", help="Optional comma-separated subset of slugs to import/verify")
    ap.add_argument("--force", action="store_true", help="Force reimport/rebuild even if SHA tags match")
    ap.add_argument("--audit-only", action="store_true", help="Skip importing and only run in-editor verification")
    ap.add_argument("--report", default=str(DEFAULT_OUT_REPORT), help="Output JSON verification report path")
    args, _ = ap.parse_known_args(argv)

    if args.run_ue and u is None:
        return launch_ue(args)

    slugs_filter = {s.strip() for s in args.slugs.split(",") if s.strip()} or None
    plan = build_plan(BUILD_REPORT_PATH, MANIFEST_PATH, slugs_filter)

    if args.check or u is None:
        max_mesh_disk = max((len(str(pkg_to_disk(m["ueMesh"]))) for m in plan["models"]), default=0)
        max_aux_disk = 0
        for m in plan["models"]:
            for sp in m["slots"]:
                max_aux_disk = max(max_aux_disk, len(str(pkg_to_disk(sp["miPath"]))))
                for tinfo in sp["textures"].values():
                    if not tinfo["isDefaultFallback"]:
                        max_aux_disk = max(max_aux_disk, len(str(pkg_to_disk(tinfo["uePath"]))))
        for mat in plan["materials"]:
            max_aux_disk = max(max_aux_disk, len(str(pkg_to_disk(mat["miPath"]))))
            for tinfo in mat["textures"].values():
                max_aux_disk = max(max_aux_disk, len(str(pkg_to_disk(tinfo["uePath"]))))
        git_info = check_git_tracking()
        summary = {
            "mode": "check",
            "counts": plan["counts"],
            "maxMeshDiskPathLen": max_mesh_disk,
            "maxAuxDiskPathLen": max_aux_disk,
            "errors": plan["errors"],
            "gitTracking": git_info,
            "ok": len(plan["errors"]) == 0,
        }
        print(json.dumps(summary, indent=2, ensure_ascii=False))
        return 0 if summary["ok"] else 1

    if plan["errors"]:
        raise RuntimeError(f"Source verification failed before UE import: {plan['errors'][:5]}")

    report = run_ue_pipeline(plan, force=args.force, audit_only=args.audit_only)
    out_path = Path(args.report)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    s = report["summary"]
    status = "ok" if report["ok"] else "failed"
    msg = (
        f"STARTERCC0-UE5-RESULT {status} passed={s['passedRatio']} "
        f"models={s['modelsPassed']}/{s['modelsTotal']} materials={s['materialsPassed']}/{s['materialsTotal']} "
        f"mastersOk={s['mastersOk']} elapsed={s['elapsedSeconds']}s report={rel_posix(out_path)}"
    )
    print(msg)
    u.log(msg)
    if not report["ok"]:
        for m in report["models"]:
            if not m["ok"]:
                u.log_error(f"[StarterCC0] AUDIT FAIL model {m['slug']}: {m['issues']}")
        for m in report["materials"]:
            if not m["ok"]:
                u.log_error(f"[StarterCC0] AUDIT FAIL material {m['slug']}: {m['issues']}")
        raise RuntimeError(f"Starter CC0 UE5 import/audit failed: {s['passedRatio']} (see {out_path})")
    return 0


if __name__ == "__main__":
    code = main(sys.argv[1:])
    if u is None:
        sys.exit(code)
    elif code != 0:
        raise RuntimeError("Starter CC0 UE5 import failed")
