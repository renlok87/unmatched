"""Blend installed CC0 leaf, earth and stone albedo across the forest relief."""
from pathlib import Path
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[3]
RAW = ROOT / "art/material-library/cc0-raw"
DEST = ROOT / "scraped-data/derived/maps/sherwood-forest/forest-albedo.png"
WIDTH, HEIGHT = 3072, 2336


def tiled(key, repeat):
    source = RAW / key / f"{key}_2K-JPG_Color.jpg"
    with Image.open(source) as image:
        tile = np.asarray(image.convert("RGB").resize((repeat, repeat), Image.Resampling.LANCZOS))
    return tile[np.arange(HEIGHT)[:, None] % repeat, np.arange(WIDTH) % repeat].astype(np.float32)


def gradient(rng, grid):
    data = rng.integers(0, 256, (grid, grid), dtype=np.uint8)
    return np.asarray(Image.fromarray(data).resize((WIDTH, HEIGHT), Image.Resampling.BICUBIC), dtype=np.float32) / 255


def fade(x):
    x = np.clip(x, 0, 1)
    return x*x*(3-2*x)


def blend(a, b, t):
    weight = t[..., None]
    return a+(b-a)*weight


def run():
    x = np.linspace(-1310, 1320, WIDTH, dtype=np.float32)[None, :]
    y = np.linspace(1000, -1000, HEIGHT, dtype=np.float32)[:, None]
    rng = np.random.default_rng(212)
    low, detail = gradient(rng, 23), gradient(rng, 91)
    litter = gradient(rng, 255)
    fork = np.abs(x-50-.36*y-65*np.sin(y/132))
    spur = np.abs(y-64-.27*x)+np.maximum(np.abs(x)-365,0)
    trail = fade((86-np.minimum(fork,2.02*spur)+(low-.5)*81)/72)
    undergrowth = fade((low+.4*detail+.22*litter-.58)/.62)*(1-.83*trail)
    earth = tiled("Ground055S", 223)*np.array([.47,.40,.32],dtype=np.float32)
    moss = tiled("Moss002", 153)*np.array([.38,.43,.27],dtype=np.float32)
    stone = tiled("Gravel021", 167)*np.array([.71,.57,.44],dtype=np.float32)
    leaf_litter = fade((.38*detail+.72*litter-.44)/.58)
    image = blend(blend(earth, moss, undergrowth), stone, .18+.37*leaf_litter+.23*trail)
    image *= (.65+.35*low+.25*detail+.23*litter)[...,None]
    DEST.parent.mkdir(parents=True,exist_ok=True)
    Image.fromarray(image.clip(0,255).astype(np.uint8)).save(DEST)


if __name__ == "__main__":
    run()
