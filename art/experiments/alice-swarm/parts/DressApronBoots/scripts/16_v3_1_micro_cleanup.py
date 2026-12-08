"""
16_v3_1_micro_cleanup.py — Surgical V3.1 micro-cleanup on export/DressApronBoots.blend (#56).
Keeps ALL V3 textures, UVs, and materials 100% untouched. Fixes 2 tiny 2-3mm poke-through slivers:
  1. Removes/tucks white collar-lobe & strap sliver vertices peeking above the top ridge of both
     blue puff-sleeve shoulder caps (|x| > 0.108, z > 1.370).
  2. Pushes inner skirt lining strictly inward (-8mm across entire skirt cone z in [0.46, 1.05])
     AND eliminates any dark-blue backfacing/overlapping crease sliver triangles on the right-hip
     skirt beside SM_Alice_Scabbard (x < -0.10, -0.15 < y < 0.12, 0.58 < z < 1.03).
"""
import sys
import math
from pathlib import Path

ROOT = Path(r"C:\Users\ren\WebstormProjects\unmached\unmached")
SWARM_CORE = ROOT / "tools" / "art" / "modular-swarm"
if str(SWARM_CORE) not in sys.path:
    sys.path.insert(0, str(SWARM_CORE))

from core.env_bootstrap import bootstrap
bootstrap()

import bpy
import bmesh
import mathutils
from PIL import Image

from core.gpu_lock import GpuBakeSlot

HERO_DIR = ROOT / "art" / "experiments" / "alice-swarm"
MOD_DIR = HERO_DIR / "parts" / "DressApronBoots"
WORK_DIR = MOD_DIR / "work"
EXPORT_BLEND = MOD_DIR / "export" / "DressApronBoots.blend"
CONTRACT_BLEND = HERO_DIR / "contract" / "mannequin_canonical.blend"
BODYFACE_BLEND = HERO_DIR / "parts" / "BodyFace" / "export" / "BodyFace.blend"


