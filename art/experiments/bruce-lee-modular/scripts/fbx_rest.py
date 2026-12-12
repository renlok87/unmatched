"""Preserve rigid Blender rest transforms when they enter FBX's double-precision bind pose."""

import struct
import numpy as np


def require(ok, problem):
    if not ok:
        raise ValueError(f"Invalid skeletal FBX export: {problem}")


def rigid_bind(path):
    """Project near-unit bone bases onto SO(3). Preserve bone origins, ordering, UVs and weights.

    Blender inverts the single-precision centimetre-space edit-bone matrices before storing
    doubles in the FBX skin clusters. After the axis conversion even tiny scale/shear errors
    can exceed the FBX SDK's relative bind-pose tolerance in long chains of bones.
    """
    data = bytearray(path.read_bytes())
    require(data[:23] == b"Kaydara FBX Binary  \x00\x1a\x00", "binary header")
    version = struct.unpack_from("<I", data, 23)[0]
    header = struct.Struct("<IIIB" if version < 7500 else "<QQQB")

    def children(parent):
        offset, limit = parent
        while offset + header.size <= limit:
            end, count, size, n = header.unpack_from(data, offset)
            if not end:
                return
            name_at = offset + header.size
            fields = name_at + n
            first_child = fields + size
            require(fields <= first_child <= end <= limit and end > offset, "node overrun")
            name = bytes(data[name_at:fields])
            yield name, fields, (first_child, end)
            offset = end

    def named(parent, key):
        return [region for name, _, region in children(parent) if name == key]

    def matrices(parent):
        for name, start, child in children(parent):
            if name in (b"Transform", b"TransformLink", b"Matrix"):
                # Blender exports matrices as exactly 16 uncompressed little-endian doubles.
                require(
                    child[0] - start == 141
                    and struct.unpack_from("<cIII", data, start) == (b"d", 16, 0, 128),
                    "matrix layout",
                )
                view = np.frombuffer(data, "<d", 16, start + 13).reshape((4, 4))
                require(np.isfinite(view).all(), "invalid matrix")
                yield name, view

    (objects,) = named((27, len(data)), b"Objects")
    (pose,) = named(objects, b"Pose")
    rest = [dict(matrices(node))[b"Matrix"] for node in named(pose, b"PoseNode")]
    clusters = [dict(matrices(d)) for d in named(objects, b"Deformer")]
    clusters = [c for c in clusters if b"TransformLink" in c]
    require(len(clusters) == 69 and len(rest) == len(clusters) + 2, "binding count")
    largest_error = 0.0
    largest_delta = 0.0
    for cluster, bone in zip(clusters, rest[2:]):
        link = cluster[b"TransformLink"]
        relative = cluster[b"Transform"]
        require(np.array_equal(bone, link), "cluster order")
        basis = link[:3, :3]
        u, s, vh = np.linalg.svd(basis)
        err = float(np.max(np.abs(s - 1)))
        require(err < 1.0e-5 and np.linalg.det(basis) > 0, "non-rigid bone")
        largest_error = max(err, largest_error)
        basis[:] = u @ vh
        bone[:] = link
        # FBX stores the inverse bind in link space as a row-major transform.
        rigid = rest[0] @ np.linalg.inv(link)
        delta = float(np.max(np.abs(rigid - relative)))
        largest_delta = max(largest_delta, delta)
        require(delta < 0.003, "unexpected bind correction")
        relative[:] = rigid
        require(np.allclose(relative @ link, rest[0], atol=1.0e-10, rtol=0), "relative bind matrix")
    path.write_bytes(data)
    return {
        "version": version,
        "rigid_clusters": len(clusters),
        "max_scale_error_before": round(largest_error, 10),
        "max_inverse_bind_correction": round(largest_delta, 10),
    }
