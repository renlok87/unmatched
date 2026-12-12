"""Head-rooted waves, plait, baby hairs and brows for both outfits."""

from __future__ import annotations
from red_output import write_text
import math
from typing import Dict, List, Tuple, Any
from math import sin, cos, pi, tau
import random
import bpy
import bmesh
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from PIL import Image, ImageDraw
from scipy.interpolate import CubicSpline
from red_master import HAIR_ASSETS_BLEND, TEX_DIR, WORK_DIR, _ss
import json


def _extract_red_scalp_emitter(body_obj: bpy.types.Object, lm: Dict[str, Any]) -> bpy.types.Object:
    """Extract a scalp surface directly from the welded head."""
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
        in_temple = (adx > 0.042) and (-0.024 < dy <= 0.056 and -0.032 < dz < 0.072)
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
    me = bpy.data.meshes.new("_LittleRed_Scalp_Emitter")
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new("_LittleRed_Scalp_Emitter", me)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def guides(body_obj, lm, col):
    scalp_obj = _extract_red_scalp_emitter(body_obj, lm)

    needed_nodes = ["Generate Hair Curves", "Curl Hair Curves", "Frizz Hair Curves"]
    with bpy.data.libraries.load(str(HAIR_ASSETS_BLEND), link=False) as (data_from, data_to):
        data_to.node_groups = [n for n in needed_nodes if n in data_from.node_groups]

    curves_data = bpy.data.hair_curves.new("LittleRed_Procedural_Waves_Curves")
    curves_obj = bpy.data.objects.new("LittleRed_Procedural_Waves_Curves", curves_data)
    col.objects.link(curves_obj)
    curves_obj.data.surface = scalp_obj

    ng = bpy.data.node_groups.new("LittleRed_Procedural_Waves_Stack", "GeometryNodeTree")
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
    n_gen.inputs["Hair Length"].default_value = 0.075
    n_gen.inputs["Control Points"].default_value = 12
    n_gen.inputs["Density"].default_value = 48000.0

    ng.links.new(n_gen.outputs[0], n_curl.inputs[0])
    n_curl.inputs["Factor"].default_value = 0.85
    n_curl.inputs["Radius"].default_value = 0.0068
    n_curl.inputs["Frequency"].default_value = 1.6

    ng.links.new(n_curl.outputs[0], n_frizz.inputs[0])
    n_frizz.inputs["Factor"].default_value = 0.29
    n_frizz.inputs["Distance"].default_value = 0.0015

    ng.links.new(n_frizz.outputs[0], n_out.inputs["Geometry"])
    mod_stack = curves_obj.modifiers.new("LittleRedProceduralHair", "NODES")
    mod_stack.node_group = ng

    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    ev_data = curves_obj.evaluated_get(deps).data
    n_curves = len(ev_data.curves) if hasattr(ev_data, "curves") else 0
    print(
        f"  [HairLib] Blender 5.2 Procedural Hair Nodes generated {n_curves} real 3D wavy hair curves!",
        flush=True,
    )

    curve_roots: List[Tuple[Vector, Vector]] = []
    if n_curves > 0:
        pos_attr = ev_data.attributes.get("position")
        all_pts = [Vector(p.vector) for p in pos_attr.data] if pos_attr else []
        for c in ev_data.curves:
            p0 = c.first_point_index
            n_p = c.points_length
            if n_p < 2:
                continue
            curve_roots.append(np.array([q[:] for q in all_pts[p0 : p0 + n_p]]))

    if len(curve_roots) < 250:
        raise RuntimeError(f"Missing Blender Essentials groom {len(curve_roots)}")
    curves_obj.hide_render = scalp_obj.hide_render = True
    curves_obj.hide_set(True)
    scalp_obj.hide_set(True)
    return curve_roots


