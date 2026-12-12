"""Interactive outfit selection in the delivered Blender file. FBX export is already complete."""

from collections import Counter
from pathlib import Path

import bpy
from mathutils import Vector
from ensemble import SKINS, PARTS, SPEC, resolve
from studio import WORK, TEX, check, active, digest, preview_material, write_json
from needlework import pose

OUT = WORK / "bruce_lee_dressed.blend"
CONTROL = "BruceLeeSkin"
WRAPS = "BruceLeeDragonWraps"
GROUP = "BruceLee · visible skin"


def driver(prop, path, expression):
    curve = prop.driver_add(path)
    d = curve.driver
    for name, property_name in [("outfit", CONTROL), ("wraps", WRAPS)]:
        if name not in expression:
            continue
        var = d.variables.new()
        var.name = name
        var.type = "SINGLE_PROP"
        var.targets[0].id_type = "SCENE"
        var.targets[0].id = bpy.context.scene
        var.targets[0].data_path = f'["{property_name}"]'
    d.type = "SCRIPTED"
    d.expression = expression


def maps(slot, base):
    """Preview the same maps in Blender, converting DirectX green to OpenGL tangent space."""
    skin = base in ("Body", "BodyScar", "Head")
    m = preview_material(slot, base, roughness=0.56 if skin else 0.68)
    if base == "BodyScar":
        base = "Body"
    tree = m.node_tree
    nodes = tree.nodes
    bs = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")
    bs.location = 100, 125
    next(n for n in nodes if n.type == "OUTPUT_MATERIAL").location = 430, 125
    next(n for n in nodes if n.type == "TEX_IMAGE").location = -630, 425

    def sample(suffix, height):
        tex = nodes.new("ShaderNodeTexImage")
        tex.image = bpy.data.images.load(str(TEX / f"T_BruceLee_{base}_{suffix}.png"), check_existing=True)
        tex.image.colorspace_settings.name = "Non-Color"
        tex.location = -730, height
        return tex.outputs["Color"]

    flip = nodes.new("ShaderNodeVectorMath")
    flip.operation = "MULTIPLY_ADD"
    flip.inputs[1].default_value = (1, -1, 1)
    flip.inputs[2].default_value = (0, 1, 0)
    flip.location = -410, -400
    tree.links.new(sample("Normal_DX", -400), flip.inputs[0])
    normal = nodes.new("ShaderNodeNormalMap")
    normal.uv_map = "UVMap"
    normal.inputs["Strength"].default_value = 1.2 if skin else 0.95
    normal.location = -185, -390
    tree.links.new(flip.outputs[0], normal.inputs["Color"])
    tree.links.new(normal.outputs["Normal"], bs.inputs["Normal"])
    tree.links.new(sample("Roughness", 20), bs.inputs["Roughness"])
    if skin:
        bs.inputs["Subsurface Weight"].default_value = 0.10
        bs.inputs["Subsurface Scale"].default_value = 0.0038


