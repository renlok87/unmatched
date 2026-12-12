"""Import the game's LOD0 set and verify it after re-opening UE. Never save the source assets."""

from pathlib import Path
import hashlib
import importlib
import json
import os
import sys
import traceback

import unreal as u

S = Path(__file__).resolve().parent
sys.path[:0] = [str(S), str(S.parents[3] / ".agents/skills/character-model-polish/scripts")]
from lookdev import BASE, DATA
import board_validation as checks
from ue_content import ROOT, MODULES, EAL, checked, package, slot_order, SOCKET
from ue_grip import check_axes
import modular_common_ue5 as mcu

sync = importlib.import_module("06_sync_s08_heroes_v2")
qa = importlib.import_module("07_verify_huntsman_live_ue5")
BOARD = ROOT + "/Board"
FBX = BASE / "export/board/fbx"
DOC = sync.read_json("contract/ue_manifest.json")
BUILD = sync.read_json("work/board_build.json")
SOCKET_FILE = BASE / "contract/sockets_ue5.json"
RESULT = BASE / "contract/board_manifest.json"
SEAL = BASE / "work/board_unreal.json"


def save(path, payload):
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def require(value, detail):
    if not value:
        raise RuntimeError(str(detail))


def import_one(part, skeleton):
    name = MODULES[part] + "_Board"
    role = "skeletal" if name.startswith("SK_") else "static"
    src = FBX / (name + ".fbx")
    require(src.is_file() and hashlib.sha256(src.read_bytes()).hexdigest() == BUILD["fbx_sha256"][part], src)
    task = u.AssetImportTask()
    task.filename = src.as_posix()
    task.destination_path = BOARD
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = False
    task.factory = u.FbxFactory()
    options = mcu.fbx_options(role, skeleton=skeleton if role == "skeletal" else None, create_phys=False)
    # The source skeleton was authored in +Y. A second import rotation would
    # change the board bind pose by 90 degrees relative to its seven sequences.
    settings = options.get_editor_property(role + "_mesh_import_data")
    settings.set_editor_property("import_rotation", u.Rotator(pitch=0, yaw=0, roll=0))
    task.options = options
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    obj = checked(BOARD + "/" + name)
    require(obj in task.get_objects(), (part, "stale FBX", task.imported_object_paths))
    if role == "skeletal":
        require(obj.get_editor_property("skeleton") == skeleton, name)
        if part == "Body":
            original = checked(DOC["meshes"]["Body"])
            physics = original.get_editor_property("physics_asset")
            require(physics and package(physics).startswith(ROOT + "/Meshes/"), name)
            obj.set_editor_property("physics_asset", physics)
        require(mcu.ensure_lod0_lock(obj) == 1, name)
    else:
        sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
        if sub.get_lod_count(obj) > 1:
            sub.remove_lods(obj)
        require(sub.get_lod_count(obj) == 1, name)
    return obj


def remap(materials, slots):
    return {part: [materials[part][DOC["slots"][part].index(key)] for key in keys] for part, keys in slots.items()}


def import_board():
    if not EAL.does_directory_exist(BOARD):
        EAL.make_directory(BOARD)
    # Preflight every input before asking Interchange to update any package.
    for part, mesh in MODULES.items():
        source = FBX / (mesh + "_Board.fbx")
        require(
            source.is_file() and hashlib.sha256(source.read_bytes()).hexdigest() == BUILD["fbx_sha256"][part],
            source,
        )
    skeleton = checked(DOC["skeleton"])
    meshes, slots = {}, {}
    for part in MODULES:
        obj = import_one(part, skeleton)
        slots[part] = slot_order(obj, BUILD["meshes"][part]["materials"], trim_unreferenced=True)
        meshes[part] = obj
    targets = {k: remap(v, slots) for k, v in DOC["materials"].items()}
    for part, obj in meshes.items():
        mcu.bind_base_mesh_materials(obj, [checked(p) for p in targets["classic"][part]])
    body, prop = meshes["Body"], meshes["Axe"]
    yaw, sockets = mcu.install_real_skeletal_mesh_sockets(
        body, {prop.get_name(): prop}, SOCKET_FILE, compass_prop_name=prop.get_name(), compass_expect="wide_x"
    )
    require(abs(DOC["forward_yaw"] - yaw) < 0.01 and sockets[SOCKET]["readback_error_cm"] <= 0.0001, (yaw, sockets))
    check_axes(body, prop, sync.read_json("contract/sockets_ue5.json")[SOCKET], write=True)
    mcu.save_asset(body)
    for part, obj in meshes.items():
        require(package(obj) == BOARD + "/" + MODULES[part] + "_Board", part)
        require(EAL.save_loaded_asset(obj, only_if_is_dirty=False), part)
    save(
        RESULT,
        dict(
            meshes={p: package(obj) for p, obj in meshes.items()},
            slots=slots,
            board_sha256=BUILD["board_sha256"],
            fbx_sha256=BUILD["fbx_sha256"],
        ),
    )
    u.log("[H17_GAME] Board import complete")


