"""Stabilise the Blender FBX rest rotations and their inverses in float64.

Blender's mathutils stores single-precision matrices. At UE centimetre scale the
residual of single precision rotations as read by the SDK sometimes exceeds the FBX SDK tolerance. Avoid
import-time bind-pose reconstruction. Mesh, hierarchy, keys and weights stay intact.
"""

import struct
import numpy as np


def matrices(data, name, count):
    # Blender 5.2 writes a binary FBX 7400 matrix as 16 uncompressed doubles.
    tag = bytes((len(name),)) + name + b"d" + struct.pack("<3I", 16, 0, 128)
    offsets = []
    start = 0
    while (offset := data.find(tag, start)) >= 0:
        start = offset + len(tag)
        end, props, prop_length = struct.unpack_from("<III", data, offset - 12)
        if props != 1 or prop_length != 141 or end != start + 128:
            raise ValueError(f"Unexpected FBX node {name!r} at {offset}")
        offsets.append(start)
        start += 128
    if len(offsets) != count:
        raise ValueError(f"Expected {count} {name!r} nodes. Found {len(offsets)}")
    return [np.frombuffer(data, dtype="<f8", count=16, offset=i).reshape(4, 4).T for i in offsets]


def exact_bind_pose(path):
    if not path.name.startswith("SK_LittleRed_") or path.suffix != ".fbx":
        raise ValueError(path)
    data = bytearray(path.read_bytes())
    if not data.startswith(b"Kaydara FBX Binary  \0\x1a\0" + struct.pack("<I", 7400)):
        raise ValueError("Expected Blender's binary FBX 7400")
    mesh, armature, *bones = matrices(data, b"Matrix", 71)
    rel = matrices(data, b"Transform", 69)
    links = matrices(data, b"TransformLink", 69)
    if not np.allclose(mesh, armature, atol=1e-7):
        raise ValueError(path)
    worst = 0
    solved = 0
    drift = 0.0
    for bone, link, t in zip(bones, links, rel, strict=True):
        if not np.allclose(bone, link, atol=1e-7):
            raise ValueError(f"Rest order changed for {path}")
        worst = max(worst, float(np.max(abs(link @ t - mesh))))
        if worst > 0.0001:
            raise ValueError(f"Rest pose mismatch beyond float precision {worst} cm")
        # Strip tiny shear accumulated along the chain, before the FBX SDK
        # decomposes the link transform as TRS. It keeps the pose matrix verbatim.
        u, scale, v = np.linalg.svd(link[:3, :3])
        pure = u @ v
        drift = max(drift, float(np.max(abs(scale - 1))))
        if drift > 0.00001 or np.linalg.det(pure) < 0:
            raise ValueError("A non-rigid bind must be authored in Blender")
        bone[:3, :3] = pure
        link[:3, :3] = pure
        t[:] = np.linalg.solve(link, mesh)
        solved = max(solved, float(np.max(abs(link @ t - mesh))))
    if solved > 1e-10:
        raise ValueError(f"Bind pose residual {solved}")
    path.write_bytes(data)
    return {
        "clusters": len(links),
        "max_scale_drift": drift,
        "before": float(worst),
        "after": float(solved),
    }
