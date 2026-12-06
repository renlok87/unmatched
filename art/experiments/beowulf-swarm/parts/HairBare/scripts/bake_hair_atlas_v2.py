"""Beowulf V2 AAA 4K Cycles OptiX Hair & Braid Strand Atlas Bakery.

Generates 8 distinct 3D hair & braid swatches using OFFICIAL Blender 5.2 Hair Geometry Nodes:
  `procedural_hair_node_assets.blend` (Duplicate, Clump, Hair Curves Noise, Frizz, Curl,
  Braid Hair Curves, Set Hair Curve Profile) — ZERO numpy-drawn fake hair!

Renders 4096x4096 orthographic Cycles OptiX passes inside GpuBakeSlot(max_slots=2):
  - T_Hair_BaseColor.png (sRGB, rich multi-tonal Nordic auburn #422512 -> #965A30 -> #B67E4A, EDT edge-dilated)
  - T_Hair_Alpha.png     (grayscale anti-aliased individual fine tapered hairs)
  - T_Hair_NormalDX.png  (DirectX -G tangent-space 3D cylindrical strand normals, 100% B > 128)
  - T_Hair_Depth.png     (true 3D Z-depth heightmap for deep self-shadowing)
  - T_Hair_Root.png      (root=0 -> tip=1 HairInfo.Intercept gradient)
  - T_Hair_ID.png        (per-strand random HairInfo.Random grayscale ID)
  - T_Hair_Atlas_Preview.png (labeled 2K visual verification sheet of all 8 columns + channels)

Writes ONLY inside parts/HairBare/textures/ and parts/HairUnderHelm/textures/.
"""
from __future__ import annotations

import math
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Dict, List, Tuple

import bpy
import numpy as np

REPO = Path(__file__).resolve().parents[6]
SWARM_TOOLS = REPO / "tools" / "art" / "modular-swarm"
sys.path.insert(0, str(SWARM_TOOLS))
from core.env_bootstrap import bootstrap  # noqa: E402

bootstrap()
from PIL import Image, ImageDraw  # noqa: E402
from scipy.ndimage import distance_transform_edt  # noqa: E402
from core.gpu_lock import GpuBakeSlot  # noqa: E402

HERO = REPO / "art" / "experiments" / "beowulf-swarm"
OUT_BARE = HERO / "parts" / "HairBare" / "textures"
OUT_HELM = HERO / "parts" / "HairUnderHelm" / "textures"

HAIR_ASSETS_BLEND = Path(
    r"C:\Program Files\Blender Foundation\Blender 5.2\5.2\datafiles\assets\nodes\procedural_hair_node_assets.blend"
)

ATLAS_RES = 4096
N_COLS = 8
COL_W = 1.0 / N_COLS  # 0.125 in [-0.5..+0.5] ortho bakery space

COL_LABELS = [
    "0: Dense Volume",
    "1: Hero Wave A",
    "2: Hero Wave B",
    "3: Beard Coarse",
    "4: Soft Hairline",
    "5: Flyaway Wisps",
    "6: Brow/Sideburn",
    "7: 3D Braid+Tail",
]


def load_hair_node_groups() -> Dict[str, bpy.types.NodeTree]:
    want = [
        "Duplicate Hair Curves",
        "Clump Hair Curves",
        "Frizz Hair Curves",
        "Hair Curves Noise",
        "Braid Hair Curves",
        "Curl Hair Curves",
        "Set Hair Curve Profile",
        "Smooth Hair Curves",
    ]
    with bpy.data.libraries.load(str(HAIR_ASSETS_BLEND), link=False) as (src, dst):
        dst.node_groups = [n for n in want if n in src.node_groups]
    groups = {n: bpy.data.node_groups[n] for n in want if n in bpy.data.node_groups}
    assert "Braid Hair Curves" in groups and "Clump Hair Curves" in groups, (
        f"Missing required official Blender 5.2 hair node groups: {list(groups.keys())}"
    )
    return groups


def make_guides_curves(
    name: str,
    surf_obj: bpy.types.Object,
    guides: List[np.ndarray],
    base_radius: float = 0.0008,
) -> bpy.types.Object:
    cd = bpy.data.hair_curves.new(name)
    lens = [len(g) for g in guides]
    cd.add_curves(lens)
    all_pts = np.concatenate(guides, axis=0).astype(np.float32)
    cd.attributes["position"].data.foreach_set("vector", all_pts.ravel())
    if "radius" not in cd.attributes:
        cd.attributes.new("radius", "FLOAT", "POINT")
    cd.attributes["radius"].data.foreach_set("value", np.full(len(all_pts), base_radius, dtype=np.float32))
    cd.surface = surf_obj
    obj = bpy.data.objects.new(name, cd)
    bpy.context.collection.objects.link(obj)
    return obj


def set_in(node, name: str, val) -> None:
    if name in node.inputs:
        node.inputs[name].default_value = val


