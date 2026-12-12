"""Cut linen, fitted bodice, full wool skirt, apron and boots over the posed rig."""

from math import sin, cos, pi, tau, exp
import numpy as np
from mathutils import Vector
from red_mesh import Part, X, Y, Z, smooth, weights


def flex(start, stop, value, linear):
    t = min(1.0, max(0.0, (value - start) / (stop - start)))
    return t * (linear + (1 - linear) * t * (3 - 2 * t))


def torso(p):
    # Overlap the two spine transitions across the belt. A sudden change of
    # gradient under the buckle folded the leather onto itself during kneeling.
    waist = flex(0.9, 1.033, p[2], 0.75)
    rib = flex(1.012, 1.145, p[2], 0.75)
    return {"pelvis": 1 - waist, "spine_02": waist * (1 - rib), "spine_03": waist * rib}


def torso_point(a, z, extra=0.0):
    heights = [0.934, 1.0, 1.058, 1.103, 1.172, 1.217, 1.248, 1.29, 1.35, 1.394]
    rx = interp(z, heights, [0.176, 0.156, 0.138, 0.132, 0.144, 0.161, 0.161, 0.166, 0.157, 0.097])
    ry = interp(z, heights, [0.128, 0.119, 0.106, 0.104, 0.118, 0.135, 0.136, 0.127, 0.118, 0.096])
    cy = interp(z, heights, [-0.022, -0.038, -0.034, -0.026, -0.017, -0.010, -0.002, 0.005, 0.014, 0.023])
    return Vector(((rx + extra) * sin(a), cy - (ry + extra) * cos(a), z))


def blouse(rig):
    p = Part("Blouse", rig)

    def front(u, t):
        a = tau * u
        seam = 1.197 - 0.028 * cos(2 * a) - 0.016 * cos(a)
        z = 1.082 + (0.241 - 0.024 * cos(a) - 0.006 * cos(2 * a)) * t
        z += 0.003 * sin(a * 35) * t**7
        gather = 0.005 * sin(34 * a + 0.9 * sin(t * 6 + 3 * a)) + 0.003 * cos(23 * a + t * 4)
        extra = (
            0.011
            + gather * (0.38 + 0.65 * t)
            + 0.006 * sin(4 * pi * t - 2 * cos(3 * a))
            + 0.006 * sin(pi * t)
        )
        # Stitch the underlap to the inside of the facing, then release the gathers.
        extra = 0.006 + (extra - 0.006) * smooth(seam - 0.005, seam + 0.030, z)
        # Add ease on the shoulder blades, above the top edge of the fitted leather.
        ease = smooth(1.201, 1.308, z) * smooth(0.04, 0.62, -cos(a))
        q = torso_point(a, z, extra + 0.012 * ease)
        q.y += (0.012 + 0.009 * sin(a) ** 2) * ease
        # Front facing stands clear of the clavicles on both sides of the neck.
        q.y -= (0.008 + 0.007 * sin(a) ** 2) * smooth(0.06, 0.71, cos(a)) * smooth(1.197, 1.257, z)
        q.x *= 1 + 0.018 * smooth(1.197, 1.263, z)
        return q

    p.panel(front, 130, 25, "Linen", torso, uv=(0, 0, 3, 1))
    rim = [front(i / 150, 1) for i in range(150)]
    p.tube(rim, 0.005, "Ivory", "spine_03", 7, True)

    def ruching(u, v):
        a = tau * u
        q = front(u, 1 - 0.067 * (1 - v))
        gather = sin(53 * a + 0.66 * sin(9 * a) + 0.53 * v)
        outside = Vector((sin(a), -cos(a), 0))
        return (
            q + outside * (0.0037 + 0.0041 * gather) * (0.61 + 0.39 * v) + Z * v * (0.007 + 0.002 * gather)
        )

    p.panel(ruching, 318, 4, "Linen", "spine_03", uv=(0, 0, 2, 0.06))
    p.tube([ruching(j / 318, 1) for j in range(318)], 0.00144, "Ivory", "spine_03", 5, True)
    for side in [-1, 1]:
        string = [
            front((side * 0.01) % 1, 1 - t * 0.29) - Y * 0.003 + X * 0.005 * sin(t * 6)
            for t in linspace(0, 1, 13)
        ]
        p.tube(string, 0.0019, "Ivory", "spine_03")
        p.bead(string[-1], (0.003, 0.003, 0.004), "Brass", "spine_03")
    for t in [0.76, 0.85, 0.94]:
        p.bead(front(0, t) - Y * 0.004, (0.0045, 0.003, 0.0045), "Brass", "spine_03")
    inspected = []
    for side, tag in ((-1, "r"), (1, "l")):
        inspected += open_sleeve(p, rig, side, tag)
    ob = p.mesh()
    free = ob.data.attributes.new("free_fabric", "BOOLEAN", "FACE")
    for i in inspected:
        free.data[i].value = True
    return ob


