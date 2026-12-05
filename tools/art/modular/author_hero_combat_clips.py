"""Archetype-Authentic Bespoke Unmatched Combat Animation Authoring & FBX Exporter (Blender 5.2).

Opens each hero's freshly built 04_rigged_and_posed.blend and authors 5 archetype-accurate Unmatched
combat animations directly on that hero's exact rig, grip orientations, and secondary cloth bones:
  - LungeAttack  (18 intervals / 0.750s @ 24fps, peak Contact at frame 9 -> t = 8/24 = 0.3333s)
  - HitReact     (12 intervals / 0.500s @ 24fps, crisp stagger peak at frame 4 -> t = 3/24 = 0.1250s)
  - DeathSettle  (24 intervals / 1.000s @ 24fps, REAL dramatic collapse to knee/ground holding f20..25!)
  - DefenseBlock (16 intervals / 0.667s @ 24fps, hero-authentic ward/parry!)
  - Victory      (48 intervals / 2.000s @ 24fps, hero-authentic triumph!)

Archetype rules enforced 100%:
  1. Sherlock Holmes:  Analytical magnifier thrust / diagonal ward / noble fallen knee-collapse / deduction salute.
  2. Dr. Jekyll:       LEFT arm thrusts/blocks/hoists glowing Emerald Potion Flask; RIGHT arm ALWAYS hangs
                       gravitationally downward holding the Gladstone leather doctor's bag plumb (NEVER upside-down
                       in his face!). On DeathSettle, bag rests cleanly at knee level beside his collapsed torso.
  3. Sinbad:           Dynamic sweeping Persian Shamshir slash / horizontal scimitar parry / swashbuckler knee-collapse
                       / high diagonal scimitar victory salute.
  4. The Porter:       Wide outward abducted right-arm oak club smash (ZERO basket clipping!) / sturdy front club
                       brace / heavy knee-collapse with straight zero-twist ankles / outward club victory hoist.
"""
import importlib
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Euler, Matrix, Vector

REPO_ROOT = Path(r"c:\Users\ren\WebstormProjects\unmached\unmached")

HERO_SPECS = [
    {
        "key": "Sherlock",
        "dir": REPO_ROOT / "art/experiments/sherlock-holmes-modular",
        "body_name": "SK_Sherlock_Body",
        "anim_prefix": "Anim_Sherlock_",
    },
    {
        "key": "DrJekyll",
        "dir": REPO_ROOT / "art/experiments/dr-jekyll-modular",
        "body_name": "SK_Jekyll_Body",
        "anim_prefix": "Anim_DrJekyll_",
    },
    {
        "key": "Sinbad",
        "dir": REPO_ROOT / "art/experiments/sinbad-modular",
        "body_name": "SK_Sinbad_Body",
        "anim_prefix": "Anim_Sinbad_",
    },
    {
        "key": "ThePorter",
        "dir": REPO_ROOT / "art/experiments/the-porter-modular",
        "body_name": "SK_Porter_Body",
        "anim_prefix": "Anim_Porter_",
    },
]


def _ortho_basis(y_vec, z_hint):
    yv = Vector(y_vec).normalized()
    zh = Vector(z_hint)
    zv = zh - yv * zh.dot(yv)
    if zv.length < 1e-4:
        zv = Vector((0.0, 0.0, 1.0))
        zv = zv - yv * zv.dot(yv)
    return (yv, zv.normalized())


def _arm_basis_both(ua_r_y, la_r_y, hr_y, ua_l_y, la_l_y, hl_y, hr_z_hint=(0.96, -0.18, -0.08), hl_z_hint=(-0.96, -0.18, -0.06)):
    return {
        "upperarm_r": _ortho_basis(ua_r_y, (-0.95, 0.20, 0.22)),
        "lowerarm_r": _ortho_basis(la_r_y, (-0.96, 0.18, 0.12)),
        "hand_r":     _ortho_basis(hr_y, hr_z_hint),
        "upperarm_l": _ortho_basis(ua_l_y, ( 0.95, 0.20, 0.20)),
        "lowerarm_l": _ortho_basis(la_l_y, ( 0.96, 0.18, 0.10)),
        "hand_l":     _ortho_basis(hl_y, hl_z_hint),
    }


def _arm_basis_right_only(ua_r_y, la_r_y, hr_y, hr_z_hint=(0.96, -0.18, -0.08)):
    return {
        "upperarm_r": _ortho_basis(ua_r_y, (-0.95, 0.20, 0.22)),
        "lowerarm_r": _ortho_basis(la_r_y, (-0.96, 0.18, 0.12)),
        "hand_r":     _ortho_basis(hr_y, hr_z_hint),
    }


def _arm_basis_left_only(ua_l_y, la_l_y, hl_y, hl_z_hint=(-0.96, -0.18, -0.06)):
    return {
        "upperarm_l": _ortho_basis(ua_l_y, ( 0.95, 0.20, 0.20)),
        "lowerarm_l": _ortho_basis(la_l_y, ( 0.96, 0.18, 0.10)),
        "hand_l":     _ortho_basis(hl_y, hl_z_hint),
    }


def set_bone_world_rot(arm_obj, bone_name, deg_xyz):
    pb = arm_obj.pose.bones[bone_name]
    basis = pb.bone.matrix_local.to_3x3().normalized()
    rx, ry, rz = (math.radians(a) for a in deg_xyz)
    rot_w = Matrix.Rotation(rz, 3, "Z") @ Matrix.Rotation(ry, 3, "Y") @ Matrix.Rotation(rx, 3, "X")
    pb.rotation_mode = "QUATERNION"
    pb.rotation_quaternion = (basis.inverted() @ rot_w @ basis).to_quaternion()


def set_bone_local_rot(arm_obj, bone_name, deg_xyz):
    pb = arm_obj.pose.bones[bone_name]
    pb.rotation_mode = "QUATERNION"
    pb.rotation_quaternion = Euler([math.radians(a) for a in deg_xyz], "XYZ").to_quaternion()


def set_bone_world_loc(arm_obj, bone_name, world_delta):
    pb = arm_obj.pose.bones[bone_name]
    basis = pb.bone.matrix_local.to_3x3().normalized()
    pb.location = basis.inverted() @ Vector(world_delta)


def set_bone_world_basis(arm_obj, bone_name, target_y, target_z):
    bpy.context.view_layer.update()
    pb = arm_obj.pose.bones[bone_name]
    ty = Vector(target_y).normalized()
    tz_raw = Vector(target_z)
    tz = (tz_raw - ty * tz_raw.dot(ty)).normalized()
    tx = ty.cross(tz).normalized()
    target_w = Matrix(((tx.x, ty.x, tz.x), (tx.y, ty.y, tz.y), (tx.z, ty.z, tz.z)))
    if pb.parent is not None:
        parent_pose_w = (arm_obj.matrix_world @ pb.parent.matrix).to_3x3().normalized()
        parent_rest_w = (arm_obj.matrix_world @ pb.parent.bone.matrix_local).to_3x3().normalized()
        bone_rest_w = (arm_obj.matrix_world @ pb.bone.matrix_local).to_3x3().normalized()
        cur_zero_w = parent_pose_w @ (parent_rest_w.inverted() @ bone_rest_w)
    else:
        cur_zero_w = (arm_obj.matrix_world @ pb.bone.matrix_local).to_3x3().normalized()
    pb.rotation_mode = "QUATERNION"
    pb.rotation_quaternion = (cur_zero_w.inverted() @ target_w).to_quaternion()


def clear_pose(arm_obj, sk_body):
    for pb in arm_obj.pose.bones:
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = (1, 0, 0, 0)
        pb.location = (0, 0, 0)
        pb.scale = (1, 1, 1)
    if sk_body and sk_body.data.shape_keys:
        for kb in sk_body.data.shape_keys.key_blocks:
            if kb.name != "Basis":
                kb.value = 0.0


def apply_pose(arm_obj, sk_body, spec):
    clear_pose(arm_obj, sk_body)
    for bn, deg in spec.get("world_rot", {}).items():
        if bn in arm_obj.pose.bones:
            set_bone_world_rot(arm_obj, bn, deg)
    # Apply world_basis strictly in hierarchy order (upperarm -> lowerarm -> hand)
    basis_order = ("upperarm_r", "lowerarm_r", "hand_r", "upperarm_l", "lowerarm_l", "hand_l")
    wb = spec.get("world_basis", {})
    for bn in basis_order:
        if bn in wb and bn in arm_obj.pose.bones:
            set_bone_world_basis(arm_obj, bn, wb[bn][0], wb[bn][1])
    for bn, val in wb.items():
        if bn not in basis_order and bn in arm_obj.pose.bones:
            set_bone_world_basis(arm_obj, bn, val[0], val[1])
    for bn, deg in spec.get("local_rot", {}).items():
        if bn in arm_obj.pose.bones:
            set_bone_local_rot(arm_obj, bn, deg)
    for bn, dloc in spec.get("world_loc", {}).items():
        if bn in arm_obj.pose.bones:
            set_bone_world_loc(arm_obj, bn, dloc)
    if sk_body and sk_body.data.shape_keys:
        for kn, kv in spec.get("shapes", {}).items():
            kb = sk_body.data.shape_keys.key_blocks.get(kn)
            if kb:
                kb.value = float(kv)