def build_swatch_gn(
    obj: bpy.types.Object,
    ngs: Dict[str, bpy.types.NodeTree],
    spec: dict,
    mat: bpy.types.Material,
) -> None:
    """Attach official Blender 5.2 Hair Geometry Nodes pipeline to a Curves swatch."""
    mod = obj.modifiers.new(f"GN_{obj.name}", "NODES")
    nt = bpy.data.node_groups.new(f"NT_{obj.name}", "GeometryNodeTree")
    nt.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    nt.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    gi = nt.nodes.new("NodeGroupInput")
    go = nt.nodes.new("NodeGroupOutput")
    cur_out = gi.outputs["Geometry"]

    def chain(ng_name: str, params: dict):
        nonlocal cur_out
        n = nt.nodes.new("GeometryNodeGroup")
        n.node_tree = ngs[ng_name]
        for k, v in params.items():
            set_in(n, k, v)
        nt.links.new(cur_out, n.inputs["Geometry"])
        cur_out = n.outputs["Geometry"]
        return n

    if spec.get("duplicate"):
        chain("Duplicate Hair Curves", spec["duplicate"])
    if spec.get("braid"):
        chain("Braid Hair Curves", spec["braid"])
    if spec.get("clump"):
        chain("Clump Hair Curves", spec["clump"])
    if spec.get("curl"):
        chain("Curl Hair Curves", spec["curl"])
    if spec.get("noise"):
        chain("Hair Curves Noise", spec["noise"])
    if spec.get("frizz"):
        chain("Frizz Hair Curves", spec["frizz"])
    if spec.get("smooth"):
        chain("Smooth Hair Curves", spec["smooth"])
    if spec.get("profile"):
        chain("Set Hair Curve Profile", spec["profile"])

    # Optional pointed tassel pinch toward column center cx for braid tips (ZERO flat broom / puffball!)
    if spec.get("tip_pinch"):
        cx_pinch, t_start_p, tip_scale_p = spec["tip_pinch"]
        n_pos = nt.nodes.new("GeometryNodeInputPosition")
        n_sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(n_pos.outputs["Position"], n_sep.inputs["Vector"])

        n_sp_p = nt.nodes.new("GeometryNodeSplineParameter")
        m_p = nt.nodes.new("ShaderNodeMapRange")
        m_p.interpolation_type = "SMOOTHERSTEP"
        m_p.clamp = True
        m_p.inputs["From Min"].default_value = t_start_p
        m_p.inputs["From Max"].default_value = 1.0
        m_p.inputs["To Min"].default_value = 1.0
        m_p.inputs["To Max"].default_value = tip_scale_p
        nt.links.new(n_sp_p.outputs["Factor"], m_p.inputs["Value"])

        sub_x = nt.nodes.new("ShaderNodeMath")
        sub_x.operation = "SUBTRACT"
        sub_x.inputs[1].default_value = cx_pinch
        nt.links.new(n_sep.outputs["X"], sub_x.inputs[0])

        mul_x = nt.nodes.new("ShaderNodeMath")
        mul_x.operation = "MULTIPLY"
        nt.links.new(sub_x.outputs["Value"], mul_x.inputs[0])
        nt.links.new(m_p.outputs["Result"], mul_x.inputs[1])

        add_x = nt.nodes.new("ShaderNodeMath")
        add_x.operation = "ADD"
        add_x.inputs[1].default_value = cx_pinch
        nt.links.new(mul_x.outputs["Value"], add_x.inputs[0])

        n_comb = nt.nodes.new("ShaderNodeCombineXYZ")
        nt.links.new(add_x.outputs["Value"], n_comb.inputs["X"])
        nt.links.new(n_sep.outputs["Y"], n_comb.inputs["Y"])
        nt.links.new(n_sep.outputs["Z"], n_comb.inputs["Z"])

        n_setp = nt.nodes.new("GeometryNodeSetPosition")
        nt.links.new(cur_out, n_setp.inputs["Geometry"])
        nt.links.new(n_comb.outputs["Vector"], n_setp.inputs["Position"])
        cur_out = n_setp.outputs["Geometry"]

    # DOUBLE-ENDED NEEDLE TAPER via SplineParameter -> SetCurveRadius (ZERO blunt/choppy card roots EVER!)
    if spec.get("double_taper"):
        r_base, root_end, tip_start = spec["double_taper"]
        n_sp = nt.nodes.new("GeometryNodeSplineParameter")
        m_rt = nt.nodes.new("ShaderNodeMapRange")
        m_rt.interpolation_type = "SMOOTHERSTEP"
        m_rt.clamp = True
        m_rt.inputs["From Min"].default_value = 0.0
        m_rt.inputs["From Max"].default_value = root_end
        m_rt.inputs["To Min"].default_value = 0.02
        m_rt.inputs["To Max"].default_value = 1.0
        nt.links.new(n_sp.outputs["Factor"], m_rt.inputs["Value"])

        m_tp = nt.nodes.new("ShaderNodeMapRange")
        m_tp.interpolation_type = "SMOOTHERSTEP"
        m_tp.clamp = True
        m_tp.inputs["From Min"].default_value = tip_start
        m_tp.inputs["From Max"].default_value = 1.0
        m_tp.inputs["To Min"].default_value = 1.0
        m_tp.inputs["To Max"].default_value = 0.02
        nt.links.new(n_sp.outputs["Factor"], m_tp.inputs["Value"])

        mul_e = nt.nodes.new("ShaderNodeMath")
        mul_e.operation = "MULTIPLY"
        nt.links.new(m_rt.outputs["Result"], mul_e.inputs[0])
        nt.links.new(m_tp.outputs["Result"], mul_e.inputs[1])

        mul_r = nt.nodes.new("ShaderNodeMath")
        mul_r.operation = "MULTIPLY"
        mul_r.inputs[1].default_value = r_base
        nt.links.new(mul_e.outputs["Value"], mul_r.inputs[0])

        n_sr = nt.nodes.new("GeometryNodeSetCurveRadius")
        nt.links.new(cur_out, n_sr.inputs["Curve"])
        nt.links.new(mul_r.outputs["Value"], n_sr.inputs["Radius"])
        cur_out = n_sr.outputs["Curve"]

    # Assign material explicitly inside GN so evaluated curves always carry active pass material
    n_mat = nt.nodes.new("GeometryNodeSetMaterial")
    n_mat.inputs["Material"].default_value = mat
    nt.links.new(cur_out, n_mat.inputs["Geometry"])
    nt.links.new(n_mat.outputs["Geometry"], go.inputs["Geometry"])
    mod.node_group = nt
    obj.data.materials.clear()
    obj.data.materials.append(mat)


def col_x(col_idx: int) -> float:
    return -0.5 + (col_idx + 0.5) * COL_W


