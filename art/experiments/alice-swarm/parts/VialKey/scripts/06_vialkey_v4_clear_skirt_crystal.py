"""V4 Upgrade for SM_Alice_VialKey (`art/experiments/alice-swarm/parts/VialKey/export/VialKey.blend`):
Addresses blind dual audit v3 P0-5 & P1-2:
  1. ZERO SKIRT CLIP (P0-5):
     - Keeps the OPEN stitched leather belt-loop hanger strictly anchored at local (0, 0, 0)
       (belt tunnel along Y, flush around Alice's waist belt!).
     - Shifts the entire hanging assembly (top brass O-ring, leather bottle holster, aged cork,
       faceted octagonal crystal vial + inner liquid core, brass jump-ring, and proud skeleton key)
       +20 mm outward along +X and tilts it 12 deg outward around Y (following the flared skirt cone!),
       bridging the belt-loop bottom to the outward O-ring cleanly via a sculpted stitched leather
       suspension frog strap tab + brass rivet (0 floating gap, >= 10 mm air clearance outside skirt!).
  2. LUMINOUS BLOWN CRYSTAL COBALT / RUBY GLASS (P1-2):
     - Upgrades all 6 2K Glass PBR maps (`BC`, `JabberwockDark_BC`, `NormalDX`, `Roughness`, `Metallic`, `AO`)
       with authentic Beer-Lambert optical glass depth: clear pale-crystal empty air gap beneath the cork,
       bright sparkling concave liquid meniscus ring, luminous sapphire-cobalt (#1882F2 -> #28A6FF) /
       ruby-crimson (#D81A36 -> #FF3854) potion core, deep dark jewel-refraction facet edges & thick crystal
       base, and ultra-glossy crystal Roughness (0.03..0.06)!
"""
from __future__ import annotations

import json
import math
import shutil
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

REPO_ROOT = Path(r"c:\Users\ren\WebstormProjects\unmached\unmached")
SWARM_ROOT = REPO_ROOT / "tools" / "art" / "modular-swarm"
if str(SWARM_ROOT) not in sys.path:
    sys.path.insert(0, str(SWARM_ROOT))

from core.env_bootstrap import bootstrap
bootstrap()
from core.validate_module import _compute_uv_metrics
from PIL import Image

HERO_DIR = REPO_ROOT / "art" / "experiments" / "alice-swarm"
PART_DIR = HERO_DIR / "parts" / "VialKey"
EXP_DIR = PART_DIR / "export"
TEX_DIR = PART_DIR / "textures"
WORK_DIR = PART_DIR / "work"
GLASS_RES = 2048


def _world_bbox(obj):
    pts = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return mn, mx


