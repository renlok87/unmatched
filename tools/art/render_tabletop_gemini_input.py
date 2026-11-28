"""Render neutral and profile frames from the verified tabletop FBX files."""

from pathlib import Path
import argparse
import hashlib
import json
import sys

import bpy
from mathutils import Vector

args = argparse.ArgumentParser()
args.add_argument("--workspace", type=Path, default=Path.cwd())
args.add_argument("--plan", type=Path, default=Path("docs/art-pipeline/animation-refs/tabletop-metal/video-plan.json"),
                  help="Render plan path relative to --workspace, or an absolute path")
args.add_argument("--main", type=Path, help="Project checkout containing source FBX files")
args.add_argument("--metal-worktree", type=Path, help="Override the geometry cache path from the plan")
args.add_argument("--landscape", action="store_true", help="Render the 16:9 frame for Gemini")
args.add_argument("--keys", nargs="+", required=True)
options = args.parse_args(sys.argv[sys.argv.index("--")+1:])
repo = options.workspace
plan = json.loads((repo / options.plan).read_text(encoding="utf-8"))
figures = {figure["key"]: figure for figure in plan["figures"]}
roots = {
    "main": options.main or repo,
    "metalWorktree": options.metal_worktree or Path(plan["geometryRoots"]["metalWorktree"]),
}
camera_on_right = {"Medusa", "TheGenie", "PirateCrewman"}

def fingerprint(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def pending_frame(path):
    return path.with_suffix(".pending.png")

def receipt_matches(data, key, route, ready_frames, camera_override):
    return (data.get("key") == key
            and data.get("bodySha256") == route["body"]["sha256"]
            and data.get("baseSha256") == route["base"]["sha256"]
            and (camera_override is None or data.get("viewDirections", {}).get("neutral") == list(camera_override))
            and data.get("renderedFrames") == {target.name: fingerprint(source)
                                                for target, source in ready_frames.items()})

def finish_inputs(key, route, frames, receipt, camera_override):
    pending = receipt.with_suffix(".pending.json")
    ready_frames = {path: path if path.is_file() else pending_frame(path) for path in frames}
    data = json.loads(pending.read_text(encoding="utf-8"))
    if not all(source.is_file() for source in ready_frames.values()) or not receipt_matches(data, key, route, ready_frames, camera_override):
        raise RuntimeError(f"Incomplete or modified render checkpoint for {key}: {receipt.parent}")
    for target, source in ready_frames.items():
        if source != target:
            source.replace(target)
        print("TABLETOP_STILL", target, data["renderedFrames"][target.name], flush=True)
    pending.replace(receipt)

def material(name, color, roughness, metallic):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1)
    mat.use_nodes = True
    shader = mat.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = (*color, 1)
    shader.inputs["Roughness"].default_value = roughness
    shader.inputs["Metallic"].default_value = metallic
    return mat

def load_geometry(record, root, surface):
    path = root / record["path"]
    if fingerprint(path) != record["sha256"]:
        raise RuntimeError(f"Unexpected geometry hash for {path}")
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(path), use_anim=False)
    imported = set(bpy.data.objects) - before
    for obj in imported:
        if obj.type == "ARMATURE":
            obj.data.pose_position = "REST"
        if obj.type == "MESH":
            obj.data.materials.clear()
            obj.data.materials.append(surface)
            for polygon in obj.data.polygons:
                polygon.material_index = 0
    meshes = [obj for obj in imported if obj.type == "MESH"]
    if not meshes:
        raise RuntimeError(f"No mesh imported from {path}")
    bpy.context.view_layer.update()
    return meshes

def area(name, offset, center, height, relative_power, relative_size):
    data = bpy.data.lights.new(name, "AREA")
    data.energy = relative_power * height**2 * (0.48 if options.landscape else 1)
    data.shape = "DISK"
    data.size = relative_size * height
    light = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(light)
    light.location = center + Vector(offset) * height
    light.rotation_euler = (center - light.location).to_track_quat("-Z", "Y").to_euler()

def render(scene, camera, points, direction, destination):
    rotation = (-direction).to_track_quat("-Z", "Y")
    right, up, view = [rotation @ v for v in (Vector((1,0,0)), Vector((0,1,0)), Vector((0,0,1)))]
    extents = [(min(p.dot(axis) for p in points), max(p.dot(axis) for p in points)) for axis in (right,up,view)]
    center = sum((axis * ((lo + hi)*0.5) for axis,(lo,hi) in zip((right,up,view), extents)), Vector())
    camera.rotation_euler = rotation.to_euler()
    width = extents[0][1] - extents[0][0]
    height = extents[1][1] - extents[1][0]
    aspect = scene.render.resolution_x / scene.render.resolution_y
    margin = 0.82 if options.landscape else 0.79
    camera.data.ortho_scale = max(width, height * aspect) / margin
    camera.location = center + direction * 4.0 * camera.data.ortho_scale
    camera.data.clip_end = max(10.0, 8.0 * camera.data.ortho_scale)
    destination.parent.mkdir(parents=True, exist_ok=True)
    incoming = pending_frame(destination)
    scene.render.filepath = str(incoming)
    bpy.ops.render.render(write_still=True)

