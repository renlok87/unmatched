"""Export TheGenie from a disposable UE 5.9 MetaHuman project only."""

import hashlib
import os
import struct
import json
from pathlib import Path
import unreal as u

OUT_DIR = Path(__file__).resolve().parents[1] / "contract/metahuman_export"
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
    return {
        "ok": ok,
        "exists": out_path.is_file(),
        "size_kb": round(out_path.stat().st_size / 1024.0, 1) if out_path.is_file() else 0.0,
        "src": tex_obj.get_path_name(),
        "width_height": struct.unpack_from("<HH", out_path.read_bytes(), 12) if ok else None,
        "sha256": hashlib.sha256(out_path.read_bytes()).hexdigest() if ok else None,
    }


def _export_native_dermis(label, feature, need):
    """Evaluate the engine's actual Lookdev_UHM graph onto a 4K linear render target."""
    editor = u.MaterialEditingLibrary
    tools = u.AssetToolsHelpers.get_asset_tools()
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    folder = "/Game/TheGenieMH/Bake"
    source = u.load_asset("/MetaHumanCharacter/Lookdev_UHM/Skin/Material_Functions/" + label)
    # Both plugin switches default off. Only touch an isolated, disposable duplicate.
    _, name = tools.create_unique_asset_name(folder + "/" + label, "_TheGenie")
    function = tools.duplicate_asset(name, folder, source)
    assert function and function.get_path_name().startswith(folder + "/")
    switches = [
        e
        for e in editor.get_material_function_expressions(function)
        if isinstance(e, u.MaterialExpressionStaticSwitchParameter)
        and str(e.get_editor_property("parameter_name")) == feature
    ]
    if not switches:
        raise RuntimeError(f"Cannot enable {feature} on {label}")
    for switch in switches:
        assert switch.get_path_name().startswith(folder + "/")
        switch.set_editor_property("default_value", True)
    editor.update_material_function(function)
    m = tools.create_asset("M_Bake_" + name, folder, u.Material, u.MaterialFactoryNew())
    m.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)

    def node(cls, x):
        return editor.create_material_expression(m, cls, x, 0)

    def link(a, b, pin="", port=""):
        port = port or str(editor.get_material_expression_output_names(a)[0])
        pin = pin or str(editor.get_material_expression_input_names(b)[0])
        if not editor.connect_material_expressions(a, port, b, pin):
            raise RuntimeError(f"Missing link {port} -> {pin}")

    neutral = node(u.MaterialExpressionConstant3Vector, -1300)
    neutral.set_editor_property("constant", u.LinearColor(0, 0, 1, 0))
    make = node(u.MaterialExpressionMakeMaterialAttributes, -1100)
    link(neutral, make, "Normal")
    call = editor.create_material_function_call(m, function, -900, 0)
    link(make, call)
    split = node(u.MaterialExpressionBreakMaterialAttributes, -700)
    link(call, split)
    mul = node(u.MaterialExpressionMultiply, -500)
    mul.set_editor_property("const_b", 0.5)
    link(split, mul, port="Normal")
    add = node(u.MaterialExpressionAdd, -300)
    add.set_editor_property("const_b", 0.5)
    link(mul, add)
    assert editor.connect_material_property(add, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    errors = editor.recompile_material(m)
    if errors:
        raise RuntimeError(str(errors))
    textures = sorted(t.get_path_name() for t in editor.get_material_used_textures(m))
    assert need <= {p.rsplit(".", 1)[1] for p in textures}, textures
    rt = u.RenderingLibrary.create_render_target2d(world, 4096, 4096, u.TextureRenderTargetFormat.RTF_RGBA8)
    path = TEX_DIR / (label + "_4K.png")
    try:
        u.RenderingLibrary.draw_material_to_render_target(world, rt, m)
        u.RenderingLibrary.export_render_target(world, rt, str(TEX_DIR), path.name)
        data = path.read_bytes()
        size = struct.unpack_from(">II", data, 16)
        if size != (4096, 4096) or len(data) < 1024 * 1024:
            raise RuntimeError(f"Invalid {label} capture, {size}, {len(data)} bytes")
        return dict(
            src=source.get_path_name(),
            feature=feature,
            width_height=size,
            channels="RGB linear DX",
            textures=textures,
            sha256=hashlib.sha256(data).hexdigest(),
        )
    finally:
        u.RenderingLibrary.release_render_target2d(rt)


def main():
    project = Path(u.Paths.convert_relative_path_to_full(u.Paths.get_project_file_path())).resolve()
    if project != (Path(os.environ["TEMP"]) / "TempTheGenieMH/TempTheGenieMH.uproject").resolve():
        raise RuntimeError(f"Refusing to run in {project}")
    version = u.SystemLibrary.get_engine_version()
    if not version.startswith("5.9."):
        raise RuntimeError(version)
    breakdown = json.loads(BREAKDOWN_PATH.read_text(encoding="utf-8"))
    desired = breakdown["anatomy"]["metahuman_constraints"]

    subsys = u.get_editor_subsystem(u.MetaHumanCharacterEditorSubsystem)
    asset_tools = u.AssetToolsHelpers.get_asset_tools()
    ar = u.AssetRegistryHelpers.get_asset_registry()
    pkg_path = "/Game/TheGenieMH"
    asset_name = "MHC_TheGenie"

    mh = (
        u.load_asset(f"{pkg_path}/{asset_name}")
        if u.EditorAssetLibrary.does_asset_exist(f"{pkg_path}/{asset_name}")
        else None
    )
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
        "engine": version,
        "project": project.name,
        "native_lookdev_textures": {},
    }

    try:
        # 1. Apply exact anthropometric measurements in cm and normalized body sliders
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
        subsys.set_body_constraints(mh, updated)
        subsys.commit_body_state(mh)

        subsys.commit_face_state(mh)
        if report["applied_constraints"].keys() != desired.keys():
            raise RuntimeError(f"Incomplete measurements: {report}")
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

            for with_lods, fname in (
                (False, f"MetaHuman_{suffix}.fbx"),
                (True, f"MetaHuman_{suffix}_LODs.fbx"),
            ):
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

        # 3. Preserve the plugin's individual texture sources at their published resolutions.
        native_paths = {
            "MH_SkinMicroNormal": "/MetaHumanCharacter/Lookdev_UHM/Skin/Textures/T_SkinMicroNormal",
            "MH_SkinMicroCavity": "/MetaHumanCharacter/Lookdev_UHM/Skin/Textures/T_SkinMicroNormal_cavity",
            "MH_MicroDetail001_N": "/MetaHumanCharacter/Lookdev_UHM/Common/Textures/T_MicroDetail001_N",
            "MH_EyeVeins_D": "/MetaHumanCharacter/Lookdev_UHM/Eye/Textures/T_Veins_D",
            "MH_Iris001_01_D": "/MetaHumanCharacter/Lookdev_UHM/Eye/Textures/T_Iris001_01_D",
            "MH_Freckles_001": "/MetaHumanCharacter/Lookdev_UHM/Skin/Textures/T_Freckles_001",
            "MH_SkinAccent_001": "/MetaHumanCharacter/Lookdev_UHM/Skin/Textures/T_SkinAccentRegions_001",
            "MH_SkinAccent_002": "/MetaHumanCharacter/Lookdev_UHM/Skin/Textures/T_SkinAccentRegions_002",
            "MH_HandAdjustment": "/MetaHumanCharacter/Lookdev_UHM/Skin/Textures/Skin_Regions/T_HandAdjustment_Region",
            "MH_RegionNoises.1001": "/MetaHumanCharacter/Lookdev_UHM/Skin/Textures/Skin_Regions/Regular/T_region_noises_1",
            "MH_RegionNoises.1002": "/MetaHumanCharacter/Lookdev_UHM/Skin/Textures/Skin_Regions/Regular/T_region_noises_2",
            "MH_SkinMicro3_N": "/MetaHumanCharacter/Lookdev_UHM/Skin/Textures/T_SkinMicro3_N",
            "MH_SkinMicro3_CAV": "/MetaHumanCharacter/Lookdev_UHM/Skin/Textures/T_skinMicro3_CAV",
            "MH_EyeSclera_D": "/MetaHumanCharacter/Lookdev_UHM/Eye/Textures/T_EyeSclera_D",
            "MH_Iris_A_M": "/MetaHumanCharacter/Lookdev_UHM/Eye/Textures/Iris/T_Iris_A_M",
            "MH_Shared_Eye_AO": "/MetaHumanCharacter/Lookdev_UHM/Eye/Textures/T_Shared_Eye_AO",
        }
        for key in (
            "Neutral_Normal3C",
            "Nose_Normal3C",
            "Horizontal_Normal3C",
            "Vertical_Normal3C",
            "RegionMask",
        ):
            native_paths["MH_Pores_" + key] = (
                "/MetaHumanCharacter/Lookdev_UHM/Skin/Textures/Scalable_Normals/T_Pores_" + key
            )
        for name, asset_path in native_paths.items():
            t = u.EditorAssetLibrary.load_asset(asset_path)
            if t is not None:
                report["native_lookdev_textures"][name] = _export_tex(t, TEX_DIR / f"{name}.tga")
            else:
                report["native_lookdev_textures"][name] = "missing"
        report["native_dermis_4k"] = {
            "MF_Skin_ScalableNormals": _export_native_dermis(
                "MF_Skin_ScalableNormals",
                "Use Scalable Normals",
                {"T_Pores_" + kind + "_Normal3C" for kind in ("Nose", "Neutral", "Horizontal", "Vertical")}
                | {"T_Pores_PoreMask", "T_Pores_RegionMask", "T_Pores_FlowMap"},
            ),
            "MF_skin_microSkinDetails": _export_native_dermis(
                "MF_skin_microSkinDetails", "Use Micro Skin Details", {"T_SkinMicro3_N"}
            ),
        }
    finally:
        if subsys.is_object_added_for_editing(mh):
            subsys.remove_object_to_edit(mh)

    (OUT_DIR / "metahuman_export_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    if len(report["exported_fbx"]) != 6 or any(
        not isinstance(t, dict) or not t["ok"] or not t["exists"]
        for entries in ("exported_fbx", "native_lookdev_textures")
        for t in report[entries].values()
    ):
        raise RuntimeError("Incomplete MetaHuman export, inspect report")
    print("[THEGENIE_MH_EXPORT] DONE:", json.dumps(report["exported_fbx"]))


if __name__ == "__main__":
    main()
