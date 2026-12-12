"""Two independent lasts, bindings and laces. The contact convention is Z = 0 before deck lift."""

import math
import numpy as np
from mathutils import Vector
from studio import UP, SIDES, ease, preview_material, uv2
from needlework import Shell, TAU
from wardrobe import J

V = Vector
sin, cos = math.sin, math.cos


def footwear(arm, classic):
    name = "Sneakers" if classic else "Slippers"
    geo = Shell()
    materials = [("Calfskin", "shoe"), ("Rubber", "#19181B"), ("Foxing", "#D6CFBF")]
    if classic:
        materials += [("Insert", "suit"), ("Laces", "#292728"), ("Grommet", "#736F68")]
    else:
        materials += [("Sock", "cotton"), ("Edging", "#363337")]
    for label, color in materials:
        preview_material(label, color=color, roughness=0.48 if label == "Calfskin" else 0.73)
    for s, sign in SIDES:
        bone = "foot_" + s
        ankle = J[bone]
        fwd = J["ball_" + s] - ankle
        fwd.z = 0
        fwd.normalize()
        across = UP.cross(fwd)
        origin = V((ankle.x, ankle.y, 0))

        def row(p):
            # The toe cap and ball stay planted as the heel rolls up. Keep the
            # flat support patch on the same bone for both lasts.
            toe = ease(0.071, 0.132, (p - origin).dot(fwd))
            return {bone: 1.0 - toe, "ball_" + s: toe}

        def lining(p):
            h = ease(0.128, 0.249, p.z)
            return {bone: 1 - h, "calf_" + s: h}

        def local(a, b, z):
            return origin + fwd * float(a) + across * float(b) + UP * float(z)

        def outline(angle):
            t = cos(angle)
            a = 0.071 + 0.143 * t
            width = (0.048 + 0.009 * t - 0.005 * math.cos(5 * t)) * math.copysign(
                abs(sin(angle)) ** 0.58, sin(angle)
            )
            width += 0.005 * sign * math.sin((t + 0.3) * 2.4)
            return a, width

        count = 80
        angles = np.arange(count) * TAU / count
        sole_h = 0.023 if classic else 0.013
        rings = []
        for z, scale in [
            (0, 0.95),
            (0.001, 0.99),
            (0.003, 1),
            (0.62 * sole_h, 1.006),
            (0.73 * sole_h, 1.006),
            (0.80 * sole_h, 1.005),
            (0.94 * sole_h, 1.003),
            (sole_h, 0.979),
        ]:
            ring = []
            for a in angles:
                u, v = outline(a)
                toe = max(0, (u - 0.149) / 0.066) ** 2 * 0.009
                arch = 0.003 * (1 - z / sole_h) * math.exp(-(((u - 0.059) / 0.032) ** 2))
                ring.append(local(0.071 + (u - 0.071) * scale, v * scale, z + toe + arch))
            rings.append(ring)
        # Keep the toe spring and arch, with genuine flat contact pads.
        for k, p in enumerate(rings[0]):
            u, _ = outline(angles[k])
            if u < 0.0 or 0.096 < u < 0.15:
                p.z = 0
        geo.loft(rings, lambda j, k: 2 if j in (3, 4) else 1, row)
        geo.cord(rings[-1], 0.0016, 1, row, closed=True)

        def upper(a, t, lift=0):
            u, v = outline(a)
            u0, v0 = (u - 0.071) * 0.956 + 0.071, v * 0.956
            u1, v1 = 0.003 + (0.054 if classic else 0.061) * cos(a), 0.043 * sin(a)
            z0 = sole_h - 0.003 + 0.009 * max(0, (u - 0.149) / 0.066) ** 2
            z1 = (0.109 if classic else 0.078) - 0.009 * abs(sin(a)) + 0.007 * cos(a)
            progress = t**1.75
            s = u0 + (u1 - u0) * progress
            b = v0 + (v1 - v0) * progress
            height = math.sin(t * math.pi * 0.5)
            z = z0 + (z1 - z0) * height
            z -= max(cos(a), 0) ** 1.8 * math.sin(pi * t) * (0.024 if classic else 0.013)
            bulge = 0.0025 * math.sin(math.pi * t) + 0.00065 * math.sin(5 * math.pi * t) * abs(sin(a))
            return local(s + (bulge + lift) * cos(a), b + (bulge + lift) * sin(a), z + lift * t)

        pi = math.pi
        upper_rings = [[upper(a, t) for a in angles] for t in np.linspace(0, 1, 19)]
        geo.loft(upper_rings, 0, row, caps=False)
        geo.cord(upper_rings[-1], 0.0037 if classic else 0.0024, 0 if classic else 4, row, closed=True)
        geo.cord([upper(a, 0.21, 0.001) for a in angles], 0.0011, 1 if classic else 4, row, closed=True)
        if classic:
            # The turned-in black collar closes the shoe inside the elastic cuff.
            # Its upper rings follow the same transition to the shin as the jersey.
            collar = [upper_rings[-1]]
            for z, rx, ry in [(0.117, 0.034, 0.038), (0.131, 0.028, 0.032), (0.166, 0.024, 0.028)]:
                collar.append([local(ry * cos(a), rx * sin(a), z) for a in angles])
            geo.loft(collar, 0, lining, caps=False)
            for d in (-1, 1):
                for shift in (0, 0.195):
                    straps = []
                    for t in np.linspace(0.032, 0.884, 15):
                        mid = d * (1.11 + 0.52 * t + shift)
                        straps.append(
                            [
                                upper(mid - 0.074, t, 0.0015),
                                upper(mid + 0.074, t, 0.0015),
                                upper(mid + 0.074, t, 0.0027),
                                upper(mid - 0.074, t, 0.0027),
                            ]
                        )
                    geo.loft(straps, 3, row)
                    geo.cord([r[2] for r in straps], 0.00065, 3, row)
                heel = [upper(d * (2.27 + 0.19 * t), t, 0.0019) for t in np.linspace(0.08, 0.99, 18)]
                geo.cord(heel, 0.002, 0, row)
            for t in (0.506, 0.529):
                geo.cord([upper(a, t, 0.0008) for a in np.linspace(-0.96, 0.96, 34)], 0.00108, 4, row)
            # Separate toe-cap topstitch and interrupted welt stitches. Follow
            # the actual curved hide rather than the outline on the deck.
            for a in np.linspace(-0.956, 0.924, 29):
                line = [upper(a + d, 0.485, 0.00111) for d in (0, 0.021, 0.046)]
                geo.cord(line, 0.00048, 4, row, 5)
            for a in np.arange(116) * TAU / 116:
                line = [upper(a + d, 0.071, 0.00176) for d in (0, 0.019, 0.036)]
                geo.cord(line, 0.00046, 4, row, 5)
            # Tongue, eye stays, metal grommets and six overlapping crosses.
            pairs = []
            for j in range(7):
                t = 0.55 + j * 0.069
                pair = []
                for side in (-1, 1):
                    pt = upper(side * (0.41 + 0.04 * t), t, 0.0024)
                    pair.append(pt)
                    ring = [
                        pt + across * (0.0041 * sin(a)) + (fwd - UP * 0.3) * (0.0041 * cos(a))
                        for a in np.arange(12) * TAU / 12
                    ]
                    geo.cord(ring, 0.00115, 5, row, 5, True)
                pairs.append(pair)
            for side in (0, 1):
                geo.cord([pair[side] - UP * 0.001 for pair in pairs], 0.0041, 0, row)
                d = -1 if side == 0 else 1
                seam = [upper(d * (0.58 + 0.02 * t), t, 0.0018) for t in np.linspace(0.52, 0.963, 22)]
                geo.cord(seam, 0.00093, 4, row)
            for j, (near, far) in enumerate(zip(pairs, pairs[1:])):
                for d in (0, 1):
                    a, b = near[d], far[1 - d]
                    line = [
                        a.lerp(b, t) + UP * (0.002 + (0.0056 + 0.003 * d) * sin(pi * t))
                        for t in np.linspace(0, 1, 8)
                    ]
                    geo.cord(line, 0.00185, 4, row)
            geo.button(local(0.031, 0, 0.092), (0.029, 0.037, 0.016), 0, row, 20)
            knot = (pairs[-2][0] + pairs[-2][1]) * 0.5 + UP * 0.0102
            geo.button(knot, (0.006, 0.0074, 0.0047), 4, row)
            for d in (-1, 1):
                line = []
                for t in np.linspace(0, 1, 25):
                    loop = across * (d * 0.031 * sin(pi * t)) + fwd * (0.009 * sin(TAU * t) + 0.007 * t)
                    line.append(knot + loop + UP * (0.005 * sin(TAU * t) - 0.004 * t))
                geo.cord(line, 0.00192, 4, row)
                loose = [
                    knot
                    + fwd * (0.028 * t)
                    + across * (0.018 * d * t)
                    + UP * (0.003 * sin(2 * pi * t) - 0.018 * t**2)
                    for t in np.linspace(0, 1, 12)
                ]
                geo.cord(loose, 0.00168, 4, row)
        else:
            # Ribbed cotton socks reduce in radius towards the ankle, then expand over the vamp.
            rings = []
            for z, rx, ry, shift in (
                (0.042, 0.030, 0.046, 0.011),
                (0.062, 0.031, 0.046, 0.008),
                (0.082, 0.033, 0.046, 0.007),
                (0.101, 0.032, 0.038, 0),
                (0.119, 0.028, 0.032, 0),
                (0.143, 0.026, 0.031, 0),
                (0.170, 0.024, 0.030, 0),
            ):
                rings.append([local(shift + ry * cos(a), rx * sin(a), z) for a in angles])

            geo.loft(rings, 3, lining)
            for ring in rings[3:5]:
                geo.cord(ring, 0.0014, 3, lining, closed=True)
    return geo.finish("SK_BruceLee_" + name, [k for k, _ in materials], arm)


