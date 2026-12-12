"""Contact sheets from verified, unretouched game captures at equivalent camera settings."""

from pathlib import Path
import json
import os

from PIL import Image, ImageFont, ImageDraw

from ensemble import ROOT, SKINS, CLIPS, SPEC
from match_manifest import require, get, sha, totals, check_fit

OUT = ROOT / "gameplay"
FONTS = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
PAPER = "#17191e"
GOLD = "#f5c453"
WHITE = "#f6f6f5"
MUTED = "#bcbec6"


def label(image, x, y, text, size, bold=False, fill=WHITE, anchor="lt"):
    family = "segoeuib.ttf" if bold else "segoeui.ttf"
    font = ImageFont.truetype(str(FONTS / family), size)
    draw = ImageDraw.Draw(image)
    bounds = draw.textbbox((x, y), text, font=font, anchor=anchor)
    require(
        0 <= bounds[0] and bounds[2] <= image.width and bounds[3] <= image.height, text + " outside sheet"
    )
    draw.text((x, y), text, fill=fill, font=font, anchor=anchor)
    return bounds


def read_shot(report, skin, key):
    rec = report["skins"][skin]["poses"][key]
    path = ROOT / report["capture_folder"] / skin / rec["screenshot"]
    require(sha(path) == rec["sha256"], str(path))
    with Image.open(path) as image:
        require(image.size == (1920, 1080), "Unexpected capture size")
        return image.convert("RGB"), rec


def frame(image, rect, size):
    x, y, w, h = rect
    width, height = size
    left = max(0, min(image.width - width, x + (w - width) // 2))
    top = max(0, min(image.height - height, y + (h - height) // 2))
    require(left <= x and top <= y and x + w <= left + width and y + h <= top + height, "Cropped the figure")
    return image.crop((left, top, left + width, top + height))


def number(n):
    return f"{n:,}".replace(",", " ")


def combined():
    old = get("bench_runtime.json")
    play = get("board_bench.json")
    require(
        play["status"] == old["status"] == "PASS" and old["view"] == play["view"] == "K2x5",
        "Different game views",
    )
    require(play["board_unreal_sha256"] == sha(ROOT / "work/board_unreal.json"), "Stale mesh captures")
    low = totals(check_fit(get("board_blender.json")))
    full = totals(get("ue5_qa_audit.json")["triangle_budget"])
    tile = (716, 830)
    pic = Image.new("RGB", (2 * tile[0] + 88, 126 + 3 * (tile[1] + 100) + 28), PAPER)
    label(pic, 38, 26, "Брюс Ли", 47, True)
    label(
        pic, 39, 86, "MARMOREAL    /    ОДИНАКОВЫЕ РАКУРСЫ    /    ТРЕУГОЛЬНИКИ С ПОДСТАВКОЙ", 20, fill=MUTED
    )
    label(pic, pic.width - 40, 37, "UE 5.9     ·     K2 ×5", 23, True, GOLD, "rt")
    summary = {}
    for row, (skin, key) in enumerate(zip(SKINS, ("Idle", "HitReact", "LungeAttack"))):
        left, stats = read_shot(old, skin, key)
        right, data = read_shot(play, skin, key)
        require(stats["frame"] == data["frame"], "Unmatched frames")
        y = 126 + row * (tile[1] + 100)
        before = full[skin]["visible_triangles"]
        after = low[skin]["visible_triangles"]
        pct = round((1 - after / before) * 100, 2)
        title = SPEC["skins"][skin]["label"]
        label(pic, 38, y + 9, title, 33, True)
        label(pic, pic.width - 40, y + 14, (f"−{pct:.2f} %").replace(".", ","), 30, True, GOLD, "rt")
        for col, (name, img, n) in enumerate((("До", left, before), ("После", right, after))):
            x = 38 + col * (tile[0] + 12)
            label(pic, x, y + 57, f"{name}   /   {number(n)}", 23, fill=MUTED if col == 0 else GOLD)
            pic.paste(frame(img, data["actor_rect_px"], tile), (x, y + 90))
        summary[skin] = {
            "pose": key,
            "frame": data["frame"],
            "before": before,
            "after": after,
            "decrease_percent": pct,
            "original_png": stats["sha256"],
            "board_png": data["sha256"],
        }
    pic.save(OUT / "comparison.png")
    names = ("Стойка", "Перемещение", "Контакт", "Реакция", "Блок", "Поражение", "Победа")
    plate = Image.new("RGB", (7 * 350 + 6 * 8 + 72, 104 + 3 * 477 + 25), PAPER)
    label(plate, 36, 26, "Брюс Ли   /   Семь клипов на доске", 37, True)
    label(
        plate, plate.width - 40, 36, "MARMOREAL      ·      UE 5.9      ·      24 FPS", 22, True, GOLD, "rt"
    )
    for col, (key, short_name) in enumerate(zip(CLIPS, names)):
        x = 36 + col * 358
        label(plate, x, 83, short_name, 21, True, MUTED)
        for row, skin in enumerate(SKINS):
            y = 124 + row * 477
            raw, rec = read_shot(play, skin, key)
            tile = frame(raw, rec["actor_rect_px"], (700, 850)).resize((350, 425), Image.Resampling.LANCZOS)
            plate.paste(tile, (x, y))
            if not col:
                label(plate, x, y + 437, SPEC["skins"][skin]["label"], 19, True, GOLD)
            else:
                label(plate, x, y + 437, f"{key}   /   {rec['frame']:02}", 19, fill=MUTED)
    plate.save(OUT / "poses.png")
    return summary


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    summary = combined()
    data = {
        "outfits": summary,
        "comparison_sha256": sha(OUT / "comparison.png"),
        "poses_sha256": sha(OUT / "poses.png"),
    }
    (OUT / "comparison.json").write_text(json.dumps(data, indent=2) + "\n", encoding="utf8", newline="\n")
