"""Prepare shot-ready variants of the existing fountain and small oak FBX meshes."""

from array import array
from math import radians

import bpy
from mathutils import Matrix


def smooth_oak(mesh):
    for face in mesh.polygons:
        face.use_smooth = True
    mesh.set_sharp_from_angle(angle=radians(65))
    if mesh.has_custom_normals:
        mesh.normals_split_custom_set([(0.0, 0.0, 0.0)]*len(mesh.loops))
    mesh.update()


def assign_water(mesh, texture_path, water_material):
    """Separate the water tinted blue in the original art's UV atlas from the masonry."""
    image = bpy.data.images.load(str(texture_path), check_existing=True)
    width, height = image.size
    rgba = array("f", [0.0])*(width*height*4)
    image.pixels.foreach_get(rgba)
    coordinates = mesh.uv_layers.active.data
    mesh.materials.append(water_material)
    chosen = 0
    for face in mesh.polygons:
        u = sum(coordinates[i].uv.x for i in face.loop_indices)/face.loop_total
        v = sum(coordinates[i].uv.y for i in face.loop_indices)/face.loop_total
        p = 4*(min(height-1, max(0, int(v*height)))*width + min(width-1, max(0, int(u*width))))
        red, green, blue = rgba[p:p+3]
        if face.center.z > .07 and blue > red*1.38 and green > red*1.20 and blue-red > .035:
            face.material_index = 1
            chosen += 1
    if not 30 <= chosen <= len(mesh.polygons)*.55:
        raise ValueError(f"Unexpected fountain water selection of {chosen}/{len(mesh.polygons)} faces")
    print(f"MapKit fountain: {chosen}/{len(mesh.polygons)} faces assigned to water", flush=True)


def export_variant(kit, source, name, export, out, fountain):
    bpy.ops.import_scene.fbx(filepath=str(export/f"SM_Env_{source}.fbx"))
    objects = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
    if len(objects) != 1:
        raise ValueError(f"{source} should contain a single static mesh")
    obj = objects[0]
    obj.data.transform(obj.matrix_world)
    obj.matrix_world = Matrix.Identity(4)
    obj.data.update()
    obj.name = f"SM_Env_{name}"
    obj.data.name = obj.name
    obj.data.materials[0].name = "MapKit_Prop"
    if fountain:
        assign_water(obj.data, export/f"T_Env_{source}_BC.png", kit.flat_material("MapKit_Water"))
    else:
        smooth_oak(obj.data)
    kit.export(obj, out/f"{obj.name}.fbx")