def open_sleeve(p, rig, s, tag):
    upper, lower = "upperarm_" + tag, "lowerarm_" + tag
    sh = rig.data.bones[upper].head_local
    el = rig.data.bones[lower].head_local
    hand = rig.data.bones["hand_" + tag].head_local
    axis = (el - sh).normalized()
    length = (el - sh).length
    fore = (hand - el).normalized()

    def sleeve_w(q):
        d = (Vector(q) - sh).dot(axis)
        if d < 0.064:
            return weights("spine_03", upper, flex(-0.107, 0.064, d, 0.63))
        # The two actions demand different amounts of forearm twist. Spread
        # the rotation through the return and the rolled bands, not just the cuff.
        if tag == "r":
            return weights(upper, lower, flex(0.160, 0.332, d, 0.88))
        return weights(upper, lower, flex(0.154, 0.313, d, 0.18))

    def cuff(u, t):
        a = tau * u
        d = -0.052 + 0.353 * t
        d += smooth(0.56, 0.92, t) * (0.004 * sin(3 * a + t * 2) + s * 0.005 * cos(a + 1.2))
        # Integrate the tangent over the elbow. Its radius of curvature must
        # accommodate the thickest pleat even before the arm bends.
        reach = 0.097
        start, end = length - reach, length + reach
        t_elbow = min(1.0, max(0.0, (d - start) / (end - start)))
        sweep = (end - start) * (t_elbow**3 - 0.5 * t_elbow**4) + max(0, d - end)
        c = sh + d * axis + (fore - axis) * sweep
        f = axis.lerp(fore, smooth(start, end, d)).normalized()
        side = f.cross(Y).normalized()
        back = side.cross(f).normalized()
        r = interp(
            t,
            [0, 0.14, 0.33, 0.54, 0.68, 0.76, 0.84, 0.93, 1],
            [0.037, 0.069, 0.077, 0.068, 0.065, 0.077, 0.079, 0.073, 0.061],
        )
        r += 0.0045 * sin(10 * a + t * 4) + 0.003 * cos(7 * a + 2 * t)
        r += 0.006 * sin(11 * pi * t + 1.8 * sin(3 * a)) * smooth(0.15, 0.74, t)
        # Rolled linen folds alternate in depth and pitch around the elbow.
        r += smooth(0.68, 0.82, t) * (
            0.0055 * sin(58 * t + 1.26 * sin(a + 0.2 * s)) + 0.003 * cos(35 * t + 4 * a)
        )
        # Give the linen a small ease on the inside of the elbow and
        # turn the lip back onto the cuff without closing over the forearm.
        q = c + r * (back * cos(a) + side * sin(a))
        return q + (q - el - fore * 0.037).normalized() * (0.0058 * smooth(0.904, 1.0, t))

    cols, rows = 56, 52
    start = len(p.faces)
    p.panel(cuff, cols, rows, "Linen", sleeve_w, uv=(0, 0, 1.6, 1.3))
    # The high end of the panel is inset in the neck opening. The return is inside the sleeve.
    free_start = start + int(0.32 * rows) * cols

    def return_fold(u, t):
        q = cuff(u, 1)
        return q.lerp(el + fore * 0.037, 0.051 * t) - fore * (0.0068 * t * t)

    p.panel(return_fold, cols, 5, "Linen", sleeve_w, uv=(0, 0, 1.6, 0.16))
    for i, t in enumerate([0.816, 0.911, 0.986]):
        loop = [
            cuff(k / 76, t + 0.009 * sin(k * pi / 19 + i) + s * 0.007 * cos(tau * k / 76))
            for k in range(76)
        ]
        if tag == "r" and i == 0:
            # The inner turn lies over the extensor side when the arm
            # straightens. Add a small local allowance at the roll.
            for index, point in enumerate(loop):
                point.y += 0.0038 * exp(6.2 * (cos(tau * index / len(loop) - 0.205) - 1))
        p.tube(
            loop,
            lambda u: (0.0075 if i < 2 else 0.0045) * (1 + 0.26 * sin(tau * u * 3 + i)),
            "Ivory" if i != 1 else "Linen",
            sleeve_w,
            8,
            True,
        )
    return list(range(free_start, len(p.faces)))


