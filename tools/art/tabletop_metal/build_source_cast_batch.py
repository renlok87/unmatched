"""Export batch 03 tabletop casts from pinned project source meshes.

Run in background Blender with -- --source-root <original checkout>
--out-dir <output directory> and optionally --key <one of the four figure keys>.
The dedicated root and static Idle carry each cast in the Unreal board viewer.
"""

import argparse
import json
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_merlin_cast_preview as preview  # noqa: E402

PRESET = preview.REPO / "blender/_tools/presets/UM_FBX_v1.json"
IDLE_FPS = 24
IDLE_FRAMES = IDLE_FPS + 1
CASTS = {
    "Patroclus": {
        "asset_id": "ASSET-PATROCLUS-001",
        "source": ("20261015-h2-tripo/source/patroclus-h2-tripo-e0b4d474-parts24.glb",
                   "18477a384a870befeff1d3f54f4c270f57435f508f8b3f670e9b440ea0f9f557"),
        "head": 4,
        "base": 1,
        "left_foot": (12, 22),
        "right_foot": (7, 23),
        "figure_top_uu": 43,
        "base_top_uu": 5,
    },
    "Sinbad": {
        "asset_id": "ASSET-SINBAD-001",
        "source": ("20261021-h2-lookdev/export/SK_Sinbad_H2LD.fbx",
                   "b3b2fb665346aa1dc1ed05d70457d70c6a4ab2415500ca395de7b79f7090adb3"),
        "base_source": ("20261021-h2-lookdev/export/SM_Sinbad_H2LD_Base.fbx",
                        "c6577f33b925d6eae21fd9a945b0a44847e4a69b4ccb9708ebb36730b0a26e6a"),
        "figure_top_uu": 55,
        "base_top_uu": 6,
    },
    "ThePorter": {
        "asset_id": "ASSET-THE-PORTER-001",
        "source": ("20261021-h2-tripo/source/the-porter-h2-tripo-5792cecb-parts18.glb",
                   "60fabe54e22e0b7da35305191fe87d827bfa59dc672c24ce1fd30eaee24b1579"),
        "head": 4,
        "base": 3,
        "left_foot": (7,),
        "right_foot": (6,),
        "figure_top_uu": 45,
        "base_top_uu": 5,
    },
    "SherlockHolmes": {
        "asset_id": "ASSET-SHERLOCK-HOLMES-001",
        "source": ("20261021-h2-lookdev-r4/export/SK_SherlockHolmes_H2LD.fbx",
                   "9a3a35f8d6563c65af7820bfb5763cf0bef5a7267c82d50860c90f585f5be0e7"),
        "base_source": ("20261021-h2-lookdev-r4/export/SM_SherlockHolmes_H2LD_Base.fbx",
                        "0bfb8853c4be9132f126be7c19bb8c1b92ad123202e894b41cb802aeb3fe0fe6"),
        "figure_top_uu": 55,
        "base_top_uu": 6,
    },
}


def source_path(args, spec, role):
    path, expected = spec[role]
    relative = Path("art/pipeline-candidates") / spec["asset_id"] / path
    local = preview.REPO / relative
    source = local if local.is_file() else args.source_root / relative
    actual = preview.core.sha256(source)
    if actual != expected:
        raise ValueError(f"Source checksum mismatch for {relative}: {actual} vs {expected}")
    return source, {"path": relative.as_posix(), "sha256": actual, "bytes": source.stat().st_size}


def native_meshes(scene, path, rotation):
    preview.core.import_fbx_into(scene, path)
    parts = {}
    for obj in list(scene.objects):
        if obj.type != "MESH" or not obj.data.polygons:
            continue
        transform = rotation.inverted() @ obj.matrix_world
        obj.data = obj.data.copy()
        obj.data.transform(transform)
        obj.parent = None
        obj.modifiers.clear()
        obj.vertex_groups.clear()
        obj.matrix_world = Matrix.Identity(4)
        parts[obj.name] = obj
    if not parts:
        raise ValueError(f"No meshes in {path}")
    return parts


