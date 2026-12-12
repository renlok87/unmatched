"""Huntsman facial planes and HP-only relief, in the anatomical frame of this export."""

import bmesh
import numpy as np


def sculpt(obj, lm, is_hp):
    mesh = obj.data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    if is_hp:
        bmesh.ops.subdivide_edges(bm, edges=list(bm.edges), cuts=1, use_grid_fill=True, smooth=0.17)
        bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    seam = {v for e in bm.edges if {f.material_index for f in e.link_faces} == {0, 1} for v in e.verts}
    ring = seam | {e.other_vert(v) for v in seam for e in v.link_edges}
    if not seam or any(v.is_boundary for v in seam):
        raise RuntimeError(f"Open collar after welding {obj.name}")
    for _ in range(3):
        bmesh.ops.smooth_vert(bm, verts=list(ring), factor=0.34, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    xyz = np.empty((len(mesh.vertices), 3), np.float32)
    mesh.vertices.foreach_get("co", xyz.ravel())
    normals = np.empty_like(xyz)
    mesh.vertices.foreach_get("normal", normals.ravel())
    # Millimetres relative to the optical centre. Do not move the ocular surfaces.
    X, Y, Z = ((xyz - np.asarray(lm["eye_mid"], np.float32)) * 1000).T
    x = abs(X)
    side = np.tanh(X / 10)
    exp = np.exp

    def spot(cx, cz, w, h):
        return exp(-(((x - cx) / w) ** 2) - ((Z - cz) / h) ** 2)

    front = np.clip((58 - Y) / 46, 0, 1) * np.clip((105 - x) / 22, 0, 1)
    socket = 1 - np.clip(spot(abs(lm["eye_l"][0]) * 1000, 0, 16, 8) * 1.7, 0, 1)
    # Broad square mandible, deep masseter and pronounced planes bounding a hollow cheek.
    dx = (
        6.5 * spot(54, -78, 23, 28)
        + 3.6 * spot(48, -20, 16, 13)
        - 2.6 * spot(46, -43, 15, 16)
        + 2.1 * spot(18, -42, 8, 8)
        + 2.9 * spot(30, -107, 19, 17)
    ) * side
    brow_arc = 6.6 + 10.9 * np.sin(np.clip((x - 9) / 60, 0, 1) * np.pi)
    brow = spot(30, brow_arc, 30, 9.5)
    bridge = spot(0, -24, 10.8, 23)
    tip = spot(0, -40, 14, 11)
    glabella = spot(7, 12, 8, 12)
    hollow = spot(39, -47, 13, 16)
    # Sunken buccal plane, strong oblique cheek, nasal fold and a compressed mouth.
    nasolabial = spot(20 - 0.50 * (Z + 44), -55, 3.0, 17)
    jowl = spot(31, -76, 10, 18)
    dy = (
        -9.3 * brow
        - 6.6 * glabella
        + 5.1 * hollow
        - 5.1 * spot(45, -18, 18, 12)
        + 1.75 * nasolabial
        - 2.8 * jowl
        + 1.96 * spot(51, -29, 17, 4.0)
        - 1.6 * spot(32, -7.1, 17.0, 3.0)
        - 0.95 * spot(26, -14.0, 12.0, 4.0)
        + 2.6 * spot(12, -81, 26, 9)
        - 5.6 * bridge
        - 5.9 * tip
        - 4.6 * spot(0, -107, 31, 16)
        + 2.1 * spot(0, -73, 34, 15)
        + 2.0 * spot(0, 64, 52, 35)
        + 1.2 * spot(27, -10, 15, 3)
    )
    dz = (
        -4.5 * glabella
        - (1.60 + 0.64 * side) * brow
        - 3.0 * tip
        - 4.1 * spot(24, -76, 12, 10)
        - (Z + 77) * 0.19 * spot(0, -77, 32, 14)
        + 0.82 * spot(45, -17, 17, 6)
    )
    # Bring the upper and lower lid margins together progressively, keeping
    # the canthi fixed and the margin outside the cornea. The two sides differ.
    upper = spot(33, 4.85, 13.3, 4.22) * np.clip(Z / 3.0, 0, 1)
    lower = spot(37, -4.45, 12.9, 3.68) * np.clip(-Z / 3.0, 0, 1)
    hood = (2.53 + 0.21 * side) * upper - 0.91 * lower
    xyz += (
        np.stack((dx, dy, dz), axis=1) * socket[:, None]
        - np.stack((0 * X, 1.14 * upper + 0.43 * lower, hood), axis=1)
    ) * (0.001 * front[:, None])
    if is_hp:
        groove = spot(3.4 + Z * 0.11, 17, 1.65, 11)
        for z in (29, 39, 48):
            groove += 0.52 * spot(16, z + 2 * np.sin(X * 0.09 + z * 0.05), 25, 1.08)
        for i in range(3):
            groove += 0.48 * spot(53, -2.0 - (x - 47) * (0.20 * i - 0.09) - i * 2.2, 7, 1.0)
        groove += 1.58 * spot(20 - 0.39 * (Z + 43), -59, 2.7, 17)
        xyz[:, 1] += 0.001 * groove * front
        # Local muscle beds and fine superficial vessels, driven by the measured skeleton.
        ax = abs(xyz[:, 0])
        y, z = xyz[:, 1], xyz[:, 2]
        sh, el, wr, hip, knee = (np.array(lm[k]) for k in ("shoulder_l", "elbow_l", "wrist_l", "pelvis", "knee_l"))
        torso = np.clip((z - hip[2]) / (sh[2] - hip[2]), 0, 1)
        chest = np.exp(-(((ax - 0.099) / 0.083) ** 2) - ((torso - 0.81) / 0.13) ** 2)
        relief = (0.0025 * chest - 0.0016 * np.exp(-((ax / 0.013) ** 2) - ((torso - 0.79) / 0.22) ** 2)) * np.clip(
            -normals[:, 1], 0, 1
        )
        relief += (
            0.0029 * np.exp(-(((ax - 0.078) / 0.045) ** 2) - ((torso - 0.84) / 0.129) ** 2)
            - 0.0017 * np.exp(-((ax / 0.019) ** 2) - ((torso - 0.54) / 0.35) ** 2)
        ) * np.clip(normals[:, 1], 0, 1)
        relief *= np.clip((sh[2] - z) / 0.055, 0, 1) * np.clip((z - hip[2]) / 0.07, 0, 1)
        # Deltoid, brachioradialis, extensor carpi, vastus and gastrocnemius.
        for a, b, r, gain in (
            (sh, el, 0.067, 0.0025),
            (el, wr, 0.049, 0.0022),
            (np.array(lm["hip_l"]), knee, 0.089, 0.0026),
            (knee, np.array(lm["ankle_l"]), 0.061, 0.0024),
        ):
            axis = b - a
            d = np.column_stack((ax, y, z)) - a
            t = d @ axis / (axis @ axis)
            radial = d - t[:, None] * axis
            radius = np.linalg.norm(radial, axis=1)
            angle = np.arctan2(radial[:, 1], radial[:, 0] + 0.44 * radial[:, 2])
            bed = (
                np.exp(-(((t - 0.38) / 0.34) ** 2) - ((radius - r) / (0.65 * r)) ** 2)
                * np.clip(t * 9, 0, 1)
                * np.clip((1 - t) * 9, 0, 1)
            )
            vessel = np.exp(-(((np.sin(angle * 2 + 0.48 * t + 0.06 * np.sin(15 * t))) / 0.142) ** 2))
            relief += bed * (gain * np.cos(angle * 3 - t * 1.2) + 0.00065 * vessel)
        xyz += normals * relief[:, None]
    mesh.vertices.foreach_set("co", np.ascontiguousarray(xyz, dtype=np.float32).ravel())
    mesh.update()
