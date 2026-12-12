"""Segment retarget, planted two-bone solves and Bruce Lee's open-hand guard."""

import math
import sys
from pathlib import Path
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from studio import WORK, CONTRACT, SIDES, UP, X, FRONT, active, check, ease, write_json, v3
from fab_tracks import sources, LIB

Q = Quaternion
V = Vector
tau = math.tau
rad = math.radians
ID = Q((1, 0, 0, 0))
# Target contact, motion source peak and cut-out. Source sample zero is the first FBX key.
WINDOWS = {
    "Idle": (0, 110, 219, 30),
    "WalkCycle": (6, 38, 83, 12),
    "LungeAttack": (2, 14, 35, 7),
    "HitReact": (2, 12, 34, 4),
    "DefenseBlock": (7, 45, 70, 10),
    "DeathSettle": (6, 49, 124, 19),
    "Victory": (0, 27, 62, 20),
}


def interp(x, pts):
    for (t1, a), (t2, b) in zip(pts, pts[1:]):
        if x <= t2:
            return a + (b - a) * ease(t1, t2, x)
    return pts[-1][1]


def frame_basis(direction, pole):
    x = direction.normalized()
    z = x.cross(pole).normalized()
    check(z.length > 0.99, "Ambiguous segment orientation")
    return Matrix((x, z.cross(x), z)).transposed().to_quaternion()


def delta(a, b):
    return a.normalized().rotation_difference(b.normalized())


class Track:
    """Transport the sampled shoulder, elbow, leg and thorax vectors out of source rest space."""

    def __init__(self, src, name, i, n):
        start, peak, end, event = WINDOWS[name]
        self.name = name
        if name == "LungeAttack":
            extension = np.linalg.norm(src["hand_r"] - src["upperarm_r"], axis=1)
            peak = int(np.argmax(extension))
        srclen = len(src["head"]) - 1
        check(peak < srclen, "Clip too short")
        end = min(end, srclen)
        k = (
            start + (peak - start) * (i / event)
            if i <= event
            else peak + (end - peak) * (i - event) / (n - event)
        )

        def sample(v):
            j = int(k)
            return V(v[j] * (1 - k + j) + v[min(j + 1, srclen)] * (k - j))

        self.p = {bone: sample(track) for bone, track in src.items()}
        self.rest = {bone: V(track[start]) for bone, track in src.items()}
        self.t = round(k, 4)
        self.env = (
            math.sin(math.pi * i / n) ** 2
            if name in ("Idle", "WalkCycle")
            else (ease(0, min(4, event), i) * (1.0 if name == "DeathSettle" else ease(n, n - 4, i)))
        )
        self.drive = 0.0
        if name == "LungeAttack":
            self.drive = max(
                0,
                min(
                    1,
                    (np.interp(k, np.arange(srclen + 1), extension) - extension[start])
                    / (extension[peak] - extension[start]),
                ),
            )
        if name == "DeathSettle":
            self.drive = ease(0.05, 2.17, self.rest["spine_01"].z - self.p["spine_01"].z)

    def offset(self, key, ref=None):
        d = self.p[key] - self.rest[key]
        if ref:
            d -= self.p[ref] - self.rest[ref]
        return d * self.env

    def segment(self, start, end, direction, blend):
        # Local T-to-A correction is per segment, before enforcing joint limits.
        correction = delta(self.rest[end] - self.rest[start], direction)
        mapped = correction @ (self.p[end] - self.p[start]).normalized()
        return direction.lerp(mapped * direction.length, blend * self.env)


def foot_controls(arm):
    """Key the IK contacts relative to the motionless root, keeping 69 deform bones.

    Solving only at integer times on a thigh-calf-foot FK chain produces an arc
    through the floor when the engine interpolates the two parent rotations.
    Independent ankle and ball tracks keep every toe planted between keys.
    """
    active(arm)
    bpy.ops.object.mode_set(mode="EDIT")
    bones = arm.data.edit_bones
    for side, _ in SIDES:
        for part in ("foot_", "ball_"):
            b = bones[part + side]
            b.use_connect = False
            b.parent = bones["root"]
    bpy.ops.object.mode_set(mode="OBJECT")
    check(len(arm.data.bones) == 69, "IK skeleton")


