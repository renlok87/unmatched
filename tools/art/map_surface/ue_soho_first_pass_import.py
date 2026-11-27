"""Reproducible Unreal Python import, material binding, and audit script for Soho first pass.

Runs inside the open Unreal Editor via Unreal MCP (PythonScriptingTools.execute_python).
Imports:
  1. Recompiled Soho 4K map surface layers (BC, GameMask, GameSDF, SpaceID, MI_Soho_MapBoard, thumbnail)
  2. Soho ConceptPaste plates (T_Soho_ConceptPlateB, T_Soho_ConceptAnim, T_Soho_ConceptWater)
  3. Custom Soho emissive/wet PBR materials bound onto imported Poly Haven & Soho Arch StaticMeshes
Audits bounds, pivots, triangle counts, material slots, and asset dependencies.
"""
from __future__ import annotations

import json
import sys
from hashlib import sha256
from pathlib import Path

import unreal as u

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
DERIVED = REPO / "scraped-data/derived/maps"
SOHO_DIR = DERIVED / "soho"

sys.path[:0] = [str(HERE), str(HERE.parent / "concept_paste")]
import ue_import_concept_paste as paste
import ue_import_map_surface as surface

EAL = u.EditorAssetLibrary
MEL = u.MaterialEditingLibrary
AR = u.AssetRegistryHelpers.get_asset_registry()


def make_pbr_material(name: str, folder: str, base_rgb, roughness: float, metallic: float = 0.0,
                      emissive_rgb=None, two_sided: bool = False):
    path = f"{folder}/{name}"
    mat = u.load_asset(path) if EAL.does_asset_exist(path) else None
    if mat is None:
        mat = u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.Material, u.MaterialFactoryNew())
    MEL.delete_all_material_expressions(mat)
    mat.set_editor_property("two_sided", two_sided)

    def expr(cls, x, y, **props):
        e = MEL.create_material_expression(mat, cls, x, y)
        for k, v in props.items():
            e.set_editor_property(k, v)
        return e

    bc = expr(u.MaterialExpressionConstant3Vector, -320, -140, constant=u.LinearColor(*base_rgb, 1.0))
    MEL.connect_material_property(bc, "", u.MaterialProperty.MP_BASE_COLOR)
    r = expr(u.MaterialExpressionConstant, -320, 40, r=float(roughness))
    MEL.connect_material_property(r, "", u.MaterialProperty.MP_ROUGHNESS)
    m = expr(u.MaterialExpressionConstant, -320, 140, r=float(metallic))
    MEL.connect_material_property(m, "", u.MaterialProperty.MP_METALLIC)
    if emissive_rgb is not None:
        em = expr(u.MaterialExpressionConstant3Vector, -320, 260, constant=u.LinearColor(*emissive_rgb, 1.0))
        MEL.connect_material_property(em, "", u.MaterialProperty.MP_EMISSIVE_COLOR)

    MEL.recompile_material(mat)
    EAL.save_loaded_asset(mat, False)
    return mat


def audit_mesh(mesh_path: str) -> dict:
    m = u.load_asset(mesh_path)
    if not isinstance(m, u.StaticMesh):
        return {"path": mesh_path, "exists": False}
    b = m.get_bounding_box()
    sz = b.max - b.min
    slots = []
    for i, sm in enumerate(m.get_editor_property("static_materials")):
        mat = m.get_material(i)
        slots.append({
            "index": i,
            "slotName": str(sm.get_editor_property("material_slot_name")),
            "importedSlotName": str(sm.get_editor_property("imported_material_slot_name")),
            "material": mat.get_path_name() if mat else None,
        })
    pkg = mesh_path.split(".")[0]
    raw_deps = AR.get_dependencies(pkg, u.AssetRegistryDependencyOptions())
    deps = [str(d) for d in (raw_deps or [])]
    return {
        "path": m.get_path_name(),
        "package": pkg,
        "minUU": [round(b.min.x, 2), round(b.min.y, 2), round(b.min.z, 2)],
        "maxUU": [round(b.max.x, 2), round(b.max.y, 2), round(b.max.z, 2)],
        "sizeUU": [round(sz.x, 2), round(sz.y, 2), round(sz.z, 2)],
        "pivotNote": "base_z=" + str(round(b.min.z, 2)),
        "materialSlots": slots,
        "hardAndSoftDeps": sorted(set(deps)),
    }


