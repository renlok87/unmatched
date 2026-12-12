"""Fit an articulated MetaHuman hand to a cylindrical prop in the hand's local frame.
The solve uses linear blend skinning of the actual hand, including the thumb web.
"""

import json
from pathlib import Path
import numpy as np
from scipy.optimize import least_squares
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation

BASE = Path(__file__).resolve().parents[1]
DIGITS = ("index", "middle", "ring", "pinky", "thumb")
RADIUS = 0.0155


def unit(x):
    return x / np.linalg.norm(x)


def hand_frame(bones, side):
    joint = lambda name: np.asarray(bones[name + "_" + side], dtype=float)
    p = np.array([joint(d + "_01") for d in DIGITS[:4]])
    origin = p.mean(axis=0)
    up = unit(p[0] - p[-1])
    axis = joint("middle_02") - joint("middle_01")
    inside = unit(np.cross(axis, up))
    if (side == "r") != (inside[0] > 0):
        inside *= -1.0
    forward = unit(axis - axis.dot(up) * up)
    return origin, np.column_stack((forward, inside, up))


def delta(axis, angle):
    return Rotation.from_rotvec(unit(axis) * np.deg2rad(angle)).as_matrix()


def finger_rotations(bones, side, angles):
    _, matrix = hand_frame(bones, side)
    forward, inside, up = matrix.T
    joints = {}
    for digit, (first, middle, tip, fan) in zip(DIGITS[:4], angles[:16].reshape(4, 4)):
        keys = [f"{digit}_0{i}_{side}" for i in (1, 2, 3)]
        a, b, c = (np.asarray(bones[k]) for k in keys)
        # Rotate around the articulated transverse axis. Adduction is orthogonal to the curl.
        lateral = unit(np.cross(b - a, inside))
        joints[keys[0]] = delta(np.cross(b - a, up), fan) @ delta(lateral, first)
        joints[keys[1]] = delta(lateral, middle)
        joints[keys[2]] = delta(lateral, tip)
    for i, (x, y, z) in enumerate(angles[16:25].reshape(3, 3)):
        joints[f"thumb_0{i + 1}_{side}"] = Rotation.from_rotvec(
            np.deg2rad(matrix @ np.array((x, y, z)))
        ).as_matrix()
    return joints


