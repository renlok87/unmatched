"""Hand-stitched baldric, belt furniture, field pouch, sheathed knife and hunting horn."""

from math import sin, cos, pi, asin
from mathutils import Vector
from surfaces import Mesh, X, Y, Z, TAU, lerp, smooth, cubic, mix
from tailoring import TORSO, torso, profile, chest, face_y, ring, ell, rounded, stitch, rect_points, band


def buckle(m, centre, lateral, along, a, b, bind):
    normal = lateral.cross(along).normalized()
    # Raised edge, dark keeper, oval pin, inner wear ridge and rivets.
    m.tube(rect_points(centre, lateral, along, a, b, 0.009), 0.0046, "Gold", bind, 8, True, axis=normal)
    m.tube(
        rect_points(centre + normal * 0.003, lateral, along, a + 0.002, b + 0.002, 0.011),
        0.0015,
        "Bronze",
        bind,
        6,
        True,
        axis=normal,
    )
    m.tube(
        [
            centre - lateral * a + normal * 0.002,
            centre - lateral * 0.009 + normal * 0.006,
            centre + lateral * 0.009 + normal * 0.004,
        ],
        0.0026,
        "Gold",
        bind,
        7,
    )
    ring(m, centre + lateral * 0.009 + normal * 0.001, normal, 0.0047, 0.00145, "Bronze", bind, 12, 5)
    for e in (-1, 1):
        for f in (-1, 1):
            ell(
                m,
                centre + lateral * (a - 0.006) * e + along * (b - 0.002) * f + normal * 0.004,
                (0.0022, 0.0022, 0.0014),
                "Edge",
                bind,
                lateral,
                along,
                8,
                4,
            )


def waist(m):
    def belt(u, v):
        a = TAU * u
        z = 1.068 + 0.067 * (v - 0.5) + 0.006 * cos(a) - 0.009 * sin(a)
        p = chest(a, z, 0.030 + 0.010 * max(0.0, cos(a)) ** 8, False)
        return p + Vector((0.002 * sin(3 * a), -0.007 * max(0.0, cos(a)), 0.002 * sin(4 * a)))

    band(m, belt, torso, "Leather", 90, "DarkHide")
    for a in (-0.85, -0.56, 0.58, 0.87, 1.61, -1.61, 2.43, -2.43, 3.14):
        n = Vector((sin(a), -cos(a), 0))
        side = n.cross(-Z)
        mid = belt(a / TAU, 0.5)
        rounded(m, mid + n * 0.003, side, Z, 0.014, 0.043, 0.013, 0.004, "DarkHide", torso)
        for z in (-0.031, 0.031):
            ell(m, mid + Z * z + n * 0.011, (0.0038, 0.0038, 0.0024), "Bronze", torso, side, Z)
    buckle(m, belt(0.0, 0.5) - Y * 0.011, X, Z, 0.041, 0.035, torso)
    for i in (-5, -4, -3, 3, 4, 5):
        a = 0.071 * i
        p = belt(a / TAU, 0.53)
        n = Vector((sin(a), -cos(a), 0))
        ell(m, p + n * 0.001, (0.0045, 0.0045, 0.0018), "DarkHide", torso, n.cross(-Z), Z)
        ring(m, p + n * 0.002, n, 0.0045, 0.0008, "Bronze", torso, 10)

    # A narrow woven centre stripe peeks through the leather keepers.
    def stripe(u, v):
        p = belt(v, 0.425 + 0.15 * u)
        return p + Vector((sin(TAU * v), -cos(TAU * v), 0)) * 0.0012

    m.grid(2, 120, stripe, "Tunic", torso, False, True, lambda u, v: (u * 0.21, v * 4))
    m.grid(
        2,
        72,
        lambda u, v: stripe(u, v * 0.23 + 0.39) + Y * 0.0015,
        "Braid",
        torso,
        False,
        True,
        lambda u, v: (v * 3, u),
    )


