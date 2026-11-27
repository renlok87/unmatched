"""Generate Soho Review-28 re-authored playable field (1337x866 + 4K BC) and updated 8064x4536 ConceptPaste plate.

Preserves byte-for-byte:
  - docs/art-pipeline/map-kits/soho/soho.graph.json (read-only truth)
  - backend/prisma/fixtures/boards/soho.topology.json (untouched; new authored-field sha256 reported for orchestrator)
  - T_Soho_Map_GameMask_4K.png, T_Soho_Map_GameSDF_4K.png, T_Soho_Map_SpaceID_4K.png
  - ConceptPaste C0 camera (2340, -55, -90, HFOV 35, 1920x1080), rectB [-384, -216, 2688, 1512], identity homography

Upgrades:
  1. Re-authored original Victorian Soho playable field (scene-field.png -> authored-field.png -> T_Soho_Map_BC_4K.png):
     - Asymmetric lowered architectural roof districts inside the non-playable islands between graph streets:
       * West deep teal / oxidized-copper slate textile workshop cluster (two-part upper + lower west blocks)
       * Center-west weathered charcoal-slate riverside merchant house with chimney & dormers
       * Center-north compact gabled corner shop framing the diagonal warehouse passage
       * East two smaller stepped slate roofs with brick chimneys, terracotta pots, skylights & warm window hints
       * North stepped warehouse roof eaves & attic spills replacing the flat uniform brick band
     - Irregular warm amber market route along SO01 -> SO13 -> SO29 with organic window/shop light spills (no circular blobs)
     - Cool weathered granite quay around SO21 / SO28 with stone staircase, cheek walls, mooring rings, timber wharf & Thames
     - Key-light directional roof drop-shadows (+X/+Y) and weathered micro-detail surviving K2 close-ups
     - Exact same marker, zone color, divider, start diamond and edge overlay from author_mapkit_boards.py
  2. Updated 8064x4536 T_Soho_ConceptPlateB.png + 2688x1512 Anim & Water masks:
     - Synchronized painted warm/cool pools matching the updated West street shop cluster, north market & quay hardware
     - Richer wet cobblestone / granite threshold / quay stone detailing where borders meet the field
     - Preserves T4 >= 1.06 (>= 0.8) and T5 = 0.0 px (<= 6.0 px; distant painted skyline kept strictly c0_y <= 120)
"""
from __future__ import annotations

import json
import math
from hashlib import sha256
from pathlib import Path
from random import Random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from author_mapkit_boards import art as render_board_art
from build_soho_first_pass_assets import (
    CAM_DIST,
    CAM_H,
    CAM_HFOV_DEG,
    CAM_PITCH_DEG,
    CAM_W,
    CAM_YAW_DEG,
    PH_DIR,
    RECT_B,
    REPO,
    SOHO_DIR,
    SRC_H,
    SRC_W,
    cam_basis,
    hex_rgb,
    load_tile,
    smoothstep,
    tile_texture,
    value_noise_2d,
    world_to_c0,
)
from build_soho_polish_assets import (
    MASK_H,
    MASK_W,
    PLATE_H,
    PLATE_W,
    _render_skyline_layer,
    _sample_world,
    compute_t4_t5_report,
)

TEX = 4096
TOPOLOGY_PATH = REPO / "backend/prisma/fixtures/boards/soho.topology.json"
MANIFEST_PATH = Path(__file__).resolve().with_name("manifest.soho.json")

# Review-28 tuned 5 local point lights (+ 1 profile cool point = 6 total budget)
# Matches updated soho.layout.json & S08ArtBoardProfiles.json (soho-authored.conceptPaste.lights)
SOHO_LIGHTS_REVIEW28 = [
    {
        "id": "lamp-west-gate",
        "loc": [-522.0, -34.0, 96.0],
        "colorSrgb": "#FFA64B",
        "intensityCd": 56,
        "radius": 450,
        "flicker": {"amp": 0.09, "hz": 3.7},
        "animRadiusPx": 205,
    },
    {
        "id": "lamp-market-north",
        "loc": [-62.0, -346.0, 102.0],
        "colorSrgb": "#FFAA4E",
        "intensityCd": 46,
        "radius": 440,
        "flicker": {"amp": 0.10, "hz": 4.3},
        "animRadiusPx": 220,
    },
    {
        "id": "lamp-east-gate",
        "loc": [526.0, 18.0, 112.0],
        "colorSrgb": "#FFA246",
        "intensityCd": 44,
        "radius": 430,
        "flicker": {"amp": 0.09, "hz": 4.9},
        "animRadiusPx": 195,
    },
    {
        "id": "lamp-warehouse-ne",
        "loc": [365.0, -354.0, 94.0],
        "colorSrgb": "#EB8D42",
        "intensityCd": 34,
        "radius": 390,
        "flicker": {"amp": 0.08, "hz": 5.4},
        "animRadiusPx": 175,
    },
    {
        "id": "quay-cold-lamp",
        "loc": [-162.0, 352.0, 88.0],
        "colorSrgb": "#93B7DC",
        "intensityCd": 42,
        "radius": 440,
        "flicker": {"amp": 0.05, "hz": 3.1},
        "animRadiusPx": 195,
    },
]


