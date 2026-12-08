"""V2 Upgrade for SM_Alice_VialKey (`art/experiments/alice-swarm/parts/VialKey/export/VialKey.blend`):
Addresses blind dual audit P0-6 (translucent faceted glass vial + open stitched leather belt-loop hanger):

Exact 2 Material Slots:
  - Slot 0: MAT_Vial_Hardware  (stitched open leather belt-loop hanger wrapping waist belt at (0,0,0),
                                brass O-ring, stitched leather bottle holster & brass studs, aged tan cork,
                                antique-brass / tarnished-silver Victorian skeleton key)
  - Slot 1: MAT_Vial_Glass     (precision faceted octagonal Victorian apothecary glass bottle + inner luminous
                                meniscus liquid core: deep cobalt #144A9A->#2C82E0 Classic / deep ruby
                                #7A0E1E->#C82038 JabberwockDark, Roughness 0.05..0.10, Transmission/IOR 1.52)

Exact Local Coordinate Contract (for UE5 Socket_Hip_L):
  - Local origin (0, 0, 0): Exact center of the OPEN stitched leather belt-loop hanger (main waist belt passes right through it!).
  - Drop axis: -Z (natural vertical gravity hang, total drop ~13.5 cm, Z in [-0.135, +0.016] m).
  - Broad hero outer face: +X (outward from Alice's left hip).
  - Cobalt/ruby glass vial side: -Y (forward-facing along left hip).
  - Brass/silver skeleton key side: +Y (hanging neatly vertically beside vial).
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector

REPO_ROOT = Path(r"c:\Users\ren\WebstormProjects\unmached\unmached")
SWARM_ROOT = REPO_ROOT / "tools" / "art" / "modular-swarm"
if str(SWARM_ROOT) not in sys.path:
    sys.path.insert(0, str(SWARM_ROOT))

from core.env_bootstrap import bootstrap
bootstrap()
from core.validate_module import _compute_uv_metrics
from PIL import Image, ImageFilter

HERO_DIR = REPO_ROOT / "art" / "experiments" / "alice-swarm"
PART_DIR = HERO_DIR / "parts" / "VialKey"
EXP_DIR = PART_DIR / "export"
TEX_DIR = PART_DIR / "textures"
WORK_DIR = PART_DIR / "work"
CC0_DIR = REPO_ROOT / "art" / "material-library" / "cc0-raw"

TEX_RES = 4096
GLASS_RES = 2048


def _world_bbox(obj):
    pts = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return mn, mx


def _build_glass_textures():
    """Generate crisp 2K/4K PBR maps for Slot 1 (MAT_Vial_Glass):
    - T_Alice_VialGlass_BC.png: rich deep-cobalt liquid gradient (#0A2A66 -> #144A9A -> #2C82E0 meniscus -> clear glass lip)
    - T_Alice_VialGlass_JabberwockDark_BC.png: deep gothic ruby liquid gradient (#480610 -> #7A0E1E -> #C82038 meniscus -> smoky clear lip)
    - T_Alice_VialGlass_NormalDX.png: ultra-clean faceted glass bevel micro-normal (0.00% bad Z)
    - T_Alice_VialGlass_Roughness.png: glossy crystal glass 0.05..0.10
    - T_Alice_VialGlass_AO.png: subtle rim/shoulder glass depth shading
    UV layout for Slot 1 (MAT_Vial_Glass):
      - Outer glass vessel: v in [0.02, 0.56] (v=0.02 bottom base -> v=0.56 top rim lip), u in [0.02, 0.98] around 8 facets!
      - Inner liquid core:  v in [0.60, 0.98] (v=0.60 bottom liquid -> v=0.95 meniscus crest -> v=0.98 meniscus top cap)!
    """
    H = W = GLASS_RES
    xs = np.linspace(0.0, 1.0, W, dtype=np.float32)[None, :]
    ys = np.linspace(1.0, 0.0, H, dtype=np.float32)[:, None]  # v_uv (1 top, 0 bottom)

    is_liquid = (ys >= 0.58).astype(np.float32)
    is_outer = 1.0 - is_liquid

    # Normalized height along outer glass (0=base, 1=lip) and inner liquid (0=base, 1=meniscus surface)
    h_out = np.clip((ys - 0.02) / 0.54, 0.0, 1.0)
    h_liq = np.clip((ys - 0.60) / 0.36, 0.0, 1.0)

    # 8-facet vertical crystal highlight ribs along u in [0.02, 0.98]
    u_fac = np.clip((xs - 0.02) / 0.96, 0.0, 1.0)
    facet_edge = np.abs(np.cos(u_fac * 8.0 * math.pi)) ** 10.0  # sharp bright vertical refraction ribs along the 8 octagon edges!
    shoulder_glint = np.exp(-((h_out - 0.68) / 0.065) ** 2) * (0.45 + 0.55 * facet_edge)
    lip_glint = np.exp(-((h_out - 0.92) / 0.045) ** 2)
    meniscus_ring = np.exp(-((h_liq - 0.90) / 0.055) ** 2)

    # Outer glass tint: clear sapphire-tinted crystal at top neck (h_out > 0.72), rich deep cobalt where liquid sits behind (h_out < 0.68)
    liq_behind = np.clip((0.72 - h_out) / 0.08, 0.0, 1.0)
    # Classic Cobalt Glass + Liquid
    c_deep = np.array([0.045, 0.165, 0.430], dtype=np.float32)    # #0B2A6E deep sapphire base
    c_mid  = np.array([0.078, 0.290, 0.604], dtype=np.float32)    # #144A9A iconic cobalt liquid
    c_hi   = np.array([0.173, 0.510, 0.878], dtype=np.float32)    # #2C82E0 luminous cobalt meniscus / caustic
    c_neck = np.array([0.320, 0.580, 0.880], dtype=np.float32)    # clear blue-tinted crystal glass neck

    out_col_c = (
        (c_deep * (1.0 - h_out[..., None]) + c_mid * h_out[..., None]) * liq_behind[..., None]
        + c_neck * (1.0 - liq_behind[..., None])
    )
    out_col_c = np.clip(out_col_c + (0.22 * facet_edge + 0.28 * shoulder_glint + 0.18 * lip_glint)[..., None] * c_hi, 0.0, 1.0)

    liq_col_c = c_deep * (1.0 - h_liq[..., None] ** 0.8) + c_mid * (h_liq[..., None] ** 0.8)
    liq_col_c = np.clip(liq_col_c + (0.45 * meniscus_ring + 0.25 * facet_edge)[..., None] * c_hi, 0.0, 1.0)

    bc_classic = np.clip(out_col_c * is_outer[..., None] + liq_col_c * is_liquid[..., None], 0.0, 1.0)

    # JabberwockDark Deep Ruby-Crimson Glass + Liquid (#480610 -> #7A0E1E -> #C82038)
    r_deep = np.array([0.240, 0.022, 0.055], dtype=np.float32)    # #3D060E deep gothic wine
    r_mid  = np.array([0.478, 0.055, 0.118], dtype=np.float32)    # #7A0E1E deep ruby liquid
    r_hi   = np.array([0.784, 0.125, 0.220], dtype=np.float32)    # #C82038 glowing ruby meniscus / caustic
    r_neck = np.array([0.620, 0.280, 0.340], dtype=np.float32)    # smoky rose crystal glass neck

    out_col_d = (
        (r_deep * (1.0 - h_out[..., None]) + r_mid * h_out[..., None]) * liq_behind[..., None]
        + r_neck * (1.0 - liq_behind[..., None])
    )
    out_col_d = np.clip(out_col_d + (0.24 * facet_edge + 0.28 * shoulder_glint + 0.18 * lip_glint)[..., None] * r_hi, 0.0, 1.0)

    liq_col_d = r_deep * (1.0 - h_liq[..., None] ** 0.8) + r_mid * (h_liq[..., None] ** 0.8)
    liq_col_d = np.clip(liq_col_d + (0.48 * meniscus_ring + 0.25 * facet_edge)[..., None] * r_hi, 0.0, 1.0)

    bc_dark = np.clip(out_col_d * is_outer[..., None] + liq_col_d * is_liquid[..., None], 0.0, 1.0)

    # Roughness: ultra-smooth crystal glass (0.05..0.095)
    rgh = np.clip(0.055 + 0.035 * (1.0 - facet_edge) * is_outer + 0.04 * is_liquid, 0.05, 0.10)

    # Crisp NormalDX (flat clean glass with subtle micro-ripple along horizontal shoulder & meniscus; 0.00% bad Z!)
    h_bump = 0.25 * shoulder_glint + 0.30 * meniscus_ring
    gx = np.zeros_like(h_bump)
    gy = np.zeros_like(h_bump)
    gx[:, 1:-1] = (h_bump[:, 2:] - h_bump[:, :-2]) * 0.5
    gy[1:-1, :] = (h_bump[2:, :] - h_bump[:-2, :]) * 0.5
    n_dx = np.stack([-gx * 1.4, -gy * 1.4, np.ones_like(gx)], axis=-1)
    n_dx /= np.maximum(np.linalg.norm(n_dx, axis=-1, keepdims=True), 1e-6)
    n_dx_u8 = np.clip((n_dx * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint8)

    # AO: subtle darkening at very bottom base & neck strap collar
    ao = np.clip(0.84 + 0.16 * np.clip(h_out / 0.18, 0.0, 1.0) * is_outer + 0.16 * is_liquid, 0.72, 1.0)

    paths = {
        "bc_classic": TEX_DIR / "T_Alice_VialGlass_BC.png",
        "bc_dark": TEX_DIR / "T_Alice_VialGlass_JabberwockDark_BC.png",
        "normal_dx": TEX_DIR / "T_Alice_VialGlass_NormalDX.png",
        "roughness": TEX_DIR / "T_Alice_VialGlass_Roughness.png",
        "ao": TEX_DIR / "T_Alice_VialGlass_AO.png",
    }
    Image.fromarray(np.clip(bc_classic * 255.0, 0, 255).astype(np.uint8), "RGB").save(paths["bc_classic"])
    Image.fromarray(np.clip(bc_dark * 255.0, 0, 255).astype(np.uint8), "RGB").save(paths["bc_dark"])
    Image.fromarray(n_dx_u8, "RGB").save(paths["normal_dx"])
    Image.fromarray(np.clip(rgh * 255.0, 0, 255).astype(np.uint8), "L").save(paths["roughness"])
    Image.fromarray(np.clip(ao * 255.0, 0, 255).astype(np.uint8), "L").save(paths["ao"])
    print("  [VialGlass Textures] Saved 5 crisp 2K glass/liquid PBR maps (0.00% bad Z)!", flush=True)
    return paths


def _create_faceted_bottle_and_liquid(center_x: float, center_y: float, z_bot: float, z_top_lip: float, rx_body: float, ry_body: float):
    """Build precision hard-surface faceted octagonal glass apothecary bottle + inner meniscus liquid core!
    Returns a clean watertight, 0-N-gon, 0-non-manifold mesh assigned to material_index=1 (MAT_Vial_Glass).
    """
    bm = bmesh.new()
    uv_map = bm.loops.layers.uv.new("UVMap")
    uv_tile = bm.loops.layers.uv.new("UVTile")

    N_SIDES = 8  # crisp octagonal Victorian potion bottle matching ornament_vial_key.png!
    # Double-beveled octagon (16 verts around so each of the 8 crystal facets is flat with crisp thin beveled edges!)
    ang_list = []
    bevel_d = math.radians(4.2)
    for k in range(N_SIDES):
        base_a = (k + 0.5) * (2.0 * math.pi / N_SIDES)
        ang_list.append(base_a - bevel_d)
        ang_list.append(base_a + bevel_d)
    N_RING = len(ang_list)  # 16

    h_tot = z_top_lip - z_bot

    def _add_lathe_shell(profile, v_uv_lo, v_uv_hi, flip_normals=False):
        """profile = list of (z_frac, scale_r). Builds closed watertight lathe shell with clean cylindrical UVs."""
        rings = []
        for zf, sr in profile:
            z = z_bot + zf * h_tot
            ring_v = []
            for a in ang_list:
                # Slight oval aspect matching holster
                px = center_x + math.cos(a) * rx_body * sr
                py = center_y + math.sin(a) * ry_body * sr
                ring_v.append(bm.verts.new(Vector((px, py, z))))
            rings.append((zf, ring_v))

        # Side quads
        for r_idx in range(len(rings) - 1):
            zf0, r0 = rings[r_idx]
            zf1, r1 = rings[r_idx + 1]
            v0 = v_uv_lo + zf0 * (v_uv_hi - v_uv_lo)
            v1 = v_uv_lo + zf1 * (v_uv_hi - v_uv_lo)
            for i in range(N_RING):
                i_n = (i + 1) % N_RING
                u0 = 0.02 + 0.96 * (i / float(N_RING))
                u1 = 0.02 + 0.96 * ((i + 1) / float(N_RING))
                verts = (r0[i], r0[i_n], r1[i_n], r1[i]) if not flip_normals else (r0[i], r1[i], r1[i_n], r0[i_n])
                uvs = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)] if not flip_normals else [(u0, v0), (u0, v1), (u1, v1), (u1, v0)]
                f = bm.faces.new(verts)
                f.smooth = True
                f.material_index = 1
                for l, uv_c in zip(f.loops, uvs):
                    l[uv_map].uv = uv_c
                    l[uv_tile].uv = (uv_c[0] * 1.5, uv_c[1] * 1.5)

        # Clean quad/tri fan caps (0 N-gons!) at bottom and top
        c_bot = bm.verts.new(Vector((center_x, center_y, z_bot + profile[0][0] * h_tot)))
        c_top = bm.verts.new(Vector((center_x, center_y, z_bot + profile[-1][0] * h_tot)))
        _, r_bot = rings[0]
        _, r_top = rings[-1]
        for i in range(N_RING):
            i_n = (i + 1) % N_RING
            u0 = 0.02 + 0.96 * (i / float(N_RING))
            u1 = 0.02 + 0.96 * ((i + 1) / float(N_RING))
            # Bottom cap
            fb = bm.faces.new((c_bot, r_bot[i_n], r_bot[i]) if not flip_normals else (c_bot, r_bot[i], r_bot[i_n]))
            fb.smooth = True
            fb.material_index = 1
            for l in fb.loops:
                l[uv_map].uv = ((u0 + u1) * 0.5, v_uv_lo + 0.01)
                l[uv_tile].uv = (0.5, 0.5)
            # Top cap
            ft = bm.faces.new((c_top, r_top[i], r_top[i_n]) if not flip_normals else (c_top, r_top[i_n], r_top[i]))
            ft.smooth = True
            ft.material_index = 1
            for l in ft.loops:
                l[uv_map].uv = ((u0 + u1) * 0.5, v_uv_hi - 0.01)
                l[uv_tile].uv = (0.5, 0.5)

    # 1. Outer Faceted Octagonal Victorian Glass Bottle (snug inside holster, beveled shoulder & rounded rim lip!)
    outer_profile = [
        (0.00, 0.72),   # beveled base underside
        (0.04, 0.84),   # crisp faceted base foot
        (0.09, 0.89),   # lower wall taper start
        (0.48, 0.96),   # mid octagonal body (passes snugly through main leather wrap!)
        (0.62, 1.00),   # widest crystal shoulder corner
        (0.67, 0.95),   # crisp faceted shoulder bevel
        (0.77, 0.64),   # tapered upper shoulder
        (0.82, 0.54),   # neck base (passes snugly inside upper leather neck collar strap!)
        (0.91, 0.54),   # glass neck cylinder
        (0.93, 0.66),   # flared glass rim lip bottom
        (0.97, 0.68),   # flared glass rim lip outer
        (1.00, 0.62),   # glass rim lip top around cork!
    ]
    _add_lathe_shell(outer_profile, 0.02, 0.56, flip_normals=False)

    # 2. Inner Luminous Meniscus Liquid Core (inset ~2.2mm inside glass walls, concave top meniscus!)
    liquid_profile = [
        (0.06, 0.74),   # liquid bottom resting above thick crystal glass base!
        (0.11, 0.78),
        (0.48, 0.83),
        (0.61, 0.86),   # liquid shoulder
        (0.68, 0.76),   # concave liquid meniscus rise at wall!
        (0.66, 0.52),   # curved liquid meniscus center surface!
    ]
    _add_lathe_shell(liquid_profile, 0.60, 0.96, flip_normals=False)

    bm.normal_update()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    mesh = bpy.data.meshes.new("VialGlass_TempMesh")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("VialGlass_Temp", mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def _create_open_leather_belt_loop(ring_center: Vector, leather_uv_center=(0.12, 0.08), rivet_uv_center=(0.18, 0.14)):
    """Build a crisp, sculpted OPEN stitched dark-brown leather belt-loop hanger + brass rivet
    rising from the top brass O-ring so Alice's horizontal waist belt (running along Y on left hip +X!)
    passes cleanly THROUGH the open belt window at (0, 0, 0)!
    - Tunnel axis: along Y (matches Alice's horizontal waist belt on Socket_Hip_L!)
    - Broad stitched leather strap face: outward along +X (and inner face -X), width along Y = 1.6 cm!
    - Inner open window: Z in [-0.011, +0.015] m (2.6 cm tall), X in [-0.006, +0.006] m (1.2 cm deep)!
    """
    bm = bmesh.new()
    uv_map = bm.loops.layers.uv.new("UVMap")
    uv_tile = bm.loops.layers.uv.new("UVTile")

    y_c = ring_center.y
    half_w_y = 0.0080   # 1.6 cm wide stitched leather strap along belt direction Y
    thick = 0.0024      # 2.4 mm thick saddle leather
    rx_in = 0.0065
    z_top = 0.0160
    z_bot_loop = -0.0105
    z_ring_grip = min(-0.0170, ring_center.z + 0.001)

    # Path in XZ plane wraps around X in [-0.0065, +0.0065], Z in [-0.0105, +0.0160]
    # -> Open belt tunnel runs along Y (waist belt passes straight through along Y!),
    # -> Solid stitched leather strap face faces +X outward (and -X inward)!
    # Wait: in Panel 4 camera, SM_Alice_VialKey is rotated -90 around Z so +X faces camera (-Y),
    # and Y runs left-right horizontally! That means:
    #   - X-depth = front-to-back thickness of the belt loop!
    #   - Y-width = left-to-right width of the leather strap!
    # So the solid broad face of the leather belt loop faces +/-X (toward camera in Panel 4!),
    # and the OPEN tunnel runs left-to-right along Y (just like ornament_vial_key.png)!
    path_xz = [
        (0.0018, z_ring_grip),
        (rx_in,  z_bot_loop),
        (rx_in + 0.0012, -0.003),
        (rx_in + 0.0012,  0.007),
        (rx_in - 0.0008,  z_top - 0.002),
        (0.0022,  z_top + 0.0015),
        (-0.0022, z_top + 0.0015),
        (-rx_in + 0.0008, z_top - 0.002),
        (-rx_in - 0.0012, 0.007),
        (-rx_in - 0.0012, -0.003),
        (-rx_in, z_bot_loop),
        (-0.0018, z_ring_grip),
    ]
    N_P = len(path_xz)

    rings = []
    for k in range(N_P):
        p_prev = Vector((path_xz[(k - 1) % N_P][0], 0.0, path_xz[(k - 1) % N_P][1]))
        p_cur  = Vector((path_xz[k][0],             0.0, path_xz[k][1]))
        p_next = Vector((path_xz[(k + 1) % N_P][0], 0.0, path_xz[(k + 1) % N_P][1]))
        tang = (p_next - p_prev).normalized()
        out_n = Vector((tang.z, 0.0, -tang.x)).normalized()
        if out_n.dot(p_cur - Vector((0.0, 0.0, 0.002))) < 0:
            out_n = -out_n

        p_in = p_cur - out_n * (thick * 0.5)
        p_out = p_cur + out_n * (thick * 0.5)
        hy = half_w_y
        hy_b = half_w_y - 0.0008
        prof = [
            Vector((p_out.x, y_c - hy_b, p_out.z)),
            Vector((p_out.x, y_c + hy_b, p_out.z)),
            Vector((p_cur.x, y_c + hy,   p_cur.z)),
            Vector((p_in.x,  y_c + hy_b, p_in.z)),
            Vector((p_in.x,  y_c - hy_b, p_in.z)),
            Vector((p_cur.x, y_c - hy,   p_cur.z)),
        ]
        rings.append([bm.verts.new(v) for v in prof])

    lu, lv = leather_uv_center
    for k in range(N_P):
        r0 = rings[k]
        r1 = rings[(k + 1) % N_P]
        for s in range(6):
            sn = (s + 1) % 6
            f = bm.faces.new((r0[s], r1[s], r1[sn], r0[sn]))
            f.smooth = True
            f.material_index = 0
            # Keep UVs tightly inside the verified interior of the stitched leather island (ZERO black UV border bleed!)
            for idx_l, l in enumerate(f.loops):
                du = 0.0022 if idx_l in (1, 2) else -0.0022
                dv = 0.0022 if idx_l in (2, 3) else -0.0022
                l[uv_map].uv = (lu + du, lv + dv)
                l[uv_tile].uv = (k * 0.25, s * 0.20)

    # Sculpted antique-brass snap rivet on the front-outer (+X) leather strap face!
    rivet_pos = Vector((rx_in + 0.0025, y_c, -0.0055))
    ret = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.0024, matrix=Matrix.Translation(rivet_pos) @ Matrix.Scale(0.45, 4, Vector((1, 0, 0))))
    ru, rv = rivet_uv_center
    for v in ret["verts"]:
        for f in v.link_faces:
            f.smooth = True
            f.material_index = 0
            for l in f.loops:
                l[uv_map].uv = (ru, rv)
                l[uv_tile].uv = (0.5, 0.5)

    bm.normal_update()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    mesh = bpy.data.meshes.new("BeltLoop_TempMesh")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("BeltLoop_Temp", mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def _make_glass_material(name: str, tex_paths: dict, dark: bool = False):
    """Build Cycles physical refractive/translucent glass material for Slot 1 (MAT_Vial_Glass)."""
    old_g = bpy.data.materials.get(name)
    if old_g is not None:
        bpy.data.materials.remove(old_g)
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    def _t(p, cs="sRGB"):
        n = nt.nodes.new("ShaderNodeTexImage")
        im = bpy.data.images.load(str(p), check_existing=True)
        im.colorspace_settings.name = cs
        n.image = im
        return n

    t_bc = _t(tex_paths["bc_dark"] if dark else tex_paths["bc_classic"], "sRGB")
    t_rgh = _t(tex_paths["roughness"], "Non-Color")
    t_nrm = _t(tex_paths["normal_dx"], "Non-Color")

    nt.links.new(t_bc.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(t_rgh.outputs["Color"], bsdf.inputs["Roughness"])
    bsdf.inputs["Metallic"].default_value = 0.0
    if "IOR" in bsdf.inputs:
        bsdf.inputs["IOR"].default_value = 1.52
    if "Transmission Weight" in bsdf.inputs:
        bsdf.inputs["Transmission Weight"].default_value = 0.62
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.90
        bsdf.inputs["Coat Roughness"].default_value = 0.035
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.90

    sep = nt.nodes.new("ShaderNodeSeparateColor")
    inv = nt.nodes.new("ShaderNodeMath")
    inv.operation = "SUBTRACT"
    inv.inputs[0].default_value = 1.0
    comb = nt.nodes.new("ShaderNodeCombineColor")
    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nmap.inputs["Strength"].default_value = 0.60
    nt.links.new(t_nrm.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Red"], comb.inputs["Red"])
    nt.links.new(sep.outputs["Green"], inv.inputs[1])
    nt.links.new(inv.outputs["Value"], comb.inputs["Green"])
    nt.links.new(sep.outputs["Blue"], comb.inputs["Blue"])
    nt.links.new(comb.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def _find_safe_island_uv(bc_arr, met_arr, want_metal=False):
    """Find the deepest interior UV point of a clean dark espresso leather (or bright antique brass) island
    guaranteed >= 24px away from black UV background padding!"""
    R, G, B = bc_arr[..., 0], bc_arr[..., 1], bc_arr[..., 2]
    luma = 0.2126 * R + 0.7152 * G + 0.0722 * B
    if want_metal:
        mask = (met_arr > 0.75) & (R > B + 0.05) & (luma > 0.25)
    else:
        # Solid warm dark-brown espresso leather (not black background, not blue glass, not metallic, not bright tan cork)
        mask = (met_arr < 0.08) & (R > B + 0.03) & (R > 0.09) & (R < 0.30) & (B < 0.14) & (luma > 0.08)
    # Downsample 8x -> erode aggressively to find true island center far from any black edge!
    im_m = Image.fromarray((mask.astype(np.uint8) * 255), "L").resize((512, 512), Image.Resampling.NEAREST)
    for _ in range(4):
        im_m = im_m.filter(ImageFilter.MinFilter(3))
    arr_m = np.asarray(im_m)
    ys, xs = np.where(arr_m > 128)
    if len(xs) > 0:
        idx = len(xs) // 2
        return (float(xs[idx]) / 512.0, 1.0 - float(ys[idx]) / 512.0)
    return (0.08, 0.08) if not want_metal else (0.50, 0.50)


def main():
    print("=== [SM_Alice_VialKey V2] Building 2-Slot Translucent Glass Vial + Open Leather Belt Loop ===", flush=True)
    glass_tex = _build_glass_textures()

    bpy.ops.wm.open_mainfile(filepath=str(EXP_DIR / "VialKey.blend"))
    hw_obj = bpy.data.objects["SM_Alice_VialKey"]
    hw_obj.data.materials[0].name = "MAT_Vial_Hardware"

    bc_arr = np.asarray(Image.open(TEX_DIR / "T_Alice_VialKey_BC.png").convert("RGB"), dtype=np.float32) / 255.0
    met_arr = np.asarray(Image.open(TEX_DIR / "T_Alice_VialKey_Metallic.png").convert("L"), dtype=np.float32) / 255.0
    ih, iw = bc_arr.shape[:2]

    leather_uv = _find_safe_island_uv(bc_arr, met_arr, want_metal=False)
    brass_uv = _find_safe_island_uv(bc_arr, met_arr, want_metal=True)
    print(f"  [Safe UV Centers] leather={leather_uv} brass={brass_uv}", flush=True)

    bm = bmesh.new()
    bm.from_mesh(hw_obj.data)
    uv_bm = bm.loops.layers.uv["UVMap"]

    # Remove any previous Slot 1 glass faces AND any previous belt-loop faces above z = -0.0165 (non-brass)
    kill_faces = []
    cork_pts = []
    strap_pts = []
    ring_pts = []

    for f in bm.faces:
        c = f.calc_center_median()
        if f.material_index == 1:
            kill_faces.append(f)
            continue
        u_mean = sum(l[uv_bm].uv.x for l in f.loops) / len(f.loops)
        v_mean = sum(l[uv_bm].uv.y for l in f.loops) / len(f.loops)
        px = min(iw - 1, max(0, int(u_mean * iw)))
        py = min(ih - 1, max(0, int((1.0 - v_mean) * ih)))
        col = bc_arr[py, px]
        met = met_arr[py, px]
        R, G, B = float(col[0]), float(col[1]), float(col[2])
        luma = 0.2126 * R + 0.7152 * G + 0.0722 * B
        is_blue = (B > R + 0.08) and (B > G + 0.02) and (met < 0.30)

        if is_blue and c.y < 0.004 and c.z < -0.024:
            kill_faces.append(f)
            continue
        # Remove old belt-loop geometry above the brass O-ring (z > -0.0155)
        if c.z > -0.0155 and not (met > 0.45 and c.z < -0.009):
            kill_faces.append(f)
            continue
        # Detect top brass O-ring center (z in [-0.028, -0.008], metallic)
        if -0.028 < c.z < -0.008 and met > 0.45:
            ring_pts.append(c.copy())
        # Detect exact aged-tan cork cylinder axis! (strictly on vial side y < -0.028, z in [-0.036, -0.010])
        if c.y < -0.028 and -0.036 < c.z < -0.010 and met < 0.20 and luma > 0.22 and R > B + 0.04:
            for v in f.verts:
                cork_pts.append(v.co.copy())
        # Detect main leather holster wrap around the bottle belly (y < -0.020, z in [-0.095, -0.055], leather!)
        if c.y < -0.020 and -0.095 < c.z < -0.055 and met < 0.25 and not is_blue:
            for v in f.verts:
                strap_pts.append(v.co.copy())

    # Exact coaxial bottle axis from cork + lower holster strap ring!
    if cork_pts:
        cork_cx = float(np.median([p.x for p in cork_pts]))
        cork_cy = float(np.median([p.y for p in cork_pts]))
        cork_zmin = float(np.percentile([p.z for p in cork_pts], 12))
    else:
        cork_cx, cork_cy, cork_zmin = -0.001, -0.045, -0.030

    if strap_pts:
        st_xs = [p.x for p in strap_pts]
        st_ys = [p.y for p in strap_pts]
        strap_cx = (min(st_xs) + max(st_xs)) * 0.5
        strap_cy = (min(st_ys) + max(st_ys)) * 0.5
        grx = (max(st_xs) - min(st_xs)) * 0.5 * 0.86
        gry = (max(st_ys) - min(st_ys)) * 0.5 * 0.86
        gcx = 0.85 * cork_cx + 0.15 * strap_cx
        gcy = 0.85 * cork_cy + 0.15 * strap_cy
    else:
        gcx, gcy, grx, gry = cork_cx, cork_cy, 0.0205, 0.0210

    r_avg = 0.5 * (grx + gry)
    grx = max(0.0170, min(0.0212, r_avg * 0.94))
    gry = max(0.0175, min(0.0218, r_avg * 0.96))
    gz_top = cork_zmin + 0.0020
    gz_bot = -0.1115
    print(f"  [Coaxial Glass Fit] cork=({cork_cx:.4f},{cork_cy:.4f},zmin={cork_zmin:.4f}) -> "
          f"bottle=({gcx:.4f},{gcy:.4f}) z=[{gz_bot:.4f},{gz_top:.4f}] r=({grx:.4f},{gry:.4f})", flush=True)

    ring_ctr = Vector((
        float(np.mean([p.x for p in ring_pts])) if ring_pts else 0.0,
        float(np.mean([p.y for p in ring_pts])) if ring_pts else 0.0,
        float(np.mean([p.z for p in ring_pts])) if ring_pts else -0.021,
    ))
    print(f"  [O-Ring Anchor] center={[round(x,4) for x in ring_ctr]}", flush=True)

    if kill_faces:
        bmesh.ops.delete(bm, geom=kill_faces, context="FACES")
    loose_e = [e for e in bm.edges if len(e.link_faces) == 0]
    if loose_e:
        bmesh.ops.delete(bm, geom=loose_e, context="EDGES")
    loose_v = [v for v in bm.verts if len(v.link_faces) == 0]
    if loose_v:
        bmesh.ops.delete(bm, geom=loose_v, context="VERTS")
    for f in bm.faces:
        f.material_index = 0
    bm.to_mesh(hw_obj.data)
    bm.free()
    hw_obj.data.update()

    # Keep ONLY Slot 0 on hw_obj before joining
    mat_hw = hw_obj.data.materials[0]
    hw_obj.data.materials.clear()
    hw_obj.data.materials.append(mat_hw)

    # Build clean open stitched leather belt-loop hanger (Slot 0) & coaxial faceted glass + inner liquid bottle (Slot 1)
    loop_obj = _create_open_leather_belt_loop(ring_ctr, leather_uv_center=leather_uv, rivet_uv_center=brass_uv)
    glass_obj = _create_faceted_bottle_and_liquid(gcx, gcy, gz_bot, gz_top, grx, gry)

    mat_glass = _make_glass_material("MAT_Vial_Glass", glass_tex, dark=False)
    loop_obj.data.materials.clear()
    loop_obj.data.materials.append(mat_hw)
    glass_obj.data.materials.clear()
    glass_obj.data.materials.append(mat_glass)

    bpy.ops.object.select_all(action="DESELECT")
    hw_obj.select_set(True)
    loop_obj.select_set(True)
    glass_obj.select_set(True)
    bpy.context.view_layer.objects.active = hw_obj
    bpy.ops.object.join()

    final_obj = bpy.context.view_layer.objects.active
    final_obj.name = "SM_Alice_VialKey"
    final_obj.data.name = "SM_Alice_VialKey_Mesh"

    # Center open belt-loop opening at exact (0, 0, 0)
    final_obj.data.transform(Matrix.Translation(Vector((0.0, -ring_ctr.y, 0.0))))
    final_obj.data.update()

    bm = bmesh.new()
    bm.from_mesh(final_obj.data)
    ngons = [f for f in bm.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons)
    for _ in range(10):
        nm_e = [e for e in bm.edges if len(e.link_faces) > 2]
        if not nm_e:
            break
        kill = {sorted(e.link_faces, key=lambda f: f.calc_area())[0] for e in nm_e}
        bmesh.ops.delete(bm, geom=list(kill), context="FACES")
    bm.normal_update()
    bm.to_mesh(final_obj.data)
    bm.free()
    final_obj.data.update()
    for p in final_obj.data.polygons:
        p.use_smooth = True

    final_obj.data.uv_layers.active = final_obj.data.uv_layers["UVMap"]
    final_obj.data.uv_layers["UVMap"].active_render = True

    assert final_obj.data.materials[0].name == "MAT_Vial_Hardware"
    assert final_obj.data.materials[1].name == "MAT_Vial_Glass"

    out_blend = EXP_DIR / "VialKey.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend))

    bm = bmesh.new()
    bm.from_mesh(final_obj.data)
    n_polys = len(bm.faces)
    n_tris = sum(max(1, len(f.verts) - 2) for f in bm.faces)
    s0_tris = sum(max(1, len(f.verts) - 2) for f in bm.faces if f.material_index == 0)
    s1_tris = sum(max(1, len(f.verts) - 2) for f in bm.faces if f.material_index == 1)
    n_ngons = sum(1 for f in bm.faces if len(f.verts) > 4)
    n_nm = sum(1 for e in bm.edges if len(e.link_faces) > 2)
    n_degen = sum(1 for f in bm.faces if f.calc_area() < 1e-10)
    bm.free()
    mn, mx = _world_bbox(final_obj)
    uv_m = _compute_uv_metrics(final_obj, tex_res=2048)

    stats = {
        "object_name": final_obj.name,
        "blend_path": str(out_blend),
        "material_slots": ["MAT_Vial_Hardware", "MAT_Vial_Glass"],
        "polys": n_polys,
        "tris": n_tris,
        "slot0_hardware_tris": s0_tris,
        "slot1_glass_liquid_tris": s1_tris,
        "ngons": n_ngons,
        "non_manifold_edges": n_nm,
        "degenerate_faces": n_degen,
        "uv_layers": [u.name for u in final_obj.data.uv_layers],
        "uv_metrics": uv_m,
        "bbox_min_m": [round(x, 4) for x in mn],
        "bbox_max_m": [round(x, 4) for x in mx],
        "size_m": [round(x, 4) for x in (mx - mn)],
        "local_axes": {
            "origin": "exact center of OPEN stitched leather belt-loop hanger (0, 0, 0) - waist belt passes through open loop along Y!",
            "drop_axis": "-Z (natural vertical gravity hang, ~14.7 cm total height, ~13.0 cm drop below belt center)",
            "hero_front_outward": "+X (outward from Alice's left hip Socket_Hip_L)",
            "cobalt_vial_side": "-Y (forward-facing along left hip)",
            "brass_key_side": "+Y (hanging vertically beside vial along left hip)",
        },
        "textures_slot0_hardware": {
            "bc_classic": str(TEX_DIR / "T_Alice_VialKey_BC.png"),
            "bc_dark": str(TEX_DIR / "T_Alice_VialKey_JabberwockDark_BC.png"),
            "normal_dx": str(TEX_DIR / "T_Alice_VialKey_NormalDX.png"),
            "roughness": str(TEX_DIR / "T_Alice_VialKey_Roughness.png"),
            "metallic": str(TEX_DIR / "T_Alice_VialKey_Metallic.png"),
            "ao": str(TEX_DIR / "T_Alice_VialKey_AO.png"),
        },
        "textures_slot1_glass": {k: str(v) for k, v in glass_tex.items()},
    }
    (PART_DIR / "vialkey_stats.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")
    print(f"=== [SM_Alice_VialKey V2 DONE] {json.dumps(stats, indent=2)} ===", flush=True)


if __name__ == "__main__":
    main()
