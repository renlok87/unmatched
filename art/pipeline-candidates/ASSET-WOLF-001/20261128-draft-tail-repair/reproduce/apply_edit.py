"""Reproduce a local Wolf tail correction from the verified Tripo draft.

Run Blender in background mode with this script and pass the source and output
GLB paths after --. The edit preserves original indices and all untouched
position and normal values.
"""

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

import numpy as np


SOURCE_SHA256 = "505a5dce0cc4ffc0a24a62f4486f7ed7c10b6ae768843e788875563d3948e293"


def smooth(lower, upper, value):
    t = np.clip((value - lower) / (upper - lower), 0, 1)
    return t * t * (3 - 2 * t)


def travel(x, y, z):
    """Forward displacement in Blender metres within the tail and saddle."""
    width = 1 - smooth(.089, .111, abs(x))
    height = smooth(.11, .166, z) * (1 - smooth(.552, .632, z))
    start = .237 + .033 * smooth(.352, .45, z) + .018 * smooth(.46, .60, z)
    start += .008 * smooth(.335, .370, z) * (1 - smooth(.46, .52, z))
    depth = np.maximum(y - start, 0)
    return .745 * width * height * depth**2 / (depth + .006)


def warp(positions, normals):
    # The Tripo container is Y-up; Blender Y points towards the rear.
    x = positions[:, 0].astype(np.float64)
    y = -positions[:, 2].astype(np.float64)
    z = positions[:, 1].astype(np.float64)
    distances = travel(x, y, z)
    changed = distances > 0
    x, y, z = (axis[changed] for axis in (x, y, z))
    positions[changed, 2] = distances[changed] - y
    # Inverse-transpose of the warp Jacobian for shaded fur relief.
    step = 1e-6
    dx = (travel(x + step, y, z) - travel(x - step, y, z)) / (2 * step)
    dy = (travel(x, y + step, z) - travel(x, y - step, z)) / (2 * step)
    dz = (travel(x, y, z + step) - travel(x, y, z - step)) / (2 * step)
    if np.min(1 - dy) < .255 - 1e-6:
        raise ValueError("Unexpected axial Jacobian")
    normal = normals[changed].astype(np.float64)
    rear = -normal[:, 2] / (1 - dy)
    normal[:, 0] += dx * rear
    normal[:, 1] += dz * rear
    normal[:, 2] = -rear
    normal /= np.linalg.norm(normal, axis=1, keepdims=True)
    normals[changed] = normal
    return int(np.count_nonzero(changed)), float(distances.max())


def vector_data(document, buffer, index):
    accessor = document["accessors"][index]
    view = document["bufferViews"][accessor["bufferView"]]
    if (accessor["componentType"], accessor["type"], accessor["count"]) != (5126, "VEC3", 959000):
        raise ValueError("Source geometry layout changed")
    offset = view.get("byteOffset", 0) + accessor.get("byteOffset", 0)
    return np.ndarray((959000, 3), dtype="<f4", buffer=buffer, offset=offset,
                      strides=(view.get("byteStride", 12), 4))


def repair(source, output):
    data = source.read_bytes()
    if hashlib.sha256(data).hexdigest() != SOURCE_SHA256:
        raise ValueError("Expected the verified Tripo draft from job eb78f70c")
    header, version, size = struct.unpack_from("<4sII", data)
    json_size, json_type = struct.unpack_from("<I4s", data, 12)
    binary_start = 20 + json_size
    bin_size, bin_type = struct.unpack_from("<I4s", data, binary_start)
    if (header, version, size, json_type, bin_type) != (b"glTF", 2, len(data), b"JSON", b"BIN\0"):
        raise ValueError("Unexpected GLB layout")
    document = json.loads(data[20:binary_start])
    binary = bytearray(data[binary_start + 8:])
    if len(binary) != bin_size:
        raise ValueError("Unexpected extra GLB chunks")

    primitive, = document["meshes"][0]["primitives"]
    position_index = primitive["attributes"]["POSITION"]
    positions = vector_data(document, binary, position_index)
    normals = vector_data(document, binary, primitive["attributes"]["NORMAL"])
    edited, max_displacement = warp(positions, normals)
    accessor = document["accessors"][position_index]
    accessor["min"] = positions.min(axis=0).astype(float).tolist()
    accessor["max"] = positions.max(axis=0).astype(float).tolist()

    json_data = json.dumps(document, separators=(",", ":")).encode("utf-8")
    json_data += b" " * (-len(json_data) % 4)
    size = 28 + len(json_data) + len(binary)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("xb") as stream:
        stream.write(struct.pack("<4sIII4s", b"glTF", 2, size, len(json_data), b"JSON"))
        stream.write(json_data)
        stream.write(struct.pack("<I4s", len(binary), b"BIN\0"))
        stream.write(binary)
    print(f"Wolf tail correction: {edited} vertices, max forward travel {max_displacement:.9f} m")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else None)
    repair(args.source, args.output)


if __name__ == "__main__":
    main()
