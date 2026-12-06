"""Quick workbench ortho views of a blend's meshes (debug for armor worker)."""
import bpy, sys, math
from pathlib import Path
from mathutils import Vector
REPO = Path(r"c:\Users\ren\WebstormProjects\unmached\unmached")
sys.path.insert(0, str(REPO / "tools/art/modular-swarm"))
from core.gpu_lock import GpuBakeSlot

argv = sys.argv[sys.argv.index("--") + 1:]
blend, outprefix = argv[0], str(Path(argv[1]).resolve())
names = argv[2].split(",") if len(argv) > 2 and argv[2] else None
center_z = float(argv[3]) if len(argv) > 3 else 0.95
ortho = float(argv[4]) if len(argv) > 4 else 2.0
extra = argv[5] if len(argv) > 5 and argv[5] != "none" else ""
bpy.ops.wm.open_mainfile(filepath=blend)
sc = bpy.context.scene
for o in list(sc.objects):
    if o.type == "MESH":
        o.hide_render = bool(names) and o.name not in names
if extra:
    with bpy.data.libraries.load(extra, link=False) as (df, dt):
        dt.objects = [n for n in df.objects if n == "Mannequin_Body"]
    for o in dt.objects:
        if o:
            sc.collection.objects.link(o)
            o.hide_render = False
sc.render.engine = "BLENDER_WORKBENCH"
sc.display.shading.light = "STUDIO"
sc.display.shading.color_type = "MATERIAL"
sc.display.shading.show_cavity = True
sc.render.resolution_x = 900
sc.render.resolution_y = 1000
cam = bpy.data.objects.new("DBG_CAM", bpy.data.cameras.new("DBG_CAM"))
sc.collection.objects.link(cam)
cam.data.type = "ORTHO"
cam.data.ortho_scale = ortho
sc.camera = cam
views = {"front": (0, -5, 0), "side": (5, 0, 0), "back": (0, 5, 0), "q34": (3.5, -3.5, 0), "below": (0.0, -3.0, -4.0)}
sel = argv[6].split(",") if len(argv) > 6 else list(views)
with GpuBakeSlot(worker_name="armor", max_slots=2):
    for k in sel:
        d = Vector(views[k])
        tgt = Vector((0, 0, center_z))
        cam.location = tgt + d
        cam.rotation_euler = (tgt - cam.location).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = f"{outprefix}_{k}.png"
        bpy.ops.render.render(write_still=True)
print("INFO done")
