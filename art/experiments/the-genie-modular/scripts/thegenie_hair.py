"""Comb evaluated Essentials guides into two grooms, brows and upper lashes."""

import math
import json
import random
from pathlib import Path
from math import cos, sin, pi, atan2
import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from PIL import Image, ImageDraw
from typing import Dict, Any, List, Tuple

BASE = Path(__file__).resolve().parents[1]
SPEC = json.loads((BASE / "contract/character_breakdown.json").read_text())["hair_library"]
HAIR_ASSETS_BLEND = Path(SPEC["asset_blend"])


def _ss(a, b, x):
    v = max(0, min(1, (x - a) / (b - a)))
    return v * v * (3 - 2 * v)


def atlas():
    # Six lock lanes, individual tapered brow fibres and a dedicated eyelash fan.
    size = SPEC["atlas_res"]
    image = Image.new("RGBA", (size, size))
    draw = ImageDraw.Draw(image)
    rnd = random.Random(1504)
    for lane in range(7):
        center = (lane + 0.5) * 256 if lane < 6 else 1920
        width = 108 if lane < 6 else 111
        # Low-frequency gaps in the outer locks remain visible after
        # anisotropic filtering. A dense inner lane prevents scalp exposure.
        for strand in range((172 if lane < 2 else 102) if lane < 6 else 45):
            bias = rnd.uniform(-1, 1)
            phase = rnd.random() * 6.28
            if 2 <= lane < 6:
                cluster = rnd.randrange(7)
                bias = (cluster - 3.0) * 0.274 + rnd.uniform(-0.119, 0.119)
            end = rnd.uniform(0.77, 1.0) if abs(bias) > 0.65 else rnd.uniform(0.92, 1.0)
            gain = rnd.uniform(0.73, 1.16) * (1 + 0.103 * cos(28 * bias + lane))
            tone = np.array(
                [
                    (108, 72, 45),
                    (134, 88, 54),
                    (149, 101, 63),
                    (169, 119, 75),
                    (187, 137, 86),
                    (145, 99, 58),
                ][lane]
                if lane < 6
                else [139, 106, 83]
            )
            prev = None
            for k in range(65):
                t = k / 64
                u = t * end
                swing = (
                    0.137 * sin(6 * u + lane) + 0.070 * sin(16 * u + phase) + 0.089 * sin(10 * u + 8 * bias)
                ) * sin(pi * u)
                x = center + width * (bias * (0.92 - 0.23 * t * t) + swing)
                y = (size - 1) * (1 - u)
                if k:
                    rgb = tone * gain * (0.83 + 0.19 * _ss(0.02, 0.58, u) + 0.066 * cos(9 * u + phase))
                    a = int(255 * (1 - _ss(0.82, 1, t)) * _ss(0, 0.088, u))
                    draw.line(
                        (prev, (x, y)),
                        tuple(np.clip(rgb, 0, 255).astype(int)) + (a,),
                        width=max(1, round((1 - t**3) * (3 if lane < 6 else 3.5))),
                    )
                prev = x, y
    # A hair uses its own UV lane. Sampling the whole lash fan across
    # each sub-millimetre card makes the eyebrow disappear in the mip chain.
    for strand in range(4):
        col = np.array([(78, 53, 38), (110, 78, 53), (92, 65, 43), (131, 101, 65)][strand])
        for j in range(size):
            t = j / (size - 1)
            mid = 1536 + 32 + strand * 64 + 4 * sin((2.3 + t) * 5 + strand)
            r = (20 + strand) * (0.84 + 0.16 * _ss(0, 0.11, t)) * (1 - 0.94 * _ss(0.30, 0.99, t))
            tone = col * (0.77 + 0.33 * _ss(0, 0.64, t))
            alpha = round(255 * _ss(0.0, 0.045, t) * (1 - _ss(0.87, 1.0, t)))
            draw.line((mid - r, size - 1 - j, mid + r, size - 1 - j), tuple(tone.astype(int)) + (alpha,))
    rgba = np.asarray(image).copy()
    tone = rgba[:, :, 0].astype("f")
    rgba[:, :, :3] = np.uint8(
        np.clip(tone[:, :, None] * np.array([0.615, 0.633, 0.689])[None, None, :], 0, 255)
    )
    alpha = rgba[:, :, 3]
    from scipy.ndimage import distance_transform_edt, gaussian_filter

    iy, ix = distance_transform_edt(alpha < 50, return_indices=True, return_distances=False)
    rgba[:, :, :3] = rgba[iy, ix, :3]
    paths = {}

    def save(a, suffix):
        p = BASE / "textures" / f"T_TheGenie_Hair_{suffix}.png"
        Image.fromarray(a).save(p)
        paths[suffix] = p

    h = gaussian_filter(np.mean(rgba[:, :, :3], axis=2) * alpha / 255.0, 1.1)
    gy, gx = np.gradient(h)
    normal = np.stack((-gx / 61, gy / 73, np.ones_like(gx)), axis=-1)
    normal /= np.linalg.norm(normal, axis=-1, keepdims=True)
    save(rgba, "RGBA")
    save(alpha, "Mask")
    save(np.uint8(127.5 + normal * 127.5), "Normal_DX")
    save(np.uint8(np.clip(196 - h * 0.32, 110, 210)), "Roughness")
    return paths


def strip(bm, uv0, uv1, samples, lane):
    prev = None
    for k, (p, side) in enumerate(samples):
        row = [bm.verts.new(p - side), bm.verts.new(p + side)]
        if prev:
            f = bm.faces.new((prev[0], prev[1], row[1], row[0]))
            f.material_index = 0
            f.smooth = True
            for lp, (i, j) in zip(f.loops, [(0, k - 1), (1, k - 1), (1, k), (0, k)]):
                lp[uv0].uv = lp[uv1].uv = (
                    (lane + 0.025 + 0.95 * i) / 8,
                    0.003 + 0.994 * j / (len(samples) - 1),
                )
        prev = row


