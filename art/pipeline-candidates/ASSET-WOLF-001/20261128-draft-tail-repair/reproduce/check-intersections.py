"""Compare local triangle crossings on the two Wolf GLB exports in headless Blender."""

import json
import struct
import sys
from pathlib import Path

import numpy as np
from mathutils.bvhtree import BVHTree

def read_mesh(path):
    data = Path(path).read_bytes()
    json_size = struct.unpack_from("<I", data, 12)[0]
    document = json.loads(data[20:20 + json_size])
    buffer = memoryview(data)[28 + json_size:]
    primitive, = document["meshes"][0]["primitives"]

    def accessor(index, width, dtype):
        entry = document["accessors"][index]
        view = document["bufferViews"][entry["bufferView"]]
        offset = view.get("byteOffset", 0) + entry.get("byteOffset", 0)
        return np.ndarray((entry["count"], width), dtype=dtype, buffer=buffer, offset=offset,
                          strides=(view.get("byteStride", 4 * width), 4))

    return accessor(primitive["attributes"]["POSITION"], 3, "<f4"), accessor(primitive["indices"], 1, "<u4").reshape(-1, 3)


args = sys.argv[sys.argv.index("--") + 1:]
p0, faces = read_mesh(args[0])
p1, repaired_faces = read_mesh(args[1])
if not np.array_equal(faces, repaired_faces):
    raise ValueError("Triangle indices changed")
changed = np.any(p0 != p1, axis=1)
affected = changed[faces].any(axis=1)
bounds = np.vstack((p0[changed].min(axis=0), p0[changed].max(axis=0),
                    p1[changed].min(axis=0), p1[changed].max(axis=0)))
low, high = bounds.min(axis=0) - .008, bounds.max(axis=0) + .008
within = (np.all((p0 >= low) & (p0 <= high), axis=1)
          | np.all((p1 >= low) & (p1 <= high), axis=1))
neighborhood = affected | within[faces].any(axis=1)
selected = faces[neighborhood]
local_vertices, new_idx = np.unique(selected, return_inverse=True)
affected_local = np.flatnonzero(affected[neighborhood])
local_tris = new_idx.reshape(-1, 3).tolist()

def crossings(points):
    positions = points[local_vertices].tolist()
    changed_tree = BVHTree.FromPolygons(positions, [local_tris[i] for i in affected_local], all_triangles=True)
    vicinity = BVHTree.FromPolygons(positions, local_tris, all_triangles=True)
    result = set()
    for hit, nearby in changed_tree.overlap(vicinity):
        initial = int(affected_local[hit])
        if initial != nearby and not set(local_tris[initial]).intersection(local_tris[nearby]):
            result.add(tuple(sorted((initial, nearby))))
    return result

start = crossings(p0)
end = crossings(p1)
report = dict(delta_only=bool(np.array_equal(p0[:, :2], p1[:, :2])),
              affected_triangles=int(affected.sum()), compared_triangles=int(neighborhood.sum()),
              start_intersections=len(start), end_intersections=len(end),
              new_intersections=len(end - start), removed_intersections=len(start - end))
Path(args[2]).write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
print(report)
if end - start:
    raise ValueError("New local triangle crossings")
