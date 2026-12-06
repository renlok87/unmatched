"""V2 AAA MetaHuman BodyFace Builder for Unmatched Hero Beowulf (worker: body-anatomy).

Inputs (strictly read-only):
  - contract/mannequin_canonical.blend (Mannequin_Body 27,146t [Slot 0: MAT_Head_Skin 11,950t,
    Slot 1: MAT_Body_Skin 15,196t], ARM_Hero_Master 69 bones, Mannequin_Eye_L/R, EyeShell,
    EyeEdge, Eyelashes)
  - contract/metahuman_export/MetaHuman_Beowulf_HP.blend (252K sculpted Beowulf_MetaHuman_HP)
  - contract/metahuman_export/textures/{MH_SkinMicroNormal, MH_SkinMicroCavity, MH_EyeSclera_D,
    MH_Iris_A_M, MH_Shared_Eye_AO}.tga
  - contract/landmarks.json, contract/lookdev_bible.json, contract/contract_hashes.json
  - parts/BodyFace/source/neutral_face_front.png

Outputs (strictly inside parts/BodyFace/):
  - parts/BodyFace/export/BodyFace.blend (SK_BodyFace, SK_Eye_L, SK_Eye_R, SK_EyeShell,
    SK_EyeEdge, SK_Eyelashes, ARM_Hero_Master — all textures packed!)
  - parts/BodyFace/textures/ (4K Head & Body BC/NormalDX/Roughness/AO, 2K Eye BC, 1K Eyelashes RGBA)
  - parts/BodyFace/manifest.json (module_manifest.schema.json v1.0.0)
  - parts/BodyFace/renders/v2_face_arms_macro.png (dual face+eyes+lashes & muscular arms macro)

Run inside headless Blender 5.2:
  "C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" --background --python-exit-code 1 \
      --python art/experiments/beowulf-swarm/parts/BodyFace/scripts/build_bodyface_v2.py
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path
from typing import Dict, List, Tuple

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
from scipy.ndimage import distance_transform_edt, gaussian_filter, map_coordinates  # noqa: E402

from core.gpu_lock import GpuBakeSlot  # noqa: E402

WORKER = "body-anatomy"
CONTRACT = HERO_DIR / "contract"
MH_EXPORT = CONTRACT / "metahuman_export"
MH_TEX = MH_EXPORT / "textures"
EXPORT_DIR = PART_DIR / "export"
TEX_DIR = PART_DIR / "textures"
RENDERS_DIR = PART_DIR / "renders"
WORK_DIR = PART_DIR / "work"

# Measured on neutral_face_front.png (2048x2048) & v2_face_ortho_grid.png (MetaHuman head)
PORTRAIT_CAL = {
    "eye_r_px": [817.0, 867.0],
    "eye_l_px": [1225.0, 870.0],
    "nose_tip_v": 1110.0,
    "mouth_v": 1297.0,
    "chin_v": 1485.0,
    "menton_v": 1615.0,
    "fissure_half_px": [72.0, 22.0],
}
MESH_MENTON_Z = 1.670


def hex_srgb(h: str) -> np.ndarray:
    h = h.lstrip("#")
    return np.array([int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4)], dtype=np.float32)


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def srgb_to_lab(rgb: np.ndarray) -> np.ndarray:
    c = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
    m = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])
    xyz = c @ m.T / np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16.0 / 116.0)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def save_png(arr: np.ndarray, path: Path, mode: str = "RGB") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.clip(arr * 255.0 + 0.5, 0, 255).astype(np.uint8), mode=mode).save(path)


def pad_voronoi(arr: np.ndarray, valid: np.ndarray) -> np.ndarray:
    if valid.all() or not valid.any():
        return arr
    _, idx = distance_transform_edt(~valid, return_indices=True)
    return arr[idx[0], idx[1]]


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rel_repo(path: Path) -> str:
    return str(path.resolve().relative_to(REPO)).replace("\\", "/")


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
        print("  [GPU]", prefs.compute_device_type, [d.name for d in prefs.devices if d.use], flush=True)
    except Exception as exc:
        print("  [GPU] fallback CPU:", exc, flush=True)


def hash3(ix, iy, iz, seed=0):
    h = (ix * 73856093) ^ (iy * 19349663) ^ (iz * 83492791) ^ (seed * 2654435761)
    h = (h ^ (h >> 13)) * 1274126177
    return ((h ^ (h >> 16)) & 0xFFFF).astype(np.float32) / 65535.0


def value_noise(p: np.ndarray, freq: float, seed: int) -> np.ndarray:
    q = p * freq
    i = np.floor(q).astype(np.int64)
    f = q - i
    f = f * f * (3.0 - 2.0 * f)
    acc = 0.0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                w = (
                    (f[..., 0] if dx else 1.0 - f[..., 0])
                    * (f[..., 1] if dy else 1.0 - f[..., 1])
                    * (f[..., 2] if dz else 1.0 - f[..., 2])
                )
                acc = acc + w * hash3(i[..., 0] + dx, i[..., 1] + dy, i[..., 2] + dz, seed)
    return acc


def tile_image_to_res(arr: np.ndarray, target_res: int, tiles: int) -> np.ndarray:
    """Resize a tileable square texture so `tiles x tiles` copies cover `target_res x target_res`."""
    tile_px = max(32, int(round(target_res / tiles)))
    im = Image.fromarray(np.clip(arr * 255.0 + 0.5, 0, 255).astype(np.uint8))
    im_s = im.resize((tile_px, tile_px), Image.LANCZOS)
    a_s = np.asarray(im_s, dtype=np.float32) / 255.0
    reps = int(math.ceil(target_res / tile_px)) + 1
    if a_s.ndim == 3:
        tiled = np.tile(a_s, (reps, reps, 1))[:target_res, :target_res, :]
    else:
        tiled = np.tile(a_s, (reps, reps))[:target_res, :target_res]
    return tiled


def rnm_blend_dx(base_dx: np.ndarray, micro_dx: np.ndarray, micro_strength: float = 0.36) -> np.ndarray:
    """Reoriented Normal Mapping (RNM) in DirectX tangent space (-G), guaranteeing valid +Z everywhere."""
    nb = base_dx * 2.0 - 1.0
    nb_len = np.maximum(np.linalg.norm(nb, axis=-1, keepdims=True), 1e-6)
    nb = nb / nb_len
    nb[..., 2] = np.maximum(nb[..., 2], 0.08)
    nb = nb / np.maximum(np.linalg.norm(nb, axis=-1, keepdims=True), 1e-6)

    nm = micro_dx * 2.0 - 1.0
    nm[..., 0] *= micro_strength
    nm[..., 1] *= micro_strength
    nm[..., 2] = np.maximum(nm[..., 2], 0.15)
    nm = nm / np.maximum(np.linalg.norm(nm, axis=-1, keepdims=True), 1e-6)

    t = np.stack([nb[..., 0], nb[..., 1], nb[..., 2] + 1.0], axis=-1)
    u = np.stack([-nm[..., 0], -nm[..., 1], nm[..., 2]], axis=-1)
    dot = np.sum(t * u, axis=-1, keepdims=True)
    r = t * (dot / np.maximum(t[..., 2:3], 1e-4)) - u
    r[..., 2] = np.maximum(r[..., 2], 0.05)
    r = r / np.maximum(np.linalg.norm(r, axis=-1, keepdims=True), 1e-6)
    return np.clip(r * 0.5 + 0.5, 0.0, 1.0)


# ---------------------------------------------------------------------------------------------
# Isolated Per-Slot 4K Cycles OptiX Baking (Head Slot 0 & Body Slot 1 from 252K HP!)
# ---------------------------------------------------------------------------------------------
def _extract_slot_mesh(src_obj: bpy.types.Object, slot_idx: int, name: str) -> bpy.types.Object:
    """Extract only polygons with material_index == slot_idx into an isolated temp mesh object."""
    bm = bmesh.new()
    bm.from_mesh(src_obj.data)
    bm.transform(src_obj.matrix_world)
    del_faces = [f for f in bm.faces if f.material_index != slot_idx]
    bmesh.ops.delete(bm, geom=del_faces, context="FACES")
    loose_v = [v for v in bm.verts if not v.link_faces]
    if loose_v:
        bmesh.ops.delete(bm, geom=loose_v, context="VERTS")
    for f in bm.faces:
        f.material_index = 0
        f.smooth = True
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if "UVMap" in me.uv_layers:
        me.uv_layers.active = me.uv_layers["UVMap"]
        for u in me.uv_layers:
            u.active_render = u.name == "UVMap"
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def bake_slot_4k_passes(
    scene: bpy.types.Scene,
    lp_full: bpy.types.Object,
    hp_full: bpy.types.Object,
    slot_idx: int,
    slot_tag: str,
    res: int,
    cache_key: str,
    force_rebake: bool = False,
) -> Dict[str, np.ndarray]:
    """Bake 4K MASK, POS, NRM, HP->LP NORMAL (DirectX -G), and HP->LP AO for a single UDIM slot."""
    cache_path = WORK_DIR / f"v2_bake_{slot_tag}_{res}_{cache_key}.npz"
    if cache_path.is_file() and not force_rebake:
        print(f"  [Bake:{slot_tag}] Reusing 4K bake cache: {cache_path.name}", flush=True)
        d = np.load(cache_path)
        return {k: d[k] for k in ("mask", "pos", "nrm", "normal_dx", "ao")}

    lp_obj = _extract_slot_mesh(lp_full, slot_idx, f"_tmp_lp_{slot_tag}")
    hp_obj = _extract_slot_mesh(hp_full, slot_idx, f"_tmp_hp_{slot_tag}")

    if scene.world is None:
        scene.world = bpy.data.worlds.new("_V2BakeWorld")
    scene.world.light_settings.distance = 0.055 if slot_idx == 0 else 0.085
    scene.cycles.use_denoising = False
    scene.render.bake.use_clear = True

    def _run_bake(mode: str, samples: int, selected_to_active: bool = False, margin: int = 0) -> np.ndarray:
        img = bpy.data.images.new(f"_v2_{slot_tag}_{mode}", width=res, height=res, alpha=True, float_buffer=True)
        img.colorspace_settings.name = "Non-Color"
        mat = bpy.data.materials.new(f"_v2_mat_{slot_tag}_{mode}")
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()
        out_n = nt.nodes.new("ShaderNodeOutputMaterial")
        tex_n = nt.nodes.new("ShaderNodeTexImage")
        tex_n.image = img
        nt.nodes.active = tex_n

        if mode in ("NORMAL", "AO"):
            bsdf = nt.nodes.new("ShaderNodeBsdfDiffuse")
            nt.links.new(bsdf.outputs[0], out_n.inputs["Surface"])
            btype = mode
        else:
            em = nt.nodes.new("ShaderNodeEmission")
            nt.links.new(em.outputs[0], out_n.inputs["Surface"])
            btype = "EMIT"
            if mode in ("POS", "NRM"):
                geo = nt.nodes.new("ShaderNodeNewGeometry")
                nt.links.new(geo.outputs["Position" if mode == "POS" else "Normal"], em.inputs["Color"])
            else:
                em.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)

        lp_obj.data.materials.clear()
        lp_obj.data.materials.append(mat)
        scene.cycles.samples = samples
        scene.render.bake.margin = margin
        scene.render.bake.use_selected_to_active = selected_to_active
        if selected_to_active:
            scene.render.bake.cage_extrusion = 0.012 if slot_idx == 0 else 0.018
            scene.render.bake.max_ray_distance = 0.030 if slot_idx == 0 else 0.045
            scene.render.bake.normal_space = "TANGENT"
            # DirectX tangent normal (-Y) directly from Cycles!
            scene.render.bake.normal_r = "POS_X"
            scene.render.bake.normal_g = "NEG_Y"
            scene.render.bake.normal_b = "POS_Z"

        bpy.ops.object.select_all(action="DESELECT")
        if selected_to_active:
            hp_obj.hide_render = False
            hp_obj.hide_viewport = False
            hp_obj.select_set(True)
        lp_obj.select_set(True)
        bpy.context.view_layer.objects.active = lp_obj
        bpy.ops.object.bake(type=btype)

        buf = np.empty(res * res * 4, dtype=np.float32)
        img.pixels.foreach_get(buf)
        arr = buf.reshape((res, res, 4))[::-1].copy()
        bpy.data.images.remove(img)
        bpy.data.materials.remove(mat)
        return arr

    # Hide all other objects during HP->LP bake so zero stray rays hit eyes/shells
    vis_backup = []
    for o in bpy.data.objects:
        vis_backup.append((o, o.hide_render))
        o.hide_render = o not in (lp_obj, hp_obj)

    try:
        with GpuBakeSlot(worker_name=WORKER, max_slots=2):
            print(f"  [Bake:{slot_tag}] Baking 4K MASK/POS/NRM + HP->LP NormalDX + AO on RTX 4090...", flush=True)
            mask = _run_bake("MASK", samples=1)[..., 0] > 0.5
            pos = _run_bake("POS", samples=1)[..., :3]
            nrm = _run_bake("NRM", samples=1)[..., :3]
            nrm_dx = _run_bake("NORMAL", samples=16, selected_to_active=True, margin=16)[..., :3]
            ao = _run_bake("AO", samples=48, selected_to_active=True, margin=16)[..., 0]
    finally:
        for o, hr in vis_backup:
            if o.name in bpy.data.objects:
                o.hide_render = hr
        bpy.data.objects.remove(lp_obj, do_unlink=True)
        bpy.data.objects.remove(hp_obj, do_unlink=True)

    # Guard against any rare ray-miss pixels (neutral DX normal = [0.5, 0.5, 1.0])
    bad_n = (nrm_dx[..., 2] < 0.55) | (np.sum(nrm_dx, axis=-1) < 0.05)
    if np.any(bad_n & mask):
        bad_pct = float(np.mean(bad_n[mask])) * 100.0
        print(f"  [Bake:{slot_tag}] Fixing {bad_pct:.3f}% ray-miss normal pixels via Voronoi pad", flush=True)
        good_n = mask & (~bad_n)
        nrm_dx = pad_voronoi(nrm_dx, good_n)
    else:
        nrm_dx = pad_voronoi(nrm_dx, mask)
    ao = pad_voronoi(np.clip(ao, 0.0, 1.0), mask)

    out = {"mask": mask, "pos": pos, "nrm": nrm, "normal_dx": nrm_dx, "ao": ao}
    np.savez_compressed(cache_path, **out)
    print(f"  [Bake:{slot_tag}] Cached 4K bake: {cache_path.name} (valid={int(mask.sum())})", flush=True)
    return out


# ---------------------------------------------------------------------------------------------
# Portrait Preparation (De-Lit + Crisp Eyebrow Strands + Battle Scar + Pores)
# ---------------------------------------------------------------------------------------------
def prepare_portrait(src: Path, brow_hex: str) -> Tuple[np.ndarray, np.ndarray, Dict]:
    rgb = np.asarray(Image.open(src).convert("RGB"), dtype=np.float32) / 255.0
    H, W, _ = rgb.shape
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    cal = PORTRAIT_CAL
    mid_x = 0.5 * (cal["eye_r_px"][0] + cal["eye_l_px"][0])
    face_ell = ((xx - mid_x) / 430.0) ** 2 + ((yy - 1080.0) / 620.0) ** 2 < 1.0

    # Multi-scale de-lighting (evens forehead vs cheeks so UE5 studio lights never wash out)
    lum = rgb @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    lum_f = np.where(face_ell, lum, np.median(lum[face_ell]))
    illum = 0.65 * gaussian_filter(lum_f, sigma=135.0) + 0.35 * gaussian_filter(lum_f, sigma=55.0)
    target = float(np.percentile(lum[face_ell], 46))
    gain = np.clip(target / np.maximum(illum, 0.05), 0.74, 1.24)
    rgb = np.clip(rgb * (1.0 + 0.62 * (gain - 1.0))[..., None], 0.0, 1.0)

    # High-pass detail restoration (pores, worry lines, scar, crow's feet, freckles)
    lf_fine = gaussian_filter(rgb, sigma=(2.2, 2.2, 0))
    lf_mid = gaussian_filter(rgb, sigma=(8.5, 8.5, 0))
    rgb = np.clip(rgb + 0.60 * (rgb - lf_fine) + 0.26 * (lf_fine - lf_mid), 0.0, 1.0)

    # Grounded weathered Nordic tone (#C99E80 calibration, zero neon pink blowout under UE5 ACES)
    rgb = np.clip((rgb ** 1.11) * np.array([0.92, 0.90, 0.86], dtype=np.float32)[None, None, :], 0.0, 1.0)

    # Crisp individual furrowed auburn-brown brow hair strands (survives UE5 SSS!)
    brow_dark = hex_srgb(brow_hex) * 0.42
    brow_mid = hex_srgb(brow_hex) * 0.72
    brow_l = np.exp(-(((xx - (cal["eye_l_px"][0] + 10)) / 156.0) ** 2 + ((yy - 778.0) / 44.0) ** 2))
    brow_r = np.exp(-(((xx - (cal["eye_r_px"][0] - 10)) / 156.0) ** 2 + ((yy - 778.0) / 44.0) ** 2))
    brow_env = np.clip(brow_l + brow_r, 0.0, 1.0)
    lum2 = rgb @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    local_skin_l = gaussian_filter(lum2, sigma=28.0)
    brow_hp_f = rgb - gaussian_filter(rgb, sigma=(1.8, 1.8, 0))
    brow_hp_m = gaussian_filter(rgb, sigma=(1.8, 1.8, 0)) - gaussian_filter(rgb, sigma=(4.5, 4.5, 0))
    rgb = np.clip(rgb + (1.60 * brow_env)[..., None] * brow_hp_f + (0.72 * brow_env)[..., None] * brow_hp_m, 0.0, 1.0)

    adx_b = np.abs(xx - mid_x)
    dy_b = yy - 778.0
    t_brow = np.clip((adx_b - 65.0) / 260.0, 0.0, 1.0)
    theta_b = np.radians(58.0 - 38.0 * t_brow)
    u_perp = adx_b * np.sin(theta_b) + dy_b * np.cos(theta_b)
    u_par = adx_b * np.cos(theta_b) - dy_b * np.sin(theta_b)
    rng_b = np.random.default_rng(77)
    w_warp = gaussian_filter(rng_b.standard_normal((H, W)).astype(np.float32), sigma=6.5) * 4.2
    strand_a = 0.5 + 0.5 * np.sin((u_perp + w_warp) * (2.0 * math.pi / 6.8) + 0.12 * np.sin(u_par * 0.07))
    strand_b = 0.5 + 0.5 * np.sin((u_perp - 0.7 * w_warp) * (2.0 * math.pi / 4.3) + 1.3)
    strand_crest = smoothstep(0.32, 0.88, 0.65 * strand_a + 0.35 * strand_b)
    strand_groove = smoothstep(0.18, 0.75, 1.0 - strand_a)
    hair_presence = smoothstep(0.008, 0.072, local_skin_l - lum2) * brow_env
    strand_col = brow_dark[None, None, :] * (0.45 + 0.55 * strand_groove[..., None]) + brow_mid[None, None, :] * (0.55 * strand_crest[..., None])
    brow_weight = np.clip(hair_presence * (0.42 + 0.56 * np.maximum(strand_crest, 0.7 * strand_groove)), 0.0, 0.82)
    rgb = rgb * (1.0 - brow_weight[..., None]) + strand_col * brow_weight[..., None]

    # Soft dark orbital fill strictly inside eye fissures (real 3D MetaHuman eyes show through)
    alpha = np.ones((H, W), dtype=np.float32)
    for key in ("eye_r_px", "eye_l_px"):
        cx, cy = cal[key]
        ax, ay = cal["fissure_half_px"]
        d = np.sqrt(((xx - cx) / ax) ** 2 + ((yy - cy) / ay) ** 2)
        m = 1.0 - smoothstep(0.58, 1.15, d)
        ring = (d > 1.20) & (d < 1.65)
        ring_col = np.median(rgb[ring], axis=0) * np.array([0.52, 0.42, 0.40], dtype=np.float32)
        rgb = rgb * (1.0 - m[..., None]) + ring_col[None, None, :] * m[..., None]
        d_up = np.sqrt(((xx - cx) / (ax * 1.30)) ** 2 + ((yy - (cy - 22.0)) / (ay * 1.20)) ** 2)
        up_ao = np.exp(-(d_up ** 2)) * smoothstep(cy + 4.0, cy - 18.0, yy)
        rgb *= (1.0 - 0.22 * up_ao)[..., None]

    # Mask out portrait hair & neutral grey backdrop
    mx = rgb.max(-1)
    sat = (mx - rgb.min(-1)) / np.maximum(mx, 1e-4)
    hairish = (sat > 0.54) & (rgb[..., 0] - rgb[..., 2] > 0.26) & (lum2 < 0.54)
    brow_zone = (yy > 695) & (yy < 865)
    hair = gaussian_filter((hairish & ~brow_zone & (yy < 1000)).astype(np.float32), 10.0)
    above = 1.0 - smoothstep(455.0, 520.0, yy + 0.0012 * (xx - mid_x) ** 2)
    alpha *= 1.0 - np.maximum(smoothstep(0.18, 0.50, hair), above)
    grey_bg = (sat < 0.12) & (np.abs(lum - 0.50) < 0.06)
    alpha *= 1.0 - gaussian_filter(grey_bg.astype(np.float32), 6.0)
    alpha *= 1.0 - smoothstep(1700.0, 1780.0, yy)

    boxes = [(760, 980, 870, 1060), (1170, 980, 1290, 1060), (930, 560, 1110, 680)]
    samp = np.concatenate([rgb[y0:y1, x0:x1].reshape(-1, 3) for x0, y0, x1, y1 in boxes])
    stub = rgb[1520:1600, 930:1110].reshape(-1, 3)
    stats = {
        "skin_median": np.median(samp, axis=0).tolist(),
        "stubble_median": np.median(stub, axis=0).tolist(),
        "mid_x": mid_x,
    }
    save_png(rgb, WORK_DIR / "v2_portrait_prepared.png")
    return rgb, alpha, stats


def z_to_v(z: np.ndarray, lm: Dict) -> np.ndarray:
    cal = PORTRAIT_CAL
    eye_v = 0.5 * (cal["eye_r_px"][1] + cal["eye_l_px"][1])
    zs = [lm["eye_mid"][2], lm["nose_tip"][2], lm["mouth_center"][2], lm["chin"][2], MESH_MENTON_Z]
    vs = [eye_v, cal["nose_tip_v"], cal["mouth_v"], cal["chin_v"], cal["menton_v"]]
    sx = (cal["eye_l_px"][0] - cal["eye_r_px"][0]) / (lm["eye_l"][0] - lm["eye_r"][0])
    s_bot = (vs[-1] - vs[-2]) / max(1e-4, zs[-2] - zs[-1])
    zr, vr = zs[::-1], vs[::-1]
    v = np.interp(z, zr, vr)
    v = np.where(z > zs[0], eye_v - (z - zs[0]) * sx, v)
    v = np.where(z < zs[-1], vs[-1] + (zs[-1] - z) * s_bot, v)
    return v


# ---------------------------------------------------------------------------------------------
# Shared World-Space Weathered Nordic Skin Synthesizer (Guarantees 0.0 Seam Across Head & Body!)
# ---------------------------------------------------------------------------------------------
def compute_cavity_map_4k(
    normal_dx: np.ndarray,
    ao: np.ndarray,
    micro_c: np.ndarray,
    valid: np.ndarray,
    tag: str,
) -> np.ndarray:
    """Compute 4K curvature/cavity map centered at 0.50 (deep grooves < 0.35, ridges > 0.65).

    Combines multi-scale tangent-space normal divergence (HP muscle grooves, worry lines,
    scars, raised veins) + baked HP->LP AO contrast + official MH_SkinMicroCavity.
    """
    nx = normal_dx[..., 0] * 2.0 - 1.0
    ny = -(normal_dx[..., 1] * 2.0 - 1.0)  # DX -G -> +V up (-axis 0 in PIL image)

    curv_acc = np.zeros_like(nx, dtype=np.float32)
    for sig, w in ((2.0, 0.42), (6.0, 0.36), (18.0, 0.22)):
        sx = gaussian_filter(nx, sigma=sig)
        sy = gaussian_filter(ny, sigma=sig)
        # Convex peak/vein => div > 0; concave groove/crease => div < 0
        div = np.gradient(sx, axis=1) - np.gradient(sy, axis=0)
        std = float(np.std(div[valid])) if valid.any() else 1.0
        curv_acc += w * np.clip(div / max(1e-5, std), -3.2, 3.2)

    ao_med = float(np.median(ao[valid])) if valid.any() else 0.88
    ao_dev = np.clip((ao - ao_med) / 0.22, -1.8, 0.9)
    micro_dev = (micro_c - float(np.median(micro_c))) * 1.4

    cav = 0.50 + 0.145 * curv_acc + 0.125 * ao_dev + 0.14 * micro_dev
    cav = pad_voronoi(np.clip(cav, 0.04, 0.96), valid)
    if valid.any():
        p05, p50, p95 = np.percentile(cav[valid], [5, 50, 95])
        print(f"  [Cavity:{tag}] p05={p05:.3f} (<0.35) med={p50:.3f} (~0.50) p95={p95:.3f} (>0.65)", flush=True)
    return cav


def synth_world_nordic_skin(
    pos: np.ndarray,
    nrm: np.ndarray,
    valid: np.ndarray,
    ao: np.ndarray,
    lm: Dict,
    base_rgb: np.ndarray,
    brow_hex: str,
    include_body_details: bool = True,
    cavity_map: np.ndarray | None = None,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Deterministic 3D world-space weathered Nordic skin albedo + base roughness + arm_hair mask.

    Because both Head (Slot 0, Z=1.52..1.90) and Body (Slot 1, Z=0.0..1.57) evaluate the EXACT
    same world-position function at the clavicle/neck seam, Slot 0 <-> Slot 1 transitions seamlessly!
    """
    px, py, pz = pos[..., 0], pos[..., 1], pos[..., 2]
    nx, ny, nz = nrm[..., 0], nrm[..., 1], nrm[..., 2]
    adx = np.abs(px)
    pv = np.where(valid[..., None], pos, 0.0)

    n_low = value_noise(pv, 10.0, 1) - 0.5
    n_mid = value_noise(pv, 48.0, 2) - 0.5
    n_hi = value_noise(pv, 240.0, 3) - 0.5
    n_fine = value_noise(pv, 720.0, 7) - 0.5

    bc = np.broadcast_to(base_rgb[None, None, :], pos.shape).copy()
    bc *= (1.0 + 0.070 * n_low + 0.048 * n_mid + 0.036 * n_hi + 0.024 * n_fine)[..., None]

    # Sun-exposed neck/trapezius/outer-arm Nordic tan (continuous across Slot 0 & Slot 1!)
    sun_dir = np.clip(0.55 * nz - 0.35 * ny + 0.35 * np.abs(nx), 0.0, 1.0)
    arm_mask = smoothstep(0.20, 0.28, adx) * smoothstep(0.92, 1.08, pz) * smoothstep(1.62, 1.48, pz)
    # Strictly stop forearm mask proximal to the wrist so hands stay 100% clean & free of blotchy freckles!
    not_hand = smoothstep(0.525, 0.475, adx) * smoothstep(1.095, 1.155, pz)
    forearm = smoothstep(0.35, 0.43, adx) * smoothstep(1.36, 1.22, pz) * not_hand
    hand_mask = (1.0 - not_hand) * smoothstep(0.46, 0.51, adx) * smoothstep(1.22, 1.12, pz)
    neck_collar = smoothstep(1.48, 1.56, pz) * smoothstep(1.70, 1.60, pz)
    tan = np.clip(
        arm_mask * not_hand * (0.38 + 0.55 * sun_dir)
        + 0.30 * forearm
        + 0.22 * hand_mask * (0.35 + 0.65 * sun_dir)
        + 0.36 * neck_collar * (0.4 + 0.6 * sun_dir),
        0.0,
        1.0,
    )
    bc = bc * (1.0 - 0.14 * tan[..., None]) + np.array([0.47, 0.36, 0.29], dtype=np.float32) * (0.14 * tan[..., None])

    arm_hair = np.zeros_like(px)
    warm_joint = np.zeros_like(px)
    nail_m = np.zeros_like(px)

    if include_body_details:
        def sph(c, r):
            c_a = np.array(c, dtype=np.float32)
            return np.exp(-np.sum((pos - c_a) ** 2, -1) / (r * r))

        arm_exposed = np.clip((arm_mask + forearm) * not_hand, 0.0, 1.0)
        # Tactile weathered arm mottling & pores (proximal to wrist — hands get cleaner fine skin grain!)
        arm_mottle = (value_noise(pv, 24.0, 14) - 0.5) * 0.10 + (value_noise(pv, 110.0, 15) - 0.5) * 0.065
        arm_pores = (value_noise(pv, 620.0, 16) - 0.5) * 0.055
        bc *= (1.0 + arm_exposed * (arm_mottle + arm_pores))[..., None]

        # Fine auburn arm-hair grain strictly on outer biceps & forearms (ZERO dark hair blotches on hands!)
        pv_arm = np.stack([pv[..., 0] * 0.45, pv[..., 1] * 1.6, pv[..., 2] * 1.4], axis=-1)
        arm_hair = smoothstep(0.54, 0.86, value_noise(pv_arm, 960.0, 11)) * arm_exposed * (0.30 + 0.70 * sun_dir)
        bc = bc * (1.0 - 0.16 * arm_hair[..., None]) + (hex_srgb(brow_hex) * 0.50) * (0.16 * arm_hair[..., None])

        # Subtle weathered sun-freckles ONLY on upper shoulders/outer biceps (strictly zero on hands/wrists!)
        frk_zone = np.clip(smoothstep(1.34, 1.50, pz) * smoothstep(0.44, 0.36, adx), 0.0, 1.0)
        frecks = smoothstep(0.82, 0.95, value_noise(pv, 460.0, 17)) * frk_zone
        bc = bc * (1.0 - 0.11 * frecks[..., None]) + np.array([0.49, 0.33, 0.24], dtype=np.float32) * (0.11 * frecks[..., None])

        # Subtle vascular blue-teal tint aligned with baked 3D HP raised veins on biceps & forearms!
        if cavity_map is not None:
            vein_ridge_3d = smoothstep(0.62, 0.80, cavity_map) * arm_exposed
            bc = bc * (1.0 - 0.09 * vein_ridge_3d[..., None]) + np.array([0.36, 0.42, 0.45], dtype=np.float32) * (0.09 * vein_ridge_3d[..., None])
            # Deepen chiseled muscle grooves (deltoid V-groove, bicep septum, tricep horseshoe) subtly in albedo!
            muscle_groove = smoothstep(0.42, 0.22, cavity_map) * np.clip(arm_exposed + smoothstep(1.10, 1.50, pz) * 0.5, 0.0, 1.0)
            bc *= (1.0 - 0.14 * muscle_groove)[..., None]

        # Subtle warm reddish knuckle, elbow & knee blush (clean & even on BOTH left and right hands!)
        for k in ("wrist_l", "wrist_r"):
            w = np.array(lm[k], dtype=np.float32)
            knuckle_pt = w + np.array([np.sign(w[0]) * 0.072, -0.022, -0.068], dtype=np.float32)
            warm_joint += 0.52 * sph(knuckle_pt, 0.052)
        for k in ("elbow_l", "elbow_r", "knee_l", "knee_r"):
            warm_joint += 0.54 * sph(lm[k], 0.052)
        warm_joint = np.clip(warm_joint, 0.0, 1.0)
        bc = bc * (1.0 - 0.10 * warm_joint[..., None]) + np.array([0.58, 0.33, 0.26], dtype=np.float32) * (0.10 * warm_joint[..., None])

        # Clean fingernail / toenail keratin tint (distal fingertips & toe tips)
        fingertips = smoothstep(0.57, 0.60, adx) * smoothstep(1.12, 1.03, pz) * smoothstep(0.15, 0.55, nz - 0.35 * ny)
        toetips = smoothstep(0.055, 0.022, pz) * smoothstep(-0.14, -0.18, py) * smoothstep(0.3, 0.7, nz)
        nail_m = np.clip(fingertips + toetips, 0.0, 1.0)
        bc = bc * (1.0 - 0.28 * nail_m[..., None]) + np.array([0.76, 0.62, 0.56], dtype=np.float32) * (0.28 * nail_m[..., None])

        # Subtle pectoral/areolae warmth
        for sx in (-1.0, 1.0):
            nip = sph([sx * 0.122, -0.155, 1.365], 0.018) * np.clip(-ny, 0.0, 1.0)
            bc = bc * (1.0 - 0.30 * nip[..., None]) + np.array([0.52, 0.32, 0.27], dtype=np.float32) * (0.30 * nip[..., None])

    # Base roughness before micro-cavity modulation
    rough = np.full(px.shape, 0.53, dtype=np.float32)
    rough += 0.05 * n_mid + 0.04 * n_hi + 0.03 * n_fine + 0.08 * (arm_mask * not_hand * 0.65 + forearm * 0.45 + hand_mask * 0.55)
    rough += 0.05 * arm_hair + 0.04 * warm_joint - 0.18 * nail_m + 0.10 * (1.0 - ao)
    return bc, rough, arm_hair


