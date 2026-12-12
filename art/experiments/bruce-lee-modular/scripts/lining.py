"""Fit a finite-thickness lining in the deformed garment, keeping its fitted inner surface."""

import bmesh
import numpy as np

from needlework import rest, pose
from studio import weights, coords, set_coords, bind, check

# Local seam supports. Each entry gives the joint, influence, centre in metres
# relative to the soles in the rest pose, and falloff radius.
STAND = ("neck_01", 0.057, (0.036, -0.059, 1.453), 0.034)
SUPPORTS = {
    "MandarinShirt": (
        ("pelvis", 0.22, (-0.168, -0.098, 0.944), 0.064),
        ("pelvis", 0.138, (0.155, -0.100, 0.940), 0.062),
        ("lowerarm_r", 0.089, (-0.389, -0.057, 1.155), 0.048),
        STAND,
        # Continue the neck motion over the raised edge of the short stand.
        # Without this support the inner leaf reverses where the chin tucks.
        ("neck_01", 0.22, (0.047, -0.067, 1.430), 0.035),
    ),
    "Tracksuit": (
        ("lowerarm_r", 0.105, (-0.395, -0.045, 1.160), 0.048),
        ("upperarm_r", 0.17, (-0.186, -0.053, 1.258), 0.040),
        STAND,
    ),
    "KungFuPants": (("thigh_l", 0.08, (0.043, -0.125, 0.744), 0.032),),
}

# Both ends of the range and the most compressed folds. The full audit
# independently sweeps EVERY frame and half frame after FBX triangulation.
WINDOWS = {
    "Idle": [15],
    "LungeAttack": [4, 5.5, 6, 6.5, 7, 7.5, 8, 9],
    "WalkCycle": [6, 18, 21],
    "DeathSettle": [14, 15, 16, 17, 19, 20, 21.5, 22, 23, 24, 25, 26, 27, 28, 29, 30],
    "Victory": [17, 19, 24, 26, 27.5, 31.5, 35, 36, 37, 38, 40],
    "HitReact": [3, 4],
    "DefenseBlock": [7, 9, 11, 12],
}


def unit(v):
    return v / np.maximum(1e-10, np.linalg.norm(v, axis=-1, keepdims=True))


