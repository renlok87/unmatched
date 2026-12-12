"""Tall boots made from a last and calf sections. The bracer shells use native
forearm vertices and four-influence weights, with plane-cut cuffs.
"""

from math import sin, cos, pi, exp, atan2
import bpy
import bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from surfaces import Mesh, X, Y, Z, TAU, smooth, mix, lerp, material
from tailoring import ring, ell, profile, stitch, join, thickness, spline
from pelts import shearling
from grooming import strand_material


def boots(arm, bones):
    m = Mesh()
    for tag, side in [("l", 1), ("r", -1)]:
        foot, calf = "foot_" + tag, "calf_" + tag
        p = bones[foot].copy()
        p.z = 0
        right = Vector((0.986, side * 0.166, 0)).normalized()
        back = Z.cross(right)

        def fit(co, *args):
            # Spread the bend across the welt and vamp. The entire toe box
            # ahead of the metatarsals stays level when the heel lifts.
            ball = "ball_" + tag
            forward = (bones[ball] - bones[foot]).copy()
            forward.z = 0
            forward.normalize()
            toe = (co - bones[ball]).dot(forward)
            forefoot = mix(foot, ball, smooth(-0.064, -0.001, toe))
            return mix(forefoot, calf, smooth(0.082, 0.237, co.z))

        # An elliptical last with a full toe, a pinched arch and an asymmetric heel.
        rows = [
            (0.0, 0.070, 0.252, 0.075),
            (0.004, 0.073, 0.254, 0.077),
            (0.016, 0.073, 0.254, 0.077),
            (0.019, 0.071, 0.253, 0.075),
            (0.024, 0.074, 0.254, 0.078),
            (0.028, 0.071, 0.251, 0.075),
            (0.033, 0.068, 0.249, 0.073),
            (0.039, 0.068, 0.247, 0.073),
            (0.049, 0.067, 0.240, 0.072),
            (0.063, 0.065, 0.217, 0.07),
            (0.075, 0.064, 0.174, 0.068),
            (0.083, 0.061, 0.139, 0.067),
            (0.099, 0.062, 0.108, 0.062),
            (0.114, 0.060, 0.089, 0.063),
            (0.129, 0.058, 0.081, 0.060),
            (0.146, 0.064, 0.084, 0.066),
            (0.161, 0.059, 0.071, 0.062),
            (0.178, 0.065, 0.070, 0.066),
            (0.194, 0.061, 0.065, 0.064),
            (0.216, 0.064, 0.065, 0.067),
            (0.245, 0.068, 0.069, 0.072),
            (0.28, 0.073, 0.075, 0.078),
            (0.32, 0.079, 0.08, 0.083),
            (0.36, 0.084, 0.084, 0.089),
            (0.404, 0.086, 0.09, 0.094),
        ]

        def base(a, z, offset=0.0):
            w, toe, heel = profile(rows, z)
            c = cos(a)
            s = sin(a)
            e = lerp(0.705, 1.0, smooth(0.04, 0.175, z))
            dx = (1 if s >= 0 else -1) * abs(s) ** e
            dy = (1 if c >= 0 else -1) * abs(c) ** e
            ankle = smooth(0.074, 0.146, z) * (1 - smooth(0.205, 0.279, z))
            gather = ankle * (0.0032 * sin(154 * z + 3.4 * sin(a)) + 0.0028 * sin(80 * z + 6 * a))
            x = dx * (w + offset + gather)
            y = (heel - toe) * 0.5 - dy * ((heel + toe) * 0.5 + offset + gather)
            waist = exp(-(((y + 0.054) / 0.065) ** 2)) * (1 - smooth(0.054, 0.145, z))
            x *= 1.0 - 0.15 * waist
            x += side * (0.004 * dy - smooth(0.12, 0.345, z) * 0.009)
            return p + right * x + back * y + Z * z

        g = m.grid(
            48,
            len(rows) - 1,
            lambda u, v: base(TAU * u, rows[round(v * (len(rows) - 1))][0]),
            lambda i, j: "Sole" if j <= 2 else "Cognac" if j <= 5 else "Boot",
            fit,
            True,
            uv=lambda u, v: (u, v),
        )
        # A strip of tread panels follows the sole flex line. A single
        # triangle fan would bridge the roll and cut through the leather.
        for i in range(24):
            ids = tuple(dict.fromkeys(g[0][k % 48] for k in (i, -i, -i - 1, i + 1)))
            coords = [((m.pos[k] - p).dot(right) * 5 + 0.5, 0.72 + (m.pos[k] - p).dot(back) * 2.5) for k in ids]
            m.face(ids, "Sole", coords, soft=False)
        m.cap(g[-1], "Boot")
        for z, mat, r in [
            (0.018, "Sole", 0.0025),
            (0.026, "Leather", 0.0021),
            (0.139, "DarkHide", 0.004),
            (0.329, "Cognac", 0.003),
            (0.36, "DarkHide", 0.005),
        ]:
            m.tube([base(TAU * i / 48, z, 0.001) for i in range(48)], r, mat, fit, 6, True)
        stitch(m, lambda u: base(TAU * u, 0.031, 0.002), 64, fit, 0.001, "Seam")
        # Reinforce the pull-on cuff and the flex line around the ankle.
        for z0, height in ((0.321, 0.022), (0.123, 0.020)):

            def strap(u, v):
                a = u * TAU
                z = z0 + height * v + 0.006 * sin(a + 0.79) + 0.002 * sin(3 * a) - 0.003 * cos(a * 2)
                return base(a, z, 0.008 + 0.002 * sin(pi * v))

            m.grid(48, 4, strap, "Leather", fit, True, uv=lambda u, v: (u, v * 0.095))
            for t in (0.02, 0.98):
                m.tube([strap(i / 48, t) for i in range(48)], 0.00175, "DarkHide", fit, 5, True)
            stitch(m, lambda u: strap(u, 0.22), 43, fit, 0.00097, "Cognac")
            for j in (0.126, 0.87):
                ell(m, strap(j, 0.54), (0.0038, 0.0038, 0.0038), "Bronze", fit, X, Z, 8, 5)
        # Toe cap seam rises over the last. Heel counter runs to the split shaft.
        m.tube(
            [base((i / 30 - 0.5) * 2.12, 0.045 + 0.029 * sin(pi * i / 30), 0.002) for i in range(31)],
            0.0022,
            "Cognac",
            fit,
            6,
        )
        m.grid(9, 20, lambda u, v: base(pi + (u - 0.5) * 0.42, 0.037 + v * 0.335, 0.0035), "DarkHide", fit)
        for edge in [-1, 1]:
            angle = pi + edge * 0.18
            stitch(m, lambda v: base(angle, 0.046 + v * 0.279, 0.005), 31, fit, 0.00094)
        # Separate overlapping tongue, seven pairs of metal grommets and crossed leather thongs.
        m.grid(16, 28, lambda u, v: base((u - 0.5) * 0.76, 0.073 + v * 0.265, 0.005), "Leather", fit)
        for edge in [-1, 1]:
            m.tube([base(edge * 0.397, 0.072 + i * 0.263 / 31, 0.006) for i in range(32)], 0.0026, "Cognac", fit, 6)

        def tie(edge, j):
            return base(
                edge * (0.325 + 0.016 * sin(j * 4)),
                (0.075, 0.086, 0.103, 0.129, 0.162, 0.199, 0.237, 0.273, 0.309, 0.333)[j],
                0.006,
            )

        for j in range(10):
            for edge in [-1, 1]:
                q = tie(edge, j)
                n = (-back + right * edge * 0.31 + Z * (0.98 if j < 3 else 0.11)).normalized()
                ring(m, q, n, 0.0047, 0.00155, "Bronze", fit, 10, 5)
                if j < 9:
                    r = tie(-edge, j + 1)
                    # Keep the crosses proud of the shaft and the sculpted folds.
                    a = (q + r) * 0.5 - back * (0.012 + 0.002 * edge) + Z * (0.007 if j < 3 else 0.0)
                    m.tube(spline([q + n * 0.002, a, r - back * 0.002], 7), 0.00215, "Seam", fit, 6)
        # Pressed strap and twin studs at the top.
        m.grid(
            44,
            4,
            lambda u, v: base(TAU * u, 0.327 + 0.032 * v, 0.005),
            "Leather",
            fit,
            True,
            uv=lambda u, v: (u * 2, v * 0.22),
        )
        for a in (side * 0.82, side * 1.18):
            ell(m, base(a, 0.346, 0.007), (0.006, 0.006, 0.004), "Gold", calf, right * cos(a) + back * sin(a), Z)
        centre = p + Z * 0.396 - X * side * 0.008
        shearling(m, tag, centre, 0.099, calf)
    return m.build("SK_Huntsman_Boots", arm, materials={"Fur": strand_material("Fur")})


