"""Read contact points from the actual UE animation stream, including the cooked codec path."""

import math
import hashlib
import struct
import unreal as u
from ensemble import ROOT


def measure(seq, mesh, frames, compressed, reference, order):
    api = u.AnimPoseExtensions
    opt = u.AnimPoseEvaluationOptions()
    opt.set_editor_property("optional_skeletal_mesh", mesh)
    opt.set_editor_property("extract_root_motion", False)
    opt.set_editor_property("incorporate_root_motion_into_pose", True)
    opt.set_editor_property("should_retarget", compressed)
    mode = u.AnimDataEvalType.COMPRESSED if compressed else u.AnimDataEvalType.RAW
    opt.set_editor_property("evaluation_type", mode)
    points = []
    worst = (0.0, 0, "")
    peak_key = 0.0
    squares = 0.0
    for step in range(4 * frames + 1):
        time = min(seq.get_play_length(), step / 96.0)
        sample = api.get_anim_pose_at_time(seq, time, opt)
        if not step and set(map(str, api.get_bone_names(sample))) != set(order):
            raise ValueError(f"Cannot read {mode} pose for {seq.get_name()}")
        pose = {}
        for index, name in enumerate(order):
            pos = api.get_bone_pose(sample, u.Name(name), u.AnimPoseSpaces.WORLD).translation
            pose[name] = pos
            xyz = struct.unpack_from("<3f", reference, (step * len(order) + index) * 12)
            error = math.dist(xyz, (pos.x, pos.y, pos.z)) * 10
            squares += error**2
            worst = max(worst, (error, step, name))
            if step % 4 == 0:
                peak_key = max(error, peak_key)
        points.append(pose)
    soles = ("ball_l", "ball_r")
    slip = [[(p[b] - points[0][b]).length() for b in soles] for p in points]
    peak = max(range(frames + 1), key=lambda i: points[i * 4]["hand_r"].length_squared())
    return {
        "poses": len(points),
        "joint_samples": len(order) * len(points),
        "max_joint_error_mm": round(worst[0], 6),
        "max_key_error_mm": round(peak_key, 6),
        "worst_joint_index": order.index(worst[2]),
        "worst_frame": worst[1] / 4.0,
        "joint_rms_mm": round(math.sqrt(squares / (len(order) * len(points))), 6),
        "max_root_mm": round(10 * max(p["root"].length() for p in points), 6),
        "max_anchor_shift_mm": round(
            10 * max((min(row) if "WalkCycle" in seq.get_name() else max(row)) for row in slip), 6
        ),
        "min_ball_z_cm": round(min(p[b].z for p in points for b in soles), 5),
        "max_ball_z_cm": round(max(p[b].z for p in points for b in soles), 5),
        "pelvis_drop_cm": round(points[0]["pelvis"].z - min(p["pelvis"].z for p in points), 4),
        "max_ankle_z_cm": round(max(p["foot_" + s].z for p in points for s in ("l", "r")), 5),
        "furthest_hand_frame": peak,
        "max_hand_travel_cm": round(max((p["hand_r"] - points[0]["hand_r"]).length() for p in points), 4),
    }


def verify(seq, mesh, key, meta):
    frames = meta["frames"]
    order = meta["joint_order"]
    reference = (ROOT / "work" / "cache" / (key + ".joints")).read_bytes()
    if (
        len(order) != 69
        or len(reference) != (frames * 4 + 1) * 69 * 12
        or hashlib.sha256(reference).hexdigest() != meta["joint_sha256"]
    ):
        raise ValueError(f"Invalid Blender reference poses for {key}")
    reads = {
        name: measure(seq, mesh, frames, name == "compressed", reference, order)
        for name in ("raw", "compressed")
    }
    for mode, r in reads.items():
        valid = (
            all(math.isfinite(v) for v in r.values())
            and r["max_key_error_mm"] <= 0.5
            and r["max_joint_error_mm"] <= 1.0
            and r["max_root_mm"] <= 0.01
            and r["max_anchor_shift_mm"] <= 0.25
            and 22.15 < r["min_ball_z_cm"] < 22.35
            and r["max_hand_travel_cm"] > 0.20
        )
        if "LungeAttack" in seq.get_name():
            valid &= r["furthest_hand_frame"] == 7
        if not valid:
            raise ValueError(f"Contact readback {seq.get_name()} {mode} {r}")
    return reads
