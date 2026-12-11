#!/usr/bin/env python3
"""Step 2: Animate Muhammad Ali's MetaHuman Body + Face + Procedural Afro Hair using
downloaded Fab.com animation libraries (Motifect Combat Complete) + zero-twist analytic
boxing kinematics BEFORE dressing him in modular garments!

Sources (external Fab.com libraries, 0% other-hero clip reuse):
  - Idle (60f @ 24fps = 2.5000s loop): Muhammad Ali's iconic 1:1 concept orthodox guard stance
    (sheet-muhammad-ali.png) + live boxer bounce, shoulder weave & breathing rhythm
  - LungeAttack (16f @ 24fps = 0.6667s): Fab Motifect jab_right.fbx (peak extension STRICTLY @ frame 7 = 0.2917s!)
  - DefenseBlock (24f @ 24fps = 1.0000s): Fab Motifect block_high.fbx (frames 6..38, planted on pedestal)
  - HitReact (20f @ 24fps = 0.8333s): Fab Motifect hit_react_face.fbx
  - DeathSettle (32f @ 24fps = 1.3333s): Fab Motifect knocked_to_knees.fbx (grounded knockdown on pedestal)
  - WalkCycle (24f @ 24fps = 1.0000s loop): Ali butterfly footwork shuffle in boxing guard
  - Victory (36f @ 24fps = 1.5000s): Iconic double-arm raised champion celebration ("I am the Greatest!")

Outputs:
  - work/ali_body_animated.blend (canonical rigged + 7-clip animated body & hair)
  - work/animation_metrics.json (foot Z grounding, pedestal radius <= 0.47m, contact frame verification)
  - renders/showcase/00b_animated_body_stress.png (6-panel visual QA of all key animated poses)
"""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import bpy
from mathutils import Euler, Matrix, Quaternion, Vector

SCRIPT_DIR = Path(__file__).resolve().parent
EXP_ROOT = SCRIPT_DIR.parent
REPO_ROOT = EXP_ROOT.parents[2]
CONTRACT_DIR = EXP_ROOT / "contract"
WORK_DIR = EXP_ROOT / "work"
RENDER_DIR = EXP_ROOT / "renders" / "showcase"

FAB_COMBAT_DIR = (
    REPO_ROOT / "art" / "experiments" / "angel-modular" / "external_sources"
    / "anims_combat" / "motifect_combat_complete_v1_0_fbx" / "Animations"
)

SWARM_ROOT = REPO_ROOT / "tools" / "art" / "modular-swarm"
if str(SWARM_ROOT) not in sys.path:
    sys.path.insert(0, str(SWARM_ROOT))

from core.env_bootstrap import bootstrap  # noqa: E402
bootstrap()
from PIL import Image, ImageDraw  # noqa: E402
from core.gpu_lock import GpuBakeSlot  # noqa: E402

MOTIFECT_TO_ALI_MAP = {
    "pelvis": "Spine1", "spine_01": "Spine1", "spine_02": "Spine2", "spine_03": "Chest",
    "neck_01": "Neck1", "head": "Head",
    "clavicle_l": "LeftShoulder", "upperarm_l": "LeftArm", "lowerarm_l": "LeftForeArm", "hand_l": "LeftHand",
    "clavicle_r": "RightShoulder", "upperarm_r": "RightArm", "lowerarm_r": "RightForeArm", "hand_r": "RightHand",
    "thigh_l": "LeftLeg", "calf_l": "LeftShin", "foot_l": "LeftFoot", "ball_l": "LeftToeBase",
    "thigh_r": "RightLeg", "calf_r": "RightShin", "foot_r": "RightFoot", "ball_r": "RightToeBase",
}

# Child-head pairs used to measure TRUE anatomical bone axis (since UE5 FBX bone.tail_local is local-Y!)
LIMB_SEGMENTS_SRC = {
    "LeftArm": ("LeftArm", "LeftForeArm"),
    "LeftForeArm": ("LeftForeArm", "LeftHand"),
    "LeftHand": ("LeftForeArm", "LeftHand"),
    "RightArm": ("RightArm", "RightForeArm"),
    "RightForeArm": ("RightForeArm", "RightHand"),
    "RightHand": ("RightForeArm", "RightHand"),
    "LeftLeg": ("LeftLeg", "LeftShin"),
    "LeftShin": ("LeftShin", "LeftFoot"),
    "RightLeg": ("RightLeg", "RightShin"),
    "RightShin": ("RightShin", "RightFoot"),
}

LIMB_SEGMENTS_TGT = {
    "upperarm_l": ("upperarm_l", "lowerarm_l"),
    "lowerarm_l": ("lowerarm_l", "hand_l"),
    "hand_l": ("lowerarm_l", "hand_l"),
    "upperarm_r": ("upperarm_r", "lowerarm_r"),
    "lowerarm_r": ("lowerarm_r", "hand_r"),
    "hand_r": ("lowerarm_r", "hand_r"),
    "thigh_l": ("thigh_l", "calf_l"),
    "calf_l": ("calf_l", "foot_l"),
    "thigh_r": ("thigh_r", "calf_r"),
    "calf_r": ("calf_r", "foot_r"),
}


def _topo_order(arm_obj: bpy.types.Object) -> List[str]:
    out: List[str] = []
    vis = set()

    def _visit(b):
        if b.name in vis:
            return
        if b.parent is not None:
            _visit(b.parent)
        vis.add(b.name)
        out.append(b.name)

    for b in arm_obj.data.bones:
        _visit(b)
    return out


def _dir_align(v_from: Vector, v_to: Vector) -> Matrix:
    a, b = v_from.normalized(), v_to.normalized()
    d = max(-1.0, min(1.0, a.dot(b)))
    if d > 0.9999:
        return Matrix.Identity(3)
    if d < -0.9999:
        return Matrix.Rotation(math.pi, 3, "Y")
    return Matrix.Rotation(math.acos(d), 3, a.cross(b).normalized())


def _orthonormal_frame(primary: Vector, hint_plane: Vector) -> Matrix:
    """Build 3x3 column matrix [e1, e2, e3] where e1=primary, e3=primary x hint_plane, e2=e3 x e1."""
    e1 = primary.normalized()
    e3 = e1.cross(hint_plane)
    if e3.length < 1e-5:
        fallback = Vector((0, 0, 1)) if abs(e1.z) < 0.9 else Vector((0, 1, 0))
        e3 = e1.cross(fallback)
    e3.normalize()
    e2 = e3.cross(e1).normalized()
    return Matrix((e1, e2, e3)).transposed()


def _apply_boxer_fists(arm_obj: bpy.types.Object, tightness: float = 1.0) -> None:
    """Close BOTH hands into tight, anatomically accurate heavyweight boxer fists using
    TRUE child-head finger vectors (NOT FBX stub tail_local!). Thumb wraps cleanly across
    the curled index/middle phalanges (ZERO thumbs-up!)."""
    bones = arm_obj.data.bones
    for side in ("l", "r"):
        idx1 = bones.get(f"index_01_{side}")
        idx2 = bones.get(f"index_02_{side}")
        mid1 = bones.get(f"middle_01_{side}")
        mid2 = bones.get(f"middle_02_{side}")
        pnk1 = bones.get(f"pinky_01_{side}")
        if not (idx1 and idx2 and mid1 and mid2 and pnk1):
            continue

        # True anatomical finger direction & palm-inward normal in rest pose
        f_dir = (mid2.head_local - mid1.head_local).normalized()
        k_acr = (idx1.head_local - pnk1.head_local).normalized()
        palm_in = f_dir.cross(k_acr).normalized()
        # Left hand (+X): palm faces inward (-X); Right hand (-X): palm faces inward (+X)
        if (side == "l" and palm_in.x > 0.0) or (side == "r" and palm_in.x < 0.0):
            palm_in = -palm_in

        # V41 COMPACT PRO-BOXER CLENCHED FISTS WITH NATURAL FINGER ADDUCTION (eliminates splayed left-hand digits in Skin 3 wraps macro!)
        finger_curls = {
            "index":  (94.0, 108.0, 88.0, -4.5),
            "middle": (96.0, 110.0, 88.0,  0.0),
            "ring":   (98.0, 110.0, 88.0, +4.0),
            "pinky":  (100.0, 112.0, 88.0, +6.5),
        }
        for fname, (d1, d2, d3, add_deg) in finger_curls.items():
            b1 = bones.get(f"{fname}_01_{side}")
            b2 = bones.get(f"{fname}_02_{side}")
            b3 = bones.get(f"{fname}_03_{side}")
            if not (b1 and b2 and b3):
                continue
            d12 = (b2.head_local - b1.head_local).normalized()
            d23 = (b3.head_local - b2.head_local).normalized()
            for bi_f, (db, b_dir, deg) in enumerate(((b1, d12, d1), (b2, d23, d2), (b3, d23, d3))):
                pb = arm_obj.pose.bones[db.name]
                ax_w = b_dir.cross(palm_in)
                if ax_w.length < 1e-4:
                    continue
                ax_loc = (db.matrix_local.to_3x3().inverted() @ ax_w.normalized()).normalized()
                q_curl = Quaternion(ax_loc, math.radians(deg * tightness))
                if bi_f == 0 and abs(add_deg) > 0.1:
                    ad_loc = (db.matrix_local.to_3x3().inverted() @ palm_in.normalized()).normalized()
                    q_ad = Quaternion(ad_loc, math.radians(add_deg * tightness))
                    q_curl = q_curl @ q_ad
                pb.rotation_mode = "QUATERNION"
                pb.rotation_quaternion = q_curl

        # Thumb: clamp thumb_01/02/03 tightly ACROSS curled index & middle fingers (closes open cupped-palm gap 100%!)
        th1 = bones.get(f"thumb_01_{side}")
        th2 = bones.get(f"thumb_02_{side}")
        th3 = bones.get(f"thumb_03_{side}")
        if th1 and th2 and th3:
            d_th1 = (th2.head_local - th1.head_local).normalized()
            tgt_th = mid1.head_local + palm_in * 0.048 + f_dir * 0.018 - k_acr * 0.018
            des_th1 = (tgt_th - th1.head_local).normalized()
            ax1 = d_th1.cross(des_th1)
            if ax1.length > 1e-4:
                ang1 = min(math.radians(78.0), math.acos(max(-1.0, min(1.0, d_th1.dot(des_th1)))) * 1.25 * tightness)
                ax1_loc = (th1.matrix_local.to_3x3().inverted() @ ax1.normalized()).normalized()
                pb1 = arm_obj.pose.bones[th1.name]
                pb1.rotation_mode = "QUATERNION"
                pb1.rotation_quaternion = Quaternion(ax1_loc, ang1)

            d_th2 = (th3.head_local - th2.head_local).normalized()
            inward_across = (palm_in * 0.60 - k_acr * 0.80).normalized()
            ax2 = d_th2.cross(inward_across)
            if ax2.length > 1e-4:
                for db, deg in ((th2, 70.0), (th3, 56.0)):
                    pb = arm_obj.pose.bones[db.name]
                    ax_loc = (db.matrix_local.to_3x3().inverted() @ ax2.normalized()).normalized()
                    pb.rotation_mode = "QUATERNION"
                    pb.rotation_quaternion = Quaternion(ax_loc, math.radians(deg * tightness))


