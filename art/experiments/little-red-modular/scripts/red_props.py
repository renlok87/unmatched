"""Socket-local ornamental props, two stone tiers, and a curved contact effect."""

from math import sin, cos, pi, tau
from mathutils import Vector
import numpy as np
from red_mesh import Part, X, Y, Z, smooth


def basket():
    p = Part("Basket")

    def willow(a, t, extra=0):
        r = 0.098 + 0.023 * t + extra
        return Vector((r * cos(a), r * 0.81 * sin(a), -0.284 + 0.141 * t + 0.002 * sin(5 * a + 2 * t)))

    # The number of verticals is even so each successive course switches at the seam.
    for j in range(26):
        a = j * tau / 26
        p.tube([willow(a, t, 0.0027 * cos(t * 11 * pi)) for t in linspace(0, 1, 22)], 0.0047, "Willow", n=5)
    for row in range(12):
        path = []
        for i in range(78):
            a = tau * i / 78
            offset = 0.00445 * cos(13 * a + pi * row)
            path.append(willow(a, row / 11, offset))
        p.tube(path, 0.0072, "Basket" if row % 4 else "Willow", n=6, loop=True, up=Z, flat=0.55)
    for d in (-1, 1):
        side = 1 if d > 0 else 0
        for j in range(3):
            path = []
            for i in range(144):
                a = tau * i / 144
                b = 18 * a + j * tau / 3
                path.append(willow(a, side, 0.0055 * cos(b)) + Z * 0.0055 * sin(b))
            p.tube(path, 0.0057, "Basket" if j != 1 else "Willow", n=5, loop=True)
    p.bead((0, 0, -0.283), (0.100, 0.081, 0.009), "Willow", n=26)
    # Two side loops and a braided arched handle. Its centre sits at the left socket.
    for sign in [-1, 1]:
        p.ring((sign * 0.12, 0, -0.143), 0.017, 0.0055, Y, "Willow", n=22)
    for strand in range(3):
        path = []
        for s in linspace(-1, 1, 91):
            t = s * pi * 0.5
            phase = strand * tau / 3 + 31 * s
            push = 0.0054 * cos(phase)
            q = Vector(
                (
                    (0.118 + push) * sin(t),
                    0.0054 * sin(phase),
                    -0.143 * (1 - cos(t)) ** 1.38 + push * cos(t),
                )
            )
            path.append(q)
        p.tube(path, 0.0062, "Willow" if strand == 1 else "Basket", n=6)
    for i in range(6):
        a = tau * i / 6
        p.bead(
            (0.065 * cos(a), 0.046 * sin(a), -0.151 + 0.007 * sin(i * 3)),
            (0.034, 0.030, 0.029),
            "Berry",
            n=12,
        )
    p.bead((0, 0, -0.142), (0.058, 0.035, 0.027), "Check", n=12)

    # A folded gingham square slips over the near side. Its point carries a stitched border.
    def cloth(u, v):
        a = (u - 0.5) * 2
        t = 1 - v
        w = 0.086 * (1 - 0.91 * smooth(0.63, 1, t))
        x = w * a - 0.014
        # The two folds die out at the narrowing point of the napkin.
        # The embroidery follows this same cut over the wicker lip.
        tip = 1 - 0.95 * smooth(0.71, 0.978, t)
        y = 0.056 - 0.175 * min(1, t / 0.65) + 0.017 * a * a * tip
        z = -0.110 - 0.017 * (t - 0.5) ** 2 - 0.097 * smooth(0.52, 1, t)
        z += tip * (0.0055 * sin(5 * a + 7 * t) + 0.003 * sin(12 * a - 4 * t))
        y -= 0.006 * cos(10 * a + 5 * t) * smooth(0.52, 0.76, t) * tip
        return Vector((x, y, z))

    p.panel(cloth, 34, 28, "Check", cyclic=False)
    for u in (0.06, 0.94):
        for j in range(16):
            p.tube(
                [cloth(u, t) + 0.0012 * (Z - Y) for t in ((j + 0.13) / 16, (j + 0.8) / 16)],
                0.0018,
                "Embroidery",
                n=5,
            )
    return p.mesh()


def axe():
    p = Part("Axe")

    # Match the silhouette in the supplied orthographic front. All surfaces are purely visual.
    def wood(z):
        return Vector((0.022 * smooth(-0.084, -0.177, z) ** 2, 0.003 * sin(14 * z), z))

    p.tube(
        [wood(z) for z in linspace(-0.187, 0.259, 38)],
        lambda t: 0.0146 + 0.008 * (1 - smooth(0, 0.15, t)) + 0.003 * smooth(0.60, 1, t),
        "Wood",
        n=16,
        up=X,
        flat=0.91,
    )
    for k in range(4):
        p.ring(wood(0.119 + 0.009 * k), 0.0175, 0.0039, Z, "Belt", n=18)
    for sign in (-1, 1):
        p.tube(
            [
                wood(0.118 + t * 0.04) + 0.019 * Vector((cos(t * pi * sign), -sin(pi * t), 0))
                for t in linspace(0, 1, 13)
            ],
            0.0036,
            "Belt",
        )
    p.tube(
        [Z * 0.174, Z * 0.179, Z * 0.239, Z * 0.246],
        lambda t: 0.032 - 0.004 * sin(t * pi),
        "Steel",
        n=14,
        up=X,
        flat=0.78,
    )
    for z in (0.188, 0.228):
        for sign in (-1, 1):
            p.bead((0, sign * 0.024, z), (0.005, 0.0026, 0.005), "Brass", n=8)

    # A curved grey silhouette with a contrasting narrow graphic trim.
    def contour(t, v, sign):
        x = -0.010 - 0.132 * t + 0.014 * t * t * cos(pi * v)
        high = 0.232 - 0.040 * sin(1.835 * t) + 0.023 * t * t
        low = 0.183 - 0.034 * t - 0.088 * t**3
        z = low + (high - low) * v
        return Vector((x, sign * (0.021 - 0.018 * t**1.5), z))

    for sign in (-1, 1):
        p.panel(lambda u, v: contour(0.842 * u, v, sign), 14, 12, "Steel", cyclic=False, flip=sign < 0)
        p.panel(
            lambda u, v: contour(0.842 + 0.158 * u, v, sign),
            3,
            12,
            "BladeEdge",
            cyclic=False,
            flip=sign < 0,
        )
        p.tube([contour(0.844, v, sign) for v in linspace(0, 1, 12)], 0.0012, "BladeEdge", n=5)
    for t in (0, 1):
        p.panel(
            lambda u, v: contour(t, v, 2 * u - 1),
            2,
            12,
            "BladeEdge" if t else "Steel",
            cyclic=False,
            flip=bool(t),
        )
        p.panel(lambda u, v: contour(u, t, 2 * v - 1), 16, 2, "Steel", cyclic=False, flip=bool(t))
    p.bead(wood(-0.169) - Y * 0.016, (0.004, 0.002, 0.004), "Brass", n=9)
    return p.mesh()