class Pose:
    def __init__(self, arm):
        self.arm = arm
        self.data = arm.data.bones
        self.rest = {b.name: b.head_local.copy() for b in self.data}
        self.q = {}
        self.position = {}
        self.last = {}
        self.prev = {}

    def place(self, k, rotation=None, point=None):
        parent = self.data[k].parent
        if parent:
            p = parent.name
            if p not in self.q:
                self.place(p)
            origin = self.position[p] + self.q[p] @ (self.rest[k] - self.rest[p])
            self.position[k] = point if point is not None else origin
            self.q[k] = rotation if rotation is not None else self.q[p].copy()
        else:
            self.position[k] = self.rest[k].copy()
            self.q[k] = ID.copy()
        return self.position[k]

    def two_link(self, a, b, c, target, pole):
        p = self.place(a)
        first, second = self.rest[b] - self.rest[a], self.rest[c] - self.rest[b]
        la, lb = first.length, second.length
        axis = (target - p).normalized()
        d = max(abs(la - lb) + 0.003, min(la + lb - 0.0014, (target - p).length))
        h = (d * d + la * la - lb * lb) / (2 * d)
        ortho = (pole - axis * axis.dot(pole)).normalized()
        middle = p + axis * h + ortho * math.sqrt(max(0, la**2 - h * h))
        end = p + axis * d
        # Transport the bend normal through the solve so the elbow never spins at extension.
        self.place(a, delta(first, middle - p))
        self.place(b, delta(second, end - middle))
        if c.startswith("foot_"):
            return self.place(c, point=end)
        return self.place(c)

    def digit(self, side, strength):
        r = self.rest

        def key(finger, j):
            return f"{finger}_0{j}_{side}"

        hand = "hand_" + side
        forward = (r[key("middle", 2)] - r[key("middle", 1)]).normalized()
        cross = (r[key("index", 1)] - r[key("pinky", 1)]).normalized()
        palm = forward.cross(cross).normalized()
        if (side == "l") == (palm.x > 0):
            palm = -palm
        distal = (forward - cross * forward.dot(cross)).normalized()
        # Closed angles are offsets from the individual MetaHuman joints in the
        # relaxed hand. The native ring and little fingers already have a curl.
        grip = ((53, 71, 38), (57, 72, 49), (57, 78, 52), (54, 69, 51))
        guard = ((2, 16, 9), (6, 22, 12), (16, 20, 10), (22, 27, 16))
        if side == "l":
            guard = ((3, 20, 13), (7, 30, 15), (15, 28, 18), (22, 34, 16))
        for j, finger in enumerate(("index", "middle", "ring", "pinky")):
            for i in (1, 2, 3):
                k = key(finger, i)
                d = r[key(finger, min(i + 1, 3))] - r[key(finger, min(i, 2))]
                axis = d.cross(palm).normalized()
                half = guard[j][i - 1]
                bend = half + (grip[j][i - 1] - half) * strength
                parent = self.data[k].parent.name
                offset = Q(axis, rad(bend))
                if i == 1:
                    spread = (0.269, 0.052, -0.085, -0.277)[j] * (1 - strength) + (
                        -0.077,
                        -0.039,
                        0.025,
                        0.069,
                    )[j] * strength
                    offset = Q(palm, spread * (1 if side == "l" else -1)) @ offset
                self.place(k, self.q[parent] @ offset)
        base = key("thumb", 1)
        # First open an arc around the distal index, then drape the thumb across
        # the folded second phalanges. All three targets use the rest palm basis.
        target = r[key("index", 1)] + palm * 0.038 - cross * 0.004 + forward * 0.004
        axes = (r[key("thumb", 2)] - r[base], r[key("thumb", 3)] - r[key("thumb", 2)])
        opening = [ID.slerp(delta(axes[0], target - r[base]), 0.144)]
        for level in (0.77, 0.31):
            aim = palm * level - cross * 0.19 + forward * 0.16
            opening.append(ID.slerp(delta(opening[-1] @ axes[1], aim), 0.216) @ opening[-1])
        arc = ((0.47, 0.62, 0.68), (0.75, 0.42, 0.51), (0.7, 0.25, 0.61))
        closed = ((0.69, 0.42, 0.68), (0.78, -0.61, 0.14), (0.57, -0.93, -0.10))
        for i, q in enumerate(opening):
            axis = axes[min(i, 1)]
            for point, alpha in (
                (arc[i], ease(0.08, 0.48, strength)),
                (closed[i], ease(0.55 if i == 0 else 0.56, 0.97, strength)),
            ):
                aim = distal * point[0] + cross * point[1] + palm * point[2]
                q = ID.slerp(delta(q @ axis, aim), alpha) @ q
            self.place(key("thumb", i + 1), self.q[hand] @ q)

    def key(self, index):
        for b in self.data:
            k = b.name
            if k not in self.q:
                self.place(k)
            pb = self.arm.pose.bones[k]
            pb.rotation_mode = "QUATERNION"
            # parent-space delta about the measured rest axis, independent of FBX bone roll
            inv = b.matrix_local.to_quaternion().inverted()
            world = self.q[k]
            rel = self.q[b.parent.name].inverted() @ world if b.parent else world
            q = inv @ rel @ inv.inverted()
            if k in self.prev and q.dot(self.prev[k]) < 0:
                q.negate()
            self.prev[k] = q
            pb.rotation_quaternion = q
            translate = k == "pelvis" or k.startswith(("foot_", "ball_"))
            pb.location = (inv @ (self.position[k] - self.rest[k])) if translate else (0, 0, 0)
            pb.keyframe_insert("rotation_quaternion", frame=index, group=k)
            if translate:
                pb.keyframe_insert("location", frame=index, group=k)

    def solve(self, m, i, n):
        t = i / n
        key = m.name
        r = self.rest
        self.q.clear()
        self.position.clear()
        phase = t * tau
        breath = (1 - math.cos(3 * phase)) * 0.5 if key == "Idle" else 0
        step = math.sin(phase) if key == "WalkCycle" else 0
        foot_phase = (1 - math.cos(phase * 2)) * 0.5 if key == "WalkCycle" else 0
        jab = (
            (0.46 * m.drive + 0.54 * interp(i, [(0, 0), (3, 0), (5, 0.30), (7, 1), (9, 0.55), (13, 0)]))
            if key == "LungeAttack"
            else 0
        )
        flinch = interp(i, [(0, 0), (2, 0.18), (4, 1), (7, 0.37), (10, 0)]) if key == "HitReact" else 0
        block = (
            interp(i, [(0, 0), (5, 0.55), (9, 1), (14, 0.91), (17, 0.66), (24, 0)])
            if key == "DefenseBlock"
            else 0
        )
        sink = 0.65 * m.drive + 0.35 * ease(3, 22, i) if key == "DeathSettle" else 0
        bow = ease(12, 29, i) if key == "DeathSettle" else 0
        buckle = ease(13, 26, i) if key == "DeathSettle" else 0
        salute = interp(i, [(0, 0), (9, 0.96), (14, 1), (32, 1), (40, 0.96)]) if key == "Victory" else 0
        raised = (
            interp(i, [(0, 0), (13, 0), (21, 0.84), (25, 1), (34, 0.91), (40, 0.05)])
            if key == "Victory"
            else 0
        )
        nod = math.sin(ease(4, 19, i) * math.pi) if key == "Victory" else 0
        coil = ease(0, 3, i) * ease(6, 3, i) if key == "LungeAttack" else 0
        # Keep the rear shoulder back and the leading hand higher. Release
        # the guard before the retargeted peak so each contact owns its pose.
        guard = 1 - ease(0.0, 0.81, max(block, sink, salute, jab, flinch))
        ready = guard * (1 - 0.72 * foot_phase)
        root = m.offset("spine_01")
        shift = V(
            (
                -0.092 * jab
                + 0.027 * coil
                - 0.062 * step
                + 0.021 * flinch
                + 0.012 * block
                - 0.033 * bow
                + 0.026 * buckle,
                -0.061 * jab
                + 0.040 * coil
                + 0.028 * flinch
                + 0.054 * sink
                - 0.023 * foot_phase
                - 0.053 * buckle,
                -0.042
                - 0.009 * breath
                - 0.043 * foot_phase
                - 0.074 * jab
                - 0.045 * coil
                - 0.028 * flinch
                - 0.033 * block
                - 0.261 * sink
                - 0.020 * bow
                - 0.125 * buckle
                + 0.013 * salute,
            )
        )
        shift += V((root.x * 0.015, root.y * 0.012, root.z * 0.016))
        yaw = rad(
            4.0
            + (10.8 + 1.9 * breath) * ready
            + 29 * jab
            - 10 * coil
            - 9 * flinch
            - 19 * block
            - 4 * salute
            + 12 * step
            + 13 * raised
            + 9 * bow
        )
        hip_rot = Q(UP, yaw * 0.46)
        targets, sole_rotations = {}, {}
        for side, sign in SIDES:
            k = "foot_" + side
            foot_z = r[k].z
            off = m.offset(k, "spine_01")
            # Rocking shuffle stays on the miniature. Each planted contact is solved in object space.
            swing = max(0, sign * step) ** 2
            ankle = V(
                (
                    sign * (0.253 - 0.046 * swing),
                    (0.108 if side == "l" else -0.075)
                    - 0.083 * swing
                    - 0.059 * swing * math.cos(phase) * sign,
                    foot_z + swing * 0.107,
                )
            )
            if key == "WalkCycle":
                ankle += V((off.x * 0.018, off.y * 0.012, 0)) * swing
            # Rotate about the ball of the foot. The distal phalanges and both
            # pairs of shoes use the same stationary forefoot transform.
            planted = Q(UP, rad(sign * (10 if side == "r" else 15)))
            heel_angle = (4.6 * jab + 10.0 * buckle) if side == "r" else (59.0 * buckle)
            to_ball = r["ball_" + side] - r[k]
            lateral = UP.cross(to_ball).normalized()
            rolled = planted @ Q(lateral, rad(heel_angle))
            ankle += planted @ to_ball - rolled @ to_ball
            sole_rotations[side] = (planted, rolled)
            targets[side] = ankle
            hip = r["pelvis"] + shift + hip_rot @ (r["thigh_" + side] - r["pelvis"])
            length = (r["thigh_" + side] - r["calf_" + side]).length + (r[k] - r["calf_" + side]).length
            diff = hip - ankle
            shift.z -= max(0, diff.z - math.sqrt((length - 0.003) ** 2 - diff.x**2 - diff.y**2))
        pelvis = r["pelvis"] + shift
        self.place("pelvis", hip_rot, pelvis)
        for side, sign in SIDES:
            a, b, c = ("thigh_" + side, "calf_" + side, "foot_" + side)
            pole = V((sign * (0.33 + 0.35 * sink + (0.25 if side == "l" else -0.05) * bow), -1, 0.09))
            pole = m.segment(a, b, pole, 0.13)
            pole = pole.lerp(V((0.92, -1.0, -1.22) if side == "l" else (-0.55, -1.0, -0.04)), buckle)
            end = self.two_link(a, b, c, targets[side], pole)
            check((end - targets[side]).length < 0.0001, f"Foot reach {i} {side}")
            planted, rolled = sole_rotations[side]
            self.q[c] = rolled
            ball = "ball_" + side
            self.place(ball, planted, end + rolled @ (r[ball] - r[c]))
        lean = rad(
            5
            + 23 * jab
            - 3 * coil
            - 18 * flinch
            + 7 * block
            + 23 * sink
            + 39 * bow
            + 12 * nod
            - 10 * raised
            + 7 * foot_phase
        )
        tilt = rad(
            -0.8 * breath - 10 * jab + 4 * flinch + 8 * block - 6 * sink - 15 * bow - 6 * raised - step * 6
        )
        spine_target = Q(UP, yaw) @ Q(FRONT, tilt) @ Q(X, lean)
        # Feed live Fab trunk and shoulder arcs into the torso, constrained by the board footprint.
        adjust = delta(UP, m.segment("spine_01", "spine_05", UP, 0.26))
        spine_target = adjust @ spine_target
        for k in range(1, 6):
            spine_factor = (k * 0.2) ** (1 + 0.81 * sink)
            self.place(f"spine_{k:02}", hip_rot.slerp(spine_target, spine_factor))
        gaze = Q(UP, rad(-2.7 + 3 * jab - 10 * flinch + 11 * bow - 22 * raised - 12 * block)) @ Q(
            X, rad(5 - 16 * flinch + 4 * block + 75 * bow + 20 * nod - 22 * raised)
        )
        gaze = delta(UP, m.segment("neck_01", "head", UP, 0.19)) @ gaze
        for k, f in (("neck_01", 0.38), ("neck_02", 0.74), ("head", 1.0)):
            self.place(k, spine_target.slerp(gaze, f))
        for side, sign in SIDES:
            lead = side == "r"
            clav, upper, fore, hand = [
                prefix + "_" + side for prefix in ("clavicle", "upperarm", "lowerarm", "hand")
            ]
            clav_q = (
                spine_target
                @ Q(UP, rad((9 if lead else -8) + (15 if lead else 2) * jab))
                @ Q(FRONT, rad(sign * (7 * block + (4 if lead else 0) * jab)))
            )
            self.place(clav, clav_q)
            root_a = self.place(upper)
            aim = V((-0.014, -0.417, -0.076) if lead else (0.131, -0.378, -0.130))
            aim += V((0.013, -0.025, 0.064) if lead else (-0.008, 0.047, 0.018)) * ready
            aim += (
                V((0.013 * math.sin(phase * 3) * sign, -breath * 0.015, breath * 0.012))
                if key == "Idle"
                else V()
            )
            aim += V((0.028 * step, 0.073 * sign * step, -0.047 * sign * step))
            goal = root_a + aim
            pole = V((sign * 0.963, 0.12, -0.95))
            # Shape the elbow trace from the Fab segments, then re-solve to lock the distal target.
            if jab:
                goal = goal.lerp(
                    root_a + (V((0.075, -0.53, 0.026)) if lead else V((-0.105, -0.261, 0.065))), jab
                )
                pole = pole.lerp(V((sign * 0.78, 0.07, -0.56)), jab)
            if flinch:
                goal = goal.lerp(root_a + V((sign * 0.238, -0.22, 0.070)), flinch)
            if block:
                goal = goal.lerp(
                    root_a + V((-0.052, -0.279, 0.209) if lead else (-0.038, -0.343, -0.015)), block
                )
                pole = pole.lerp(V((sign * 0.47, -0.18, -1)), block)
            if sink:
                goal = goal.lerp(root_a + V((sign * 0.079, -0.174 - 0.139 * bow, -0.463 - 0.026 * bow)), sink)
                # As the legs fold, let the hands fall past the knees instead of through them.
                arc = ease(13, 18, i) * ease(25, 20, i)
                goal += V((sign * 0.063, -0.144, 0.051)) * arc
                goal += V((-0.103, -0.056, 0.035) if lead else (0.121, 0.025, -0.164)) * buckle
                if not lead:
                    # The trailing palm clears the raised knee, then drops under gravity.
                    swing_out = ease(17, 22, i) * ease(29, 25, i)
                    goal += V((0.143, -0.038, 0.047)) * swing_out
                pole = pole.lerp(V((sign * 0.74, 0.78, -0.22)), sink)
            if salute:
                goal = goal.lerp(
                    self.position["spine_05"]
                    + V(
                        (
                            -0.108 if lead else 0.057,
                            -0.318 if lead else -0.352,
                            (0.036 if lead else -0.015) - 0.044 * nod,
                        )
                    ),
                    salute,
                )
                goal = goal.lerp(
                    root_a + (V((-0.132, -0.128, 0.376)) if lead else V((0.021, -0.267, -0.237))), raised
                )
                pole = pole.lerp(V((sign * 0.89, -0.19, -0.71)), raised)
            source_weight = {
                "Idle": 0.17,
                "WalkCycle": 0.12,
                "LungeAttack": 0.27,
                "HitReact": 0.19,
                "DefenseBlock": 0.10,
                "Victory": 0.12,
                "DeathSettle": 0.09,
            }[key]
            source_arm = m.offset(hand, upper)
            goal += source_arm * (0.26 * source_weight)
            pole = m.segment(upper, fore, pole, 0.24)
            if lead and jab:
                ext = (r[fore] - r[upper]).length + (r[hand] - r[fore]).length - 0.003
                goal = goal.lerp(root_a + V((0.076, -1, 0.268)).normalized() * ext, jab)
            end = self.two_link(upper, fore, hand, goal, pole)
            wrist_axis = (end - self.position[fore]).normalized()
            knuckles = r["middle_01_" + side] - r[hand]
            across = r["index_01_" + side] - r["pinky_01_" + side]
            ref = frame_basis(knuckles, across)
            # Roll the open hands toward one another. Ease out of the guard before
            # each authored contact so the block, fist and salute keep their own axes.
            hand_vector = V((0.34, -0.43, 0.84) if lead else (-0.18, -0.48, 0.87))
            hand_vector = hand_vector.lerp(
                V((0.315, -0.391, 0.92) if lead else (-0.29, -0.418, 0.869)), guard
            )
            hand_vector = hand_vector.lerp(
                wrist_axis, 0.24 + 0.68 * jab + 0.60 * block + 0.64 * sink + 0.49 * flinch
            )
            palm_pole = V((-0.87, 0.025, 0.42))
            if lead:
                palm_pole = V((0.91, 0.03, 0.42)).lerp(V((0.93, 0.15, 0.11)), jab)
            palm_pole = palm_pole.lerp(V((0.46, 0.594, 0.612) if lead else (-0.832, 0.134, 0.221)), guard)
            if sink:
                palm_pole = palm_pole.lerp(V((sign * 0.1, -0.99, -0.03)), sink)
                hand_vector = hand_vector.lerp(V((0.11 * sign, -0.08, -1)), bow)
            if salute:
                hand_vector = hand_vector.lerp(
                    V((0.88, -0.32, 0.33) if lead else (-0.15, -0.30, 0.96)), salute
                )
                palm_pole = palm_pole.lerp(V((0, 0.01, 1) if lead else (-1, 0.01, -0.04)), salute)
                hand_vector = hand_vector.lerp(
                    V((0.098, -0.096, 0.97) if lead else (-0.44, -0.61, 0.077)), raised
                )
                palm_pole = palm_pole.lerp(V((0.89, -0.2, 0.1) if lead else (-0.4, 0.23, 0.84)), raised)
            orientation = frame_basis(hand_vector, palm_pole) @ ref.inverted()
            self.q[hand] = orientation
            # Share pronation among the native forearm twist bones.
            for idx, portion in [(1, 0.64), (2, 0.33)]:
                k = f"lowerarm_twist_{idx:02}_{side}"
                self.place(k, self.q[fore].slerp(orientation, portion * 0.69))
            close = 0.054 + 0.035 * breath + 0.10 * flinch + (0.13 if lead else 0.72) * block
            close += ready * (-0.041 if lead else 0.136)
            close = max(
                close,
                (0.97 if lead else 0.63) * min(1, jab * 2),
                (0.95 if lead else 0.05 + 0.79 * raised) * salute,
                max(0, step * sign) * 0.49,
            )
            self.digit(side, close)
        self.key(i)
        return {
            "frame": i,
            "source_sample": m.t,
            "hand_r": v3(self.position["hand_r"]),
            "hand_l": v3(self.position["hand_l"]),
            "pelvis": v3(pelvis),
            "feet": {s: v3(v) for s, v in targets.items()},
            "toe_pivots": {s: v3(self.position["ball_" + s]) for s, _ in SIDES},
        }


