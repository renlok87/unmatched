"""Mesh building for piping, seams, frog closures, footwear and the slate base."""

import math
import bpy
import bmesh
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
from mathutils.geometry import barycentric_transform

from studio import UP, FRONT, X, mesh, bind, check, uv2, weights, apply, save_png, REPO, LOOK
from PIL import Image

V = Vector
TAU = math.tau


def rest(arm):
    if arm.animation_data:
        arm.animation_data.action = None
    for bone in arm.pose.bones:
        bone.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()


def pose(arm, clip="Idle", frame=15):
    a = bpy.data.actions["Anim_BruceLee_" + clip]
    arm.animation_data.action = a
    arm.animation_data.action_slot = a.slots[0]
    bpy.context.scene.frame_set(int(frame), subframe=frame - int(frame))
    bpy.context.view_layer.update()


def cc0(key, kind, n=2048, repeats=1):
    name = LOOK["surfaces"][key][0]
    path = REPO / LOOK["cc0_root"] / name / f"{name}_2K-JPG_{kind}.jpg"
    with Image.open(path) as im:
        a = (
            np.asarray(
                im.convert("RGB" if kind in ("Color", "NormalDX") else "L").resize(
                    (round(n / repeats),) * 2, Image.Resampling.LANCZOS
                ),
                dtype=np.float32,
            )
            / 255
        )
    if repeats == 1:
        return a
    idx = np.arange(n) % len(a)
    return a[idx[:, None], idx]


def normals(dx, strength=1.0):
    xy = np.clip((dx[:, :, :2] - 0.5) * strength, -0.345, 0.345)
    z = np.sqrt(np.maximum(0.02, 0.25 - (xy**2).sum(axis=2)))
    return np.dstack((xy + 0.5, 0.5 + z))


def surface_maps():
    for key, label in (
        ("leather", "Leather"),
        ("slate", "Stone"),
        ("cotton", "Cotton"),
        ("metal", "Metal"),
        ("wrap", "Wrap"),
        ("jersey", "Knit"),
    ):
        col = cc0(key, "Color")
        detail = np.clip(col / col.mean((0, 1)) * 0.72, 0.14, 1)
        save_png(label + "_BC", detail)
        save_png(label + "_Normal_DX", cc0(key, "NormalDX"))
        save_png(label + "_Roughness", cc0(key, "Roughness"))
        save_png(label + "_AO", np.clip(0.85 + 0.25 * cc0(key, "Displacement"), 0.81, 1))


class Fit:
    """Barycentric transfer from the actual local panel. No cross-garment skin lookup."""

    def __init__(self, obj, visible=lambda f: True):
        obj.data.calc_loop_triangles()
        self.points = [v.co.copy() for v in obj.data.vertices]
        self.tris = [tuple(tri.vertices) for tri in obj.data.loop_triangles if visible(tri)]
        self.tree = BVHTree.FromPolygons(self.points, self.tris, all_triangles=True)
        self.groups = weights(obj)

    def front(self, x, z, pad=0.002):
        p, normal, _, _ = self.tree.ray_cast(V((x, -0.55, z)), V((0, 1, 0)), 0.76)
        check(p is not None and p.y < 0, f"Missing front fabric below trim {x} {z}")
        return p + FRONT * pad

    def at(self, p):
        pt, n, i, d = self.tree.find_nearest(p)
        tri = self.tris[i]
        a, b, c = [self.points[k] for k in tri]
        if (b - a).cross(c - a).length < 1.0e-10:
            return self.groups[tri[0]]
        v = barycentric_transform(pt, a, b, c, X, -FRONT, UP)
        row = {}
        for k, part in zip(tri, v):
            for bone, value in self.groups[k].items():
                row[bone] = row.get(bone, 0) + max(0, part) * value
        return row


