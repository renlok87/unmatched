"""Asymmetric, age-specific creases and exposed-skin variation in anatomical space."""

import numpy as np
from scipy.ndimage import gaussian_filter


def windswept(head, normal, rough, points, normals, mask, lm, noise, ss):
    """Modulate the native pore layer in the cheek, glabella and canthus regions."""
    centre = np.asarray(lm["eye_mid"], np.float32)
    roi = mask & (np.abs(points[..., 0]) < 0.089) & (np.abs(points[..., 2] - centre[2]) < 0.120)
    row, col = np.where(roi)
    p = points[row, col]
    raw = normals[row, col]
    unoccluded = (1.0 - ss(0.015, 0.068, p[:, 1] - centre[1])) * ss(0.35, -0.62, raw[:, 1])
    X, Y, Z = ((p - centre) * 1000.0).T
    x = np.abs(X)
    side = np.sign(X)
    a = noise(p, 86.0, 1217) - 0.49
    b = noise(p, 328.0, 681) - 0.5
    c = noise(p, 980.0, 231) - 0.5

    def fall(d):
        return np.exp(-d * d)

    def tri(d, scale):
        return fall(d / scale) * (0.78 + 0.23 * np.sin(1.2 * x + 0.4 * Z) + 0.29 * b + 0.18 * c)

    valleys = np.zeros_like(x)
    rolls = np.zeros_like(x)
    # Forehead, corrugator and fan-shaped lateral canthal lines.
    for i, z in enumerate((29.0, 36.8, 44.0, 53.5)):
        y = Z - z - 0.68 * np.sin(X * 0.25 + i * 0.54) - 1.8 * np.sin(X * 0.084 - i * 0.21) - 1.2 * a
        zone = fall(X / (39.0 - 2 * i))
        valleys += tri(y, 0.86) * zone * 0.69
        rolls += tri(y + 1.78, 1.58) * zone * 0.40
    furrow = x - (2.8 + 0.152 * Z + 0.7 * side + 0.55 * np.sin(Z * 0.23))
    valleys += tri(furrow, 1.49) * fall((Z - 18.0) / 13.0) * 1.35
    rolls += tri(furrow - 2.4, 2.45) * fall((Z - 16.0) / 11.0) * 0.84
    for j in range(4):
        crease = Z - (x - 48) * (0.16 * j - 0.38) + 1.88 * j + 0.5 * np.sin(1.4 * j + X * 0.42) + 0.96 * a
        zone = fall((x - 52.0 - 0.8 * j) / 8.0)
        valleys += tri(crease, 0.73) * zone * 0.83
        rolls += tri(crease - 0.89, 0.88) * zone * 0.60
    orbital = fall((x - 33.0) / 16.0)
    under = Z + 10.6 - ((x - 32.0) * 0.124) ** 2 + 0.6 * np.sin(X * 0.42) + 0.7 * a
    valleys += tri(under, 1.25) * orbital * 1.15
    valleys += tri(under + 4.2, 0.92) * orbital * 0.87
    rolls += tri(under - 1.2, 1.38) * orbital * 0.46
    crease = x - (19.0 - 0.53 * (Z + 44) + 0.91 * side + 0.41 * np.sin(Z * 0.22))
    valleys += tri(crease, 1.80) * fall((Z + 57.0) / 15.0) * 0.92
    rolls += tri(crease - 3.0, 2.6) * fall((Z + 56.0) / 14.0) * 0.76
    for i in range(3):
        # Oblique creases at the boundary of the cheek pad. Stagger the ends.
        f = Z + 18.5 + 4.6 * i - 0.42 * (x - 32.0) + 1.5 * a + 0.35 * np.sin(0.61 * X + 0.4 * i)
        extent = fall((x - 33.0 - 4.0 * i) / (18.0 - i * 3.0))
        valleys += tri(f, 0.73) * extent * (0.74 - 0.13 * i)
        rolls += tri(f + 0.97, 1.57) * extent * 0.51
    # Break the diffuse tone of the cheek planes and bridge. Keep the waterline clean.
    brow = fall((x - 29) / 23.0) * fall((Z - 8.2 - 0.18 * (x - 29.0)) / 5.5)
    cheek = fall((x - 44) / 18.0) * fall((Z + 23) / 14.0)
    flanks = fall((x - 42) / 20.0) * fall((Z + 39) / 19.0)
    arch = fall((x - 37) / 16.0) * fall((Z + 8) / 5.9)
    nose = fall((Z + 34) / 19.0) * fall(x / 16.0)
    freckle = ss(0.18, 0.37, b * 0.86 + c * 0.72 + a * 0.23)
    patch = 0.131 * a + 0.109 * b + 0.10 * c - 0.128 * freckle * (cheek + 0.22)
    # Warmer, deeper tan across the bridge and temples with slightly desaturated shadows.
    exposure = cheek * 0.75 + flanks * 0.42 + fall((Z - 8.0) / 62.0) * 0.26
    stubble_line = -58.5 + 37.0 * ss(0.022, 0.069, x * 0.001) + 6.6 * a + 2.4 * b
    growth = ss(-15.0, 10.0, stubble_line - Z) * ss(17.0, 37.0, x) * ss(-101.0, -46.0, Z)
    growth *= 0.46 + 0.53 * ss(0.31, 0.59, c + 0.54 * b + 0.04)
    tone = 1.0 + unoccluded * (
        patch
        + 0.098 * rolls
        - 0.269 * valleys
        - 0.31 * brow
        - 0.17 * arch
        - 0.17 * flanks
        + 0.054 * cheek
        - 0.094 * exposure
        - 0.40 * growth
    )
    tone = np.clip(tone, 0.27, 1.16)
    hue = np.array((0.022, -0.027, -0.049), np.float32)
    head[row, col] *= tone[:, None] * (1.0 + (unoccluded * (cheek + nose) * (0.7 + 2 * a))[:, None] * hue)
    rough[row, col] += (b * 0.095 + c * 0.07 + valleys * 0.12 - 0.042 * rolls) * unoccluded
    relief = np.zeros_like(rough)
    relief[row, col] = (rolls * 0.72 - 1.24 * valleys + 0.24 * b + 0.15 * c - 0.21 * growth) * unoccluded
    dv, du = np.gradient(gaussian_filter(relief, 0.84))
    n = normal * 2.0 - 1.0
    n[..., 0] -= 0.81 * du
    n[..., 1] -= 0.81 * dv
    normal[:] = 0.5 + 0.5 * n / np.maximum(1e-6, np.linalg.norm(n, axis=2, keepdims=True))
    return head, normal, rough


