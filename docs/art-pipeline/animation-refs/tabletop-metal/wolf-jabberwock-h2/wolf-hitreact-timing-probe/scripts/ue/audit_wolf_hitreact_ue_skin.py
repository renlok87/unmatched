"""Audit the exact restored UE Wolf HitReact sequence using its exported preview mesh."""
import json
from pathlib import Path
import sys

import bpy
from mathutils.kdtree import KDTree
import numpy as np

ROOT = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT.parent))
import author_wolf_hitreact as hit
from author_wolf_hitreact import check_motion
from author_wolf_lunge_r2 import (
    BASE, BASE_SHA, FPS, LAST, SAMPLES, SOURCE, SOURCE_SHA, TO_UU,
    Gauge, digest, load, points, set_frame, world_pose,
)



def load_json(path):
    return json.loads(path.read_bytes())


def portable_world_pose(rig):
    pose = {name.replace("_L", ".L").replace("_R", ".R"): world for name, world in world_pose(rig).items()}
    # FBX import represents the Unreal skeleton wrapper as the Blender armature object.
    pose[rig.name] = rig.matrix_world.copy()
    return pose


def support_cloud_error(first, second):
    tree = KDTree(len(first))
    for i, point in enumerate(first):
        tree.insert(point, i)
    tree.balance()
    return max(tree.find(point)[2] for point in second)


def main():
    fbx = ROOT / "wolf-hitreact-ue-readback.fbx"
    undo = load_json(ROOT / "wolf-hitreact-readback.json")
    imported = load_json(ROOT / "wolf-hitreact-import.json")
    author = load_json(ROOT / "wolf-hitreact-offline.json")
    package = ROOT / "Content/PipelineCandidates/Wolf/H2Anim/AM_Wolf_HitReact.uasset"
    if (undo["status"] != "pass" or imported["status"] != "pass"
            or undo["readbackPoseSamples"] != len(SAMPLES) or undo["skeleton"] != imported["skeleton"]
            or undo["packageSHA256"] != imported["packageSHA256"] or digest(package) != undo["packageSHA256"]
            or undo["sourceFbxSHA256"] != author["animationFbxSHA256"]
            or digest(fbx) != undo["unrealExportWithPreviewMeshSHA256"]
            or digest(BASE) != BASE_SHA or digest(SOURCE) != SOURCE_SHA):
        raise ValueError("Unverified clip, frozen input or Unreal export")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps, scene.render.fps_base = FPS, 1
    body, rig = load(fbx, True)
    stock, _ = load(SOURCE)
    base, _ = load(BASE)
    scene.render.fps, scene.render.fps_base = FPS, 1
    action = rig.animation_data.action
    first, last = map(float, action.frame_range)
    if first != 1 or last not in (first + LAST, first + LAST + 1):
        raise ValueError(f"Unexpected exported frame range {first}..{last}")
    set_frame(scene, first)
    gauge = Gauge(body, base, rig)
    gauge.rest_pose = portable_world_pose(rig)
    expected_bones = set(imported["fixedWorldBones"])
    expected_bones = {name.replace("_L", ".L").replace("_R", ".R") for name in expected_bones}
    if not expected_bones.issubset(gauge.rest_pose):
        raise ValueError(f"Reopened FBX missing {expected_bones - gauge.rest_pose.keys()}; found {rig.name=} {tuple(gauge.rest_pose)}")
    original = points(stock) * TO_UU
    # Unreal splits seam wedges on export. Compare the underlying rest surface by positions.
    neutral_error = max(support_cloud_error(original, gauge.neutral), support_cloud_error(gauge.neutral, original))
    if neutral_error > .002:
        raise ValueError(f"UE mesh does not match the frozen neutral body: {neutral_error} UU")
    rows = []
    for frame in SAMPLES:
        set_frame(scene, first + frame)
        pose = portable_world_pose(rig)
        row = gauge.sample(frame, points(body) * TO_UU, pose)
        wrapper = gauge.rest_pose[rig.name]
        row["maxArmatureWrapperMatrixDelta"] = max(abs(a - b) for left, right in zip(wrapper, pose[rig.name]) for a, b in zip(left, right))
        rows.append(row)
    summary = check_motion(rows, gauge)
    print("UE_REOPENED_SKIN", json.dumps(summary), flush=True)
    summary["maxArmatureWrapperMatrixDelta"] = max(row["maxArmatureWrapperMatrixDelta"] for row in rows)
    if summary["maxArmatureWrapperMatrixDelta"] > .00001:
        raise ValueError("The UE FBX armature wrapper moved")
    reference_rows = author["reimportedSampleMetrics"]
    max_radius_difference = max(abs(row["bodyRadiusUU"] - target["bodyRadiusUU"]) for row, target in zip(rows, reference_rows))
    max_chest_difference = max(float(np.linalg.norm(np.asarray(row["chestDisplacementUU"]) - target["chestDisplacementUU"])) for row, target in zip(rows, reference_rows))
    if max_radius_difference > .004 or max_chest_difference > .005:
        raise ValueError(f"Reopened UE skin differs from the authored probe: {max_radius_difference=}, {max_chest_difference=}")
    out = {
        "status": "pass",
        "productionEligibility": False,
        "scope": "Reopened isolated Unreal sequence exported with its preview mesh. Blender skin checked over the 11 true keys and the quarter poses between them.",
        "clip": undo["clip"],
        "skeleton": undo["skeleton"],
        "packageSHA256": undo["packageSHA256"],
        "sourceFbxSHA256": undo["sourceFbxSHA256"],
        "readbackFbxSHA256": digest(fbx),
        "sourceBodySHA256": SOURCE_SHA,
        "sourceBaseSHA256": BASE_SHA,
        "rawFrameRange": [first, last],
        "trueFrameRange": [first, first + LAST],
        "fps": FPS,
        "maxNeutralVertexCloudDifferenceUU": neutral_error,
        "maxProbeRadiusDifferenceUU": max_radius_difference,
        "maxChestDisplacementDifferenceUU": max_chest_difference,
        "geometry": summary,
        "quarterFrames": rows,
    }
    if last > first + LAST:
        set_frame(scene, first + LAST)
        end = points(body)
        set_frame(scene, last)
        distance = np.linalg.norm(points(body) - end, axis=1).max() * TO_UU
        out["outOfClipFbxExporterKey"] = {"fbxFrame": last, "maxVertexDisplacementUU": float(distance), "usable": False}
    (ROOT / "wolf-hitreact-ue-skinned-readback.json").write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