def main():
    bpy.ops.wm.open_mainfile(filepath=str(EXPORT_BLEND))
    obj = bpy.data.objects["SK_Alice_DressApronBoots"]

    with bpy.data.libraries.load(str(CONTRACT_BLEND), link=False) as (df, dt):
        dt.objects = [n for n in df.objects if n == "Layer_1_Undercloth"]
    l1_obj = dt.objects[0]
    bpy.context.collection.objects.link(l1_obj)
    bvh_l1 = mathutils.bvhtree.BVHTree.FromObject(l1_obj, bpy.context.evaluated_depsgraph_get())

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bm.normal_update()
    uv_lay = bm.loops.layers.uv["UVMap"]

    # =========================================================================
    # FIX 1: REMOVE / TUCK SHOULDER-CAP WHITE CRESCENT SLIVERS (|x| > 0.105, z > 1.365)
    # =========================================================================
    # Identify any white Peter-Pan collar faces (Slot 0, u > 0.855, 0.50 < v < 0.75) extending out past
    # the front clavicle zone onto the shoulder crest (|x| > 0.088, z > 1.36) -> delete cleanly!
    collar_slivers = []
    for f in bm.faces:
        if f.material_index == 0:
            uv_c = sum((l[uv_lay].uv for l in f.loops), mathutils.Vector((0, 0))) / len(f.loops)
            if uv_c.x > 0.855 and 0.50 < uv_c.y < 0.75:
                c = f.calc_center_median()
                if abs(c.x) > 0.086 and c.z > 1.360:
                    collar_slivers.append(f)
    if collar_slivers:
        bmesh.ops.delete(bm, geom=collar_slivers, context="FACES")

    # Also tuck any remaining collar OR Slot 1 apron strap vertices in shoulder-cap zone (|x| > 0.100, z > 1.365)
    # strictly inward/downward -4.5mm so ZERO white sliver ever peeks over top of blue puff sleeves!
    tucked_white = 0
    for f in bm.faces:
        is_white_s0 = False
        if f.material_index == 0:
            uv_c = sum((l[uv_lay].uv for l in f.loops), mathutils.Vector((0, 0))) / len(f.loops)
            is_white_s0 = (uv_c.x > 0.855 and uv_c.y > 0.50)
        if f.material_index == 1 or is_white_s0:
            for v in f.verts:
                if abs(v.co.x) > 0.098 and v.co.z > 1.365:
                    # Drop Z -4.5mm and pull slightly inward toward midline X=0 so it stays strictly below blue shoulder cap!
                    t = min(1.0, (abs(v.co.x) - 0.098) / 0.030)
                    v.co.z -= 0.0055 * (0.4 + 0.6 * t)
                    v.co.x -= math.copysign(0.0040 * t, v.co.x)
                    loc1, nrm1, _, _ = bvh_l1.find_nearest(v.co)
                    if loc1 is not None and (v.co - loc1).dot(nrm1) < 0.0012:
                        v.co = loc1 + nrm1 * 0.0015
                    tucked_white += 1

    print(f"  [Fix1 ShoulderSlivers] Deleted {len(collar_slivers)} outer collar-tip faces, tucked {tucked_white} white shoulder verts!")

    # =========================================================================
    # FIX 2: PUSH INNER SKIRT LINING INWARD & ELIMINATE 2 DARK RIGHT-HIP FLECKS
    # =========================================================================
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bm.normal_update()

    # 2a. Find inner skirt lining component(s) & push strictly -8mm inward across full skirt cone!
    visited = set()
    lining_pushed = 0
    for f in bm.faces:
        if f.material_index != 0 or f.index in visited:
            continue
        q = [f]
        comp = []
        visited.add(f.index)
        while q:
            cur = q.pop()
            comp.append(cur)
            for e in cur.edges:
                for nf in e.link_faces:
                    if nf.material_index == 0 and nf.index not in visited:
                        visited.add(nf.index)
                        q.append(nf)
        if 60 < len(comp) < 400:
            zs = [v.co.z for cf in comp for v in cf.verts]
            if max(zs) < 0.96 and min(zs) < 0.54:
                vs = {v for cf in comp for v in cf.verts}
                for v in vs:
                    r = math.hypot(v.co.x, v.co.y)
                    if r > 0.05:
                        sc = max(0.05, r - 0.009) / r
                        v.co.x *= sc
                        v.co.y *= sc
                        loc1, nrm1, _, _ = bvh_l1.find_nearest(v.co)
                        if loc1 is not None and (v.co - loc1).dot(nrm1) < 0.0015:
                            v.co = loc1 + nrm1 * 0.0018
                        lining_pushed += 1

    # 2b. Check ALL Slot 0 faces on the right-hip skirt (x < -0.10, -0.16 < y < 0.13, 0.57 < z < 1.04)
    #     for ANY overlapping inner waist-band / folded backfacing triangles (the 2 tiny dark flecks in 05!)
    #     Specifically:
    #       - Our right-hip waist backing band (quads at UV ~ 0.199, 0.383, z in [0.94..1.06]) -> recess -4mm inward!
    #       - Any small triangle on right hip whose normal points inward/sideways (dot < 0.25) -> delete or flip!
    #       - Any overlapping border triangle of the mirrored right-hip skirt poking slightly behind an intact pleat!
    wb_recessed = 0
    sliver_del = []
    for f in bm.faces:
        if f.material_index != 0:
            continue
        c = f.calc_center_median()
        if c.x < -0.105 and -0.16 < c.y < 0.13 and 0.575 < c.z < 1.055:
            uv_c = sum((l[uv_lay].uv for l in f.loops), mathutils.Vector((0, 0))) / len(f.loops)
            # Recess waist backing band cleanly -4mm inward so its edges never poke through pleats!
            if abs(uv_c.x - 0.199) < 0.04 and abs(uv_c.y - 0.383) < 0.04 and c.z > 0.93:
                for v in f.verts:
                    r = math.hypot(v.co.x, v.co.y)
                    if r > 0.05:
                        sc = (r - 0.0045) / r
                        v.co.x *= sc
                        v.co.y *= sc
                        wb_recessed += 1
                continue
            rad = mathutils.Vector((c.x, c.y, 0.0))
            if rad.length > 0.12:
                dn = f.normal.dot(rad.normalized())
                if dn < 0.18:
                    # Small folded/backfacing crease sliver causing dark triangular fleck!
                    if f.calc_area() < 0.0012:
                        sliver_del.append(f)
                    else:
                        f.normal_flip()

    if sliver_del:
        bmesh.ops.delete(bm, geom=sliver_del, context="FACES")

    # Also check for any 2-layer overlap on right-hip outer skirt: if a face center has another outer face
    # within 3mm in front of it along radial_out AND its own verts are recessed < 2mm, push inner overlap -5mm inward!
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bm.normal_update()
    rhip_faces = [
        f for f in bm.faces
        if f.material_index == 0
        and f.calc_center_median().x < -0.11
        and -0.15 < f.calc_center_median().y < 0.12
        and 0.58 < f.calc_center_median().z < 1.03
    ]
    bvh_self = mathutils.bvhtree.BVHTree.FromBMesh(bm)
    overlap_pushed = 0
    for f in rhip_faces:
        c = f.calc_center_median()
        rad_dir = mathutils.Vector((c.x, c.y, 0.0)).normalized()
        # Cast ray outward from just outside face center: if we immediately hit another outer skirt face
        # within 6mm, this face is an overlapped under-layer seam flap -> recess it -6mm inward so it never z-fights!
        hit, _, hidx, dist = bvh_self.ray_cast(c + rad_dir * 0.0004, rad_dir, 0.007)
        if hit is not None and hidx != f.index and dist < 0.0065:
            for v in f.verts:
                r = math.hypot(v.co.x, v.co.y)
                if r > 0.05:
                    sc = (r - 0.0065) / r
                    v.co.x *= sc
                    v.co.y *= sc
                    overlap_pushed += 1

    print(
        f"  [Fix2 RightHipFlecks] Lining pushed={lining_pushed}, waist-band recessed={wb_recessed}, "
        f"dark slivers deleted={len(sliver_del)}, overlap seam verts recessed={overlap_pushed}!"
    )

    # Final global safety: 0 degen, 0 L1 penetration, exact Z_min = 0.0000
    degen = [f for f in bm.faces if f.calc_area() < 1e-10]
    if degen:
        bmesh.ops.delete(bm, geom=degen, context="FACES")
    for v in bm.verts:
        loc1, nrm1, _, _ = bvh_l1.find_nearest(v.co)
        if loc1 is not None and (v.co - loc1).dot(nrm1) < 0.0008:
            if v.co.z < 0.008:
                vxy = mathutils.Vector((nrm1.x, nrm1.y, 0.0))
                if vxy.length > 1e-4:
                    v.co += vxy.normalized() * (0.0015 - (v.co - loc1).dot(nrm1))
            else:
                v.co = loc1 + nrm1 * 0.0012
    z_min = min(v.co.z for v in bm.verts)
    if abs(z_min) > 1e-6:
        for v in bm.verts:
            if v.co.z < 0.004:
                v.co.z = max(0.0, v.co.z - z_min)

    bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()

    # Remove temporary L1 object & save cleanly
    m_l1 = l1_obj.data
    bpy.data.objects.remove(l1_obj, do_unlink=True)
    if m_l1 and m_l1.users == 0:
        bpy.data.meshes.remove(m_l1)

    n_tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    bpy.ops.wm.save_as_mainfile(filepath=str(EXPORT_BLEND))
    print(f"=== SAVED V3.1 CLEANUP {EXPORT_BLEND} (tris={n_tris}) ===")

    # Fast 2-panel verification macro of EXACTLY the 2 fixed zones (top shoulders bare + right-hip skirt!)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for dt in ("OPTIX", "CUDA", "NONE"):
        try:
            prefs.compute_device_type = dt
            prefs.get_devices()
            if any(d.type == dt for d in prefs.devices):
                for d in prefs.devices:
                    d.use = (d.type == dt)
                scene.cycles.device = "GPU"
                break
        except Exception:
            pass
    scene.cycles.samples = 48
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 800
    scene.render.resolution_y = 800
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"

    world = bpy.data.worlds.new("W")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.04, 0.045, 0.055, 1.0)
        bg.inputs["Strength"].default_value = 0.75
    for name, loc, rot, energy, sz in [
        ("Key", (1.6, -2.0, 2.2), (1.05, 0.0, 0.65), 260, 1.5),
        ("Fill", (-1.8, -1.6, 1.7), (1.2, 0.0, -0.75), 145, 2.0),
    ]:
        ld = bpy.data.lights.new(name, type="AREA"); ld.energy = energy; ld.size = sz
        lo = bpy.data.objects.new(name, ld); lo.location = loc; lo.rotation_euler = rot
        scene.collection.objects.link(lo)

    for bp, flt in [(EXPORT_BLEND, lambda n: n == "SK_Alice_DressApronBoots"), (BODYFACE_BLEND, lambda n: "Body" in n)]:
        with bpy.data.libraries.load(str(bp), link=False) as (df, dt):
            dt.objects = [n for n in df.objects if flt(n)]
        for o in dt.objects:
            if o: scene.collection.objects.link(o)

    cd = bpy.data.cameras.new("C"); cd.lens = 68
    co = bpy.data.objects.new("C", cd); scene.collection.objects.link(co); scene.camera = co

    def shoot(fname, loc, tgt):
        co.location = mathutils.Vector(loc)
        co.rotation_euler = (mathutils.Vector(tgt) - co.location).to_track_quat("-Z", "Y").to_euler()
        p = WORK_DIR / fname
        scene.render.filepath = str(p)
        bpy.ops.render.render(write_still=True)
        return p

    with GpuBakeSlot("dress-v31-verify", max_slots=2):
        p1 = shoot("v31_1_shoulders.png", (0.0, -0.95, 1.36), (0.0, 0.0, 1.32))
        p2 = shoot("v31_2_right_hip.png", (-0.98, -0.25, 0.80), (-0.16, 0.0, 0.74))

    sheet = Image.new("RGB", (1600, 800))
    sheet.paste(Image.open(str(p1)).convert("RGB"), (0, 0))
    sheet.paste(Image.open(str(p2)).convert("RGB"), (800, 0))
    out = WORK_DIR / "verify_v31_cleanup.png"
    sheet.save(str(out))
    print(f"=== SAVED V3.1 CHECK: {out} ===")


if __name__ == "__main__":
    main()
