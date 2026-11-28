"""Read four paw profiles directly from the repaired Wolf GLB triangles."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

import numpy as np

SOURCE = ("art/pipeline-candidates/ASSET-WOLF-001/20261128-draft-tail-repair"
          "/source/wolf-draft-tail-repair.glb")
SOURCE_SHA = "0235db7b856b2c3b0a13f92f782c1d89849689a502467fcd1632106bc7d178d8"
REFERENCE = ("art/pipeline-candidates/ASSET-THE-JACKALOPE-001/20261128-draft-rig-probe"
             "/inspect_draft_contacts.py")
CENTER = [.00012, -.00565]
SECTIONS = (.035, .043, .04455, .051, .055, .062, .072)
SOLE_KEYS = ("fore.R", "fore.L", "hind.R", "hind.L")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    reference = args.repo / REFERENCE
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location("shared_actual_glb_sections", reference)
    math = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(math)
    math.SOURCE_SHA = SOURCE_SHA
    vertices, faces = math.load_exact_glb(args.repo / SOURCE)
    spaces = vertices[faces, 2]
    lower, upper = spaces.min(1), spaces.max(1)
    contours = {}
    verified = {}
    for level in SECTIONS:
        if (vertices[:, 2] == level).any():
            raise RuntimeError(f"Plane {level} contains an exact source vertex")
        section = math.section(vertices, faces[(lower < level) & (upper > level)], level)
        contours[str(level)] = section
        if level == .035:
            continue
        large = [s for s in section if s["nodes"] > 450]
        left_right = {}
        for loop in large:
            x, y = loop["mean_xy_m"]
            label = "fore" if y < 0 else "hind"
            side = "L" if x > 0 else "R"
            left_right[f"{label}.{side}"] = loop
        if len(large) != 4 or set(left_right) != set(SOLE_KEYS):
            raise RuntimeError(f"Expected four major separate paw loops at {level}")
        if any((loop["min_xy_m"][0] < 0 < loop["max_xy_m"][0]) for loop in large):
            raise RuntimeError(f"Unexpected bridge across midline at {level}")
        if level >= .051 and len(section) != 4:
            raise RuntimeError(f"Unexpected residual contour over the paw ring at {level}")
        verified[str(level)] = left_right

    radii = np.linalg.norm(vertices[:, :2] - CENTER, axis=1)
    base_max = radii[vertices[:, 2] <= .03].max()
    furthest = int(radii.argmax())
    report = {
        "schema": "unmatched.wolf-draft-contact-sections/1",
        "source": {"path": SOURCE, "sha256": SOURCE_SHA, "vertices": len(vertices), "triangles": len(faces)},
        "section_helper": {"path": REFERENCE, "sha256": hashlib.sha256(reference.read_bytes()).hexdigest()},
        "base_reference_xy_m": CENTER, "cut_plane_m": .04455, "sections": contours, "ordered_main_paws": verified,
        "cut_plane_loop_count": len(contours["0.04455"]), "cut_plane_main_paw_count": len(verified["0.04455"]),
        "clean_four_loop_levels_m": [.051, .055, .062, .072],
        "radius": {
            "lower_pedestal_band_m": float(base_max), "max_full_mesh_m": float(radii[furthest]),
            "full_over_pedestal": float(radii[furthest] / base_max),
            "max_point_xyz_m": vertices[furthest].tolist(),
        },
        "semantics": "The four main soles are distinct at the cut. The smaller loops at the cut are local claw relief. "
                     "The uninterrupted pedestal section at 0.035 m and clean four-loop levels above it are independent controls.",
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")
    print("Wolf repaired 1b: four ordered major paw contours at the cut and four direct isolated sections above it")


if __name__ == "__main__":
    main()