def fibre_depth(mesh, center, material):
    """Estimate the coverage above each card without opaque ray hits on transparent fibres."""
    from scipy.ndimage import gaussian_filter, map_coordinates

    # Splat the area of every ribbon in the groom's rest volume. Integrate
    # toward the exposed side of the wave and at four oblique directions.
    pts = np.empty((len(mesh.vertices), 3), dtype="f")
    pts_index = np.empty(len(mesh.loops), dtype=np.int32)
    mesh.vertices.foreach_get("co", pts.ravel())
    mesh.loops.foreach_get("vertex_index", pts_index)
    assert len(mesh.loops) == len(mesh.polygons) * 4
    ribbons = pts_index.reshape((-1, 4))
    areas = np.empty(len(mesh.polygons), dtype="f")
    mesh.polygons.foreach_get("area", areas)
    # Extend the field to the tips, with a 9-voxel halo for the Gaussian kernel.
    norm = (pts - np.array(center, dtype="f")) / 0.0040
    cells = norm - np.floor(norm.min(axis=0)) + 9
    centers = cells[ribbons].mean(axis=1)
    field = np.zeros(tuple(np.ceil(cells.max(axis=0)).astype(int) + 10), dtype="f")
    np.add.at(field, tuple(np.int32(np.rint(centers)).T), areas / (0.0040**2))
    field = gaussian_filter(field, 1.93, mode="constant")

    def unit(arr):
        return arr / np.maximum(1e-5, np.linalg.norm(arr, axis=1, keepdims=True))

    norm[:, 2] = np.maximum(-17, 0.94 * norm[:, 2])
    outward = unit(norm)
    right = unit(np.cross(outward, np.array([0.0, 0.0, 1.0], dtype="f")))
    around = np.cross(outward, right)
    opacity = np.zeros(len(pts), dtype="f")
    for shift in (0, right, -right, around, -around):
        direction = unit(outward + shift * 0.8)
        for depth in (1.1, 2.6, 4.1, 5.6, 7.1):
            opacity += 0.30 * map_coordinates(field, (cells + direction * depth).T, order=1, mode="constant")
    coverage = np.exp(-0.37 * opacity)
    # In the second UV component, encode a smooth field across the locks.
    # A broad secondary highlight runs across each bend, continuous from
    # one card to the next and independent of the orientation of its faces.
    x, y, z = (pts - np.array(center, dtype="f")).T
    shaft = np.clip(np.maximum((z - 0.118) / 0.027, (x - 0.079) / 0.030), 0, 1)
    if not mesh.name.endswith("_Topknot"):
        shaft *= 0
    root = 0.18 + 0.07 * np.sin(58 * z + 28 * x) + 0.05 * np.sin(105 * x - 12 * y)
    crest = 0.72 + 0.092 * np.cos(69 * x - 38 * z + 1.9 * np.sin(30 * z)) + 0.045 * np.sin(125 * z + 63 * y)
    crest += 0.074 * np.cos(155 * y + 19 * z + 54 * x)
    shine = np.clip(root * (1 - shaft) + crest * shaft, 0.01, 0.97)
    props = np.stack([coverage, shine], axis=1)
    layer = mesh.uv_layers.new(name="FibreDepth")
    layer.data.foreach_set("uv", props[pts_index].ravel())
    mesh.uv_layers.active_index = 0
    mesh.uv_layers[0].active_render = True
    mesh.update()
    if not material.node_tree.nodes.get("Self occlusion"):
        tree = material.node_tree
        shader = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
        base = shader.inputs["Base Color"]
        source = base.links[0].from_socket
        uv = tree.nodes.new("ShaderNodeUVMap")
        uv.name = "Self occlusion"
        uv.uv_map = "FibreDepth"
        uv.location = (-765, 422)
        split = tree.nodes.new("ShaderNodeSeparateXYZ")
        split.location = (-581, 422)
        tree.links.new(uv.outputs[0], split.inputs[0])
        adjust = tree.nodes.new("ShaderNodeMath")
        adjust.operation = "MULTIPLY_ADD"
        adjust.inputs[1].default_value = 0.82
        adjust.inputs[2].default_value = 0.32
        adjust.location = (-430, 422)
        tree.links.new(split.outputs[0], adjust.inputs[0])
        multiply = tree.nodes.new("ShaderNodeMixRGB")
        multiply.blend_type = "MULTIPLY"
        multiply.inputs[0].default_value = 1
        multiply.location = (-206, 409)
        tree.links.new(source, multiply.inputs[1])
        tree.links.new(adjust.outputs[0], multiply.inputs[2])
        tree.links.new(multiply.outputs[0], base)
    quartiles = [round(float(p), 4) for p in np.percentile(coverage, (5, 25, 50, 75, 95))]
    print("Fibre transmission", mesh.name, quartiles, flush=True)
    return dict(channel=layer.name, step_mm=4.0, openness_percentiles=quartiles)


