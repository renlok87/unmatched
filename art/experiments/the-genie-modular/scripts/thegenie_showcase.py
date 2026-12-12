"""Portable Blender presentation of the exact exported pose rig and three kits."""

import importlib
import hashlib
import json
import sys
from pathlib import Path

import bpy
from mathutils import Vector

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))
from thegenie_mesh import PALETTE, SPEC, TEX, WORK, ROOT, color


def cloth_material(kit, key, on_cape):
    label = f"TheGenie / {kit} / {key}"
    mat = bpy.data.materials.get(label)
    if mat:
        return mat
    palette = {
        **PALETTE["skins"][kit],
        **PALETTE["common"],
        "Shadow": "#603D2B",
        "Stitch": "#BC8340" if kit == "moonlit" else "#D5BB85",
    }
    scan = {"Gem": "Gold"}.get(key, key)
    normal = scan
    mat = importlib.import_module("01_build_body_face_hair")._make_pbr_mat(
        label,
        TEX / f"T_TheGenie_{scan}_BC.png",
        TEX / f"T_TheGenie_{normal}_Normal_DX.png",
        TEX / f"T_TheGenie_{scan}_Roughness.png",
    )
    mat.diffuse_color = color(palette[key])
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Metallic"].default_value = 0.65 if scan in {"Bronze", "Gold", "Steel"} else 0
    roughness = nt.nodes.new("ShaderNodeMapRange")
    roughness.label = "Fibre and finish"
    roughness.location = (-445, 140)
    bounds = {
        "Silk": (0.63, 0.95),
        "Linen": (0.51, 0.86),
        "Bronze": (0.32, 0.61),
        "Gold": (0.29, 0.55),
        "Steel": (0.25, 0.55),
        "Slate": (0.48, 0.80),
        "Mist": (0.44, 0.80),
        "Leather": (0.39, 0.68),
    }
    roughness.inputs["To Min"].default_value, roughness.inputs["To Max"].default_value = bounds[scan]
    nt.links.new(bsdf.inputs["Roughness"].links[0].from_socket, roughness.inputs["Value"])
    nt.links.new(roughness.outputs[0], bsdf.inputs["Roughness"])
    mult = nt.nodes.new("ShaderNodeMixRGB")
    mult.blend_type = "MULTIPLY"
    mult.inputs[0].default_value = 1
    mult.inputs[2].default_value = mat.diffuse_color
    mult.label = "Kit dye"
    nt.links.new(bsdf.inputs["Base Color"].links[0].from_socket, mult.inputs[1])
    nt.links.new(mult.outputs[0], bsdf.inputs["Base Color"])
    if key in {"Gold", "Bronze", "Leather", "Shadow", "Steel"}:
        uv = nt.nodes.new("ShaderNodeUVMap")
        uv.uv_map = "Relief"
        uv.location = (-480, 790)
        split = nt.nodes.new("ShaderNodeSeparateXYZ")
        split.location = (-260, 790)
        nt.links.new(uv.outputs[0], split.inputs[0])
        occl = nt.nodes.new("ShaderNodeMapRange")
        occl.location = (-65, 790)
        occl.inputs["To Min"].default_value = 0.39
        occl.inputs["To Max"].default_value = 1.09
        nt.links.new(split.outputs["X"], occl.inputs[0])
        shade = nt.nodes.new("ShaderNodeMixRGB")
        shade.location = (274, 780)
        shade.label = "Relief occlusion"
        shade.blend_type = "MULTIPLY"
        shade.inputs[0].default_value = 1.0
        nt.links.new(mult.outputs[0], shade.inputs[1])
        nt.links.new(occl.outputs[0], shade.inputs[2])
        nt.links.new(shade.outputs[0], bsdf.inputs["Base Color"])
    # Leave the dye, normal conversion and source swatches editable.
    bsdf.location = (350, 400)
    mult.location = (80, 500)
    nt.nodes["Material Output"].location = (700, 400)
    for n in nt.nodes:
        if n.type == "TEX_IMAGE":
            n.location = (
                -940,
                500 if n.image.name.endswith("BC.png") else (140 if "Roughness" in n.image.name else -220),
            )
        elif n.type in ("SEPARATE_COLOR", "MATH", "COMBINE_COLOR", "NORMAL_MAP"):
            n.location = (
                {"SEPARATE_COLOR": -625, "MATH": -425, "COMBINE_COLOR": -235, "NORMAL_MAP": -42}[n.type],
                -225,
            )
            if n.type == "NORMAL_MAP":
                n.inputs["Strength"].default_value = 0.70
    return mat


