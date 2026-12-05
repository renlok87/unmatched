#!/usr/bin/env python3
"""Generate pixel-exact C0 (Fitx1.45, -55 deg / 35 deg HFOV) paint-guide PNGs from UE5 3D base renders.

Masks ONLY the inner board playfield (+/-mapHX, +/-mapHY, z=0) with flat matte #808080 grey,
leaving the real 3D frame (SM_MapFrame002) and all real 3D EnvLayout buildings/trees/bridges
intact so image-generator paints over the EXACT UE5 camera geometry with ~identity homography.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(HERE))
import build_universal_concept_paste as cp  # noqa: E402

C0_BASES_DIR = REPO / "art" / "mapkit-library" / "concept-paste-29" / "c0-bases"
C0_GUIDES_DIR = REPO / "art" / "mapkit-library" / "concept-paste-29" / "c0-guides"


def make_guide(slug: str, bases_dir: Path = C0_BASES_DIR, guides_dir: Path = C0_GUIDES_DIR) -> Path | None:
    src_png = bases_dir / slug / "bench-Fitx1p45-1920x1080.png"
    src_jpg = bases_dir / slug / "bench-Fitx1p45-1920x1080.jpg"
    src = src_png if src_png.is_file() else (src_jpg if src_jpg.is_file() else None)
    if src is None:
        return None

    info = cp.lookup_board(slug)
    cls = cp.BOARD_CLASSES[info["sizeClass"]]
    cam = cp.PinholeCam(cls["dConceptUU"], w=cp.C0_W, h=cp.C0_H)

    # Project exact inner playfield corners (inset slightly by 1 UU so the real 3D frame stays 100% visible)
    mhx = cls["mapHX"] - 1.0
    mhy = cls["mapHY"] - 1.0
    pts_in = np.array([[-mhx, -mhy, 0.5], [mhx, -mhy, 0.5], [mhx, mhy, 0.5], [-mhx, mhy, 0.5]], dtype=np.float64)
    px_in, _ = cam.project(pts_in)

    im = Image.open(src).convert("RGB")
    if im.size != (cp.C0_W, cp.C0_H):
        im = im.resize((cp.C0_W, cp.C0_H), Image.Resampling.LANCZOS)

    draw = ImageDraw.Draw(im)
    poly = [(float(x), float(y)) for x, y in px_in]
    draw.polygon(poly, fill=(128, 128, 128))
    # Crisp 2px dark bevel line right along the inner frame edge so AI respects the exact aperture boundary
    draw.polygon(poly, outline=(36, 30, 26))

    guides_dir.mkdir(parents=True, exist_ok=True)
    out = guides_dir / f"{slug}_c0_guide.png"
    im.save(out, format="PNG")
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--slugs", default="all", help="Comma-separated slugs or 'all' (processes all rendered C0 bases)")
    args = ap.parse_args()

    if args.slugs == "all":
        slugs = sorted(p.name for p in C0_BASES_DIR.iterdir() if p.is_dir()) if C0_BASES_DIR.is_dir() else []
    else:
        slugs = [s.strip() for s in args.slugs.split(",") if s.strip()]

    made = 0
    for s in slugs:
        out = make_guide(s)
        if out:
            made += 1
            print(f"OK {s}: {out.relative_to(REPO)}")
        else:
            print(f"SKIP {s}: no Fitx1.45 base yet")
    print(f"Generated {made} C0 paint guides.")


if __name__ == "__main__":
    main()
