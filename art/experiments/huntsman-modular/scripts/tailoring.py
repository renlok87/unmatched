"""Pattern functions for the Huntsman. Metres, Z up, -Y looks at the viewer."""

from math import sin, cos, pi, exp
import math

import bpy
from mathutils import Vector
from surfaces import Mesh, X, Y, Z, TAU, lerp, sat, smooth, mix, cubic, orthogonal


def profile(rows, z):
    i = 0
    while i < len(rows) - 2 and rows[i + 1][0] < z:
        i += 1
    a, b = rows[i], rows[i + 1]
    t = sat((z - a[0]) / (b[0] - a[0]))
    return tuple(lerp(u, v, t) for u, v in zip(a[1:], b[1:]))


def spline(points, num):
    return [cubic(points, i / (num - 1)) for i in range(num)]


def torso(p, *_):
    if p.z < 1.04:
        return mix("pelvis", "spine_01", smooth(0.935, 1.04, p.z))
    if p.z < 1.14:
        return mix("spine_01", "spine_02", smooth(1.04, 1.14, p.z))
    return mix("spine_02", "spine_03", smooth(1.14, 1.30, p.z))


def join(parts, root):
    bpy.ops.object.select_all(action="DESELECT")
    for o in [root, *parts]:
        o.hide_set(False)
        o.hide_viewport = False
        o.select_set(True)
    bpy.context.view_layer.objects.active = root
    bpy.ops.object.join()
    return root


def apply(obj, modifier):
    bpy.ops.object.select_all(action="DESELECT")
    obj.hide_set(False)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=modifier.name)


def thickness(obj, amount, offset=1.0):
    mod = obj.modifiers.new("Turned edges", "SOLIDIFY")
    mod.thickness = amount
    mod.offset = offset
    mod.use_even_offset = False
    apply(obj, mod)


def ell(mesh, p, scale, mat, bind, first=X, second=Y, nu=12, nv=7):
    """Closed elliptical domed studs and small rivets."""
    a, b, c = scale
    n = first.cross(second).normalized()

    def f(u, v):
        q = pi * (v * 0.95 - 0.475)
        return p + (a * cos(TAU * u) * first + b * sin(TAU * u) * second) * cos(q) + c * sin(q) * n

    m = mesh.grid(nu, nv, f, mat, bind, True)
    mesh.cap(m[0], mat, True)
    mesh.cap(m[-1], mat)


def ring(mesh, centre, normal, major, minor, mat, bind, n=16, sides=5):
    normal = normal.normalized()
    x = orthogonal(normal)
    y = normal.cross(x)
    pts = [centre + major * (x * cos(TAU * i / n) + y * sin(TAU * i / n)) for i in range(n)]
    mesh.tube(pts, minor, mat, bind, loop=True, sides=sides, axis=normal)


def rect_points(p, x, y, a, b, r, n=4):
    return [
        p + x * (i * (a - r) + r * cos(angle)) + y * (j * (b - r) + r * sin(angle))
        for k, (i, j) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1)))
        for l in range(n + 1)
        for angle in [(k + l / n) * pi / 2]
    ]


def rounded(mesh, p, x, y, a, b, depth, rad, mat, bind, bevel=0.0015):
    """Raised rounded rectangular patch. a and b are half extents."""
    n = x.cross(y).normalized()
    rows = [
        (-depth * 0.5, bevel),
        (-depth * 0.5 + bevel * 0.72, 0),
        (depth * 0.5 - bevel * 0.72, 0),
        (depth * 0.5, bevel),
    ]
    bands = [rect_points(p + n * z, x, y, a - t, b - t, min(a - t, b - t, max(0.0005, rad - t))) for z, t in rows]
    count = len(bands[0])
    g = mesh.grid(count, 3, lambda u, v: bands[round(v * 3)][round(u * count) % count], mat, bind, True)
    mesh.cap(g[0], mat, True)
    mesh.cap(g[-1], mat)


def stitch(mesh, fn, n, bind, r=0.00085, mat="Thread", start=0.0, end=1.0):
    for i in range(n):
        a = lerp(start, end, (i + 0.08) / n)
        b = lerp(start, end, (i + 0.70) / n)
        mesh.tube([fn(a), fn(b)], r, mat, bind, sides=4, caps=False)


def braid(mesh, fn, bind, n=48, repeats=3, slot="Braid", flip=False):
    mesh.grid(6, n, fn, slot, bind, False, flip, lambda u, v: (v * repeats, u))