def bodice(rig):
    p = Part("Bodice", rig)

    def leather(u, t):
        a = tau * u
        z = 0.986 - 0.027 * cos(4 * a) * (0.98 - t) ** 5 + (0.211 - 0.028 * cos(a * 2) - 0.016 * cos(a)) * t
        seam = 0.0016 * sin(14 * a) * (1 - t * 0.3)
        return torso_point(a, z, 0.024 + seam + 0.0024 * sin(18 * t + a * 2))

    p.panel(leather, 96, 28, "Leather", torso, uv=(0, 0, 2, 1))
    for v in (0.005, 0.995):
        p.tube([leather(i / 120, v) for i in range(120)], 0.0035, "Welt", torso, 7, True)
    for u in (0.039, 0.109, 0.215, 0.365, 0.5, 0.635, 0.785, 0.891, 0.961):
        a = u * tau
        edge = [leather(u, t) + 0.002 * Vector((sin(a), -cos(a), 0)) for t in linspace(0.02, 0.99, 24)]
        p.tube(edge, 0.0019, "Belt", torso, 6)
        for j in range(0, 22, 2):
            p.tube([edge[j], edge[j].lerp(edge[j + 1], 0.65)], 0.00098, "Welt", torso, 4)
    # Punched eyelets and individual crossed cords on the centre seam.
    for sign in (-1, 1):
        eyes = []
        for j in range(5):
            pos = leather(sign * (0.029 + 0.005 * j / 4), 0.385 + 0.133 * j) - Y * 0.005
            p.ring(pos, 0.0056, 0.00165, -Y, "Brass", torso, 14)
            eyes.append(pos)
        for j in range(4):
            p1, p2 = eyes[j], eyes[j + 1]
            end = Vector((-p2.x, p2.y, p2.z))
            points = [
                p1.lerp(end, t)
                - Y * (0.003 + (0.009 + 0.0035 * sign * (-1) ** j + 0.0015 * sin(j * 1.72)) * sin(t * pi))
                - Z * (0.0036 + 0.0014 * sin(3 * j + sign)) * sin(pi * t)
                for t in linspace(0, 1, 9)
            ]
            p.tube(points, 0.00322, "Cord", torso, 8)

    def belt(u, t):
        a = u * tau
        drape = 0.0051 * sin(2 * a - 0.1) + 0.0038 * cos(3 * a + 0.8) - 0.0033
        bulge = 0.0339 + 0.0015 * cos(11 * a) + 0.0019 * sin(pi * t) + 0.0013 * sin(8 * a + 3 * t)
        return torso_point(a, 1.034 + 0.043 * t + drape, bulge)

    p.panel(belt, 90, 5, "Belt", torso, uv=(0, 0, 2, 0.3))
    for v in (0.01, 0.99):
        p.tube([belt(i / 96, v) for i in range(96)], 0.0021, "Welt", torso, 6, True)
    # Broken waxed-thread saddle stitch follows the worked edges and keeper.
    for v in (0.139, 0.874):
        for j in range(102):
            if j < 4 or j > 97:
                continue
            points = []
            for u in (j / 102, (j + 0.68) / 102):
                points.append(belt(u, v) + 0.00115 * Vector((sin(u * tau), -cos(u * tau), 0)))
            p.tube(points, 0.00077, "Welt", torso, 4)
    anchor = belt(0, 0.60) - Y * 0.011
    p.buckle(anchor, 0.032, 0.023, 0.005, "Brass", torso)
    for side in (-1, 1):
        for j in range(3):
            p.bead(
                belt((0.043 + 0.014 * j) * side, 0.50) - Y * 0.002,
                (0.0026, 0.00175, 0.0026),
                "Brass",
                torso,
                7,
            )
        p.tube([belt(side * 0.167, t) for t in linspace(-0.10, 1.10, 7)], 0.007, "Leather", torso, 7)
    # Small leather tie encircling the plait where it crosses the upper bodice.
    for j in range(3):
        p.ring(
            (-0.105, -0.172, 1.307 + j * 0.004),
            0.029,
            0.0033,
            (0.21, 0.26, 1),
            "Brass" if j == 1 else "Belt",
            "spine_03",
            22,
        )
    return p.mesh()


