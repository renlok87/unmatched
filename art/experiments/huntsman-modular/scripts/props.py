"""Original game mesh, relief ornament and two slate courses, all in local space."""

from math import sin, cos, pi
from mathutils import Vector, Matrix
from surfaces import Mesh, X, Y, Z, TAU, smooth, lerp, cubic
from tailoring import ell, profile, rounded, spline
from hand_fit import RADIUS

STATIC = "root"


def socket_frame(grip):
    up = Vector(grip["up"])
    f = Vector(grip["forward"])
    right = up.cross(f).normalized()
    result = Matrix((right, -f, up)).transposed().to_4x4()
    result.translation = Vector(grip["origin_m"])
    return result


def ornament(m, mirror):
    # Recessed interlacing vine and seed rosettes on each cheek of the miniature.
    def mark(x, z, lift=0.0):
        return Vector((x, mirror * (0.0176 + 0.026 * (x + 0.165) + lift), z))

    outline = [
        (-0.027, 0.438),
        (-0.071, 0.431),
        (-0.11, 0.428),
        (-0.158, 0.436),
        (-0.172, 0.423),
        (-0.167, 0.378),
        (-0.146, 0.318),
        (-0.132, 0.311),
        (-0.122, 0.344),
        (-0.094, 0.374),
        (-0.066, 0.389),
        (-0.027, 0.397),
    ]
    m.tube([mark(*p, 0.0011) for p in outline], 0.0033, "Etch", STATIC, 6, True)
    m.tube([mark(*p, 0.0039) for p in outline], 0.0015, "Bronze", STATIC, 6, True)
    branch = [
        (-0.145, 0.33),
        (-0.134, 0.361),
        (-0.139, 0.391),
        (-0.114, 0.406),
        (-0.09, 0.395),
        (-0.068, 0.412),
        (-0.034, 0.414),
    ]
    m.tube(spline([mark(*p, 0.002) for p in branch], 45), 0.0028, "Etch", STATIC, 7)
    m.tube(spline([mark(*p, 0.0041) for p in branch], 45), 0.00134, "Edge", STATIC, 6)
    for x, z, r, phase in [
        (-0.142, 0.399, 0.018, 0.42),
        (-0.11, 0.398, 0.015, -0.81),
        (-0.078, 0.409, 0.012, 2.06),
        (-0.142, 0.366, 0.011, 0.0),
        (-0.054, 0.410, 0.009, 0.21),
    ]:
        pts = []
        for i in range(24):
            a = phase + i * 0.30
            rr = r * (1.0 - 0.81 * i / 24)
            pts.append(mark(x + rr * cos(a), z + rr * sin(a), 0.0030))
        m.tube(pts, 0.0023, "Etch", STATIC, 5)
        m.tube([p + Y * mirror * 0.0018 for p in pts], 0.00125, "Bronze", STATIC, 5)
        ell(m, mark(x, z, 0.004), (0.003, 0.003, 0.0024), "Gold", STATIC, X, Z, 8, 4)


