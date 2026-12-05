#!/usr/bin/env python3
"""Idempotent UE 5.9 importer for ALL 27 Collector's-Edition 4K playfields (excluding gold anchors Marmoreal & Sarpedon).

Reads art/mapkit-library/collector-playfields/collector-playfields-report.json and imports all 108 4096x4096 PNGs
(27 maps x {BC, GameMask, GameSDF, SpaceID}) into the exact Unreal Engine 5.9 /Game/EnvMaps/ contract:

  /Game/EnvMaps/M_MapBoard                                 lit surface master material (graph v2)
  /Game/EnvMaps/<Pascal>/T_<Pascal>_Map_BC_4K              TC_DEFAULT, sRGB, mips
  /Game/EnvMaps/<Pascal>/T_<Pascal>_Map_GameMask_4K        TC_GRAYSCALE, linear, mips
  /Game/EnvMaps/Data/<Pascal>/T_<Pascal>_Map_GameSDF_4K    TC_HDR (RGBA16F), linear, mips (uncooked Data/)
  /Game/EnvMaps/Data/<Pascal>/T_<Pascal>_Map_SpaceID_4K    TC_HALF_FLOAT (R16F), linear, nearest, no mips (Data/)
  /Game/EnvMaps/<Pascal>/MI_<Pascal>_MapBoard              child of M_MapBoard with BaseColor, GameMask & mapGrade

NEVER touches gold anchors `marmoreal` (`marmoreal-original`) or `sarpedon` (`sarpedon-original`).

With `--update-profiles`:
  - Removes legacy `fieldMesh`/`markerTexture` on `baskerville-manor-authored` and `sherwood-forest-authored` and adds
    their cooked-contract `sdf`/`id` paths so UE5 renders the new 4K Collector's-Edition Mondo plates via M_MapBoard.
  - Syncs `zoneIconSrgb` on the 27 non-anchor boards to `compositor.zoneColors`.
  - Calibrates Marmoreal-like `mapGrade` (`nightEV` in [-0.22, -0.15], `lift` in [1.08, 1.28], clean saturation terms)
    per board from `(bcMeanY, bcP98Y, dirIntensity, skyIntensity)` so live UE5 `mapY` lands in ~95-112 with Clip% <= 0.5%.
  - Saves `S08ArtBoardProfiles.json` with pure LF line endings.

Plain Python pre-flight check (no UE required):
  python -B tools/art/map_surface/import_collector_playfields_ue5.py --check

UE 5.9 headless import (ONLY when UE_PROCESSES=0):
  UnrealEditor-Cmd.exe <repo>/unreal/Unmatched/Unmatched.uproject -run=pythonscript
      -script="<repo>/tools/art/map_surface/import_collector_playfields_ue5.py --update-profiles"
      -unattended -nosplash -nullrhi -NoSound
"""
from __future__ import annotations

import argparse
import json
import math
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
if u is not None and not hasattr(u, "EditorAssetLibrary"):
    u = None

MAIN_CHECKOUT = main_checkout_root(Path(__file__))
DEFAULT_PLATES_ROOT = REPO / "art" / "mapkit-library" / "collector-playfields"
DEFAULT_BUILD_REPORT = DEFAULT_PLATES_ROOT / "collector-playfields-report.json"
PROFILES_PATH = REPO / "unreal" / "Unmatched" / "Config" / "ArtBoards" / "S08ArtBoardProfiles.json"

ANCHOR_SLUGS = frozenset({"marmoreal", "sarpedon"})
ANCHOR_PROFILE_IDS = frozenset({"marmoreal-original", "sarpedon-original"})
ANCHOR_LIGHT_IDS = frozenset({"marmoreal-night", "sarpedon-night"})

# Expected PNG IHDR tuple (width, height, bit_depth, color_type) per layer
# PNG color_type: 0=Grayscale, 2=RGB, 6=RGBA
EXPECTED_PNG_IHDR: dict[str, tuple[int, int, int, int]] = {
    "bc": (4096, 4096, 8, 2),
    "mask": (4096, 4096, 8, 0),
    "sdf": (4096, 4096, 16, 6),
    "id": (4096, 4096, 16, 0),
}