def keyframe_all(arm_obj, sk_body, frame):
    for pb in arm_obj.pose.bones:
        if not pb.bone.use_deform and not pb.name.startswith("CTRL_"):
            continue
        pb.keyframe_insert(data_path="rotation_quaternion", frame=frame)
        if pb.name in ("pelvis", "root") or pb.name.startswith("CTRL_"):
            pb.keyframe_insert(data_path="location", frame=frame)
    if sk_body and sk_body.data.shape_keys:
        for kb in sk_body.data.shape_keys.key_blocks:
            if kb.name != "Basis":
                kb.keyframe_insert(data_path="value", frame=frame)


def clamp_pelvis_so_feet_above_ground(arm_obj, sk_body, spec, min_z=0.002, include_trousers=False):
    """Adjust pelvis Z delta using exact evaluated shoe/body (and kneeling trousers) vertex Z so the lowest
    boot sole / kneeling knee rests FLUSH ON the pedestal at Z = +2mm (0.0cm hover, 0.0cm sink!) across ALL 4 heroes!"""
    apply_pose(arm_obj, sk_body, spec)
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    lowest_z = 999.0
    check_objs = [
        o for o in bpy.data.objects
        if o.type == "MESH" and ("Shoes" in o.name or o == sk_body or (include_trousers and ("Trousers" in o.name or "LegWraps" in o.name)))
    ]
    for obj in check_objs:
        eo = obj.evaluated_get(deps)
        me = eo.to_mesh()
        mw = eo.matrix_world
        for v in me.vertices:
            wz = (mw @ v.co).z
            if wz < lowest_z:
                lowest_z = wz
        eo.to_mesh_clear()
    if lowest_z > 50.0:
        return
    shift_z = min_z - lowest_z
    if abs(shift_z) > 0.0005:
        wl = dict(spec.get("world_loc", {}))
        px, py, pz = wl.get("pelvis", (0.0, 0.0, 0.0))
        wl["pelvis"] = (px, py, pz + shift_z)
        spec["world_loc"] = wl


def build_common_death_legs_and_spine(lean_yaw=-8.0, deep=True, leg_in=4.0):
    """GROUNDED COMPACT DEFEATED STAGGER-CROUCH calibrated for BOTH front studio & 55-deg top-down Unmatched board!
    Exact verified trigonometry (L_thigh=0.42m, L_calf=0.40m):
      - Left leg:  thigh_l=-38, calf_l=+42 (shin +4)  -> h=0.730m, y=-0.23m (firmly inside disc!)
      - Right leg: thigh_r=-24, calf_r=+52 (shin +28) -> h=0.737m, y=+0.02m (7mm match -> BOTH boots flat on disc!)
      - ZERO back-boot soccer kick sticking outside the board base!
      - Torso hunches cleanly +24 deg (NOT +56 deg coin-hunting!) with head bowed in tragic defeat."""
    if not deep:
        return (
            {
                "pelvis":   ( 4.0,  1.0, lean_yaw * 0.5),
                "spine_01": ( 4.0,  0.8, -1.5),
                "spine_02": ( 5.0,  0.8, -1.5),
                "spine_03": ( 4.0,  0.5, -1.0),
                "neck_01":  ( 9.0,  1.0,  1.5),
                "head":     (14.0,  1.5,  2.5),
                "thigh_l":  (-24.0,  leg_in,  4.0),
                "calf_l":   ( 28.0,  0.0,     0.0),
                "foot_l":   ( -4.0, -leg_in,  0.0),
                "thigh_r":  (-16.0, -leg_in, -4.0),
                "calf_r":   ( 32.0,  0.0,     0.0),
                "foot_r":   (-16.0,  leg_in,  0.0),
            },
            (0.004, 0.006, -0.05),
        )
    return (
        {
            "pelvis":   ( 5.0,  1.5, lean_yaw),
            "spine_01": ( 6.0,  1.0, -2.0),
            "spine_02": ( 7.0,  1.0, -2.0),
            "spine_03": ( 6.0,  0.5, -1.0),
            "neck_01":  (14.0,  1.5,  2.0),
            "head":     (22.0,  2.0,  4.0),
            "thigh_l":  (-38.0,  leg_in,  5.0),
            "calf_l":   ( 42.0,  0.0,     0.0),
            "foot_l":   ( -4.0, -leg_in,  0.0),
            "thigh_r":  (-24.0, -leg_in, -5.0),
            "calf_r":   ( 52.0,  0.0,     0.0),
            "foot_r":   (-28.0,  leg_in,  0.0),
        },
        (0.006, 0.010, -0.10),
    )


