"""Geometry, pose and rendering tools for offline tabletop rig candidates."""

from collections import deque
from hashlib import sha256
import math

import bpy
from mathutils import Quaternion, Vector


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def smoothstep(start, end, value):
    t = max(0.0, min(1.0, (value - start) / (end - start)))
    return t * t * (3.0 - 2.0 * t)


def point_to_segment(p, a, b):
    span = b - a
    t = max(0.0, min(1.0, (p - a).dot(span) / span.length_squared))
    return (p - a - t * span).length


def joint_progress(p, points, band):
    before, joint, after = points
    direction = ((joint - before).normalized() + (after - joint).normalized()).normalized()
    return smoothstep(-band, band, (p - joint).dot(direction))


def import_geometry(path):
    previous = set(bpy.context.scene.objects)
    bpy.ops.import_scene.fbx(filepath=str(path), use_anim=False)
    result = set(bpy.context.scene.objects) - previous
    body = next(obj for obj in result if obj.type == "MESH")
    arm = next((obj for obj in result if obj.type == "ARMATURE"), None)
    return body, arm


def mesh_points(obj):
    bpy.context.view_layer.update()
    evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = evaluated.to_mesh()
    try:
        return [100.0 * (evaluated.matrix_world @ vertex.co) for vertex in mesh.vertices]
    finally:
        evaluated.to_mesh_clear()


def weight_readback(body):
    return [
        {body.vertex_groups[g.group].name: g.weight for g in v.groups if g.weight > 0.0}
        for v in body.data.vertices
    ]


def pose(arm, rotations):
    for bone in arm.pose.bones:
        bone.rotation_mode = "QUATERNION"
        bone.rotation_quaternion = Quaternion()
    for name, axis, degrees in rotations:
        bone = arm.pose.bones[name]
        local_axis = (arm.matrix_world @ bone.bone.matrix_local).to_3x3().inverted() @ Vector(axis)
        bone.rotation_quaternion = Quaternion(local_axis.normalized(), math.radians(degrees))


def topology(body):
    adjacency = [[] for _ in body.data.vertices]
    for edge in body.data.edges:
        a, b = edge.vertices
        adjacency[a].append(b)
        adjacency[b].append(a)
    remaining = set(range(len(adjacency)))
    components = []
    while remaining:
        root = remaining.pop()
        queue = deque([root])
        count = 1
        while queue:
            for neighbor in adjacency[queue.popleft()]:
                if neighbor in remaining:
                    remaining.remove(neighbor)
                    queue.append(neighbor)
                    count += 1
        components.append(count)
    return sorted(components, reverse=True)


def render_trials(scene, arm, base, output, poses, camera_axis=(1, -0.38, 0.20), apply_pose=pose):
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.render.resolution_x = scene.render.resolution_y = 520
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    shade = scene.display.shading
    shade.light = "STUDIO"
    shade.color_type = "SINGLE"
    shade.single_color = (0.73, 0.74, 0.75)
    shade.show_cavity = True
    shade.cavity_type = "BOTH"
    shade.show_shadows = True
    scene.world = bpy.data.worlds.new("Dark studio")
    scene.world.color = (0.13, 0.17, 0.21)
    camera_data = bpy.data.cameras.new("Probe camera")
    camera_data.type = "ORTHO"
    camera_data.ortho_scale = 0.66
    camera = bpy.data.objects.new(camera_data.name, camera_data)
    scene.collection.objects.link(camera)
    scene.camera = camera
    base.hide_render = False
    axis = Vector(camera_axis).normalized()
    camera.location = Vector((0, 0, 0.27)) + 2 * axis
    camera.rotation_euler = (-axis).to_track_quat("-Z", "Y").to_euler()
    for name, rotations in poses.items():
        apply_pose(arm, rotations)
        scene.render.filepath = str(output / f"{name}.png")
        bpy.ops.render.render(write_still=True)
