"""V2 AAA Bear/Wolf Fur 4K Cycles OptiX Atlas Baker (64,000+ Real 3D Hair Curves!).

Uses official Blender 5.2 Hair Geometry Nodes asset library:
  C:\\Program Files\\Blender Foundation\\Blender 5.2\\5.2\\datafiles\\assets\\nodes\\procedural_hair_node_assets.blend
  Node groups chained: Clump Hair Curves -> Hair Curves Noise -> Frizz Hair Curves -> Set Hair Curve Profile

Bakes TWO complete 4096x4096 PBR texture sets into `parts/Cloak/textures/` under `GpuBakeSlot(worker_name="cloth", max_slots=2)`:
  1. 8-Swatch Shaggy Fur-Tuft Card Atlas (4x2 layout, 1024x2048 px per swatch, 36,000 real 3D strands):
     - T_BearFur_Strands_BaseColor.png       (dark #2C1D12 woolly undercoat + #6E5236 cinnamon mid + #9B7852 tawny guard tips)
     - T_FrostWolfFur_Strands_BaseColor.png  (#32363C charcoal root + #727880 silver-ash mid + #B5BCC4 frost tips)
     - T_BearFur_Strands_Alpha.png           (razor-sharp serrated individual tapered hairs & feathery tuft silhouettes)
     - T_BearFur_Strands_NormalGL.png        (true 3D cylindrical hair tangent-space normals, dilated, <1% bad Z)
     - T_BearFur_Strands_NormalDX.png        (DirectX -G for UE 5.9)
     - T_BearFur_Strands_AO.png              (real Cycles AO + root depth darkening)
     - T_BearFur_Strands_Roughness.png       (0.78..0.95 matte fur with subtle guard-hair tip sheen)
  2. Dense Matted 3D Fur Under-Pelt Bed (28,000 real 3D strands over dark matted hide):
     - T_BearFur_BaseColor.png
     - T_FrostWolfFur_BaseColor.png
     - T_BearFur_NormalGL.png
     - T_BearFur_NormalDX.png
     - T_BearFur_AO.png
     - T_BearFur_Roughness.png

Run headless:
    blender --background --python-exit-code 1 --python art/experiments/beowulf-swarm/parts/Cloak/scripts/bake_bear_fur_atlases.py
"""
from __future__ import annotations

import math
import sys
import time
from pathlib import Path
from typing import Dict, Tuple

import bpy
import numpy as np

SCRIPTS = Path(__file__).resolve().parent
PART = SCRIPTS.parent
HERO = PART.parents[1]
REPO = HERO.parents[2]
sys.path.insert(0, str(REPO / "tools/art/modular-swarm"))

from core.env_bootstrap import bootstrap  # noqa: E402
bootstrap()

from PIL import Image  # noqa: E402
from core.gpu_lock import GpuBakeSlot  # noqa: E402

HAIR_LIB = Path(r"C:\Program Files\Blender Foundation\Blender 5.2\5.2\datafiles\assets\nodes\procedural_hair_node_assets.blend")
TEX_DIR = PART / "textures"
WORK_DIR = PART / "work"
TEX_DIR.mkdir(parents=True, exist_ok=True)
WORK_DIR.mkdir(parents=True, exist_ok=True)

RES = 4096


def load_official_hair_groups() -> Dict[str, bpy.types.NodeTree]:
    want = [
        "Clump Hair Curves",
        "Hair Curves Noise",
        "Frizz Hair Curves",
        "Set Hair Curve Profile",
    ]
    with bpy.data.libraries.load(str(HAIR_LIB), link=False) as (df, dt):
        dt.node_groups = [n for n in want if n in df.node_groups]
    loaded = {ng.name: ng for ng in dt.node_groups if ng is not None}
    assert len(loaded) == len(want), f"Missing official Blender 5.2 hair node groups: {set(want) - set(loaded)}"
    return loaded


