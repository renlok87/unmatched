"""Measure actual Jackalope 1b contours at and above the molded pedestal top."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

SOURCE = ("art/pipeline-candidates/ASSET-THE-JACKALOPE-001/20261128-draft-tripo"
          "/source/the-jackalope-draft-tripo-6e646a20.glb")
SOURCE_SHA = "43762c8907fdf455f9535bfefde49bcdabf728e62ea7f5c012b04bba192aa15e"
HEIGHTS = (0.0870, 0.0892, 0.095, 0.100, 0.107, 0.150, 0.185)


def load_exact_glb(path):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != SOURCE_SHA:
        raise ValueError("Unexpected Jackalope source SHA")
    magic, version, size, json_length, tag = struct.unpack_from("<4sIII4s", data)
    if (magic, version, size, tag) != (b"glTF", 2, len(data), b"JSON"):
        raise ValueError("Invalid source GLB")
    spec = json.loads(data[20:20 + json_length])
    primitive = spec["meshes"][0]["primitives"][0]

    def array(index, code, components):
        accessor = spec["accessors"][index]
        view = spec["bufferViews"][accessor["bufferView"]]
        offset = 28 + json_length + accessor.get("byteOffset", 0) + view.get("byteOffset", 0)
        return np.frombuffer(data, dtype=code, count=accessor["count"] * components, offset=offset).reshape(-1, components)

    # Tripo glTF (x, y, z) corresponds to Blender (x, -z, y).
    vertices = array(primitive["attributes"]["POSITION"], "<f4", 3)[:, [0, 2, 1]] * [1, -1, 1]
    faces = array(primitive["indices"], "<u4", 1).reshape(-1, 3)
    return vertices, faces


def section(vertices, crossing_faces, height):
    edges = crossing_faces[:, [[0, 1], [1, 2], [2, 0]]]
    crossing = (vertices[edges[:, :, 0], 2] > height) != (vertices[edges[:, :, 1], 2] > height)
    crossing_edges = np.sort(edges[crossing], axis=1)
    distinct, inverse = np.unique(crossing_edges, axis=0, return_inverse=True)
    links = inverse.reshape(-1, 2)
    graph = coo_matrix((np.ones(len(links)), (links[:, 0], links[:, 1])), shape=(len(distinct), len(distinct)))
    _, labels = connected_components(graph)
    a, b = vertices[distinct[:, 0]], vertices[distinct[:, 1]]
    points = (a + (b - a) * ((height - a[:, 2]) / (b[:, 2] - a[:, 2]))[:, None])[:, :2]
    contours = []
    for label in np.unique(labels):
        points_xy = points[labels == label]
        if len(points_xy) >= 32:
            contours.append({
                "nodes": len(points_xy), "mean_xy_m": points_xy.mean(axis=0).tolist(),
                "min_xy_m": points_xy.min(axis=0).tolist(), "max_xy_m": points_xy.max(axis=0).tolist(),
            })
    return sorted(contours, key=lambda contour: contour["nodes"], reverse=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    vertices, faces = load_exact_glb(args.repo / SOURCE)
    heights = vertices[faces, 2]
    minimum, maximum = heights.min(axis=1), heights.max(axis=1)
    contours = {}
    for h in HEIGHTS:
        if (vertices[:, 2] == h).any():
            raise ValueError(f"A vertex lies directly on the requested cut {h}")
        contours[str(h)] = section(vertices, faces[(minimum < h) & (maximum > h)], h)
    major = contours["0.0892"]
    posterior = major[0]
    fore = [item for item in major[1:] if item["nodes"] > 900 and item["mean_xy_m"][1] < -0.2]
    posterior_bridge = (
        posterior["min_xy_m"][0] < -0.18 and posterior["max_xy_m"][0] > 0.18 and
        posterior["max_xy_m"][1] > 0.20 and posterior["min_xy_m"][1] < -0.13
    )
    if len(fore) != 2 or not posterior_bridge:
        raise RuntimeError(f"Mapped foot section differs from the observed draft, fore={len(fore)}, bridge={posterior_bridge}")
    xy = vertices[:, :2] - [0.00002, -0.00464]
    radii = np.linalg.norm(xy, axis=1)
    pedestal = vertices[:, 2] <= 0.03
    source_radius, full_radius = radii[pedestal].max(), radii.max()
    report = {
        "schema": "unmatched.jackalope-draft-contact-sections/1", "source": {"path": SOURCE, "sha256": SOURCE_SHA},
        "vertices": len(vertices), "triangles": len(faces), "units": "Original source metres (height 1 m) before game scaling",
        "base_reference_xy_m": [0.00002, -0.00464], "contour_min_intersection_nodes": 32,
        "sections": contours, "isolated_fore_contours_at_0p0892": len(fore),
        "posterior_spans_both_hind_and_midline_at_0p0892": bool(posterior_bridge),
        "fore_and_hind_supports_physically_isolated": False,
        "draft_radial_extent": {
            "pedestal_lower_band_max_m": float(source_radius), "full_source_max_m": float(full_radius),
            "full_over_pedestal_ratio": float(full_radius / source_radius),
            "maximal_vertex_xyz_m": vertices[int(radii.argmax())].tolist(),
        },
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")
    print("Two fore contours plus one posterior bridge above the original pedestal; production four-support geometry still blocked.")


if __name__ == "__main__":
    main()