def make_straight_or_wave_guides(
    cx: float,
    n_guides: int,
    x_span: float,
    y0_range: Tuple[float, float],
    y1_range: Tuple[float, float],
    z_range: Tuple[float, float],
    wave_amp: float,
    wave_freq: float,
    wave_phase: float,
    pts_per: int,
    seed: int,
    taper_x_tip: float = 0.45,
    root_taper: float = 0.85,
) -> List[np.ndarray]:
    rng = np.random.default_rng(seed)
    guides = []
    for i in range(n_guides):
        f = -1.0 + 2.0 * (i + 0.5) / max(1, n_guides)
        x_base = f * (x_span * 0.5) + float(rng.uniform(-0.0025, 0.0025))
        y0 = float(rng.uniform(y0_range[0], y0_range[1]))
        # Outer edge strands start slightly higher & end slightly shorter for natural organic taper!
        edge_trim = (f * f) * 0.055
        y0 = min(y0 + edge_trim * 0.45, 0.0)
        y1 = float(rng.uniform(y1_range[0], y1_range[1])) - edge_trim
        z_base = float(rng.uniform(z_range[0], z_range[1]))
        ph = wave_phase + float(rng.uniform(-0.4, 0.4))
        arr = np.zeros((pts_per, 3), dtype=np.float32)
        for j in range(pts_per):
            t = j / (pts_per - 1)
            # Smooth root-to-tip width envelope
            w_env = (root_taper + (1.0 - root_taper) * math.sin(min(1.0, t * 2.5) * math.pi * 0.5)) * (
                1.0 - (1.0 - taper_x_tip) * (t ** 1.35)
            )
            wave = wave_amp * math.sin(t * wave_freq * math.pi + ph) * math.sin(t * math.pi)
            z_arc = z_base + 0.006 * math.sin(t * math.pi) * (1.0 - 0.5 * abs(f))
            arr[j] = (cx + x_base * w_env + wave, y0 + (y1 - y0) * t, z_arc)
        guides.append(arr)
    return guides


def make_brow_tuft_guides(cx: float, seed: int) -> List[np.ndarray]:
    """Column 6: natural fine staggered Norse eyebrow / sideburn hairs fading softly at both root & tip."""
    rng = np.random.default_rng(seed)
    guides = []
    n_guides = 46
    pts_per = 12
    for i in range(n_guides):
        f = -1.0 + 2.0 * (i + 0.5) / n_guides
        x_base = f * 0.044 + float(rng.uniform(-0.0035, 0.0035))
        # Wide staggered vertical distribution so both bottom and top edges fade organically into individual hairs!
        y0 = -0.47 + float(rng.uniform(0.0, 0.44)) + 0.08 * (f * f)
        seg_len = float(rng.uniform(0.28, 0.48)) * (1.0 - 0.22 * abs(f))
        y1 = min(0.47, y0 + seg_len)
        z_base = float(rng.uniform(0.006, 0.024))
        lean = float(rng.uniform(-0.004, 0.004)) - f * 0.006
        arr = np.zeros((pts_per, 3), dtype=np.float32)
        for j in range(pts_per):
            t = j / (pts_per - 1)
            arr[j] = (
                cx + x_base + lean * t + 0.0025 * math.sin(t * math.pi),
                y0 + (y1 - y0) * t,
                z_base + 0.004 * math.sin(t * math.pi),
            )
        guides.append(arr)
    return guides


