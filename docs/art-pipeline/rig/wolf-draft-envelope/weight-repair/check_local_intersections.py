import argparse
import json
from pathlib import Path
import sys

import bpy
from mathutils.bvhtree import BVHTree
import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
from apply_and_verify import coords, digest, load


def nearby_crossings(skin, triangles, edited_triangles, edge_bound):
    edited_positions = skin[triangles[edited_triangles]].reshape(-1,3)
    minimum = edited_positions.min(axis=0) - edge_bound
    maximum = edited_positions.max(axis=0) + edge_bound
    nearby_vertices = np.all((skin >= minimum) & (skin <= maximum), axis=1)
    nearby_triangles = np.flatnonzero(nearby_vertices[triangles].any(axis=1))
    vertex_ids, local_triangles = np.unique(triangles[nearby_triangles], return_inverse=True)
    local_triangles = local_triangles.reshape(-1,3)
    local_edited = np.searchsorted(nearby_triangles, edited_triangles)
    assert np.array_equal(nearby_triangles[local_edited], edited_triangles)
    pts = skin[vertex_ids].tolist()
    edited_tree = BVHTree.FromPolygons(pts, local_triangles[local_edited].tolist(), all_triangles=True)
    nearby_tree = BVHTree.FromPolygons(pts, local_triangles.tolist(), all_triangles=True)
    pairs = set()
    for a, b in edited_tree.overlap(nearby_tree):
        left, right = edited_triangles[a], nearby_triangles[b]
        if left != right and not np.isin(triangles[left], triangles[right]).any():
            pairs.add(tuple(sorted((int(left), int(right)))))
    return pairs


def read_pose_intersections(clip, changed, frames, reference=None, *, body_name='WolfBody', base_name='WolfBase'):
    scene, _, body, _ = load(clip, body_name, base_name)
    body.data.calc_loop_triangles()
    triangles = np.empty((len(body.data.loop_triangles), 3), dtype=np.int32)
    body.data.loop_triangles.foreach_get('vertices', triangles.ravel())
    if reference is not None:
        assert np.array_equal(triangles, reference)
    edited = np.flatnonzero(np.isin(triangles, changed).any(axis=1))
    result = {}
    for key in frames:
        frame = int(key)
        scene.frame_set(frame, subframe=key - frame)
        posed = coords(body, bpy.context.evaluated_depsgraph_get())
        min_extent = max(np.abs(posed[triangles[:, i]]-posed[triangles[:, (i+1)%3]]).max() for i in range(3))
        result[key] = nearby_crossings(posed, triangles, edited, min_extent)
    return triangles, edited, result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Compare triangle crossings at the repaired seams in selected poses.')
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    out = args.out.resolve()
    edited = out / 'AM_Wolf_DraftMotionProbe_smoothed.fbx'
    ids = np.load(out / 'choice.npz')['ids']
    frames = [1, 9, 14, 17.5, 22, 37, 41, 41.75, 42, 43, 48, 52, 54, 60]
    topology, changed, before = read_pose_intersections(args.source.resolve(), ids, frames)
    _, new_changed, after = read_pose_intersections(edited, ids, frames, topology)
    assert np.array_equal(changed, new_changed)
    records = [{'frame': frame, 'original': len(before[frame]), 'candidate': len(after[frame]),
                'added': list(sorted(after[frame] - before[frame])), 'removed': len(before[frame] - after[frame])}
               for frame in frames]
    report = {'candidateSha256': digest(edited), 'sourceSha256': digest(args.source),
              'trianglesWithEditedWeights':len(changed),
              'scope': 'Blender BVH cross-check at the repaired weights, excluding pairs sharing a vertex.',
              'samples':records}
    (out / 'local-intersections.json').write_text(json.dumps(report, indent=2)+'\n', encoding='utf-8')
    added = [row for row in records if row['added']]
    print('New non-adjacent triangle overlaps:', [(row['frame'],len(row['added'])) for row in added])
    if added:
        raise RuntimeError('Candidate introduced new local overlaps; inspect before promoting.')
