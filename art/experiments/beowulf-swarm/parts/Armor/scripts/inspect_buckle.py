import bpy, sys, time, os
from mathutils import Vector
t = time.time()
bpy.ops.wm.read_factory_settings(use_empty=True)
src = r"c:\Users\ren\WebstormProjects\unmached\unmached\art\experiments\beowulf-swarm\parts\Armor\source\buckle_tripo.glb"
bpy.ops.import_scene.gltf(filepath=src)
print("INFO import sec", round(time.time() - t, 1))
for o in bpy.data.objects:
    if o.type == "MESH":
        ws = [o.matrix_world @ Vector(c) for c in o.bound_box]
        print("INFO", o.name, len(o.data.polygons), len(o.data.vertices), "min", [round(min(w[i] for w in ws), 4) for i in range(3)], "max", [round(max(w[i] for w in ws), 4) for i in range(3)], [m.name for m in o.data.materials], [u.name for u in o.data.uv_layers])
    else:
        print("INFO obj", o.name, o.type)
for im in bpy.data.images:
    print("INFO img", im.name, im.size[:], im.colorspace_settings.name)
for m in bpy.data.materials:
    if m.use_nodes:
        for n in m.node_tree.nodes:
            print("INFO node", m.name, n.type, n.name, getattr(n, "image", None) and n.image.name)
out = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "work", "buckle_high.blend")
# pack images inside for later baking
for im in bpy.data.images:
    try:
        im.pack()
    except Exception as e:
        print("INFO packfail", im.name, e)
bpy.ops.wm.save_as_mainfile(filepath=out, compress=False)
print("INFO saved", out, round(time.time() - t, 1))