def build_head_and_body_textures(
    bk_head: Dict[str, np.ndarray],
    bk_body: Dict[str, np.ndarray],
    lm: Dict,
    portrait: np.ndarray,
    p_alpha: np.ndarray,
    stats: Dict,
    skin_hex: str,
    brow_hex: str,
    res: int,
) -> Dict:
    """Synthesize 4K Head & Body BaseColor, Roughness, NormalDX (with RNM MH micro-normal) & AO."""
    # Load official MetaHuman MicroNormal & MicroCavity textures
    mh_micro_n = np.asarray(Image.open(MH_TEX / "MH_SkinMicroNormal.tga").convert("RGB"), dtype=np.float32) / 255.0
    mh_micro_c_rgb = np.asarray(Image.open(MH_TEX / "MH_SkinMicroCavity.tga").convert("RGB"), dtype=np.float32) / 255.0
    mh_micro_c = mh_micro_c_rgb[..., 1]  # G channel = clean ridge(1.0) vs pore cavity(0.0)

    # Tile micro-detail cleanly: 16x16 on 4K Head (~2.3cm tile), 48x48 on 4K Body (~3.1cm tile)
    micro_n_head = tile_image_to_res(mh_micro_n, res, tiles=16)
    micro_c_head = tile_image_to_res(mh_micro_c, res, tiles=16)
    micro_n_body = tile_image_to_res(mh_micro_n, res, tiles=48)
    micro_c_body = tile_image_to_res(mh_micro_c, res, tiles=48)

    # RNM blend official MH micro-normal onto both 4K HP->LP DirectX normal maps!
    head_n_dx = pad_voronoi(rnm_blend_dx(bk_head["normal_dx"], micro_n_head, micro_strength=0.38), bk_head["mask"])
    body_n_dx = pad_voronoi(rnm_blend_dx(bk_body["normal_dx"], micro_n_body, micro_strength=0.34), bk_body["mask"])

    # Blend micro-cavity into 4K AO + compute 4K Cavity maps (centered at 0.50, grooves <0.35, ridges >0.65)
    head_ao = pad_voronoi(np.clip(bk_head["ao"] * (0.90 + 0.10 * micro_c_head), 0.0, 1.0), bk_head["mask"])
    body_ao = pad_voronoi(np.clip(bk_body["ao"] * (0.92 + 0.08 * micro_c_body), 0.0, 1.0), bk_body["mask"])
    head_cav = compute_cavity_map_4k(bk_head["normal_dx"], head_ao, micro_c_head, bk_head["mask"], "head")
    body_cav = compute_cavity_map_4k(bk_body["normal_dx"], body_ao, micro_c_body, bk_body["mask"], "body")

    # Determine unified base Nordic skin color anchored to portrait upper-cheek median
    skin_p = np.array(stats["skin_median"], dtype=np.float32)
    base_init = 0.85 * skin_p + 0.15 * (hex_srgb(skin_hex) * 0.88)
    # Harmonize stubble directly with V3 unified weathered dark auburn #6A4226!
    stubble_c = 0.45 * np.array(stats["stubble_median"], dtype=np.float32) + 0.55 * hex_srgb("#6A4226")

    # --- 1. HEAD (Slot 0) 4K Albedo & Roughness ---
    valid_h = bk_head["mask"]
    pos_h, nrm_h = bk_head["pos"], bk_head["nrm"]
    px, py, pz = pos_h[..., 0], pos_h[..., 1], pos_h[..., 2]
    nx, ny, nz = nrm_h[..., 0], nrm_h[..., 1], nrm_h[..., 2]
    adx = np.abs(px)
    pv_h = np.where(valid_h[..., None], pos_h, 0.0)

    bc_h, rgh_h, _ = synth_world_nordic_skin(pos_h, nrm_h, valid_h, head_ao, lm, base_init, brow_hex, include_body_details=False)

    # Project de-lit portrait onto exact MetaHuman landmarks!
    PH, PW, _ = portrait.shape
    sx = (PORTRAIT_CAL["eye_l_px"][0] - PORTRAIT_CAL["eye_r_px"][0]) / (lm["eye_l"][0] - lm["eye_r"][0])
    u_img = stats["mid_x"] + px * sx
    v_img = z_to_v(pz, lm)
    coords = np.stack([np.clip(v_img, 0, PH - 1), np.clip(u_img, 0, PW - 1)])
    proj = np.stack([map_coordinates(portrait[..., c], coords, order=1, mode="nearest") for c in range(3)], -1)
    pa = map_coordinates(p_alpha, coords, order=1, mode="nearest")

    # Ear mask (world-space side pinnae: exclude from scalp tint, warm slightly to match cheek)
    ears_m = smoothstep(0.082, 0.095, adx) * smoothstep(1.725, 1.740, pz) * smoothstep(1.805, 1.790, pz) * smoothstep(-0.075, -0.050, py) * smoothstep(0.025, 0.005, py)

    head_front = py < (lm["head_center"][1] + 0.008)
    w_face = (
        smoothstep(0.12, 0.50, -ny)
        * smoothstep(MESH_MENTON_Z - 0.014, MESH_MENTON_Z + 0.002, pz)
        * smoothstep(0.095, 0.072, adx)
        * smoothstep(1.625, 1.648, pz)
        * head_front * valid_h * pa
        * (1.0 - ears_m)
    )

    # Calibrate unified global body->face ratio ONCE on clean upper-cheek skin -> apply IDENTICALLY to Head AND Body!
    core0 = (
        (w_face > 0.80)
        & (pa > 0.90)
        & (adx > 0.018)
        & (adx < 0.068)
        & (pz > lm["nose_tip"][2] - 0.005)
        & (pz < lm["eye_mid"][2] - 0.010)
    )
    tone_ratio = np.array([1.0, 1.0, 1.0], dtype=np.float32)
    if core0.any():
        tone_ratio = np.clip(np.median(proj[core0], axis=0) / np.maximum(np.median(bc_h[core0], axis=0), 0.05), 0.72, 1.25)
        print("  [Tone] Unified Head+Body ratio:", tone_ratio.round(3).tolist(), flush=True)

    base_calibrated = np.clip(base_init * tone_ratio, 0.04, 0.92)
    bc_h = bc_h * tone_ratio[None, None, :]

    # Warm ears gently to match cheeks
    bc_h = bc_h * (1.0 - 0.14 * ears_m[..., None]) + np.array([0.55, 0.35, 0.27], dtype=np.float32) * (0.14 * ears_m[..., None])

    # Subtle auburn-brown scalp / temple / behind-ear / occipital nape hair-root undertone (matches HairBare/HairUnderHelm)
    hair_root_c = hex_srgb(brow_hex) * 0.62
    z_front_hl = 1.832 + 0.009 * np.sin(np.clip(adx / 0.058, 0.0, 1.0) * math.pi) - 0.044 * smoothstep(0.052, 0.082, adx)
    front_scalp = smoothstep(z_front_hl - 0.008, z_front_hl + 0.018, pz) * smoothstep(lm["head_center"][1] + 0.035, lm["head_center"][1] + 0.005, py)
    temple_zone = (
        smoothstep(0.064, 0.082, adx)
        * smoothstep(1.755, 1.788, pz)
        * smoothstep(lm["head_center"][1] + 0.055, lm["head_center"][1] + 0.028, py)
        * smoothstep(lm["eye_mid"][1] + 0.004, lm["eye_mid"][1] + 0.028, py)
    )
    back_head = smoothstep(lm["head_center"][1] - 0.005, lm["head_center"][1] + 0.025, py) * smoothstep(1.652, 1.682, pz)
    top_crown = smoothstep(1.855, 1.880, pz)
    scalp_union = np.clip(np.maximum(np.maximum(front_scalp, temple_zone), np.maximum(back_head, top_crown)) * (1.0 - ears_m), 0.0, 1.0)
    root_grain = 0.78 + 0.22 * smoothstep(0.25, 0.80, value_noise(pv_h, 1800.0, 5))
    scalp_w = np.clip(scalp_union * 0.74 * root_grain, 0.0, 0.82) * valid_h
    bc_h = bc_h * (1.0 - scalp_w[..., None]) + hair_root_c * scalp_w[..., None]

    # Under-jaw stubble continuation where frontal portrait fades
    jaw_band = (
        smoothstep(lm["mouth_center"][2] + 0.004, lm["mouth_center"][2] - 0.012, pz)
        * smoothstep(1.640, 1.662, pz)
        * smoothstep(0.088, 0.068, adx)
        * (py < lm["head_center"][1] + 0.032)
        * smoothstep(-0.2, 0.3, -ny - 0.6 * nz + 0.3)
        * (1.0 - smoothstep(0.0, 1.0, np.clip(-ny - 0.6, 0.0, 1.0)))
    )
    stub_noise = smoothstep(0.35, 0.80, value_noise(pv_h, 1400.0, 6))
    stub_w = np.clip(jaw_band * (0.52 + 0.34 * stub_noise), 0.0, 1.0) * valid_h
    bc_h = bc_h * (1.0 - stub_w[..., None]) + stubble_c * stub_w[..., None]

    # Low-frequency head bridge (strictly above z=1.60 so the neck/collar apron at z=1.52..1.58 stays 100% locked to Body!)
    core = ((w_face > 0.50) & (stub_w < 0.05) & (pa > 0.90)).astype(np.float32)
    sig = res / 55.0
    den = gaussian_filter(core, sig)
    diff = np.where(core[..., None] > 0, proj - bc_h, 0.0)
    field = np.stack([gaussian_filter(diff[..., c], sig) for c in range(3)], -1) / np.maximum(den, 1e-4)[..., None]
    reach = np.clip(gaussian_filter(core, sig * 1.5) * 3.5, 0.0, 1.0) * smoothstep(1.61, 1.67, pz) * valid_h
    bc_h = bc_h + np.clip(field, -0.18, 0.18) * (reach * (1.0 - w_face))[..., None]
    del diff, field, den

    # Blend 1:1 de-lit portrait onto MetaHuman face
    bc_h = bc_h * (1.0 - w_face[..., None]) + proj * w_face[..., None]

    # Feather hairline & cheek stubble gently over projected face border
    hl_blend = np.clip(np.maximum(front_scalp * 0.70, temple_zone * 0.80) * (1.0 - ears_m) * root_grain, 0.0, 0.76) * valid_h
    bc_h = bc_h * (1.0 - hl_blend[..., None]) + hair_root_c * hl_blend[..., None]

    # Smoothly feathered upper cheek-stubble gradient (~1.8 cm soft fade in weathered dark auburn #6A4226 — zero abrupt line!)
    cheek_beard = (
        smoothstep(lm["nose_tip"][2] + 0.008, lm["nose_tip"][2] - 0.016, pz)
        * smoothstep(1.648, 1.682, pz)
        * smoothstep(0.030, 0.068, adx)
        * smoothstep(0.094, 0.072, adx)
        * smoothstep(lm["head_center"][1] + 0.032, lm["head_center"][1] + 0.008, py)
        * (1.0 - ears_m) * valid_h
    )
    cheek_stub_w = np.clip(cheek_beard * (0.16 + 0.22 * smoothstep(0.38, 0.84, value_noise(pv_h, 1750.0, 19))), 0.0, 0.36)
    bc_h = bc_h * (1.0 - cheek_stub_w[..., None]) + stubble_c * cheek_stub_w[..., None]

    # Subtle diagonal right-brow battle scar tint matching HP sculpt (viewer-left forehead/brow, px < 0)
    scar_d = ((px + 0.024 + 0.36 * (pz - 1.816)) / 0.0022) ** 2 + ((pz - 1.816) / 0.021) ** 2
    brow_scar = np.exp(-scar_d) * smoothstep(0.3, 0.7, -ny) * valid_h
    bc_h = bc_h * (1.0 - 0.24 * brow_scar[..., None]) + np.array([0.74, 0.54, 0.46], dtype=np.float32) * (0.24 * brow_scar[..., None])

    # Subtle realistic lip vermilion enhancement (centered on MetaHuman mouth_center)
    lip_m = np.exp(-(((px / 0.028) ** 2) + (((pz - lm["mouth_center"][2]) / 0.0095) ** 2))) * smoothstep(0.3, 0.75, -ny) * valid_h
    bc_h = bc_h * (1.0 - 0.16 * lip_m[..., None]) + np.array([0.62, 0.34, 0.31], dtype=np.float32) * (0.16 * lip_m[..., None])

    # Subtle eyelid lash-line darkening rim
    for side in ("eye_l", "eye_r"):
        ec = np.array(lm[side], dtype=np.float32)
        d_eye = np.sqrt(((px - ec[0]) / 0.0175) ** 2 + ((pz - (ec[2] + 0.0018)) / 0.0075) ** 2)
        lid_rim = np.exp(-((np.maximum(0.0, d_eye - 0.85) / 0.35) ** 2)) * smoothstep(ec[2] - 0.002, ec[2] + 0.004, pz) * smoothstep(-0.1, 0.4, -ny) * (py < ec[1] + 0.008)
        bc_h *= (1.0 - 0.22 * lid_rim)[..., None]

    # Baked 4K HP->LP AO + micro-cavity shading (gentle on projected face which already has micro-shadow, stronger on neck/ears)
    ao_k_h = 0.58 * (1.0 - 0.55 * w_face)
    bc_h = bc_h * (1.0 - ao_k_h * (1.0 - head_ao))[..., None]
    bc_h = pad_voronoi(np.clip(bc_h, 0.02, 0.90), valid_h)

    # 4K Head Roughness (nose/forehead 0.36, cheeks 0.48, stubble/neck 0.62, modulated by MH_SkinMicroCavity!)
    proj_lum = proj @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    proj_crev = np.clip(gaussian_filter(proj_lum, sigma=4.0) - proj_lum, 0.0, 0.25) * w_face
    t_zone = np.exp(-((px / 0.026) ** 2 + ((pz - (lm["eye_mid"][2] + 0.022)) / 0.050) ** 2)) * np.clip(-ny, 0.0, 1.0)
    nose_m = np.exp(-(((px - lm["nose_tip"][0]) / 0.016) ** 2 + ((pz - lm["nose_tip"][2]) / 0.015) ** 2)) * np.clip(-ny, 0.0, 1.0)
    brow_r = np.exp(-(((adx - 0.034) / 0.024) ** 2 + ((pz - (lm["eye_mid"][2] + 0.016)) / 0.009) ** 2)) * np.clip(-ny, 0.0, 1.0)
    neck_r = smoothstep(1.66, 1.56, pz)
    rgh_h = (
        0.48
        - 0.12 * np.maximum(t_zone, nose_m)
        - 0.14 * lip_m
        + 0.14 * np.maximum(stub_w, cheek_stub_w)
        + 0.14 * neck_r
        + 0.14 * np.maximum(scalp_w, hl_blend)
        + 0.12 * brow_r
        + 0.40 * proj_crev
        + 0.09 * (1.0 - head_ao)
        + 0.08 * (0.5 - micro_c_head)  # pore cavities slightly rougher, cellular ridges slightly glossier!
    )
    rgh_h = pad_voronoi(np.clip(rgh_h, 0.34, 0.74), valid_h)

    # --- 2. BODY (Slot 1) 4K Albedo & Roughness ---
    valid_b = bk_body["mask"]
    pos_b, nrm_b = bk_body["pos"], bk_body["nrm"]
    bc_b, rgh_b, _ = synth_world_nordic_skin(
        pos_b, nrm_b, valid_b, body_ao, lm, base_calibrated, brow_hex, include_body_details=True, cavity_map=body_cav
    )

    # Apply 4K HP->LP muscular AO cleanly (makes deltoid/bicep/tricep/brachioradialis planes pop!)
    bc_b = bc_b * (1.0 - 0.58 * (1.0 - body_ao))[..., None]
    bc_b = pad_voronoi(np.clip(bc_b, 0.02, 0.90), valid_b)

    rgh_b = rgh_b + 0.08 * (0.5 - micro_c_body)
    rgh_b = pad_voronoi(np.clip(rgh_b, 0.36, 0.76), valid_b)

    # --- Verify Neck Collar Seam Continuity (Slot 0 bottom apron vs Slot 1 top collar) ---
    lab_h = srgb_to_lab(bc_h)
    lab_b = srgb_to_lab(bc_b)
    seam_h = valid_h & (pos_h[..., 2] > 1.535) & (pos_h[..., 2] < 1.570)
    seam_b = valid_b & (pos_b[..., 2] > 1.530) & (pos_b[..., 2] < 1.568)
    seam_de = float(np.linalg.norm(np.median(lab_h[seam_h], 0) - np.median(lab_b[seam_b], 0))) if (seam_h.any() and seam_b.any()) else -1.0
    print(f"  [Seam] Head(Slot0) <-> Body(Slot1) neck collar Delta-E76 = {seam_de:.2f}", flush=True)

    # Save ALL 10 4K skin textures (including 4K Head & Body Cavity maps!) cleanly into parts/BodyFace/textures/
    paths = {
        "head_base_color": TEX_DIR / "T_Head_BaseColor.png",
        "head_normal_dx": TEX_DIR / "T_Head_NormalDX.png",
        "head_roughness": TEX_DIR / "T_Head_Roughness.png",
        "head_ao": TEX_DIR / "T_Head_AO.png",
        "head_cavity": TEX_DIR / "T_Head_Cavity.png",
        "body_base_color": TEX_DIR / "T_Body_BaseColor.png",
        "body_normal_dx": TEX_DIR / "T_Body_NormalDX.png",
        "body_roughness": TEX_DIR / "T_Body_Roughness.png",
        "body_ao": TEX_DIR / "T_Body_AO.png",
        "body_cavity": TEX_DIR / "T_Body_Cavity.png",
    }
    save_png(bc_h, paths["head_base_color"], "RGB")
    save_png(head_n_dx, paths["head_normal_dx"], "RGB")
    save_png(np.repeat(rgh_h[..., None], 3, -1), paths["head_roughness"], "RGB")
    save_png(np.repeat(head_ao[..., None], 3, -1), paths["head_ao"], "RGB")
    save_png(np.repeat(head_cav[..., None], 3, -1), paths["head_cavity"], "RGB")

    save_png(bc_b, paths["body_base_color"], "RGB")
    save_png(body_n_dx, paths["body_normal_dx"], "RGB")
    save_png(np.repeat(rgh_b[..., None], 3, -1), paths["body_roughness"], "RGB")
    save_png(np.repeat(body_ao[..., None], 3, -1), paths["body_ao"], "RGB")
    save_png(np.repeat(body_cav[..., None], 3, -1), paths["body_cavity"], "RGB")

    # Verify Normal Z health (<2% bad Z required by validate_module.py Gate 4!)
    head_bad_z = float(np.mean(head_n_dx[..., 2] < 0.5)) * 100.0
    body_bad_z = float(np.mean(body_n_dx[..., 2] < 0.5)) * 100.0
    print(f"  [Normals] HeadDX bad_Z={head_bad_z:.3f}% | BodyDX bad_Z={body_bad_z:.3f}%", flush=True)

    return {
        "paths": paths,
        "neck_collar_delta_e76": round(seam_de, 3),
        "head_normal_bad_z_pct": round(head_bad_z, 4),
        "body_normal_bad_z_pct": round(body_bad_z, 4),
        "tone_ratio": [round(float(x), 4) for x in tone_ratio],
    }


