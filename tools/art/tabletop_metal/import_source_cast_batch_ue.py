"""Import one batch of standalone rigid tabletop previews via the UE runner.

Use mode="build" to create packages or mode="verify" for independent readback.
Supply expected_project_dir and source_dir. Each confirmed figure has its own
<Key>/build-report.json beneath source_dir. No registry or production clips are
written by this recipe. Batch 03 is the default. Set batch="batch-04" to import
Alice, Huntsman and The Genie, or batch="batch-05" for Bigfoot, Robin Hood,
Chupacabra and Bloody Mary. Batch 06 imports Little Red, Sun Wukong and Yennenga.
Huntsman is already imported by batch 04 and can be used as a comparator.
Batch 07 imports Oda Nobunaga, Tomoe Gozen, Blackbeard and one shared Ashigaru mesh.
Batch 08 imports Harry Houdini, Bess and one shared PirateCrewman mesh.
Batch 14 imports Titania and four distinct sidekick sculpts, including the
shared Actor mesh for Shakespeare's three Actors.
"""

import hashlib
import importlib.util
import json
import math
from itertools import combinations
from pathlib import Path

import unreal as u


BATCHES = {
    "batch-03": {
        "Patroclus": ("ASSET-PATROCLUS-001", False), "Sinbad": ("ASSET-SINBAD-001", True),
        "ThePorter": ("ASSET-THE-PORTER-001", False), "SherlockHolmes": ("ASSET-SHERLOCK-HOLMES-001", True),
    },
    "batch-04": {
        "Alice": ("ASSET-ALICE-001", True), "Huntsman": ("ASSET-HUNTSMAN-001", False),
        "TheGenie": ("ASSET-THE-GENIE-001", True),
    },
    "batch-05": {
        "Bigfoot": ("ASSET-BIGFOOT-001", True), "RobinHood": ("ASSET-ROBIN-HOOD-001", True),
        "Chupacabra": ("ASSET-CHUPACABRA-001", True), "BloodyMary": ("ASSET-BLOODY-MARY-001", True),
    },
    "batch-06": {
        "LittleRed": ("ASSET-LITTLE-RED-001", True), "SunWukong": ("ASSET-SUN-WUKONG-001", True),
        "Yennenga": ("ASSET-YENNENGA-001", True),
    },
    "batch-07": {
        "OdaNobunaga": ("ASSET-ODA-NOBUNAGA-001", True), "TomoeGozen": ("ASSET-TOMOE-GOZEN-001", True),
        "Blackbeard": ("ASSET-BLACKBEARD-001", True), "Ashigaru": ("ASSET-ASHIGARU-001", False),
    },
    "batch-08": {
        "HarryHoudini": ("ASSET-HARRY-HOUDINI-001", True), "BessHoudini": ("ASSET-BESS-HOUDINI-001", False),
        "PirateCrewman": ("ASSET-PIRATE-CREWMAN-001", False),
    },
    "batch-09": {
        "Dracula": ("ASSET-DRACULA-001", True), "SisterWife": ("ASSET-SISTER-WIFE-001", False),
        "InvisibleMan": ("ASSET-INVISIBLE-MAN-001", True), "DrJekyll": ("ASSET-DR-JEKYLL-001", True),
    },
    "batch-10": {
        "MrHyde": ("ASSET-MR-HYDE-001", True), "LittleJohn": ("ASSET-LITTLE-JOHN-001", False),
        "Wiglaf": ("ASSET-WIGLAF-001", False), "Hamlet": ("ASSET-HAMLET-001", True),
    },
    "batch-11": {
        "WilliamShakespeare": ("ASSET-WILLIAM-SHAKESPEARE-001", True), "Pandora": ("ASSET-PANDORA-001", True),
        "WaywardSister": ("ASSET-WAYWARD-SISTER-001", True), "WaywardSister2": ("ASSET-WAYWARD-SISTER-2-001", True),
        "WaywardSister3": ("ASSET-WAYWARD-SISTER-3-001", True),
    },
    "batch-12": {
        "AnnieChristmas": ("ASSET-ANNIE-CHRISTMAS-001", True), "NikolaTesla": ("ASSET-NIKOLA-TESLA-001", True),
        "DrJillTrent": ("ASSET-DR-JILL-TRENT-001", True),
    },
    "batch-14": {
        "Titania": ("ASSET-TITANIA-001", True), "ShakespeareActor": ("ASSET-SHAKESPEARE-ACTOR-001", False),
        "Oberon": ("ASSET-OBERON-001", False), "Charlie": ("ASSET-CHARLIE-001", False),
        "Daisy": ("ASSET-DAISY-001", False),
    },
    "batch-17": {
        "Faith": ("ASSET-FAITH-001", False),
    },
}
SOURCE_TAG = "UM_SourceFbxSha256"
CONTACT_TOLERANCE_UU = 0.35
EXTENT_TOLERANCE_UU = 0.15
IDLE_FPS = 24
FEET = {"left_foot", "right_foot"}
PAWS = {"fore.L", "fore.R", "hind.L", "hind.R"}
FOUR_PAW_CASTS = {"Wolf", "TheJackalope"}
LAMP_ANCHORS = {"lamp_left", "lamp_right", "lamp_front"}
TRAIN_ANCHORS = {"gown_left", "gown_right", "gown_rear"}
GROUNDED_PROPS = {
    "SunWukong": {"staff"}, "Yennenga": {"spear"},
    "TomoeGozen": {"naginata"}, "Ashigaru": {"yari"},
    "LittleJohn": {"staff"},
    "WaywardSister": {"staff"}, "WaywardSister2": {"staff"},
    "AnnieChristmas": {"pole"},
}
STRICT_CAST_SPECS = {name: spec for batch, figures in BATCHES.items() if batch >= "batch-05"
                     for name, spec in figures.items()}


