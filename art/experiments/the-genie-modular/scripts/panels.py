"""Assemble four separate, full-frame scene captures at the contracted dimensions."""

import sys
import shutil
from pathlib import Path
from PIL import Image

base = Path(__file__).resolve().parents[1]


game = "--game" in sys.argv
if game:
    base = base / "board"
    (base / "scratch").mkdir(exist_ok=True)


def gallery(src):
    if game:
        return
    # The Next Level view indexes renders/ue5 only. Keep the canonical
    # filenames at the root for the art pipeline and the blind reviewers.
    dest = base / "renders/ue5" / src.name
    dest.parent.mkdir(exist_ok=True)
    shutil.copyfile(src, dest)


if "--board" in sys.argv:
    src = base / "renders/06_marmoreal_board_55deg.png"
    with Image.open(src) as image:
        assert image.size == (3840, 2160)
        out = image.convert("RGB").resize((1920, 1080), Image.Resampling.LANCZOS)
    src.replace(base / "scratch/06_marmoreal_board_55deg_2x.png")
    out.save(src)
    gallery(src)
    raise SystemExit(0)
out = Image.new("RGB", (1920, 1920))
for i, tag in enumerate(("portrait", "three_quarter", "casting", "lamp")):
    src = base / "renders" / ("_" + tag + ".png")
    with Image.open(src) as image:
        assert image.size == (3840, 3840)
        out.paste(
            image.convert("RGB").resize((960, 960), Image.Resampling.LANCZOS), ((i % 2) * 960, (i // 2) * 960)
        )
    src.replace(base / "scratch" / src.name)
out.save(base / "renders/02_closeup_head_hands.png")
gallery(base / "renders/02_closeup_head_hands.png")
# Resolve the 2x UE render targets, preserving framing and colour.
for tag, width, height in [
    ("01_turnaround_4views", 1920, 1080),
    ("03_animations_strip", 2048, 620),
    ("04_skins_strip", 1920, 1080),
    ("05_combat_vfx_hittint_dissolve", 1920, 1080),
]:
    src = base / "renders" / (tag + ".png")
    with Image.open(src) as image:
        assert image.size == (2 * width, 2 * height)
        out = image.convert("RGB").resize((width, height), Image.Resampling.LANCZOS)
    src.replace(base / "scratch" / (tag + "_2x.png"))
    out.save(src)
    gallery(src)

# Art Hub scans this subfolder. Its cover is a separate single-figure camera.
src = base / "renders/_cover.png"
cover = base / ("scratch/cover.png" if game else "renders/ue5/05_ue5_classic_full_hero.png")
cover.parent.mkdir(exist_ok=True)
with Image.open(src) as raw:
    assert raw.size == (2400, 3200)
    raw.convert("RGB").resize((1200, 1600), Image.Resampling.LANCZOS).save(cover)
src.replace(base / "scratch" / src.name)

# Close view of the naked neck ring for visual QA in addition to the weld audit.
(base / "renders/_collar.png").replace(base / "scratch/_collar.png")