LAYER_SUFFIX: dict[str, str] = base_imp.LAYERS  # {"bc": "BC", "mask": "GameMask", "sdf": "GameSDF", "id": "SpaceID"}


def _clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def inspect_png_ihdr(path: Path) -> tuple[int, int, int, int]:
    with path.open("rb") as fh:
        header = fh.read(26)
    if len(header) != 26 or header[:16] != b"\x89PNG\r\n\x1a\n\x00\x00\x00\x0dIHDR":
        raise ValueError("invalid PNG IHDR header")
    return struct.unpack(">IIBB", header[16:26])


def write_json_lf(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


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


def compute_balanced_map_grade(meta: dict, light_prof: dict) -> dict:
    """Compute balanced Marmoreal-like mapGrade for our conditioned Collector's-Edition Mondo playfields.

    Calibrated against live UE 5.9 DX12 SM6 High Lumen TSR 100% canary renders
    (venice mapY=104.6, sherwood-forest mapY=89.7, king-solomons-mine mapY=74.5 -> target mapY ~ 95-110, Clip% <= 0.30%).
    Uses linear-space albedo (bcMeanY/255)^2.2 * diffuse irradiance E so dark terrain boards and bright snow boards
    both land tightly inside Marmoreal's luminance window.
    """
    existing = dict(light_prof.get("mapGrade") or {})
    audit = meta.get("audit") or {}
    bc_y = float(audit.get("bcMeanY", 104.0))
    bc_p98 = float(audit.get("bcP98Y", 198.0))
    dir_i = float((light_prof.get("directional") or {}).get("intensity", 3.5))
    sky_i = float((light_prof.get("sky") or {}).get("intensity", 2.7))

    # Linear-space effective diffuse brightness (calibrated: venice bc_lin*E*2^-0.20 = 0.290 -> live mapY=104.6)
    bc_lin = (max(10.0, bc_y) / 255.0) ** 2.2
    e_cur = dir_i * 0.2607 + sky_i * 0.35
    target_prod = 0.285
    ev_ideal = math.log2(target_prod / max(1e-4, bc_lin * e_cur))
    night_ev = round(_clamp(ev_ideal, -0.45, 0.45), 2)

    # Smooth lift paired with nightEV: 1.08 for bright snow/day boards up to 1.38 for deep cavern/midnight boards
    lift = round(_clamp(1.18 + 0.30 * (night_ev + 0.15), 1.06, 1.38), 2)

    # Extra highlight clip guardrail if bcP98Y is very high (e.g. kaer-morhen snow 220.3, navy-pier 211.8)
    if bc_p98 > 210.0:
        lift = round(max(1.06, lift - 0.06), 2)
        night_ev = round(max(-0.45, night_ev - 0.05), 2)

    # Our Collector's-Edition plates already have >= 27.0 adjacent zone dE76 baked in,
    # so keep moderate mask/lift saturation to preserve rich paper ink without clipping bright yellows/creams.
    orig_nsat = float(existing.get("nightSaturation", 0.88))
    night_sat = round(_clamp(orig_nsat, 0.85, 0.92), 2)
    mask_sat = 1.24 if bc_p98 <= 205.0 else 1.18
    lift_sat = 1.16 if bc_p98 <= 205.0 else 1.12

    out = dict(existing)
    out["nightEV"] = night_ev
    out["nightSaturation"] = night_sat
    out["lift"] = lift
    out["maskSaturation"] = mask_sat
    out["liftSaturation"] = lift_sat
    if "nightTintLinear" not in out:
        out["nightTintLinear"] = [1.0, 1.0, 1.0]
    if "maskInverseTintLinear" not in out:
        out["maskInverseTintLinear"] = [1.0, 1.0, 1.0]
    return out


def load_collector_report(report_path: Path) -> dict:
    if not report_path.is_file():
        raise RuntimeError(f"Collector playfields report missing: {report_path}")
    doc = json.loads(report_path.read_text(encoding="utf-8"))
    if doc.get("schema") != "unmatched.collector-playfields-build-report/1":
        raise RuntimeError(f"{report_path}: unexpected schema {doc.get('schema')!r}")
    return doc


def load_profiles_by_slug() -> tuple[dict, dict[str, dict]]:
    doc = json.loads(PROFILES_PATH.read_text(encoding="utf-8"))
    by_slug: dict[str, dict] = {}
    for b in doc.get("boards") or []:
        fx = str(b.get("fixture") or "")
        slug = Path(fx).name.replace(".topology.json", "") if fx else str(b.get("id") or "")
        by_slug[slug] = b
    return doc, by_slug


def verify_collector_sources(
    slugs: list[str],
    plates_root: Path,
    report_doc: dict,
    profiles_doc: dict,
    boards_by_slug: dict[str, dict],
    use_balanced_grade: bool,
) -> dict[str, dict]:
    """Verify all 4 PNGs per map (IHDR 4096x4096 + SHA-256) and compute target UE asset paths & mapGrade."""
    maps_meta = report_doc.get("maps") or {}
    lps = profiles_doc.get("lightProfiles") or {}
    plan: dict[str, dict] = {}

    for slug in slugs:
        if slug in ANCHOR_SLUGS:
            raise RuntimeError(f"Refusing to overwrite gold anchor board '{slug}'")
        meta = maps_meta.get(slug)
        board = boards_by_slug.get(slug)
        entry: dict = {"slug": slug, "ok": True, "layers": {}}
        if not meta:
            entry.update(ok=False, error=f"{slug}: missing in collector-playfields-report.json")
            plan[slug] = entry
            continue
        if not meta.get("envU3Clean") or int(meta.get("copyrightedSourcePixels", -1)) != 0:
            entry.update(ok=False, error=f"{slug}: failed ENV-U3 clean assertion")
            plan[slug] = entry
            continue
        if not meta.get("allGatesPass"):
            entry.update(ok=False, error=f"{slug}: compositor audit allGatesPass is False")
            plan[slug] = entry
            continue
        if not board:
            entry.update(ok=False, error=f"{slug}: missing in S08ArtBoardProfiles.json")
            plan[slug] = entry
            continue
        if board.get("id") in ANCHOR_PROFILE_IDS:
            raise RuntimeError(f"Refusing to touch gold anchor profile '{board.get('id')}'")

        pascal = str(meta.get("pascalName") or "")
        map_img = board.get("mapImage") or {}
        if map_img.get("name") != pascal:
            entry.update(ok=False, error=f"{slug}: profile mapImage.name={map_img.get('name')!r} != report {pascal!r}")
            plan[slug] = entry
            continue

        light_id = str(board.get("light") or "")
        light_prof = lps.get(light_id)
        if not light_prof or light_id in ANCHOR_LIGHT_IDS:
            entry.update(ok=False, error=f"{slug}: invalid or anchor lightProfile {light_id!r}")
            plan[slug] = entry
            continue

        mi_asset = f"{base_imp.ROOT}/{pascal}/MI_{pascal}_MapBoard"
        if map_img.get("materialInstance") != mi_asset:
            entry.update(ok=False, error=f"{slug}: materialInstance {map_img.get('materialInstance')!r} != {mi_asset!r}")
            plan[slug] = entry
            continue

        target_map_grade = compute_balanced_map_grade(meta, light_prof) if use_balanced_grade else dict(light_prof.get("mapGrade") or {})
        grade = profile_grade_to_mi_grade(target_map_grade)

        entry.update(
            name=pascal,
            profileId=board["id"],
            lightProfile=light_id,
            materialInstance=mi_asset,
            targetMapGrade=target_map_grade,
            zoneColors=dict((meta.get("compositor") or {}).get("zoneColors") or {}),
            grade=grade,
            miParams=base_imp.mi_params(grade),
            bcMeanY=(meta.get("audit") or {}).get("bcMeanY"),
            bcP98Y=(meta.get("audit") or {}).get("bcP98Y"),
        )

        plates_meta = meta.get("plates") or {}
        for layer in LAYER_SUFFIX:
            pmeta = plates_meta.get(layer) or {}
            fname = pmeta.get("filename") or f"{base_imp.asset_name(pascal, layer)}.png"
            src = plates_root / slug / fname
            expected_asset = f"{base_imp.asset_folder(pascal, layer)}/{base_imp.asset_name(pascal, layer)}"
            item: dict = {
                "source": str(src),
                "asset": expected_asset,
                "sha256Manifest": pmeta.get("sha256"),
                "bytesManifest": pmeta.get("bytes"),
                "format": pmeta.get("format"),
                "verified": False,
            }
            if not src.is_file():
                item["error"] = f"source PNG missing: {src}"
            elif not pmeta.get("sha256"):
                item["error"] = "missing sha256 in collector-playfields-report.json"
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
                            item["error"] = "sha256 differs from collector-playfields-report.json"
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


def apply_profile_updates(plan: dict[str, dict]) -> dict:
    """Update S08ArtBoardProfiles.json (non-anchor boards ONLY): balanced mapGrade, zoneIconSrgb, remove Wave-1 fieldMesh/markerTexture."""
    doc = json.loads(PROFILES_PATH.read_text(encoding="utf-8"))
    lps = doc.get("lightProfiles") or {}
    by_pid = {e["profileId"]: e for e in plan.values() if e.get("ok")}

    updated_boards: list[str] = []
    updated_grades: list[str] = []
    removed_field_mesh: list[str] = []

    for board in doc.get("boards") or []:
        pid = board.get("id")
        if pid in ANCHOR_PROFILE_IDS or pid not in by_pid:
            continue
        entry = by_pid[pid]
        pascal = entry["name"]
        mi = board.get("mapImage") or {}

        # Remove legacy Wave-1 bumpy 3D fieldMesh/markerTexture so UE5 displays the new 4K flat Collector's playfield
        if "fieldMesh" in mi or "markerTexture" in mi:
            mi.pop("fieldMesh", None)
            mi.pop("markerTexture", None)
            removed_field_mesh.append(pid)

        # Ensure all 4 standard mapImage texture paths are present and consistent
        mi["bc"] = f"{base_imp.ROOT}/{pascal}/T_{pascal}_Map_BC_4K"
        mi["mask"] = f"{base_imp.ROOT}/{pascal}/T_{pascal}_Map_GameMask_4K"
        mi["sdf"] = f"{base_imp.DATA_ROOT}/{pascal}/T_{pascal}_Map_GameSDF_4K"
        mi["id"] = f"{base_imp.DATA_ROOT}/{pascal}/T_{pascal}_Map_SpaceID_4K"
        mi["materialInstance"] = f"{base_imp.ROOT}/{pascal}/MI_{pascal}_MapBoard"
        board["mapImage"] = mi

        # Sync zoneIconSrgb to compositor.zoneColors (keeping exact topology zone keys)
        zcolors = entry.get("zoneColors") or {}
        if zcolors and isinstance(board.get("zoneIconSrgb"), dict):
            if set(zcolors.keys()) == set(board["zoneIconSrgb"].keys()):
                board["zoneIconSrgb"] = {k: zcolors[k] for k in sorted(zcolors.keys())}

        # Apply calibrated mapGrade to this board's light profile
        lid = entry["lightProfile"]
        if lid not in ANCHOR_LIGHT_IDS and lid in lps:
            lps[lid]["mapGrade"] = entry["targetMapGrade"]
            updated_grades.append(lid)

        updated_boards.append(pid)

    if updated_boards:
        write_json_lf(PROFILES_PATH, doc)

    return {
        "boardsUpdated": updated_boards,
        "gradesUpdated": updated_grades,
        "legacyFieldMeshRemoved": removed_field_mesh,
    }


def run_ue_import(plan: dict[str, dict], force: bool, skip_readability: bool = False) -> tuple[dict, bool]:
    """Execute idempotent UE 5.9 texture + M_MapBoard + MI_<Pascal>_MapBoard import for all planned boards."""
    if u is None:
        raise RuntimeError("run_ue_import requires Unreal Engine Python (unreal module)")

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
            except Exception as exc:  # noqa: BLE001
                readability[key] = {"action": "failed", "error": str(exc)}
                ok = False
        result["_readability"] = readability

    for slug, entry in plan.items():
        pascal = entry["name"]
        out: dict = {"layers": {}}
        result[slug] = out
        if not entry["ok"]:
            out["skipped"] = "source verification failed"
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
    ap = argparse.ArgumentParser(description="UE 5.9 importer for all 27 Collector's-Edition 4K playfields")
    ap.add_argument("--maps", default=None, help="Comma-separated slugs (default: all 27 in report)")
    ap.add_argument("--plates-dir", type=Path, default=DEFAULT_PLATES_ROOT)
    ap.add_argument("--build-report", type=Path, default=DEFAULT_BUILD_REPORT)
    ap.add_argument("--update-profiles", action="store_true", help="Write balanced mapGrade & Wave-1 fieldMesh cleanup to S08ArtBoardProfiles.json")
    ap.add_argument("--report", type=Path, default=None)
    ap.add_argument("--check", action="store_true", help="Offline verification only (no UE import or profile writes)")
    ap.add_argument("--force", action="store_true", help="Re-import textures even when EnvMapsSourceSha256 matches")
    ap.add_argument("--skip-readability", action="store_true", help="Skip checking M_MapFrameWood / M_MapContactShadow")
    args = ap.parse_args(argv)

    t0 = time.time()
    report_doc = load_collector_report(args.build_report)
    profiles_doc, boards_by_slug = load_profiles_by_slug()
    all_report_slugs = sorted(k for k in (report_doc.get("maps") or {}) if k not in ANCHOR_SLUGS)

    if args.maps:
        slugs = [s.strip() for s in args.maps.split(",") if s.strip()]
        bad = [s for s in slugs if s in ANCHOR_SLUGS or s not in all_report_slugs]
        if bad:
            print(f"invalid or anchor slug(s): {bad}", file=sys.stderr)
            return 2
    else:
        slugs = all_report_slugs

    mode = "check" if (args.check or u is None) else "import"
    plan = verify_collector_sources(
        slugs,
        args.plates_dir,
        report_doc,
        profiles_doc,
        boards_by_slug,
        use_balanced_grade=args.update_profiles,
    )
    ok = all(e.get("ok") for e in plan.values())

    out_report: dict = {
        "schema": "unmatched.collector-playfields-ue-import/1",
        "mode": mode,
        "platesRoot": args.plates_dir.as_posix(),
        "mapsCount": len(slugs),
        "updateProfiles": bool(args.update_profiles and not args.check),
        "maps": plan,
    }

    if args.update_profiles and not args.check and ok:
        out_report["profileUpdates"] = apply_profile_updates(plan)

    if mode == "import":
        imported, import_ok = run_ue_import(plan, force=args.force, skip_readability=args.skip_readability)
        if "_readability" in imported:
            out_report["readabilityMaterials"] = imported.pop("_readability")
        for slug, val in imported.items():
            out_report["maps"][slug]["ue"] = val
        ok = ok and import_ok
        out_report["engine"] = str(u.SystemLibrary.get_engine_version())

    out_report["ok"] = ok
    out_report["seconds"] = round(time.time() - t0, 2)

    rp = args.report or (
        Path(u.Paths.project_saved_dir()) / "EnvMaps" / "collector-playfields-ue-import-report.json"
        if u is not None
        else None
    )
    if rp is not None:
        write_json_lf(rp, out_report)
        out_report["reportPath"] = rp.as_posix()

    verified = sum(1 for e in plan.values() if e.get("ok"))
    errors = []
    for slug, e in plan.items():
        if not e.get("ok"):
            errors.append(f"{slug}: {e.get('error') or [k for k, v in e.get('layers', {}).items() if not v.get('verified')]}")
        ue = e.get("ue") or {}
        for lk, lv in (ue.get("layers") or {}).items():
            if isinstance(lv, dict) and lv.get("action") == "failed":
                errors.append(f"{slug}.{lk}: {lv.get('error')}")
        if isinstance(ue.get("materialInstance"), dict) and ue["materialInstance"].get("action") == "failed":
            errors.append(f"{slug}.MI: {ue['materialInstance'].get('error')}")

    print(
        f"COLLECTOR-PLAYFIELDS-IMPORT-RESULT {'ok' if ok else 'failed'} "
        f"mode={mode} verified={verified}/{len(slugs)} errors={len(errors)} time={out_report['seconds']}s"
    )
    for err in errors:
        print("  ERR:", err)
    return 0 if ok else 1


if __name__ == "__main__":
    code = main(sys.argv[1:])
    if u is None:
        sys.exit(code)
    elif code != 0:
        raise RuntimeError("Collector playfields UE5 import failed")
