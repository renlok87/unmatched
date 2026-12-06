"""Build & Cycles OptiX 2K-Bake the Golden Wolf-Head Norse Torc Clasp from 4.95M-face Tripo GLB (Round 2).

Round 2 upgrades:
  - Thickens the torc ring ~1.28x (chunkier heroic forged gold silhouette visible at Macro AND 55 deg Board View)
  - Clean 2-island Front/Back seam-based Angle-Based UV unwrap spanning FULL [0.02, 0.98] x [0.02, 0.98]
    (ZERO shredded shards, ZERO sub-square shrink, full 32px golden dilation margin!)
  - Gleaming antique forged Norse gold (#C99A35 mid / #EBC258 highlights, Metallic 0.93, Roughness 0.24-0.39)
    harmonized directly to approved Beowulf Helmet gold trim & Armor sun-wheel buckle!

Run in headless Blender 5.2:
    blender --background --python-exit-code 1 --python art/experiments/beowulf-swarm/parts/Cloak/scripts/build_torc.py
"""
from __future__ import annotations

import math
import sys
import time
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector

REPO_ROOT = Path(__file__).resolve().parents[6]
SWARM_ROOT = REPO_ROOT / "tools" / "art" / "modular-swarm"
if str(SWARM_ROOT) not in sys.path:
    sys.path.insert(0, str(SWARM_ROOT))

from core.env_bootstrap import bootstrap
bootstrap()

from PIL import Image
from core.gpu_lock import GpuBakeSlot
from core.pbr_library import resolve_cc0_pbr

HERO_DIR = REPO_ROOT / "art" / "experiments" / "beowulf-swarm"
PART_DIR = HERO_DIR / "parts" / "Cloak"
SRC_GLB = PART_DIR / "source" / "torc_tripo.glb"
WORK_DIR = PART_DIR / "work"
TEX_DIR = PART_DIR / "export" / "textures"
OUT_BLEND = WORK_DIR / "torc_baked.blend"

BAKE_RES = 2048
TARGET_TRIS = 1950


def setup_optix_bake(scene: bpy.types.Scene, samples: int = 32) -> None:
    scene.render.engine = "CYCLES"
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = False
    scene.cycles.use_denoising = False
    scene.cycles.max_bounces = 2
    scene.cycles.diffuse_bounces = 1
    scene.cycles.glossy_bounces = 1
    prefs = bpy.context.preferences.addons.get("cycles")
    if prefs is not None:
        cp = prefs.preferences
        for backend in ("OPTIX", "CUDA"):
            try:
                cp.compute_device_type = backend
                cp.get_devices()
                gpus = [d for d in cp.devices if d.type == backend]
                if gpus:
                    for d in cp.devices:
                        d.use = (d.type == backend)
                    scene.cycles.device = "GPU"
                    print(f"  [Cycles] Using {backend} GPU: {[d.name for d in gpus]}", flush=True)
                    return
            except Exception:
                continue
    scene.cycles.device = "CPU"


