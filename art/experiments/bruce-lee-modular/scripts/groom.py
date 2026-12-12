"""Layered fringe, sideburns, brows and upper lashes from an evaluated Blender Essentials groom."""

import math
import random
from pathlib import Path
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from PIL import Image, ImageDraw, ImageFilter

from studio import (
    UP,
    FRONT,
    WORK,
    SPEC,
    SIDES,
    mesh,
    select_faces,
    uv2,
    bind,
    check,
    ease,
    save_png,
    preview_material,
    write_json,
    digest,
)

N = 2048
COLUMNS = 8


def atlas():
    """Eight clumps share an atlas with individually tapered, striated fibres."""
    rng = random.Random(1972)
    image = Image.new("L", (N, N))
    alpha = Image.new("L", (N, N))
    strands, solid = ImageDraw.Draw(image), ImageDraw.Draw(alpha)
    w = N // COLUMNS
    for col in range(COLUMNS):
        for _ in range([212, 175, 165, 129, 115, 86, 56, 24][col]):
            dx = rng.uniform(-0.46, 0.46)
            phase = rng.uniform(0, math.tau)
            curve = rng.uniform(-0.048, 0.048)
            width = rng.uniform(1.7, 5.3)
            end = min(0.995, rng.uniform(0.78, 1.045) - dx * dx * 0.20)
            # Broad central glints and deeper channels separate the larger locks.
            val = rng.uniform(23, 65) * (0.73, 0.86, 1.04, 1.31, 1.18, 1.44, 1.22, 1.09)[col]
            val *= 0.77 + 0.31 * math.exp(-((dx / 0.316) ** 2))
            previous = None
            for j in range(45):
                t = end * j / 44
                taper = 1 - ease(0.54, 1, t) * (0.42 if col < 5 else 0.13)
                offset = dx * taper + curve * math.sin(math.pi * t) + 0.009 * math.sin(12 * t + phase)
                pt = (w * (col + 0.5 + offset), N * (1 - t))
                if previous:
                    light = 0.78 + 0.18 * math.cos(8 * t + phase) + 0.27 * math.sin(3.9 * t)
                    light += 0.365 * math.exp(-(((t - 0.54 + 0.14 * dx) / 0.121) ** 2))
                    a = round(255 * ease(end, end - 0.095, t) * (0.15 + 0.85 * ease(0, 0.105, t)))
                    thickness = max(1, round(width * (1 - 0.8 * t)))
                    solid.line((previous, pt), fill=a, width=thickness)
                    strands.line((previous, pt), fill=int(val * light), width=thickness)
                previous = pt
    a = np.asarray(alpha.filter(ImageFilter.GaussianBlur(0.57)), np.float32) / 255
    v = np.asarray(image.filter(ImageFilter.GaussianBlur(0.66)), np.float32) / 255
    v = np.clip(v + 0.023, 0.026, 0.389)
    save_png("Hair_BC", np.dstack((v, v * 0.935, v * 0.91, a)))
    save_png("Hair_Opacity", a)
    # Sample the local density of the strand atlas. Occlusion is strongest
    # at the roots and in the channels between densely packed fibres.
    from scipy.ndimage import gaussian_filter

    root = np.linspace(0.0, 1.0, N, dtype=np.float32)[:, None]
    density = gaussian_filter(a, (8.5, 3.4))
    channels = np.maximum(0.0, gaussian_filter(v, (6.0, 2.1)) - v)
    save_png("Hair_AO", np.clip(1 - (0.11 + 0.24 * root) * density - 0.45 * channels, 0.55, 1))
    dx = np.gradient(v, axis=1)
    save_png("Hair_Normal_DX", np.dstack((0.5 + dx * 1.3, 0.5 + np.gradient(v, axis=0), 1 - abs(dx) * 0.26)))
    save_png("Hair_Roughness", np.clip(0.72 - 0.99 * v, 0.42, 0.82))


def guides(emitter):
    path = Path(SPEC["hair_library"]["asset_blend"])
    nodes = ["Generate Hair Curves", "Curl Hair Curves", "Frizz Hair Curves"]
    with bpy.data.libraries.load(str(path), link=False) as (source, destination):
        check(set(nodes).issubset(source.node_groups), "Blender Essentials hair library required")
        destination.node_groups = nodes.copy()
    curves = bpy.data.hair_curves.new("BruceLee_Guides")
    obj = bpy.data.objects.new(curves.name, curves)
    bpy.context.scene.collection.objects.link(obj)
    curves.surface = emitter
    tree = bpy.data.node_groups.new("BruceLee_LayeredCut", "GeometryNodeTree")
    tree.use_fake_user = True
    for mode in ("INPUT", "OUTPUT"):
        tree.interface.new_socket("Geometry", in_out=mode, socket_type="NodeSocketGeometry")
    geo = tree.nodes.new("GeometryNodeObjectInfo")
    geo.inputs["Object"].default_value = emitter
    previous = geo.outputs["Geometry"]
    controls = [
        {
            "Surface Source": "Input",
            "Hair Length": 0.099,
            "Control Points": 9,
            "Density": 67500.0,
            "Seed": 73,
        },
        {"Factor": 0.53, "Radius": 0.009, "Frequency": 0.66, "Seed": 72},
        {"Factor": 0.24, "Distance": 0.0018, "Seed": 71},
    ]
    for i, name in enumerate(nodes):
        group = tree.nodes.new("GeometryNodeGroup")
        group.location = (250 + 250 * i, 0)
        group.node_tree = bpy.data.node_groups[name]
        tree.links.new(previous, group.inputs["Hair Surface" if not i else "Geometry"])
        for key, val in controls[i].items():
            group.inputs[key].default_value = val
        previous = group.outputs[0]
    out = tree.nodes.new("NodeGroupOutput")
    out.location = (1050, 0)
    tree.links.new(previous, out.inputs["Geometry"])
    obj.modifiers.new("Essentials hair stack", "NODES").node_group = tree
    bpy.context.view_layer.update()
    ev = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    pts = [Vector(p.vector) for p in ev.attributes["position"].data]
    lines = [pts[c.first_point_index : c.first_point_index + c.points_length] for c in ev.curves]
    check(len(lines) > 500 and len(lines[0]) >= 5, "Insufficient evaluated procedural curves")
    write_json(
        WORK / "groom.json",
        {
            "library": path.name,
            "sha256": digest(path),
            "stack": nodes,
            "inputs": controls,
            "evaluated_guides": len(lines),
            "points": len(pts),
        },
    )
    for o in (obj, emitter):
        o.hide_render = True
        o.hide_set(True)
    return lines


