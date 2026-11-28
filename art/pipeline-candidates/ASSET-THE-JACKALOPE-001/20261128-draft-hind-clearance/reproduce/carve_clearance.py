"""Subtract a shallow, rounded ventral relief from the approved Jackalope draft."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys

import bpy
import numpy as np

if not bpy.app.background:
    raise RuntimeError("This repair requires a headless Blender process")

SOURCE_SHA256 = "43762c8907fdf455f9535bfefde49bcdabf728e62ea7f5c012b04bba192aa15e"
FLOOR_M = 0.0884
DECK_INSET_RADIUS_M = 0.287


def ease(value, start, end):
    t = max(0.0, min(1.0, (value - start) / (end - start)))
    return t * t * (3.0 - 2.0 * t)


def relief_height(x, y):
    central = 0.040 * ease(y, 0.006, 0.046) * (1.0 - ease(abs(x), 0.030, 0.124))
    rear = 0.030 * ease(y, 0.040, 0.134) * (1.0 - ease(abs(x), 0.182, 0.260))
    taper = 0.006 * ease(y, 0.100, 0.180) * (1.0 - ease(abs(x), 0.029, 0.110))
    return FLOOR_M + 0.00002 + rear + central * (1.0 - rear / 0.040) - taper


def make_relief():
    columns = np.linspace(-1.0, 1.0, 71)
    rows = np.linspace(0.005, 0.272, 54)
    width, depth = len(columns), len(rows)
    mesh_vertices = []
    for y in rows:
        half_width = min(0.257, math.sqrt(DECK_INSET_RADIUS_M ** 2 - (y + 0.00464) ** 2))
        for column in columns:
            x = float(column * half_width)
            mesh_vertices.append((x, float(y), relief_height(x, y)))
    perimeter = (list(range(width))
                 + [row * width + width - 1 for row in range(1, depth)]
                 + [(depth - 1) * width + col for col in range(width - 2, -1, -1)]
                 + [row * width for row in range(depth - 2, 0, -1)])
    lower = len(mesh_vertices)
    mesh_vertices += [(mesh_vertices[j][0], mesh_vertices[j][1], FLOOR_M) for j in perimeter]
    faces = []
    for row in range(depth - 1):
        for col in range(width - 1):
            a = row * width + col
            b, c, d = a + 1, a + width + 1, a + width
            faces.extend(((a, b, c), (a, c, d)))
    for index, vertex in enumerate(perimeter):
        following = (index + 1) % len(perimeter)
        faces.append((vertex, lower + index, lower + following, perimeter[following]))
    faces.append(tuple(reversed(range(lower, len(mesh_vertices)))))
    geometry = bpy.data.meshes.new("JackalopeVentralRelief")
    geometry.from_pydata(mesh_vertices, [], faces)
    geometry.update()
    volume = bpy.data.objects.new("JackalopeVentralRelief", geometry)
    bpy.context.collection.objects.link(volume)
    return volume


def summary(obj):
    obj.data.calc_loop_triangles()
    return {"vertices": len(obj.data.vertices), "triangles": len(obj.data.loop_triangles)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("report", type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    if len({args.source.resolve(), args.output.resolve(), args.report.resolve()}) != 3:
        raise ValueError("The source, GLB output and receipt must be distinct")
    source_bytes = args.source.read_bytes()
    if hashlib.sha256(source_bytes).hexdigest() != SOURCE_SHA256:
        raise ValueError("Unexpected native Jackalope Tripo GLB")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(args.source))
    figure, = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
    bpy.context.view_layer.objects.active = figure
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    original = summary(figure)
    relief = make_relief()
    cut = figure.modifiers.new("Isolated rear supports", "BOOLEAN")
    cut.operation = "DIFFERENCE"
    cut.object = relief
    cut.solver = "EXACT"
    bpy.ops.object.modifier_apply(modifier=cut.name)
    bpy.data.objects.remove(relief, do_unlink=True)
    revised = summary(figure)
    if revised == original or min(revised.values()) < 0.9 * min(original.values()):
        raise RuntimeError("Boolean did not produce a localized change")
    figure.name = "Jackalope_1b_RearClearance"
    bpy.ops.object.select_all(action="DESELECT")
    figure.select_set(True)
    bpy.context.view_layer.objects.active = figure
    bpy.ops.export_scene.gltf(filepath=str(args.output), export_format="GLB", use_selection=True)
    report = {
        "sourceSha256": SOURCE_SHA256,
        "outputSha256": hashlib.sha256(args.output.read_bytes()).hexdigest(),
        "source": original,
        "revised": revised,
        "blender": bpy.app.version_string,
        "solver": "EXACT",
        "cutterFloorM": FLOOR_M,
    }
    args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
