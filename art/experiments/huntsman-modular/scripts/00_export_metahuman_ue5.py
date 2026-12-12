"""Export Huntsman from the isolated TempHuntsmanMH editor. Requires UE 5.9."""

import os
import struct
import json
from pathlib import Path
import unreal as u

OUT_DIR = Path(__file__).resolve().parents[1] / "contract" / "metahuman_export"
TEX_DIR = OUT_DIR / "textures"
BREAKDOWN_PATH = OUT_DIR.parent / "character_breakdown.json"
OUT_DIR.mkdir(parents=True, exist_ok=True)
TEX_DIR.mkdir(parents=True, exist_ok=True)


def _export_tex(tex_obj, out_path: Path):
    task = u.AssetExportTask()
    task.object = tex_obj
    task.filename = str(out_path)
    task.automated = True
    task.prompt = False
    task.replace_identical = True
    ok = bool(u.Exporter.run_asset_export_task(task))
    if not ok or not out_path.exists():
        return dict(ok=False, src=tex_obj.get_path_name(), exists=False)
    with out_path.open("rb") as src:
        width, height = struct.unpack("<HH", src.read(16)[12:16])
    return {
        "ok": ok,
        "exists": out_path.is_file(),
        "size_kb": round(out_path.stat().st_size / 1024.0, 1) if out_path.is_file() else 0.0,
        "src": tex_obj.get_path_name(),
        "resolution": [width, height],
    }


def main():
    expected = Path(os.environ["TEMP"]) / "TempHuntsmanMH" / "TempHuntsmanMH.uproject"
    project = Path(u.Paths.convert_relative_path_to_full(u.Paths.get_project_file_path())).resolve()
    if project != expected.resolve() or not u.SystemLibrary.get_engine_version().startswith("5.9."):
        raise RuntimeError(f"Wrong editor or project: {project}")
    breakdown = json.loads(BREAKDOWN_PATH.read_text(encoding="utf-8"))
    desired = breakdown["anatomy"]["metahuman_constraints"]

    subsys = u.get_editor_subsystem(u.MetaHumanCharacterEditorSubsystem)
    asset_tools = u.AssetToolsHelpers.get_asset_tools()
    ar = u.AssetRegistryHelpers.get_asset_registry()
    pkg_path = "/Game/HuntsmanMH"
    asset_name = "MHC_Huntsman"

    path = f"{pkg_path}/{asset_name}"
    mh = u.EditorAssetLibrary.load_asset(path) if u.EditorAssetLibrary.does_asset_exist(path) else None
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
        "project": project.name,
        "engine": u.SystemLibrary.get_engine_version(),
        "applied_constraints": {},
        "exported_fbx": {},
        "native_lookdev_textures": {},
    }

    try:
        # 1. Apply Huntsman biometric targets
        constraints = subsys.get_body_constraints(mh)
        updated = []
        for c in constraints:
            cname = str(c.name).lower().replace(" ", "_")
            if cname in desired:
                val = max(float(c.min_measurement), min(float(c.max_measurement), float(desired[cname])))
                c.is_active = True
                c.target_measurement = val
                report["applied_constraints"][cname] = round(val, 3)
            updated.append(c)
        if desired.keys() != report["applied_constraints"].keys():
            raise RuntimeError(
                f"Constraints not supported: {desired.keys() - report['applied_constraints'].keys()}"
            )
        subsys.set_body_constraints(mh, updated)
        subsys.commit_body_state(mh)

        subsys.commit_face_state(mh)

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

        # 3. Export native UE 5.9 MetaHuman Lookdev_UHM 4K pore/cavity/eye textures
        native_paths = {
            "MH_SkinMicroNormal": "/MetaHumanCharacter/Lookdev_UHM/Skin/Textures/T_SkinMicroNormal",
            "MH_SkinMicroCavity": "/MetaHumanCharacter/Lookdev_UHM/Skin/Textures/T_SkinMicroNormal_cavity",
            "MH_SkinMicro3_N": "/MetaHumanCharacter/Lookdev_UHM/Skin/Textures/T_SkinMicro3_N",
            "MH_SkinMicro3_CAV": "/MetaHumanCharacter/Lookdev_UHM/Skin/Textures/T_skinMicro3_CAV",
            "MH_EyeSclera_D": "/MetaHumanCharacter/Lookdev_UHM/Eye/Textures/T_EyeSclera_D",
            "MH_Iris_A_M": "/MetaHumanCharacter/Lookdev_UHM/Eye/Textures/Iris/T_Iris_A_M",
            "MH_Shared_Eye_AO": "/MetaHumanCharacter/Lookdev_UHM/Eye/Textures/T_Shared_Eye_AO",
        }
        native_paths.update(
            {
                "MH_MicroDetail001_N": "/MetaHumanCharacter/Lookdev_UHM/Common/Textures/T_MicroDetail001_N",
                "MH_EyeVeins_D": "/MetaHumanCharacter/Lookdev_UHM/Eye/Textures/T_Veins_D",
                "MH_Iris001_01_D": "/MetaHumanCharacter/Lookdev_UHM/Eye/Textures/T_Iris001_01_D",
            }
        )
        skin = "/MetaHumanCharacter/Lookdev_UHM/Skin/Textures/"
        for name, path in {
            "MH_Pores_RegionMask": "Scalable_Normals/T_Pores_RegionMask",
            "MH_SkinAccent_001": "T_SkinAccentRegions_001",
            "MH_SkinAccent_002": "T_SkinAccentRegions_002",
            "MH_Freckles_001": "T_Freckles_001",
            "MH_HandAdjustment": "Skin_Regions/T_HandAdjustment_Region",
            "MH_RegionNoises.1001": "Skin_Regions/Regular/T_region_noises_1",
            "MH_RegionNoises.1002": "Skin_Regions/Regular/T_region_noises_2",
        }.items():
            native_paths[name] = skin + path
        for kind in ("Neutral", "Nose", "Horizontal", "Vertical"):
            key = f"Pores_{kind}_Normal3C"
            native_paths["MH_" + key] = skin + "Scalable_Normals/T_" + key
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
    required = {f"MetaHuman_{part}_LODs.fbx" for part in ("Head", "Body", "FullBody")}
    if not required.issubset(report["exported_fbx"]):
        raise RuntimeError("Incomplete MetaHuman geometry export")
    for section in ("exported_fbx", "native_lookdev_textures"):
        for k, rec in report[section].items():
            if not isinstance(rec, dict) or not (rec["ok"] and rec["exists"] and rec["size_kb"]):
                raise RuntimeError(f"Failed to export {k}: {rec}")
    print("[HUNTSMAN_MH_EXPORT] DONE:", json.dumps(report["exported_fbx"]))


if __name__ == "__main__":
    main()
