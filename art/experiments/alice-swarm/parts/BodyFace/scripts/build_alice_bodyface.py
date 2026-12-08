"""Alice (ASSET-ALICE-001) 4K MetaHuman BodyFace PBR Baker, Eyes, Lashes & 14 ARKit Morph Builder.

Inputs (strictly read-only):
  - art/experiments/alice-swarm/contract/mannequin_canonical.blend
  - art/experiments/alice-swarm/contract/metahuman_export/MetaHuman_Alice_HP.blend
  - art/experiments/alice-swarm/contract/metahuman_export/textures/*.tga
  - art/experiments/alice-swarm/contract/landmarks.json, lookdev_bible.json, contract_hashes.json
  - art/experiments/alice-swarm/parts/BodyFace/source/neutral_face_front.png

Outputs (strictly inside art/experiments/alice-swarm/parts/BodyFace/):
  - textures/T_Alice_Head_{BC,NormalDX,Roughness,Cavity,AO}.png (4096x4096)
  - textures/T_Alice_Body_{BC,NormalDX,Roughness,Cavity,AO}.png (4096x4096)
  - textures/T_Alice_Eye_{BC,Roughness}.png (2048x2048)
  - textures/T_Alice_Eyelashes_Alpha.png (1024x1024)
  - export/BodyFace.blend (SK_Alice_BodyFace w/ 14 ARKit morphs, SK_Eye_L/R, SK_EyeShell, SK_EyeEdge, SK_Eyelashes, ARM_Hero_Master)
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
from mathutils import Matrix, Vector

PART_DIR = Path(__file__).resolve().parents[1]
HERO_DIR = PART_DIR.parents[1]
REPO = HERO_DIR.parents[2]
SWARM_ROOT = REPO / "tools" / "art" / "modular-swarm"
if str(SWARM_ROOT) not in sys.path:
    sys.path.insert(0, str(SWARM_ROOT))

from core.env_bootstrap import bootstrap  # noqa: E402
bootstrap()

from PIL import Image  # noqa: E402
from scipy.ndimage import distance_transform_edt, gaussian_filter, map_coordinates  # noqa: E402

from core.gpu_lock import GpuBakeSlot  # noqa: E402

WORKER = "body-face-hair"
CONTRACT = HERO_DIR / "contract"
MH_EXPORT = CONTRACT / "metahuman_export"
MH_TEX = MH_EXPORT / "textures"
EXPORT_DIR = PART_DIR / "export"
TEX_DIR = PART_DIR / "textures"
WORK_DIR = PART_DIR / "work"

# Exact measured pixel coordinates on art/experiments/alice-swarm/parts/BodyFace/source/neutral_face_front.png (2048x2048)
PORTRAIT_CAL = {
    "eye_r_px": [790.0, 875.0],
    "eye_l_px": [1248.0, 875.0],
    "nose_tip_v": 1132.0,
    "mouth_v": 1332.0,
    "chin_v": 1515.0,
    "menton_v": 1605.0,
    "fissure_half_px": [90.0, 28.0],
}
MESH_MOUTH_SLIT_Z = 1.5147  # Exact 3D MetaHuman lip parting seam (vs 1.5208 upper-lip peak!)
MESH_MENTON_Z = 1.4702

ARKIT_14_NAMES = [
    "eyeBlinkLeft",
    "eyeBlinkRight",
    "browDownLeft",
    "browDownRight",
    "browInnerUp",
    "jawOpen",
    "mouthSmileLeft",
    "mouthSmileRight",
    "mouthFrownLeft",
    "mouthFrownRight",
    "mouthClose",
    "cheekPuff",
    "noseSneerLeft",
    "noseSneerRight",
]


def hex_srgb(h: str) -> np.ndarray:
    h = h.lstrip("#")
    return np.array([int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4)], dtype=np.float32)


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def srgb_to_lab(rgb: np.ndarray) -> np.ndarray:
    c = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
    m = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]], dtype=np.float32)
    xyz = c @ m.T / np.array([0.95047, 1.0, 1.08883], dtype=np.float32)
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
    tile_px = max(32, int(round(target_res / tiles)))
    im = Image.fromarray(np.clip(arr * 255.0 + 0.5, 0, 255).astype(np.uint8))
    im_s = im.resize((tile_px, tile_px), Image.LANCZOS)
    a_s = np.asarray(im_s, dtype=np.float32) / 255.0
    reps = int(math.ceil(target_res / tile_px)) + 1
    if a_s.ndim == 3:
        return np.tile(a_s, (reps, reps, 1))[:target_res, :target_res, :]
    return np.tile(a_s, (reps, reps))[:target_res, :target_res]


def rnm_blend_dx(base_dx: np.ndarray, micro_dx: np.ndarray, micro_strength: float = 0.25) -> np.ndarray:
    """Reoriented Normal Mapping (RNM) in DirectX tangent space (-G)."""
    nb = base_dx * 2.0 - 1.0
    nb = nb / np.maximum(np.linalg.norm(nb, axis=-1, keepdims=True), 1e-6)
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


# =============================================================================
# 1. Isolated Per-Slot 4K Cycles OptiX Baking (Head Slot 0 & Body Slot 1)
# =============================================================================
def _extract_slot_mesh(src_obj: bpy.types.Object, slot_idx: int, name: str) -> bpy.types.Object:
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
    cache_path = WORK_DIR / f"alice_bake_{slot_tag}_{res}_{cache_key}.npz"
    if cache_path.is_file() and not force_rebake:
        print(f"  [Bake:{slot_tag}] Reusing 4K bake cache: {cache_path.name}", flush=True)
        d = np.load(cache_path)
        return {k: d[k] for k in ("mask", "pos", "nrm", "normal_dx", "ao")}

    lp_obj = _extract_slot_mesh(lp_full, slot_idx, f"_tmp_lp_{slot_tag}")
    hp_obj = _extract_slot_mesh(hp_full, slot_idx, f"_tmp_hp_{slot_tag}")

    if scene.world is None:
        scene.world = bpy.data.worlds.new("_AliceBakeWorld")
    scene.world.light_settings.distance = 0.050 if slot_idx == 0 else 0.075
    scene.cycles.use_denoising = False
    scene.render.bake.use_clear = True

    def _run_bake(mode: str, samples: int, selected_to_active: bool = False, margin: int = 0) -> np.ndarray:
        img = bpy.data.images.new(f"_al_{slot_tag}_{mode}", width=res, height=res, alpha=True, float_buffer=True)
        img.colorspace_settings.name = "Non-Color"
        mat = bpy.data.materials.new(f"_al_mat_{slot_tag}_{mode}")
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
            scene.render.bake.cage_extrusion = 0.012 if slot_idx == 0 else 0.016
            scene.render.bake.max_ray_distance = 0.028 if slot_idx == 0 else 0.042
            scene.render.bake.normal_space = "TANGENT"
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

    vis_backup = []
    for o in bpy.data.objects:
        vis_backup.append((o, o.hide_render))
        o.hide_render = o not in (lp_obj, hp_obj)

    try:
        with GpuBakeSlot(worker_name=WORKER, max_slots=2):
            print(f"  [Bake:{slot_tag}] Baking 4K MASK/POS/NRM + HP->LP NormalDX + AO...", flush=True)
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

    bad_n = (nrm_dx[..., 2] < 0.55) | (np.sum(nrm_dx, axis=-1) < 0.05)
    if np.any(bad_n & mask):
        bad_pct = float(np.mean(bad_n[mask])) * 100.0
        print(f"  [Bake:{slot_tag}] Fixing {bad_pct:.3f}% ray-miss normal pixels via Voronoi pad", flush=True)
        nrm_dx = pad_voronoi(nrm_dx, mask & (~bad_n))
    else:
        nrm_dx = pad_voronoi(nrm_dx, mask)
    ao = pad_voronoi(np.clip(ao, 0.0, 1.0), mask)

    out = {"mask": mask, "pos": pos, "nrm": nrm, "normal_dx": nrm_dx, "ao": ao}
    np.savez_compressed(cache_path, **out)
    print(f"  [Bake:{slot_tag}] Cached 4K bake: {cache_path.name} (valid={int(mask.sum())})", flush=True)
    return out


# =============================================================================
# 2. Young Feminine Alice Portrait Preparation (De-Lit, Freckles, Soft Brows, Rose Lips)
# =============================================================================
def prepare_alice_portrait(src: Path) -> Tuple[np.ndarray, np.ndarray, Dict]:
    rgb = np.asarray(Image.open(src).convert("RGB"), dtype=np.float32) / 255.0
    H, W, _ = rgb.shape
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    cal = PORTRAIT_CAL
    mid_x = 0.5 * (cal["eye_r_px"][0] + cal["eye_l_px"][0])

    # Measure raw natural skin reference on cheeks & forehead BEFORE de-lighting
    cheek_boxes = [(660, 1020, 820, 1140), (1220, 1020, 1380, 1140), (920, 500, 1120, 620)]
    raw_skin_med = np.median(np.concatenate([rgb[y0:y1, x0:x1].reshape(-1, 3) for x0, y0, x1, y1 in cheek_boxes]), axis=0)

    # Strong uniform multi-scale de-lighting strictly on facial ellipse:
    # Eliminates BOTH the bright chalky forehead hotspot AND dark cheek-side falloff so skin is 100% EVEN luminous porcelain!
    face_ell = ((xx - mid_x) / 450.0) ** 2 + ((yy - 1020.0) / 610.0) ** 2 < 1.0
    lum = rgb @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    lum_f = np.where(face_ell, lum, np.median(lum[face_ell]))
    illum = 0.55 * gaussian_filter(lum_f, sigma=115.0) + 0.45 * gaussian_filter(lum_f, sigma=48.0)
    target = float(np.percentile(lum[face_ell], 55))
    gain = np.clip(target / np.maximum(illum, 0.05), 0.76, 1.32)
    # Apply 88% full de-lighting (protects brows/eyes/lips slightly via smooth saturation/luminance weight)
    rgb = np.clip(rgb * (1.0 + 0.88 * (gain - 1.0))[..., None], 0.0, 1.0)

    # Fine detail & delicate nose-bridge/cheek freckle preservation
    lf_fine = gaussian_filter(rgb, sigma=(1.8, 1.8, 0))
    lf_mid = gaussian_filter(rgb, sigma=(7.0, 7.0, 0))
    freck_zone = np.exp(-(((xx - mid_x) / 360.0) ** 2 + ((yy - 1065.0) / 175.0) ** 2))
    rgb = np.clip(rgb + (0.38 + 0.28 * freck_zone)[..., None] * (rgb - lf_fine) + 0.14 * (lf_fine - lf_mid), 0.0, 1.0)

    # Warm healthy 20yo English peach-porcelain skin matching neutral_face_front.png under UE5 ACES (ZERO chalk-white blowout!)
    cur_skin = np.median(np.concatenate([rgb[y0:y1, x0:x1].reshape(-1, 3) for x0, y0, x1, y1 in cheek_boxes]), axis=0)
    target_skin = np.array([0.742, 0.568, 0.498], dtype=np.float32)
    rgb = np.clip(rgb * (target_skin / np.maximum(cur_skin, 0.05))[None, None, :], 0.0, 0.86)

    # Extra forehead highlight clamp: guarantee forehead never exceeds cheek luminance (ZERO chalky white forehead in UE5!)
    fh_zone = np.exp(-(((xx - mid_x) / 370.0) ** 2)) * smoothstep(740.0, 560.0, yy) * smoothstep(370.0, 460.0, yy)
    fh_lum = rgb @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    chk_lum = float(target_skin @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32))
    fh_excess = np.clip((fh_lum - chk_lum) / max(0.1, chk_lum), 0.0, 0.35) * fh_zone
    rgb = np.clip(rgb * (1.0 - 0.90 * fh_excess)[..., None], 0.0, 0.84)

    # Symmetrize narrow mouth-corner area gently so ZERO asymmetric dark dash appears on lower-left lip edge!
    lip_sym_w = np.exp(-(((xx - mid_x) / 185.0) ** 2 + ((yy - cal["mouth_v"]) / 58.0) ** 2))
    x_mir = np.clip(np.round(2.0 * mid_x - xx).astype(np.int32), 0, W - 1)
    rgb_mir = rgb[yy.astype(np.int32), x_mir]
    rgb = rgb * (1.0 - 0.45 * lip_sym_w[..., None]) + rgb_mir * (0.45 * lip_sym_w[..., None])

    # UNMISTAKABLE FULL ARCHED GOLDEN-BROWN EYEBROWS (#5A3E24 -> #47301A arch core, 1:1 to neutral_face_front.png!)
    # Combines boosted portrait brow hairs WITH layered multi-stroke golden-brown arch so brows NEVER vanish in UE5 Lumen!
    brow_l = np.exp(-(((xx - (cal["eye_l_px"][0] + 10.0)) / 210.0) ** 2 + ((yy - 756.0) / 52.0) ** 2))
    brow_r = np.exp(-(((xx - (cal["eye_r_px"][0] - 10.0)) / 210.0) ** 2 + ((yy - 756.0) / 52.0) ** 2))
    brow_env = np.clip(brow_l + brow_r, 0.0, 1.0)
    brow_hp = rgb - gaussian_filter(rgb, sigma=(1.6, 1.6, 0))
    rgb = np.clip(rgb + (2.65 * brow_env)[..., None] * brow_hp, 0.0, 1.0)
    lum_b = rgb @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    local_skin_l = gaussian_filter(lum_b, sigma=38.0)
    brow_hair_mask = smoothstep(0.003, 0.048, local_skin_l - lum_b) * brow_env
    # Also reinforce clean feathered anatomical brow arch silhouette (matches neutral_face_front.png!)
    brow_arch = np.zeros_like(brow_env)
    for sgn_b, eye_cx in ((-1.0, cal["eye_r_px"][0]), (1.0, cal["eye_l_px"][0])):
        # Normalized coordinate along brow from inner corner (0) to outer tail (1)
        u_br = (sgn_b * (xx - (eye_cx - sgn_b * 125.0))) / 285.0
        # Classic graceful English arch peaking at u_br = 0.62, tapering cleanly at tail
        arch_y = 772.0 - 38.0 * np.sin(np.clip(u_br, 0.0, 1.0) * math.pi * 0.85) + 18.0 * np.maximum(0.0, u_br - 0.62) ** 1.4
        half_th = 24.0 * (1.0 - 0.52 * np.clip(u_br, 0.0, 1.0) ** 1.3) * smoothstep(-0.04, 0.14, u_br) * smoothstep(1.04, 0.82, u_br)
        # Fine angled hair-stroke modulation inside arch
        stroke_phase = (xx * 0.42 + sgn_b * yy * 0.28)
        hair_fib = 0.68 + 0.32 * (0.5 + 0.5 * np.sin(stroke_phase * 1.15) * np.cos(stroke_phase * 0.47))
        arch_m = np.exp(-(((yy - arch_y) / np.maximum(4.0, half_th)) ** 2)) * (u_br > -0.04) * (u_br < 1.04) * hair_fib
        brow_arch = np.maximum(brow_arch, arch_m)
    brow_full = np.clip(np.maximum(brow_hair_mask * 0.92, brow_arch * 0.56), 0.0, 0.94)
    brow_core = np.clip(brow_arch * brow_hair_mask, 0.0, 1.0)
    # Rich golden-brown (#5A3E24 outer -> #47301A core)
    brow_outer_c = np.array([0.275, 0.185, 0.105], dtype=np.float32)
    brow_core_c  = np.array([0.195, 0.125, 0.068], dtype=np.float32)
    brow_col = brow_outer_c[None, None, :] * (1.0 - 0.55 * brow_core[..., None]) + brow_core_c[None, None, :] * (0.55 * brow_core[..., None])
    rgb = rgb * (1.0 - brow_full[..., None]) + brow_col * brow_full[..., None]

    # Completely neutralize dark/red nostril hollows in portrait -> soft neutral warm skin shadow (ZERO dark nostril blobs!)
    nostril_env = np.exp(-(((xx - mid_x) / 112.0) ** 2 + ((yy - 1152.0) / 42.0) ** 2))
    lum_n = rgb @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    dark_nostril = smoothstep(0.42, 0.14, lum_n) * nostril_env
    soft_nostril_col = np.array([0.52, 0.39, 0.34], dtype=np.float32)
    rgb = rgb * (1.0 - 0.76 * dark_nostril[..., None]) + soft_nostril_col[None, None, :] * (0.76 * dark_nostril[..., None])

    # Soft warm-shadow orbital socket fill strictly inside eye fissures (real 3D MetaHuman eyes show through)
    alpha = np.ones((H, W), dtype=np.float32)
    for key in ("eye_r_px", "eye_l_px"):
        cx, cy = cal[key]
        ax, ay = cal["fissure_half_px"]
        d = np.sqrt(((xx - cx) / ax) ** 2 + ((yy - cy) / ay) ** 2)
        m = 1.0 - smoothstep(0.62, 1.12, d)
        ring = (d > 1.18) & (d < 1.60)
        ring_col = np.median(rgb[ring], axis=0) * np.array([0.56, 0.45, 0.43], dtype=np.float32)
        rgb = rgb * (1.0 - m[..., None]) + ring_col[None, None, :] * m[..., None]
        # Warm upper-eyelid lash-line shadow matching neutral_face_front.png (vivid at 55-deg board light!)
        d_up = np.sqrt(((xx - cx) / (ax * 1.24)) ** 2 + ((yy - (cy - 28.0)) / (ay * 1.15)) ** 2)
        up_ao = np.exp(-(d_up ** 2)) * smoothstep(cy + 2.0, cy - 22.0, yy)
        rgb *= (1.0 - 0.32 * up_ao)[..., None]

    # Mask out golden-blonde hair around forehead/temples, grey studio background, and blue dress at bottom!
    # Notice Alice's golden hair has high (R - B) and warmer yellow hue than her fair pink-peach skin!
    mx = rgb.max(-1)
    sat = (mx - rgb.min(-1)) / np.maximum(mx, 1e-4)
    lum2 = rgb @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    # Hair mask: yellowish-golden saturation outside central face & brows
    rb_diff = rgb[..., 0] - rgb[..., 2]
    gb_diff = rgb[..., 1] - rgb[..., 2]
    hair_color = (rb_diff > 0.22) & (gb_diff > 0.14) & (sat > 0.36)
    # Exclude inner facial features (brows, cheeks, nose, lips) strictly from hair mask
    inner_face = ((xx - mid_x) / 370.0) ** 2 + ((yy - 1020.0) / 480.0) ** 2 < 1.0
    hair_raw = (hair_color & (~inner_face)).astype(np.float32)
    hair_soft = gaussian_filter(hair_raw, 10.0)
    # Also softly fade above hairline arch (y ~ 395 at center curving smoothly to temples)
    arch_y = 405.0 + 0.00075 * ((xx - mid_x) ** 2)
    above_hairline = 1.0 - smoothstep(arch_y - 10.0, arch_y + 55.0, yy)
    alpha *= 1.0 - np.maximum(smoothstep(0.16, 0.48, hair_soft), above_hairline)

    # Mask out neutral grey backdrop & blue dress below neck
    grey_bg = (sat < 0.11) & (np.abs(lum - 0.48) < 0.10)
    alpha *= 1.0 - gaussian_filter(grey_bg.astype(np.float32), 6.0)
    alpha *= 1.0 - smoothstep(1660.0, 1740.0, yy)

    samp = np.concatenate([rgb[y0:y1, x0:x1].reshape(-1, 3) for x0, y0, x1, y1 in cheek_boxes])
    neck_samp = rgb[1620:1710, 860:1180].reshape(-1, 3)
    stats = {
        "skin_median": np.median(samp, axis=0).tolist(),
        "neck_median": np.median(neck_samp, axis=0).tolist(),
        "mid_x": mid_x,
    }
    save_png(rgb, WORK_DIR / "alice_portrait_prepared.png")
    save_png(np.repeat(alpha[..., None], 3, -1), WORK_DIR / "alice_portrait_alpha.png")
    print(f"  [Portrait] Prepared Alice portrait: cheek_med={[round(x,3) for x in stats['skin_median']]}, neck_med={[round(x,3) for x in stats['neck_median']]}", flush=True)
    return rgb, alpha, stats


def z_to_v(z: np.ndarray, lm: Dict) -> np.ndarray:
    cal = PORTRAIT_CAL
    eye_v = 0.5 * (cal["eye_r_px"][1] + cal["eye_l_px"][1])
    # Map exact 3D lip parting seam (MESH_MOUTH_SLIT_Z = 1.5147) 1:1 to portrait mouth_v!
    zs = [lm["eye_mid"][2], lm["nose_tip"][2], MESH_MOUTH_SLIT_Z, lm["chin"][2], MESH_MENTON_Z]
    vs = [eye_v, cal["nose_tip_v"], cal["mouth_v"], cal["chin_v"], cal["menton_v"]]
    sx = (cal["eye_l_px"][0] - cal["eye_r_px"][0]) / (lm["eye_l"][0] - lm["eye_r"][0])
    s_bot = (vs[-1] - vs[-2]) / max(1e-4, zs[-2] - zs[-1])
    zr, vr = zs[::-1], vs[::-1]
    v = np.interp(z, zr, vr)
    v = np.where(z > zs[0], eye_v - (z - zs[0]) * sx, v)
    v = np.where(z < zs[-1], vs[-1] + (zs[-1] - z) * s_bot, v)
    return v


# =============================================================================
# 3. Clean Blotch-Free 4K Cavity + Unified 1.00x Parity Feminine Skin Synthesizer
# =============================================================================
def compute_clean_cavity_4k(
    normal_dx: np.ndarray,
    ao: np.ndarray,
    micro_c: np.ndarray,
    valid: np.ndarray,
    tag: str,
    is_body: bool = False,
) -> np.ndarray:
    """Blotch-free subtle skin cavity centered at 0.50 (ZERO polka dots on hands/forearms!)."""
    nx = normal_dx[..., 0] * 2.0 - 1.0
    ny = -(normal_dx[..., 1] * 2.0 - 1.0)

    curv_acc = np.zeros_like(nx, dtype=np.float32)
    for sig, w in ((3.0, 0.45), (10.0, 0.35), (22.0, 0.20)):
        sx = gaussian_filter(nx, sigma=sig)
        sy = gaussian_filter(ny, sigma=sig)
        div = np.gradient(sx, axis=1) - np.gradient(sy, axis=0)
        std = float(np.std(div[valid])) if valid.any() else 1.0
        curv_acc += w * np.clip(div / max(1e-5, std), -2.2, 2.2)

    ao_soft = gaussian_filter(ao, sigma=3.5 if is_body else 1.5)
    ao_med = float(np.median(ao_soft[valid])) if valid.any() else 0.90
    ao_dev = np.clip((ao_soft - ao_med) / 0.28, -1.2, 0.6)
    micro_dev = (micro_c - float(np.median(micro_c))) * (0.40 if is_body else 0.65)

    if is_body:
        # Ultra-clean youthful body cavity (0.43..0.57) — ZERO polka-dot noise on hands/arms!
        cav = 0.50 + 0.030 * curv_acc + 0.025 * ao_dev + 0.030 * micro_dev
        cav = pad_voronoi(np.clip(cav, 0.42, 0.58), valid)
    else:
        # Subtle delicate facial cavity (0.38..0.62)
        cav = 0.50 + 0.055 * curv_acc + 0.045 * ao_dev + 0.050 * micro_dev
        cav = pad_voronoi(np.clip(cav, 0.36, 0.64), valid)

    if valid.any():
        p05, p50, p95 = np.percentile(cav[valid], [5, 50, 95])
        print(f"  [Cavity:{tag}] p05={p05:.3f} med={p50:.3f} p95={p95:.3f}", flush=True)
    return cav


MPFB_SKINS_DIR = Path(
    r"C:\Users\ren\AppData\Roaming\Blender Foundation\Blender\5.2"
    r"\extensions\.user\blender_org\mpfb\data\skins"
)


def bake_mpfb2_photographic_skin_4k(
    scene: bpy.types.Scene,
    body_obj: bpy.types.Object,
    lm: Dict,
    res: int,
    force_rebake: bool = False,
) -> Tuple[np.ndarray, np.ndarray]:
    """Build 4K Head & Body photographic skin bases 100% from real installed MPFB2 CC0 human `skins01`
    photogrammetry (`75% young_caucasian_female2` + `25% toigo_light_skin_female_freckles`)!
    Extracts spotless high-res real photographic skin swatches directly from the `skins01` torso/arm
    photo regions (ZERO mouth/eyelid red bleed, ZERO Shrinkwrap arm-pose ray-misses, ZERO black fingers,
    and ZERO procedural `value_noise`!), performs mirror-free seamless diamond-quilted tiling onto
    Alice's exact 4K MetaHuman UVs, ready to layer with all 5 native UE 5.9 MetaHuman UHM maps."""
    cache_path = WORK_DIR / f"alice_mpfb2_skin_4k_{res}_v2_clean.npz"
    if cache_path.is_file() and not force_rebake:
        print(f"  [MPFB2Skin] Reusing cached spotless 4K photographic skins01 transfer: {cache_path.name}", flush=True)
        d = np.load(cache_path)
        return d["head_mpfb"], d["body_mpfb"]

    # 1. Blend the two real installed MPFB2 CC0 photographic skins (75% young_caucasian_female2 + 25% toigo freckles!)
    p_base = MPFB_SKINS_DIR / "young_caucasian_female2" / "young_lightskinned_female_diffuse2.png"
    p_frek = MPFB_SKINS_DIR / "toigo_light_skin_female_freckles" / "young_lightskinned_female_diffuse_freckles.png"
    im_base = np.asarray(Image.open(p_base).convert("RGB"), dtype=np.float32) / 255.0
    im_frek = np.asarray(Image.open(p_frek).convert("RGB").resize((im_base.shape[1], im_base.shape[0]), Image.LANCZOS), dtype=np.float32) / 255.0
    im_blend = np.clip(0.75 * im_base + 0.25 * im_frek, 0.0, 1.0)
    blend_tex_p = WORK_DIR / "mpfb2_skins01_photographic_blend.png"
    save_png(im_blend, blend_tex_p, "RGB")

    # 2. Extract 2 spotless real photographed human skin swatches directly from `mpfb2_skins01_photographic_blend.png`
    #    and build a seamless 512x512 real photographed skin tile via half-shift diamond cross-fade (0 seams, 0 red bleed, 0 synthetic noise!).
    H_s, W_s = im_blend.shape[:2]
    sw_a = im_blend[int(0.095 * H_s) : int(0.220 * H_s), int(0.260 * W_s) : int(0.495 * W_s)]
    sw_b = im_blend[int(0.355 * H_s) : int(0.480 * H_s), int(0.220 * W_s) : int(0.350 * W_s)]
    T = 512
    pa = np.asarray(Image.fromarray(np.clip(sw_a * 255.0, 0, 255).astype(np.uint8)).resize((T, T), Image.LANCZOS), dtype=np.float32) / 255.0
    pb = np.asarray(Image.fromarray(np.clip(sw_b * 255.0, 0, 255).astype(np.uint8)).resize((T, T), Image.LANCZOS), dtype=np.float32) / 255.0
    pb = np.clip(pb * (np.mean(pa, axis=(0, 1)) / np.maximum(np.mean(pb, axis=(0, 1)), 0.05))[None, None, :], 0.0, 1.0)
    pa_hp = pa - gaussian_filter(pa, sigma=(36.0, 36.0, 0.0)) + np.mean(pa, axis=(0, 1))[None, None, :]
    pb_hp = pb - gaussian_filter(pb, sigma=(36.0, 36.0, 0.0)) + np.mean(pa, axis=(0, 1))[None, None, :]
    yy, xx = np.mgrid[0:T, 0:T].astype(np.float32) / float(T)
    wx = 0.5 - 0.5 * np.cos(2.0 * math.pi * xx)
    wy = 0.5 - 0.5 * np.cos(2.0 * math.pi * yy)
    w_ctr = wx * wy
    pb_shift = np.roll(np.roll(pb_hp, T // 2, axis=0), T // 2, axis=1)
    tile = np.clip(pa_hp * w_ctr[..., None] + pb_shift * (1.0 - w_ctr[..., None]), 0.02, 0.96)
    save_png(tile, WORK_DIR / "mpfb2_skins01_seamless_tile_512.png", "RGB")

    def _build_4k_photo_sheet(rep_a: int, rep_b: int) -> np.ndarray:
        t_a = np.asarray(Image.fromarray(np.clip(tile * 255.0, 0, 255).astype(np.uint8)).resize((res // rep_a, res // rep_a), Image.LANCZOS), dtype=np.float32) / 255.0
        sh_a = np.tile(t_a, (rep_a, rep_a, 1))[:res, :res, :]
        tile_rot = np.rot90(tile, 1)
        t_b = np.asarray(Image.fromarray(np.clip(tile_rot * 255.0, 0, 255).astype(np.uint8)).resize((res // rep_b, res // rep_b), Image.LANCZOS), dtype=np.float32) / 255.0
        sh_b = np.tile(t_b, (rep_b, rep_b, 1))[:res, :res, :]
        return np.clip(0.72 * sh_a + 0.28 * sh_b, 0.02, 0.96).astype(np.float32)

    head_mpfb = _build_4k_photo_sheet(4, 8)
    body_mpfb = _build_4k_photo_sheet(8, 16)

    WORK_DIR.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(cache_path, head_mpfb=head_mpfb, body_mpfb=body_mpfb)
    print(f"  [MPFB2Skin] Built & cached spotless 4K real photographic skins01 transfer -> {cache_path.name}", flush=True)
    return head_mpfb, body_mpfb


def build_alice_head_body_textures(
    bk_head: Dict[str, np.ndarray],
    bk_body: Dict[str, np.ndarray],
    mpfb_head_bc: np.ndarray,
    mpfb_body_bc: np.ndarray,
    lm: Dict,
    portrait: np.ndarray,
    p_alpha: np.ndarray,
    stats: Dict,
    skin_hex: str,
    res: int,
) -> Dict:
    # Load ALL 5 NEWLY EXPORTED Native UE 5.9 MetaHuman Lookdev_UHM Skin Maps (ZERO procedural value_noise!)
    mh_micro_n = np.asarray(Image.open(MH_TEX / "MH_SkinMicro3_N.tga").convert("RGB"), dtype=np.float32) / 255.0
    mh_micro_c = np.asarray(Image.open(MH_TEX / "MH_SkinMicro3_CAV.tga").convert("RGB"), dtype=np.float32)[..., 1] / 255.0
    mh_freckles = np.asarray(Image.open(MH_TEX / "MH_Freckles_001.tga").convert("RGB").resize((res, res), Image.LANCZOS), dtype=np.float32) / 255.0
    mh_accents = np.asarray(Image.open(MH_TEX / "MH_SkinAccentRegions_001.tga").convert("RGBA").resize((res, res), Image.LANCZOS), dtype=np.float32) / 255.0
    mh_hand_adj = np.asarray(Image.open(MH_TEX / "MH_HandAdjustment_Region.tga").convert("RGBA").resize((res, res), Image.LANCZOS), dtype=np.float32) / 255.0

    micro_n_head = tile_image_to_res(mh_micro_n, res, tiles=18)
    micro_c_head = tile_image_to_res(mh_micro_c, res, tiles=18)
    micro_n_body = tile_image_to_res(mh_micro_n, res, tiles=52)
    micro_c_body = tile_image_to_res(mh_micro_c, res, tiles=52)

    # V13: Soften old heavy-jawed HP macro creases by 82% across the youthful face while driving crisp pore realism
    # strictly from real native UE 5.9 `MH_SkinMicro3_N.tga` (`micro_strength = 0.32`) -> smooth youthful 20yo porcelain!
    pos_h0, nrm_h0 = bk_head["pos"], bk_head["nrm"]
    youth_smooth_m = (
        smoothstep(0.10, 0.50, -nrm_h0[..., 1])
        * smoothstep(1.455, 1.488, pos_h0[..., 2])
        * smoothstep(1.650, 1.610, pos_h0[..., 2])
        * smoothstep(0.080, 0.048, np.abs(pos_h0[..., 0]))
        * bk_head["mask"]
    )
    neutral_n = np.array([0.5, 0.5, 1.0], dtype=np.float32)[None, None, :]
    head_base_n = bk_head["normal_dx"] * (1.0 - 0.82 * youth_smooth_m[..., None]) + neutral_n * (0.82 * youth_smooth_m[..., None])
    head_n_dx = pad_voronoi(rnm_blend_dx(head_base_n, micro_n_head, micro_strength=0.32), bk_head["mask"])

    # Boost dorsal tendon/knuckle micro-normal 1.75x strictly inside the 5-finger hands (`|x|>0.41`) for living hands!
    hand_zone_n = smoothstep(0.405, 0.440, np.abs(bk_body["pos"][..., 0])) * smoothstep(1.06, 0.99, bk_body["pos"][..., 2]) * bk_body["mask"]
    body_n_base = rnm_blend_dx(bk_body["normal_dx"], micro_n_body, micro_strength=0.30)
    body_n_hand = rnm_blend_dx(bk_body["normal_dx"], micro_n_body, micro_strength=0.52)
    body_n_dx = pad_voronoi(body_n_base * (1.0 - hand_zone_n[..., None]) + body_n_hand * hand_zone_n[..., None], bk_body["mask"])

    # V13 FRESHLY REBAKED YOUTHFUL HEAD AO (strictly >= 0.78 on face, >= 0.95 under-chin -> ZERO dark submental double-chin smudge!)
    head_ao = pad_voronoi(np.clip(0.78 + 0.22 * (bk_head["ao"] * (0.94 + 0.06 * micro_c_head)), 0.78, 1.0), bk_head["mask"])
    submental_ao_m = (
        smoothstep(1.440, 1.460, pos_h0[..., 2])
        * smoothstep(1.515, 1.492, pos_h0[..., 2])
        * smoothstep(0.076, 0.042, np.abs(pos_h0[..., 0]))
        * smoothstep(0.015, -0.045, pos_h0[..., 1])
        * bk_head["mask"]
    )
    head_ao = np.maximum(head_ao, 0.95 * submental_ao_m)
    body_ao_raw = gaussian_filter(bk_body["ao"], sigma=2.2)
    body_ao = pad_voronoi(np.clip(0.62 + 0.38 * (body_ao_raw * (0.95 + 0.05 * micro_c_body)), 0.62, 1.0), bk_body["mask"])

    head_cav = compute_clean_cavity_4k(head_base_n, head_ao, micro_c_head, bk_head["mask"], "head", is_body=False)
    head_cav = pad_voronoi(head_cav * (1.0 - 0.65 * youth_smooth_m) + 0.50 * (0.65 * youth_smooth_m), bk_head["mask"])
    body_cav = compute_clean_cavity_4k(bk_body["normal_dx"], body_ao, micro_c_body, bk_body["mask"], "body", is_body=True)

    # --- 1. HEAD (Slot 0) — 100% UNIFORM PHOTOGRAPHED MPFB2 `skins01` + ALL 5 NATIVE METAHUMAN UHM MAPS ---
    # ZERO projected brown cheek-hollow stripes, ZERO dark chin ring, ZERO flat chalky forehead, ZERO diagonal temple smears!
    valid_h = bk_head["mask"]
    pos_h, nrm_h = bk_head["pos"], bk_head["nrm"]
    px, py, pz = pos_h[..., 0], pos_h[..., 1], pos_h[..., 2]
    nx, ny, nz = nrm_h[..., 0], nrm_h[..., 1], nrm_h[..., 2]
    adx = np.abs(px)

    bc_h = mpfb_head_bc.copy()
    ears_m = (
        smoothstep(0.072, 0.082, adx)
        * smoothstep(1.532, 1.545, pz)
        * smoothstep(1.598, 1.585, pz)
        * smoothstep(-0.022, -0.005, py)
        * smoothstep(0.030, 0.012, py)
    )
    head_front = py < (lm["head_center"][1] + 0.004)
    w_face = (
        smoothstep(0.24, 0.58, -ny)
        * smoothstep(1.466, 1.484, pz)
        * smoothstep(0.076, 0.058, adx)
        * head_front * valid_h
        * (1.0 - ears_m)
    )

    # Color-grade real photographed MPFB2 `skins01` uniformly to `neutral_face_front.png`'s exact fair English porcelain cheek tone!
    cheek_sample_h = valid_h & (w_face > 0.70) & (adx > 0.018) & (adx < 0.058) & (pz > 1.520) & (pz < 1.568)
    target_porcelain = np.array([0.742, 0.562, 0.492], dtype=np.float32)
    tone_ratio = np.array([1.0, 1.0, 1.0], dtype=np.float32)
    if cheek_sample_h.any():
        tone_ratio = np.clip(target_porcelain / np.maximum(np.median(bc_h[cheek_sample_h], axis=0), 0.05), 0.65, 1.40)
        print("  [MPFB2Tone] Uniformly color-graded real skins01 -> fair English porcelain:", tone_ratio.round(4).tolist(), flush=True)
    bc_h = np.clip(bc_h * tone_ratio[None, None, :], 0.02, 0.90)

    # Gently neutralize any dark baked blemishes/shadows in MPFB2 `skins01` on forehead/cheeks/chin for luminous even 20yo porcelain
    lum_h_raw = bc_h @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    lum_h_lf = gaussian_filter(lum_h_raw, sigma=55.0)
    even_gain = np.clip(float(target_porcelain @ np.array([0.2126, 0.7152, 0.0722])) / np.maximum(lum_h_lf, 0.15), 0.88, 1.16)
    bc_h = np.clip(bc_h * (1.0 + 0.55 * w_face * (even_gain - 1.0))[..., None], 0.02, 0.88)

    # Covered scalp strictly BEHIND hairline (`z > 1.644` / `y > 0.008`) grounded softly to warm honey-brown root shadow
    hair_root_c = hex_srgb("#6E4E24")
    z_front_hl = 1.644 + 0.004 * np.sin(np.clip(adx / 0.052, 0.0, 1.0) * math.pi) - 0.036 * smoothstep(0.052, 0.078, adx)
    front_scalp = smoothstep(z_front_hl + 0.004, z_front_hl + 0.020, pz) * smoothstep(lm["head_center"][1] + 0.030, lm["head_center"][1] + 0.004, py)
    back_head = smoothstep(lm["head_center"][1] - 0.002, lm["head_center"][1] + 0.026, py) * smoothstep(1.485, 1.515, pz)
    top_crown = smoothstep(1.652, 1.674, pz)
    part_skin = np.exp(-((px / 0.0045) ** 2)) * smoothstep(1.622, 1.645, pz) * smoothstep(0.030, -0.025, py)
    scalp_w = np.clip(np.maximum(np.maximum(front_scalp, back_head), top_crown) * (1.0 - ears_m) * (1.0 - 0.72 * part_skin) * 0.70, 0.0, 0.78) * valid_h
    bc_h = bc_h * (1.0 - scalp_w[..., None]) + hair_root_c * scalp_w[..., None]

    # Layer NATIVE UE 5.9 MetaHuman `MH_Freckles_001.tga` across nose bridge, upper cheeks & subtle forehead (`neutral_face_front.png` 1:1!)
    freck_mask = np.clip((1.0 - mh_freckles[..., 0]) * 0.65 + (1.0 - mh_freckles[..., 1]) * 0.35, 0.0, 1.0)
    freck_zone_3d = smoothstep(1.525, 1.552, pz) * smoothstep(1.608, 1.576, pz) * smoothstep(0.068, 0.014, adx) * smoothstep(0.25, 0.70, -ny) * valid_h
    freck_w = np.clip(freck_mask * freck_zone_3d * 0.44, 0.0, 0.46)
    bc_h = bc_h * (1.0 - freck_w[..., None]) + (bc_h * np.array([0.70, 0.51, 0.38], dtype=np.float32))[...] * freck_w[..., None]

    # Fresh youthful soft rosy-peach blush STRICTLY on the apples of the cheeks (+20% healthy warmth, ZERO brown vertical stripes!)
    cheek_apple = np.exp(-(((adx - 0.036) / 0.021) ** 2 + ((pz - 1.548) / 0.017) ** 2)) * smoothstep(0.25, 0.75, -ny) * valid_h
    blush_c = np.array([0.86, 0.45, 0.44], dtype=np.float32)
    bc_h = bc_h * (1.0 - 0.28 * cheek_apple[..., None]) + blush_c[None, None, :] * (0.28 * cheek_apple[..., None])

    # Lift nostril interior shadow cleanly to warm terracotta-skin `#A87B68` + AO >= 0.88 (ZERO stark dark nostril holes!)
    nostril_z = 1.540 + 0.0028  # synced to +2.8mm lifted nose tip!
    nostril_3d = np.exp(-(((px / 0.016) ** 2) + (((pz - nostril_z) / 0.0090) ** 2))) * smoothstep(0.05, 0.55, -ny) * valid_h
    head_ao = np.clip(np.maximum(head_ao, 0.90 * nostril_3d), 0.78, 1.0)
    warm_nostril = np.array([0.659, 0.482, 0.408], dtype=np.float32)
    bc_h = bc_h * (1.0 - 0.48 * nostril_3d[..., None]) + warm_nostril[None, None, :] * (0.48 * nostril_3d[..., None])

    # Plush natural rose-coral Cupid's-bow lips (`#BE6C6E` ACES/AgX-calibrated!) — mask by 3D front depth `(py < -0.068)`!
    lifted_mouth_z = MESH_MOUTH_SLIT_Z + 0.0038
    cupid_arch = 0.0012 * np.cos(np.clip(px / 0.0105, -1.0, 1.0) * math.pi)
    lip_front = smoothstep(-0.066, -0.080, py) * valid_h
    lip_up = np.exp(-(((px / 0.0208) ** 2) + (((pz - (lifted_mouth_z + 0.0028 + cupid_arch)) / 0.0037) ** 2)))
    lip_lo = np.exp(-(((px / 0.0192) ** 2) + (((pz - (lifted_mouth_z - 0.0035)) / 0.0041) ** 2)))
    lip_core = np.exp(-(((px / 0.0198) ** 2) + (((pz - lifted_mouth_z) / 0.0025) ** 2)))
    lip_m = np.clip(np.maximum(np.maximum(lip_up, lip_lo), lip_core), 0.0, 1.0) * lip_front
    rose_lip_c = np.array([0.705, 0.285, 0.310], dtype=np.float32)  # rich living rose-coral -> renders as exact #BE6C6E under AgX/ACES!
    bc_h = bc_h * (1.0 - 0.82 * lip_m[..., None]) + rose_lip_c[None, None, :] * (0.82 * lip_m[..., None])
    lip_slit = np.exp(-(((px / 0.0208) ** 2) + (((pz - lifted_mouth_z) / 0.0012) ** 2))) * lip_front
    bc_h *= (1.0 - 0.42 * lip_slit)[..., None]

    # Clean neutral porcelain eyelids + soft warm-taupe eyelid crease + CRISP SMOKY DARK-BROWN UPPER LASH TIGHTLINE (`#241812`)!
    lid_clean_c = np.array([0.748, 0.568, 0.502], dtype=np.float32)
    lash_line_c = np.array([0.141, 0.094, 0.071], dtype=np.float32)  # #241812 crisp smoky dark-brown upper lash tightline
    crease_c    = np.array([0.565, 0.415, 0.358], dtype=np.float32)  # soft warm-taupe upper eyelid crease depth
    for side in ("eye_l", "eye_r"):
        ec = np.array(lm[side], dtype=np.float32)
        lid_wash = np.exp(-(((px - ec[0]) / 0.0205) ** 2 + ((pz - (ec[2] + 0.001)) / 0.0112) ** 2)) * smoothstep(0.0, 0.45, -ny) * (py < ec[1] + 0.010) * valid_h
        bc_h = bc_h * (1.0 - 0.42 * lid_wash[..., None]) + lid_clean_c[None, None, :] * (0.42 * lid_wash[..., None])
        # Soft warm-taupe upper-eyelid crease (`+8.2mm` above `+8%` enlarged eye center)
        crease_m = np.exp(-(((px - ec[0]) / 0.0168) ** 2 + ((pz - (ec[2] + 0.0084)) / 0.0024) ** 2)) * smoothstep(0.10, 0.55, -ny) * (py < ec[1] + 0.006) * valid_h
        bc_h = bc_h * (1.0 - 0.28 * crease_m[..., None]) + crease_c[None, None, :] * (0.28 * crease_m[..., None])
        # CRISP smoky dark-brown upper lashline tightline hugging the `+8%` enlarged upper eyelid margin (frames eyes vividly in 02/03!)
        d_eye = np.sqrt(((px - ec[0]) / 0.0168) ** 2 + ((pz - (ec[2] + 0.0010)) / 0.0058) ** 2)
        tightline = np.exp(-(((d_eye - 0.94) / 0.135) ** 2)) * smoothstep(ec[2] - 0.0002, ec[2] + 0.0022, pz) * smoothstep(0.05, 0.50, -ny) * (py < ec[1] + 0.008) * valid_h
        bc_h = bc_h * (1.0 - 0.80 * tightline[..., None]) + lash_line_c[None, None, :] * (0.80 * tightline[..., None])

    # Soft defined warm honey-brown brow foundation (`+25%` richer `#563C27` -> renders crisp `#6E5238` under AgX/ACES!)
    brow_c = np.array([0.338, 0.236, 0.152], dtype=np.float32)
    for sgn_b in (-1.0, 1.0):
        bx = px * sgn_b
        u_b = np.clip((bx - 0.012) / 0.045, 0.0, 1.0)
        z_arch = (lm["eye_mid"][2] + 0.0192) + 0.0038 * np.sin(u_b * math.pi * 0.84) - 0.0014 * (u_b ** 2.0)
        w_thick = 0.0031 * (1.0 - 0.56 * (u_b ** 1.35)) * smoothstep(0.010, 0.017, bx) * smoothstep(0.058, 0.046, bx)
        brow_m = np.exp(-(((pz - z_arch) / np.maximum(0.0010, w_thick)) ** 2)) * smoothstep(0.010, 0.016, bx) * smoothstep(0.058, 0.045, bx) * smoothstep(0.25, 0.65, -ny) * valid_h
        bc_h = bc_h * (1.0 - 0.72 * brow_m[..., None]) + brow_c[None, None, :] * (0.72 * brow_m[..., None])

    ao_k_h = 0.12 * (1.0 - 0.85 * w_face)
    bc_h = bc_h * (1.0 - ao_k_h * (1.0 - head_ao))[..., None]
    bc_h = pad_voronoi(np.clip(bc_h, 0.02, 0.90), valid_h)

    # 4K Head Roughness driven purely by native MH_SkinMicro3_CAV (velvety matte 0.62..0.70, ZERO waxy sheen!)
    t_zone = np.exp(-((px / 0.024) ** 2 + ((pz - (lm["eye_mid"][2] + 0.020)) / 0.048) ** 2)) * np.clip(-ny, 0.0, 1.0)
    nose_m = np.exp(-(((px - lm["nose_tip"][0]) / 0.014) ** 2 + ((pz - (lm["nose_tip"][2] + 0.0028)) / 0.013) ** 2)) * np.clip(-ny, 0.0, 1.0)
    brow_r = np.exp(-(((adx - 0.030) / 0.022) ** 2 + ((pz - (lm["eye_mid"][2] + 0.019)) / 0.008) ** 2)) * np.clip(-ny, 0.0, 1.0)
    chin_m = np.exp(-(((px / 0.026) ** 2) + (((pz - 1.494) / 0.018) ** 2))) * np.clip(-ny, 0.0, 1.0)
    rgh_h = (
        0.645
        + 0.018 * np.maximum(np.maximum(t_zone, nose_m), chin_m)
        + 0.01 * lip_m
        + 0.06 * scalp_w
        + 0.04 * brow_r
        + 0.03 * (1.0 - head_ao)
        + 0.04 * (0.5 - micro_c_head)
    )
    rgh_h = pad_voronoi(np.clip(rgh_h, 0.61, 0.71), valid_h)

    # --- 2. BODY (Slot 1) — 100% REAL PHOTOGRAPHED MPFB2 `skins01` + NATIVE METAHUMAN `MH_HandAdjustment_Region`! ---
    valid_b = bk_body["mask"]
    pos_b, nrm_b = bk_body["pos"], bk_body["nrm"]
    # Color-grade real baked MPFB2 `skins01` photographic body (arms, hands, palms, knuckles, fingernails, neck) cleanly!
    bc_b = np.clip(mpfb_body_bc * tone_ratio[None, None, :], 0.02, 0.92)

    # Layer NATIVE UE 5.9 MetaHuman `MH_HandAdjustment_Region.tga` (R=palm/inner hand, G=knuckles/back-hand, B=fingernails!)
    # + Boost real photographed MPFB2 `skins01` hand micro-detail contrast 1.75x strictly inside hands (P1-2/P1-3 living hands!)
    hand_zone_b = smoothstep(0.405, 0.442, np.abs(pos_b[..., 0])) * smoothstep(1.07, 0.99, pos_b[..., 2])
    bc_b_hp = bc_b - gaussian_filter(bc_b, sigma=(8.5, 8.5, 0.0))
    bc_b = np.clip(bc_b + 0.75 * bc_b_hp * hand_zone_b[..., None], 0.02, 0.92)
    hand_palm_m = np.clip(mh_hand_adj[..., 0], 0.0, 1.0) * valid_b
    hand_knuck_m = np.clip(mh_hand_adj[..., 1], 0.0, 1.0) * valid_b
    hand_nail_m = np.clip(mh_hand_adj[..., 2], 0.0, 1.0) * valid_b
    # Warm natural rosy vascular blush on palms & knuckles + crisp pale-pink healthy manicure highlight on real nails!
    bc_b = bc_b * (1.0 - 0.18 * hand_palm_m[..., None]) + (bc_b * np.array([1.09, 0.84, 0.82], dtype=np.float32)) * (0.18 * hand_palm_m[..., None])
    bc_b = bc_b * (1.0 - 0.18 * hand_knuck_m[..., None]) + (bc_b * np.array([1.08, 0.85, 0.83], dtype=np.float32)) * (0.18 * hand_knuck_m[..., None])
    nail_tint = np.array([0.92, 0.76, 0.74], dtype=np.float32)
    bc_b = bc_b * (1.0 - 0.62 * hand_nail_m[..., None]) + nail_tint[None, None, :] * (0.62 * hand_nail_m[..., None])

    # Clean AO on torso/arms + ultra-clean lifted AO inside 5-finger hands (|x|>0.415) so ZERO dark finger-web UV marks!
    body_ao_clean = body_ao * (1.0 - hand_zone_b) + np.clip(0.86 + 0.14 * body_ao, 0.86, 1.0) * hand_zone_b
    bc_b = bc_b * (1.0 - 0.18 * (1.0 - body_ao_clean))[..., None]
    hand_bad_seam = (hand_zone_b > 0.35) & ((bk_body["normal_dx"][..., 2] < 0.72) | (bk_body["ao"] < 0.48))
    if np.any(hand_bad_seam & valid_b):
        clean_hand_mask = valid_b & (~hand_bad_seam)
        bc_b = pad_voronoi(bc_b, clean_hand_mask)
        body_n_dx = pad_voronoi(body_n_dx, clean_hand_mask)
        print(f"  [HandClean] Healed {int((hand_bad_seam & valid_b).sum())} inter-finger UV-seam pixels -> 100% spotless hands!", flush=True)

    # EXACT mathematical 1:1 parity lock: align photographed body forearms/neck strictly to head cheek median!
    head_ref_mask = valid_h & (pos_h[..., 2] > 1.355) & (pos_h[..., 2] < 1.410)
    head_cheek_mask = valid_h & (w_face > 0.75) & (adx > 0.022) & (adx < 0.056) & (pz > 1.515) & (pz < 1.565)
    body_ref_mask = valid_b & (pos_b[..., 2] > 1.355) & (pos_b[..., 2] < 1.410)
    body_arm_mask = valid_b & (np.abs(pos_b[..., 0]) > 0.30) & (np.abs(pos_b[..., 0]) < 0.45) & (pos_b[..., 2] > 0.92) & (pos_b[..., 2] < 1.22)

    if head_cheek_mask.any() and body_arm_mask.any():
        h_cheek_med = np.median(bc_h[head_cheek_mask], axis=0)
        b_arm_med = np.median(bc_b[body_arm_mask], axis=0)
        parity_gain = np.clip(h_cheek_med / np.maximum(b_arm_med, 0.05), 0.65, 1.85)
        bc_b = np.clip(bc_b * parity_gain[None, None, :], 0.02, 0.92)
        # Match Head lower neck collar cleanly to Body upper neck collar -> NeckSeam dE76 < 0.8!
        if head_ref_mask.any() and body_ref_mask.any():
            h_neck_med = np.median(bc_h[head_ref_mask], axis=0)
            b_neck_med = np.median(bc_b[body_ref_mask], axis=0)
            neck_gain = np.clip(b_neck_med / np.maximum(h_neck_med, 0.05), 0.78, 1.32)
            neck_blend = smoothstep(1.448, 1.392, pos_h[..., 2]) * valid_h
            bc_h = np.clip(bc_h * (1.0 + neck_blend[..., None] * (neck_gain[None, None, :] - 1.0)), 0.02, 0.92)
            bc_h = pad_voronoi(bc_h, valid_h)
        print(f"  [ParityLock] Applied exact cheek<->forearm gain: {parity_gain.round(4).tolist()}", flush=True)

    bc_b = pad_voronoi(np.clip(bc_b, 0.02, 0.92), valid_b)

    # 4K Body Roughness matched 1:1 to velvety matte head skin (`0.62..0.69`), keeping healthy glossy fingernails (`0.24`)!
    rgh_b = (
        0.635
        + 0.05 * (0.5 - micro_c_body)
        + 0.04 * (1.0 - body_ao_clean)
        - 0.39 * hand_nail_m
        + 0.02 * hand_knuck_m
    )
    rgh_b = pad_voronoi(np.clip(rgh_b, 0.24, 0.70), valid_b)

    # --- Quantitative Skin Parity Metrics ---
    lab_h = srgb_to_lab(bc_h)
    lab_b = srgb_to_lab(bc_b)
    seam_de = float(np.linalg.norm(np.median(lab_h[head_ref_mask], 0) - np.median(lab_b[body_ref_mask], 0))) if (head_ref_mask.any() and body_ref_mask.any()) else -1.0
    cheek_rgb = np.median(bc_h[head_cheek_mask], axis=0) if head_cheek_mask.any() else np.zeros(3)
    arm_rgb = np.median(bc_b[body_arm_mask], axis=0) if body_arm_mask.any() else np.zeros(3)
    cheek_arm_rgb_delta = float(np.max(np.abs(cheek_rgb - arm_rgb)))
    cheek_arm_de = float(np.linalg.norm(np.median(lab_h[head_cheek_mask], 0) - np.median(lab_b[body_arm_mask], 0))) if (head_cheek_mask.any() and body_arm_mask.any()) else -1.0
    print(f"  [SkinParity] NeckSeam dE76={seam_de:.2f} | Cheek sRGB={cheek_rgb.round(3).tolist()} vs Forearm sRGB={arm_rgb.round(3).tolist()} | maxRGB_delta={cheek_arm_rgb_delta:.4f} | dE76={cheek_arm_de:.2f}", flush=True)

    # Save ALL 4K Head & Body maps with exact deliverable filenames!
    paths = {
        "head_bc": TEX_DIR / "T_Alice_Head_BC.png",
        "head_normal_dx": TEX_DIR / "T_Alice_Head_NormalDX.png",
        "head_roughness": TEX_DIR / "T_Alice_Head_Roughness.png",
        "head_cavity": TEX_DIR / "T_Alice_Head_Cavity.png",
        "head_ao": TEX_DIR / "T_Alice_Head_AO.png",
        "body_bc": TEX_DIR / "T_Alice_Body_BC.png",
        "body_normal_dx": TEX_DIR / "T_Alice_Body_NormalDX.png",
        "body_roughness": TEX_DIR / "T_Alice_Body_Roughness.png",
        "body_cavity": TEX_DIR / "T_Alice_Body_Cavity.png",
        "body_ao": TEX_DIR / "T_Alice_Body_AO.png",
    }
    save_png(bc_h, paths["head_bc"], "RGB")
    save_png(head_n_dx, paths["head_normal_dx"], "RGB")
    save_png(np.repeat(rgh_h[..., None], 3, -1), paths["head_roughness"], "RGB")
    save_png(np.repeat(head_cav[..., None], 3, -1), paths["head_cavity"], "RGB")
    save_png(np.repeat(head_ao[..., None], 3, -1), paths["head_ao"], "RGB")

    save_png(bc_b, paths["body_bc"], "RGB")
    save_png(body_n_dx, paths["body_normal_dx"], "RGB")
    save_png(np.repeat(rgh_b[..., None], 3, -1), paths["body_roughness"], "RGB")
    save_png(np.repeat(body_cav[..., None], 3, -1), paths["body_cavity"], "RGB")
    save_png(np.repeat(body_ao[..., None], 3, -1), paths["body_ao"], "RGB")

    head_bad_z = float(np.mean(head_n_dx[..., 2] < 0.5)) * 100.0
    body_bad_z = float(np.mean(body_n_dx[..., 2] < 0.5)) * 100.0
    print(f"  [Normals] HeadDX bad_Z={head_bad_z:.3f}% | BodyDX bad_Z={body_bad_z:.3f}%", flush=True)

    return {
        "paths": paths,
        "neck_collar_delta_e76": round(seam_de, 3),
        "cheek_srgb": [round(float(x), 4) for x in cheek_rgb],
        "forearm_srgb": [round(float(x), 4) for x in arm_rgb],
        "cheek_forearm_max_rgb_delta": round(cheek_arm_rgb_delta, 4),
        "cheek_forearm_delta_e76": round(cheek_arm_de, 3),
        "head_normal_bad_z_pct": round(head_bad_z, 4),
        "body_normal_bad_z_pct": round(body_bad_z, 4),
    }


# =============================================================================
# 4. Crisp Steel-Blue Alice Eyes (2K BC + 2K Roughness) & Feminine Eyelashes (1K)
# =============================================================================
def generate_alice_eye_textures(bc_out: Path, rgh_out: Path, iris_hex: str = "#587A96", res: int = 2048) -> None:
    sclera = np.asarray(Image.open(MH_TEX / "MH_EyeSclera_D.tga").convert("RGB").resize((res, res), Image.LANCZOS), dtype=np.float32) / 255.0
    iris_m = np.asarray(Image.open(MH_TEX / "MH_Iris_A_M.tga").convert("RGBA"), dtype=np.float32) / 255.0
    eye_ao = np.asarray(Image.open(MH_TEX / "MH_Shared_Eye_AO.tga").convert("L").resize((res, res), Image.LANCZOS), dtype=np.float32) / 255.0

    # Bright luminous healthy ivory sclera (`#ECEAE5` -> ZERO flat greyed sclera in UE 5.9 `02`/`03`!)
    sclera_lum = sclera @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    sclera = sclera * 0.32 + sclera_lum[..., None] * 0.68
    sclera = np.clip(sclera * 0.30 + np.array([0.925, 0.918, 0.898], dtype=np.float32)[None, None, :] * 0.70, 0.0, 1.0)

    yy, xx = np.mgrid[0:res, 0:res].astype(np.float32)
    u_uv = xx / (res - 1)
    v_uv = 1.0 - yy / (res - 1)
    du = u_uv - 0.5
    dv = v_uv - 0.5
    r_uv = np.sqrt(du * du + dv * dv)

    # Youthful warm steel-blue iris (+4% enlarged: r_iris_uv=0.179) matching neutral_face_front.png!
    r_iris_uv = 0.179
    ih, iw, _ = iris_m.shape
    iu = np.clip((du / (2.0 * r_iris_uv)) + 0.5, 0.0, 1.0) * (iw - 1)
    iv = np.clip(0.5 - (dv / (2.0 * r_iris_uv)), 0.0, 1.0) * (ih - 1)
    ic = np.stack([map_coordinates(iris_m[..., c], [iv, iu], order=1, mode="nearest") for c in range(4)], axis=-1)
    i_r, i_g, i_b, i_a = ic[..., 0], ic[..., 1], ic[..., 2], ic[..., 3]

    # Calm muted MISTY STEEL-BLUE iris (`#5C7A94` — `-12%` desaturated vs V11, matching `neutral_face_front.png` 1:1!)
    steel_deep   = np.array([0.155, 0.208, 0.258], dtype=np.float32)  # muted slate-steel crypts
    steel_mid    = np.array([0.361, 0.478, 0.580], dtype=np.float32)  # #5C7A94 calm muted steel-blue
    steel_bright = np.array([0.480, 0.578, 0.665], dtype=np.float32)  # soft grey-steel iris fiber highlights
    limbal_navy  = np.array([0.115, 0.152, 0.192], dtype=np.float32)  # crisp dark slate-navy limbal ring
    collarette_warm = np.array([0.38, 0.42, 0.44], dtype=np.float32)

    r_norm = np.clip(r_uv / r_iris_uv, 0.0, 1.5)
    ang = np.arctan2(dv, du)
    # Combine real MetaHuman radial stroma fibers with crisp fine radial striations
    rad_fine = 0.5 + 0.25 * np.sin(ang * 54.0 + 2.5 * i_b) + 0.25 * np.cos(ang * 96.0 - 3.0 * i_g)
    fiber_val = np.clip(0.50 + 0.38 * (0.55 * i_g + 0.45 * i_b) + 0.15 * rad_fine, 0.32, 1.08)

    iris_rgb = steel_deep[None, None, :] * (1.0 - 0.64 * i_g[..., None]) + steel_mid[None, None, :] * (0.64 * i_g[..., None])
    # Subtle natural misty steel caustic scatter (calm & realistic, never electric cyan!)
    lower_glow = (0.08 + 0.15 * smoothstep(0.04, -0.10, dv)) * smoothstep(0.95, 0.34, r_norm)
    iris_rgb = np.clip(iris_rgb * fiber_val[..., None] + steel_bright[None, None, :] * lower_glow[..., None], 0.0, 0.85)

    # Subtle inner collarette ring around pupil
    col_ring = np.exp(-(((r_norm - 0.42) / 0.13) ** 2)) * i_g * 0.24
    iris_rgb = iris_rgb * (1.0 - col_ring[..., None]) + collarette_warm[None, None, :] * col_ring[..., None]

    # Strong crisp dark navy limbal ring (`#1C2A3A`) at outer iris edge (critical for 55-deg & macro readability!)
    limbal = np.exp(-(((r_norm - 0.93) / 0.088) ** 2))
    iris_rgb = iris_rgb * (1.0 - 0.85 * limbal[..., None]) + limbal_navy[None, None, :] * (0.85 * limbal[..., None])

    # Deep crisp pupil
    in_pupil = np.clip(np.maximum(1.0 - smoothstep(0.15, 0.55, i_a), 1.0 - smoothstep(0.28, 0.34, r_norm)), 0.0, 1.0)
    iris_rgb = iris_rgb * (1.0 - in_pupil[..., None]) + np.array([0.010, 0.012, 0.016], dtype=np.float32)[None, None, :] * in_pupil[..., None]

    in_iris = 1.0 - smoothstep(0.95, 1.05, r_norm)
    rgb = sclera * (1.0 - in_iris[..., None]) + iris_rgb * in_iris[..., None]

    # Clean natural upper-lid AO + MH_Shared_Eye_AO keeping sclera luminous ivory while grounding upper iris!
    edge_ao = smoothstep(0.16, 0.38, r_uv) * (1.0 - eye_ao) * 0.24
    upper_lid_ao = smoothstep(0.495, 0.585, v_uv + 0.12 * (du * du))
    upper_contact = smoothstep(0.540, 0.600, v_uv + 0.08 * (du * du))
    lower_lid_ao = smoothstep(0.375, 0.305, v_uv)
    total_shadow = np.clip(0.36 * upper_lid_ao + 0.16 * upper_contact + 0.12 * lower_lid_ao + edge_ao, 0.0, 0.62)
    shadow_factor = total_shadow * (1.0 - 0.18 * in_iris)
    rgb *= (1.0 - shadow_factor)[..., None]

    save_png(np.clip(rgb, 0.0, 1.0), bc_out, "RGB")

    # 2K Eye Roughness map (lookdev_bible: [0.04, 0.12])
    rgh_eye = 0.045 * in_iris + (0.085 + 0.035 * smoothstep(0.20, 0.45, r_uv)) * (1.0 - in_iris)
    rgh_eye = np.clip(rgh_eye, 0.04, 0.12)
    save_png(np.repeat(rgh_eye[..., None], 3, -1), rgh_out, "RGB")
    print(f"  [Eye] Saved 2K {bc_out.name} + {rgh_out.name}", flush=True)


def generate_alice_eyelash_texture(lash_obj: bpy.types.Object, eye_mid_z: float, out_path: Path, res: int = 1024) -> int:
    bm = bmesh.new()
    bm.from_mesh(lash_obj.data)
    bm.transform(lash_obj.matrix_world)
    uv_l = bm.loops.layers.uv.active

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
    rgb_r = np.full((res, res), 0.14, dtype=np.float32)
    rgb_g = np.full((res, res), 0.095, dtype=np.float32)
    rgb_b = np.full((res, res), 0.068, dtype=np.float32)

    rng = np.random.default_rng(2026)
    for comp in islands:
        uvs = np.array([list(l[uv_l].uv) for f in comp for l in f.loops], dtype=np.float32)
        pts = np.array([list(l.vert.co) for f in comp for l in f.loops], dtype=np.float32)
        u0, v0 = float(uvs[:, 0].min()), float(uvs[:, 1].min())
        u1, v1 = float(uvs[:, 0].max()), float(uvs[:, 1].max())
        if (u1 - u0) < 1e-4 or (v1 - v0) < 1e-4:
            continue
        v_mid = 0.5 * (v0 + v1)
        y_lo = float(pts[uvs[:, 1] <= v_mid, 1].mean()) if np.any(uvs[:, 1] <= v_mid) else 0.0
        y_hi = float(pts[uvs[:, 1] > v_mid, 1].mean()) if np.any(uvs[:, 1] > v_mid) else 0.0
        root_at_v0 = y_lo >= y_hi
        is_upper = float(pts[:, 2].mean()) > eye_mid_z

        px0 = max(0, int(math.floor(u0 * (res - 1))) - 2)
        px1 = min(res - 1, int(math.ceil(u1 * (res - 1))) + 2)
        py0 = max(0, int(math.floor((1.0 - v1) * (res - 1))) - 2)
        py1 = min(res - 1, int(math.ceil((1.0 - v0) * (res - 1))) + 2)
        if px1 <= px0 or py1 <= py0:
            continue

        yy, xx = np.mgrid[py0 : py1 + 1, px0 : px1 + 1].astype(np.float32)
        lu = np.clip((xx / (res - 1) - u0) / max(1e-5, u1 - u0), 0.0, 1.0)
        lv = np.clip(((1.0 - yy / (res - 1)) - v0) / max(1e-5, v1 - v0), 0.0, 1.0)
        t_tip = lv if root_at_v0 else (1.0 - lv)

        sub_a = np.zeros_like(lu)
        width_px = px1 - px0
        if is_upper:
            # CRISP fine tapered dark-espresso (`#1E1410`) lash strands (`max alpha = 0.96` at roots tapering finely to tips, ZERO muddy blobs!)
            n_strands = max(32, int(round(width_px / 1.05)))
            corner_env = smoothstep(0.01, 0.14, lu) * smoothstep(0.99, 0.80, lu)
            for s in range(n_strands):
                su0 = 0.04 + 0.92 * (s + 0.5) / n_strands + rng.uniform(-0.007, 0.007)
                lean = rng.uniform(-0.035, 0.035)
                c_pos = math.sin(max(0.0, min(1.0, su0)) * math.pi) ** 0.44
                slen = rng.uniform(0.74, 0.96) * (0.68 + 0.32 * c_pos)
                su_c = su0 + lean * (t_tip ** 1.30)
                tv = np.clip(t_tip / max(0.20, slen), 0.0, 1.0)
                sw = 0.024 * (1.0 - 0.78 * (tv ** 1.15))
                sw = np.maximum(sw, 1.10 / max(12.0, float(width_px)))
                strand = np.exp(-0.5 * (((lu - su_c) / sw) ** 2)) * (1.0 - smoothstep(0.42, 0.95, tv)) * smoothstep(0.0, 0.02, t_tip)
                peak = rng.uniform(0.88, 0.96)
                sub_a = np.maximum(sub_a, strand * peak)

            # Crisp fine dark-espresso root line (`#1E1410`, `0.82` opacity) tapering cleanly -> unmistakable delicate lashes in UE5 `02`/`03`!
            root_band = np.exp(-(((t_tip - 0.04) / 0.060) ** 2)) * 0.82
            sub_a = np.clip(np.maximum(sub_a, root_band) * corner_env, 0.0, 0.96)
            rgb_r[py0 : py1 + 1, px0 : px1 + 1] = 0.118 + 0.028 * t_tip
            rgb_g[py0 : py1 + 1, px0 : px1 + 1] = 0.078 + 0.020 * t_tip
            rgb_b[py0 : py1 + 1, px0 : px1 + 1] = 0.063 + 0.015 * t_tip
        else:
            # Lower eyelashes: ultra-delicate continuous soft micro-feathering (ZERO sparse stippled black dots under UE5 masked cutoff!)
            # Keep lower lash alpha strictly smooth & gentle (<= 0.22 so UE5 masked threshold never chops it into polka dots,
            # while Cycles translucent / soft contour stays silky natural!)
            u_fade = smoothstep(0.04, 0.18, lu) * smoothstep(0.96, 0.82, lu)
            soft_band = np.exp(-(((t_tip - 0.08) / 0.14) ** 2)) * smoothstep(0.0, 0.03, t_tip) * (1.0 - smoothstep(0.30, 0.58, t_tip))
            sub_a = np.clip(soft_band * u_fade * 0.20, 0.0, 0.22)
            rgb_r[py0 : py1 + 1, px0 : px1 + 1] = 0.24
            rgb_g[py0 : py1 + 1, px0 : px1 + 1] = 0.17
            rgb_b[py0 : py1 + 1, px0 : px1 + 1] = 0.13

        alpha[py0 : py1 + 1, px0 : px1 + 1] = np.maximum(alpha[py0 : py1 + 1, px0 : px1 + 1], sub_a)

    bm.free()
    alpha = gaussian_filter(alpha, sigma=0.60)
    save_png(np.stack([rgb_r, rgb_g, rgb_b, alpha], axis=-1), out_path, "RGBA")
    print(f"  [Lashes] Painted {len(islands)} feminine lash UV islands -> {out_path.name}", flush=True)
    return len(islands)


# =============================================================================
# 4B. Youthful Feminine 3D Alice Head Sculpt (1:1 to neutral_face_front.png!)
# =============================================================================
def sculpt_feminine_alice_head(body_obj: bpy.types.Object, eye_objs: Dict[str, bpy.types.Object], lm: Dict) -> None:
    """Delicate 3D feminine Alice facial refinement on SK_Alice_BodyFace (strictly protecting eye-ball fit & neck seam):
      - Heart-shaped tapered lower jaw & gonial angles (-7.5 mm via smooth tanh(x/0.018), zero chin pinch!)
      - Graceful slender feminine neck (-7.5 mm lateral X, -4.0 mm Y above Z=1.40, 0.0 mm at collarbone seam!)
      - Refined narrower dainty nose tip & alae (-2.6 mm) + subtle feminine lip fullness
      - Open, expressive, youthful large eyes (+1.8 mm upper eyelid lift, -0.7 mm lower lid drop) synced 1:1 to SK_Eyelashes/EyeShell/EyeEdge!
    """
    eye_l = Vector(lm["eye_l"])
    eye_r = Vector(lm["eye_r"])
    eye_mid = Vector(lm["eye_mid"])
    eye_rad = float(lm.get("eye_radius_m", 0.01475))

    def _ss(e0: float, e1: float, x: float) -> float:
        if abs(e1 - e0) < 1e-8:
            return 0.0
        t = max(0.0, min(1.0, (x - e0) / (e1 - e0)))
        return t * t * (3.0 - 2.0 * t)

    def _eye_scale_delta(p: Vector) -> Vector:
        """Youthful `+8%` larger almond eyes (`1.08x`) around each eye center (`eye_l`, `eye_r`) synced 1:1 to eyeballs, lids & lashes!"""
        d_out = Vector((0.0, 0.0, 0.0))
        for ec in (eye_l, eye_r):
            dv = p - ec
            if abs(dv.x) < 0.024 and abs(dv.z) < 0.020 and dv.y < 0.010:
                w_e = math.exp(-((dv.x / 0.0165) ** 2 + (dv.z / 0.0125) ** 2)) * _ss(0.010, -0.006, dv.y)
                d_out += Vector((dv.x * 0.08, dv.y * 0.04, dv.z * 0.08)) * w_e
        return d_out

    me = body_obj.data
    head_vids = set()
    for poly in me.polygons:
        if poly.material_index == 0:
            head_vids.update(poly.vertices)

    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    for v in bm.verts:
        if v.index not in head_vids:
            continue
        p = v.co
        ax = abs(p.x)
        sx = math.tanh(p.x / 0.022)  # wide silky odd function -> 0 at midline!

        # 1. TRUE 20yo YOUTHFUL VERTICAL PROPORTIONS: shorten & lift over-long lower face smoothly below eye level!
        #    Nose tip `+2.8 mm`, mouth `+3.8 mm`, chin `+6.0 mm`, tapering smoothly back to `0.0 mm` at neck base (`z <= 1.405`)!
        if 1.405 < p.z < eye_mid.z - 0.002 and p.y < 0.025:
            w_front_v = 1.0 - _ss(-0.020, 0.025, p.y)
            w_neck_fade = _ss(1.405, 1.462, p.z)
            # Monotonic smooth lift: 0mm at eyes (`1.574`) -> +2.8mm at nose (`1.546`) -> +3.8mm at mouth (`1.515`) -> +6.0mm at chin (`1.482`)
            t_low = _ss(eye_mid.z - 0.002, 1.478, p.z)
            lift_z = (0.0026 * _ss(eye_mid.z - 0.002, 1.542, p.z) + 0.0034 * (t_low ** 1.25)) * w_front_v * w_neck_fade
            p.z += lift_z

        # 2. SMOOTH DELICATE HEART-OVAL JAW (`-7.0 mm` gonial corners via ONE broad silky cheekbones-to-neck Gaussian, ZERO chin lump!)
        #    + Lift submental double-chin bulge smoothly `+5.5 mm` in `+Z` under the chin!
        if 1.448 < p.z < 1.568 and p.y < 0.045:
            jaw_z = math.exp(-(((p.z - 1.504) / 0.034) ** 2)) * _ss(1.448, 1.472, p.z)
            jaw_x = _ss(0.020, 0.052, ax) * (1.0 - _ss(0.078, 0.098, ax))
            jaw_y = 1.0 - _ss(0.005, 0.045, p.y)
            p.x -= sx * 0.0070 * jaw_z * jaw_x * jaw_y
            # Smooth submental double-chin lift (`+5.5mm` strictly under the chin, zero front-chin distortion!)
            sub_w = math.exp(-(((p.z - 1.474) / 0.018) ** 2 + (ax / 0.042) ** 2)) * _ss(-0.088, -0.052, p.y) * _ss(0.005, -0.032, p.y)
            p.z += 0.0055 * sub_w

        # 3. Gentle slender feminine neck (-4.5mm lateral X, -2.2mm Y above Z=1.40, strictly 0 at Z<=1.395 collarbone seam!)
        if 1.396 < p.z < 1.488:
            neck_z = _ss(1.396, 1.422, p.z) * _ss(1.490, 1.462, p.z)
            neck_cyl = 1.0 - _ss(0.068, 0.092, ax)
            p.x -= math.tanh(p.x / 0.016) * 0.0045 * neck_z * neck_cyl
            p.y -= math.tanh((p.y + 0.010) / 0.025) * 0.0022 * neck_z * neck_cyl

        # 4. Dainty Youthful Nose (`-2.6 mm` narrow bridge & alae, ZERO pinched nostril holes!)
        if 1.532 < p.z < 1.588 and ax < 0.026 and p.y < -0.085:
            nose_z = math.exp(-(((p.z - 1.552) / 0.016) ** 2))
            nose_front = _ss(-0.085, -0.105, p.y)
            p.x -= math.tanh(p.x / 0.010) * 0.0026 * nose_z * nose_front

        # 5. Gentle Plush Cupid's-Bow Upper Lip (`+0.8 mm`) & calm relaxed corners
        lifted_mz = MESH_MOUTH_SLIT_Z + 0.0038
        if lifted_mz - 0.012 < p.z < lifted_mz + 0.014 and ax < 0.034 and p.y < -0.088:
            lip_front = _ss(-0.088, -0.104, p.y)
            up_bow = math.exp(-(((ax / 0.018) ** 2) + (((p.z - (lifted_mz + 0.0045)) / 0.0045) ** 2))) * lip_front
            p.y -= 0.0008 * up_bow
            p.z += 0.0006 * up_bow
            corner_w = math.exp(-(((ax - 0.024) / 0.010) ** 2 + ((p.z - lifted_mz) / 0.007) ** 2)) * lip_front
            p.z += 0.0009 * corner_w

        # 6. Higher Graceful Arched Brow Ridge (`+3.2 mm` higher feminine arch!)
        if eye_mid.z + 0.008 < p.z < eye_mid.z + 0.034 and ax < 0.062 and p.y < -0.065:
            u_br = min(1.0, max(0.0, (ax - 0.010) / 0.048))
            brow_w = math.exp(-(((p.z - (eye_mid.z + 0.018)) / 0.010) ** 2)) * _ss(-0.065, -0.092, p.y) * _ss(0.062, 0.044, ax)
            p.z += (0.0022 + 0.0012 * math.sin(u_br * math.pi * 0.85)) * brow_w

        # 7. Youthful `+8%` Larger Almond Eyes (strictly protecting enlarged eyeball radius `eye_rad * 1.08`!)
        ed = _eye_scale_delta(p)
        if ed.length > 1e-6:
            p += ed
            for ec in (eye_l, eye_r):
                d_vec = p - ec
                min_r = eye_rad * 1.08 + 0.0005
                if d_vec.length < min_r and p.y < ec.y:
                    p = ec + d_vec.normalized() * min_r
            v.co = p

    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    me.update()

    # Scale eyeballs (`SK_Eye_L`, `SK_Eye_R`) + sync `SK_Eyelashes`, `SK_EyeShell`, `SK_EyeEdge` cleanly by exact `+8%` (`1.08x`)!
    for eye_key, ec in (("SK_Eye_L", eye_l), ("SK_Eye_R", eye_r)):
        eo = eye_objs.get(eye_key)
        if eo is not None:
            for v in eo.data.vertices:
                v.co = ec + (v.co - ec) * 1.08
            eo.data.update()
    for key_n in ("SK_Eyelashes", "SK_EyeShell", "SK_EyeEdge"):
        eo = eye_objs.get(key_n)
        if eo is None:
            continue
        bm_e = bmesh.new()
        bm_e.from_mesh(eo.data)
        for v in bm_e.verts:
            ec = eye_l if v.co.x >= 0.0 else eye_r
            v.co = ec + (v.co - ec) * 1.08
        bm_e.to_mesh(eo.data)
        bm_e.free()
        eo.data.update()

    print("  [Sculpt] Applied V13 youthful 20yo proportions (+6mm chin/+3.8mm mouth/+2.8mm nose lift, -7mm oval jaw, +8% eyes, +3.2mm brow arch)!", flush=True)


def rebake_slot_pos_nrm_fast(scene: bpy.types.Scene, lp_full: bpy.types.Object, slot_idx: int, res: int) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Fresh 4K GPU bake of MASK/POS/NRM + NEW YOUTHFUL AO directly on the sculpted V13 LP head (ZERO stale old-jaw AO!)."""
    lp_obj = _extract_slot_mesh(lp_full, slot_idx, "_tmp_lp_sculpt_pos")
    if scene.world is None:
        scene.world = bpy.data.worlds.new("_YouthHeadAOWorld")
    scene.world.light_settings.distance = 0.038
    scene.cycles.use_denoising = False
    scene.render.bake.use_clear = True
    scene.render.bake.use_selected_to_active = False

    def _emit(mode: str, samples: int = 1, margin: int = 0) -> np.ndarray:
        img = bpy.data.images.new(f"_sc_{mode}", width=res, height=res, alpha=True, float_buffer=True)
        img.colorspace_settings.name = "Non-Color"
        mat = bpy.data.materials.new(f"_sc_mat_{mode}")
        mat.use_nodes = True
        nt = mat.node_tree; nt.nodes.clear()
        out_n = nt.nodes.new("ShaderNodeOutputMaterial")
        tex_n = nt.nodes.new("ShaderNodeTexImage"); tex_n.image = img; nt.nodes.active = tex_n
        if mode == "AO":
            bsdf = nt.nodes.new("ShaderNodeBsdfDiffuse")
            nt.links.new(bsdf.outputs[0], out_n.inputs["Surface"])
            btype = "AO"
        else:
            em = nt.nodes.new("ShaderNodeEmission")
            nt.links.new(em.outputs[0], out_n.inputs["Surface"])
            btype = "EMIT"
            if mode in ("POS", "NRM"):
                geo = nt.nodes.new("ShaderNodeNewGeometry")
                nt.links.new(geo.outputs["Position" if mode == "POS" else "Normal"], em.inputs["Color"])
            else:
                em.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
        lp_obj.data.materials.clear(); lp_obj.data.materials.append(mat)
        scene.cycles.samples = samples
        scene.render.bake.margin = margin
        bpy.ops.object.select_all(action="DESELECT")
        lp_obj.select_set(True); bpy.context.view_layer.objects.active = lp_obj
        bpy.ops.object.bake(type=btype)
        buf = np.empty(res * res * 4, dtype=np.float32)
        img.pixels.foreach_get(buf)
        arr = buf.reshape((res, res, 4))[::-1].copy()
        bpy.data.images.remove(img); bpy.data.materials.remove(mat)
        return arr

    vis_bak = [(o, o.hide_render) for o in bpy.data.objects]
    for o in bpy.data.objects:
        o.hide_render = (o != lp_obj)
    try:
        with GpuBakeSlot(worker_name=WORKER, max_slots=2):
            print("  [Bake:V13Head] Baking fresh 4K POS/NRM + Youthful Sculpted AO (samples=32)...", flush=True)
            mask = _emit("MASK", 1, 0)[..., 0] > 0.5
            pos = _emit("POS", 1, 0)[..., :3]
            nrm = _emit("NRM", 1, 0)[..., :3]
            ao = _emit("AO", 32, 16)[..., 0]
    finally:
        for o, hr in vis_bak:
            if o.name in bpy.data.objects:
                o.hide_render = hr
        bpy.data.objects.remove(lp_obj, do_unlink=True)
    return mask, pos, nrm, pad_voronoi(np.clip(ao, 0.0, 1.0), mask)


# =============================================================================
# 5. 14 Clean Anatomical ARKit Morph Targets on SK_Alice_BodyFace
# =============================================================================
def add_14_arkit_morphs(body_obj: bpy.types.Object, lm: Dict) -> List[str]:
    """Create Basis + 14 clean anatomical ARKit shape keys strictly on Slot 0 head vertices."""
    me = body_obj.data
    if me.shape_keys is not None:
        body_obj.shape_key_clear()

    body_obj.shape_key_add(name="Basis", from_mix=False)

    # Identify Slot 0 (Head) vertices only
    head_vids = set()
    for p in me.polygons:
        if p.material_index == 0:
            head_vids.update(p.vertices)

    coords = np.array([[v.co.x, v.co.y, v.co.z] for v in me.vertices], dtype=np.float32)
    is_head = np.zeros(len(me.vertices), dtype=bool)
    is_head[list(head_vids)] = True

    px, py, pz = coords[:, 0], coords[:, 1], coords[:, 2]
    eye_l = np.array(lm["eye_l"], dtype=np.float32)
    eye_r = np.array(lm["eye_r"], dtype=np.float32)
    eye_mid = np.array(lm["eye_mid"], dtype=np.float32)
    nose = np.array(lm["nose_tip"], dtype=np.float32)
    mouth = np.array(lm["mouth_center"], dtype=np.float32)
    jaw = np.array(lm["jaw"], dtype=np.float32)
    front_face = is_head & (py < lm["head_center"][1] + 0.015)

    def _gauss2(cx, cz, sx, sz):
        return np.exp(-(((px - cx) / sx) ** 2 + ((pz - cz) / sz) ** 2))

    def _apply_key(name: str, delta: np.ndarray) -> None:
        sk = body_obj.shape_key_add(name=name, from_mix=False)
        sk.value = 0.0
        new_co = coords + delta
        sk.data.foreach_set("co", new_co.ravel())

    # 1 & 2. eyeBlinkLeft / eyeBlinkRight (upper eyelid lowers smoothly over cornea, lower lid lifts slightly)
    for sk_name, ec in (("eyeBlinkLeft", eye_l), ("eyeBlinkRight", eye_r)):
        w_eye = _gauss2(ec[0], ec[2] + 0.005, 0.017, 0.0085) * smoothstep(ec[1] + 0.010, ec[1] - 0.010, py) * front_face
        up_m = smoothstep(ec[2] - 0.001, ec[2] + 0.004, pz)
        lo_m = smoothstep(ec[2] + 0.001, ec[2] - 0.005, pz) * _gauss2(ec[0], ec[2] - 0.004, 0.015, 0.005)
        d = np.zeros_like(coords)
        d[:, 2] = -0.0082 * w_eye * up_m + 0.0014 * lo_m * front_face
        d[:, 1] = -0.0022 * w_eye * up_m
        _apply_key(sk_name, d)

    # 3 & 4. browDownLeft / browDownRight
    for sk_name, ec, sgn in (("browDownLeft", eye_l, 1.0), ("browDownRight", eye_r, -1.0)):
        w = _gauss2(ec[0], ec[2] + 0.019, 0.025, 0.013) * front_face
        d = np.zeros_like(coords)
        d[:, 2] = -0.0062 * w
        d[:, 0] = -sgn * 0.0024 * w
        d[:, 1] = -0.0015 * w
        _apply_key(sk_name, d)

    # 5. browInnerUp
    w_biu = _gauss2(0.0, eye_mid[2] + 0.020, 0.024, 0.014) * front_face
    d_biu = np.zeros_like(coords)
    d_biu[:, 2] = 0.0068 * w_biu
    d_biu[:, 1] = -0.0012 * w_biu
    _apply_key("browInnerUp", d_biu)

    # 6. jawOpen (rotates lower jaw & lower lip smoothly around jaw pivot!)
    jaw_w = (
        smoothstep(mouth[2] + 0.003, mouth[2] - 0.005, pz)
        * smoothstep(1.445, 1.472, pz)
        * smoothstep(0.072, 0.036, np.abs(px))
        * smoothstep(jaw[1] + 0.010, jaw[1] - 0.045, py)
        * is_head
    )
    ang = math.radians(13.5)
    dy_j = py - jaw[1]
    dz_j = pz - jaw[2]
    ry = dy_j * math.cos(ang) - dz_j * math.sin(ang) + jaw[1]
    rz = dy_j * math.sin(ang) + dz_j * math.cos(ang) + jaw[2]
    d_jaw = np.zeros_like(coords)
    d_jaw[:, 1] = (ry - py) * jaw_w
    d_jaw[:, 2] = (rz - pz) * jaw_w
    _apply_key("jawOpen", d_jaw)

    # 7 & 8. mouthSmileLeft / mouthSmileRight
    for sk_name, sgn in (("mouthSmileLeft", 1.0), ("mouthSmileRight", -1.0)):
        cx = sgn * 0.025
        w = _gauss2(cx, mouth[2], 0.019, 0.014) * front_face
        w_chk = _gauss2(sgn * 0.038, mouth[2] + 0.022, 0.022, 0.018) * front_face
        d = np.zeros_like(coords)
        d[:, 0] = sgn * 0.0052 * w
        d[:, 2] = 0.0064 * w + 0.0028 * w_chk
        d[:, 1] = 0.0036 * w - 0.0018 * w_chk
        _apply_key(sk_name, d)

    # 9 & 10. mouthFrownLeft / mouthFrownRight
    for sk_name, sgn in (("mouthFrownLeft", 1.0), ("mouthFrownRight", -1.0)):
        cx = sgn * 0.024
        w = _gauss2(cx, mouth[2] - 0.002, 0.017, 0.013) * front_face
        d = np.zeros_like(coords)
        d[:, 2] = -0.0054 * w
        d[:, 0] = -sgn * 0.0016 * w
        d[:, 1] = 0.0015 * w
        _apply_key(sk_name, d)

    # 11. mouthClose (gently presses upper & lower lips together)
    w_mc = _gauss2(0.0, mouth[2], 0.026, 0.011) * front_face
    lip_sgn = np.tanh((pz - mouth[2]) / 0.0035)
    d_mc = np.zeros_like(coords)
    d_mc[:, 2] = -0.0028 * lip_sgn * w_mc
    d_mc[:, 1] = 0.0016 * w_mc
    _apply_key("mouthClose", d_mc)

    # 12. cheekPuff
    w_cp = (_gauss2(0.042, mouth[2] + 0.012, 0.022, 0.020) + _gauss2(-0.042, mouth[2] + 0.012, 0.022, 0.020)) * front_face
    d_cp = np.zeros_like(coords)
    d_cp[:, 0] = np.sign(px) * 0.0065 * w_cp
    d_cp[:, 1] = -0.0055 * w_cp
    _apply_key("cheekPuff", d_cp)

    # 13 & 14. noseSneerLeft / noseSneerRight
    for sk_name, sgn in (("noseSneerLeft", 1.0), ("noseSneerRight", -1.0)):
        w = _gauss2(sgn * 0.014, nose[2] + 0.004, 0.014, 0.014) * front_face
        d = np.zeros_like(coords)
        d[:, 2] = 0.0048 * w
        d[:, 0] = sgn * 0.0016 * w
        d[:, 1] = -0.0015 * w
        _apply_key(sk_name, d)

    created = [kb.name for kb in body_obj.data.shape_keys.key_blocks if kb.name != "Basis"]
    assert created == ARKIT_14_NAMES, f"Morph mismatch: {created}"
    print(f"  [ARKit] Added {len(created)} anatomical morph targets on {body_obj.name}", flush=True)
    return created


# =============================================================================
# 6. Cycles Principled Materials (Packs ALL textures into BodyFace.blend)
# =============================================================================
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

    sep = nt.nodes.new("ShaderNodeSeparateColor"); sep.location = (-160, -300)
    inv_g = nt.nodes.new("ShaderNodeMath"); inv_g.operation = "SUBTRACT"; inv_g.inputs[0].default_value = 1.0; inv_g.location = (30, -300)
    comb = nt.nodes.new("ShaderNodeCombineColor"); comb.location = (220, -300)
    nmap = nt.nodes.new("ShaderNodeNormalMap"); nmap.location = (420, -300)
    nmap.uv_map = "UVMap"
    nmap.inputs["Strength"].default_value = 0.72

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

    # Soft translucent youthful SSS (identical on Head & Body so zero tonal shift!)
    bsdf.inputs["Subsurface Weight"].default_value = 0.22
    bsdf.inputs["Subsurface Radius"].default_value = (1.0, 0.36, 0.22)
    bsdf.inputs["Subsurface Scale"].default_value = 0.0028
    if "Subsurface Anisotropy" in bsdf.inputs:
        bsdf.inputs["Subsurface Anisotropy"].default_value = 0.8
    bsdf.inputs["Specular IOR Level"].default_value = float(spec.get("specular", 0.42))
    bsdf.inputs["IOR"].default_value = 1.4
    bsdf.inputs["Metallic"].default_value = 0.0
    mat["bible_material_id"] = mat_name
    return mat


def make_eye_material(eye_bc_p: Path, eye_rgh_p: Path) -> bpy.types.Material:
    mat = bpy.data.materials.new("MAT_Eye_Cornea")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); out.location = (720, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled"); bsdf.location = (350, 0)
    uv = nt.nodes.new("ShaderNodeUVMap"); uv.uv_map = "UVMap"; uv.location = (-500, 0)
    t_bc = nt.nodes.new("ShaderNodeTexImage"); t_bc.image = _load_pack(eye_bc_p, False); t_bc.location = (-250, 140)
    t_rg = nt.nodes.new("ShaderNodeTexImage"); t_rg.image = _load_pack(eye_rgh_p, True); t_rg.location = (-250, -140)
    nt.links.new(uv.outputs["UV"], t_bc.inputs["Vector"])
    nt.links.new(uv.outputs["UV"], t_rg.inputs["Vector"])
    nt.links.new(t_bc.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(t_rg.outputs["Color"], bsdf.inputs["Roughness"])
    nt.links.new(bsdf.outputs[0], out.inputs["Surface"])
    bsdf.inputs["IOR"].default_value = 1.38
    bsdf.inputs["Specular IOR Level"].default_value = 0.80
    bsdf.inputs["Coat Weight"].default_value = 0.65
    bsdf.inputs["Coat Roughness"].default_value = 0.015
    bsdf.inputs["Coat IOR"].default_value = 1.38
    bsdf.inputs["Subsurface Weight"].default_value = 0.04
    bsdf.inputs["Subsurface Scale"].default_value = 0.0018
    mat["bible_material_id"] = "MAT_Eye_Cornea"
    return mat


def make_wet_glass_material(name: str, alpha_val: float, rough_val: float) -> bpy.types.Material:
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
    scale_f.inputs[1].default_value = min(1.0, alpha_val * 4.5)
    mix_vis = nt.nodes.new("ShaderNodeMixShader"); mix_vis.location = (420, 40)
    lp = nt.nodes.new("ShaderNodeLightPath"); lp.location = (420, 260)
    mix_shd = nt.nodes.new("ShaderNodeMixShader"); mix_shd.location = (680, 40)

    nt.links.new(fres.outputs["Fac"], scale_f.inputs[0])
    nt.links.new(scale_f.outputs["Value"], mix_vis.inputs["Fac"])
    nt.links.new(transp.outputs["BSDF"], mix_vis.inputs[1])
    nt.links.new(gloss.outputs["BSDF"], mix_vis.inputs[2])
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
    bsdf.inputs["Roughness"].default_value = 0.46
    try:
        mat.surface_render_method = "DITHERED"
    except Exception:
        pass
    mat["bible_material_id"] = "MAT_Eyelashes"
    return mat


def build_mpfb2_eyebrows(
    body_obj: bpy.types.Object,
    arm_obj: bpy.types.Object,
    lm: Dict,
    out_tex_path: Path,
) -> bpy.types.Object:
    """Fit real installed MPFB2 `eyebrow001` geometry (+0.65mm flush over sculpted MetaHuman brow ridge),
    calibrate its hair-stroke texture to warm golden-brown (#5A3E24 -> #47301A), weight 100% to `head`,
    and mirror brow ARKit morph targets (`browDownLeft`, `browDownRight`, `browInnerUp`)!"""
    from mathutils.bvhtree import BVHTree

    mpfb_brow_dir = Path(
        r"C:\Users\ren\AppData\Roaming\Blender Foundation\Blender\5.2"
        r"\extensions\.user\blender_org\mpfb\data\eyebrows\eyebrow001"
    )
    # 1. Calibrate real MPFB2 `eyebrow001.png` to soft, finely feathered warm golden-chestnut brown (`#7A5634 -> #9E7348`, ZERO grey tape block!)
    src_rgba = np.asarray(Image.open(mpfb_brow_dir / "eyebrow001.png").convert("RGBA"), dtype=np.float32) / 255.0
    a_raw = src_rgba[..., 3]
    lum_r = src_rgba[..., :3] @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    # Delicate `+3.2 mm` higher arched warm honey-brown (`#46301D -> #6E5238`, `+25%` crisp definition under AgX/ACES!)
    a_cal = np.clip((a_raw ** 0.84) * 1.04, 0.0, 0.96)
    c_core = np.array([0.275, 0.188, 0.115], dtype=np.float32)
    c_hi   = np.array([0.395, 0.285, 0.182], dtype=np.float32)
    t_b = np.clip(lum_r * 1.20, 0.0, 1.0)
    rgb_b = c_core[None, None, :] * (1.0 - t_b[..., None]) + c_hi[None, None, :] * t_b[..., None]
    save_png(np.concatenate([rgb_b, a_cal[..., None]], axis=-1), out_tex_path, "RGBA")

    # 2. Import real MPFB2 `eyebrow001.obj` & conform +0.60mm flush onto sculpted `SK_Alice_BodyFace` brow ridge!
    bpy.ops.wm.obj_import(filepath=str(mpfb_brow_dir / "eyebrow001.obj"))
    brow_o = [x for x in bpy.context.selected_objects if x.type == "MESH"][0]
    brow_o.name = "SK_Eyebrows"
    brow_o.data.name = "SK_Eyebrows"
    brow_o.data.transform(brow_o.matrix_world.copy())
    brow_o.matrix_world = Matrix.Identity(4)

    bm_body = bmesh.new()
    bm_body.from_mesh(body_obj.data)
    bm_body.transform(body_obj.matrix_world)
    bmesh.ops.triangulate(bm_body, faces=bm_body.faces)
    bm_body.normal_update()
    bvh_body = BVHTree.FromBMesh(bm_body)

    eye_mid = Vector(lm["eye_mid"])
    eye_l = Vector(lm["eye_l"])
    eye_r = Vector(lm["eye_r"])
    pts_src = np.array([[v.co.x, v.co.y, v.co.z] for v in brow_o.data.vertices], dtype=np.float64)
    z_mid_s = 0.5 * (pts_src[:, 2].min() + pts_src[:, 2].max())
    # Scale MPFB2 decimeters -> delicate `+3.2mm` higher feminine arched brow (`neutral_face_front.png` 1:1!)
    sx = 0.098
    sz = 0.094
    target_z = eye_mid.z + 0.0188
    for i, v in enumerate(brow_o.data.vertices):
        x_t = pts_src[i, 0] * sx
        ax_t = abs(x_t)
        u_arch = min(1.0, max(0.0, (ax_t - 0.012) / 0.045))
        arch_lift = 0.0038 * math.sin(u_arch * math.pi * 0.84) - 0.0014 * (u_arch ** 2.0)
        taper_z = 1.0 - 0.44 * (u_arch ** 1.35)
        z_t = target_z + (pts_src[i, 2] - z_mid_s) * sz * taper_z + arch_lift
        # Raycast front-to-back (+Y) onto sculpted brow ridge so eyebrow sits 0.00mm conformed + 0.60mm proud!
        hit_loc, hit_nrm, _, _ = bvh_body.ray_cast(Vector((x_t, -0.25, z_t)), Vector((0.0, 1.0, 0.0)), 0.30)
        if hit_loc is not None:
            if hit_nrm.y > 0.0:
                hit_nrm = -hit_nrm
            v.co = hit_loc + hit_nrm.normalized() * 0.00060
        else:
            v.co = Vector((x_t, eye_mid.y - 0.025, z_t))
    bm_body.free()

    me_b = brow_o.data
    me_b.polygons.foreach_set("use_smooth", [True] * len(me_b.polygons))
    if me_b.uv_layers:
        me_b.uv_layers[0].name = "UVMap"
    me_b.update()

    # Weight 100% to `head` + Armature modifier
    vg_h = brow_o.vertex_groups.new(name="head")
    vg_h.add(list(range(len(me_b.vertices))), 1.0, "REPLACE")
    am = brow_o.modifiers.new("Armature", "ARMATURE")
    am.object = arm_obj

    # Add synchronized brow ARKit morphs (`browDownLeft`, `browDownRight`, `browInnerUp`) matching SK_Alice_BodyFace!
    brow_o.shape_key_add(name="Basis", from_mix=False)
    for sk_name, side_filter, dz_val in (
        ("browDownLeft", 1.0, -0.0045),
        ("browDownRight", -1.0, -0.0045),
        ("browInnerUp", 0.0, 0.0042),
    ):
        sk = brow_o.shape_key_add(name=sk_name, from_mix=False)
        for i, v in enumerate(me_b.vertices):
            p = v.co.copy()
            if side_filter != 0.0:
                if (p.x * side_filter) > 0.0:
                    w = math.exp(-(((abs(p.x) - 0.026) / 0.026) ** 2))
                    p.z += dz_val * w
            else:
                w = math.exp(-((abs(p.x) / 0.024) ** 2))
                p.z += dz_val * w
            sk.data[i].co = p

    # Wire crisp alpha material `MAT_Eyebrows`
    mat = bpy.data.materials.new("MAT_Eyebrows")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.56
    uv = nt.nodes.new("ShaderNodeUVMap"); uv.uv_map = "UVMap"
    t = nt.nodes.new("ShaderNodeTexImage"); t.image = _load_pack(out_tex_path, False)
    t.image.alpha_mode = "STRAIGHT"
    nt.links.new(uv.outputs["UV"], t.inputs["Vector"])
    nt.links.new(t.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(t.outputs["Alpha"], bsdf.inputs["Alpha"])
    nt.links.new(bsdf.outputs[0], out.inputs["Surface"])
    try:
        mat.surface_render_method = "DITHERED"
    except Exception:
        pass
    mat["bible_material_id"] = "MAT_Eyebrows"
    me_b.materials.clear()
    me_b.materials.append(mat)
    print(f"  [Eyebrows] Fitted real MPFB2 eyebrow001 SK_Eyebrows ({len(me_b.polygons)*2} tris, +0.65mm flush, 3 brow ARKit morphs) -> {out_tex_path.name}", flush=True)
    return brow_o


def main() -> None:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    ap = argparse.ArgumentParser(description="Alice 4K BodyFace PBR Baker & 14 ARKit Morph Builder")
    ap.add_argument("--res", type=int, default=4096)
    ap.add_argument("--force-rebake", action="store_true")
    args = ap.parse_args(argv)

    for d in (EXPORT_DIR, TEX_DIR, WORK_DIR):
        d.mkdir(parents=True, exist_ok=True)

    lm = json.loads((CONTRACT / "landmarks.json").read_text(encoding="utf-8"))
    bible = json.loads((CONTRACT / "lookdev_bible.json").read_text(encoding="utf-8"))
    hashes = json.loads((CONTRACT / "contract_hashes.json").read_text(encoding="utf-8"))
    man_sha = (hashes.get("mannequin_sha256") or hashes.get("mannequin_canonical.blend", "alice"))[:12]

    skin_hex = bible["palette"].get("skin_alice", "#DEC0B0")
    eye_hex = bible["palette"].get("eyes_steel_blue", "#587A96")

    bpy.ops.wm.open_mainfile(filepath=str(CONTRACT / "mannequin_canonical.blend"))
    scene = bpy.context.scene
    setup_cycles_gpu(scene)

    # Remove clearance shells & scalp from BodyFace export
    for o in list(bpy.data.objects):
        if o.name == "Mannequin_Scalp" or any(c.name == "COL_ClearanceShells" for c in o.users_collection):
            bpy.data.objects.remove(o, do_unlink=True)
    shells = bpy.data.collections.get("COL_ClearanceShells")
    if shells:
        bpy.data.collections.remove(shells)

    body_obj = bpy.data.objects["Mannequin_Body"]
    body_obj.name = "SK_Alice_BodyFace"
    body_obj.data.name = "SK_Alice_BodyFace"

    rename_map = {
        "Mannequin_Eye_L": "SK_Eye_L",
        "Mannequin_Eye_R": "SK_Eye_R",
        "Mannequin_EyeShell": "SK_EyeShell",
        "Mannequin_EyeEdge": "SK_EyeEdge",
        "Mannequin_Eyelashes": "SK_Eyelashes",
    }
    objs = {}
    for old_n, new_n in rename_map.items():
        o = bpy.data.objects[old_n]
        o.name = new_n
        o.data.name = new_n
        objs[new_n] = o

    # Enforce strictly 0.00-deg PURE PARALLEL straight-ahead `-Y` gaze on `SK_Eye_L` & `SK_Eye_R` (ZERO cross-eyed convergence!)
    conv_rad = 0.0
    for eye_key, ec_key, sgn_in in (("SK_Eye_L", "eye_l", -1.0), ("SK_Eye_R", "eye_r", 1.0)):
        eo = objs.get(eye_key)
        if eo is not None and eo.type == "MESH" and eo.data.uv_layers:
            uv_e = eo.data.uv_layers.active.data
            ec_v = Vector(lm[ec_key])
            # Find the iris UV center vertex (`min((u-0.5)^2 + (v-0.5)^2)`) and rotate eyeball cleanly to focused gaze!
            best_d2 = 1e9
            best_dir = Vector((0.0, -1.0, 0.0))
            for poly in eo.data.polygons:
                for li in poly.loop_indices:
                    u_v = uv_e[li].uv
                    d2 = (u_v.x - 0.5) ** 2 + (u_v.y - 0.5) ** 2
                    if d2 < best_d2:
                        best_d2 = d2
                        v_p = eo.data.vertices[eo.data.loops[li].vertex_index].co
                        best_dir = (v_p - ec_v).normalized()
            target_dir = Vector((sgn_in * math.sin(conv_rad), -math.cos(conv_rad), 0.0)).normalized()
            if best_dir.length > 0.5 and best_dir.dot(target_dir) < 0.99999:
                q_rot = best_dir.rotation_difference(target_dir)
                m_rot = q_rot.to_matrix().to_4x4()
                for v_e in eo.data.vertices:
                    v_e.co = ec_v + (m_rot @ (v_e.co - ec_v))
                eo.data.update()

    # Append 252K HP MetaHuman temporarily for isolated Slot 0 & Slot 1 4K Cycles OptiX bakes (reuses cached HP normals/AO!)
    hp_blend = MH_EXPORT / "MetaHuman_Alice_HP.blend"
    with bpy.data.libraries.load(str(hp_blend), link=False) as (df, dt):
        dt.objects = [n for n in df.objects if n == "Alice_MetaHuman_HP"]
    hp_obj = dt.objects[0]
    scene.collection.objects.link(hp_obj)

    bk_head = bake_slot_4k_passes(scene, body_obj, hp_obj, 0, "head", args.res, man_sha, args.force_rebake)
    bk_body = bake_slot_4k_passes(scene, body_obj, hp_obj, 1, "body", args.res, man_sha, args.force_rebake)

    bpy.data.objects.remove(hp_obj, do_unlink=True)

    # Apply V13 youthful 20yo proportions & bake FRESH 4K POS/NRM + Youthful Sculpted AO (NEVER stale heavy-jaw AO!)
    sculpt_feminine_alice_head(body_obj, objs, lm)
    sc_mask, sc_pos, sc_nrm, sc_ao = rebake_slot_pos_nrm_fast(scene, body_obj, 0, args.res)
    bk_head["mask"] = sc_mask
    bk_head["pos"] = sc_pos
    bk_head["nrm"] = sc_nrm
    bk_head["ao"] = sc_ao

    # Bake REAL photographed MPFB2 CC0 human `skins01` (75% young_caucasian_female2 + 25% toigo freckles) onto Head & Body!
    mpfb_head_bc, mpfb_body_bc = bake_mpfb2_photographic_skin_4k(scene, body_obj, lm, args.res, args.force_rebake)

    # Synthesize 4K Head & Body PBR textures strictly from real MPFB2 skins01 + 5 native MetaHuman UHM maps + 1:1 portrait!
    portrait, p_alpha, p_stats = prepare_alice_portrait(PART_DIR / "source" / "neutral_face_front.png")
    skin_res = build_alice_head_body_textures(bk_head, bk_body, mpfb_head_bc, mpfb_body_bc, lm, portrait, p_alpha, p_stats, skin_hex, args.res)
    del bk_head, bk_body, mpfb_head_bc, mpfb_body_bc

    eye_bc_p = TEX_DIR / "T_Alice_Eye_BC.png"
    eye_rgh_p = TEX_DIR / "T_Alice_Eye_Roughness.png"
    lash_p = TEX_DIR / "T_Alice_Eyelashes_Alpha.png"
    generate_alice_eye_textures(eye_bc_p, eye_rgh_p, iris_hex=eye_hex, res=2048)

    n_lash_islands = generate_alice_eyelash_texture(objs["SK_Eyelashes"], lm["eye_mid"][2], lash_p, res=1024)

    # Fit real MPFB2 `eyebrow001` geometry (+0.65mm flush, golden-brown feathered strokes + brow ARKit morphs!)
    arm_obj = bpy.data.objects["ARM_Hero_Master"]
    brow_p = TEX_DIR / "T_Alice_Eyebrows_Alpha.png"
    brow_obj = build_mpfb2_eyebrows(body_obj, arm_obj, lm, brow_p)
    objs["SK_Eyebrows"] = brow_obj

    # Add 14 ARKit morph targets cleanly to SK_Alice_BodyFace
    morphs = add_14_arkit_morphs(body_obj, lm)

    # Wire live Cycles Principled materials (packed textures, preserving exact 2 slots on SK_Alice_BodyFace!)
    tp = skin_res["paths"]
    m_head = make_skin_material("MAT_Head_Skin", tp["head_bc"], tp["head_roughness"], tp["head_normal_dx"], bible["materials"]["MAT_Head_Skin"])
    m_body = make_skin_material("MAT_Body_Skin", tp["body_bc"], tp["body_roughness"], tp["body_normal_dx"], bible["materials"]["MAT_Body_Skin"])
    m_eye = make_eye_material(eye_bc_p, eye_rgh_p)
    m_shell = make_wet_glass_material("MAT_EyeShell", alpha_val=0.055, rough_val=0.01)
    m_edge = make_wet_glass_material("MAT_EyeEdge", alpha_val=0.12, rough_val=0.04)
    m_lash = make_eyelash_material(lash_p)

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

    for m in list(bpy.data.materials):
        if m.users == 0:
            bpy.data.materials.remove(m)
    # Guarantee exact canonical material names (no .001/.002 Blender collision suffixes!)
    m_head.name = "MAT_Head_Skin"
    m_body.name = "MAT_Body_Skin"
    m_eye.name = "MAT_Eye_Cornea"
    m_shell.name = "MAT_EyeShell"
    m_edge.name = "MAT_EyeEdge"
    m_lash.name = "MAT_Eyelashes"
    if "SK_Eyebrows" in objs and objs["SK_Eyebrows"].data.materials:
        objs["SK_Eyebrows"].data.materials[0].name = "MAT_Eyebrows"
    for im in list(bpy.data.images):
        if im.users == 0:
            bpy.data.images.remove(im)

    out_blend = EXPORT_DIR / "BodyFace.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend), relative_remap=True)
    print(f"=== [ALICE BODYFACE EXPORT SAVED] {out_blend} ===", flush=True)

    summary = {
        "blend": rel_repo(out_blend),
        "tris_SK_Alice_BodyFace": sum(max(1, len(p.vertices) - 2) for p in body_obj.data.polygons),
        "slot0_head_tris": sum(max(1, len(p.vertices) - 2) for p in body_obj.data.polygons if p.material_index == 0),
        "slot1_body_tris": sum(max(1, len(p.vertices) - 2) for p in body_obj.data.polygons if p.material_index == 1),
        "arkit_morphs": morphs,
        "lash_islands": n_lash_islands,
        "skin_metrics": {k: v for k, v in skin_res.items() if k != "paths"},
    }
    (WORK_DIR / "bodyface_report.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2), flush=True)


if __name__ == "__main__":
    main()