def studio(scene):
    focus = Vector((0, 0, 1.214))

    def add(data, pos, aim=focus):
        o = bpy.data.objects.new(data.name, data)
        scene.collection.objects.link(o)
        o.location = pos
        o.rotation_euler = (aim - o.location).to_track_quat("-Z", "Y").to_euler()
        return o

    for name, pos, w, size, rgb in (
        ("Key", (-2.3, -3.2, 3.6), 387, 2.4, (1, 0.90, 0.76)),
        ("Fill", (2.5, -2.2, 2.0), 204, 2.1, (0.73, 0.87, 1.0)),
        ("Rim", (-0.3, 1.9, 3.1), 512, 1.8, (1.0, 0.84, 0.68)),
    ):
        d = bpy.data.lights.new("TheGenie " + name, type="AREA")
        d.energy, d.shape, d.size, d.color = w, "DISK", size, rgb
        add(d, pos)
    camera = add(bpy.data.cameras.new("TheGenie"), (1.86, -5.31, 1.68))
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = 2.74
    scene.camera = camera
    scene.world = bpy.data.worlds.new("TheGenie • charcoal")
    scene.world.color = (0.059, 0.064, 0.079)
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 72
    scene.cycles.use_denoising = True
    scene.render.resolution_x, scene.render.resolution_y = 1536, 1920
    scene.render.resolution_percentage = 100
    scene.render.use_single_layer = True
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.unit_settings.system = "METRIC"
    for sc in bpy.data.screens:
        for area in sc.areas:
            if area.type != "VIEW_3D":
                continue
            space = area.spaces.active
            space.overlay.show_overlays = False
            space.shading.type = "MATERIAL"
            region = space.region_3d
            region.view_distance = 3.50
            region.view_location = focus
            region.view_perspective = "ORTHO"
            region.view_rotation = camera.rotation_euler.to_quaternion()


