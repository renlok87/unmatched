"""Build, Dual-UV unwrap, 2K Cycles OptiX bake, and validate `SM_Alice_Scabbard` (`ASSET-ALICE-001`).

V4 Upgrade:
  - Stout broadsword proportions (0.594 m sheath, 6.2 cm x 3.24 cm throat tapering to V-notched brass chape)
  - Two crisp modeled stitched espresso-leather belt suspension frog straps + twin antique-brass D-rings & rivets
    extending ~6 cm upward cleanly from the upper brass locket collar to wrap around Alice's waist belt
  - Both Classic (`T_Scabbard_BC.png`) and JabberwockDark (`T_Scabbard_JabberwockDark_BC.png` obsidian leather + tarnished silver)

Outputs:
  - art/experiments/alice-swarm/parts/VorpalWeaponsProps/export/Scabbard.blend
  - art/experiments/alice-swarm/parts/VorpalWeaponsProps/export/textures/T_Scabbard_{BC,JabberwockDark_BC,NormalDX,NormalGL,Roughness,Metallic,AO}.png
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from typing import List, Tuple

import bmesh
import bpy
from mathutils import Matrix, Vector

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from props_common import (  # noqa: E402
    EXPORT_DIR,
    WORK_DIR,
    MaterialSpecBuilder,
    assign_materials_preserve_indices,
    audit_mesh,
    bake_pbr_textures,
    dome_rivet,
    finalize_and_create,
    hex_to_linear_rgb,
    load_bible,
    load_image,
    loft,
    new_bm,
    reset_scene,
    save_clean_blend,
    unwrap_smart_dual_uv,
    wire_final_baked_materials,
)

MAT_SCABBARD = 0  # Sleek dark charcoal/espresso stitched leather sheath (#242124)
MAT_BRASS = 1     # Antique brass throat locket, ring bands, suspension loop, rivets, pointed chape
MAT_FROG = 2      # Dark saddle-brown leather suspension frog strap cuff (#422A1B)

CANT_DEG = 12.0  # Gentle natural backward hang angle (+Y is Alice's back)


def _sheath_half_dims(z: float) -> Tuple[float, float]:
    """Return (half_thick_X, half_width_Y) in straight scabbard coordinates for z in [-0.538, +0.056].
    V3 stout broadsword proportions (length 0.590 m, 1.45x stouter cross-section matching alice-front/side/back.png):
      - Throat: thickness 3.24 cm (hx=0.0162), width 6.20 cm (hy=0.0310)
      - Chape collar: thickness 2.20 cm (hx=0.0110), width 3.90 cm (hy=0.0195) -> tapered pointed brass finial."""
    t = max(0.0, min(1.0, (0.056 - z) / (0.056 - (-0.538))))  # 0 at mouth, 1 at tip (total L = 0.594 m)
    if t <= 0.78:
        u = t / 0.78
        hx = 0.0162 * (1.0 - 0.32 * u)
        hy = 0.0310 * (1.0 - 0.37 * u)
    else:
        u = (t - 0.78) / 0.22
        hx = 0.0110 * ((1.0 - 0.84 * u**1.4) ** 0.7)
        hy = 0.0195 * ((1.0 - 0.87 * u**1.45) ** 0.75)
    return max(0.0020, hx), max(0.0024, hy)


def _oval_hex_ring(hx: float, hy: float, z: float, seg: int = 20, welt_boost: float = 0.0008,
                   z_scallop_amp: float = 0.0) -> List[Vector]:
    """Slightly faceted oval-hexagonal cross-section (flat faces +/-X, edges +/-Y)."""
    pts = []
    for i in range(seg):
        ph = 2.0 * math.pi * i / seg
        cx = math.cos(ph)
        sy = math.sin(ph)
        # Superellipse-like sleek scabbard profile (fuller along flat faces, crisper along ±Y edges)
        sx = math.copysign(abs(cx) ** 0.86, cx) * hx
        py = math.copysign(abs(sy) ** 0.94, sy) * hy
        # Subtle stitched leather welt seam along +Y back edge
        if sy > 0.85:
            py += welt_boost * ((sy - 0.85) / 0.15)
        # Optional V-scallop along Z (dips on flat ±X faces where |cx| is high, peaks at ±Y edges!)
        dz = z_scallop_amp * (1.0 - 2.0 * abs(cx) ** 1.25)
        pts.append(Vector((sx, py, z + dz)))
    return pts


def build_sheath_body(bm: bmesh.types.BMesh) -> None:
    """Build stout matte dark stitched leather sheath body (0.59 m total) with real hollowed recessed mouth opening."""
    seg = 20
    z_list = [
        0.050, 0.028, 0.005, -0.030, -0.075, -0.125, -0.180, -0.235,
        -0.290, -0.345, -0.395, -0.435, -0.455,
    ]
    rings = []
    hx_m, hy_m = _sheath_half_dims(0.050)
    rings.append(_oval_hex_ring(hx_m * 0.56, hy_m * 0.78, 0.022, seg=seg, welt_boost=0.0))
    rings.append(_oval_hex_ring(hx_m * 0.62, hy_m * 0.82, 0.047, seg=seg, welt_boost=0.0))
    rings.append(_oval_hex_ring(hx_m * 0.88, hy_m * 0.94, 0.0525, seg=seg, welt_boost=0.0))
    for z in z_list:
        hx, hy = _sheath_half_dims(z)
        rings.append(_oval_hex_ring(hx, hy, z, seg=seg, welt_boost=0.0011))
    loft(bm, rings, MAT_SCABBARD, cap0=True, cap1=True, closed=True, sharp_deg=38)


def build_throat_locket(bm: bmesh.types.BMesh) -> None:
    """Build sculpted antique-brass throat locket collar (z = +0.012 .. +0.058) with flared mouth lip,
    two decorative raised molding rings, and side suspension ring loop."""
    seg = 20
    # Locket stations: (z, radial_offset_m)
    # Recessed hollow inner lip wraps cleanly into mouth so brass rim frames the dark leather slot!
    stations = [
        (0.044, -0.0032),  # tucked cleanly inside mouth slot
        (0.055, -0.0022),  # inner brass lip
        (0.0585, 0.0010),  # rounded top mouth crest
        (0.0565, 0.0032),  # flared rolled outer rim lip
        (0.0525, 0.0024),
        (0.0500, 0.0014),  # recess below lip
        (0.0470, 0.0028),  # upper decorative ring band
        (0.0445, 0.0014),
        (0.0220, 0.0014),  # sculpted brass filigree collar wall
        (0.0190, 0.0027),  # lower decorative ring band
        (0.0160, 0.0027),
        (0.0135, 0.0012),
        (0.0115, -0.0005),  # tucked snugly against sheath
    ]
    rings = []
    for z, dr in stations:
        hx, hy = _sheath_half_dims(min(0.056, z))
        rings.append(_oval_hex_ring(hx + dr, hy + dr, z, seg=seg, welt_boost=0.0))
    loft(bm, rings, MAT_BRASS, cap0=True, cap1=True, closed=True, sharp_deg=32)

    # Twin sculpted antique-brass suspension eyelet lugs + hanging D-rings on front (-Y) AND rear (+Y) edges of locket
    hx0, hy0 = _sheath_half_dims(0.034)
    for sy_lug in (-1.0, 1.0):
        lug_center = Vector((0.0, sy_lug * (hy0 + 0.0018), 0.034))
        lug_rings = []
        for dy, rad in ((-0.002 * sy_lug, 0.0048), (0.0028 * sy_lug, 0.0044), (0.0060 * sy_lug, 0.0032)):
            ring = []
            for k in range(8):
                a = 2 * math.pi * k / 8
                ring.append(lug_center + Vector((math.cos(a) * rad, dy, math.sin(a) * rad)))
            if sy_lug < 0:
                ring.reverse()
            lug_rings.append(ring)
        loft(bm, lug_rings, MAT_BRASS, cap0=True, cap1=True, closed=True, sharp_deg=36)

        # Antique-brass suspension D-ring anchored cleanly into each locket eyelet (lying in YZ plane)
        rc = lug_center + Vector((0.0, sy_lug * 0.0095, 0.004))
        _add_brass_d_ring(bm, rc, radius=0.0085, tube_r=0.0019, n_maj=14, n_min=6)


def _add_brass_d_ring(bm: bmesh.types.BMesh, center: Vector, radius: float = 0.0115, tube_r: float = 0.0021,
                      n_maj: int = 16, n_min: int = 6) -> None:
    """Sculpted antique-brass D-ring lying in the YZ plane (flat bar at bottom, rounded arch at top)."""
    ring_pts: List[Tuple[Vector, Vector]] = []
    # Trace closed D-loop in YZ plane around `center`
    for i in range(n_maj):
        t = i / n_maj
        if t < 0.30:
            # Straight lower crossbar
            u = t / 0.30
            py = -radius + 2.0 * radius * u
            pz = -radius * 0.55
            out = Vector((0.0, 0.0, -1.0))
        else:
            # Smooth upper semicircular D-arch
            u = (t - 0.30) / 0.70
            ang = -0.18 * math.pi + u * 1.36 * math.pi
            py = math.cos(ang) * radius
            pz = math.sin(ang) * radius * 0.92 + radius * 0.05
            out = Vector((0.0, math.cos(ang), math.sin(ang))).normalized()
        ring_pts.append((center + Vector((0.0, py, pz)), out))

    side_dir = Vector((1.0, 0.0, 0.0))
    verts = []
    for c_pt, out_dir in ring_pts:
        sec = []
        for j in range(n_min):
            ph = 2.0 * math.pi * j / n_min
            sec.append(bm.verts.new(c_pt + out_dir * (math.cos(ph) * tube_r) + side_dir * (math.sin(ph) * tube_r)))
        verts.append(sec)
    for i in range(n_maj):
        ni = (i + 1) % n_maj
        for j in range(n_min):
            nj = (j + 1) % n_min
            f = bm.faces.new((verts[i][j], verts[ni][j], verts[ni][nj], verts[i][nj]))
            f.material_index = MAT_BRASS


def _build_suspension_strap(
    bm: bmesh.types.BMesh,
    y_base: float,
    y_top: float,
    z_d_ring: float,
    z_crest: float,
    x_inner: float,
    half_width: float = 0.0095,
    half_thick: float = 0.0024,
) -> None:
    """Build one crisp stitched espresso-leather belt suspension strap extending ~6 cm upward
    from the upper brass locket D-ring to wrap cleanly around Alice's waist belt (open belt tunnel + brass rivets)."""
    # Strap wraps around the top arch of the brass D-ring at (0, y_base, z_d_ring), rises smoothly upward & gently
    # inward toward +X (Alice's waist belt), arches cleanly over the waist belt at z=z_crest, and loops back down
    # to rivet neatly onto itself above the D-ring!
    # Centerline points: (x, y, z)
    pts_3d = [
        Vector((0.000, y_base, z_d_ring - 0.002)),       # tucked cleanly around D-ring top bar
        Vector((0.002, y_base * 0.96, z_d_ring + 0.009)),
        Vector((0.004, y_base * 0.88 + y_top * 0.12, z_d_ring + 0.028)),  # rising clearly beside/above locket!
        Vector((0.006, y_base * 0.55 + y_top * 0.45, z_d_ring + 0.050)),
        Vector((0.008, y_top, z_crest - 0.004)),         # front shoulder of belt arch
        Vector((x_inner * 0.52, y_top, z_crest)),        # smooth rounded crest over Alice's waist belt (~6 cm above locket!)
        Vector((x_inner, y_top, z_crest - 0.005)),       # back shoulder behind waist belt
        Vector((x_inner + 0.001, y_top, z_crest - 0.028)),  # back leg behind belt
        Vector((x_inner * 0.65, y_base * 0.45 + y_top * 0.55, z_d_ring + 0.032)),
        Vector((0.009, y_base * 0.92, z_d_ring + 0.012)),
        Vector((0.005, y_base, z_d_ring + 0.004)),       # riveted back onto front leg right above D-ring
    ]
    strap_rings = []
    for idx, p in enumerate(pts_3d):
        if idx == 0:
            tan = (pts_3d[1] - pts_3d[0]).normalized()
        elif idx == len(pts_3d) - 1:
            tan = (pts_3d[-1] - pts_3d[-2]).normalized()
        else:
            tan = (pts_3d[idx + 1] - pts_3d[idx - 1]).normalized()
        # Strap width vector stays primarily along Y (facing outward along -X/+X on outer/inner faces)
        w_dir = Vector((0.0, 1.0, 0.0))
        t_dir = w_dir.cross(tan)
        if t_dir.length < 1e-5:
            t_dir = Vector((1.0, 0.0, 0.0))
        else:
            t_dir.normalize()
        # Re-orthogonalize width direction cleanly
        w_dir = tan.cross(t_dir).normalized()
        hw = half_width
        th = half_thick
        # 6-point chamfered stitched leather cross-section
        ring = [
            p + t_dir * th - w_dir * (hw * 0.90),
            p + t_dir * th + w_dir * (hw * 0.90),
            p + w_dir * hw,
            p - t_dir * th + w_dir * (hw * 0.90),
            p - t_dir * th - w_dir * (hw * 0.90),
            p - w_dir * hw,
        ]
        strap_rings.append(ring)
    loft(bm, strap_rings, MAT_FROG, cap0=True, cap1=True, closed=True, sharp_deg=40)

    # 2 crisp domed antique-brass keeper rivets clamping the strap fold right above the D-ring!
    riv_z = z_d_ring + 0.015
    riv_y = y_base * 0.94
    dome_rivet(bm, Vector((-0.001, riv_y, riv_z)), Vector((-1.0, 0.0, 0.0)),
               MAT_BRASS, r=0.0026, h=0.0018, seg=8, sink=0.0009)
    dome_rivet(bm, Vector((0.001, riv_y, riv_z + 0.011)), Vector((-1.0, 0.0, 0.0)),
               MAT_BRASS, r=0.0026, h=0.0018, seg=8, sink=0.0009)


