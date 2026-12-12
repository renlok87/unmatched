"""The cap, split shoulder ruff, removable winter mantle and boot shearling."""

import random
from math import sin, cos, pi
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from grooming import evaluated_guides, lock, strand_material
from surfaces import Mesh, Z, TAU, smooth, lerp, mix
from tailoring import join, thickness, profile

FUR_LOG = {}


def groom(mesh, emitter, name, bind, density, limit, length, direction, spread=0.6):
    """Comb Essentials curves away from the seam before slicing the final cards."""
    temp = emitter.build("EMIT_" + name)
    tree = BVHTree.FromPolygons(emitter.pos, emitter.faces)
    curves = evaluated_guides(temp, name, density, length, 0.003, 0.0021)
    rng = random.Random(1417 + len(curves))
    placed = 0
    for guide in curves[:limit]:
        p = guide[0]
        q, n, face, _ = tree.find_nearest(p)
        axis = direction(p, n)
        if axis is None:
            continue
        flow = axis.normalized()
        lateral = n.cross(flow).normalized()
        # Growth follows one of two neighbouring whorls rather than a
        # fixed comb direction. Guard hairs extend past a shorter warm fleece.
        whorl = sin(p.x * 158 + p.y * 123 + 1.4 * sin(96 * p.z))
        arch = cos(p.y * 172 - p.z * 147)
        lift = rng.uniform(0.125, 0.36) + 0.071 * whorl
        if name in ("CollarFur", "WolfMantleFur"):
            lift += 0.097 + 0.055 * arch
        reach = length * rng.uniform(0.68, 1.18)
        fan = rng.uniform(-0.17, 0.17) + 0.31 * whorl
        tangent = (flow + lateral * fan).normalized()
        root = p - n * 0.0013
        mid = p + reach * (tangent * 0.24 + n * lift + lateral * 0.064 * arch)
        tip = p + reach * (tangent * 0.87 + n * (lift * 0.75) + lateral * (rng.uniform(-0.13, 0.13) + 0.14 * arch))
        ns = (n - flow * 0.23).normalized()
        w = bind(p) if callable(bind) else bind
        lock(
            mesh,
            "Fur",
            [root, mid, mid.lerp(tip, 0.51) + n * 0.0018 - lateral * 0.002 * whorl, tip],
            ns,
            rng.uniform(0.098, 0.241) * length,
            rng.randrange(6),
            guide,
            7,
            0.34,
            spread * 0.56,
            w,
        )
        if placed % 3 == 0:
            # Fine broken guard hairs, with lighter tips and a short reverse curl.
            end = tip + tangent * (0.19 * length) + n * (0.12 * length) + lateral * 0.0031 * arch
            lock(
                mesh,
                "Fur",
                [p - n * 0.00062, mid + n * 0.005, tip + lateral * 0.0035, end],
                ns,
                length * rng.uniform(0.062, 0.142),
                rng.randrange(3, 8),
                guide,
                6,
                0.5,
                0.29,
                w,
            )
        if name == "CapFur" and placed % 2 == 0:
            base = p - n * 0.00075
            mid = p + 0.007 * n + tangent * 0.004
            end = p + 0.011 * n + tangent * 0.015 - lateral * 0.005 * whorl
            lock(mesh, "Fur", [base, mid, end], ns, 0.0067, rng.randrange(4), guide, 5, 0.32, 0.31, w)
        placed += 1
    if placed < 100:
        raise ValueError(name)
    FUR_LOG[name] = {
        "guides": len(curves),
        "cards": placed + (placed + 2) // 3 + ((placed + 1) // 2 if name == "CapFur" else 0),
        "length_m": length,
    }
    return curves