def baldric(m):
    # The same shoulder-to-hip direction is carried over the back.
    for rear in (False, True):
        d = 1 if rear else -1

        def strap(u, v):
            z = 1.082 + 0.441 * v + (u - 0.5) * (0.039 - 0.018 * smooth(0.67, 1.0, v))
            if rear:
                z -= 0.032 * (1.0 - smooth(0.0, 0.225, v))
            x = 0.173 - 0.334 * v + (u - 0.5) * 0.055
            width = profile(TORSO, z)[0]
            theta = asin(max(-0.99, min(0.99, x / width)))
            a = pi - theta if rear else theta
            delta = 0.017 if rear else 0.023 + 0.015 * (1 - smooth(0.071, 0.143, abs(x)))
            y = chest(a, z, delta, True).y
            y += d * (0.002 + 0.007 * sin(pi * u) + 0.009 * smooth(1.39, 1.485, z))
            if not rear:
                y = min(y, face_y(x, z, 0.030 if abs(x) < 0.122 else 0.019) - 0.009)
                y -= 0.017 * smooth(1.202, 1.333, z) * (1.0 - smooth(1.40, 1.51, z))
            else:
                y = max(y, face_y(x, z, 0.013, True) + 0.004)
                # Pass above the gathered back panel, then tuck under the belt.
                reach = 0.027 * smooth(1.052, 1.100, z) * (1.0 - smooth(1.119, 1.224, z))
                y += reach
            width, front, back = profile(TORSO, z)
            section = (front + back) * 0.5 + d * ((back - front) * 0.5 + 0.006) * max(
                0, 1 - (x / (width + 0.006)) ** 2
            ) ** 0.5
            y = lerp(y, section, smooth(0.817, 1.0, v))
            return Vector((x, y, z))

        if not rear:

            def bridge(u, t):
                p = strap(u, 1)
                # Find the upper surface of the same elliptical shoulder section
                # that the vest uses, with 6 mm for the binding and garment ease.
                _, front, back = profile(TORSO, p.z)
                y = lerp(p.y, front + back - p.y, t)
                lo, hi = p.z, 1.578
                for _ in range(12):
                    z = 0.5 * (lo + hi)
                    w, front, back = profile(TORSO, z)
                    e = (p.x / (w + 0.006)) ** 2 + (
                        (y - 0.5 * (front + back)) / (0.006 + (back - front) * 0.5)
                    ) ** 2
                    if e > 1.0:
                        hi = z
                    else:
                        lo = z
                return Vector((p.x, y, lo))

            m.grid(12, 24, bridge, "Leather", torso)
            for u in (0.018, 0.982):
                m.tube([bridge(u, j / 28) for j in range(29)], 0.003, "DarkHide", torso, 6)
                stitch(m, lambda v: bridge(0.08 if u < 0.5 else 0.92, v) + Z * 0.0013, 22, torso, 0.001)
        m.grid(12, 52, strap, "Leather", torso, False, rear, uv=lambda u, v: (0.31 * u, 1.65 * v))
        for u in (0.0, 1.0):
            m.tube([strap(u, i / 48) for i in range(49)], 0.0028, "DarkHide", torso, 6)
            stitch(m, lambda v: strap(0.084 if not u else 0.916, v) + Y * d * 0.0018, 50, torso, 0.00085, "Seam")
        for i in range(8):
            v = 0.05 + 0.094 * i
            p = strap(0.5, v)
            if rear or v < 0.52:
                ell(m, p + Y * d * 0.0016, (0.004, 0.004, 0.0015), "DarkHide", torso, X, Z, 9, 4)
                ring(m, p + Y * d * 0.0021, Y * d, 0.0044, 0.00092, "Bronze", torso, 10)
        if rear:
            # Keeper riveted through the turnback on the belt.
            p = strap(0.5, 0.143)
            n = Vector((0.36, 0.932, 0)).normalized()
            x = Vector((-0.78, 0.33, -0.53)).normalized()
            t = n.cross(x).normalized()
            rounded(m, p + n * 0.004, x, t, 0.034, 0.007, 0.006, 0.004, "DarkHide", torso)
            for i in (-1, 1):
                ell(m, p + n * 0.010 + x * (i * 0.024), (0.0036, 0.0036, 0.002), "Bronze", torso, x, t)
        if not rear:
            v = 0.673
            p = strap(0.5, v) - Y * 0.023
            x = Vector((0.80, 0, 0.60))
            up = Vector((-0.60, 0, 0.80))
            buckle(m, p, x, up, 0.038, 0.031, "spine_03")
            rounded(m, p - up * 0.062 + Y * 0.007, x, up, 0.032, 0.011, 0.012, 0.003, "Cognac", "spine_03")
            for sign in (-1, 1):
                ell(
                    m,
                    p - up * 0.062 + x * sign * 0.023 - Y * 0.003,
                    (0.003, 0.003, 0.002),
                    "Gold",
                    "spine_03",
                    x,
                    up,
                )
            ring(m, strap(0.5, 0.025) - Y * 0.008, Vector((0.46, -0.88, 0.10)), 0.024, 0.004, "Gold", torso, 22, 7)