def shared_recipe(script):
    path = Path(script).with_name("adapt_pilot_ue.py")
    spec = importlib.util.spec_from_file_location("tabletop_metal_adaptation", path)
    recipe = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(recipe)
    return recipe


def paw_support_radius(base):
    # The generated 64-sided pedestal top is inset 1.10 UU from the wall.
    return (base["diameter_uu"] / 2 - 1.10) * math.cos(math.pi / 64)


def check_export_contacts(name, anchors, base):
    four_paws = name in FOUR_PAW_CASTS
    if four_paws:
        required, optional = PAWS, set()
    elif name == "TheGenie":
        required, optional = LAMP_ANCHORS, {"lamp_back"}
    elif name == "SisterWife":
        required, optional = TRAIN_ANCHORS, set()
    else:
        required = FEET | GROUNDED_PROPS.get(name, set())
        optional = {"axe"} if name == "Huntsman" else set()
    if not required <= anchors.keys() <= required | optional or any(
            not isinstance(xyz, (list, tuple)) or len(xyz) != 3 for xyz in anchors.values()):
        raise RuntimeError(f"{name} needs XYZ contacts for {sorted(required)}; optional {sorted(optional)}")
    if four_paws:
        if not all(type(value) in (int, float) and math.isfinite(value)
                   for xyz in anchors.values() for value in xyz):
            raise RuntimeError(f"{name} paw contacts need finite XYZ coordinates")
        base_dims = (base["diameter_uu"], base["bottom_uu"], base["top_uu"])
        if (not all(type(value) in (int, float) and math.isfinite(value) for value in base_dims)
                or paw_support_radius(base) <= 0):
            raise RuntimeError(f"{name} pedestal needs finite numeric dimensions and a positive flat top")
    if any(abs(xyz[2] - base["top_uu"]) > CONTACT_TOLERANCE_UU for xyz in anchors.values()):
        raise RuntimeError(f"{name} exported contacts do not meet the pedestal top")
    if name in BATCHES["batch-03"]:
        return

    radius = paw_support_radius(base) if four_paws else base["diameter_uu"] / 2
    if any(not all(math.isfinite(v) for v in xyz) or math.hypot(*xyz[:2]) > radius
           for xyz in anchors.values()):
        surface = "flat pedestal top" if four_paws else "round pedestal"
        raise RuntimeError(f"{name} exported contact is outside the {surface}")
    span = 2 * CONTACT_TOLERANCE_UU
    footprint = four_paws or name in {"TheGenie", "SisterWife"}
    if (name in STRICT_CAST_SPECS or footprint) and any(
            math.dist(a[:2], b[:2]) <= span for a, b in combinations(anchors.values(), 2)):
        raise RuntimeError(f"{name} pedestal contacts coincide within the import tolerance")
    if four_paws:
        # In the UE report +X faces forward, and the creature's left is -Y.
        if (any(anchors[f"fore.{side}"][0] - anchors[f"hind.{side}"][0] <= span for side in ("L", "R"))
                or any(anchors[f"{pair}.R"][1] - anchors[f"{pair}.L"][1] <= span for pair in ("fore", "hind"))):
            raise RuntimeError(f"{name} paw contacts do not match their fore/hind and left/right labels")
    if footprint:
        xy_points = [xyz[:2] for xyz in anchors.values()]
        largest_area_twice = max(
            abs((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]))
            for a, b, c in combinations(xy_points, 3)
        )
        if largest_area_twice <= span ** 2:
            raise RuntimeError(f"{name} pedestal contacts do not span its footprint")


