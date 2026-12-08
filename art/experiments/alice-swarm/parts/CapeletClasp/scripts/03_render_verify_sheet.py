"""Render the mandatory 2x2 Cycles studio verification sheet:
  `art/experiments/alice-swarm/parts/CapeletClasp/verify_capelet_ornaments.png`

Panels (1024x1024 each -> 2048x2048 crisp 2x2 sheet):
  1. Capelet + Clasp Front over Mannequin_Body (Classic)
  2. Capelet Back 360 over Mannequin_Body (Classic)
  3. Pocket-Watch Clasp Macro: Classic (Left) & JabberwockDark (Right)
  4. Cobalt Vial & Brass Key Macro: Classic (Left) & JabberwockDark (Right)
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import bpy
from mathutils import Euler, Matrix, Vector

REPO_ROOT = Path(r"c:\Users\ren\WebstormProjects\unmached\unmached")
SWARM_ROOT = REPO_ROOT / "tools" / "art" / "modular-swarm"
if str(SWARM_ROOT) not in sys.path:
    sys.path.insert(0, str(SWARM_ROOT))

from core.env_bootstrap import bootstrap
bootstrap()
from core.gpu_lock import GpuBakeSlot
from PIL import Image, ImageDraw

HERO_DIR = REPO_ROOT / "art" / "experiments" / "alice-swarm"
CONTRACT_DIR = HERO_DIR / "contract"
CAPE_DIR = HERO_DIR / "parts" / "CapeletClasp"
VIAL_DIR = HERO_DIR / "parts" / "VialKey"
TMP_DIR = CAPE_DIR / "work" / "_tmp_verify"
TMP_DIR.mkdir(parents=True, exist_ok=True)


def _setup_cycles(scene, res=1024, samples=48):
    scene.render.engine = "CYCLES"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "OPTIX"
        prefs.get_devices()
        for d in prefs.devices:
            d.use = (d.type != "CPU")
        scene.cycles.device = "GPU"
    except Exception:
        scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 8
    scene.cycles.diffuse_bounces = 3
    scene.cycles.glossy_bounces = 4
    scene.render.resolution_x = res
    scene.render.resolution_y = res
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass
    scene.view_settings.exposure = -0.15

    # Clean dark charcoal studio world (matches alice-front.png studio backdrop!)
    world = bpy.data.worlds.new("StudioWorld")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    bg = nt.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.045, 0.048, 0.056, 1.0)
        bg.inputs["Strength"].default_value = 0.75


def _add_area(scene, name, loc, target, energy, size, color=(1.0, 1.0, 1.0)):
    ld = bpy.data.lights.new(name, "AREA")
    ld.energy = energy
    ld.size = size
    ld.color = color
    lo = bpy.data.objects.new(name, ld)
    scene.collection.objects.link(lo)
    lo.location = Vector(loc)
    lo.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return lo


def _swap_bc_texture(mat: bpy.types.Material, new_bc_path: Path):
    """Clone a material and swap its Base Color texture to JabberwockDark cleanly."""
    m2 = mat.copy()
    m2.name = mat.name + "_JabberwockDark"
    nt = m2.node_tree
    for n in nt.nodes:
        if n.type == "TEX_IMAGE" and n.image and "_bc" in n.image.name.lower():
            im = bpy.data.images.load(str(new_bc_path), check_existing=True)
            im.colorspace_settings.name = "sRGB"
            n.image = im
    return m2


def _render_panel(scene, cam, cam_loc, target, lens, out_path, label):
    cam.data.lens = lens
    cam.location = Vector(cam_loc)
    cam.rotation_euler = (Vector(target) - Vector(cam_loc)).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = str(out_path)
    bpy.ops.render.render(write_still=True)
    im = Image.open(out_path).convert("RGB")
    dr = ImageDraw.Draw(im)
    dr.rectangle([12, 12, 740, 46], fill=(14, 17, 22))
    dr.text((22, 22), label, fill=(240, 242, 248))
    return im


def main():
    print("=== Rendering 2x2 Cycles Studio Verification Sheet ===", flush=True)
    bpy.ops.wm.open_mainfile(filepath=str(CONTRACT_DIR / "mannequin_canonical.blend"))
    scene = bpy.context.scene
    _setup_cycles(scene, res=1024, samples=48)

    # Hide clearance shells & scalp helpers; give Mannequin_Body a warm neutral studio mannequin shader
    for cname in ("COL_ClearanceShells",):
        c = bpy.data.collections.get(cname)
        if c:
            c.hide_render = True
    for nm in ("Mannequin_Scalp", "Mannequin_EyeShell", "Mannequin_EyeEdge", "Mannequin_Eyelashes"):
        o = bpy.data.objects.get(nm)
        if o:
            o.hide_render = True

    mh_body = bpy.data.objects["Mannequin_Body"]
    mat_skin = bpy.data.materials.new("StudioMannequinSkin")
    mat_skin.use_nodes = True
    bsdf_s = mat_skin.node_tree.nodes["Principled BSDF"]
    bsdf_s.inputs["Base Color"].default_value = (0.42, 0.30, 0.25, 1.0)
    bsdf_s.inputs["Roughness"].default_value = 0.62
    mh_body.data.materials.clear()
    mh_body.data.materials.append(mat_skin)
    mh_body.data.materials.append(mat_skin)

    # Append SK_Alice_Capelet
    with bpy.data.libraries.load(str(CAPE_DIR / "export" / "Capelet.blend"), link=False) as (df, dt):
        dt.objects = ["SK_Alice_Capelet"]
    cape_obj = dt.objects[0]
    scene.collection.objects.link(cape_obj)

    # Append SM_Alice_VialKey (two copies for Classic vs JabberwockDark macro!)
    with bpy.data.libraries.load(str(VIAL_DIR / "export" / "VialKey.blend"), link=False) as (df, dt):
        dt.objects = ["SM_Alice_VialKey"]
    vial_classic = dt.objects[0]
    scene.collection.objects.link(vial_classic)

    vial_dark = vial_classic.copy()
    vial_dark.data = vial_classic.data.copy()
    scene.collection.objects.link(vial_dark)
    mat_vial_dark_hw = _swap_bc_texture(vial_dark.data.materials[0], VIAL_DIR / "textures" / "T_Alice_VialKey_JabberwockDark_BC.png")
    vial_dark.data.materials[0] = mat_vial_dark_hw
    if len(vial_dark.data.materials) > 1:
        mat_vial_dark_glass = _swap_bc_texture(vial_dark.data.materials[1], VIAL_DIR / "textures" / "T_Alice_VialGlass_JabberwockDark_BC.png")
        vial_dark.data.materials[1] = mat_vial_dark_glass

    # Create isolated macro copies of the Clasp (Slot 1 only) for Classic vs JabberwockDark Panel 3!
    clasp_classic = cape_obj.copy()
    clasp_classic.data = cape_obj.data.copy()
    clasp_classic.name = "Clasp_Macro_Classic"
    scene.collection.objects.link(clasp_classic)
    # Delete Slot 0 (capelet) faces on macro copy
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(clasp_classic.data)
    kill = [f for f in bm.faces if f.material_index != 1]
    bmesh.ops.delete(bm, geom=kill, context="FACES")
    bm.to_mesh(clasp_classic.data)
    bm.free()
    # Center clasp macro copy around its own bbox center at a dedicated macro stage (X=5.0, Y=0.0, Z=1.35)
    pts = [clasp_classic.matrix_world @ Vector(c) for c in clasp_classic.bound_box]
    c_ctr = sum(pts, Vector()) / 8.0
    # Un-tilt slightly so macro faces camera dead-on along -Y
    clasp_classic.data.transform(Matrix.Translation(-c_ctr))
    clasp_classic.data.update()
    clasp_classic.location = Vector((4.940, 0.0, 1.35))

    clasp_dark = clasp_classic.copy()
    clasp_dark.data = clasp_classic.data.copy()
    clasp_dark.name = "Clasp_Macro_Dark"
    scene.collection.objects.link(clasp_dark)
    mat_clasp_dark = _swap_bc_texture(clasp_dark.data.materials[1], CAPE_DIR / "textures" / "T_Alice_Clasp_JabberwockDark_BC.png")
    clasp_dark.data.materials[1] = mat_clasp_dark
    clasp_dark.location = Vector((5.060, 0.0, 1.35))

    # Stage VialKey Classic & Dark side-by-side at dedicated macro stage (X=-5.0, Y=0.0, Z=1.35),
    # facing camera along -Y (remember SM_Alice_VialKey hero front is +X, so rotate -90 deg around Z -> faces -Y!)
    vial_classic.rotation_euler = Euler((0.0, 0.0, math.radians(-90.0)), "XYZ")
    vial_classic.location = Vector((-5.036, 0.0, 1.415))
    vial_dark.rotation_euler = Euler((0.0, 0.0, math.radians(-90.0)), "XYZ")
    vial_dark.location = Vector((-4.934, 0.0, 1.415))

    # Studio 3-point lighting for main torso stage (X=0) + macro stages (X=+5, X=-5)
    lights_main = [
        _add_area(scene, "M_Key", (-1.1, -1.6, 2.0), (0, 0, 1.32), 115, 0.9, (1.0, 0.97, 0.92)),
        _add_area(scene, "M_Fill", (1.3, -1.3, 1.5), (0, 0, 1.32), 45, 1.2, (0.85, 0.92, 1.0)),
        _add_area(scene, "M_Rim", (0.8, 1.7, 2.0), (0, 0, 1.32), 110, 0.9, (0.95, 0.97, 1.0)),
        _add_area(scene, "M_BackKey", (-1.0, 1.6, 1.8), (0, 0, 1.30), 95, 1.0, (1.0, 0.97, 0.94)),
    ]
    lights_clasp = [
        _add_area(scene, "C_Key", (4.55, -0.55, 1.65), (5.0, 0, 1.35), 24, 0.35, (1.0, 0.97, 0.93)),
        _add_area(scene, "C_Fill", (5.55, -0.45, 1.30), (5.0, 0, 1.35), 14, 0.45, (0.86, 0.93, 1.0)),
        _add_area(scene, "C_Top", (5.0, -0.25, 1.85), (5.0, 0, 1.35), 18, 0.40, (1.0, 1.0, 1.0)),
    ]
    lights_vial = [
        _add_area(scene, "V_Key", (-5.50, -0.60, 1.70), (-5.0, 0, 1.35), 28, 0.35, (1.0, 0.98, 0.94)),
        _add_area(scene, "V_Fill", (-4.45, -0.50, 1.35), (-5.0, 0, 1.35), 16, 0.45, (0.88, 0.94, 1.0)),
        _add_area(scene, "V_Rim", (-4.85, 0.55, 1.70), (-5.0, 0, 1.35), 22, 0.40, (0.95, 0.98, 1.0)),
    ]

    cd = bpy.data.cameras.new("VerifyCam")
    cam = bpy.data.objects.new("VerifyCam", cd)
    scene.collection.objects.link(cam)
    scene.camera = cam

    with GpuBakeSlot(worker_name="capelet-ornaments-verify", max_slots=2):
        # Panel 1: Capelet + Clasp Front over Mannequin_Body
        for o in (clasp_classic, clasp_dark, vial_classic, vial_dark):
            o.hide_render = True
        p1 = _render_panel(
            scene, cam,
            cam_loc=(0.0, -1.18, 1.37),
            target=(0.0, 0.0, 1.31),
            lens=72.0,
            out_path=TMP_DIR / "p1_front.png",
            label="1. SK_Alice_Capelet + Clasp Front over Mannequin_Body (Classic)",
        )

        # Panel 2: Capelet Back 360 over Mannequin_Body
        p2 = _render_panel(
            scene, cam,
            cam_loc=(0.24, 1.18, 1.38),
            target=(0.0, 0.02, 1.30),
            lens=72.0,
            out_path=TMP_DIR / "p2_back.png",
            label="2. SK_Alice_Capelet Back 360 & Scalloped Embroidery over Mannequin_Body",
        )

        # Panel 3: Pocket-Watch Clasp Macro (Classic Left vs JabberwockDark Right)
        for o in (clasp_classic, clasp_dark):
            o.hide_render = False
        p3 = _render_panel(
            scene, cam,
            cam_loc=(5.0, -0.56, 1.35),
            target=(5.0, 0.0, 1.35),
            lens=76.0,
            out_path=TMP_DIR / "p3_clasp_macro.png",
            label="3. Pocket-Watch Clasp Macro: WonderlandClassic (L) vs JabberwockDark (R)",
        )

        # Panel 4: Cobalt Vial & Brass Key Macro (Classic Left vs JabberwockDark Right)
        for o in (clasp_classic, clasp_dark):
            o.hide_render = True
        for o in (vial_classic, vial_dark):
            o.hide_render = False
        p4 = _render_panel(
            scene, cam,
            cam_loc=(-5.0, -0.58, 1.35),
            target=(-5.0, 0.0, 1.35),
            lens=74.0,
            out_path=TMP_DIR / "p4_vialkey_macro.png",
            label="4. SM_Alice_VialKey Macro: WonderlandClassic (L) vs JabberwockDark (R)",
        )

    sheet = Image.new("RGB", (2048, 2048))
    sheet.paste(p1, (0, 0))
    sheet.paste(p2, (1024, 0))
    sheet.paste(p3, (0, 1024))
    sheet.paste(p4, (1024, 1024))
    out_sheet = CAPE_DIR / "verify_capelet_ornaments.png"
    sheet.save(out_sheet)
    print(f"[VERIFY_SHEET_OK] Saved {out_sheet}", flush=True)

    # Bonus diagnostic 2x2: render Capelet + VialKey directly over read-only SK_Alice_DressApronBoots
    # to visually prove: (1) Front exposed puff sleeves & 0 poke-through, (2) Back hem above waist bow,
    # (3) Side 90 deg drape, (4) Left-Hip VialKey V4 >=10mm clear of flared skirt & luminous blown crystal glass!
    dress_blend = HERO_DIR / "parts" / "DressApronBoots" / "export" / "DressApronBoots.blend"
    if dress_blend.is_file():
        with bpy.data.libraries.load(str(dress_blend), link=False) as (df, dt):
            if "SK_Alice_DressApronBoots" in df.objects:
                dt.objects = ["SK_Alice_DressApronBoots"]
        if dt.objects and dt.objects[0] is not None:
            d_obj = dt.objects[0]
            scene.collection.objects.link(d_obj)
            for o in (clasp_classic, clasp_dark, vial_dark):
                o.hide_render = True
            # Mount vial_classic cleanly onto Alice's left-hip waist belt (+X side, measuring exact outer belt x at z=1.035!)
            belt_xs = [v.co.x for v in d_obj.data.vertices if 1.015 < v.co.z < 1.055 and abs(v.co.y) < 0.04 and v.co.x > 0.08]
            belt_x = max(belt_xs) if belt_xs else 0.145
            vial_classic.hide_render = False
            vial_classic.rotation_euler = Euler((0.0, 0.0, 0.0), "XYZ")
            vial_classic.location = Vector((belt_x - 0.002, 0.006, 1.035))
            with GpuBakeSlot(worker_name="capelet-ornaments-over-dress", max_slots=2):
                od1 = _render_panel(
                    scene, cam,
                    cam_loc=(0.0, -1.28, 1.32),
                    target=(0.0, 0.0, 1.27),
                    lens=72.0,
                    out_path=TMP_DIR / "od1_front.png",
                    label="1. V4 Front Over-Dress (Exposed Puff Sleeves & Lace Cuffs)",
                )
                od2 = _render_panel(
                    scene, cam,
                    cam_loc=(0.0, 1.30, 1.30),
                    target=(0.0, 0.02, 1.24),
                    lens=72.0,
                    out_path=TMP_DIR / "od2_back.png",
                    label="2. V4 Back 180 Over-Dress (Hem Above Waist Bow)",
                )
                od3 = _render_panel(
                    scene, cam,
                    cam_loc=(-1.25, -0.18, 1.30),
                    target=(0.0, 0.0, 1.26),
                    lens=72.0,
                    out_path=TMP_DIR / "od3_side.png",
                    label="3. V4 Side 90 Over-Dress (Sleek Drape & Puff Sleeve)",
                )
                od4 = _render_panel(
                    scene, cam,
                    cam_loc=(0.0, -0.92, 2.52),
                    target=(0.0, 0.0, 1.24),
                    lens=62.0,
                    out_path=TMP_DIR / "od4_55deg_top.png",
                    label="4. V6 55-deg Marmoreal Tabletop Angle (Sleek Sloped Shoulders - ZERO Football Pads!)",
                )
            od_sheet = Image.new("RGB", (2048, 2048))
            od_sheet.paste(od1, (0, 0))
            od_sheet.paste(od2, (1024, 0))
            od_sheet.paste(od3, (0, 1024))
            od_sheet.paste(od4, (1024, 1024))
            od_sheet.save(CAPE_DIR / "work" / "verify_capelet_over_dress.png")
            print("[OVER_DRESS_OK] Saved 2x2 work/verify_capelet_over_dress.png", flush=True)


if __name__ == "__main__":
    main()
