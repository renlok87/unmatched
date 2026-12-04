#!/usr/bin/env python3
"""Idempotent UE 5.9 importer for all 6 Wave-2 original 4K game surface plates.

Imports the 100% ENV-U3 clean 4096x4096 plates staged by
tools/art/map_surface/build_wave2_plates_and_layouts.py under
art/mapkit-library/wave2-plates/<slug>/ into the exact Unreal Engine 5.9
/Game/EnvMaps/ contract used by Marmoreal, Sarpedon, and Soho:

  /Game/EnvMaps/M_MapBoard                                 lit surface master material (graph v2)
  /Game/EnvMaps/<Pascal>/T_<Pascal>_Map_BC_4K              TC_DEFAULT, sRGB, mips
  /Game/EnvMaps/<Pascal>/T_<Pascal>_Map_GameMask_4K        TC_GRAYSCALE, linear, mips
  /Game/EnvMaps/Data/<Pascal>/T_<Pascal>_Map_GameSDF_4K    TC_HDR (RGBA16F), linear, mips (uncooked Data/)
  /Game/EnvMaps/Data/<Pascal>/T_<Pascal>_Map_SpaceID_4K    TC_HALF_FLOAT (R16F), linear, nearest, no mips (Data/)
  /Game/EnvMaps/<Pascal>/MI_<Pascal>_MapBoard              child of M_MapBoard with BaseColor, GameMask & mapGrade

Before importing any file, every PNG header (4096x4096, exact bit depth & color type)
and SHA-256 is verified against docs/art-pipeline/map-kits/wave2-build-report.json,
and every destination asset path and mapGrade is cross-checked against
docs/art-pipeline/map-kits/wave2-profiles-draft.json.

Idempotent:
  - Textures whose EnvMapsSourceSha256 metadata tag matches the build report and
    whose compression / sRGB / mipGen / filter / lodGroup / neverStream settings
    already match are skipped as "unchanged" (unless --force).
  - Shared master /Game/EnvMaps/M_MapBoard (and readability materials M_MapFrameWood,
    M_MapContactShadow) are reused if their EnvMapsGraphVersion matches.
  - MI_<Pascal>_MapBoard parameters are always applied deterministically.

Run (ONLY when UnrealEditor / other UnrealEditor-Cmd processes are closed):
  UnrealEditor-Cmd.exe <repo>/unreal/Unmatched/Unmatched.uproject -run=pythonscript \
      -script="<repo>/tools/art/map_surface/import_wave2_plates_ue5.py" \
      -unattended -nosplash -nullrhi

Plain Python pre-flight check (no UE required; verifies PNG headers, SHA-256s, and profile parity):
  python -B tools/art/map_surface/import_wave2_plates_ue5.py --check
"""
from __future__ import annotations

import argparse
import json
import os
import struct
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
_TOOLS_DIR = HERE.parents[1]
if str(_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_TOOLS_DIR))
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from _common import main_checkout_root  # noqa: E402
from _common.io import sha256_file  # noqa: E402
import ue_import_map_surface as base_imp  # noqa: E402

try:  # inside UnrealEditor(-Cmd) only; --check runs in plain Python
    import unreal as u  # type: ignore
except ImportError:  # pragma: no cover - plain Python
    u = None

MAIN_CHECKOUT = main_checkout_root(Path(__file__))
DEFAULT_BUILD_REPORT = REPO / "docs/art-pipeline/map-kits/wave2-build-report.json"
DEFAULT_PROFILES_DRAFT = REPO / "docs/art-pipeline/map-kits/wave2-profiles-draft.json"

WAVE2_MAPS: dict[str, str] = {
    "azuchi-castle": "AzuchiCastle",
    "venice": "Venice",
    "globe-theatre": "GlobeTheatre",
    "yukon": "Yukon",
    "yukon-1900": "Yukon1900",
    "heorot": "Heorot",
}

# Expected PNG IHDR tuple (width, height, bit_depth, color_type) per layer
# PNG color_type: 0=Grayscale, 2=RGB, 6=RGBA
EXPECTED_PNG_IHDR: dict[str, tuple[int, int, int, int]] = {
    "bc": (4096, 4096, 8, 2),
    "mask": (4096, 4096, 8, 0),
    "sdf": (4096, 4096, 16, 6),
    "id": (4096, 4096, 16, 0),
}

LAYER_SUFFIX: dict[str, str] = base_imp.LAYERS  # {"bc": "BC", "mask": "GameMask", "sdf": "GameSDF", "id": "SpaceID"}
DATA_LAYERS: tuple[str, ...] = base_imp.DATA_LAYERS  # ("sdf", "id")


