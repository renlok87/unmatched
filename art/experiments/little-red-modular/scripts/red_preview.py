"""Finish the editable .blend after exporting the UE meshes and animations."""

from red_output import write_text
import json
import sys
from pathlib import Path
import bpy
from mathutils import Vector, Matrix

sys.path.insert(0, str(Path(__file__).resolve().parent))
from red_design import ROOT, SPEC, MESH, SURFACES, SKINS, CLIPS, color, texkey

MASTER = ROOT / "work/little_red_dressed_master.blend"
CHANNEL = "LittleRedSkin"


def driver(target, prop, rig, expr, index=None):
    fc = target.driver_add(prop) if index is None else target.driver_add(prop, index)
    d = fc.driver
    d.type = "SCRIPTED"
    var = d.variables.new()
    var.name = "skin"
    var.type = "SINGLE_PROP"
    var.targets[0].id = rig
    var.targets[0].data_path = '["LittleRedSkin"]'
    d.expression = expr


def outfit_control(rig):
    rig[CHANNEL] = 0
    rig.id_properties_ui(CHANNEL).update(
        min=0,
        max=2,
        default=0,
        description="0 · Red Riding Hood    1 · Deepwood Wolf-Slayer    2 · Hoodless / Capeless",
    )
    # Register the custom property in the evaluated rig before any material can
    # trigger driver evaluation while this scene is still being constructed.
    rig.update_tag()
    bpy.context.view_layer.update()
    for part, mesh in MESH.items():
        ob = bpy.data.objects[mesh]
        ob.hide_set(False)
        ob.hide_render = False
        ob.hide_viewport = False
        excluded = [i for i, s in enumerate(SKINS) if part in s["hiddenParts"]]
        if excluded:
            expr = " or ".join(f"skin=={i}" for i in excluded)
            driver(ob, "hide_render", rig, expr)
            driver(ob, "hide_viewport", rig, expr)


def swatch(rig, tag):
    """Single material per surface. Only the albedo controls and apron motif change."""
    mat = bpy.data.materials["MAT_LittleRed_" + tag]
    tree = mat.node_tree
    tree.nodes.clear()
    link = tree.links.new

    def node(cls, x, y):
        n = tree.nodes.new(cls)
        n.location = (x, y)
        return n

    def bitmap(k, x, y, linear=False):
        n = node("ShaderNodeTexImage", x, y)
        p = ROOT / "textures" / ("T_LittleRed_" + k + ".png")
        n.image = bpy.data.images.load(str(p), check_existing=True)
        n.image.colorspace_settings.name = "Non-Color" if linear else "sRGB"
        n.label = k
        return n.outputs["Color"]

    bsdf = node("ShaderNodeBsdfPrincipled", 100, 300)
    link(bsdf.outputs[0], node("ShaderNodeOutputMaterial", 445, 300).inputs["Surface"])
    src = texkey(tag)
    if tag == "FurTip":
        fibers = bitmap("Hair_BC", -875, 447)
        toned = node("ShaderNodeHueSaturation", -495, 480)
        toned.inputs["Saturation"].default_value = 0.41
        toned.inputs["Value"].default_value = 1.13
        link(fibers, toned.inputs["Color"])
        link(toned.outputs["Color"], bsdf.inputs["Base Color"])
        link(fibers.node.outputs["Alpha"], bsdf.inputs["Alpha"])
        bsdf.inputs["Roughness"].default_value = 0.76
        bsdf.inputs["Sheen Weight"].default_value = 0.14
        return
    if tag == "Apron":
        mix = node("ShaderNodeMixRGB", -793, 646)
        link(bitmap("Apron_classic_BC", -1170, 834), mix.inputs[1])
        link(bitmap("Apron_village_BC", -1170, 535), mix.inputs[2])
        driver(mix.inputs[0], "default_value", rig, "skin==2")
        albedo = mix.outputs[0]
    else:
        albedo = bitmap(src + "_BC", -915, 690)
    palette = node("ShaderNodeRGB", -790, 300)
    palette.label = "Little Red • dye"
    dyed = node("ShaderNodeMixRGB", -504, 520)
    dyed.blend_type = "MULTIPLY"
    dyed.inputs[0].default_value = 1.0
    link(albedo, dyed.inputs[1])
    link(palette.outputs[0], dyed.inputs[2])
    product = node("ShaderNodeMixRGB", -208, 492)
    product.blend_type = "MULTIPLY"
    product.inputs[0].default_value = 0.59
    link(dyed.outputs[0], product.inputs[1])
    link(bitmap(src + "_AO", -770, 45, True), product.inputs[2])
    link(product.outputs[0], bsdf.inputs["Base Color"])
    dyes = [
        tuple(min(1.0, 1.36 * ((c + 0.055) / 1.055) ** 2.4) for c in color(tag, s["id"])) for s in SKINS
    ]
    palette.outputs[0].default_value = (*dyes[0], 1.0)
    for n, vals in enumerate(zip(*dyes)):
        if len(set(vals)) > 1:
            a, b, c = vals
            expr = f"{a:.7f}+(skin==1)*({b - a:.7f})+(skin==2)*({c - a:.7f})"
            driver(palette.outputs[0], "default_value", rig, expr, n)
            driver(mat, "diffuse_color", rig, expr, n)
    fabric = SURFACES[tag][0].startswith("Fabric")
    if fabric:
        bsdf.inputs["Sheen Weight"].default_value = 0.16
    bsdf.inputs["Metallic"].default_value = SURFACES[tag][3]
    span = node("ShaderNodeMapRange", -294, 112)
    span.inputs["To Min"].default_value = SURFACES[tag][2] - 0.17
    span.inputs["To Max"].default_value = SURFACES[tag][2] + 0.14
    link(bitmap(src + "_Roughness", -1060, 47, True), span.inputs[0])
    link(span.outputs[0], bsdf.inputs["Roughness"])
    # DirectX -> OpenGL tangent space. Flip only the green channel.
    inv = node("ShaderNodeVectorMath", -727, -363)
    inv.operation = "MULTIPLY_ADD"
    inv.inputs[1].default_value = (1.0, -1.0, 1.0)
    inv.inputs[2].default_value = (0.0, 1.0, 0.0)
    link(bitmap(src + "_Normal_DX", -1057, -363, True), inv.inputs[0])
    normal = node("ShaderNodeNormalMap", -410, -326)
    normal.inputs["Strength"].default_value = 0.62 if fabric else 0.81
    link(inv.outputs[0], normal.inputs["Color"])
    link(normal.outputs[0], bsdf.inputs["Normal"])


