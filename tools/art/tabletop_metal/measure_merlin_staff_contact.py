"""Verify planted staff control on Merlin's repaired cast using a historical stress motion."""

import argparse
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import merlin_sleeve_probe as sleeve
from rig_probe_common import digest

RIGHT_ARM = ('arm_upper.R', 'arm_lower.R', 'hand.R')
CONTROLLED = (*RIGHT_ARM, 'weapon.R')
SUBSTEPS = 8
LIMIT_UU = 33.60
CONTACT_TOLERANCE_UU = .0001
NEUTRAL_TOLERANCE_UU = .001


def world_pose(rig, name):
    return rig.matrix_world @ rig.pose.bones[name].matrix


def turn_world(rig, name, orientation):
    current = world_pose(rig, name)
    desired = Matrix.LocRotScale(current.translation, orientation.to_quaternion(), current.to_scale())
    rig.pose.bones[name].matrix = rig.matrix_world.inverted() @ desired
    bpy.context.view_layer.update()


def plant_staff(rig, rest, arm_chain):
    shoulder = world_pose(rig, RIGHT_ARM[0]).translation
    target = rest[RIGHT_ARM[2]].translation
    upper, lower, _, reached = arm_chain.solve(shoulder, target, arm_chain.pole0)
    if not reached:
        raise RuntimeError('Right wrist contact is out of reach')
    turn_world(rig, RIGHT_ARM[0], upper @ rest[RIGHT_ARM[0]].to_quaternion().to_matrix())
    turn_world(rig, RIGHT_ARM[1], lower @ rest[RIGHT_ARM[1]].to_quaternion().to_matrix())
    turn_world(rig, RIGHT_ARM[2], rest[RIGHT_ARM[2]].to_quaternion().to_matrix())
    turn_world(rig, 'weapon.R', rest['weapon.R'].to_quaternion().to_matrix())
    wrist = world_pose(rig, RIGHT_ARM[2]).translation
    return (wrist - target).length * 100


def pedestal(path):
    scene = bpy.data.scenes.new('Merlin pedestal')
    sleeve.cast.core.import_fbx_into(scene, path)
    base, = (obj for obj in scene.objects if obj.type == 'MESH')
    base.data.calc_loop_triangles()
    points = sleeve.coordinates(base)
    triangles = [tuple(face.vertices) for face in base.data.loop_triangles]
    surface = BVHTree.FromPolygons(points.tolist(), triangles, all_triangles=True)
    return points, triangles, surface


def depth_below_base(points, surface, base_top, base_radius):
    radial = np.linalg.norm(points[:, :2], axis=1)
    candidates = points[(points[:, 2] < base_top) & (radial < base_radius)]
    below = 0.
    for x, y, z in candidates:
        hit, _, _, _ = surface.ray_cast(Vector((x, y, base_top + 1)), Vector((0, 0, -1)))
        if hit is not None:
            below = max(below, hit.z - float(z))
    return below


def contact_report(poses, original, rest, masks, scale, base):
    base_points, _, surface = base
    base_top = float(base_points[:, 2].max())
    base_radius = float(np.linalg.norm(base_points[:, :2], axis=1).max())
    body_radius = float(np.linalg.norm(poses[:, :2], axis=1).max()) * scale
    staff_points = poses[masks['staff']]
    x, y, z = staff_points[np.argmin(staff_points[:, 2])]
    hit, _, _, _ = surface.ray_cast(Vector((x, y, base_top + 1)), Vector((0, 0, -1)))
    return {
        'bodyRadiusOnBoardUU': body_radius,
        'combinedRadiusOnBoardUU': max(body_radius, base_radius * scale),
        'staffTipDriftUU': float(np.linalg.norm(poses[masks['tip']] - rest[masks['tip']], axis=1).max()),
        'allRigidStaffDriftUU': float(np.linalg.norm(poses[masks['staff']] - rest[masks['staff']], axis=1).max()),
        'lowestStaffZUU': float(z),
        'staffTipSurfaceGapUU': float(z) - hit.z if hit is not None else None,
        'maxBasePenetrationUU': depth_below_base(poses, surface, base_top, base_radius),
        'leftFootChangeUU': float(np.linalg.norm(poses[masks['leftFoot']] - original[masks['leftFoot']], axis=1).max()),
        'rightFootChangeUU': float(np.linalg.norm(poses[masks['rightFoot']] - original[masks['rightFoot']], axis=1).max()),
    }


