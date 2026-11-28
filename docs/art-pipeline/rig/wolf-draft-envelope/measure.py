"""Offline envelope readback of the preserved Wolf 1b animation."""
import json
import math
from pathlib import Path
import sys

sys.dont_write_bytecode = True
import bpy
import numpy as np


repo, source_repo, out = [Path(p).resolve() for p in sys.argv[sys.argv.index("--") + 1:]]
rig_dir = Path("art/pipeline-candidates/ASSET-WOLF-001/20261128-draft-rig-probe")
receipt = json.loads((repo / rig_dir / "rig-probe.json").read_bytes())
archive = json.loads((repo / "docs/art-pipeline/rig/tabletop-creature-export-probe-2026-11-28/readback.json").read_bytes())
norm = next(row for row in archive["cases"] if row["character"] == "Wolf")
sys.path.insert(0, str(repo / rig_dir))
import probe_actual_wolf as wolf

shared = wolf.module("wolf_shared_contact", repo / wolf.REUSE)
motion = wolf.module("wolf_shared_motion", repo / wolf.PROXY)
fbx = source_repo / rig_dir / receipt["fbx"]["file"]
glb = source_repo / receipt["source"]["path"]
assert shared.digest(fbx) == receipt["fbx"]["sha256"] == norm["source"]["sha256"]
assert shared.digest(glb) == receipt["source"]["sha256"] == wolf.SOURCE_SHA
assert shared.digest(repo / wolf.REUSE) == receipt["framework"]["sha256"]
assert shared.digest(repo / wolf.PROXY) == receipt["upstream_motion"]["sha256"]

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(fbx), use_anim=True, anim_offset=0.0)
scene = bpy.context.scene
arm, = [obj for obj in scene.objects if obj.type == "ARMATURE"]
body, = [obj for obj in scene.objects if obj.type == "MESH" and obj.name.startswith("WolfBody")]
base, = [obj for obj in scene.objects if obj.type == "MESH" and obj.name.startswith("WolfBase")]
assert len([obj for obj in scene.objects if obj.type == "MESH"]) == 2
assert all(obj.parent == arm and any(mod.type == "ARMATURE" and mod.object == arm for mod in obj.modifiers) for obj in (body, base))
assert {bone.name: bone.parent.name if bone.parent else None for bone in arm.data.bones} == receipt["skin"]["parents"]
action = arm.animation_data.action
assert tuple(action.frame_range) == (1., 60.)
shared.CUT, shared.SCALE = wolf.CUT, wolf.SCALE
shared.CENTERS = {key: tuple(np.asarray(value) + wolf.OFFSET[:2]) for key, value in wolf.SOLES.items()}
scene.frame_set(1)
patch = {key: np.asarray(ids) for key, ids in shared.select_contacts(body, motion).items()}
patch_counts = {key: len(ids) for key, ids in patch.items()}
assert patch_counts == receipt["reimport"]["contact_patch_vertex_counts"]
scale = norm["sourceCoordinateToCentimetres"]
limit = archive["footprintRadiusUU"]


def points(obj, evaluated=False):
    if evaluated:
        obj = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    values = np.empty(len(obj.data.vertices) * 3, dtype=np.float32)
    obj.data.vertices.foreach_get("co", values)
    matrix = np.asarray(obj.matrix_world)
    return values.reshape(-1, 3) @ matrix[:3, :3].T + matrix[:3, 3]


def extent(vertices):
    offset = vertices[:, :2] - origin[:2]
    squared = np.einsum("ij,ij->i", offset, offset)
    vertex = int(squared.argmax())
    return (float(squared[vertex] ** 0.5), vertex)


origin = np.asarray(arm.matrix_world @ arm.data.bones["root"].head_local)
bind_body, bind_base = points(body), points(base)
assert len(bind_body) == receipt["skin"]["body_vertices"]
assert len(bind_base) == receipt["skin"]["base_vertices"]
assert abs(max(extent(bind_body)[0], extent(bind_base)[0]) - norm["sourceRadius"]) < 1e-5
assert abs((origin[2] - min(bind_body[:, 2].min(), bind_base[:, 2].min())) * scale - norm["rootLoweredUU"]) < 1e-5

