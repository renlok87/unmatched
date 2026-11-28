"""Author Genie combat beats on the existing ten-bone cast and reuse fitted Idle A."""

import json
import shutil
import sys
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from author_cobble_and_fog_casts import (
    FPS, ROOT, author, core, digest, export_motion, import_geometry, mesh_points, sample, set_pose,
)

RIG = ROOT / "art/pipeline-candidates/ASSET-THE-GENIE-001/20261128-cast-rig-probe/SK_TheGenie_TabletopMetalRigProbe.fbx"
IDLE = ROOT / "docs/art-pipeline/animation-refs/tabletop-metal/genie-idle-a-boards/AM_TheGenie_Idle_A_Fit.fbx"
BONES = ("smoke", "spine", "head", "arm_upper.R", "arm_lower.R", "arm_upper.L")
NEUTRAL = ((0, 0, 0),) * len(BONES)
MOTIONS = {
    "LungeAttack": {
        3: ((0, -2, 0), (0, -4, -5), (0, 1, 6), (-3, -2, -8), (0, 4, -4), (0, 0, 4)),
        7: ((0, 3, 0), (0, 7, 6), (0, -2, -6), (0, 4, 15), (0, -6, 3), (0, 2, -6)),
        10: ((0, 1, 0), (0, 4, 4), (0, -1, -4), (0, 3, 9), (0, -4, 2), (0, 1, -4)),
        14: NEUTRAL,
    },
    "HitReact": {
        2: ((1, -3, 0), (3, -6, -5), (0, -5, 3), (0, -3, -9), (0, 2, 1), (2, 0, 8)),
        5: ((1, -1, 0), (1, -3, -2), (0, -3, 1), (0, -1, -4), (0, 1, 0), (1, 0, 4)),
        10: NEUTRAL,
    },
    "DeathSettle": {
        3: ((0, -2, 1), (2, -3, -4), (0, -3, 4), (2, -2, -6), (0, 3, 0), (2, 0, 7)),
        13: ((0, 4, -2), (-4, 7, -3), (-1, 9, 0), (4, 5, -10), (0, 8, 0), (-3, 0, -8)),
        18: ((0, 5, -2), (-5, 8, -4), (-1, 13, 0), (4, 8, -11), (0, 10, 0), (-4, 0, -9)),
        21: ((0, 5, -2), (-5, 8, -4), (-1, 13, 0), (4, 8, -11), (0, 10, 0), (-4, 0, -9)),
    },
}


def pose(angles):
    return dict(zip(BONES, angles if len(angles) == len(BONES) else NEUTRAL))


def run(out):
    out.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps = FPS
    body, arm = import_geometry(RIG)
    preset = core.load_preset(ROOT / "blender/_tools/presets/UM_FBX_v1.json")
    rest = np.asarray(mesh_points(body))
    lamp_contact = rest[:, 2] < 6.25
    edges = np.array([tuple(edge.vertices) for edge in body.data.edges], dtype=int)
    reports = {}

    for label, poses in MOTIONS.items():
        author(scene, arm, label, poses, pose)
        reports[label] = sample(scene, body, rest, lamp_contact, 33.6 / 1.6, edges)
        scene.frame_set(1)
        target = out / f"AM_TheGenie_{label}.fbx"
        scale = arm.scale.copy()
        arm.scale = scale * 100
        try:
            export_motion(scene, arm, body, preset, target)
        finally:
            arm.scale = scale
        reports[label]["sha256"] = digest(target)

    arm.animation_data_clear()
    set_pose(arm, pose(NEUTRAL))
    shutil.copyfile(RIG, out / "SK_TheGenie_TabletopMetal.fbx")
    shutil.copyfile(IDLE, out / "AM_TheGenie_Idle.fbx")
    reports["Idle"] = {"sha256": digest(IDLE), "durationSeconds": 2.5, "source": IDLE.relative_to(ROOT).as_posix()}
    (out / "motion-report.json").write_text(json.dumps({
        "meshExportSha256": digest(RIG),
        "unrealBones": [bone.name.replace(".", "_") for bone in arm.data.bones],
        "bones": {bone.name: bone.parent.name if bone.parent else None for bone in arm.data.bones},
        "clips": reports,
    }, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    run(Path(sys.argv[sys.argv.index("--") + 1]))
