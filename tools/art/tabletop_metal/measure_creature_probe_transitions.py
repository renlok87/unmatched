"""Measure the interpolated rig tests on the final tabletop FBXs in Blender."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree
import numpy as np

CELL_RADIUS_LIMIT = 33.60
RADIUS_EPSILON = 0.0001
CONTACT_LIMIT = 0.001
ADDITIONAL_DECK_DEPTH_LIMIT = 0.001
SAMPLES_PER_TRANSITION = 17
PLAN = Path("docs/art-pipeline/animation-refs/tabletop-metal/jackalope-kakodaemon-h2/video-plan.json")
KAKODAEMON_POSES = Path("art/pipeline-candidates/ASSET-KAKODAEMON-001/20261128-draft-rig-probe/rig-probe.json")
QUADRUPED_CONTACTS = ("fore_paw.L", "fore_paw.R", "hind_paw.L", "hind_paw.R")


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def positions(obj):
    evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = evaluated.to_mesh()
    try:
        coords = np.empty((len(mesh.vertices), 3), np.float32)
        mesh.vertices.foreach_get("co", coords.ravel())
        transform = np.asarray(evaluated.matrix_world, np.float64)
        return (coords @ transform[:3, :3].T + transform[:3, 3]) * 100.0
    finally:
        evaluated.to_mesh_clear()


def track_local_quaternions(rig, rotations):
    result = {}
    for key, world_axis, degrees in rotations:
        bone = rig.pose.bones[key]
        local_axes = (rig.matrix_world @ bone.bone.matrix_local).to_3x3().inverted()
        delta = Quaternion((local_axes @ Vector(world_axis)).normalized(), math.radians(degrees))
        result[key] = result.get(key, Quaternion()) @ delta
    return result


def transitions(repo, key, rig):
    if key == "Kakodaemon":
        stored = json.loads((repo / KAKODAEMON_POSES).read_bytes())["pose_rotations"]
        specifications = {label: track_local_quaternions(rig, items) for label, items in stored.items()}
        roles = ("rest", "open-right", "rest", "open-left", "rest", "lean", "low-hold", "return-rest")
        for start, end in zip(roles, roles[1:]):
            yield start, end, specifications[start], specifications[end], ("root",)
        return

    for limb in ("fore_upper", "hind_upper"):
        for side in ("L", "R"):
            control = f"{limb}.{side}"
            target = f"{limb.split('_')[0]}_paw.{side}"
            held = tuple(name for name in QUADRUPED_CONTACTS if name != target)
            for degrees in (6, -6):
                pose = {control: Matrix.Rotation(math.radians(degrees), 4, "Z").to_quaternion()}
                label = f"{control} {degrees:+}° Z"
                yield "rest", label, {}, pose, held
                yield label, "rest", pose, {}, held
    tail = {"tail": Matrix.Rotation(math.radians(6), 4, "Z").to_quaternion()}
    yield "rest", "tail", {}, tail, QUADRUPED_CONTACTS
    yield "tail", "rest", tail, {}, QUADRUPED_CONTACTS


def clearance(points, deck_top, surface):
    plane_clearance = float(points[:, 2].min()) - deck_top
    if plane_clearance >= 0:
        return plane_clearance
    minimum = 0.0
    for x, y, z in points[points[:, 2] < deck_top]:
        deck_point, _, _, _ = surface.ray_cast(Vector((x, y, deck_top + 1)), Vector((0, 0, -1)))
        if deck_point is not None:
            minimum = min(minimum, float(z) - deck_point.z)
    return minimum


def measure(repo, fig, geometry):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    key = fig["key"]
    scale = fig["figure"]["scale"]
    files = fig["figure"]["offlineGeometry"]
    for name in ("body", "base"):
        require(sha(repo / files[name]["path"]) == files[name]["sha256"], f"Source changed: {key} {name}")
    mesh, rig = geometry.import_geometry(repo / files["body"]["path"])
    base, _ = geometry.import_geometry(repo / files["base"]["path"])
    require(rig is not None and scale == 1.6, f"Unexpected rig or displayed scale for {key}")
    for bone in rig.pose.bones:
        bone.rotation_mode = "QUATERNION"
        bone.rotation_quaternion = Quaternion()
    bpy.context.view_layer.update()
    rest, pedestal = positions(mesh), positions(base)
    base_radius = float(np.linalg.norm(pedestal[:, :2], axis=1).max()) * scale
    deck = float(pedestal[:, 2].max())
    surface = BVHTree.FromPolygons(pedestal.tolist(), [list(face.vertices) for face in base.data.polygons])
    rest_clearance = clearance(rest, deck, surface) * scale
    minimum_rest_z = float(rest[:, 2].min())
    weights = geometry.weight_readback(mesh)
    roles = ("root",) if key == "Kakodaemon" else QUADRUPED_CONTACTS
    supports = {role: [i for i, w in enumerate(weights)
                       if rest[i, 2] < minimum_rest_z + .3 and w.get(role, 0) > .95] for role in roles}
    require(all(supports.values()), f"Missing authored contact vertex groups for {key}")
    samples = []
    for start, end, left, right, held in transitions(repo, key, rig):
        controls = left.keys() | right.keys()
        require("root" not in controls, "Root must stay fixed")
        for name in controls:
            require(name in rig.pose.bones, f"Missing approved control: {key} {name}")
        peak_radius = 0
        peak_contact = {role: 0.0 for role in held}
        minimum_deck_clearance = math.inf
        max_end_motion = 0
        for i in range(SAMPLES_PER_TRANSITION):
            factor = i / (SAMPLES_PER_TRANSITION - 1)
            for bone in rig.pose.bones:
                bone.rotation_quaternion = left.get(bone.name, Quaternion()).slerp(
                    right.get(bone.name, Quaternion()), factor)
            bpy.context.view_layer.update()
            posed = positions(mesh)
            require(posed.shape == rest.shape and np.isfinite(posed).all(), f"Unexpected evaluated skin: {key}")
            body_radius = float(np.linalg.norm(posed[:, :2], axis=1).max()) * scale
            if body_radius > peak_radius:
                peak_radius, peak_fraction = body_radius, factor
            minimum_deck_clearance = min(minimum_deck_clearance, clearance(posed, deck, surface) * scale)
            offsets = np.linalg.norm(posed - rest, axis=1) * scale
            for role, indices in supports.items():
                if role in held:
                    peak_contact[role] = max(peak_contact[role], float(offsets[indices].max()))
                elif i in {0, SAMPLES_PER_TRANSITION - 1}:
                    max_end_motion = max(max_end_motion, float(offsets[indices].max()))
        samples.append({"start": start, "end": end, "samples": SAMPLES_PER_TRANSITION,
                        "maximumBodyRadiusUU": peak_radius, "peakFraction": peak_fraction,
                        "worstHeldContactDriftUU": peak_contact, "activeContactEndMotionUU": max_end_motion,
                        "minimumDeckClearanceUU": minimum_deck_clearance,
                        "additionalDeckPenetrationUU": max(0.0, rest_clearance - minimum_deck_clearance)})
    total = sum(sample["samples"] for sample in samples)
    max_radius = max(base_radius, *(sample["maximumBodyRadiusUU"] for sample in samples))
    max_drift = max(max(sample["worstHeldContactDriftUU"].values()) for sample in samples)
    worst_clearance = min(sample["minimumDeckClearanceUU"] for sample in samples)
    return {"key": key, "body": files["body"], "base": files["base"], "scale": scale,
            "bodyVertices": len(rest), "baseVertices": len(pedestal), "contactVertices": {role:len(v) for role,v in supports.items()},
            "sampleCount": total, "baseRadiusUU": base_radius, "maximumRadiusUU": max_radius,
            "maximumHeldContactDriftUU": max_drift, "restDeckClearanceUU": rest_clearance,
            "minimumDeckClearanceUU": worst_clearance, "transitions": samples,
            "gates": {"envelope": max_radius <= CELL_RADIUS_LIMIT + RADIUS_EPSILON,
                      "heldContacts": max_drift <= CONTACT_LIMIT,
                      "noAdditionalDeckPenetration": worst_clearance >= rest_clearance - ADDITIONAL_DECK_DEPTH_LIMIT}}


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--repo", type=Path, required=True)
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args(sys.argv[sys.argv.index("--")+1:])
    sys.path.insert(0, str(args.repo / "tools/art/tabletop_metal"))
    import rig_probe_common as geometry
    plan = json.loads((args.repo / PLAN).read_bytes())
    figures = plan["figures"]
    require(len(figures) == 2 and {fig["key"] for fig in figures} == {"Kakodaemon", "TheJackalope"},
            "The video plan did not contain exactly the two approved creatures")
    reports = [measure(args.repo, fig, geometry) for fig in figures]
    result = "pass" if all(all(r["gates"].values()) for r in reports) else "review"
    report = {"schema": 1, "result": result, "scope": "Diagnostic skin motions on final seam-repaired assets",
              "boardCellRadiusLimitUU": CELL_RADIUS_LIMIT, "radiusToleranceUU": RADIUS_EPSILON,
              "heldContactDriftLimitUU": CONTACT_LIMIT, "additionalDeckDepthLimitUU": ADDITIONAL_DECK_DEPTH_LIMIT,
              "blenderVersion": bpy.app.version_string, "kakodaemonPoseReference": KAKODAEMON_POSES.as_posix(),
              "figures": reports}
    args.out.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    for r in reports:
        print(f'{r["key"]}: {r["sampleCount"]} samples, radius {r["maximumRadiusUU"]:.6f}, '
              f'contact drift {r["maximumHeldContactDriftUU"]:.8f}, deck {r["minimumDeckClearanceUU"]:.6f}, {r["gates"]}')


if __name__ == "__main__":
    main()
