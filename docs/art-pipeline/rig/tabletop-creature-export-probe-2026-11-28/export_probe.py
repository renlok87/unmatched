"""Check UM_FBX_v1 export on the three existing, non-production creature rigs."""

import argparse
import json
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils import Matrix

if not bpy.app.background:
    raise RuntimeError("This check requires a headless Blender process")

ASSETS = {
    "Wolf": "ASSET-WOLF-001",
    "TheJackalope": "ASSET-THE-JACKALOPE-001",
    "Kakodaemon": "ASSET-KAKODAEMON-001",
}
BOARD_CELL_RADIUS_UU = 42.0
FOOTPRINT_RADIUS_UU = 0.8 * BOARD_CELL_RADIUS_UU


def read_json(path):
    return json.loads(path.read_bytes())


def imported_objects(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(path), use_anim=False)
    scene = bpy.context.scene
    armature, = [obj for obj in scene.objects if obj.type == "ARMATURE"]
    meshes = [obj for obj in scene.objects if obj.type == "MESH"]
    return scene, armature, meshes


def geometry(meshes):
    world_positions = []
    sizes = []
    weight_error = 0.0
    unweighted = 0
    maximum_influences = 0
    for mesh in meshes:
        coordinates = np.empty(len(mesh.data.vertices) * 3, dtype=np.float32)
        mesh.data.vertices.foreach_get("co", coordinates)
        world = np.asarray(mesh.matrix_world, dtype=np.float64)
        world_positions.append(coordinates.reshape((-1, 3)) @ world[:3, :3].T + world[:3, 3])
        mesh.data.calc_loop_triangles()
        sizes.append([len(mesh.data.vertices), len(mesh.data.loop_triangles)])
        if any(mod.type == "ARMATURE" for mod in mesh.modifiers):
            for vertex in mesh.data.vertices:
                weights = [group.weight for group in vertex.groups if group.weight > 1e-6]
                unweighted += not bool(weights)
                maximum_influences = max(maximum_influences, len(weights))
                weight_error = max(weight_error, abs(sum(weights) - 1.0))
    topology = {
        "meshes": sorted(sizes),
        "unweighted": unweighted,
        "maximumInfluences": maximum_influences,
        "weightError": weight_error,
    }
    return np.concatenate(world_positions), topology


def root_position(armature):
    return armature.matrix_world @ armature.data.bones["root"].head_local


def move_to_export_frame(scene, armature, meshes, transform):
    for mesh in meshes:
        world = mesh.matrix_world.copy()
        mesh.parent = armature if any(mod.type == "ARMATURE" for mod in mesh.modifiers) else None
        mesh.matrix_parent_inverse = Matrix.Identity(4)
        mesh.data.transform(transform @ world)
        mesh.matrix_basis = Matrix.Identity(4)

    armature_transform = transform @ armature.matrix_world
    source_axes = {
        bone.name: (armature_transform.to_3x3() @ bone.matrix_local.to_3x3().col[2]).normalized()
        for bone in armature.data.bones
    }
    bpy.context.view_layer.objects.active = armature
    bpy.ops.object.mode_set(mode="EDIT")
    for bone in armature.data.edit_bones:
        bone.transform(armature_transform, scale=False, roll=False)
        bone.align_roll(source_axes[bone.name])
    root = armature.data.edit_bones["root"]
    if any(child.use_connect for child in root.children):
        raise ValueError("The root has connected children and cannot be moved independently")
    height = root.head.z
    root.head.z -= height
    root.tail.z -= height
    bpy.ops.object.mode_set(mode="OBJECT")
    armature.matrix_world = Matrix.Identity(4)
    scene.view_layers[0].update()


