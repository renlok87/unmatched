"""Build the rigid Merlin tabletop preview with Blender's background Python.

Inspect a Tripo parts GLB first, then identify the parts against its previews.
Use the existing Merlin skeleton to carry the rigid cast on the game boards.
"""

import argparse
import json
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix

REPO = Path(__file__).resolve().parents[3]
MERLIN = REPO / "art/pipeline-candidates/ASSET-MERLIN-001"
CANONICAL = MERLIN / "20260929-h2-bake/export"
PROFILE = MERLIN / "build-profiles/merlin-segmented-skeletal-h2.json"
BODY_NAME = "SK_Merlin_TabletopMetal"
BASE_NAME = "SM_Merlin_TabletopMetal_Base"
BASE_RADIUS_UU = 20.8 * 0.78
BASE_STEPS = 64
CONTACT_BLEND_M = 0.024
CONTACT_DRIFT_UU = 0.25
RIG_TOLERANCE_M = 0.00001
TRIANGLES_TARGET = 48_000

sys.dont_write_bytecode = True
sys.path.insert(0, str(REPO / "tools/tripo-pipeline/blender"))
from candidate_build import core, rig  # noqa: E402


def points(obj):
    data = np.empty(len(obj.data.vertices) * 3, dtype=np.float32)
    obj.data.vertices.foreach_get("co", data)
    return data.reshape(-1, 3)


def triangle_count(obj):
    obj.data.calc_loop_triangles()
    return len(obj.data.loop_triangles)


def bounds(data):
    return np.array([data.min(axis=0), data.max(axis=0)])


def import_parts(scene, source):
    core.import_glb(scene, source)
    parts = {}
    for obj in list(scene.objects):
        if obj.type != "MESH" or not obj.data.polygons:
            continue
        world = obj.matrix_world.copy()
        obj.data = obj.data.copy()
        obj.data.transform(world)
        obj.parent = None
        obj.matrix_world = Matrix.Identity(4)
        parts[obj.name] = obj
    if not parts:
        raise ValueError("The input GLB has no mesh polygons")
    return parts


def part_inventory(parts):
    return {
        name: {"bounds_m": bounds(points(obj)).astype(float).round(6).tolist(), "triangles": triangle_count(obj)}
        for name, obj in sorted(parts.items())
    }


def check_part_selection(args, parts):
    if not all((args.base_part, args.left_foot_part, args.right_foot_part, args.staff_part)):
        raise ValueError("Provide the source base, both foot parts and staff parts as identified in --inspect")
    roles = {"base": args.base_part, "left_foot": args.left_foot_part,
             "right_foot": args.right_foot_part, "staff": args.staff_part}
    selected = [name for names in roles.values() for name in names]
    if len(set(selected)) != len(selected):
        raise ValueError("Each named source part can be assigned to only one support or base")
    missing = set(selected) - set(parts)
    if missing:
        raise ValueError(f"Source parts not found: {sorted(missing)}")
    return roles


def select_active(scene, selected, active):
    bpy.ops.object.select_all(action="DESELECT")
    for obj in selected:
        obj.select_set(True)
    scene.view_layers[0].objects.active = active


def canonical_inputs(scene):
    """Keep the canonical armature's centimeter-numbered rest bone data."""
    rig_scene = bpy.data.scenes.new("Merlin canonical rig source")
    rig_file = CANONICAL / "SK_Merlin_H2.fbx"
    base_file = CANONICAL / "SM_Merlin_H2_Base.fbx"
    core.import_fbx_into(rig_scene, rig_file)
    arm = next(obj for obj in rig_scene.objects if obj.type == "ARMATURE")
    rest = rest_pose(arm)
    scale = Matrix.Scale(100.0, 4) @ arm.matrix_world
    if max(abs(scale[i][j] - float(i == j)) for i in range(4) for j in range(4)) > 1e-5:
        raise ValueError("The canonical Merlin armature no longer uses identity centimeter-numbered bone data")
    scene.collection.objects.link(arm)
    rig_scene.collection.objects.unlink(arm)
    arm.matrix_world = Matrix.Identity(4)

    base_scene = bpy.data.scenes.new("Merlin canonical base source")
    core.import_fbx_into(base_scene, base_file)
    base = next(obj for obj in base_scene.objects if obj.type == "MESH")
    z_values = [float((base.matrix_world @ vertex.co).z) for vertex in base.data.vertices]
    profile = json.loads(PROFILE.read_text(encoding="utf-8"))
    if abs(min(z_values)) > 0.0001 or max(z_values) <= 0:
        raise ValueError("The canonical Merlin pedestal is not seated at Z zero")
    return arm, rest, round(max(z_values), 5), profile["scale"]["figure_height_m"], profile["exports"]["fbx_preset"]


