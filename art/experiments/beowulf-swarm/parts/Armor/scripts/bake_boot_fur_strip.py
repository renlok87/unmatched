"""Bake a REAL 2K Cycles OptiX Shaggy Bear-Fur Tuft Strip from official Blender 5.2 Hair Geometry Nodes.

Uses official Blender 5.2 asset library:
  C:\\Program Files\\Blender Foundation\\Blender 5.2\\5.2\\datafiles\\assets\\nodes\\procedural_hair_node_assets.blend
Node groups chained:
  Clump Hair Curves -> Hair Curves Noise -> Frizz Hair Curves -> Set Hair Curve Profile

Outputs into parts/Armor/export/textures/:
  T_BootFur_BaseColor.png  (2048x2048 sRGB, rich bear brown #6E5236 w/ dark roots & warm tawny tips, dilated!)
  T_BootFur_Alpha.png      (2048x2048 L, crisp individual tapered fur strands w/ see-through tip gaps)
  T_BootFur_NormalGL.png   (2048x2048 Non-Color, true 3D cylindrical strand tangent-space normal)
  T_BootFur_NormalDX.png   (2048x2048 Non-Color, DirectX -G for UE 5.9)
  T_BootFur_AO.png         (2048x2048 L, strand depth/root self-shadowing)
  T_BootFur_Roughness.png  (2048x2048 L, dry matte bear fur 0.76..0.94)
"""
from __future__ import annotations

import math
import sys
import time
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

SCRIPTS = Path(__file__).resolve().parent
PART = SCRIPTS.parent
REPO = PART.parents[4]
sys.path.insert(0, str(REPO / "tools/art/modular-swarm"))
from core.env_bootstrap import bootstrap  # noqa: E402
bootstrap()
from PIL import Image  # noqa: E402
from core.gpu_lock import GpuBakeSlot  # noqa: E402

HAIR_LIB = Path(r"C:\Program Files\Blender Foundation\Blender 5.2\5.2\datafiles\assets\nodes\procedural_hair_node_assets.blend")
OUT_DIR = PART / "export/textures"
WORK_DIR = PART / "work"
OUT_DIR.mkdir(parents=True, exist_ok=True)
WORK_DIR.mkdir(parents=True, exist_ok=True)

RES = 2048


