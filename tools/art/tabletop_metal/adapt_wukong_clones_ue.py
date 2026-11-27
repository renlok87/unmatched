"""Copy the checked tabletop Wukong cast into the shared Clones lookup path.

Run as an Unreal Python task with expected_project_dir, mode=build|verify,
and out. The three Clones share this one mesh set and Wukong's existing skeleton.
"""

import hashlib
import json
import math
import runpy
import struct
from pathlib import Path
from types import SimpleNamespace

import unreal as u


SOURCE = "SunWukong"
CLONE = "SunWukongClone"
SOURCE_ASSET_ID = "ASSET-SUN-WUKONG-001"
SOURCE_TAG = "UM_TabletopCloneSource"
HASH_TAG = "UM_TabletopCloneSourceSHA256"


def idle_path(key):
    return f"/Game/PipelineCandidates/{key}/H2Anim/AM_{key}_Idle"


def package_hash(project, asset_path):
    relative = asset_path.removeprefix("/Game/").split(".")[0]
    return hashlib.sha256((project / "Content" / f"{relative}.uasset").read_bytes()).hexdigest()


def geometry(asset, copy_mesh, bounds):
    mesh = u.DynamicMesh()
    _, outcome = copy_mesh(asset, mesh, u.GeometryScriptCopyMeshFromAssetOptions(),
                           u.GeometryScriptMeshReadLOD())
    if "SUCCESS" not in str(outcome).upper():
        raise RuntimeError(f"Could not read LOD0 geometry for {asset.get_path_name()}: {outcome}")
    queries = u.GeometryScript_MeshQueries
    _, point_list, vertex_gaps = queries.get_all_vertex_positions(mesh, False)
    _, triangle_list, triangle_gaps = queries.get_all_triangle_indices(mesh, False)
    arrays = u.GeometryScript_List
    points = arrays.convert_vector_list_to_array(point_list)
    triangles = arrays.convert_triangle_list_to_array(triangle_list)
    if not points or not triangles:
        raise RuntimeError(f"Empty LOD0 geometry for {asset.get_path_name()}")
    digest = hashlib.sha256()
    for point in points:
        digest.update(struct.pack("<3d", point.x, point.y, point.z))
    for tri in triangles:
        digest.update(struct.pack("<3i", tri.x, tri.y, tri.z))
    return {
        "boundsUU": bounds(asset), "geometrySha256": digest.hexdigest(),
        "vertices": mesh.get_vertex_count() if vertex_gaps else len(points),
        "triangles": mesh.get_triangle_count() if triangle_gaps else len(triangles),
        "radiusUU": max(math.hypot(p.x, p.y) for p in points),
        "topUU": max(p.z for p in points),
    }