def build():
    bpy.ops.wm.open_mainfile(filepath=str(WORK / "thegenie_dressed_master.blend"))
    bpy.context.preferences.filepaths.save_version = 0
    scene = bpy.context.scene
    arm = bpy.data.objects["ARM_Hero_Master"]
    assert arm.animation_data.action.name == "Anim_TheGenie_Idle"
    originals = {m["id"]: bpy.data.objects[m["mesh"]] for m in SPEC["modules"]}
    for fx in ("Pulse", "Ash"):
        bpy.data.objects.remove(bpy.data.objects["SM_TheGenie_" + fx], do_unlink=True)
    collections = {}
    seen = set()
    for i, style in enumerate(SPEC["skins"]):
        kit = style["id"]
        group = bpy.data.collections.new(kit)
        scene.collection.children.link(group)
        collections[kit] = group
        if i == 0:
            scene.view_layers[0].name = kit
        else:
            scene.view_layers.new(kit)
        for key, source in originals.items():
            if key in style["hiddenParts"] + style["hiddenProps"]:
                continue
            if key in seen:
                o = source.copy()
                o.name = f"{source.name}.{kit}"
            else:
                seen.add(key)
                o = source
                for collection in list(o.users_collection):
                    collection.objects.unlink(o)
            group.objects.link(o)
            o.hide_render = False
            o.hide_viewport = False
            o.hide_set(False)
            if key in ("Body", "Topknot", "CourtHair", "Beard"):
                if kit != "classic":
                    for index, base in enumerate(o.data.materials):
                        kind = ("Head" if index == 0 else "Body") if key == "Body" else "Hair"
                        if key == "Body" and index > 2:
                            continue
                        clone = base.copy()
                        clone.name = f"TheGenie_{kind}_{kit}_{index}"
                        for n in clone.node_tree.nodes:
                            if n.type != "TEX_IMAGE":
                                continue
                            suffix = "RGBA" if kind == "Hair" else "BC"
                            if n.image.name.startswith(f"T_TheGenie_{kind}_{suffix}"):
                                n.image = bpy.data.images.load(
                                    str(TEX / f"T_TheGenie_{kind}_{kit}_{suffix}.png"), check_existing=True
                                )
                        o.material_slots[index].link = "OBJECT"
                        o.material_slots[index].material = clone
                continue
            for index, base in enumerate(o.data.materials):
                o.material_slots[index].link = "OBJECT"
                o.material_slots[index].material = cloth_material(kit, base.name, False)
    assert seen == set(originals)
    for layer in scene.view_layers:
        for name in collections:
            layer.layer_collection.children[name].exclude = name != layer.name
        layer.update()
    scene.frame_set(15)
    arm.show_in_front = False
    studio(scene)
    scene["Skin selector"] = "Choose classic, moonlit or ember in View Layer."
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = arm
    bpy.data.orphans_purge(do_recursive=True)
    guide = bpy.data.texts.new("TheGenie - Start here")
    guide.use_fake_user = True
    guide.write("ДЖИНН  /  № 18   •   Герой лампы\n\n")
    guide.write("Выберите комплект в меню View Layer в правом верхнем углу.\n")
    for style in SPEC["skins"]:
        guide.write(f"  {style['id']:<20}  {style['displayName']}\n")
    guide.write("\nВыберите ARM_Hero_Master и откройте Dope Sheet → Action Editor.\n")
    guide.write("Установите конец диапазона по выбранному Action. Частота 24 кадра/с.\n")
    guide.write("Начало на кадре 0. Удар приходится на кадр 7 в LungeAttack.\n\n")
    for name, spec in SPEC["animation_library"]["clips"].items():
        guide.write(f"  Anim_TheGenie_{name:<17} 0–{spec['frames']}\n")
    guide.write("\nУ всех комплектов общий скелет. Сетки внутри слоёв связаны.\n")
    guide.write("Текстуры упакованы. Камера и освещение готовы для Cycles.\n")
    for image in bpy.data.images:
        if image.source == "FILE" and image.users:
            if not image.packed_file:
                path = Path(bpy.path.abspath(image.filepath)).resolve()
                assert path.is_relative_to(TEX.resolve()) and path.is_file(), path
                image.pack()
            assert image.packed_file
    output = ROOT / "export" / "TheGenie.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(output), compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(output))
    scene = bpy.context.scene
    assert "TheGenie - Start here" in bpy.data.texts
    assert {vl.name for vl in scene.view_layers} == {s["id"] for s in SPEC["skins"]}
    assert len([a for a in bpy.data.actions if a.name.startswith("Anim_TheGenie_")]) == 7
    assert len(bpy.data.objects["ARM_Hero_Master"].data.bones) == 69
    for layer, style in zip(scene.view_layers, SPEC["skins"]):
        objects = {o.name.split(".")[0] for o in layer.objects if o.type == "MESH"}
        expected = {
            m["mesh"] for m in SPEC["modules"] if m["id"] not in style["hiddenParts"] + style["hiddenProps"]
        }
        assert objects == expected, (layer.name, objects ^ expected)
    packed = [image for image in bpy.data.images if image.users and image.source == "FILE"]
    assert len(packed) > 30 and all(i.packed_file for i in packed)
    # These are the actual files that travelled through this Blender
    # build. Detect stale exports even if their mesh names still match.
    exports = [output] + sorted((ROOT / "export/fbx").glob("*.fbx")) + [ROOT / "export/fbx/sockets_ue5.json"]

    def digest(file):
        with file.open("rb") as f:
            return hashlib.file_digest(f, "sha256").hexdigest()

    assert len(exports) == len(SPEC["modules"]) + 2 + 7 + 2
    for layer in scene.view_layers:
        actor = next(o for o in layer.objects if o.name.startswith("SK_TheGenie_Body"))
        assert actor.find_armature() == bpy.data.objects["ARM_Hero_Master"]
        for o in layer.objects:
            if o.name.startswith(("SK_TheGenie_Topknot", "SK_TheGenie_CourtHair", "SK_TheGenie_Beard")):
                assert o.data.uv_layers.get("FibreDepth") is not None
            if o.name.startswith(("SM_TheGenie_Lamp", "SM_TheGenie_Jewels")):
                assert o.parent_type == "BONE" and o.parent == actor.find_armature()
                assert o.data.uv_layers.get("Relief") is not None
        assert all(not o.hide_render for o in layer.objects if o.type == "MESH")
    summary = {
        "sha256": {file.relative_to(ROOT).as_posix(): digest(file) for file in exports},
        "status": "PASS",
        "file": output.relative_to(ROOT).as_posix(),
        "bones": 69,
        "actions": [a.name for a in bpy.data.actions if a.name.startswith("Anim_TheGenie_")],
        "layers": {layer.name: sum(o.type == "MESH" for o in layer.objects) for layer in scene.view_layers},
        "packed_images": sorted(image.name for image in packed),
    }
    (WORK / "portable_qa_audit.json").write_text(json.dumps(summary, indent=2))
    print(">> Portable file verified", len(packed), "packed images", flush=True)


if __name__ == "__main__":
    build()
