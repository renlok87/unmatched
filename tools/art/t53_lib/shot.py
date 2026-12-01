"""Published frame + SHOT trace block wrapper for W5b-R / 5c-B readability measurements."""
from __future__ import annotations

import math
from pathlib import Path

from .config import TEAM_RING, lab_of


class Shot:
    """One published frame + its SHOT block (request + late section + capture) of the same client trace."""

    def __init__(self, png: Path, trace: Path):
        import numpy as np
        from qa010lib import color as C
        from qa010lib.imageio import load_rgb
        from qa010lib.projection import build_projection
        from qa010lib.trace import parse_trace
        self.png, self.trace_path = Path(png), Path(trace)
        self.rgb = load_rgb(self.png)
        self.h, self.w = self.rgb.shape[:2]
        tr = parse_trace(self.trace_path)
        self.block = tr.find_shot(None, self.png.name)
        self.board = self.block.board or tr.board
        self.proj = build_projection(self.block, 35.0, 2.0, "auto")
        self.variants = {"color": self.rgb, "gray": C.grayscale(self.rgb), "deuteranopia": C.deuteranopia(self.rgb)}
        self.lum = {k: C.relative_luminance(v) for k, v in self.variants.items()}
        self.luma_gray = C.luma_u8(self.variants["gray"])
        self.lab = C.linear_to_lab(C.u8_to_linear(self.rgb))
        self.text = self.trace_path.read_text(encoding="utf-8", errors="replace")
        self.np = np
        self.fighters = {f.fighter_id: f for f in self.block.fighters if f.alive}
        self.rings = {m.group(1): {"team": m.group(2), "look": m.group(3), "mode": m.group(4), "shape": m.group(5),
                                   "shown": m.group(6) == "1"} for m in TEAM_RING.finditer(self.text)}

    # -- projection of world samples to a pixel set
    def pixels(self, pts):
        """Unique (y, x) integer pixels of the projected world points (inside the frame)."""
        cam = self.proj.camera
        out = set()
        for p in pts:
            s = cam.project(p)
            if s is None:
                continue
            x, y = int(math.floor(s[0])), int(math.floor(s[1]))
            if 0 <= x < self.w and 0 <= y < self.h:
                out.add((y, x))
        return out

    def mask_of(self, pix):
        m = self.np.zeros((self.h, self.w), dtype=bool)
        if pix:
            ys, xs = zip(*pix)
            m[list(ys), list(xs)] = True
        return m

    def de_to(self, rgb) -> "object":
        target = lab_of(self.np.array(rgb, dtype=self.np.uint8).reshape(1, 1, 3))[0, 0]
        return self.np.linalg.norm(self.lab - target, axis=-1)

    def med_lum(self, mask, variant="color"):
        v = self.lum[variant][mask]
        return float(self.np.median(v)) if v.size else None

    def med_rgb(self, mask):
        v = self.rgb[mask]
        return [float(x) for x in self.np.median(v.reshape(-1, 3), axis=0)] if v.size else None

    def widgets(self, wid: str):
        return [w for w in self.block.widgets if w.get("id") == wid]
