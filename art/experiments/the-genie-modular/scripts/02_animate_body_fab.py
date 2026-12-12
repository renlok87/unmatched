"""Retarget TheGenie from unmodified Fab downloads, with a per-limb IK pass."""

import os
import sys
import json
import hashlib
import zipfile
from pathlib import Path
from math import sin, cos, pi, radians
import bpy
from mathutils import Matrix, Vector as V, Quaternion as Q, Euler

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / "scripts"))


WORK = BASE / "work"
SPEC = json.loads((BASE / "contract/character_breakdown.json").read_text())
CLIPS = SPEC["animation_library"]["clips"]
DOWNLOAD = Path(os.environ.get("THEGENIE_FAB", Path.home() / "Downloads"))
BMAP = {"pelvis": "Spine1", "spine_02": "Spine2", "spine_03": "Chest", "neck_01": "Neck1", "head": "Head"}
for side, long_name in [("l", "Left"), ("r", "Right")]:
    for src, tgt in zip(
        ("Shoulder", "Arm", "ForeArm", "Hand", "Leg", "Shin", "Foot", "ToeBase"),
        ("clavicle", "upperarm", "lowerarm", "hand", "thigh", "calf", "foot", "ball"),
    ):
        BMAP[tgt + "_" + side] = long_name + src
SEGMENTS = {
    a + "_" + suffix: b + "_" + suffix
    for a, b in [("upperarm", "lowerarm"), ("lowerarm", "hand"), ("thigh", "calf"), ("calf", "foot")]
    for suffix in "lr"
}
IDENT = Q((1, 0, 0, 0))
X, Y, Z = V((1, 0, 0)), V((0, 1, 0)), V((0, 0, 1))


def clamp(x):
    return min(1.0, max(0.0, x))


def ease(a, b, x):
    t = clamp((x - a) / (b - a))
    return t * t * (3 - 2 * t)


def frame(direction, hint):
    z = direction.normalized()
    y = z.cross(hint).normalized()
    return Matrix((y.cross(z), y, z)).transposed()


def rotation(x, y, z):
    return Euler(tuple(map(radians, (x, y, z))), "XYZ").to_quaternion()


def source_frames(arm, name, spec):
    archive = ("free_animation_pack_fbx" if name == "Idle" else "motifect_combat_complete_v1_0_fbx") + ".zip"
    with zipfile.ZipFile(DOWNLOAD / archive) as z:
        (entry,) = [i for i in z.namelist() if Path(i).name == spec["source"]]
        data = z.read(entry)
    file = BASE / "scratch" / spec["source"]
    file.write_bytes(data)
    old = set(bpy.data.objects)
    old_actions = set(bpy.data.actions)
    bpy.ops.import_scene.fbx(filepath=str(file))
    added = set(bpy.data.objects) - old
    (src,) = [o for o in added if o.type == "ARMATURE"]
    scene = bpy.context.scene
    mapping = {a: (a if name == "Idle" else b) for a, b in BMAP.items()}

    def pos(bone):
        return src.matrix_world @ src.pose.bones[mapping[bone]].head

    def initial(bone):
        return src.matrix_world @ src.data.bones[mapping[bone]].head_local

    align = {}
    for parent, child in SEGMENTS.items():
        vt = arm.data.bones[child].head_local - arm.data.bones[parent].head_local
        vs = initial(child) - initial(parent)
        align[parent] = vt.rotation_difference(vs)

    n = spec["frames"]
    start, end = src.animation_data.action.frame_range
    a, b = int(start), int(end)
    assert 0 <= a < b
    peak = a + (b - a) * 0.45
    # Read actual Fab bone transforms. Avoid Euler interpolation across +/-pi.
    sampled = []
    for i in range(n + 1):
        u = i / n
        sf = a + (b - a) * u
        if name == "LungeAttack":
            sf = a + (peak - a) * i / 7 if i <= 7 else peak + (b - peak) * (i - 7) / (n - 7)
        if name == "WalkCycle":
            sf = b - (b - a) * u
        scene.frame_set(int(sf), subframe=sf - int(sf))
        mw = src.matrix_world.to_quaternion()
        rot = {}
        for k, j in mapping.items():
            delta = (mw @ src.pose.bones[j].matrix.to_quaternion()) @ (
                mw @ src.data.bones[j].matrix_local.to_quaternion()
            ).inverted()
            rot[k] = (delta @ align.get(k, IDENT)).normalized()
        sampled.append(({k: pos(k) for k in mapping}, rot))
    report = dict(
        archive=archive,
        source=entry,
        sha256=hashlib.sha256(data).hexdigest(),
        source_fps=scene.render.fps,
        source_window=[a, b],
        aligned_segments=len(align),
        intervals=n,
    )
    for o in added:
        bpy.data.objects.remove(o, do_unlink=True)
    for act in set(bpy.data.actions) - old_actions:
        bpy.data.actions.remove(act)
    scene.render.fps, scene.render.fps_base = 24, 1.0
    return sampled, report


