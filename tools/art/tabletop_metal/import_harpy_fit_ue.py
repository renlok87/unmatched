"""Replace the two backed-up Harpy tabletop mesh packages in a linked worktree.

UE runner arguments: expected_project_dir, contract_report, backup_dir, out,
mode (build or verify), and build_receipt for verify. backup_dir must contain
byte-identical copies of the original SK_ and SM_*.uasset files before build.
"""

import hashlib
import json
import math
from pathlib import Path
import runpy
from types import SimpleNamespace

import unreal as u

import sys
_COMMON_TOOLS_DIR = Path(__file__).resolve().parents[2]
if str(_COMMON_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_COMMON_TOOLS_DIR))
from _common.io import load_json as _common_load_json  # noqa: E402


KEY = "Harpy"
ASSET_ID = "ASSET-HARPY-001"
SKELETON = "/Game/PipelineCandidates/Harpy/Rig/SK_Harpy_Skeleton"
SOURCE_SHA_TAG = "UM_TabletopFoldSourceFbxSha256"
FBX_INPUTS = {
    "body": ("SK_Harpy_TabletopMetalFolded.fbx", "37e81e484c9da4ece90302c2c26465cc066be2497b9c74a3c269ffa60218e752"),
    "base": ("SM_Harpy_TabletopMetalFolded_Base.fbx", "f59f35ffb0d00d7d02258e1b3e7d8996725092beb21bb0c200456d91285685fa"),
}
EXPECTED_TOP = 42.0
PEDESTAL_TOP = 5.04
PEDESTAL_RADIUS = 16.224
TOLERANCE = 0.08


def read_json(path):
    return _common_load_json(path)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def package_path(project, asset_path):
    return project / "Content" / (asset_path.removeprefix("/Game/").split(".")[0] + ".uasset")


def read_inputs(report_path):
    report = read_json(report_path)
    if report["asset_id"] != ASSET_ID or not math.isclose(report["recommended_uniform_scale"], 1.50):
        raise RuntimeError("Expected the fitted Harpy variant at the verified 1.50 figure scale")
    peaks = report["sampled_radii"]
    if set(peaks) != {"rest", "Idle", "LungeAttack", "HitReact", "DeathSettle"}:
        raise RuntimeError("Expected a resting silhouette and the original four Harpy clip envelopes")
    rest_radius = peaks["rest"]["max_radius_uu"]
    if not 19.3 < rest_radius < 19.5 or any(not 0 < row["scaled_max_radius_uu"] <= 33.6 for row in peaks.values()):
        raise RuntimeError("Harpy source report does not fit the accepted board footprint")
    inputs = {}
    for role, (expected_name, expected_sha) in FBX_INPUTS.items():
        entry = report["output"][role]
        path = (report_path.parent / expected_name).resolve()
        if (entry != {"file": expected_name, "sha256": expected_sha} or path.parent != report_path.parent
                or not path.is_file() or sha(path) != expected_sha):
            raise RuntimeError(f"Harpy {role} FBX does not match the Blender report: {path}")
        inputs[role] = {"file": path.as_posix(), "sha256": entry["sha256"]}
    return inputs, rest_radius


