"""Adapt the validated Jackalope draft retarget to the verified Wolf 1b rig."""
import json
import math
from pathlib import Path
import sys

sys.dont_write_bytecode = True

import bpy
import numpy as np
from mathutils import Matrix, Vector


repo, sources, out = [Path(value).resolve() for value in sys.argv[sys.argv.index("--") + 1:]]
rigdir = Path("art/pipeline-candidates/ASSET-WOLF-001/20261128-draft-rig-probe")
sys.path.insert(0, str(repo / rigdir))
import probe_actual_wolf as wolf

pilot = wolf.module("wolf_shared_contact", repo / wolf.REUSE)
motion = wolf.module("wolf_shared_motion", repo / wolf.PROXY)
retarget = wolf.module("jackalope_retarget", repo / "docs/art-pipeline/rig/jackalope-draft-envelope/retarget_in_cell.py")
receipt = json.loads((repo / rigdir / "rig-probe.json").read_bytes())
archive = json.loads((repo / "docs/art-pipeline/rig/tabletop-creature-export-probe-2026-11-28/readback.json").read_bytes())
norm = next(row for row in archive["cases"] if row["character"] == "Wolf")
source = sources / rigdir / receipt["fbx"]["file"]
source_glb = sources / receipt["source"]["path"]
assert retarget.sha(source) == receipt["fbx"]["sha256"] == norm["source"]["sha256"]
assert retarget.sha(source_glb) == receipt["source"]["sha256"] == wolf.SOURCE_SHA
assert retarget.sha(repo / wolf.REUSE) == receipt["framework"]["sha256"]
assert retarget.sha(repo / wolf.PROXY) == receipt["upstream_motion"]["sha256"]
pilot.CUT, pilot.SCALE = wolf.CUT, wolf.SCALE
pilot.CENTERS = {name: tuple(np.asarray(position) + wolf.OFFSET[:2]) for name, position in wolf.SOLES.items()}
retarget.SCALE = norm["sourceCoordinateToCentimetres"]
retarget.LIMIT = archive["footprintRadiusUU"]


def load_wolf(fbx):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(fbx), use_anim=True, anim_offset=0.)
    scene = bpy.context.scene
    arm, = [obj for obj in scene.objects if obj.type == "ARMATURE"]
    body, base = [next(obj for obj in scene.objects if obj.type == "MESH" and obj.name.startswith("Wolf" + kind))
                  for kind in ("Body", "Base")]
    assert all(obj.parent == arm and any(mod.type == "ARMATURE" and mod.object == arm for mod in obj.modifiers) for obj in (body, base))
    assert {bone.name: bone.parent.name if bone.parent else None for bone in arm.data.bones} == receipt["skin"]["parents"]
    assert tuple(arm.animation_data.action.frame_range) == (1, 60)
    retarget.fv(scene, 1)
    return scene, arm, body, base


def stable_contacts(scene, arm, body, base):
    retarget.fv(scene, 1)
    indices = {key: np.asarray(values) for key, values in pilot.select_contacts(body, motion).items()}
    assert {key: len(value) for key, value in indices.items()} == receipt["reimport"]["contact_patch_vertex_counts"]

    def read(obj):
        evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
        return pilot.world(evaluated.data, evaluated.matrix_world)

    first = read(body)
    rest_base = read(base)
    reference_root = (arm.matrix_world @ arm.pose.bones["root"].matrix).copy()
    peak_sole = {key: 0. for key in indices}
    max_cut = {key: 0. for key in indices}
    base_move = min_z = root_move = root_turn = 0.
    for frame in retarget.FRAMES:
        retarget.fv(scene, frame)
        points = read(body)
        base_move = max(base_move, float(np.linalg.norm(read(base) - rest_base, axis=1).max()))
        root = arm.matrix_world @ arm.pose.bones["root"].matrix
        root_move = max(root_move, (root.translation - reference_root.translation).length)
        root_turn = max(root_turn, math.degrees(root.to_quaternion().rotation_difference(reference_root.to_quaternion()).angle))
        min_z = min(min_z, float(points[:, 2].min()))
        for key, ids in indices.items():
            if key.startswith("hind") or frame <= 30:
                peak_sole[key] = max(peak_sole[key], float(np.linalg.norm(points[ids] - first[ids], axis=1).max()))
                max_cut[key] = max(max_cut[key], float(np.abs(points[ids, 2]).max()))
    scale = retarget.SCALE
    return {"patch_vertex_counts": {key: len(value) for key, value in indices.items()},
            "stable_sole_max_point_drift_UU": {key: value * scale for key, value in peak_sole.items()},
            "stable_sole_max_absolute_distance_from_cut_UU": {key: value * scale for key, value in max_cut.items()},
            "root_max_translation_UU": root_move * scale, "root_max_rotation_deg": root_turn,
            "base_max_point_drift_UU": base_move * scale, "minimum_body_relative_height_UU": min_z * scale,
            "passed_original_draft_thresholds": max(*peak_sole.values(), *max_cut.values()) <= .35 and
                  min_z >= -.35 and max(root_move, base_move) <= .005 and root_turn <= .05}