def grip_frame(rest, side):
    suffix = "_" + side
    middle = rest["middle_01" + suffix]
    axis = (rest["index_01" + suffix] - rest["pinky_01" + suffix]).normalized()
    along = (rest["middle_02" + suffix] - middle).normalized()
    palm = along.cross(axis).normalized()
    if palm.x * (1 if side == "r" else -1) < 0:
        palm = -palm
    # Grip runs across the palm, just proximal to the first phalanges.
    center = (rest["index_01" + suffix] + rest["pinky_01" + suffix]) * 0.5 + palm * 0.032 + along * 0.004
    return center, axis, palm


def motion(arm, rest, tracks, name, i):
    n = len(tracks) - 1
    t = i / n
    pos, pose = tracks[i]
    p0, r0 = tracks[0]
    pn, rn = tracks[-1]
    loop = name in ("Idle", "WalkCycle")
    weight = 1 if loop or name == "DeathSettle" else ease(0, 0.14, t) * (1 - ease(0.76, 1, t))

    def rel(k, anchor="pelvis"):
        v = pos[k] - pos[anchor] - (p0[k] - p0[anchor])
        if loop:
            v -= t * (pn[k] - pn[anchor] - p0[k] + p0[anchor])
        return v * weight

    def src(k, amount):
        ref = r0[k].slerp(rn[k], t) if loop else r0[k]
        settle = 1 - ease(0.81, 0.985, t) if name == "Idle" else 1.0
        return IDENT.slerp(pose[k] @ ref.inverted(), amount * weight * settle)

    phase = 2 * pi * t
    walk = float(name == "WalkCycle")
    lunge = ease(0, 7, i) * (1 - ease(7, 16, i)) if name == "LungeAttack" else 0
    wave = sin(phase)
    idle = float(name == "Idle")
    open_hand = float(name != "Idle")
    hit = ease(0, 6, i) * (1 - ease(8, 22, i)) if name == "HitReact" else 0
    block = ease(0, 10, i) * (1 - ease(17, 28, i)) if name == "DefenseBlock" else 0
    fall = ease(0, 32, i) if name == "DeathSettle" else 0
    salute = ease(1, 18, i) * (1 - ease(32, 44, i)) if name == "Victory" else 0
    stride = walk * cos(phase)
    shift = V(
        (
            0.048 * stride - 0.047 * hit + 0.113 * fall,
            -0.306 * lunge + 0.069 * hit - 0.113 * walk,
            0.008 * wave
            + 0.050 * walk * sin(phase + 0.4)
            - 0.166 * fall
            + 0.087 * salute
            - 0.031 * hit
            + 0.026 * block,
        )
    )
    shift += rel("pelvis", "foot_l") * 0.063
    D = {}
    for k, u in [
        ("pelvis", 0),
        ("spine_01", 0.19),
        ("spine_02", 0.60),
        ("spine_03", 1),
        ("neck_01", 1),
        ("head", 1),
    ]:
        xx = u * (62 * fall + 29 * lunge - 19 * hit - 11 * salute + 6 * block + 17 * walk + 0.65 * wave)
        yy = u * (-30 * fall - 8 * hit + 5 * stride + 6 * salute)
        zz = (0.42 + 0.58 * u) * (
            -18 * lunge + 20 * block + 11 * hit - 13 * salute + 11 * stride - 12 * wave * walk + 1.35 * wave
        )
        if k.startswith("neck") or k == "head":
            xx += 7 * fall - 8 * hit - 21 * lunge - 7 * salute + 4 * idle - 12 * walk
            zz += 16 * fall + 17 * lunge - 24 * block + 11 * hit + 10 * salute + 10 * wave * walk
        srcname = k if k != "spine_01" else "spine_02"
        D[k] = rotation(xx, yy, zz) @ src(srcname, 0.21 if loop else 0.12 if fall else 0.16)
    for k in ("eye_l", "eye_r"):
        D[k] = D["head"] @ rotation(-0.9 + 1.6 * sin(phase), 0, 2.1 * wave)
    D["jaw"] = D["head"] @ rotation(1 + 6 * hit + 3 * salute, 0, 0)
    # Each solution is relative to the upper thorax, with separate planes for the folded arms.
    chest = D["spine_03"]
    goals = {}
    for side, sx in (("l", 1), ("r", -1)):
        suffix = "_" + side
        a, b, c = ["%s%s" % (k, suffix) for k in ("upperarm", "lowerarm", "hand")]
        L = side == "l"
        axis = V((0.54 * sx, -0.52, -0.82))
        fore = V((0.43 * sx, -1, 0.35))
        normal = V((-0.56 * sx, -0.12, 0.87))
        if idle:
            axis = V((-0.02, -0.263, -0.167) if L else (-0.02, -0.243, -0.187))
            fore = V((-1, -0.436, -0.128) if L else (1, -0.262, 0.348))
            normal = V((0, 1, 0.49) if L else (0, 1, -0.33))
        if name == "LungeAttack":
            axis = axis.lerp(V((0.124, -1, 0.105) if L else (-0.658, 0.147, -0.824)), lunge)
            fore = fore.lerp(V((0.073, -1, 0.415) if L else (-0.86, -0.97, -0.039)), lunge)
            normal = normal.lerp(V((-0.42, -0.91, -0.26) if L else (0.14, -1, 0.36)), lunge)
        if block:
            axis = axis.lerp(V((-0.17 * sx, -0.96, -0.693 if L else -0.764)), block)
            fore = fore.lerp(V((-0.195 * sx, -0.44 if L else -0.255, 1.25)), block)
            normal = normal.lerp(V((-0.81 * sx, 0.75, 0.04)), block)
        if salute or hit:
            axis = axis.lerp(V((0.91, 0.13, -0.90) if L else (-0.475, -0.385, 0.961)), salute)
            fore = fore.lerp(V((-0.65, -0.93, -0.168) if L else (-0.124, -0.495, 1.12)), salute)
            normal = normal.lerp(V((-0.94, 0.26, -0.26) if L else (0.91, 0.24, 0)), salute)
            axis = axis.lerp(V((sx, -0.2, -0.42)), hit)
            fore = fore.lerp(V((sx * 0.74, -0.5, 0.22)), hit)
        if walk:
            # Opposed arms sell the lateral impulse even on the fixed lamp socket.
            travel = 0.5 + 0.5 * sx * wave
            axis = V((0.48 * sx, 0.83, -0.76)).lerp(V((0.10 * sx, -0.81, -0.63)), travel)
            fore = V((0.28 * sx, -0.72, -0.51)).lerp(V((-0.26 * sx, -0.91, 0.91)), travel)
            normal = V((-0.86 * sx, 0.08, -0.4)).lerp(V((-0.9 * sx, 0.55, 0.13)), travel)
        if fall:
            axis = axis.lerp(V((sx * 0.59, -0.38 if L else 0.15, -1)), fall)
            fore = fore.lerp(V((-0.17 * sx, -0.92 if L else -0.34, -0.92)), fall)
        # The native motion supplies the swing, clavicle, wrist and torso offsets.
        amp = 0.12 if idle else 0.38
        arm_v = chest @ axis.normalized()
        fore_v = chest @ fore.normalized()
        if not idle:
            arm_v = (arm_v + rel(b, a) * amp).normalized()
            fore_v = (fore_v + rel(c, b) * amp).normalized()
        else:
            arm_v = (arm_v + rel(b, a) * 0.042).normalized()
            fore_v = (fore_v + rel(c, b) * 0.036).normalized()
        D["clavicle" + suffix] = (
            chest
            @ rotation(
                0,
                -sx * ((0 if L else 17) * salute + 6 * hit + 6 * block),
                -sx * (7 * idle + 10 * lunge * L - 4 * lunge * (not L)),
            )
            @ src("clavicle" + suffix, 0.10)
        )
        aim = fore_v.copy()
        if idle:
            aim = chest @ V((-1, 0.056, -0.29) if L else (1, 0.019, 0.363)).normalized()
        elif L and lunge:
            aim = aim.lerp(chest @ V((0.060, -0.353, 0.97)), lunge).normalized()
        elif lunge:
            aim = aim.lerp(chest @ V((-0.68, -0.51, 0.51)), lunge).normalized()
        elif fall:
            aim = aim.lerp(chest @ V((-0.16 * sx, -0.03, -0.91)), fall).normalized()
        palm = chest @ normal
        rest_arm, rest_fore = rest[b] - rest[a], rest[c] - rest[b]
        rest_palm = grip_frame(rest, side)[2]
        fingers = rest["middle_01" + suffix] - rest[c]
        qa = rest_arm.rotation_difference(arm_v)
        qb = (qa @ rest_fore).rotation_difference(fore_v) @ qa
        twist = (frame(fore_v, palm) @ frame(rest_fore, rest_palm).transposed()).to_quaternion()
        D[c] = (frame(aim, palm) @ frame(fingers, rest_palm).transposed()).to_quaternion()
        D[b] = qb.slerp(twist, 0.72 - 0.30 * salute * (not L))
        D[a] = qa.slerp(
            (D[b] @ rest_arm).rotation_difference(arm_v) @ D[b],
            0.39 + 0.33 * salute * (not L) - 0.18 * lunge * (not L),
        )
        for ix, finger in enumerate(("index", "middle", "ring", "pinky")):
            for digit in (1, 2, 3):
                k = finger + "_0" + str(digit) + suffix
                length = rest["middle_02" + suffix] - rest["middle_01" + suffix]
                amount = (
                    2.1 + ix * 1.6 + open_hand * (5 + 3 * ix + 3 * wave) - lunge * 6
                    if digit == 1
                    else 3 + 4 * ix + 2.2 * wave
                )
                if not L:
                    amount += lunge * (30 if digit == 1 else 44 - 3 * ix)
                if idle:
                    amount += (
                        (11.0 if digit == 1 else 18.2 if digit == 2 else 14.1) + 0.32 * ix + (ix - 1.7) ** 2
                    )
                grip = block + salute * (0.72 if L else 1.0) + (0.41 + 0.27 * travel if walk else 0)
                amount += grip * ((53, 69, 41)[digit - 1] - ix * 3.2)
                bend = Q(length.cross(rest_palm).normalized(), radians(amount))
                spread = (
                    Q(rest_palm, radians((ix - 1.4) * sx * (4 * open_hand * (1 - grip) + 4.5 * idle)))
                    if digit == 1
                    else IDENT
                )
                D[k] = D[arm.data.bones[k].parent.name] @ spread @ bend
        D["thumb_01" + suffix] = D[c] @ Q(fingers.normalized(), radians(-9 * sx))
    points = {}
    for bone in arm.data.bones:
        k = bone.name
        if bone.parent:
            parent = bone.parent.name
            points[k] = points[parent] + D[parent] @ (rest[k] - rest[parent])
            if k == "pelvis":
                points[k] += shift
            if k not in D:
                D[k] = D[parent].copy()
        else:
            points[k], D[k] = rest[k], IDENT.copy()
    # The two skirt pivots are parented to the pelvis. The front one
    # pushes the lower current. A delayed response at the back pivot
    # lets the tassels and coat swing on the receding side of the wave.
    pulses = 0.155 * lunge - 0.082 * hit + 0.108 * block - 0.053 * fall + 0.104 * salute
    returning = (1 - cos(phase)) * (1 if loop else weight)
    surge = 0.019 * wave + 0.15 * walk * wave + pulses
    lag = sin(phase - 0.81) * (0.19 if walk else 0.022) + pulses * (0.75 + 0.22 * wave)
    sway = {
        "skirt_f_01": V(
            (
                surge,
                -0.46 * surge - 0.051 * returning * walk,
                0.049 * fall + 0.045 * salute + 0.024 * walk * wave,
            )
        ),
        "skirt_b_01": V(
            (lag, 0.26 * lag + 0.143 * lunge + 0.086 * hit, 0.087 * fall - 0.068 * block + 0.068 * walk * wave)
        ),
    }
    goals = {s: points["hand_" + s] for s in "rl"}
    for b in arm.data.bones:
        p = arm.pose.bones[b.name]
        parent = D[b.parent.name] if b.parent else IDENT
        base = b.matrix_local.to_quaternion()
        p.rotation_mode = "QUATERNION"
        p.rotation_quaternion = (base.inverted() @ parent.inverted() @ D[b.name] @ base).normalized()
        p.location = base.inverted() @ shift if b.name == "pelvis" else V()
        if b.name in sway:
            p.location = base.inverted() @ (parent.inverted() @ sway[b.name])
    return goals