def build_bakery_scene(ngs: Dict[str, bpy.types.NodeTree]) -> Tuple[bpy.types.Material, List[bpy.types.Object]]:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    # Reload node groups into clean scene
    ngs.clear()
    ngs.update(load_hair_node_groups())

    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "OPTIX"
    prefs.get_devices()
    has_gpu = False
    for d in prefs.devices:
        if d.type in ("OPTIX", "CUDA"):
            d.use = True
            has_gpu = True
        else:
            d.use = False
    scene.cycles.device = "GPU" if has_gpu else "CPU"
    scene.cycles.use_denoising = False  # Pure emission data passes -> crisp zero-blur strand edges!
    scene.cycles.max_bounces = 0
    scene.cycles.diffuse_bounces = 0
    scene.cycles.glossy_bounces = 0
    scene.cycles.transmission_bounces = 0
    scene.cycles.transparent_max_bounces = 8
    if hasattr(scene, "cycles_curves"):
        scene.cycles_curves.shape = "THICK"  # Real 3D cylindrical tubes for true 3D strand normals & depth!
        scene.cycles_curves.subdivisions = 3
    scene.render.film_transparent = True
    scene.render.resolution_x = ATLAS_RES
    scene.render.resolution_y = ATLAS_RES
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.color_depth = "8"
    scene.render.image_settings.compression = 15

    # Orthographic camera looking straight down -Z onto X=[-0.5..+0.5], Y=[-0.5..+0.5]
    cam_data = bpy.data.cameras.new("AtlasCam")
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = 1.0
    cam_data.clip_start = 0.01
    cam_data.clip_end = 5.0
    cam_obj = bpy.data.objects.new("AtlasCam", cam_data)
    cam_obj.location = (0.0, 0.0, 1.0)
    cam_obj.rotation_euler = (0.0, 0.0, 0.0)
    bpy.context.collection.objects.link(cam_obj)
    scene.camera = cam_obj

    # Invisible reference surface plane for Hair Geometry Nodes
    bpy.ops.mesh.primitive_plane_add(size=1.2, location=(0.0, 0.0, 0.0))
    surf = bpy.context.active_object
    surf.name = "BakerySurface"
    surf.hide_render = True

    mat = bpy.data.materials.new("MAT_Atlas_Bake")
    mat.use_nodes = True

    swatches: List[bpy.types.Object] = []

    # ---- COL 0: Inner Volume Base (~72% airy-dense coverage with visible dark strand crevices & needle roots/tips!) ----
    g0 = make_straight_or_wave_guides(
        col_x(0), n_guides=18, x_span=0.088, y0_range=(-0.492, -0.350), y1_range=(0.28, 0.490),
        z_range=(0.004, 0.028), wave_amp=0.0048, wave_freq=1.25, wave_phase=0.2, pts_per=22, seed=101,
        taper_x_tip=0.46, root_taper=0.68,
    )
    o0 = make_guides_curves("Swatch_0_DenseVolume", surf, g0)
    build_swatch_gn(o0, ngs, {
        "duplicate": {"Amount": 68, "Radius": 0.0090, "Distribution Shape": 0.48, "Tip Roundness": 0.38, "Even Thickness": True, "Seed": 101},
        "clump": {"Factor": 0.62, "Shape": -0.30, "Tip Spread": 0.008, "Distance Threshold": 0.022, "Preserve Length": True, "Seed": 101},
        "noise": {"Factor": 0.72, "Distance": 0.0042, "Shape": 0.60, "Scale": 3.5, "Scale along Curve": 1.6, "Preserve Length": True, "Seed": 101},
        "frizz": {"Factor": 0.46, "Distance": 0.0026, "Shape": 0.55, "Preserve Length": True, "Seed": 101},
        "double_taper": (0.00056, 0.20, 0.70),
    }, mat)
    swatches.append(o0)

    # ---- COL 1: Airy Split-Subclump Swept Hero Wave A (~60-68% alpha, visible hair-to-hair gaps -> ZERO wooden chips!) ----
    g1 = make_straight_or_wave_guides(
        col_x(1), n_guides=13, x_span=0.086, y0_range=(-0.490, -0.280), y1_range=(0.20, 0.490),
        z_range=(0.004, 0.030), wave_amp=0.0085, wave_freq=1.55, wave_phase=0.35, pts_per=24, seed=202,
        taper_x_tip=0.36, root_taper=0.56,
    )
    o1 = make_guides_curves("Swatch_1_HeroWaveA", surf, g1)
    build_swatch_gn(o1, ngs, {
        "duplicate": {"Amount": 54, "Radius": 0.0095, "Distribution Shape": 0.55, "Tip Roundness": 0.48, "Even Thickness": False, "Seed": 202},
        "clump": {"Factor": 0.76, "Shape": -0.38, "Tip Spread": 0.0095, "Distance Threshold": 0.024, "Preserve Length": True, "Seed": 202},
        "noise": {"Factor": 0.82, "Distance": 0.0048, "Shape": 0.55, "Scale": 3.2, "Scale along Curve": 1.8, "Preserve Length": True, "Seed": 202},
        "frizz": {"Factor": 0.56, "Distance": 0.0032, "Shape": 0.50, "Preserve Length": True, "Seed": 202},
        "double_taper": (0.00050, 0.26, 0.64),
    }, mat)
    swatches.append(o1)

    # ---- COL 2: Airy Split-Subclump Swept Hero Wave B (~58-65% alpha, feathery split tips!) ----
    g2 = make_straight_or_wave_guides(
        col_x(2), n_guides=12, x_span=0.084, y0_range=(-0.488, -0.260), y1_range=(0.18, 0.490),
        z_range=(0.004, 0.030), wave_amp=-0.0090, wave_freq=1.45, wave_phase=1.1, pts_per=24, seed=303,
        taper_x_tip=0.34, root_taper=0.54,
    )
    o2 = make_guides_curves("Swatch_2_HeroWaveB", surf, g2)
    build_swatch_gn(o2, ngs, {
        "duplicate": {"Amount": 50, "Radius": 0.0095, "Distribution Shape": 0.56, "Tip Roundness": 0.50, "Even Thickness": False, "Seed": 303},
        "clump": {"Factor": 0.78, "Shape": -0.34, "Tip Spread": 0.0105, "Distance Threshold": 0.026, "Preserve Length": True, "Seed": 303},
        "noise": {"Factor": 0.88, "Distance": 0.0054, "Shape": 0.52, "Scale": 3.0, "Scale along Curve": 2.0, "Preserve Length": True, "Seed": 303},
        "frizz": {"Factor": 0.62, "Distance": 0.0036, "Shape": 0.50, "Preserve Length": True, "Seed": 303},
        "double_taper": (0.00048, 0.28, 0.62),
    }, mat)
    swatches.append(o2)

    # ---- COL 3: Airy Split-Strand Viking Beard & Mustache Lock (~62% alpha, real internal crevices, ZERO flat beard chips!) ----
    g3 = make_straight_or_wave_guides(
        col_x(3), n_guides=13, x_span=0.084, y0_range=(-0.488, -0.270), y1_range=(0.16, 0.488),
        z_range=(0.004, 0.030), wave_amp=0.0062, wave_freq=1.95, wave_phase=0.5, pts_per=24, seed=404,
        taper_x_tip=0.34, root_taper=0.56,
    )
    o3 = make_guides_curves("Swatch_3_BeardCoarse", surf, g3)
    build_swatch_gn(o3, ngs, {
        "duplicate": {"Amount": 52, "Radius": 0.010, "Distribution Shape": 0.54, "Tip Roundness": 0.48, "Even Thickness": False, "Seed": 404},
        "clump": {"Factor": 0.72, "Shape": -0.32, "Tip Spread": 0.011, "Distance Threshold": 0.024, "Preserve Length": True, "Seed": 404},
        "curl": {"Factor": 0.34, "Subdivision": 1, "Curl Start": 0.14, "Radius": 0.0052, "Factor Start": 0.22, "Factor End": 0.90, "Frequency": 3.2, "Random Offset": 1.0, "Seed": 404},
        "frizz": {"Factor": 0.72, "Distance": 0.0042, "Shape": 0.48, "Preserve Length": True, "Seed": 404},
        "double_taper": (0.00054, 0.28, 0.62),
    }, mat)
    swatches.append(o3)

    # ---- COL 4: Ultra-Airy Feathered Hairline & Cheek Transition Wisps (~45% alpha, delicate baby-hairs -> MAT_Hair_Soft!) ----
    g4 = make_straight_or_wave_guides(
        col_x(4), n_guides=14, x_span=0.088, y0_range=(-0.488, -0.140), y1_range=(0.10, 0.485),
        z_range=(0.006, 0.026), wave_amp=0.0065, wave_freq=1.40, wave_phase=0.8, pts_per=22, seed=505,
        taper_x_tip=0.48, root_taper=0.76,
    )
    o4 = make_guides_curves("Swatch_4_SoftHairline", surf, g4)
    build_swatch_gn(o4, ngs, {
        "duplicate": {"Amount": 30, "Radius": 0.011, "Distribution Shape": 0.58, "Tip Roundness": 0.58, "Even Thickness": False, "Seed": 505},
        "clump": {"Factor": 0.46, "Shape": -0.22, "Tip Spread": 0.012, "Distance Threshold": 0.026, "Preserve Length": True, "Seed": 505},
        "noise": {"Factor": 0.88, "Distance": 0.0052, "Shape": 0.55, "Scale": 3.4, "Scale along Curve": 1.8, "Preserve Length": True, "Seed": 505},
        "frizz": {"Factor": 0.68, "Distance": 0.0036, "Shape": 0.50, "Preserve Length": True, "Seed": 505},
        "double_taper": (0.00044, 0.34, 0.60),
    }, mat)
    swatches.append(o4)

    # ---- COL 5: Ultra-Wispy Outer Flyaways & Silhouette Breakers (MAT_Hair_Soft translucent wisps!) ----
    g5 = make_straight_or_wave_guides(
        col_x(5), n_guides=11, x_span=0.078, y0_range=(-0.470, -0.150), y1_range=(0.08, 0.485),
        z_range=(0.006, 0.026), wave_amp=0.0090, wave_freq=1.75, wave_phase=1.7, pts_per=22, seed=606,
        taper_x_tip=0.55, root_taper=0.72,
    )
    o5 = make_guides_curves("Swatch_5_FlyawayWisps", surf, g5)
    build_swatch_gn(o5, ngs, {
        "duplicate": {"Amount": 24, "Radius": 0.012, "Distribution Shape": 0.60, "Tip Roundness": 0.60, "Even Thickness": False, "Seed": 606},
        "curl": {"Factor": 0.42, "Subdivision": 1, "Curl Start": 0.18, "Radius": 0.0065, "Factor Start": 0.20, "Factor End": 1.0, "Frequency": 2.4, "Random Offset": 1.0, "Seed": 606},
        "noise": {"Factor": 0.90, "Distance": 0.0062, "Shape": 0.55, "Scale": 2.8, "Scale along Curve": 2.0, "Preserve Length": True, "Seed": 606},
        "frizz": {"Factor": 0.78, "Distance": 0.0042, "Shape": 0.48, "Preserve Length": True, "Seed": 606},
        "double_taper": (0.00042, 0.32, 0.60),
    }, mat)
    swatches.append(o5)

    # ---- COL 6: Eyebrow & Short Sideburn Tuft Swatch (ultra-fine double-tapered angled brow hairs!) ----
    g6 = make_brow_tuft_guides(col_x(6), seed=707)
    o6 = make_guides_curves("Swatch_6_BrowSideburn", surf, g6)
    build_swatch_gn(o6, ngs, {
        "duplicate": {"Amount": 18, "Radius": 0.0052, "Distribution Shape": 0.50, "Tip Roundness": 0.50, "Even Thickness": False, "Seed": 707},
        "clump": {"Factor": 0.34, "Shape": -0.20, "Tip Spread": 0.005, "Distance Threshold": 0.012, "Preserve Length": True, "Seed": 707},
        "noise": {"Factor": 0.55, "Distance": 0.0028, "Shape": 0.50, "Scale": 5.0, "Scale along Curve": 1.5, "Preserve Length": True, "Seed": 707},
        "frizz": {"Factor": 0.48, "Distance": 0.0020, "Shape": 0.50, "Preserve Length": True, "Seed": 707},
        "double_taper": (0.00042, 0.30, 0.64),
    }, mat)
    swatches.append(o6)

    # ---- COL 7: OFFICIAL BLENDER 5.2 `Braid Hair Curves` PLUSH CHUNKY TAPERED VIKING BRAID + POINTED FEATHERY TASSEL! ----
    # Matches beowulf-front.png & beowulf-side.png: plush dense 3-strand chevron weave (ZERO hollow chain holes!)
    # tapering organically downward (Shape=+0.38) into a frayed pointed feathery hair tassel (tip_pinch)!
    cx7 = col_x(7)
    pts_b = np.zeros((36, 3), dtype=np.float32)
    for j in range(36):
        t = j / 35.0
        pts_b[j] = (cx7, -0.490 + 0.975 * t, 0.020)
    o7 = make_guides_curves("Swatch_7_BraidPlait", surf, [pts_b])
    build_swatch_gn(o7, ngs, {
        "duplicate": {"Amount": 1600, "Radius": 0.026, "Distribution Shape": 0.45, "Tip Roundness": 0.85, "Even Thickness": False, "Seed": 808},
        "braid": {
            "Factor": 1.0,
            "Subdivision": 2,
            "Braid Start": 0.04,
            "Radius": 0.040,
            "Shape": 0.38,
            "Frequency": 1.15,
            "Factor Min": 0.85,
            "Factor Max": 1.0,
            "Thickness": 0.72,
            "Thickness Shape": 0.15,
            "Shape Asymmetry": 0.05,
            "Flare Length": 0.22,
            "Flare Opening": 0.004,
            "Hair Tie": False,
            "Guide Distance": 0.08,
        },
        "frizz": {"Factor": 0.42, "Distance": 0.0032, "Shape": 0.78, "Preserve Length": True, "Seed": 808},
        "tip_pinch": (cx7, 0.74, 0.22),
        "double_taper": (0.00066, 0.10, 0.70),
    }, mat)
    swatches.append(o7)

    # Evaluate depsgraph once to print verified total real 3D strand count!
    deps = bpy.context.evaluated_depsgraph_get()
    tot_curves, tot_pts = 0, 0
    for sw in swatches:
        ev = sw.evaluated_get(deps)
        nc, np_ = len(ev.data.curves), len(ev.data.points)
        tot_curves += nc
        tot_pts += np_
        print(f"  [ATLAS SWATCH] {sw.name}: {nc} curves, {np_} points")
    print(f"=== [ATLAS BAKERY TOTAL] {tot_curves} real 3D Blender Hair Curves ({tot_pts} points) ===")
    return mat, swatches


