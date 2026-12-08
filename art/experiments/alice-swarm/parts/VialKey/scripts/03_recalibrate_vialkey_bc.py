"""Fast 4K PBR texture recalibration for SM_Alice_VialKey from already-baked work/raw_*.png:
- Classic: deep translucent-look cobalt-blue faceted glass (#1E5CA8 with rich sapphire liquid depth + crisp bright highlights),
  aged tan cork, rich stitched espresso leather holster, antique-brass skeleton key.
- JabberwockDark: deep gothic ruby-crimson potion vial (#8A1424 with dark wine depth + crisp ruby specular highlights),
  blackened obsidian stitched leather (#18161B), tarnished oxidized silver skeleton key!
"""
from __future__ import annotations

import sys
from pathlib import Path
import numpy as np

REPO_ROOT = Path(r"c:\Users\ren\WebstormProjects\unmached\unmached")
SWARM_ROOT = REPO_ROOT / "tools" / "art" / "modular-swarm"
if str(SWARM_ROOT) not in sys.path:
    sys.path.insert(0, str(SWARM_ROOT))
from core.env_bootstrap import bootstrap
bootstrap()
from PIL import Image, ImageFilter

HERO_DIR = REPO_ROOT / "art" / "experiments" / "alice-swarm"
PART_DIR = HERO_DIR / "parts" / "VialKey"
WORK_DIR = PART_DIR / "work"
TEX_DIR = PART_DIR / "textures"
CC0_DIR = REPO_ROOT / "art" / "material-library" / "cc0-raw"
RES = 4096


def _tile(path: Path, reps: int, mode="L"):
    im = Image.open(path).convert(mode)
    ts = RES // reps
    im = im.resize((ts, ts), Image.Resampling.LANCZOS)
    out = Image.new(mode, (RES, RES))
    for iy in range(reps):
        for ix in range(reps):
            out.paste(im, (ix * ts, iy * ts))
    return np.asarray(out, dtype=np.float32) / 255.0


