"""Import Bruce Lee's compact match LOD0s. A second process audits the saved assets."""

import importlib
import json
import os
from pathlib import Path
import re
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[4] / ".agents/skills/character-model-polish/scripts"))
import modular_common_ue5 as mc
from ensemble import ROOT, UE_ROOT, MESHES, PARTS, CLIPS, resolve, instance, triangle_budget
from live import asset, project, protect, FBX
from match_manifest import (
    BOARD,
    CONTENT,
    HERO,
    MANIFEST,
    MESHES_GAME,
    PROFILE,
    WORK,
    check_fit,
    compose,
    get,
    packed,
    published_board,
    require,
    sha,
    totals,
)

AUDITOR = importlib.import_module("07_verify_bruce_lee_live_ue5")
SRC = ROOT / "export/board"
TAG = "BruceLeeBoardSource"
LOG = ROOT / "scratch/board-opt/ue_board_import.log"


def save(path, content):
    path.write_text(
        json.dumps(content, ensure_ascii=False, allow_nan=False, indent=2) + "\n",
        encoding="utf8",
        newline="\n",
    )


def slots(obj):
    attr = "materials" if isinstance(obj, u.SkeletalMesh) else "static_materials"
    return list(obj.get_editor_property(attr))


def slot_name(slot):
    return str(slot.get_editor_property("material_slot_name")).removeprefix("BL_")


def imported_slots(mesh, expected):
    names = [slot_name(s) for s in slots(mesh)]
    require(
        sorted(names) == sorted(expected) and len(names) == len(set(names)),
        "Missing or repeated slot on " + mesh.get_name() + ": " + str(names),
    )
    return names


def import_scene(export, rig):
    library = u.EditorAssetLibrary
    if not library.does_directory_exist(BOARD):
        require(library.make_directory(BOARD), "Board directory")
    for key, path in MESHES_GAME.items():
        data = export["meshes"][key]
        source = SRC / (data["name"] + ".fbx")
        digest = sha(source)
        require(digest == export["fbx_sha256"][data["name"]], "Stale FBX " + key)
        sk = key != "Pedestal"
        if library.does_asset_exist(path):
            require(library.get_metadata_tag(asset(path), TAG), "Unexpected existing file " + path)
        task = u.AssetImportTask()
        task.filename = source.as_posix()
        task.destination_path = BOARD
        task.destination_name = path.rsplit("/", 1)[1]
        task.automated = True
        task.replace_existing = True
        task.replace_existing_settings = True
        task.factory = u.FbxFactory()
        task.options = mc.fbx_options(
            "skeletal" if sk else "static", skeleton=rig if sk else None, create_phys=False
        )
        # Only save the new mesh. The studio rig and sequences remain immutable.
        task.save = False
        u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
        model = asset(path, u.SkeletalMesh if sk else u.StaticMesh)
        require(model in task.get_objects(), "Import redirected " + key)
        library.set_metadata_tag(model, TAG, digest)
        if sk:
            require(model.get_editor_property("skeleton") == rig, "Unbound part " + key)
            require(mc.ensure_lod0_lock(model) == 1, "Extra skeletal LOD " + key)
        else:
            system = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
            if system.get_lod_count(model) > 1:
                system.remove_lods(model)
        names = imported_slots(model, data["slots"])
        material = [asset(instance(resolve(n, "classic")), u.MaterialInstanceConstant) for n in names]
        mc.bind_base_mesh_materials(model, material)
        if key == "Body":
            _, sockets = mc.install_real_skeletal_mesh_sockets(model, {}, FBX / "sockets_ue5.json")
            require(sockets["hand.R"]["readback_error_cm"] == 0, "Socket change")
        require(library.save_loaded_asset(model, only_if_is_dirty=False), "Could not save " + path)
        u.log("Bruce Lee Board imported " + key)
    u.log("Bruce Lee Board import finished")