def attach_official_hair_gn(
    c_obj: bpy.types.Object,
    loaded: Dict[str, bpy.types.NodeTree],
    gn_name: str,
    clump_fac: float,
    clump_guide_dist: float,
    clump_tip_spread: float,
    noise_fac: float,
    noise_dist: float,
    noise_scale: float,
    frizz_fac: float,
    frizz_dist: float,
    radius: float,
    shape: float = 0.42,
    factor_min: float = 0.03,
) -> None:
    ng = bpy.data.node_groups.new(gn_name, "GeometryNodeTree")
    ng.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    n_in = ng.nodes.new("NodeGroupInput")
    n_out = ng.nodes.new("NodeGroupOutput")

    n_clump = ng.nodes.new("GeometryNodeGroup")
    n_clump.node_tree = loaded["Clump Hair Curves"]
    n_clump.inputs["Factor"].default_value = clump_fac
    n_clump.inputs["Shape"].default_value = 0.28
    n_clump.inputs["Tip Spread"].default_value = clump_tip_spread
    n_clump.inputs["Guide Distance"].default_value = clump_guide_dist
    n_clump.inputs["Preserve Length"].default_value = True

    n_noise = ng.nodes.new("GeometryNodeGroup")
    n_noise.node_tree = loaded["Hair Curves Noise"]
    n_noise.inputs["Factor"].default_value = noise_fac
    n_noise.inputs["Distance"].default_value = noise_dist
    n_noise.inputs["Shape"].default_value = 0.38
    n_noise.inputs["Scale"].default_value = noise_scale
    n_noise.inputs["Preserve Length"].default_value = True

    n_frizz = ng.nodes.new("GeometryNodeGroup")
    n_frizz.node_tree = loaded["Frizz Hair Curves"]
    n_frizz.inputs["Factor"].default_value = frizz_fac
    n_frizz.inputs["Distance"].default_value = frizz_dist
    n_frizz.inputs["Shape"].default_value = 0.44
    n_frizz.inputs["Preserve Length"].default_value = True

    n_prof = ng.nodes.new("GeometryNodeGroup")
    n_prof.node_tree = loaded["Set Hair Curve Profile"]
    n_prof.inputs["Replace Radius"].default_value = True
    n_prof.inputs["Radius"].default_value = radius
    n_prof.inputs["Shape"].default_value = shape
    n_prof.inputs["Factor Min"].default_value = factor_min
    n_prof.inputs["Factor Max"].default_value = 1.0

    ng.links.new(n_in.outputs["Geometry"], n_clump.inputs["Geometry"])
    ng.links.new(n_clump.outputs["Geometry"], n_noise.inputs["Geometry"])
    ng.links.new(n_noise.outputs["Geometry"], n_frizz.inputs["Geometry"])
    ng.links.new(n_frizz.outputs["Geometry"], n_prof.inputs["Geometry"])
    ng.links.new(n_prof.outputs["Geometry"], n_out.inputs["Geometry"])

    mod = c_obj.modifiers.new("OfficialHairNodes", "NODES")
    mod.node_group = ng


def setup_ortho_cycles(sc: bpy.types.Scene, res: int, transparent: bool) -> bpy.types.Object:
    cam_d = bpy.data.cameras.new("FurBakeCam")
    cam_d.type = "ORTHO"
    cam_d.ortho_scale = 1.0
    cam_d.clip_start = 0.01
    cam_d.clip_end = 5.0
    cam = bpy.data.objects.new("FurBakeCam", cam_d)
    sc.collection.objects.link(cam)
    cam.location = (0.0, 0.0, 1.0)
    cam.rotation_euler = (0.0, 0.0, 0.0)
    sc.camera = cam

    sc.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for backend in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = backend
            prefs.get_devices()
            gpus = [d for d in prefs.devices if d.type == backend]
            if gpus:
                for d in prefs.devices:
                    d.use = (d.type == backend)
                sc.cycles.device = "GPU"
                break
        except Exception:
            continue

    sc.cycles.use_denoising = False
    sc.cycles.use_adaptive_sampling = False
    try:
        sc.cycles_curves.shape = "RIBBON"
    except Exception:
        pass
    try:
        sc.render.hair_type = "STRIP"
    except Exception:
        pass

    sc.render.resolution_x = res
    sc.render.resolution_y = res
    sc.render.film_transparent = transparent
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.render.image_settings.color_depth = "8"
    sc.display_settings.display_device = "sRGB"
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    sc.view_settings.exposure = 0.0

    sc.world = bpy.data.worlds.new("BakeWorld")
    sc.world.use_nodes = True
    sc.world.node_tree.nodes["Background"].inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    sc.world.node_tree.nodes["Background"].inputs["Strength"].default_value = 1.0
    return cam


def srgb_to_lin(c: Tuple[float, float, float]) -> Tuple[float, float, float, float]:
    def f(x: float) -> float:
        return x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4
    return (f(c[0]), f(c[1]), f(c[2]), 1.0)


def hex_to_lin(h: str) -> Tuple[float, float, float, float]:
    h = h.lstrip("#")
    return srgb_to_lin((int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0))


def make_fur_albedo_mat(
    name: str,
    root_hex: str,
    mid_hex: str,
    tip_hex: str,
    val_min: float = 0.62,
    val_max: float = 1.38,
    sat: float = 1.02,
) -> bpy.types.Material:
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])

    hi = nt.nodes.new("ShaderNodeHairInfo")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.04
    ramp.color_ramp.elements[0].color = hex_to_lin(root_hex)
    e1 = ramp.color_ramp.elements.new(0.48)
    e1.color = hex_to_lin(mid_hex)
    ramp.color_ramp.elements[1].position = 0.93
    ramp.color_ramp.elements[1].color = hex_to_lin(tip_hex)
    nt.links.new(hi.outputs["Intercept"], ramp.inputs["Fac"])

    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = 0.0
    mr.inputs["From Max"].default_value = 1.0
    mr.inputs["To Min"].default_value = val_min
    mr.inputs["To Max"].default_value = val_max
    nt.links.new(hi.outputs["Random"], mr.inputs["Value"])

    hsv = nt.nodes.new("ShaderNodeHueSaturation")
    hsv.inputs["Saturation"].default_value = sat
    nt.links.new(mr.outputs["Result"], hsv.inputs["Value"])
    nt.links.new(ramp.outputs["Color"], hsv.inputs["Color"])
    nt.links.new(hsv.outputs["Color"], em.inputs["Color"])
    return m