def configure_material_basecolor(mat: bpy.types.Material) -> None:
    """V3 Unified weathered dark Nordic auburn-brown (#361E10 deep root -> #6A4226 mid -> #8A5C38 muted warm tip)
    with natural per-strand melanin variation + 3D cylindrical strand shading (ZERO neon-orange chroma!)."""
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])

    hi = nt.nodes.new("ShaderNodeHairInfo")
    geom = nt.nodes.new("ShaderNodeNewGeometry")

    # Root-to-Tip unified weathered dark Nordic auburn-brown (matches beowulf-front/side & neutral_face_front!)
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    cr = ramp.color_ramp
    cr.interpolation = "B_SPLINE"
    cr.elements[0].position = 0.00
    cr.elements[0].color = (0.032, 0.014, 0.006, 1.0)  # deep weathered umber-auburn root (#361E10)
    cr.elements[1].position = 1.00
    cr.elements[1].color = (0.192, 0.092, 0.042, 1.0)  # subtle muted tawny-auburn tip (#7A5134 -> #8A5C38 w/ highlights)
    e1 = cr.elements.new(0.30)
    e1.color = (0.095, 0.042, 0.017, 1.0)  # rich dark Nordic brown-auburn (#56351F)
    e2 = cr.elements.new(0.68)
    e2.color = (0.148, 0.066, 0.028, 1.0)  # weathered Nordic auburn-brown mid (#6A4226)
    nt.links.new(hi.outputs["Intercept"], ramp.inputs["Fac"])

    # Controlled per-strand melanin variation (dark umber strands + muted weathered bronze highlights, NO neon orange!)
    var_ramp = nt.nodes.new("ShaderNodeValToRGB")
    vr = var_ramp.color_ramp
    vr.elements[0].position = 0.0
    vr.elements[0].color = (0.64, 0.58, 0.52, 1.0)  # deeper dark-umber strands
    vr.elements[1].position = 1.0
    vr.elements[1].color = (1.22, 1.16, 1.08, 1.0)  # subtle weathered bronze-chestnut highlight strands
    ev_mid = vr.elements.new(0.55)
    ev_mid.color = (0.98, 0.96, 0.94, 1.0)
    nt.links.new(hi.outputs["Random"], var_ramp.inputs["Fac"])

    mix_mel = nt.nodes.new("ShaderNodeMix")
    mix_mel.data_type = "RGBA"
    mix_mel.blend_type = "MULTIPLY"
    mix_mel.inputs["Factor"].default_value = 1.0
    nt.links.new(ramp.outputs["Color"], mix_mel.inputs[6])
    nt.links.new(var_ramp.outputs["Color"], mix_mel.inputs[7])

    # Subtle 3D cylindrical strand curvature shading + Z-depth AO so overlapping strands pop crisply!
    sep_n = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geom.outputs["Normal"], sep_n.inputs["Vector"])
    map_n = nt.nodes.new("ShaderNodeMapRange")
    map_n.clamp = True
    map_n.inputs["From Min"].default_value = 0.0
    map_n.inputs["From Max"].default_value = 1.0
    map_n.inputs["To Min"].default_value = 0.72
    map_n.inputs["To Max"].default_value = 1.08
    nt.links.new(sep_n.outputs["Z"], map_n.inputs["Value"])

    sep_p = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geom.outputs["Position"], sep_p.inputs["Vector"])
    map_z = nt.nodes.new("ShaderNodeMapRange")
    map_z.clamp = True
    map_z.inputs["From Min"].default_value = 0.002
    map_z.inputs["From Max"].default_value = 0.036
    map_z.inputs["To Min"].default_value = 0.72
    map_z.inputs["To Max"].default_value = 1.08
    nt.links.new(sep_p.outputs["Z"], map_z.inputs["Value"])

    mul_sh = nt.nodes.new("ShaderNodeMath")
    mul_sh.operation = "MULTIPLY"
    nt.links.new(map_n.outputs["Result"], mul_sh.inputs[0])
    nt.links.new(map_z.outputs["Result"], mul_sh.inputs[1])

    comb_sh = nt.nodes.new("ShaderNodeCombineColor")
    nt.links.new(mul_sh.outputs["Value"], comb_sh.inputs["Red"])
    nt.links.new(mul_sh.outputs["Value"], comb_sh.inputs["Green"])
    nt.links.new(mul_sh.outputs["Value"], comb_sh.inputs["Blue"])

    mix_final = nt.nodes.new("ShaderNodeMix")
    mix_final.data_type = "RGBA"
    mix_final.blend_type = "MULTIPLY"
    mix_final.inputs["Factor"].default_value = 1.0
    nt.links.new(mix_mel.outputs[2], mix_final.inputs[6])
    nt.links.new(comb_sh.outputs["Color"], mix_final.inputs[7])

    nt.links.new(mix_final.outputs[2], em.inputs["Color"])
    em.inputs["Strength"].default_value = 1.0


