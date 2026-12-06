"""Verify SM_Shield porpax fit against posed Idle F1 SK_Beowulf_Armor (read-only on assembly/)."""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import weapons_common as wc  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

PART = wc.HERO_DIR / "parts" / "Shield"
WORK = PART / "work"
SHIELD_BLEND = PART / "export" / "Shield.blend"
ASM_BLEND = wc.HERO_DIR / "assembly" / "Beowulf_assembled.blend"
SOCKETS_JSON = wc.HERO_DIR / "assembly" / "fbx" / "sockets_ue5.json"


def main() -> None:
    bpy.ops.wm.open_mainfile(filepath=str(ASM_BLEND))
    rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    arm = bpy.data.objects["SK_Beowulf_Armor"]
    body = bpy.data.objects["SK_Beowulf_Body"]
    old_sh = bpy.data.objects.get("SM_Beowulf_Shield")
    if old_sh:
        bpy.data.objects.remove(old_sh, do_unlink=True)

    # Append freshly built SM_Shield
    with bpy.data.libraries.load(str(SHIELD_BLEND), link=False) as (df, dt):
        dt.objects = ["SM_Shield"]
    sh = dt.objects[0]
    bpy.context.scene.collection.objects.link(sh)

    # Pose to Idle F1 and place SM_Shield onto Socket_HandL_Shield
    sock = json.loads(SOCKETS_JSON.read_text(encoding="utf-8"))["Socket_HandL_Shield"]
    fy = -Vector(sock["world_rest_fwd_b"]).normalized()
    fz = Vector(sock["world_rest_up_b"]).normalized()
    fx = fy.cross(fz).normalized()
    fy = fz.cross(fx).normalized()
    M_sock_rest = Matrix((
        (fx.x, fy.x, fz.x, sock["world_rest_pos_m"][0]),
        (fx.y, fy.y, fz.y, sock["world_rest_pos_m"][1]),
        (fx.z, fy.z, fz.z, sock["world_rest_pos_m"][2]),
        (0, 0, 0, 1),
    ))
    M_bone_rest = rig.matrix_world @ rig.data.bones["hand_l"].matrix_local
    M_rel = M_bone_rest.inverted() @ M_sock_rest
    rig.animation_data.action = bpy.data.actions.get("Anim_Beowulf_Idle")
    bpy.context.scene.frame_set(1)
    bpy.context.view_layer.update()
    M_sh_pose = (rig.matrix_world @ rig.pose.bones["hand_l"].matrix) @ M_rel
    sh.matrix_world = M_sh_pose
    bpy.context.view_layer.update()

    # Exact BVH overlap: new SM_Shield vs posed SK_Beowulf_Armor
    dg = bpy.context.evaluated_depsgraph_get()
    eo_a = arm.evaluated_get(dg)
    me_a = eo_a.to_mesh()
    bm_a = bmesh.new()
    bm_a.from_mesh(me_a)
    bmesh.ops.transform(bm_a, matrix=eo_a.matrix_world, verts=bm_a.verts)
    bvh_a = BVHTree.FromBMesh(bm_a)

    bm_s = bmesh.new()
    bm_s.from_mesh(sh.data)
    bmesh.ops.transform(bm_s, matrix=sh.matrix_world, verts=bm_s.verts)
    bvh_s = BVHTree.FromBMesh(bm_s)

    overlaps = bvh_s.overlap(bvh_a)

    # Signed clearance of porpax leather vertices (z > 0.12 in shield local) to deformed bracer
    inv_a = eo_a.matrix_world.inverted()
    min_d = 1e9
    arch_dists = []
    for v in sh.data.vertices:
        if v.co.z > 0.12 and v.co.x < -0.020:  # porpax arch vertices
            wp = sh.matrix_world @ v.co
            loc, nrm, idx, dist = bvh_a.find_nearest(wp)
            if loc is not None:
                sgn = (wp - loc).dot(nrm)
                min_d = min(min_d, sgn)
                if v.co.x < -0.045:
                    arch_dists.append(sgn)
    eo_a.to_mesh_clear()
    bm_a.free()
    bm_s.free()

    arch_dists.sort()
    rep = {
        "idle_shield_vs_armor_bvh_overlaps": len(overlaps),
        "porpax_min_signed_clearance_mm": round(min_d * 1000.0, 3),
        "porpax_arch_p10_clearance_mm": round(arch_dists[int(len(arch_dists) * 0.10)] * 1000.0, 3) if arch_dists else None,
        "porpax_arch_p50_clearance_mm": round(arch_dists[len(arch_dists) // 2] * 1000.0, 3) if arch_dists else None,
        "porpax_arch_p90_clearance_mm": round(arch_dists[int(len(arch_dists) * 0.90)] * 1000.0, 3) if arch_dists else None,
    }
    WORK.mkdir(parents=True, exist_ok=True)
    (WORK / "porpax_fit_report_v3.json").write_text(json.dumps(rep, indent=2), encoding="utf-8")
    print(f"=== [PORPAX FIT AUDIT] {rep} ===", flush=True)

    # Quick 2-view Cycles verification render of the posed bracer + porpax + grip!
    scene = bpy.context.scene
    wc.setup_cycles(scene, 32)
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 640
    scene.render.resolution_y = 640
    scene.render.image_settings.file_format = "PNG"
    # Ensure bright studio world & key light
    if scene.world is None:
        scene.world = bpy.data.worlds.new("W")
    scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.35, 0.38, 0.42, 1.0)
        bg.inputs[1].default_value = 1.4
    cam_d = bpy.data.cameras.new("PorpaxCam")
    cam_d.lens = 65.0
    cam = bpy.data.objects.new("PorpaxCam", cam_d)
    scene.collection.objects.link(cam)
    scene.camera = cam

    # Hide cloak during macro porpax verification so both side angles are unobstructed!
    for o in bpy.data.objects:
        if "Cloak" in o.name:
            o.hide_render = True
    tgt = M_sh_pose @ Vector((-0.090, 0.012, 0.155))
    views = [
        ("v1_side_rear", Vector((-0.44, -0.30, 0.04)), "V3 PORPAX FIT (Side-Rear View)"),
        ("v2_elbow_down", Vector((-0.44, 0.34, 0.22)), "V3 PORPAX FIT (Upper-Rivet 3/4 View)"),
    ]
    imgs = []
    with wc.GpuBakeSlot(worker_name="weapons", max_slots=2):
        for tag, off_loc, lbl in views:
            cam.location = M_sh_pose @ off_loc
            cam.rotation_euler = (tgt - cam.location).to_track_quat("-Z", "Y").to_euler()
            p = WORK / f"porpax_{tag}.png"
            scene.render.filepath = str(p)
            bpy.ops.render.render(write_still=True)
            imgs.append((p, lbl))

    sheet = Image.new("RGB", (640 * 2 + 24, 640 + 42), (18, 20, 26))
    d = ImageDraw.Draw(sheet)
    for i, (p, lbl) in enumerate(imgs):
        x0 = 8 + i * 648
        d.rectangle([x0, 8, x0 + 640, 38], fill=(32, 36, 46))
        d.text((x0 + 10, 14), f"{lbl} | overlaps={len(overlaps)} min={rep['porpax_min_signed_clearance_mm']}mm",
               fill=(235, 238, 245))
        sheet.paste(Image.open(p).convert("RGB"), (x0, 38))
    out_p = WORK / "porpax_fit_verify.png"
    sheet.save(out_p)
    print(f"=== [PORPAX VERIFY SHEET] {out_p} ===", flush=True)


if __name__ == "__main__":
    main()
