"""Lathed brass, pierced arabesques and a fluted, articulated smoke column."""

from math import sin, cos, pi
import bpy
from mathutils import Vector as V
from thegenie_mesh import Mesh, TAU, X, Y, Z, path, axes, profile, smooth

BASE_Z = -0.110
MOUTH = V((-0.164, 0, 0.069))


def orbit(m, fn, h, width=0.0035, mat="Gold", segs=72, detail=8):
    m.tube([fn(i / segs, h) for i in range(segs)], width, mat, detail, True)


def filigree(m, fn, count, gauge=0.0027):
    # Two opposing tendrils and a teardrop within each pointed arch.
    for i in range(count):

        def at(u, t):
            return fn((i + u) / count, t)

        m.tube([at(t / 28, 0.50 - 0.287 * cos(TAU * t / 28)) for t in range(29)], gauge, "Gold", 6)
        for s in [-1, 1]:
            spiral = [
                at(
                    0.5 + s * (0.183 + (0.148 - 0.11 * t / 18) * cos(-1.68 + 4.92 * t / 18)),
                    0.461 + (0.19 - 0.148 * t / 18) * sin(-1.68 + 4.92 * t / 18),
                )
                for t in range(19)
            ]
            m.tube(
                path([at(0.5 + s * 0.021, 0.72), at(0.5 + s * 0.105, 0.495), spiral[0]], 4)[:-1] + spiral,
                lambda t: gauge * (1 + 0.38 * t - 0.46 * sin(4.9 * t)),
                "Gold",
                6,
            )
        m.bead(at(0.5, 0.338), gauge * 1.55, "Gold", 8, 5)


def band(m, center, normal, ru, rv, depth, up=Z, spread=0, count=8):
    axis = normal.normalized()
    x, y = axes(axis, up)

    def fn(a, t):
        r = 0.002 * sin(pi * t) + (t - 0.5) * spread
        return center + axis * (depth * (t - 0.5)) + (ru + r) * cos(TAU * a) * x + (rv + r) * sin(TAU * a) * y

    m.grid(80, 9, fn, "Bronze", True, uvscale=(4, 1))
    for t in (0.02, 0.98):
        orbit(m, fn, t, 0.0056)
    for t in (0.143, 0.857):
        orbit(m, fn, t, 0.00165)
    filigree(m, fn, count, 0.00275)


def lamp():
    m = Mesh("Lamp")
    bottom = V((0.026, 0, 0))
    # The low foot, flared chalice, lid, knob and acorn finial are turned on a single axis.
    crown = [
        (0, 0.064),
        (0.004, 0.071),
        (0.011, 0.071),
        (0.016, 0.064),
        (0.018, 0.05),
        (0.026, 0.038),
        (0.032, 0.033),
        (0.038, 0.047),
        (0.043, 0.051),
        (0.047, 0.047),
        (0.054, 0.055),
        (0.078, 0.093),
        (0.11, 0.117),
        (0.135, 0.119),
        (0.141, 0.128),
        (0.15, 0.128),
        (0.155, 0.11),
        (0.161, 0.102),
        (0.168, 0.094),
        (0.175, 0.071),
        (0.179, 0.059),
        (0.19, 0.046),
        (0.210, 0.036),
        (0.215, 0.029),
        (0.216, 0.022),
        (0.225, 0.016),
        (0.233, 0.021),
        (0.242, 0.019),
        (0.267, 0.001),
    ]

    def ring(a, t):
        h, r = crown[round(t * (len(crown) - 1))]
        return bottom + V((r * cos(a * TAU), r * sin(a * TAU) * 0.807, h))

    rows = m.grid(84, len(crown) - 1, ring, "Gold", True, uvscale=(2, 1))
    for row, z in ((rows[0], 0), (rows[-1], 0.267)):
        c = m.point(bottom + Z * z)
        for x, y in zip(row, row[1:] + row[:1]):
            m.face((x, y, c), "Gold")

    def plateau(u, v):
        z = 0.078 + 0.058 * v
        r = profile(crown, z) + 0.0009
        return bottom + V((r * cos(u * TAU), r * sin(u * TAU) * 0.807, z))

    m.grid(84, 6, plateau, "Bronze", True)
    filigree(m, plateau, 11, 0.0033)
    for h, r in [
        (0.008, 0.069),
        (0.041, 0.050),
        (0.074, 0.088),
        (0.136, 0.122),
        (0.158, 0.111),
        (0.179, 0.061),
        (0.215, 0.029),
    ]:
        orbit(m, lambda a, t: bottom + V((cos(a * TAU) * r, sin(a * TAU) * r * 0.807, h)), 0, 0.004)
    for i in range(24):
        a = i * TAU / 24
        m.bead(bottom + V((0.069 * cos(a), 0.056 * sin(a), 0.173)), (0.005, 0.005, 0.008), "Gold")
    sp = path(
        [
            (-0.038, 0, 0.106),
            (-0.078, 0, 0.123),
            (-0.115, 0, 0.151),
            (-0.141, 0, 0.168),
            (-0.164, 0, 0.175),
            (-0.192, 0, 0.172),
        ],
        7,
    )
    m.tube(sp, lambda t: 0.049 * (1 - t) ** 1.25 + 0.004, "Gold", 32)
    lip = MOUTH - Z * BASE_Z
    m.bead(lip - Z * 0.001, (0.0235, 0.021, 0.0098), "Gold", 36, 12)
    m.loop(lip + Z * 0.006, Z, 0.022, 0.004, "Bronze")
    m.bead(lip + Z * 0.006, (0.018, 0.018, 0.004), "Bronze", 32, 8)
    grip = path(
        [
            (0.114, 0, 0.118),
            (0.160, 0, 0.136),
            (0.186, 0, 0.155),
            (0.195, 0, 0.196),
            (0.172, 0, 0.232),
            (0.136, 0, 0.233),
            (0.123, 0, 0.214),
            (0.132, 0, 0.197),
            (0.144, 0, 0.199),
        ],
        7,
    )
    m.tube(grip, lambda t: 0.0115 + 0.003 * cos(13 * t) - 0.006 * t**5, "Gold", 16)
    m.bead(grip[-1], 0.012, "Gold")
    return m.make()


def column_weights(p):
    # Shared by the column of smoke and the tails which move beside it.
    t = 0.6 * smooth(0.2, 1.07, p.z) + 0.4 * min(1, max(0, (p.z - 0.225) / 0.86))
    # Fade the travelling wave to zero at both anchors. Let the
    # extremities of the ties lag the current on a second pivot.
    swing = 0.92 * t * (1.0 - smooth(0.62, 1.015, p.z))
    lag = 0.82 * smooth(0.237, 0.333, abs(p.x))
    return {"root": 1 - t, "pelvis": t - swing, "skirt_f_01": swing * (1 - lag), "skirt_b_01": swing * lag}