def return_strap(m):
    # Short counterstrap tucked behind the broad baldric and sewn at the side.
    def point(u, v):
        z = 1.253 + 0.21 * v + 0.023 * (0.5 - u)
        x = 0.027 + 0.128 * v + 0.031 * (u - 0.5)
        y = face_y(x, z, 0.033 + 0.006 * sin(pi * u) + 0.009 * (1 - smooth(0.10, 0.14, x)))
        return Vector((x, y, z))

    m.grid(7, 31, point, "DarkHide", torso, uv=lambda u, v: (0.14 * u, 0.89 * v))
    for u in (0.018, 0.982):
        m.tube([point(u, k / 30) for k in range(31)], 0.002, "Leather", torso, 5)
        stitch(m, lambda t: point(0.10 + 0.8 * u, t) - Y * 0.0013, 21, torso, 0.00091, "Seam")
    # The upper end terminates at a leather rosette sewn to the lapel.
    anchor = point(0.5, 1.0)
    lateral = Vector((0.86, 0.48, 0.0)).normalized()
    normal = lateral.cross(Z)
    ell(m, anchor, (0.027, 0.028, 0.010), "Leather", torso, lateral, Z, 22, 6)
    ring(m, anchor + normal * 0.008, normal, 0.021, 0.0023, "Bronze", torso, 24, 6)
    ring(m, anchor + normal * 0.009, normal, 0.015, 0.0011, "Gold", torso, 22, 5)
    ell(m, anchor + normal * 0.010, (0.009, 0.009, 0.005), "Gold", torso, lateral, Z)
    for v in (0.26, 0.43, 0.60, 0.77):
        p = point(0.5, v) - Y * 0.0025
        ell(m, p, (0.0042, 0.0042, 0.0027), "Bronze", torso, X, Z)
        ring(m, p, -Y, 0.0047, 0.00087, "Gold", torso, 10, 4)


def pouch(m):
    pivot = Vector((-0.212, -0.167, 0.937))
    right = Vector((0.77, -0.638, 0.033)).normalized()
    front = right.cross(Z).normalized()
    up = front.cross(right)

    def bind(p, *_):
        return mix("pelvis", "thigh_r", smooth(1.035, 0.84, p.z) * 0.50)

    for i in (-1, 1):
        a = pivot + right * (i * 0.037)
        join = Vector((-0.174 + i * 0.031, -0.167 - i * 0.035, 1.082))
        m.tube(
            [a + up * 0.036, a + up * 0.099 - front * 0.011, join],
            0.013,
            "DarkHide",
            bind,
            8,
            axis=right,
            aspect=0.47,
        )
        m.tube(
            [join - Z * 0.02, join + Z * 0.021, join + Z * 0.014 - front * 0.031],
            0.012,
            "Leather",
            bind,
            8,
            axis=right,
            aspect=0.45,
        )
    rounded(m, pivot, right, up, 0.074, 0.056, 0.058, 0.015, "DarkHide", bind, 0.006)
    rounded(m, pivot + front * 0.031, right, up, 0.071, 0.054, 0.012, 0.014, "Leather", bind, 0.004)
    rounded(m, pivot + front * 0.04 + up * 0.024, right, up, 0.074, 0.036, 0.014, 0.014, "Cognac", bind, 0.004)
    m.tube(
        rect_points(pivot + front * 0.048 + up * 0.024, right, up, 0.068, 0.031, 0.011),
        0.0019,
        "DarkHide",
        bind,
        5,
        True,
    )
    for i in (-1, 1):
        p = pivot + right * (0.042 * i) + front * 0.05
        rounded(m, p, right, up, 0.010, 0.048, 0.009, 0.008, "DarkHide", bind)
        ell(m, p + front * 0.006 - up * 0.020, (0.005, 0.005, 0.003), "Gold", bind, right, up)
        m.tube(
            rect_points(p + front * 0.005 + up * 0.009, right, up, 0.012, 0.012, 0.005),
            0.0018,
            "Bronze",
            bind,
            6,
            True,
        )
    # A closed decorative scabbard and a short dark hilt over the right pouch.
    top = Vector((-0.143, -0.225, 1.098))
    end = Vector((-0.258, -0.258, 0.701))
    axis = (top - end).normalized()
    a = front.cross(axis).normalized()
    m.tube(
        [end, end.lerp(top, 0.08), end.lerp(top, 0.22), end.lerp(top, 0.66), top],
        lambda v: 0.010 + 0.011 * min(1.0, v * 2.7),
        "Leather",
        bind,
        12,
        axis=a,
        aspect=0.57,
    )
    m.tube([end + a * 0.009, end.lerp(top, 0.24) + a * 0.021, top + a * 0.021], 0.002, "Seam", bind, 5)
    for t in (0.02, 0.60, 0.86, 0.98):
        c = end.lerp(top, t)
        m.tube(
            [c - axis * 0.008, c + axis * 0.008],
            0.0225 if t > 0.1 else 0.0124,
            "Bronze",
            bind,
            12,
            axis=a,
            aspect=0.62,
        )
    # Two keepers wrap the scabbard and terminate inside the belt and pouch.
    for t in (0.60, 0.86):
        c = end.lerp(top, t)
        m.tube(
            [c + front * 0.007, c + Y * 0.032, c + Y * 0.081 + X * 0.016],
            0.014,
            "DarkHide",
            bind,
            8,
            axis=Z,
            aspect=0.68,
        )
        ring(m, c, axis, 0.0218, 0.0038, "Gold", bind, 18, 5)
    m.tube([top, top + axis * 0.096], 0.0145, "Wood", torso, 12)
    m.tube([top + axis * 0.092, top + axis * 0.104], 0.017, "Gold", torso, 12)
    for i in range(7):
        ring(m, top + axis * (0.012 + i * 0.011), axis, 0.0146, 0.0013, "Cognac", torso, 12, 5)


