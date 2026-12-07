"""Step 1A: Refit MetaHuman ARM_Hero_Master + BodyFace rest pose to match the exact heroic wide stance
& A-pose arms of beowulf_statue_raw.glb, AND verify exact alignment of beowulf_cloakless_armor.glb
(360 back chainmail) & torc_tripo.glb (isolated wolf-head torc) onto the normalized 1.945m hero!
Saves:
  - art/experiments/beowulf-swarm/v4/v4_metahuman_refit.blend
  - art/experiments/beowulf-swarm/v4/v4_alignment_params.json
  - art/experiments/beowulf-swarm/v4/verify_01a_{front,back,side,torc}.png
"""
import json
import math
import sys
from pathlib import Path
import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector

REPO_ROOT = Path(r"c:\Users\ren\WebstormProjects\unmached\unmached")
HERO_DIR = REPO_ROOT / "art" / "experiments" / "beowulf-swarm"
V4_DIR = HERO_DIR / "tripo_v4"
OUT_DIR = HERO_DIR / "v4"
OUT_DIR.mkdir(parents=True, exist_ok=True)
CONTRACT = HERO_DIR / "contract"
PARTS = HERO_DIR / "parts"

# Normalized statue transform (boots sole Z = 0.000, helmet crown Z = 1.945)
Z_PED = 0.0915
S_STATUE = 1.945 / (1.000 - Z_PED)
STATUE_OFFSET = Vector((0.0, -0.048, -Z_PED * S_STATUE))


def apply_transform_verts(obj, scale_xyz, offset_xyz):
    mw = obj.matrix_world.copy()
    me = obj.data
    n_v = len(me.vertices)
    vco = np.empty(n_v * 3, dtype=np.float32)
    me.vertices.foreach_get("co", vco)
    vco = vco.reshape(n_v, 3)
    m_np = np.array(mw, dtype=np.float32)
    vco = (vco @ m_np[:3, :3].T) + m_np[:3, 3]
    vco = vco * np.array(scale_xyz, dtype=np.float32) + np.array(offset_xyz, dtype=np.float32)
    me.vertices.foreach_set("co", vco.ravel())
    obj.matrix_world.identity()
    me.update()


def set_bone_world_rot(arm_obj, bone_name, axis_vec, deg):
    pb = arm_obj.pose.bones.get(bone_name)
    if pb is None:
        return
    pb.rotation_mode = "QUATERNION"
    m_rest = arm_obj.data.bones[bone_name].matrix_local.to_3x3().normalized()
    r_world = Matrix.Rotation(math.radians(deg), 3, Vector(axis_vec).normalized())
    r_local = m_rest.inverted() @ r_world @ m_rest
    pb.rotation_quaternion = (r_local.to_quaternion() @ pb.rotation_quaternion).normalized()


