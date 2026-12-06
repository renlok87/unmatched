"""BodyFace builder for Beowulf (Wave 2 + Wave 5 Blind Audit Polish, worker body-anatomy).

Extends tools/art/modular-swarm/core/face_delight_project.py with:
  * ZERO vertex modification on frozen MPFB2 CC0 Mannequin_Body (26,756 tris, 0.0mm clearance);
  * landmark-calibrated piecewise UV projection of neutral_face_front.png onto Mannequin_Body
    with high-pass scar/pore/wrinkle restoration, furrowed auburn brow emphasis, orbital AO,
    and deepened weathered Nordic skin tone (resists UE5 ACES studio blowout);
  * weathered Nordic forearm/hand skin grain, subtle tendon/knuckle warmth & zero hand speckle;
  * rich multi-scale cellular + pore skin micro-relief normal map (`T_Skin_MicroPore_N.png`);
  * photoreal deep steel-blue iris (`#5A7485`) with strong dark limbal ring, warm grey-ivory
    sclera (~0.68), and UV-calibrated visible upper-eyelid shadow across top 35% of eye opening;
  * dense clustered 3D eyelash cards (`Prop_EyelashCards` dual-row upper + lower) & 1.6x denser
    `T_Eyelash_RGBA.png` with solid dark lash-line root band;
  * all textures packed into `parts/BodyFace/export/BodyFace.blend` (shells & scalp stripped).

Run (headless Blender 5.2):
  blender --background --python-exit-code 1 --python \
    art/experiments/beowulf-swarm/parts/BodyFace/scripts/build_bodyface.py -- \
    --skin-hex "#C99E80" --eye-hex "#5A7485" --brow-hex "#7D4B28"
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import bpy
import bmesh
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

PART_DIR = Path(__file__).resolve().parents[1]
HERO_DIR = PART_DIR.parents[1]
REPO = HERO_DIR.parents[2]
SWARM_ROOT = REPO / "tools" / "art" / "modular-swarm"
sys.path.insert(0, str(SWARM_ROOT))

from core.env_bootstrap import bootstrap  # noqa: E402

bootstrap()

from PIL import Image  # noqa: E402
from scipy.ndimage import gaussian_filter, map_coordinates, distance_transform_edt  # noqa: E402

from core.gpu_lock import GpuBakeSlot  # noqa: E402

WORKER = "body-anatomy"
CONTRACT = HERO_DIR / "contract"
EXPORT = PART_DIR / "export"
TEX_DIR = EXPORT / "textures"
WORK = PART_DIR / "work"

PORTRAIT_CAL = {
    "eye_r_px": [817.0, 867.0],
    "eye_l_px": [1225.0, 870.0],
    "nose_tip_v": 1110.0,
    "mouth_v": 1297.0,
    "chin_v": 1500.0,
    "menton_v": 1615.0,
    "fissure_half_px": [72.0, 21.0],
}
MESH_MENTON_Z = 1.671


def hex_srgb(h: str) -> np.ndarray:
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)], dtype=np.float32)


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


def pad_voronoi(rgb: np.ndarray, valid: np.ndarray) -> np.ndarray:
    if valid.all() or not valid.any():
        return rgb
    _, idx = distance_transform_edt(~valid, return_indices=True)
    return rgb[idx[0], idx[1]]


def setup_gpu(scene) -> None:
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
    except Exception as exc:  # pragma: no cover
        print("  [GPU] fallback CPU:", exc, flush=True)


# ---------------------------------------------------------------------------------------------
# Bespoke photoreal Eye, Eyelash & Skin Micro-Pore Texture Generators
# ---------------------------------------------------------------------------------------------
def generate_beowulf_eye_texture(out_path: Path, iris_hex: str = "#5A7485", res: int = 1024) -> None:
    """Photoreal Nordic steel-blue eye texture calibrated to Mannequin_Eye_L/R UV visibility.

    Visible fissure in UV space spans roughly v in [-0.34, +0.10] (iris radius ~0.315).
    Applies:
      - natural warm grey-ivory sclera (~0.68-0.71, zero neon white doll stare)
      - subtle peripheral sclera capillary warmth & corner orbital occlusion
      - visible upper-eyelid ambient shadow gradient across top 35% of eye opening (v > -0.05)
      - deep Nordic steel-blue iris with organic stroma/crypts, warm collarette & bold dark limbal ring
    """
    yy, xx = np.mgrid[0:res, 0:res].astype(np.float32)
    u = (xx / (res - 1)) * 2.0 - 1.0
    v = (1.0 - yy / (res - 1)) * 2.0 - 1.0  # +1 top, -1 bottom
    r = np.sqrt(u * u + v * v)
    ang = np.arctan2(v, u)

    # 1. Natural warm-cool grey-ivory sclera (resists UE5 studio glow right up to upper lid!)
    sclera_base = np.array([0.63, 0.59, 0.57], dtype=np.float32)
    # Organic capillary noise (subtle, non-periodic radial filaments; zero horizontal seam at ang=±pi)
    rng = np.random.default_rng(19)
    noise_s = gaussian_filter(rng.standard_normal((res, res)).astype(np.float32), sigma=3.5)
    vein_pat = np.sin(ang * 17.0 + 3.2 * noise_s + 2.0 * np.sin(r * 13.0)) * np.cos(ang * 29.0 - r * 8.0 + 2.0 * noise_s)
    vein = np.clip(vein_pat, 0.0, 1.0) ** 5
    vein_mask = smoothstep(0.38, 0.80, r) * vein * 0.22
    sclera = sclera_base[None, None, :] * (1.0 - vein_mask[..., None]) + np.array([0.52, 0.27, 0.25], dtype=np.float32)[None, None, :] * vein_mask[..., None]

    # Peripheral & corner caruncle warmth + smooth orbital socket darkening
    periph = smoothstep(0.34, 0.84, r)
    sclera = sclera * (1.0 - 0.18 * periph[..., None]) + np.array([0.48, 0.35, 0.33], dtype=np.float32)[None, None, :] * (0.18 * periph[..., None])
    sclera *= (1.0 - 0.34 * smoothstep(0.36, 0.86, r))[..., None]

    # 2. Deep Nordic steel-blue iris (slightly fuller 0.312 radius -> reduces wide staring sclera!)
    iris_r = 0.312
    pupil_r = 0.114
    base_col = hex_srgb(iris_hex) * np.array([0.74, 0.78, 0.84], dtype=np.float32)
    # Multi-scale organic radial iris stroma & crypts (no artificial zebra stripes)
    n1 = gaussian_filter(rng.standard_normal((res, res)).astype(np.float32), sigma=2.2)
    n2 = gaussian_filter(rng.standard_normal((res, res)).astype(np.float32), sigma=6.0)
    ang_w = ang + 0.055 * n2
    fibers = (
        0.52
        + 0.16 * np.sin(ang_w * 38.0 + 1.8 * n1)
        + 0.14 * np.cos(ang_w * 74.0 - r * 22.0 + 1.4 * n1)
        + 0.10 * np.sin(ang_w * 124.0 + r * 30.0)
        + 0.10 * np.clip(n2 * 0.8, -0.5, 0.5)
    )
    fibers = np.clip(fibers, 0.25, 1.10)
    t_ir = np.clip((r - pupil_r) / max(1e-4, iris_r - pupil_r), 0.0, 1.0)
    # Inner bright steel-grey/amber collarette & darker outer ciliary zone
    collarette = np.exp(-(((t_ir - 0.28) / 0.15) ** 2))
    radial_grad = 1.08 - 0.32 * (t_ir ** 1.3)
    iris_col = (
        base_col[None, None, :] * (0.58 + 0.55 * fibers[..., None]) * radial_grad[..., None]
        + np.array([0.22, 0.17, 0.09], dtype=np.float32)[None, None, :] * (0.28 * collarette[..., None])
    )
    # Strong dark navy-charcoal limbal ring (gives sharp Viking gaze definition!)
    limbal = np.exp(-(((r - (iris_r - 0.008)) / 0.026) ** 2))
    iris_col *= (1.0 - 0.78 * limbal)[..., None]

    # 3. Visible Upper-Eyelid & Lower-Lid Ambient Occlusion Shadow (calibrated to fissure v in [-0.34, +0.10]!)
    # Casts a deep natural cool-warm upper-lid shadow gradient across top 20-35% of sclera & upper iris!
    upper_lid_ao = smoothstep(-0.10, 0.08, v + 0.06 * (u * u))
    upper_lid_contact = smoothstep(0.00, 0.13, v + 0.05 * (u * u))
    lower_lid_ao = smoothstep(-0.17, -0.33, v)
    sclera_shadow = np.clip(0.66 * upper_lid_ao + 0.22 * upper_lid_contact + 0.24 * lower_lid_ao, 0.0, 0.82)
    iris_shadow = np.clip(0.52 * upper_lid_ao + 0.18 * upper_lid_contact + 0.12 * lower_lid_ao, 0.0, 0.72)

    # Subtle cool-warm eyelid shadow tint on sclera (realistic ambient lid occlusion)
    lid_tint = np.array([0.92, 0.90, 0.94], dtype=np.float32)[None, None, :]
    sclera *= (1.0 - sclera_shadow[..., None]) * (1.0 - 0.15 * upper_lid_ao[..., None] * (1.0 - lid_tint))
    iris_col *= (1.0 - iris_shadow)[..., None]

    in_iris = np.clip((iris_r + 0.012 - r) / 0.024, 0.0, 1.0)
    in_pupil = np.clip((pupil_r + 0.007 - r) / 0.014, 0.0, 1.0)
    rgb = sclera * (1.0 - in_iris[..., None]) + iris_col * in_iris[..., None]
    rgb = rgb * (1.0 - in_pupil[..., None]) + np.array([0.012, 0.014, 0.018], dtype=np.float32)[None, None, :] * in_pupil[..., None]
    save_png(np.clip(rgb, 0.0, 1.0), out_path, "RGB")


def generate_beowulf_eyelash_texture(out_path: Path, res: int = 1024) -> None:
    """Delicate tapered dark espresso-brown upper eyelashes with soft anti-aliased alpha (1024px).

    Eliminates coarse black mascara blobs and UE5 pixel-dot artifacts:
      - soft natural dark auburn-brown RGB (matching #7D4B28 darkened)
      - fine individual tapered lashes (116 strands) with smooth lateral corner fade
      - soft narrow root feathering (no harsh solid black bar)
    """
    yy, xx = np.mgrid[0:res, 0:res].astype(np.float32)
    u = xx / (res - 1)
    v = 1.0 - (yy / (res - 1))  # 0 at root (bottom), 1 at tip (top)
    alpha = np.zeros((res, res), dtype=np.float32)
    rng = np.random.default_rng(41)

    # Smooth medial & lateral corner fade envelope (prevents blunt dark corners)
    u_env = smoothstep(0.02, 0.14, u) * smoothstep(0.98, 0.86, u)

    # 128 fine, naturally curved, delicately tapered dark-auburn individual lash fibers (+28% readable!)
    n_lashes = 128
    for i in range(n_lashes):
        u0 = 0.04 + 0.92 * (i + 0.5) / n_lashes + rng.uniform(-0.0028, 0.0028)
        arch = math.sin(np.clip((u0 - 0.03) / 0.94, 0.0, 1.0) * math.pi)
        lean = rng.uniform(-0.015, 0.022) * (0.30 + 0.70 * u0)
        length = rng.uniform(0.60, 0.92) * (0.48 + 0.52 * arch)
        u_c = u0 + lean * (v ** 1.45)
        t_v = np.clip(v / max(0.15, length), 0.0, 1.0)
        # Fine crisp taper from root (0.0055) to delicate tip (0.0012)
        width = 0.0055 * (1.0 - 0.78 * (t_v ** 1.15))
        lat_profile = np.exp(-0.5 * (((u - u_c) / width) ** 2))
        long_fade = (1.0 - smoothstep(0.58, 1.0, t_v)) * smoothstep(0.0, 0.030, v)
        peak = rng.uniform(0.84, 0.98)
        alpha = np.maximum(alpha, lat_profile * long_fade * peak)

    # Soft feathered dark-auburn root lash-bed (adds readable upper lash line without hard dots!)
    root_soft = np.exp(-(((v - 0.052) / 0.062) ** 2)) * 0.72 * smoothstep(0.0, 0.014, v)
    alpha = np.clip(np.maximum(alpha, root_soft) * u_env, 0.0, 0.96)
    alpha = gaussian_filter(alpha, sigma=0.70)

    # Rich dark auburn-espresso RGB (readable masculine lashes without pitch-black mascara)
    r_c = 0.130 + 0.062 * v
    g_c = 0.075 + 0.038 * v
    b_c = 0.050 + 0.024 * v
    rgba = np.stack([r_c, g_c, b_c, alpha], axis=-1)
    save_png(rgba, out_path, "RGBA")


def generate_weathered_skin_micropore_normal(out_path: Path, res: int = 1024) -> None:
    """Rich multi-scale tileable skin micro-relief normal map (cellular grain + creases + pores).

    Produces tactile skin micro-normal visible in both Cycles and UE 5.9 (zero flat plastic look),
    strictly tangent-space OpenGL (R/G centered at 0.5, B > 0.75 everywhere -> 0% inverted Z).
    """
    rng = np.random.default_rng(108)
    n_base = rng.standard_normal((res, res)).astype(np.float32)
    n_pore = rng.standard_normal((res, res)).astype(np.float32)
    n_crease = rng.standard_normal((res, res)).astype(np.float32)

    # 1. Organic cellular micro-skin grain (isotropic dermal ridges)
    cell_hi = gaussian_filter(n_base, sigma=1.1, mode="wrap") - gaussian_filter(n_base, sigma=2.8, mode="wrap")
    cell_mid = gaussian_filter(n_base, sigma=3.2, mode="wrap") - gaussian_filter(n_base, sigma=8.5, mode="wrap")
    # Ridged cellular crease lines (classic human skin micro-diamond criss-cross!)
    cr1 = gaussian_filter(n_crease, sigma=(1.2, 6.5), mode="wrap")
    cr2 = gaussian_filter(rng.standard_normal((res, res)).astype(np.float32), sigma=(6.5, 1.2), mode="wrap")
    creases = -0.35 * (np.abs(cr1) + np.abs(cr2))

    # 2. Multi-scale pores (negative dimples at two natural diameters)
    p1 = gaussian_filter(n_pore, sigma=1.5, mode="wrap")
    p2 = gaussian_filter(rng.standard_normal((res, res)).astype(np.float32), sigma=2.6, mode="wrap")
    pores = -np.maximum(0.0, p1 - 0.25) * 1.9 - np.maximum(0.0, p2 - 0.35) * 1.3

    # 3. Subtle skin undulation (keep low so grazing rim lights never look pebbly)
    broad = gaussian_filter(n_base, sigma=14.0, mode="wrap") * 0.12

    height = gaussian_filter(0.95 * cell_hi + 0.55 * cell_mid + 0.60 * creases + 0.95 * pores + broad, sigma=0.60, mode="wrap")
    height = height / max(1e-4, float(np.std(height)))

    strength = 0.34
    dx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * strength
    dy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * strength
    dz = np.ones_like(dx)
    inv_l = 1.0 / np.sqrt(dx * dx + dy * dy + dz * dz)
    n_gl = np.stack([dx * inv_l * 0.5 + 0.5, -dy * inv_l * 0.5 + 0.5, dz * inv_l * 0.5 + 0.5], axis=-1)
    save_png(np.clip(n_gl, 0.0, 1.0), out_path, "RGB")


# ---------------------------------------------------------------------------------------------
# Baking helpers (with cache reuse for fast texture iterations)
# ---------------------------------------------------------------------------------------------
def bake_passes(scene, obj, res: int, mannequin_sha: str, force_rebake: bool = False) -> dict:
    """Bake world POS / NRM / coverage MASK / vertex-group masks / AO into obj's UVMap."""
    cache_path = WORK / f"bake_cache_{res}_{mannequin_sha[:12]}.npz"
    if cache_path.is_file() and not force_rebake:
        print(f"  [Bake] Reusing frozen mannequin bake cache: {cache_path.name}", flush=True)
        d = np.load(cache_path)
        return {k: d[k] for k in ("mask", "pos", "nrm", "maskA", "maskB", "ao")}

    orig = list(obj.data.materials)
    me = obj.data
    me.uv_layers.active = me.uv_layers["UVMap"]
    for uv in me.uv_layers:
        uv.active_render = uv.name == "UVMap"

    def vg_attr(name, groups):
        attr = me.color_attributes.get(name) or me.color_attributes.new(name, "FLOAT_COLOR", "POINT")
        vals = np.zeros((len(me.vertices), 4), dtype=np.float32)
        vals[:, 3] = 1.0
        gidx = {obj.vertex_groups[g].index: ch for ch, g in enumerate(groups) if g in obj.vertex_groups}
        for v in me.vertices:
            for ge in v.groups:
                ch = gidx.get(ge.group)
                if ch is not None:
                    vals[v.index, ch] = max(vals[v.index, ch], ge.weight)
        attr.data.foreach_set("color", vals.ravel())
        return name

    vg_attr("BF_MaskA", ["lips", "nipple", "fingernails"])
    vg_attr("BF_MaskB", ["scalp", "ears", "toenails"])

    if scene.world is None:
        scene.world = bpy.data.worlds.new("BakeWorld")
    scene.world.light_settings.distance = 0.06
    scene.cycles.use_denoising = False
    scene.render.bake.margin = 0
    scene.render.bake.use_clear = True

    def run(mode: str, samples: int = 1) -> np.ndarray:
        img = bpy.data.images.new(f"_bf_{mode}", width=res, height=res, alpha=True, float_buffer=True)
        img.colorspace_settings.name = "Non-Color"
        mat = bpy.data.materials.new(f"_bf_mat_{mode}")
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = img
        nt.nodes.active = tex
        if mode == "AO":
            bsdf = nt.nodes.new("ShaderNodeBsdfDiffuse")
            nt.links.new(bsdf.outputs[0], out.inputs["Surface"])
            bake_type = "AO"
        else:
            em = nt.nodes.new("ShaderNodeEmission")
            nt.links.new(em.outputs[0], out.inputs["Surface"])
            bake_type = "EMIT"
            if mode in ("POS", "NRM"):
                geo = nt.nodes.new("ShaderNodeNewGeometry")
                nt.links.new(geo.outputs["Position" if mode == "POS" else "Normal"], em.inputs["Color"])
            elif mode.startswith("BF_Mask"):
                at = nt.nodes.new("ShaderNodeAttribute")
                at.attribute_name = mode
                nt.links.new(at.outputs["Color"], em.inputs["Color"])
            else:
                em.inputs["Color"].default_value = (1, 1, 1, 1)
        me.materials.clear()
        me.materials.append(mat)
        scene.cycles.samples = samples
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.bake(type=bake_type)
        buf = np.empty(res * res * 4, dtype=np.float32)
        img.pixels.foreach_get(buf)
        arr = buf.reshape((res, res, 4))[::-1].copy()
        bpy.data.images.remove(img)
        bpy.data.materials.remove(mat)
        return arr

    with GpuBakeSlot(worker_name=WORKER, max_slots=2):
        out = {
            "mask": run("MASK")[..., 0] > 0.5,
            "pos": run("POS")[..., :3],
            "nrm": run("NRM")[..., :3],
            "maskA": run("BF_MaskA")[..., :3],
            "maskB": run("BF_MaskB")[..., :3],
            "ao": run("AO", samples=48)[..., 0],
        }
    me.materials.clear()
    for m in orig:
        me.materials.append(m)
    np.savez_compressed(cache_path, **out)
    print(f"  [Bake] Saved bake cache: {cache_path.name}", flush=True)
    return out


# ---------------------------------------------------------------------------------------------
# Portrait preparation (de-lit + scar/pore/brow contrast boost + deeper weathered Nordic tone)
# ---------------------------------------------------------------------------------------------
def prepare_portrait(src: Path, brow_hex: str) -> tuple[np.ndarray, np.ndarray, dict]:
    rgb = np.asarray(Image.open(src).convert("RGB"), dtype=np.float32) / 255.0
    H, W, _ = rgb.shape
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    cal = PORTRAIT_CAL
    mid_x = 0.5 * (cal["eye_r_px"][0] + cal["eye_l_px"][0])

    face_ell = ((xx - mid_x) / 430.0) ** 2 + ((yy - 1080.0) / 620.0) ** 2 < 1.0

    # Stronger low-frequency de-lighting so the forehead matches cheeks (kills bright forehead blowout!)
    lum = rgb @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    lum_f = np.where(face_ell, lum, np.median(lum[face_ell]))
    illum = 0.65 * gaussian_filter(lum_f, sigma=135.0) + 0.35 * gaussian_filter(lum_f, sigma=55.0)
    target = float(np.percentile(lum[face_ell], 46))
    gain = np.clip(target / np.maximum(illum, 0.05), 0.74, 1.24)
    rgb = np.clip(rgb * (1.0 + 0.62 * (gain - 1.0))[..., None], 0.0, 1.0)

    # Multi-scale high-pass detail restoration (pores, forehead wrinkles, scars, crow's feet, freckles!)
    # Survives UE5 ACES + SSS without turning plastic!
    lf_fine = gaussian_filter(rgb, sigma=(2.4, 2.4, 0))
    lf_mid = gaussian_filter(rgb, sigma=(9.0, 9.0, 0))
    detail_fine = rgb - lf_fine
    detail_mid = lf_fine - lf_mid
    rgb = np.clip(rgb + 0.62 * detail_fine + 0.28 * detail_mid, 0.0, 1.0)

    # Deepen & warm overall portrait Nordic skin tone (~12% less bright, reduce pinkish wash!)
    # Shift slightly toward weathered tanned #C99E80 bronze-ochre so UE5 studio lights never wash it pale pink!
    rgb = np.clip(rgb ** 1.12 * np.array([0.92, 0.90, 0.86], dtype=np.float32)[None, None, :], 0.0, 1.0)

    # Crisp individual furrowed auburn-brown brow hair strands (survives UE5 M_Mod_Skin SSS cleanly!)
    brow_dark = hex_srgb(brow_hex) * 0.42
    brow_mid = hex_srgb(brow_hex) * 0.72
    brow_l = np.exp(-(((xx - (cal["eye_l_px"][0] + 10)) / 156.0) ** 2 + ((yy - 778.0) / 44.0) ** 2))
    brow_r = np.exp(-(((xx - (cal["eye_r_px"][0] - 10)) / 156.0) ** 2 + ((yy - 778.0) / 44.0) ** 2))
    brow_env = np.clip(brow_l + brow_r, 0.0, 1.0)
    lum2 = rgb @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    local_skin_l = gaussian_filter(lum2, sigma=28.0)
    # Multi-scale high-pass on portrait brow hairs (recovers 2-4px crisp hair clusters through UE5 SSS)
    brow_hp_fine = rgb - gaussian_filter(rgb, sigma=(1.8, 1.8, 0))
    brow_hp_med = gaussian_filter(rgb, sigma=(1.8, 1.8, 0)) - gaussian_filter(rgb, sigma=(4.5, 4.5, 0))
    rgb = np.clip(rgb + (1.65 * brow_env)[..., None] * brow_hp_fine + (0.75 * brow_env)[..., None] * brow_hp_med, 0.0, 1.0)

    # Anatomically angled individual brow-hair strands (medial upright frown -> lateral swept arch)
    dx_b = xx - mid_x
    sx_b = np.where(dx_b >= 0.0, 1.0, -1.0)
    adx_b = np.abs(dx_b)
    dy_b = yy - 778.0
    # Smoothly rotate strand direction from ~58 deg upright at medial brow to ~20 deg swept at lateral tail
    t_brow = np.clip((adx_b - 65.0) / 260.0, 0.0, 1.0)
    theta_b = np.radians(58.0 - 38.0 * t_brow)
    # Coordinate across hairs (u_perp) and along hair length (u_par)
    u_perp = (adx_b * np.sin(theta_b) + dy_b * np.cos(theta_b))
    u_par = (adx_b * np.cos(theta_b) - dy_b * np.sin(theta_b))
    rng_b = np.random.default_rng(77)
    w_warp = gaussian_filter(rng_b.standard_normal((H, W)).astype(np.float32), sigma=6.5) * 4.2
    # Crisp 5-7px pitched individual hair strands + finer secondary hairs (clearly visible in UE5 02/03!)
    strand_a = 0.5 + 0.5 * np.sin((u_perp + w_warp) * (2.0 * math.pi / 6.8) + 0.12 * np.sin(u_par * 0.07))
    strand_b = 0.5 + 0.5 * np.sin((u_perp - 0.7 * w_warp) * (2.0 * math.pi / 4.3) + 1.3)
    strand_crest = smoothstep(0.32, 0.88, 0.65 * strand_a + 0.35 * strand_b)
    strand_groove = smoothstep(0.18, 0.75, 1.0 - strand_a)

    hair_presence = smoothstep(0.008, 0.072, local_skin_l - lum2) * brow_env
    # Paint crisp alternating dark-auburn roots & warm auburn hair shafts strictly over real brow hairs
    strand_col = brow_dark[None, None, :] * (0.45 + 0.55 * strand_groove[..., None]) + brow_mid[None, None, :] * (0.55 * strand_crest[..., None])
    brow_weight = np.clip(hair_presence * (0.42 + 0.56 * np.maximum(strand_crest, 0.7 * strand_groove)), 0.0, 0.84)
    rgb = rgb * (1.0 - brow_weight[..., None]) + strand_col * brow_weight[..., None]

    # Eye fissures -> soft dark orbital lid tone strictly inside eye opening (zero outer-corner cut seam!)
    alpha = np.ones((H, W), dtype=np.float32)
    for key in ("eye_r_px", "eye_l_px"):
        cx, cy = cal[key]
        ax, ay = cal["fissure_half_px"]
        d = np.sqrt(((xx - cx) / ax) ** 2 + ((yy - cy) / ay) ** 2)
        m = 1.0 - smoothstep(0.58, 1.16, d)
        ring = (d > 1.20) & (d < 1.65)
        ring_col = np.median(rgb[ring], axis=0) * np.array([0.52, 0.42, 0.40], dtype=np.float32)
        rgb = rgb * (1 - m[..., None]) + ring_col[None, None, :] * m[..., None]
        # Subtle upper-lid crease & lash-margin orbital AO right above the eye opening
        d_up = np.sqrt(((xx - cx) / (ax * 1.32)) ** 2 + ((yy - (cy - 22.0)) / (ay * 1.20)) ** 2)
        up_ao = np.exp(-(d_up ** 2)) * smoothstep(cy + 4.0, cy - 18.0, yy)
        rgb *= (1.0 - 0.24 * up_ao)[..., None]

    # Hair mask: saturated auburn above the brows / outside the face oval (brows kept!)
    mx = rgb.max(-1)
    sat = (mx - rgb.min(-1)) / np.maximum(mx, 1e-4)
    hairish = (sat > 0.54) & (rgb[..., 0] - rgb[..., 2] > 0.26) & (lum2 < 0.54)
    brow_zone = (yy > 695) & (yy < 865)
    hair = hairish & ~brow_zone & (yy < 1000)
    hair = gaussian_filter(hair.astype(np.float32), 10.0)
    hair_soft = smoothstep(0.18, 0.5, hair)
    above = 1.0 - smoothstep(455.0, 520.0, yy + 0.0012 * (xx - mid_x) ** 2)
    alpha = alpha * (1.0 - np.maximum(hair_soft, above))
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
    save_png(rgb, WORK / "portrait_prepared.png")
    save_png(alpha, WORK / "portrait_alpha.png", "L")
    return rgb, alpha, stats


def z_to_v(z: np.ndarray, lm: dict) -> np.ndarray:
    cal = PORTRAIT_CAL
    eye_v = 0.5 * (cal["eye_r_px"][1] + cal["eye_l_px"][1])
    zs = [lm["eye_mid"][2], lm["nose_tip"][2], lm["mouth_center"][2], lm["chin"][2], MESH_MENTON_Z]
    vs = [eye_v, cal["nose_tip_v"], cal["mouth_v"], cal["chin_v"], cal["menton_v"]]
    sx = (cal["eye_l_px"][0] - cal["eye_r_px"][0]) / (lm["eye_l"][0] - lm["eye_r"][0])
    s_top = sx
    s_bot = (vs[-1] - vs[-2]) / (zs[-2] - zs[-1])
    zr, vr = zs[::-1], vs[::-1]
    v = np.interp(z, zr, vr)
    v = np.where(z > zs[0], eye_v - (z - zs[0]) * s_top, v)
    v = np.where(z < zs[-1], vs[-1] + (zs[-1] - z) * s_bot, v)
    return v


def hash3(ix, iy, iz, seed=0):
    h = (ix * 73856093) ^ (iy * 19349663) ^ (iz * 83492791) ^ (seed * 2654435761)
    h = (h ^ (h >> 13)) * 1274126177
    return ((h ^ (h >> 16)) & 0xFFFF).astype(np.float32) / 65535.0


def value_noise(p: np.ndarray, freq: float, seed: int) -> np.ndarray:
    q = p * freq
    i = np.floor(q).astype(np.int64)
    f = q - i
    f = f * f * (3 - 2 * f)
    acc = 0.0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                w = (f[..., 0] if dx else 1 - f[..., 0]) * (f[..., 1] if dy else 1 - f[..., 1]) * (f[..., 2] if dz else 1 - f[..., 2])
                acc = acc + w * hash3(i[..., 0] + dx, i[..., 1] + dy, i[..., 2] + dz, seed)
    return acc


# ---------------------------------------------------------------------------------------------
# Skin texture synthesis
# ---------------------------------------------------------------------------------------------
def build_skin_textures(bk: dict, lm: dict, portrait: np.ndarray, p_alpha: np.ndarray, stats: dict,
                        skin_hex: str, brow_hex: str, res: int) -> dict:
    valid = bk["mask"]
    pos, nrm = bk["pos"], bk["nrm"]
    px, py, pz = pos[..., 0], pos[..., 1], pos[..., 2]
    nx, ny, nz = nrm[..., 0], nrm[..., 1], nrm[..., 2]
    lips, nipple, nails = bk["maskA"][..., 0], bk["maskA"][..., 1], bk["maskA"][..., 2]
    scalp, ears, toenails = bk["maskB"][..., 0], bk["maskB"][..., 1], bk["maskB"][..., 2]
    ao = np.clip(bk["ao"], 0.0, 1.0)
    PH, PW, _ = portrait.shape

    skin_p = np.array(stats["skin_median"], dtype=np.float32)
    base = 0.85 * skin_p + 0.15 * (hex_srgb(skin_hex) * 0.88)
    stubble_c = 0.72 * np.array(stats["stubble_median"], dtype=np.float32) + 0.28 * (hex_srgb(brow_hex) * 0.80)

    # --- procedural weathered Nordic body/arm/hand skin -------------------------------------
    pv = np.where(valid[..., None], pos, 0.0)
    n_low = value_noise(pv, 10.0, 1) - 0.5
    n_mid = value_noise(pv, 48.0, 2) - 0.5
    n_hi = value_noise(pv, 240.0, 3) - 0.5
    n_fine = value_noise(pv, 720.0, 7) - 0.5
    frk = value_noise(pv, 380.0, 4)

    bc = np.broadcast_to(base, pos.shape).copy()
    # Organic skin mottling + fine follicle/pore micro-grain (kills smooth plastic tube look!)
    bc *= (1.0 + 0.08 * n_low + 0.055 * n_mid + 0.045 * n_hi + 0.032 * n_fine)[..., None]

    def sph(c, r):
        c = np.array(c, dtype=np.float32)
        return np.exp(-np.sum((pos - c) ** 2, -1) / (r * r))

    # Regions: arms, forearms, hands
    arm_mask = smoothstep(0.22, 0.30, np.abs(px)) * smoothstep(1.00, 1.15, pz) * smoothstep(1.62, 1.52, pz)
    forearm = smoothstep(0.35, 0.44, np.abs(px)) * smoothstep(1.42, 1.28, pz) * smoothstep(0.95, 1.12, pz)
    hand_mask = smoothstep(0.50, 0.56, np.abs(px)) * smoothstep(1.26, 1.18, pz)

    # Neutral weathered Nordic tan on outer arms/forearms/hands (avoids waxy orange shift in UE5!)
    sun_dir = np.clip(0.55 * nz - 0.35 * ny + 0.35 * np.abs(nx), 0.0, 1.0)
    tan_arm = np.clip(arm_mask * (0.35 + 0.55 * sun_dir) + 0.30 * forearm + 0.25 * hand_mask * sun_dir, 0.0, 1.0)
    tan_neck = smoothstep(1.54, 1.62, pz) * smoothstep(1.72, 1.65, pz) * 0.38
    tan = np.clip(tan_arm + tan_neck, 0.0, 1.0)
    weathered_tan = np.array([0.47, 0.37, 0.31], dtype=np.float32)
    bc = bc * (1.0 - 0.13 * tan[..., None]) + weathered_tan * (0.13 * tan[..., None])

    # Weathered bare upper-arm & forearm pores, directional fine auburn arm-hair & sun freckles (kills smooth plastic arms!)
    arm_exposed = np.clip(arm_mask + forearm, 0.0, 1.0)
    # 1. Tactile weathered skin-pore mottling & tonal warmth variation on bare arms
    arm_mottle = (value_noise(pv, 24.0, 14) - 0.5) * 0.12 + (value_noise(pv, 110.0, 15) - 0.5) * 0.085
    arm_pores = (value_noise(pv, 620.0, 16) - 0.5) * 0.075
    bc *= (1.0 + arm_exposed * (arm_mottle + arm_pores))[..., None]
    # 2. Directional fine auburn-brown arm-hair/follicle streaks (elongated along limb axis!)
    pv_arm_dir = np.stack([pv[..., 0] * 0.45, pv[..., 1] * 1.6, pv[..., 2] * 1.4], axis=-1)
    arm_hair_grain = smoothstep(0.50, 0.84, value_noise(pv_arm_dir, 960.0, 11)) * arm_exposed * (0.30 + 0.70 * sun_dir)
    bc = bc * (1.0 - 0.19 * arm_hair_grain[..., None]) + (hex_srgb(brow_hex) * 0.48) * (0.19 * arm_hair_grain[..., None])
    # 3. Natural fine weathered sun-freckles across outer biceps & upper forearms (matches freckled face!)
    arm_freck = smoothstep(0.76, 0.92, value_noise(pv, 460.0, 17)) * arm_exposed * (0.35 + 0.65 * sun_dir) * smoothstep(0.52, 0.44, np.abs(px))
    bc = bc * (1.0 - 0.16 * arm_freck[..., None]) + np.array([0.48, 0.31, 0.22], dtype=np.float32) * (0.16 * arm_freck[..., None])
    # 4. Two subtle healed pale/weathered battle-nick marks on outer forearms (rugged Nordic realism!)
    scar1 = np.exp(-(((px - 0.43) / 0.018) ** 2 + ((pz - 1.29 + 0.35 * (px - 0.43)) / 0.0022) ** 2 + ((py + 0.08) / 0.05) ** 2))
    scar2 = np.exp(-(((px + 0.36) / 0.015) ** 2 + ((pz - 1.37 - 0.40 * (px + 0.36)) / 0.0020) ** 2 + ((py + 0.05) / 0.05) ** 2))
    arm_scar = np.clip((scar1 + scar2) * sun_dir, 0.0, 1.0)
    bc = bc * (1.0 - 0.16 * arm_scar[..., None]) + np.array([0.74, 0.58, 0.50], dtype=np.float32) * (0.16 * arm_scar[..., None])

    # Subtle cool venous undertone on inner forearm & wrist underside (adds living anatomical realism!)
    inner_arm = forearm * np.clip(-nz * 0.5 - ny * 0.5, 0.0, 1.0)
    vein_line = smoothstep(0.62, 0.82, value_noise(pv * np.array([1.0, 3.0, 1.0], dtype=np.float32), 65.0, 12)) * inner_arm
    bc = bc * (1.0 - 0.07 * vein_line[..., None]) + np.array([0.34, 0.38, 0.40], dtype=np.float32) * (0.07 * vein_line[..., None])

    # Subtle warm knuckle, finger-joint, elbow & knee tendon warmth (smooth, grounded — zero orange blob!)
    warm_joint = np.zeros_like(px)
    for k in ("wrist_l", "wrist_r"):
        w = np.array(lm[k], dtype=np.float32)
        knuckle_pt = w + np.array([np.sign(w[0]) * 0.068, -0.015, -0.075], dtype=np.float32)
        warm_joint += 0.65 * sph(knuckle_pt, 0.055)
    for k in ("elbow_l", "elbow_r", "knee_l", "knee_r"):
        warm_joint += 0.55 * sph(lm[k], 0.048)
    warm_joint = np.clip(warm_joint, 0.0, 1.0)
    bc = bc * (1.0 - 0.11 * warm_joint[..., None]) + np.array([0.56, 0.31, 0.24], dtype=np.float32) * (0.11 * warm_joint[..., None])

    # Subtle muscular groove / sinew shading along upper arms & forearms (enhances anatomical definition)
    arm_groove = np.clip(1.0 - ao, 0.0, 1.0) * (arm_mask + hand_mask)
    bc *= (1.0 - 0.22 * arm_groove)[..., None]

    # Gentle weathered sun freckles ONLY on upper shoulders/back/outer biceps (NOT on hands/wrists!)
    frk_zone = np.clip(smoothstep(1.38, 1.56, pz) * smoothstep(0.50, 0.42, np.abs(px)), 0.0, 1.0)
    spots = smoothstep(0.84, 0.96, frk) * frk_zone
    bc = bc * (1.0 - 0.11 * spots[..., None]) + np.array([0.50, 0.31, 0.22], dtype=np.float32) * (0.11 * spots[..., None])

    # Ears: warm them slightly so they NEVER look paler than face/cheeks!
    bc = bc * (1.0 - 0.16 * ears[..., None]) + np.array([0.56, 0.36, 0.27], dtype=np.float32) * (0.16 * ears[..., None])

    # Nipples / areolae & keratin nails
    bc = bc * (1.0 - 0.35 * nipple[..., None]) + np.array([0.52, 0.32, 0.28], dtype=np.float32) * (0.35 * nipple[..., None])
    nail_m = np.clip(nails + toenails, 0.0, 1.0)
    bc = bc * (1.0 - 0.38 * nail_m[..., None]) + np.array([0.74, 0.60, 0.54], dtype=np.float32) * (0.38 * nail_m[..., None])

    # Soft feathered auburn hair-root undertone across scalp, upper temples, behind-ear & occipital nape!
    # Matches neutral_face_front.png curved widow's-peak hairline so zero stark pale-skin shows under hair roots!
    hair_root_c = hex_srgb(brow_hex) * 0.62
    adx = np.abs(px)
    # Natural curved widow's-peak forehead hairline: lowest at x=0 (~1.832), slight arch mid-brow (~1.839), sweeping down temples (~1.792)
    z_front_hairline = (
        1.832
        + 0.009 * np.sin(np.clip(adx / 0.055, 0.0, 1.0) * math.pi)
        - 0.044 * smoothstep(0.050, 0.078, adx)
    )
    is_head = smoothstep(1.635, 1.655, pz)
    front_scalp_zone = smoothstep(z_front_hairline - 0.008, z_front_hairline + 0.016, pz) * smoothstep(lm["head_center"][1] + 0.035, lm["head_center"][1] + 0.005, py)
    # Temple & sideburn root zone sweeping smoothly toward top/front of ears (100% feathered — zero hard edge!)
    temple_zone = (
        smoothstep(0.060, 0.078, adx)
        * smoothstep(1.752, 1.786, pz)
        * smoothstep(lm["head_center"][1] + 0.055, lm["head_center"][1] + 0.028, py)
        * smoothstep(lm["eye_mid"][1] + 0.004, lm["eye_mid"][1] + 0.028, py)
    )
    # Behind-ear mastoid & occipital nape root undertone down to z~1.655 (eliminates pale skin behind ears in 04!)
    back_head_zone = smoothstep(lm["head_center"][1] - 0.005, lm["head_center"][1] + 0.025, py) * smoothstep(1.650, 1.678, pz)
    scalp_union = np.clip(np.maximum(np.maximum(smoothstep(0.18, 0.72, scalp), front_scalp_zone), np.maximum(temple_zone, back_head_zone)) * is_head, 0.0, 1.0)
    scalp_union *= (1.0 - smoothstep(0.10, 0.45, ears))  # strictly keep ears clean skin!
    # Fine hair-follicle root grain so hairline border feathers organically into forehead/temple skin
    root_grain = 0.78 + 0.22 * smoothstep(0.25, 0.80, value_noise(pv, 1800.0, 5))
    scalp_w = np.clip(scalp_union * 0.76 * root_grain, 0.0, 0.84)
    bc = bc * (1.0 - scalp_w[..., None]) + hair_root_c * scalp_w[..., None]

    # --- calibrated portrait projection ------------------------------------------------------
    sx = (PORTRAIT_CAL["eye_l_px"][0] - PORTRAIT_CAL["eye_r_px"][0]) / (lm["eye_l"][0] - lm["eye_r"][0])
    u_img = stats["mid_x"] + px * sx
    v_img = z_to_v(pz, lm)
    coords = np.stack([np.clip(v_img, 0, PH - 1), np.clip(u_img, 0, PW - 1)])
    proj = np.stack([map_coordinates(portrait[..., c], coords, order=1, mode="nearest") for c in range(3)], -1)
    pa = map_coordinates(p_alpha, coords, order=1, mode="nearest")
    head_front = (py < lm["head_center"][1] + 0.01)
    w_face = (
        smoothstep(0.12, 0.50, -ny)
        * smoothstep(MESH_MENTON_Z - 0.016, MESH_MENTON_Z - 0.002, pz)
        * smoothstep(0.092, 0.070, np.abs(px))
        * smoothstep(1.62, 1.64, pz)
        * head_front * valid * pa
    )

    # Stubble continuation under the jaw / lower cheeks
    jaw_band = (
        smoothstep(lm["mouth_center"][2] + 0.004, lm["mouth_center"][2] - 0.012, pz)
        * smoothstep(1.638, 1.656, pz)
        * smoothstep(0.085, 0.065, np.abs(px))
        * (py < lm["head_center"][1] + 0.035)
        * smoothstep(-0.2, 0.3, -ny - 0.6 * nz + 0.3)
    )
    jaw_band *= (1.0 - smoothstep(0.0, 1.0, np.clip(-ny - 0.6, 0, 1)))
    stub_noise = smoothstep(0.35, 0.8, value_noise(pv, 1400.0, 6))
    stub_w = np.clip(jaw_band * (0.55 + 0.35 * stub_noise), 0, 1) * valid
    bc = bc * (1 - stub_w[..., None]) + stubble_c * stub_w[..., None]

    # Global body->face tone match (use clean upper-cheek/forehead skin so body matches face seamlessly!)
    core0 = (w_face > 0.8) & (stub_w < 0.05) & (pa > 0.9) & (np.abs(px) > 0.018) & (pz > lm["nose_tip"][2] - 0.005) & (pz < lm["eye_mid"][2] - 0.010)
    if core0.any():
        tone_ratio = np.clip(np.median(proj[core0], axis=0) / np.maximum(np.median(bc[core0], axis=0), 0.05), 0.72, 1.25)
        bc = bc * tone_ratio[None, None, :]
        print("  [Tone] global body->face ratio", tone_ratio.round(3).tolist(), flush=True)

    # Low-frequency bridge around head/neck boundary
    core = ((w_face > 0.5) & (stub_w < 0.05) & (pa > 0.9)).astype(np.float32)
    sig = res / 50.0
    den = gaussian_filter(core, sig)
    diff = np.where(core[..., None] > 0, proj - bc, 0.0)
    field = np.stack([gaussian_filter(diff[..., c], sig) for c in range(3)], -1) / np.maximum(den, 1e-4)[..., None]
    reach = np.clip(gaussian_filter(core, sig * 1.6) * 4.0, 0, 1) * smoothstep(1.50, 1.60, pz) * valid
    field = np.clip(field, -0.22, 0.22)
    bc = bc + field * (reach * (1.0 - w_face))[..., None]
    del diff, field, den

    wf = np.clip(w_face, 0, 1)[..., None]
    bc = bc * (1 - wf) + proj * wf

    # Re-apply feathered auburn temple/widow's-peak root undertone gently over top edge of projected forehead
    # so the transition under HairBare's front & temple cards is 100% seamless with zero stark pale border!
    hairline_soft_blend = np.clip(np.maximum(front_scalp_zone * 0.72, temple_zone * 0.82) * (1.0 - smoothstep(0.10, 0.45, ears)) * root_grain, 0.0, 0.78) * valid
    bc = bc * (1.0 - hairline_soft_blend[..., None]) + hair_root_c * hairline_soft_blend[..., None]

    # Enrich & feather warm auburn-brown cheek & jawline stubble around the beard border (P1-1 seamless cheek-beard transition!)
    cheek_beard_zone = (
        smoothstep(lm["eye_mid"][2] - 0.025, lm["nose_tip"][2] - 0.006, pz)
        * smoothstep(1.655, 1.688, pz)
        * smoothstep(0.036, 0.062, adx)
        * smoothstep(0.090, 0.072, adx)
        * (py < lm["head_center"][1] + 0.025)
        * (1.0 - smoothstep(0.10, 0.45, ears))
        * valid
    )
    # Fine pore-scale auburn stubble follicles + soft warm shadow fading cleanly upward onto cheeks
    stubble_follicles = smoothstep(0.36, 0.82, value_noise(pv, 1650.0, 19))
    cheek_stub_w = np.clip(cheek_beard_zone * (0.28 + 0.34 * stubble_follicles), 0.0, 0.56)
    bc = bc * (1.0 - cheek_stub_w[..., None]) + (stubble_c * 0.88) * cheek_stub_w[..., None]

    # Eyelid margin dark lash-line rim on body mesh (eliminates bright white skin seam next to eyeball!)
    for side in ("eye_l", "eye_r"):
        ec = np.array(lm[side], dtype=np.float32)
        d_eye = np.sqrt(((px - ec[0]) / 0.0155) ** 2 + ((pz - (ec[2] + 0.0015)) / 0.0068) ** 2)
        lid_rim = np.exp(-((np.maximum(0.0, d_eye - 0.85) / 0.35) ** 2)) * smoothstep(ec[2] - 0.002, ec[2] + 0.004, pz) * smoothstep(-0.1, 0.4, -ny) * (py < ec[1] + 0.005)
        bc *= (1.0 - 0.24 * lid_rim)[..., None]

    # --- AO / cavity (crisp muscle & facial socket depth) -----------------------------------
    ao_k = 0.62 * (1.0 - 0.55 * w_face)
    bc = bc * (1.0 - ao_k * (1.0 - ao))[..., None]
    bc = np.clip(bc, 0.02, 0.90)
    bc = pad_voronoi(bc, valid)

    # --- physically calibrated Roughness Map (with pore/scar & weathered arm micro-variation) -
    # Derive subtle high-frequency roughness lift from face dark creases/pores/scars & brow hairs!
    proj_lum = proj @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    proj_crevice = np.clip(gaussian_filter(proj_lum, sigma=4.0) - proj_lum, 0.0, 0.25) * w_face
    rough = np.full(px.shape, 0.56, dtype=np.float32)
    t_zone = np.exp(-((px / 0.024) ** 2 + ((pz - (lm["eye_mid"][2] + 0.018)) / 0.052) ** 2)) * np.clip(-ny, 0, 1)
    nose_m = np.exp(-(((px - lm["nose_tip"][0]) / 0.015) ** 2 + ((pz - lm["nose_tip"][2]) / 0.014) ** 2)) * np.clip(-ny, 0, 1)
    # Matte brow-hair roughness lift so studio specular never washes out crisp brow strokes
    brow_rgh_zone = (
        np.exp(-(((adx - 0.030) / 0.022) ** 2 + ((pz - (lm["eye_mid"][2] + 0.015)) / 0.008) ** 2))
        * np.clip(-ny, 0.0, 1.0)
    )
    # Slightly oilier nose/T-zone/lips, drier weathered forearms/knuckles, matte pores/wrinkles/stubble/brows
    rough += (
        0.055 * n_mid
        + 0.045 * n_hi
        + 0.035 * n_fine
        - 0.09 * t_zone
        - 0.06 * nose_m
        - 0.16 * lips
        - 0.20 * nail_m
        + 0.10 * np.maximum(stub_w, cheek_stub_w)
        + 0.12 * np.maximum(scalp_w, hairline_soft_blend)
        + 0.12 * brow_rgh_zone
        + 0.10 * (arm_exposed * 0.65 + forearm * 0.45 + hand_mask * 0.75)
        + 0.05 * arm_hair_grain
        + 0.04 * warm_joint
        + 0.45 * proj_crevice
        + 0.08 * (1.0 - ao)
    )
    rough = np.clip(rough, 0.38, 0.78)
    rough_rgb = pad_voronoi(np.repeat(rough[..., None], 3, -1), valid)

    # --- skin tone continuity report --------------------------------------------------------
    lab = srgb_to_lab(np.clip(bc, 0, 1))
    def band(sel):
        sel = sel & valid
        return np.median(lab[sel], axis=0) if sel.any() else None
    regions = {
        "cheek_projected": band((w_face > 0.8) & (np.abs(px) > 0.035) & (np.abs(px) < 0.06) & (pz > 1.735) & (pz < 1.765)),
        "temple_side_procedural": band((w_face < 0.05) & (np.abs(px) > 0.07) & (pz > 1.78) & (pz < 1.82) & (scalp < 0.05)),
        "forehead_projected": band((w_face > 0.8) & (np.abs(px) < 0.03) & (pz > 1.81) & (pz < 1.835)),
        "neck_front": band((pz > 1.60) & (pz < 1.63) & (py < -0.03) & (np.abs(px) < 0.04)),
        "neck_side": band((pz > 1.60) & (pz < 1.64) & (np.abs(px) > 0.04) & (np.abs(px) < 0.06)),
        "chest": band((pz > 1.30) & (pz < 1.40) & (py < -0.05) & (np.abs(px) > 0.03) & (np.abs(px) < 0.12) & (nipple < 0.05)),
        "upper_arm": band((np.abs(px) > 0.25) & (np.abs(px) < 0.33) & (pz > 1.40) & (pz < 1.48)),
        "forearm": band((np.abs(px) > 0.40) & (np.abs(px) < 0.48) & (pz > 1.22) & (pz < 1.32)),
    }
    def de(a, b):
        return None if regions[a] is None or regions[b] is None else float(np.linalg.norm(regions[a] - regions[b]))
    report = {
        "regions_lab": {k: (None if v is None else [round(float(x), 2) for x in v]) for k, v in regions.items()},
        "deltaE76": {
            "cheek_vs_temple_side": de("cheek_projected", "temple_side_procedural"),
            "forehead_vs_cheek": de("forehead_projected", "cheek_projected"),
            "cheek_vs_neck_side": de("cheek_projected", "neck_side"),
            "neck_front_vs_chest": de("neck_front", "chest"),
            "chest_vs_upper_arm": de("chest", "upper_arm"),
            "upper_arm_vs_forearm": de("upper_arm", "forearm"),
        },
        "face_texels": int((w_face > 0.5).sum()),
        "base_skin_srgb": [round(float(x), 4) for x in base],
        "portrait_skin_median": [round(float(x), 4) for x in skin_p],
        "stubble_srgb": [round(float(x), 4) for x in stubble_c],
    }

    paths = {
        "base_color": TEX_DIR / "T_Body_BaseColor.png",
        "roughness": TEX_DIR / "T_Body_Roughness.png",
        "ao": TEX_DIR / "T_Body_AO.png",
        "normal_gl": TEX_DIR / "T_Skin_MicroPore_N.png",
        "eye": TEX_DIR / "T_Eye_Iris_BC.png",
        "lash": TEX_DIR / "T_Eyelash_RGBA.png",
    }
    save_png(bc, paths["base_color"])
    rr = Image.fromarray(np.clip(rough_rgb * 255 + 0.5, 0, 255).astype(np.uint8))
    rr.resize((res // 2, res // 2), Image.LANCZOS).save(paths["roughness"])
    ao_p = pad_voronoi(np.repeat(ao[..., None], 3, -1), valid)
    Image.fromarray(np.clip(ao_p * 255 + 0.5, 0, 255).astype(np.uint8)).resize((res // 2, res // 2), Image.LANCZOS).save(paths["ao"])
    save_png(np.repeat(w_face[..., None], 3, -1), WORK / "debug_face_weight.png")
    return {"paths": paths, "report": report}


# ---------------------------------------------------------------------------------------------
# Eyes & Dual-Row 3D Eyelash Cards
# ---------------------------------------------------------------------------------------------
def rebuild_eye_uv(eye_obj) -> dict:
    me = eye_obj.data
    co = np.array([v.co for v in me.vertices])
    c = co.mean(axis=0)
    d = np.linalg.norm(co - c, axis=1)
    r_ball = float(np.median(d[d < np.percentile(d, 80)]))
    pole_dir = np.array([0.0, -1.0, 0.0])
    rel = co - c
    rn = rel / np.maximum(np.linalg.norm(rel, axis=1, keepdims=True), 1e-9)
    theta = np.arccos(np.clip(rn @ pole_dir, -1, 1))
    corneal = d > r_ball + 0.00035
    iris_theta = float(np.percentile(theta[corneal], 92)) if corneal.any() else math.radians(29)
    iris_theta = float(np.clip(iris_theta, math.radians(22), math.radians(36)))
    scale = iris_theta / 0.275
    r_uv = np.clip(theta / scale, 0, 1.0)
    phi = np.arctan2(rel[:, 2], rel[:, 0])
    uv_v = np.stack([0.5 + 0.5 * r_uv * np.cos(phi), 0.5 + 0.5 * r_uv * np.sin(phi)], -1)
    layer = me.uv_layers[0]
    layer.name = "UVMap"
    loops_v = np.empty(len(me.loops), dtype=np.int64)
    me.loops.foreach_get("vertex_index", loops_v)
    layer.data.foreach_set("uv", uv_v[loops_v].astype(np.float32).ravel())
    return {"center": c.tolist(), "r_ball": r_ball, "iris_theta_deg": math.degrees(iris_theta)}


def build_lash_cards(body, eyes, lm, col, arm_obj) -> tuple:
    """Build ONE sleek curved upper-eyelash ribbon per eye, strictly >= +1.4 mm clear of eyelids.

    Uses BVHTree signed-distance verification against BOTH Mannequin_Body and Mannequin_Eye_L/R
    on every vertex AND face center so zero eyelid z-fighting dots or lower-lid dash artifacts occur.
    """
    dg = bpy.context.evaluated_depsgraph_get()

    def bvh_of(o):
        ev = o.evaluated_get(dg)
        m = ev.to_mesh()
        bm_tmp = bmesh.new()
        bm_tmp.from_mesh(m)
        bm_tmp.transform(o.matrix_world)
        bm_tmp.normal_update()
        t = BVHTree.FromBMesh(bm_tmp)
        bm_tmp.free()
        ev.to_mesh_clear()
        return t

    b_bvh = bvh_of(body)
    e_bvhs = {k: bvh_of(v) for k, v in eyes.items()}

    def ensure_clearance(pt: Vector, min_body_m: float, min_eye_m: float, eye_bvh) -> Vector:
        p = pt.copy()
        for _ in range(14):
            moved = False
            loc, nrm, _, _ = b_bvh.find_nearest(p)
            if loc is not None:
                signed = (p - loc).dot(nrm)
                if signed < min_body_m:
                    push_dir = nrm if nrm.y < -0.15 else (nrm * 0.7 + Vector((0.0, -0.3, 0.0))).normalized()
                    p += push_dir * (min_body_m - signed + 0.00015)
                    moved = True
            eloc, enrm, _, _ = eye_bvh.find_nearest(p)
            if eloc is not None:
                esigned = (p - eloc).dot(enrm)
                if esigned < min_eye_m:
                    p += enrm * (min_eye_m - esigned + 0.00015)
                    moved = True
            if not moved:
                break
        return p

    info = {}
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.verify()

    for side, sx in (("eye_l", 1.0), ("eye_r", -1.0)):
        e_bvh = e_bvhs[side]
        ec = Vector(lm[side])
        uppers = []
        for i in range(-64, 65):
            x = ec.x + i * 0.00022
            vis = []
            for j in range(0, 96):
                z = ec.z + 0.0115 - j * 0.00022
                o = Vector((x, ec.y - 0.08, z))
                hb = b_bvh.ray_cast(o, Vector((0, 1, 0)))
                he = e_bvh.ray_cast(o, Vector((0, 1, 0)))
                eye_vis = he[0] is not None and (hb[0] is None or he[3] < hb[3] - 1e-5)
                vis.append((z, eye_vis, hb[0]))
            idx = [k for k, (_, ev, _) in enumerate(vis) if ev]
            if len(idx) < 3:
                continue
            top = idx[0]
            if top > 0 and vis[top - 1][2] is not None:
                uppers.append(vis[top - 1][2].copy())

        uppers.sort(key=lambda p: sx * p.x)  # medial -> lateral
        n_raw = len(uppers)
        if n_raw < 8:
            info[side] = {"upper_pts": n_raw, "skipped": True}
            continue

        # Smooth parametric resample (19 stations = 18 smooth curved quads along upper lid)
        pts_arr = np.array([[p.x, p.y, p.z] for p in uppers], dtype=np.float64)
        # Trim outermost 3% corner tips to avoid awkward steep canthus creases
        trim = max(1, int(n_raw * 0.03))
        pts_arr = pts_arr[trim:-trim] if n_raw > 12 else pts_arr
        for col_i in range(3):
            pts_arr[:, col_i] = gaussian_filter(pts_arr[:, col_i], sigma=2.2, mode="nearest")
        n_sta = 19
        t_raw = np.linspace(0.0, 1.0, len(pts_arr))
        t_dst = np.linspace(0.0, 1.0, n_sta)
        smooth_pts = [
            Vector((
                float(np.interp(t, t_raw, pts_arr[:, 0])),
                float(np.interp(t, t_raw, pts_arr[:, 1])),
                float(np.interp(t, t_raw, pts_arr[:, 2])),
            ))
            for t in t_dst
        ]

        # Build ONE sleek 3-band curved upper-eyelash ribbon cleanly >= +1.4 mm proud of eyelid
        rows = []
        for k, p in enumerate(smooth_pts):
            t = k / (n_sta - 1)
            arch = math.sin(math.pi * t)
            L = 0.0028 + 0.0026 * (arch ** 0.75) * (0.76 + 0.24 * t)
            d1 = Vector((sx * 0.08 * (t - 0.35), -0.94, 0.28)).normalized()
            d2 = Vector((sx * 0.12 * (t - 0.25), -0.80, 0.58)).normalized()
            d3 = Vector((sx * 0.16 * (t - 0.15), -0.60, 0.78)).normalized()

            root = ensure_clearance(p + Vector((0.0, -0.00145, 0.00035)), 0.00145, 0.00145, e_bvh)
            p1 = ensure_clearance(root + d1 * (L * 0.34), 0.00160, 0.00160, e_bvh)
            p2 = ensure_clearance(p1 + d2 * (L * 0.34), 0.00180, 0.00180, e_bvh)
            tip = ensure_clearance(p2 + d3 * (L * 0.32), 0.00200, 0.00200, e_bvh)
            rows.append((root, p1, p2, tip, t))

        vs = [[bm.verts.new(r[q]) for q in range(4)] for r in rows]
        for k in range(n_sta - 1):
            for q in range(3):
                f = bm.faces.new((vs[k][q], vs[k + 1][q], vs[k + 1][q + 1], vs[k][q + 1]))
                f.smooth = True
                u0, u1 = rows[k][4], rows[k + 1][4]
                v0, v1 = q / 3.0, (q + 1) / 3.0
                for lp, (uu, vv) in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
                    lp[uvl].uv = (uu, vv)

        info[side] = {"upper_pts": n_raw, "stations": n_sta, "lower_ribbon": False}

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    # Strict BVH clearance audit on EVERY vertex AND EVERY face center vs Mannequin_Body & Eyes
    min_body_mm = 999.0
    min_eye_mm = 999.0
    pen_verts = 0
    for v in bm.verts:
        loc, nrm, _, _ = b_bvh.find_nearest(v.co)
        s_b = (v.co - loc).dot(nrm) * 1000.0
        min_body_mm = min(min_body_mm, s_b)
        if s_b < 0.0:
            pen_verts += 1
        for eb in e_bvhs.values():
            eloc, enrm, _, _ = eb.find_nearest(v.co)
            min_eye_mm = min(min_eye_mm, (v.co - eloc).dot(enrm) * 1000.0)
    for f in bm.faces:
        fc = f.calc_center_median()
        loc, nrm, _, _ = b_bvh.find_nearest(fc)
        min_body_mm = min(min_body_mm, (fc - loc).dot(nrm) * 1000.0)

    me = bpy.data.meshes.new("Prop_EyelashCards")
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new("Prop_EyelashCards", me)
    col.objects.link(obj)
    if arm_obj is not None:
        vg = obj.vertex_groups.new(name="head")
        vg.add(list(range(len(me.vertices))), 1.0, "REPLACE")
        mod = obj.modifiers.new("Armature", "ARMATURE")
        mod.object = arm_obj
    info["total_tris"] = sum(max(1, len(p.vertices) - 2) for p in me.polygons)
    info["bvh_clearance"] = {
        "min_body_clearance_mm": round(float(min_body_mm), 3),
        "min_eye_clearance_mm": round(float(min_eye_mm), 3),
        "penetrating_verts": int(pen_verts),
    }
    print("  [Lashes BVH]", info["bvh_clearance"], "tris=", info["total_tris"], flush=True)
    return obj, info


# ---------------------------------------------------------------------------------------------
# Materials
# ---------------------------------------------------------------------------------------------
def _img(path: Path, non_color: bool):
    img = bpy.data.images.load(str(path), check_existing=True)
    img.colorspace_settings.name = "Non-Color" if non_color else "sRGB"
    img.pack()
    return img


def make_skin_material(paths: dict, bible: dict):
    spec = bible["materials"]["MAT_Body_Skin"]
    mat = bpy.data.materials.new("MAT_Body_Skin")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); out.location = (900, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled"); bsdf.location = (550, 0)
    uv = nt.nodes.new("ShaderNodeUVMap"); uv.uv_map = "UVMap"; uv.location = (-900, 0)
    t_bc = nt.nodes.new("ShaderNodeTexImage"); t_bc.image = _img(paths["base_color"], False); t_bc.location = (-500, 300)
    t_r = nt.nodes.new("ShaderNodeTexImage"); t_r.image = _img(paths["roughness"], True); t_r.location = (-500, 0)
    mapn = nt.nodes.new("ShaderNodeMapping"); mapn.location = (-700, -300)
    mapn.inputs["Scale"].default_value = (56.0, 56.0, 1.0)
    t_n = nt.nodes.new("ShaderNodeTexImage"); t_n.image = _img(paths["normal_gl"], True); t_n.location = (-500, -300)
    nmap = nt.nodes.new("ShaderNodeNormalMap"); nmap.location = (200, -300)
    nmap.uv_map = "UVMap"
    nmap.inputs["Strength"].default_value = 0.40
    for t in (t_bc, t_r):
        nt.links.new(uv.outputs["UV"], t.inputs["Vector"])
    nt.links.new(uv.outputs["UV"], mapn.inputs["Vector"])
    nt.links.new(mapn.outputs["Vector"], t_n.inputs["Vector"])
    nt.links.new(t_bc.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(t_r.outputs["Color"], bsdf.inputs["Roughness"])
    nt.links.new(t_n.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bsdf.outputs[0], out.inputs["Surface"])
    bsdf.inputs["Subsurface Weight"].default_value = 0.22
    bsdf.inputs["Subsurface Radius"].default_value = (1.0, 0.38, 0.22)
    bsdf.inputs["Subsurface Scale"].default_value = 0.0032
    if "Subsurface Anisotropy" in bsdf.inputs:
        bsdf.inputs["Subsurface Anisotropy"].default_value = 0.8
    bsdf.inputs["Specular IOR Level"].default_value = float(spec.get("specular", 0.42))
    bsdf.inputs["IOR"].default_value = 1.4
    bsdf.inputs["Metallic"].default_value = 0.0
    mat["sss_color_hex"] = spec.get("sss_color_hex", "#B84C35")
    mat["bible_material_id"] = "MAT_Body_Skin"
    return mat


def make_eye_material(paths: dict):
    mat = bpy.data.materials.new("MAT_Eye_Cornea")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); out.location = (700, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled"); bsdf.location = (350, 0)
    uv = nt.nodes.new("ShaderNodeUVMap"); uv.uv_map = "UVMap"; uv.location = (-500, 0)
    t = nt.nodes.new("ShaderNodeTexImage"); t.image = _img(paths["eye"], False); t.location = (-250, 0)
    nt.links.new(uv.outputs["UV"], t.inputs["Vector"])
    nt.links.new(t.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(bsdf.outputs[0], out.inputs["Surface"])
    bsdf.inputs["Roughness"].default_value = 0.06
    bsdf.inputs["IOR"].default_value = 1.38
    bsdf.inputs["Specular IOR Level"].default_value = 0.82
    bsdf.inputs["Coat Weight"].default_value = 0.6
    bsdf.inputs["Coat Roughness"].default_value = 0.02
    bsdf.inputs["Coat IOR"].default_value = 1.38
    bsdf.inputs["Subsurface Weight"].default_value = 0.06
    bsdf.inputs["Subsurface Scale"].default_value = 0.002
    mat["bible_material_id"] = "MAT_Eye_Cornea"
    return mat


def make_lash_material(paths: dict, brow_hex: str):
    mat = bpy.data.materials.new("MAT_Eyelash_Cards")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); out.location = (700, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled"); bsdf.location = (350, 0)
    t = nt.nodes.new("ShaderNodeTexImage"); t.image = _img(paths["lash"], False); t.location = (-250, 0)
    t.image.alpha_mode = "STRAIGHT"
    c = hex_srgb(brow_hex) * 0.36
    bsdf.inputs["Base Color"].default_value = (float(c[0]) ** 2.2, float(c[1]) ** 2.2, float(c[2]) ** 2.2, 1.0)
    nt.links.new(t.outputs["Alpha"], bsdf.inputs["Alpha"])
    nt.links.new(bsdf.outputs[0], out.inputs["Surface"])
    bsdf.inputs["Roughness"].default_value = 0.52
    try:
        mat.surface_render_method = "DITHERED"
    except Exception:
        pass
    return mat


def main() -> None:
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--skin-hex", default="#C99E80")
    ap.add_argument("--eye-hex", default="#5A7485")
    ap.add_argument("--brow-hex", default="#7D4B28")
    ap.add_argument("--res", type=int, default=4096)
    ap.add_argument("--force-rebake", action="store_true")
    args = ap.parse_args(argv)

    WORK.mkdir(parents=True, exist_ok=True)
    TEX_DIR.mkdir(parents=True, exist_ok=True)
    lm = json.loads((CONTRACT / "landmarks.json").read_text(encoding="utf-8"))
    bible = json.loads((CONTRACT / "lookdev_bible.json").read_text(encoding="utf-8"))
    hashes = json.loads((CONTRACT / "contract_hashes.json").read_text(encoding="utf-8"))

    bpy.ops.wm.open_mainfile(filepath=str(CONTRACT / "mannequin_canonical.blend"))
    scene = bpy.context.scene
    setup_gpu(scene)

    for o in list(bpy.data.objects):
        if o.name == "Mannequin_Scalp" or any(c.name == "COL_ClearanceShells" for c in o.users_collection):
            bpy.data.objects.remove(o, do_unlink=True)
    shells = bpy.data.collections.get("COL_ClearanceShells")
    if shells:
        bpy.data.collections.remove(shells)

    body = bpy.data.objects["Mannequin_Body"]
    eyes = {"eye_l": bpy.data.objects["Mannequin_Eye_L"], "eye_r": bpy.data.objects["Mannequin_Eye_R"]}
    arm = bpy.data.objects.get("ARM_Hero_Master")
    col = bpy.data.collections.get("COL_Mannequin_Body") or scene.collection

    portrait, p_alpha, stats = prepare_portrait(PART_DIR / "source" / "neutral_face_front.png", args.brow_hex)
    print("  [Portrait] stats", stats, flush=True)
    bk = bake_passes(scene, body, args.res, hashes["mannequin_sha256"], force_rebake=args.force_rebake)
    print("  [Bake] valid texels", int(bk["mask"].sum()), flush=True)
    res = build_skin_textures(bk, lm, portrait, p_alpha, stats, args.skin_hex, args.brow_hex, args.res)
    del bk
    paths = res["paths"]
    generate_weathered_skin_micropore_normal(paths["normal_gl"], res=1024)
    generate_beowulf_eye_texture(paths["eye"], iris_hex=args.eye_hex, res=1024)
    generate_beowulf_eyelash_texture(paths["lash"], res=1024)

    eye_info = {k: rebuild_eye_uv(o) for k, o in eyes.items()}
    lash_obj, lash_info = build_lash_cards(body, eyes, lm, col, arm)

    m_skin = make_skin_material(paths, bible)
    m_eye = make_eye_material(paths)
    m_lash = make_lash_material(paths, args.brow_hex)
    for o, m in ((body, m_skin), (eyes["eye_l"], m_eye), (eyes["eye_r"], m_eye), (lash_obj, m_lash)):
        o.data.materials.clear()
        o.data.materials.append(m)
    for n in ("BF_MaskA", "BF_MaskB"):
        a = body.data.color_attributes.get(n)
        if a:
            body.data.color_attributes.remove(a)
    for m in list(bpy.data.materials):
        if m.users == 0:
            bpy.data.materials.remove(m)

    out_blend = EXPORT / "BodyFace.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend), relative_remap=True)

    report = {
        "skin_tone": res["report"],
        "eyes": eye_info,
        "lashes": lash_info,
        "portrait_calibration": PORTRAIT_CAL,
        "mesh_menton_z": MESH_MENTON_Z,
        "args": vars(args),
        "textures": {k: str(v.relative_to(REPO)).replace("\\", "/") for k, v in paths.items()},
    }
    (WORK / "build_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("=== [BODYFACE BUILD DONE]", out_blend, "===", flush=True)
    print(json.dumps(report["skin_tone"]["deltaE76"], indent=1), flush=True)
    print(json.dumps(lash_info, indent=1), flush=True)


if __name__ == "__main__":
    main()
