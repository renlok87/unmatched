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
    trail_centre = 132 - .17*(y+400) + 46*np.sin((y+400)/190) - 68*np.exp(-((y-15)/165)**2)
    fork = np.abs(x-trail_centre)
    spur = np.abs(y-84-.27*x)+np.maximum(np.abs(x)-420,0)
    path_edge = np.minimum(fork,1.65*spur)
    trail = fade((70-path_edge+(low-.5)*44)/39)
    undergrowth = fade((low+.4*detail+.22*litter-.58)/.62)*(1-.83*trail)
    earth = tiled("Ground076", 223)*np.array([.46,.42,.34],dtype=np.float32)
    moss = tiled("Moss002", 153)*np.array([.38,.43,.27],dtype=np.float32)
    stone = tiled("Gravel021", 167)*np.array([.71,.57,.44],dtype=np.float32)
    leaf_litter = fade((.38*detail+.72*litter-.44)/.58)
    image = blend(blend(earth, moss, undergrowth), stone, .14+.27*leaf_litter+.54*trail)
    dapple = fade((low*.54 + detail*.63 - .49)/.38)*(1-trail*.75)
    image *= (.70+.34*detail+.24*litter-.33*dapple+.27*trail)[...,None]
    DEST.parent.mkdir(parents=True,exist_ok=True)
    Image.fromarray(image.clip(0,255).astype(np.uint8)).save(DEST)


if __name__ == "__main__":
    run()
