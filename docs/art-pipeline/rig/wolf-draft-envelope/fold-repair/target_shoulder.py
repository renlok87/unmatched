import argparse
import json
from pathlib import Path

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra


parser = argparse.ArgumentParser(
    description='Blend the measured Wolf shoulder fold into a stable foreleg weight field.'
)
parser.add_argument('--scan', type=Path, required=True)
parser.add_argument('--out', type=Path, required=True)
args = parser.parse_args()
data = np.load(args.scan)
seeds = np.load(args.out / 'mesh-map.npz')['right_shoulder']
assert len(seeds) > 0
edges = data['edges']
bind = data['bind']
initial = data['weights']
names = data['names'].tolist()
fixed = np.any(
    initial[:, [i for i, name in enumerate(names) if 'paw' in name]] > 0, axis=1
)
left, right = edges.T
distances = np.linalg.norm(bind[left] - bind[right], axis=1)
neighbours = coo_matrix(
    (np.tile(np.maximum(distances, 1e-7), 2), (np.r_[left, right], np.r_[right, left])),
    shape=(len(bind), len(bind)),
).tocsr()
geodesic = dijkstra(
    neighbours, directed=True, indices=seeds, min_only=True, limit=0.025
)
target = np.zeros(len(names), dtype=np.float32)
target[names.index('fore_upper.R')] = 0.92
target[names.index('chest')] = 0.08

for parent in ('r16-i12', 'r32-i32', 'r53-i32'):
    seed_choice = np.load(args.out / parent / 'choice.npz')
    base = initial.copy()
    base[seed_choice['ids']] = seed_choice['weights']
    for radius, strength in ((0.012, 0.48), (0.020, 0.68), (0.024, 0.90)):
        active = np.flatnonzero((geodesic < radius) & ~fixed)
        width = radius * 0.8
        t = np.clip((geodesic[active] - radius * 0.2) / width, 0, 1)
        blend = (strength * (1 - t) ** 2 * (1 + 2 * t)).astype(np.float32)[:, None]
        values = base[active] * (1 - blend) + target * blend
        # Bring the fifth influence to zero continuously and renormalize the remaining four.
        discarded = np.argsort(values, axis=1)[:, :-4]
        threshold = np.take_along_axis(values, discarded[:, -1:], axis=1)
        values = np.maximum(values - threshold, 0)
        values[values < 0.00002] = 0
        values /= values.sum(axis=1)[:, None]
        trial = base.copy()
        trial[active] = values
        ids = np.flatnonzero(np.abs(trial - initial).max(axis=1) > 1e-6)
        name = f'{parent}-shoulder{round(radius*1000)}-a{round(strength*100)}'
        folder = args.out / name
        folder.mkdir(exist_ok=False)
        np.savez(
            folder / 'choice.npz', ids=ids, weights=trial[ids], names=np.asarray(names)
        )
        result = {
            'parent': parent,
            'radiusCm': radius * 100,
            'strength': strength,
            'seedCount': len(seeds),
            'modifiedShoulderVertices': len(active),
            'changed': len(ids),
        }
        (folder / 'choice.json').write_text(
            json.dumps(result, indent=2) + '\n', encoding='utf-8'
        )
        print(name, repr(result), flush=True)
