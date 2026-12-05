#!/usr/bin/env python3
"""Generate a seamless tileable PBR swappable fabric + dermal skin micro-pore texture library.

Produces 100% periodic (wrap-seamless) maps ready for UV1 Dual-UV fabric swapping in Blender & UE5:
  - T_Fabric_WoolTwill_{N,R}.png       (diagonal Victorian tailoring wool twill)
  - T_Fabric_Pinstripe_B.png           (subtle tailored vertical chalk pinstripe mask)
  - T_Fabric_Velvet_{N,R}.png          (directional micro-pile crushed velvet)
  - T_Fabric_Brocade_{B,N,R}.png       (ornate baroque damask weave pattern)
  - T_Fabric_Linen_{N,R}.png           (crisp fine orthogonal shirting linen)
  - T_Leather_Pebble_{N,R}.png         (organic full-grain pebbled leather via periodic Voronoi)
  - T_Skin_MicroPore_N.png             (512x512 seamless dermal pore & micro-wrinkle normal map)

All normal maps are saved in OpenGL tangent space (+Y up) for Blender; import into UE5 with
`flip_green_channel=True` (NORMAL_GL) or pass `--directx` to also emit `*_N_DX.png`.

Usage:
  python generate_fabric_library.py --out-dir path/to/textures/fabrics [--size 1024] [--directx]
"""
import argparse
import math
from pathlib import Path

import numpy as np
from PIL import Image


def _save_png(arr_01: np.ndarray, path: Path) -> None:
    arr_u8 = np.clip(np.rint(arr_01 * 255.0), 0, 255).astype(np.uint8)
    Image.fromarray(arr_u8).save(path)


def _periodic_fbm(n: int, seed: int, min_freq: float, max_freq: float, power: float = 1.4) -> np.ndarray:
    """Synthesize a 100% tileable periodic noise field via band-limited 2D FFT."""
    rng = np.random.default_rng(seed)
    freqs = np.fft.fftfreq(n) * n
    fx, fy = np.meshgrid(freqs, freqs)
    fr = np.sqrt(fx * fx + fy * fy)
    mask = (fr >= min_freq) & (fr <= max_freq)
    weight = np.zeros_like(fr, dtype=np.float64)
    weight[mask] = 1.0 / np.maximum(1.0, fr[mask]) ** power
    spec = np.fft.fft2(rng.standard_normal((n, n))) * weight
    field = np.fft.ifft2(spec).real.astype(np.float32)
    field -= field.mean()
    std = float(field.std())
    if std > 1e-6:
        field /= std
    return field


def _height_to_normal(height: np.ndarray, strength: float, flip_y: bool = False) -> np.ndarray:
    gx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * (0.5 * strength)
    gy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * (0.5 * strength)
    if flip_y:
        gy = -gy
    nz = np.ones_like(height, dtype=np.float32)
    inv_l = 1.0 / np.sqrt(gx * gx + gy * gy + nz * nz)
    nrm = np.empty((*height.shape, 3), dtype=np.float32)
    nrm[..., 0] = (-gx * inv_l) * 0.5 + 0.5
    nrm[..., 1] = (-gy * inv_l) * 0.5 + 0.5
    nrm[..., 2] = (nz * inv_l) * 0.5 + 0.5
    return nrm


def _emit_normal_and_rough(out_dir: Path, stem: str, height: np.ndarray, rough_01: np.ndarray, strength: float, directx: bool) -> None:
    n_gl = _height_to_normal(height, strength=strength, flip_y=False)
    _save_png(n_gl, out_dir / f"{stem}_N.png")
    if directx:
        n_dx = _height_to_normal(height, strength=strength, flip_y=True)
        _save_png(n_dx, out_dir / f"{stem}_N_DX.png")
    r_rgb = np.repeat(np.clip(rough_01, 0.0, 1.0)[..., None], 3, axis=-1)
    _save_png(r_rgb, out_dir / f"{stem}_R.png")


