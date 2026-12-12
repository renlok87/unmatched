"""Create the project with CPython. Use UnrealEditor-Cmd -ExecutePythonScript (requires Slate)."""

import hashlib
import json
import os
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "contract/metahuman_export"
TEMP = Path(os.environ["TEMP"]).resolve() / "TempBruceLeeMH"
PROJECT = TEMP / "TempBruceLeeMH.uproject"
PACKAGE = "/Game/BruceLeeMH"
NAME = "MHC_BruceLee"
LOOK = "/MetaHumanCharacter/Lookdev_UHM/"
MAPS = {
    "MH_SkinMicroNormal": "Skin/Textures/T_SkinMicroNormal",
    "MH_SkinMicroCavity": "Skin/Textures/T_SkinMicroNormal_cavity",
    "MH_SkinMicro3_N": "Skin/Textures/T_SkinMicro3_N",
    "MH_SkinMicro3_CAV": "Skin/Textures/T_skinMicro3_CAV",
    "MH_MicroDetail001_N": "Common/Textures/T_MicroDetail001_N",
    "MH_SkinAccent_001": "Skin/Textures/T_SkinAccentRegions_001",
    "MH_SkinAccent_002": "Skin/Textures/T_SkinAccentRegions_002",
    "MH_RegionNoises": "Skin/Textures/Skin_Regions/T_region_noises",
    "MH_HandAdjustment": "Skin/Textures/Skin_Regions/T_HandAdjustment_Region",
    "MH_Freckles_001": "Skin/Textures/T_Freckles_001",
    "MH_EyeSclera_D": "Eye/Textures/T_EyeSclera_D",
    "MH_EyeVeins_D": "Eye/Textures/T_Veins_D",
    "MH_Iris_A_M": "Eye/Textures/Iris/T_Iris_A_M",
    "MH_Iris_A_N": "Eye/Textures/Iris/T_Iris_A_N",
    "MH_Shared_Eye_AO": "Eye/Textures/T_Shared_Eye_AO",
}
for suffix in ("Neutral_Normal3C", "Nose_Normal3C", "Horizontal_Normal3C", "Vertical_Normal3C", "RegionMask"):
    MAPS["MH_Pores_" + suffix] = "Skin/Textures/Scalable_Normals/T_Pores_" + suffix


def owned_project():
    marker = TEMP / ".bruce-export"
    return (
        TEMP.resolve() == TEMP
        and marker.resolve() == marker
        and marker.is_file()
        and marker.read_text(encoding="utf8") == str(ROOT)
        and PROJECT.resolve() == PROJECT
        and (TEMP / "Content").resolve() == TEMP / "Content"
    )


def prepare():
    if not TEMP.exists():
        TEMP.mkdir()
        (TEMP / ".bruce-export").write_text(str(ROOT), encoding="utf8")
    if not owned_project():
        raise RuntimeError(f"Unrecognized working directory: {TEMP}")
    (TEMP / "Content").mkdir(exist_ok=True)
    plugins = ["PythonScriptPlugin", "EditorScriptingUtilities", "MetaHumanCharacter"]
    project = {
        "FileVersion": 3,
        "EngineAssociation": "5.9",
        "Plugins": [{"Name": p, "Enabled": True} for p in plugins],
    }
    PROJECT.write_text(json.dumps(project, indent=2), encoding="utf8")
    print(PROJECT)


def fingerprint(file):
    return {
        "file": file.relative_to(OUT).as_posix(),
        "bytes": file.stat().st_size,
        "sha256": hashlib.sha256(file.read_bytes()).hexdigest(),
    }


def native_size(file):
    # blueprint_get_size_* can report the 32x32 streaming placeholder on a fresh import.
    with file.open("rb") as stream:
        data = stream.read(24)
    if file.suffix == ".tga":
        return list(struct.unpack_from("<HH", data, 12))
    return list(struct.unpack_from(">II", data, 16))


def export(obj, path, options=None):
    task = ue.AssetExportTask()
    task.object, task.filename = obj, str(path)
    task.automated = task.replace_identical = True
    task.prompt = False
    if options:
        task.options = options
    if not ue.Exporter.run_asset_export_task(task):
        raise RuntimeError("Unreal failed to export " + obj.get_path_name())
    files = sorted(path.parent.glob(path.stem + ".*" + path.suffix)) if not path.exists() else [path]
    if not files or not all(f.stat().st_size > 1024 for f in files):
        raise ValueError(f"Incomplete export {path}")
    return {"src": obj.get_path_name(), "files": [fingerprint(f) for f in files]}


