"""Render high-res V2 Cycles OptiX close-up macro sheet of SK_HairBare + SK_HairUnderHelm
directly on the new frozen UE 5.9 MetaHuman head (+ V2 SK_Helmet) inside GpuBakeSlot(max_slots=2).
Saves: art/experiments/beowulf-swarm/parts/HairBare/renders/v2_hair_strand_macro.png (and individual views)."""
from __future__ import annotations

import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

REPO = Path(__file__).resolve().parents[6]
SWARM_TOOLS = REPO / "tools" / "art" / "modular-swarm"
sys.path.insert(0, str(SWARM_TOOLS))
from core.env_bootstrap import bootstrap  # noqa: E402

bootstrap()
from PIL import Image, ImageDraw  # noqa: E402
from core.gpu_lock import GpuBakeSlot  # noqa: E402

HERO = REPO / "art" / "experiments" / "beowulf-swarm"
CONTRACT = HERO / "contract"
BARE_BLEND = HERO / "parts" / "HairBare" / "export" / "HairBare.blend"
HELM_BLEND = HERO / "parts" / "HairUnderHelm" / "export" / "HairUnderHelm.blend"
HELMET_BLEND = HERO / "parts" / "Helmet" / "export" / "Helmet.blend"
OUT_DIR = HERO / "parts" / "HairBare" / "renders"


def append_objects(blend_path: Path, names: list[str]) -> list[bpy.types.Object]:
    out = []
    with bpy.data.libraries.load(str(blend_path), link=False) as (src, dst):
        dst.objects = [n for n in names if n in src.objects]
    for o in dst.objects:
        if o is not None:
            bpy.context.collection.objects.link(o)
            out.append(o)
    return out


def setup_metahuman_skin_mat(body_obj: bpy.types.Object) -> None:
    """Apply realistic weathered Nordic mid-tone skin so hair/skin contrast reads accurately in Cycles."""
    m = bpy.data.materials.new("MAT_Preview_Skin")
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.40, 0.22, 0.14, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.52
    if "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = 0.18
    body_obj.data.materials.clear()
    body_obj.data.materials.append(m)


def setup_eye_mat(eye_objs: list[bpy.types.Object]) -> None:
    m = bpy.data.materials.new("MAT_Preview_Eye")
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.14, 0.24, 0.32, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.10
    for eo in eye_objs:
        eo.data.materials.clear()
        eo.data.materials.append(m)


