import bpy, sys, json, time
import numpy as np
from mathutils import Vector

HD = r"c:\Users\ren\WebstormProjects\unmached\unmached\art\experiments\beowulf-swarm"
mode = sys.argv[sys.argv.index("--") + 1]


def bounds(o):
    me = o.data
    n = len(me.vertices)
    co = np.empty(n * 3, dtype=np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    M = np.array(o.matrix_world)
    co = co @ M[:3, :3].T + M[:3, 3]
    return co


if mode == "mannequin":
    bpy.ops.wm.open_mainfile(filepath=HD + r"\contract\mannequin_canonical.blend")
    for o in bpy.data.objects:
        info = f"{o.name} type={o.type} parent={o.parent.name if o.parent else None}"
        if o.type == "MESH":
            co = bounds(o)
            info += f" v={len(co)} f={len(o.data.polygons)} min={co.min(0).round(4)} max={co.max(0).round(4)}"
            if o.name.startswith("Head_Layer"):
                # Profile slices of the shell
                for z in (1.70, 1.74, 1.78, 1.81, 1.84, 1.87, 1.90, 1.93, 1.95):
                    s = co[np.abs(co[:, 2] - z) < 0.004]
                    if len(s):
                        info += f"\n   z={z}: x[{s[:,0].min():.4f},{s[:,0].max():.4f}] y[{s[:,1].min():.4f},{s[:,1].max():.4f}]"
        if o.type == "ARMATURE":
            hb = o.data.bones.get("head")
            if hb:
                info += f" head_bone head={tuple(round(c,4) for c in (o.matrix_world @ hb.head_local))} tail={tuple(round(c,4) for c in (o.matrix_world @ hb.tail_local))}"
        print(info)
    for c in bpy.data.collections:
        print("COLL", c.name, [o.name for o in c.objects])
else:
    t = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=HD + r"\parts\Helmet\source\helmet_tripo.glb")
    print("import s", time.time() - t)
    for o in bpy.data.objects:
        info = f"{o.name} type={o.type} parent={o.parent.name if o.parent else None} loc={tuple(o.location)} rot={tuple(o.rotation_euler)} scl={tuple(o.scale)}"
        if o.type == "MESH":
            co = bounds(o)
            info += f" v={len(co)} f={len(o.data.polygons)} min={co.min(0).round(4)} max={co.max(0).round(4)} uv={[u.name for u in o.data.uv_layers]} mats={[m.name for m in o.data.materials]}"
        print(info)
    for im in bpy.data.images:
        print("IMG", im.name, im.size[:], im.colorspace_settings.name)
    for m in bpy.data.materials:
        if m.node_tree:
            for n in m.node_tree.nodes:
                print("NODE", m.name, n.type, n.name, getattr(n, "image", None) and n.image.name)
            for l in m.node_tree.links:
                print("LINK", l.from_node.name, l.from_socket.name, "->", l.to_node.name, l.to_socket.name)
    bpy.ops.wm.save_as_mainfile(filepath=HD + r"\parts\Helmet\work\tripo_raw.blend")
    print("saved")