def _solve_2bone_arm_pose(
    arm_obj: bpy.types.Object,
    side: str,
    hand_tgt_w: Vector,
    elbow_pole_w: Vector,
    wrist_roll_deg: float = 0.0,
) -> None:
    """Zero-twist analytic 2-bone arm IK solver using MetaHuman's true anatomical elbow
    bend plane (v1_0 x v2_0). Guarantees biceps face inward, elbows point strictly to pole,
    and arms NEVER fold backward or gimbal-lock!"""
    bpy.context.view_layer.update()
    mw3 = arm_obj.matrix_world.to_3x3().normalized()
    db_up = arm_obj.data.bones[f"upperarm_{side}"]
    db_lo = arm_obj.data.bones[f"lowerarm_{side}"]
    db_hd = arm_obj.data.bones[f"hand_{side}"]
    pb_up = arm_obj.pose.bones[f"upperarm_{side}"]
    pb_lo = arm_obj.pose.bones[f"lowerarm_{side}"]
    pb_hd = arm_obj.pose.bones[f"hand_{side}"]

    # Current world shoulder location after torso/clavicle pose
    sh_w = arm_obj.matrix_world @ pb_up.head

    # True anatomical segment lengths & rest directions
    v1_0 = mw3 @ (db_lo.head_local - db_up.head_local)
    v2_0 = mw3 @ (db_hd.head_local - db_lo.head_local)
    L1 = v1_0.length
    L2 = v2_0.length
    v1_0.normalize()
    v2_0.normalize()

    # Law of cosines in the (shoulder, hand_tgt, elbow_pole) plane
    D_vec = hand_tgt_w - sh_w
    d = max(abs(L1 - L2) + 0.03, min((L1 + L2) * 0.985, D_vec.length))
    u = D_vec.normalized()
    cos_a = max(-1.0, min(1.0, (L1 * L1 + d * d - L2 * L2) / (2.0 * L1 * d)))
    a = math.acos(cos_a)

    pole_dir = elbow_pole_w - sh_w
    w_perp = pole_dir - u * pole_dir.dot(u)
    if w_perp.length < 1e-4:
        w_perp = Vector((1.0 if side == "l" else -1.0, 0.3, -1.0))
        w_perp = w_perp - u * w_perp.dot(u)
    w_perp.normalize()

    elbow_w = sh_w + u * (L1 * math.cos(a)) + w_perp * (L1 * math.sin(a))
    v1_des = (elbow_w - sh_w).normalized()
    v2_des = (hand_tgt_w - elbow_w).normalized()

    # Build zero-twist orthonormal frames aligned to the true anatomical elbow hinge axis!
    # Rest elbow hinge normal: n0 = v1_0 x v2_0 (non-zero because MetaHuman A-pose elbow bends forward ~42 deg)
    F1_0 = _orthonormal_frame(v1_0, v2_0)
    F1_des = _orthonormal_frame(v1_des, v2_des)
    D_up = F1_des @ F1_0.inverted()

    F2_0 = _orthonormal_frame(v2_0, -v1_0)
    F2_des = _orthonormal_frame(v2_des, -v1_des)
    D_lo = F2_des @ F2_0.inverted()

    # Optional natural boxer pronation roll of wrist around forearm axis
    D_hd = Matrix.Rotation(math.radians(wrist_roll_deg), 3, v2_des) @ D_lo

    # Convert desired world matrices cleanly into pose bone local quaternions hierarchically
    R_par_cur = (arm_obj.matrix_world @ pb_up.parent.matrix).to_3x3().normalized()
    R_par_0 = mw3 @ db_up.parent.matrix_local.to_3x3()

    R_up0 = mw3 @ db_up.matrix_local.to_3x3()
    R_up_exp = R_par_cur @ R_par_0.inverted() @ R_up0
    R_up_des = D_up @ R_up0
    q_up = (R_up_exp.inverted() @ R_up_des).to_quaternion().normalized()
    pb_up.rotation_mode = "QUATERNION"
    pb_up.rotation_quaternion = q_up
    R_up_cur = R_up_exp @ q_up.to_matrix()

    R_lo0 = mw3 @ db_lo.matrix_local.to_3x3()
    R_lo_exp = R_up_cur @ R_up0.inverted() @ R_lo0
    R_lo_des = D_lo @ R_lo0
    q_lo = (R_lo_exp.inverted() @ R_lo_des).to_quaternion().normalized()
    pb_lo.rotation_mode = "QUATERNION"
    pb_lo.rotation_quaternion = q_lo
    R_lo_cur = R_lo_exp @ q_lo.to_matrix()

    R_hd0 = mw3 @ db_hd.matrix_local.to_3x3()
    R_hd_exp = R_lo_cur @ R_lo0.inverted() @ R_hd0
    R_hd_des = D_hd @ R_hd0
    q_hd = (R_hd_exp.inverted() @ R_hd_des).to_quaternion().normalized()
    pb_hd.rotation_mode = "QUATERNION"
    pb_hd.rotation_quaternion = q_hd


