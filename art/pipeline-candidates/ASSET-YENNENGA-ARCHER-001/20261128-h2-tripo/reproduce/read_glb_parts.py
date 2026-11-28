
from pathlib import Path
import hashlib
import json
import sys

import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

source, output = [Path(value) for value in sys.argv[sys.argv.index("--") + 1:]]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(source.resolve()))
objects = sorted((o for o in bpy.context.scene.objects if o.type == "MESH"), key=lambda o: o.name)
parts = []
contact_names = {2, 4, 7, 8, 9, 12, 13}
by_index = {}
for obj in objects:
    mesh = obj.data
    coords = np.empty(len(mesh.vertices) * 3, dtype=np.float32)
    mesh.vertices.foreach_get("co", coords)
    coords = coords.reshape(-1, 3)
    matrix = np.asarray(obj.matrix_world, dtype=np.float64)
    points = coords @ matrix[:3, :3].T + matrix[:3, 3]
    mesh.calc_loop_triangles()
    index = int(obj.name.removeprefix("tripo_part_"))
    if index in contact_names:
        triangles = np.empty(3 * len(mesh.loop_triangles), dtype=np.int32)
        mesh.loop_triangles.foreach_get("vertices", triangles)
        by_index[index] = (points, BVHTree.FromPolygons(points.tolist(), triangles.reshape(-1,3).tolist(), all_triangles=True))
    parts.append({"name": obj.name, "vertices": len(points), "triangles": len(mesh.loop_triangles),
                  "min_m": points.min(axis=0).tolist(), "max_m": points.max(axis=0).tolist()})
contacts = []
for label, a, b in (
    ("string_to_forearm", 13, 7),
    ("string_to_upper_bow", 13, 4),
    ("string_to_lower_bow", 13, 12),
    ("upper_bow_to_grip", 4, 7),
    ("lower_bow_to_grip", 12, 7),
    ("right_sandal_to_base", 8, 2),
    ("left_sandal_to_base", 9, 2),
):
    points, tree = by_index[a]
    other_points, other_tree = by_index[b]
    pairs = tree.overlap(other_tree)
    lower = np.maximum(points.min(axis=0), other_points.min(axis=0)) - 0.005
    upper = np.minimum(points.max(axis=0), other_points.max(axis=0)) + 0.005
    candidates = points[np.all((points >= lower) & (points <= upper), axis=1)]
    distances = [(other_tree.find_nearest(point, 0.010)[3], point.tolist()) for point in candidates]
    found = min((entry for entry in distances if entry[0] is not None), default=None, key=lambda item: item[0])
    contacts.append({"check":label, "parts":[a,b], "surface_overlap_tri_pairs":len(pairs),
                     "nearest_sample_m":found[0] if found else None, "nearest_sample_xyz_m":found[1] if found else None})
with source.open("rb") as f:
    digest = hashlib.file_digest(f, "sha256").hexdigest()
output.write_text(json.dumps({"schema":"unmatched.archer-h2-parts-readback/1","source_sha256":digest,
                              "blender_version":bpy.app.version_string,"parts":parts,"contacts":contacts}, indent=2)+"\n", encoding="utf-8")
