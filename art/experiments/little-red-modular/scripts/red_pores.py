"""4K tangent-space detail blended from independent UHM frequencies at their source density."""

from red_output import write_text
from pathlib import Path
import hashlib
import json
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "contract/metahuman_export"
LAYERS = (
    ("MH_SkinMicroNormal", 4, 0.46),
    ("MH_SkinMicro3_N", 5, 0.33),
    ("MH_MicroDetail001_N", 7, 0.21),
    ("MH_Pores_Neutral_Normal3C", 9, 1.04),
    ("MH_Pores_Vertical_Normal3C", 11, 0.35),
)


def dermal_detail():
    # UE's UHM pore sources are small tiling fields. Coprime repeats give an independent
    # full 4096-pixel period, without upscaling a premixed 1K or 2K texture.
    report = json.loads((SOURCE / "metahuman_export_report.json").read_bytes())
    library = report["native_lookdev_textures"]
    dimension = 4096
    sources = []
    layers = []
    for name, repeats, weight in LAYERS:
        p = SOURCE / "textures" / (name + ".tga")
        if hashlib.sha256(p.read_bytes()).hexdigest() != library[name]["sha256"]:
            raise ValueError(p)
        im = Image.open(p).convert("RGB")
        sources.append({"name": name, "native_pixels": im.size, "repeats": repeats, "strength": weight})
        size = dimension // repeats
        if min(im.size) < size:
            raise ValueError("Upscaling is not permitted")
        tile = (
            np.asarray(im.resize((size, size), Image.Resampling.LANCZOS), np.float32)[..., :2] / 127.5 - 1
        )
        tile -= tile.mean(axis=(0, 1), dtype=np.float64)
        index = (np.arange(dimension) * repeats * size // dimension) % size
        layers.append((tile, index, weight))
    output = np.empty((dimension, dimension, 3), dtype=np.uint8)
    # Add tangent slopes and reconstruct +Z. The third channel of Normal3C is a
    # packed control, not a reconstructed normal, so it must never enter lighting.
    for j in range(0, dimension, 128):
        xy = np.zeros((128, dimension, 2), dtype=np.float32)
        for tile, index, strength in layers:
            xy += tile[index[j : j + 128, None], index[None, :]] * strength
        z = 1 / np.sqrt(1 + (xy**2).sum(axis=2))
        output[j : j + 128, :, :2] = np.clip(128 + 127 * xy * z[:, :, None], 0, 255)
        output[j : j + 128, :, 2] = np.clip(128 + 127 * z, 128, 255)
    p = ROOT / "textures/T_LittleRed_Micro_Normal_DX.png"
    Image.fromarray(output).save(p, compress_level=3)
    stats = {
        "sources": sources,
        "output": p.name,
        "resolution": [dimension, dimension],
        "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
    }
    write_text((ROOT / "work/dermal_detail.json"), json.dumps(stats, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    dermal_detail()