def read_contract(source_dir, name, asset_id, expected_diameter):
    report_path = source_dir / name / "build-report.json"
    report = json.loads(report_path.read_text(encoding="utf-8-sig"))
    if report["schema"] != "unmatched.tabletop-metal-source-cast/1" or report["asset_id"] != asset_id:
        raise RuntimeError(f"Unexpected project source report for {name}")
    contract = report["ue_import_contract"]
    root_bone = contract.get("root_bone", "root")
    rig = report["readback"]["rig"]
    idle_frames = report["readback"]["idle_frames"]
    if (rig["bones"] != [root_bone] or rig["all_vertices_weighted_to"] != root_bone
            or rig["max_bone_rest_drift_m"] > 0.00001 or len(idle_frames) != 2
            or abs(idle_frames[1] - idle_frames[0] - IDLE_FPS) > 0.01):
        raise RuntimeError(f"Blender rigid-body or idle readback failed for {name}")
    for role in ("body", "base", "idle"):
        item = contract[role]
        path = (report_path.parent / item["file"]).resolve()
        if not path.is_relative_to(report_path.parent) or path.suffix.lower() != ".fbx":
            raise RuntimeError(f"{name} {role} is outside its source package: {path}")
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != item["sha256"]:
            raise RuntimeError(f"{name} {role} FBX does not match the source report")
        item["file"] = path.as_posix()
    base = contract["base"]
    check_export_contacts(name, contract["anchors_uu"], base)
    diameter = base["diameter_uu"]
    if name in STRICT_CAST_SPECS or name in FOUR_PAW_CASTS:
        bottom, top = base["bottom_uu"], base["top_uu"]
        _, is_hero = STRICT_CAST_SPECS.get(name, (asset_id, False))
        expected_top = 6 if is_hero else 5
        if (not all(math.isfinite(dim) for dim in (diameter, bottom, top))
                or abs(bottom) > EXTENT_TOLERANCE_UU or abs(top - expected_top) > EXTENT_TOLERANCE_UU):
            raise RuntimeError(f"{name} exported pedestal must extend from Z=0 to Z={expected_top} UU")
    if abs(diameter - expected_diameter) > EXTENT_TOLERANCE_UU:
        raise RuntimeError(f"{name} exported pedestal does not fit its team ring")
    if abs(contract["idle"]["duration_s"] - 1.0) > 0.5 / IDLE_FPS:
        raise RuntimeError(f"{name} exported idle does not match the 1 s preview contract")
    contract["root_bone"] = root_bone
    contract["projectSources"] = report["sources"]
    return contract


