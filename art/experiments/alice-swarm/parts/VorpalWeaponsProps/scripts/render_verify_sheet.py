"""Render 2x2 Cycles OptiX studio verification sheet `verify_weapons.png` for Alice's VorpalWeaponsProps.

Panels (each 1024x1024 -> composited to 2048x2048):
  1. Full Vorpal Blade Front (+ JabberwockDark variant side-by-side)
  2. Hilt / Crossguard / Fuller Engraving Macro
  3. Scabbard Full & Locket / Frog / Tip Chape Detail
  4. 2-Tier Carved Stone Pedestal

Wraps all Cycles GPU renders in `GpuBakeSlot(worker_name="weapons-props", max_slots=2)`.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path
from typing import Tuple

import bpy
from mathutils import Vector

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from props_common import (  # noqa: E402
    EXPORT_DIR,
    PART_DIR,
    TEX_DIR,
    WORK_DIR,
    GpuBakeSlot,
    load_image,
    reset_scene,
    setup_cycles,
)
from PIL import Image, ImageDraw, ImageFont  # noqa: E402


def _append_object(blend_path: Path, obj_name: str) -> bpy.types.Object:
    with bpy.data.libraries.load(str(blend_path), link=False) as (df, dt):
        assert obj_name in df.objects, f"{obj_name} not in {blend_path}: {df.objects}"
        dt.objects = [obj_name]
    obj = dt.objects[0]
    bpy.context.scene.collection.objects.link(obj)
    return obj


def _setup_studio_scene(res: int = 1024, samples: int = 48) -> bpy.types.Scene:
    scene = reset_scene()
    setup_cycles(scene, samples=samples)
    scene.cycles.use_denoising = True
    try:
        scene.cycles.denoiser = "OPENIMAGEDENOISE"
    except Exception:
        pass
    scene.render.resolution_x = res
    scene.render.resolution_y = res
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass
    scene.view_settings.exposure = -0.15

    # Neutral dark charcoal studio world with subtle soft directional IBL gradient for metallic reflections!
    world = bpy.data.worlds.new("StudioWorld")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg_cam = nt.nodes.new("ShaderNodeBackground")
    bg_cam.inputs["Color"].default_value = (0.042, 0.045, 0.052, 1.0)
    bg_cam.inputs["Strength"].default_value = 1.0

    # Reflective studio softbox environment for non-camera rays (makes steel & brass gleam like real studio photography!)
    bg_env = nt.nodes.new("ShaderNodeBackground")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
    # Crisp bright studio strip highlights in reflection environment
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.14, 0.16, 0.20, 1.0)
    e1 = ramp.color_ramp.elements.new(0.42)
    e1.color = (0.35, 0.37, 0.42, 1.0)
    e2 = ramp.color_ramp.elements.new(0.68)
    e2.color = (0.95, 0.92, 0.86, 1.0)
    ramp.color_ramp.elements[-1].position = 1.0
    ramp.color_ramp.elements[-1].color = (0.55, 0.60, 0.70, 1.0)
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bg_env.inputs["Color"])
    bg_env.inputs["Strength"].default_value = 0.48

    lp = nt.nodes.new("ShaderNodeLightPath")
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs["Fac"])
    nt.links.new(bg_env.outputs["Background"], mix.inputs[1])
    nt.links.new(bg_cam.outputs["Background"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])

    return scene


def _add_area_light(name: str, loc: Tuple[float, float, float], target: Tuple[float, float, float],
                    energy: float, size: float, color=(1.0, 0.97, 0.93)) -> bpy.types.Object:
    ld = bpy.data.lights.new(name, type="AREA")
    ld.energy = energy
    ld.size = size
    ld.color = color
    lo = bpy.data.objects.new(name, ld)
    bpy.context.scene.collection.objects.link(lo)
    lo.location = Vector(loc)
    direction = Vector(target) - Vector(loc)
    lo.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    return lo


def _add_camera(loc: Tuple[float, float, float], target: Tuple[float, float, float], lens: float = 85.0) -> bpy.types.Object:
    cd = bpy.data.cameras.new("Cam")
    cd.lens = lens
    cd.clip_start = 0.01
    cd.clip_end = 50.0
    co = bpy.data.objects.new("Cam", cd)
    bpy.context.scene.collection.objects.link(co)
    co.location = Vector(loc)
    direction = Vector(target) - Vector(loc)
    co.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.camera = co
    return co


def _setup_3pt_lights(target: Tuple[float, float, float], scale: float = 1.0) -> None:
    tx, ty, tz = target
    # Balanced studio 3-point key/fill/rim that preserves dark charcoal stone & rich leather while making steel/brass gleam!
    _add_area_light("Key", (tx - 1.3 * scale, ty - 1.5 * scale, tz + 1.1 * scale), target,
                    energy=78.0 * scale * scale, size=0.85 * scale, color=(1.0, 0.96, 0.90))
    _add_area_light("Fill", (tx + 1.5 * scale, ty - 1.1 * scale, tz + 0.3 * scale), target,
                    energy=32.0 * scale * scale, size=1.3 * scale, color=(0.82, 0.90, 1.0))
    _add_area_light("Rim", (tx + 0.9 * scale, ty + 1.4 * scale, tz + 1.2 * scale), target,
                    energy=95.0 * scale * scale, size=0.65 * scale, color=(0.94, 0.97, 1.0))
    _add_area_light("Bounce", (tx - 0.3 * scale, ty - 1.0 * scale, tz - 1.1 * scale), target,
                    energy=14.0 * scale * scale, size=1.2 * scale, color=(0.90, 0.92, 0.96))


def _swap_to_jabberwock_dark(obj: bpy.types.Object) -> None:
    dark_bc = load_image(TEX_DIR / "T_Vorpal_JabberwockDark_BC.png", non_color=False)
    for i, mat in enumerate(obj.data.materials):
        mcopy = mat.copy()
        mcopy.name = mat.name + "_JabberwockDark"
        for node in mcopy.node_tree.nodes:
            if node.type == "TEX_IMAGE" and node.image and "Vorpal_BC" in node.image.name:
                node.image = dark_bc
        obj.data.materials[i] = mcopy


def render_panel_1_vorpal_full(out_path: Path) -> None:
    scene = _setup_studio_scene(res=1024, samples=48)
    blade_main = _append_object(EXPORT_DIR / "VorpalBlade.blend", "SM_Alice_VorpalBlade")
    blade_main.location = (-0.135, 0.0, 0.0)
    blade_main.rotation_euler = (0.0, 0.0, math.radians(10.0))

    # Side-by-side JabberwockDark variant slightly angled to catch specular on beveled edges
    blade_dark = blade_main.copy()
    blade_dark.data = blade_main.data.copy()
    bpy.context.scene.collection.objects.link(blade_dark)
    blade_dark.location = (0.135, 0.0, 0.0)
    blade_dark.rotation_euler = (0.0, 0.0, math.radians(-16.0))
    _swap_to_jabberwock_dark(blade_dark)

    target = (0.0, 0.0, 0.365)
    _setup_3pt_lights(target, scale=1.15)
    _add_camera((0.0, -2.60, 0.365), target, lens=82.0)
    scene.render.filepath = str(out_path)
    bpy.ops.render.render(write_still=True)


def render_panel_2_hilt_macro(out_path: Path) -> None:
    scene = _setup_studio_scene(res=1024, samples=56)
    blade = _append_object(EXPORT_DIR / "VorpalBlade.blend", "SM_Alice_VorpalBlade")
    # Gentle 3/4 turn so faceted octagonal pommel, spiral grip, S-scroll crossguard, diamond escutcheon & fuller filigree gleam!
    blade.rotation_euler = (0.0, 0.0, math.radians(-14.0))

    target = (0.0, 0.0, 0.095)
    _setup_3pt_lights(target, scale=0.65)
    # Add dedicated grazing highlight light to make the 4K engraved fuller filigree pop!
    _add_area_light("EngraveGlint", (-0.55, -0.75, 0.42), (0.0, 0.0, 0.18), energy=45.0, size=0.35, color=(1.0, 0.98, 0.94))
    _add_camera((0.10, -1.06, 0.105), target, lens=90.0)
    scene.render.filepath = str(out_path)
    bpy.ops.render.render(write_still=True)


def render_panel_3_scabbard(out_path: Path) -> None:
    """Render 3 clean dedicated views for Scabbard and composite into 1024x1024 Panel 3:
    Left (512x1024): Full Scabbard broad outer hero face
    Top-Right (512x512): Throat Locket, Hollowed Opening, Frog Cuff & Brass Rivets Macro
    Bottom-Right (512x512): V-Notched / Scalloped Antique-Brass Tip Chape Macro."""
    p_full = WORK_DIR / "p3_scab_full.png"
    p_top = WORK_DIR / "p3_scab_top.png"
    p_tip = WORK_DIR / "p3_scab_tip.png"

    # 1. Full Scabbard (512x1024)
    scene = _setup_studio_scene(res=1024, samples=48)
    scene.render.resolution_x = 512
    scene.render.resolution_y = 1024
    sc = _append_object(EXPORT_DIR / "Scabbard.blend", "SM_Alice_Scabbard")
    sc.rotation_euler = (0.0, 0.0, math.radians(90.0))
    target = (-0.045, 0.0, -0.230)
    _setup_3pt_lights(target, scale=0.95)
    _add_camera((-0.045, -1.72, -0.230), target, lens=85.0)
    scene.render.filepath = str(p_full)
    bpy.ops.render.render(write_still=True)

    # 2. Locket + Hollowed Mouth + Frog Cuff + Twin 6cm Stitched Belt Suspension Straps & Brass D-Rings Macro (512x512)
    scene = _setup_studio_scene(res=512, samples=48)
    sc = _append_object(EXPORT_DIR / "Scabbard.blend", "SM_Alice_Scabbard")
    sc.rotation_euler = (0.0, 0.0, math.radians(52.0))
    target = (0.005, 0.002, 0.038)
    _setup_3pt_lights(target, scale=0.52)
    _add_camera((-0.14, -0.56, 0.17), target, lens=78.0)
    scene.render.filepath = str(p_top)
    bpy.ops.render.render(write_still=True)

    # 3. Stout Elongated V-Notched Antique-Brass Tip Chape Macro (512x512)
    scene = _setup_studio_scene(res=512, samples=48)
    sc = _append_object(EXPORT_DIR / "Scabbard.blend", "SM_Alice_Scabbard")
    sc.rotation_euler = (0.0, 0.0, math.radians(90.0))
    target = (-0.098, 0.0, -0.465)
    _setup_3pt_lights(target, scale=0.45)
    _add_camera((-0.07, -0.46, -0.445), target, lens=88.0)
    scene.render.filepath = str(p_tip)
    bpy.ops.render.render(write_still=True)

    # Composite cleanly into 1024x1024 Panel 3
    canvas = Image.new("RGB", (1024, 1024), (24, 26, 30))
    canvas.paste(Image.open(p_full).convert("RGB"), (0, 0))
    canvas.paste(Image.open(p_top).convert("RGB"), (512, 0))
    canvas.paste(Image.open(p_tip).convert("RGB"), (512, 512))
    dr = ImageDraw.Draw(canvas)
    dr.line([(512, 0), (512, 1024)], fill=(60, 64, 72), width=2)
    dr.line([(512, 512), (1024, 512)], fill=(60, 64, 72), width=2)
    canvas.save(out_path)


def render_panel_4_pedestal(out_path: Path) -> None:
    scene = _setup_studio_scene(res=1024, samples=48)
    ped = _append_object(EXPORT_DIR / "Pedestal.blend", "SM_Alice_Pedestal")

    # Subtle shadow-catcher dark matte floor so the charcoal stone pedestal pops cleanly like alice-front.png!
    bpy.ops.mesh.primitive_plane_add(size=6.0, location=(0.0, 0.0, -0.1405))
    floor = bpy.context.active_object
    floor.is_shadow_catcher = True

    target = (0.0, 0.0, -0.068)
    _setup_3pt_lights(target, scale=1.15)
    _add_camera((0.0, -1.62, 0.72), target, lens=62.0)
    scene.render.filepath = str(out_path)
    bpy.ops.render.render(write_still=True)


def composite_sheet(p1: Path, p2: Path, p3: Path, p4: Path, out_path: Path) -> None:
    W = 1024
    sheet = Image.new("RGB", (W * 2, W * 2), (24, 26, 30))
    panels = [
        (p1, (0, 0), "1. SM_Alice_VorpalBlade (Classic + JabberwockDark)"),
        (p2, (W, 0), "2. Hilt, S-Scroll Crossguard & 4K Fuller Filigree Macro"),
        (p3, (0, W), "3. SM_Alice_Scabbard (Full + Locket/Frog & V-Chape Macro)"),
        (p4, (W, W), "4. SM_Alice_Pedestal (2-Tier Rock058 Plinth, Top Z=0.000m)"),
    ]
    draw = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 26)
    except Exception:
        font = ImageFont.load_default()

    for img_path, (ox, oy), label in panels:
        im = Image.open(img_path).convert("RGB").resize((W, W), Image.Resampling.LANCZOS)
        sheet.paste(im, (ox, oy))
        # Subtle semi-opaque dark label bar at top-left of panel
        draw.rectangle([ox + 16, oy + 14, ox + W - 16, oy + 56], fill=(16, 18, 22))
        draw.text((ox + 28, oy + 20), label, fill=(235, 228, 210), font=font)

    # Clean 4px divider lines
    draw.line([(W, 0), (W, W * 2)], fill=(70, 74, 82), width=4)
    draw.line([(0, W), (W * 2, W)], fill=(70, 74, 82), width=4)

    sheet.save(out_path)
    print(f"[verify] Saved 2x2 verification sheet -> {out_path}", flush=True)


def main() -> None:
    p1 = WORK_DIR / "panel1_vorpal_full.png"
    p2 = WORK_DIR / "panel2_hilt_macro.png"
    p3 = WORK_DIR / "panel3_scabbard.png"
    p4 = WORK_DIR / "panel4_pedestal.png"
    out_sheet = PART_DIR / "verify_weapons.png"

    with GpuBakeSlot(worker_name="weapons-props", max_slots=2):
        render_panel_1_vorpal_full(p1)
        render_panel_2_hilt_macro(p2)
        render_panel_3_scabbard(p3)
        render_panel_4_pedestal(p4)

    composite_sheet(p1, p2, p3, p4, out_sheet)


if __name__ == "__main__":
    main()