def load_geometry(args, spec, scene, rotation):
    shape, source_info = source_path(args, spec, "source")
    sources = {"body": source_info}
    if shape.suffix.lower() == ".glb":
        parts = preview.import_parts(scene, shape)
        source_base = parts.pop(f"tripo_part_{spec['base']}")
        base_vertices = preview.points(source_base)
        head = preview.points(parts[f"tripo_part_{spec['head']}"])
    else:
        parts = native_meshes(scene, shape, rotation)
        base_path, sources["base"] = source_path(args, spec, "base_source")
        base_scene = bpy.data.scenes.new("Source pedestal")
        base_vertices = np.concatenate([
            preview.points(obj) for obj in native_meshes(base_scene, base_path, rotation).values()])
        head = max((preview.points(obj) for obj in parts.values()), key=lambda data: data[:, 2].max())
    base_bounds = preview.bounds(base_vertices)
    center = base_bounds.mean(axis=0)[:2]
    return parts, center, float(head[:, 2].max()), sources


def seat(parts, center, source_head_top, spec):
    positions = {key: preview.points(obj) for key, obj in parts.items()}
    for vertices in positions.values():
        vertices[:, :2] -= center
    base_top = spec["base_top_uu"] / 100
    figure_top = spec["figure_top_uu"] / 100
    masks = {}
    for index, foot in enumerate(("left_foot", "right_foot")):
        if foot in spec:
            names = {f"tripo_part_{number}" for number in spec[foot]}
            masks[foot] = {name: np.ones(len(positions[name]), dtype=bool) for name in names}
        else:
            # The source FBX includes the soles in the body sections. In the authored
            # frame +X is the figure's left; the lowest vertices on each side are feet.
            direction = 1 if index == 0 else -1
            masks[foot] = {name: direction * data[:, 0] > 0 for name, data in positions.items()}
    support = {
        foot: min(float(positions[name][mask, 2].min()) for name, mask in selection.items() if mask.any())
        for foot, selection in masks.items()
    }
    lowest = min(support.values())
    scale = (figure_top - base_top) / (source_head_top - lowest)
    if not 0.2 <= scale <= 2.0:
        raise ValueError(f"Invalid source sizing: {scale}")
    for vertices in positions.values():
        vertices[:, :2] *= scale
        vertices[:, 2] = (vertices[:, 2] - lowest) * scale + base_top

    changes = {}
    contacts = {}
    for foot, selection in masks.items():
        z_min = (support[foot] - lowest) * scale + base_top
        adjustment = base_top - z_min
        if abs(adjustment) > 0.012:
            raise ValueError(f"{foot} is {abs(adjustment) * 100:.3f} UU off the contact plane")
        support_vertices = []
        for name, mask in selection.items():
            vertices = positions[name]
            blend = np.clip(1 - (vertices[mask, 2] - z_min) / preview.CONTACT_BLEND_M, 0, 1)
            vertices[mask, 2] += adjustment * blend * blend * (3 - 2 * blend)
            support_vertices.append(vertices[mask])
        contacts[foot] = preview.support_anchor(np.concatenate(support_vertices))
        changes[foot] = round(adjustment * 100, 5)
    for name, obj in parts.items():
        obj.data.vertices.foreach_set("co", positions[name].ravel())
        obj.data.update()
    return contacts, changes, scale


def reduce_body(scene, parts, body_name):
    objects = tuple(parts.values())
    active = objects[0]
    material = bpy.data.materials.new("TabletopCast")
    source_faces = sum(preview.triangle_count(obj) for obj in objects)
    input_vertices = sum(len(obj.data.vertices) for obj in objects)
    for obj in objects:
        obj.data.materials.clear()
        obj.data.materials.append(material)
    preview.select_active(scene, objects, active)
    if len(objects) > 1:
        bpy.ops.object.join()
    active.name = active.data.name = body_name
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.remove_doubles(threshold=0.000022)
    bpy.ops.object.mode_set(mode="OBJECT")
    welded_triangles = preview.triangle_count(active)
    welded_vertices = len(active.data.vertices)
    if welded_triangles > 45_000:
        modifier = active.modifiers.new("Tabletop LOD0", "DECIMATE")
        modifier.ratio = 45_000 / welded_triangles
        modifier.use_collapse_triangulate = True
        bpy.ops.object.modifier_apply(modifier=modifier.name)
    final_faces = preview.triangle_count(active)
    if final_faces > 45_000:
        raise ValueError(f"Post-weld decimation missed the 45000-triangle budget: {final_faces}")
    mesh = bmesh.new()
    try:
        mesh.from_mesh(active.data)
        open_edges = sum(edge.is_boundary for edge in mesh.edges)
    finally:
        mesh.free()
    return active, {"source_triangles": source_faces, "source_vertices": input_vertices,
                    "welded_triangles": welded_triangles, "welded_vertices": welded_vertices,
                    "cast_triangles": final_faces, "cast_boundary_edges": open_edges}


