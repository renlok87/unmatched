import argparse
from hashlib import file_digest
import json
from pathlib import Path
import sys

import bpy
import numpy as np


SOURCES = {
    '50c83bf83d39e660ce57039eb0709d52c643ce902ae9354eed59e3b6734a4adf': (
        'WolfBody', 'WolfBase', 'AM_Wolf_DraftMotionProbe_smoothed.fbx', 134, 278,
    ),
    '9700dafeb3c0c010d6997a1aacfe91d176e35a8fbe2aea453244faa1c4412d28': (
        'JackalopeBody', 'JackalopeBase', 'AM_TheJackalope_DraftMotionProbe_refined.fbx', 80, 97,
    ),
}
REUSE = Path('docs/art-pipeline/rig/jackalope-draft-envelope/stock-contact')


def digest(path):
    with path.open('rb') as stream:
        return file_digest(stream, 'sha256').hexdigest()


def load(path, body_name='WolfBody', base_name='WolfBase'):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(path), use_anim=True, anim_offset=0.0)
    scene = bpy.context.scene
    arm, = (obj for obj in scene.objects if obj.type == 'ARMATURE')
    assert len(arm.pose.bones) == 18
    assert tuple(arm.animation_data.action.frame_range) == (1, 60)
    scene.frame_set(1)
    return scene, arm, scene.objects[body_name], scene.objects[base_name]


def coords(obj, graph=None):
    if graph is not None:
        obj = obj.evaluated_get(graph)
    xyz = np.empty((len(obj.data.vertices), 3), dtype=np.float32)
    obj.data.vertices.foreach_get('co', xyz.ravel())
    mat = np.asarray(obj.matrix_world, dtype=np.float64)
    return xyz @ mat[:3, :3].T + mat[:3, 3]


def influences(body, names):
    mapping = {body.vertex_groups[name].index: i for i, name in enumerate(names)}
    result = np.zeros((len(body.data.vertices), len(names)), dtype=np.float32)
    for vert in body.data.vertices:
        for group in vert.groups:
            if group.group in mapping:
                result[vert.index, mapping[group.group]] = group.weight
    return result


def motion(scene, arm, body, base, tracked, edges, *, subframes):
    first_frame = 1
    scene.frame_set(first_frame)
    origin = np.asarray(arm.matrix_world @ arm.pose.bones['root'].head)
    pedestal_at_rest = coords(base, bpy.context.evaluated_depsgraph_get())
    at_rest = coords(body, bpy.context.evaluated_depsgraph_get())
    lengths_at_rest = np.linalg.norm(at_rest[edges[:, 0]] - at_rest[edges[:, 1]], axis=1)
    body_height = np.ptp(at_rest[:, 2])
    tracks, bones, peak_warn, flagged = [], [], 0, set()
    radius = base_drift = growth_peak = displacement_root = 0.0
    for sampled in range(59 * subframes + 1):
        frame, sub = divmod(sampled, subframes)
        scene.frame_set(frame + first_frame, subframe=sub / subframes)
        graph = bpy.context.evaluated_depsgraph_get()
        skin, pedestal = coords(body, graph), coords(base, graph)
        lengths = np.linalg.norm(skin[edges[:, 0]] - skin[edges[:, 1]], axis=1)
        growth = (lengths - lengths_at_rest) / body_height
        ratio = lengths / np.maximum(lengths_at_rest, 1e-12)
        warn = np.flatnonzero((ratio > 3) & (growth > .01))
        assert not np.any((ratio > 5) & (growth > .02))
        flagged.update(warn.tolist())
        peak_warn = max(peak_warn, len(warn))
        growth_peak = max(growth_peak, float(growth.max()))
        radius = max(radius, float(np.linalg.norm(skin[:, :2] - origin[:2], axis=1).max()) * 100,
                     float(np.linalg.norm(pedestal[:, :2] - origin[:2], axis=1).max()) * 100)
        base_drift = max(base_drift, float(np.linalg.norm(pedestal-pedestal_at_rest, axis=1).max()) * 100)
        root_position = np.asarray(arm.matrix_world @ arm.pose.bones['root'].head)
        displacement_root = max(displacement_root, float(np.linalg.norm(root_position - origin)) * 100)
        if sub == 0:
            tracks.append(skin[tracked])
            bones.append([np.asarray(arm.matrix_world @ bone.head) for bone in arm.pose.bones])
    return ({'samples': 59 * subframes + 1, 'maxRadiusUU': radius, 'maxRootMotionUU': displacement_root,
             'maxBaseDriftUU': base_drift, 'peakWarnEdges': peak_warn, 'uniqueWarnEdges': len(flagged),
             'maxEdgeGrowthOfHeight': growth_peak}, np.array(tracks), np.array(bones), at_rest, pedestal_at_rest)