class Cards:
    def __init__(self):
        self.pts, self.faces, self.slots, self.uvs = [], [], [], []
        self.count = [0, 0, 0, 0]
        self.facial = set()
        self.locks = []

    def soft_edges(self, eye):
        # Carry fine strands over the crest of selected locks. Follow the
        # corrected ribbon in 3D so roots never lift outside the underlying hair.
        rng = random.Random(23971)
        before = self.count[0]
        for start, count in tuple(self.locks):
            band = self.pts[start : start + count * 3]
            mid = band[(count // 2) * 3 + 1] - eye
            tip = band[-2] - eye
            if mid.z < 0.024 or tip.z < -0.012 or count < 10:
                continue
            fringe = tip.y < -0.013 and tip.z < 0.045
            if rng.random() > (0.52 if fringe else 0.122):
                continue
            curl = rng.uniform(0.8, 2.7)
            amplitude = rng.uniform(0.0018, 0.0042)
            side = rng.choice((-1, 1))
            roll = rng.uniform(0.72, 1.43)
            line, planes = [], []
            for j in range(count):
                left, p, right = band[j * 3 : j * 3 + 3]
                u = j / (count - 1)
                n = (p - (left + right) * 0.5).normalized()
                direction = (right - left).normalized()
                width = min((right - left).length, 0.008)
                arc = math.sin(math.pi * u)
                lift = amplitude * arc**1.3 - 0.0012 * ease(0.32, 0, u)
                offset = width * 0.36 + 0.00155 * math.sin(curl * math.pi * u) * arc
                if fringe:
                    # Fan a handful of finer tapered ends around each tuft.
                    offset += ease(0.65, 1.0, u) * 0.0035
                    lift += 0.00075 * ease(0.58, 1, u)
                line.append(p + n * lift + direction * offset * roll * side)
                planes.append((n + direction * (0.32 * side * arc)).normalized())
            self.ribbon(
                line, planes, rng.uniform(0.00063, 0.00143), rng.randrange(1, 5), tip=0.09, camber=0.16
            )
        return self.count[0] - before

    def ribbon(self, line, planes, width, column, slot=0, tip=0.21, camber=0.13):
        self.count[slot] += 1
        start = len(self.pts)
        last = len(line) - 1
        if slot == 0:
            self.locks.append((start, len(line)))
        if slot in (2, 3):
            self.facial.update(range(start, start + 3 * len(line)))
        previous = None
        for i, p in enumerate(line):
            t = i / last
            tangent = (line[min(i + 1, last)] - line[max(0, i - 1)]).normalized()
            normal = planes[i].normalized()
            side = tangent.cross(normal).normalized()
            if previous is not None and side.dot(previous) < 0:
                side = -side
            previous = side
            w = width * (1 - (1 - tip) * ease(0.41, 1, t))
            if slot != 1:
                w *= 0.065 + 0.935 * ease(0.0, 0.24 if slot == 0 else 0.29, t)
            self.pts.extend((p - side * w * 0.5, p + normal * w * camber, p + side * w * 0.5))
            if i:
                v0, v1 = (i - 1) / last, i / last
                for k in range(2):
                    a = start + (i - 1) * 3 + k
                    self.faces.append((a, a + 1, a + 4, a + 3))
                    self.slots.append(slot)
                    u = (column + 0.015 + 0.485 * k) / COLUMNS
                    u1 = u + 0.485 / COLUMNS
                    self.uvs.extend(((u, v0), (u1, v0), (u1, v1), (u, v1)))


def groom(body, arm, lm):
    atlas()
    eye = Vector(lm["eye_mid"])
    center = eye + Vector((0, 0.072, 0.015))
    top = float(lm["height_m"])
    rng = random.Random(7311)
    sin, cos, pi = math.sin, math.cos, math.pi

    def frame(p):
        d = p - center
        return math.atan2(d.x, -d.y), p.z - eye.z

    def hairline(a):
        # The hook in front of the ear finishes below its tragus. Behind the pinna the
        # neckline arcs down to the occipital point.
        a = abs(a)
        return (
            0.068
            - 0.027 * ease(0.24, 0.89, a)
            - 0.058 * ease(0.79, 1.15, a)
            + 0.035 * ease(1.31, 1.64, a)
            - 0.104 * ease(1.75, 2.37, a)
            - 0.023 * ease(2.3, pi, a)
            + 0.0043 * sin(13.7 * a) * ease(1.86, 2.38, a)
        )

    def emitter_face(f):
        c = f.calc_center_median()
        a, h = frame(c)
        return f.material_index == 0 and h > hairline(a) + 0.001 and abs(c.x) < 0.081 and c.z < top + 0.001

    emitter = select_faces(body, emitter_face, "BruceLee_ScalpSurface")
    emitter.vertex_groups.clear()
    lines = guides(emitter)
    tree = BVHTree.FromPolygons(
        [v.co.copy() for v in body.data.vertices],
        [list(f.vertices) for f in body.data.polygons if f.material_index == 0],
    )
    hair = Cards()

    def at(angle, phi, lift):
        forward = Vector((sin(angle), -cos(angle), 0))
        d = forward * cos(phi) + UP * sin(phi)
        p, n, _, dist = tree.ray_cast(center, d, 0.23)
        if p is None or dist < 0.05:
            p, n, _, dist = tree.ray_cast(center + d * 0.20, -d, 0.16)
        check(p is not None, f"Scalp projection at {angle} {phi}")
        # Prevent an ear from diverting a strand outward.
        max_x = 0.078 + 0.003 * ease(0.05, 0.085, p.z - eye.z)
        if abs(p.x) > max_x:
            p.x = math.copysign(max_x, p.x)
        return p + d * lift, d

    def polar(p):
        a, h = frame(p)
        return a, math.atan2(p.z - center.z, max(0.00001, math.hypot(p.x, p.y - center.y)))

    def edge(a, delta=0):
        z = hairline(a) + delta
        z -= 0.018 * ease(1.30, 1.54, abs(a)) * ease(1.99, 1.77, abs(a))
        return math.atan2(z - 0.015, 0.077 + 0.017 * ease(1.8, 2.88, abs(a)))

    # Close coverage layer also follows the evaluated scalp roots and the ear notch.
    for j in range(180):
        a = 2 * pi * (j / 180 - 0.5)
        for level in range(3):
            phi0 = [1.54, 1.11, 0.68][level]
            phi1 = max(edge(a), [1.00, 0.56, -1.2][level])
            if phi0 <= phi1:
                continue
            line = []
            planes = []
            for k in range(8):
                t = k / 7
                pt, n = at(
                    a + 0.09 * (1 - t),
                    phi0 * (1 - t) + phi1 * t,
                    0.004 + 0.006 * ease(0.2, 1.3, phi0 * (1 - t) + phi1 * t),
                )
                line.append(pt)
                planes.append(n)
            hair.ribbon(line, planes, 0.012, 0, 1, tip=0.87, camber=0.045)
    rng.shuffle(lines)
    for idx, curve in enumerate(lines[:2550]):
        root = curve[0]
        a, phi = polar(root)
        if phi <= edge(a) - 0.17:
            continue
        # Natural tangent and lateral curl from the evaluated guide, transported to the scalp.
        curl = curve[len(curve) // 2] - (curve[-1] + curve[0]) * 0.5
        curl_amt = max(-0.004, min(0.004, curl.x * 0.61))
        hair_len = sum((q - p).length for p, q in zip(curve, curve[1:]))
        crown = ease(0.32, 1.36, phi)
        bang = 1 - ease(0.49, 1.06, abs(a))
        swing = (0.18 + 0.26 * bang + 0.13 * crown) * rng.uniform(0.72, 1.28)
        sweep = -0.82 * swing if abs(a) < 1.5 else -math.copysign(swing * 0.64, a)
        length = (hair_len / 0.1) * (0.6 + 0.42 * crown) * rng.uniform(0.81, 1.15)
        target = max(phi - length, edge(a + sweep, -0.001 - 0.019 * bang) + rng.uniform(-0.059, 0.035))
        if target >= phi - 0.09:
            continue
        scale = ease(0.0, 0.36, phi - edge(a) + 0.05)
        vol = (0.008 + 0.014 * crown + 0.006 * bang) * rng.uniform(0.69, 1.30)
        line = []
        planes = []
        samples = 14 if phi > 0.76 else 10
        for k in range(samples):
            t = k / (samples - 1)
            angle = a + sweep * t + 0.047 * sin(t * pi) * (1 if idx % 3 else -1)
            ph = phi + (target - phi) * t
            push = 0.003 + vol * (0.26 + 0.74 * sin((0.07 + 0.72 * t) * pi)) * scale
            push += 0.005 * ease(0.29, 1.1, ph) + curl_amt * sin(pi * t)
            # Keep the lifted layer within reach of its neighbours at the crown.
            # A very curved guide otherwise makes a loop above the silhouette.
            if push > 0.019:
                push = 0.019 + 0.0063 * math.tanh((push - 0.019) / 0.009)
            # Bury the first and last rows under adjacent layers where the whorl changes
            # direction. Keep the natural tips exposed around the ears.
            push *= (0.29 + 0.71 * ease(0.035, 0.36, t)) * (1 - 0.26 * ease(0.62, 0.95, t) * crown)
            push *= 0.81 + 0.19 * ease(0.85, 1.59, ph)
            p, n = at(angle, ph, push)
            if k < 3:
                p = p.lerp(root, 0.57 * (1 - ease(0, 0.21, t)))
            line.append(p)
            planes.append(n)
        hair.ribbon(
            line, planes, rng.uniform(0.010, 0.021) * (0.15 + 0.85 * scale), rng.choice((0, 1, 2, 2, 3, 4, 5))
        )

    # Cross the whorl on a low arch instead of ending all the cards at the pole.
    for j in range(95):
        theta = 2 * pi * j / 95
        twist = 0.43 + 0.14 * sin(4 * theta)
        line, planes = [], []
        for k in range(15):
            u = k / 14
            a = theta + twist * u
            ph = 1.84 - 1.22 * u
            lift = 0.009 + (0.018 + 0.0017 * sin(5 * theta)) * sin(pi * u)
            p, n = at(a, ph, lift)
            line.append(p)
            planes.append(n)
        hair.ribbon(line, planes, 0.013, 2 + j % 4, tip=0.12)

    # Sculpt broad locks around an off-axis whorl. The outer fibres on the two
    # sides of each lock meet at its curved tip. Each row fans over the one below.
    def lock(a, last, sweep, kick, depth, count, start, radius, breadth, *, group=0):
        spin = 1 if sweep >= 0 else -1
        centre = rng.uniform(-0.075, 0.075)
        phase = rng.uniform(0, 2 * pi)
        extent = (0.136, 0.121, 0.132, 0.098)[group]
        for j in range(count):
            scatter = 2 * (j + 0.5) / count - 1
            fine = abs(scatter) > 0.786
            root = start + rng.uniform(-0.048, 0.031) - 0.04 * abs(scatter)
            height = last + 0.001 * (rng.uniform(-2.1, 1.6) + 6.1 * scatter**2)
            if fine:
                height -= rng.uniform(0.001, 0.008)
            end = math.atan2(height - 0.015, radius)
            line, planes = [], []
            for k in range(21):
                u = k / 20
                turn = sin(pi * u)
                phi = root * (1 - u) + end * u + 0.032 * scatter * turn
                # Accelerate the sideways bend below the apex. This gives the front
                # locks a flattened, swept end rather than vertical teeth.
                hook = (0.281 if group == 0 else 0.155) * spin * (u - u**3)
                flare = 0.73 + 0.31 * sin(phase + 2.39 * j) + 0.16 * scatter
                hook += 0.073 * spin * sin(pi * ease(0.54, 1, u)) * flare
                phi -= (0.044 + 0.016 * sin(phase)) * sin(pi * ease(0.66, 1, u))
                ang = a + (sweep + centre) * (1 - u) + kick * turn + hook
                ang += scatter * extent * (0.82 + 0.54 * turn - 0.44 * u)
                ang += 0.008 * sin(1.3 * pi * u + phase + 1.1 * j)
                # Keep the tip bowed just above the dark undercoat. Vary its roll so
                # the highlight of an individual lock crosses the centre of the arc.
                arc = sin(pi * min(1.0, 0.075 + 0.845 * u))
                lift = 0.0125 + (depth - 0.010) * arc**1.2
                lift *= 1 - 0.214 * scatter**2
                lift -= 0.009 * ease(0.99, 1.49, phi)
                lift += 0.0011 * sin(1.33 * j + 0.36) * turn
                lift += 0.0028 * sin(3.09 * u + phase) * scatter * turn
                if group == 0:
                    lift += 0.0062 * turn - 0.0007 * ease(0.78, 1, u)
                elif group == 3:
                    lift -= 0.0066 * ease(0.54, 1.0, u)
                p, n = at(ang, phi, lift)
                roll = Vector((cos(ang), sin(ang), 0))
                roll *= 0.73 * scatter + 0.27 * sin(phase + 6.28 * u + 0.48 * j)
                line.append(p)
                planes.append((n + roll).normalized())
            column = (6 + j % 2) if fine else (1 if abs(scatter) > 0.60 else 2 + j % 4)
            hair.ribbon(
                line,
                planes,
                breadth * (0.25 if fine else rng.uniform(0.46, 0.89)),
                column,
                tip=rng.uniform(0.112, 0.32),
                camber=0.093 if fine else 0.135,
            )

    # Front view of the supplied sheet: a diagonal part, overlapping sabre curves
    # and a short secondary wave above the left temple. Measurements are in mm.
    for a, m, s, k, depth, root in (
        (-1.053, -7, 0.33, -0.133, 18, 1.08),
        (-0.898, 9, 0.52, -0.097, 24, 1.20),
        (-0.740, 28, 0.49, 0.018, 29, 1.23),
        (-0.619, 19, 0.84, -0.059, 28, 1.39),
        (-0.476, 32, 0.61, 0.147, 32, 1.29),
        (-0.314, 23, 0.81, 0.018, 35, 1.42),
        (-0.146, 24, 0.68, 0.113, 32, 1.19),
        (0.009, 21, 0.46, 0.271, 32, 1.34),
        (0.174, 20, 0.41, 0.031, 38, 1.19),
        (0.322, 29, 0.29, 0.119, 33, 1.19),
        (0.494, 19, -0.01, 0.021, 29, 1.29),
        (0.638, 31, -0.26, -0.028, 34, 1.34),
        (0.729, 11, -0.26, 0.095, 27, 1.21),
        (0.908, 4, -0.46, 0.104, 24, 1.15),
        (1.032, -12, -0.41, 0.178, 20, 1.00),
    ):
        lock(a, 0.001 * m, s, k, 0.001 * depth, 12, root, 0.100, 0.0158)

    # Discrete tiers at the parting, upper head and occipital ridge. Swirl the
    # shorter top layer into the longer locks over both ears.
    for j in range(31):
        a = (j + 0.32) * 2 * pi / 31 - pi
        bang = ease(1.07, 0.46, abs(a))
        sw = (0.46 + 0.27 * sin(j * 1.771)) * (1 if a < 0.38 else -1)
        tip = 0.015 + 0.056 * bang + 0.019 * sin(j * 2.396)
        lock(
            a,
            tip,
            sw,
            0.14 * sin(j * 1.4),
            0.036 + 0.0055 * sin(2.37 * j),
            9,
            1.59 + 0.069 * sin(j),
            0.104,
            0.0162,
            group=1,
        )
    for a, tip, sw, kick, depth in (
        (-1.34, 0.023, 0.405, 0.018, 0.029),
        (-1.03, 0.038, 0.69, 0.11, 0.034),
        (-0.695, 0.058, 0.86, 0.131, 0.040),
        (-0.408, 0.049, 0.78, 0.126, 0.041),
        (-0.154, 0.074, 0.63, 0.192, 0.039),
        (0.145, 0.055, 0.51, 0.094, 0.040),
        (0.498, 0.056, -0.36, -0.167, 0.039),
        (0.864, 0.042, -0.72, 0.039, 0.032),
        (1.118, 0.035, -0.34, -0.123, 0.030),
    ):
        lock(a, tip, sw, kick, depth, 12, 1.538, 0.11, 0.0147, group=1)
    for j in range(25):
        a = 1.99 + 0.095 * j
        lock(
            a,
            -0.113 + 0.015 * abs(a - pi) + 0.006 * sin(1.917 * j),
            0.39 * sin(0.46 * j) - 0.10,
            0.167 * cos(0.67 * j),
            0.021 + 0.0032 * sin(4.3 * j),
            7,
            0.944 + 0.196 * cos(2.953 * j),
            0.094,
            0.0146,
            group=3,
        )
    for j in range(20):
        a = 1.91 + 0.131 * j
        lock(
            a,
            -0.034 + 0.024 * sin(2.59 * j),
            0.42 * sin(0.46 * j) + 0.18,
            0.122 * cos(0.65 * j),
            0.028 + 0.0046 * sin(3.97 * j),
            7,
            1.35 + 0.16 * sin(0.88 * j),
            0.101,
            0.0161,
            group=2,
        )
    # Broken side layers with a sloping bottom edge above the earlobes.
    for _, side in SIDES:
        for a, h, sw, k, d in (
            (1.04, -0.018, -0.34, 0.067, 0.019),
            (1.19, -0.030, -0.42, 0.076, 0.021),
            (1.34, -0.026, -0.69, 0.139, 0.026),
            (1.48, -0.008, -0.36, 0.061, 0.021),
            (1.67, -0.004, -0.51, 0.193, 0.019),
            (1.84, -0.031, -0.23, 0.132, 0.021),
            (1.96, -0.054, -0.24, 0.076, 0.023),
        ):
            lock(a * side, h, sw * side, k * side, d, 9, 1.05 + 0.182 * cos(7.1 * a), 0.086, 0.0137, group=3)
    # Give the short temple hairs their own shallow taper. Never bridge the ear opening.
    for s, side in SIDES:
        for j in range(62):
            t = j / 61
            angle = side * (1.02 + 0.53 * t)
            end = -0.056 + 0.078 * abs(t - 0.23) ** 1.14 + rng.uniform(-0.0041, 0.0042)
            end += 0.00395 * sin(t * 31 + 1.16 * side)
            line = []
            planes = []
            for k in range(9):
                u = k / 8
                p, n = at(
                    angle
                    + side
                    * (
                        0.066 * sin(pi * u)
                        - 0.103 * u * u * t
                        + 0.041 * sin(1.49 * pi * u) * sin(33 * t + 0.77 * side)
                    ),
                    0.70 * (1 - u) + u * math.atan2(end - 0.015, 0.08),
                    0.004 + 0.009 * (1 - u) ** 1.5,
                )
                line.append(p)
                planes.append(n)
            hair.ribbon(line, planes, 0.006 * (1 - 0.85 * ease(0.87, 1, t)), j % 7, tip=0.21)
        # Comb the short cover layer behind the top of each ear. Keep the helix exposed.
        for j in range(51):
            t = j / 50
            a = side * (1.308 + 0.59 * t)
            z = -0.013 - 0.021 * (1 - 2 * t) ** 2 + 0.0023 * sin(j * 2.7)
            line, planes = [], []
            for k in range(10):
                u = k / 9
                ph = 0.60 * (1 - u) + math.atan2(z - 0.015, 0.079) * u
                p, n = at(a - side * (1 - u) * 0.13, ph, 0.0031 + 0.009 * (1 - u) ** 1.2)
                line.append(p)
                planes.append(n)
            hair.ribbon(line, planes, 0.010, 1 + j % 5, tip=0.23)
        # Individual slanted fibres taper at the bridge and the temporal tip.
        for j in range(64):
            t = (j + rng.uniform(-0.46, 0.46)) / 63
            line = []
            scatter = (0.00347 * sin(j * 2.40) + rng.uniform(-0.00083, 0.00083)) * (0.82 + 0.18 * sin(t * pi))
            length = rng.uniform(0.119, 0.236) * (0.77 + 0.35 * ease(0.0, 0.2, t))
            flick = rng.uniform(-0.0008, 0.0012)
            for k in range(8):
                u = k / 7
                q = t * 0.93 + length * u
                x = (0.0101 + 0.0416 * q) * side
                h = 0.0054 + 0.0119 * q - 0.0046 * ease(0.892, 1.14, q)
                h -= (0.00128 - 0.0006 * q) * side
                h += (
                    0.00060 * sin(114 * abs(x) + 1.09 + 0.42 * side)
                    + scatter * (0.86 - 0.48 * t**5) * (1 - 0.43 * u)
                    + (0.0031 - 0.0036 * t + flick) * u
                    + 0.00089 * sin(pi * u)
                )
                p, n, _, _ = tree.ray_cast(Vector((x, eye.y - 0.1, eye.z + h)), Vector((0, 1, 0)), 0.22)
                check(p is not None, "Disconnected brow")
                line.append(p + n * (0.00019 + 0.00042 * math.sin(pi * u) + 0.00005 * u))
            hair.ribbon(
                line, [FRONT] * len(line), 0.00098 * (1 - 0.37 * t**4), 2 + j % 5, 2, tip=0.15, camber=0.065
            )
        eye_c = Vector(lm["eye_" + s])
        # Follow the actual upper lid wetline, rather than extruding a billboard over the eye.
        edge = bpy.data.objects["BL_Edge"]
        lid = [v.co.copy() for v in edge.data.vertices if side * v.co.x > 0 and v.co.z > eye_c.z - 0.0027]
        check(len(lid) > 12, "Upper eyelid not found")
        for j in range(44):
            t = j / 43
            x = eye_c.x + side * (-0.0112 + 0.0226 * t)
            candidates = sorted(lid, key=lambda p: abs(p.x - x))[:5]
            p = max(candidates, key=lambda p: p.z).copy()
            p.x = x
            p.y -= 0.0004
            arc = Vector((side * (0.00032 + 0.00080 * t), -0.0021 - 0.0011 * t, 0.0012 + 0.00098 * t))
            arc *= (0.62 + 0.38 * sin(pi * t) ** 0.4) * (1 + 0.08 * sin(1.73 * j))
            hair.ribbon([p, p + arc * 0.53 - UP * 0.00029, p + arc], [UP] * 3, 0.00041, 6, 3, tip=0.13)
    # A short counter-wave breaks up the part above the fringe. Only the
    # convex section of the ribbon clears the layer that runs to the eyes.
    for j, (a, tip, turn, arc, height) in enumerate(
        (
            (-1.19, 43, 0.73, 0.061, 36),
            (-0.90, 55, 0.84, 0.10, 42),
            (-0.65, 66, 1.05, 0.09, 43),
            (-0.32, 72, 1.34, 0.08, 44),
            (-0.06, 64, 0.32, 0.22, 38),
            (0.28, 67, -0.11, -0.14, 41),
            (0.62, 57, -0.33, -0.054, 39),
            (0.89, 43, -0.72, 0.077, 38),
        )
    ):
        lock(a, 0.001 * tip, turn, arc, 0.001 * height, 7, 1.49 + 0.024 * sin(j), 0.104, 0.016, group=1)
    # At the temple twist the leading lock towards the cheekbone. Let the
    # side layers pass over the upper ear and break into a feathered nape.
    for _, side in SIDES:
        for j, (a, tip, sw, arc, height) in enumerate(
            (
                (1.094, -22, -0.30, 0.023, 23),
                (1.163, -33, -0.38, 0.063, 24),
                (1.267, -21, -0.35, -0.034, 32),
                (1.313, -13, -0.52, 0.049, 28),
                (1.426, -27, -0.21, 0.08, 26),
                (1.55, -14, -0.33, -0.055, 30),
                (1.71, -20, 0.24, -0.12, 27),
                (1.80, -39, -0.69, 0.12, 28),
                (1.93, -68, -0.31, -0.097, 27),
                (2.09, -80, -0.56, 0.113, 27),
                (2.205, -87, -0.42, 0.13, 26),
            )
        ):
            lock(
                a * side,
                0.001 * tip,
                sw * side,
                arc * side,
                0.001 * height,
                7,
                1.02 + 0.078 * sin(7.9 * j),
                0.093,
                0.0168,
                group=2,
            )
    # Short oblique clumps carry across the part. The outer half of each
    # tuft is fuller than its inner half, with a small curl back at the tip.
    for index, (root, finish, dz, kick, deep) in enumerate(
        (
            (0.13, -0.684, 0.030, -0.116, 0.033),
            (0.53, -0.518, 0.024, -0.094, 0.039),
            (0.71, -0.272, 0.021, 0.099, 0.037),
            (0.52, -0.076, 0.024, 0.196, 0.043),
            (0.60, 0.172, 0.020, 0.095, 0.034),
            (0.30, 0.361, 0.025, 0.083, 0.038),
            (0.12, 0.546, 0.033, -0.096, 0.036),
        )
    ):
        for j in range(11):
            dx = (j - 5) / 5
            h = dz + dx * 0.0031 + 0.0032 * dx**2 + rng.uniform(-0.0029, 0.0019)
            ph1 = math.atan2(h - 0.015, 0.113)
            line, planes = [], []
            for k in range(22):
                t = k / 21
                arc = sin(pi * t)
                a = root + (finish - root) * t + kick * arc + (0.084 * arc + 0.033) * dx
                a -= (0.36 if finish < 0.35 else -0.29) * t**4 * (1 - t)
                ph = (1.253 + 0.096 * sin(index * 2.73)) * (1 - t) + ph1 * t - 0.035 * dx * arc
                roll = ease(0.63, 1.0, t)
                push = 0.011 + deep * sin(t * 2.67) ** 1.56 * (1 - 0.206 * dx**2) - 0.013 * roll
                push += 0.0026 * sin(j * 2.1 + index) * arc
                p, n = at(a, ph, push)
                line.append(p)
                planes.append(
                    (n + Vector((cos(a), sin(a), 0)) * (dx * 0.57 + 0.19 * sin(7.0 * t + index))).normalized()
                )
            hair.ribbon(line, planes, 0.015 if abs(dx) < 0.92 else 0.005, 1 + j % 6, tip=0.43, camber=0.17)
    # A curved dark layer sits just behind the pinna. It is anchored to the
    # occipital guides and terminates at the nape without entering the bowl.
    for _, side in SIDES:
        for j in range(47):
            along = j / 46
            line, planes = [], []
            for k in range(11):
                t = k / 10
                a = side * (1.88 + 0.36 * along + 0.106 * sin(pi * t))
                phi = 0.55 * (1 - t) - (0.679 + 0.092 * along) * t
                p, n = at(a, phi, 0.010 + 0.005 * sin(pi * t))
                p.y = max(p.y, eye.y + 0.106 + 0.017 * along)
                line.append(p)
                planes.append(n)
            hair.ribbon(line, planes, 0.013, j % 5, tip=0.26)
    # Short overlapping tips form the broken second row over the long
    # side-swept fringe. The whorl sends the opposite temple outwards.
    for a, tip, sweep, bend, depth in (
        (-1.24, 0.018, 0.35, 0.21, 0.032),
        (-0.951, 0.025, 0.78, -0.128, 0.042),
        (-0.752, 0.034, 0.92, 0.144, 0.047),
        (-0.434, 0.041, 0.81, 0.162, 0.05),
        (-0.225, 0.055, 0.75, 0.146, 0.048),
        (0.126, 0.037, 0.38, 0.267, 0.050),
        (0.38, 0.041, -0.38, 0.083, 0.046),
        (0.657, 0.039, -0.516, -0.162, 0.041),
        (0.84, 0.021, -0.49, -0.053, 0.046),
        (1.16, 0.012, -0.53, 0.09, 0.033),
    ):
        lock(a, tip, sweep, bend, depth, 8, 1.454, 0.108, 0.0143, group=1)
    # Recess complete strands against the temporal plane under the auricle, including
    # the edges of each ribbon. Constraining only the spine lets a ribbon corner leak
    # through the bowl of the ear during a turn.
    for index, p in enumerate(hair.pts):
        if index in hair.facial:
            continue
        back = p.y - eye.y
        height = p.z - eye.z
        # Measured posterior edge of the helix on the two LOD1 auricles.
        # Following its curve keeps the postauricular fold under the hair.
        helix = 0.1084 - 7.75 * (height + 0.0175) ** 2
        rim = ease(0.059, 0.070, back) * ease(helix + 0.0121, helix - 0.0036, back)
        rim *= ease(-0.065, -0.046, height) * ease(0.017, 0.003, height)
        hem = height + 0.00148 * sin(595 * back) + 0.00074 * cos(1260 * back)
        limit = 0.063 + 0.025 * ease(-0.004, 0.012, hem)
        p.x -= math.copysign(max(0, abs(p.x) - limit) * rim, p.x)
        # Fold the lateral ends inwards behind the lobe. In a raised guard
        # these tips otherwise break the silhouette at eye level.
        turn = ease(0.078, 0.106, back) * ease(0.008, -0.023, height)
        lip = 0.074 + 0.009 * ease(-0.069, -0.018, height)
        excess = max(0.0, abs(p.x) - lip)
        p.x -= math.copysign((excess - 0.002 * math.tanh(excess / 0.002)) * turn, p.x)
        # Round the cut at the forehead. The front locks come to rest
        # between the brow plane and the tip of the nose in profile.
        above_brow = ease(0.014, 0.043, height) * ease(0.128, 0.093, height)
        overhang = max(0, -back - 0.036)
        p.y += min(0.030, overhang * 0.69) * above_brow
        crown = ease(0.109, 0.148, height) * ease(0.084, 0.004, abs(p.x - 0.005))
        p.z += 0.0121 * crown * ease(0.204, 0.089, back)
        # Lift the crown and the overlapping side waves. Preserve the roots
        # at the ear and the eye-level contour of each sideburn.
        fullness = ease(0.022, 0.079, height)
        p.x *= 1 + 0.041 * fullness * ease(0.032, 0.075, abs(p.x))
        p.z += 0.0044 * fullness * ease(0.214, 0.117, back)
        # Sink the first bank of fringe beneath the forward wave.
        mask = ease(-0.011, -0.035, back) * ease(0.009, 0.019, height) * ease(0.129, 0.097, height)
        p.y += 0.0063 * mask
        p.z += 0.0129 * mask * ease(0.061, 0.030, height)

    # The thick forward layers turn over the forehead in short comma-shaped
    # groups. Geometry is described in the coronal plane relative to eye level.
    # Each tuft has its own depth, rolled cross-section, tip and outlying hairs.
    def wave(points, width, bulge, seed, strands):
        control = np.array(points, float).reshape(4, 2)
        u = np.linspace(0, 1, 20)
        path = np.stack(((1 - u) ** 3, 3 * u * (1 - u) ** 2, 3 * u**2 * (1 - u), u**3), 1) @ control
        dx, dh = np.gradient(path, axis=0).T
        speed = np.hypot(dx, dh)
        side_x, side_h = -dh / speed, dx / speed
        phase = seed * 2.39996
        for j in range(strands):
            t = 2 * (j + 0.5) / strands - 1
            outside = abs(t) > 0.79
            shift = rng.uniform(-0.055, 0.045) - 0.044 * abs(t)
            seam = rng.uniform(-1.2, 1.3)
            line, planes = [], []
            for k, f in enumerate(u):
                x, h = path[k]
                turn = sin(pi * f)
                size = 0.23 + 0.77 * turn**0.82
                scatter = t * width * size + 0.62 * sin(f * 9.3 + phase + 2.1 * j)
                if outside:
                    scatter += 1.48 * sin(f * 5.5 + 0.72 * j + seed)
                x += scatter * side_x[k] + shift * dx[k] * 19 * f
                h += scatter * side_h[k] + shift * dh[k] * 19 * f
                # Wrap over the two temples. An asymmetric crest catches a
                # narrow moving highlight while the roots sit below the part.
                y = -39.7 + 0.00122 * x * x + 14.0 * (x / 70.0) ** 6
                y += 0.0137 * max(0, h - 98.0) ** 2 + 6.3 * ease(49, 18, h)
                y += 16.7 * ease(0.34, 0, f) - bulge * turn**0.81
                y += size * (6.2 * t * t + seam + 1.2 * sin(phase + f * 6.9 + 1.22 * j))
                y += 0.95 * sin(phase + 14.8 * f) * turn
                p = eye + 0.001 * Vector((x, y, h))
                roll = 0.89 * t + 0.29 * sin(f * 6.6 + phase) + 0.086 * sin(1.71 * j)
                n = Vector(
                    (
                        0.005 * x + 0.42 * (x / 70.0) ** 5 + roll * side_x[k],
                        -1,
                        0.021 * max(0.0, h - 98) - 0.28 * ease(45, 20, h) + roll * side_h[k],
                    )
                )
                line.append(p)
                planes.append(n.normalized())
            hair.ribbon(
                line,
                planes,
                0.001 * width * (0.33 if outside else 0.91),
                6 + (j % 2) if outside else 1 + (seed + 3 * j) % 5,
                tip=0.16 if outside else 0.23,
                camber=0.105,
            )

    for j, (points, width, bulge) in enumerate(
        (
            ((-42, 109, -66, 93, -63, 55, -73, 22), 7.0, 4.7),
            ((-13, 121, -26, 85, -60, 73, -59, 25), 9.1, 7.0),
            ((-14, 110, -19, 79, -36, 55, -50, 34), 6.6, 6.2),
            ((16, 130, 11, 73, -47, 59, -41, 21), 8.5, 8.4),
            ((24, 108, 16, 72, -5, 48, -33, 31), 8.0, 8.5),
            ((26, 115, 38, 66, -12, 48, -23, 17), 8.7, 7.9),
            ((43, 114, 40, 79, 26, 34, -5, 24), 9.1, 9.3),
            ((38, 124, 49, 83, 36, 50, 14, 17), 7.2, 6.5),
            ((40, 112, 49, 89, 56, 53, 36, 34), 8.0, 7.4),
            ((39, 114, 58, 79, 67, 54, 48, 21), 8.9, 7.1),
            ((59, 91, 72, 80, 63, 38, 69, 16), 6.6, 6.9),
        )
    ):
        wave(points, width, bulge, j, 10)

    # The shorter wave overlaps the roots of the lower one, opening
    # channels between the locks near the parting.
    for j, points in enumerate(
        (
            (8, 143, -24, 139, -36, 105, -66, 92),
            (17, 149, 0, 125, -21, 97, -57, 75),
            (-2, 125, -11, 98, -30, 100, -48, 69),
            (18, 144, 16, 111, -32, 89, -40, 60),
            (26, 145, 24, 123, -5, 96, -29, 88),
            (22, 144, 30, 106, 2, 76, -7, 61),
            (29, 135, 24, 107, 29, 86, 8, 69),
            (26, 141, 36, 112, 58, 104, 47, 71),
            (34, 144, 48, 126, 53, 95, 70, 76),
        )
    ):
        wave(points, 7.1 + 1.84 * sin(3.72 * j), 10.0 + 2.1 * cos(2.28 * j), j + 22, 8)

    # Independent down-combed ribbons follow the posterior helix. No
    # card crosses the bowl of the ear when viewed in three-quarter.
    for _, side in SIDES:
        for j in range(42):
            u = j / 41
            offset = 0.0013 + 0.022 * u + rng.uniform(-0.00035, 0.00042)
            reach = 0.059 + 0.024 * u + rng.uniform(-0.0035, 0.0035)
            line, planes = [], []
            for k in range(16):
                t = k / 15
                h = 0.046 - (0.046 + reach) * t
                helix = 0.1084 - 7.75 * (min(0.007, max(-0.048, h)) + 0.0175) ** 2
                y = helix + offset + 0.008 * ease(0.40, 0, t) + 0.014 * ease(0.72, 1, t)
                x = 0.0795 + 0.0025 * sin(4.8 * u) * sin(3.1 * t) + 0.0038 * u - 0.012 * ease(0.71, 1, t)
                line.append(eye + Vector((x * side, y, h)))
                planes.append(Vector((side, 0.23 + 0.43 * u, 0)).normalized())
            hair.ribbon(line, planes, 0.0049 + 0.003 * u, 1 + j % 5, tip=0.32)
    filaments = hair.soft_edges(eye)
    mats = [
        preview_material(k, "Hair", masked=True, roughness=0.51)
        for k in ("Hair", "Undercoat", "Brows", "UpperLash")
    ]
    for m in mats:
        shader = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        shader.inputs["Specular IOR Level"].default_value = 0.17
    result = mesh("SK_BruceLee_Hair", hair.pts, hair.faces, mats, hair.slots, hair.uvs)
    uv2(result)
    bind(result, arm, "head")
    import json

    path = WORK / "groom.json"
    data = json.loads(path.read_text(encoding="utf8"))
    data["cards"] = dict(zip(("hair", "undercoat", "brows", "lashes"), hair.count))
    data["atlas"] = [N, N]
    data["fine_tip_cards"] = filaments
    write_json(path, data)
    print("Hair cards", data["cards"], flush=True)
    return result
