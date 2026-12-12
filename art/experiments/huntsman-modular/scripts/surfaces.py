"""Small mesh builder for skinned garment panels, bindings and groom ribbons.
Vertices are in metres in the pre-pedestal pose. UV0 is per-loop, including the wrap seam.
"""

import math
from collections import defaultdict

import bpy
from mathutils import Vector

X = Vector((1, 0, 0))
Y = Vector((0, 1, 0))
Z = Vector((0, 0, 1))
TAU = math.tau


def sat(t):
    return min(1.0, max(0.0, t))


def smooth(lo, hi, x):
    t = sat((x - lo) / (hi - lo))
    return t * t * (3 - 2 * t)


def lerp(a, b, t):
    return a * (1 - t) + b * t


def weights(value):
    if isinstance(value, str):
        return {value: 1.0}
    w = sorted(((k, v) for k, v in value.items() if v > 0.00005), key=lambda kv: -kv[1])[:4]
    total = sum(v for k, v in w)
    if total < 0.001:
        raise ValueError("Empty weights")
    return {k: v / total for k, v in w}


def mix(a, b, t):
    a, b = weights(a), weights(b)
    return weights({k: lerp(a.get(k, 0), b.get(k, 0), sat(t)) for k in a.keys() | b.keys()})


def interp(seq, t):
    i = min(len(seq) - 2, int(sat(t) * (len(seq) - 1)))
    return lerp(seq[i], seq[i + 1], sat(t) * (len(seq) - 1) - i)


def cubic(seq, t):
    """Interpolating Catmull-Rom spline with repeated boundary points."""
    i = min(len(seq) - 2, int(sat(t) * (len(seq) - 1)))
    u = sat(t) * (len(seq) - 1) - i
    a, b, c, d = seq[max(0, i - 1)], seq[i], seq[i + 1], seq[min(len(seq) - 1, i + 2)]
    return b + (0.5 * u) * ((c - a) + u * ((2 * a - 5 * b + 4 * c - d) + u * (3 * (b - c) + d - a)))


def orthogonal(axis):
    return axis.cross(Z if abs(axis.z) < 0.89 else Y).normalized()


def material(slot):
    name = "MAT_Huntsman_" + slot
    mat = bpy.data.materials.get(name)
    if not mat:
        mat = bpy.data.materials.new(name)
    return mat


