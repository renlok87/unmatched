import bpy
import numpy as np
b = bpy.data.objects["Mannequin_Body"]
co = np.array([v.co for v in b.data.vertices])
ec = np.array([0.03037, -0.13378, 1.78671])
rel = co - ec
r_xz = np.hypot(rel[:, 0], rel[:, 2])
sel = (r_xz < 0.016) & (rel[:, 1] < 0)
print("FRONT verts near eye_l within 16mm radial:", sel.sum())
for rr in np.arange(0.0, 0.017, 0.002):
    s = sel & (r_xz >= rr) & (r_xz < rr + 0.002)
    if s.any():
        print("  r %.3f-%.3f n=%d  y_min=%.4f y_max=%.4f" % (rr, rr + 0.002, s.sum(), rel[s, 1].min(), rel[s, 1].max()))
# Eyeball front at rel y=-0.0139. If skin verts exist at r<0.008 in front, eye is covered.
# Face groups / vertex groups that might be "helper" or eyelid
print("VGROUPS", [g.name for g in b.vertex_groups][:80])
# edges count with 1 face any?
import bmesh
bm = bmesh.new(); bm.from_mesh(b.data)
print("edges", len(bm.edges), "boundary", sum(1 for e in bm.edges if e.is_boundary), "nonmanifold", sum(1 for e in bm.edges if not e.is_manifold))
print("polys sizes", np.bincount([len(f.verts) for f in bm.faces]))