def run():
    engine = ue.SystemLibrary.get_engine_version()
    actual = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.get_project_file_path())).resolve()
    if not owned_project() or actual != PROJECT or not engine.startswith("5.9."):
        raise RuntimeError(f"Expected UE 5.9 and {PROJECT}, got {engine} and {actual}")
    (OUT / "textures").mkdir(exist_ok=True, parents=True)
    contract = json.loads((OUT.parent / "character_breakdown.json").read_text(encoding="utf8"))
    targets = contract["anatomy"]["metahuman_constraints"]
    editor = ue.get_editor_subsystem(ue.MetaHumanCharacterEditorSubsystem)
    assets = ue.EditorAssetLibrary
    path = f"{PACKAGE}/{NAME}"
    if assets.does_asset_exist(path):
        character = assets.load_asset(path)
    else:
        character = ue.AssetToolsHelpers.get_asset_tools().create_asset(
            NAME, PACKAGE, ue.MetaHumanCharacter, ue.new_object(type=ue.MetaHumanCharacterFactoryNew)
        )
    if not character or not editor.try_add_object_to_edit(character):
        raise RuntimeError("Could not start a MetaHuman edit")
    report = {
        "engine": engine,
        "project": PROJECT.name,
        "source": character.get_path_name(),
        "applied_constraints": {},
        "exported_fbx": {},
        "native_lookdev_textures": {},
    }
    try:
        values = list(editor.get_body_constraints(character))
        for value in values:
            key = str(value.name).lower().replace(" ", "_")
            if key in targets:
                goal = targets[key]
                if not value.min_measurement <= goal <= value.max_measurement:
                    raise ValueError(f"{key} {goal} outside {value.min_measurement}..{value.max_measurement}")
                value.is_active, value.target_measurement = True, goal
                report["applied_constraints"][key] = round(value.target_measurement, 4)
        if set(targets) != set(report["applied_constraints"]):
            raise ValueError(set(targets) - set(report["applied_constraints"]))
        editor.set_body_constraints(character, values)
        editor.commit_body_state(character)
        editor.commit_face_state(character)
        params = ue.MetaHumanGeometryExportParams()
        params.project_path = PACKAGE
        params.head_skeletal_mesh = params.body_skeletal_mesh = params.full_body_skeletal_mesh = True
        params.overwrite_existing_assets = True
        ue.MetaHumanCharacterExportBlueprintLibrary.export_geometry(character, params)
        for label in ("Head", "Body", "FullBody"):
            sk = assets.load_asset(path + "_" + label)
            if not isinstance(sk, ue.SkeletalMesh):
                raise RuntimeError(f"No {label} mesh")
            options = ue.FbxExportOption()
            options.ascii = False
            options.export_morph_targets = options.level_of_detail = True
            fn = f"MetaHuman_{label}_LODs.fbx"
            report["exported_fbx"][fn] = export(sk, OUT / fn, options)
            print("[BruceLee] exported", fn, flush=True)
        sources = {label: LOOK + src for label, src in MAPS.items()}
        sources["MH_Lashes"] = "/MetaHumanCharacter/Textures/Eyelashes/T_Eyelashes_S_Fine_Coverage"
        for label, src in sources.items():
            tex = assets.load_asset(src)
            if not tex:
                raise RuntimeError("Missing native texture " + src)
            extension = ".png" if label == "MH_Iris_A_N" else ".tga"
            item = export(tex, OUT / "textures" / (label + extension))
            item["size"] = native_size(OUT / item["files"][0]["file"])
            report["native_lookdev_textures"][label] = item
            print("[BruceLee]", label, item["size"], flush=True)
    finally:
        editor.remove_object_to_edit(character)
    (OUT / "metahuman_export_report.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    print("[BruceLee] MetaHuman export complete")


if __name__ == "__main__":
    try:
        import unreal as ue
    except ModuleNotFoundError:
        prepare()
    else:
        run()
