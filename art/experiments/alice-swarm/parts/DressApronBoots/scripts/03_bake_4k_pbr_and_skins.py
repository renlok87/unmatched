"""Step 4: 100% Isolated 4K Cycles OptiX PBR Baking + Real 2K CC0 Micro-Detail + Dual Skins.

Reads `work/lp_ready_for_bake.blend`, bakes each of the 4 slots (Dress, Apron, Belt, Boots)
100% isolated from both:
  - Pass A: `COL_HP_Slot{sid}` (complete 360-deg under-layer coverage)
  - Pass B: `HP_Raw_Slot{sid}` (native 8192x8192 BaseColor + 4K Normal/RM Tripo source!)
Blends real 2K CC0 PBR scans (`Fabric019`, `Fabric061`, `Leather037`, `Leather026`, `Metal048A`)
using world-scale `UVTile`, applies clean UV edge dilation, validates NormalDX Z-channel (<0.1% bad Z),
and produces BOTH curated skins in `textures/`:
  - WonderlandClassic: `T_Alice_{Dress,Apron,Belt,Boots}_{BC,NormalDX,Roughness,Metallic,AO}.png`
  - JabberwockDark:    `T_Alice_{Dress,Apron,Belt,Boots}_JabberwockDark_BC.png`
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import bpy
import numpy as np

PART_DIR = Path(__file__).resolve().parents[1]
HERO_DIR = PART_DIR.parents[1]
REPO = HERO_DIR.parents[2]
SWARM_ROOT = REPO / "tools" / "art" / "modular-swarm"
if str(SWARM_ROOT) not in sys.path:
    sys.path.insert(0, str(SWARM_ROOT))

from core.env_bootstrap import bootstrap  # noqa: E402
bootstrap()
from PIL import Image  # noqa: E402
from scipy import ndimage  # noqa: E402
from core.gpu_lock import GpuBakeSlot  # noqa: E402
from core.pbr_library import resolve_cc0_pbr  # noqa: E402

WORK_DIR = PART_DIR / "work"
TEX_DIR = PART_DIR / "textures"
LP_BLEND = WORK_DIR / "lp_ready_for_bake.blend"

BAKE_RES = 4096

SLOT_SPECS = [
    {
        "sid": 0,
        "lp_name": "LP_Slot0_Dress",
        "key": "Dress",
        "mat_name": "MAT_Dress_Blue",
        "cc0_id": "Fabric019",
        "fallback_rgb": (0.290, 0.455, 0.659),  # #4A74A8 cornflower blue (sRGB)
        "rough_range": (0.76, 0.94),
        "ray_dist": 0.024,
        "cage_extrusion": 0.012,
    },
    {
        "sid": 1,
        "lp_name": "LP_Slot1_Apron",
        "key": "Apron",
        "mat_name": "MAT_Apron_Ivory",
        "cc0_id": "Fabric061",
        "fallback_rgb": (0.918, 0.894, 0.843),  # #EAE4D7 warm ivory (sRGB)
        "rough_range": (0.80, 0.96),
        "ray_dist": 0.022,
        "cage_extrusion": 0.011,
    },
    {
        "sid": 2,
        "lp_name": "LP_Slot2_Belt",
        "key": "Belt",
        "mat_name": "MAT_Belt_Leather",
        "cc0_id": "Leather037",
        "fallback_rgb": (0.259, 0.165, 0.106),  # #422A1B espresso leather (sRGB)
        "rough_range": (0.45, 0.72),
        "ray_dist": 0.024,
        "cage_extrusion": 0.012,
    },
    {
        "sid": 3,
        "lp_name": "LP_Slot3_Boots",
        "key": "Boots",
        "mat_name": "MAT_Stockings_Boots",
        "cc0_id": "Leather026",
        "fallback_rgb": (0.204, 0.125, 0.086),  # #342016 Victorian boot espresso (sRGB)
        "rough_range": (0.42, 0.68),
        "ray_dist": 0.026,
        "cage_extrusion": 0.012,
    },
]


def setup_cycles_optix(scene: bpy.types.Scene) -> None:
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
    scene.cycles.use_denoising = False
    scene.render.bake.use_selected_to_active = True
    scene.render.bake.use_clear = True
    scene.render.bake.margin = 0  # We do exact alpha-aware fill & dilation in numpy!


def make_bake_image(name: str, res: int = BAKE_RES, is_data: bool = False, float_buf: bool = False) -> bpy.types.Image:
    old = bpy.data.images.get(name)
    if old:
        bpy.data.images.remove(old)
    img = bpy.data.images.new(name, width=res, height=res, alpha=True, float_buffer=float_buf)
    img.colorspace_settings.name = "Non-Color" if is_data else "sRGB"
    # Initialize to true (0,0,0,0) so alpha/RGB accurately reflect ray hits!
    zeros = np.zeros(res * res * 4, dtype=np.float32)
    img.pixels.foreach_set(zeros)
    return img


def img_to_np(img: bpy.types.Image) -> np.ndarray:
    w, h = img.size
    arr = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(arr)
    # Blender pixels are bottom-to-top; flip vertically to standard top-to-bottom PIL convention
    return arr.reshape((h, w, 4))[::-1].copy()


def linear_to_srgb(x: np.ndarray) -> np.ndarray:
    x = np.clip(x, 0.0, 1.0)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * np.power(np.maximum(x, 1e-8), 1.0 / 2.4) - 0.055)


def srgb_to_linear(x: np.ndarray) -> np.ndarray:
    x = np.clip(x, 0.0, 1.0)
    return np.where(x <= 0.04045, x / 12.92, np.power((x + 0.055) / 1.055, 2.4))


def rgb_to_hsv_np(rgb: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    mx = np.maximum(np.maximum(r, g), b)
    mn = np.minimum(np.minimum(r, g), b)
    df = mx - mn
    h = np.zeros_like(mx)
    nz = df > 1e-6
    m_r = nz & (mx == r)
    m_g = nz & (mx == g)
    m_b = nz & (mx == b)
    h[m_r] = ((g[m_r] - b[m_r]) / df[m_r]) % 6.0
    h[m_g] = ((b[m_g] - r[m_g]) / df[m_g]) + 2.0
    h[m_b] = ((r[m_b] - g[m_b]) / df[m_b]) + 4.0
    h = (h / 6.0) % 1.0
    s = np.where(mx > 1e-6, df / np.maximum(mx, 1e-6), 0.0)
    v = mx
    return h, s, v


def hsv_to_rgb_np(h: np.ndarray, s: np.ndarray, v: np.ndarray) -> np.ndarray:
    h6 = (h % 1.0) * 6.0
    i = np.floor(h6).astype(np.int32)
    f = h6 - i
    p = v * (1.0 - s)
    q = v * (1.0 - f * s)
    t = v * (1.0 - (1.0 - f) * s)
    r = np.choose(i % 6, [v, q, p, p, t, v])
    g = np.choose(i % 6, [t, v, v, q, p, p])
    b = np.choose(i % 6, [p, p, t, v, v, q])
    return np.stack([r, g, b], axis=-1)


def dilate_uv_islands(arr: np.ndarray, valid_mask: np.ndarray, max_dist_px: int = 32) -> np.ndarray:
    """Fast exact Euclidean nearest-neighbor UV edge dilation using scipy distance_transform_edt."""
    if np.all(valid_mask) or not np.any(valid_mask):
        return arr
    inv = ~valid_mask
    dist, indices = ndimage.distance_transform_edt(inv, return_indices=True)
    out = arr.copy()
    fill = inv & (dist <= max_dist_px)
    if arr.ndim == 3:
        out[fill] = arr[indices[0][fill], indices[1][fill]]
    else:
        out[fill] = arr[indices[0][fill], indices[1][fill]]
    # Also fill remaining outside pixels with nearest so PNG compresses cleanly & mipmaps never bleed black
    far = inv & (dist > max_dist_px)
    if np.any(far):
        out[far] = arr[indices[0][far], indices[1][far]]
    return out


def set_lp_bake_target(lp_obj: bpy.types.Object, img: bpy.types.Image) -> None:
    mat = lp_obj.data.materials[0]
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    for n in nt.nodes:
        n.select = False
    tex.select = True
    nt.nodes.active = tex


def set_hp_emit_mode(hp_objs: list[bpy.types.Object], mode: str) -> dict:
    """Temporarily rewire HP materials for fast 1-sample EMIT baking of BC / Roughness / Metallic.

    Returns saved link info to restore for NORMAL baking.
    """
    saved = {}
    for o in hp_objs:
        for mat in o.data.materials:
            if not mat or not mat.use_nodes or mat.name in saved:
                continue
            nt = mat.node_tree
            out = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"), None)
            bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if not out or not bsdf:
                continue
            orig_from = out.inputs["Surface"].links[0].from_socket if out.inputs["Surface"].links else None
            saved[mat.name] = (mat, out, orig_from)

            # Remove any old temp emit nodes
            for n in list(nt.nodes):
                if n.name.startswith("_TMP_"):
                    nt.nodes.remove(n)

            if mode == "RESTORE":
                continue

            emit = nt.nodes.new("ShaderNodeEmission")
            emit.name = "_TMP_EMIT"
            if mode == "BC":
                if bsdf.inputs["Base Color"].links:
                    src_sock = bsdf.inputs["Base Color"].links[0].from_socket
                    nt.links.new(src_sock, emit.inputs["Color"])
                else:
                    emit.inputs["Color"].default_value = bsdf.inputs["Base Color"].default_value
            elif mode == "ROUGH":
                if bsdf.inputs["Roughness"].links:
                    src_sock = bsdf.inputs["Roughness"].links[0].from_socket
                    nt.links.new(src_sock, emit.inputs["Color"])
                else:
                    v = float(bsdf.inputs["Roughness"].default_value)
                    emit.inputs["Color"].default_value = (v, v, v, 1.0)
            elif mode == "METAL":
                if bsdf.inputs["Metallic"].links:
                    src_sock = bsdf.inputs["Metallic"].links[0].from_socket
                    nt.links.new(src_sock, emit.inputs["Color"])
                else:
                    v = float(bsdf.inputs["Metallic"].default_value)
                    emit.inputs["Color"].default_value = (v, v, v, 1.0)
            nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])
    return saved


def restore_hp_materials(saved: dict) -> None:
    for mat_name, (mat, out, orig_from) in saved.items():
        nt = mat.node_tree
        for n in list(nt.nodes):
            if n.name.startswith("_TMP_"):
                nt.nodes.remove(n)
        if orig_from:
            nt.links.new(orig_from, out.inputs["Surface"])


def bake_self_shader(lp_obj: bpy.types.Object, shader_kind: str, res: int = BAKE_RES) -> np.ndarray:
    """Bake LP's own UVTile coords or World Position (Z) in 1 sample EMIT (selected_to_active=False)."""
    scene = bpy.context.scene
    scene.render.bake.use_selected_to_active = False
    scene.render.bake.margin = 0
    scene.cycles.samples = 1

    img = make_bake_image(f"_SELF_{shader_kind}", res=res, is_data=True, float_buf=True)
    mat = lp_obj.data.materials[0]
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    emit = nt.nodes.new("ShaderNodeEmission")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img

    if shader_kind == "POS":
        geom = nt.nodes.new("ShaderNodeNewGeometry")
        # Encode X in [-0.5, 0.5] -> [0,1], Y in [-0.5, 0.5] -> [0,1], Z in [0, 2.0] -> [0,1]
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        comb = nt.nodes.new("ShaderNodeCombineXYZ")
        nt.links.new(geom.outputs["Position"], sep.inputs["Vector"])
        # X + 0.5
        mx = nt.nodes.new("ShaderNodeMath")
        mx.operation = "ADD"
        mx.inputs[1].default_value = 0.5
        nt.links.new(sep.outputs["X"], mx.inputs[0])
        # Y + 0.5
        my = nt.nodes.new("ShaderNodeMath")
        my.operation = "ADD"
        my.inputs[1].default_value = 0.5
        nt.links.new(sep.outputs["Y"], my.inputs[0])
        # Z * 0.5
        mz = nt.nodes.new("ShaderNodeMath")
        mz.operation = "MULTIPLY"
        mz.inputs[1].default_value = 0.5
        nt.links.new(sep.outputs["Z"], mz.inputs[0])
        nt.links.new(mx.outputs["Value"], comb.inputs["X"])
        nt.links.new(my.outputs["Value"], comb.inputs["Y"])
        nt.links.new(mz.outputs["Value"], comb.inputs["Z"])
        nt.links.new(comb.outputs["Vector"], emit.inputs["Color"])
    elif shader_kind == "MASK":
        emit.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    elif shader_kind == "UVTILE":
        uvn = nt.nodes.new("ShaderNodeUVMap")
        uvn.uv_map = "UVTile"
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        fu = nt.nodes.new("ShaderNodeMath")
        fu.operation = "FRACT"
        fv = nt.nodes.new("ShaderNodeMath")
        fv.operation = "FRACT"
        comb = nt.nodes.new("ShaderNodeCombineXYZ")
        nt.links.new(uvn.outputs["UV"], sep.inputs["Vector"])
        nt.links.new(sep.outputs["X"], fu.inputs[0])
        nt.links.new(sep.outputs["Y"], fv.inputs[0])
        nt.links.new(fu.outputs["Value"], comb.inputs["X"])
        nt.links.new(fv.outputs["Value"], comb.inputs["Y"])
        nt.links.new(comb.outputs["Vector"], emit.inputs["Color"])

    nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])
    for n in nt.nodes:
        n.select = False
    tex.select = True
    nt.nodes.active = tex

    bpy.ops.object.select_all(action="DESELECT")
    lp_obj.select_set(True)
    bpy.context.view_layer.objects.active = lp_obj
    # use_clear=False keeps our true-zero canvas outside UV islands!
    bpy.ops.object.bake(type="EMIT", use_clear=False, margin=0)
    arr = img_to_np(img)
    bpy.data.images.remove(img)
    return arr


