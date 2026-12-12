"""Prepare 200% visual checks without changing the six live deliverables."""

from pathlib import Path
import hashlib
import json
from PIL import Image

BASE = Path(__file__).resolve().parents[1]
OUT = BASE / "scratch" / "macro"
OUT.mkdir(parents=True, exist_ok=True)
# Pixel coordinates in the contracted output sheets, not the capture targets.
REGIONS = {
    "01": {"sash": (116, 259, 409, 640), "knot": (636, 66, 850, 366)},
    "02": {
        "face": (1138, 373, 1574, 836),
        "temple": (1335, 183, 1704, 536),
        "eyes": (1140, 397, 1428, 536),
        "portrait": (337, 378, 674, 795),
        "hand": (122, 1270, 662, 1750),
        "lamp": (1129, 1439, 1520, 1690),
    },
    "03": {
        "guard": (1157, 113, 1372, 332),
        "folded": (14, 142, 246, 337),
        "death_victory": (1390, 55, 1957, 448),
        "lunge": (507, 92, 844, 393),
    },
    "04": {"classic": (86, 229, 619, 600), "moonlit": (677, 223, 1249, 616), "ember": (1311, 202, 1859, 584)},
    "05": {"impact": (401, 174, 844, 437), "ash": (1471, 471, 1774, 908)},
    "06": {"board": (807, 664, 1075, 1015), "left": (98, 644, 470, 1011), "right": (1441, 626, 1841, 1021)},
}


def prepare():
    manifest = {}
    for prefix, areas in REGIONS.items():
        (src,) = (BASE / "renders").glob(prefix + "_*.png")
        record = manifest[src.name] = {
            "sha256": hashlib.sha256(src.read_bytes()).hexdigest(),
            "crops_2x": areas,
        }
        with Image.open(src) as shot:
            for key, rect in record["crops_2x"].items():
                frame = shot.crop(rect)
                frame.resize((frame.width * 2, frame.height * 2), Image.Resampling.LANCZOS).save(
                    OUT / (key + ".png")
                )
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf8")


if __name__ == "__main__":
    prepare()
