"""Bake a one-way H2 Wolf proof from the measured terminal stance and pinned paws."""
import hashlib
import json
import math
import os
from pathlib import Path
import sys

import bpy
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree
import numpy as np

ROOT = Path(__file__).resolve().parent
MAIN = Path(os.environ["WOLF_HITREACT_REPO"]).resolve(strict=True)
INPUT = ROOT.parent / "ue"
FIGURE = json.loads((INPUT / "inputs.json").read_bytes())["inputs"]["Wolf"]
SOURCE = MAIN / "docs/art-pipeline/evidence/tabletop-metal-miniatures-2026-11-27/wolf-jabberwock/wolf-h2-preview/fbx/SK_Wolf_TabletopMetal.fbx"
BASE = MAIN / "docs/art-pipeline/evidence/tabletop-metal-miniatures-2026-11-27/wolf-jabberwock/wolf-h2-preview/fbx/SM_Wolf_TabletopMetal_Base.fbx"
TERMINAL = MAIN / "art/animation-refs/ASSET-WOLF-001/tabletop-metal/Wolf/h2-preview/input/flow-deathsettle-terminal.json"
NAME = "AM_Wolf_DeathSettle_TimingProbe"
HOLD_FRAME = 18
LAST_FRAME = 21
FPS = 24
sys.path.insert(0, str(MAIN / "tools/tripo-pipeline/anim"))
from clip_author import export_clip

# Reuse the rig probe's two-link solver with its Blender imports already available.
probe = (MAIN / "docs/art-pipeline/rig/quadruped-probe-2026-11-28/probe_quadruped.py").read_text(encoding="utf-8")
exec(probe[probe.index("def aim("):probe.index("def pulse(")], globals())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path, with_animation=False):
    old = set(bpy.context.scene.objects)
    bpy.ops.import_scene.fbx(filepath=str(path), use_anim=with_animation)
    objects = set(bpy.context.scene.objects) - old
    mesh, = [obj for obj in objects if obj.type == "MESH"]
    rig = next((obj for obj in objects if obj.type == "ARMATURE"), None)
    return mesh, rig


def points(obj):
    evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = evaluated.to_mesh()
    try:
        coords = np.empty(3 * len(mesh.vertices), dtype=np.float32)
        mesh.vertices.foreach_get("co", coords)
        matrix = np.asarray(evaluated.matrix_world, dtype=np.float64)
        return coords.reshape((-1, 3)) @ matrix[:3, :3].T + matrix[:3, 3]
    finally:
        evaluated.to_mesh_clear()


def ease(frame, start, end):
    t = max(0.0, min(1.0, (frame - start) / (end - start)))
    return t * t * (3.0 - 2.0 * t)


def bake(rig, scene, terminal):
    rest = {bone.name: bone.matrix_local.copy() for bone in rig.data.bones}
    world_to_rig = rig.matrix_world.inverted().to_3x3()
    axis = (world_to_rig @ Vector((0, 1, 0))).normalized()
    previous = {}

    def drop(meters):
        return Matrix.Translation(world_to_rig @ Vector((0, 0, -meters)))

    def turn(point, degrees):
        rotation = Quaternion(axis, math.radians(degrees)).to_matrix().to_4x4()
        return Matrix.Translation(point) @ rotation @ Matrix.Translation(-point)

    for frame in range(LAST_FRAME + 1):
        scene.frame_set(frame)
        head_progress = ease(frame, 4, HOLD_FRAME)
        angle = terminal["headBowDegrees"] * head_progress
        # Counter the brief forward reach of the pitch arc and preserve both endpoints.
        retract = Matrix.Translation(world_to_rig @ Vector((-.0030 * math.sin(math.pi * head_progress), 0, 0)))
        pelvis_progress = ease(frame, 3, HOLD_FRAME)
        chest = drop(.040 * ease(frame, 4, HOLD_FRAME))
        pelvis = drop(.027 * pelvis_progress)
        neck = chest @ retract @ turn(rest["neck"].translation, angle * .55)
        head = neck @ turn(rest["head"].translation, angle * .45)
        tail = turn(rest["tail"].translation, terminal["tailLiftDegrees"] * pelvis_progress)
        mapped = {
            "root": rest["root"],
            "pelvis": pelvis @ rest["pelvis"],
            "chest": chest @ rest["chest"],
            "neck": neck @ rest["neck"],
            "head": head @ rest["head"],
            "tail": pelvis @ tail @ rest["tail"],
        }
        for pair, delta in (("fore", chest), ("hind", pelvis)):
            for side in ("L", "R"):
                names = [f"{pair}_{part}.{side}" for part in ("upper", "lower", "paw")]
                upper, lower, paw = names
                a, k, p = (rest[name].translation for name in names)
                if delta.translation.length_squared < 1e-18:
                    mapped.update((name, rest[name]) for name in names)
                    continue
                start = delta @ a
                knee = solve_knee(start, p, (k-a).length, (p-k).length, delta @ k)
                mapped[upper], mapped[lower], mapped[paw] = aim(rest[upper], start, knee), aim(rest[lower], knee, p), rest[paw]
        for bone in rig.pose.bones:
            name = bone.name
            if bone.parent is None:
                basis = rest[name].inverted() @ mapped[name]
            else:
                parent = bone.parent.name
                local_rest = rest[parent].inverted() @ rest[name]
                basis = local_rest.inverted() @ mapped[parent].inverted() @ mapped[name]
            bone.rotation_mode = "QUATERNION"
            location, rotation, scale = basis.decompose()
            rotation.normalize()
            if name in previous:
                rotation.make_compatible(previous[name])
            previous[name] = rotation.copy()
            bone.location, bone.rotation_quaternion, bone.scale = location, rotation, scale
            for channel in ("location", "rotation_quaternion", "scale"):
                bone.keyframe_insert(data_path=channel, frame=frame)
    action = rig.animation_data.action
    action.name = NAME
    curves = action.layers[0].strips[0].channelbag(rig.animation_data.action_slot).fcurves
    for curve in curves:
        for key in curve.keyframe_points:
            key.interpolation = "LINEAR"


