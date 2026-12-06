"""Generate tileable procedural detail maps for Beowulf Armor (system Python: numpy + PIL).

Outputs into parts/Armor/textures/:
  T_Chainmail_N.png  (2K OpenGL normal, tileable 16 x 16 riveted 4-in-1 rings)
  T_Chainmail_H.png  (2K height / cavity, 0 = gap)
  T_Chainmail_Mask.png (2K ring coverage: 1 = metal, 0 = gap)
  T_Knotwork_N.png   (2048 x 512 OpenGL normal: 3-strand Norse plait between raised rims)
  T_Knotwork_H.png   (2048 x 512 height / cavity)
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from PIL import Image

OUT = Path(__file__).resolve().parents[1] / "textures"
OUT.mkdir(parents=True, exist_ok=True)


def height_to_normal(h: np.ndarray, strength: float, wrap: bool = True) -> np.ndarray:
    if wrap:
        dx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 0.5
        dy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * 0.5
    else:
        dx = np.gradient(h, axis=1)
        dy = np.gradient(h, axis=0)
    # image row index grows downward; OpenGL green = +V (up) => flip dy sign
    nx = -dx * strength
    ny = dy * strength
    nz = np.ones_like(h)
    ln = np.sqrt(nx * nx + ny * ny + nz * nz)
    n = np.stack([nx / ln, ny / ln, nz / ln], axis=-1)
    return np.clip((n * 0.5 + 0.5) * 255.0 + 0.5, 0, 255).astype(np.uint8)


def chainmail(res: int = 2048, rings_x: int = 16) -> None:
    """European 4-in-1 mail: rows offset by half a pitch, each ring tilted so it overlaps the next row."""
    pitch = res / rings_x               # horizontal ring pitch (px)
    row_h = pitch * 0.5                 # rows are half a pitch apart vertically
    rows = int(round(res / row_h))
    R = pitch * 0.47                    # ring mean radius
    w = pitch * 0.115                   # wire half-thickness
    yy, xx = np.mgrid[0:res, 0:res].astype(np.float32)
    H = np.full((res, res), -1.0, dtype=np.float32)
    for r in range(-1, rows + 1):
        cy = (r + 0.5) * row_h
        off = 0.5 * pitch if (r % 2) else 0.0
        tilt = 0.55 if (r % 2) else -0.55   # alternate tilt direction (over / under)
        for c in range(-1, rings_x + 1):
            cx = c * pitch + off + 0.5 * pitch
            # wrapped deltas for tileability
            dx = (xx - cx + res / 2) % res - res / 2
            dy = (yy - cy + res / 2) % res - res / 2
            ex = dx / 1.0
            ey = dy / 0.80                 # rings seen slightly foreshortened (tilted)
            d = np.sqrt(ex * ex + ey * ey)
            t = (d - R) / w
            prof = np.where(np.abs(t) < 1.0, np.sqrt(np.clip(1.0 - t * t, 0, 1)), -1.0)
            # tilt: one side of the ring rises, giving the overlapping scale-like read
            lift = np.where(prof > -1.0, prof * 0.85 + 0.35 + tilt * (dx / pitch) + 0.25 * (dy / pitch), -1.0)
            H = np.maximum(H, lift)
    mask = (H > -1.0).astype(np.float32)
    Hn = np.where(mask > 0, H, H[mask > 0].min() - 0.35)
    Hn = (Hn - Hn.min()) / (Hn.max() - Hn.min() + 1e-6)
    # slight rivet dot at each ring's overlap point: skip (sub-pixel at board distance)
    Image.fromarray(height_to_normal(Hn * 9.0, 1.0)).save(OUT / "T_Chainmail_N.png")
    Image.fromarray((Hn * 255).astype(np.uint8)).save(OUT / "T_Chainmail_H.png")
    # soften mask edges a touch (AA)
    m = mask.copy()
    m = (m + np.roll(m, 1, 0) + np.roll(m, -1, 0) + np.roll(m, 1, 1) + np.roll(m, -1, 1)) / 5.0
    Image.fromarray((m * 255).astype(np.uint8)).save(OUT / "T_Chainmail_Mask.png")
    print("chainmail ok", mask.mean())


def knotwork(w: int = 2048, h: int = 512, periods: int = 4) -> None:
    """3-strand plait (true over/under from a 3D braid) between two raised rims; tileable in U."""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    v = 1.0 - yy / (h - 1)              # 0 bottom .. 1 top
    u = xx / w * periods * 2.0 * math.pi
    rim = 0.13                          # rim band fraction on each side
    inner_lo, inner_hi = rim + 0.03, 1.0 - rim - 0.03
    amp = (inner_hi - inner_lo) * 0.5 * 0.80
    mid = (inner_hi + inner_lo) * 0.5
    sw = (inner_hi - inner_lo) * 0.105  # strand half width (v units)
    H = np.full((h, w), 0.0, dtype=np.float32)
    best = np.full((h, w), -9.0, dtype=np.float32)
    for k in range(3):
        ph = u + 2.0 * math.pi * k / 3.0
        # sample curve distance approximately via vertical distance scaled by slope
        yc = mid + amp * np.sin(ph)
        slope = amp * np.cos(ph) * (periods * 2.0 * math.pi / w) * (h - 1)  # dv/dx in px units
        dv = (v - yc) * (h - 1)
        dist = np.abs(dv) / np.sqrt(1.0 + slope * slope)
        t = dist / (sw * (h - 1))
        prof = np.where(t < 1.0, np.sqrt(np.clip(1 - t * t, 0, 1)), -9.0)
        depth = 0.5 * np.sin(2.0 * ph)  # braid depth => over / under
        val = np.where(prof > -9.0, prof * 0.6 + depth * 0.55 + 0.6, -9.0)
        # groove line along strand centre gives the classic double-line carving
        groove = np.where(t < 0.18, -0.12 * (1 - t / 0.18), 0.0)
        val = np.where(prof > -9.0, val + groove, val)
        best = np.maximum(best, val)
    H = np.where(best > -9.0, best, 0.0)
    # rims
    rim_lo = np.clip(1.0 - np.abs((v - rim * 0.5) / (rim * 0.5)), 0, 1)
    rim_hi = np.clip(1.0 - np.abs((v - (1 - rim * 0.5)) / (rim * 0.5)), 0, 1)
    rims = np.sqrt(np.maximum(rim_lo, rim_hi)) * 1.1
    H = np.maximum(H, rims)
    # beads on rims every quarter period
    nb = periods * 6
    for i in range(nb):
        cx = (i + 0.5) / nb * w
        for cyv in (rim * 0.5, 1 - rim * 0.5):
            cy = (1 - cyv) * (h - 1)
            dx = (xx - cx + w / 2) % w - w / 2
            d = np.sqrt(dx * dx + (yy - cy) ** 2) / (rim * 0.42 * h)
            bead = np.where(d < 1, np.sqrt(np.clip(1 - d * d, 0, 1)) * 1.35, 0)
            H = np.maximum(H, bead)
    H = (H - H.min()) / (H.max() - H.min() + 1e-6)
    Image.fromarray(height_to_normal(H * 7.0, 1.0)).save(OUT / "T_Knotwork_N.png")
    Image.fromarray((H * 255).astype(np.uint8)).save(OUT / "T_Knotwork_H.png")
    print("knotwork ok")


if __name__ == "__main__":
    import sys as _s
    if "knot" not in _s.argv:
        chainmail()
    knotwork()