def mask(body):
    # The native mesh retains every original face and material section. The
    # non-destructive visibility modifier evaluates the runtime mask per skin.
    tree = bpy.data.node_groups.new(GROUP, "GeometryNodeTree")
    for mode in ("INPUT", "OUTPUT"):
        tree.interface.new_socket(name="Geometry", in_out=mode, socket_type="NodeSocketGeometry")
    source = tree.nodes.new("NodeGroupInput")
    source.location = -290, 0
    stream = source.outputs["Geometry"]
    for column, (labels, hidden) in enumerate(
        [
            (("Legs", "Shell"), None),
            (("Chest", "Shoulder", "UpperArm"), "outfit != 1"),
            (("InnerSleeve",), "outfit == 2"),
            (("Wrist",), "outfit == 2 or (outfit == 1 and wraps)"),
        ]
    ):
        x = 670 * column
        selection = None
        for i, name in enumerate(labels):
            select = tree.nodes.new("GeometryNodeMaterialSelection")
            select.inputs["Material"].default_value = bpy.data.materials["BL_" + name]
            select.location = x, -200 - 150 * i
            if selection is None:
                selection = select.outputs["Selection"]
            else:
                combine = tree.nodes.new("FunctionNodeBooleanMath")
                combine.operation = "OR"
                combine.location = x + 175 * i, -215 - 140 * i
                tree.links.new(selection, combine.inputs[0])
                tree.links.new(select.outputs["Selection"], combine.inputs[1])
                selection = combine.outputs[0]
        if hidden:
            gate = tree.nodes.new("FunctionNodeBooleanMath")
            gate.operation = "AND"
            gate.location = x + 360, -172
            tree.links.new(selection, gate.inputs[0])
            driver(gate.inputs[1], "default_value", hidden)
            selection = gate.outputs[0]
        cut = tree.nodes.new("GeometryNodeDeleteGeometry")
        cut.domain = "FACE"
        cut.location = x + 510, 60
        tree.links.new(stream, cut.inputs["Geometry"])
        tree.links.new(selection, cut.inputs["Selection"])
        stream = cut.outputs["Geometry"]
    target = tree.nodes.new("NodeGroupOutput")
    target.location = 2780, 60
    tree.links.new(stream, target.inputs["Geometry"])
    body.modifiers.new(GROUP, "NODES").node_group = tree


def light_stage(scene):
    def aim(obj, p):
        obj.rotation_euler = (Vector(p) - obj.location).to_track_quat("-Z", "Y").to_euler()

    world = bpy.data.worlds.new("BruceLee · Studio")
    world.color = (0.092, 0.104, 0.14)
    scene.world = world
    studio = bpy.data.collections.new("BruceLee · Studio")
    scene.collection.children.link(studio)
    for name, loc, power, size, color in [
        ("Key", (-1.22, -1.58, 2.76), 69, 1.36, (1.0, 0.913, 0.845)),
        ("Fill", (1.32, -1.36, 1.6), 32, 1.9, (0.79, 0.87, 1.0)),
        ("Rim", (0.68, 1.1, 2.58), 94, 1.22, (0.85, 0.90, 1.0)),
    ]:
        data = bpy.data.lights.new("BruceLee_" + name, "AREA")
        light = bpy.data.objects.new(data.name, data)
        studio.objects.link(light)
        light.location = loc
        aim(light, (0, 0, 1.15))
        data.energy, data.size, data.color = power, size, color
        light.hide_set(True)
    camera = bpy.data.objects.new("BruceLee_Camera", bpy.data.cameras.new("BruceLee_Camera"))
    studio.objects.link(camera)
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = 2.245
    camera.location = (1.38, -5.16, 1.65)
    aim(camera, (0, 0, 0.955))
    scene.camera = camera
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 64
    scene.cycles.use_denoising = True
    scene.cycles.transparent_max_bounces = 48
    scene.render.resolution_x = 1024
    scene.render.resolution_y = 1280
    scene.render.resolution_percentage = 100
    scene.render.filepath = "//BruceLee.png"
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == "VIEW_3D":
                view = area.spaces.active
                view.shading.type = "MATERIAL"
                view.overlay.show_overlays = False
                view.region_3d.view_perspective = "CAMERA"
                view.region_3d.view_camera_zoom = 0.0


def evaluate():
    scene = bpy.context.scene
    body = bpy.data.objects["SK_BruceLee_Body"]
    slots = [m.name.removeprefix("BL_") for m in body.data.materials]
    source = Counter(p.material_index for p in body.data.polygons)
    report = {}
    for index, wrapped in ((0, False), (1, False), (1, True), (2, True), (2, False), (0, False)):
        name = SKINS[index]
        scene[CONTROL] = index
        scene[WRAPS] = wrapped
        optional = wrapped and index == 1
        scene.update_tag()
        scene.frame_set(15)
        bpy.context.view_layer.update()
        deps = bpy.context.evaluated_depsgraph_get()
        active_parts = []
        for key in PARTS:
            obj = bpy.data.objects["SK_BruceLee_" + key]
            expected = key in SPEC["skins"][name]["parts"] or (optional and key == "WristWraps")
            check(obj.visible_get() == expected and obj.hide_render != expected, f"{name} visibility: {key}")
            if expected:
                active_parts.append(key)
        faces = Counter(p.material_index for p in body.evaluated_get(deps).data.polygons)
        by_slot = {
            i: n
            for i, n in source.items()
            if resolve(slots[i], name) != "InvisibleMask" and not (optional and slots[i] == "Wrist")
        }
        check(faces == by_slot, f"{name} face mask {faces} vs {by_slot}")
        report["dragon_wraps" if optional else name] = {
            "index": index,
            "visible_parts": active_parts,
            "skin_faces": sum(faces.values()),
        }
    return report