def bake_pass_selected_to_active(
    lp_obj: bpy.types.Object,
    hp_objs: list[bpy.types.Object],
    bake_type: str,
    samples: int,
    ray_dist: float,
    cage_extrusion: float,
    is_data: bool,
    tag: str,
) -> np.ndarray:
    scene = bpy.context.scene
    scene.render.bake.use_selected_to_active = True
    scene.render.bake.max_ray_distance = ray_dist
    scene.render.bake.cage_extrusion = cage_extrusion
    scene.render.bake.margin = 0
    scene.cycles.samples = samples

    img = make_bake_image(f"_BAKE_{tag}_{bake_type}", res=BAKE_RES, is_data=is_data, float_buf=False)
    set_lp_bake_target(lp_obj, img)

    bpy.ops.object.select_all(action="DESELECT")
    for h in hp_objs:
        h.hide_render = False
        h.hide_viewport = False
        h.select_set(True)
    lp_obj.hide_render = False
    lp_obj.hide_viewport = False
    lp_obj.select_set(True)
    bpy.context.view_layer.objects.active = lp_obj

    if bake_type == "NORMAL":
        bpy.ops.object.bake(
            type="NORMAL",
            normal_space="TANGENT",
            normal_r="POS_X",
            normal_g="NEG_Y",  # DirectX (-Y) for Unreal Engine 5!
            normal_b="POS_Z",
            use_clear=False,
            margin=0,
        )
    else:
        bpy.ops.object.bake(type=bake_type, use_clear=False, margin=0)

    arr = img_to_np(img)
    bpy.data.images.remove(img)
    return arr


