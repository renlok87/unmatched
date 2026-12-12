"""Retarget the seven downloaded Fab takes onto Huntsman, then solve the two
grounded feet and opposing fingers. No animations or rigs are read from a hero.
"""

from pathlib import Path
import json
import math
import sys

import bpy
from mathutils import Vector, Matrix, Quaternion

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
WORK = BASE / "work"
sys.path[:0] = [str(HERE)]
from blender_runtime import bootstrap

bootstrap()
import numpy as np
from cadence import balance
from fab_source import CONTRACT, capture
from fab_retarget import Fab, basis, solve_chain, rot, apply_pose
from surfaces import TAU, smooth, lerp, sat
from hand_fit import from_blender, finger_rotations, DIGITS

FPS = 24
CLIPS = CONTRACT["animation_library"]["clips"]
# Fractions of the imported take, including the point of greatest displacement.
TAKES = {
    "Idle": (0.0, 0.10, 0.206),
    "WalkCycle": (0.44, 0.28, 0.12),
    "LungeAttack": (0.056, 0.311, 0.531),
    "HitReact": (0.001, 0.096, 0.38),
    "DefenseBlock": (0.15, 0.535, 0.902),
    "DeathSettle": (0.0, 0.315, 0.68),
    "Victory": (0.0, 0.269, 0.68),
}
CONTACT_FRAME = 7


def sample_at(take, frame, total):
    a, b, c = TAKES[take]
    k = {"LungeAttack": 7, "HitReact": 5, "DefenseBlock": 11, "DeathSettle": 19, "Victory": 16}.get(
        take, total // 2
    )
    return lerp(a, b, frame / k) if frame <= k else lerp(b, c, (frame - k) / (total - k))


def attenuate(R, factor, limit):
    q = R.to_quaternion()
    if q.w < 0:
        q.negate()
    t = min(factor, math.radians(limit) / max(0.00001, q.angle))
    return Quaternion((1, 0, 0, 0)).slerp(q, sat(t)).to_matrix()


def pulse(t, begin, peak, end):
    return smooth(begin, peak, t) * (1 - smooth(peak, end, t))


