"""Restore the untouched front of the input GLB after Blender's Exact solver."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

import numpy as np

SOURCE_SHA256 = "43762c8907fdf455f9535bfefde49bcdabf728e62ea7f5c012b04bba192aa15e"
JOIN_Y_M = -0.22


def read_only_primitive(path):
    data = path.read_bytes()
    magic, version, length, json_length, chunk = struct.unpack_from("<4sIII4s", data)
    if (magic, version, length, chunk) != (b"glTF", 2, len(data), b"JSON"):
        raise ValueError("Unexpected GLB layout: %s" % path)
    meta = json.loads(data[20:20 + json_length])
    primitive, = meta["meshes"][0]["primitives"]
    if len(meta["nodes"]) != 1 or set(meta["nodes"][0]) - {"name", "mesh"}:
        raise ValueError("Expected one untransformed mesh")

    def array(accessor_id, code, width, component):
        accessor = meta["accessors"][accessor_id]
        view = meta["bufferViews"][accessor["bufferView"]]
        if accessor["componentType"] != component or view.get("byteStride"):
            raise ValueError("Unexpected GLB component format")
        start = 28 + json_length + accessor.get("byteOffset", 0) + view.get("byteOffset", 0)
        return np.frombuffer(data, dtype=code, count=accessor["count"] * width, offset=start).reshape(-1, width)

    attributes = primitive["attributes"]
    if set(attributes) != {"POSITION", "NORMAL"} or primitive.get("mode", 4) != 4:
        raise ValueError("Expected a simple triangle mesh with positions and normals")
    return meta, array(attributes["POSITION"], "<f4", 3, 5126), array(attributes["NORMAL"], "<f4", 3, 5126), \
        array(primitive["indices"], "<u4", 1, 5125).reshape(-1, 3)


def select(positions, normals, faces, front):
    # GLB's +Z is the character's front, therefore glTF z = -Blender y.
    whole_front = (-positions[faces, 2]).max(axis=1) < JOIN_Y_M
    indices, compact = np.unique(faces[whole_front == front], return_inverse=True)
    return positions[indices], normals[indices], compact.reshape(-1, 3)


def save_glb(path, meta, positions, normals, indices):
    fields = [np.asarray(positions, dtype="<f4"), np.asarray(normals, dtype="<f4"),
              np.asarray(indices.ravel(), dtype="<u4")]
    offset = 0
    for view, field in zip(meta["bufferViews"], fields, strict=True):
        view["byteOffset"] = offset
        view["byteLength"] = field.nbytes
        offset += field.nbytes
    for accessor, field in zip(meta["accessors"], fields, strict=True):
        accessor["count"] = len(field)
        accessor.pop("byteOffset", None)
    meta["accessors"][0]["min"] = positions.min(axis=0).tolist()
    meta["accessors"][0]["max"] = positions.max(axis=0).tolist()
    meta["buffers"][0]["byteLength"] = offset
    json_chunk = json.dumps(meta, separators=(",", ":")).encode("utf-8")
    json_chunk += b" " * (-len(json_chunk) % 4)
    with path.open("wb") as file:
        file.write(struct.pack("<4sIIII", b"glTF", 2, 28 + len(json_chunk) + offset,
                               len(json_chunk), 0x4E4F534A))
        file.write(json_chunk)
        file.write(struct.pack("<II", offset, 0x004E4942))
        for field in fields:
            field.tofile(file)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("boolean", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if hashlib.sha256(args.source.read_bytes()).hexdigest() != SOURCE_SHA256:
        raise ValueError("Unexpected native Jackalope Tripo GLB")
    if args.output.resolve() in (args.source.resolve(), args.boolean.resolve()):
        raise ValueError("Output must be distinct")
    _, *original = read_only_primitive(args.source)
    model, *revised = read_only_primitive(args.boolean)
    fore_pos, fore_normals, fore_faces = select(*original, front=True)
    rear_pos, rear_normals, rear_faces = select(*revised, front=False)
    save_glb(args.output, model, np.concatenate((fore_pos, rear_pos)), np.concatenate((fore_normals, rear_normals)),
             np.concatenate((fore_faces, rear_faces + len(fore_pos))))
    print("Restored %d untouched source faces" % len(fore_faces))


if __name__ == "__main__":
    main()
