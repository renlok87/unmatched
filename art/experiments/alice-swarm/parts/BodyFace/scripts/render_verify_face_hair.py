"""2x2 Cycles Studio Verification Sheet for Alice BodyFace + Lush Wavy MPFB2 Hair + Headband Bow over Capelet.

Renders `art/experiments/alice-swarm/parts/BodyFace/verify_face_hair.png`:
  1. Front Face + Front Shoulder Waves + Headband Bow draped over SK_Alice_Capelet
  2. Side Profile & 55-Deg Top-Down Check over Capelet (0 cat-ear flare, 0 headband gap!)
  3. Back 360 Lush Wavy Hair draped over SK_Alice_Capelet
  4. Close-up Face vs neutral_face_front.png Likeness + Hand Knuckles/Nails Skin Parity Macro
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

PART_DIR = Path(__file__).resolve().parents[1]
HERO_DIR = PART_DIR.parents[1]
REPO = HERO_DIR.parents[2]
SWARM_ROOT = REPO / "tools" / "art" / "modular-swarm"
if str(SWARM_ROOT) not in sys.path:
    sys.path.insert(0, str(SWARM_ROOT))

from core.env_bootstrap import bootstrap  # noqa: E402
bootstrap()

from PIL import Image, ImageDraw  # noqa: E402
from core.gpu_lock import GpuBakeSlot  # noqa: E402

WORKER = "body-face-hair"
CONTRACT = HERO_DIR / "contract"
BODYFACE_BLEND = PART_DIR / "export" / "BodyFace.blend"
HAIR_BLEND = HERO_DIR / "parts" / "Hair" / "export" / "Hair.blend"
CAPELET_BLEND = HERO_DIR / "parts" / "CapeletClasp" / "export" / "Capelet.blend"
WORK_DIR = PART_DIR / "work"
OUT_SHEET = PART_DIR / "verify_face_hair.png"


def setup_cycles_gpu(scene: bpy.types.Scene) -> None:
    scene.render.engine = "CYCLES"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for dev_type in ("OPTIX", "CUDA"):
            try:
                prefs.compute_device_type = dev_type
                prefs.get_devices()
                if any(d.type == dev_type for d in prefs.devices):
                    break
            except Exception:
                continue
        for d in prefs.devices:
            d.use = d.type != "CPU"
        scene.cycles.device = "GPU"
    except Exception:
        pass
    scene.cycles.samples = 64
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 8
    scene.cycles.transparent_max_bounces = 48
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Base Contrast"
    except Exception:
        pass
    scene.view_settings.exposure = 0.0


def build_studio_rig(scene: bpy.types.Scene) -> bpy.types.Object:
    w = bpy.data.worlds.new("AliceVerifyWorld")
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (0.045, 0.048, 0.056, 1.0)
    bg.inputs["Strength"].default_value = 0.55
    nt.links.new(bg.outputs[0], out.inputs[0])
    scene.world = w

    def _add_area(name: str, loc, target, energy: float, size: float, color=(1.0, 1.0, 1.0)):
        ld = bpy.data.lights.new(name, type="AREA")
        ld.energy = energy
        ld.size = size
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        scene.collection.objects.link(lo)
        lo.location = Vector(loc)
        lo.rotation_euler = (Vector(target) - lo.location).to_track_quat("-Z", "Y").to_euler()
        return lo

    _add_area("Key_FrontTop", (0.85, -1.55, 2.30), (0.0, 0.0, 1.50), energy=150.0, size=1.1, color=(1.0, 0.97, 0.93))
    _add_area("Fill_Left", (-1.35, -1.20, 1.65), (0.0, 0.0, 1.48), energy=68.0, size=1.4, color=(0.90, 0.94, 1.0))
    _add_area("Rim_BackL", (-0.95, 1.35, 2.15), (0.0, 0.0, 1.50), energy=95.0, size=0.9, color=(0.94, 0.96, 1.0))
    _add_area("Rim_BackR", (0.95, 1.35, 1.95), (0.0, 0.0, 1.45), energy=85.0, size=1.0, color=(1.0, 0.96, 0.90))
    _add_area("Fill_Lower", (0.45, -1.40, 0.95), (0.25, -0.10, 1.05), energy=55.0, size=1.2, color=(1.0, 0.98, 0.95))

    cd = bpy.data.cameras.new("VerifyCam")
    cd.lens = 85.0
    cd.sensor_fit = "VERTICAL"
    cd.sensor_height = 24.0
    cd.clip_start = 0.05
    cam = bpy.data.objects.new("VerifyCam", cd)
    scene.collection.objects.link(cam)
    scene.camera = cam
    return cam


def main() -> None:
    WORK_DIR.mkdir(parents=True, exist_ok=True)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    setup_cycles_gpu(scene)
    cam = build_studio_rig(scene)

    for blend_p, pred in (
        (BODYFACE_BLEND, lambda n: n.startswith("SK_")),
        (HAIR_BLEND, lambda n: n in ("Hair_Bare", "Headband_Bow")),
        (CAPELET_BLEND, lambda n: n == "SK_Alice_Capelet"),
    ):
        if not blend_p.is_file():
            continue
        with bpy.data.libraries.load(str(blend_p), link=False) as (df, dt):
            dt.objects = [n for n in df.objects if pred(n)]
        for o in dt.objects:
            if o is not None:
                scene.collection.objects.link(o)

    for o in scene.objects:
        if o.type == "MESH":
            for md in list(o.modifiers):
                if md.type == "ARMATURE":
                    o.modifiers.remove(md)

    hb = bpy.data.objects.get("Headband_Bow")
    cape = bpy.data.objects.get("SK_Alice_Capelet")

    def _shoot(tag: str, tgt: Vector, frame_h: float, az_deg: float, el_deg: float, rx: int = 768, ry: int = 768) -> Path:
        scene.render.resolution_x = rx
        scene.render.resolution_y = ry
        dist = frame_h * 85.0 / 24.0
        az, el = math.radians(az_deg), math.radians(el_deg)
        cam.location = tgt + Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el))) * dist
        cam.rotation_euler = (tgt - cam.location).to_track_quat("-Z", "Y").to_euler()
        p = WORK_DIR / f"verify_{tag}.png"
        scene.render.filepath = str(p)
        bpy.ops.render.render(write_still=True)
        return p

    front_tgt = Vector((0.0, -0.02, 1.485))
    side_tgt = Vector((0.0, 0.01, 1.475))
    back_tgt = Vector((0.0, 0.04, 1.455))
    face_macro_tgt = Vector((0.0, -0.06, 1.548))
    hand_tgt = Vector((0.455, -0.155, 0.945))

    with GpuBakeSlot(worker_name=WORKER, max_slots=2):
        # 1. Front Face + Front Shoulder Waves + Headband over SK_Alice_Capelet
        if hb: hb.hide_render = False
        if cape: cape.hide_render = False
        p1 = _shoot("01_front_capelet", front_tgt, 0.54, 0.0, 2.0, 768, 768)

        # 2. Split: Side Profile (left) + 55-Deg Top-Down Marmoreal Angle (right) over Capelet
        p2a = _shoot("02a_side_profile", side_tgt, 0.54, -85.0, 2.0, 384, 768)
        p2b = _shoot("02b_topdown_55deg", Vector((0.0, 0.0, 1.48)), 0.56, 0.0, 55.0, 384, 768)

        # 3. Back 360 Lush Wavy Hair over SK_Alice_Capelet
        p3 = _shoot("03_back_360_hair", back_tgt, 0.58, 180.0, 6.0, 768, 768)

        # 4. Split: Close-up Face Likeness (Headband & Capelet hidden) vs Hand Knuckles/Nails Parity Macro
        if hb: hb.hide_render = True
        if cape: cape.hide_render = True
        p4a = _shoot("04a_parity_face", face_macro_tgt, 0.27, 0.0, 1.0, 384, 768)
        p4b = _shoot("04b_parity_hand", hand_tgt, 0.28, 22.0, 14.0, 384, 768)

    p2_img = Image.new("RGB", (768, 768), (18, 20, 24))
    p2_img.paste(Image.open(p2a).convert("RGB"), (0, 0))
    p2_img.paste(Image.open(p2b).convert("RGB"), (384, 0))
    ImageDraw.Draw(p2_img).line([(384, 0), (384, 768)], fill=(90, 96, 110), width=2)
    p2_path = WORK_DIR / "verify_02_side_55deg.png"
    p2_img.save(p2_path)

    p4_img = Image.new("RGB", (768, 768), (18, 20, 24))
    p4_img.paste(Image.open(p4a).convert("RGB"), (0, 0))
    p4_img.paste(Image.open(p4b).convert("RGB"), (384, 0))
    ImageDraw.Draw(p4_img).line([(384, 0), (384, 768)], fill=(90, 96, 110), width=2)
    p4_path = WORK_DIR / "verify_04_skin_parity.png"
    p4_img.save(p4_path)

    res = 768
    pad, hdr = 14, 34
    sheet = Image.new("RGB", (res * 2 + pad * 3, (res + hdr) * 2 + pad * 3), (18, 20, 26))
    dr = ImageDraw.Draw(sheet)
    panels = [
        (p1, "1. Front Face + Front Shoulder Waves + Headband over Capelet"),
        (p2_path, "2. Side Profile & 55-Deg Top-Down Marmoreal Check (0 Wing Flare)"),
        (p3, "3. Back 360 Lush Wavy MPFB2 Hair over Capelet"),
        (p4_path, "4. Feminine Face Likeness Macro vs Hand Knuckles/Nails Parity"),
    ]
    for idx, (sp, lbl) in enumerate(panels):
        c, r = idx % 2, idx // 2
        x0 = pad + c * (res + pad)
        y0 = pad + r * (res + hdr + pad)
        dr.rectangle([x0, y0, x0 + res, y0 + hdr], fill=(32, 36, 46))
        dr.text((x0 + 12, y0 + 10), lbl, fill=(238, 242, 248))
        sheet.paste(Image.open(sp).convert("RGB").resize((res, res), Image.LANCZOS), (x0, y0 + hdr))

    sheet.save(OUT_SHEET)
    print(f"=== [VERIFY SHEET SAVED] {OUT_SHEET} ===", flush=True)


if __name__ == "__main__":
    main()
