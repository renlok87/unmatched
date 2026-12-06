"""Supplementary weapon QA views (same calibrated contract/qa_studio_rig.blend as render_qa_turntable.py).

The stock turntable looks from -Y (az=0), i.e. edge-on for the socket-frame weapons
(sword flats / shield faces point along +-X). This renders face-on +X / -X, 3/4, 55 deg board
and macro views into `<ModId>_qa_views_sheet.png` (2x3), inside a GpuBakeSlot.

  blender --background --python-exit-code 1 --python render_weapon_views.py -- --module-id Shield
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import weapons_common as wc  # noqa: E402
from core.render_qa_turntable import _frame_camera_on_bounds  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

VIEWS = {
    "Sword": [
        ("v1_flat_px", 90.0, 4.0, 65.0, None, None, "FLAT FACE +X (front of fuller)"),
        ("v2_q34", 35.0, 14.0, 65.0, None, None, "3/4 (edge + flat)"),
        ("v3_flat_nx", 270.0, 4.0, 65.0, None, None, "FLAT FACE -X"),
        ("v4_board55", 120.0, 55.0, 48.0, None, None, "BOARD VIEW 55 deg"),
        ("v5_hilt_macro", 62.0, 12.0, 80.0, (0.0, 0.0, -0.005), 0.125, "HILT MACRO (guard/grip/pommel)"),
        ("v6_fuller_macro", 100.0, 8.0, 80.0, (0.0, 0.0, 0.30), 0.12, "FULLER KNOTWORK MACRO"),
    ],
    "Shield": [
        ("v1_front_px", 90.0, 4.0, 65.0, None, None, "FRONT +X (planks / boss / rim)"),
        ("v2_front_q34", 48.0, 16.0, 65.0, None, None, "FRONT 3/4"),
        ("v3_back_nx", 270.0, 4.0, 65.0, None, None, "BACK -X (handle / battens / straps)"),
        ("v4_back_q34", 228.0, 22.0, 65.0, None, None, "BACK 3/4"),
        ("v5_board55", 110.0, 55.0, 48.0, None, None, "BOARD VIEW 55 deg"),
        ("v6_back_macro", 245.0, 14.0, 70.0, (0.0, 0.0, 0.05), 0.17, "BACK MACRO (grip / boss pocket / strap)"),
    ],
}


def main() -> None:
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--module-id", required=True)
    ap.add_argument("--samples", type=int, default=48)
    ap.add_argument("--res", type=int, default=768)
    a = ap.parse_args(argv)
    mod = a.module_id
    part = wc.HERO_DIR / "parts" / mod
    blend = part / "export" / f"{mod}.blend"
    out_dir = part / "qa_renders"
    out_dir.mkdir(parents=True, exist_ok=True)

    bpy.ops.wm.open_mainfile(filepath=str(wc.CONTRACT / "qa_studio_rig.blend"))
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    wc.setup_cycles(scene, a.samples)
    scene.cycles.samples = a.samples
    scene.cycles.use_denoising = True
    scene.render.resolution_x = a.res
    scene.render.resolution_y = a.res
    scene.render.image_settings.file_format = "PNG"
    with bpy.data.libraries.load(str(blend), link=False) as (df, dt):
        dt.objects = list(df.objects)
    meshes = []
    for o in dt.objects:
        if o is not None and o.type == "MESH":
            scene.collection.objects.link(o)
            meshes.append(o)
    # Socket-frame weapons sit half below the rig floor (z=0); lift them for THIS render only
    # (the asset itself stays at the socket origin).
    pts0 = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
    lift = max(0.0, 0.004 - min(p.z for p in pts0))
    for o in meshes:
        o.location.z += lift
    bpy.context.view_layer.update()
    print(f"[weapons] render-only lift {lift:.4f} m", flush=True)
    pts = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
    bmin = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    bmax = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    ctr = (bmin + bmax) * 0.5
    rad = max(0.08, (bmax - bmin).length * 0.5)
    cam = bpy.data.objects.get("CAM_QA_Full_50mm") or bpy.data.objects.new("CAM_QA", bpy.data.cameras.new("CAM_QA"))
    if cam.name not in scene.collection.objects:
        scene.collection.objects.link(cam)
    scene.camera = cam
    shots = []
    with wc.GpuBakeSlot(worker_name="weapons", max_slots=2):
        for tag, az, el, lens, c, r, label in VIEWS[mod]:
            cc = (Vector(c) + Vector((0, 0, lift))) if c else ctr
            rr = r if r else rad
            _frame_camera_on_bounds(cam, cc, rr, az, el, lens=lens)
            p = out_dir / f"{mod}_{tag}.png"
            scene.render.filepath = str(p)
            bpy.ops.render.render(write_still=True)
            shots.append((p, label))
    res, pad, hdr = a.res, 16, 34
    cols, rows = 3, 2
    sheet = Image.new("RGB", (res * cols + pad * (cols + 1), (res + hdr) * rows + pad * (rows + 1)), (18, 20, 26))
    d = ImageDraw.Draw(sheet)
    for i, (p, label) in enumerate(shots):
        x0 = pad + (i % cols) * (res + pad)
        y0 = pad + (i // cols) * (res + hdr + pad)
        d.rectangle([x0, y0, x0 + res, y0 + hdr], fill=(32, 36, 46))
        d.text((x0 + 12, y0 + 10), f"{mod} | {label}", fill=(235, 238, 245))
        sheet.paste(Image.open(p).convert("RGB").resize((res, res), Image.LANCZOS), (x0, y0 + hdr))
    sp = out_dir / f"{mod}_qa_views_sheet.png"
    sheet.save(sp)
    print(f"=== [WEAPON VIEWS DONE] {sp} ===", flush=True)


if __name__ == "__main__":
    main()
