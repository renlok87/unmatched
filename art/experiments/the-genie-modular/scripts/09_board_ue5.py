"""Import gameplay meshes only. Reuse the isolated Genie skeleton, motions, and materials."""

from pathlib import Path
import hashlib
import importlib
import json
import sys
import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import thegenie_contract as pc

studio = importlib.import_module("04_ue5_import_and_render")
mcu = studio.mcu
load = studio.load
EAL = u.EditorAssetLibrary
FBX = pc.BASE / "export/board/fbx"
BUILD = json.loads((pc.WORK / "board_build.json").read_bytes())


def main():
    assert pc.studio_packages() == json.loads((pc.WORK / "ue5_qa_audit.json").read_bytes())["packages"]
    assert BUILD["status"] == "PASS" and max(BUILD["triangles_including_base"].values()) <= 45000
    assert (
        BUILD["board_sha256"] == hashlib.sha256((pc.WORK / "TheGenie_Board.blend").read_bytes()).hexdigest()
    )
    mod = pc.board_block()
    source = load(pc.block()["bodyMeshPath"])
    skeleton = source.get_editor_property("skeleton")
    order = json.loads(pc.SLOT_ORDER.read_bytes())
    for key, path in pc.GAME_MESHES.items():
        f = FBX / (path.split("/")[-1] + ".fbx")
        assert hashlib.sha256(f.read_bytes()).hexdigest() == BUILD["fbx_sha256"][key], f
    mcu.ensure_dir(pc.BOARD)
    # A legacy FBX reimport can reuse a previous import transform. Start from
    # the exact, verified list of generated game meshes, never the master rig.
    existing = {p.split(".")[0] for p in EAL.list_assets(pc.BOARD, recursive=True, include_folder=False)}
    if not existing.issubset(set(pc.GAME_MESHES.values())):
        raise RuntimeError(f"Unexpected assets in {pc.BOARD}")
    for path in sorted(existing):
        refs = EAL.find_package_referencers_for_asset(path, False)
        if refs:
            raise RuntimeError((path, refs))
    for path in sorted(existing):
        if not EAL.delete_asset(path):
            raise RuntimeError(path)
    meshes = {}
    slots = {}
    for key, path in pc.GAME_MESHES.items():
        name = path.split("/")[-1]
        sk = name.startswith("SK_")
        task = u.AssetImportTask()
        task.filename = (FBX / (name + ".fbx")).as_posix()
        task.destination_path = pc.BOARD
        task.destination_name = name
        task.automated = True
        task.replace_existing = True
        task.replace_existing_settings = True
        task.save = False
        task.factory = u.FbxFactory()
        task.options = mcu.fbx_options(
            "skeletal" if sk else "static", skeleton=skeleton if sk else None, create_phys=False
        )
        u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
        obj = load(path)
        assert obj in task.get_objects(), (key, task.imported_object_paths)
        if sk:
            assert obj.get_editor_property("skeleton") == skeleton
            if key == "Body":
                obj.set_editor_property("physics_asset", source.get_editor_property("physics_asset"))
            assert mcu.ensure_lod0_lock(obj) == 1
        else:
            assert studio.ensure_sm_lod0_lock(obj) == 1
        materials = obj.get_editor_property("materials" if sk else "static_materials")
        slots[key] = [str(slot.get_editor_property("material_slot_name")) for slot in materials]
        assert slots[key] == order[name.removesuffix("_Board")], (name, slots[key])
        mcu.bind_base_mesh_materials(obj, [load(p) for p in mod["skins"][0]["materials"][key]])
        meshes[key] = obj
    props = {p.get_name(): p for p in (meshes["Lamp"], meshes["Jewels"])}
    yaw, sockets = mcu.install_real_skeletal_mesh_sockets(
        meshes["Body"], props, studio.FBX_DIR / "sockets_ue5.json", meshes["Lamp"].get_name(), "wide_x"
    )
    assert abs(yaw) < 0.25 and max(row["readback_error_cm"] for row in sockets.values()) <= 0.05, (
        yaw,
        sockets,
    )
    for key, obj in meshes.items():
        assert obj.get_path_name().split(".")[0] == pc.GAME_MESHES[key]
        assert EAL.save_loaded_asset(obj, only_if_is_dirty=False), key
    assert pc.studio_packages() == json.loads((pc.WORK / "ue5_qa_audit.json").read_bytes())["packages"]
    manifest = dict(
        meshes=pc.GAME_MESHES, slots=slots, board_sha256=BUILD["board_sha256"], fbx_sha256=BUILD["fbx_sha256"]
    )
    (pc.BASE / "contract/board_manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf8"
    )
    u.log("[Genie] PASS Board import")


if __name__ == "__main__":
    main()