def beaver_cap(arm):
    mesh, brim = Mesh(), Mesh()

    # A gathered tube with a broken peak folding backwards and to the left.
    def crown(u, v):
        a = u * TAU
        x, y, w, d, z = profile(
            [
                (0.0, 0.0, -0.026, 0.106, 0.131, 1.758),
                (0.18, 0.002, -0.025, 0.112, 0.125, 1.805),
                (0.34, 0.005, -0.018, 0.103, 0.111, 1.837),
                (0.53, 0.012, -0.011, 0.093, 0.097, 1.861),
                (0.67, 0.022, 0.002, 0.076, 0.078, 1.884),
                (0.80, 0.038, 0.027, 0.054, 0.052, 1.898),
                (0.88, 0.043, 0.052, 0.042, 0.039, 1.892),
                (0.97, 0.047, 0.091, 0.028, 0.023, 1.857),
                (1.0, 0.050, 0.102, 0.019, 0.015, 1.837),
            ],
            v,
        )
        tension = sin(7 * a + 6 * v) * 0.0032 + sin(11 * a + 5 * v) * 0.0023 + 0.0023 * sin(35 * v + 5 * sin(a))
        fold = sin(a * 5 + 4 * v) * 0.006 + sin(a * 2 + 2 * v) * 0.004
        return Vector((x + (w + tension) * sin(a), y - (d + tension) * cos(a), z + fold + 0.009 * cos(a) * (1 - v)))

    top = mesh.grid(66, 32, crown, "Felt", "head", True)
    mesh.cap(top[-1], "Felt")
    for band in [0.318, 0.372]:
        mesh.tube(
            [crown(i / 64, band) for i in range(64)], 0.002, "Cognac" if band < 0.36 else "Seam", "head", 6, True
        )
    for x in [0, 0.25, 0.5, 0.75]:
        mesh.tube([crown(x, 0.34 + 0.64 * i / 24) for i in range(25)], 0.0014, "CoatShadow", "head", 5)

    def trim(u, v):
        a = u * TAU
        z = 1.765 + 0.022 * cos(a) + 0.0043 * sin(3 * a + 0.53)
        r = 0.0168 * cos(TAU * v) + 0.0022 * sin(a * 13 + TAU * v) + 0.0018 * sin(27 * a)
        return Vector(((0.114 + r) * sin(a), -0.026 - (0.135 + r) * cos(a), z + 0.030 * sin(TAU * v)))

    for part in [mesh, brim]:
        part.grid(80, 14, trim, "Pelt", "head", True, wrap_v=True, uv=lambda u, v: (u * 2.0, v * 0.42))

    def flow(p, n):
        radial = Vector((p.x, p.y + 0.026, 0)).normalized()
        if n.dot(radial) < -0.36:
            return None
        lower = smooth(1.765, 1.72, p.z)
        return (
            -Z * (0.83 - 0.56 * lower) + radial * 0.54 + Z.cross(radial) * (0.29 + 0.57 * sin(70 * p.x + 46 * p.y))
        )

    cap_guides = groom(mesh, brim, "CapFur", "head", 36800, 3400, 0.030, flow, 0.57)
    # Guard hairs turn over the bottom of the lining so no hard horizontal
    # stamp is left on the forehead when viewed from below the brim.
    rng = random.Random(876)
    for i in range(384):
        theta = lerp(-1.27, 1.27, (i + rng.random()) / 384)
        ray = Vector((sin(theta), -cos(theta), 0))
        root = trim(theta / TAU, rng.uniform(0.76, 0.92))
        drift = Z.cross(ray) * (0.008 * sin(17 * theta) + rng.uniform(-0.002, 0.002))
        tip = root + ray * 0.004 - Z * rng.uniform(0.008, 0.019) + drift
        lock(
            mesh,
            "Fur",
            [root, root + ray * 0.008 - Z * 0.003, tip],
            ray,
            rng.uniform(0.004, 0.008),
            rng.randrange(5),
            rng.choice(cap_guides),
            5,
            0.25,
            0.27,
        )
    FUR_LOG["CapFur"]["cards"] += 384
    return mesh.build("SK_Huntsman_Cap", arm, materials={"Fur": strand_material("Fur")})


