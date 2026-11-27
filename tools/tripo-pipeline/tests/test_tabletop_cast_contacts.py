"""Test tabletop source-cast report validation without starting Unreal."""

import hashlib
import json
from pathlib import Path
import runpy
import sys
from types import ModuleType, SimpleNamespace

import pytest


ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "tools/art/tabletop_metal/import_source_cast_batch_ue.py"
EVIDENCE = ROOT / "docs/art-pipeline/evidence/tabletop-metal-miniatures-2026-11-27"
BASE = {"diameter_uu": 32.448, "bottom_uu": 0, "top_uu": 5}
PAWS = {
    "fore.L": [6.0, -3.5, 5],
    "fore.R": [5.5, 3.5, 5],
    "hind.L": [-6.5, -4, 5],
    "hind.R": [-5.5, 4, 5],
}


@pytest.fixture
def recipe(monkeypatch):
    monkeypatch.setitem(sys.modules, "unreal", ModuleType("unreal"))
    return runpy.run_path(str(SCRIPT))


@pytest.mark.parametrize(("figure", "asset"), (
    ("Wolf", "ASSET-WOLF-001"),
    ("TheJackalope", "ASSET-THE-JACKALOPE-001"),
))
def test_rigid_quadruped_report_keeps_four_paw_anchors(recipe, tmp_path, figure, asset):
    folder = tmp_path / figure
    folder.mkdir()
    parts = {}
    for role in ("body", "base", "idle"):
        source = folder / f"{role}.fbx"
        data = f"source hash test for {role}".encode()
        source.write_bytes(data)
        parts[role] = {"file": source.name, "sha256": hashlib.sha256(data).hexdigest()}
    contract = {
        **parts, "root_bone": "root", "figure_top_uu": 38,
        "anchors_uu": PAWS,
    }
    contract["base"].update(BASE)
    contract["idle"]["duration_s"] = 1
    report = {
        "schema": "unmatched.tabletop-metal-source-cast/1", "asset_id": asset,
        "readback": {
            "rig": {"bones": ["root"], "all_vertices_weighted_to": "root", "max_bone_rest_drift_m": 0},
            "idle_frames": [1, 25],
        },
        "sources": {},
        "ue_import_contract": contract,
    }
    receipt = folder / "build-report.json"
    receipt.write_text(json.dumps(report), encoding="utf-8")
    parsed = recipe["read_contract"](tmp_path, figure, asset, 32.448)
    assert parsed["anchors_uu"] == PAWS
    assert parsed["root_bone"] == "root"
    contract["base"]["top_uu"] = 6
    contract["anchors_uu"] = {name: [x, y, 6] for name, (x, y, _) in PAWS.items()}
    receipt.write_text(json.dumps(report), encoding="utf-8")
    with pytest.raises(RuntimeError, match="pedestal must extend from Z=0 to Z=5 UU"):
        recipe["read_contract"](tmp_path, figure, asset, 32.448)


@pytest.mark.parametrize(("updates", "error"), (
    ({"hind.R": None}, "needs XYZ contacts"),
    ({"staff": [9, 0, 5]}, "needs XYZ contacts"),
    ({"fore.R": [6.0, -3.5, 5]}, "contacts coincide"),
    ({"fore.L": [6.0, -3.5, 4.6]}, "do not meet the pedestal top"),
    ({"fore.L": [15.5, -3.5, 5]}, "outside the flat pedestal top"),
    ({"fore.L": [float("nan"), -3.5, 5]}, "finite XYZ"),
    ({"fore.L": [6.0, -3.5, True]}, "finite XYZ"),
    ({"fore.L": [6.0, 5.0, 5]}, "fore/hind and left/right labels"),
    ({"fore.L": [-9.0, -3.5, 5]}, "fore/hind and left/right labels"),
    ({"fore.L": [2, 2, 5], "fore.R": [4, 4, 5], "hind.L": [-4, -4, 5], "hind.R": [-2, -2, 5]},
     "do not span its footprint"),
))
def test_rejects_missing_invalid_or_confused_paw_contacts(recipe, updates, error):
    anchors = PAWS | updates
    anchors = {name: point for name, point in anchors.items() if point is not None}
    with pytest.raises(RuntimeError, match=error):
        recipe["check_export_contacts"]("Wolf", anchors, BASE)


def test_four_paw_labels_are_scoped(recipe):
    with pytest.raises(RuntimeError, match="needs XYZ contacts"):
        recipe["check_export_contacts"]("Sinbad", PAWS, BASE)
    feet = {"left_foot": [1, -3, 5], "right_foot": [1, 3, 5]}
    with pytest.raises(RuntimeError, match="needs XYZ contacts"):
        recipe["check_export_contacts"]("Wolf", feet, BASE)


@pytest.mark.parametrize("updates", ({"diameter_uu": float("inf")}, {"bottom_uu": False}))
def test_pedestal_dimensions_must_be_finite_numbers(recipe, updates):
    with pytest.raises(RuntimeError, match="pedestal needs finite numeric dimensions"):
        recipe["check_export_contacts"]("Wolf", PAWS, BASE | updates)


def test_paw_readback_never_uses_vert_on_the_bevel(recipe):
    anchors = PAWS | {"fore.L": [14.98, -1.5, 5]}
    vertices = [SimpleNamespace(x=x, y=y, z=z) for x, y, z in anchors.values()]
    vertices[0].x += 0.20
    engine = recipe["u"]
    engine.DynamicMesh = object
    engine.GeometryScriptCopyMeshFromAssetOptions = object
    engine.GeometryScriptMeshReadLOD = object
    engine.GeometryScript_AssetUtils = SimpleNamespace(copy_mesh_from_skeletal_mesh=lambda *_: (None, "SUCCESS"))
    engine.GeometryScript_MeshQueries = SimpleNamespace(get_all_vertex_positions=lambda *_: (None, vertices, None))
    engine.GeometryScript_List = SimpleNamespace(convert_vector_list_to_array=lambda points: points)
    half_width = BASE["diameter_uu"] / 2
    bounds = {
        "minimum": [-half_width, -half_width, 0], "maximum": [half_width, half_width, 5],
        "size": [BASE["diameter_uu"], BASE["diameter_uu"], 5],
    }
    lookups = SimpleNamespace(skeletal_bounds=lambda _: {"center": [0, 0, 20], "halfSize": [9, 9, 18]},
                              pedestal_bounds=lambda _: bounds)
    contract = {"body": {"top_uu": 38}, "base": BASE, "anchors_uu": anchors}
    recipe["check_export_contacts"]("Wolf", anchors, BASE)
    with pytest.raises(RuntimeError, match="imported fore.L is outside the flat pedestal top"):
        recipe["verify_geometry"](lookups, "Wolf", object(), object(), contract)


def test_source_reports_keep_existing_contact_contracts(recipe):
    for batch, figures in recipe["BATCHES"].items():
        source_dir = EVIDENCE / batch / "exports"
        for name, (asset_id, is_hero) in figures.items():
            diameter = 41.6 if is_hero else 32.448
            result = recipe["read_contract"](source_dir, name, asset_id, diameter)
            assert result["anchors_uu"]