def skirt_w(p):
    if p[2] > 0.998:
        return torso(p)
    # Give the leading knee more room while preserving the back weighting under the cape.
    front = smooth(0.098, -0.109, p[1])
    if p[2] > 0.76:
        knee = 0.77 + 0.14 * smooth(-0.017, -0.126, p[0])
        # Settle the high pleats under the tied loop while leaving the opposite
        # edge free to roll with the leading thigh.
        top = 0.998 - 0.032 * smooth(-0.064, 0.022, p[0])
        t = front * smooth(top, knee, p[2]) + (1 - front) * smooth(0.932, 0.76, p[2])
        return {
            **{bone: q * (1 - t) for bone, q in torso(p).items()},
            "skirt_f_01": t * front,
            "skirt_b_01": t * (1 - front),
        }
    # Keep the diagonal tension line over the forward knee, but let the
    # adjacent folds under the apron gather at different heights. Evaluate
    # the same rest-space field on wool, petticoat, apron and all hems.
    x = p[0]
    bunch = (0.043 * sin(19 * x + 0.52) + 0.017 * sin(41 * x - 0.92)) * front
    bunch += 0.018 * smooth(-0.17, 0.034, x) * front
    t = smooth(0.736 + 0.27 * bunch, 0.515 + bunch, p[2])
    return {
        "skirt_f_01": front * (1 - t),
        "skirt_f_02": front * t,
        "skirt_b_01": (1 - front) * (1 - t),
        "skirt_b_02": (1 - front) * t,
    }


def skirt_point(u, t):
    h = 1 - t
    a = u * tau
    a += 0.047 * sin(pi * h) * sin(2 * a + 0.88 * h) + 0.026 * h * sin(5 * a - 3 * h)
    phase = 21 * a + 0.83 * sin(5 * a + 2.67 * h) + 0.62 * sin(7 * a - 3 * h)
    folds = (
        sin(phase + 0.84 * sin(h * 3.1 + 4 * a))
        + 0.51 * cos(13 * a + 3.6 * h)
        + 0.29 * sin(33 * a - 4.3 * h)
        + 0.27 * sin(13 * h - 4 * a) * sin(pi * h)
        + 0.34 * cos(26 * h + 7 * a) * sin(pi * h) ** 2
        + 0.28 * sin(7 * a + 5 * h)
    )
    # Longer drags below the right knee break into short compression folds
    # at the welt. Ease this change to zero at the back under the cloak.
    leading = smooth(0.05, 0.92, cos(a))
    fluting = sin(4.7 * sin(2 * a - 0.6) + 3.1 * h)
    ripple = (0.006 + 0.010 * h) * folds * (1.0 + 0.21 * leading * fluting)
    ripple += 0.0087 * leading * sin(9.9 * h + 3.8 * cos(a + 0.42)) * sin(pi * h) ** 2
    ripple += 0.0077 * sin(12.3 * h + 1.4 * sin(2 * a) + a) * sin(h * pi)
    ripple += 0.0047 * sin(21 * h + 4 * cos(3 * a)) * sin(h * pi) ** 2
    r = 0.187 + 0.164 * h**1.1 + 0.016 * sin(h * pi) + ripple
    depth = 0.161 + 0.112 * h + 0.013 * sin(h * pi) + ripple
    z = 1.018 - h * (0.635 + 0.012 * cos(a * 5) + 0.014 * sin(2 * a + 0.7) + 0.005 * folds)
    z += 0.0145 * leading * h**2.4 * sin(8 * a + 1.08 * h - 1.65)
    bell = Vector((r * sin(a), -0.024 - depth * cos(a), z))
    # Gather the top of the skirt into the corset. Keep the waistband
    # registered on the torso ellipse while the lower folds can travel.
    bound = torso_point(a, z, 0.019 + 0.0017 * folds)
    return bell.lerp(bound, smooth(0.913, 0.990, z))


