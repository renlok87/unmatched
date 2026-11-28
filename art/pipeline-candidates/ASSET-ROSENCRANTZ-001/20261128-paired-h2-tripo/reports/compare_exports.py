
"""Compare the two GLB exports of the paired H2 job after UV indexing."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np


def ordered_triangles(points, faces):
    triangles = np.rint(points[faces] / 1e-7).astype(np.int64)
    order = np.lexsort((triangles[:, :, 2], triangles[:, :, 1], triangles[:, :, 0]), axis=1)
    first = order[:, 0, None]
    cyclic = (first + np.arange(3)) % 3
    rows = np.take_along_axis(triangles, cyclic[:, :, None], axis=1).reshape(len(faces), 9)
    return rows[np.lexsort(rows.T[::-1])]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True, type=Path)
    parser.add_argument("--parts", required=True, type=Path)
    parser.add_argument("--textured", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    sys.path.insert(0, str(args.repo / "tools/tripo-pipeline/blender"))
    sys.path.insert(0, str(args.repo / "tools/art/pipeline_batch"))
    from candidate_build.orientation import read_glb_node_triangles
    from _batch import container_ok, part_boxes

    files = {"parts": args.parts, "textured": args.textured}
    input_info = {}
    part_sets = {}
    for key, path in files.items():
        raw = path.read_bytes()
        if not container_ok(raw):
            raise ValueError(f"Invalid container: {path}")
        boxes = part_boxes(raw)
        part_sets[key] = {b["node"] for b in boxes}
        input_info[key] = {"name": path.name, "size": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
        if len(part_sets[key]) != len(boxes):
            raise ValueError(f"Duplicate part names: {path}")
    expected = {f"tripo_part_{i}" for i in range(19)}
    if part_sets["parts"] != expected or part_sets["textured"] != expected:
        raise ValueError(f"Part sets differ from the 19-part export: {part_sets}")
    left = read_glb_node_triangles(args.parts, expected)
    right = read_glb_node_triangles(args.textured, expected)
    parts = {}
    for name in sorted(expected, key=lambda n: int(n.rsplit("_", 1)[-1])):
        v, f = left[name]
        v_tex, f_tex = right[name]
        match = len(f) == len(f_tex) and np.array_equal(
            ordered_triangles(v, f), ordered_triangles(v_tex, f_tex)
        )
        parts[name] = {
            "triangles_parts": len(f),
            "triangles_textured": len(f_tex),
            "vertices_parts": len(v),
            "vertices_textured": len(v_tex),
            "matching_oriented_triangle_positions": bool(match)
        }
    passed = all(part["matching_oriented_triangle_positions"] for part in parts.values())
    report = {
        "schema": "unmatched.paired-h2-glb-match/1",
        "files": input_info,
        "method": "Compare per-part multisets of oriented POSITION triangles quantized at 1e-7. Ignore the starting corner and the index numbers assigned after UV splitting.",
        "matched_parts": sum(p["matching_oriented_triangle_positions"] for p in parts.values()),
        "part_count": len(parts),
        "passed": passed,
        "parts": parts
    }
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{report['matched_parts']}/{report['part_count']} parts match", flush=True)
    if not passed:
        raise RuntimeError("Textured geometry differs from the geometry-only GLB")


if __name__ == "__main__":
    main()