def rest_pose(arm):
    return {
        bone.name: (bone.parent.name if bone.parent else None,
                    np.array(arm.matrix_world @ bone.matrix_local, dtype=np.float64),
                    np.array(arm.matrix_world @ bone.tail_local, dtype=np.float64))
        for bone in arm.data.bones
    }


def support_anchor(data):
    minimum = data[:, 2].min()
    at_floor = data[np.abs(data[:, 2] - minimum) <= 0.00008]
    center = np.median(at_floor[:, :2], axis=0)
    return at_floor[np.argmin(np.linalg.norm(at_floor[:, :2] - center, axis=1))].copy()


def seat_cast(parts, roles, base_top, figure_top):
    base = np.concatenate([points(parts[name]) for name in roles["base"]])
    center = bounds(base).mean(axis=0)[:2]
    feet = np.concatenate([points(parts[name]) for role in ("left_foot", "right_foot") for name in roles[role]])
    reference_support_z = float(feet[:, 2].min())
    body_names = set(parts) - set(roles["base"]) - set(roles["staff"])
    source_hood_top = max(float(points(parts[name])[:, 2].max()) for name in body_names)
    source_height = source_hood_top - reference_support_z
    if source_height <= 0:
        raise ValueError("Source hood top must be above the foot contact plane")
    scale = (figure_top - base_top) / source_height
    cast = {name: obj for name, obj in parts.items() if name not in roles["base"]}
    positions = {}
    for name, obj in cast.items():
        coords = points(obj)
        coords[:, :2] = (coords[:, :2] - center) * scale
        coords[:, 2] = (coords[:, 2] - reference_support_z) * scale + base_top
        positions[name] = coords

    contacts = {}
    contact_changes = {}
    for role in ("left_foot", "right_foot", "staff"):
        names = roles[role]
        support_low = min(float(positions[name][:, 2].min()) for name in names)
        delta = base_top - support_low
        if abs(delta) > 0.012:
            raise ValueError(f"{role} needs more than 1.2 UU to reach the base. Check assigned parts and source.")
        for name in names:
            coords = positions[name]
            blend = np.clip(1.0 - (coords[:, 2] - support_low) / CONTACT_BLEND_M, 0.0, 1.0)
            coords[:, 2] += delta * blend * blend * (3.0 - 2.0 * blend)
        contacts[role] = support_anchor(np.concatenate([positions[name] for name in names]))
        contact_changes[role] = round(delta * 100.0, 4)

    for name, obj in cast.items():
        obj.data.vertices.foreach_set("co", positions[name].ravel())
        obj.data.update()
    return cast, contacts, contact_changes, scale


def decimate_cast(scene, cast):
    objects = tuple(cast.values())
    body = objects[0]
    material = bpy.data.materials.new("TabletopCast")
    source_triangles = sum(triangle_count(obj) for obj in objects)
    for obj in objects:
        obj.data.materials.clear()
        obj.data.materials.append(material)
    select_active(scene, objects, body)
    if len(objects) > 1:
        bpy.ops.object.join()
    body.name = BODY_NAME
    body.data.name = BODY_NAME

    # Tripo's split parts share boundaries. Join those seams before reducing the surface.
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.remove_doubles(threshold=0.000022)
    bpy.ops.object.mode_set(mode="OBJECT")
    welded_triangles = triangle_count(body)
    if welded_triangles > TRIANGLES_TARGET:
        modifier = body.modifiers.new("Tabletop LOD0", "DECIMATE")
        modifier.ratio = TRIANGLES_TARGET / welded_triangles
        modifier.use_collapse_triangulate = True
        bpy.ops.object.modifier_apply(modifier=modifier.name)
    return body, {"source": source_triangles, "joined": welded_triangles, "cast": triangle_count(body)}