def skirt(rig):
    p = Part("Skirt", rig)
    p.panel(skirt_point, 144, 40, "Skirt", skirt_w)

    def lower(u, v):
        q = skirt_point(u, 0.09 * v)
        q.z -= 0.042 + 0.005 * cos(u * tau * 27)
        q.x *= 0.946
        q.y *= 0.922
        q += Vector((sin(tau * u), -cos(tau * u), 0)) * (0.005 * sin(42 * tau * u))
        return q

    p.panel(lower, 168, 10, "Petticoat", skirt_w, uv=(0, 0, 4, 0.4))
    for fn, key, r in ((lower, "Petticoat", 0.003), (skirt_point, "Welt", 0.0035)):
        p.tube([fn(k / 164, 0) for k in range(164)], r, key, skirt_w, 6, True)
    p.tube([skirt_point(k / 160, 0.047) for k in range(160)], 0.0018, "Welt", skirt_w, 6, True)
    return p.mesh()


def apron_point(u, v):
    x = (u - 0.5) * 2
    t = 0.199 + 0.773 * v - 0.054 * (1 - x * x) * (1 - v)
    a = x * (0.774 - 0.111 * v)
    p = skirt_point(a / tau, t)
    # Broad sweep across the pleats and an independent catenary fold pattern.
    drape = 0.011 * cos(27 * x + 1.4 * cos(4 * v)) * (0.4 + 0.6 * v) + 0.008 * sin(20 * v - 6 * x * x)
    p.y -= (0.041 + drape + 0.009 * smooth(0.35, 0.02, v)) * (1 - 0.52 * smooth(0.917, 1.008, p.z))
    p.x += x * (0.0047 * smooth(0.78, 1.0, v) + 0.014 * smooth(0.42, 0.05, v))
    p.z += 0.005 * sin(12 * x) * v
    return p


