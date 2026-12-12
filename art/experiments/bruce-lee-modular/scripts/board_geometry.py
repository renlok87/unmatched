"""Reduce the dressed Bruce Lee scene using its original skinning.

Indices returned by the solver select intact FBX corners. Corresponding wedges
on different UV islands retain separate coordinates on the same mesh vertex.
The wrist wraps alone relax positions and weights on the same stencil to
remove overlapping folds. All garment plates use the project's two-sided shader.
"""

import ctypes as ct
from functools import lru_cache

import bpy
import numpy as np

from studio import SCRATCH, check, bind, coords, weights
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

# Relative costs apply within a single material section. A socket seam has
# precedence over a target count. The hard budget applies to the whole skin.
BUDGET = {
    "Body": {
        "Head": 12100,
        "Body": 8650,
        "Eye": 900,
        "Edge": 386,
        "Lashes": 540,
        "Shoulder": 820,
        "Chest": 4130,
        "UpperArm": 1750,
        "InnerSleeve": 164,
        "Wrist": 800,
    },
    "Tracksuit": {"Tracksuit": 15800, "KnitGold": 2170, "Zip": 630, "Hardware": 1620},
    "MandarinShirt": {"MandarinShirt": 8870, "Ivory": 1030, "Binding": 3010},
    "KungFuPants": {"KungFuPants": 7060, "TwillRib": 920},
    "WristWraps": {"Wrap": 4270, "CottonEdge": 1860},
    "Sash": {"SashCotton": 2230, "SashWeave": 720},
    "Sneakers": {
        "Calfskin": 2050,
        "Rubber": 1160,
        "Foxing": 320,
        "Insert": 680,
        "Laces": 1540,
        "Grommet": 950,
    },
    "Slippers": {"Calfskin": 1060, "Rubber": 960, "Foxing": 320, "Sock": 990, "Edging": 720},
    "Pedestal": {"StoneEdge": 1440, "StoneDeck": 480, "SlateInset": 288},
}
PANELS = {"Tracksuit", "KungFuPants", "MandarinShirt"}


@lru_cache(maxsize=1)
def simplifier():
    dll = ct.CDLL(str(SCRATCH / "board-opt/BruceBoard.dll"))
    fn = dll.meshopt_simplifyWithAttributes
    ptr, size = ct.c_void_p, ct.c_size_t
    fn.argtypes = [
        ptr,
        ptr,
        size,
        ptr,
        size,
        size,
        ptr,
        size,
        ptr,
        size,
        ptr,
        size,
        ct.c_float,
        ct.c_uint,
        ptr,
    ]
    fn.restype = size
    return fn


def array(elements, attr, n=1, dtype=np.int32):
    x = np.empty(len(elements) * n, dtype)
    elements.foreach_get(attr, x)
    return x.reshape(-1, n) if n > 1 else x


def edge_ring(triangles):
    edges = np.sort(np.stack((triangles, np.roll(triangles, 1, axis=1)), axis=2).reshape(-1, 2), axis=1)
    edges, n = np.unique(edges, axis=0, return_counts=True)
    return np.unique(edges[n == 1])


def stabilise(corners, xyz):
    """Restore the tangent frame for a collapsed UV triangle at a cap or dart.

    Keep the point nearest the original UV centre. Choose the 3D edge for
    the perpendicular and cap the correction below half a 2k texel.
    """
    uv = corners.copy()
    u = uv[:, 1] - uv[:, 0]
    v = uv[:, 2] - uv[:, 0]
    bad = np.flatnonzero(abs(u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0]) < 1e-11)
    for i in bad:
        face = uv[i]
        j = int(np.argmax(np.linalg.norm(face - np.roll(face, -1, axis=0), axis=1)))
        a, b, c = j, (j + 1) % 3, (j + 2) % 3
        origin = face.mean(0).copy()
        delta = face[b] - face[a]
        length = np.linalg.norm(delta)
        if length < 0.00011:
            face[a] = origin - [0.00009, 0.00005]
            face[b] = origin + [0.00009, -0.00005]
            face[c] = origin + [0, 0.0001]
        else:
            edge = xyz[i, b] - xyz[i, a]
            other = xyz[i, c] - xyz[i, a]
            fraction = np.linalg.norm(np.cross(edge, other)) / max(1e-14, np.dot(edge, edge))
            turn = np.array([-delta[1], delta[0]]) / length
            face[c] += turn * np.clip(length * fraction, 0.00008, 0.00021)
            face += origin - face.mean(0)
    u = uv[:, 1] - uv[:, 0]
    v = uv[:, 2] - uv[:, 0]
    check(np.all(abs(u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0]) > 1e-12), "Collapsed UV triangle")
    return np.ascontiguousarray(uv), len(bad)


