"""Helmet build stage A: fit HP onto frozen head, voxel remesh, QuadriFlow retopo, clearance fix, Dual-UV.
Run: blender --background --factory-startup --python-exit-code 1 --python build_lp.py -- [voxel_mm] [target_quads]
"""
import bpy, bmesh, sys, json, math, time
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HD = r"c:\Users\ren\WebstormProjects\unmached\unmached\art\experiments\beowulf-swarm"
WORK = HD + r"\parts\Helmet\work"
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
VOXEL = float(argv[0]) / 1000.0 if len(argv) > 0 else 0.0015
TARGET_QUADS = int(argv[1]) if len(argv) > 1 else 3750
# Fit chosen by fit_search.py grid (min clearance +1.1mm over Head_Layer_1, tight on Head_Layer_2)
FIT = dict(sx=0.31, sy=0.34, sz=0.27, ty=-0.0665, tz=1.6892)
t0 = time.time()

def log(*a):
    print(f"[{time.time()-t0:7.1f}s]", *a, flush=True)

bpy.ops.wm.open_mainfile(filepath=WORK + r"\tripo_raw.blend")
hp = [o for o in bpy.data.objects if o.type == "MESH"][0]
hp.name = "HP_Helmet"; hp.data.name = "HP_Helmet"
hp.scale = (FIT["sx"], FIT["sy"], FIT["sz"]); hp.location = (0.0, FIT["ty"], FIT["tz"])
bpy.context.view_layer.objects.active = hp
for o in bpy.data.objects: o.select_set(o == hp)
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
log("HP fitted", len(hp.data.polygons))

# --- voxel remesh copy (closed manifold solid) ---
lp_me = hp.data.copy(); lp_me.name = "SK_Helmet"
lp = bpy.data.objects.new("SK_Helmet", lp_me)
bpy.context.scene.collection.objects.link(lp)
lp_me.materials.clear()
for o in bpy.data.objects: o.select_set(o == lp)
bpy.context.view_layer.objects.active = lp
mod = lp.modifiers.new("Remesh", "REMESH")
mod.mode = "VOXEL"; mod.voxel_size = VOXEL; mod.adaptivity = 0.0; mod.use_smooth_shade = True
bpy.ops.object.modifier_apply(modifier=mod.name)
log("voxel remesh faces", len(lp.data.polygons))

# keep only the largest connected piece (drop floating voxel crumbs)
bm = bmesh.new(); bm.from_mesh(lp.data)
bm.verts.ensure_lookup_table()
seen = set(); islands = []
for v in bm.verts:
    if v.index in seen: continue
    stack = [v]; comp = []; seen.add(v.index)
    while stack:
        x = stack.pop(); comp.append(x)
        for e in x.link_edges:
            y = e.other_vert(x)
            if y.index not in seen:
                seen.add(y.index); stack.append(y)
    islands.append(comp)
islands.sort(key=len, reverse=True)
log("islands", [len(i) for i in islands[:8]])
drop = [v for comp in islands[1:] if len(comp) < 0.02 * len(islands[0]) for v in comp]
bmesh.ops.delete(bm, geom=drop, context="VERTS")
bm.to_mesh(lp.data); bm.free()

bm = bmesh.new(); bm.from_mesh(lp.data)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
log("nonmanifold verts", sum(1 for v in bm.verts if not v.is_manifold), "edges", sum(1 for e in bm.edges if not e.is_manifold))
bm.to_mesh(lp.data); bm.free()

def quadriflow():
    return bpy.ops.object.quadriflow_remesh(target_faces=TARGET_QUADS, use_mesh_symmetry=False, use_preserve_sharp=False,
                                            use_preserve_boundary=False, preserve_attributes=False, smooth_normals=False, seed=7)

# --- QuadriFlow retopology (fallback: split non-manifold verts, then collapse decimate) ---
r = quadriflow()
log("quadriflow", r, "faces", len(lp.data.polygons))
if "FINISHED" not in r:
    bm = bmesh.new(); bm.from_mesh(lp.data)
    bad = [v for v in bm.verts if not v.is_manifold]
    bmesh.ops.split_edges(bm, edges=list({e for v in bad for e in v.link_edges}))
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.is_manifold or v.is_boundary], context="VERTS")
    bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary], sides=0)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    log("after repair nonmanifold verts", sum(1 for v in bm.verts if not v.is_manifold))
    bm.to_mesh(lp.data); bm.free()
    r = quadriflow()
    log("quadriflow retry", r, "faces", len(lp.data.polygons))
    if "FINISHED" not in r:
        dm = lp.modifiers.new("Dec", "DECIMATE"); dm.ratio = (TARGET_QUADS * 2.0) / max(1, len(lp.data.polygons) * 2)
        bpy.ops.object.modifier_apply(modifier=dm.name)
        log("decimate fallback faces", len(lp.data.polygons))