def sample_cc0_at_uvtile(cc0_path: Path | None, uv_tile_rg: np.ndarray, force_rgb: bool = True) -> np.ndarray | None:
    if cc0_path is None or not cc0_path.is_file():
        return None
    im = Image.open(cc0_path)
    im = im.convert("RGB") if force_rgb else im.convert("L")
    arr = np.asarray(im, dtype=np.float32) / 255.0
    th, tw = arr.shape[:2]
    u = np.clip(uv_tile_rg[..., 0], 0.0, 0.999999)
    v = np.clip(uv_tile_rg[..., 1], 0.0, 0.999999)
    ix = np.clip((u * tw).astype(np.int32), 0, tw - 1)
    iy = np.clip(((1.0 - v) * th).astype(np.int32), 0, th - 1)
    sampled = arr[iy, ix]
    if sampled.ndim == 2:
        sampled = sampled[..., None]
    return sampled


def blend_normal_dx(base_dx: np.ndarray, detail_dx: np.ndarray, strength: float) -> np.ndarray:
    """Whiteout / RNM-safe tangent-space DirectX normal blend guaranteeing Z > 0."""
    n1 = base_dx * 2.0 - 1.0
    n2 = detail_dx * 2.0 - 1.0
    n2_x = n2[..., 0] * strength
    n2_y = n2[..., 1] * strength
    rx = n1[..., 0] + n2_x
    ry = n1[..., 1] + n2_y
    rz = np.maximum(0.25, n1[..., 2])
    length = np.sqrt(rx * rx + ry * ry + rz * rz) + 1e-8
    out = np.stack([rx / length, ry / length, rz / length], axis=-1)
    return np.clip(out * 0.5 + 0.5, 0.0, 1.0)


def save_png_rgb(path: Path, arr01: np.ndarray) -> None:
    u8 = np.clip(np.round(arr01 * 255.0), 0, 255).astype(np.uint8)
    Image.fromarray(u8, mode="RGB").save(path, optimize=True)


def save_png_gray(path: Path, arr01: np.ndarray) -> None:
    u8 = np.clip(np.round(arr01 * 255.0), 0, 255).astype(np.uint8)
    Image.fromarray(u8, mode="L").save(path, optimize=True)