def bind_fingerprint(body, base):
    return {name: retarget.sha_bytes(pilot.world(obj.data, obj.matrix_world)) for name, obj in (("body", body), ("base", base))}


def pitch_neck(scene, arm, correction):
    edited = arm.animation_data.action.copy()
    arm.animation_data.action = edited
    pivot = arm.pose.bones["neck"]
    axis = (arm.matrix_world.to_3x3().inverted() @ Vector((1, 0, 0))).normalized()
    for frame in range(1, 61):
        retarget.fv(scene, frame)
        degrees = correction[0] * motion.pulse(frame, 1, 30) + correction[1] * motion.pulse(frame, 31, 60)
        if not degrees:
            continue
        source_matrix = pivot.matrix.copy()
        offset = Matrix.Translation(source_matrix.translation)
        rotate = Matrix.Rotation(math.radians(degrees), 4, axis)
        pivot.matrix = offset @ rotate @ offset.inverted() @ source_matrix
        bpy.context.view_layer.update()
        retarget.key_bone(pivot, frame)
    return edited


scene, arm, body, base = load_wolf(source)
origin = np.asarray(arm.matrix_world @ arm.data.bones["root"].head_local)[:2]
fingerprints = bind_fingerprint(body, base)
bind_points = {name: pilot.world(obj.data, obj.matrix_world) for name, obj in (("body", body), ("base", base))}
rest_radius = max(np.linalg.norm(points[:, :2] - origin, axis=1).max() for points in bind_points.values())
assert abs(rest_radius - norm["sourceRadius"]) < 1e-5
original_action = arm.animation_data.action

before, samples = retarget.motion_scan(pilot, motion, scene, arm, body, base, origin)
print("BASELINE", before["peak_UU"], flush=True)
trials = []
found = None
for weights in ((-3.5, -6), (-4.5, -7), (-5.5, -8), (-6.5, -9), (-7.5, -10)):
    arm.animation_data.action = original_action
    try:
        action = pitch_neck(scene, arm, weights)
        action.name = "Wolf 1b in-cell draft motion"
        candidate, _ = retarget.motion_scan(pilot, motion, scene, arm, body, base, origin, samples)
    except ValueError as exc:
        trials.append({"coefficients": weights, "error": str(exc)})
        print("IK_LIMIT", weights, exc, flush=True)
        continue
    trial = {"coefficients": weights, "peak_UU": candidate["peak_UU"], "over_count": len(candidate["frames_over"]),
             "maximum_original_sole_path_delta_UU": candidate["maximum_original_sole_path_delta_UU"]}
    trials.append(trial)
    print("TRIAL", json.dumps(trial), flush=True)
    if not candidate["frames_over"] and max(candidate["maximum_original_sole_path_delta_UU"].values()) < .05:
        found = (weights, candidate)
        break

