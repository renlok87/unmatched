#!/usr/bin/env python3
"""Step 0: Export REAL UE 5.9 MetaHumanCharacter for #04 Angel (ASSET-ANGEL-001:
185 cm lean-athletic brooding Caucasian male, muscularity=+0.85, masculine=-2.0, fat=-0.45)
+ Head/Body/FullBody LODs FBX + native Epic UE 5.9 MetaHuman Lookdev_UHM 4K pore/cavity/
accent/noise/eye textures into:
  art/experiments/angel-modular/contract/metahuman_export/

Runs inside an isolated temporary UE 5.9 project (%TEMP%/TempAngelMH/TempAngelMH.uproject)
so Unmatched.uproject is NEVER modified!
"""
import json
from pathlib import Path
import unreal as u

OUT_DIR = Path(r"c:\Users\ren\WebstormProjects\unmached\unmached\art\experiments\angel-modular\contract\metahuman_export")
TEX_DIR = OUT_DIR / "textures"
OUT_DIR.mkdir(parents=True, exist_ok=True)
TEX_DIR.mkdir(parents=True, exist_ok=True)

ANGEL_MH_CONSTRAINTS = {
    "height": 185.0,
    "masculine/feminine": -2.0,
    "muscularity": 0.85,
    "fat": -0.45,
    "across_shoulder": 46.0,
    "chest": 105.0,
    "waist": 81.0,
    "hip": 95.0,
    "neck": 40.0,
    "neck_base": 42.5,
    "bicep": 35.5,
    "forearm": 29.5,
    "wrist": 17.5,
    "hand_circumference": 21.5,
    "thigh": 57.0,
    "calf": 38.0,
}


def _export_tex(tex_obj, out_path: Path):
    task = u.AssetExportTask()
    task.object = tex_obj
    task.filename = str(out_path)
    task.automated = True
    task.prompt = False
    task.replace_identical = True
    ok = bool(u.Exporter.run_asset_export_task(task))
    return {
        "ok": ok,
        "exists": out_path.is_file(),
        "size_kb": round(out_path.stat().st_size / 1024.0, 1) if out_path.is_file() else 0.0,
        "src": tex_obj.get_path_name(),
    }