# ---------------------------------------------------------------------------------------------
# Real MetaHuman Eye (2K) & Per-Island Eyelashes (1K) Texture Generators
# ---------------------------------------------------------------------------------------------
def generate_metahuman_eye_texture(out_path: Path, iris_hex: str = "#5A7485", res: int = 2048) -> None:
    """Composite official MH_EyeSclera_D + steel-blue tinted MH_Iris_A_M + MH_Shared_Eye_AO.

    Aligned to exact MetaHuman Mannequin_Eye_L/R UV layout:
      - Front cornea pole = UV (0.5, 0.5)
      - Corneal limbus radius in UV = 0.142 (~28 deg half-angle)
      - Visible fissure vertical UV span = [0.338, 0.569] -> upper-lid shadow ramps cleanly over v_uv in [0.50, 0.585]!
    """
    sclera = np.asarray(Image.open(MH_TEX / "MH_EyeSclera_D.tga").convert("RGB").resize((res, res), Image.LANCZOS), dtype=np.float32) / 255.0
    iris_m = np.asarray(Image.open(MH_TEX / "MH_Iris_A_M.tga").convert("RGBA"), dtype=np.float32) / 255.0
    eye_ao = np.asarray(Image.open(MH_TEX / "MH_Shared_Eye_AO.tga").convert("L").resize((res, res), Image.LANCZOS), dtype=np.float32) / 255.0

    # Slightly ground sclera brightness so UE5 studio lights never blow it neon-white
    sclera = np.clip(sclera * np.array([0.89, 0.87, 0.86], dtype=np.float32)[None, None, :], 0.0, 1.0)

    yy, xx = np.mgrid[0:res, 0:res].astype(np.float32)
    u_uv = xx / (res - 1)
    v_uv = 1.0 - yy / (res - 1)  # +1 top, 0 bottom (standard Blender UV orientation)
    du = u_uv - 0.5
    dv = v_uv - 0.5
    r_uv = np.sqrt(du * du + dv * dv)

    # Sample MH_Iris_A_M (1024x1024) mapped into exact corneal circle r_iris_uv = 0.144
    r_iris_uv = 0.144
    ih, iw, _ = iris_m.shape
    iu = np.clip((du / (2.0 * r_iris_uv)) + 0.5, 0.0, 1.0) * (iw - 1)
    iv = np.clip(0.5 - (dv / (2.0 * r_iris_uv)), 0.0, 1.0) * (ih - 1)
    ic = np.stack([map_coordinates(iris_m[..., c], [iv, iu], order=1, mode="nearest") for c in range(4)], axis=-1)
    i_r, i_g, i_b, i_a = ic[..., 0], ic[..., 1], ic[..., 2], ic[..., 3]

    # Build photoreal Nordic steel-blue iris from real MetaHuman fibrous stroma masks
    steel_deep = hex_srgb(iris_hex) * np.array([0.52, 0.58, 0.68], dtype=np.float32)
    steel_mid = hex_srgb(iris_hex) * np.array([0.84, 0.94, 1.04], dtype=np.float32)
    collarette_warm = np.array([0.46, 0.38, 0.25], dtype=np.float32)

    r_norm = np.clip(r_uv / r_iris_uv, 0.0, 1.5)
    # Fiber brightness from G (collarette/inner) + B (outer stroma)
    fiber_val = np.clip(0.45 + 0.55 * (0.55 * i_g + 0.45 * i_b), 0.20, 1.15)
    iris_rgb = steel_deep[None, None, :] * (1.0 - 0.55 * i_g[..., None]) + steel_mid[None, None, :] * (0.55 * i_g[..., None])
    iris_rgb = iris_rgb * fiber_val[..., None]
    # Subtle natural amber-grey collarette ring around pupil (r_norm ~ 0.35..0.55 where G peaks)
    col_ring = np.exp(-(((r_norm - 0.44) / 0.14) ** 2)) * i_g * 0.28
    iris_rgb = iris_rgb * (1.0 - col_ring[..., None]) + collarette_warm[None, None, :] * col_ring[..., None]

    # Strong crisp dark navy-charcoal limbal ring at outer iris edge (r_norm ~ 0.88..1.02)
    limbal = np.exp(-(((r_norm - 0.94) / 0.085) ** 2))
    iris_rgb *= (1.0 - 0.78 * limbal)[..., None]

    # Crisp dark pupil from MetaHuman alpha mask (i_a == 0 inside pupil) + radial core
    in_pupil = np.clip(np.maximum(1.0 - smoothstep(0.15, 0.55, i_a), 1.0 - smoothstep(0.28, 0.34, r_norm)), 0.0, 1.0)
    iris_rgb = iris_rgb * (1.0 - in_pupil[..., None]) + np.array([0.012, 0.014, 0.018], dtype=np.float32)[None, None, :] * in_pupil[..., None]

    # Composite iris smoothly onto official MetaHuman sclera
    in_iris = 1.0 - smoothstep(0.95, 1.05, r_norm)
    rgb = sclera * (1.0 - in_iris[..., None]) + iris_rgb * in_iris[..., None]

    # Subtle orbital AO from official MH_Shared_Eye_AO + UV-calibrated upper-eyelid shadow (v_uv in [0.50, 0.585])
    # Note: MH_Shared_Eye_AO is dark in center (for sclera-to-iris depth) and edges; use edge portion gently
    edge_ao = smoothstep(0.16, 0.38, r_uv) * (1.0 - eye_ao) * 0.30
    upper_lid_ao = smoothstep(0.482, 0.575, v_uv + 0.12 * (du * du))
    upper_contact = smoothstep(0.530, 0.595, v_uv + 0.08 * (du * du))
    lower_lid_ao = smoothstep(0.385, 0.310, v_uv)
    total_shadow = np.clip(0.58 * upper_lid_ao + 0.22 * upper_contact + 0.18 * lower_lid_ao + edge_ao, 0.0, 0.80)
    shadow_factor = total_shadow * (1.0 - 0.18 * in_iris)
    rgb *= (1.0 - shadow_factor)[..., None]

    save_png(np.clip(rgb, 0.0, 1.0), out_path, "RGB")