def idle_signature(clip, skeleton):
    if clip.get_editor_property("skeleton") != skeleton or not math.isclose(clip.get_play_length(), 1.0, abs_tol=0.001):
        raise RuntimeError(f"Expected the original one-second Wukong Idle: {clip.get_path_name()}")
    pose = u.AnimPoseExtensions.get_reference_pose(skeleton)
    bones = u.AnimPoseExtensions.get_bone_names(pose)
    if len(bones) != 1:
        raise RuntimeError(f"Wukong tabletop Idle requires one rigid root, got {bones}")
    frames = u.AnimationLibrary.get_num_frames(clip)
    sampled = []
    for frame in (0, frames // 2, max(0, frames - 1)):
        transform = u.AnimationLibrary.get_bone_pose_for_frame(clip, bones[0], frame, False)
        sampled.append([
            *(getattr(transform.translation, axis) for axis in "xyz"),
            *(getattr(transform.rotation, axis) for axis in "xyzw"),
            *(getattr(transform.scale3d, axis) for axis in "xyz"),
        ])
    return {"seconds": clip.get_play_length(), "frames": frames, "root": str(bones[0]), "samples": sampled}


def run(args):
    script = Path(args["script"]).resolve()
    recipe = SimpleNamespace(**runpy.run_path(str(script.with_name("adapt_pilot_ue.py"))))
    project = recipe.checked_project(args["expected_project_dir"])
    if not (project.parents[1] / ".git").is_file():
        raise RuntimeError(f"Clones may only be adapted in a linked worktree, got {project}")
    mode = args["mode"]
    if mode not in {"build", "verify"}:
        raise ValueError(f"Unknown mode {mode}")

    kinds = {
        "body": u.SkeletalMesh, "base": u.StaticMesh, "idle": u.AnimSequence,
        "bodyP1": u.MaterialInstanceConstant, "bodyP2": u.MaterialInstanceConstant,
        "baseP1": u.MaterialInstanceConstant, "baseP2": u.MaterialInstanceConstant,
    }
    wanted = {}
    for key in (SOURCE, CLONE):
        body, base = recipe.mesh_paths(key, recipe.METAL_STAGE)
        wanted[key] = {"body": body, "base": base, "idle": idle_path(key)}
        for role, is_base in (("body", False), ("base", True)):
            for team in ("P1", "P2"):
                wanted[key][role + team] = recipe.material_path(key, team, pedestal=is_base)
    source = {part: recipe.required_asset(wanted[SOURCE][part], kind) for part, kind in kinds.items()}
    skeleton = source["body"].get_editor_property("skeleton")
    if not skeleton:
        raise RuntimeError("The original Wukong cast has no skeleton")
    source_hashes = {part: package_hash(project, path) for part, path in wanted[SOURCE].items()}
    skeleton_hash = package_hash(project, skeleton.get_path_name())
    master = recipe.required_asset(recipe.MASTER, u.Material)
    rim_master = recipe.required_asset(recipe.PEDESTAL_MASTER, u.Material)
    check_rim = runpy.run_path(str(script.with_name("paint_pedestal_rims_ue.py")))["paint_or_check"]
    source_materials = recipe.read_materials(SOURCE, master, source["body"], source["base"])
    source_rim = check_rim(recipe, SOURCE, rim_master, "verify")
    source_idle = idle_signature(source["idle"], skeleton)

    target = {}
    for part, kind in kinds.items():
        destination = wanted[CLONE][part]
        if mode == "verify" or recipe.ASSETS.does_asset_exist(destination):
            obj = recipe.required_asset(destination, kind)
            actual_source = recipe.ASSETS.get_metadata_tag(obj, SOURCE_TAG)
            actual_hash = recipe.ASSETS.get_metadata_tag(obj, HASH_TAG)
            if (actual_source, actual_hash) != (wanted[SOURCE][part], source_hashes[part]):
                raise RuntimeError(f"Refusing existing clone asset with other provenance: {destination}")
            target[part] = obj
    if mode == "build":
        for part, kind in kinds.items():
            if part not in target:
                obj = recipe.duplicate(wanted[SOURCE][part], wanted[CLONE][part], kind)
                recipe.ASSETS.set_metadata_tag(obj, SOURCE_TAG, wanted[SOURCE][part])
                recipe.ASSETS.set_metadata_tag(obj, HASH_TAG, source_hashes[part])
                target[part] = obj
        recipe.set_body_material(target["body"], target["bodyP1"])
        for index in range(len(target["base"].get_editor_property("static_materials"))):
            target["base"].set_material(index, target["baseP1"])

    copy = u.GeometryScript_AssetUtils
    meshes = {}
    for part, extractor, bounds in (("body", copy.copy_mesh_from_skeletal_mesh, recipe.skeletal_bounds),
                                    ("base", copy.copy_mesh_from_static_mesh, recipe.pedestal_bounds)):
        original = geometry(source[part], extractor, bounds)
        reused = geometry(target[part], extractor, bounds)
        if original != reused:
            raise RuntimeError(f"Clones {part} does not have Wukong's exact checked LOD0 geometry and bounds")
        meshes[part] = reused
    clone_idle = idle_signature(target["idle"], skeleton)
    if target["body"].get_editor_property("skeleton") != skeleton or clone_idle != source_idle:
        raise RuntimeError("The cloned body and Idle must share the original Wukong skeleton and Idle data")
    clone_materials = recipe.read_materials(CLONE, master, target["body"], target["base"])
    for part in ("bodyP1", "bodyP2", "baseP1", "baseP2"):
        before = source_materials[source[part].get_name()]
        after = clone_materials[target[part].get_name()]
        if {k: v for k, v in before.items() if k != "path"} != {k: v for k, v in after.items() if k != "path"}:
            raise RuntimeError(f"Clones {part} changed Wukong's material inputs")
    clone_rim = check_rim(recipe, CLONE, rim_master, "verify")
    if source_rim["radiusUU"] != clone_rim["radiusUU"]:
        raise RuntimeError("The clone painted rim changed Wukong's pedestal radius")

    if mode == "build":
        for part in ("bodyP1", "bodyP2", "baseP1", "baseP2", "body", "base", "idle"):
            recipe.save(target[part])
    if (source_hashes != {part: package_hash(project, path) for part, path in wanted[SOURCE].items()}
            or skeleton_hash != package_hash(project, skeleton.get_path_name())):
        raise RuntimeError("Original Wukong packages changed during clone adaptation")
    report = {
        "mode": mode, "sourceAssetId": SOURCE_ASSET_ID, "sourceKey": SOURCE, "key": CLONE,
        "fighterName": "Clones", "role": "sidekick", "instances": 3,
        "sourcePackages": wanted[SOURCE], "sourcePackageSHA256": source_hashes,
        "sharedSkeleton": skeleton.get_path_name(), "sharedSkeletonSHA256": skeleton_hash,
        "packages": wanted[CLONE], "packageSHA256": {part: package_hash(project, path)
                                                   for part, path in wanted[CLONE].items()},
        "meshes": meshes, "idle": clone_idle, "materials": clone_materials, "teamRim": clone_rim,
    }
    Path(args["out"]).write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__ue_task__":
    run(ARGS)
