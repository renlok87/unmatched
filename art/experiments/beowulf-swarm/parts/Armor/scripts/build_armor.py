"""Build Beowulf V2 Armor ensemble (SK_Armor) fitted to the massive muscular UE 5.9 MetaHuman contract.

Strict V2 targets:
  - Polycount: 17,500 - 20,000 tris (strictly <= 20,000 tris for 95K Hero LOD0!), 0 N-gons, 0 non-manifold
  - Clearance: 0.0 mm penetration vs Layer_0_Body; reverse boot check >= +4.0 mm (0 poking body verts)
  - Proportions: 132cm MetaHuman barrel chest, 50cm shoulders, 48cm biceps exposed below mid-bicep sleeves,
    37.5cm forearms w/ beefy bracers (+ parts/Armor/bracer_fit_meta.json), 69cm thighs, 45cm calves
  - NEW Real 3D Fur-Card Boot Cuffs (Slot 5: MAT_BearFur_Strands, ~900-1,100 tris) mapped 1:1 on UVMap
    to the 2K Cycles OptiX fur strip baked from Blender 5.2 procedural_hair_node_assets.blend!
"""
from __future__ import annotations

import json
import math
import random
import sys
from collections import defaultdict
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

SCRIPTS = Path(__file__).resolve().parent
PART = SCRIPTS.parent
HERO = PART.parents[1]
sys.path.insert(0, str(SCRIPTS))
import armor_lib as AL  # noqa: E402
import uv_pack  # noqa: E402

random.seed(21)
bpy.ops.wm.read_factory_settings(use_empty=True)
LM = {
    k: Vector(v) if (isinstance(v, list) and len(v) == 3) else v
    for k, v in json.loads((HERO / "contract/landmarks.json").read_text()).items()
}
body = AL.Body(str(HERO / "contract/mannequin_canonical.blend"))
P0 = body.P0
N_BODY = len(P0)

# Dynamic MetaHuman S-curve torso centerline yc_at(z) computed directly from frozen Layer_0_Body!
_SPINE_BONES = {"pelvis", "spine_01", "spine_02", "spine_03", "clavicle_l", "clavicle_r", "thigh_l", "thigh_r"}
_YC_TABLE = []
for _zk in [0.65, 0.75, 0.85, 0.95, 1.05, 1.12, 1.20, 1.30, 1.40, 1.50, 1.58]:
    ys = [P0[i][1] for i in range(N_BODY) if abs(P0[i][2] - _zk) < 0.015 and body.dom[i] in _SPINE_BONES]
    if ys:
        _YC_TABLE.append((_zk, 0.5 * (min(ys) + max(ys))))


def yc_at(z: float) -> float:
    if z <= _YC_TABLE[0][0]:
        return _YC_TABLE[0][1]
    if z >= _YC_TABLE[-1][0]:
        return _YC_TABLE[-1][1]
    for i in range(len(_YC_TABLE) - 1):
        z0, y0 = _YC_TABLE[i]
        z1, y1 = _YC_TABLE[i + 1]
        if z0 <= z <= z1:
            t = (z - z0) / max(1e-6, z1 - z0)
            return y0 * (1.0 - t) + y1 * t
    return -0.035


YC_WAIST = yc_at(1.11)
print("INFO MetaHuman yc_at waist(1.11):", round(YC_WAIST, 4), "chest(1.40):", round(yc_at(1.40), 4), "hem(0.72):", round(yc_at(0.72), 4))

MAT_NAMES = [
    "MAT_Armor_Chainmail",
    "MAT_Gold_Norse",
    "MAT_Leather_Belt",
    "MAT_Leather_Wraps",
    "MAT_Trousers_Wool",
    "MAT_BearFur_Strands",
    "MAT_Gold_Norse_Buckle",
]
M_MAIL, M_GOLD, M_BELT, M_WRAP, M_WOOL, M_FUR, M_BUCKLE = range(7)
PB = AL.PartBuilder()
stats = {}
fur_card_uv0: dict[int, dict[int, tuple[float, float]]] = {}

# ============================================================================== body hull helpers
HULL_BONES = {"pelvis", "spine_01", "spine_02", "thigh_l", "thigh_r", "calf_l", "calf_r"}
hull_cache = {}


def body_hull_at(z: float, bones=HULL_BONES, slab: float = 0.014):
    key = (round(z, 4), tuple(sorted(bones)))
    if key in hull_cache:
        return hull_cache[key]
    yc = yc_at(z)
    pts = [
        (P0[i][0], P0[i][1] - yc)
        for i in range(N_BODY)
        if abs(P0[i][2] - z) < slab and body.dom[i] in bones
    ]
    h = AL.convex_hull_2d(pts)
    hull_cache[key] = h
    return h


def hull_r(h, th: float) -> float:
    return AL.ray_polygon(h, math.atan2(-math.cos(th), math.sin(th)))


def dir_xy(th: float) -> Vector:
    return Vector((math.sin(th), -math.cos(th), 0.0))


def smooth_ring_r(vals, iters=2):
    r = list(vals)
    n = len(r)
    for _ in range(iters):
        r = [(r[j - 1] + 2.0 * r[j] + r[(j + 1) % n]) * 0.25 for j in range(n)]
    return r


# ============================================================================== 1. HAUBERK TORSO (132cm barrel chest + welded traps + mid-bicep sleeves!)
TORSO_BONES = {
    "pelvis", "spine_01", "spine_02", "spine_03",
    "clavicle_l", "clavicle_r", "upperarm_l", "upperarm_r", "neck_01", "head",
}
bm = bmesh.new()
bidx = bm.verts.layers.int.new("bidx")
vmap = {}
for poly in body.polys:
    if not all(body.dom[i] in TORSO_BONES for i in poly):
        continue
    vs = []
    for i in poly:
        if i not in vmap:
            dom = body.dom[i]
            if dom.startswith("upperarm"):
                side = dom[-1]
                S0, E = LM[f"shoulder_{side}"], LM[f"elbow_{side}"]
                a = (E - S0).normalized()
                t = max(0.0, min(1.0, (Vector(P0[i]) - S0).dot(a) / max(1e-6, (E - S0).length)))
                # Generous chainmail sleeve flaring over huge 48cm MetaHuman bicep/deltoid
                d = 12.0 + 10.0 * t
            else:
                d = 11.5
            v = bm.verts.new(body.offset_pos(i, d))
            v[bidx] = i
            vmap[i] = v
        vs.append(vmap[i])
    try:
        bm.faces.new(vs)
    except ValueError:
        pass
bm.verts.ensure_lookup_table()

# Bridge the MetaHuman Head-to-Body neck/shoulder seam (two matching 46-vert boundary loops around z~1.55)
# so the hauberk seamlessly covers Beowulf's entire muscular trapezius & clavicles up to a snug Viking crew-neck!
seam_loops = []
for lp in AL.boundary_loops(bm):
    c = sum((v.co for v in lp), Vector()) / len(lp)
    if 1.50 <= c.z <= 1.60 and abs(c.x) < 0.05 and len(lp) >= 30:
        seam_loops.append(lp)
if len(seam_loops) == 2:
    seam_edges = []
    for lp in seam_loops:
        vset = set(lp)
        for v in lp:
            for e in v.link_edges:
                if e.is_boundary and e.other_vert(v) in vset and e not in seam_edges:
                    seam_edges.append(e)
    b_res = bmesh.ops.bridge_loops(bm, edges=seam_edges)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    print(f"INFO bridged MetaHuman head-to-body seam: {len(b_res['faces'])} quad faces")

N0 = LM["neck_base"]  # MetaHuman neck base [0.0, +0.00686, 1.59677]


def f_collar(p: Vector) -> float:
    dx, dy = p.x - N0.x, p.y - N0.y
    d = math.hypot(dx, dy)
    th = math.atan2(dy, dx)
    # Snug heroic Viking crew-neck around thick 44.5cm neck, covering full traps & clavicles (front scoops gently)
    R = 0.098 + 0.016 * max(0.0, -math.sin(th)) - 0.004 * max(0.0, math.sin(th))
    z_top = 1.635 - 0.032 * max(0.0, -math.sin(th)) + 0.012 * max(0.0, math.sin(th))
    return max(p.z - z_top, min(R - d, p.z - 1.54))


def make_f_sleeve(side: str):
    sx = 1.0 if side == "l" else -1.0
    S0, E = LM[f"shoulder_{side}"], LM[f"elbow_{side}"]
    a = (E - S0).normalized()
    # Mid-bicep stop (~44% shoulder->elbow) strictly outside armpit/lat wall (x*sx > 0.245) -> ZERO armpit holes!
    C = S0 + (E - S0) * 0.44

    def f(p: Vector) -> float:
        w = p - S0
        along = w.dot(a)
        perp = (w - a * along).length
        return min((p - C).dot(a), 0.140 - perp, p.x * sx - 0.245)
    return f


AL.levelset_cut(bm, lambda p: 1.065 - p.z)
AL.levelset_cut(bm, f_collar)
AL.levelset_cut(bm, make_f_sleeve("l"))
AL.levelset_cut(bm, make_f_sleeve("r"))
AL.keep_largest_component(bm)

for _ in range(7):
    newco = {}
    for v in bm.verts:
        if v.is_boundary:
            nb = [e.other_vert(v) for e in v.link_edges if e.is_boundary]
            if len(nb) == 2:
                newco[v] = v.co * 0.5 + (nb[0].co + nb[1].co) * 0.25
    for v, c in newco.items():
        v.co = c

AL.relax(bm, body, iters=12, lam=0.48, min_off=0.0090, boundary_lam=0.25)

# Heavy barrel-chested chainmail drape over massive 132cm chest & broad waist (NO skinny hourglass pinch!)
TORSO_HULL_BONES = {"pelvis", "spine_01", "spine_02", "spine_03", "clavicle_l", "clavicle_r"}


