"""Compare local intersections before and after the second Jackalope weight repair."""

import argparse
import json
from pathlib import Path
import sys

import numpy as np

sys.dont_write_bytecode = True
weight_tools = Path(__file__).resolve().parents[2] / "wolf-draft-envelope/weight-repair"
sys.path.insert(0, str(weight_tools))
from apply_and_verify import digest
from check_local_intersections import read_pose_intersections

FRAMES = (1, 8, 9, 11, 14, 14.5, 15, 16, 19, 22, 34, 38, 41, 43, 46, 49, 52, 60)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :])

    folder = args.out.resolve()
    verified = json.loads((folder / "weight-repair-readback.json").read_bytes())
    before = args.source.resolve()
    after = folder / verified["candidate"]
    assert digest(before) == verified["sourceSha256"]
    assert digest(after) == verified["candidateSha256"]
    with np.load(folder / "choice.npz") as choice:
        changed = choice["ids"]
        edited = choice["region_ids"] if "region_ids" in choice else changed
    assert np.isin(changed, edited).all()
    names = {"body_name": "JackalopeBody", "base_name": "JackalopeBase"}
    topology, active, original = read_pose_intersections(
        before, edited, FRAMES, **names
    )
    _, active_after, repaired = read_pose_intersections(
        after, edited, FRAMES, topology, **names
    )
    assert np.array_equal(active_after, active)
    samples = [
        {
            "frame": f,
            "before": len(original[f]),
            "after": len(repaired[f]),
            "added": len(repaired[f] - original[f]),
            "removed": len(original[f] - repaired[f]),
        }
        for f in FRAMES
    ]
    result = {
        "schema": "unmatched.jackalope-draft-local-intersections/1",
        "source_sha256": verified["sourceSha256"],
        "candidate_sha256": verified["candidateSha256"],
        "region_triangle_count": len(active),
        "scope": "Blender BVH triangle intersections where one triangle touches a vertex in the comparison region, excluding pairs that share a vertex. Persistent pairs are counted in each sampled pose.",
        "counts": {
            name: sum(row[name] for row in samples)
            for name in ("before", "after", "added", "removed")
        },
        "samples": samples,
    }
    (folder / "local-intersections.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    print(result["counts"], flush=True)


if __name__ == "__main__":
    main()
