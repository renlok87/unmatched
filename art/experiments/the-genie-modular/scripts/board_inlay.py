"""Follow the winding of each chased line instead of collapsing individual tube faces."""

from collections import Counter
from mathutils.bvhtree import BVHTree
import numpy as np


def unit(a):
    return a / np.maximum(np.linalg.norm(a, axis=1, keepdims=True), 1e-8)


def embroidery(data, part, slot):
    """Flatten the circular section of each wire onto a narrow, skinned ribbon.

    The silk and bronze panels are the underlying support. Transfer the outward
    direction from this surface and keep the measured centre and gauge. Individual
    tiny beads resolve as part of the line at this scale.
    """
    surface = data.vertex[data.triangles[data.material == 0]]
    backing = BVHTree.FromPolygons(data.positions, surface, all_triangles=True)
    quads = np.flatnonzero((data.groups == slot) & (data.size == 4))
    loops = data.start[quads, None] + np.arange(4)
    corners = data.vertex[loops]
    # Each original full circle of quad sides is one interval along the wire.
    # The surface generator emits those circles consecutively, followed by caps.
    split = (
        np.flatnonzero(
            (np.diff(quads) != 1) | (corners[1:, 0] != corners[:-1, 1]) & (corners[1:, 0] != corners[:-1, 2])
        )
        + 1
    )
    pieces = []
    seen = Counter()
    offset = 0
    for group in np.split(loops, split):
        control = data.vertex[group]
        cols = int(control[0, 3] - control[0, 0])
        if cols < 3 or len(group) % cols:
            continue
        rows = len(group) // cols
        closed = control[-1, 2] == control[0, 0]
        seen[cols, rows] += 1
        # Discard point-like beads. The centres and borders remain continuous.
        steps = {
            "Vest": {(8, 96): 21, (6, 28): 7, (6, 26): 5, (7, 48): 14, (6, 25): 8, (7, 28): 10},
            "Cuffs": {(8, 72): 25, (8, 144): 42, (6, 24): 9},
            "Armlets": {(8, 72): 26, (6, 28): 7, (6, 26): 5},
        }[part].get((cols, rows))
        if not steps:
            continue
        ring = group.reshape(rows, cols, 4)
        ids = np.vstack([ring[:, :, 0], ring[-1, :, 3]])
        take = np.rint(np.linspace(0, rows, steps + 1)).astype(int)
        ids = ids[take]
        points = data.positions[data.vertex[ids]]
        centre = points.mean(axis=1)
        half = np.linalg.norm(points[:, 0] - centre, axis=1)[:, None]
        normal = np.array([backing.find_nearest(p)[1] for p in centre])
        if part == "Vest":
            # Soft shoulder turns, including the transition onto the back panel.
            radial = centre.copy()
            radial[:, 0] *= 0.35
            radial[:, 2] = np.maximum(radial[:, 2] - 1.785, 0)
            normal[np.sum(normal * radial, axis=1) < 0] *= -1
        else:
            origin = data.positions[surface].reshape(-1, 3)
            facing = centre - origin[np.sign(origin[:, 0]) == np.sign(centre[0, 0])].mean(axis=0)
            normal[np.sum(normal * facing, axis=1) < 0] *= -1
        normal = unit(normal)
        tangent = np.gradient(centre, axis=0)
        if closed:
            tangent[0] = tangent[-1] = centre[1] - centre[-2]
        axis = unit(np.cross(tangent, normal))
        ridge = centre + normal * (0.0018 + 0.75 * half)
        delta = axis * half * 1.17
        pos = np.stack((ridge - delta, ridge + delta), axis=1).reshape(-1, 3)
        n = unit(np.stack((normal - 0.28 * axis, normal + 0.28 * axis), axis=1).reshape(-1, 3))
        lids = ids[:, [0, cols // 2]].ravel()
        uv = data.uv[lids].copy()
        uv[:, 0, 0] = np.tile([0.0, 1.0], len(ids))
        uv[:, 0, 1] = np.repeat(np.linspace(0, 1, len(ids)), 2)
        tris = (2 * np.arange(steps)[:, None] + np.array([0, 1, 3, 0, 3, 2])).reshape(-1, 3)
        pieces.append((pos, data.vertex[lids], tris + offset, uv, n))
        offset += len(pos)
    print("Wire sections", part, seen, flush=True)
    assert len(pieces) == {"Vest": 100, "Cuffs": 28, "Armlets": 68}[part], (part, len(pieces))
    return tuple(np.concatenate(rows) for rows in zip(*pieces))
