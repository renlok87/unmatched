"""Geometry helpers for the Beowulf Armor worker (Blender 5.2, headless)."""
from __future__ import annotations

import math
from typing import Callable, Dict, List, Optional, Sequence, Tuple

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

SHELL_OFFSETS_MM = [0.0, 4.0, 13.0, 20.0, 28.0]
SHELL_NAMES = ["Layer_0_Body", "Layer_1_Undercloth", "Layer_2_Armor", "Layer_3_Straps", "Layer_4_OuterCloth"]


# ----------------------------------------------------------------------------- mannequin data
class Body:
    def __init__(self, mannequin_path: str):
        with bpy.data.libraries.load(mannequin_path, link=False) as (df, dt):
            dt.objects = [n for n in df.objects if n in SHELL_NAMES or n == "Mannequin_Body"]
        objs = {o.name: o for o in dt.objects if o is not None}
        self.objs = objs
        self.shells = []
        for n in SHELL_NAMES:
            o = objs[n]
            mw = o.matrix_world
            arr = np.array([tuple(mw @ v.co) for v in o.data.vertices], dtype=np.float64)
            self.shells.append(arr)
        l0 = objs["Layer_0_Body"]
        self.l0_mesh = l0.data
        self.polys = [tuple(p.vertices) for p in l0.data.polygons]
        self.P0 = self.shells[0]
        self.bvh0 = BVHTree.FromPolygons([Vector(p) for p in self.P0], self.polys, all_triangles=False)
        # dominant bone per vertex from Mannequin_Body weights (same topology)
        mb = objs["Mannequin_Body"]
        bone_groups = {g.index: g.name for g in mb.vertex_groups if not g.name.startswith("VG_") and g.name not in (
            "Left", "Mid", "Right", "body", "nippleTip", "nipple", "lips", "fingernails", "toenails", "ears", "scalp", "genitals")}
        self.dom = []
        for v in mb.data.vertices:
            best, bw = None, -1.0
            for g in v.groups:
                if g.group in bone_groups and g.weight > bw:
                    best, bw = bone_groups[g.group], g.weight
            self.dom.append(best or "")
        self.vg = {g.name: g.index for g in mb.vertex_groups}
        self.mb = mb

    def offset_pos(self, idx: int, d_mm: float) -> Vector:
        offs = SHELL_OFFSETS_MM
        d = max(0.0, d_mm)
        if d >= offs[-1]:
            a, b = self.shells[-2][idx], self.shells[-1][idx]
            t = (d - offs[-2]) / (offs[-1] - offs[-2])
            return Vector(a + (b - a) * t)
        for k in range(len(offs) - 1):
            if offs[k] <= d <= offs[k + 1]:
                t = (d - offs[k]) / (offs[k + 1] - offs[k])
                a, b = self.shells[k][idx], self.shells[k + 1][idx]
                return Vector(a + (b - a) * t)
        return Vector(self.shells[0][idx])

    def signed_dist(self, p: Vector) -> float:
        loc, nrm, _, dist = self.bvh0.find_nearest(p)
        if loc is None:
            return 1.0
        return (p - loc).dot(nrm)

    def push_out(self, p: Vector, min_off: float) -> Vector:
        loc, nrm, _, dist = self.bvh0.find_nearest(p)
        if loc is None:
            return p
        s = (p - loc).dot(nrm)
        if s < min_off:
            return p + nrm * (min_off - s)
        return p


