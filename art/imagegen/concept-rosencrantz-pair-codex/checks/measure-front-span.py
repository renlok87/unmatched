"""Compare front-view spans against the projected shared pedestal."""

import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image

PACKAGE = Path(__file__).resolve().parents[1]
REPO = PACKAGE.parents[2]
sys.path.insert(0, str(REPO / "tools/art/concept"))
from check_concept_views import TOLERANCES, measure_view


def measure(folder):
    front = PACKAGE / folder / "rosencrantz-pair-front.png"
    with Image.open(front) as image:
        data = measure_view(image, TOLERANCES)
    mask = data["_mask"]
    left, top, right, bottom = data["mask"]["bbox_px"]
    low_band = range(bottom - max(3, round(0.06 * (bottom - top))), bottom)
    pedestal_rows = []
    for y in low_band:
        foreground = np.flatnonzero(mask[y])
        if foreground.size:
            pedestal_rows.append((int(foreground[0]), int(foreground[-1]) + 1, y))
    base_left, base_right, widest_y = max(pedestal_rows, key=lambda row: row[1] - row[0])
    base_radius = (base_right - base_left) / 2.0
    base_center = (base_right + base_left) / 2.0
    projection_factor = max(base_center - left, right - base_center) / base_radius
    return {
        "front": front.relative_to(REPO).as_posix(),
        "sha256": hashlib.sha256(front.read_bytes()).hexdigest(),
        "image_size_px": data["size"],
        "top_margin_pct": data["mask"]["top_pct"],
        "pedestal_widest_row_y": widest_y,
        "pedestal_x_interval_px": [base_left, base_right],
        "unit_x_interval_px": [left, right],
        "left_overhang_px": max(0, base_left - left),
        "right_overhang_px": max(0, right - base_right),
        "unit_horizontal_projection_at_33_6_uu_base_radius": round(33.6 * projection_factor, 6),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    results = {"schema": "unmatched.paired-front-span/1",
               "method": "Project concept checker foreground mask; widest row of lowest 6% foreground span estimates pedestal edges. X intervals are half-open. Scale assumes an unchanged frontal projection. Mesh radial fit, attached props and sole contact need orthographic readback.",
               "fronts": {"G1": measure("design"), "G2": measure("checks/front-g2"), "G3": measure("checks/front-g3")}}
    args.out.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