def generate_all(out_dir: Path, size: int = 1024, directx: bool = False) -> list[str]:
    out_dir.mkdir(parents=True, exist_ok=True)
    y, x = np.mgrid[0:size, 0:size].astype(np.float32)
    u = x / size
    v = y / size
    written: list[str] = []

    # 1. WoolTwill: 2x2 diagonal twill weave + organic wool fiber fuzz
    k_twill = 64.0
    diag = np.sin(2.0 * math.pi * (u * k_twill + v * k_twill))
    warp = np.sin(2.0 * math.pi * u * k_twill) * 0.35
    weft = np.sin(2.0 * math.pi * v * k_twill) * 0.35
    fuzz = _periodic_fbm(size, seed=101, min_freq=8, max_freq=size * 0.35, power=1.1) * 0.28
    h_wool = (0.55 * diag + 0.25 * warp + 0.25 * weft + fuzz).astype(np.float32)
    r_wool = np.clip(0.55 - 0.22 * diag + 0.14 * fuzz, 0.05, 0.95)
    _emit_normal_and_rough(out_dir, "T_Fabric_WoolTwill", h_wool, r_wool, strength=1.25, directx=directx)
    written += ["T_Fabric_WoolTwill_N.png", "T_Fabric_WoolTwill_R.png"]

    # 2. Pinstripe: crisp tailored vertical chalk stripe mask (multiplied over base fabric color)
    stripe_n = 24.0
    stripe_wave = np.cos(2.0 * math.pi * u * stripe_n)
    stripe_sharp = np.clip((stripe_wave - 0.92) / 0.08, 0.0, 1.0)
    thread_break = 0.85 + 0.15 * np.sin(2.0 * math.pi * v * 128.0)
    pinstripe_val = np.clip(0.84 + 0.16 * stripe_sharp * thread_break, 0.0, 1.0)
    ps_rgb = np.stack([pinstripe_val * 0.98, pinstripe_val * 0.99, pinstripe_val], axis=-1)
    _save_png(ps_rgb, out_dir / "T_Fabric_Pinstripe_B.png")
    written.append("T_Fabric_Pinstripe_B.png")

    # 3. Velvet: directional crushed micro-pile clouds
    pile_macro = _periodic_fbm(size, seed=202, min_freq=3, max_freq=28, power=1.35)
    pile_fine = _periodic_fbm(size, seed=203, min_freq=40, max_freq=size * 0.42, power=0.85)
    h_velvet = (0.60 * pile_macro + 0.40 * pile_fine).astype(np.float32)
    r_velvet = np.clip(0.50 + 0.26 * pile_macro + 0.10 * pile_fine, 0.08, 0.95)
    _emit_normal_and_rough(out_dir, "T_Fabric_Velvet", h_velvet, r_velvet, strength=0.85, directx=directx)
    written += ["T_Fabric_Velvet_N.png", "T_Fabric_Velvet_R.png"]

    # 4. Authentic Victorian Ogee Damask Brocade: fine diamond lattice + baroque fleur-de-lis scrollwork + silk satin weave!
    rep = 8.0
    du = (u * rep) % 1.0 - 0.5
    dv = (v * rep) % 1.0 - 0.5
    # Offset half-drop damask tiling (classic Savile Row silk waistcoat!)
    du2 = ((u * rep + 0.5) % 1.0) - 0.5
    dv2 = ((v * rep + 0.5) % 1.0) - 0.5

    def _fleur_motif(lx, ly):
        # Curved ogee diamond trellis frame
        ogee = np.exp(-((np.abs(np.abs(lx) + 0.85 * np.abs(ly) - 0.46) / 0.045) ** 2))
        # Central vertical fleur-de-lis spear + twin curled side petals + tie-band
        center_petal = np.exp(-(((lx / (0.065 * (1.0 - 0.5 * np.abs(ly)))) ** 2) + ((ly - 0.04) / 0.24) ** 2))
        side_l = np.exp(-((((lx + 0.12 - 0.06 * np.sin(ly * 9.0)) / 0.052) ** 2) + ((ly + 0.02) / 0.16) ** 2))
        side_r = np.exp(-((((lx - 0.12 + 0.06 * np.sin(ly * 9.0)) / 0.052) ** 2) + ((ly + 0.02) / 0.16) ** 2))
        tie = np.exp(-(((lx / 0.14) ** 2) + ((ly + 0.11) / 0.028) ** 2))
        scroll = np.exp(-((((np.abs(lx) - 0.22) / 0.042) ** 2) + (((np.abs(ly) - 0.20) / 0.055) ** 2))) * 0.65
        return np.clip(np.maximum.reduce([ogee * 0.72, center_petal, side_l * 0.92, side_r * 0.92, tie * 0.88, scroll]), 0.0, 1.0)

    ornament = np.maximum(_fleur_motif(du, dv), _fleur_motif(du2, dv2))
    ornament = ornament * ornament * (3.0 - 2.0 * ornament)
    satin_u = np.sin(2.0 * math.pi * u * 160.0) * 0.14
    satin_v = np.sin(2.0 * math.pi * v * 160.0) * 0.14
    twill_bg = np.sin(2.0 * math.pi * (u * 128.0 + v * 128.0)) * 0.10
    h_brocade = (0.68 * ornament + ornament * satin_u + (1.0 - ornament) * (satin_v + twill_bg)).astype(np.float32)
    r_brocade = np.clip(0.74 - 0.44 * ornament + 0.05 * satin_v, 0.14, 0.94)
    # Subtle tone-on-tone aristocratic damask contrast (0.76..1.0 -> rich silk sheen, ZERO loud checkerboard!)
    b_brocade = np.clip(0.76 + 0.24 * ornament, 0.0, 1.0)
    _save_png(np.repeat(b_brocade[..., None], 3, axis=-1), out_dir / "T_Fabric_Brocade_B.png")
    _emit_normal_and_rough(out_dir, "T_Fabric_Brocade", h_brocade, r_brocade, strength=1.45, directx=directx)
    written += ["T_Fabric_Brocade_B.png", "T_Fabric_Brocade_N.png", "T_Fabric_Brocade_R.png"]

    # 5. Linen: fine crisp orthogonal warp/weft shirting weave with natural slub irregularity
    k_lin = 96.0
    slub_u = _periodic_fbm(size, seed=303, min_freq=4, max_freq=32, power=1.2) * 0.18
    h_linen = (
        0.48 * np.sin(2.0 * math.pi * u * k_lin)
        + 0.48 * np.sin(2.0 * math.pi * v * k_lin)
        + 0.24 * np.sin(2.0 * math.pi * u * k_lin) * np.sin(2.0 * math.pi * v * k_lin)
        + slub_u
    ).astype(np.float32)
    r_linen = np.clip(0.54 - 0.16 * h_linen, 0.12, 0.92)
    _emit_normal_and_rough(out_dir, "T_Fabric_Linen", h_linen, r_linen, strength=1.05, directx=directx)
    written += ["T_Fabric_Linen_N.png", "T_Fabric_Linen_R.png"]

    # 6. Pebble Leather: periodic Voronoi cellular pebble grain + macro hide crease variation
    grid_n = 28
    rng = np.random.default_rng(404)
    jitter = rng.uniform(0.12, 0.88, size=(grid_n, grid_n, 2)).astype(np.float32)
    gx_u = u * grid_n
    gy_v = v * grid_n
    ix = np.floor(gx_u).astype(np.int32)
    iy = np.floor(gy_v).astype(np.int32)
    d1 = np.full((size, size), 1e9, dtype=np.float32)
    d2 = np.full((size, size), 1e9, dtype=np.float32)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            nx_i = (ix + dx) % grid_n
            ny_i = (iy + dy) % grid_n
            px = (ix + dx) + jitter[ny_i, nx_i, 0]
            py = (iy + dy) + jitter[ny_i, nx_i, 1]
            dist = np.sqrt((gx_u - px) ** 2 + (gy_v - py) ** 2)
            closer = dist < d1
            d2 = np.where(closer, d1, np.minimum(d2, dist))
            d1 = np.where(closer, dist, d1)
    ridge = np.clip((d2 - d1) * 2.4, 0.0, 1.0)
    pebble = np.sqrt(ridge)
    hide_var = _periodic_fbm(size, seed=405, min_freq=3, max_freq=22, power=1.3) * 0.18
    h_leather = (pebble + hide_var).astype(np.float32)
    # Raised pebbles wear slightly glossier than deep recessed leather creases
    r_leather = np.clip(0.84 - 0.56 * pebble + 0.10 * hide_var, 0.12, 0.96)
    _emit_normal_and_rough(out_dir, "T_Leather_Pebble", h_leather, r_leather, strength=1.85, directx=directx)
    written += ["T_Leather_Pebble_N.png", "T_Leather_Pebble_R.png"]

    # 7. Dermal Skin Micro-Pore Normal (512x512 band-limited periodic FFT -> zero plastic sheen in portraits!)
    pn = 512
    pfreqs = np.fft.fftfreq(pn)
    pfx, pfy = np.meshgrid(pfreqs, pfreqs)
    pfr = np.sqrt(pfx * pfx + pfy * pfy)
    pspec = np.fft.fft2(np.random.default_rng(42).standard_normal((pn, pn)))
    bp = (
        np.exp(-((pfr - 0.11) / 0.045) ** 2)
        + 0.55 * np.exp(-((pfr - 0.24) / 0.08) ** 2)
        + 0.35 * np.exp(-((pfr - 0.045) / 0.02) ** 2)
    )
    hp = np.fft.ifft2(pspec * bp).real.astype(np.float32)
    hp = (hp - hp.mean()) / (float(hp.std()) + 1e-6)
    hp = np.where(hp < 0.0, hp * 1.35, hp * 0.72)
    _save_png(_height_to_normal(hp, strength=0.44, flip_y=False), out_dir / "T_Skin_MicroPore_N.png")
    written.append("T_Skin_MicroPore_N.png")
    if directx:
        _save_png(_height_to_normal(hp, strength=0.44, flip_y=True), out_dir / "T_Skin_MicroPore_N_DX.png")
        written.append("T_Skin_MicroPore_N_DX.png")

    return written


def main() -> None:
    ap = argparse.ArgumentParser(description="Generate seamless PBR fabric & skin micro-pore library.")
    ap.add_argument("--out-dir", type=Path, required=True, help="Output directory for generated PNGs")
    ap.add_argument("--size", type=int, default=1024, help="Fabric map resolution (default: 1024)")
    ap.add_argument("--directx", action="store_true", help="Also emit DirectX (-Y green) normal maps")
    args = ap.parse_args()
    files = generate_all(args.out_dir, size=args.size, directx=args.directx)
    print(f"Generated {len(files)} seamless PBR texture maps in {args.out_dir}: {', '.join(files)}")


if __name__ == "__main__":
    main()
