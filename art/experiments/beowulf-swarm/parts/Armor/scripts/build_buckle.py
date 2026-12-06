"""Retopo + bake the Tripo H3.5 Norse sun-wheel buckle (Beowulf Armor worker).

1. Opens work/buckle_high.blend (5M-face Tripo sculpt + 8K/4K PBR, packed).
2. Detects the carved front (vs the flat back), re-frames the sculpt to real scale:
   diameter 0.115 m, thickness squashed to 65%, front facing -Y, centre at origin, back plane at y = 0.
3. Builds a clean quad-dominant polar low-poly (~1.0k tris) that follows the big relief forms
   (beaded rim, wheel ring, spokes, boss) by multi-sample ray projection onto the sculpt.
4. Bakes 4K Normal (OpenGL) / AO / BaseColor / Roughness from the sculpt (Cycles OptiX, GpuBakeSlot).
5. Saves work/buckle_low.blend (object Buckle_Low) + textures/T_Buckle_*.png.
"""
from __future__ import annotations

import math
import statistics
import sys
import time
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

REPO = Path(__file__).resolve().parents[6]
PART = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tools/art/modular-swarm"))
from core.gpu_lock import GpuBakeSlot  # noqa: E402

DIAM = 0.115
SQUASH = 0.65
SEG = 40
RINGS = 10
BAKE_RES = 4096

t0 = time.time()
bpy.ops.wm.open_mainfile(filepath=str(PART / "work" / "buckle_high.blend"))
hi = next(o for o in bpy.data.objects if o.type == "MESH")
hi.name = "Buckle_High"
me = hi.data
me.transform(hi.matrix_world)
hi.matrix_world = Matrix.Identity(4)
print("INFO hi verts", len(me.vertices))

# bounds
import numpy as np  # noqa: E402
def get_co():
    flat = np.empty(len(me.vertices) * 3, dtype=np.float32)
    me.vertices.foreach_get("co", flat)
    return flat.reshape(-1, 3)


co = get_co()
mn, mx = co.min(0), co.max(0)
ctr = (mn + mx) * 0.5
print("INFO bounds", mn, mx)
# front detection: the flat back has a large share of vertices pinned at one Y extreme
ys = co[:, 1]
span = mx[1] - mn[1]
near_max = float(np.mean(ys > mx[1] - span * 0.04))
near_min = float(np.mean(ys < mn[1] + span * 0.04))
front_is_neg = near_max > near_min  # flat back at +Y => front at -Y
print("INFO near_max", near_max, "near_min", near_min, "front_is_neg", front_is_neg)

s = DIAM / float(max(mx[0] - mn[0], mx[2] - mn[2]))
M = Matrix.Translation((-ctr[0], -ctr[1], -ctr[2]))
if not front_is_neg:
    M = Matrix.Rotation(math.pi, 4, "Z") @ M
M = Matrix.Diagonal((s, s * SQUASH, s, 1.0)) @ M
me.transform(M)
co = get_co()
mn, mx = co.min(0), co.max(0)
me.transform(Matrix.Translation((0, -float(mx[1]), 0)))  # back plane at y=0
me.update()
co = get_co()
mn, mx = co.min(0), co.max(0)
print("INFO reframed bounds", mn, mx, "sec", round(time.time() - t0, 1))
R = float(max(mx[0], -mn[0], mx[2], -mn[2]))

dg = bpy.context.evaluated_depsgraph_get()
hi_eval = hi.evaluated_get(dg)


def front_y(x: float, z: float, rad: float = 0.0012) -> float | None:
    hits = []
    for dx, dz in ((0, 0), (rad, 0), (-rad, 0), (0, rad), (0, -rad)):
        ok, loc, nrm, idx = hi_eval.ray_cast(Vector((x + dx, -0.2, z + dz)), Vector((0, 1, 0)), distance=0.5)
        if ok:
            hits.append(loc.y)
    if not hits:
        return None
    return statistics.median(hits)


# ---------------------------------------------------------------- low poly
bm = bmesh.new()
uvl = bm.loops.layers.uv.new("UVMap")
r_edge = R * 0.992
radii = [r_edge * (k / RINGS) ** 0.9 for k in range(1, RINGS + 1)]
center_y = front_y(0.0, 0.0) or float(mn[1])
c_v = bm.verts.new((0.0, center_y, 0.0))
rings = []
for r in radii:
    ring = []
    for j in range(SEG):
        a = 2 * math.pi * j / SEG
        x, z = r * math.cos(a), r * math.sin(a)
        y = front_y(x, z)
        if y is None:
            y = float(mn[1]) * 0.3
        ring.append(bm.verts.new((x, y, z)))
    rings.append(ring)
# side wall: front edge ring -> mid -> back edge (y=0)
edge_front = rings[-1]
mid = [bm.verts.new((v.co.x * 1.003, v.co.y * 0.5, v.co.z * 1.003)) for v in edge_front]
back_edge = [bm.verts.new((v.co.x * 0.995, 0.0, v.co.z * 0.995)) for v in edge_front]
back_in = [bm.verts.new((v.co.x * 0.55, 0.0, v.co.z * 0.55)) for v in edge_front]
back_c = bm.verts.new((0.0, 0.0, 0.0))


def uv_front(v):
    return (0.5 + v.co.x / (2 * R) * 0.90, 0.5 + v.co.z / (2 * R) * 0.90)


