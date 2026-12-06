import bpy, json
from mathutils import Vector
p = r"c:\Users\ren\WebstormProjects\unmached\unmached\art\experiments\beowulf-swarm\contract\mannequin_canonical.blend"
bpy.ops.wm.open_mainfile(filepath=p)
out = {}
for o in bpy.data.objects:
    d = {"type": o.type, "parent": o.parent.name if o.parent else None}
    if o.type == "MESH":
        me = o.data
        ws = [o.matrix_world @ v.co for v in me.vertices]
        d["verts"] = len(me.vertices); d["polys"] = len(me.polygons)
        d["tris"] = sum(len(p.vertices) - 2 for p in me.polygons)
        d["min"] = [round(min(w[i] for w in ws), 4) for i in range(3)]
        d["max"] = [round(max(w[i] for w in ws), 4) for i in range(3)]
        d["vgroups"] = [g.name for g in o.vertex_groups]
        d["uv"] = [u.name for u in me.uv_layers]
        d["mods"] = [m.type for m in o.modifiers]
    if o.type == "ARMATURE":
        d["bones"] = [b.name for b in o.data.bones][:200]
    out[o.name] = d
out["collections"] = {c.name: [o.name for o in c.objects] for c in bpy.data.collections}
import os
op = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "work", "mannequin_inspect.json")
open(op, "w").write(json.dumps(out, indent=1))
for k, v in out.items():
    if isinstance(v, dict) and "bones" in v:
        v = dict(v); v["bones"] = len(v["bones"])
    print("INFO", k, v)