def make_pedestal(scene, top):
    radius = BASE_RADIUS_UU / 100.0
    rings = ((radius - 0.0085, 0), (radius, 0.0075), (radius, top - 0.0095), (radius - 0.011, top))
    angles = [math.tau * i / BASE_STEPS for i in range(BASE_STEPS)]
    vertices = [(r * math.cos(theta), r * math.sin(theta), z) for r, z in rings for theta in angles]
    faces = [
        (a + i, a + (i + 1) % BASE_STEPS, a + BASE_STEPS + (i + 1) % BASE_STEPS, a + BASE_STEPS + i)
        for a in range(0, (len(rings) - 1) * BASE_STEPS, BASE_STEPS) for i in range(BASE_STEPS)
    ]
    faces.extend((tuple(reversed(range(BASE_STEPS))), tuple(range(len(vertices) - BASE_STEPS, len(vertices)))))
    mesh = bpy.data.meshes.new(BASE_NAME)
    mesh.from_pydata(vertices, [], faces)
    for polygon in mesh.polygons[:len(faces) - 2]:
        polygon.use_smooth = True
    mesh.update()
    mesh.materials.append(bpy.data.materials.new("TabletopPedestal"))
    base = bpy.data.objects.new(BASE_NAME, mesh)
    scene.collection.objects.link(base)
    return base


def recheck_contacts(body, expected, base_top):
    vertices = points(body)
    contacts = {}
    for role, anchor in expected.items():
        near = vertices[np.linalg.norm(vertices[:, :2] - anchor[:2], axis=1) < 0.003]
        if not len(near):
            raise ValueError(f"No {role} contact vertex remains after decimation")
        actual = support_anchor(near)
        drift = abs(float(actual[2]) - base_top) * 100.0
        radius_uu = float(np.linalg.norm(actual[:2])) * 100.0
        if drift > CONTACT_DRIFT_UU or radius_uu > BASE_RADIUS_UU - 1.10:
            raise ValueError(f"{role} contact missed the pedestal top: drift {drift:.3f} UU, radius {radius_uu:.3f} UU")
        contacts[role] = actual
    if vertices[:, 2].min() < base_top - CONTACT_DRIFT_UU / 100.0:
        raise ValueError("The cast penetrates the pedestal past the contact tolerance")
    return contacts


def ue_point(vertex, rotation):
    x, y, z = rotation[:3, :3] @ vertex * 100.0
    return [round(float(value), 4) for value in (x, -y, z)]


def verify_export(skeletal_path, canonical_rest, authored_top):
    scene = bpy.data.scenes.new("Merlin cast FBX readback")
    core.import_fbx_into(scene, skeletal_path)
    arm = next(obj for obj in scene.objects if obj.type == "ARMATURE")
    imported = rest_pose(arm)
    if list(imported) != list(canonical_rest) or any(
        imported[name][0] != canonical_rest[name][0] for name in canonical_rest
    ):
        raise ValueError("FBX readback changed the canonical bone hierarchy")
    max_rest_drift = max(
        float(np.max(np.abs(imported[name][part] - canonical_rest[name][part])))
        for name in canonical_rest for part in (1, 2)
    )
    if max_rest_drift > RIG_TOLERANCE_M:
        raise ValueError(f"FBX readback changed the canonical rest pose by {max_rest_drift:.8f} m")
    body = next(obj for obj in scene.objects if obj.type == "MESH")
    weights = {
        (tuple(body.vertex_groups[g.group].name for g in vertex.groups),
         tuple(round(g.weight, 6) for g in vertex.groups))
        for vertex in body.data.vertices
    }
    if weights != {(("root",), (1.0,))}:
        raise ValueError("FBX readback lost rigid root weights")
    top = max(float((body.matrix_world @ vertex.co).z) for vertex in body.data.vertices)
    if abs(top - authored_top) > RIG_TOLERANCE_M:
        raise ValueError(f"FBX readback changed the scale: top {top:.5f} m vs {authored_top:.5f} m")
    return {"max_bone_rest_drift_m": max_rest_drift, "bones": list(imported), "all_vertices_weighted_to": "root"}


