"""Compare identical packaged K2 camera crops with the approved pre-optimization captures."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont


BASE = Path(__file__).resolve().parents[1]
ORIGINAL = BASE / "gameplay"
COLUMNS = [
    ("forest", "classic", 0, "Лес", "Idle"),
    ("winter", "winter_wolf", 7, "Зима", "Idle"),
    ("hearth", "camp_hatless", 8, "Привал", "Victory"),
]


def read(p):
    return json.loads(p.read_text(encoding="utf-8-sig"))


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def review(out):
    old = read(ORIGINAL / "captures.json")
    current = read(out / "captures.json")
    if sha(ORIGINAL / "poses.png") != read(ORIGINAL / "verification.json")["images_sha256"]["poses.png"]:
        raise RuntimeError("Original inspection plate changed")
    if not out.is_dir() or ORIGINAL.resolve() == out.resolve():
        raise ValueError("Use a new capture directory")
    if set(old) != set(current):
        raise ValueError("Missing run")
    for tag, row in current.items():
        before = old[tag]
        if any(row[k] != before[k] for k in ("board", "boardId", "skin", "poses", "fx")):
            raise ValueError("Capture inputs changed: " + tag)
        if row["frames_bgra_sha256"].keys() != before["frames_bgra_sha256"].keys():
            raise ValueError("Camera or frame mismatch")
    info = read(BASE / "work/board_unreal.json")["skins"]
    first = Image.open(ORIGINAL / "poses.png").convert("RGB")
    last = Image.open(out / "poses.png").convert("RGB")
    if first.size != last.size or first.size != (1552, 1348):
        raise ValueError((first.size, last.size))
    fonts = Path("C:/Windows/Fonts")
    title = ImageFont.truetype(str(fonts / "georgia.ttf"), 38)
    strong = ImageFont.truetype(str(fonts / "seguisb.ttf"), 22)
    small = ImageFont.truetype(str(fonts / "segoeui.ttf"), 17)
    plate = Image.new("RGB", (1176, 1028), "#121b1a")
    pen = ImageDraw.Draw(plate)
    ivory, muted, amber = "#faf1dc", "#bec8bd", "#dbc18d"
    pen.text((32, 22), "Охотник на игровом поле", font=title, fill=ivory)
    pen.text((1144, 41), "UE 5.9    /    КАМЕРА ×2,5", font=small, anchor="ra", fill=amber)
    pen.text(
        (32, 79),
        "Кадры в масштабе 1:1. Указано число видимых треугольников вместе с подставкой.",
        font=small,
        fill=muted,
    )
    differences = {}
    for column, (tag, skin, index, label, clip) in enumerate(COLUMNS):
        x = 32 + 376 * column
        px, py = 32 + 376 * (index % 4), 116 + 410 * (index // 4)
        rect = (px, py, px + 360, py + 338)
        a, b = first.crop(rect), last.crop(rect)
        stats = info[skin]
        frame = current[tag]["poses"][clip]
        name = f"bench-K2x2.5-{clip}-f{frame:02d}-1920x1080.png"
        with Image.open(out / tag / name) as image:
            if b.tobytes() != image.convert("RGB").crop((780, 337, 1140, 675)).tobytes():
                raise ValueError("Plate and packaged screenshot differ")
        pen.text((x, 126), label, font=strong, fill=ivory)
        pen.text((x + 360, 130), current[tag]["board"], font=small, anchor="ra", fill=muted)
        plate.paste(a, (x, 170))
        plate.paste(b, (x, 582))
        before = format(stats["original"], ",").replace(",", " ")
        after = format(stats["visible_triangles"], ",").replace(",", " ")
        pen.text((x, 519), "До", font=small, fill=muted)
        pen.text((x + 360, 515), before, font=strong, anchor="ra", fill=ivory)
        pen.text((x, 936), "В игре", font=small, fill=muted)
        pen.text((x + 360, 932), after, font=strong, anchor="ra", fill=ivory)
        rate = f"−{stats['reduction_percent']:.1f} %".replace(".", ",")
        pen.text((x + 360, 971), rate, font=strong, anchor="ra", fill=amber)
        # A fixed central window measures image change; it is not a perceptual quality score.
        delta = np.abs(np.asarray(a, dtype=np.int16) - np.asarray(b, dtype=np.int16))[48:290, 65:295]
        differences[skin] = dict(
            frame=name,
            mae_rgb_8bit=round(float(delta.mean()), 3),
            before_bgra=old[tag]["frames_bgra_sha256"][name],
            after_bgra=current[tag]["frames_bgra_sha256"][name],
        )
    plate.save(out / "comparison.png")
    return differences


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path, help="Complete, verified match_check capture directory")
    options = parser.parse_args()
    print(json.dumps(review(options.out), indent=2))