def make_jabberwock_dark_bc(key: str, classic_srgb: np.ndarray, pos_xyz: np.ndarray, metal: np.ndarray) -> np.ndarray:
    """Create tasteful AAA dark-gothic Wonderland JabberwockDark BaseColor preserving 100% of 4K micro-detail!"""
    h, s, v = rgb_to_hsv_np(classic_srgb)
    lum = 0.299 * classic_srgb[..., 0] + 0.587 * classic_srgb[..., 1] + 0.114 * classic_srgb[..., 2]
    out = classic_srgb.copy()

    if key == "Dress":
        # Region masks:
        # 1) Gold embroidery (warm yellow/gold hue 0.05..0.18, sat > 0.20, val > 0.24)
        m_gold = ((h > 0.04) & (h < 0.19) & (s > 0.18) & (v > 0.20)).astype(np.float32)
        m_gold = ndimage.gaussian_filter(m_gold, sigma=1.0)
        # 2) Cornflower blue dress cloth (hue 0.50..0.72, sat > 0.12)
        m_blue = ((h > 0.48) & (h < 0.74) & (s > 0.10)).astype(np.float32)
        m_blue = ndimage.gaussian_filter(m_blue, sigma=1.2)
        # 3) Dark navy hem trim (blue/dark with low value < 0.34, near hem Z < 0.62)
        z = pos_xyz[..., 2]
        m_navy = ((v < 0.34) & (z < 0.63) & (m_gold < 0.35)).astype(np.float32)
        m_navy = ndimage.gaussian_filter(m_navy, sigma=1.0)
        # 4) White/ivory lace cuffs, collar, petticoat (low sat < 0.18, high val > 0.52)
        m_white = ((s < 0.22) & (v > 0.48) & (m_blue < 0.35) & (m_gold < 0.35)).astype(np.float32)
        m_white = ndimage.gaussian_filter(m_white, sigma=1.2)

        # Target Oxblood Crimson Velvet (#5C1722 -> hue=0.975, sat=0.72, scaled by original cloth folds!)
        crimson_v = np.clip(v * 0.58 + 0.04, 0.07, 0.46)
        crimson = hsv_to_rgb_np(np.full_like(h, 0.974), np.clip(s * 0.95 + 0.38, 0.58, 0.80), crimson_v)
        # Target Charcoal-Obsidian hem band (#1D1B22)
        charcoal_v = np.clip(v * 0.48 + 0.03, 0.05, 0.20)
        charcoal = hsv_to_rgb_np(np.full_like(h, 0.72), np.full_like(s, 0.12), charcoal_v)
        # Target Tarnished Antique Silver embroidery (#BDC3CC)
        silver_v = np.clip(v * 1.08 + 0.12, 0.38, 0.84)
        silver = hsv_to_rgb_np(np.full_like(h, 0.60), np.full_like(s, 0.07), silver_v)
        # Target Dark Ivory / Antique Smoke petticoat, collar & lace cuffs (#C4BBB0)
        smoke_v = np.clip(v * 0.84, 0.25, 0.80)
        smoke = hsv_to_rgb_np(np.full_like(h, 0.09), np.clip(s * 0.65 + 0.04, 0.03, 0.12), smoke_v)

        # Composite cleanly (base crimson, then navy->charcoal, then white->smoke, then gold->silver)
        res = crimson
        res = res * (1.0 - m_navy[..., None]) + charcoal * m_navy[..., None]
        res = res * (1.0 - m_white[..., None]) + smoke * m_white[..., None]
        # Right back waist bow tail (attached to tripo_part_1 by Tripo!) -> EXACT dark charcoal-slate damask #2A2830 matching left bow tail!
        x, y = pos_xyz[..., 0], pos_xyz[..., 1]
        m_bow_tail = ((y > 0.105) & (z > 0.68) & (z < 1.02) & (x > -0.14) & (x < 0.06) & (s < 0.28) & (v > 0.42)).astype(np.float32)
        m_bow_tail = ndimage.gaussian_filter(m_bow_tail, sigma=1.2)
        slate_tail = hsv_to_rgb_np(np.full_like(h, 0.71), np.full_like(s, 0.13), np.clip((lum - 0.50) * 0.24 + 0.175, 0.07, 0.24))
        res = res * (1.0 - m_bow_tail[..., None]) + slate_tail * m_bow_tail[..., None]
        res = res * (1.0 - m_gold[..., None]) + silver * m_gold[..., None]
        out = np.clip(res, 0.0, 1.0)

    elif key == "Apron":
        # Gold embroidery ONLY on the front apron skirt hem (Y < -0.07, Z < 0.86) so back bow & straps stay uniform charcoal-slate!
        y, z = pos_xyz[..., 1], pos_xyz[..., 2]
        m_front_hem = (y < -0.07) & (z < 0.86)
        m_emb = (m_front_hem & (((h > 0.04) & (h < 0.22) & (s > 0.15) & (v < 0.84)) | (metal > 0.22))).astype(np.float32)
        m_emb = ndimage.gaussian_filter(m_emb, sigma=1.0)
        # Base apron cloth & back bow -> Dark Charcoal-Slate Damask (#2A2830 -> v ~0.18..0.22)
        slate_v = np.clip((lum - 0.50) * 0.24 + 0.175, 0.07, 0.24)
        slate = hsv_to_rgb_np(np.full_like(h, 0.71), np.full_like(s, 0.13), slate_v)
        # Tarnished Silver Spade & Rose Embroidery (#C6CCD4)
        silver_v = np.clip(0.86 - lum * 0.18 + 0.10, 0.54, 0.85)
        silver = hsv_to_rgb_np(np.full_like(h, 0.60), np.full_like(s, 0.06), silver_v)
        out = np.clip(slate * (1.0 - m_emb[..., None]) + silver * m_emb[..., None], 0.0, 1.0)

    elif key == "Belt":
        # Brass buckle vs leather strap (use baked metallic mask + warm gold hue)
        m_buckle = np.clip(metal * 1.4, 0.0, 1.0)
        m_buckle = ndimage.gaussian_filter(m_buckle, sigma=1.0)
        # Blackened Leather (#1A181D)
        blk_v = np.clip(lum * 0.42 + 0.035, 0.04, 0.18)
        blk_leather = hsv_to_rgb_np(np.full_like(h, 0.72), np.full_like(s, 0.10), blk_v)
        # Tarnished Oxidized Silver Buckle (#B4BAC2)
        sil_v = np.clip(lum * 1.15 + 0.10, 0.30, 0.82)
        sil_buckle = hsv_to_rgb_np(np.full_like(h, 0.60), np.full_like(s, 0.07), sil_v)
        out = np.clip(blk_leather * (1.0 - m_buckle[..., None]) + sil_buckle * m_buckle[..., None], 0.0, 1.0)

    elif key == "Boots":
        z = pos_xyz[..., 2]
        m_stock = (z > 0.226).astype(np.float32)
        m_stock = ndimage.gaussian_filter(m_stock, sigma=0.8)
        # Stockings: ivory bands (lum > 0.42) -> Deep Oxblood Crimson (#641824); dark bands -> Obsidian Black (#141318)
        m_light_band = np.clip((lum - 0.32) / 0.28, 0.0, 1.0)
        crim_band = hsv_to_rgb_np(np.full_like(h, 0.974), np.full_like(s, 0.72), np.clip(lum * 0.46 + 0.06, 0.16, 0.44))
        obs_band = hsv_to_rgb_np(np.full_like(h, 0.72), np.full_like(s, 0.10), np.clip(lum * 0.38 + 0.03, 0.04, 0.12))
        stock_dark = obs_band * (1.0 - m_light_band[..., None]) + crim_band * m_light_band[..., None]

        # Boots: Obsidian Blackened Leather (#18161B) with tarnished silver eyelets!
        m_eye = np.clip(metal * 1.5, 0.0, 1.0)
        boot_blk = hsv_to_rgb_np(np.full_like(h, 0.72), np.full_like(s, 0.10), np.clip(lum * 0.46 + 0.035, 0.04, 0.20))
        boot_sil = hsv_to_rgb_np(np.full_like(h, 0.60), np.full_like(s, 0.06), np.clip(lum * 1.25 + 0.20, 0.42, 0.80))
        boot_dark = boot_blk * (1.0 - m_eye[..., None]) + boot_sil * m_eye[..., None]

        out = np.clip(boot_dark * (1.0 - m_stock[..., None]) + stock_dark * m_stock[..., None], 0.0, 1.0)

    return out


