"""Shape fields shared by MetaHuman skinned vertices, shoulder joints and the sculpt bake."""

import numpy as np


def fade(lo, hi, x):
    t = np.clip((x - lo) / (hi - lo), 0, 1)
    return (3 - 2 * t) * t * t


def gaussian(x, w):
    return np.exp(-np.square(x / w))


def posture(points):
    """Fit Bruce's sagittal outline. Apply exactly the same map to both sides of the neck weld."""
    pts = points.copy()
    x, y, z = points.T
    a = np.abs(x)
    g = gaussian
    # The stock muscular solve placed the upper back 167 mm behind the origin at T5.
    # The section curves around the rib cage and recedes into the base of the neck.
    ribs = g(z - 1.328, 0.163) * fade(1.476, 1.426, z) * fade(0.304, 0.181, a)
    pts[:, 1] -= 0.054 * ribs * fade(0.005, 0.165, y)
    # Incline the posterior trapezius and take some height out of the shoulder cap.
    slope = fade(0.046, 0.168, a) * fade(0.345, 0.207, a)
    pts[:, 2] -= 0.0175 * slope * g(z - 1.402, 0.128)
    pts[:, 2] -= 0.0105 * fade(0.043, 0.123, y) * g(z - 1.436, 0.097) * fade(0.211, 0.125, a)
    # Tuck the rear axillary line in and add the sweep of the external oblique.
    pts[:, 0] -= np.sign(x) * 0.0055 * g(a - 0.169, 0.054) * g(z - 1.312, 0.087) * fade(-0.014, 0.105, y)
    pts[:, 0] += np.sign(x) * 0.0074 * g(a - 0.118, 0.058) * g(z - 1.064, 0.105) * fade(0, 0.069, a)
    # Lengthen the pec into a lean lower border instead of hollowing the ribs below it.
    pts[:, 1] -= 0.023 * g(z - 1.282, 0.071) * g(a - 0.062, 0.111) * fade(-0.038, -0.083, y)
    pts[:, 1] += 0.0057 * g(z - 1.133, 0.091) * g(a, 0.119) * fade(-0.043, -0.107, y)
    # The front of the native clavicle rolls back under the throat. Turn
    # this section into a rising slope so it remains continuous from the
    # board camera and as the head drops. The weld is below this patch.
    hollow = fade(1.378, 1.397, z) * fade(1.446, 1.410, z)
    hollow *= fade(-0.018, -0.050, y) * fade(0.162, 0.079, a)
    slope = 0.0108 * np.tanh((y + 0.080) / 0.026)
    notch = 0.0029 * g(a, 0.018) * g(y + 0.078, 0.026)
    pts[:, 2] += hollow * (slope - notch)
    pts[:, 1] -= 0.00175 * hollow * g(a - 0.022 - 0.45 * (z - 1.384), 0.012)
    return pts


def abdomen(x, v):
    """Individual bellies and curved tendinous inscriptions, lengths in metres."""
    g = gaussian
    left = np.tanh(58 * x)
    axis = 0.0026 * np.sin(11.4 * v + 0.8) + 0.0018 * np.sin(21.66 * v + 1.1)
    a = np.abs(x - axis)
    offset = a - 0.035
    fullness = np.zeros_like(x)
    furrow = np.zeros_like(x)
    # The top pair follows the costal arch. The low pair is longer below the last inscription.
    for i, (level, tilt, arch, length, width, volume) in enumerate(
        (
            (0.584, 0.90, 6.9, 0.057, 0.033, 0.0051),
            (0.472, -0.29, 8.3, 0.054, 0.034, 0.0062),
            (0.352, 0.37, -2.8, 0.081, 0.029, 0.0045),
        )
    ):
        dy = v - level + (tilt + 0.195 * left) * offset + arch * offset**2 + (0.018, -0.009, -0.004)[i] * left
        cx = (0.036, 0.037, 0.032)[i] + (0.0024, -0.0018, 0.0022)[i] * left
        band = g(a - cx, width + 0.0024 * left)
        fullness += volume * band * g(dy, length + 0.0031 * left) * (1 + left * 0.066 * (-1) ** i)
        if i < 2:
            line = dy + 0.054 + (0.46 - tilt * 0.79) * offset - 0.006 * np.sin(67 * x + 3 * i)
            furrow += 0.00158 * g(line, 0.012 + 0.004 * left * (-1) ** i) * g(a - cx, 0.028)
    centre = g(a, 0.0065 + 0.0025 * np.cos(12.5 * v)) * g(v - 0.45, 0.189)
    outer = g(a - 0.068 - 0.05 * (v - 0.415) + 0.003 * np.sin(18 * v + left), 0.009) * g(v - 0.451, 0.174)
    adonis = g(a - 0.067 - 0.133 * (v - 0.167), 0.016) * g(v - 0.279, 0.185)
    fullness += 0.0036 * adonis + 0.0017 * g(a - 0.108, 0.031) * g(v - 0.46, 0.12)
    furrow += 0.00178 * centre + 0.00144 * outer
    furrow += 0.0033 * g(a - 0.001, 0.007) * g(v - 0.316, 0.015)
    return fullness, furrow