def main():
    subsys = u.get_editor_subsystem(u.MetaHumanCharacterEditorSubsystem)
    asset_tools = u.AssetToolsHelpers.get_asset_tools()
    ar = u.AssetRegistryHelpers.get_asset_registry()
    pkg_path = "/Game/AngelMH"
    asset_name = "MHC_Angel"

    mh = u.EditorAssetLibrary.load_asset(f"{pkg_path}/{asset_name}")
    if mh is None:
        mh = asset_tools.create_asset(
            asset_name=asset_name,
            package_path=pkg_path,
            asset_class=u.MetaHumanCharacter,
            factory=u.new_object(type=u.MetaHumanCharacterFactoryNew),
        )

    if not subsys.try_add_object_to_edit(mh):
        raise RuntimeError(f"Could not lock {asset_name} for edit.")

    report = {
        "hero": "Angel",
        "asset_id": "ASSET-ANGEL-001",
        "applied_constraints": {},
        "exported_fbx": {},
        "native_lookdev_textures": {},
    }

    try:
        # 1. Apply lean-athletic vampire-detective Caucasian proportions (185 cm)
        constraints = subsys.get_body_constraints(mh)
        updated = []
        for c in constraints:
            cname = str(c.name).lower().replace(" ", "_")
            if cname in ANGEL_MH_CONSTRAINTS:
                val = max(float(c.min_measurement), min(float(c.max_measurement), float(ANGEL_MH_CONSTRAINTS[cname])))
                c.is_active = True
                c.target_measurement = val
                report["applied_constraints"][cname] = round(val, 3)
            updated.append(c)
        subsys.set_body_constraints(mh, updated)
        subsys.commit_body_state(mh)

        if hasattr(subsys, "commit_face_state"):
            try:
                subsys.commit_face_state(mh)
            except Exception as exc:
                report["commit_face_note"] = str(exc)

        # 2. Export MetaHuman Head, Body & FullBody SkeletalMeshes
        geo_params = u.MetaHumanGeometryExportParams()
        geo_params.project_path = pkg_path
        geo_params.head_skeletal_mesh = True
        geo_params.body_skeletal_mesh = True
        geo_params.full_body_skeletal_mesh = True
        geo_params.overwrite_existing_assets = True
        u.MetaHumanCharacterExportBlueprintLibrary.export_geometry(mh, geo_params)

        created = ar.get_assets_by_path(pkg_path, recursive=True)
        created_list = [(str(a.package_name), str(a.asset_class_path.asset_name)) for a in created]
        report["created_assets"] = created_list

        for pkg_name, cls_name in created_list:
            if cls_name != "SkeletalMesh":
                continue
            sk = u.EditorAssetLibrary.load_asset(pkg_name)
            if sk is None:
                continue
            lname = pkg_name.lower()
            if "fullbody" in lname or "combined" in lname:
                suffix = "FullBody"
            elif "head" in lname or "face" in lname:
                suffix = "Head"
            elif "body" in lname:
                suffix = "Body"
            else:
                suffix = Path(pkg_name).name

            for with_lods, fname in ((False, f"MetaHuman_{suffix}.fbx"), (True, f"MetaHuman_{suffix}_LODs.fbx")):
                task = u.AssetExportTask()
                task.object = sk
                task.filename = str(OUT_DIR / fname)
                task.automated = True
                task.prompt = False
                task.replace_identical = True
                opts = u.FbxExportOption()
                opts.ascii = False
                opts.export_morph_targets = True
                opts.level_of_detail = with_lods
                task.options = opts
                ok = bool(u.Exporter.run_asset_export_task(task))
                fp = OUT_DIR / fname
                report["exported_fbx"][fname] = {
                    "ok": ok,
                    "src": pkg_name,
                    "exists": fp.is_file(),
                    "size_kb": round(fp.stat().st_size / 1024.0, 1) if fp.is_file() else 0.0,
                }

        # 3. Export Epic UE 5.9 Engine MetaHuman Lookdev_UHM 4K dermal/pore/accent/eye libraries
        native_paths = {
            "MH_SkinMicroNormal":            "/MetaHumanCharacter/Lookdev_UHM/Skin/Textures/T_SkinMicroNormal",
            "MH_SkinMicroCavity":            "/MetaHumanCharacter/Lookdev_UHM/Skin/Textures/T_SkinMicroNormal_cavity",
            "MH_SkinMicro3_N":               "/MetaHumanCharacter/Lookdev_UHM/Skin/Textures/T_SkinMicro3_N",
            "MH_SkinMicro3_CAV":             "/MetaHumanCharacter/Lookdev_UHM/Skin/Textures/T_skinMicro3_CAV",
            "MH_MicroDetail001_N":           "/MetaHumanCharacter/Lookdev_UHM/Common/Textures/T_MicroDetail001_N",
            "MH_Pores_RegionMask":           "/MetaHumanCharacter/Lookdev_UHM/Skin/Textures/Scalable_Normals/T_Pores_RegionMask",
            "MH_Pores_Neutral_Normal3C":     "/MetaHumanCharacter/Lookdev_UHM/Skin/Textures/Scalable_Normals/T_Pores_Neutral_Normal3C",
            "MH_Pores_Nose_Normal3C":        "/MetaHumanCharacter/Lookdev_UHM/Skin/Textures/Scalable_Normals/T_Pores_Nose_Normal3C",
            "MH_Pores_Horizontal_Normal3C":  "/MetaHumanCharacter/Lookdev_UHM/Skin/Textures/Scalable_Normals/T_Pores_Horizontal_Normal3C",
            "MH_Pores_Vertical_Normal3C":    "/MetaHumanCharacter/Lookdev_UHM/Skin/Textures/Scalable_Normals/T_Pores_Vertical_Normal3C",
            "MH_SkinAccent_001":             "/MetaHumanCharacter/Lookdev_UHM/Skin/Textures/T_SkinAccentRegions_001",
            "MH_SkinAccent_002":             "/MetaHumanCharacter/Lookdev_UHM/Skin/Textures/T_SkinAccentRegions_002",
            "MH_RegionNoises_1":             "/MetaHumanCharacter/Lookdev_UHM/Skin/Textures/Skin_Regions/Regular/T_region_noises_1",
            "MH_RegionNoises_2":             "/MetaHumanCharacter/Lookdev_UHM/Skin/Textures/Skin_Regions/Regular/T_region_noises_2",
            "MH_Freckles_001":               "/MetaHumanCharacter/Lookdev_UHM/Skin/Textures/T_Freckles_001",
            "MH_HandAdjustment":             "/MetaHumanCharacter/Lookdev_UHM/Skin/Textures/Skin_Regions/T_HandAdjustment_Region",
            "MH_EyeSclera_D":                "/MetaHumanCharacter/Lookdev_UHM/Eye/Textures/T_EyeSclera_D",
            "MH_EyeVeins_D":                 "/MetaHumanCharacter/Lookdev_UHM/Eye/Textures/T_Veins_D",
            "MH_Iris001_01_D":               "/MetaHumanCharacter/Lookdev_UHM/Eye/Textures/T_Iris001_01_D",
            "MH_Iris_A_M":                   "/MetaHumanCharacter/Lookdev_UHM/Eye/Textures/Iris/T_Iris_A_M",
            "MH_Shared_Eye_AO":              "/MetaHumanCharacter/Lookdev_UHM/Eye/Textures/T_Shared_Eye_AO",
        }
        for name, asset_path in native_paths.items():
            t = u.EditorAssetLibrary.load_asset(asset_path)
            if t is not None:
                report["native_lookdev_textures"][name] = _export_tex(t, TEX_DIR / f"{name}.tga")
            else:
                report["native_lookdev_textures"][name] = "missing"
    finally:
        if subsys.is_object_added_for_editing(mh):
            subsys.remove_object_to_edit(mh)

    (OUT_DIR / "metahuman_export_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("[ANGEL_MH_EXPORT] DONE:", json.dumps(report["exported_fbx"]))


if __name__ == "__main__":
    main()