def main():
    tracks = sources()
    bpy.ops.wm.open_mainfile(filepath=str(CONTRACT / "mannequin_canonical.blend"))
    scene = bpy.context.scene
    scene.render.fps = LIB["fps"]
    scene.render.fps_base = 1.0
    arm = bpy.data.objects["ARM_Hero_Master"]
    foot_controls(arm)
    arm.animation_data_create()
    report = {"fps": scene.render.fps, "bones": len(arm.data.bones), "clips": {}}
    for key, spec in LIB["clips"].items():
        name = "Anim_BruceLee_" + key
        action = bpy.data.actions.new(name)
        action.use_fake_user = True
        arm.animation_data.action = action
        solver = Pose(arm)
        n = spec["frames"]
        poses = [solver.solve(Track(tracks[key], key, i, n), i, n) for i in range(n + 1)]
        for layer in action.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    for curve in bag.fcurves:
                        for kp in curve.keyframe_points:
                            kp.interpolation = "LINEAR"
        stats = {"source": spec["source"], "frames": n, "seconds": round(n / 24, 7), "window": WINDOWS[key]}
        if spec.get("loop"):
            error = max((V(poses[0][p]) - V(poses[-1][p])).length for p in ("pelvis", "hand_l", "hand_r"))
            check(error < 0.0001, f"{key} seam {error}")
            stats["loop_error_mm"] = round(error * 1000, 6)
        if key == "LungeAttack":
            peak = min(range(n + 1), key=lambda i: poses[i]["hand_r"][1])
            check(peak == 7, f"Right hand reaches peak at {peak}")
            stats.update(contact_frame=peak, contact_seconds=peak / 24, contact_pose=poses[peak])
        errors = []
        pin_error = 0.0
        for i, p in enumerate(poses):
            scene.frame_set(i)
            for s in ("l", "r"):
                dif = arm.pose.bones["foot_" + s].head - V(p["feet"][s])
                errors.append(float(dif.length))
            for dt in (0.0, 0.25, 0.5, 0.75) if i < n else (0.0,):
                scene.frame_set(i, subframe=dt)
                for side, _ in SIDES:
                    target = V(p["toe_pivots"][side]).lerp(V(poses[min(n, i + 1)]["toe_pivots"][side]), dt)
                    pin_error = max(pin_error, (arm.pose.bones["ball_" + side].head - target).length)
        stats["quarter_frame_ball_error_mm"] = round(pin_error * 1000, 6)
        check(pin_error < 0.000025, key + " foot interpolation")
        stats["max_foot_solve_error_mm"] = round(max(errors) * 1000, 6)
        check(max(errors) < 0.00025, f"{key} pose-space reconstruction error {max(errors)}")
        check(tuple(action.frame_range) == (0, n), f"Unexpected duration {name}")
        report["clips"][key] = stats
        print(key, stats, flush=True)
        write_json(WORK / "fab" / (key + ".json"), poses)
    idle = bpy.data.actions["Anim_BruceLee_Idle"]
    arm.animation_data.action = idle
    arm.animation_data.action_slot = idle.slots[0]
    scene.frame_start, scene.frame_end = 0, 60
    scene.frame_set(15)
    write_json(WORK / "animation_metrics.json", report)
    bpy.ops.wm.save_as_mainfile(filepath=str(WORK / "bruce_body_animated.blend"))


if __name__ == "__main__":
    main()