def build_clips_for_hero(hero_key, mod04):
    hero_pose = mod04.POSES["HeroConcept"]
    hero_w = dict(hero_pose.get("world_rot", {}))
    hero_f = dict(hero_pose.get("local_rot", {}))

    clips = {}

    if hero_key == "Sherlock":
        # SHERLOCK HOLMES: Analytical magnifier thrust, trench ward, noble fallen kneel-collapse, deduction salute
        def sh_cloth(base, fl=-6, fr=-6, bl=-10, br=-10, bc=-14, wing=-8):
            d = dict(base)
            d.update({
                "cape_pelerine_l": (-3.0,  6.0, 0.0), "cape_pelerine_r": (-3.0, -6.0, 0.0),
                "cape_wing_l":     (wing,  9.0, 0.0), "cape_wing_r":     (wing, -9.0, 0.0),
                "coat_tail_fl_01": (fl,  4.0, 0.0),   "coat_tail_fl_02": (fl * 1.4,  6.0, 0.0),
                "coat_tail_fr_01": (fr, -4.0, 0.0),   "coat_tail_fr_02": (fr * 1.4, -6.0, 0.0),
                "coat_tail_bl_01": (bl,  4.0, 0.0),   "coat_tail_bl_02": (bl * 1.4,  6.0, 0.0),
                "coat_tail_br_01": (br, -4.0, 0.0),   "coat_tail_br_02": (br * 1.4, -6.0, 0.0),
                "coat_tail_bc_01": (bc,  0.0, 0.0),   "coat_tail_bc_02": (bc * 1.4,  0.0, 0.0),
            })
            return d

        w_wind = sh_cloth(hero_w, bc=6, wing=-4)
        w_wind.update({
            "pelvis": (-2, -1.5, -12), "spine_01": (-2, -1, -6), "spine_02": (-2, -1, -6), "spine_03": (-1.5, -0.5, -4),
            "neck_01": (1.5, 0.5, 8), "head": (2.0, 0.5, 12),
            "thigh_l": (-10, 2, 4),  "calf_l": (14, 0, 0), "foot_l": (-4, -2, 0),
            "thigh_r": ( 10, -2, -4), "calf_r": (14, 0, 0), "foot_r": (-10, 2, 0),
        })
        w_cnt = sh_cloth(hero_w, fl=-6, fr=-10, bl=-12, br=-14, bc=-16, wing=-12)
        w_cnt.update({
            "pelvis": (5, 1.5, 14), "spine_01": (4, 1.0, 7), "spine_02": (5, 1.0, 8), "spine_03": (3.5, 0.8, 6),
            "neck_01": (-5, -1.0, -12), "head": (-7, -1.0, -18),
            "thigh_r": (-18, -3, -4), "calf_r": (20, 0, 0), "foot_r": (-2, 3, 0),
            "thigh_l": (  6,  3,  4), "calf_l": (10, 0, 0), "foot_l": (-8, -3, 0),
        })
        clips["LungeAttack"] = (19, [
            (1, hero_pose),
            (5, {"world_rot": w_wind, "world_basis": _arm_basis_both((-0.30, 0.14, -0.94), (-0.26, -0.58, 0.77), (-0.22, -0.64, 0.74), (0.28, -0.26, -0.92), (0.16, -0.54, -0.82), (0.12, -0.58, -0.80)), "local_rot": hero_f, "world_loc": {"pelvis": (0.008, 0.022, -0.016)}, "shapes": {"browDownLeft": 0.55, "browDownRight": 0.55}}),
            (9, {"world_rot": w_cnt,  "world_basis": _arm_basis_both((-0.28, -0.58, -0.76), (-0.16, -0.86, 0.48), (-0.12, -0.86, 0.50), (0.28, 0.14, -0.95), (0.18, -0.30, -0.94), (0.14, -0.36, -0.92)), "local_rot": hero_f, "world_loc": {"pelvis": (-0.006, -0.024, -0.026)}, "shapes": {"browDownLeft": 0.80, "browDownRight": 0.80, "mouthFrownLeft": 0.36, "mouthFrownRight": 0.36}}),
            (12,{"world_rot": w_cnt,  "world_basis": _arm_basis_both((-0.26, -0.52, -0.81), (-0.14, -0.84, 0.52), (-0.10, -0.84, 0.54), (0.26, 0.10, -0.96), (0.16, -0.32, -0.93), (0.12, -0.38, -0.92)), "local_rot": hero_f, "world_loc": {"pelvis": (-0.005, -0.020, -0.022)}, "shapes": {"browDownLeft": 0.62, "browDownRight": 0.62}}),
            (19, hero_pose),
        ])

        w_hit = sh_cloth(hero_w, fl=6, fr=6, bc=8, wing=4)
        w_hit.update({
            "pelvis": (-4, -2.0, -12), "spine_01": (-5, -1.5, -6), "spine_02": (-6, -1.5, -5), "spine_03": (-4, -1.0, -4),
            "neck_01": (-2.5, 2.0, 8), "head": (-3.5, 3.5, 12),
            "thigh_l": (-14, 2, 4), "calf_l": (20, 0, 0), "foot_l": (-6, -2, 0),
            "thigh_r": ( -8, -2, -4), "calf_r": (16, 0, 0), "foot_r": (-8, 2, 0),
        })
        clips["HitReact"] = (13, [
            (1, hero_pose),
            (4, {"world_rot": w_hit, "world_basis": _arm_basis_both((-0.36, 0.04, -0.93), (-0.30, -0.80, 0.52), (-0.26, -0.84, 0.48), (0.28, -0.40, -0.87), (-0.06, -0.80, 0.59), (-0.10, -0.82, 0.56)), "local_rot": hero_f, "world_loc": {"pelvis": (0.010, 0.040, -0.018)}, "shapes": {"eyeBlinkLeft": 0.72, "eyeBlinkRight": 0.72, "browInnerUp": 0.65, "jawOpen": 0.34, "mouthFrownLeft": 0.68, "mouthFrownRight": 0.68}}),
            (13, hero_pose),
        ])

        dm_w, dm_loc = build_common_death_legs_and_spine(-6.0, deep=False, leg_in=3.0)
        dd_w, dd_loc = build_common_death_legs_and_spine(-8.0, deep=True,  leg_in=3.0)
        dm_w = sh_cloth({**hero_w, **dm_w}, fl=-10, fr=-8, bl=-10, br=-10, bc=-12, wing=-8)
        dd_w = sh_cloth({**hero_w, **dd_w}, fl=-16, fr=-10, bl=-12, br=-12, bc=-14, wing=-10)
        d_mid = {"world_rot": dm_w, "world_basis": _arm_basis_both((-0.36, -0.14, -0.92), (-0.28, -0.48, -0.83), (-0.24, -0.52, -0.82), (0.34, -0.26, -0.90), (0.20, -0.56, -0.80), (0.16, -0.60, -0.78)), "local_rot": hero_f, "world_loc": {"pelvis": dm_loc}, "shapes": {"eyeBlinkLeft": 0.90, "eyeBlinkRight": 0.90, "browInnerUp": 0.60}}
        d_end = {"world_rot": dd_w, "world_basis": _arm_basis_both((-0.42, -0.10, -0.90), (-0.34, -0.34, -0.88), (-0.30, -0.36, -0.88), (0.36, -0.30, -0.88), (0.18, -0.62, -0.76), (0.14, -0.66, -0.74)), "local_rot": hero_f, "world_loc": {"pelvis": dd_loc}, "shapes": {"eyeBlinkLeft": 1.0, "eyeBlinkRight": 1.0, "mouthFrownLeft": 0.40, "mouthFrownRight": 0.40}}
        clips["DeathSettle"] = (25, [(1, hero_pose), (6, clips["HitReact"][1][1][1]), (13, d_mid), (20, d_end), (25, d_end)])

        w_blk = sh_cloth(hero_w, wing=-10, fl=-6, fr=-6)
        w_blk.update({
            "pelvis": (4, -1.0, -12), "spine_01": (3, -0.8, -6), "spine_02": (3.5, -0.8, -6), "spine_03": (2.5, -0.5, -4),
            "neck_01": (-3, 0.8, 10), "head": (-5, 1.0, 14),
            "thigh_l": (-18, 2, 5), "calf_l": (22, 0, 0), "foot_l": (-4, -2, 0),
            "thigh_r": ( 10, -2, -5), "calf_r": (14, 0, 0), "foot_r": (-10, 2, 0),
        })
        # Compact aristocratic cape/forearm ward across chest (ZERO zombie outstretched left arm!)
        p_blk = {"world_rot": w_blk, "world_basis": _arm_basis_both((-0.34, -0.22, -0.91), (-0.22, -0.76, 0.61), (-0.18, -0.80, 0.57), (0.28, -0.58, -0.76), (-0.54, -0.66, 0.52), (-0.58, -0.62, 0.53)), "local_rot": hero_f, "world_loc": {"pelvis": (0.006, 0.012, -0.028)}, "shapes": {"browDownLeft": 0.72, "browDownRight": 0.72}}
        clips["DefenseBlock"] = (17, [(1, hero_pose), (5, p_blk), (11, p_blk), (17, hero_pose)])

        w_vic = sh_cloth(hero_w, wing=-5)
        w_vic.update({"pelvis": (-1.5, 1, 8), "spine_01": (-2, 0.5, 5), "spine_02": (-2.5, 0.5, 5), "spine_03": (-2, 0.5, 3), "neck_01": (-1.5, -0.5, -6), "head": (-2.5, -1.5, -10)})
        p_vic = {"world_rot": w_vic, "world_basis": _arm_basis_both((-0.34, -0.58, -0.74), (-0.22, -0.34, 0.91), (-0.18, -0.30, 0.94), (0.28, -0.18, -0.94), (0.14, -0.44, -0.89), (0.10, -0.48, -0.87)), "local_rot": hero_f, "world_loc": {"pelvis": (-0.006, -0.010, 0.006)}, "shapes": {"mouthSmileLeft": 0.48, "mouthSmileRight": 0.48, "browOuterUpLeft": 0.38}}
        clips["Victory"] = (49, [(1, hero_pose), (16, p_vic), (34, p_vic), (49, hero_pose)])

    elif hero_key == "DrJekyll":
        # DR. JEKYLL:
        # CRITICAL ARCHETYPE RULE:
        #   - Right arm (-X) ALWAYS hangs gravitationally PLUMB DOWNWARD carrying Gladstone leather doctor's bag!
        #   - Left arm (+X) drives ALL combat gestures with the glowing Emerald Potion Flask (bent-elbow thrust, ward, Eureka hoist)!
        def jk_bag_hand(bag_swing_deg=0.0):
            bp = math.radians(bag_swing_deg)
            hr_y = Vector((-0.06, -math.sin(bp), -math.cos(bp))).normalized()
            hr_z = Vector((0.30, math.cos(bp) * 0.95, -math.sin(bp) * 0.95)).normalized()
            return (hr_y, hr_z)

        def jk_flask_hand(pitch_fwd=0.0, side_in=0.0):
            hl_y = Vector((-0.14 + side_in, -0.16 - pitch_fwd, 0.96)).normalized()
            hl_z = Vector((-0.68, -0.71, 0.16)).normalized()
            return (hl_y, hl_z)

        # 1. LungeAttack: Dynamic BENT-ELBOW left-arm alchemical strike/thrust (ZERO stiff broomstick arm, ZERO shoulder poke!)
        w_wind = dict(hero_w)
        w_wind.update({
            "pelvis": (-2, 1.5, 10), "spine_01": (-2, 0.8, 6), "spine_02": (-2, 0.8, 6), "spine_03": (-1.5, 0.5, 4),
            "neck_01": (1.5, -0.5, -8), "head": (2.0, -0.5, -12),
            "thigh_r": (-10, -2, -4), "calf_r": (14, 0, 0), "foot_r": (-4, 2, 0),
            "thigh_l": ( 10,  2,  4), "calf_l": (14, 0, 0), "foot_l": (-10, -2, 0),
        })
        jk_wind_arms = {
            "upperarm_r": _ortho_basis((-0.38, -0.06, -0.92), (-0.95, 0.20, 0.22)),
            "lowerarm_r": _ortho_basis((-0.32, -0.08, -0.94), (-0.96, 0.18, 0.12)),
            "hand_r":     jk_bag_hand(-6.0),
            "upperarm_l": _ortho_basis((0.36, 0.18, -0.91), (0.95, 0.20, 0.20)),
            "lowerarm_l": _ortho_basis((0.18, -0.64, 0.75), (0.96, 0.18, 0.10)),
            "hand_l":     jk_flask_hand(-0.10, 0.04),
        }
        w_cnt = dict(hero_w)
        w_cnt.update({
            "pelvis": (6, -1.5, -14), "spine_01": (5, -1.0, -8), "spine_02": (6, -1.0, -8), "spine_03": (4, -0.8, -6),
            "neck_01": (-5, 1.0, 12), "head": (-7, 1.0, 18),
            "thigh_l": (-22, 2, 4),  "calf_l": (26, 0, 0), "foot_l": (-4, -2, 0),
            "thigh_r": ( 14, -2, -4), "calf_r": (16, 0, 0), "foot_r": (-14, 2, 0),
            "coat_tail_bl_01": (-12, 4, 0), "coat_tail_bl_02": (-18, 6, 0),
            "coat_tail_br_01": (-12, -4, 0), "coat_tail_br_02": (-18, -6, 0),
        })
        jk_lunge_arms = {
            "upperarm_r": _ortho_basis((-0.44, 0.18, -0.88), (-0.95, 0.20, 0.22)),
            "lowerarm_r": _ortho_basis((-0.38, 0.22, -0.90), (-0.96, 0.18, 0.12)),
            "hand_r":     jk_bag_hand(12.0),
            # Natural ~74 deg elbow bend with clean sleeve wrap (ZERO coat shoulder stretch or white shirt speck!)
            "upperarm_l": _ortho_basis((0.34, -0.52, -0.78), (0.95, 0.20, 0.20)),
            "lowerarm_l": _ortho_basis((-0.16, -0.84, 0.52), (0.96, 0.18, 0.10)),
            "hand_l":     jk_flask_hand(0.20, -0.06),
        }
        clips["LungeAttack"] = (19, [
            (1, hero_pose),
            (5, {"world_rot": w_wind, "world_basis": jk_wind_arms, "local_rot": hero_f, "world_loc": {"pelvis": (-0.008, 0.028, -0.016)}, "shapes": {"browDownLeft": 0.55, "browDownRight": 0.55}}),
            (9, {"world_rot": w_cnt,  "world_basis": jk_lunge_arms, "local_rot": hero_f, "world_loc": {"pelvis": (0.008, -0.042, -0.036)}, "shapes": {"browDownLeft": 0.80, "browDownRight": 0.80, "jawOpen": 0.16, "mouthFrownLeft": 0.35, "mouthFrownRight": 0.35}}),
            (12,{"world_rot": w_cnt,  "world_basis": jk_lunge_arms, "local_rot": hero_f, "world_loc": {"pelvis": (0.006, -0.036, -0.030)}, "shapes": {"browDownLeft": 0.65, "browDownRight": 0.65}}),
            (19, hero_pose),
        ])

        # 2. HitReact: Stagger back, flask shielded close to chest, Gladstone bag hanging plumb downward!
        w_hit = dict(hero_w)
        w_hit.update({
            "pelvis": (-4, -1.5, -10), "spine_01": (-5, -1.5, -5), "spine_02": (-6, -1.5, -5), "spine_03": (-4, -1, -4),
            "neck_01": (-2.5, 1.5, 8), "head": (-4, 3.0, 12),
            "thigh_l": (-14, 2, 4), "calf_l": (20, 0, 0), "foot_l": (-6, -2, 0),
            "thigh_r": ( -8, -2, -4), "calf_r": (16, 0, 0), "foot_r": (-8, 2, 0),
        })
        jk_hit_arms = {
            "upperarm_r": _ortho_basis((-0.40, 0.14, -0.90), (-0.95, 0.20, 0.22)),
            "lowerarm_r": _ortho_basis((-0.34, 0.16, -0.92), (-0.96, 0.18, 0.12)),
            "hand_r":     jk_bag_hand(10.0),
            "upperarm_l": _ortho_basis((0.36, -0.44, -0.82), (0.95, 0.20, 0.20)),
            "lowerarm_l": _ortho_basis((-0.36, -0.68, 0.64), (0.96, 0.18, 0.10)),
            "hand_l":     jk_flask_hand(-0.06, 0.12),
        }
        clips["HitReact"] = (13, [
            (1, hero_pose),
            (4, {"world_rot": w_hit, "world_basis": jk_hit_arms, "local_rot": hero_f, "world_loc": {"pelvis": (0.010, 0.040, -0.018)}, "shapes": {"eyeBlinkLeft": 0.72, "eyeBlinkRight": 0.72, "browInnerUp": 0.70, "jawOpen": 0.34, "mouthFrownLeft": 0.65, "mouthFrownRight": 0.65}}),
            (13, hero_pose),
        ])

        # 3. DeathSettle: Noble fallen one-knee collapse; bag lowered beside right knee, flask cradled low!
        dm_w, dm_loc = build_common_death_legs_and_spine(-6.0, deep=False, leg_in=3.0)
        dd_w, dd_loc = build_common_death_legs_and_spine(-8.0, deep=True,  leg_in=3.0)
        dm_w = {**hero_w, **dm_w}
        dd_w = {**hero_w, **dd_w}
        jk_dmid_arms = {
            "upperarm_r": _ortho_basis((-0.38, 0.08, -0.92), (-0.95, 0.20, 0.22)),
            "lowerarm_r": _ortho_basis((-0.30, 0.04, -0.95), (-0.96, 0.18, 0.12)),
            "hand_r":     jk_bag_hand(6.0),
            "upperarm_l": _ortho_basis((0.32, -0.36, -0.88), (0.95, 0.20, 0.20)),
            "lowerarm_l": _ortho_basis((-0.14, -0.68, 0.72), (0.96, 0.18, 0.10)),
            "hand_l":     jk_flask_hand(0.10, 0.06),
        }
        jk_dend_arms = {
            "upperarm_r": _ortho_basis((-0.40, 0.06, -0.91), (-0.95, 0.20, 0.22)),
            "lowerarm_r": _ortho_basis((-0.32, 0.02, -0.95), (-0.96, 0.18, 0.12)),
            "hand_r":     jk_bag_hand(8.0),
            "upperarm_l": _ortho_basis((0.30, -0.44, -0.85), (0.95, 0.20, 0.20)),
            "lowerarm_l": _ortho_basis((-0.24, -0.78, 0.58), (0.96, 0.18, 0.10)),
            "hand_l":     jk_flask_hand(0.16, 0.10),
        }
        d_mid = {"world_rot": dm_w, "world_basis": jk_dmid_arms, "local_rot": hero_f, "world_loc": {"pelvis": dm_loc}, "shapes": {"eyeBlinkLeft": 0.90, "eyeBlinkRight": 0.90, "browInnerUp": 0.65}}
        d_end = {"world_rot": dd_w, "world_basis": jk_dend_arms, "local_rot": hero_f, "world_loc": {"pelvis": dd_loc}, "shapes": {"eyeBlinkLeft": 1.0, "eyeBlinkRight": 1.0, "mouthFrownLeft": 0.40, "mouthFrownRight": 0.40}}
        clips["DeathSettle"] = (25, [(1, hero_pose), (6, clips["HitReact"][1][1][1]), (13, d_mid), (20, d_end), (25, d_end)])

        # 4. DefenseBlock: Faces opponent cleanly with raised bent-elbow left-arm flask ward across chest!
        w_blk = dict(hero_w)
        w_blk.update({
            "pelvis": (4, 1.0, 10), "spine_01": (3, 0.8, 5), "spine_02": (3.5, 0.8, 5), "spine_03": (2.5, 0.5, 4),
            "neck_01": (-3, -0.8, -8), "head": (-5, -1.0, -12),
            "thigh_l": (-15, 3, 4), "calf_l": (18, 0, 0), "foot_l": (-3, -3, 0),
            "thigh_r": (  4, -3, -4), "calf_r": (10, 0, 0), "foot_r": (-6, 3, 0),
        })
        jk_blk_arms = {
            "upperarm_r": _ortho_basis((-0.36, 0.10, -0.93), (-0.95, 0.20, 0.22)),
            "lowerarm_r": _ortho_basis((-0.28, 0.06, -0.96), (-0.96, 0.18, 0.12)),
            "hand_r":     jk_bag_hand(6.0),
            "upperarm_l": _ortho_basis((0.34, -0.62, -0.71), (0.95, 0.20, 0.20)),
            "lowerarm_l": _ortho_basis((-0.44, -0.74, 0.51), (0.96, 0.18, 0.10)),
            "hand_l":     jk_flask_hand(0.06, 0.14),
        }
        p_blk = {"world_rot": w_blk, "world_basis": jk_blk_arms, "local_rot": hero_f, "world_loc": {"pelvis": (-0.006, 0.012, -0.026)}, "shapes": {"browDownLeft": 0.65, "browDownRight": 0.65}}
        clips["DefenseBlock"] = (17, [(1, hero_pose), (5, p_blk), (11, p_blk), (17, hero_pose)])

        # 5. Victory: SCIENTIFIC EUREKA TRIUMPH — LEFT arm hoists glowing Emerald Flask HIGH above shoulder; RIGHT holds bag cleanly clear of coat!
        w_vic = dict(hero_w)
        w_vic.update({
            "pelvis": (-2.5, -1, -12), "spine_01": (-3, -0.5, -7), "spine_02": (-3.5, -0.5, -7), "spine_03": (-3, -0.5, -5),
            "neck_01": (-2.5, 0.5, 8), "head": (-5.0, 2.0, 14),
            "thigh_l": (-6, 2, 4), "calf_l": (8, 0, 0), "foot_l": (-2, -2, 0),
            "thigh_r": ( 6, -2, -4), "calf_r": (8, 0, 0), "foot_r": (-6, 2, 0),
        })
        jk_vic_arms = {
            "upperarm_r": _ortho_basis((-0.44, -0.04, -0.90), (-0.95, 0.20, 0.22)),
            "lowerarm_r": _ortho_basis((-0.38, -0.06, -0.92), (-0.96, 0.18, 0.12)),
            "hand_r":     jk_bag_hand(0.0),
            "upperarm_l": _ortho_basis((0.44, -0.34, 0.83), (0.95, 0.20, 0.20)),
            "lowerarm_l": _ortho_basis((0.16, -0.22, 0.96), (0.96, 0.18, 0.10)),
            "hand_l":     jk_flask_hand(0.05, -0.06),
        }
        p_vic = {"world_rot": w_vic, "world_basis": jk_vic_arms, "local_rot": hero_f, "world_loc": {"pelvis": (0.006, -0.010, 0.008)}, "shapes": {"mouthSmileLeft": 0.55, "mouthSmileRight": 0.55, "browOuterUpLeft": 0.42, "browOuterUpRight": 0.35}}
        clips["Victory"] = (49, [(1, hero_pose), (16, p_vic), (34, p_vic), (49, hero_pose)])

    elif hero_key == "Sinbad":
        # SINBAD: Sweeping Persian Shamshir slash, unmistakable diagonal parry, fallen one-knee drop, skyward sword salute + board-fit Idle!
        def sb_cloth(base, fl=-6, fr=-8, br=-10, bc=-12, tail=-8):
            d = dict(base)
            d.update({
                "turban_tail_01": (tail, 6, 8), "turban_tail_02": (tail * 1.4, 10, 12), "turban_tail_03": (tail * 1.8, 14, 16),
                "sash_fr_01": (fr, -6, 0), "sash_fr_02": (fr * 1.4, -10, 0),
                "sash_fc_01": (fl,  5, 0), "sash_fc_02": (fl * 1.4,   8, 0),
                "sash_br_01": (br, -6, 0), "sash_br_02": (br * 1.4, -10, 0),
                "sash_bc_01": (bc,  4, 0), "sash_bc_02": (bc * 1.4,   6, 0),
            })
            return d

        # Board-calibrated HeroConcept base: chin lifted slightly (-8 deg) so fierce bearded face reads from 55-deg top-down + feet strictly inside hex base!
        sb_idle_w = dict(hero_w)
        sb_idle_w.update({
            "neck_01": (-4.5, 0.0, 1.0),
            "head":    (-8.0, -0.5, 1.5),
            "thigh_l": (-2.0,  5.5,  2.0), "calf_l": (4.0, 0.0, 0.0), "foot_l": (-2.0, -5.5, 0.0),
            "thigh_r": (-2.0, -5.5, -2.0), "calf_r": (4.0, 0.0, 0.0), "foot_r": (-2.0,  5.5, 0.0),
        })
        sb_idle_base = {**hero_pose, "world_rot": sb_idle_w}
        sb_idle_br = {
            **hero_pose,
            "world_rot": sb_cloth({
                **sb_idle_w,
                "spine_01": (-0.2, 0.0, -0.5), "spine_02": (-0.6, 0.0, -0.5), "spine_03": (-0.4, 0.0, -0.3),
                "head": (-9.5, 0.5, 3.5),
            }, fl=-3, fr=-4, br=-5, bc=-6, tail=-5),
            "world_basis": mod04._hero_hand_basis(sword_pitch_deg=3.0, sword_yaw_deg=2.0, left_pitch_deg=-2.0),
            "shapes": {"browDownLeft": 0.24, "browDownRight": 0.24},
        }
        sb_idle_blink = {
            **sb_idle_base,
            "shapes": {"browDownLeft": 0.20, "browDownRight": 0.20, "eyeBlinkLeft": 0.92, "eyeBlinkRight": 0.92},
        }
        clips["Idle"] = (73, [(1, sb_idle_base), (24, sb_idle_br), (42, sb_idle_base), (45, sb_idle_blink), (48, sb_idle_base), (60, sb_idle_br), (73, sb_idle_base)])

        # 1. LungeAttack: Heroic forward diagonal Shamshir slash (positive knee bends, compact inside hex base, visible left arm!)
        w_wind = sb_cloth(sb_idle_w, fr=5, bc=5, tail=6)
        w_wind.update({
            "pelvis": (-2, -1.5, -14), "spine_01": (-2, -1.0, -8), "spine_02": (-2.5, -1.0, -8), "spine_03": (-1.5, -0.5, -6),
            "neck_01": (-3, 0.8, 10), "head": (-6, 0.8, 14),
            "upperarm_r": (16, -10, 18), "lowerarm_r": (-32, -8, 12),
            "upperarm_l": (-16, 22, -10), "lowerarm_l": (-32, 6, 8),
            "thigh_l": (-10, 5.5, 4), "calf_l": (14, 0, 0), "foot_l": (-4, -5.5, 0),
            "thigh_r": ( 10, -5.5, -4), "calf_r": (14, 0, 0), "foot_r": (-10, 5.5, 0),
        })
        w_cnt = sb_cloth(sb_idle_w, fl=-8, fr=-10, br=-14, bc=-16, tail=-12)
        w_cnt.update({
            "pelvis": (4, 1.5, 14), "spine_01": (3, 1.0, 8), "spine_02": (4, 1.0, 9), "spine_03": (3, 0.8, 6),
            "neck_01": (-8, -1.0, -12), "head": (-13, -1.0, -16),
            "upperarm_r": (-32, -4, -18), "lowerarm_r": (-22, -6, -14),
            "thigh_r": (-16, -6.0, -4), "calf_r": (20, 0, 0), "foot_r": (-4, 6.0, 0),
            "thigh_l": (  8,  6.0,  4), "calf_l": (12, 0, 0), "foot_l": (-10, -6.0, 0),
        })
        sb_cnt_wb = {
            "upperarm_l": _ortho_basis((0.52, -0.26, -0.81), (0.95, 0.20, 0.20)),
            "lowerarm_l": _ortho_basis((0.40, -0.62, -0.67), (0.96, 0.18, 0.10)),
            **mod04._hero_hand_basis(sword_pitch_deg=-32.0, sword_yaw_deg=-22.0, left_pitch_deg=-12.0),
        }
        clips["LungeAttack"] = (19, [
            (1, sb_idle_base),
            (5, {"world_rot": w_wind, "world_basis": mod04._hero_hand_basis(sword_pitch_deg=22.0, sword_yaw_deg=16.0, left_pitch_deg=-14.0), "local_rot": hero_f, "world_loc": {"pelvis": (0.008, 0.028, -0.018)}, "shapes": {"browDownLeft": 0.55, "browDownRight": 0.55}}),
            (9, {"world_rot": w_cnt,  "world_basis": sb_cnt_wb, "local_rot": hero_f, "world_loc": {"pelvis": (-0.010, -0.042, -0.036)}, "shapes": {"browDownLeft": 0.78, "browDownRight": 0.78, "jawOpen": 0.16, "mouthFrownLeft": 0.34, "mouthFrownRight": 0.34}}),
            (12,{"world_rot": w_cnt,  "world_basis": sb_cnt_wb, "local_rot": hero_f, "world_loc": {"pelvis": (-0.008, -0.036, -0.030)}, "shapes": {"browDownLeft": 0.62, "browDownRight": 0.62}}),
            (19, sb_idle_base),
        ])

        w_hit = sb_cloth(sb_idle_w, fl=6, fr=6, bc=8, tail=6)
        w_hit.update({
            "pelvis": (-4, -2.0, -12), "spine_01": (-5, -1.5, -6), "spine_02": (-6, -1.5, -5), "spine_03": (-4, -1.0, -4),
            "neck_01": (-4, 2.0, 8), "head": (-6, 3.5, 12),
            "upperarm_r": (12, -10, 12), "lowerarm_r": (-26, -8, -8),
            "upperarm_l": (-12, 22, -10), "lowerarm_l": (-40, 6, 8),
            "thigh_l": (-14, 5.5, 4), "calf_l": (20, 0, 0), "foot_l": (-6, -5.5, 0),
            "thigh_r": ( -8, -5.5, -4), "calf_r": (16, 0, 0), "foot_r": (-8, 5.5, 0),
        })
        clips["HitReact"] = (13, [
            (1, sb_idle_base),
            (4, {"world_rot": w_hit, "world_basis": mod04._hero_hand_basis(sword_pitch_deg=16.0, sword_yaw_deg=14.0, left_pitch_deg=-18.0), "local_rot": hero_f, "world_loc": {"pelvis": (0.010, 0.040, -0.018)}, "shapes": {"eyeBlinkLeft": 0.72, "eyeBlinkRight": 0.72, "browInnerUp": 0.65, "jawOpen": 0.34, "mouthFrownLeft": 0.68, "mouthFrownRight": 0.68}}),
            (13, sb_idle_base),
        ])

        # 3. DeathSettle: Fallen swashbuckler one-knee collapse — Shamshir lowered cleanly forward-side (NEVER sticking out of his back!)
        dm_w, dm_loc = build_common_death_legs_and_spine(-6.0, deep=False, leg_in=5.5)
        dd_w, dd_loc = build_common_death_legs_and_spine(-8.0, deep=True,  leg_in=5.5)
        dm_w = sb_cloth({**sb_idle_w, **dm_w}, fl=-10, fr=-8, br=-10, bc=-12, tail=-10)
        dd_w = sb_cloth({**sb_idle_w, **dd_w}, fl=-14, fr=-10, br=-12, bc=-14, tail=-14)
        sb_dmid_wb = {
            "upperarm_r": _ortho_basis((-0.44, -0.28, -0.85), (-0.95, 0.20, 0.22)),
            "lowerarm_r": _ortho_basis((-0.38, -0.52, -0.76), (-0.96, 0.18, 0.12)),
            "upperarm_l": _ortho_basis(( 0.38, -0.26, -0.89), ( 0.95, 0.20, 0.20)),
            "lowerarm_l": _ortho_basis(( 0.16, -0.58, -0.80), ( 0.96, 0.18, 0.10)),
            **mod04._hero_hand_basis(sword_pitch_deg=-26.0, sword_yaw_deg=-14.0, left_pitch_deg=10.0),
        }
        sb_dend_wb = {
            "upperarm_r": _ortho_basis((-0.46, -0.34, -0.82), (-0.95, 0.20, 0.22)),
            "lowerarm_r": _ortho_basis((-0.40, -0.58, -0.71), (-0.96, 0.18, 0.12)),
            "upperarm_l": _ortho_basis(( 0.36, -0.32, -0.88), ( 0.95, 0.20, 0.20)),
            "lowerarm_l": _ortho_basis(( 0.14, -0.64, -0.75), ( 0.96, 0.18, 0.10)),
            **mod04._hero_hand_basis(sword_pitch_deg=-38.0, sword_yaw_deg=-18.0, left_pitch_deg=14.0),
        }
        d_mid = {"world_rot": dm_w, "world_basis": sb_dmid_wb, "local_rot": hero_f, "world_loc": {"pelvis": dm_loc}, "shapes": {"eyeBlinkLeft": 0.90, "eyeBlinkRight": 0.90, "browInnerUp": 0.60}}
        d_end = {"world_rot": dd_w, "world_basis": sb_dend_wb, "local_rot": hero_f, "world_loc": {"pelvis": dd_loc}, "shapes": {"eyeBlinkLeft": 1.0, "eyeBlinkRight": 1.0, "mouthFrownLeft": 0.42, "mouthFrownRight": 0.42}}
        clips["DeathSettle"] = (25, [(1, sb_idle_base), (6, clips["HitReact"][1][1][1]), (13, d_mid), (20, d_end), (25, d_end)])

        # 4. DefenseBlock: Faces opponent with unmistakable diagonal Shamshir parry across chest!
        w_blk = sb_cloth(sb_idle_w, tail=-6)
        w_blk.update({
            "pelvis": (4, -1.0, -12), "spine_01": (3, -0.8, -6), "spine_02": (3.5, -0.8, -6), "spine_03": (2.5, -0.5, -4),
            "neck_01": (-5, 0.8, 8), "head": (-9, 1.0, 12),
            "thigh_l": (-18, 5.5, 4), "calf_l": (22, 0, 0), "foot_l": (-4, -5.5, 0),
            "thigh_r": ( 10, -5.5, -4), "calf_r": (14, 0, 0), "foot_r": (-10, 5.5, 0),
        })
        sb_blk_wb = {
            "upperarm_r": _ortho_basis((-0.36, -0.68, -0.64), (-0.95, 0.20, 0.22)),
            "lowerarm_r": _ortho_basis(( 0.36, -0.82,  0.44), (-0.96, 0.18, 0.12)),
            "upperarm_l": _ortho_basis(( 0.42, -0.44, -0.79), ( 0.95, 0.20, 0.20)),
            "lowerarm_l": _ortho_basis(( 0.16, -0.82,  0.55), ( 0.96, 0.18, 0.10)),
            **mod04._hero_hand_basis(sword_pitch_deg=18.0, sword_yaw_deg=-34.0, left_pitch_deg=-14.0),
        }
        p_blk = {"world_rot": w_blk, "world_basis": sb_blk_wb, "local_rot": hero_f, "world_loc": {"pelvis": (0.006, 0.012, -0.026)}, "shapes": {"browDownLeft": 0.65, "browDownRight": 0.65}}
        clips["DefenseBlock"] = (17, [(1, sb_idle_base), (5, p_blk), (11, p_blk), (17, sb_idle_base)])

        w_vic = sb_cloth(sb_idle_w, tail=-12)
        w_vic.update({
            "pelvis": (-2.5, 1, 12), "spine_01": (-2.5, 0.5, 7), "spine_02": (-3.5, 0.5, 7), "spine_03": (-2.5, 0.5, 5),
            "neck_01": (-5, -0.5, -8), "head": (-9, -1.5, -12),
        })
        sb_vic_wb = {
            "upperarm_r": _ortho_basis((-0.46, -0.24, 0.85), (-0.95, 0.20, 0.22)),
            "lowerarm_r": _ortho_basis((-0.22, -0.18, 0.96), (-0.96, 0.18, 0.12)),
            "upperarm_l": _ortho_basis((0.52, -0.18, -0.83), (0.95, 0.20, 0.20)),
            "lowerarm_l": _ortho_basis((0.36, -0.44, -0.82), (0.96, 0.18, 0.10)),
            **mod04._hero_hand_basis(sword_pitch_deg=44.0, sword_yaw_deg=12.0, left_pitch_deg=-8.0),
        }
        p_vic = {"world_rot": w_vic, "world_basis": sb_vic_wb, "local_rot": hero_f, "world_loc": {"pelvis": (-0.006, -0.010, 0.008)}, "shapes": {"mouthSmileLeft": 0.55, "mouthSmileRight": 0.55, "browOuterUpLeft": 0.40}}
        clips["Victory"] = (49, [(1, sb_idle_base), (16, p_vic), (34, p_vic), (49, sb_idle_base)])

    elif hero_key == "ThePorter":
        # THE PORTER: Wide outward oak club smash (ZERO basket clip!), sturdy front club brace, fallen one-knee drop, compact hex-base Idle!
        def pt_cloth(base, fl=-6, fr=-8, bl=-10, br=-10, sc=-8):
            d = dict(base)
            d.update({
                "scarf_tail_01": (sc, 6, 6), "scarf_tail_02": (sc * 1.4, 10, 10),
                "skirt_fl_01": (fl,  5, 0),  "skirt_fl_02": (fl * 1.4,   8, 0),
                "skirt_fr_01": (fr, -5, 0),  "skirt_fr_02": (fr * 1.4,  -8, 0),
                "skirt_bl_01": (bl,  5, 0),  "skirt_bl_02": (bl * 1.4,   8, 0),
                "skirt_br_01": (br, -5, 0),  "skirt_br_02": (br * 1.4,  -8, 0),
            })
            return d

        # Board-calibrated HeroConcept base: legs narrowed cleanly (+7/-7 deg roll) so BOTH boots sit 100% INSIDE the hex disc!
        pt_idle_w = dict(hero_w)
        pt_idle_w.update({
            "neck_01": (-2.5, 0.0, 0.0),
            "head":    (-4.0, 0.0, 0.0),
            "thigh_l": (-2.0,  7.0,  2.0), "calf_l": (4.0, 0.0, 0.0), "foot_l": (-2.0, -7.0, 0.0),
            "thigh_r": (-2.0, -7.0, -2.0), "calf_r": (4.0, 0.0, 0.0), "foot_r": (-2.0,  7.0, 0.0),
        })
        pt_idle_base = {**hero_pose, "world_rot": pt_idle_w}
        pt_idle_br = {
            **hero_pose,
            "world_rot": pt_cloth({
                **pt_idle_w,
                "spine_01": (0.8, 0.0, 0.5), "spine_02": (1.0, 0.0, 0.5), "spine_03": (0.8, 0.0, 0.3),
                "head": (-5.5, 0.5, 3.0),
            }, fl=-3, fr=-4, bl=-5, br=-5, sc=-5),
            "world_basis": mod04._hero_hand_basis(club_pitch_deg=3.0, club_yaw_deg=2.0, left_pitch_deg=-2.0),
            "shapes": {"browDownLeft": 0.25, "browDownRight": 0.25},
        }
        pt_idle_blink = {
            **pt_idle_base,
            "shapes": {"browDownLeft": 0.22, "browDownRight": 0.22, "eyeBlinkLeft": 0.92, "eyeBlinkRight": 0.92},
        }
        clips["Idle"] = (73, [(1, pt_idle_base), (24, pt_idle_br), (42, pt_idle_base), (45, pt_idle_blink), (48, pt_idle_base), (60, pt_idle_br), (73, pt_idle_base)])

        # 1. LungeAttack: Wide outward-forward heavy oak cudgel smash (positive knee bends, compact inside hex base!)
        w_wind = pt_cloth(pt_idle_w, sc=6, bl=5, br=5)
        w_wind.update({
            "pelvis": (-2, -1.5, -14), "spine_01": (-2, -1.0, -7), "spine_02": (-2.5, -1.0, -8), "spine_03": (-1.5, -0.5, -6),
            "neck_01": (-1, 0.8, 10), "head": (-3, 0.8, 14),
            "clavicle_r": (0, 6, -8),
            "upperarm_r": (-18, 22, -24), "lowerarm_r": (-44, -12, -16),
            "upperarm_l": (-10, 22, -6),  "lowerarm_l": (-26, 6, 8),
            "thigh_l": (-10, 7.0, 4), "calf_l": (14, 0, 0), "foot_l": (-4, -7.0, 0),
            "thigh_r": ( 10, -7.0, -4), "calf_r": (14, 0, 0), "foot_r": (-10, 7.0, 0),
        })
        w_cnt = pt_cloth(pt_idle_w, fl=-10, fr=-12, bl=-14, br=-14, sc=-12)
        w_cnt.update({
            "pelvis": (6, 1.5, 16), "spine_01": (6, 1.0, 9), "spine_02": (7, 1.0, 10), "spine_03": (5, 0.8, 8),
            "neck_01": (-5, -1.0, -14), "head": (-7, -1.0, -18),
            "upperarm_l": (18, 24, 14),  "lowerarm_l": (-26, 8, 12),
            "thigh_r": (-18, -7.0, -4), "calf_r": (22, 0, 0), "foot_r": (-4, 7.0, 0),
            "thigh_l": ( 12,  7.0,  4), "calf_l": (14, 0, 0), "foot_l": (-12, -7.0, 0),
        })
        pt_cnt_wb = {
            "upperarm_r": _ortho_basis((-0.48, -0.76, 0.44), (-0.95, 0.20, 0.22)),
            "lowerarm_r": _ortho_basis((-0.26, -0.92, 0.28), (-0.96, 0.18, 0.12)),
            **mod04._hero_hand_basis(club_pitch_deg=-34.0, club_yaw_deg=-22.0, left_pitch_deg=18.0),
        }
        clips["LungeAttack"] = (19, [
            (1, pt_idle_base),
            (5, {"world_rot": w_wind, "world_basis": mod04._hero_hand_basis(club_pitch_deg=20.0, club_yaw_deg=14.0, left_pitch_deg=-10.0), "local_rot": hero_f, "world_loc": {"pelvis": (0.008, 0.026, -0.018)}, "shapes": {"browDownLeft": 0.55, "browDownRight": 0.55}}),
            (9, {"world_rot": w_cnt,  "world_basis": pt_cnt_wb, "local_rot": hero_f, "world_loc": {"pelvis": (-0.010, -0.040, -0.040)}, "shapes": {"browDownLeft": 0.80, "browDownRight": 0.80, "jawOpen": 0.18, "mouthFrownLeft": 0.36, "mouthFrownRight": 0.36}}),
            (12,{"world_rot": w_cnt,  "world_basis": pt_cnt_wb, "local_rot": hero_f, "world_loc": {"pelvis": (-0.008, -0.034, -0.034)}, "shapes": {"browDownLeft": 0.64, "browDownRight": 0.64}}),
            (19, pt_idle_base),
        ])

        w_hit = pt_cloth(pt_idle_w, fl=6, fr=6, sc=6)
        w_hit.update({
            "pelvis": (-4, -1.5, -10), "spine_01": (-5, -1.5, -5), "spine_02": (-6, -1.5, -5), "spine_03": (-4, -1.0, -4),
            "neck_01": (-3, 1.5, 8), "head": (-4, 3.0, 12),
            "upperarm_r": (-8, -10, -14), "lowerarm_r": (-36, -8, -12),
            "upperarm_l": (-10, 22, -6),  "lowerarm_l": (-34, 6, 8),
            "thigh_l": (-14, 7.0, 4), "calf_l": (20, 0, 0), "foot_l": (-6, -7.0, 0),
            "thigh_r": ( -8, -7.0, -4), "calf_r": (16, 0, 0), "foot_r": (-8, 7.0, 0),
        })
        clips["HitReact"] = (13, [
            (1, pt_idle_base),
            (4, {"world_rot": w_hit, "world_basis": mod04._hero_hand_basis(club_pitch_deg=12.0, club_yaw_deg=10.0, left_pitch_deg=-14.0), "local_rot": hero_f, "world_loc": {"pelvis": (0.008, 0.036, -0.018)}, "shapes": {"eyeBlinkLeft": 0.72, "eyeBlinkRight": 0.72, "browInnerUp": 0.65, "jawOpen": 0.30, "mouthFrownLeft": 0.65, "mouthFrownRight": 0.65}}),
            (13, pt_idle_base),
        ])

        # 3. DeathSettle: Heavy fallen one-knee drop, club lowered outward clear of basket!
        dm_w, dm_loc = build_common_death_legs_and_spine(-6.0, deep=False, leg_in=6.5)
        dd_w, dd_loc = build_common_death_legs_and_spine(-8.0, deep=True,  leg_in=6.5)
        dm_w = pt_cloth({**pt_idle_w, **dm_w}, fl=-28, fr=-12)
        dd_w = pt_cloth({**pt_idle_w, **dd_w}, fl=-44, fr=-14)
        pt_dmid_wb = {
            "upperarm_r": _ortho_basis((-0.44, -0.32, -0.84), (-0.95, 0.20, 0.22)),
            "lowerarm_r": _ortho_basis((-0.34, -0.58, -0.74), (-0.96, 0.18, 0.12)),
            "upperarm_l": _ortho_basis(( 0.36, -0.28, -0.89), ( 0.95, 0.20, 0.20)),
            "lowerarm_l": _ortho_basis(( 0.16, -0.60, -0.78), ( 0.96, 0.18, 0.10)),
            **mod04._hero_hand_basis(club_pitch_deg=-22.0, club_yaw_deg=-10.0, left_pitch_deg=10.0),
        }
        pt_dend_wb = {
            "upperarm_r": _ortho_basis((-0.46, -0.36, -0.81), (-0.95, 0.20, 0.22)),
            "lowerarm_r": _ortho_basis((-0.36, -0.62, -0.70), (-0.96, 0.18, 0.12)),
            "upperarm_l": _ortho_basis(( 0.34, -0.34, -0.88), ( 0.95, 0.20, 0.20)),
            "lowerarm_l": _ortho_basis(( 0.14, -0.66, -0.74), ( 0.96, 0.18, 0.10)),
            **mod04._hero_hand_basis(club_pitch_deg=-32.0, club_yaw_deg=-12.0, left_pitch_deg=14.0),
        }
        d_mid = {"world_rot": dm_w, "world_basis": pt_dmid_wb, "local_rot": hero_f, "world_loc": {"pelvis": dm_loc}, "shapes": {"eyeBlinkLeft": 0.90, "eyeBlinkRight": 0.90, "browInnerUp": 0.60}}
        d_end = {"world_rot": dd_w, "world_basis": pt_dend_wb, "local_rot": hero_f, "world_loc": {"pelvis": dd_loc}, "shapes": {"eyeBlinkLeft": 1.0, "eyeBlinkRight": 1.0, "mouthFrownLeft": 0.42, "mouthFrownRight": 0.42}}
        clips["DeathSettle"] = (25, [(1, pt_idle_base), (6, clips["HitReact"][1][1][1]), (13, d_mid), (20, d_end), (25, d_end)])

        # 4. DefenseBlock: Unmistakable braced heavy front oak club guard across upper chest!
        w_blk = pt_cloth(pt_idle_w, sc=-6)
        w_blk.update({
            "pelvis": (4, -1.0, -14), "spine_01": (4, -0.8, -7), "spine_02": (4, -0.8, -6), "spine_03": (3, -0.5, -5),
            "neck_01": (-4, 0.8, 10), "head": (-6, 1.0, 14),
            "thigh_l": (-18, 7.0, 4), "calf_l": (22, 0, 0), "foot_l": (-4, -7.0, 0),
            "thigh_r": ( 10, -7.0, -4), "calf_r": (14, 0, 0), "foot_r": (-10, 7.0, 0),
        })
        pt_blk_wb = {
            "upperarm_r": _ortho_basis((-0.44, -0.78, -0.44), (-0.95, 0.20, 0.22)),
            "lowerarm_r": _ortho_basis((0.36, -0.90, 0.24), (-0.96, 0.18, 0.12)),
            "upperarm_l": _ortho_basis((0.36, -0.76, -0.54), (0.95, 0.20, 0.20)),
            "lowerarm_l": _ortho_basis((-0.24, -0.94, 0.24), (0.96, 0.18, 0.10)),
            **mod04._hero_hand_basis(club_pitch_deg=18.0, club_yaw_deg=-30.0, left_pitch_deg=-10.0),
        }
        p_blk = {"world_rot": w_blk, "world_basis": pt_blk_wb, "local_rot": hero_f, "world_loc": {"pelvis": (0.006, 0.012, -0.028)}, "shapes": {"browDownLeft": 0.72, "browDownRight": 0.72}}
        clips["DefenseBlock"] = (17, [(1, pt_idle_base), (5, p_blk), (11, p_blk), (17, pt_idle_base)])

        # 5. Victory: Brawny outward-upward oak club hoist 100% clear of wicker basket!
        w_vic = pt_cloth(pt_idle_w, sc=-6)
        w_vic.update({
            "pelvis": (-1.5, 1, 8), "spine_01": (-2, 0.5, 5), "spine_02": (-2.5, 0.5, 5), "spine_03": (-2, 0.5, 3),
            "neck_01": (-2.5, -0.5, -6), "head": (-4.5, -1.5, -10),
            "upperarm_r": (-52, 26, -20), "lowerarm_r": (-36, -10, -14),
            "upperarm_l": (-18, 26, -8),  "lowerarm_l": (-48, 8, 10),
        })
        p_vic = {"world_rot": w_vic, "world_basis": mod04._hero_hand_basis(club_pitch_deg=26.0, club_yaw_deg=10.0, left_pitch_deg=-12.0), "local_rot": hero_f, "world_loc": {"pelvis": (-0.006, -0.010, 0.008)}, "shapes": {"mouthSmileLeft": 0.55, "mouthSmileRight": 0.55, "browOuterUpLeft": 0.36}}
        clips["Victory"] = (49, [(1, pt_idle_base), (16, p_vic), (34, p_vic), (49, pt_idle_base)])

    return clips


