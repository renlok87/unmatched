import argparse
from collections import Counter
from hashlib import file_digest
import json
from pathlib import Path
import sys

import bpy
import numpy as np


parser = argparse.ArgumentParser(description='Locate stretched edges and snapshot the draft armature.')
parser.add_argument('--source', type=Path, required=True)
parser.add_argument('--out', type=Path, required=True)
args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
root, source = args.out.resolve(), args.source.resolve()
root.mkdir(parents=True, exist_ok=True)
body_names = {
    '50c83bf83d39e660ce57039eb0709d52c643ce902ae9354eed59e3b6734a4adf': 'WolfBody',
    '9700dafeb3c0c010d6997a1aacfe91d176e35a8fbe2aea453244faa1c4412d28': 'JackalopeBody',
}
with source.open('rb') as stream:
    body_name = body_names[file_digest(stream, 'sha256').hexdigest()]

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(source), use_anim=True, anim_offset=0.0)
scene = bpy.context.scene
body = scene.objects[body_name]
arm = next(obj for obj in scene.objects if obj.type == 'ARMATURE')
first, last = map(lambda item: int(round(item)), arm.animation_data.action.frame_range)
assert last - first == 59
count = len(body.data.vertices)
edges = np.empty((len(body.data.edges), 2), np.int32)
body.data.edges.foreach_get('vertices', edges.ravel())
scene.frame_set(first)
world_mat = np.array(body.matrix_world)


def points(obj):
    xyz = np.empty((len(obj.data.vertices), 3), dtype=np.float32)
    obj.data.vertices.foreach_get('co', xyz.ravel())
    return xyz @ world_mat[:3, :3].T + world_mat[:3, 3]


def posed():
    return points(body.evaluated_get(bpy.context.evaluated_depsgraph_get()))


def lengths(coords):
    return np.linalg.norm(coords[edges[:, 0]] - coords[edges[:, 1]], axis=1)


bind = points(body)
rest = posed()
rest_lengths = lengths(rest)
height = np.ptp(rest[:, 2])
weight_names = [group.name for group in body.vertex_groups]
weights = np.zeros((count, len(weight_names)), np.float32)
for v in body.data.vertices:
    for group in v.groups:
        weights[v.index, group.group] = group.weight

flagged_at = {}
growth_max = np.zeros(len(edges))
ratio_max = np.zeros(len(edges))
deforms = []
for f in range(first, last + 1):
    scene.frame_set(f)
    lengths_frame = lengths(posed())
    growth = (lengths_frame - rest_lengths) / height
    ratio = lengths_frame / np.maximum(rest_lengths, 1e-12)
    flagged = np.flatnonzero((ratio > 3) & (growth > .01))
    if flagged.size:
        flagged_at[f] = flagged
    np.maximum(growth_max, growth, out=growth_max)
    np.maximum(ratio_max, ratio, out=ratio_max)
    deforms.append([np.array(arm.matrix_world @ bone.matrix @ bone.bone.matrix_local.inverted() @ arm.matrix_world.inverted())
                    for bone in (arm.pose.bones[name] for name in weight_names)])

unique = np.unique(np.concatenate(list(flagged_at.values())))
vertices = np.unique(edges[unique].ravel())
min_bound = bind[vertices].min(axis=0)
max_bound = bind[vertices].max(axis=0)
paw_names = [name for name in weight_names if 'paw' in name]
paws = [weight_names.index(name) for name in paw_names]
warn_clusters = Counter()
for pair in edges[unique]:
    a, b = (weight_names[index] for index in np.argmax(weights[pair], axis=1))
    warn_clusters['|'.join(sorted((a, b)))] += 1
summary = {'vertexCount': count, 'edgeCount': len(edges), 'height': float(height),
           'weightNames': weight_names, 'frames': [first, last], 'firstWarningFrame': min(flagged_at),
           'peakCount': max(map(len, flagged_at.values())), 'flaggedEdges': len(unique),
           'flaggedVertices': len(vertices), 'maxGrowth': float(growth_max[unique].max()),
           'boundsMeters': [min_bound.tolist(), max_bound.tolist()], 'dominantPairs': dict(warn_clusters),
           'maxPawWeightOfFlagged': float(weights[vertices][:, paws].max()),
           'largestEdges': [{'edge': int(edge), 'vertices': edges[edge].tolist(), 'midpoint': bind[edges[edge]].mean(axis=0).tolist(),
                             'growth': float(growth_max[edge]), 'restCm': float(rest_lengths[edge] * 100),
                             'weights': [{name: round(float(w), 4) for name,w in zip(weight_names, weights[v]) if w > 0} for v in edges[edge]]}
                            for edge in unique[np.argsort(growth_max[unique])[-10:][::-1]]]}
(root / 'scan.json').write_text(json.dumps(summary, indent=2) + '\n', encoding='utf-8')
np.savez(root / 'scan.npz', edges=edges, bind=bind, weights=weights, names=weight_names, warning_edges=unique,
         deforms=np.array(deforms), warned_frames=np.array(sorted(flagged_at)), first=first, height=height, rest=rest, grow=growth_max)
print(json.dumps({k: v for k, v in summary.items() if k != 'largestEdges'}, separators=(',', ':')))