def add_face(vs, uvs):
    f = bm.faces.new(vs)
    for l, uv in zip(f.loops, uvs):
        l[uvl].uv = uv
    return f


# front: centre fan + quad rings (front faces -Y => winding so normal points -Y)
for j in range(SEG):
    j2 = (j + 1) % SEG
    vs = [c_v, rings[0][j2], rings[0][j]]
    add_face(vs, [uv_front(v) for v in vs])
for k in range(RINGS - 1):
    for j in range(SEG):
        j2 = (j + 1) % SEG
        vs = [rings[k][j], rings[k][j2], rings[k + 1][j2], rings[k + 1][j]]
        vs = vs[::-1]
        add_face(vs, [uv_front(v) for v in vs])
# side wall uv: strip along bottom margin of the atlas (u along circumference)
circ = 2 * math.pi * r_edge
for j in range(SEG):
    j2 = (j + 1) % SEG
    u0, u1 = 0.03 + 0.94 * j / SEG, 0.03 + 0.94 * (j + 1) / SEG
    for (ra, rb, va, vb) in ((edge_front, mid, 0.034, 0.022), (mid, back_edge, 0.022, 0.006)):
        vs = [ra[j], ra[j2], rb[j2], rb[j]]
        add_face(vs[::-1], [(u0, va), (u1, va), (u1, vb), (u0, vb)][::-1])
# back: small disc in the top-left corner of the atlas


def uv_back(v):
    return (0.075 + v.co.x / R * 0.065, 0.925 + v.co.z / R * 0.065)


for j in range(SEG):
    j2 = (j + 1) % SEG
    vs = [back_edge[j], back_edge[j2], back_in[j2], back_in[j]]
    add_face(vs, [uv_back(v) for v in vs])
    vs = [back_in[j], back_in[j2], back_c]
    add_face(vs, [uv_back(v) for v in vs])
bm.normal_update()
# make sure front normals face -Y
front_faces = [f for f in bm.faces if f.calc_center_median().y < -0.002 and abs(f.normal.y) > 0.5]
if front_faces and sum(f.normal.y for f in front_faces) > 0:
    bmesh.ops.reverse_faces(bm, faces=list(bm.faces))
bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
lo_me = bpy.data.meshes.new("Buckle_Low")
bm.to_mesh(lo_me)
bm.free()
lo = bpy.data.objects.new("Buckle_Low", lo_me)
bpy.context.scene.collection.objects.link(lo)
ntris = sum(len(p.vertices) - 2 for p in lo_me.polygons)
print("INFO low faces", len(lo_me.polygons), "tris", ntris)

# ---------------------------------------------------------------- bake
mat = bpy.data.materials.new("MAT_Gold_Norse_Buckle")
mat.use_nodes = True
lo_me.materials.append(mat)
nt = mat.node_tree
imgs = {}
for key, cs in (("Normal_GL", "Non-Color"), ("AO", "Non-Color"), ("BaseColor", "sRGB"), ("Roughness", "Non-Color")):
    im = bpy.data.images.new(f"T_Buckle_{key}", BAKE_RES, BAKE_RES, alpha=False, float_buffer=False)
    im.colorspace_settings.name = cs
    imgs[key] = im
tex = nt.nodes.new("ShaderNodeTexImage")
nt.nodes.active = tex

sc = bpy.context.scene
sc.render.engine = "CYCLES"
prefs = bpy.context.preferences.addons["cycles"].preferences
try:
    prefs.compute_device_type = "OPTIX"
    prefs.get_devices()
    for d in prefs.devices:
        d.use = True
    sc.cycles.device = "GPU"
except Exception as e:  # noqa: BLE001
    print("INFO gpu setup failed", e)
sc.cycles.samples = 64
bk = sc.render.bake
bk.use_selected_to_active = True
bk.cage_extrusion = 0.004
bk.max_ray_distance = 0.012
bk.margin = 16
for o in sc.objects:
    o.select_set(False)
hi.select_set(True)
lo.select_set(True)
bpy.context.view_layer.objects.active = lo

passes = [
    ("Normal_GL", "NORMAL", {}),
    ("BaseColor", "DIFFUSE", {"pass_filter": {"COLOR"}}),
    ("Roughness", "ROUGHNESS", {}),
    ("AO", "AO", {}),
]
with GpuBakeSlot(worker_name="armor", max_slots=2):
    for key, btype, kw in passes:
        tex.image = imgs[key]
        tb = time.time()
        if btype == "AO":
            sc.cycles.samples = 128
        bpy.ops.object.bake(type=btype, **kw)
        print("INFO baked", key, round(time.time() - tb, 1), "s")

tex_dir = PART / "textures"
tex_dir.mkdir(exist_ok=True)
for key, im in imgs.items():
    p = tex_dir / f"T_Buckle_{key}.png"
    im.filepath_raw = str(p)
    im.file_format = "PNG"
    im.save()
    print("INFO saved", p)

# keep only the low in its own file
bpy.data.objects.remove(hi, do_unlink=True)
for m in list(bpy.data.meshes):
    if m.users == 0:
        bpy.data.meshes.remove(m)
for im in list(bpy.data.images):
    if im.name.startswith("T_Buckle_"):
        continue
    bpy.data.images.remove(im)
bpy.ops.wm.save_as_mainfile(filepath=str(PART / "work" / "buckle_low.blend"))
print("INFO done", round(time.time() - t0, 1))