# --- clearance fix against Head_Layer_1_HairHelm (+ soft target Head_Layer_2) ---
with bpy.data.libraries.load(HD + r"\contract\mannequin_canonical.blend", link=False) as (df, dt):
    dt.objects = ["Head_Layer_1_HairHelm"]
sh = dt.objects[0]
bm_s = bmesh.new(); bm_s.from_mesh(sh.data); bm_s.transform(sh.matrix_world); bm_s.normal_update()
bvh1 = BVHTree.FromBMesh(bm_s)
MARGIN = 0.0012
for it in range(3):
    moved = 0; worst = 0.0
    for v in lp.data.vertices:
        loc, nrm, _, d = bvh1.find_nearest(v.co)
        if loc is None or d > 0.06: continue
        s = (v.co - loc).dot(nrm)
        if s < MARGIN:
            worst = min(worst, s)
            v.co = v.co + nrm * (MARGIN - s); moved += 1
    log(f"clearance pass {it}: moved {moved}, worst {worst*1000:.2f}mm")
    if moved == 0: break
bpy.data.objects.remove(sh, do_unlink=True)

# --- cleanup: triangulate nothing; ensure no ngons, recalc normals outward ---
bm = bmesh.new(); bm.from_mesh(lp.data)
ngons = [f for f in bm.faces if len(f.verts) > 4]
if ngons: bmesh.ops.triangulate(bm, faces=ngons)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
nm = sum(1 for e in bm.edges if len(e.link_faces) > 2); bd = sum(1 for e in bm.edges if e.is_boundary)
tris = sum(len(f.verts) - 2 for f in bm.faces)
bm.to_mesh(lp.data); bm.free()
log(f"LP tris={tris} nm>2={nm} boundary={bd}")
for p in lp.data.polygons: p.use_smooth = True

# --- UVMap: smart project + pack ---
for o in bpy.data.objects: o.select_set(o == lp)
bpy.context.view_layer.objects.active = lp
while lp.data.uv_layers: lp.data.uv_layers.remove(lp.data.uv_layers[0])
lp.data.uv_layers.new(name="UVMap")
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="DESELECT")
bpy.ops.object.mode_set(mode="OBJECT")
# classify inner (head-facing, hidden) vs outer faces; inner islands get 0.6x texel density
P = Vector((0.0, -0.06, 1.80))
inner = [p.index for p in lp.data.polygons if p.normal.dot(p.center - P) < 0.0]
INNER_SET = set(inner)
log("inner faces", len(inner), "of", len(lp.data.polygons))
for sel_inner in (True, False):
    bpy.ops.object.mode_set(mode="OBJECT")
    for p in lp.data.polygons: p.select = ((p.index in INNER_SET) == sel_inner)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.004, area_weight=0.0, correct_aspect=True, scale_to_bounds=False)
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.select_all(action="SELECT")
bpy.ops.uv.average_islands_scale()
bpy.ops.object.mode_set(mode="OBJECT")
uvl = lp.data.uv_layers["UVMap"]
for p in lp.data.polygons:
    if p.index in INNER_SET:
        for li in p.loop_indices:
            uvl.data[li].uv = uvl.data[li].uv * 0.6
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.select_all(action="SELECT")
try:
    bpy.ops.uv.pack_islands(udim_source="CLOSEST_UDIM", rotate=True, rotate_method="ANY", scale=True, merge_overlap=False,
                            margin_method="FRACTION", margin=0.004, shape_method="CONCAVE")
except TypeError:
    bpy.ops.uv.pack_islands(rotate=True, margin=0.004)
bpy.ops.object.mode_set(mode="OBJECT")

# --- UVTile: same islands, real-meter scale (1 UV unit = 1 m) ---
me = lp.data
uv0 = me.uv_layers["UVMap"]
a3 = sum(p.area for p in me.polygons)
uvs = np.empty(len(me.loops) * 2, np.float32); uv0.data.foreach_get("uv", uvs); uvs = uvs.reshape(-1, 2)
auv = 0.0
for p in me.polygons:
    idx = list(p.loop_indices); pts = uvs[idx]
    auv += 0.5 * abs(np.dot(pts[:, 0], np.roll(pts[:, 1], -1)) - np.dot(pts[:, 1], np.roll(pts[:, 0], -1)))
k = math.sqrt(a3 / auv)
uvt = me.uv_layers.new(name="UVTile")
uvt.data.foreach_set("uv", (uvs * k).ravel())
me.uv_layers.active = uv0; uv0.active_render = True
log(f"UV area3d={a3:.4f}m2 uv_fill={auv:.3f} tile_k={k:.4f}")

# head bone vertex group for rigid_bone attachment
vg = lp.vertex_groups.new(name="head")
vg.add(list(range(len(me.vertices))), 1.0, "REPLACE")

bpy.ops.wm.save_as_mainfile(filepath=WORK + r"\helmet_bake_src.blend")
log("saved helmet_bake_src.blend")
