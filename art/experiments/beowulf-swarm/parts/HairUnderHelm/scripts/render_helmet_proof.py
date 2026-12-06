"""Render 4-view Helmet-On Proof Contact Sheet for HairUnderHelm + SK_Helmet + Mannequin Ghost.

Uses shared contract/qa_studio_rig.blend and wraps Cycles rendering in GpuBakeSlot(worker_name="face-hair", max_slots=2).
Writes ONLY inside parts/HairUnderHelm/qa_renders/.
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
HAIR_BLEND = HERO / "parts" / "HairUnderHelm" / "export" / "HairUnderHelm.blend"
HELM_BLEND = HERO / "parts" / "Helmet" / "export" / "Helmet.blend"
OUT_DIR = HERO / "parts" / "HairUnderHelm" / "qa_renders"


def frame_cam(cam_obj, center: Vector, radius: float, az_deg: float, el_deg: float, lens: float = 55.0) -> None:
    cam_obj.data.lens = lens
    fov_y = 2.0 * math.atan(cam_obj.data.sensor_width / (2.0 * lens))
    dist = max(0.32, (radius / max(0.12, math.sin(fov_y * 0.5))) * 1.18)
    az, el = math.radians(az_deg), math.radians(el_deg)
    cam_obj.location = center + Vector((math.sin(az) * math.cos(el) * dist,
                                        -math.cos(az) * math.cos(el) * dist,
                                        math.sin(el) * dist))
    cam_obj.rotation_euler = (center - cam_obj.location).to_track_quat("-Z", "Y").to_euler()


def apply_ghost(obj) -> None:
    mat = bpy.data.materials.new("MAT_QA_MannequinGhost")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.18, 0.20, 0.24, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.72
    obj.data.materials.clear()
    obj.data.materials.append(mat)


def append_meshes(blend_path: Path, scene, names=None) -> List[bpy.types.Object]:
    with bpy.data.libraries.load(str(blend_path), link=False) as (df, dt):
        dt.objects = [n for n in df.objects if (names is None or n in names)]
    out = []
    for o in dt.objects:
        if o is not None and o.type == "MESH":
            scene.collection.objects.link(o)
            out.append(o)
    return out


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=str(QA_RIG))
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 32
    scene.cycles.use_denoising = True
    res = 768
    scene.render.resolution_x = res
    scene.render.resolution_y = res
    scene.render.image_settings.file_format = "PNG"

    hair_objs = append_meshes(HAIR_BLEND, scene, names={"SK_HairUnderHelm"})
    helm_objs = append_meshes(HELM_BLEND, scene, names={"SK_Helmet"})
    body_objs = append_meshes(MANNEQUIN, scene, names={"Mannequin_Body"})
    for b in body_objs:
        apply_ghost(b)

    target = hair_objs + helm_objs
    all_pts = [o.matrix_world @ Vector(c) for o in target for c in o.bound_box]
    bmin = Vector((min(p.x for p in all_pts), min(p.y for p in all_pts), min(p.z for p in all_pts)))
    bmax = Vector((max(p.x for p in all_pts), max(p.y for p in all_pts), max(p.z for p in all_pts)))
    ctr = (bmin + bmax) * 0.5
    rad = max(0.08, (bmax - bmin).length * 0.5)

    cam = bpy.data.objects.get("CAM_QA_Full_50mm") or bpy.data.objects.new("CAM_QA", bpy.data.cameras.new("CAM_QA"))
    if cam.name not in scene.collection.objects:
        scene.collection.objects.link(cam)
    scene.camera = cam

    views = [
        ("01_front_000", 0.0,   6.0,  65.0, "FRONT 0 deg + SK_Helmet"),
        ("02_q34_045",   42.0,  10.0, 65.0, "3/4 LEFT 42 deg + SK_Helmet"),
        ("03_back_180",  180.0, 8.0,  65.0, "BACK 180 deg + SK_Helmet"),
        ("04_board_55",  22.0,  55.0, 48.0, "BOARD VIEW 55 deg + SK_Helmet"),
    ]
    shots = []
    with GpuBakeSlot(worker_name="face-hair", max_slots=2):
        for tag, az, el, lens, label in views:
            frame_cam(cam, ctr, rad, az, el, lens=lens)
            p = OUT_DIR / f"HairUnderHelm_with_helmet_{tag}.png"
            scene.render.filepath = str(p)
            bpy.ops.render.render(write_still=True)
            shots.append((p, label))

    pad, hdr = 16, 34
    sw, sh = res * 2 + pad * 3, (res + hdr) * 2 + pad * 3
    sheet = Image.new("RGB", (sw, sh), (18, 20, 26))
    draw = ImageDraw.Draw(sheet)
    for idx, (sp, label) in enumerate(shots):
        col, row = idx % 2, idx // 2
        x0 = pad + col * (res + pad)
        y0 = pad + row * (res + hdr + pad)
        draw.rectangle([x0, y0, x0 + res, y0 + hdr], fill=(32, 36, 46))
        draw.text((x0 + 12, y0 + 10), f"HairUnderHelm + Helmet | {label}", fill=(235, 238, 245))
        sheet.paste(Image.open(sp).convert("RGB").resize((res, res), Image.LANCZOS), (x0, y0 + hdr))

    out_sheet = OUT_DIR / "HairUnderHelm_with_helmet_contact_sheet.png"
    sheet.save(out_sheet)
    print(f"=== [HELMET PROOF DONE] {out_sheet} ({sw}x{sh}) ===", flush=True)


if __name__ == "__main__":
    main()
