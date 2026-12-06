"""Clay + wire close-up of the mannequin face to inspect eyelid/mouth topology."""
import sys
from pathlib import Path
import bpy
from mathutils import Vector

out = Path(sys.argv[sys.argv.index("--") + 1])
scene = bpy.context.scene
for o in list(bpy.data.objects):
    if o.name not in ("Mannequin_Body", "Mannequin_Eye_L", "Mannequin_Eye_R", "ARM_Hero_Master"):
        bpy.data.objects.remove(o, do_unlink=True)
body = bpy.data.objects["Mannequin_Body"]
wire = body.copy()
wire.data = body.data
scene.collection.objects.link(wire)
m = wire.modifiers.new("W", "WIREFRAME")
m.thickness = 0.00025
m.use_replace = True
mat_w = bpy.data.materials.new("wire")
mat_w.diffuse_color = (0.02, 0.02, 0.02, 1)
wire.data = body.data.copy()
wire.data.materials.clear(); wire.data.materials.append(mat_w)
mat_e = bpy.data.materials.new("eye"); mat_e.diffuse_color = (0.1, 0.3, 0.9, 1)
for n in ("Mannequin_Eye_L", "Mannequin_Eye_R"):
    bpy.data.objects[n].data.materials.clear(); bpy.data.objects[n].data.materials.append(mat_e)
scene.render.engine = "BLENDER_WORKBENCH"
scene.display.shading.color_type = "MATERIAL"
scene.display.shading.light = "STUDIO"
scene.render.resolution_x = scene.render.resolution_y = 900
cam = bpy.data.objects.new("C", bpy.data.cameras.new("C"))
scene.collection.objects.link(cam)
scene.camera = cam
cam.data.lens = 85
tgt = Vector((0.0, -0.13, 1.755))
cam.location = tgt + Vector((0, -0.75, 0.0))
cam.rotation_euler = (tgt - cam.location).to_track_quat("-Z", "Y").to_euler()
scene.render.filepath = str(out)
bpy.ops.render.render(write_still=True)