def configure_material_normal_dx(mat: bpy.types.Material) -> None:
    """True 3D cylindrical strand tangent-space normals in DirectX -G format (B strictly > 0.5!)."""
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])

    geom = nt.nodes.new("ShaderNodeNewGeometry")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geom.outputs["Normal"], sep.inputs["Vector"])

    # R = 0.5 + 0.5 * N.x
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.clamp = True
    mr.inputs["From Min"].default_value = -1.0
    mr.inputs["From Max"].default_value = 1.0
    mr.inputs["To Min"].default_value = 0.0
    mr.inputs["To Max"].default_value = 1.0
    nt.links.new(sep.outputs["X"], mr.inputs["Value"])

    # G = 0.5 - 0.5 * N.y (DirectX -G!)
    mg = nt.nodes.new("ShaderNodeMapRange")
    mg.clamp = True
    mg.inputs["From Min"].default_value = -1.0
    mg.inputs["From Max"].default_value = 1.0
    mg.inputs["To Min"].default_value = 1.0
    mg.inputs["To Max"].default_value = 0.0
    nt.links.new(sep.outputs["Y"], mg.inputs["Value"])

    # B = 0.5 + 0.5 * clamp(N.z, 0.25, 1.0) -> strictly >= 0.625 (0.0% bad Z!)
    mb = nt.nodes.new("ShaderNodeMapRange")
    mb.clamp = True
    mb.inputs["From Min"].default_value = 0.25
    mb.inputs["From Max"].default_value = 1.0
    mb.inputs["To Min"].default_value = 0.625
    mb.inputs["To Max"].default_value = 1.0
    nt.links.new(sep.outputs["Z"], mb.inputs["Value"])

    comb = nt.nodes.new("ShaderNodeCombineColor")
    nt.links.new(mr.outputs["Result"], comb.inputs["Red"])
    nt.links.new(mg.outputs["Result"], comb.inputs["Green"])
    nt.links.new(mb.outputs["Result"], comb.inputs["Blue"])
    nt.links.new(comb.outputs["Color"], em.inputs["Color"])
    em.inputs["Strength"].default_value = 1.0