def hunting_horn(m):
    """Curved, hollow silhouette with bone striations and chased brass ferrules."""
    guide = [
        Vector(p) + Vector((0.012, -0.012, 0.0))
        for p in [
            (0.149, -0.268, 0.928),
            (0.177, -0.283, 0.847),
            (0.241, -0.245, 0.784),
            (0.294, -0.187, 0.807),
            (0.313, -0.141, 0.874),
        ]
    ]

    def bind(p, *_):
        return "thigh_l"

    def frame(t):
        q = cubic(guide, t)
        d = (cubic(guide, t + 0.003) - cubic(guide, t - 0.003)).normalized()
        x = d.cross(Vector((0.7, -0.72, 0))).normalized()
        y = d.cross(x)
        return q, d, x, y

    def radius(t):
        return 0.042 - 0.030 * t + 0.002 * sin(pi * t)

    def horn(u, v, offset=0.0):
        p, d, x, y = frame(v)
        r = radius(v) + offset + 0.0007 * sin(u * TAU * 16.0 + 0.8 * v)
        return p + (x * cos(TAU * u) + y * sin(TAU * u)) * r

    g = m.grid(36, 42, horn, "Horn", bind, True)
    m.cap(g[-1], "Gold")
    g = m.grid(36, 8, lambda u, v: horn(u, v * 0.17, -0.004), "DarkHide", bind, True, True)
    m.cap(g[-1], "Etch", True)
    for start, width in ((0.0, 0.145), (0.58, 0.13), (0.916, 0.081)):

        def mount(u, v):
            return horn(u, start + v * width, 0.0025)

        m.grid(40, 5, mount, "Bronze", bind, True)
        for edge in (0.0, 1.0):
            q, d, x, y = frame(start + edge * width)
            ring(m, q, d, radius(start + edge * width) + 0.0025, 0.0037, "Gold", bind, 30, 7)
        if width > 0.09:
            for phase in (0.0, pi):
                pts = [mount(i / 66, 0.50 + 0.30 * sin(5 * TAU * i / 66 + phase)) for i in range(66)]
                m.tube(pts, 0.0018, "Gold", bind, 5, True)
    q, d, x, y = frame(0.0)
    ring(m, q, d, radius(0), 0.004, "Gold", bind, 40, 7)
    for from_pt, to in [(Vector((0.086, -0.231, 1.058)), 0.094), (Vector((0.211, -0.093, 1.082)), 0.892)]:
        q, d, x, y = frame(to)
        direction = (from_pt - q).normalized()
        centre = q + direction * (radius(to) * 0.46 + 0.007)
        m.tube([q + direction * 0.001, centre + direction * 0.003], 0.0055, "Bronze", bind, 8)
        ring(m, centre, Vector((0.5, -0.87, 0.0)), 0.012, 0.0035, "Gold", bind, 16)
        ring(m, from_pt, Vector((0.38, -0.92, 0)), 0.015, 0.0036, "Gold", torso, 16)
        # The carved horn is rigid. Only the two straps flex between belt and thigh.
        path = [from_pt - direction * 0.012, (from_pt + centre) * 0.5 - Y * 0.012, centre + direction * 0.007]

        def strap_fit(p, t):
            return mix(torso(from_pt), "thigh_l", smooth(0.015, 0.985, t))

        m.tube([cubic(path, i / 10) for i in range(11)], 0.011, "Leather", strap_fit, 9, axis=X, aspect=0.4)
        for k in (0.20, 0.74):
            c = cubic(path, k)
            m.tube(
                [c - direction * 0.007, c + direction * 0.007],
                0.012,
                "Bronze",
                strap_fit(c, k),
                9,
                axis=X,
                aspect=0.56,
            )


def gear(arm):
    m = Mesh()
    waist(m)
    baldric(m)
    return_strap(m)
    pouch(m)
    hunting_horn(m)
    return m.build("SK_Huntsman_Gear", arm)