def make_flat_color_mat(name: str, hex_col: str) -> bpy.types.Material:
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = hex_to_lin(hex_col)
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    return m


def make_normal_mat(name: str = "MAT_Bake_FurNormal") -> bpy.types.Material:
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])

    geo = nt.nodes.new("ShaderNodeNewGeometry")
    mul = nt.nodes.new("ShaderNodeVectorMath")
    mul.operation = "SCALE"
    mul.inputs["Scale"].default_value = 0.5
    nt.links.new(geo.outputs["Normal"], mul.inputs[0])

    add = nt.nodes.new("ShaderNodeVectorMath")
    add.operation = "ADD"
    add.inputs[1].default_value = (0.5, 0.5, 0.5)
    nt.links.new(mul.outputs["Vector"], add.inputs[0])
    nt.links.new(add.outputs["Vector"], em.inputs["Color"])
    return m


def make_ao_mat(name: str = "MAT_Bake_FurAO", dist: float = 0.045, root_min: float = 0.30) -> bpy.types.Material:
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])

    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 16
    ao.inputs["Distance"].default_value = dist

    hi = nt.nodes.new("ShaderNodeHairInfo")
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = 0.0
    mr.inputs["From Max"].default_value = 0.62
    mr.inputs["To Min"].default_value = root_min
    mr.inputs["To Max"].default_value = 1.0
    nt.links.new(hi.outputs["Intercept"], mr.inputs["Value"])

    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    nt.links.new(ao.outputs["AO"], mul.inputs[0])
    nt.links.new(mr.outputs["Result"], mul.inputs[1])
    nt.links.new(mul.outputs["Value"], em.inputs["Color"])
    return m


def dilate_rgb(rgb: np.ndarray, alpha: np.ndarray, iters: int = 32) -> np.ndarray:
    """Fast vectorized flood-dilation into transparent margin so mipmaps never get dark fringe halos."""
    out = rgb.copy()
    mask = alpha > 0.10
    for _ in range(iters):
        if mask.all():
            break
        acc = np.zeros_like(out)
        cnt = np.zeros(mask.shape, dtype=np.float32)
        for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            ms = np.roll(np.roll(mask, dy, axis=0), dx, axis=1)
            rs = np.roll(np.roll(out, dy, axis=0), dx, axis=1)
            acc += rs * ms[..., None]
            cnt += ms
        fill = (~mask) & (cnt > 0)
        if not fill.any():
            break
        out[fill] = acc[fill] / cnt[fill, None]
        mask = mask | fill
    return out


def create_curves_object(name: str, pos: np.ndarray, sc: bpy.types.Scene, emitter: bpy.types.Object) -> bpy.types.Object:
    n_curves, pts = pos.shape[0], pos.shape[1]
    c_data = bpy.data.hair_curves.new(name)
    c_data.add_curves([pts] * n_curves)
    c_obj = bpy.data.objects.new(name, c_data)
    sc.collection.objects.link(c_obj)
    try:
        c_data.surface = emitter
    except Exception:
        pass
    c_data.attributes["position"].data.foreach_set("vector", pos.reshape(-1))
    return c_obj