def import_options(role, skeleton):
    kind = {
        "body": u.FBXImportType.FBXIT_SKELETAL_MESH,
        "base": u.FBXImportType.FBXIT_STATIC_MESH,
        "idle": u.FBXImportType.FBXIT_ANIMATION,
    }[role]
    options = u.FbxImportUI()
    for key, value in {
        "automated_import_should_detect_type": False, "import_mesh": role != "idle",
        "import_as_skeletal": role != "base", "mesh_type_to_import": kind, "original_import_type": kind,
        "import_materials": False, "import_textures": False, "import_animations": role == "idle",
        "create_physics_asset": False,
    }.items():
        options.set_editor_property(key, value)
    if role == "idle":
        options.set_editor_property("skeleton", skeleton)
        settings = options.get_editor_property("anim_sequence_import_data")
        settings.set_editor_property("animation_length", u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME)
        settings.set_editor_property("use_default_sample_rate", False)
        settings.set_editor_property("custom_sample_rate", IDLE_FPS)
    else:
        data = "skeletal_mesh_import_data" if role == "body" else "static_mesh_import_data"
        settings = options.get_editor_property(data)
        settings.set_editor_property("normal_import_method", u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
        if role == "body":
            settings.set_editor_property("import_morph_targets", False)
            settings.set_editor_property("use_t0_as_ref_pose", False)
            if skeleton is not None:
                options.set_editor_property("skeleton", skeleton)
                settings.set_editor_property("update_skeleton_reference_pose", False)
        else:
            settings.set_editor_property("auto_generate_collision", False)
            settings.set_editor_property("combine_meshes", True)
    settings.set_editor_property("import_uniform_scale", 1.0)
    return options


def load_source_asset(recipe, source, destination, asset_class, role, mode, skeleton=None, allowed_extra=None):
    if mode == "build" and not recipe.ASSETS.does_asset_exist(destination):
        folder, asset_name = destination.rsplit("/", 1)
        task = u.AssetImportTask()
        for key, value in {
            "filename": source["file"], "destination_path": folder, "destination_name": asset_name,
            "replace_existing": False, "automated": True, "save": False, "factory": u.FbxFactory(),
            "options": import_options(role, skeleton),
        }.items():
            task.set_editor_property(key, value)
        recipe.FACTORY.import_asset_tasks([task])
        imported = {str(path).split(".")[0] for path in task.get_editor_property("imported_object_paths")}
        allowed = {destination, allowed_extra} if allowed_extra else {destination}
        if destination not in imported or imported - allowed:
            raise RuntimeError(f"Unexpected imports for {destination}: {sorted(imported)}")
        asset = recipe.required_asset(destination, asset_class)
        recipe.ASSETS.set_metadata_tag(asset, SOURCE_TAG, source["sha256"])
        return asset
    asset = recipe.required_asset(destination, asset_class)
    if str(recipe.ASSETS.get_metadata_tag(asset, SOURCE_TAG)) != source["sha256"]:
        raise RuntimeError(f"Another source occupies {destination}")
    return asset


def verify_geometry(recipe, name, body, base, contract):
    body_bounds = recipe.skeletal_bounds(body)
    base_bounds = recipe.pedestal_bounds(base)
    body_top = body_bounds["center"][2] + body_bounds["halfSize"][2]
    base_contract = contract["base"]
    if abs(body_top - contract["body"]["top_uu"]) > EXTENT_TOLERANCE_UU:
        raise RuntimeError(f"{name} imported body top differs: {body_top:.4f} UU")
    if any(abs(d - base_contract["diameter_uu"]) > EXTENT_TOLERANCE_UU for d in base_bounds["size"][:2]):
        raise RuntimeError(f"{name} imported pedestal diameter differs: {base_bounds['size']}")
    if (abs(base_bounds["minimum"][2] - base_contract["bottom_uu"]) > EXTENT_TOLERANCE_UU
            or abs(base_bounds["maximum"][2] - base_contract["top_uu"]) > EXTENT_TOLERANCE_UU):
        raise RuntimeError(f"{name} imported pedestal floor or upper plane differs: {base_bounds}")
    if any(abs(base_bounds["minimum"][i] + base_bounds["maximum"][i]) > EXTENT_TOLERANCE_UU for i in range(2)):
        raise RuntimeError(f"{name} imported pedestal moved off its origin")

    mesh = u.DynamicMesh()
    _, outcome = u.GeometryScript_AssetUtils.copy_mesh_from_skeletal_mesh(
        body, mesh, u.GeometryScriptCopyMeshFromAssetOptions(), u.GeometryScriptMeshReadLOD())
    if "SUCCESS" not in str(outcome).upper():
        raise RuntimeError(f"{name} LOD0 readback failed: {outcome}")
    _, vertex_list, _ = u.GeometryScript_MeshQueries.get_all_vertex_positions(mesh, True)
    vertices = [(p.x, p.y, p.z) for p in u.GeometryScript_List.convert_vector_list_to_array(vertex_list)]
    contacts = {}
    support_radius = paw_support_radius(base_contract) if name in FOUR_PAW_CASTS else None
    for label, point in contract["anchors_uu"].items():
        nearest = min(vertices, key=lambda vertex: math.dist(vertex, point))
        error = math.dist(nearest, point)
        if error > CONTACT_TOLERANCE_UU or abs(nearest[2] - base_bounds["maximum"][2]) > CONTACT_TOLERANCE_UU:
            raise RuntimeError(f"{name} imported {label} contact differs: {nearest}, expected {point}")
        if support_radius is not None and math.hypot(*nearest[:2]) > support_radius:
            raise RuntimeError(f"{name} imported {label} is outside the flat pedestal top: {nearest}")
        contacts[label] = {"expectedUU": point, "importedUU": nearest, "errorUU": round(error, 5)}
    return {"bodyBoundsUU": body_bounds, "pedestalBoundsUU": base_bounds, "contacts": contacts}


def neutral_pose_matches(expected, actual):
    def components(vector):
        return (vector.x, vector.y, vector.z)

    rotation_dot = sum(getattr(expected.rotation, axis) * getattr(actual.rotation, axis) for axis in "xyzw")
    return (math.dist(components(expected.translation), components(actual.translation)) <= 0.01
            and abs(abs(rotation_dot) - 1) <= 0.001
            and math.dist(components(expected.scale3d), components(actual.scale3d)) <= 0.001)


def verify_idle(name, skeleton, idle, contract):
    rt = contract["root_bone"]
    pose = u.AnimPoseExtensions.get_reference_pose(skeleton)
    bones = [str(bone) for bone in u.AnimPoseExtensions.get_bone_names(pose)]
    if bones != [rt] or idle.get_editor_property("skeleton") != skeleton:
        raise RuntimeError(f"{name} requires its own one-bone skeleton, got {bones}")
    duration = idle.get_play_length()
    if abs(duration - contract["idle"]["duration_s"]) > 0.5 / IDLE_FPS:
        raise RuntimeError(f"{name} imported idle lasts {duration:.4f} s")
    frames = u.AnimationLibrary.get_num_frames(idle)
    origin = u.AnimPoseExtensions.get_ref_bone_pose(pose, rt, u.AnimPoseSpaces.WORLD)
    for frame in (0, frames // 2, max(0, frames - 1)):
        sampled = u.AnimationLibrary.get_bone_pose_for_frame(idle, rt, frame, False)
        if not neutral_pose_matches(origin, sampled):
            raise RuntimeError(f"{name} preview idle moves the root")
    return {"path": idle.get_path_name(), "durationSeconds": duration, "frames": frames, "rootBone": rt}


def verify_source_cast(recipe, name, master, contract, mode):
    body_path, base_path = recipe.mesh_paths(name, recipe.METAL_STAGE)
    skeleton_path = body_path + "_Skeleton"
    idle_path = f"/Game/PipelineCandidates/{name}/H2Anim/AM_{name}_Idle"
    body = load_source_asset(recipe, contract["body"], body_path, u.SkeletalMesh, "body", mode,
                             allowed_extra=skeleton_path)
    skeleton = recipe.required_asset(skeleton_path, u.Skeleton)
    if body.get_editor_property("skeleton") != skeleton:
        raise RuntimeError(f"{name} mesh uses a skeleton outside its isolated stage")
    base = load_source_asset(recipe, contract["base"], base_path, u.StaticMesh, "base", mode)
    idle = load_source_asset(recipe, contract["idle"], idle_path, u.AnimSequence, "idle", mode, skeleton)
    geometry = verify_geometry(recipe, name, body, base, contract)
    idle_readback = verify_idle(name, skeleton, idle, contract)
    if mode == "build":
        flat = recipe.required_asset(recipe.FLAT_NORMAL, u.Texture2D)
        for team in ("P1", "P2"):
            body_material = recipe.make_instance(recipe.material_path(name, team), master, flat)
            base_material = recipe.make_instance(recipe.material_path(name, team, pedestal=True), master, flat)
            if team == "P1":
                recipe.set_body_material(body, body_material)
                for index in range(len(base.get_editor_property("static_materials"))):
                    base.set_material(index, base_material)
        for asset in (skeleton, body, base, idle):
            recipe.save(asset)
    return {
        "previewOnly": True, "sourceContract": contract, "figureTopUU": contract["figure_top_uu"],
        "body": body.get_path_name(), "skeleton": skeleton.get_path_name(), "pedestal": base.get_path_name(),
        "idleOnly": idle_readback, "materials": recipe.read_materials(name, master, body, base), **geometry,
    }


def run(args):
    recipe = shared_recipe(args["script"])
    recipe.checked_project(args["expected_project_dir"])
    mode = args["mode"]
    if mode not in {"build", "verify"}:
        raise ValueError(f"Unknown mode {mode}")
    batch = args.get("batch", "batch-03")
    if batch not in BATCHES:
        raise ValueError(f"Unknown batch {batch}")
    source_dir = Path(args["source_dir"]).resolve()
    contracts = {}
    for name, (asset_id, is_hero) in BATCHES[batch].items():
        scale = 1 if is_hero else recipe.SIDEKICK_PEDESTAL_SCALE
        contracts[name] = read_contract(source_dir, name, asset_id, 2 * recipe.PEDESTAL_RADIUS_UU * scale)
    master = recipe.required_asset(recipe.MASTER, u.Material)
    report = {
        "batch": batch, "mode": mode, "previewOnly": True, "materialMaster": master.get_path_name(),
        "figures": {name: verify_source_cast(recipe, name, master, contract, mode)
                    for name, contract in contracts.items()},
    }
    Path(args["out"]).write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__ue_task__":
    run(ARGS)