def vapour():
    bind = column_weights
    m = Mesh("Vortex", bind)
    samples = []
    flutes = []

    def flume(knots, subdiv=7, nt=54, freq=7, twist=1.4):
        pts = path([k[:3] for k in knots], subdiv)
        widths = path([(k[3], 0, 0) for k in knots], subdiv)
        # Bend the centreline first. Parallel transport each cross section
        # through the bends to avoid shearing the finished surface.
        middle = pts[len(pts) // 2].z
        for p in pts:
            z = p.z if nt > 50 else 0.43 * p.z + 0.57 * middle
            bulge = smooth(0.102, 0.305, p.z) * (1 - smooth(0.56, 0.791, p.z))
            p.y += bulge * (0.074 * sin(13.6 * z - 2.76) + 0.011 * sin(5 * z + 8 * p.x))
        rings = []
        v = Y.copy()
        for j, p in enumerate(pts):
            tangent = (pts[min(len(pts) - 1, j + 1)] - pts[max(j - 1, 0)]).normalized()
            v = (v - tangent * v.dot(tangent)).normalized()
            u = v.cross(tangent)
            rings.append((p, u, v, max(0.0001, widths[j].x)))

        def surf(a, t):
            p, u, v, r = rings[round(t * (len(pts) - 1))]
            ph = TAU * (a + twist * t * 0.23)
            val = ph * freq
            relief = 0.978 + 0.034 * cos(val) + 0.011 * sin(val * 2) + 0.015 * cos(val - TAU * a)
            return p + (u * cos(TAU * a) + v * sin(TAU * a) * 0.89) * (r * relief)

        # A fluted river of smoke. Secondary rolls follow the centreline
        # through the turns, thinning down as each one disappears into the next.
        if nt > 24:
            n_ribs = 6 if nt > 50 else 4
            # Sample a continuous fold across each ring before the manifold
            # union. The winding of these samples follows the transported frame.
            for j, (p, u, v, r) in enumerate(rings):
                if r < 0.012:
                    continue
                t = j / (len(rings) - 1)
                fade = smooth(0.012, 0.056, r)
                for i in range(96):
                    angle = TAU * i / 96
                    signed = angle + twist * t - 0.13 * sin(8 * t + angle + twist * t)
                    crest = cos(n_ribs * signed + 0.22 * sin(3 * angle + 11 * t))
                    band = 0.70 * crest - 0.21 * cos(2 * n_ribs * signed) + 0.11 * sin(3 * n_ribs * signed)
                    rad = r * (1.009 + 0.073 * crest)
                    samples.append(tuple(p + rad * (cos(angle) * u + sin(angle) * 0.89 * v)))
                    flutes.append(band * fade)
            for r_index in range(n_ribs):
                ph = TAU * r_index / n_ribs

                def roll(a, t):
                    p, u, v, r = rings[round(t * (len(rings) - 1))]
                    phase = ph - 0.97 * twist * t + 0.13 * sin(8 * t + ph)
                    tangent = u * cos(phase) + v * sin(phase) * 0.89
                    envelope = smooth(0.04, 0.22, t) * (1 - smooth(0.74, 0.98, t))
                    extent = 0.67 + envelope * (0.150 + 0.051 * cos(phase * 3 + 9 * t))
                    strand = u * cos(TAU * a) + 0.89 * v * sin(TAU * a)
                    width = 0.061 + 0.298 * envelope * (0.94 + 0.104 * cos(phase * 2 + 4 * t))
                    return p + r * (extent * tangent + width * strand)

                ridge = m.grid(12, len(pts) - 1, roll, "Mist", True)
                for loop in [ridge[0], ridge[-1]]:
                    idx = m.point(sum((m.v[j] for j in loop), V()) / len(loop))
                    for a, b in zip(loop, loop[1:] + loop[:1]):
                        m.face((a, b, idx), "Mist")
        rows = m.grid(nt, len(pts) - 1, surf, "Mist", True, uvscale=(2, 3))
        for row, p in ((rows[0], pts[0]), (rows[-1], pts[-1])):
            idx = m.point(p)
            for a, b in zip(row, row[1:] + row[:1]):
                m.face((a, b, idx), "Mist")

    flume(
        [
            (*MOUTH, 0.011),
            (-0.151, 0, 0.121, 0.023),
            (-0.123, 0.015, 0.181, 0.04),
            (-0.033, 0.021, 0.228, 0.06),
            (0.083, 0.018, 0.271, 0.079),
            (0.13, 0.013, 0.342, 0.081),
            (0.089, 0.032, 0.425, 0.092),
            (-0.047, 0.021, 0.461, 0.089),
            (-0.139, 0, 0.52, 0.097),
            (-0.130, 0.009, 0.596, 0.104),
            (-0.029, 0.023, 0.668, 0.106),
            (0.078, 0.018, 0.741, 0.109),
            (0.103, 0.017, 0.805, 0.095),
            (0.052, 0.017, 0.880, 0.119),
            (-0.023, 0.012, 0.944, 0.128),
            (-0.025, 0.009, 1.005, 0.144),
            (-0.015, 0.004, 1.084, 0.153),
            (0, 0.005, 1.142, 0.15),
        ],
        9,
        84,
        7,
        1.85,
    )

    def curl(knots, s=0.94):
        flume(knots, 7, 36, 4, s)

    curl(
        [
            (-0.161, 0.005, 0.109, 0.014),
            (-0.188, -0.011, 0.158, 0.033),
            (-0.153, -0.037, 0.214, 0.045),
            (-0.102, -0.052, 0.227, 0.034),
            (-0.078, -0.055, 0.208, 0.022),
            (-0.085, -0.060, 0.185, 0.013),
            (-0.101, -0.062, 0.187, 0.002),
        ]
    )
    curl(
        [
            (0.138, 0, 0.289, 0.054),
            (0.165, -0.026, 0.373, 0.074),
            (0.108, -0.077, 0.424, 0.065),
            (0.034, -0.092, 0.412, 0.051),
            (0.013, -0.100, 0.359, 0.041),
            (0.039, -0.111, 0.329, 0.031),
            (0.078, -0.12, 0.344, 0.022),
            (0.075, -0.12, 0.373, 0.015),
            (0.056, -0.12, 0.374, 0.003),
        ]
    )
    curl(
        [
            (-0.131, 0.03, 0.552, 0.079),
            (-0.107, 0.044, 0.642, 0.067),
            (0.053, 0.061, 0.72, 0.072),
            (0.169, 0.035, 0.819, 0.063),
            (0.134, 0.006, 0.887, 0.057),
            (0.094, 0, 0.874, 0.027),
            (0.096, 0.004, 0.847, 0.003),
        ]
    )
    curl(
        [
            (0.061, -0.039, 0.675, 0.058),
            (0.118, -0.043, 0.794, 0.095),
            (0.067, -0.079, 0.865, 0.077),
            (-0.028, -0.084, 0.862, 0.066),
            (-0.067, -0.115, 0.811, 0.050),
            (-0.037, -0.133, 0.773, 0.035),
            (0.001, -0.143, 0.784, 0.023),
            (-0.002, -0.156, 0.811, 0.012),
            (-0.013, -0.162, 0.807, 0.003),
        ]
    )
    curl(
        [
            (-0.09, 0.056, 0.455, 0.047),
            (-0.168, 0.077, 0.515, 0.066),
            (-0.147, 0.102, 0.612, 0.055),
            (-0.088, 0.108, 0.629, 0.043),
            (-0.056, 0.116, 0.585, 0.038),
            (-0.097, 0.119, 0.555, 0.021),
            (-0.111, 0.12, 0.578, 0.004),
        ]
    )
    curl(
        [
            (-0.057, 0.05, 1.012, 0.079),
            (0.026, 0.064, 0.977, 0.097),
            (0.078, 0.115, 0.943, 0.067),
            (0.11, 0.134, 0.887, 0.047),
            (0.064, 0.148, 0.856, 0.037),
            (0.04, 0.154, 0.890, 0.023),
            (0.065, 0.157, 0.897, 0.004),
        ]
    )
    # Profile and rear eddies branch off the flow and turn back towards it.
    curl(
        [
            (-0.114, 0.010, 0.481, 0.064),
            (-0.181, -0.010, 0.534, 0.060),
            (-0.175, -0.064, 0.594, 0.054),
            (-0.143, -0.114, 0.626, 0.046),
            (-0.115, -0.135, 0.605, 0.036),
            (-0.121, -0.150, 0.569, 0.026),
            (-0.145, -0.156, 0.568, 0.015),
            (-0.149, -0.156, 0.583, 0.006),
            (-0.139, -0.156, 0.588, 0.001),
        ]
    )
    curl(
        [
            (0.094, 0.008, 0.241, 0.048),
            (0.128, 0.069, 0.283, 0.052),
            (0.108, 0.090, 0.341, 0.045),
            (0.067, 0.106, 0.334, 0.034),
            (0.058, 0.111, 0.305, 0.024),
            (0.078, 0.119, 0.291, 0.015),
            (0.089, 0.125, 0.308, 0.002),
        ]
    )
    curl(
        [
            (0.076, 0.020, 0.353, 0.063),
            (0.162, 0.052, 0.394, 0.050),
            (0.194, 0.037, 0.430, 0.039),
            (0.192, -0.003, 0.462, 0.032),
            (0.179, -0.033, 0.451, 0.021),
            (0.174, -0.039, 0.430, 0.012),
            (0.173, -0.023, 0.426, 0.002),
        ]
    )
    # A single broad sweep into the spiral at the waist.
    curl(
        [
            (-0.045, -0.006, 1.052, 0.09),
            (-0.108, -0.012, 0.981, 0.083),
            (-0.131, -0.029, 0.916, 0.062),
            (-0.113, -0.071, 0.864, 0.055),
            (-0.061, -0.106, 0.820, 0.055),
            (-0.002, -0.139, 0.833, 0.037),
            (0.015, -0.155, 0.873, 0.024),
            (-0.002, -0.141, 0.886, 0.014),
            (-0.021, -0.133, 0.882, 0.004),
        ]
    )
    curl(
        [
            (-0.048, -0.042, 1.034, 0.076),
            (0.032, -0.055, 0.958, 0.083),
            (0.113, -0.032, 0.929, 0.073),
            (0.156, -0.006, 0.863, 0.054),
            (0.139, 0.045, 0.828, 0.041),
            (0.116, 0.089, 0.840, 0.035),
            (0.108, 0.092, 0.873, 0.021),
            (0.114, 0.073, 0.888, 0.01),
            (0.124, 0.066, 0.875, 0.001),
        ]
    )
    curl(
        [
            (0.02, 0.072, 0.298, 0.045),
            (-0.044, 0.092, 0.276, 0.043),
            (-0.071, 0.106, 0.322, 0.044),
            (-0.049, 0.121, 0.356, 0.03),
            (-0.018, 0.132, 0.351, 0.021),
            (-0.021, 0.136, 0.327, 0.011),
            (-0.037, 0.141, 0.33, 0.001),
        ]
    )
    # Interleaved folds on the face of the current, lit at grazing angles.
    curl(
        [
            (-0.060, -0.089, 1.062, 0.041),
            (-0.017, -0.119, 0.994, 0.048),
            (0.051, -0.141, 0.959, 0.056),
            (0.114, -0.127, 0.918, 0.051),
            (0.139, -0.111, 0.857, 0.042),
            (0.126, -0.125, 0.813, 0.037),
            (0.088, -0.160, 0.807, 0.030),
            (0.053, -0.176, 0.839, 0.024),
            (0.066, -0.179, 0.870, 0.017),
            (0.088, -0.181, 0.863, 0.009),
            (0.088, -0.181, 0.853, 0.004),
        ]
    )
    curl(
        [
            (0.045, -0.054, 0.758, 0.061),
            (-0.046, -0.082, 0.682, 0.062),
            (-0.128, -0.064, 0.608, 0.054),
            (-0.135, -0.084, 0.529, 0.049),
            (-0.076, -0.094, 0.485, 0.046),
            (0.038, -0.077, 0.446, 0.043),
            (0.103, -0.076, 0.426, 0.033),
            (0.147, -0.079, 0.389, 0.027),
            (0.151, -0.084, 0.344, 0.019),
            (0.120, -0.084, 0.319, 0.008),
        ]
    )
    # Unite the overlapping rolled flutes into one smooth, continuous smoke skin.
    # Recreate the UVs and weights on the new topology. The two anchors stay rigid.
    import math
    import bmesh

    temp = m.make()
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = temp
    temp.select_set(True)
    temp.data.remesh_voxel_size = 0.00510
    temp.data.use_remesh_preserve_volume = True
    bpy.ops.object.voxel_remesh()
    bm = bmesh.new()
    bm.from_mesh(temp.data)
    # Reject pinhole voids produced where two filaments meet a voxel.
    residue = set(bm.verts)
    connected = [min(residue, key=lambda v: v.co.z)]
    residue.remove(connected[0])
    for v in connected:
        for edge in v.link_edges:
            other = edge.other_vert(v)
            if other in residue:
                residue.remove(other)
                connected.append(other)
    if residue:
        assert len(residue) < 100, "Detached scroll in the vortex"
        bmesh.ops.delete(bm, geom=list(residue), context="VERTS")
    verts = [v for v in bm.verts if v.co.z > 0.103]
    for _ in range(29):
        bmesh.ops.smooth_vert(bm, verts=verts, use_axis_x=True, use_axis_y=True, use_axis_z=True, factor=0.72)
    bm.to_mesh(temp.data)
    bm.free()
    data = temp.data
    data.update()
    # Reproject the continuous fold after remeshing. Average across junctions
    # before displacement to keep the rims rounded where two currents meet.
    import numpy as np
    from scipy.spatial import cKDTree
    from scipy.sparse import coo_matrix

    pos = np.empty((len(data.vertices), 3), dtype="f")
    data.vertices.foreach_get("co", pos.ravel())
    dist, idx = cKDTree(samples).query(pos, k=14, workers=3)
    weights = np.exp(-np.minimum(60, (dist / 0.011) ** 2))
    channel = (weights * np.array(flutes)[idx]).sum(axis=1) / (0.003 + weights.sum(axis=1))
    edges = np.empty((len(data.edges), 2), np.int32)
    data.edges.foreach_get("vertices", edges.ravel())
    M = coo_matrix((np.ones(len(edges)), edges.T), shape=(len(pos), len(pos))).tocsr()
    M = M + M.T
    valence = M.sum(axis=1).A1
    for _ in range(6):
        channel = 0.50 * channel + 0.50 * (M @ channel) / np.maximum(1, valence)
    channel *= np.clip((pos[:, 2] - 0.142) / 0.112, 0, 1) * np.clip((1.063 - pos[:, 2]) / 0.142, 0, 1)
    assert np.std(channel) > 0.075
    shell = Mesh("Vortex", bind)
    shell.flutes = channel.astype("f")
    for v in data.vertices:
        p = v.co + v.normal * (0.00425 * channel[v.index])
        # Wind the broad plume in depth, anchored at the lamp and waist.
        z = p.z
        # Open the turns in profile. The quarter-turn in depth uses
        # the same height field on the welded surface to preserve contact.
        sweep = smooth(0.105, 0.281, z) * (1.0 - smooth(0.596, 0.842, z))
        p.y = p.y * (1.0 + 0.039 * sweep) + sweep * (0.048 * math.sin(12.68 * z - 2.55) + 0.13 * p.x)
        p.y += 0.032 * math.exp(-(((z - 0.78) / 0.109) ** 2)) * (1.0 - smooth(0.78, 0.92, z))
        # Taper the lower eddy and hold volume across the middle bend.
        # The spout and the cloth anchor remain outside this interval.
        p.x *= 1.0 - 0.119 * math.exp(-(((z - 0.427) / 0.207) ** 4)) * smooth(0.104, 0.225, z)
        # The rolls at the centre fade into a softly scalloped waist.
        a = math.atan2(p.y, p.x)
        mantle = smooth(0.856, 0.969, z) * (1 - smooth(1.028, 1.094, z))
        p.x -= 0.018 * mantle
        relief = (0.057 * math.cos(6 * a + 19 * z) + 0.043 * math.sin(4 * a + 27 * z)) * mantle
        p.x *= 1 + relief
        p.y *= 1 + relief
        w = smooth(0.974, 1.085, p.z)
        px = (p.x + 0.007) / 0.155
        py = (p.y + 0.004) / 0.110
        r = math.hypot(px, py)
        if r > 1:
            k = (1 - w) + w / r
            p.x = (p.x + 0.007) * k - 0.007
            p.y = (p.y + 0.004) * k - 0.004
        # Close the upper end inside the waist, below the vest. Keep a
        # continuous section through the lower edge of the moving sash.
        cap = smooth(1.079, 1.154, p.z)
        # Follow the elliptical lower edge of the sash up to the concealed cap.
        flare = smooth(0.973, 1.051, z) * (1 - smooth(1.079, 1.115, z))
        p.x *= (1 + 0.049 * flare) * (1 - 0.44 * cap)
        p.y *= 1 - 0.47 * cap
        if p.z > 1.098:
            p.z = 1.098 + 0.031 * (1 - math.exp(-(p.z - 1.098) / 0.031))
        if p.z > 0.82 and p.y > 0:
            p.y -= 0.029 * smooth(0.85, 0.98, p.z) * (1 - smooth(1.0, 1.074, p.z)) * smooth(0.05, 0.13, p.y)
        shell.point(p)
    # Linear texture projection shared across all rolls, no UV seam on the scrolls.
    nearest = min(range(len(shell.v)), key=lambda i: (shell.v[i] - MOUTH).length)
    assert (shell.v[nearest] - MOUTH).length < 0.012
    shell.v[nearest] = MOUTH.copy()
    for f in data.polygons:
        ids = list(f.vertices)
        coords = [(0.46 + v.x * 0.91 + v.y * 0.46, v.z * 0.73 + 0.086) for v in (shell.v[i] for i in ids)]
        shell.face(ids, "Mist", coords)
    bpy.data.objects.remove(temp, do_unlink=True)
    print("Vortex remesh", len(shell.v), len(shell.faces), flush=True)
    return shell


def simulate(obj, body, arm, pins):
    scene = bpy.context.scene
    scene.frame_set(1)
    arm.data.pose_position = "REST"
    bpy.context.view_layer.update()
    original = [p.co.copy() for p in obj.data.vertices]
    vg = obj.vertex_groups.new(name="Pins")
    for i, w in pins.items():
        vg.add([i], w, "REPLACE")
    col = body.modifiers.new("TorsoCollision", "COLLISION")
    body.collision.thickness_outer = 0.008
    body.collision.thickness_inner = 0.010
    body.collision.cloth_friction = 60
    cloth = obj.modifiers.new("Gathered silk", "CLOTH")
    cs, cc = cloth.settings, cloth.collision_settings
    cs.quality = 7
    cs.mass = 0.38
    cs.tension_stiffness = 44
    cs.compression_stiffness = 38
    cs.shear_stiffness = 32
    cs.bending_stiffness = 14
    cs.air_damping = 4
    cs.vertex_group_mass = vg.name
    cs.pin_stiffness = 1
    cc.use_collision = True
    cc.distance_min = 0.007
    cc.friction = 60
    cc.use_self_collision = False
    cloth.point_cache.frame_start, cloth.point_cache.frame_end = 1, 12
    for i in range(1, 13):
        scene.frame_set(i)
        bpy.context.view_layer.update()
    evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    sim = [v.co.copy() for v in evaluated.data.vertices]
    obj.modifiers.remove(cloth)
    body.modifiers.remove(col)
    obj.vertex_groups.remove(vg)
    delta = [(p - q).length for p, q in zip(sim, original)]
    if max(delta) < 0.0001 or max(delta) > 0.35:
        raise RuntimeError(("cloth displacement", max(delta)))
    for v, p in zip(obj.data.vertices, sim):
        v.co = p
    obj.data.update()
    return dict(
        solver="Blender CLOTH + COLLISION",
        frames=12,
        quality=7,
        pinned=len(pins),
        moved=sum(d > 0.0001 for d in delta),
        max_displacement_mm=round(max(delta) * 1000, 3),
    )


def direct_fit(m, body):
    # Inherit up to four influences from the nearest anatomical patches.
    from mathutils.kdtree import KDTree

    tree = KDTree(len(body.data.vertices))
    for v in body.data.vertices:
        tree.insert(v.co, v.index)
    tree.balance()
    for i, v in enumerate(m.v):
        blend = {}
        for _, idx, dist in tree.find_n(v, 8):
            for g in body.data.vertices[idx].groups:
                k = body.vertex_groups[g.group].name
                blend[k] = blend.get(k, 0.0) + g.weight / (0.00005 + dist**2)
        m.weights[i] = dict(sorted(blend.items(), key=lambda item: -item[1])[:4])


def shell(body):
    from mathutils.bvhtree import BVHTree

    return BVHTree.FromPolygons(
        [v.co for v in body.data.vertices],
        [tuple(f.vertices) for f in body.data.polygons if f.material_index in (0, 1)],
        all_triangles=True,
    )


def adorn(arm, body, lm, rest):
    # The ears, hair binding and stone are indexed from the freshly exported head.
    surface = shell(body)
    eye = V(lm["eye_mid"])
    rings = Mesh("Jewels")
    helix = []
    for s in [-1, 1]:
        vs = [
            v.co
            for v in body.data.vertices
            if 0.073 < v.co.x * s < 0.096 and -0.054 < v.co.z - eye.z < -0.018 and -0.088 < v.co.y < 0.002
        ]
        vs.sort(key=lambda p: p.z)
        pin = sum(vs[:9], V()) / 9 if vs else V((s * 0.078, -0.045, eye.z - 0.033))
        helix.append(list(pin))
        center = pin - eye + V((s * 0.008, -0.004, -0.024))
        rings.loop(center, V((s * 0.68, -0.72, 0)), 0.027, 0.0066, "Gold", 46, 12)
        rings.bead(pin - eye, 0.007, "Gold")
        rings.bead(center - 0.026 * Z, (0.0085, 0.0085, 0.0092), "Bronze")
        rings.bead(center - 0.026 * Z + V((s * 0.005, -0.006, 0)), 0.005, "Gold")
    rings.make()
    # Cuffs occupy a tapered interval on each forearm. Fitting takes the
    # maximum rest radius from the individual mesh within that bone's region.
    for item, beg, end, a, b in [
        ("Cuffs", "lowerarm", "hand", 0.38, 0.924),
        ("Armlets", "upperarm", "lowerarm", 0.31, 0.58),
    ]:
        m = Mesh(item)
        for sx, side in ((1, "l"), (-1, "r")):
            bone = beg + "_" + side
            r0 = rest[bone]
            r1 = rest[end + "_" + side]
            d = r1 - r0
            axis = d.normalized()
            m.bone = bone

            if item == "Cuffs":
                a, b = 0.405, 0.886
            else:
                a, b = 0.406, 0.634
            right, upper = axes(axis, Y)

            def on_arm(u, t):
                pt = r0 + d * (a + t * (b - a))
                radial = right * cos(TAU * u) + upper * sin(TAU * u)
                hit, _, _, dist = surface.ray_cast(pt, radial, 0.14)
                if hit is None:
                    raise RuntimeError((item, side, u, t, pt))
                return hit + radial * ((0.0055 if item == "Cuffs" else 0.0049) + 0.0015 * sin(t * pi))

            m.grid(80, 9, on_arm, "Bronze", True, uvscale=(3, 1))
            # Return the rolled edge into the skin. An open metal sheet
            # leaves daylight between the arm and the band in foreshortening.
            for t in (0, 1):

                def liner(u, depth):
                    direction = right * cos(TAU * u) + upper * sin(TAU * u)
                    return on_arm(u, t) - direction * (0.0075 * depth)

                m.grid(80, 2, liner, "Bronze", True, reverse=t == 1)
            for t in (0.02, 0.98):
                orbit(m, on_arm, t, 0.0045)
            for t in (0.125, 0.875):
                orbit(m, on_arm, t, 0.00145)
            if item == "Armlets":
                filigree(m, on_arm, 10, 0.00275)
            else:
                # Interweave two bands above and below the cabochons. The
                # radial offset at alternate crossings gives the wire relief.
                for sign in (-1, 1):
                    braid = []
                    for idx in range(144):
                        u = idx / 144
                        radial = right * cos(TAU * u) + upper * sin(TAU * u)
                        crest = cos(TAU * u * 4)
                        braid.append(
                            on_arm(u, 0.5 + sign * 0.272 * crest)
                            + radial * (0.0019 + sign * 0.00255 * sin(TAU * u * 4))
                        )
                    m.tube(braid, 0.0033, "Gold", 8, True)
                for idx in range(8):
                    u = idx / 8
                    radial = right * cos(TAU * u) + upper * sin(TAU * u)
                    tangent = axis.cross(radial)
                    p = on_arm(u, 0.5)
                    m.bead(p, (0.009, 0.014, 0.007), "Gem", 16, 9, (tangent, axis, radial))
                    w = [
                        on_arm(u + 0.020 * cos(TAU * i / 24), 0.50 + 0.137 * sin(TAU * i / 24))
                        + radial * 0.0019
                        for i in range(24)
                    ]
                    m.tube(w, 0.0023, "Gold", 6, True)
                    for sign in (-1, 1):
                        m.bead(on_arm(u + 0.039 * sign, 0.5), 0.0033, "Gold", 8, 5)
        direct_fit(m, body)
        if item == "Armlets":
            # Give the chasing, rim and base sheet one smooth field of
            # influences. Nearby points across the rim must bend together.
            from mathutils.kdtree import KDTree

            count = len(m.v)
            tree = KDTree(count)
            for i, p in enumerate(m.v):
                tree.insert(p, i)
            tree.balance()
            weights = []
            for i, p in enumerate(m.v):
                soft = {}
                for _, j, r in tree.find_range(p, 0.018):
                    weight = (1 - (r / 0.018) ** 2) ** 2
                    for bone_name, blend in m.weights[j].items():
                        soft[bone_name] = soft.get(bone_name, 0) + weight * blend
                weights.append(dict(sorted(soft.items(), key=lambda kv: -kv[1])[:4]))
            m.weights = weights
        m.make(arm)
    # Engraved collar, nested rolled rims, scalloped inlay and a rosette.
    c = Mesh("Collar", "spine_03")

    def collar(a, t):
        w = a * TAU
        outward = V((sin(w), -cos(w), 0))
        d = (Z + outward * (0.34 + cos(w) ** 2 * 1.03)).normalized()
        target = V((0, -0.001, eye.z - 0.212 - 0.043 * cos(w) - 0.039 * t)) + (0.102 + t * 0.046) * outward
        pos = surface.ray_cast(target + d * 0.154, -d, 0.29)[0]
        if pos is None:
            raise RuntimeError(("Collar", a, t))
        return pos + d * (0.0058 + 0.0020 * sin(pi * t))

    c.grid(112, 10, collar, "Bronze", True)
    for hem in (0, 1):

        def seam(a, t):
            w = a * TAU
            direction = (Z + V((sin(w), -cos(w), 0)) * (0.34 + cos(w) ** 2 * 1.03)).normalized()
            return collar(a, hem) - direction * (0.008 * t)

        c.grid(112, 2, seam, "Bronze", True, reverse=hem == 1)
    for h in [0.018, 0.968]:
        orbit(c, collar, h, 0.006)
    filigree(c, collar, 13, 0.0031)
    stone = collar(0, 0.58) - Y * 0.012
    for r, d, mat in [(0.050, 0.015, "Bronze"), (0.043, 0.018, "Gold"), (0.028, 0.033, "Gem")]:
        c.bead(stone, (r, d, r * 0.96), mat, 52, 18)
    c.loop(stone - 0.014 * Y, Y, 0.027, 0.0033, "Gold")
    c.loop(stone - 0.009 * Y, Y, 0.044, 0.0023, "Gold")
    for i in range(20):
        a = i * TAU / 20
        c.bead(stone - Y * 0.013 + 0.035 * X * cos(a) + 0.034 * Z * sin(a), (0.0039, 0.0046, 0.0041), "Gold")
    direct_fit(c, body)
    c.make(arm)
    tie = Mesh("Diadem", "head")
    top = V((0, -0.014, eye.z + 0.141))
    band(tie, top, Z, 0.028, 0.028, 0.043, count=5)
    tie.make(arm)
    turban = Mesh("Turban", "head")
    for j in range(6):
        a = (-1) ** j

        def wrap(u):
            t = u * TAU
            return V(
                (
                    (0.097 + 0.016 * sin(0.59 * j + 0.24)) * sin(t),
                    -0.024 - (0.116 + 0.010 * sin(j * 0.56)) * cos(t),
                    eye.z + 0.059 + 0.016 * j + 0.024 * sin(t) * a + 0.007 * cos(t + 0.27 * j),
                )
            )

        turban.tube([wrap(k / 96) for k in range(96)], 0.023, "Silk" if j % 3 else "Linen", 16, True)
        turban.tube(
            [
                wrap(k / 96) + V((0.021 * sin(k * TAU / 96), -0.021 * cos(k * TAU / 96), 0.007))
                for k in range(96)
            ],
            0.0018,
            "Gold",
            6,
            True,
        )
    turban.bead(V((0, -0.023, eye.z + 0.126)), (0.109, 0.124, 0.057), "Silk", 56, 15)
    gem = V((0, -0.174, eye.z + 0.101))
    for dx in [-1, 1]:
        turban.tube(
            path([gem + V((0, 0, -0.038)), gem + V((0.025 * dx, 0, 0)), gem + V((0, 0.018, 0.048))], 8),
            0.004,
            "Gold",
        )
    turban.bead(gem, (0.017, 0.012, 0.034), "Gem", 32, 12)
    turban.make(arm)
    return {
        "Lamp": dict(world_rest_pos_m=[0, 0, BASE_Z], parent_bone="root"),
        "Jewels": dict(world_rest_pos_m=list(eye), parent_bone="head", piercings=helix),
    }


def dress(arm, body, rest):
    from thegenie_mesh import apply
    from mathutils.bvhtree import BVHTree
    import json
    from thegenie_mesh import WORK

    verts = [v.co.copy() for v in body.data.vertices]
    fs = [
        tuple(f.vertices)
        for f in body.data.polygons
        if max(verts[i].z for i in f.vertices) > 1.03 and max(abs(verts[i].x) for i in f.vertices) < 0.28
    ]
    torso = BVHTree.FromPolygons(verts, fs)
    mid = V((0, -0.006, 1.14))

    def radius(a, z):
        n = V((sin(a), -cos(a), 0))
        p = V((0, mid.y, max(1.113, z)))
        loc = torso.ray_cast(p + n * 0.252, -n, 0.25)[0]
        return (loc - p).length if loc else 0.145

    def waist(a, z):
        # Filter the radial samples before the cloth solver to remove
        # discontinuities at the lower boundary of the torso.
        return sum(radius(a + da, z) * weight for da, weight in [(-0.062, 0.2), (0, 0.6), (0.062, 0.2)])

    def sash(u, v):
        t = u * TAU
        h = (
            1.081
            + v * 0.119
            - 0.021 * cos(t - 0.26)
            + 0.011 * sin(t * 2 + 0.4 + v * 2)
            + 0.010 * sin(3 * t + v * 1.5) * sin(v * pi)
            + 0.012 * sin(t + 0.45) * v
        )
        wave = v * 14.6 + 2.9 * sin(2 * t + 0.62) + 2.4 * sin(t + 0.67) * v + 0.6 * cos(4 * t + 2 * v)
        roll = 0.0056 * sin(wave) + 0.0027 * sin(wave * 2 + 0.44) + 0.0014 * cos(wave * 3 + 2 * t)
        rear = smooth(0.32, 0.96, -cos(t))
        r = (
            max(0.114, waist(t, h))
            + 0.021
            - rear * 0.004
            + roll * (1 - rear * 0.36)
            + 0.003 * sin(t * 5 - 0.31) * sin(pi * v)
        )
        return V((r * sin(t), mid.y - r * cos(t), h))

    m = Mesh("Sash", "pelvis")
    rows = m.grid(144, 37, sash, "Linen", True)
    pins = {
        q: 0.94 if j in (0, len(rows) - 1) else 0.75
        for j, row in enumerate(rows)
        if j % 4 == 0 or j == len(rows) - 1
        for q in row
    }
    ob = m.make(arm, False)
    info = simulate(ob, body, arm, pins)
    for v in ob.data.vertices:
        p = v.co
        ray = V((p.x, p.y - mid.y, 0))
        rmin = max(0.114, waist(__import__("math").atan2(p.x, -ray.y), p.z)) + 0.013
        if ray.length < rmin:
            v.co += ray.normalized() * (rmin - ray.length)
    ob.data.update()
    # Use the torso's own local blend of spinal bones throughout the shell.
    from mathutils.kdtree import KDTree

    tree = KDTree(len(verts))
    for i, p in enumerate(verts):
        if abs(p.x) < 0.232 and 1.087 < p.z < 1.245:
            tree.insert(p, i)
    tree.balance()
    ob.vertex_groups.clear()
    groups = {}
    for vertex in ob.data.vertices:
        blend = {}
        for _, idx, dist in tree.find_n(vertex.co, 7):
            for g in body.data.vertices[idx].groups:
                k = body.vertex_groups[g.group].name
                blend[k] = blend.get(k, 0.0) + g.weight / (0.00008 + dist * dist)
        total = sum(blend.values())
        for k, w in blend.items():
            if k not in groups:
                groups[k] = ob.vertex_groups.new(name=k)
            groups[k].add([vertex.index], w / total, "REPLACE")
    mod = ob.modifiers.new("Silk thickness", "SOLIDIFY")
    mod.thickness = 0.006
    mod.offset = 1
    apply(ob, mod)
    (WORK / "cloth.json").write_text(json.dumps(info, indent=2))
    for name in ["Tassels", "Mantle"]:
        trim = Mesh(name, column_weights)
        for s in (-1, 1):
            root = V((s * 0.173, -0.078, 1.143 + 0.005 * s))

            # The folds wrap an oblique loop at the point of tension, narrowing
            # as they merge with the suspended tail. No flat end caps at the knot.
            def binding(u, t):
                a = TAU * u
                b = TAU * t
                phi = b + 0.38 * sin(2 * b)
                height = 0.023 * sin(phi) + 0.005 * sin(4 * b + 0.6) + 0.007 * sin(2 * a + phi)
                r = 0.031 + 0.018 * cos(phi) + 0.003 * sin(3 * b) * sin(a)
                dx = r * cos(a)
                dy = 1.26 * r * sin(a)
                ang = 0.63 * s + 0.28
                return root + V(
                    (
                        s * (dx * cos(ang) - height * sin(ang)),
                        dy,
                        dx * sin(ang) + height * cos(ang) + 0.008 * sin(2 * a),
                    )
                )

            trim.grid(56, 28, binding, "Linen", True)
            for v in (0.021, 0.26):
                trim.tube([binding(i / 56, v) for i in range(56)], 0.0022, "Silk", 7, True)
            for j in (0, 1):

                def turned(t):
                    return root + V(
                        (
                            s * (-0.053 + 0.079 * t + 0.016 * sin(4 * t)),
                            -0.022 - 0.026 * sin(pi * t) + 0.031 * t,
                            0.027 - 0.055 * t - 0.009 * j + 0.009 * sin(4 * t),
                        )
                    )

                trim.tube(
                    [turned(q / 24) for q in range(25)], lambda t: 0.003 + 0.009 * sin(pi * t), "Linen", 12
                )

            def drape(u, v):
                x = (
                    0.173
                    + (0.143 if name == "Tassels" else 0.077) * smooth(0, 0.96, v)
                    + (0.025 + 0.048 * v + 0.009 * sin(v * 7 + s)) * (u * 2 - 1)
                    + 0.016 * sin(6 * v + 0.26 * s)
                    + 0.021 * s * sin(4 * v + 0.5)
                    + 0.014 * v * sin(v * 6 + s)
                )
                y = (
                    -0.07
                    + v * 0.085
                    + 0.022 * sin(v * 7 + u)
                    + (0.016 + 0.005 * cos(8 * v + 3 * u + s))
                    * cos(u * (14 + 1.4 * s) + v * (2.4 + s) + 1.3 * sin(4 * v) + 0.83 * sin(4 * u + 9 * v))
                    + 0.035 * sin(6 * v + s + u * 2)
                    + 0.027 * (u - 0.5) * sin(11 * v + s)
                )
                z = (
                    1.139
                    - v * (0.396 if name == "Tassels" else 0.227)
                    - 0.034 * sin(pi * u) * v
                    + s * (0.046 if name == "Tassels" else 0.017) * v
                )
                # Each fall follows the same skinning as the moving plume.
                # Preserve the cross section as it wraps around the upper scroll.
                side = 1.0 if s < 0 else 0.80
                spread = smooth(0.017, 0.278, 1.143 - z) ** 0.76
                lift = smooth(0.0, 0.115, 1.147 - z) * (1 - smooth(0.245, 0.411, 1.147 - z))
                x = (
                    0.78 * x
                    + 0.22 * (0.186 + 0.163 * spread)
                    + side * (0.072 if name == "Tassels" else 0.102) * lift
                    + 0.013 * smooth(0.015, 0.088, 1.143 - z)
                )
                y -= lift * (0.037 + 0.022 * cos(v * 5 + s))
                # One fall sweeps outwards, the other returns towards the lamp.
                if name == "Tassels":
                    x += 0.029 * s * sin(v * 5 - 1.1) * smooth(0.5, 0.92, v) + 0.010 * smooth(
                        0.61, 0.93, v
                    ) * sin(8 * v + s)
                    # Ease the last length of fabric into a vertical tassel.
                    blend = smooth(0.565, 0.94, v)
                    outer = (
                        0.344
                        + 0.026 * s
                        + (0.073 - 0.030 * smooth(0.78, 0.996, v)) * (u * 2 - 1)
                        + 0.012 * sin(5 * v + s)
                    )
                    x = x * (1 - 0.87 * blend) + outer * (0.87 * blend)
                    y += s * 0.078 * smooth(0.48, 0.98, v) + 0.043 * (2 * u - 1) * sin(v * pi * 1.3) * v
                    x += 0.029 * (2 * u - 1) * smooth(0, 0.245, v) * (1 - smooth(0.4, 0.855, v))
                return V((s * x, y, z))

            trim.grid(24, 32, drape, "Linen", reverse=s > 0)

            # A folded silk lining is visible when a tail turns edge-on.
            def lining(u, t):
                return drape(u, t) + Y * (
                    0.002 + (0.003 + 0.008 * sin(pi * u) ** 2) * (1 - smooth(0.655, 0.811, t))
                )

            # The lining tucks under the bronze cuff before its first row.
            trim.grid(24, 32, lambda u, t: lining(u, 0.837 * t), "Silk", reverse=s < 0)
            for edge in (0, 1):
                trim.grid(
                    2,
                    32,
                    lambda u, v: drape(edge, 0.837 * v).lerp(lining(edge, 0.837 * v), u),
                    "Linen",
                    reverse=(s > 0) == (edge == 1),
                )
            for u in (0.013, 0.987):
                trim.tube([drape(u, i / 32) for i in range(33)], 0.0034, "Gold", 7)
                trim.tube([lining(u, i / 40) for i in range(34)], 0.0027, "Gold", 7)

            if name == "Tassels":
                for edge in (-1, 1):
                    woven = []
                    for k in range(43):
                        t = 0.079 + 0.742 * k / 42
                        u = 0.5 + edge * (0.413 + 0.015 * sin(9 * t + edge))
                        woven.append(drape(u, t) - Y * 0.0011)
                    trim.tube(woven, 0.00135, "Gold", 6)
            for face in (-1, 1):

                def cuff(u, v):
                    return drape(u, 0.817 + 0.186 * v) + Y * (face * 0.0053)

                def brocade(u, v):
                    return cuff(u, v) + Y * (face * 0.0021)

                trim.grid(36, 7, cuff, "Bronze", reverse=s * face < 0)
                filigree(trim, brocade, 2, 0.0029)
                for edge in (0.015, 0.985):
                    trim.tube([cuff(k / 36, edge) for k in range(37)], 0.0024, "Gold", 7)
            for hem in (0, 1):
                trim.grid(
                    36,
                    2,
                    lambda u, t: drape(u, 0.817 + 0.186 * hem) + Y * ((t - 0.5) * 0.0106),
                    "Gold",
                    reverse=(hem == 0) == (s > 0),
                )
            pos = drape(0.5, 1)
            trim.bead(pos - 0.013 * Z, 0.018, "Gold", 16, 8)
            for j in range(12):
                a = j * TAU / 12
                trim.tube(
                    [
                        pos
                        - 0.014 * Z
                        - Z * 0.075 * t / 7
                        + V((cos(a), sin(a), 0)) * (0.007 + 0.015 * sin(t * 0.3))
                        for t in range(8)
                    ],
                    0.0052,
                    "Gold",
                    7,
                )
        if name == "Mantle":
            # A seven-ray solar diadem. The crest follows the head independently
            # of the two short tails attached to the belt.
            trim.bone = "head"
            h = V((0, -0.020, 0.5 * (rest["eye_l"].z + rest["eye_r"].z)))

            def crown(u, t):
                a = TAU * u
                return h + V(
                    (
                        0.090 * sin(a),
                        -0.106 * cos(a) - 0.004 + 0.021 * smooth(-0.35, 0.84, -cos(a)),
                        0.049 + 0.023 * t + 0.015 * sin(a) ** 2,
                    )
                )

            trim.grid(88, 6, crown, "Bronze", True)
            for k in (0.01, 0.99):
                orbit(trim, crown, k, 0.00295, "Gold", 88)
            # The red kit has a second fan of descending rays at the nape.
            # Its headband and rising sun clasp travel with the seven front rays.
            for layer in [0, 1]:

                def scallop(t):
                    theta = 1.05 + (TAU - 2.10) * t
                    n = V((sin(theta), -cos(theta), 0))
                    return (
                        crown(theta / TAU, 0.42)
                        + n * (0.008 + 0.004 * layer)
                        - Z * ((0.032 + 0.018 * layer) * sin(pi * t) ** 1.4)
                    )

                trim.tube([scallop(i / 64) for i in range(65)], 0.0032, "Gold", 7)
            for j in range(-2, 3):
                theta = pi + j * 0.168
                foot = crown(theta / TAU, 0.52)
                outward = V((sin(theta), -cos(theta), 0))
                cross = V((cos(theta), sin(theta), 0))

                def feather(u, t):
                    center = (
                        foot + outward * (0.008 + 0.008 * sin(t * pi)) - Z * ((0.097 - 0.015 * abs(j)) * t)
                    )
                    f = (0.009 - 0.001 * abs(j)) * (0.59 + 0.57 * sin(t * 3.8)) * (1.0 - t**5) + 0.00056
                    return center + f * (cross * cos(u * TAU) + 0.62 * outward * sin(u * TAU))

                trim.grid(14, 13, feather, "Bronze", True)
                trim.tube([feather(0.25, k / 16) for k in range(17)], 0.0018, "Gold", 6)
                trim.bead(foot + 0.016 * outward, (0.008, 0.006, 0.010), "Gem", 12, 8)
            for k in (-1, 0, 1):
                trim.loop(
                    h + V((0, 0.006, 0.14 + 0.012 * k)),
                    Z,
                    0.0255 + 0.001 * k,
                    0.0048,
                    "Bronze" if k == 0 else "Gold",
                    40,
                    9,
                )
            for j in range(-3, 4):
                a = 0.34 * j
                base = crown(a / TAU, 0.5)
                stem = V((sin(a), -cos(a), 0))
                perp = V((cos(a), sin(a), 0))

                def ray(u, t):
                    r = 0.017 * (1 - t**1.7) * (0.83 + 0.37 * sin(4.7 * t)) + 0.00045
                    center = (
                        base
                        + stem * (0.007 + 0.037 * t + 0.010 * sin(5 * t))
                        + Z * (0.127 - 0.018 * abs(j)) * t
                    )
                    return center + r * (perp * sin(TAU * u) + stem * (0.39 * cos(TAU * u)))

                trim.grid(18, 16, ray, "Gold", True)
                trim.tube([ray(0, k / 16) for k in range(16)], lambda t: 0.0028 * (1 - 0.92 * t), "Bronze", 7)
                trim.bead(base + 0.014 * stem, (0.009, 0.008, 0.013), "Gem", 16, 10)
        else:
            # A second, oblique pass of the silk crosses the front folds.
            trim.bone = "pelvis"

            def sweep(u, t):
                theta = -1.01 + 2.02 * u
                f = sin(pi * u)
                z = 1.093 + 0.081 * u - 0.027 * f + 0.040 * t * (0.71 + 0.39 * f)
                r = max(0.114, waist(theta, z)) + 0.037 + 0.0036 * sin(4 * u + 3 * t) + 0.0025 * sin(t * 6.28)
                return V((r * sin(theta), mid.y - r * cos(theta), z))

            trim.grid(72, 10, sweep, "Silk")
            for t in [0.015, 0.982]:
                trim.tube([sweep(k / 72, t) for k in range(73)], 0.0023, "Linen", 7)
        trim.make(arm)
    surface = shell(body)
    v = Mesh("Vest", "spine_03")
    # Over-the-shoulder panels. Curves around the shoulder are cast from
    # the same pivot as the front and back panels, so the seam stays closed.
    for sign in (1, -1):

        def cloth(u, t):
            bend = smooth(0.28, 0.70, t)
            edge = (
                0.035
                + 0.060 * sin(pi * t) ** 4
                - 0.036 * smooth(0.57, 0.83, t)
                - 0.015 * sin(pi * t) ** 4 * smooth(0.53, 0.70, t)
            )
            span = 0.139 + 0.047 * sin(t * pi) ** 2
            x = sign * (edge + u * (span - edge))
            angle = pi * bend
            h = 1.159 + 0.385 * min(1, t / 0.37, (1 - t) / 0.37)
            pt = V((x, -0.001, h))
            slope = V((sign * 0.39 * u**4, -cos(angle), sin(angle))).normalized()
            hit, n, _, _ = surface.ray_cast(pt + slope * 0.35, -slope, 0.40)
            if hit is None:
                raise RuntimeError(("Vest", t, x, h))
            return hit + slope * (0.014 + 0.0018 * sin(12 * u + 3 * sin(t * 11)))

        v.grid(28, 96, cloth, "Silk", reverse=sign < 0)
        for u in [0.01, 0.968]:
            v.tube([cloth(u, k / 96) for k in range(97)], 0.0045, "Gold", 8)
        for t in [0, 0.66]:

            def trim(a, b):
                return cloth(0.103 + b * 0.186, t + 0.033 + 0.283 * a)

            filigree(v, trim, 4, 0.0026)

        # A pair of broad silver scrolls on the back echo the falling vapour.
        def vine(x, y):
            return cloth(x * 0.67 + 0.083, 0.69 + 0.286 * y) + 0.0024 * Y

        for phase in (0, 1):
            stroke = []
            for i in range(49):
                t = i / 48
                a = 0.34 + TAU * 0.85 * t
                r = 0.39 * (1 - 0.89 * t)
                stroke.append(vine(0.49 + r * cos(a), 0.23 + 0.49 * phase + 0.49 * r * sin(a)))
            v.tube(stroke, lambda t: 0.0026 + 0.0019 * sin(t * pi), "Gold", 7)
            v.bead(stroke[-1], 0.0058, "Gold", 10, 6)
        v.tube(
            [vine(0.80 + 0.085 * sin(2 * TAU * i / 48), 0.035 + 0.923 * i / 48) for i in range(49)],
            lambda t: 0.0027 + 0.0011 * sin(t * pi),
            "Gold",
            7,
        )
    direct_fit(v, body)
    v.bone = column_weights
    for s in (-1, 1):

        def tail(u, t):
            theta = s * (1.28 + 1.66 * u + 0.095 * sin(5 * t))
            r = 0.163 + 0.138 * smooth(0, 0.8, t) + 0.041 * t + 0.012 * sin(16 * u + 4 * t) * (0.51 + 0.49 * t)
            return V(
                (
                    r * sin(theta),
                    0.003 - r * 0.913 * cos(theta),
                    1.118 - (0.228 + 0.214 * u) * t + 0.026 * t * sin(TAU * u),
                )
            )

        v.grid(32, 22, tail, "Silk", reverse=s > 0)

        # Twin silver arabesques chase the hem from each side of the split.
        def arabesque(u, t):
            p = tail(0.14 + 0.799 * u, 0.718 + 0.19 * t)
            return p + 0.0017 * V((p.x, p.y, 0)).normalized()

        filigree(v, arabesque, 5, 0.0021)
        for side in (-1, 1):
            shaft = []
            for k in range(26):
                t = k / 25
                p = tail(0.70 + 0.103 * side * sin(t * pi), 0.275 + 0.445 * t)
                shaft.append(p + 0.0021 * V((p.x, p.y, 0)).normalized())
            v.tube(shaft, lambda t: 0.0024 + 0.00165 * sin(pi * t), "Gold", 6)
        for t in (0.923, 0.986):
            v.tube([tail(k / 48, t) for k in range(49)], 0.0033, "Gold", 7)
        for u in (0.003, 0.997):
            v.tube([tail(u, k / 28) for k in range(29)], 0.0029, "Gold", 7)
    v.make(arm)