def solve_frame(take, frame, total, fab, rest, grip, right_hand, left_hand):
    """Motion layer in model space. Position targets are relative to the top of the slate."""
    t = frame / total
    phase = t * TAU
    cyc = take in ("Idle", "WalkCycle")
    u = sample_at(take, frame, total)
    motion = fab.motion(u, loop=cyc, phase=t)
    gain = 1.0 if cyc else smooth(0, 0.12, t)
    if take not in ("DeathSettle", "Victory") and not cyc:
        gain *= 1.0 - smooth(0.70, 1.0, t)
    land = pulse(t, 0, 7 / 16, 1) if take == "LungeAttack" else 0
    wind = pulse(t, 0, 2.5 / 16, 6.5 / 16) if take == "LungeAttack" else 0
    recoil = pulse(t, 0, 0.25, 0.94) if take == "HitReact" else 0
    guard = pulse(t, 0, 0.42, 1.0) if take == "DefenseBlock" else 0
    drop = smooth(0.08, 0.79, t) if take == "DeathSettle" else 0
    salute = smooth(0.03, 0.51, t) * (1.0 - 0.17 * smooth(0.52, 0.99, t)) if take == "Victory" else 0
    stride = math.sin(phase) if take == "WalkCycle" else 0
    breath = math.sin(phase) if take == "Idle" else 0
    bend = (math.cos(phase) - 1) if take == "Idle" else 0
    # Register the weight-shift component from the clips, limiting travel to one miniature.
    pelvis_move = motion["location"] * gain
    # A weighted, asymmetric contact step. The rear boot counters the strike
    # while the front knee absorbs the pelvis. In the collapse let the right
    # hip give way before the shoulders lose height.
    fall = smooth(0.28, 0.88, t) if take == "DeathSettle" else 0.0
    shift = Vector(
        (
            0.011 * breath + 0.061 * stride - 0.072 * land + 0.044 * recoil - 0.018 * drop + 0.042 * guard,
            -0.094 * land + 0.051 * recoil - 0.032 * drop + 0.015 * guard - 0.036 * stride**2,
            -0.009
            + 0.0027 * breath
            - 0.036 * stride**2
            - 0.089 * land
            - 0.115 * guard
            - 0.034 * recoil
            - 0.400 * drop,
        )
    )
    shift += Vector(
        (
            0.024 * math.tanh(pelvis_move.x * 6),
            0.017 * math.tanh(pelvis_move.y * 5),
            0.012 * math.tanh(pelvis_move.z * 9),
        )
    )
    # Clamp to the joint reach before the analytical ankle solve. A heel cannot move below the plane.
    stance = {}
    shoe = {}
    toe = {}
    # Positive roll lifts the rear heel around its anatomical metatarsal
    # hinge. The toe remains on the plane, including throughout foot exchange.
    for side, sign in [("r", -1), ("l", 1)]:
        ankle = rest["foot_" + side]
        lead = 0.028 + 0.151 * stride - 0.215 * land - 0.207 * drop - 0.117 * guard
        rear = side == "l"
        flat = Vector(
            (
                sign * (0.196 + 0.042 * guard - 0.068 * stride**2 - 0.035 * land - 0.008 * drop),
                -0.001 - sign * lead + 0.048 * land + 0.014 * stride**2 + 0.164 * drop,
                ankle.z,
            )
        )
        fore = rest["ball_" + side] - ankle
        width_axis = Vector((-fore.y, fore.x, 0.0)).normalized()
        angle = 21.0 * max(0.0, -sign * stride)
        if rear:
            angle += 25.0 * land + 39.0 * drop
        yaw_foot = sign * (4.0 + 1.8 * drop - 3.2 * stride - 2.1 * land)
        toe[side] = rot(z=yaw_foot)
        shoe[side] = toe[side] @ Matrix.Rotation(math.radians(angle), 3, width_axis)
        # Preserve the ball's world pivot exactly while the heel rotates.
        stance[side] = flat + toe[side] @ fore - shoe[side] @ fore
        hip = rest["thigh_" + side] + shift
        dist = (hip - stance[side]).length
        reach = sum(
            (rest[a + "_" + side] - rest[b + "_" + side]).length for a, b in [("thigh", "calf"), ("calf", "foot")]
        )
        shift.z -= max(0.0, dist - reach + 0.003) * 1.14
    # The slow counterturn of the spine and gaze is layered over the source take.
    D = {}
    pitch = (
        2.3
        + 1.2 * breath
        + 27 * land
        - 15 * recoil
        + 14 * guard
        + 27 * drop
        + 37 * fall
        - 6 * salute
        + 7 * stride**2
    )
    tilt = 3.6 * stride - 3 * wind - 6 * land + 9 * recoil + 9 * guard - 8 * drop - 14 * fall
    yaw = 2.5 + breath - 10 * stride - 18 * wind + 23 * land - 22 * guard + 6 * salute - 12 * fall
    for key, pct in [("pelvis", 0.20), ("spine_01", 0.40), ("spine_02", 0.68), ("spine_03", 1.0)]:
        D[key] = rot(pitch * pct, tilt * pct, yaw * pct) @ attenuate(
            motion[key], gain * (0.21 if not cyc else 0.56), 3 + 5 * pct
        )
    D["neck_01"] = rot(pitch * 0.98, tilt * 0.54, yaw * 0.61) @ attenuate(motion["neck_01"], gain * 0.35, 6.0)
    D["head"] = rot(
        3.1 + 0.85 * breath - 7 * salute + 6 * land - 18 * recoil + 50 * drop + 28 * fall + 8 * guard,
        tilt * 0.5,
        0.46 * yaw + 2 * bend,
    ) @ attenuate(motion["head"], gain * 0.41, 9)
    D["jaw"] = D["head"] @ rot(-1.6 * recoil - 0.6 * salute)
    for side in ("l", "r"):
        D["eye_" + side] = D["head"] @ rot(-1.9 - 1.8 * land, 0.0, -0.14 * yaw + (1 if side == "r" else -1) * 0.9)
    starts = {"pelvis": rest["pelvis"] + shift}

    def advance(k, parent):
        starts[k] = starts[parent] + D[parent] @ (rest[k] - rest[parent])
        return starts[k]

    advance("spine_01", "pelvis")
    advance("spine_02", "spine_01")
    advance("spine_03", "spine_02")
    for side, sign in [("r", -1), ("l", 1)]:
        a, b, c = ["thigh_" + side, "calf_" + side, "foot_" + side]
        hip = advance(a, "pelvis")
        pole = (
            hip
            + Vector((sign * (0.31 + 0.21 * drop - 0.145 * stride**2), -0.85, -0.32))
            + motion["tip_" + a] * 0.17 * gain
        )
        d, joint, end = solve_chain(rest, a, b, c, hip, stance[side], pole, "leg")
        if (end - stance[side]).length > 0.00005:
            raise RuntimeError(f"{take} f{frame}: unreachable foot {side} {(end - stance[side]).length}")
        D.update(d)
        D[c] = shoe[side]
        D["ball_" + side] = toe[side]
        starts["ball_" + side] = end + shoe[side] @ (rest["ball_" + side] - rest[c])
        starts[b], starts[c] = joint, end

    # Blocking for the three-quarter silhouette. Right grip is a fixed rigid transform of hand_r.
    rear_swing = smooth(0.0, 0.91, -stride)
    up = Vector(
        (
            -0.124
            - 0.23 * wind
            - 0.14 * land
            - 0.035 * rear_swing
            + 0.73 * drop * (1.0 - drop)
            + 0.931 * guard
            - 0.15 * salute
            - 0.66 * drop,
            0.008
            - 0.043 * breath
            + 0.34 * wind
            - 0.64 * land
            - 0.104 * guard
            + 0.13 * recoil
            + 0.53 * drop
            - 0.28 * stride
            - 0.58 * rear_swing,
            1.0 - 0.92 * drop - 0.12 * land - 0.70 * guard,
        )
    ).normalized()
    front = Vector((0.18 - 0.04 * breath - 0.27 * wind + 0.058 * guard, -1.0, 0.0))
    hand_axis = basis(up, front) @ basis(Vector(grip["up"]), Vector(grip["forward"])).transposed()
    target = Vector(
        (
            -0.449
            - 0.008 * breath
            - 0.045 * wind
            + 0.06 * land
            - 0.129 * smooth(0.0, 0.56, -stride)
            - 0.24 * drop * (1.0 - drop)
            + 0.063 * recoil
            + 0.270 * guard
            - 0.08 * salute
            - 0.197 * drop,
            -0.315
            - 0.014 * breath
            - 0.547 * land
            + 0.026 * wind
            - 0.175 * stride
            + 0.017 * recoil
            - 0.220 * guard
            + 0.125 * salute
            - 0.219 * drop,
            1.125
            + 0.011 * breath
            + 0.053 * land
            + 0.19 * wind
            + 0.081 * recoil
            - 0.004 * guard
            + 0.661 * salute
            - 0.70 * drop
            + 0.096 * stride,
        )
    )
    # Let the swinging wrist clear the horn as the left thigh comes forward.
    clear = smooth(0.04, 0.82, stride)
    left = Vector(
        (
            0.413
            + 0.052 * abs(stride)
            + 0.005 * breath
            + 0.033 * land
            + 0.016 * guard
            + 0.159 * drop
            + 0.028 * recoil,
            -0.158
            - 0.033 * breath
            + 0.221 * stride
            + 0.295 * land
            - 0.255 * guard
            - 0.131 * recoil
            - 0.322 * drop
            + 0.124 * salute,
            1.005
            + 0.080 * clear
            + 0.0065 * breath
            + 0.038 * land
            + 0.353 * guard
            + 0.112 * recoil
            - 0.523 * drop
            + 0.085 * salute,
        )
    )
    for side, sign in [("r", -1), ("l", 1)]:
        clav = "clavicle_" + side
        a, b, c = ["upperarm_" + side, "lowerarm_" + side, "hand_" + side]
        D[clav] = (
            D["spine_03"]
            @ rot(0, 17 * salute if side == "r" else 0, 10 * land + 5 * guard if side == "r" else -5 * guard)
            @ attenuate(motion[clav], gain * 0.26, 6)
        )
        advance(clav, "spine_03")
        shoulder = advance(a, clav)
        goal = (target - hand_axis @ (Vector(grip["origin_m"]) - rest[c])) if side == "r" else left
        flow = (motion["tip_" + a] + motion["tip_" + b]) * gain
        goal += flow * (0.40 if cyc else 0.115)
        pole = shoulder + Vector(
            (
                sign * (0.39 + 0.15 * guard),
                0.38 - 0.22 * land - 0.43 * guard,
                -0.60 + 0.19 * guard + 0.6 * salute * (side == "r"),
            )
        )
        # During the backswing the old guide could become collinear with
        # the extended arm. Cross-fade to a rear-facing pole before that point
        # so that the elbow plane stays continuous on both sides of contact.
        if side == "l":
            orient = smooth(0.0, 0.84, max(stride, land))
            pole = pole.lerp(shoulder + Vector((0.32, 0.84, -0.071)), orient)
        pole += motion["tip_" + a] * gain * 0.27
        d, joint, end = solve_chain(rest, a, b, c, shoulder, goal, pole, "arm")
        D.update(d)
        if side == "r":
            D[c] = hand_axis
        else:
            # Follow the forearm with a modest natural wrist extension.
            D[c] = rot(-6 * guard, 4.0 - 6 * recoil, -4.0 + 4 * stride) @ D[b]
        starts[b], starts[c] = joint, end
        hand = right_hand if side == "r" else left_hand
        for name, joint_rotation in hand.items():
            parent = (
                c
                if "_01_" in name
                else name.replace("_03_", "_02_")
                if "_03_" in name
                else name.replace("_02_", "_01_")
            )
            D[name] = D[parent] @ joint_rotation
    return D, shift, starts