def verify_base_export(path, expected_top):
    scene = bpy.data.scenes.new("Merlin pedestal FBX readback")
    core.import_fbx_into(scene, path)
    base = next(obj for obj in scene.objects if obj.type == "MESH")
    world_bounds = bounds(np.array([base.matrix_world @ v.co for v in base.data.vertices])) * 100
    low, high = world_bounds.astype(float)
    if (max(abs(low[2]), abs(high[2] - expected_top * 100)) > 0.001
            or max(abs(high[:2] - low[:2] - BASE_RADIUS_UU * 2)) > 0.001):
        raise ValueError(f"FBX readback changed the pedestal dimensions: {world_bounds}")
    return world_bounds.astype(float).round(4).tolist()


def build(args, scene, parts, inventory):
    roles = check_part_selection(args, parts)
    arm, rest, base_top, figure_top, preset_path = canonical_inputs(scene)
    cast, contacts, changes, scale = seat_cast(parts, roles, base_top, figure_top)
    body, triangles = decimate_cast(scene, cast)
    contacts = recheck_contacts(body, contacts, base_top)
    body_bounds = bounds(points(body))
    base = make_pedestal(scene, base_top)
    preset = core.load_preset(REPO / preset_path)
    rotation = np.array(core.export_rotation(preset))
    data_transform = Matrix.Scale(float(preset["temporary_data_scale"]), 4) @ Matrix(rotation.tolist())
    body.data.transform(data_transform)
    base.data.transform(data_transform)
    rig.bind_rigid(arm, body, "root")

    skeletal_path = args.out_dir / (BODY_NAME + ".fbx")
    base_path = args.out_dir / (BASE_NAME + ".fbx")
    core.export_pair(scene, arm, (body,), base, preset, skeletal_path, base_path)
    readback = verify_export(skeletal_path, rest, float(body_bounds[1, 2]))
    readback["base_bounds_uu_in_blender_axes"] = verify_base_export(base_path, base_top)
    contract = {
        "body": {"file": skeletal_path.name, "sha256": core.sha256(skeletal_path),
                 "top_uu": round(float(body_bounds[1, 2]) * 100.0, 4)},
        "base": {"file": base_path.name, "sha256": core.sha256(base_path),
                 "bottom_uu": 0.0, "top_uu": round(base_top * 100.0, 4), "diameter_uu": BASE_RADIUS_UU * 2},
        "figure_top_uu": round(figure_top * 100.0, 4),
        "anchors_uu": {role: ue_point(vertex, rotation) for role, vertex in contacts.items()},
    }
    source = args.source.resolve()
    report = {
        "schema": "unmatched.tabletop-metal-cast-preview/1",
        "assetId": "ASSET-MERLIN-001",
        "passed": True,
        "scope": "Rigid geometry and FBX readback for tabletop board viewing",
        "source": str(source.relative_to(REPO)) if source.is_relative_to(REPO) else source.name,
        "sourceSha256": core.sha256(source),
        "sourceParts": inventory,
        "roles": roles,
        "scale": scale,
        "triangles": triangles,
        "contactAdjustmentsUU": changes,
        "contactToleranceUU": CONTACT_DRIFT_UU,
        "readback": readback,
        "ue_import_contract": contract,
    }
    (args.out_dir / "build-report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(contract, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True, help="Tripo parts GLB")
    parser.add_argument("--inspect", action="store_true", help="Print mesh names, bounds and triangle counts")
    parser.add_argument("--out-dir", type=Path)
    for name in ("base", "left-foot", "right-foot", "staff"):
        parser.add_argument(f"--{name}-part", action="append", default=[])
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    if not args.inspect and not args.out_dir:
        parser.error("--out-dir is required when building")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    parts = import_parts(scene, args.source)
    inventory = part_inventory(parts)
    if args.inspect:
        print(json.dumps(inventory, indent=2))
    else:
        build(args, scene, parts, inventory)


if __name__ == "__main__":
    main()
