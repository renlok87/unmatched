"""Check the toe plane of interpolated local-space rotations at 24 fps.
The two feet flatten against the deck at key times. Between keys Unreal
interpolates each joint separately, so the contact patch can describe an arc.
"""

from mathutils import Vector
import numpy as np


def support(rest, deltas, shift):
    rotations = {"pelvis": deltas["pelvis"].to_quaternion()}
    for side in ("l", "r"):
        parent = "pelvis"
        for name in ("thigh", "calf", "foot", "ball"):
            k = name + "_" + side
            rotations[k] = (deltas[parent].transposed() @ deltas[k]).to_quaternion()
            parent = k
    return rotations, shift


def drift(rest, first, last, t=0.5):
    left, loc = first
    right, end = last

    def at(k):
        return left[k].slerp(right[k], t)

    pelvis = rest["pelvis"] + loc.lerp(end, t)
    turn = at("pelvis")
    peak = 0.0
    for side in ("l", "r"):
        point, pose, parent = pelvis, turn, "pelvis"
        for name in ("thigh", "calf", "foot", "ball"):
            k = name + "_" + side
            point = point + pose @ (rest[k] - rest[parent])
            pose = pose @ at(k)
            if name in ("foot", "ball"):
                offsets = (
                    ((0.0, 0.08), (0.02, 0.03), (-0.02, 0.03))
                    if name == "ball"
                    else ((0.0, -0.04), (0.04, -0.02), (-0.04, -0.02))
                )
                for x, y in offsets:
                    z = point.z + (pose @ Vector((x, y, -rest[k].z))).z
                    peak = max(peak, abs(z) if name == "ball" else -z)
            parent = k
    return peak * 1000.0


def balance(rest, generate, duration, breaks, minimum=0.62):
    """Preserve the source take's key events and redistribute time only between them."""

    def check(f):
        delta, loc, _ = generate(float(f))
        return support(rest, delta, loc)

    def trace(times):
        keys = [check(f) for f in times]
        return np.array([drift(rest, a, b) for a, b in zip(keys, keys[1:])])

    output = np.arange(duration + 1, dtype=float)
    original = trace(output)
    best = original.copy()
    for a, b in zip(breaks, breaks[1:]):
        times = output[a : b + 1].copy()
        if max(original[a:b]) < 0.22:
            continue
        for i in range(6):
            height = trace(times)
            if height.max() < best[a:b].max():
                best[a:b] = height
                output[a : b + 1] = times
            # The chord error of a rotating bone is quadratic in the step.
            speed = np.sqrt(np.maximum(0.001, height)) / np.diff(times)
            speed = np.maximum(minimum * np.mean(speed), speed)
            distance = np.cumsum(np.r_[0.0, speed * np.diff(times)])
            remap = np.interp(np.linspace(0.0, distance[-1], len(times)), distance, times)
            times = times * 0.23 + remap * 0.77
            times = np.clip(times, np.arange(a, b + 1) - 1.5, np.arange(a, b + 1) + 1.5)
    return output, original, best