def pedestal():
    p = Part("Pedestal")
    for z, r, h in ((0, 0.555, 0.100), (0.100, 0.50, 0.110)):
        profile = [
            (r - 0.009, z),
            (r, z + 0.009),
            (r, z + h - 0.012),
            (r - 0.010, z + h - 0.002),
            (r - 0.015, z + h),
        ]
        n = 72
        for j in range(len(profile) - 1):
            r0, z0 = profile[j]
            r1, z1 = profile[j + 1]
            p.panel(
                lambda u, t: Vector(
                    (
                        (r0 + t * (r1 - r0)) * cos(tau * u),
                        (r0 + t * (r1 - r0)) * sin(tau * u),
                        z0 + t * (z1 - z0),
                    )
                ),
                n,
                1,
                "SlateEdge" if j == 1 else "Slate",
                uv=(0, 0, 4, 0.19),
            )
        for j, flip in ((0, True), (-1, False)):
            rad, h0 = profile[j]
            mid = p.vertex((0, 0, h0), None)
            verts = [p.vertex((rad * cos(i * tau / n), rad * sin(i * tau / n), h0), None) for i in range(n)]

            def uv(i):
                return (0.5 + 0.49 * cos(i * tau / n), 0.5 + 0.49 * sin(i * tau / n))

            for i in range(n):
                p.face((mid, verts[i], verts[(i + 1) % n]), "Slate", ((0.5, 0.5), uv(i), uv(i + 1)), flip)
    return p.mesh()


def effects():
    burst = Part("Slash", slots=["BladeEdge", "Brass"])
    for j in range(4):

        def ribbon(u, t):
            a = (u - 0.49) * (1.98 - j * 0.13) + j * 0.032
            r = 0.438 - 0.033 * j + (0.066 - 0.007 * j) * t * sin(pi * u) ** 0.85 + 0.0004 * t
            return Vector((r * sin(a), j * 0.015 + 0.018 * cos(a * 3), r * cos(a) - 0.40))

        burst.panel(ribbon, 52, 6, "BladeEdge" if j == 1 else "Brass", cyclic=False, uv=(1, 0, 2, 1))
    rng = np.random.default_rng(23)
    for _ in range(70):
        q = Vector(tuple(rng.normal(0, 0.065, 3)))
        d = Vector((rng.normal(), rng.normal() * 0.55, rng.normal())).normalized()
        burst.tube([q, q + d * rng.uniform(0.014, 0.111)], lambda t: 0.0025 * (1 - 0.95 * t), "Brass", n=4)
    ash = Part("Ash", slots=["Brass", "Bronze", "Slate", "SlateEdge"])
    for i in range(298):
        a = rng.uniform(0, tau)
        if i < 150:
            # Flame front, on the outside of the vanishing skirt.
            r = rng.uniform(0.277, 0.435)
            h = rng.uniform(0.71, 0.819) - min(0.32, rng.exponential(0.071))
        elif i < 229:
            r = rng.uniform(0.055, 0.434)
            h = rng.uniform(0.235, 0.729)
        else:
            r = rng.uniform(0.037, 0.45)
            h = 0.216 + rng.exponential(0.031)
        s = rng.uniform(0.0013, 0.0057)
        # Ember temperature falls with the distance from the burning edge.
        if i == 0:
            mat = "Brass"
        else:
            hot = h > 0.63 or (i > 230 and rng.random() < 0.22)
            mat = rng.choice(
                ["Brass", "Bronze", "Slate", "SlateEdge"],
                p=[0.35, 0.36, 0.21, 0.08] if hot else [0.08, 0.19, 0.46, 0.27],
            )
        if mat in {"Slate", "SlateEdge"}:
            s *= 1.36
        ash.bead(
            (r * cos(a), r * sin(a), h),
            (s * 0.83, s * 0.65, s * rng.uniform(0.85, 2.55)),
            mat,
            n=4,
            axis=Vector((rng.normal(0, 0.5), rng.normal(0, 0.4), 1)),
        )
    return [burst.mesh("SM_LittleRed_Slash"), ash.mesh("SM_LittleRed_AshEmbers")]


def interp(*a):
    return float(np.interp(*a))


def linspace(*a):
    return np.linspace(*a).tolist()


def arange(*a):
    return np.arange(*a).tolist()