def _gen_swatch_curves_vec(
    rng: np.random.Generator,
    x_min: float,
    x_max: float,
    y_top: float,
    y_bot: float,
    n_curves: int,
    pts: int,
    n_clumps: int,
    drift_x: float,
    is_guard: bool,
    sparse_fin: bool,
    len_scale: float,
) -> np.ndarray:
    """Fully vectorized 3D shaggy bear-fur lock generator for ONE atlas swatch cell."""
    cell_w = x_max - x_min
    cell_h = y_top - y_bot
    ts = np.linspace(0.0, 1.0, pts, dtype=np.float32)[None, :]  # (1, pts)

    if sparse_fin:
        # Silhouette-breaker fin swatch: spiky/wavy protruding guard hairs radiating from dense dark root band!
        clump_centers = np.linspace(x_min + 0.14 * cell_w, x_max - 0.14 * cell_w, n_clumps, dtype=np.float32)
        ci = rng.integers(0, n_clumps, size=n_curves)
        dx0 = rng.normal(0.0, cell_w * (0.095 if is_guard else 0.135), size=n_curves).astype(np.float32)
        x0 = np.clip(clump_centers[ci] + dx0, x_min + 0.015 * cell_w, x_max - 0.015 * cell_w)
        edge_k = np.clip(np.abs(dx0) / (cell_w * 0.18), 0.0, 1.0)
        if is_guard:
            length = cell_h * len_scale * rng.uniform(0.55, 0.98, size=n_curves) * (1.0 - 0.35 * (edge_k ** 1.1))
            tip_pull = -dx0 * rng.uniform(0.32, 0.72, size=n_curves) + drift_x * cell_w
        else:
            length = cell_h * len_scale * rng.uniform(0.28, 0.58, size=n_curves)
            tip_pull = -dx0 * rng.uniform(0.15, 0.45, size=n_curves) + drift_x * cell_w * 0.5
        y0 = y_top - rng.uniform(0.0, cell_h * 0.08, size=n_curves)
    else:
        # Multi-clump shaggy pelt/mane swatch: dense dark root strip -> tapered pointed shaggy fur locks!
        clump_centers = np.linspace(x_min + 0.18 * cell_w, x_max - 0.18 * cell_w, n_clumps, dtype=np.float32)
        ci = rng.integers(0, n_clumps, size=n_curves)
        in_clump = rng.random(n_curves) < (0.86 if is_guard else 0.65)
        dx_clump = rng.normal(0.0, cell_w * (0.085 if n_clumps >= 3 else 0.115), size=n_curves).astype(np.float32)
        x_clump = np.clip(clump_centers[ci] + dx_clump, x_min + 0.012 * cell_w, x_max - 0.012 * cell_w)
        x_uni = rng.uniform(x_min + 0.015 * cell_w, x_max - 0.015 * cell_w, size=n_curves).astype(np.float32)
        x0 = np.where(in_clump, x_clump, x_uni)

        # Taper outer margins of each swatch gently so cards never show boxy rectangular side walls!
        u_rel = (x0 - x_min) / cell_w  # 0..1
        side_taper = np.clip(np.minimum(u_rel, 1.0 - u_rel) / 0.16, 0.0, 1.0)
        edge_k = np.clip(np.abs(dx_clump) / (cell_w * 0.16), 0.0, 1.0)

        if is_guard:
            base_len = rng.uniform(0.72, 0.97, size=n_curves) * (1.0 - 0.34 * (edge_k ** 1.15))
            uni_len = rng.uniform(0.45, 0.78, size=n_curves)
            length = cell_h * len_scale * np.where(in_clump, base_len, uni_len) * (0.58 + 0.42 * side_taper)
            tip_pull = np.where(in_clump, -dx_clump * rng.uniform(0.48, 0.80, size=n_curves), rng.uniform(-0.012, 0.012, size=n_curves))
            tip_pull = tip_pull + drift_x * cell_w * (0.7 + 0.6 * rng.random(n_curves))
        else:
            # Dense woolly undercoat packing the upper 62% of the tuft so cards never look see-through near roots!
            base_len = rng.uniform(0.36, 0.68, size=n_curves) * (1.0 - 0.25 * edge_k)
            length = cell_h * len_scale * base_len * (0.65 + 0.35 * side_taper)
            tip_pull = np.where(in_clump, -dx_clump * rng.uniform(0.25, 0.55, size=n_curves), rng.uniform(-0.010, 0.010, size=n_curves))
            tip_pull = tip_pull + drift_x * cell_w * 0.4

        # Stagger roots slightly along upper 18% of cell for deep lush shingling volume!
        y0 = y_top - rng.uniform(0.0, cell_h * (0.14 if is_guard else 0.18), size=n_curves)

    # Depth layering in Z so guard hairs float naturally ABOVE dense dark undercoat!
    z0 = (rng.uniform(0.002, 0.016, size=n_curves) if is_guard else rng.uniform(-0.012, 0.004, size=n_curves)).astype(np.float32)
    arch_z = rng.uniform(0.004, 0.016, size=n_curves).astype(np.float32)

    wave_amp = rng.uniform(0.002, 0.007, size=n_curves).astype(np.float32)
    wave_ph = rng.uniform(0.0, 2.0 * math.pi, size=n_curves).astype(np.float32)
    wave_freq = rng.uniform(1.4, 3.0, size=n_curves).astype(np.float32)

    # Keep all points strictly inside swatch horizontal bounds [x_min, x_max] and vertical bounds [y_bot, y_top]
    xs = x0[:, None] + tip_pull[:, None] * (ts ** 1.30) + wave_amp[:, None] * np.sin(ts * math.pi * wave_freq[:, None] + wave_ph[:, None]) * (ts ** 0.75)
    xs = np.clip(xs, x_min + 0.004, x_max - 0.004)
    ys = np.clip(y0[:, None] - length[:, None] * ts, y_bot + 0.004, y_top)
    zs = z0[:, None] + arch_z[:, None] * np.sin(ts * math.pi)

    pos = np.stack([xs, ys, zs], axis=-1).astype(np.float32)
    return pos


