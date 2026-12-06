"""Inspect exact world-space profiles of Beowulf colliders, hair, and torc_tripo.glb."""
import json
from pathlib import Path
import bpy
from mathutils import Vector

HERO_DIR = Path("art/experiments/beowulf-swarm").resolve()

def load_mesh_objects(blend_path: Path):
    with bpy.data.libraries.load(str(blend_path), link=False) as (df, dt):
        dt.objects = list(df.objects)
    objs = []
    for o in dt.objects:
        if o is not None and o.type == "MESH":
            bpy.context.scene.collection.objects.link(o)
            objs.append(o)
    return objs

def bbox_world(obj):
    pts = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    bmin = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    bmax = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return bmin, bmax

bpy.ops.wm.read_factory_settings(use_empty=True)

# 1. Load Armor, BodyFace, HairUnderHelm, Helmet
armor_objs = load_mesh_objects(HERO_DIR / "parts/Armor/export/Armor.blend")
body_objs = load_mesh_objects(HERO_DIR / "parts/BodyFace/export/BodyFace.blend")
hair_objs = load_mesh_objects(HERO_DIR / "parts/HairUnderHelm/export/HairUnderHelm.blend")
helm_objs = load_mesh_objects(HERO_DIR / "parts/Helmet/export/Helmet.blend")

# Load Layer_1_Undercloth & Layer_4_OuterCloth from mannequin
with bpy.data.libraries.load(str(HERO_DIR / "contract/mannequin_canonical.blend"), link=False) as (df, dt):
    dt.objects = [n for n in df.objects if n in ("Layer_1_Undercloth", "Layer_2_Armor", "Layer_4_OuterCloth")]
shell_objs = [o for o in dt.objects if o is not None]
for o in shell_objs:
    bpy.context.scene.collection.objects.link(o)

print("=== OBJECT BOUNDING BOXES ===")
for group_name, objs in [("Armor", armor_objs), ("BodyFace", body_objs), ("HairUnderHelm", hair_objs), ("Helmet", helm_objs), ("Shells", shell_objs)]:
    for o in objs:
        bmin, bmax = bbox_world(o)
        print(f"  [{group_name}] {o.name}: verts={len(o.data.vertices)} polys={len(o.data.polygons)} "
              f"X=[{bmin.x:.4f},{bmax.x:.4f}] Y=[{bmin.y:.4f},{bmax.y:.4f}] Z=[{bmin.z:.4f},{bmax.z:.4f}]")

# 2. Sample SK_Armor + Mannequin_Body profiles at key Z slices
armor = next((o for o in armor_objs if o.name == "SK_Armor"), armor_objs[0])
hair = next((o for o in hair_objs if o.name == "SK_HairUnderHelm"), hair_objs[0])
body = next((o for o in body_objs if o.name == "Mannequin_Body"), body_objs[0])

def slice_profile(obj, z_levels, dz=0.025):
    mw = obj.matrix_world
    wvs = [mw @ v.co for v in obj.data.vertices]
    print(f"\n=== Z-SLICE PROFILE: {obj.name} ===")
    for z in z_levels:
        pts = [p for p in wvs if abs(p.z - z) <= dz]
        if not pts:
            print(f"  z={z:.2f}: (empty)")
            continue
        xs = [p.x for p in pts]
        ys = [p.y for p in pts]
        # Front (-Y) and Back (+Y) near center |x| < 0.12
        ctr = [p for p in pts if abs(p.x) < 0.12]
        y_front = min((p.y for p in ctr), default=min(ys))
        y_back = max((p.y for p in ctr), default=max(ys))
        # Outer shoulder/arm max Z or Y for |x| in [0.16, 0.34]
        sh = [p for p in pts if 0.14 <= abs(p.x) <= 0.34]
        sh_y_front = min((p.y for p in sh), default=0.0)
        sh_y_back = max((p.y for p in sh), default=0.0)
        print(f"  z={z:.2f}: X=[{min(xs):.3f},{max(xs):.3f}] ctrY=[{y_front:.3f},{y_back:.3f}] shY=[{sh_y_front:.3f},{sh_y_back:.3f}] (n={len(pts)})")

