"""V3 Airy Wispy Guard-Hair Strand Atlas Baker (4096x4096 Cycles OptiX, ~38-45% wispy alpha!).

Uses official Blender 5.2 `procedural_hair_node_assets.blend` (`Clump Hair Curves`, `Hair Curves Noise`,
`Frizz Hair Curves`, `Set Hair Curve Profile`) under `GpuBakeSlot(worker_name="cloth", max_slots=2)`.

Key V3 upgrade over V2:
  - Feathery, airy, fine individual tapered guard hairs (~38-45% alpha coverage, NOT 77% solid opaque blocks!)
  - Softly feathered root edge too (so surface-accent cards blend invisibly with zero hard top bar!)
  - Color-matched 1:1 to sculpted `MAT_BearFur_Ext` (`#26180E` -> `#5E4229` -> `#8B6846` for Bear,
    and balanced cool slate-grey `#2C3138` -> `#585F68` -> `#8E96A0` for FrostWolf — NEVER blinding white!).

Outputs into `parts/Cloak/textures/`:
  - T_BearFur_Strands_BaseColor.png
  - T_FrostWolfFur_Strands_BaseColor.png
  - T_BearFur_Strands_Alpha.png
  - T_BearFur_Strands_NormalGL.png
  - T_BearFur_Strands_NormalDX.png
  - T_BearFur_Strands_AO.png
  - T_BearFur_Strands_Roughness.png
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
    assert len(loaded) == len(want), f"Missing hair node groups: {set(want) - set(loaded)}"
    return loaded


def attach_hair_gn(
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
) -> None:
    ng = bpy.data.node_groups.new(gn_name, "GeometryNodeTree")
    ng.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    n_in = ng.nodes.new("NodeGroupInput")
    n_out = ng.nodes.new("NodeGroupOutput")

    n_clump = ng.nodes.new("GeometryNodeGroup")
    n_clump.node_tree = loaded["Clump Hair Curves"]
    n_clump.inputs["Factor"].default_value = clump_fac
    n_clump.inputs["Shape"].default_value = 0.25
    n_clump.inputs["Tip Spread"].default_value = clump_tip_spread
    n_clump.inputs["Guide Distance"].default_value = clump_guide_dist
    n_clump.inputs["Preserve Length"].default_value = True

    n_noise = ng.nodes.new("GeometryNodeGroup")
    n_noise.node_tree = loaded["Hair Curves Noise"]
    n_noise.inputs["Factor"].default_value = noise_fac
    n_noise.inputs["Distance"].default_value = noise_dist
    n_noise.inputs["Shape"].default_value = 0.42
    n_noise.inputs["Scale"].default_value = noise_scale
    n_noise.inputs["Preserve Length"].default_value = True

    n_frizz = ng.nodes.new("GeometryNodeGroup")
    n_frizz.node_tree = loaded["Frizz Hair Curves"]
    n_frizz.inputs["Factor"].default_value = frizz_fac
    n_frizz.inputs["Distance"].default_value = frizz_dist
    n_frizz.inputs["Shape"].default_value = 0.48
    n_frizz.inputs["Preserve Length"].default_value = True

    n_prof = ng.nodes.new("GeometryNodeGroup")
    n_prof.node_tree = loaded["Set Hair Curve Profile"]
    n_prof.inputs["Replace Radius"].default_value = True
    n_prof.inputs["Radius"].default_value = radius
    n_prof.inputs["Shape"].default_value = 0.40
    n_prof.inputs["Factor Min"].default_value = 0.02
    n_prof.inputs["Factor Max"].default_value = 1.0

    ng.links.new(n_in.outputs["Geometry"], n_clump.inputs["Geometry"])
    ng.links.new(n_clump.outputs["Geometry"], n_noise.inputs["Geometry"])
    ng.links.new(n_noise.outputs["Geometry"], n_frizz.inputs["Geometry"])
    ng.links.new(n_frizz.outputs["Geometry"], n_prof.inputs["Geometry"])
    ng.links.new(n_prof.outputs["Geometry"], n_out.inputs["Geometry"])

    mod = c_obj.modifiers.new("OfficialHairNodes", "NODES")
    mod.node_group = ng


def hex_to_lin(h: str) -> Tuple[float, float, float, float]:
    h = h.lstrip("#")
    def f(x: float) -> float:
        return x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4
    return (f(int(h[0:2], 16) / 255.0), f(int(h[2:4], 16) / 255.0), f(int(h[4:6], 16) / 255.0), 1.0)


def make_albedo_mat(name: str, root_hex: str, mid_hex: str, tip_hex: str) -> bpy.types.Material:
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])

    hi = nt.nodes.new("ShaderNodeHairInfo")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.06
    ramp.color_ramp.elements[0].color = hex_to_lin(root_hex)
    e1 = ramp.color_ramp.elements.new(0.50)
    e1.color = hex_to_lin(mid_hex)
    ramp.color_ramp.elements[1].position = 0.94
    ramp.color_ramp.elements[1].color = hex_to_lin(tip_hex)
    nt.links.new(hi.outputs["Intercept"], ramp.inputs["Fac"])

    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = 0.0
    mr.inputs["From Max"].default_value = 1.0
    mr.inputs["To Min"].default_value = 0.72
    mr.inputs["To Max"].default_value = 1.28
    nt.links.new(hi.outputs["Random"], mr.inputs["Value"])

    hsv = nt.nodes.new("ShaderNodeHueSaturation")
    hsv.inputs["Saturation"].default_value = 1.0
    nt.links.new(mr.outputs["Result"], hsv.inputs["Value"])
    nt.links.new(ramp.outputs["Color"], hsv.inputs["Color"])
    nt.links.new(hsv.outputs["Color"], em.inputs["Color"])
    return m


def make_normal_mat() -> bpy.types.Material:
    m = bpy.data.materials.new("M_Wispy_Normal")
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


def make_ao_mat() -> bpy.types.Material:
    m = bpy.data.materials.new("M_Wispy_AO")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 16
    ao.inputs["Distance"].default_value = 0.04
    hi = nt.nodes.new("ShaderNodeHairInfo")
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = 0.0
    mr.inputs["From Max"].default_value = 0.55
    mr.inputs["To Min"].default_value = 0.36
    mr.inputs["To Max"].default_value = 1.0
    nt.links.new(hi.outputs["Intercept"], mr.inputs["Value"])
    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    nt.links.new(ao.outputs["AO"], mul.inputs[0])
    nt.links.new(mr.outputs["Result"], mul.inputs[1])
    nt.links.new(mul.outputs["Value"], em.inputs["Color"])
    return m


def dilate_rgb(rgb: np.ndarray, alpha: np.ndarray, iters: int = 32) -> np.ndarray:
    out = rgb.copy()
    mask = alpha > 0.08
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


def gen_wispy_swatch(
    rng: np.random.Generator,
    x_min: float,
    x_max: float,
    y_top: float,
    y_bot: float,
    n_curves: int,
    pts: int,
    n_clumps: int,
    drift_x: float,
    airy_mode: bool,
) -> np.ndarray:
    """Generate airy, feathery, split-subclump guard-hair strands (~38-45% alpha coverage, ZERO solid opaque blocks!)."""
    cw = x_max - x_min
    ch = y_top - y_bot
    ts = np.linspace(0.0, 1.0, pts, dtype=np.float32)[None, :]

    # Distinct narrow split sub-clumps with airy gaps between them!
    centers = np.linspace(x_min + 0.16 * cw, x_max - 0.16 * cw, n_clumps, dtype=np.float32)
    ci = rng.integers(0, n_clumps, size=n_curves)
    spread = cw * (0.060 if airy_mode else 0.072)
    dx0 = rng.normal(0.0, spread, size=n_curves).astype(np.float32)
    x0 = np.clip(centers[ci] + dx0, x_min + 0.025 * cw, x_max - 0.025 * cw)

    # Soft feathering at BOTH side edges AND staggered root heights (eliminates hard horizontal top bar!)
    u_rel = (x0 - x_min) / cw
    side_env = np.clip(np.minimum(u_rel, 1.0 - u_rel) / 0.22, 0.0, 1.0)
    edge_k = np.clip(np.abs(dx0) / (cw * 0.14), 0.0, 1.0)

    y_stagger = rng.uniform(0.0, ch * (0.24 if airy_mode else 0.16), size=n_curves)
    y0 = y_top - y_stagger
    max_len = (y0 - y_bot - 0.008)
    length = np.minimum(
        max_len,
        ch * rng.uniform(0.45, 0.94, size=n_curves) * (1.0 - 0.36 * (edge_k ** 1.1)) * (0.50 + 0.50 * side_env),
    )
    length = np.maximum(ch * 0.18, length)

    tip_pull = -dx0 * rng.uniform(0.35, 0.72, size=n_curves) + drift_x * cw * rng.uniform(0.6, 1.3, size=n_curves)
    wave_amp = rng.uniform(0.0025, 0.0075, size=n_curves).astype(np.float32)
    wave_ph = rng.uniform(0.0, 2.0 * math.pi, size=n_curves).astype(np.float32)
    wave_freq = rng.uniform(1.4, 3.0, size=n_curves).astype(np.float32)

    z0 = rng.uniform(-0.008, 0.012, size=n_curves).astype(np.float32)
    arch_z = rng.uniform(0.003, 0.014, size=n_curves).astype(np.float32)

    xs = np.clip(
        x0[:, None] + tip_pull[:, None] * (ts ** 1.25) + wave_amp[:, None] * np.sin(ts * math.pi * wave_freq[:, None] + wave_ph[:, None]) * (ts ** 0.8),
        x_min + 0.004,
        x_max - 0.004,
    )
    ys = np.clip(y0[:, None] - length[:, None] * ts, y_bot + 0.004, y_top)
    zs = z0[:, None] + arch_z[:, None] * np.sin(ts * math.pi)
    return np.stack([xs, ys, zs], axis=-1).astype(np.float32)


def main() -> None:
    t0 = time.time()
    print("=== [V3 WISPY STRAND ATLAS] Baking 4K Airy Guard-Hair Atlas (~38-45% alpha!) ===", flush=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    loaded = load_official_hair_groups()

    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0.0, 0.0, -0.04))
    emitter = bpy.context.active_object
    emitter.hide_render = True

    rng = np.random.default_rng(20261233)
    pts = 12
    # 8 distinct airy guard-hair swatches (4 cols x 2 rows)
    specs = [
        (0, 0, 3,  0.00, False, 1250),  # 0: Feathery 3-tuft shoulder edge wisp
        (1, 0, 2, +0.12, False, 1150),  # 1: Right-swept 2-tuft silhouette wisp
        (2, 0, 2, -0.12, False, 1150),  # 2: Left-swept 2-tuft silhouette wisp
        (3, 0, 3,  0.04, False, 1200),  # 3: Airy 3-tuft hem tail wisp
        (0, 1, 2,  0.00, True,  1050),  # 4: Ultra-airy tapered hem lock
        (1, 1, 2, +0.15, True,  1050),  # 5: Airy curved border wisp
        (2, 1, 4,  0.00, True,  1100),  # 6: Sparse protruding fine guard hairs
        (3, 1, 3, -0.08, True,  1050),  # 7: Fine scattered surface accent wisps
    ]

    blocks = []
    for col, row, n_cl, dr, airy, n_c in specs:
        x_min = -0.5 + col * 0.25 + 0.007
        x_max = -0.5 + (col + 1) * 0.25 - 0.007
        y_top, y_bot = (0.493, 0.008) if row == 0 else (-0.007, -0.492)
        blocks.append(gen_wispy_swatch(rng, x_min, x_max, y_top, y_bot, n_c, pts, n_cl, dr, airy))

    pos = np.concatenate(blocks, axis=0)
    print(f"  Generated {len(pos):,} airy 3D guard-hair strands!", flush=True)

    c_data = bpy.data.hair_curves.new("V3_WispyGuardHairs")
    c_data.add_curves([pts] * len(pos))
    c_obj = bpy.data.objects.new("V3_WispyGuardHairs", c_data)
    sc.collection.objects.link(c_obj)
    try:
        c_data.surface = emitter
    except Exception:
        pass
    c_data.attributes["position"].data.foreach_set("vector", pos.reshape(-1))

    attach_hair_gn(
        c_obj, loaded, "GN_V3_WispyGuard",
        clump_fac=0.42, clump_guide_dist=0.024, clump_tip_spread=0.18,
        noise_fac=0.58, noise_dist=0.0052, noise_scale=12.0,
        frizz_fac=0.55, frizz_dist=0.0036,
        radius=0.00058,  # Fine wispy individual hairs -> ~38-45% airy alpha!
    )

    # Ortho Cycles OptiX setup
    cam_d = bpy.data.cameras.new("Cam")
    cam_d.type = "ORTHO"
    cam_d.ortho_scale = 1.0
    cam = bpy.data.objects.new("Cam", cam_d)
    sc.collection.objects.link(cam)
    cam.location = (0.0, 0.0, 1.0)
    sc.camera = cam

    sc.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for backend in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = backend
            prefs.get_devices()
            if any(d.type == backend for d in prefs.devices):
                for d in prefs.devices:
                    d.use = (d.type == backend)
                sc.cycles.device = "GPU"
                break
        except Exception:
            continue
    sc.cycles.use_denoising = False
    try:
        sc.cycles_curves.shape = "RIBBON"
    except Exception:
        pass
    sc.render.resolution_x = RES
    sc.render.resolution_y = RES
    sc.render.film_transparent = True
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    sc.world = bpy.data.worlds.new("W")
    sc.world.use_nodes = True
    sc.world.node_tree.nodes["Background"].inputs["Color"].default_value = (1, 1, 1, 1)

    # Color-matched 1:1 to sculpted Bear (#26180E -> #5E4229 -> #8B6846) & FrostWolf (#2C3138 -> #585F68 -> #8E96A0)!
    m_bear = make_albedo_mat("M_V3_BearWisps", "#26180E", "#5E4229", "#8B6846")
    m_wolf = make_albedo_mat("M_V3_WolfWisps", "#2C3138", "#585F68", "#8E96A0")
    m_nrm = make_normal_mat()
    m_ao = make_ao_mat()

    raw_bear = WORK_DIR / "_v3_wispy_bear.png"
    raw_wolf = WORK_DIR / "_v3_wispy_wolf.png"
    raw_nrm = WORK_DIR / "_v3_wispy_nrm.png"
    raw_ao = WORK_DIR / "_v3_wispy_ao.png"

    with GpuBakeSlot(worker_name="cloth", max_slots=2):
        for mat, vt, smp, path in (
            (m_bear, "Standard", 16, raw_bear),
            (m_wolf, "Standard", 12, raw_wolf),
            (m_nrm,  "Raw",      12, raw_nrm),
            (m_ao,   "Raw",      16, raw_ao),
        ):
            c_obj.data.materials.clear()
            c_obj.data.materials.append(mat)
            sc.view_settings.view_transform = vt
            sc.cycles.samples = smp
            sc.render.filepath = str(path)
            bpy.ops.render.render(write_still=True)

    im_b = np.asarray(Image.open(raw_bear).convert("RGBA"), dtype=np.float32) / 255.0
    im_w = np.asarray(Image.open(raw_wolf).convert("RGBA"), dtype=np.float32) / 255.0
    im_n = np.asarray(Image.open(raw_nrm).convert("RGBA"), dtype=np.float32) / 255.0
    im_a = np.asarray(Image.open(raw_ao).convert("RGBA"), dtype=np.float32) / 255.0

    alpha = im_b[..., 3]
    # Soft vertical root-edge feather on top 6% of each row so surface-accent cards NEVER show a hard horizontal top seam!
    yy = np.linspace(0.0, 1.0, RES, dtype=np.float32)[:, None]
    row_local = np.where(yy < 0.5, yy / 0.5, (yy - 0.5) / 0.5)  # 0 at top of row, 1 at bottom
    root_feather = np.clip((row_local - 0.012) / 0.055, 0.0, 1.0)
    alpha_clean = np.clip(alpha * root_feather, 0.0, 1.0)

    b_dil = dilate_rgb(im_b[..., :3], alpha, iters=32)
    w_dil = dilate_rgb(im_w[..., :3], alpha, iters=32)
    n_dil = dilate_rgb(im_n[..., :3], alpha, iters=32)
    nv = n_dil * 2.0 - 1.0
    nv[..., 2] = np.maximum(0.32, nv[..., 2])
    nv /= np.sqrt(np.sum(nv * nv, axis=-1, keepdims=True)) + 1e-6
    n_gl = np.clip(nv * 0.5 + 0.5, 0.0, 1.0)
    n_gl = np.where(alpha[..., None] > 0.005, n_gl, np.array([0.5, 0.5, 1.0], dtype=np.float32))
    n_dx = n_gl.copy()
    n_dx[..., 1] = 1.0 - n_dx[..., 1]

    ao_dil = dilate_rgb(im_a[..., :3], alpha, iters=24)[..., 0]
    ao_final = np.clip(0.28 + 0.72 * ao_dil, 0.22, 1.0)
    rough = np.clip(0.82 + 0.14 * (1.0 - ao_final), 0.82, 0.96)

    def _srgb(a, p):
        Image.fromarray(np.clip(a * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(p)

    def _sl(a, p):
        Image.fromarray(np.clip(a * 255.0 + 0.5, 0, 255).astype(np.uint8), "L").save(p)

    _srgb(b_dil, TEX_DIR / "T_BearFur_Strands_BaseColor.png")
    _srgb(w_dil, TEX_DIR / "T_FrostWolfFur_Strands_BaseColor.png")
    _sl(alpha_clean, TEX_DIR / "T_BearFur_Strands_Alpha.png")
    _srgb(n_gl, TEX_DIR / "T_BearFur_Strands_NormalGL.png")
    _srgb(n_dx, TEX_DIR / "T_BearFur_Strands_NormalDX.png")
    _sl(ao_final, TEX_DIR / "T_BearFur_Strands_AO.png")
    _sl(rough, TEX_DIR / "T_BearFur_Strands_Roughness.png")

    bad_z = float(np.mean(n_dx[..., 2] < 0.5)) * 100.0
    print(f"=== [V3 WISPY STRAND ATLAS DONE in {time.time()-t0:.1f}s] alpha_cov={alpha_clean.mean():.3f} (target 0.35..0.48) | bad_z={bad_z:.3f}% ===", flush=True)


if __name__ == "__main__":
    main()