def probe(model, action, count, start, scale, base, chain_type):
    scene, rig, (mesh,) = model
    before, after, samples = [], [], []
    with sleeve.cast.core.scene_context(scene):
        rest = {b.name: rig.matrix_world @ b.matrix_local for b in rig.data.bones}
        rest_frames = {name: (mat.to_quaternion().to_matrix(), mat.translation) for name, mat in rest.items()}
        arm_chain = chain_type(rest_frames, *RIGHT_ARM, default_pole=(-1., 0., 0.))
        anchor_points = sleeve.coordinates(mesh)
        weights = sleeve.weight_readback(mesh)
        masks = {label: np.array([i for i, row in enumerate(weights) if row.get(bone, 0.) > .99999])
                 for label, bone in (('staff', 'weapon.R'), ('leftFoot', 'foot.L'), ('rightFoot', 'foot.R'))}
        staff = masks['staff']
        assert all(len(indices) for indices in masks.values())
        masks['tip'] = staff[anchor_points[staff, 2] <= anchor_points[staff, 2].min() + .02]
        mesh_data = sleeve.mesh_data(rig, mesh)
        data = rig.animation_data_create()
        data.action, data.action_slot = action.action, action.action_slot
        quiet = [name for name in rest if name not in CONTROLLED]
        dep = bpy.context.evaluated_depsgraph_get()
        for i in range(count):
            frame = start + i / SUBSTEPS
            scene.frame_set(math.floor(frame), subframe=frame % 1)
            original = sleeve.coordinates(mesh.evaluated_get(dep))
            conserved = [np.array(world_pose(rig, name)) for name in quiet]
            wrist_error = plant_staff(rig, rest, arm_chain)
            pose = sleeve.coordinates(mesh.evaluated_get(dep))
            assert max(float(np.abs(np.array(world_pose(rig, name)) - matrix).max())
                       for name, matrix in zip(quiet, conserved, strict=True)) < 1.e-7
            before.append(original)
            after.append(pose)
            samples.append({
                'timeSeconds': i / (24 * SUBSTEPS),
                'original': contact_report(original, original, anchor_points, masks, scale, base),
                'planted': contact_report(pose, original, anchor_points, masks, scale, base),
                'wristTargetErrorUU': wrist_error,
            })

    edges = mesh_data['edges']
    rest_lengths = np.linalg.norm(anchor_points[edges[:, 0]] - anchor_points[edges[:, 1]], axis=1)
    return {
        'masks': {key: len(indices) for key, indices in masks.items()},
        'originalEdges': sleeve.edge_metrics(np.stack(before), edges, rest_lengths),
        'plantedEdges': sleeve.edge_metrics(np.stack(after), edges, rest_lengths),
        'firstLastPoseMaxDeltaUU': float(np.linalg.norm(after[0] - after[-1], axis=1).max()),
        'neutralPoseMaxDeltaUU': float(np.linalg.norm(after[0] - anchor_points, axis=1).max()),
    }, samples, before, after