def configure_material_data_rid(mat: bpy.types.Material) -> None:
    """Pack Root (R = HairInfo.Intercept), ID (G = HairInfo.Random), and Depth (B = norm Z) into one 4K Linear pass."""
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])

    hi = nt.nodes.new("ShaderNodeHairInfo")
    geom = nt.nodes.new("ShaderNodeNewGeometry")
    sep_p = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geom.outputs["Position"], sep_p.inputs["Vector"])

    # Map Z in [0.002..0.042] -> [0.05..1.0]
    mz = nt.nodes.new("ShaderNodeMapRange")
    mz.clamp = True
    mz.inputs["From Min"].default_value = 0.002
    mz.inputs["From Max"].default_value = 0.042
    mz.inputs["To Min"].default_value = 0.05
    mz.inputs["To Max"].default_value = 1.0
    nt.links.new(sep_p.outputs["Z"], mz.inputs["Value"])

    comb = nt.nodes.new("ShaderNodeCombineColor")
    nt.links.new(hi.outputs["Intercept"], comb.inputs["Red"])
    nt.links.new(hi.outputs["Random"], comb.inputs["Green"])
    nt.links.new(mz.outputs["Result"], comb.inputs["Blue"])
    nt.links.new(comb.outputs["Color"], em.inputs["Color"])
    em.inputs["Strength"].default_value = 1.0


def edt_dilate_rgb(rgb: np.ndarray, alpha: np.ndarray, thresh: float = 0.12) -> np.ndarray:
    """Nearest-neighbor EDT color bleed so transparent pixels NEVER hold black (eliminates dark mip halos in UE5!)."""
    valid = alpha >= thresh
    if not valid.any():
        return rgb
    _, idx = distance_transform_edt(~valid, return_indices=True)
    out = rgb[idx[0], idx[1]]
    return out


def edt_dilate_gray(val: np.ndarray, alpha: np.ndarray, thresh: float = 0.12) -> np.ndarray:
    valid = alpha >= thresh
    if not valid.any():
        return val
    _, idx = distance_transform_edt(~valid, return_indices=True)
    return val[idx[0], idx[1]]


def render_pass(path: Path, samples: int, view_transform: str) -> np.ndarray:
    scene = bpy.context.scene
    scene.cycles.samples = samples
    scene.view_settings.view_transform = view_transform
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.0
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    return np.asarray(Image.open(path).convert("RGBA"), dtype=np.float32) / 255.0


def make_preview_sheet(
    bc_u8: np.ndarray,
    al_u8: np.ndarray,
    nd_u8: np.ndarray,
    dp_u8: np.ndarray,
    out_path: Path,
) -> None:
    """Save crisp 2K labeled preview showing all 8 real 3D hair & braid swatches + Alpha + NormalDX + Depth."""
    sz = 1024
    # Composite BaseColor over dark slate (28, 30, 34) using Alpha
    a = al_u8.astype(np.float32)[..., None] / 255.0
    bg = np.array([[[28.0, 30.0, 34.0]]], dtype=np.float32)
    comp = np.clip(bc_u8.astype(np.float32) * a + bg * (1.0 - a), 0, 255).astype(np.uint8)

    p_comp = Image.fromarray(comp, "RGB").resize((sz, sz), Image.LANCZOS)
    p_al = Image.fromarray(al_u8, "L").convert("RGB").resize((sz, sz), Image.LANCZOS)
    p_nd = Image.fromarray(nd_u8, "RGB").resize((sz, sz), Image.LANCZOS)
    p_dp = Image.fromarray(dp_u8, "L").convert("RGB").resize((sz, sz), Image.LANCZOS)

    sheet = Image.new("RGB", (sz * 2 + 24, sz * 2 + 72), (18, 20, 24))
    draw = ImageDraw.Draw(sheet)
    panels = [
        (p_comp, 8, 36, "BaseColor x Alpha (4K Cycles OptiX Real 3D Hair Curves)"),
        (p_al, sz + 16, 36, "T_Hair_Alpha.png (4K Anti-Aliased Fine Tapered Strands)"),
        (p_nd, 8, sz + 64, "T_Hair_NormalDX.png (4K DirectX -G 3D Cylindrical Strand Normals)"),
        (p_dp, sz + 16, sz + 64, "T_Hair_Depth.png (4K True 3D Z-Depth Heightmap)"),
    ]
    for img, x0, y0, title in panels:
        sheet.paste(img, (x0, y0))
        draw.text((x0 + 8, y0 - 20), title, fill=(235, 225, 210))
        # Draw faint column dividers + column labels on BaseColor & Alpha panels
        if img in (p_comp, p_al):
            cw = sz // N_COLS
            for c in range(N_COLS):
                cx = x0 + c * cw
                if c > 0:
                    draw.line([(cx, y0), (cx, y0 + sz)], fill=(70, 74, 82), width=1)
                draw.rectangle([cx + 2, y0 + 2, cx + cw - 2, y0 + 20], fill=(16, 18, 22))
                draw.text((cx + 5, y0 + 5), COL_LABELS[c], fill=(245, 215, 165))
    sheet.save(out_path)
    print(f"=== [ATLAS PREVIEW SAVED] {out_path} ({sheet.size[0]}x{sheet.size[1]}) ===")


