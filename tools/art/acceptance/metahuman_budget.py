"""Budget the visible MetaHuman outfit. Count Board assets when they are the active game meshes."""

import argparse
import hashlib
import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
POLICY = REPO / "docs/art-pipeline/metahuman-poly-budget.json"
REGISTRY = REPO / "unreal/Unmatched/Config/Heroes/S08HeroesV2.json"


def _read(path):
    return json.loads(path.read_bytes())


def _outfits(skins):
    if isinstance(skins, dict):
        for key, skin in skins.items():
            if not isinstance(skin, dict) or skin.get("id", key) != key:
                raise ValueError(f"Conflicting skin id: {key}")
            yield key, skin
    elif isinstance(skins, list):
        for skin in skins:
            if not isinstance(skin, dict):
                raise ValueError("Expected a skin object")
            yield skin.get("id"), skin
    else:
        raise ValueError("Expected a list of skins or a mapping by id")


def evaluate(spec, meshes):
    limits = _read(POLICY)
    if spec["anatomy"]["provider"] != "metahuman_ue5":
        raise ValueError("Only MetaHuman modular exports may use this profile")
    parts = {}
    for part in spec["modules"]:
        name = part["id"]
        # Blender can key by mesh or part id. The UE readback keys by part id.
        record = meshes.get(part["mesh"], meshes.get(name, {}))
        if not isinstance(record, dict):
            raise ValueError(f"Missing mesh data for {name}")
        count = record.get("triangles", record.get("tris"))
        if (
            not name
            or name in parts
            or type(count) is not int
            or count <= 0
            or ("tris" in record and record["tris"] != count)
        ):
            raise ValueError(f"Invalid module {name} with {count} triangles")
        parts[name] = count
    if not {"Body", "Pedestal"} <= parts.keys():
        raise ValueError("Missing body or pedestal")
    base = parts.pop("Pedestal")
    if base > limits["base_tris_max"]:
        raise ValueError(f"Pedestal exceeds {limits['base_tris_max']} triangles: {base}")
    totals = {}
    for name, skin in _outfits(spec.get("skins")):
        ids = skin.get("hiddenParts")
        props = skin.get("hiddenProps", [])
        if (
            not isinstance(ids, list)
            or not isinstance(props, list)
            or not all(isinstance(v, str) for v in ids + props)
        ):
            raise ValueError(f"Malformed hidden modules for {name}")
        hidden = set(ids) | set(props)
        if (
            not isinstance(name, str)
            or not name
            or name in totals
            or not hidden <= parts.keys()
            or "Body" in hidden
        ):
            raise ValueError(f"Invalid outfit {name}")
        totals[name] = sum(n for k, n in parts.items() if k not in hidden)
    if not totals:
        raise ValueError("No visible outfits")
    maximum = max(totals.values())
    if maximum > limits["figure_tris_max"]:
        raise ValueError(f"Outfit exceeds {limits['figure_tris_max']} triangles: {totals}")
    return dict(**limits, triangles_by_skin=totals, peak=maximum, base=base)


def _game_result(folder, spec, registered):
    # A dormant, cheaper board export must never certify a different active roster.
    manifest = _read(folder / "contract/board_manifest.json")
    report = _read(folder / "work/board_unreal.json")
    runtime = registered.get("modular", {})
    if (
        not runtime.get("enabled")
        or report.get("status") != "PASS"
        or not manifest.get("board_sha256")
        or manifest["board_sha256"] != report.get("board_sha256")
    ):
        raise ValueError("Inactive or unverified board build")
    packed = json.dumps(runtime, sort_keys=True, separators=(",", ":"), allow_nan=False)
    if hashlib.sha256(packed.encode("utf-8")).hexdigest() != report.get("runtime_sha256"):
        raise ValueError("Registry differs from the tested UE outfit")
    paths = {"Body": runtime["bodyMeshPath"], "Pedestal": runtime["pedestalMeshPath"]}
    for part in runtime["parts"] + runtime["props"]:
        if part["id"] in paths:
            raise ValueError("Duplicate runtime module")
        paths[part["id"]] = part["meshPath"]
    if (
        paths != manifest["meshes"]
        or set(paths) != set(report["meshes"])
        or set(paths) != {p["id"] for p in spec["modules"]}
    ):
        raise ValueError("Active game meshes do not match the board audit")
    result = evaluate({**spec, "skins": runtime["skins"]}, report["meshes"])
    actual = result["triangles_by_skin"]
    if set(actual) != set(report["skins"]):
        raise ValueError("Missing UE outfit totals")
    for key, total in actual.items():
        saved = report["skins"][key]
        if (
            saved["figure"] != total
            or saved["base"] != result["base"]
            or saved["visible_triangles"] != total + result["base"]
        ):
            raise ValueError(f"Stored UE triangle count disagrees with {key}")
    return result


def measure(folder):
    spec = _read(folder / "contract/character_breakdown.json")
    manifest = folder / "contract/board_manifest.json"
    report = folder / "work/board_unreal.json"
    key = spec.get("hero_key")
    rows = [r for r in _read(REGISTRY)["fighters"] if r["key"] == key] if key and REGISTRY.is_file() else []
    if (
        manifest.exists()
        or report.exists()
        or any("/Board/" in r.get("modular", {}).get("bodyMeshPath", "") for r in rows)
    ):
        if not manifest.is_file() or not report.is_file() or len(rows) != 1:
            raise ValueError("Incomplete board audit or missing game registration")
        return _game_result(folder, spec, rows[0])
    audit = _read(folder / "work/blend_qa_audit.json")
    result = evaluate(spec, audit["meshes"])
    if audit.get("triangles_by_skin", result["triangles_by_skin"]) != result["triangles_by_skin"]:
        raise ValueError("Stored totals disagree with the active meshes")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="art/experiments/<hero>-modular")
    folder = parser.parse_args().folder
    try:
        result = measure(folder)
    except (ValueError, KeyError, TypeError, OSError) as exc:
        parser.error(f"Invalid budget data for {folder}: {exc}")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
