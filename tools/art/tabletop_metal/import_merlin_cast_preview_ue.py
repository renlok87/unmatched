"""Import the Merlin cast preview through the worktree Unreal Editor.

The UE runner arguments are expected_project_dir, contract_report and mode
("build" or "verify"). The export report must contain ue_import_contract.
Only the isolated Merlin TabletopMetal packages are saved. Launch configuration
and production acceptance stay with the orchestration task.
"""

import hashlib
import importlib.util
import json
import math
from pathlib import Path

import unreal as u


MERLIN = "Merlin"
SKELETON = "/Game/PipelineCandidates/Merlin/Rig/SK_Merlin_Skeleton"
SOURCE_TAG = "UM_SourceFbxSha256"
CONTACT_TOLERANCE_UU = 0.35
EXTENT_TOLERANCE_UU = 0.15
ANCHORS = ("left_foot", "right_foot", "staff")


def shared_recipe(script):
    path = Path(script).with_name("adapt_pilot_ue.py")
    spec = importlib.util.spec_from_file_location("tabletop_metal_adaptation", path)
    recipe = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(recipe)
    return recipe


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_contract(report_path, expected_diameter):
    contract = json.loads(report_path.read_text(encoding="utf-8-sig"))["ue_import_contract"]
    for role in ("body", "base"):
        item = contract[role]
        path = (report_path.parent / item["file"]).resolve()
        if not path.is_file() or digest(path) != item["sha256"]:
            raise RuntimeError(f"{role} FBX does not match the export report: {path}")
        item["file"] = path.as_posix()
    anchor_points = contract["anchors_uu"]
    if set(anchor_points) != set(ANCHORS) or any(len(p) != 3 for p in anchor_points.values()):
        raise RuntimeError("The export report must have XYZ anchors for both feet and the staff")
    if any(abs(point[2] - contract["base"]["top_uu"]) > CONTACT_TOLERANCE_UU for point in anchor_points.values()):
        raise RuntimeError("The exported feet or staff do not meet the pedestal top")
    if abs(contract["base"]["diameter_uu"] - expected_diameter) > EXTENT_TOLERANCE_UU:
        raise RuntimeError("The export pedestal does not fit the sidekick team ring")
    return contract


def reference_pose(skeleton):
    pose = u.AnimPoseExtensions.get_reference_pose(skeleton)
    bones = {}
    for name in u.AnimPoseExtensions.get_bone_names(pose):
        transform = u.AnimPoseExtensions.get_ref_bone_pose(pose, name, u.AnimPoseSpaces.WORLD)
        bones[str(name)] = [
            [getattr(transform.translation, axis) for axis in "xyz"],
            [getattr(transform.rotation, axis) for axis in "xyzw"],
            [getattr(transform.scale3d, axis) for axis in "xyz"],
        ]
    return bones


