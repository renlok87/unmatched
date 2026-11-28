"""Prepare stock contacts for the reduced figure and separate pedestal."""

import argparse
from copy import deepcopy
import json
from pathlib import Path
import sys

import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify import ENVELOPE, coordinates, load, pose, sha

CLIP_NAME = "DraftAnchoredGesture"


def write(path, data):
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    repo, out = (path.resolve() for path in (args.repo, args.out))
    build = json.loads((out / "build-readback.json").read_bytes())
    clip = out / "AM_Kakodaemon_BudgetProbe.fbx"
    pedestal = out / "SM_Kakodaemon_BudgetProbe_Base.fbx"
    assert all(sha(path) == build["files"][path.name] for path in (clip, pedestal))
    scene, arm, body = load(clip, True)
    start, end = map(int, arm.animation_data.action.frame_range)
    pose(scene, start)
    z = coordinates(body)[:, 2]
    root = body.vertex_groups["root"].index
    root_vertices = np.array(
        [
            any(
                influence.group == root and influence.weight == 1
                for influence in vertex.groups
            )
            for vertex in body.data.vertices
        ]
    )
    ceiling = build["anchor_ceiling_uu"] / 100
    band = float((ceiling - z[root_vertices].min()) / np.ptp(z))
    select = root_vertices & (z <= ceiling)
    assert int(select.sum()) == build["anchor_vertices"]
    stock = json.loads(
        (repo / ENVELOPE / "stock-contact/clip-contact-spec.json").read_bytes()
    )
    stock["target"] = {
        "base_fbx": pedestal.as_posix(),
        "sk_fbx": clip.as_posix(),
        "sha256": sha(clip),
    }
    stock["meshes"]["body"] = body.name
    spec = stock["clips"][CLIP_NAME]
    assert spec["frames"] == end - start
    spec["contact"]["supports"]["root"]["floor_band_of_height"] = band
    write(out / "spec-authored.json", stock)
    negative = deepcopy(stock)
    negative["clips"][CLIP_NAME]["contact"]["supports"]["hand.R"] = {
        "pin_frames": [[10, 10]],
        "minimum_weight": 0.95,
    }
    write(out / "spec-overpinned.json", negative)
    write(
        out / "contact-prep.json",
        {
            "body_sha256": sha(clip),
            "base_sha256": sha(pedestal),
            "support_vertices": int(select.sum()),
            "floor_band_of_height": band,
            "duration_frames": end - start,
        },
    )


if __name__ == "__main__":
    main()