def strand_atlas(curves):
    """Eight varying densities. Residual bends come directly from the evaluated curl stack."""
    rng = np.random.default_rng(231)
    rgba = Image.new("RGBA", (2048, 2048), (86, 58, 36, 0))
    brush = ImageDraw.Draw(rgba)
    t = np.linspace(0, 1, 100)
    for band in range(8):
        for _ in range([232, 195, 151, 106, 77, 38, 17, 82][band]):
            guide = curves[rng.integers(len(curves))]
            curl = guide[:, 0] - np.linspace(guide[0, 0], guide[-1, 0], len(guide))
            x0 = rng.uniform(-99, 99)
            freq = rng.uniform(1, 2.8)
            phase = rng.uniform(0, tau)
            w = rng.choice([1, 1, 2, 2, 3, 3])
            x = x0 * (1 - 0.65 * t**3) + np.sin(tau * freq * t + phase) * rng.uniform(2, 10)
            x += np.interp(t, np.linspace(0, 1, len(curl)), np.clip(curl * 1420, -12, 12))
            ix = 128 + band * 256
            warmth = rng.uniform(0.65, 1.21)
            hue = np.array([109, 79, 58]) if band != 7 else np.array([72, 49, 34])
            if band != 7 and rng.random() < 0.182:
                hue = np.array([142, 108, 78])
            value = warmth * (0.708 + 0.246 * np.sin(t * pi * 0.78) + 0.09 * np.sin(phase + t * 9))
            # Shadow over the first centimetres, uneven glints toward the tips.
            if band < 7:
                value *= 0.81 + 0.19 * np.minimum(1, t / 0.36) + 0.048 * np.cos(t * 16.3 + 3 * phase)
            y = 2047 - t * rng.uniform(1630, 2044)
            for k in range(1, len(t)):
                colour = tuple(np.minimum(255, hue * value[k]).astype(int))
                brush.line(
                    [(ix + x[k - 1], y[k - 1]), (ix + x[k], y[k])],
                    fill=(*colour, int(255 * min(1, (1 - t[k]) * 10, t[k] * 21))),
                    width=int(max(1, w * (1 - 0.67 * t[k] ** 3))),
                )
    base = TEX_DIR / "T_LittleRed_Hair_BC.png"
    # Short, densely packed fibres need their own sub-card normal field. Derive
    # slopes across the strands from alpha coverage and relative fibre luminance.
    from scipy.ndimage import gaussian_filter

    # Resolve fractional coverage before the mask is sampled on a narrow ribbon.
    img = np.asarray(rgba, np.float32) / 255
    # The long-axis grain must survive sampling a 256 texel-wide card at
    # portrait distance. Layer groups of five to twelve fibres at two scales
    # over the individual, independently curled Essentials guides.
    yy, xx = np.mgrid[0:2048, 0:256].astype(np.float32)
    for band in range(7):
        start = band * 256
        chroma = img[:, start : start + 256, :3]
        v = 1.0 - yy / 2048
        u = (xx - 128) / (1 - 0.55 * v**3) + 128
        u += 3.6 * np.sin(7 * v + 1.2 * band + 0.038 * xx) + 2.1 * np.cos(v * 14 + 0.055 * xx + band)
        comb = np.clip(
            0.48 * np.sin(0.31 * u + 0.65 * band)
            + 0.31 * np.cos(0.47 * u + band)
            + 0.29 * np.sin(0.91 * u + 2.2 * band)
            + 0.24 * np.sin(0.144 * u - 0.95 * band),
            -1,
            1,
        )
        glints = np.maximum(0.0, comb) ** 2 * (0.67 + 0.33 * np.cos(9 * v - 1.18 * band))
        chroma *= np.clip(
            1
            + comb[..., None] * np.array([0.31, 0.36, 0.4], np.float32)
            + glints[..., None] * np.array([0.20, 0.28, 0.34], np.float32),
            0.48,
            1.84,
        )
        chroma[:] = np.minimum(chroma, 0.923)
        # A colour change alone leaves a straight, opaque card edge in the
        # highlights. Break the edge into groups that taper at different rates.
        yarn = np.cos(0.072 * u + 0.72 * band + 5.7 * v) + 0.33 * np.sin(0.226 * u + 2.1 * band)
        edge = np.abs((u - 128) / 110) + 0.087 * yarn
        fade = np.clip((1.09 - edge) * 2.17, 0, 1)
        img[:, start : start + 256, 3] *= 0.10 + 0.90 * fade * fade * (3.0 - 2.0 * fade)
        chroma *= (0.94 + 0.059 * yarn + 0.047 * np.sin(0.21 * u - band + 6.7 * v))[..., None]
        np.clip(chroma, 0, 1, out=chroma)
    alpha = gaussian_filter(img[..., 3], (0.86, 0.54))
    img[..., 3] = np.clip(alpha * 1.08, 0, 1)
    rgba = Image.fromarray(np.rint(img * 255).astype(np.uint8))
    rgba.save(base)
    relief = gaussian_filter(img[..., 3] * 0.35 + img[..., 0] * 0.65, (1.36, 0.93))
    dy, dx = np.gradient(relief)
    slopes = np.stack([-dx * 1.86, -dy * 1.4, np.ones_like(dx)], axis=-1)
    slopes /= np.linalg.norm(slopes, axis=-1, keepdims=True)
    normal = np.clip(127.5 + 127.5 * slopes, 0, 255).astype(np.uint8)
    Image.fromarray(normal).save(TEX_DIR / "T_LittleRed_Hair_Normal_DX.png")
    rgba.getchannel("A").save(TEX_DIR / "T_LittleRed_Hair_Alpha.png")
    return base


