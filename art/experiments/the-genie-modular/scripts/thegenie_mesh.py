"""Parametric surfaces in metres. All coordinates are in TheGenie rest space."""

from math import sin, cos, pi
from collections import defaultdict
from pathlib import Path
import json
import bpy
import bmesh
from mathutils import Vector as V

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "work"
TEX = ROOT / "textures"
SPEC = json.loads((ROOT / "contract/character_breakdown.json").read_text())
PALETTE = json.loads((ROOT / "contract/lookdev_bible.json").read_text())
X, Y, Z = V((1, 0, 0)), V((0, 1, 0)), V((0, 0, 1))
TAU = 2 * pi


def smooth(a, b, x):
    u = max(0, min(1, (x - a) / (b - a)))
    return (3 - 2 * u) * u * u


def profile(knots, x):
    if x <= knots[0][0]:
        return knots[0][1]
    for (l, a), (r, b) in zip(knots, knots[1:]):
        if x <= r:
            return a + (b - a) * (x - l) / (r - l)
    return knots[-1][1]


def color(rgb):
    return tuple((int(rgb[i : i + 2], 16) / 255.0) ** 2.2 for i in (1, 3, 5)) + (1.0,)


def material(kind):
    mat = bpy.data.materials.get(kind)
    if mat:
        return mat
    mat = bpy.data.materials.new(kind)
    palette = {
        **PALETTE["skins"]["classic"],
        **PALETTE["common"],
        "Shadow": "#382013",
        "Stitch": "#EAD499",
        "Pulse": "#ffb736",
        "Aura": "#74c7ff",
        "Ash": "#fe4907",
    }
    mat.diffuse_color = color(palette[kind])
    mat.use_nodes = True
    shader = mat.node_tree.nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = mat.diffuse_color
    metal = kind in ("Bronze", "Gold", "Steel")
    shader.inputs["Metallic"].default_value = 0.78 if metal else 0
    shader.inputs["Roughness"].default_value = 0.37 if metal else 0.72
    return mat


def axes(n, up=Z):
    n = n.normalized()
    if abs(n.dot(up)) > 0.97:
        up = Y
    right = up.cross(n).normalized()
    return right, n.cross(right).normalized()


def path(points, steps=5):
    p = [V(x) for x in points]
    data = [p[0]] + p + [p[-1]]
    out = []
    for a, b, c, d in zip(data, data[1:], data[2:], data[3:]):
        for j in range(steps):
            t = j / steps
            out.append(
                0.5
                * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (-a + 3 * b - 3 * c + d) * t**3)
            )
    return out + [p[-1]]


def skin(obj, arm, weights):
    names = set(arm.data.bones.keys())
    grps = {}
    by_weight = defaultdict(list)
    for i, w in enumerate(weights):
        if isinstance(w, str):
            w = {w: 1.0}
        assert set(w) <= names
        total = sum(w.values())
        assert total > 0
        for name, factor in w.items():
            if factor > 1e-6:
                by_weight[(name, round(factor / total, 5))].append(i)
    for (k, weight), ids in by_weight.items():
        if k not in grps:
            grps[k] = obj.vertex_groups.new(name=k)
        grps[k].add(ids, weight, "REPLACE")
    mod = obj.modifiers.new("Armature", "ARMATURE")
    mod.object = arm
    mod.use_deform_preserve_volume = False


def apply(obj, mod):
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.modifier_apply(modifier=mod.name)


