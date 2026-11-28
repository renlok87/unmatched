import argparse
from pathlib import Path
import json

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra


parser = argparse.ArgumentParser(description='Compare local weight-smoothing candidates against the measured draft.')
parser.add_argument('--scan', type=Path, default=Path(__file__).with_name('scan.npz'))
parser.add_argument('--out', type=Path, default=Path(__file__).parent)
parser.add_argument('--soft-cut', type=float, default=0.)
parser.add_argument('--export-passing-trials', action='store_true')
parser.add_argument('--radii-cm', type=float, nargs='+', default=(1.6, 2.4, 3.2, 4.1, 5.3))
parser.add_argument('--iterations', type=int, nargs='+', default=(12, 32))
parser.add_argument('--lock-paw-influences', action='store_true')
args = parser.parse_args()
if not all(0 < radius <= 5.3 for radius in args.radii_cm) or not all(n > 0 for n in args.iterations):
    parser.error('Specify radii in (0, 5.3] cm and positive iteration counts.')
root = args.out.resolve()
root.mkdir(parents=True, exist_ok=True)
src = np.load(args.scan)
edges, xyz, before = (src[key].astype(dtype) for key, dtype in [('edges', np.int32), ('bind', np.float32), ('weights', np.float32)])
names = src['names']
height = float(src['height'])
warned = src['warning_edges']
seeds = np.unique(edges[warned].ravel())
left, right = edges.T
distance = np.linalg.norm(xyz[left] - xyz[right], axis=1)
graph = coo_matrix((np.tile(np.maximum(distance, 1e-5), 2),
                    (np.r_[left, right], np.r_[right, left])), shape=(len(xyz), len(xyz))).tocsr()
closest = dijkstra(graph, directed=True, indices=seeds, min_only=True, limit=.054)
paws = [i for i, name in enumerate(names) if 'paw' in name]
variable = (closest < .054) & ~np.any(before[:, paws] > 0, axis=1)
ids = np.flatnonzero(variable)
adj_edges = np.flatnonzero(variable[left] | variable[right])
support = np.unique(edges[adj_edges].ravel())
loc_left, loc_right = np.searchsorted(support, edges[adj_edges]).T
local_ids = np.searchsorted(support, ids)
local_distance = distance[adj_edges]
neighbors = coo_matrix((np.tile(1 / np.maximum(local_distance, .001), 2),
                       (np.r_[loc_left, loc_right], np.r_[loc_right, loc_left])),
                      shape=(len(support), len(support))).tocsr()[local_ids]
original = before[support].copy()
totals = np.asarray(neighbors.sum(axis=1)).ravel()
assert np.all(totals > 0)

# In the imported FBX the Blender armature modifier interpolates bone transforms linearly.
# Compare the model with the measured baseline before trying any reweighting.
local_vertices = xyz[support]
homogeneous = np.column_stack((local_vertices, np.ones(len(support), dtype=np.float32)))
transforms = src['deforms'][:, :, :3, :].astype(np.float32)
samples = np.einsum('fboc,vc->fvbo', transforms, homogeneous, optimize=True)
rest = src['rest'][support]
neutral_distance = np.linalg.norm(rest[loc_left] - rest[loc_right], axis=1)
reference = np.maximum(neutral_distance, 1e-12)


def evaluate(weights):
    coords = np.einsum('fvbo,vb->fvo', samples, weights, optimize=True)
    lengths = np.linalg.norm(coords[:, loc_left] - coords[:, loc_right], axis=2)
    growth = (lengths - neutral_distance) / height
    ratios = lengths / reference
    warned_mask = (ratios > 3) & (growth > .01)
    bad = (ratios > 5) & (growth > .02)
    return {'frames': int(warned_mask.any(axis=1).sum()), 'unique': int(warned_mask.any(axis=0).sum()),
            'peak': int(warned_mask.sum(axis=1).max()), 'fail': int(bad.sum()), 'maxGrowth': float(growth.max()),
            'neutralDifferenceUU': float(np.linalg.norm(coords[0] - rest, axis=1).max() * 100)}, warned_mask


base, base_mask = evaluate(original)
assert set(adj_edges[base_mask.any(axis=0)]) == set(warned), base
print('BASE', base, 'mutable', len(ids), 'adjacent', len(adj_edges), flush=True)
results = []
lowest = None
for radius_cm in args.radii_cm:
    radius = radius_cm / 100
    for iterations in args.iterations:
        t = np.minimum(closest[ids] / radius, 1)
        feather = ((1-t)**2*(1+2*t)).astype(np.float32)[:, None]
        candidate = original.copy()
        for _ in range(iterations):
            avg = (neighbors @ candidate) / totals[:,None]
            candidate[local_ids] = avg*feather + original[local_ids]*(1-feather)
        if args.lock_paw_influences:
            candidate[local_ids[:, None], paws] = 0
        for influences in (4,):
            smooth = candidate.copy()
            small = np.argsort(smooth[local_ids],axis=1)[:, :-influences]
            if args.soft_cut:
                threshold = np.take_along_axis(smooth[local_ids], small[:, -1:], axis=1)
                smooth[local_ids] = np.maximum(smooth[local_ids] - args.soft_cut * threshold, 0)
            smooth[local_ids[:, None], small] = 0
            np.minimum(smooth, 1, out=smooth)
            smooth[smooth<.00002] = 0
            smooth[local_ids] /= smooth[local_ids].sum(axis=1)[:, None]
            changed = np.abs(smooth[local_ids]-original[local_ids]).max(axis=1) > 1e-6
            after, _ = evaluate(smooth)
            trial = {'radiusCm':radius*100,'iterations':iterations,'influences':influences,'softCut':args.soft_cut,'changed':int(changed.sum()),**after}
            print(trial, flush=True)
            results.append(trial)
            if args.export_passing_trials and not after['peak'] and not after['fail']:
                label = f'r{int(round(radius * 1000)):02}-i{iterations:02}'
                location = root / label
                location.mkdir(exist_ok=True)
                np.savez(location / 'choice.npz', ids=ids[changed], weights=smooth[local_ids[changed]], names=names)
                (location / 'choice.json').write_text(json.dumps(trial, indent=2) + '\n', encoding='utf-8')
            score=(after['fail'],after['peak'],after['unique'],after['frames'],int(changed.sum()))
            if lowest is None or score < lowest:
                lowest=score
                np.savez(root/'choice.npz', ids=ids[changed], weights=smooth[local_ids[changed]], names=names)
                (root/'choice.json').write_text(json.dumps(trial, indent=2)+'\n',encoding='utf-8')

(root/'trials.json').write_text(json.dumps({'base':base,'trials':results},indent=2)+'\n',encoding='utf-8')