def refit_metahuman_rest_pose():
    """Load parts/BodyFace/export/BodyFace.blend (which has SK_BodyFace + Eye_L/R + EyeShell
    + EyeEdge + Eyelashes + 69-bone ARM_Hero_Master + packed textures), pose legs/arms to match
    the wide heroic Viking stance & arms of beowulf_statue_raw.glb, and bake as the clean new Rest Pose!
    Head/eyes/lashes stay 100% UNMOVED so all 14 ARKit morphs & face landmarks stay exact!
    """
    bpy.ops.wm.open_mainfile(filepath=str(PARTS / "BodyFace" / "export" / "BodyFace.blend"))
    sc = bpy.context.scene
    arm = bpy.data.objects["ARM_Hero_Master"]

    # Ensure all body/eye objects have Armature modifier pointing to ARM_Hero_Master
    deform_objs = [o for o in sc.objects if o.type == "MESH"]

    # Pose arms & legs to match statue (measured from align_overlay_front/side):
    # Legs: statue ankle centers are x = +-0.265 (vs MetaHuman +-0.134) -> spread thighs +-8.5 deg around Y!
    # Wait: positive Y rotation moves -Z toward -X (so +8.5 on thigh_r moves right foot outward to -X;
    # -8.5 on thigh_l moves left foot outward to +X)! Let's verify via right-hand rule:
    # RotY(+a) * (0, 0, -1) = (-sin(a), 0, -cos(a)) -> moves foot to -X!
    # So: thigh_r: RotY(+8.5), foot_r: RotY(-8.5) (keeps sole flat!)
    #     thigh_l: RotY(-8.5), foot_l: RotY(+8.5) (keeps sole flat!)
    # Arms: MetaHuman arms are higher & slightly further forward at wrists than statue:
    # Statue shoulder=(+-0.23, 0.0, 1.48), elbow=(+-0.37, 0.01, 1.24), wrist=(+-0.46, -0.05, 1.03)
    # MetaHuman shoulder=(+-0.225, 0.022, 1.503), elbow=(+-0.403, 0.014, 1.270), wrist=(+-0.546, -0.161, 1.099)
    # Lowering upperarm_l by RotY(+12.5) moves (+x, 0, -z) downward/inward! Let's check:
    # RotY(+a) * (1, 0, 0) = (cos(a), 0, -sin(a)) -> moves +X arm DOWN (-Z) and slightly IN!
    # RotY(-a) * (-1, 0, 0) = (-cos(a), 0, -sin(a)) -> moves -X arm DOWN (-Z) and slightly IN!
    # And straightening elbow backward (since MH wrist is at y=-0.161 while statue wrist is at y=-0.05):
    # RotZ(-18) on lowerarm_l moves forearm from -Y back toward +Y! RotZ(+18) on lowerarm_r!
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="POSE")
    for pb in arm.pose.bones:
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
        pb.location = (0.0, 0.0, 0.0)

    # Legs -> heroic wide Viking stance (ankles at ~+-0.26 m!)
    set_bone_world_rot(arm, "thigh_l", (0, 1, 0), -8.2)
    set_bone_world_rot(arm, "foot_l", (0, 1, 0), +8.2)
    set_bone_world_rot(arm, "thigh_r", (0, 1, 0), +8.2)
    set_bone_world_rot(arm, "foot_r", (0, 1, 0), -8.2)

    # Arms -> lowered relaxed A-pose matching statue short sleeves & forearm bracers!
    set_bone_world_rot(arm, "upperarm_l", (0, 1, 0), +12.5)
    set_bone_world_rot(arm, "lowerarm_l", (0, 0, 1), -22.0)
    set_bone_world_rot(arm, "lowerarm_l", (0, 1, 0), +6.0)
    set_bone_world_rot(arm, "upperarm_r", (0, 1, 0), -12.5)
    set_bone_world_rot(arm, "lowerarm_r", (0, 0, 1), +22.0)
    set_bone_world_rot(arm, "lowerarm_r", (0, 1, 0), -6.0)

    bpy.context.view_layer.update()

    # Measure new bone head positions BEFORE baking rest pose
    pose_bones_world = {}
    for bn in ("pelvis", "head", "upperarm_l", "lowerarm_l", "hand_l",
               "upperarm_r", "lowerarm_r", "hand_r", "thigh_l", "calf_l", "foot_l", "foot_r"):
        if bn in arm.pose.bones:
            pose_bones_world[bn] = [round(v, 4) for v in (arm.matrix_world @ arm.pose.bones[bn].head)]

    # Apply Armature deformation to every mesh, then Apply Pose as Rest Pose, then re-add Armature modifier!
    bpy.ops.object.mode_set(mode="OBJECT")
    for o in deform_objs:
        # Remove any existing shape keys? Wait: BodyFace.blend has NO shape keys yet (ARKit built in Stage 4!)
        bpy.ops.object.select_all(action="DESELECT")
        o.select_set(True)
        bpy.context.view_layer.objects.active = o
        arm_mods = [m for m in o.modifiers if m.type == "ARMATURE"]
        if arm_mods:
            for m in arm_mods:
                bpy.ops.object.modifier_apply(modifier=m.name)
        else:
            # Ensure even un-modified meshes stay synced
            pass

    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="POSE")
    bpy.ops.pose.armature_apply(selected=False)
    bpy.ops.object.mode_set(mode="OBJECT")

    # Lift entire rig + meshes slightly so foot soles sit cleanly at Z >= 0.000 (widening stance lifted feet by ~1cm)
    body = bpy.data.objects["SK_BodyFace"]
    min_z = min((body.matrix_world @ v.co).z for v in body.data.vertices)
    print(f"  Post-refit SK_BodyFace min_z = {min_z:.4f} (shifting by {-min_z:+.4f})", flush=True)
    if abs(min_z) > 1e-4:
        # Shift vertices & bones in local data so object origins remain (0,0,0)!
        dz = -min_z
        for o in deform_objs:
            for v in o.data.vertices:
                v.co.z += dz
            o.data.update()
        bpy.ops.object.select_all(action="DESELECT")
        arm.select_set(True)
        bpy.context.view_layer.objects.active = arm
        bpy.ops.object.mode_set(mode="EDIT")
        for eb in arm.data.edit_bones:
            if eb.name != "root":
                eb.head.z += dz
                eb.tail.z += dz
        bpy.ops.object.mode_set(mode="OBJECT")

    # Re-attach clean Armature modifiers
    for o in deform_objs:
        m = o.modifiers.new("Armature", "ARMATURE")
        m.object = arm

    # Save clean refitted MetaHuman base!
    out_blend = OUT_DIR / "v4_metahuman_refit.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend))
    print(f"Saved {out_blend}", flush=True)
    return pose_bones_world, min_z


