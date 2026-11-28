"""Install the articulated roster casts and stings in the intended worktree."""

import json
from pathlib import Path
import shutil
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
from import_cobble_and_fog_casts_ue import RECIPE, IMPORT_OPTIONS, checked_source, import_asset, run

KEYS = ("SunWukong", "SunWukongClone", "HarryHoudini", "BessHoudini", "TheGenie")


def use_shared_cast(sources):
    original = sources / "SunWukong"
    clones = sources / "SunWukongClone"
    clones.mkdir(exist_ok=True)
    report = original / "motion-report.json"
    for filename in json.loads(report.read_text(encoding="utf-8"))["clips"]:
        shutil.copyfile(original / f"AM_SunWukong_{filename}.fbx", clones / f"AM_SunWukongClone_{filename}.fbx")
    shutil.copyfile(original / "SK_SunWukong_TabletopMetal.fbx", clones / "SK_SunWukongClone_TabletopMetal.fbx")
    shutil.copyfile(report, clones / report.name)


def import_showcases(sources):
    report = json.loads((sources / "showcase-report.json").read_text(encoding="utf-8"))
    installed = {}
    for key, item in report.items():
        source = checked_source(sources / item["file"], item["sha256"])
        destination = f"/Game/PipelineCandidates/{key}/HPLD"
        mesh = import_asset(source, f"{destination}/{source.stem}", IMPORT_OPTIONS("base", None))
        if not isinstance(mesh, u.StaticMesh) or mesh.get_num_triangles(0) < 100_000:
            raise RuntimeError(f"{key} showcase mesh did not retain high detail")
        settings = mesh.get_editor_property("nanite_settings")
        settings.set_editor_property("enabled", True)
        mesh.set_editor_property("nanite_settings", settings)
        materials = mesh.get_editor_property("static_materials")
        if len(materials) != 1:
            raise RuntimeError(f"{key} showcase should have a single silver material slot")
        slot = u.StaticMaterial()
        slot.set_editor_property("material_slot_name", "MAT_tripo_part_0")
        material_paths = {}
        for look in ("P1", "P2"):
            target = f"{destination}/Materials/MI_{key}_HP_tripo_part_0_{look}"
            if u.EditorAssetLibrary.does_asset_exist(target):
                instance = RECIPE["required_asset"](target, u.MaterialInstanceConstant)
            else:
                instance = RECIPE["duplicate"](RECIPE["material_path"](key, look), target, u.MaterialInstanceConstant)
            material_paths[look] = instance.get_path_name()
            RECIPE["save"](instance)
            if look == "P1":
                slot.set_editor_property("material_interface", instance)
        mesh.set_editor_property("static_materials", [slot])
        RECIPE["save"](mesh)
        installed[key] = {**item, "mesh": mesh.get_path_name(), "lod0Triangles": mesh.get_num_triangles(0),
                          "materials": material_paths}
    (sources / "ue-showcase-readback.json").write_text(json.dumps(installed, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    path = Path(sys.argv[1])
    root = Path(sys.argv[2])
    RECIPE["checked_project"](str(root))
    use_shared_cast(path)
    run(path, str(root), keys=KEYS, shared_skeleton=("SunWukongClone",), bounds_tolerance=.025)
    import_showcases(path / "showcases")
