"""Lossless assembly of the UE visual plates, no retouching or composited effects."""

from pathlib import Path
import hashlib
import json
import shutil
import sys

from PIL import Image, ImageStat

BASE = Path(__file__).resolve().parents[1]
FINAL = BASE / "renders"
RAW = BASE / "scratch/live"
NAMES = {
    "01_turnaround_4views": (1920, 1080),
    "02_closeup_head_hands": (1920, 1920),
    "03_animations_strip": (2048, 620),
    "04_skins_strip": (1920, 1080),
    "05_combat_vfx_hittint_dissolve": (1920, 1080),
    "06_marmoreal_board_55deg": (1920, 1080),
}


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def tile(name, width, height):
    src = RAW / (name + ".png")
    with Image.open(src) as im:
        if im.width < width or im.height < height or abs(im.width * height / im.height - width) > 0.01:
            raise RuntimeError(f"Invalid capture size {src} {im.size}")
        rgb = im.convert("RGB")
        if max(ImageStat.Stat(rgb).stddev) < 7.5:
            raise RuntimeError(f"Empty UE render: {src}")
        return rgb.resize((width, height), Image.Resampling.LANCZOS)


def assemble(board=False):
    records = {}
    for index, (name, size) in enumerate(NAMES.items(), 1):
        if (index == 6) != board:
            continue
        if index == 2:
            image = Image.new("RGB", size, (25, 24, 24))
            parts = ["02_front", "02_three_quarter", "02_hand", "02_gear"]
            for i, p in enumerate(parts):
                image.paste(tile(p, 958, 958), ((i % 2) * 962, (i // 2) * 962))
        elif index == 4:
            image = Image.new("RGB", size, (24, 23, 22))
            parts = []
            for i, key in enumerate(("classic", "winter_wolf", "camp_hatless")):
                bust, pair = "04_" + key + "_bust", "04_" + key + "_pair"
                parts.extend([bust, pair])
                image.paste(tile(bust, 636, 508), (i * 642, 0))
                image.paste(tile(pair, 636, 568), (i * 642, 512))
        else:
            parts = [name]
            image = tile(name, *size)
        result = FINAL / (name + ".png")
        image.save(result, compress_level=4)
        records[name] = dict(
            size=size, sha256=digest(result), sources={p: digest(RAW / (p + ".png")) for p in parts}
        )
    filename = "board_capture_files" if board else "studio_capture_files"
    (BASE / "work" / (filename + ".json")).write_text(json.dumps(records, indent=2))


def crops():
    jobs = [
        (1, "front", (63, 91, 880, 833)),
        (1, "face", (996, 77, 1890, 842)),
        (1, "grip", (28, 1026, 935, 1838)),
        (1, "gear", (983, 1004, 1857, 1796)),
        (0, "kaftan_front", (80, 269, 541, 896)),
        (0, "kaftan_rear", (960, 251, 1425, 883)),
        (3, "classic_pair", (6, 534, 630, 1062)),
        (3, "winter_pair", (647, 530, 1276, 1062)),
        (3, "hearth_pair", (1286, 530, 1914, 1062)),
        (2, "poses", (1389, 20, 2047, 589)),
        (4, "effects", (1228, 290, 1762, 958)),
        (5, "board", (428, 131, 1500, 976)),
    ]
    checks = {}
    for key, name, rect in jobs:
        path = FINAL / (list(NAMES)[key] + ".png")
        with Image.open(path) as im:
            c = im.crop(rect)
            out = BASE / "scratch" / ("200_" + name + ".png")
            c.resize((c.width * 2, c.height * 2), Image.Resampling.LANCZOS).save(out)
            checks[name] = dict(source=path.name, sha256=digest(path), rect=rect, zoom=2)
    (BASE / "scratch/crop_sources.json").write_text(json.dumps(checks, indent=2))


def blind_set():
    """Create a folder containing only the original references and unmodified UE plates."""
    output = BASE / "scratch/research"
    output.mkdir(parents=True, exist_ok=True)
    root = BASE.parents[1] / "imagegen"
    ref = root / "concept-huntsman-tabletop-metal-codex"
    files = {
        p.name: p
        for p in [
            ref / "sheet-huntsman.png",
            ref / "huntsman-front.png",
            ref / "huntsman-side.png",
            ref / "huntsman-back.png",
        ]
    }
    files["colour-front.png"] = root / "concept-huntsman-codex/design/huntsman-front.png"
    for key in ("blend_qa_audit", "ue5_qa_audit"):
        qa = json.loads((BASE / "work" / (key + ".json")).read_text())
        if qa["status"] != "PASS" or qa["p0"] != 0:
            raise RuntimeError(key)
    marks = json.loads((BASE / "scratch/crop_sources.json").read_text())
    for name in NAMES:
        image = FINAL / (name + ".png")
        if digest(image) != qa["sha256"][image.name] or not any(
            job["sha256"] == digest(image) and job["zoom"] == 2 for job in marks.values()
        ):
            raise RuntimeError(f"Stale QA files for {name}")
        files[image.name] = image
    if {f.name for f in output.iterdir()} - set(files):
        raise RuntimeError("Review folder must contain images only")
    for name, path in files.items():
        dest = output / name
        shutil.copyfile(path, dest)
        if digest(path) != digest(dest):
            raise RuntimeError(name)
    print(f"Blind review set ready: {len(files)} source images in {output}")


if __name__ == "__main__":
    FINAL.mkdir(exist_ok=True)
    if "crops" in sys.argv:
        crops()
    elif "blind" in sys.argv:
        blind_set()
    else:
        assemble("board" in sys.argv)