def socket_controls(rig):
    # Each named empty carries the rest transform in the same basis used for USkeletalMeshSocket.
    specs = json.loads((ROOT / "export/fbx/sockets_ue5.json").read_bytes())
    mats = {}
    scene = bpy.context.scene
    scene.frame_set(15)
    for key, s in SPEC["sockets"].items():
        obj = bpy.data.objects[MESH[key]]
        name = s["socket"]
        data = specs[name]
        f = Vector(data["world_rest_fwd_b"])
        z = Vector(data["world_rest_up_b"])
        xf = Matrix(((-f).cross(z).normalized(), -f, z)).transposed().to_4x4()
        xf.translation = Vector(data["world_rest_pos_m"])
        bone = s["bone"]
        rel = rig.data.bones[bone].matrix_local.inverted() @ xf
        mats[key] = rel
        control = bpy.data.objects.new(name, None)
        scene.collection.objects.link(control)
        control.empty_display_type = "ARROWS"
        control.empty_display_size = 0.032
        control.parent = rig
        control.parent_type = "BONE"
        control.parent_bone = bone
        control.matrix_parent_inverse = Matrix.Identity(4)
        control.matrix_basis = Matrix.Translation((0, -rig.data.bones[bone].length, 0)) @ rel
        obj.parent = control
        obj.matrix_parent_inverse = Matrix.Identity(4)
        obj.matrix_basis = Matrix.Identity(4)
    return mats


