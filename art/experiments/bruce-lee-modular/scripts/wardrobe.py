"""Fitted jersey, cotton tunic, wide trousers, conformal wraps and simulated sash."""

import math
import json

import bmesh
import bpy
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

from studio import (
    CONTRACT,
    UP,
    SIDES,
    check,
    weights,
    coords,
    set_coords,
    uv2,
    join,
    bind,
    apply,
    bake,
    rgb,
    preview_material,
    material,
    select_faces,
    ease,
    smooth,
    save_png,
)
from needlework import Shell, Fit, pose, rest, cc0, normals, bisect, thicken, borders
from scipy.ndimage import distance_transform_edt
import tension

V = Vector
PI = math.pi
TAU = 2 * PI
# The dye boundary and raised binding share this shallow cone.
STAND_SLOPE = 0.31
STAND_Z = 1.434 - STAND_SLOPE * 0.078
J = {k: V(v) for k, v in json.loads((CONTRACT / "landmarks.json").read_text())["joints"].items()}
DIRECTIONS = {s: (J["hand_" + s] - J["lowerarm_" + s]).normalized() for s, _ in SIDES}


def g(t, w):
    return np.exp(-((t / w) ** 2))


def area(body):
    """Partition covered skin into real material sections, keeping the welded vertex positions."""
    slots = {m.name[3:]: i for i, m in enumerate(body.data.materials)}
    for name in ("Shoulder", "Chest", "UpperArm", "InnerSleeve", "Wrist", "Legs"):
        slots[name] = len(body.data.materials)
        body.data.materials.append(material(name))
    for f in body.data.polygons:
        if f.material_index not in (0, 1):
            continue
        p = f.center
        a = abs(p.x)
        side = "l" if p.x > 0 else "r"
        s = (p - J["lowerarm_" + side]).dot(DIRECTIONS[side])
        if f.material_index == 0:
            # The native head extends onto the trapezius. Use the actual radial
            # footprint of the stand, leaving a margin inside its upper rim.
            yoke = p.z < 1.459 and math.hypot(a, p.y + 0.004) > 0.080
            region = "Shoulder" if p.z < 1.435 or yoke else "Head"
        elif a > 0.253 and p.z > 0.701:
            # Leave continuous visible skin under both cuff returns. The inner hidden strip
            # must be narrower than the cloth, including the last row of native triangles.
            # Inside the bend keep only the skin that clears the compressed
            # upper sleeve. Opposite the elbow crease the camera looks much
            # deeper up the cuff, so continue the forearm beneath the lining.
            radial = p - J["lowerarm_" + side] - s * DIRECTIONS[side]
            reach = ease(-0.005, 0.021, radial.y)
            region = (
                "UpperArm"
                if s < 0.073 - 0.069 * reach
                else "InnerSleeve"
                if s < 0.087 - 0.079 * reach
                else "Wrist"
                if 0.172 < s < (J["hand_" + side] - J["lowerarm_" + side]).length - 0.018
                else "Body"
            )
        elif p.z < 0.938:
            region = "Legs"
        else:
            region = "Chest"
        f.material_index = slots[region]
    body.data.update()


def joint_field(x, y, z):
    a = np.abs(x)
    shoulder, elbow, wrist = (np.asarray(J[k + "_l"], np.float32) for k in ("upperarm", "lowerarm", "hand"))

    def segment(s, e):
        d = e - s
        length = np.linalg.norm(d)
        u = ((a - s[0]) * d[0] + (y - s[1]) * d[1] + (z - s[2]) * d[2]) / length
        return u, s[1] + d[1] * u / length

    upper, mid = segment(shoulder, elbow)
    lower, dist = segment(elbow, wrist)
    arm = smooth(0.17, 0.232, a) * smooth(0.78, 0.96, z)
    fc = smooth(-0.048, 0.037, lower)
    center = mid + (dist - mid) * fc
    return arm, center, lower, upper


def cut(body, label):
    if label == "KungFuPants":
        obj = select_faces(
            body,
            lambda f: (
                f.material_index == 1
                and abs(f.calc_center_median().x) < 0.242
                and f.calc_center_median().z < 1.05
            ),
            "SK_BruceLee_" + label,
        )
        bisect(obj, V((0, 0, 0.984)), UP)
        bisect(obj, V((0, 0, 0.119)), UP, False)
    else:
        obj = select_faces(body, lambda f: f.material_index in (0, 1), "SK_BruceLee_" + label)
        bisect(obj, V((0, 0, 1.462 if label == "Tracksuit" else 1.469)), UP)
        for s, sign in SIDES:
            distance = 0.109 if label == "Tracksuit" else 0.134
            axis = DIRECTIONS[s]
            bisect(
                obj,
                J["lowerarm_" + s] + axis * distance,
                axis,
                True,
                lambda p: p.x * sign > 0.232 and p.z > 0.68,
            )
        bisect(obj, V((0, 0, 0.082 if label == "Tracksuit" else 0.814)), UP, False)
    # Relocate the shoulder yoke into an independent band of the original MetaHuman UV atlas.
    layer = obj.data.uv_layers[0]
    offset = 0.16 if label != "KungFuPants" else 0
    for f in obj.data.polygons:
        for index in f.loop_indices:
            p = layer.data[index]
            p.uv.y = (0.006 + p.uv.y * 0.141) if not f.material_index else offset + (1 - offset) * p.uv.y
    obj.data.materials.clear()
    obj.data.materials.append(material(label))
    for f in obj.data.polygons:
        f.material_index = 0
        f.use_smooth = True
    obj.data.update()
    # Increase density only on large panels. Topology and native deformation groups are retained.
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.remove_doubles(bm, verts=[v for v in bm.verts if v.is_boundary], dist=0.00008)
    long_edges = [e for e in bm.edges if e.calc_length() > (0.0096 if label == "Tracksuit" else 0.012)]
    bmesh.ops.subdivide_edges(bm, edges=long_edges, cuts=1, use_grid_fill=True)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    loops = borders(obj)
    print(
        label,
        "cut",
        len(obj.data.vertices),
        "borders",
        [
            (len(loop), [round(c, 3) for c in sum((obj.data.vertices[i].co for i in loop), V()) / len(loop)])
            for loop in loops
        ],
        flush=True,
    )
    return obj


