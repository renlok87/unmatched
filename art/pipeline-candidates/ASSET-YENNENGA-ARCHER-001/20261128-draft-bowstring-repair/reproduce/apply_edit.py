"""Rebuild the Yennenga Archer 1b repair from the exact original Tripo GLB and edit plan.

Run with Blender 5.2 in background mode, supplying the source GLB and output directory
after `--`. The two output meshes are the capped cast and an editable string.
"""
import hashlib
import sys
from pathlib import Path

import bpy
import numpy as np


SOURCE_SHA256 = '1c5e677546fd80205a5f68db575c2c495e45db2ec5146e16c39948909dc7d0d2'
PIVOT = np.array([.237, -.059])


def input_geometry(path):
    with path.open('rb') as stream:
        if hashlib.file_digest(stream, 'sha256').hexdigest() != SOURCE_SHA256:
            raise ValueError('The source is not the exact Tripo draft from job 30ac6aaf')
    bpy.ops.import_scene.gltf(filepath=str(path))
    source, = (obj for obj in bpy.context.scene.objects if obj.type == 'MESH')
    mesh = source.data
    mesh.calc_loop_triangles()
    coords = np.empty(3*len(mesh.vertices), np.float32)
    mesh.vertices.foreach_get('co', coords)
    matrix = np.array(source.matrix_world, dtype=np.float64)
    coords = coords.reshape(-1, 3).astype(np.float64) @ matrix[:3, :3].T + matrix[:3, 3]
    faces = np.empty(3*len(mesh.loop_triangles), np.int32)
    mesh.loop_triangles.foreach_get('vertices', faces)
    if len(coords) != 991387 or len(faces) != 3*1982810:
        raise ValueError('Blender imported different vertex or triangle counts')
    return coords.astype(np.float32), faces.reshape(-1, 3)


def repair_body(points, faces, plan):
    moved = plan['roll_vertices']
    positions = points[moved].astype(float)
    z = positions[:, 2]
    t = np.clip(np.where(z < .520, (.520-z)/.215, (z-.620)/.193), 0, 1)
    theta = np.deg2rad(-21*t*t*(3-2*t))
    x, y = (positions[:, :2]-PIVOT).T
    points[moved, 0] = PIVOT[0] + np.cos(theta)*x - np.sin(theta)*y
    points[moved, 1] = PIVOT[1] + np.sin(theta)*x + np.cos(theta)*y
    keep = np.ones(len(faces), dtype=bool)
    keep[plan['removed_faces']] = False
    ids, remap = np.unique(np.vstack((faces[keep], plan['cap_faces'])), return_inverse=True)
    return points[ids], remap.reshape(-1, 3).astype(np.int32)


def mesh_object(name, vertices, triangles, material):
    mesh = bpy.data.meshes.new(name)
    mesh.vertices.add(len(vertices))
    mesh.vertices.foreach_set('co', vertices.ravel())
    mesh.loops.add(triangles.size)
    mesh.loops.foreach_set('vertex_index', triangles.ravel())
    mesh.polygons.add(len(triangles))
    mesh.polygons.foreach_set('loop_start', np.arange(0, triangles.size, 3, dtype=np.int32))
    mesh.polygons.foreach_set('loop_total', np.full(len(triangles), 3, dtype=np.int32))
    mesh.polygons.foreach_set('use_smooth', np.ones(len(triangles), dtype=np.bool_))
    mesh.update(calc_edges=True)
    if mesh.validate(clean_customdata=False):
        raise ValueError(f'Blender had to repair {name}')
    mesh.materials.append(material)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def main():
    source, out = (Path(arg).resolve() for arg in sys.argv[sys.argv.index('--')+1:])
    blend = out/'yennenga-archer-bowstring-repair.blend'
    glb = out/'yennenga-archer-bowstring-repair.glb'
    if blend.exists() or glb.exists():
        raise FileExistsError('Use an empty output directory to preserve earlier exports')
    out.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    points, faces = input_geometry(source)
    with np.load(Path(__file__).with_name('edit-plan.npz')) as plan:
        body = repair_body(points, faces, plan)
        strand = plan['string_vertices'], plan['string_faces']

    bpy.ops.wm.read_factory_settings(use_empty=True)
    material = bpy.data.materials.new('Satin silver | draft')
    bsdf = material.node_tree.nodes.get('Principled BSDF')
    bsdf.inputs['Base Color'].default_value = (.50, .49, .47, 1)
    bsdf.inputs['Metallic'].default_value = .70
    bsdf.inputs['Roughness'].default_value = .40
    root = mesh_object('Yennenga Archer | retained cast and local caps', *body, material)
    mesh_object('Yennenga Archer | separate straight bowstring', *strand, material)
    bpy.context.view_layer.objects.active = root
    root.select_set(True)
    bpy.ops.wm.save_as_mainfile(filepath=str(blend), compress=True)
    bpy.ops.export_scene.gltf(filepath=str(glb), export_format='GLB', export_animations=False, export_yup=True)


if __name__ == '__main__':
    main()