def build_frog_strap_cuff(bm: bmesh.types.BMesh) -> None:
    """Build dark espresso-leather frog cuff centered near z=0.000 + TWO crisp stitched leather
    belt suspension frog straps extending ~6 cm upward cleanly from the upper brass locket D-rings
    to wrap around Alice's waist belt."""
    seg = 20
    # 1. Thick wrapped stitched leather frog cuff (z = -0.044 .. +0.015), beveled upper & lower edges
    stations = [
        (0.0155, -0.0002),
        (0.0135, 0.0034),
        (0.0090, 0.0040),
        (-0.0150, 0.0042),
        (-0.0390, 0.0040),
        (-0.0430, 0.0032),
        (-0.0450, -0.0002),
    ]
    rings = []
    for z, dr in stations:
        hx, hy = _sheath_half_dims(z)
        rings.append(_oval_hex_ring(hx + dr, hy + dr, z, seg=seg, welt_boost=0.0004))
    loft(bm, rings, MAT_FROG, cap0=True, cap1=True, closed=True, sharp_deg=38)

    # 2. Twin stitched espresso-leather belt suspension straps rising ~6 cm cleanly above the upper brass locket collar!
    # Front strap (-Y locket D-ring) & Rear strap (+Y locket D-ring) -> arches rise to z=+0.114 / +0.110 m (~6 cm above locket!)
    _, hy0 = _sheath_half_dims(0.034)
    y_ring = hy0 + 0.0113
    # Front primary suspension strap (from front -Y locket D-ring up to waist belt)
    _build_suspension_strap(
        bm,
        y_base=-y_ring,
        y_top=-0.036,
        z_d_ring=0.044,
        z_crest=0.116,
        x_inner=0.022,
        half_width=0.0095,
        half_thick=0.0024,
    )
    # Rear secondary suspension strap (from rear +Y locket D-ring up to waist belt)
    _build_suspension_strap(
        bm,
        y_base=+y_ring,
        y_top=+0.036,
        z_d_ring=0.044,
        z_crest=0.112,
        x_inner=0.022,
        half_width=0.0095,
        half_thick=0.0024,
    )

    # 3. Crisp domed antique-brass rivets on outer (-X) & inner (+X) leather frog cuff faces
    for sx in (-1.0, 1.0):
        for rz, ry in ((0.001, -0.012), (0.001, 0.012), (-0.030, -0.011), (-0.030, 0.011)):
            hx, hy = _sheath_half_dims(rz)
            yn = min(0.92, abs(ry) / max(1e-4, hy + 0.0040))
            xn = (max(0.0, 1.0 - yn**2)) ** 0.5
            px = sx * (hx + 0.0040) * (xn ** 0.86)
            nrm = Vector((sx, ry * 0.35, 0.0)).normalized()
            dome_rivet(bm, Vector((px, ry, rz)), nrm, MAT_BRASS, r=0.0030, h=0.0020, seg=8, sink=0.0010)


