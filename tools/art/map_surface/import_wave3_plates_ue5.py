#!/usr/bin/env python3
"""Idempotent UE 5.9 importer for Wave-3A and Wave-3B original 4K game surface plates.

Supports `--batch wave3a | wave3b | all` over the 100% ENV-U3 clean 4096x4096 plates staged
under `art/mapkit-library/wave3-plates/<slug>/`, importing them into the exact Unreal Engine 5.9
`/Game/EnvMaps/` contract used by Wave 1 and Wave 2:

  /Game/EnvMaps/M_MapBoard                                 lit surface master material (graph v2)
  /Game/EnvMaps/<Pascal>/T_<Pascal>_Map_BC_4K              TC_DEFAULT, sRGB, mips
  /Game/EnvMaps/<Pascal>/T_<Pascal>_Map_GameMask_4K        TC_GRAYSCALE, linear, mips
  /Game/EnvMaps/Data/<Pascal>/T_<Pascal>_Map_GameSDF_4K    TC_HDR (RGBA16F), linear, mips (Data/)
  /Game/EnvMaps/Data/<Pascal>/T_<Pascal>_Map_SpaceID_4K    TC_HALF_FLOAT (R16F), linear, nearest, no mips (Data/)
  /Game/EnvMaps/<Pascal>/MI_<Pascal>_MapBoard              child of M_MapBoard with BaseColor, GameMask & mapGrade

Modes:
  Plain Python pre-flight check (no UE required):
    python -B tools/art/map_surface/import_wave3_plates_ue5.py --batch wave3a --check

  Plain Python UE launcher (checks no blocking Unreal/UBT process, runs UnrealEditor-Cmd.exe):
    python -B tools/art/map_surface/import_wave3_plates_ue5.py --batch wave3a --run-ue

  Merge draft profiles cleanly into S08ArtBoardProfiles.json (idempotent, LF):
    python -B tools/art/map_surface/import_wave3_plates_ue5.py --batch wave3a --merge-profiles

  Direct inside UnrealEditor-Cmd.exe:
    UnrealEditor-Cmd.exe <repo>/unreal/Unmatched/Unmatched.uproject -run=pythonscript
        -script="<repo>/tools/art/map_surface/import_wave3_plates_ue5.py --batch wave3a"
        -unattended -nosplash -AllowCommandletRendering -nosound -nop4
"""
from __future__ import annotations

import argparse
import json
import os
import struct
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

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

try:  # inside UnrealEditor(-Cmd) only
    import unreal as u  # type: ignore
except ImportError:  # pragma: no cover - plain Python
    u = None
if u is not None and not hasattr(u, "EditorAssetLibrary"):
    u = None

MAIN_CHECKOUT = main_checkout_root(Path(__file__))
UPROJECT = REPO / "unreal/Unmatched/Unmatched.uproject"
CONTENT_ENVMAPS = REPO / "unreal/Unmatched/Content/EnvMaps"
PROFILES_PATH = REPO / "unreal/Unmatched/Config/ArtBoards/S08ArtBoardProfiles.json"

DEFAULT_UE_CANDIDATES = (
    Path(r"C:\Program Files\Epic Games\UE_5.9\Engine\Binaries\Win64\UnrealEditor-Cmd.exe"),
    Path(r"D:\Program Files\Epic Games\UE_5.9\Engine\Binaries\Win64\UnrealEditor-Cmd.exe"),
)

BATCH_CONFIG: dict[str, dict[str, Path | str]] = {
    "wave3a": {
        "buildReport": REPO / "docs/art-pipeline/map-kits/wave3a-build-report.json",
        "profilesDraft": REPO / "docs/art-pipeline/map-kits/wave3a-profiles-draft.json",
        "defaultOutReport": REPO / "docs/art-pipeline/map-kits/wave3a-ue5-import-report.json",
        "expectedReportSchema": "unmatched.map-kit.wave3a-build-report/1",
        "logName": "Wave3aPlatesImport.log",
    },
    "wave3b": {
        "buildReport": REPO / "docs/art-pipeline/map-kits/wave3b-build-report.json",
        "profilesDraft": REPO / "docs/art-pipeline/map-kits/wave3b-profiles-draft.json",
        "defaultOutReport": REPO / "docs/art-pipeline/map-kits/wave3b-ue5-import-report.json",
        "expectedReportSchema": "unmatched.map-kit.wave3b-build-report/1",
        "logName": "Wave3bPlatesImport.log",
    },
}