class Model:
    def __init__(self, obj, key, deformed):
        self.obj = obj
        self.key = key
        mesh = obj.data
        mesh.calc_loop_triangles()
        self.p = coords(obj)
        self.segment = array(mesh.loop_triangles, "material_index")
        self.tri = array(mesh.loop_triangles, "loops", 3)
        self.corner = array(mesh.loops, "vertex_index")
        self.uv = np.column_stack([array(layer.data, "uv", 2, np.float32) for layer in mesh.uv_layers])
        self.n = array(mesh.corner_normals, "vector", 3, np.float32)
        self.displacements = [d - self.p for d in deformed]
        self.mats = [m.name.removeprefix("BL_") for m in mesh.materials]
        self.pinned = set()
        self.meta = {}

    @property
    @lru_cache(maxsize=1)
    def components(self):
        edges = array(self.obj.data.edges, "vertices", 2)
        coo = coo_matrix((np.ones(len(edges), np.int8), edges.T), shape=(len(self.p),) * 2)
        return connected_components(coo, directed=False)[1]

    def eligible(self, slot, master):
        where = self.tri[self.segment == self.mats.index(slot)]
        ids = self.corner[where]
        if self.key in PANELS and slot == self.key:
            # Remove the inward copy behind the closed fabric. The rounded
            # cuff, collar, piping, welt and physically raised bands stay.
            count = master["clearance"][self.key]["verified_vertices"]
            return where[(ids < count).all(1)]
        if slot == "Wrap":
            keep = []
            for side in np.unique(self.components[ids]):
                f = self.components[ids[:, 0]] == side
                vertices = np.unique(ids[f])
                check(
                    len(vertices) == 2 * master["clearance"]["WristWraps_l"]["verified_vertices"],
                    "Cuff topology",
                )
                keep.append(where[f & (ids < vertices[len(vertices) // 2]).all(1)])
            return np.concatenate(keep)
        if slot == "Laces":
            # The 290 half-millimetre interrupted stitches are below a board
            # pixel. Keep the crosses, eye stays, bow, loose ends and tongue.
            labels = self.components[ids[:, 0]]
            return where[np.bincount(labels)[labels] > 30]
        return where

    def relax_wrap(self, source):
        """Untangle the narrow corners left by the two cuts across the wrist.
        Smooth longitudinal and circumferential coordinates on the *existing*
        outer MetaHuman patch. Keep each rim on its own cut plane and use
        the same stencil for the original weight field.
        """
        from scipy.sparse import csr_matrix
        from wardrobe import J, DIRECTIONS

        self.reweighted = weights(self.obj)
        for sign, side in ((-1, "r"), (1, "l")):
            tri = self.corner[source]
            tri = tri[self.p[tri[:, 0], 0] * sign > 0]
            ids, indices = np.unique(tri.ravel(), return_inverse=True)
            faces = indices.reshape(-1, 3)
            edges, counts = np.unique(
                np.sort(np.stack([faces, np.roll(faces, 1, axis=1)], axis=2).reshape(-1, 2), axis=1),
                axis=0,
                return_counts=True,
            )
            border = np.unique(edges[counts == 1])
            pair = np.concatenate([edges, edges[:, ::-1]])
            interior = np.concatenate([counts, counts]) > 1
            pair = pair[~(np.isin(pair[:, 0], border) & interior)]
            norm = np.bincount(pair[:, 0])
            move = csr_matrix((1.0 / norm[pair[:, 0]], pair.T), shape=(len(ids), len(ids)))
            original = self.p[ids].astype(float)
            axis = np.array(DIRECTIONS[side])
            base = np.array(J["hand_" + side]) + [0.0, 0.0, 0.21]
            along = (original - base) @ axis
            radial = original - base - along[:, None] * axis
            width = np.linalg.norm(radial, axis=1)
            dirs = radial / width[:, None]
            bones = sorted(set(k for i in ids for k in self.reweighted[i]))
            weight = np.array([[self.reweighted[i].get(b, 0) for b in bones] for i in ids])
            params = np.column_stack([along, dirs, width, weight])
            for i in range(18):
                params = 0.31 * params + 0.69 * (move @ params)
                params[:, 1:4] /= np.linalg.norm(params[:, 1:4], axis=1)[:, None]
                params[border, 0] = along[border]
            points = base + params[:, 0, None] * axis + params[:, 1:4] * (params[:, 4, None] + 0.00015)
            self.p[ids] = points
            for i, row in zip(ids, params[:, 5:]):
                self.reweighted[i] = dict(zip(bones, row))
            normal = np.cross(
                points[faces[:, 1]] - points[faces[:, 0]], points[faces[:, 2]] - points[faces[:, 0]]
            )
            sums = np.zeros_like(points)
            for c in range(3):
                np.add.at(sums, faces[:, c], normal)
            sums /= np.maximum(1e-15, np.linalg.norm(sums, axis=1)[:, None])
            all_normals = np.zeros_like(self.p)
            all_normals[ids] = sums
            touched = np.isin(self.corner, ids)
            self.n[touched] = all_normals[self.corner[touched]]

    def solve(self, source, slot, target):
        if len(source) <= target:
            return source
        triangles = self.corner[source]
        corners = source.ravel()
        # Split seam vertices before simplification. Quantisation applies
        # only to island detection. The actual payload is full precision.
        key = np.column_stack((triangles.ravel(), np.rint(self.uv[corners] * 1e6).astype(np.int32)))
        _, ix, mapped = np.unique(key, axis=0, return_index=True, return_inverse=True)
        src = corners[ix]
        vertices = self.corner[src]
        pt = np.ascontiguousarray(self.p[vertices], dtype=np.float32)
        indices = np.ascontiguousarray(mapped, dtype=np.uint32)
        # UVs, shading normals and the displacement in three extreme poses
        # all affect the cost. No bone index is averaged across fingers.
        features = [self.n[src], self.uv[src]]
        normal = 0.007 if self.key == "Body" else 0.003
        penalty = (
            [normal] * 3
            + ([0.11] * 2 if slot in PANELS or self.key == "Body" else [0.002] * 2)
            + [0.0015] * 2
        )
        for delta in self.displacements:
            features.append(delta[vertices])
            penalty += [0.33] * 3
        attributes = np.ascontiguousarray(np.column_stack(features), np.float32)
        cost = np.ascontiguousarray(penalty, np.float32)
        check(
            attributes.shape[1] == len(cost) <= 16 and np.isfinite(attributes).all(), "Bad vertex attributes"
        )
        locks = np.zeros(len(vertices), np.uint8)
        if self.key == "Body" or slot in ("Foxing", "Rubber"):
            locks[np.isin(vertices, edge_ring(triangles))] = 1
        if slot == "Rubber":
            locks[pt[:, 2] <= 0.21012] = 1
        if slot in PANELS or slot == "Wrap":
            # A dart meeting a UV boundary can collapse onto its own wedge
            # at the inseam. Retain all split points on the fabric panel.
            locks[np.bincount(vertices)[vertices] > 1] = 1
        if slot == "Head":
            x, y, z = pt.T
            locks[(abs(x) < 0.058) & (y < -0.056) & (z > 1.79) & (z < 1.832)] = 1
        if self.pinned:
            locks[np.isin(vertices, sorted(self.pinned))] = 1
        dest = np.empty_like(indices)
        err = ct.c_float()
        out = simplifier()(
            dest.ctypes.data,
            indices.ctypes.data,
            indices.size,
            pt.ctypes.data,
            len(pt),
            pt.strides[0],
            attributes.ctypes.data,
            attributes.strides[0],
            cost.ctypes.data,
            len(cost),
            locks.ctypes.data,
            target * 3,
            1.0,
            0,
            ct.byref(err),
        )
        check(0 < out <= dest.size and out % 3 == 0 and dest[:out].max() < len(src), "Bad QEM result")
        # The optimizer works on UV wedges. After welding two wedges of
        # the same vertex an island can leave zero-area corner triangles.
        result = src[dest[:out]].reshape(-1, 3)
        ordered = np.sort(self.corner[result], axis=1)
        valid = (ordered[:, 0] != ordered[:, 1]) & (ordered[:, 1] != ordered[:, 2])
        result = result[valid]
        _, first = np.unique(ordered[valid], axis=0, return_index=True)
        return result[np.sort(first)]

    def reduce(self, arm, master, pins=()):
        if self.key == "Hair":
            return self.strands(arm)
        self.pinned = set(pins)
        if self.pinned:
            faces = self.corner[self.tri]
            for _ in range(1 if self.key == "WristWraps" else 2):
                touched = np.isin(faces, list(self.pinned)).any(1)
                self.pinned.update(np.unique(faces[touched]).tolist())
        sections = {}
        for slot, target in BUDGET[self.key].items():
            source = self.eligible(slot, master)
            if slot == "Wrap":
                self.relax_wrap(source)
            result = self.solve(source, slot, target)
            self.meta[slot] = {"input": len(source), "tris": len(result)}
            sections[slot] = result
        return self.apply(arm, sections)

    def apply(self, arm, sections):
        old = self.obj.data
        loops = np.concatenate(list(sections.values()))
        points = self.corner[loops]
        keep, ids = np.unique(points.ravel(), return_inverse=True)
        ids = ids.reshape(-1, 3)
        check(len(np.unique(np.sort(ids, axis=1), axis=0)) == len(ids), "Duplicated triangles in " + self.key)
        mesh = bpy.data.meshes.new(old.name + "_Board")
        mesh.from_pydata(self.p[keep].tolist(), [], ids.tolist())
        for slot in sections:
            mesh.materials.append(old.materials[self.mats.index(slot)])
        faces = np.repeat(np.arange(len(sections), dtype=np.int32), [len(v) for v in sections.values()])
        mesh.polygons.foreach_set("material_index", faces)
        mesh.polygons.foreach_set("use_smooth", np.ones(len(ids), dtype=bool))
        repairs = {}
        xyz = self.p[points]
        area = np.linalg.norm(np.cross(xyz[:, 1] - xyz[:, 0], xyz[:, 2] - xyz[:, 0]), axis=1) * 5e5
        check(float(area.min()) > 1e-6, "Zero-area geometry " + self.key)
        for i, layer in enumerate(old.uv_layers):
            uv = mesh.uv_layers.new(name=layer.name)
            unfolded, n = stabilise(self.uv[loops, 2 * i : 2 * i + 2], xyz)
            repairs[layer.name] = n
            uv.data.foreach_set("uv", unfolded.ravel())
        mesh.uv_layers.active_index = 0
        mesh.uv_layers[0].active_render = True
        mesh.update()
        check(not mesh.validate(verbose=True, clean_customdata=False), "Invalid triangles in " + self.key)
        mesh.normals_split_custom_set(self.n[loops.ravel()].tolist())
        rows = None
        if self.key != "Pedestal":
            if self.key == "Hair":
                rows = "head"
            else:
                source_weights = self.reweighted if self.key == "WristWraps" else weights(self.obj)
                rows = [source_weights[i] for i in keep]
        self.obj.data = mesh
        if rows is not None:
            bind(self.obj, arm, rows)
        check(old.users == 0, "Shared mesh")
        bpy.data.meshes.remove(old)
        print(
            self.key, len(self.tri), "->", len(loops), [(k, len(s)) for k, s in sections.items()], flush=True
        )
        return {
            "original_vertices": len(self.p),
            "source_triangles": len(self.tri),
            "uv_repairs": repairs,
            "min_area_mm2": float(area.min()),
            "sections": self.meta,
            "tris": len(loops),
            "vertices": len(keep),
        }, keep

    def strands(self, arm):
        """Resample actual guide ribbons. Use farthest-point coverage of
        hair roots, silhouettes and tips rather than uniform triangle decimation.
        """
        label = self.components
        counts = np.bincount(label)
        first = np.cumsum(counts) - counts
        check(
            (counts % 3 == 0).all() and (label == np.repeat(np.arange(len(counts)), counts)).all(),
            "Changed guide topology",
        )
        last = first + counts - 1
        ids = np.empty(len(self.p), dtype=np.int32)
        ids[self.corner] = np.arange(len(self.corner), dtype=np.int32)
        row_counts = counts // 3
        center = first + 3 * (row_counts // 2) + 1
        groups = np.empty(len(counts), dtype=np.int32)
        groups[label[self.corner[self.tri[:, 0]]]] = self.segment
        feature = np.column_stack((self.p[first + 1] * 0.45, self.p[center], self.p[last - 1] * 0.92))
        depth = np.linalg.norm(self.p[center + 1] - self.p[center - 1], axis=1)

        def cover(candidates, n):
            if n >= len(candidates):
                return candidates
            xyz = feature[candidates]
            scale = (np.clip(depth[candidates], 0.0014, 0.016) / 0.006) ** 0.52
            score = np.ones(len(candidates)) * 100
            index = np.argmax(self.p[center[candidates], 2])
            selected = []
            for _ in range(n):
                selected.append(candidates[index])
                delta = xyz - xyz[index]
                score = np.minimum(score, scale * np.einsum("ij,ij->i", delta, delta))
                score[index] = -1.0
                index = score.argmax()
            return np.sort(selected)

        sections = {}
        for mat, slot in enumerate(self.mats):
            candidates = np.flatnonzero(groups == mat)
            if slot == "Hair":
                fine = depth[candidates] < 0.00165
                selected = np.sort(
                    np.concatenate((cover(candidates[~fine], 1180), cover(candidates[fine], 124)))
                )
            elif slot == "Undercoat":
                selected = cover(candidates, 440)
            else:
                selected = candidates
            indices = []
            for g in selected:
                rows = row_counts[g]
                steps = {"Hair": 5 if rows > 14 else 4, "Undercoat": 3, "Brows": 3, "UpperLash": 2}[slot]
                if depth[g] < 0.00165 and slot == "Hair":
                    steps = 3
                samples = np.unique(np.rint(np.linspace(0, rows - 1, steps + 1)).astype(int))
                left = first[g] + samples * 3
                right = left + 2
                # Retain both feathered edges, lift the centreline to
                # compensate for the missing middle column of the arch.
                width = (self.p[right] - self.p[left]) * 0.5
                lifted = 0.38 * (self.p[left] + self.p[right]) * 0.5 + 0.62 * self.p[left + 1]
                growth = {"Hair": 1.385, "Undercoat": 1.31, "Brows": 1.04, "UpperLash": 1.00}[slot]
                scale = growth - (growth - 1) * np.linspace(0, 1, len(left)) ** 5
                self.p[left] = lifted - width * scale[:, None]
                self.p[right] = lifted + width * scale[:, None]
                a, b = ids[left], ids[right]
                indices.append(np.stack((a[:-1], b[:-1], b[1:], a[:-1], b[1:], a[1:]), axis=1).reshape(-1, 3))
            sections[slot] = np.vstack(indices)
            self.meta[slot] = {
                "original_cards": len(candidates),
                "cards": len(selected),
                "tris": len(sections[slot]),
            }
        return self.apply(arm, sections)