class Mesh:
    def __init__(self, name, bone=None):
        self.name, self.bone = name, bone
        self.v, self.faces, self.uv, self.index, self.mats, self.weights = [], [], [], [], [], []

    def point(self, pt):
        self.v.append(V(pt))
        self.weights.append(self.bone(pt) if callable(self.bone) else self.bone)
        return len(self.v) - 1

    def face(self, ids, mat, uv=None):
        if mat not in self.mats:
            self.mats.append(mat)
        self.index.append(self.mats.index(mat))
        self.faces.append(ids)
        self.uv.extend(uv if uv else ((0, 0), (1, 0), (1, 1), (0, 1))[: len(ids)])

    def grid(self, n, m, fn, mat, wrap=False, reverse=False, uvscale=(1, 1)):
        stride = n if wrap else n + 1
        ids = [[self.point(fn(i / n, j / m)) for i in range(stride)] for j in range(m + 1)]
        for j in range(m):
            for i in range(n):
                xy = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
                if reverse:
                    xy.reverse()
                self.face(
                    [ids[y][x % stride] for x, y in xy],
                    mat,
                    [(x * uvscale[0] / n, y * uvscale[1] / m) for x, y in xy],
                )
        return ids

    def tube(self, pts, r, mat, n=7, closed=False, cap=True):
        pts = [V(p) for p in pts]
        if closed and (pts[0] - pts[-1]).length < 1e-6:
            pts.pop()
        rows = []
        for i, p in enumerate(pts):
            d = (
                pts[(i + 1) % len(pts) if closed else min(i + 1, len(pts) - 1)]
                - pts[i - 1 if i or closed else 0]
            ).normalized()
            if i == 0:
                u, v = axes(d)
            else:
                u = (u - d * d.dot(u)).normalized()
                v = d.cross(u)
            radius = r(i / (len(pts) - 1)) if callable(r) else r
            rows.append(
                [self.point(p + (u * cos(TAU * k / n) + v * sin(TAU * k / n)) * radius) for k in range(n)]
            )
        if closed:
            rows.append(rows[0])
        for i, (a, b) in enumerate(zip(rows, rows[1:])):
            for j in range(n):
                h = (j + 1) % n
                uv = [(x / n, y / len(rows)) for x, y in [(j, i), (j + 1, i), (j + 1, i + 1), (j, i + 1)]]
                self.face((a[j], a[h], b[h], b[j]), mat, uv)
        if cap and not closed:
            for row, pt, flip in [(rows[0], pts[0], True), (rows[-1], pts[-1], False)]:
                center = self.point(pt)
                for a, b in zip(row, row[1:] + row[:1]):
                    self.face([a, center, b] if flip else [a, b, center], mat)

    def loop(self, center, n, radius, wire, mat, count=32, segs=7):
        u, v = axes(n)
        self.tube(
            [center + radius * (u * cos(TAU * i / count) + v * sin(TAU * i / count)) for i in range(count)],
            wire,
            mat,
            segs,
            True,
        )

    def bead(self, p, r, mat, n=10, m=6, basis=(X, Y, Z)):
        if isinstance(r, (float, int)):
            r = (r, r, r)
        u, v, w = (radius * vec for radius, vec in zip(r, basis))
        rings = self.grid(
            n,
            m - 2,
            lambda a, t: p
            + cos((t - 0.5) * pi * (m - 2) / m) * (cos(a * TAU) * u + sin(a * TAU) * v)
            + sin((t - 0.5) * pi * (m - 2) / m) * w,
            mat,
            True,
        )
        for row, pt, flip in [(rings[0], p - w, True), (rings[-1], p + w, False)]:
            center = self.point(pt)
            for a, b in zip(row, row[1:] + row[:1]):
                self.face([a, center, b] if flip else [a, b, center], mat)

    def band(self, pts, width, normal, mat, depth=0.004, edge=None):
        centers = [V(p) for p in pts]
        rim = []
        for i, p in enumerate(centers):
            d = (centers[min(len(centers) - 1, i + 1)] - centers[max(0, i - 1)]).normalized()
            h = normal(p) if callable(normal) else normal
            u = d.cross(h).normalized()
            v = u.cross(d)
            w = width(i / (len(centers) - 1)) if callable(width) else width
            rim.append((p, u * w * 0.5, v * depth))
        profile = [(-0.90, 1), (0.90, 1), (1, 0.75), (1, 0.1), (0.90, 0), (-0.90, 0), (-1, 0.1), (-1, 0.75)]

        def sample(x, y):
            p, u, v = rim[round(y * (len(rim) - 1))]
            h, k = profile[round(x * 8) % 8]
            return p + h * u + k * v

        rows = self.grid(8, len(rim) - 1, sample, mat, True)
        for row in (rows[0], rows[-1]):
            c = self.point(sum((self.v[i] for i in row), V()) / len(row))
            for a, b in zip(row, row[1:] + row[:1]):
                self.face((a, b, c), mat)
        if edge:
            for side in [-1, 1]:
                self.tube([p + side * u * 0.8 + v for p, u, v in rim], 0.0009, edge, 5)

    def make(self, arm=None, fix=True):
        name = ("SK_" if arm else "SM_") + "TheGenie_" + self.name
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(self.v, [], self.faces)
        for k in self.mats:
            mesh.materials.append(material(k))
        mesh.polygons.foreach_set("material_index", self.index)
        mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
        assert len(self.uv) == len(mesh.loops)
        for uvname, factor in [("UVMap", 1), ("UVTile", 5)]:
            uv = mesh.uv_layers.new(name=uvname)
            uv.data.foreach_set("uv", [c * factor for pair in self.uv for c in pair])
        mesh.update()
        if fix:
            bm = bmesh.new()
            bm.from_mesh(mesh)
            bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
            bm.to_mesh(mesh)
            bm.free()
        ob = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(ob)
        if arm:
            skin(ob, arm, self.weights)
        return ob