def main():
    if not bpy.app.background:
        raise RuntimeError('Run this profile with Blender --background')
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--repo', type=Path, default=Path.cwd())
    cli.add_argument('--out', type=Path, required=True)
    cli.add_argument('--poses', type=Path, help='optional scratch arrays for before/after visualization')
    opts = cli.parse_args(sys.argv[sys.argv.index('--') + 1:])
    assert not opts.out.exists()
    sys.path.insert(0, str(opts.repo / 'tools/tripo-pipeline/anim'))
    from clip_author import Chain

    revision = opts.repo / sleeve.ASSET
    weights = sleeve.read_json(revision / 'sleeve-weights/report.json')
    rig_path = revision / 'sleeve-weights' / weights['candidate']['file']
    geometry = sleeve.read_json(revision / 'skin-probe.json')
    legacy = geometry['clips']['LungeAttack']
    clip_path = opts.repo / legacy['source']
    cast = opts.repo / sleeve.ASSET.parent / '20261127-cast-preview/export'
    contract = sleeve.read_json(cast / 'blender-build.json')['ue_import_contract']
    assert digest(rig_path) == weights['candidate']['sha256']
    assert digest(clip_path) == legacy['sha256']
    base_path = cast / 'SM_Merlin_TabletopMetal_Base.fbx'
    assert digest(base_path) == contract['base']['sha256']

    bpy.ops.wm.read_factory_settings(use_empty=True)
    base = pedestal(base_path)
    model = sleeve.import_fbx(rig_path)
    _, motion, _ = sleeve.import_fbx(clip_path)
    action = motion.animation_data
    start, end = action.action.frame_range
    count = round((end-start) * SUBSTEPS) + 1
    assert count == 113
    audit, rows, before, after = probe(model, action, count, start, geometry['engineScale'], base, Chain)
    max_radius = lambda r: r['planted']['combinedRadiusOnBoardUU']
    max_original_radius = lambda r: r['original']['combinedRadiusOnBoardUU']
    worst_before = max(rows, key=max_original_radius)
    worst_after = max(rows, key=max_radius)
    max_penetration_before = max(r['original']['maxBasePenetrationUU'] for r in rows)
    max_penetration_after = max(r['planted']['maxBasePenetrationUU'] for r in rows)
    tip_drift = max(r['planted']['staffTipDriftUU'] for r in rows)
    rigid_staff_drift = max(r['planted']['allRigidStaffDriftUU'] for r in rows)
    feet_change = max(max(r['planted']['leftFootChangeUU'], r['planted']['rightFootChangeUU']) for r in rows)
    wrist_error = max(r['wristTargetErrorUU'] for r in rows)

    assert max_original_radius(worst_before) > LIMIT_UU and max_radius(worst_after) < LIMIT_UU
    assert max_penetration_before > .60 and max_penetration_after <= CONTACT_TOLERANCE_UU
    assert max(tip_drift, rigid_staff_drift, feet_change, wrist_error) <= CONTACT_TOLERANCE_UU
    assert audit['firstLastPoseMaxDeltaUU'] <= CONTACT_TOLERANCE_UU
    assert audit['neutralPoseMaxDeltaUU'] <= NEUTRAL_TOLERANCE_UU
    assert audit['plantedEdges']['maxSevereEdgesInPose'] == 0
    gaps = [r['planted']['staffTipSurfaceGapUU'] for r in rows]
    assert all(gap is not None and 0 <= gap <= NEUTRAL_TOLERANCE_UU for gap in gaps)

    if opts.poses:
        peak_index = rows.index(worst_after)
        model[2][0].data.calc_loop_triangles()
        triangles = [tuple(tri.vertices) for tri in model[2][0].data.loop_triangles]
        np.savez_compressed(opts.poses, baseline=before[peak_index], candidate=after[peak_index], triangles=triangles,
                            base_points=base[0], base_triangles=base[1], time=worst_after['timeSeconds'])
    evidence = {
        'schema': 1,
        'status': 'pass',
        'scope': 'pose constraint on a historical sample; no game clip or Gemini vote',
        'compatibleDirection': 'Merlin-CastR2-LungeAttack-A',
        'sourceBody': {'file': rig_path.relative_to(opts.repo).as_posix(), 'sha256': digest(rig_path)},
        'sourceBase': {'file': base_path.relative_to(opts.repo).as_posix(), 'sha256': digest(base_path)},
        'stressMotion': {'file': legacy['source'], 'sha256': legacy['sha256']},
        'samples': count,
        'samplesPerSecond': 24 * SUBSTEPS,
        'control': {'bones': CONTROLLED, 'pole': 'rest', 'wristTarget': 'rest world position and orientation',
                    'weaponTarget': 'rest world orientation', 'scale': 'keep per bone'},
        'displayScale': geometry['engineScale'],
        'scalePolicy': 'board radii use display scale; penetration, contact and pose errors use raw mesh UU',
        'boardRadiusLimitUU': LIMIT_UU,
        'maxBeforeRadiusUU': max_original_radius(worst_before),
        'maxWithContactRadiusUU': max_radius(worst_after),
        'maxBeforePenetrationUU': max_penetration_before,
        'maxWithContactPenetrationUU': max_penetration_after,
        'maxWristTargetErrorUU': wrist_error,
        'maxStaffTipDriftUU': tip_drift,
        'staffTipGapRangeUU': [min(gaps), max(gaps)],
        'maxRigidStaffDriftUU': rigid_staff_drift,
        'maxFootDifferenceFromStressMotionUU': feet_change,
        'peakBefore': worst_before,
        'peakWithContact': worst_after,
        **audit,
    }
    opts.out.write_text(json.dumps(evidence, indent=2) + '\n', encoding='utf-8')
    print(f'{count} poses passed: radius {max_original_radius(worst_before):.5f} → {max_radius(worst_after):.5f} UU')


if __name__ == '__main__':
    main()
