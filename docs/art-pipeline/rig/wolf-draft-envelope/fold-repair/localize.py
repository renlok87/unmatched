import argparse
from collections import Counter
import json
from pathlib import Path
import sys

import bpy
import numpy as np


parser = argparse.ArgumentParser(
    description='Locate residual Wolf folds and measure how far triangles straddle each other.'
)
parser.add_argument('--repo', type=Path, required=True)
parser.add_argument('--source', type=Path, required=True)
parser.add_argument('--candidate', type=Path, required=True)
parser.add_argument('--choice', type=Path, required=True)
parser.add_argument('--out', type=Path, required=True)
parser.add_argument('--mesh-map', type=Path)
args = parser.parse_args(sys.argv[sys.argv.index('--') + 1 :])
sys.dont_write_bytecode = True
sys.path.insert(
    0,
    str(
        args.repo.resolve() / 'docs/art-pipeline/rig/wolf-draft-envelope/weight-repair'
    ),
)
from apply_and_verify import coords, digest, influences, load
from check_local_intersections import read_pose_intersections


frames = [1, 9, 14, 17.5, 22, 37, 41, 41.75, 42, 43, 48, 52, 54, 60]
changed = np.load(args.choice)['ids']
triangles, _, before = read_pose_intersections(args.source.resolve(), changed, frames)
_, _, after = read_pose_intersections(
    args.candidate.resolve(), changed, frames, triangles
)
scene, _, body, _ = load(args.candidate.resolve())
rest = coords(body)
groups = [group.name for group in body.vertex_groups]
weights = influences(body, groups)


def straddles(first, second):
    axis = np.cross(second[1] - second[0], second[2] - second[0])
    norm = np.linalg.norm(axis)
    if norm < 1e-12:
        return 0.0
    distance = (first - second[0]) @ axis / norm
    return max(0.0, min(float(distance.max()), -float(distance.min())))


def direction(group):
    if group.startswith('fore_'):
        return f'fore.{group[-1]}'
    if group.startswith('hind_'):
        return f'hind.{group[-1]}'
    return group


stats = []
for at in frames:
    scene.frame_set(int(at), subframe=at - int(at))
    posed = coords(body, bpy.context.evaluated_depsgraph_get())
    for pair in sorted(after[at]):
        left, right = triangles[list(pair)]
        mesh_left, mesh_right = posed[left], posed[right]
        plane_depth = min(
            straddles(mesh_left, mesh_right), straddles(mesh_right, mesh_left)
        )
        weight_l, weight_r = weights[left].mean(axis=0), weights[right].mean(axis=0)
        bones = [groups[int(column.argmax())] for column in [weight_l, weight_r]]
        stats.append(
            {
                'frame': at,
                'pair': pair,
                'new': pair not in before[at],
                'restCenterCm': (rest[np.r_[left, right]].mean(axis=0) * 100).tolist(),
                'regions': sorted(map(direction, bones)),
                'dominantBones': bones,
                'minimumPlaneStraddleUU': plane_depth * 100,
            }
        )


def summarise(rows):
    if not rows:
        return {'count': 0, 'regions': {}}
    values = np.asarray([row['minimumPlaneStraddleUU'] for row in rows])
    centres = np.asarray([row['restCenterCm'] for row in rows])
    regions = Counter('/'.join(row['regions']) for row in rows)
    return {
        'count': len(rows),
        'regions': dict(regions.most_common()),
        'boundsCm': [centres.min(axis=0).tolist(), centres.max(axis=0).tolist()],
        'p50StraddleUU': float(np.median(values)),
        'p90StraddleUU': float(np.quantile(values, 0.90)),
        'maxStraddleUU': float(values.max()),
    }


fresh = [row for row in stats if row['new']]
if args.mesh_map:
    shoulder = np.asarray(
        [row['pair'] for row in fresh if row['regions'] == ['fore.R', 'fore.R']],
        dtype=np.int32,
    )
    shoulder_vertices = (
        np.unique(triangles[shoulder.ravel()])
        if shoulder.size
        else np.empty(0, np.int32)
    )
    np.savez(args.mesh_map, right_shoulder=shoulder_vertices, triangles=triangles)
report = {
    'sourceSha256': digest(args.source),
    'candidateSha256': digest(args.candidate),
    'definition': 'Triangle overlap uses Blender BVH. Plane straddle is the smaller of the signed-distance depths across the two triangle planes; it is a local diagnostic, not a manifold penetration estimate.',
    'all': summarise(stats),
    'new': summarise(fresh),
    'existing': summarise([row for row in stats if not row['new']]),
    'worstNew': sorted(
        fresh, key=lambda row: row['minimumPlaneStraddleUU'], reverse=True
    )[:20],
}
args.out.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
print(
    json.dumps({name: report[name] for name in ('all', 'new')}, separators=(',', ':'))
)