for key in options.keys:
    figure = figures[key]
    route = figure["figure"]["offlineGeometry"]
    landscape_side = figure["input"].get("landscapeCameraSide") if options.landscape else None
    camera_override = Vector((0.25, 1.0, 0.20)).normalized() if landscape_side == "right_profile" else None
    anchor = repo / figure["input"]["image"]
    side = repo / figure["input"]["sideCheck"]
    receipt = anchor.with_name("geometry.json")
    if options.landscape:
        anchor = anchor.with_name("gemini-landscape.png")
        receipt = anchor.with_suffix(".json")
    frames = [anchor] if options.landscape else [anchor, side]
    pending = receipt.with_suffix(".pending.json")
    if pending.is_file() and not receipt.is_file():
        finish_inputs(key, route, frames, receipt, camera_override)
        continue
    if receipt.is_file() or any(path.is_file() for path in frames):
        if receipt.is_file() and all(path.is_file() for path in frames):
            previous = json.loads(receipt.read_text(encoding="utf-8"))
            if receipt_matches(previous, key, route, {path: path for path in frames}, camera_override):
                print("TABLETOP_STILL_REUSE", key, flush=True)
                continue
        raise RuntimeError(f"Incomplete or modified input for {key}: {receipt.parent}")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    body_surface = material("Satin silver", (0.62, 0.63, 0.64), 0.43, 1)
    base_surface = material("Charcoal pedestal", (0.17, 0.18, 0.19), 0.52, 0.38)
    body = load_geometry(route["body"], roots[route["root"]], body_surface)
    base = load_geometry(route["base"], roots[route["root"]], base_surface)
    points = [obj.matrix_world @ Vector(point) for obj in body+base for point in obj.bound_box]
    minimum = Vector([min(p[i] for p in points) for i in range(3)])
    maximum = Vector([max(p[i] for p in points) for i in range(3)])
    height = maximum.z - minimum.z
    center = (minimum + maximum) * 0.5
    if height <= 0:
        raise RuntimeError(key)
    floor_surface = material("Neutral studio", (0.23, 0.24, 0.25), 0.85, 0)
    bpy.ops.mesh.primitive_plane_add(size=200*height, location=(center.x, center.y, minimum.z - height*0.003))
    bpy.context.object.data.materials.append(floor_surface)
    scene.world = bpy.data.worlds.new("Soft environment")
    scene.world.use_nodes = True
    environment = scene.world.node_tree.nodes.get("Background")
    environment.inputs["Color"].default_value = (0.48,0.50,0.54,1.0)
    environment.inputs["Strength"].default_value = 0.27 if options.landscape else 0.36
    area("Key", (1.8, 1.3, 2.4), center, height, 420, 2.0)
    area("Fill", (1.3, -2.0, 1.3), center, height, 260, 1.75)
    area("Rim", (-1.35, -0.3, 1.8), center, height, 300, 1.5)
    area("Front reflection", (1.9, 0.1, 0.65), center, height, 110, 1.8)
    camera_data = bpy.data.cameras.new("Locked camera")
    camera_data.type = "ORTHO"
    camera = bpy.data.objects.new("Locked camera", camera_data)
    scene.collection.objects.link(camera)
    scene.camera = camera
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 24
    scene.cycles.use_denoising = True
    scene.render.threads_mode = "FIXED"
    scene.render.threads = 10
    resolution = (1536, 864) if options.landscape else (1024, 1024)
    scene.render.resolution_x, scene.render.resolution_y = resolution
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    side_sign = 1 if key in camera_on_right else -1
    front_sign = 1 if landscape_side == "right" else side_sign
    front_axis = camera_override if camera_override is not None else Vector((1.0, front_sign * 0.54, 0.26)).normalized()
    profile_axis = Vector((0.016, float(side_sign), 0.12)).normalized()
    render(scene, camera, points, front_axis, anchor)
    if not options.landscape:
        render(scene, camera, points, profile_axis, side)
    data = {
        "key": key,
        "bodySha256": route["body"]["sha256"],
        "baseSha256": route["base"]["sha256"],
        "viewDirections": {"neutral": list(front_axis), "profile": list(profile_axis)},
        "renderedFrames": {path.name: fingerprint(pending_frame(path)) for path in frames},
        "render": f"Blender {bpy.app.version_string} Cycles CPU",
    }
    writing = pending.with_suffix(".writing")
    writing.write_text(json.dumps(data, ensure_ascii=False, indent=2)+"\n", encoding="utf-8", newline="\n")
    writing.replace(pending)
    finish_inputs(key, route, frames, receipt, camera_override)