def pedestal():
    s = Shell()
    # A recessed joint separates the two sawn slate tiers. Internal caps do not coincide.
    for start, end, radius in ((0, 0.102, 0.555), (0.105, 0.21, 0.539)):
        profile = [
            (start, radius - 0.014),
            (start + 0.003, radius - 0.006),
            (start + 0.009, radius),
            (end - 0.008, radius),
            (end - 0.002, radius - 0.004),
            (end, radius - 0.012),
        ]
        rings = [[V((r * cos(a), r * sin(a), z)) for a in np.arange(80) * TAU / 80] for z, r in profile]
        s.loft(rings, lambda i, j: 1 if i == 4 else 0, None, repeat=4)
    s.loft(
        [[V((0.527 * cos(a), 0.527 * sin(a), z)) for a in np.arange(72) * TAU / 72] for z in (0.101, 0.106)],
        2,
        None,
    )
    names = ["StoneEdge", "StoneDeck", "SlateInset"]
    for k, c in zip(names, ["slate", "#514D4A", "#19191C"]):
        preview_material(k, color=c)
    obj = s.finish("SM_BruceLee_Pedestal", names)
    layer = obj.data.uv_layers[0]
    for f in obj.data.polygons:
        if abs(f.normal.z) > 0.9:
            for idx in f.loop_indices:
                p = obj.data.vertices[obj.data.loops[idx].vertex_index].co
                layer.data[idx].uv = (p.x + 0.5, p.y + 0.5)
        else:
            for idx in f.loop_indices:
                q = layer.data[idx]
                q.uv.y *= 0.16
    uv2(obj)
    return obj