EXPECTED_PNG_IHDR: dict[str, tuple[int, int, int, int]] = {
    "bc": (4096, 4096, 8, 2),
    "mask": (4096, 4096, 8, 0),
    "sdf": (4096, 4096, 16, 6),
    "id": (4096, 4096, 16, 0),
}

LAYER_SUFFIX: dict[str, str] = base_imp.LAYERS


def plates_root(arg: str | None) -> Path:
    for cand in (arg, os.environ.get("UM_WAVE3_PLATES_DIR")):
        if cand:
            return Path(cand)
    local = REPO / "art/mapkit-library/wave3-plates"
    return local if local.is_dir() else MAIN_CHECKOUT / "art/mapkit-library/wave3-plates"


def inspect_png_ihdr(path: Path) -> tuple[int, int, int, int]:
    with path.open("rb") as fh:
        header = fh.read(26)
    if len(header) != 26 or header[:16] != b"\x89PNG\r\n\x1a\n\x00\x00\x00\x0dIHDR":
        raise ValueError("invalid PNG IHDR header")
    return struct.unpack(">IIBB", header[16:26])


def profile_grade_to_mi_grade(map_grade: dict[str, Any]) -> dict[str, Any]:
    return {
        "ev": float(map_grade.get("nightEV", base_imp.DEFAULT_GRADE["ev"])),
        "saturation": float(map_grade.get("nightSaturation", base_imp.DEFAULT_GRADE["saturation"])),
        "lift": float(map_grade.get("lift", base_imp.DEFAULT_GRADE["lift"])),
        "tint_lin_luma_normalised": [
            float(v)
            for v in (map_grade.get("nightTintLinear") or base_imp.DEFAULT_GRADE["tint_lin_luma_normalised"])[:3]
        ],
        "mask_saturation": float(map_grade.get("maskSaturation", 1.0)),
        "lift_saturation": float(map_grade.get("liftSaturation", 1.0)),
        "mask_inverse_tint_lin": [
            float(v) for v in (map_grade.get("maskInverseTintLinear") or [1.0, 1.0, 1.0])[:3]
        ],
    }


def _batch_names(batch_arg: str) -> list[str]:
    if batch_arg == "all":
        return ["wave3a", "wave3b"]
    if batch_arg not in BATCH_CONFIG:
        raise ValueError(f"Unknown --batch {batch_arg!r}; expected wave3a, wave3b, or all")
    return [batch_arg]


def load_batch_metadata(batch_name: str) -> tuple[dict[str, Any], dict[str, Any], dict[str, dict[str, Any]], dict[str, str]]:
    cfg = BATCH_CONFIG[batch_name]
    report_path = Path(cfg["buildReport"])
    draft_path = Path(cfg["profilesDraft"])
    if not report_path.is_file():
        raise RuntimeError(f"{batch_name}: build report missing: {report_path}")
    if not draft_path.is_file():
        raise RuntimeError(f"{batch_name}: draft profiles missing: {draft_path}")

    report_doc = json.loads(report_path.read_text(encoding="utf-8"))
    if report_doc.get("schema") != cfg["expectedReportSchema"]:
        raise RuntimeError(f"{report_path}: unexpected schema {report_doc.get('schema')!r}")

    draft_doc = json.loads(draft_path.read_text(encoding="utf-8"))
    if draft_doc.get("schema") != "unmatched.s08-art-board-profiles-draft/1":
        raise RuntimeError(f"{draft_path}: unexpected schema {draft_doc.get('schema')!r}")

    lights_by_id = draft_doc.get("lightProfiles") or {}
    boards_by_pascal: dict[str, dict[str, Any]] = {}
    for board in draft_doc.get("boards") or []:
        map_img = board.get("mapImage") or {}
        if map_img.get("name"):
            boards_by_pascal[str(map_img["name"])] = board

    slug_to_pascal: dict[str, str] = {}
    for slug, meta in (report_doc.get("maps") or {}).items():
        pascal = meta.get("pascalName")
        if not pascal:
            # Fallback: match by boardId in draft
            bid = meta.get("boardId")
            for p_name, bd in boards_by_pascal.items():
                if bid and bid in (bd.get("match") or {}).get("boardIds", []):
                    pascal = p_name
                    break
        if not pascal:
            raise RuntimeError(f"{batch_name}/{slug}: could not resolve pascalName")
        slug_to_pascal[slug] = str(pascal)

    return report_doc, lights_by_id, boards_by_pascal, slug_to_pascal