def band(mesh, fn, bind, mat="Leather", n=64, border="Cognac", dashes=True):
    mesh.grid(n, 5, fn, mat, bind, True, uv=lambda u, v: (u * 3, v * 0.28))
    for v in (0.0, 1.0):
        mesh.tube([fn(i / n, v) for i in range(n)], 0.0021, border, bind, loop=True, sides=5)
        if dashes:
            stitch(mesh, lambda u: fn(u, 0.11 if v == 0 else 0.89), n + 12, bind, 0.00082, "Seam")


# Cross sections: half width, front surface, back surface.
TORSO = [
    (0.84, 0.209, -0.194, 0.154),
    (0.95, 0.200, -0.200, 0.151),
    (1.025, 0.193, -0.209, 0.132),
    (1.105, 0.195, -0.216, 0.126),
    (1.145, 0.204, -0.224, 0.133),
    (1.18, 0.202, -0.215, 0.151),
    (1.245, 0.224, -0.206, 0.172),
    (1.33, 0.249, -0.193, 0.207),
    (1.40, 0.259, -0.185, 0.212),
    (1.46, 0.256, -0.176, 0.209),
    (1.50, 0.239, -0.156, 0.197),
    (1.535, 0.205, -0.123, 0.175),
    (1.555, 0.156, -0.097, 0.149),
    (1.572, 0.107, -0.085, 0.113),
]


def chest(a, z, inset=0.0, fold=True):
    width, front, back = profile(TORSO, z)
    c, s = cos(a), sin(a)
    centre = (front + back) * 0.5
    depth = (back - front) * 0.5
    movement = (
        (
            0.0055 * sin(13 * a + 4 * z)
            + 0.004 * sin(19 * a + 9 * z)
            + 0.004 * sin(28 * (z + 0.06 * s) - a)
            + 0.003 * sin(37 * a + 19 * z)
        )
        * smooth(0.972, 1.1, z)
        * (1.0 - smooth(1.44, 1.53, z))
        if fold
        else 0.0
    )
    chest_fold = (
        exp(-(((z - 1.14) / 0.061) ** 2)) * (0.006 * sin(104 * z + 7 * a) + 0.004 * sin(178 * z + 10 * a))
        if fold
        else 0.0
    )
    delta = movement + chest_fold + inset
    return Vector(((width + delta) * s, centre - (depth + delta) * c, z))


def face_y(x, z, offset=0, back=False):
    width = profile(TORSO, z)[0]
    a = math.asin(max(-0.99, min(0.99, x / max(0.001, width))))
    return chest(pi - a if back else a, z, offset, False).y


