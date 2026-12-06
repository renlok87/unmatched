#!/usr/bin/env python3
"""Generate crisp Russian-localized card face PNGs for Muhammad Ali's 12 remaining cards.

Preserves 100% of original EN card artwork, borders, attack/defense/scheme badges, boost circles,
and Muhammad Ali's signature on `the-greatest`, while localizing:
  - Vertical ribbon banner (`ALI` -> `АЛИ`, including the punched tilted ribbon on `the-greatest`)
  - Uppercase condensed title (`Roboto-BoldCondensed`)
  - Official Russian Unmatched effect text (including cyan Butterfly stance emblem + cyan text)
  - Bottom-right footer (`МУХАММЕД АЛИ | xN`)

Outputs: `public/assets/decks/muhammad-ali/ru/<card-slug>-ru.png` (matching `jab-ru.png`).
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import numpy as np
from PIL import Image, ImageDraw, ImageFont

REPO = Path(__file__).resolve().parents[3]
SRC_DIR = REPO / "public" / "assets" / "decks" / "muhammad-ali"
OUT_DIR = SRC_DIR / "ru"
JAB_RU_REF = OUT_DIR / "jab-ru.png"

FONT_CANDIDATES = (
    Path(r"C:\Program Files\Epic Games\UE_5.9\Engine\Content\Slate\Fonts\Roboto-BoldCondensed.ttf"),
    Path(r"C:\Windows\Fonts\ARIALNB.TTF"),
    Path(r"C:\Windows\Fonts\arialbd.ttf"),
)

WHITE = (246, 246, 244, 255)
CYAN = (126, 200, 218, 255)
PANEL_BG = (11, 14, 15, 255)
RULE_COLOR = (232, 234, 234, 255)


@dataclass(frozen=True)
class EffectBlock:
    text: str
    kind: Literal["normal", "butterfly"] = "normal"


@dataclass(frozen=True)
class CardSpec:
    slug: str
    title_ru: str
    copies: int
    blocks: tuple[EffectBlock, ...]
    tilted_ribbon: bool = False
    preserve_signature_y: int | None = None


CARDS: tuple[CardSpec, ...] = (
    CardSpec(
        slug="ali-shuffle",
        title_ru="ЧЕЧЁТКА АЛИ",
        copies=3,
        blocks=(
            EffectBlock("ВО ВРЕМЯ БОЯ: Вы можете УСИЛИТЬ эту карту.", "butterfly"),
            EffectBlock(
                "ПОСЛЕ БОЯ: Если вы выиграли бой, замешайте карту (не приём) из своего сброса в свою колоду."
            ),
        ),
    ),
    CardSpec(
        slug="answer-the-bell",
        title_ru="ОТВЕТИТЬ НА ГОНГ",
        copies=2,
        blocks=(
            EffectBlock("Передвиньте Али на расстояние до 3 клеток."),
            EffectBlock("Али восстанавливает 2 здоровья."),
            EffectBlock("Получите 1 действие."),
        ),
    ),
    CardSpec(
        slug="champion-of-the-world",
        title_ru="ЧЕМПИОН МИРА",
        copies=2,
        blocks=(
            EffectBlock("ПОСЛЕ БОЯ: Передвиньте одного из участников боя на расстояние до 2 клеток."),
            EffectBlock("Возьмите 1 карту.", "butterfly"),
        ),
    ),
    CardSpec(
        slug="close-and-clinch",
        title_ru="СБЛИЖЕНИЕ И КЛИНЧ",
        copies=3,
        blocks=(
            EffectBlock(
                "НЕМЕДЛЕННО: Поместите Али на смежную с бойцом противника клетку. "
                "Ни один из этих бойцов не может покинуть свою клетку в этот ход."
            ),
        ),
    ),
    CardSpec(
        slug="fancy-footwork",
        title_ru="ИСКУСНАЯ РАБОТА НОГ",
        copies=2,
        blocks=(
            EffectBlock("НЕМЕДЛЕННО: Передвиньте Али на расстояние до 1 клетки."),
            EffectBlock(
                "ВО ВРЕМЯ БОЯ: Если Али не находится в одной зоне с бойцом противника, "
                "проигнорируйте значение карты противника."
            ),
        ),
    ),
    CardSpec(
        slug="hard-to-be-humble",
        title_ru="ТРУДНО БЫТЬ СКРОМНЫМ",
        copies=3,
        blocks=(
            EffectBlock("ВО ВРЕМЯ БОЯ: Посмотрите карты на руке противника.", "butterfly"),
            EffectBlock("ПОСЛЕ БОЯ: Передвиньте Али на расстояние до 2 клеток."),
        ),
    ),
    CardSpec(
        slug="louisville-lip",
        title_ru="ЛУИСВИЛЛСКИЙ БОЛТУН",
        copies=2,
        blocks=(
            EffectBlock("Али восстанавливает 1 здоровье. Возьмите 2 карты."),
            EffectBlock("Если вы выиграли бой в этот ход, каждый противник сбрасывает 1 случайную карту."),
        ),
    ),
    CardSpec(
        slug="momentous-shift",
        title_ru="ПЕРЕЛОМНЫЙ МОМЕНТ",
        copies=2,
        blocks=(
            EffectBlock(
                "ВО ВРЕМЯ БОЯ: Если ваш боец начал этот ход на другой клетке, "
                "значение этой карты становится равным 5."
            ),
        ),
    ),
    CardSpec(
        slug="rope-a-dope",
        title_ru="УЛОВКА У КАНАТОВ",
        copies=2,
        blocks=(
            EffectBlock("ПОСЛЕ БОЯ: Если вы проиграли бой, Али восстанавливает 3 здоровья.", "butterfly"),
        ),
    ),
    CardSpec(
        slug="stick-and-move",
        title_ru="БЕЙ И ДВИГАЙСЯ",
        copies=3,
        blocks=(
            EffectBlock(
                "ВО ВРЕМЯ БОЯ: Значение карты противника становится равным её напечатанному значению "
                "и не может быть изменено.",
                "butterfly",
            ),
            EffectBlock("ПОСЛЕ БОЯ: Нанесите 1 урон смежному бойцу."),
        ),
    ),
    CardSpec(
        slug="stronger-than-the-skill",
        title_ru="СИЛЬНЕЕ МАСТЕРСТВА",
        copies=2,
        blocks=(
            EffectBlock(
                "ПОСЛЕ БОЯ: Посмотрите карты на руке противника. "
                "Если вы выиграли бой, замешайте одну из его карт в его колоду."
            ),
        ),
    ),
    CardSpec(
        slug="the-greatest",
        title_ru="ВЕЛИЧАЙШИЙ",
        copies=2,
        blocks=(
            EffectBlock("ПОСЛЕ БОЯ: Если вы нанесли 6 или больше боевого урона в этот ход, получите 2 действия."),
        ),
        tilted_ribbon=True,
        preserve_signature_y=641,
    ),
)


def load_font(size: int) -> ImageFont.FreeTypeFont:
    for p in FONT_CANDIDATES:
        if p.is_file():
            return ImageFont.truetype(str(p), size=size)
    raise FileNotFoundError("No Cyrillic condensed TTF font found")


def extract_butterfly_icon(target_w: int = 64) -> Image.Image:
    """Extract the crisp butterfly emblem from the official `jab-ru.png` reference."""
    ref = Image.open(JAB_RU_REF).convert("RGBA")
    # Strictly below the 'Получите 1 действие.' text line (which ends around y=1225 in jab-ru.png)
    crop = ref.crop((95, 1234, 264, 1384))
    arr = np.asarray(crop).copy()
    # Smoothly key out dark black background while preserving the crisp white outline + cyan wings
    lum = 0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]
    alpha = np.clip((lum - 24.0) / 36.0, 0.0, 1.0)
    # Keep dark cyan interior pixels opaque (blue channel significantly above dark panel)
    interior = arr[:, :, 2] > 55
    alpha = np.where(interior, 1.0, alpha)
    arr[:, :, 3] = np.round(alpha * 255.0).astype(np.uint8)
    icon = Image.fromarray(arr, mode="RGBA")
    # Trim transparent border
    bbox = icon.getbbox()
    if bbox:
        icon = icon.crop(bbox)
    aspect = icon.height / max(1, icon.width)
    target_h = int(round(target_w * aspect))
    return icon.resize((target_w, target_h), Image.Resampling.LANCZOS)


def find_white_separator_y(rgb: np.ndarray) -> int:
    # Thick 4-6px horizontal white separator bar sitting directly above the dark lower text panel
    for y in range(380, 515):
        if rgb[y : y + 4, 50:410].mean() > 215 and rgb[y + 8 : y + 16, 300:410].mean() < 40:
            return y + 2
    raise RuntimeError("Could not locate white separator bar above card text panel")


def text_wh(draw: ImageDraw.ImageDraw, text: str, fnt: ImageFont.FreeTypeFont) -> tuple[int, int]:
    box = draw.textbbox((0, 0), text, font=fnt)
    return box[2] - box[0], box[3] - box[1]


def wrap_text(draw: ImageDraw.ImageDraw, text: str, fnt: ImageFont.FreeTypeFont, max_w: int) -> list[str]:
    lines: list[str] = []
    for para in text.split("\n"):
        words = para.split()
        cur = ""
        for w in words:
            cand = f"{cur} {w}".strip()
            if text_wh(draw, cand, fnt)[0] <= max_w or not cur:
                cur = cand
            else:
                lines.append(cur)
                cur = w
        if cur:
            lines.append(cur)
    return lines


def patch_ribbon_ali(img: Image.Image, tilted: bool) -> None:
    """Replace vertical 'ALI' in the black top-left banner with crisp 'АЛИ'."""
    draw = ImageDraw.Draw(img)
    if not tilted:
        # Fill strictly inside the black chevron interior (never touching the bottom V white outline)
        draw.polygon([(44, 186), (94, 186), (94, 248), (69, 263), (44, 248)], fill=(11, 13, 14, 255))
        fnt = load_font(36)
        label = "АЛИ"
        dummy = Image.new("RGBA", (1, 1))
        tw, th = text_wh(ImageDraw.Draw(dummy), label, fnt)
        layer = Image.new("RGBA", (tw + 24, th + 24), (0, 0, 0, 0))
        ld = ImageDraw.Draw(layer)
        bx = ld.textbbox((0, 0), label, font=fnt)
        ld.text((12 - bx[0], 12 - bx[1]), label, font=fnt, fill=WHITE)
        rot = layer.rotate(90, expand=True, resample=Image.Resampling.BICUBIC)
        cx, cy = 69, 222
        img.alpha_composite(rot, (cx - rot.width // 2, cy - rot.height // 2))
    else:
        # `the-greatest.webp`: Ali's punch tilts the broken black shield!
        # Fill strictly inside the tilted black shield interior without touching the white border.
        arr = np.asarray(img).copy()
        mask_img = Image.new("L", img.size, 0)
        md = ImageDraw.Draw(mask_img)
        md.polygon([(35, 246), (78, 231), (95, 278), (52, 294)], fill=255)
        poly_mask = np.asarray(mask_img) > 128
        arr[poly_mask, 0] = 11
        arr[poly_mask, 1] = 13
        arr[poly_mask, 2] = 14
        img.paste(Image.fromarray(arr, mode="RGBA"))

        fnt = load_font(33)
        label = "АЛИ"
        dummy = Image.new("RGBA", (1, 1))
        tw, th = text_wh(ImageDraw.Draw(dummy), label, fnt)
        layer = Image.new("RGBA", (tw + 24, th + 24), (0, 0, 0, 0))
        ld = ImageDraw.Draw(layer)
        bx = ld.textbbox((0, 0), label, font=fnt)
        ld.text((12 - bx[0], 12 - bx[1]), label, font=fnt, fill=WHITE)
        # Matches the exact 114 deg CCW tilt of the punched ribbon on `the-greatest.webp`
        rot = layer.rotate(114, expand=True, resample=Image.Resampling.BICUBIC)
        cx, cy = 66, 267
        img.alpha_composite(rot, (cx - rot.width // 2, cy - rot.height // 2))


def measure_blocks(
    draw: ImageDraw.ImageDraw,
    blocks: tuple[EffectBlock, ...],
    font_size: int,
    full_w: int,
    bf_w: int,
    bf_h: int,
    bf_gap: int,
) -> tuple[int, list[tuple[EffectBlock, list[str], int, int]]]:
    fnt = load_font(font_size)
    _, glyph_h = text_wh(draw, "Йу", fnt)
    line_step = glyph_h + max(4, round(font_size * 0.22))
    block_gap = max(8, round(font_size * 0.42))
    total_h = 0
    layout: list[tuple[EffectBlock, list[str], int, int]] = []
    for idx, blk in enumerate(blocks):
        avail_w = (full_w - bf_w - bf_gap) if blk.kind == "butterfly" else full_w
        lines = wrap_text(draw, blk.text, fnt, avail_w)
        text_h = len(lines) * line_step - (line_step - glyph_h)
        blk_h = max(text_h, bf_h) if blk.kind == "butterfly" else text_h
        if idx > 0:
            total_h += block_gap
        layout.append((blk, lines, blk_h, line_step))
        total_h += blk_h
    return total_h, layout


def render_card(spec: CardSpec, butterfly_icon: Image.Image) -> Path:
    src_path = SRC_DIR / f"{spec.slug}.webp"
    if not src_path.is_file():
        raise FileNotFoundError(f"Missing EN card source: {src_path}")

    base = Image.open(src_path).convert("RGBA")
    orig_arr = np.asarray(base).copy()
    bar_y = find_white_separator_y(orig_arr[:, :, :3])
    rule_y = bar_y + 69

    # Save exact circular boost badge around (474, bar_y) so we restore it 100% pixel-perfectly
    yy, xx = np.ogrid[: base.height, : base.width]
    boost_mask = ((xx - 474) ** 2 + (yy - bar_y) ** 2) <= (38**2)

    # 1. Patch vertical 'ALI' ribbon -> 'АЛИ'
    patch_ribbon_ali(base, tilted=spec.tilted_ribbon)

    # 2. Clear the lower black text box (preserving rounded white card border and signature if any)
    draw = ImageDraw.Draw(base)
    clear_bottom = spec.preserve_signature_y if spec.preserve_signature_y is not None else 728
    draw.rectangle((32, bar_y + 3, 514, clear_bottom), fill=PANEL_BG)
    if spec.preserve_signature_y is not None:
        # Also clear only the bottom-right footer region to replace 'MUHAMMAD ALI | x2'
        draw.rectangle((345, 692, 514, 728), fill=PANEL_BG)

    # Restore exact boost badge on top of panel clear
    cur_arr = np.asarray(base).copy()
    cur_arr[boost_mask] = orig_arr[boost_mask]
    base = Image.fromarray(cur_arr, mode="RGBA")
    draw = ImageDraw.Draw(base)

    # 3. Title (left-aligned at x=54, strictly clear of boost circle x<=426)
    title_max_w = 372
    title_size = 36
    title_font = load_font(title_size)
    while title_size > 24 and text_wh(draw, spec.title_ru, title_font)[0] > title_max_w:
        title_size -= 1
        title_font = load_font(title_size)
    tb = draw.textbbox((0, 0), spec.title_ru, font=title_font)
    title_h = tb[3] - tb[1]
    title_y = bar_y + (rule_y - bar_y - title_h) // 2 + 2 - tb[1]
    draw.text((54 - tb[0], title_y), spec.title_ru, font=title_font, fill=WHITE)

    # 4. Crisp white rule below title
    draw.rectangle((54, rule_y, 492, rule_y + 1), fill=RULE_COLOR)

    # 5. Body effect blocks (auto-fit font size cleanly inside available height)
    body_left = 54
    body_right = 492
    body_w = body_right - body_left
    body_top = rule_y + 13
    body_bottom = (spec.preserve_signature_y - 6) if spec.preserve_signature_y is not None else 690
    avail_h = body_bottom - body_top

    bf_w, bf_h = butterfly_icon.size
    bf_gap = 12
    chosen_size = 24
    chosen_layout = None
    for sz in range(25, 16, -1):
        tot_h, lay = measure_blocks(draw, spec.blocks, sz, body_w, bf_w, bf_h, bf_gap)
        if tot_h <= avail_h:
            chosen_size = sz
            chosen_layout = lay
            break
    if chosen_layout is None:
        _, chosen_layout = measure_blocks(draw, spec.blocks, 17, body_w, bf_w, bf_h, bf_gap)
        chosen_size = 17

    body_font = load_font(chosen_size)
    _, glyph_h = text_wh(draw, "Йу", body_font)
    block_gap = max(8, round(chosen_size * 0.42))

    y = body_top
    for idx, (blk, lines, blk_h, line_step) in enumerate(chosen_layout):
        if idx > 0:
            y += block_gap
        if blk.kind == "butterfly":
            # Vertically align butterfly icon to the top/middle of its text block
            text_h = len(lines) * line_step - (line_step - glyph_h)
            icon_y = y + max(0, (text_h - bf_h) // 2) if text_h >= bf_h else y
            base.alpha_composite(butterfly_icon, (body_left, icon_y))
            draw = ImageDraw.Draw(base)
            text_x = body_left + bf_w + bf_gap
            text_y = y + max(0, (bf_h - text_h) // 2) if text_h < bf_h else y
            fill = CYAN
        else:
            text_x = body_left
            text_y = y
            fill = WHITE

        cy = text_y
        for line in lines:
            lb = draw.textbbox((0, 0), line, font=body_font)
            draw.text((text_x - lb[0], cy - lb[1]), line, font=body_font, fill=fill)
            cy += line_step
        y += blk_h

    # 6. Bottom-right footer: `МУХАММЕД АЛИ | xN` (exact match to jab-ru.png)
    footer_font = load_font(16)
    left_txt = "МУХАММЕД АЛИ"
    right_txt = f"x{spec.copies}"
    lw, lh = text_wh(draw, left_txt, footer_font)
    rw, rh = text_wh(draw, right_txt, footer_font)
    fx_right = 500
    fy_bot = 720
    rx = fx_right - rw
    sep_x = rx - 7
    lx = sep_x - 7 - lw
    rb = draw.textbbox((0, 0), right_txt, font=footer_font)
    lb = draw.textbbox((0, 0), left_txt, font=footer_font)
    draw.text((lx - lb[0], fy_bot - lh - lb[1]), left_txt, font=footer_font, fill=WHITE)
    draw.rectangle((sep_x, fy_bot - lh - 4, sep_x + 1, fy_bot + 3), fill=WHITE)
    draw.text((rx - rb[0], fy_bot - rh - rb[1]), right_txt, font=footer_font, fill=WHITE)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = OUT_DIR / f"{spec.slug}-ru.png"
    base.convert("RGB").save(out_path, format="PNG", optimize=True)
    return out_path


def main() -> int:
    butterfly = extract_butterfly_icon(target_w=64)
    written = []
    for spec in CARDS:
        out_path = render_card(spec, butterfly)
        written.append(out_path)
    print(f"Generated {len(written)} Muhammad Ali RU card textures in {OUT_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
