"""Generate high-resolution Wonderland floral/scrollwork filigree height maps for Alice's Vorpal Blade & Scabbard.

Outputs into `art/experiments/alice-swarm/parts/VorpalWeaponsProps/work/`:
  - vorpal_fuller_filigree.png       (1024x4096, height map: 255 = raised bright steel, 0 = deep etched recess)
  - crossguard_filigree.png          (1024x1024, baroque scrollwork & diamond escutcheon ornament)
  - scabbard_locket_filigree.png     (1024x512,  Victorian border filigree for brass locket & chape)
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[6]
SWARM_TOOLS = REPO / "tools" / "art" / "modular-swarm"
if str(SWARM_TOOLS) not in sys.path:
    sys.path.insert(0, str(SWARM_TOOLS))

from core.env_bootstrap import bootstrap  # noqa: E402

bootstrap()

import numpy as np  # noqa: E402
from PIL import Image, ImageDraw, ImageFilter  # noqa: E402

WORK_DIR = Path(__file__).resolve().parents[1] / "work"
WORK_DIR.mkdir(parents=True, exist_ok=True)


def _cubic_bezier(p0, p1, p2, p3, n: int = 48):
    pts = []
    for i in range(n + 1):
        t = i / n
        mt = 1.0 - t
        x = mt**3 * p0[0] + 3 * mt**2 * t * p1[0] + 3 * mt * t**2 * p2[0] + t**3 * p3[0]
        y = mt**3 * p0[1] + 3 * mt**2 * t * p1[1] + 3 * mt * t**2 * p2[1] + t**3 * p3[1]
        pts.append((x, y))
    return pts


def _draw_tapered_stroke(draw: ImageDraw.ImageDraw, pts, w_start: float, w_mid: float, w_end: float, fill: int):
    n = len(pts) - 1
    if n <= 0:
        return
    for i in range(n):
        t = i / max(1, n)
        if t < 0.5:
            u = t * 2.0
            w = w_start * (1.0 - u) + w_mid * u
        else:
            u = (t - 0.5) * 2.0
            w = w_mid * (1.0 - u) + w_end * u
        r = max(1.0, w * 0.5)
        x0, y0 = pts[i]
        x1, y1 = pts[i + 1]
        draw.line([(x0, y0), (x1, y1)], fill=fill, width=max(1, int(round(w))))
        draw.ellipse([x0 - r, y0 - r, x0 + r, y0 + r], fill=fill)
    xe, ye = pts[-1]
    re = max(1.0, w_end * 0.5)
    draw.ellipse([xe - re, ye - re, xe + re, ye + re], fill=fill)


def _draw_spiral(draw: ImageDraw.ImageDraw, cx: float, cy: float, r_outer: float, r_inner: float,
                 theta0: float, turns: float, direction: float, w_outer: float, w_inner: float, fill: int,
                 steps: int = 56):
    pts = []
    for i in range(steps + 1):
        t = i / steps
        ang = theta0 + direction * turns * 2.0 * math.pi * t
        r = r_outer * ((r_inner / max(1e-3, r_outer)) ** t)
        pts.append((cx + math.cos(ang) * r, cy + math.sin(ang) * r))
    _draw_tapered_stroke(draw, pts, w_outer, 0.72 * w_outer + 0.28 * w_inner, w_inner, fill)
    # Tight berry dot in the spiral eye
    ex, ey = pts[-1]
    br = max(2.0, w_inner * 0.95)
    draw.ellipse([ex - br, ey - br, ex + br, ey + br], fill=fill)


def _draw_leaf(draw: ImageDraw.ImageDraw, x0: float, y0: float, angle: float, length: float, width: float, fill: int):
    ca, sa = math.cos(angle), math.sin(angle)
    nx, ny = -sa, ca
    p0 = (x0, y0)
    p3 = (x0 + ca * length, y0 + sa * length)
    c1a = (x0 + ca * length * 0.35 + nx * width, y0 + sa * length * 0.35 + ny * width)
    c2a = (x0 + ca * length * 0.75 + nx * width * 0.45, y0 + sa * length * 0.75 + ny * width * 0.45)
    c1b = (x0 + ca * length * 0.35 - nx * width * 0.8, y0 + sa * length * 0.35 - ny * width * 0.8)
    c2b = (x0 + ca * length * 0.75 - nx * width * 0.35, y0 + sa * length * 0.75 - ny * width * 0.35)
    poly = _cubic_bezier(p0, c1a, c2a, p3, 18) + list(reversed(_cubic_bezier(p0, c1b, c2b, p3, 18)))
    draw.polygon(poly, fill=fill)


def _draw_spade(draw: ImageDraw.ImageDraw, cx: float, cy: float, scale: float, fill: int, invert: bool = False):
    sgn = -1.0 if invert else 1.0
    # Pointed top + two lush lobes + flared stem
    pts = []
    # Right side from top point to bottom cusp
    top = (cx, cy - sgn * 1.15 * scale)
    c1 = (cx + 0.28 * scale, cy - sgn * 0.45 * scale)
    c2 = (cx + 1.05 * scale, cy + sgn * 0.05 * scale)
    lobe_r = (cx + 0.62 * scale, cy + sgn * 0.68 * scale)
    c3 = (cx + 0.35 * scale, cy + sgn * 0.92 * scale)
    c4 = (cx + 0.14 * scale, cy + sgn * 0.62 * scale)
    neck_r = (cx + 0.10 * scale, cy + sgn * 0.42 * scale)
    stem_r = (cx + 0.34 * scale, cy + sgn * 1.05 * scale)
    stem_l = (cx - 0.34 * scale, cy + sgn * 1.05 * scale)
    neck_l = (cx - 0.10 * scale, cy + sgn * 0.42 * scale)
    lobe_l = (cx - 0.62 * scale, cy + sgn * 0.68 * scale)

    right_upper = _cubic_bezier(top, c1, c2, lobe_r, 20)
    right_lower = _cubic_bezier(lobe_r, c3, c4, neck_r, 12)
    left_lower = _cubic_bezier(neck_l, (cx - 0.14 * scale, cy + sgn * 0.62 * scale),
                               (cx - 0.35 * scale, cy + sgn * 0.92 * scale), lobe_l, 12)
    left_upper = _cubic_bezier(lobe_l, (cx - 1.05 * scale, cy + sgn * 0.05 * scale),
                               (cx - 0.28 * scale, cy - sgn * 0.45 * scale), top, 20)
    poly = right_upper + right_lower + [stem_r, stem_l] + left_lower + left_upper
    draw.polygon(poly, fill=fill)


def _draw_rose(draw: ImageDraw.ImageDraw, cx: float, cy: float, r: float, fill_hi: int, fill_lo: int):
    # 5 outer petals
    for k in range(5):
        a = k * 2.0 * math.pi / 5.0 - math.pi / 2.0
        px = cx + math.cos(a) * r * 0.56
        py = cy + math.sin(a) * r * 0.56
        pr = r * 0.52
        draw.ellipse([px - pr, py - pr, px + pr, py + pr], fill=fill_hi)
    # Recessed inner ring
    ir = r * 0.52
    draw.ellipse([cx - ir, cy - ir, cx + ir, cy + ir], fill=fill_lo)
    # 5 inner petals offset
    for k in range(5):
        a = (k + 0.5) * 2.0 * math.pi / 5.0 - math.pi / 2.0
        px = cx + math.cos(a) * r * 0.26
        py = cy + math.sin(a) * r * 0.26
        pr = r * 0.26
        draw.ellipse([px - pr, py - pr, px + pr, py + pr], fill=fill_hi)
    # Tiny recessed center + bright stamen pip
    draw.ellipse([cx - r * 0.16, cy - r * 0.16, cx + r * 0.16, cy + r * 0.16], fill=fill_lo)
    draw.ellipse([cx - r * 0.08, cy - r * 0.08, cx + r * 0.08, cy + r * 0.08], fill=fill_hi)


def _bevel_height(mask_u8: np.ndarray, blur_px: float = 2.2) -> np.ndarray:
    """Turn crisp binary/antialiased ornament artwork into a realistic beveled relief height map (0..1)."""
    # High values = raised polished metal (1.0), low values = recessed etched background (~0.12..0.20)
    im = Image.fromarray(mask_u8, mode="L")
    soft1 = np.asarray(im.filter(ImageFilter.GaussianBlur(radius=blur_px)), dtype=np.float32) / 255.0
    soft2 = np.asarray(im.filter(ImageFilter.GaussianBlur(radius=blur_px * 2.4)), dtype=np.float32) / 255.0
    sharp = mask_u8.astype(np.float32) / 255.0
    # Crisp rounded-edge relief profile
    h = np.clip(0.55 * sharp + 0.35 * soft1 + 0.10 * soft2, 0.0, 1.0)
    # Subtle stippled micro-texture in the acid-etched recessed bed ONLY
    rng = np.random.default_rng(42)
    stipple = rng.normal(0.0, 0.045, size=h.shape).astype(np.float32)
    bed_mask = np.clip(1.0 - h * 1.4, 0.0, 1.0)
    h = np.clip(h * 0.84 + 0.16 + stipple * bed_mask, 0.02, 1.0)
    return h


def generate_vorpal_fuller_filigree() -> Path:
    """Generate 512x4096 Wonderland floral/scrollwork filigree panel matched to the physical 1:24 fuller aspect ratio.

    Each of the 18 ornate bays maps to ~1.5 cm wide x 2.4 cm tall on the actual steel fuller,
    keeping every rose, spade, and spiral volute crisp and naturally proportioned (zero vertical stretch!).
    """
    W, H = 512, 4096
    img = Image.new("L", (W, H), 255)
    draw = ImageDraw.Draw(img)

    def panel_half_width(y: float) -> float:
        t = y / H  # 0 at tip (top), 1 at base (bottom)
        if t < 0.025:
            return 0.0
        if t < 0.075:
            u = (t - 0.025) / 0.050
            return 185.0 * (u ** 0.72)
        if t > 0.978:
            u = (1.0 - t) / 0.022
            return 205.0 * (u ** 0.55)
        return 185.0 + 20.0 * ((t - 0.075) / 0.903)

    # Carve recessed acid-etched bed
    left_pts, right_pts = [], []
    for yi in range(int(0.025 * H), int(0.996 * H), 4):
        hw = panel_half_width(yi)
        left_pts.append((W * 0.5 - hw, yi))
        right_pts.append((W * 0.5 + hw, yi))
    draw.polygon(left_pts + list(reversed(right_pts)), fill=0)

    # Continuous bright hairline inner frame around the recessed panel
    in_l, in_r = [], []
    for yi in range(int(0.036 * H), int(0.986 * H), 4):
        hw = max(0.0, panel_half_width(yi) - 16.0)
        in_l.append((W * 0.5 - hw, yi))
        in_r.append((W * 0.5 + hw, yi))
    inner_poly = in_l + list(reversed(in_r))
    draw.polygon(inner_poly, outline=255, width=6)

    # 18 finely proportioned Wonderland botanical bays along the fuller
    y_top = 0.088 * H
    y_bot = 0.962 * H
    n_bays = 18
    bay_h = (y_bot - y_top) / n_bays
    cx = W * 0.5

    # Fine central vine spine
    draw.line([(cx, y_top - 45), (cx, y_bot + 30)], fill=255, width=6)

    for b in range(n_bays):
        y0 = y_top + b * bay_h
        y1 = y0 + bay_h
        ym = 0.5 * (y0 + y1)
        hw = panel_half_width(ym) - 32.0

        for side in (-1.0, 1.0):
            # Flowing baroque S-vine framing each bay
            s_curve = _cubic_bezier(
                (cx, y0 + bay_h * 0.03),
                (cx + side * hw * 0.96, y0 + bay_h * 0.22),
                (cx + side * hw * 0.96, y0 + bay_h * 0.78),
                (cx, y1 - bay_h * 0.03),
                32,
            )
            _draw_tapered_stroke(draw, s_curve, 9.0, 13.0, 9.0, 255)

            # Upper & lower counter-curling volutes
            _draw_spiral(
                draw,
                cx + side * hw * 0.50,
                y0 + bay_h * 0.27,
                r_outer=hw * 0.34,
                r_inner=hw * 0.08,
                theta0=(math.pi * 0.85 if side > 0 else math.pi * 0.15),
                turns=1.18,
                direction=(1.0 if side > 0 else -1.0),
                w_outer=9.5,
                w_inner=4.5,
                fill=255,
                steps=40,
            )
            _draw_spiral(
                draw,
                cx + side * hw * 0.50,
                y0 + bay_h * 0.73,
                r_outer=hw * 0.34,
                r_inner=hw * 0.08,
                theta0=(-math.pi * 0.85 if side > 0 else -math.pi * 0.15),
                turns=1.18,
                direction=(-1.0 if side > 0 else 1.0),
                w_outer=9.5,
                w_inner=4.5,
                fill=255,
                steps=40,
            )

            # Delicate side leaves
            _draw_leaf(draw, cx + side * hw * 0.72, y0 + bay_h * 0.44,
                       angle=(-0.48 if side > 0 else math.pi + 0.48), length=hw * 0.36, width=hw * 0.13, fill=255)
            _draw_leaf(draw, cx + side * hw * 0.72, y0 + bay_h * 0.56,
                       angle=(0.48 if side > 0 else math.pi - 0.48), length=hw * 0.36, width=hw * 0.13, fill=255)

        # Alternating rose / spade / diamond-fleur centerpiece
        if b % 3 == 0:
            draw.ellipse([cx - 46, ym - 46, cx + 46, ym + 46], fill=0)
            _draw_rose(draw, cx, ym, 40.0, 255, 0)
        elif b % 3 == 1:
            draw.ellipse([cx - 44, ym - 48, cx + 44, ym + 48], fill=0)
            _draw_spade(draw, cx, ym, 36.0, 255, invert=False)
        else:
            # Gothic Wonderland diamond star
            draw.ellipse([cx - 42, ym - 42, cx + 42, ym + 42], fill=0)
            d = 38.0
            draw.polygon([(cx, ym - d), (cx + d * 0.65, ym), (cx, ym + d), (cx - d * 0.65, ym)], fill=255)
            draw.ellipse([cx - 12, ym - 12, cx + 12, ym + 12], fill=0)
            draw.ellipse([cx - 5, ym - 5, cx + 5, ym + 5], fill=255)

        # Beaded junction collar
        draw.ellipse([cx - 16, y0 - 7, cx + 16, y0 + 7], fill=255)

    # Top gothic lancet finial spear-spade
    yt = 0.048 * H
    _draw_spade(draw, cx, yt + 62, 34.0, 255, invert=False)
    for side in (-1.0, 1.0):
        _draw_leaf(draw, cx + side * 14, yt + 96, angle=(-1.15 if side > 0 else math.pi + 1.15),
                   length=68.0, width=18.0, fill=255)

    # Bottom ricasso inverted spade anchor
    _draw_spade(draw, cx, 0.974 * H - 14, 30.0, 255, invert=True)

    h = _bevel_height(np.asarray(img, dtype=np.uint8), blur_px=1.6)
    out = WORK_DIR / "vorpal_fuller_filigree.png"
    Image.fromarray(np.clip(h * 255.0 + 0.5, 0, 255).astype(np.uint8), mode="L").save(out)
    print(f"[engravings] saved {out} ({W}x{H})", flush=True)
    return out


def generate_crossguard_filigree() -> Path:
    """Generate 1024x1024 gothic scrollwork & escutcheon filigree height map for antique-brass crossguard."""
    S = 1024
    img = Image.new("L", (S, S), 255)
    draw = ImageDraw.Draw(img)
    cx, cy = S * 0.5, S * 0.5

    # Recessed dark panel inside gothic border frame
    draw.rounded_rectangle([72, 72, S - 72, S - 72], radius=64, fill=0)
    draw.rounded_rectangle([108, 108, S - 108, S - 108], radius=48, outline=255, width=16)

    # 4-way cleanly mirrored baroque acanthus scrollwork
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            curve = _cubic_bezier(
                (cx + sx * 44, cy + sy * 44),
                (cx + sx * 195, cy + sy * 72),
                (cx + sx * 320, cy + sy * 195),
                (cx + sx * 325, cy + sy * 310),
                40,
            )
            _draw_tapered_stroke(draw, curve, 22.0, 26.0, 14.0, 255)
            # Cleanly mirrored starting angle per quadrant
            theta0 = math.atan2(sy * 0.6, sx * 1.0)
            _draw_spiral(
                draw,
                cx + sx * 255,
                cy + sy * 265,
                r_outer=108.0,
                r_inner=22.0,
                theta0=theta0,
                turns=1.20,
                direction=sx * sy,
                w_outer=22.0,
                w_inner=10.0,
                fill=255,
            )
            _draw_leaf(draw, cx + sx * 165, cy + sy * 145,
                       angle=math.atan2(sy * 0.45, sx * 1.0), length=115.0, width=38.0, fill=255)
            _draw_leaf(draw, cx + sx * 145, cy + sy * 165,
                       angle=math.atan2(sy * 1.0, sx * 0.45), length=115.0, width=38.0, fill=255)

    # Central royal spade + rose crest
    draw.ellipse([cx - 150, cy - 150, cx + 150, cy + 150], fill=0, outline=255, width=16)
    _draw_spade(draw, cx, cy, 98.0, 255, invert=False)
    _draw_rose(draw, cx, cy + 8, 36.0, 0, 255)

    h = _bevel_height(np.asarray(img, dtype=np.uint8), blur_px=3.0)
    out = WORK_DIR / "crossguard_filigree.png"
    Image.fromarray(np.clip(h * 255.0 + 0.5, 0, 255).astype(np.uint8), mode="L").save(out)
    print(f"[engravings] saved {out} ({S}x{S})", flush=True)
    return out


def generate_scabbard_locket_filigree() -> Path:
    """Generate 1024x512 seamless horizontal Victorian scrollwork border for brass locket & chape."""
    W, H = 1024, 512
    img = Image.new("L", (W, H), 255)
    draw = ImageDraw.Draw(img)

    # Top and bottom bright molded rails; central recessed scroll band
    draw.rectangle([0, 64, W, H - 64], fill=0)
    draw.line([(0, 86), (W, 86)], fill=255, width=12)
    draw.line([(0, H - 86), (W, H - 86)], fill=255, width=12)

    # 4 seamless repeating scroll bays horizontally
    n_rep = 4
    step = W / n_rep
    ym = H * 0.5
    for i in range(-1, n_rep + 1):
        x0 = i * step
        xm = x0 + 0.5 * step
        wave = _cubic_bezier(
            (x0, ym),
            (x0 + 0.25 * step, ym - 135),
            (x0 + 0.75 * step, ym + 135),
            (x0 + step, ym),
            44,
        )
        _draw_tapered_stroke(draw, wave, 18.0, 22.0, 18.0, 255)
        _draw_spiral(draw, x0 + 0.27 * step, ym + 42, 74.0, 16.0, -1.2, 1.15, 1.0, 16.0, 8.0, 255)
        _draw_spiral(draw, x0 + 0.73 * step, ym - 42, 74.0, 16.0, 1.9, 1.15, -1.0, 16.0, 8.0, 255)
        _draw_rose(draw, xm, ym, 34.0, 255, 0)

    h = _bevel_height(np.asarray(img, dtype=np.uint8), blur_px=2.2)
    out = WORK_DIR / "scabbard_locket_filigree.png"
    Image.fromarray(np.clip(h * 255.0 + 0.5, 0, 255).astype(np.uint8), mode="L").save(out)
    print(f"[engravings] saved {out} ({W}x{H})", flush=True)
    return out


if __name__ == "__main__":
    generate_vorpal_fuller_filigree()
    generate_crossguard_filigree()
    generate_scabbard_locket_filigree()
