"""Knit under compression. Curved ridges, lateral pulls and troughs in the tailoring space."""

import numpy as np
from anatomy import fade, gaussian as g


def fold(h, w):
    return g(h, w) - 0.57 * g(h + w * 1.37, w * 0.83) - 0.21 * g(h - 1.65 * w, 1.26 * w)


def sleeve(x, y, z, axis, dist, upper):
    # Work around the sleeve. The inside of the elbow compresses, while the
    # opposite face stretches over the point, so no ridge encircles the arm.
    side = np.sign(x)
    dy = y - axis
    a = np.abs(x)
    bicep = a - 0.245
    inner = fade(0.043, -0.029, dy)
    bend = dist + 0.007 * np.sin(30 * x + 24 * z) + 0.005 * side
    pleats = (
        0.0086 * fold(bend - 0.063 + 0.21 * dy, 0.0095) * (0.79 - 0.41 * inner)
        + 0.0064 * fold(bend - 0.038 - 0.47 * dy, 0.011) * (0.52 + 0.38 * inner)
        + 0.0078 * fold(bend - 0.009 + 0.72 * dy, 0.012) * (0.29 + 0.69 * inner)
        + 0.0056 * fold(bend + 0.034 + 0.19 * dy, 0.012) * fade(0.306, 0.374, a)
        + 0.0049 * fold(upper - 0.226 - 0.24 * dy - 0.012 * side, 0.013) * (0.9 - 0.72 * inner)
        + 0.0059 * fold(upper - 0.179 + 0.65 * dy, 0.014) * (0.26 + 0.74 * inner)
        + 0.0036 * fold(upper - 0.154 + 0.33 * dy, 0.011) * (0.31 + 0.61 * inner)
    )
    pull = 0.0038 * fold(bicep + 0.53 * (z - 1.352) - 0.008 * side, 0.012) * g(z - 1.341, 0.075)
    roll = 0.0049 * g(dist - 0.087, 0.011) + 0.0018 * g(dist - 0.099, 0.005)
    return 0.0106 + pull + pleats + roll


def panel(x, y, z):
    a = np.abs(x)
    side = np.sign(x)
    front = fade(0.009, -0.073, y)
    rear = fade(-0.009, 0.064, y)
    # Pectoral tension, raglan yoke and a short seam directly above each armpit.
    d = a - 0.11
    apron = 0.0049 * fold(z - 1.324 - 0.76 * d + 0.007 * side, 0.012) * g(d - 0.018, 0.05)
    apron += 0.0046 * fold(z - 1.289 - 0.99 * d + 0.013 * side, 0.010) * g(d - 0.019, 0.041)
    apron += 0.0033 * fold(z - 1.239 - 0.48 * d - 0.007 * np.cos(35 * x), 0.013) * g(d, 0.054)
    apron += 0.0024 * fold(z - 1.206 + 0.23 * d + 0.009 * side, 0.010) * g(d + 0.037, 0.044)
    apron += 0.0035 * fold(z - 1.355 + 0.39 * d + 0.009 * np.sin(52 * x), 0.011) * g(d + 0.074, 0.054)
    # The raised right elbow draws two long bias folds across the flank. The
    # dropped left elbow compresses the opposite seam into shorter, broken rolls.
    # Use signed x for every stroke, including the paths across the spine.
    for i, (level, cx, slope, curve, width, amp, span) in enumerate(
        (
            (1.198, -0.086, -0.65, 1.39, 0.017, 0.0057, 0.083),
            (1.139, -0.075, -0.59, 1.21, 0.014, 0.0073, 0.098),
            (1.099, -0.113, -0.31, 0.87, 0.009, 0.0044, 0.038),
            (1.049, -0.068, 0.12, -2.23, 0.014, 0.0043, 0.073),
            (1.109, -0.052, 0.31, -1.16, 0.009, 0.0031, 0.045),
            (1.013, -0.067, -0.19, -0.65, 0.012, 0.0081, 0.093),
            (1.217, 0.066, 0.062, -1.96, 0.014, 0.0039, 0.062),
            (1.160, 0.092, 0.056, -2.37, 0.018, 0.0062, 0.052),
            (1.119, 0.048, -0.44, 1.75, 0.014, 0.0078, 0.083),
            (1.098, 0.114, -0.14, 1.35, 0.008, 0.0042, 0.029),
            (1.063, 0.090, 0.48, -1.38, 0.013, 0.0064, 0.064),
            (1.015, 0.112, 0.29, -2.19, 0.008, 0.0052, 0.028),
            (0.995, 0.049, 0.12, 0.86, 0.011, 0.0043, 0.071),
        )
    ):
        u = x - cx
        h = z - level - slope * u - curve * u * u - 0.0054 * np.cos(u * 42 + i * 5.47)
        apron += amp * fold(h, width) * g(u, span)
    back = 0.0048 * fold(z - 1.274 + 0.54 * d, 0.013) * g(d - 0.023, 0.05)
    back += 0.0049 * fold(z - 1.331 + 0.92 * d + 0.019 * side, 0.012) * g(d - 0.018, 0.055)
    for j, (h, offset, slope, width, depth, spread) in enumerate(
        (
            (1.204, 0.081, 0.66, 0.015, 0.0057, 0.084),
            (1.137, 0.061, 0.48, 0.014, 0.0058, 0.062),
            (1.116, 0.097, 0.09, 0.009, 0.0047, 0.050),
            (1.165, -0.073, -0.48, 0.016, 0.0048, 0.052),
            (1.213, -0.119, -0.57, 0.012, 0.0054, 0.068),
            (1.092, -0.057, -0.31, 0.013, 0.0062, 0.133),
            (1.032, -0.018, 0.35, 0.014, 0.0051, 0.119),
            (1.077, 0.104, -0.48, 0.015, 0.0071, 0.048),
        )
    ):
        ht = z - h - (x - offset) * slope - 0.011 * np.sin(33 * x + j * 1.31)
        back += depth * fold(ht, width) * g(x - offset, spread)
    return (apron * front * fade(0.003, 0.027, a) + back * rear) * fade(0.195, 0.159, a)