def torso_coat(mesh, light=False):
    slot = "Vest" if light else "Coat"

    def fit(p, *_):
        seams = torso(p)
        if not light or p.z >= 1.01:
            return seams
        thighs = mix("thigh_r", "thigh_l", smooth(-0.052, 0.052, p.x))
        influence = smooth(1.011, 0.735, p.z) * (0.42 + 0.57 * smooth(0.155, -0.08, p.y))
        return mix(seams, thighs, influence)

    def fn(u, v):
        z = lerp(0.861 + 0.019 * cos(TAU * u) ** 2 if light else 1.046, 1.569, v)
        ease = 0.029 * smooth(1.049, 0.856, z) if light else 0.0
        return chest(TAU * u, z, -0.003 + ease if light else 0.0)

    grid = mesh.grid(88, 40, fn, slot, fit, True, uv=lambda u, v: (u * 2, v))
    if light:
        mesh.tube([fn(i / 88, 0) for i in range(88)], 0.0034, "DarkHide", fit, 7, True)
        stitch(
            mesh,
            lambda t: fn(t, 0.013) + Vector((sin(TAU * t), -cos(TAU * t), 0)) * 0.0014,
            112,
            fit,
            0.0011,
            "Cognac",
        )
    else:
        mesh.cap(grid[0], slot, True)

    # A tabbed under placket, a pair of woven lapels and saddle stitching.
    def inset(u, v):
        z = lerp(0.89 if light else 1.033, 1.513, v)
        x = (u - 0.5) * (0.118 + 0.105 * v)
        return Vector((x, face_y(x, z, 0.016 + 0.032 * smooth(1.052, 0.856, z) if light else 0.016), z))

    mesh.grid(10, 32, inset, "DarkHide" if light else "Tunic", fit, uv=lambda u, v: (0.4 * u, v))
    for side in [-1, 1]:

        def edge(u, v):
            z = lerp(0.877 if light else 1.041, 1.515, v)
            x = side * (0.045 + 0.077 * v + 0.026 * u)
            return Vector((x, face_y(x, z, 0.028 + 0.032 * smooth(1.052, 0.856, z) if light else 0.028), z))

        braid(mesh, edge, fit, n=55, repeats=3, slot="Cognac" if light else "Braid", flip=side < 0)
        for u in (0.0, 1.0):
            mesh.tube([edge(u, j / 44) for j in range(45)], 0.0023, "DarkHide", fit)
        stitch(mesh, lambda v: edge(0.84, v) - Y * 0.0013, 29, fit, 0.0011)
        for i in range(4):
            z = 1.16 + i * 0.063
            p = Vector((side * 0.019, face_y(0.02, z, 0.024), z))
            ring(mesh, p, -Y, 0.0045, 0.0014, "Bronze", fit, 10, 5)
            if i < 3:
                q = Vector((-side * 0.019, face_y(0.02, z + 0.063, 0.024), z + 0.063))
                mesh.tube(
                    [p - Y * 0.003, (p + q) * 0.5 - Y * (0.010 if side > 0 else 0.005), q - Y * 0.003],
                    0.0018,
                    "Cognac",
                    fit,
                    5,
                )

    # A raised placket, worn leather backing and individually bound eyelets.
    # Wear follows the raised sides of the lace rather than a flat painted X.
    def placket(u, v):
        z = 1.106 + 0.289 * v
        x = (u - 0.5) * (0.077 + 0.018 * v)
        return Vector((x, face_y(x, z, 0.020 + 0.002 * sin(pi * u)), z))

    mesh.grid(9, 29, placket, "DarkHide", fit, uv=lambda u, v: (u * 0.25, v))
    for side in (0.0, 1.0):
        mesh.tube([placket(side, i / 32) - Y * 0.0015 for i in range(33)], 0.00215, "Cognac", fit, 6)
        stitch(mesh, lambda t: placket(0.052 + 0.896 * side, t) - Y * 0.0015, 22, fit, 0.00089, "Thread")
    for k in range(5):
        p = placket(0.50, 0.053 + k * 0.208) - Y * 0.012
        ell(mesh, p, (0.0064, 0.0064, 0.0038), "Bronze", fit, X, Z, 10, 5)
        ring(mesh, p - Y * 0.0029, -Y, 0.0064, 0.0012, "Gold", fit, 12, 4)
    if light:
        for i in range(7):
            x = 0.018
            z = 0.92 + 0.071 * i
            p = Vector((x, face_y(x, z, 0.033), z))
            ell(mesh, p, (0.008, 0.008, 0.004), "Gold", fit, X, Z)
    # Side and back seams, avoiding a bare broad stretch on the back.
    for a in (pi, pi - 0.76, pi + 0.76, pi * 0.48, pi * 1.52):
        mesh.tube(
            [chest(a, lerp(0.89 if light else 1.07, 1.511, i / 32), 0.002) for i in range(33)],
            0.00225,
            "DarkHide" if light else "CoatShadow",
            fit,
            5,
        )


def scarf(mesh, light=False):
    """Layered cowl. Dropping the front centre makes the weight of each fold visible."""

    def under(u, v):
        a = u * TAU
        return Vector((0.104 * sin(a), -0.026 - 0.116 * cos(a), 1.48 + 0.123 * v))

    mesh.grid(54, 12, under, "Linen" if light else "Tunic", torso, True, uv=lambda u, v: (u * 2, v))
    for row in range(3 if light else 4):

        def f(u, v):
            a = TAU * u
            drop = (0.078 + row * 0.034) * max(cos(a), 0.0) ** 3
            z = (
                1.608
                - row * 0.026
                - 0.059 * v
                - drop
                + 0.011 * sin(a + row * 0.78)
                + 0.008 * sin(a * 3 - 0.54 * row)
                + 0.004 * sin(7 * a + v + row)
            )
            r = 0.092 + 0.017 * row + 0.009 * v + 0.012 * sin(v * pi)
            p = chest(a, min(z, 1.53), 0.025)
            x = r * sin(a)
            y = -0.005 - (0.113 + 0.024 * row + 0.023 * sin(v * pi)) * cos(a)
            if cos(a) > 0.0:
                y = min(y, face_y(x, z, 0.020) - 0.016 * sin(pi * v))
            if cos(a) < 0:
                y = max(y, p.y - 0.007)
            return Vector((x, y, z))

        mesh.grid(72, 12, f, "Linen" if light else "Tunic", torso, True, True, lambda u, v: (u * 2, v * 0.2))
        mesh.tube([f(i / 72, 1.0) for i in range(72)], 0.0018, "Linen" if light else "Tunic", torso, 6, True)