report = {"asset_id": "ASSET-WOLF-001", "scope": "Corrected 1b draft animation; no game assets, collisions or acceptance claims.",
          "source_fbx": source.relative_to(sources).as_posix(), "corrected_draft_glb": source_glb.relative_to(sources).as_posix(), "source_fbx_sha256": retarget.sha(source), "corrected_draft_glb_sha256": retarget.sha(source_glb),
          "normalization": norm, "fixed_center_xy_raw": origin.tolist(),
          "before": before, "trials": trials, "pass": False}
if found:
    weights, candidate = found
    retarget.fv(scene, 1)
    assert bind_fingerprint(body, base) == fingerprints, "Authored bind mesh vertices changed"
    scene.frame_start, scene.frame_end = 1, 60
    result_path = out / "SK_Wolf_1bInCellProbe.fbx"
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "wolf-in-cell.blend"))
    retarget.export(scene, arm, body, base, result_path)
    scene, arm, body, base = load_wolf(result_path)
    exported_bind = {name: pilot.world(obj.data, obj.matrix_world) for name, obj in (("body", body), ("base", base))}
    maximum_bind_drift = float(max(np.linalg.norm(exported_bind[name] - bind_points[name], axis=1).max() for name in bind_points) * retarget.SCALE)
    assert not any(len(a) != len(exported_bind[name]) for name, a in bind_points.items())
    after, after_points = retarget.motion_scan(pilot, motion, scene, arm, body, base, origin, samples)
    contacts = stable_contacts(scene, arm, body, base)
    neutral_points_max = float(np.linalg.norm(after_points[0] - samples[0], axis=1).max() * retarget.SCALE)
    lateral = {"pelvis_x_delta_UU": after["pelvis_xy_excursions_UU"][0] - before["pelvis_xy_excursions_UU"][0],
               "chest_x_delta_UU": after["chest_x_excursion_UU"] - before["chest_x_excursion_UU"]}
    chest_displacement = np.linalg.norm(after_points[:, 6] - samples[0, 6], axis=1)
    phases = {
        "balance": float(max(value for frame, value in zip(retarget.FRAMES, chest_displacement) if 1 <= frame <= 30)),
        "gesture": float(max(value for frame, value in zip(retarget.FRAMES, chest_displacement) if 31 <= frame <= 60)),
    }
    report["maximum_chest_phase_displacement_raw_UU"] = phases
    gesture_indices = [index for index, frame in enumerate(retarget.FRAMES) if 31 <= frame <= 60]
    report["signed_chest_y_range_in_gesture_raw_UU"] = {
        name: [float(values.min()), float(values.max())]
        for name, points in (("before", samples), ("after", after_points))
        for values in [points[gesture_indices, 6, 1] - points[0, 6, 1]]
    }
    report.update(neck_pitch_pulse_peak_deg=weights, repair="Existing neck bone pitch pulses in balance and front-paw gesture phases. Preserve original chest, pelvis, and all paw key data.",
                  authored=candidate, exported=after, exported_contacts=contacts,
                  output_fbx=result_path.name, output_fbx_sha256=retarget.sha(result_path),
                  authored_bind_identical=True, exported_bind_vertex_max_delta_UU=maximum_bind_drift,
                  measured_neutral_marker_max_delta_UU=neutral_points_max, lateral_excursion_difference_UU=lateral)
    report["pass"] = (not after["frames_over"] and max(after["maximum_original_sole_path_delta_UU"].values()) < .05
                      and maximum_bind_drift < 1e-4 and neutral_points_max < 1e-4 and contacts["passed_original_draft_thresholds"]
                      and max(abs(delta) for delta in lateral.values()) < .05 and min(phases.values()) >= 1.0)
    print("REIMPORT", json.dumps({"peak": after["peak_UU"], "foot_paths": after["maximum_original_sole_path_delta_UU"],
                                    "bind_delta": maximum_bind_drift, "neutral_delta": neutral_points_max,
                                    "lateral": lateral, "contacts": contacts}), flush=True)
(out / "motion-readback.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
if not report["pass"]:
    raise RuntimeError("No draft candidate met all checks; see motion-readback.json")
print("PASS", report["pass"], flush=True)