def shape_trunk(points, normal, hip, shoulder):
    """Primary spatial forms on the welded low mesh, before any bake or garment fitting."""
    x, y, z = points.T
    a = abs(x)
    v = (z - hip) / (shoulder - hip)
    g = gaussian
    full, lines = abdomen(x, v)
    front = fade(0.004, -0.084, y)
    pec = 0.0053 * g(a - 0.079, 0.064) * g(v - 0.816, 0.118) - 0.0021 * g(a, 0.011) * g(v - 0.785, 0.124)
    d = front * (0.64 * full - 0.41 * lines + pec)
    lat = 0.0064 * g(a - 0.119 - 0.086 * (v - 0.642), 0.041) * g(v - 0.674, 0.189)
    lat -= 0.0022 * g(a - 0.082 - 0.129 * (v - 0.639), 0.014) * g(v - 0.698, 0.157)
    d += fade(-0.006, 0.059, y) * lat
    mask = fade(0.17, 0.283, v) * fade(1.028, 0.914, v) * fade(0.182, 0.152, a)
    return points + normal * (mask * d)[:, None]


def release_creases(points, groups, triangles):
    """Spread the bend across native skin rings. Avoid collapsing the inside of a hinge."""
    from scipy.sparse import coo_matrix, diags

    xyz = np.asarray(points, dtype=np.float64).copy()
    w = np.asarray(groups, dtype=np.float64).copy()
    x, y, z = xyz.T
    a = np.abs(x)

    def band(x0, y0, z0, dx, dy, dz):
        return np.exp(-(((a - x0) / dx) ** 2) - ((y - y0) / dy) ** 2 - ((z - z0) / dz) ** 2)

    # Unroll the opposed axillary folds and the short turn under the pectoral.
    # The deltoid cap, external oblique and abdominal relief stay out of this field.
    axilla = np.maximum.reduce(
        (
            0.48 * band(0.186, 0.038, 1.246, 0.042, 0.052, 0.042),
            0.92 * band(0.184, -0.044, 1.28, 0.051, 0.051, 0.050),
            0.17 * band(0.085, -0.098, 1.25, 0.038, 0.038, 0.030),
        )
    )
    # Inside the elbow the sleeve compresses a different amount from the skin.
    # Correct the clavicle/upper arm and forearm blending on the body only.
    elbow = band(0.330, -0.026, 1.155, 0.073, 0.051, 0.068)
    # Share bending through the first finger joints without changing their rest shape.
    knuckles = band(0.521, -0.211, 0.887, 0.015, 0.033, 0.021)
    n = len(x)
    u, v = np.concatenate([triangles[:, pair] for pair in ((0, 1), (1, 2), (2, 0))]).T
    adj = coo_matrix((np.ones(len(u)), (u, v)), shape=(n, n)).tocsr()
    adj = adj + adj.T
    adj.data.fill(1.0)
    adj = (diags(1 / np.maximum(1, adj.sum(axis=1).A1)) @ adj).tocsr()
    for field, strength, shell_steps, skin_steps in (
        (axilla, 0.82, 41, 32),
        (elbow, 0.84, 4, 148),
        (knuckles, 0.82, 0, 10),
    ):
        ids = np.flatnonzero(field > 0.001)
        hood = adj[ids, :]
        amount = (strength * field[ids])[:, None]
        influences = np.flatnonzero(np.any(w[np.unique(hood.indices)], axis=0))
        local = w[:, influences].copy()
        for values, steps in ((xyz, shell_steps), (local, skin_steps)):
            for _ in range(steps):
                values[ids] += amount * (hood @ values - values[ids])
        w[:, influences] = local
    return xyz, w


