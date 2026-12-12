"""Hero-only kinetic contact rosette, trails and glowing ash fragments. No external FX content."""

import math
import random
from mathutils import Vector
from needlework import Shell, TAU
from studio import UP, X, FRONT, preview_material


def combat_meshes():
    rng = random.Random(1967)
    gold = preview_material("Heat", color="#F09C26")
    ivory = preview_material("Spark", color="#FFF5BC")
    impact = Shell()
    for j in range(43):
        a = j * TAU / 43 + rng.uniform(-0.064, 0.064)
        ray = UP * math.cos(a) + X * math.sin(a)
        axis = (ray + FRONT * rng.uniform(-0.84, 1.3)).normalized()
        start = axis * rng.uniform(0.012, 0.066) + FRONT * 0.028
        length = rng.uniform(0.081, 0.209) * (0.50 if j % 2 else 0.98)
        direction = FRONT * rng.uniform(-0.19, 0.18)
        pts = [start + (axis + direction * (t * t)) * t * length for t in [0, 0.14, 0.4, 0.7, 1]]
        radius = rng.uniform(0.0024, 0.0095)
        impact.cord(pts, lambda t: radius * (1.01 - t) ** 1.49, j % 2, None, 5)
    # Short concentric pressure fronts and a small high-temperature core.
    impact.button(FRONT * 0.047, (0.038, 0.012, 0.038), 1, None, 21)
    for j in range(5):
        line = []
        for k in range(51):
            t = k / 50
            a = j * 2.48 + t * (2.48 + 0.42 * j)
            radius = 0.065 + 0.016 * j + 0.021 * t
            line.append(
                (UP * math.sin(a) + X * math.cos(a)) * radius + FRONT * (0.047 + 0.021 * t - 0.008 * j)
            )
        impact.cord(line, lambda t: 0.0006 + 0.007 * math.sin(math.pi * t) ** 1.4, j % 2, None, 6)
    for j in range(71):
        theta = rng.uniform(0, TAU)
        ray = (UP * math.sin(theta) + X * math.cos(theta) + FRONT * rng.uniform(-0.76, 0.94)).normalized()
        start = ray * rng.uniform(0.132, 0.257) + FRONT * 0.047
        length = rng.uniform(0.004, 0.029)
        impact.cord([start, start + ray * length], rng.uniform(0.00095, 0.0029), 1 if j % 4 else 0, None, 4)
    # Curved pressure front in the knuckle frame. Distinct short arcs overlap but never run
    # through the hand, even in the foreshortened board view.
    for j in range(17):
        line = []
        offset = rng.uniform(0, TAU)
        phase = rng.uniform(0.95, 1.46)
        for k in range(21):
            t = k / 20
            a = offset + 0.17 * t + 0.043 * math.sin(6 * t + j)
            r = 0.138 * math.sin(t * phase) + 0.002 * math.sin(15 * t + j)
            line.append(
                (UP * math.sin(a) + X * math.cos(a)) * r + FRONT * (0.124 * math.cos(t * phase) - 0.008)
            )
        impact.cord(line, lambda t: 0.0028 * (1.04 - t) ** 1.32, j % 2, None, 5)
    for j in range(9):
        a = j * TAU / 9
        line = []
        for k in range(19):
            t = k / 18
            line.append(
                (UP * math.sin(a + 0.94 * t) + X * math.cos(a + 0.94 * t)) * (0.052 + 0.042 * t)
                - FRONT * (0.051 + t * (0.21 + 0.03 * (j % 5)))
            )
        impact.cord(line, lambda t: 0.0054 * (1.03 - t) ** 1.46, 0, None, 6)
    ash = Shell()
    for j in range(245):
        angle = rng.uniform(0, TAU)
        altitude = (rng.random() ** 1.13) * 0.94 if j > 106 else rng.uniform(0.003, 0.019)
        radius = rng.uniform(0.073, 0.50) if j <= 106 else rng.uniform(0.075, 0.348)
        p = Vector((math.cos(angle) * radius, math.sin(angle) * radius, altitude + 0.21))
        half = rng.uniform(0.0015, 0.006)
        velocity = Vector(
            (
                rng.uniform(-0.006, 0.006),
                rng.uniform(-0.008, 0.008),
                0.002 if j <= 106 else rng.uniform(0.004, 0.019),
            )
        )
        ash.cord([p, p + velocity], lambda t: half * (1.0 - t), 0 if j % 4 else 1, None, 4)
    for j in range(14):
        a = rng.uniform(0, TAU)
        radius = rng.uniform(0.095, 0.29)
        line = []
        for k in range(18):
            u = a + k * 0.048
            r = radius + 0.004 * math.sin(k + j)
            line.append(Vector((math.cos(u) * r, math.sin(u) * r, 0.213 + 0.002 * math.cos(k))))
        ash.cord(line, 0.0024, 0, None, 4)
    return [
        impact.finish("SM_BruceLee_Impact", [gold, ivory]),
        ash.finish("SM_BruceLee_Embers", [gold, ivory]),
    ]