def preview_maps():
    """Visit all outfit materials on disk after reopening, including hidden modules."""
    maps = {}
    for obj in bpy.context.scene.objects:
        if obj.type != "MESH":
            continue
        for material in obj.data.materials:
            if not material or not material.node_tree:
                continue
            for node in material.node_tree.nodes:
                if node.type != "TEX_IMAGE":
                    continue
                image = node.image
                check(
                    image and image.filepath.startswith("//"), "Missing or absolute map on " + material.name
                )
                path = Path(bpy.path.abspath(image.filepath)).resolve()
                check(path.parent == TEX.resolve() and path.is_file(), "External image " + str(path))
                if path.stem not in maps:
                    maps[path.stem] = digest(path)
    return maps


def build():
    bpy.ops.wm.open_mainfile(filepath=str(OUT))
    scene = bpy.context.scene
    check(CONTROL not in scene, "Preview already installed")
    arm = bpy.data.objects["ARM_Hero_Master"]
    body = bpy.data.objects["SK_BruceLee_Body"]
    pose(arm)
    scene[CONTROL] = 0
    scene[WRAPS] = False
    scene.id_properties_ui(WRAPS).update(description="Add forearm wraps to Enter the Dragon")
    for key in PARTS:
        obj = bpy.data.objects["SK_BruceLee_" + key]
        obj.hide_set(False)
        obj.hide_render = False
        visible = [i for i, k in enumerate(SKINS) if key in SPEC["skins"][k]["parts"]]
        if len(visible) < len(SKINS):
            for field in ("hide_viewport", "hide_render"):
                expression = " and ".join(f"outfit != {i}" for i in visible)
                if key == "WristWraps":
                    expression += " and not (outfit == 1 and wraps)"
                driver(obj, field, expression)
    scene.id_properties_ui(CONTROL).update(
        min=0,
        max=2,
        soft_min=0,
        soft_max=2,
        description="0 · Game of Death     1 · Enter the Dragon     2 · Traditional Wing Chun",
    )
    for slot, tex in {
        "Head": "Head",
        "Body": "Body",
        "Shoulder": "Head",
        "UpperArm": "Body",
        "InnerSleeve": "Body",
        "Wrist": "Body",
        "Chest": "BodyScar",
        "Tracksuit": "Tracksuit",
        "KungFuPants": "KungFuPants",
        "MandarinShirt": "MandarinShirt",
        "SashWeave": "Sash",
    }.items():
        maps(slot, tex)
    mask(body)
    light_stage(scene)
    active(body)
    result = evaluate()
    for im in bpy.data.images:
        if im.source == "FILE" and im.filepath and "T_BruceLee_" in im.filepath:
            im.filepath = bpy.path.relpath(bpy.path.abspath(im.filepath))
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT))
    bpy.ops.wm.open_mainfile(filepath=str(OUT))
    check(evaluate() == result, "Blender preview changed on reopen")
    write_json(
        WORK / "preview_qa.json",
        {
            "file": OUT.name,
            "sha256": digest(OUT),
            "property": CONTROL,
            "optional_property": WRAPS,
            "skins": result,
            "reopened": True,
            "maps": preview_maps(),
            "blend_audit_sha256": digest(WORK / "blend_qa_audit.json"),
        },
    )
    print("Interactive Blender outfits verified", result, flush=True)
