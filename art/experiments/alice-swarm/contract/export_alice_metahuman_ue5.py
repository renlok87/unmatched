"""Export UE 5.9 Female MetaHuman (young adult Alice, ~168cm, feminine face & slender proportions)
+ LODs FBX + MetaHuman skin micro-pore / eye textures into:
  art/experiments/alice-swarm/contract/metahuman_export/
Runs inside isolated TempAliceMH.uproject (NEVER touches Unmatched.uproject).
"""
import json
from pathlib import Path
import unreal as u

OUT_DIR = Path(r"c:\Users\ren\WebstormProjects\unmached\unmached\art\experiments\alice-swarm\contract\metahuman_export")
TEX_DIR = OUT_DIR / "textures"
OUT_DIR.mkdir(parents=True, exist_ok=True)
TEX_DIR.mkdir(parents=True, exist_ok=True)

def main():
    subsys = u.get_editor_subsystem(u.MetaHumanCharacterEditorSubsystem)
    asset_tools = u.AssetToolsHelpers.get_asset_tools()
    ar = u.AssetRegistryHelpers.get_asset_registry()
    pkg_path = "/Game/AliceMH"
    asset_name = "MHC_Alice"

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
        "applied_constraints": {},
        "exported_fbx": {},
        "exported_textures": {},
        "optional_grooms": [],
        "subsys_methods": [m for m in dir(subsys) if not m.startswith("_")],
        "geo_params_attrs": [m for m in dir(u.MetaHumanGeometryExportParams) if not m.startswith("_")],
        "export_lib_methods": [m for m in dir(u.MetaHumanCharacterExportBlueprintLibrary) if not m.startswith("_")],
    }

    try:
        # Check optional grooms & MetaHuman presets
        groom_assets = ar.get_assets_by_path("/MetaHumanCharacter/Optional/Grooms", recursive=True)
        report["optional_grooms"] = [str(a.package_name) for a in groom_assets[:30]]

        mh_all = ar.get_assets_by_path("/MetaHumanCharacter", recursive=True)
        mh_presets = [str(a.package_name) for a in mh_all if str(a.asset_class_path.asset_name) == "MetaHumanCharacter"]
        report["mh_character_presets"] = mh_presets[:30]
        report["mh_template_sample"] = [str(a.package_name) for a in mh_all if "female" in str(a.package_name).lower() or "preset" in str(a.package_name).lower()][:30]

        # Set feminine young adult Alice body constraints (height 168cm, feminine, slender)
        constraints = subsys.get_body_constraints(mh)
        desired = {
            "height": 168.0,
            "masculine/feminine": 2.0,
            "muscularity": -0.4,
            "fat": -0.35,
            "chest": 86.0,
            "across_shoulder": 38.0,
            "bicep": 26.0,
            "forearm": 22.0,
            "neck": 31.5,
            "neck_base": 35.0,
            "waist": 64.0,
            "hip": 91.0,
            "thigh": 52.0,
            "calf": 34.0,
            "hand_circumference": 17.5,
        }
        updated = []
        all_names = []
        for c in constraints:
            cname = str(c.name).lower().replace(" ", "_")
            all_names.append((cname, round(float(c.min_measurement), 2), round(float(c.max_measurement), 2), round(float(c.target_measurement), 2)))
            if cname in desired:
                val = max(float(c.min_measurement), min(float(c.max_measurement), float(desired[cname])))
                c.is_active = True
                c.target_measurement = val
                report["applied_constraints"][cname] = val
            updated.append(c)
        report["available_constraints"] = all_names
        subsys.set_body_constraints(mh, updated)
        subsys.commit_body_state(mh)

        # Check if we can also apply a female face preset or blend
        if hasattr(subsys, "commit_face_state"):
            try:
                subsys.commit_face_state(mh)
            except Exception as e:
                report["commit_face_note"] = str(e)

        # Export geometry
        geo_params = u.MetaHumanGeometryExportParams()
        geo_params.project_path = pkg_path
        geo_params.head_skeletal_mesh = True
        geo_params.body_skeletal_mesh = True
        geo_params.full_body_skeletal_mesh = True
        geo_params.overwrite_existing_assets = True
        res = u.MetaHumanCharacterExportBlueprintLibrary.export_geometry(mh, geo_params)
        report["export_geometry_return"] = str(res)

        # Discover ALL created skeletal meshes under /Game/AliceMH
        created = ar.get_assets_by_path(pkg_path, recursive=True)
        created_list = [(str(a.package_name), str(a.asset_class_path.asset_name)) for a in created]
        report["created_assets"] = created_list

        # Export every SkeletalMesh created by export_geometry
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

        # Export shared MetaHuman skin micro-detail & eye textures dynamically from plugin
        all_tex = [a for a in mh_all if str(a.asset_class_path.asset_name) == "Texture2D"]
        report["plugin_tex_count"] = len(all_tex)
        needles = {
            "MH_SkinMicroNormal": ["skinmicronormal", "micro_normal", "skindetail"],
            "MH_SkinMicroCavity": ["skinmicrocavity", "micro_cavity", "cavity"],
            "MH_EyeSclera_D": ["sclera_d", "eyesclera"],
            "MH_Iris_A_M": ["iris_a_m", "iris_m", "iris_a"],
            "MH_Shared_Eye_AO": ["shared_eye_ao", "eye_ao"],
        }
        for key, nlist in needles.items():
            found = None
            for n in nlist:
                for a in all_tex:
                    if n in str(a.asset_name).lower():
                        found = a
                        break
                if found:
                    break
            if found is None:
                report["exported_textures"][key] = "missing"
                continue
            t = found.get_asset()
            out_t = TEX_DIR / f"{key}.tga"
            task = u.AssetExportTask()
            task.object = t
            task.filename = str(out_t)
            task.automated = True
            task.prompt = False
            task.replace_identical = True
            ok = bool(u.Exporter.run_asset_export_task(task))
            report["exported_textures"][key] = {
                "ok": ok,
                "src": str(found.package_name),
                "exists": out_t.is_file(),
                "size_kb": round(out_t.stat().st_size / 1024.0, 1) if out_t.is_file() else 0.0,
            }
    finally:
        if subsys.is_object_added_for_editing(mh):
            subsys.remove_object_to_edit(mh)

    (OUT_DIR / "metahuman_export_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("[ALICE_MH_EXPORT] DONE:", json.dumps(report["exported_fbx"]))

if __name__ == "__main__":
    main()