def apron(rig):
    p = Part("Apron", rig)
    p.panel(apron_point, 92, 44, "Apron", skirt_w, False)

    # A separate gathered layer sits between the embroidered apron and heavy wool.
    def ruffle(u, v):
        # Use matching skirt coordinates at the same height. An offset in z
        # alone swaps the two surfaces whenever the fold tangent changes.
        q = apron_point(u, -0.082 + 0.129 * v)
        q.z -= 0.003 * sin(70 * u) * (1 - v)
        q.y += 0.010 + 0.002 * cos(37 * u + 0.81 * v)
        return q

    p.panel(ruffle, 92, 14, "Ivory", skirt_w, False, uv=(0, 0, 1.8, 0.58))
    p.tube([ruffle(u, 0) for u in linspace(0, 1, 94)], 0.0029, "Ivory", skirt_w, 6)
    for u in (0, 1):
        p.tube([apron_point(u, t) for t in linspace(0, 1, 65)], 0.0032, "Ivory", skirt_w, 6)
    p.tube([apron_point(u, 0.003) for u in linspace(0, 1, 94)], 0.003, "Ivory", skirt_w)
    for i in range(39):
        a = (i + 0.25) / 39
        pts = [apron_point(u, 0.037) - Y * 0.003 for u in (a, a + 0.014)]
        p.tube(pts, 0.00128, "Embroidery", skirt_w, 5)

    # The gathered band is continuous behind its three folded hems.
    def sash(u, v):
        a = u * tau
        z = 0.997 + 0.018 * v + 0.0022 * sin(3 * a + v) - 0.0028 * cos(a + 1.3 * v)
        thickness = 0.042 + 0.0013 * sin(a * 11 + 2 * v) + 0.0024 * min(1, max(0, cos(a)))
        return torso_point(a, z, thickness)

    p.panel(sash, 114, 5, "Ivory", torso, uv=(0, 0, 2, 0.13))
    for j in range(3):
        p.tube(
            [
                torso_point(
                    a,
                    0.998
                    - 0.0035 * smooth(0.9, 1.0, cos(a))
                    + j * 0.0089
                    + 0.0035 * sin(3 * a + 0.68 * j)
                    - 0.004 * cos(a + 1.8 * j)
                    + 0.0021 * sin(8 * a + j),
                    0.049 + 0.002 * smooth(0.39, 1, cos(a)) + 0.0016 * sin(a * 10 + j),
                )
                for a in arange(0, tau, tau / 90)
            ],
            0.0064,
            "Ivory",
            torso,
            7,
            True,
        )
    # The tied centre follows the waist. The two loose ends drape over the
    # front gather, whose moving cloth runs forward as the leading knee bends.
    knot = torso_point(0.434, 1.003, 0.061) - Y * 0.011

    # The leading knee lifts the ends first. Phase in the skirt driver
    # over the full length so the bow does not flip up in a forward bend.
    def streamer(q):
        z = q.z - 0.027 * smooth(1.012, 0.930, q.z)
        return skirt_w(Vector((q.x, -0.223, z)))

    p.bead(knot, (0.016, 0.017, 0.015), "Ribbon", torso, 12)
    for sign in (-1, 1):
        pts = []
        for t in linspace(0, 1, 29):
            loop = sin(pi * t)
            pts.append(
                knot
                + X * sign * (0.004 + (0.049 + 0.005 * sign) * loop)
                + Z * (0.013 * sin(tau * t) + 0.0095 * cos(pi * t) + (0.010 + 0.004 * sign) * loop)
                - Y * (0.039 * loop + 0.0015)
            )
        # The two returns enter the knot at different heights. Anchor the
        # loops together. Transfer the loose ribbon along its neutral axis.
        p.tube(pts, lambda t: 0.0055 + 0.0036 * sin(t * pi), "Ribbon", torso(knot), 10, flat=0.26, up=Z)
        path = [
            knot
            + X * (sign * (0.040 * t + 0.007 * sin(t * 5)) - 0.014 * sin(t * 3.4))
            - Z * t * (0.211 + 0.017 * sign)
            - Y * (0.065 * t + 0.038 * sin(t * pi) + 0.004 * sin(t * 8) + 0.008 * t**2)
            for t in linspace(0, 1, 28)
        ]
        p.tube(
            path,
            lambda t: 0.008 + 0.0054 * sin(pi * t * 0.6),
            "Ribbon",
            streamer,
            10,
            flat=0.24,
            up=X,
            centre_weights=True,
        )
    # Folded keeper across the knot.
    p.tube(
        [
            knot + Vector((0.003 * sin(t * pi), -0.014 * cos(t), 0.0145 * sin(t)))
            for t in linspace(-pi, pi, 16)
        ],
        0.0083,
        "Ribbon",
        torso,
        9,
        True,
        0.38,
        up=X,
    )
    return p.mesh()