def verify_batch_sources(
    batches: list[str],
    slug_filter: set[str] | None,
    root: Path,
) -> dict[str, dict[str, Any]]:
    plan: dict[str, dict[str, Any]] = {}
    for batch_name in batches:
        report_doc, lights_by_id, boards_by_pascal, slug_to_pascal = load_batch_metadata(batch_name)
        maps_meta = report_doc.get("maps") or {}
        for slug, pascal in slug_to_pascal.items():
            if slug_filter is not None and slug not in slug_filter:
                continue
            meta = maps_meta.get(slug)
            board_draft = boards_by_pascal.get(pascal)
            entry: dict[str, Any] = {
                "batch": batch_name,
                "slug": slug,
                "name": pascal,
                "layers": {},
                "ok": True,
            }
            if not meta:
                entry.update(ok=False, error=f"{slug}: missing in {batch_name} build report")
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
                entry.update(ok=False, error=f"{slug}: lightProfile {light_id!r} missing mapGrade")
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
            entry["srcSize"] = draft_map_img.get("srcSize")
            entry["grade"] = grade
            entry["miParams"] = base_imp.mi_params(grade)

            plates_meta = meta.get("plates") or {}
            for layer in LAYER_SUFFIX:
                pmeta = plates_meta.get(layer) or {}
                fname = pmeta.get("filename") or f"{base_imp.asset_name(pascal, layer)}.png"
                src = root / slug / fname
                expected_asset = f"{base_imp.asset_folder(pascal, layer)}/{base_imp.asset_name(pascal, layer)}"
                item: dict[str, Any] = {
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
                    item["error"] = "missing sha256 in build report"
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
                                item["error"] = "sha256 differs from build report"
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


def run_wave3_import(plan: dict[str, dict[str, Any]], force: bool, skip_readability: bool = False) -> tuple[dict[str, Any], bool]:
    if u is None:
        raise RuntimeError("run_wave3_import requires Unreal Engine Python (unreal module)")

    result: dict[str, Any] = {}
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
        out: dict[str, Any] = {"layers": {}}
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

        # Verify all 5 expected .uasset files exist on disk
        expected_disk = [
            CONTENT_ENVMAPS / pascal / f"T_{pascal}_Map_BC_4K.uasset",
            CONTENT_ENVMAPS / pascal / f"T_{pascal}_Map_GameMask_4K.uasset",
            CONTENT_ENVMAPS / pascal / f"MI_{pascal}_MapBoard.uasset",
            CONTENT_ENVMAPS / "Data" / pascal / f"T_{pascal}_Map_GameSDF_4K.uasset",
            CONTENT_ENVMAPS / "Data" / pascal / f"T_{pascal}_Map_SpaceID_4K.uasset",
        ]
        missing_disk = [str(p.relative_to(REPO).as_posix()) for p in expected_disk if not p.is_file()]
        out["uassetsOnDisk"] = len(expected_disk) - len(missing_disk)
        out["uassetsExpected"] = len(expected_disk)
        if missing_disk:
            out["missingUassets"] = missing_disk
            ok = False

    return result, ok


def merge_profiles_batches(batches: list[str]) -> dict[str, Any]:
    prof = json.loads(PROFILES_PATH.read_text(encoding="utf-8"))
    existing_idx = {b["id"]: i for i, b in enumerate(prof["boards"])}
    added_lights: list[str] = []
    added_boards: list[str] = []
    updated_boards: list[str] = []

    for batch_name in batches:
        draft_path = Path(BATCH_CONFIG[batch_name]["profilesDraft"])
        draft = json.loads(draft_path.read_text(encoding="utf-8"))
        for lid, lp in (draft.get("lightProfiles") or {}).items():
            if lid not in prof["lightProfiles"]:
                added_lights.append(lid)
            prof["lightProfiles"][lid] = lp
        for b in draft.get("boards") or []:
            bid = b["id"]
            if bid in existing_idx:
                prof["boards"][existing_idx[bid]] = b
                updated_boards.append(bid)
            else:
                existing_idx[bid] = len(prof["boards"])
                prof["boards"].append(b)
                added_boards.append(bid)

        note_key = f"{batch_name}Note"
        prof[note_key] = (
            f"{batch_name.upper()} ({len(draft.get('boards') or [])} original 4K PBR plates + Starter-CC0 EnvLayouts): "
            + ", ".join(b["id"] for b in (draft.get("boards") or []))
            + f" ({len(prof['boards'])} total map-image boards, {len(prof['lightProfiles'])} lightProfiles)."
        )

    PROFILES_PATH.write_text(json.dumps(prof, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return {
        "batches": batches,
        "addedLights": added_lights,
        "addedBoards": added_boards,
        "updatedBoards": updated_boards,
        "totalBoards": len(prof["boards"]),
        "totalLights": len(prof["lightProfiles"]),
    }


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
        return [ln.strip() for ln in (r.stdout or "").splitlines() if ln.strip()]
    except Exception:
        return []


def launch_ue(args: argparse.Namespace, report_path: Path) -> int:
    blocking = check_blocking_unreal()
    if blocking:
        print("ERROR: Blocking Unreal/UBT process is running; refusing to launch UnrealEditor-Cmd:")
        for line in blocking:
            print("  " + line)
        return 2

    ue_cmd = find_ue_cmd(args.ue_cmd)
    script_parts = [Path(__file__).resolve().as_posix(), "--batch", args.batch, "--report", report_path.resolve().as_posix()]
    if args.maps:
        script_parts.extend(["--maps", args.maps])
    if args.plates_dir:
        script_parts.extend(["--plates-dir", Path(args.plates_dir).resolve().as_posix()])
    if args.force:
        script_parts.append("--force")
    if args.skip_readability:
        script_parts.append("--skip-readability")
    script_arg = " ".join(script_parts)

    log_dir = REPO / "unreal/Unmatched/Saved/Logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_name = BATCH_CONFIG[args.batch]["logName"] if args.batch in BATCH_CONFIG else "Wave3AllPlatesImport.log"
    abs_log = log_dir / str(log_name)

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
    print("Launching UE 5.9 headless Wave-3 import:")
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
    elapsed = round(time.time() - t0, 2)
    print(f"UE exited with code {proc.returncode} in {elapsed}s (log: {abs_log})")
    if abs_log.is_file():
        for line in abs_log.read_text(encoding="utf-8", errors="replace").splitlines():
            if "WAVE3-ENVMAPS-IMPORT-RESULT" in line or "Traceback" in line or "LogPython: Error:" in line:
                print("  " + line)
    return proc.returncode


def default_report_path(batch_arg: str) -> Path:
    if batch_arg in BATCH_CONFIG:
        return Path(BATCH_CONFIG[batch_arg]["defaultOutReport"])
    return REPO / "docs/art-pipeline/map-kits/wave3-ue5-import-report.json"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("--batch", default="wave3a", choices=("wave3a", "wave3b", "all"), help="Wave-3 batch to process")
    parser.add_argument("--maps", default=None, help="optional comma-separated map slug subset")
    parser.add_argument("--plates-dir", default=None, help="directory containing <slug>/T_<Pascal>_Map_*_4K.png")
    parser.add_argument("--report", default=None, help="output import report JSON path")
    parser.add_argument("--check", action="store_true", help="plain Python pre-flight check only (no UE import)")
    parser.add_argument("--run-ue", action="store_true", help="launch UnrealEditor-Cmd.exe to import the batch")
    parser.add_argument("--merge-profiles", action="store_true", help="merge draft profiles into S08ArtBoardProfiles.json")
    parser.add_argument("--ue-cmd", default=None, help="explicit path to UE 5.9 UnrealEditor-Cmd.exe")
    parser.add_argument("--force", action="store_true", help="re-import textures even if SHA-256 tags match")
    parser.add_argument("--skip-readability", action="store_true", help="skip checking M_MapFrameWood / M_MapContactShadow")
    args = parser.parse_args(argv)

    batches = _batch_names(args.batch)
    out_report_path = Path(args.report) if args.report else default_report_path(args.batch)

    if args.merge_profiles and u is None:
        merged = merge_profiles_batches(batches)
        print("WAVE3-PROFILES-MERGED " + json.dumps(merged, ensure_ascii=False))
        if not args.check and not args.run_ue:
            return 0

    if args.run_ue and u is None:
        return launch_ue(args, out_report_path)

    slug_filter = {k.strip() for k in args.maps.split(",") if k.strip()} if args.maps else None
    started = time.time()
    root = plates_root(args.plates_dir)
    mode = "check" if (args.check or u is None) else "import"

    plan = verify_batch_sources(batches, slug_filter, root)
    if slug_filter is not None:
        missing = sorted(slug_filter - set(plan))
        if missing:
            print(f"unknown map slug(s) for batch {args.batch}: {missing}")
            return 2

    ok = bool(plan) and all(entry["ok"] for entry in plan.values())
    out_report: dict[str, Any] = {
        "schema": "unmatched.wave3-env-maps-ue-import/1",
        "tool": "tools/art/map_surface/import_wave3_plates_ue5.py",
        "batch": args.batch,
        "batches": batches,
        "mode": mode,
        "platesRoot": str(root),
        "contentRoot": base_imp.ROOT,
        "dataRoot": base_imp.DATA_ROOT,
        "material": base_imp.MATERIAL_PATH,
        "graphVersion": base_imp.GRAPH_VERSION,
        "mapsCount": len(plan),
        "maps": plan,
    }

    if mode == "import":
        imported, import_ok = run_wave3_import(plan, args.force, skip_readability=args.skip_readability)
        if "_readability" in imported:
            out_report["readabilityMaterials"] = imported.pop("_readability")
        total_uassets = 0
        for slug, value in imported.items():
            out_report["maps"][slug]["ue"] = value
            total_uassets += int(value.get("uassetsOnDisk", 0))
        out_report["uassetsVerifiedOnDisk"] = total_uassets
        out_report["uassetsExpected"] = len(plan) * 5
        ok = ok and import_ok
        out_report["engine"] = str(u.SystemLibrary.get_engine_version())

    out_report["ok"] = ok
    out_report["seconds"] = round(time.time() - started, 2)

    if args.report or mode == "import":
        out_report_path.parent.mkdir(parents=True, exist_ok=True)
        out_report_path.write_text(json.dumps(out_report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
        out_report["reportPath"] = str(out_report_path)

    verified_count = sum(1 for entry in plan.values() if entry["ok"])
    print(
        f"WAVE3-ENVMAPS-IMPORT-RESULT {'ok' if ok else 'failed'} "
        f"batch={args.batch} mode={mode} verified={verified_count}/{len(plan)} "
        f"maps={','.join(plan.keys())}"
    )
    return 0 if ok else 1


if __name__ == "__main__":
    code = main(sys.argv[1:])
    if u is None:
        sys.exit(code)
    elif code != 0:
        raise RuntimeError("Wave-3 ENVMAPS import failed - see WAVE3-ENVMAPS-IMPORT-RESULT")