def contacts_on_cast(body, contacts, radius_uu, base_top):
    data = preview.points(body)
    if data[:, 2].min() < base_top - preview.CONTACT_DRIFT_UU / 100:
        raise ValueError("The cast penetrates through the pedestal contact plane")
    checked = {}
    for foot, anchor in contacts.items():
        nearby = data[np.linalg.norm(data[:, :2] - anchor[:2], axis=1) < 0.003]
        if not len(nearby):
            raise ValueError(f"{foot}: contact disappeared after decimation")
        actual = preview.support_anchor(nearby)
        if (abs(float(actual[2]) - base_top) > preview.CONTACT_DRIFT_UU / 100
                or np.linalg.norm(actual[:2]) > (radius_uu - 1.1) / 100):
            raise ValueError(f"{foot}: welded cast missed the flat top of the pedestal")
        checked[foot] = actual
    return checked


def export_idle(scene, arm, body, path, preset):
    scene.render.fps = IDLE_FPS
    scene.frame_start = 1
    scene.frame_end = IDLE_FRAMES
    root = arm.pose.bones["root"]
    for frame in (1, IDLE_FRAMES):
        for field in ("location", "rotation_euler", "scale"):
            root.keyframe_insert(data_path=field, frame=frame, group="root")
    scene.frame_set(1)
    preview.select_active(scene, (arm, body), arm)
    restore = preview.core.make_fbx_deterministic()
    try:
        bpy.ops.export_scene.fbx(
            filepath=str(path), use_selection=True, object_types={"ARMATURE", "MESH"},
            apply_unit_scale=preset["apply_unit_scale"], apply_scale_options=preset["apply_scale_options"],
            axis_forward=preset["axis_forward"], axis_up=preset["axis_up"], use_triangles=True,
            mesh_smooth_type=preset["mesh_smooth_type"], add_leaf_bones=False,
            primary_bone_axis=preset["primary_bone_axis"], secondary_bone_axis=preset["secondary_bone_axis"],
            bake_anim=True, bake_anim_use_all_bones=True, bake_anim_use_nla_strips=False,
            bake_anim_use_all_actions=False, bake_anim_force_startend_keying=True, bake_anim_simplify_factor=0,
            use_custom_props=False, path_mode="STRIP", embed_textures=False)
    finally:
        restore()
    preview.core.patch_fbx_units(path, preset["patch_fbx_unit_scale_to"])


def verify_reimports(body_path, base_path, idle_path, expected_rest, body_top, radius_uu, base_top, triangles):
    rig_check = preview.verify_export(body_path, expected_rest, body_top)
    body_scene = next(s for s in bpy.data.scenes if s.name == "Merlin cast FBX readback")
    body = next(obj for obj in body_scene.objects if obj.type == "MESH")
    if preview.triangle_count(body) != triangles:
        raise ValueError("FBX readback changed the cast triangle count")
    scene = bpy.data.scenes.new("Cast pedestal readback")
    preview.core.import_fbx_into(scene, base_path)
    pedestal = next(obj for obj in scene.objects if obj.type == "MESH")
    base_bounds = preview.bounds(np.array([pedestal.matrix_world @ v.co for v in pedestal.data.vertices]))
    size_uu = (base_bounds[1] - base_bounds[0]) * 100
    if not np.allclose(size_uu, [2 * radius_uu, 2 * radius_uu, base_top * 100], atol=0.001):
        raise ValueError(f"FBX readback altered the pedestal size: {size_uu}")
    idle_scene = bpy.data.scenes.new("Cast Idle readback")
    idle_scene.render.fps = IDLE_FPS
    preview.core.import_fbx_into(idle_scene, idle_path)
    idle_arm = next(obj for obj in idle_scene.objects if obj.type == "ARMATURE")
    idle_pose = preview.rest_pose(idle_arm)
    if list(idle_pose) != ["root"] or any(
        not np.allclose(idle_pose["root"][part], expected_rest["root"][part], atol=1e-6) for part in (1, 2)
    ):
        raise ValueError("Idle FBX readback changed the one-root bind tree")
    action = idle_arm.animation_data.action if idle_arm.animation_data else None
    if not action or abs((action.frame_range[1] - action.frame_range[0]) / IDLE_FPS - 1.0) > 0.001:
        raise ValueError("Idle FBX does not contain a one-second activity")
    for frame in range(int(action.frame_range[0]), int(action.frame_range[1]) + 1):
        idle_scene.frame_set(frame)
        delta = idle_arm.pose.bones["root"].matrix_basis - Matrix.Identity(4)
        if max(abs(value) for row in delta for value in row) > 1e-6:
            raise ValueError(f"Idle FBX root is not neutral at frame {frame}")
    return {"rig": rig_check, "base_bounds_uu": (base_bounds * 100).astype(float).round(4).tolist(),
            "idle_frames": list(action.frame_range)}