def drape_seat(obj, pts):
    """Span the inseams with jersey before the first clearance pass."""
    x, y, z = pts.T.copy()
    a = np.abs(x)
    back = smooth(0.005, 0.069, y)
    front = smooth(-0.016, -0.098, y)
    weight = smooth(0.591, 0.706, z) * smooth(0.953, 0.835, z) * smooth(0.195, 0.126, a)
    # Stretch the cloth across the gap between the legs. The relief of each
    # quadriceps still drives a diagonal from the hip into the inseam.
    bridge = g(a - 0.053, 0.034) * g(z - 0.749, 0.066)
    pts[:, 1] -= front * (0.021 * bridge + 0.008 * g(a - 0.076, 0.063) * g(z - 0.71, 0.052))
    pts[:, 1] += back * (
        0.030 * g(a, 0.055) * g(z - 0.79, 0.077) + 0.019 * g(a - 0.071, 0.052) * g(z - 0.706, 0.041)
    )
    pts[:, 2] -= 0.018 * g(a - 0.043, 0.048) * g(z - 0.737, 0.054)
    pts[:, 0] -= np.sign(x) * 0.008 * g(a - 0.047, 0.042) * g(z - 0.687, 0.065) * smooth(0, 0.036, a)
    # Fair the drape and distribute the thigh rotation across the whole fold.
    edges = np.empty((len(obj.data.edges), 2), np.int32)
    obj.data.edges.foreach_get("vertices", edges.ravel())
    edges = np.vstack((edges, edges[:, ::-1]))
    i, j = edges[weight[edges[:, 0]] > 0].T
    count = np.maximum(1, np.bincount(i, minlength=len(pts)))

    def fair(p, repetitions):
        for _ in range(repetitions):
            avg = np.bincount(i, weights=p[j], minlength=len(p)) / count
            p += (avg - p) * weight * 0.55

    for axis in range(3):
        fair(pts[:, axis], 22 if axis == 1 else 9)
    rows = weights(obj)
    for key in ("pelvis", "thigh_l", "thigh_r", "thigh_twist_01_l", "thigh_twist_01_r"):
        field = np.array([row.get(key, 0.0) for row in rows])
        fair(field, 11)
        for idx in np.flatnonzero(weight):
            rows[idx][key] = field[idx]
    bind(obj, bpy.data.objects["ARM_Hero_Master"], rows)
    h = z - 0.753 - 0.64 * a + 0.006 * np.sin(24 * x)
    fan = 0.0054 * (g(h, 0.014) - 0.52 * g(h - 0.023, 0.019)) * smooth(0.176, 0.031, a)
    fan += 0.0037 * g(z - 0.732 - 0.49 * a, 0.015) * g(x - 0.094, 0.043)
    fan += 0.0030 * g(z - 0.832 - 0.53 * a, 0.019) * g(x + 0.092, 0.055)
    pts[:, 1] -= front * fan
    pts[:, 2] -= 0.011 * g(a, 0.036) * g(z - 0.708, 0.045)


def fit_flexion(obj, pts, label, orig):
    """Open the inseams and armholes before fitting the outer panel in guard."""
    from scipy.sparse import csr_matrix

    x, y, z = orig.T.copy()
    rows = weights(obj)
    names = [g.name for g in obj.vertex_groups]
    group = np.array([[row.get(k, 0) for k in names] for row in rows], np.float32)
    edges = np.empty((len(obj.data.edges), 2), np.int32)
    obj.data.edges.foreach_get("vertices", edges.ravel())
    i, j = np.vstack((edges, edges[:, ::-1])).T
    adj = csr_matrix((np.ones(len(i), np.float32), (i, j)), shape=(len(pts),) * 2)
    degree = np.maximum(1, np.asarray(adj.sum(axis=1)))
    signed_leg = np.array(
        [(1 if k.endswith("_l") else -1) if k.startswith(("thigh", "calf", "foot")) else 0 for k in names]
    )
    # The thighs nearly touch in the source stance. Use the LBS regions to
    # track the two panels even where the shell offset crossed the midline.
    seat = smooth(0.525, 0.656, z) * smooth(0.917, 0.819, z) * smooth(0.135, 0.047, abs(x))
    if label == "MandarinShirt":
        seat *= 0
    axilla = (
        smooth(0.104, 0.154, abs(x))
        * smooth(0.277, 0.213, abs(x))
        * smooth(1.128, 1.218, z)
        * smooth(1.352, 1.27, z)
        * smooth(0.092, 0.029, abs(y))
    )
    elbow = g(abs(x) - 0.311, 0.079) * g(z - 1.169, 0.079)
    knee = g(z - 0.451, 0.096)
    ankle = smooth(0.147, 0.091, z)
    back = smooth(0.86, 0.802, z) * (label == "MandarinShirt")
    # Preserve an open underarm and drape the panel downwards in the armhole.
    if label != "KungFuPants":
        well = (
            smooth(0.103, 0.152, abs(x))
            * smooth(0.267, 0.202, abs(x))
            * smooth(1.144, 1.212, z)
            * smooth(1.335, 1.278, z)
            * smooth(0.087, 0.038, abs(y - 0.009))
        )

        shift = pts - orig
        shift[:, 0] *= 1 - 0.98 * well
        shift[:, 2] += (-0.024 - (label == "MandarinShirt") * 0.008 - shift[:, 2]) * well
        shift[:, 1] += well * (0.010 * np.tanh(18 * (y - 0.007)) - shift[:, 1]) * 0.87
        pts[:] = orig + shift
        if label == "MandarinShirt":
            # Carry the lower hem around one continuous elliptical hip.
            theta = np.arctan2(y + 0.032, x)
            ellipse = np.stack((0.209 * np.cos(theta), -0.015 + 0.162 * np.sin(theta)), axis=1)
            pts[:, :2] += smooth(0.979, 0.847, z)[:, None] * (ellipse - pts[:, :2])
    field = np.maximum.reduce([seat, axilla, 0.84 * elbow, 0.79 * knee, ankle, back])
    for _ in range(19):
        group += (adj @ group / degree - group) * (0.63 * field[:, None])
    lateral = group @ signed_leg
    pts[:, 0] += (
        (label != "MandarinShirt")
        * lateral
        * smooth(0.104, 0.012, abs(x))
        * smooth(0.389, 0.563, z)
        * smooth(0.88, 0.765, z)
        * (0.013 + 0.018 * smooth(0.624, 0.728, z))
    )
    heel = smooth(0.192, 0.096, z)
    # Keep the outer sleeve creases away from the underarm.
    throat = g(abs(x) - 0.040, 0.044) * g(z - 1.409, 0.026) * g(y + 0.067, 0.048)
    relax = np.maximum.reduce([seat, 0.97 * axilla, 0.38 * heel, 0.91 * back, 0.345 * throat])
    for _ in range(43):
        pts += (adj @ pts / degree - pts) * (0.62 * relax[:, None])
    if label == "MandarinShirt":
        # Re-cut the lower band after stretching the pattern around the hips.
        bottom = z + 0.0038 + 0.0035 * np.cos(2 * theta)
        pts[:, 2] += (bottom - pts[:, 2]) * smooth(0.911, 0.835, z)
    if label == "Tracksuit":
        # Give the stand a continuous roll into the trapezius without
        # changing the rim or pinching the short seam at the nape.
        pts[:, 1] -= 0.0042 * throat
        roll = smooth(1.316, 1.4, z) * smooth(1.46, 1.407, z)
        pts[:, 1] += 0.0091 * roll * smooth(0.012, 0.073, y) * smooth(0.181, 0.084, abs(x))
    if label != "MandarinShirt":
        # At full collapse each knee bends through ~130 degrees. Spread
        # compression over the back of the knee while holding the front
        # patellar fold. The two hinge planes turn by different amounts.
        a, _, level = pts.T
        for side, sgn in SIDES:
            joint = np.asarray(J["calf_" + side])
            plane = (0.094, 0.996, 0) if side == "l" else (0.4065, 0.914, 0)
            depth = (pts - joint) @ np.asarray(plane)
            extent = 0.274 if label == "Tracksuit" else 0.29
            region = 0.14 + (extent - 0.14) * smooth(-0.064, 0.090, depth)
            along = level - joint[2]
            gk = smooth(0.316, 0.196, abs(along)) * smooth(
                -0.001, 0.006 + 0.027 * smooth(0.635, 0.72, level), abs(a)
            )
            gk *= a * sgn > 0
            # A short quadratic shoulder removes the hard derivative where
            # the joint reaches full influence. This avoids an outer thigh
            # crease as the trouser leg passes through the knee bend.
            q = along / region
            u = np.clip((abs(q) - 0.91) / 0.18, 0, 1)
            arc = np.where(abs(q) < 0.91, abs(q), 1 - 0.09 * (1 - u) ** 2)
            ratio = 0.5 + 0.5 * np.sign(q) * arc
            group *= (1 - gk)[:, None]
            group[:, names.index("thigh_" + side)] += ratio * gk
            group[:, names.index("calf_" + side)] += (1 - ratio) * gk
            field = np.maximum(field, gk)
    # The yoke and sleeve coupling is applied with the standing collar below.
    for idx in np.flatnonzero(field > 0.0005):
        rows[idx] = {k: float(v) for k, v in zip(names, group[idx]) if v > 1e-5}
    bind(obj, bpy.data.objects["ARM_Hero_Master"], rows)