def new_action(arm, name):
    act = bpy.data.actions.new(name)
    act.use_fake_user = True
    arm.animation_data_create()
    arm.animation_data.action = act
    if not act.slots:
        arm.animation_data.action_slot = act.slots.new(id_type="OBJECT", name=arm.name)
    return act


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    source, takes = capture()
    bpy.ops.wm.open_mainfile(filepath=str(BASE / "contract/mannequin_canonical.blend"))
    scene = bpy.context.scene
    scene.render.fps = 24
    scene.render.fps_base = 1.0
    arm = bpy.data.objects["ARM_Hero_Master"]
    body = bpy.data.objects["SK_Huntsman_Body"]
    grip = from_blender(arm, body)
    if (
        grip["min_clearance_mm"] < 0
        or max(min(g for k, g in grip["contact_gaps_mm"].items() if k.startswith(d)) for d in DIGITS) > 1.5
    ):
        raise ValueError(grip)
    (BASE / "contract/grip.json").write_text(json.dumps(grip, indent=2))
    rest = {b.name: b.head_local.copy() for b in arm.data.bones}
    bones = {k: np.array(v) for k, v in rest.items()}
    right = {k: Matrix(v) for k, v in finger_rotations(bones, "r", np.array(grip["angles"])).items()}
    left = {
        k: Matrix(v)
        for k, v in finger_rotations(
            bones,
            "l",
            np.array([13, 18, 12, -1.0, 18, 23, 14, -2, 23, 28, 16, 2, 25, 29, 21, 4, 0, 0, 0, 0, 0, 0, 0, 0, 0]),
        ).items()
    }
    report = dict(fps=FPS, source=source, clips={})
    for take, meta in CLIPS.items():
        count = meta["frames"]
        data = takes[meta["source"]]
        fab = Fab(data, rest, TAKES[take][0])
        # Neutralize the exact interval endpoints for loops.
        fab.base_end = fab.sample(TAKES[take][2])
        # Retain the planted keys, the impact instant and both loop extremes.
        # This bounds the error of the engine's between-frame interpolation
        # without stepping playback or changing the Fab take's duration.
        breaks = {
            "WalkCycle": [6, 12, 18],
            "LungeAttack": [CONTACT_FRAME],
            "DefenseBlock": [11],
            "HitReact": [5],
            "DeathSettle": [19],
        }.get(take, [])

        def pose_at(t):
            return solve_frame(take, t, count, fab, rest, grip, right, left)

        times, raw, corrected = balance(rest, pose_at, count, [0, *breaks, count], minimum=0.635)
        act = new_action(arm, "Anim_Huntsman_" + take)
        last = {}
        check = []
        heel_rise = []
        samples = []
        # Solve the support chain also between source keys. The scene and
        # exported takes remain 24 fps and the FBX bake samples whole frames.
        previous = {}
        peak_turn = (0.0, "root", 0.0)
        for step in range(count * 2 + 1):
            frame = step * 0.5
            D, shift, starts = pose_at(float(np.interp(frame, np.arange(count + 1), times)))
            apply_pose(arm, D, shift, last)
            for pb in arm.pose.bones:
                pb.keyframe_insert("rotation_quaternion", frame=frame)
                if pb.name in ("root", "pelvis"):
                    pb.keyframe_insert("location", frame=frame)
            for bone, mat in D.items():
                q = mat.to_quaternion()
                delta = math.degrees(q.rotation_difference(previous.get(bone, q)).angle)
                previous[bone] = q
                peak_turn = max(peak_turn, (round(min(delta, 360.0 - delta), 3), bone, frame))
            if step % 2:
                continue
            check.append(
                [
                    max(abs(starts[k].z - rest[k].z) for k in ("ball_l", "ball_r")),
                    max(math.hypot(starts[k].x, starts[k].y) for k in ("foot_l", "foot_r")),
                ]
            )
            heel_rise.append(max(starts[k].z - rest[k].z for k in ("foot_l", "foot_r")))
            samples.append([[*starts[k]] for k in ("hand_l", "hand_r", "calf_l", "calf_r", "pelvis")])
        stats = dict(
            source=meta["source"],
            frames=count,
            samples=count + 1,
            duration=count / FPS,
            solved_substeps=count * 2 + 1,
            peak_half_step_rotation=peak_turn,
            pose_times=times.round(5).tolist(),
            predicted_midpoint_mm=round(float(corrected.max()), 5),
            unretimed_midpoint_mm=round(float(raw.max()), 5),
            source_interval=TAKES[take],
            peak_toe_z_error_mm=max(x for x, y in check) * 1000,
            peak_ankle_lift_cm=max(heel_rise) * 100,
            ankle_radius_m=max(y for x, y in check),
            joint_excursion_m=np.ptp(samples, axis=0).round(5).tolist(),
        )
        if take == "LungeAttack":
            stats.update(contact_frame=CONTACT_FRAME, contact_s=CONTACT_FRAME / FPS)
            act.pose_markers.new("US08ContactAnimNotify").frame = CONTACT_FRAME
        if take in ("WalkCycle", "Idle"):
            stats["loop_error"] = float(np.max(np.abs(np.array(samples[0]) - samples[-1])))
            if stats["loop_error"] > 0.0001:
                raise AssertionError(stats)
        report["clips"][take] = stats
        print(take, stats, flush=True)
    arm.animation_data.action = bpy.data.actions["Anim_Huntsman_Idle"]
    arm.animation_data.action_slot = arm.animation_data.action.slots[0]
    scene.frame_start = 0
    scene.frame_end = 56
    scene.frame_set(15)
    (WORK / "animation_metrics.json").write_text(json.dumps(report, indent=2))
    bpy.ops.wm.save_as_mainfile(filepath=str(WORK / "huntsman_body_animated.blend"))


if __name__ == "__main__":
    main()