class Locks:
    def __init__(self, name, rig, col, mats):
        self.name, self.rig, self.col, self.mats = name, rig, col, mats
        self.points, self.faces, self.uv, self.weights, self.slots = [], [], [], [], []
        self.count = 0

    def strip(self, pts, width, side, band, slot=0, fall=False):
        self.count += 1
        start = len(self.points)
        previous = None
        for i, p in enumerate(pts):
            t = i / (len(pts) - 1)
            axis = Vector(side(t) if callable(side) else side)
            axis.normalize()
            bend = Vector(pts[min(i + 1, len(pts) - 1)]) - Vector(pts[max(0, i - 1)])
            axis -= bend.normalized() * axis.dot(bend.normalized())
            if axis.length < 0.1:
                axis = bend.orthogonal()
            axis.normalize()
            if previous is not None and len(pts) > 6:
                # Transport along the curl. A near-parallel reference vector used to
                # twist the strip through 180 degrees at some bends.
                carried = previous - bend.normalized() * previous.dot(bend.normalized())
                if axis.dot(carried) < 0:
                    axis.negate()
                axis = (0.57 * carried + 0.43 * axis).normalized()
            previous = axis.copy()
            w = width * (0.60 + 0.40 * math.sin(pi * t)) * (1 - 0.92 * t**4)
            # Taper roots as well as ends. Keep short temple cards behind the fringe.
            w *= 0.12 + 0.88 * _ss(0, 0.14 if len(pts) < 9 else 0.087, t)
            if not slot:
                # Fade smoothly across the temple. A hard width change at the
                # brow leaves visible steps in a three-quarter portrait.
                fringe = _ss(1.468, 1.503, p[2]) * _ss(1.607, 1.578, p[2]) * _ss(-0.026, -0.066, p[1])
                # Split the broad outer highlights at the parting and temple.
                # Preserve the roots, the compact underlayer and brow cards.
                if len(pts) > 18:
                    temple = _ss(1.438, 1.516, p[2]) * _ss(0.032, -0.058, p[1])
                    fine = (0.54 + 0.46 * abs(sin(1.21 * self.count))) * temple
                    w *= 1.0 - fine * (0.425 + 0.22 * sin(t * 13.1 + self.count))
                w *= 1.0 - 0.944 * fringe * (1 - _ss(0.051, 0.078, abs(float(p[0]))))
            if self.name == "HairBare" and not slot:
                # Asymmetric root lift around the side part and a round occiput.
                x, y, z = p
                lift = math.exp(-(((x + 0.009) / 0.066) ** 2 + ((y + 0.025) / 0.091) ** 2))
                up = _ss(1.558, 1.657, z) * (0.002 + 0.0115 * lift)
                # Keep the longest waves outside the ruched neckline. Stagger
                # individual tips on the free side instead of ending in a flat fan.
                outer = _ss(0.074, 0.13, y)
                y += outer * (
                    0.035 * math.exp(-(((z - 1.349) / 0.076) ** 2))
                    + 0.016 * math.exp(-(((z - 1.236) / 0.098) ** 2))
                )
                free_curl = _ss(1.503, 1.385, z) * _ss(0.058, 0.086, x) * _ss(-0.018, -0.098, y)
                phase = 0.44 * sin(self.count * 0.54) + 0.27 * cos(self.count * 0.23)
                x += free_curl * 0.012 * sin((z - 1.398) * 77.0 + 0.45 + phase)
                y -= free_curl * (0.010 + 0.010 * cos(69.0 * (z - 1.38)))
                x -= free_curl * 0.008 * _ss(1.406, 1.355, z)
                p = Vector((x * (1 + up * 1.8), y - 0.16 * up, z + up))
            for j in range(2):
                self.points.append(Vector(p) + (j - 0.5) * float(w) * axis)
                self.uv.append(((band + 0.013 + 0.974 * j) / 8, 0.008 + 0.984 * t))
                self.weights.append(_ss(1.509, 1.375, p[2]) if fall else 0.0)
            if i:
                k = start + 2 * i
                self.faces.append((k - 2, k - 1, k + 1, k))
                self.slots.append(slot)

    def mesh(self):
        me = bpy.data.meshes.new("SK_LittleRed_" + self.name)
        me.from_pydata(self.points, [], self.faces)
        for m in self.mats:
            me.materials.append(m)
        layer = me.uv_layers.new(name="UVMap")
        for f, mi in zip(me.polygons, self.slots):
            f.material_index = mi
            f.use_smooth = True
            for idx in f.loop_indices:
                layer.data[idx].uv = self.uv[me.loops[idx].vertex_index]
        me.update()
        # Blend neighbouring filament normals in a 4 mm radius. Opposite card
        # faces remain opposite, avoiding broad flat lacquer highlights.
        from scipy.spatial import cKDTree

        n = len(me.vertices)
        points = np.empty((n, 3), np.float32)
        normals = np.empty_like(points)
        me.vertices.foreach_get("co", points.ravel())
        me.vertex_normals.foreach_get("vector", normals.ravel())
        tree = cKDTree(points)
        shaded = normals.copy()
        for base in range(0, n, 2048):
            group = slice(base, base + 2048)
            dist, inds = tree.query(points[group], 22)
            nearby = normals[inds]
            alignment = (nearby * normals[group, None]).sum(axis=2)
            weight = np.exp(-((dist / 0.0044) ** 2)) * np.sign(alignment)
            mean = (nearby * weight[:, :, None]).sum(axis=1)
            mean /= np.maximum(1e-6, np.linalg.norm(mean, axis=1, keepdims=True))
            shaded[group] = normals[group] * 0.30 + mean * 0.70
        shaded /= np.maximum(1e-6, np.linalg.norm(shaded, axis=1, keepdims=True))
        # A coherent volume normal across the crown removes rectangular specular
        # breaks. Preserve the sign appropriate to each side of the strand mesh.
        volume = (points - np.array([0, -0.010, 1.545])) / np.array([0.082, 0.109, 0.117])
        volume /= np.maximum(1e-8, np.linalg.norm(volume, axis=1, keepdims=True))
        outward = np.sign((volume * shaded).sum(axis=1))[:, None]
        h = np.clip((points[:, 2] - 1.586) / 0.053, 0, 1)
        h = (h * h * (3 - 2 * h))[:, None] * 0.82
        shaded = shaded * (1 - h) + h * volume * outward
        shaded /= np.maximum(1e-8, np.linalg.norm(shaded, axis=1, keepdims=True))
        me.normals_split_custom_set_from_vertices(shaded.tolist())
        obj = bpy.data.objects.new(me.name, me)
        self.col.objects.link(obj)
        head = obj.vertex_groups.new(name="head")
        spine = obj.vertex_groups.new(name="spine_03")
        head.add(list(range(len(self.points))), 1.0, "REPLACE")
        for i, w in enumerate(self.weights):
            if w > 1e-5:
                spine.add([i], w, "REPLACE")
                head.add([i], 1 - w, "REPLACE")
        obj.modifiers.new("Armature", "ARMATURE").object = self.rig
        return obj


def expression(hair, bvh, lm, rng):
    mid = Vector(lm["eye_mid"])
    for side, tag in ((-1, "eye_r"), (1, "eye_l")):
        for i in range(98):
            t = (i + rng.random()) / 98
            dz = (
                0.0094
                + 0.0098 * sin(t * 1.48)
                - 0.0043 * t**7
                + rng.uniform(-0.00198, 0.00181) * (1 - 0.54 * t)
            )
            probe = Vector((side * (0.012 + 0.040 * t), mid.y - 0.075, mid.z + dz))
            hit, n, _, _ = bvh.ray_cast(probe, Vector((0, 1, 0)), 0.16)
            if hit is None:
                raise ValueError("No brow contact")
            ang = 0.395 - 0.33 * t - 0.51 * t**5 + 0.44 * (1 - t) ** 9 + rng.uniform(-0.074, 0.074)
            tip = Vector((side * cos(ang), 0, sin(ang)))
            p = []
            for s, h in ((0, 0.00017), (0.23, 0.00036), (0.5, 0.00051), (0.77, 0.00050), (1.0, 0.00030)):
                q, normal, _, _ = bvh.find_nearest(
                    hit + s * (0.0045 - 0.0012 * t) * tip - Vector((0, 0, 0.00037 * s * s))
                )
                p.append(q + h * normal)
            hair.strip(p, 0.00151 * (1 - 0.45 * t), (side * -sin(ang), 0, cos(ang)), 7, 1)
        eye = Vector(lm[tag])
        for i in range(32):
            t = 0.077 + 0.897 * (i + 0.25) / 32
            xx = eye.x + side * (0.00155 + (t - 0.5) * 0.0297)
            zz = eye.z + 0.00118 + 0.00376 * sin(t * pi) + 0.00153 * (t - 0.5)
            # Walk up to the first point on the upper lid, avoiding the interior of the eye.
            for j in range(18):
                q, n, _, _ = bvh.ray_cast(
                    Vector((xx, eye.y - 0.060, zz + j * 0.00032)), Vector((0, 1, 0)), 0.054
                )
                if q is not None:
                    break
            if q is None:
                continue
            p = q + n * 0.00036
            d = Vector((side * (t - 0.20) * 0.0028, -0.0051, 0.00145)) * (0.66 + 0.45 * t)
            hair.strip((p, p + d * 0.50, p + d + Vector((0, 0, 0.0014))), 0.00094, (1, 0, 0), 7, 1)