def build_hair_scene() -> tuple[bpy.types.Object, bpy.types.Object]:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene

    # Import official Blender 5.2 procedural hair node groups
    want_groups = [
        "Clump Hair Curves",
        "Hair Curves Noise",
        "Frizz Hair Curves",
        "Set Hair Curve Profile",
    ]
    with bpy.data.libraries.load(str(HAIR_LIB), link=False) as (df, dt):
        dt.node_groups = [n for n in want_groups if n in df.node_groups]
    loaded = {ng.name: ng for ng in dt.node_groups if ng is not None}
    print("INFO loaded official Blender 5.2 hair node groups:", sorted(loaded.keys()), flush=True)
    assert len(loaded) == len(want_groups), f"Missing hair node groups: {set(want_groups) - set(loaded)}"

    # Thin invisible emitter strip along the top edge (y = +0.49) for Clump/Surface metadata
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0.0, 0.48, -0.02))
    emitter = bpy.context.active_object
    emitter.name = "Fur_Emitter"
    emitter.scale = (1.0, 0.04, 1.0)
    bpy.ops.object.transform_apply(scale=True)
    emitter.hide_render = True

    # Generate 2,200 real 3D bear-fur hair curves arranged in 4 distinct shaggy overlapping lock clumps across X in [-0.49, +0.49]
    # Root at Y = +0.49 (V=1.0 in texture), hanging down toward Y = -0.47 (V=0.0 wispy tapered tips!)
    rng = np.random.default_rng(2026)
    n_clumps = 4
    n_curves = 2200
    pts_per_curve = 14

    c_data = bpy.data.hair_curves.new("BootFur_Curves")
    c_data.add_curves([pts_per_curve] * n_curves)
    c_obj = bpy.data.objects.new("BootFur_Curves", c_data)
    sc.collection.objects.link(c_obj)
    try:
        c_data.surface = emitter
    except Exception:
        pass

    # Compute exact 3D curve coordinates in numpy (~10ms!)
    pos = np.zeros((n_curves, pts_per_curve, 3), dtype=np.float32)
    rad = np.zeros((n_curves, pts_per_curve), dtype=np.float32)
    ts = np.linspace(0.0, 1.0, pts_per_curve, dtype=np.float32)  # 0=root, 1=tip

    # 4 distinct shaggy fur tuft centers across [-0.5, +0.5] so each boot fur card shows rich multi-clump silhouette
    clump_centers = np.linspace(-0.375, 0.375, n_clumps, dtype=np.float32)
    for i in range(n_curves):
        ci = i % n_clumps
        # 80% clustered into shaggy clumps, 20% bridging guard hairs across the full top root strip
        if rng.random() < 0.82:
            # Gaussian spread inside clump so roots pack dense and tips taper into shaggy triangular lock tips
            dx0 = float(rng.normal(0.0, 0.068))
            x0 = float(np.clip(clump_centers[ci] + dx0, -0.485, 0.485))
            # Center hairs of each clump are longest; outer hairs taper shorter for natural shaggy silhouette!
            edge_k = min(1.0, abs(dx0) / 0.125)
            length = float(rng.uniform(0.76, 0.94) * (1.0 - 0.36 * (edge_k ** 1.25)))
            # Gentle convergence toward clump tip + organic wave
            tip_pull = -dx0 * float(rng.uniform(0.42, 0.72))
        else:
            # Full-width dense root underfur + stray outer guard wisps
            x0 = float(rng.uniform(-0.488, 0.488))
            length = float(rng.uniform(0.38, 0.72))
            tip_pull = float(rng.uniform(-0.04, 0.04))

        y0 = 0.495 - float(rng.uniform(0.0, 0.025))
        z0 = float(rng.uniform(-0.014, 0.014))
        wave_amp = float(rng.uniform(0.005, 0.016))
        wave_ph = float(rng.uniform(0.0, 2.0 * math.pi))
        wave_freq = float(rng.uniform(1.6, 3.2))
        arch_z = float(rng.uniform(0.004, 0.018))

        xs = x0 + tip_pull * (ts ** 1.35) + wave_amp * np.sin(ts * math.pi * wave_freq + wave_ph) * (ts ** 0.8)
        ys = y0 - length * ts
        zs = z0 + arch_z * np.sin(ts * math.pi)
        pos[i, :, 0] = xs
        pos[i, :, 1] = ys
        pos[i, :, 2] = zs
        # Fine tapered bear fur strand profile (thick coarse guard hairs + fine underfur)
        r_base = float(rng.uniform(0.0018, 0.0036))
        rad[i, :] = r_base * np.power(np.clip(1.0 - ts * 0.96, 0.02, 1.0), 0.75)

    c_data.attributes["position"].data.foreach_set("vector", pos.reshape(-1))
    if "radius" not in c_data.attributes:
        c_data.attributes.new("radius", "FLOAT", "POINT")
    c_data.attributes["radius"].data.foreach_set("value", rad.reshape(-1))

    # Build Geometry Nodes modifier chaining official Blender 5.2 Hair Asset Library nodes!
    ng = bpy.data.node_groups.new("GN_BootFur_Official", "GeometryNodeTree")
    ng.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    n_in = ng.nodes.new("NodeGroupInput")
    n_out = ng.nodes.new("NodeGroupOutput")

    n_clump = ng.nodes.new("GeometryNodeGroup")
    n_clump.node_tree = loaded["Clump Hair Curves"]
    n_clump.inputs["Factor"].default_value = 0.42
    n_clump.inputs["Shape"].default_value = 0.25
    n_clump.inputs["Tip Spread"].default_value = 0.16
    n_clump.inputs["Guide Distance"].default_value = 0.065
    n_clump.inputs["Preserve Length"].default_value = True

    n_noise = ng.nodes.new("GeometryNodeGroup")
    n_noise.node_tree = loaded["Hair Curves Noise"]
    n_noise.inputs["Factor"].default_value = 0.55
    n_noise.inputs["Distance"].default_value = 0.012
    n_noise.inputs["Shape"].default_value = 0.40
    n_noise.inputs["Scale"].default_value = 7.5
    n_noise.inputs["Preserve Length"].default_value = True

    n_frizz = ng.nodes.new("GeometryNodeGroup")
    n_frizz.node_tree = loaded["Frizz Hair Curves"]
    n_frizz.inputs["Factor"].default_value = 0.48
    n_frizz.inputs["Distance"].default_value = 0.0085
    n_frizz.inputs["Shape"].default_value = 0.45
    n_frizz.inputs["Preserve Length"].default_value = True

    n_prof = ng.nodes.new("GeometryNodeGroup")
    n_prof.node_tree = loaded["Set Hair Curve Profile"]
    n_prof.inputs["Replace Radius"].default_value = True
    n_prof.inputs["Radius"].default_value = 0.0030
    n_prof.inputs["Shape"].default_value = 0.45
    n_prof.inputs["Factor Min"].default_value = 0.04
    n_prof.inputs["Factor Max"].default_value = 1.0

    ng.links.new(n_in.outputs["Geometry"], n_clump.inputs["Geometry"])
    ng.links.new(n_clump.outputs["Geometry"], n_noise.inputs["Geometry"])
    ng.links.new(n_noise.outputs["Geometry"], n_frizz.inputs["Geometry"])
    ng.links.new(n_frizz.outputs["Geometry"], n_prof.inputs["Geometry"])
    ng.links.new(n_prof.outputs["Geometry"], n_out.inputs["Geometry"])

    mod = c_obj.modifiers.new("OfficialHairNodes", "NODES")
    mod.node_group = ng

    # Orthographic camera looking straight down -Z onto [-0.5, +0.5] x [-0.5, +0.5]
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

    # Cycles OptiX setup (Standard view transform for exact linear/sRGB texture output!)
    sc.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    try:
        prefs.compute_device_type = "OPTIX"
        prefs.get_devices()
        for d in prefs.devices:
            d.use = True
        sc.cycles.device = "GPU"
    except Exception as e:  # noqa: BLE001
        print("INFO GPU init fallback:", e)
    sc.cycles.use_denoising = False
    try:
        sc.cycles_curves.shape = "RIBBON"
    except Exception:
        pass
    try:
        sc.render.hair_type = "STRIP"
    except Exception:
        pass
    sc.render.resolution_x = RES
    sc.render.resolution_y = RES
    sc.render.film_transparent = True
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    sc.view_settings.exposure = 0.0
    sc.world = bpy.data.worlds.new("BakeWorld")
    sc.world.use_nodes = True
    sc.world.node_tree.nodes["Background"].inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    sc.world.node_tree.nodes["Background"].inputs["Strength"].default_value = 1.0

    return c_obj, cam


