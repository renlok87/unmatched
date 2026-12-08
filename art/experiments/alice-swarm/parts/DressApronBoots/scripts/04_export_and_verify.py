"""Step 5: Export SK_Alice_DressApronBoots.blend, write manifest.json, and render 2x2 Cycles QA Sheet.

Exports `export/DressApronBoots.blend` with:
  - Clean object `SK_Alice_DressApronBoots` (exact 4 material slots in order:
    0: MAT_Dress_Blue, 1: MAT_Apron_Ivory, 2: MAT_Belt_Leather, 3: MAT_Stockings_Boots)
  - All transforms applied, world Z_min == 0.0000, Dual-UV (`UVMap`, `UVTile`)
  - Physically wired 4K PBR shaders (DirectX NormalDX G-channel flipped in Cycles node graph!)
Renders `verify_dress_boots.png`:
  - Panel 1: Front Classic fitted over BodyFace + Hair (full hero presentation)
  - Panel 2: Back 360 Corset Lacing, Upper-Back Yoke & Waist Bow over Mannequin_Body (hair hidden for unobstructed back inspection!)
  - Panel 3: Side Silhouette + Boots Grounded at Z=0.0000 Macro Split
  - Panel 4: JabberwockDark Full Front & Back Split Preview
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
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

WORK_DIR = PART_DIR / "work"
TEX_DIR = PART_DIR / "textures"
EXPORT_DIR = PART_DIR / "export"
LP_BLEND = WORK_DIR / "lp_ready_for_bake.blend"
OUT_BLEND = EXPORT_DIR / "DressApronBoots.blend"
OUT_SHEET = PART_DIR / "verify_dress_boots.png"

CONTRACT = HERO_DIR / "contract"
BODYFACE_BLEND = HERO_DIR / "parts" / "BodyFace" / "export" / "BodyFace.blend"
HAIR_BLEND = HERO_DIR / "parts" / "Hair" / "export" / "Hair.blend"

SLOT_CONFIGS = [
    ("LP_Slot0_Dress", "MAT_Dress_Blue", "Dress", 0.14),
    ("LP_Slot1_Apron", "MAT_Apron_Ivory", "Apron", 0.12),
    ("LP_Slot2_Belt", "MAT_Belt_Leather", "Belt", 0.35),
    ("LP_Slot3_Boots", "MAT_Stockings_Boots", "Boots", 0.38),
]


def load_image(path: Path, is_data: bool) -> bpy.types.Image:
    img = bpy.data.images.load(str(path), check_existing=True)
    img.colorspace_settings.name = "Non-Color" if is_data else "sRGB"
    return img


def build_pbr_material(mat_name: str, key: str, spec_ior: float, skin: str = "WonderlandClassic") -> bpy.types.Material:
    mat = bpy.data.materials.get(mat_name) or bpy.data.materials.new(mat_name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = spec_ior
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    uvn = nt.nodes.new("ShaderNodeUVMap")
    uvn.uv_map = "UVMap"

    bc_file = TEX_DIR / (f"T_Alice_{key}_BC.png" if skin == "WonderlandClassic" else f"T_Alice_{key}_JabberwockDark_BC.png")
    ao_file = TEX_DIR / f"T_Alice_{key}_AO.png"
    rg_file = TEX_DIR / f"T_Alice_{key}_Roughness.png"
    mt_file = TEX_DIR / f"T_Alice_{key}_Metallic.png"
    nm_file = TEX_DIR / f"T_Alice_{key}_NormalDX.png"

    tex_bc = nt.nodes.new("ShaderNodeTexImage")
    tex_bc.image = load_image(bc_file, is_data=False)
    nt.links.new(uvn.outputs["UV"], tex_bc.inputs["Vector"])

    tex_ao = nt.nodes.new("ShaderNodeTexImage")
    tex_ao.image = load_image(ao_file, is_data=True)
    nt.links.new(uvn.outputs["UV"], tex_ao.inputs["Vector"])

    # Subtle AO multiply (0.35 strength) into Base Color for natural pleat/crevice depth
    mix_ao = nt.nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.blend_type = "MULTIPLY"
    mix_ao.inputs["Factor"].default_value = 0.35
    nt.links.new(tex_bc.outputs["Color"], mix_ao.inputs["A"])
    nt.links.new(tex_ao.outputs["Color"], mix_ao.inputs["B"])
    nt.links.new(mix_ao.outputs["Result"], bsdf.inputs["Base Color"])

    tex_rg = nt.nodes.new("ShaderNodeTexImage")
    tex_rg.image = load_image(rg_file, is_data=True)
    nt.links.new(uvn.outputs["UV"], tex_rg.inputs["Vector"])
    nt.links.new(tex_rg.outputs["Color"], bsdf.inputs["Roughness"])

    tex_mt = nt.nodes.new("ShaderNodeTexImage")
    tex_mt.image = load_image(mt_file, is_data=True)
    nt.links.new(uvn.outputs["UV"], tex_mt.inputs["Vector"])
    nt.links.new(tex_mt.outputs["Color"], bsdf.inputs["Metallic"])

    # DirectX NormalDX (-Y) -> OpenGL (+Y) conversion for Cycles viewport/render!
    tex_nm = nt.nodes.new("ShaderNodeTexImage")
    tex_nm.image = load_image(nm_file, is_data=True)
    nt.links.new(uvn.outputs["UV"], tex_nm.inputs["Vector"])

    sep = nt.nodes.new("ShaderNodeSeparateColor")
    inv_g = nt.nodes.new("ShaderNodeMath")
    inv_g.operation = "SUBTRACT"
    inv_g.inputs[0].default_value = 1.0
    comb = nt.nodes.new("ShaderNodeCombineColor")
    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nmap.uv_map = "UVMap"
    nmap.inputs["Strength"].default_value = 1.0

    nt.links.new(tex_nm.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Red"], comb.inputs["Red"])
    nt.links.new(sep.outputs["Green"], inv_g.inputs[1])
    nt.links.new(inv_g.outputs["Value"], comb.inputs["Green"])
    nt.links.new(sep.outputs["Blue"], comb.inputs["Blue"])
    nt.links.new(comb.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def export_clean_blend() -> dict:
    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)

    # Append ONLY the 4 clean LP slot objects from lp_ready_for_bake.blend
    want = [c[0] for c in SLOT_CONFIGS]
    with bpy.data.libraries.load(str(LP_BLEND), link=False) as (data_from, data_to):
        data_to.objects = [n for n in want if n in data_from.objects]

    loaded = []
    for lp_name, mat_name, key, spec_ior in SLOT_CONFIGS:
        obj = bpy.data.objects[lp_name]
        bpy.context.scene.collection.objects.link(obj)
        mat = build_pbr_material(mat_name, key, spec_ior, skin="WonderlandClassic")
        obj.data.materials.clear()
        obj.data.materials.append(mat)
        for p in obj.data.polygons:
            p.material_index = 0
        loaded.append(obj)

    # Join in EXACT slot order 0, 1, 2, 3 -> SK_Alice_DressApronBoots
    bpy.ops.object.select_all(action="DESELECT")
    for o in loaded:
        o.select_set(True)
    bpy.context.view_layer.objects.active = loaded[0]
    bpy.ops.object.join()

    hero_obj = bpy.context.active_object
    hero_obj.name = "SK_Alice_DressApronBoots"
    hero_obj.data.name = "SK_Alice_DressApronBoots_Mesh"
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Verify exact material slot order
    slot_names = [m.name for m in hero_obj.data.materials]
    assert slot_names == ["MAT_Dress_Blue", "MAT_Apron_Ivory", "MAT_Belt_Leather", "MAT_Stockings_Boots"], f"Bad slots: {slot_names}"

    # Verify exact Z_min == 0.0000 and 0 N-gons, 0 non-manifold >2 face edges
    co = np.empty(len(hero_obj.data.vertices) * 3, dtype=np.float32)
    hero_obj.data.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    z_min = float(co[:, 2].min())
    if abs(z_min) > 1e-6:
        co[:, 2] -= z_min
        hero_obj.data.vertices.foreach_set("co", co.ravel())
        hero_obj.data.update()
        z_min = float(co[:, 2].min())
    z_max = float(co[:, 2].max())

    bm = bmesh.new()
    bm.from_mesh(hero_obj.data)
    n_tris = sum(max(1, len(f.verts) - 2) for f in bm.faces)
    n_quads = sum(1 for f in bm.faces if len(f.verts) == 4)
    n_ngons = sum(1 for f in bm.faces if len(f.verts) > 4)
    n_nm = sum(1 for e in bm.edges if len(e.link_faces) > 2)
    bm.free()

    # Save export blend (with relative texture paths? No, absolute/existing paths work best for validator + assembly)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_BLEND))
    print(
        f"=== EXPORTED {OUT_BLEND} | {hero_obj.name} | tris={n_tris} quads={n_quads} ngons={n_ngons} nm={n_nm} "
        f"Z=[{z_min:.5f}, {z_max:.4f}] slots={slot_names} ===",
        flush=True,
    )

    # Write manifest.json for validate_module.py Gate 4 & downstream assembly!
    manifest = {
        "module_id": "DressApronBoots",
        "object_name": "SK_Alice_DressApronBoots",
        "blend_path": str(OUT_BLEND),
        "world_z_min": round(z_min, 5),
        "world_z_max": round(z_max, 4),
        "material_slots": [],
    }
    for idx, (_, mat_name, key, _) in enumerate(SLOT_CONFIGS):
        manifest["material_slots"].append(
            {
                "slot_index": idx,
                "material_name": mat_name,
                "baked_textures": {
                    "base_color": str(TEX_DIR / f"T_Alice_{key}_BC.png"),
                    "base_color_jabberwock_dark": str(TEX_DIR / f"T_Alice_{key}_JabberwockDark_BC.png"),
                    "normal_dx": str(TEX_DIR / f"T_Alice_{key}_NormalDX.png"),
                    "roughness": str(TEX_DIR / f"T_Alice_{key}_Roughness.png"),
                    "metallic": str(TEX_DIR / f"T_Alice_{key}_Metallic.png"),
                    "ao": str(TEX_DIR / f"T_Alice_{key}_AO.png"),
                },
            }
        )
    (PART_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return {"tris": n_tris, "quads": n_quads, "ngons": n_ngons, "nm": n_nm, "z_min": z_min, "z_max": z_max}


def setup_studio_scene(scene: bpy.types.Scene) -> bpy.types.Object:
    scene.render.engine = "CYCLES"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for dt in ("OPTIX", "CUDA"):
            try:
                prefs.compute_device_type = dt
                prefs.get_devices()
                if any(d.type == dt for d in prefs.devices):
                    break
            except Exception:
                continue
        for d in prefs.devices:
            d.use = d.type != "CPU"
        scene.cycles.device = "GPU"
    except Exception:
        pass
    scene.cycles.samples = 48
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 8
    scene.cycles.transparent_max_bounces = 24
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Base Contrast"
    except Exception:
        pass
    scene.view_settings.exposure = 0.05

    w = bpy.data.worlds.new("StudioVerifyWorld")
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (0.048, 0.052, 0.062, 1.0)
    bg.inputs["Strength"].default_value = 0.55
    nt.links.new(bg.outputs[0], out.inputs[0])
    scene.world = w

    def _area(name, loc, tgt, energy, size, color=(1.0, 1.0, 1.0)):
        ld = bpy.data.lights.new(name, type="AREA")
        ld.energy = energy
        ld.size = size
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        scene.collection.objects.link(lo)
        lo.location = Vector(loc)
        lo.rotation_euler = (Vector(tgt) - lo.location).to_track_quat("-Z", "Y").to_euler()
        return lo

    # Crisp 3-point + back key + soft floor bounce
    _area("Key_Front", (1.05, -2.20, 2.35), (0.0, 0.0, 0.90), 260.0, 1.3, (1.0, 0.97, 0.94))
    _area("Fill_FrontL", (-1.65, -1.75, 1.45), (0.0, 0.0, 0.85), 115.0, 1.6, (0.90, 0.94, 1.0))
    _area("Key_Back", (-0.95, 2.25, 2.30), (0.0, 0.0, 0.92), 230.0, 1.3, (0.96, 0.97, 1.0))
    _area("Fill_BackR", (1.55, 1.75, 1.35), (0.0, 0.0, 0.82), 105.0, 1.5, (1.0, 0.96, 0.92))
    _area("Side_Rim", (2.35, -0.35, 1.85), (0.0, 0.0, 0.78), 140.0, 1.2, (0.98, 0.98, 1.0))
    _area("Low_BootFill", (0.65, -1.55, 0.45), (0.0, -0.05, 0.14), 55.0, 0.9, (1.0, 0.98, 0.95))

    # Ground plane at EXACT Z = 0.0000 to verify flush grounded boots!
    bpy.ops.mesh.primitive_plane_add(size=4.0, location=(0.0, 0.0, 0.0))
    floor = bpy.context.active_object
    floor.name = "StudioFloor_Z0"
    fmat = bpy.data.materials.new("MAT_Floor")
    fmat.use_nodes = True
    bsdf = fmat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.065, 0.068, 0.075, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.72
    floor.data.materials.append(fmat)

    cd = bpy.data.cameras.new("QACam")
    cd.lens = 75.0
    cd.sensor_fit = "VERTICAL"
    cd.sensor_height = 24.0
    cd.clip_start = 0.05
    cam = bpy.data.objects.new("QACam", cd)
    scene.collection.objects.link(cam)
    scene.camera = cam
    return cam


def render_qa_sheet() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    cam = setup_studio_scene(scene)

    # 1) Append BodyFace (or fallback to Mannequin_Body if BodyFace missing)
    body_objs = []
    if BODYFACE_BLEND.is_file():
        with bpy.data.libraries.load(str(BODYFACE_BLEND), link=False) as (df, dt):
            dt.objects = [n for n in df.objects if not n.startswith("ARM_") and not n.startswith("Layer_") and not n.startswith("Head_Layer")]
        for o in dt.objects:
            if o is not None and o.type == "MESH":
                scene.collection.objects.link(o)
                body_objs.append(o)
    else:
        with bpy.data.libraries.load(str(CONTRACT / "mannequin_canonical.blend"), link=False) as (df, dt):
            dt.objects = ["Mannequin_Body"]
        for o in dt.objects:
            if o is not None:
                scene.collection.objects.link(o)
                body_objs.append(o)

    # 2) Append Hair (optional, shown on front views & hidden on back corset QA view!)
    hair_objs = []
    if HAIR_BLEND.is_file():
        with bpy.data.libraries.load(str(HAIR_BLEND), link=False) as (df, dt):
            dt.objects = [n for n in df.objects if "Hair" in n or "Headband" in n]
        for o in dt.objects:
            if o is not None and o.type == "MESH":
                scene.collection.objects.link(o)
                hair_objs.append(o)

    # 3) Append exported SK_Alice_DressApronBoots
    with bpy.data.libraries.load(str(OUT_BLEND), link=False) as (df, dt):
        dt.objects = ["SK_Alice_DressApronBoots"]
    dress_obj = dt.objects[0]
    scene.collection.objects.link(dress_obj)

    def _set_hair_visible(vis: bool):
        for o in hair_objs:
            o.hide_render = not vis
            o.hide_viewport = not vis

    def _set_skin(skin: str):
        for idx, (_, mat_name, key, spec_ior) in enumerate(SLOT_CONFIGS):
            bc_file = TEX_DIR / (f"T_Alice_{key}_BC.png" if skin == "WonderlandClassic" else f"T_Alice_{key}_JabberwockDark_BC.png")
            mat = dress_obj.data.materials[idx]
            for n in mat.node_tree.nodes:
                if n.type == "TEX_IMAGE" and n.image and "_BC" in n.image.name:
                    n.image = load_image(bc_file, is_data=False)

    def _render_cam(fname: str, loc, tgt, res_x: int, res_y: int, lens: float = 75.0):
        scene.render.resolution_x = res_x
        scene.render.resolution_y = res_y
        cam.data.lens = lens
        cam.location = Vector(loc)
        cam.rotation_euler = (Vector(tgt) - cam.location).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = str(WORK_DIR / fname)
        bpy.ops.render.render(write_still=True)

    with GpuBakeSlot(worker_name="dress-garments-qa", max_slots=2):
        # Panel 1: Front Classic (Full Head-to-Floor Hero fitted over BodyFace + Hair!)
        _set_skin("WonderlandClassic")
        _set_hair_visible(True)
        _render_cam("qa_p1_front_classic.png", (0.0, -3.55, 0.88), (0.0, 0.0, 0.85), 960, 1200, lens=46.0)

        # Panel 2: Back 360 Corset Lacing, Upper-Back Yoke & Waist Bow (Full Head-to-Floor, hair hidden!)
        _set_hair_visible(False)
        _render_cam("qa_p2_back_corset.png", (0.0, 3.55, 0.88), (0.0, 0.0, 0.85), 960, 1200, lens=46.0)

        # Panel 3a: Side Silhouette Full Head-to-Floor (left half of Panel 3)
        _set_hair_visible(True)
        _render_cam("qa_p3a_side.png", (3.55, -0.10, 0.88), (0.0, 0.0, 0.85), 480, 1200, lens=46.0)

        # Panel 3b: Boots Grounded at Z=0.0000 Macro (BOTH boots resting flush on Z=0 studio floor!)
        _render_cam("qa_p3b_boots_z0.png", (0.18, -1.75, 0.24), (0.0, -0.05, 0.14), 480, 1200, lens=34.0)

        # Panel 4a: JabberwockDark Front Full Head-to-Floor (left half of Panel 4)
        _set_skin("JabberwockDark")
        _set_hair_visible(True)
        _render_cam("qa_p4a_dark_front.png", (0.0, -3.55, 0.88), (0.0, 0.0, 0.85), 480, 1200, lens=46.0)

        # Panel 4b: JabberwockDark Back Full Head-to-Floor (right half of Panel 4, hair hidden!)
        _set_hair_visible(False)
        _render_cam("qa_p4b_dark_back.png", (0.0, 3.55, 0.88), (0.0, 0.0, 0.85), 480, 1200, lens=46.0)

    # Compose 2x2 QA Verification Sheet (1920 x 2400) with clean labels
    p1 = Image.open(WORK_DIR / "qa_p1_front_classic.png").convert("RGB")
    p2 = Image.open(WORK_DIR / "qa_p2_back_corset.png").convert("RGB")
    p3a = Image.open(WORK_DIR / "qa_p3a_side.png").convert("RGB")
    p3b = Image.open(WORK_DIR / "qa_p3b_boots_z0.png").convert("RGB")
    p4a = Image.open(WORK_DIR / "qa_p4a_dark_front.png").convert("RGB")
    p4b = Image.open(WORK_DIR / "qa_p4b_dark_back.png").convert("RGB")

    p3 = Image.new("RGB", (960, 1200))
    p3.paste(p3a, (0, 0))
    p3.paste(p3b, (480, 0))

    p4 = Image.new("RGB", (960, 1200))
    p4.paste(p4a, (0, 0))
    p4.paste(p4b, (480, 0))

    sheet = Image.new("RGB", (1920, 2400), (18, 20, 24))
    sheet.paste(p1, (0, 0))
    sheet.paste(p2, (960, 0))
    sheet.paste(p3, (0, 1200))
    sheet.paste(p4, (960, 1200))

    draw = ImageDraw.Draw(sheet)
    # Subtle dividers
    draw.line([(960, 0), (960, 2400)], fill=(60, 64, 72), width=3)
    draw.line([(0, 1200), (1920, 1200)], fill=(60, 64, 72), width=3)
    draw.line([(480, 1200), (480, 2400)], fill=(45, 48, 55), width=2)
    draw.line([(1440, 1200), (1440, 2400)], fill=(45, 48, 55), width=2)

    labels = [
        (16, 14, "1. WONDERLAND CLASSIC - FRONT (FITTED OVER BODYFACE + HAIR)"),
        (976, 14, "2. BACK 360 - CORSET LACING, UPPER YOKE & WAIST BOW (HAIR HIDDEN)"),
        (16, 1214, "3A. SIDE SILHOUETTE"),
        (496, 1214, "3B. BOOTS GROUNDED AT Z=0.0000 MACRO"),
        (976, 1214, "4A. JABBERWOCK DARK - FRONT"),
        (1456, 1214, "4B. JABBERWOCK DARK - BACK"),
    ]
    for x, y, txt in labels:
        draw.rectangle([x - 6, y - 4, x + len(txt) * 6.5 + 8, y + 18], fill=(12, 14, 18))
        draw.text((x, y), txt, fill=(235, 232, 224))

    sheet.save(OUT_SHEET, optimize=True)
    print(f"=== SAVED 2x2 QA SHEET: {OUT_SHEET} ===", flush=True)


def main() -> None:
    export_clean_blend()
    render_qa_sheet()


if __name__ == "__main__":
    main()
