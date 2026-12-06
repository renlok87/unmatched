import bpy, numpy as np
HD = r"c:\Users\ren\WebstormProjects\unmached\unmached\art\experiments\beowulf-swarm"
bpy.ops.wm.open_mainfile(filepath=HD + r"\parts\Helmet\work\tripo_raw.blend")
o = [o for o in bpy.data.objects if o.type == "MESH"][0]
me = o.data
n = len(me.vertices)
co = np.empty(n * 3, np.float32); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
print("centroid", co.mean(0))
for z in np.arange(0.0, 1.01, 0.05):
    s = co[np.abs(co[:, 2] - z) < 0.006]
    if not len(s):
        print(f"z={z:.2f} none"); continue
    c = s[np.abs(s[:, 0]) < 0.02]
    sx = s[np.abs(s[:, 1]) < 0.02]
    line = f"z={z:.2f} n={len(s)} x[{s[:,0].min():.3f},{s[:,0].max():.3f}] y[{s[:,1].min():.3f},{s[:,1].max():.3f}]"
    if len(c):
        ys = np.sort(c[:, 1])
        # gaps along y at x~0 (wall layers)
        gaps = np.where(np.diff(ys) > 0.01)[0]
        line += f" | x0 y-layers: " + ",".join(f"[{ys[a]:.3f}]" for a in [0] + list(gaps) + list(gaps + 1) + [len(ys) - 1])
    if len(sx):
        xs = np.sort(sx[:, 0]); gaps = np.where(np.diff(xs) > 0.01)[0]
        line += f" | y0 x-layers: " + ",".join(f"[{xs[a]:.3f}]" for a in sorted(set([0] + list(gaps) + list(gaps + 1) + [len(xs) - 1])))
    print(line)
# manifold check
import bmesh
bm = bmesh.new(); bm.from_mesh(me)
nm = sum(1 for e in bm.edges if not e.is_manifold)
bd = sum(1 for e in bm.edges if e.is_boundary)
print("nonmanifold", nm, "boundary", bd, "islands?")
