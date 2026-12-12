"""Parametric panels, piping, raised seams and cast details. All distances in metres."""

from math import sin, cos, pi, tau, atan2
import bpy
from mathutils import Vector
from red_design import SLOTS, MESH, SURFACES, color

X, Y, Z = (Vector(c) for c in ((1, 0, 0), (0, 1, 0), (0, 0, 1)))
ORIGIN = Vector((0, 0, 0))


def clamp(x):
    return min(1.0, max(0.0, x))


def smooth(a, b, x):
    t = clamp((x - a) / (b - a))
    return t * t * (3 - 2 * t)


def weights(a, b, t):
    s = clamp(t)
    return {a: 1 - s, b: s} if a != b else {a: 1.0}


def bind(master, rig):
    master.modifiers.new("Armature", "ARMATURE").object = rig
    master.modifiers["Armature"].use_deform_preserve_volume = False


def material(key):
    name = "MAT_LittleRed_" + key
    m = bpy.data.materials.get(name)
    if not m:
        m = bpy.data.materials.new(name)
        _, _, rough, metal = SURFACES[key]
        rgb = tuple(max(0.001, ((v + 0.055) / 1.055) ** 2.4) for v in color(key))
        m.diffuse_color = (*rgb, 1)
        m.use_nodes = True
        bsdf = m.node_tree.nodes.get("Principled BSDF")
        bsdf.inputs["Base Color"].default_value = (*rgb, 1)
        bsdf.inputs["Roughness"].default_value = rough
        bsdf.inputs["Metallic"].default_value = metal
        if key == "Wool" or key == "Hood":
            bsdf.inputs["Sheen Weight"].default_value = 0.19
    return m