def geometry(body, base, scene, first):
    scale = 100 * FIGURE["scale"]
    scene.frame_set(first)
    neutral = points(body) * scale
    pedestal = points(base) * scale
    center = (pedestal.min(axis=0) + pedestal.max(axis=0)) / 2
    deck = float(pedestal[:, 2].max())
    stock_min = float(neutral[:, 2].min() - deck)
    if abs(stock_min) > .004:
        raise ValueError(f"Incorrect Wolf stock origin: {stock_min}")
    groups = {g.index: g.name.replace("_L", ".L").replace("_R", ".R") for g in body.vertex_groups}
    weights = [{groups[w.group]: w.weight for w in v.groups} for v in body.data.vertices]
    paws = {
        name: np.array([i for i, w in enumerate(weights) if w.get(name, 0) > .95 and neutral[i, 2] <= deck + .003 * scale])
        for name in ("fore_paw.L", "fore_paw.R", "hind_paw.L", "hind_paw.R")
    }
    faces = [tuple(p.vertices) for p in body.data.polygons]
    tail = [face for face in faces if all(weights[v].get("tail", 0) > .75 for v in face)]
    hind = [face for face in faces if all(sum(w for k, w in weights[v].items() if k.startswith("hind_")) > .9 for v in face)]
    tail_verts = sorted({v for face in tail for v in face})
    muzzle = np.flatnonzero(neutral[:, 0] > np.quantile(neutral[:, 0], .99))
    if any(len(ids) < 90 for ids in paws.values()) or not tail or not hind or not len(muzzle):
        raise ValueError("Missing H2 contact or tail weights")
    rows = []
    for sample in range(LAST_FRAME * 4 + 1):
        f = sample / 4
        scene.frame_set(first + int(f), subframe=f % 1)
        pose = points(body) * scale
        movement = np.linalg.norm(pose - neutral, axis=1)
        extreme = int(np.linalg.norm(pose[:, :2] - center[:2], axis=1).argmax())
        tail_surface = BVHTree.FromPolygons(pose, tail)
        hind_surface = BVHTree.FromPolygons(pose, hind)
        rows.append({
            "frame": f,
            "radialExtreme": {"vertex": extreme, "weights": weights[extreme], "positionUU": pose[extreme].tolist()},
            "radiusUU": float(max(np.linalg.norm(mesh[:, :2] - center[:2], axis=1).max() for mesh in (pose, pedestal))),
            "pawDriftUU": {name: float(movement[ids].max()) for name, ids in paws.items()},
            "deckClearanceUU": float(pose[:, 2].min() - deck),
            "tailDeckGapUU": float(pose[tail_verts, 2].min() - deck),
            "tailHindIntersections": len(tail_surface.overlap(hind_surface)),
            "muzzleMedianZUU": float(np.median(pose[muzzle, 2])),
        })
    actual = {name: max(row["pawDriftUU"][name] for row in rows) for name in paws}
    muzzle_z = [row["muzzleMedianZUU"] for row in rows]
    summary = {
        "poseSamples": len(rows),
        "pawVertexCounts": {name: len(ids) for name, ids in paws.items()},
        "maxPawDriftUU": actual,
        "maxRadiusUU": max(row["radiusUU"] for row in rows),
        "maxRadiusSample": max(rows, key=lambda row: row["radiusUU"]),
        "minDeckClearanceUU": min(row["deckClearanceUU"] for row in rows),
        "minTailDeckGapUU": min(row["tailDeckGapUU"] for row in rows),
        "tailHindIntersectionSamples": sum(row["tailHindIntersections"] > 0 for row in rows),
        "muzzleDescentUU": muzzle_z[0] - muzzle_z[-1],
        "maxConsecutiveMuzzleRiseUU": max(0, max(b-a for a, b in zip(muzzle_z, muzzle_z[1:]))),
        "muzzleHoldDriftUU": max(abs(z - muzzle_z[-1]) for z in muzzle_z[HOLD_FRAME * 4:]),
        "terminal": rows[-1],
    }
    print("WOLF_DEATH_GEOMETRY", json.dumps(summary), flush=True)
    if (summary["maxRadiusUU"] > 33.6001 or max(actual.values()) > .012 or summary["minDeckClearanceUU"] < -.012
        or summary["minTailDeckGapUU"] < .5 or summary["tailHindIntersectionSamples"]
        or summary["maxConsecutiveMuzzleRiseUU"] > .002 or summary["muzzleHoldDriftUU"] > .004
        or summary["muzzleDescentUU"] < 4):
        raise ValueError("Wolf technical probe exceeded a geometry threshold")
    return summary, rows