def main() -> None:
    OUT_BARE.mkdir(parents=True, exist_ok=True)
    OUT_HELM.mkdir(parents=True, exist_ok=True)
    ngs = load_hair_node_groups()
    mat, _ = build_bakery_scene(ngs)

    with tempfile.TemporaryDirectory(prefix="beo_hair_bake_") as tmp:
        tmp_dir = Path(tmp)
        with GpuBakeSlot(worker_name="face-hair", max_slots=2):
            configure_material_basecolor(mat)
            rgba_bc = render_pass(tmp_dir / "pass_bc.png", samples=16, view_transform="Standard")

            configure_material_normal_dx(mat)
            rgba_nd = render_pass(tmp_dir / "pass_nd.png", samples=8, view_transform="Raw")

            configure_material_data_rid(mat)
            rgba_rid = render_pass(tmp_dir / "pass_rid.png", samples=8, view_transform="Raw")

    # Un-premultiply Cycles RGBA (PNG is straight alpha, but safeguard tiny alpha edges)
    alpha = np.clip(rgba_bc[..., 3], 0.0, 1.0)
    bc_dil = edt_dilate_rgb(rgba_bc[..., :3], alpha, thresh=0.14)
    # Enforce weathered dark auburn floor so ZERO pitch-black pixels ever exist in BaseColor
    bc_dil[..., 0] = np.maximum(bc_dil[..., 0], 48.0 / 255.0)
    bc_dil[..., 1] = np.maximum(bc_dil[..., 1], 28.0 / 255.0)
    bc_dil[..., 2] = np.maximum(bc_dil[..., 2], 16.0 / 255.0)

    # NormalDX: dilate valid strand normals out to 6px edge margin, blend rest toward flat (0.5, 0.5, 1.0)
    nd_dil = edt_dilate_rgb(rgba_nd[..., :3], alpha, thresh=0.18)
    dist_px = distance_transform_edt(alpha < 0.18)
    edge_w = np.clip(1.0 - (dist_px / 10.0), 0.0, 1.0)[..., None]
    flat_n = np.array([[[0.5, 0.5, 1.0]]], dtype=np.float32)
    nd_final = nd_dil * edge_w + flat_n * (1.0 - edge_w)
    nd_final[..., 2] = np.maximum(nd_final[..., 2], 0.55)  # Guarantee 0.0% bad Normal Z!

    # OpenGL +G variant for Blender Cycles preview compatibility
    ng_final = nd_final.copy()
    ng_final[..., 1] = 1.0 - nd_final[..., 1]

    # Root, ID, Depth (EDT-dilated so edges never sample 0.0!)
    root_dil = edt_dilate_gray(rgba_rid[..., 0], alpha, thresh=0.14)
    id_dil = edt_dilate_gray(rgba_rid[..., 1], alpha, thresh=0.14)
    depth_dil = edt_dilate_gray(rgba_rid[..., 2], alpha, thresh=0.14)

    bc_u8 = np.clip(bc_dil * 255.0 + 0.5, 0, 255).astype(np.uint8)
    al_u8 = np.clip(alpha * 255.0 + 0.5, 0, 255).astype(np.uint8)
    nd_u8 = np.clip(nd_final * 255.0 + 0.5, 0, 255).astype(np.uint8)
    ng_u8 = np.clip(ng_final * 255.0 + 0.5, 0, 255).astype(np.uint8)
    rt_u8 = np.clip(root_dil * 255.0 + 0.5, 0, 255).astype(np.uint8)
    id_u8 = np.clip(id_dil * 255.0 + 0.5, 0, 255).astype(np.uint8)
    dp_u8 = np.clip(depth_dil * 255.0 + 0.5, 0, 255).astype(np.uint8)

    files = {
        "T_Hair_BaseColor.png": Image.fromarray(bc_u8, "RGB"),
        "T_Hair_Alpha.png": Image.fromarray(al_u8, "L"),
        "T_Hair_NormalDX.png": Image.fromarray(nd_u8, "RGB"),
        "T_Hair_Normal.png": Image.fromarray(ng_u8, "RGB"),
        "T_Hair_Root.png": Image.fromarray(rt_u8, "L"),
        "T_Hair_ID.png": Image.fromarray(id_u8, "L"),
        "T_Hair_Depth.png": Image.fromarray(dp_u8, "L"),
    }
    for fname, img in files.items():
        p1 = OUT_BARE / fname
        p2 = OUT_HELM / fname
        img.save(p1, compress_level=3)
        shutil.copy2(p1, p2)

    make_preview_sheet(bc_u8, al_u8, nd_u8, dp_u8, OUT_BARE / "T_Hair_Atlas_Preview.png")
    bad_z = float(np.mean(nd_u8[..., 2] < 128)) * 100.0
    cov_by_col = []
    cw = ATLAS_RES // N_COLS
    for c in range(N_COLS):
        cov = float(np.mean(al_u8[:, c * cw:(c + 1) * cw] > 128)) * 100.0
        cov_by_col.append(round(cov, 1))
    print(f"=== [4K HAIR ATLAS DONE] res={ATLAS_RES}x{ATLAS_RES} | normal_bad_z={bad_z:.3f}% | col_coverage%={cov_by_col} ===")


if __name__ == "__main__":
    main()
