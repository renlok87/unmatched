"""Portrait, neck correspondence and high-resolution surface relief, in metres."""

import bmesh
import bpy
import numpy as np
from scipy.optimize import linear_sum_assignment
from scipy.spatial.distance import cdist


def weld(obj):
    """Join only the 92 homologous pairs. A distance merge would close eyelids or mouth loops."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    try:
        bands = [
            [
                v
                for v in bm.verts
                if v.is_boundary
                and {f.material_index for f in v.link_faces} == {slot}
                and 1.29 < v.co.z < 1.40
            ]
            for slot in (0, 1)
        ]
        if list(map(len, bands)) != [92, 92]:
            raise ValueError(f"Unexpected collar {list(map(len, bands))}")
        h, b = bands
        cost = cdist(np.array([v.co[:] for v in h]), np.array([v.co[:] for v in b]))
        ii, jj = linear_sum_assignment(cost)
        worst = float(cost[ii, jj].max())
        if worst > 0.005:
            raise ValueError(f"Collar mismatch {worst} m")
        bmesh.ops.weld_verts(bm, targetmap={b[j]: h[i] for i, j in zip(ii, jj)})
        edges = [
            e
            for e in bm.edges
            if len(e.link_faces) == 2 and {f.material_index for f in e.link_faces} == {0, 1}
        ]
        seam = {v for e in edges for v in e.verts}
        if len(seam) != 92 or len(edges) != 92 or any(not v.is_manifold for v in seam):
            raise ValueError("Non-manifold collar")
        ring = list(seam | {e.other_vert(v) for v in seam for e in v.link_edges})
        for _ in range(3):
            bmesh.ops.smooth_vert(
                bm, verts=ring, factor=0.34, use_axis_x=True, use_axis_y=True, use_axis_z=True
            )
        for f in bm.faces:
            f.smooth = True
        bm.normal_update()
        bm.to_mesh(obj.data)
        obj["seam_pairs"] = len(seam)
        obj["max_input_gap_mm"] = worst * 1000
        print("Collar", obj.name, len(edges), "manifold edges. Input error (mm)", worst * 1000, flush=True)
    finally:
        bm.free()


def fit_orbits(obj, lm):
    """Move the lid loops, globe, tear line, shell and lashes through one smooth field.

    Apply to the imported eye UVs after reprojection to preserve limbal registration.
    The globes and margins move together, including the unlit rear lid surfaces.
    """
    points = np.empty(len(obj.data.vertices) * 3, np.float32)
    obj.data.vertices.foreach_get("co", points)
    xyz = points.reshape(-1, 3)
    for name in ("eye_r", "eye_l"):
        center = np.array(lm[name], np.float32)
        dx, dy, dz = (xyz - center).T
        sgn = np.sign(center[0])
        d = np.sqrt((dx / 0.0174) ** 2 + (dz / 0.009) ** 2 + (dy / 0.027) ** 2)
        blend = np.clip((1.94 - d) / 1.02, 0, 1)
        w = blend * blend * (3.0 - 2.0 * blend)
        # Maintain round globes. Slight extra opening and an upward outward cant
        # are concentrated at the lid margins, away from the centre of the eye.
        xyz[:, 0] += w * (0.238 * dx + sgn * 0.00155)
        xyz[:, 1] += w * (0.046 * dy - 0.00042)
        xyz[:, 2] += w * (0.242 * dz + 0.00094 + sgn * dx * 0.053)
    obj.data.vertices.foreach_set("co", points)
    obj.data.update()


def portrait(obj, lm, high, joints=None):
    """A tapered chin, clean malar planes and compressed lip contact in the MH topology."""
    eye = np.array(lm["eye_mid"])
    co = np.empty((len(obj.data.vertices), 3), np.float32)
    obj.data.vertices.foreach_get("co", co.ravel())
    use = (co[:, 2] >= eye[2] - 0.14) & (co[:, 1] < eye[1] + 0.068)
    out = co[use].astype(np.float64)
    x, y, z = (out - eye).T
    a = np.abs(x)

    def mound(u, h, w, r):
        return np.exp(-(((a - u) / w) ** 2) - ((z - h) / r) ** 2)

    front = np.clip((0.067 - y) / 0.046, 0, 1)
    free = front * (1 - np.clip(mound(0.030, 0, 0.023, 0.009) * 1.92, 0, 1))
    brow = mound(0.018, 0.019, 0.018, 0.009)
    cheek = mound(0.045, -0.027, 0.021, 0.018)
    nose = mound(0.013, -0.032, 0.008, 0.013)
    jaw = mound(0.043, -0.078, 0.026, 0.030)
    chin = mound(0, -0.103, 0.025, 0.016)
    lip = mound(0, -0.068, 0.019, 0.009)
    # Use the actual contact line at 68 mm below the original eye plane.
    side = np.tanh(x / 0.014)
    jawline = mound(0.053, -0.075, 0.036, 0.037)
    upper_cheek = mound(0.051, -0.019, 0.019, 0.015)
    buccal = mound(0.042, -0.051, 0.019, 0.022)
    at_mouth = np.exp(-((a / 0.026) ** 4 + ((z + 0.068) / 0.019) ** 2))
    corner = mound(0.019, -0.068, 0.007, 0.007)
    # Converging the lips in the vertical plane keeps the original inner loop.
    out[:, 2] += free * (
        0.0041 * at_mouth
        - 0.00208 * np.tanh((z + 0.068) / 0.0033) * at_mouth
        + 0.0050 * mound(0.016, -0.099, 0.045, 0.020)
        + 0.0017 * mound(0.004, -0.039, 0.022, 0.022)
        - 0.00032 * corner
    )
    out[:, 0] += (
        side
        * free
        * (
            -0.0066 * jawline
            - 0.0020 * mound(0.028, -0.091, 0.032, 0.021)
            - 0.0017 * mound(0.063, -0.028, 0.013, 0.06)
            + 0.0051 * at_mouth
            + 0.00135 * corner
            - 0.0016 * mound(0.014, -0.029, 0.013, 0.027)
        )
    )
    out[:, 1] += free * (
        -0.00072 * buccal
        - 0.00045 * upper_cheek
        - 0.00055 * mound(0, -0.072, 0.015, 0.006)
        - 0.0004 * mound(0.006, -0.093, 0.017, 0.014)
        + 0.0039 * mound(0.003, -0.035, 0.013, 0.015)
    )
    out[:, 2] += free * (
        0.00065 * mound(0.006, -0.062, 0.009, 0.005) - 0.00064 * mound(0.004, -0.074, 0.013, 0.004)
    )
    out[:, 0] += (
        np.tanh(x / 0.012)
        * free
        * (0.00040 * cheek - 0.00495 * jaw + 0.0012 * lip - 0.0021 * nose - 0.00065 * brow)
    )
    out[:, 1] -= free * (
        0.00105 * cheek
        + 0.0016 * brow
        + 0.00074 * lip
        + 0.0013 * chin
        + 0.00095 * mound(0.003, -0.023, 0.010, 0.020)
    )
    out[:, 2] += free * (
        0.00052 * cheek
        - 0.0024 * brow
        + 0.00095 * mound(0.048, 0.019, 0.015, 0.008)
        + 0.0032 * chin
        - 0.0006 * mound(0.019, -0.068, 0.007, 0.004)
    )
    co[use] = out
    # Fit the colour front by the inter-pupillary distance. Its neutral mouth
    # measures 0.77 IPD across, and the eye line to chin about 1.59 IPD.
    # Work on the entire mandibular arch rather than pushing the anterior points
    # into the rear half of the jaw. The field vanishes above the collar.
    x, y, z = (co - eye).T
    a = np.abs(x)
    window = np.clip((0.146 - y) / 0.074, 0, 1) * np.clip((z + 0.192) / 0.050, 0, 1)
    window = window**2 * (3 - 2 * window)
    mandible = np.exp(-(((z + 0.077) / 0.042) ** 2))
    throat = np.exp(-(((z + 0.132) / 0.040) ** 2))
    midface = np.exp(-(((z + 0.021) / 0.037) ** 2))
    lower = window * np.clip((a - 0.004) / 0.041, 0, 1)
    co[:, 0] -= x * (0.117 * mandible + 0.146 * throat + 0.022 * midface) * lower
    co[:, 2] += (
        window
        * np.exp(-(((z + 0.102) / 0.024) ** 2))
        * (0.0082 + 0.0029 * np.exp(-(((a - 0.030) / 0.022) ** 2)))
    )
    co[:, 1] -= window * 0.00165 * np.exp(-(((z + 0.047) / 0.027) ** 2) - ((a - 0.029) / 0.016) ** 2)
    labial = np.exp(-((a / 0.032) ** 4) - ((z + 0.064) / 0.017) ** 2) * np.clip((0.004 - y) / 0.019, 0, 1)
    co[:, 0] += 0.223 * x * labial
    co[:, 1] += labial * (0.0019 - 0.0002 * np.exp(-(((a - 0.014) / 0.008) ** 2)))
    co[:, 2] += labial * (
        0.00054 * np.exp(-(((a - 0.005) / 0.004) ** 2) - ((z + 0.059) / 0.0039) ** 2)
        - 0.00030 * np.exp(-(((a - 0.005) / 0.010) ** 2) - ((z + 0.071) / 0.004) ** 2)
    )
    # Soften the bridge, slightly reduce the projection of the tip and deepen
    # the two alar notches. Keep the MH nostril loops intact.
    tip = np.exp(-(((z + 0.037) / 0.015) ** 2) - (a / 0.014) ** 2) * np.clip((-y - 0.004) / 0.024, 0, 1)
    # Keep a small rounded chin pad below the labiomental crease. The falloff
    # reaches the mandibular corners while preserving the MetaHuman neck loops.
    pad = window * np.exp(-(((z + 0.096) / 0.017) ** 2) - (a / 0.028) ** 4)
    co[:, 2] += 0.00285 * pad
    co[:, 0] += 0.096 * x * pad
    co[:, 1] -= 0.0008 * pad
    cheek_pad = window * np.exp(-(((z + 0.058) / 0.026) ** 2) - ((a - 0.043) / 0.020) ** 2)
    co[:, 0] += 0.024 * x * cheek_pad
    co[:, 1] -= 0.0019 * cheek_pad
    # Taper the lower ramus into the chin pad in three-quarter view.
    angle = window * np.exp(-(((a - 0.046) / 0.024) ** 2) - (((z + 0.076) / 0.021) ** 2))
    co[:, 0] -= 0.031 * x * angle
    co[:, 2] += 0.00175 * angle
    co[:, 1] += 0.00075 * tip
    co[:, 2] -= 0.0014 * tip
    co[:, 2] += (
        np.exp(-(((z + 0.038) / 0.006) ** 2) - ((a - 0.008) / 0.0039) ** 2)
        * 0.0014
        * np.clip(-y / 0.020, 0, 1)
    )
    obj.data.vertices.foreach_set("co", co.ravel())
    fit_orbits(obj, lm)
    if not high:
        return
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    obj.vertex_groups.clear()
    mod = obj.modifiers.new("Relief surface", "SUBSURF")
    mod.levels = 1
    bpy.ops.object.modifier_apply(modifier=mod.name)
    co = np.empty(len(obj.data.vertices) * 3, np.float32)
    no = np.empty_like(co)
    obj.data.vertices.foreach_get("co", co)
    obj.data.vertices.foreach_get("normal", no)
    x, y, z = co.reshape(-1, 3).T
    a = np.abs(x)

    def bell(dx, dz, rx, rz):
        return np.exp(-((dx / rx) ** 2 + (dz / rz) ** 2))

    # Relief follows the deltoid, clavicle, elbow flexors, tibial crest and lateral calf.
    d = 0.0010 * bell(a - 0.184, z - 1.294, 0.043, 0.062)
    d += 0.00065 * bell(a - 0.081, z - 1.337 + 0.17 * a, 0.071, 0.011) * (y < 0)
    d += 0.00085 * bell(a - 0.254, z - 1.205 + 1.16 * (a - 0.254), 0.063, 0.049)
    d += 0.00065 * bell(a - 0.37, z - 1.052 + 1.14 * (a - 0.37), 0.051, 0.042)
    d += 0.00028 * bell(a - 0.411 + 0.034 * np.sin(18 * z), z - 1.015, 0.0032, 0.065)
    d += 0.00080 * bell(a - 0.122, z - 0.328, 0.041, 0.095)
    d += 0.00053 * bell(a - 0.115, z - 0.642, 0.058, 0.119)
    d += 0.00042 * bell(a - 0.043, z - 1.19, 0.020, 0.126) * (y > 0.045)
    d += 0.00014 * bell(a - 0.024, z - eye[2] + 0.057, 0.003, 0.010) * (y < eye[1])
    if joints:
        points = co.reshape(-1, 3)
        normals = no.reshape(-1, 3)
        for side in ("l", "r"):
            wrist = np.array(joints["hand_" + side][0])
            bases = np.array([joints[f + "_01_" + side][0] for f in ("index", "middle", "ring", "pinky")])
            forward = bases.mean(axis=0) - wrist
            forward /= np.linalg.norm(forward)
            lateral = bases[0] - bases[-1]
            lateral -= forward * (forward @ lateral)
            lateral /= np.linalg.norm(lateral)
            dorsal = np.cross(lateral, forward) * (1 if side == "l" else -1)
            keep = np.linalg.norm(points - wrist, axis=1) < 0.192
            pc = points[keep]
            face = np.clip((normals[keep] @ dorsal) + 0.3, 0, 1)
            reach = (pc - wrist) @ forward
            span = (pc - wrist) @ lateral
            displacement = np.zeros(len(pc))
            for base in bases:
                track = ((base - wrist) @ lateral) * np.clip(0.44 + 6.7 * reach, 0.21, 1.0)
                displacement += 0.00205 * face * bell(span - track, reach - 0.022, 0.0047, 0.056)
            for finger in ("index", "middle", "ring", "pinky", "thumb"):
                pts = [np.array(joints[f"{finger}_0{j}_{side}"][0]) for j in (1, 2, 3)]
                for i, centre in enumerate(pts):
                    delta = pc - centre
                    direction = pts[min(i + 1, 2)] - pts[max(0, i - 1)]
                    direction /= np.linalg.norm(direction)
                    axial = delta @ direction
                    radial = np.linalg.norm(delta - axial[:, None] * direction, axis=1)
                    displacement += (
                        (0.00094 if i else 0.00193)
                        * (0.22 + face * 0.78)
                        * bell(radial, axial, 0.015 if i else 0.021, 0.006 if i else 0.010)
                    )
                    displacement -= 0.00072 * bell(
                        radial, axial + 0.00062 * np.sin(510 * span), 0.013, 0.00165
                    )
            d[keep] += displacement
    co.reshape(-1, 3)[:] += no.reshape(-1, 3) * d[:, None]
    obj.data.vertices.foreach_set("co", co)
    obj.data.update()
