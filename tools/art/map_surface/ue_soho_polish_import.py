"""Reproducible Unreal Python Pass 2 (polish) texture import, material refinement, mesh binding, and audit script.

Runs inside the open Unreal Editor via Unreal MCP (PythonScriptingTools.execute_python).
Does NOT touch gameplay field textures/masks/MI_Soho_MapBoard, S08Arena, C++, or other maps.
Saves ONLY Soho packages under /Game/EnvMaps/Soho/ and /Game/EnvKit/Soho/.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import unreal as u

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
SOHO_DIR = REPO / "scraped-data/derived/maps/soho"

sys.path[:0] = [str(HERE), str(HERE.parent / "concept_paste")]
import ue_import_concept_paste as paste
from ue_soho_first_pass_import import audit_mesh, make_pbr_material

EAL = u.EditorAssetLibrary
MEL = u.MaterialEditingLibrary
AR = u.AssetRegistryHelpers.get_asset_registry()


def inspect_texture_full(path: str) -> dict:
    t = u.load_asset(path)
    if not isinstance(t, u.Texture2D):
        return {"path": path, "exists": False}
    pkg = path.split(".")[0]
    raw_deps = AR.get_dependencies(pkg, u.AssetRegistryDependencyOptions())
    return {
        "path": t.get_path_name(),
        "package": pkg,
        "assetName": t.get_name(),
        "sizeX": int(t.blueprint_get_size_x()),
        "sizeY": int(t.blueprint_get_size_y()),
        "lodGroup": str(t.get_editor_property("lod_group")),
        "maxTextureSize": int(t.get_editor_property("max_texture_size")),
        "lodBias": int(t.get_editor_property("lod_bias")),
        "compression": str(t.get_editor_property("compression_settings")),
        "mipGen": str(t.get_editor_property("mip_gen_settings")),
        "srgb": bool(t.get_editor_property("srgb")),
        "neverStream": bool(t.get_editor_property("never_stream")),
        "addressX": str(t.get_editor_property("address_x")),
        "addressY": str(t.get_editor_property("address_y")),
        "deps": sorted(set(str(d) for d in (raw_deps or []))),
    }


def rebind(mesh_path: str, slot_map: dict[str, object]):
    m = u.load_asset(mesh_path)
    if not isinstance(m, u.StaticMesh):
        raise RuntimeError(f"Missing mesh {mesh_path}")
    for i, sm in enumerate(m.get_editor_property("static_materials")):
        sname = str(sm.get_editor_property("material_slot_name"))
        iname = str(sm.get_editor_property("imported_material_slot_name"))
        for k, mat in slot_map.items():
            if mat and (k == sname or k == iname or k in sname.lower() or k in iname.lower()):
                m.set_material(i, mat)
                break
    EAL.save_loaded_asset(m, False)


def run() -> dict:
    project = Path(u.Paths.project_dir()).resolve()
    if project != REPO / "unreal/Unmatched":
        raise RuntimeError(f"Unexpected editor project {project}")

    # 1. Re-import upgraded 8064x4536 T_Soho_ConceptPlateB + updated Anim/Water masks
    meta = json.loads((SOHO_DIR / "soho-paste-meta.json").read_text(encoding="utf-8"))
    paste_imports = {}
    for key, asset_path, linear in (
        ("plateB", "/Game/EnvMaps/Soho/ConceptPaste/T_Soho_ConceptPlateB", False),
        ("anim", "/Game/EnvMaps/Soho/ConceptPaste/T_Soho_ConceptAnim", True),
        ("water", "/Game/EnvMaps/Soho/ConceptPaste/T_Soho_ConceptWater", True),
    ):
        src = REPO / meta[key]["path"]
        paste_imports[key] = paste.import_texture({
            "source": str(src),
            "sha256": meta[key]["sha256"],
            "asset": asset_path,
            "linear": linear,
            "size": meta[key]["size"],
        }, True)

    plate_check = inspect_texture_full("/Game/EnvMaps/Soho/ConceptPaste/T_Soho_ConceptPlateB")
    if plate_check["sizeX"] != 8064 or plate_check["sizeY"] != 4536:
        raise RuntimeError(f"PlateB size mismatch after import: {plate_check}")

    # 2. Soften Soho warehouse brick/trim/pavement glare, warm window emissive, awning, and red Pillar Box gloss (Soho packages only)
    mat_folder = "/Game/EnvKit/Soho/Materials"
    m_window_glow = make_pbr_material(
        "M_Soho_WarmWindowGlow", mat_folder,
        (0.55, 0.26, 0.08), roughness=0.42, metallic=0.02,
        emissive_rgb=(2.4, 1.15, 0.32),
    )
    m_gas_bulb = make_pbr_material(
        "M_Soho_GasLampBulb", mat_folder,
        (0.95, 0.66, 0.28), roughness=0.22, metallic=0.0,
        emissive_rgb=(9.5, 4.8, 1.4),
    )
    make_pbr_material("M_Soho_AwningBurgundy", mat_folder, (0.18, 0.04, 0.032), roughness=0.82, metallic=0.0, two_sided=True)
    make_pbr_material("M_Soho_AwningCream", mat_folder, (0.26, 0.19, 0.11), roughness=0.84, metallic=0.0, two_sided=True)
    m_slate_roof = u.load_asset(f"{mat_folder}/M_Soho_WetSlateRoof")
    m_terracotta = u.load_asset(f"{mat_folder}/M_Soho_SootyTerracotta")
    m_wet_iron = u.load_asset(f"{mat_folder}/M_Soho_WetCastIron")

    ph_brick = u.load_asset("/Game/EnvKit/Soho/PolyHaven/modular_factory_facade/soho_facade_subset_1k/Materials/modular_factory_facade_brick")
    ph_trim = u.load_asset("/Game/EnvKit/Soho/PolyHaven/modular_factory_facade/soho_facade_subset_1k/Materials/modular_factory_facade_trim_01")
    ph_win_frame = u.load_asset("/Game/EnvKit/Soho/PolyHaven/modular_factory_facade/soho_facade_subset_1k/Materials/modular_factory_facade_windows")
    ph_pave = u.load_asset("/Game/EnvKit/Soho/PolyHaven/pavement_05/pavement_05_2k/Materials/pavement_05")
    ph_planks = u.load_asset("/Game/EnvKit/Soho/PolyHaven/modular_wooden_pier/modular_wooden_pier_1k/Materials/modular_wooden_pier_planks")

    # Dampen brick, trim, and granite pavement glare under night/gas lights while keeping Victorian surface relief
    if ph_brick:
        MEL.set_material_instance_scalar_parameter_value(ph_brick, "SpecularFactor", 0.18)
        MEL.set_material_instance_vector_parameter_value(ph_brick, "BaseColorFactor", u.LinearColor(0.42, 0.39, 0.37, 1.0))
        EAL.save_loaded_asset(ph_brick, False)
    if ph_trim:
        MEL.set_material_instance_scalar_parameter_value(ph_trim, "SpecularFactor", 0.20)
        MEL.set_material_instance_vector_parameter_value(ph_trim, "BaseColorFactor", u.LinearColor(0.48, 0.47, 0.46, 1.0))
        EAL.save_loaded_asset(ph_trim, False)
    if ph_pave:
        MEL.set_material_instance_scalar_parameter_value(ph_pave, "SpecularFactor", 0.18)
        MEL.set_material_instance_vector_parameter_value(ph_pave, "BaseColorFactor", u.LinearColor(0.24, 0.26, 0.29, 1.0))
        EAL.save_loaded_asset(ph_pave, False)

    # Soften red Pillar Box specular gloss on crown without losing crisp Victorian red form
    mi_pillar = u.load_asset("/Game/EnvKit/Soho/MI_Env_SohoPillarBox")
    if mi_pillar:
        MEL.set_material_instance_scalar_parameter_value(mi_pillar, "RoughnessMin", 0.72)
        MEL.set_material_instance_scalar_parameter_value(mi_pillar, "RoughnessMax", 0.94)
        MEL.set_material_instance_scalar_parameter_value(mi_pillar, "Saturation", 0.85)
        MEL.set_material_instance_scalar_parameter_value(mi_pillar, "ValueLift", -0.14)
        EAL.save_loaded_asset(mi_pillar, False)

    # 3. Bind materials onto all 6 newly imported Pass 2 Soho Arch StaticMeshes
    new_meshes = {
        "/Game/EnvKit/Soho/Arch/SM_Env_SohoWarehouseCornerW/StaticMeshes/SM_Env_SohoWarehouseCornerW": {
            "brick": ph_brick, "trim": ph_trim, "stone": ph_pave, "wood": ph_planks, "iron": m_wet_iron,
            "roof_slate": m_slate_roof, "window_frame": ph_win_frame, "window_glow": m_window_glow, "terracotta": m_terracotta,
        },
        "/Game/EnvKit/Soho/Arch/SM_Env_SohoWarehouseCornerE/StaticMeshes/SM_Env_SohoWarehouseCornerE": {
            "brick": ph_brick, "trim": ph_trim, "stone": ph_pave, "wood": ph_planks, "iron": m_wet_iron,
            "roof_slate": m_slate_roof, "window_frame": ph_win_frame, "window_glow": m_window_glow, "terracotta": m_terracotta,
        },
        "/Game/EnvKit/Soho/Arch/SM_Env_SohoFlankCurbWall/StaticMeshes/SM_Env_SohoFlankCurbWall": {
            "brick": ph_brick, "trim": ph_trim, "stone": ph_pave, "iron": m_wet_iron,
        },
        "/Game/EnvKit/Soho/Arch/SM_Env_SohoSidewalkCurb/StaticMeshes/SM_Env_SohoSidewalkCurb": {
            "stone": ph_pave, "trim": ph_trim, "iron": m_wet_iron,
        },
        "/Game/EnvKit/Soho/Arch/SM_Env_SohoEmbankmentParapet/StaticMeshes/SM_Env_SohoEmbankmentParapet": {
            "stone": ph_pave, "trim": ph_trim,
        },
        "/Game/EnvKit/Soho/Arch/SM_Env_SohoWharfBridge/StaticMeshes/SM_Env_SohoWharfBridge": {
            "stone": ph_pave, "trim": ph_trim, "wood": ph_planks, "iron": m_wet_iron,
        },
    }
    for mpath, smap in new_meshes.items():
        rebind(mpath, smap)

    # Audit all new/updated meshes + PillarBox
    audits = [audit_mesh(p) for p in list(new_meshes.keys()) + ["/Game/EnvKit/Soho/SM_Env_SohoPillarBox"]]
    report = {
        "project": project.as_posix(),
        "engine": str(u.SystemLibrary.get_engine_version()),
        "conceptPasteTextures": paste_imports,
        "plateBInspection": plate_check,
        "materialTuning": {
            "MI_Env_SohoPillarBox": {"RoughnessMin": 0.72, "RoughnessMax": 0.94, "Saturation": 0.85, "ValueLift": -0.14},
            "modular_factory_facade_brick": {"SpecularFactor": 0.18, "BaseColorFactor": [0.42, 0.39, 0.37, 1.0]},
            "modular_factory_facade_trim_01": {"SpecularFactor": 0.20, "BaseColorFactor": [0.48, 0.47, 0.46, 1.0]},
            "pavement_05": {"SpecularFactor": 0.18, "BaseColorFactor": [0.24, 0.26, 0.29, 1.0]},
            "M_Soho_WarmWindowGlow": {"emissiveLinear": [2.4, 1.15, 0.32], "roughness": 0.42},
            "M_Soho_GasLampBulb": {"emissiveLinear": [9.5, 4.8, 1.4], "roughness": 0.22},
            "M_Soho_AwningBurgundy": {"baseColor": [0.18, 0.04, 0.032], "roughness": 0.82},
            "M_Soho_AwningCream": {"baseColor": [0.26, 0.19, 0.11], "roughness": 0.84},
        },
        "meshAudits": audits,
    }
    out_file = Path(u.Paths.project_saved_dir()) / "EnvMaps/soho-polish-import-audit.json"
    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return {
        "ok": True,
        "auditFile": out_file.as_posix(),
        "plateB": {"sizeX": plate_check["sizeX"], "sizeY": plate_check["sizeY"], "lodGroup": plate_check["lodGroup"]},
        "meshSizes": {a["package"].split("/")[-1]: a.get("sizeUU") for a in audits},
    }


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
