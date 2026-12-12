"""Dress the plait over the animated collar, keeping its roots attached to the scalp."""

import numpy as np

from red_cloth import positions


def ramp(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def bind_plait(pos):
    """Compress both grooms through the same leather band, without moving the roots."""
    origin = np.array([-0.105, -0.172, 1.311])
    axis = np.array([0.21, 0.26, 1.0])
    axis /= np.linalg.norm(axis)
    q = pos - origin
    axial = q @ axis
    radial = q - axial[:, None] * axis
    radius = np.linalg.norm(radial, axis=1)
    # The 29 mm band has a 3.3 mm round cross-section. Leave room for the
    # 22-sided polygon and interpolate into the curl above and below the band.
    pinch = ramp(0.043, 0.013, np.abs(axial)) * ramp(0.100, 0.062, radius)
    limit = 0.0248
    inner = 0.018
    target = inner + (limit - inner) * np.tanh(np.maximum(0.0, radius - inner) / (limit - inner))
    weight = np.maximum(0.0, radius - target) / np.maximum(1.0e-6, radius)
    pos -= (pinch * weight)[:, None] * radial


def settle(pos, hood):
    x, y, z = pos.T.copy()
    # Both hair modules share a fixed tie over the shoulder. Return the
    # loose end towards the blouse, leaving the band itself undisturbed.
    front = ramp(-0.027, -0.065, y) * ramp(-0.025, -0.052, x)
    loose = ramp(1.293, 1.248, z)
    tail = loose * (0.0105 + 0.017 * ramp(1.231, 1.183, z))
    # Carry the sweep over the upper-most fold of the collar in deep flexion.
    bend = ramp(1.324, 1.380, z) * ramp(1.465, 1.411, z)
    center = np.interp(
        z, [1.330, 1.357, 1.384, 1.400, 1.431, 1.469], [-0.176, -0.186, -0.185, -0.174, -0.143, -0.067]
    )
    if hood:
        depth = 0.0178 + 0.0035 * np.sin((z - 1.324) * 36)
        shaping = 0.36 * np.clip(y - center, -0.023, 0.021)
        lift = ramp(1.324, 1.376, z) * ramp(1.474, 1.414, z) * 0.0061
        tuck = bend * (depth + shaping) + lift
    else:
        tuck = 0.020 * ramp(1.327, 1.388, z) * ramp(1.479, 1.413, z)
    pos[:, 1] += front * (tail + tuck)


def comb(ob, hood):
    pos = positions(ob)
    x, y, z = pos.T.copy()
    # The last part of the braid hangs free in front of the gathers.
    side = ramp(0.017, 0.050, abs(x))
    front = ramp(0.006, -0.054, y) * side
    # Curve out towards the viewer before reaching the edge of the double wool.
    if hood:
        # Sweep the cheek locks back toward the ear to retain the silhouette
        # of the nose, lips and chin in a true side view. Keep rooted cards.
        uv = ob.data.uv_layers.active
        along = np.zeros(len(pos), np.float32)
        loop_ids = np.empty(len(ob.data.loops), np.int32)
        data = np.empty(len(loop_ids) * 2, np.float32)
        ob.data.loops.foreach_get("vertex_index", loop_ids)
        uv.data.foreach_get("uv", data)
        along[loop_ids] = data[1::2]
        temples = ramp(0.047, 0.072, abs(x)) * ramp(0.0, -0.058, y)
        temples *= ramp(1.431, 1.49, z) * ramp(1.602, 1.567, z) * ramp(0.04, 0.30, along)
        pos[:, 1] += np.maximum(0, -0.037 - y) * temples * 0.82
        # Compress only the outside of the forelock where the winter piping
        # passes the brow. Preserve the layer of fine roots on the temples.
        tuck = ramp(0.072, 0.099, abs(x)) * np.exp(-(((z - 1.591) / 0.025) ** 2))
        pos[:, 0] -= 0.007 * tuck * np.sign(x) * ramp(-0.012, -0.062, y)
        t = ramp(1.504, 1.414, z) * ramp(1.275, 1.354, z)
        target = np.interp(
            z,
            [1.295, 1.318, 1.348, 1.385, 1.412, 1.441, 1.47, 1.5],
            [-0.156, -0.159, -0.167, -0.161, -0.143, -0.119, -0.090, -0.072],
        )
        depth = target - 0.22 * np.maximum(0, -y - 0.093) + 0.19 * np.maximum(0, y + 0.1)
        pos[:, 1] += t * front * np.minimum(depth - y, 0)
        forward = ramp(-0.054, -0.100, x) * ramp(0.00, -0.054, y) * np.exp(-(((z - 1.422) / 0.060) ** 2))
        pos[:, 0] += forward * 0.019
        pos[:, 1] -= forward * 0.019
        # Projecting the entire three-strand plait onto the mantle would
        # flatten its cross-section in profile. Restore depth to its outer
        # fibres, leaving the back against the wrap and the tie undisturbed.
        plait = front * ramp(-0.049, -0.075, x) * ramp(1.497, 1.448, z) * ramp(1.285, 1.342, z)
        outer = ramp(-0.002, 0.032, -y - (0.098 + 0.076 * np.sin(1.75 * (1.469 - z) / 0.241)) + 0.014)
        pos[:, 1] -= plait * outer * 0.012
        # The free temple wave is shorter under the hood. Keep its tips up off the clasp.
        pos[:, 2] += ramp(1.50, 1.368, z) * ramp(0.028, 0.066, x) * front * 0.035
    else:
        # Waves on the back clear the neck gather even when the spine folds.
        pos[:, 1] += ramp(0.020, 0.086, y) * (0.033 * np.exp(-(((z - 1.358) / 0.084) ** 2)))
        pos[:, 1] -= 0.028 * ramp(0.027, 0.068, x) * front * ramp(1.443, 1.335, z) * ramp(1.21, 1.285, z)
    pos[:, 1] -= 0.018 * front * ramp(-0.04, -0.064, x) * ramp(1.285, 1.226, z)
    # Guide the loose wave towards the side of the neck. Its lower
    # section needs room over the blouse as the torso folds. The single
    # plait on the other side keeps its original band and weights.
    x, y, z = pos.T.copy()
    lock = ramp(0.026, 0.072, x) * ramp(-0.011, -0.070, y)
    lock *= ramp(1.55, 1.474, z) * ramp(1.26, 1.364, z)
    tip = ramp(1.49, 1.376, z)
    pos[:, 0] -= lock * (0.0075 + 0.012 * tip)
    pos[:, 1] += lock * ((0.0041 if hood else 0.013) + 0.0058 * tip)
    bind_plait(pos)
    settle(pos, hood)
    if hood:
        # Keep the shoulder fold below the hanging lock at the end of
        # the guard, when the head rotates away from the forearm.
        x, y, z = pos.T.copy()
        guide = ramp(-0.034, -0.075, x) * ramp(-0.056, -0.093, y)
        guide *= np.exp(-(((z - 1.447) / 0.048) ** 2))
        pos[:, 0] += guide * 0.003
        pos[:, 1] -= guide * 0.003
    ob.data.vertices.foreach_set("co", np.ascontiguousarray(pos, np.float32).ravel())
    ob.data.update()
