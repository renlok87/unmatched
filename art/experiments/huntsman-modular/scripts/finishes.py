"""Precompute tintable, linear-normal and calibrated roughness maps for the wardrobe.
Run inside Blender (stage 03) or via Python 3.13 to prepare only the cloth library.
"""

import math
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter

from lookdev import BASE, PBR_FILES

CC0 = BASE.parents[2] / "art/material-library/cc0-raw"
TEX = BASE / "textures"
RES = 2048


def save(name, data):
    Image.fromarray(np.uint8(np.clip(data * 255 + 0.5, 0, 255))).save(
        TEX / ("T_Huntsman_" + name + ".png"), compress_level=3
    )


def original(folder, kind, mode="L"):
    (p,) = list((CC0 / folder).rglob("*_" + kind + ".jpg"))
    with Image.open(p) as src:
        return np.asarray(src.convert(mode).resize((RES, RES), Image.Resampling.LANCZOS), np.float32) / 255


def normalize(a):
    return np.clip((a - a.mean()) / max(0.017, float(a.std())), -2.5, 2.5)


def overlay_normals(a, b, factor=1.0):
    u = a * 2 - 1
    v = b * 2 - 1
    combined = u[..., :2] + factor * v[..., :2]
    n = np.concatenate((combined, (u[..., 2:] * v[..., 2:]).clip(0.18, 1.0)), axis=-1)
    n /= np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-6)
    return n * 0.5 + 0.5


def bump(height, amount):
    y, x = np.gradient(height)
    n = np.stack((-x * amount, -y * amount, np.ones_like(x)), -1)
    return 0.5 + 0.5 * n / np.maximum(1e-6, np.linalg.norm(n, axis=-1, keepdims=True))