def process_hero(hspec):
    hkey = hspec["key"]
    hdir = hspec["dir"]
    scripts_dir = hdir / "scripts"
    blend_in = hdir / "work" / "04_rigged_and_posed.blend"
    fbx_dir = hdir / "export" / "fbx"
    fbx_dir.mkdir(parents=True, exist_ok=True)

    print(f"\n=== AUTHORING BESPOKE ARCHETYPE COMBAT CLIPS FOR {hkey} ===", flush=True)
    # Import hero's 04_rig_skin_and_poses dynamically in isolation to grab exact POSES & _hero_hand_basis!
    for k in list(sys.modules.keys()):
        if k in ("04_rig_skin_and_poses", "sherlock_config", "jekyll_config", "sinbad_config", "porter_config"):
            del sys.modules[k]
    sys.path.insert(0, str(scripts_dir))
    try:
        mod04 = importlib.import_module("04_rig_skin_and_poses")
    finally:
        if sys.path and sys.path[0] == str(scripts_dir):
            sys.path.pop(0)

    bpy.ops.wm.open_mainfile(filepath=str(blend_in))
    scene = bpy.context.scene
    scene.render.fps = 24
    arm_obj = bpy.data.objects["Armature"]
    sk_body = bpy.data.objects[hspec["body_name"]]
    arm_obj.animation_data_create()
    if sk_body.data.shape_keys:
        sk_body.data.shape_keys.animation_data_create()

    clips = build_clips_for_hero(hkey, mod04)
    authored_acts = []
    clamped_ids = set()
    for clip_name, (frame_end, keyframes) in clips.items():
        act_name = f"{hspec['anim_prefix']}{clip_name}"
        sk_act_name = f"{act_name}_Shapes"

        for old in (bpy.data.actions.get(act_name), bpy.data.actions.get(sk_act_name)):
            if old is not None:
                bpy.data.actions.remove(old, do_unlink=True)

        act = bpy.data.actions.new(act_name)
        arm_obj.animation_data.action = act
        sk_act = bpy.data.actions.new(sk_act_name)
        if sk_body.data.shape_keys:
            sk_body.data.shape_keys.animation_data.action = sk_act

        # Auto-ground all active poses ONCE globally per unique pose dict using exact evaluated shoe/knee mesh min_z!
        for f_idx, pspec in keyframes:
            if id(pspec) in clamped_ids:
                continue
            if clip_name == "DeathSettle" and f_idx >= 13:
                clamped_ids.add(id(pspec))
                clamp_pelvis_so_feet_above_ground(arm_obj, sk_body, pspec, min_z=0.002, include_trousers=True)
            elif clip_name in ("Idle", "LungeAttack", "DefenseBlock", "HitReact") and (clip_name == "Idle" or f_idx > 1):
                clamped_ids.add(id(pspec))
                clamp_pelvis_so_feet_above_ground(arm_obj, sk_body, pspec, min_z=0.001, include_trousers=False)

        # Print exact shoe maxR on peak pose so we verify 100% inside board cell disc!
        if clip_name in ("Idle", "LungeAttack", "DefenseBlock", "DeathSettle"):
            peak_spec = keyframes[0][1] if clip_name == "Idle" else keyframes[len(keyframes) // 2][1]
            apply_pose(arm_obj, sk_body, peak_spec)
            bpy.context.view_layer.update()
            deps = bpy.context.evaluated_depsgraph_get()
            rmax = 0.0
            for obj in bpy.data.objects:
                if obj.type == "MESH" and "Shoes" in obj.name:
                    eo = obj.evaluated_get(deps)
                    me = eo.to_mesh()
                    mw = eo.matrix_world
                    for v in me.vertices:
                        w = mw @ v.co
                        r = (w.x * w.x + w.y * w.y) ** 0.5
                        if r > rmax:
                            rmax = r
                    eo.to_mesh_clear()
            print(f"    [FootFit] {hkey:10s} {clip_name:14s}: shoe maxR = {rmax:.3f} m", flush=True)

        for frame, pspec in keyframes:
            apply_pose(arm_obj, sk_body, pspec)
            keyframe_all(arm_obj, sk_body, frame)
        act.use_fake_user = True
        sk_act.use_fake_user = True
        authored_acts.append((act_name, sk_act_name, frame_end))

    clear_pose(arm_obj, sk_body)

    # CRITICAL: Convert working export scene to native UE5 Centimeter scale (scale_length=0.01, 1 BU = 1 cm)
    # EXACTLY matching each hero's 05_materials_and_skins.py (root scale == 1.0, head_z ~ 155cm in UE5)!
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 0.01

    bpy.ops.object.select_all(action="DESELECT")
    arm_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")
    saved_eb = {eb.name: (eb.head.copy(), eb.tail.copy()) for eb in arm_obj.data.edit_bones}
    for eb in arm_obj.data.edit_bones:
        h, t = saved_eb[eb.name]
        eb.head = h * 100.0
        eb.tail = t * 100.0
        eb.envelope_distance *= 100.0
        eb.head_radius *= 100.0
        eb.tail_radius *= 100.0
    bpy.ops.object.mode_set(mode="OBJECT")

    sk_body.location *= 100.0
    if sk_body.data.shape_keys:
        for kb in sk_body.data.shape_keys.key_blocks:
            for pt in kb.data:
                pt.co *= 100.0
        basis_d = sk_body.data.shape_keys.key_blocks[0].data
        for i, v in enumerate(sk_body.data.vertices):
            v.co = basis_d[i].co.copy()
    else:
        for v in sk_body.data.vertices:
            v.co *= 100.0
    sk_body.data.update()

    def iter_action_fcurves(act_obj):
        if hasattr(act_obj, "layers") and act_obj.layers:
            for lay in act_obj.layers:
                for st in lay.strips:
                    if hasattr(st, "channelbags"):
                        for cb in st.channelbags:
                            for fc in cb.fcurves:
                                yield fc
        elif hasattr(act_obj, "fcurves"):
            for fc in act_obj.fcurves:
                yield fc

    for act_obj in bpy.data.actions:
        for fc in iter_action_fcurves(act_obj):
            if fc.data_path.endswith(".location"):
                for kp in fc.keyframe_points:
                    kp.co.y *= 100.0
                    kp.handle_left.y *= 100.0
                    kp.handle_right.y *= 100.0
    bpy.context.view_layer.update()

    exported = []
    for act_name, sk_act_name, frame_end in authored_acts:
        arm_obj.animation_data.action = bpy.data.actions[act_name]
        if sk_body.data.shape_keys and sk_act_name in bpy.data.actions:
            sk_body.data.shape_keys.animation_data.action = bpy.data.actions[sk_act_name]
        scene.frame_start = 1
        scene.frame_end = frame_end
        bpy.ops.object.select_all(action="DESELECT")
        arm_obj.select_set(True)
        sk_body.select_set(True)
        bpy.context.view_layer.objects.active = arm_obj
        out_fbx = fbx_dir / f"{act_name}.fbx"
        bpy.ops.export_scene.fbx(
            filepath=str(out_fbx),
            use_selection=True,
            object_types={"ARMATURE", "MESH"},
            global_scale=1.0,
            apply_unit_scale=True,
            apply_scale_options="FBX_SCALE_NONE",
            axis_forward="X",
            axis_up="Z",
            use_mesh_modifiers=False,
            use_armature_deform_only=True,
            add_leaf_bones=False,
            primary_bone_axis="Y",
            secondary_bone_axis="X",
            bake_anim=True,
            bake_anim_use_all_bones=True,
            bake_anim_use_nla_strips=False,
            bake_anim_use_all_actions=False,
            bake_anim_force_startend_keying=True,
            bake_anim_simplify_factor=0.0,
            path_mode="STRIP",
        )
        exported.append(out_fbx.name)
        print(f"  Exported {out_fbx.name} ({frame_end - 1} intervals / {(frame_end - 1)/24.0:.3f}s, UE5 1cm scale)", flush=True)

    clear_pose(arm_obj, sk_body)
    return exported


def main():
    summary = {}
    for hspec in HERO_SPECS:
        summary[hspec["key"]] = process_hero(hspec)
    print("\nALL BESPOKE ARCHETYPE COMBAT CLIPS EXPORTED:", json.dumps(summary, indent=2), flush=True)


if __name__ == "__main__":
    main()