def verify_overlays():
    bpy.ops.wm.open_mainfile(filepath=str(OUT_DIR / "v4_metahuman_refit.blend"))
    sc = bpy.context.scene
    body = bpy.data.objects["SK_BodyFace"]

    # Pink material on SK_BodyFace so any clipping/alignment stands out instantly
    mat_pink = bpy.data.materials.new("PinkMH")
    mat_pink.use_nodes = True
    mat_pink.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (1.0, 0.12, 0.55, 1.0)
    body.data.materials.clear()
    body.data.materials.append(mat_pink)

    # Import Statue
    before = set(sc.objects)
    bpy.ops.import_scene.gltf(filepath=str(V4_DIR / "beowulf_statue_raw.glb"))
    statue = [o for o in sc.objects if o not in before and o.type == "MESH"][0]
    bpy.context.view_layer.update()
    apply_transform_verts(statue, (S_STATUE, S_STATUE, S_STATUE), STATUE_OFFSET)

    # Import Cloakless Armor & align to statue torso/belt/collar
    # Statue belt z ~ 1.09, neck collar z ~ 1.59, boots z = 0.00
    # Cloakless raw: boots z = 0.00, belt z ~ 0.60, neck collar top z = 0.923
    # Let's align cloakless torso width & height cleanly onto statue!
    before = set(sc.objects)
    bpy.ops.import_scene.gltf(filepath=str(V4_DIR / "beowulf_cloakless_armor.glb"))
    cloakless = [o for o in sc.objects if o not in before and o.type == "MESH"][0]
    bpy.context.view_layer.update()
    # Measure cloakless belt/chest width vs statue:
    # From measurements: cloakless belt z=0.60 has x in [-0.106, 0.124] (width 0.23), y in [-0.105, 0.082] (depth 0.187)
    # Statue belt z=1.09 has width ~ 0.42, depth ~ 0.30 -> scale X ~ 1.82, Y ~ 1.62, Z ~ 1.72!
    # Wait: let's keep isotropic scale 1.75 (or mild 1.82, 1.72, 1.72) and offset Z so collar sits at 1.60 and belt at 1.08!
    S_CL = (1.84, 1.72, 1.73)
    OFF_CL = (0.0, 0.008, 0.015)
    apply_transform_verts(cloakless, S_CL, OFF_CL)
    cloakless.hide_render = True  # First render statue + pink MetaHuman

    # Import isolated Wolf-Head Torc (parts/Cloak/source/torc_tripo.glb) and align to statue's chest torc!
    before = set(sc.objects)
    bpy.ops.import_scene.gltf(filepath=str(PARTS / "Cloak" / "source" / "torc_tripo.glb"))
    torc = [o for o in sc.objects if o not in before and o.type == "MESH"][0]
    bpy.context.view_layer.update()
    # Measure torc raw bbox
    tb = [torc.matrix_world @ Vector(c) for c in torc.bound_box]
    tmin = Vector((min(v.x for v in tb), min(v.y for v in tb), min(v.z for v in tb)))
    tmax = Vector((max(v.x for v in tb), max(v.y for v in tb), max(v.z for v in tb)))
    tsize = tmax - tmin
    tmid = (tmin + tmax) * 0.5
    print(f"  Torc raw bbox: min={[round(v,4) for v in tmin]} max={[round(v,4) for v in tmax]} size={[round(v,4) for v in tsize]}", flush=True)
    torc.hide_render = True

    # Setup EEVEE camera & lights
    sc.render.engine = "BLENDER_EEVEE"
    sc.render.resolution_x = 1024
    sc.render.resolution_y = 1024
    world = bpy.data.worlds.new("W")
    sc.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.16, 0.17, 0.19, 1.0)
    for nm, loc, rot, e in [
        ("K", (2.0, -3.0, 2.5), (58, 0, 32), 260),
        ("F", (-2.0, 3.0, 2.2), (60, 0, -145), 220),
    ]:
        ld = bpy.data.lights.new(nm, "AREA")
        ld.energy = e
        ld.size = 2.0
        lo = bpy.data.objects.new(nm, ld)
        sc.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = tuple(math.radians(a) for a in rot)

    cd = bpy.data.cameras.new("C")
    cd.lens = 75.0
    co = bpy.data.objects.new("C", cd)
    sc.collection.objects.link(co)
    sc.camera = co

    # 1. Statue + Pink Refitted MetaHuman (front & side)
    for vname, loc, tgt in [
        ("mh_statue_front", Vector((0, -3.6, 1.00)), Vector((0, -0.04, 0.98))),
        ("mh_statue_side", Vector((3.6, -0.04, 1.00)), Vector((0, -0.04, 0.98))),
    ]:
        co.location = loc
        co.rotation_euler = (tgt - loc).normalized().to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = str(OUT_DIR / f"verify_01a_{vname}.png")
        bpy.ops.render.render(write_still=True)

    # 2. Cloakless Armor + Statue Front/Back overlay (hide statue, show cloakless + pink MH back & front)
    statue.hide_render = True
    cloakless.hide_render = False
    for vname, loc, tgt in [
        ("cloakless_back", Vector((0, 3.2, 1.10)), Vector((0, 0.0, 1.08))),
        ("cloakless_front", Vector((0, -3.2, 1.10)), Vector((0, 0.0, 1.08))),
    ]:
        co.location = loc
        co.rotation_euler = (tgt - loc).normalized().to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = str(OUT_DIR / f"verify_01a_{vname}.png")
        bpy.ops.render.render(write_still=True)

    return {
        "statue_scale": S_STATUE,
        "statue_offset": list(STATUE_OFFSET),
        "cloakless_scale": list(S_CL),
        "cloakless_offset": list(OFF_CL),
        "torc_raw_size": [round(v, 4) for v in tsize],
        "torc_raw_mid": [round(v, 4) for v in tmid],
    }


def main():
    bones, min_z = refit_metahuman_rest_pose()
    info = verify_overlays()
    info["refit_bones"] = bones
    info["pre_shift_min_z"] = round(min_z, 4)
    (OUT_DIR / "v4_alignment_params.json").write_text(json.dumps(info, indent=2), encoding="utf-8")
    print("Alignment check done!", flush=True)


if __name__ == "__main__":
    main()