slice_profile(armor, [1.62, 1.58, 1.54, 1.50, 1.46, 1.42, 1.36, 1.28, 1.15, 1.00, 0.85, 0.70, 0.55, 0.40, 0.30])
slice_profile(body, [1.66, 1.62, 1.58, 1.54, 1.50, 1.44])

# HairUnderHelm beard (Y < -0.05) vs back hair (Y > 0.02)
mw_h = hair.matrix_world
hvs = [mw_h @ v.co for v in hair.data.vertices]
beard = [p for p in hvs if p.y < -0.04 and p.z < 1.72]
ponytail = [p for p in hvs if p.y > 0.02 and p.z < 1.72]
print("\n=== HAIR CLEARANCE ===")
if beard:
    print(f"  Beard (Y<-0.04, Z<1.72): X=[{min(p.x for p in beard):.4f},{max(p.x for p in beard):.4f}] "
          f"Y=[{min(p.y for p in beard):.4f},{max(p.y for p in beard):.4f}] "
          f"Z=[{min(p.z for p in beard):.4f},{max(p.z for p in beard):.4f}]")
    for z in [1.65, 1.60, 1.55, 1.50, 1.45, 1.40, 1.35]:
        bp = [p for p in beard if abs(p.z - z) <= 0.02]
        if bp:
            print(f"    beard z={z:.2f}: X=[{min(p.x for p in bp):.3f},{max(p.x for p in bp):.3f}] Y=[{min(p.y for p in bp):.3f},{max(p.y for p in bp):.3f}]")
if ponytail:
    print(f"  BackHair (Y>0.02, Z<1.72): X=[{min(p.x for p in ponytail):.4f},{max(p.x for p in ponytail):.4f}] "
          f"Y=[{min(p.y for p in ponytail):.4f},{max(p.y for p in ponytail):.4f}] "
          f"Z=[{min(p.z for p in ponytail):.4f},{max(p.z for p in ponytail):.4f}]")

# Shoulder top Z profile across X for Armor + Body
print("\n=== SHOULDER TOP Z PROFILE (Armor + Body combined) ===")
comb_vs = [armor.matrix_world @ v.co for v in armor.data.vertices] + [body.matrix_world @ v.co for v in body.data.vertices]
for x_abs in [0.06, 0.10, 0.14, 0.18, 0.22, 0.26, 0.30, 0.34, 0.38]:
    pts = [p for p in comb_vs if abs(abs(p.x) - x_abs) < 0.02 and p.z < 1.68 and p.z > 1.25]
    if pts:
        zmax = max(p.z for p in pts)
        top_pts = [p for p in pts if p.z >= zmax - 0.03]
        print(f"  |x|={x_abs:.2f}: maxZ={zmax:.4f} Y_at_top=[{min(p.y for p in top_pts):.3f},{max(p.y for p in top_pts):.3f}]")

# 3. Inspect torc_tripo.glb
bpy.ops.wm.read_factory_settings(use_empty=True)
torc_path = HERO_DIR / "parts/Cloak/source/torc_tripo.glb"
bpy.ops.import_scene.gltf(filepath=str(torc_path))
print("\n=== TORC_TRIPO.GLB ===")
for o in bpy.data.objects:
    if o.type == "MESH":
        bmin, bmax = bbox_world(o)
        dims = bmax - bmin
        print(f"  {o.name}: verts={len(o.data.vertices)} polys={len(o.data.polygons)} "
              f"X=[{bmin.x:.4f},{bmax.x:.4f}] Y=[{bmin.y:.4f},{bmax.y:.4f}] Z=[{bmin.z:.4f},{bmax.z:.4f}] "
              f"dims=({dims.x:.4f},{dims.y:.4f},{dims.z:.4f}) uv={len(o.data.uv_layers)} mats={[m.name for m in o.data.materials]}")
        for mat in o.data.materials:
            if mat and mat.use_nodes:
                imgs = [n.image.name + f" ({n.image.size[0]}x{n.image.size[1]})" for n in mat.node_tree.nodes if n.type == "TEX_IMAGE" and n.image]
                print(f"    mat {mat.name}: images={imgs}")