# ----------------------------------------------------------------------------- bmesh utils
def levelset_cut(bm: bmesh.types.BMesh, f: Callable[[Vector], float], snap: float = 0.22) -> None:
    """Remove the region where f(p) > 0, cutting faces exactly along the f = 0 iso-line."""
    fv = {v: f(v.co.copy()) for v in bm.verts}
    for v, val in fv.items():
        if abs(val) < 1e-9:
            fv[v] = -1e-9
    # snap pass (avoid slivers)
    snapped = set()
    for e in list(bm.edges):
        a, b = e.verts
        fa, fb = fv[a], fv[b]
        if (fa > 0) == (fb > 0) or fa == 0.0 or fb == 0.0:
            continue
        t = fa / (fa - fb)
        if t < snap and a not in snapped:
            a.co = a.co.lerp(b.co, t)
            fv[a] = 0.0
            snapped.add(a)
        elif t > 1.0 - snap and b not in snapped:
            b.co = a.co.lerp(b.co, t)
            fv[b] = 0.0
            snapped.add(b)
    cross = [e for e in bm.edges if (fv[e.verts[0]] > 0 and fv[e.verts[1]] < 0) or (fv[e.verts[0]] < 0 and fv[e.verts[1]] > 0)]
    newv = set()
    for e in cross:
        a, b = e.verts
        fa, fb = fv[a], fv[b]
        t = fa / (fa - fb)
        ne, nv = bmesh.utils.edge_split(e, a, t)
        nv.co = a.co.lerp(b.co, t) if (nv.co - a.co).length > 0 else nv.co
        fv[nv] = 0.0
        newv.add(nv)
    zero = {v for v, val in fv.items() if val == 0.0}
    for face in list(bm.faces):
        zs = [v for v in face.verts if v in zero]
        if len(zs) < 2:
            continue
        pos = [v for v in face.verts if fv[v] > 0]
        neg = [v for v in face.verts if fv[v] < 0]
        if not pos or not neg:
            continue
        # connect the two zero verts that separate pos from neg
        verts = list(face.verts)
        n = len(verts)
        best = None
        for i in range(len(zs)):
            for j in range(i + 1, len(zs)):
                ia, ib = verts.index(zs[i]), verts.index(zs[j])
                if (ib - ia) % n in (1, n - 1):
                    continue
                best = (zs[i], zs[j])
        if best:
            try:
                bmesh.utils.face_split(face, best[0], best[1])
            except Exception:
                pass
    kill = [fc for fc in bm.faces if any(fv.get(v, -1) > 0 for v in fc.verts)]
    bmesh.ops.delete(bm, geom=kill, context="FACES")
    loose = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=loose, context="VERTS")


def keep_largest_component(bm: bmesh.types.BMesh) -> None:
    bm.faces.ensure_lookup_table()
    seen = set()
    comps = []
    for f in bm.faces:
        if f in seen:
            continue
        stack = [f]
        comp = []
        seen.add(f)
        while stack:
            c = stack.pop()
            comp.append(c)
            for e in c.edges:
                for g in e.link_faces:
                    if g not in seen:
                        seen.add(g)
                        stack.append(g)
        comps.append(comp)
    comps.sort(key=len, reverse=True)
    kill = [f for comp in comps[1:] for f in comp]
    if kill:
        bmesh.ops.delete(bm, geom=kill, context="FACES")
        loose = [v for v in bm.verts if not v.link_faces]
        bmesh.ops.delete(bm, geom=loose, context="VERTS")


def boundary_loops(bm: bmesh.types.BMesh) -> List[List[bmesh.types.BMVert]]:
    bedges = {e for e in bm.edges if e.is_boundary}
    loops = []
    used = set()
    for e0 in bedges:
        if e0 in used:
            continue
        used.add(e0)
        loop = [e0.verts[0], e0.verts[1]]
        cur = e0.verts[1]
        prev_e = e0
        while True:
            nxt = None
            for e in cur.link_edges:
                if e in bedges and e not in used:
                    nxt = e
                    break
            if nxt is None:
                break
            used.add(nxt)
            cur = nxt.other_vert(cur)
            if cur is loop[0]:
                break
            loop.append(cur)
        loops.append(loop)
    return loops


def relax(bm, body: Body, iters: int, lam: float, min_off: float, boundary_lam: float = 0.3, mask=None) -> None:
    for _ in range(iters):
        newco = {}
        for v in bm.verts:
            if mask is not None and not mask(v):
                continue
            if v.is_boundary:
                nb = [e.other_vert(v) for e in v.link_edges if e.is_boundary]
                l = boundary_lam
            else:
                nb = [e.other_vert(v) for e in v.link_edges]
                l = lam
            if not nb:
                continue
            avg = sum((n.co for n in nb), Vector()) / len(nb)
            newco[v] = v.co + (avg - v.co) * l
        for v, c in newco.items():
            v.co = body.push_out(c, min_off)