def torso_hull_r(z: float, th: float) -> float:
    z0 = math.floor(z / 0.01) * 0.01
    t = (z - z0) / 0.01
    h0 = body_hull_at(round(z0, 3), TORSO_HULL_BONES, 0.015)
    h1 = body_hull_at(round(z0 + 0.01, 3), TORSO_HULL_BONES, 0.015)
    r0 = hull_r(h0, th) if h0 else 0.16
    r1 = hull_r(h1, th) if h1 else r0
    return r0 * (1.0 - t) + r1 * t


for v in bm.verts:
    z = v.co.z
    dom = body.dom[v[bidx]]
    if z > 1.56 or dom.startswith("upperarm"):
        continue
    w = 0.96 * min(1.0, (1.56 - z) / 0.055)
    yc = yc_at(z)
    x, y = v.co.x, v.co.y - yc
    th = math.atan2(x, -y)
    r = math.hypot(x, y)
    # Broad muscular barrel chest + filled-out waist so chainmail hangs heroically like heavy byrnie
    chest_pad = 0.0050 * math.sin(math.pi * max(0.0, min(1.0, (z - 1.24) / 0.28))) if y < -0.02 else 0.0
    waist_t = max(0.0, min(1.0, (1.38 - z) / 0.30))
    waist_pad = 0.020 * (waist_t ** 0.85) * (0.88 + 0.12 * abs(math.sin(th)))
    rh = torso_hull_r(z, th) + 0.0135 + chest_pad + waist_pad
    if rh > r:
        nr = r + (rh - r) * w
        v.co.x = math.sin(th) * nr
        v.co.y = yc - math.cos(th) * nr

AL.relax(bm, body, iters=10, lam=0.45, min_off=0.0095, boundary_lam=0.18)
for v in bm.verts:
    v.co = body.push_out(v.co, 0.0085)
# Convert coplanar tri pairs on MetaHuman torso into clean quads where possible (preserves silhouette & trims overhead)
bmesh.ops.join_triangles(bm, faces=list(bm.faces), angle_face_threshold=0.55, angle_shape_threshold=0.65)
AL.triangulate_ngons(bm)
bm.normal_update()

# UVTile (metres): front/back torso panels split cleanly at side seams (zero spine Moire!)
uvl = bm.loops.layers.uv.new("UVTile")
R_TORSO = 0.210  # matches massive 132cm chest circumference (1.32 / 2pi = 0.210m!)
arm_axes = {}
for side, sx in (("l", 1.0), ("r", -1.0)):
    S0, E = LM[f"shoulder_{side}"], LM[f"elbow_{side}"]
    a = (E - S0).normalized()
    ref = Vector((sx, 0, 0))
    ref = (ref - a * ref.dot(a)).normalized()
    arm_axes[side] = (S0, a, ref, a.cross(ref))

for f in bm.faces:
    doms = [body.dom[v[bidx]] for v in f.verts]
    arm = [d for d in doms if d.startswith("upperarm")]
    cen = f.calc_center_median()
    yc_f = yc_at(cen.z)
    if len(arm) >= max(2, len(f.verts) - 1):
        side = arm[0][-1]
        S0, a, ref, ref2 = arm_axes[side]
        angs, coords = [], []
        for l in f.loops:
            w = l.vert.co - S0
            along = w.dot(a)
            pr = w - a * along
            ang = math.atan2(pr.dot(ref2), pr.dot(ref))
            angs.append(ang)
            coords.append(along)
        if max(angs) - min(angs) > math.pi:
            angs = [x + 2 * math.pi if x < 0 else x for x in angs]
        for l, ang, al in zip(f.loops, angs, coords):
            l[uvl].uv = (ang * 0.088, al)
    elif cen.y < yc_f:
        for l in f.loops:
            x, y = l.vert.co.x, l.vert.co.y - yc_at(l.vert.co.z)
            ang = math.atan2(x, max(1e-4, -y))
            l[uvl].uv = (ang * R_TORSO, l.vert.co.z)
    else:
        for l in f.loops:
            x, y = l.vert.co.x, l.vert.co.y - yc_at(l.vert.co.z)
            ang = math.atan2(-x, max(1e-4, y))
            l[uvl].uv = (ang * R_TORSO + 0.72, l.vert.co.z)

loops = AL.boundary_loops(bm)
loop_info = []
for lp in loops:
    c = sum((v.co for v in lp), Vector()) / len(lp)
    kind = (
        "collar" if (c.z > 1.48 and abs(c.x) < 0.14)
        else ("sleeve_l" if c.x > 0.20 else ("sleeve_r" if c.x < -0.20 else ("waist" if c.z < 1.18 else "other")))
    )
    loop_info.append((kind, [v.co.copy() for v in lp], len(lp)))
print("INFO torso loops", [(k, n) for k, _, n in loop_info])
tv, tf, tu = AL.bm_to_part(bm)
torso_verts, torso_faces = tv, tf
PB.add(tv, tf, tu, M_MAIL, "hauberk_torso")
torso_bvh = AL.bvh_from_lists(tv, tf)
bm.free()

# ============================================================================== 2. SPLIT KNEE-LENGTH MAIL SKIRT (69cm thighs clearance!)
Z_TOP, Z_HEM, Z_SPLIT = 1.115, 0.720, 0.925
NR, NC = 13, 48
zs = [Z_TOP - (Z_TOP - Z_HEM) * i / (NR - 1) for i in range(NR)]
skirt_R = []
prev = None
for i, z in enumerate(zs):
    h = body_hull_at(z)
    k = (Z_TOP - z) / (Z_TOP - Z_HEM)
    # Generous clearance over the massive 69cm MetaHuman thighs + heroic A-line war-skirt flare!
    off = 0.032 + 0.048 * (k ** 0.88)
    row = []
    for j in range(NC):
        th = 2 * math.pi * j / NC
        r = hull_r(h, th) + off
        if prev is not None:
            r = max(r, prev[j] + (0.0028 if k > 0.10 else 0.0))
        row.append(r)
    row = smooth_ring_r(row, 2)
    prev = row
    skirt_R.append(row)


def skirt_fold(th: float, z: float) -> float:
    k = max(0.0, (Z_TOP - z) / (Z_TOP - Z_HEM))
    A = 0.0062 * (k ** 1.35)
    return A * (0.65 * math.cos(6 * th) + 0.35 * math.cos(10 * th))


def skirt_radius(th: float, z: float) -> float:
    zc = min(Z_TOP, max(Z_HEM, z))
    fi = (Z_TOP - zc) / (Z_TOP - Z_HEM) * (NR - 1)
    i0 = min(NR - 2, int(fi))
    ti = fi - i0
    fj = (th % (2 * math.pi)) / (2 * math.pi) * NC
    j0 = int(fj) % NC
    tj = fj - int(fj)
    j1 = (j0 + 1) % NC
    r0 = skirt_R[i0][j0] * (1 - tj) + skirt_R[i0][j1] * tj
    r1 = skirt_R[i0 + 1][j0] * (1 - tj) + skirt_R[i0 + 1][j1] * tj
    return r0 * (1 - ti) + r1 * ti


sk_verts = []
idx = [[None] * (NC + 1) for _ in range(NR)]
for i, z in enumerate(zs):
    yc = yc_at(z)
    open_row = z < Z_SPLIT - 1e-6
    for j in range(NC + 1):
        if j == NC and not open_row:
            idx[i][j] = idx[i][0]
            continue
        th = 2 * math.pi * j / NC
        r = skirt_R[i][j % NC]
        if open_row:
            g = 0.025 * ((Z_SPLIT - z) / (Z_SPLIT - Z_HEM)) ** 0.85
            if j == 0:
                th += g / r
            elif j == NC:
                th -= g / r
        r += skirt_fold(th, z)
        p = Vector((0, yc, z)) + dir_xy(th) * r
        p = body.push_out(p, 0.012)
        idx[i][j] = len(sk_verts)
        sk_verts.append(p)

sk_faces, sk_uvs = [], []
rowlen = []
for i in range(NR):
    acc = [0.0]
    for j in range(1, NC + 1):
        acc.append(acc[-1] + (sk_verts[idx[i][j]] - sk_verts[idx[i][j - 1]]).length)
    rowlen.append(acc)
colv = [[0.0] * (NC + 1) for _ in range(NR)]
for j in range(NC + 1):
    for i in range(1, NR):
        colv[i][j] = colv[i - 1][j] + (sk_verts[idx[i][j]] - sk_verts[idx[i - 1][j]]).length

for i in range(NR - 1):
    for j in range(NC):
        a, b, c, d = idx[i][j], idx[i + 1][j], idx[i + 1][j + 1], idx[i][j + 1]
        sk_faces.append((a, b, c, d))
        ua = (rowlen[i][j] + rowlen[i + 1][j]) * 0.5
        ub = (rowlen[i][j + 1] + rowlen[i + 1][j + 1]) * 0.5
        sk_uvs.append([(ua, -colv[i][j]), (ua, -colv[i + 1][j]), (ub, -colv[i + 1][j + 1]), (ub, -colv[i][j + 1])])
PB.add(sk_verts, sk_faces, sk_uvs, M_MAIL, "hauberk_skirt", uv_split=0.72)
skirt_bvh = AL.bvh_from_lists(sk_verts, sk_faces)