def make_albedo_mat() -> bpy.types.Material:
    """Rich multi-tonal Nordic bear fur (#6E5236 mid, #2A1B0E dark root, #9E7B54 warm tawny tips + per-strand melanin)."""
    m = bpy.data.materials.new("MAT_Bake_FurAlbedo")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])

    hi = nt.nodes.new("ShaderNodeHairInfo")
    # Root-to-tip gradient ramp (rich dark weathered Nordic bear fur: deep espresso root -> #5A3D24 mid -> warm tawny tips)
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.05
    ramp.color_ramp.elements[0].color = (0.012, 0.006, 0.0025, 1.0)
    e1 = ramp.color_ramp.elements.new(0.50)
    e1.color = (0.082, 0.044, 0.019, 1.0)
    ramp.color_ramp.elements[1].position = 0.94
    ramp.color_ramp.elements[1].color = (0.185, 0.108, 0.050, 1.0)
    nt.links.new(hi.outputs["Intercept"], ramp.inputs["Fac"])

    # Per-strand melanin/value breakup from HairInfo.Random
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = 0.0
    mr.inputs["From Max"].default_value = 1.0
    mr.inputs["To Min"].default_value = 0.58
    mr.inputs["To Max"].default_value = 1.42
    nt.links.new(hi.outputs["Random"], mr.inputs["Value"])

    hsv = nt.nodes.new("ShaderNodeHueSaturation")
    hsv.inputs["Saturation"].default_value = 1.02
    nt.links.new(mr.outputs["Result"], hsv.inputs["Value"])
    nt.links.new(ramp.outputs["Color"], hsv.inputs["Color"])
    nt.links.new(hsv.outputs["Color"], em.inputs["Color"])
    return m