def triangulate_ngons(bm) -> None:
    ng = [f for f in bm.faces if len(f.verts) > 4]
    if ng:
        bmesh.ops.triangulate(bm, faces=ng, quad_method="BEAUTY", ngon_method="BEAUTY")


# ----------------------------------------------------------------------------- 2D hull
def convex_hull_2d(pts: Sequence[Tuple[float, float]]) -> List[Tuple[float, float]]:
    P = sorted(set((round(x, 6), round(y, 6)) for x, y in pts))
    if len(P) < 3:
        return list(P)

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lower, upper = [], []
    for p in P:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    for p in reversed(P):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]


def ray_polygon(hull: Sequence[Tuple[float, float]], ang: float, origin=(0.0, 0.0)) -> float:
    dx, dy = math.cos(ang), math.sin(ang)
    ox, oy = origin
    best = 0.0
    n = len(hull)
    for i in range(n):
        ax, ay = hull[i]
        bx, by = hull[(i + 1) % n]
        ex, ey = bx - ax, by - ay
        den = dx * ey - dy * ex
        if abs(den) < 1e-12:
            continue
        t = ((ax - ox) * ey - (ay - oy) * ex) / den
        s = ((ax - ox) * dy - (ay - oy) * dx) / den
        if t > 0 and -1e-9 <= s <= 1 + 1e-9:
            best = max(best, t)
    return best


# ----------------------------------------------------------------------------- lofting
def frames_along(centers: List[Vector], u0: Vector) -> List[Tuple[Vector, Vector, Vector]]:
    """Parallel-transport frames: returns (axis, u, v) per center."""
    out = []
    n = len(centers)
    u = u0.copy()
    prev_a = None
    for i in range(n):
        if i == 0:
            a = (centers[1] - centers[0]).normalized()
        elif i == n - 1:
            a = (centers[-1] - centers[-2]).normalized()
        else:
            a = (centers[i + 1] - centers[i - 1]).normalized()
        if prev_a is not None:
            q = prev_a.rotation_difference(a)
            u = q @ u
        u = (u - a * u.dot(a)).normalized()
        v = a.cross(u).normalized()
        out.append((a, u, v))
        prev_a = a
    return out


def section_hull(bvh: BVHTree, c: Vector, u: Vector, v: Vector, n_rays: int = 48, max_ray: float = 0.3,
                 recenter: int = 2, accept: Optional[Callable[[Vector], bool]] = None):
    """Cast rays in the (u,v) plane from c; return (center, hull2d) of the hit cross-section."""
    for it in range(recenter + 1):
        pts = []
        for j in range(n_rays):
            a = 2 * math.pi * j / n_rays
            d = u * math.cos(a) + v * math.sin(a)
            loc, nrm, idx, dist = bvh.ray_cast(c, d, max_ray)
            if loc is None:
                continue
            if accept is not None and not accept(loc):
                continue
            pts.append(((loc - c).dot(u), (loc - c).dot(v)))
        if len(pts) < 3:
            return c, []
        hull = convex_hull_2d(pts)
        if it < recenter:
            cx = sum(p[0] for p in hull) / len(hull)
            cy = sum(p[1] for p in hull) / len(hull)
            c = c + u * cx + v * cy
    # guarantee the returned centre lies inside the convex hull
    cx = sum(p[0] for p in hull) / len(hull)
    cy = sum(p[1] for p in hull) / len(hull)
    c = c + u * cx + v * cy
    hull = [(x - cx, y - cy) for x, y in hull]
    return c, hull