def ruff(arm, winter=False):
    mesh, emit = Mesh(), Mesh()

    def bind(p, *_):
        return mix("spine_03", "neck_01", smooth(1.54, 1.632, p.z) * 0.31)

    def shape(u, v):
        gap = 0.455 if winter else 0.485
        theta = lerp(gap, TAU - gap, u)
        a = theta + 0.048 * sin(theta * 3) * (1 - v)
        c = cos(a)
        front = smooth(-0.04, 0.94, c)
        # Give the mantle a folded cross-section, a ruffled jaw edge
        # and a convex shoulder roll with its own natural ridgelines.
        ridge = (
            0.028 * sin(pi * v)
            + 0.006 * sin(6 * pi * v + 0.8 * sin(12 * theta))
            + 0.0065 * sin(10 * theta + 4 * v)
            + 0.0045 * sin(21 * theta - 5 * v)
        )
        scallop = 0.45 * sin(9 * a + 0.5) + 0.33 * sin(16 * a + 2.1) + 0.23 * sin(23 * a + 1.4)
        ridge += 0.016 * scallop * smooth(0.66, 1.0, v)
        spread = 0.183 if winter else 0.177
        # Back is broad and low. The two lapels fall outside the striped scarf.
        w = 0.114 + spread * v + ridge
        depth = 0.135 + 0.091 * v + ridge
        z = 1.617 - 0.137 * v**1.56 + 0.042 * sin(pi * v) + 0.008 * sin(10 * a + v * 4)
        z += 0.019 * scallop * smooth(0.68, 1.0, v)
        z -= front * (0.048 + 0.105 * v**1.35)
        if winter:
            # A single cut from the nape to the broken tail. Winter swaps
            # the entire ruff, so there is no second horizontal cut across the back.
            rear = smooth(0.12, 0.97, -c)
            length = 0.052 + 0.156 * rear**1.6 + 0.045 * front
            z -= length * v**1.58 + 0.042 * (1.0 - front) * sin(pi * 0.86 * v) ** 3
            z += 0.030 * scallop * v**2
            w += 0.048 * v + 0.017 * sin(5 * a + 1.1) * v
            depth += 0.045 * v + 0.019 * sin(pi * v)
            w -= 0.022 * rear * v * v
        else:
            z -= 0.036 * smooth(0.0, 0.98, -c) * v**2
            depth += 0.021 * v
        x = (w + 0.018 * sin(pi * v)) * sin(a)
        y = 0.008 - depth * c
        y -= front * (0.065 - 0.016 * (1 - v) + 0.028 * v)
        if c < 0:
            y += 0.017 * (-c)
        return Vector((x, y, z))

    for m in [mesh, emit]:
        m.grid(90, 22, shape, "Pelt", bind, False, True, uv=lambda u, v: (u * 3.0, v * 0.70))

    def flow(p, n):
        ray = Vector((p.x, p.y - 0.016, 0)).normalized()
        return ray * 0.65 - Z * 1.04 + Z.cross(ray) * (0.24 * sin(p.x * 62) + 0.12 * sin(113 * p.y + 15 * p.z))

    label = "WolfMantle" if winter else "Collar"
    # The dense undercoat has an actual double edge only on the garment core.
    support = mesh.build(label + "Support")
    thickness(support, 0.015, -1.0)
    for v in support.data.vertices:
        for k, w in bind(v.co).items():
            g = support.vertex_groups.get(k) or support.vertex_groups.new(name=k)
            g.add([v.index], w, "REPLACE")
    layers = Mesh()
    curves = groom(
        layers,
        emit,
        label + "Fur",
        bind,
        25500,
        4120 if not winter else 5550,
        0.067 if winter else 0.055,
        flow,
        0.60,
    )
    # Fold the fur around the two cut edges of the lining. Roots sit on the
    # same section as the main pelt and inherit its exact spine/neck weights.
    rng = random.Random(852)
    for sign in (-1, 1):
        for i in range(208):
            v = rng.uniform(0.01, 0.987)
            u = rng.uniform(0, 0.0095)
            root = shape(u if sign > 0 else 1 - u, v)
            offset = Vector((-sign * rng.uniform(0.004, 0.012), -0.009, 0.004))
            finish = root + Vector((-sign * rng.uniform(0.002, 0.015), 0.001, -0.022))
            lock(
                layers,
                "Fur",
                [root, root + offset, root + 1.37 * offset - Z * 0.012, finish],
                Vector((-sign * 0.4, -1.0, 0.3)).normalized(),
                rng.uniform(0.003, 0.0095),
                rng.randrange(4),
                rng.choice(curves),
                5,
                0.30,
                0.35,
                bind(root),
            )
    # Soft guard layer across the break at the lapels. Alternate small
    # inward and outward curls to hide the folded edge of the skin underneath.
    neckline = 0
    for sign in (-1, 1):
        edge = 47 if winter else 41
        for i in range(edge):
            u = 0.002 + 0.264 * (i / edge) ** 1.37
            flow = sin(97 * u + 0.73 * sign)
            v0 = 0.024 + 0.23 * (0.5 + 0.5 * cos(81 * u + sign))
            for j in range(12):
                a = u + rng.uniform(0.0, 0.0066)
                v = v0 + rng.uniform(-0.021, 0.089)
                root = shape(a if sign > 0 else 1.0 - a, v)
                radial = Vector((root.x, root.y - 0.021, 0)).normalized()
                cross = Z.cross(radial) * sign
                flow_v = (shape(a if sign > 0 else 1.0 - a, v + 0.05) - root).normalized()
                out = (radial * 0.58 + Z * 0.84).normalized()
                leading = 1.0 - smooth(0.005, 0.085, a)
                span = 0.021 + 0.009 * flow + 0.015 * rng.random()
                bend = cross * (flow * 0.011 - 0.008 * leading + 0.003 * sin(5 * j))
                mid = root + out * (span * 0.73) + bend * 0.54 + flow_v * 0.008
                curl = root + radial * (span + 0.009) + Z * 0.014 + bend
                tip = curl - Z * rng.uniform(0.011, 0.036) + radial * 0.006 - cross * (0.50 * bend.dot(cross))
                spec = 0.54 + 0.15 * flow + rng.uniform(-0.25, 0.17)
                lock(
                    layers,
                    "Fur",
                    [root - out * 0.0007, mid, curl, tip],
                    radial + Z * 0.39,
                    rng.uniform(0.0023, 0.0066),
                    rng.randrange(2, 7),
                    rng.choice(curves),
                    8,
                    0.26,
                    0.39,
                    bind(root),
                    pigment=spec,
                )
                neckline += 1
    # Broad overlapping tufts grow over the short undercoat. Each neighbouring
    # row starts under the crest of the previous one. Dark valleys change
    # direction at the nape, while guard fibres break the outer edge.
    layered = 0
    for row, count in enumerate((27, 32, 38, 44)):
        for tuft in range(count):
            u = (tuft + 0.5 + rng.uniform(-0.27, 0.27)) / count
            v = 0.023 + row * 0.222 + rng.uniform(-0.02, 0.046)
            base = shape(u, v)
            radial = Vector((base.x, base.y - 0.004, 0)).normalized()
            lateral = Z.cross(radial).normalized()
            turn = sin(u * 47.0 + row * 3.1) + 0.38 * sin(17.0 * u + 0.7)
            tone = rng.uniform(0.30, 0.61)
            wave = rng.uniform(-1.0, 1.0)
            reach = rng.uniform(0.15, 0.236) + (0.029 if winter else 0.0)
            for j in range(13):
                band = (j + rng.random()) / 13.0 - 0.5
                a = max(0.0001, min(0.9999, u + band * 0.90 / count))
                b = max(0.001, v + 0.015 * band)
                end = min(0.999, b + reach + 0.044 * band)
                jog = 0.011 * turn

                def tuft_center(t):
                    angle = max(0.0001, min(0.9999, a + jog * t + 0.004 * wave * sin(pi * t)))
                    return shape(angle, lerp(b, end, t))

                root = tuft_center(0.0)
                forward = (tuft_center(0.8) - root).normalized()
                crest = (radial + (0.28 - 0.16 * v) * Z).normalized()
                depth = (0.021 + 0.010 * cos(4 * band) + 0.003 * wave + 0.003 * rng.random()) * (
                    0.41 + 0.59 * smooth(0.10, 0.43, v)
                )
                rise = tuft_center(0.24) + crest * depth * 0.87
                roll = tuft_center(0.54) + crest * (depth + 0.003) + lateral * 0.005 * wave
                mid = tuft_center(0.84) + crest * depth * 0.86 + lateral * 0.005 * turn
                point = tuft_center(1.0) + radial * 0.026 + forward * 0.012 - Z * (0.020 + 0.011 * wave)
                point += lateral * (0.016 * turn - 0.012 * band) + Z * rng.uniform(-0.012, 0.008)
                val = max(0.06, min(0.97, tone + 0.324 * cos(band * 5.67) + rng.uniform(-0.059, 0.082)))
                lock(
                    layers,
                    "Fur",
                    [root, rise, roll, mid, point],
                    crest,
                    rng.uniform(0.0063, 0.0121) if j < 10 else 0.0042,
                    rng.randrange(2, 6),
                    rng.choice(curves),
                    9,
                    0.19,
                    0.42,
                    bind(root),
                    pigment=val,
                )
                layered += 1
    fringe = 630 if winter else 425
    for k in range(fringe):
        u = (k + rng.random()) / fringe
        v = rng.uniform(0.778, 0.985)
        root = shape(u, v)
        radial = Vector((root.x, root.y - 0.01, 0.0)).normalized()
        fan = Z.cross(radial)
        a = TAU * u
        direction = (shape(u, 1.0) - shape(u, 0.82)).normalized()
        length = rng.uniform(0.044, 0.087) if winter else rng.uniform(0.029, 0.055)
        mid = root + direction * 0.019 + radial * 0.012 + fan * 0.005 * sin(a * 27)
        end = root + Z * (-length) + radial * 0.034 + fan * 0.015 * sin(a * 21)
        lock(
            layers,
            "Fur",
            [root, mid, mid.lerp(end, 0.47) + radial * 0.009, end],
            radial,
            rng.uniform(0.005, 0.014),
            rng.randrange(1, 7),
            rng.choice(curves),
            7,
            0.41,
            0.43,
            bind(root),
        )
    FUR_LOG[label + "Fur"]["cards"] += 416 + fringe + neckline + layered
    outer = layers.build("SK_Huntsman_" + label, arm, materials={"Fur": strand_material("Fur")})
    return join([support], outer)


def shearling(mesh, side, centre, radius, bone):
    emitter = Mesh()

    def surface(u, v):
        a = TAU * u
        curve = TAU * v
        r = radius + 0.0115 * cos(curve) + 0.0024 * sin(11 * a + 0.30 * cos(curve))
        return centre + Vector((r * sin(a), -r * cos(a), 0.029 * sin(curve) + 0.007 * sin(3 * a) - 0.006 * cos(a)))

    for m in (mesh, emitter):
        m.grid(44, 12, surface, "Pelt", bone, True, wrap_v=True, uv=lambda u, v: (1.5 * u, v * 0.52))

    def flow(p, n):
        radial = p - centre
        radial.z = 0
        radial.normalize()
        if n.dot(radial) < -0.15:
            return None
        return -Z + 0.38 * radial + 0.18 * Z.cross(radial)

    groom(mesh, emitter, "BootFur" + side, bone, 31800, 2060, 0.031, flow)