class Part:
    def __init__(self, name, rig=None, slots=None):
        self.name = name
        self.slots = slots if slots else SLOTS[name]
        self.rig = rig
        self.v = []
        self.faces = []
        self.mats = []
        self.uv = []
        self.w = []

    def vertex(self, p, w):
        self.v.append(Vector(p))
        self.w.append(w(p) if callable(w) else w)
        return len(self.v) - 1

    def face(self, indices, mat, uv, flip=False):
        self.faces.append(tuple(reversed(indices)) if flip else tuple(indices))
        self.mats.append(self.slots.index(mat))
        self.uv.extend(list(reversed(uv)) if flip else uv)

    def panel(self, fn, n, m, mat, w=None, cyclic=True, flip=False, uv=(0, 0, 1, 1)):
        rows = []
        for j in range(m + 1):
            t = j / m
            rows.append([self.vertex(fn(i / n, t), w) for i in range(n if cyclic else n + 1)])
        u0, v0, u1, v1 = uv
        for j in range(m):
            v = v0 + (v1 - v0) * j / m
            vv = v0 + (v1 - v0) * (j + 1) / m
            for i in range(n):
                a = (i + 1) % len(rows[j])
                u = u0 + (u1 - u0) * i / n
                uu = u0 + (u1 - u0) * (i + 1) / n
                self.face(
                    (rows[j][i], rows[j][a], rows[j + 1][a], rows[j + 1][i]),
                    mat,
                    ((u, v), (uu, v), (uu, vv), (u, vv)),
                    flip,
                )
        return rows

    def tube(
        self, path, r, mat, w=None, n=6, loop=False, flat=1.0, up=None, caps=True, centre_weights=False
    ):
        pts = [Vector(p) for p in path]
        if loop and (pts[-1] - pts[0]).length < 1e-6:
            pts.pop()
        if len(pts) < 2:
            raise ValueError(self.name)
        first, last = pts[0], pts[-1]
        indexes = []
        frames = []
        u = Vector(up) if up is not None else (pts[1] - first).orthogonal().normalized()
        for i, p in enumerate(pts):
            prev = pts[i - 1] if i or loop else p
            nex = pts[(i + 1) % len(pts)] if loop or i + 1 < len(pts) else p
            t = (nex - prev).normalized()
            u = u - t * u.dot(t)
            u = u.normalized() if u.length > 0.001 else t.orthogonal().normalized()
            frames.append((u, t.cross(u), t))
        turn = 0.0
        if loop:
            # Close the transported frame as well as the centreline. Without
            # this correction the last span may connect opposite sides of a
            # braided welt, making a folded seam at the back of the basket.
            u0, _, axis = frames[0]
            tail = frames[-1][0]
            last_u = (tail - axis * tail.dot(axis)).normalized()
            turn = atan2(axis.dot(last_u.cross(u0)), last_u.dot(u0))
        for i, (p, (x, y, _)) in enumerate(zip(pts, frames)):
            angle = turn * i / len(pts)
            u = x * cos(angle) + y * sin(angle)
            v = y * cos(angle) - x * sin(angle)
            rr = float(r(i / (len(pts) - 1)) if callable(r) else r)
            influence = w(p) if centre_weights else w
            indexes.append(
                [
                    self.vertex(p + rr * (cos(tau * k / n) * u + flat * sin(tau * k / n) * v), influence)
                    for k in range(n)
                ]
            )
        count = len(pts) if loop else len(pts) - 1
        # Keep the wool weave at the scale of the adjoining garment. A full
        # texture around a 24 mm binding collapses the fibres into a smooth band.
        wool = mat == "WoolEdge" and not callable(r)
        width = tau * r / 0.54 if wool else 1.0
        distance = 0.0
        for i in range(count):
            a, b = indexes[i], indexes[(i + 1) % len(pts)]
            v0 = distance if wool else i / count
            distance += (pts[(i + 1) % len(pts)] - pts[i]).length / 0.54
            v1 = distance if wool else (i + 1) / count
            for k in range(n):
                nxt = (k + 1) % n
                self.face(
                    (a[k], a[nxt], b[nxt], b[k]),
                    mat,
                    (
                        (width * k / n, v0),
                        (width * (k + 1) / n, v0),
                        (width * (k + 1) / n, v1),
                        (width * k / n, v1),
                    ),
                )
        if not loop and caps:
            for row, pt, rev in ((indexes[0], first, True), (indexes[-1], last, False)):
                c = self.vertex(pt, w)
                for k in range(n):
                    self.face((c, row[k], row[(k + 1) % n]), mat, ((0.5, 0.5), (0, 0), (1, 0)), rev)

    def bead(self, center, radii, mat, w=None, n=10, axis=Z):
        p = Vector(center)
        dx, dy, dz = radii
        R = Z.rotation_difference(Vector(axis).normalized()).to_matrix()
        rows_count = max(4, n // 2)
        # Share a pole with the cap fan. A ring only 1.8 degrees from
        # it lost tiny cap faces in the UE static-mesh build. Spread
        # those samples while keeping the exact pole and silhouette.
        pole = min(pi * 0.052, 0.75 * pi / (rows_count + 2))

        def at(u, t):
            a = tau * u
            b = (t - 0.5) * (pi - 2 * pole)
            return p + R @ Vector((dx * cos(a) * cos(b), dy * sin(a) * cos(b), dz * sin(b)))

        rows = self.panel(at, n, rows_count, mat, w)
        for row, k in [(rows[0], -1), (rows[-1], 1)]:
            c = self.vertex(p + R @ (Z * k * dz), w)
            for j in range(n):
                self.face((c, row[j], row[(j + 1) % n]), mat, ((0.5, 0.5), (0, 0), (1, 0)), k < 0)

    def ring(self, p, r, wire, normal, mat, w=None, n=18):
        d = Vector(normal).normalized()
        x = d.orthogonal().normalized()
        y = d.cross(x)
        self.tube(
            [Vector(p) + r * (x * cos(i * tau / n) + y * sin(i * tau / n)) for i in range(n)],
            wire,
            mat,
            w,
            n=6,
            loop=True,
            up=d,
        )

    def buckle(self, p, dx, dz, gauge, mat, w=None):
        # Rounded rectangular frame, tongue and pivot.
        p = Vector(p)
        rim = []
        for sx, sz, a in ((1, 1, 0), (-1, 1, 0.5), (-1, -1, 1), (1, -1, 1.5)):
            for j in range(5):
                h = pi * (a + j * 0.125)
                rim.append(
                    p
                    + X * (sx * (dx - gauge * 2) + cos(h) * gauge * 2)
                    + Z * (sz * (dz - gauge * 2) + sin(h) * gauge * 2)
                )
        self.tube(rim, gauge, mat, w, 8, True, up=Y)
        self.tube([p - X * dx, p - Y * gauge, p + 0.25 * X * dx], gauge * 0.68, mat, w)

    def mesh(self, name=None, deform=True):
        key = name or MESH[self.name]
        me = bpy.data.meshes.new(key)
        me.from_pydata(self.v, [], self.faces)
        for tag in self.slots:
            me.materials.append(material(tag))
        for f, idx in zip(me.polygons, self.mats):
            f.material_index = idx
            f.use_smooth = True
        if len(self.uv) != len(me.loops):
            raise ValueError(key)
        u = me.uv_layers.new(name="UVMap")
        for i, uv in enumerate(self.uv):
            u.data[i].uv = uv
        me.update()
        obj = bpy.data.objects.new(key, me)
        bpy.context.scene.collection.objects.link(obj)
        if self.rig:
            groups = {}
            for i, wd in enumerate(self.w):
                if isinstance(wd, str):
                    wd = {wd: 1.0}
                if not wd:
                    raise ValueError(f"{key} vertex {i} has no weights")
                # Normalize the actual exported set, including three-way
                # blends near the waist where a tiny influence can drop out.
                den = sum(v for v in wd.values() if v >= 0.00001)
                if not den:
                    raise ValueError(f"{key} vertex {i} has no retained influence")
                for bone, val in wd.items():
                    if val < 0.00001:
                        continue
                    if bone not in groups:
                        if bone not in self.rig.data.bones:
                            raise KeyError(bone)
                        groups[bone] = obj.vertex_groups.new(name=bone)
                    groups[bone].add([i], val / den, "REPLACE")
            if deform:
                bind(obj, self.rig)
        return obj


def merge(master, extras):
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = master
    master.select_set(True)
    for o in extras:
        o.select_set(True)
    bpy.ops.object.join()
    return master


def apply(obj, mod):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    if "FINISHED" not in bpy.ops.object.modifier_apply(modifier=mod.name):
        raise RuntimeError(obj.name)