def thigh(x, y, z):
    a = abs(x)
    side = np.sign(x)
    offset = a - 0.085
    front = fade(-0.003, -0.054, y)
    back = fade(-0.01, 0.04, y)
    diagonal = 0.0077 * fold(z - 0.832 - 0.56 * offset - 0.014 * side, 0.013) * g(offset, 0.064)
    diagonal += 0.0063 * fold(z - 0.798 - 0.65 * offset - 0.009 * side, 0.011) * g(offset - 0.002, 0.053)
    diagonal += (
        0.0058 * fold(z - 0.765 - 0.19 * offset - 0.006 * np.cos(42 * x), 0.014) * g(offset - 0.027, 0.056)
    )
    diagonal += 0.0061 * fold(z - 0.678 + 0.68 * offset - 0.018 * side, 0.014) * g(offset - 0.031, 0.043)
    diagonal += 0.0067 * fold(z - 0.609 + 0.95 * offset + 0.008 * side, 0.012) * g(offset - 0.057, 0.056)
    diagonal += 0.0057 * fold(z - 0.547 - 1.25 * offset + 0.024 * side, 0.013) * g(offset + 0.031, 0.050)
    gather = 0.0046 * fold(z - 0.738 + 0.61 * offset, 0.012) * g(offset, 0.058)
    gather += 0.0057 * fold(z - 0.648 - 0.76 * offset + 0.027 * side, 0.016) * g(offset - 0.005, 0.047)
    gather += 0.0064 * fold(z - 0.518 + 0.71 * offset + 0.01 * np.cos(16 * x), 0.012) * g(offset, 0.059)
    diagonal += 0.0038 * fold(z - 0.915 - 0.39 * offset - 0.012 * side, 0.011) * g(offset, 0.065)
    # Vary the final width of the two small folds twisting around each shin.
    calf = 0.0069 * fold(z - 0.316 - 0.93 * (a - 0.127) + 0.031 * side, 0.013) * g(a - 0.116, 0.068)
    calf += 0.0074 * fold(z - 0.277 + 0.77 * (a - 0.122) - 0.017 * side, 0.012) * g(a - 0.143, 0.056)
    calf += 0.0068 * fold(z - 0.22 - 0.47 * (a - 0.09) - 0.019 * side, 0.011) * g(a - 0.097, 0.036)
    return front * diagonal + back * gather + calf * (0.35 + 0.65 * front)


def hip_pull(x, y, z):
    """Knit stretched diagonally across the hips, before the live clearance pass."""
    tension = np.zeros_like(x)
    # The forward thigh pushes up into the waistband, the other leg
    # draws longer lines down and out to the side tape.
    for i, (cx, cz, slope, bend, length, depth, radius) in enumerate(
        (
            (-0.100, 0.890, -0.53, 1.35, 0.078, 0.0060, 0.012),
            (-0.078, 0.844, -0.74, 1.19, 0.070, 0.0066, 0.014),
            (-0.119, 0.836, -0.23, 1.76, 0.044, 0.0041, 0.009),
            (-0.082, 0.783, -0.61, -0.78, 0.064, 0.0052, 0.012),
            (-0.104, 0.735, 0.53, 0.29, 0.053, 0.0031, 0.016),
            (-0.116, 0.679, 0.82, -0.84, 0.049, 0.0035, 0.011),
            (0.092, 0.866, 0.86, -0.85, 0.083, 0.0064, 0.016),
            (0.108, 0.847, 0.45, -1.37, 0.069, 0.0040, 0.011),
            (0.079, 0.777, 0.63, 1.56, 0.071, 0.0066, 0.013),
            (0.131, 0.743, -0.91, 0.71, 0.044, 0.0046, 0.013),
            (0.090, 0.714, -1.22, -1.68, 0.059, 0.0035, 0.015),
        )
    ):
        u = x - cx
        line = z - cz - slope * u - bend * u * u + 0.0037 * np.sin(i * 1.52 + 38 * x + 17 * y)
        tension += depth * fold(line, radius) * g(u, length)
    return tension * fade(-0.068, -0.126, y) * fade(0.009, 0.049, abs(x)) * fade(0.951, 0.922, z)
