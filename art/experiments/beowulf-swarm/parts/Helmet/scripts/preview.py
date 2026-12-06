"""Quick workbench preview of SK_Helmet on the mannequin (front, side, below, board). CPU only, no GPU slot needed."""
import bpy, sys, math
from mathutils import Vector
HD = r"c:\Users\ren\WebstormProjects\unmached\unmached\art\experiments\beowulf-swarm"
argv = sys.argv[sys.argv.index("--") + 1:]
src, out = argv[0], argv[1]
bpy.ops.wm.open_mainfile(filepath=src)
for o in list(bpy.data.objects):
    if o.name != "SK_Helmet": bpy.data.objects.remove(o, do_unlink=True)
with bpy.data.libraries.load(HD + r"\contract\mannequin_canonical.blend", link=False) as (df, dt):
    dt.objects = ["Mannequin_Body", "Mannequin_Eye_L", "Mannequin_Eye_R"]
for o in dt.objects:
    bpy.context.scene.collection.objects.link(o); o.parent = None
sc = bpy.context.scene
sc.render.engine = "BLENDER_WORKBENCH"
sc.display.shading.light = "STUDIO"; sc.display.shading.color_type = "MATERIAL" if "--tex" not in argv else "TEXTURE"
sc.display.shading.show_cavity = True
sc.render.resolution_x = sc.render.resolution_y = 700
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
cam.data.lens = 85
hel = bpy.data.objects["SK_Helmet"]
if "--tex" not in argv:
    m = bpy.data.materials.new("prev"); m.diffuse_color = (0.75, 0.55, 0.25, 1); hel.data.materials.clear(); hel.data.materials.append(m)
ctr = Vector((0, -0.06, 1.80))
views = {"front": (0, 5), "side": (90, 5), "q34": (40, 15), "below": (20, -55), "back": (180, 10)}
import os
for name, (az, el) in views.items():
    d = 0.95
    a, e = math.radians(az), math.radians(el)
    cam.location = ctr + Vector((math.sin(a) * math.cos(e) * d * -1 if False else d * math.cos(e) * math.sin(a), -d * math.cos(e) * math.cos(a), d * math.sin(e)))
    cam.rotation_euler = (ctr - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = os.path.join(out, f"prev_{name}.png")
    bpy.ops.render.render(write_still=True)