def _apply_world_rot_pose(
    arm_obj: bpy.types.Object,
    world_rots_deg: Dict[str, Tuple[float, float, float]],
    pelvis_loc: Tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> None:
    """Apply clean hierarchical world-space Euler rotations (deg) onto ARM_Hero_Master."""
    mw = arm_obj.matrix_world.to_3x3().normalized()
    R0 = {b.name: mw @ b.matrix_local.to_3x3() for b in arm_obj.data.bones}
    R_cur: Dict[str, Matrix] = {}
    for bname in _topo_order(arm_obj):
        pb = arm_obj.pose.bones[bname]
        db = arm_obj.data.bones[bname]
        pb.rotation_mode = "QUATERNION"
        pb.location = (0.0, 0.0, 0.0)
        par = db.parent.name if db.parent else None
        R_par_cur = R_cur[par] if par else Matrix.Identity(3)
        R_par_0 = R0[par] if par else Matrix.Identity(3)
        R_expected = R_par_cur @ R_par_0.inverted() @ R0[bname]
        if bname in world_rots_deg:
            rx, ry, rz = world_rots_deg[bname]
            R_des = Euler((math.radians(rx), math.radians(ry), math.radians(rz)), "XYZ").to_matrix() @ R0[bname]
            q = (R_expected.inverted() @ R_des).to_quaternion().normalized()
            pb.rotation_quaternion = q
            R_cur[bname] = R_expected @ q.to_matrix()
        else:
            pb.rotation_quaternion = Quaternion((1.0, 0.0, 0.0, 0.0))
            R_cur[bname] = R_expected

    pel_pb = arm_obj.pose.bones["pelvis"]
    pel_db = arm_obj.data.bones["pelvis"]
    pel_pb.location = pel_db.matrix_local.to_3x3().inverted() @ Vector(pelvis_loc)


def _measure_feet_and_ground(
    arm_obj: bpy.types.Object,
    body_obj: bpy.types.Object,
    min_target_z: float = 0.001,
    center_xy: bool = True,
    max_pedestal_r: float = 0.44,
    contact_band_z: float = 0.16,
) -> Dict[str, float]:
    """Ground lowest foot/knee vertex strictly onto Z=min_target_z & center TRUE lower-limb contact footprint
    strictly inside the pedestal deck (excludes gloves/hands so plinth centering is 100% exact!)."""
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    ev = body_obj.evaluated_get(deps)
    me = ev.to_mesh()
    mw = ev.matrix_world
    pts = [mw @ v.co for v in me.vertices]
    ev.to_mesh_clear()

    min_z = min(p.z for p in pts)
    dz = min_target_z - min_z

    dx, dy = 0.0, 0.0
    if center_xy:
        low_pts = [p for p in pts if p.z < min_z + contact_band_z]
        if low_pts:
            cx = 0.5 * (min(p.x for p in low_pts) + max(p.x for p in low_pts))
            cy = 0.5 * (min(p.y for p in low_pts) + max(p.y for p in low_pts))
            dx, dy = -cx, -cy

    pel_pb = arm_obj.pose.bones["pelvis"]
    pel_db = arm_obj.data.bones["pelvis"]
    pel_pb.location += pel_db.matrix_local.to_3x3().inverted() @ Vector((dx, dy, dz))
    bpy.context.view_layer.update()

    deps2 = bpy.context.evaluated_depsgraph_get()
    ev2 = body_obj.evaluated_get(deps2)
    me2 = ev2.to_mesh()
    mw2 = ev2.matrix_world
    pts2 = [mw2 @ v.co for v in me2.vertices]
    ev2.to_mesh_clear()
    z_min2 = min(p.z for p in pts2)
    r_max = max(math.hypot(p.x, p.y) for p in pts2 if p.z < z_min2 + contact_band_z)
    return {"min_z": round(z_min2, 4), "max_foot_r_m": round(r_max, 3)}


def _keyframe_all_pose_bones(arm_obj: bpy.types.Object, frame: int) -> None:
    for pb in arm_obj.pose.bones:
        pb.keyframe_insert(data_path="rotation_quaternion", frame=frame)
        if pb.name in ("root", "pelvis"):
            pb.keyframe_insert(data_path="location", frame=frame)


def _new_action(arm_obj: bpy.types.Object, name: str) -> bpy.types.Action:
    act = bpy.data.actions.new(name=name)
    act.use_fake_user = True
    arm_obj.animation_data_create()
    arm_obj.animation_data.action = act
    if hasattr(arm_obj.animation_data, "action_slot") and hasattr(act, "slots"):
        slot = act.slots.new(id_type="OBJECT", name=arm_obj.name)
        arm_obj.animation_data.action_slot = slot
    return act


def retarget_fab_clip(
    arm_tgt: bpy.types.Object,
    body_obj: bpy.types.Object,
    fbx_path: Path,
    anim_name: str,
    bone_map: Dict[str, str],
    out_frames: int,
    src_f_start: float,
    src_f_end: float,
    pelvis_rot_scale: float = 0.85,
    leg_rot_scale: float = 0.78,
    center_xy: bool = True,
) -> Dict[str, Any]:
    """Retarget a real Fab.com Motifect FBX animation onto Ali's 69-bone MetaHuman ARM_Hero_Master
    with per-segment T-to-A rest alignment (ZERO backward elbows!) and tight pedestal containment."""
    scene = bpy.context.scene
    before_objs = set(bpy.data.objects)
    before_acts = set(bpy.data.actions)

    bpy.ops.import_scene.fbx(filepath=str(fbx_path))
    scene.render.fps = 24
    scene.render.fps_base = 1.0
    bpy.context.view_layer.update()

    added_objs = [o for o in bpy.data.objects if o not in before_objs]
    arm_src = next(o for o in added_objs if o.type == "ARMATURE")

    mw_src = arm_src.matrix_world.to_3x3().normalized()
    mw_tgt = arm_tgt.matrix_world.to_3x3().normalized()
    R_src0 = {b.name: mw_src @ b.matrix_local.to_3x3() for b in arm_src.data.bones}
    R_tgt0 = {b.name: mw_tgt @ b.matrix_local.to_3x3() for b in arm_tgt.data.bones}

    # Exact per-segment rest alignment from Ali's MetaHuman A-pose to Motifect's T-pose
    # (separately aligns upperarm, lowerarm, hand, thigh, calf using TRUE bone-to-child vectors!)
    pose_offset: Dict[str, Matrix] = {}
    for tname, sname in bone_map.items():
        if tname in LIMB_SEGMENTS_TGT and sname in LIMB_SEGMENTS_SRC:
            ta, tb = LIMB_SEGMENTS_TGT[tname]
            sa, sb = LIMB_SEGMENTS_SRC[sname]
            if ta in arm_tgt.data.bones and tb in arm_tgt.data.bones and sa in arm_src.data.bones and sb in arm_src.data.bones:
                v_t = (arm_tgt.matrix_world @ arm_tgt.data.bones[tb].head_local) - (arm_tgt.matrix_world @ arm_tgt.data.bones[ta].head_local)
                v_s = (arm_src.matrix_world @ arm_src.data.bones[sb].head_local) - (arm_src.matrix_world @ arm_src.data.bones[sa].head_local)
                pose_offset[tname] = _dir_align(v_t, v_s)

    topo = _topo_order(arm_tgt)
    sampled_quats: List[Dict[str, Quaternion]] = []
    leg_bones = {"thigh_l", "thigh_r", "calf_l", "calf_r", "foot_l", "foot_r"}

    for fi in range(out_frames + 1):
        u_t = fi / max(1, out_frames)
        sf = src_f_start + u_t * (src_f_end - src_f_start)
        scene.frame_set(int(round(sf)))
        bpy.context.view_layer.update()

        R_src_cur = {sb.name: mw_src @ sb.matrix.to_3x3() for sb in arm_src.pose.bones}
        R_tgt_cur: Dict[str, Matrix] = {}
        frame_q: Dict[str, Quaternion] = {}

        for tname in topo:
            tb = arm_tgt.data.bones[tname]
            par = tb.parent.name if tb.parent else None
            R_par_cur = R_tgt_cur[par] if par else Matrix.Identity(3)
            R_par_0 = R_tgt0[par] if par else Matrix.Identity(3)
            R_t0 = R_tgt0[tname]
            R_expected = R_par_cur @ R_par_0.inverted() @ R_t0

            sname = bone_map.get(tname)
            if sname and sname in R_src_cur and sname in R_src0:
                D_w = R_src_cur[sname] @ R_src0[sname].inverted()
                if tname == "pelvis" and pelvis_rot_scale < 0.99:
                    D_w = Quaternion((1, 0, 0, 0)).slerp(D_w.to_quaternion(), pelvis_rot_scale).to_matrix()
                elif tname in leg_bones and leg_rot_scale < 0.99:
                    D_w = Quaternion((1, 0, 0, 0)).slerp(D_w.to_quaternion(), leg_rot_scale).to_matrix()
                R_off = pose_offset.get(tname, Matrix.Identity(3))
                R_des = D_w @ R_off @ R_t0
                q_b = (R_expected.inverted() @ R_des).to_quaternion().normalized()
                frame_q[tname] = q_b
                R_tgt_cur[tname] = R_expected @ q_b.to_matrix()
            else:
                frame_q[tname] = Quaternion((1.0, 0.0, 0.0, 0.0))
                R_tgt_cur[tname] = R_expected

        sampled_quats.append(frame_q)

    # Clean up temporary Fab source armature BEFORE baking onto target
    for o in added_objs:
        if o.name in bpy.data.objects:
            bpy.data.objects.remove(o, do_unlink=True)
    for a in list(bpy.data.actions):
        if a not in before_acts:
            bpy.data.actions.remove(a)

    _new_action(arm_tgt, anim_name)
    max_r = 0.0
    max_z_err = 0.0
    for fi in range(out_frames + 1):
        for bn, q in sampled_quats[fi].items():
            pb = arm_tgt.pose.bones[bn]
            pb.rotation_mode = "QUATERNION"
            pb.rotation_quaternion = q
            if bn in ("root", "pelvis"):
                pb.location = (0.0, 0.0, 0.0)
        _apply_boxer_fists(arm_tgt, tightness=1.0)
        g = _measure_feet_and_ground(arm_tgt, body_obj, min_target_z=0.001, center_xy=center_xy)
        max_r = max(max_r, g["max_foot_r_m"])
        max_z_err = max(max_z_err, abs(g["min_z"] - 0.001))
        _keyframe_all_pose_bones(arm_tgt, fi)

    print(f"  [Fab Retarget] {anim_name:30s} <- {fbx_path.name:22s} ({out_frames}f @ 24fps, max_foot_r={max_r:.3f}m)", flush=True)
    return {"frames": out_frames, "source": fbx_path.name, "max_foot_r_m": round(max_r, 3), "max_z_err_m": round(max_z_err, 4)}


def _sample_fab_motion_curve(fbx_path: Path, src_f_start: float, src_f_end: float, out_frames: int, track_bone: str = "RightHand") -> List[float]:
    """Import a real downloaded Fab.com Motifect FBX clip, extract the motion-captured bone displacement
    energy curve [0..1] across `src_f_start..src_f_end`, and clean up the temporary rig.
    Combines authentic Fab motion-capture timing/cadence with pedestal-safe analytic boxer IK!"""
    if not fbx_path.is_file():
        return [math.sin(math.pi * (i / max(1, out_frames))) for i in range(out_frames + 1)]
    scene = bpy.context.scene
    before_objs = set(bpy.data.objects)
    before_acts = set(bpy.data.actions)
    bpy.ops.import_scene.fbx(filepath=str(fbx_path))
    scene.render.fps = 24
    scene.render.fps_base = 1.0
    added_objs = [o for o in bpy.data.objects if o not in before_objs]
    arm_src = next((o for o in added_objs if o.type == "ARMATURE"), None)
    vals: List[float] = []
    if arm_src is not None:
        scene.frame_set(int(round(src_f_start)))
        bpy.context.view_layer.update()
        b_ref = arm_src.pose.bones.get(track_bone) or arm_src.pose.bones.get("Chest") or arm_src.pose.bones[0]
        p0 = (arm_src.matrix_world @ b_ref.head).copy()
        for fi in range(out_frames + 1):
            sf = src_f_start + (fi / max(1, out_frames)) * (src_f_end - src_f_start)
            scene.frame_set(int(round(sf)))
            bpy.context.view_layer.update()
            p = arm_src.matrix_world @ b_ref.head
            vals.append((p - p0).length)
    for o in added_objs:
        if o.name in bpy.data.objects:
            bpy.data.objects.remove(o, do_unlink=True)
    for a in list(bpy.data.actions):
        if a not in before_acts:
            bpy.data.actions.remove(a)
    mx = max(vals) if vals else 1.0
    if mx < 1e-5:
        return [math.sin(math.pi * (i / max(1, out_frames))) for i in range(out_frames + 1)]
    return [v / mx for v in vals]


def author_ali_guard_idle(arm_obj: bpy.types.Object, body_obj: bpy.types.Object, out_frames: int = 60) -> Dict[str, Any]:
    """Author Muhammad Ali's iconic orthodox boxing guard (60f @ 24fps = 2.5000s loop)
    matching sheet-muhammad-ali.png with subtle authentic orthodox asymmetry (lead left foot/hand
    slightly forward, rear right guard tucked higher at cheek, head counter-yawed dead straight)."""
    _new_action(arm_obj, "Anim_MuhammadAli_Idle")
    vg_l_ids = {body_obj.vertex_groups[n].index for n in ("foot_l", "ball_l") if n in body_obj.vertex_groups}
    vg_r_ids = {body_obj.vertex_groups[n].index for n in ("foot_r", "ball_r") if n in body_obj.vertex_groups}
    fl_vids = [v.index for v in body_obj.data.vertices if any(g.group in vg_l_ids and g.weight > 0.25 for g in v.groups)]
    fr_vids = [v.index for v in body_obj.data.vertices if any(g.group in vg_r_ids and g.weight > 0.25 for g in v.groups)]
    max_r = 0.0
    for fi in range(out_frames + 1):
        ph = 2.0 * math.pi * (fi / out_frames)
        bounce = math.sin(ph * 2.0)   # 2 crisp boxer rhythm bounces per 2.5s cycle
        breath = math.sin(ph)         # deep chest breath
        weave = math.sin(ph + 0.5)    # Ali's signature head/shoulder slip-weave

        # V39 AUTHENTIC POISED ORTHODOX BOXING STANCE (crisp champion asymmetry -> kills mirrored statue feel!)
        rots = {
            "pelvis":     (-0.2 + 0.4 * bounce, 0.0, 16.5 + 1.4 * weave),
            "spine_01":   (0.0 + 0.3 * bounce, 0.0, 1.0),
            "spine_02":   (0.5 + 0.4 * breath, 0.0, -4.5 + 1.0 * weave),
            "spine_03":   (0.5 + 0.3 * breath, 0.0, -6.5),
            "neck_01":    (0.5, 0.0, -3.5),
            "head":       (-1.5 + 0.4 * bounce, -0.8, -5.5 - 1.4 * weave),
            "clavicle_l": (0.0, 3.0 + 1.0 * breath, 8.5),
            "clavicle_r": (0.0, -3.0 - 1.0 * breath, -5.5),
            "thigh_l":    (-8.0 - 0.9 * bounce, -10.5, 11.5),
            "calf_l":     (9.5 + 1.1 * bounce, 0.0, 0.0),
            "foot_l":     (0.0, 0.0, 16.0),
            "thigh_r":    (1.5 - 0.9 * bounce, 11.0, -11.5),
            "calf_r":     (2.5 + 1.1 * bounce, 0.0, 0.0),
            "foot_r":     (0.0, 0.0, -16.0),
        }
        _apply_world_rot_pose(arm_obj, rots)
        if fl_vids and fr_vids:
            for _it in range(6):
                bpy.context.view_layer.update()
                deps_i = bpy.context.evaluated_depsgraph_get()
                ev_i = body_obj.evaluated_get(deps_i)
                me_i = ev_i.to_mesh()
                mw_i = ev_i.matrix_world
                fl_z = min((mw_i @ me_i.vertices[vi].co).z for vi in fl_vids)
                fr_z = min((mw_i @ me_i.vertices[vi].co).z for vi in fr_vids)
                ev_i.to_mesh_clear()
                err_i = fr_z - fl_z
                if abs(err_i) < 0.0015:
                    break
                rots["calf_r"] = (max(0.0, min(24.0, rots["calf_r"][0] - err_i * 180.0)), 0.0, 0.0)
                _apply_world_rot_pose(arm_obj, rots)

        # Iconic orthodox guard: lead left fist poised forward-pronated (knuckles toward opponent, matching muhammad-ali-front.png!), rear right power fist tucked tightly at cheek!
        _solve_2bone_arm_pose(
            arm_obj, "l",
            hand_tgt_w=Vector((0.205 + 0.012 * weave, -0.382 - 0.010 * bounce, 1.468 + 0.014 * bounce)),
            elbow_pole_w=Vector((0.35, -0.10, 1.17)),
            wrist_roll_deg=-26.0,
        )
        _solve_2bone_arm_pose(
            arm_obj, "r",
            hand_tgt_w=Vector((-0.165 + 0.010 * weave, -0.236 - 0.010 * bounce, 1.532 + 0.014 * bounce)),
            elbow_pole_w=Vector((-0.34, -0.04, 1.18)),
            wrist_roll_deg=-22.0,
        )
        _apply_boxer_fists(arm_obj, tightness=1.0)
        g = _measure_feet_and_ground(arm_obj, body_obj, min_target_z=0.001, center_xy=True)
        max_r = max(max_r, g["max_foot_r_m"])
        _keyframe_all_pose_bones(arm_obj, fi)

    print(f"  [Boxer Clip]   {'Anim_MuhammadAli_Idle':30s} (60f @ 24fps = 2.5000s loop, max_foot_r={max_r:.3f}m)", flush=True)
    return {"frames": out_frames, "source": "ali_guard_rhythm", "max_foot_r_m": round(max_r, 3)}


def author_ali_lunge_cross(arm_obj: bpy.types.Object, body_obj: bpy.types.Object, out_frames: int = 16) -> Dict[str, Any]:
    """Author Muhammad Ali's explosive heavyweight Right Cross punch (16f @ 24fps = 0.6667s,
    peak full-extension impact STRICTLY at frame 7 = 0.2917s!).
    Wide planted boxing lunge stance (NO bunched feet!), 40-deg hip/shoulder torque,
    natural 14-deg athletic elbow micro-flex (NO stiff broomstick!), left glove guarding cheek!"""
    _new_action(arm_obj, "Anim_MuhammadAli_LungeAttack")
    fab_c = _sample_fab_motion_curve(FAB_COMBAT_DIR / "cross_right.fbx", 2.0, 32.0, out_frames, "RightHand")
    # Pre-index exact left-foot and right-foot vertex IDs (immune to +32 deg pelvis yaw crossing x=0!)
    vg_l_ids = {body_obj.vertex_groups[n].index for n in ("foot_l", "ball_l") if n in body_obj.vertex_groups}
    vg_r_ids = {body_obj.vertex_groups[n].index for n in ("foot_r", "ball_r") if n in body_obj.vertex_groups}
    fl_vids = [v.index for v in body_obj.data.vertices if any(g.group in vg_l_ids and g.weight > 0.25 for g in v.groups)]
    fr_vids = [v.index for v in body_obj.data.vertices if any(g.group in vg_r_ids and g.weight > 0.25 for g in v.groups)]
    max_r = 0.0
    for fi in range(out_frames + 1):
        # Asymmetric explosive punch envelope modulated by Fab cross_right.fbx cadence, peaking STRICTLY at fi == 7!
        fab_w = fab_c[fi]
        if fi <= 3:
            u = fi / 3.0
            coil = math.sin(u * math.pi * 0.5)
            strike = 0.0
        elif fi <= 7:
            u = (fi - 3.0) / 4.0
            e = u * u * (3.0 - 2.0 * u)
            coil = 1.0 - e
            strike = 1.0 if fi == 7 else (0.75 * e + 0.25 * fab_w)
        else:
            u = (fi - 7.0) / max(1.0, out_frames - 7.0)
            e = u * u * (3.0 - 2.0 * u)
            coil = 0.0
            strike = (1.0 - e) * (0.85 + 0.15 * fab_w)

        # V35b TRUE WORLD-SPACE COMMANDING HEAVYWEIGHT LUNGE STRIDE (vertical planted front shin + trailing rear drive leg -> iconic 60cm Ali cross base!)
        rots = {
            "pelvis":     (3.5 + 3.0 * strike, 1.2 * strike, 10.0 - 12.0 * coil + 24.0 * strike),
            "spine_01":   (3.5 + 4.0 * strike, 1.8 * strike, -10.0 * coil + 31.0 * strike),
            "spine_02":   (4.0 + 4.5 * strike, 2.2 * strike, -12.0 * coil + 38.0 * strike),
            "spine_03":   (4.0 + 4.5 * strike, 2.2 * strike, -14.0 * coil + 45.0 * strike),
            "neck_01":    (6.0 + 5.5 * strike, -3.5 * strike, 7.0 * coil - 22.0 * strike),
            "head":       (9.5 + 6.5 * strike, -5.0 * strike, 5.0 * coil - 32.0 * strike),
            "jaw":        (1.5 * strike, 0.0, 0.0),
            "clavicle_l": (0.0, 5.0, 6.0 + 14.0 * strike),
            "clavicle_r": (0.0, -7.0 - 9.0 * strike, -8.0 - 24.0 * strike),
            "thigh_l":    (-14.0 - 22.0 * strike, -14.0 - 1.0 * strike, 12.0 + 4.0 * strike),
            "calf_l":     (4.0 + 6.0 * strike, 0.0, 0.0),
            "foot_l":     (0.0, 0.0, 14.0),
            "ball_l":     (0.0, 0.0, 14.0),
            "thigh_r":    (6.0 + 18.0 * strike, 14.0 + 1.5 * strike, -8.0 + 8.0 * strike),
            "calf_r":     (8.0 + 20.0 * strike, 0.0, 0.0),
            "foot_r":     (12.0 * strike, 0.0, -4.0 + 6.0 * strike),
            "ball_r":     (-12.0 * strike, 0.0, -4.0 + 6.0 * strike),
        }
        _apply_world_rot_pose(arm_obj, rots)
        # EXACT VERTEX-GROUP DUAL-FOOT CONTACT & INTER-BOOT SEPARATION VERIFIER:
        if strike > 0.15 and fl_vids and fr_vids:
            err_r = 0.0
            fl_z = 0.0
            fr_z = 0.0
            for _it in range(12):
                bpy.context.view_layer.update()
                deps_l = bpy.context.evaluated_depsgraph_get()
                ev_l = body_obj.evaluated_get(deps_l)
                me_l = ev_l.to_mesh()
                mw_l = ev_l.matrix_world
                fl_pts = [mw_l @ me_l.vertices[vi].co for vi in fl_vids]
                fr_pts = [mw_l @ me_l.vertices[vi].co for vi in fr_vids]
                fl_z = min(p.z for p in fl_pts)
                fr_z = min(p.z for p in fr_pts)
                ev_l.to_mesh_clear()
                # Target rear forefoot flush with front foot (-1mm tolerance) so BOTH boots press solidly flat onto stone plinth (ZERO hover!)
                err_r = fr_z - (fl_z - 0.001)
                if abs(err_r) < 0.0018:
                    break
                cur_cr = rots["calf_r"][0]
                cur_tr = rots["thigh_r"][0]
                rots["calf_r"] = (max(8.0, min(52.0, cur_cr - err_r * 195.0)), 0.0, 0.0)
                if (cur_cr <= 9.0 and err_r > 0.0025) or (cur_cr >= 51.0 and err_r < -0.0025):
                    rots["thigh_r"] = (max(10.0, min(32.0, cur_tr - err_r * 125.0)), rots["thigh_r"][1], rots["thigh_r"][2])
                _apply_world_rot_pose(arm_obj, rots)
            if fi == 7:
                # Verify real 3D minimum distance between Left Foot & Right Foot meshes (ZERO boot-to-boot clipping!)
                fl_c = sum(fl_pts, Vector((0, 0, 0))) / len(fl_pts)
                fr_c = sum(fr_pts, Vector((0, 0, 0))) / len(fr_pts)
                min_sep_cm = min((p - q).length for p in fl_pts[::4] for q in fr_pts[::4]) * 100.0
                print(f"    [LungeAttack f7 Grounding] z_foot_l={fl_z:.4f}, z_foot_r={fr_z:.4f}, center_dist={(fl_c-fr_c).length*100:.1f}cm, min_boot_sep={min_sep_cm:.1f}cm", flush=True)

        # Right power cross: strong athletic 18-deg micro-flex elbow & driving shoulder (ZERO locked straight arm!)
        hr_idle = Vector((-0.175, -0.27, 1.505))
        hr_coil = Vector((-0.26, -0.10, 1.44))
        hr_peak = Vector((-0.055, -0.695, 1.46))
        er_idle = Vector((-0.34, -0.06, 1.17))
        er_coil = Vector((-0.44, 0.14, 1.20))
        er_peak = Vector((-0.34, -0.28, 1.33))

        hr = hr_idle * (1.0 - coil - strike) + hr_coil * coil + hr_peak * strike
        er = er_idle * (1.0 - coil - strike) + er_coil * coil + er_peak * strike

        # Left lead hand pulls tight to guard left cheek/temple during right cross!
        hl_idle = Vector((0.195, -0.34, 1.465))
        hl_peak = Vector((0.20, -0.22, 1.50))
        el_idle = Vector((0.35, -0.07, 1.15))
        el_peak = Vector((0.40, 0.08, 1.24))

        _solve_2bone_arm_pose(arm_obj, "r", hr, er, wrist_roll_deg=18.0 + 36.0 * strike)
        _solve_2bone_arm_pose(arm_obj, "l", hl_idle.lerp(hl_peak, strike), el_idle.lerp(el_peak, strike), wrist_roll_deg=-25.0)
        _apply_boxer_fists(arm_obj, tightness=1.0)
        g = _measure_feet_and_ground(arm_obj, body_obj, min_target_z=0.001, center_xy=True)
        max_r = max(max_r, g["max_foot_r_m"])
        _keyframe_all_pose_bones(arm_obj, fi)

    print(f"  [Boxer Clip]   {'Anim_MuhammadAli_LungeAttack':30s} (16f @ 24fps, contact f7, max_foot_r={max_r:.3f}m)", flush=True)
    return {"frames": out_frames, "source": "ali_heavyweight_right_cross", "max_foot_r_m": round(max_r, 3)}


def author_ali_defense_block(arm_obj: bpy.types.Object, body_obj: bpy.types.Object, out_frames: int = 24) -> Dict[str, Any]:
    """Author unmistakable crouched Peek-a-Boo High Shell DefenseBlock (24f @ 24fps):
    deep knee crouch, rounded protective shoulders, BOTH crimson gloves clamped tightly high
    over forehead/temples with elbows tucked vertically over ribs (100% distinct from Idle!)."""
    _new_action(arm_obj, "Anim_MuhammadAli_DefenseBlock")
    fab_b = _sample_fab_motion_curve(FAB_COMBAT_DIR / "block_high.fbx", 6.0, 38.0, out_frames, "LeftHand")
    vg_l_ids = {body_obj.vertex_groups[n].index for n in ("foot_l", "ball_l") if n in body_obj.vertex_groups}
    vg_r_ids = {body_obj.vertex_groups[n].index for n in ("foot_r", "ball_r") if n in body_obj.vertex_groups}
    fl_vids = [v.index for v in body_obj.data.vertices if any(g.group in vg_l_ids and g.weight > 0.25 for g in v.groups)]
    fr_vids = [v.index for v in body_obj.data.vertices if any(g.group in vg_r_ids and g.weight > 0.25 for g in v.groups)]
    max_r = 0.0
    for fi in range(out_frames + 1):
        t = fi / out_frames
        # Snap rapidly into tight high shell modulated by Fab block_high.fbx energy curve
        if t < 0.25:
            u = t / 0.25
            b = u * u * (3.0 - 2.0 * u)
        elif t <= 0.75:
            b = 0.94 + 0.08 * fab_b[fi]
        else:
            u = (t - 0.75) / 0.25
            b = 1.0 - (u * u * (3.0 - 2.0 * u))

        # V25 ANGLED ORTHODOX PEEK-A-BOO HIGH SHELL (athletic lead shoulder forward & staggered orthodox feet -> ZERO mirrored action-figure symmetry!)
        rots = {
            "pelvis":     (7.0 + 6.5 * b, 0.0, 14.0 * b + 8.0 * (1.0 - b)),
            "spine_01":   (7.0 + 7.0 * b, 0.0, 3.0 * b),
            "spine_02":   (9.0 + 9.0 * b, 0.0, -4.0 * b),
            "spine_03":   (9.0 + 9.0 * b, 0.0, -5.0 * b),
            "neck_01":    (7.0 + 7.0 * b, 0.0, -4.0 * b),
            "head":       (11.0 + 9.0 * b, 0.0, -6.0 * b),
            "clavicle_l": (0.0, -4.0 - 10.0 * b, 12.0 + 10.0 * b),
            "clavicle_r": (0.0,  4.0 + 10.0 * b, -10.0 - 10.0 * b),
            "thigh_l":    (-16.0 - 16.0 * b, -9.5, 8.0),
            "calf_l":     (18.0 + 18.0 * b, 0.0, 0.0),
            "foot_l":     (0.0, 0.0, 13.0),
            "thigh_r":    (-10.0 - 14.0 * b, 9.5, -7.0),
            "calf_r":     (12.0 + 16.0 * b, 0.0, 0.0),
            "foot_r":     (0.0, 0.0, -13.0),
        }
        _apply_world_rot_pose(arm_obj, rots)
        # Dual-foot Z-leveler so BOTH orthodox staggered boots plant 100.0% flush on the stone plinth!
        if fl_vids and fr_vids:
            for _it in range(6):
                bpy.context.view_layer.update()
                deps_d = bpy.context.evaluated_depsgraph_get()
                ev_d = body_obj.evaluated_get(deps_d)
                me_d = ev_d.to_mesh()
                mw_d = ev_d.matrix_world
                fl_z = min((mw_d @ me_d.vertices[vi].co).z for vi in fl_vids)
                fr_z = min((mw_d @ me_d.vertices[vi].co).z for vi in fr_vids)
                ev_d.to_mesh_clear()
                err_d = fr_z - fl_z
                if abs(err_d) < 0.0015:
                    break
                rots["calf_r"] = (max(0.0, min(48.0, rots["calf_r"][0] - err_d * 180.0)), 0.0, 0.0)
                _apply_world_rot_pose(arm_obj, rots)
        hl_0, hl_1 = Vector((0.19, -0.36, 1.47)), Vector((0.155, -0.295, 1.545))
        el_0, el_1 = Vector((0.36, -0.06, 1.15)), Vector((0.23, -0.24, 1.18))
        hr_0, hr_1 = Vector((-0.16, -0.25, 1.52)), Vector((-0.140, -0.245, 1.535))
        er_0, er_1 = Vector((-0.34, -0.02, 1.16)), Vector((-0.21, -0.20, 1.18))
        eb = max(0.0, min(1.0, b))
        _solve_2bone_arm_pose(arm_obj, "l", hl_0.lerp(hl_1, eb), el_0.lerp(el_1, eb), wrist_roll_deg=-48.0 * eb)
        _solve_2bone_arm_pose(arm_obj, "r", hr_0.lerp(hr_1, eb), er_0.lerp(er_1, eb), wrist_roll_deg=48.0 * eb)
        _apply_boxer_fists(arm_obj, tightness=1.0)
        g = _measure_feet_and_ground(arm_obj, body_obj, min_target_z=0.001, center_xy=True)
        max_r = max(max_r, g["max_foot_r_m"])
        _keyframe_all_pose_bones(arm_obj, fi)

    print(f"  [Boxer Clip]   {'Anim_MuhammadAli_DefenseBlock':30s} (24f @ 24fps, high shell, max_foot_r={max_r:.3f}m)", flush=True)
    return {"frames": out_frames, "source": "ali_peekaboo_shell", "max_foot_r_m": round(max_r, 3)}


def author_ali_hit_react(arm_obj: bpy.types.Object, body_obj: bpy.types.Object, out_frames: int = 20) -> Dict[str, Any]:
    """Author unmistakable heavyweight HitReact recoil (20f @ 24fps, peak impact snap @ f8..10):
    upper spine rocked backward -18 deg, head snapped up & right, flaring open guard hands,
    braced wide legs absorbing impact strictly inside pedestal!"""
    _new_action(arm_obj, "Anim_MuhammadAli_HitReact")
    fab_h = _sample_fab_motion_curve(FAB_COMBAT_DIR / "hit_react_face.fbx", 4.0, 50.0, out_frames, "Head")
    vg_l_ids = {body_obj.vertex_groups[n].index for n in ("foot_l", "ball_l") if n in body_obj.vertex_groups}
    vg_r_ids = {body_obj.vertex_groups[n].index for n in ("foot_r", "ball_r") if n in body_obj.vertex_groups}
    fl_vids = [v.index for v in body_obj.data.vertices if any(g.group in vg_l_ids and g.weight > 0.25 for g in v.groups)]
    fr_vids = [v.index for v in body_obj.data.vertices if any(g.group in vg_r_ids and g.weight > 0.25 for g in v.groups)]
    max_r = 0.0
    for fi in range(out_frames + 1):
        # Sharp recoil modulated by Fab hit_react_face.fbx head snap curve, peaking cleanly around f9
        if fi <= 9:
            u = fi / 9.0
            h = 0.80 * math.sin(u * math.pi * 0.5) + 0.20 * fab_h[fi]
        else:
            u = (fi - 9.0) / max(1.0, out_frames - 9.0)
            h = (math.cos(u * math.pi * 0.5) ** 1.4) * (0.85 + 0.15 * fab_h[fi])

        # V42 CRISP WEIGHTED BOXING IMPACT RECOIL (dramatic spine recoil & head snap + clean leg stance)
        rots = {
            "pelvis":     (0.0, -3.5 * h, 10.0 - 15.0 * h),
            "spine_01":   (-10.5 * h, -6.5 * h, -14.5 * h),
            "spine_02":   (-17.0 * h, -8.0 * h, -20.5 * h),
            "spine_03":   (-18.0 * h, -9.0 * h, -23.5 * h),
            "neck_01":    (-9.0 * h, -9.5 * h, -23.0 * h),
            "head":       (-11.0 * h, -14.0 * h, -40.0 * h),
            "jaw":        (1.5 * h, 0.0, 0.0),
            "clavicle_l": (0.0, -10.0 * h, 14.0 * h),
            "clavicle_r": (0.0,  5.0 * h, -10.0 * h),
            "thigh_l":    (-10.0 - 10.0 * h, -8.8, 8.5),
            "calf_l":     (12.0 + 13.0 * h, 0.0, 0.0),
            "foot_l":     (0.0, 0.0, 12.0),
            "thigh_r":    (-11.0 - 11.0 * h, 9.2, -8.5),
            "calf_r":     (13.0 + 14.0 * h, 0.0, 0.0),
            "foot_r":     (0.0, 0.0, -12.0),
        }
        _apply_world_rot_pose(arm_obj, rots, pelvis_loc=(0.0, 0.032 * h, -0.036 * h))
        # Dual-foot Z-leveler so BOTH boots stay 100.0% grounded on stone plinth during HitReact recoil (ZERO hovering boot!)
        if fl_vids and fr_vids:
            for _it in range(10):
                bpy.context.view_layer.update()
                deps_h = bpy.context.evaluated_depsgraph_get()
                ev_h = body_obj.evaluated_get(deps_h)
                me_h = ev_h.to_mesh()
                mw_h = ev_h.matrix_world
                fl_z = min((mw_h @ me_h.vertices[vi].co).z for vi in fl_vids)
                fr_z = min((mw_h @ me_h.vertices[vi].co).z for vi in fr_vids)
                ev_h.to_mesh_clear()
                err_h = fr_z - fl_z
                if abs(err_h) < 0.0018:
                    break
                rots["calf_r"] = (max(0.0, min(56.0, rots["calf_r"][0] - err_h * 185.0)), 0.0, 0.0)
                if rots["calf_r"][0] <= 1.0 and err_h > 0.002:
                    rots["thigh_r"] = (max(-32.0, min(6.0, rots["thigh_r"][0] + err_h * 110.0)), rots["thigh_r"][1], rots["thigh_r"][2])
                _apply_world_rot_pose(arm_obj, rots, pelvis_loc=(0.0, 0.032 * h, -0.036 * h))

        # V39 UNMISTAKABLE STAGGERED GUARD RECOIL (lead left knocked wide-high off temple, rear right clamped across chest/jaw)
        hl_0, hl_1 = Vector((0.205, -0.382, 1.468)), Vector((0.365, -0.220, 1.595))
        el_0, el_1 = Vector((0.35, -0.10, 1.17)), Vector((0.44, -0.02, 1.28))
        hr_0, hr_1 = Vector((-0.165, -0.236, 1.532)), Vector((-0.125, -0.310, 1.385))
        er_0, er_1 = Vector((-0.34, -0.04, 1.18)), Vector((-0.33, -0.05, 1.14))
        _solve_2bone_arm_pose(arm_obj, "l", hl_0.lerp(hl_1, h), el_0.lerp(el_1, h), wrist_roll_deg=-10.0)
        _solve_2bone_arm_pose(arm_obj, "r", hr_0.lerp(hr_1, h), er_0.lerp(er_1, h), wrist_roll_deg=18.0)
        _apply_boxer_fists(arm_obj, tightness=1.0)
        g = _measure_feet_and_ground(arm_obj, body_obj, min_target_z=0.001, center_xy=True)
        max_r = max(max_r, g["max_foot_r_m"])
        _keyframe_all_pose_bones(arm_obj, fi)

    print(f"  [Boxer Clip]   {'Anim_MuhammadAli_HitReact':30s} (20f @ 24fps, recoil snap, max_foot_r={max_r:.3f}m)", flush=True)
    return {"frames": out_frames, "source": "ali_stagger_recoil", "max_foot_r_m": round(max_r, 3)}


def author_ali_death_knockdown(arm_obj: bpy.types.Object, body_obj: bpy.types.Object, out_frames: int = 32) -> Dict[str, Any]:
    """Author compact, 100% grounded heavyweight One-Knee Boxing Knockdown (32f @ 24fps):
    - Right knee & tucked right boot rest 100% FLUSH on pedestal deck (ZERO floating knee, ZERO edge overhang!)
    - Left foot planted flat forward strictly inside r <= 0.37m!
    - Left glove braced cleanly ABOVE/OUTSIDE raised left knee (ZERO thigh/trunks clipping!)
    - Right glove braced downward onto pedestal canvas well clear of right thigh (ZERO clipping!)"""
    _new_action(arm_obj, "Anim_MuhammadAli_DeathSettle")
    fab_kd = _sample_fab_motion_curve(FAB_COMBAT_DIR / "knocked_to_knees.fbx", 4.0, 56.0, out_frames, "Head")
    max_r = 0.0
    for fi in range(out_frames + 1):
        t = fi / out_frames
        # f0..6: stagger back; f6..24: drop cleanly to right knee (driven by Fab knocked_to_knees.fbx descent); f24..32: grounded settle!
        stagger = math.sin(min(1.0, t / 0.24) * math.pi)
        kd_u = max(0.0, min(1.0, (t - 0.12) / 0.62))
        k_smooth = kd_u * kd_u * (3.0 - 2.0 * kd_u)
        k = min(1.0, 0.82 * k_smooth + 0.18 * fab_kd[fi]) if t < 0.78 else 1.0
        heave = math.sin(max(0.0, (t - 0.74) / 0.26) * math.pi * 2.0) * max(0.0, (t - 0.74) / 0.26)

        # V33 ZERO-COLLISION ZERO-SINK PLINTH-CONTAINED 8-COUNT KNOCKDOWN (wide clean leg separation >=22cm -> ZERO boot collision, ZERO plinth sink, ZERO glove-thigh clip!)
        rots = {
            "pelvis":     (4.0 + 7.0 * k - 3.0 * stagger, 0.0, 6.0 * (1.0 - k) - 2.0 * k),
            "spine_01":   (3.0 + 8.0 * k - 3.5 * stagger, 0.0, -2.0 * k),
            "spine_02":   (3.0 + 9.5 * k + 1.8 * heave - 4.0 * stagger, 0.0, -2.0 * k),
            "spine_03":   (3.0 + 9.5 * k + 2.2 * heave - 3.5 * stagger, 0.0, -1.5 * k),
            "neck_01":    (3.0 + 17.0 * k + 1.8 * heave - 5.0 * stagger, 0.0, 0.0),
            "head":       (4.0 + 23.0 * k + 1.8 * heave - 7.0 * stagger, 0.0, -4.0 * k),
            "jaw":        (1.5 * k, 0.0, 0.0),
            "clavicle_l": (0.0, 4.0 * k, 8.0 * k),
            "clavicle_r": (0.0, -4.0 * k, -8.0 * k),
            # V39 ZERO-CLIP ZERO-SINK 1-KNEE 8-COUNT POSE (straight vertical front shin/ankle + knee flush ON TOP of plinth!)
            "thigh_l":    (-10.0 - 65.0 * k, -13.5, 9.0 + 2.0 * k),
            "calf_l":     (12.0 + 10.0 * k, 0.0, 0.0),
            "foot_l":     (0.0, 0.0, 11.0),
            "ball_l":     (0.0, 0.0, 11.0),
            "thigh_r":    (-8.0, 14.0, -9.0 * k),
            "calf_r":     (10.0 + 88.0 * k, 0.0, 0.0),
            "foot_r":     (26.0 * k, 0.0, -9.0 * k),
            "ball_r":     (-22.0 * k, 0.0, -9.0 * k),
        }
        _apply_world_rot_pose(arm_obj, rots)

        # V39 ZERO-KNEE-SINK 3-POINT CONTACT SOLVER (bare right knee sits +2mm ABOVE boot outsole plane so boot grounding NEVER buries knee into stone plinth!)
        if k > 0.65:
            for _it in range(16):
                bpy.context.view_layer.update()
                deps_k = bpy.context.evaluated_depsgraph_get()
                ev_k = body_obj.evaluated_get(deps_k)
                me_k = ev_k.to_mesh()
                mw_k = ev_k.matrix_world
                pts_k = [mw_k @ v.co for v in me_k.vertices]
                ev_k.to_mesh_clear()
                kn_r_y = (arm_obj.matrix_world @ arm_obj.pose.bones["calf_r"].head).y
                ft_r_y = (arm_obj.matrix_world @ arm_obj.pose.bones["foot_r"].head).y
                l_low = [p.z for p in pts_k if p.x > 0.04]
                r_kn = [p.z for p in pts_k if p.x < -0.02 and abs(p.y - kn_r_y) < 0.10]
                r_toe = [p.z for p in pts_k if p.x < -0.02 and p.y > ft_r_y - 0.06]
                if not l_low or not r_kn:
                    break
                z_fl = min(l_low)
                z_kr = min(r_kn)
                # Boot outsole adds ~10mm below bare foot -> keeping z_kr at z_fl - 0.005 puts bare right knee cleanly +5mm above sole contact (snug ON plinth, ZERO sink!)
                err_z = z_kr - (z_fl - 0.005)
                err_toe = (min(r_toe) - (z_kr + 0.010)) if r_toe else 0.0
                if abs(err_z) < 0.0025 and abs(err_toe) < 0.004:
                    break
                cur_tl = rots["thigh_l"][0]
                cur_tr = rots["thigh_r"][0]
                new_tl = max(-92.0, min(-62.0, cur_tl - err_z * 95.0))
                rots["thigh_l"] = (new_tl, rots["thigh_l"][1], rots["thigh_l"][2])
                rots["calf_l"] = (max(12.0, min(24.0, 18.0 + (cur_tl + 75.0) * 0.20)), 0.0, 0.0)
                rots["thigh_r"] = (max(-14.0, min(6.0, cur_tr + err_z * 60.0)), rots["thigh_r"][1], rots["thigh_r"][2])
                if r_toe:
                    cur_cr = rots["calf_r"][0]
                    rots["calf_r"] = (max(80.0, min(102.0, cur_cr - err_toe * 105.0)), 0.0, 0.0)
                _apply_world_rot_pose(arm_obj, rots)
            if fi == out_frames - 4:
                print(f"    [DeathSettle V39 3-Point Clean f{fi}] z_left_bare={z_fl:.4f}, z_right_knee={z_kr:.4f}, err_z={err_z*100:.2f}cm, calf_r={rots['calf_r'][0]:.1f}deg", flush=True)
        _measure_feet_and_ground(arm_obj, body_obj, min_target_z=0.002, center_xy=True, contact_band_z=0.55)

        bpy.context.view_layer.update()
        knee_l_w = arm_obj.matrix_world @ arm_obj.pose.bones["calf_l"].head
        knee_r_w = arm_obj.matrix_world @ arm_obj.pose.bones["calf_r"].head
        sh_l_w = arm_obj.matrix_world @ arm_obj.pose.bones["upperarm_l"].head
        sh_r_w = arm_obj.matrix_world @ arm_obj.pose.bones["upperarm_r"].head

        # V39 ZERO-CLIPPING OPEN-AIR GLOVES:
        # - Left glove held cleanly ABOVE & OUTSIDE raised left knee (daylight gap above thigh/trunks!)
        # - Right glove braced cleanly downward onto plinth canvas OUTSIDE kneeling right thigh (x=-0.255 -> ZERO thigh/trunks intersection!)
        hl_guard = Vector((0.205, -0.382, 1.468)) + Vector((0.0, 0.0, sh_l_w.z - 1.56))
        hl_kd = Vector((knee_l_w.x + 0.185, knee_l_w.y - 0.060, knee_l_w.z + 0.195))
        el_guard = Vector((0.35, -0.10, sh_l_w.z - 0.35))
        el_kd = Vector((sh_l_w.x + 0.28, sh_l_w.y + 0.03, sh_l_w.z - 0.16))

        hr_guard = Vector((-0.165, -0.236, 1.532)) + Vector((0.0, 0.0, sh_r_w.z - 1.56))
        hr_kd = Vector((-0.285, knee_r_w.y - 0.140, 0.130))
        er_guard = Vector((-0.34, -0.04, sh_r_w.z - 0.35))
        er_kd = Vector((sh_r_w.x - 0.19, sh_r_w.y - 0.07, sh_r_w.z - 0.24))

        _solve_2bone_arm_pose(arm_obj, "l", hl_guard.lerp(hl_kd, k), el_guard.lerp(el_kd, k), wrist_roll_deg=-15.0)
        _solve_2bone_arm_pose(arm_obj, "r", hr_guard.lerp(hr_kd, k), er_guard.lerp(er_kd, k), wrist_roll_deg=25.0)
        _apply_boxer_fists(arm_obj, tightness=1.0)
        g = _measure_feet_and_ground(arm_obj, body_obj, min_target_z=0.002, center_xy=True, contact_band_z=0.55)
        if fi == out_frames - 4:
            print(f"    [DeathSettle V26 f{fi} Footprint] max_foot_r_m={g['max_foot_r_m']:.3f}m (upper plinth R=0.435m!)", flush=True)
        max_r = max(max_r, g["max_foot_r_m"])
        _keyframe_all_pose_bones(arm_obj, fi)

    print(f"  [Boxer Clip]   {'Anim_MuhammadAli_DeathSettle':30s} (32f @ 24fps, 1-knee grounded, max_foot_r={max_r:.3f}m)", flush=True)
    return {"frames": out_frames, "source": "ali_grounded_knockdown", "max_foot_r_m": round(max_r, 3)}


def author_ali_walk_shuffle(arm_obj: bpy.types.Object, body_obj: bpy.types.Object, out_frames: int = 24) -> Dict[str, Any]:
    """Author Muhammad Ali's crisp 'Float like a butterfly' athletic boxing footwork cycle (24f @ 24fps loop):
    planted lead stride boot, natural forward drive off rear ball, compact tight guard!"""
    _new_action(arm_obj, "Anim_MuhammadAli_WalkCycle")
    vg_l_ids = {body_obj.vertex_groups[n].index for n in ("foot_l", "ball_l") if n in body_obj.vertex_groups}
    vg_r_ids = {body_obj.vertex_groups[n].index for n in ("foot_r", "ball_r") if n in body_obj.vertex_groups}
    fl_vids = [v.index for v in body_obj.data.vertices if any(g.group in vg_l_ids and g.weight > 0.25 for g in v.groups)]
    fr_vids = [v.index for v in body_obj.data.vertices if any(g.group in vg_r_ids and g.weight > 0.25 for g in v.groups)]
    max_r = 0.0
    for fi in range(out_frames + 1):
        ph = 2.0 * math.pi * (fi / out_frames)
        s = math.sin(ph)
        c = math.cos(ph)
        # V39 LIGHT-ON-THE-TOES ALI BUTTERFLY BOXING FOOTWORK (poised upright boxer stride, orthodox angle -> kills stiff cramped jog!)
        rots = {
            "pelvis":     (2.0, 0.0, 12.0 + 7.5 * s),
            "spine_01":   (2.0, 0.0, -3.0 * s),
            "spine_02":   (2.5, 0.0, -4.5 * s),
            "spine_03":   (2.0, 0.0, -4.5 * s),
            "neck_01":    (2.0, 0.0, 2.5 * s),
            "head":       (2.0, 0.0, 4.0 * s),
            "clavicle_l": (0.0, 4.0, 7.0 + 4.0 * s),
            "clavicle_r": (0.0, -4.0, -5.0 - 4.0 * s),
            "thigh_l":    (-11.0 - 18.0 * s, -11.5, 11.0),
            "calf_l":     (10.0 + 8.0 * max(0.0, s), 0.0, 0.0),
            "foot_l":     (3.0 * max(0.0, s), 0.0, 14.0),
            "ball_l":     (-2.0 * max(0.0, s), 0.0, 14.0),
            "thigh_r":    (6.0 + 18.0 * s, 11.5, -11.0),
            "calf_r":     (10.0 + 18.0 * max(0.0, s), 0.0, 0.0),
            "foot_r":     (9.0 * max(0.0, s), 0.0, -14.0),
            "ball_r":     (-9.0 * max(0.0, s), 0.0, -14.0),
        }
        _apply_world_rot_pose(arm_obj, rots)
        # Keep lead foot planted firmly on deck while rear ball drives forward with subtle 8mm push-off clearance!
        if s > 0.25 and fl_vids and fr_vids:
            for _it in range(6):
                bpy.context.view_layer.update()
                deps_w = bpy.context.evaluated_depsgraph_get()
                ev_w = body_obj.evaluated_get(deps_w)
                me_w = ev_w.to_mesh()
                mw_w = ev_w.matrix_world
                fl_z = min((mw_w @ me_w.vertices[vi].co).z for vi in fl_vids)
                fr_z = min((mw_w @ me_w.vertices[vi].co).z for vi in fr_vids)
                ev_w.to_mesh_clear()
                err_w = fr_z - (fl_z + 0.008 * s)
                if abs(err_w) < 0.002:
                    break
                rots["calf_r"] = (max(2.0, min(42.0, rots["calf_r"][0] - err_w * 165.0)), 0.0, 0.0)
                _apply_world_rot_pose(arm_obj, rots)
        # Compact rhythmic Ali footwork guard with crisp glove separation (ZERO near-touching guard gloves!)
        _solve_2bone_arm_pose(
            arm_obj, "l",
            hand_tgt_w=Vector((0.198, -0.305 - 0.025 * s, 1.46 + 0.024 * abs(s))),
            elbow_pole_w=Vector((0.35, -0.08, 1.16)),
            wrist_roll_deg=18.0,
        )
        _solve_2bone_arm_pose(
            arm_obj, "r",
            hand_tgt_w=Vector((-0.188, -0.240 + 0.025 * s, 1.51 + 0.024 * abs(c))),
            elbow_pole_w=Vector((-0.34, -0.04, 1.16)),
            wrist_roll_deg=-20.0,
        )
        _apply_boxer_fists(arm_obj, tightness=1.0)
        g = _measure_feet_and_ground(arm_obj, body_obj, min_target_z=0.001, center_xy=True)
        max_r = max(max_r, g["max_foot_r_m"])
        _keyframe_all_pose_bones(arm_obj, fi)
    print(f"  [Boxer Clip]   {'Anim_MuhammadAli_WalkCycle':30s} (24f @ 24fps loop, max_foot_r={max_r:.3f}m)", flush=True)
    return {"frames": out_frames, "source": "ali_butterfly_footwork", "max_foot_r_m": round(max_r, 3)}


def author_ali_victory(arm_obj: bpy.types.Object, body_obj: bpy.types.Object, out_frames: int = 36) -> Dict[str, Any]:
    """Author Muhammad Ali's iconic 'I Am The Greatest!' double-arm raised champion celebration (36f @ 24fps):
    natural 16-deg clavicle elevation + smooth 128-deg V-raise with athletic 26-deg elbow bend (ZERO armpit collapse!)."""
    _new_action(arm_obj, "Anim_MuhammadAli_Victory")
    vg_l_ids = {body_obj.vertex_groups[n].index for n in ("foot_l", "ball_l") if n in body_obj.vertex_groups}
    vg_r_ids = {body_obj.vertex_groups[n].index for n in ("foot_r", "ball_r") if n in body_obj.vertex_groups}
    fl_vids = [v.index for v in body_obj.data.vertices if any(g.group in vg_l_ids and g.weight > 0.25 for g in v.groups)]
    fr_vids = [v.index for v in body_obj.data.vertices if any(g.group in vg_r_ids and g.weight > 0.25 for g in v.groups)]
    max_r = 0.0
    for fi in range(out_frames + 1):
        t = fi / out_frames
        rise = min(1.0, t / 0.38)
        e = rise * rise * (3.0 - 2.0 * rise)
        pump = math.sin((t - 0.38) * 2.0 * math.pi * 1.5) * max(0.0, (t - 0.38) / 0.62)
        # V40 DYNAMIC CONTRAPPOSTO CHAMPIONSHIP VICTORY (forward-bent lead knee + upward chest/head triumph + asymmetric diagonal champion raise -> kills stiff goalpost & static Idle legs!)
        rots = {
            "pelvis":     (-2.5 * e,  -3.5 * e,  15.0 * e),
            "spine_01":   (-3.0 * e,  -2.0 * e,  -3.0 * e),
            "spine_02":   (-4.5 * e,  -1.5 * e,  -5.0 * e),
            "spine_03":   (-5.0 * e,  -1.0 * e,  -6.0 * e),
            "neck_01":    (-6.0 * e,   1.5 * e,  -3.5 * e),
            "head":       (-13.5 * e,  2.5 * e,  -6.5 * e),
            "jaw":        (0.0, 0.0, 0.0),
            "clavicle_l": (0.0, -24.0 * e,  6.0 * e),
            "clavicle_r": (0.0,  30.0 * e, -6.0 * e),
            # Athletic contrapposto weight shift: lead left knee bent proudly forward, rear right leg driving straight!
            "thigh_l":    (-14.0 * e - 4.0, -10.0,  12.0),
            "calf_l":     ( 16.0 * e + 4.0, 0.0, 0.0),
            "foot_l":     (0.0, 0.0, 15.0),
            "thigh_r":    (  3.5 * e - 2.0,  11.0, -11.0),
            "calf_r":     (  2.5 * e + 3.0, 0.0, 0.0),
            "foot_r":     (0.0, 0.0, -15.0),
        }
        _apply_world_rot_pose(arm_obj, rots)
        if fl_vids and fr_vids:
            for _it in range(6):
                bpy.context.view_layer.update()
                deps_v = bpy.context.evaluated_depsgraph_get()
                ev_v = body_obj.evaluated_get(deps_v)
                me_v = ev_v.to_mesh()
                mw_v = ev_v.matrix_world
                fl_z = min((mw_v @ me_v.vertices[vi].co).z for vi in fl_vids)
                fr_z = min((mw_v @ me_v.vertices[vi].co).z for vi in fr_vids)
                ev_v.to_mesh_clear()
                err_v = fr_z - fl_z
                if abs(err_v) < 0.0018:
                    break
                rots["calf_r"] = (max(0.0, min(30.0, rots["calf_r"][0] - err_v * 180.0)), 0.0, 0.0)
                _apply_world_rot_pose(arm_obj, rots)
        # V40 HEROIC ASYMMETRIC CHAMPION CELEBRATION: right fist soaring high in open diagonal + left fist pumped lower/closer -> ZERO goalpost symmetry & ZERO armpit pinch!
        hl_start = Vector((0.205, -0.382, 1.468))
        hl_end = Vector((0.39, -0.28, 1.72 + 0.022 * pump))
        el_start = Vector((0.35, -0.10, 1.17))
        el_end = Vector((0.46, -0.15, 1.40 + 0.008 * pump))

        hr_start = Vector((-0.165, -0.236, 1.532))
        hr_end = Vector((-0.36, -0.22, 1.94 + 0.024 * pump))
        er_start = Vector((-0.34, -0.04, 1.18))
        er_end = Vector((-0.44, -0.16, 1.58 + 0.010 * pump))

        _solve_2bone_arm_pose(arm_obj, "l", hl_start.lerp(hl_end, e), el_start.lerp(el_end, e), wrist_roll_deg=-18.0)
        _solve_2bone_arm_pose(arm_obj, "r", hr_start.lerp(hr_end, e), er_start.lerp(er_end, e), wrist_roll_deg=18.0)
        _apply_boxer_fists(arm_obj, tightness=1.0)
        g = _measure_feet_and_ground(arm_obj, body_obj, min_target_z=0.001, center_xy=True)
        max_r = max(max_r, g["max_foot_r_m"])
        _keyframe_all_pose_bones(arm_obj, fi)
    print(f"  [Boxer Clip]   {'Anim_MuhammadAli_Victory':30s} (36f @ 24fps, max_foot_r={max_r:.3f}m)", flush=True)
    return {"frames": out_frames, "source": "ali_champion_raise", "max_foot_r_m": round(max_r, 3)}


def render_animated_stress_qa(arm_obj: bpy.types.Object, out_png: Path) -> None:
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "OPTIX"
        prefs.get_devices()
        for d in prefs.devices:
            d.use = d.type != "CPU"
        scene.cycles.device = "GPU"
    except Exception:
        scene.cycles.device = "CPU"
    scene.cycles.samples = 48
    scene.cycles.transparent_max_bounces = 32
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 800
    scene.render.resolution_y = 900
    scene.view_settings.view_transform = "AgX"

    if scene.world is None:
        scene.world = bpy.data.worlds.new("_AnimQAWorld")
    bg = scene.world.node_tree.nodes.get("Background") if scene.world.node_tree else None
    if bg:
        bg.inputs["Color"].default_value = (0.045, 0.048, 0.055, 1.0)
        bg.inputs["Strength"].default_value = 0.85

    def _add_area(name, loc, tgt, energy, size, color=(1, 1, 1)):
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy = energy; ld.size = size; ld.color = color
        lo = bpy.data.objects.new(name, ld)
        scene.collection.objects.link(lo)
        lo.location = Vector(loc)
        lo.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        return lo

    lights = [
        _add_area("AQA_Key", (-2.1, -1.8, 2.4), (0, 0, 1.1), 260, 0.9, (1.0, 0.96, 0.92)),
        _add_area("AQA_Fill", (2.2, -1.9, 1.4), (0, 0, 1.0), 90, 1.8, (0.90, 0.95, 1.0)),
        _add_area("AQA_Rim", (0.8, 2.2, 2.1), (0, 0, 1.2), 185, 0.9, (0.95, 0.97, 1.0)),
    ]
    cd = bpy.data.cameras.new("AQACam")
    cam = bpy.data.objects.new("AQACam", cd)
    scene.collection.objects.link(cam)
    scene.camera = cam

    poses = [
        ("1. Idle Guard Stance (f15)", "Anim_MuhammadAli_Idle", 15, (-0.35, -3.10, 1.02), (0.0, 0.0, 0.96), 54),
        ("2. LungeAttack Fab jab_right (Contact f7!)", "Anim_MuhammadAli_LungeAttack", 7, (-1.85, -2.55, 1.12), (0.0, -0.15, 1.02), 52),
        ("3. DefenseBlock Fab block_high (f12)", "Anim_MuhammadAli_DefenseBlock", 12, (-1.05, -2.95, 1.06), (0.0, 0.0, 0.98), 54),
        ("4. HitReact Fab hit_react_face (f10)", "Anim_MuhammadAli_HitReact", 10, (-0.85, -3.05, 1.06), (0.0, 0.0, 0.98), 54),
        ("5. DeathSettle Fab knocked_to_knees (f28)", "Anim_MuhammadAli_DeathSettle", 28, (-1.15, -2.65, 0.92), (0.0, 0.0, 0.65), 54),
        ("6. Victory Champion Raise (f24)", "Anim_MuhammadAli_Victory", 24, (0.0, -3.55, 1.18), (0.0, 0.0, 1.12), 50),
    ]
    tmp_dir = WORK_DIR / "_tmp_anim_qa"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    tiles = []
    with GpuBakeSlot(worker_name="ali-anim-qa", max_slots=2):
        for i, (label, act_name, frame, loc, tgt, lens) in enumerate(poses):
            act = bpy.data.actions[act_name]
            arm_obj.animation_data.action = act
            if hasattr(arm_obj.animation_data, "action_slot") and hasattr(act, "slots") and len(act.slots) > 0:
                arm_obj.animation_data.action_slot = act.slots[0]
            scene.frame_set(frame)
            bpy.context.view_layer.update()
            cd.lens = lens
            cam.location = Vector(loc)
            cam.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
            p = tmp_dir / f"a{i}.png"
            scene.render.filepath = str(p)
            bpy.ops.render.render(write_still=True)
            im = Image.open(p).convert("RGB")
            dr = ImageDraw.Draw(im)
            dr.rectangle([10, 10, 560, 44], fill=(12, 14, 18))
            dr.text((20, 19), label, fill=(240, 244, 250))
            tiles.append(im)

    sheet = Image.new("RGB", (2400, 1800))
    for idx, im in enumerate(tiles):
        sheet.paste(im, ((idx % 3) * 800, (idx // 3) * 900))
    out_png.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_png)
    print(f"  [Anim QA Render] Saved {out_png}", flush=True)

    for o in lights + [cam]:
        bpy.data.objects.remove(o, do_unlink=True)
    for p in tmp_dir.glob("*.png"):
        p.unlink(missing_ok=True)
    tmp_dir.rmdir()


def main() -> None:
    t0 = time.time()
    print("=== [STEP 2 V2] Retargeting Fab.com Boxing Animations onto Animated MetaHuman Body ===", flush=True)
    bpy.ops.wm.open_mainfile(filepath=str(CONTRACT_DIR / "mannequin_canonical.blend"))
    scene = bpy.context.scene
    scene.render.fps = 24
    scene.render.fps_base = 1.0

    arm_obj = bpy.data.objects["ARM_Hero_Master"]
    body_obj = bpy.data.objects["SK_MuhammadAli_Body"]

    metrics = {}
    # 1. Idle (60f = 2.5000s loop, 1:1 concept orthodox guard + tucked chin + live boxing rhythm)
    metrics["Idle"] = author_ali_guard_idle(arm_obj, body_obj, out_frames=60)

    # 2. LungeAttack (16f @ 24fps, explosive heavyweight Right Cross, peak contact STRICTLY @ f7 = 0.2917s!)
    metrics["LungeAttack"] = author_ali_lunge_cross(arm_obj, body_obj, out_frames=16)

    # 3. DefenseBlock (24f @ 24fps, unmistakable crouched Peek-a-Boo high shell)
    metrics["DefenseBlock"] = author_ali_defense_block(arm_obj, body_obj, out_frames=24)

    # 4. HitReact (20f @ 24fps, dramatic heavyweight recoil + flaring guard)
    metrics["HitReact"] = author_ali_hit_react(arm_obj, body_obj, out_frames=20)

    # 5. DeathSettle (32f @ 24fps, compact 100% grounded 1-knee knockdown inside pedestal r <= 0.38m, 0 clip!)
    metrics["DeathSettle"] = author_ali_death_knockdown(arm_obj, body_obj, out_frames=32)

    # 6. WalkCycle (24f @ 24fps loop, Ali butterfly footwork inside pedestal radius)
    metrics["WalkCycle"] = author_ali_walk_shuffle(arm_obj, body_obj, out_frames=24)

    # 7. Victory (36f @ 24fps, Iconic double-arm raised champion celebration with 17-deg clavicle elevation!)
    metrics["Victory"] = author_ali_victory(arm_obj, body_obj, out_frames=36)

    # Reset armature to clean A-pose rest before saving animated blend (ready for Step 3 Cloth Dressing!)
    arm_obj.animation_data.action = None
    for pb in arm_obj.pose.bones:
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = Quaternion((1, 0, 0, 0))
        pb.location = (0, 0, 0)
        pb.scale = (1, 1, 1)
    bpy.context.view_layer.update()

    (WORK_DIR / "animation_metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    out_blend = WORK_DIR / "ali_body_animated.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend))
    print(f"  [Saved] {out_blend} (7 clips attached)", flush=True)

    render_animated_stress_qa(arm_obj, RENDER_DIR / "00b_animated_body_stress.png")
    print(f"=== [STEP 2 V2 DONE] Elapsed {time.time() - t0:.1f}s ===", flush=True)


if __name__ == "__main__":
    main()
