"""Preserve the TheGenie bind transforms in the FBX SDK's rigid matrix representation."""

from pathlib import Path
import struct
import zlib

import numpy as np


def records(data):
    """Walk the 32-bit node records produced by the Blender 5.2 binary writer."""
    if data[:23] != b"Kaydara FBX Binary  \x00\x1a\x00" or struct.unpack_from("<I", data, 23)[0] != 7400:
        raise ValueError("Expected a binary FBX 7.4 from the board exporter")
    header = struct.Struct("<IIIB")

    def walk(pos, end, parent):
        while pos + header.size <= end:
            stop, count, size, length = header.unpack_from(data, pos)
            if not stop:
                return
            pos += header.size
            name = bytes(data[pos : pos + length])
            pos += length
            if not (pos + size <= stop <= end):
                raise ValueError("Invalid FBX node")
            yield parent, name, pos, count, size
            if pos + size < stop:
                yield from walk(pos + size, stop, name)
            pos = stop

    yield from walk(27, len(data), b"")


def check_fbx_surface(path: Path, triangles: int):
    """Check UV0 and its MikkTSpace frame after the FBX writer has baked centimetres."""
    data = path.read_bytes()
    wanted = {b"Normals", b"NormalsIndex", b"Tangents", b"Binormals", b"UV", b"UVIndex"}
    rows = {}
    for _, name, pos, count, size in records(data):
        # UV1 and UV2 contain strand and contact data. Only the first layer drives tangents.
        if name not in wanted or name in rows:
            continue
        kind, length, encoding, stored = struct.unpack_from("<cIII", data, pos)
        if count != 1 or size != 13 + stored or encoding not in (0, 1):
            raise ValueError("Invalid FBX array")
        raw = data[pos + 13 : pos + size]
        dtype = {b"i": "<i4", b"d": "<f8", b"f": "<f4"}[kind]
        values = np.frombuffer(zlib.decompress(raw) if encoding else raw, dtype)
        if len(values) != length or not np.isfinite(values).all():
            raise ValueError("Invalid geometry data")
        rows[name] = values
    uv = rows[b"UV"].reshape(-1, 2)[rows[b"UVIndex"]].reshape(triangles, 3, 2)
    a, b = uv[:, 1] - uv[:, 0], uv[:, 2] - uv[:, 0]
    if np.any(np.abs(a[:, 0] * b[:, 1] - b[:, 0] * a[:, 1]) <= 1.0e-12):
        raise ValueError(f"Collapsed UV0 in {path.name}")
    n = rows[b"Normals"].reshape(-1, 3)[rows[b"NormalsIndex"]]
    t = rows[b"Tangents"].reshape(-1, 3)
    b = rows[b"Binormals"].reshape(-1, 3)
    for v in (n, t, b):
        if v.shape != (3 * triangles, 3) or not np.allclose(np.linalg.norm(v, axis=1), 1, rtol=0, atol=0.002):
            raise ValueError(f"Degenerate tangent basis in {path.name}")
    if np.any(np.abs(np.sum(np.cross(n, t) * b, axis=1)) < 0.999):
        raise ValueError(f"Non-orthogonal tangent basis in {path.name}")


def fix_bind_frame(path: Path):
    """Correct Blender float32 round-off in rigid matrices only, before UE import.

    A few nearly orthogonal axes in the lower leg become invalid relative transforms
    in centimetres. Preserve every joint origin; project rotations back onto SO(3)
    and derive the matching inverse binds in float64. FBX stores row vectors.
    """
    if not path.name.startswith("SK_TheGenie_") or not path.name.endswith("_Board.fbx"):
        raise ValueError(path)
    data = bytearray(path.read_bytes())
    nodes = {b"Matrix": [], b"Transform": [], b"TransformLink": []}
    for parent, name, pos, count, size in records(data):
        if (parent == b"PoseNode" and name == b"Matrix") or (
            parent == b"Deformer" and name in (b"Transform", b"TransformLink")
        ):
            if count != 1 or size != 141 or struct.unpack_from("<cIII", data, pos) != (b"d", 16, 0, 128):
                raise ValueError("Unexpected FBX transform encoding")
            nodes[name].append(np.frombuffer(data, offset=pos + 13, count=16, dtype="<f8").reshape((4, 4)))
    if [len(rows) for rows in nodes.values()] != [71, 69, 69]:
        raise ValueError("Expected the mesh, armature and 69 bone poses")
    pose, relative, links = map(np.stack, nodes.values())
    if not np.array_equal(links, pose[2:]) or not np.allclose(relative @ links, pose[0], atol=1e-4, rtol=0):
        raise ValueError("The authored skin and bind pose do not correspond")
    axes = links[:, :3, :3]
    left, scales, right = np.linalg.svd(axes)
    if np.min(np.linalg.det(axes)) <= 0 or np.max(np.abs(scales - 1)) > 2e-5:
        raise ValueError("Expected rigid bones, not scaled joints")
    axes[:] = left @ right
    inverse = pose[0] @ np.linalg.inv(links)
    if not np.allclose(inverse @ links, pose[0], rtol=0, atol=1e-10):
        raise ValueError("Inverse bind round trip error")
    for i, link in enumerate(links):
        nodes[b"Matrix"][i + 2][:] = link
        nodes[b"TransformLink"][i][:] = link
        nodes[b"Transform"][i][:] = inverse[i]
    path.write_bytes(data)
    return float(np.max(np.abs(axes - pose[2:, :3, :3])))