class Shell:
    """Accumulate closed lofts and their cylindrical UVs, with per-point weights."""

    def __init__(self):
        self.pts = []
        self.faces = []
        self.mats = []
        self.uv = []
        self.rows = []

    def face(self, inds, slot, uv):
        self.faces.append(inds)
        self.mats.append(slot)
        self.uv.extend(uv)

    def loft(self, rings, slot, weight, closed=False, caps=True, flip=False, repeat=1):
        start = len(self.pts)
        n, m = len(rings[0]), len(rings)
        check(m >= 2 and n >= 3, "Degenerate loft")
        for j, ring in enumerate(rings):
            check(len(ring) == n, "Inconsistent loft")
            for k, p in enumerate(ring):
                self.pts.append(p)
                self.rows.append(weight(p) if callable(weight) else weight)
        for j in range(m if closed else m - 1):
            r0 = start + j * n
            r1 = start + ((j + 1) % m) * n
            for k in range(n):
                u0, u1 = repeat * k / n, repeat * (k + 1) / n
                v0, v1 = j / (m if closed else m - 1), (j + 1) / (m if closed else m - 1)
                h = (k + 1) % n
                face = (r0 + k, r0 + h, r1 + h, r1 + k)
                uv = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
                if flip:
                    face, uv = face[::-1], uv[::-1]
                self.face(face, slot(j, k) if callable(slot) else slot, uv)
        if caps and not closed:
            for j in (0, m - 1):
                ring = rings[j]
                cent = sum(ring, V()) / n
                v = len(self.pts)
                self.pts.append(cent)
                self.rows.append(weight(cent) if callable(weight) else weight)
                for k in range(n):
                    a = start + j * n + k
                    b = start + j * n + (k + 1) % n
                    face = (v, a, b) if (j != 0) != flip else (v, b, a)
                    uv = [(0.5, 0.5)]
                    for idx in face[1:]:
                        ang = TAU * (idx - start) / n
                        uv.append((0.5 + 0.49 * math.cos(ang), 0.5 + 0.49 * math.sin(ang)))
                    self.face(face, slot(max(0, j - 1), k) if callable(slot) else slot, uv)

    def cord(self, points, radius, slot, weight, n=7, closed=False):
        line = list(map(V, points))
        rings = []
        normal = None
        for i, p in enumerate(line):
            axis = (
                line[(i + 1) % len(line) if closed else min(len(line) - 1, i + 1)]
                - line[i - 1 if closed else max(0, i - 1)]
            ).normalized()
            check(axis.length > 0.9, "Coincident trim points")
            if normal is None or abs(axis.dot(normal)) > 0.999:
                normal = axis.orthogonal().normalized()
            normal = (normal - axis * axis.dot(normal)).normalized()
            side = axis.cross(normal)
            r = radius(i / len(line)) if callable(radius) else radius
            rings.append(
                [p + r * (normal * math.cos(j * TAU / n) + side * math.sin(j * TAU / n)) for j in range(n)]
            )
        self.loft(rings, slot, weight, closed=closed)

    def button(self, center, dims, slot, weight, n=12):
        rings = []
        for i in range(9):
            phi = -1.49 + 2.98 * i / 8
            rings.append(
                [
                    V(center)
                    + V(
                        (
                            dims[0] * math.cos(a) * math.cos(phi),
                            dims[1] * math.sin(a) * math.cos(phi),
                            dims[2] * math.sin(phi),
                        )
                    )
                    for a in (j * TAU / n for j in range(n))
                ]
            )
        self.loft(rings, slot, weight)

    def finish(self, name, materials, arm=None):
        obj = mesh(name, self.pts, self.faces, materials, self.mats, self.uv)
        uv2(obj)
        if arm:
            bind(obj, arm, self.rows)
        return obj


def bisect(obj, origin, direction, outer=True, local=lambda co: True):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    verts = {v for v in bm.verts if local(v.co)}
    edges = [e for e in bm.edges if all(v in verts for v in e.verts)]
    faces = [f for f in bm.faces if all(v in verts for v in f.verts)]
    bmesh.ops.bisect_plane(
        bm,
        geom=list(verts) + edges + faces,
        plane_co=origin,
        plane_no=direction,
        clear_outer=outer,
        clear_inner=not outer,
        dist=0.000005,
    )
    loose = [v for v in bm.verts if not v.link_faces]
    if loose:
        bmesh.ops.delete(bm, geom=loose, context="VERTS")
    bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()


def borders(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    edges = {e for e in bm.edges if e.is_boundary}
    loops = []
    while edges:
        first = min(edges, key=lambda e: e.index)
        edges.remove(first)
        a, b = first.verts
        line = [a]
        while b != line[0]:
            line.append(b)
            other = next((e for e in b.link_edges if e in edges), None)
            check(other is not None, f"Broken cuff on {obj.name}")
            edges.remove(other)
            b = other.other_vert(b)
        loops.append([v.index for v in line])
    bm.free()
    return loops


def thicken(obj, depth, outside=True):
    mod = obj.modifiers.new("Selvedge", "SOLIDIFY")
    mod.offset = 1.0 if outside else -1.0
    mod.thickness = depth
    mod.use_quality_normals = True
    mod.use_rim = True
    apply(obj, mod)