def export_probe(character, asset, repository, inputs, output, preset, skeleton, core, rules):
    asset_dir = Path("art/pipeline-candidates") / asset / "20261128-draft-rig-probe"
    draft = read_json(repository / asset_dir / "rig-probe.json")
    source_record = draft["fbx"]
    source_path = asset_dir / (source_record.get("file") or source_record["path"])
    original = inputs / source_path
    source_hash = rules.sha256_file(original)
    if source_hash != source_record["sha256"]:
        raise ValueError("Unexpected source FBX hash for %s" % character)

    scene, armature, meshes = imported_objects(original)
    original_root = root_position(armature)
    vertices, source_stats = geometry(meshes)
    origin = original_root.copy()
    origin.z = float(vertices[:, 2].min())
    relative = vertices - np.asarray(origin)
    radius = float(np.linalg.norm(relative[:, :2], axis=1).max())
    rotation = Matrix.Rotation(np.deg2rad(preset["export_space_rotation_z_degrees"]), 4, "Z")
    # Keep round-trip rounding within the 80 percent footprint.
    scale = (FOOTPRINT_RADIUS_UU - 1e-3) / radius
    export_space = Matrix.Scale(scale, 4) @ rotation @ Matrix.Translation(-origin)
    move_to_export_frame(scene, armature, meshes, export_space)
    armature.name = skeleton["armature_object"]["name"]

    destination = output / ("SK_%s_DraftExportProbe.fbx" % character)
    restore = core.make_fbx_deterministic()
    try:
        core.export_fbx(scene, destination, [armature, *meshes], armature, {"ARMATURE", "MESH"}, preset)
    finally:
        restore()

    _, armature, meshes = imported_objects(destination)
    exported, stats = geometry(meshes)
    exported *= 100.0  # Blender reads the FBX centimetres back as metres.
    exported_radius = float(np.linalg.norm(exported[:, :2], axis=1).max())
    expected = relative @ np.asarray(rotation.to_3x3()).T * scale
    extent_error = max(float(np.abs(exported.min(axis=0) - expected.min(axis=0)).max()),
                       float(np.abs(exported.max(axis=0) - expected.max(axis=0)).max()))
    root_error = float(root_position(armature).length * 100.0)
    if (stats["meshes"] != source_stats["meshes"] or stats["unweighted"] or stats["maximumInfluences"] > 4
            or stats["weightError"] > 1e-5 or extent_error > 1e-3 or root_error > 1e-3
            or not FOOTPRINT_RADIUS_UU - 2e-3 <= exported_radius <= FOOTPRINT_RADIUS_UU):
        raise ValueError("Unexpected FBX round trip on %s: %s" % (character, stats))
    return {
        "character": character,
        "source": {"path": source_path.as_posix(), "sha256": source_hash},
        "output": {"file": destination.name, "sha256": rules.sha256_file(destination)},
        "sourceRadius": radius,
        "rootLoweredUU": float((original_root.z - origin.z) * scale),
        "sourceCoordinateToCentimetres": scale,
        "readback": {
            **stats,
            "radiusUU": exported_radius,
            "heightUU": float(np.ptp(exported[:, 2])),
            "extentErrorUU": extent_error,
            "rootErrorUU": root_error,
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--inputs", type=Path, help="Checkout containing the locally preserved pilot FBXs")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    repository = args.repo.resolve()
    args.out.mkdir(parents=True, exist_ok=True)
    sys.path[:0] = [str(repository / "tools/tripo-pipeline/blender"), str(repository / "tools/tripo-pipeline/anim")]
    from candidate_build import core
    import rig_rules

    contract = read_json(Path(__file__).with_name("candidate-contract.json"))
    preset = core.load_preset(repository / "blender/_tools/presets/UM_FBX_v1.json")
    cases = []
    for character, asset in ASSETS.items():
        key, skeleton = next((key, value) for key, value in contract["skeletons"].items()
                             if character in value["characters"])
        case = export_probe(character, asset, repository, args.inputs or repository,
                            args.out, preset, skeleton, core, rig_rules)
        cases.append({"skeleton": key, **case})
    receipt = {"schema": "unmatched.tabletop-creature-export-probe/1", "productionEligible": False,
               "blender": bpy.app.version_string, "profile": preset["name"], "cellRadiusUU": BOARD_CELL_RADIUS_UU,
               "footprintRadiusUU": FOOTPRINT_RADIUS_UU, "cases": cases}
    (args.out / "roundtrip.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
