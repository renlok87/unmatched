import bpy, bmesh
import numpy as np
from mathutils import Vector
dg = bpy.context.evaluated_depsgraph_get()
for n in ("Mannequin_Eye_L", "Mannequin_Eye_R"):
    o = bpy.data.objects[n]
    print("EYE", n, "loc", tuple(o.location), "mods", [(m.type, getattr(m, 'object', None) and m.object.name) for m in o.modifiers], "vg", [g.name for g in o.vertex_groups])
    co = np.array([o.matrix_world @ v.co for v in o.data.vertices])
    c = co.mean(axis=0)
    d = np.linalg.norm(co - c, axis=1)
    print("  center", c.round(5), "dist min/max", d.min().round(5), d.max().round(5), "hist", np.histogram(d, bins=8)[0])
    bm = bmesh.new(); bm.from_mesh(o.data)
    islands = 0
    seen = set()
    for v in bm.verts:
        if v.index in seen: continue
        islands += 1
        stack = [v]
        while stack:
            x = stack.pop()
            if x.index in seen: continue
            seen.add(x.index)
            stack.extend(e.other_vert(x) for e in x.link_edges)
    print("  islands", islands, "miny vert", co[co[:,1].argmin()].round(5))
    uv = o.data.uv_layers[0].data
    uvs = np.array([l.uv for l in uv])
    print("  uv range", uvs.min(axis=0).round(3), uvs.max(axis=0).round(3))
b = bpy.data.objects["Mannequin_Body"]
uvs = np.array([l.uv for l in b.data.uv_layers["UVMap"].data])
print("BODY uv range", uvs.min(axis=0).round(3), uvs.max(axis=0).round(3))
print("BODY parent type", b.parent_type, "mw translation", tuple(b.matrix_world.translation))
# face verts near mouth: is there a mouth hole / eye holes?
co = np.array([b.matrix_world @ v.co for v in b.data.vertices])
for nm, p in (("eye_l", (0.03037, -0.13366, 1.78671)), ("mouth", (0, -0.1605, 1.7145)), ("nose", (0, -0.18076, 1.74383)), ("chin", (0, -0.1567, 1.6835))):
    d = np.linalg.norm(co - np.array(p), axis=1)
    i = d.argmin()
    print("NEAR", nm, co[i].round(4), round(float(d[i]), 4))
# front-most surface profile along midline x~0
mid = co[np.abs(co[:, 0]) < 0.003]
mid = mid[(mid[:, 2] > 1.62) & (mid[:, 2] < 1.95) & (mid[:, 1] < -0.06)]
for z in np.arange(1.66, 1.92, 0.01):
    s = mid[np.abs(mid[:, 2] - z) < 0.005]
    if len(s): print("MID z=%.2f ymin=%.4f" % (z, s[:, 1].min()))
# eye opening extents on body (open border edges near eye)
bm = bmesh.new(); bm.from_mesh(b.data)
bv = [b.matrix_world @ e.verts[0].co for e in bm.edges if len(e.link_faces) == 1]
bv = np.array(bv)
print("BORDER verts", len(bv))
if len(bv):
    for nm, sel in (("eyeL", (bv[:, 0] > 0.005) & (bv[:, 2] > 1.76) & (bv[:, 2] < 1.81)), ("mouth", (np.abs(bv[:, 0]) < 0.03) & (bv[:, 2] > 1.70) & (bv[:, 2] < 1.73))):
        s = bv[sel]
        if len(s): print("  ", nm, len(s), "x", s[:, 0].min().round(4), s[:, 0].max().round(4), "z", s[:, 2].min().round(4), s[:, 2].max().round(4), "y", s[:, 1].min().round(4))