def prepare_geometry(args, spec, scene, rotation):
    parts, center, head, sources = load_geometry(args, spec, scene, rotation)
    inventory = preview.part_inventory(parts)
    contacts, shifts, scale = seat(parts, center, head, spec)
    return {"parts": parts, "sources": sources, "inventory": inventory,
            "contacts": contacts, "shifts": shifts, "scale": scale}


def build_cast(args, key, spec, *, prepare=prepare_geometry, check_contacts=contacts_on_cast):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    preset = preview.core.load_preset(PRESET)
    rotation = preview.core.export_rotation(preset)
    prepared = prepare(args, spec, scene, rotation)
    body_name = f"SK_{key}_TabletopMetal"
    base_name = f"SM_{key}_TabletopMetal_Base"
    body, triangles = reduce_body(scene, prepared["parts"], body_name)
    base_top = spec["base_top_uu"] / 100
    radius_uu = 20.8 * (0.78 if spec["base_top_uu"] == 5 else 1)
    contacts = check_contacts(body, prepared["contacts"], radius_uu, base_top)
    body_top = float(preview.points(body)[:, 2].max())

    # The Merlin pedestal function defines the shared 64-sided bevel. Uniformly
    # adjust its radius in XY while retaining the role-specific height.
    pedestal = preview.make_pedestal(scene, base_top)
    pedestal.name = pedestal.data.name = base_name
    for vertex in pedestal.data.vertices:
        length = vertex.co.to_2d().length
        multiplier = (length + (radius_uu - preview.BASE_RADIUS_UU) / 100) / length
        vertex.co.x *= multiplier
        vertex.co.y *= multiplier
    # A single leaf without an exported tip reimports with a 1 cm Blender bone.
    profile = {"armature": {"object": "Armature", "bones": [["root", None, [0, 0, 0], [0, 0, 0.01]]]}}
    arm, _ = preview.rig.make_armature(scene, profile)
    preview.rig.bind_rigid(arm, body, "root")
    preview.core.transform_for_fbx(
        scene, arm, (body, pedestal), Matrix.Scale(preset["temporary_data_scale"], 4) @ rotation)
    rest = preview.rest_pose(arm)
    parent, matrix, tail = rest["root"]
    matrix[:3] *= 0.01
    rest["root"] = (parent, matrix, tail * 0.01)
    out = args.out_dir / key
    body_path, base_path = out / (body_name + ".fbx"), out / (base_name + ".fbx")
    idle_path = out / f"AM_{key}_Idle.fbx"
    preview.core.export_pair(scene, arm, (body,), pedestal, preset, body_path, base_path)
    export_idle(scene, arm, body, idle_path, preset)
    readback = verify_reimports(body_path, base_path, idle_path, rest, body_top, radius_uu, base_top,
                                triangles["cast_triangles"])

    def asset_file(path, **measurements):
        return {"file": path.name, "sha256": preview.core.sha256(path), **measurements}

    contract = {
        "body": asset_file(body_path, top_uu=round(body_top * 100, 4)),
        "base": asset_file(base_path, bottom_uu=0, top_uu=spec["base_top_uu"], diameter_uu=2 * radius_uu),
        "idle": asset_file(idle_path, duration_s=1.0),
        "root_bone": "root",
        "figure_top_uu": spec["figure_top_uu"],
        "anchors_uu": {key: preview.ue_point(vertex, np.array(rotation)) for key, vertex in contacts.items()},
    }
    report = {
        "schema": "unmatched.tabletop-metal-source-cast/1",
        "asset_id": spec["asset_id"],
        "scope": "Rigid tabletop visual candidate, dedicated root and neutral board Idle",
        "sources": prepared["sources"],
        "source_parts": prepared["inventory"],
        "scale": prepared["scale"],
        "mesh": triangles,
        "contact_shifts_uu": prepared["shifts"],
        "readback": readback,
        "ue_import_contract": contract,
    }
    report.update(prepared.get("diagnostics", {}))
    (out / "build-report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"figure": key, "mesh": triangles, "ue_import_contract": contract}, indent=2), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, default=preview.REPO)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--key", choices=CASTS)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    for key in [args.key] if args.key else CASTS:
        build_cast(args, key, CASTS[key])


if __name__ == "__main__":
    main()