def aim_camera(cam: bpy.types.Object, loc: Tuple[float, float, float], tgt: Tuple[float, float, float], lens: float = 85.0):
    cam.location = Vector(loc)
    direction = Vector(tgt) - Vector(loc)
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = lens


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=str(CONTRACT / "qa_studio_rig.blend"))
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "OPTIX"
    prefs.get_devices()
    has_gpu = False
    for d in prefs.devices:
        if d.type in ("OPTIX", "CUDA"):
            d.use = True
            has_gpu = True
        else:
            d.use = False
    scene.cycles.device = "GPU" if has_gpu else "CPU"
    scene.cycles.samples = 48
    scene.cycles.use_denoising = True
    scene.cycles.transparent_max_bounces = 24  # Crucial for layered translucent hair cards!
    scene.cycles.max_bounces = 6
    scene.render.resolution_x = 896
    scene.render.resolution_y = 896
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"

    # Append REAL 4K textured V2 MetaHuman BodyFace + Eyes + Lashes (fallback to mannequin if unavailable)
    bf_blend = HERO / "parts" / "BodyFace" / "export" / "BodyFace.blend"
    if bf_blend.is_file():
        append_objects(
            bf_blend,
            ["SK_BodyFace", "SK_Eye_L", "SK_Eye_R", "SK_EyeShell", "SK_EyeEdge", "SK_Eyelashes"],
        )
    else:
        mh_objs = append_objects(
            CONTRACT / "mannequin_canonical.blend",
            ["Mannequin_Body", "Mannequin_Eye_L", "Mannequin_Eye_R"],
        )
        body = next(o for o in mh_objs if o.name.startswith("Mannequin_Body"))
        eyes = [o for o in mh_objs if "Eye" in o.name]
        setup_metahuman_skin_mat(body)
        setup_eye_mat(eyes)

    bare = append_objects(BARE_BLEND, ["SK_HairBare"])[0]
    helm_hair = append_objects(HELM_BLEND, ["SK_HairUnderHelm"])[0]
    helmet = append_objects(HELMET_BLEND, ["SK_Helmet"])[0] if HELMET_BLEND.is_file() else None

    # Clean dedicated portrait camera
    cam_d = bpy.data.cameras.new("MacroCam")
    cam = bpy.data.objects.new("MacroCam", cam_d)
    bpy.context.collection.objects.link(cam)
    scene.camera = cam

    # Gentle balanced hair rim light (no overexposure on back 180 view!)
    ld = bpy.data.lights.new("HairRim", type="AREA")
    ld.energy = 16.0
    ld.size = 1.2
    ld.color = (1.0, 0.94, 0.86)
    lo = bpy.data.objects.new("HairRim", ld)
    lo.location = (0.85, 0.70, 2.35)
    lo.rotation_euler = (Vector((0, -0.04, 1.76)) - lo.location).to_track_quat("-Z", "Y").to_euler()
    bpy.context.collection.objects.link(lo)

    views = [
        ("v2_01_bare_front.png", "HairBare Front (V3 Unified Weathered Auburn & Tapered Braids)", True, False, False, (0.0, -0.92, 1.74), (0.0, -0.05, 1.73), 85.0),
        ("v2_02_bare_34.png",    "HairBare 3/4 Temple, Brows, Cheek Beard & Forward Braids", True, False, False, (0.64, -0.68, 1.77), (0.0, -0.05, 1.73), 85.0),
        ("v2_03_bare_back.png",  "HairBare Back Crown & Collar Nape (180 deg)", True, False, False, (0.0, 0.88, 1.78), (0.0, 0.0, 1.75), 85.0),
        ("v2_04_helm_front.png", "HairUnderHelm + Vendel Helmet Front (0.000mm Pen)", False, True, True, (0.0, -0.92, 1.74), (0.0, -0.05, 1.73), 85.0),
    ]
    helm_check_views = [
        ("v3_helm_90_side.png",  "HairUnderHelm + Helmet Strict 90 deg Side (0.000mm Poke)", False, True, True, (0.95, -0.03, 1.76), (0.0, -0.03, 1.74), 85.0),
        ("v3_helm_180_back.png", "HairUnderHelm + Helmet Strict 180 deg Back (0.000mm Poke)", False, True, True, (0.0, 0.95, 1.76), (0.0, 0.0, 1.74), 85.0),
    ]

    imgs = []
    helm_imgs = []
    with GpuBakeSlot(worker_name="face-hair", max_slots=2):
        for fname, title, show_bare, show_hh, show_helm, loc, tgt, lens in views:
            bare.hide_render = not show_bare
            helm_hair.hide_render = not show_hh
            if helmet is not None:
                helmet.hide_render = not show_helm
            aim_camera(cam, loc, tgt, lens)
            out_p = OUT_DIR / fname
            scene.render.filepath = str(out_p)
            bpy.ops.render.render(write_still=True)
            imgs.append((Image.open(out_p).convert("RGB"), title))

        helm_out_dir = HERO / "parts" / "HairUnderHelm" / "renders"
        helm_out_dir.mkdir(parents=True, exist_ok=True)
        for fname, title, show_bare, show_hh, show_helm, loc, tgt, lens in helm_check_views:
            bare.hide_render = not show_bare
            helm_hair.hide_render = not show_hh
            if helmet is not None:
                helmet.hide_render = not show_helm
            aim_camera(cam, loc, tgt, lens)
            out_p = helm_out_dir / fname
            scene.render.filepath = str(out_p)
            bpy.ops.render.render(write_still=True)
            helm_imgs.append((Image.open(out_p).convert("RGB"), title))

    sz = 896
    sheet = Image.new("RGB", (sz * 2 + 24, sz * 2 + 72), (18, 20, 24))
    draw = ImageDraw.Draw(sheet)
    coords = [(8, 36), (sz + 16, 36), (8, sz + 64), (sz + 16, sz + 64)]
    for (im, title), (x0, y0) in zip(imgs, coords):
        sheet.paste(im, (x0, y0))
        draw.text((x0 + 8, y0 - 20), title, fill=(240, 225, 200))
    sheet_path = OUT_DIR / "v2_hair_strand_macro.png"
    sheet.save(sheet_path)
    print(f"=== [V2 MACRO SHEET SAVED] {sheet_path} ({sheet.size[0]}x{sheet.size[1]}) ===")

    hsheet = Image.new("RGB", (sz * 2 + 24, sz + 44), (18, 20, 24))
    hdraw = ImageDraw.Draw(hsheet)
    for (im, title), (x0, y0) in zip(helm_imgs, [(8, 36), (sz + 16, 36)]):
        hsheet.paste(im, (x0, y0))
        hdraw.text((x0 + 8, y0 - 20), title, fill=(240, 225, 200))
    hsheet_path = HERO / "parts" / "HairUnderHelm" / "renders" / "v3_helm_tuck_check.png"
    hsheet.save(hsheet_path)
    print(f"=== [V3 HELM TUCK SHEET SAVED] {hsheet_path} ({hsheet.size[0]}x{hsheet.size[1]}) ===")


if __name__ == "__main__":
    main()