def numbers(path):
    obj = checked(path)
    if isinstance(obj, u.StaticMesh):
        sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
        return dict(
            triangles=obj.get_num_triangles(0), vertices=obj.get_num_vertices(0), lods=sub.get_lod_count(obj)
        )
    info = EAL.find_asset_data(path)
    require(info.is_valid(), path)

    def read(tag):
        raw = info.get_tag_value(tag)
        require(raw is not None and str(raw).isnumeric(), (path, tag, raw))
        return int(raw)

    return dict(triangles=read("Triangles"), vertices=read("Vertices"), lods=read("LODs"))


def compare_reference_pose(old, board):
    """Check all 69 bone transforms against the live studio leader, not just their names."""
    actors = []
    maps = []
    try:
        for mesh in (old, board):
            actor = u.EditorLevelLibrary.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 0), u.Rotator())
            actors.append(actor)
            component = actor.skeletal_mesh_component
            component.set_skeletal_mesh_asset(mesh)
            require(component.get_num_bones() == 69, "Unexpected reference hierarchy")
            names = [component.get_bone_name(i) for i in range(69)]
            maps.append(
                {
                    str(name): component.get_socket_transform(name, u.RelativeTransformSpace.RTS_COMPONENT)
                    for name in names
                }
            )
        high, current = maps
        require(list(high) == list(current) and len(current) == 69, "Changed bone order")
        errors = []
        for name, bone in high.items():
            other = current[name]
            distance = (bone.translation - other.translation).length()
            axis_error = max(
                (
                    u.MathLibrary.transform_direction(bone, axis) - u.MathLibrary.transform_direction(other, axis)
                ).length()
                for axis in [u.Vector(1, 0, 0), u.Vector(0, 1, 0), u.Vector(0, 0, 1)]
            )
            errors.append((distance, axis_error, (bone.scale3d - other.scale3d).length()))
        distance, rotation, scale = map(max, zip(*errors))
        require(distance < 0.001 and rotation < 0.0001 and scale < 0.0001, (distance, rotation, scale))
        return dict(bones=69, max_delta_cm=distance, max_basis_error=rotation, max_scale_error=scale)
    finally:
        for actor in actors:
            actor.destroy_actor()


