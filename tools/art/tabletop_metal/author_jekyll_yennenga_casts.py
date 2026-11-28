"""Animate the existing tabletop casts for the two roster entries at 24 fps."""

import argparse
import json
from pathlib import Path
import sys

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from author_cobble_and_fog_casts import (
    FPS, IDENTITY, ROOT, author, build, core, digest, import_geometry,
    mesh_points, render_trials, sample, set_pose,
)
sys.path.insert(0, str(ROOT / "tools/tripo-pipeline/anim"))
from clip_author import export_clip


CASTS = ROOT / "docs/art-pipeline/evidence/tabletop-metal-miniatures-2026-11-27"
ARCHER = ROOT / "art/pipeline-candidates/ASSET-YENNENGA-ARCHER-001/20261128-h2-shoulder-repair/export"
# Coordinates before the common export rotation, in Unreal units.
CAST_SOURCES = {
    "DrJekyll": ("batch-09", (27, 47, ((-7, 0, 35), (-9, -3, 28), 3.5), ((7, 0, 36), (9, -4, 33), 3.6))),
    "MrHyde": ("batch-10", (26, 45, ((-9, 0, 34), (-12, -5, 27), 4.3), ((9, 0, 35), (12, -4, 28), 4.3))),
    "Yennenga": ("batch-06", (27, 47, ((-8, 0, 36), (-11, -5, 34), 3.6), ((8, 0, 35), (11, -3, 30), 3.6))),
}
MOTIONS = {
    "DrJekyll": {
        "Idle": {15: (1, -2, 0, -5, 6, 2, 0), 37: (-1, 2, 0, -2, -4, -2, 1), 56: IDENTITY},
        "LungeAttack": {3: (-4, -7, 2, 4, 4, -6, 1), 7: (9, 10, -3, -2, -7, 14, -5), 14: IDENTITY},
        "HitReact": {2: (-9, 6, 4, -8, -3, -7, 3), 5: (-4, 3, 1, -3, -1, -4, 1), 10: IDENTITY},
        "DeathSettle": {3: (-5, 3, 2, -5, -2, -4, 0), 13: (13, 4, -6, 14, -2, -8, -3),
                        18: (16, 3, -6, 17, -4, -8, -3), 21: (16, 3, -6, 17, -4, -8, -3)},
    },
    "MrHyde": {
        "Idle": {14: (-3, -3, 2, 3, -4, -5, 1), 33: (2, 2, -1, -4, 5, 4, -2), 56: IDENTITY},
        "LungeAttack": {3: (-7, -9, 3, 5, 6, -9, -4), 7: (11, 12, -4, 2, -8, 15, 6),
                        9: (8, 8, -4, 1, -5, 10, 3), 14: IDENTITY},
        "HitReact": {2: (-12, -9, -4, -6, 9, -12, 2), 5: (-5, -4, -2, -3, 3, -4, 1), 10: IDENTITY},
        "DeathSettle": {3: (-8, -5, -4, -7, 4, -8, 2), 12: (13, 4, 6, 10, -4, -6, -10),
                        18: (18, 5, 7, 14, -5, -10, -11), 21: (18, 5, 7, 14, -5, -10, -11)},
    },
    "Yennenga": {
        "Idle": {17: (-1, 1, -1, 1, 7, 0, 0), 38: (1, -2, 1, -2, -6, 0, 0), 56: IDENTITY},
        "LungeAttack": {3: (-3, -6, 1, 2, 5, 0, 0), 7: (8, 11, -2, -2, -6, 0, 0),
                        9: (5, 7, -1, -1, -4, 0, 0), 14: IDENTITY},
        "HitReact": {2: (-8, 5, 4, -7, 4, 0, 0), 5: (-4, 2, 2, -3, 1, 0, 0), 10: IDENTITY},
        "DeathSettle": {3: (-5, 4, 3, -4, 3, 0, 0), 13: (10, -3, -4, 11, 2, 0, 0),
                        18: (14, -3, -5, 14, 1, 0, 0), 21: (14, -3, -5, 14, 1, 0, 0)},
    },
}

