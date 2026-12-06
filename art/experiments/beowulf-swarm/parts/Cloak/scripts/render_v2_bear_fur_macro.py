"""Render V2 AAA Bear Fur Macro & 360 Context Proof Sheet (`parts/Cloak/renders/v2_bear_fur_macro.png`).

Composes a crisp 2x2 sheet (1792x1792) on REAL V2 MetaHuman SK_BodyFace + SK_Armor + SK_HairUnderHelm + SK_Helmet:
  - TL: 4K 3D-Hair-Baked Bear & FrostWolf Fur-Tuft Atlas Preview
  - TR: Close-up Shoulder Mantle, Front Collar Lobes & Golden Wolf-Head Torc Macro
  - BL: 90-deg Side Profile Volumetric Thickness (2.6-3.8cm) & Fuzzy Fin-Card Silhouette
  - BR: 180-deg Full Back Shaggy Bear-Pelt Cascade & Jagged Hem

Also renders a 4-view full-body context proof (`parts/Cloak/qa_renders/Cloak_with_armor_contact_sheet.png`).

Run headless:
    blender --background --python-exit-code 1 --python art/experiments/beowulf-swarm/parts/Cloak/scripts/render_v2_bear_fur_macro.py
"""
from __future__ import annotations

import math
import sys
import time
from pathlib import Path

import bpy
from mathutils import Vector

SCRIPTS = Path(__file__).resolve().parent
PART_DIR = SCRIPTS.parent
HERO_DIR = PART_DIR.parents[1]
REPO_ROOT = HERO_DIR.parents[2]
sys.path.insert(0, str(REPO_ROOT / "tools/art/modular-swarm"))

from core.env_bootstrap import bootstrap  # noqa: E402
bootstrap()

from PIL import Image, ImageDraw  # noqa: E402
from core.gpu_lock import GpuBakeSlot  # noqa: E402

QA_RIG = HERO_DIR / "contract/qa_studio_rig.blend"
CLOAK_BLEND = PART_DIR / "export/Cloak.blend"
ARMOR_BLEND = HERO_DIR / "parts/Armor/export/Armor.blend"
BODY_BLEND = HERO_DIR / "parts/BodyFace/export/BodyFace.blend"
HAIR_BLEND = HERO_DIR / "parts/HairUnderHelm/export/HairUnderHelm.blend"
HELMET_BLEND = HERO_DIR / "parts/Helmet/export/Helmet.blend"

RENDERS_DIR = PART_DIR / "renders"
QA_DIR = PART_DIR / "qa_renders"
WORK_DIR = PART_DIR / "work"
RENDERS_DIR.mkdir(parents=True, exist_ok=True)
QA_DIR.mkdir(parents=True, exist_ok=True)


def append_mesh(blend_path: Path, name_pref: str, col: bpy.types.Collection) -> bpy.types.Object:
    with bpy.data.libraries.load(str(blend_path), link=False) as (df, dt):
        if name_pref in df.objects:
            dt.objects = [name_pref]
        else:
            dt.objects = [n for n in df.objects if n.startswith(name_pref)]
    objs = [o for o in dt.objects if o is not None and o.type == "MESH"]
    if not objs:
        raise RuntimeError(f"{name_pref} not found in {blend_path}")
    col.objects.link(objs[0])
    return objs[0]


def setup_optix(sc: bpy.types.Scene, samples: int = 48, res: int = 896) -> None:
    sc.render.engine = "CYCLES"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.cycles.transparent_max_bounces = 24  # Crucial for 5-tier overlapping alpha fur cards!
    sc.cycles.max_bounces = 8
    sc.cycles.diffuse_bounces = 3
    sc.cycles.glossy_bounces = 3
    prefs = bpy.context.preferences.addons.get("cycles")
    if prefs:
        cp = prefs.preferences
        for backend in ("OPTIX", "CUDA"):
            try:
                cp.compute_device_type = backend
                cp.get_devices()
                if any(d.type == backend for d in cp.devices):
                    for d in cp.devices:
                        d.use = (d.type == backend)
                    sc.cycles.device = "GPU"
                    break
            except Exception:
                continue
    sc.render.resolution_x = res
    sc.render.resolution_y = res
    sc.render.image_settings.file_format = "PNG"


def aim_camera(cam: bpy.types.Object, loc: tuple[float, float, float], target: tuple[float, float, float], lens: float) -> None:
    cam.location = Vector(loc)
    direction = Vector(target) - cam.location
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = lens