def plates_root(arg: str | None) -> Path:
    for cand in (arg, os.environ.get("UM_WAVE2_PLATES_DIR")):
        if cand:
            return Path(cand)
    local = REPO / "art/mapkit-library/wave2-plates"
    return local if local.is_dir() else MAIN_CHECKOUT / "art/mapkit-library/wave2-plates"


def inspect_png_ihdr(path: Path) -> tuple[int, int, int, int]:
    with path.open("rb") as fh:
        header = fh.read(26)
    if len(header) != 26 or header[:16] != b"\x89PNG\r\n\x1a\n\x00\x00\x00\x0dIHDR":
        raise ValueError("invalid PNG IHDR header")
    return struct.unpack(">IIBB", header[16:26])


def profile_grade_to_mi_grade(map_grade: dict) -> dict:
    """Convert camelCase S08ArtBoardProfiles.json lightProfile.mapGrade into ue_import_map_surface.mi_params() format."""
    return {
        "ev": float(map_grade.get("nightEV", base_imp.DEFAULT_GRADE["ev"])),
        "saturation": float(map_grade.get("nightSaturation", base_imp.DEFAULT_GRADE["saturation"])),
        "lift": float(map_grade.get("lift", base_imp.DEFAULT_GRADE["lift"])),
        "tint_lin_luma_normalised": [
            float(v) for v in (map_grade.get("nightTintLinear") or base_imp.DEFAULT_GRADE["tint_lin_luma_normalised"])[:3]
        ],
        "mask_saturation": float(map_grade.get("maskSaturation", 1.0)),
        "lift_saturation": float(map_grade.get("liftSaturation", 1.0)),
        "mask_inverse_tint_lin": [
            float(v) for v in (map_grade.get("maskInverseTintLinear") or [1.0, 1.0, 1.0])[:3]
        ],
    }


def load_wave2_metadata(report_path: Path, draft_path: Path) -> tuple[dict, dict, dict]:
    if not report_path.is_file():
        raise RuntimeError(f"Wave-2 build report missing: {report_path} (run build_wave2_plates_and_layouts.py first)")
    if not draft_path.is_file():
        raise RuntimeError(f"Wave-2 draft profiles missing: {draft_path} (run build_wave2_plates_and_layouts.py first)")

    report_doc = json.loads(report_path.read_text(encoding="utf-8"))
    if report_doc.get("schema") != "unmatched.map-kit.wave2-build-report/1":
        raise RuntimeError(f"{report_path}: unexpected schema {report_doc.get('schema')!r}")

    draft_doc = json.loads(draft_path.read_text(encoding="utf-8"))
    if draft_doc.get("schema") != "unmatched.s08-art-board-profiles-draft/1":
        raise RuntimeError(f"{draft_path}: unexpected schema {draft_doc.get('schema')!r}")

    lights_by_id = draft_doc.get("lightProfiles") or {}
    boards_by_pascal: dict[str, dict] = {}
    for board in draft_doc.get("boards") or []:
        map_img = board.get("mapImage") or {}
        if map_img.get("name"):
            boards_by_pascal[str(map_img["name"])] = board
    return report_doc, lights_by_id, boards_by_pascal