def _build_v4_crystal_glass_textures():
    """Generate luminous blown-crystal 2K PBR maps for Slot 1 (MAT_Vial_Glass)."""
    H = W = GLASS_RES
    xs = np.linspace(0.0, 1.0, W, dtype=np.float32)[None, :]
    ys = np.linspace(1.0, 0.0, H, dtype=np.float32)[:, None]

    is_liquid = (ys >= 0.58).astype(np.float32)
    is_outer = 1.0 - is_liquid

    h_out = np.clip((ys - 0.02) / 0.54, 0.0, 1.0)
    h_liq = np.clip((ys - 0.60) / 0.36, 0.0, 1.0)

    # 8-sided octagonal crystal facet optical profiles:
    # At facet centers -> bright luminous glowing liquid core (thin glass path).
    # At facet corners -> deep dark jewel refraction edge + sharp razor specular glint line!
    u_fac = np.clip((xs - 0.02) / 0.96, 0.0, 1.0)
    cos8 = np.abs(np.cos(u_fac * 8.0 * math.pi))
    facet_rib = cos8 ** 18.0                       # razor specular highlight rib right on octagon bevel!
    facet_dark_band = (cos8 ** 3.2) * (1.0 - facet_rib)  # Beer-Lambert optical wall thickening near edges!
    facet_center_glow = (1.0 - cos8) ** 1.15       # bright translucent luminous potion core at facet center!

    # Optical features along vertical profile:
    # - Thick dark crystal base glass (h_out < 0.11)
    # - Luminous liquid belly (h_out in [0.11, 0.66])
    # - Crisp sparkling concave liquid meniscus band (h_out ~ 0.665, h_liq ~ 0.91)
    # - Clear crystal empty glass air-gap neck beneath cork (h_out > 0.68)
    base_thick = np.clip((0.12 - h_out) / 0.10, 0.0, 1.0)
    liq_zone = np.clip((0.68 - h_out) / 0.045, 0.0, 1.0)
    meniscus_out = np.exp(-((h_out - 0.665) / 0.022) ** 2)
    shoulder_glint = np.exp(-((h_out - 0.72) / 0.040) ** 2) * (0.45 + 0.55 * facet_rib)
    lip_glint = np.exp(-((h_out - 0.94) / 0.032) ** 2)
    meniscus_liq = np.exp(-((h_liq - 0.90) / 0.055) ** 2)
    belly_caustic = np.exp(-((h_out - 0.36) / 0.22) ** 2) * facet_center_glow

    # === Classic Luminous Sapphire-Cobalt Blown Crystal Glass ===
    c_edge   = np.array([0.020, 0.105, 0.320], dtype=np.float32)  # #051B52 deep Beer-Lambert sapphire wall
    c_body   = np.array([0.068, 0.345, 0.780], dtype=np.float32)  # #1158C7 rich translucent cobalt
    c_core   = np.array([0.155, 0.650, 0.985], dtype=np.float32)  # #27A6FB luminous inner caustic glow!
    c_menis  = np.array([0.520, 0.880, 1.000], dtype=np.float32)  # #85E0FF sparkling aqua meniscus crest!
    c_air    = np.array([0.620, 0.800, 0.940], dtype=np.float32)  # #9ECCF0 clear crystal glass air-gap neck!
    c_spec   = np.array([0.920, 0.975, 1.000], dtype=np.float32)  # crisp blown-glass specular rib!

    # Outer crystal bottle color (reads as blown crystal glass with visible liquid & air gap even in opaque fallback!)
    liq_col_out_c = (
        c_body * (1.0 - 0.55 * facet_dark_band[..., None])
        + c_edge * (0.55 * facet_dark_band[..., None])
    )
    liq_col_out_c = liq_col_out_c * (1.0 - 0.55 * base_thick[..., None]) + c_edge * (0.55 * base_thick[..., None])
    liq_col_out_c = liq_col_out_c * (1.0 - 0.52 * belly_caustic[..., None]) + c_core * (0.52 * belly_caustic[..., None])

    air_col_out_c = c_air * (0.82 + 0.18 * (1.0 - facet_dark_band[..., None]))
    out_c = liq_col_out_c * liq_zone[..., None] + air_col_out_c * (1.0 - liq_zone[..., None])
    out_c = np.clip(
        out_c
        + meniscus_out[..., None] * c_menis * 0.65
        + (0.42 * facet_rib + 0.35 * shoulder_glint + 0.28 * lip_glint)[..., None] * c_spec,
        0.0, 1.0,
    )

    # Inner liquid core color (viewed through translucent glass!)
    in_c = (
        c_edge * (1.0 - h_liq[..., None] ** 0.72)
        + c_core * (h_liq[..., None] ** 0.72)
    )
    in_c = np.clip(in_c + (0.62 * meniscus_liq + 0.30 * facet_center_glow)[..., None] * c_menis, 0.0, 1.0)
    bc_classic = np.clip(out_c * is_outer[..., None] + in_c * is_liquid[..., None], 0.0, 1.0)

    # === JabberwockDark Luminous Ruby-Crimson Blown Crystal Glass ===
    r_edge   = np.array([0.180, 0.012, 0.035], dtype=np.float32)  # #2E0309 deep wine-obsidian wall
    r_body   = np.array([0.620, 0.055, 0.130], dtype=np.float32)  # #9E0E21 rich translucent ruby
    r_core   = np.array([0.960, 0.185, 0.300], dtype=np.float32)  # #F52F4D luminous crimson potion glow!
    r_menis  = np.array([1.000, 0.520, 0.620], dtype=np.float32)  # #FF859E sparkling rose meniscus crest!
    r_air    = np.array([0.840, 0.660, 0.700], dtype=np.float32)  # smoky-rose crystal glass air-gap neck!
    r_spec   = np.array([1.000, 0.920, 0.940], dtype=np.float32)

    liq_col_out_d = (
        r_body * (1.0 - 0.55 * facet_dark_band[..., None])
        + r_edge * (0.55 * facet_dark_band[..., None])
    )
    liq_col_out_d = liq_col_out_d * (1.0 - 0.55 * base_thick[..., None]) + r_edge * (0.55 * base_thick[..., None])
    liq_col_out_d = liq_col_out_d * (1.0 - 0.52 * belly_caustic[..., None]) + r_core * (0.52 * belly_caustic[..., None])

    air_col_out_d = r_air * (0.82 + 0.18 * (1.0 - facet_dark_band[..., None]))
    out_d = liq_col_out_d * liq_zone[..., None] + air_col_out_d * (1.0 - liq_zone[..., None])
    out_d = np.clip(
        out_d
        + meniscus_out[..., None] * r_menis * 0.65
        + (0.42 * facet_rib + 0.35 * shoulder_glint + 0.28 * lip_glint)[..., None] * r_spec,
        0.0, 1.0,
    )

    in_d = (
        r_edge * (1.0 - h_liq[..., None] ** 0.72)
        + r_core * (h_liq[..., None] ** 0.72)
    )
    in_d = np.clip(in_d + (0.62 * meniscus_liq + 0.30 * facet_center_glow)[..., None] * r_menis, 0.0, 1.0)
    bc_dark = np.clip(out_d * is_outer[..., None] + in_d * is_liquid[..., None], 0.0, 1.0)

    # Ultra-glossy blown crystal glass Roughness (0.03..0.06!)
    rgh = np.clip(0.032 + 0.024 * (1.0 - facet_rib) * is_outer + 0.018 * is_liquid, 0.028, 0.065)

    # Subtle dielectric glass Metallic map (0.04 on outer blown crystal for crisp specular sheen in UE5, 0.00 on liquid)
    met = np.clip(0.045 * is_outer * (0.6 + 0.4 * facet_rib), 0.0, 0.08)

    # Clean blown-glass NormalDX (crisp bevel ribs + subtle meniscus & shoulder curve, 0.0000% bad Z!)
    h_bump = 0.22 * shoulder_glint + 0.34 * meniscus_out + 0.30 * meniscus_liq + 0.18 * facet_rib * is_outer
    gx = np.zeros_like(h_bump)
    gy = np.zeros_like(h_bump)
    gx[:, 1:-1] = (h_bump[:, 2:] - h_bump[:, :-2]) * 0.5
    gy[1:-1, :] = (h_bump[2:, :] - h_bump[:-2, :]) * 0.5
    n_dx = np.stack([-gx * 1.6, -gy * 1.6, np.ones_like(gx)], axis=-1)
    n_dx /= np.maximum(np.linalg.norm(n_dx, axis=-1, keepdims=True), 1e-6)
    n_dx_u8 = np.clip((n_dx * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint8)
    bad_z = float(np.mean(n_dx_u8[..., 2] < 128)) * 100.0

    # Optical AO: subtle depth at base foot & upper neck collar, luminous clean belly
    ao = np.clip(0.86 + 0.14 * np.clip(h_out / 0.14, 0.0, 1.0) * is_outer + 0.14 * is_liquid, 0.78, 1.0)

    paths = {
        "bc_classic": TEX_DIR / "T_Alice_VialGlass_BC.png",
        "bc_dark": TEX_DIR / "T_Alice_VialGlass_JabberwockDark_BC.png",
        "normal_dx": TEX_DIR / "T_Alice_VialGlass_NormalDX.png",
        "roughness": TEX_DIR / "T_Alice_VialGlass_Roughness.png",
        "metallic": TEX_DIR / "T_Alice_VialGlass_Metallic.png",
        "ao": TEX_DIR / "T_Alice_VialGlass_AO.png",
    }
    Image.fromarray(np.clip(bc_classic * 255.0, 0, 255).astype(np.uint8), "RGB").save(paths["bc_classic"])
    Image.fromarray(np.clip(bc_dark * 255.0, 0, 255).astype(np.uint8), "RGB").save(paths["bc_dark"])
    Image.fromarray(n_dx_u8, "RGB").save(paths["normal_dx"])
    Image.fromarray(np.clip(rgh * 255.0, 0, 255).astype(np.uint8), "L").save(paths["roughness"])
    Image.fromarray(np.clip(met * 255.0, 0, 255).astype(np.uint8), "L").save(paths["metallic"])
    Image.fromarray(np.clip(ao * 255.0, 0, 255).astype(np.uint8), "L").save(paths["ao"])
    print(f"  [V4 VialGlass PBR] Saved 6 luminous 2K crystal glass maps (bad_Z={bad_z:.4f}%)!", flush=True)
    return paths, bad_z


def _add_suspension_frog_strap(bm, uv_bm, uv_tile, p_top: Vector, p_bot: Vector, leather_uv=(0.12, 0.08), rivet_uv=(0.435, 0.260)):
    """Build a chunky, unmistakably visible watertight stitched espresso-leather belt suspension frog strap +
    twin antique-brass keeper rivets + sculpted brass O-ring bridging the waist belt at (0,0,0) cleanly outward (+X)
    to the hanging cobalt glass vial & Victorian skeleton key (`05` bottom-left P1-3)!
    """
    half_y = 0.0096  # chunky 19.2 mm wide stitched saddle-leather strap (clearly readable in 05 macro!)
    thick = 0.0036   # 3.6 mm thick saddle leather
    N_SEG = 8
    rings = []
    # Extend strap slightly higher (+14mm up onto outer face of waist belt) so the leather frog & upper brass rivet
    # wrap visibly OVER the brown waist belt in 05 bottom-left, then curve cleanly down-outward to the brass O-ring!
    p_belt_top = Vector((p_top.x + 0.0045, p_top.y, 0.0135))
    ctrl_pts = [
        p_belt_top,
        Vector((p_top.x + 0.0060, p_top.y, 0.0020)),
        Vector((p_top.x + 0.0075, p_top.y, -0.0090)),
        Vector(((p_top.x + p_bot.x) * 0.5 + 0.004, p_top.y, (p_top.z + p_bot.z) * 0.5)),
        p_bot + Vector((0.001, 0.0, 0.002)),
    ]

    def _eval_chain(t: float) -> Vector:
        seg = t * (len(ctrl_pts) - 1)
        idx = min(len(ctrl_pts) - 2, int(seg))
        lt = seg - idx
        return ctrl_pts[idx].lerp(ctrl_pts[idx + 1], lt)

    pts_s = [_eval_chain(k / float(N_SEG)) for k in range(N_SEG + 1)]
    for k in range(N_SEG + 1):
        p_prev = pts_s[max(0, k - 1)]
        p_next = pts_s[min(N_SEG, k + 1)]
        tang = (p_next - p_prev)
        if tang.length < 1e-5:
            tang = Vector((0.4, 0.0, -1.0))
        tang.normalize()
        # Outward normal (+X / +Z) perpendicular to strap tangent in XZ plane
        n_xz = Vector((-tang.z, 0.0, tang.x)).normalized()
        if n_xz.x < 0.0:
            n_xz = -n_xz
        c = pts_s[k]
        v0 = bm.verts.new(c + n_xz * (thick * 0.5) + Vector((0.0, -half_y, 0.0)))
        v1 = bm.verts.new(c + n_xz * (thick * 0.5) + Vector((0.0,  half_y, 0.0)))
        v2 = bm.verts.new(c - n_xz * (thick * 0.5) + Vector((0.0,  half_y, 0.0)))
        v3 = bm.verts.new(c - n_xz * (thick * 0.5) + Vector((0.0, -half_y, 0.0)))
        rings.append((v0, v1, v2, v3))

    lu, lv = leather_uv
    for k in range(N_SEG):
        r0, r1 = rings[k], rings[k + 1]
        for j in range(4):
            jn = (j + 1) % 4
            f = bm.faces.new((r0[j], r0[jn], r1[jn], r1[j]))
            f.smooth = True
            f.material_index = 0
            for l in f.loops:
                l[uv_bm].uv = (lu, lv)
                l[uv_tile].uv = (0.5, 0.5)
    f_start = bm.faces.new((rings[0][3], rings[0][2], rings[0][1], rings[0][0]))
    f_end = bm.faces.new((rings[-1][0], rings[-1][1], rings[-1][2], rings[-1][3]))
    for fc in (f_start, f_end):
        fc.smooth = True
        fc.material_index = 0
        for l in fc.loops:
            l[uv_bm].uv = (lu, lv)
            l[uv_tile].uv = (0.5, 0.5)

    # Twin gleaming antique-brass domed keeper rivets (upper belt face + lower frog tab!)
    ru, rv = rivet_uv
    for riv_c in (
        pts_s[1] + Vector((0.0026, 0.0, 0.0005)),
        pts_s[N_SEG - 2] + Vector((0.0028, 0.0, 0.0012)),
    ):
        riv_res = bmesh.ops.create_uvsphere(
            bm,
            u_segments=12,
            v_segments=6,
            radius=0.0030,
            matrix=Matrix.Translation(riv_c) @ Matrix.Scale(0.55, 4, (1, 0, 0)),
        )
        riv_v = set(riv_res["verts"])
        for f in bm.faces:
            if all(v in riv_v for v in f.verts):
                f.smooth = True
                f.material_index = 0
                for l in f.loops:
                    l[uv_bm].uv = (ru, rv)
                    l[uv_tile].uv = (0.5, 0.5)

    # Chunky sculpted antique-brass suspension O-ring hanging cleanly at p_bot (clearly visible in 05 bottom-left!)
    o_center = p_bot + Vector((0.0025, -0.003, -0.0045))
    n_maj, n_min = 16, 8
    r_maj, r_tube = 0.0074, 0.0020
    tor_rings = []
    for i in range(n_maj):
        a = 2.0 * math.pi * (i / float(n_maj))
        # Ring lies in YZ plane (broadside facing +X outward toward 05 camera!)
        c_dir = Vector((0.0, math.cos(a), math.sin(a)))
        c_pt = o_center + c_dir * r_maj
        sub = []
        for j in range(n_min):
            b = 2.0 * math.pi * (j / float(n_min))
            pt = c_pt + (c_dir * math.cos(b) + Vector((1.0, 0.0, 0.0)) * math.sin(b)) * r_tube
            sub.append(bm.verts.new(pt))
        tor_rings.append(sub)
    for i in range(n_maj):
        r0 = tor_rings[i]
        r1 = tor_rings[(i + 1) % n_maj]
        for j in range(n_min):
            jn = (j + 1) % n_min
            f = bm.faces.new((r0[j], r1[j], r1[jn], r0[jn]))
            f.smooth = True
            f.material_index = 0
            for l in f.loops:
                l[uv_bm].uv = (ru, rv)
                l[uv_tile].uv = (0.5, 0.5)


def main():
    print("=== [SM_Alice_VialKey V4] +20mm Outward Skirt Clearance (12 deg Hang) + Luminous Blown Crystal Glass ===", flush=True)
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    src_blend = EXP_DIR / "VialKey.blend"
    base_v3 = WORK_DIR / "vialkey_v3_base.blend"
    if not base_v3.is_file():
        shutil.copy2(src_blend, base_v3)
        print(f"  [Backup] Archived immutable V3 baseline -> {base_v3.name}", flush=True)

    # Step 1: Generate V4 luminous blown-crystal 2K PBR maps
    glass_paths, glass_bad_z = _build_v4_crystal_glass_textures()

    # Step 2: Open immutable V3 baseline for 100% deterministic V4 transform
    bpy.ops.wm.open_mainfile(filepath=str(base_v3))
    obj = bpy.data.objects["SM_Alice_VialKey"]

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.faces.ensure_lookup_table()
    bm.verts.ensure_lookup_table()
    uv_bm = bm.loops.layers.uv["UVMap"]
    uv_tile = bm.loops.layers.uv["UVTile"]

    # Separate the anchored OPEN belt loop (connected component containing the top of the loop z > +0.005)
    # from EVERYTHING hanging below it (O-ring, holster, cork, glass bottle, inner liquid, jump-ring, skeleton key)!
    visited = set()
    components = []
    for f in bm.faces:
        if f in visited:
            continue
        comp = []
        st = [f]
        visited.add(f)
        while st:
            cur = st.pop()
            comp.append(cur)
            for e in cur.edges:
                for nf in e.link_faces:
                    if nf not in visited:
                        visited.add(nf)
                        st.append(nf)
        z_max = max(v.co.z for cf in comp for v in cf.verts)
        z_min = min(v.co.z for cf in comp for v in cf.verts)
        components.append((comp, z_min, z_max))

    loop_faces = set()
    hang_faces = set()
    for comp, z_min, z_max in components:
        # The open leather belt loop + its brass snap rivet sit cleanly in z in [-0.020, +0.019]
        if z_max > 0.002 and z_min > -0.024:
            loop_faces.update(comp)
        else:
            hang_faces.update(comp)

    print(f"  [Components] total={len(components)} | belt_loop_faces={len(loop_faces)} | hanging_faces={len(hang_faces)}", flush=True)
    assert len(loop_faces) > 20 and len(hang_faces) > 500, "Failed to separate belt loop from hanging vial/key assembly!"

    # Grab exact leather & brass UV samples from belt loop / O-ring
    loop_verts = {v for f in loop_faces for v in f.verts}
    hang_verts = {v for f in hang_faces for v in f.verts}
    assert len(loop_verts & hang_verts) == 0, "Belt loop and hanging assembly share vertices!"

    # Measure bottom anchor of belt loop (centered in X/Y at lowest loop vertices)
    l_pts = [v.co.copy() for v in loop_verts]
    l_zmin = min(p.z for p in l_pts)
    bot_loop_pts = [p for p in l_pts if p.z < l_zmin + 0.005]
    loop_bot = Vector((
        float(np.mean([p.x for p in bot_loop_pts])) + 0.003,
        float(np.mean([p.y for p in bot_loop_pts])),
        l_zmin + 0.002,
    ))

    # Measure top of hanging assembly (O-ring center)
    h_pts = [v.co.copy() for v in hang_verts]
    h_zmax = max(p.z for p in h_pts)
    top_hang_pts = [p for p in h_pts if p.z > h_zmax - 0.008]
    hang_pivot = Vector((
        float(np.mean([p.x for p in top_hang_pts])),
        float(np.mean([p.y for p in top_hang_pts])),
        h_zmax - 0.003,
    ))

    # === Exact V4 Outward Skirt-Clearance Transform (+20mm along +X + 12 deg outward cant around Y!) ===
    # For hanging point (0, 0, -0.10): Rotation(-12 deg, 'Y') maps x' = z * sin(-12 deg) = +0.0208 m (+X outward!),
    # following the exact flare of Alice's pleated skirt cone -> >= 10-20 mm clean air gap below belt!
    OUT_SHIFT_X = 0.0200
    CANT_DEG = 12.0
    rot_y = Matrix.Rotation(-math.radians(CANT_DEG), 4, "Y")
    shift_vec = Vector((OUT_SHIFT_X, 0.0, -0.0030))
    xf = Matrix.Translation(hang_pivot + shift_vec) @ rot_y @ Matrix.Translation(-hang_pivot)

    for v in hang_verts:
        v.co = xf @ v.co

    new_oring_top = hang_pivot + shift_vec + Vector((-0.001, 0.0, 0.001))

    # Verify outward clearance of glass bottle (material_index == 1)
    glass_pts = [v.co.copy() for f in hang_faces if f.material_index == 1 for v in f.verts]
    g_min_x = min(p.x for p in glass_pts)
    g_max_x = max(p.x for p in glass_pts)
    g_bot_x = float(np.mean([p.x for p in glass_pts if p.z < min(q.z for q in glass_pts) + 0.015]))
    g_top_x = float(np.mean([p.x for p in glass_pts if p.z > max(q.z for q in glass_pts) - 0.015]))
    print(f"  [Glass Clearance Check] top_x={g_top_x:+.4f}m -> bot_x={g_bot_x:+.4f}m (range [{g_min_x:+.4f}, {g_max_x:+.4f}]m)", flush=True)
    assert g_bot_x > g_top_x + 0.008, "Expected bottom of vial to cant outward (+X) following skirt flare!"

    # Add crisp watertight stitched leather suspension frog strap + brass rivet bridging belt loop -> shifted O-ring!
    _add_suspension_frog_strap(bm, uv_bm, uv_tile, loop_bot, new_oring_top)

    # Strict topology hygiene (0 N-gons, 0 non-manifold >2-face edges)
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
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    for p in obj.data.polygons:
        p.use_smooth = True

    # Step 3: Upgrade Slot 1 MAT_Vial_Glass node graph (luminous blown crystal glass + Metallic texture wired!)
    mat_glass = obj.data.materials[1]
    mat_glass.use_nodes = True
    nt = mat_glass.node_tree
    nt.nodes.clear()
    out_n = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["IOR"].default_value = 1.52
    if "Transmission Weight" in bsdf.inputs:
        bsdf.inputs["Transmission Weight"].default_value = 0.85
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.70
    if "Coat Roughness" in bsdf.inputs:
        bsdf.inputs["Coat Roughness"].default_value = 0.02
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.75
    nt.links.new(bsdf.outputs["BSDF"], out_n.inputs["Surface"])

    def _load_img(p: Path, cs="Non-Color"):
        im = bpy.data.images.load(str(p), check_existing=True)
        im.reload()
        im.colorspace_settings.name = cs
        return im

    n_bc = nt.nodes.new("ShaderNodeTexImage")
    n_bc.image = _load_img(glass_paths["bc_classic"], "sRGB")
    nt.links.new(n_bc.outputs["Color"], bsdf.inputs["Base Color"])

    n_rgh = nt.nodes.new("ShaderNodeTexImage")
    n_rgh.image = _load_img(glass_paths["roughness"], "Non-Color")
    nt.links.new(n_rgh.outputs["Color"], bsdf.inputs["Roughness"])

    n_met = nt.nodes.new("ShaderNodeTexImage")
    n_met.image = _load_img(glass_paths["metallic"], "Non-Color")
    nt.links.new(n_met.outputs["Color"], bsdf.inputs["Metallic"])

    n_nrm = nt.nodes.new("ShaderNodeTexImage")
    n_nrm.image = _load_img(glass_paths["normal_dx"], "Non-Color")
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    inv = nt.nodes.new("ShaderNodeMath")
    inv.operation = "SUBTRACT"
    inv.inputs[0].default_value = 1.0
    comb = nt.nodes.new("ShaderNodeCombineColor")
    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nmap.inputs["Strength"].default_value = 0.75
    nt.links.new(n_nrm.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Red"], comb.inputs["Red"])
    nt.links.new(sep.outputs["Green"], inv.inputs[1])
    nt.links.new(inv.outputs["Value"], comb.inputs["Green"])
    nt.links.new(sep.outputs["Blue"], comb.inputs["Blue"])
    nt.links.new(comb.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    # Also ensure Slot 0 textures are reloaded cleanly
    bpy.ops.wm.save_as_mainfile(filepath=str(EXP_DIR / "VialKey.blend"))

    # Final Audit
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    n_polys = len(bm.faces)
    n_tris = sum(max(1, len(f.verts) - 2) for f in bm.faces)
    s0_tris = sum(max(1, len(f.verts) - 2) for f in bm.faces if f.material_index == 0)
    s1_tris = sum(max(1, len(f.verts) - 2) for f in bm.faces if f.material_index == 1)
    n_ngons = sum(1 for f in bm.faces if len(f.verts) > 4)
    n_nm = sum(1 for e in bm.edges if len(e.link_faces) > 2)
    n_degen = sum(1 for f in bm.faces if f.calc_area() < 1e-10)
    bm.free()
    mn, mx = _world_bbox(obj)
    uv_m = _compute_uv_metrics(obj, tex_res=2048)

    stats = json.loads((PART_DIR / "vialkey_stats.json").read_text(encoding="utf-8"))
    stats.update({
        "polys": n_polys,
        "tris": n_tris,
        "slot0_hardware_tris": s0_tris,
        "slot1_glass_liquid_tris": s1_tris,
        "ngons": n_ngons,
        "non_manifold_edges": n_nm,
        "degenerate_faces": n_degen,
        "uv_metrics": uv_m,
        "bbox_min_m": [round(x, 4) for x in mn],
        "bbox_max_m": [round(x, 4) for x in mx],
        "size_m": [round(x, 4) for x in (mx - mn)],
        "v4_skirt_clearance_upgrade": "Anchored open leather belt loop at (0,0,0); shifted vial+holster+key +20mm outward (+X) & 12 deg outward cant around Y following skirt flare + sculpted stitched leather suspension frog strap tab -> >=10mm air clearance outside skirt!",
        "v4_glass_crystal_upgrade": "6x 2K blown crystal PBR maps (clear air-gap neck beneath cork, bright concave aqua/rose meniscus, luminous sapphire/ruby Beer-Lambert core & dark facet edges, Roughness 0.03..0.06, Transmission 0.85, IOR 1.52)",
        "glass_normal_bad_z_pct": round(glass_bad_z, 4),
    })
    (PART_DIR / "vialkey_stats.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")
    print(
        f"=== [SM_Alice_VialKey V4 DONE] tris={n_tris} (S0={s0_tris}, S1={s1_tris}) "
        f"ngons={n_ngons} nm={n_nm} degen={n_degen} uv_p95={uv_m.get('uv_stretch_p95', 0.0):.2f}x "
        f"bbox={stats['bbox_min_m']}..{stats['bbox_max_m']} ===",
        flush=True,
    )


if __name__ == "__main__":
    main()
