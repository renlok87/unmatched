"""Read back the imported board materials in the live UE 5.9 editor and save PNG evidence."""

import argparse
import json
import math
import sys
from pathlib import Path

from ue_import_map_surface import MAPS, MATERIAL_PATH, PARAM_BC, PARAM_MASK, REPO, load_manifest, mi_params

sys.path.insert(0, str(REPO / "tools/tripo-pipeline/review"))
sys.path.insert(0, str(REPO / "tools/art/material_library"))
from ue_asset_evidence import capture_asset_preview, validate_assets
from ue_live import Ue, UeError
from ue_lock import capture_gpu_token, ue_lock

PROJECT = REPO / "unreal/Unmatched/Unmatched.uproject"
PROFILES = PROJECT.parent / "Config/ArtBoards/S08ArtBoardProfiles.json"
PREVIEW_FIELDS = {"material": "materialInstance", "basecolor": "bc", "gamemask": "mask"}


def object_path(package):
    return f"{package}.{package.rsplit('/', 1)[-1]}"


def close_number(got, want):
    return isinstance(got, (int, float)) and math.isclose(got, want, abs_tol=1e-4)


def diagnose_board(ue, key, surface, out):
    material = surface["materialInstance"]
    textures = {PARAM_BC: surface["bc"], PARAM_MASK: surface["mask"]}
    package_paths = [MATERIAL_PATH, material, *textures.values(), surface["sdf"], surface["id"]]
    instance = {"refPath": object_path(material)}
    grade = mi_params((load_manifest(key).get("k1") or {}).get("grade_b_c") or {})
    checks, previews = {}, {}
    report = {"material": material, "checks": checks, "previews": previews}

    def check(name, got, want, passed=None):
        checks[name] = {"passed": got == want if passed is None else passed, "expected": want, "actual": got}

    try:
        validation = validate_assets(ue, package_paths)
        report["validation"] = validation
        if material in validation["missing"]:
            report["error"] = f"{material}: material instance is missing"
            return report

        cls = ue.call("asset", "GetAssetClass", {"assetPath": material})
        check("class", cls, "MaterialInstanceConstant")
        props = ue.call("object", "GetProperties", {"instance": instance, "properties": ["Parent"]})
        check("parent", props.get("Parent"), {"refPath": object_path(MATERIAL_PATH)})
        deps = ue.call("asset", "GetDependencies", {"assetPath": material})
        expected_deps = [object_path(path) for path in (MATERIAL_PATH, *textures.values())]
        check("dependencies", deps, expected_deps, all(path in deps for path in expected_deps))

        for name, path in textures.items():
            got = ue.call("instance", "GetTextureParameter", {"instance": instance, "name": name})
            check(name, got, {"refPath": object_path(path)})
        for name, want in grade["scalar"].items():
            got = ue.call("instance", "GetScalarParameter", {"instance": instance, "name": name})
            check(name, got, want, close_number(got, want))
        for name, rgb in grade["vector"].items():
            want = dict(zip("rgba", [*rgb, 1.0]))
            got = ue.call("instance", "GetVectorParameter", {"instance": instance, "name": name})
            check(name, got, want, isinstance(got, dict) and all(close_number(got.get(c), v) for c, v in want.items()))
    except UeError as exc:
        report["error"] = str(exc)

    with capture_gpu_token(f"ENV-MAPS material previews {key}"):
        for view, field in PREVIEW_FIELDS.items():
            package = surface[field]
            try:
                previews[view] = capture_asset_preview(ue, package, out / f"{key}-{view}.png")
            except UeError as exc:
                previews[view] = {"asset": package, "error": str(exc)}
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path, help="directory for diagnostics JSON and PNGs")
    parser.add_argument("--maps", nargs="+", choices=MAPS, default=list(MAPS), help="maps to check (default: both)")
    args = parser.parse_args(argv)
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    keys = list(dict.fromkeys(args.maps))
    for key in keys:
        for view in PREVIEW_FIELDS:
            (out / f"{key}-{view}.png").unlink(missing_ok=True)
    surfaces = {b["id"]: b["mapImage"] for b in json.loads(PROFILES.read_text(encoding="utf-8"))["boards"]
                if "mapImage" in b}
    report = {"schema": "unmatched.env-maps-mcp-materials/1", "project": PROJECT.as_posix(), "maps": {}}
    try:
        with ue_lock("ENV-MAPS MCP material diagnostics"):
            ue = Ue(expected_project=PROJECT)
            if not ue.native_toolsets:
                raise UeError("ENV-MAPS material diagnostics require UE 5.9 Unreal MCP")
            report["engine"] = ue.engine_version
            for key in keys:
                surface = surfaces.get(f"{key}-original") or {}
                missing = sorted({*PREVIEW_FIELDS.values(), "sdf", "id"} - surface.keys())
                if missing:
                    report["maps"][key] = {"passed": False, "error": f"Missing mapImage fields: {', '.join(missing)}"}
                    print(f"{MAPS[key]} FAIL")
                    continue
                row = diagnose_board(ue, key, surface, out)
                row["passed"] = (
                    not row.get("error") and row.get("validation", {}).get("passed", False)
                    and all(check["passed"] for check in row["checks"].values())
                    and all("file" in preview for preview in row["previews"].values())
                )
                report["maps"][key] = row
                print(f"{MAPS[key]} {'PASS' if row['passed'] else 'FAIL'}")
            report["calls"] = ue.calls
    except UeError as exc:
        report["error"] = str(exc)
    report["passed"] = not report.get("error") and all(row["passed"] for row in report["maps"].values())
    path = out / "mcp-material-diagnostics.json"
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(path)
    if report.get("error"):
        print(report["error"], file=sys.stderr)
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