def hand_relief(points, joints, detail=False):
    """Metacarpal ridges, extensor sheaths and the knuckle pads in the native open hand."""
    region = (abs(points[:, 0]) > 0.409) & (points[:, 2] > 0.768) & (points[:, 2] < 1.081)
    p = points[region].copy()
    p[:, 0] = abs(p[:, 0])
    g = gaussian

    def joint(name):
        return np.asarray(joints[name + "_l"], dtype=np.float32)

    def axis(v):
        return v / np.linalg.norm(v)

    wrist = joint("hand")
    back = axis(np.cross(joint("index_01") - joint("pinky_01"), joint("middle_02") - joint("middle_01")))
    d = np.zeros(len(p), dtype=np.float32)
    for i, digit in enumerate(("index", "middle", "ring", "pinky", "thumb")):
        a, b, c = (joint(digit + suffix) for suffix in ("_01", "_02", "_03"))
        if digit != "thumb":
            start = wrist + (a - joint("middle_01")) * 0.17
            ray = a - start
            t = (p - start) @ ray / (ray @ ray)
            q = p - start - t[:, None] * ray
            across = q @ axis(np.cross(back, ray)) - 0.0016 * np.sin(t * 5.1 + 0.92 * i)
            dorsal = fade(0.003, 0.012, q @ back) * fade(0.055, 0.033, np.linalg.norm(q, axis=1))
            tendon = dorsal * fade(-0.22, 0.31, t) * fade(1.08, 0.94, t)
            if detail:
                d += tendon * (0.00104 * g(across, 0.0029) - 0.00043 * g(abs(across) - 0.005, 0.002))
            else:
                d += tendon * (0.00118 * g(across, 0.0056) - 0.00042 * g(across - 0.009, 0.0045))
        for j, (here, tangent) in enumerate(((a, b - a), (b, c - a), (c, c - b))):
            if digit == "thumb" and j == 0:
                continue
            v = axis(tangent)
            sideways = axis(np.cross(back, v))
            outward = np.cross(v, sideways)
            delta = p - here
            x, y, z = delta @ sideways, delta @ outward, delta @ v
            span = (0.0108, 0.0083, 0.0066)[j] * (0.86 if i == 3 else 1.0)
            gate = g(x, span) * fade(0.025 if not j else 0.017, 0.013 if not j else 0.010, abs(y))
            dorsal = fade(0.0008, 0.0059, y) * gate
            if detail:
                wrinkle = z + 19.0 * x**2 + 0.00062 * np.sin(375 * x + i)
                d += dorsal * (
                    0.00068 * g(z + 0.002, 0.005)
                    - 0.00067 * g(wrinkle - 0.0014, 0.0012)
                    - 0.00042 * g(wrinkle + 0.002, 0.0011)
                )
            else:
                d += dorsal * (0.0026, 0.00146, 0.00084)[j] * g(z + 0.002, 1.02 * span)
                # Concavity above the proximal phalanx breaks the cylindrical profile.
                d -= (0.00074, 0.00057, 0.00029)[j] * gate * g(z - (0.018, 0.012, 0.008)[j], span)
    height = np.zeros(len(points), dtype=np.float32)
    height[region] = np.clip(d, -0.0012, 0.0016 if detail else 0.0030)
    return height
