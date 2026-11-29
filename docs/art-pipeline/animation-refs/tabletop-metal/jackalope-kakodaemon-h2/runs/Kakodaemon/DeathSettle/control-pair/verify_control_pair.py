"""Independently validate the two PNGs and append image-space measurements."""
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image

root = Path(__file__).resolve().parent
manifest_path = root / "control-pair.json"
manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
source = manifest["source"]
frames = manifest["frames"]
geometry = manifest["measurement"]


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def checked_image(path, expected_sha256):
    if sha256(path) != expected_sha256:
        raise ValueError(f"SHA-256 mismatch: {path}")
    with Image.open(path) as image:
        if image.size != (1536, 864) or image.format != "PNG" or image.mode != "RGB":
            raise ValueError(f"Unexpected PNG resolution, mode or format: {path}")
        return np.asarray(image, dtype=np.int16)


def blue_mask(image):
    region = image[590:763, 493:1044]
    r, g, b = np.moveaxis(region, -1, 0)
    return (b - r > 15) & (b - g > 7)


def compare_ring(a, b):
    y0, x0 = np.nonzero(a)
    y1, x1 = np.nonzero(b)
    bbox0 = np.array([x0.min(), y0.min(), x0.max(), y0.max()])
    bbox1 = np.array([x1.min(), y1.min(), x1.max(), y1.max()])
    return {
        "bluePixels": [len(x0), len(x1)],
        "boundingBoxDeltaPx": (bbox1 - bbox0).tolist(),
        "centroidDeltaPx": [float(x1.mean() - x0.mean()), float(y1.mean() - y0.mean())],
        "intersectionOverUnion": float(np.count_nonzero(a & b) / np.count_nonzero(a | b)),
    }


def is_frame(phase, blender_frame, game_frame, seconds, name):
    f = frames[phase]
    return (f["blenderFrame"], f["gameFrame"], f["seconds"], f["path"]) == (blender_frame, game_frame, seconds, name)


assert is_frame("neutral", 1, 0, 0.0, "Start.png")
assert is_frame("terminal", 22, 21, 0.875, "End.png")
assert geometry["baseVertices"] == 256 and geometry["lowerSmokeWeightsOnlyRootOrSmokeVertices"] == 4459
assert geometry["cameraMaxMatrixElementDelta"] == geometry["cameraMaxOrthoScaleDelta"] == 0
assert geometry["maxBaseVertexDeltaPx"] == geometry["maxFixedLowerSmokeVertexDeltaPx"] == 0
assert geometry["bonesTerminalMinusNeutralPx"]["root"] == geometry["bonesTerminalMinusNeutralPx"]["smoke"] == [0, 0]
assert 0 < geometry["maxNeutralBodyDriftFromStudioRestPx"] < 0.001
assert 10 < geometry["bonesTerminalMinusNeutralPx"]["head"][1] < 20
stock = checked_image(Path(source["sourceStudioStart"]), source["sourceStudioStartSHA256"])
start = checked_image(root / "Start.png", frames["neutral"]["sha256"])
end = checked_image(root / "End.png", frames["terminal"]["sha256"])
stock_ring, start_ring, end_ring = map(blue_mask, (stock, start, end))
neutral_comparison = compare_ring(stock_ring, start_ring)
terminal_comparison = compare_ring(start_ring, end_ring)
start_delta = np.abs(stock - start)
assert neutral_comparison["intersectionOverUnion"] == 1
assert terminal_comparison["boundingBoxDeltaPx"] == [0, 0, 0, 0]
assert max(map(abs, terminal_comparison["centroidDeltaPx"])) < 0.025
assert terminal_comparison["intersectionOverUnion"] > 0.99
assert start_delta.mean() < 0.01
manifest["pixelValidation"] = {
    "status": "passed",
    "sourceStartAndRenderedNeutralAreByteIdentical": source["sourceStudioStartSHA256"] == frames["neutral"]["sha256"],
    "sourceStartVersusRenderedNeutralMeanAbsoluteRGBDelta": float(start_delta.mean()),
    "sourceStartVersusRenderedNeutralPixelsWithAnyChannelChanged": int(np.count_nonzero(start_delta.max(axis=-1))),
    "P2RingMask": {"cropXYXY": [493, 590, 1044, 763], "channelTest": "B-R > 15 and B-G > 7",
                   "sourceVsNeutral": neutral_comparison, "neutralVsTerminal": terminal_comparison},
    "visualCheck": "Both hands and both horns read in the matching stock three-quarter views. The near hand overlaps the upper smoke in projection; the prior geometric sweep independently measured 1.609979 UU hand-to-smoke minimum clearance. The pose lowers with no base movement.",
}
manifest["source"]["reproductionScriptSHA256"] = sha256(root / "render_control_pair.py")
manifest["command"]["verificationArgv"] = ["python", str(Path(__file__).resolve())]
manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
print("CONTROL_PAIR_VERIFIED", json.dumps({
    "frameSHA256": [frames[p]["sha256"] for p in ("neutral", "terminal")],
    "baseProjectedMotionPx": geometry["maxBaseVertexDeltaPx"],
    "lowerSmokeProjectedMotionPx": geometry["maxFixedLowerSmokeVertexDeltaPx"],
    "canonicalVsStartMeanRGBDelta": float(start_delta.mean()),
    "P2TerminalMaskVsNeutral": terminal_comparison,
}, ensure_ascii=False))