def import_options(skeleton):
    skeletal = skeleton is not None
    kind = u.FBXImportType.FBXIT_SKELETAL_MESH if skeletal else u.FBXImportType.FBXIT_STATIC_MESH
    options = u.FbxImportUI()
    for key, value in {
        "automated_import_should_detect_type": False, "import_mesh": True, "import_as_skeletal": skeletal,
        "mesh_type_to_import": kind, "original_import_type": kind, "import_materials": False,
        "import_textures": False, "import_animations": False, "create_physics_asset": False,
    }.items():
        options.set_editor_property(key, value)
    if skeletal:
        options.set_editor_property("skeleton", skeleton)
        settings = options.get_editor_property("skeletal_mesh_import_data")
        settings.set_editor_property("update_skeleton_reference_pose", False)
        settings.set_editor_property("use_t0_as_ref_pose", False)
        settings.set_editor_property("import_morph_targets", False)
    else:
        settings = options.get_editor_property("static_mesh_import_data")
        settings.set_editor_property("combine_meshes", True)
        settings.set_editor_property("auto_generate_collision", False)
    settings.set_editor_property("import_uniform_scale", 1.0)
    settings.set_editor_property("normal_import_method", u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
    return options


def import_asset(recipe, source, destination, asset_class, skeleton=None):
    if recipe.ASSETS.does_asset_exist(destination):
        asset = recipe.required_asset(destination, asset_class)
        if str(recipe.ASSETS.get_metadata_tag(asset, SOURCE_TAG)) != source["sha256"]:
            raise RuntimeError(f"Another preview already occupies {destination}")
        return asset
    folder, name = destination.rsplit("/", 1)
    task = u.AssetImportTask()
    for key, value in {
        "filename": source["file"], "destination_path": folder, "destination_name": name,
        "replace_existing": False, "automated": True, "save": False, "factory": u.FbxFactory(),
        "options": import_options(skeleton),
    }.items():
        task.set_editor_property(key, value)
    recipe.FACTORY.import_asset_tasks([task])
    imported = [str(p).split(".")[0] for p in task.get_editor_property("imported_object_paths")]
    if imported != [destination]:
        raise RuntimeError(f"Expected only {destination} from FBX, got {imported}")
    asset = recipe.required_asset(destination, asset_class)
    recipe.ASSETS.set_metadata_tag(asset, SOURCE_TAG, source["sha256"])
    return asset


def verify_geometry(recipe, body, base, contract):
    body_bounds = recipe.skeletal_bounds(body)
    base_bounds = recipe.pedestal_bounds(base)
    body_top = body_bounds["center"][2] + body_bounds["halfSize"][2]
    dimensions = base_bounds["size"]
    if abs(body_top - contract["body"]["top_uu"]) > EXTENT_TOLERANCE_UU:
        raise RuntimeError(f"Merlin import changed the sculpt height: {body_top:.4f} UU")
    if any(abs(d - contract["base"]["diameter_uu"]) > EXTENT_TOLERANCE_UU for d in dimensions[:2]):
        raise RuntimeError(f"Merlin import changed the pedestal diameter: {dimensions}")
    for anchor, point in (("bottom_uu", "minimum"), ("top_uu", "maximum")):
        if abs(base_bounds[point][2] - contract["base"][anchor]) > EXTENT_TOLERANCE_UU:
            raise RuntimeError(f"Merlin import changed the pedestal {anchor}: {base_bounds[point][2]:.4f} UU")
    if any(abs(base_bounds["minimum"][i] + base_bounds["maximum"][i]) > EXTENT_TOLERANCE_UU for i in range(2)):
        raise RuntimeError("Merlin pedestal import moved off the base pivot")

    dyn = u.DynamicMesh()
    _, outcome = u.GeometryScript_AssetUtils.copy_mesh_from_skeletal_mesh(
        body, dyn, u.GeometryScriptCopyMeshFromAssetOptions(), u.GeometryScriptMeshReadLOD())
    if "SUCCESS" not in str(outcome).upper():
        raise RuntimeError(f"Could not read back Merlin skeletal LOD0: {outcome}")
    _, vertex_list, _ = u.GeometryScript_MeshQueries.get_all_vertex_positions(dyn, True)
    vertices = [(p.x, p.y, p.z) for p in u.GeometryScript_List.convert_vector_list_to_array(vertex_list)]
    contacts = {}
    for label, anchor in contract["anchors_uu"].items():
        closest = min(vertices, key=lambda vertex: math.dist(vertex, anchor))
        error = math.dist(closest, anchor)
        if error > CONTACT_TOLERANCE_UU or abs(closest[2] - base_bounds["maximum"][2]) > CONTACT_TOLERANCE_UU:
            raise RuntimeError(f"Merlin {label} contact moved in UE: {closest}, expected {anchor}")
        contacts[label] = {"expectedUU": anchor, "importedUU": closest, "errorUU": round(error, 5)}
    return body_bounds, base_bounds, contacts


def run(args):
    recipe = shared_recipe(args["script"])
    project = recipe.checked_project(args["expected_project_dir"])
    mode = args["mode"]
    report_path = Path(args["contract_report"]).resolve()
    expected_diameter = 2 * recipe.PEDESTAL_RADIUS_UU * recipe.SIDEKICK_PEDESTAL_SCALE
    contract = read_contract(report_path, expected_diameter)
    skeleton = recipe.required_asset(SKELETON, u.Skeleton)
    skeleton_file = project / "Content" / (SKELETON.removeprefix("/Game/") + ".uasset")
    original_skeleton_sha = digest(skeleton_file)
    original_pose = reference_pose(skeleton)
    body_path, base_path = recipe.mesh_paths(MERLIN, recipe.METAL_STAGE)
    master = recipe.required_asset(recipe.MASTER, u.Material)
    if mode == "build":
        body = import_asset(recipe, contract["body"], body_path, u.SkeletalMesh, skeleton)
        base = import_asset(recipe, contract["base"], base_path, u.StaticMesh)
        flat = recipe.required_asset(recipe.FLAT_NORMAL, u.Texture2D)
        for team in ("P1", "P2"):
            body_material = recipe.make_instance(recipe.material_path(MERLIN, team), master, flat)
            base_material = recipe.make_instance(recipe.material_path(MERLIN, team, pedestal=True), master, flat)
            if team == "P1":
                recipe.set_body_material(body, body_material)
                for slot in range(len(base.get_editor_property("static_materials"))):
                    base.set_material(slot, base_material)
    elif mode == "verify":
        body = recipe.required_asset(body_path, u.SkeletalMesh)
        base = recipe.required_asset(base_path, u.StaticMesh)
    else:
        raise ValueError(f"Unknown mode {mode}")
    if body.get_editor_property("skeleton") != skeleton or reference_pose(skeleton) != original_pose:
        raise RuntimeError("The canonical Merlin skeleton or its rest pose changed")
    for role, asset in (("body", body), ("base", base)):
        if str(recipe.ASSETS.get_metadata_tag(asset, SOURCE_TAG)) != contract[role]["sha256"]:
            raise RuntimeError(f"The saved Merlin {role} uses a different source FBX")
    body_bounds, base_bounds, contacts = verify_geometry(recipe, body, base, contract)
    animations = recipe.read_animations(MERLIN, skeleton)
    materials = recipe.read_materials(MERLIN, master, body, base)
    if mode == "build":
        recipe.save(body)
        recipe.save(base)
    if digest(skeleton_file) != original_skeleton_sha:
        raise RuntimeError("The canonical Merlin skeleton package unexpectedly changed on disk")
    report = {
        "previewOnly": True, "mode": mode, "sourceReport": report_path.as_posix(), "sourceContract": contract,
        "body": body.get_path_name(), "bodyBoundsUU": body_bounds, "pedestal": base.get_path_name(),
        "pedestalBoundsUU": base_bounds, "contacts": contacts, "figureTopUU": contract["figure_top_uu"],
        "canonicalSkeleton": skeleton.get_path_name(), "canonicalSkeletonSha256": original_skeleton_sha,
        "canonicalRestPoseUnchanged": True, "materialMaster": master.get_path_name(), "materials": materials,
        "animations": [animation.get_path_name() for animation in animations.values()],
    }
    Path(args["out"]).write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")


run(ARGS)
