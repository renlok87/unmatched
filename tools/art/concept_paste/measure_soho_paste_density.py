"""Measure T4 on Soho's planar paste using the actual Bench camera trace."""

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from scipy.ndimage import distance_transform_edt

from cp_bake import texel_c0
from cp_common import Cam as ConceptCam

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "render"))
from env_gates import Cam, ms_poly_mask, parse_shots, rect_poly


def measure(trace: Path, meta: dict) -> dict:
    source = meta["camera"]
    c0 = ConceptCam(source["distanceUU"], source["focus"], *source["sizePx"], source["hfov"], -source["pitch"])
    x, y, width, height = meta["rectB"]
    size = meta["plateB"]["size"]
    rect = (x, y, x + width, y + height)
    xs, ys = texel_c0(rect, size, slice(0, 2))
    scale = 1 / np.array([xs[0, 1] - xs[0, 0], ys[1, 0] - ys[0, 0]])
    band_px = 300
    half_x, half_y = 467.67, 310.67
    sheet_z = -6.0
    result = {}
    for view, camera_data in parse_shots(trace).items():
        cam = Cam(*camera_data)
        frame = ms_poly_mask((cam.w, cam.h), rect_poly(cam, -half_x, -half_y, half_x, half_y))
        band = (distance_transform_edt(~frame) <= band_px) & ~frame
        yi, xi = np.nonzero(band)
        xi, yi = xi + 0.5, yi + 0.5

        def concept_pixel(sx, sy):
            dx = (2 * sx / cam.w - 1) * cam.tan_h
            dy = (1 - 2 * sy / cam.h) * cam.tan_v
            ray = cam.fwd + dx[:, None] * cam.right + dy[:, None] * cam.up
            world = cam.pos + ((sheet_z - cam.pos[2]) / ray[:, 2])[:, None] * ray
            return c0.project(world)[0]

        uv = concept_pixel(xi, yi)
        valid = (uv[:, 0] >= x) & (uv[:, 0] <= x + width) & (uv[:, 1] >= y) & (uv[:, 1] <= y + height)
        jx = (concept_pixel(xi + 0.5, yi) - concept_pixel(xi - 0.5, yi)) * scale
        jy = (concept_pixel(xi, yi + 0.5) - concept_pixel(xi, yi - 0.5)) * scale
        # Use the least-resolved axis of the local screen-to-texel Jacobian.
        density = np.linalg.svd(np.stack((jx, jy), axis=-1)[valid], compute_uv=False)[:, -1]
        result[Path(view).stem] = {
            "minimum": round(float(density.min()), 5),
            "p05": round(float(np.quantile(density, 0.05)), 5),
            "median": round(float(np.median(density)), 5),
            "samplePixels": int(valid.sum()),
            "pixelsUnderThreshold": int((density < 0.8).sum()),
            "bandPx": band_px,
            "texelsPerC0Px": [round(float(n), 5) for n in scale],
            "plateZUU": sheet_z,
            "frameHalfSizeUU": [half_x, half_y],
            "sourcePixels": size,
        }
    if not result:
        raise ValueError(f"No completed Bench shots in {trace}")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace", type=Path)
    parser.add_argument("paste_metadata", type=Path)
    args = parser.parse_args()
    print(json.dumps(measure(args.trace, json.loads(args.paste_metadata.read_text(encoding="utf-8"))), indent=2))