def generate_metahuman_eyelash_texture(lash_obj: bpy.types.Object, out_path: Path, res: int = 1024) -> int:
    """Paint fine individual tapered dark-auburn lashes PER UV ISLAND of Mannequin_Eyelashes.

    Inspects every connected UV island's world Y (root vs tip) & Z (upper vs lower lid) so
    EVERY SINGLE ONE of the 6 rows of MetaHuman lash cards has roots on the eyelid rim and
    delicate feathered curved tips sweeping outward!
    """
    bm = bmesh.new()
    bm.from_mesh(lash_obj.data)
    bm.transform(lash_obj.matrix_world)
    uv_l = bm.loops.layers.uv.active

    # Connected face islands
    visited = set()
    islands = []
    for f in bm.faces:
        if f.index in visited:
            continue
        stack = [f]
        comp = []
        visited.add(f.index)
        while stack:
            cur = stack.pop()
            comp.append(cur)
            for e in cur.edges:
                for nf in e.link_faces:
                    if nf.index not in visited:
                        visited.add(nf.index)
                        stack.append(nf)
        islands.append(comp)

    alpha = np.zeros((res, res), dtype=np.float32)
    rgb_r = np.full((res, res), 0.16, dtype=np.float32)
    rgb_g = np.full((res, res), 0.095, dtype=np.float32)
    rgb_b = np.full((res, res), 0.062, dtype=np.float32)

    rng = np.random.default_rng(53)
    for idx, comp in enumerate(islands):
        uvs = np.array([list(l[uv_l].uv) for f in comp for l in f.loops], dtype=np.float32)
        pts = np.array([list(l.vert.co) for f in comp for l in f.loops], dtype=np.float32)
        u0, v0 = float(uvs[:, 0].min()), float(uvs[:, 1].min())
        u1, v1 = float(uvs[:, 0].max()), float(uvs[:, 1].max())
        if (u1 - u0) < 1e-4 or (v1 - v0) < 1e-4:
            continue
        v_mid = 0.5 * (v0 + v1)
        # Larger world Y (less negative) = back/root at eyelid; smaller world Y = front tip!
        y_lo = float(pts[uvs[:, 1] <= v_mid, 1].mean()) if np.any(uvs[:, 1] <= v_mid) else 0.0
        y_hi = float(pts[uvs[:, 1] > v_mid, 1].mean()) if np.any(uvs[:, 1] > v_mid) else 0.0
        root_at_v0 = y_lo >= y_hi
        is_upper = float(pts[:, 2].mean()) > 1.7825

        # Pixel bbox (padded slightly by 2px for clean mip sampling)
        px0 = max(0, int(math.floor(u0 * (res - 1))) - 2)
        px1 = min(res - 1, int(math.ceil(u1 * (res - 1))) + 2)
        py0 = max(0, int(math.floor((1.0 - v1) * (res - 1))) - 2)
        py1 = min(res - 1, int(math.ceil((1.0 - v0) * (res - 1))) + 2)
        if px1 <= px0 or py1 <= py0:
            continue

        yy, xx = np.mgrid[py0 : py1 + 1, px0 : px1 + 1].astype(np.float32)
        lu = np.clip((xx / (res - 1) - u0) / max(1e-5, u1 - u0), 0.0, 1.0)
        lv = np.clip(((1.0 - yy / (res - 1)) - v0) / max(1e-5, v1 - v0), 0.0, 1.0)
        t_tip = lv if root_at_v0 else (1.0 - lv)  # 0 at eyelid root, 1 at lash tip!

        sub_a = np.zeros_like(lu)
        width_px = px1 - px0
        n_strands = max(6, int(round(width_px / 3.8)))
        for s in range(n_strands):
            su0 = 0.07 + 0.86 * (s + 0.5) / n_strands + rng.uniform(-0.025, 0.025)
            lean = rng.uniform(-0.08, 0.08)
            slen = rng.uniform(0.68, 0.96) if is_upper else rng.uniform(0.52, 0.82)
            su_c = su0 + lean * (t_tip ** 1.4)
            tv = np.clip(t_tip / max(0.2, slen), 0.0, 1.0)
            sw = (0.045 if is_upper else 0.036) * (1.0 - 0.78 * (tv ** 1.15))
            sw = np.maximum(sw, 1.1 / max(10.0, float(width_px)))
            strand = np.exp(-0.5 * (((lu - su_c) / sw) ** 2)) * (1.0 - smoothstep(0.55, 1.0, tv)) * smoothstep(0.0, 0.04, t_tip)
            peak = (rng.uniform(0.76, 0.94) if is_upper else rng.uniform(0.45, 0.65))
            sub_a = np.maximum(sub_a, strand * peak)

        # Soft root feathering + lateral edge fade (zero hard card borders!)
        u_fade = smoothstep(0.01, 0.12, lu) * smoothstep(0.99, 0.88, lu)
        root_bed = np.exp(-(((t_tip - 0.04) / 0.07) ** 2)) * (0.58 if is_upper else 0.34) * smoothstep(0.0, 0.02, t_tip)
        sub_a = np.clip(np.maximum(sub_a, root_bed) * u_fade, 0.0, 0.92)
        alpha[py0 : py1 + 1, px0 : px1 + 1] = np.maximum(alpha[py0 : py1 + 1, px0 : px1 + 1], sub_a)

        # Dark espresso-auburn root -> slightly warmer dark-auburn tip
        rgb_r[py0 : py1 + 1, px0 : px1 + 1] = 0.12 + 0.075 * t_tip
        rgb_g[py0 : py1 + 1, px0 : px1 + 1] = 0.070 + 0.045 * t_tip
        rgb_b[py0 : py1 + 1, px0 : px1 + 1] = 0.046 + 0.028 * t_tip

    bm.free()
    alpha = gaussian_filter(alpha, sigma=0.65)
    rgba = np.stack([rgb_r, rgb_g, rgb_b, alpha], axis=-1)
    save_png(rgba, out_path, "RGBA")
    print(f"  [Lashes] Painted {len(islands)} MetaHuman lash UV islands -> {out_path.name}", flush=True)
    return len(islands)


