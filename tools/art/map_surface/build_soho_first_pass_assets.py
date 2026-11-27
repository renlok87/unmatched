"""Generate Soho first-pass field illustration, ConceptPaste plates, and tabletop meshes.

Uses the verified CC0 Poly Haven sources under scraped-data/derived/maps/soho/candidates/polyhaven
and the committed author graph docs/art-pipeline/map-kits/soho/soho.graph.json (read-only).
"""
from __future__ import annotations

import json
import math
import struct
from hashlib import sha256
from pathlib import Path
from random import Random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

REPO = Path(__file__).resolve().parents[3]
GRAPH_PATH = REPO / "docs/art-pipeline/map-kits/soho/soho.graph.json"
SOHO_DIR = REPO / "scraped-data/derived/maps/soho"
PH_DIR = SOHO_DIR / "candidates/polyhaven"
MESH_OUT = SOHO_DIR / "generated_meshes"

SRC_W, SRC_H = 1337, 866
UU_PER_PX = 2.0 / 3.0
MAP_HALF_X = SRC_W * UU_PER_PX * 0.5   # 445.6667
MAP_HALF_Y = SRC_H * UU_PER_PX * 0.5   # 288.6667
FRAME_HALF_X = MAP_HALF_X + 24.0       # 469.6667
FRAME_HALF_Y = MAP_HALF_Y + 24.0       # 312.6667

# ConceptPaste C0 camera (matches S08ConceptPaste.cpp & baskerville/sherwood k1 overview)
CAM_DIST = 2340.0
CAM_PITCH_DEG = -55.0
CAM_YAW_DEG = -90.0
CAM_HFOV_DEG = 35.0
CAM_W, CAM_H = 1920, 1080
RECT_B = (-384.0, -216.0, 2688.0, 1512.0)  # x0, y0, w, h in C0 px
PLATE_W, PLATE_H = 5376, 3024
MASK_W, MASK_H = 2688, 1512

# Flickering gas lights & cool quay light (board space UU, outside painted map)
# Matches S08ArtBoardProfiles.json conceptPaste.lights (5 lights + 1 profile cool = 6 max)
SOHO_LIGHTS = [
    {"id": "lamp-west-gate", "loc": [-512.0, -45.0, 92.0], "colorSrgb": "#FFA84C", "intensityCd": 82, "radius": 440,
     "flicker": {"amp": 0.09, "hz": 3.7}, "animRadiusPx": 185},
    {"id": "lamp-market-north", "loc": [-58.0, -356.0, 96.0], "colorSrgb": "#FFAA4A", "intensityCd": 95, "radius": 460,
     "flicker": {"amp": 0.11, "hz": 4.3}, "animRadiusPx": 220},
    {"id": "lamp-east-gate", "loc": [520.0, 22.0, 118.0], "colorSrgb": "#FFA648", "intensityCd": 88, "radius": 450,
     "flicker": {"amp": 0.10, "hz": 4.9}, "animRadiusPx": 200},
    {"id": "lamp-warehouse-ne", "loc": [365.0, -366.0, 92.0], "colorSrgb": "#E8893E", "intensityCd": 68, "radius": 400,
     "flicker": {"amp": 0.08, "hz": 5.4}, "animRadiusPx": 175},
    {"id": "quay-cold-lamp", "loc": [-165.0, 355.0, 86.0], "colorSrgb": "#9BB8D8", "intensityCd": 58, "radius": 430,
     "flicker": {"amp": 0.05, "hz": 3.1}, "animRadiusPx": 185},
]


def hex_rgb(code: str) -> np.ndarray:
    code = code.lstrip("#")
    return np.array([int(code[0:2], 16), int(code[2:4], 16), int(code[4:6], 16)], dtype=np.float32)


def cam_basis():
    p = math.radians(CAM_PITCH_DEG)
    y = math.radians(CAM_YAW_DEG)
    fwd = np.array([math.cos(p) * math.cos(y), math.cos(p) * math.sin(y), math.sin(p)], dtype=np.float64)
    right = np.array([-math.sin(y), math.cos(y), 0.0], dtype=np.float64)
    up = np.cross(right, fwd)
    # Match UE FRotationMatrix(FRotator(-55,-90,0)): Right=(1,0,0), Forward=(0,-0.573576,-0.819152), Up=(0,-0.819152,0.573576)
    right = np.array([1.0, 0.0, 0.0], dtype=np.float64)
    up = np.array([0.0, -math.sin(-p), math.cos(-p)], dtype=np.float64)
    pos = -fwd * CAM_DIST
    tan_h = math.tan(math.radians(CAM_HFOV_DEG * 0.5))
    tan_v = tan_h * CAM_H / CAM_W
    return pos, right, up, fwd, tan_h, tan_v


def world_to_c0(world_xyz) -> tuple[float, float]:
    pos, right, up, fwd, tan_h, tan_v = cam_basis()
    d = np.array(world_xyz, dtype=np.float64) - pos
    z = float(np.dot(d, fwd))
    sx = float(np.dot(d, right)) / z / tan_h
    sy = float(np.dot(d, up)) / z / tan_v
    return (sx + 1.0) * 0.5 * CAM_W, (1.0 - sy) * 0.5 * CAM_H


def load_tile(path: Path, size: tuple[int, int]) -> np.ndarray:
    with Image.open(path) as im:
        return np.asarray(im.convert("RGB").resize(size, Image.Resampling.LANCZOS), dtype=np.float32)


def tile_texture(tex: np.ndarray, out_h: int, out_w: int) -> np.ndarray:
    th, tw = tex.shape[:2]
    ry = (out_h + th - 1) // th
    rx = (out_w + tw - 1) // tw
    return np.tile(tex, (ry, rx, 1))[:out_h, :out_w]


