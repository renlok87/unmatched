"""Retarget original Fab motion onto the 69-bone rig. Coordinates are in metres."""

from __future__ import annotations
import hashlib
import json
import math
from math import radians, sin, cos, pi, tau
from pathlib import Path
from typing import List
import zipfile
import os
import sys

import bpy
from mathutils import Matrix, Vector, Euler, Quaternion

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from red_output import write_text  # noqa: E402

CONFIG = json.loads((ROOT / "contract/character_breakdown.json").read_text(encoding="utf-8"))
CLIPS = CONFIG["animation_library"]["clips"]
PACKS = Path(os.environ.get("LITTLERED_FAB_DIR", Path.home() / "Downloads"))
X = Vector((1, 0, 0))
Y = Vector((0, 1, 0))
Z = Vector((0, 0, 1))
IDENTITY = Matrix.Identity(3)
MOTIFECT = {
    "pelvis": "Spine1",
    "spine_01": "Spine1",
    "spine_02": "Spine2",
    "spine_03": "Chest",
    "neck_01": "Neck1",
    "head": "Head",
    "clavicle_l": "LeftShoulder",
    "upperarm_l": "LeftArm",
    "lowerarm_l": "LeftForeArm",
    "hand_l": "LeftHand",
    "clavicle_r": "RightShoulder",
    "upperarm_r": "RightArm",
    "lowerarm_r": "RightForeArm",
    "hand_r": "RightHand",
    "thigh_l": "LeftLeg",
    "calf_l": "LeftShin",
    "foot_l": "LeftFoot",
    "ball_l": "LeftToeBase",
    "thigh_r": "RightLeg",
    "calf_r": "RightShin",
    "foot_r": "RightFoot",
    "ball_r": "RightToeBase",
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


def boot_controls(arm):
    """Use two unused cloth tips for root-space boot contacts, preserving the leg chains.

    Interpolating thigh/calf rotations alone traces an arc below the slate even
    when both endpoints are planted. A root child at the toe pivot interpolates
    contact height directly. The leather above the instep still follows calf.
    """
    tips = {"cape_l_03", "cape_r_03"}
    for ob in bpy.data.objects:
        if ob.type == "MESH" and any(g.name in tips for g in ob.vertex_groups):
            raise ValueError(f"Unexpected cloth tip weights on {ob.name}")
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    try:
        bones = arm.data.edit_bones
        for side, sign in (("r", -1), ("l", 1)):
            tip = bones[f"cape_{side}_03"]
            if tip.children or tip.parent != bones[f"cape_{side}_02"]:
                raise ValueError(tip.name)
            # Parent the fold, but free its translation channel. Blender ignores
            # local travel for connected children even with location keys.
            bones[f"cape_{side}_02"].use_connect = False
            tip.use_connect = False
            tip.name = f"ik_foot_{side}"
            tip.parent = bones["root"]
            a = bones["foot_" + side].head
            tip.head = (a.x + sign * 0.15 * 0.206, a.y - 0.206, -0.022)
            tip.tail = tip.head + Vector((0, 0.132, 0))
            tip.roll = 0
    finally:
        bpy.ops.object.mode_set(mode="OBJECT")
    if len(arm.data.bones) != 69:
        raise ValueError("Unexpected master skeleton")


def linear_boot_keys(action):
    for layer in action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for curve in bag.fcurves:
                    if curve.data_path.startswith('pose.bones["ik_foot_'):
                        for p in curve.keyframe_points:
                            p.interpolation = "LINEAR"
                        curve.update()


def _keyframe_all_pose_bones(arm_obj: bpy.types.Object, frame: int) -> None:
    for pb in arm_obj.pose.bones:
        pb.keyframe_insert(data_path="rotation_quaternion", frame=frame)
        if pb.name in (
            "root",
            "pelvis",
            "ik_foot_l",
            "ik_foot_r",
            "cape_l_01",
            "cape_r_01",
            "cape_l_02",
            "cape_r_02",
            "cape_c_01",
            "skirt_b_01",
            "skirt_f_01",
        ):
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


def arc(a, b, t):
    return a.to_quaternion().slerp(b.to_quaternion(), max(0, min(1, t))).normalized().to_matrix()


def rot(x=0, y=0, z=0):
    return Euler(tuple(map(radians, (x, y, z))), "XYZ").to_matrix()


def ease(x):
    x = min(1, max(0, x))
    return x * x * (3 - 2 * x)


def read_motion(arm, clip, cfg):
    """Resample in source time. Record provenance before discarding the imported armature."""
    idle = clip == "Idle"
    pack = "free_animation_pack_fbx" if idle else "motifect_combat_complete_v1_0_fbx"
    src = PACKS / (pack + ".zip")
    with zipfile.ZipFile(src) as z:
        (member,) = [n for n in z.namelist() if n.endswith("/" + cfg["source"])]
        raw = z.read(member)
    f = ROOT / "scratch" / cfg["source"]
    f.write_bytes(raw)
    before = set(bpy.data.objects)
    old_actions = set(bpy.data.actions)
    bpy.ops.import_scene.fbx(filepath=str(f), use_image_search=False)
    added = set(bpy.data.objects) - before
    (sk,) = [o for o in added if o.type == "ARMATURE"]
    scene = bpy.context.scene
    start, end = sk.animation_data.action.frame_range
    mapping = {k: k for k in MOTIFECT} if idle else MOTIFECT
    if any(b not in sk.pose.bones for b in mapping.values()):
        raise RuntimeError(f"Incomplete Fab rig {sk.name}")
    src_rest = {
        k: (sk.matrix_world @ sk.data.bones[s].matrix_local).to_3x3().normalized()
        for k, s in mapping.items()
    }

    def axis(rig, a, b):
        return rig.matrix_world.to_3x3() @ (rig.data.bones[b].head_local - rig.data.bones[a].head_local)

    align = {
        k: _dir_align(axis(arm, a, b), axis(sk, mapping[a], mapping[b]))
        for k, (a, b) in LIMB_SEGMENTS_TGT.items()
    }
    n = cfg["frames"]
    phase = {
        "Idle": (1, 113),
        "WalkCycle": (9, 46),
        "LungeAttack": (12, 51),
        "HitReact": (1, 95),
        "DefenseBlock": (1, 43),
        "DeathSettle": (1, 85),
        "Victory": (5, 39),
    }[clip]
    if start > phase[0] or end < phase[1]:
        raise RuntimeError((cfg, phase, start, end))
    seq = []
    for i in range(n + 1):
        u = i / n
        if clip == "WalkCycle":
            u = 0.5 - 0.5 * cos(tau * u)
        if clip == "LungeAttack":
            u = min(1, i / 7) if i <= 7 else 1 - (i - 7) / (n - 7)
        sf = phase[0] + (phase[1] - phase[0]) * u
        scene.frame_set(int(sf), subframe=sf % 1)
        pose = {
            k: (sk.matrix_world @ sk.pose.bones[b].matrix).to_3x3().normalized()
            @ src_rest[k].transposed()
            @ align.get(k, IDENTITY)
            for k, b in mapping.items()
        }
        seq.append(pose)
    for o in added:
        bpy.data.objects.remove(o, do_unlink=True)
    for ac in set(bpy.data.actions) - old_actions:
        bpy.data.actions.remove(ac)
    # Correct only the stance bias, retaining source motion relative to the first sample.
    samples = []
    for i, q in enumerate(seq):
        u = i / n
        samples.append(
            {
                k: v @ (arc(seq[0][k], seq[-1][k], ease(u)) if cfg["loop"] else seq[0][k]).transposed()
                for k, v in q.items()
            }
        )
    span = max(math.degrees(s["spine_03"].to_quaternion().angle) for s in samples)
    if span < 0.01:
        raise ValueError(f"Motionless source: {clip}")
    return samples, {
        "archive": src.name,
        "source": member,
        "sha256": hashlib.sha256(raw).hexdigest(),
        "source_range": list(phase),
        "chest_motion_deg": round(span, 3),
        "aligned_segments": len(align),
        "frames": n,
        "duration_s": n / 24,
    }


def solve_limb(rest, names, anchor, target, pole):
    a, b, c = names
    v1 = rest[b] - rest[a]
    v2 = rest[c] - rest[b]
    u = target - anchor
    d = max(abs(v1.length - v2.length) + 0.002, min(v1.length + v2.length - 0.0002, u.length))
    u.normalize()
    pole = pole - anchor
    v = (pole - u * u.dot(pole)).normalized()
    k = (v1.length_squared - v2.length_squared + d * d) / (2 * d)
    ab = u * k + v * math.sqrt(max(0, v1.length_squared - k * k))
    bc = u * d - ab
    r1 = _orthonormal_frame(ab, bc) @ _orthonormal_frame(v1, v2).transposed()
    r2 = _orthonormal_frame(bc, -ab) @ _orthonormal_frame(v2, -v1).transposed()
    return r1, r2, (anchor + ab + bc)


HAND_POSE = {
    "r": {
        "index": ([70.3452, 132.2512, 192.2498], [4.607, 1.2098, -3.9871]),
        "middle": ([81.5909, 137.4717, 200.6461], [-1.9097, -0.9831, 0.4315]),
        "ring": ([77.8355, 133.375, 202.877], [-3.8258, -1.505, 1.8741]),
        "pinky": ([60.9285, 105.5443, 168.7757], [-8.3684, -5.1025, 1.3125]),
        "thumb": ([31.4574, 73.3637, 98.2055], [56.6448, -27.8529, -69.6612]),
        "tilt": [-4.1203, 8.7667],
        "roll": [-48.4332, 3.8573, -10.0745],
        "center_mm": [-16.8436, 32.5959],
    },
    "l": {
        "index": ([64.4246, 129.99, 181.8806], [3.3498, -1.0485, -2.3728]),
        "middle": ([73.3127, 144.2027, 203.0731], [-2.5948, -0.5724, -0.1594]),
        "ring": ([67.5582, 146.7343, 208.0543], [-5.6531, -3.5584, -2.7047]),
        "pinky": ([54.4023, 125.1406, 166.8581], [-5.9024, -4.9326, -4.6977]),
        "thumb": ([44.7018, 58.7699, 98.3526], [32.9689, 0.7529, -33.9528]),
        "tilt": [-10.49, 4.6207],
        "roll": [-13.3462, -2.6715, 6.1287],
        "center_mm": [-10.0752, 30.5755],
    },
}


def grasp(rest, side):
    """Apply the fitted flexion and splay of each segment in a shared palm frame.
    Absolute angles avoid the wrist flips produced by a single arc beyond 180 degrees.
    """
    wrist = rest["hand_" + side]
    fingers = ["index", "middle", "ring", "pinky"]
    bases = [rest[f + "_01_" + side] for f in fingers]
    center = sum(bases, Vector()) * 0.25
    f = (center - wrist).normalized()
    a = bases[0] - bases[-1]
    a = (a - f * a.dot(f)).normalized()
    p = (a.cross(f) if side == "r" else f.cross(a)).normalized()
    palm = Matrix((f, p, a)).transposed()
    values = HAND_POSE[side]
    middle = center + palm @ Vector((*values["center_mm"], 0)) * 0.001
    local = {}

    def turn(axis, degrees):
        return Matrix.Rotation(radians(degrees), 3, axis)

    for finger in fingers + ["thumb"]:
        bend, spread = values[finger]
        roll = values["roll"] if finger == "thumb" else (0, 0, 0)
        for i in range(3):
            joint = min(i + 1, 2)
            direction = rest[f"{finger}_0{joint + 1}_{side}"] - rest[f"{finger}_0{joint}_{side}"]
            align = _dir_align(palm.transposed() @ direction, X)
            change = turn("Z", bend[i]) @ turn("Y", -spread[i]) @ turn("X", roll[i])
            local[f"{finger}_0{i + 1}_{side}"] = palm @ change @ align @ palm.transposed()
    tx, ty = values["tilt"]
    tilt = turn("X", tx) @ turn("Y", ty)
    basis = _orthonormal_frame(a, f)
    # Map each rest-space socket to a local static-mesh frame. The left loop stays upright.
    if side == "r":
        ref = _orthonormal_frame(Vector((-0.423, 0, 0.906)), Vector((-0.44, -0.84, -0.24)))
        prop = rot(y=-25)
    else:
        ref = _orthonormal_frame(-X, Vector((0, -0.807, -0.59)))
        prop = IDENTITY
    hand = ref @ basis.transposed() @ palm @ tilt.transposed() @ palm.transposed()
    orientation = hand.transposed() @ prop
    return (
        hand,
        local,
        {
            "parent_bone": "hand_" + side,
            "world_rest_pos_m": list(middle),
            "world_rest_fwd_b": list(orientation @ (-Y)),
            "world_rest_up_b": list(orientation @ Z),
        },
    )


def animate(arm, clip, motion, rest, hands):
    scene = bpy.context.scene
    topo = _topo_order(arm)
    n = CLIPS[clip]["frames"]
    bones = arm.data.bones
    action = _new_action(arm, "Anim_LittleRed_" + clip)
    angular = {b.name: b.matrix_local.to_3x3().normalized() for b in bones}
    last = {}
    errors = []
    wrist_angles = {s: [] for s in ("l", "r")}
    contacts = []
    for i, sample in enumerate(motion):
        scene.frame_set(i)
        t = i / n
        phase = t * tau
        walk = 1.0 if clip == "WalkCycle" else 0.0
        idle = 1.0 if clip == "Idle" else 0.0
        wind = ease(i / 4) * ease((7 - i) / 3) if clip == "LungeAttack" else 0.0
        slash = ease((i - 3) / 4) * ease((16 - i) / 9) if clip == "LungeAttack" else 0.0
        flinch = ease(i / 6) * ease((20 - i) / 14) if clip == "HitReact" else 0.0
        block = ease(i / 7) * ease((24 - i) / 7) if clip == "DefenseBlock" else 0.0
        death = ease((i - 2) / 24) if clip == "DeathSettle" else 0.0
        victory = ease((i - 3) / 23) if clip == "Victory" else 0.0
        step = walk * sin(phase)
        transfer = walk * sin(phase - 0.44)
        buckle = ease((i - 8) / 15) if clip == "DeathSettle" else 0
        recoil = ease((i - 7) / 3) * ease((16 - i) / 6) if clip == "LungeAttack" else 0
        envelope = 0.21 if idle else 0.24 if walk else 0.18 * sin(pi * t) ** 2
        # The retargeted torso and head carry the captured timing. Keep constrained feet and
        # use the source arm/leg orientations as moving pole targets for the limb solve.
        D = {}
        pins = {}
        for b, w in [
            ("pelvis", 0.18),
            ("spine_01", 0.34),
            ("spine_02", 0.63),
            ("spine_03", 1),
            ("neck_01", 0.68),
            ("head", 0.36),
            ("clavicle_l", 1),
            ("clavicle_r", 1),
        ]:
            lean = (
                39 * slash
                - 15 * flinch
                + 18 * block
                + 57 * death
                - 6 * victory
                - 0.8 * idle * sin(phase)
                + 4 * walk
            ) * w
            yaw = (
                19 * slash - 19 * wind - 14 * flinch + 27 * block + 9 * victory + 10 * step + 13 * buckle
            ) * w
            bank = (-7 * slash + 6 * flinch + 16 * buckle + 4.0 * transfer - 11 * block) * w
            if b == "spine_02":
                # Keep the corset plane long as she folds onto the bent leg.
                # Take more of the bend above the waistband.
                lean -= 11 * buckle
                bank -= 4 * buckle
                yaw -= 2 * buckle
            if b == "head":
                lean += 38 * buckle - 11 * victory - 7 * flinch + 4 * block - 10 * slash
                lean -= idle * (3.5 - 2.5 * cos(phase)) + 3.0 * walk
                yaw += 2 * idle * sin(phase) - 8 * slash - 8 * block - 16 * buckle
            weight = envelope
            if idle and b in ("neck_01", "head"):
                # Remove the short, fast capture reset in the last two frames,
                # preserving the tiny, periodic head turn across the seam.
                weight *= ease(min(i, n - i) / 11)
            D[b] = rot(lean, bank, yaw) @ arc(IDENTITY, sample[b], weight)
        shift = Vector(
            (
                0.052 * transfer + 0.019 * flinch - 0.074 * slash - 0.025 * buckle,
                -0.178 * slash + 0.035 * flinch + 0.039 * death + 0.045 * block,
                -0.009
                + 0.003 * sin(phase) * idle
                - 0.021 * step**2
                - 0.139 * slash
                - 0.087 * block
                - 0.027 * flinch
                - 0.263 * death
                - 0.099 * buckle,
            )
        )
        rootpos = {"root": rest["root"], "pelvis": rest["pelvis"] + shift}
        D["root"] = IDENTITY
        for b in topo:
            if b in D and b not in rootpos:
                par = bones[b].parent.name
                rootpos[b] = rootpos[par] + D[par] @ (rest[b] - rest[par])
        for side, sign in (("r", -1), ("l", 1)):
            names = ["thigh_" + side, "calf_" + side, "foot_" + side]
            hip = rootpos["pelvis"] + D["pelvis"] @ (rest[names[0]] - rest["pelvis"])
            # Ground the leading heel or trailing toe of the actual boot. These
            # contact vertices lie at -206 and +58 mm relative to the ankle.
            rear = max(0.0, -sign * step)
            front = max(0.0, sign * step)
            angle = 22.0 * rear**2 - 6.0 * front**3
            angle += (26.0 * slash + 51.0 * death) if side == "l" else 0
            plant = rot(angle)
            pivot = Vector((0, -0.206 if angle >= 0 else 0.058, -rest[names[2]].z - 0.022))
            correction = pivot - plant @ pivot
            ankle = (
                Vector(
                    (
                        sign
                        * (
                            0.196
                            - 0.061 * walk
                            + (0.004 if side == "r" else -0.048) * slash
                            - 0.045 * death
                        ),
                        0.012
                        + 0.102 * death
                        + 0.018 * slash
                        + sign * (-0.036 - 0.130 * step + 0.256 * slash + 0.229 * death),
                        rest[names[2]].z + 0.022,
                    )
                )
                + correction
            )
            leg_hint = sample[names[0]] @ (rest[names[1]] - rest[names[0]])
            pole = (
                hip
                + Vector(
                    (sign * (0.15 - 0.085 * slash - (0.114 * death if side == "l" else 0)), -0.77, -0.15)
                )
                + leg_hint * 0.36
            )
            q, r, foot = solve_limb(rest, names, hip, ankle, pole)
            D[names[0]], D[names[1]], D[names[2]] = q, r, plant
            D["ball_" + side] = plant
            errors.append(abs(foot.z - ankle.z))
            anchor = "ik_foot_" + side
            D[anchor] = plant
            pins[anchor] = ankle + plant @ (rest[anchor] - rest[names[2]]) - rest[anchor]
            names = ["upperarm_" + side, "lowerarm_" + side, "hand_" + side]
            clav = "clavicle_" + side
            sh = rootpos[clav] + D[clav] @ (rest[names[0]] - rest[clav])
            upper = rest[names[1]] - rest[names[0]]
            fore = rest[names[2]] - rest[names[1]]
            residual = (sample[names[0]] @ upper - upper) + (sample[names[1]] @ fore - fore)
            if side == "r":
                p = Vector((-0.369, -0.208, 1.007)) + Vector(
                    (
                        -0.030 * step - 0.025 * walk,
                        -0.072 * step - 0.038 * walk,
                        0.006 * idle * sin(phase) + 0.052 * step,
                    )
                )
                for f, v in (
                    (wind, (-0.414, -0.224, 1.416)),
                    (slash, (-0.411, -1.029, 1.051)),
                    (recoil, (-0.309, -0.811, 0.859)),
                    (block, (-0.072, -0.510, 1.325)),
                    (flinch, (-0.516, -0.154, 1.101)),
                    (death, (-0.681, -0.582, 0.423)),
                    (victory, (-0.344, -0.304, 1.614)),
                ):
                    p = p.lerp(Vector(v), f)
                turn = rot(
                    -13 * wind + 26 * slash - 16 * victory + 83 * buckle + 9 * recoil - 12 * block,
                    13 * victory + 96 * block - 8 * flinch - 12 * slash - 33 * buckle,
                    9 * wind + 11 * slash + 27 * block,
                )
                contacts.append(slash)
            else:
                p = Vector((0.406, -0.228, 0.955)) + Vector(
                    (
                        0.108 * max(step, 0) - 0.010 * min(step, 0),
                        0.086 * step - 0.027 * walk,
                        0.005 * idle * sin(phase) - 0.042 * step,
                    )
                )
                for f, v in (
                    (wind, (0.385, -0.206, 0.995)),
                    (slash, (0.567, -0.266, 0.924)),
                    (block, (0.466, -0.161, 0.962)),
                    (flinch, (0.409, -0.271, 0.975)),
                    (death, (0.526, -0.400, 0.408)),
                    (victory, (0.413, -0.265, 0.993)),
                ):
                    p = p.lerp(Vector(v), f)
                turn = rot(
                    8 * step + 3 * flinch + 5 * death,
                    3 * wind - 7 * slash - 9 * death,
                    5 * step + 5 * block,
                )
            p += residual * (0.09 * envelope)
            pole = sh + Vector((sign * 0.162, 0.14, -0.44)) + sample[names[0]] @ upper * 0.29
            q, r, _ = solve_limb(rest, names, sh, p, pole)
            hand, fingers, _ = hands[side]
            # Keep the basket upright while sharing pronation along the forearm.
            axis = (r @ fore).normalized()
            # Constrain the actual palm axis. Preserving the socket and the
            # finger chain as a unit avoids breaking the bind during fast poses.
            fingers_base = (
                sum((rest[f + "_01_" + side] for f in ("index", "middle", "ring", "pinky")), Vector()) / 4
            )
            palm = (fingers_base - rest[names[2]]).normalized()
            if side == "l":
                # Turn the loop around gravity before pitch correction. This
                # protects the vertical hang and the weight of the basket.
                current = turn @ hand @ palm
                delta = math.atan2(
                    current.x * axis.y - current.y * axis.x, current.x * axis.x + current.y * axis.y
                )
                turn = rot(z=math.degrees(max(-1.21, min(1.21, 0.74 * delta)))) @ turn
            current = turn @ hand @ palm
            swing = current.rotation_difference(axis)
            limit = radians(24 if side == "r" else 23)
            residual_angle = limit * math.tanh(swing.angle / limit)
            correction = max(0, 1 - residual_angle / max(1e-7, swing.angle))
            turn = arc(IDENTITY, swing.to_matrix(), correction) @ turn
            wrist_angles[side].append(math.degrees(axis.angle(turn @ hand @ palm)))
            swivel = (turn @ hand @ r.transposed()).to_quaternion()
            axial = axis * Vector((swivel.x, swivel.y, swivel.z)).dot(axis)
            twist = Quaternion((swivel.w, *axial)).normalized()
            r = arc(IDENTITY, twist.to_matrix(), 0.84) @ r
            D[names[0]], D[names[1]], D[names[2]] = q, r, turn @ hand
            for bn, delta in fingers.items():
                D[bn] = D[names[2]] @ delta
        for tag in ("l", "r", "c"):
            for k in (1, 2, 3) if tag == "c" else (1, 2):
                D[f"cape_{tag}_0{k}"] = arc(D["spine_03"], IDENTITY, min(1, k * 0.47)) @ rot(
                    -0.76 * idle * sin(phase - 0.46 * k) - 1.3 * step + 7.2 * slash + 17.5 * death,
                    1.8 * step - 3.4 * buckle,
                    0,
                )
        # Shoulder cap bones stay referenced to the upper torso, with the hem riding
        # on each sleeve as it lifts. Never transfer the collar to clavicles.
        # Carry the skirt forward over the bent knees and let the trailing
        # cloth gather on the way down. The tip follows the centre chain at 30%.
        gather = ease((i - 9) / 14) if clip == "DeathSettle" else 0
        knee_lift = ease((i - 6) / 16) if clip == "DeathSettle" else 0
        rise = {
            **pins,
            "cape_c_01": D["spine_03"].transposed()
            @ (Vector((0, 0.103, 0.362)) * gather + Vector((0, 0.555, 0.126)) * slash),
            "skirt_b_01": D["pelvis"].transposed()
            @ (Vector((0, 0.051, 0.113)) * gather + Vector((0, 0.062, 0.033)) * slash),
            "skirt_f_01": D["pelvis"].transposed()
            @ (
                Vector((-0.038, -0.128, 0.039)) * knee_lift
                + Vector((-0.015, -0.038, 0.012)) * slash
                + Vector((-0.002, -0.064, 0.011)) * block
                + Vector((0, -0.011, 0.004)) * flinch
            ),
        }
        for side, sign in (("r", -1), ("l", 1)):
            bn = "cape_" + side + "_01"
            upper = rest["lowerarm_" + side] - rest["upperarm_" + side]
            u = D["spine_03"].transposed() @ D["upperarm_" + side] @ upper.normalized()
            dz = 0.007 + 0.131 * max(0.0, u.z + 0.776) + 0.039 * max(0.0, -u.y - 0.2)
            if side == "l":
                # The left sleeve rolls under this edge as the basket swings clear of the skirt.
                dz += 0.042 * death + 0.030 * slash + 0.017 * flinch
            dz += (
                0.022 * walk
                + (0.053 * victory if side == "r" else 0)
                + 0.021 * block
                + 0.016 * death
                + (0.044 if side == "r" else 0.030) * slash
            )
            rise[bn] = Vector((-sign * 0.14 * dz, 0.07 * dz, dz))
            D[bn] = D["spine_03"]
            # The outside seam rides over the rolled sleeve. Its inboard
            # panel settles back against the shoulder instead of moving as
            # a rigid extension of that seam during the lunge.
            panel = f"cape_{side}_02"
            D[panel] = D[bn]
            settle = (0.145 if side == "r" else 0.093) * slash
            settle += 0.042 * death + 0.066 * victory * (side == "r")
            rise[panel] = Vector((sign * 0.085 * settle, -0.025 * settle, -settle))
        for tag in ("f", "b"):
            for k in (1, 2):
                D[f"skirt_{tag}_0{k}"] = rot(
                    ((-41 if k == 1 else -23) if tag == "f" else 3) * death
                    - (8 if tag == "f" else 0) * block
                    + (-8 if tag == "f" else 1) * step**2
                    - (15 if tag == "f" else -13) * slash
                    - (3.8 * flinch if tag == "f" else 0),
                    2.5 * step + 0.1 * buckle,
                    -4.1 * step,
                )
        # Binocular catch-up follows the head turn. Both orbits share the same
        # angular offset so that the parallel neutral gaze stays centred on the display.
        look = rot(
            -1.5 * idle * sin(phase) - 2.3 * slash + 4.0 * death + 1.1 * victory,
            0,
            -1.7 * idle * sin(phase * 2) + 3.0 * slash + 1.5 * flinch,
        )
        D["eye_l"] = D["eye_r"] = D["head"] @ look
        D["jaw"] = D["head"] @ rot(2.85 * flinch + 1.86 * slash + 1.05 * death)
        for bn in topo:
            pb = arm.pose.bones[bn]
            parent = bones[bn].parent
            dp = D[parent.name] if parent else IDENTITY
            D.setdefault(bn, dp)
            q = (
                (angular[bn].transposed() @ dp.transposed() @ D[bn] @ angular[bn])
                .to_quaternion()
                .normalized()
            )
            if bn in last and q.dot(last[bn]) < 0:
                q.negate()
            last[bn] = q.copy()
            pb.rotation_mode = "QUATERNION"
            pb.rotation_quaternion = q
            pb.location = angular[bn].transposed() @ shift if bn == "pelvis" else (0, 0, 0)
            if bn in rise:
                pb.location = angular[bn].transposed() @ rise[bn]
        _keyframe_all_pose_bones(arm, i)
    linear_boot_keys(action)
    if clip == "LungeAttack" and contacts.index(max(contacts)) != 7:
        raise ValueError("Contact frame")
    if max(max(x) for x in wrist_angles.values()) > 24.01:
        raise ValueError("Hand axis constraint")
    return {
        "max_ankle_error_mm": round(max(errors) * 1000, 4),
        "max_wrist_axis_angle_deg": {s: round(max(x), 3) for s, x in wrist_angles.items()},
    }


def main():
    bpy.ops.wm.open_mainfile(filepath=str(ROOT / "contract/mannequin_canonical.blend"))
    scene = bpy.context.scene
    scene.render.fps = 24
    scene.render.fps_base = 1.0
    arm = bpy.data.objects["ARM_Hero_Master"]
    boot_controls(arm)
    rest = {b.name: b.head_local.copy() for b in arm.data.bones}
    hands = {side: grasp(rest, side) for side in "rl"}
    sockets = {"Socket_HandR_Axe": hands["r"][2], "Socket_HandL_Basket": hands["l"][2]}
    report = {"fps": 24, "lunge_contact_frame": 7, "clips": {}}
    for clip, cfg in CLIPS.items():
        motion, metrics = read_motion(arm, clip, cfg)
        scene.render.fps = 24
        scene.render.fps_base = 1.0
        metrics.update(animate(arm, clip, motion, rest, hands))
        print(clip, metrics, flush=True)
        report["clips"][clip] = metrics
    arm.animation_data.action = bpy.data.actions["Anim_LittleRed_Idle"]
    scene.frame_start, scene.frame_end = 0, 56
    scene.frame_set(15)
    for sub, data in (("contract/sockets_rest.json", sockets), ("work/animation_metrics.json", report)):
        write_text((ROOT / sub), json.dumps(data, indent=2) + "\n", encoding="utf-8")
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT / "work/little_red_animated.blend"))


if __name__ == "__main__":
    main()
