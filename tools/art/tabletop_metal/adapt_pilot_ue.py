"""Build or read back isolated tabletop-metal candidate assets in Unreal Editor.

Run through the repository's UE Python runner with expected_project_dir and out.
Set mode to "build" for authoring and to "verify" for a second, read-only pass.
The default batch is Achilles and Medusa. Pass batch="batch-02" for the four
figures in the next group fixture.
"""

import json
import runpy
from pathlib import Path

import unreal as u


ASSETS = u.EditorAssetLibrary
MATERIALS = u.MaterialEditingLibrary
FACTORY = u.AssetToolsHelpers.get_asset_tools()
PILOT = {"Achilles": ("H2LD", True), "Medusa": ("H2LD", True)}
BATCH_02 = {"KingArthur": ("H2LD", True), "Beowulf": ("H2LD", True),
            "DrWatson": ("H2LD", False), "Harpy": ("H3LD", False)}
METAL_STAGE = "TabletopMetal"
MASTER = "/Game/UM/Materials/TabletopMetal/M_UM_TabletopSatinSilver"
PEDESTAL_MASTER = "/Game/UM/Materials/TabletopMetal/M_UM_TabletopPedestal"
FLAT_NORMAL = "/Engine/EngineMaterials/FlatNormal"
SILVER = (0.62, 0.63, 0.64)
METALLIC = 1.0
ROUGHNESS = 0.43
SCULPT_NORMAL_STRENGTH = 0.58
PEDESTAL_RADIUS_UU = 20.8
SIDEKICK_PEDESTAL_SCALE = 0.78  # S08TeamRingSpec::SidekickScale
PEDESTAL_STEPS = 64
CLIP_FPS = 24
FIXED_CLIP_FRAMES = {"LungeAttack": 14, "HitReact": 10, "DeathSettle": 21}


def required_asset(path, expected_class):
    asset = ASSETS.load_asset(path)
    if not isinstance(asset, expected_class):
        raise RuntimeError(f"Could not load {expected_class.__name__} {path}")
    return asset


def create_asset(path, asset_class, factory):
    folder, name = path.rsplit("/", 1)
    asset = FACTORY.create_asset(name, folder, asset_class, factory)
    if not isinstance(asset, asset_class):
        raise RuntimeError(f"Could not create {path}")
    return asset


def save(asset):
    if not ASSETS.save_loaded_asset(asset, False):
        raise RuntimeError(f"Could not save {asset.get_path_name()}")


def expression(material, expression_class, y, **properties):
    node = MATERIALS.create_material_expression(material, expression_class, -420, y)
    if node is None:
        raise RuntimeError(f"Could not create {expression_class.__name__}")
    for name, value in properties.items():
        node.set_editor_property(name, value)
    return node


def connect_property(node, target):
    if not MATERIALS.connect_material_property(node, "", target):
        raise RuntimeError(f"Could not connect {target}")


def add_gameplay_cues(material, *, body):
    script = Path(globals().get("__file__") or ARGS["script"])
    install = runpy.run_path(str(script.with_name("gameplay_material_ue.py")))["install"]
    install(material, body)