def bracers(body, arm, bones):
    shells = []
    lace = Mesh()
    for tag, side in [("l", 1), ("r", -1)]:
        edge = "lowerarm_" + tag
        a = bones[edge]
        b = bones["hand_" + tag]
        along = (b - a).normalized()
        fore = b - a
        # Retain extra rings past both ends of the desired area before the bisections.
        sk = body.copy()
        sk.data = body.data.copy()
        sk.modifiers.clear()
        bpy.context.scene.collection.objects.link(sk)
        bm = bmesh.new()
        bm.from_mesh(sk.data)

        def keep(p):
            s = (p - a).dot(along)
            radial = (p - a - along * s).length
            return radial < 0.14 and 0.03 < s < fore.length + 0.06 and p.x * side > 0.30

        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not keep(v.co)], context="VERTS")
        for t, n in ((0.354, -along), (0.986, along)):
            bmesh.ops.bisect_plane(
                bm,
                geom=list(bm.verts) + list(bm.edges) + list(bm.faces),
                plane_co=a + fore * t,
                plane_no=n,
                clear_outer=True,
                dist=0.000001,
            )
        bm.normal_update()
        for v in bm.verts:
            radial = v.co - a
            radial -= along * radial.dot(along)
            v.co += v.normal * 0.0048 + radial.normalized() * 0.0026
        # Cylindrical rest-space UVs, with a split opposite the lacing.
        out = X * side * 0.85 - Y + 0.28 * Z
        out = (out - along * out.dot(along)).normalized()
        lat = along.cross(out)
        uv = bm.loops.layers.uv.active
        for f in bm.faces:
            f.material_index = 0
            pairs = []
            for l in f.loops:
                q = l.vert.co - a
                pairs.append((0.5 + atan2(q.dot(lat), q.dot(out)) / TAU, q.dot(along) / fore.length))
            seam = max(t for t, z in pairs) - min(t for t, z in pairs) > 0.5
            for loop, (u, v) in zip(f.loops, pairs):
                loop[uv].uv = (u + int(seam and u < 0.5), v)
        bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
        tree = BVHTree.FromBMesh(bm)
        bm.to_mesh(sk.data)
        bm.free()
        sk.data.materials.clear()
        sk.data.materials.append(material("Leather"))
        thickness(sk, 0.0025, -1.0)

        def surf(t, ang, pad=0.0):
            centre = a + t * fore
            direction = out * cos(ang) + lat * sin(ang)
            q, n, _, dist = tree.ray_cast(centre + direction * 0.13, -direction, 0.16)
            if q is None:
                raise RuntimeError(f"Forearm misses {tag} {t} {ang}")
            return q + direction * pad

        for centre in (0.403, 0.911):
            lace.grid(
                38,
                6,
                lambda u, v: surf(centre + 0.072 * (v - 0.5), u * TAU, 0.0028),
                "DarkHide",
                edge,
                True,
                uv=lambda u, v: (u, v * 0.2),
            )
            for dz in (-0.036, 0.036):
                lace.tube(
                    [surf(centre + dz, i * TAU / 42, 0.0031) for i in range(42)], 0.00195, "Cognac", edge, 6, True
                )
            for ang in (0.75, 1.21, -0.78):
                ell(lace, surf(centre, ang, 0.005), (0.004, 0.004, 0.004), "Gold", edge)
        for e in (-1, 1):
            lace.tube([surf(0.39 + i / 32 * 0.559, e * 0.348, 0.003) for i in range(33)], 0.002, "Cognac", edge, 6)
        for j in range(6):
            t = 0.452 + 0.083 * j
            for e in (-1, 1):
                p = surf(t, e * 0.272, 0.003)
                ring(lace, p, out * cos(0.272) + lat * e * sin(0.272), 0.0044, 0.0013, "Bronze", edge, 10)
                if j < 5:
                    string = [
                        surf(
                            t + 0.083 * k / 6,
                            e * 0.272 * (1.0 - k / 3),
                            0.005 + (0.002 + 0.001 * e) * sin(k * pi / 6),
                        )
                        for k in range(7)
                    ]
                    lace.tube(string, 0.0018, "Thread", edge, 5)
        shells.append(sk)
    straps = lace.build("SK_Huntsman_Bracers", arm)
    return join(shells, straps)