def main():
    readback = "--readback" in sys.argv
    terminal = json.loads(TERMINAL.read_bytes())
    if digest(SOURCE) != terminal["sourceBodySha256"] or digest(BASE) != terminal["sourceBaseSha256"]:
        raise ValueError("H2 model does not match the verified terminal pose")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps = FPS
    source = ROOT / "wolf-death-ue-readback.fbx" if readback else SOURCE
    body, rig = load(source, readback)
    base, _ = load(BASE)
    scene.render.fps, scene.render.fps_base = FPS, 1.0
    scene.frame_start, scene.frame_end = 0, LAST_FRAME
    if readback:
        action = rig.animation_data.action
        if action.frame_range[0] != 1 or not 22 <= action.frame_range[1] <= 23:
            raise ValueError(f"Unexpected UE animation frame range: {list(action.frame_range)}")
    else:
        bake(rig, scene, terminal)
    summary, poses = geometry(body, base, scene, 1 if readback else 0)
    if readback and action.frame_range[1] > 22:
        scene.frame_set(22)
        terminal_points = points(body)
        scene.frame_set(23)
        padding_drift = float(np.linalg.norm(points(body) - terminal_points, axis=1).max() * 100 * FIGURE["scale"])
        summary["outOfClipFbxExporterKey"] = {"fbxFrame": 23, "maxVertexDisplacementUU": padding_drift, "usable": False}
    if abs(summary["terminal"]["radiusUU"] - terminal["bodyRadiusUU"]) > .002 or abs(summary["terminal"]["tailDeckGapUU"] - terminal["tailDominantMinDeckGapUU"]) > .002:
        raise ValueError("Probe does not reach the verified End pose")
    receipt = {
        "status": "pass",
        "scope": "Technical H2 probe using the measured End pose and independently keyed monotonic motion.",
        "sourceBodySHA256": digest(SOURCE),
        "sourceBaseSHA256": digest(BASE),
        "terminalPNG_SHA256": terminal["pngSha256"],
        "fps": FPS,
        "intervals": LAST_FRAME,
        "terminalFromFrame": HOLD_FRAME,
        "geometry": summary,
        "poses": poses,
    }
    if readback:
        receipt["readbackFbxSHA256"] = digest(source)
        output = ROOT / "wolf-death-skinned-readback.json"
    else:
        rig.scale *= 100
        bpy.context.view_layer.update()
        fbx = ROOT / f"{NAME}.fbx"
        preset = json.loads((MAIN / "blender/_tools/presets/UM_FBX_v1.json").read_bytes())
        export_clip(rig, [], fbx, preset)
        receipt["animationFbxSHA256"] = digest(fbx)
        output = ROOT / "wolf-death-authoring.json"
    output.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
