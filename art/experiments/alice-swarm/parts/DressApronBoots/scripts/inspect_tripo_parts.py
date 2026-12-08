"""Inspect alice_cloakless_armor_parts.glb vs mannequin_canonical.blend.

Checks exact part bounding boxes, textures, connected components, sleeve/leg axes
vs MetaHuman armature bones, and penetration against Mannequin_Body & Layer_1_Undercloth.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

PART_DIR = Path(__file__).resolve().parents[1]
HERO_DIR = PART_DIR.parents[1]
REPO = HERO_DIR.parents[2]
SWARM_ROOT = REPO / "tools" / "art" / "modular-swarm"
if str(SWARM_ROOT) not in sys.path:
    sys.path.insert(0, str(SWARM_ROOT))

from core.env_bootstrap import bootstrap  # noqa: E402
bootstrap()
from core.gpu_lock import GpuBakeSlot  # noqa: E402

CONTRACT = HERO_DIR / "contract"
TRIPO_GLB = HERO_DIR / "tripo_v4" / "alice_cloakless_armor_parts.glb"
ALIGN_JSON = HERO_DIR / "v4" / "v4_alignment_params.json"
WORK_DIR = PART_DIR / "work"

MAPPED_SLOTS = {
    "Slot0_Dress": ["tripo_part_1", "tripo_part_4", "tripo_part_5", "tripo_part_15", "tripo_part_12", "tripo_part_24", "tripo_part_27"],
    "Slot1_Apron": ["tripo_part_3", "tripo_part_17", "tripo_part_13", "tripo_part_14", "tripo_part_23", "tripo_part_30", "tripo_part_31"],
    "Slot2_Belt": ["tripo_part_11"],
    "Slot3_Boots": ["tripo_part_10", "tripo_part_18", "tripo_part_6", "tripo_part_16"],
    "Check_Other": ["tripo_part_7", "tripo_part_8", "tripo_part_9", "tripo_part_20", "tripo_part_21", "tripo_part_22", "tripo_part_25", "tripo_part_26", "tripo_part_28", "tripo_part_29"],
}


def world_bbox(obj: bpy.types.Object):
    pts = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    xs = [p.x for p in pts]
    ys = [p.y for p in pts]
    zs = [p.z for p in pts]
    mn = Vector((min(xs), min(ys), min(zs)))
    mx = Vector((max(xs), max(ys), max(zs)))
    return mn, mx, (mn + mx) * 0.5


def main() -> None:
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    align = json.loads(ALIGN_JSON.read_text(encoding="utf-8"))["cloakless_parts"]
    print("=== ALIGN PARAMS ===", align)

    bpy.ops.wm.open_mainfile(filepath=str(CONTRACT / "mannequin_canonical.blend"))
    print("=== MANNEQUIN OBJECTS ===")
    for o in bpy.data.objects:
        if o.type in ("MESH", "ARMATURE"):
            mn, mx, ctr = world_bbox(o)
            tris = sum(max(1, len(p.vertices) - 2) for p in o.data.polygons) if o.type == "MESH" else 0
            print(f"  {o.name} ({o.type}): tris={tris} min=({mn.x:.4f},{mn.y:.4f},{mn.z:.4f}) max=({mx.x:.4f},{mx.y:.4f},{mx.z:.4f})")

    arm = bpy.data.objects.get("ARM_Hero_Master")
    bone_info = {}
    if arm:
        print("=== KEY BONES (WORLD) ===")
        key_bones = [
            "pelvis", "spine_01", "spine_02", "spine_03", "spine_04", "spine_05", "neck_01", "head",
            "clavicle_l", "upperarm_l", "lowerarm_l", "hand_l",
            "clavicle_r", "upperarm_r", "lowerarm_r", "hand_r",
            "thigh_l", "calf_l", "foot_l", "ball_l",
            "thigh_r", "calf_r", "foot_r", "ball_r",
        ]
        for bn in key_bones:
            b = arm.data.bones.get(bn)
            if b:
                h = arm.matrix_world @ b.head_local
                t = arm.matrix_world @ b.tail_local
                bone_info[bn] = {"head": [round(h.x, 4), round(h.y, 4), round(h.z, 4)], "tail": [round(t.x, 4), round(t.y, 4), round(t.z, 4)]}
                print(f"  {bn:12s}: head=({h.x:+.4f},{h.y:+.4f},{h.z:+.4f}) tail=({t.x:+.4f},{t.y:+.4f},{t.z:+.4f})")

    # Import Tripo cloakless parts
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(TRIPO_GLB))
    imported = [o for o in bpy.data.objects if o not in before]
    tripo_meshes = [o for o in imported if o.type == "MESH"]
    print(f"=== IMPORTED {len(tripo_meshes)} TRIPO MESHES ===")

    # Bake parent transforms and align to MetaHuman using v4_alignment_params
    scale = float(align["scale"])
    sole_z = float(align["sole_z"])
    cx, cy = float(align["center_xy"][0]), float(align["center_xy"][1])

    # Clear parent keeping transform, then apply alignment transform
    for o in tripo_meshes:
        mw = o.matrix_world.copy()
        o.parent = None
        o.matrix_world = mw
        # Transform vertices into aligned world space directly for exact measurements
        bpy.context.view_layer.objects.active = o
        o.select_set(True)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    for o in tripo_meshes:
        o.select_set(False)

    # Now apply alignment: shift (-cx, -cy, -sole_z), then scale
    for o in tripo_meshes:
        me = o.data
        co = np.empty(len(me.vertices) * 3, dtype=np.float32)
        me.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        co[:, 0] = (co[:, 0] - cx) * scale
        co[:, 1] = (co[:, 1] - cy) * scale
        co[:, 2] = (co[:, 2] - sole_z) * scale
        me.vertices.foreach_set("co", co.ravel())
        me.update()

    # Check exact boot sole Z and X/Y centers after alignment
    report = {"bones": bone_info, "parts": {}, "materials": {}}
    man_body = bpy.data.objects.get("Mannequin_Body")
    clr_l1 = bpy.data.objects.get("Layer_1_Undercloth")

    def build_bvh(obj):
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        bm.transform(obj.matrix_world)
        bm.normal_update()
        bvh = BVHTree.FromBMesh(bm)
        bm.free()
        return bvh

    bvh_body = build_bvh(man_body) if man_body else None
    bvh_l1 = build_bvh(clr_l1) if clr_l1 else None

    print("=== PART DETAILS (ALIGNED TO METAHUMAN) ===")
    for slot_name, pnames in MAPPED_SLOTS.items():
        print(f"--- {slot_name} ---")
        for pn in pnames:
            o = bpy.data.objects.get(pn)
            if o is None:
                print(f"  MISSING: {pn}")
                continue
            mn, mx, ctr = world_bbox(o)
            sz = mx - mn
            tris = sum(max(1, len(p.vertices) - 2) for p in o.data.polygons)
            # Sample penetration on up to 8000 verts for speed
            verts = o.data.vertices
            step = max(1, len(verts) // 8000)
            pen_body = 0
            max_pen_body = 0.0
            pen_l1 = 0
            max_pen_l1 = 0.0
            for i in range(0, len(verts), step):
                wp = verts[i].co
                if bvh_body:
                    loc, nrm, _, dist = bvh_body.find_nearest(wp)
                    if loc and dist < 0.08:
                        s = (wp - loc).dot(nrm)
                        if s < 0:
                            pen_body += 1
                            max_pen_body = max(max_pen_body, -s)
                if bvh_l1:
                    loc, nrm, _, dist = bvh_l1.find_nearest(wp)
                    if loc and dist < 0.08:
                        s = (wp - loc).dot(nrm)
                        if s < 0:
                            pen_l1 += 1
                            max_pen_l1 = max(max_pen_l1, -s)

            # Inspect materials & textures
            mat_summary = []
            for m in o.data.materials:
                if not m or not m.use_nodes:
                    continue
                imgs = []
                for n in m.node_tree.nodes:
                    if n.type == "TEX_IMAGE" and n.image:
                        imgs.append(f"{n.image.name}({n.image.size[0]}x{n.image.size[1]},{n.image.colorspace_settings.name})")
                mat_summary.append(f"{m.name}:[{','.join(imgs)}]")

            info = {
                "slot": slot_name,
                "tris": tris,
                "verts": len(verts),
                "min": [round(mn.x, 4), round(mn.y, 4), round(mn.z, 4)],
                "max": [round(mx.x, 4), round(mx.y, 4), round(mx.z, 4)],
                "center": [round(ctr.x, 4), round(ctr.y, 4), round(ctr.z, 4)],
                "size": [round(sz.x, 4), round(sz.y, 4), round(sz.z, 4)],
                "pen_body_mm": round(max_pen_body * 1000, 2),
                "pen_l1_mm": round(max_pen_l1 * 1000, 2),
                "materials": mat_summary,
            }
            report["parts"][pn] = info
            print(
                f"  {pn:14s}: tris={tris:7d} X=[{mn.x:+.3f},{mx.x:+.3f}] Y=[{mn.y:+.3f},{mx.y:+.3f}] Z=[{mn.z:+.3f},{mx.z:+.3f}] "
                f"penBody={max_pen_body*1000:5.1f}mm penL1={max_pen_l1*1000:5.1f}mm"
            )
            if mat_summary:
                print(f"      mats: {mat_summary[0][:140]}")

    # Check all image textures packed in GLB
    print(f"=== PACKED IMAGES ({len(bpy.data.images)}) ===")
    for img in bpy.data.images:
        if img.size[0] > 0:
            print(f"  {img.name}: {img.size[0]}x{img.size[1]} cs={img.colorspace_settings.name}")

    # Check exact foot/ankle geometry of Mannequin_Body
    if man_body:
        co = np.empty(len(man_body.data.vertices) * 3, dtype=np.float32)
        man_body.data.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        print(f"=== MANNEQUIN_BODY Z_min={co[:,2].min():.5f}, Z_max={co[:,2].max():.5f} ===")
        # Left foot (X > 0, Z < 0.12)
        lf = co[(co[:, 0] > 0.02) & (co[:, 2] < 0.12)]
        rf = co[(co[:, 0] < -0.02) & (co[:, 2] < 0.12)]
        if len(lf) > 0:
            print(f"  MH Left Foot  (Z<0.12): X=[{lf[:,0].min():+.4f},{lf[:,0].max():+.4f}] ctr={lf[:,0].mean():+.4f} Y=[{lf[:,1].min():+.4f},{lf[:,1].max():+.4f}] Z_min={lf[:,2].min():+.4f}")
        if len(rf) > 0:
            print(f"  MH Right Foot (Z<0.12): X=[{rf[:,0].min():+.4f},{rf[:,0].max():+.4f}] ctr={rf[:,0].mean():+.4f} Y=[{rf[:,1].min():+.4f},{rf[:,1].max():+.4f}] Z_min={rf[:,2].min():+.4f}")
        # Calves (0.20 < Z < 0.45)
        lc = co[(co[:, 0] > 0.02) & (co[:, 2] > 0.20) & (co[:, 2] < 0.45)]
        rc = co[(co[:, 0] < -0.02) & (co[:, 2] > 0.20) & (co[:, 2] < 0.45)]
        if len(lc) > 0:
            print(f"  MH Left Calf  (0.20..0.45): X_ctr={lc[:,0].mean():+.4f} Y_ctr={lc[:,1].mean():+.4f} X=[{lc[:,0].min():+.4f},{lc[:,0].max():+.4f}]")
        if len(rc) > 0:
            print(f"  MH Right Calf (0.20..0.45): X_ctr={rc[:,0].mean():+.4f} Y_ctr={rc[:,1].mean():+.4f} X=[{rc[:,0].min():+.4f},{rc[:,0].max():+.4f}]")

    # Check Tripo belt part_11 for any side lumps (vial/scabbard?)
    belt = bpy.data.objects.get("tripo_part_11")
    if belt:
        co = np.empty(len(belt.data.vertices) * 3, dtype=np.float32)
        belt.data.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        print(f"=== BELT tripo_part_11 X_pcts: 1%={np.percentile(co[:,0],1):+.4f} 5%={np.percentile(co[:,0],5):+.4f} 50%={np.percentile(co[:,0],50):+.4f} 95%={np.percentile(co[:,0],95):+.4f} 99%={np.percentile(co[:,0],99):+.4f} ===")
        print(f"    BELT Y_pcts: 1%={np.percentile(co[:,1],1):+.4f} 50%={np.percentile(co[:,1],50):+.4f} 99%={np.percentile(co[:,1],99):+.4f}")
        print(f"    BELT Z_pcts: 1%={np.percentile(co[:,2],1):+.4f} 50%={np.percentile(co[:,2],50):+.4f} 99%={np.percentile(co[:,2],99):+.4f}")
        # Check vertices with X > 0.16 (left hip where vial sits)
        vial_zone = co[co[:, 0] > 0.145]
        print(f"    BELT verts with X > 0.145: {len(vial_zone)} / {len(co)}")
        if len(vial_zone) > 0:
            print(f"      vial_zone X=[{vial_zone[:,0].min():+.4f},{vial_zone[:,0].max():+.4f}] Y=[{vial_zone[:,1].min():+.4f},{vial_zone[:,1].max():+.4f}] Z=[{vial_zone[:,2].min():+.4f},{vial_zone[:,2].max():+.4f}]")

    (WORK_DIR / "inspect_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

    # Quick Cycles preview render of the 15 mapped parts vs Mannequin_Body (Front + Back + Belt/Vial check)
    for o in list(bpy.data.objects):
        if o.type == "MESH":
            o.hide_render = True
            o.hide_viewport = True

    keep_parts = []
    for k in ("Slot0_Dress", "Slot1_Apron", "Slot2_Belt", "Slot3_Boots"):
        keep_parts.extend(MAPPED_SLOTS[k])
    for pn in keep_parts:
        o = bpy.data.objects.get(pn)
        if o:
            o.hide_render = False
            o.hide_viewport = False
    if man_body:
        man_body.hide_render = False
        man_body.hide_viewport = False

    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for dt in ("OPTIX", "CUDA"):
            try:
                prefs.compute_device_type = dt
                prefs.get_devices()
                if any(d.type == dt for d in prefs.devices):
                    break
            except Exception:
                continue
        for d in prefs.devices:
            d.use = d.type != "CPU"
        scene.cycles.device = "GPU"
    except Exception:
        pass
    scene.cycles.samples = 24
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 768
    scene.render.resolution_y = 1024
    scene.render.image_settings.file_format = "PNG"

    w = bpy.data.worlds.new("InspWorld")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.12, 0.12, 0.14, 1.0)
    w.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.8
    scene.world = w

    for name, loc, tgt, energy in [
        ("Key", (0.8, -1.8, 2.2), (0, 0, 0.85), 220),
        ("BackKey", (-0.8, 1.8, 2.2), (0, 0, 0.85), 220),
    ]:
        ld = bpy.data.lights.new(name, type="AREA")
        ld.energy = energy
        ld.size = 1.4
        lo = bpy.data.objects.new(name, ld)
        scene.collection.objects.link(lo)
        lo.location = Vector(loc)
        lo.rotation_euler = (Vector(tgt) - lo.location).to_track_quat("-Z", "Y").to_euler()

    cd = bpy.data.cameras.new("Cam")
    cd.lens = 70.0
    cam = bpy.data.objects.new("Cam", cd)
    scene.collection.objects.link(cam)
    scene.camera = cam

    with GpuBakeSlot(worker_name="dress-garments-inspect", max_slots=2):
        # Front
        cam.location = Vector((0.0, -2.85, 0.86))
        cam.rotation_euler = (Vector((0.0, 0.0, 0.82)) - cam.location).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = str(WORK_DIR / "inspect_01_front.png")
        bpy.ops.render.render(write_still=True)

        # Back
        cam.location = Vector((0.0, 2.85, 0.86))
        cam.rotation_euler = (Vector((0.0, 0.0, 0.82)) - cam.location).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = str(WORK_DIR / "inspect_02_back.png")
        bpy.ops.render.render(write_still=True)

        # Belt closeup (front-left 3/4 to see if vial lump is on tripo_part_11)
        cam.location = Vector((0.65, -0.75, 1.05))
        cam.rotation_euler = (Vector((0.02, 0.0, 0.98)) - cam.location).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = str(WORK_DIR / "inspect_03_belt.png")
        bpy.ops.render.render(write_still=True)

    print("=== INSPECT DONE ===", flush=True)


if __name__ == "__main__":
    main()