def verify(originals):
    source = sync.read_json("contract/board_manifest.json")
    checks.layout(DOC, source)
    require(
        source["board_sha256"] == BUILD["board_sha256"] and source["fbx_sha256"] == BUILD["fbx_sha256"],
        "Re-import the current Blender output first",
    )
    skeleton = checked(DOC["skeleton"])
    mesh_by_key, metrics = {}, {}
    for part, path in source["meshes"].items():
        require(path == BOARD + "/" + MODULES[part] + "_Board", path)
        ob = checked(path)
        stats = numbers(path)
        high = numbers(DOC["meshes"][part])
        stats["original_triangles"] = high["triangles"]
        stats["original_vertices"] = high["vertices"]
        stats["blender_triangles"] = BUILD["meshes"][part]["triangles"]
        require(
            stats["lods"] == 1
            and 0.975 * stats["blender_triangles"] <= stats["triangles"] <= stats["blender_triangles"],
            (path, stats),
        )
        require(stats["triangles"] < high["triangles"], (part, stats))
        if MODULES[part].startswith("SK_"):
            require(isinstance(ob, u.SkeletalMesh) and ob.get_editor_property("skeleton") == skeleton, path)
            if part == "Body":
                require(
                    ob.get_editor_property("physics_asset")
                    == checked(DOC["meshes"][part]).get_editor_property("physics_asset"),
                    path,
                )
            sub = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
            sections = sub.get_num_sections(ob, 0)
            used = {sub.get_lod_material_slot(ob, 0, i) for i in range(sections)}
            require(used == set(range(len(source["slots"][part]))), (part, used))
        else:
            require(isinstance(ob, u.StaticMesh), path)
            sections = ob.get_num_sections(0)
        stats["sections"] = int(sections)
        require(slot_order(ob, BUILD["meshes"][part]["materials"]) == source["slots"][part], path)
        require(sections == len(source["slots"][part]), (path, sections))
        mesh_by_key[part], metrics[part] = ob, stats
        u.log(f"[H17_GAME] {part} {stats}")
    bind = compare_reference_pose(checked(DOC["meshes"]["Body"]), mesh_by_key["Body"])
    sockets = qa._verify_live_sockets(mesh_by_key["Body"])
    axes = check_axes(mesh_by_key["Body"], mesh_by_key["Axe"], sync.read_json("contract/sockets_ue5.json")[SOCKET])
    mod = sync.runtime(DOC)
    require(mod["bodyMeshPath"] == source["meshes"]["Body"], "Wrong runtime model")
    wardrobe = qa.runtime_skin_test(mesh_by_key, mod)
    skins = {}
    for skin, row in wardrobe["skins_tested"].items():
        visible = row["visible"]
        require(set(visible) == set(MODULES) - set(DATA["skins"][skin]["hiddenParts"]), visible)
        total = sum(metrics[p]["triangles"] for p in visible)
        base = metrics["Pedestal"]["triangles"]
        previous = sum(metrics[p]["original_triangles"] for p in visible)
        require(0 < total <= checks.MAX_TOTAL and 0 < base <= checks.MAX_BASE, (skin, total, base))
        skins[skin] = dict(
            figure=total - base,
            base=base,
            visible_triangles=total,
            original=previous,
            reduction_percent=round((1 - total / previous) * 100, 3),
            sections=sum(metrics[p]["sections"] for p in visible),
            vertices=sum(metrics[p]["vertices"] for p in visible),
        )
    require(len(skins) == 3 and len(mod["clips"]) == 7, "Runtime incomplete")
    for clip in mod["clips"].values():
        require(checked(clip).get_editor_property("skeleton") == skeleton, clip)
    dependencies = qa.verify_dependencies()
    require(not dependencies["foreign_game_references"], dependencies)
    report = dict(
        status="PASS",
        engine=u.SystemLibrary.get_engine_version(),
        source_sha256=BUILD["source_sha256"],
        board_sha256=BUILD["board_sha256"],
        delivery=sync.board_checksums(),
        runtime_sha256=checks.runtime_hash(mod),
        skeleton=DOC["skeleton"],
        meshes=metrics,
        skins=skins,
        socket=sockets,
        reference_pose=bind,
        axes=axes,
        wardrobe=wardrobe,
        dependencies=dependencies,
    )
    checks.readback(report, BUILD, source, mod, DOC, originals)
    return report


if __name__ == "__main__":
    try:
        require(u.SystemLibrary.get_engine_version().startswith("5.9."), "UE 5.9 expected")
        originals = checks.build_result(
            BUILD,
            sync.read_json("work/master_readback.json"),
            sync.read_json("work/board_clearance.json"),
            sync.read_json("work/blend_qa_audit.json"),
        )
        before = sync.delivery_checksums(game_only=True)
        require(
            before["ue"] == sync.read_json("work/ue5_qa_audit.json")["delivery"]["ue"],
            "Original UE packages changed",
        )
        report = None
        if os.environ.get("H17_IMPORT_BOARD") == "1":
            import_board()
        else:
            preexisting = sync.board_checksums()
            report = verify(originals)
            require(report["delivery"] == preexisting, "Verification modified the game mesh packages")
        require(sync.delivery_checksums(game_only=True) == before, "Source assets were modified")
        if report is not None:
            save(SEAL, report)
            u.log(f"[H17_GAME] Readback PASS {report['skins']}")
        u.log("[H17_GAME] SUCCESS")
    except Exception:
        u.log_error(traceback.format_exc())
        raise
