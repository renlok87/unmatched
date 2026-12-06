"""Render 4-view Context Proof Contact Sheet for Beowulf Cloak (SK_Cloak + SK_Armor + SK_HairUnderHelm + SK_Helmet + Mannequin_Body).

Uses the exact same `contract/qa_studio_rig.blend` & 4 calibrated camera views as `render_qa_turntable.py`,
wrapped in `GpuBakeSlot(worker_name="cloth", max_slots=2)`.

Output:
  - art/experiments/beowulf-swarm/parts/Cloak/qa_renders/Cloak_with_armor_contact_sheet.png

Run in headless Blender 5.2:
    blender --background --python-exit-code 1 --python art/experiments/beowulf-swarm/parts/Cloak/scripts/render_context_proof.py
"""
from __future__ import annotations

import math
import sys
from pathlib import Path
from typing import List

import bpy
from mathutils import Vector

REPO_ROOT = Path(__file__).resolve().parents[6]
SWARM_ROOT = REPO_ROOT / "tools" / "art" / "modular-swarm"
if str(SWARM_ROOT) not in sys.path:
    sys.path.insert(0, str(SWARM_ROOT))

from core.env_bootstrap import bootstrap
bootstrap()

from PIL import Image, ImageDraw
from core.gpu_lock import GpuBakeSlot

HERO_DIR = REPO_ROOT / "art" / "experiments" / "beowulf-swarm"
CONTRACT_DIR = HERO_DIR / "contract"
OUT_DIR = HERO_DIR / "parts" / "Cloak" / "qa_renders"


def _frame_camera_on_bounds(cam_obj: bpy.types.Object, center: Vector, radius: float, az_deg: float, el_deg: float, lens: float = 55.0) -> None:
    cam_obj.data.lens = lens
    fov_y = 2.0 * math.atan(cam_obj.data.sensor_width / (2.0 * lens))
    dist = max(0.32, (radius / max(0.12, math.sin(fov_y * 0.5))) * 1.16)
    az = math.radians(az_deg)
    el = math.radians(el_deg)
    dx = math.sin(az) * math.cos(el) * dist
    dy = -math.cos(az) * math.cos(el) * dist
    dz = math.sin(el) * dist
    cam_obj.location = center + Vector((dx, dy, dz))
    cam_obj.rotation_euler = (center - cam_obj.location).to_track_quat("-Z", "Y").to_euler()


def _append_all_meshes(blend_path: Path, scene: bpy.types.Scene) -> List[bpy.types.Object]:
    with bpy.data.libraries.load(str(blend_path), link=False) as (df, dt):
        dt.objects = list(df.objects)
    out = []
    for o in dt.objects:
        if o is not None and o.type == "MESH":
            scene.collection.objects.link(o)
            out.append(o)
    return out


def main() -> None:
    res = 768
    samples = 32
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    bpy.ops.wm.open_mainfile(filepath=str(CONTRACT_DIR / "qa_studio_rig.blend"))
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.render.resolution_x = res
    scene.render.resolution_y = res
    scene.render.image_settings.file_format = "PNG"

    # Append FULL Beowulf character context: Cloak + Armor + HairUnderHelm + Helmet + BodyFace!
    cloak_objs = _append_all_meshes(HERO_DIR / "parts/Cloak/export/Cloak.blend", scene)
    _append_all_meshes(HERO_DIR / "parts/Armor/export/Armor.blend", scene)
    _append_all_meshes(HERO_DIR / "parts/HairUnderHelm/export/HairUnderHelm.blend", scene)
    _append_all_meshes(HERO_DIR / "parts/Helmet/export/Helmet.blend", scene)
    body_objs = _append_all_meshes(HERO_DIR / "parts/BodyFace/export/BodyFace.blend", scene)

    # Frame cleanly on full dressed hero torso+cloak+head (bounds of Cloak + Helmet + Armor)
    all_hero = [o for o in scene.collection.objects if o.type == "MESH" and not o.name.startswith(("Floor", "BG", "Studio", "Pedestal"))]
    pts = [o.matrix_world @ Vector(c) for o in all_hero for c in o.bound_box]
    bmin = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    bmax = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    ctr = (bmin + bmax) * 0.5
    rad = max(0.35, (bmax - bmin).length * 0.45)

    # Also compute upper-chest/mantle/torc/beard close-up target for View 4? Keep standard 4 views matching turntable!
    cam = bpy.data.objects.get("CAM_QA_Full_50mm") or bpy.data.objects.new("CAM_QA", bpy.data.cameras.new("CAM_QA"))
    if cam.name not in scene.collection.objects:
        scene.collection.objects.link(cam)
    scene.camera = cam

    views = [
        ("ctx_01_front_000", 0.0, 6.0, 65.0, "CONTEXT FRONT 0 deg (Cloak+Armor+Beard+Helm)"),
        ("ctx_02_q34_045", 42.0, 10.0, 65.0, "CONTEXT 3/4 LEFT 42 deg"),
        ("ctx_03_back_180", 180.0, 8.0, 65.0, "CONTEXT BACK 180 deg"),
        ("ctx_04_board_55", 22.0, 55.0, 48.0, "CONTEXT BOARD VIEW 55 deg"),
    ]
    shot_paths = []
    with GpuBakeSlot(worker_name="cloth", max_slots=2):
        for tag, az, el, lens, label in views:
            _frame_camera_on_bounds(cam, ctr, rad, az, el, lens=lens)
            p = OUT_DIR / f"Cloak_{tag}.png"
            scene.render.filepath = str(p)
            bpy.ops.render.render(write_still=True)
            shot_paths.append((p, label))

        # Extra macro close-up of Chest Torc + Beard + Fur Collar (super helpful for self-QA & critic!)
        macro_ctr = Vector((0.0, -0.08, 1.54))
        _frame_camera_on_bounds(cam, macro_ctr, 0.28, 12.0, 8.0, lens=75.0)
        macro_p = OUT_DIR / "Cloak_ctx_05_torc_collar_macro.png"
        scene.render.filepath = str(macro_p)
        bpy.ops.render.render(write_still=True)

    # Stitch labeled 2x2 Context Proof Contact Sheet
    pad = 16
    hdr = 34
    sheet_w = res * 2 + pad * 3
    sheet_h = (res + hdr) * 2 + pad * 3
    sheet = Image.new("RGB", (sheet_w, sheet_h), (18, 20, 26))
    draw = ImageDraw.Draw(sheet)
    for idx, (sp, label) in enumerate(shot_paths):
        col = idx % 2
        row = idx // 2
        x0 = pad + col * (res + pad)
        y0 = pad + row * (res + hdr + pad)
        draw.rectangle([x0, y0, x0 + res, y0 + hdr], fill=(32, 36, 46))
        draw.text((x0 + 12, y0 + 10), f"Cloak Context | {label}", fill=(235, 238, 245))
        tile = Image.open(sp).convert("RGB").resize((res, res), Image.LANCZOS)
        sheet.paste(tile, (x0, y0 + hdr))

    sheet_path = OUT_DIR / "Cloak_with_armor_contact_sheet.png"
    sheet.save(sheet_path)
    print(f"=== [CONTEXT PROOF DONE] {sheet_path} ({sheet_w}x{sheet_h}) + macro {macro_p} ===", flush=True)


if __name__ == "__main__":
    main()