def main():
    parser = argparse.ArgumentParser(description='Apply a local skin weight repair and verify the FBX after reimport.')
    parser.add_argument('--repo', type=Path, required=True)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(args.repo.resolve() / REUSE))
    from skin_cluster_patch import rewrite

    source, folder = args.source.resolve(), args.out.resolve()
    body_name, base_name, output_name, peak_warn, unique_warn = SOURCES[digest(source)]
    choice = np.load(folder / 'choice.npz')
    names = choice['names'].tolist()
    changed = choice['ids']
    weights = choice['weights']
    scene, arm, body, base = load(source, body_name, base_name)
    initial = influences(body, names)
    paws = [i for i, name in enumerate(names) if 'paw' in name]
    assert not initial[changed][:, paws].any() and not weights[:, paws].any()
    assert np.max(np.count_nonzero(weights, axis=1)) <= 4
    assert np.abs(weights.sum(axis=1) - 1).max() < 2e-7
    columns = np.flatnonzero(np.any(np.abs(initial[changed]-weights) > 1e-7, axis=0))
    edges = np.empty((len(body.data.edges), 2), dtype=np.int32)
    body.data.edges.foreach_get('vertices', edges.ravel())
    bind_body, bind_base = coords(body), coords(base)
    foot_points = np.flatnonzero(np.any(initial[:, paws] > 0, axis=1))
    tracked = np.hstack((foot_points, changed))
    before, tracks, bones, neutral, pedestal = motion(scene, arm, body, base, tracked, edges, subframes=1)
    assert before['peakWarnEdges'] == peak_warn and before['uniqueWarnEdges'] == unique_warn

    out = folder / output_name
    assert not out.exists()
    modified_arrays = rewrite(source, out, changed, [names[i] for i in columns], initial[:, columns], weights[:, columns], geo_name=body_name.encode('ascii'))
    scene, arm, body, base = load(out, body_name, base_name)
    read_back = influences(body, names)
    read_back_edges = np.empty_like(edges)
    body.data.edges.foreach_get('vertices', read_back_edges.ravel())
    assert np.array_equal(bind_body, coords(body)) and np.array_equal(bind_base, coords(base))
    assert np.array_equal(edges, read_back_edges)
    fixed = np.ones(len(initial), dtype=bool)
    fixed[changed] = False
    assert np.array_equal(initial[fixed], read_back[fixed])
    assert np.abs(read_back[changed] - weights).max() <= 1e-7
    assert np.array_equal(initial[:, paws], read_back[:, paws])
    assert np.count_nonzero(read_back, axis=1).max() <= 4
    assert np.abs(read_back.sum(axis=1) - 1).max() <= 2e-7
    after, new_tracks, new_bones, new_neutral, new_pedestal = motion(scene, arm, body, base, tracked, edges, subframes=4)
    assert after['maxRadiusUU'] <= 33.6 and after['peakWarnEdges'] == 0
    assert np.array_equal(new_tracks[:, :len(foot_points)], tracks[:, :len(foot_points)])
    assert np.array_equal(new_bones, bones) and np.array_equal(new_pedestal, pedestal)
    assert max(before['maxBaseDriftUU'], after['maxBaseDriftUU']) < .0001
    neutral_diff = float(np.linalg.norm(new_neutral - neutral, axis=1).max()) * 100
    assert neutral_diff < .0001
    changed_motion = float(np.linalg.norm(new_tracks[:, len(foot_points):] - tracks[:, len(foot_points):], axis=2).max())*100
    record = {'source': source.name, 'sourceSha256': digest(source), 'candidate': out.name, 'candidateSha256': digest(out),
              'sourceVertexCount': len(initial), 'changedVertexCount': len(changed),
              'changedBoneClusters': [names[i] for i in columns], 'modifiedFbxWeightArrays': modified_arrays,
              'unmodifiedPawVerticesComparedAtEveryKey': len(foot_points), 'boneHeadSamplesExact': 60*18,
              'restBindAndMeshEdgesExact': True, 'restDeformedMaxDeltaUU': neutral_diff,
              'localMaxAnimatedDisplacementDueToRepairUU': changed_motion, 'maxInfluencesAfterReimport': int(np.count_nonzero(read_back, axis=1).max()),
              'weightsMaxNormalisationError': float(np.abs(read_back.sum(axis=1) - 1).max()),
              'before': before, 'after': after}
    (folder/'weight-repair-readback.json').write_text(json.dumps(record, indent=2)+'\n', encoding='utf-8')
    print(json.dumps({k:v for k,v in record.items() if k != 'modifiedFbxWeightArrays'}, separators=(',', ':')))


if __name__ == '__main__':
    main()