def make_normal_mat() -> bpy.types.Material:
    """Encode true 3D cylindrical fur-strand normal in tangent space (R=Nx*0.5+0.5, G=Ny*0.5+0.5, B=Nz*0.5+0.5)."""
    m = bpy.data.materials.new("MAT_Bake_FurNormal")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])

    geo = nt.nodes.new("ShaderNodeNewGeometry")
    # Map (-1..1) -> (0..1)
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
    """Real Cycles Ambient Occlusion + root depth darkening for deep fur layering."""
    m = bpy.data.materials.new("MAT_Bake_FurAO")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])

    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 16
    ao.inputs["Distance"].default_value = 0.06
    hi = nt.nodes.new("ShaderNodeHairInfo")
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = 0.0
    mr.inputs["From Max"].default_value = 0.65
    mr.inputs["To Min"].default_value = 0.35
    mr.inputs["To Max"].default_value = 1.0
    nt.links.new(hi.outputs["Intercept"], mr.inputs["Value"])

    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    nt.links.new(ao.outputs["AO"], mul.inputs[0])
    nt.links.new(mr.outputs["Result"], mul.inputs[1])
    nt.links.new(mul.outputs["Value"], em.inputs["Color"])
    return m


def dilate_rgb(rgb: np.ndarray, alpha: np.ndarray, iters: int = 24) -> np.ndarray:
    """Bleed foreground fur colors into transparent background so mipmaps never get dark halos."""
    out = rgb.copy()
    mask = alpha > 0.12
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
        out[fill] = acc[fill] / cnt[fill, None]
        mask = mask | fill
    return out