def loft_grid(rows: List[List[Vector]], closed: bool = True, cap_end: Optional[Vector] = None):
    """Return (verts, faces, uv_tile per face-loop) for a ring grid. UVs in meters (u around, v along)."""
    nr = len(rows)
    nc = len(rows[0])
    verts = [p for r in rows for p in r]
    faces = []
    # u per (row, col incl. wrap) ; v per (row, col)
    U = []
    for r in rows:
        acc = [0.0]
        for j in range(1, nc + (1 if closed else 0)):
            acc.append(acc[-1] + (r[j % nc] - r[j - 1]).length)
        U.append(acc)
    V = [[0.0] * nc for _ in range(nr)]
    for j in range(nc):
        for i in range(1, nr):
            V[i][j] = V[i - 1][j] + (rows[i][j] - rows[i - 1][j]).length
    uvs = []
    jmax = nc if closed else nc - 1
    for i in range(nr - 1):
        for j in range(jmax):
            j2 = (j + 1) % nc
            a, b, c, d = i * nc + j, i * nc + j2, (i + 1) * nc + j2, (i + 1) * nc + j
            faces.append((a, b, c, d))
            uj2 = U[i][j + 1] if j + 1 <= len(U[i]) - 1 else U[i][j2]
            uj2n = U[i + 1][j + 1] if j + 1 <= len(U[i + 1]) - 1 else U[i + 1][j2]
            # average u of the two rows to keep islands shear-free
            ua = (U[i][j] + U[i + 1][j]) * 0.5
            ub = (uj2 + uj2n) * 0.5
            uvs.append([(ua, V[i][j]), (ub, V[i][j2] if j2 != 0 or not closed else V[i][0]),
                        (ub, V[i + 1][j2] if j2 != 0 or not closed else V[i + 1][0]), (ua, V[i + 1][j])])
    if cap_end is not None:
        ci = len(verts)
        verts.append(cap_end)
        i = nr - 1
        for j in range(nc):
            j2 = (j + 1) % nc
            faces.append((i * nc + j, i * nc + j2, ci))
            p = rows[i]
            uvs.append([(U[i][j] * 0.5, V[i][j]), (U[i][min(j + 1, len(U[i]) - 1)] * 0.5, V[i][j2]),
                        (U[i][j] * 0.5, V[i][j] + (cap_end - p[j]).length)])
    return verts, faces, uvs


class PartBuilder:
    """Accumulates geometry (verts, faces, per-loop UVTile, material index, part tag)."""

    def __init__(self):
        self.verts: List[Vector] = []
        self.faces: List[Tuple[int, ...]] = []
        self.uvs: List[List[Tuple[float, float]]] = []
        self.mats: List[int] = []
        self.tags: List[str] = []

    def add(self, verts, faces, uvs, mat: int, tag: str, uv_split: float = 0.9):
        base = len(self.verts)
        self.verts.extend(Vector(v) for v in verts)
        for f, uv in zip(faces, uvs):
            self.faces.append(tuple(base + i for i in f))
            # split long islands so they fit the UV atlas: seam where face-centre u crosses multiples of uv_split
            umid = sum(p[0] for p in uv) / len(uv)
            vmid = sum(p[1] for p in uv) / len(uv)
            su = math.floor(umid / uv_split) * uv_split
            sv = math.floor(vmid / uv_split) * uv_split
            self.uvs.append([(p[0] - su, p[1] - sv) for p in uv])
            self.mats.append(mat)
            self.tags.append(tag)

    def to_object(self, name: str, materials: List[bpy.types.Material]) -> bpy.types.Object:
        me = bpy.data.meshes.new(name)
        me.from_pydata([tuple(v) for v in self.verts], [], self.faces)
        me.update()
        for m in materials:
            me.materials.append(m)
        uvt = me.uv_layers.new(name="UVTile")
        for poly, uv, mi in zip(me.polygons, self.uvs, self.mats):
            poly.material_index = mi
            for k, li in enumerate(poly.loop_indices):
                uvt.data[li].uv = uv[k]
        a = me.attributes.new("part_tag", "INT", "FACE")
        tagids = {}
        for i, t in enumerate(self.tags):
            tagids.setdefault(t, len(tagids))
            a.data[i].value = tagids[t]
        me["part_tags"] = list(tagids.keys())
        ob = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(ob)
        return ob


def bm_to_part(bm, uv_layer_name="UVTile"):
    """Extract verts / faces / UVTile loops from a bmesh into PartBuilder.add() format."""
    bm.verts.index_update()
    uvl = bm.loops.layers.uv.get(uv_layer_name)
    verts = [v.co.copy() for v in bm.verts]
    faces, uvs = [], []
    for f in bm.faces:
        faces.append(tuple(v.index for v in f.verts))
        uvs.append([tuple(l[uvl].uv) if uvl else (0.0, 0.0) for l in f.loops])
    return verts, faces, uvs


