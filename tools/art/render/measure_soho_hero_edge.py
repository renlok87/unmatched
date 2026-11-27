"""Measure D4 for Soho's reflective miniatures using a skeletal visibility mask."""

import argparse
import json
import re
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

import hero_light_metrics as metrics


def shot_geometry(run: Path) -> list[str]:
    trace = (run / "bench.trace.log").read_text(encoding="utf-8", errors="replace")
    shots = re.findall(r"SHOT (?:ctx|fighter) .*", trace)
    cleaned = [re.sub(r"\bviewTarget=CameraActor_\d+\b", "viewTarget=CameraActor", line) for line in shots]
    return [re.sub(r"(?<=[(,])-0(?=[,)])", "0", line) for line in cleaned]


def measure(off: Path, on: Path, mask_reference: Path, hidden: Path, overlays: Path | None) -> dict:
    # The reference 'on' run can include K1. Match the K2 camera and figure traces exactly.
    reference, control, mask_control, hidden_control = map(shot_geometry, (on, off, mask_reference, hidden))
    if not control or control != mask_control or control != hidden_control or control != reference[-len(control):]:
        raise ValueError("The K2 camera or the projected figure positions differ across captures")

    result = {
        "method": "NoHeroLight vs normal using a separate skeletal visibility difference for the body mask",
        "inputs": {"off": off.name, "on": on.name, "maskReference": mask_reference.name, "meshesHidden": hidden.name},
        "views": {},
    }
    for view in ("K2x1p6", "K2x2p5"):
        paths = [metrics.shot(run, view) for run in (off, on, mask_reference, hidden)]
        if any(p is None for p in paths):
            raise ValueError(f"Missing a capture for {view}")
        a, b, mask_visible, mask_hidden = map(metrics.load, paths)
        difference = np.max(np.abs(mask_visible - mask_hidden), axis=2) > 20
        body = ndimage.binary_fill_holes(ndimage.binary_closing(difference, iterations=1))
        labels = metrics.label_pixels(a)
        # Filter temporal speckles outside the visible body components. Pedestals are static meshes.
        components = metrics.components(body & ~labels, min_area=80)
        if not components:
            raise ValueError(f"No visible skeletal mesh silhouettes in {view}")
        body = np.logical_or.reduce(components)
        masks = {"body": body, "fig": body, "ped": np.zeros_like(body), "labels": labels}
        value = metrics.view_metrics(a, b, masks, view)
        result["views"][view] = {
            **value,
            "D4edgeMin": metrics.THRESHOLDS["D4edge"],
            "D4edgePass": value["D4edge"] >= metrics.THRESHOLDS["D4edge"],
        }
        if overlays:
            overlays.mkdir(parents=True, exist_ok=True)
            marked = np.where(body[..., None], b * 0.45 + np.array([255, 80, 210]) * 0.55, b)
            Image.fromarray(marked.astype(np.uint8)).resize((960, 540)).save(overlays / f"{view}-mask.jpg")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--off", required=True, type=Path)
    parser.add_argument("--on", required=True, type=Path)
    parser.add_argument("--mask-reference", type=Path, help="Optional unlit control with visible bodies, using --off by default")
    parser.add_argument("--hidden", required=True, type=Path)
    parser.add_argument("--overlays", type=Path)
    args = parser.parse_args()
    print(json.dumps(measure(args.off, args.on, args.mask_reference or args.off, args.hidden, args.overlays), indent=2))