def main():
    t0 = time.time()
    c_obj, _ = build_hair_scene()
    sc = bpy.context.scene

    m_bc = make_albedo_mat()
    m_n = make_normal_mat()
    m_ao = make_ao_mat()

    raw_bc = WORK_DIR / "_fur_raw_bc.png"
    raw_n = WORK_DIR / "_fur_raw_n.png"
    raw_ao = WORK_DIR / "_fur_raw_ao.png"

    with GpuBakeSlot(worker_name="armor", max_slots=2):
        # Pass 1: Albedo + Alpha (sRGB)
        c_obj.data.materials.clear()
        c_obj.data.materials.append(m_bc)
        sc.cycles.samples = 16
        sc.render.image_settings.color_depth = "8"
        sc.display_settings.display_device = "sRGB"
        sc.render.filepath = str(raw_bc)
        bpy.ops.render.render(write_still=True)

        # Pass 2: Normal (linear -> save raw linear via view_transform Raw!)
        c_obj.data.materials.clear()
        c_obj.data.materials.append(m_n)
        sc.cycles.samples = 12
        sc.view_settings.view_transform = "Raw"
        sc.render.filepath = str(raw_n)
        bpy.ops.render.render(write_still=True)

        # Pass 3: Real Cycles AO (linear Raw)
        c_obj.data.materials.clear()
        c_obj.data.materials.append(m_ao)
        sc.cycles.samples = 16
        sc.view_settings.view_transform = "Raw"
        sc.render.filepath = str(raw_ao)
        bpy.ops.render.render(write_still=True)

    # Post-process with clean dilation & DX normal conversion
    im_bc = np.asarray(Image.open(raw_bc).convert("RGBA"), dtype=np.float32) / 255.0
    alpha = im_bc[..., 3]
    bc_dil = dilate_rgb(im_bc[..., :3], alpha, iters=28)

    im_n = np.asarray(Image.open(raw_n).convert("RGBA"), dtype=np.float32) / 255.0
    n_dil = dilate_rgb(im_n[..., :3], alpha, iters=28)
    # Neutral flat normal (0.5, 0.5, 1.0) in any remaining empty area + renormalize with Z >= 0.52
    nv = n_dil * 2.0 - 1.0
    nv[..., 2] = np.maximum(0.25, nv[..., 2])
    nv /= np.sqrt(np.sum(nv * nv, axis=-1, keepdims=True)) + 1e-6
    n_gl = np.clip(nv * 0.5 + 0.5, 0.0, 1.0)
    n_gl = np.where(alpha[..., None] > 0.01, n_gl, np.array([0.5, 0.5, 1.0], dtype=np.float32))
    n_dx = n_gl.copy()
    n_dx[..., 1] = 1.0 - n_dx[..., 1]

    im_ao = np.asarray(Image.open(raw_ao).convert("RGBA"), dtype=np.float32) / 255.0
    ao_g = dilate_rgb(im_ao[..., :3], alpha, iters=20)[..., 0]
    ao_g = np.clip(0.25 + 0.75 * ao_g, 0.18, 1.0)
    rough = np.clip(0.76 + 0.18 * (1.0 - ao_g), 0.76, 0.94)

    def save_rgb(a, p):
        Image.fromarray(np.clip(a * 255.0 + 0.5, 0, 255).astype(np.uint8)).save(p)

    def save_l(a, p):
        Image.fromarray(np.clip(a * 255.0 + 0.5, 0, 255).astype(np.uint8), mode="L").save(p)

    save_rgb(bc_dil, OUT_DIR / "T_BootFur_BaseColor.png")
    save_l(alpha, OUT_DIR / "T_BootFur_Alpha.png")
    save_rgb(n_gl, OUT_DIR / "T_BootFur_NormalGL.png")
    save_rgb(n_dx, OUT_DIR / "T_BootFur_NormalDX.png")
    save_l(ao_g, OUT_DIR / "T_BootFur_AO.png")
    save_l(rough, OUT_DIR / "T_BootFur_Roughness.png")

    # Quick side-by-side preview sheet for self-inspection
    pv = Image.new("RGB", (1536, 512), (24, 24, 28))
    pv.paste(Image.open(raw_bc).convert("RGB").resize((512, 512), Image.LANCZOS), (0, 0))
    pv.paste(Image.open(OUT_DIR / "T_BootFur_Alpha.png").convert("RGB").resize((512, 512), Image.LANCZOS), (512, 0))
    pv.paste(Image.open(OUT_DIR / "T_BootFur_NormalGL.png").convert("RGB").resize((512, 512), Image.LANCZOS), (1024, 0))
    pv.save(WORK_DIR / "boot_fur_strip_preview.png")

    bad_z = float(np.mean(n_gl[..., 2] < 0.5)) * 100.0
    print(f"INFO baked 2K BootFur strip in {time.time() - t0:.1f}s | alpha_cov={alpha.mean():.3f} | bad_z={bad_z:.3f}%", flush=True)


if __name__ == "__main__":
    main()