def validate(rig, rel):
    scene = bpy.context.scene
    seen = {}
    for i, s in enumerate(SKINS):
        rig[CHANNEL] = i
        rig.update_tag()
        bpy.context.view_layer.update()
        scene.frame_set(14 + i)
        bpy.context.evaluated_depsgraph_get().update()
        hidden = sorted(k for k, n in MESH.items() if bpy.data.objects[n].hide_render)
        if hidden != sorted(s["hiddenParts"]):
            raise ValueError((hidden, s["hiddenParts"]))
        if sorted(k for k, n in MESH.items() if bpy.data.objects[n].hide_viewport) != hidden:
            raise ValueError("Divergent viewport state")
        seen[s["id"]] = hidden
    rig[CHANNEL] = 0
    rig.update_tag()
    peak = 0
    n = 0
    for clip, meta in CLIPS.items():
        rig.animation_data.action = bpy.data.actions["Anim_LittleRed_" + clip]
        for frame in range(0, meta["frames"] + 1):
            scene.frame_set(frame)
            for key, s in SPEC["sockets"].items():
                a = bpy.data.objects[MESH[key]].matrix_world
                b = rig.matrix_world @ rig.pose.bones[s["bone"]].matrix @ rel[key]
                peak = max(peak, max(abs(a[j][k] - b[j][k]) for j in range(4) for k in range(4)))
                n += 1
    if peak > 0.00001:
        raise ValueError(f"Prop transform mismatch {peak}")
    rig.animation_data.action = bpy.data.actions["Anim_LittleRed_Idle"]
    scene.frame_set(15)
    return {"hidden_parts": seen, "prop_transforms_tested": n, "max_component_error": peak}


def workspace(rig):
    scene = bpy.context.scene
    cam = bpy.data.objects.new("LittleRed_Portrait", bpy.data.cameras.new("LittleRed Portrait"))
    scene.collection.objects.link(cam)
    cam.location = (1.84, -4.69, 1.53)
    cam.rotation_euler = (Vector((0, 0, 1.01)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = 65.0
    cam.hide_set(True)
    scene.camera = cam
    scene.render.resolution_x = 1440
    scene.render.resolution_y = 1800
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 48
    for name, loc, energy, hue, size in [
        ("Softbox", (-2.1, -3.0, 3.7), 330, (1, 0.86, 0.75), 2.7),
        ("Sky", (2.9, -1.0, 2.45), 193, (0.82, 0.91, 1), 2.5),
        ("Rim", (-0.75, 1.86, 2.8), 350, (1, 0.88, 0.71), 1.4),
    ]:
        lamp = bpy.data.lights.new("LittleRed_" + name, type="AREA")
        lamp.energy = energy
        lamp.color = hue
        lamp.shape = "DISK"
        lamp.size = size
        ob = bpy.data.objects.new(lamp.name, lamp)
        scene.collection.objects.link(ob)
        ob.location = loc
        ob.rotation_euler = (Vector((0, 0, 1.2)) - ob.location).to_track_quat("-Z", "Y").to_euler()
        ob.hide_set(True)
    bpy.ops.object.select_all(action="DESELECT")
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    for screen in bpy.data.screens:
        for ar in screen.areas:
            if ar.type == "VIEW_3D":
                space = ar.spaces.active
                space.overlay.show_overlays = False
                space.shading.type = "MATERIAL"
                v = space.region_3d
                v.view_location = (0, 0, 1.0)
                v.view_rotation = Vector((-0.15, 1, -0.06)).to_track_quat("-Z", "Y")
                v.view_distance = 3.25
            elif ar.type == "PROPERTIES":
                ar.spaces.active.context = "OBJECT"
    scene["LittleRed"] = "ARM_Hero_Master → Custom Properties → LittleRedSkin · 0 / 1 / 2"
    scene.timeline_markers.new("Idle", frame=0)


def finish():
    bpy.ops.wm.open_mainfile(filepath=str(MASTER))
    rig = bpy.data.objects["ARM_Hero_Master"]
    if CHANNEL in rig:
        raise RuntimeError("Open the freshly dressed master from step 03")
    outfit_control(rig)
    bpy.context.view_layer.update()
    for key in SURFACES:
        swatch(rig, key)
    rel = socket_controls(rig)
    report = validate(rig, rel)
    workspace(rig)
    packed = []
    for im in bpy.data.images:
        if im.users and im.source == "FILE" and im.name.startswith("T_LittleRed_"):
            if not im.packed_file:
                im.pack()
            if not im.packed_file:
                raise ValueError(im.name)
            packed.append(im.name)
    if len(packed) < 60:
        raise ValueError(packed)
    report["packed_maps"] = len(packed)
    bpy.ops.wm.save_as_mainfile(filepath=str(MASTER), compress=True)
    write_text((ROOT / "work/blender_preview.json"), json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("Blender wardrobe", report, flush=True)


if __name__ == "__main__":
    finish()
