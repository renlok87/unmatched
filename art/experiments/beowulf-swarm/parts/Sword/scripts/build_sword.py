"""Build SM_Sword (Beowulf's Hrunting/Naegling Norse broadsword) — pure parametric hard-surface.

Local socket frame (Socket_HandR_Sword @ hand_r): leather-grip centre at origin, blade along +Z
(tip z=+0.900), pommel at -Z (bottom z~-0.162), cutting edges along +-Y, blade flats facing +-X.

Run (repo root):
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --python-exit-code 1 \
     --python art/experiments/beowulf-swarm/parts/Sword/scripts/build_sword.py
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import weapons_common as wc  # noqa: E402

PART = wc.HERO_DIR / "parts" / "Sword"
EXPORT = PART / "export"
TEX = EXPORT / "textures"
WORK = PART / "work"
BLEND = EXPORT / "Sword.blend"
SLOTS = ["MAT_Sword_Blade", "MAT_Gold_Norse", "MAT_Leather_Belt"]

Z_TIP = 0.900
Z_GUARD_TOP = 0.1135
Z_POMMEL_C = -0.1255


# ----------------------------------------------------------------------------- blade
def blade_params(z: float):
    z0, z1 = Z_GUARD_TOP, 0.80
    k = min(1.0, max(0.0, (z - z0) / (z1 - z0)))
    w = 0.0315 + (0.0235 - 0.0315) * k
    t = 0.0080 + (0.0052 - 0.0080) * k
    if z > z1:
        q = max(0.0, (Z_TIP - z) / (Z_TIP - z1))
        w *= q ** 0.72
        t = max(0.0012, t * (0.35 + 0.65 * q))
    fs, fe = 0.140, 0.660  # fuller ~75 % of blade length
    if z < fs:
        f = 0.0
    elif z < fs + 0.02:
        f = (z - fs) / 0.02
    elif z < fe:
        f = 1.0
    elif z < fe + 0.05:
        f = 1.0 - (z - fe) / 0.05
    else:
        f = 0.0
    f = f * f * (3 - 2 * f)
    fw = 0.0115 + (0.0092 - 0.0115) * min(1.0, max(0.0, (z - fs) / (fe - fs)))
    return w, t, f, fw


def blade_ring(z: float):
    w, t, f, fw = blade_params(z)
    fw = min(fw, w * 0.50)
    half = [
        (0.00, w),
        (0.12 * t, 0.95 * w),          # secondary cutting bevel
        (0.50 * t, 0.60 * w),          # primary bevel -> flat
        (0.50 * t, fw),                # fuller shoulder
        (0.50 * t - 0.20 * f * t, 0.66 * fw),
        (0.50 * t - 0.30 * f * t, 0.30 * fw),
        (0.50 * t - 0.33 * f * t, 0.0),
    ]
    plus_x = half + [(x, -y) for x, y in reversed(half[:-1])]  # +Y edge ... -Y edge
    minus_x = [(-x, y) for x, y in reversed(plus_x[1:-1])]     # back along -X side
    return [Vector((x, y, z)) for x, y in plus_x + minus_x]


def build_blade(bm):
    zs = [0.104, Z_GUARD_TOP, 0.125, 0.140, 0.150, 0.160]
    zs += [0.16 + i * 0.05 for i in range(1, 10)]  # 0.21 .. 0.61
    zs += [0.640, 0.660, 0.675, 0.690, 0.710, 0.740, 0.770, 0.800, 0.825, 0.848, 0.866, 0.880, 0.891]
    rings = [blade_ring(z) for z in zs] + [[Vector((0, 0, Z_TIP))]]
    faces = wc.loft(bm, rings, 0, cap0=True, cap1=False)
    wc.tag_sharp(bm, faces, 14)


# ----------------------------------------------------------------------------- guard
def build_guard(bm):
    zc, d, h = 0.100, 0.0118, 0.0120
    # 14-point double-chamfered bar section (smooth rolled bevels + crisp central ridge)
    sec = [
        (0.58, 1.00), (0.86, 0.88), (1.02, 0.50), (1.10, 0.00), (1.02, -0.50), (0.86, -0.88), (0.58, -1.00),
        (-0.58, -1.00), (-0.86, -0.88), (-1.02, -0.50), (-1.10, 0.00), (-1.02, 0.50), (-0.86, 0.88), (-0.58, 1.00),
    ]
    # (y, sx, sz): central block -> crisp bevelled step -> tapered arms -> flared smoothly-bevelled terminals
    prof = [
        (0.0000, 1.28, 1.30), (0.0190, 1.28, 1.30), (0.0215, 1.22, 1.24), (0.0238, 1.02, 1.04),
        (0.0285, 0.94, 0.96), (0.0580, 0.84, 0.86), (0.0790, 0.80, 0.83), (0.0865, 0.86, 0.93),
        (0.0920, 1.06, 1.36), (0.0955, 1.16, 1.56), (0.0990, 1.18, 1.60), (0.1035, 1.16, 1.56),
        (0.1065, 1.08, 1.44), (0.1090, 0.92, 1.22), (0.1108, 0.66, 0.90), (0.1118, 0.34, 0.48),
    ]
    ys = [(-y, sx, sz) for y, sx, sz in reversed(prof[1:])] + prof
    rings = [[Vector((px * d * sx, y, zc + pz * h * sz)) for px, pz in sec] for y, sx, sz in ys]
    rings = [[Vector((0, -0.1122, zc))]] + rings + [[Vector((0, 0.1122, zc))]]  # smooth rounded-chamfer end caps
    faces = wc.loft(bm, rings, 1, cap0=False, cap1=False)
    wc.tag_sharp(bm, faces, 34)
    # central cross plate / langet wrapping the blade root
    dx = 0.0104
    lsec = [(0.75, 1.0), (1.0, 0.6), (1.12, 0.0), (1.0, -0.6), (0.75, -1.0),
            (-0.75, -1.0), (-1.0, -0.6), (-1.12, 0.0), (-1.0, 0.6), (-0.75, 1.0)]
    lz = [(0.082, 0.021), (0.089, 0.029), (0.112, 0.029), (0.121, 0.024), (0.138, 0.016), (0.150, 0.008)]
    rings = [[Vector((sx * dx, sy * dy, z)) for sx, sy in lsec] for z, dy in lz]
    rings.append([Vector((0, 0, 0.157))])
    faces = wc.loft(bm, rings, 1, cap0=True, cap1=False)
    wc.tag_sharp(bm, faces, 32)


# ----------------------------------------------------------------------------- grip
def build_grip(bm):
    z0, z1 = -0.084, 0.078
    n_seg = 16
    rx, ry = 0.0150, 0.0178
    pitch = 0.0175
    rings = []
    nz = 64
    for k in range(nz + 1):
        z = z0 + (z1 - z0) * k / nz
        swell = 1.0 + 0.085 * math.exp(-((z + 0.004) / 0.05) ** 2)
        riser = sum(0.055 * math.exp(-((z - zr) / 0.0032) ** 2) for zr in (-0.048, 0.0, 0.048))
        ring = []
        for i in range(n_seg):
            th = 2 * math.pi * i / n_seg
            saw = ((z / pitch) + th / (2 * math.pi)) % 1.0
            # crisp tucked leather strap overlap: sharp recessed V-seam at saw ~0.07, rounded convex belly across strap
            if saw < 0.14:
                seam_d = -0.052 * math.sin(math.pi * saw / 0.14)
            else:
                u = (saw - 0.14) / 0.86
                seam_d = 0.036 * math.sin(math.pi * u) + 0.018 * (1.0 - u)
            s = swell * (1.0 + seam_d + riser)
            ring.append(Vector((math.cos(th) * rx * s, math.sin(th) * ry * s, z)))
        rings.append(ring)
    faces = wc.loft(bm, rings, 2, cap0=True, cap1=True)
    wc.tag_sharp(bm, faces, 46)
    # gold ferrules / collars at both grip ends
    top = [(0.0160, 0.0715), (0.0205, 0.0730), (0.0216, 0.0765), (0.0216, 0.0830), (0.0202, 0.0868), (0.0150, 0.0880)]
    bot = [(r, -0.0100 - a) for r, a in reversed(top)]  # mirrored about z=-0.005 -> -0.098 .. -0.0815
    for prof in (top, bot):
        faces = wc.lathe(bm, prof, Vector((0, 0, 0)), Vector((0, 0, 1)), 24, 1, cap0=True, cap1=True)
        wc.tag_sharp(bm, faces, 32)


# ----------------------------------------------------------------------------- pommel
def build_pommel(bm):
    half = [(0.0, 0.0165), (0.0060, 0.0163), (0.0112, 0.0151), (0.0134, 0.0130), (0.0166, 0.0123),
            (0.0294, 0.0123), (0.0316, 0.0117), (0.0345, 0.0099), (0.0362, 0.0062)]
    prof = half + [(0.0369, 0.0)] + [(r, -a) for r, a in reversed(half)]
    faces = wc.lathe(bm, prof, Vector((0, 0, Z_POMMEL_C)), Vector((1, 0, 0)), 32, 1)
    wc.tag_sharp(bm, faces, 30)


# ----------------------------------------------------------------------------- bake relief
def plait_tiles():
    return {
        "p2": wc.load_image(wc.make_plait_png(WORK / "knot_plait2.png", 512, 2, border=True)),
        "p3": wc.load_image(wc.make_plait_png(WORK / "knot_plait3.png", 512, 3, border=True)),
    }


def height_blade(tiles):
    def fn(nb: wc.NB):
        x, y, z, co = nb.obj_xyz()
        ay = nb.math("ABSOLUTE", y)
        # Tapering fuller half-width (~1/3 blade width); slightly larger interlace period for full-body & 55-deg legibility
        fw = nb.math("SUBTRACT", 0.0115, nb.math("MULTIPLY", nb.math("SUBTRACT", z, 0.14), 0.00442))
        kw = nb.math("MULTIPLY", fw, 0.82)
        u = nb.math("DIVIDE", nb.math("ADD", y, kw), nb.math("MULTIPLY", kw, 2.0))
        v = nb.math("DIVIDE", nb.math("SUBTRACT", z, 0.155), 0.0215)
        img = nb.image(tiles["p2"], nb.combine(u, v))
        z_mask = nb.band(z, 0.158, 0.655)
        in_knot = nb.math("MULTIPLY", nb.math("LESS_THAN", ay, kw), z_mask)
        # Carved fuller floor recess + raised knotwork relief + crisp incised border groove at |y| in [kw, fw]
        in_fuller = nb.math("MULTIPLY", nb.math("LESS_THAN", ay, fw), nb.band(z, 0.145, 0.670))
        recess = nb.math("MULTIPLY", in_fuller, -0.45)
        knot = nb.math("MULTIPLY", img.outputs["Color"], nb.math("MULTIPLY", in_knot, 1.15))
        # Subtle forged steel hammer/polish grain outside fuller
        forge = nb.math("MULTIPLY", nb.noise(co, 55.0, 5.0, 0.6), 0.08)
        return nb.math("ADD", nb.math("ADD", 0.45, recess), nb.math("ADD", knot, forge))
    return fn


def ao_mult_blade(tiles):
    def fn(nb: wc.NB):
        x, y, z, co = nb.obj_xyz()
        ay = nb.math("ABSOLUTE", y)
        fw = nb.math("SUBTRACT", 0.0115, nb.math("MULTIPLY", nb.math("SUBTRACT", z, 0.14), 0.00442))
        kw = nb.math("MULTIPLY", fw, 0.82)
        u = nb.math("DIVIDE", nb.math("ADD", y, kw), nb.math("MULTIPLY", kw, 2.0))
        v = nb.math("DIVIDE", nb.math("SUBTRACT", z, 0.155), 0.0215)
        img = nb.image(tiles["p2"], nb.combine(u, v))
        # Smooth axial fade of fuller darkening at root (0.142..0.160) & tip (0.650..0.680)
        z_in = nb.math("DIVIDE", nb.math("SUBTRACT", z, 0.142), 0.018, clamp=True)
        z_out = nb.math("DIVIDE", nb.math("SUBTRACT", 0.682, z), 0.032, clamp=True)
        z_env = nb.math("MULTIPLY", z_in, z_out)
        # Radial fuller mask (1 inside fuller trough, 0 on gleaming cutting bevels)
        r_env = nb.math("DIVIDE", nb.math("SUBTRACT", fw, ay), 0.0018, clamp=True)
        fuller_m = nb.math("MULTIPLY", r_env, z_env)
        # Inside fuller: dark oxidized forged groove (0.24) with gleaming raised interlace ribs (+0.58 * plait)
        # Border trough just inside fuller shoulder stays darkest (0.22) framing the groove cleanly!
        in_knot = nb.math("LESS_THAN", ay, kw)
        rib = nb.math("MULTIPLY", nb.math("POWER", img.outputs["Color"], 1.15), nb.math("MULTIPLY", in_knot, 0.56))
        fuller_ao = nb.math("ADD", 0.22, rib, clamp=True)
        # Blend: 1.0 on bright blade bevels -> fuller_ao inside carved fuller
        return nb.math("ADD", nb.math("MULTIPLY", nb.math("SUBTRACT", 1.0, fuller_m), 1.0),
                       nb.math("MULTIPLY", fuller_m, fuller_ao))
    return fn


def height_gold(tiles):
    def fn(nb: wc.NB):
        x, y, z, co = nb.obj_xyz()
        ax, ay = nb.math("ABSOLUTE", x), nb.math("ABSOLUTE", y)
        # crossguard arms (tapered)
        ug = nb.math("DIVIDE", nb.math("SUBTRACT", z, 0.0905), 0.019)
        vg = nb.math("DIVIDE", y, 0.019)
        ig = nb.image(tiles["p2"], nb.combine(ug, vg))
        mg = nb.math("MULTIPLY", nb.math("MULTIPLY", nb.band(z, 0.0905, 0.1095), nb.band(ay, 0.026, 0.085)),
                     nb.band(ax, 0.0092, 1.0))
        # flared terminals (vertical interlace panel)
        ut = nb.math("DIVIDE", nb.math("SUBTRACT", ay, 0.0955), 0.0093)
        vt = nb.math("DIVIDE", nb.math("SUBTRACT", z, 0.0825), 0.0093)
        it = nb.image(tiles["p2"], nb.combine(ut, vt))
        mt = nb.math("MULTIPLY", nb.math("MULTIPLY", nb.band(z, 0.0825, 0.1175), nb.band(ay, 0.0955, 0.1048)),
                     nb.band(ax, 0.0125, 1.0))
        mg_all = mg
        # central block panel
        uc = nb.math("DIVIDE", nb.math("ADD", y, 0.0195), 0.039)
        vc = nb.math("DIVIDE", nb.math("SUBTRACT", z, 0.0868), 0.039)
        ic = nb.image(tiles["p3"], nb.combine(uc, vc))
        mc = nb.math("MULTIPLY", nb.math("MULTIPLY", nb.band(z, 0.0868, 0.1132), nb.band(ay, -1.0, 0.0195)),
                     nb.band(ax, 0.0140, 1.0))
        # langet plate
        ul = nb.math("DIVIDE", nb.math("ADD", y, 0.021), 0.042)
        vl = nb.math("DIVIDE", nb.math("SUBTRACT", z, 0.115), 0.042)
        il = nb.image(tiles["p3"], nb.combine(ul, vl))
        ml = nb.math("MULTIPLY", nb.math("MULTIPLY", nb.band(z, 0.115, 0.146), nb.band(ay, -1.0, 0.021)),
                     nb.band(ax, 0.0090, 1.0))
        # pommel ring (polar plait) + concentric boss
        pz = nb.math("SUBTRACT", z, wc_pommel_c())
        r = nb.vmath("LENGTH", nb.combine(y, pz, 0.0))
        up = nb.math("DIVIDE", nb.math("SUBTRACT", r, 0.0172), 0.0120)
        ang = nb.math("ARCTAN2", pz, y)
        vp = nb.math("MULTIPLY", nb.math("ADD", nb.math("DIVIDE", ang, 2 * math.pi), 0.5), 12.0)
        ip = nb.image(tiles["p2"], nb.combine(up, vp))
        mp = nb.math("MULTIPLY", nb.band(r, 0.0172, 0.0292), nb.band(ax, 0.0110, 1.0))
        rings = nb.math("ADD", nb.math("MULTIPLY", nb.math("SINE", nb.math("MULTIPLY", r, 2 * math.pi / 0.0036)), 0.5), 0.5)
        mb = nb.math("MULTIPLY", nb.band(r, 0.0015, 0.0105), nb.band(ax, 0.0140, 1.0))
        h = nb.math("MULTIPLY", ig.outputs["Color"], mg_all)
        h = nb.math("ADD", h, nb.math("MULTIPLY", it.outputs["Color"], mt))
        h = nb.math("ADD", h, nb.math("MULTIPLY", ic.outputs["Color"], mc))
        h = nb.math("ADD", h, nb.math("MULTIPLY", il.outputs["Color"], ml))
        h = nb.math("ADD", h, nb.math("MULTIPLY", ip.outputs["Color"], mp))
        h = nb.math("ADD", h, nb.math("MULTIPLY", rings, nb.math("MULTIPLY", mb, 0.6)))
        return nb.math("ADD", h, nb.math("MULTIPLY", nb.noise(co, 140.0, 3.0, 0.5), 0.05))
    return fn


def wc_pommel_c():
    return Z_POMMEL_C


def height_leather():
    def fn(nb: wc.NB):
        x, y, z, co = nb.obj_xyz()
        # crisp spiral leather wrap overlap + recessed seam + pebbled saddle-leather grain
        th = nb.math("ARCTAN2", nb.math("DIVIDE", y, 0.0178), nb.math("DIVIDE", x, 0.0150))
        ph = nb.math("ADD", nb.math("DIVIDE", z, 0.0175), nb.math("DIVIDE", th, 2 * math.pi))
        saw = nb.math("FRACT", ph)
        gm = nb.band(z, -0.084, 0.078)
        # deep V-groove overlap seam around saw in [0.0, 0.14], crisp leather strap lip above 0.14
        in_groove = nb.band(saw, 0.0, 0.14)
        # raised leather belly peaks around saw=0.22 and tapers gently toward 1.0
        strap = nb.math("SUBTRACT", 1.0, nb.math("MULTIPLY", in_groove, 0.85))
        lip = nb.math("MULTIPLY", nb.math("POWER", nb.math("SUBTRACT", 1.0, saw), 0.45), strap)
        # fine pebbled leather pores (voronoi cells + high-freq noise + crease wear)
        pebble = nb.math("MULTIPLY", nb.math("SUBTRACT", 1.0, nb.voronoi(co, 260.0)), 0.34)
        grain = nb.math("MULTIPLY", nb.noise(co, 460.0, 7.0, 0.68), 0.28)
        wrinkle = nb.math("MULTIPLY", nb.noise(co, 110.0, 4.0, 0.58), 0.16)
        h = nb.math("ADD", nb.math("MULTIPLY", lip, nb.math("MULTIPLY", gm, 0.85)), pebble)
        return nb.math("ADD", h, nb.math("ADD", grain, wrinkle))
    return fn


def ao_mult_leather():
    def fn(nb: wc.NB):
        x, y, z, co = nb.obj_xyz()
        th = nb.math("ARCTAN2", nb.math("DIVIDE", y, 0.0178), nb.math("DIVIDE", x, 0.0150))
        ph = nb.math("ADD", nb.math("DIVIDE", z, 0.0175), nb.math("DIVIDE", th, 2 * math.pi))
        saw = nb.math("FRACT", ph)
        # strong dark crevice shadow right along each spiral leather wrap overlap seam
        d_seam = nb.math("ABSOLUTE", nb.math("SUBTRACT", saw, 0.07))
        # 0 at seam center (d=0), 1 outside d >= 0.09
        t = nb.math("DIVIDE", d_seam, 0.09, clamp=True)
        # darkened leather crease (0.28 in seam -> 1.0 on strap belly) + subtle pore contrast
        seam_ao = nb.math("ADD", 0.28, nb.math("MULTIPLY", t, 0.72))
        pore_ao = nb.math("SUBTRACT", 1.0, nb.math("MULTIPLY", nb.noise(co, 320.0, 5.0, 0.6), 0.18))
        return nb.math("MULTIPLY", seam_ao, pore_ao)
    return fn


# ----------------------------------------------------------------------------- main
def main():
    wc.reset_scene()
    bm = wc.new_bm()
    build_blade(bm)
    build_guard(bm)
    build_grip(bm)
    build_pommel(bm)
    wc.finalize_bmesh(bm)
    obj = wc.bm_to_object(bm, "SM_Sword")
    specs = wc.load_bible()
    for mid in SLOTS:
        obj.data.materials.append(bpy.data.materials.new(mid + "_tmp"))
    wc.hard_surface_normals(obj, 30.0)
    wc.unwrap_dual_uv(obj, angle_deg=58.0, margin=0.004)

    tiles = plait_tiles()
    baked = wc.bake_maps(obj, "Sword", TEX, WORK,
                         {0: height_blade(tiles), 1: height_gold(tiles), 2: height_leather()},
                         bump_dist={0: 0.0022, 1: 0.0016, 2: 0.0016}, ao_distance=0.035,
                         ao_mult_fns={0: ao_mult_blade(tiles), 2: ao_mult_leather()})
    looks = {"MAT_Sword_Blade": {"albedo_scale": 1.12, "extra_rough": 0.06},
             "MAT_Gold_Norse": {"albedo_scale": 0.62, "desat": 0.25, "occ_boost": 1.7, "extra_rough": 0.04},
             "MAT_Leather_Belt": {"albedo_scale": 0.55, "occ_boost": 1.5, "extra_rough": 0.06}}
    finals = [wc.build_final_material(mid, specs[mid], baked, **looks[mid]) for mid in SLOTS]
    for i, m in enumerate(finals):
        obj.data.materials[i] = m
    obj.location = (0, 0, 0)
    tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    wc.save_only(obj, BLEND)
    slots = wc.material_slot_entries(SLOTS, specs, baked)
    attach = {"mode": "socket", "bone_name": "hand_r", "socket_name": "Socket_HandR_Sword",
              "local_offset_m": [0.0, 0.0, 0.0]}
    dims = [round(v, 4) for v in obj.dimensions]
    extra = {
        "build": {
            "script": wc.rel(Path(__file__)),
            "source_strategy": "hard_surface_parametric",
            "dimensions_m": dims,
            "local_frame": "grip centre @ origin, blade +Z (tip 0.900), pommel -Z, edges +-Y, flats +-X",
            "relief_height_map": wc.rel(baked["height"]),
            "tris_at_build": tris,
        }
    }
    mp = wc.write_manifest("Sword", "SM_Sword", BLEND, slots, attach, Path(__file__), extra)
    print(f"=== [SWORD BUILT] tris={tris} dims={dims} blend={BLEND} manifest={mp} ===", flush=True)


if __name__ == "__main__":
    main()