# ----------------------------------------------------------------------------- tubes along paths
def resample_path(pts: List[Vector], step: float, closed: bool) -> List[Vector]:
    P = list(pts) + ([pts[0]] if closed else [])
    seg = [(P[i + 1] - P[i]).length for i in range(len(P) - 1)]
    L = sum(seg)
    n = max(3, int(round(L / step)))
    out = []
    targets = [L * k / n for k in range(n + (0 if closed else 1))]
    acc = 0.0
    i = 0
    for t in targets:
        while i < len(seg) - 1 and acc + seg[i] < t:
            acc += seg[i]
            i += 1
        s = (t - acc) / seg[i] if seg[i] > 1e-12 else 0.0
        out.append(P[i].lerp(P[i + 1], min(1.0, max(0.0, s))))
    return out


def smooth_path(pts: List[Vector], iters: int, closed: bool, lam: float = 0.5) -> List[Vector]:
    P = [p.copy() for p in pts]
    n = len(P)
    for _ in range(iters):
        Q = [p.copy() for p in P]
        for i in range(n):
            if not closed and (i == 0 or i == n - 1):
                continue
            a, b = P[(i - 1) % n], P[(i + 1) % n]
            Q[i] = P[i] + ((a + b) * 0.5 - P[i]) * lam
        P = Q
    return P


def sweep_profile(path: List[Vector], normals: List[Vector], binormals: List[Vector],
                  profile: List[Tuple[float, float]], closed_path: bool, cap: bool = True):
    """Sweep a closed 2D profile (b, n) along a path. Returns verts, faces, uvs (u = along, v = around)."""
    m = len(path)
    k = len(profile)
    verts = []
    for i in range(m):
        for (pb, pn) in profile:
            verts.append(path[i] + binormals[i] * pb + normals[i] * pn)
    # u along
    U = [0.0]
    for i in range(1, m + (1 if closed_path else 0)):
        U.append(U[-1] + (path[i % m] - path[i - 1]).length)
    # v around profile (open UV at profile seam)
    Vp = [0.0]
    for j in range(1, k + 1):
        a, b = profile[j - 1], profile[j % k]
        Vp.append(Vp[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
    faces, uvs = [], []
    imax = m if closed_path else m - 1
    for i in range(imax):
        i2 = (i + 1) % m
        for j in range(k):
            j2 = (j + 1) % k
            faces.append((i * k + j, i2 * k + j, i2 * k + j2, i * k + j2))
            uvs.append([(U[i], Vp[j]), (U[i + 1], Vp[j]), (U[i + 1], Vp[j + 1]), (U[i], Vp[j + 1])])
    if cap and not closed_path:
        for (ii, flip) in ((0, True), (m - 1, False)):
            idx = [ii * k + j for j in range(k)]
            for t in range(1, k - 1):
                tri = (idx[0], idx[t], idx[t + 1])
                if flip:
                    tri = tri[::-1]
                faces.append(tri)
                pb = [profile[0], profile[t], profile[t + 1]]
                uvs.append([(p[0] + U[ii], p[1]) for p in pb])
    return verts, faces, uvs


def surface_frames(path: List[Vector], bvh: BVHTree, closed: bool, inward_ref: Optional[Callable[[Vector, Vector], Vector]] = None):
    """Normals from nearest surface; binormal = n x t."""
    m = len(path)
    N, B = [], []
    for i in range(m):
        if closed:
            t = (path[(i + 1) % m] - path[(i - 1) % m]).normalized()
        else:
            t = (path[min(i + 1, m - 1)] - path[max(i - 1, 0)]).normalized()
        loc, nrm, _, _ = bvh.find_nearest(path[i])
        n = nrm.copy() if nrm is not None else Vector((0, 0, 1))
        n = (n - t * n.dot(t)).normalized()
        b = n.cross(t).normalized()
        N.append(n)
        B.append(b)
    return N, B


def bvh_from_object(ob: bpy.types.Object) -> BVHTree:
    me = ob.data
    mw = ob.matrix_world
    return BVHTree.FromPolygons([mw @ v.co for v in me.vertices], [tuple(p.vertices) for p in me.polygons])


def bvh_from_lists(verts, faces) -> BVHTree:
    return BVHTree.FromPolygons([Vector(v) for v in verts], [tuple(f) for f in faces])
