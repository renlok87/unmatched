import bpy, bmesh, numpy as np, itertools, sys, json
from mathutils import Vector
from mathutils.bvhtree import BVHTree
HD = r"c:\Users\ren\WebstormProjects\unmached\unmached\art\experiments\beowulf-swarm"
bpy.ops.wm.open_mainfile(filepath=HD + r"\parts\Helmet\work\tripo_raw.blend")
o = [o for o in bpy.data.objects if o.type == "MESH"][0]
me = o.data
n = len(me.vertices)
co = np.empty(n * 3, np.float32); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)

def minz(mask):
    s = co[mask]
    return float(s[:, 2].min()) if len(s) else None
ax = np.abs(co[:, 0])
print("front rim |x| .06-.10 y<-.2 minz", minz((ax > .06) & (ax < .10) & (co[:, 1] < -.2)))
print("front rim |x| .10-.16 y<-.2 minz", minz((ax > .10) & (ax < .16) & (co[:, 1] < -.2)))
print("front rim |x| .16-.22 y<-.15 minz", minz((ax > .16) & (ax < .22) & (co[:, 1] < -.15)))
print("back rim |x|<.1 y>.25 minz", minz((ax < .1) & (co[:, 1] > .25)))
print("side-back |x|>.25 y>.2 minz", minz((ax > .25) & (co[:, 1] > .2)))
print("nasal |x|<.03 y<-.3 minz", minz((ax < .03) & (co[:, 1] < -.3)))
for zz in (0.42, 0.44, 0.46, 0.48):
    s = co[(np.abs(co[:, 2] - zz) < 0.004) & (ax < .2) & (co[:, 1] < 0)]
    print("front profile z", zz, "ymin", s[:, 1].min() if len(s) else None)

# load shells
with bpy.data.libraries.load(HD + r"\contract\mannequin_canonical.blend", link=False) as (df, dt):
    dt.objects = ["Head_Layer_1_HairHelm", "Head_Layer_2_HelmetInner"]
bv = {}
for ob in dt.objects:
    bm = bmesh.new(); bm.from_mesh(ob.data); bm.transform(ob.matrix_world); bm.normal_update()
    bv[ob.name] = BVHTree.FromBMesh(bm)

rng = np.random.default_rng(0)
sub = co[rng.choice(n, 60000, replace=False)]
ZR = float(sys.argv[sys.argv.index("--") + 1]) if "--" in sys.argv else 0.44
results = []
def evaluate(sx, sy, sz, ty, tz, full=False):
    P = sub * np.array([sx, sy, sz]) + np.array([0, ty, tz])
    d1 = []; d2 = []
    for p in P:
        v = Vector(p)
        l, nr, _, d = bv["Head_Layer_1_HairHelm"].find_nearest(v)
        d1.append((v - l).dot(nr) if l is not None else 9)
        l, nr, _, d = bv["Head_Layer_2_HelmetInner"].find_nearest(v)
        d2.append((v - l).dot(nr) if l is not None else 9)
    d1 = np.array(d1); d2 = np.array(d2)
    near = d2[(d2 > -0.02) & (d2 < 0.03)]
    return dict(min1_mm=round(float(d1.min()) * 1000, 2), n_in1=int((d1 < 0).sum()), n_in2=int((d2 < 0).sum()),
                p5_gap2_mm=round(float(np.percentile(d2[d2 > -1], 1)) * 1000, 2))

for sx, sy, sz in itertools.product((0.27, 0.29, 0.31), (0.32, 0.34, 0.36), (0.24, 0.27, 0.30)):
    tz = 1.808 - sz * ZR
    # center cavity: helmet cavity center y ~0.025 (normalized) -> head center at band ~ -0.058
    for ty in (-0.058 - 0.025 * sy - 0.006, -0.058 - 0.025 * sy, -0.058 - 0.025 * sy + 0.006):
        r = evaluate(sx, sy, sz, ty, tz)
        r.update(sx=sx, sy=sy, sz=sz, ty=round(ty, 4), tz=round(tz, 4))
        results.append(r)
        print(r, flush=True)
json.dump(results, open(HD + r"\parts\Helmet\work\fit_grid.json", "w"), indent=1)
