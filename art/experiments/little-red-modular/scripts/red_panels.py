"""Assemble the four unretouched live captures and inspect the original pixels at 2x."""

from red_output import write_text, pending_output
import hashlib
import json
import sys
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "renders"
SCRATCH = ROOT / "scratch"
NAMES = [
    "01_turnaround_4views",
    "02_closeup_head_hands",
    "03_animations_strip",
    "04_skins_strip",
    "05_combat_vfx_hittint_dissolve",
    "06_marmoreal_board_55deg",
]
SIZES = [(1920, 1080), (1920, 1920), (2048, 620), (1920, 1080), (1920, 1080), (1920, 1080)]


def save_sheet(sheet, target):
    """Commit one complete sheet, even when a Windows preview briefly holds the old file."""
    with pending_output(target) as pending:
        sheet.save(pending, format="PNG")


def resolve(index, raw):
    path = raw / (NAMES[index] + ".png")
    w, h = SIZES[index]
    with Image.open(path) as pixels:
        assert pixels.size == (w * 2, h * 2), (path, pixels.size)
        final = pixels.convert("RGB").resize((w, h), Image.Resampling.LANCZOS)
    save_sheet(final, OUT / path.name)


def quad(raw):
    out = Image.new("RGB", (1920, 1920))
    for i, n in enumerate(("front", "three", "axe", "basket")):
        path = raw / f"_q02_{n}.png"
        with Image.open(path) as im:
            if im.size != (1920, 1920):
                raise ValueError((path, im.size))
            out.paste(
                im.convert("RGB").resize((960, 960), Image.Resampling.LANCZOS),
                (960 * (i % 2), 960 * (i // 2)),
            )
    save_sheet(out, OUT / (NAMES[1] + ".png"))
    for index in (0, 2, 3, 4):
        resolve(index, raw)


def measurements():
    SCRATCH.mkdir(exist_ok=True)
    report = {}
    for name, size in zip(NAMES, SIZES):
        f = OUT / (name + ".png")
        with Image.open(f) as img:
            if img.size != size:
                raise ValueError((name, img.size))
            img = img.convert("RGB")
            if max(b - a for a, b in img.getextrema()) < 36:
                raise ValueError(f"Empty capture {name}")
            report[f.name] = {"resolution": img.size, "sha256": hashlib.sha256(f.read_bytes()).hexdigest()}
    if {p.name for p in OUT.glob("*.png")} != set(report):
        raise ValueError("Unexpected studio output")
    return report


def crops():
    data = measurements()
    regions = [
        ("portrait", 1, (128, 72, 832, 710)),
        ("eyes", 1, (1098, 77, 1766, 712)),
        ("axe", 1, (203, 1120, 762, 1720)),
        ("basket", 1, (1110, 1010, 1784, 1610)),
        ("cape_back", 0, (960, 172, 1440, 868)),
        ("hood", 0, (37, 145, 434, 537)),
        ("braid", 4, (1298, 148, 1752, 532)),
        ("tie", 1, (108, 546, 568, 960)),
        ("profile", 0, (515, 160, 927, 552)),
        ("village", 3, (1280, 198, 1920, 818)),
        ("classic", 3, (0, 236, 640, 824)),
        ("contact", 4, (0, 158, 664, 903)),
        ("wolf", 3, (635, 222, 1280, 870)),
        ("extremes", 2, (1430, 55, 2048, 610)),
        ("board", 5, (784, 112, 1130, 953)),
        ("arthur", 5, (12, 282, 784, 796)),
        ("medusa", 5, (1106, 282, 1919, 796)),
        ("vfx", 4, (1053, 201, 1810, 913)),
    ]
    for name, idx, box in regions:
        with Image.open(OUT / (NAMES[idx] + ".png")) as im:
            im = im.convert("RGB").crop(box)
            im.resize((2 * im.width, 2 * im.height), Image.Resampling.NEAREST).save(
                SCRATCH / ("macro_" + name + ".png")
            )
    write_text(
        (ROOT / "work/render_manifest.json"),
        json.dumps(
            {"renders": data, "macro_2x": {n: {"sheet": NAMES[i], "pixels": b} for n, i, b in regions}},
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    if sys.argv[1] == "crops":
        crops()
    else:
        source = Path(sys.argv[2]).resolve(strict=True)
        if source.parent != SCRATCH.resolve() or not source.name.startswith("raw-"):
            raise ValueError(source)
        {"quad": quad, "board": lambda path: resolve(5, path)}[sys.argv[1]](source)
