"""Import a validated H2 skeleton and satin-silver cast for ArtView."""

import hashlib
import json
import math
import runpy
from pathlib import Path
from types import SimpleNamespace

import unreal as u


def read(path):
    return json.loads(path.read_bytes())


def checked_source(root, relative, expected):
    path = root / relative
    if path.stat().st_size != expected["bytes"] or hashlib.sha256(path.read_bytes()).hexdigest() != expected["sha256"]:
        raise RuntimeError(f"Source digest differs for {path}")
    return {"file": path.as_posix(), "sha256": expected["sha256"]}


def get_normal(recipe, source, path, build, tag):
    if build and not recipe.ASSETS.does_asset_exist(path):
        folder, name = path.rsplit("/", 1)
        task = u.AssetImportTask()
        task.filename = source["file"]
        task.destination_path = folder
        task.destination_name = name
        task.automated = True
        task.replace_existing = False
        task.save = False
        recipe.FACTORY.import_asset_tasks([task])
        texture = recipe.required_asset(path, u.Texture2D)
        texture.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_NORMALMAP)
        texture.set_editor_property("srgb", False)
        texture.set_editor_property("flip_green_channel", False)
        recipe.ASSETS.set_metadata_tag(texture, tag, source["sha256"])
        recipe.save(texture)
    texture = recipe.required_asset(path, u.Texture2D)
    if (str(recipe.ASSETS.get_metadata_tag(texture, tag)) != source["sha256"]
            or texture.get_editor_property("compression_settings") != u.TextureCompressionSettings.TC_NORMALMAP
            or texture.get_editor_property("srgb") or texture.get_editor_property("flip_green_channel")):
        raise RuntimeError(f"Normal map readback failed for {path}")
    return texture


