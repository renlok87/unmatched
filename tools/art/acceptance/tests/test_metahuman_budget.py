import json
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import pytest

module = spec_from_file_location(
    "metahuman_budget", Path(__file__).resolve().parents[1] / "metahuman_budget.py"
)
budget = module_from_spec(module)
module.loader.exec_module(budget)


def result(body=90000, pedestal=2500, provider="metahuman_ue5", hidden="HairBare"):
    counts = dict(Body=body, Pedestal=pedestal, HairBare=440000, HairCap=460000, Staff=200000)
    spec = dict(
        anatomy=dict(provider=provider),
        modules=[dict(id=k, mesh="Mesh" + k) for k in counts],
        skins=[
            dict(id="default", hiddenParts=[hidden], hiddenProps=[]),
            dict(id="alt", hiddenParts=["HairCap"], hiddenProps=["Staff"]),
        ],
    )
    return budget.evaluate(spec, {"Mesh" + k: dict(tris=n) for k, n in counts.items()})


def test_separate_outfits_with_socket_prop():
    summary = result()
    assert summary["triangles_by_skin"] == {"default": 750000, "alt": 530000}
    assert summary["base"] == 2500


@pytest.mark.parametrize(
    "values",
    [
        dict(body=90001),
        dict(pedestal=2501),
        dict(body=-1),
        dict(provider="tabletop"),
        dict(hidden="Body"),
        dict(hidden="Unknown"),
    ],
)
def test_invalid_budget(values):
    with pytest.raises(ValueError):
        result(**values)


def test_keyed_blender_skins_and_triangles():
    spec = dict(
        hero_key="Example",
        anatomy=dict(provider="metahuman_ue5"),
        modules=[dict(id=k, mesh="SK_" + k) for k in ("Body", "Pedestal", "Hat", "Bag")],
        skins={"bare": {"hiddenParts": ["Hat"]}, "full": {"hiddenParts": []}},
    )
    meshes = {k: dict(triangles=n) for k, n in zip(("Body", "Pedestal", "Hat", "Bag"), (100, 10, 45, 30))}
    summary = budget.evaluate(spec, meshes)
    assert summary["triangles_by_skin"] == {"bare": 130, "full": 175}
    meshes["Body"]["tris"] = 1
    with pytest.raises(ValueError, match="Invalid module"):
        budget.evaluate(spec, meshes)


def test_registered_board_uses_actual_game_modules():
    folder = budget.REPO / "art/experiments/huntsman-modular"
    result = budget.measure(folder)
    assert result["triangles_by_skin"] == {"classic": 43667, "winter_wolf": 44077, "camp_hatless": 41139}
    assert (result["peak"], result["base"]) == (44077, 663)


@pytest.mark.parametrize("change", ["studio", "hidden", "missing", "changed_count"])
def test_unverified_or_stale_outfit_cannot_pass(monkeypatch, change):
    read = budget._read
    folder = budget.REPO / "art/experiments/huntsman-modular"

    def mutate(path):
        data = read(path)
        if path == budget.REGISTRY:
            hero = next(x for x in data["fighters"] if x["key"] == "Huntsman")
            if change == "studio":
                hero["modular"]["bodyMeshPath"] = hero["modular"]["bodyMeshPath"].replace(
                    "/Board/", "/Meshes/"
                )
            if change == "hidden":
                hero["modular"]["skins"][0]["hiddenParts"].append("Coat")
        if path.name == "board_unreal.json":
            if change == "missing":
                data["meshes"].pop("WolfMantle")
            if change == "changed_count":
                data["meshes"]["Coat"]["triangles"] += 2
        return data

    monkeypatch.setattr(budget, "_read", mutate)
    with pytest.raises(ValueError):
        budget.measure(folder)


def test_studio_only_without_registry_key(tmp_path):
    spec = dict(
        anatomy=dict(provider="metahuman_ue5"),
        modules=[dict(id=k, mesh="SK_" + k) for k in ("Body", "Pedestal")],
        skins=[dict(id="classic", hiddenParts=[], hiddenProps=[])],
    )
    audit = {"meshes": {"SK_Body": {"tris": 999}, "SK_Pedestal": {"tris": 222}}}

    (tmp_path / "contract").mkdir()
    (tmp_path / "work").mkdir()
    (tmp_path / "contract/character_breakdown.json").write_text(json.dumps(spec), encoding="utf8")
    (tmp_path / "work/blend_qa_audit.json").write_text(json.dumps(audit), encoding="utf8")
    result = budget.measure(tmp_path)
    assert (result["peak"], result["base"]) == (999, 222)
    (tmp_path / "contract/board_manifest.json").write_text("{}", encoding="utf8")
    with pytest.raises(ValueError, match="Incomplete board audit"):
        budget.measure(tmp_path)