def boots(rig):
    p = Part("Boots", rig)
    for sign, s in ((-1, "r"), (1, "l")):
        foot = "ik_foot_" + s
        shin = "calf_" + s
        ankle = rig.data.bones["foot_" + s].head_local
        knee = rig.data.bones[shin].head_local

        def leg_w(q):
            return weights(foot, shin, smooth(0.048, 0.118, q[2]))

        def shaft(u, t):
            z = 0.025 + 0.305 * t
            center = ankle.lerp(knee, (z - ankle.z) / (knee.z - ankle.z))
            center.z = z
            # The calf belly sits posterior to the knee/ankle axis. Keep the
            # inside of the rolled leather clear of the exposed lower leg.
            center.y += 0.020 * smooth(0.107, 0.289, z)
            center.x += sign * 0.002 * smooth(0.132, 0.29, z)
            a = u * tau
            r = interp(
                t, [0, 0.084, 0.23, 0.40, 0.68, 0.92, 1], [0.055, 0.051, 0.044, 0.045, 0.058, 0.0655, 0.067]
            )
            ripple = (0.0038 * sin(52 * t + 1.1 * sin(3 * a)) + 0.0014 * cos(75 * t + a)) * exp(
                -(((t - 0.21) / 0.19) ** 2)
            )
            return center + Vector(((r + ripple) * sin(a), -(r + 0.009 + ripple) * cos(a), 0))

        p.panel(shaft, 44, 31, "Boot", leg_w, uv=(0, 0, 1, 1.4))

        def shoe(u, t):
            a = tau * u
            # Rounded toe box with a narrower instep and external welt.
            k = 0.5 + 0.5 * cos(a)
            width = 0.051 + 0.006 * cos(a) - 0.011 * exp(-(((k - 0.37) / 0.18) ** 2))
            length = 0.132
            shrink = 1 - 0.96 * t**3
            f = length * cos(a) * shrink + 0.074 - 0.058 * t**2
            z = -0.001 + t * (0.095 - 0.04 * smooth(0.05, 0.188, f)) - 0.008 * t * cos(a)
            return Vector((ankle.x + sign * 0.15 * f + width * sin(a) * shrink, ankle.y - f, z))

        p.panel(shoe, 48, 17, "Boot", leg_w)

        def sole(u, t):
            q = shoe(u, 0)
            q.z = -0.022 + t * 0.027
            q.x += (q.x - ankle.x) * 0.062 * sin(pi * t)
            q.y += (q.y - ankle.y + 0.07) * 0.035 * sin(pi * t)
            return q

        rows = p.panel(sole, 48, 4, "Sole", foot)
        for row, at, rev in ((rows[0], -0.022, True), (rows[-1], 0.005, False)):
            c = p.vertex((ankle.x + sign * 0.009, ankle.y - 0.069, at), foot)
            for i in range(48):
                p.face((c, row[i], row[(i + 1) % 48]), "Sole", ((0.5, 0.5), (0, 0.1), (1, 0.1)), rev)
        p.tube([sole(i / 48, 0.92) for i in range(48)], 0.0034, "Belt", foot, 6, True)
        for t in (0.87, 0.96):
            p.tube([shaft(i / 44, t) for i in range(44)], 0.007, "Belt", leg_w, 7, True)
        for t in (0.34, 0.825):

            def strap(u, v):
                q = shaft(u, t + (v - 0.5) * 0.058)
                return q + 0.005 * Vector((sin(tau * u), -cos(tau * u), 0))

            p.panel(strap, 44, 4, "Belt", leg_w, uv=(0, 0, 1, 0.12))
            p.buckle(strap(0.104 * sign, 0.50) - Y * 0.002, 0.012, 0.010, 0.002, "Brass", leg_w)
        eyelets = [[], []]
        for j in range(9):
            t = 0.105 + j * 0.082
            for k, u in enumerate([-0.064, 0.064]):
                q = shaft(u, t) - Y * 0.004
                p.ring(q, 0.004, 0.0014, -Y, "Brass", leg_w, 10)
                eyelets[k].append(q)
        for k in (0, 1):
            p.tube([v + X * (k * 2 - 1) * 0.006 for v in eyelets[k]], 0.003, "Belt", leg_w, 5)
            for j in range(8):
                start = eyelets[k][j]
                end = eyelets[1 - k][j + 1]
                p.tube(
                    [
                        start.lerp(end, v) - Y * (0.003 + sin(pi * v) * (0.009 + 0.002 * k))
                        for v in linspace(0, 1, 6)
                    ],
                    0.0024,
                    "Cord",
                    leg_w,
                    6,
                )
        for f in (0.078, 0.136):
            curve = []
            for t in linspace(-1, 1, 19):
                curve.append(
                    Vector(
                        (
                            ankle.x + sign * f * 0.15 + 0.047 * t,
                            ankle.y - f + 0.009 * cos(pi * t),
                            (0.069 if f < 0.1 else 0.042) - 0.026 * t * t,
                        )
                    )
                )
            p.tube(curve, 0.007, "Belt", foot, 7, flat=0.62, up=Y)
    return p.mesh()


def dress(rig):
    return {fn.__name__.capitalize(): fn(rig) for fn in (blouse, bodice, skirt, apron, boots)}


def interp(*a):
    return float(np.interp(*a))


def linspace(*a):
    return np.linspace(*a).tolist()


def arange(*a):
    return np.arange(*a).tolist()
