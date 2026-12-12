"""Read back the saved game packages without touching the original showcase."""

import sys
import json
import hashlib
import importlib
from pathlib import Path

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import thegenie_contract as pc

sys.path.insert(0, str(pc.ROOT / "tools/art/acceptance"))
import metahuman_budget

qa = importlib.import_module("07_verify_thegenie_live_ue5")
EAL = u.EditorAssetLibrary


def require(value, detail):
    if not value:
        raise ValueError(detail)


def checked(path):
    obj = u.load_asset(path)
    assert obj and obj.get_path_name().split(".")[0] == path, path
    return obj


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
            actor = u.EditorLevelLibrary.spawn_actor_from_class(
                u.SkeletalMeshActor, u.Vector(0, 0, 0), u.Rotator()
            )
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
                    u.MathLibrary.transform_direction(bone, axis)
                    - u.MathLibrary.transform_direction(other, axis)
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


def main():
    master = json.loads((pc.WORK / "ue5_qa_audit.json").read_bytes())
    build = json.loads((pc.WORK / "board_build.json").read_bytes())
    manifest = json.loads((pc.BASE / "contract/board_manifest.json").read_bytes())
    mod = pc.board_block()
    assert manifest["meshes"] == pc.GAME_MESHES
    assert manifest["board_sha256"] == build["board_sha256"] and manifest["fbx_sha256"] == build["fbx_sha256"]
    assert pc.studio_packages() == master["packages"]
    body = checked(mod["bodyMeshPath"])
    original = checked(pc.block()["bodyMeshPath"])
    skeleton = original.get_editor_property("skeleton")
    assert body.get_editor_property("physics_asset") == original.get_editor_property("physics_asset")
    bind = compare_reference_pose(original, body)
    paths = pc.refs(mod)
    for path in paths:
        checked(path)
    counts = {}
    for key, path in pc.GAME_MESHES.items():
        obj = checked(path)
        sk = isinstance(obj, u.SkeletalMesh)
        if sk:
            assert obj.get_editor_property("skeleton") == skeleton
        else:
            assert isinstance(obj, u.StaticMesh)
        mats = obj.get_editor_property("materials" if sk else "static_materials")
        assert [str(m.get_editor_property("material_slot_name")) for m in mats] == manifest["slots"][key]
        row = numbers(path)
        assert row["lods"] == 1 and row["vertices"] > 0
        assert 0.98 * build["meshes"][key]["tris"] <= row["triangles"] <= build["meshes"][key]["tris"], (
            key,
            row,
        )
        counts[key] = row
    ped = checked(mod["pedestalMeshPath"])
    bb = ped.get_bounding_box()
    assert abs(bb.min.z) < 0.05 and abs(bb.max.z - 21) < 0.05
    parts = {item["id"]: checked(item["meshPath"]) for item in mod["parts"]}
    socket = qa._verify_live_sockets(body)
    runtime = qa._verify_live_skin_and_cpd_runtime(body, parts, ped, mod)
    seq = checked(mod["clips"]["LungeAttack"])
    (notify,) = [
        x for x in u.AnimationLibrary.get_animation_notify_events(seq) if str(x.notify_name) == "Contact"
    ]
    assert isinstance(notify.get_editor_property("notify"), u.S08ContactAnimNotify)
    assert abs(qa._read_notify_trigger_time_strict(seq, notify) - 7 / 24) < 0.0001
    frames = master["frames_at_24fps"]
    for name, path in mod["clips"].items():
        anim = checked(path)
        assert (
            anim.get_editor_property("skeleton") == skeleton
            and u.AnimationLibrary.get_num_frames(anim) == frames[name]
        )
    motion = qa._verify_animation_samples(body, mod, frames)
    result = metahuman_budget.evaluate({**pc.SPEC, "skins": mod["skins"]}, counts)
    base = result["base"]
    skins = {
        k: dict(figure=n, base=base, visible_triangles=n + base)
        for k, n in result["triangles_by_skin"].items()
    }
    assert base <= 2500 and all(s["visible_triangles"] <= 45000 for s in skins.values())
    report = dict(
        status="PASS",
        engine=u.SystemLibrary.get_engine_version(),
        board_sha256=manifest["board_sha256"],
        runtime_sha256=hashlib.sha256(
            json.dumps(mod, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
        ).hexdigest(),
        meshes=counts,
        skins=skins,
        reference_pose=bind,
        runtime=runtime,
        sockets=socket,
        motion_readback=motion,
        frames_at_24fps=frames,
        contact_frame=7,
        dependencies=len(paths),
        packages=pc.board_packages(),
    )
    (pc.WORK / "board_unreal.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
    u.log(f"[Genie] PASS Board {skins} {bind}")


if __name__ == "__main__":
    main()