def verify_wave2_sources(
    keys: list[str],
    root: Path,
    report_doc: dict,
    lights_by_id: dict,
    boards_by_pascal: dict,
) -> dict:
    """Verify every source PNG exists, has exact 4096x4096 IHDR + SHA-256, and matches draft profile asset paths."""
    plan: dict[str, dict] = {}
    maps_meta = report_doc.get("maps") or {}
    for slug in keys:
        pascal = WAVE2_MAPS[slug]
        meta = maps_meta.get(slug)
        board_draft = boards_by_pascal.get(pascal)
        entry: dict = {
            "slug": slug,
            "name": pascal,
            "layers": {},
            "ok": True,
        }
        if not meta:
            entry.update(ok=False, error=f"{slug}: missing in wave2-build-report.json")
            plan[slug] = entry
            continue
        if not meta.get("envU3Clean") or int(meta.get("copyrightedSourcePixels", -1)) != 0:
            entry.update(ok=False, error=f"{slug}: failed ENV-U3 clean metadata assertion")
            plan[slug] = entry
            continue
        if not board_draft:
            entry.update(ok=False, error=f"{slug}: missing draft board profile for {pascal}")
            plan[slug] = entry
            continue

        light_id = board_draft.get("light")
        light_prof = lights_by_id.get(light_id)
        if not light_prof or "mapGrade" not in light_prof:
            entry.update(ok=False, error=f"{slug}: lightProfile {light_id!r} missing mapGrade in wave2-profiles-draft.json")
            plan[slug] = entry
            continue

        mi_asset = f"{base_imp.ROOT}/{pascal}/MI_{pascal}_MapBoard"
        draft_map_img = board_draft.get("mapImage") or {}
        if draft_map_img.get("materialInstance") != mi_asset:
            entry.update(
                ok=False,
                error=f"{slug}: draft materialInstance {draft_map_img.get('materialInstance')!r} != {mi_asset!r}",
            )
            plan[slug] = entry
            continue

        grade = profile_grade_to_mi_grade(light_prof["mapGrade"])
        entry["lightProfile"] = light_id
        entry["materialInstance"] = mi_asset
        entry["grade"] = grade
        entry["miParams"] = base_imp.mi_params(grade)

        plates_meta = meta.get("plates") or {}
        for layer in LAYER_SUFFIX:
            pmeta = plates_meta.get(layer) or {}
            fname = pmeta.get("filename") or f"{base_imp.asset_name(pascal, layer)}.png"
            src = root / slug / fname
            expected_asset = f"{base_imp.asset_folder(pascal, layer)}/{base_imp.asset_name(pascal, layer)}"
            item: dict = {
                "source": str(src),
                "asset": expected_asset,
                "sha256Manifest": pmeta.get("sha256"),
                "bytesManifest": pmeta.get("bytes"),
                "format": pmeta.get("format"),
                "verified": False,
            }
            if draft_map_img.get(layer) != expected_asset:
                item["error"] = f"draft profile mapImage.{layer}={draft_map_img.get(layer)!r} != {expected_asset!r}"
            elif not src.is_file():
                item["error"] = "source PNG missing"
            elif not pmeta.get("sha256"):
                item["error"] = "missing sha256 in wave2-build-report.json"
            else:
                try:
                    ihdr = inspect_png_ihdr(src)
                    exp_ihdr = EXPECTED_PNG_IHDR[layer]
                    if ihdr != exp_ihdr:
                        item["error"] = f"PNG IHDR {ihdr} != expected {exp_ihdr}"
                    else:
                        got_sha = sha256_file(src)
                        got_bytes = src.stat().st_size
                        item.update(
                            sha256=got_sha,
                            bytes=got_bytes,
                            size=[ihdr[0], ihdr[1]],
                            bitDepth=ihdr[2],
                            colorType=ihdr[3],
                        )
                        if got_sha != pmeta["sha256"]:
                            item["error"] = "sha256 differs from wave2-build-report.json (re-run build_wave2_plates_and_layouts.py)"
                        elif pmeta.get("bytes") is not None and got_bytes != int(pmeta["bytes"]):
                            item["error"] = f"byte length {got_bytes} != report {pmeta['bytes']}"
                        else:
                            item["verified"] = True
                except (OSError, ValueError) as exc:
                    item["error"] = str(exc)

            entry["ok"] = entry["ok"] and item["verified"]
            entry["layers"][layer] = item
        plan[slug] = entry
    return plan


