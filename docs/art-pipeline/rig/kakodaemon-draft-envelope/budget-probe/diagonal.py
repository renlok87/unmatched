"""Flip the diagnosed internal diagonal while preserving the figure vertices and skin."""

import argparse
import json
from pathlib import Path
from shutil import copyfile
import sys

import bmesh
import bpy
import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import patch
from build import ENVELOPE, PRESET, coordinates, digest, module
from verify import topology

EDGE = (21396, 21398)
REPLACEMENT = (21397, 21399)


def diagonal(body):
    graph = bmesh.new()
    try:
        graph.from_mesh(body.data)
        graph.verts.ensure_lookup_table()
        graph.verts.index_update()
        edge = graph.edges.get(tuple(graph.verts[v] for v in EDGE))
        assert edge is not None and edge.is_manifold
        assert all(len(face.verts) == 3 for face in edge.link_faces)
        changed = bmesh.ops.rotate_edges(graph, edges=[edge], use_ccw=False)["edges"]
        assert len(changed) == 1
        assert tuple(sorted(v.index for v in changed[0].verts)) == REPLACEMENT
        graph.to_mesh(body.data)
    finally:
        graph.free()
    body.data.update()


def weights(body):
    return [
        tuple(sorted((w.group, w.weight) for w in vertex.groups))
        for vertex in body.data.vertices
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--initial", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    repo, initial, out = (
        path.resolve() for path in (args.repo, args.initial, args.out)
    )
    assert bpy.app.background and not out.is_relative_to(repo)
    out.mkdir(parents=True, exist_ok=False)
    record = json.loads((initial / "build-readback.json").read_bytes())
    assert record["repair"]["method"] == "both"
    for name, expected in record["files"].items():
        assert digest(initial / name) == expected
    sys.path.insert(0, str(repo / "tools/tripo-pipeline/blender"))
    from candidate_build import core

    exporter = module(
        repo / ENVELOPE / "export-draft-motion.py", "budget_motion_export"
    )
    conversion = module(repo / exporter.FRAME_CONVERT, "budget_frame_convert")
    normalize = module(repo / exporter.EXPORTER, "budget_normalizer")
    preset = core.load_preset(repo / PRESET)
    scene, arm, body = exporter.imported(initial / patch.CLIP, True)
    rest, skin = coordinates(body), weights(body)
    before = topology(body)[0]
    diagonal(body)
    after = topology(body)[0]
    changed = set(map(tuple, np.sort(before, axis=1))) ^ set(
        map(tuple, np.sort(after, axis=1))
    )
    assert len(changed) == 4 and len(before) == len(after)
    assert np.array_equal(coordinates(body), rest) and weights(body) == skin
    copyfile(initial / patch.BASE, out / patch.BASE)
    patch.export_iteration(
        scene, arm, body, exporter, conversion, normalize, core, preset, out
    )
    scene, arm, body = exporter.imported(out / patch.CLIP, True)
    delta = float(np.linalg.norm(coordinates(body) - rest, axis=1).max() * 100)
    assert delta < 0.001
    record["files"] = {name: digest(out / name) for name in record["files"]}
    record["bind_readback_max_delta_uu"] = delta
    record["diagonal"] = {
        "edge": EDGE,
        "replacement": REPLACEMENT,
        "affected_triangles": [tuple(map(int, face)) for face in sorted(changed)],
        "coordinates_and_weights_equal_before_export": True,
    }
    (out / "build-readback.json").write_text(
        json.dumps(record, indent=2) + "\n", encoding="utf-8"
    )
    print("Verified diagonal", record["diagonal"], record["files"], flush=True)


if __name__ == "__main__":
    main()
