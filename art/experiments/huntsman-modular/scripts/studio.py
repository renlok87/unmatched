"""Blender fitting previews. Final evidence always comes from the live UE editor."""

import math
import json

import bpy
from mathutils import Vector
from blender_runtime import GpuBakeSlot
from lookdev import FINISHES, BASE, color, hidden, linear
from coat_cloth import setup_cycles_gpu
from props import socket_frame

SCRATCH = BASE / "scratch"


def preview_material(slot, skin):
    name = "View_" + skin + "_" + slot
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t = m.node_tree
    bs = t.nodes.get("Principled BSDF")
    if slot == "Mask":
        t.links.new(t.nodes.new("ShaderNodeBsdfTransparent").outputs[0], t.nodes["Material Output"].inputs[0])
        return m
    if slot == "Fur":
        group, r0, r1, metal = "Strand", 0.59, 0.90, 0.0
    else:
        group, _, r0, r1, metal = FINISHES[slot]

    def tex(key):
        p = BASE / "textures" / f"T_Huntsman_{group}_{key}.png"
        n = t.nodes.new("ShaderNodeTexImage")
        n.image = bpy.data.images.load(str(p), check_existing=True)
        if key not in ("RGBA", "BC"):
            n.image.colorspace_settings.name = "Non-Color"
        return n

    src = tex("RGBA" if slot == "Fur" else "BC")
    mx = t.nodes.new("ShaderNodeMixRGB")
    mx.blend_type = "MULTIPLY"
    mx.inputs[0].default_value = 1.0
    mx.inputs[2].default_value = (*[v / 0.435 for v in linear(color(slot, skin))], 1.0)
    if slot == "Fur":
        from grooming import dye_ramp

        t.links.new(dye_ramp(t, slot, tuple(mx.inputs[2].default_value[:3])), mx.inputs[2])
    t.links.new(src.outputs[0], mx.inputs[1])
    source = mx.outputs[0]
    if slot != "Fur" and not slot.startswith("Slate"):
        uv = t.nodes.new("ShaderNodeUVMap")
        uv.uv_map = "UVContact"
        split = t.nodes.new("ShaderNodeSeparateXYZ")
        t.links.new(uv.outputs[0], split.inputs[0])
        occlude = t.nodes.new("ShaderNodeMixRGB")
        occlude.blend_type = "MULTIPLY"
        occlude.inputs[0].default_value = 0.56
        t.links.new(source, occlude.inputs[1])
        t.links.new(split.outputs["X"], occlude.inputs[2])
        source = occlude.outputs[0]
    t.links.new(source, bs.inputs["Base Color"])
    bs.inputs["Metallic"].default_value = metal
    bs.inputs["Roughness"].default_value = (r0 + r1) * 0.5
    if slot == "Fur":
        t.links.new(src.outputs[1], bs.inputs["Alpha"])
    else:
        normal = tex("Normal_DX")
        sep = t.nodes.new("ShaderNodeSeparateColor")
        comb = t.nodes.new("ShaderNodeCombineColor")
        inv = t.nodes.new("ShaderNodeMath")
        inv.operation = "SUBTRACT"
        inv.inputs[0].default_value = 1
        t.links.new(normal.outputs[0], sep.inputs[0])
        t.links.new(sep.outputs[0], comb.inputs[0])
        t.links.new(sep.outputs[1], inv.inputs[1])
        t.links.new(inv.outputs[0], comb.inputs[1])
        t.links.new(sep.outputs[2], comb.inputs[2])
        n = t.nodes.new("ShaderNodeNormalMap")
        n.inputs[0].default_value = 0.81
        t.links.new(comb.outputs[0], n.inputs["Color"])
        t.links.new(n.outputs[0], bs.inputs["Normal"])
    return m


def layout(arm, parts, skin, take="Idle", frame=15, lift=False):
    scene = bpy.context.scene
    act = bpy.data.actions["Anim_Huntsman_" + take]
    arm.data.pose_position = "POSE"
    arm.animation_data.action = act
    arm.animation_data.action_slot = act.slots[0]
    scene.frame_set(frame)
    for name, ob in parts.items():
        hide = name in hidden(skin)
        ob.hide_set(hide)
        ob.hide_render = hide
        ob.hide_viewport = hide
        if name == "Body":
            for idx in (1, 3):
                ob.material_slots[idx].link = "OBJECT"
                ob.material_slots[idx].material = preview_material("Mask", skin)
        if name in ("Body", "HairBare", "HairUnderCap", "Beard"):
            continue
        for i, slot in enumerate(ob.material_slots):
            mat = ob.data.materials[i].name.split(".")[0].removeprefix("MAT_Huntsman_")
            slot.link = "OBJECT"
            slot.material = preview_material(mat, skin)
    bpy.context.view_layer.update()
    grip = json.loads((BASE / "contract/grip.json").read_text())
    rest = socket_frame(grip)
    if lift:
        rest.translation.z += 0.21
    hand = arm.pose.bones["hand_r"]
    parts["Axe"].matrix_world = hand.matrix @ hand.bone.matrix_local.inverted() @ rest
    if not lift:
        parts["Pedestal"].location.z = -0.21
    bpy.context.view_layer.update()


def preview(arm, parts, shots, lift=False, samples=7):
    scene = bpy.context.scene
    setup_cycles_gpu(scene)
    scene.cycles.samples = samples
    scene.cycles.max_bounces = 4
    scene.cycles.transparent_max_bounces = 32
    scene.cycles.use_denoising = True
    scene.render.resolution_percentage = 100
    scene.world = bpy.data.worlds.new("Huntsman preview")
    scene.world.color = (0.055, 0.061, 0.073)
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"

    def point(o, pos, tgt):
        o.location = pos
        o.rotation_euler = (tgt - Vector(pos)).to_track_quat("-Z", "Y").to_euler()

    for pos, energy, size, col in [
        ((-1.9, -2.88, 3.15), 420, 2.4, (1, 0.88, 0.74)),
        ((1.9, -1.36, 2.29), 154, 1.89, (0.65, 0.82, 1)),
        ((0.89, 1.94, 3.12), 500, 1.76, (1, 0.82, 0.64)),
    ]:
        l = bpy.data.lights.new("Softbox", "AREA")
        l.energy = energy
        l.size = size
        l.color = col
        ob = bpy.data.objects.new("Softbox", l)
        scene.collection.objects.link(ob)
        point(ob, pos, Vector((0, 0, 1.1)))
    data = bpy.data.cameras.new("Fitting")
    data.type = "ORTHO"
    data.clip_start = 0.002
    cam = bpy.data.objects.new("Fitting", data)
    scene.collection.objects.link(cam)
    scene.camera = cam
    with GpuBakeSlot(worker_name="huntsman-studio", max_slots=2):
        for name, skin, clip, frame, yaw, pitch, width, height, span, centre in shots:
            layout(arm, parts, skin, clip, frame, lift)
            scene.render.resolution_x = width
            scene.render.resolution_y = height
            data.ortho_scale = span
            tgt = parts["Axe"].matrix_world.translation if centre == "grip" else Vector(centre)
            a, b = math.radians(yaw), math.radians(pitch)
            direction = Vector((math.sin(a) * math.cos(b), -math.cos(a) * math.cos(b), math.sin(b)))
            point(cam, tgt + direction * 4.0, tgt)
            scene.render.filepath = str(SCRATCH / (name + ".png"))
            bpy.ops.render.render(write_still=True)