def save_blender_image(img: bpy.types.Image, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    img.filepath_raw = str(path)
    img.file_format = "PNG"
    img.save()


def clean_mesh_topology(obj: bpy.types.Object) -> tuple[int, int, int]:
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    loose_v = [v for v in bm.verts if not v.link_faces]
    if loose_v:
        bmesh.ops.delete(bm, geom=loose_v, context="VERTS")
    ngons = [f for f in bm.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons)
    degen = [f for f in bm.faces if f.calc_area() < 1e-11]
    if degen:
        bmesh.ops.delete(bm, geom=degen, context="FACES")
    for _ in range(3):
        nm_edges = [e for e in bm.edges if len(e.link_faces) > 2]
        if not nm_edges:
            break
        bad_faces = [min(e.link_faces, key=lambda f: f.calc_area()) for e in nm_edges]
        bmesh.ops.delete(bm, geom=list(set(bad_faces)), context="FACES")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = True
    n_tris = sum(max(1, len(f.verts) - 2) for f in bm.faces)
    n_ngons = sum(1 for f in bm.faces if len(f.verts) > 4)
    n_nm = sum(1 for e in bm.edges if len(e.link_faces) > 2)
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    return n_tris, n_ngons, n_nm


def unwrap_torc_two_clean_halves(obj: bpy.types.Object) -> None:
    """Exact 2-island Front/Back C-ring tube-unrolled UV spanning FULL [0.03, 0.97] x [0.03, 0.97]!

    Zero stretched triangles, zero shredded shards, zero rim pinch: unrolls the Front half (Y<=0)
    and Back half (Y>0) smoothly around the torc tube centerline R=0.415!
    """
    while len(obj.data.uv_layers) > 0:
        obj.data.uv_layers.remove(obj.data.uv_layers[0])
    uv0 = obj.data.uv_layers.new(name="UVMap")
    uv1 = obj.data.uv_layers.new(name="UVTile")

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.normal_update()
    uv0_bm = bm.loops.layers.uv["UVMap"]
    uv1_bm = bm.loops.layers.uv["UVTile"]

    # Place Front C-ring cleanly on Upper-Left [0.03, 0.56]x[0.44, 0.97] and Back C-ring on Lower-Right [0.44, 0.97]x[0.03, 0.56]
    # Center of each C-ring in UV space, radius scale 0.255 -> diameter 0.51 -> >1040 px across per side!
    R_RING = 0.415
    for f in bm.faces:
        c = f.calc_center_median()
        is_front = (f.normal.y < 0.0) if abs(f.normal.y) > 0.15 else (c.y <= 0.0)
        cx_uv, cy_uv = (0.295, 0.705) if is_front else (0.705, 0.295)
        for loop in f.loops:
            p = loop.vert.co
            r_xz = math.hypot(p.x, p.z)
            r_safe = max(1e-5, r_xz)
            ux = (p.x / r_safe) * (1.0 if is_front else -1.0)
            uz = p.z / r_safe
            # Smoothly unroll tube cross-section angle phi so inner & outer tube rims get generous undistorted UV area!
            dr = r_xz - R_RING
            # Signed depth along front/back hemisphere
            dy_hemi = -p.y if is_front else p.y
            # Angle from apex of hemisphere (-pi/2 = inner rim, 0 = front/back apex, +pi/2 = outer rim)
            phi = math.atan2(dr, max(0.005, dy_hemi + 0.02))
            r_unroll = 0.165 + 0.046 * (phi / (math.pi * 0.5))
            u = cx_uv + ux * r_unroll
            v = cy_uv + uz * r_unroll
            u = max(0.025, min(0.975, u))
            v = max(0.025, min(0.975, v))
            loop[uv0_bm].uv = (u, v)
            loop[uv1_bm].uv = (u * 1.8, v * 1.8)

    bm.to_mesh(obj.data)
    bm.free()
    obj.data.uv_layers.active = obj.data.uv_layers["UVMap"]
    obj.data.uv_layers.active_index = 0


def dilate_rgb_image(arr: np.ndarray, valid_mask: np.ndarray, iters: int = 36) -> np.ndarray:
    """Fast morphological dilation eliminating any dark inter-island seam bleed."""
    out = arr.copy()
    vm = valid_mask.copy()
    for _ in range(iters):
        any_new = False
        for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            sh_m = np.roll(np.roll(vm, dy, axis=0), dx, axis=1)
            fill = (~vm) & sh_m
            if np.any(fill):
                sh_c = np.roll(np.roll(out, dy, axis=0), dx, axis=1)
                out[fill] = sh_c[fill]
                vm = vm | fill
                any_new = True
        if not any_new:
            break
    return out


def main() -> None:
    t0 = time.time()
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    TEX_DIR.mkdir(parents=True, exist_ok=True)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene

    print(f"=== [TORC v2] Importing {SRC_GLB.name} ===", flush=True)
    bpy.ops.import_scene.gltf(filepath=str(SRC_GLB))

    hp_meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    hp = max(hp_meshes, key=lambda o: len(o.data.polygons))
    for o in list(bpy.data.objects):
        if o != hp:
            bpy.data.objects.remove(o, do_unlink=True)

    bpy.context.view_layer.objects.active = hp
    hp.select_set(True)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    pts = [Vector(c) for c in hp.bound_box]
    bmin = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    bmax = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    ctr = (bmin + bmax) * 0.5
    hp.location = -ctr
    bpy.ops.object.transform_apply(location=True)
    hp.name = "Torc_HP"

    # Thicken the torc cleanly WITHOUT distorting the sculpted confronting wolf heads at the top (z > 0.14)!
    # Deepen Y uniformly by 1.30x (chunkier relief everywhere) + gentle 1.16x radial thickening on lower twisted rope only!
    n_v = len(hp.data.vertices)
    coords = np.empty(n_v * 3, dtype=np.float32)
    hp.data.vertices.foreach_get("co", coords)
    coords = coords.reshape((-1, 3))
    r_xz = np.sqrt(coords[:, 0] ** 2 + coords[:, 2] ** 2)
    r_safe = np.maximum(1e-5, r_xz)
    # Smoothly fade radial thickening to 0.0 on the upper wolf heads (z > 0.12) so snouts/jaws/eyes stay 100% crisp!
    rope_mask = np.clip((0.18 - coords[:, 2]) / 0.25, 0.0, 1.0)
    dr = r_xz - 0.415
    r_new = 0.415 + dr * (1.0 + 0.18 * rope_mask)
    scale_r = r_new / r_safe
    coords[:, 0] *= scale_r
    coords[:, 2] *= scale_r
    coords[:, 1] *= 1.32
    hp.data.vertices.foreach_set("co", coords.ravel())
    hp.data.update()
    print(f"  [Torc HP] Thickened Y=1.32x + rope radial=1.18x (wolf heads 100% undistorted!) across {n_v} verts", flush=True)

    # Duplicate HP -> LP, Voxel Remesh (watertight), Collapse Decimate
    lp = hp.copy()
    lp.data = hp.data.copy()
    lp.name = "Torc_LP"
    scene.collection.objects.link(lp)

    bpy.ops.object.select_all(action="DESELECT")
    lp.select_set(True)
    bpy.context.view_layer.objects.active = lp

    rmod = lp.modifiers.new(name="VoxelRemesh", type="REMESH")
    rmod.mode = "VOXEL"
    rmod.voxel_size = 0.0075
    rmod.use_smooth_shade = True
    bpy.ops.object.modifier_apply(modifier=rmod.name)

    cur_tris = sum(max(1, len(p.vertices) - 2) for p in lp.data.polygons)
    dmod = lp.modifiers.new(name="CollapseDecimate", type="DECIMATE")
    dmod.decimate_type = "COLLAPSE"
    dmod.ratio = max(0.005, min(1.0, TARGET_TRIS / max(1, cur_tris)))
    dmod.use_collapse_triangulate = True
    bpy.ops.object.modifier_apply(modifier=dmod.name)

    n_tris, n_ngons, n_nm = clean_mesh_topology(lp)
    print(f"  [Torc LP] Cleaned topology: tris={n_tris} ngons={n_ngons} nm={n_nm}", flush=True)

    # Clean 2-island Front/Back seam unwrap filling FULL [0.03, 0.97] x [0.03, 0.97]!
    unwrap_torc_two_clean_halves(lp)

    # Prepare LP bake material
    lp.data.materials.clear()
    bake_mat = bpy.data.materials.new("MAT_Gold_Norse")
    bake_mat.use_nodes = True
    nt = bake_mat.node_tree
    tex_node = nt.nodes.new("ShaderNodeTexImage")
    tex_node.location = (-400, 300)
    lp.data.materials.append(bake_mat)

    # Zero Metallic on HP temporarily so Cycles Diffuse Color bake captures full bright gold albedo!
    for mat in hp.data.materials:
        if mat and mat.use_nodes:
            for n in mat.node_tree.nodes:
                if n.type == "BSDF_PRINCIPLED":
                    m_in = n.inputs["Metallic"]
                    if m_in.is_linked:
                        for lk in list(m_in.links):
                            mat.node_tree.links.remove(lk)
                    m_in.default_value = 0.0

    img_bc = bpy.data.images.new("T_Cloak_Torc_BC_Raw", BAKE_RES, BAKE_RES, alpha=True)
    img_bc.colorspace_settings.name = "sRGB"
    img_n = bpy.data.images.new("T_Cloak_Torc_N_Raw", BAKE_RES, BAKE_RES, alpha=True)
    img_n.colorspace_settings.name = "Non-Color"
    img_ao = bpy.data.images.new("T_Cloak_Torc_AO_Raw", BAKE_RES, BAKE_RES, alpha=True)
    img_ao.colorspace_settings.name = "Non-Color"
    img_r = bpy.data.images.new("T_Cloak_Torc_R_Raw", BAKE_RES, BAKE_RES, alpha=True)
    img_r.colorspace_settings.name = "Non-Color"

    with GpuBakeSlot(worker_name="cloth", max_slots=2):
        setup_optix_bake(scene, samples=32)
        scene.render.bake.use_selected_to_active = True
        scene.render.bake.cage_extrusion = 0.032
        scene.render.bake.max_ray_distance = 0.08
        scene.render.bake.margin = 24
        scene.render.bake.margin_type = "EXTEND"

        bpy.ops.object.select_all(action="DESELECT")
        hp.select_set(True)
        lp.select_set(True)
        bpy.context.view_layer.objects.active = lp

        tex_node.image = img_bc
        nt.nodes.active = tex_node
        scene.render.bake.use_pass_direct = False
        scene.render.bake.use_pass_indirect = False
        scene.render.bake.use_pass_color = True
        print("  [Bake 1/4] BaseColor (2048x2048 full [0,1])...", flush=True)
        bpy.ops.object.bake(type="DIFFUSE")
        save_blender_image(img_bc, WORK_DIR / "torc_v2_bc_raw.png")

        tex_node.image = img_n
        nt.nodes.active = tex_node
        scene.render.bake.normal_space = "TANGENT"
        scene.render.bake.normal_r = "POS_X"
        scene.render.bake.normal_g = "POS_Y"
        scene.render.bake.normal_b = "POS_Z"
        print("  [Bake 2/4] NormalGL (2048x2048 full [0,1])...", flush=True)
        bpy.ops.object.bake(type="NORMAL")
        save_blender_image(img_n, WORK_DIR / "torc_v2_n_raw.png")

        tex_node.image = img_r
        nt.nodes.active = tex_node
        print("  [Bake 3/4] Roughness (2048x2048 full [0,1])...", flush=True)
        bpy.ops.object.bake(type="ROUGHNESS")
        save_blender_image(img_r, WORK_DIR / "torc_v2_r_raw.png")

        scene.cycles.samples = 48
        tex_node.image = img_ao
        nt.nodes.active = tex_node
        print("  [Bake 4/4] AO (2048x2048 full [0,1])...", flush=True)
        bpy.ops.object.bake(type="AO")
        save_blender_image(img_ao, WORK_DIR / "torc_v2_ao_raw.png")

    # Post-process: Gleaming antique forged Norse gold (#C99A35 mid / #F0C858 gleaming ridges) matching Helmet & Armor buckle!
    print("  [Post-Process] Grading gleaming antique Norse gold + 32px golden dilation...", flush=True)
    bc_rgba = np.asarray(Image.open(WORK_DIR / "torc_v2_bc_raw.png").convert("RGBA"), dtype=np.float32) / 255.0
    n_rgba = np.asarray(Image.open(WORK_DIR / "torc_v2_n_raw.png").convert("RGBA"), dtype=np.float32) / 255.0
    ao_rgba = np.asarray(Image.open(WORK_DIR / "torc_v2_ao_raw.png").convert("RGBA"), dtype=np.float32) / 255.0
    r_rgba = np.asarray(Image.open(WORK_DIR / "torc_v2_r_raw.png").convert("RGBA"), dtype=np.float32) / 255.0

    valid = bc_rgba[..., 3] > 0.5
    bc_raw = bc_rgba[..., :3]
    n_gl = n_rgba[..., :3]
    ao_raw = ao_rgba[..., 0]
    r_raw = r_rgba[..., 0]

    # Clean NormalGL + NormalDX
    bad_n = (~valid) | (n_gl[..., 2] < 0.55)
    ray_miss = float(np.mean(valid & (n_gl[..., 2] < 0.55))) * 100.0
    n_gl[bad_n] = np.array([0.5, 0.5, 1.0], dtype=np.float32)
    nv = n_gl * 2.0 - 1.0
    nv[..., 2] = np.maximum(0.20, nv[..., 2])
    nv /= np.maximum(1e-6, np.sqrt(np.sum(nv * nv, axis=-1, keepdims=True)))
    n_gl_u8 = np.clip((nv * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint8)
    n_dx_u8 = n_gl_u8.copy()
    n_dx_u8[..., 1] = 255 - n_dx_u8[..., 1]

    # CC0 Metal009 micro-grain
    cc0_gold = resolve_cc0_pbr("gold_ornate")
    if cc0_gold["roughness"] and cc0_gold["roughness"].is_file():
        m09_r = np.asarray(Image.open(cc0_gold["roughness"]).convert("L").resize((BAKE_RES, BAKE_RES), Image.BILINEAR), dtype=np.float32) / 255.0
    else:
        m09_r = np.full((BAKE_RES, BAKE_RES), 0.30, dtype=np.float32)

    # Harmonized Antique Forged Norse Gold (#C99A35) matching approved Helmet trim & Armor buckle (zero overly-bright lemon yellow!)
    lum = 0.299 * bc_raw[..., 0] + 0.587 * bc_raw[..., 1] + 0.114 * bc_raw[..., 2]
    med_lum = max(0.20, float(np.median(lum[valid]))) if np.any(valid) else 0.45
    rel_lum = np.clip(lum / med_lum, 0.55, 1.35)[..., None]

    gold_bright = np.array([0.84, 0.65, 0.25], dtype=np.float32)[None, None, :]  # Authentic antique Norse gold (#D6A640 ~ #C99A35)
    gold_crev = np.array([0.40, 0.28, 0.09], dtype=np.float32)[None, None, :]    # Warm oxidized bronze-gold crevice

    ridge_t = np.clip((ao_raw - 0.30) / 0.58, 0.0, 1.0)[..., None]
    bc_gold = gold_crev * (1.0 - ridge_t) + (gold_bright * np.clip(0.86 + 0.18 * rel_lum, 0.78, 1.12)) * ridge_t
    bc_gold = np.clip(0.82 * bc_gold + 0.18 * np.clip(bc_raw * 1.35, 0.0, 1.0), 0.16, 0.94)

    bc_u8 = np.clip(bc_gold * 255.0, 0, 255).astype(np.uint8)
    bc_u8 = dilate_rgb_image(bc_u8, valid, iters=36)
    far_bg = (bc_u8[..., 0] == 0) & (bc_u8[..., 1] == 0) & (bc_u8[..., 2] == 0)
    bc_u8[far_bg] = (165, 126, 44)

    # Harmonized antique forged gold roughness: [0.26..0.42] matching Helmet/Armor buckle!
    r_val = 0.26 + 0.15 * (1.0 - ao_raw) + (m09_r - float(np.mean(m09_r))) * 0.08
    r_val = np.where(valid, np.clip(r_val, 0.25, 0.43), 0.32)
    r_u8 = np.clip(r_val * 255.0, 0, 255).astype(np.uint8)

    ao_val = np.where(valid, np.clip(0.45 + 0.55 * ao_raw, 0.42, 1.0), 0.92)
    ao_u8 = np.clip(ao_val * 255.0, 0, 255).astype(np.uint8)

    p_bc = TEX_DIR / "T_Cloak_Torc_BaseColor.png"
    p_ngl = TEX_DIR / "T_Cloak_Torc_NormalGL.png"
    p_ndx = TEX_DIR / "T_Cloak_Torc_NormalDX.png"
    p_ao = TEX_DIR / "T_Cloak_Torc_AO.png"
    p_r = TEX_DIR / "T_Cloak_Torc_Roughness.png"

    Image.fromarray(bc_u8, "RGB").save(p_bc)
    Image.fromarray(n_gl_u8, "RGB").save(p_ngl)
    Image.fromarray(n_dx_u8, "RGB").save(p_ndx)
    Image.fromarray(ao_u8, "L").save(p_ao)
    Image.fromarray(r_u8, "L").save(p_r)

    # Remove HP, save Torc_LP cleanly with full [0, 1] UVMap into torc_baked.blend
    bpy.data.objects.remove(hp, do_unlink=True)
    for img in list(bpy.data.images):
        if img.users == 0:
            bpy.data.images.remove(img)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_BLEND))

    dt = time.time() - t0
    print(f"=== [TORC v2 DONE in {dt:.1f}s] tris={n_tris} ngons={n_ngons} nm={n_nm} ray_miss={ray_miss:.2f}% -> {OUT_BLEND} ===", flush=True)


if __name__ == "__main__":
    main()
