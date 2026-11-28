import argparse
from hashlib import file_digest
from pathlib import Path
import sys

import numpy as np


parser = argparse.ArgumentParser(
    description='Prepare the candidate Wolf FBX weight fields for comparison.'
)
parser.add_argument('--repo', type=Path, required=True)
parser.add_argument('--source', type=Path, required=True)
parser.add_argument('--scan', type=Path, required=True)
parser.add_argument('--out', type=Path, required=True)
args = parser.parse_args()
helper = (
    args.repo.resolve() / 'docs/art-pipeline/rig/jackalope-draft-envelope/stock-contact'
)
sys.path.insert(0, str(helper))
from skin_cluster_patch import rewrite

source = args.source.resolve()
with source.open('rb') as stream:
    assert (
        file_digest(stream, 'sha256').hexdigest()
        == '50c83bf83d39e660ce57039eb0709d52c643ce902ae9354eed59e3b6734a4adf'
    )
scan = np.load(args.scan)
initial = scan['weights']
names = scan['names']
paws = [i for i, name in enumerate(names) if 'paw' in name]
for trial in sorted(args.out.glob('r*-i*/choice.npz')):
    choice = np.load(trial)
    assert np.array_equal(choice['names'], names)
    ids = choice['ids']
    weights = choice['weights']
    assert not initial[ids][:, paws].any() and not weights[:, paws].any()
    assert np.count_nonzero(weights, axis=1).max() <= 4
    columns = np.flatnonzero(np.any(np.abs(initial[ids] - weights) > 1e-7, axis=0))
    dest = trial.with_name('AM_Wolf_DraftMotionProbe_smoothed.fbx')
    if dest.exists():
        continue
    rewrite(
        source,
        dest,
        names=[names[i] for i in columns],
        changed=ids,
        original=initial[:, columns],
        replacement=weights[:, columns],
        geo_name=b'WolfBody',
    )
    print(trial.parent.name, dest.stat().st_size, flush=True)