def work_worn_hands(diffuse, rough, normal, source, bones, noise, ss, nails, palms):
    """Wrinkles wrap around the actual finger joints in MetaHuman rest coordinates."""
    from scipy.spatial import cKDTree

    p = source["pos"]
    row, col = np.where(source["mask"] & (abs(p[..., 0]) > 0.411) & (p[..., 2] < 1.167))
    v = p[row, col]
    freckle = noise(v, 583.0, 401) - 0.50
    flush = noise(v, 93.0, 271) - 0.5
    ridge = noise(v, 311.0, 407) - 0.5
    fine = noise(v, 1280.0, 23) - 0.50
    ids = [k for k in bones if k.startswith(("index_0", "middle_0", "ring_0", "pinky_0", "thumb_0"))]
    if len(ids) != 30:
        raise ValueError(ids)
    start = np.array([bones[k][0] for k in ids])

    # The FBX leaf tails point along a local basis. The actual digit axis
    # passes through neighbouring joints, including in the inclined thumb.
    def direction(k):
        digit, n, side = k.split("_")
        first, second, last = (np.asarray(bones[f"{digit}_{i:02}_{side}"][0]) for i in (1, 2, 3))
        if n == "01":
            return second - first
        if n == "02":
            return last - first
        return last - second

    axis = np.array([direction(k) for k in ids])
    axis /= np.maximum(np.linalg.norm(axis, axis=1)[:, None], 1.0e-8)
    dist, nearest = cKDTree(start).query(v)
    t = (axis[nearest] * (v - start[nearest])).sum(1) * 1.0e3
    joint = np.exp(-np.square(dist / 0.022))
    mask = 1.0 - np.clip(nails[row, col], 0, 1)
    dorsal = 1.0 - np.clip(palms[row, col], 0, 1)
    # Asymmetric dorsal arcs, stronger broadening on the middle joint.
    across = np.sqrt(np.maximum(0.0, dist**2 * 1.0e6 - t * t))
    phase = t - 0.32 * (across - 10.0) + 1.49 * ridge + 0.74 * flush + 0.48 * fine
    center = joint * np.exp(-np.square(phase / 5.16))
    breakup = ss(-0.48, 0.47, 0.54 * ridge + 0.43 * flush + freckle + 0.043)
    crease = (
        (0.5 + 0.5 * np.cos(phase * 1.81 + 0.61 * freckle + 1.61 * flush)) ** 4 * center * (0.19 + 0.69 * breakup)
    )
    crease2 = (
        (0.5 + 0.5 * np.cos(phase * 0.94 + 1.04 * freckle + 1.37 * ridge)) ** 4 * center * (0.25 + 0.55 * breakup)
    )
    dry = ss(0.10, 0.445, freckle + ridge * 0.52 + flush * 0.5)
    sunspot = ss(0.22, 0.48, 0.59 * freckle + 0.70 * flush + 0.59 * fine)
    pad = np.exp(-np.square((phase - 4.6) / 4.8)) * joint * dorsal
    fold = joint * np.exp(-np.square((phase + 2.5) / 1.36)) * (0.21 + 0.61 * breakup)
    color = (
        1.0
        + (
            0.073 * flush
            + 0.041 * ridge
            + 0.031 * fine
            - 0.039 * dry
            - 0.186 * crease
            - 0.108 * crease2
            - 0.121 * joint
            - 0.089 * sunspot
            - 0.052
            + 0.108 * pad
            - 0.112 * fold
        )
        * mask
    )
    warmth = np.array([0.089, -0.026, -0.071], np.float32)[None, :] * joint[:, None] * mask[:, None]
    diffuse[row, col] *= color[:, None] * (1.0 + warmth)
    # Add the small highlight just inside each nail wall without displacing the digit.
    rim = gaussian_filter(nails, 1.3)
    half_moon = ss(0.20, 0.59, rim) * (1.0 - ss(0.64, 0.94, rim))
    ungual = ss(0.32, 0.85, rim) * nails
    diffuse[row, col] *= (
        1.0 - 0.15 * half_moon[row, col, None] + ungual[row, col, None] * (0.040 + 0.048 * fine[:, None])
    )
    diffuse[row, col] *= 1.0 + (ungual[row, col])[:, None] * np.array([0.02, -0.014, -0.006], np.float32)

    rough[row, col] += (0.072 * dry + 0.081 * ridge - 0.108 * joint + 0.17 * crease) * mask
    h = np.zeros_like(rough)
    h[row, col] = (
        0.053 * fine + 0.061 * ridge - 0.83 * crease - 0.41 * crease2 - 0.047 * dry + 0.84 * pad - 0.83 * fold
    ) * mask
    h += 0.264 * ungual - 0.137 * half_moon
    dv, du = np.gradient(gaussian_filter(h, 0.60))
    n = normal * 2.0 - 1.0
    n[..., 0] -= 0.9 * du
    n[..., 1] -= 0.9 * dv
    normal[:] = 0.5 + 0.5 * n / np.maximum(1e-6, np.linalg.norm(n, axis=2, keepdims=True))