def _draw_pitched_roof(
    canvas: Image.Image,
    shadow_layer: Image.Image,
    glow_layer: Image.Image,
    rect: tuple[int, int, int, int],
    *,
    ridge_horiz: bool = True,
    roof_lit: tuple[int, int, int] = (46, 86, 92),
    roof_dark: tuple[int, int, int] = (24, 48, 56),
    ridge_col: tuple[int, int, int] = (112, 146, 148),
    wall_col: tuple[int, int, int] = (54, 34, 30),
    trim_col: tuple[int, int, int] = (86, 82, 78),
    tile_step: int = 7,
    chimneys: list[tuple[float, float, int]] | None = None,
    skylight: tuple[float, float, float, float] | None = None,
    dormers: list[tuple[float, str]] | None = None,
    windows_south: list[tuple[float, bool]] | None = None,
    windows_north: list[tuple[float, bool]] | None = None,
    windows_west: list[tuple[float, bool]] | None = None,
    windows_east: list[tuple[float, bool]] | None = None,
    wall_drop: int = 16,
    eave_pad: int = 4,
    rng: Random | None = None,
):
    """Paint a lowered, top-down-oblique architectural roof & wall plinth with ridges, tiles, chimneys & window spills."""
    rng = rng or Random(42)
    x0, y0, x1, y1 = rect
    w, h = x1 - x0, y1 - y0
    if w <= 16 or h <= 16:
        return

    sdraw = ImageDraw.Draw(shadow_layer, "RGBA")
    # Soft directional drop shadow toward +X/+Y matching key light (-55, 30, 0)
    sdraw.rounded_rectangle(
        (x0 + 5, y0 + 6, x1 + 15, y1 + wall_drop + 12),
        radius=6,
        fill=(8, 10, 14, 150),
    )
    sdraw.rounded_rectangle(
        (x0 + 2, y0 + 3, x1 + 8, y1 + wall_drop + 6),
        radius=4,
        fill=(6, 8, 12, 120),
    )

    draw = ImageDraw.Draw(canvas, "RGBA")
    gdraw = ImageDraw.Draw(glow_layer, "RGBA")

    # Narrow brick/stone front wall skirt visible beneath the south eave (gives 2.5D architectural depth from K1)
    if wall_drop > 0:
        wy0 = y1 - 2
        wy1 = y1 + wall_drop
        draw.rectangle((x0 + 2, wy0, x1 - 2, wy1), fill=(*wall_col, 255), outline=(22, 18, 18, 240), width=1)
        # Subtle stone cornice & ground plinth band
        draw.line((x0 + 2, wy0 + 1, x1 - 2, wy0 + 1), fill=(*trim_col, 210), width=2)
        draw.line((x0 + 2, wy1 - 2, x1 - 2, wy1 - 2), fill=(36, 38, 44, 230), width=2)
        # Vertical masonry pilasters
        for px in range(x0 + 22, x1 - 16, max(28, w // 4)):
            draw.rectangle((px - 2, wy0 + 2, px + 2, wy1 - 1), fill=(wall_col[0] + 10, wall_col[1] + 8, wall_col[2] + 8, 180))

        # Recessed south-facing shop/workshop windows + warm spill onto street below
        if windows_south:
            for frac, lit in windows_south:
                wx = int(x0 + 12 + frac * (w - 24))
                ww = max(10, min(18, w // 8))
                wh = max(7, wall_drop - 5)
                wy = wy0 + 3
                draw.rectangle((wx - ww // 2 - 2, wy - 1, wx + ww // 2 + 2, wy + wh + 2), fill=(26, 22, 22, 245))
                if lit:
                    # Warm recessed mullioned glass
                    draw.rectangle((wx - ww // 2, wy, wx + ww // 2, wy + wh), fill=(228, 152, 68, 250))
                    draw.rectangle((wx - ww // 2 + 2, wy + 1, wx + ww // 2 - 2, wy + wh - 2), fill=(252, 198, 112, 245))
                    draw.line((wx, wy, wx, wy + wh), fill=(46, 30, 22, 230), width=1)
                    # Warm trapezoidal light spill onto street cobbles south of the window
                    spill_pts = [
                        (wx - ww // 2 - 1, wy1),
                        (wx + ww // 2 + 1, wy1),
                        (wx + ww + 20, wy1 + 42),
                        (wx - ww - 20, wy1 + 42),
                    ]
                    gdraw.polygon(spill_pts, fill=(238, 156, 64, 92))
                    gdraw.ellipse((wx - ww - 10, wy1 - 4, wx + ww + 10, wy1 + 26), fill=(248, 178, 82, 76))
                else:
                    draw.rectangle((wx - ww // 2, wy, wx + ww // 2, wy + wh), fill=(24, 32, 44, 245))
                # Stone sill highlight
                draw.line((wx - ww // 2 - 2, wy + wh + 1, wx + ww // 2 + 2, wy + wh + 1), fill=(*trim_col, 220), width=1)

    # Subtle side / north window spills (light sneaking from side alley facades beneath eaves)
    if windows_north:
        for frac, lit in windows_north:
            if not lit:
                continue
            wx = int(x0 + 14 + frac * (w - 28))
            gdraw.polygon([(wx - 8, y0), (wx + 8, y0), (wx + 24, y0 - 34), (wx - 24, y0 - 34)], fill=(224, 144, 58, 70))
    if windows_west:
        for frac, lit in windows_west:
            if not lit:
                continue
            wy = int(y0 + 12 + frac * (h - 24))
            gdraw.polygon([(x0, wy - 7), (x0, wy + 7), (x0 - 32, wy + 22), (x0 - 32, wy - 22)], fill=(232, 152, 62, 76))
    if windows_east:
        for frac, lit in windows_east:
            if not lit:
                continue
            wy = int(y0 + 12 + frac * (h - 24))
            gdraw.polygon([(x1, wy - 7), (x1, wy + 7), (x1 + 32, wy + 22), (x1 + 32, wy - 22)], fill=(224, 148, 64, 72))

    # Main roof body (hipped / pitched slopes with cool moonlight on NW slope, darker shadow on SE slope)
    rx0, ry0, rx1, ry1 = x0 - eave_pad, y0 - eave_pad, x1 + eave_pad, y1 + 1
    rw, rh = rx1 - rx0, ry1 - ry0

    # Roof dark gutter perimeter
    draw.rectangle((rx0 - 1, ry0 - 1, rx1 + 1, ry1 + 1), fill=(16, 20, 26, 255))

    if ridge_horiz:
        ridge_y = int(ry0 + rh * 0.48)
        hip_in = min(22, rw // 5)
        r_left = (rx0 + hip_in, ridge_y)
        r_right = (rx1 - hip_in, ridge_y)
        # North slope (catches NW cool moonlight -> brighter)
        draw.polygon([(rx0, ry0), (rx1, ry0), r_right, r_left], fill=(*roof_lit, 255))
        # South slope (in partial shadow -> darker, slightly richer)
        draw.polygon([r_left, r_right, (rx1, ry1), (rx0, ry1)], fill=(*roof_dark, 255))
        # West hip (catches NW key light -> brightest subtle bevel)
        west_col = tuple(min(255, c + 12) for c in roof_lit)
        draw.polygon([(rx0, ry0), r_left, (rx0, ry1)], fill=(*west_col, 255))
        # East hip (deep shadow side)
        east_col = tuple(max(8, c - 9) for c in roof_dark)
        draw.polygon([(rx1, ry0), (rx1, ry1), r_right], fill=(*east_col, 255))

        # Slate / shingle course lines with organic weathered tone variation
        for sy in range(ry0 + tile_step, ry1, tile_step):
            is_north = sy < ridge_y
            base_c = roof_lit if is_north else roof_dark
            shade_shift = rng.randint(-5, 5)
            line_c = (
                max(8, min(255, base_c[0] - 10 + shade_shift)),
                max(8, min(255, base_c[1] - 10 + shade_shift)),
                max(8, min(255, base_c[2] - 10 + shade_shift)),
                165,
            )
            draw.line((rx0 + 2, sy, rx1 - 2, sy), fill=line_c, width=1)
            # Subtle vertical slate joints staggered by row
            offset = (sy // tile_step % 2) * 6
            for sx in range(rx0 + 6 + offset, rx1 - 4, 12):
                draw.line((sx, sy - tile_step + 1, sx, sy), fill=(12, 16, 22, 95), width=1)

        # Ridge & hip lead-flashing caps
        for a, b in [
            ((rx0, ry0), r_left),
            ((rx0, ry1), r_left),
            ((rx1, ry0), r_right),
            ((rx1, ry1), r_right),
        ]:
            draw.line((a, b), fill=(*ridge_col, 175), width=2)
        draw.line((r_left, r_right), fill=(20, 26, 32, 220), width=5)
        draw.line((r_left, r_right), fill=(*ridge_col, 235), width=3)
    else:
        ridge_x = int(rx0 + rw * 0.48)
        hip_in = min(20, rh // 5)
        r_top = (ridge_x, ry0 + hip_in)
        r_bot = (ridge_x, ry1 - hip_in)
        # West slope (lit by NW moon)
        draw.polygon([(rx0, ry0), r_top, r_bot, (rx0, ry1)], fill=(*roof_lit, 255))
        # East slope (darker)
        draw.polygon([r_top, (rx1, ry0), (rx1, ry1), r_bot], fill=(*roof_dark, 255))
        # North hip (lit)
        north_col = tuple(min(255, c + 10) for c in roof_lit)
        draw.polygon([(rx0, ry0), (rx1, ry0), r_top], fill=(*north_col, 255))
        # South hip (shadow)
        south_col = tuple(max(8, c - 8) for c in roof_dark)
        draw.polygon([r_bot, (rx1, ry1), (rx0, ry1)], fill=(*south_col, 255))

        for sx in range(rx0 + tile_step, rx1, tile_step):
            is_west = sx < ridge_x
            base_c = roof_lit if is_west else roof_dark
            shade_shift = rng.randint(-5, 5)
            line_c = (
                max(8, min(255, base_c[0] - 10 + shade_shift)),
                max(8, min(255, base_c[1] - 10 + shade_shift)),
                max(8, min(255, base_c[2] - 10 + shade_shift)),
                165,
            )
            draw.line((sx, ry0 + 2, sx, ry1 - 2), fill=line_c, width=1)
            offset = (sx // tile_step % 2) * 6
            for sy in range(ry0 + 6 + offset, ry1 - 4, 12):
                draw.line((sx - tile_step + 1, sy, sx, sy), fill=(12, 16, 22, 95), width=1)

        for a, b in [
            ((rx0, ry0), r_top),
            ((rx1, ry0), r_top),
            ((rx0, ry1), r_bot),
            ((rx1, ry1), r_bot),
        ]:
            draw.line((a, b), fill=(*ridge_col, 175), width=2)
        draw.line((r_top, r_bot), fill=(20, 26, 32, 220), width=5)
        draw.line((r_top, r_bot), fill=(*ridge_col, 235), width=3)

    # Eave coping & subtle moonlight highlight on NW edges
    draw.line((rx0, ry0, rx1, ry0), fill=(ridge_col[0], ridge_col[1], ridge_col[2], 140), width=2)
    draw.line((rx0, ry0, rx0, ry1), fill=(ridge_col[0], ridge_col[1], ridge_col[2], 130), width=2)
    draw.line((rx0, ry1, rx1, ry1), fill=(14, 18, 24, 230), width=2)
    draw.line((rx1, ry0, rx1, ry1), fill=(14, 18, 24, 230), width=2)

    # Optional glazed roof lantern / industrial skylight (signature Victorian textile workshop detail)
    if skylight:
        fx0, fy0, fx1, fy1 = skylight
        kx0, ky0 = int(rx0 + fx0 * rw), int(ry0 + fy0 * rh)
        kx1, ky1 = int(rx0 + fx1 * rw), int(ry0 + fy1 * rh)
        draw.rectangle((kx0 - 2, ky0 - 2, kx1 + 3, ky1 + 3), fill=(16, 22, 28, 235))
        draw.rectangle((kx0, ky0, kx1, ky1), fill=(172, 118, 56, 230), outline=(88, 102, 108, 230), width=2)
        # Subtle warm interior skylight glow & mullions
        draw.rectangle((kx0 + 3, ky0 + 3, kx1 - 3, ky1 - 3), fill=(214, 148, 72, 195))
        for mx in range(kx0 + 8, kx1 - 4, 10):
            draw.line((mx, ky0, mx, ky1), fill=(32, 38, 44, 225), width=1)
        draw.line((kx0, (ky0 + ky1) // 2, kx1, (ky0 + ky1) // 2), fill=(42, 48, 54, 220), width=2)
        gdraw.ellipse((kx0 - 12, ky0 - 10, kx1 + 12, ky1 + 10), fill=(220, 145, 62, 48))

    # Optional recessed roof dormers
    if dormers:
        for frac, side in dormers:
            if side == "south":
                dx = int(rx0 + 18 + frac * (rw - 36))
                dy = ry1 - 14
                draw.rectangle((dx - 9, dy - 7, dx + 11, dy + 8), fill=(12, 16, 22, 190))
                draw.polygon([(dx - 9, dy + 3), (dx - 9, dy - 6), (dx, dy - 10), (dx + 9, dy - 6), (dx + 9, dy + 3)],
                             fill=(*roof_lit, 255), outline=(*ridge_col, 190))
                draw.rectangle((dx - 6, dy + 2, dx + 6, dy + 8), fill=(210, 138, 60, 240), outline=(30, 24, 22, 240))
                gdraw.ellipse((dx - 14, dy - 2, dx + 14, dy + 18), fill=(230, 152, 66, 52))
            elif side == "north":
                dx = int(rx0 + 18 + frac * (rw - 36))
                dy = ry0 + 10
                draw.polygon([(dx - 8, dy + 6), (dx - 8, dy - 4), (dx, dy - 8), (dx + 8, dy - 4), (dx + 8, dy + 6)],
                             fill=(*roof_dark, 255), outline=(*ridge_col, 180))

    # Brick chimney stacks with terracotta pots & directional cast shadow across roof
    if chimneys:
        for fx, fy, pots in chimneys:
            cx = int(rx0 + fx * rw)
            cy = int(ry0 + fy * rh)
            cw = max(14, pots * 7 + 4)
            ch = 11
            # Chimney shadow cast onto roof (+X/+Y)
            draw.polygon([
                (cx - cw // 2, cy + ch // 2),
                (cx + cw // 2, cy - ch // 2),
                (cx + cw // 2 + 12, cy - ch // 2 + 11),
                (cx - cw // 2 + 10, cy + ch // 2 + 11),
            ], fill=(10, 14, 18, 145))
            # Brick stack & stone coping
            draw.rectangle((cx - cw // 2, cy - ch // 2, cx + cw // 2, cy + ch // 2),
                           fill=(74, 42, 36, 255), outline=(28, 22, 22, 245), width=1)
            draw.rectangle((cx - cw // 2 - 1, cy - ch // 2 - 1, cx + cw // 2 + 1, cy - ch // 2 + 2),
                           fill=(104, 98, 94, 240))
            # Terracotta chimney pots
            for pi in range(pots):
                px = cx - cw // 2 + 4 + pi * 7
                draw.ellipse((px - 2, cy - 2, px + 3, cy + 3), fill=(134, 72, 54, 255), outline=(42, 24, 20, 245))
                draw.ellipse((px - 1, cy - 1, px + 2, cy + 2), fill=(18, 16, 18, 255))


def build_review28_scene_field() -> Path:
    """Re-author 1337x866 Victorian Soho field illustration with original rooftop districts, narrow alleys, and cool quay."""
    cobble_src = load_tile(PH_DIR / "pavement_05/textures/pavement_05_diff_2k.jpg", (256, 256))
    cobble_nor = load_tile(PH_DIR / "pavement_05/textures/pavement_05_nor_gl_2k.jpg", (256, 256))
    brick_src = load_tile(PH_DIR / "modular_factory_facade/textures/modular_factory_facade_brick_diff_1k.jpg", (224, 224))
    wood_src = load_tile(PH_DIR / "modular_wooden_pier/textures/modular_wooden_pier_planks_diff_1k.jpg", (192, 192))

    cobble = tile_texture(cobble_src, SRC_H, SRC_W)
    cobble_n = tile_texture(cobble_nor, SRC_H, SRC_W)
    brick = tile_texture(brick_src, SRC_H, SRC_W)
    wood = tile_texture(wood_src, SRC_H, SRC_W)

    yy, xx = np.mgrid[0:SRC_H, 0:SRC_W].astype(np.float32)

    nx = (cobble_n[..., 0] / 255.0) * 2.0 - 1.0
    ny = (cobble_n[..., 1] / 255.0) * 2.0 - 1.0
    cobble_shade = np.clip(0.82 + 0.28 * (nx * 0.45 - ny * 0.88), 0.50, 1.30)[..., None]

    n1 = value_noise_2d(xx, yy, 110.0, 17)
    n2 = value_noise_2d(xx, yy, 42.0, 41)
    n3 = value_noise_2d(xx, yy, 16.0, 73)
    puddle = smoothstep(0.54, 0.78, 0.62 * n1 + 0.38 * n2)

    # 1. Base rain-wet basalt cobblestone street network (#2B313B with weathered stone variation)
    cobble_lum = (0.299 * cobble[..., 0] + 0.587 * cobble[..., 1] + 0.114 * cobble[..., 2]) / 255.0
    base_street = (cobble * 0.36 + hex_rgb("#2C323D")[None, None, :] * (0.44 + 0.56 * cobble_lum[..., None])) * cobble_shade
    base_street *= (0.90 + 0.20 * n3[..., None])

    # 2. North warehouse back-lane paving (y < 235): worn dark granite & damp brick courtyard
    north_lane = 1.0 - smoothstep(208.0, 248.0, yy)
    brick_alley = (cobble * 0.28 + brick * 0.22 + hex_rgb("#312629")[None, None, :] * 0.48) * cobble_shade
    yard_seam = ((np.mod(xx, 56.0) < 2.0) | (np.mod(yy, 44.0) < 2.0)).astype(np.float32) * 0.18
    brick_alley *= (1.0 - yard_seam[..., None])

    # 3. South embankment cool stone quay (y > 625): weathered blue-slate granite slabs
    south_mask = smoothstep(615.0, 648.0, yy)
    granite_slab = (cobble * 0.24 + hex_rgb("#2C3B4E")[None, None, :] * (0.56 + 0.48 * cobble_lum[..., None])) * cobble_shade
    slab_seam = ((np.mod(xx, 72.0) < 2.4) | (np.mod(yy - 635.0, 44.0) < 2.4)).astype(np.float32) * 0.28
    granite_slab *= (1.0 - slab_seam[..., None])
    # Subtle moss/damp darkening near quay wall joints
    quay_weather = (0.86 + 0.22 * n2[..., None])
    granite_slab *= quay_weather

    img = base_street * (1.0 - north_lane[..., None]) + brick_alley * north_lane[..., None]
    img = img * (1.0 - south_mask[..., None]) + granite_slab * south_mask[..., None]

    # 4. Irregular market route paving & curbstones through SO01 -> SO13 -> SO29
    # Gently undulating street centerline so it reads like historic Soho, not a rigid ruler strip
    road_center = 432.0 + 10.0 * np.sin((xx - 120.0) / 185.0) - 6.0 * np.cos((xx - 668.0) / 120.0)
    road_half_w = 54.0 + 14.0 * np.exp(-((xx - 668.0) / 165.0) ** 2)  # widens at SO13 market crossing
    dist_road = np.abs(yy - road_center)
    on_road = 1.0 - smoothstep(road_half_w - 6.0, road_half_w + 5.0, dist_road)
    market_cobble = (cobble * 0.40 + hex_rgb("#3B3632")[None, None, :] * (0.45 + 0.50 * cobble_lum[..., None])) * cobble_shade
    img = img * (1.0 - 0.72 * on_road[..., None]) + market_cobble * (0.72 * on_road[..., None])

    # Beveled granite curbstones flanking the irregular market route
    curb_n = np.exp(-((dist_road - road_half_w) / 3.8) ** 2)
    gutter_n = np.exp(-((dist_road - (road_half_w - 6.0)) / 2.8) ** 2)
    img = img * (1.0 - 0.44 * curb_n[..., None]) + hex_rgb("#5A616E")[None, None, :] * (0.44 * curb_n[..., None])
    img *= (1.0 - 0.28 * gutter_n[..., None])

    # Subtle cart wheel ruts along the market street
    for off in (-22.0, 22.0):
        rut = np.exp(-((yy - (road_center + off)) / 5.5) ** 2) * smoothstep(70.0, 160.0, xx) * (1.0 - smoothstep(1180.0, 1270.0, xx))
        img *= (1.0 - 0.15 * rut[..., None])

    # 5. Narrow paved cross-alleys linking north alley, market route & south quay
    alley_segments = [
        ((105, 433), (139, 179), 34),   # West lane north
        ((105, 433), (120, 708), 34),   # West lane south
        ((431, 166), (425, 290), 30),   # Warehouse passage N
        ((425, 290), (522, 422), 30),   # Warehouse passage S
        ((582, 146), (668, 440), 32),   # Central diagonal lane
        ((877, 163), (909, 293), 30),   # Iron passage N
        ((909, 293), (816, 421), 30),   # Iron passage S
        ((377, 445), (392, 700), 30),   # West quay access
        ((961, 444), (940, 696), 30),   # East quay access
        ((1180, 174), (1232, 433), 34), # East lane north
        ((1232, 433), (1213, 706), 34), # East lane south
    ]
    alley_mask = np.zeros((SRC_H, SRC_W), dtype=np.float32)
    for (ax, ay), (bx, by), aw in alley_segments:
        vx, vy = bx - ax, by - ay
        l2 = max(1.0, vx * vx + vy * vy)
        t = np.clip(((xx - ax) * vx + (yy - ay) * vy) / l2, 0.0, 1.0)
        d = np.hypot(xx - (ax + t * vx), yy - (ay + t * vy))
        alley_mask = np.maximum(alley_mask, 1.0 - smoothstep(aw - 4.0, aw + 4.0, d))
    # Slightly lighter damp basalt in alleys so paths read clearly from K1
    alley_col = (cobble * 0.36 + hex_rgb("#393F4B")[None, None, :] * (0.48 + 0.50 * cobble_lum[..., None])) * cobble_shade
    img = img * (1.0 - 0.55 * alley_mask[..., None]) + alley_col * (0.55 * alley_mask[..., None])

    # 6. Stone quay staircase around SO28 (670, 568), connecting market (y~495) to quay (y~650)
    stair_x = (xx >= 596.0) & (xx <= 744.0)
    stair_y = (yy >= 496.0) & (yy <= 646.0)
    stair_mask = (stair_x & stair_y).astype(np.float32)
    step_phase = np.mod(yy - 496.0, 14.0)
    step_riser = (step_phase < 3.2).astype(np.float32)
    step_highlight = ((step_phase >= 3.2) & (step_phase < 5.6)).astype(np.float32)
    stair_col = (
        hex_rgb("#424F60")[None, None, :] * (0.82 + 0.28 * cobble_lum[..., None])
        - 26.0 * step_riser[..., None]
        + 22.0 * step_highlight[..., None]
    )
    cheek = ((np.abs(xx - 601.0) < 9.5) | (np.abs(xx - 739.0) < 9.5)) & stair_y
    stair_col = np.where(cheek[..., None], hex_rgb("#536072")[None, None, :] * (0.82 + 0.24 * cobble_lum[..., None]), stair_col)
    img = img * (1.0 - stair_mask[..., None]) + stair_col * stair_mask[..., None]

    # 7. Wooden wharf decking starting at SO21 (666, 706) down to South edge y=866
    wharf_mask = ((xx >= 582.0) & (xx <= 750.0) & (yy >= 654.0)).astype(np.float32)
    plank_gap = (np.mod(yy - 654.0, 16.0) < 2.2).astype(np.float32)
    wharf_col = (wood * 0.46 + hex_rgb("#3E3228")[None, None, :] * 0.36) * (1.0 - 0.46 * plank_gap[..., None])
    beam = ((np.abs(xx - 588.0) < 7.5) | (np.abs(xx - 744.0) < 7.5)) & (yy >= 654.0)
    wharf_col = np.where(beam[..., None], hex_rgb("#2C241E")[None, None, :], wharf_col)
    img = img * (1.0 - wharf_mask[..., None]) + wharf_col * wharf_mask[..., None]

    # 8. Thames river water strip along South border (y > 784, outside wharf)
    water_edge = 784.0 + 3.5 * np.sin(xx * 0.022)
    water_mask = smoothstep(water_edge - 4.0, water_edge + 5.0, yy) * (1.0 - wharf_mask)
    ripple = 0.5 + 0.5 * np.sin(yy * 0.48 + 3.2 * value_noise_2d(xx, yy, 26.0, 99))
    glint = smoothstep(0.62, 0.90, ripple * (0.7 + 0.3 * n2))
    water_col = (
        hex_rgb("#131F2E")[None, None, :] * (0.82 + 0.28 * ripple[..., None])
        + hex_rgb("#68819E")[None, None, :] * (0.32 * glint[..., None])
    )
    coping = np.exp(-((yy - (water_edge - 6.0)) / 5.5) ** 2) * (1.0 - wharf_mask)
    img = img * (1.0 - coping[..., None]) + hex_rgb("#5A6E86")[None, None, :] * (0.82 * coping[..., None])
    img = img * (1.0 - water_mask[..., None]) + water_col * water_mask[..., None]

    # ---- Paint Original Asymmetric Lowered Rooftop Districts (strictly in non-playable islands!) ----
    base_pil = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), mode="RGB").convert("RGBA")
    roof_layer = Image.new("RGBA", (SRC_W, SRC_H), (0, 0, 0, 0))
    shadow_layer = Image.new("RGBA", (SRC_W, SRC_H), (0, 0, 0, 0))
    glow_layer = Image.new("RGBA", (SRC_W, SRC_H), (0, 0, 0, 0))
    rng = Random(20261128)

    # A. WEST TEXTILE DISTRICT: original deep teal / oxidized-copper slate roof cluster
    #    1) Upper West Textile Mill (between SO01-SO02, Row 0, SO26, SO10-SO11)
    _draw_pitched_roof(
        roof_layer, shadow_layer, glow_layer,
        (178, 224, 344, 342),
        ridge_horiz=True,
        roof_lit=(42, 92, 96),
        roof_dark=(22, 54, 60),
        ridge_col=(118, 162, 158),
        wall_col=(56, 36, 32),
        trim_col=(96, 94, 88),
        tile_step=6,
        chimneys=[(0.18, 0.28, 3), (0.82, 0.30, 2)],
        skylight=(0.30, 0.16, 0.68, 0.42),
        dormers=[(0.25, "south"), (0.72, "south")],
        windows_south=[(0.16, True), (0.48, True), (0.80, False)],
        windows_west=[(0.40, True), (0.75, True)],
        windows_north=[(0.35, False), (0.70, True)],
        wall_drop=17,
        rng=rng,
    )
    #    2) Asymmetric West Textile Wing Annex stepping into the upper courtyard
    _draw_pitched_roof(
        roof_layer, shadow_layer, glow_layer,
        (292, 240, 362, 336),
        ridge_horiz=False,
        roof_lit=(36, 78, 86),
        roof_dark=(19, 45, 52),
        ridge_col=(104, 146, 144),
        wall_col=(50, 34, 30),
        tile_step=6,
        chimneys=[(0.52, 0.22, 2)],
        windows_south=[(0.50, True)],
        wall_drop=14,
        rng=rng,
    )
    #    3) Lower West Oxidized-Teal Dye-House & Drapery Row (between SO01-SO17, SO10-SO11, SO11-SO19, SO18)
    _draw_pitched_roof(
        roof_layer, shadow_layer, glow_layer,
        (158, 502, 334, 628),
        ridge_horiz=True,
        roof_lit=(46, 96, 94),
        roof_dark=(24, 56, 58),
        ridge_col=(122, 166, 156),
        wall_col=(62, 38, 32),
        trim_col=(102, 96, 88),
        tile_step=6,
        chimneys=[(0.22, 0.25, 3), (0.78, 0.65, 2)],
        skylight=(0.36, 0.18, 0.72, 0.44),
        dormers=[(0.28, "south"), (0.68, "south")],
        windows_south=[(0.20, True), (0.54, True), (0.84, True)],
        windows_north=[(0.30, True), (0.72, True)],
        windows_west=[(0.35, True), (0.72, False)],
        wall_drop=18,
        rng=rng,
    )
    #    4) Smaller West Corner Lean-To Roof (breaks rectangular symmetry!)
    _draw_pitched_roof(
        roof_layer, shadow_layer, glow_layer,
        (146, 536, 204, 620),
        ridge_horiz=False,
        roof_lit=(54, 102, 98),
        roof_dark=(28, 60, 62),
        ridge_col=(126, 168, 158),
        wall_col=(58, 36, 30),
        tile_step=5,
        windows_west=[(0.50, True)],
        wall_drop=12,
        rng=rng,
    )

    # B. CENTER-NORTH COMPACT SHOP ROOF (between SO04-SO26-SO12 and SO05-SO13)
    _draw_pitched_roof(
        roof_layer, shadow_layer, glow_layer,
        (488, 224, 578, 342),
        ridge_horiz=False,
        roof_lit=(52, 58, 72),
        roof_dark=(30, 35, 45),
        ridge_col=(106, 114, 126),
        wall_col=(64, 38, 32),
        tile_step=6,
        chimneys=[(0.50, 0.25, 2)],
        windows_south=[(0.45, True)],
        windows_east=[(0.55, True)],
        wall_drop=14,
        rng=rng,
    )

    # C. CENTER-WEST RIVERSIDE MERCHANT HOUSE (between SO11-SO19 and SO28 quay stair)
    _draw_pitched_roof(
        roof_layer, shadow_layer, glow_layer,
        (434, 502, 574, 622),
        ridge_horiz=True,
        roof_lit=(56, 62, 76),
        roof_dark=(31, 36, 48),
        ridge_col=(114, 122, 134),
        wall_col=(68, 42, 34),
        tile_step=6,
        chimneys=[(0.78, 0.30, 3)],
        dormers=[(0.32, "south")],
        windows_south=[(0.25, True), (0.68, True)],
        windows_north=[(0.48, True)],
        windows_east=[(0.50, True)],
        wall_drop=16,
        rng=rng,
    )

    # D. EAST DISTRICT — TWO SMALLER DISTINCT SLATE ROOFS WITH CHIMNEYS & WINDOW HINTS
    #    1) East-Center Upper Slate Roof (between SO05-SO13, SO06-SO07, SO27-SO14)
    _draw_pitched_roof(
        roof_layer, shadow_layer, glow_layer,
        (694, 222, 838, 340),
        ridge_horiz=True,
        roof_lit=(58, 66, 82),
        roof_dark=(33, 39, 52),
        ridge_col=(118, 126, 140),
        wall_col=(62, 38, 33),
        tile_step=6,
        chimneys=[(0.24, 0.28, 2), (0.80, 0.68, 2)],
        skylight=(0.42, 0.20, 0.72, 0.44),
        dormers=[(0.35, "south")],
        windows_south=[(0.22, True), (0.62, True), (0.86, False)],
        windows_west=[(0.50, True)],
        wall_drop=16,
        rng=rng,
    )
    #    2) Far-East Upper Stepped Slate Roof (between SO27-SO14, SO08-SO09, SO15-SO16)
    _draw_pitched_roof(
        roof_layer, shadow_layer, glow_layer,
        (986, 226, 1146, 346),
        ridge_horiz=False,
        roof_lit=(50, 60, 74),
        roof_dark=(28, 35, 46),
        ridge_col=(108, 118, 132),
        wall_col=(58, 36, 32),
        tile_step=6,
        chimneys=[(0.28, 0.30, 3), (0.74, 0.72, 2)],
        dormers=[(0.50, "south")],
        windows_south=[(0.25, True), (0.70, True)],
        windows_east=[(0.42, True)],
        wall_drop=15,
        rng=rng,
    )
    #    3) East-Center Lower Customs House Slate Roof (between SO28 quay stair and SO15-SO23)
    _draw_pitched_roof(
        roof_layer, shadow_layer, glow_layer,
        (764, 504, 898, 616),
        ridge_horiz=True,
        roof_lit=(54, 62, 78),
        roof_dark=(30, 36, 48),
        ridge_col=(112, 122, 136),
        wall_col=(60, 38, 34),
        tile_step=6,
        chimneys=[(0.24, 0.26, 2)],
        dormers=[(0.62, "south")],
        windows_south=[(0.30, True), (0.74, False)],
        windows_north=[(0.50, True)],
        windows_west=[(0.48, True)],
        wall_drop=15,
        rng=rng,
    )
    #    4) Far-East Lower Slate Tenement Roof (between SO15-SO23 and SO29-SO25)
    _draw_pitched_roof(
        roof_layer, shadow_layer, glow_layer,
        (1002, 502, 1166, 624),
        ridge_horiz=True,
        roof_lit=(48, 56, 70),
        roof_dark=(26, 32, 42),
        ridge_col=(106, 116, 130),
        wall_col=(56, 34, 30),
        tile_step=6,
        chimneys=[(0.76, 0.28, 3)],
        skylight=(0.24, 0.22, 0.54, 0.44),
        windows_south=[(0.22, False), (0.56, True), (0.82, True)],
        windows_north=[(0.40, True)],
        windows_east=[(0.50, True)],
        wall_drop=16,
        rng=rng,
    )

    # E. NORTH EDGE STEPPED WAREHOUSE EAVES (y = 0..84, replacing uniform flat brick wall with varied eaves & window spills!)
    north_eaves = [
        ((12, -12, 230, 74), (44, 56, 70), (24, 32, 42), [(0.35, True), (0.76, False)], [(0.25, 0.58, 2)]),
        ((244, -12, 496, 80), (54, 48, 56), (32, 28, 36), [(0.20, True), (0.52, False), (0.82, True)], [(0.68, 0.55, 3)]),
        ((514, -12, 796, 72), (46, 54, 66), (26, 32, 42), [(0.26, True), (0.58, True), (0.84, True)], [(0.38, 0.52, 2)]),
        ((812, -12, 1084, 78), (52, 58, 72), (30, 34, 44), [(0.24, False), (0.56, True), (0.84, True)], [(0.74, 0.56, 2)]),
        ((1100, -12, 1326, 72), (44, 52, 64), (24, 30, 40), [(0.34, True), (0.72, False)], [(0.52, 0.52, 2)]),
    ]
    for rect_n, rl, rd, wins, chims in north_eaves:
        _draw_pitched_roof(
            roof_layer, shadow_layer, glow_layer,
            rect_n,
            ridge_horiz=True,
            roof_lit=rl,
            roof_dark=rd,
            ridge_col=(104, 112, 124),
            wall_col=(58, 34, 30),
            tile_step=6,
            chimneys=chims,
            windows_south=wins,
            wall_drop=14,
            eave_pad=2,
            rng=rng,
        )

    # Composite soft shadows -> organic warm/cool street light -> lowered rooftops -> subtle top glow
    shadow_blur = shadow_layer.filter(ImageFilter.GaussianBlur(radius=4.5))
    glow_blur = glow_layer.filter(ImageFilter.GaussianBlur(radius=11.0))

    comp = Image.alpha_composite(base_pil, shadow_blur)
    comp = Image.alpha_composite(comp, roof_layer)

    # Convert back to float32 RGB to apply organic, non-circular atmospheric lighting & rain puddles
    arr = np.asarray(comp.convert("RGB"), dtype=np.float32)
    glow_arr = np.asarray(glow_blur, dtype=np.float32)
    glow_a = glow_arr[..., 3:4] / 255.0
    # Warm window spill shines brightest on wet puddles in the streets!
    arr = arr + glow_arr[..., :3] * glow_a * (0.48 + 0.38 * puddle[..., None])

    # Organic elongated amber market wash along SO01 -> SO13 -> SO29 (irregular, following the street curve — NO round circles!)
    warm_amber = hex_rgb("#E5A64A")
    warm_soft = hex_rgb("#C97D3B")
    cool_quay = hex_rgb("#6886AC")

    # Elongated street-hugging warm market wash centered softly on SO13 & flanking street thresholds
    street_ribbon = (
        np.exp(-((yy - road_center) / 68.0) ** 2)
        * (0.48 + 0.52 * np.exp(-((xx - 668.0) / 280.0) ** 2))
        * (0.75 + 0.35 * n1)
    )
    # Soft west-street and east-gate entry warmth (entering from external gas lamps outside the frame!)
    west_entry = np.exp(-((xx - 45.0) / 145.0) ** 2 - ((yy - 432.0) / 108.0) ** 2) * (0.82 + 0.32 * n2)
    east_entry = np.exp(-((xx - 1295.0) / 145.0) ** 2 - ((yy - 432.0) / 108.0) ** 2) * (0.82 + 0.32 * n2)
    # North market stall awning spill near SO05/SO06
    north_market = np.exp(-((xx - 650.0) / 195.0) ** 2 - ((yy - 110.0) / 115.0) ** 2) * (0.80 + 0.30 * n2)

    # Mask roof interiors so warm street pools land primarily on the streets & eaves, NOT bleaching the slate roofs!
    roof_alpha = np.asarray(roof_layer.getchannel("A"), dtype=np.float32) / 255.0
    street_open = 1.0 - 0.78 * roof_alpha

    arr += warm_amber[None, None, :] * ((0.22 * street_ribbon + 0.24 * west_entry + 0.22 * east_entry) * street_open * (0.85 + 0.45 * puddle))[..., None]
    arr += warm_soft[None, None, :] * (0.20 * north_market * street_open * (0.85 + 0.35 * puddle))[..., None]

    # Cool moonlit slate rim along quay (SO21 / SO28 / waterfront)
    quay_cool = smoothstep(565.0, 695.0, yy) * (0.78 + 0.36 * puddle) * street_open
    arr += cool_quay[None, None, :] * (0.20 * quay_cool)[..., None]

    # Subtle overall vignette so board edges nestle smoothly into the wooden frame
    vx = (xx - SRC_W * 0.5) / (SRC_W * 0.56)
    vy = (yy - SRC_H * 0.48) / (SRC_H * 0.60)
    vig = 1.0 - 0.14 * np.clip(vx * vx * 0.42 + vy * vy * 0.68, 0.0, 1.0)
    arr = np.clip(arr * vig[..., None], 0.0, 255.0).astype(np.uint8)

    # Crisp micro-details in PIL (iron street grates, stair handrails, quay mooring rings, wharf iron cleats)
    pil = Image.fromarray(arr, mode="RGB")
    draw = ImageDraw.Draw(pil, "RGBA")

    # Cast-iron gutter grates along narrow street curbs
    for gx, gy in [(352, 378), (602, 368), (748, 368), (978, 378), (446, 488), (888, 488)]:
        draw.rectangle((gx - 11, gy - 5, gx + 11, gy + 5), fill=(20, 24, 30, 220), outline=(80, 90, 104, 185))
        for dx in range(-8, 9, 4):
            draw.line((gx + dx, gy - 4, gx + dx, gy + 4), fill=(10, 12, 16, 225), width=1)

    # Iron handrails & granite bollards along SO28 quay staircase
    for hx in (604, 736):
        draw.line((hx, 504, hx, 642), fill=(26, 32, 40, 230), width=3)
        draw.line((hx - 1, 504, hx - 1, 642), fill=(96, 114, 134, 160), width=1)
        for by in (506, 574, 640):
            draw.ellipse((hx - 4, by - 4, hx + 4, by + 4), fill=(32, 38, 46, 240), outline=(108, 126, 146, 190))

    # Iron quay mooring rings & granite curb bollards along waterfront coping
    for rx in (198, 330, 476, 868, 1012, 1148):
        draw.ellipse((rx - 6, 774, rx + 6, 786), outline=(102, 118, 136, 195), width=2)
        draw.ellipse((rx - 3, 771, rx + 3, 777), fill=(42, 48, 58, 235))

    # Wharf timber iron bollards
    for bx, by in [(594, 766), (738, 766), (594, 838), (738, 838)]:
        draw.ellipse((bx - 7, by - 7, bx + 7, by + 7), fill=(28, 34, 42, 235), outline=(102, 120, 142, 190), width=2)

    out_path = SOHO_DIR / "scene-field.png"
    SOHO_DIR.mkdir(parents=True, exist_ok=True)
    pil.save(out_path)
    return out_path


def compile_review28_field_and_bc() -> dict:
    """Render scene-field.png, composite exact markers -> authored-field.png + 4K BC, update manifest.soho.json only."""
    scene_path = build_review28_scene_field()
    topo = json.loads(TOPOLOGY_PATH.read_text(encoding="utf-8"))

    # Reuse the EXACT marker/zone/outline/wear drawing function from author_mapkit_boards.py
    authored_img, _vec = render_board_art("soho", topo, technical=False, markers_only=False)

    authored_path = SOHO_DIR / "authored-field.png"
    authored_img.save(authored_path)
    thumb_path = SOHO_DIR / "authored-thumb.png"
    authored_img.resize((384, 249), Image.Resampling.LANCZOS).save(thumb_path)

    # Upscale to 4096x4096 with Lanczos + crisp subtle unsharp mask so K2 roof ridges, tiles & stone survive magnification
    bc_img = authored_img.resize((TEX, TEX), Image.Resampling.LANCZOS)
    bc_img = bc_img.filter(ImageFilter.UnsharpMask(radius=1.6, percent=55, threshold=2))
    bc_path = SOHO_DIR / "T_Soho_Map_BC_4K.png"
    bc_img.save(bc_path)

    # Update ONLY inputs.image and outputs.bc in manifest.soho.json (mask/sdf/id remain untouched & verified!)
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    authored_sha = sha256(authored_path.read_bytes()).hexdigest()
    bc_sha = sha256(bc_path.read_bytes()).hexdigest()
    bc_bytes = bc_path.stat().st_size

    manifest["inputs"]["image"] = {
        "image": "scraped-data/derived/maps/soho/authored-field.png",
        "sha256": authored_sha,
        "size": [SRC_W, SRC_H],
        "provenance": {"kind": "authored", "pass": "review-2026-11-28"},
    }
    manifest["outputs"]["bc"] = {
        "path": "scraped-data/derived/maps/soho/T_Soho_Map_BC_4K.png",
        "sha256": bc_sha,
        "bytes": bc_bytes,
        "width": TEX,
        "height": TEX,
        "format": "PNG RGB8 sRGB",
    }
    MANIFEST_PATH.write_text(json.dumps(manifest, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")

    # Verify untouched gameplay layers still match manifest hashes byte-for-byte
    preserved = {}
    for layer in ("mask", "sdf", "id"):
        lp = REPO / manifest["outputs"][layer]["path"]
        got = sha256(lp.read_bytes()).hexdigest()
        exp = manifest["outputs"][layer]["sha256"]
        if got != exp:
            raise RuntimeError(f"Gameplay layer {layer} sha256 mismatch: {got} != {exp}")
        preserved[layer] = got

    return {
        "sceneField": {"path": str(scene_path.relative_to(REPO).as_posix()), "sha256": sha256(scene_path.read_bytes()).hexdigest()},
        "authoredField": {"path": str(authored_path.relative_to(REPO).as_posix()), "sha256": authored_sha, "size": [SRC_W, SRC_H]},
        "authoredThumb": {"path": str(thumb_path.relative_to(REPO).as_posix()), "sha256": sha256(thumb_path.read_bytes()).hexdigest()},
        "bc4k": {"path": str(bc_path.relative_to(REPO).as_posix()), "sha256": bc_sha, "bytes": bc_bytes, "size": [TEX, TEX]},
        "preservedGameplayLayers": preserved,
    }


def _shade_ground_review28(
    wx: np.ndarray,
    wy: np.ndarray,
    cobble_src: np.ndarray,
    brick_src: np.ndarray,
    wood_src: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Shade flat surround (Z=-6) with enriched West shop threshold, East lane, stone quay, and synchronized pools."""
    cobble_w = _sample_world(cobble_src, wx, wy, 150.0)
    brick_w = _sample_world(brick_src, wx, wy, 165.0)
    wood_w = _sample_world(wood_src, wx, wy, 112.0)

    cobble_luma = (0.299 * cobble_w[..., 0] + 0.587 * cobble_w[..., 1] + 0.114 * cobble_w[..., 2]) / 255.0
    n_large = value_noise_2d(wx, wy, 210.0, 23)
    n_med = value_noise_2d(wx, wy, 72.0, 59)
    n_fine = value_noise_2d(wx, wy, 20.0, 83)
    wet_puddle = smoothstep(0.50, 0.76, 0.64 * n_large + 0.36 * n_med)

    # 1. Wet Victorian basalt cobblestone street (#242A36)
    street = cobble_w * 0.30 + hex_rgb("#252B37")[None, None, :] * (0.42 + 0.54 * cobble_luma[..., None])
    street *= (0.92 + 0.16 * n_fine[..., None])

    abs_x = np.abs(wx)
    # 2. Grounded granite sidewalks, flagstones & beveled curbstones along West/East flanks
    flank_pave = (
        smoothstep(474.0, 484.0, abs_x)
        * (1.0 - smoothstep(612.0, 632.0, abs_x))
        * smoothstep(-425.0, -395.0, wy)
        * (1.0 - smoothstep(366.0, 384.0, wy))
    )
    slab_seam = ((np.mod(wx, 42.0) < 2.2) | (np.mod(wy, 52.0) < 2.2)).astype(np.float32) * 0.26
    sidewalk_col = (cobble_w * 0.22 + hex_rgb("#333B49")[None, None, :] * (0.54 + 0.44 * cobble_luma[..., None]))
    sidewalk_col *= (1.0 - slab_seam[..., None])

    # West street shop threshold warm granite steps & textile awning apron (wx in [-605..-485], wy in [-155..+145])
    west_shop_apron = (
        smoothstep(-610.0, -592.0, wx)
        * (1.0 - smoothstep(-486.0, -476.0, wx))
        * smoothstep(-165.0, -140.0, wy)
        * (1.0 - smoothstep(135.0, 160.0, wy))
    )
    shop_flag_seam = ((np.mod(wx, 34.0) < 2.0) | (np.mod(wy, 34.0) < 2.0)).astype(np.float32) * 0.22
    west_apron_col = (cobble_w * 0.24 + hex_rgb("#3D393A")[None, None, :] * (0.54 + 0.44 * cobble_luma[..., None])) * (1.0 - shop_flag_seam[..., None])

    curb_edge = np.exp(-((abs_x - 484.0) / 4.2) ** 2) * smoothstep(-390.0, -365.0, wy) * (1.0 - smoothstep(360.0, 376.0, wy))
    gutter_line = np.exp(-((abs_x - 474.0) / 3.2) ** 2) * smoothstep(-390.0, -365.0, wy) * (1.0 - smoothstep(360.0, 376.0, wy))

    road_cross = smoothstep(468.0, 488.0, abs_x) * np.exp(-((wy + 2.0) / 70.0) ** 2)
    wall_plinth = (
        smoothstep(514.0, 522.0, abs_x)
        * (1.0 - smoothstep(582.0, 594.0, abs_x))
        * (1.0 - np.exp(-((wy + 2.0) / 72.0) ** 2))
        * smoothstep(-410.0, -385.0, wy)
        * (1.0 - smoothstep(355.0, 375.0, wy))
    )

    img = street * (1.0 - 0.86 * flank_pave[..., None]) + sidewalk_col * (0.86 * flank_pave[..., None])
    img = img * (1.0 - 0.55 * west_shop_apron[..., None]) + west_apron_col * (0.55 * west_shop_apron[..., None])
    img = img * (1.0 - 0.48 * road_cross[..., None]) + (street * 0.94) * (0.48 * road_cross[..., None])
    img *= (1.0 - 0.24 * wall_plinth[..., None])
    img = img * (1.0 - 0.52 * curb_edge[..., None]) + hex_rgb("#566174")[None, None, :] * (0.52 * curb_edge[..., None])
    img *= (1.0 - 0.36 * gutter_line[..., None])

    # North market & warehouse stone courtyard (wy in [-465..-310])
    north_yard = smoothstep(-470.0, -430.0, wy) * (1.0 - smoothstep(-322.0, -306.0, wy)) * (1.0 - smoothstep(615.0, 685.0, abs_x))
    ny_seam = ((np.mod(wx, 54.0) < 2.2) | (np.mod(wy, 46.0) < 2.2)).astype(np.float32) * 0.22
    ny_col = (brick_w * 0.16 + cobble_w * 0.24 + hex_rgb("#302B31")[None, None, :] * 0.56) * (1.0 - ny_seam[..., None])
    img = img * (1.0 - 0.80 * north_yard[..., None]) + ny_col * (0.80 * north_yard[..., None])
    north_curb = np.exp(-((wy + 330.0) / 4.5) ** 2) * (1.0 - smoothstep(560.0, 620.0, abs_x))
    img = img * (1.0 - 0.44 * north_curb[..., None]) + hex_rgb("#4F5666")[None, None, :] * (0.44 * north_curb[..., None])

    # Far north warehouse backdrop base & deep Victorian night sky
    north_roof_mask = 1.0 - smoothstep(-475.0, -415.0, wy)
    brick_band = smoothstep(-580.0, -445.0, wy) * (1.0 - smoothstep(-435.0, -410.0, wy))
    north_col = hex_rgb("#182130")[None, None, :] * (0.85 + 0.22 * n_large[..., None])
    north_col = (
        north_col * (1.0 - 0.58 * brick_band[..., None])
        + (brick_w * 0.24 + hex_rgb("#482823")[None, None, :] * 0.44) * (0.58 * brick_band[..., None])
    )
    sky_fog_mask = 1.0 - smoothstep(-940.0, -540.0, wy)
    skyline_bg = (
        hex_rgb("#0F1522")[None, None, :] * (0.85 + 0.20 * n_large[..., None])
        + hex_rgb("#243349")[None, None, :] * (0.30 * n_med[..., None])
    )
    img = img * (1.0 - north_roof_mask[..., None]) + north_col * north_roof_mask[..., None]
    img = img * (1.0 - sky_fog_mask[..., None]) + skyline_bg * sky_fog_mask[..., None]

    # South embankment granite quay promenade (wy in 310..382) with crisp coursed ashlar slabs
    quay_wall = smoothstep(308.0, 322.0, wy) * (1.0 - smoothstep(370.0, 386.0, wy))
    quay_seam = ((np.mod(wx, 56.0) < 2.4) | (np.mod(wy - 310.0, 30.0) < 2.4)).astype(np.float32) * 0.26
    granite = (cobble_w * 0.22 + hex_rgb("#314055")[None, None, :] * (0.56 + 0.44 * cobble_luma[..., None])) * (1.0 - quay_seam[..., None])
    img = img * (1.0 - quay_wall[..., None]) + granite * quay_wall[..., None]

    wharf_mask = ((abs_x < 78.0) & (wy >= 306.0) & (wy <= 452.0)).astype(np.float32)
    plank_seam = (np.mod(wy - 306.0, 14.0) < 1.8).astype(np.float32) * 0.36
    wharf_col = (wood_w * 0.38 + hex_rgb("#332922")[None, None, :] * 0.36) * (1.0 - plank_seam[..., None])
    img = img * (1.0 - wharf_mask[..., None]) + wharf_col * wharf_mask[..., None]

    # Dark rain-rippled Thames River (wy > 372)
    water_raw = smoothstep(368.0, 384.0, wy) * (1.0 - wharf_mask)
    n_water_1 = value_noise_2d(wx * 0.55, wy * 1.9, 44.0, 131)
    n_water_2 = value_noise_2d(wx * 1.1, wy * 3.4, 24.0, 211)
    rip = 0.55 * n_water_1 + 0.45 * n_water_2
    glint = smoothstep(0.56, 0.85, rip)
    thames = (
        hex_rgb("#0F1A2A")[None, None, :] * (0.78 + 0.32 * rip[..., None])
        + hex_rgb("#68809E")[None, None, :] * (0.44 * glint[..., None])
    )
    coping = np.exp(-((wy - 374.0) / 6.5) ** 2) * (1.0 - wharf_mask)
    img = img * (1.0 - water_raw[..., None]) + thames * water_raw[..., None]
    img = img * (1.0 - 0.72 * coping[..., None]) + hex_rgb("#586C86")[None, None, :] * (0.72 * coping[..., None])

    # Synchronized painted wet ground pools under the 5 lights (NO painted lamp heads!)
    anim_r_pool = np.zeros_like(wx, dtype=np.float32)
    for light in SOHO_LIGHTS_REVIEW28:
        lx, ly, _ = light["loc"]
        col = hex_rgb(light["colorSrgb"])
        r_uu = light["radius"] * 0.58
        d2 = ((wx - lx) / r_uu) ** 2 + ((wy - ly) / (r_uu * 0.86)) ** 2
        pool = np.exp(-d2 * 1.48) * (0.80 + 0.50 * wet_puddle)
        if ly > 200.0:
            refl = np.exp(-((wx - lx) / 145.0) ** 2 - ((wy - 510.0) / 195.0) ** 2) * water_raw * (0.72 + 0.58 * glint)
            pool = np.maximum(pool, refl * 0.86)
        strength = 0.46 if light["id"] in ("lamp-west-gate", "lamp-market-north") else (0.42 if light["id"] != "quay-cold-lamp" else 0.38)
        img += col[None, None, :] * (strength * pool[..., None])
        anim_r_pool = np.maximum(anim_r_pool, np.clip(pool * 1.38, 0.0, 1.0))

    # Subtle secondary warm shop-window spill on West street sidewalk (around new west shop cluster at wx~-575, wy~-70..+65)
    west_win_spill = np.exp(-((wx + 540.0) / 88.0) ** 2 - ((wy + 5.0) / 135.0) ** 2) * (0.78 + 0.45 * wet_puddle)
    img += hex_rgb("#EA9E48")[None, None, :] * (0.28 * west_win_spill[..., None])
    anim_r_pool = np.maximum(anim_r_pool, np.clip(west_win_spill * 0.75, 0.0, 1.0))

    # Outer radial night mist falloff
    rad = np.sqrt((wx / 1440.0) ** 2 + ((wy + 80.0) / 1090.0) ** 2)
    outer_fog = smoothstep(0.66, 1.28, rad)
    night_mist_col = hex_rgb("#131C2B")
    img = img * (1.0 - 0.66 * outer_fog[..., None]) + night_mist_col[None, None, :] * (0.66 * outer_fog[..., None])

    return img, water_raw, wet_puddle, sky_fog_mask, anim_r_pool


def build_review28_paste_plates() -> dict:
    """Render native 8064x4536 T_Soho_ConceptPlateB.png + 2688x1512 Anim & Water masks."""
    pos, right, up, fwd, tan_h, tan_v = cam_basis()
    x0, y0, rw, rh = RECT_B

    cobble_src = load_tile(PH_DIR / "pavement_05/textures/pavement_05_diff_2k.jpg", (512, 512))
    brick_src = load_tile(PH_DIR / "modular_factory_facade/textures/modular_factory_facade_brick_diff_1k.jpg", (512, 512))
    wood_src = load_tile(PH_DIR / "modular_wooden_pier/textures/modular_wooden_pier_planks_diff_1k.jpg", (512, 512))

    sky_1x_rgba, sky_anim_r_1x = _render_skyline_layer(MASK_W, MASK_H)
    sky_3x_top_h = 1050
    sky_top_pil = Image.fromarray(sky_1x_rgba[:350], mode="RGBA").resize((PLATE_W, sky_3x_top_h), Image.Resampling.LANCZOS)
    sky_top_rgba = np.asarray(sky_top_pil, dtype=np.float32)

    plate_rgba = np.empty((PLATE_H, PLATE_W, 4), dtype=np.uint8)
    plate_rgba[..., 3] = 255
    u_3x = (np.arange(PLATE_W, dtype=np.float64) + 0.5) / PLATE_W
    c0x_3x = x0 + u_3x[None, :] * rw
    sx_3x = (c0x_3x / CAM_W * 2.0 - 1.0) * tan_h

    chunk_rows = 252
    for r0 in range(0, PLATE_H, chunk_rows):
        r1 = min(PLATE_H, r0 + chunk_rows)
        v_3x = (np.arange(r0, r1, dtype=np.float64) + 0.5) / PLATE_H
        c0y_3x = y0 + v_3x[:, None] * rh
        sy_3x = (1.0 - c0y_3x / CAM_H * 2.0) * tan_v

        dx = fwd[0] + right[0] * sx_3x + up[0] * sy_3x
        dy = fwd[1] + right[1] * sx_3x + up[1] * sy_3x
        dz = fwd[2] + right[2] * sx_3x + up[2] * sy_3x
        t = (-6.0 - pos[2]) / np.minimum(dz, -1e-4)
        wx = (pos[0] + t * dx).astype(np.float32)
        wy = (pos[1] + t * dy).astype(np.float32)

        img, _, _, _, _ = _shade_ground_review28(wx, wy, cobble_src, brick_src, wood_src)

        if r0 < sky_3x_top_h:
            sr1 = min(r1, sky_3x_top_h)
            n_sky = sr1 - r0
            ov = sky_top_rgba[r0:sr1]
            alpha = ov[..., 3:4] / 255.0
            img[:n_sky] = img[:n_sky] * (1.0 - alpha) + ov[..., :3] * alpha

        plate_rgba[r0:r1, :, :3] = np.clip(np.rint(img), 0.0, 255.0).astype(np.uint8)

    plate_path = SOHO_DIR / "T_Soho_ConceptPlateB.png"
    Image.fromarray(plate_rgba, mode="RGBA").save(plate_path, format="PNG", compress_level=6)

    u_1x = (np.arange(MASK_W, dtype=np.float64) + 0.5) / MASK_W
    v_1x = (np.arange(MASK_H, dtype=np.float64) + 0.5) / MASK_H
    c0x_1x = x0 + u_1x[None, :] * rw
    c0y_1x = y0 + v_1x[:, None] * rh
    sx_1x = (c0x_1x / CAM_W * 2.0 - 1.0) * tan_h
    sy_1x = (1.0 - c0y_1x / CAM_H * 2.0) * tan_v
    dx = fwd[0] + right[0] * sx_1x + up[0] * sy_1x
    dy = fwd[1] + right[1] * sx_1x + up[1] * sy_1x
    dz = fwd[2] + right[2] * sx_1x + up[2] * sy_1x
    t = (-6.0 - pos[2]) / np.minimum(dz, -1e-4)
    wx1 = (pos[0] + t * dx).astype(np.float32)
    wy1 = (pos[1] + t * dy).astype(np.float32)

    _, water_raw, wet_puddle, sky_fog_mask, anim_r_pool = _shade_ground_review28(wx1, wy1, cobble_src, brick_src, wood_src)
    n_large = value_noise_2d(wx1, wy1, 220.0, 23)
    n_med = value_noise_2d(wx1, wy1, 75.0, 59)

    anim_r = np.maximum(sky_anim_r_1x, anim_r_pool)
    anim_g = np.clip(
        smoothstep(-520.0, -340.0, wy1) * (1.0 - smoothstep(-320.0, -290.0, wy1)) * np.exp(-((wx1 + 50.0) / 260.0) ** 2) * 0.45
        + sky_fog_mask * 0.25,
        0.0, 1.0,
    )
    # Shoreline ground mist + subtle northern roof mist
    shore_band = smoothstep(325.0, 375.0, wy1) * (1.0 - smoothstep(465.0, 560.0, wy1))
    anim_b = np.clip(
        water_raw * (0.48 + 0.34 * n_large)
        + shore_band * (0.42 + 0.28 * n_med)
        + (1.0 - smoothstep(-660.0, -430.0, wy1)) * (0.34 + 0.26 * n_med),
        0.0, 1.0,
    )
    anim_rgba = np.stack([
        np.rint(anim_r * 255).clip(0, 255).astype(np.uint8),
        np.rint(anim_g * 255).clip(0, 255).astype(np.uint8),
        np.rint(anim_b * 255).clip(0, 255).astype(np.uint8),
        np.zeros((MASK_H, MASK_W), dtype=np.uint8),
    ], axis=-1)
    anim_path = SOHO_DIR / "T_Soho_ConceptAnim.png"
    Image.fromarray(anim_rgba, mode="RGBA").save(anim_path, format="PNG", compress_level=6)

    water_r = np.clip(water_raw, 0.0, 1.0)
    water_g = np.clip(wet_puddle * (smoothstep(295.0, 345.0, wy1) * (1.0 - water_raw)), 0.0, 1.0)
    water_rgba = np.stack([
        np.rint(water_r * 255).clip(0, 255).astype(np.uint8),
        np.rint(water_g * 255).clip(0, 255).astype(np.uint8),
        np.zeros((MASK_H, MASK_W), dtype=np.uint8),
        np.full((MASK_H, MASK_W), 255, dtype=np.uint8),
    ], axis=-1)
    water_path = SOHO_DIR / "T_Soho_ConceptWater.png"
    Image.fromarray(water_rgba, mode="RGBA").save(water_path, format="PNG", compress_level=6)

    lantern_c0 = []
    for light in SOHO_LIGHTS_REVIEW28:
        px, py = world_to_c0((light["loc"][0], light["loc"][1], -6.0))
        lantern_c0.append({
            "id": light["id"],
            "c0Px": [round(px, 1), round(py, 1)],
            "radiusPx": light["animRadiusPx"],
            "light": light["id"],
        })

    thames_pts = [world_to_c0((x, y, -6.0)) for x in (-1200, 1200) for y in (365, 1100)]
    tx0 = max(RECT_B[0], min(p[0] for p in thames_pts))
    ty0 = max(RECT_B[1], min(p[1] for p in thames_pts))
    tx1 = min(RECT_B[0] + RECT_B[2], max(p[0] for p in thames_pts))
    ty1 = min(RECT_B[1] + RECT_B[3], max(p[1] for p in thames_pts))

    meta = {
        "pass": "review-2026-11-28",
        "plateB": {
            "path": str(plate_path.relative_to(REPO).as_posix()),
            "size": [PLATE_W, PLATE_H],
            "texelsPerC0Px": [round(PLATE_W / RECT_B[2], 4), round(PLATE_H / RECT_B[3], 4)],
            "sha256": sha256(plate_path.read_bytes()).hexdigest(),
        },
        "anim": {
            "path": str(anim_path.relative_to(REPO).as_posix()),
            "size": [MASK_W, MASK_H],
            "sha256": sha256(anim_path.read_bytes()).hexdigest(),
        },
        "water": {
            "path": str(water_path.relative_to(REPO).as_posix()),
            "size": [MASK_W, MASK_H],
            "sha256": sha256(water_path.read_bytes()).hexdigest(),
        },
        "camera": {
            "distanceUU": CAM_DIST,
            "focus": [0, 0, 0],
            "pitch": CAM_PITCH_DEG,
            "yaw": CAM_YAW_DEG,
            "hfov": CAM_HFOV_DEG,
            "sizePx": [CAM_W, CAM_H],
        },
        "rectB": list(RECT_B),
        "lights": [{k: v for k, v in l.items() if k != "animRadiusPx"} for l in SOHO_LIGHTS_REVIEW28],
        "animLanterns": lantern_c0,
        "flowThamesRectPx": [round(tx0, 1), round(ty0, 1), round(tx1 - tx0, 1), round(ty1 - ty0, 1)],
    }
    meta_path = SOHO_DIR / "soho-paste-meta.json"
    meta_path.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    return meta


def main():
    field_info = compile_review28_field_and_bc()
    paste_meta = build_review28_paste_plates()
    t4t5 = compute_t4_t5_report()
    print(json.dumps({
        "ok": True,
        "field": field_info,
        "plateB": paste_meta["plateB"],
        "anim": paste_meta["anim"],
        "water": paste_meta["water"],
        "animLanterns": paste_meta["animLanterns"],
        "T4_pass": t4t5["T4"]["pass"],
        "T4_min_k2x2p5": t4t5["T4"]["analyticalBand300Px"]["K2x2p5"]["minimum"],
        "T5_pass": t4t5["T5"]["pass"],
        "T5_max_shift_px": t4t5["T5"]["maxPaintedShiftInSharedZonePx"],
    }, indent=2))


if __name__ == "__main__":
    main()