def build_locks(curve_roots, body_obj, lm, guide_vectors, arm_obj, paths, lib):
    from thegenie_mesh import path

    eye_mid = Vector(lm["eye_mid"])
    center = Vector((0, -0.020, eye_mid.z))
    rng = random.Random(1518)
    bmh = bmesh.new()
    bmh.from_mesh(body_obj.data)
    bmh.normal_update()
    surface = BVHTree.FromBMesh(bmh)
    bmh.free()

    # Evaluate the contour on the individual's face rather than using a cap.
    def scalp(a, t):
        d = Vector((0.085 * sin(a) * sin(t), -0.107 * cos(a) * sin(t), 0.118 * cos(t))).normalized()
        p, n, _, _ = surface.ray_cast(center + d * 0.22, -d, 0.215)
        if p is None:
            raise ValueError("Uncovered hair guide")
        return p, d

    mat = lib._make_pbr_mat(
        "MAT_TheGenie_Locks", paths["RGBA"], paths["Normal_DX"], paths["Roughness"], paths["RGBA"]
    )
    brow = lib._make_pbr_mat("MAT_TheGenie_Brow", paths["RGBA"], None, None, paths["RGBA"])
    result = {}

    def make(part):
        name = "SK_TheGenie_" + part
        bm = bmesh.new()
        uv0, uv1 = bm.loops.layers.uv.new("UVMap"), bm.loops.layers.uv.new("UVTile")
        count = 0
        ribbon_ranges = []

        def tuft(curve, w, side, tone=None, noise=0.05, fade=0.62):
            nonlocal count
            count += 1
            n = len(curve) - 1
            guide = guide_vectors[rng.randrange(len(guide_vectors))]
            samples = []
            for j, c in enumerate(curve):
                t = j / n
                q = t * (len(guide) - 1)
                a = min(int(q), len(guide) - 2)
                delta = guide[a].lerp(guide[a + 1], q - a)
                tang = (curve[min(n, j + 1)] - curve[max(0, j - 1)]).normalized()
                wide = (side - tang * side.dot(tang)).normalized()
                if not wide.length:
                    wide = tang.orthogonal().normalized()
                side = wide
                samples.append(
                    (
                        c + noise * delta,
                        wide
                        * w
                        * (0.018 + 0.982 * _ss(0.0, 0.25 if part == "Beard" else 0.30, t))
                        * (0.82 + 0.18 * sin(pi * t))
                        * (1 - 0.976 * _ss(fade, 1, t)),
                    )
                )
            first = len(bm.verts)
            strip(bm, uv0, uv1, samples, tone if tone is not None else rng.randrange(6))
            ribbon_ranges.append((first, len(bm.verts)))

        if part != "Beard":

            def edge(a):
                phi = abs(atan2(sin(a), cos(a)))
                return (
                    1.044
                    + 0.10 * math.exp(-((sin(a) / 0.212) ** 2))
                    + 0.411 * _ss(0.40, 1.36, phi)
                    + 0.70 * _ss(1.60, 2.44, phi)
                )

            for layer in range(4 if part == "Topknot" else 2):
                for i in range(368):
                    a = (i + rng.random()) * 2 * pi / 368
                    border = (
                        edge(a)
                        + rng.uniform(-0.151, -0.043)
                        - 0.018 * layer
                        + 0.021 * sin(a * 36)
                        + 0.011 * sin(a * 12)
                    )
                    curve = []
                    sweep = 0.12 * sin(3 * a) + 0.045 * cos(22 * a) + 0.126 + rng.uniform(-0.094, 0.091)
                    for j in range(20):
                        t = j / 19
                        alpha = a + sweep * sin(t * pi) + 0.035 * sin(8 * t + 6 * a) * sin(t * pi)
                        p, d = scalp(alpha, border * (1 - t) + 0.055 * t)
                        elev = (
                            -0.0003
                            + 0.0051 * _ss(0.0, 0.19, t)
                            + (0.0021 * layer + 0.0037 * cos(15 * a + 6 * t)) * sin(t * pi)
                            + 0.011 * t**6
                        )
                        curve.append(p + d * elev)
                    tuft(
                        curve,
                        rng.uniform(0.00072, 0.00152),
                        Vector((cos(a), sin(a), 0.01)),
                        rng.randrange(3) if layer < 2 else rng.randrange(1, 6),
                        0.028,
                        0.84,
                    )
            for i in range(1390):
                a = (i + rng.random()) * 2 * pi / 1390
                border = edge(a) + rng.uniform(-0.063, 0.077) + 0.022 * sin(27 * a)
                slope = 0.059 + 0.024 * cos(22 * a) + 0.061 * sin(3 * a) + rng.uniform(-0.035, 0.036)
                curve = []
                for j in range(7):
                    t = j / 6
                    p, d = scalp(a + slope * t + 0.007 * sin(5 * t + 33 * a), border - 0.18 * t)
                    curve.append(p + d * (-0.0004 + 0.0026 * _ss(0, 0.44, t) + 0.003 * t))
                tuft(
                    curve,
                    rng.uniform(0.00012, 0.00028),
                    Vector((cos(a), sin(a), 0.01)),
                    tone=rng.randrange(3),
                    noise=0.012,
                )
            # Short roots overlap the first full locks in the temporal recess.
            # A separate random stream leaves the silhouette guides unchanged.
            baby_rng = random.Random(483)
            state = rng.getstate()
            for i in range(710):
                a = baby_rng.uniform(-1.52, 1.52)
                phi = edge(a) + baby_rng.uniform(-0.014, 0.062)
                spread = 0.051 + 0.048 * sin(3 * a) + baby_rng.uniform(-0.032, 0.032)
                arc = []
                for j in range(6):
                    t = j / 5
                    p, d = scalp(a + spread * t + 0.006 * sin(3 * t + 25 * a), phi - 0.146 * t)
                    arc.append(p + d * (-0.0001 + 0.0011 * t + 0.0038 * _ss(0.24, 0.91, t)))
                tuft(
                    arc,
                    baby_rng.uniform(0.000155, 0.000375),
                    Vector((cos(a), sin(a), 0.04)),
                    tone=1,
                    noise=0.013,
                    fade=0.29,
                )
            rng.setstate(state)
            if part == "Topknot":
                # Each wave follows a moving cross-section perpendicular to its centre line.
                # Preserve the bundle's width all the way around the first bend.
                for i in range(392):
                    a = rng.random() * 2 * pi
                    rad = rng.random() ** 0.5
                    wave = sin(4 * a + rad) * 0.64 + sin(a) * 0.36
                    # Split the high fall into three overlapping, individually curled locks.
                    bundle = i % 3 - 1
                    length = 0.159 + 0.030 * bundle + 0.009 * wave + rng.uniform(-0.008, 0.006)
                    end = 0.082 - 0.033 * bundle + 0.008 * wave + rng.uniform(-0.005, 0.007)
                    line = path(
                        [
                            center + Vector(v)
                            for v in [
                                (0, 0.006, 0.100),
                                (0.001, 0.006, 0.150),
                                (0.009, 0.012, 0.181),
                                (0.038, 0.020, 0.192),
                                (0.067, 0.032, 0.178),
                                (0.084 + 0.006 * bundle, 0.057, 0.151 + 0.007 * wave - 0.013 * bundle),
                                (
                                    0.102 + 0.017 * bundle,
                                    0.076 - 0.009 * bundle,
                                    0.115 + 0.007 * wave - 0.023 * bundle,
                                ),
                                (0.130 + 0.024 * bundle, 0.086 - 0.013 * bundle, end + 0.011),
                                (length, 0.099 - 0.021 * bundle, end + 0.016),
                                (length + 0.025, 0.102 - 0.026 * bundle, end + 0.015 - 0.003 * bundle),
                                (
                                    length + 0.033 - 0.005 * bundle,
                                    0.105 - 0.021 * bundle,
                                    end + 0.024 - 0.032 * bundle,
                                ),
                                (
                                    length + 0.017 - 0.002 * bundle,
                                    0.109 - 0.016 * bundle,
                                    end + 0.027 - 0.058 * bundle,
                                ),
                            ]
                        ],
                        6,
                    )
                    curve = []
                    radii = (
                        0.019,
                        0.019,
                        0.026,
                        0.039,
                        0.041,
                        0.039,
                        0.038,
                        0.033,
                        0.025,
                        0.016,
                        0.008,
                        0.001,
                    )
                    for k, mid in enumerate(line):
                        tangent = (line[min(k + 1, len(line) - 1)] - line[max(k - 1, 0)]).normalized()
                        u = Vector((0, 1, 0)).cross(tangent).normalized()
                        v = tangent.cross(u).normalized()
                        phase = k * (4 / 6)
                        j = min(k // 6, len(radii) - 2)
                        r = radii[j] + (radii[j + 1] - radii[j]) * (k / 6 - j)
                        turn = 1.14 * sin(phase * 0.115 + 0.28 * wave) * _ss(4, 18, phase)
                        r *= 1.0 - 0.30 * _ss(9, 29, phase)
                        r *= 1.0 + 0.220 * cos(7 * a + 0.28 * phase + 0.26 * sin(3 * a))
                        curve.append(mid + r * rad * (u * cos(a + turn) + v * sin(a + turn)))
                    # Fair displaced guide positions before transporting the ribbon frame.
                    for _ in range(9):
                        curve = (
                            [curve[0]]
                            + [(l + 2 * p + r) * 0.25 for l, p, r in zip(curve, curve[1:], curve[2:])]
                            + [curve[-1]]
                        )
                    tuft(
                        curve,
                        0.00079 + rng.random() * 0.00141,
                        Vector((cos(a), sin(a), 0)),
                        noise=0.024,
                        fade=0.71,
                    )
            else:
                for s in [-1, 1]:
                    for i in range(344):
                        a = rng.uniform(-0.03, 0.052)
                        d = rng.uniform(-0.01, 0.02)
                        curve = path(
                            [
                                center + Vector(v)
                                for v in [
                                    (s * 0.06, a, 0.055),
                                    (s * (0.073 + d), a + 0.016, 0.008),
                                    (s * (0.084 + d), a + 0.027, -0.061),
                                    (s * (0.119 + d), a + 0.055, -0.118),
                                    (s * (0.108 + d), a + 0.149, -0.174),
                                    (s * (0.083 + d), a + 0.222, -0.255 + d),
                                    (s * (0.073 + d), a + 0.238, -0.371 + d * 2),
                                ]
                            ],
                            4,
                        )
                        tuft(curve, rng.uniform(0.003, 0.007), Vector((0.73, 0.71, 0)), fade=0.74)
                # A fan of layered locks fills the nape below the turban.
                for i in range(545):
                    k = rng.uniform(-1, 1)
                    side = math.copysign(1, k)
                    crest = math.cos(11 * k)
                    depth = rng.uniform(-0.02, 0.014)
                    fall = 0.188 + 0.053 * math.cos(k * 3.0) + 0.027 * crest + rng.uniform(-0.015, 0.014)
                    curve = path(
                        [
                            center + Vector(p)
                            for p in [
                                (0.065 * k, 0.078 + depth, 0.060),
                                (0.069 * k, 0.095 + depth, 0.003),
                                (0.076 * k + 0.009 * crest, 0.121 + depth, -0.050),
                                (0.112 * k, 0.149 + depth, -0.118),
                                (0.098 * k + 0.01 * crest, 0.178 + depth, -0.146),
                                (0.092 * k + 0.015 * crest, 0.201 + depth + 0.011 * crest, -fall + 0.027),
                                (0.073 * k + 0.011 * side, 0.194 + depth, -fall),
                            ]
                        ],
                        4,
                    )
                    tuft(curve, rng.uniform(0.0026, 0.0051), Vector((1, 0.12 * k, 0)), fade=0.57)
                # The vizier has a distinct, forked beard below the shared
                # short jaw hair. Both locks grow from the actual chin.
                state = rng.getstate()
                for sign in (-1, 1):
                    for i in range(206):
                        x = rng.uniform(-0.004, 0.035)
                        z = rng.uniform(-0.105, -0.091)
                        p, _, _, _ = surface.ray_cast(
                            Vector((sign * x, eye_mid.y - 0.16, eye_mid.z + z)), Vector((0, 1, 0)), 0.36
                        )
                        if p is None:
                            continue
                        q = rng.random()
                        swell = sin(x * 243 + 2 * q)
                        length = rng.uniform(0.239, 0.288) + 0.014 * swell - 0.50 * x
                        h = 0.009 * swell + 0.017 * q
                        curve = path(
                            [
                                p,
                                eye_mid + Vector((sign * (0.004 + 0.91 * x), -0.036 - h * 0.61, -0.118)),
                                eye_mid + Vector((sign * (0.009 + 0.91 * x), -0.052 - h * 0.81, -0.148)),
                                eye_mid + Vector((sign * (0.028 + 0.65 * x), -0.065 - h, -0.184)),
                                eye_mid
                                + Vector((sign * (0.030 + 0.54 * x), -0.073 - h, -0.161 - length * 0.18)),
                                eye_mid
                                + Vector((sign * (0.018 + 0.75 * x), -0.078 - h, -0.074 - length * 0.70)),
                            ],
                            4,
                        )
                        tuft(curve, rng.uniform(0.00076, 0.0017), Vector((1, 0.08, 0)), noise=0.037, fade=0.39)
                rng.setstate(state)
        else:
            features(bm, uv0, uv1, rng, body_obj, lm, eye_mid)

            def skin(x, z):
                p, n, _, _ = surface.ray_cast(
                    Vector((x, eye_mid.y - 0.16, eye_mid.z + z)), Vector((0, 1, 0)), 0.36
                )
                if p is None:
                    return None
                return p

            def cheek(alpha, z):
                radial = Vector((0.091 * sin(alpha), -0.115 * cos(alpha), 0)).normalized()
                c = center + Vector((0, 0, z))
                p, n, _, _ = surface.ray_cast(c + radial * 0.216, -radial, 0.216)
                return p, radial

            for s in (-1, 1):
                # Fan follicles through moving elliptical cross-sections.
                # The crest twists onto the upper surface as the tips turn.
                for i in range(525):
                    phi = 2 * pi * rng.random()
                    radius = rng.random() ** 0.42
                    seed = rng.random()
                    x0 = -0.0017 + 0.019 * seed**1.68
                    z0 = -0.0559 + 0.00265 * sin(phi) - 0.0061 * seed
                    root = skin(s * x0, z0)
                    if root is None:
                        continue
                    tip = 0.045 + rng.uniform(-0.005, 0.005) + 0.004 * seed - 0.007 * (1.0 - seed) ** 4
                    curl = 0.004 + 0.0035 * sin(3 * phi) + rng.uniform(-0.0015, 0.0015)
                    ripple = rng.uniform(0, 2 * pi)
                    curve = []
                    for j in range(19):
                        t = j / 18
                        x = x0 + (tip - x0) * t**1.085
                        sweep = _ss(-0.003, 0.038, x)
                        roll = phi + 0.79 * sweep + 0.43 * sin(4.0 * sweep + phi)
                        size = (
                            radius * (0.53 + 0.62 * _ss(0.0, 0.016, x)) * (1.0 - 0.82 * _ss(0.021, 0.048, x))
                        )
                        z = -0.0591 - 0.0158 * sweep + curl * _ss(0.034, 0.049, x)
                        z += (0.0065 * sin(roll) + 0.0017 * sin(3 * phi + 6 * t)) * size
                        z += 0.00062 * sin(t * 13 + ripple) + 0.0016 * t * t * sin(4 * phi + 5 * t)
                        y = -0.1478 + 0.022 * _ss(0.004, 0.044, x)
                        y -= 0.0096 + 0.0033 * sin(pi * sweep) + 0.0059 * size * cos(roll)
                        y += 0.00135 * sin(ripple + 7 * t) * size
                        mix = _ss(0.0, 0.255, t)
                        curve.append(
                            Vector((s * x, root.y * (1 - mix) + y * mix, eye_mid.z + z0 * (1 - mix) + z * mix))
                        )
                    tuft(
                        curve,
                        rng.uniform(0.00019, 0.00054),
                        Vector((0.03, 0.57 * cos(phi), 1.0)),
                        noise=0.016,
                        fade=0.67,
                    )
                # Short hairs under the septum grow downwards and fan out,
                # with a scruffy edge over the central bow of the lip.
                for i in range(86):
                    x = rng.uniform(-0.0009, 0.007)
                    depth = rng.uniform(0.008, 0.0145)
                    p = skin(s * x, rng.uniform(-0.056, -0.052))
                    if p is None:
                        continue
                    curl = rng.uniform(0.003, 0.012)
                    dy = rng.uniform(0.010, 0.015)
                    curve = [
                        p + Vector((s * curl * t * t, -dy * sin(t * 1.83), -depth * t))
                        for t in (j / 7 for j in range(8))
                    ]
                    tuft(curve, 0.00038, Vector((1, 0.2, 0.12)), noise=0.011, fade=0.31)
                for i in range(1860):
                    a = rng.uniform(-0.021, 1.246)
                    w = rng.random()
                    # Dense chin tuft, shallow dip beside the lip and a graduated temple.
                    z = (
                        -0.079
                        - 0.018 * _ss(0.037, 0.159, a)
                        + 0.023 * _ss(0.15, 0.62, a)
                        + 0.069 * _ss(0.63, 1.244, a)
                    )
                    z += 0.012 * _ss(1.07, 1.24, a) - 0.018 * w + rng.uniform(-0.006, 0.001)
                    lower = -0.105 + 0.041 * _ss(0.24, 1.21, a)
                    length = (
                        0.018
                        + 0.050 * math.exp(-((a / 0.214) ** 2))
                        + 0.010 * w
                        + rng.uniform(-0.007, 0.006)
                        + 0.011 * _ss(0.52, 1.09, a)
                    )
                    curve = []
                    curl = sin(40 * a + 1.2 * w)
                    lock = round((a + 0.013 * sin(15 * a)) / 0.128) * 0.128
                    length += 0.0035 * sin(32 * lock) + 0.0025 * cos(14 * lock)
                    for j in range(12):
                        t = j / 11
                        alpha = (
                            a * (1 - 0.20 * t**1.43)
                            + 0.010 * sin(t * 6 + 23 * a + 4.4 * w)
                            + 0.035 * (w - 0.5) * t
                        )
                        # Hair flows in small groups. Converge at the ends and
                        # comb along the contour towards the centre of the chin.
                        join = _ss(0.22, 1, t)
                        alpha += (
                            (lock - a) * 0.12 * join - 0.125 * a * join + 0.018 * sin(6 * t + 24 * a + w) * t
                        )
                        alpha *= 1 - 0.50 * (1 - _ss(0.11, 0.29, a)) * join
                        zz = z - length * t
                        target_z = (
                            -0.108
                            - 0.046 * math.exp(-((a / 0.259) ** 2))
                            + 0.071 * _ss(0.30, 1.35, 0.8 * a + 0.2 * lock)
                        )
                        zz = (
                            zz * (1 - 0.68 * join)
                            + (target_z + 0.0015 * cos(36 * a) + 0.007 * (w - 0.5)) * 0.68 * join
                        )
                        p, d = cheek(s * alpha, max(zz, lower))
                        if p is None:
                            break
                        protrude = (
                            -0.00034
                            + 0.0033 * _ss(0.0, 0.57, t)
                            + (0.0020 * w + 0.0009 * curl + 0.0009 * cos(37 * a)) * sin(t * pi)
                        )
                        p += d * protrude
                        p.z = eye_mid.z + zz
                        p.y += (0.208 + 0.027 * cos(25 * a)) * max(0, lower - zz)
                        curve.append(p)
                    if len(curve) > 5:
                        tuft(
                            curve,
                            rng.uniform(0.00017, 0.00039),
                            Vector((cos(a), s * sin(a), 0.04)),
                            noise=0.021,
                            fade=0.61,
                        )
                # Fine short guard hairs bridge the gaps between the longer locks.
                for i in range(1150):
                    a = rng.uniform(0.026, 1.29)
                    w = rng.random()
                    top = -0.084 - 0.009 * _ss(0.047, 0.159, a) + 0.023 * _ss(0.15, 0.62, a)
                    top += 0.069 * _ss(0.63, 1.244, a) + 0.012 * _ss(1.07, 1.24, a)
                    bottom = -0.108 + 0.051 * _ss(0.26, 1.22, a)
                    z = top + (bottom - top) * w + rng.uniform(-0.004, 0.005)
                    length = rng.uniform(0.009, 0.021)
                    flow = rng.uniform(-0.161, -0.052) * a - 0.024 * sin(4 * a)
                    curve = []
                    for j in range(6):
                        t = j / 5
                        p, d = cheek(s * (a + flow * t), max(bottom, z - length * t))
                        if p is None:
                            break
                        p += d * (-0.0005 + 0.0032 * _ss(0, 0.79, t))
                        p.z = eye_mid.z + z - length * t
                        curve.append(p)
                    if len(curve) == 6:
                        tuft(
                            curve,
                            rng.uniform(0.00017, 0.00031),
                            Vector((cos(a), s * sin(a), 0.06)),
                            noise=0.019,
                            fade=0.43,
                        )
        assert count > 300
        mesh = bpy.data.meshes.new(name)
        mesh.materials.append(mat)
        if part == "Beard":
            mesh.materials.append(brow)
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()

        # Smooth the apparent surface across neighbouring cards. Preserve
        # the winding sign on the back of each two-sided strip.
        normals = [v.normal.copy() for v in mesh.vertices]
        for v in mesh.vertices:
            n = v.normal
            radial = v.co - center
            radial.z = max(-0.013, radial.z * 0.75)
            radial.normalize()
            if radial.dot(n) < 0:
                radial.negate()
            normals[v.index] = n.lerp(radial, 0.89 if part != "Beard" else 0.78).normalized()
        # Keep a continuous shading frame along each guide. A single sign
        # reversal in a rolled card otherwise produces a sharp specular step.
        for first, last in ribbon_ranges:
            shared = []
            for i in range(first, last, 2):
                n = normals[i]
                other = normals[i + 1]
                n = (n + other if n.dot(other) >= 0 else n - other).normalized()
                if shared and shared[-1].dot(n) < 0:
                    n.negate()
                shared.append(n)
            for _ in range(3):
                shared = (
                    [shared[0]]
                    + [(a + 2 * b + c).normalized() for a, b, c in zip(shared, shared[1:], shared[2:])]
                    + [shared[-1]]
                )
            for j, n in enumerate(shared):
                normals[first + j * 2] = n
                normals[first + j * 2 + 1] = n
        mesh.normals_split_custom_set_from_vertices(normals)

        ob = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(ob)
        ob.vertex_groups.new(name="head").add(list(range(len(mesh.vertices))), 1, "REPLACE")
        ob.modifiers.new("Armature", "ARMATURE").object = arm_obj
        transmission = fibre_depth(mesh, center, mat)
        result[name] = dict(
            locks=count,
            fibre_depth=transmission,
            brow_and_lash_faces=sum(f.material_index == 1 for f in mesh.polygons),
        )
        if part == "Beard":
            assert result[name]["brow_and_lash_faces"] > 1400

    for name in ("Topknot", "CourtHair", "Beard"):
        make(name)
    return result


def features(bm, uv0, uv1, rng, body_obj, lm, eye_mid):
    # Keep eyebrow roots on skin. Never project onto the transplantable
    # eyelash cards, lacrimal shell, or the surface of the eyeball itself.
    mesh = body_obj.data
    xyz = [v.co.copy() for v in mesh.vertices]
    bvh_body = BVHTree.FromPolygons(xyz, [tuple(f.vertices) for f in mesh.polygons if f.material_index == 0])
    eyes = BVHTree.FromPolygons(xyz, [tuple(f.vertices) for f in mesh.polygons if f.material_index == 4])

    for sx in (-1.0, 1.0):
        n_bcards = 556
        for bi in range(n_bcards):
            t = (bi + 0.5) / n_bcards
            bx = sx * (0.0106 + t * 0.0469)
            brow_center_z = eye_mid.z + 0.0054 + 0.0186 * _ss(0.0, 0.77, t) - 0.0077 * _ss(0.65, 1.0, t)
            row_off = (
                rng.uniform(-0.00555, 0.00555)
                * (0.74 + 0.26 * _ss(0.0, 0.25, t))
                * (1.0 - 0.56 * _ss(0.58, 1.0, t))
            )
            bz = brow_center_z + row_off
            probe = Vector((bx, eye_mid.y - 0.09, bz))
            hit, hn, _, _ = bvh_body.ray_cast(probe, Vector((0.0, 1.0, 0.0)), 0.16)
            if hit is None:
                continue
            hn_u = hn.normalized()
            ang_f = (
                0.89 * (1.0 - _ss(0.0, 0.20, t))
                + 0.45 * (1.0 - _ss(0.32, 0.70, t))
                - 0.36 * _ss(0.64, 1.0, t)
                + rng.uniform(-0.06, 0.06)
            )
            flow = Vector((sx * math.cos(ang_f), 0.08, math.sin(ang_f))).normalized()
            flow = (flow - hn_u * flow.dot(hn_u)).normalized()
            side_b = hn_u.cross(flow).normalized()
            blen = rng.uniform(0.0045, 0.0068) * (0.68 + 0.32 * math.sin(t * math.pi))
            bw = (
                rng.uniform(0.00047, 0.00073)
                * (0.71 + 0.29 * _ss(0.0, 0.24, t))
                * (1.0 - 0.48 * _ss(0.56, 1.0, t))
            )
            p0 = hit + hn_u * 0.00015
            q1 = hit + flow * (blen * 0.50)
            h1, n1, _, _ = bvh_body.find_nearest(q1)
            p1 = (h1 + n1.normalized() * 0.00063) if h1 is not None else (q1 + hn_u * 0.00063)
            q2 = hit + flow * blen
            h2, n2, _, _ = bvh_body.find_nearest(q2)
            p2 = (h2 + n2.normalized() * 0.00054) if h2 is not None else (q2 + hn_u * 0.00054)
            v0l, v0r = bm.verts.new(p0 - side_b * (0.5 * bw)), bm.verts.new(p0 + side_b * (0.5 * bw))
            v1l, v1r = bm.verts.new(p1 - side_b * (0.46 * bw)), bm.verts.new(p1 + side_b * (0.46 * bw))
            v2l, v2r = bm.verts.new(p2 - side_b * (0.34 * bw)), bm.verts.new(p2 + side_b * (0.34 * bw))
            for qv, (va, vb) in (((v0l, v0r, v1r, v1l), (0.06, 0.52)), ((v1l, v1r, v2r, v2l), (0.52, 0.94))):
                f = bm.faces.new(qv)
                f.smooth = True
                f.material_index = 1
                off = 0.75 + (bi % 4) / 32
                f.loops[0][uv0].uv = (off + 0.0008, va)
                f.loops[1][uv0].uv = (off + 0.03045, va)
                f.loops[2][uv0].uv = (off + 0.03045, vb)
                f.loops[3][uv0].uv = (off + 0.0008, vb)
                for lp in f.loops:
                    lp[uv1].uv = lp[uv0].uv

    eye_l_v = Vector(lm["eye_l"])
    eye_r_v = Vector(lm["eye_r"])
    for ec, sx in ((eye_l_v, +1.0), (eye_r_v, -1.0)):
        n_seg = 32
        r_bot, r_top = [], []
        for si in range(n_seg + 1):
            t_l = si / n_seg
            lx = ec.x + sx * (-0.0096 + t_l * 0.0213)
            direction = Vector((0.0, 1.0, 0.0))
            # Find the upper boundary of the exposed globe from the front.
            # The lid edge follows this individual's mesh on each side.
            for k in range(61):
                lz = ec.z + 0.006 - k * 0.00014
                start = Vector((lx, ec.y - 0.05, lz))
                _, _, _, de = eyes.ray_cast(start, direction, 0.10)
                _, _, _, dh = bvh_body.ray_cast(start, direction, 0.10)
                if de is not None and (dh is None or de < dh):
                    break
            else:
                raise RuntimeError(f"Missing visible globe at {lx}")
            lz += 0.00043
            probe_l = Vector((lx, ec.y - 0.06, lz))
            hit_l, hn_l, _, _ = bvh_body.ray_cast(probe_l, Vector((0.0, 1.0, 0.0)), 0.12)
            if hit_l is None:
                continue
            hn_lu = hn_l.normalized()
            root_l = hit_l + hn_lu * 0.00016
            out_l = Vector(
                (sx * (-0.10 + 0.32 * t_l), -0.88, 0.31 + 0.10 * math.sin(t_l * math.pi))
            ).normalized()
            llen = (0.0010 + 0.0028 * math.sin(t_l * math.pi) ** 0.8) * (0.48 + 0.52 * _ss(0.0, 0.32, t_l))
            r_bot.append((t_l, bm.verts.new(root_l)))
            r_top.append((t_l, bm.verts.new(root_l + out_l * llen)))
        assert len(r_bot) == n_seg + 1
        # Fine, irregular bundles follow the edge of the tarsal plate.
        # Each blade lifts away from the eyelid then bends up toward
        # the outer canthus. Shared lash atlas row, two-sided shading.
        for si in range(93):
            t = (si + rng.uniform(0.05, 0.95)) / 93
            frac, idx = math.modf(t * n_seg)
            root = r_bot[int(idx)][1].co.lerp(r_bot[int(idx) + 1][1].co, frac)
            root.z += rng.uniform(-0.00013, 0.00013)
            arc = math.sin(t * math.pi)
            lng = (0.0019 + 0.0035 * arc + 0.00055 * t) * rng.uniform(0.78, 1.15)
            width = rng.uniform(0.00017, 0.00032) * (0.68 + 0.32 * arc)
            direction = Vector((sx * (0.34 * t - 0.05 + rng.uniform(-0.14, 0.16)), -1, 0))
            curl = rng.uniform(0.35, 0.68)
            uv_shift = 0.75 + 0.03125 * (si % 3)
            last = None
            for k, u in enumerate((0.0, 0.36, 0.71, 1.0)):
                pt = root + direction * (lng * u) + Vector((0, 0, lng * (curl * u * u - 0.13 * u)))
                w = Vector((width * (1 - 0.85 * u * u), 0, 0))
                pair = (bm.verts.new(pt - w), bm.verts.new(pt + w))
                if last:
                    f = bm.faces.new((last[0], last[1], pair[1], pair[0]))
                    f.smooth = True
                    f.material_index = 1
                    for lp, (a, b) in zip(f.loops, ((0, k - 1), (1, k - 1), (1, k), (0, k))):
                        lp[uv0].uv = lp[uv1].uv = (uv_shift + 0.0012 + a * 0.0288, 0.09 + 0.257 * b)
                last = pair

        for si in range(len(r_bot) - 1):
            u0_l = 0.878 + 0.119 * r_bot[si][0]
            u1_l = 0.878 + 0.119 * r_bot[si + 1][0]
            fl = bm.faces.new((r_bot[si][1], r_bot[si + 1][1], r_top[si + 1][1], r_top[si][1]))
            fl.smooth = True
            fl.material_index = 1
            fl.loops[0][uv0].uv = (u0_l, 0.10)
            fl.loops[1][uv0].uv = (u1_l, 0.10)
            fl.loops[2][uv0].uv = (u1_l, 0.88)
            fl.loops[3][uv0].uv = (u0_l, 0.88)
            for lp in fl.loops:
                lp[uv1].uv = lp[uv0].uv


def _extract_thegenie_scalp_emitter(body_obj: bpy.types.Object, lm: Dict[str, Any]) -> bpy.types.Object:

    eye_mid = Vector(lm["eye_mid"])
    hc = Vector(lm["head_center"])
    bm = bmesh.new()
    bm.from_mesh(body_obj.data)
    bm.verts.ensure_lookup_table()
    keep = set()
    for f in bm.faces:
        if f.material_index != 0:
            continue
        c = f.calc_center_median()
        dz = c.z - eye_mid.z
        dy = c.y - hc.y
        adx = abs(c.x)
        ear_e2 = ((dy - 0.022) / 0.024) ** 2 + ((dz + 0.018) / 0.030) ** 2
        is_outer_ear = (adx > 0.068) and (ear_e2 < 1.0)
        forehead_z = 0.0535 - 0.0020 * _ss(0.040, 0.062, adx)
        in_top = (dz > forehead_z) and (dy > -0.115)
        in_temple = (adx > 0.042) and ((-0.024 < dy <= 0.056 and -0.032 < dz < 0.072))
        in_back = (dy > 0.002) and (dz > -0.074 + 0.012 * _ss(0.038, 0.068, adx))
        if (in_top or in_temple or in_back) and (not is_outer_ear):
            keep.add(f)

    del_f = [f for f in bm.faces if f not in keep]
    bmesh.ops.delete(bm, geom=del_f, context="FACES")
    loose = [v for v in bm.verts if not v.link_faces]
    if loose:
        bmesh.ops.delete(bm, geom=loose, context="VERTS")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = True
    me = bpy.data.meshes.new("_TheGenie_Scalp_Emitter")
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new("_TheGenie_Scalp_Emitter", me)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def groom(body_obj, arm_obj, lm, lib):
    col = bpy.context.scene.collection
    scalp_obj = _extract_thegenie_scalp_emitter(body_obj, lm)

    needed_nodes = ["Generate Hair Curves", "Curl Hair Curves", "Frizz Hair Curves"]
    with bpy.data.libraries.load(str(HAIR_ASSETS_BLEND), link=False) as (data_from, data_to):
        data_to.node_groups = [n for n in needed_nodes if n in data_from.node_groups]

    curves_data = bpy.data.hair_curves.new("TheGenie_Procedural_Waves_Curves")
    curves_obj = bpy.data.objects.new("TheGenie_Procedural_Waves_Curves", curves_data)
    col.objects.link(curves_obj)
    curves_obj.data.surface = scalp_obj

    ng = bpy.data.node_groups.new("TheGenie_Procedural_Waves_Stack", "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    n_out = ng.nodes.new("NodeGroupOutput")
    n_obj = ng.nodes.new("GeometryNodeObjectInfo")
    n_obj.inputs["Object"].default_value = scalp_obj
    n_gen = ng.nodes.new("GeometryNodeGroup")
    n_gen.node_tree = bpy.data.node_groups["Generate Hair Curves"]
    n_curl = ng.nodes.new("GeometryNodeGroup")
    n_curl.node_tree = bpy.data.node_groups["Curl Hair Curves"]
    n_frizz = ng.nodes.new("GeometryNodeGroup")
    n_frizz.node_tree = bpy.data.node_groups["Frizz Hair Curves"]

    ng.links.new(n_obj.outputs["Geometry"], n_gen.inputs["Hair Surface"])
    n_gen.inputs["Surface Source"].default_value = "Input"
    n_gen.inputs["Hair Length"].default_value = 0.115
    n_gen.inputs["Control Points"].default_value = 12
    n_gen.inputs["Density"].default_value = 72000.0

    ng.links.new(n_gen.outputs[0], n_curl.inputs[0])
    n_curl.inputs["Factor"].default_value = 0.85
    n_curl.inputs["Radius"].default_value = 0.011
    n_curl.inputs["Frequency"].default_value = 1.3

    ng.links.new(n_curl.outputs[0], n_frizz.inputs[0])
    n_frizz.inputs["Factor"].default_value = 0.60
    n_frizz.inputs["Distance"].default_value = 0.0028

    ng.links.new(n_frizz.outputs[0], n_out.inputs["Geometry"])
    mod_stack = curves_obj.modifiers.new("TheGenieProceduralHair", "NODES")
    mod_stack.node_group = ng

    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    ev_data = curves_obj.evaluated_get(deps).data
    n_curves = len(ev_data.curves) if hasattr(ev_data, "curves") else 0

    assert n_curves > 500
    guide_vectors = []
    curve_roots: List[Tuple[Vector, Vector]] = []
    if n_curves > 0:
        pos_attr = ev_data.attributes.get("position")
        all_pts = [Vector(p.vector) for p in pos_attr.data] if pos_attr else []
        for c in ev_data.curves:
            p0 = c.first_point_index
            n_p = c.points_length
            if n_p < 2:
                continue
            r_pt = all_pts[p0]
            t_pt = all_pts[p0 + n_p - 1]
            curve_roots.append((r_pt, t_pt - r_pt))

            guide_vectors.append(
                [all_pts[p0 + j] - r_pt - (t_pt - r_pt) * (j / (n_p - 1)) for j in range(n_p)]
            )
    stats = build_locks(curve_roots, body_obj, lm, guide_vectors, arm_obj, atlas(), lib)
    stats.update(curves=n_curves, nodes=needed_nodes, library=HAIR_ASSETS_BLEND.name, atlas=SPEC["atlas_res"])
    print(stats, flush=True)
    (BASE / "work/hair.json").write_text(json.dumps(stats, indent=2))
    bpy.data.objects.remove(curves_obj, do_unlink=True)
    bpy.data.objects.remove(scalp_obj, do_unlink=True)