def build_master():
    if ASSETS.does_asset_exist(MASTER):
        material = required_asset(MASTER, u.Material)
        for node in MATERIALS.get_material_expressions(material):
            MATERIALS.delete_material_expression(material, node)
    else:
        material = create_asset(MASTER, u.Material, u.MaterialFactoryNew())
    material.set_editor_property("used_with_skeletal_mesh", True)
    color = expression(material, u.MaterialExpressionConstant3Vector, 0,
                       constant=u.LinearColor(*SILVER, 1.0))
    roughness = expression(material, u.MaterialExpressionConstant, 190, r=ROUGHNESS)
    metallic = expression(material, u.MaterialExpressionConstant, 320, r=METALLIC)
    connect_property(color, u.MaterialProperty.MP_BASE_COLOR)
    connect_property(roughness, u.MaterialProperty.MP_ROUGHNESS)
    connect_property(metallic, u.MaterialProperty.MP_METALLIC)

    # A muted normal bake keeps cast relief. The plain pedestal uses the flat default.
    flat = expression(material, u.MaterialExpressionConstant3Vector, 500,
                      constant=u.LinearColor(0, 0, 1, 1))
    detail = expression(material, u.MaterialExpressionTextureSampleParameter2D, 690,
                        parameter_name="SculptNormal",
                        texture=required_asset(FLAT_NORMAL, u.Texture2D),
                        sampler_type=u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    normal = MATERIALS.create_material_expression(material, u.MaterialExpressionLinearInterpolate, -130, 530)
    normal.set_editor_property("const_alpha", SCULPT_NORMAL_STRENGTH)
    if not MATERIALS.connect_material_expressions(flat, "", normal, "A"):
        raise RuntimeError("Could not connect the tangent-space flat normal")
    if not MATERIALS.connect_material_expressions(detail, "RGB", normal, "B"):
        raise RuntimeError("Could not connect the sculpt normal")
    connect_property(normal, u.MaterialProperty.MP_NORMAL)
    add_gameplay_cues(material, body=True)
    MATERIALS.recompile_material(material)
    save(material)
    return material


def mesh_paths(name, stage):
    folder = f"/Game/PipelineCandidates/{name}/{stage}/Meshes"
    return f"{folder}/SK_{name}_{stage}", f"{folder}/SM_{name}_{stage}_Base"


def material_path(name, team, pedestal=False):
    folder = f"/Game/PipelineCandidates/{name}/{METAL_STAGE}/Materials"
    part = "_Base" if pedestal else ""
    return f"{folder}/MI_{name}_{METAL_STAGE}{part}_{team}"


def make_instance(path, master, detail):
    instance = ASSETS.load_asset(path) if ASSETS.does_asset_exist(path) else create_asset(
        path, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    MATERIALS.set_material_instance_parent(instance, master)
    if not MATERIALS.set_material_instance_texture_parameter_value(instance, "SculptNormal", detail):
        raise RuntimeError(f"Could not set sculpt normal on {path}")
    MATERIALS.update_material_instance(instance)
    save(instance)
    return instance


def duplicate(source_path, destination, expected_class):
    if not ASSETS.does_asset_exist(destination):
        if not ASSETS.duplicate_asset(source_path, destination):
            raise RuntimeError(f"Could not duplicate {source_path} as {destination}")
    return required_asset(destination, expected_class)


def set_body_material(mesh, instance):
    slots = [u.SkeletalMaterial(material_interface=instance,
                                material_slot_name=slot.get_editor_property("material_slot_name"))
             for slot in mesh.get_editor_property("materials")]
    mesh.set_editor_property("materials", slots)


def build_pedestal(original, destination, radius):
    bounds = original.get_bounding_box()
    return build_pedestal_at_height(destination, radius, bounds.min.z, bounds.max.z)


def build_pedestal_at_height(destination, radius, floor, top):
    if ASSETS.does_asset_exist(destination):
        return required_asset(destination, u.StaticMesh)
    # Keep the original contact planes. The wider bevel nearly meets the existing team ring at its inner edge.
    profile = [u.Vector2D(r, z) for r, z in (
        (radius - 0.85, floor), (radius, floor + 0.75), (radius, top - 0.95), (radius - 1.10, top),
    )]
    revolve = u.GeometryScriptRevolveOptions()
    revolve.set_editor_property("hard_normals", True)
    revolve.set_editor_property("hard_normal_angle", 52.0)
    shape = u.DynamicMesh()
    u.GeometryScript_Primitives.append_revolve_path(
        shape, u.GeometryScriptPrimitiveOptions(), u.Transform(), profile, revolve, PEDESTAL_STEPS, True)
    if not u.GeometryScript_MeshQueries.get_is_closed_mesh(shape):
        raise RuntimeError(f"Tabletop pedestal is not closed: {destination}")
    options = u.GeometryScriptCreateNewStaticMeshAssetOptions()
    options.set_editor_property("enable_collision", False)
    options.set_editor_property("enable_recompute_tangents", True)
    mesh, outcome = u.GeometryScript_NewAssetUtils.create_new_static_mesh_asset_from_mesh(shape, destination, options)
    if not isinstance(mesh, u.StaticMesh) or "SUCCESS" not in str(outcome).upper():
        raise RuntimeError(f"Could not create tabletop pedestal {destination}: {outcome}")
    return mesh


def build_figure(name, master, source_stage, pedestal_radius):
    source_body, source_base = mesh_paths(name, source_stage)
    final_body, final_base = mesh_paths(name, METAL_STAGE)
    body = duplicate(source_body, final_body, u.SkeletalMesh)
    base = build_pedestal(required_asset(source_base, u.StaticMesh), final_base, pedestal_radius)
    detail = required_asset(f"/Game/PipelineCandidates/{name}/{source_stage}/Textures/T_{name}_{source_stage}_N",
                            u.Texture2D)
    flat = required_asset(FLAT_NORMAL, u.Texture2D)
    for team in ("P1", "P2"):
        body_instance = make_instance(material_path(name, team), master, detail)
        base_instance = make_instance(material_path(name, team, pedestal=True), master, flat)
        if team == "P1":
            set_body_material(body, body_instance)
            for index in range(len(base.get_editor_property("static_materials"))):
                base.set_material(index, base_instance)
    save(body)
    save(base)


def xyz(vector):
    return [round(getattr(vector, axis), 4) for axis in ("x", "y", "z")]


def skeletal_bounds(mesh):
    bounds = mesh.get_bounds()
    return {"center": xyz(bounds.origin), "halfSize": xyz(bounds.box_extent)}


def pedestal_bounds(mesh):
    bounds = mesh.get_bounding_box()
    return {"minimum": xyz(bounds.min), "maximum": xyz(bounds.max), "size": xyz(bounds.max - bounds.min)}


def verify_clip_windows(name, animations, specification):
    expected_durations = {"Idle": specification["idleSeconds"]}
    expected_durations.update({clip: frames / CLIP_FPS for clip, frames in FIXED_CLIP_FRAMES.items()})
    windows = {}
    for clip, animation in animations.items():
        actual = animation.get_play_length()
        expected = expected_durations[clip]
        if abs(actual - expected) > 0.5 / CLIP_FPS:
            raise RuntimeError(f"{name} {clip} lasts {actual:.4f} s, expected {expected:.4f} s")
        windows[clip] = {"expectedSeconds": expected, "actualSeconds": actual}
    contact_frame = specification["lungeContactFrame"]
    if not isinstance(contact_frame, int) or not 1 <= contact_frame < FIXED_CLIP_FRAMES["LungeAttack"]:
        raise RuntimeError(f"{name} lunge contact is outside the runtime clip: {contact_frame}")
    windows["LungeAttack"]["registryContactFrame"] = contact_frame
    windows["LungeAttack"]["registryContactSeconds"] = contact_frame / CLIP_FPS
    return windows


def read_animations(name, skeleton):
    animations = {}
    for clip in ("Idle", "LungeAttack", "HitReact", "DeathSettle"):
        animation = required_asset(f"/Game/PipelineCandidates/{name}/H2Anim/AM_{name}_{clip}", u.AnimSequence)
        if animation.get_editor_property("skeleton") != skeleton:
            raise RuntimeError(f"{name} {clip} uses a different skeleton")
        animations[clip] = animation
    return animations


def read_materials(name, master, body, base):
    instances = {}
    for pedestal in (False, True):
        for team in ("P1", "P2"):
            path = material_path(name, team, pedestal)
            instance = required_asset(path, u.MaterialInstanceConstant)
            parent = instance.get_editor_property("parent")
            if pedestal and parent and parent.get_path_name().split(".")[0] == PEDESTAL_MASTER:
                detail = None  # The pedestal material uses an untextured team band and a flat normal.
            else:
                detail = MATERIALS.get_material_instance_texture_parameter_value(instance, "SculptNormal")
                if parent != master or not detail:
                    raise RuntimeError(f"{path} material or normal did not persist")
            instances[(pedestal, team)] = (instance, detail)
    for pedestal in (False, True):
        if instances[(pedestal, "P1")][1] != instances[(pedestal, "P2")][1]:
            raise RuntimeError(f"{name} material differs by team")
    default_body = [slot.get_editor_property("material_interface") for slot in body.get_editor_property("materials")]
    default_base = [base.get_material(i) for i in range(len(base.get_editor_property("static_materials")))]
    if not default_body or any(mi != instances[(False, "P1")][0] for mi in default_body):
        raise RuntimeError(f"{name} body does not default to the tabletop material")
    if not default_base or any(mi != instances[(True, "P1")][0] for mi in default_base):
        raise RuntimeError(f"{name} pedestal does not default to the tabletop material")
    return {mi.get_name(): {"path": mi.get_path_name(), **(
                {"normal": detail.get_path_name()} if detail else {"paintedTeamRim": True})}
            for mi, detail in instances.values()}


def verify_figure(name, master, source_stage, pedestal_radius, specification):
    source_body, source_base = mesh_paths(name, source_stage)
    final_body, final_base = mesh_paths(name, METAL_STAGE)
    original = required_asset(source_body, u.SkeletalMesh)
    original_base = required_asset(source_base, u.StaticMesh)
    body = required_asset(final_body, u.SkeletalMesh)
    base = required_asset(final_base, u.StaticMesh)
    skeleton = body.get_editor_property("skeleton")
    bounds, base_bounds = skeletal_bounds(body), pedestal_bounds(base)
    if skeleton != original.get_editor_property("skeleton") or bounds != skeletal_bounds(original):
        raise RuntimeError(f"{name} skeleton or figure bounds differ from the source")
    source_base_bounds = pedestal_bounds(original_base)
    for point in ("minimum", "maximum"):
        if abs(base_bounds[point][2] - source_base_bounds[point][2]) > 0.05:
            raise RuntimeError(f"{name} pedestal moved relative to the source foot plane")
    base_size = base_bounds["size"]
    if any(abs(side - 2 * pedestal_radius) > 0.05 for side in base_size[:2]):
        raise RuntimeError(f"{name} pedestal does not match the {2 * pedestal_radius:.3f}-uu diameter: {base_size}")
    if base_size[2] > 0.2 * min(base_size[:2]):
        raise RuntimeError(f"{name} pedestal is outside the round-base proportion: {base_size}")
    animations = read_animations(name, skeleton)
    figure = {
        "sourceBody": original.get_path_name(), "sourceBase": original_base.get_path_name(),
        "body": body.get_path_name(), "skeleton": skeleton.get_path_name(), "bodyBoundsUU": bounds,
        "pedestal": base.get_path_name(), "pedestalBoundsUU": base_bounds, "sourcePedestalBoundsUU": source_base_bounds,
        "animations": [animation.get_path_name() for animation in animations.values()],
        "materials": read_materials(name, master, body, base),
    }
    if specification is not None:
        figure["clipWindows"] = verify_clip_windows(name, animations, specification)
    return figure


def batch_figures(batch, project):
    if batch == "pilot":
        return [(name, stage, PEDESTAL_RADIUS_UU, None) for name, (stage, _) in PILOT.items()]
    if batch != "batch-02":
        raise ValueError(f"Unknown batch {batch}")
    registry_path = project / "Config/Heroes/S08HeroesV2.json"
    rows = json.loads(registry_path.read_text(encoding="utf-8-sig"))["fighters"]
    registry = {row["key"]: row for row in rows}
    figures = []
    for name, (stage, is_hero) in BATCH_02.items():
        specification = registry.get(name)
        if (not specification or specification.get("stage") not in (stage, METAL_STAGE)
                or specification.get("isHero") is not is_hero):
            raise RuntimeError(f"Runtime registry does not match {name} source {stage} / hero {is_hero}")
        radius = PEDESTAL_RADIUS_UU if is_hero else PEDESTAL_RADIUS_UU * SIDEKICK_PEDESTAL_SCALE
        figures.append((name, stage, radius, specification))
    return figures


def checked_project(expected):
    actual = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
    if actual != Path(expected).resolve():
        raise RuntimeError(f"Refusing to edit unexpected Unreal project {actual}")
    return actual


def run(args):
    project = checked_project(args["expected_project_dir"])
    mode = args["mode"]
    batch = args.get("batch", "pilot")
    figures = batch_figures(batch, project)
    if mode == "build":
        master = build_master()
        for name, stage, radius, _ in figures:
            build_figure(name, master, stage, radius)
    elif mode == "verify":
        master = required_asset(MASTER, u.Material)
    else:
        raise ValueError(f"Unknown mode {mode}")

    report = {
        "mode": mode, "master": master.get_path_name(), "metallic": METALLIC, "baseColorLinear": SILVER,
        "roughness": ROUGHNESS, "sculptNormalStrength": SCULPT_NORMAL_STRENGTH,
        "skeletalMaterialUsage": bool(master.get_editor_property("used_with_skeletal_mesh")),
        "figures": {name: verify_figure(name, master, stage, radius, spec) for name, stage, radius, spec in figures},
    }
    if batch != "pilot":
        report["batch"] = batch
    if not report["skeletalMaterialUsage"]:
        raise RuntimeError("The satin master has no skeletal mesh usage")
    Path(args["out"]).write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__ue_task__":
    run(ARGS)
