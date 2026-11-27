"""Import the two authored fields, painted surrounds and lobby thumbnails in the checkout's editor.

Generate the PNGs with author_mapkit_boards.py and the FBX with export_mapkit_surround_mesh.py
first. Run this file through the UE Python plugin (or its MCP Python tool).
"""
from hashlib import sha256
import json
from pathlib import Path
import sys

import unreal

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
DERIVED = REPO / "scraped-data/derived/maps"
COMP = HERE.parent / "concept_paste"
KIT = HERE.parent / "env_kit"
MAPKIT = REPO / "art/pipeline-candidates/ASSET-MAPKIT-P0/20261127-ue59"
SURROUND_MESH = "/Game/EnvMaps/ConceptPaste/SM_AuthoredBoardSurround"

sys.path[:0] = [str(HERE), str(COMP), str(KIT)]
import ue_import_concept_paste as paste
import ue_import_map_surface as surface
import ue_import_mapkit_run as mapkit

MAPS = ("baskerville-manor", "sherwood-forest")
FOLDERS = {"/Game/EnvKit/Baskerville/", "/Game/EnvKit/Sherwood/"}


def file_info(source, asset):
    return dict(source=str(source), asset=asset, sha256=sha256(source.read_bytes()).hexdigest())


def prop_audit():
    """Read the eight prop packages and material dependencies from this editor."""
    report = json.loads((MAPKIT / "reports/build-report.json").read_text(encoding="utf-8"))
    assets = [a for a in report["assets"].values() if a["ue"]["folder"] in FOLDERS]
    eal = unreal.EditorAssetLibrary
    for asset in assets:
        if not eal.does_asset_exist(asset["ue"]["folder"] + asset["ue"]["mesh"]):
            if mapkit.main(["--run", str(MAPKIT)]):
                raise RuntimeError("MapKit import failed")
            break
    results = {}
    for asset in assets:
        names = asset["ue"]
        mesh = unreal.load_asset(names["folder"] + names["mesh"])
        mid_path = names["folder"] + names["material_instance"]
        size = mesh.get_bounding_box().max - mesh.get_bounding_box().min
        expected = list(asset["readback"]["dimensions_uu_ue"].values())
        actual = [size.x, size.y, size.z]
        if any(abs(a - b) > .2 for a,b in zip(actual,expected)):
            raise RuntimeError(f"{mesh.get_name()} size {actual} differs from import report {expected}")
        slots = mesh.get_editor_property("static_materials")
        materials = [mesh.get_material(i).get_path_name() for i in range(len(slots))]
        if not materials or any(m.split(".")[0] != mid_path for m in materials):
            raise RuntimeError(f"Unexpected material assignments on {mesh.get_name()}: {materials}")
        mid = mesh.get_material(0)
        mel = unreal.MaterialEditingLibrary
        textures = {}
        for parameter, suffix in (("BaseColorTexture", "BC"), ("NormalTexture", "N"), ("ORMTexture", "ORM")):
            tex = mel.get_material_instance_texture_parameter_value(mid, parameter)
            want = f"{names['folder']}T_{names['mesh'][3:]}_{suffix}"
            if not tex or tex.get_path_name().split(".")[0] != want:
                raise RuntimeError(f"Unexpected {parameter} on {mid_path}: {tex}")
            textures[suffix] = tex.get_path_name()
        override = mid.get_editor_property("base_property_overrides")
        two_sided = (override.get_editor_property("two_sided") if override.get_editor_property("override_two_sided")
                     else mid.get_editor_property("parent").get_editor_property("two_sided"))
        if bool(two_sided) != bool(asset["two_sided"]):
            raise RuntimeError(f"{mid_path} two-sided={two_sided}")
        results[asset["key"]] = dict(mesh=mesh.get_path_name(), sizeUU=[round(v,3) for v in actual],
                                     materials=materials, textures=textures, twoSided=bool(two_sided))
    return results


def run():
    if Path(unreal.Paths.project_dir()).resolve() != REPO / "unreal" / "Unmatched":
        raise RuntimeError("The editor project does not belong to this checkout")
    plan = surface.verify_sources(MAPS, DERIVED)
    if not all(x["ok"] for x in plan.values()):
        raise RuntimeError("The authored board textures differ from their manifests")
    imported, ok = surface.run_import(plan, False)
    if not ok:
        raise RuntimeError(f"Surface import failed: {imported}")
    mesh = file_info(DERIVED / "SM_AuthoredBoardSurround.fbx", SURROUND_MESH)
    mesh.update(mi="/Game/EnvMaps/ConceptPaste/M_ConceptPaste",
                boundsUU={"min":[-2100,-2200,-6],"max":[2100,2200,-6]})
    surround = paste.import_mesh("AuthoredBoardSurround", mesh, False)
    plates = {}
    for key in MAPS:
        name = surface.MAPS[key]
        for mode, stem, asset, size in (
            ("plate","authored-surround",f"/Game/EnvMaps/{name}/ConceptPaste/T_{name}_Surround",(5376,3024)),
            ("thumb","authored-thumb",f"/Game/S08/UI/Boards/T_BoardThumb_{key.replace('-', '_')}",(384,249)),
        ):
            item = file_info(DERIVED / key / f"{stem}.png", asset)
            item.update(linear=False, size=size)
            plates[f"{key}:{mode}"] = paste.import_texture(item, False)
    report = dict(engine=unreal.SystemLibrary.get_engine_version(), project=unreal.Paths.project_dir(),
                  surfaces=imported, surround=surround, plates=plates, props=prop_audit())
    dest = Path(unreal.Paths.project_saved_dir()) / "EnvMaps/authored-board-import.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    unreal.log(f"AUTHORED-BOARDS-IMPORT ok report={dest}")


if __name__ == "__main__":
    run()
