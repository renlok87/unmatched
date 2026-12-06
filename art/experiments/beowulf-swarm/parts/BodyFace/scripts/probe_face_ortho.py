"""Orthographic front clay render of the mannequin head with metric grid (for portrait calibration).

Frame: x in [-0.15, 0.15], z in [1.62, 1.92]  -> 1024x1024 px, 1 px = 0.293 mm.
"""
import sys
from pathlib import Path
import bpy
from mathutils import Vector

out = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
scene = bpy.context.scene
for o in list(bpy.data.objects):
    if o.name not in ("Mannequin_Body", "Mannequin_Eye_L", "Mannequin_Eye_R", "ARM_Hero_Master"):
        bpy.data.objects.remove(o, do_unlink=True)
mat_e = bpy.data.materials.new("eye"); mat_e.diffuse_color = (0.1, 0.3, 0.9, 1)
for n in ("Mannequin_Eye_L", "Mannequin_Eye_R"):
    bpy.data.objects[n].data.materials.clear(); bpy.data.objects[n].data.materials.append(mat_e)
scene.render.engine = "BLENDER_WORKBENCH"
scene.display.shading.light = "STUDIO"
scene.display.shading.show_cavity = True
scene.display.shading.cavity_type = "BOTH"
scene.render.resolution_x = scene.render.resolution_y = 1024
cam = bpy.data.objects.new("C", bpy.data.cameras.new("C"))
scene.collection.objects.link(cam)
scene.camera = cam
cam.data.type = "ORTHO"
cam.data.ortho_scale = 0.30
cam.location = Vector((0.0, -1.0, 1.77))
cam.rotation_euler = (1.5707963, 0.0, 0.0)
scene.render.filepath = str(out)
bpy.ops.render.render(write_still=True)