def sleeve(mesh, bones, side, light):
    key = "upperarm_" + side
    lower = "lowerarm_" + side
    sign = 1 if side == "l" else -1
    shoulder, elbow, wrist = [bones[k] for k in (key, lower, "hand_" + side)]
    upper = (elbow - shoulder).normalized()
    fore = (wrist - elbow).normalized()

    def pivot(t):
        if t < 0.64:
            return shoulder.lerp(elbow, (t - 0.115) / 0.525)
        return elbow.lerp(wrist, (t - 0.64) * 1.25)

    def fit(p, u, t):
        w = mix("spine_03", key, smooth(-0.02, 0.253, t))
        return mix(w, lower, smooth(0.51, 0.81, t))

    def sample(t, u, pad=0.0):
        tangent = upper.lerp(fore, smooth(0.46, 0.81, t)).normalized()
        x = Y.cross(tangent).normalized()
        y = tangent.cross(x)
        a = u * TAU
        r = profile(
            [
                (0, 0.025),
                (0.086, 0.092),
                (0.189, 0.110),
                (0.349, 0.105),
                (0.456, 0.098),
                (0.54, 0.092),
                (0.64, 0.088),
                (0.72, 0.094),
                (0.83, 0.083),
                (0.92, 0.077),
                (1, 0.072),
            ],
            t,
        )[0]
        r += smooth(0.24, 0.55, t) * (
            0.0065 * sin(38 * t + 2.2 * sin(a))
            + 0.0042 * sin(73 * t - 2 * a)
            + 0.003 * sin(7 * a + 7 * t)
            + 0.003 * sin(14 * a - 12 * t)
        )
        if light:
            r -= 0.009
        return pivot(t) + (x * cos(a) + y * sin(a)) * (r + pad)

    slot = "Linen" if light else "Coat"
    g = mesh.grid(52, 43, lambda u, t: sample(t, u), slot, fit, True)
    mesh.cap(g[0], slot, True)
    mesh.cap(g[-1], slot)
    for t, r in ((0.96, 0.0045), (1.0, 0.0065)):
        mesh.tube([sample(t, i / 36, 0.003) for i in range(36)], r, "Cognac" if light else "Seam", lower, 7, True)
    if light:
        # Fold the linen over itself and stitch down the turned edge. The
        # underside now shares the sleeve's displacement and shoulder weights.
        def ease(u, v):
            t = 0.383 + 0.051 * v + 0.007 * sin(TAU * 3 * u + 0.51) + 0.003 * sin(7 * TAU * u)
            return sample(t, u, 0.0017 + 0.0041 * sin(pi * v))

        mesh.grid(56, 6, ease, "Linen", key, True, uv=lambda u, v: (u * 1.4, v * 0.08))
        for side in (0.0, 1.0):
            mesh.tube([ease(j / 52, side) for j in range(52)], 0.0013, "Seam", key, 5, True)
        return

    # Fringed capelet, cut per arm for full motion instead of a rigid shoulder board.
    def cap(u, v):
        a = u * TAU
        t = 0.114 + 0.319 * v
        return sample(t, u, 0.008 + 0.016 * v + 0.006 * sin(6 * a) * v + 0.0028 * sin(12 * a + 11 * v))

    mesh.grid(43, 10, cap, "CoatShadow", lambda p, u, v: fit(p, u, 0.115 + 0.349 * v), True)

    def binding(u, v):
        t = 0.735 + 0.212 * u
        p = cap(v, t)
        radial = (p - pivot(0.114 + 0.319 * t)).normalized()
        return p + radial * 0.004

    braid(mesh, binding, lambda p, *_: key, n=76, repeats=4, flip=True)
    for u in (0.01, 0.99):
        mesh.tube([binding(u, j / 76) for j in range(76)], 0.0019, "Seam", key, 6, True)
    mesh.tube([cap(i / 48, 1) for i in range(48)], 0.0053, "Seam", key, 7, True)
    for j in range(63):
        t = (j + 0.5) / 63
        length = 0.035 + 0.015 * sin(49 * t) ** 2 + 0.006 * sin(32 * t) + 0.008 * sin(j * 3.82)

        def fringe(u, v):
            drift = 0.0026 * sin(13 * j + side_offset) * v + 0.0029 * v**2 * sin(3 * j)
            s = t + (u - 0.5) * (0.0158 - 0.008 * v * v) + drift
            outward = (cap(s, 1.0) - pivot(0.433)).normalized()
            bend = upper * (length * v * (1.0 - 0.17 * v))
            fall = -Z * (0.008 * v + (0.013 + 0.009 * sin(j * 0.47)) * v * v)
            twist = outward * (0.003 * sin(pi * u) + 0.003 * sin(4 * u + 2 * v + 1.7 * j) * v)
            return cap(s, 1) + bend + fall + twist

        side_offset = sign * 0.7
        mesh.grid(3, 5, fringe, "Seam" if j % 4 else "Cognac", key, uv=lambda u, v: (u * 0.11, v * 0.41))
        mesh.tube(
            [fringe(0.26, k / 5) for k in range(6)], 0.00061, "Thread" if j % 3 == 0 else "Seam", key, 4, caps=False
        )
    for t in (0.22, 0.32):
        p = cap(0.25, (t - 0.114) / 0.319)
        ell(mesh, p, (0.006, 0.006, 0.005), "Gold", key)