class Mesh:
    def __init__(self):
        self.pos, self.weights = [], []
        self.faces, self.slots, self.uvs, self.smooth = [], [], [], []
        self.fibre_uv = {}

    def vert(self, point, bind):
        self.pos.append(Vector(point))
        self.weights.append(weights(bind(point) if callable(bind) else bind))
        return len(self.pos) - 1

    def face(self, indices, slot, uv, flip=False, soft=True):
        self.faces.append(tuple(reversed(indices)) if flip else tuple(indices))
        self.uvs.extend(reversed(uv) if flip else uv)
        self.slots.append(slot)
        self.smooth.append(soft)

    def grid(self, nu, nv, fn, slot, bind, wrap=False, flip=False, uv=None, soft=True, wrap_v=False):
        """Parametric rectangle, optional periodic directions. Normal along dU cross dV."""
        grid = []
        for j in range(nv + 1 - int(wrap_v)):
            row = []
            for i in range(nu + 1 - int(wrap)):
                u, v = i / nu, j / nv
                point = fn(u, v)
                row.append(self.vert(point, bind(point, u, v) if callable(bind) else bind))
            grid.append(row)
        for j in range(nv):
            a, b = grid[j], grid[(j + 1) % len(grid)]
            for i in range(nu):
                k = (i + 1) % len(a)
                us = (
                    (i / nu, j / nv),
                    ((i + 1) / nu, j / nv),
                    ((i + 1) / nu, (j + 1) / nv),
                    (i / nu, (j + 1) / nv),
                )
                self.face(
                    (a[i], a[k], b[k], b[i]),
                    slot(i, j) if callable(slot) else slot,
                    [uv(u, v) for u, v in us] if uv else us,
                    flip,
                    soft,
                )
        return grid

    def cap(self, row, slot, flip=False, soft=False):
        ps = [self.pos[i] for i in row]
        centre = sum(ps, Vector()) / len(row)
        w = defaultdict(float)
        for i in row:
            for k, f in self.weights[i].items():
                w[k] += f / len(row)
        idx = self.vert(centre, w)

        def tex(i):
            a = TAU * i / len(row)
            return (0.5 + 0.48 * math.cos(a), 0.5 + 0.48 * math.sin(a))

        for i, p in enumerate(row):
            self.face((idx, p, row[(i + 1) % len(row)]), slot, ((0.5, 0.5), tex(i), tex(i + 1)), flip, soft)

    def tube(self, points, radius, slot, bind, sides=6, loop=False, caps=True, aspect=1.0, axis=None):
        """Transport a cross section along a path, with UVs proportional to arc length."""
        pts = [Vector(p) for p in points]
        n = len(pts)
        lat, up = [], []
        length = [0.0]
        prev = axis
        for i, p in enumerate(pts):
            a = pts[i - 1] if i or loop else p
            b = pts[(i + 1) % n] if i < n - 1 or loop else p
            d = (b - a).normalized()
            if d.length < 0.5:
                raise ValueError(f"Collapsed {slot} path {i}/{n}")
            u = (prev - d * prev.dot(d)).normalized() if prev is not None else orthogonal(d)
            if u.length < 0.5:
                u = orthogonal(d)
            prev = u
            lat.append(u)
            up.append(d.cross(u))
            if i:
                length.append(length[-1] + (p - a).length)
        if loop:
            length.append(length[-1] + (pts[-1] - pts[0]).length)
        count = n if loop else n - 1

        def sample(u, v):
            j = round(v * count) % n
            r = radius(v) if callable(radius) else radius
            return pts[j] + r * (lat[j] * math.cos(u * TAU) + aspect * up[j] * math.sin(u * TAU))

        def skin(p, u, v):
            return bind(p, v) if callable(bind) else bind

        grid = self.grid(
            sides,
            count,
            sample,
            slot,
            skin,
            True,
            wrap_v=loop,
            uv=lambda u, v: (u, length[round(v * count)] / 0.18),
        )
        if not loop and caps:
            self.cap(grid[0], slot, True)
            self.cap(grid[-1], slot)
        return grid

    def build(self, name, arm=None, collection=None, materials=None):
        data = bpy.data.meshes.new(name)
        data.from_pydata(self.pos, [], self.faces)
        data.update()
        if len(data.loops) != len(self.uvs):
            raise ValueError(name + " invalid loop UVs")
        uv = data.uv_layers.new(name="UVMap")
        uv.data.foreach_set("uv", [c for p in self.uvs for c in p])
        if self.fibre_uv:
            # UV0 addresses the strand atlas. UV1 carries dye variation and position
            # along each strand, and stays stable when the character is animated.
            detail = data.uv_layers.new(name="UVTile", do_init=True)
            packed = list(self.uvs)
            for j, tint in self.fibre_uv.items():
                packed[j] = (tint, self.uvs[j][1])
            detail.data.foreach_set("uv", [c for p in packed for c in p])
            data.uv_layers.active_index = 0
            data.uv_layers[0].active_render = True
        slots = list(dict.fromkeys(self.slots))
        for key in slots:
            data.materials.append(materials[key] if materials and key in materials else material(key))
        indices = {key: i for i, key in enumerate(slots)}
        data.polygons.foreach_set("material_index", [indices[x] for x in self.slots])
        data.polygons.foreach_set("use_smooth", self.smooth)
        ob = bpy.data.objects.new(name, data)
        (collection or bpy.context.scene.collection).objects.link(ob)
        if arm:
            groups = {}
            bins = defaultdict(list)
            for i, w in enumerate(self.weights):
                for bone, val in w.items():
                    if bone not in arm.data.bones:
                        raise ValueError(bone)
                    if bone not in groups:
                        groups[bone] = ob.vertex_groups.new(name=bone)
                    bins[(bone, round(val, 6))].append(i)
            for (bone, val), indices in bins.items():
                groups[bone].add(indices, val, "REPLACE")
            mod = ob.modifiers.new("Armature", "ARMATURE")
            mod.object = arm
            mod.use_deform_preserve_volume = False
        data.update()
        return ob
