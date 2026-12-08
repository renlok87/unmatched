"""Build, Dual-UV unwrap, 4K Cycles OptiX bake, and validate `SM_Alice_VorpalBlade` (`ASSET-ALICE-001`).

Outputs:
  - art/experiments/alice-swarm/parts/VorpalWeaponsProps/export/VorpalBlade.blend
  - art/experiments/alice-swarm/parts/VorpalWeaponsProps/export/textures/T_Vorpal_{BC,JabberwockDark_BC,NormalDX,NormalGL,Roughness,Metallic,AO}.png
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from typing import List, Tuple

import bmesh
import bpy
from mathutils import Vector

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
    build_uv_tile,
    finalize_and_create,
    hex_to_linear_rgb,
    lathe_oval,
    load_bible,
    load_image,
    loft,
    new_bm,
    reset_scene,
    save_clean_blend,
    sweep_profile_xz,
    wire_final_baked_materials,
)

# Material slot indices
MAT_STEEL = 0
MAT_BRASS = 1
MAT_LEATHER = 2


# ----------------------------------------------------------------------------- geometry builders
def _blade_half_width(z: float) -> float:
    """Half-width along X for blade z in [0.090, 0.835]. Base width = 5.2 cm (0.026 m half-width)."""
    if z <= 0.135:
        return 0.0260
    if z <= 0.675:
        t = (z - 0.135) / (0.675 - 0.135)
        # Subtle graceful concave-to-linear broadsword taper
        return 0.0260 * (1.0 - t) + 0.0158 * t - 0.0010 * math.sin(math.pi * t)
    # Sharp spear-point ogive from z=0.675 to z=0.835
    u = max(0.0, min(1.0, (z - 0.675) / (0.835 - 0.675)))
    # Smooth ogive curve converging cleanly to razor point
    return 0.0158 * ((1.0 - u**1.65) ** 0.78)


def _blade_half_thick(z: float) -> float:
    """Spine half-thickness along Y for blade z in [0.090, 0.835]."""
    t = max(0.0, min(1.0, (z - 0.090) / (0.835 - 0.090)))
    if z <= 0.675:
        u = (z - 0.090) / (0.675 - 0.090)
        return 0.0046 * (1.0 - u) + 0.0025 * u
    u = (z - 0.675) / (0.835 - 0.675)
    return 0.0025 * (1.0 - u) + 0.00035 * u


def _fuller_params(z: float) -> Tuple[float, float]:
    """Return (fuller_half_width_x, fuller_depth_y) at blade station z.
    Fuller runs z = 0.108 .. 0.592 (~65% of 74 cm blade)."""
    z0, z1 = 0.108, 0.592
    if z <= z0 or z >= z1:
        return 0.0038, 0.0
    # Smooth onset near ricasso and sharp gothic lancet fade-out at z=0.592
    t = (z - z0) / (z1 - z0)
    hw_base = 0.0094 * (1.0 - 0.36 * t)
    if t < 0.04:
        env = math.sin(0.5 * math.pi * (t / 0.04))
    elif t > 0.90:
        u = (1.0 - t) / 0.10
        env = u**0.75
    else:
        env = 1.0
    depth = (0.00175 * (1.0 - 0.35 * t)) * env
    hw = max(0.0015, hw_base * (0.35 + 0.65 * env))
    return hw, depth


def build_blade(bm: bmesh.types.BMesh) -> None:
    """Build crisp diamond-beveled double-edged broadsword blade with deep central fuller along +Z."""
    z_stations = [
        0.090, 0.102, 0.112, 0.125, 0.145, 0.175, 0.215, 0.260, 0.310, 0.360,
        0.410, 0.460, 0.505, 0.545, 0.570, 0.585, 0.595, 0.615, 0.645, 0.675,
        0.705, 0.735, 0.765, 0.790, 0.812, 0.826,
    ]
    rings = []
    for z in z_stations:
        hw = _blade_half_width(z)
        ht = _blade_half_thick(z)
        fh, fd = _fuller_params(z)
        # Ensure fuller stays well inside blade bevels
        fh = min(fh, hw * 0.44)
        # Cutting edge micro-chamfer for crisp highlight & watertightness
        ey = min(0.00034, ht * 0.28)
        ex_in = max(fh + 0.0012, hw - 0.0014)

        # Y values along +Y face:
        # center (x=0): recessed by full fuller depth
        y_center = max(0.0009, ht - fd) if fd > 1e-5 else ht
        # mid fuller (x=0.62*fh): gentle concave floor
        y_fmid = max(0.0010, ht - fd * 0.82) if fd > 1e-5 else ht * 0.96
        # fuller shoulder ridge (x=fh): full ridge thickness (or diamond bevel shoulder above fuller)
        y_ridge = ht if fd > 1e-5 else ht * (1.0 - 0.85 * (fh / max(hw, 1e-5)))
        # mid primary bevel (between shoulder and edge)
        x_bev = 0.5 * (fh + ex_in)
        y_bev = 0.5 * (y_ridge + ey * 1.6)

        # 16-vertex closed ring ordered CCW around +Z (starting from +X edge, going +Y, -X, -Y)
        pts_2d = [
            (hw, ey),
            (x_bev, y_bev),
            (fh, y_ridge),
            (fh * 0.62, y_fmid),
            (0.0, y_center),
            (-fh * 0.62, y_fmid),
            (-fh, y_ridge),
            (-x_bev, y_bev),
            (-hw, ey),
            (-hw, -ey),
            (-x_bev, -y_bev),
            (-fh, -y_ridge),
            (-fh * 0.62, -y_fmid),
            (0.0, -y_center),
            (fh * 0.62, -y_fmid),
            (fh, -y_ridge),
            (x_bev, -y_bev),
            (hw, -ey),
        ]
        rings.append([Vector((px, py, z)) for px, py in pts_2d])

    # Razor spear-point pole at z = 0.835
    rings.append([Vector((0.0, 0.0, 0.835))])
    loft(bm, rings, MAT_STEEL, cap0=True, cap1=False, closed=True, sharp_deg=24)


def build_crossguard(bm: bmesh.types.BMesh) -> None:
    """Build ornate Victorian/Wonderland curved S-scroll antique-brass crossguard + central diamond escutcheon.

    Spans x in [-0.0975, +0.0975] (~0.195 m), z in [+0.066, +0.122], symmetrical across X and Y.
    """
    # 1. Central crossguard block (ecusson collar bridging grip to blade) — sleek V3 refined profile
    block_stations = [
        (0.065, 0.0175, 0.0112),
        (0.069, 0.0240, 0.0124),
        (0.078, 0.0272, 0.0128),
        (0.092, 0.0282, 0.0124),
        (0.100, 0.0268, 0.0114),
        (0.104, 0.0250, 0.0090),
    ]
    block_rings = []
    for z, hx, hy in block_stations:
        ch = 0.0026
        pts = [
            (hx, hy - ch),
            (hx - ch, hy),
            (-hx + ch, hy),
            (-hx, hy - ch),
            (-hx, -hy + ch),
            (-hx + ch, -hy),
            (hx - ch, -hy),
            (hx, -hy + ch),
        ]
        block_rings.append([Vector((px, py, z)) for px, py in pts])
    loft(bm, block_rings, MAT_BRASS, cap0=True, cap1=True, closed=True, sharp_deg=30)

    # 2. Central sculpted diamond/shield escutcheon overlapping the ricasso on BOTH +Y and -Y faces
    for sy in (1.0, -1.0):
        base_xz = [
            (0.000, 0.122),   # top gothic peak onto blade ricasso
            (0.013, 0.106),
            (0.0195, 0.088),  # right waist (refined slim elegance)
            (0.013, 0.071),
            (0.000, 0.063),   # bottom point dipping onto upper grip ferrule
            (-0.013, 0.071),
            (-0.0195, 0.088), # left waist
            (-0.013, 0.106),
        ]
        esc_layers = [
            (0.0036, 1.00),
            (0.0122, 1.00),
            (0.0148, 0.94),
            (0.0155, 0.80),
            (0.0144, 0.72),
        ]
        rings = []
        for y_off, sc in esc_layers:
            ring = []
            for px, pz in base_xz:
                sx = px * sc
                sz = 0.090 + (pz - 0.090) * sc
                ring.append(Vector((sx, sy * y_off, sz)))
            if sy < 0:
                ring.reverse()
            rings.append(ring)
        rings.append([Vector((0.0, sy * 0.0146, 0.090))])
        loft(bm, rings, MAT_BRASS, cap0=True, cap1=False, closed=True, sharp_deg=26)

    # 3. Symmetrical silky-smooth curved S-scroll quillons (V3: another ~12% slimmer graceful horns!)
    for sx in (1.0, -1.0):
        curve_pts: List[Vector] = []
        p0 = Vector((0.019, 0.0, 0.084))
        p1 = Vector((0.050, 0.0, 0.068))
        p2 = Vector((0.088, 0.0, 0.076))
        p3 = Vector((0.0910, 0.0, 0.104))
        for i in range(27):
            t = i / 26.0
            mt = 1.0 - t
            p = (mt**3) * p0 + 3 * (mt**2) * t * p1 + 3 * mt * (t**2) * p2 + (t**3) * p3
            curve_pts.append(Vector((sx * p.x, 0.0, p.z)))

        sc_x, sc_z = 0.0795, 0.1095
        r0 = math.hypot(0.0910 - sc_x, 0.104 - sc_z)
        ang0 = math.atan2(0.104 - sc_z, 0.0910 - sc_x)
        for i in range(1, 23):
            u = i / 22.0
            ang = ang0 + u * math.radians(248.0)
            r = r0 * (1.0 - 0.64 * u)
            px = sc_x + math.cos(ang) * r
            pz = sc_z + math.sin(ang) * r
            curve_pts.append(Vector((sx * px, 0.0, pz)))

        # V3 slimmer (-12%) chased gothic profile with crisp border beads & recessed scrollwork channel
        def quillon_profile(t: float, idx: int) -> List[Tuple[float, float]]:
            if t < 0.55:
                u = t / 0.55
                hu = 0.0091 * (1.0 - 0.34 * u)
                hv = 0.0082 * (1.0 - 0.36 * u)
            else:
                u = (t - 0.55) / 0.45
                hu = 0.0060 * (1.0 - 0.44 * u)
                hv = 0.0052 * (1.0 - 0.46 * u)
            if t > 0.90:
                swell = 1.0 + 0.22 * math.sin(math.pi * (t - 0.90) / 0.10)
                hu *= swell
                hv *= swell
            pts = [
                (hu, hv * 0.45),
                (hu * 0.82, hv),
                (hu * 0.40, hv * 0.88),
                (0.0, hv * 0.78),
                (-hu * 0.40, hv * 0.88),
                (-hu * 0.82, hv),
                (-hu, hv * 0.45),
                (-hu, -hv * 0.45),
                (-hu * 0.82, -hv),
                (-hu * 0.40, -hv * 0.88),
                (0.0, -hv * 0.78),
                (hu * 0.40, -hv * 0.88),
                (hu * 0.82, -hv),
                (hu, -hv * 0.45),
            ]
            if sx < 0:
                pts = [(-pu, pv) for pu, pv in pts]
                pts.reverse()
            return pts

        sweep_profile_xz(bm, curve_pts, quillon_profile, MAT_BRASS, cap0=True, cap1=True, sharp_deg=46)

        # Silky-smooth delicate inner gothic scroll bracket (slimmer 2.9mm bar)
        br_pts: List[Vector] = []
        bp0 = Vector((0.019, 0.0, 0.093))
        bp1 = Vector((0.042, 0.0, 0.096))
        bp2 = Vector((0.060, 0.0, 0.087))
        bp3 = Vector((0.070, 0.0, 0.077))
        for i in range(17):
            t = i / 16.0
            mt = 1.0 - t
            p = (mt**3) * bp0 + 3 * (mt**2) * t * bp1 + 3 * mt * (t**2) * bp2 + (t**3) * bp3
            br_pts.append(Vector((sx * p.x, 0.0, p.z)))

        def bracket_prof(t: float, idx: int) -> List[Tuple[float, float]]:
            r = 0.0029 * (1.0 - 0.34 * t)
            pts = [(r * math.cos(2 * math.pi * k / 8), r * math.sin(2 * math.pi * k / 8)) for k in range(8)]
            if sx < 0:
                pts = [(-pu, pv) for pu, pv in pts]
                pts.reverse()
            return pts

        sweep_profile_xz(bm, br_pts, bracket_prof, MAT_BRASS, cap0=True, cap1=True, sharp_deg=48)


def build_grip_and_ferrules(bm: bmesh.types.BMesh) -> None:
    """Build slender oval spiral-wrapped espresso leather grip (z = -0.068..+0.068, rx=0.0145, ry=0.0120)
    with sculpted 3D spiral wrap ribs and antique-brass top/bottom ferrules + spiral wire accents."""
    # Upper & lower turned antique-brass ferrules
    upper_ferrule = [
        (0.0148, 0.0124, 0.059),
        (0.0158, 0.0132, 0.061),
        (0.0156, 0.0130, 0.064),
        (0.0168, 0.0140, 0.0665),
        (0.0176, 0.0146, 0.069),
    ]
    lathe_oval(bm, upper_ferrule, Vector((0, 0, 0)), seg=20, mat=MAT_BRASS, cap0=True, cap1=True, sharp_deg=34)

    lower_ferrule = [
        (0.0142, 0.0118, -0.069),
        (0.0156, 0.0130, -0.0665),
        (0.0148, 0.0123, -0.0635),
        (0.0152, 0.0127, -0.061),
        (0.0142, 0.0118, -0.059),
    ]
    lathe_oval(bm, lower_ferrule, Vector((0, 0, 0)), seg=20, mat=MAT_BRASS, cap0=True, cap1=True, sharp_deg=34)

    # Sculpted spiral-wrapped leather grip (z = -0.060 .. +0.060)
    # 20 radial segments x 38 axial rings -> crisp diagonal leather band ribs + spiral seam valleys!
    seg = 20
    n_rings = 38
    z0, z1 = -0.0605, 0.0605
    n_wraps = 8.5
    rings = []
    for ir in range(n_rings):
        tz = ir / (n_rings - 1)
        z = z0 + (z1 - z0) * tz
        # Subtle anatomical palm swell in middle, slender taper toward pommel
        ergo = 0.96 + 0.06 * math.sin(math.pi * tz) - 0.03 * (1.0 - tz)
        rx_base = 0.0145 * ergo
        ry_base = 0.0120 * ergo
        # Taper cleanly into ferrules at extreme ends
        end_env = min(1.0, min(tz, 1.0 - tz) / 0.06)
        ring = []
        for ic in range(seg):
            ph = 2.0 * math.pi * ic / seg
            # Spiral leather strap wrap phase
            s = (tz * n_wraps + ph / (2.0 * math.pi)) % 1.0
            # Asymmetric overlapping strap rib: sharp valley at s=0, rounded convex swell peaking at s=0.55
            rib = (math.sin(math.pi * s) ** 0.72) - 0.25
            dr = 0.00075 * rib * end_env
            ring.append(Vector(((rx_base + dr) * math.cos(ph), (ry_base + dr) * math.sin(ph), z)))
        rings.append(ring)
    loft(bm, rings, MAT_LEATHER, cap0=True, cap1=True, closed=True, sharp_deg=44)


def build_pommel(bm: bmesh.types.BMesh) -> None:
    """Build sculpted tapered neck + faceted octagonal antique-brass bell/teardrop pommel + cap finial
    (z = -0.112 .. -0.068) matching alice-front.png & alice-side.png 1:1."""
    # 1. Turned tapered neck with decorative ring bead (z = -0.068 .. -0.080)
    neck_prof = [
        (0.0108, 0.0092, -0.0805),
        (0.0122, 0.0104, -0.0775),  # crisp turned ring bead
        (0.0104, 0.0088, -0.0750),
        (0.0114, 0.0096, -0.0715),
        (0.0136, 0.0114, -0.0680),
    ]
    lathe_oval(bm, neck_prof, Vector((0, 0, 0)), seg=16, mat=MAT_BRASS, cap0=True, cap1=True, sharp_deg=32)

    # 2. Bold faceted octagonal antique-brass bell/teardrop pommel (z = -0.080 .. -0.112)
    # seg=8 with phase=pi/8 puts crisp planar facets facing ±X and ±Y; sharp_deg=20 keeps facets razor-crisp!
    bell_prof = [
        (0.0000, 0.0000, -0.1125),  # sculpted octagonal cap finial point
        (0.0055, 0.0048, -0.1105),
        (0.0072, 0.0062, -0.1078),  # finial neck
        (0.0168, 0.0144, -0.1055),  # chamfered octagonal base cap
        (0.0196, 0.0168, -0.1018),  # widest octagonal bell shoulder (matches concept!)
        (0.0176, 0.0150, -0.0950),
        (0.0142, 0.0122, -0.0880),
        (0.0116, 0.0100, -0.0825),
        (0.0108, 0.0092, -0.0798),
    ]
    lathe_oval(
        bm,
        bell_prof,
        Vector((0, 0, 0)),
        seg=8,
        mat=MAT_BRASS,
        phase=math.pi / 8.0,
        cap0=False,
        cap1=True,
        sharp_deg=20,
    )


# ----------------------------------------------------------------------------- Clean UV Unwrap
def unwrap_vorpal_dual_uv(obj: bpy.types.Object) -> None:
    """Create crisp non-overlapping UVMap (0..1) with dedicated high-res axis-aligned islands for blade flats,
    plus UVTile (real-meter box projection)."""
    me = obj.data
    while me.uv_layers:
        me.uv_layers.remove(me.uv_layers[0])
    me.uv_layers.new(name="UVMap")

    # Select and smart-project cleanly, then verify low stretch and clean packing
    for o in bpy.context.scene.objects:
        o.select_set(False)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    # Mark crisp seams on blade cutting edges and fuller shoulders so blade flats unwrap dead-straight!
    bm = bmesh.new()
    bm.from_mesh(me)
    for e in bm.edges:
        if len(e.link_faces) == 2:
            # Seam along cutting edge & sharp brass facets
            ang = e.calc_face_angle(0.0)
            m0, m1 = e.link_faces[0].material_index, e.link_faces[1].material_index
            if m0 != m1 or ang > math.radians(42.0):
                e.seam = True
            # Vertical seam along grip back (+Y) for clean cylindrical unwrap
            elif m0 == MAT_LEATHER and e.verts[0].co.y > 0.009 and abs(e.verts[0].co.x) < 0.003 and abs(e.verts[1].co.x) < 0.003:
                e.seam = True
    bm.to_mesh(me)
    bm.free()

    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(
        angle_limit=math.radians(52.0),
        island_margin=0.003,
        area_weight=0.0,
        correct_aspect=True,
        scale_to_bounds=False,
    )
    try:
        bpy.ops.uv.average_islands_scale()
    except Exception:
        pass
    bpy.ops.uv.pack_islands(rotate=True, margin=0.003)
    bpy.ops.object.mode_set(mode="OBJECT")

    build_uv_tile(obj)


# ----------------------------------------------------------------------------- Baking Shaders
def build_vorpal_bake_materials(obj: bpy.types.Object) -> List[MaterialSpecBuilder]:
    """Create rich CC0 + 4K Wonderland filigree Cycles baking materials for:
    slot 0 = MAT_Vorpal_Steel, slot 1 = MAT_Brass_Antique, slot 2 = MAT_Leather_Belt.
    Also builds JabberwockDark alternate Base Color socket on every slot."""
    bible = load_bible()["materials"]
    filigree_img = load_image(WORK_DIR / "vorpal_fuller_filigree.png", non_color=True)
    guard_fil_img = load_image(WORK_DIR / "crossguard_filigree.png", non_color=True)
    scroll_band_img = load_image(WORK_DIR / "scabbard_locket_filigree.png", non_color=True)

    builders: List[MaterialSpecBuilder] = []
    bake_mats: List[bpy.types.Material] = []

    # ---------------- Slot 0: MAT_Vorpal_Steel (Metal038 + 4K Wonderland Fuller Filigree)
    m_steel = bpy.data.materials.new("MAT_Vorpal_Steel_Bake")
    bake_mats.append(m_steel)
    bs = MaterialSpecBuilder(m_steel)
    s_spec = bible["MAT_Vorpal_Steel"]
    base_steel, rough_steel, met_steel, micro_nrm = bs.cc0_pbr_inputs(
        "steel_polished",
        "#C4CCD4",  # High-contrast honed steel flats
        (0.17, 0.32),
        metallic=0.96,
        tile_scale_m=0.22,
        albedo_variation=0.26,
        micro_bump_strength=0.14,
        micro_bump_dist=0.0005,
    )

    # Bold longitudinal brushed-steel anisotropic sheen along blade length (+Z)
    tc = bs.node("ShaderNodeTexCoord")
    sep = bs.node("ShaderNodeSeparateXYZ")
    bs.link(tc.outputs["Object"], sep.inputs["Vector"])
    ox, oy, oz = sep.outputs["X"], sep.outputs["Y"], sep.outputs["Z"]

    brush_map = bs.node("ShaderNodeMapping")
    brush_map.inputs["Scale"].default_value = (165.0, 165.0, 4.8)  # strong longitudinal honing streaks along Z
    bs.link(tc.outputs["Object"], brush_map.inputs["Vector"])
    brush_noise = bs.node("ShaderNodeTexNoise")
    brush_noise.inputs["Scale"].default_value = 3.6
    brush_noise.inputs["Detail"].default_value = 7.0
    brush_noise.inputs["Roughness"].default_value = 0.65
    bs.link(brush_map.outputs["Vector"], brush_noise.inputs["Vector"])
    brush_delta = bs.math("MULTIPLY", bs.math("SUBTRACT", brush_noise.outputs["Fac"], 0.5), 0.18)
    rough_brushed = bs.math("MINIMUM", 0.34, bs.math("MAXIMUM", 0.16, bs.math("ADD", rough_steel, brush_delta)))
    brush_bump = bs.node("ShaderNodeBump")
    brush_bump.inputs["Strength"].default_value = 0.24
    brush_bump.inputs["Distance"].default_value = 0.00045
    bs.link(brush_noise.outputs["Fac"], brush_bump.inputs["Height"])
    if micro_nrm is not None:
        bs.link(micro_nrm, brush_bump.inputs["Normal"])
    micro_nrm = brush_bump.outputs["Normal"]

    # v = (oz - 0.112) / (0.585 - 0.112)
    v_fuller = bs.math("MULTIPLY", bs.math("SUBTRACT", oz, 0.112), 1.0 / (0.585 - 0.112))
    # Tapered fuller width matching geometry: hw(v) = 0.0094 * (1 - 0.36 * clamp(v,0,1))
    v_clamped = bs.math("MAXIMUM", 0.0, bs.math("MINIMUM", 1.0, v_fuller))
    hw_v = bs.math("MULTIPLY", 0.0094, bs.math("SUBTRACT", 1.0, bs.math("MULTIPLY", v_clamped, 0.36)))
    # u = 0.5 + ox / (2 * hw_v)
    u_fuller = bs.math("ADD", 0.5, bs.math("DIVIDE", ox, bs.math("MULTIPLY", hw_v, 2.0)))

    comb = bs.node("ShaderNodeCombineXYZ")
    bs.link(u_fuller, comb.inputs["X"])
    bs.link(v_fuller, comb.inputs["Y"])

    fil_tex = bs.node("ShaderNodeTexImage")
    fil_tex.image = filigree_img
    fil_tex.extension = "EXTEND"
    bs.link(comb.outputs["Vector"], fil_tex.inputs["Vector"])

    # Mask strictly inside fuller bounds (u in [0.02, 0.98], v in [0.0, 1.0])
    in_u = bs.math("MULTIPLY", bs.math("GREATER_THAN", u_fuller, 0.02), bs.math("LESS_THAN", u_fuller, 0.98))
    in_v = bs.math("MULTIPLY", bs.math("GREATER_THAN", v_fuller, 0.00), bs.math("LESS_THAN", v_fuller, 1.00))
    in_fuller = bs.math("MULTIPLY", in_u, in_v)

    # Height: 1.0 outside fuller, filigree height inside fuller
    fil_h = bs.math("ADD", bs.math("SUBTRACT", 1.0, in_fuller), bs.math("MULTIPLY", in_fuller, fil_tex.outputs["Color"]))
    # Etch mask: 1 where deeply etched recess, 0 on raised bright steel
    etch_fac = bs.math("SUBTRACT", 1.0, fil_h, clamp=True)
    etch_strong = bs.math("POWER", etch_fac, 0.75, clamp=True)

    # Normal bump combining CC0 steel micro-grain + crisp engraved filigree relief
    fil_bump = bs.node("ShaderNodeBump")
    fil_bump.inputs["Strength"].default_value = 1.0
    fil_bump.inputs["Distance"].default_value = 0.0014
    bs.link(fil_h, fil_bump.inputs["Height"])
    if micro_nrm is not None:
        bs.link(micro_nrm, fil_bump.inputs["Normal"])
    bs.link(fil_bump.outputs["Normal"], bs.bsdf.inputs["Normal"])

    # High-contrast honed steel blade: darker oxidized-steel central fuller (#3A424C) + crisp bright engraved filigree (#D4DCE4)
    # + honed steel beveled flats (#C4CCD4) + razor-honed bright cutting edges so the blade pops boldly on bright Marmoreal marble!
    abs_ox = bs.math("ABSOLUTE", ox)
    # Approximate blade half-width along Z for subtle bright razor cutting-edge bevel gleam
    z_norm = bs.math("MAXIMUM", 0.0, bs.math("MINIMUM", 1.0, bs.math("DIVIDE", bs.math("SUBTRACT", oz, 0.11), 0.72)))
    approx_hw = bs.math("SUBTRACT", 0.0255, bs.math("MULTIPLY", z_norm, 0.0115))
    edge_gleam = bs.math("GREATER_THAN", abs_ox, bs.math("MULTIPLY", approx_hw, 0.72))

    # Crisp dark oxidized shoulder framing the central fuller (reads strongly even at 55 deg board zoom!)
    geo_s = bs.node("ShaderNodeNewGeometry")
    spine_ridge = bs.math("MULTIPLY", bs.math("SUBTRACT", geo_s.outputs["Pointiness"], 0.506, clamp=True), 6.0, clamp=True)

    fuller_dark_rgb = hex_to_linear_rgb("#3A424C")    # dark oxidized gunmetal fuller bed (pops on white marble!)
    etch_deep_rgb = hex_to_linear_rgb("#1E242B")      # deep niello-etched recesses around bright scrolls
    bright_fil_rgb = hex_to_linear_rgb("#D8E0E8")     # bright raised silver-steel filigree & honed edge
    mid_flat_rgb = hex_to_linear_rgb("#9DA7B2")       # slightly cooler slate-steel mid-bevel for tonal depth

    # Base blade flats: rich honed steel with cool-slate mid-bevel + gleaming razor edges
    bc_flats_1 = bs.mix_color("MIX", bs.math("MULTIPLY", edge_gleam, 0.55, clamp=True), base_steel, (*bright_fil_rgb, 1.0))
    bc_flats = bs.mix_color("MIX", bs.math("MULTIPLY", spine_ridge, 0.35, clamp=True), bc_flats_1, (*bright_fil_rgb, 1.0))

    # Inside fuller: dark oxidized bed (#3A424C -> #1E242B) with bright silver raised Wonderland scrollwork!
    raised_in_fuller = bs.math("MULTIPLY", in_fuller, bs.math("SUBTRACT", 1.0, etch_strong, clamp=True))
    bc_classic_1 = bs.mix_color("MIX", bs.math("MULTIPLY", in_fuller, 0.85, clamp=True), bc_flats, (*fuller_dark_rgb, 1.0))
    bc_classic_2 = bs.mix_color("MIX", bs.math("MULTIPLY", raised_in_fuller, 0.92, clamp=True), bc_classic_1, (*bright_fil_rgb, 1.0))
    bc_classic = bs.mix_color("MIX", bs.math("MULTIPLY", etch_strong, 0.88, clamp=True), bc_classic_2, (*etch_deep_rgb, 1.0))

    # JabberwockDark variant BC: blackened gunmetal blade + gleaming tarnished silver raised filigree & honed edge!
    dark_recess_rgb = hex_to_linear_rgb("#121519")
    silver_fil_rgb = hex_to_linear_rgb("#CED6E0")
    base_dark = bs.mix_color("MULTIPLY", 1.0, bc_flats, (*hex_to_linear_rgb("#424850"), 1.0))
    bc_jabb_1 = bs.mix_color("MIX", bs.math("MULTIPLY", raised_in_fuller, 0.92, clamp=True), base_dark, (*silver_fil_rgb, 1.0))
    bc_jabb = bs.mix_color("MIX", bs.math("MULTIPLY", etch_strong, 0.94, clamp=True), bc_jabb_1, (*dark_recess_rgb, 1.0))

    # Roughness & Metallic: honed brushed flats (0.16..0.34, met 0.96); dark oxidized fuller bed rougher (0.58, met 0.42)
    rgh_fuller = bs.math("ADD", rough_brushed, bs.math("MULTIPLY", in_fuller, 0.14), clamp=True)
    rgh_final = bs.math("SUBTRACT", bs.math("ADD", rgh_fuller, bs.math("MULTIPLY", etch_strong, 0.34), clamp=True),
                        bs.math("MULTIPLY", raised_in_fuller, 0.14), clamp=True)
    met_final = bs.math("SUBTRACT", met_steel, bs.math("MULTIPLY", etch_strong, 0.62), clamp=True)
    ao_mult = bs.math("SUBTRACT", 1.0, bs.math("MAXIMUM", bs.math("MULTIPLY", etch_strong, 0.72), bs.math("MULTIPLY", in_fuller, 0.24)), clamp=True)

    bs.sockets = {
        "bc": bc_classic,
        "bc_dark": bc_jabb,
        "roughness": rgh_final,
        "metallic": met_final,
        "ao_mult": ao_mult,
    }
    builders.append(bs)

    # ---------------- Slot 1: MAT_Brass_Antique (Chased Tarnished Antique Victorian Brass #9C7C42 with Scrollwork Relief!)
    m_brass = bpy.data.materials.new("MAT_Brass_Antique_Bake")
    bake_mats.append(m_brass)
    bb = MaterialSpecBuilder(m_brass)
    base_brass, rough_brass, met_brass, brass_micro = bb.cc0_pbr_inputs(
        "bronze_antique",
        "#9C7C42",  # Deep tarnished antique Victorian brass (ZERO glossy yellow plastic!)
        (0.30, 0.46),
        metallic=0.88,
        tile_scale_m=0.14,
        albedo_variation=0.34,
        micro_bump_strength=0.24,
        micro_bump_dist=0.0008,
    )

    tc_b = bb.node("ShaderNodeTexCoord")
    sep_b = bb.node("ShaderNodeSeparateXYZ")
    bb.link(tc_b.outputs["Object"], sep_b.inputs["Vector"])
    bx, by, bz = sep_b.outputs["X"], sep_b.outputs["Y"], sep_b.outputs["Z"]
    abs_bx = bb.math("ABSOLUTE", bx)
    abs_by = bb.math("ABSOLUTE", by)

    # A. Central diamond escutcheon filigree (|x| < 0.016, z in [0.067, 0.115], |y| > 0.0115)
    u_esc = bb.math("ADD", 0.5, bb.math("DIVIDE", bx, 0.029))
    v_esc = bb.math("DIVIDE", bb.math("SUBTRACT", bz, 0.068), 0.043)
    comb_e = bb.node("ShaderNodeCombineXYZ")
    bb.link(u_esc, comb_e.inputs["X"])
    bb.link(v_esc, comb_e.inputs["Y"])
    efil = bb.node("ShaderNodeTexImage")
    efil.image = guard_fil_img
    efil.extension = "EXTEND"
    bb.link(comb_e.outputs["Vector"], efil.inputs["Vector"])

    in_esc = bb.math(
        "MULTIPLY",
        bb.math("MULTIPLY", bb.math("LESS_THAN", abs_bx, 0.0160), bb.math("GREATER_THAN", abs_by, 0.0115)),
        bb.math("MULTIPLY", bb.math("GREATER_THAN", bz, 0.067), bb.math("LESS_THAN", bz, 0.115)),
    )

    # B. Chased Victorian scrollwork relief right along BOTH curved S-scroll quillon arms (|x| in [0.020, 0.098], z in [0.062, 0.122])!
    # Map horizontal scroll band along X (mirrored symmetrically) and across the arm height along Z!
    u_arm = bb.math("MULTIPLY", abs_bx, 18.0)  # flowing Victorian acanthus scrollwork along the quillon sweep
    v_arm = bb.math("ADD", 0.5, bb.math("MULTIPLY", bb.math("SUBTRACT", bz, 0.084), 24.0))
    comb_a = bb.node("ShaderNodeCombineXYZ")
    bb.link(u_arm, comb_a.inputs["X"])
    bb.link(v_arm, comb_a.inputs["Y"])
    afil = bb.node("ShaderNodeTexImage")
    afil.image = scroll_band_img
    afil.extension = "REPEAT"
    bb.link(comb_a.outputs["Vector"], afil.inputs["Vector"])

    in_arms = bb.math(
        "MULTIPLY",
        bb.math("MULTIPLY", bb.math("GREATER_THAN", abs_bx, 0.021), bb.math("GREATER_THAN", abs_by, 0.0028)),
        bb.math("MULTIPLY", bb.math("GREATER_THAN", bz, 0.060), bb.math("LESS_THAN", bz, 0.125)),
    )

    # Combine escutcheon + chased quillon scrollwork height cleanly
    h_esc = bb.math("ADD", bb.math("SUBTRACT", 1.0, in_esc), bb.math("MULTIPLY", in_esc, efil.outputs["Color"]))
    h_arm = bb.math("ADD", bb.math("SUBTRACT", 1.0, in_arms), bb.math("MULTIPLY", in_arms, afil.outputs["Color"]))
    chased_h = bb.math("MINIMUM", h_esc, h_arm)
    chased_etch = bb.math("SUBTRACT", 1.0, chased_h, clamp=True)

    # Geometric pointiness edge polish & rich dark patinated grooves (#281F12)
    geo_b = bb.node("ShaderNodeNewGeometry")
    crease_b = bb.math("MULTIPLY", bb.math("SUBTRACT", 0.515, geo_b.outputs["Pointiness"], clamp=True), 8.5, clamp=True)
    edge_hi = bb.math("MULTIPLY", bb.math("SUBTRACT", geo_b.outputs["Pointiness"], 0.515, clamp=True), 4.2, clamp=True)
    patina_fac = bb.math("MAXIMUM", bb.math("MULTIPLY", chased_etch, 0.88), bb.math("MULTIPLY", crease_b, 0.80), clamp=True)

    brass_bump = bb.node("ShaderNodeBump")
    brass_bump.inputs["Strength"].default_value = 1.0
    brass_bump.inputs["Distance"].default_value = 0.0014
    bb.link(chased_h, brass_bump.inputs["Height"])
    if brass_micro is not None:
        bb.link(brass_micro, brass_bump.inputs["Normal"])
    bb.link(brass_bump.outputs["Normal"], bb.bsdf.inputs["Normal"])

    patina_rgb = hex_to_linear_rgb("#281F12")       # deep patinated bronze-brown grooves
    bright_brass_rgb = hex_to_linear_rgb("#B49456") # subtle burnished antique-brass crest rub
    bc_brass_1 = bb.mix_color("MIX", bb.math("MULTIPLY", edge_hi, 0.28, clamp=True), base_brass, (*bright_brass_rgb, 1.0))
    bc_brass = bb.mix_color("MIX", patina_fac, bc_brass_1, (*patina_rgb, 1.0))

    # JabberwockDark tarnished silver hilt variant
    tarn_silver_rgb = hex_to_linear_rgb("#8E96A0")
    tarn_dark_rgb = hex_to_linear_rgb("#22262C")
    tarn_hi_rgb = hex_to_linear_rgb("#BEC6D0")
    lum_b = bb.node("ShaderNodeRGBToBW")
    bb.link(base_brass, lum_b.inputs["Color"])
    sc_sil = bb.node("ShaderNodeVectorMath", operation="SCALE")
    sc_sil.inputs[0].default_value = tarn_silver_rgb
    bb.link(bb.math("ADD", 0.72, bb.math("MULTIPLY", lum_b.outputs["Val"], 0.65), clamp=True), sc_sil.inputs["Scale"])
    bc_brass_dark_1 = bb.mix_color("MIX", bb.math("MULTIPLY", edge_hi, 0.40, clamp=True), sc_sil.outputs["Vector"], (*tarn_hi_rgb, 1.0))
    bc_brass_dark = bb.mix_color("MIX", patina_fac, bc_brass_dark_1, (*tarn_dark_rgb, 1.0))

    rgh_brass = bb.math("ADD", rough_brass, bb.math("MULTIPLY", patina_fac, 0.24), clamp=True)
    met_brass_f = bb.math("SUBTRACT", met_brass, bb.math("MULTIPLY", patina_fac, 0.38), clamp=True)
    ao_mult_b = bb.math("SUBTRACT", 1.0, bb.math("MULTIPLY", chased_etch, 0.52), clamp=True)

    bb.sockets = {
        "bc": bc_brass,
        "bc_dark": bc_brass_dark,
        "roughness": rgh_brass,
        "metallic": met_brass_f,
        "ao_mult": ao_mult_b,
    }
    builders.append(bb)

    # ---------------- Slot 2: MAT_Leather_Belt (Leather037 + Spiral Antique-Brass Wire Coils)
    m_leath = bpy.data.materials.new("MAT_Leather_Belt_Bake")
    bake_mats.append(m_leath)
    bl = MaterialSpecBuilder(m_leath)
    l_spec = bible["MAT_Leather_Belt"]
    base_leath, rough_leath, met_leath, leath_micro = bl.cc0_pbr_inputs(
        "leather_saddle",
        "#321F15",  # rich dark espresso matching alice-front.png grip
        tuple(l_spec["roughness_range"]),
        metallic=0.0,
        tile_scale_m=0.14,
        albedo_variation=0.34,
        micro_bump_strength=0.38,
        micro_bump_dist=0.0009,
    )

    # Spiral phase matching the 3D grip geometry (n_wraps = 8.5 over z in [-0.0605, +0.0605])
    tc_l = bl.node("ShaderNodeTexCoord")
    sep_l = bl.node("ShaderNodeSeparateXYZ")
    bl.link(tc_l.outputs["Object"], sep_l.inputs["Vector"])
    lx, ly, lz = sep_l.outputs["X"], sep_l.outputs["Y"], sep_l.outputs["Z"]

    phi = bl.math("ARCTAN2", ly, lx)
    tz = bl.math("DIVIDE", bl.math("ADD", lz, 0.0605), 0.121)
    spiral_raw = bl.math("ADD", bl.math("MULTIPLY", tz, 8.5), bl.math("DIVIDE", phi, 2.0 * math.pi))
    s_frac = bl.math("FRACT", spiral_raw)
    # Distance to spiral groove at s_frac == 0 / 1
    d_seam = bl.math("MINIMUM", s_frac, bl.math("SUBTRACT", 1.0, s_frac))
    # Subtle antique-brass wire coil seated cleanly inside the spiral valley (width ~8% of wrap)
    wire_prof = bl.math("SUBTRACT", 1.0, bl.math("DIVIDE", d_seam, 0.075), clamp=True)
    wire_fac = bl.math("GREATER_THAN", wire_prof, 0.25)
    # Dark crease shadow flanking the wire
    groove_dark = bl.math("SUBTRACT", 1.0, bl.math("DIVIDE", d_seam, 0.16), clamp=True)

    leath_bump = bl.node("ShaderNodeBump")
    leath_bump.inputs["Strength"].default_value = 0.85
    leath_bump.inputs["Distance"].default_value = 0.0010
    bl.link(wire_prof, leath_bump.inputs["Height"])
    if leath_micro is not None:
        bl.link(leath_micro, leath_bump.inputs["Normal"])
    bl.link(leath_bump.outputs["Normal"], bl.bsdf.inputs["Normal"])

    brass_wire_rgb = hex_to_linear_rgb("#C49E52")
    silver_wire_rgb = hex_to_linear_rgb("#9AA2AC")
    seam_rgb = hex_to_linear_rgb("#1E120B")

    bc_l1 = bl.mix_color("MIX", bl.math("MULTIPLY", groove_dark, 0.55, clamp=True), base_leath, (*seam_rgb, 1.0))
    bc_leath = bl.mix_color("MIX", wire_fac, bc_l1, (*brass_wire_rgb, 1.0))

    # JabberwockDark deep obsidian-espresso grip + tarnished silver wire coils
    dark_leath_rgb = hex_to_linear_rgb("#241B19")
    bc_ld1 = bl.mix_color("MULTIPLY", 1.0, bc_l1, (*hex_to_linear_rgb("#5A4E4C"), 1.0))
    bc_leath_dark = bl.mix_color("MIX", wire_fac, bc_ld1, (*silver_wire_rgb, 1.0))

    rgh_leath = bl.math("ADD", bl.math("MULTIPLY", bl.math("SUBTRACT", 1.0, wire_fac), rough_leath), bl.math("MULTIPLY", wire_fac, 0.28), clamp=True)
    met_leath_f = bl.math("MULTIPLY", wire_fac, 0.90, clamp=True)
    ao_mult_l = bl.math("SUBTRACT", 1.0, bl.math("MULTIPLY", groove_dark, 0.35), clamp=True)

    bl.sockets = {
        "bc": bc_leath,
        "bc_dark": bc_leath_dark,
        "roughness": rgh_leath,
        "metallic": met_leath_f,
        "ao_mult": ao_mult_l,
    }
    builders.append(bl)
    assign_materials_preserve_indices(obj, bake_mats)
    return builders


def main() -> None:
    reset_scene()
    bm = new_bm()
    build_blade(bm)
    build_crossguard(bm)
    build_grip_and_ferrules(bm)
    build_pommel(bm)

    obj = finalize_and_create(bm, "SM_Alice_VorpalBlade", sharp_deg=32.0)
    # Ensure exact identity transform at grip center (0,0,0)
    obj.location = (0.0, 0.0, 0.0)
    obj.rotation_euler = (0.0, 0.0, 0.0)
    obj.scale = (1.0, 1.0, 1.0)

    # Assign temporary material slots before UV so per-slot stretch is accurate
    builders = build_vorpal_bake_materials(obj)
    unwrap_vorpal_dual_uv(obj)

    report = audit_mesh(obj, tex_res=4096, min_tris=4000, max_tris=7000)

    baked = bake_pbr_textures(
        obj,
        builders,
        prefix="Vorpal",
        res=4096,
        ao_distance=0.12,
        ao_samples=96,
        extra_bc_variants={"JabberwockDark": "bc_dark"},
        worker_name="weapons-props",
    )

    wire_final_baked_materials(
        obj,
        slot_names=["MAT_Vorpal_Steel", "MAT_Brass_Antique", "MAT_Leather_Belt"],
        baked=baked,
        specular_by_slot=[0.70, 0.62, 0.35],
        use_metallic_map=True,
    )

    blend_path = EXPORT_DIR / "VorpalBlade.blend"
    save_clean_blend(obj, blend_path)

    (WORK_DIR / "vorpal_audit.json").write_text(
        json.dumps({"audit": report, "textures": {k: str(v) for k, v in baked.items()}}, indent=2),
        encoding="utf-8",
    )
    print("[VorpalBlade] DONE", flush=True)


if __name__ == "__main__":
    main()