def library():
    TEX.mkdir(exist_ok=True)
    for name, value in (("White", (1, 1, 1)), ("FlatNormal", (0.5, 0.5, 1)), ("Mask", (1,)), ("MidGray", (0.5,))):
        save(name, np.full((16, 16, 3), value, np.float32))
    for name in ("Strand", "Eyelashes"):
        with Image.open(TEX / f"T_Huntsman_{name}_RGBA.png") as im:
            im.getchannel("A").save(TEX / f"T_Huntsman_{name}_Alpha.png")
            im.convert("RGB").save(TEX / f"T_Huntsman_{name}_BC.png")
    v, u = np.mgrid[0:RES, 0:RES].astype(np.float32) / RES
    rng = np.random.default_rng(1709)

    def cloud(n):
        arr = rng.normal(size=(n, n)).astype(np.float32)
        return np.asarray(Image.fromarray(arr).resize((RES, RES), Image.Resampling.BICUBIC))

    for name, folder in PBR_FILES.items():
        dirt = cloud(13) * 0.4 + cloud(47) * 0.55 + cloud(127) * 0.44
        if name != "Fleece" and all(
            (TEX / f"T_Huntsman_{name}_{suffix}.png").exists() for suffix in ("BC", "Normal_DX", "Roughness", "AO")
        ):
            continue
        source = original(folder, "Color", "RGB")
        diff = source.mean(-1)
        height = original(folder, "Displacement")
        normal = original(folder, "NormalDX", "RGB")
        spec = original(folder, "Roughness")
        # A neutral reflectance reference. UE and Blender use the same measured 0.72 grey reference.
        patina = normalize(diff) * 0.074 + normalize(height) * 0.033 + dirt * 0.031
        tint = source - np.mean(source, axis=(0, 1))
        tint -= tint.mean(-1)[..., None]
        rough = 0.48 + 0.144 * normalize(spec) - 0.35 * patina
        ao = np.clip(0.92 + 0.065 * normalize(height), 0.48, 1)
        if list((CC0 / folder).rglob("*_AmbientOcclusion.jpg")):
            ao = 0.46 * ao + 0.54 * original(folder, "AmbientOcclusion")
        lum = 0.72 + patina
        if name == "Knot":
            # Single-repeat narrow silk tape, double braided lozenge with transverse stitches.
            across = abs(v - 0.5)
            w = 2 * np.pi * u
            f1 = abs(v - (0.50 + 0.325 * np.sin(w * 5)))
            f2 = abs(v - (0.50 - 0.325 * np.sin(w * 5)))
            f3 = abs(v - (0.50 + 0.17 * np.cos(w * 5)))
            gold = np.maximum(np.exp(-((f1 / 0.043) ** 4)), np.exp(-((f2 / 0.043) ** 4)))
            gold += 0.67 * np.exp(-((f3 / 0.025) ** 4)) + 0.80 * np.exp(-(((across - 0.427) / 0.021) ** 2))
            eye = 0.85 * (np.cos(5 * w) ** 24) * np.exp(-(((across - 0.245) / 0.038) ** 2))
            cord = np.clip(gold + eye, 0, 1)
            cord *= 0.84 + 0.16 * np.sin(79 * w + v * 21)
            lum = 0.39 + 0.54 * cord + patina
            ao *= 0.65 + 0.35 * cord
            rough -= 0.19 * cord
            normal = overlay_normals(normal, bump(cord, 7.0), 1.55)
        elif name == "Horn":
            rings = np.sin((v * 34 + u * 0.4 + 0.08 * dirt) * math.tau)
            lum = 0.79 + 0.028 * rings + 0.56 * patina - 0.082 * np.cos(4 * u * math.tau)
            rough -= 0.055 * rings
        elif name in ("Wool", "Linen"):
            warp = np.cos(math.tau * (u * 286 + np.sin(v * math.tau * 8) * 0.10))
            weft = np.sin(math.tau * (v * 280 + np.sin(u * math.tau * 12) * 0.11))
            weave = 0.5 + 0.22 * (warp + weft)
            normal = overlay_normals(normal, bump(weave, 1.1), 0.37)
            lum += 0.057 * (warp + weft)
        elif name in ("Leather", "Hide"):
            scuffs = np.clip(normalize(gaussian_filter(height, 0.8)) - 0.94, 0, 1) ** 2
            lum += 0.094 * scuffs - 0.033
            rough += 0.18 * scuffs
        elif name == "Fleece":
            # A short, combed nap underneath the long cards. Keep a trace of the
            # woven hide backing, especially where it folds around the cut edge.
            strands = rng.normal(size=(RES, RES)).astype(np.float32)
            fine = normalize(gaussian_filter(strands, (4.5, 0.57), mode="wrap"))
            med = normalize(gaussian_filter(strands, (12.0, 1.75), mode="wrap"))
            xgrid = np.arange(RES, dtype=np.int32)[None, :]
            ygrid = np.arange(RES, dtype=np.int32)[:, None]
            coords = (
                xgrid + np.rint(18 * np.sin(36 * v + u * 13) + 4 * np.sin(102 * v + 3 * u)).astype(np.int32)
            ) % RES
            nap = 0.060 * fine[ygrid, coords] + 0.079 * med[ygrid, coords] + dirt * 0.043
            lum = 0.604 + nap + 0.12 * patina
            ao = np.clip(0.84 + 0.72 * nap, 0.58, 1.0)
            rough = np.clip(0.68 - 0.27 * nap, 0.45, 0.88)
            normal = bump(nap, 1.85)
        elif name == "Steel":
            grain = gaussian_filter(rng.standard_normal((RES, RES)).astype(np.float32), (0.48, 6.0))
            lum += 0.044 * normalize(grain)
            normal = overlay_normals(normal, bump(grain, 0.29), 0.5)
        bc = lum[..., None] + 0.30 * tint
        save(name + "_BC", bc)
        save(name + "_Normal_DX", normal)
        save(name + "_Roughness", rough)
        save(name + "_AO", ao)
        print(f"  {folder} → {name}", flush=True)


def drape_textures(normals, ao):
    def repeat(part):
        with Image.open(TEX / f"T_Huntsman_Wool_{part}.png") as im:
            return np.tile(
                np.array(im.resize((512, 1024), Image.Resampling.LANCZOS), dtype=np.float32) / 255,
                (2, 4, 1) if len(im.getbands()) == 3 else (2, 4),
            )

    n = normals.copy()
    n[n[..., 2] < 0.72] = (0.5, 0.5, 1.0)
    ao = np.clip(ao, 0.52, 1.0)
    save("Drape_BC", repeat("BC") * (0.83 + 0.17 * ao[..., None]))
    save("Drape_Roughness", repeat("Roughness"))
    save("Drape_AO", ao * repeat("AO"))
    save("Drape_Normal_DX", overlay_normals(n, repeat("Normal_DX"), 0.67))


if __name__ == "__main__":
    library()