# The archer's bow remains seated in the repaired grip. Both hands and the bow
# travel with the spine during the aim and recoil, retaining the string shape.
ARCHER_MOTIONS = {
    "Idle": {16: (1, 0, 2, -2, 0, -6, 0), 36: (-1, 1, -2, 2, 1, 4, 0), 56: IDENTITY},
    "LungeAttack": {3: (-4, 2, -5, -2, -1, 3, 0), 7: (8, -3, 8, 2, 0, -5, 0),
                    9: (-4, 2, 3, -2, 0, -2, 0), 14: IDENTITY},
    "HitReact": {2: (-8, 4, 6, -7, 2, -4, 0), 5: (-3, 1, 3, -3, 1, -2, 0), 10: IDENTITY},
    "DeathSettle": {3: (-4, 3, 3, -5, 1, -3, 0), 13: (10, 4, -6, 12, -2, 5, 0),
                    18: (15, 4, -8, 15, -3, 6, 0), 21: (15, 4, -8, 15, -3, 6, 0)},
}


def archer_pose(angles):
    return {"spine": angles[:3], "head": angles[3:6]}


def build_archer(out, render):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps = FPS
    source = ARCHER / "SK_YennengaArcher_H2.fbx"
    _, arm = import_geometry(source)
    meshes = [obj for obj in scene.objects if obj.type == "MESH"]
    base, _ = import_geometry(ARCHER / "SM_YennengaArcher_H2_Base.fbx")
    preset = core.load_preset(ROOT / "blender/_tools/presets/UM_FBX_v1.json")
    reports = {}
    for name, keys in ARCHER_MOTIONS.items():
        author(scene, arm, name, keys, archer_pose)
        checks = []
        for mesh in meshes:
            scene.frame_set(1)
            rest = np.asarray(mesh_points(mesh))
            support = rest[:, 2] < 6.1
            edges = np.array([tuple(edge.vertices) for edge in mesh.data.edges], dtype=int)
            checks.append(sample(scene, mesh, rest, support, 20.8, edges))
        scene.frame_set(1)
        path = out / f"AM_YennengaArcher_{name}.fbx"
        scale = arm.scale.copy()
        # The H2 FBX stores centimeter-space bind matrices on a 0.01-scale
        # object when read by Blender. The UM export preset expects scale 1.
        arm.scale = (1, 1, 1)
        try:
            export_clip(arm, meshes, path, preset)
        finally:
            arm.scale = scale
        reports[name] = {**next(check for check in checks if check["plantedVertices"]),
                         "meshChecks": checks, "sha256": digest(path)}
    arm.animation_data_clear()
    set_pose(arm, archer_pose(IDENTITY))
    if render:
        frames = {"Idle": 16, "LungeAttack": 7, "HitReact": 2, "DeathSettle": 18}
        poses = {"rest": archer_pose(IDENTITY), **{
            name: archer_pose(ARCHER_MOTIONS[name][frame]) for name, frame in frames.items()
        }}
        render_trials(scene, arm, base, out, poses, camera_axis=(1, .32, .20), apply_pose=set_pose)
    (out / "motion-report.json").write_text(json.dumps({
        "meshSourceSha256": digest(source), "clips": reports,
        "bones": {bone.name: bone.parent.name if bone.parent else None for bone in arm.data.bones},
        "unrealBones": [arm.name, *(bone.name.replace(".", "_") for bone in arm.data.bones)],
    }, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--render", action="store_true")
    parser.add_argument("--only", choices=(*CAST_SOURCES, "YennengaArcher"), action="append")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    for key in args.only or (*CAST_SOURCES, "YennengaArcher"):
        destination = args.output / key
        destination.mkdir(parents=True, exist_ok=True)
        if key == "YennengaArcher":
            build_archer(destination, args.render)
        else:
            batch, landmarks = CAST_SOURCES[key]
            build(key, destination, args.render, CASTS / batch / "exports" / key, landmarks, MOTIONS[key])