def groom(body, rig, lm, col, make_mat):
    roots = guides(body, lm, col)
    atlas = strand_atlas(roots)
    mats = [
        make_mat(
            "MAT_LittleRed_" + name,
            atlas,
            TEX_DIR / "T_LittleRed_Hair_Normal_DX.png",
            None,
            alpha_path=atlas,
            rough_const=0.64,
        )
        for name in ["Hair", "Brows"]
    ]
    bvh = BVHTree.FromPolygons(
        [v.co.copy() for v in body.data.vertices], [p.vertices[:] for p in body.data.polygons]
    )
    report = {"essentials": HAIR_ASSETS_BLEND.name, "generated_guides": len(roots), "atlas": atlas.name}
    for bare in [False, True]:
        rng = random.Random(2304)
        locks = Locks("HairBare" if bare else "HairUnderHood", rig, col, mats)
        expression(locks, bvh, lm, rng)
        brow_count = locks.count
        # Grow the roots along the underlying head, then fall in staggered waves.
        rng.shuffle(roots)
        hc = Vector((0, -0.001, 1.551))
        for guide in roots[: 780 if bare else 475]:
            root = Vector(guide[0])
            n = (root - hc).normalized()
            side = 1 if root.x > 0.010 else -1
            v = (
                Vector((side * 0.91, 0.64, -0.24))
                if n.y < -0.25 or n.z > 0.63
                else Vector((0.22 * side, 0.23, -0.92))
            )
            v = (v - n * v.dot(n)).normalized()
            axis = n.cross(v).normalized()
            angle = rng.uniform(0.37, 1.12)
            height = rng.uniform(0.004, 0.010) if bare else rng.uniform(0.003, 0.008)
            points = []
            for j, g in enumerate(guide[::2]):
                t = j / (len(guide[::2]) - 1)
                vec = n * cos(t * angle) + v * sin(t * angle)
                hit, _, _, _ = bvh.ray_cast(hc + vec * 0.165, -vec, 0.15)
                if hit is None or hit.z < 1.48 or (hit.y < -0.07 and hit.z < 1.596):
                    break
                delta = Vector(g - guide[0]) - Vector(guide[-1] - guide[0]) * t
                points.append(hit + vec * (0.00015 + height * sin(t * 2.45)) + 0.15 * delta)
            if len(points) > 2:
                locks.strip(points, rng.uniform(0.009, 0.020), axis, rng.choice([0, 0, 1, 1, 2, 3, 4]))

        flyaways = []

        def bundle(ctrl, n, width, radius, phase, fall=False, detail=19):
            # Sweep crossing strips through an authored volume. Each strip follows a unique
            # Essentials guide in the local normal plane, with loose wisps at the boundary.
            path = np.asarray(ctrl)
            ds = np.linalg.norm(path[1:] - path[:-1], axis=1)
            knots = np.r_[0, np.cumsum(np.sqrt(np.maximum(ds, 1e-6)))]
            c = CubicSpline(knots / knots[-1], path, bc_type="natural")
            # Use a fine guide sampling on the tight crown curl in particular.
            length = float(ds.sum())
            temple = fall and path[-1, 1] < -0.071 and path[0, 2] > 1.602
            for k in range(n + 6):
                g = rng.choice(roots)
                residual = g - np.linspace(g[0], g[-1], len(g))
                a = tau * k / n + phase
                r = radius * (math.sqrt(rng.random()) if k < n else rng.uniform(1.1, 1.5))
                tvec = np.linspace(0, rng.uniform(0.930, 1.012), max(26, detail))
                pts = []
                for t in tvec:
                    u = a + t * 3.4
                    offset = (
                        np.array([cos(u), sin(u), 0.14 * sin(2 * u)]) * r * (0.43 + 0.57 * sin(t * 2.61))
                    )
                    s = min(1.0, t) * (len(g) - 1)
                    i = min(int(s), len(g) - 2)
                    noise = residual[i] * (1 - (s - i)) + residual[i + 1] * (s - i)
                    q = c(t) + offset + 0.087 * noise
                    if k >= n or k % 5 == 3:
                        # A separate shallow S curve for the flyaway silhouette,
                        # held back at the brow, tie, and underside of the hood.
                        fringe = _ss(1.46, 1.52, q[2]) * _ss(0.021, -0.054, q[1])
                        margin = _ss(0.024, 0.071, abs(q[0]))
                        feather = fringe * _ss(0.05, 0.41, t) * (0.34 + 0.66 * margin)
                        sway = (0.0023 if k >= n else 0.0013) * feather
                        q[0] += sway * sin(19 * t + a * 1.15 + phase)
                        q[1] -= sway * (1.17 + cos(13.2 * t + phase + a))
                        q[2] += sway * 1.31 * sin(11.2 * t + a * 2.06 + phase)
                    if temple:
                        # Split the outer fibres from the core. Slide the crests
                        # independently and turn the ends inward with a varying curl.
                        side = 1 if q[0] > 0 else -1
                        curl = phase * 1.83 + 0.22 * k + 0.42 * side
                        mid = _ss(0.22, 0.64, t)
                        swing = 0.0046 * sin(4.32 * pi * t + curl) + 0.0022 * sin(7.41 * pi * t + a)
                        q[0] += side * mid * swing
                        q[1] += mid * (0.0047 * cos(5.1 * pi * t + curl))
                        q[2] += mid * 0.0051 * sin(13.2 * t + 0.6 * a + phase)
                        if bare and side > 0:
                            end = _ss(0.78, 1.0, t)
                            q[2] += end * (0.011 + 0.012 * sin(2.5 * a))
                            q[0] += end * 0.009 * cos(4.82 * t + phase + 0.19 * k)
                    if bare and fall and q[1] > 0.09:
                        # Long staggered ends curl back into the lobe before tapering.
                        tail = _ss(1.352, 1.166, q[2])
                        q[0] += tail * (0.0095 * sin(a + t * 14) + 0.005 * cos(4 * a))
                        q[1] += tail * 0.014 * sin(u + 7 * phase)
                        q[2] += tail * (0.017 * sin(2.1 * a) + 0.013 * sin(phase * 11))
                    if not bare and q[0] > 0 and q[2] < 1.46:
                        q[0] -= 0.019 * _ss(1.465, 1.406, q[2]) * _ss(0.060, 0.097, q[0])
                        q[1] -= 0.005 * _ss(1.48, 1.415, q[2])
                    if bare and fall and q[0] > 0.04 and q[1] < -0.065:
                        # Curl under the loose temple lock. Its soft tips taper in a
                        # narrow range instead of a straight, sparse fan over the sleeve.
                        tail = _ss(1.411, 1.323, q[2])
                        q[0] += tail * (-0.007 + 0.014 * sin((q[2] - 1.32) * 76 + 0.34 * phase))
                        q[1] += tail * (-0.010 + 0.008 * cos((q[2] - 1.321) * 71 + 0.29 * phase))
                        q[2] += tail * (0.0027 * sin(3.1 * a) + 0.005 * cos(phase))
                    pts.append(q)
                if len(pts) > 10:
                    from scipy.ndimage import gaussian_filter1d

                    pts = gaussian_filter1d(
                        np.array(pts), sigma=0.97 if not fall else 0.78, axis=0, mode="nearest"
                    )
                band = rng.choice([0, 1, 1, 2, 3, 4]) if k < n * 0.83 else (5 if k < n else 6)
                width_factor = 0.64 if temple else (0.78 if not fall else 1)
                # Keep the parent intact for volume and vary the sweep of the
                # fine outer layer across the light. The hairline remains rooted.
                forelock = path[0, 2] > 1.59 and np.min(path[:, 1]) < -0.052
                if forelock and k < n and width >= 0.004:
                    end = np.flatnonzero(pts[:, 2] < 1.463)
                    out = pts[: int(end[0]) if len(end) else len(pts)].copy()
                    if len(out) > 13:
                        ts = np.linspace(0, 1, len(out))
                        amt = np.sin(pi * ts) * (0.68 + 0.32 * np.cos(ts * 7.7 + a))
                        angle = 15.4 * ts + 1.8 * a + 2.55 * phase
                        side = 1 if out[-1, 0] > 0 else -1
                        out[:, 0] += amt * side * (0.0009 + 0.0032 * np.cos(angle))
                        out[:, 1] -= amt * (0.0046 + 0.0019 * np.sin(angle * 0.77))
                        out[:, 2] += amt * (0.0015 + 0.0038 * np.sin(angle * 0.68 + k))
                        flyaways.append((out, 0.0024 + 0.0009 * sin(3.19 * a), a, fall, 2 + k % 4))
                if length > 0.19 and k % 7 == 3:
                    band = max(band, 4)
                locks.strip(
                    pts,
                    width * width_factor * rng.uniform(0.41, 0.995) * (1.0 if k < n else 0.41),
                    lambda t: (cos(a + 1.2 * t), sin(a + 1.2 * t), 0.21 * sin(4 * t + a)),
                    band,
                    fall=fall,
                )

        # Separated flyaways that break up the fringe over the right brow.
        for j in range(3):
            x = 0.0028 * j
            bundle(
                [
                    (0.006, -0.068, 1.642),
                    (0.006, -0.102, 1.618),
                    (-0.008, -0.115, 1.601 + x),
                    (-0.027, -0.116, 1.594 + x),
                    (-0.049, -0.109, 1.584 + x),
                    (-0.071, -0.102, 1.581 + x),
                    (-0.081, -0.096, 1.588 + x),
                ],
                5,
                0.0048,
                0.004,
                j,
                False,
                26,
            )
        # A curved parting whose roots touch the crown. It overlaps the fringe downward
        # to keep the part continuous from above, including in the Marmoreal camera.
        for side in (-1, 1):
            for j in range(9):
                y = 0.0071 * j
                root = Vector((0.012 + 0.0014 * sin(2 * j), -0.086 + y, 1.733))
                hit, normal, _, _ = bvh.ray_cast(root, Vector((0, 0, -1)), 0.145)
                if hit is None:
                    raise RuntimeError("Crown root missed the scalp")
                lift = 0.004 * j
                bundle(
                    [
                        hit - normal * 0.0011,
                        (0.011 + side * 0.012, -0.098 + 0.97 * y, 1.628 + lift * 1.13),
                        (0.010 + side * 0.032, -0.102 + 0.86 * y, 1.615 + lift * 1.23),
                        (side * 0.058, -0.087 + 0.82 * y, 1.606 + lift * 0.98),
                        (side * 0.078, -0.073 + 0.86 * y, 1.58 + lift * 0.78),
                        (side * 0.080, -0.050 + y, 1.530 + lift * 0.65),
                        (side * 0.079, -0.060 + y, 1.498 + lift * 0.6),
                    ],
                    7,
                    0.010,
                    0.005,
                    j,
                    False,
                    26,
                )
        # Wide, curled fringe and a pair of fine loose strands in front of the curl.
        for j in range(4):
            v = j * 0.0044
            bundle(
                [
                    (0.011, -0.058, 1.649),
                    (0.009 + v, -0.094, 1.632 + v),
                    (0.001 - v * 0.45, -0.108, 1.607 + v),
                    (-0.018 - v, -0.111, 1.600 + v),
                    (-0.039 - v, -0.111, 1.596 + v * 0.8),
                    (-0.066 - v, -0.090, 1.586 + v * 0.48),
                    (-0.081, -0.061, 1.554 + v),
                    (-0.075, -0.066, 1.521 + v),
                ],
                12,
                0.013,
                0.006,
                j,
                False,
                24,
            )
        bundle(
            [
                (0.012, -0.052, 1.652),
                (0.021, -0.095, 1.629),
                (0.033, -0.103, 1.610),
                (0.052, -0.097, 1.600),
                (0.072, -0.083, 1.577),
                (0.078, -0.065, 1.523),
            ],
            22,
            0.012,
            0.009,
            0.12,
            False,
            21,
        )
        # Layer the sides at different amplitudes and phases. A few fine strands escape
        # before the curl reaches the right shoulder and turns into a three-way braid.
        for sign in (-1, 1):
            for k in range(6 if bare else 5):
                off = k * 0.011
                a = 0.011 * sin(4 * k + 0.45 * sign)
                side = sign
                end = 1.385 - 0.006 * k + 0.012 * cos(k)
                if sign > 0 and bare:
                    end = 1.332 - 0.023 * math.sin(k * 1.07 + 0.42)
                bundle(
                    [
                        (0.012, -0.035 + off, 1.658),
                        (0.057 * sign, -0.062 + off, 1.637),
                        ((0.080 + a * 0.52) * sign, -0.067 + off, 1.58),
                        ((0.083 - a) * sign, -0.086 + off * 0.94, 1.544 + a),
                        ((0.076 + a * 0.33) * sign, -0.082 + off, 1.515 + a),
                        ((0.095 + a * 0.45) * sign, -0.080 + off, 1.484 + a),
                        ((0.084 - a * 0.55) * sign, -0.098 + off * 0.8, 1.448 + a),
                        (
                            (0.095 + a * 0.42) * sign,
                            -0.110 + off * 0.33
                            if side < 0
                            else (-0.111 + off * 0.45 if bare else -0.092 + off),
                            1.416 + a * 0.35,
                        ),
                        (
                            (0.085 + a * 0.15) * sign,
                            -0.133 + off * 0.11
                            if side < 0
                            else (-0.136 + 0.017 * sin(2.0 * k) if bare else -0.093),
                            end if side < 0 else end + 0.012,
                        ),
                    ],
                    18,
                    0.012,
                    0.013,
                    k,
                    True,
                    65,
                )
        if bare:
            for k in range(23):
                a = (k / 22 - 0.5) * pi
                x, y = 0.099 * sin(a), 0.108 * cos(a)
                phase = rng.uniform(-0.9, 0.9)
                sweep = 0.022 * sin(3.6 * a + 0.4)
                # Back clearance increases below the occiput, following the shoulder blades.
                bundle(
                    [
                        (0.012, 0.008, 1.661),
                        (0.69 * x, 0.71 * y, 1.641 + 0.004 * phase),
                        (x, y, 1.568),
                        (1.08 * x + 0.011 * sin(a * 4), y + 0.019, 1.506 + 0.013 * phase),
                        (0.96 * x - 0.013 * sin(2 * a), 0.82 * y + 0.066, 1.456 + 0.024 * phase),
                        (1.15 * x + sweep, 0.62 * y + 0.105, 1.392 + 0.025 * phase),
                        (1.10 * x - sweep * 0.64, 0.40 * y + 0.132, 1.339 + 0.024 * phase),
                        (1.26 * x + sweep * 0.91, 0.20 * y + 0.165, 1.282 + 0.021 * phase),
                        (1.16 * x - sweep * 0.77, 0.13 * y + 0.167, 1.221 + 0.023 * phase),
                        (1.1 * x + sweep * 0.6, 0.052 * y + 0.169, 1.147 + rng.uniform(-0.052, 0.038)),
                        (
                            1.02 * x + sweep * 0.22,
                            0.062 * y + 0.160,
                            1.097 + 0.046 * abs(sin(a)) + 0.029 * phase,
                        ),
                    ],
                    14,
                    0.017,
                    0.016,
                    a,
                    True,
                    57,
                )
        for k in range(4):
            # These guides interleave the three rope strands with the side locks before the plait.
            bundle(
                [
                    (-0.069, 0.022, 1.535),
                    (-0.084, -0.029 - 0.009 * k, 1.504),
                    (-0.079 - 0.006 * k, -0.091, 1.465),
                    (-0.084 - 0.005 * k, -0.110, 1.431),
                    (-0.090 - 0.004 * k, -0.130, 1.391),
                    (-0.102, -0.142, 1.357),
                ],
                10,
                0.012,
                0.012,
                k,
                True,
                21,
            )
        # Braid over the character's own right shoulder, crossing the mantle.
        for k in range(3):
            ctrl = [(-0.083, -0.059, 1.516), (-0.088, -0.067, 1.505), (-0.093, -0.078, 1.494)]
            for t in np.linspace(-0.06666667, 1, 33):
                a = k * tau / 3 + t * tau * 2.47
                twist = _ss(-0.076, 0.092, t)
                ctrl.append(
                    (
                        -0.094 * (1 - twist) + (-0.082 - 0.025 * sin(t * 2.8) + 0.0155 * cos(a)) * twist,
                        -0.098 - 0.078 * sin(1.75 * t) + 0.010 * sin(2 * a) * twist,
                        1.469 - 0.241 * t,
                    )
                )
            bundle(ctrl, 21, 0.014, 0.014, k, True, 57)
        bundle(
            [
                (-0.109, -0.161, 1.348),
                (-0.104, -0.166, 1.312),
                (-0.102, -0.178, 1.285),
                (-0.090, -0.187, 1.256),
                (-0.096, -0.183, 1.226),
                (-0.113, -0.175, 1.201),
                (-0.102, -0.166, 1.166),
            ],
            26,
            0.014,
            0.015,
            0,
            True,
            43,
        )
        # Carry the same three groups through the tie. Stagger the ends to allow
        # the atlas to taper without a transparent band across the white linen.
        for sign in (-1, 1):
            bundle(
                [
                    (-0.109 + sign * 0.010, -0.154, 1.351),
                    (-0.104 + sign * 0.009, -0.162, 1.312),
                    (-0.100 + sign * 0.011, -0.180 - 0.004 * sign, 1.288),
                    (-0.092 - sign * 0.008, -0.182 + 0.008 * sign, 1.261),
                    (-0.091 - sign * 0.011, -0.181, 1.243),
                    (-0.102 + sign * 0.015, -0.179, 1.218),
                    (-0.115 + sign * 0.008, -0.167, 1.194 + 0.004 * sign),
                ],
                9,
                0.009,
                0.008,
                sign,
                True,
                39,
            )
        # Lift the free forelock into an S-shaped wave. Sweep it all the way
        # from the part over the characters right eyebrow into the temporal curl.
        for k in range(4):
            z = 0.0022 * k
            bundle(
                [
                    (0.011, -0.073, 1.639),
                    (0.006, -0.095, 1.622 + z),
                    (-0.005, -0.109, 1.600 + z),
                    (-0.023, -0.119, 1.588 + z),
                    (-0.043, -0.123, 1.585 + z),
                    (-0.061, -0.117, 1.580 + z),
                    (-0.073, -0.106, 1.577 + z),
                    (-0.088, -0.093, 1.578 + z),
                    (-0.098, -0.084, 1.590 + z),
                ],
                9,
                0.0072,
                0.0045,
                0.72 * k,
                False,
                34,
            )
        # Nest a second row under the face fringe. It follows the brow toward
        # the temple, with a loose strand breaking the swept diagonal.
        for j in range(3):
            h = (j - 1) * 0.0034
            bundle(
                [
                    (0.009, -0.078, 1.627),
                    (0.006, -0.102, 1.613 + h),
                    (-0.014, -0.111, 1.599 + h),
                    (-0.033, -0.108, 1.593 + h),
                    (-0.056, -0.096, 1.583 + h),
                    (-0.074, -0.082, 1.573 + h),
                    (-0.085, -0.054, 1.547 + h),
                ],
                10,
                0.0088,
                0.0046,
                3 + j,
                False,
                31,
            )

        if bare:
            # Fill the spaces between long curls over the pale blouse with a soft,
            # shorter underlayer, tapering behind each outer group.
            for j in range(12):
                s = (j / 11 - 0.5) * 1.69
                q = sin(4.5 * s + 0.45)
                b = rng.uniform(-0.013, 0.013)
                bundle(
                    [
                        (0.052 * s, 0.043, 1.606),
                        (0.083 * s, 0.094 - 0.02 * s * s, 1.524),
                        (0.102 * s + 0.005 * q, 0.124 - 0.018 * s * s, 1.441 + b),
                        (0.125 * s - 0.012 * q, 0.155 - 0.008 * s * s, 1.358 + b),
                        (0.117 * s + 0.011 * q, 0.176, 1.304 + b),
                        (0.129 * s - 0.009 * q, 0.179, 1.244 + b),
                        (0.102 * s + 0.012 * q, 0.173, 1.184 + b),
                        (0.107 * s - 0.009 * q, 0.162, 1.111 + b),
                        (0.092 * s + 0.015 * q, 0.140, 1.077 + b),
                    ],
                    7,
                    0.022,
                    0.011,
                    s + 1.9,
                    True,
                    39,
                )
        if bare:
            # Dressed top layer follows the side part. The root point of each
            # group is embedded in the actual scalp. Offset the part to the left.
            for side in (-1, 1):
                for j in range(7):
                    s = j / 6
                    p = Vector((0.014 - 0.006 * s, -0.077 + 0.11 * s, 1.76))
                    q, normal, _, _ = bvh.ray_cast(p, Vector((0, 0, -1)), 0.16)
                    if q is None:
                        raise RuntimeError("No anchor for the side part")
                    wave = sin(pi * s)
                    bundle(
                        [
                            q - normal * 0.0016,
                            (0.010 + side * 0.013, -0.089 + 0.126 * s, 1.644 + 0.026 * wave + 0.008 * s),
                            (0.008 + side * 0.035, -0.101 + 0.137 * s, 1.641 + 0.024 * wave + 0.007 * s),
                            (side * 0.061, -0.098 + 0.145 * s, 1.625 + 0.023 * wave + 0.007 * s),
                            (side * 0.082, -0.085 + 0.15 * s, 1.602 + 0.018 * wave),
                            (side * 0.091, -0.064 + 0.155 * s, 1.566 + 0.012 * wave),
                            (side * 0.090, -0.046 + 0.162 * s, 1.526 + 0.008 * wave),
                            (side * (0.083 + 0.011 * s), -0.031 + 0.17 * s, 1.484),
                        ],
                        7,
                        0.0086,
                        0.0042,
                        j * 0.68,
                        False,
                        31,
                    )
            # Combed filaments bridge the spaces between the larger curls. Their
            # tangents follow the parting and the card widths run along the scalp
            # instead of crossing the head. The roots follow the real hairline.
            for side in (-1, 1):
                for j in range(38):
                    u = (j + rng.random()) / 38
                    offset = side * (0.0055 + 0.003 * sin(3 * u + 0.67))
                    root = Vector((0.012 - 0.005 * u, -0.085 + 0.116 * u, 1.75))
                    p, normal, _, _ = bvh.ray_cast(root, Vector((0, 0, -1)), 0.18)
                    if p is None:
                        raise ValueError("No crown")
                    peak = 1.648 + 0.026 * sin(pi * u) + 0.006 * u + 0.0032 * sin(u * 16 + side)
                    path = [
                        p - 0.001 * normal,
                        (0.012 + offset, -0.089 + 0.118 * u, peak - 0.009),
                        (0.010 + side * 0.019, -0.099 + 0.120 * u, peak),
                        (0.008 + side * 0.044, -0.103 + 0.132 * u, peak - 0.008),
                        (side * 0.071, -0.094 + 0.140 * u, peak - 0.031),
                        (side * 0.087, -0.073 + 0.147 * u, 1.597 + 0.013 * sin(pi * u)),
                        (side * 0.094, -0.064 + 0.157 * u, 1.556 + 0.010 * sin(pi * u)),
                        (side * (0.091 + 0.008 * u), -0.053 + 0.179 * u, 1.512 + 0.0042 * sin(u * 24)),
                        (side * (0.086 + 0.012 * u), -0.046 + 0.185 * u, 1.480),
                    ]
                    length = np.linalg.norm(np.diff(np.array(path), axis=0), axis=1)
                    axis = np.r_[0, np.cumsum(length**0.78)]
                    sweep = CubicSpline(axis / axis[-1], np.array(path), bc_type="natural")
                    for lap in range(2):
                        g = rng.choice(roots)
                        diff = g - np.linspace(g[0], g[-1], len(g))
                        tremor = CubicSpline(np.linspace(0, 1, len(g)), diff)
                        ts = np.linspace(0, rng.uniform(0.82, 1.01), 37)
                        centers = sweep(ts) + 0.072 * tremor(ts)
                        centers[:, 2] += 0.0018 * np.sin(ts * 14 + u * 20) * np.sin(pi * ts)
                        centers += np.outer(np.sin(pi * ts), [0.001 * side * lap, 0.0007, -0.0021 * lap])
                        # Bridge the front of the crown with overlapping cards tangent to
                        # the scalp. Match the steep slope below the lifted side part.
                        if lap and j < 18:
                            fill = centers[:25].copy()
                            along = np.sin(ts[:25] * np.pi)
                            fill[:, 1] -= (0.0011 + 0.0015 * np.cos(ts[:25] * 18.0 + j * 0.7)) * along
                            fill[:, 2] += (0.0014 + 0.0018 * np.sin(ts[:25] * 16.1 + j)) * along
                            locks.strip(
                                fill,
                                0.0085,
                                lambda t: (0.41 * side * sin(t * pi), 1, 0.73 * cos(u * pi + 0.25 * t)),
                                1 + j % 3,
                            )
                        width = (0.0066 if lap else 0.0030) * rng.uniform(0.89, 1.18)
                        locks.strip(
                            centers,
                            width,
                            lambda t: (0.39 * side * sin(t * 3.14), 1, 0.35 * sin(t * 4.81 + u)),
                            rng.choice([1, 2, 3]) if lap else rng.choice([3, 4, 5]),
                        )
                    # A combed, finer layer crosses the gaps at the crown. Offset
                    # along the surface normal so an edge cannot read as a wide stripe.
                    fibres = np.random.default_rng(8231 + j + (100 if side > 0 else 0))
                    for k in range(3):
                        strand = roots[fibres.integers(0, len(roots))]
                        deviation = strand - np.linspace(strand[0], strand[-1], len(strand))
                        pull = CubicSpline(np.linspace(0, 1, len(strand)), deviation)
                        ts = np.linspace(0, fibres.uniform(0.52, 0.87), 32)
                        hair = sweep(ts) + 0.049 * pull(ts)
                        angle = fibres.uniform(-pi, pi)
                        phase = 14 * ts + angle
                        shape = np.sin(np.minimum(1, ts / 0.73) * pi)
                        hair[:, 0] += (0.0026 + 0.0009 * np.cos(phase)) * side * shape
                        hair[:, 1] += (0.0018 * np.cos(phase) - 0.0026 + 0.0015 * k) * shape
                        hair[:, 2] += (0.0026 + 0.0013 * k + 0.0013 * np.sin(phase)) * shape
                        locks.strip(
                            hair,
                            fibres.uniform(0.0011, 0.0028),
                            lambda t: (0.11 * side, 1, 0.49 * cos(u * pi + t * 0.41)),
                            2 + k,
                        )
            # Edge-on hero cards veil the white blouse without stamping the
            # colour of the garment into the hair atlas.
            for j in range(21):
                f = (j / 20 - 0.5) * 2
                h = rng.uniform(-0.015, 0.015)
                path = [
                    (0.056 * f, 0.075, 1.588),
                    (0.081 * f, 0.118, 1.49),
                    (0.112 * f, 0.149 - 0.019 * f * f, 1.409 + h),
                    (0.125 * f + 0.006 * sin(9 * f), 0.168, 1.335 + h),
                    (0.116 * f - 0.008 * sin(6 * f), 0.169, 1.271 + h),
                    (0.11 * f + 0.008 * sin(8 * f), 0.172, 1.221 + h),
                    (0.10 * f - 0.012, 0.152, 1.137 + h),
                    (0.11 * f + 0.008, 0.15, 1.062 + h),
                ]
                c = CubicSpline(np.linspace(0, 1, len(path)), np.array(path))
                for i in range(3):
                    locks.strip(
                        [c(t) + np.array([i * 0.002, i * 0.003, 0]) for t in np.linspace(0, 1, 32)],
                        rng.uniform(0.025, 0.034),
                        (1, 0.13, 0.05),
                        i,
                        fall=True,
                    )
        # Fine wisps contour the temples without obscuring the eye sockets.
        for sign in (-1, 1):
            for i in range(2):
                d = 0.0026 * i
                bundle(
                    [
                        (sign * 0.067, -0.067, 1.6),
                        (sign * 0.071, -0.077, 1.577),
                        (sign * (0.066 + d), -0.081, 1.549),
                        (sign * (0.070 + d), -0.085, 1.525),
                        (sign * (0.063 + d), -0.084, 1.505 + sign * 0.004),
                        (sign * (0.067 + d), -0.078, 1.489),
                        (sign * 0.079, -0.073, 1.474),
                    ],
                    2,
                    0.0021,
                    0.0028,
                    i + sign,
                    False,
                    28,
                )
        # Broken, curved baby hairs grow through the underlying temple
        # layer. Fine tips continue into the side wave just above each ear.
        for side in (-1, 1):
            for j in range(29):
                a = j / 28
                s = Vector((side * (0.036 + 0.026 * a), -0.22, 1.603 - 0.021 * a + 0.002 * sin(18 * a)))
                hit, n, _, _ = bvh.ray_cast(s, Vector((0, 1, 0)), 0.256)
                if hit is None:
                    continue
                path = np.array(
                    [
                        hit - n * 0.00042,
                        hit + n * 0.0014 + Vector((0.003 * side, 0, -0.001)),
                        (side * (0.055 + 0.010 * a), -0.092 + 0.010 * a, 1.591 - 0.027 * a),
                        (side * (0.066 + 0.006 * a), -0.086 + 0.008 * a, 1.575 - 0.022 * a),
                        (side * (0.067 + 0.007 * a), -0.083 + 0.005 * a, 1.557 - 0.018 * a),
                        (side * (0.074 + 0.006 * a), -0.076, 1.539 - 0.017 * a + 0.005 * sin(j)),
                    ]
                )
                c = CubicSpline(np.linspace(0, 1, len(path)), path, bc_type="natural")
                pts = [
                    c(t) + 0.0008 * sin(pi * t) * np.array([sin(t * 8 + j), 0, cos(t * 7 + j)])
                    for t in np.linspace(0, 1, 21)
                ]
                locks.strip(pts, 0.00135 + 0.00087 * sin(pi * a), (0.68, 0.27, 0.78), j % 3 + 3)
        # Emit last so new wisps never change the phases of the long locks,
        # and in particular cannot disturb the fit of the band on the plait.
        for line, width, angle, fall, band in flyaways:
            locks.strip(
                line,
                width,
                lambda t: (cos(angle + t * 1.61), 0.15, 0.65 * sin(angle + t * 2.3)),
                band,
                fall=fall,
            )
        obj = locks.mesh()
        report[locks.name] = {
            "cards": locks.count,
            "face_flyaways": len(flyaways),
            "brow_and_lash_cards": brow_count,
            "triangles": len(obj.data.polygons) * 2,
        }
        obj.hide_render = bare
        obj.hide_set(bare)
    write_text((WORK_DIR / "hair_report.json"), json.dumps(report, indent=2) + "\n", encoding="utf-8")