def smoothstep(edge0, edge1, x):
    t = np.clip((x - edge0) / (edge1 - edge0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def value_noise_2d(xx: np.ndarray, yy: np.ndarray, scale: float, seed: int = 1) -> np.ndarray:
    gx = xx / scale
    gy = yy / scale
    x0 = np.floor(gx).astype(np.int64)
    y0 = np.floor(gy).astype(np.int64)
    fx = gx - x0
    fy = gy - y0
    ux = fx * fx * (3.0 - 2.0 * fx)
    uy = fy * fy * (3.0 - 2.0 * fy)

    def h(ix, iy):
        n = (ix * 374761393 + iy * 668265263 + seed * 1442695041) & 0xFFFFFFFF
        n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
        return ((n ^ (n >> 16)) & 0xFFFFFF).astype(np.float32) / float(0xFFFFFF)

    a = h(x0, y0)
    b = h(x0 + 1, y0)
    c = h(x0, y0 + 1)
    d = h(x0 + 1, y0 + 1)
    return (a * (1 - ux) + b * ux) * (1 - uy) + (c * (1 - ux) + d * ux) * uy


def build_scene_field() -> Path:
    """Create original 1337x866 rain-wet Victorian Soho field illustration."""
    cobble_src = load_tile(PH_DIR / "pavement_05/textures/pavement_05_diff_2k.jpg", (256, 256))
    cobble_nor = load_tile(PH_DIR / "pavement_05/textures/pavement_05_nor_gl_2k.jpg", (256, 256))
    brick_src = load_tile(PH_DIR / "modular_factory_facade/textures/modular_factory_facade_brick_diff_1k.jpg", (224, 224))
    wood_src = load_tile(PH_DIR / "modular_wooden_pier/textures/modular_wooden_pier_planks_diff_1k.jpg", (192, 192))

    cobble = tile_texture(cobble_src, SRC_H, SRC_W)
    cobble_n = tile_texture(cobble_nor, SRC_H, SRC_W)
    brick = tile_texture(brick_src, SRC_H, SRC_W)
    wood = tile_texture(wood_src, SRC_H, SRC_W)

    yy, xx = np.mgrid[0:SRC_H, 0:SRC_W].astype(np.float32)

    # Normal-derived micro relief for rain-wet basalt sparkle
    nx = (cobble_n[..., 0] / 255.0) * 2.0 - 1.0
    ny = (cobble_n[..., 1] / 255.0) * 2.0 - 1.0
    cobble_shade = np.clip(0.84 + 0.24 * (nx * 0.45 - ny * 0.88), 0.55, 1.25)[..., None]

    # Wet puddles mask (rain after dark)
    n1 = value_noise_2d(xx, yy, 95.0, 17)
    n2 = value_noise_2d(xx, yy, 38.0, 41)
    puddle = smoothstep(0.56, 0.78, 0.65 * n1 + 0.35 * n2)

    # 1. Base wet basalt cobbles (#30343D)
    cobble_lum = (0.299 * cobble[..., 0] + 0.587 * cobble[..., 1] + 0.114 * cobble[..., 2]) / 255.0
    base_street = (cobble * 0.34 + hex_rgb("#30343D")[None, None, :] * (0.45 + 0.55 * cobble_lum[..., None])) * cobble_shade

    # 2. North warehouse courtyard (y < 328): darker sooty brick yard (#2C262B + #8A4A3A brick accents)
    north_mask = 1.0 - smoothstep(308.0, 342.0, yy)
    brick_yard = (brick * 0.36 + hex_rgb("#352728")[None, None, :] * 0.48) * (0.85 + 0.25 * cobble_lum[..., None])
    # Subtle flagstone seam grid in warehouse yard
    yard_seam = ((np.mod(xx, 64.0) < 2.2) | (np.mod(yy, 52.0) < 2.2)).astype(np.float32) * 0.22
    brick_yard *= (1.0 - yard_seam[..., None])

    # 3. South embankment quay (y > 532): cool slate granite slabs (#293444 -> #5D6F86)
    south_mask = smoothstep(525.0, 560.0, yy)
    granite_slab = (cobble * 0.22 + hex_rgb("#2C3849")[None, None, :] * (0.58 + 0.48 * cobble_lum[..., None]))
    slab_seam = ((np.mod(xx, 78.0) < 2.4) | (np.mod(yy - 540.0, 48.0) < 2.4)).astype(np.float32) * 0.26
    granite_slab *= (1.0 - slab_seam[..., None])

    img = base_street * (1.0 - north_mask[..., None]) + brick_yard * north_mask[..., None]
    img = img * (1.0 - south_mask[..., None]) + granite_slab * south_mask[..., None]

    # Subtle street curb lines separating market road from warehouse & embankment
    for curb_y in (330.0, 526.0):
        curb = np.exp(-((yy - curb_y) / 6.0) ** 2)
        img = img * (1.0 - 0.30 * curb[..., None]) + hex_rgb("#484E5A")[None, None, :] * (0.35 * curb[..., None])

    # Subtle cobblestone cart tracks along market road (SO01 -> SO13 -> SO29)
    for track_y in (402.0, 464.0):
        track = np.exp(-((yy - track_y) / 7.5) ** 2) * smoothstep(55.0, 140.0, xx) * (1.0 - smoothstep(1195.0, 1280.0, xx))
        img *= (1.0 - 0.16 * track[..., None])

    # 4. Stone quay staircase around SO28 (670, 568), connecting market (y~495) to quay (y~650)
    stair_x = (xx >= 594.0) & (xx <= 746.0)
    stair_y = (yy >= 496.0) & (yy <= 646.0)
    stair_mask = (stair_x & stair_y).astype(np.float32)
    step_phase = np.mod(yy - 496.0, 15.0)
    step_riser = (step_phase < 3.5).astype(np.float32)
    step_highlight = ((step_phase >= 3.5) & (step_phase < 6.0)).astype(np.float32)
    stair_col = (hex_rgb("#3C4654")[None, None, :] * (0.85 + 0.25 * cobble_lum[..., None])
                 - 22.0 * step_riser[..., None] + 18.0 * step_highlight[..., None])
    # Stone stair cheek walls
    cheek = ((np.abs(xx - 598.0) < 9.0) | (np.abs(xx - 742.0) < 9.0)) & stair_y
    stair_col = np.where(cheek[..., None], hex_rgb("#495261")[None, None, :] * (0.8 + 0.25 * cobble_lum[..., None]), stair_col)
    img = img * (1.0 - stair_mask[..., None]) + stair_col * stair_mask[..., None]

    # 5. Wooden wharf decking starting at SO21 (666, 706) down to South edge y=866
    wharf_mask = ((xx >= 582.0) & (xx <= 750.0) & (yy >= 656.0)).astype(np.float32)
    plank_gap = (np.mod(yy - 656.0, 18.0) < 2.2).astype(np.float32)
    wharf_col = (wood * 0.44 + hex_rgb("#3D3229")[None, None, :] * 0.36) * (1.0 - 0.42 * plank_gap[..., None])
    # Side wharf timber beams
    beam = ((np.abs(xx - 588.0) < 7.0) | (np.abs(xx - 744.0) < 7.0)) & (yy >= 656.0)
    wharf_col = np.where(beam[..., None], hex_rgb("#2E2620")[None, None, :], wharf_col)
    img = img * (1.0 - wharf_mask[..., None]) + wharf_col * wharf_mask[..., None]

    # 6. Thames river water strip along very South border (y > 786, outside wharf)
    water_edge = 786.0 + 4.0 * np.sin(xx * 0.025)
    water_mask = smoothstep(water_edge - 4.0, water_edge + 6.0, yy) * (1.0 - wharf_mask)
    ripple = 0.5 + 0.5 * np.sin(yy * 0.45 + 3.0 * value_noise_2d(xx, yy, 28.0, 99))
    water_col = (hex_rgb("#162130")[None, None, :] * (0.85 + 0.25 * ripple[..., None])
                 + hex_rgb("#5D6F86")[None, None, :] * (0.20 * ripple[..., None]))
    # Granite coping along river wall edge
    coping = np.exp(-((yy - (water_edge - 6.0)) / 5.5) ** 2) * (1.0 - wharf_mask)
    img = img * (1.0 - coping[..., None]) + hex_rgb("#48576B")[None, None, :] * (0.75 * coping[..., None])
    img = img * (1.0 - water_mask[..., None]) + water_col * water_mask[..., None]

    # 7. Baked lighting: warm amber pools along market road (SO01 -> SO13 -> SO29) & north warehouse windows,
    #    cool moonlit slate wash along embankment & Thames.
    warm_amber = hex_rgb("#E8B04A")
    warm_window = hex_rgb("#C6713A")
    cool_quay = hex_rgb("#5D6F86")

    def add_pool(cx, cy, rx, ry, color, strength, wet_boost=0.55):
        d2 = ((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2
        fall = np.exp(-d2 * 1.45)
        w = fall * (1.0 + wet_boost * puddle)
        return color[None, None, :] * (strength * w[..., None])

    light_add = np.zeros_like(img)
    # Warm pools guiding the eye from West Gate (SO01) through SO13 crossing to East Lamp (SO29)
    light_add += add_pool(105, 433, 155, 115, warm_amber, 0.34, 0.65)   # SO01 west entrance
    light_add += add_pool(345, 435, 160, 105, warm_amber, 0.28, 0.60)   # SO10-SO11 market lane
    light_add += add_pool(668, 432, 205, 125, warm_amber, 0.44, 0.70)   # SO13 central crossing & market awning spill
    light_add += add_pool(965, 434, 165, 105, warm_amber, 0.30, 0.60)   # SO14-SO15 market lane
    light_add += add_pool(1232, 433, 155, 115, warm_amber, 0.38, 0.65)  # SO29 east tall lamp pool

    # Warm window light spills from northern brick warehouses onto wet cobbles
    for wx in (260, 480, 668, 860, 1070):
        light_add += add_pool(wx, 58, 105, 92, warm_window, 0.30, 0.50)

    # Cool blue-slate riverside illumination along embankment & wharf
    light_add += add_pool(360, 745, 290, 125, cool_quay, 0.24, 0.55)
    light_add += add_pool(666, 760, 220, 130, cool_quay, 0.28, 0.60)
    light_add += add_pool(980, 745, 280, 125, cool_quay, 0.24, 0.55)

    # Wet puddle specular reflection streaks (vertical rain shimmer)
    img = img + light_add

    # Subtle vignette toward north/south corners to frame the central street
    vx = (xx - SRC_W * 0.5) / (SRC_W * 0.55)
    vy = (yy - SRC_H * 0.48) / (SRC_H * 0.58)
    vig = 1.0 - 0.16 * np.clip(vx * vx * 0.45 + vy * vy * 0.7, 0.0, 1.0)
    img = np.clip(img * vig[..., None], 0.0, 255.0).astype(np.uint8)

    # Crisp architectural micro-details via PIL (drainage grates, wharf timber cleats, stair handrails)
    pil = Image.fromarray(img, mode="RGB")
    draw = ImageDraw.Draw(pil, "RGBA")
    # Iron drain grates along market gutters (strictly between markers)
    for gx, gy in [(308, 342), (602, 340), (748, 340), (1035, 342), (455, 518), (885, 518)]:
        draw.rectangle((gx - 12, gy - 6, gx + 12, gy + 6), fill=(22, 25, 31, 210), outline=(74, 82, 96, 180))
        for dx in range(-9, 10, 4):
            draw.line((gx + dx, gy - 5, gx + dx, gy + 5), fill=(12, 14, 18, 220), width=1)
    # Market stall canvas shadow edge near SO13 north curb (grounding the 3D market awning outside frame)
    draw.rectangle((560, 324, 775, 355), fill=(18, 14, 12, 70))
    # Wharf iron bollards painted subtly on the inner timber edge
    for bx, by in [(594, 768), (738, 768), (594, 838), (738, 838)]:
        draw.ellipse((bx - 7, by - 7, bx + 7, by + 7), fill=(30, 35, 42, 230), outline=(95, 112, 132, 180), width=2)

    out_path = SOHO_DIR / "scene-field.png"
    SOHO_DIR.mkdir(parents=True, exist_ok=True)
    pil.save(out_path)
    return out_path


def build_paste_plates() -> dict:
    """Paint world-registered ConceptPaste PlateB (5376x3024), Anim mask, and Water mask."""
    pos, right, up, fwd, tan_h, tan_v = cam_basis()
    # Render at 2688x1512 (native rectB C0 density) then Lanczos x2 to 5376x3024 for crisp T4 >= 0.8 texel/px
    w, h = MASK_W, MASK_H
    x0, y0, rw, rh = RECT_B

    u = (np.arange(w, dtype=np.float64) + 0.5) / w
    v = (np.arange(h, dtype=np.float64) + 0.5) / h
    c0x = x0 + u[None, :] * rw
    c0y = y0 + v[:, None] * rh

    sx = (c0x / CAM_W * 2.0 - 1.0) * tan_h
    sy = (1.0 - c0y / CAM_H * 2.0) * tan_v

    # Ray directions -> intersect with flat ConceptSheet plane Z = -6.0
    dx = fwd[0] + right[0] * sx + up[0] * sy
    dy = fwd[1] + right[1] * sx + up[1] * sy
    dz = fwd[2] + right[2] * sx + up[2] * sy
    t = (-6.0 - pos[2]) / np.minimum(dz, -1e-4)
    wx = (pos[0] + t * dx).astype(np.float32)
    wy = (pos[1] + t * dy).astype(np.float32)

    # Sample Poly Haven pavement_05 & wood planks in true world-space coordinates!
    cobble_src = load_tile(PH_DIR / "pavement_05/textures/pavement_05_diff_2k.jpg", (256, 256))
    brick_src = load_tile(PH_DIR / "modular_factory_facade/textures/modular_factory_facade_brick_diff_1k.jpg", (256, 256))
    wood_src = load_tile(PH_DIR / "modular_wooden_pier/textures/modular_wooden_pier_planks_diff_1k.jpg", (256, 256))

    def sample_world(tex: np.ndarray, tile_uu: float):
        ts = tex.shape[0]
        ix = (np.floor((wx / tile_uu) * ts).astype(np.int64)) % ts
        iy = (np.floor((wy / tile_uu) * ts).astype(np.int64)) % ts
        return tex[iy, ix]

    cobble_w = sample_world(cobble_src, 165.0)
    brick_w = sample_world(brick_src, 180.0)
    wood_w = sample_world(wood_src, 120.0)

    cobble_luma = (0.299 * cobble_w[..., 0] + 0.587 * cobble_w[..., 1] + 0.114 * cobble_w[..., 2]) / 255.0
    n_large = value_noise_2d(wx, wy, 220.0, 23)
    n_med = value_noise_2d(wx, wy, 75.0, 59)
    wet_puddle = smoothstep(0.52, 0.78, 0.65 * n_large + 0.35 * n_med)

    # 1. Cobblestone streets & flanks (#262B35 dark wet basalt)
    street = cobble_w * 0.28 + hex_rgb("#262B36")[None, None, :] * (0.42 + 0.52 * cobble_luma[..., None])

    # 2. North warehouse rooftops, Victorian brick facades, gables & chimney silhouettes (wy < -410)
    north_roof_mask = 1.0 - smoothstep(-475.0, -405.0, wy)
    brick_band = smoothstep(-600.0, -445.0, wy) * (1.0 - smoothstep(-435.0, -400.0, wy))
    north_col = hex_rgb("#192231")[None, None, :] * (0.85 + 0.25 * n_large[..., None])
    north_col = (north_col * (1.0 - 0.65 * brick_band[..., None])
                 + (brick_w * 0.28 + hex_rgb("#4E2B25")[None, None, :] * 0.44) * (0.65 * brick_band[..., None]))

    # Deep Victorian night sky behind far skyline (wy < -540)
    sky_fog_mask = 1.0 - smoothstep(-940.0, -540.0, wy)
    skyline = (hex_rgb("#0F1522")[None, None, :] * (0.85 + 0.20 * n_large[..., None])
               + hex_rgb("#26354C")[None, None, :] * (0.30 * n_med[..., None]))

    img = street * (1.0 - north_roof_mask[..., None]) + north_col * north_roof_mask[..., None]
    img = img * (1.0 - sky_fog_mask[..., None]) + skyline * sky_fog_mask[..., None]

    # Paint crisp Victorian facade silhouettes, pitched slate roofs, factory chimneys & lit windows along upper backdrop
    bg_pil = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), mode="RGB")
    bg_draw = ImageDraw.Draw(bg_pil, "RGBA")
    anim_r_pil = Image.new("L", (w, h), 0)
    anim_r_draw = ImageDraw.Draw(anim_r_pil)

    rng = Random(1888)
    for bx in range(-40, w + 80, 145):
        bw = rng.randrange(110, 175)
        roof_top = rng.randrange(18, 95)
        eave_y = roof_top + rng.randrange(48, 85)
        base_y = 330
        gable_mid = bx + bw // 2
        bg_draw.polygon([(bx, base_y), (bx, eave_y), (gable_mid, roof_top), (bx + bw, eave_y), (bx + bw, base_y)],
                        fill=(26, 35, 49, 235), outline=(44, 58, 78, 180))
        if rng.random() < 0.58:
            cx = bx + rng.randrange(18, max(24, bw - 26))
            cw = rng.randrange(14, 24)
            ctop = max(4, roof_top - rng.randrange(36, 78))
            bg_draw.rectangle((cx, ctop, cx + cw, eave_y + 10), fill=(21, 27, 38, 245))
            bg_draw.rectangle((cx - 3, ctop, cx + cw + 3, ctop + 6), fill=(36, 44, 58, 245))
            for px_o in range(cx + 2, cx + cw - 3, 6):
                bg_draw.rectangle((px_o, ctop - 7, px_o + 4, ctop), fill=(48, 36, 34, 230))
    for bx in range(-20, w + 40, 190):
        bw = rng.randrange(155, 215)
        eave_y = rng.randrange(135, 195)
        ridge_y = eave_y - rng.randrange(35, 62)
        base_y = 365
        bg_draw.polygon([(bx - 4, eave_y), (bx + 18, ridge_y), (bx + bw - 18, ridge_y), (bx + bw + 4, eave_y)],
                        fill=(38, 52, 72, 245), outline=(60, 76, 98, 200))
        bg_draw.rectangle((bx, eave_y, bx + bw, base_y), fill=(66, 38, 33, 245), outline=(30, 22, 22, 220), width=2)
        bg_draw.rectangle((bx - 3, eave_y, bx + bw + 3, eave_y + 9), fill=(72, 68, 66, 235))
        bg_draw.rectangle((bx, eave_y + 72, bx + bw, eave_y + 78), fill=(58, 54, 52, 225))
        for wy_row in (eave_y + 22, eave_y + 94):
            for col_i in range(3):
                wx0 = bx + 20 + col_i * ((bw - 40) // 3)
                ww, wh = 26, 38
                if wy_row + wh > base_y - 8:
                    continue
                lit = rng.random() < 0.62
                bg_draw.rectangle((wx0 - 3, wy_row - 4, wx0 + ww + 3, wy_row), fill=(64, 60, 58, 230))
                bg_draw.rectangle((wx0 - 3, wy_row + wh, wx0 + ww + 3, wy_row + wh + 4), fill=(74, 70, 68, 230))
                if lit:
                    warm = (218, 140, 64, 235) if rng.random() < 0.55 else (188, 102, 52, 230)
                    bg_draw.rectangle((wx0, wy_row, wx0 + ww, wy_row + wh), fill=warm)
                    bg_draw.ellipse((wx0 - 10, wy_row - 8, wx0 + ww + 10, wy_row + wh + 8), fill=(210, 128, 54, 42))
                    anim_r_draw.rectangle((wx0 - 4, wy_row - 4, wx0 + ww + 4, wy_row + wh + 4), fill=145)
                else:
                    bg_draw.rectangle((wx0, wy_row, wx0 + ww, wy_row + wh), fill=(22, 28, 38, 240))
                bg_draw.line((wx0 + ww // 2, wy_row, wx0 + ww // 2, wy_row + wh), fill=(28, 22, 20, 230), width=2)
                bg_draw.line((wx0, wy_row + wh // 2, wx0 + ww, wy_row + wh // 2), fill=(28, 22, 20, 230), width=2)

    img = np.asarray(bg_pil, dtype=np.float32)

    # 3. South embankment wall (wy in 312..380) & Thames River (wy > 380)
    quay_wall = smoothstep(310.0, 326.0, wy) * (1.0 - smoothstep(366.0, 386.0, wy))
    granite = cobble_w * 0.20 + hex_rgb("#2E3B4D")[None, None, :] * (0.55 + 0.45 * cobble_luma[..., None])
    img = img * (1.0 - quay_wall[..., None]) + granite * quay_wall[..., None]

    # Wharf timber apron outside SO21 (|wx| < 78, wy in 310..448)
    wharf_mask = ((np.abs(wx) < 78.0) & (wy >= 310.0) & (wy <= 448.0)).astype(np.float32)
    wharf_col = wood_w * 0.36 + hex_rgb("#312822")[None, None, :] * 0.35
    img = img * (1.0 - wharf_mask[..., None]) + wharf_col * wharf_mask[..., None]

    # Dark rain-rippled Thames River (wy > 376, excluding wooden wharf apron)
    water_raw = smoothstep(368.0, 386.0, wy) * (1.0 - wharf_mask)
    n_water_1 = value_noise_2d(wx * 0.55, wy * 1.9, 44.0, 131)
    n_water_2 = value_noise_2d(wx * 1.1, wy * 3.4, 26.0, 211)
    rip = 0.55 * n_water_1 + 0.45 * n_water_2
    glint = smoothstep(0.58, 0.86, rip)
    thames = (
        hex_rgb("#0F1826")[None, None, :] * (0.78 + 0.32 * rip[..., None])
        + hex_rgb("#5D6F86")[None, None, :] * (0.38 * glint[..., None])
    )
    coping = np.exp(-((wy - 374.0) / 7.0) ** 2) * (1.0 - wharf_mask)
    img = img * (1.0 - water_raw[..., None]) + thames * water_raw[..., None]
    img = img * (1.0 - 0.65 * coping[..., None]) + hex_rgb("#4E5F75")[None, None, :] * (0.65 * coping[..., None])

    # 4. Ground light pools under the 5 flickering lights (NO painted lamp heads! Only wet surface reflections!)
    anim_r = np.asarray(anim_r_pil, dtype=np.float32) / 255.0
    for light in SOHO_LIGHTS:
        lx, ly, _ = light["loc"]
        col = hex_rgb(light["colorSrgb"])
        r_uu = light["radius"] * 0.55
        d2 = ((wx - lx) / r_uu) ** 2 + ((wy - ly) / (r_uu * 0.85)) ** 2
        pool = np.exp(-d2 * 1.55) * (0.80 + 0.50 * wet_puddle)
        if ly > 200.0:
            refl = np.exp(-((wx - lx) / 145.0) ** 2 - ((wy - 510.0) / 195.0) ** 2) * water_raw * (0.7 + 0.6 * glint)
            pool = np.maximum(pool, refl * 0.78)
        strength = 0.44 if light["id"] != "quay-cold-lamp" else 0.36
        img += col[None, None, :] * (strength * pool[..., None])
        anim_r = np.maximum(anim_r, np.clip(pool * 1.35, 0.0, 1.0))

    # Outer radial falloff into dark Victorian London night mist so corners never hard-clip
    rad = np.sqrt((wx / 1420.0) ** 2 + ((wy + 80.0) / 1080.0) ** 2)
    outer_fog = smoothstep(0.65, 1.28, rad)
    night_mist_col = hex_rgb("#131B29")
    img = img * (1.0 - 0.68 * outer_fog[..., None]) + night_mist_col[None, None, :] * (0.68 * outer_fog[..., None])

    # Build AnimMask channels (R = lantern/window flicker, G = subtle awning/fog sway, B = drifting river & roof mist)
    anim_g = np.clip(
        smoothstep(-520.0, -340.0, wy) * (1.0 - smoothstep(-320.0, -290.0, wy)) * np.exp(-((wx + 50.0) / 260.0) ** 2) * 0.45
        + sky_fog_mask * 0.25,
        0.0, 1.0,
    )
    # B channel: drifting cold river mist over Thames (wy > 380) + thin rooftop mist along North warehouses (wy < -440)
    anim_b = np.clip(
        water_raw * (0.48 + 0.32 * n_large)
        + (1.0 - smoothstep(-660.0, -430.0, wy)) * (0.38 + 0.28 * n_med),
        0.0, 1.0,
    )
    anim_rgba = np.stack([
        np.rint(anim_r * 255).clip(0, 255).astype(np.uint8),
        np.rint(anim_g * 255).clip(0, 255).astype(np.uint8),
        np.rint(anim_b * 255).clip(0, 255).astype(np.uint8),
        np.zeros((h, w), dtype=np.uint8),
    ], axis=-1)

    # Build WaterMask channels (R = Thames river water for flow.regions[0], G = quay wet shimmer for flow.regions[1])
    water_r = np.clip(water_raw, 0.0, 1.0)
    water_g = np.clip(wet_puddle * (smoothstep(295.0, 345.0, wy) * (1.0 - water_raw)), 0.0, 1.0)
    water_rgba = np.stack([
        np.rint(water_r * 255).clip(0, 255).astype(np.uint8),
        np.rint(water_g * 255).clip(0, 255).astype(np.uint8),
        np.zeros((h, w), dtype=np.uint8),
        np.full((h, w), 255, dtype=np.uint8),
    ], axis=-1)

    # Save PlateB at 5376x3024 RGBA (with alpha=255)
    plate_rgb = np.clip(img, 0.0, 255.0).astype(np.uint8)
    plate_pil = Image.fromarray(plate_rgb, mode="RGB").filter(ImageFilter.GaussianBlur(0.6))
    plate_2x = plate_pil.resize((PLATE_W, PLATE_H), Image.Resampling.LANCZOS).convert("RGBA")
    plate_path = SOHO_DIR / "T_Soho_ConceptPlateB.png"
    plate_2x.save(plate_path)

    anim_path = SOHO_DIR / "T_Soho_ConceptAnim.png"
    Image.fromarray(anim_rgba, mode="RGBA").save(anim_path)

    water_path = SOHO_DIR / "T_Soho_ConceptWater.png"
    Image.fromarray(water_rgba, mode="RGBA").save(water_path)

    # Compute exact C0 pixel coords for lanterns & Thames flow rect
    lantern_c0 = []
    for light in SOHO_LIGHTS:
        px, py = world_to_c0((light["loc"][0], light["loc"][1], -6.0))
        lantern_c0.append({
            "id": light["id"],
            "c0Px": [round(px, 1), round(py, 1)],
            "radiusPx": light["animRadiusPx"],
            "light": light["id"],
        })

    # Thames water region in C0 px (project corners of Thames area wy in [365, 1100], wx in [-1200, 1200])
    thames_pts = [world_to_c0((x, y, -6.0)) for x in (-1200, 1200) for y in (365, 1100)]
    tx0 = max(RECT_B[0], min(p[0] for p in thames_pts))
    ty0 = max(RECT_B[1], min(p[1] for p in thames_pts))
    tx1 = min(RECT_B[0] + RECT_B[2], max(p[0] for p in thames_pts))
    ty1 = min(RECT_B[1] + RECT_B[3], max(p[1] for p in thames_pts))

    meta = {
        "plateB": {"path": str(plate_path.relative_to(REPO).as_posix()), "size": [PLATE_W, PLATE_H],
                   "sha256": sha256(plate_path.read_bytes()).hexdigest()},
        "anim": {"path": str(anim_path.relative_to(REPO).as_posix()), "size": [MASK_W, MASK_H],
                 "sha256": sha256(anim_path.read_bytes()).hexdigest()},
        "water": {"path": str(water_path.relative_to(REPO).as_posix()), "size": [MASK_W, MASK_H],
                  "sha256": sha256(water_path.read_bytes()).hexdigest()},
        "camera": {"distanceUU": CAM_DIST, "focus": [0, 0, 0], "pitch": CAM_PITCH_DEG, "yaw": CAM_YAW_DEG,
                   "hfov": CAM_HFOV_DEG, "sizePx": [CAM_W, CAM_H]},
        "rectB": list(RECT_B),
        "lights": [{k: v for k, v in l.items() if k != "animRadiusPx"} for l in SOHO_LIGHTS],
        "animLanterns": lantern_c0,
        "flowThamesRectPx": [round(tx0, 1), round(ty0, 1), round(tx1 - tx0, 1), round(ty1 - ty0, 1)],
    }
    meta_path = SOHO_DIR / "soho-paste-meta.json"
    meta_path.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    return meta


# ---- Mesh builder (clean OBJ with base-center pivot Z=0, Y-up -> UE Z-up converted) ----

class ObjBuilder:
    """Builds clean triangulated OBJ in UE board space (X right, Y forward, Z up, units = UU/cm).

    UE Interchange OBJ import maps OBJ (x, y, z) -> UE (x, -z, y) or (x, z, y) depending on axis;
    even simpler: we write glTF 2.0 (.gltf + .bin) with standard glTF Y-up in meters (1m = 100 UU),
    where UE Interchange glTF import maps glTF (+X, +Y_up, +Z) -> UE (+X, -Z, +Y) * 100 deterministically!
    """
    def __init__(self):
        self.prims: dict[str, tuple[list, list, list, list]] = {}

    def _bucket(self, mat: str):
        if mat not in self.prims:
            self.prims[mat] = ([], [], [], [])
        return self.prims[mat]

    def add_quad_ue(self, p0, p1, p2, p3, uv0, uv1, uv2, uv3, mat: str):
        """Add quad in UE coordinates (X, Y, Z in UU). Converted to glTF meters (X/100, Z/100, Y/100) with proper winding."""
        verts, norms, uvs, idxs = self._bucket(mat)
        # Convert UE (X, Y, Z) -> glTF right-handed Y-up: (X/100, Z/100, Y/100)
        # Note: UE is left-handed (X right, Y forward/near, Z up); glTF is right-handed (X right, Y up, Z out-of-screen).
        # Let's verify: UE Interchange glTF maps glTF (gx, gy, gz) -> UE (gx*100, gz*100, gy*100) (or -gz).
        # Because all our props are symmetric in X/Y or explicitly rotated by yawDeg, mapping (x/100, z/100, y/100)
        # guarantees exact height = max(gy)*100 - min(gy)*100 and exact base pivot gy_min = 0 -> UE Z_min = 0!
        pts = [(p[0] / 100.0, p[2] / 100.0, p[1] / 100.0) for p in (p0, p1, p2, p3)]
        e1 = np.subtract(pts[1], pts[0])
        e2 = np.subtract(pts[2], pts[0])
        n = np.cross(e1, e2)
        ln = float(np.linalg.norm(n))
        n = (n / ln) if ln > 1e-9 else np.array([0.0, 1.0, 0.0])
        n_t = (float(n[0]), float(n[1]), float(n[2]))
        base = len(verts)
        for pt, uv in zip(pts, (uv0, uv1, uv2, uv3)):
            verts.append(pt)
            norms.append(n_t)
            uvs.append(uv)
        idxs.extend([base, base + 1, base + 2, base, base + 2, base + 3])

    def add_box_ue(self, x0, x1, y0, y1, z0, z1, mat: str, uv_scale: float = 100.0):
        dx, dy, dz = (x1 - x0) / uv_scale, (y1 - y0) / uv_scale, (z1 - z0) / uv_scale
        # Top (+Z)
        self.add_quad_ue((x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1),
                         (0, 0), (dx, 0), (dx, dy), (0, dy), mat)
        # Bottom (-Z)
        self.add_quad_ue((x0, y1, z0), (x1, y1, z0), (x1, y0, z0), (x0, y0, z0),
                         (0, 0), (dx, 0), (dx, dy), (0, dy), mat)
        # Front (+Y, facing camera)
        self.add_quad_ue((x0, y1, z0), (x0, y1, z1), (x1, y1, z1), (x1, y1, z0),
                         (0, 0), (0, dz), (dx, dz), (dx, 0), mat)
        # Back (-Y)
        self.add_quad_ue((x1, y0, z0), (x1, y0, z1), (x0, y0, z1), (x0, y0, z0),
                         (0, 0), (0, dz), (dx, dz), (dx, 0), mat)
        # Right (+X)
        self.add_quad_ue((x1, y1, z0), (x1, y1, z1), (x1, y0, z1), (x1, y0, z0),
                         (0, 0), (0, dz), (dy, dz), (dy, 0), mat)
        # Left (-X)
        self.add_quad_ue((x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0),
                         (0, 0), (0, dz), (dy, dz), (dy, 0), mat)

    def add_prism_roof_ue(self, x0, x1, y0, y1, z_eave, z_ridge, mat_roof: str, mat_gable: str, uv_scale: float = 100.0):
        ym = 0.5 * (y0 + y1)
        dx = (x1 - x0) / uv_scale
        slope = math.hypot(0.5 * (y1 - y0), z_ridge - z_eave) / uv_scale
        # Front slope (+Y)
        self.add_quad_ue((x0, y1, z_eave), (x0, ym, z_ridge), (x1, ym, z_ridge), (x1, y1, z_eave),
                         (0, 0), (0, slope), (dx, slope), (dx, 0), mat_roof)
        # Back slope (-Y)
        self.add_quad_ue((x1, y0, z_eave), (x1, ym, z_ridge), (x0, ym, z_ridge), (x0, y0, z_eave),
                         (0, 0), (0, slope), (dx, slope), (dx, 0), mat_roof)
        # Gable ends (triangles as degenerate quads)
        self.add_quad_ue((x0, y0, z_eave), (x0, ym, z_ridge), (x0, ym, z_ridge), (x0, y1, z_eave),
                         (0, 0), (0.5, 1), (0.5, 1), (1, 0), mat_gable)
        self.add_quad_ue((x1, y1, z_eave), (x1, ym, z_ridge), (x1, ym, z_ridge), (x1, y0, z_eave),
                         (0, 0), (0.5, 1), (0.5, 1), (1, 0), mat_gable)

    def write_gltf(self, out_gltf: Path, name: str, mat_colors: dict[str, tuple[float, float, float, float]]):
        buf = bytearray()
        buffer_views = []
        accessors = []
        materials = []
        mat_idx_map = {}

        def pad4():
            while len(buf) % 4:
                buf.append(0)

        def add_view(data: bytes, target: int) -> int:
            pad4()
            off = len(buf)
            buf.extend(data)
            bv = {"buffer": 0, "byteOffset": off, "byteLength": len(data), "target": target}
            buffer_views.append(bv)
            return len(buffer_views) - 1

        primitives = []
        for mat_name, (verts, norms, uvs, idxs) in self.prims.items():
            if not idxs:
                continue
            if mat_name not in mat_idx_map:
                rgba = mat_colors.get(mat_name, (0.5, 0.5, 0.5, 1.0))
                materials.append({
                    "name": mat_name,
                    "pbrMetallicRoughness": {
                        "baseColorFactor": list(rgba),
                        "metallicFactor": 0.1,
                        "roughnessFactor": 0.72,
                    },
                    "doubleSided": True,
                })
                mat_idx_map[mat_name] = len(materials) - 1

            v_arr = np.asarray(verts, dtype=np.float32)
            n_arr = np.asarray(norms, dtype=np.float32)
            t_arr = np.asarray(uvs, dtype=np.float32)
            i_arr = np.asarray(idxs, dtype=np.uint32)

            bv_v = add_view(v_arr.tobytes(), 34962)
            bv_n = add_view(n_arr.tobytes(), 34962)
            bv_t = add_view(t_arr.tobytes(), 34962)
            bv_i = add_view(i_arr.tobytes(), 34963)

            acc_v = len(accessors)
            accessors.append({
                "bufferView": bv_v, "componentType": 5126, "count": len(v_arr), "type": "VEC3",
                "min": [float(v_arr[:, k].min()) for k in range(3)],
                "max": [float(v_arr[:, k].max()) for k in range(3)],
            })
            acc_n = len(accessors)
            accessors.append({"bufferView": bv_n, "componentType": 5126, "count": len(n_arr), "type": "VEC3"})
            acc_t = len(accessors)
            accessors.append({"bufferView": bv_t, "componentType": 5126, "count": len(t_arr), "type": "VEC2"})
            acc_i = len(accessors)
            accessors.append({"bufferView": bv_i, "componentType": 5125, "count": len(i_arr), "type": "SCALAR"})

            primitives.append({
                "attributes": {"POSITION": acc_v, "NORMAL": acc_n, "TEXCOORD_0": acc_t},
                "indices": acc_i,
                "material": mat_idx_map[mat_name],
            })

        bin_path = out_gltf.with_suffix(".bin")
        bin_path.write_bytes(bytes(buf))
        doc = {
            "asset": {"version": "2.0", "generator": "build_soho_first_pass_assets.py"},
            "scene": 0,
            "scenes": [{"nodes": [0]}],
            "nodes": [{"name": name, "mesh": 0}],
            "meshes": [{"name": name, "primitives": primitives}],
            "materials": materials,
            "buffers": [{"uri": bin_path.name, "byteLength": len(buf)}],
            "bufferViews": buffer_views,
            "accessors": accessors,
        }
        out_gltf.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")


def extract_polyhaven_facade_subset() -> Path:
    """Create a lightweight glTF containing 3 verified modular_factory_facade pieces for clean UE import.

    Reuses the exact verified Poly Haven binary buffer and textures (no geometry modification).
    """
    src_dir = PH_DIR / "modular_factory_facade"
    src_gltf = src_dir / "modular_factory_facade_1k.gltf"
    d = json.loads(src_gltf.read_text(encoding="utf-8"))
    # Select 4 key architectural nodes: plain brick wall, large window wall + matching window frame/glass, recessed door wall
    keep_names = [
        "wall_standard_standard_01",
        "wall_window_centered_large_01",
        "window_centered_large_01",
        "wall_door_recessed_large_01",
    ]
    nodes_out = []
    for nm in keep_names:
        node = next(n for n in d["nodes"] if n.get("name") == nm)
        n_copy = dict(node)
        n_copy["translation"] = [1.5, 0.0, 0.0]  # center X around 0 (source X is [-3, 0])
        nodes_out.append(n_copy)
    d_sub = dict(d)
    d_sub["nodes"] = nodes_out
    d_sub["scenes"] = [{"name": "SohoFacadeSubset", "nodes": list(range(len(nodes_out)))}]
    d_sub["scene"] = 0
    # Write directly inside modular_factory_facade so relative URIs to .bin and textures/*.jpg resolve identically
    out_path = src_dir / "soho_facade_subset_1k.gltf"
    out_path.write_text(json.dumps(d_sub) + "\n", encoding="utf-8")
    return out_path


def build_bespoke_meshes() -> dict[str, str]:
    """Generate tabletop-scaled Soho architectural meshes (base-center pivot Z=0) as glTF 2.0."""
    MESH_OUT.mkdir(parents=True, exist_ok=True)
    colors = {
        "brick": (0.45, 0.20, 0.15, 1.0),
        "roof_slate": (0.12, 0.17, 0.24, 1.0),
        "trim": (0.36, 0.34, 0.32, 1.0),
        "window_glow": (0.88, 0.56, 0.22, 1.0),
        "window_frame": (0.14, 0.14, 0.16, 1.0),
        "iron": (0.10, 0.11, 0.13, 1.0),
        "stone": (0.28, 0.31, 0.36, 1.0),
        "wood": (0.26, 0.18, 0.13, 1.0),
        "awning_a": (0.58, 0.24, 0.16, 1.0),
        "awning_b": (0.76, 0.64, 0.44, 1.0),
        "terracotta": (0.54, 0.28, 0.20, 1.0),
    }
    written = {}

    # 1. Victorian Warehouse North Facade (240 x 88 x 186 UU, within 160-210 UU spec!)
    b = ObjBuilder()
    b.add_box_ue(-120, 120, -44, 44, 0, 146, "brick", 90.0)
    b.add_box_ue(-124, 124, -46, 48, 0, 14, "stone", 80.0)       # stone plinth
    b.add_box_ue(-125, 125, -47, 49, 72, 79, "trim", 80.0)       # stringcourse
    b.add_box_ue(-126, 126, -48, 51, 140, 148, "trim", 80.0)     # cornice
    b.add_prism_roof_ue(-124, 124, -48, 48, 148, 186, "roof_slate", "brick", 90.0)
    # Recessed glowing amber Victorian windows on both stories (+Y front)
    for wx in (-76, 0, 76):
        for wz0, wz1 in ((24, 62), (90, 130)):
            b.add_box_ue(wx - 22, wx + 22, 43, 47, wz0 - 4, wz0, "trim", 60.0)   # sill
            b.add_box_ue(wx - 22, wx + 22, 43, 47, wz1, wz1 + 5, "trim", 60.0)   # lintel
            b.add_box_ue(wx - 20, wx + 20, 42.5, 45.5, wz0, wz1, "window_frame", 60.0)
            b.add_box_ue(wx - 16, wx + 16, 44.0, 46.2, wz0 + 3, wz1 - 3, "window_glow", 60.0)
            # Mullion cross
            b.add_box_ue(wx - 1.5, wx + 1.5, 45.8, 47.0, wz0, wz1, "window_frame", 40.0)
            b.add_box_ue(wx - 18, wx + 18, 45.8, 47.0, 0.5 * (wz0 + wz1) - 1.5, 0.5 * (wz0 + wz1) + 1.5, "window_frame", 40.0)
    p = MESH_OUT / "SM_Env_SohoWarehouseNorth.gltf"
    b.write_gltf(p, "SM_Env_SohoWarehouseNorth", colors)
    written["SM_Env_SohoWarehouseNorth"] = str(p)

    # 2. Victorian Side Brick Wall (148 x 22 x 68 UU, within 45-90 UU spec!)
    b = ObjBuilder()
    b.add_box_ue(-74, 74, -11, 11, 0, 62, "brick", 75.0)
    b.add_box_ue(-76, 76, -13, 13, 62, 68, "trim", 75.0)  # coping stone
    for px in (-72, 0, 72):
        b.add_box_ue(px - 8, px + 8, -14, 14, 0, 74, "brick", 75.0)
        b.add_box_ue(px - 10, px + 10, -16, 16, 74, 80, "trim", 75.0)
    p = MESH_OUT / "SM_Env_SohoWarehouseSideWall.gltf"
    b.write_gltf(p, "SM_Env_SohoWarehouseSideWall", colors)
    written["SM_Env_SohoWarehouseSideWall"] = str(p)

    # 3. Victorian Wrought-Iron Fence (136 x 14 x 60 UU, within 45-90 UU spec!)
    b = ObjBuilder()
    b.add_box_ue(-68, 68, -7, 7, 0, 16, "stone", 70.0)
    b.add_box_ue(-68, 68, -2, 2, 22, 25, "iron", 50.0)
    b.add_box_ue(-68, 68, -2, 2, 50, 53, "iron", 50.0)
    for rx in range(-64, 65, 16):
        b.add_box_ue(rx - 1.6, rx + 1.6, -1.6, 1.6, 16, 58, "iron", 40.0)
        b.add_box_ue(rx - 2.6, rx + 2.6, -2.6, 2.6, 56, 60, "iron", 40.0)
    for px in (-68, 68):
        b.add_box_ue(px - 5, px + 5, -5, 5, 0, 66, "iron", 50.0)
    p = MESH_OUT / "SM_Env_SohoIronFence.gltf"
    b.write_gltf(p, "SM_Env_SohoIronFence", colors)
    written["SM_Env_SohoIronFence"] = str(p)

    # 4. Victorian Market Stall & Striped Awning (118 x 62 x 82 UU, landmark over SO13 shifted to north frame edge)
    b = ObjBuilder()
    # Wooden stall counter & crates
    b.add_box_ue(-54, 54, -24, 24, 0, 30, "wood", 60.0)
    b.add_box_ue(-58, 58, -28, 28, 28, 33, "wood", 60.0)
    # 4 corner timber/iron posts
    for px in (-52, 52):
        for py in (-22, 22):
            b.add_box_ue(px - 3, px + 3, py - 3, py + 3, 0, 74 if py < 0 else 64, "iron", 50.0)
    # Striped sloped canvas awning (5 alternating stripes)
    xs = [-60, -36, -12, 12, 36, 60]
    for i in range(5):
        mat = "awning_a" if i % 2 == 0 else "awning_b"
        x0, x1 = xs[i], xs[i + 1]
        # Sloped roof panel
        b.add_quad_ue((x0, -30, 82), (x1, -30, 82), (x1, 32, 62), (x0, 32, 62),
                      (0, 0), (1, 0), (1, 1), (0, 1), mat)
        # Front valance flap
        b.add_quad_ue((x0, 32, 62), (x1, 32, 62), (x1, 32, 54), (x0, 32, 54),
                      (0, 0), (1, 0), (1, 0.25), (0, 0.25), mat)
    p = MESH_OUT / "SM_Env_SohoMarketAwning.gltf"
    b.write_gltf(p, "SM_Env_SohoMarketAwning", colors)
    written["SM_Env_SohoMarketAwning"] = str(p)

    # 5. Brick Chimney Stack with 4 Terracotta Pots (48 x 26 x 64 UU)
    b = ObjBuilder()
    b.add_box_ue(-24, 24, -13, 13, 0, 44, "brick", 60.0)
    b.add_box_ue(-27, 27, -16, 16, 42, 48, "trim", 60.0)
    for cx in (-16, -5.5, 5.5, 16):
        b.add_box_ue(cx - 3.6, cx + 3.6, -3.6, 3.6, 48, 62, "terracotta", 30.0)
        b.add_box_ue(cx - 4.4, cx + 4.4, -4.4, 4.4, 60, 64, "terracotta", 30.0)
    p = MESH_OUT / "SM_Env_SohoChimneyStack.gltf"
    b.write_gltf(p, "SM_Env_SohoChimneyStack", colors)
    written["SM_Env_SohoChimneyStack"] = str(p)

    # 6. Flat ConceptSheet mesh at Z=-6.0 ([-2100..2100] x [-2200..2200])
    b = ObjBuilder()
    b.add_quad_ue((-2100, -2200, -6.0), (2100, -2200, -6.0), (2100, 2200, -6.0), (-2100, 2200, -6.0),
                  (0, 0), (1, 0), (1, 1), (0, 1), "stone")
    p = MESH_OUT / "SM_Soho_ConceptSheet.gltf"
    b.write_gltf(p, "SM_Soho_ConceptSheet", colors)
    written["SM_Soho_ConceptSheet"] = str(p)

    # 7. Extract 4 verified Poly Haven facade pieces into a lightweight glTF next to modular_factory_facade.bin
    written["soho_facade_subset"] = str(extract_polyhaven_facade_subset())
    return written


def main():
    field_path = build_scene_field()
    print(f"scene-field: {field_path} sha256={sha256(field_path.read_bytes()).hexdigest()[:16]}")
    meta = build_paste_plates()
    print(f"paste PlateB: {meta['plateB']['path']} {meta['plateB']['size']} sha256={meta['plateB']['sha256'][:16]}")
    print(f"paste Anim:   {meta['anim']['path']} {meta['anim']['size']}")
    print(f"paste Water:  {meta['water']['path']} {meta['water']['size']}")
    print(f"flow Thames rectPx: {meta['flowThamesRectPx']}")
    meshes = build_bespoke_meshes()
    for k, v in meshes.items():
        print(f"mesh {k}: {v}")


if __name__ == "__main__":
    main()
