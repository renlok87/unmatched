"""Attribute-aware indexed reduction and guide resampling for the Huntsman board model."""

import ctypes as ct
from pathlib import Path

import numpy as np

from board_budget import RIBBONS, TRIMS


def vectorized(items, key, dimensions=1, dtype=np.int32):
    a = np.empty(len(items) * dimensions, dtype=dtype)
    items.foreach_get(key, a)
    return a.reshape((-1, dimensions)) if dimensions > 1 else a


class Source:
    """Extract the actual FBX triangle corners, including authored UV seams and split normals."""

    def __init__(self, mesh, motion=None):
        self.motion = motion
        self.positions = vectorized(mesh.vertices, "co", 3, np.float32)
        self.vertex = vectorized(mesh.loops, "vertex_index")
        self.uv = np.stack([vectorized(uv.data, "uv", 2, np.float32) for uv in mesh.uv_layers], axis=1)
        self.normal = vectorized(mesh.corner_normals, "vector", 3, np.float32)
        mesh.calc_loop_triangles()
        self.triangles = vectorized(mesh.loop_triangles, "loops", 3)
        self.material = vectorized(mesh.loop_triangles, "material_index")
        self.start = vectorized(mesh.polygons, "loop_start")
        self.size = vectorized(mesh.polygons, "loop_total")
        self.groups = vectorized(mesh.polygons, "material_index")

    def trim(self, part, key, slot, optimizer):
        """Keep the path of each strand of trim even when it is less than a pixel wide.

        Each disconnected feature uses the source grid parameterization. Select whole
        rows and columns; a generic quadric collapse often pinches such tubes flat.
        """
        cols, rows, across, along, expected = TRIMS[part, key]
        mask = self.groups == slot
        parent = np.arange(len(self.positions))
        edges = self.vertex[self.triangles[self.material == slot]][:, [0, 1, 1, 2]].reshape(-1, 2)
        while True:
            i, j = parent[edges].T
            if np.array_equal(i, j):
                break
            np.minimum.at(parent, np.maximum(i, j), np.minimum(i, j))
            parent = parent[parent]
        root = parent[self.vertex[self.start]]
        candidates = []
        leftovers = []
        for component in np.unique(root[mask]):
            faces = np.flatnonzero(mask & (root == component))
            quads = faces[self.size[faces] == 4]
            if len(quads) == rows * cols:
                candidates.append(quads)
            elif part == "Gear" or (part == "Coat" and len(quads) > 20):
                leftovers.append(int(component))
        if len(candidates) != expected:
            raise ValueError(f"{part}.{key} trim count {len(candidates)} != {expected}")
        loops = self.start[np.stack(candidates).reshape((-1, rows, cols)), None] + np.arange(4)
        # Preserve the winding and each side of the original UV seam.
        u = np.rint(np.linspace(0, cols, across + 1)).astype(int)
        v = np.rint(np.linspace(0, rows, along + 1)).astype(int)
        if part == "Gear":
            # Each corner has five samples. Preserve both tangents on the long straights.
            v = np.array([0, 2, 4, 5, 7, 9, 10, 12, 14, 15, 17, 19, 20])
        pieces = np.stack(
            (
                loops[:, v[:-1, None], u[:-1], 0],
                loops[:, v[:-1, None], u[1:] - 1, 1],
                loops[:, v[1:, None] - 1, u[1:] - 1, 2],
                loops[:, v[1:, None] - 1, u[:-1], 3],
            ),
            axis=-1,
        )
        lids = pieces.reshape(-1, 4)[:, [0, 1, 2, 0, 2, 3]].ravel()
        corners, indices = np.unique(lids, return_inverse=True)
        src = self.vertex[corners]
        pos = self.positions[src].copy()
        # Slightly thicken stitches at board distance. This never changes the skinning.
        if part in {"Cap", "Boots", "Bracers"}:
            pos += self.normal[corners] * 0.00064
        if part == "Cap":
            # Clear the folded crown where the coarse surface bridges a concavity.
            radial = pos[:, :2] - pos[:, :2].mean(axis=0)
            pos[:, :2] += radial / np.linalg.norm(radial, axis=1)[:, None] * 0.0027
        result = (pos, src, indices.reshape(-1, 3), self.uv[corners], self.normal[corners])
        if not leftovers:
            return result
        extra = np.isin(parent[self.vertex[self.triangles[:, 0]]], leftovers)
        edge = self.solid(part, key, slot, {"Gold": 440, "Seam": 180, "Cognac": 110}[key], optimizer, extra)
        return tuple(
            np.concatenate((a, b + len(src) if i == 2 else b)) for i, (a, b) in enumerate(zip(result, edge))
        )

    def solid(self, part, key, slot, target, optimizer, select=None):
        mask = self.material == slot
        if select is not None:
            mask &= select
        loops = self.triangles[mask].reshape(-1)
        # Vertices on the two sides of a texture seam must remain distinct. Both wedges
        # share the source control point so the simplifier can move them together.
        uv = self.uv[loops, :2]
        packed = np.column_stack([self.vertex[loops], np.rint(uv.reshape(len(loops), -1) * 65536).astype(np.int32)])
        _, keep, indices = np.unique(packed, axis=0, return_index=True, return_inverse=True)
        corners = loops[keep]
        vid = self.vertex[corners]
        pos = self.positions[vid]
        # Retain silhouettes, cloth folds and the high-frequency facial UV layout.
        # A surviving control point keeps its original position and all bone weights.
        uv_weight = 0.19 if key == "Head" else 0.035
        weights = np.array([0.095] * 3 + [uv_weight] * 2, dtype=np.float32)
        attrib = np.column_stack((self.normal[corners], self.uv[corners, 0]))
        lock = np.zeros(len(vid), np.uint8)
        if key in {"Drape", "Trouser", "DarkHide"} and part in {"Coat", "Trousers"}:
            # Flat panels must bend with the knees on the last frames of DeathSettle.
            # Protect high deformation gradients, regardless of the rest-pose curvature.
            attrib = np.column_stack((attrib, self.motion[vid]))
            weights = np.r_[weights, np.full(self.motion.shape[1], 3.0, np.float32)]
        if key == "Sole":
            lock[pos[:, 2] <= 0.2102] = 1
        if part == "Body" and key in {"Head", "Hands"}:
            # The original rim at the junction with masked skin must stay under the garments.
            tri_vid = self.vertex[loops].reshape(-1, 3)
            e = np.concatenate([tri_vid[:, [0, 1]], tri_vid[:, [1, 2]], tri_vid[:, [2, 0]]])
            edges, n = np.unique(np.sort(e, axis=1), axis=0, return_counts=True)
            lock[np.isin(vid, edges[n == 1].ravel())] = 1

        # On tiny closed items (eyelets and individual stitches), a collapse can
        # produce a spike of zero-area faces. Search the input budget for a useful,
        # non-degenerate triangulation instead of keeping those faces in the FBX.
        geometric_vertex = np.unique(np.round(pos, 7), axis=0, return_inverse=True)[1].ravel()

        def fit(budget):
            tris = optimizer(indices, pos, attrib, weights, budget, lock).reshape(-1, 3)
            area = np.cross(pos[tris[:, 1]] - pos[tris[:, 0]], pos[tris[:, 2]] - pos[tris[:, 0]])
            tris = tris[np.linalg.norm(area, axis=1) > 1e-10]
            # A collapsed bevel can leave two opposite triangles with different
            # UV indices but the same three positions. The surface materials are
            # two-sided. Keep the side closest to the authored corner normals,
            # so paired faces never cancel their tangents at the seam.
            key = np.sort(geometric_vertex[tris], axis=1)
            _, groups, counts = np.unique(key, axis=0, return_inverse=True, return_counts=True)
            groups = groups.ravel()
            duplicate = counts[groups] > 1
            if not duplicate.any():
                return tris
            candidates = tris[duplicate]
            ab = pos[candidates[:, 1]] - pos[candidates[:, 0]]
            ac = pos[candidates[:, 2]] - pos[candidates[:, 0]]
            alignment = np.sum(np.cross(ab, ac) * attrib[candidates, :3].sum(axis=1), axis=1)
            order = np.argsort(-alignment, kind="stable")
            _, first = np.unique(groups[duplicate][order], return_index=True)
            keep = ~duplicate
            keep[np.flatnonzero(duplicate)[order[first]]] = True
            return tris[keep]

        best = fit(target)
        if len(best) < target * 0.88:
            lo, hi = target + 1, len(indices) // 3
            for _ in range(10):
                if hi < lo:
                    break
                step = (lo + hi) // 2
                attempt = fit(step)
                if len(attempt) and (not len(best) or abs(target - len(attempt)) < abs(target - len(best))):
                    best = attempt
                if len(attempt) > target:
                    hi = step - 1
                else:
                    lo = step + 1
        if not len(best):
            return None
        ix, inverse = np.unique(best, return_inverse=True)
        out_uv = self.uv[corners[ix]]
        if self.uv.shape[1] >= 3:
            # UVContact holds per-corner ambient occlusion, not a geometric seam.
            count = np.bincount(indices.ravel())
            ao = np.bincount(indices.ravel(), weights=self.uv[loops, 2, 0])
            out_uv[:, 2, 0] = (ao / count)[ix]
        return pos[ix], vid[ix], inverse.reshape((-1, 3)), out_uv, self.normal[corners[ix]]

    def ribbons(self, part, key, slot):
        count, segments, width = RIBBONS[part, key]
        faces = np.flatnonzero(self.groups == slot)
        if not np.all(self.size[faces] == 4):
            raise RuntimeError(f"{part} {key}: expected original hair quads")
        loops = self.start[faces, None] + np.arange(4)
        quad = self.vertex[loops]
        # Each original ribbon is a strip, with two new control points per step.
        links = np.all(quad[:-1, [3, 2]] == quad[1:, :2], axis=1)
        start = np.r_[0, np.flatnonzero(~links) + 1]
        length = np.diff(np.r_[start, len(faces)])
        if length.min() < segments or len(start) < count:
            raise ValueError((part, key, len(start), length.min(), length.max()))

        def pair(rows, steps):
            ix = start[rows] + np.maximum(steps - 1, 0)
            return np.where((steps == 0)[:, None], loops[ix, :2], loops[ix][:, [3, 2]])

        all_rows = np.arange(len(start))
        mid = pair(all_rows, length // 2)
        left, right = self.positions[self.vertex[mid]].transpose(1, 0, 2)
        thickness = np.linalg.norm(right - left, axis=1)
        root = self.positions[self.vertex[loops[start, :2]]].mean(axis=1)
        tip = self.positions[self.vertex[loops[start + length - 1, 2:]]].mean(axis=1)
        guide = np.column_stack((root, (left + right) * 0.75, tip * 0.82))
        chosen = spread_guides(guide, thickness, count)
        t = np.linspace(0, 1, segments + 1)
        row = np.repeat(chosen, len(t))
        step = np.rint(length[chosen, None] * t).astype(int).reshape(-1)
        ends = pair(row, step)
        controls = self.vertex[ends]
        centre = self.positions[controls].mean(axis=1)
        # Use the transported tangent frame just inside the thin ends. With fewer
        # cards the atlas should still cover the roots and feather at the silhouette.
        sample_t = np.clip(t, 0.22 if segments == 1 else 0.10, 0.76 if segments == 1 else 0.9)
        axes = pair(row, np.rint(length[chosen, None] * sample_t).astype(int).reshape(-1))
        offset = self.positions[self.vertex[axes][:, 1]] - self.positions[self.vertex[axes][:, 0]]
        half = offset * (0.5 * width)
        pos = np.stack((centre - half, centre + half), axis=1).reshape(-1, 3)
        first = np.flatnonzero(np.tile(np.arange(len(t)), len(chosen)) != segments) * 2
        tris = (first[:, None] + np.array([0, 1, 3, 0, 3, 2])).reshape(-1, 3)
        return pos, controls.ravel(), tris, self.uv[ends.ravel()], self.normal[ends.ravel()]


def spread_guides(guide, thickness, count):
    """Weighted farthest sampling covers the scalp, ends and flyaways without random holes."""
    gain = np.clip(thickness / np.percentile(thickness, 60), 0.12, 1.65) ** 0.84
    # Keep consistent coverage of dense patches instead of retaining only outliers.
    table = np.ascontiguousarray(guide.T)
    nearest = np.full(len(guide), np.inf, np.float32)
    chosen = np.empty(count, np.int32)
    i = int(np.argmax(gain * np.linalg.norm(guide - guide.mean(axis=0), axis=1)))
    for index in range(count):
        chosen[index] = i
        dist = np.square(table - table[:, i : i + 1]).sum(axis=0)
        np.minimum(nearest, dist, out=nearest)
        nearest[i] = -1
        i = int(np.argmax(nearest * gain))
    return chosen


class Optimizer:
    """Minimal C interface to the pinned meshoptimizer 0.22 simplifier."""

    def __init__(self):
        path = Path(__file__).resolve().parents[1] / "scratch/simplify/board_opt.dll"
        if not path.is_file():
            raise FileNotFoundError("Run prepare_board_opt.py before the Blender board export")
        self.dll = ct.CDLL(str(path))
        self.reduce = self.dll.meshopt_simplifyWithAttributes
        ptr, size = ct.c_void_p, ct.c_size_t
        self.reduce.restype = size
        self.reduce.argtypes = [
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

    def __call__(self, indices, pos, attr, weights, target_tris, lock):
        indices = np.ascontiguousarray(indices.ravel(), np.uint32)
        if len(indices) <= 3 * target_tris:
            return indices
        pos = np.ascontiguousarray(pos, np.float32)
        attr = np.ascontiguousarray(attr, np.float32)
        if not (
            np.isfinite(attr).all()
            and np.isfinite(pos).all()
            and indices.max() < len(pos)
            and pos.shape == (len(lock), 3)
            and attr.shape == (len(pos), len(weights))
            and lock.dtype == np.uint8
            and weights.dtype == np.float32
            and len(weights) <= 16
        ):
            raise ValueError("Malformed mesh data")
        dest = np.empty_like(indices)
        error = ct.c_float()
        n = self.reduce(
            dest.ctypes.data,
            indices.ctypes.data,
            indices.size,
            pos.ctypes.data,
            len(pos),
            pos.strides[0],
            attr.ctypes.data,
            attr.strides[0],
            weights.ctypes.data,
            len(weights),
            lock.ctypes.data,
            3 * target_tris,
            0.25,
            0,
            ct.byref(error),
        )
        if n > len(indices) or n % 3 or (n and dest[:n].max() >= len(pos)):
            raise ValueError("Malformed output")
        return dest[:n]