# ============================================================================== 3. RAISED GOLD NORSE TRIMS
def orient_binormals(path, N, B, surf_bvh):
    score = 0.0
    step = max(1, len(path) // 12)
    for p, b in zip(path[::step], B[::step]):
        _, _, _, d_in = surf_bvh.find_nearest(p + b * 0.02)
        _, _, _, d_out = surf_bvh.find_nearest(p - b * 0.02)
        score += (d_out or 0) - (d_in or 0)
    if score < 0:
        B = [-b for b in B]
    return B


def add_trim(path, closed, surf_bvh, tag, T=0.0052, W=0.036, E=0.004):
    N, B = AL.surface_frames(path, surf_bvh, closed)
    B = orient_binormals(path, N, B, surf_bvh)
    prof = [
        (W - 0.0018, T),
        (-E + 0.0018, T),
        (-E, T * 0.45),
        (-E + 0.001, -0.0025),
        (W * 0.45, -0.0020),
        (W, 0.0008),
    ]
    v, f, _ = AL.sweep_profile(path, N, B, prof, closed_path=closed, cap=not closed)
    v = [body.push_out(p, 0.0045) for p in v]
    m = len(path)
    k = len(prof)
    U = [0.0]
    for i in range(1, m + (1 if closed else 0)):
        U.append(U[-1] + (path[i % m] - path[i - 1]).length)
    W_vis = max(0.01, (W - 0.0018) - (-E + 0.0018))
    u_scale = 0.044 / W_vis
    # Proportional V coordinates matching actual 3D profile edge lengths -> zero UV stretch on trim bevels!
    v_prof = [0.0]
    for j in range(k):
        p0, p1 = prof[j], prof[(j + 1) % k]
        seg_len = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
        v_prof.append(v_prof[-1] + seg_len * u_scale)
    uvs = []
    imax = m if closed else m - 1
    for i in range(imax):
        u0, u1 = U[i] * u_scale, U[i + 1] * u_scale
        for j in range(k):
            uvs.append([(u0, v_prof[j]), (u1, v_prof[j]), (u1, v_prof[j + 1]), (u0, v_prof[j + 1])])
    if not closed:
        for _ in (0, m - 1):
            for _ in range(1, k - 1):
                uvs.append([(0.0, 0.0), (0.018, 0.0), (0.018, 0.007)])
    PB.add(v, f, uvs, M_GOLD, tag, uv_split=0.80)
    return v, f


trim_geo = []
for kind, pts, _ in loop_info:
    if kind == "collar":
        path = AL.smooth_path(AL.resample_path(pts, 0.020, closed=True), 4, closed=True)
        trim_geo.append(add_trim(path, True, torso_bvh, "trim_collar", T=0.0052, W=0.028))
    elif kind in ("sleeve_l", "sleeve_r"):
        path = AL.smooth_path(AL.resample_path(pts, 0.020, closed=True), 4, closed=True)
        trim_geo.append(add_trim(path, True, torso_bvh, f"trim_{kind}", T=0.0056, W=0.038))

# Dead-level 360-deg hem trim (horizontal normals + vertical +Z binormals, zero twist/step at x=0!)
hem = AL.resample_path([sk_verts[idx[NR - 1][j]] for j in range(NC + 1)], 0.022, closed=False)
yc_hem = yc_at(Z_HEM)
for p in hem:
    p.z = Z_HEM
hem_N = [Vector((p.x, p.y - yc_hem, 0.0)).normalized() for p in hem]
hem_B = [Vector((0.0, 0.0, 1.0)) for _ in hem]
W_hem, T_hem, E_hem = 0.044, 0.0058, 0.004
hem_prof = [
    (W_hem - 0.0018, T_hem),
    (-E_hem + 0.0018, T_hem),
    (-E_hem, T_hem * 0.45),
    (-E_hem + 0.001, -0.0025),
    (W_hem * 0.45, -0.0020),
    (W_hem, 0.0008),
]
hv, hf, _ = AL.sweep_profile(hem, hem_N, hem_B, hem_prof, closed_path=False, cap=True)
hv = [body.push_out(p, 0.0045) for p in hv]
hm, hk = len(hem), len(hem_prof)
hU = [0.0]
for i in range(1, hm):
    hU.append(hU[-1] + (hem[i] - hem[i - 1]).length)
hW_vis = max(0.01, (W_hem - 0.0018) - (-E_hem + 0.0018))
hu_scale = 0.044 / hW_vis
hv_prof = [0.0]
for j in range(hk):
    p0, p1 = hem_prof[j], hem_prof[(j + 1) % hk]
    hv_prof.append(hv_prof[-1] + math.hypot(p1[0] - p0[0], p1[1] - p0[1]) * hu_scale)
huvs = []
for i in range(hm - 1):
    u0, u1 = hU[i] * hu_scale, hU[i + 1] * hu_scale
    for j in range(hk):
        huvs.append([(u0, hv_prof[j]), (u1, hv_prof[j]), (u1, hv_prof[j + 1]), (u0, hv_prof[j + 1])])
for _ in (0, hm - 1):
    for _ in range(1, hk - 1):
        huvs.append([(0.0, 0.0), (0.020, 0.0), (0.020, 0.008)])
PB.add(hv, hf, huvs, M_GOLD, "trim_hem", uv_split=0.80)
trim_geo.append((hv, hf))

apex_i = next(i for i, z in enumerate(zs) if z < Z_SPLIT - 1e-6) - 1
split_end_i = max(apex_i + 2, next((i for i, z in enumerate(zs) if z <= Z_HEM + 0.044), NR - 2))
for j, tag in ((0, "trim_split_l"), (NC, "trim_split_r")):
    pts = [sk_verts[idx[i][j]] for i in range(apex_i, split_end_i + 1)]
    if len(pts) >= 2:
        pts = AL.resample_path(pts, 0.020, closed=False)
        trim_geo.append(add_trim(pts, False, skirt_bvh, tag, T=0.0046, W=0.018, E=0.002))


def union_bvh(extra=()):
    vs, fs = [], []
    for (v, f) in [(torso_verts, torso_faces), (sk_verts, sk_faces)] + trim_geo + list(extra):
        base = len(vs)
        vs.extend(v)
        fs.extend(tuple(base + i for i in ff) for ff in f)
    return AL.bvh_from_lists(vs, fs)


mail_union = union_bvh()

# ============================================================================== 4. DIAGONAL BALDRIC + CLASP
A_ = Vector((-0.165, 0.018, 1.595))
B_ = Vector((0.195, -0.045, 1.080))
dxz = B_ - A_
pn = Vector((dxz.z, 0.0, -dxz.x)).normalized()
segs = []
for f in torso_faces:
    pts = []
    n = len(f)
    for k in range(n):
        p, q = torso_verts[f[k]], torso_verts[f[(k + 1) % n]]
        sp, sq = pn.dot(p - A_), pn.dot(q - A_)
        if (sp > 0) != (sq > 0):
            t = sp / (sp - sq)
            pts.append(p.lerp(q, t))
    if len(pts) == 2:
        segs.append((pts[0], pts[1]))


def chain_segments(segs, tol=2e-5):
    key = lambda p: (round(p.x / tol), round(p.y / tol), round(p.z / tol))  # noqa: E731
    adj = defaultdict(list)
    pos = {}
    for a, b in segs:
        ka, kb = key(a), key(b)
        pos[ka], pos[kb] = a, b
        adj[ka].append(kb)
        adj[kb].append(ka)
    seen = set()
    chains = []
    for start in list(adj):
        if start in seen:
            continue
        comp, stack = [], [start]
        while stack:
            c = stack.pop()
            if c in seen:
                continue
            seen.add(c)
            comp.append(c)
            stack.extend(adj[c])
        ends = [c for c in comp if len(adj[c]) == 1]
        cur = ends[0] if ends else comp[0]
        order = [cur]
        vis = {cur}
        while True:
            nx = [c for c in adj[cur] if c not in vis]
            if not nx:
                break
            cur = nx[0]
            vis.add(cur)
            order.append(cur)
        chains.append([pos[c] for c in order])
    return chains


chains = chain_segments(segs)
chains.sort(key=lambda c: sum((c[i + 1] - c[i]).length for i in range(len(c) - 1)), reverse=True)
bal = [p for p in chains[0] if p.z > 1.075]
bal = AL.smooth_path(AL.resample_path(bal, 0.016, closed=False), 4, closed=False)
bal = [mail_union.find_nearest(p)[0] or p for p in bal]


def ribbon_curved(path, base_bvh, width, lift_out, lift_in, mat, tag, closed=False, cap=True, ride_bvh=None, shoulder_boost=False):
    ride = ride_bvh or base_bvh
    N, B = AL.surface_frames(path, base_bvh, closed)
    rows = []
    sample_bs = (-width / 2, 0.0, width / 2)
    for p, n, b in zip(path, N, B):
        sh_extra = 0.0018 * max(0.0, min(1.0, (p.z - 1.46) / 0.10)) if shoulder_boost else 0.0
        top_pts, bot_pts = [], []
        for si, sb in enumerate(sample_bs):
            q = p + b * sb
            loc, n_hit, _, _ = ride.ray_cast(q + n * 0.09, -n, 0.18)
            if loc is None:
                loc, n_hit, _, _ = ride.find_nearest(q)
            nu = n_hit if (n_hit is not None and n_hit.dot(n) > 0.25) else n
            edge_drop = 0.0014 if si != 1 else 0.0
            top_pts.append(body.push_out(loc + nu * (lift_out - edge_drop + sh_extra), 0.005))
            bot_pts.append(body.push_out(loc + nu * (lift_in + sh_extra * 0.70), 0.0045))
        rows.append(top_pts + list(reversed(bot_pts)))
    m, k = len(rows), 6
    verts = [v for r in rows for v in r]
    U = [0.0]
    for i in range(1, m + (1 if closed else 0)):
        U.append(U[-1] + (path[i % m] - path[i - 1]).length)
    th = lift_out - lift_in
    Vp = [0.0, width * 0.5, width, width + th, width * 1.5 + th, 2 * width + th, 2 * width + 2 * th]
    faces, uvs = [], []
    imax = m if closed else m - 1
    for i in range(imax):
        i2 = (i + 1) % m
        for j in range(k):
            j2 = (j + 1) % k
            faces.append((i * k + j, i * k + j2, i2 * k + j2, i2 * k + j))
            uvs.append([(Vp[j], U[i]), (Vp[j + 1], U[i]), (Vp[j + 1], U[i + 1]), (Vp[j], U[i + 1])])
    if cap and not closed:
        for ii, flip in ((0, False), (m - 1, True)):
            q = [ii * k + j for j in range(k)]
            for t in range(1, k - 1):
                faces.append((q[0], q[t + 1], q[t]) if not flip else (q[0], q[t], q[t + 1]))
                uvs.append([(0, 0), (width * 0.5, th), (width, 0)])
    PB.add(verts, faces, uvs, mat, tag)
    return verts, faces


def ribbon(path, base_bvh, width, lift_out, lift_in, mat, tag, closed=False, cap=True, ride_bvh=None):
    ride = ride_bvh or base_bvh
    N, B = AL.surface_frames(path, base_bvh, closed)
    rows = []
    for p, n, b in zip(path, N, B):
        _, n_b, _, _ = body.bvh0.find_nearest(p)
        if n_b is not None and n.dot(n_b) < 0:
            n, b = -n, -b
        row = []
        for (sb, lift) in ((-width / 2, lift_out), (width / 2, lift_out), (width / 2, lift_in), (-width / 2, lift_in)):
            q = p + b * sb
            loc, _, _, _ = ride.ray_cast(q + n * 0.07, -n, 0.14)
            if loc is None:
                loc, _, _, _ = ride.find_nearest(q)
            row.append(body.push_out(loc + n * lift, 0.0045))
        rows.append(row)
    m = len(rows)
    verts = [v for r in rows for v in r]
    U = [0.0]
    for i in range(1, m + (1 if closed else 0)):
        U.append(U[-1] + (path[i % m] - path[i - 1]).length)
    th = lift_out - lift_in
    Vp = [0.0, width, width + th, 2 * width + th, 2 * width + 2 * th]
    faces, uvs = [], []
    imax = m if closed else m - 1
    for i in range(imax):
        i2 = (i + 1) % m
        for j in range(4):
            j2 = (j + 1) % 4
            faces.append((i * 4 + j, i * 4 + j2, i2 * 4 + j2, i2 * 4 + j))
            uvs.append([(Vp[j], U[i]), (Vp[j + 1], U[i]), (Vp[j + 1], U[i + 1]), (Vp[j], U[i + 1])])
    if cap and not closed:
        for ii, flip in ((0, False), (m - 1, True)):
            q = [ii * 4 + j for j in range(4)]
            faces.append((q[0], q[3], q[2], q[1]) if not flip else (q[0], q[1], q[2], q[3]))
            uvs.append([(0, 0), (0, th), (width, th), (width, 0)])
    PB.add(verts, faces, uvs, mat, tag)
    return verts, faces


bal_geo = ribbon_curved(bal, torso_bvh, 0.056, 0.0066, 0.0020, M_BELT, "baldric", ride_bvh=mail_union, shoulder_boost=True)


def add_box_on_surface(center, tangent, normal, length, width, height, mat, tag):
    t = tangent.normalized()
    n = (normal - t * normal.dot(t)).normalized()
    b = n.cross(t).normalized()
    hl, hw = length * 0.5, width * 0.5
    bev = min(hl, hw) * 0.18
    bot = [center + t * st * hl + b * sb * hw for st, sb in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    mid = [p + n * (height * 0.72) for p in bot]
    top = [center + t * st * (hl - bev) + b * sb * (hw - bev) + n * height for st, sb in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    verts = bot + mid + top
    faces = [(0, 3, 2, 1), (8, 9, 10, 11)]
    uvs = [
        [(0, 0), (0, width), (length, width), (length, 0)],
        [(0, 0), (length, 0), (length, width), (0, width)],
    ]
    for j in range(4):
        j2 = (j + 1) % 4
        faces.append((j, j2, 4 + j2, 4 + j))
        uvs.append([(0, 0), (0.02, 0), (0.02, height * 0.7), (0, height * 0.7)])
        faces.append((4 + j, 4 + j2, 8 + j2, 8 + j))
        uvs.append([(0, 0), (0.02, 0), (0.02, height * 0.3), (0, height * 0.3)])
    PB.add(verts, faces, uvs, mat, tag)


bal_front = [i for i, p in enumerate(bal) if p.y < yc_at(p.z) - 0.05 and 1.32 < p.z < 1.42]
if bal_front:
    bi = bal_front[len(bal_front) // 2]
    bp = bal[bi]
    bt = (bal[min(len(bal) - 1, bi + 1)] - bal[max(0, bi - 1)]).normalized()
    loc, bn, _, _ = torso_bvh.find_nearest(bp)
    add_box_on_surface(loc + bn * 0.0068, bt, bn, 0.038, 0.066, 0.0055, M_GOLD, "baldric_clasp")

# ============================================================================== 5. WIDE SNUG WAIST BELT (z = 1.062..1.162, centered on MetaHuman waist!)
BELT_NC = 48
mail_and_bal = union_bvh(extra=[bal_geo])


def belt_surface_r(z: float, th: float) -> float:
    yc = yc_at(z)
    d = dir_xy(th)
    loc, _, _, _ = mail_and_bal.ray_cast(Vector((0, yc, z)) + d * 0.60, -d, 0.55)
    if loc is not None:
        return math.hypot(loc.x, loc.y - yc)
    h = body_hull_at(z, bones={"pelvis", "spine_01", "spine_02", "thigh_l", "thigh_r"}, slab=0.015)
    return hull_r(h, th) + 0.018


belt_zs = [1.060, 1.064, 1.088, 1.112, 1.136, 1.160, 1.164]
belt_surf_rows = [smooth_ring_r([belt_surface_r(z, 2 * math.pi * j / BELT_NC) for j in range(BELT_NC)], 2) for z in belt_zs]
for _ in range(2):
    for k in range(2, 5):
        belt_surf_rows[k] = [
            max(belt_surf_rows[k][j], belt_surf_rows[k][j] * 0.5 + (belt_surf_rows[k - 1][j] + belt_surf_rows[k + 1][j]) * 0.25)
            for j in range(BELT_NC)
        ]

belt_pts, belt_outer_r = [], []
for k, z in enumerate(belt_zs):
    yc = yc_at(z)
    add = 0.0005 if k in (0, 6) else (0.0062 if k in (1, 5) else 0.0072)
    rr = [belt_surf_rows[k][j] + add for j in range(BELT_NC)]
    belt_outer_r.append(rr)
    belt_pts.append([Vector((0, yc, z)) + dir_xy(2 * math.pi * j / BELT_NC) * rr[j] for j in range(BELT_NC)])
bv, bf, bu = AL.loft_grid(belt_pts, closed=True)
PB.add(bv, bf, bu, M_BELT, "belt")

strap_spec = [(1.088, 2, 0.0004), (1.092, 2, 0.0040), (1.112, 3, 0.0042), (1.132, 4, 0.0040), (1.136, 4, 0.0004)]
strap_pts = [
    [Vector((0, yc_at(z), z)) + dir_xy(2 * math.pi * j / BELT_NC) * (belt_outer_r[ri][j] + add) for j in range(BELT_NC)]
    for z, ri, add in strap_spec
]
sv, sf, su = AL.loft_grid(strap_pts, closed=True)
PB.add(sv, sf, su, M_BELT, "belt_strap")

rmid = belt_outer_r[3]
BZ = 1.112
yc_bz = yc_at(BZ)
for side_ang, tag in ((-0.48, "keeper_r"), (0.48, "keeper_l")):
    d = dir_xy(side_ang)
    j_f = int(round((side_ang % (2 * math.pi)) / (2 * math.pi) * BELT_NC)) % BELT_NC
    c = Vector((0, yc_bz, BZ)) + d * (rmid[j_f] + 0.0012)
    add_box_on_surface(c, Vector((0, 0, 1)), d, 0.098, 0.019, 0.0068, M_BELT, tag)

for ang_deg in (-52, -36, 36, 52, -70, 70):
    th = math.radians(ang_deg)
    d = dir_xy(th)
    j_f = int(round((th % (2 * math.pi)) / (2 * math.pi) * BELT_NC)) % BELT_NC
    c = Vector((0, yc_bz, BZ)) + d * (rmid[j_f] + 0.0038)
    add_box_on_surface(c, Vector((0, 0, 1)), d, 0.010, 0.010, 0.0034, M_GOLD, f"stud_{ang_deg}")

front_r = rmid[0] + 0.0042

# ============================================================================== 6. TRIPO 5M SUN-WHEEL BUCKLE (1.08x heroic scale for 132cm torso!)
with bpy.data.libraries.load(str(PART / "work/buckle_low.blend"), link=False) as (df, dt):
    dt.objects = ["Buckle_Low"]
bme = dt.objects[0].data
p_m = dir_xy(-2 * math.pi / BELT_NC) * (rmid[-1] + 0.0042)
p_0 = dir_xy(0.0) * front_r
p_p = dir_xy(2 * math.pi / BELT_NC) * (rmid[1] + 0.0042)
a_, b_, c_ = (p_0 - p_m).length, (p_p - p_0).length, (p_p - p_m).length
area = ((p_0 - p_m).cross(p_p - p_m)).length * 0.5
Rc = max(0.10, a_ * b_ * c_ / max(1e-9, 4 * area))
by0 = yc_bz - front_r - 0.0005
BK_SCALE = 1.08
buck_verts = []
for v in bme.vertices:
    x, y, z = v.co.x * BK_SCALE, v.co.y * BK_SCALE, v.co.z * BK_SCALE
    yy = by0 + y + (x * x) / (2 * Rc)
    buck_verts.append(Vector((x, yy, BZ + z)))
buck_faces = [tuple(p.vertices) for p in bme.polygons]
uvb = bme.uv_layers["UVMap"]
buck_uv_raw = []
for p in bme.polygons:
    uvs_p = [tuple(uvb.data[li].uv) for li in p.loop_indices]
    # Detect hidden flat back-disc polygons (all verts at local y >= -0.0005) AND thin cylindrical rim-wall strip
    # (all V < 0.055): remap both to match the front disc's ~1:1 texel density on the antique-gold border!
    if all(bme.vertices[vi].co.y >= -0.0005 for vi in p.vertices):
        buck_uv_raw.append([(0.5 + bme.vertices[vi].co.x / 0.115 * 0.85, 0.5 + bme.vertices[vi].co.z / 0.115 * 0.85) for vi in p.vertices])
    elif all(uv[1] < 0.055 for uv in uvs_p):
        # Outer cylindrical rim sidewall: map along gold rim ring (r_uv in [0.435, 0.485] -> real gold texture & 1:1 texel density!)
        # Wait: keep uniform linear strip with matched V height (0.145) in the golden rim band [0.008..0.065] or map radially:
        pts_rim = []
        for vi in p.vertices:
            co = bme.vertices[vi].co
            ang = math.atan2(co.z, co.x)
            # Local y ranges from ~-0.015 (front edge) to ~0.000 (back edge); map to radial annulus r in [0.36, 0.485]
            t_y = max(0.0, min(1.0, -co.y / 0.016))
            r_uv = 0.365 + 0.115 * t_y
            pts_rim.append((0.5 + r_uv * math.cos(ang), 0.5 + r_uv * math.sin(ang)))
        buck_uv_raw.append(pts_rim)
    else:
        buck_uv_raw.append(uvs_p)
buck_uvtile = [[(buck_verts[vi].x, buck_verts[vi].z) for vi in f] for f in buck_faces]
buck_start = len(PB.faces)
buck_vbase = len(PB.verts)
buck_uv_bake = [{buck_vbase + vi: uv for vi, uv in zip(f, uvs)} for f, uvs in zip(buck_faces, buck_uv_raw)]
PB.add(buck_verts, buck_faces, buck_uvtile, M_BUCKLE, "buckle", uv_split=10.0)

# ============================================================================== 7. TWIN TONGUES, FINIALS & ANGLED SWORD FROG
ride_belt_area = union_bvh()


def front_path(x, z0, z1, step=0.018):
    pts = []
    n = max(2, int(abs(z0 - z1) / step))
    for k in range(n + 1):
        z = z0 + (z1 - z0) * k / n
        yc = yc_at(z)
        loc, _, _, _ = ride_belt_area.ray_cast(Vector((x, -1.0, z)), Vector((0, 1, 0)), 2.0)
        if loc is not None and loc.y < yc - 0.04:
            pts.append(loc)
        else:
            ll, _, _, _ = ride_belt_area.ray_cast(Vector((x - 0.036, -1.0, z)), Vector((0, 1, 0)), 2.0)
            lr, _, _, _ = ride_belt_area.ray_cast(Vector((x + 0.036, -1.0, z)), Vector((0, 1, 0)), 2.0)
            if ll is not None and lr is not None and ll.y < yc - 0.04 and lr.y < yc - 0.04:
                pts.append(Vector((x, min(ll.y, lr.y) - 0.002, z)))
            elif pts:
                pts.append(Vector((x, pts[-1].y, z)))
    return pts


tongue_geo = []
tongue_specs = [
    (0.000, 1.068, 0.842, 0.045, "tongue_center"),
    (0.096, 1.068, 0.865, 0.038, "tongue_left"),
]
for (x, z0, zend, w, tag) in tongue_specs:
    pth = AL.smooth_path(AL.resample_path(front_path(x, z0, zend), 0.018, False), 3, False)
    if abs(x) < 0.02:
        m = len(pth)
        verts, faces, uvs = [], [], []
        U = [0.0]
        for i in range(1, m):
            U.append(U[-1] + (pth[i] - pth[i - 1]).length)
        th = 0.0046
        Vp = [0.0, w, w + th, 2 * w + th, 2 * w + 2 * th]
        for i, p in enumerate(pth):
            fwd = 0.0060 * (i / max(1, m - 1))
            for (sx_o, sy_o) in ((-w / 2, -0.0072 - fwd), (w / 2, -0.0072 - fwd), (w / 2, -0.0026 - fwd), (-w / 2, -0.0026 - fwd)):
                verts.append(Vector((p.x + sx_o, p.y + sy_o, p.z)))
        for i in range(m - 1):
            for j in range(4):
                j2 = (j + 1) % 4
                faces.append((i * 4 + j, i * 4 + j2, (i + 1) * 4 + j2, (i + 1) * 4 + j))
                uvs.append([(Vp[j], U[i]), (Vp[j + 1], U[i]), (Vp[j + 1], U[i + 1]), (Vp[j], U[i + 1])])
        for ii, flip in ((0, False), (m - 1, True)):
            q = [ii * 4 + j for j in range(4)]
            faces.append((q[0], q[3], q[2], q[1]) if not flip else (q[0], q[1], q[2], q[3]))
            uvs.append([(0, 0), (0, th), (w, th), (w, 0)])
        PB.add(verts, faces, uvs, M_BELT, tag)
        g = (verts, faces)
    else:
        g = ribbon(pth, ride_belt_area, w, 0.0058, 0.0014, M_BELT, tag, ride_bvh=ride_belt_area)
    tongue_geo.append((pth, w, tag, g))


def add_finial(p_end, n, b, t_down, w, tag, ride, extra_fwd=0.0):
    outline = [(-w / 2, 0.012), (w / 2, 0.012), (w / 2, -0.014), (0.0, -0.044), (-w / 2, -0.014)]
    inner = [(x * 0.62, (y + 0.005) * 0.62 - 0.004) for x, y in outline]

    def place(xy, lift):
        q = p_end + b * xy[0] + t_down * (-xy[1])
        if abs(p_end.x) < 0.02:
            return q + n * (lift + extra_fwd)
        loc, _, _, _ = ride.ray_cast(q + n * 0.06, -n, 0.12)
        if loc is None or loc.y > yc_at(p_end.z) - 0.04:
            loc = q
        return loc + n * (lift + extra_fwd)

    o_top = [place(xy, 0.0072) for xy in outline]
    o_bot = [place(xy, 0.0018) for xy in outline]
    i_top = [place(xy, 0.0095) for xy in inner]
    verts = o_top + o_bot + i_top
    k = len(outline)
    faces, uvs = [], []
    for j in range(k):
        j2 = (j + 1) % k
        faces.append((k + j, k + j2, j2, j))
        uvs.append([(0, 0), (0.012, 0), (0.012, 0.006), (0, 0.006)])
        faces.append((j, j2, 2 * k + j2, 2 * k + j))
        uvs.append([outline[j], outline[j2], inner[j2], inner[j]])
    for t in range(1, k - 1):
        faces.append((2 * k, 2 * k + t, 2 * k + t + 1))
        uvs.append([inner[0], inner[t], inner[t + 1]])
        faces.append((k, k + t + 1, k + t))
        uvs.append([outline[0], outline[t + 1], outline[t]])
    PB.add(verts, faces, uvs, M_GOLD, tag)


ride_with_tongues = union_bvh(extra=[g for (_, _, _, g) in tongue_geo])
for (pth, w, tag, _) in tongue_geo:
    p_end = pth[-1]
    _, n, _, _ = ride_belt_area.find_nearest(p_end)
    extra_f = 0.0
    if abs(p_end.x) < 0.02:
        n = Vector((0.0, -1.0, 0.0))
        extra_f = 0.0065
    t_down = Vector((0, 0, -1))
    t_down = (t_down - n * t_down.dot(n)).normalized()
    b = n.cross(t_down).normalized()
    add_finial(p_end, n, b, t_down, w * 1.15, f"fin_{tag}", ride_with_tongues, extra_fwd=extra_f)

frog_pts = []
for k in range(9):
    t = k / 8.0
    z = 1.068 - 0.145 * t
    th = math.radians(-26.0 - 24.0 * t)
    d = dir_xy(th)
    loc, _, _, _ = ride_belt_area.ray_cast(Vector((0, yc_at(z), z)) + d * 0.60, -d, 0.55)
    if loc is not None:
        frog_pts.append(loc)
frog_pts = AL.smooth_path(AL.resample_path(frog_pts, 0.018, False), 3, False)
ribbon(frog_pts, ride_belt_area, 0.034, 0.0056, 0.0014, M_BELT, "frog_strap", ride_bvh=ride_belt_area)
if len(frog_pts) >= 5:
    fp = frog_pts[4]
    ft = (frog_pts[5] - frog_pts[3]).normalized()
    _, fn, _, _ = ride_belt_area.find_nearest(fp)
    add_box_on_surface(fp + fn * 0.0048, ft, fn, 0.017, 0.040, 0.0052, M_GOLD, "frog_clasp")

# ============================================================================== 8. BEEFY LACED FOREARM BRACERS (37.5cm forearms + bracer_fit_meta.json!)
def arm_section_accept(side):
    sx = 1.0 if side == "l" else -1.0
    return lambda loc: loc.x * sx > 0.28


bracer_meta = {"hero_version": "V2_MetaHuman", "units": "meters"}
for side in ("l", "r"):
    E, W = LM[f"elbow_{side}"], LM[f"wrist_{side}"]
    arm_vec = W - E
    arm_len = arm_vec.length
    a = arm_vec.normalized()
    u0 = Vector((0, 0, 1))
    u0 = (u0 - a * u0.dot(a)).normalized()
    # Tightly sculpted around thick 37.5cm forearms (t = 0.35..0.92), leaving muscular upper forearm/elbow exposed!
    ts = [0.35, 0.365] + [0.39 + (0.90 - 0.39) * k / 7 for k in range(8)] + [0.915, 0.925]
    offs = [0.0022, 0.0068] + [0.0074] * 8 + [0.0068, 0.0022]
    centers = [E + arm_vec * t for t in ts]
    fr = AL.frames_along(centers, u0)
    NCW = 18
    rows, cens = [], []
    for c, (_, u, v), off in zip(centers, fr, offs):
        c2, hull = AL.section_hull(body.bvh0, c, u, v, n_rays=44, max_ray=0.16, accept=arm_section_accept(side))
        row = []
        for j in range(NCW):
            ang = 2 * math.pi * j / NCW
            r = AL.ray_polygon(hull, ang) + off
            row.append(body.push_out(c2 + (u * math.cos(ang) + v * math.sin(ang)) * r, 0.0045))
        rows.append(row)
        cens.append((c2, u, v))
    wv, wf, wu = AL.loft_grid(rows, closed=True)
    PB.add(wv, wf, wu, M_WRAP, f"wrap_base_{side}")
    base_bvh = AL.bvh_from_lists(wv, wf)

    hel_geo = []
    for hk, (ph, turns, lo, li) in enumerate(((0.0, 2.0, 0.0048, 0.0008), (math.pi, -2.0, 0.0068, 0.0012))):
        ride = base_bvh
        if hk == 1:
            vs, fs = list(wv), list(wf)
            for (hv, hf) in hel_geo:
                b0 = len(vs)
                vs.extend(hv)
                fs.extend(tuple(b0 + i for i in ff) for ff in hf)
            ride = AL.bvh_from_lists(vs, fs)
        path = []
        NS = 28
        for s in range(NS + 1):
            t = 0.39 + (0.90 - 0.39) * s / NS
            c = E + arm_vec * t
            ang = ph + 2 * math.pi * turns * s / NS
            k = min(len(cens) - 2, max(0, int((t - 0.39) / ((0.90 - 0.39) / 7)) + 2))
            _, u, v = cens[k]
            d = u * math.cos(ang) + v * math.sin(ang)
            loc, _, _, _ = base_bvh.ray_cast(c, d, 0.16)
            if loc is not None:
                path.append(loc)
        g = ribbon(path, base_bvh, 0.021, lo, li, M_BELT if hk == 1 else M_WRAP, f"wrap_strap_{side}{hk}", ride_bvh=ride)
        hel_geo.append(g)

    # Record exact bracer outer center & radius (including criss-cross straps!) for Wave 4 porpax fit!
    all_bv = list(wv) + [v for (hv, _) in hel_geo for v in hv]
    stations = {}
    for st_name, t_q in (("proximal", 0.48), ("mid", 0.64), ("distal", 0.80)):
        c_q = E + arm_vec * t_q
        near = [p for p in all_bv if abs((p - c_q).dot(a)) < 0.025]
        if near:
            # True cross-section centroid in the plane perpendicular to a
            mean_p = sum(near, Vector()) / len(near)
            c_plane = c_q + (mean_p - c_q) - a * (mean_p - c_q).dot(a)
            rs_p = [((p - c_plane) - a * (p - c_plane).dot(a)).length for p in near]
            stations[st_name] = {
                "t_elbow_to_wrist": t_q,
                "center_world_m": [round(x, 5) for x in c_plane],
                "outer_radius_mean_m": round(sum(rs_p) / len(rs_p), 5),
                "outer_radius_max_m": round(max(rs_p), 5),
            }
    mid_st = stations["mid"]
    bracer_meta[f"{side}_bracer"] = {
        "elbow_m": [round(x, 5) for x in E],
        "wrist_m": [round(x, 5) for x in W],
        "forearm_axis": [round(x, 5) for x in a],
        "bracer_t_range": [0.35, 0.925],
        "outer_center_world_m": mid_st["center_world_m"],
        "outer_radius_mean_m": mid_st["outer_radius_mean_m"],
        "outer_radius_max_m": mid_st["outer_radius_max_m"],
        "stations": stations,
    }

(PART / "bracer_fit_meta.json").write_text(json.dumps(bracer_meta, indent=2), encoding="utf-8")
print("INFO wrote bracer_fit_meta.json | left mid outer_r_max:", bracer_meta["l_bracer"]["outer_radius_max_m"])

# ============================================================================== 9. SCULPTED FOLDED RUS WOOL TROUSERS (69cm MetaHuman thighs!)
def leg_accept(sx):
    return lambda loc: loc.x * sx > 0.002 and loc.z < 0.96


for side, sx in (("l", 1.0), ("r", -1.0)):
    K, A = LM[f"knee_{side}"], LM[f"ankle_{side}"]
    H = Vector((0.108 * sx, yc_at(0.835), 0.835))
    NR_T, NC_T = 20, 28
    # Start at z=0.835 (cleanly below MetaHuman crotch z=0.85, still 11.5cm tucked inside mail skirt hem z=0.720!)
    zs_t = [0.835 - (0.835 - 0.42) * k / (NR_T - 1) for k in range(NR_T)]
    rows = []
    for z in zs_t:
        if z > K.z:
            c = H.lerp(K, (H.z - z) / max(1e-5, H.z - K.z))
        else:
            c = K.lerp(A, (K.z - z) / max(1e-5, K.z - A.z))
        c = Vector((c.x, c.y, z))
        u, v = Vector((sx, 0, 0)), Vector((0, -1, 0))
        c2, hull = AL.section_hull(body.bvh0, c, u, v, n_rays=48, max_ray=0.22, accept=leg_accept(sx))
        if z >= 0.78:
            off = 0.014
        elif z >= 0.70:
            t = (0.78 - z) / 0.08
            off = 0.014 + 0.026 * (t * t * (3 - 2 * t))
        elif z >= 0.49:
            t = (0.70 - z) / 0.21
            off = 0.040 + 0.012 * math.sin(math.pi * (t ** 0.78))
        elif z >= 0.45:
            t = (0.49 - z) / 0.04
            off = 0.040 - 0.031 * (t * t * (3 - 2 * t))
        else:
            off = 0.009

        raw_r = []
        for j in range(NC_T):
            ang = 2 * math.pi * j / NC_T
            d = u * math.cos(ang) + v * math.sin(ang)
            r_h = AL.ray_polygon(hull, ang)
            inner = max(0.0, -d.x * sx)
            # Keep clean inner-thigh clearance so thick 69cm MetaHuman thighs NEVER collide at x=0!
            o = off * (1.0 - 0.65 * inner)
            rear_atten = 0.45 if d.y > 0.15 else 1.0
            env = math.sin(math.pi * max(0.0, min(1.0, (0.82 - z) / 0.36)))
            diag_fold = 0.0105 * env * rear_atten * (
                0.70 * math.sin(3 * ang + 9.5 * z + (0.0 if sx > 0 else 1.8))
                + 0.30 * math.sin(2 * ang - 7.0 * z + 0.9)
            )
            gather = 0.0
            if 0.475 < z < 0.68:
                g_env = math.sin(math.pi * (z - 0.475) / 0.205)
                phase = (z - 0.48) * 2 * math.pi / 0.060 + 0.65 * math.sin(ang + 0.4 * sx)
                gather = 0.0100 * g_env * (0.65 + 0.35 * rear_atten) * math.sin(phase)
            r = max(r_h + 0.0055, r_h + o + diag_fold + gather)
            raw_r.append((d, r, r_h))
        rs_sm = smooth_ring_r([x[1] for x in raw_r], 2)
        row = []
        yc_z = yc_at(z)
        for (d, _, r_h), r in zip(raw_r, rs_sm):
            # On the inner thigh (where massive 69cm MetaHuman thighs nearly touch), clamp radius cleanly
            # so neither trouser tube ever crosses into the opposite leg!
            if -d.x * sx > 0.65 and z > 0.66:
                r = min(r, r_h + 0.0022)
            p = c2 + d * max(r_h + 0.0020, r)
            if p.x * sx < 0.0015:
                p.x = 0.0015 * sx
            if z >= Z_HEM - 0.006:
                dxy = Vector((p.x, p.y - yc_z, 0))
                ths = math.atan2(dxy.x, -dxy.y)
                rs_lim = skirt_radius(ths, z) - 0.0095 - abs(skirt_fold(ths, z))
                if dxy.length > rs_lim:
                    q = Vector((0, yc_z, z)) + dxy.normalized() * rs_lim
                    p = q if (q - c2).length > r_h + 0.0020 else c2 + d * (r_h + 0.0020)
            for _ in range(3):
                p = body.push_out(p, 0.0018)
            row.append(p)
        rows.append(row)
    for _ in range(2):
        new_rows = [rows[0]]
        for i in range(1, len(rows) - 1):
            nr = []
            for j in range(NC_T):
                p = rows[i][j] * 0.62 + (rows[i - 1][j] + rows[i + 1][j]) * 0.19
                for _ in range(3):
                    p = body.push_out(p, 0.0018)
                nr.append(p)
            new_rows.append(nr)
        new_rows.append(rows[-1])
        rows = new_rows
    tv_, tf_, tu_ = AL.loft_grid(rows, closed=True)
    PB.add(tv_, tf_, tu_, M_WOOL, f"trousers_{side}")

# ============================================================================== 10. TALL CROSS-LACED BOOTS + REAL 3D FUR-CARD BOOT CUFFS!
boot_reverse_audit = {}
for side, sx in (("l", 1.0), ("r", -1.0)):
    leg_pts = [P0[i] for i in range(N_BODY) if P0[i][0] * sx > 0.02 and P0[i][2] < 0.51]
    foot_body_pts = [Vector(p) for p in leg_pts if 0.009 <= p[2] <= 0.450]
    A = LM[f"ankle_{side}"]
    K = LM[f"knee_{side}"]

    def calf_xy(z_val: float):
        t_k = max(0.0, min(1.0, (z_val - A.z) / max(1e-5, K.z - A.z)))
        return A.x + (K.x - A.x) * t_k, A.y + (K.y - A.y) * t_k

    boot_zs = [
        0.000, 0.008, 0.014, 0.019,
        0.028, 0.039, 0.052, 0.068, 0.088,
        0.115, 0.150, 0.192, 0.240, 0.295, 0.352, 0.412, 0.468,
    ]
    NCB = 28
    raw_rows = []
    ring_centers = []
    for k, z in enumerate(boot_zs):
        if z <= 0.040:
            z_lo, z_hi = -0.005, 0.058
        elif z <= 0.075:
            z_lo, z_hi = z - 0.016, z + 0.018
        else:
            z_lo, z_hi = z - 0.016, z + 0.016
        spts = [(p[0], p[1]) for p in leg_pts if z_lo <= p[2] <= z_hi]
        if len(spts) < 5:
            spts = [(p[0], p[1]) for p in leg_pts if abs(p[2] - z) < 0.035]
        hull = AL.convex_hull_2d(spts)
        cx = sum(p[0] for p in hull) / len(hull)
        cy = sum(p[1] for p in hull) / len(hull)
        hl = [(p[0] - cx, p[1] - cy) for p in hull]
        ring_centers.append((cx, cy))

        if k in (0, 1):
            off = 0.0148
        elif k == 2:
            off = 0.0132
        elif k == 3:
            off = 0.0108
        elif z < 0.075:
            off = 0.0115
        else:
            off = 0.0115 + 0.0014 * math.sin(z * 2 * math.pi / 0.048) * (1.0 if 0.10 < z < 0.22 else 0.0)

        rs = []
        for j in range(NCB):
            ang = 2 * math.pi * j / NCB
            r = AL.ray_polygon(hl, ang) + off
            if z <= 0.082 and math.sin(ang) > 0.0:
                heel_prof = math.sin(ang) ** 1.35
                heel_add = 0.0068 if k <= 2 else (0.0046 * max(0.0, 1.0 - (z - 0.018) / 0.070))
                r += heel_add * heel_prof
            if z <= 0.058 and math.sin(ang) < 0.0:
                toe_prof = (-math.sin(ang)) ** 1.2
                z_boost = 1.0 if z <= 0.042 else max(0.25, 1.0 - (z - 0.042) / 0.022)
                r += 0.0100 * toe_prof * z_boost
            rs.append(r)
        rs = smooth_ring_r(rs, 2)
        row = [Vector((cx + math.cos(2 * math.pi * j / NCB) * rs[j], cy + math.sin(2 * math.pi * j / NCB) * rs[j], z)) for j in range(NCB)]
        raw_rows.append(row)

    for _ in range(2):
        for i in range(4, len(raw_rows) - 1):
            for j in range(NCB):
                p = raw_rows[i][j] * 0.65 + (raw_rows[i - 1][j] + raw_rows[i + 1][j]) * 0.175
                p.z = boot_zs[i]
                raw_rows[i][j] = p

    for i, row in enumerate(raw_rows):
        for j, p in enumerate(row):
            if i == 0:
                q = body.push_out(Vector((p.x, p.y, 0.015)), 0.010)
                raw_rows[i][j] = Vector((q.x, q.y, 0.0))
            else:
                q = body.push_out(p, 0.0085)
                q.z = max(0.001, q.z)
                raw_rows[i][j] = q

    # Reverse body-verts-vs-boot BVH guarantee (>= +4.0 mm everywhere!)
    for it_rev in range(8):
        bvv_t, bff_t, _ = AL.loft_grid(raw_rows, closed=True)
        sc_t = sum(raw_rows[0], Vector()) / NCB
        sc_t.z = 0.0
        bvv_t.append(sc_t)
        sci_t = len(bvv_t) - 1
        for j in range(NCB):
            bff_t.append(((j + 1) % NCB, j, sci_t))
        tc_t = sum(raw_rows[-1], Vector()) / NCB
        bvv_t.append(tc_t)
        tci_t = len(bvv_t) - 1
        top_off = (len(raw_rows) - 1) * NCB
        for j in range(NCB):
            bff_t.append((top_off + j, top_off + (j + 1) % NCB, tci_t))
        bm_chk = bmesh.new()
        bvs = [bm_chk.verts.new(v) for v in bvv_t]
        for f_ in bff_t:
            try:
                bm_chk.faces.new([bvs[idx_v] for idx_v in f_])
            except ValueError:
                pass
        bmesh.ops.recalc_face_normals(bm_chk, faces=list(bm_chk.faces))
        bm_chk.normal_update()
        bvh_chk = BVHTree.FromBMesh(bm_chk)
        bm_chk.free()

        min_inside_mm, worst_pt, bad_pts = 999.0, None, []
        for bp in foot_body_pts:
            loc, nrm, _, _ = bvh_chk.find_nearest(bp)
            if loc is None:
                continue
            signed_mm = (bp - loc).dot(nrm) * 1000.0
            if signed_mm > -4.0:
                bad_pts.append((bp, loc, nrm, signed_mm))
            if -signed_mm < min_inside_mm:
                min_inside_mm = -signed_mm
                worst_pt = [round(x, 4) for x in bp]
        boot_reverse_audit[side] = {
            "iter": it_rev,
            "min_clearance_mm": round(min_inside_mm, 2),
            "bad_verts": len(bad_pts),
            "worst_pt": worst_pt,
        }
        if not bad_pts:
            break
        for bp, loc, nrm, signed_mm in bad_pts:
            need = (signed_mm + 6.4) * 0.001
            for i in range(len(raw_rows)):
                if abs(boot_zs[i] - bp.z) > 0.065:
                    continue
                cx, cy = ring_centers[i]
                for j in range(NCB):
                    v = raw_rows[i][j]
                    d_v = (v - bp).length
                    if d_v < 0.072:
                        w = (1.0 - d_v / 0.072) ** 1.15
                        rad = Vector((v.x - cx, v.y - cy, 0.0))
                        if rad.length > 1e-5:
                            rad.normalize()
                        push_dir = (rad * 0.65 + Vector((nrm.x, nrm.y, max(0.0, nrm.z * 0.55))) * 0.35).normalized()
                        nv = v + push_dir * (need * w)
                        nv.z = 0.0 if i == 0 else max(boot_zs[i], nv.z)
                        raw_rows[i][j] = nv

    bvv, bff, buu = AL.loft_grid(raw_rows, closed=True)
    sole_c = sum(raw_rows[0], Vector()) / NCB
    sole_c.z = 0.0
    sci = len(bvv)
    bvv.append(sole_c)
    for j in range(NCB):
        j2 = (j + 1) % NCB
        bff.append((j2, j, sci))
        p0, p1 = raw_rows[0][j2], raw_rows[0][j]
        buu.append([(p0.x, p0.y), (p1.x, p1.y), (sole_c.x, sole_c.y)])
    PB.add(bvv, bff, buu, M_BELT, f"boot_{side}")
    boot_bvh = AL.bvh_from_lists(bvv, bff)

    # Diagonal instep straps
    for iy, tag_k in ((-0.092, "instep_a"), (-0.138, "instep_b")):
        ipth = []
        for s in range(17):
            ang = math.pi * (s / 16.0)
            y_here = iy + 0.018 * (1.0 - math.sin(ang))
            c = Vector((A.x, y_here, 0.006))
            d = Vector((math.cos(ang) * sx, 0.0, math.sin(ang)))
            loc, _, _, _ = boot_bvh.ray_cast(c + d * 0.28, -d, 0.27)
            if loc is not None and loc.z >= 0.005:
                ipth.append(loc)
        if len(ipth) >= 6:
            ipth = AL.smooth_path(AL.resample_path(ipth, 0.015, False), 2, False)
            ribbon(ipth, boot_bvh, 0.020, 0.0040, 0.0008, M_WRAP, f"boot_{tag_k}_{side}", ride_bvh=boot_bvh)

    # Ankle collar + criss-cross shaft straps
    ank_pth = []
    for j in range(22):
        ang = 2 * math.pi * j / 22
        d = Vector((math.cos(ang), math.sin(ang), 0.0))
        loc, _, _, _ = boot_bvh.ray_cast(Vector((A.x, A.y, 0.115)) + d * 0.26, -d, 0.24)
        if loc is not None:
            ank_pth.append(loc)
    ank_geo = ribbon(ank_pth, boot_bvh, 0.021, 0.0042, 0.0008, M_WRAP, f"boot_ank_{side}", closed=True, ride_bvh=boot_bvh)

    hel = [ank_geo]
    for hk, (ph, turns, lo, li) in enumerate(((0.2, 2.0, 0.0042, 0.0008), (0.2 + math.pi, -2.0, 0.0060, 0.0012))):
        vs, fs = list(bvv), list(bff)
        for (hv, hf) in hel:
            b0 = len(vs)
            vs.extend(hv)
            fs.extend(tuple(b0 + i for i in ff) for ff in hf)
        ride = AL.bvh_from_lists(vs, fs)
        path = []
        NS = 30
        for s in range(NS + 1):
            z = 0.115 + (0.405 - 0.115) * s / NS
            ang = ph + 2 * math.pi * turns * s / NS
            xc, yc = calf_xy(z)
            d = Vector((math.cos(ang), math.sin(ang), 0.0))
            loc, _, _, _ = boot_bvh.ray_cast(Vector((xc, yc, z)) + d * 0.26, -d, 0.24)
            if loc is not None:
                path.append(loc)
        g = ribbon(path, boot_bvh, 0.021, lo, li, M_WRAP, f"boot_strap_{side}{hk}", ride_bvh=ride)
        hel.append(g)

    # Cinched leather tie strap around upper boot fur-cuff root band (z = 0.464..0.480)
    tie_nc = 24
    tie_spec = [(0.463, 0.0010), (0.465, 0.0062), (0.479, 0.0062), (0.481, 0.0010)]
    xt, yt = calf_xy(0.465)
    tie_r = []
    for j in range(tie_nc):
        ang = 2 * math.pi * j / tie_nc
        d = Vector((math.cos(ang), math.sin(ang), 0.0))
        loc, _, _, _ = boot_bvh.ray_cast(Vector((xt, yt, 0.462)) + d * 0.28, -d, 0.26)
        tie_r.append(math.hypot(loc.x - xt, loc.y - yt) + 0.0145 if loc is not None else 0.096)
    tie_r = smooth_ring_r(tie_r, 1)
    tie_rows = [
        [Vector((xt + math.cos(2 * math.pi * j / tie_nc) * (tie_r[j] + add),
                 yt + math.sin(2 * math.pi * j / tie_nc) * (tie_r[j] + add), zt)) for j in range(tie_nc)]
        for zt, add in tie_spec
    ]
    tv_t, tf_t, tu_t = AL.loft_grid(tie_rows, closed=True)
    PB.add(tv_t, tf_t, tu_t, M_WRAP, f"cuff_tie_{side}")

    # ========================================================================== NEW V2: REAL 3D SHAGGY FUR-CARD BOOT CUFFS (MAT_BearFur_Strands)!
    # 3 cascading overlapping tiers of curved 3D shaggy fur cards per boot (44 cards/boot * 4 quads = 176 quads = 352 tris?
    # Let's use 3-segment curved cards (2 cols x 2 rows = 4 quads = 8 tris OR 1 col x 3 rows = 3 quads = 6 tris) ->
    # ~46 cards/boot * 2 boots * 4 quads (8 tris) = 368 quads = 736 tris + 16 crown cards * 2 * 3 quads = 96 quads = 192 tris
    # => 928 tris total across BOTH boots (464 quads = ~4.2% of total mesh faces -> keeps UVMap P95 <= 2.0x natively!)
    def add_fur_card_ring(n_cards: int, z_root: float, length: float, width: float, rad_root_off: float,
                          splay_mid: float, splay_tip: float, phase_off: float, u_windows, tag_prefix: str, n_rows: int = 2):
        # Each card is a softly cupped 2-col x n_rows curved 3D hair-card strip (outward convex cup so it reads thick in 3D!)
        for ci in range(n_cards):
            ang_c = 2 * math.pi * ci / n_cards + phase_off + random.uniform(-0.04, 0.04)
            zr = z_root + random.uniform(-0.004, 0.004)
            L = length * random.uniform(0.90, 1.12)
            W = width * random.uniform(0.92, 1.10)
            xc, yc = calf_xy(zr)
            rad_dir = Vector((math.cos(ang_c), math.sin(ang_c), 0.0))
            tan_dir = Vector((-math.sin(ang_c), math.cos(ang_c), 0.0))
            loc, _, _, _ = boot_bvh.ray_cast(Vector((xc, yc, min(0.464, zr))) + rad_dir * 0.28, -rad_dir, 0.26)
            rb = (loc - Vector((xc, yc, min(0.464, zr)))).length if loc is not None else 0.082

            # Build (n_rows+1) x 3 grid of vertices (left, center-cupped, right) from root (v=1) to tip (v=0)
            grid = []
            for ri in range(n_rows + 1):
                t = ri / n_rows  # 0=root -> 1=tip
                # Smooth outward arch then natural gravity drape toward tips
                arch = rad_root_off + splay_mid * math.sin(math.pi * (t ** 0.72)) + splay_tip * (t ** 1.25)
                z_here = zr - L * t
                # Slight organic angular drift at tips
                twist = (t ** 1.3) * random.uniform(-0.005, 0.005)
                # Slightly wider at root, gently tapered at tips
                hw = (W * 0.5) * (1.0 - 0.14 * t)
                c_row = []
                for cj, sx_u in enumerate((-1.0, 0.0, 1.0)):
                    cup = 0.0045 if cj == 1 else -0.0020  # convex 3D fur clump cup!
                    p = Vector((xc, yc, z_here)) + rad_dir * (rb + arch + cup) + tan_dir * (sx_u * hw + twist)
                    p = body.push_out(p, 0.012)
                    c_row.append(p)
                grid.append(c_row)

            # Emit faces with native [0..1] fur-strip UV0 (v=1 root -> v=0 wispy tips!)
            u0, u1 = u_windows[ci % len(u_windows)]
            # Randomly mirror U horizontally for natural variety
            if (ci + (1 if sx < 0 else 0)) % 2 == 1:
                u0, u1 = u1, u0
            um = 0.5 * (u0 + u1)
            f_start = len(PB.faces)
            v_base = len(PB.verts)
            c_verts = [p for row in grid for p in row]
            c_faces, c_uv_tile, c_uv_0 = [], [], []
            for ri in range(n_rows):
                v_hi = 1.0 - ri / n_rows
                v_lo = 1.0 - (ri + 1) / n_rows
                for cj, (ua, ub) in enumerate(((u0, um), (um, u1))):
                    a0 = ri * 3 + cj
                    b0 = ri * 3 + cj + 1
                    c0 = (ri + 1) * 3 + cj + 1
                    d0 = (ri + 1) * 3 + cj
                    # Outward winding (front faces +rad_dir)
                    c_faces.append((a0, d0, c0, b0))
                    # UVTile in real meters; UVMap (UV0) gets NATIVE [0..1] fur-tuft strip for Cycles & UE5 M_Mod_FurStrands!
                    c_uv_tile.append([(cj * W * 0.5, v_hi * L), (cj * W * 0.5, v_lo * L),
                                      ((cj + 1) * W * 0.5, v_lo * L), ((cj + 1) * W * 0.5, v_hi * L)])
                    c_uv_0.append([(ua, v_hi), (ua, v_lo), (ub, v_lo), (ub, v_hi)])
            PB.add(c_verts, c_faces, c_uv_tile, M_FUR, f"{tag_prefix}_{side}", uv_split=10.0)
            for fk, (fc, uv0s) in enumerate(zip(c_faces, c_uv_0)):
                fur_card_uv0[f_start + fk] = {v_base + vi: uv for vi, uv in zip(fc, uv0s)}

    u_wins = [(0.00, 0.50), (0.25, 0.75), (0.50, 1.00), (0.00, 0.50), (0.50, 1.00)]
    # Tier 1 (inner dense shaggy base collar right against boot top, z = 0.474 -> 0.372)
    add_fur_card_ring(18, 0.474, 0.102, 0.068, 0.005, 0.011, 0.013, 0.00, u_wins, "fur_inner", n_rows=2)
    # Tier 2 (outer cascading shaggy bear-fur mantle tufts, z = 0.484 -> 0.388, plush natural hang!)
    add_fur_card_ring(20, 0.484, 0.096, 0.066, 0.010, 0.017, 0.019, math.pi / 20, u_wins, "fur_outer", n_rows=2)
    # Tier 3 (upper rolled crown fur tufts tucked neatly under trouser blouse, z = 0.494 -> 0.424)
    add_fur_card_ring(16, 0.494, 0.072, 0.070, 0.008, 0.018, 0.015, math.pi / 16, u_wins, "fur_crown", n_rows=2)

print("INFO boot_reverse_audit", boot_reverse_audit)

# ============================================================================== BUILD OBJECT + NORMALS + CHECKS
ob = PB.to_object("SK_Armor", [bpy.data.materials.new(n) for n in MAT_NAMES])
me = ob.data
me.shade_smooth()
try:
    me.set_sharp_from_angle(angle=math.radians(52))
except Exception as e:  # noqa: BLE001
    print("INFO sharp-from-angle unavailable", e)

tags = me["part_tags"]
tag_attr = me.attributes["part_tag"].data
by_tag = {}
for p in me.polygons:
    by_tag.setdefault(tag_attr[p.index].value, []).append(p.index)

bm = bmesh.new()
bm.from_mesh(me)
bm.faces.ensure_lookup_table()
flip_faces = []
orient_report = {}
for tid, fids in by_tag.items():
    tname = tags[tid]
    sample = fids[:: max(1, len(fids) // 200)]
    score = 0.0
    for fi in sample:
        f = bm.faces[fi]
        c = f.calc_center_median()
        loc, _, _, _ = body.bvh0.find_nearest(c)
        score += (c - loc).normalized().dot(f.normal)
    score /= max(1, len(sample))
    orient_report[tname] = round(score, 3)
    if any(tname.startswith(p) for p in ("trim_", "baldric", "tongue_", "fin_", "frog_", "wrap_strap", "boot_strap", "boot_instep", "boot_ank", "cuff_tie", "keeper_", "stud_", "buckle")):
        bmesh.ops.recalc_face_normals(bm, faces=[bm.faces[fi] for fi in fids])
    elif score < 0:
        flip_faces.extend(bm.faces[fi] for fi in fids)
if flip_faces:
    bmesh.ops.reverse_faces(bm, faces=flip_faces)
bm.to_mesh(me)
bm.free()

tag_attr = me.attributes["part_tag"].data
pen = {}
pen_loc = {}
for p in me.polygons:
    t = tags[tag_attr[p.index].value]
    for vi in p.vertices:
        wp = me.vertices[vi].co
        loc, nrm, _, dist = body.bvh0.find_nearest(wp)
        if loc is None or dist > 0.06:
            continue
        s = (wp - loc).dot(nrm)
        if s < -0.0005:
            if -s * 1000 > pen.get(t, 0.0):
                pen_loc[t] = [round(x, 4) for x in wp]
            pen[t] = max(pen.get(t, 0.0), -s * 1000)

tris = sum(len(p.vertices) - 2 for p in me.polygons)
ngons = sum(1 for p in me.polygons if len(p.vertices) > 4)
zmin = min(v.co.z for v in me.vertices)
per_tag_tris = {}
for p in me.polygons:
    t = tags[tag_attr[p.index].value]
    per_tag_tris[t] = per_tag_tris.get(t, 0) + len(p.vertices) - 2

fur_tris = sum(v for k, v in per_tag_tris.items() if k.startswith("fur_"))
print("INFO penetration_mm", {k: round(v, 2) for k, v in pen.items()}, pen_loc)
print("INFO tris", tris, "(fur_cards:", fur_tris, ") ngons", ngons, "faces", len(me.polygons), "zmin", round(zmin, 5))
print("INFO per-part tris", per_tag_tris)

# ============================================================================== UVMap PACKING (with native [0..1] fur-card UV0!)
s_used = uv_pack.pack_uvmap(ob, buckle_mat=M_BUCKLE, buckle_uvs=(buck_start, buck_uv_bake), fur_mat=M_FUR, fur_uvs=fur_card_uv0)
print("INFO uv scale (UV units per metre)", round(s_used, 4))

for o in list(bpy.data.objects):
    if o is not ob:
        bpy.data.objects.remove(o, do_unlink=True)

stats.update({
    "tris": tris,
    "fur_card_tris": fur_tris,
    "ngons": ngons,
    "faces": len(me.polygons),
    "zmin": zmin,
    "per_part_tris": per_tag_tris,
    "penetration_mm": pen,
    "boot_reverse_audit": boot_reverse_audit,
    "orientation": orient_report,
    "uv_scale": s_used,
})
(PART / "work/build_stats.json").write_text(json.dumps(stats, indent=1))
bpy.ops.wm.save_as_mainfile(filepath=str(PART / "work/armor_build.blend"))
print("INFO saved armor_build.blend")