def verify_idle(neutral_pose_matches, idle, skeleton, expected_bones, duration):
    pose = u.AnimPoseExtensions.get_reference_pose(skeleton)
    bones = [str(bone) for bone in u.AnimPoseExtensions.get_bone_names(pose)]
    if (bones[:1] != ["SKEL_UM_Humanoid"] or set(bones[1:]) != expected_bones
            or idle.get_editor_property("skeleton") != skeleton):
        raise RuntimeError(f"Idle or canonical H2 skeleton mismatch: {bones}")
    actual_duration = idle.get_play_length()
    frames = u.AnimationLibrary.get_num_frames(idle)
    if abs(actual_duration - duration) > 0.5 / 24 or frames < 24:
        raise RuntimeError(f"Expected a one-second board pose, got {actual_duration:.4f} s and {frames} frames")
    for bone in bones:
        ref = u.AnimPoseExtensions.get_ref_bone_pose(pose, bone, u.AnimPoseSpaces.LOCAL)
        for frame in (0, frames // 2, frames - 1):
            actual = u.AnimationLibrary.get_bone_pose_for_frame(idle, bone, frame, False)
            if not neutral_pose_matches(ref, actual):
                raise RuntimeError(f"Board pose moves {bone} at frame {frame}: {ref} -> {actual}")
    return {"path": idle.get_path_name(), "durationSeconds": actual_duration, "frames": frames, "bones": bones}


def read_lod0(asset, copy_mesh):
    mesh = u.DynamicMesh()
    _, outcome = copy_mesh(asset, mesh, u.GeometryScriptCopyMeshFromAssetOptions(), u.GeometryScriptMeshReadLOD())
    if "SUCCESS" not in str(outcome).upper():
        raise RuntimeError(f"Could not read back LOD0 for {asset.get_path_name()}: {outcome}")
    return mesh


def verify_geometry(recipe, body, pedestal, expected, radius):
    bounds, base_bounds = recipe.skeletal_bounds(body), recipe.pedestal_bounds(pedestal)
    top = bounds["center"][2] + bounds["halfSize"][2]
    if (abs(top - expected["skeletal"]["max"][2]) > 0.15
            or any(abs(size - 2 * radius) > 0.05 for size in base_bounds["size"][:2])
            or any(abs(base_bounds[b][2] - expected["base"][e][2]) > 0.05
                   for b, e in (("minimum", "min"), ("maximum", "max")))):
        raise RuntimeError(f"H2 body or cast pedestal dimensions changed: {bounds}, {base_bounds}")
    copy = u.GeometryScript_AssetUtils
    body_mesh = read_lod0(body, copy.copy_mesh_from_skeletal_mesh)
    base_mesh = read_lod0(pedestal, copy.copy_mesh_from_static_mesh)
    _, vectors, _ = u.GeometryScript_MeshQueries.get_all_vertex_positions(body_mesh, True)
    vertices = u.GeometryScript_List.convert_vector_list_to_array(vectors)
    surface = base_bounds["maximum"][2]
    feet = {}
    for label, sign in (("left", -1), ("right", 1)):
        sole = min((vertex for vertex in vertices if sign * vertex.y > 0), key=lambda vertex: vertex.z)
        point = recipe.xyz(sole)
        if abs(point[2] - surface) > 0.35 or math.hypot(*point[:2]) > radius - 1.10:
            raise RuntimeError(f"{label} foot lost contact with the pedestal: {point}")
        feet[label] = point
    return {"bodyBoundsUU": bounds, "pedestalBoundsUU": base_bounds, "contactsUU": feet, "figureTopUU": top,
            "bodyLod0Triangles": body_mesh.get_triangle_count(), "pedestalLod0Triangles": base_mesh.get_triangle_count()}


def run(args):
    directory = Path(args["script"]).parent
    recipe = SimpleNamespace(**runpy.run_path(str(directory / "adapt_pilot_ue.py")))
    common = runpy.run_path(str(directory / "import_source_cast_batch_ue.py"))
    rims = runpy.run_path(str(directory / "paint_pedestal_rims_ue.py"))
    project = recipe.checked_project(args["expected_project_dir"])
    root = project.parents[1]
    name, mode = args["name"], args["mode"]
    if mode not in {"build", "verify"}:
        raise ValueError(f"Unknown mode {mode}")
    build = mode == "build"
    run_dir = root / args["h2_run"]
    rig = read(run_dir / "reports/rig-report.json")
    manifest = read(run_dir / "reports/run-manifest.json")
    if not (rig["passed"] and read(run_dir / "reports/seams-report.json")["passed"]
            and read(run_dir / "reports/probes-report.json")["passed"]):
        raise RuntimeError(f"The H2 export did not pass validation: {run_dir}")
    sources = {}
    for role, relative in (("body", f"export/SK_{name}_H2.fbx"), ("base", f"export/SM_{name}_H2_Base.fbx"),
                           ("normal", f"textures/T_{name}_H2_2K_N.png")):
        sources[role] = checked_source(run_dir, relative, manifest["outputs"][relative])
    idle_author = read(root / args["idle_author"])["clips"]["Idle"]
    if not idle_author["passed"] or idle_author["target_sha256"] != sources["body"]["sha256"]:
        raise RuntimeError("Neutral Idle does not target the selected H2 export")
    sources["idle"] = checked_source(root, idle_author["fbx"]["path"], idle_author["fbx"])

    key_root = f"/Game/PipelineCandidates/{name}"
    carrier = recipe.required_asset(f"{key_root}/Rig/SK_{name}", u.SkeletalMesh)
    skeleton = recipe.required_asset(f"{key_root}/Rig/SK_{name}_Skeleton", u.Skeleton)
    tag = common["SOURCE_TAG"]
    if carrier.get_editor_property("skeleton") != skeleton or str(recipe.ASSETS.get_metadata_tag(carrier, tag)) != sources["body"]["sha256"]:
        raise RuntimeError("Canonical skeleton carrier did not come from the validated H2 FBX")
    body_path, base_path = recipe.mesh_paths(name, recipe.METAL_STAGE)
    load = common["load_source_asset"]
    body = load(recipe, sources["body"], body_path, u.SkeletalMesh, "body", mode, skeleton=skeleton)
    if body.get_editor_property("skeleton") != skeleton:
        raise RuntimeError("Imported cast uses a different skeleton")
    expected = rig["expected_ue_bounds_uu_at_import_scale_1"]
    pedestal_master = recipe.required_asset(recipe.PEDESTAL_MASTER, u.Material)
    master = recipe.required_asset(recipe.MASTER, u.Material)
    radius = recipe.PEDESTAL_RADIUS_UU
    if build and not recipe.ASSETS.does_asset_exist(base_path):
        base = recipe.build_pedestal_at_height(base_path, radius, expected["base"]["min"][2], expected["base"]["max"][2])
        recipe.ASSETS.set_metadata_tag(base, tag, sources["base"]["sha256"])
    else:
        base = recipe.required_asset(base_path, u.StaticMesh)
    if str(recipe.ASSETS.get_metadata_tag(base, tag)) != sources["base"]["sha256"]:
        raise RuntimeError("Saved pedestal did not use the validated H2 support planes")
    sources["base"]["usage"] = "H2 support planes for a procedural tabletop pedestal"
    normal_path = f"{key_root}/TabletopMetal/Textures/T_{name}_TabletopMetal_N"
    normal = get_normal(recipe, sources["normal"], normal_path, build, tag)
    geometry = verify_geometry(recipe, body, base, expected, radius)
    idle = load(recipe, sources["idle"], f"{key_root}/H2Anim/AM_{name}_Idle", u.AnimSequence, "idle", mode, skeleton)
    idle_readback = verify_idle(common["neutral_pose_matches"], idle, skeleton,
                                {bone.replace(".", "_") for bone in rig["bones"]}, idle_author["duration_s"])
    if build:
        flat = recipe.required_asset(recipe.FLAT_NORMAL, u.Texture2D)
        for team in ("P1", "P2"):
            body_material = recipe.make_instance(recipe.material_path(name, team), master, normal)
            base_material = recipe.make_instance(recipe.material_path(name, team, pedestal=True), master, flat)
            if team == "P1":
                recipe.set_body_material(body, body_material)
                for slot in range(len(base.get_editor_property("static_materials"))):
                    base.set_material(slot, base_material)
        for asset in (body, base, idle):
            recipe.save(asset)
    rim_readback = rims["paint_or_check"](recipe, name, pedestal_master, mode)
    materials = recipe.read_materials(name, master, body, base)
    for team in ("P1", "P2"):
        material_name = recipe.material_path(name, team).rsplit("/", 1)[1]
        if materials[material_name]["normal"] != normal.get_path_name():
            raise RuntimeError(f"{material_name} does not use the validated H2 normal map")
    report = {"mode": mode, "previewOnly": True, "sources": sources,
              "body": body.get_path_name(), "skeleton": skeleton.get_path_name(), "pedestal": base.get_path_name(),
              "idleOnly": idle_readback, "rim": rim_readback, "materials": materials, **geometry}
    Path(args["out"]).write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__ue_task__":
    run(ARGS)