def sculpt_cloth(obj, label):
    orig = coords(obj)
    # Smooth the loose garment before adding folds. No smoothing follows the clearance solve.
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    verts = [v for v in bm.verts if not v.is_boundary]
    for _ in range(8 if label == "Tracksuit" else 13):
        bmesh.ops.smooth_vert(bm, verts=verts, factor=0.43, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    pts = coords(obj)
    n = coords(obj, attr="normal")
    x, y, z = pts.T.copy()
    a = np.abs(x)
    arm, cy, t, upper = joint_field(x, y, z)
    legs = smooth(0.84, 0.64, z)
    sides = np.sign(x)
    jersey = label == "Tracksuit"
    wide = label == "KungFuPants"
    collar = smooth(1.415, 1.445, z)
    # A few offset compression folds, with each successive gathering at a different angle.
    fold = np.zeros(len(pts), np.float32)
    for center, angle, width, height in [
        (0.910, 0.35, 0.017, 0.004),
        (0.859, -0.31, 0.014, 0.005),
        (0.782, 0.72, 0.014, 0.006),
    ]:
        h = z - center - angle * (a - 0.076) - 0.009 * np.sin(18 * x + 27 * y + 22 * center)
        fold += (
            height * (g(h, width) - 0.77 * g(h + 0.015, width)) * (0.66 + 0.34 * np.cos(16 * x + center * 41))
        )
    # Compression fans are local and alternate between the inner and outer seam.
    creases = np.zeros(len(x), np.float32)
    local = a - 0.115
    for j, (height, slope, depth, width) in enumerate(
        [
            (0.119, -0.35, 0.004, 0.009),
            (0.152, 0.67, 0.0052, 0.012),
            (0.193, -0.42, 0.0037, 0.013),
            (0.251, 0.94, 0.0033, 0.016),
            (0.397, -0.66, 0.004, 0.018),
            (0.435, 0.50, 0.0046, 0.012),
            (0.474, -0.42, 0.004, 0.011),
            (0.524, 0.69, 0.0046, 0.013),
            (0.632, -0.7, 0.0029, 0.015),
        ]
    ):
        h = (
            z
            - height
            - slope * local
            - 0.008 * np.sin(24 * x + 21 * y + j * 1.67)
            - 0.005 * sides * math.sin(j * 0.91)
        )
        falloff = g(local - 0.029 * (-1) ** j, 0.063) * (0.65 + 0.35 * np.sin(33 * y + j * 0.64))
        creases += 1.26 * depth * (g(h, width) - 0.82 * g(h - 0.017, width)) * falloff
    for j in range(4):
        h = z - 0.123 - 0.032 * j - 0.48 * (-1) ** j * local + 0.009 * np.sin(42 * x + 21 * y + j)
        creases += (
            0.0042 * (g(h, 0.013) - 0.62 * g(h - 0.015, 0.012)) * g(local, 0.053) * smooth(0.015, -0.038, y)
        )
    hem = 0.0029 * g(z - 0.093, 0.006) + 0.0035 * g(z - 0.954, 0.009)
    waist = 0.0021 * g(z - 0.972, 0.008)
    sleeve = tension.sleeve(x, y, z, cy, t, upper)
    if wide:
        theta = np.arctan2(y + 0.02, a - (0.121 - 0.033 * z))
        folds = (0.0047 * np.sin(9 * theta + 5 * z) + 0.0030 * np.sin(15 * theta - 3 * z)) * smooth(
            0.95, 0.71, z
        )
        base = 0.014 + 0.022 * g(z - 0.525, 0.265) + 0.014 * g(z - 0.285, 0.15)
        base += fold * 0.94 + creases * 1.16 + folds * 0.8 + 0.0034 * g(z - 0.138, 0.006)
        base *= 0.48 + 0.52 * smooth(0.121, 0.201, z)
        base *= 0.54 + 0.46 * smooth(0.0, 0.038, a)
    else:
        base = 0.010 + 0.008 * legs + 0.004 * g(z - 1.138, 0.12) + 0.57 * fold + 1.80 * creases + hem + waist
        base += 0.0032 * g(z - 1.065, 0.093) + 0.0023 * g(z - 0.655, 0.098)
        if not jersey:
            base += 0.011 + 0.030 * smooth(1.093, 0.841, z)
            sleeve += 0.009
        base = base * (1 - arm) + arm * sleeve
        base += (
            0.0042 * g(a - 0.151 + 0.36 * (z - 1.336), 0.011) * g(z - 1.327, 0.076) * smooth(0.006, -0.064, y)
        )
        base = base * (1 - collar) + collar * (0.007 + 0.005 * g(z - 1.452, 0.013))
        base *= 0.58 + 0.42 * smooth(0.002, 0.024, a + smooth(0.755, 0.85, z))
    # Side seam floats over the muscle and gathers at the ankle. Ease at the inner thigh.
    outward = n.copy()
    outward[:, 2] *= 1 - 0.83 * legs
    outward[:, 0] *= 1 - 0.57 * (1 - smooth(0.005, 0.044, a)) * legs
    # Offsetting both sides of the pectoral fold by their own normals pinches a
    # wedge of jersey back through itself. At the fold the knit spans the chest
    # almost vertically. The shoulder seam and armholes remain independent.
    span = smooth(-0.022, -0.064, y) * smooth(0.157, 0.105, a)
    pec = span * smooth(1.172, 1.240, z) * smooth(1.369, 1.315, z)
    throat = span * smooth(1.366, 1.401, z) * smooth(1.459, 1.425, z) * smooth(0.108, 0.049, a)
    if not wide:
        ease_out = 0.93 * pec + 0.74 * throat
        outward[:, 2] *= 1 - ease_out
        outward[:, 1] += (-1 - outward[:, 1]) * ease_out
        outward[:, 0] *= 1 - 0.67 * ease_out
    pts += outward * np.maximum(0.006, base[:, None])
    if not wide:
        # A slightly convex chest run from the upper abdomen to the shoulder yoke.
        # Preserve the side compression and a low diagonal wrinkle on each side.
        depth = 0.133 + 0.002 * smooth(1.30, 1.199, z) - 0.82 * a**2
        depth -= 0.0023 * g(z - 1.254 + 0.36 * a, 0.015) * g(a - 0.102, 0.044)
        depth += 0.011 if not jersey else 0.0
        pts[:, 1] -= pec * np.maximum(0, depth + pts[:, 1]) * 0.82
        # A continuous stand above the zip with enough ease for the neck to rotate.
        depth = 0.067 + 0.059 * smooth(1.453, 1.371, z) - 1.53 * a**2
        if not jersey:
            depth += 0.009 * smooth(1.45, 1.396, z)
        pts[:, 1] -= throat * np.maximum(0, depth + pts[:, 1]) * 0.95
        pull = tension.panel(x, y, z) if jersey else tension.panel(-x, y, z + 0.063 * (1.29 - z) + 0.12 * x)
        pts += outward * ((1 - arm) * pull * (1.16 if jersey else 0.89))[:, None]
    # Bridge the centre seams. Keep the gathers on the upper thigh asymmetric.
    front = smooth(-0.01, -0.08, y)
    rear = smooth(0.0, 0.047, y)
    if wide or jersey:
        pts[:, 1] -= front * (
            0.016 * g(a - 0.058, 0.044) * g(z - 0.792, 0.072)
            + 0.006 * g(z - 0.81 - 0.51 * a - 0.146 * x, 0.017)
            - 0.002 * g(z - 0.791 - 0.59 * a - 0.128 * x, 0.021)
            + 0.004 * g(z - 0.735 - 0.63 * a + 0.173 * x, 0.021) * g(a - 0.061, 0.047)
        )
        pts[:, 1] += rear * 0.017 * g(a, 0.047) * g(z - 0.814, 0.084)
        pts[:, 2] -= 0.021 * g(a, 0.082) * g(z - 0.694, 0.061)
    else:
        pts[:, 1] += 0.030 * g(a, 0.072) * g(z - 0.815, 0.073) * rear
        pts[:, 2] += (0.821 - pts[:, 2]) * smooth(0.869, 0.813, z)
    if wide or jersey:
        pts[:, 2] -= legs * 0.007 * g(a - 0.087, 0.067) * g(z - 0.705, 0.075)
    if jersey:
        drape_seat(obj, pts)
        pts += outward * (tension.thigh(x, y, z) * smooth(0.92, 0.84, z))[:, None]
    fit_flexion(obj, pts, label, orig)
    if jersey:
        pts[:, 1] -= tension.hip_pull(*pts.T)
    set_coords(obj, pts)


def collar_weights(obj, arm):
    """Interpolate across the raglan seam and inner elbow, retaining the opening at the neck."""
    rows = weights(obj)
    points = coords(obj)
    x, y, z = points.T
    a = np.abs(x)
    # On the jacket, the sleeve cap turns around a continuous seam instead of a
    # sharp transition from the trunk to biceps. Give the placket its own centre.
    ramp = np.clip(0.5 + 0.5 * (a - 0.170 + 0.02 * y) / 0.116, 0, 1)
    shoulder = 0.84 * ramp + 0.16 * smooth(0, 1, ramp)
    shoulder *= smooth(1.07, 1.235, z) + smooth(1.235, 1.07, z) * smooth(0.139, 0.226, a)
    shoulder *= smooth(0.024, 0.1, a)
    shoulder += (1 - shoulder) * smooth(0.23, 0.31, a)
    neck = 0.35 * smooth(1.35, 1.47, z) * smooth(0.125, 0.056, a)
    clav = 0.55 * smooth(0.04, 0.166, a) * smooth(1.16, 1.335, z)
    upper = smooth(1.117, 1.305, z)
    trunk = (1 - shoulder) * (1 - neck) * (1 - clav)
    transfer = np.maximum(smooth(1.078, 1.203, z), smooth(0.193, 0.245, a) * smooth(0.934, 1.018, z))
    new = {"spine_04": trunk * (1 - upper), "spine_05": trunk * upper, "neck_01": (1 - shoulder) * neck}
    for side, sign in SIDES:
        active = sign * x > 0
        joint = J["lowerarm_" + side]
        axis = V((sign * 0.598, -0.335, -0.724)).normalized()
        dist = (points - np.asarray(joint)) @ np.asarray(axis)
        fraction = np.clip(0.5 + 0.5 * dist / 0.115, 0, 1)
        fore = (0.88 * fraction + 0.12 * smooth(0, 1, fraction)) * smooth(0.183, 0.274, a)
        new["lowerarm_" + side] = active * shoulder * fore
        new["upperarm_" + side] = active * shoulder * (1 - fore)
        new["clavicle_" + side] = active * (1 - shoulder) * (1 - neck) * clav
    # Retain the native deformation at the sleeve opening. Its radius is
    # measured from the forearm joint, independent of the direction of flexion.
    nape = 0.95 * smooth(1.342, 1.453, z) * smooth(0.19, 0.068, a)
    strip = smooth(1.288, 1.368, z) * smooth(0.063, 0.020, a) * smooth(-0.017, -0.047, y)
    throat = 0.87 * smooth(1.343, 1.467, z)
    suit = obj.name.endswith("_Tracksuit")
    for side, sign in SIDES:
        d = points - np.asarray(J["lowerarm_" + side])
        axis = np.array([sign * 0.598, -0.335, -0.724])
        dist = d @ axis / np.linalg.norm(axis)
        sleeve = smooth(-0.005, 0.068, dist) if suit else smooth(0.020, 0.086, dist)
        sleeve *= smooth(0.218, 0.274, sign * x) * smooth(0.94, 1.04, z)
        radial = np.asarray(DIRECTIONS[side])
        normal = d - (d @ radial)[:, None] * radial
        normal /= np.maximum(0.0001, np.linalg.norm(normal, axis=1, keepdims=True))
        points += 0.002 * sleeve[:, None] * normal
        transfer *= 1 - sleeve
    transfer *= 1 - nape
    points[:, 1] += 0.002 * g(z - 1.44, 0.04) * smooth(0.015, 0.065, y) * smooth(0.218, 0.08, a)
    set_coords(obj, points)
    for i in np.flatnonzero(transfer + nape):
        if strip[i] > 0:
            # Keep the raised centre-front zip straight under the chin.
            native = {key: w * (1 - strip[i]) for key, w in rows[i].items()}
            for name, amt in (("spine_05", 1 - throat[i]), ("neck_01", throat[i])):
                native[name] = native.get(name, 0) + strip[i] * amt
            rows[i] = native
        row = {key: w * (1 - transfer[i]) for key, w in rows[i].items()}
        for key, field in new.items():
            row[key] = row.get(key, 0) + field[i] * transfer[i]
        rows[i] = row
    bind(obj, arm, rows)


def visible_limits(body, label):
    """Only exposed regions adjacent to the cut affect a cuff. Covered regions are masked at runtime."""
    distals = {
        g.index
        for g in body.vertex_groups
        if g.name.split("_")[0] in ("index", "middle", "ring", "pinky", "thumb")
        and ("_02_" in g.name or "_03_" in g.name)
    }
    rejected = {
        v.index for v in body.data.vertices if any(g.group in distals and g.weight > 0.05 for g in v.groups)
    }
    faces = []
    for f in body.data.polygons:
        if f.material_index > 1 or any(i in rejected for i in f.vertices):
            continue
        p = f.center
        if label == "WristWraps" and abs(p.x) < 0.312:
            continue
        if label == "KungFuPants" and (abs(p.x) > 0.225 or p.z > 1.14):
            continue
        faces.append(tuple(f.vertices))
    return faces


def clearance(obj, body, arm, label, idx=None):
    """Back-project per-vertex signed BVH corrections using the exact inverse LBS matrix."""
    bind(obj, arm)
    faces = visible_limits(body, label)
    pose(arm)
    tree = BVHTree.FromPolygons([V(p) for p in coords(body, True)], faces)
    rows = weights(obj)
    matrices = {b.name: (b.matrix @ b.bone.matrix_local.inverted()).to_3x3() for b in arm.pose.bones}
    ids = list(range(len(rows)) if idx is None else idx)
    # Clearance for the front and rear torso follows the cloth guardrails.
    # Cuffs and the leg panels remain close to the skin under compression.
    limits = np.full(len(rows), 0.0031 if label == "WristWraps" else 0.0021, dtype=np.float32)
    zones = {}
    if label in ("Tracksuit", "MandarinShirt"):
        x, y, z = coords(obj).T
        center = (z > 1.043) & (z < 1.414) & (abs(x) < 0.172)
        zones["chest"] = center & (y < -0.054)
        zones["back"] = center & (y > 0.062)
        panel = smooth(0.999, 1.043, z) * smooth(1.454, 1.414, z) * smooth(0.215, 0.172, abs(x))
        limits += panel * (0.0050 * smooth(-0.015, -0.054, y) + 0.0095 * smooth(0.019, 0.062, y))
    signed_mm = np.full(len(rows), np.inf)
    inverse = {}
    totals = []
    for iteration in range(11):
        points = coords(obj, True)
        minimum = 1
        errors = []
        for i in ids:
            p = V(points[i])
            near, n, _, dist = tree.find_nearest(p)
            signed = math.copysign(dist, (p - near).dot(n))
            limit = float(limits[i])
            if label == "Sash":
                limit = 0.0117 if p.y > 0 else 0.0072
            minimum = min(minimum, signed)
            signed_mm[i] = signed * 1000
            if signed < limit - 0.00004:
                if iteration >= 6:
                    # Opposing surfaces in a bent elbow or axilla can flip the nearest normal
                    # each pass. Find the nearest point outside BOTH sides of the crease.
                    found = False
                    for mm in (1, 2, 3, 4, 6, 8, 10, 13, 17, 22, 27):
                        for j in range(72):
                            h = 1 - 2 * (j + 0.5) / 72
                            angle = j * 2.39996323
                            r = math.sqrt(1 - h * h)
                            axis = V((r * math.cos(angle), r * math.sin(angle), h))
                            q = p + axis * (mm * 0.001)
                            other, n2, _, dist2 = tree.find_nearest(q)
                            if dist2 > limit + 0.00013 and (q - other).dot(n2) > 0:
                                errors.append((i, axis, mm * 0.001))
                                found = True
                                break
                        if found:
                            break
                    if found:
                        continue
                errors.append((i, n, min(0.0045, limit - signed + 0.00012)))
        totals.append(len(errors))
        if iteration == 10 and errors:
            print(
                label,
                "unresolved",
                [
                    (
                        i,
                        tuple(round(x, 4) for x in obj.data.vertices[i].co),
                        tuple(round(x, 4) for x in points[i]),
                        round(amount, 6),
                    )
                    for i, n, amount in errors[:10]
                ],
            )
        if (not errors and iteration >= 7) or iteration == 10:
            break
        if not errors:
            continue
        for i, n, amount in errors:
            if i not in inverse:
                a = Matrix(((0, 0, 0), (0, 0, 0), (0, 0, 0)))
                for k, w in rows[i].items():
                    a += matrices[k] * w
                inverse[i] = a.inverted_safe()
            obj.data.vertices[i].co += inverse[i] @ (n * amount)
        obj.data.update()
        bpy.context.view_layer.update()
    print("FINAL verified min_idle_body_clearance", label, round(minimum * 1000, 4), "mm", totals, flush=True)
    result = {
        "min_idle_body_clearance_mm": round(minimum * 1000, 5),
        "torso_clearance_mm": {key: round(float(signed_mm[zone].min()), 5) for key, zone in zones.items()},
        "corrections": totals,
        "verified_vertices": len(ids),
        "frame": 15,
        "lbs": True,
        "post_clamp_smoothing": False,
    }
    rest(arm)
    obj.modifiers.clear()
    obj.parent = None
    return result


def atlas_pattern(p, n):
    x, y, z = p.transpose(2, 0, 1)
    a = np.abs(x)
    arm, center, dist, upper = joint_field(x, y, z)
    # From shoulder ridge to rolled-up elbow, then along the lateral side seam.
    yc = np.interp(
        z,
        [0.08, 0.23, 0.33, 0.46, 0.69, 0.82, 1.01, 1.16, 1.31, 1.43],
        [-0.008, 0.002, 0.009, -0.017, -0.034, -0.032, -0.034, -0.028, 0.010, 0.028],
    ).astype(np.float32)
    offset = abs(y - yc)
    rib = smooth(0.086, 0.117, a) * smooth(1.35, 1.295, z) * smooth(0.01, 0.36, np.abs(n[..., 0]))
    rib *= smooth(-0.03, 0.32, np.sign(x) * n[..., 0])
    # Limit the lateral torso stripe to the chest surface, never the inside of the sleeve.
    rib *= 1 - smooth(0.183, 0.213, a) * smooth(0.82, 1.13, z)
    sleeve = arm * smooth(0.168, 0.204, a) * smooth(-0.10, 0.28, np.sign(x) * n[..., 0] + 0.81 * n[..., 2])
    sleeve_width = abs(y - center)
    shoulder = smooth(0.071, 0.086, a) * smooth(1.32, 1.367, z) * smooth(0.20, 0.54, n[..., 2])
    shoulder *= smooth(0.25, 0.209, a)
    band = np.maximum(
        rib * smooth(0.0164, 0.0148, offset),
        np.maximum(
            sleeve * smooth(0.0176, 0.0156, sleeve_width), shoulder * smooth(0.0173, 0.0152, abs(y - 0.022))
        ),
    )
    # Stitched piping at the tape edges and a narrow joined waist, toes and sleeve ribbing.
    hem = (g(z - 0.966, 0.0019) + g(z - 0.943, 0.0019)) * (1 - arm)
    hem += 0.67 * g(a - 0.0019, 0.0018) * smooth(0.715, 0.832, z) * smooth(0.945, 0.938, z)
    hem += g(z - 0.096, 0.0034) * smooth(0.18, 0.05, z) + g(dist - 0.099, 0.0026) * arm
    stitching = g(offset - 0.0184, 0.0013) * rib + g(sleeve_width - 0.019, 0.0013) * sleeve
    ribbed = smooth(0.109, 0.095, z) + arm * smooth(0.084, 0.097, dist) + smooth(1.434, 1.446, z)
    return band, hem, stitching, ribbed


def paint(obj, label):
    hp = obj.copy()
    hp.data = obj.data.copy()
    bpy.context.scene.collection.objects.link(hp)
    sub = hp.modifiers.new("Panel finishing", "SUBSURF")
    sub.levels = 1
    apply(hp, sub)
    p = coords(hp)
    x, y, z = p.T
    n = coords(hp, attr="normal")
    if label == "Tracksuit":
        tape, hem, thread, rib = atlas_pattern(p[:, None, :], n[:, None, :])
        relief = (tape * 0.00072 + hem * 0.0012 + thread * 0.00041 + rib * 0.001).ravel()
    else:
        wind = 108 * x + 18 * y + 35 * z + 1.68 * np.sin(37 * y + 21 * z)
        relief = 0.00052 * np.sin(wind) + 0.00024 * np.sin(68 * x - 166 * z + 1.13 * np.cos(wind))
    set_coords(hp, p + n * relief[:, None])
    maps, name = bake(obj, hp, 0, label, cage=0.0055, samples=18)
    bpy.data.objects.remove(hp, do_unlink=True)
    key = {"Tracksuit": "jersey", "KungFuPants": "twill", "MandarinShirt": "cotton"}[label]
    pos, mask = maps["pos"], maps["mask"]
    normal = maps["normal_dx"].copy()
    normal[normal[:, :, 2] < 0.72] = [0.5, 0.5, 1]
    ao = np.clip(maps["ao"], 0.52, 1)
    weave = cc0(key, "Color", repeats=7)
    gray = weave.mean(2)
    texture = 1 + 0.60 * (np.clip(gray / gray.mean(), 0.72, 1.27) - 1)
    rough = cc0(key, "Roughness", repeats=7)
    micro = cc0(key, "NormalDX", repeats=7)
    normal[:, :, :2] += 0.18 * (micro[:, :, :2] - 0.5)
    if label == "Tracksuit":
        band, seam, thread, rib = atlas_pattern(pos, maps["nrm"])
        cloth = rgb("suit") + (rgb("stripe") - rgb("suit")) * band[:, :, None]
        # The shoulder UV island stretches into the stand. Use circular coordinates
        # for the rib there, leaving the finer weave to UV1.
        neck = smooth(1.335, 1.405, pos[:, :, 2]) * smooth(0.162, 0.082, abs(pos[:, :, 0]))
        thread_dir = np.arctan2(pos[:, :, 0], -pos[:, :, 1])
        knit = (1 - neck) * np.sin(1500 * pos[:, :, 0]) + neck * np.sin(129 * thread_dir)
        texture = 1 + (texture - 1) * (1 - 0.92 * neck)
        normal[:, :, :2] -= (0.163 * neck[:, :, None]) * (micro[:, :, :2] - 0.5)
        texture *= 1 - 0.23 * seam - 0.17 * thread - 0.046 * rib * (1 + knit)
        # Two rows of eased stitches join the raglan sleeve to the yoke.
        x, y, z = pos.transpose(2, 0, 1)
        crossing = z - 1.435 + 1.53 * (abs(x) - 0.071) + 1.56 * (abs(x) - 0.131) ** 2
        saddle = smooth(1.224, 1.263, z) * smooth(1.435, 1.413, z) * smooth(0.032, 0.077, abs(y))
        line = g(crossing, 0.0023) + 0.50 * g(crossing + 0.009, 0.0029) * (1 + np.cos(1139 * z))
        texture *= 1 - 0.082 * line * saddle
        rough -= 0.061 * line * saddle
        rough = np.clip(0.66 + 0.43 * (rough - rough.mean()) - 0.067 * band, 0.51, 0.81)
    elif label == "MandarinShirt":
        r = np.hypot(pos[:, :, 0], pos[:, :, 1] + 0.011)
        collar = smooth(-0.001, 0.001, pos[:, :, 2] - STAND_Z - STAND_SLOPE * r)
        arm, _, dist, _ = joint_field(*pos.transpose(2, 0, 1))
        collar = np.maximum(collar, arm * smooth(0.114, 0.117, dist))
        cloth = rgb("cotton") + (rgb("piping") - rgb("cotton")) * collar[:, :, None]
        texture *= 1 - 0.29 * g(pos[:, :, 2] - 0.831, 0.0016)
    else:
        cloth = rgb("twill") * np.ones_like(pos)
        texture *= 1 - 0.33 * g(pos[:, :, 2] - 0.136, 0.002) - 0.29 * g(pos[:, :, 2] - 0.955, 0.002)
    color = cloth * texture[..., None] * (0.58 + 0.42 * ao[..., None])
    padding = tuple(distance_transform_edt(~mask, return_distances=False, return_indices=True))
    for suffix, data in (("BC", color), ("Normal_DX", normals(normal)), ("Roughness", rough), ("AO", ao)):
        save_png(label + "_" + suffix, data[padding])
    preview_material(label, label)
    return name


def trim(panel, label):
    geo = Shell()
    fit = Fit(panel)
    zipper = label == "Tracksuit"
    tunic = label == "MandarinShirt"
    for loop in borders(panel):
        line = [panel.data.vertices[i].co.copy() for i in loop]
        center = sum(line, V()) / len(line)
        slot = 0
        if tunic and center.z > 1.424:
            slot = 1
        radius = 0.0035 if center.z > 1.4 or abs(center.x) > 0.31 else 0.0024
        geo.cord(line, radius, slot, fit.at, closed=True)
    if tunic:
        # A sewn lower welt defines the standing black collar as it turns
        # towards the back. Skin its centreline to the shirt itself.
        edge = []
        for a in np.arange(144) * TAU / 144:
            radial = V((math.sin(a), -math.cos(a), 0))
            ray = (radial + UP * STAND_SLOPE).normalized()
            v, n, _, _ = fit.tree.ray_cast(V((0, -0.011, STAND_Z)), ray, 0.33)
            check(v is not None, "Open binding on shirt neck")
            edge.append(v + n * 0.0024)
        geo.cord(edge, 0.0027, 1, fit.at, closed=True)
    if zipper or tunic:
        # Stop at the front opening. A higher ray through the neck would hit the back panel.
        upper = 1.454 if zipper else 1.446
        lower = 0.960 if zipper else 0.827
        for offset in (-0.0040, 0.0040) if zipper else (0.010,):
            points = [fit.front(offset, z, 0.0034) for z in np.linspace(lower, upper, 162)]
            geo.cord(points, 0.00155 if zipper else 0.0034, 0 if zipper else 1, fit.at)
        if zipper:
            geo.cord([fit.front(0, z, 0.0035) for z in np.linspace(lower, upper, 162)], 0.0017, 1, fit.at)
            slide = fit.front(0, 1.434, 0.0063)
            geo.button(slide, (0.0064, 0.0044, 0.0083), 2, fit.at)
            geo.cord([slide + V((x, -0.0041, -0.002)) for x in (-0.0055, 0.0055)], 0.00145, 2, fit.at)
            # The knitted stand leans away from the chest. Bend the pull out
            # of the placket and keep the hinge tangent to the crossbar.
            pull = []
            for a in np.arange(32) * TAU / 32:
                drop = 1.0 - math.sin(a)
                x = 0.00485 * math.cos(a) + 0.0012 * drop
                pull.append(fit.front(x, slide.z - 0.002 - 0.012 * drop, 0.0105 + 0.003 * drop))
            start = len(geo.pts)
            geo.cord(pull, 0.00165, 2, fit.at, closed=True)
            geo.pull_section = (start, len(geo.pts))
            for i, z in enumerate(np.arange(0.967, slide.z, 0.0034)):
                half = (-0.003, 0.0013) if i % 2 else (-0.0013, 0.003)
                geo.cord(
                    [fit.front(xx, z, 0.0052 + 0.00115 * ease(1.35, 1.41, z)) for xx in half],
                    0.00087,
                    2,
                    fit.at,
                    n=6,
                )
        else:
            for z in [1.409, 1.329, 1.246, 1.162, 1.078, 0.994, 0.910]:
                for sign in [1, -1]:
                    line = []
                    for a in np.arange(28) * TAU / 28:
                        u = sign * (0.026 + 0.021 * math.cos(a))
                        v = 0.005 * math.sin(a)
                        line.append(fit.front(u + 0.009, z + v, 0.005))
                    geo.cord(line, 0.0024, 1, fit.at, closed=True)
                    for offset in [0.042, 0.036]:
                        x = 0.009 + offset * sign
                        geo.cord([fit.front(x, z + sz, 0.006) for sz in (-0.006, 0.006)], 0.0021, 1, fit.at)
                geo.button(fit.front(0.009, z, 0.009), (0.008, 0.006, 0.007), 1, fit.at)
    return geo


def weave_uv(obj):
    """A continuous, metre-based second UV for the weave, independent of the shoulder UDIM."""
    uv2(obj)
    layer = obj.data.uv_layers["UVTile"]
    for loop in obj.data.loops:
        p = obj.data.vertices[loop.vertex_index].co
        # Bias the grain on the sleeve and let the raglan panel follow its own cut.
        edge = max(0.0, abs(p.x) - 0.181) * max(0.0, min(1.0, (p.z - 0.80) / 0.18))
        u, v = p.x + p.y * 0.34, p.z + 0.52 * edge - 0.35 * p.y
        # Transition across the clavicle to the curved collar on the front panel.
        neckline = ease(1.334, 1.442, p.z) * ease(0.184, 0.096, abs(p.x)) * ease(0.012, -0.058, p.y)
        u += (0.087 * math.atan2(p.x, -p.y) - 0.030 - u) * neckline
        v += neckline * (0.026 + 0.35 * p.y)
        layer.data[loop.index].uv = (u * 2.65, v * 2.65)


def self_crossings(obj, live=False):
    """Count non-neighboring face crossings on the unlined garment, before solidifying."""
    faces = [tuple(p.vertices) for p in obj.data.polygons]
    tree = BVHTree.FromPolygons(coords(obj, live).tolist(), faces)
    return sum(1 for i, j in tree.overlap(tree) if i < j and set(faces[i]).isdisjoint(faces[j]))


def lined_panel(obj):
    """Preserve a 1.65 mm selvedge and compress the knit locally in tight concavities."""
    n = len(obj.data.vertices)
    edges = np.empty((len(obj.data.edges), 2), np.int32)
    obj.data.edges.foreach_get("vertices", edges.ravel())
    original = coords(obj)
    thicken(obj, 0.00165)
    points = coords(obj)
    check(len(points) == 2 * n and np.max(np.abs(points[n:] - original)) < 1e-6, "Panel lining changed order")
    inner = points[n:]
    delta = points[:n] - inner
    i, j = edges.T
    turn = np.linalg.norm(delta[i] - delta[j], axis=1)
    distance = np.linalg.norm(inner[i] - inner[j], axis=1)
    # A normal offset larger than the radius of curvature can flip a triangle.
    limit = 0.24 * distance / np.maximum(turn, 1e-9)
    fraction = np.ones(n, np.float32)
    np.minimum.at(fraction, i, limit)
    np.minimum.at(fraction, j, limit)
    x, y, z = inner.T
    underarm = g(abs(x) - 0.192, 0.034) * g(z - 1.214, 0.044)
    inseam = smooth(0.036, 0.01, abs(x)) * smooth(0.794, 0.749, z) * smooth(0.61, 0.675, z)
    spine = g(x, 0.012) * g(z - 1.155, 0.044)
    tight = np.maximum.reduce([underarm, inseam, spine])
    fraction = np.minimum(fraction, np.clip(1 - tight, 0.05, 1))
    points[:n] = inner + delta * fraction[:, None]
    set_coords(obj, points)
    thickness = 1000 * np.linalg.norm(points[:n] - inner, axis=1)
    return {"min_mm": round(float(thickness.min()), 4), "median_mm": round(float(np.median(thickness)), 4)}


def panels(body, arm, audit):
    panels = {}
    for label in ("Tracksuit", "KungFuPants", "MandarinShirt"):
        rest(arm)
        obj = cut(body, label)
        sculpt_cloth(obj, label)
        if label != "KungFuPants":
            collar_weights(obj, arm)
        checked = clearance(obj, body, arm, label)
        checked["intersections_at_bake"] = self_crossings(obj)
        check(not checked["intersections_at_bake"], f"{label} intersecting inside the bake cage")
        bind(obj, arm)
        pose(arm, "Idle", 15)
        checked["intersections_in_guard"] = self_crossings(obj, live=True)
        check(not checked["intersections_in_guard"], f"{label} intersecting in guard")
        rest(arm)
        obj.modifiers.clear()
        obj.parent = None
        print(label, checked["torso_clearance_mm"], "clearance mm", flush=True)
        audit["clearance"][label] = checked
        check(
            checked["min_idle_body_clearance_mm"] > 0 and not checked["corrections"][-1], label + " clearance"
        )
        name = paint(obj, label)
        audit["bakes"].append(name)
        detail = trim(obj, label)
        palette = {
            "Tracksuit": ["KnitGold", "Zip", "Hardware"],
            "KungFuPants": ["TwillRib"],
            "MandarinShirt": ["Ivory", "Binding"],
        }[label]
        for key, color in zip(
            palette,
            {
                "Tracksuit": ["suit", "#8D6C26", "zipper"],
                "KungFuPants": ["twill"],
                "MandarinShirt": ["cotton", "piping"],
            }[label],
        ):
            preview_material(key, color=color)
        checked["lining"] = lined_panel(obj)
        if label == "Tracksuit":
            checked["pull_vertices"] = [len(obj.data.vertices) + index for index in detail.pull_section]
        weave_uv(obj)
        bind(obj, arm)
        join(obj, detail.finish("BL_Trim", palette, arm))
        panels[label] = obj
    return panels