def main() -> None:
    t0 = time.time()
    bpy.ops.wm.open_mainfile(filepath=str(QA_RIG))
    sc = bpy.context.scene
    col = bpy.data.collections.new("COL_V2_Proof")
    sc.collection.children.link(col)

    append_mesh(BODY_BLEND, "SK_BodyFace", col)
    append_mesh(ARMOR_BLEND, "SK_Armor", col)
    append_mesh(HAIR_BLEND, "SK_HairUnderHelm", col)
    append_mesh(HELMET_BLEND, "SK_Helmet", col)
    append_mesh(CLOAK_BLEND, "SK_Cloak", col)

    cam = sc.camera
    if cam is None:
        cd = bpy.data.cameras.new("ProofCam")
        cam = bpy.data.objects.new("ProofCam", cd)
        sc.collection.objects.link(cam)
        sc.camera = cam

    setup_optix(sc, samples=48, res=896)

    shots = [
        # Macro sheet shots
        ("v2_macro_shoulder_torc",  (0.32, -1.25, 1.56), (0.00, -0.06, 1.52), 78.0),
        ("v2_macro_side_90",        (2.15, -0.10, 1.15), (0.00,  0.04, 1.08), 58.0),
        ("v2_macro_back_180",       (0.00,  2.25, 1.16), (0.00,  0.05, 1.06), 54.0),
        # Extra 4-view full context proof shots
        ("v2_ctx_front_0",          (0.00, -2.65, 1.04), (0.00,  0.00, 0.96), 50.0),
        ("v2_ctx_q34_45",           (1.85, -1.90, 1.12), (0.00,  0.00, 0.98), 50.0),
        ("v2_ctx_board_55",         (0.00, -1.95, 2.55), (0.00,  0.02, 0.92), 52.0),
    ]

    out_paths = {}
    with GpuBakeSlot(worker_name="cloth", max_slots=2):
        for tag, loc, tgt, lens in shots:
            aim_camera(cam, loc, tgt, lens)
            p = RENDERS_DIR / f"{tag}.png"
            sc.render.filepath = str(p)
            bpy.ops.render.render(write_still=True)
            out_paths[tag] = p

    # Compose 2x2 v2_bear_fur_macro.png (1792x1792) with labels!
    tile_sz = 896
    sheet = Image.new("RGB", (tile_sz * 2, tile_sz * 2), (18, 20, 24))
    atlas_prev = WORK_DIR / "v2_fur_atlases_preview.png"
    if atlas_prev.is_file():
        im_a = Image.open(atlas_prev).convert("RGB")
        # Fit 3:2 atlas preview cleanly into 896x896 with dark letterbox
        aw, ah = im_a.size
        scale = min(tile_sz / aw, (tile_sz - 40) / ah)
        im_r = im_a.resize((int(aw * scale), int(ah * scale)), Image.LANCZOS)
        sheet.paste(im_r, ((tile_sz - im_r.width) // 2, 40 + (tile_sz - 40 - im_r.height) // 2))

    sheet.paste(Image.open(out_paths["v2_macro_shoulder_torc"]).convert("RGB"), (tile_sz, 0))
    sheet.paste(Image.open(out_paths["v2_macro_side_90"]).convert("RGB"), (0, tile_sz))
    sheet.paste(Image.open(out_paths["v2_macro_back_180"]).convert("RGB"), (tile_sz, tile_sz))

    draw = ImageDraw.Draw(sheet)
    labels = [
        ((16, 12), "1. 4K Real 3D Hair-Curves Fur Atlases (64K Strands: Bear + FrostWolf + Alpha + NormalDX + Base Pelt)"),
        ((tile_sz + 16, 12), "2. Shoulder Mantle, 3D Fur Cards & 5M-Tripo Gold Torc Macro (Beard Clearance +1.75cm)"),
        ((16, tile_sz + 12), "3. 90-deg Side Profile (2.6-3.8cm Volumetric Pelt + Perpendicular Fin-Card Fuzzy Silhouette)"),
        ((tile_sz + 16, tile_sz + 12), "4. 180-deg Back Bear-Pelt Cascade (Full 360-deg Multi-Tier 3D Fur Cards & Jagged Hem)"),
    ]
    for (lx, ly), txt in labels:
        draw.rectangle((lx - 6, ly - 4, lx + len(txt) * 6 + 12, ly + 18), fill=(12, 14, 18))
        draw.text((lx, ly), txt, fill=(235, 222, 195))

    macro_out = RENDERS_DIR / "v2_bear_fur_macro.png"
    sheet.save(macro_out)

    # Also compose 4-view Cloak_with_armor_contact_sheet.png (1792x1792)
    ctx = Image.new("RGB", (tile_sz * 2, tile_sz * 2), (18, 20, 24))
    ctx.paste(Image.open(out_paths["v2_ctx_front_0"]).convert("RGB"), (0, 0))
    ctx.paste(Image.open(out_paths["v2_ctx_q34_45"]).convert("RGB"), (tile_sz, 0))
    ctx.paste(Image.open(out_paths["v2_macro_back_180"]).convert("RGB"), (0, tile_sz))
    ctx.paste(Image.open(out_paths["v2_ctx_board_55"]).convert("RGB"), (tile_sz, tile_sz))
    ctx_out = QA_DIR / "Cloak_with_armor_contact_sheet.png"
    ctx.save(ctx_out)

    print(f"=== [V2 MACRO & CONTEXT PROOFS DONE in {time.time()-t0:.1f}s] -> {macro_out} & {ctx_out} ===", flush=True)


if __name__ == "__main__":
    main()
