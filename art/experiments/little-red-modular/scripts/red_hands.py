"""Compare the skinned hands directly to the surfaces mounted in socket space."""

from itertools import combinations
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
from red_design import SPEC

FINGERS = ("index", "middle", "ring", "pinky", "thumb")


def prop_xf(rig, spec):
    f = Vector(spec["world_rest_fwd_b"])
    z = Vector(spec["world_rest_up_b"])
    x = (-f).cross(z).normalized()
    q = Matrix((x, -f, z)).transposed().to_4x4()
    q.translation = Vector(spec["world_rest_pos_m"])
    bone = spec["parent_bone"]
    return rig.pose.bones[bone].matrix @ rig.data.bones[bone].matrix_local.inverted() @ q


class GripAudit:
    """Cache topology and prop BVHs once, then update the evaluated vertex positions per frame."""

    def __init__(self, body, static, sockets):
        self.groups = {}
        names = [g.name for g in body.vertex_groups]
        assigned = np.array(
            [names[max(v.groups, key=lambda g: g.weight).group] for v in body.data.vertices]
        )
        tris = np.array([p.vertices[:] for p in body.data.loop_triangles], np.int32)
        for key in ("Axe", "Basket"):
            s = sockets[SPEC["sockets"][key]["socket"]]
            suffix = "_" + s["parent_bone"][-1]
            hand = np.flatnonzero(
                np.isin(
                    assigned,
                    [s["parent_bone"]] + [f"{n}_0{i}{suffix}" for n in FINGERS for i in range(1, 4)],
                )
            )
            labels = np.array([name.split("_")[0] for name in assigned[hand]])
            local = np.full(len(assigned), -1, np.int32)
            local[hand] = np.arange(len(hand))
            local = local[tris]
            local = local[(local >= 0).all(axis=1)]
            finger_verts = {n: np.flatnonzero(labels == n) for n in FINGERS}
            faces = {n: local[(labels[local] == n).all(axis=1)].tolist() for n in FINGERS}
            prop = static[key].data
            tree = BVHTree.FromPolygons(
                [v.co for v in prop.vertices],
                [p.vertices[:] for p in prop.loop_triangles],
                all_triangles=True,
            )
            self.groups[key] = (s, hand, finger_verts, local.tolist(), faces, tree)
        self.report = {
            k: {
                "samples": 0,
                "prop_overlap_pairs": 0,
                "interdigital_overlap_pairs": 0,
                "max_contact_gap_mm": {n: 0 for n in FINGERS},
            }
            for k in self.groups
        }

    def sample(self, rig, xyz):
        for key, (s, indices, fingers, faces, subsets, prop) in self.groups.items():
            xf = np.array(prop_xf(rig, s).inverted())
            verts = (xyz[indices] @ xf[:3, :3].T + xf[:3, 3]).tolist()
            holder = BVHTree.FromPolygons(verts, faces, all_triangles=True)
            trees = [BVHTree.FromPolygons(verts, subsets[n], all_triangles=True) for n in FINGERS]
            r = self.report[key]
            r["samples"] += 1
            r["prop_overlap_pairs"] += len(holder.overlap(prop))
            r["interdigital_overlap_pairs"] += sum(len(a.overlap(b)) for a, b in combinations(trees, 2))
            for n, group in fingers.items():
                gap = min(prop.find_nearest(verts[i])[-1] for i in group)
                r["max_contact_gap_mm"][n] = max(r["max_contact_gap_mm"][n], round(gap * 1000, 4))