# ---------------------------------------------------------------------------------------------
# Cycles Principled Materials (Packs ALL textures into BodyFace.blend; handles DX -G -> GL +G)
# ---------------------------------------------------------------------------------------------
def _load_pack(path: Path, non_color: bool) -> bpy.types.Image:
    img = bpy.data.images.load(str(path), check_existing=True)
    img.colorspace_settings.name = "Non-Color" if non_color else "sRGB"
    img.pack()
    return img


def make_skin_material(mat_name: str, bc_p: Path, rgh_p: Path, nrm_dx_p: Path, spec: Dict) -> bpy.types.Material:
    mat = bpy.data.materials.new(mat_name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); out.location = (1000, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled"); bsdf.location = (650, 0)
    uv = nt.nodes.new("ShaderNodeUVMap"); uv.uv_map = "UVMap"; uv.location = (-900, 0)

    t_bc = nt.nodes.new("ShaderNodeTexImage"); t_bc.image = _load_pack(bc_p, False); t_bc.location = (-500, 320)
    t_r = nt.nodes.new("ShaderNodeTexImage"); t_r.image = _load_pack(rgh_p, True); t_r.location = (-500, 20)
    t_n = nt.nodes.new("ShaderNodeTexImage"); t_n.image = _load_pack(nrm_dx_p, True); t_n.location = (-500, -300)

    # Flip G channel from DirectX (-G) to OpenGL (+G) for Cycles viewport/turntable rendering!
    sep = nt.nodes.new("ShaderNodeSeparateColor"); sep.location = (-160, -300)
    inv_g = nt.nodes.new("ShaderNodeMath"); inv_g.operation = "SUBTRACT"; inv_g.inputs[0].default_value = 1.0; inv_g.location = (30, -300)
    comb = nt.nodes.new("ShaderNodeCombineColor"); comb.location = (220, -300)
    nmap = nt.nodes.new("ShaderNodeNormalMap"); nmap.location = (420, -300)
    nmap.uv_map = "UVMap"
    nmap.inputs["Strength"].default_value = 0.85

    for t in (t_bc, t_r, t_n):
        nt.links.new(uv.outputs["UV"], t.inputs["Vector"])
    nt.links.new(t_bc.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(t_r.outputs["Color"], bsdf.inputs["Roughness"])
    nt.links.new(t_n.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Red"], comb.inputs["Red"])
    nt.links.new(sep.outputs["Green"], inv_g.inputs[1])
    nt.links.new(inv_g.outputs["Value"], comb.inputs["Green"])
    nt.links.new(sep.outputs["Blue"], comb.inputs["Blue"])
    nt.links.new(comb.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bsdf.outputs[0], out.inputs["Surface"])

    bsdf.inputs["Subsurface Weight"].default_value = 0.24
    bsdf.inputs["Subsurface Radius"].default_value = (1.0, 0.38, 0.22)
    bsdf.inputs["Subsurface Scale"].default_value = 0.0032
    if "Subsurface Anisotropy" in bsdf.inputs:
        bsdf.inputs["Subsurface Anisotropy"].default_value = 0.8
    bsdf.inputs["Specular IOR Level"].default_value = float(spec.get("specular", 0.42))
    bsdf.inputs["IOR"].default_value = 1.4
    bsdf.inputs["Metallic"].default_value = 0.0
    mat["bible_material_id"] = mat_name
    return mat


def make_eye_material(eye_bc_p: Path) -> bpy.types.Material:
    mat = bpy.data.materials.new("MAT_Eye_Cornea")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); out.location = (700, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled"); bsdf.location = (350, 0)
    uv = nt.nodes.new("ShaderNodeUVMap"); uv.uv_map = "UVMap"; uv.location = (-500, 0)
    t = nt.nodes.new("ShaderNodeTexImage"); t.image = _load_pack(eye_bc_p, False); t.location = (-250, 0)
    nt.links.new(uv.outputs["UV"], t.inputs["Vector"])
    nt.links.new(t.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(bsdf.outputs[0], out.inputs["Surface"])
    bsdf.inputs["Roughness"].default_value = 0.05
    bsdf.inputs["IOR"].default_value = 1.38
    bsdf.inputs["Specular IOR Level"].default_value = 0.85
    bsdf.inputs["Coat Weight"].default_value = 0.65
    bsdf.inputs["Coat Roughness"].default_value = 0.015
    bsdf.inputs["Coat IOR"].default_value = 1.38
    bsdf.inputs["Subsurface Weight"].default_value = 0.06
    bsdf.inputs["Subsurface Scale"].default_value = 0.002
    mat["bible_material_id"] = "MAT_Eye_Cornea"
    return mat


def make_wet_glass_material(name: str, alpha_val: float, rough_val: float) -> bpy.types.Material:
    """Crystal-clear wet cornea / tearline shader (pure Fresnel glossy glint + zero diffuse milkiness or shadow)."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); out.location = (900, 0)
    transp = nt.nodes.new("ShaderNodeBsdfTransparent"); transp.location = (100, 120)
    gloss = nt.nodes.new("ShaderNodeBsdfGlossy"); gloss.location = (100, -100)
    gloss.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    gloss.inputs["Roughness"].default_value = rough_val
    fres = nt.nodes.new("ShaderNodeFresnel"); fres.location = (-200, 220)
    fres.inputs["IOR"].default_value = 1.376
    scale_f = nt.nodes.new("ShaderNodeMath"); scale_f.operation = "MULTIPLY"; scale_f.location = (60, 260)
    scale_f.inputs[1].default_value = min(1.0, alpha_val * 5.0)
    mix_vis = nt.nodes.new("ShaderNodeMixShader"); mix_vis.location = (420, 40)
    lp = nt.nodes.new("ShaderNodeLightPath"); lp.location = (420, 260)
    mix_shd = nt.nodes.new("ShaderNodeMixShader"); mix_shd.location = (680, 40)

    nt.links.new(fres.outputs["Fac"], scale_f.inputs[0])
    nt.links.new(scale_f.outputs["Value"], mix_vis.inputs["Fac"])
    nt.links.new(transp.outputs["BSDF"], mix_vis.inputs[1])
    nt.links.new(gloss.outputs["BSDF"], mix_vis.inputs[2])
    # Shadow rays pass 100% transparently so cornea shell never darkens the iris!
    nt.links.new(lp.outputs["Is Shadow Ray"], mix_shd.inputs["Fac"])
    nt.links.new(mix_vis.outputs["Shader"], mix_shd.inputs[1])
    nt.links.new(transp.outputs["BSDF"], mix_shd.inputs[2])
    nt.links.new(mix_shd.outputs["Shader"], out.inputs["Surface"])
    try:
        mat.surface_render_method = "BLENDED"
    except Exception:
        pass
    mat["bible_material_id"] = name
    return mat


def make_eyelash_material(lash_p: Path) -> bpy.types.Material:
    mat = bpy.data.materials.new("MAT_Eyelashes")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); out.location = (700, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled"); bsdf.location = (350, 0)
    uv = nt.nodes.new("ShaderNodeUVMap"); uv.uv_map = "UVMap"; uv.location = (-500, 0)
    t = nt.nodes.new("ShaderNodeTexImage"); t.image = _load_pack(lash_p, False); t.location = (-250, 0)
    t.image.alpha_mode = "STRAIGHT"
    nt.links.new(uv.outputs["UV"], t.inputs["Vector"])
    nt.links.new(t.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(t.outputs["Alpha"], bsdf.inputs["Alpha"])
    nt.links.new(bsdf.outputs[0], out.inputs["Surface"])
    bsdf.inputs["Roughness"].default_value = 0.48
    try:
        mat.surface_render_method = "DITHERED"
    except Exception:
        pass
    mat["bible_material_id"] = "MAT_Eyelashes"
    return mat


# ---------------------------------------------------------------------------------------------
# Dual Close-Up Cycles Macro Render (Face+Eyes+Lashes + Muscular Arms)
# ---------------------------------------------------------------------------------------------
def render_v2_face_arms_macro(blend_path: Path, lm: Dict, out_path: Path, samples: int = 72) -> None:
    bpy.ops.wm.open_mainfile(filepath=str(CONTRACT / "qa_studio_rig.blend"))
    scene = bpy.context.scene
    setup_cycles_gpu(scene)
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.render.image_settings.file_format = "PNG"

    with bpy.data.libraries.load(str(blend_path), link=False) as (df, dt):
        dt.objects = list(df.objects)
    for o in dt.objects:
        if o is not None and o.type in ("MESH", "ARMATURE"):
            scene.collection.objects.link(o)
    for o in scene.objects:
        if o.type == "ARMATURE":
            o.hide_render = True

    cam = bpy.data.objects.get("CAM_QA_Macro_85mm")
    cam.data.lens = 85.0
    cam.data.sensor_fit = "VERTICAL"
    cam.data.sensor_height = 24.0
    cam.data.clip_start = 0.05
    scene.camera = cam

    def _shoot(tag: str, tgt: Vector, frame_h: float, az_deg: float, el_deg: float, res: int = 768) -> Path:
        scene.render.resolution_x = scene.render.resolution_y = res
        dist = frame_h * 85.0 / 24.0
        az, el = math.radians(az_deg), math.radians(el_deg)
        cam.location = tgt + Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el))) * dist
        cam.rotation_euler = (tgt - cam.location).to_track_quat("-Z", "Y").to_euler()
        p = WORK_DIR / f"v2_macro_{tag}.png"
        scene.render.filepath = str(p)
        bpy.ops.render.render(write_still=True)
        return p

    face_tgt = Vector((0.0, lm["eye_mid"][1], 0.5 * (lm["eye_mid"][2] + lm["chin"][2]) + 0.012))
    eyes_tgt = Vector((0.0, lm["eye_mid"][1], lm["eye_mid"][2] - 0.008))
    front_arm_tgt = Vector((0.28, -0.02, 1.32))
    back_tricep_tgt = Vector((0.24, 0.03, 1.34))

    with GpuBakeSlot(worker_name=WORKER, max_slots=2):
        p_face = _shoot("01_face_front", face_tgt, 0.27, 0.0, 2.0, 768)
        p_eyes = _shoot("02_eyes_macro", eyes_tgt, 0.115, 0.0, 1.0, 768)
        p_arms = _shoot("03_front_bicep_hand", front_arm_tgt, 0.72, 24.0, 6.0, 768)
        p_back = _shoot("04_back_tricep_horseshoe", back_tricep_tgt, 0.64, 152.0, 8.0, 768)

    # Also save standalone front face macro into qa_renders for parity
    qa_macro = PART_DIR / "qa_renders" / "BodyFace_face_macro.png"
    qa_macro.parent.mkdir(parents=True, exist_ok=True)
    Image.open(p_face).save(qa_macro)

    # Stitch 2x2 labeled macro sheet -> parts/BodyFace/renders/v2_face_arms_macro.png
    res = 768
    pad, hdr = 14, 32
    sheet = Image.new("RGB", (res * 2 + pad * 3, (res + hdr) * 2 + pad * 3), (18, 20, 26))
    dr = ImageDraw.Draw(sheet)
    panels = [
        (p_face, "V3 MetaHuman 4K Face + Feathered #6A4226 Stubble (85mm)"),
        (p_eyes, "V3 MetaHuman Eyes + 95-Island Lashes + Brow Scar Macro"),
        (p_arms, "V3 Chiseled Front Bicep/Deltoid/Veins + Clean Hand"),
        (p_back, "V3 Chiseled Back Tricep Horseshoe + Tendon Plate"),
    ]
    for idx, (sp, lbl) in enumerate(panels):
        c, r = idx % 2, idx // 2
        x0 = pad + c * (res + pad)
        y0 = pad + r * (res + hdr + pad)
        dr.rectangle([x0, y0, x0 + res, y0 + hdr], fill=(32, 36, 46))
        dr.text((x0 + 12, y0 + 9), lbl, fill=(235, 238, 245))
        sheet.paste(Image.open(sp).convert("RGB").resize((res, res), Image.LANCZOS), (x0, y0 + hdr))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_path)
    print(f"=== [V2 FACE+ARMS MACRO DONE] {out_path} ===", flush=True)


# ---------------------------------------------------------------------------------------------
# Manifest Writer (module_manifest.schema.json v1.0.0)
# ---------------------------------------------------------------------------------------------
def write_manifest(tex_paths: Dict[str, Path], eye_p: Path, lash_p: Path, hashes: Dict) -> Path:
    mp = PART_DIR / "manifest.json"
    old = json.loads(mp.read_text(encoding="utf-8")) if mp.is_file() else {}
    mannequin_sha = hashes.get("mannequin_sha256") or hashes.get("mannequin_canonical.blend", "")
    bible_sha = hashes.get("bible_sha256") or hashes.get("lookdev_bible.json", "")

    manifest = {
        "schema_version": "1.0.0",
        "module_id": "BodyFace",
        "worker": WORKER,
        "mesh_type": "SK",
        "blend_path": "art/experiments/beowulf-swarm/parts/BodyFace/export/BodyFace.blend",
        "object_name": "SK_BodyFace",
        "material_slots": [
            {
                "slot_index": 0,
                "bible_material_id": "MAT_Head_Skin",
                "baked_textures": {
                    "base_color": rel_repo(tex_paths["head_base_color"]),
                    "normal_dx": rel_repo(tex_paths["head_normal_dx"]),
                    "roughness": rel_repo(tex_paths["head_roughness"]),
                    "ao": rel_repo(tex_paths["head_ao"]),
                    "cavity": rel_repo(tex_paths["head_cavity"]),
                },
            },
            {
                "slot_index": 1,
                "bible_material_id": "MAT_Body_Skin",
                "baked_textures": {
                    "base_color": rel_repo(tex_paths["body_base_color"]),
                    "normal_dx": rel_repo(tex_paths["body_normal_dx"]),
                    "roughness": rel_repo(tex_paths["body_roughness"]),
                    "ao": rel_repo(tex_paths["body_ao"]),
                    "cavity": rel_repo(tex_paths["body_cavity"]),
                },
            },
        ],
        "attachment": {"mode": "leader_body"},
        "hide_body_zones": [],
        "input_hashes": {
            "mannequin_sha256": mannequin_sha,
            "bible_sha256": bible_sha,
            "source_sha256": sha256_file(PART_DIR / "source" / "neutral_face_front.png"),
            "script_sha256": sha256_file(Path(__file__).resolve()),
        },
        "validation": old.get("validation") or {
            "passed": False,
            "tris": 27146,
            "non_manifold_edges": 0,
            "ngons": 0,
            "max_uv_stretch": 0.0,
            "max_penetration_mm": 0.0,
        },
        "extra_objects": {
            "SK_Eye_L": {"material": "MAT_Eye_Cornea", "base_color": rel_repo(eye_p)},
            "SK_Eye_R": {"material": "MAT_Eye_Cornea", "base_color": rel_repo(eye_p)},
            "SK_EyeShell": {"material": "MAT_EyeShell"},
            "SK_EyeEdge": {"material": "MAT_EyeEdge"},
            "SK_Eyelashes": {"material": "MAT_Eyelashes", "alpha": rel_repo(lash_p)},
        },
    }
    mp.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    try:
        import jsonschema
        schema = json.loads((REPO / "tools/art/modular-swarm/schema/module_manifest.schema.json").read_text(encoding="utf-8"))
        jsonschema.validate(manifest, schema)
        print("  [Manifest] SCHEMA OK:", mp, flush=True)
    except Exception as exc:
        print("  [Manifest] schema check note:", exc, flush=True)
    return mp


def main() -> None:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    ap = argparse.ArgumentParser(description="V2 MetaHuman BodyFace 4K baker & builder")
    ap.add_argument("--skin-hex", default="#C99E80")
    ap.add_argument("--eye-hex", default="#5A7485")
    ap.add_argument("--brow-hex", default="#7D4B28")
    ap.add_argument("--res", type=int, default=4096)
    ap.add_argument("--force-rebake", action="store_true")
    ap.add_argument("--skip-macro", action="store_true")
    args = ap.parse_args(argv)

    for d in (EXPORT_DIR, TEX_DIR, RENDERS_DIR, WORK_DIR):
        d.mkdir(parents=True, exist_ok=True)

    lm = json.loads((CONTRACT / "landmarks.json").read_text(encoding="utf-8"))
    bible = json.loads((CONTRACT / "lookdev_bible.json").read_text(encoding="utf-8"))
    hashes = json.loads((CONTRACT / "contract_hashes.json").read_text(encoding="utf-8"))
    man_sha = (hashes.get("mannequin_sha256") or hashes.get("mannequin_canonical.blend", "v2"))[:12]

    # 1. Open frozen V2 MetaHuman mannequin & append 252K sculpted Beowulf_MetaHuman_HP
    bpy.ops.wm.open_mainfile(filepath=str(CONTRACT / "mannequin_canonical.blend"))
    scene = bpy.context.scene
    setup_cycles_gpu(scene)

    # Strip clearance shells & scalp from deliverable scene
    for o in list(bpy.data.objects):
        if o.name == "Mannequin_Scalp" or any(c.name == "COL_ClearanceShells" for c in o.users_collection):
            bpy.data.objects.remove(o, do_unlink=True)
    shells = bpy.data.collections.get("COL_ClearanceShells")
    if shells:
        bpy.data.collections.remove(shells)

    body_obj = bpy.data.objects["Mannequin_Body"]
    body_obj.name = "SK_BodyFace"
    body_obj.data.name = "SK_BodyFace"

    # Append 252K HP sculpt temporarily for isolated 4K Slot 0 & Slot 1 Cycles OptiX bakes
    hp_blend = MH_EXPORT / "MetaHuman_Beowulf_HP.blend"
    with bpy.data.libraries.load(str(hp_blend), link=False) as (df, dt):
        dt.objects = [n for n in df.objects if n == "Beowulf_MetaHuman_HP"]
    hp_obj = dt.objects[0]
    scene.collection.objects.link(hp_obj)

    bk_head = bake_slot_4k_passes(scene, body_obj, hp_obj, 0, "head", args.res, man_sha, args.force_rebake)
    bk_body = bake_slot_4k_passes(scene, body_obj, hp_obj, 1, "body", args.res, man_sha, args.force_rebake)

    # Remove temporary HP object immediately after baking
    bpy.data.objects.remove(hp_obj, do_unlink=True)

    # 2. Synthesize 4K Head & Body PBR textures + 2K Eye + 1K Per-Island Eyelashes
    portrait, p_alpha, p_stats = prepare_portrait(PART_DIR / "source" / "neutral_face_front.png", args.brow_hex)
    skin_res = build_head_and_body_textures(bk_head, bk_body, lm, portrait, p_alpha, p_stats, args.skin_hex, args.brow_hex, args.res)
    del bk_head, bk_body

    eye_p = TEX_DIR / "T_Eye_BaseColor.png"
    lash_p = TEX_DIR / "T_Eyelashes_Alpha.png"
    generate_metahuman_eye_texture(eye_p, iris_hex=args.eye_hex, res=2048)

    # Rename MetaHuman eye & lash objects to clean SK_* deliverables
    rename_map = {
        "Mannequin_Eye_L": "SK_Eye_L",
        "Mannequin_Eye_R": "SK_Eye_R",
        "Mannequin_EyeShell": "SK_EyeShell",
        "Mannequin_EyeEdge": "SK_EyeEdge",
        "Mannequin_Eyelashes": "SK_Eyelashes",
    }
    objs = {}
    for old_n, new_n in rename_map.items():
        o = bpy.data.objects.get(old_n)
        if o is None:
            raise RuntimeError(f"Expected MetaHuman object '{old_n}' missing from mannequin_canonical.blend")
        o.name = new_n
        o.data.name = new_n
        objs[new_n] = o

    n_lash_islands = generate_metahuman_eyelash_texture(objs["SK_Eyelashes"], lash_p, res=1024)

    # 3. Wire live Cycles Principled materials (packed textures, preserving exact 2 slots on SK_BodyFace!)
    tp = skin_res["paths"]
    m_head = make_skin_material("MAT_Head_Skin", tp["head_base_color"], tp["head_roughness"], tp["head_normal_dx"], bible["materials"]["MAT_Head_Skin"])
    m_body = make_skin_material("MAT_Body_Skin", tp["body_base_color"], tp["body_roughness"], tp["body_normal_dx"], bible["materials"]["MAT_Body_Skin"])
    m_eye = make_eye_material(eye_p)
    m_shell = make_wet_glass_material("MAT_EyeShell", alpha_val=0.06, rough_val=0.01)
    m_edge = make_wet_glass_material("MAT_EyeEdge", alpha_val=0.14, rough_val=0.04)
    m_lash = make_eyelash_material(lash_p)

    # Replace slot 0 & slot 1 materials IN-PLACE so per-face material_index assignments stay 100% intact!
    body_obj.data.materials[0] = m_head
    body_obj.data.materials[1] = m_body

    for n, m in (
        ("SK_Eye_L", m_eye),
        ("SK_Eye_R", m_eye),
        ("SK_EyeShell", m_shell),
        ("SK_EyeEdge", m_edge),
        ("SK_Eyelashes", m_lash),
    ):
        objs[n].data.materials.clear()
        objs[n].data.materials.append(m)

    # Clean orphan data blocks
    for m in list(bpy.data.materials):
        if m.users == 0:
            bpy.data.materials.remove(m)
    for im in list(bpy.data.images):
        if im.users == 0:
            bpy.data.images.remove(im)

    out_blend = EXPORT_DIR / "BodyFace.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend), relative_remap=True)
    print(f"=== [V2 BODYFACE EXPORT SAVED] {out_blend} ===", flush=True)

    # 4. Write manifest.json + build_report_v2.json
    write_manifest(tp, eye_p, lash_p, hashes)

    summary = {
        "version": "v2_metahuman_ue5",
        "blend": rel_repo(out_blend),
        "objects": {
            "SK_BodyFace": {
                "tris": sum(max(1, len(p.vertices) - 2) for p in body_obj.data.polygons),
                "slot0_tris": sum(max(1, len(p.vertices) - 2) for p in body_obj.data.polygons if p.material_index == 0),
                "slot1_tris": sum(max(1, len(p.vertices) - 2) for p in body_obj.data.polygons if p.material_index == 1),
                "materials": [m.name for m in body_obj.data.materials],
            },
            **{n: {"tris": sum(max(1, len(p.vertices) - 2) for p in o.data.polygons), "material": o.data.materials[0].name} for n, o in objs.items()},
        },
        "skin_metrics": {k: v for k, v in skin_res.items() if k != "paths"},
        "lash_islands_painted": n_lash_islands,
        "textures": {
            **{k: rel_repo(v) for k, v in tp.items()},
            "eye_base_color": rel_repo(eye_p),
            "eyelashes_alpha": rel_repo(lash_p),
        },
    }
    (WORK_DIR / "build_report_v2.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary["objects"], indent=1), flush=True)

    # 5. Render dual close-up Cycles macro check (Face+Eyes+Lashes + Muscular Arms)
    if not args.skip_macro:
        render_v2_face_arms_macro(out_blend, lm, RENDERS_DIR / "v2_face_arms_macro.png")


if __name__ == "__main__":
    main()
