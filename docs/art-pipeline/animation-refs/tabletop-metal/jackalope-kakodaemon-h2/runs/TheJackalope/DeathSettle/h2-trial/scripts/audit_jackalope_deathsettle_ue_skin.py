"""Skin audit for the exact package reopened from the isolated Jackalope Unreal copy."""
import json
from pathlib import Path
import sys

import bpy
from mathutils.kdtree import KDTree
import numpy as np

SCRIPTS = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(SCRIPTS.parents[4] / "scripts"))
from ue_fbx_weighted_root import read_sealed_preview
from author_jackalope_deathsettle import (
    BASE, BASE_SHA, BODY, BODY_SHA, FPS, LAST, NAME, ROOT, SAMPLES, TO_UU,
    Geometry, digest, frame_set, load, points, receipt, world_pose,
)


def load_json(file):
    return json.loads(file.read_bytes())


def normalized_pose(arm):
    result = {name.replace("_L", ".L").replace("_R", ".R"): pose for name, pose in world_pose(arm).items()}
    if "root" not in result and arm.name == "root":
        # Some UE mesh FBXs promote the skeleton's outer node to Blender's armature object.
        result["root"] = arm.matrix_world.copy()
    return result


def gap(source, target):
    index = KDTree(len(source))
    for i, point in enumerate(source):
        index.insert(point, i)
    index.balance()
    return max(index.find(point)[2] for point in target)


def audit():
    engine = ROOT / "ue-project"
    reopened = load_json(engine / "ue-readback.json")
    exported = load_json(engine / "ue-import.json")
    authored = load_json(ROOT / "blender-roundtrip.json")
    seed_receipt = load_json(engine / "ue-seed-export.json")
    seed_fbx = engine / "jackalope-neutral-ue-readback.fbx"
    if seed_receipt["status"] != "pass" or digest(seed_fbx) != seed_receipt["ueNeutralPreviewFbxSHA256"]:
        raise ValueError("Canonical neutral preview export failed integrity check")
    clip = engine / "Content/PipelineCandidates/TheJackalope/H2Anim" / (NAME + ".uasset")
    fbx = engine / "jackalope-deathsettle-ue-readback.fbx"
    if (reopened["status"] != "pass" or exported["status"] != "pass"
            or reopened["packageSHA256"] != exported["packageSHA256"] or digest(clip) != reopened["packageSHA256"]
            or digest(fbx) != reopened["previewMeshFbxSHA256"] or reopened["poseSamples"] != len(SAMPLES)
            or reopened["sourceFbxSHA256"] != authored["animationFbxSHA256"]
            or digest(BODY) != BODY_SHA or digest(BASE) != BASE_SHA):
        raise ValueError("Unverified isolated Unreal geometry or animation package")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps, scene.render.fps_base = FPS, 1
    body, rig, preview_root = read_sealed_preview(fbx, load)
    base, _ = load(BASE)
    stock, _ = load(BODY)
    seed, _, seed_root = read_sealed_preview(seed_fbx, load)
    scene.render.fps, scene.render.fps_base = FPS, 1
    first, last = map(float, rig.animation_data.action.frame_range)
    if first != 1 or last not in (first + LAST, first + LAST + 1):
        raise ValueError(f"Unexpected preview FBX timing: {first=} {last=}")
    frame_set(scene, first)
    gauge = Geometry(body, rig, base)
    gauge.pose0 = normalized_pose(rig)
    reference_bones = {name.replace("_L", ".L").replace("_R", ".R") for name in load_json(engine / "source-preview.json")["boneParents"]}
    if reference_bones != gauge.pose0.keys():
        raise ValueError(f"Unexpected recovered reference hierarchy: {tuple(gauge.pose0)}")
    donor_neutral = points(stock) * TO_UU
    canon_neutral = points(seed) * TO_UU
    donor_gap = max(gap(donor_neutral, canon_neutral), gap(canon_neutral, donor_neutral))
    neutral_gap = max(gap(canon_neutral, gauge.neutral), gap(gauge.neutral, canon_neutral))
    print(f"JACKALOPE_CANONICAL_NEUTRAL_VERTEX_CLOUD_ERROR_UU={neutral_gap:.10f}; donor-to-canonical baseline={donor_gap:.10f}", flush=True)
    if neutral_gap > .002:
        raise ValueError(f"UE neutral trial geometry differs from the exact UE neutral seed: {neutral_gap}")
    rows = []
    for frame in SAMPLES:
        frame_set(scene, first + frame)
        rows.append(gauge.sample(frame, points(body) * TO_UU, normalized_pose(rig)))
    summary = gauge.summarize(rows)
    frame_set(scene, first + LAST)
    end = points(body) * TO_UU
    hold_drift = float(np.linalg.norm(end - gauge.terminal, axis=1).max())
    if hold_drift > .0003:
        raise ValueError(f"The saved animation does not maintain the checked lower terminal: {hold_drift}")
    pairs = tuple(zip(rows, authored["quarterFrames"], strict=True))
    canonical_radius = rows[0]["bodyRadiusUU"]
    authored_radius = authored["quarterFrames"][0]["bodyRadiusUU"]
    difference = {
        "maxRadiusExcursionDifferenceUU": max(abs((row["bodyRadiusUU"] - canonical_radius) - (src["bodyRadiusUU"] - authored_radius)) for row, src in pairs),
        "neutralRadiusDifferenceVersusDonorUU": canonical_radius - authored_radius,
        "maxChestDifferenceUU": max(float(np.linalg.norm(np.asarray(row["chestOffsetUU"]) - src["chestOffsetUU"])) for row, src in pairs),
        "maxMuzzleDifferenceUU": max(float(np.linalg.norm(np.asarray(row["muzzleMedianOffsetUU"]) - src["muzzleMedianOffsetUU"])) for row, src in pairs),
    }
    if difference["maxRadiusExcursionDifferenceUU"] > .004 or difference["maxChestDifferenceUU"] > .005 or difference["maxMuzzleDifferenceUU"] > .006:
        raise ValueError(f"UE preview skin differs from Blender source motion: {difference}")
    out = {
        "status": "pass", "productionEligibility": False, "method": "Direct skin from isolated reopened UE preview-mesh FBX, preserving the exported Root skin cluster",
        "rootSkinCluster": {"preview": preview_root, "frozenSeed": seed_root},
        "packageSHA256": reopened["packageSHA256"], "previewMeshFbxSHA256": digest(fbx),
        "sourceAnimationFbxSHA256": authored["animationFbxSHA256"], "sourceBodySHA256": BODY_SHA, "baseSHA256": BASE_SHA,
        "frameRange": [first, last], "trueFrameRange": [first, first + LAST], "fps": FPS,
        "maxNeutralVertexCloudErrorVersusCanonicalSeedUU": neutral_gap,
        "maxCanonicalSeedVertexCloudDifferenceVersusOfflineStockUU": donor_gap,
        "canonicalSeedPreviewFbxSHA256": digest(seed_fbx), "terminalHoldSurfaceDeltaUU": hold_drift,
        **difference, "geometry": summary, "quarterFrames": rows,
    }
    if last > first + LAST:
        frame_set(scene, last)
        extra = float(np.linalg.norm(points(body) * TO_UU - end, axis=1).max())
        out["exporterPadding"] = {"frame": last, "bodyDeltaUU": extra, "insideClip": False}
    receipt(ROOT / "ue-skinned-readback.json", out)


if __name__ == "__main__":
    audit()
