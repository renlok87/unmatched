"""Close-up face macro render of BodyFace (85mm, qa_studio_rig lights) for part-qa-critic.

  blender --background --python-exit-code 1 --python parts/BodyFace/scripts/render_face_macro.py -- \
      [--res 768] [--samples 96] [--az 0] [--out qa_renders/BodyFace_face_macro.png]
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

PART_DIR = Path(__file__).resolve().parents[1]
HERO_DIR = PART_DIR.parents[1]
REPO = HERO_DIR.parents[2]
sys.path.insert(0, str(REPO / "tools" / "art" / "modular-swarm"))
from core.env_bootstrap import bootstrap  # noqa: E402

bootstrap()
from core.gpu_lock import GpuBakeSlot  # noqa: E402


def main() -> None:
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--res", type=int, default=768)
    ap.add_argument("--samples", type=int, default=96)
    ap.add_argument("--az", type=float, default=0.0)
    ap.add_argument("--el", type=float, default=2.0)
    ap.add_argument("--frame-h", type=float, default=0.27, help="vertical frame height in metres")
    ap.add_argument("--out", default=str(PART_DIR / "qa_renders" / "BodyFace_face_macro.png"))
    args = ap.parse_args(argv)

    bpy.ops.wm.open_mainfile(filepath=str(HERO_DIR / "contract" / "qa_studio_rig.blend"))
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "OPTIX"
        prefs.get_devices()
        for d in prefs.devices:
            d.use = d.type != "CPU"
        scene.cycles.device = "GPU"
    except Exception as exc:
        print("GPU fallback", exc)
    scene.cycles.samples = args.samples
    scene.cycles.use_denoising = True
    scene.render.resolution_x = scene.render.resolution_y = args.res
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = scene.view_settings.view_transform  # keep rig's calibrated transform

    blend = PART_DIR / "export" / "BodyFace.blend"
    with bpy.data.libraries.load(str(blend), link=False) as (df, dt):
        dt.objects = list(df.objects)
    for o in dt.objects:
        if o is not None and o.type in ("MESH", "ARMATURE"):
            scene.collection.objects.link(o)
    for o in scene.objects:
        if o.type == "ARMATURE":
            o.hide_render = True

    import json
    lm = json.loads((HERO_DIR / "contract" / "landmarks.json").read_text(encoding="utf-8"))
    tgt = Vector((0.0, lm["eye_mid"][1], 0.5 * (lm["eye_mid"][2] + lm["chin"][2]) + 0.012))
    cam = bpy.data.objects.get("CAM_QA_Macro_85mm")
    cam.data.lens = 85.0
    cam.data.sensor_fit = "VERTICAL"
    cam.data.sensor_height = 24.0
    dist = args.frame_h * 85.0 / 24.0
    az, el = math.radians(args.az), math.radians(args.el)
    cam.location = tgt + Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el))) * dist
    cam.rotation_euler = (tgt - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.data.clip_start = 0.05
    scene.camera = cam
    out = Path(args.out).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    scene.render.filepath = str(out)
    with GpuBakeSlot(worker_name="body-anatomy", max_slots=2):
        bpy.ops.render.render(write_still=True)
    print("=== [FACE MACRO DONE]", out, "===", flush=True)


if __name__ == "__main__":
    main()