def pair_diagonals(obj, n):
    """Fix both quad diagonals together before FBX. Preserve loop attributes and winding."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.index_update()
    # Blender copies face attributes onto both children of a triangulated
    # quad. Pair them by parent face rather than by potentially shared edges.
    layer = bm.faces.layers.int.new("BruceLeeFold")
    inner = [f for f in bm.faces if all(n <= v.index < 2 * n for v in f.verts)]
    mates = {}
    for index, face in enumerate(inner, 1):
        face[layer] = index
        if len(face.verts) == 4:
            mates[frozenset(v.index - n for v in face.verts)] = index
    bmesh.ops.triangulate(bm, faces=inner)
    common = {}
    for face in bm.faces:
        key = face[layer]
        if key:
            ids = {v.index - n for v in face.verts}
            common[key] = common.get(key, ids) & ids
    bm.faces.layers.int.remove(layer)
    outer = [f for f in bm.faces if len(f.verts) == 4 and all(v.index < n for v in f.verts)]
    triangles = np.asarray(
        [
            [v.index - n for v in reversed(list(f.verts))]
            for f in bm.faces
            if all(n <= v.index < 2 * n for v in f.verts)
        ],
        np.int32,
    )
    # A small belt loop can span both potential diagonals on neighbouring
    # faces. The common vertices on the matched pair specify only one.
    for face in outer:
        diagonal = common[mates[frozenset(v.index for v in face.verts)]]
        check(len(diagonal) == 2, f"Ambiguous diagonal on {obj.name}: {diagonal}")
        a, b = [v for v in face.verts if v.index in diagonal]
        bmesh.utils.face_split(face, a, b)
    bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    return triangles


def projections(points, groups, poses, triangles, delta):
    """Turn posed triangle normals back into the rest-space constraints on an offset."""

    def deform(p, w, L):
        skin = (w @ L.reshape(len(L), 12)).reshape(len(p), 3, 4)
        return np.einsum("nij,nj->ni", skin[:, :, :3], p) + skin[:, :, 3], skin[:, :, :3]

    def normals(q, t):
        a, b, c = q[t].transpose(1, 0, 2)
        return unit(np.cross(b - a, c - a))

    # Filter out all well-separated regions, including the visible seam
    # allowance. Keep the outer weave unchanged there.
    closest = np.ones(len(points))
    for xform in poses:
        q, R = deform(points, groups, xform)
        normal = normals(q, triangles)
        offset = np.einsum("nij,nj->ni", R, delta)
        dot = np.einsum("fi,fji->fj", normal, offset[triangles])
        np.minimum.at(closest, triangles.ravel(), dot.ravel())
    selected = closest < 0.13
    indices = np.flatnonzero(selected)
    if not len(indices):
        return indices, delta[indices]

    # Each corner contributes one plane per sampled pose. Group the planes by
    # vertex and project the direction onto their common outward hemisphere.
    fi, corner = np.where(selected[triangles])
    vi = triangles[fi, corner]
    order = np.argsort(vi)
    vi, fi = vi[order], fi[order]
    row = np.searchsorted(indices, vi)
    degree = np.bincount(row)
    col = np.arange(len(row)) - np.repeat(np.cumsum(degree) - degree, degree)
    affected = triangles[fi]
    local = np.unique(affected)
    faces = np.searchsorted(local, affected)
    vertices = np.searchsorted(local, vi)
    constraints = np.zeros((len(indices), max(degree), len(poses), 3))
    for j, xform in enumerate(poses):
        q, R = deform(points[local], groups[local], xform)
        constraints[row, col, j] = unit(np.einsum("nji,nj->ni", R[vertices], normals(q, faces)))
    planes = constraints.reshape(len(indices), -1, 3)
    unused = np.linalg.norm(planes, axis=2) < 0.5
    result = delta[indices].copy()
    best = result.copy()
    score = np.full(len(indices), -2.0)
    ix = np.arange(len(indices))
    for _ in range(65):
        d = np.einsum("nkj,nj->nk", planes, result)
        d[unused] = 5.0
        which = np.argmin(d, 1)
        val = d[ix, which]
        improved = val > score
        best[improved] = result[improved]
        score[improved] = val[improved]
        if np.all(val > 0.14925):
            break
        result = unit(result + np.maximum(0, (0.15 - val) * 1.05)[:, None] * planes[ix, which])
    return indices, best


def fit(arm, parts, report):
    rest(arm)
    bones = [b.name for b in arm.pose.bones]

    def matrices():
        return np.array([np.asarray(b.matrix @ b.bone.matrix_local.inverted())[:3] for b in arm.pose.bones])

    transforms = [matrices()]
    for clip, times in WINDOWS.items():
        for time in times:
            pose(arm, clip, time)
            transforms.append(matrices())
    rest(arm)
    for label, adjustments in SUPPORTS.items():
        obj = parts[label]
        state = report["clearance"][label]
        n = state["verified_vertices"]
        tri = pair_diagonals(obj, n)
        points = coords(obj).astype(np.float64)
        if label == "KungFuPants":
            # A small dart releases the inseam as the hips flex.
            u = points - (-0.013, -0.064, 0.731)
            points[:, 0] += 0.002 * np.exp(-np.sum(u * u, axis=1) / 0.014**2)
            set_coords(obj, points)
        rows = weights(obj)
        for bone, fraction, centre, radius in adjustments:
            offset = points - centre
            mix = fraction * np.exp(-np.sum(offset * offset, axis=1) / radius**2)
            for i in np.flatnonzero(mix > 1e-6):
                row = {k: w * (1 - mix[i]) for k, w in rows[i].items()}
                row[bone] = row.get(bone, 0.0) + mix[i]
                rows[i] = row
        bind(obj, arm, rows)
        rows = weights(obj)
        inner = points[n : 2 * n]
        groups = np.zeros((n, len(bones)), dtype=np.float64)
        index = {name: i for i, name in enumerate(bones)}
        for i, row in enumerate(rows[n : 2 * n]):
            for k, w in row.items():
                groups[i, index[k]] = w
        used = groups.any(0)
        delta = points[:n] - inner
        ids, dirs = projections(inner, groups[:, used], np.array(transforms)[:, used], tri, unit(delta))
        # Leave the body-facing layer untouched. At a tight fold compress
        # the outer fibres and make both sides follow the same joint blend.
        points[ids] = inner[ids] + 0.62 * dirs * np.linalg.norm(delta[ids], axis=1, keepdims=True)
        if label == "Tracksuit":
            # At full left elbow flexion the fronts of two folds touch. Compress
            # just the knit pile in the crease, keeping the fitted inside fixed.
            shift = inner - (0.3623, -0.0482, 1.1576)
            pinch = 0.37 * np.exp(-np.sum(shift**2, axis=1) / 0.028**2)
            points[:n] += pinch[:, None] * (inner - points[:n])
            state["lining"]["elbow_max_compression_mm"] = round(
                1000 * float(np.max(np.linalg.norm(points[:n] - inner, axis=1) * pinch / (1 - pinch))), 5
            )
        for i in ids:
            rows[i] = rows[i + n]
        set_coords(obj, points)
        bind(obj, arm, rows)
        state["lining"].update(
            fold_vertices=len(ids),
            fit_samples=len(transforms),
            rest_min_mm=round(1000 * float(np.min(np.linalg.norm(points[:n] - inner, axis=1))), 5),
        )
        print("Fitted lining", label, state["lining"], flush=True)