def build_tip_chape(bm: bmesh.types.BMesh) -> None:
    """Build stout elongated pointed antique-brass tip chape (z = -0.415 .. -0.538) with signature
    V-notched/scalloped upper molding rim & smooth teardrop pointed finial matching alice-side.png 1:1."""
    seg = 20
    chape_stations = [
        (-0.415, -0.0006, 0.0115),  # tucked cleanly into leather sheath
        (-0.418, 0.0026, 0.0120),   # raised rolled gothic collar molding lip
        (-0.423, 0.0028, 0.0120),
        (-0.428, 0.0015, 0.0105),   # sleek stout brass chape body starts
        (-0.450, 0.0015, 0.0055),
        (-0.476, 0.0015, 0.0020),
        (-0.500, 0.0014, 0.0000),
        (-0.518, 0.0013, 0.0000),   # slight acorn-teardrop swell before final point
        (-0.528, 0.0018, 0.0000),
        (-0.534, 0.0006, 0.0000),
    ]
    rings = []
    for z, dr, sc_amp in chape_stations:
        hx, hy = _sheath_half_dims(z)
        rings.append(_oval_hex_ring(max(0.0014, hx + dr), max(0.0018, hy + dr), z,
                                    seg=seg, welt_boost=0.0, z_scallop_amp=sc_amp))
    # Smooth pointed brass finial tip at z = -0.538 (total sheath length = 0.594 m!)
    rings.append([Vector((0.0, 0.0, -0.538))])
    loft(bm, rings, MAT_BRASS, cap0=True, cap1=False, closed=True, sharp_deg=32)