def run_wave2_import(plan: dict, force: bool, skip_readability: bool = False) -> tuple[dict, bool]:
    """Execute idempotent UE 5.9 texture + M_MapBoard + MI_<Pascal>_MapBoard import."""
    if u is None:
        raise RuntimeError("run_wave2_import requires Unreal Engine Python (unreal module)")

    result: dict = {}
    ok = True
    master_material = None

    if not skip_readability:
        readability = {}
        for key, builder in (
            ("frameWood", base_imp.build_frame_wood),
            ("contactShadow", base_imp.build_contact_shadow),
        ):
            try:
                readability[key] = builder(force)
            except Exception as exc:  # noqa: BLE001 - report and continue importing maps
                readability[key] = {"action": "failed", "error": str(exc)}
                ok = False
        result["_readability"] = readability

    for slug, entry in plan.items():
        pascal = entry["name"]
        out: dict = {"layers": {}}
        result[slug] = out
        if not entry["ok"]:
            out["skipped"] = "source verification failed; nothing imported for this map"
            ok = False
            continue

        textures = {}
        for layer, item in entry["layers"].items():
            try:
                out["layers"][layer] = base_imp.import_texture(item, layer, pascal, force)
                textures[layer] = u.load_asset(item["asset"])
                if textures[layer] is None:
                    raise RuntimeError(f"failed to load imported texture {item['asset']}")
            except Exception as exc:  # noqa: BLE001
                out["layers"][layer] = {"action": "failed", "error": str(exc)}
                ok = False

        if "bc" not in textures or "mask" not in textures:
            out["materialInstance"] = {"action": "skipped", "error": "BC or GameMask texture missing"}
            ok = False
            continue

        try:
            if master_material is None:
                out["masterMaterial"] = base_imp.build_material(textures["bc"], textures["mask"], force)
                master_material = u.load_asset(base_imp.MATERIAL_PATH)
                if master_material is None:
                    raise RuntimeError(f"master material missing after build: {base_imp.MATERIAL_PATH}")
            out["materialInstance"] = base_imp.build_instance(pascal, master_material, textures, entry["grade"])
        except Exception as exc:  # noqa: BLE001
            out["materialInstance"] = {"action": "failed", "error": str(exc)}
            ok = False

    return result, ok


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument(
        "--maps",
        default=",".join(WAVE2_MAPS.keys()),
        help="comma-separated Wave-2 map slugs (default: all 6)",
    )
    parser.add_argument(
        "--plates-dir",
        default=None,
        help="directory containing <slug>/T_<Pascal>_Map_*_4K.png (default: art/mapkit-library/wave2-plates)",
    )
    parser.add_argument(
        "--build-report",
        default=str(DEFAULT_BUILD_REPORT),
        help="path to docs/art-pipeline/map-kits/wave2-build-report.json",
    )
    parser.add_argument(
        "--profiles-draft",
        default=str(DEFAULT_PROFILES_DRAFT),
        help="path to docs/art-pipeline/map-kits/wave2-profiles-draft.json",
    )
    parser.add_argument("--report", default=None, help="output import report JSON path")
    parser.add_argument("--check", action="store_true", help="plain Python pre-flight check only (no UE import)")
    parser.add_argument("--force", action="store_true", help="re-import textures and rebuild M_MapBoard even if tags match")
    parser.add_argument("--skip-readability", action="store_true", help="skip checking M_MapFrameWood / M_MapContactShadow")
    args = parser.parse_args(argv)

    keys = [k.strip() for k in args.maps.split(",") if k.strip()]
    unknown = [k for k in keys if k not in WAVE2_MAPS]
    if unknown:
        print(f"unknown Wave-2 map slug(s) {unknown}; known: {list(WAVE2_MAPS.keys())}")
        return 2
    if not keys:
        parser.error("--maps requires at least one Wave-2 map slug")

    started = time.time()
    root = plates_root(args.plates_dir)
    report_doc, lights_by_id, boards_by_pascal = load_wave2_metadata(
        Path(args.build_report),
        Path(args.profiles_draft),
    )

    mode = "check" if (args.check or u is None) else "import"
    out_report: dict = {
        "schema": "unmatched.wave2-env-maps-ue-import/1",
        "tool": "tools/art/map_surface/import_wave2_plates_ue5.py",
        "mode": mode,
        "platesRoot": str(root),
        "contentRoot": base_imp.ROOT,
        "dataRoot": base_imp.DATA_ROOT,
        "material": base_imp.MATERIAL_PATH,
        "graphVersion": base_imp.GRAPH_VERSION,
        "mapsCount": len(keys),
    }

    plan = verify_wave2_sources(keys, root, report_doc, lights_by_id, boards_by_pascal)
    ok = all(entry["ok"] for entry in plan.values())
    out_report["maps"] = plan

    if mode == "import":
        imported, import_ok = run_wave2_import(plan, args.force, skip_readability=args.skip_readability)
        if "_readability" in imported:
            out_report["readabilityMaterials"] = imported.pop("_readability")
        for slug, value in imported.items():
            out_report["maps"][slug]["ue"] = value
        ok = ok and import_ok
        out_report["engine"] = str(u.SystemLibrary.get_engine_version())

    out_report["ok"] = ok
    out_report["seconds"] = round(time.time() - started, 2)

    if args.report:
        report_path = Path(args.report)
    elif u is not None:
        report_path = Path(u.Paths.project_saved_dir()) / "EnvMaps" / "wave2-ue-import-report.json"
    else:
        report_path = None

    if report_path is not None:
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(json.dumps(out_report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
        out_report["reportPath"] = str(report_path)

    verified_count = sum(1 for entry in plan.values() if entry["ok"])
    print("WAVE2-ENVMAPS-IMPORT-REPORT " + json.dumps(out_report, ensure_ascii=False))
    print(
        f"WAVE2-ENVMAPS-IMPORT-RESULT {'ok' if ok else 'failed'} "
        f"mode={mode} verified={verified_count}/{len(keys)} maps={','.join(keys)}"
    )
    return 0 if ok else 1


if __name__ == "__main__":
    code = main(sys.argv[1:])
    if u is None:
        sys.exit(code)
    elif code != 0:
        raise RuntimeError("Wave-2 ENVMAPS import failed - see WAVE2-ENVMAPS-IMPORT-REPORT")