def jacket(arm, bones, light):
    m = Mesh()
    torso_coat(m, light)
    scarf(m, light)
    for tag in ("l", "r"):
        sleeve(m, bones, tag, light)
    name = "SK_Huntsman_" + ("ShirtVest" if light else "Coat")
    return m.build(name, arm)


def trousers(arm, bones):
    mesh = Mesh()
    for sign, side in ((1, "l"), (-1, "r")):
        thigh, calf = "thigh_" + side, "calf_" + side

        def fit(p, *_):
            knee = mix(calf, thigh, smooth(0.415, 0.59, p.z))
            return mix(knee, torso(p), smooth(0.663, 0.986, p.z))

        def fn(u, v):
            z = 0.33 + v * 0.685
            x, y, rx, ry = profile(
                [
                    (0.33, 0.128, 0.004, 0.078, 0.079),
                    (0.405, 0.128, 0.0, 0.092, 0.094),
                    (0.431, 0.125, -0.006, 0.086, 0.093),
                    (0.471, 0.116, -0.007, 0.107, 0.105),
                    (0.512, 0.115, -0.022, 0.097, 0.104),
                    (0.588, 0.110, -0.035, 0.097, 0.114),
                    (0.694, 0.108, -0.036, 0.115, 0.125),
                    (0.78, 0.104, -0.037, 0.118, 0.138),
                    (0.87, 0.098, -0.030, 0.109, 0.156),
                    (0.95, 0.092, -0.037, 0.094, 0.155),
                    (1.015, 0.086, -0.035, 0.083, 0.155),
                ],
                z,
            )
            a = sign * TAU * u
            f = 0.003 * sin(8 * a - 18 * z) + 0.002 * sin(12 * a + 5 * z)
            f += exp(-(((z - 0.48) / 0.117) ** 2)) * (
                0.0065 * sin(z * 107 + 2 * sin(3 * a)) + 0.004 * sin(z * 72 - a * 4)
            )
            # The waistband tucks under both the coat and vest. Compress along the
            # diagonal of each upper leg as the two cylindrical legs join the pelvis.
            point = Vector((x * sign + (rx + f) * sin(a), y - (ry + f) * cos(a), z))
            norm = ((point.x / 0.18) ** 2 + ((point.y + 0.035) / 0.15) ** 2) ** 0.5
            tight = smooth(0.674, 0.952, z)
            factor = lerp(1.0, min(1.0, 1.0 / max(0.01, norm)), tight)
            seat = (
                0.013 * smooth(0.069, 0.136, point.y) * smooth(0.064, 0.008, abs(point.x)) * smooth(0.702, 0.821, z)
            )
            return Vector((point.x * factor, (point.y + 0.035) * factor - 0.035 - seat, z))

        g = mesh.grid(40, 47, fn, "Trouser", fit, True, sign < 0)
        mesh.cap(g[0], "Trouser", sign > 0)
        mesh.cap(g[-1], "Trouser", sign < 0)
        for u in (0.232, 0.247):
            mesh.tube([fn(u, j / 45) + sign * X * 0.0016 for j in range(46)], 0.0022, "DarkHide", fit, 5)
    # Joined seat, taper into the inner leg.
    g = mesh.grid(
        60,
        15,
        lambda u, v: chest(
            TAU * u,
            0.785 + 0.257 * v,
            -0.029 - 0.027 * (1.0 - smooth(0.0, 0.42, v)) - 0.009 * max(0, -cos(TAU * u)),
        ),
        "Trouser",
        torso,
        True,
    )
    mesh.cap(g[0], "Trouser", True)
    return mesh.build("SK_Huntsman_Trousers", arm)