def fit(bones, pos, weight_names, weight_matrix, verbose=False):
    """Angles in degrees. Residual distance terms in mm for a well-conditioned fit."""
    origin, basis = hand_frame(bones, "r")
    # Restrict the computation to vertices influenced by the wrist and its descendants.
    joint_names = [f"{d}_0{i}_r" for d in DIGITS for i in (1, 2, 3)]
    names = ["hand_r"] + joint_names
    indices = [list(weight_names).index(n) for n in names]
    w = weight_matrix[:, indices]
    keep = w.sum(1) > 0.5
    w = w[keep]
    w[:, 0] += 1.0 - w.sum(1)
    rest = pos[keep]
    joints = {n: np.asarray(bones[n]) for n in names}
    if verbose:
        print(
            "basis",
            basis,
            "local joints",
            {k: np.round((v - origin) @ basis * 1000, 1).tolist() for k, v in joints.items()},
        )
    by_joint = []
    for i, key in enumerate(joint_names):
        rows = np.where(w[:, i + 1] > 0)[0]
        by_joint.append((key, rows, (rest[rows] - joints[key]) * w[rows, i + 1, None], w[rows, i + 1, None]))
    dominant = w.argmax(1)
    parts = [np.where(dominant == i)[0] for i in range(len(names))]

    def deform(angles):
        pose = finger_rotations(bones, "r", angles)
        out = rest * w[:, :1]
        for j, (key, ii, verts, influence) in enumerate(by_joint):
            if j % 3 == 0:
                r = pose[key]
                pivot = joints[key]
            else:
                pivot = pivot + r @ (joints[key] - joints[joint_names[j - 1]])
                r = r @ pose[key]
            out[ii] += verts @ r.T + influence * pivot
        return (out - origin) @ basis * 1000

    base = np.array(
        [
            37.0,
            62.0,
            44.0,
            -6.0,
            48.0,
            54.0,
            48.0,
            -4.0,
            46.0,
            52.0,
            47.0,
            0.0,
            37.0,
            48.0,
            39.0,
            7.0,
            -6.0,
            -9.0,
            29.0,
            4.0,
            45.0,
            -15.0,
            3.0,
            26.0,
            -9.0,
            6.0,
            44.0,
            0.053,
            0.18,
        ]
    )
    scale = np.array(
        [9.0, 14.0, 11.0, 3.0] * 4 + [17.0, 15.0, 18.0, 18.0, 16.0, 14.0, 14.0, 12.0, 12.0, 9.0, 5.0, 0.14, 0.14]
    )
    lo = np.array(
        [25.0, 40.0, 15.0, -12.0] * 4
        + [-85.0, -50.0, -60.0, -62.0, -48.0, -48.0, -42.0, -42.0, -50.0, -15.0, 23.0, -0.22, -0.24]
    )
    hi = np.array(
        [96.0, 111.0, 84.0, 12.0] * 4
        + [68.0, 72.0, 84.0, 62.0, 74.0, 64.0, 45.0, 70.0, 47.0, 22.0, 62.0, 0.25, 0.28]
    )
    target = RADIUS * 1000

    def metric(x):
        pts = deform(x)
        v = unit(np.array([x[-2], x[-1], 1.0]))
        pivot = np.array([x[-4], x[-3], 0])
        rel = pts - pivot
        clearance = np.linalg.norm(rel - np.outer(rel @ v, v), axis=1) - target
        gaps = np.array([clearance[i].min() for i in parts])
        return pts, gaps, clearance

    def residual(x):
        pts, gaps, clearance = metric(x)
        # The palm, four finger pads and the opposed thumb must hold the same centre.
        digi = gaps[1:13].reshape(4, 3)
        thumb = pts[parts[15]].mean(axis=0)
        means = np.array([pts[i].mean(axis=0) for i in parts[1:]])
        # Pad centres track a continuous arc around the same prop. Constrain finger order.
        pads = np.array(
            [
                [13, 14, 35],
                [32, 38, 35],
                [20, 62, 34],
                [15, 10, 12],
                [34, 36, 12],
                [16, 65, 12],
                [14, 10, -11],
                [31, 35, -11],
                [12, 60, -11],
                [10, 10, -32],
                [23, 29, -32],
                [17, 48, -32],
                [-48, 49, 29],
                [-22, 64, 39],
                [1, 69, 23],
            ]
        )
        contact = gaps[[2, 3, 5, 6, 8, 9, 11, 12]]
        return np.r_[
            (x - base) / scale,
            6.0 * np.minimum(gaps - 0.65, 0),
            ((means - pads) / [6.0, 6.0, 3.7]).ravel(),
            1.7 * (gaps[0] - 0.80),
            0.19 * (contact - 0.9),
            1.5 * (digi.min(axis=1) - 0.5),
            0.20 * (gaps[14:] - 0.9),
            (thumb - np.array([-3.0, 70.0, 23.0])) / [3.0, 2.0, 3.0],
        ]

    fit = least_squares(residual, base, bounds=(lo, hi), x_scale=scale, max_nfev=100, ftol=1e-5)
    x = fit.x
    pts, gaps, clearance = metric(x)
    axis = basis @ unit(np.r_[x[-2:], 1.0])
    centre = origin + basis @ np.r_[x[-4:-2], 0.0] * 0.001
    if verbose:
        print("cost", fit.cost, "angles", x.round(2), "gaps", gaps.round(2))
        for k, i in zip(names, parts):
            print(k, pts[i].mean(axis=0).round(1))
        print(
            "thumb vs fingers (mm)",
            cKDTree(pts[(dominant > 0) & (dominant <= 12)]).query(pts[dominant >= 14])[0].min(),
        )
        np.savez(BASE / "scratch/pose_hand.npz", verts=pts, j=dominant, p=x[-4:])
    return dict(
        angles=x[:25].tolist(),
        origin_m=centre.tolist(),
        up=axis.tolist(),
        forward=unit(basis[:, 0] - axis * basis[:, 0].dot(axis)).tolist(),
        radius_m=RADIUS,
        min_clearance_mm=float(clearance.min()),
        contact_gaps_mm={k: round(float(g), 4) for k, g in zip(names, gaps)},
    )


def from_blender(arm, body):
    bones = {b.name: np.array(b.head_local) for b in arm.data.bones}
    verts = [v for v in body.data.vertices if v.co.x < -0.46]
    pos = np.array([list(v.co) for v in verts])
    names = [g.name for g in body.vertex_groups]
    wt = np.zeros((len(verts), len(names)))
    for i, v in enumerate(verts):
        for g in v.groups:
            wt[i, g.group] = g.weight
    return fit(bones, pos, names, wt)


if __name__ == "__main__":
    data = np.load(BASE / "scratch/hand.npz")
    rest = json.loads((BASE / "scratch/rest.json").read_text())
    result = fit({k: np.array(v[0]) for k, v in rest.items()}, data["pos"], data["bones"], data["weights"], True)
    (BASE / "scratch/grip.json").write_text(json.dumps(result, indent=2))