reference_body, reference_base = points(body, True), points(base, True)
reference_feet = {key: reference_body[ids] for key, ids in patch.items()}
reference_root = (arm.matrix_world @ arm.pose.bones["root"].matrix).copy()
samples = []
for quarter in range(4, 241):
    frame = quarter / 4
    scene.frame_set(quarter // 4, subframe=(quarter % 4) / 4)
    body_now, base_now = points(body, True), points(base, True)
    body_radius, body_id = extent(body_now)
    base_radius, base_id = extent(base_now)
    root_now = arm.matrix_world @ arm.pose.bones["root"].matrix
    feet = {}
    for key, ids in patch.items():
        sole = body_now[ids]
        delta = sole - reference_feet[key]
        feet[key] = {
            "expected_stable": key.startswith("hind") or frame <= 30,
            "max_displacement_raw": float(np.linalg.norm(delta, axis=1).max()),
            "max_abs_z_from_cut_raw": float(abs(sole[:, 2]).max()),
            "centroid_delta_z_raw": float(delta[:, 2].mean()),
        }
    samples.append({
        "time": frame,
        "keyed": quarter % 4 == 0,
        "body_radius_uu": body_radius * scale,
        "base_radius_uu": base_radius * scale,
        "over_radius_limit": max(body_radius, base_radius) * scale > limit,
        "outermost_mesh": "body" if body_radius >= base_radius else "base",
        "outermost_vertex": body_id if body_radius >= base_radius else base_id,
        "outermost_position_raw": (body_now[body_id] if body_radius >= base_radius else base_now[base_id]).tolist(),
        "root_translation_raw": (root_now.translation - reference_root.translation).length,
        "root_rotation_deg": math.degrees(root_now.to_quaternion().rotation_difference(reference_root.to_quaternion()).angle),
        "base_drift_raw": float(np.linalg.norm(base_now - reference_base, axis=1).max()),
        "body_z_relative_to_cut_min_raw": float(body_now[:, 2].min()),
        "feet": feet,
    })


def size(sample):
    return max(sample["body_radius_uu"], sample["base_radius_uu"])


peak = max(samples, key=size)
keyed_peak = max((sample for sample in samples if sample["keyed"]), key=size)
moving = {key: max((sample["feet"][key]["centroid_delta_z_raw"] * scale, sample["time"])
                   for sample in samples) for key in patch}
feet = {key: {
    "max_stable_vertex_displacement_uu": max(sample["feet"][key]["max_displacement_raw"] for sample in samples
                                             if sample["feet"][key]["expected_stable"]) * scale,
    "max_stable_abs_z_from_cut_uu": max(sample["feet"][key]["max_abs_z_from_cut_raw"] for sample in samples
                                        if sample["feet"][key]["expected_stable"]) * scale,
    "max_centroid_lift_uu_and_frame": moving[key],
} for key in patch}
max_root_shift = max(s["root_translation_raw"] for s in samples)
max_root_rot = max(s["root_rotation_deg"] for s in samples)
max_base_drift = max(s["base_drift_raw"] for s in samples)
min_z = min(s["body_z_relative_to_cut_min_raw"] for s in samples)
report = {
    "asset_id": receipt["asset_id"],
    "blender": bpy.app.version_string,
    "source_fbx": fbx.relative_to(source_repo).as_posix(),
    "source_fbx_sha256": receipt["fbx"]["sha256"],
    "source_derived_glb": glb.relative_to(source_repo).as_posix(),
    "source_derived_glb_sha256": receipt["source"]["sha256"],
    "action": {"name": action.name, "frames": list(action.frame_range)},
    "vertices": {"body": len(bind_body), "base": len(bind_base)},
    "sole_patch_vertices": patch_counts,
    "sample_step_frames": 0.25,
    "sample_count": len(samples),
    "center_xy_raw": origin[:2].tolist(),
    "fixed_archive_scale": scale,
    "radius_limit_uu": limit,
    "neutral_radius_uu": size(samples[0]),
    "maximum_radius_uu": size(peak),
    "maximum_radius_frame": peak["time"],
    "maximum_keyed_radius_uu": size(keyed_peak),
    "maximum_keyed_radius_frame": keyed_peak["time"],
    "times_over_limit": [sample["time"] for sample in samples if sample["over_radius_limit"]],
    "normalization_needed_for_measured_envelope": (limit - 0.001) / size(peak) * scale,
    "root_max_translation_uu": max_root_shift * scale,
    "root_max_rotation_deg": max_root_rot,
    "base_max_drift_uu": max_base_drift * scale,
    "min_body_z_relative_to_cut_uu": min_z * scale,
    "return_to_rest_max_foot_error_uu": max(float(np.linalg.norm(body_now[ids] - reference_feet[key], axis=1).max())
                                            for key, ids in patch.items()) * scale,
    "feet": feet,
    "checks": {
        "fits_radius_cap": size(peak) <= limit,
        "fixed_root_and_base_at_draft_thresholds": max_root_shift <= 0.005 and max_base_drift <= 0.005 and max_root_rot <= 0.05,
        "stable_sole_patches_at_draft_thresholds": all(max(v["max_stable_vertex_displacement_uu"], v["max_stable_abs_z_from_cut_uu"]) <= 0.35 * scale
                                                      for v in feet.values()),
        "no_body_penetration_beyond_draft_tolerance": min_z >= -0.35,
    },
    "limitations": [
        "Motion uses the exact previously published draft FBX, derived from the corrected but decimated GLB, artificially split at the pedestal contact plane.",
        "Geometric checks use vertex proximity to the draft cut plane and authored support schedule. No face-level self-intersection or Unreal/actor motion.",
    ],
    "peak_details": peak,
    "samples": samples,
}
(out / "envelope.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
print(json.dumps({key: report[key] for key in ("maximum_radius_uu", "maximum_radius_frame", "maximum_keyed_radius_uu",
                                              "maximum_keyed_radius_frame", "root_max_translation_uu", "root_max_rotation_deg",
                                              "base_max_drift_uu", "min_body_z_relative_to_cut_uu", "feet", "checks")}), flush=True)
