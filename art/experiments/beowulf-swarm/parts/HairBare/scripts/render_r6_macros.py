"""Render tight R6 close-up Cycles verification macros for HairBare and HairUnderHelm.

Uses contract/qa_studio_rig.blend + read-only SK_BodyFace (fallback Mannequin_Body) + SK_Helmet.
Wrapped in GpuBakeSlot(worker_name="face-hair", max_slots=2).
Writes ONLY inside parts/HairBare/qa_renders/.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path
from typing import List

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
QA_RIG = HERO / "contract" / "qa_studio_rig.blend"
MANNEQUIN = HERO / "contract" / "mannequin_canonical.blend"
BODY_BLEND = HERO / "parts" / "BodyFace" / "export" / "BodyFace.blend"
HAIR_BARE_BLEND = HERO / "parts" / "HairBare" / "export" / "HairBare.blend"
HAIR_HELM_BLEND = HERO / "parts" / "HairUnderHelm" / "export" / "HairUnderHelm.blend"
HELM_BLEND = HERO / "parts" / "Helmet" / "export" / "Helmet.blend"
OUT_DIR = HERO / "parts" / "HairBare" / "qa_renders"


def frame_cam(cam_obj, center: Vector, dist: float, az_deg: float, el_deg: float, lens: float = 85.0) -> None:
    cam_obj.data.lens = lens
    az, el = math.radians(az_deg), math.radians(el_deg)
    cam_obj.location = center + Vector((
        math.sin(az) * math.cos(el) * dist,
        -math.cos(az) * math.cos(el) * dist,
        math.sin(el) * dist,
    ))
    cam_obj.rotation_euler = (center - cam_obj.location).to_track_quat("-Z", "Y").to_euler()


def append_meshes(blend_path: Path, scene, names=None) -> List[bpy.types.Object]:
    if not blend_path.exists():
        return []
    with bpy.data.libraries.load(str(blend_path), link=False) as (df, dt):
        dt.objects = [n for n in df.objects if (names is None or n in names)]
    out = []
    for o in dt.objects:
        if o is not None and o.type == "MESH":
            scene.collection.objects.link(o)
            out.append(o)
    return out


def set_vis(objs: List[bpy.types.Object], visible: bool) -> None:
    for o in objs:
        o.hide_viewport = not visible
        o.hide_render = not visible


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=str(QA_RIG))
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 40
    scene.cycles.use_denoising = True
    scene.cycles.transparent_max_bounces = 16
    res = 768
    scene.render.resolution_x = res
    scene.render.resolution_y = res
    scene.render.image_settings.file_format = "PNG"

    # BodyFace.blend stores the actual 4K weathered skin head + eyes + lashes!
    body_objs = append_meshes(BODY_BLEND, scene, names={"Mannequin_Body", "Prop_EyelashCards"})
    if not body_objs:
        body_objs = append_meshes(MANNEQUIN, scene, names={"Mannequin_Body"})
    bare_objs = append_meshes(HAIR_BARE_BLEND, scene, names={"SK_HairBare"})
    helm_hair_objs = append_meshes(HAIR_HELM_BLEND, scene, names={"SK_HairUnderHelm"})
    helm_objs = append_meshes(HELM_BLEND, scene, names={"SK_Helmet"})

    cam = bpy.data.objects.get("CAM_QA_Full_50mm") or bpy.data.objects.new("CAM_QA", bpy.data.cameras.new("CAM_QA"))
    if cam.name not in scene.collection.objects:
        scene.collection.objects.link(cam)
    scene.camera = cam

    # 4 tight macro verification shots matching Critic B6 P0-3A, P0-3B, P0-4
    # Center landmarks: eye_mid Z=1.787, mouth Z=1.715, chin Z=1.684, nape Z=1.65
    shot_specs = [
        ("01_bare_front_macro",    True,  False, False, Vector((0.0, -0.10, 1.725)), 0.72,   0.0,  3.0, 85.0,
         "HairBare FRONT MACRO (Hairline / Temples / Mustache / Beard)"),
        ("02_bare_34_right_macro", True,  False, False, Vector((0.0, -0.07, 1.725)), 0.76, -38.0,  5.0, 85.0,
         "HairBare 3/4 VIEWER-RIGHT MACRO (Ear Sideburn / Cheek Beard)"),
        ("03_bare_back_nape",      True,  False, False, Vector((0.0,  0.02, 1.710)), 0.80, 180.0,  6.0, 80.0,
         "HairBare BACK CROWN & NAPE MACRO (Crown / Nape Locks)"),
        ("04_helm_front_macro",    False, True,  True,  Vector((0.0, -0.10, 1.725)), 0.74,   0.0,  3.0, 85.0,
         "HairUnderHelm + SK_Helmet FRONT MACRO (Sideburns / Mustache)"),
    ]

    shots = []
    with GpuBakeSlot(worker_name="face-hair", max_slots=2):
        for tag, show_bare, show_hh, show_helm, ctr, dist, az, el, lens, label in shot_specs:
            set_vis(bare_objs, show_bare)
            set_vis(helm_hair_objs, show_hh)
            set_vis(helm_objs, show_helm)
            frame_cam(cam, ctr, dist, az, el, lens=lens)
            p = OUT_DIR / f"R6_macro_{tag}.png"
            scene.render.filepath = str(p)
            bpy.ops.render.render(write_still=True)
            shots.append((p, label))

    pad, hdr = 16, 36
    sw, sh = res * 2 + pad * 3, (res + hdr) * 2 + pad * 3
    sheet = Image.new("RGB", (sw, sh), (18, 20, 26))
    draw = ImageDraw.Draw(sheet)
    for idx, (sp, label) in enumerate(shots):
        col, row = idx % 2, idx // 2
        x0 = pad + col * (res + pad)
        y0 = pad + row * (res + hdr + pad)
        draw.rectangle([x0, y0, x0 + res, y0 + hdr], fill=(32, 36, 46))
        draw.text((x0 + 12, y0 + 11), label, fill=(235, 238, 245))
        sheet.paste(Image.open(sp).convert("RGB").resize((res, res), Image.LANCZOS), (x0, y0 + hdr))

    out_sheet = OUT_DIR / "R6_macro_verify_sheet.png"
    sheet.save(out_sheet)
    print(f"=== [R6 MACRO SHEET DONE] {out_sheet} ({sw}x{sh}) ===", flush=True)


if __name__ == "__main__":
    main()