def reference_pose(skeleton):
    pose = u.AnimPoseExtensions.get_reference_pose(skeleton)
    result = {}
    for name in u.AnimPoseExtensions.get_bone_names(pose):
        transform = u.AnimPoseExtensions.get_ref_bone_pose(pose, name, u.AnimPoseSpaces.WORLD)
        result[str(name)] = [
            [getattr(transform.translation, axis) for axis in "xyz"],
            [getattr(transform.rotation, axis) for axis in "xyzw"],
            [getattr(transform.scale3d, axis) for axis in "xyz"],
        ]
    return result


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
        data = options.get_editor_property("skeletal_mesh_import_data")
        for key in ("update_skeleton_reference_pose", "use_t0_as_ref_pose", "import_morph_targets"):
            data.set_editor_property(key, False)
    else:
        data = options.get_editor_property("static_mesh_import_data")
        data.set_editor_property("combine_meshes", True)
        data.set_editor_property("auto_generate_collision", False)
    data.set_editor_property("import_uniform_scale", 1.0)
    data.set_editor_property("normal_import_method", u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
    return options


def replace_mesh(recipe, source, destination, asset_class, skeleton=None):
    folder, name = destination.rsplit("/", 1)
    task = u.AssetImportTask()
    for key, value in {
        "filename": source["file"], "destination_path": folder, "destination_name": name,
        "replace_existing": True, "replace_existing_settings": True, "automated": True, "save": False,
        "factory": u.FbxFactory(), "options": import_options(skeleton),
    }.items():
        task.set_editor_property(key, value)
    recipe.FACTORY.import_asset_tasks([task])
    returned = [str(path).split(".")[0] for path in task.get_editor_property("imported_object_paths")]
    if returned != [destination]:
        raise RuntimeError(f"Legacy FBX reimport must return only {destination}, received {returned}")
    asset = recipe.required_asset(destination, asset_class)
    recipe.ASSETS.set_metadata_tag(asset, SOURCE_SHA_TAG, source["sha256"])
    return asset


def read_slot_receipt(slots):
    result = []
    for slot in slots:
        overlay = slot.get_editor_property("overlay_material_interface")
        result.append({"slot": str(slot.get_editor_property("material_slot_name")),
                       "importedSlot": str(slot.get_editor_property("imported_material_slot_name")),
                       "material": slot.get_editor_property("material_interface").get_path_name(),
                       "overlayMaterial": overlay.get_path_name() if overlay else None})
    return result


def dirty_packages():
    return {str(package.get_name()) for package in u.EditorLoadingAndSavingUtils.get_dirty_content_packages()}


def disk_hashes(paths):
    return {path.as_posix(): sha(path) for path in paths}


def geometry(recipe, body, base, expected_radius):
    result = {}
    copy = u.GeometryScript_AssetUtils
    for role, asset, copy_geometry in (
        ("body", body, copy.copy_mesh_from_skeletal_mesh), ("base", base, copy.copy_mesh_from_static_mesh),
    ):
        mesh = u.DynamicMesh()
        _, outcome = copy_geometry(asset, mesh, u.GeometryScriptCopyMeshFromAssetOptions(),
                                   u.GeometryScriptMeshReadLOD())
        if "SUCCESS" not in str(outcome).upper():
            raise RuntimeError(f"Unable to read Harpy {role} LOD0 geometry: {outcome}")
        _, vectors, _ = u.GeometryScript_MeshQueries.get_all_vertex_positions(mesh, True)
        points = u.GeometryScript_List.convert_vector_list_to_array(vectors)
        radius = max(math.hypot(point.x, point.y) for point in points)
        z_range = [min(point.z for point in points), max(point.z for point in points)]
        bounds = recipe.skeletal_bounds(body) if role == "body" else recipe.pedestal_bounds(base)
        target_radius = expected_radius if role == "body" else PEDESTAL_RADIUS
        target_top = EXPECTED_TOP if role == "body" else PEDESTAL_TOP
        if abs(radius - target_radius) > TOLERANCE or abs(z_range[1] - target_top) > TOLERANCE:
            raise RuntimeError(f"Harpy {role} geometry radius/top changed during import: {radius:.5f}, {z_range}")
        if role == "base" and (abs(z_range[0]) > TOLERANCE or any(abs(v - 2*PEDESTAL_RADIUS) > TOLERANCE for v in bounds["size"][:2])):
            raise RuntimeError(f"Harpy pedestal is no longer centered or flat to the board: {bounds}")
        result[role] = {"path": asset.get_path_name(), "vertexRadiusUU": radius,
                        "vertexZRangeUU": z_range, "boundsUU": bounds}
    return result


def run(args):
    script = Path(args["script"]).resolve()
    worktree = script.parents[3]
    marker = worktree / ".git"
    if not marker.is_file() or not marker.read_text(encoding="utf-8").startswith("gitdir:"):
        raise RuntimeError(f"Harpy preview must run from a linked worktree: {worktree}")
    recipe = SimpleNamespace(**runpy.run_path(str(script.with_name("adapt_pilot_ue.py"))))
    project = recipe.checked_project(args["expected_project_dir"])
    if project != worktree / "unreal/Unmatched":
        raise RuntimeError(f"Harpy preview is not running in the script's Unreal worktree: {project}")
    mode = args["mode"]
    if mode not in ("build", "verify"):
        raise ValueError(f"Unknown Harpy fit mode {mode}")

    report_path = Path(args["contract_report"]).resolve()
    output = Path(args["out"]).resolve()
    build_receipt_path = Path(args["build_receipt"]).resolve() if mode == "verify" else None
    if output.suffix.lower() != ".json" or output in (report_path, build_receipt_path):
        raise RuntimeError("Write the Harpy import to a separate JSON receipt")
    inputs, rest_radius = read_inputs(report_path)
    body_path, base_path = recipe.mesh_paths(KEY, recipe.METAL_STAGE)
    target_paths = {"body": body_path, "base": base_path}
    asset_classes = {"body": u.SkeletalMesh, "base": u.StaticMesh}
    disk_paths = {role: package_path(project, path) for role, path in target_paths.items()}
    backup_dir = Path(args["backup_dir"]).resolve()
    if backup_dir.is_relative_to(worktree):
        raise RuntimeError(f"Place the original Harpy package backups outside the worktree: {backup_dir}")
    backup_paths = {role: backup_dir / path.name for role, path in disk_paths.items()}
    backups = {role: {"path": path.as_posix(), "sha256": sha(path)} for role, path in backup_paths.items()}
    targets = {role: {"path": path.as_posix(), "sha256": sha(path)} for role, path in disk_paths.items()}
    if mode == "build" and any(targets[role]["sha256"] != backups[role]["sha256"] for role in targets):
        raise RuntimeError("The two Harpy stage target packages no longer match their pre-import backups")

    skeleton = recipe.required_asset(SKELETON, u.Skeleton)
    master = recipe.required_asset(recipe.MASTER, u.Material)
    animations = recipe.read_animations(KEY, skeleton)
    protected = [SKELETON, recipe.MASTER, *recipe.mesh_paths(KEY, "H3LD")]
    protected.extend(clip.get_path_name().split(".")[0] for clip in animations.values())
    protected.extend(recipe.material_path(KEY, team, pedestal=base)
                     for team in ("P1", "P2") for base in (False, True))
    protected.append("/Game/PipelineCandidates/Harpy/H3LD/Textures/T_Harpy_H3LD_N")
    protected_files = [package_path(project, path) for path in protected]
    protected_sha = disk_hashes(protected_files)
    pose = reference_pose(skeleton)
    dirty_before = dirty_packages()
    if dirty_before.intersection((*target_paths.values(), *protected)):
        raise RuntimeError(f"Harpy stage or protected assets have unsaved edits: {sorted(dirty_before)}")

    body = recipe.required_asset(body_path, u.SkeletalMesh)
    base = recipe.required_asset(base_path, u.StaticMesh)
    if body.get_editor_property("skeleton") != skeleton:
        raise RuntimeError("Harpy stage is linked to a different Unreal skeleton")
    body_slots = [slot.copy() for slot in body.get_editor_property("materials")]
    base_slots = [slot.copy() for slot in base.get_editor_property("static_materials")]
    slots = {"body": read_slot_receipt(body_slots), "base": read_slot_receipt(base_slots)}
    physics = body.get_editor_property("physics_asset")
    physics_path = physics.get_path_name() if physics else None
    if mode == "build":
        folder = body_path.rsplit("/", 1)[0]
        listing = set(recipe.ASSETS.list_assets(folder, recursive=False))
        body = replace_mesh(recipe, inputs["body"], body_path, u.SkeletalMesh, skeleton)
        base = replace_mesh(recipe, inputs["base"], base_path, u.StaticMesh)
        if len(body.get_editor_property("materials")) != len(body_slots) or len(base.get_editor_property("static_materials")) != len(base_slots):
            raise RuntimeError("Harpy import changed the number of material slots")
        body.set_editor_property("materials", body_slots)
        base.set_editor_property("static_materials", base_slots)
        if body.get_editor_property("physics_asset") != physics:
            body.set_editor_property("physics_asset", physics)
        if set(recipe.ASSETS.list_assets(folder, recursive=False)) != listing:
            raise RuntimeError("Harpy reimport created an additional package")
        if disk_hashes(disk_paths.values()) != {record["path"]: record["sha256"] for record in targets.values()}:
            raise RuntimeError("Harpy target package unexpectedly wrote before explicit save")
    else:
        build_receipt = read_json(build_receipt_path)
        expected = {"mode": "build", "project": project.as_posix(), "sourceReport": report_path.as_posix(),
                    "inputs": inputs, "backups": backups, "targetsAfter": targets,
                    "protectedPackagesSha256": protected_sha, "canonicalReferencePose": pose,
                    "materialSlots": slots, "physicsAsset": physics_path}
        for key, value in expected.items():
            if build_receipt.get(key) != value:
                raise RuntimeError(f"Persisted Harpy {key} differs from its build receipt")

    if body.get_editor_property("skeleton") != skeleton or reference_pose(skeleton) != pose:
        raise RuntimeError("Harpy reimport changed its canonical skeleton or reference pose")
    for role, asset in (("body", body), ("base", base)):
        if str(recipe.ASSETS.get_metadata_tag(asset, SOURCE_SHA_TAG)) != inputs[role]["sha256"]:
            raise RuntimeError(f"Harpy {role} is missing the checked folded-FBX source hash")
    current_slots = {"body": read_slot_receipt(body.get_editor_property("materials")),
                     "base": read_slot_receipt(base.get_editor_property("static_materials"))}
    if current_slots != slots or body.get_editor_property("physics_asset") != physics:
        raise RuntimeError("Harpy reimport changed the original material slots or physics asset")
    materials = recipe.read_materials(KEY, master, body, base)
    readback = geometry(recipe, body, base, rest_radius)
    unexpected = dirty_packages() - dirty_before - set(target_paths.values())
    if unexpected or disk_hashes(protected_files) != protected_sha:
        raise RuntimeError(f"Harpy reimport changed packages outside the two stage meshes: {sorted(unexpected)}")
    if mode == "build":
        recipe.save(body)
        recipe.save(base)
    if disk_hashes(protected_files) != protected_sha:
        raise RuntimeError("A protected Harpy canonical package changed on disk")
    targets_after = {role: {"path": path.as_posix(), "sha256": sha(path)} for role, path in disk_paths.items()}
    if mode == "build" and any(targets_after[role]["sha256"] == targets[role]["sha256"] for role in targets):
        raise RuntimeError("The two folded mesh packages must both be written")
    receipt = {"mode": mode, "project": project.as_posix(), "sourceReport": report_path.as_posix(),
               "inputs": inputs, "backups": backups, "targetsAfter": targets_after,
               "canonicalSkeleton": skeleton.get_path_name(), "canonicalReferencePose": pose,
               "materialSlots": slots, "materials": materials, "physicsAsset": physics_path,
               "protectedPackagesSha256": protected_sha, "meshReadback": readback}
    if mode == "build":
        receipt["targetsBefore"] = targets
    else:
        receipt["buildReceipt"] = build_receipt_path.as_posix()
    output.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__ue_task__":
    run(ARGS)
