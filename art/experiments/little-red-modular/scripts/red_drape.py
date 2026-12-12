"""Detect intrapanel crossings and collect strict height bounds for contact poses."""

import numpy as np
from mathutils.bvhtree import BVHTree


def islands(triangles):
    """Group triangles by shared vertices without relying on Blender's selection."""
    points = np.arange(triangles.max() + 1)
    while True:
        labels = points[triangles]
        lowest = labels.min(axis=1)
        if np.all(labels == lowest[:, None]):
            break
        np.minimum.at(points, labels.ravel(), np.repeat(lowest, 3))
        points = points[points]
    counts = np.bincount(lowest)
    for row in np.flatnonzero(counts):
        yield triangles[lowest == row]


class DrapeAudit:
    def __init__(self, faces, slots):
        self.panels = {}
        self.front = np.asarray(faces["Axe"])
        self.windows = {}
        self.seen = 0
        self.hits = {}
        self.tip_drop = []
        for name in ("Cape", "Hood", "Blouse", "Bodice", "Apron", "Skirt", "Boots", "Basket"):
            for chapter, group in enumerate(islands(np.asarray(faces[name]))):
                # Separate sewn joints and very small decorative parts. A crease
                # inside one continuous cut panel is independent of those joints.
                if len(group) < 500:
                    continue
                idx, local = np.unique(group.ravel(), return_inverse=True)
                local = local.reshape(-1, 3)
                self.panels[f"{name}.{chapter}"] = (name, idx, local, local.tolist())
        # The rest topology has two open lengths of ribbon, a knot, a keeper
        # and two loops. A tube has two centre points appended after the rings.
        tie = np.asarray(faces["Apron"])[slots["Apron"] == "Ribbon"]
        parts = [np.unique(row) for row in islands(tie)]
        self.knot = min(parts, key=len)
        self.ends = [x[-1] for x in parts if len(x) == 282]
        if len(self.ends) != 2 or len(self.knot) != 86 or len(self.panels) < 35:
            raise ValueError("Incomplete cloth topology")

    def band_radii(self, p, key):
        # The projections of the outermost prop can coincide while the two
        # surfaces are at very different heights. Bound the radial distance
        # of a triangle by its most distant vertex in EVERY 1 cm slab it spans.
        r = np.linalg.norm(p[:, :2], axis=1) * 100
        z = np.floor(p[:, 2] * 100).astype(np.int32)
        lo, hi = z[self.front].min(axis=1), z[self.front].max(axis=1)
        bins = self.windows.setdefault(key, np.zeros(275))
        if lo.min() < 0 or hi.max() >= len(bins):
            raise ValueError("Incomplete vertical range")
        far = r[self.front].max(axis=1)
        for step in range((hi - lo).max() + 1):
            include = lo + step <= hi
            np.maximum.at(bins, lo[include] + step, far[include])

    def sample(self, posed, key, frame):
        if key in ("LungeAttack", "DeathSettle", "HitReact", "DefenseBlock"):
            self.band_radii(posed["Axe"], key)
        if key == "LungeAttack" and frame == 7:
            pos = posed["Apron"]
            self.tip_drop = np.round((pos[self.knot, 2].mean() - pos[self.ends, 2]) * 1000, 3).tolist()
        for label, (name, points, faces, indices) in self.panels.items():
            tree = BVHTree.FromPolygons(posed[name][points].tolist(), indices, all_triangles=True)
            overlap = tree.overlap(tree)
            if not overlap:
                continue
            a, b = np.asarray(overlap).T
            # Adjacent triangles share their own border in every valid mesh.
            count = int(((a < b) & ~(faces[a, :, None] == faces[b, None, :]).any(axis=(1, 2))).sum())
            if count > self.hits.get(label, {}).get("count", 0):
                self.hits[label] = dict(clip=key, frame=frame, count=count)
        self.seen += 1

    def report(self):
        if not self.tip_drop or len(self.windows) != 4:
            raise ValueError("Incomplete contact samples")
        return dict(
            scope="Single connected panels with 500 or more triangles, excluding incident faces.",
            panel_triangles={k: len(p[2]) for k, p in self.panels.items()},
            sample_count=self.seen,
            panel_checks=len(self.panels) * self.seen,
            self_intersections=self.hits,
            tip_drop_mm=self.tip_drop,
            prop_envelope_cm={
                k: {str(i): round(float(v), 5) for i, v in enumerate(row) if v > 0}
                for k, row in self.windows.items()
            },
        )
