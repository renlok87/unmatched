"""Build SM_Shield (Beowulf's Viking round shield) — pure parametric hard-surface, honest back.

Local socket frame (Socket_HandL_Shield @ hand_l): centre of the rear wooden grip handle at origin,
disc in the Y-Z plane (diameter 0.68 m), outer face toward +X, grip/back side toward -X.

Run (repo root):
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --python-exit-code 1 \
     --python art/experiments/beowulf-swarm/parts/Shield/scripts/build_shield.py
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import weapons_common as wc  # noqa: E402

PART = wc.HERO_DIR / "parts" / "Shield"
EXPORT = PART / "export"
TEX = EXPORT / "textures"
WORK = PART / "work"
BLEND = EXPORT / "Shield.blend"
SLOTS = ["MAT_Shield_Oak", "MAT_Helmet_Iron", "MAT_Leather_Wraps"]

R_OUT = 0.340            # rim outer radius -> 0.68 m diameter (+1.8 mm rolled edge)
R_PLANK = 0.335
X_BACK = 0.0060          # plank back face
X_FRONT = 0.0180         # nominal plank front face
N_PLANKS = 7
PLANK_VAR = [0.0006, -0.0008, 0.0010, -0.0004, 0.0007, -0.0010, 0.0003]
HOLE_R = 0.0680
X_AXIS = Vector((1, 0, 0))


# ----------------------------------------------------------------------------- planks
def build_planks() -> bpy.types.Object:
    bm = wc.new_bm()
    pw = 2 * R_PLANK / N_PLANKS
    gap = 0.00005  # planks butt tight (no see-through slits); V-groove comes from the edge bevels
    nrow = 6
    for i in range(N_PLANKS):
        ya = -R_PLANK + i * pw + gap
        yb = -R_PLANK + (i + 1) * pw - gap
        xf = X_FRONT + PLANK_VAR[i]
        cols = [ya, ya + 0.0040, 0.5 * (ya + yb), yb - 0.0040, yb]
        fx = [xf - 0.0034, xf, xf + 0.0003, xf, xf - 0.0034]
        def zext(y):
            return math.sqrt(max(R_PLANK ** 2 - y * y, 0.025 ** 2))
        front = [[None] * len(cols) for _ in range(nrow + 1)]
        back = [[None] * len(cols) for _ in range(nrow + 1)]
        for r in range(nrow + 1):
            t = -1.0 + 2.0 * r / nrow
            for c, y in enumerate(cols):
                z = t * zext(y)
                front[r][c] = bm.verts.new((fx[c], y, z))
                back[r][c] = bm.verts.new((X_BACK, y, z))
        faces = []
        nc = len(cols)
        for r in range(nrow):
            for c in range(nc - 1):
                faces.append(bm.faces.new((front[r][c], front[r][c + 1], front[r + 1][c + 1], front[r + 1][c])))
                faces.append(bm.faces.new((back[r][c], back[r + 1][c], back[r + 1][c + 1], back[r][c + 1])))
        # side walls around the perimeter
        perim = [(r, 0) for r in range(nrow + 1)] + [(nrow, c) for c in range(1, nc)] + \
                [(r, nc - 1) for r in range(nrow - 1, -1, -1)] + [(0, c) for c in range(nc - 2, 0, -1)]
        for k in range(len(perim)):
            a = perim[k]
            b = perim[(k + 1) % len(perim)]
            faces.append(bm.faces.new((front[a[0]][a[1]], back[a[0]][a[1]], back[b[0]][b[1]], front[b[0]][b[1]])))
        for f in faces:
            f.material_index = 0
        wc.tag_sharp(bm, faces, 30)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj = wc.bm_to_object(bm, "TMP_Planks")
    # real hollow boss pocket: boolean-cut the hand hole through the planks
    cbm = bmesh.new()
    wc.lathe(cbm, [(0.0, -0.05), (HOLE_R, -0.05), (HOLE_R, 0.05), (0.0, 0.05)], Vector((0, 0, 0)), X_AXIS, 24, 0)
    bmesh.ops.recalc_face_normals(cbm, faces=cbm.faces)
    cutter = wc.bm_to_object(cbm, "TMP_HoleCutter")
    mod = obj.modifiers.new("Hole", "BOOLEAN")
    mod.operation = "DIFFERENCE"
    mod.solver = "EXACT"
    mod.object = cutter
    wc.apply_modifier(obj, mod.name)
    bpy.data.objects.remove(cutter, do_unlink=True)
    pbm = bmesh.new()
    pbm.from_mesh(obj.data)
    bmesh.ops.dissolve_degenerate(pbm, dist=1e-5, edges=pbm.edges[:])
    pbm.to_mesh(obj.data)
    pbm.free()
    wc.triangulate_ngons(obj)
    return obj


# ----------------------------------------------------------------------------- iron
def build_iron(bm):
    # Clean chamfered U-channel forged iron rim wrapping front, outer edge, and back (36 seg x 10 profile = 720 tris)
    rim = [(0.3045, 0.0218), (0.3075, 0.0232), (0.3310, 0.0232), (0.3395, 0.0198), (R_OUT + 0.0018, 0.0128),
           (0.3395, 0.0058), (0.3310, 0.0024), (0.3075, 0.0026), (0.3045, 0.0042), (0.3055, 0.0060),
           (0.3055, 0.0196)]
    faces = wc.lathe(bm, rim, Vector((0, 0, 0)), X_AXIS, 36, 1, closed_profile=True)
    wc.tag_sharp(bm, faces, 28)
    # 16 flattened hammered Viking rivets on the front lip + 16 flat hexagonal clench washers on the back lip
    for k in range(16):
        a = 2 * math.pi * (k + 0.5) / 16
        y, z = 0.3185 * math.cos(a), 0.3185 * math.sin(a)
        f = wc.hammered_rivet(bm, Vector((0.0231, y, z)), X_AXIS, 1, r=0.0062, h=0.0025, seg=8)
        wc.tag_sharp(bm, f, 32)
        bm2 = wc.flat_washer_rivet(bm, Vector((0.0025, y, z)), -X_AXIS, 1, r=0.0044, h=0.0014, seg=6)
        wc.tag_sharp(bm, bm2, 32)
    # Deep Viking forged boss (umbo): broad stately tapered collar + deep ellipsoidal-hemispherical dome
    # deepened +30 mm along +X (outer apex x=+0.1285 vs old +0.0985 -> ~8.5-12.3 cm interior knuckle cavity!).
    # Sleeve embeds +1 mm into plank hole (r=0.0690 > HOLE_R=0.0680) & terminates recessed behind X_BACK -> ZERO white seam!
    x0, Rr, Ra = 0.0440, 0.0730, 0.0845
    Rir, Ria = 0.0695, 0.0810
    outer = [(0.0, x0 + Ra)] + [(Rr * math.sin(math.radians(t)), x0 + Ra * math.cos(math.radians(t)))
                                for t in (18, 36, 54, 72, 90)]
    # Broad gently-tapered forged collar (no narrow mushroom stem!) + riveted flange (r=0.078 -> 0.098)
    collar = [(0.0748, 0.0320), (0.0780, 0.0244), (0.0952, 0.0234), (0.0985, 0.0206),
              (0.0985, 0.0178), (0.0690, 0.0176)]
    sleeve = [(0.0690, 0.0068), (0.0655, 0.0082), (0.0695, 0.0440)]
    inner = [(Rir * math.sin(math.radians(t)), x0 + Ria * math.cos(math.radians(t)))
             for t in (72, 48, 24)] + [(0.0, x0 + Ria)]
    faces = wc.lathe(bm, outer + collar + sleeve + inner, Vector((0, 0, 0)), X_AXIS, 24, 1)
    wc.tag_sharp(bm, faces, 30)
    for k in range(6):
        a = 2 * math.pi * k / 6 + math.pi / 6
        f = wc.hammered_rivet(bm, Vector((0.0233, 0.0875 * math.cos(a), 0.0875 * math.sin(a))), X_AXIS, 1,
                              r=0.0054, h=0.0024, seg=8)
        wc.tag_sharp(bm, f, 32)


# ----------------------------------------------------------------------------- back structure
def build_back(bm):
    # two bevelled horizontal oak battens
    sec = [(0.0062, 0.024), (-0.0072, 0.024), (-0.0105, 0.0198), (-0.0105, -0.0198), (-0.0072, -0.024),
           (0.0062, -0.024)]
    for zc in (0.170, -0.170):
        rings = []
        for y, s in ((-0.225, 0.78), (-0.2165, 1.0), (0.2165, 1.0), (0.225, 0.78)):
            rings.append([Vector((0.0062 + (x - 0.0062) * s, y, zc + z * (0.6 + 0.4 * s))) for x, z in sec])
        faces = wc.loft(bm, rings, 0, cap0=True, cap1=True)
        wc.tag_sharp(bm, faces, 30)
        rys = (-0.19, 0.19) if zc > 0 else (-0.19, -0.075, 0.075, 0.19)
        for ry in rys:
            f = wc.hammered_rivet(bm, Vector((-0.0105, ry, zc)), -X_AXIS, 1, r=0.0054, h=0.0024, seg=8)
            wc.tag_sharp(bm, f, 32)
    # Carved wooden grip bar seated cleanly at the back rim of the boss pocket (center x=-0.0095)
    # with flared anchor feet bolted solidly onto the back planks at y=+-0.072..0.106
    xh = -0.0095
    hsec = [(math.cos(2 * math.pi * i / 8), math.sin(2 * math.pi * i / 8)) for i in range(8)]
    prof = [(0.000, xh, 0.0102, 0.0148), (0.038, xh, 0.0102, 0.0150), (0.060, xh, 0.0104, 0.0156),
            (0.074, -0.0038, 0.0102, 0.0174), (0.096, -0.0024, 0.0096, 0.0176),
            (0.104, -0.0018, 0.0076, 0.0140)]
    ys = [(-y, cx, hx, hz) for y, cx, hx, hz in reversed(prof[1:])] + prof
    rings = [[Vector((cx + hx * c, y, hz * s)) for c, s in hsec] for y, cx, hx, hz in ys]
    faces = wc.loft(bm, rings, 0, cap0=True, cap1=True)
    wc.tag_sharp(bm, faces, 45)
    for ry in (-0.086, 0.086):
        f = wc.hammered_rivet(bm, Vector((-0.0118, ry, 0.0)), -X_AXIS, 1, r=0.0050, h=0.0022, seg=8)
        wc.tag_sharp(bm, f, 32)
    # leather grip wrap (spiral ridges) centred around the grip bar at x=xh
    rings = []
    n = 14
    for k in range(n + 1):
        y = -0.048 + 0.096 * k / n
        end = min(1.0, (0.048 - abs(y)) / 0.006)
        ring = []
        for i in range(10):
            th = 2 * math.pi * i / 10
            saw = ((y / 0.0130) + th / (2 * math.pi)) % 1.0
            wrap_d = -0.04 if saw < 0.16 else 0.045 * math.sin(math.pi * (saw - 0.16) / 0.84)
            s = 1.0 + (0.09 + wrap_d) * (0.35 + 0.65 * max(0.0, end))
            ring.append(Vector((xh + 0.0103 * s * math.cos(th), y, 0.0152 * s * math.sin(th))))
        rings.append(ring)
    faces = wc.loft(bm, rings, 2, cap0=True, cap1=True)
    wc.tag_sharp(bm, faces, 46)


def strap_band(bm, path, side_dir_fn, width: float, thick: float, mat: int):
    """Sweep a bevelled leather band along `path`; side_dir_fn(i) gives (width_axis, thick_axis)."""
    sec = [(1.0, 0.6), (0.94, 1.0), (-0.94, 1.0), (-1.0, 0.6), (-1.0, -0.6), (-0.94, -1.0), (0.94, -1.0), (1.0, -0.6)]
    rings = []
    for i, p in enumerate(path):
        wa, ta = side_dir_fn(i)
        rings.append([p + wa * (sw * width * 0.5) + ta * (st * thick * 0.5) for sw, st in sec])
    faces = wc.loft(bm, rings, mat, cap0=True, cap1=True)
    wc.tag_sharp(bm, faces, 45)
    return [v for f in faces for v in f.verts]


def build_straps(bm):
    strap_pts = []
    # Ultra-flush V3 MetaHuman forearm (porpax) leather cuff tailored directly to the measured V3
    # straight-wrist Idle F1 deformed bracer polar contour (porpax_bracer_profile_v3.json):
    # Forearm axis A=(-0.56452, +0.02050, +0.82516), centered at C=(-0.08906, +0.01214, +0.16897).
    # Wraps 244 deg (212 -> -32 deg) hugging the exact per-angle bracer radius (+2.0 mm clearance)
    # so leather sits flush all around with ZERO floating diagonal gap near either rivet tab!
    zc, xa, th = 0.170, -0.0124, 0.0038
    A = Vector((-0.56452, 0.02050, 0.82516)).normalized()
    C = Vector((-0.08906, 0.01214, 0.16897))
    V = (Vector((0, 1, 0)) - A * A.y).normalized()
    U = V.cross(A).normalized()
    if U.x > 0:
        U = -U
    # Measured V3 perpendicular bracer sector max radii (m) around C + 2.1 mm snug clearance + 1.9 mm half-thickness
    # Interpolated smoothly across angle deg (-45 .. 225) so every sector hugs +1.5..+2.8 mm!
    r_knots = [
        (-45.0, 0.0620), (-30.0, 0.0672), (-15.0, 0.0672), (0.0, 0.0652),
        (15.0, 0.0676), (30.0, 0.0688), (45.0, 0.0690), (60.0, 0.0660),
        (75.0, 0.0672), (90.0, 0.0672), (105.0, 0.0630), (120.0, 0.0626),
        (135.0, 0.0612), (150.0, 0.0648), (165.0, 0.0650), (180.0, 0.0662),
        (195.0, 0.0650), (210.0, 0.0662), (225.0, 0.0662),
    ]

    def interp_rc(deg: float) -> float:
        if deg <= r_knots[0][0]:
            return r_knots[0][1]
        for (a0, r0), (a1, r1) in zip(r_knots[:-1], r_knots[1:]):
            if a0 <= deg <= a1:
                t = (deg - a0) / (a1 - a0)
                return r0 + (r1 - r0) * t
        return r_knots[-1][1]

    def arch_pt(deg: float) -> Vector:
        rad = math.radians(deg)
        rc = interp_rc(deg)
        return C + V * (rc * math.cos(rad)) + U * (rc * math.sin(rad))

    # Tightly anchored rivet tabs right next to bracer tangent exit (no tented diagonal air gap!)
    p_l_tab0 = Vector((xa, -0.078, zc))
    p_l_tab1 = Vector((xa, -0.056, zc))
    p_r_tab1 = Vector((xa, 0.079, zc))
    p_r_tab0 = Vector((xa, 0.102, zc))

    pts_w = [(p_l_tab0, 0.0), (p_l_tab1, 0.0)]
    p_l_start = arch_pt(212.0)
    for f in (0.35, 0.70):
        pts_w.append((p_l_tab1.lerp(p_l_start, f), f))
    n_arch = 16
    for k in range(n_arch + 1):
        deg = 212.0 - 244.0 * k / n_arch
        pts_w.append((arch_pt(deg), 1.0))
    p_r_end = arch_pt(-32.0)
    for f in (0.30, 0.65):
        pts_w.append((p_r_end.lerp(p_r_tab1, f), 1.0 - f))
    pts_w += [(p_r_tab1, 0.0), (p_r_tab0, 0.0)]

    path = [p for p, _ in pts_w]
    ws = [w for _, w in pts_w]

    def fa_dirs(i):
        p0 = path[max(0, i - 1)]
        p1 = path[min(len(path) - 1, i + 1)]
        tng = (p1 - p0).normalized()
        wa_raw = Vector((0, 0, 1)).lerp(A, ws[i]).normalized()
        wa = (wa_raw - tng * wa_raw.dot(tng)).normalized()
        nrm = tng.cross(wa).normalized()
        return wa, nrm

    strap_pts += strap_band(bm, path, fa_dirs, 0.034, th, 2)
    for ry in (-0.068, 0.092):
        f = wc.hammered_rivet(bm, Vector((xa - th * 0.5, ry, zc)), -X_AXIS, 1, r=0.0056, h=0.0024, seg=8)
        wc.tag_sharp(bm, f, 32)
    return strap_pts


def strap_clearance(planks: bpy.types.Object, strap_pts) -> dict:
    """BVH audit: every strap vertex must stay >= 12 mm behind the FRONT wood face, zero bleed-through."""
    bvh = BVHTree.FromObject(planks, bpy.context.evaluated_depsgraph_get())
    min_clear = 1e9
    max_x = -1e9
    bleed = 0
    misses = 0
    for p in strap_pts:
        max_x = max(max_x, p.x)
        loc, nrm, idx, dist = bvh.ray_cast(Vector((0.5, p.y, p.z)), Vector((-1, 0, 0)), 1.0)
        if loc is None:
            misses += 1
            continue
        clear = loc.x - p.x
        min_clear = min(min_clear, clear)
        if p.x >= X_BACK - 1e-5:
            bleed += 1
    rep = {
        "checked_vertices": len(strap_pts),
        "min_clearance_behind_front_face_mm": round(min_clear * 1000.0, 3),
        "required_mm": 12.0,
        "max_strap_x_m": round(max_x, 5),
        "plank_back_x_m": X_BACK,
        "bleed_through_vertices": bleed,
        "bleed_through_mm": 0.0 if bleed == 0 else round((max_x - X_BACK) * 1000.0, 3),
        "rays_missing_wood": misses,
    }
    rep["passed"] = bool(min_clear >= 0.012 and bleed == 0)
    return rep


# ----------------------------------------------------------------------------- bake relief
def height_oak():
    def fn(nb: wc.NB):
        x, y, z, co = nb.obj_xyz()
        grain_v = nb.combine(nb.math("MULTIPLY", x, 30.0), nb.math("MULTIPLY", y, 30.0), nb.math("MULTIPLY", z, 1.6))
        grain = nb.noise(grain_v, 4.0, 10.0, 0.62)
        fine = nb.noise(nb.combine(nb.math("MULTIPLY", y, 260.0), nb.math("MULTIPLY", z, 12.0), x), 1.0, 6.0, 0.6)
        dents = nb.math("POWER", nb.voronoi(co, 22.0), 0.35)
        nicks = nb.math("MULTIPLY", nb.math("GREATER_THAN", nb.noise(co, 9.0, 3.0, 0.7), 0.66), -0.6)
        h = nb.math("ADD", nb.math("MULTIPLY", grain, 0.95), nb.math("MULTIPLY", fine, 0.40))
        h = nb.math("ADD", h, nicks)
        return nb.math("ADD", h, nb.math("MULTIPLY", dents, 0.12))
    return fn


def _boss_inner_mask(nb: wc.NB):
    """True strictly on the concave inward-facing inner boss dome & sleeve, NEVER on the outer collar/dome."""
    x, y, z, _ = nb.obj_xyz()
    geo = nb.node("ShaderNodeNewGeometry")
    sep_n = nb.node("ShaderNodeSeparateXYZ")
    nb.link(geo.outputs["Normal"], sep_n.inputs[0])
    nx, ny, nz = sep_n.outputs[0], sep_n.outputs[1], sep_n.outputs[2]
    r = nb.vmath("LENGTH", nb.combine(0.0, y, z))
    # Radial dot with (0,y,z): negative on inward-facing inner sleeve/dome, positive on outer collar/dome!
    rdot = nb.math("ADD", nb.math("MULTIPLY", y, ny), nb.math("MULTIPLY", z, nz))
    facing_in = nb.math("MAXIMUM", nb.math("LESS_THAN", nx, -0.10), nb.math("LESS_THAN", rdot, -0.0015))
    return nb.math("MULTIPLY", nb.math("LESS_THAN", r, 0.072),
                   nb.math("MULTIPLY", nb.math("GREATER_THAN", x, 0.005), facing_in))


def height_iron():
    def fn(nb: wc.NB):
        x, y, z, co = nb.obj_xyz()
        is_inner = _boss_inner_mask(nb)
        scale = nb.math("SUBTRACT", 1.0, nb.math("MULTIPLY", is_inner, 0.85))
        ham = nb.math("POWER", nb.voronoi(co, 85.0), 0.55)
        pit = nb.noise(co, 360.0, 4.0, 0.6)
        raw = nb.math("ADD", nb.math("MULTIPLY", ham, 0.65), nb.math("MULTIPLY", pit, 0.18))
        return nb.math("MULTIPLY", raw, scale)
    return fn


def ao_mult_iron():
    def fn(nb: wc.NB):
        is_inner = _boss_inner_mask(nb)
        return nb.math("SUBTRACT", 1.0, nb.math("MULTIPLY", is_inner, 0.78))
    return fn


def height_leather():
    def fn(nb: wc.NB):
        x, y, z, co = nb.obj_xyz()
        pebble = nb.math("MULTIPLY", nb.math("SUBTRACT", 1.0, nb.voronoi(co, 240.0)), 0.35)
        a = nb.math("MULTIPLY", nb.noise(co, 360.0, 6.0, 0.65), 0.35)
        b = nb.math("MULTIPLY", nb.noise(co, 75.0, 3.0, 0.55), 0.22)
        return nb.math("ADD", pebble, nb.math("ADD", a, b))
    return fn


# ----------------------------------------------------------------------------- main
def main():
    wc.reset_scene()
    planks = build_planks()
    planks_audit = planks.copy()
    planks_audit.data = planks.data.copy()
    planks_audit.name = "TMP_PlanksAudit"
    bpy.context.scene.collection.objects.link(planks_audit)

    bm = wc.new_bm()
    build_iron(bm)
    build_back(bm)
    strap_vert_refs = build_straps(bm)
    strap_pts = [v.co.copy() for v in strap_vert_refs]
    wc.finalize_bmesh(bm)
    rest = wc.bm_to_object(bm, "TMP_Rest")
    clr = strap_clearance(planks_audit, strap_pts)
    bpy.data.objects.remove(planks_audit, do_unlink=True)
    WORK.mkdir(parents=True, exist_ok=True)
    (WORK / "strap_clearance_bvh.json").write_text(json.dumps(clr, indent=2), encoding="utf-8")
    print(f"[weapons] strap clearance: {clr}", flush=True)
    if not clr["passed"]:
        raise SystemExit("Strap clearance audit FAILED")

    # planks have the sharp_deg layer too (tagged in build_planks) -> join keeps the attribute.
    # Give both objects the same slot list first so join keeps material indices.
    tmp_mats = [bpy.data.materials.new(mid + "_tmp") for mid in SLOTS]
    for o in (planks, rest):
        if o is planks:
            o.data.materials.clear()  # planks are all slot 0 (oak); boolean may have added a slot
        assert len(o.data.materials) == 0
        for m in tmp_mats:  # (materials.clear() would wipe rest's material_index attribute)
            o.data.materials.append(m)
    obj = wc.join([planks, rest], "SM_Shield")
    assert len(obj.data.materials) == len(SLOTS), list(obj.data.materials)
    wc.hard_surface_normals(obj, 30.0)
    wc.unwrap_dual_uv(obj, angle_deg=60.0, margin=0.003)
    specs = wc.load_bible()
    baked = wc.bake_maps(obj, "Shield", TEX, WORK, {0: height_oak(), 1: height_iron(), 2: height_leather()},
                         bump_dist={0: 0.0013, 1: 0.0008, 2: 0.0011}, ao_distance=0.18,
                         ao_mult_fns={1: ao_mult_iron()})
    looks = {"MAT_Shield_Oak": {"albedo_scale": 0.72, "desat": 0.10, "occ_boost": 1.5},
             "MAT_Helmet_Iron": {"extra_rough": 0.08, "occ_boost": 1.3},
             "MAT_Leather_Wraps": {"albedo_scale": 0.7, "occ_boost": 1.3}}
    finals = [wc.build_final_material(mid, specs[mid], baked, **looks[mid]) for mid in SLOTS]
    for i, m in enumerate(finals):
        obj.data.materials[i] = m
    obj.location = (0, 0, 0)
    tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    dims = [round(v, 4) for v in obj.dimensions]
    wc.save_only(obj, BLEND)
    slots = wc.material_slot_entries(SLOTS, specs, baked)
    attach = {"mode": "socket", "bone_name": "hand_l", "socket_name": "Socket_HandL_Shield",
              "local_offset_m": [0.0, 0.0, 0.0]}
    extra = {
        "build": {
            "script": wc.rel(Path(__file__)),
            "source_strategy": "hard_surface_parametric",
            "dimensions_m": dims,
            "local_frame": "rear grip bar seated at x=-0.0095 (back rim of boss pocket), disc in Y-Z (d=0.684), deep umbo apex +0.1285, front +X, back -X",
            "planks": N_PLANKS, "rim_rivets": 16, "boss_rivets": 6,
            "umbo_outer_apex_x_m": 0.1285,
            "umbo_inner_apex_x_m": 0.1252,
            "grip_bar_center_x_m": -0.0095,
            "porpax_fit_mode": "conformal_polar_244deg_v3_straight_wrist_bracer",
            "porpax_wrap_deg": [212.0, -32.0],
            "relief_height_map": wc.rel(baked["height"]),
            "tris_at_build": tris,
        },
        "strap_clearance_bvh": clr,
    }
    mp = wc.write_manifest("Shield", "SM_Shield", BLEND, slots, attach, Path(__file__), extra)
    print(f"=== [SHIELD BUILT] tris={tris} dims={dims} blend={BLEND} manifest={mp} ===", flush=True)


if __name__ == "__main__":
    main()