# ----------------------------------------------------------------------------- Baking Shaders
def build_scabbard_bake_materials(obj: bpy.types.Object) -> List[MaterialSpecBuilder]:
    bible = load_bible()
    mats_spec = bible["materials"]
    locket_fil_img = load_image(WORK_DIR / "scabbard_locket_filigree.png", non_color=True)

    builders: List[MaterialSpecBuilder] = []
    bake_mats: List[bpy.types.Material] = []

    # ---------------- Slot 0: MAT_Scabbard_Leather (Lifted warm charcoal-espresso #2E2624 + crisp Leather030 pebble grain + burnishing + saddle-stitching!)
    m_scab = bpy.data.materials.new("MAT_Scabbard_Leather_Bake")
    bake_mats.append(m_scab)
    bs = MaterialSpecBuilder(m_scab)
    base_s, rough_s, met_s, nrm_s = bs.cc0_pbr_inputs(
        "leather_dark",
        "#2E2624",  # Lifted warm charcoal-espresso leather so pebble grain & craft read clearly in UE5!
        (0.45, 0.68),
        metallic=0.0,
        tile_scale_m=0.085,
        albedo_variation=0.46,
        micro_bump_strength=0.68,
        micro_bump_dist=0.0014,
    )
    tc_s = bs.node("ShaderNodeTexCoord")
    sep_s = bs.node("ShaderNodeSeparateXYZ")
    bs.link(tc_s.outputs["Object"], sep_s.inputs["Vector"])
    sx_o, sy_o, sz_o = sep_s.outputs["X"], sep_s.outputs["Y"], sep_s.outputs["Z"]

    # Warm burnished edge sheen along +/-Y longitudinal sheath seams (geometric curvature + |y| rim)
    geo_s = bs.node("ShaderNodeNewGeometry")
    edge_burnish = bs.math("MULTIPLY", bs.math("SUBTRACT", geo_s.outputs["Pointiness"], 0.506, clamp=True), 7.5, clamp=True)

    # Fine recessed saddle-stitching seam running cleanly along the front & back sheath welt edges!
    # Two parallel stitch lines near |x| ~ 0.0052 along the stout back (+Y) welt seam
    stitch_band = bs.math(
        "MULTIPLY",
        bs.math("GREATER_THAN", sy_o, 0.013),
        bs.math("LESS_THAN", bs.math("ABSOLUTE", bs.math("SUBTRACT", bs.math("ABSOLUTE", sx_o), 0.0052)), 0.0012),
    )
    # Alternating stitch dashes along Z every 7.5 mm
    z_dash = bs.math("FRACT", bs.math("MULTIPLY", sz_o, 1.0 / 0.0075))
    dash_on = bs.math("MULTIPLY", bs.math("GREATER_THAN", z_dash, 0.18), bs.math("LESS_THAN", z_dash, 0.78))
    stitch_mask = bs.math("MULTIPLY", stitch_band, dash_on)
    # Recessed stitch channel groove along entire stitch line
    stitch_groove = bs.math("MULTIPLY", stitch_band, bs.math("SUBTRACT", 1.0, bs.math("MULTIPLY", dash_on, 0.5)))

    # Raised linen thread + recessed groove height
    stitch_h = bs.math("ADD", 0.5, bs.math("SUBTRACT", bs.math("MULTIPLY", stitch_mask, 0.45), bs.math("MULTIPLY", stitch_groove, 0.25)))
    st_bump = bs.node("ShaderNodeBump")
    st_bump.inputs["Strength"].default_value = 0.85
    st_bump.inputs["Distance"].default_value = 0.0011
    bs.link(stitch_h, st_bump.inputs["Height"])
    if nrm_s is not None:
        bs.link(nrm_s, st_bump.inputs["Normal"])
    bs.link(st_bump.outputs["Normal"], bs.bsdf.inputs["Normal"])

    # Darken inside the hollowed mouth cavity (z > 0.020 & near center)
    r_xy = bs.math("ADD", bs.math("MULTIPLY", sx_o, sx_o),
                   bs.math("MULTIPLY", bs.math("MULTIPLY", sy_o, 0.4),
                           bs.math("MULTIPLY", sy_o, 0.4)))
    in_cavity = bs.math("MULTIPLY", bs.math("GREATER_THAN", sz_o, 0.022),
                        bs.math("LESS_THAN", r_xy, 0.00010))

    burnish_rgb = hex_to_linear_rgb("#443732")  # warm burnished saddle edge
    thread_rgb = hex_to_linear_rgb("#6A5848")   # waxed dark-tan linen saddle stitch thread
    cavity_col = hex_to_linear_rgb("#0A090B")

    bc_s1 = bs.mix_color("MIX", bs.math("MULTIPLY", edge_burnish, 0.48, clamp=True), base_s, (*burnish_rgb, 1.0))
    bc_s2 = bs.mix_color("MIX", bs.math("MULTIPLY", stitch_mask, 0.85, clamp=True), bc_s1, (*thread_rgb, 1.0))
    bc_s = bs.mix_color("MIX", bs.math("MULTIPLY", in_cavity, 0.88, clamp=True), bc_s2, (*cavity_col, 1.0))

    # JabberwockDark sheath: deep obsidian leather (#1C1B1E) + silver-grey stitch thread
    bc_s_dark = bs.mix_color("MULTIPLY", 1.0, bc_s, (*hex_to_linear_rgb("#68646C"), 1.0))

    rgh_s1 = bs.math("SUBTRACT", rough_s, bs.math("MULTIPLY", edge_burnish, 0.12), clamp=True)
    rgh_s = bs.math("ADD", rgh_s1, bs.math("MULTIPLY", in_cavity, 0.24), clamp=True)
    ao_s = bs.math("SUBTRACT", 1.0, bs.math("MAXIMUM", bs.math("MULTIPLY", in_cavity, 0.65), bs.math("MULTIPLY", stitch_groove, 0.35)), clamp=True)
    bs.sockets = {"bc": bc_s, "bc_dark": bc_s_dark, "roughness": rgh_s, "metallic": met_s, "ao_mult": ao_s}
    builders.append(bs)

    # ---------------- Slot 1: MAT_Brass_Antique (Tarnished Victorian Brass #9C7C42 matching V3 Vorpal Blade!)
    m_br = bpy.data.materials.new("MAT_Brass_Antique_Bake")
    bake_mats.append(m_br)
    bb = MaterialSpecBuilder(m_br)
    base_b, rough_b, met_b, nrm_b = bb.cc0_pbr_inputs(
        "bronze_antique",
        "#9C7C42",  # Tarnished antique Victorian brass matching V3 Vorpal Blade!
        (0.30, 0.46),
        metallic=0.88,
        tile_scale_m=0.14,
        albedo_variation=0.32,
        micro_bump_strength=0.22,
        micro_bump_dist=0.0008,
    )
    tc_b = bb.node("ShaderNodeTexCoord")
    sep_b = bb.node("ShaderNodeSeparateXYZ")
    bb.link(tc_b.outputs["Object"], sep_b.inputs["Vector"])
    bx, by, bz = sep_b.outputs["X"], sep_b.outputs["Y"], sep_b.outputs["Z"]
    phi_b = bb.math("ARCTAN2", by, bx)
    u_lock = bb.math("ADD", 0.5, bb.math("DIVIDE", phi_b, math.pi))
    v_lock = bb.math("DIVIDE", bb.math("SUBTRACT", bz, 0.021), 0.023)
    comb_l = bb.node("ShaderNodeCombineXYZ")
    bb.link(u_lock, comb_l.inputs["X"])
    bb.link(v_lock, comb_l.inputs["Y"])
    lfil = bb.node("ShaderNodeTexImage")
    lfil.image = locket_fil_img
    lfil.extension = "REPEAT"
    bb.link(comb_l.outputs["Vector"], lfil.inputs["Vector"])

    # Strictly apply locket filigree on the collar wall (not the side D-rings at |y| > 0.032)
    in_locket = bb.math(
        "MULTIPLY",
        bb.math("LESS_THAN", bb.math("ABSOLUTE", by), 0.0325),
        bb.math("MULTIPLY", bb.math("GREATER_THAN", bz, 0.0215), bb.math("LESS_THAN", bz, 0.0435)),
    )
    lh = bb.math("ADD", bb.math("SUBTRACT", 1.0, in_locket), bb.math("MULTIPLY", in_locket, lfil.outputs["Color"]))
    letch = bb.math("SUBTRACT", 1.0, lh, clamp=True)

    geo_b = bb.node("ShaderNodeNewGeometry")
    crease_b = bb.math("MULTIPLY", bb.math("SUBTRACT", 0.514, geo_b.outputs["Pointiness"], clamp=True), 7.5, clamp=True)
    edge_hi = bb.math("MULTIPLY", bb.math("SUBTRACT", geo_b.outputs["Pointiness"], 0.515, clamp=True), 4.5, clamp=True)
    patina = bb.math("MAXIMUM", bb.math("MULTIPLY", letch, 0.78), bb.math("MULTIPLY", crease_b, 0.68), clamp=True)

    lbump = bb.node("ShaderNodeBump")
    lbump.inputs["Strength"].default_value = 0.85
    lbump.inputs["Distance"].default_value = 0.0009
    bb.link(lh, lbump.inputs["Height"])
    if nrm_b is not None:
        bb.link(nrm_b, lbump.inputs["Normal"])
    bb.link(lbump.outputs["Normal"], bb.bsdf.inputs["Normal"])

    patina_rgb = hex_to_linear_rgb("#2C2214")
    hi_rgb = hex_to_linear_rgb("#BC9E62")
    bc_b1 = bb.mix_color("MIX", bb.math("MULTIPLY", edge_hi, 0.30, clamp=True), base_b, (*hi_rgb, 1.0))
    bc_b = bb.mix_color("MIX", patina, bc_b1, (*patina_rgb, 1.0))

    # JabberwockDark tarnished silver hardware (locket, twin D-rings, rivets, V-chape!)
    tarn_sil_rgb = hex_to_linear_rgb("#8E96A0")
    tarn_dk_rgb = hex_to_linear_rgb("#22262C")
    tarn_hi_rgb = hex_to_linear_rgb("#BEC6D0")
    lum_b = bb.node("ShaderNodeRGBToBW")
    bb.link(base_b, lum_b.inputs["Color"])
    sc_sil = bb.node("ShaderNodeVectorMath", operation="SCALE")
    sc_sil.inputs[0].default_value = tarn_sil_rgb
    bb.link(bb.math("ADD", 0.72, bb.math("MULTIPLY", lum_b.outputs["Val"], 0.65), clamp=True), sc_sil.inputs["Scale"])
    bc_bd1 = bb.mix_color("MIX", bb.math("MULTIPLY", edge_hi, 0.35, clamp=True), sc_sil.outputs["Vector"], (*tarn_hi_rgb, 1.0))
    bc_b_dark = bb.mix_color("MIX", patina, bc_bd1, (*tarn_dk_rgb, 1.0))

    rgh_b = bb.math("ADD", rough_b, bb.math("MULTIPLY", patina, 0.26), clamp=True)
    met_bf = bb.math("SUBTRACT", met_b, bb.math("MULTIPLY", patina, 0.26), clamp=True)
    bb.sockets = {"bc": bc_b, "bc_dark": bc_b_dark, "roughness": rgh_b, "metallic": met_bf, "ao_mult": bb.math("SUBTRACT", 1.0, bb.math("MULTIPLY", letch, 0.42), clamp=True)}
    builders.append(bb)

    # ---------------- Slot 2: MAT_Leather_Belt (Leather037 dark-brown frog cuff & rising hanger loop + perimeter saddle-stitching!)
    m_fr = bpy.data.materials.new("MAT_Leather_Belt_Bake")
    bake_mats.append(m_fr)
    bf = MaterialSpecBuilder(m_fr)
    f_spec = mats_spec["MAT_Leather_Belt"]
    base_f, rough_f, met_f, nrm_f = bf.cc0_pbr_inputs(
        "leather_saddle",
        "#482E1E",  # Rich warm saddle-brown leather with visible grain
        (0.45, 0.68),
        metallic=0.0,
        tile_scale_m=0.10,
        albedo_variation=0.40,
        micro_bump_strength=0.58,
        micro_bump_dist=0.0012,
    )
    tc_f = bf.node("ShaderNodeTexCoord")
    sep_f = bf.node("ShaderNodeSeparateXYZ")
    bf.link(tc_f.outputs["Object"], sep_f.inputs["Vector"])
    fx_o, fy_o, fz_o = sep_f.outputs["X"], sep_f.outputs["Y"], sep_f.outputs["Z"]

    # Crisp horizontal saddle-stitch borders along top (z=+0.009) & bottom (z=-0.039) of leather frog cuff!
    top_row = bf.math("LESS_THAN", bf.math("ABSOLUTE", bf.math("SUBTRACT", fz_o, 0.0085)), 0.0011)
    bot_row = bf.math("LESS_THAN", bf.math("ABSOLUTE", bf.math("SUBTRACT", fz_o, -0.0385)), 0.0011)
    cuff_stitch_band = bf.math("MULTIPLY", bf.math("LESS_THAN", fz_o, 0.020), bf.math("MAXIMUM", top_row, bot_row))
    y_dash = bf.math("FRACT", bf.math("MULTIPLY", fy_o, 1.0 / 0.0065))
    cuff_dash = bf.math("MULTIPLY", bf.math("GREATER_THAN", y_dash, 0.20), bf.math("LESS_THAN", y_dash, 0.78))
    frog_stitch = bf.math("MULTIPLY", cuff_stitch_band, cuff_dash)

    # Fine edge saddle-stitching running up BOTH twin espresso-leather suspension straps (z in [0.048, 0.105])
    # Each strap sits centered near |y| ~ 0.038 with width 1.9 cm -> stitch borders near |y| ~ 0.0315 & 0.0455
    in_straps = bf.math("MULTIPLY", bf.math("GREATER_THAN", fz_o, 0.048), bf.math("LESS_THAN", fz_o, 0.104))
    abs_fy = bf.math("ABSOLUTE", fy_o)
    st_inner = bf.math("LESS_THAN", bf.math("ABSOLUTE", bf.math("SUBTRACT", abs_fy, 0.0315)), 0.0010)
    st_outer = bf.math("LESS_THAN", bf.math("ABSOLUTE", bf.math("SUBTRACT", abs_fy, 0.0450)), 0.0010)
    strap_edge = bf.math("MULTIPLY", in_straps, bf.math("MAXIMUM", st_inner, st_outer))
    lz_dash = bf.math("FRACT", bf.math("MULTIPLY", fz_o, 1.0 / 0.0065))
    loop_stitch = bf.math("MULTIPLY", strap_edge, bf.math("MULTIPLY", bf.math("GREATER_THAN", lz_dash, 0.20), bf.math("LESS_THAN", lz_dash, 0.78)))
    all_f_stitch = bf.math("MAXIMUM", frog_stitch, loop_stitch)

    fbump = bf.node("ShaderNodeBump")
    fbump.inputs["Strength"].default_value = 0.80
    fbump.inputs["Distance"].default_value = 0.0009
    bf.link(bf.math("ADD", 0.5, bf.math("MULTIPLY", all_f_stitch, 0.42)), fbump.inputs["Height"])
    if nrm_f is not None:
        bf.link(nrm_f, fbump.inputs["Normal"])
    bf.link(fbump.outputs["Normal"], bf.bsdf.inputs["Normal"])

    geo_f = bf.node("ShaderNodeNewGeometry")
    worn_edge = bf.math("MULTIPLY", bf.math("SUBTRACT", geo_f.outputs["Pointiness"], 0.516, clamp=True), 3.8, clamp=True)
    worn_rgb = hex_to_linear_rgb("#62422C")
    stitch_tan_rgb = hex_to_linear_rgb("#8F7454")
    bc_f1 = bf.mix_color("MIX", bf.math("MULTIPLY", worn_edge, 0.28, clamp=True), base_f, (*worn_rgb, 1.0))
    bc_f = bf.mix_color("MIX", bf.math("MULTIPLY", all_f_stitch, 0.82, clamp=True), bc_f1, (*stitch_tan_rgb, 1.0))

    # JabberwockDark obsidian-espresso leather straps & cuff
    bc_f_dark = bf.mix_color("MULTIPLY", 1.0, bc_f, (*hex_to_linear_rgb("#4C464E"), 1.0))
    bf.sockets = {"bc": bc_f, "bc_dark": bc_f_dark, "roughness": rough_f, "metallic": met_f, "ao_mult": None}
    builders.append(bf)
    assign_materials_preserve_indices(obj, bake_mats)
    return builders