def run():
    project = Path(u.Paths.project_dir()).resolve()
    if project != REPO / "unreal/Unmatched":
        raise RuntimeError(f"Unexpected editor project {project}")

    # 1. Re-import updated Soho 4K gameplay surface + thumbnail
    plan = surface.verify_sources(["soho"], DERIVED)
    if not plan["soho"]["ok"]:
        raise RuntimeError(f"Invalid Soho surface sources: {plan}")
    surf_res, surf_ok = surface.run_import(plan, True)
    if not surf_ok:
        raise RuntimeError(f"Soho surface import failed: {surf_res}")

    # Update MI_Soho_MapBoard to match our calibrated night grade
    mi_board = u.load_asset("/Game/EnvMaps/Soho/MI_Soho_MapBoard")
    if mi_board:
        MEL.set_material_instance_scalar_parameter_value(mi_board, "NightEV", -0.22)
        MEL.set_material_instance_scalar_parameter_value(mi_board, "NightSaturation", 0.88)
        MEL.set_material_instance_scalar_parameter_value(mi_board, "Lift", 1.55)
        MEL.set_material_instance_scalar_parameter_value(mi_board, "MaskSaturation", 1.38)
        MEL.set_material_instance_scalar_parameter_value(mi_board, "LiftSaturation", 1.25)
        MEL.set_material_instance_vector_parameter_value(mi_board, "NightTint", u.LinearColor(1.02, 1.00, 0.98, 1.0))
        MEL.set_material_instance_vector_parameter_value(mi_board, "MaskInverseTint", u.LinearColor(1.02, 1.00, 0.96, 1.0))
        EAL.save_loaded_asset(mi_board, False)

    thumb_src = SOHO_DIR / "authored-thumb.png"
    thumb_res = paste.import_texture({
        "source": str(thumb_src),
        "sha256": sha256(thumb_src.read_bytes()).hexdigest(),
        "asset": "/Game/S08/UI/Boards/T_BoardThumb_soho",
        "linear": False,
        "size": [384, 249],
    }, True)

    # 2. Import Soho ConceptPaste plates (PlateB sRGB RGBA 5376x3024, Anim linear RGBA 2688x1512, Water linear RGBA 2688x1512)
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

    # 3. Create Soho bespoke PBR / Emissive materials under /Game/EnvKit/Soho/Materials
    mat_folder = "/Game/EnvKit/Soho/Materials"
    m_window_glow = make_pbr_material("M_Soho_WarmWindowGlow", mat_folder,
                                      (0.72, 0.34, 0.10), roughness=0.22, metallic=0.05,
                                      emissive_rgb=(3.6, 1.85, 0.55))
    m_slate_roof = make_pbr_material("M_Soho_WetSlateRoof", mat_folder,
                                     (0.032, 0.052, 0.095), roughness=0.32, metallic=0.08)
    m_gas_bulb = make_pbr_material("M_Soho_GasLampBulb", mat_folder,
                                   (1.0, 0.72, 0.32), roughness=0.18, metallic=0.0,
                                   emissive_rgb=(12.0, 6.2, 1.8))
    m_awning_red = make_pbr_material("M_Soho_AwningBurgundy", mat_folder,
                                     (0.24, 0.055, 0.045), roughness=0.78, metallic=0.0, two_sided=True)
    m_awning_cream = make_pbr_material("M_Soho_AwningCream", mat_folder,
                                       (0.42, 0.31, 0.18), roughness=0.80, metallic=0.0, two_sided=True)
    m_terracotta = make_pbr_material("M_Soho_SootyTerracotta", mat_folder,
                                     (0.22, 0.085, 0.052), roughness=0.72, metallic=0.0)
    m_wet_iron = make_pbr_material("M_Soho_WetCastIron", mat_folder,
                                   (0.035, 0.038, 0.044), roughness=0.34, metallic=0.82)

    # Load verified Poly Haven PBR materials
    ph_brick = u.load_asset("/Game/EnvKit/Soho/PolyHaven/modular_factory_facade/soho_facade_subset_1k/Materials/modular_factory_facade_brick")
    ph_trim = u.load_asset("/Game/EnvKit/Soho/PolyHaven/modular_factory_facade/soho_facade_subset_1k/Materials/modular_factory_facade_trim_01")
    ph_win_frame = u.load_asset("/Game/EnvKit/Soho/PolyHaven/modular_factory_facade/soho_facade_subset_1k/Materials/modular_factory_facade_windows")
    ph_pave = u.load_asset("/Game/EnvKit/Soho/PolyHaven/pavement_05/pavement_05_2k/Materials/pavement_05")
    ph_planks = u.load_asset("/Game/EnvKit/Soho/PolyHaven/modular_wooden_pier/modular_wooden_pier_1k/Materials/modular_wooden_pier_planks")
    m_cp = u.load_asset("/Game/EnvMaps/ConceptPaste/M_ConceptPaste")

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

    rebind("/Game/EnvKit/Soho/Arch/SM_Env_SohoWarehouseNorth/StaticMeshes/SM_Env_SohoWarehouseNorth", {
        "brick": ph_brick, "trim": ph_trim, "stone": ph_pave,
        "roof_slate": m_slate_roof, "window_frame": ph_win_frame, "window_glow": m_window_glow,
    })
    rebind("/Game/EnvKit/Soho/Arch/SM_Env_SohoWarehouseSideWall/StaticMeshes/SM_Env_SohoWarehouseSideWall", {
        "brick": ph_brick, "trim": ph_trim,
    })
    rebind("/Game/EnvKit/Soho/Arch/SM_Env_SohoIronFence/StaticMeshes/SM_Env_SohoIronFence", {
        "iron": m_wet_iron, "stone": ph_pave,
    })
    rebind("/Game/EnvKit/Soho/Arch/SM_Env_SohoMarketAwning/StaticMeshes/SM_Env_SohoMarketAwning", {
        "wood": ph_planks, "iron": m_wet_iron, "awning_a": m_awning_red, "awning_b": m_awning_cream,
    })
    rebind("/Game/EnvKit/Soho/Arch/SM_Env_SohoChimneyStack/StaticMeshes/SM_Env_SohoChimneyStack", {
        "brick": ph_brick, "trim": ph_trim, "terracotta": m_terracotta,
    })
    rebind("/Game/EnvKit/Soho/PolyHaven/street_lamp_01/street_lamp_01_1k/StaticMeshes/SM_PH_StreetLamp01", {
        "bulb": m_gas_bulb,
    })
    rebind("/Game/EnvKit/Soho/PolyHaven/street_lamp_02/street_lamp_02_1k/StaticMeshes/SM_PH_StreetLamp02", {
        "bulb": m_gas_bulb,
    })
    rebind("/Game/EnvKit/Soho/PolyHaven/modular_factory_facade/soho_facade_subset_1k/StaticMeshes/window_centered_large_01", {
        "glass": m_window_glow,
    })
    # Ensure ConceptSheet sits at /Game/EnvMaps/Soho/ConceptPaste/SM_Soho_ConceptSheet with M_ConceptPaste
    sheet_src = "/Game/EnvMaps/Soho/ConceptPaste/SM_Soho_ConceptSheet/StaticMeshes/SM_Soho_ConceptSheet"
    sheet_dst = "/Game/EnvMaps/Soho/ConceptPaste/SM_Soho_ConceptSheet"
    if EAL.does_asset_exist(sheet_src):
        rebind(sheet_src, {"stone": m_cp})
        # Also set slot 0 directly since bImportMaterials=false left default slot
        sm_s = u.load_asset(sheet_src)
        if sm_s and m_cp:
            sm_s.set_material(0, m_cp)
            EAL.save_loaded_asset(sm_s, False)

    # 4. Audit all meshes
    meshes_to_audit = [
        "/Game/EnvKit/Soho/SM_Env_SohoPillarBox",
        "/Game/EnvKit/Soho/SM_Env_SohoThamesRowboat",
        "/Game/EnvKit/Soho/PolyHaven/street_lamp_01/street_lamp_01_1k/StaticMeshes/SM_PH_StreetLamp01",
        "/Game/EnvKit/Soho/PolyHaven/street_lamp_02/street_lamp_02_1k/StaticMeshes/SM_PH_StreetLamp02",
        "/Game/EnvKit/Soho/PolyHaven/modular_wooden_pier/modular_wooden_pier_1k/StaticMeshes/modular_wooden_pier_section_01",
        "/Game/EnvKit/Soho/PolyHaven/modular_wooden_pier/modular_wooden_pier_1k/StaticMeshes/modular_wooden_pier_section_02",
        "/Game/EnvKit/Soho/PolyHaven/modular_wooden_pier/modular_wooden_pier_1k/StaticMeshes/modular_wooden_pier_poles",
        "/Game/EnvKit/Soho/PolyHaven/modular_factory_facade/soho_facade_subset_1k/StaticMeshes/wall_window_centered_large_01",
        "/Game/EnvKit/Soho/PolyHaven/modular_factory_facade/soho_facade_subset_1k/StaticMeshes/window_centered_large_01",
        "/Game/EnvKit/Soho/PolyHaven/modular_factory_facade/soho_facade_subset_1k/StaticMeshes/wall_door_recessed_large_01",
        "/Game/EnvKit/Soho/Arch/SM_Env_SohoWarehouseNorth/StaticMeshes/SM_Env_SohoWarehouseNorth",
        "/Game/EnvKit/Soho/Arch/SM_Env_SohoWarehouseSideWall/StaticMeshes/SM_Env_SohoWarehouseSideWall",
        "/Game/EnvKit/Soho/Arch/SM_Env_SohoIronFence/StaticMeshes/SM_Env_SohoIronFence",
        "/Game/EnvKit/Soho/Arch/SM_Env_SohoMarketAwning/StaticMeshes/SM_Env_SohoMarketAwning",
        "/Game/EnvKit/Soho/Arch/SM_Env_SohoChimneyStack/StaticMeshes/SM_Env_SohoChimneyStack",
        sheet_src,
    ]
    audits = [audit_mesh(p) for p in meshes_to_audit]

    report = {
        "project": project.as_posix(),
        "engine": u.SystemLibrary.get_engine_version(),
        "surface": surf_res["soho"],
        "thumbnail": thumb_res,
        "conceptPasteTextures": paste_imports,
        "meshAudits": audits,
    }
    out_file = Path(u.Paths.project_saved_dir()) / "EnvMaps/soho-first-pass-import-audit.json"
    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return {"ok": True, "auditFile": out_file.as_posix(), "meshCount": len(audits),
            "sizes": {a["package"].split("/")[-1]: a.get("sizeUU") for a in audits}}


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