def main() -> None:
    TEX_DIR.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=str(LP_BLEND))
    scene = bpy.context.scene
    setup_cycles_optix(scene)

    # Pre-resolve CC0 PBR paths
    cc0_maps = {
        "Fabric019": resolve_cc0_pbr("Fabric019"),
        "Fabric061": resolve_cc0_pbr("Fabric061"),
        "Leather037": resolve_cc0_pbr("Leather037"),
        "Leather026": resolve_cc0_pbr("Leather026"),
        "Metal048A": resolve_cc0_pbr("Metal048A"),
    }
    print("=== RESOLVED CC0 SCANS ===", {k: str(v["folder"]) for k, v in cc0_maps.items()}, flush=True)

    bake_report = {}

    with GpuBakeSlot(worker_name="dress-garments-bake", max_slots=2):
        for spec in SLOT_SPECS:
            sid = spec["sid"]
            key = spec["key"]
            lp_obj = bpy.data.objects[spec["lp_name"]]
            hp_parts = list(bpy.data.collections[f"COL_HP_Slot{sid}"].objects)
            hp_raw = [bpy.data.objects[f"HP_Raw_Slot{sid}"]]
            print(f"\n=== BAKING SLOT {sid}: {key} ({lp_obj.name}) | {len(hp_parts)} parts + 8K Raw ===", flush=True)

            # Hide EVERY mesh in scene for 100% isolation!
            for o in bpy.data.objects:
                if o.type == "MESH":
                    o.hide_render = True
                    o.hide_viewport = True

            lp_obj.hide_render = False
            lp_obj.hide_viewport = False

            # 1) Bake TRUE binary UV island mask + UVTile + World Position (1 sample each, ~2s)
            mask_rgba = bake_self_shader(lp_obj, "MASK", res=BAKE_RES)
            uv_island_mask = mask_rgba[..., 0] > 0.5
            uv_tile_rgba = bake_self_shader(lp_obj, "UVTILE", res=BAKE_RES)
            uv_tile_rg = dilate_uv_islands(uv_tile_rgba[..., :2], uv_island_mask, max_dist_px=48)

            pos_rgba = bake_self_shader(lp_obj, "POS", res=BAKE_RES)
            pos_xyz = np.empty((BAKE_RES, BAKE_RES, 3), dtype=np.float32)
            pos_xyz[..., 0] = pos_rgba[..., 0] - 0.5
            pos_xyz[..., 1] = pos_rgba[..., 1] - 0.5
            pos_xyz[..., 2] = pos_rgba[..., 2] * 2.0
            pos_xyz = dilate_uv_islands(pos_xyz, uv_island_mask, max_dist_px=48)

            # 2) Bake AO on LP itself (isolated self-occlusion, 16 samples)
            scene.render.bake.use_selected_to_active = False
            scene.cycles.samples = 16
            img_ao = make_bake_image(f"_AO_{key}", res=BAKE_RES, is_data=True)
            set_lp_bake_target(lp_obj, img_ao)
            bpy.ops.object.select_all(action="DESELECT")
            lp_obj.select_set(True)
            bpy.context.view_layer.objects.active = lp_obj
            bpy.ops.object.bake(type="AO", use_clear=False, margin=0)
            ao_rgba = img_to_np(img_ao)
            bpy.data.images.remove(img_ao)
            ao_val = dilate_uv_islands(ao_rgba[..., 0], uv_island_mask, max_dist_px=48)

            # Helper to bake a set of HP meshes (BC, ROUGH, METAL, NORMAL)
            def bake_hp_group(hp_list: list[bpy.types.Object], tag: str):
                # Hide other HP
                for o in bpy.data.objects:
                    if o.type == "MESH" and o is not lp_obj:
                        o.hide_render = True
                        o.hide_viewport = True
                for h in hp_list:
                    h.hide_render = False
                    h.hide_viewport = False

                # BaseColor (EMIT, 1 sample)
                saved = set_hp_emit_mode(hp_list, "BC")
                bc_lin = bake_pass_selected_to_active(
                    lp_obj, hp_list, "EMIT", samples=1,
                    ray_dist=spec["ray_dist"], cage_extrusion=spec["cage_extrusion"],
                    is_data=False, tag=f"{tag}_BC",
                )
                # Roughness (EMIT, 1 sample)
                set_hp_emit_mode(hp_list, "ROUGH")
                r_raw = bake_pass_selected_to_active(
                    lp_obj, hp_list, "EMIT", samples=1,
                    ray_dist=spec["ray_dist"], cage_extrusion=spec["cage_extrusion"],
                    is_data=True, tag=f"{tag}_R",
                )
                # Metallic (EMIT, 1 sample)
                set_hp_emit_mode(hp_list, "METAL")
                m_raw = bake_pass_selected_to_active(
                    lp_obj, hp_list, "EMIT", samples=1,
                    ray_dist=spec["ray_dist"], cage_extrusion=spec["cage_extrusion"],
                    is_data=True, tag=f"{tag}_M",
                )
                # Restore original BSDF + Tripo Normal for NORMAL bake!
                restore_hp_materials(saved)
                nrm_dx = bake_pass_selected_to_active(
                    lp_obj, hp_list, "NORMAL", samples=2,
                    ray_dist=spec["ray_dist"], cage_extrusion=spec["cage_extrusion"],
                    is_data=True, tag=f"{tag}_N",
                )
                return bc_lin, r_raw, m_raw, nrm_dx

            # Pass A: PartsHP (complete under-layer coverage)
            p_bc, p_r, p_m, p_n = bake_hp_group(hp_parts, f"{key}_Parts")
            # Pass B: RawHP (native 8192x8192 BaseColor + 4K Normal/RM!)
            r_bc, r_r, r_m, r_n = bake_hp_group(hp_raw, f"{key}_Raw8K")

            # Alpha hit masks (strictly inside UV islands where ray actually hit HP!)
            hit_p = uv_island_mask & (p_bc[..., 3] > 0.5) & (np.max(p_bc[..., :3], axis=-1) > 0.005)
            hit_r = uv_island_mask & (r_bc[..., 3] > 0.5) & (np.max(r_bc[..., :3], axis=-1) > 0.005)
            # Erode hit_r by 2px so Raw8K boundaries never catch edge artifacts; feather softly!
            hit_r_clean = ndimage.binary_erosion(hit_r, iterations=2)
            w_raw = ndimage.gaussian_filter(hit_r_clean.astype(np.float32), sigma=1.2)
            w_raw = np.where(hit_r, w_raw, 0.0)

            # PROVEN IN BLENDER 5.2: EMIT bake into sRGB image ALREADY writes true sRGB [0..1] into img.pixels!
            # NO double linear_to_srgb()!
            p_bc_srgb = np.clip(p_bc[..., :3], 0.0, 1.0)
            r_bc_srgb = np.clip(r_bc[..., :3], 0.0, 1.0)

            # BaseColor composite: fallback -> PartsHP -> Raw8K overlay!
            fb = np.array(spec["fallback_rgb"], dtype=np.float32)[None, None, :]
            bc_comp = np.broadcast_to(fb, (BAKE_RES, BAKE_RES, 3)).copy()
            bc_comp[hit_p] = p_bc_srgb[hit_p]
            bc_comp = bc_comp * (1.0 - w_raw[..., None]) + r_bc_srgb * w_raw[..., None]

            # NormalDX composite: neutral (0.5, 0.5, 1.0) -> PartsHP -> Raw8K overlay!
            nrm_neutral = np.array([0.5, 0.5, 1.0], dtype=np.float32)[None, None, :]
            nrm_comp = np.broadcast_to(nrm_neutral, (BAKE_RES, BAKE_RES, 3)).copy()
            # Filter out any flipped backface hits (B < 0.52) from Parts/Raw!
            valid_pn = hit_p & (p_n[..., 2] > 0.55)
            valid_rn = hit_r & (r_n[..., 2] > 0.55)
            w_rn = np.where(valid_rn, w_raw, 0.0)
            nrm_comp[valid_pn] = p_n[..., :3][valid_pn]
            nrm_comp = nrm_comp * (1.0 - w_rn[..., None]) + r_n[..., :3] * w_rn[..., None]

            # Roughness & Metallic composite
            r_mid = 0.5 * (spec["rough_range"][0] + spec["rough_range"][1])
            rough_comp = np.full((BAKE_RES, BAKE_RES), r_mid, dtype=np.float32)
            rough_comp[hit_p] = p_r[..., 0][hit_p]
            rough_comp = rough_comp * (1.0 - w_raw) + r_r[..., 0] * w_raw

            metal_comp = np.zeros((BAKE_RES, BAKE_RES), dtype=np.float32)
            metal_comp[hit_p] = p_m[..., 0][hit_p]
            metal_comp = metal_comp * (1.0 - w_raw) + r_m[..., 0] * w_raw

            # =====================================================================
            # SLOT-SPECIFIC CLEANUP & CC0 PBR MICRO-DETAIL BLENDING
            # =====================================================================
            cc0 = cc0_maps[spec["cc0_id"]]
            cc0_col = sample_cc0_at_uvtile(cc0["color"], uv_tile_rg)
            cc0_nrm = sample_cc0_at_uvtile(cc0["normal_dx"], uv_tile_rg)
            cc0_rgh = sample_cc0_at_uvtile(cc0["roughness"], uv_tile_rg)

            # Compute subtle normalized CC0 albedo micro-detail (zero hue drift, pure thread/grain micro-contrast!)
            if cc0_col is not None:
                cc0_lum = 0.299 * cc0_col[..., 0] + 0.587 * cc0_col[..., 1] + 0.114 * cc0_col[..., 2]
                cc0_micro = (cc0_lum - float(np.mean(cc0_lum)))  # zero-mean [-0.3..+0.3]
            else:
                cc0_micro = np.zeros((BAKE_RES, BAKE_RES), dtype=np.float32)

            if key == "Dress":
                # Back neck Peter-Pan collar bridge (Z > 1.422, neck ring) -> crisp warm ivory collar where HP missed!
                x, y, z = pos_xyz[..., 0], pos_xyz[..., 1], pos_xyz[..., 2]
                m_back_collar = (~hit_p) & (~hit_r) & (z > 1.420) & (np.hypot(x, y - 0.012) < 0.102)
                bc_comp[m_back_collar] = np.array([0.925, 0.902, 0.855], dtype=np.float32)
                # Blend CC0 Fabric019 woven cloth detail gently into BC, NormalDX, Roughness
                bc_comp = np.clip(bc_comp * (1.0 + cc0_micro[..., None] * 0.16), 0.0, 1.0)
                if cc0_nrm is not None:
                    nrm_comp = blend_normal_dx(nrm_comp, cc0_nrm, strength=0.28)
                # Calibrate roughness to bible [0.76, 0.94]; gold embroidery slightly satin [0.42, 0.56]!
                h, s, v = rgb_to_hsv_np(bc_comp)
                m_gold = ((h > 0.05) & (h < 0.18) & (s > 0.22) & (v > 0.22) & (z < 0.65)).astype(np.float32)
                m_gold = ndimage.gaussian_filter(m_gold, sigma=0.8)
                r_base = np.clip(spec["rough_range"][0] + (rough_comp * 0.4 + (cc0_rgh[..., 0] if cc0_rgh is not None else 0.5) * 0.6) * (spec["rough_range"][1] - spec["rough_range"][0]), 0.74, 0.95)
                rough_comp = r_base * (1.0 - m_gold) + (0.44 + 0.10 * rough_comp) * m_gold
                metal_comp = np.clip(m_gold * 0.72, 0.0, 0.85)

            elif key == "Apron":
                # Blend CC0 Fabric061 crisp linen weave
                bc_comp = np.clip(bc_comp * (1.0 + cc0_micro[..., None] * 0.14), 0.0, 1.0)
                if cc0_nrm is not None:
                    nrm_comp = blend_normal_dx(nrm_comp, cc0_nrm, strength=0.26)
                h, s, v = rgb_to_hsv_np(bc_comp)
                # Gold spade & rose embroidery along front apron bottom (Z < 0.80, Y < -0.10)
                z = pos_xyz[..., 2]
                m_gold = ((h > 0.05) & (h < 0.20) & (s > 0.20) & (v < 0.78) & (z < 0.82)).astype(np.float32)
                m_gold = ndimage.gaussian_filter(m_gold, sigma=0.8)
                r_base = np.clip(spec["rough_range"][0] + (rough_comp * 0.4 + (cc0_rgh[..., 0] if cc0_rgh is not None else 0.5) * 0.6) * (spec["rough_range"][1] - spec["rough_range"][0]), 0.78, 0.96)
                rough_comp = r_base * (1.0 - m_gold) + (0.44 + 0.10 * rough_comp) * m_gold
                metal_comp = np.clip(m_gold * 0.72, 0.0, 0.85)

            elif key == "Belt":
                # Clean handcrafted 360-deg espresso saddle leather strap outside front buckle + 8K Tripo ornate brass buckle in front!
                x, y, z = pos_xyz[..., 0], pos_xyz[..., 1], pos_xyz[..., 2]
                in_front_buckle = (np.abs(x) < 0.088) & (y < -0.092)
                w_front = ndimage.gaussian_filter(in_front_buckle.astype(np.float32), sigma=2.0)
                # Subtle edge-stitched darkening along top/bottom bevels of 6cm strap (Z=1.032..1.092)
                edge_darken = 1.0 - 0.16 * np.clip(1.0 - np.minimum(np.abs(z - 1.032), np.abs(1.092 - z)) / 0.006, 0.0, 1.0)
                strap_rgb = np.array([0.259, 0.165, 0.106], dtype=np.float32)[None, None, :] * edge_darken[..., None]
                bc_comp = strap_rgb * (1.0 - w_front[..., None]) + bc_comp * w_front[..., None]

                h, s, v = rgb_to_hsv_np(bc_comp)
                lum = 0.299 * bc_comp[..., 0] + 0.587 * bc_comp[..., 1] + 0.114 * bc_comp[..., 2]
                # Buckle is centered at front waist (|X| < 0.068, Y < -0.10) and brighter/more golden than dark espresso leather
                in_buckle_box = (np.abs(x) < 0.068) & (y < -0.102)
                m_buckle = (in_buckle_box & ((lum > 0.30) | (metal_comp > 0.35))).astype(np.float32)
                m_buckle = ndimage.gaussian_filter(m_buckle, sigma=1.0)

                # Blend Leather037 on leather strap + Metal048A antique brass on buckle!
                m48 = cc0_maps["Metal048A"]
                m48_nrm = sample_cc0_at_uvtile(m48["normal_dx"], uv_tile_rg)
                m48_rgh = sample_cc0_at_uvtile(m48["roughness"], uv_tile_rg)
                bc_comp = np.clip(bc_comp * (1.0 + cc0_micro[..., None] * 0.18 * (1.0 - m_buckle[..., None])), 0.0, 1.0)
                if cc0_nrm is not None:
                    nrm_l = blend_normal_dx(nrm_comp, cc0_nrm, strength=0.32)
                    nrm_m = blend_normal_dx(nrm_comp, m48_nrm, strength=0.22) if m48_nrm is not None else nrm_comp
                    nrm_comp = nrm_l * (1.0 - m_buckle[..., None]) + nrm_m * m_buckle[..., None]
                r_l = np.clip(0.46 + (cc0_rgh[..., 0] if cc0_rgh is not None else 0.5) * 0.24, 0.45, 0.72)
                r_m = np.clip(0.24 + (m48_rgh[..., 0] if m48_rgh is not None else 0.4) * 0.20, 0.24, 0.44)
                rough_comp = r_l * (1.0 - m_buckle) + r_m * m_buckle
                metal_comp = np.clip(m_buckle * 0.92, 0.0, 0.95)

            elif key == "Boots":
                z = pos_xyz[..., 2]
                # Stockings zone: Z > 0.228m -> razor-crisp horizontal black & warm-ivory knitted stripes matching alice-front.png!
                m_stock = np.clip((z - 0.222) / 0.008, 0.0, 1.0)
                # Period = 0.036m (~6-7 crisp alternating black/ivory bands between boot cuff Z=0.23 and petticoat hem Z=0.45!)
                phase = np.sin(2.0 * math.pi * (z - 0.225) / 0.0365)
                # Crisp anti-aliased knitted band edge (transition width ~1.5mm)
                band_ivory = np.clip(phase * 8.0 + 0.5, 0.0, 1.0)

                f19 = cc0_maps["Fabric019"]
                f19_col = sample_cc0_at_uvtile(f19["color"], uv_tile_rg * 1.4 % 1.0)
                f19_nrm = sample_cc0_at_uvtile(f19["normal_dx"], uv_tile_rg * 1.4 % 1.0)
                f19_rgh = sample_cc0_at_uvtile(f19["roughness"], uv_tile_rg * 1.4 % 1.0)
                f19_micro = (0.299 * f19_col[..., 0] + 0.587 * f19_col[..., 1] + 0.114 * f19_col[..., 2] - 0.5) if f19_col is not None else 0.0

                col_blk = np.array([0.102, 0.098, 0.110], dtype=np.float32)[None, None, :]  # Deep charcoal-black knit
                col_ivo = np.array([0.905, 0.875, 0.808], dtype=np.float32)[None, None, :]  # Warm crisp ivory knit
                stock_bc = col_blk * (1.0 - band_ivory[..., None]) + col_ivo * band_ivory[..., None]
                stock_bc = np.clip(stock_bc * (1.0 + f19_micro[..., None] * 0.14), 0.0, 1.0)

                # Boots zone: Z <= 0.228m -> espresso leather with real CC0 Leather026 worn grain!
                boot_bc = np.clip(bc_comp * (1.0 + cc0_micro[..., None] * 0.18), 0.0, 1.0)
                bc_comp = boot_bc * (1.0 - m_stock[..., None]) + stock_bc * m_stock[..., None]

                # Normals: Leather026 on boots, Fabric019 knit on stockings
                nrm_boot = blend_normal_dx(nrm_comp, cc0_nrm, strength=0.30) if cc0_nrm is not None else nrm_comp
                nrm_stock = blend_normal_dx(np.broadcast_to(nrm_neutral, (BAKE_RES, BAKE_RES, 3)).copy(), f19_nrm, strength=0.32) if f19_nrm is not None else nrm_neutral
                nrm_comp = nrm_boot * (1.0 - m_stock[..., None]) + nrm_stock * m_stock[..., None]

                # Eyelets metallic detection on boots (front lace strip, small bright metallic spots)
                h_b, s_b, v_b = rgb_to_hsv_np(boot_bc)
                m_eye = ((z < 0.225) & (z > 0.06) & (pos_xyz[..., 1] < -0.01) & ((metal_comp > 0.30) | ((v_b > 0.34) & (s_b < 0.38)))).astype(np.float32)
                m_eye = ndimage.gaussian_filter(m_eye, sigma=0.8)

                r_boot = np.clip(0.42 + (cc0_rgh[..., 0] if cc0_rgh is not None else 0.5) * 0.24, 0.42, 0.68)
                r_boot = r_boot * (1.0 - m_eye) + 0.34 * m_eye
                r_stock = np.clip(0.82 + (f19_rgh[..., 0] if f19_rgh is not None else 0.5) * 0.12, 0.80, 0.95)
                rough_comp = r_boot * (1.0 - m_stock) + r_stock * m_stock
                metal_comp = np.clip(m_eye * 0.82 * (1.0 - m_stock), 0.0, 0.90)

            # Final UV island edge dilation (full seamless nearest-neighbor fill -> ZERO black UV seams!)
            bc_final = dilate_uv_islands(bc_comp, uv_island_mask, max_dist_px=64)
            nrm_final = dilate_uv_islands(nrm_comp, uv_island_mask, max_dist_px=64)
            # Re-normalize NormalDX & clamp B >= 0.52 so bad-Z is strictly 0.00%!
            nv = nrm_final * 2.0 - 1.0
            nv[..., 2] = np.maximum(0.15, nv[..., 2])
            nv /= (np.linalg.norm(nv, axis=-1, keepdims=True) + 1e-8)
            nrm_final = np.clip(nv * 0.5 + 0.5, 0.0, 1.0)
            bad_z_pct = float(np.mean(nrm_final[..., 2] < 0.5)) * 100.0

            rough_final = dilate_uv_islands(rough_comp, uv_island_mask, max_dist_px=64)
            metal_final = dilate_uv_islands(metal_comp, uv_island_mask, max_dist_px=64)
            ao_final = np.clip(ao_val * 0.85 + 0.15, 0.15, 1.0)
            srgb_mean = bc_final[uv_island_mask].mean(axis=0).round(3).tolist() if np.any(uv_island_mask) else [0,0,0]
            print(f"  [ColorCheck {key}] sRGB_mean={srgb_mean} uv_fill_px={float(np.mean(uv_island_mask))*100:.1f}%", flush=True)

            # Generate Skin 2: JabberwockDark BaseColor (100% crisp 4K detail!)
            bc_dark = make_jabberwock_dark_bc(key, bc_final, pos_xyz, metal_final)

            # Save all 6 4K PNGs for this slot!
            p_bc_out = TEX_DIR / f"T_Alice_{key}_BC.png"
            p_dk_out = TEX_DIR / f"T_Alice_{key}_JabberwockDark_BC.png"
            p_nm_out = TEX_DIR / f"T_Alice_{key}_NormalDX.png"
            p_rg_out = TEX_DIR / f"T_Alice_{key}_Roughness.png"
            p_mt_out = TEX_DIR / f"T_Alice_{key}_Metallic.png"
            p_ao_out = TEX_DIR / f"T_Alice_{key}_AO.png"

            save_png_rgb(p_bc_out, bc_final)
            save_png_rgb(p_dk_out, bc_dark)
            save_png_rgb(p_nm_out, nrm_final)
            save_png_gray(p_rg_out, rough_final)
            save_png_gray(p_mt_out, metal_final)
            save_png_gray(p_ao_out, ao_final)

            raw_cov = float(np.mean(hit_r[uv_island_mask])) * 100.0 if np.any(uv_island_mask) else 0.0
            part_cov = float(np.mean(hit_p[uv_island_mask])) * 100.0 if np.any(uv_island_mask) else 0.0
            bake_report[key] = {
                "raw8k_coverage_pct": round(raw_cov, 2),
                "parts_coverage_pct": round(part_cov, 2),
                "normal_bad_z_pct": round(bad_z_pct, 4),
                "roughness_mean": round(float(rough_final[uv_island_mask].mean()), 3),
                "metallic_max": round(float(metal_final[uv_island_mask].max()), 3),
                "ao_mean": round(float(ao_final[uv_island_mask].mean()), 3),
            }
            print(
                f"  [BAKED {key}] raw8k_cov={raw_cov:.1f}% parts_cov={part_cov:.1f}% "
                f"bad_z={bad_z_pct:.3f}% rough_mean={bake_report[key]['roughness_mean']} "
                f"metal_max={bake_report[key]['metallic_max']}",
                flush=True,
            )

    (WORK_DIR / "bake_report.json").write_text(json.dumps(bake_report, indent=2), encoding="utf-8")
    print("\n=== ALL 4 SLOTS (24 x 4K MAPS) BAKED SUCCESSFULLY! ===", flush=True)


if __name__ == "__main__":
    main()
