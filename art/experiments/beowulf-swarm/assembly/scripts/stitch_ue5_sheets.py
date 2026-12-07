#!/usr/bin/env python3
"""Stitch UE 5.9 raw Beowulf showcase captures into final annotated plates 05, 06, and 08."""
from pathlib import Path
from PIL import Image, ImageDraw

RENDER_DIR = Path(__file__).resolve().parents[1] / "renders" / "ue5"


def _stitch_grid(out_name: str, items: list, cols: int, rows: int, cell_w: int, cell_h: int) -> Path:
    sheet = Image.new("RGB", (cols * cell_w, rows * cell_h), (18, 20, 24))
    draw = ImageDraw.Draw(sheet)
    for idx, (label, fname) in enumerate(items):
        p = RENDER_DIR / fname
        if not p.is_file():
            raise FileNotFoundError(f"Missing UE5 raw render: {p}")
        im = Image.open(p).convert("RGB").resize((cell_w, cell_h), Image.Resampling.LANCZOS)
        c, r = idx % cols, idx // cols
        x0, y0 = c * cell_w, r * cell_h
        sheet.paste(im, (x0, y0))
        draw.rectangle([x0 + 10, y0 + 10, x0 + 270, y0 + 38], fill=(12, 14, 18))
        draw.text((x0 + 18, y0 + 18), label, fill=(240, 220, 175))
    out_p = RENDER_DIR / out_name
    sheet.save(out_p)
    print(f"[STITCH] Saved {out_p} ({out_p.stat().st_size:,} bytes)")
    return out_p


def main():
    _stitch_grid(
        "05_ue5_weapons_grips_macro.png",
        [
            ("Right Hand - Sword Hilt Grip", "_raw_grip_sword.png"),
            ("Left Hand - Viking Center-Grip Shield", "_raw_grip_shield.png"),
        ],
        cols=2, rows=1, cell_w=800, cell_h=800,
    )
    _stitch_grid(
        "06_ue5_combat_poses_sheet.png",
        [
            ("Idle Guard", "_raw_pose_01_idle.png"),
            ("Lunge Attack", "_raw_pose_02_lunge.png"),
            ("DefenseBlock", "_raw_pose_03_block.png"),
            ("DeathSettle", "_raw_pose_04_death.png"),
            ("Victory Salute", "_raw_pose_05_victory.png"),
        ],
        cols=5, rows=1, cell_w=540, cell_h=675,
    )
    _stitch_grid(
        "08_ue5_360_turntable_sheet.png",
        [
            ("0 deg - Front", "_raw_tt_00_000_front.png"),
            ("45 deg - Front-Left", "_raw_tt_01_045_front_l.png"),
            ("90 deg - Shield Side", "_raw_tt_02_090_shield.png"),
            ("135 deg - Back-Left", "_raw_tt_03_135_back_l.png"),
            ("180 deg - Cloak Back", "_raw_tt_04_180_back.png"),
            ("225 deg - Back-Right", "_raw_tt_05_225_back_r.png"),
            ("270 deg - Sword Side", "_raw_tt_06_270_sword.png"),
            ("315 deg - Front-Right", "_raw_tt_07_315_front_r.png"),
        ],
        cols=4, rows=2, cell_w=600, cell_h=750,
    )


if __name__ == "__main__":
    main()