def cold_read(export, rig):
    registry = u.AssetRegistryHelpers.get_asset_registry()
    registry.scan_paths_synchronous([BOARD], force_rescan=True)
    info = {
        str(e.asset_name): e
        for e in registry.get_assets_by_path(u.Name(BOARD), recursive=False, include_only_on_disk_assets=True)
    }
    disk = {p.name for p in (HERO / "Board").iterdir()}
    require(
        disk == {Path(p).name + ".uasset" for p in MESHES_GAME.values()} and len(info) == 10,
        "Board package inventory",
    )
    raw = LOG.read_text(encoding="utf8", errors="replace")
    valid = re.findall(r"LogFbx: Valid bind pose for Pose \(([^)]+)\) - (SK_BruceLee_\w+)", raw)
    poses = {mesh: pose for pose, mesh in valid}
    require(
        len(valid) == 9
        and set(poses) == set(export["bind_pose"])
        and all(v.startswith(k) for k, v in poses.items())
        and not re.search(r"LogFbx: .*Not valid bind pose .* - Node SK_BruceLee_", raw),
        "Missing native pose " + str(valid),
    )
    assets = {}
    measurements = {}
    mats = {}
    opts = u.AssetRegistryDependencyOptions(include_hard_package_references=True)
    for key, path in MESHES_GAME.items():
        sk = key != "Pedestal"
        obj = asset(path, u.SkeletalMesh if sk else u.StaticMesh)
        require(obj.get_path_name().split(".")[0] == path, "Unexpected redirector")
        rec = export["meshes"][key]
        require(
            u.EditorAssetLibrary.get_metadata_tag(obj, TAG) == export["fbx_sha256"][rec["name"]],
            "Stale mesh " + key,
        )
        count = int(require(info[obj.get_name()].get_tag_value("Triangles"), key + " triangle tag"))
        lod = u.get_editor_subsystem(
            u.SkeletalMeshEditorSubsystem if sk else u.StaticMeshEditorSubsystem
        ).get_lod_count(obj)
        require(
            count == rec["tris"] and lod == 1, f"UE changed {key} {count} vs {rec['tris']}, LOD count {lod}"
        )
        if sk:
            require(obj.get_editor_property("skeleton") == rig, key + " skeleton")
        names = imported_slots(obj, rec["slots"])
        for s in slots(obj):
            material = s.get_editor_property("material_interface")
            default = instance(resolve(slot_name(s), "classic"))
            require(
                material == asset(default, u.MaterialInstanceConstant),
                "Fallback material " + key + " " + default,
            )
        deps = sorted(
            str(d) for d in registry.get_dependencies(u.Name(path), opts) or [] if str(d).startswith("/Game/")
        )
        require(
            deps and all(p.startswith(UE_ROOT + "/") for p in deps),
            key + " external game assets " + str(deps),
        )
        measurements[key] = {
            "path": path,
            "triangles": count,
            "slots": names,
            "lod_count": lod,
            "hard_dependencies": deps,
            "sha256": sha(CONTENT / (path[6:] + ".uasset")),
        }
        assets[key] = obj
    costs = triangle_budget(measurements)
    require(costs == export["budget"], "Unexpected UE geometry cost")
    config = compose(export, {k: d["slots"] for k, d in measurements.items()})
    for skin in config["skins"]:
        for group in skin["materials"].values():
            for path in group:
                mats[path] = asset(path, u.MaterialInstanceConstant)
    skin_meshes = {k: assets[k] for k in ["Body", *PARTS]}
    runtime = AUDITOR.exercise(skin_meshes, assets["Pedestal"], config, mats)
    box = assets["Pedestal"].get_bounding_box()
    base = [round(box.min.z, 3), round(box.max.z, 3)]
    require(base == [0.0, 21.0], "Wrong base height")
    qa = get("blend_qa_audit.json")
    clips = {
        k: AUDITOR.verify_animation(
            asset(config["clips"]["Walk" if k == "WalkCycle" else k], u.AnimSequence),
            k,
            qa["clips"][k],
            rig,
            assets["Body"],
        )
        for k in CLIPS
    }
    require(clips["LungeAttack"]["contact_frame"] == 7, "Contact moved")
    manifest = {
        "profile": PROFILE,
        "board_sha256": export["board_sha256"],
        "meshes": MESHES_GAME,
        "skeleton": rig.get_path_name(),
    }
    save(MANIFEST, manifest)
    save(WORK / "board_runtime.json", config)
    data = {
        "hero": "BruceLee",
        "engine": u.SystemLibrary.get_engine_version(),
        "status": "PASS",
        "p0": 0,
        "board_sha256": export["board_sha256"],
        "blender_sha256": sha(WORK / "board_blender.json"),
        "manifest_sha256": sha(MANIFEST),
        "runtime_sha256": packed(config),
        "native_bind_poses": poses,
        "meshes": measurements,
        "skins": totals(costs),
        "optional_dragon_wraps": costs["optional_dragon_wraps"] + costs["base"],
        "scale": 87.999 / config["boundsTopUU"],
        "pedestal_z_cm": base,
        "runtime": runtime,
        "clips": clips,
    }
    save(WORK / "board_unreal.json", data)
    require(published_board() == config, "Runtime bindings")
    u.log("Bruce Lee Board PASS " + str(data["skins"]))


def check_studio():
    for name, digest in get("ue5_qa_audit.json")["package_sha256"].items():
        require(sha(HERO / name) == digest, "Studio modified " + name)


def main():
    project()
    previous = protect()
    check_studio()
    export = get("board_blender.json")
    check_fit(export)
    require(sha(WORK / "bruce_lee_board.blend") == export["board_sha256"], "Wrong Blender file")
    rig = asset(MESHES + "/SK_BruceLee_Body_Skeleton", u.Skeleton)
    mode = os.environ.get("BRUCE_BOARD_MODE", "check")
    require(mode in {"import", "check"}, "Unsupported board mode")
    if mode == "import":
        import_scene(export, rig)
    else:
        cold_read(export, rig)
    check_studio()
    require(protect() == previous, "Unrelated writes")


if __name__ == "__main__":
    main()