def main():
    bpy.ops.wm.open_mainfile(filepath=str(BASE / "contract/mannequin_canonical.blend"))
    arm = bpy.data.objects["ARM_Hero_Master"]
    rest = {b.name: b.head_local.copy() for b in arm.data.bones}
    report = {}
    scene = bpy.context.scene
    for name, spec in CLIPS.items():
        tracks, report[name] = source_frames(arm, name, spec)
        act = bpy.data.actions.new("Anim_TheGenie_" + name)
        act.use_fake_user = True
        arm.animation_data_create()
        arm.animation_data.action = act
        arm.animation_data.action_slot = act.slots.new(id_type="OBJECT", name=arm.name)
        prev = {}
        wrists = []
        for i in range(spec["frames"] + 1):
            scene.frame_set(i)
            wrists.append(motion(arm, rest, tracks, name, i))
            for b in arm.pose.bones:
                q = b.rotation_quaternion.copy()
                if b.name in prev and q.dot(prev[b.name]) < 0:
                    q.negate()
                    b.rotation_quaternion = q
                prev[b.name] = q
                b.keyframe_insert(data_path="rotation_quaternion", frame=i)
                if b.name in (
                    "pelvis",
                    "root",
                    "cape_c_01",
                    "cape_r_01",
                    "cape_l_01",
                    "skirt_f_01",
                    "skirt_b_01",
                ):
                    b.keyframe_insert(data_path="location", frame=i)
        if name == "LungeAttack":
            contact = min(range(len(wrists)), key=lambda i: wrists[i]["l"][1])
            assert contact == 7, contact
            report[name]["peak_extension"] = contact
        if name in ("WalkCycle", "Idle"):
            for side in "lr":
                assert (V(wrists[0][side]) - V(wrists[-1][side])).length < 1e-5
        print(name, act.frame_range, flush=True)
    (WORK / "animation_metrics.json").write_text(json.dumps(report, indent=2))
    arm.animation_data.action = bpy.data.actions["Anim_TheGenie_Idle"]
    scene.frame_start, scene.frame_end = 0, 60
    scene.frame_set(15)
    bpy.ops.wm.save_as_mainfile(filepath=str(WORK / "thegenie_body_animated.blend"))


if __name__ == "__main__":
    main()