def main() -> None:
    reset_scene()
    bm = new_bm()
    build_sheath_body(bm)
    build_throat_locket(bm)
    build_frog_strap_cuff(bm)
    build_tip_chape(bm)

    obj = finalize_and_create(bm, "SM_Alice_Scabbard", sharp_deg=34.0)
    # Build bake shaders in straight sheath space first, OR keep straight coords for baking then apply gentle cant?
    # Better: bake while straight (so locket z-band & mouth cavity math are 100% exact), THEN apply the +12 deg backward cant
    # to the mesh geometry (baked UVMap textures move 1:1 with the mesh vertices!).
    builders = build_scabbard_bake_materials(obj)
    unwrap_smart_dual_uv(obj, angle_deg=54.0, margin=0.004)

    report_straight = audit_mesh(obj, tex_res=2048, min_tris=1800, max_tris=3500)

    baked = bake_pbr_textures(
        obj,
        builders,
        prefix="Scabbard",
        res=2048,
        ao_distance=0.12,
        ao_samples=96,
        extra_bc_variants={"JabberwockDark": "bc_dark"},
        worker_name="weapons-props",
    )

    # Apply subtle natural backward cant (+12 deg around +X: bottom -Z swings toward +Y back of Alice)
    rot_m = Matrix.Rotation(math.radians(CANT_DEG), 4, "X")
    obj.data.transform(rot_m)
    obj.data.update()
    obj.location = (0.0, 0.0, 0.0)
    obj.rotation_euler = (0.0, 0.0, 0.0)
    obj.scale = (1.0, 1.0, 1.0)

    wire_final_baked_materials(
        obj,
        slot_names=["MAT_Scabbard_Leather", "MAT_Brass_Antique", "MAT_Leather_Belt"],
        baked=baked,
        specular_by_slot=[0.35, 0.62, 0.35],
        use_metallic_map=True,
    )

    report = audit_mesh(obj, tex_res=2048, min_tris=1800, max_tris=3500)
    blend_path = EXPORT_DIR / "Scabbard.blend"
    save_clean_blend(obj, blend_path)

    (WORK_DIR / "scabbard_audit.json").write_text(
        json.dumps({"audit": report, "cant_deg": CANT_DEG, "textures": {k: str(v) for k, v in baked.items()}}, indent=2),
        encoding="utf-8",
    )
    print("[Scabbard] DONE", flush=True)


if __name__ == "__main__":
    main()