def bake_strands_atlas(loaded: Dict[str, bpy.types.NodeTree]) -> Tuple[Path, Path]:
    """Bake 4K 8-swatch shaggy Bear & FrostWolf fur-tuft atlas (36,000 real 3D strands!)."""
    t0 = time.time()
    print("=== [ATLAS 1/2] Building 36,000-strand 8-swatch 4K Shaggy Fur-Tuft Atlas ===", flush=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    loaded = load_official_hair_groups()

    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0.0, 0.0, -0.04))
    emitter = bpy.context.active_object
    emitter.name = "Strands_Emitter"
    emitter.hide_render = True

    rng = np.random.default_rng(20261206)
    pts = 12

    # 4 columns x 2 rows in [-0.5, +0.5] x [-0.5, +0.5]:
    # Row 0 (top V in [0.5, 1.0] -> Y in [0.0, +0.5]): 4 dense shoulder/pelt multi-clump swatches
    # Row 1 (bot V in [0.0, 0.5] -> Y in [-0.5, 0.0]): 4 shaggy hem, side-roll & wispy fin swatches
    swatch_specs = [
        # (col, row, n_clumps, drift_x, sparse_fin, len_scale)
        (0, 0, 3,  0.00, False, 0.96),  # Swatch 0: Broad 3-clump dense shoulder mane
        (1, 0, 2, +0.10, False, 0.95),  # Swatch 1: Asymmetric right-swept 2-clump upper mantle
        (2, 0, 2, -0.10, False, 0.95),  # Swatch 2: Asymmetric left-swept 2-clump upper mantle
        (3, 0, 3,  0.02, False, 0.97),  # Swatch 3: Overlapping 3-clump mid-back pelt cascade
        (0, 1, 2,  0.00, False, 0.99),  # Swatch 4: Long tapered shaggy hem/back tails
        (1, 1, 2, +0.14, False, 0.96),  # Swatch 5: Rolled side/front edge shaggy fur lock
        (2, 1, 4,  0.00, True,  0.98),  # Swatch 6: Wispy protruding silhouette-breaker fin swatch
        (3, 1, 3, -0.06, True,  0.96),  # Swatch 7: Coarse shaggy shoulder-crest fin swatch
    ]

    under_blocks = []
    guard_blocks = []
    for col, row, n_clumps, drift_x, sparse_fin, len_scale in swatch_specs:
        x_min = -0.5 + col * 0.25 + 0.006
        x_max = -0.5 + (col + 1) * 0.25 - 0.006
        if row == 0:
            y_top, y_bot = 0.494, 0.008
        else:
            y_top, y_bot = -0.006, -0.492

        n_u = 1800 if sparse_fin else 2700
        n_g = 2200 if sparse_fin else 2100
        under_blocks.append(_gen_swatch_curves_vec(rng, x_min, x_max, y_top, y_bot, n_u, pts, n_clumps, drift_x, False, sparse_fin, len_scale))
        guard_blocks.append(_gen_swatch_curves_vec(rng, x_min, x_max, y_top, y_bot, n_g, pts, n_clumps, drift_x, True, sparse_fin, len_scale))

    pos_under = np.concatenate(under_blocks, axis=0)
    pos_guard = np.concatenate(guard_blocks, axis=0)
    print(f"  Generated {len(pos_under):,} undercoat + {len(pos_guard):,} guard-hair curves = {len(pos_under)+len(pos_guard):,} total 3D strands!", flush=True)

    obj_under = create_curves_object("BearFur_Undercoat", pos_under, sc, emitter)
    obj_guard = create_curves_object("BearFur_GuardHairs", pos_guard, sc, emitter)

    # Official Blender 5.2 Procedural Hair Geometry Nodes!
    attach_official_hair_gn(
        obj_under, loaded, "GN_BearFur_Undercoat",
        clump_fac=0.28, clump_guide_dist=0.022, clump_tip_spread=0.24,
        noise_fac=0.60, noise_dist=0.0055, noise_scale=14.0,
        frizz_fac=0.72, frizz_dist=0.0042,
        radius=0.00072, shape=0.50, factor_min=0.05,
    )
    attach_official_hair_gn(
        obj_guard, loaded, "GN_BearFur_Guard",
        clump_fac=0.46, clump_guide_dist=0.028, clump_tip_spread=0.14,
        noise_fac=0.52, noise_dist=0.0048, noise_scale=10.5,
        frizz_fac=0.42, frizz_dist=0.0030,
        radius=0.00105, shape=0.38, factor_min=0.02,
    )

    setup_ortho_cycles(sc, RES, transparent=True)

    # Materials
    m_bear_u = make_fur_albedo_mat("M_Bear_Under", "#24160D", "#3B2718", "#583E28", 0.72, 1.25, 1.00)
    m_bear_g = make_fur_albedo_mat("M_Bear_Guard", "#2C1D12", "#6E5236", "#9B7852", 0.65, 1.38, 1.04)
    m_wolf_u = make_fur_albedo_mat("M_Wolf_Under", "#25292E", "#444950", "#656B74", 0.78, 1.22, 0.96)
    m_wolf_g = make_fur_albedo_mat("M_Wolf_Guard", "#32363C", "#727880", "#B5BCC4", 0.72, 1.32, 0.95)
    m_nrm = make_normal_mat("M_Strands_Normal")
    m_ao = make_ao_mat("M_Strands_AO", dist=0.042, root_min=0.28)

    raw_bear = WORK_DIR / "_v2_strands_raw_bear.png"
    raw_wolf = WORK_DIR / "_v2_strands_raw_wolf.png"
    raw_nrm = WORK_DIR / "_v2_strands_raw_nrm.png"
    raw_ao = WORK_DIR / "_v2_strands_raw_ao.png"

    def _assign(m_u, m_g):
        obj_under.data.materials.clear()
        obj_under.data.materials.append(m_u)
        obj_guard.data.materials.clear()
        obj_guard.data.materials.append(m_g)

    with GpuBakeSlot(worker_name="cloth", max_slots=2):
        # Pass 1: Bear Fur Albedo + Alpha (sRGB)
        _assign(m_bear_u, m_bear_g)
        sc.cycles.samples = 16
        sc.view_settings.view_transform = "Standard"
        sc.render.filepath = str(raw_bear)
        bpy.ops.render.render(write_still=True)

        # Pass 2: Frost Wolf Fur Albedo (sRGB, 100% pixel-aligned!)
        _assign(m_wolf_u, m_wolf_g)
        sc.cycles.samples = 12
        sc.view_settings.view_transform = "Standard"
        sc.render.filepath = str(raw_wolf)
        bpy.ops.render.render(write_still=True)

        # Pass 3: True 3D Cylindrical Hair Normal (linear Raw)
        _assign(m_nrm, m_nrm)
        sc.cycles.samples = 12
        sc.view_settings.view_transform = "Raw"
        sc.render.filepath = str(raw_nrm)
        bpy.ops.render.render(write_still=True)

        # Pass 4: Real Cycles AO + root depth (linear Raw)
        _assign(m_ao, m_ao)
        sc.cycles.samples = 16
        sc.view_settings.view_transform = "Raw"
        sc.render.filepath = str(raw_ao)
        bpy.ops.render.render(write_still=True)

    # Post-process + bleed dilation so mipmaps never show dark alpha fringes!
    im_bear = np.asarray(Image.open(raw_bear).convert("RGBA"), dtype=np.float32) / 255.0
    im_wolf = np.asarray(Image.open(raw_wolf).convert("RGBA"), dtype=np.float32) / 255.0
    im_nrm = np.asarray(Image.open(raw_nrm).convert("RGBA"), dtype=np.float32) / 255.0
    im_ao = np.asarray(Image.open(raw_ao).convert("RGBA"), dtype=np.float32) / 255.0

    alpha = im_bear[..., 3]
    # Crisp slightly boosted alpha for serrated tips while preserving individual hair gaps!
    alpha_clean = np.clip(np.power(np.clip(alpha, 0.0, 1.0), 0.90), 0.0, 1.0)

    bear_dil = dilate_rgb(im_bear[..., :3], alpha, iters=32)
    wolf_dil = dilate_rgb(im_wolf[..., :3], alpha, iters=32)

    n_dil = dilate_rgb(im_nrm[..., :3], alpha, iters=32)
    nv = n_dil * 2.0 - 1.0
    nv[..., 2] = np.maximum(0.32, nv[..., 2])
    nv /= np.sqrt(np.sum(nv * nv, axis=-1, keepdims=True)) + 1e-6
    n_gl = np.clip(nv * 0.5 + 0.5, 0.0, 1.0)
    n_gl = np.where(alpha[..., None] > 0.005, n_gl, np.array([0.5, 0.5, 1.0], dtype=np.float32))
    n_dx = n_gl.copy()
    n_dx[..., 1] = 1.0 - n_dx[..., 1]

    ao_dil = dilate_rgb(im_ao[..., :3], alpha, iters=24)[..., 0]
    ao_final = np.clip(0.24 + 0.76 * ao_dil, 0.18, 1.0)
    # Matte organic fur (0.78..0.95): dark roots rougher (0.95), sunlit guard-hair tips subtly shinier (0.78)!
    rough = np.clip(0.78 + 0.17 * (1.0 - ao_final), 0.78, 0.95)

    def _save_rgb(arr: np.ndarray, path: Path) -> None:
        Image.fromarray(np.clip(arr * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(path)

    def _save_l(arr: np.ndarray, path: Path) -> None:
        Image.fromarray(np.clip(arr * 255.0 + 0.5, 0, 255).astype(np.uint8), "L").save(path)

    p_bear = TEX_DIR / "T_BearFur_Strands_BaseColor.png"
    p_wolf = TEX_DIR / "T_FrostWolfFur_Strands_BaseColor.png"
    _save_rgb(bear_dil, p_bear)
    _save_rgb(wolf_dil, p_wolf)
    _save_l(alpha_clean, TEX_DIR / "T_BearFur_Strands_Alpha.png")
    _save_rgb(n_gl, TEX_DIR / "T_BearFur_Strands_NormalGL.png")
    _save_rgb(n_dx, TEX_DIR / "T_BearFur_Strands_NormalDX.png")
    _save_l(ao_final, TEX_DIR / "T_BearFur_Strands_AO.png")
    _save_l(rough, TEX_DIR / "T_BearFur_Strands_Roughness.png")

    bad_z = float(np.mean(n_dx[..., 2] < 0.5)) * 100.0
    print(f"=== [ATLAS 1 DONE in {time.time()-t0:.1f}s] alpha_cov={alpha_clean.mean():.3f} | bad_z={bad_z:.3f}% ===", flush=True)
    return raw_bear, raw_wolf


def bake_base_pelt_atlas() -> Tuple[Path, Path]:
    """Bake 4K Dense Matted 3D Bear & FrostWolf Fur Under-Pelt Bed (28,000 real 3D strands!)."""
    t0 = time.time()
    print("=== [ATLAS 2/2] Building 28,000-strand 4K Dense Matted 3D Fur Under-Pelt Bed ===", flush=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    loaded = load_official_hair_groups()

    # Dark matted hide backing plane filling the entire frustum so zero background shows through
    bpy.ops.mesh.primitive_plane_add(size=1.4, location=(0.0, 0.0, -0.015))
    backing = bpy.context.active_object
    backing.name = "MattedHide_Backing"

    rng = np.random.default_rng(20261299)
    pts = 10
    ts = np.linspace(0.0, 1.0, pts, dtype=np.float32)[None, :]

    def _gen_bed(n_curves: int, is_guard: bool) -> np.ndarray:
        # Stratified-jittered across [-0.56, +0.56] x [-0.50, +0.66] so strands cascade seamlessly past all 4 frustum borders!
        n_side = int(math.sqrt(n_curves))
        n_total = n_side * n_side
        gx, gy = np.meshgrid(np.arange(n_side, dtype=np.float32), np.arange(n_side, dtype=np.float32))
        x0 = -0.56 + ((gx.ravel() + rng.uniform(0.0, 1.0, size=n_total)) / n_side) * 1.12
        y0 = -0.46 + ((gy.ravel() + rng.uniform(0.0, 1.0, size=n_total)) / n_side) * 1.16

        # Organic wavy flow field (mimics heavy shaggy bear-pelt flow without mechanical grids!)
        flow_x = 0.018 * np.sin(y0 * 11.0 + x0 * 7.0) + rng.normal(0.0, 0.010, size=n_total)
        length = rng.uniform(0.11, 0.21, size=n_total) if is_guard else rng.uniform(0.07, 0.14, size=n_total)
        wave_amp = rng.uniform(0.002, 0.006, size=n_total)
        wave_ph = rng.uniform(0.0, 2.0 * math.pi, size=n_total)
        wave_freq = rng.uniform(1.5, 3.0, size=n_total)

        z0 = (rng.uniform(0.002, 0.014, size=n_total) if is_guard else rng.uniform(-0.008, 0.004, size=n_total))
        arch_z = rng.uniform(0.003, 0.012, size=n_total)

        xs = x0[:, None] + flow_x[:, None] * (ts ** 1.2) + wave_amp[:, None] * np.sin(ts * math.pi * wave_freq[:, None] + wave_ph[:, None]) * ts
        ys = y0[:, None] - length[:, None] * ts
        zs = z0[:, None] + arch_z[:, None] * np.sin(ts * math.pi)
        return np.stack([xs, ys, zs], axis=-1).astype(np.float32)

    pos_u = _gen_bed(16000, is_guard=False)
    pos_g = _gen_bed(12000, is_guard=True)
    print(f"  Generated {len(pos_u):,} undercoat + {len(pos_g):,} guard hairs = {len(pos_u)+len(pos_g):,} matted 3D bed strands!", flush=True)

    obj_u = create_curves_object("Bed_Undercoat", pos_u, sc, backing)
    obj_g = create_curves_object("Bed_GuardHairs", pos_g, sc, backing)

    attach_official_hair_gn(
        obj_u, loaded, "GN_Bed_Under",
        clump_fac=0.35, clump_guide_dist=0.026, clump_tip_spread=0.22,
        noise_fac=0.62, noise_dist=0.005, noise_scale=15.0,
        frizz_fac=0.76, frizz_dist=0.004,
        radius=0.00145, shape=0.52, factor_min=0.08,
    )
    attach_official_hair_gn(
        obj_g, loaded, "GN_Bed_Guard",
        clump_fac=0.50, clump_guide_dist=0.032, clump_tip_spread=0.14,
        noise_fac=0.55, noise_dist=0.0045, noise_scale=11.0,
        frizz_fac=0.44, frizz_dist=0.0028,
        radius=0.00185, shape=0.40, factor_min=0.04,
    )

    setup_ortho_cycles(sc, RES, transparent=False)

    m_bear_bg = make_flat_color_mat("M_Bed_BearBg", "#1E130B")
    m_wolf_bg = make_flat_color_mat("M_Bed_WolfBg", "#23262B")
    m_bear_u = make_fur_albedo_mat("M_Bed_BearU", "#23150C", "#3C291A", "#563D27", 0.72, 1.25, 1.00)
    m_bear_g = make_fur_albedo_mat("M_Bed_BearG", "#2C1D12", "#684D33", "#8E6E4A", 0.68, 1.34, 1.02)
    m_wolf_u = make_fur_albedo_mat("M_Bed_WolfU", "#24282E", "#434850", "#626871", 0.78, 1.20, 0.96)
    m_wolf_g = make_fur_albedo_mat("M_Bed_WolfG", "#32363C", "#6E7379", "#A8B0B8", 0.74, 1.28, 0.95)
    m_nrm = make_normal_mat("M_Bed_Normal")
    m_ao = make_ao_mat("M_Bed_AO", dist=0.038, root_min=0.32)
    m_bg_ao = make_flat_color_mat("M_Bed_BgAO", "#333333")

    raw_bear = WORK_DIR / "_v2_bed_raw_bear.png"
    raw_wolf = WORK_DIR / "_v2_bed_raw_wolf.png"
    raw_nrm = WORK_DIR / "_v2_bed_raw_nrm.png"
    raw_ao = WORK_DIR / "_v2_bed_raw_ao.png"

    def _assign(m_bg, m_u, m_g):
        for o, mat in ((backing, m_bg), (obj_u, m_u), (obj_g, m_g)):
            o.data.materials.clear()
            o.data.materials.append(mat)

    with GpuBakeSlot(worker_name="cloth", max_slots=2):
        _assign(m_bear_bg, m_bear_u, m_bear_g)
        sc.cycles.samples = 16
        sc.view_settings.view_transform = "Standard"
        sc.render.filepath = str(raw_bear)
        bpy.ops.render.render(write_still=True)

        _assign(m_wolf_bg, m_wolf_u, m_wolf_g)
        sc.cycles.samples = 12
        sc.view_settings.view_transform = "Standard"
        sc.render.filepath = str(raw_wolf)
        bpy.ops.render.render(write_still=True)

        _assign(m_nrm, m_nrm, m_nrm)
        sc.cycles.samples = 12
        sc.view_settings.view_transform = "Raw"
        sc.render.filepath = str(raw_nrm)
        bpy.ops.render.render(write_still=True)

        _assign(m_bg_ao, m_ao, m_ao)
        sc.cycles.samples = 16
        sc.view_settings.view_transform = "Raw"
        sc.render.filepath = str(raw_ao)
        bpy.ops.render.render(write_still=True)

    im_bear = np.asarray(Image.open(raw_bear).convert("RGB"), dtype=np.float32) / 255.0
    im_wolf = np.asarray(Image.open(raw_wolf).convert("RGB"), dtype=np.float32) / 255.0
    im_nrm = np.asarray(Image.open(raw_nrm).convert("RGB"), dtype=np.float32) / 255.0
    im_ao = np.asarray(Image.open(raw_ao).convert("RGB"), dtype=np.float32) / 255.0

    nv = im_nrm * 2.0 - 1.0
    nv[..., 2] = np.maximum(0.32, nv[..., 2])
    nv /= np.sqrt(np.sum(nv * nv, axis=-1, keepdims=True)) + 1e-6
    n_gl = np.clip(nv * 0.5 + 0.5, 0.0, 1.0)
    n_dx = n_gl.copy()
    n_dx[..., 1] = 1.0 - n_dx[..., 1]

    ao_final = np.clip(0.30 + 0.70 * im_ao[..., 0], 0.22, 1.0)
    rough = np.clip(0.86 + 0.12 * (1.0 - ao_final), 0.86, 0.98)

    def _save_rgb(arr: np.ndarray, path: Path) -> None:
        Image.fromarray(np.clip(arr * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(path)

    def _save_l(arr: np.ndarray, path: Path) -> None:
        Image.fromarray(np.clip(arr * 255.0 + 0.5, 0, 255).astype(np.uint8), "L").save(path)

    p_bear = TEX_DIR / "T_BearFur_BaseColor.png"
    p_wolf = TEX_DIR / "T_FrostWolfFur_BaseColor.png"
    _save_rgb(im_bear, p_bear)
    _save_rgb(im_wolf, p_wolf)
    _save_rgb(n_gl, TEX_DIR / "T_BearFur_NormalGL.png")
    _save_rgb(n_dx, TEX_DIR / "T_BearFur_NormalDX.png")
    _save_l(ao_final, TEX_DIR / "T_BearFur_AO.png")
    _save_l(rough, TEX_DIR / "T_BearFur_Roughness.png")

    bad_z = float(np.mean(n_dx[..., 2] < 0.5)) * 100.0
    print(f"=== [ATLAS 2 DONE in {time.time()-t0:.1f}s] bad_z={bad_z:.3f}% ===", flush=True)
    return p_bear, p_wolf


def main() -> None:
    t0 = time.time()
    raw_bear_s, raw_wolf_s = bake_strands_atlas({})
    p_bear_b, p_wolf_b = bake_base_pelt_atlas()

    # Compose 3x2 inspection preview sheet (1536x1024)
    pv = Image.new("RGB", (1536, 1024), (20, 22, 26))
    tiles = [
        (raw_bear_s, (0, 0)),
        (raw_wolf_s, (512, 0)),
        (TEX_DIR / "T_BearFur_Strands_Alpha.png", (1024, 0)),
        (TEX_DIR / "T_BearFur_Strands_NormalDX.png", (0, 512)),
        (p_bear_b, (512, 512)),
        (p_wolf_b, (1024, 512)),
    ]
    for path, xy in tiles:
        im = Image.open(path)
        if im.mode == "RGBA":
            bg = Image.new("RGBA", im.size, (20, 22, 26, 255))
            im = Image.alpha_composite(bg, im).convert("RGB")
        else:
            im = im.convert("RGB")
        pv.paste(im.resize((512, 512), Image.LANCZOS), xy)
    prev_path = WORK_DIR / "v2_fur_atlases_preview.png"
    pv.save(prev_path)
    print(f"=== [ALL 4K FUR ATLASES BAKED in {time.time()-t0:.1f}s] Preview -> {prev_path} ===", flush=True)


if __name__ == "__main__":
    main()