def axe():
    m = Mesh()
    # Model origin coincides with the fitted palm socket.
    handle = [
        (-0.391, 0.023, 0.008),
        (-0.385, 0.027, 0.008),
        (-0.362, 0.026, 0.005),
        (-0.31, 0.022, 0.003),
        (-0.205, 0.019, -0.004),
        (-0.09, 0.018, 0),
        (-0.062, RADIUS - 0.0005, 0.0),
        (0.064, RADIUS - 0.0005, 0),
        (0.13, 0.019, 0.0),
        (0.245, 0.021, 0.0),
        (0.34, 0.024, 0.0),
        (0.46, 0.027, 0.0),
        (0.494, 0.028, 0.0),
        (0.5, 0.024, 0),
    ]

    def shaft(a, z, pad=0.0):
        r, x = profile(handle, z)
        return Vector((x + (r + pad) * sin(a), -(r + pad) * cos(a), z))

    g = m.grid(
        32,
        len(handle) - 1,
        lambda u, v: shaft(TAU * u, handle[round(v * (len(handle) - 1))][0]),
        "Wood",
        STATIC,
        True,
        uv=lambda u, v: (u * 0.35, v),
    )
    m.cap(g[0], "Wood", True)
    m.cap(g[-1], "Wood")
    for lo, hi, turns in ((-0.359, -0.079, 6.0), (0.079, 0.36, 6.0)):
        m.grid(26, 16, lambda u, v: shaft(TAU * u, lerp(lo, hi, v), 0.0009), "DarkHide", STATIC, True)
        for sign in (-1, 1):
            m.tube(
                [
                    shaft(sign * TAU * turns * i / 96, lerp(lo, hi, i / 96), 0.00235 + 0.00032 * sign)
                    for i in range(97)
                ],
                0.00178,
                "Cognac" if sign < 0 else "Seam",
                STATIC,
                6,
            )
        for z in (lo, hi):
            m.grid(
                28,
                3,
                lambda u, v: shaft(TAU * u, z + 0.014 * (v - 0.5), 0.0035),
                "Leather",
                STATIC,
                True,
                uv=lambda u, v: (u, v * 0.15),
            )
            m.tube([shaft(TAU * i / 28, z, 0.004) for i in range(28)], 0.00165, "Bronze", STATIC, 6, True)

    # Author a rounded relief silhouette using the coloured front as a proportion guide.
    def blade(u, v):
        lip = cubic(
            [
                Vector(p)
                for p in [(-0.139, 0.196), (-0.192, 0.267), (-0.226, 0.342), (-0.237, 0.427), (-0.219, 0.492)]
            ],
            v,
        )
        low = cubic(
            [
                Vector(p)
                for p in [(-0.139, 0.196), (-0.125, 0.251), (-0.100, 0.316), (-0.067, 0.355), (-0.011, 0.372)]
            ],
            u,
        )
        high = cubic(
            [
                Vector(p)
                for p in [(-0.219, 0.492), (-0.178, 0.470), (-0.124, 0.454), (-0.055, 0.455), (-0.011, 0.462)]
            ],
            u,
        )
        p = low.lerp(high, v) + (lip - Vector((-0.139, 0.196)).lerp(Vector((-0.219, 0.492)), v)) * (1 - u)
        return Vector((p.x, 0, p.y))

    def side(u, v, sign):
        p = blade(u, v)
        w = lerp(0.0028, 0.017 + 0.026 * (p.x + 0.165), smooth(0.0, 0.22, u))
        w -= 0.0014 * smooth(0.18, 0.29, u) * (1 - smooth(0.82, 1.0, u)) * sin(pi * v)
        return p + Y * sign * w

    for sign in (-1, 1):
        m.grid(
            28,
            30,
            lambda u, v: side(u, v, sign),
            lambda i, j: "Edge" if i < 5 else "Steel",
            STATIC,
            False,
            sign > 0,
        )
        m.tube([side(0.191, i / 36, sign) + Y * sign * 0.0006 for i in range(37)], 0.0016, "Etch", STATIC, 6)
        for j in range(8):
            p = side(0.215, 0.12 + 0.108 * j, sign)
            ell(m, p + Y * sign * 0.001, (0.0032, 0.004, 0.0015), "Etch", STATIC, X, Z, 8, 4)
        ornament(m, sign)
    for i in (0, 1):
        m.grid(
            30, 3, lambda u, v: side(i, u, lerp(-1.0, 1.0, v)), "Edge" if not i else "Steel", STATIC, False, i == 1
        )
        m.grid(28, 3, lambda u, v: side(u, i, lerp(-1.0, 1.0, v)), "Steel", STATIC, False, i == 0)
    rounded(m, Vector((0.004, 0, 0.417)), X, Z, 0.039, 0.060, 0.065, 0.010, "Steel", STATIC, 0.006)
    for sign in (-1, 1):
        p = Vector((0.004, sign * 0.034, 0.417))
        for s in (-1, 1):
            m.tube([p + Z * 0.041 + X * s * 0.019, p - X * s * 0.019 - Z * 0.041], 0.0037, "Etch", STATIC)
            m.tube(
                [
                    p + Z * 0.041 + X * s * 0.019 + sign * Y * 0.003,
                    p - X * s * 0.019 - Z * 0.041 + sign * Y * 0.003,
                ],
                0.0019,
                "Bronze",
                STATIC,
            )
        for z in (-0.043, 0.0, 0.043):
            ell(m, p + Z * z, (0.0061, 0.0061, 0.0032), "Edge", STATIC, X, Z)
    return m.build("SM_Huntsman_Axe")


def pedestal():
    m = Mesh()
    # Bevel highlights run uninterrupted around the join between the two stone disks.
    for bottom, h, r in [(0.0, 0.104, 0.555), (0.104, 0.106, 0.525)]:
        levels = [
            (r - 0.011, bottom),
            (r - 0.003, bottom + 0.004),
            (r, bottom + 0.011),
            (r, bottom + h - 0.011),
            (r - 0.003, bottom + h - 0.004),
            (r - 0.012, bottom + h),
        ]

        def point(u, v):
            radius, z = levels[round(v * (len(levels) - 1))]
            return Vector((radius * sin(TAU * u), -radius * cos(TAU * u), z))

        rows = m.grid(
            80,
            len(levels) - 1,
            point,
            lambda i, j: "Slate" if j == 2 else "SlateEdge" if j >= 3 else "SlateShade",
            STATIC,
            True,
            uv=lambda u, v: (u * 3, v * 0.143),
        )
        for order, ix in [(True, 0), (False, -1)]:
            centre = m.vert(Vector((0, 0, levels[ix][1])), STATIC)
            top = rows[ix]
            for j, a in enumerate(top):
                b = top[(j + 1) % len(top)]
                m.face(
                    [centre, a, b],
                    "SlateShade" if order else "Slate",
                    [(m.pos[k].x * 0.84 + 0.5, m.pos[k].y * 0.84 + 0.5) for k in (centre, a, b)],
                    order,
                    False,
                )
    return m.build("SM_Huntsman_Pedestal")
