"""Author and measure grounded gameplay clips on the verified Sinbad cast rig."""

import json
from math import radians
from pathlib import Path
import shutil
import sys

import bpy
from mathutils import Quaternion, Vector
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from author_cobble_and_fog_casts import FPS, ROOT, core, export_motion
from rig_probe_common import digest, import_geometry, mesh_points, pose


RIG_DIR = ROOT / "art/pipeline-candidates/ASSET-SINBAD-001/20261128-cast-rig-probe"
RIG = RIG_DIR / "SK_Sinbad_TabletopMetalRigProbe.fbx"
SHOTS = {
    "Idle": {
        16: {"head": (0, -4, 6), "spine": (0, 0, 3), "arm_lower.R": (0, -2, 0)},
        37: {"head": (0, 3, -6), "arm_upper.L": (0, 4, 0)},
        56: {},
    },
    "LungeAttack": {
        3: {"head": (0, 0, -6), "spine": (0, 0, -5), "arm_lower.R": (0, -4, 0)},
        7: {"spine": (0, 0, 9), "head": (0, -4, -3), "arm_upper.R": (-7, 0, 0),
            "arm_lower.R": (0, -11, 0), "hand.R": (0, 0, 6), "arm_upper.L": (0, 8, 0)},
        10: {"spine": (0, 0, 5), "arm_upper.R": (-3, 0, 0), "arm_lower.R": (0, -6, 0)},
        14: {},
    },
    "HitReact": {
        2: {"spine": (-5, 0, -5), "head": (-6, 0, 3), "arm_lower.R": (0, -4, 0),
            "arm_upper.L": (0, 6, 0)},
        5: {"spine": (-3, 0, -2), "head": (-3, 0, 2), "arm_lower.R": (0, -2, 0)},
        10: {},
    },
    "DeathSettle": {
        3: {"spine": (-4, 0, -4), "head": (-5, -2, 3), "arm_lower.R": (0, -4, 0)},
        13: {"spine": (0, 0, 7), "head": (15, -4, -4), "arm_upper.R": (-5, 0, 0),
             "arm_lower.R": (0, -9, 0), "hand.R": (0, 0, 4), "arm_upper.L": (0, 5, 0)},
        18: {"spine": (0, 0, 9), "head": (22, -5, -5), "arm_upper.R": (-7, 0, 0),
             "arm_lower.R": (0, -11, 0), "hand.R": (0, 0, 6), "arm_upper.L": (0, 7, 0)},
        21: {"spine": (0, 0, 9), "head": (22, -5, -5), "arm_upper.R": (-7, 0, 0),
             "arm_lower.R": (0, -11, 0), "hand.R": (0, 0, 6), "arm_upper.L": (0, 7, 0)},
    },
}


def author(scene, arm, keys):
    arm.animation_data_clear()
    scene.frame_end = max(keys) + 1
    axes = ((1, 0, 0), (0, 1, 0), (0, 0, 1))
    for frame, angles in {0: {}, **keys}.items():
        # World axes match the rig probe. Compose multi-axis rotations on the same bone.
        pose(arm, [])
        for name, xyz in angles.items():
            bone = arm.pose.bones[name]
            basis = (arm.matrix_world @ bone.bone.matrix_local).to_3x3().inverted()
            rotation = Quaternion()
            for axis, angle in zip(axes, xyz):
                rotation = Quaternion((basis @ Vector(axis)).normalized(), radians(angle)) @ rotation
            bone.rotation_quaternion = rotation
        for bone in arm.pose.bones:
            bone.keyframe_insert(data_path="rotation_quaternion", frame=frame + 1, group=bone.name)
    scene.frame_set(1)


def check_motion(scene, body, rest, scale, edges):
    support = rest[:, 2] < 6.25
    start, end = edges.T
    lengths = np.linalg.norm(rest[start] - rest[end], axis=1)
    valid = lengths > .2
    radius = drift = peak = 0.0
    edge_ratio = 1.0
    min_z = float("inf")
    for half_frame in range(2, 2 * scene.frame_end + 1):
        frame, subframe = divmod(half_frame, 2)
        scene.frame_set(frame, subframe=subframe / 2)
        points = np.asarray(mesh_points(body))
        delta = np.linalg.norm(points - rest, axis=1)
        radius = max(radius, np.linalg.norm(points[:, :2], axis=1).max() * scale)
        drift = max(drift, delta[support].max())
        peak = max(peak, delta.max())
        min_z = min(min_z, points[:, 2].min())
        ratio = np.linalg.norm(points[start[valid]] - points[end[valid]], axis=1) / lengths[valid]
        edge_ratio = max(edge_ratio, np.quantile(np.maximum(ratio, 1 / ratio), .99))
    if radius > 33.6001 or drift > .05 or min_z < 5.95 or peak < .5 or edge_ratio > 1.38:
        raise ValueError(f"Motion outside cast limits: {radius=:.4f} {drift=:.4f} {min_z=:.4f} "
                         f"{peak=:.4f} {edge_ratio=:.4f}")
    return {
        "durationSeconds": (scene.frame_end - 1) / FPS,
        "maxBoardRadiusUU": round(float(radius), 5),
        "supportDriftUU": round(float(drift), 5),
        "minZUU": round(float(min_z), 5),
        "maxDisplacementUU": round(float(peak), 5),
        "edgeRatioP99": round(float(edge_ratio), 5),
    }


def run(out):
    out.mkdir(parents=True, exist_ok=True)
    settings = json.loads((ROOT / "unreal/Unmatched/Config/Heroes/S08HeroesV2.json").read_text())
    sinbad = next(fighter for fighter in settings["fighters"] if fighter["key"] == "Sinbad")
    scale = sinbad["budgetUU"] / sinbad["figureTopUU"]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps = FPS
    body, arm = import_geometry(RIG)
    rest = np.asarray(mesh_points(body))
    edges = np.array([tuple(edge.vertices) for edge in body.data.edges], dtype=int)
    preset = core.load_preset(ROOT / "blender/_tools/presets/UM_FBX_v1.json")
    reports = {}
    for clip, keys in SHOTS.items():
        author(scene, arm, keys)
        try:
            reports[clip] = check_motion(scene, body, rest, scale, edges)
        except ValueError as error:
            raise ValueError(f"{clip}: {error}") from error
        scene.frame_set(1)
        target = out / f"AM_Sinbad_{clip}.fbx"
        unit_scale = arm.scale.copy()
        arm.scale = unit_scale * 100
        try:
            export_motion(scene, arm, body, preset, target)
        finally:
            arm.scale = unit_scale
        reports[clip]["sha256"] = digest(target)

    shutil.copyfile(RIG, out / "SK_Sinbad_TabletopMetal.fbx")
    report = {
        "meshExportSha256": digest(RIG),
        "bones": {bone.name: bone.parent.name if bone.parent else None for bone in arm.data.bones},
        "unrealBones": [bone.name.replace(".", "_") for bone in arm.data.bones],
        "clips": reports,
    }
    (out / "motion-report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    run(Path(sys.argv[sys.argv.index("--") + 1]))