def main():
    bc = np.asarray(Image.open(WORK_DIR / "raw_bc.png").convert("RGB"), dtype=np.float32) / 255.0
    rough_raw = np.asarray(Image.open(WORK_DIR / "raw_rough.png").convert("L"), dtype=np.float32) / 255.0
    metal_raw = np.asarray(Image.open(WORK_DIR / "raw_metal.png").convert("L"), dtype=np.float32) / 255.0
    pos = np.asarray(Image.open(WORK_DIR / "raw_pos.png").convert("RGB"), dtype=np.float32) / 255.0

    loc_y = pos[..., 0] * 0.12 - 0.06
    loc_z = pos[..., 1] * 0.16 - 0.14
    R, G, B = bc[..., 0], bc[..., 1], bc[..., 2]
    luma = 0.2126 * R + 0.7152 * G + 0.0722 * B

    # Masks
    blue_score = np.clip((B - R - 0.020) / 0.075, 0.0, 1.0)
    spec_glass = np.clip((luma - 0.40) / 0.18, 0.0, 1.0) * np.clip((B - R + 0.035) / 0.08, 0.0, 1.0) * (loc_y < 0.010) * (loc_z < -0.026)
    mask_glass = np.clip(np.maximum(blue_score, spec_glass), 0.0, 1.0) * (loc_y < 0.016).astype(np.float32)

    cork_zone = ((loc_y < 0.008) & (loc_z > -0.038) & (loc_z < -0.005)).astype(np.float32)
    warm_tan = np.clip((R - B - 0.06) / 0.12, 0.0, 1.0) * np.clip((luma - 0.20) / 0.16, 0.0, 1.0)
    mask_cork = np.clip(cork_zone * warm_tan * (1.0 - mask_glass), 0.0, 1.0)

    brass_color = np.clip((R - B - 0.04) / 0.12, 0.0, 1.0) * np.clip((G - B - 0.02) / 0.10, 0.0, 1.0)
    brass_key_zone = np.clip((loc_y - 0.002) / 0.008, 0.0, 1.0) * (loc_z < -0.012).astype(np.float32)
    brass_bright = np.clip((luma - 0.18) / 0.14, 0.0, 1.0) * brass_color
    mask_brass = np.clip(
        np.maximum(
            metal_raw * 1.15,
            np.maximum(brass_key_zone * np.clip((luma - 0.12) / 0.12, 0.0, 1.0), brass_bright * np.clip((loc_y + 0.02) / 0.03, 0.35, 1.0))
        ) * (1.0 - mask_glass) * (1.0 - mask_cork),
        0.0, 1.0
    )

    def _sm(m):
        return np.asarray(Image.fromarray(np.clip(m * 255.0, 0, 255).astype(np.uint8), "L").filter(ImageFilter.GaussianBlur(1.2)), dtype=np.float32) / 255.0

    mask_glass = _sm(mask_glass)
    mask_cork = _sm(mask_cork)
    mask_brass = _sm(mask_brass)
    mask_leather = np.clip(1.0 - np.clip(mask_glass + mask_cork + mask_brass, 0.0, 1.0), 0.0, 1.0)

    # === 1. Classic BC: Rich deep sapphire-cobalt glass (#154896 matching ornament_vial_key.png!) + dark espresso leather ===
    g_hi = np.clip((luma - 0.62) / 0.36, 0.0, 1.0) ** 1.6
    cobalt_deep = np.stack([
        np.clip((bc[..., 0] ** 2.20) * 0.24 + g_hi * 0.45, 0.0, 1.0),
        np.clip((bc[..., 1] ** 1.90) * 0.42 + g_hi * 0.52, 0.0, 1.0),
        np.clip((bc[..., 2] ** 1.55) * 0.72 + g_hi * 0.48, 0.0, 1.0),
    ], axis=-1)

    # Richer dark espresso leather (#3A2215) preserving bright tan stitch lines!
    stitch_hi = np.clip((luma - 0.27) / 0.20, 0.0, 1.0)
    espresso_leather = np.stack([
        np.clip(bc[..., 0] * (0.58 + 0.40 * stitch_hi), 0.0, 1.0),
        np.clip(bc[..., 1] * (0.48 + 0.42 * stitch_hi), 0.0, 1.0),
        np.clip(bc[..., 2] * (0.40 + 0.40 * stitch_hi), 0.0, 1.0),
    ], axis=-1)

    brass_classic = np.stack([
        np.clip(bc[..., 0] * 1.02 + 0.01, 0.0, 1.0),
        np.clip(bc[..., 1] * 0.96 + 0.005, 0.0, 1.0),
        np.clip(bc[..., 2] * 0.82, 0.0, 1.0),
    ], axis=-1)

    classic_bc = np.clip(
        cobalt_deep * mask_glass[..., None]
        + brass_classic * mask_brass[..., None]
        + espresso_leather * mask_leather[..., None]
        + bc * mask_cork[..., None],
        0.0, 1.0
    )

    # === 2. JabberwockDark BC: Deep Gothic Ruby-Crimson Vial (#8A1424) + Blackened Obsidian Leather + Tarnished Silver ===
    g_lum = np.clip((0.22 * R + 0.36 * G + 0.42 * B) ** 1.45, 0.0, 1.0)
    ruby_deep = np.stack([
        np.clip(g_lum * 0.92 + 0.03 + g_hi * 0.48, 0.0, 1.0),
        np.clip(g_lum * 0.075 + g_hi * 0.22, 0.0, 1.0),
        np.clip(g_lum * 0.135 + g_hi * 0.26, 0.0, 1.0),
    ], axis=-1)

    b_lum = 0.34 * R + 0.46 * G + 0.20 * B
    tarn_silver = np.stack([
        np.clip(b_lum * 0.92 + 0.015, 0.0, 1.0),
        np.clip(b_lum * 0.96 + 0.020, 0.0, 1.0),
        np.clip(b_lum * 1.04 + 0.030, 0.0, 1.0),
    ], axis=-1)

    # True blackened obsidian leather (#151419) with crisp silver-grey stitches
    black_leather = np.stack([
        np.clip((luma ** 1.80) * 0.20 + 0.006 + stitch_hi * 0.16, 0.0, 1.0),
        np.clip((luma ** 1.80) * 0.20 + 0.006 + stitch_hi * 0.16, 0.0, 1.0),
        np.clip((luma ** 1.80) * 0.24 + 0.008 + stitch_hi * 0.18, 0.0, 1.0),
    ], axis=-1)

    smoked_cork = np.clip(bc * np.array([0.64, 0.60, 0.58], dtype=np.float32), 0.0, 1.0)

    dark_bc = np.clip(
        ruby_deep * mask_glass[..., None]
        + tarn_silver * mask_brass[..., None]
        + black_leather * mask_leather[..., None]
        + smoked_cork * mask_cork[..., None],
        0.0, 1.0
    )

    Image.fromarray(np.clip(classic_bc * 255.0, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_Alice_VialKey_BC.png")
    Image.fromarray(np.clip(dark_bc * 255.0, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_Alice_VialKey_JabberwockDark_BC.png")
    print("[VialKey Recalibrate OK] Saved deep cobalt Classic & deep ruby-crimson JabberwockDark 4K BCs!", flush=True)


if __name__ == "__main__":
    main()
