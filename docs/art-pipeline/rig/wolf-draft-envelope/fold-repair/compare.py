import argparse
import json
from pathlib import Path
import sys

import numpy as np


parser = argparse.ArgumentParser(
    description='Read Wolf intersections for all variants using a fixed comparison region.'
)
parser.add_argument('--repo', type=Path, required=True)
parser.add_argument('--source', type=Path, required=True)
parser.add_argument('--out', type=Path, required=True)
parser.add_argument('--reference', type=Path, required=True)
parser.add_argument('--only', default='')
parser.add_argument('--report', default='weight-comparison.json')
args = parser.parse_args(sys.argv[sys.argv.index('--') + 1 :])
sys.dont_write_bytecode = True
sys.path.insert(
    0,
    str(
        args.repo.resolve() / 'docs/art-pipeline/rig/wolf-draft-envelope/weight-repair'
    ),
)
from apply_and_verify import digest
from check_local_intersections import read_pose_intersections

output = args.out.resolve()
frames = [1, 9, 14, 17.5, 22, 37, 41, 41.75, 42, 43, 48, 52, 54, 60]
trials = sorted(output.glob('r*-i*/choice.npz'))
ids = np.unique(np.concatenate([np.load(path)['ids'] for path in trials]))
triangles, edited, original_collisions = read_pose_intersections(
    args.source.resolve(), ids, frames
)
_, _, reference_collisions = read_pose_intersections(
    args.reference.resolve(), ids, frames, triangles
)


def summarise(crossings):
    data = []
    for frame in frames:
        first, second = original_collisions[frame], crossings[frame]
        data.append(
            {
                'frame': frame,
                'source': len(first),
                'withWeights': len(second),
                'addedPairs': len(second - first),
                'removedPairs': len(first - second),
            }
        )
    return {
        'posePairCount': sum(row['withWeights'] for row in data),
        'addedPosePairs': sum(row['addedPairs'] for row in data),
        'maxPairsAtPose': max(row['withWeights'] for row in data),
        'maxAddedAtPose': max(row['addedPairs'] for row in data),
        'poses': data,
    }


reference = summarise(reference_collisions)
print('COMMITTED', reference['posePairCount'], reference['addedPosePairs'], flush=True)
results = {}
for choice_path in trials:
    if args.only and args.only not in choice_path.parent.name:
        continue
    fixture = json.loads(choice_path.with_name('choice.json').read_bytes())
    candidate = choice_path.with_name('AM_Wolf_DraftMotionProbe_smoothed.fbx')
    _, check, hits = read_pose_intersections(candidate, ids, frames, triangles)
    assert np.array_equal(check, edited)
    stats = summarise(hits)
    results[choice_path.parent.name] = fixture | stats | {'sha256': digest(candidate)}
    print(
        f"{choice_path.parent.name} crossings={stats['posePairCount']} added={stats['addedPosePairs']} peak={stats['maxPairsAtPose']}",
        flush=True,
    )

report = {
    'sourceSha256': digest(args.source),
    'referenceSha256': digest(args.reference),
    'scope': 'Fixed union of modified regions for all candidates. The BVH counts non-adjacent triangle pairs at the same poses, repeating persistent pairs when needed.',
    'comparisonVertexCount': len(ids),
    'comparisonTriangleCount': len(edited),
    'frames': frames,
    'source': summarise(original_collisions),
    'reference': reference,
    'variants': results,
}
(output / args.report).write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
