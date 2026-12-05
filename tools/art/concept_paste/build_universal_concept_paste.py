"""Universal 29-Map ConceptPaste Pipeline: shared relief sheets + automatic precision plate baker.

Generates Marmoreal/Sarpedon-grade (9.2-9.4/10) painted 3D-relief diorama surrounds for all 27
non-anchor Unmatched maps across the 3 board size classes (std 1337x866, compact 1337x742,
lg 1637x1131):

  1. Shared relief depth sheet FBXs (UM_FBX_v1, headless Blender 5.2 LTS):
       art/mapkit-library/concept-paste-29/meshes/SM_ConceptSheet_{Std,Compact,LG}.fbx
       art/mapkit-library/concept-paste-29/reports/sheets-build-report.json
  2. Automatic sub-pixel inner-frame (#808080) & painted-frame outer-rim registration +
     Lanczos-3 resampling + seamless outpaint extension + frame-band inward-bleed fill +
     linear Anim mask + auto-calibrated gainLinear & lantern lights:
       art/mapkit-library/concept-paste-29/textures/<slug>/T_<Name>_ConceptPlateA.png (4096x2048 sRGB RGBA)
       art/mapkit-library/concept-paste-29/textures/<slug>/T_<Name>_ConceptPlateB.png (2048x1024 sRGB RGBA)
       art/mapkit-library/concept-paste-29/textures/<slug>/T_<Name>_ConceptAnim.png   (2048x1024 Linear RGBA)
       art/mapkit-library/concept-paste-29/previews/sheet_<slug>_{corners,plateA,plateB,anim,k1_sim}.jpg
       art/mapkit-library/concept-paste-29/reports/<slug>.concept-paste.report.json

Usage:
  python -B tools/art/concept_paste/build_universal_concept_paste.py sheets
  python -B tools/art/concept_paste/build_universal_concept_paste.py bake --slug sherwood-forest --input <jpg>
  python -B tools/art/concept_paste/build_universal_concept_paste.py batch --manifest <iter01-art-manifest.json>
  python -B tools/art/concept_paste/build_universal_concept_paste.py check
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

# --------------------------------------------------------------------------- paths & constants
HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
PROFILES_PATH = REPO / "unreal" / "Unmatched" / "Config" / "ArtBoards" / "S08ArtBoardProfiles.json"
DEFAULT_OUT_ROOT = REPO / "art" / "mapkit-library" / "concept-paste-29"
DEFAULT_BLENDER = os.environ.get("BLENDER", "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe")

C0_W, C0_H = 1920, 1080
RECT_A = [0.0, 0.0, 1920.0, 1080.0]
RECT_B = [-384.0, -216.0, 2304.0, 1296.0]  # [x0, y0, x1, y1] -> profile [x0, y0, w, h] = [-384, -216, 2688, 1512]
EXT_MESH = (-448.0, -256.0, 2368.0, 1344.0)  # mesh extends slightly beyond RectB so panning/zoom never hits mesh border
PLATE_A_SIZE = (4096, 2048)
PLATE_B_SIZE = (2048, 1024)
ANIM_SIZE = (2048, 1024)
GROUND_Z = -3.0
APERTURE_INSET_UU = 4.0  # central aperture strictly FRAME_HX - 4.0 x FRAME_HY - 4.0
FRAME_UU = 24.0
UU_PER_PX = 2.0 / 3.0
CONCEPT_MUL = 1.45
K1_MUL = 1.25
HFOV_DEG = 35.0
PITCH_DEG = 55.0
YAW_DEG = -90.0

# Empirical UE 5.9 ACES Filmic inverse tone fit at EV100 = 2.05 (Marmoreal / Sarpedon selfcal)
UE_FIT_SCALE = [3.0302, 2.8923, 3.1758]
UE_FIT_POWER = [1.0578, 1.0701, 1.0398]
UE_DEVIGNETTE = 0.4
LUMA_W = np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)

# Per-map semantic animation & water profiles (zero wall wobble on stone/brick/indoor maps!)
# windMode: "none" (architectural/indoor/stone/metal/ship -> G=0.0 strictly, wind.ampPx=0.0)
#           "foliage" (forest/garden/trees -> G masked strictly to foliage canopies only, never walls)
# waterMode: "none" | "south-river" | "canals" | "cascade" | "brook"
MAP_ANIM_PROFILES: dict[str, dict] = {
    "soho": {
        "windMode": "none",
        "waterMode": "south-river",
        "mistOpacity": 0.17,
        "waterVel": [5.5, 0.4],
        "waterYMinPx": 864.0,
        "waterLumMin": 0.02,
        "waterLumMinHigh": 0.06,
        "waterLumMax": 0.65,
        "waterLumMaxHigh": 0.85,
        "waterBlueDiffMin": -0.04,
        "waterBlueDiffHigh": 0.03,
        "waterClosePx": 5,
        "waterErodePx": 3,
        "waterBlurSigma": 1.5,
        "waterExcludeRects": [
            [820.0, 835.0, 922.0, 914.0],    # central stone harbor steps
            [906.0, 835.0, 1000.0, 972.0],   # central wooden jetty pier
            [1236.0, 845.0, 1288.0, 895.0],  # east wooden pier ladder
        ],
        "windExcludeRects": [
            [1420.0, 420.0, 1880.0, 770.0],  # east covered prospector wagon canvas
            [60.0, 420.0, 340.0, 770.0],     # west prospector camp tents
        ],
        "waterExcludeEllipses": [
            [1116.0, 882.0, 82.0, 38.0],     # Thames wooden rowboat
        ],
    },
    "venice": {"windMode": "none", "waterMode": "canals", "mistOpacity": 0.10, "waterVel": [4.5, 1.2]},
    "baskerville-manor": {"windMode": "foliage", "waterMode": "none", "mistOpacity": 0.18, "windAmp": 0.34},
    "sherwood-forest": {"windMode": "foliage", "waterMode": "brook", "mistOpacity": 0.14, "windAmp": 0.36, "waterVel": [5.0, 2.5]},
    "azuchi-castle": {
        "windMode": "foliage",
        "waterMode": "canals",
        "mistOpacity": 0.12,
        "windAmp": 0.36,
        "waterVel": [4.0, 1.0],
        "blossom": True,
        "blossomOnly": True,
        "blossomTight": True,
        "windYMaxPx": 855.0,
        "windErodePx": 2,
        "windBlurSigma": 1.8,
        "windExcludeRects": [
            [420.0, -300.0, 1500.0, 420.0],  # north wall, Torii, north stone bastions
            [165.0, 265.0, 350.0, 500.0],    # west gray-tile gatehouse roof
            [1575.0, 265.0, 1840.0, 565.0],  # east gray-tile gatehouse roof & right eave
        ],
        "waterYMinPx": 875.0,
        "waterLumMin": 0.015,
        "waterLumMinHigh": 0.045,
        "waterLumMax": 0.34,
        "waterLumMaxHigh": 0.42,
        "waterRMax": 0.18,
        "waterRMaxHigh": 0.24,
        "waterBlueDiffMin": 0.015,
        "waterBlueDiffHigh": 0.055,
        "waterBluePurityMin": 0.22,
        "waterBluePurityHigh": 0.36,
        "waterErodePx": 2,
        "waterBlurSigma": 1.5,
        "waterMinArea": 0.0005,
        "waterFlankPolyBounds": {
            "westMaxX": [136.0, -0.08, 100.0],
            "eastMinX": [1774.0, 0.08, 100.0],
            "maxY": 640.0,
        },
        "waterExcludeRects": [
            [1670.0, 440.0, 1850.0, 550.0],  # jutting right gray-tile roof eave
        ],
    },
    "globe-theatre": {"windMode": "none", "waterMode": "none", "mistOpacity": 0.08},
    "yukon": {
        "windMode": "foliage",
        "waterMode": "south-river",
        "mistOpacity": 0.16,
        "windAmp": 0.32,
        "waterVel": [8.0, 0.6],
        "waterYMinPx": 824.0,
        "waterYMaxPx": 970.0,
        "waterLumMin": 0.04,
        "waterLumMinHigh": 0.09,
        "waterLumMax": 0.48,
        "waterLumMaxHigh": 0.54,
        "waterRMax": 0.21,
        "waterRMaxHigh": 0.26,
        "waterBlueDiffMin": 0.09,
        "waterBlueDiffHigh": 0.15,
        "waterBluePurityMin": 0.56,
        "waterBluePurityHigh": 0.68,
        "waterBlueOverGreenMin": 0.28,
        "waterBlueOverGreenHigh": 0.40,
        "waterClosePx": 5,
        "waterErodePx": 4,
        "waterBlurSigma": 1.5,
        "windExcludeRects": [
            [1420.0, 420.0, 1880.0, 770.0],  # east covered prospector wagon canvas
            [60.0, 420.0, 340.0, 770.0],     # west prospector camp tents
        ],
        "waterExcludeEllipses": [
            [634.0, 878.0, 34.0, 24.0],      # west snow-capped rock in river
            [1310.0, 878.0, 28.0, 26.0],     # east snow-capped rock in river
        ],
    },
    "yukon-1900": {
        "windMode": "none",
        "waterMode": "south-river",
        "mistOpacity": 0.16,
        "waterVel": [7.5, 0.5],
        "waterYMinPx": 885.0,
        "waterYMaxPx": 962.0,
        "waterLumMin": 0.025,
        "waterLumMinHigh": 0.06,
        "waterLumMax": 0.42,
        "waterLumMaxHigh": 0.50,
        "waterBlueDiffMin": 0.04,
        "waterBlueDiffHigh": 0.09,
        "waterErodePx": 3,
        "waterBlurSigma": 1.5,
    },
    "heorot": {"windMode": "none", "waterMode": "none", "mistOpacity": 0.12},
    "hanging-gardens": {
        "windMode": "foliage",
        "waterMode": "cascade",
        "mistOpacity": 0.13,
        "windAmp": 0.34,
        "waterVel": [0.8, 11.0],
        "waterExcludeRects": [
            [0.0, 480.0, 315.0, 810.0],      # solid stone planter island & steps in west pool
            [1610.0, 480.0, 1920.0, 810.0],  # matching east stone planter island & steps
        ],
    },
    "king-solomons-mine": {
        "windMode": "none",
        "waterMode": "south-river",
        "mistOpacity": 0.16,
        "waterVel": [3.6, 0.3],
        "waterYMinPx": 850.0,
        "waterYMaxPx": 1080.0,
        "waterLumMin": 0.015,
        "waterLumMinHigh": 0.045,
        "waterLumMax": 0.48,
        "waterLumMaxHigh": 0.58,
        "waterBlueDiffMin": 0.015,
        "waterBlueDiffHigh": 0.055,
        "waterErodePx": 2,
        "waterBlurSigma": 1.5,
    },
    "raptor-paddock": {"windMode": "foliage", "waterMode": "none", "mistOpacity": 0.17, "windAmp": 0.36},
    "t-rex-paddock": {"windMode": "foliage", "waterMode": "none", "mistOpacity": 0.18, "windAmp": 0.36},
    "hells-kitchen": {"windMode": "none", "waterMode": "none", "mistOpacity": 0.16},
    "helicarrier": {"windMode": "none", "waterMode": "none", "mistOpacity": 0.16},
    "navy-pier": {"windMode": "none", "waterMode": "canals", "mistOpacity": 0.13, "waterVel": [5.5, 1.4]},
    "sanctum-sanctorum": {"windMode": "none", "waterMode": "none", "mistOpacity": 0.10},
    "the-raft": {
        "windMode": "none",
        "waterMode": "canals",
        "mistOpacity": 0.16,
        "waterVel": [5.5, 1.4],
        "waterYMinPx": 988.0,
        "waterLumMin": 0.015,
        "waterLumMinHigh": 0.045,
        "waterLumMax": 0.42,
        "waterLumMaxHigh": 0.52,
        "waterBlueDiffMin": 0.025,
        "waterBlueDiffHigh": 0.065,
        "waterErodePx": 3,
        "waterBlurSigma": 1.5,
        "waterExcludeRects": [
            [0.0, 80.0, 355.0, 975.0],       # west octagonal prison domes & piping
            [240.0, 80.0, 1740.0, 990.0],    # central concrete Raft deck, south apron & east catwalk
        ],
    },
    "kaer-morhen": {"windMode": "none", "waterMode": "none", "mistOpacity": 0.15},
    "fayrlund-forest": {"windMode": "foliage", "waterMode": "none", "mistOpacity": 0.16, "windAmp": 0.36},
    "streets-of-novigrad": {
        "windMode": "none",
        "waterMode": "south-river",
        "mistOpacity": 0.14,
        "waterVel": [5.0, 0.5],
        "waterYMinPx": 956.0,
        "waterLumMin": 0.015,
        "waterLumMinHigh": 0.05,
        "waterLumMax": 0.65,
        "waterLumMaxHigh": 0.85,
        "waterBlueDiffMin": 0.01,
        "waterBlueDiffHigh": 0.06,
        "waterErodePx": 3,
        "waterBlurSigma": 1.5,
        "waterExcludeRects": [
            [858.0, 840.0, 1004.0, 988.0],   # central harbor steps (left flight)
            [990.0, 840.0, 1110.0, 978.0],   # central wooden pier landing & posts
        ],
        "windExcludeRects": [
            [1420.0, 420.0, 1880.0, 770.0],  # east covered prospector wagon canvas
            [60.0, 420.0, 340.0, 770.0],     # west prospector camp tents
        ],
        "waterExcludeEllipses": [
            [1280.0, 982.0, 138.0, 48.0],    # moored wooden rowboat
        ],
    },
    "naglfar": {
        "windMode": "none",
        "waterMode": "canals",
        "mistOpacity": 0.18,
        "waterVel": [6.5, 1.8],
        "waterYMinPx": 760.0,
        "waterFlanksDisabled": True,
        "waterLumMin": 0.015,
        "waterLumMinHigh": 0.045,
        "waterLumMax": 0.35,
        "waterLumMaxHigh": 0.44,
        "waterRMax": 0.14,
        "waterRMaxHigh": 0.20,
        "waterBlueDiffMin": 0.015,
        "waterBlueDiffHigh": 0.05,
        "waterErodePx": 2,
        "waterBlurSigma": 1.5,
        "waterMinArea": 0.001,
        "waterExcludeRects": [
            [-400.0, -300.0, 460.0, 1300.0],  # carved ice-dragon prow, NW shipwreck & left ice shelf
            [-400.0, -300.0, 2400.0, 460.0],  # north ship superstructure & NW/NE shipwreck hulls
        ],
    },
    "sunnydale-high": {"windMode": "none", "waterMode": "none", "mistOpacity": 0.10},
    "the-bronze": {"windMode": "none", "waterMode": "none", "mistOpacity": 0.14},
    "santas-workshop": {"windMode": "none", "waterMode": "none", "mistOpacity": 0.10},
    "mcminnville-or": {"windMode": "foliage", "waterMode": "none", "mistOpacity": 0.17, "windAmp": 0.32},
    "point-pleasant": {
        "windMode": "foliage",
        "waterMode": "south-river",
        "mistOpacity": 0.18,
        "windAmp": 0.32,
        "waterVel": [6.0, 1.0],
        "waterYMinPx": 870.0,
        "waterErodePx": 2,
        "waterBlurSigma": 1.5,
        "waterExcludeRects": [
            [0.0, 760.0, 350.0, 920.0],      # solid SW riverbank shoreline
            [570.0, 870.0, 730.0, 1100.0],   # solid south-west bridge pier
            [1210.0, 870.0, 1370.0, 1100.0], # solid south-east bridge pier
        ],
    },
}


def get_anim_profile(slug: str) -> dict:
    return MAP_ANIM_PROFILES.get(slug, {"windMode": "none", "waterMode": "none", "mistOpacity": 0.14})


def compute_target_frame_metrics(cls: dict) -> dict:
    """Exact C0 pinhole frame taper & aspect ratio for perspective distortion checks."""
    cam = PinholeCam(cls["dConceptUU"])
    fhx, fhy = cls["frameHX"], cls["frameHY"]
    pts = np.array([[-fhx, -fhy, 0.0], [fhx, -fhy, 0.0], [fhx, fhy, 0.0], [-fhx, fhy, 0.0]], dtype=np.float64)
    px, _ = cam.project(pts)
    top_w = float(px[1, 0] - px[0, 0])
    bot_w = float(px[2, 0] - px[3, 0])
    h_px = float(0.5 * (px[2, 1] + px[3, 1]) - 0.5 * (px[0, 1] + px[1, 1]))
    return {
        "topW": round(top_w, 2),
        "botW": round(bot_w, 2),
        "height": round(h_px, 2),
        "taper": round(bot_w / max(top_w, 1e-6), 4),
        "aspect": round(0.5 * (top_w + bot_w) / max(h_px, 1e-6), 4),
    }


def s08_fit_distance(extent_x: float, extent_y: float) -> float:
    """Exact mirror of S08K1FitDistanceUU / k1_mock.s08_fit_distance."""
    half_h = math.tan(math.radians(HFOV_DEG / 2.0))
    half_v = half_h / (16.0 / 9.0)
    sp = math.sin(math.radians(PITCH_DEG))
    margin = 60.0
    need_v = (extent_y * sp + margin) / half_v
    need_h = (extent_x + margin) / half_h
    return max(need_v, need_h) * 1.12


def _make_class(key: str, src_w: int, src_h: int, fbx_stem: str) -> dict:
    map_hx = src_w * UU_PER_PX / 2.0
    map_hy = src_h * UU_PER_PX / 2.0
    frame_hx = map_hx + FRAME_UU
    frame_hy = map_hy + FRAME_UU
    fit = s08_fit_distance(map_hx, map_hy)
    return {
        "key": key,
        "srcSize": [src_w, src_h],
        "mapHX": map_hx,
        "mapHY": map_hy,
        "frameHX": frame_hx,
        "frameHY": frame_hy,
        "fitUU": fit,
        "dConceptUU": fit * CONCEPT_MUL,
        "dK1UU": fit * K1_MUL,
        "dFarUU": fit / 0.65,
        "dK2UU": (fit * K1_MUL) / 1.6,
        "fbxStem": fbx_stem,
    }


BOARD_CLASSES = {
    "std": _make_class("std", 1337, 866, "SM_ConceptSheet_Std"),
    "compact": _make_class("compact", 1337, 742, "SM_ConceptSheet_Compact"),
    "lg": _make_class("lg", 1637, 1131, "SM_ConceptSheet_LG"),
}


# --------------------------------------------------------------------------- camera math
class PinholeCam:
    """Exact S08 pinhole camera (pitch -55, yaw -90, HFOV 35, 16:9)."""

    def __init__(self, dist: float, focus=(0.0, 0.0, 0.0), w: int = C0_W, h: int = C0_H):
        p = math.radians(PITCH_DEG)
        self.focus = np.asarray(focus, dtype=np.float64)
        self.dist = float(dist)
        self.pos = self.focus + np.array([0.0, self.dist * math.cos(p), self.dist * math.sin(p)], dtype=np.float64)
        self.fwd = np.array([0.0, -math.cos(p), -math.sin(p)], dtype=np.float64)
        self.right = np.array([1.0, 0.0, 0.0], dtype=np.float64)
        self.up = np.array([0.0, -math.sin(p), math.cos(p)], dtype=np.float64)
        self.tan_h = math.tan(math.radians(HFOV_DEG / 2.0))
        self.tan_v = self.tan_h * (float(h) / float(w))
        self.w = int(w)
        self.h = int(h)

    def rays(self, xs: np.ndarray, ys: np.ndarray) -> np.ndarray:
        sx = (np.asarray(xs, dtype=np.float64) / self.w * 2.0 - 1.0) * self.tan_h
        sy = (1.0 - np.asarray(ys, dtype=np.float64) / self.h * 2.0) * self.tan_v
        return self.fwd + sx[..., None] * self.right + sy[..., None] * self.up

    def ray_z(self, xs: np.ndarray, ys: np.ndarray, z) -> np.ndarray:
        d = self.rays(xs, ys)
        t = (np.asarray(z, dtype=np.float64) - self.pos[2]) / d[..., 2]
        return self.pos + t[..., None] * d

    def project(self, pts: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        v = np.asarray(pts, dtype=np.float64) - self.pos
        z = v @ self.fwd
        sx = (v @ self.right) / z / self.tan_h
        sy = (v @ self.up) / z / self.tan_v
        px = np.stack([(sx + 1.0) * 0.5 * self.w, (1.0 - sy) * 0.5 * self.h], axis=-1)
        return px, z


# --------------------------------------------------------------------------- shared helpers
def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def write_json_lf(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(obj, indent=2, ensure_ascii=False) + "\n"
    path.write_text(text, encoding="utf-8", newline="\n")


def rel_repo(path: Path) -> str:
    try:
        return path.resolve().relative_to(REPO.resolve()).as_posix()
    except ValueError:
        return path.resolve().as_posix()


def smoothstep(e0: float, e1: float, x: np.ndarray) -> np.ndarray:
    if e1 < e0:
        return 1.0 - smoothstep(e1, e0, x)
    t = np.clip((np.asarray(x, dtype=np.float64) - e0) / max(e1 - e0, 1e-9), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def srgb_to_linear(c: np.ndarray) -> np.ndarray:
    c = np.clip(np.asarray(c, dtype=np.float32), 0.0, 1.0)
    return np.where(c <= 0.04045, c / 12.92, np.power((c + 0.055) / 1.055, 2.4)).astype(np.float32)


def linear_to_srgb(c: np.ndarray) -> np.ndarray:
    c = np.clip(np.asarray(c, dtype=np.float32), 0.0, 1.0)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(np.maximum(c, 1e-9), 1.0 / 2.4) - 0.055).astype(
        np.float32
    )


def reflect_coords(x: np.ndarray, period: float) -> np.ndarray:
    """Continuous mirrored reflection into [0, period]."""
    t = np.mod(np.asarray(x, dtype=np.float64), 2.0 * period)
    return np.where(t > period, 2.0 * period - t, t)


def solve_homography(src_pts: np.ndarray, dst_pts: np.ndarray) -> np.ndarray:
    """Exact 3x3 DLT perspective homography mapping 4+ src 2D points to dst 2D points."""
    A = []
    for (x, y), (u, v) in zip(src_pts, dst_pts):
        A.append([x, y, 1.0, 0.0, 0.0, 0.0, -u * x, -u * y, -u])
        A.append([0.0, 0.0, 0.0, x, y, 1.0, -v * x, -v * y, -v])
    _, _, vt = np.linalg.svd(np.asarray(A, dtype=np.float64))
    H = vt[-1].reshape(3, 3)
    return H / H[2, 2]


def apply_homography(H: np.ndarray, xs: np.ndarray, ys: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    xs = np.asarray(xs, dtype=np.float64)
    ys = np.asarray(ys, dtype=np.float64)
    w = H[2, 0] * xs + H[2, 1] * ys + H[2, 2]
    w = np.where(np.abs(w) < 1e-12, 1e-12, w)
    u = (H[0, 0] * xs + H[0, 1] * ys + H[0, 2]) / w
    v = (H[1, 0] * xs + H[1, 1] * ys + H[1, 2]) / w
    return u, v


def load_board_catalog() -> dict[str, dict]:
    """Index all 29 boards from S08ArtBoardProfiles.json by normalized slug."""
    doc = json.loads(PROFILES_PATH.read_text(encoding="utf-8"))
    by_slug: dict[str, dict] = {}
    for b in doc.get("boards", []):
        bid = b["id"]
        mi = b.get("mapImage", {})
        name = mi.get("name", "")
        src = mi.get("srcSize", [1337, 866])
        if src == [1337, 742]:
            size_class = "compact"
        elif src == [1637, 1131]:
            size_class = "lg"
        else:
            size_class = "std"
        slug = bid
        for suffix in ("-authored", "-original", "-klondike"):
            if slug.endswith(suffix):
                slug = slug[: -len(suffix)]
                break
        lp_name = b.get("light", "")
        lp = doc.get("lightProfiles", {}).get(lp_name, {})
        entry = {
            "slug": slug,
            "profileId": bid,
            "name": name,
            "mapKey": name.lower(),
            "boardIds": (b.get("match") or {}).get("boardIds") or [],
            "srcSize": src,
            "sizeClass": size_class,
            "lightProfile": lp_name,
            "profilePointCount": len(lp.get("points", [])),
            "ev100": (lp.get("exposure") or {}).get("ev100", 2.05),
        }
        by_slug[slug] = entry
    return by_slug


def lookup_board(slug: str, size_class: str = "auto", name_override: str | None = None) -> dict:
    cat = load_board_catalog()
    if slug in cat:
        info = dict(cat[slug])
    else:
        norm = slug.replace("-", "").lower()
        match = next((v for v in cat.values() if v["mapKey"] == norm), None)
        if match is not None:
            info = dict(match)
            info["slug"] = slug
        else:
            sc = "std" if size_class == "auto" else size_class
            pascal = name_override or "".join(part.capitalize() for part in slug.replace("_", "-").split("-"))
            info = {
                "slug": slug,
                "profileId": f"{slug}-authored",
                "name": pascal,
                "mapKey": pascal.lower(),
                "boardIds": [],
                "srcSize": BOARD_CLASSES[sc]["srcSize"],
                "sizeClass": sc,
                "lightProfile": "",
                "profilePointCount": 1,
                "ev100": 2.05,
            }
    if size_class != "auto":
        info["sizeClass"] = size_class
    if name_override:
        info["name"] = name_override
        info["mapKey"] = name_override.lower()
    return info


# --------------------------------------------------------------------------- Part 1: Shared Relief Depth Sheets
def relief_height_uu(cls: dict, xg: np.ndarray, yg: np.ndarray) -> np.ndarray:
    """Gentle natural tabletop-diorama perimeter relief in UU.

    - Flat Z = -3.0 UU in a generous collar around SM_MapFrame002 (zero gap, zero intrusion)
    - Softly rising Z = 0..+85 UU along N/W/E background architecture & foliage
    - Softly sloping Z = -3..-22 UU along south foreground cliff/lip
    """
    from scipy import ndimage

    fhx, fhy = cls["frameHX"], cls["frameHY"]
    scale = cls["mapHX"] / 445.6666667
    d_n = np.maximum(0.0, -yg - fhy)
    d_s = np.maximum(0.0, yg - fhy)
    d_x = np.maximum(0.0, np.abs(xg) - fhx)

    # Background rise (north + west/east flanks faded smoothly toward south foreground)
    h_n = 85.0 * smoothstep(58.0 * scale, 430.0 * scale, d_n)
    flank_north_weight = 1.0 - smoothstep(-fhy * 0.10, fhy + 15.0 * scale, yg)
    h_we = 68.0 * smoothstep(58.0 * scale, 370.0 * scale, d_x) * flank_north_weight
    h_bg = np.minimum(85.0, np.maximum(h_n, h_we) + 0.18 * np.minimum(h_n, h_we))

    # South foreground soft drop (-3 -> -22 UU)
    h_fg = -19.0 * smoothstep(48.0 * scale, 260.0 * scale, d_s)

    z = GROUND_Z + h_bg + h_fg
    z = ndimage.gaussian_filter(z, sigma=2.8)

    # Hard flat collar protection around the 3D frame footprint
    dist_box = np.hypot(np.maximum(0.0, np.abs(xg) - fhx), np.maximum(0.0, np.abs(yg) - fhy))
    collar_w = smoothstep(26.0 * scale, 72.0 * scale, dist_box)
    z = GROUND_Z + (z - GROUND_Z) * collar_w
    return np.clip(z, -22.0, 85.0)


def build_sheet_grid(size_class: str, step_px: float = 8.0) -> dict:
    """Compute vertices, quads, UVs, and camera visibility checks for one board size class."""
    cls = BOARD_CLASSES[size_class]
    cam = PinholeCam(cls["dConceptUU"])
    gx = np.arange(EXT_MESH[0], EXT_MESH[2] + step_px * 0.5, step_px, dtype=np.float64)
    gy = np.arange(EXT_MESH[1], EXT_MESH[3] + step_px * 0.5, step_px, dtype=np.float64)
    fx, fy = np.meshgrid(gx, gy)
    pg = cam.ray_z(fx, fy, GROUND_Z)
    xg, yg = pg[..., 0], pg[..., 1]

    z_field = relief_height_uu(cls, xg, yg)
    P = cam.ray_z(fx, fy, z_field)

    # Exact central aperture cut at FRAME_HX - 4.0 x FRAME_HY - 4.0 (Marmoreal cp_proxies.py convention:
    # drop every cell completely inside the aperture; boundary ring stays strictly tucked under the 24-UU
    # solid wood frame at Z = -3.0, never entering the playable map footprint +-MAP_HX, +-MAP_HY).
    cut_x = cls["frameHX"] - APERTURE_INSET_UU
    cut_y = cls["frameHY"] - APERTURE_INSET_UU
    inside = (np.abs(xg) < cut_x) & (np.abs(yg) < cut_y)

    c_in = np.stack([inside[:-1, :-1], inside[1:, :-1], inside[1:, 1:], inside[:-1, 1:]], axis=0)
    keep = ~c_in.all(axis=0)

    ny, nx = P.shape[:2]
    used = np.zeros((ny, nx), dtype=bool)
    ncell = np.zeros((ny, nx), dtype=np.int32)
    jj, ii = np.nonzero(keep)
    for dj, di in ((0, 0), (1, 0), (1, 1), (0, 1)):
        used[jj + dj, ii + di] = True
        np.add.at(ncell, (jj + dj, ii + di), 1)

    index = -np.ones((ny, nx), dtype=np.int64)
    index[used] = np.arange(int(used.sum()), dtype=np.int64)
    verts = P[used]

    # Exact UV0 (PlateB) and UV1 (PlateA) from C0 projection of each vertex
    vc0, _ = cam.project(verts)
    u0 = (vc0[:, 0] - RECT_B[0]) / (RECT_B[2] - RECT_B[0])
    v0 = (vc0[:, 1] - RECT_B[1]) / (RECT_B[3] - RECT_B[1])
    u1 = (vc0[:, 0] - RECT_A[0]) / (RECT_A[2] - RECT_A[0])
    v1 = (vc0[:, 1] - RECT_A[1]) / (RECT_A[3] - RECT_A[1])

    # Quads CCW seen from C0 camera (+X right, +Y south/down)
    quads = np.stack([index[jj, ii], index[jj, ii + 1], index[jj + 1, ii + 1], index[jj + 1, ii]], axis=1)

    # Verify facing across C0, K1, K1x0.65, and K2x1.6
    facing_checks = {}
    A, B_, C_, D = verts[quads[:, 0]], verts[quads[:, 1]], verts[quads[:, 2]], verts[quads[:, 3]]
    nt = np.cross(C_ - A, D - B_)
    ctr = 0.25 * (A + B_ + C_ + D)
    for vname, vdist in (
        ("C0", cls["dConceptUU"]),
        ("K1", cls["dK1UU"]),
        ("K1x0.65", cls["dFarUU"]),
        ("K2x1.6", cls["dK2UU"]),
    ):
        vcam = PinholeCam(vdist)
        dot = np.einsum("ij,ij->i", nt, vcam.pos[None, :] - ctr)
        facing_checks[vname] = {"backFacing": int((dot <= 0).sum()), "minDot": round(float(dot.min()), 2)}

    # Verify zero vertex enters the playable board footprint +-MAP_HX, +-MAP_HY and flat collar near frame
    strict_inside = int(((np.abs(verts[:, 0]) < cls["mapHX"]) & (np.abs(verts[:, 1]) < cls["mapHY"])).sum())
    near_frame = (np.abs(verts[:, 0]) < cls["frameHX"] + 20.0) & (np.abs(verts[:, 1]) < cls["frameHY"] + 20.0)
    max_z_near_frame = float(verts[near_frame, 2].max()) if near_frame.any() else GROUND_Z

    # Check K1/K2 ray clearance: no vertex with Z > -2.5 projects onto the real board+frame footprint
    raised = verts[verts[:, 2] > GROUND_Z + 0.5]
    ray_intrusions = {}
    for vname, vdist in (("K1", cls["dK1UU"]), ("K1x0.65", cls["dFarUU"]), ("K2x1.6", cls["dK2UU"])):
        vcam = PinholeCam(vdist)
        # Project raised vertices onto Z=0 along view rays from vcam: if that hits |X|<=frameHX & |Y|<=frameHY AND raised is closer than Z=0 -> blocks ray!
        rdir = raised - vcam.pos[None, :]
        t_z0 = -vcam.pos[2] / np.where(np.abs(rdir[:, 2]) < 1e-9, -1e-9, rdir[:, 2])
        hit_z0 = vcam.pos[None, :] + t_z0[:, None] * rdir
        # t_z0 > 1.0 means raised vertex is in FRONT of the Z=0 plane along the ray!
        blocks = (t_z0 > 1.0) & (np.abs(hit_z0[:, 0]) <= cls["frameHX"]) & (np.abs(hit_z0[:, 1]) <= cls["frameHY"])
        ray_intrusions[vname] = int(blocks.sum())

    return {
        "class": size_class,
        "cls": cls,
        "camPosUE": [float(v) for v in cam.pos],
        "verts": verts,
        "quads": quads,
        "uv0": np.stack([u0, v0], axis=1),
        "uv1": np.stack([u1, v1], axis=1),
        "interior": (ncell[used] == 4) & (~inside[used]),
        "zGrid": z_field,
        "keepGrid": keep,
        "stats": {
            "stepPx": step_px,
            "gridShape": [int(ny), int(nx)],
            "vertsIn": int(len(verts)),
            "quadsIn": int(len(quads)),
            "zRangeUU": [round(float(verts[:, 2].min()), 3), round(float(verts[:, 2].max()), 3)],
            "apertureCutUU": [round(cut_x, 3), round(cut_y, 3)],
            "strictInsideApertureVerts": strict_inside,
            "maxZNearFrameUU": round(max_z_near_frame, 3),
            "facingChecks": facing_checks,
            "rayIntrusions": ray_intrusions,
        },
    }


def save_sheets_overview_preview(grids: dict[str, dict], out_path: Path) -> None:
    """Save a compact visual overview of the 3 relief depth sheets (heightmaps + apertures)."""
    from PIL import Image, ImageDraw

    panels = []
    for key in ("std", "compact", "lg"):
        if key not in grids:
            continue
        g = grids[key]
        z = g["zGrid"]
        keep = g["keepGrid"]
        # Map Z in [-22, +85] to RGB false-color (deep navy low -> teal flat -3 -> amber/gold high +85)
        t_hi = np.clip((z - GROUND_Z) / 88.0, 0.0, 1.0)
        t_lo = np.clip((GROUND_Z - z) / 20.0, 0.0, 1.0)
        r = np.clip(0.18 + 0.78 * t_hi - 0.10 * t_lo, 0, 1)
        gg = np.clip(0.28 + 0.45 * t_hi - 0.14 * t_lo, 0, 1)
        b = np.clip(0.36 - 0.20 * t_hi + 0.35 * t_lo, 0, 1)
        rgb = np.stack([r, gg, b], axis=-1)
        # Mask aperture dark grey
        ap = np.zeros_like(z, dtype=bool)
        ap[:-1, :-1] = ~keep
        rgb[ap] = np.array([0.08, 0.08, 0.10])
        im = Image.fromarray(np.round(rgb * 255).astype(np.uint8), "RGB").resize((560, 320), Image.BILINEAR)
        dr = ImageDraw.Draw(im)
        st = g["stats"]
        dr.rectangle([0, 0, 560, 26], fill=(12, 16, 24))
        dr.text(
            (8, 6),
            f"{key.upper()} ({g['cls']['fbxStem']}) Z={st['zRangeUU']} cut={st['apertureCutUU']} intr={st['rayIntrusions']}",
            fill=(235, 240, 250),
        )
        panels.append(im)
    if not panels:
        return
    canvas = Image.new("RGB", (560 * len(panels), 320), (10, 12, 16))
    for i, im in enumerate(panels):
        canvas.paste(im, (i * 560, 0))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path, format="JPEG", quality=90)


def blender_build_sheets_main(prepare_path: Path) -> None:
    """Headless Blender 5.2 worker: build & UM_FBX_v1-export the 3 shared relief sheet FBXs."""
    import bmesh
    import bpy
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree

    sys.path.insert(0, str(REPO / "tools" / "art" / "env_kit"))
    import k_blender as K  # noqa: E402

    S = K.S
    prep = json.loads(prepare_path.read_text(encoding="utf-8"))
    out_root = Path(prep["outRoot"])
    meshes_dir = out_root / "meshes"
    meshes_dir.mkdir(parents=True, exist_ok=True)
    angle_deg = float(prep.get("dissolveAngleDeg", 0.5))
    exports = []

    for key in prep["classes"]:
        info = prep["items"][key]
        fbx_stem = info["fbxStem"]
        npz_path = info["npz"]
        cam_pos_ue = info["camPosUE"]

        bpy.ops.wm.read_factory_settings(use_empty=True)
        d = np.load(npz_path)
        V, Q, uv0, uv1 = d["verts"], d["quads"], d["uv0"], d["uv1"]
        mb = K.MeshBuilder(fbx_stem, n_uv=2)
        mb.add_verts(V)
        f0 = np.c_[uv0[:, 0], 1.0 - uv0[:, 1]]
        f1 = np.c_[uv1[:, 0], 1.0 - uv1[:, 1]]
        for q in Q.tolist():
            mb.add_face(q, [[tuple(f0[i]) for i in q], [tuple(f1[i]) for i in q]], 0)
        quads_in = len(mb.F)
        obj = mb.to_object([K.flat_material("M_ConceptPaste", (0.2, 0.2, 0.2), 1.0)])
        me = obj.data

        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.dissolve_limit(
            bm,
            angle_limit=math.radians(angle_deg),
            use_dissolve_boundaries=False,
            verts=list(bm.verts),
            edges=list(bm.edges),
            delimit={"NORMAL"},
        )
        bmesh.ops.triangulate(bm, faces=list(bm.faces), quad_method="BEAUTY", ngon_method="BEAUTY")

        # Orient every triangle toward C0 camera (no sliver fold pinholes)
        cx, cy, cz = (float(v) for v in cam_pos_ue)
        cam_b = np.array([-cy / 100.0, -cx / 100.0, cz / 100.0])
        bm.normal_update()
        flip = [f for f in bm.faces if float(np.dot(np.array(f.normal), cam_b - np.array(f.calc_center_median()))) <= 0]
        if flip:
            bmesh.ops.reverse_faces(bm, faces=flip)

        # Surface fidelity against interior input grid points
        tree = BVHTree.FromBMesh(bm)
        interior = d["interior"]
        vb = np.c_[-V[interior, 1], -V[interior, 0], V[interior, 2]] / 100.0
        errs = []
        for p in vb:
            hit = tree.find_nearest(Vector(p), 1.0)
            errs.append(hit[3] * 100.0 if hit[0] is not None else float("inf"))
        errs = np.array(errs, dtype=np.float64)
        bm.to_mesh(me)
        bm.free()
        me.update()

        # Verify facing share in UE frame
        n_v = len(me.vertices)
        buf = np.zeros(n_v * 3)
        me.vertices.foreach_get("co", buf)
        b_arr = buf.reshape(-1, 3)
        ue_v = np.c_[-b_arr[:, 1] * 100.0, -b_arr[:, 0] * 100.0, b_arr[:, 2] * 100.0]
        cp = np.asarray(cam_pos_ue, dtype=np.float64)
        ok_f = tot_f = 0
        for poly in me.polygons:
            idx = list(poly.vertices)
            a, b_, c = ue_v[idx[0]], ue_v[idx[1]], ue_v[idx[2]]
            nrm = np.cross(c - a, b_ - a)
            tot_f += 1
            ok_f += int(float(np.dot(nrm, cp - a)) > 0)
        facing = ok_f / max(tot_f, 1)

        tris = S.triangles(obj)
        bounds_ue = K.bounds(ue_v)
        fbx_path = meshes_dir / f"{fbx_stem}.fbx"
        exp = K.export(obj, fbx_path)
        exp["um_fbx_v1_conformance"].append(
            {"setting": "Pivot: board-actor origin (map centre, Z=0 map plane)", "standard": True, "used": True, "conforms": True}
        )
        rt = K.roundtrip(fbx_path, tris, ["M_ConceptPaste"], bounds_ue)
        checks = {
            "single_mesh": rt["mesh_objects"] == 1,
            "triangles_preserved": rt["triangles"] == tris,
            "triangles_within_budget": tris <= 40000,
            "material_slots": rt["material_slots"] == ["M_ConceptPaste"],
            "uv0_present": "UVMap" in (rt["uv_layers"] or []),
            "uv1_present": "UV1" in (rt["uv_layers"] or []),
            "roundtrip_bounds_match_ue_frame": rt["ue_frame_matches_build"],
            "um_fbx_v1_conforms": all(x["conforms"] for x in exp["um_fbx_v1_conformance"]),
            "faces_c0_camera": facing == 1.0,
            "surface_error_p99_le_1uu": float(np.percentile(errs, 99)) <= 1.0,
            "no_misses": int(np.isinf(errs).sum()) == 0,
            "zero_aperture_intrusion": info["stats"]["strictInsideApertureVerts"] == 0,
            "zero_ray_intrusion": all(v == 0 for v in info["stats"]["rayIntrusions"].values()),
        }
        entry = {
            **exp,
            "name": fbx_stem,
            "sizeClass": key,
            "triangles": tris,
            "quadsBeforeDissolve": quads_in,
            "sliversFlippedToCamera": len(flip),
            "facingC0Share": round(facing, 5),
            "surfaceErrorUU": {
                "p50": round(float(np.median(errs)), 4),
                "p99": round(float(np.percentile(errs, 99)), 4),
                "max": round(float(errs.max()), 4),
                "misses": int(np.isinf(errs).sum()),
            },
            "boundsUeLocalUU": bounds_ue,
            "numpyStats": info["stats"],
            "roundtrip": rt,
            "checks": {k: bool(v) for k, v in checks.items()},
        }
        exports.append(entry)
        print(
            f"UNIV-SHEET {fbx_stem} tris={tris} (from {2 * quads_in}) facing={facing:.4f} "
            f"p99={entry['surfaceErrorUU']['p99']:.3f}uu all_ok={all(checks.values())}"
        )

    all_ok = all(all(e["checks"].values()) for e in exports)
    report = {
        "schema": "unmatched.universal-concept-sheets/1",
        "blenderVersion": bpy.app.version_string,
        "dissolveAngleDeg": angle_deg,
        "apertureInsetUU": APERTURE_INSET_UU,
        "groundZUU": GROUND_Z,
        "exports": exports,
        "checksPassed": all_ok,
    }
    K.write_json(out_root / "reports" / "sheets-build-report.json", report)
    print(f"UNIV-SHEETS-BUILD checksPassed={all_ok}")
    if not all_ok:
        sys.exit(1)


def cmd_sheets(classes: list[str], blender_exe: str, out_root: Path, step_px: float, dissolve_deg: float) -> int:
    scratch = out_root / "_scratch"
    scratch.mkdir(parents=True, exist_ok=True)
    grids = {}
    items = {}
    for key in classes:
        print(f"Building relief sheet grid for class '{key}'...")
        g = build_sheet_grid(key, step_px=step_px)
        grids[key] = g
        npz_path = scratch / f"sheet_{key}.npz"
        np.savez(
            npz_path,
            verts=g["verts"],
            quads=g["quads"],
            uv0=g["uv0"],
            uv1=g["uv1"],
            interior=g["interior"],
        )
        st = g["stats"]
        print(
            f"  {key}: verts={st['vertsIn']} quads={st['quadsIn']} Z={st['zRangeUU']} "
            f"cut={st['apertureCutUU']} nearZ={st['maxZNearFrameUU']} intr={st['rayIntrusions']}"
        )
        for vname, fc in st["facingChecks"].items():
            if fc["backFacing"] > 0:
                raise RuntimeError(f"{key}: {fc['backFacing']} quads back-facing in {vname}")
        if st["strictInsideApertureVerts"] > 0:
            raise RuntimeError(f"{key}: {st['strictInsideApertureVerts']} verts inside aperture")
        if any(v > 0 for v in st["rayIntrusions"].values()):
            raise RuntimeError(f"{key}: ray intrusions detected: {st['rayIntrusions']}")
        items[key] = {
            "fbxStem": g["cls"]["fbxStem"],
            "npz": npz_path.as_posix(),
            "camPosUE": g["camPosUE"],
            "stats": st,
        }

    save_sheets_overview_preview(grids, out_root / "previews" / "sheet_relief_overview.jpg")
    prep_path = scratch / "sheets-prepare.json"
    write_json_lf(
        prep_path,
        {"outRoot": out_root.resolve().as_posix(), "classes": classes, "dissolveAngleDeg": dissolve_deg, "items": items},
    )
    cmd = [
        blender_exe,
        "-b",
        "--factory-startup",
        "--python",
        str(Path(__file__).resolve()),
        "--",
        "--blender-build-sheets",
        str(prep_path),
    ]
    print("Running headless Blender:", " ".join(cmd))
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    (scratch / "blender-sheets.log").write_text(proc.stdout + "\n--- stderr ---\n" + proc.stderr, encoding="utf-8")
    for line in proc.stdout.splitlines():
        if line.startswith(("UNIV-", "Error", "Traceback")):
            print(" ", line)
    if proc.returncode != 0:
        print(f"Blender failed (code {proc.returncode}); see {scratch / 'blender-sheets.log'}")
    return proc.returncode


# --------------------------------------------------------------------------- Part 2: Automatic Plate Baker
def _fit_line_irls(u: np.ndarray, v: np.ndarray, iters: int = 12) -> tuple[float, float, float]:
    """Fit v = a*u + b with Huber IRLS; returns (a, b, median_abs_residual)."""
    u = np.asarray(u, dtype=np.float64)
    v = np.asarray(v, dtype=np.float64)
    wgt = np.ones_like(u)
    coef = np.array([0.0, float(np.median(v))])
    A = np.c_[u, np.ones_like(u)]
    for _ in range(iters):
        coef = np.linalg.lstsq(A * wgt[:, None], v * wgt, rcond=None)[0]
        res = np.abs(v - (coef[0] * u + coef[1]))
        mad = max(float(np.median(res)) * 1.4826, 0.25)
        wgt = np.where(res <= 2.0 * mad, 1.0, (2.0 * mad) / np.maximum(res, 1e-6))
    final_res = float(np.median(np.abs(v - (coef[0] * u + coef[1]))))
    return float(coef[0]), float(coef[1]), final_res


def _intersect_xy_lines(ax: float, bx: float, ay: float, by: float) -> np.ndarray:
    """Intersect x = ax*y + bx and y = ay*x + by."""
    den = 1.0 - ay * ax
    y = (ay * bx + by) / (den if abs(den) > 1e-9 else 1e-9)
    x = ax * y + bx
    return np.array([x, y], dtype=np.float64)


def bilinear_sample(img: np.ndarray, x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Bilinear sample (H, W, C) at continuous pixel coordinates (centres i + 0.5), edge-clamped."""
    h, w = img.shape[:2]
    fx = np.clip(np.asarray(x, dtype=np.float64) - 0.5, 0.0, w - 1.0)
    fy = np.clip(np.asarray(y, dtype=np.float64) - 0.5, 0.0, h - 1.0)
    x0 = np.floor(fx).astype(np.int64)
    y0 = np.floor(fy).astype(np.int64)
    x1 = np.minimum(x0 + 1, w - 1)
    y1 = np.minimum(y0 + 1, h - 1)
    ax = (fx - x0).astype(np.float32)
    ay = (fy - y0).astype(np.float32)
    if img.ndim == 3:
        ax = ax[..., None]
        ay = ay[..., None]
    top = img[y0, x0] * (1.0 - ax) + img[y0, x1] * ax
    bot = img[y1, x0] * (1.0 - ax) + img[y1, x1] * ax
    return (top * (1.0 - ay) + bot * ay).astype(np.float32)


def detect_inner_grey_quad(img_u8: np.ndarray) -> dict:
    """Step A1: Sub-pixel detection of the central flat neutral grey (#808080) board quad."""
    from scipy import ndimage

    arr = img_u8.astype(np.float32)
    h, w = arr.shape[:2]
    sat = arr.max(-1) - arr.min(-1)
    lum = arr[..., 0] * 0.2126 + arr[..., 1] * 0.7152 + arr[..., 2] * 0.0722

    # 1. Find the flattest low-saturation neutral-grey seed patch near the image centre
    best_score = 1e18
    best_seed = (w // 2, h // 2)
    best_med = np.array([128.0, 128.0, 128.0], dtype=np.float32)
    best_std = 2.0
    best_sat = 2.0
    pr = max(10, min(w, h) // 45)
    for fy in np.linspace(0.36, 0.66, 9):
        for fx in np.linspace(0.34, 0.66, 9):
            cx, cy = int(round(fx * w)), int(round(fy * h))
            patch = arr[cy - pr : cy + pr, cx - pr : cx + pr]
            psat = float(np.median(sat[cy - pr : cy + pr, cx - pr : cx + pr]))
            pmed = np.median(patch.reshape(-1, 3), axis=0)
            pstd = float(np.mean(patch.reshape(-1, 3).std(axis=0)))
            plum = float(0.2126 * pmed[0] + 0.7152 * pmed[1] + 0.0722 * pmed[2])
            if not (65.0 <= plum <= 195.0):
                continue
            center_bias = 8.0 * math.hypot(fx - 0.5, fy - 0.52)
            score = psat * 1.8 + pstd * 3.2 + 0.12 * abs(plum - 122.0) + center_bias
            if score < best_score:
                best_score = score
                best_seed = (cx, cy)
                best_med = pmed
                best_std = pstd
                best_sat = psat

    # Local gradient magnitude prevents leaking across subtle borders into stone/mist
    gx = ndimage.sobel(lum, axis=1) / 4.0
    gy = ndimage.sobel(lum, axis=0) / 4.0
    gmag = np.hypot(gx, gy)

    dist = np.linalg.norm(arr - best_med[None, None, :], axis=-1)
    sat_thr = max(18.0, best_sat + 12.0)
    dist_thr = max(26.0, best_std * 7.0 + 16.0)
    raw_mask = (sat < sat_thr) & (dist < dist_thr) & (gmag < 26.0)

    # Connected component containing seed (dilate seed slightly if needed)
    lbl, _ = ndimage.label(raw_mask)
    seed_lbl = int(lbl[best_seed[1], best_seed[0]])
    if seed_lbl == 0:
        # Fallback: relax gradient threshold
        raw_mask = (sat < sat_thr + 8.0) & (dist < dist_thr + 10.0)
        lbl, _ = ndimage.label(raw_mask)
        seed_lbl = int(lbl[best_seed[1], best_seed[0]])
    if seed_lbl == 0:
        raise RuntimeError(f"Could not find central grey seed component near {best_seed} (med={best_med.tolist()})")

    comp = lbl == seed_lbl
    comp = ndimage.binary_fill_holes(comp)
    comp = ndimage.binary_opening(comp, structure=np.ones((3, 3)))
    comp = ndimage.binary_closing(comp, structure=np.ones((5, 5)))
    # Re-label after opening to keep only the main central component
    lbl2, _ = ndimage.label(comp)
    seed_lbl2 = int(lbl2[best_seed[1], best_seed[0]])
    if seed_lbl2 == 0:
        counts = np.bincount(lbl2.ravel())
        counts[0] = 0
        seed_lbl2 = int(np.argmax(counts))
    comp = lbl2 == seed_lbl2

    # Refine seed median on core interior of comp
    eroded = ndimage.binary_erosion(comp, iterations=6)
    if eroded.sum() > 500:
        best_med = np.median(arr[eroded], axis=0)

    ys, xs = np.nonzero(comp)
    ymin, ymax = int(ys.min()), int(ys.max())
    bh = ymax - ymin
    if bh < h * 0.12:
        raise RuntimeError(f"Detected central grey region too small: height {bh}px vs {h}px")

    # 2. Initial IRLS fit on mask boundaries (skipping 10% near each corner)
    pad_y = max(12, int(round(bh * 0.10)))
    y_rows = np.arange(ymin + pad_y, ymax - pad_y + 1)
    xl_raw, xr_raw = [], []
    y_valid = []
    for y in y_rows:
        idx = np.nonzero(comp[y])[0]
        if len(idx) > 20:
            y_valid.append(y)
            xl_raw.append(float(idx[0]))
            xr_raw.append(float(idx[-1]))
    y_valid = np.array(y_valid, dtype=np.float64)
    al, bl, rl = _fit_line_irls(y_valid, np.array(xl_raw))
    ar, br, rr = _fit_line_irls(y_valid, np.array(xr_raw))

    # Top and bottom edges within interior x range
    x_lo_top = al * ymin + bl
    x_hi_top = ar * ymin + br
    top_w = x_hi_top - x_lo_top
    pad_x = max(16, int(round(top_w * 0.10)))
    x_cols = np.arange(int(round(x_lo_top)) + pad_x, int(round(x_hi_top)) - pad_x + 1)
    yt_raw, yb_raw, x_valid = [], [], []
    for x in x_cols:
        if 0 <= x < w:
            idx = np.nonzero(comp[:, x])[0]
            if len(idx) > 20:
                x_valid.append(x)
                yt_raw.append(float(idx[0]))
                yb_raw.append(float(idx[-1]))
    x_valid = np.array(x_valid, dtype=np.float64)
    at, bt, rt = _fit_line_irls(x_valid, np.array(yt_raw))
    ab, bb, rb = _fit_line_irls(x_valid, np.array(yb_raw))

    tl0 = _intersect_xy_lines(al, bl, at, bt)
    tr0 = _intersect_xy_lines(ar, br, at, bt)
    br0 = _intersect_xy_lines(ar, br, ab, bb)
    bl0 = _intersect_xy_lines(al, bl, ab, bb)

    # 3. Sub-pixel edge refinement: march perpendicular to each edge from inside grey -> dark frame border
    def refine_edge(p0: np.ndarray, p1: np.ndarray, outward_hint: np.ndarray, is_vertical: bool):
        pts_u, pts_v = [], []
        vec = p1 - p0
        elen = float(np.linalg.norm(vec))
        nrm = np.array([-vec[1], vec[0]], dtype=np.float64) / max(elen, 1e-9)
        if float(np.dot(nrm, outward_hint)) < 0:
            nrm = -nrm
        ts_scan = np.linspace(-5.0, 5.0, 81)  # 0.125 px step
        for frac in np.linspace(0.10, 0.90, 96):
            base = p0 + frac * vec
            sx = base[0] + ts_scan * nrm[0]
            sy = base[1] + ts_scan * nrm[1]
            rgb = bilinear_sample(arr, sx, sy)
            d_med = np.linalg.norm(rgb - best_med[None, :], axis=-1)
            # Inside is negative t (d_med small), outside is positive t (d_med rises sharply)
            in_val = float(np.median(d_med[:16]))
            out_val = float(np.percentile(d_med[-20:], 80))
            if out_val - in_val < 16.0:
                continue
            thr = in_val + 0.45 * (out_val - in_val)
            # First crossing from inside to outside
            above = np.nonzero(d_med >= thr)[0]
            if len(above) == 0 or above[0] == 0:
                continue
            k = int(above[0])
            denom = max(float(d_med[k] - d_med[k - 1]), 1e-6)
            t_hit = float(ts_scan[k - 1] + (thr - d_med[k - 1]) / denom * (ts_scan[k] - ts_scan[k - 1]))
            hit = base + t_hit * nrm
            if is_vertical:
                pts_u.append(hit[1])
                pts_v.append(hit[0])
            else:
                pts_u.append(hit[0])
                pts_v.append(hit[1])
        if len(pts_u) < 20:
            return None
        return _fit_line_irls(np.array(pts_u), np.array(pts_v))

    ref_l = refine_edge(tl0, bl0, np.array([-1.0, 0.0]), True)
    ref_r = refine_edge(tr0, br0, np.array([1.0, 0.0]), True)
    ref_t = refine_edge(tl0, tr0, np.array([0.0, -1.0]), False)
    ref_b = refine_edge(bl0, br0, np.array([0.0, 1.0]), False)
    if ref_l:
        al, bl, rl = ref_l
    if ref_r:
        ar, br, rr = ref_r
    if ref_t:
        at, bt, rt = ref_t
    if ref_b:
        ab, bb, rb = ref_b

    tl = _intersect_xy_lines(al, bl, at, bt)
    tr = _intersect_xy_lines(ar, br, at, bt)
    br_pt = _intersect_xy_lines(ar, br, ab, bb)
    bl_pt = _intersect_xy_lines(al, bl, ab, bb)
    corners = np.stack([tl, tr, br_pt, bl_pt], axis=0)

    # Validation metrics
    area_frac = float(comp.mean())
    top_len = float(np.linalg.norm(tr - tl))
    bot_len = float(np.linalg.norm(br_pt - bl_pt))
    max_res = max(rl, rr, rt, rb)
    horiz_tilt = max(abs(at), abs(ab))
    ok = (
        0.05 <= area_frac <= 0.60
        and bot_len >= top_len * 0.96
        and max_res <= 2.5
        and horiz_tilt <= 0.08
        and bool(np.all(np.isfinite(corners)))
    )
    return {
        "corners": corners,  # (4, 2): TL, TR, BR, BL
        "seedPx": list(best_seed),
        "greyMedianRgb": [round(float(v), 2) for v in best_med],
        "areaFraction": round(area_frac, 4),
        "topWidthPx": round(top_len, 2),
        "botWidthPx": round(bot_len, 2),
        "taperRatio": round(bot_len / max(top_len, 1e-6), 4),
        "edgeResidualsPx": {
            "left": round(rl, 3),
            "right": round(rr, 3),
            "top": round(rt, 3),
            "bottom": round(rb, 3),
            "max": round(max_res, 3),
        },
        "horizTilt": round(horiz_tilt, 5),
        "ok": bool(ok),
    }


def detect_outer_painted_frame(
    img_u8: np.ndarray,
    cls: dict,
    inner_corners: np.ndarray,
    outer_pad_uu: float = 5.0,
    max_outer_uu_override: float | None = None,
    fixed_outer_uu: float | None = None,
) -> dict:
    """Step A2: Illumination-immune outer painted-frame detection combining:
      1) Vector-coherent straight edge peaks ||median_t(RGB(d+3) - RGB(d))|| (immune to ornate inner carving!)
      2) High-pass longitudinal texture hp70 (immune to smooth lantern/fire illumination gradients!)
      3) Post-detection brown wood-collar scrubber (clears stepped multi-tier ornate frames like Hanging Gardens / LG boards!)
      4) 4-side geometric rail consistency (W == E symmetry + N/S/W/E rail width sanity).
    """
    from scipy import ndimage

    arr = img_u8.astype(np.float32)
    h, w = arr.shape[:2]
    cam = PinholeCam(cls["dConceptUU"])
    mhx, mhy = cls["mapHX"], cls["mapHY"]
    fhx, fhy = cls["frameHX"], cls["frameHY"]
    board_scale = mhx / 445.6666667
    max_frame_uu = int(round(max_outer_uu_override)) if max_outer_uu_override is not None else int(round(162.0 * board_scale))
    scan_max = max(max_frame_uu + 24, 60)

    world_map = np.array([[-mhx, -mhy, 0.0], [mhx, -mhy, 0.0], [mhx, mhy, 0.0], [-mhx, mhy, 0.0]], dtype=np.float64)
    c0_map, _ = cam.project(world_map)
    H_in = solve_homography(c0_map, inner_corners)

    if fixed_outer_uu is not None:
        v = float(max(0.0, fixed_outer_uu))
        outer_uu = {"north": v, "south": v, "west": v, "east": v}
        side_diag = {s: {"dFinalUU": round(v, 2), "mode": "fixed"} for s in outer_uu}
    else:
        sides_spec = [
            ("north", 1, -1.0, mhy, mhx),
            ("south", 1, 1.0, mhy, mhx),
            ("west", 0, -1.0, mhx, mhy),
            ("east", 0, 1.0, mhx, mhy),
        ]
        ds = np.arange(0.0, float(scan_max), 1.0, dtype=np.float64)
        outer_uu = {}
        side_diag = {}
        all_coh_peaks: dict[str, list[int]] = {}
        side_profiles: dict[str, dict] = {}

        for side, axis, sign, half, lat_half in sides_spec:
            ts = np.linspace(-0.72 * lat_half, 0.72 * lat_half, 180)
            DD, TT = np.meshgrid(ds, ts)
            if axis == 1:
                X, Y = TT, sign * (half + DD)
            else:
                X, Y = sign * (half + DD), TT
            pts3d = np.stack([X, Y, np.zeros_like(X)], axis=-1).reshape(-1, 3)
            c0p, _ = cam.project(pts3d)
            spx, spy = apply_homography(H_in, c0p[:, 0], c0p[:, 1])
            vals = bilinear_sample(arr, spx, spy).reshape(len(ts), len(ds), 3)

            vdiff = vals[:, 3:, :] - vals[:, :-3, :]
            coh_edge = np.zeros(len(ds), dtype=np.float64)
            coh_edge[1:-2] = np.linalg.norm(np.median(vdiff, axis=0), axis=-1)

            smooth_t = ndimage.gaussian_filter1d(vals, sigma=10.0, axis=0)
            hp70 = np.percentile(np.linalg.norm(vals - smooth_t, axis=-1), 70, axis=0)
            med_rgb = np.median(vals, axis=0)
            med_lum = med_rgb @ LUMA_W
            wood_rgb = np.median(vals[:, 16:36, :].reshape(-1, 3), axis=0)
            wood_hp = float(np.median(hp70[16:36]))
            col_dist = np.linalg.norm(med_rgb - wood_rgb[None, :], axis=-1)

            is_wood_col = (col_dist < 58.0) & (med_lum < 135.0) & (med_lum > 14.0)
            d_ceil = max_frame_uu
            consec = 0
            last_wood = 34
            for d_idx in range(28, min(scan_max - 8, max_frame_uu + 12)):
                if bool(is_wood_col[d_idx]):
                    last_wood = d_idx
                in_shadow_skirt = (float(med_lum[d_idx]) <= 26.0) and (d_idx - last_wood <= 22)
                smooth_bar = (float(hp70[d_idx]) < max(14.0, wood_hp * 1.75 + 3.5)) and (float(col_dist[d_idx]) < 72.0)
                if bool(is_wood_col[d_idx]) or in_shadow_skirt or smooth_bar:
                    consec = 0
                else:
                    consec += 1
                    if consec >= 8:
                        d_ceil = d_idx - 7
                        break

            wide_peaks = [
                d_idx
                for d_idx in range(28, min(scan_max - 6, max_frame_uu + 4))
                if coh_edge[d_idx] >= 12.0
                and coh_edge[d_idx] >= coh_edge[d_idx - 1]
                and coh_edge[d_idx] >= coh_edge[d_idx + 1]
                and float(np.median(med_lum[max(12, d_idx - 10) : max(14, d_idx - 2)])) < 140.0
            ]
            all_coh_peaks[side] = wide_peaks
            side_profiles[side] = {
                "med_rgb": med_rgb,
                "med_lum": med_lum,
                "col_dist": col_dist,
                "hp70": hp70,
                "wood_hp": wood_hp,
            }

            hp_thr = max(16.0, wood_hp * 2.1 + 5.0)
            d_hp = min(d_ceil, int(round(115.0 * board_scale)))
            for d_idx in range(24, min(max_frame_uu, d_ceil + 6)):
                if float(np.mean(hp70[d_idx : d_idx + 8])) > hp_thr:
                    d_hp = d_idx
                    break

            hi_d = min(max_frame_uu, d_ceil + 6)
            in_peaks = [d_idx for d_idx in wide_peaks if d_idx <= hi_d]
            d_coh = in_peaks[-1] if in_peaks else d_hp
            d_edge = max(d_hp, d_coh)

            step_dark = 0
            while d_edge < min(max_frame_uu, d_ceil + 12) and step_dark < 12 and float(med_lum[d_edge]) < 18.0:
                d_edge += 1
                step_dark += 1

            d_scrub = int(d_edge)
            scrub_limit = min(max_frame_uu, d_scrub + int(round(46.0 * board_scale)))
            while d_scrub < scrub_limit:
                mr = med_rgb[d_scrub]
                is_warm_wood = (float(mr[0]) > float(mr[1]) + 2.0) and (float(mr[1]) > float(mr[2]) + 2.0)
                low_tex = float(hp70[d_scrub]) < max(22.0, wood_hp * 2.3 + 4.0)
                close_wood = float(col_dist[d_scrub]) < 48.0 and float(med_lum[d_scrub]) < 128.0
                if (close_wood and low_tex) or (is_warm_wood and low_tex and float(med_lum[d_scrub]) < 95.0 and float(col_dist[d_scrub]) < 62.0):
                    d_scrub += 1
                else:
                    break
            if d_scrub > d_edge:
                d_edge = d_scrub

            d_final = float(np.clip(d_edge + outer_pad_uu, FRAME_UU, float(max_frame_uu)))
            outer_uu[side] = d_final
            side_diag[side] = {
                "woodRgb": [round(float(v), 1) for v in wood_rgb],
                "woodHp70": round(wood_hp, 2),
                "dCeilUU": int(d_ceil),
                "dHpUU": int(d_hp),
                "dCohUU": int(d_coh),
                "dScrubUU": int(d_scrub),
                "dFinalUU": round(d_final, 2),
            }

        w_d, e_d = outer_uu["west"], outer_uu["east"]
        ns_ref = max(outer_uu["north"], outer_uu["south"])
        if abs(w_d - e_d) <= 38.0 * board_scale:
            we_sym = max(w_d, e_d) if max(w_d, e_d) <= max(ns_ref * 1.28, 115.0 * board_scale) else 0.5 * (w_d + e_d)
        else:
            we_sym = w_d if abs(w_d - ns_ref) <= abs(e_d - ns_ref) else e_d
        if we_sym < 0.65 * ns_ref:
            cands = [p for p in (all_coh_peaks["west"] + all_coh_peaks["east"]) if 0.68 * ns_ref <= p <= min(float(max_frame_uu), 1.18 * ns_ref)]
            if cands:
                we_sym = min(cands, key=lambda p: abs(p - 0.92 * ns_ref)) + outer_pad_uu
        we_sym = float(np.clip(we_sym, FRAME_UU, float(max_frame_uu)))
        outer_uu["west"] = round(we_sym, 2)
        outer_uu["east"] = round(we_sym, 2)

        for s, lo_ratio, target_ratio in (("north", 0.68, 0.96), ("south", 0.60, 0.85)):
            if outer_uu[s] < lo_ratio * we_sym:
                cands = [p for p in all_coh_peaks[s] if lo_ratio * we_sym <= p <= min(float(max_frame_uu), 1.18 * we_sym)]
                if cands:
                    best = min(cands, key=lambda p: abs(p - target_ratio * we_sym))
                    outer_uu[s] = round(float(np.clip(best + outer_pad_uu, FRAME_UU, float(max_frame_uu))), 2)

    # Check K1 real-art coverage under H_out; only cap if real-art coverage drops below 86% (new no-mirror vignette handles outer margin seamlessly!)
    k1_cam = PinholeCam(cls["dK1UU"])
    k1_grid_x = np.linspace(40.0, C0_W - 40.0, 24)
    k1_grid_y = np.linspace(30.0, C0_H - 30.0, 16)
    KX, KY = np.meshgrid(k1_grid_x, k1_grid_y)
    k1_world = k1_cam.ray_z(KX, KY, GROUND_Z)
    k1_c0, _ = cam.project(k1_world.reshape(-1, 3))
    k1_c0 = k1_c0.reshape(-1, 2)

    world_frame = np.array(
        [[-fhx, -fhy, GROUND_Z], [fhx, -fhy, GROUND_Z], [fhx, fhy, GROUND_Z], [-fhx, fhy, GROUND_Z]], dtype=np.float64
    )
    c0_frame_foot, _ = cam.project(world_frame)

    def eval_outer(ou: dict[str, float]):
        ow = np.array(
            [
                [-mhx - ou["west"], -mhy - ou["north"], 0.0],
                [mhx + ou["east"], -mhy - ou["north"], 0.0],
                [mhx + ou["east"], mhy + ou["south"], 0.0],
                [-mhx - ou["west"], mhy + ou["south"], 0.0],
            ],
            dtype=np.float64,
        )
        oc0, _ = cam.project(ow)
        sox, soy = apply_homography(H_in, oc0[:, 0], oc0[:, 1])
        src_out = np.stack([sox, soy], axis=-1)
        H_out = solve_homography(c0_frame_foot, src_out)
        kx, ky = apply_homography(H_out, k1_c0[:, 0], k1_c0[:, 1])
        inside_k1 = (kx >= 0.0) & (kx <= w) & (ky >= 0.0) & (ky <= h)
        return src_out, H_out, float(inside_k1.mean())

    src_outer, H_out, k1_cov = eval_outer(outer_uu)
    capped = False
    if k1_cov < 0.86:
        for alpha in np.linspace(0.85, 0.0, 18):
            cand = {s: FRAME_UU + alpha * (outer_uu[s] - FRAME_UU) for s in outer_uu}
            so_c, ho_c, cov_c = eval_outer(cand)
            if cov_c >= 0.86 or alpha == 0.0:
                src_outer, H_out, k1_cov = so_c, ho_c, cov_c
                residual_rim_uu = {s: round(max(0.0, outer_uu[s] - cand[s]), 2) for s in outer_uu}
                outer_uu_used = {s: round(cand[s], 2) for s in outer_uu}
                capped = True
                break
    else:
        residual_rim_uu = {s: 0.0 for s in outer_uu}
        outer_uu_used = {s: round(outer_uu[s], 2) for s in outer_uu}

    return {
        "outerCorners": src_outer,  # (4, 2): OTL, OTR, OBR, OBL
        "H_in": H_in,
        "H_out": H_out,
        "detectedOuterUU": {s: round(outer_uu[s], 2) for s in outer_uu},
        "usedOuterUU": outer_uu_used,
        "residualRimUU": residual_rim_uu,
        "k1SourceCoverage": round(k1_cov, 4),
        "cappedForCoverage": capped,
        "sides": side_diag,
    }


def _lanczos_kernel(x: np.ndarray, a: int = 3) -> np.ndarray:
    x = np.abs(x)
    out = np.where(
        x < 1e-6,
        1.0,
        a * np.sin(np.pi * x) * np.sin(np.pi * x / a) / np.maximum(np.pi * np.pi * x * x, 1e-12),
    )
    return np.where(x < a, out, 0.0).astype(np.float32)


def lanczos3_sample_clamped(
    img_f32: np.ndarray,
    px: np.ndarray,
    py: np.ndarray,
    sx: float = 1.0,
    sy: float = 1.0,
    a: int = 3,
) -> np.ndarray:
    """Separable Lanczos-3 resampling with pure edge-clamp past image borders (ZERO mirror-fold reflections!)."""
    h, w = img_f32.shape[:2]
    sx = max(float(sx), 1.0)
    sy = max(float(sy), 1.0)
    u = np.asarray(px, dtype=np.float64) - 0.5
    v = np.asarray(py, dtype=np.float64) - 0.5
    u0 = np.floor(u).astype(np.int64)
    v0 = np.floor(v).astype(np.int64)
    rx = int(math.ceil(a * sx))
    ry = int(math.ceil(a * sy))

    wxs, ixs = [], []
    for k in range(-rx + 1, rx + 1):
        xi = u0 + k
        wxs.append(_lanczos_kernel((u - xi) / sx, a))
        ixs.append(np.clip(xi, 0, w - 1))

    acc = np.zeros(u.shape + (img_f32.shape[2],), dtype=np.float32)
    wsum = np.zeros(u.shape, dtype=np.float32)
    for k in range(-ry + 1, ry + 1):
        yi = v0 + k
        wy = _lanczos_kernel((v - yi) / sy, a)
        yc = np.clip(yi, 0, h - 1)
        row = np.zeros_like(acc)
        rs = np.zeros(u.shape, dtype=np.float32)
        for wx, xc in zip(wxs, ixs):
            row += wx[..., None] * img_f32[yc, xc]
            rs += wx
        acc += wy[..., None] * row
        wsum += wy * rs
    return np.clip(acc / np.where(np.abs(wsum) < 1e-6, 1.0, wsum)[..., None], 0.0, 1.0)


def apply_highlight_soft_knee(rgb_f32: np.ndarray, knee: float = 0.68, ceiling: float = 0.92) -> np.ndarray:
    """Hue-preserving C1 Reinhard luminance soft-knee above `knee` to tame bright surround glare hotspots."""
    lum = (rgb_f32 @ LUMA_W).astype(np.float32)
    headroom = max(0.05, float(ceiling - knee))
    over = np.maximum(0.0, lum - knee)
    lum_out = np.where(lum > knee, knee + headroom * over / (headroom + over), lum)
    scale = (lum_out / np.maximum(lum, 1e-5))[..., None]
    return np.clip(rgb_f32 * scale, 0.0, 1.0).astype(np.float32)


def _smooth_margin_warp(e: np.ndarray, scale: float, t: float = 45.0) -> np.ndarray:
    """C-infinity monotone exterior distance warp: f(0)=0, f'(0)=1, asymptotically slope `scale`."""
    if scale <= 1.0001:
        return e
    return e + (scale - 1.0) * (e - t * np.log1p(np.maximum(e, 0.0) / t))


def solve_k1_margin_scales(
    cls: dict,
    H_in: np.ndarray,
    rim_uu: dict[str, float],
    src_w: int,
    src_h: int,
    border_px: float = 6.0,
    max_scale: float = 6.0,
    t_blend: float = 45.0,
) -> dict[str, float]:
    """Solve per-side C-infinity exterior margin scales so K1's 4 screen edges fit cleanly inside the source painting."""
    cam = PinholeCam(cls["dConceptUU"])
    k1_cam = PinholeCam(cls["dK1UU"])
    mhx, mhy, fhx, fhy = cls["mapHX"], cls["mapHY"], cls["frameHX"], cls["frameHY"]

    # Sample the 4 mid-edges of K1 (avoiding extreme corners where perspective widens)
    pts_n = k1_cam.ray_z(np.linspace(320.0, 1600.0, 16), np.full(16, 4.0), GROUND_Z)
    pts_s = k1_cam.ray_z(np.linspace(320.0, 1600.0, 16), np.full(16, C0_H - 4.0), GROUND_Z)
    pts_w = k1_cam.ray_z(np.full(16, 4.0), np.linspace(220.0, 860.0, 16), GROUND_Z)
    pts_e = k1_cam.ray_z(np.full(16, C0_W - 4.0), np.linspace(220.0, 860.0, 16), GROUND_Z)

    def map_pts(pts3d: np.ndarray, sc: dict[str, float]) -> tuple[np.ndarray, np.ndarray]:
        xg = pts3d[:, 0]
        yg = pts3d[:, 1]
        t_x = (xg + fhx) / (2.0 * fhx)
        t_y = (yg + fhy) / (2.0 * fhy)
        ux = -(mhx + rim_uu["west"]) * (1.0 - t_x) + (mhx + rim_uu["east"]) * t_x
        uy = -(mhy + rim_uu["north"]) * (1.0 - t_y) + (mhy + rim_uu["south"]) * t_y
        m_w = xg < -fhx
        m_e = xg > fhx
        m_n = yg < -fhy
        m_s = yg > fhy
        if m_w.any():
            ux = np.where(m_w, -(mhx + rim_uu["west"] + _smooth_margin_warp(-fhx - xg, sc["west"], t_blend)), ux)
        if m_e.any():
            ux = np.where(m_e, (mhx + rim_uu["east"] + _smooth_margin_warp(xg - fhx, sc["east"], t_blend)), ux)
        if m_n.any():
            uy = np.where(m_n, -(mhy + rim_uu["north"] + _smooth_margin_warp(-fhy - yg, sc["north"], t_blend)), uy)
        if m_s.any():
            uy = np.where(m_s, (mhy + rim_uu["south"] + _smooth_margin_warp(yg - fhy, sc["south"], t_blend)), uy)
        c0p, _ = cam.project(np.stack([ux, uy, np.full_like(ux, GROUND_Z)], axis=-1))
        return apply_homography(H_in, c0p[:, 0], c0p[:, 1])

    scales = {"north": 1.0, "south": 1.0, "west": 1.0, "east": 1.0}
    for _ in range(3):
        # Solve north: median(py) == border_px (ensures center north landmarks like UFO dome stay cleanly below top edge!)
        lo, hi = 1.0, max_scale
        for _ in range(20):
            mid = 0.5 * (lo + hi)
            scales["north"] = mid
            _, py = map_pts(pts_n, scales)
            if float(np.median(py)) > border_px:
                lo = mid
            else:
                hi = mid
        scales["north"] = round(0.5 * (lo + hi), 3)

        # Solve south: max(py) == src_h - border_px
        lo, hi = 1.0, max_scale
        for _ in range(20):
            mid = 0.5 * (lo + hi)
            scales["south"] = mid
            _, py = map_pts(pts_s, scales)
            if float(np.percentile(py, 85)) < src_h - border_px:
                lo = mid
            else:
                hi = mid
        scales["south"] = round(0.5 * (lo + hi), 3)

        # Solve west: min(px) == border_px
        lo, hi = 1.0, max_scale
        for _ in range(20):
            mid = 0.5 * (lo + hi)
            scales["west"] = mid
            px, _ = map_pts(pts_w, scales)
            if float(np.percentile(px, 15)) > border_px:
                lo = mid
            else:
                hi = mid
        scales["west"] = round(0.5 * (lo + hi), 3)

        # Solve east: max(px) == src_w - border_px
        lo, hi = 1.0, max_scale
        for _ in range(20):
            mid = 0.5 * (lo + hi)
            scales["east"] = mid
            px, _ = map_pts(pts_e, scales)
            if float(np.percentile(px, 85)) < src_w - border_px:
                lo = mid
            else:
                hi = mid
        scales["east"] = round(0.5 * (lo + hi), 3)

    # Keep west & east symmetric so architecture stays balanced
    we = round(min(scales["west"], scales["east"]), 3)
    scales["west"] = we
    scales["east"] = we
    return scales


def resample_registered_plate(
    src_f32: np.ndarray,
    cls: dict,
    H: np.ndarray,
    rect_c0: list[float],
    size: tuple[int, int],
    residual_rim_uu: dict[str, float] | None = None,
    chunk_rows: int = 64,
    highlight_knee: float = 0.68,
    highlight_ceiling: float = 0.92,
    margin_scales: dict[str, float] | None = None,
    margin_rim_uu: dict[str, float] | None = None,
    return_pre_knee: bool = False,
) -> tuple:
    """Resample registered RGBA plate + outside-source distance map over rect_c0 via Lanczos-3.

    Returns:
      rgba_f32  (H, W, 4) float32 sRGB [0..1] (with inward-bleed fill inside frame & seamless outpaint outside source)
      dist_c0   (H, W) float32 outward distance in C0 pixels outside valid source image
      inside_fr (H, W) bool True inside +-FRAME_HX, +-FRAME_HY on ground plane Z=-3
    """
    from scipy import ndimage

    w_out, h_out = size
    x0, y0, x1, y1 = (float(v) for v in rect_c0)
    cam = PinholeCam(cls["dConceptUU"])
    fhx, fhy = cls["frameHX"], cls["frameHY"]
    sh, sw = src_f32.shape[:2]

    # Estimate source pixels per output texel for anti-aliased Lanczos widening
    c_mid_x, c_mid_y = apply_homography(H, np.array([960.0, 961.0, 960.0]), np.array([540.0, 540.0, 541.0]))
    src_per_c0_x = math.hypot(c_mid_x[1] - c_mid_x[0], c_mid_y[1] - c_mid_y[0])
    src_per_c0_y = math.hypot(c_mid_x[2] - c_mid_x[0], c_mid_y[2] - c_mid_y[0])
    sx = src_per_c0_x * (x1 - x0) / w_out
    sy = src_per_c0_y * (y1 - y0) / h_out

    xs_all = x0 + (np.arange(w_out, dtype=np.float64) + 0.5) * (x1 - x0) / w_out
    ys_all = y0 + (np.arange(h_out, dtype=np.float64) + 0.5) * (y1 - y0) / h_out

    rgb = np.zeros((h_out, w_out, 3), dtype=np.float32)
    in_src = np.zeros((h_out, w_out), dtype=bool)
    inside_frame = np.zeros((h_out, w_out), dtype=bool)
    alpha = np.ones((h_out, w_out), dtype=np.float32)

    has_rim = residual_rim_uu is not None and any(v > 1.0 for v in residual_rim_uu.values())
    has_margin_warp = margin_scales is not None and any(v > 1.001 for v in margin_scales.values())
    mhx, mhy = cls["mapHX"], cls["mapHY"]
    rim_map = margin_rim_uu or {"north": FRAME_UU, "south": FRAME_UU, "west": FRAME_UU, "east": FRAME_UU}
    if has_margin_warp:
        sx *= max(1.0, 0.5 * (margin_scales["west"] + margin_scales["east"]))
        sy *= max(1.0, 0.5 * (margin_scales["north"] + margin_scales["south"]))

    for r0 in range(0, h_out, chunk_rows):
        r1 = min(h_out, r0 + chunk_rows)
        FX, FY = np.meshgrid(xs_all, ys_all[r0:r1])
        Pg = cam.ray_z(FX, FY, GROUND_Z)
        Xg, Yg = Pg[..., 0], Pg[..., 1]

        in_fr = (np.abs(Xg) < fhx) & (np.abs(Yg) < fhy)
        inside_frame[r0:r1] = in_fr

        # Alpha cut: 1.0 outside (FRAME_HX - 4, FRAME_HY - 4), 0.0 inside (FRAME_HX - 5, FRAME_HY - 5)
        dist_cut = np.maximum(np.abs(Xg) - (fhx - 5.0), np.abs(Yg) - (fhy - 5.0))
        alpha[r0:r1] = np.clip(dist_cut, 0.0, 1.0).astype(np.float32)

        SX, SY = FX, FY
        if has_margin_warp:
            t_x = (Xg + fhx) / (2.0 * fhx)
            t_y = (Yg + fhy) / (2.0 * fhy)
            ux = -(mhx + rim_map["west"]) * (1.0 - t_x) + (mhx + rim_map["east"]) * t_x
            uy = -(mhy + rim_map["north"]) * (1.0 - t_y) + (mhy + rim_map["south"]) * t_y
            m_w = Xg < -fhx
            m_e = Xg > fhx
            m_n = Yg < -fhy
            m_s = Yg > fhy
            if m_w.any():
                ux = np.where(m_w, -(mhx + rim_map["west"] + _smooth_margin_warp(-fhx - Xg, margin_scales["west"])), ux)
            if m_e.any():
                ux = np.where(m_e, (mhx + rim_map["east"] + _smooth_margin_warp(Xg - fhx, margin_scales["east"])), ux)
            if m_n.any():
                uy = np.where(m_n, -(mhy + rim_map["north"] + _smooth_margin_warp(-fhy - Yg, margin_scales["north"])), uy)
            if m_s.any():
                uy = np.where(m_s, (mhy + rim_map["south"] + _smooth_margin_warp(Yg - fhy, margin_scales["south"])), uy)
            q, _ = cam.project(np.stack([ux.ravel(), uy.ravel(), np.full(ux.size, GROUND_Z)], axis=-1))
            SX = q[:, 0].reshape(FX.shape)
            SY = q[:, 1].reshape(FY.shape)
        elif has_rim:
            # C0/C1-continuous monotonic rubber-stretch across frame boundaries (ZERO step seams at Yg=+-fhy / Xg=+-fhx!)
            rw = float(residual_rim_uu.get("west", 0.0))
            re_ = float(residual_rim_uu.get("east", 0.0))
            rn = float(residual_rim_uu.get("north", 0.0))
            rs = float(residual_rim_uu.get("south", 0.0))
            tx = np.clip((Xg + fhx) / (2.0 * fhx), 0.0, 1.0)
            ty = np.clip((Yg + fhy) / (2.0 * fhy), 0.0, 1.0)
            ux = -(fhx + rw) * (1.0 - tx) + (fhx + re_) * tx
            uy = -(fhy + rn) * (1.0 - ty) + (fhy + rs) * ty
            if rw > 0.5:
                m_w = Xg < -fhx
                if m_w.any():
                    e = np.maximum(0.0, -fhx - Xg)
                    dw = max(2.2 * rw, 160.0)
                    ux = np.where(m_w, -(fhx + e + rw * (1.0 - smoothstep(0.0, dw, e))), ux)
            else:
                ux = np.where(Xg < -fhx, Xg, ux)
            if re_ > 0.5:
                m_e = Xg > fhx
                if m_e.any():
                    e = np.maximum(0.0, Xg - fhx)
                    de = max(2.2 * re_, 160.0)
                    ux = np.where(m_e, (fhx + e + re_ * (1.0 - smoothstep(0.0, de, e))), ux)
            else:
                ux = np.where(Xg > fhx, Xg, ux)
            if rn > 0.5:
                m_n = Yg < -fhy
                if m_n.any():
                    e = np.maximum(0.0, -fhy - Yg)
                    dn = max(2.2 * rn, 160.0)
                    uy = np.where(m_n, -(fhy + e + rn * (1.0 - smoothstep(0.0, dn, e))), uy)
            else:
                uy = np.where(Yg < -fhy, Yg, uy)
            if rs > 0.5:
                m_s = Yg > fhy
                if m_s.any():
                    e = np.maximum(0.0, Yg - fhy)
                    ds = max(2.2 * rs, 160.0)
                    uy = np.where(m_s, (fhy + e + rs * (1.0 - smoothstep(0.0, ds, e))), uy)
            else:
                uy = np.where(Yg > fhy, Yg, uy)
            moved = ((np.abs(ux - Xg) > 1e-3) | (np.abs(uy - Yg) > 1e-3)) & (~in_fr)
            if moved.any():
                SX = FX.copy()
                SY = FY.copy()
                q, _ = cam.project(np.stack([ux[moved], uy[moved], np.full(int(moved.sum()), GROUND_Z)], axis=-1))
                SX[moved], SY[moved] = q[:, 0], q[:, 1]

        px, py = apply_homography(H, SX, SY)
        in_src[r0:r1] = (px >= 1.5) & (px <= sw - 1.5) & (py >= 1.5) & (py <= sh - 1.5)
        rgb[r0:r1] = lanczos3_sample_clamped(src_f32, px, py, sx=sx, sy=sy, a=3)

    # Anti-barcode highlight-clamped shadowed atmospheric vignette extension past source borders!
    # Prevents bright lamps, Ferris wheels, crystals, walls, or sparkles near source borders from
    # stretching radially into glaring 1D barcode beams at K1x0.65 zoom-out or K2x1.6 edges.
    c0_per_tx_x = (x1 - x0) / w_out
    c0_per_tx_y = (y1 - y0) / h_out
    out_src = ~in_src
    if out_src.any():
        dist_c0 = ndimage.distance_transform_edt(out_src, sampling=(c0_per_tx_y, c0_per_tx_x)).astype(np.float32)
        in_dist = ndimage.distance_transform_edt(in_src, sampling=(c0_per_tx_y, c0_per_tx_x)).astype(np.float32)
        valid_lum = (rgb @ LUMA_W)
        valid_mask = in_src & (~inside_frame)
        if valid_mask.any():
            dark_thr = float(np.percentile(valid_lum[valid_mask], 30))
            dark_px = rgb[valid_mask & (valid_lum <= dark_thr)]
            amb_col = (np.median(dark_px, axis=0) * 0.38).astype(np.float32) if len(dark_px) > 10 else np.array([0.03, 0.035, 0.045], dtype=np.float32)
            edge_luma_cap = float(np.clip(np.percentile(valid_lum[valid_mask], 35), 0.08, 0.24))
        else:
            amb_col = np.array([0.03, 0.035, 0.045], dtype=np.float32)
            edge_luma_cap = 0.18
        amb_col = np.clip(amb_col, 0.036, 0.095)

        # Build highlight-suppressed base for outward diffusion (bright edge lights NEVER cast radial beams!)
        lum_cur = np.maximum(valid_lum, 1e-5)
        scale_cap = np.minimum(1.0, edge_luma_cap / lum_cur).astype(np.float32)[..., None]
        rgb_damped = rgb * scale_cap

        # Re-fill out_src from nearest valid highlight-suppressed border pixel + heavy 2D isotropic smoothing
        idx_out = ndimage.distance_transform_edt(out_src, return_distances=False, return_indices=True)
        ext_seed = np.where(out_src[..., None], rgb_damped[idx_out[0], idx_out[1]], rgb_damped).astype(np.float32)

        sig_near = (16.0 / c0_per_tx_y, 16.0 / c0_per_tx_x, 0.0)
        sig_mid = (42.0 / c0_per_tx_y, 42.0 / c0_per_tx_x, 0.0)
        sig_far = (96.0 / c0_per_tx_y, 96.0 / c0_per_tx_x, 0.0)
        blur_near = ndimage.gaussian_filter(ext_seed, sigma=sig_near)
        blur_mid = ndimage.gaussian_filter(ext_seed, sigma=sig_mid)
        blur_far = ndimage.gaussian_filter(ext_seed, sigma=sig_far)

        t1 = smoothstep(0.0, 18.0, dist_c0).astype(np.float32)[..., None]
        t2 = smoothstep(10.0, 68.0, dist_c0).astype(np.float32)[..., None]
        t3 = smoothstep(35.0, 155.0, dist_c0).astype(np.float32)[..., None]
        vig = (1.0 - 0.86 * smoothstep(2.0, 125.0, dist_c0)).astype(np.float32)[..., None]

        stage1 = blur_near * (1.0 - t1) + blur_mid * t1
        stage2 = stage1 * (1.0 - t2) + blur_far * t2
        # Subtle organic atmospheric mist variation so the dark vignette feels velvety, never flat or banded
        yy, xx = np.mgrid[0:h_out, 0:w_out].astype(np.float32)
        mist_tex = (
            0.50 * np.sin(xx * (2.0 * math.pi / max(w_out * 0.23, 1.0)) + yy * (2.0 * math.pi / max(h_out * 0.31, 1.0)))
            + 0.35 * np.cos(xx * (2.0 * math.pi / max(w_out * 0.13, 1.0)) - yy * (2.0 * math.pi / max(h_out * 0.19, 1.0)))
            + 0.15 * np.sin((xx + yy) * (2.0 * math.pi / max(w_out * 0.08, 1.0)))
        )
        amb_field = np.clip(amb_col[None, None, :] * (1.0 + 0.14 * mist_tex[..., None]), 0.030, 0.12)
        ext = stage2 * vig * (1.0 - 0.78 * t3) + amb_field * (0.78 * t3 + 0.22 * (1.0 - vig))

        # Soft 18px inner border feather so the painted edge melts invisibly into the twilight vignette
        in_feather = smoothstep(0.0, 18.0, in_dist).astype(np.float32)[..., None]
        inside_soft = ext * (1.0 - in_feather) + rgb * in_feather
        rgb = np.where(out_src[..., None], ext, inside_soft).astype(np.float32)
    else:
        dist_c0 = np.zeros((h_out, w_out), dtype=np.float32)

    rgb_pre_knee = rgb.copy() if return_pre_knee else None

    # Apply hue-preserving highlight soft-knee (Reinhard shoulder above L > knee) so surround hotspots never outshine board!
    rgb = apply_highlight_soft_knee(rgb, knee=highlight_knee, ceiling=highlight_ceiling)

    # Frame-band inward-bleed fill: replace every pixel inside +-FRAME_HX, +-FRAME_HY with nearest exterior pixel!
    if inside_frame.any():
        idx = ndimage.distance_transform_edt(inside_frame, return_distances=False, return_indices=True)
        rgb = np.where(inside_frame[..., None], rgb[idx[0], idx[1]], rgb).astype(np.float32)
        if rgb_pre_knee is not None:
            rgb_pre_knee = np.where(inside_frame[..., None], rgb_pre_knee[idx[0], idx[1]], rgb_pre_knee).astype(np.float32)

    rgba = np.dstack([rgb, alpha]).astype(np.float32)
    if return_pre_knee:
        return rgba, dist_c0, inside_frame, np.dstack([rgb_pre_knee, alpha]).astype(np.float32)
    return rgba, dist_c0, inside_frame


def build_anim_and_lights(
    plate_b_rgba: np.ndarray,
    dist_c0_b: np.ndarray,
    cls: dict,
    max_lights: int = 5,
    slug: str = "",
) -> tuple[np.ndarray, list[dict], list[dict], str, np.ndarray | None, dict | None]:
    """Extract linear T_<Name>_ConceptAnim (R=lantern, G=foliage-only wind, B=mist, A=particles),
    synced lights/lanterns, mistColor, and optional linear T_<Name>_ConceptWater + flow spec."""
    from scipy import ndimage

    prof = get_anim_profile(slug)
    wind_mode = prof.get("windMode", "none")
    water_mode = prof.get("waterMode", "none")

    h, w = plate_b_rgba.shape[:2]
    rgb = plate_b_rgba[..., :3]
    r_ch, g_ch, b_ch = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    lum = (rgb @ LUMA_W).astype(np.float32)
    sat = (rgb.max(-1) - rgb.min(-1)).astype(np.float32)

    x0, y0, x1, y1 = RECT_B
    xs = x0 + (np.arange(w, dtype=np.float64) + 0.5) * (x1 - x0) / w
    ys = y0 + (np.arange(h, dtype=np.float64) + 0.5) * (y1 - y0) / h
    FX, FY = np.meshgrid(xs, ys)
    cam = PinholeCam(cls["dConceptUU"])
    Pg = cam.ray_z(FX, FY, GROUND_Z)
    Xg, Yg = Pg[..., 0], Pg[..., 1]
    fhx, fhy = cls["frameHX"], cls["frameHY"]
    scale = cls["mapHX"] / 445.6666667
    dist_frame = np.hypot(np.maximum(0.0, np.abs(Xg) - fhx), np.maximum(0.0, np.abs(Yg) - fhy))
    valid_src = dist_c0_b <= 2.0

    # --- R channel: STRICT localized emissive lanterns/flames/windows (NEVER broad sunlit masonry!) ---
    local_bg = ndimage.gaussian_filter(lum, sigma=24.0).astype(np.float32)
    local_diff = lum - local_bg
    local_ratio = lum / np.maximum(local_bg, 0.08)
    emissive_contrast = (
        smoothstep(0.11, 0.24, local_diff) * smoothstep(1.38, 1.85, local_ratio)
    ).astype(np.float32)

    warm_core = (
        smoothstep(0.58, 0.88, lum)
        * smoothstep(0.12, 0.30, r_ch - b_ch)
        * smoothstep(0.66, 0.90, r_ch)
        * emissive_contrast
    ).astype(np.float32)
    cool_core = (
        smoothstep(0.76, 0.95, lum)
        * smoothstep(0.18, 0.38, sat)
        * emissive_contrast
    ).astype(np.float32)
    core = np.maximum(warm_core, cool_core) * smoothstep(16.0, 36.0, dist_frame).astype(np.float32) * valid_src.astype(np.float32)

    # Detect up to `max_lights` distinct compact luminous emitters strictly inside C0 frame & outside 3D frame
    in_c0_safe = (FX >= 40.0) & (FX <= 1880.0) & (FY >= 30.0) & (FY <= 1050.0) & (dist_frame >= 26.0) & valid_src
    bright_bin = (core > 0.28) & in_c0_safe
    closed = ndimage.binary_closing(bright_bin, structure=np.ones((7, 7)))
    lbl, n_lbl = ndimage.label(closed)

    candidates = []
    tx_per_c0_x = w / (x1 - x0)
    tx_per_c0_y = h / (y1 - y0)
    for k in range(1, n_lbl + 1):
        m = (lbl == k) & bright_bin
        area = int(m.sum())
        # Reject dust specks (<10 px) AND broad sunlit stone roofs/bridges/walls (>1800 px)!
        if area < 10 or area > 1800:
            continue
        wgt = (core[m] ** 2).astype(np.float64)
        energy = float(wgt.sum())
        if energy < 2.2:
            continue
        cx = float((FX[m] * wgt).sum() / energy)
        cy = float((FY[m] * wgt).sum() / energy)
        r_c0 = math.sqrt(area / (math.pi * tx_per_c0_x * tx_per_c0_y))
        mean_rgb = rgb[m].mean(axis=0)
        candidates.append({"energy": energy, "area": area, "cx": cx, "cy": cy, "r_c0": r_c0, "rgb": mean_rgb})

    candidates.sort(key=lambda c: c["energy"], reverse=True)
    picked: list[dict] = []
    top_energy = candidates[0]["energy"] if candidates else 0.0
    for cand in candidates:
        if len(picked) >= 2 and cand["energy"] < 0.14 * top_energy:
            continue
        if any(math.hypot(cand["cx"] - p["cx"], cand["cy"] - p["cy"]) < 175.0 for p in picked):
            continue
        picked.append(cand)
        if len(picked) >= max_lights:
            break

    # Build conceptPaste.lights and anim.lanterns entries
    lights_out: list[dict] = []
    lanterns_out: list[dict] = []
    picked_halo_gate = np.zeros((h, w), dtype=np.float32)
    z_relief_grid = relief_height_uu(cls, Xg, Yg)

    for idx, p in enumerate(picked):
        lid = f"lantern-{idx + 1}"
        # Tight realistic lamp halo (never washes across neighboring stone facades!)
        rad_px = float(np.clip(p["r_c0"] * 2.6 + 48.0, 54.0, 145.0))
        d_px = np.hypot(FX - p["cx"], FY - p["cy"])
        picked_halo_gate = np.maximum(picked_halo_gate, (1.0 - smoothstep(rad_px * 0.45, rad_px, d_px)).astype(np.float32))

        ix = int(np.clip(round((p["cx"] - x0) / (x1 - x0) * w - 0.5), 0, w - 1))
        iy = int(np.clip(round((p["cy"] - y0) / (y1 - y0) * h - 0.5), 0, h - 1))
        z_surf = float(z_relief_grid[iy, ix])
        z_light = float(np.clip(z_surf + 92.0, 96.0, 210.0))
        wp = cam.ray_z(np.array(p["cx"]), np.array(p["cy"]), z_light)
        wx, wy, wz = float(wp[0]), float(wp[1]), float(wp[2])
        min_clear = 105.0
        if abs(wx) < fhx + min_clear and abs(wy) < fhy + min_clear:
            if (fhx + min_clear - abs(wx)) < (fhy + min_clear - abs(wy)):
                wx = math.copysign(fhx + min_clear + 4.0, wx if wx != 0 else 1.0)
            else:
                wy = math.copysign(fhy + min_clear + 4.0, wy if wy != 0 else -1.0)
        wx = float(np.clip(wx, -1600.0, 1600.0))
        wy = float(np.clip(wy, -1400.0, 1400.0))

        col = p["rgb"] / max(float(p["rgb"].max()), 1e-4)
        if col[0] >= col[2] + 0.08:
            col = np.clip(col * np.array([1.0, 0.88, 0.62]), 0.15, 1.0)
        else:
            col = np.clip(col * np.array([0.82, 0.94, 1.0]), 0.20, 1.0)
        col = col / max(float(col.max()), 1e-4)
        hex_col = "#{:02X}{:02X}{:02X}".format(*(int(round(float(v) * 255)) for v in col))

        near_fx = float(np.clip(wx, -fhx, fhx))
        near_fy = float(np.clip(wy, -fhy, fhy))
        d_edge_m = math.sqrt((wx - near_fx) ** 2 + (wy - near_fy) ** 2 + max(0.0, wz - 25.0) ** 2) / 100.0
        cd_raw = float(np.clip(32.0 + 7.0 * math.log1p(p["energy"] / 14.0), 26.0, 52.0))
        cd_safe_cap = float(np.clip(11.5 * (d_edge_m ** 2), 20.0, 52.0))
        cd = round(min(cd_raw, cd_safe_cap), 1)
        radius_uu = round(float(np.clip(210.0 + 12.0 * math.log1p(p["energy"] / 16.0), 210.0, 260.0)), 1)
        amp = round(float(0.09 + 0.015 * (idx % 3)), 3)
        hz = round(float(3.7 + 0.57 * idx), 2)

        lights_out.append(
            {
                "id": lid,
                "loc": [round(wx, 1), round(wy, 1), round(wz, 1)],
                "colorSrgb": hex_col,
                "intensityCd": cd,
                "radius": radius_uu,
                "flicker": {"amp": amp, "hz": hz},
            }
        )
        lanterns_out.append(
            {
                "id": lid,
                "c0Px": [round(p["cx"], 1), round(p["cy"], 1)],
                "radiusPx": round(rad_px, 1),
                "light": lid,
            }
        )

    halo = np.clip(
        core + 0.65 * ndimage.gaussian_filter(core, sigma=8.0) + 0.30 * ndimage.gaussian_filter(core, sigma=18.0),
        0.0,
        1.0,
    )
    anim_r = (halo * picked_halo_gate * smoothstep(14.0, 32.0, dist_frame)).astype(np.float32)

    def _disk_struct(radius_px: int) -> np.ndarray:
        r = max(1, int(radius_px))
        yy, xx = np.ogrid[-r : r + 1, -r : r + 1]
        return (xx * xx + yy * yy) <= (r * r)

    def _geom_keep_mask(rects: list | None, ellipses: list | None, feather_px: float = 4.0) -> np.ndarray:
        keep = np.ones((h, w), dtype=np.float32)
        for rect in rects or ():
            rx0, ry0, rx1, ry1 = (float(v) for v in rect)
            dx = np.maximum(np.maximum(rx0 - FX, FX - rx1), 0.0)
            dy = np.maximum(np.maximum(ry0 - FY, FY - ry1), 0.0)
            dist = np.hypot(dx, dy)
            keep *= smoothstep(0.0, feather_px, dist).astype(np.float32)
        for ell in ellipses or ():
            cx, cy, rx, ry = (float(v) for v in ell)
            nrm = np.hypot((FX - cx) / max(rx, 1.0), (FY - cy) / max(ry, 1.0))
            keep *= smoothstep(1.0, 1.0 + feather_px / max(min(rx, ry), 1.0), nrm).astype(np.float32)
        return keep

    # --- G channel: STRICT foliage-only wind sway (EXACT ZERO on all buildings/walls/stone/indoor maps!) ---
    if wind_mode == "foliage":
        green_dom = (
            smoothstep(0.025, 0.095, g_ch - r_ch)
            * smoothstep(0.015, 0.075, g_ch - b_ch)
            * smoothstep(0.06, 0.16, sat)
            * smoothstep(0.04, 0.12, lum)
            * (1.0 - smoothstep(0.55, 0.78, lum))
        ).astype(np.float32)
        foliage = np.zeros((h, w), dtype=np.float32) if prof.get("blossomOnly") else green_dom
        if prof.get("blossom"):
            if prof.get("blossomTight"):
                # True pink/rose/magenta sakura blossoms ONLY (green strictly lowest channel; rejects gray roofs, stone, warm brown)
                blossom = (
                    smoothstep(0.06, 0.13, r_ch - g_ch)
                    * smoothstep(0.02, 0.065, b_ch - g_ch)
                    * smoothstep(-0.04, 0.02, r_ch - b_ch)
                    * smoothstep(0.09, 0.18, sat)
                    * smoothstep(0.14, 0.26, lum)
                    * (1.0 - smoothstep(0.68, 0.84, lum))
                ).astype(np.float32)
            else:
                # Cherry blossoms / autumn maple crowns (pink/magenta-red crowns away from warm brick)
                blossom = (
                    smoothstep(0.08, 0.22, r_ch - g_ch)
                    * smoothstep(0.03, 0.16, b_ch - g_ch * 0.75)
                    * smoothstep(0.18, 0.35, sat)
                    * smoothstep(0.28, 0.55, lum)
                    * (1.0 - smoothstep(0.76, 0.90, lum))
                ).astype(np.float32)
            foliage = np.maximum(foliage, blossom)
        # Morphological clean + soft feather, strictly outside frame and away from lantern cores
        fol_bin = ndimage.binary_opening(foliage > 0.25, structure=np.ones((5, 5)))
        wind_erode = int(prof.get("windErodePx", 0))
        wind_blur = float(prof.get("windBlurSigma", 4.0))
        if wind_erode > 0:
            fol_bin = ndimage.binary_erosion(fol_bin, structure=_disk_struct(wind_erode))
        fol_clean = foliage * ndimage.gaussian_filter(fol_bin.astype(np.float32), sigma=wind_blur)
        anim_g = (
            fol_clean
            * smoothstep(55.0 * scale, 115.0 * scale, dist_frame).astype(np.float32)
            * (1.0 - 0.95 * np.clip(halo * 2.0, 0.0, 1.0))
            * valid_src.astype(np.float32)
        ).astype(np.float32)
        anim_g = np.clip(ndimage.gaussian_filter(anim_g, sigma=wind_blur), 0.0, 1.0).astype(np.float32)
        if prof.get("blossomTight"):
            # Re-gate after blur so sakura wind never bleeds onto adjacent gray roof tiles or stonework
            anim_g *= smoothstep(0.04, 0.10, r_ch - g_ch).astype(np.float32) * smoothstep(0.005, 0.035, b_ch - g_ch).astype(np.float32)
        if prof.get("windYMaxPx") is not None:
            wy_max = float(prof["windYMaxPx"])
            anim_g *= (1.0 - smoothstep(wy_max - 6.0, wy_max, FY)).astype(np.float32)
        if prof.get("windExcludeRects"):
            anim_g *= _geom_keep_mask(prof.get("windExcludeRects"), None, feather_px=4.0)
    else:
        # Architectural / stone / brick / indoor / metal maps: ZERO UV wind distortion!
        anim_g = np.zeros((h, w), dtype=np.float32)

    # --- B channel: subtle low-luminance peripheral atmospheric mist ---
    dark_mask = (1.0 - smoothstep(0.14, 0.44, lum)).astype(np.float32)
    periph = smoothstep(75.0 * scale, 240.0 * scale, dist_frame).astype(np.float32)
    anim_b = ndimage.gaussian_filter(dark_mask * periph, sigma=14.0).astype(np.float32)
    anim_b = np.clip(anim_b * 0.85, 0.0, 1.0) * smoothstep(45.0 * scale, 95.0 * scale, dist_frame).astype(np.float32)

    # --- A channel: soft outer particle field mask (offline reference) ---
    anim_a = ndimage.gaussian_filter(
        smoothstep(95.0 * scale, 220.0 * scale, dist_frame).astype(np.float32) * (1.0 - np.clip(halo, 0.0, 1.0)),
        sigma=12.0,
    ).astype(np.float32)

    # Derive thematic dark atmospheric mist color from low-luma outer surround
    outer_sel = (dist_frame > 100.0 * scale) & valid_src & (lum < float(np.percentile(lum[valid_src], 35)))
    if outer_sel.sum() > 200:
        mc = np.median(rgb[outer_sel], axis=0)
        mc_lum = float(mc @ LUMA_W)
        target_mc_lum = float(np.clip(mc_lum * 1.15, 0.13, 0.27))
        mc = np.clip(mc * (target_mc_lum / max(mc_lum, 0.03)), 0.05, 0.40)
    else:
        mc = np.array([0.16, 0.22, 0.34], dtype=np.float32)
    mist_hex = "#{:02X}{:02X}{:02X}".format(*(int(round(float(v) * 255)) for v in mc))

    # --- Optional Water Flow Mask (T_<Name>_ConceptWater.png: R=region0, G=region1, B=0) ---
    water_rgba: np.ndarray | None = None
    flow_spec: dict | None = None
    if water_mode != "none":
        w_bdiff_lo = float(prof.get("waterBlueDiffMin", -0.015))
        w_bdiff_hi = float(prof.get("waterBlueDiffHigh", 0.065))
        w_lum_lo = float(prof.get("waterLumMin", 0.03))
        w_lum_lo_hi = float(prof.get("waterLumMinHigh", w_lum_lo + 0.07))
        w_lum_hi = float(prof.get("waterLumMax", 0.46))
        w_lum_hi_hi = float(prof.get("waterLumMaxHigh", 0.72))

        # Water color detector: cool/blue/teal/slate water surfaces (strictly rejects warm brick/stone/gold!)
        cool_water = (
            smoothstep(w_bdiff_lo, w_bdiff_hi, b_ch - r_ch)
            * (1.0 - smoothstep(0.08, 0.22, r_ch - g_ch))
            * smoothstep(w_lum_lo, w_lum_lo_hi, lum)
            * (1.0 - smoothstep(w_lum_hi, w_lum_hi_hi, lum))
            * smoothstep(14.0, 32.0, dist_frame).astype(np.float32)
            * (1.0 - np.clip(halo * 1.8, 0.0, 1.0))
            * valid_src.astype(np.float32)
        ).astype(np.float32)
        if prof.get("waterRMax") is not None:
            r_lo = float(prof["waterRMax"])
            r_hi = float(prof.get("waterRMaxHigh", r_lo + 0.04))
            cool_water *= (1.0 - smoothstep(r_lo, r_hi, r_ch)).astype(np.float32)
        if prof.get("waterBluePurityMin") is not None:
            bp_lo = float(prof["waterBluePurityMin"])
            bp_hi = float(prof.get("waterBluePurityHigh", bp_lo + 0.14))
            b_purity = (b_ch - r_ch) / np.maximum(b_ch, 0.05)
            cool_water *= smoothstep(bp_lo, bp_hi, b_purity).astype(np.float32)
        if prof.get("waterBlueOverGreenMin") is not None:
            bg_lo = float(prof["waterBlueOverGreenMin"])
            bg_hi = float(prof.get("waterBlueOverGreenHigh", bg_lo + 0.12))
            bg_purity = (b_ch - g_ch) / np.maximum(b_ch, 0.05)
            cool_water *= smoothstep(bg_lo, bg_hi, bg_purity).astype(np.float32)

        w_bin = ndimage.binary_opening(cool_water > 0.22, structure=np.ones((5, 5)))
        w_close = int(prof.get("waterClosePx", 0))
        w_erode = int(prof.get("waterErodePx", 0))
        w_blur = float(prof.get("waterBlurSigma", 4.0))
        if w_close > 0:
            w_bin = ndimage.binary_closing(w_bin, structure=_disk_struct(w_close))
        if w_erode > 0:
            w_bin = ndimage.binary_erosion(w_bin, structure=_disk_struct(w_erode))
        # When w_close filled tiny specular/foam flecks inside the water body, use smoothed binary core
        w_src = np.maximum(cool_water, 0.85 * w_bin.astype(np.float32)) if w_close > 0 else cool_water
        w_clean = np.clip(ndimage.gaussian_filter(w_src * w_bin.astype(np.float32), sigma=w_blur), 0.0, 1.0)
        if w_erode > 0 and w_close == 0:
            # Post-blur shoreline color guardrail: never smear flow onto bright icebergs, snowbanks, or roofs
            w_clean *= (1.0 - smoothstep(w_lum_hi, w_lum_hi_hi, lum)).astype(np.float32)
            if prof.get("waterRMax") is not None:
                r_lo = float(prof["waterRMax"])
                r_hi = float(prof.get("waterRMaxHigh", r_lo + 0.04))
                w_clean *= (1.0 - smoothstep(r_lo, r_hi, r_ch)).astype(np.float32)
        elif w_erode > 0 and w_close > 0:
            # Keep hard shoreline guard on outer perimeter (allow tiny interior water glints to flow cleanly)
            w_clean *= (1.0 - smoothstep(max(w_lum_hi, 0.50), max(w_lum_hi_hi, 0.56), lum)).astype(np.float32)
            if prof.get("waterRMax") is not None:
                r_lo = float(prof["waterRMax"])
                r_hi = float(prof.get("waterRMaxHigh", r_lo + 0.04))
                w_clean *= (1.0 - smoothstep(r_lo, r_hi, r_ch)).astype(np.float32)

        geom_keep = _geom_keep_mask(prof.get("waterExcludeRects"), prof.get("waterExcludeEllipses"), feather_px=4.0)
        w_clean = (w_clean * geom_keep).astype(np.float32)

        vel = prof.get("waterVel", [5.5, 1.0])
        regions: list[dict] = []
        wr = np.zeros((h, w), dtype=np.float32)
        wg = np.zeros((h, w), dtype=np.float32)
        min_area_r = float(prof.get("waterMinArea", 0.004 if water_mode == "south-river" else 0.003))
        min_area_g = float(prof.get("waterMinArea", 0.003))

        if water_mode == "south-river":
            y_min = float(prof.get("waterYMinPx", 720.0))
            y_max = float(prof.get("waterYMaxPx", 1120.0))
            z0_w = (
                smoothstep(y_min - 2.0, y_min + 4.0, FY)
                * (1.0 - smoothstep(y_max - 4.0, y_max + 2.0, FY))
                * ((FX >= -100.0) & (FX <= 2020.0)).astype(np.float64)
            ).astype(np.float32)
            wr = (w_clean * z0_w).astype(np.float32)
            if float((wr > 0.2).mean()) >= min_area_r:
                regions.append({"id": "river-south", "rectPx": [-100, 720, 2120, 400], "velocityPx": [float(vel[0]), float(vel[1])], "ampPx": 1.05})
        elif water_mode == "canals":
            # Region 0: south canal / harbor / sea; Region 1: west+east flank canals / sea
            y_min0 = float(prof.get("waterYMinPx", 700.0))
            y_max0 = float(prof.get("waterYMaxPx", 1140.0))
            z0_w = (
                smoothstep(y_min0 - 2.0, y_min0 + 4.0, FY)
                * (1.0 - smoothstep(y_max0 - 4.0, y_max0 + 2.0, FY))
                * ((FX >= -180.0) & (FX <= 2100.0)).astype(np.float64)
            ).astype(np.float32)
            wr = (w_clean * z0_w).astype(np.float32)
            if not prof.get("waterFlanksDisabled", False):
                y_min1 = float(prof.get("waterFlanksYMinPx", 120.0))
                poly = prof.get("waterFlankPolyBounds")
                if poly:
                    wx0, wslope, wy0 = (float(v) for v in poly["westMaxX"])
                    ex0, eslope, ey0 = (float(v) for v in poly["eastMinX"])
                    max_y1 = float(poly.get("maxY", 880.0))
                    west_x = wx0 + wslope * (FY - wy0)
                    east_x = ex0 + eslope * (FY - ey0)
                    flank_x = np.maximum(
                        1.0 - smoothstep(-4.0, 2.0, FX - west_x),
                        smoothstep(-2.0, 4.0, FX - east_x),
                    )
                    z1_w = (
                        smoothstep(y_min1 - 2.0, y_min1 + 4.0, FY)
                        * (1.0 - smoothstep(max_y1 - 6.0, max_y1, FY))
                        * flank_x
                    ).astype(np.float32)
                else:
                    z1_w = ((FY >= y_min1) & (FY <= 880.0) & ((FX <= 560.0) | (FX >= 1360.0))).astype(np.float32)
                wg = (w_clean * z1_w).astype(np.float32)
            if float((wr > 0.2).mean()) >= min_area_r:
                regions.append({"id": "water-south", "rectPx": [-180, 700, 2280, 440], "velocityPx": [float(vel[0]), float(vel[1])], "ampPx": 1.1})
            if float((wg > 0.2).mean()) >= min_area_g:
                regions.append({"id": "water-flanks", "rectPx": [-180, 120, 2280, 760], "velocityPx": [round(float(vel[0]) * 0.45, 2), round(float(vel[1]) * 1.6 + 1.5, 2)], "ampPx": 0.95})
        elif water_mode == "cascade":
            zone0 = (FY >= 40.0) & (FY <= 1080.0) & (FX >= -80.0) & (FX <= 2000.0)
            wr = (w_clean * zone0.astype(np.float32)).astype(np.float32)
            if float((wr > 0.2).mean()) >= 0.003:
                regions.append({"id": "garden-cascade", "rectPx": [-80, 40, 2080, 1040], "velocityPx": [float(vel[0]), float(vel[1])], "ampPx": 1.15})
        elif water_mode == "brook":
            zone0 = (FY >= 480.0) & (FY <= 1100.0) & (FX >= -80.0) & (FX <= 2000.0)
            wr = (w_clean * zone0.astype(np.float32)).astype(np.float32)
            if float((wr > 0.2).mean()) >= 0.002:
                regions.append({"id": "forest-brook", "rectPx": [-80, 480, 2080, 620], "velocityPx": [float(vel[0]), float(vel[1])], "ampPx": 1.0})

        if regions:
            # Ensure water pixels never also wobble with foliage wind
            anim_g *= (1.0 - np.clip(np.maximum(wr, wg) * 1.5, 0.0, 1.0))
            wb = np.zeros((h, w), dtype=np.float32)
            wa = np.ones((h, w), dtype=np.float32)
            water_rgba = np.dstack([wr, wg, wb, wa]).astype(np.float32)
            flow_spec = {"regions": regions}

    anim_rgba = np.dstack([anim_r, anim_g, anim_b, anim_a]).astype(np.float32)
    return anim_rgba, lights_out, lanterns_out, mist_hex, water_rgba, flow_spec


def calibrate_gain_linear(
    plate_a_rgba: np.ndarray,
    cls: dict,
    target_surround_y: float = 62.5,
    expected_map_y: float = 102.0,
    max_quad_y: float = 70.5,
) -> dict:
    """Auto-calibrate M_ConceptPaste grade.gainLinear for Marmoreal sur/map ~ 0.56-0.70 at K1 AND <= 0.76 at K2x1.6!"""
    h, w = plate_a_rgba.shape[:2]
    cam = PinholeCam(cls["dConceptUU"])
    sub = plate_a_rgba[::4, ::4, :3]
    sh, sw = sub.shape[:2]
    xs = (np.arange(sw, dtype=np.float64) + 0.5) * C0_W / sw
    ys = (np.arange(sh, dtype=np.float64) + 0.5) * C0_H / sh
    FX, FY = np.meshgrid(xs, ys)
    Pg = cam.ray_z(FX, FY, GROUND_Z)
    Xg, Yg = Pg[..., 0], Pg[..., 1]

    k1_cam = PinholeCam(cls["dK1UU"])
    k1_px, _ = k1_cam.project(Pg.reshape(-1, 3))
    k1_px = k1_px.reshape(sh, sw, 2)
    in_k1 = (k1_px[..., 0] >= 0) & (k1_px[..., 0] <= C0_W) & (k1_px[..., 1] >= 0) & (k1_px[..., 1] <= C0_H)
    out_frame = (np.abs(Xg) > cls["frameHX"] + 8.0) | (np.abs(Yg) > cls["frameHY"] + 8.0)
    roi = in_k1 & out_frame

    # K2x1.6 quadrant ROIs (NW, NE, SW, SE surround zones visible when zoomed into a corner!)
    quad_rois = [
        roi & (Xg <= 120.0) & (Yg <= 60.0),   # NW (standard K2x1.6 bench focus corner!)
        roi & (Xg >= -120.0) & (Yg <= 60.0),  # NE
        roi & (Xg <= 120.0) & (Yg >= -60.0),  # SW
        roi & (Xg >= -120.0) & (Yg >= -60.0), # SE
    ]
    quad_lins = [srgb_to_linear(sub[qr]) for qr in quad_rois if qr.sum() > 200]

    srgb_roi = sub[roi]
    lin_roi = srgb_to_linear(srgb_roi)
    raw_y = float((srgb_roi @ LUMA_W).mean() * 255.0)
    raw_med_y = float(np.median(srgb_roi @ LUMA_W) * 255.0)

    def predict_y(gain: float) -> tuple[float, float, float]:
        disp_lin = np.clip(lin_roi * gain, 0.0, 0.98)
        disp_srgb = linear_to_srgb(disp_lin)
        y_vals = (disp_srgb @ LUMA_W) * 255.0
        clip_pct = float((lin_roi.max(-1) * gain >= 0.96).mean() * 100.0)
        qmax = 0.0
        for ql in quad_lins:
            qy = float((linear_to_srgb(np.clip(ql * gain, 0.0, 0.98)) @ LUMA_W).mean() * 255.0)
            if qy > qmax:
                qmax = qy
        return float(y_vals.mean()), clip_pct, qmax

    lo, hi = 0.105, 3.60
    for _ in range(28):
        mid = 0.5 * (lo + hi)
        ym, _, _ = predict_y(mid)
        if ym < target_surround_y:
            lo = mid
        else:
            hi = mid
    gain = 0.5 * (lo + hi)

    # K2x1.6 quadrant glare guardrail: keep hottest zoom corner <= max_quad_y (floor K1 mean >= 49.0)
    pred_y, clip_pct, qmax_y = predict_y(gain)
    if qmax_y > max_quad_y:
        for g_try in np.linspace(gain, 0.11, 45):
            yp, cp, qp = predict_y(float(g_try))
            if qp <= max_quad_y or yp <= 49.0:
                gain, pred_y, clip_pct, qmax_y = float(g_try), yp, cp, qp
                break

    # Highlight clipping guardrail
    if clip_pct > 3.5 and gain > 1.0:
        for g_try in np.linspace(gain, 1.0, 25):
            yp, cp, qp = predict_y(float(g_try))
            if cp <= 3.5 or yp <= expected_map_y * 0.50:
                gain, pred_y, clip_pct, qmax_y = float(g_try), yp, cp, qp
                break

    gain = round(float(np.clip(gain, 0.105, 3.40)), 3)
    pred_y, clip_pct, qmax_y = predict_y(gain)
    return {
        "gainLinear": gain,
        "rawK1SurroundMeanY": round(raw_y, 2),
        "rawK1SurroundMedianY": round(raw_med_y, 2),
        "predictedK1SurroundY": round(pred_y, 2),
        "predictedMaxQuadY": round(qmax_y, 2),
        "targetSurroundY": round(target_surround_y, 2),
        "expectedMapY": round(expected_map_y, 2),
        "predictedSurOverMap": round(pred_y / max(expected_map_y, 1.0), 3),
        "highlightClipPct": round(clip_pct, 3),
    }


def _save_png_rgba(path: Path, arr_f32: np.ndarray) -> str:
    from PIL import Image

    path.parent.mkdir(parents=True, exist_ok=True)
    u8 = np.clip(np.round(arr_f32 * 255.0), 0, 255).astype(np.uint8)
    Image.fromarray(u8, "RGBA").save(path, format="PNG", compress_level=6)
    return sha256_file(path)


def _save_corner_preview(
    img_u8: np.ndarray,
    inner_res: dict,
    outer_res: dict,
    slug: str,
    out_path: Path,
) -> None:
    from PIL import Image, ImageDraw

    im = Image.fromarray(img_u8, "RGB")
    dr = ImageDraw.Draw(im)
    ic = inner_res["corners"]
    oc = outer_res["outerCorners"]

    # Outer painted frame quad in cyan + yellow corner dots
    for i in range(4):
        p0, p1 = tuple(oc[i]), tuple(oc[(i + 1) % 4])
        dr.line([p0, p1], fill=(0, 235, 255), width=3)
    for pt in oc:
        x, y = float(pt[0]), float(pt[1])
        dr.ellipse([x - 6, y - 6, x + 6, y + 6], fill=(255, 230, 0), outline=(0, 0, 0), width=2)

    # Inner grey quad in bright green + red corner dots
    for i in range(4):
        p0, p1 = tuple(ic[i]), tuple(ic[(i + 1) % 4])
        dr.line([p0, p1], fill=(40, 255, 80), width=3)
    for label, pt in zip(("TL", "TR", "BR", "BL"), ic):
        x, y = float(pt[0]), float(pt[1])
        dr.ellipse([x - 7, y - 7, x + 7, y + 7], fill=(255, 45, 45), outline=(255, 255, 255), width=2)
        dr.text((x + 10, y - 10), f"{label}({x:.0f},{y:.0f})", fill=(255, 255, 180))

    # Top diagnostic banner
    dr.rectangle([0, 0, im.width, 32], fill=(10, 14, 22))
    ou = outer_res["usedOuterUU"]
    status = "OK" if inner_res["ok"] else "WARN"
    dr.text(
        (10, 8),
        f"{slug} [{status}] res={inner_res['edgeResidualsPx']['max']:.2f}px taper={inner_res['taperRatio']:.3f} "
        f"outerUU=(N:{ou['north']:.0f} S:{ou['south']:.0f} W:{ou['west']:.0f} E:{ou['east']:.0f}) "
        f"K1cov={outer_res['k1SourceCoverage'] * 100:.1f}%",
        fill=(120, 255, 140) if inner_res["ok"] else (255, 90, 90),
    )
    im.thumbnail((1280, 720), Image.LANCZOS)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    im.save(out_path, format="JPEG", quality=88)


def _save_plate_previews(
    plate_a: np.ndarray,
    plate_b: np.ndarray,
    anim: np.ndarray,
    cls: dict,
    gain_info: dict,
    lights: list[dict],
    slug: str,
    out_dir: Path,
    playfield_path: Path | None = None,
) -> dict[str, str]:
    """Save compact tracked preview JPGs: PlateA, PlateB, Anim 4-channel quad, and K1 simulation."""
    from PIL import Image, ImageDraw

    out_dir.mkdir(parents=True, exist_ok=True)
    paths: dict[str, str] = {}

    # 1. PlateA preview (alpha checkerboard inside cut)
    pa_s = plate_a[::4, ::4]  # 1024x512
    chk = (((np.indices(pa_s.shape[:2]).sum(axis=0) // 12) % 2) * 0.15 + 0.12).astype(np.float32)[..., None]
    pa_vis = pa_s[..., :3] * pa_s[..., 3:4] + chk * (1.0 - pa_s[..., 3:4])
    im_a = Image.fromarray(np.clip(np.round(pa_vis * 255), 0, 255).astype(np.uint8), "RGB")
    dr_a = ImageDraw.Draw(im_a)
    dr_a.rectangle([0, 0, im_a.width, 24], fill=(10, 14, 22))
    dr_a.text((8, 5), f"{slug} PlateA (4096x2048 -> 1024x512) C0 [0..1920, 0..1080]", fill=(235, 240, 250))
    p_a = out_dir / f"sheet_{slug}_plateA.jpg"
    im_a.save(p_a, format="JPEG", quality=88)
    paths["plateA"] = rel_repo(p_a)

    # 2. PlateB preview with C0 [0..1920, 0..1080] rectangle drawn in yellow
    pb_s = plate_b[::2, ::2]  # 1024x512
    chk_b = (((np.indices(pb_s.shape[:2]).sum(axis=0) // 12) % 2) * 0.15 + 0.12).astype(np.float32)[..., None]
    pb_vis = pb_s[..., :3] * pb_s[..., 3:4] + chk_b * (1.0 - pb_s[..., 3:4])
    im_b = Image.fromarray(np.clip(np.round(pb_vis * 255), 0, 255).astype(np.uint8), "RGB")
    dr_b = ImageDraw.Draw(im_b)
    rx0 = (0.0 - RECT_B[0]) / (RECT_B[2] - RECT_B[0]) * im_b.width
    ry0 = (0.0 - RECT_B[1]) / (RECT_B[3] - RECT_B[1]) * im_b.height
    rx1 = (1920.0 - RECT_B[0]) / (RECT_B[2] - RECT_B[0]) * im_b.width
    ry1 = (1080.0 - RECT_B[1]) / (RECT_B[3] - RECT_B[1]) * im_b.height
    dr_b.rectangle([rx0, ry0, rx1, ry1], outline=(255, 225, 60), width=2)
    dr_b.rectangle([0, 0, im_b.width, 24], fill=(10, 14, 22))
    dr_b.text((8, 5), f"{slug} PlateB (2048x1024 -> 1024x512) RectB [-384..2304] yellow=C0", fill=(235, 240, 250))
    p_b = out_dir / f"sheet_{slug}_plateB.jpg"
    im_b.save(p_b, format="JPEG", quality=88)
    paths["plateB"] = rel_repo(p_b)

    # 3. Anim 2x2 channel panel (R=lantern, G=wind, B=mist, A=particles)
    an_s = anim[::4, ::4]  # 512x256
    ch_specs = [
        ("R: Lantern Flicker", an_s[..., 0], np.array([1.0, 0.58, 0.15], dtype=np.float32)),
        ("G: Flank Wind Sway", an_s[..., 1], np.array([0.25, 0.95, 0.45], dtype=np.float32)),
        ("B: Peripheral Mist", an_s[..., 2], np.array([0.35, 0.65, 1.0], dtype=np.float32)),
        ("A: Particle Field", an_s[..., 3], np.array([0.85, 0.55, 1.0], dtype=np.float32)),
    ]
    im_an = Image.new("RGB", (1024, 512), (10, 12, 18))
    for i, (title, ch, tint) in enumerate(ch_specs):
        col = np.clip(ch[..., None] * tint[None, None, :], 0, 1)
        tile = Image.fromarray(np.round(col * 255).astype(np.uint8), "RGB")
        dt = ImageDraw.Draw(tile)
        dt.rectangle([0, 0, 512, 22], fill=(10, 14, 22))
        dt.text((6, 4), f"{title} (max={ch.max():.2f}, mean={ch.mean():.3f})", fill=(235, 240, 250))
        im_an.paste(tile, ((i % 2) * 512, (i // 2) * 256))
    p_an = out_dir / f"sheet_{slug}_anim.jpg"
    im_an.save(p_an, format="JPEG", quality=88)
    paths["anim"] = rel_repo(p_an)

    # 4. Simulated K1 preview (showing calibrated gainLinear surround + 3D frame mockup + optional playfield + lantern markers)
    kw, kh = 960, 540
    k1_cam = PinholeCam(cls["dK1UU"], w=kw, h=kh)
    c0_cam = PinholeCam(cls["dConceptUU"])
    xs_k = np.arange(kw, dtype=np.float64) + 0.5
    ys_k = np.arange(kh, dtype=np.float64) + 0.5
    KX, KY = np.meshgrid(xs_k, ys_k)
    Pg = k1_cam.ray_z(KX, KY, GROUND_Z)
    Xg, Yg = Pg[..., 0], Pg[..., 1]
    c0p, _ = c0_cam.project(Pg.reshape(-1, 3))
    c0p = c0p.reshape(kh, kw, 2)

    # Sample PlateA with gainLinear applied
    u_a = c0p[..., 0] / C0_W * plate_a.shape[1]
    v_a = c0p[..., 1] / C0_H * plate_a.shape[0]
    sur = bilinear_sample(plate_a[..., :3], u_a, v_a)
    sur_disp = linear_to_srgb(np.clip(srgb_to_linear(sur) * float(gain_info["gainLinear"]), 0.0, 0.98))

    # Draw real 3D frame-002 dark walnut + iron corners and playfield (or neutral placeholder)
    P0 = k1_cam.ray_z(KX, KY, 0.0)
    X0, Y0 = P0[..., 0], P0[..., 1]
    mhx, mhy = cls["mapHX"], cls["mapHY"]
    fhx, fhy = cls["frameHX"], cls["frameHY"]
    on_map = (np.abs(X0) <= mhx) & (np.abs(Y0) <= mhy)
    on_frame = (~on_map) & (np.abs(X0) <= fhx) & (np.abs(Y0) <= fhy)

    vis = sur_disp.copy()
    # Dark wood frame bar with bevel highlight
    wood = np.array([0.16, 0.11, 0.08], dtype=np.float32)
    vis[on_frame] = wood
    if playfield_path is not None and playfield_path.is_file():
        pf = np.asarray(Image.open(playfield_path).convert("RGB"), dtype=np.float32) / 255.0
        pu = (X0[on_map] + mhx) / (2.0 * mhx) * pf.shape[1]
        pv = (Y0[on_map] + mhy) / (2.0 * mhy) * pf.shape[0]
        vis[on_map] = bilinear_sample(pf, pu, pv)
    else:
        vis[on_map] = np.array([0.42, 0.42, 0.42], dtype=np.float32)

    im_k1 = Image.fromarray(np.clip(np.round(vis * 255), 0, 255).astype(np.uint8), "RGB")
    dr_k1 = ImageDraw.Draw(im_k1)
    # Mark detected lantern world positions projected into K1
    for lt in lights:
        lp, _ = k1_cam.project(np.array([lt["loc"]], dtype=np.float64))
        lx, ly = float(lp[0, 0]), float(lp[0, 1])
        dr_k1.ellipse([lx - 7, ly - 7, lx + 7, ly + 7], outline=(255, 220, 90), width=2)
        dr_k1.text((lx + 9, ly - 7), lt["id"], fill=(255, 235, 140))

    dr_k1.rectangle([0, 0, kw, 24], fill=(10, 14, 22))
    dr_k1.text(
        (8, 5),
        f"{slug} K1 sim | gain={gain_info['gainLinear']:.3f} predSurY={gain_info['predictedK1SurroundY']:.1f} "
        f"(raw={gain_info['rawK1SurroundMeanY']:.1f}) sur/map~{gain_info['predictedSurOverMap']:.2f} lights={len(lights)}",
        fill=(235, 240, 250),
    )
    p_k1 = out_dir / f"sheet_{slug}_k1_sim.jpg"
    im_k1.save(p_k1, format="JPEG", quality=90)
    paths["k1Sim"] = rel_repo(p_k1)
    return paths


def build_concept_paste_block(
    board_info: dict,
    cls: dict,
    gain_info: dict,
    lights: list[dict],
    lanterns: list[dict],
    mist_hex: str,
    slug: str = "",
    has_water: bool = False,
    flow_spec: dict | None = None,
) -> dict:
    """Assemble the exact S08ArtBoardProfiles.json conceptPaste block (validated against S08ConceptPaste.cpp)."""
    name = board_info["name"]
    folder = f"/Game/EnvMaps/{name}/ConceptPaste"
    prof = get_anim_profile(slug)
    wind_mode = prof.get("windMode", "none")
    wind_amp = float(prof.get("windAmp", 0.35)) if wind_mode == "foliage" else 0.0
    mist_op = float(prof.get("mistOpacity", 0.14))

    anim_block: dict = {
        "mask": f"{folder}/T_{name}_ConceptAnim",
        "lanterns": lanterns,
        "mist": {"opacity": round(mist_op, 3), "panPxPerS": [5.0, -0.8], "noisePx": 240, "colorSrgb": mist_hex},
    }
    if wind_amp > 0.0:
        anim_block["wind"] = {"ampPx": round(wind_amp, 3), "hz": 0.24, "gustHz": 0.58, "gustAmp": 0.30, "wavePx": 420}

    block = {
        "note": f"C0-locked ConceptPaste diorama surround ({cls['key']}, gainLinear={gain_info['gainLinear']}, "
        f"predSurY={gain_info['predictedK1SurroundY']}, {len(lights)} synced lights, wind={wind_mode}, water={'on' if has_water else 'off'}).",
        "default": "on",
        "mode": "paste",
        "variant": "concept",
        "offVariant": "base",
        "material": "/Game/EnvMaps/ConceptPaste/M_ConceptPaste",
        "sheetMesh": f"{folder}/SM_{name}_ConceptSheet",
        "plateA": f"{folder}/T_{name}_ConceptPlateA",
        "plateB": f"{folder}/T_{name}_ConceptPlateB",
        "camera": {
            "distanceUU": round(cls["dConceptUU"], 3),
            "focus": [0, 0, 0],
            "pitch": -55,
            "yaw": -90,
            "hfov": 35,
            "sizePx": [C0_W, C0_H],
        },
        "homography": [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]],
        "rectA": [0, 0, 1920, 1080],
        "rectB": [-384, -216, 2688, 1512],
        "featherPx": 24,
        "outside": "clamp",
        "cut": {"underFrameUU": 2, "minZ": -60},
        "grade": {
            "mode": "aces-inverse",
            "gainLinear": gain_info["gainLinear"],
            "emissiveScale": 1.0,
            "fitScale": UE_FIT_SCALE,
            "fitPower": UE_FIT_POWER,
            "devignette": UE_DEVIGNETTE,
        },
        "hide": ["tray", "ground", "sea", "waterfalls", "backdrop", "fog", "baseProps", "baseFx", "layoutLights"],
        "lights": lights,
        "anim": anim_block,
    }
    if has_water and flow_spec:
        block["waterMask"] = f"{folder}/T_{name}_ConceptWater"
        block["flow"] = flow_spec
    return block


def bake_single_map(
    slug: str,
    input_path: Path,
    out_root: Path,
    size_class: str = "auto",
    name_override: str | None = None,
    frame_mode: str = "auto",
    outer_pad_uu: float = 5.0,
    target_surround_y: float = 62.5,
    playfield_preview: Path | None = None,
    force: bool = False,
    fixed_outer_uu: float | None = None,
    max_outer_uu: float | None = None,
    highlight_knee: float = 0.68,
    highlight_ceiling: float = 0.92,
    max_quad_y: float = 70.5,
    gain_override: float | None = None,
    fit_k1: bool = False,
    margin_scales_override: dict[str, float] | None = None,
) -> dict:
    from PIL import Image

    t0 = time.time()
    board_info = lookup_board(slug, size_class=size_class, name_override=name_override)
    cls = BOARD_CLASSES[board_info["sizeClass"]]
    name = board_info["name"]

    input_path = Path(input_path).resolve()
    if not input_path.is_file():
        raise FileNotFoundError(f"Input surround plate not found: {input_path}")
    in_sha = sha256_file(input_path)

    tex_dir = out_root / "textures" / slug
    prev_dir = out_root / "previews"
    rep_path = out_root / "reports" / f"{slug}.concept-paste.report.json"

    img_pil = Image.open(input_path).convert("RGB")
    img_u8 = np.asarray(img_pil, dtype=np.uint8)
    src_f32 = img_u8.astype(np.float32) / 255.0
    sh, sw = img_u8.shape[:2]

    # Step A: Sub-pixel inner grey quad + automatic painted-frame outer rim detection
    inner = detect_inner_grey_quad(img_u8)
    outer = detect_outer_painted_frame(
        img_u8,
        cls,
        inner["corners"],
        outer_pad_uu=outer_pad_uu,
        max_outer_uu_override=max_outer_uu,
        fixed_outer_uu=fixed_outer_uu,
    )

    margin_scales = None
    margin_rim_uu = None
    if margin_scales_override is not None:
        H_use = outer["H_in"]
        residual_rim = {s: 0.0 for s in outer["detectedOuterUU"]}
        margin_rim_uu = dict(outer["usedOuterUU"])
        margin_scales = dict(margin_scales_override)
        reg_mode = f"margin-scales({margin_scales['north']:.2f},{margin_scales['south']:.2f},{margin_scales['west']:.2f},{margin_scales['east']:.2f})"
    elif fit_k1:
        H_use = outer["H_in"]
        residual_rim = {s: 0.0 for s in outer["detectedOuterUU"]}
        margin_rim_uu = dict(outer["usedOuterUU"])
        margin_scales = solve_k1_margin_scales(cls, outer["H_in"], margin_rim_uu, sw, sh, border_px=6.0)
        reg_mode = f"fit-k1({margin_scales['north']:.2f},{margin_scales['south']:.2f},{margin_scales['west']:.2f})"
    elif frame_mode == "inner":
        H_use = outer["H_in"]
        residual_rim = {s: max(0.0, outer["detectedOuterUU"][s] - FRAME_UU) for s in outer["detectedOuterUU"]}
        reg_mode = "inner+rubber"
    else:
        H_use = outer["H_out"]
        residual_rim = outer["residualRimUU"]
        reg_mode = "outer-capped+rubber" if outer["cappedForCoverage"] else "outer-exact"

    # Step B: Lanczos-3 resampling for PlateA (4096x2048) and PlateB (2048x1024)
    plate_a, dist_a, _ = resample_registered_plate(
        src_f32,
        cls,
        H_use,
        RECT_A,
        PLATE_A_SIZE,
        residual_rim,
        highlight_knee=highlight_knee,
        highlight_ceiling=highlight_ceiling,
        margin_scales=margin_scales,
        margin_rim_uu=margin_rim_uu,
    )
    plate_b, dist_b, _, plate_b_pre_knee = resample_registered_plate(
        src_f32,
        cls,
        H_use,
        RECT_B,
        PLATE_B_SIZE,
        residual_rim,
        highlight_knee=highlight_knee,
        highlight_ceiling=highlight_ceiling,
        margin_scales=margin_scales,
        margin_rim_uu=margin_rim_uu,
        return_pre_knee=True,
    )

    # Step C: Auto-extracted linear Anim mask + synced lantern lights + optional Water flow mask + calibrated gainLinear
    max_lights = max(0, 6 - int(board_info.get("profilePointCount", 1)))
    anim_rgba, lights, lanterns, mist_hex, water_rgba, flow_spec = build_anim_and_lights(
        plate_b_pre_knee, dist_b, cls, max_lights=min(5, max_lights), slug=slug
    )
    gain_info = calibrate_gain_linear(plate_a, cls, target_surround_y=target_surround_y, max_quad_y=max_quad_y)
    if gain_override is not None:
        gain_info["gainLinear"] = round(float(gain_override), 3)

    # Save PNG outputs (untracked via .gitignore)
    pa_path = tex_dir / f"T_{name}_ConceptPlateA.png"
    pb_path = tex_dir / f"T_{name}_ConceptPlateB.png"
    an_path = tex_dir / f"T_{name}_ConceptAnim.png"
    pa_sha = _save_png_rgba(pa_path, plate_a)
    pb_sha = _save_png_rgba(pb_path, plate_b)
    an_sha = _save_png_rgba(an_path, anim_rgba)

    has_water = water_rgba is not None and flow_spec is not None
    wt_path = tex_dir / f"T_{name}_ConceptWater.png"
    wt_sha = _save_png_rgba(wt_path, water_rgba) if has_water else None

    # Save compact tracked preview JPGs
    corners_prev = prev_dir / f"sheet_{slug}_corners.jpg"
    _save_corner_preview(img_u8, inner, outer, slug, corners_prev)
    prev_paths = _save_plate_previews(
        plate_a, plate_b, anim_rgba, cls, gain_info, lights, slug, prev_dir, playfield_path=playfield_preview
    )
    prev_paths["corners"] = rel_repo(corners_prev)

    cp_block = build_concept_paste_block(
        board_info, cls, gain_info, lights, lanterns, mist_hex, slug=slug, has_water=has_water, flow_spec=flow_spec
    )

    # Perspective lock metrics against true C0 camera (-55 deg, 35 deg HFOV)
    tgt_frame = compute_target_frame_metrics(cls)
    oc = outer["outerCorners"]
    otop = float(oc[1][0] - oc[0][0])
    obot = float(oc[2][0] - oc[3][0])
    oh = float(0.5 * (oc[2][1] + oc[3][1]) - 0.5 * (oc[0][1] + oc[1][1]))
    outer_taper = obot / max(otop, 1e-6)
    outer_aspect = 0.5 * (otop + obot) / max(oh, 1e-6)
    ic = inner["corners"]
    itop = float(ic[1][0] - ic[0][0])
    ibot = float(ic[2][0] - ic[3][0])
    ih = float(0.5 * (ic[2][1] + ic[3][1]) - 0.5 * (ic[0][1] + ic[1][1]))
    inner_aspect = 0.5 * (itop + ibot) / max(ih, 1e-6)
    taper_diff = abs(outer_taper - tgt_frame["taper"])
    aspect_rel_diff = abs(inner_aspect - tgt_frame["aspect"]) / max(tgt_frame["aspect"], 1e-6)
    anim_prof = get_anim_profile(slug)
    wind_mode = anim_prof.get("windMode", "none")
    anim_wall_safe = (
        (wind_mode == "none" and float(anim_rgba[..., 1].max()) == 0.0)
        or (wind_mode == "foliage" and float(anim_rgba[..., 1].mean()) <= 0.30)
    )

    # Verification checks (including strict perspective lock & anti-wobble gate!)
    checks = {
        "inner_corners_ok": bool(inner["ok"]),
        "edge_residuals_le_2_5px": inner["edgeResidualsPx"]["max"] <= 2.5,
        "perspective_taper_ok": taper_diff <= 0.055,
        "perspective_aspect_ok": aspect_rel_diff <= 0.25,
        "anim_wall_safe_ok": anim_wall_safe,
        "k1_source_coverage_ge_85pct": outer["k1SourceCoverage"] >= 0.85,
        "gain_within_parser_range": 0.1 <= gain_info["gainLinear"] <= 4.0,
        "sur_over_map_in_sweet_spot": 0.46 <= gain_info["predictedSurOverMap"] <= 0.82,
        "point_budget_le_6": (int(board_info.get("profilePointCount", 1)) + len(lights)) <= 6,
        "plateA_alpha_cut_ok": float((plate_a[..., 3] < 0.5).mean()) > 0.05,
        "plateB_alpha_cut_ok": float((plate_b[..., 3] < 0.5).mean()) > 0.03,
    }

    outputs_dict = {
        "PlateA": {
            "file": rel_repo(pa_path),
            "asset": f"/Game/EnvMaps/{name}/ConceptPaste/T_{name}_ConceptPlateA",
            "size": list(PLATE_A_SIZE),
            "linear": False,
            "sha256": pa_sha,
            "bytes": pa_path.stat().st_size,
        },
        "PlateB": {
            "file": rel_repo(pb_path),
            "asset": f"/Game/EnvMaps/{name}/ConceptPaste/T_{name}_ConceptPlateB",
            "size": list(PLATE_B_SIZE),
            "linear": False,
            "sha256": pb_sha,
            "bytes": pb_path.stat().st_size,
        },
        "Anim": {
            "file": rel_repo(an_path),
            "asset": f"/Game/EnvMaps/{name}/ConceptPaste/T_{name}_ConceptAnim",
            "size": list(ANIM_SIZE),
            "linear": True,
            "sha256": an_sha,
            "bytes": an_path.stat().st_size,
            "channelMax": {ch: round(float(anim_rgba[..., i].max()), 3) for i, ch in enumerate("RGBA")},
            "channelMean": {ch: round(float(anim_rgba[..., i].mean()), 4) for i, ch in enumerate("RGBA")},
        },
    }
    if has_water and wt_sha is not None:
        outputs_dict["Water"] = {
            "file": rel_repo(wt_path),
            "asset": f"/Game/EnvMaps/{name}/ConceptPaste/T_{name}_ConceptWater",
            "size": list(ANIM_SIZE),
            "linear": True,
            "sha256": wt_sha,
            "bytes": wt_path.stat().st_size,
            "channelMax": {ch: round(float(water_rgba[..., i].max()), 3) for i, ch in enumerate("RGBA")},
            "channelMean": {ch: round(float(water_rgba[..., i].mean()), 4) for i, ch in enumerate("RGBA")},
        }

    report = {
        "schema": "unmatched.universal-concept-paste-map/2",
        "slug": slug,
        "board": board_info,
        "sizeClass": cls["key"],
        "sheetMeshFbx": f"art/mapkit-library/concept-paste-29/meshes/{cls['fbxStem']}.fbx",
        "input": {"file": input_path.as_posix(), "size": [sw, sh], "sha256": in_sha},
        "registration": {
            "mode": reg_mode,
            "innerCornersPx": [[round(float(x), 2), round(float(y), 2)] for x, y in inner["corners"]],
            "outerCornersPx": [[round(float(x), 2), round(float(y), 2)] for x, y in outer["outerCorners"]],
            "perspective": {
                "targetTaper": tgt_frame["taper"],
                "outerTaper": round(outer_taper, 4),
                "taperDiff": round(taper_diff, 4),
                "targetAspect": tgt_frame["aspect"],
                "outerAspect": round(outer_aspect, 4),
                "aspectRelDiff": round(aspect_rel_diff, 4),
            },
            "innerMetrics": {k: v for k, v in inner.items() if k != "corners"},
            "outerMetrics": {
                "detectedOuterUU": outer["detectedOuterUU"],
                "usedOuterUU": outer["usedOuterUU"],
                "residualRimUU": outer["residualRimUU"],
                "k1SourceCoverage": outer["k1SourceCoverage"],
                "cappedForCoverage": outer["cappedForCoverage"],
                "sides": outer["sides"],
            },
            "H_c0_to_src": [[round(float(v), 8) for v in row] for row in H_use],
        },
        "calibration": gain_info,
        "animProfile": anim_prof,
        "mistColorSrgb": mist_hex,
        "outputs": outputs_dict,
        "previews": prev_paths,
        "conceptPasteBlock": cp_block,
        "checks": checks,
        "checksPassed": all(checks.values()),
        "seconds": round(time.time() - t0, 2),
    }
    write_json_lf(rep_path, report)
    return report


def build_contact_sheets(reports: list[dict], out_root: Path) -> dict[str, str]:
    """Assemble lightweight visual audit contact sheets for all baked maps."""
    from PIL import Image

    out = {}
    prev_dir = out_root / "previews"
    for key, fname, cols, tile_w, tile_h in (
        ("corners", "sheet_all27_corners.jpg", 4, 480, 270),
        ("k1Sim", "sheet_all27_k1_sim.jpg", 4, 480, 270),
        ("anim", "sheet_all27_anim.jpg", 4, 480, 240),
    ):
        tiles = []
        for rep in reports:
            p_rel = rep.get("previews", {}).get(key)
            if not p_rel:
                continue
            p = REPO / p_rel
            if p.is_file():
                im = Image.open(p).convert("RGB").resize((tile_w, tile_h), Image.LANCZOS)
                tiles.append(im)
        if not tiles:
            continue
        rows = math.ceil(len(tiles) / cols)
        sheet = Image.new("RGB", (cols * tile_w, rows * tile_h), (8, 10, 14))
        for i, im in enumerate(tiles):
            sheet.paste(im, ((i % cols) * tile_w, (i // cols) * tile_h))
        dest = prev_dir / fname
        sheet.save(dest, format="JPEG", quality=88)
        out[key] = rel_repo(dest)
    return out


def _batch_worker(task: dict) -> tuple[str, dict | None, str | None]:
    try:
        rep = bake_single_map(
            slug=task["slug"],
            input_path=Path(task["surround"]),
            out_root=Path(task["out_root"]),
            frame_mode=task["frame_mode"],
            outer_pad_uu=task["outer_pad_uu"],
            target_surround_y=task["target_surround_y"],
            playfield_preview=Path(task["playfield"]) if task.get("playfield") else None,
            force=task["force"],
        )
        return task["slug"], rep, None
    except Exception as exc:
        return task["slug"], None, str(exc)


def cmd_batch(
    manifest_path: Path,
    out_root: Path,
    slugs_filter: list[str] | None,
    frame_mode: str,
    outer_pad_uu: float,
    target_surround_y: float,
    force: bool,
    workers: int = 6,
) -> int:
    from concurrent.futures import ProcessPoolExecutor, as_completed

    man = json.loads(manifest_path.read_text(encoding="utf-8"))
    maps_dict = man.get("maps", man)
    slugs = list(maps_dict.keys())
    if slugs_filter:
        slugs = [s for s in slugs if s in set(slugs_filter)]
    tasks = []
    for slug in slugs:
        entry = maps_dict[slug]
        sur_path = Path(entry["surround"] if isinstance(entry, dict) else entry)
        pf_path = Path(entry["playfield"]) if isinstance(entry, dict) and entry.get("playfield") else None
        tasks.append(
            {
                "slug": slug,
                "surround": sur_path.as_posix(),
                "playfield": pf_path.as_posix() if pf_path else None,
                "out_root": out_root.as_posix(),
                "frame_mode": frame_mode,
                "outer_pad_uu": outer_pad_uu,
                "target_surround_y": target_surround_y,
                "force": force,
            }
        )

    results_by_slug: dict[str, dict] = {}
    flagged = []
    t0 = time.time()
    n_workers = max(1, min(int(workers), len(tasks)))
    print(f"Batch-baking {len(tasks)} maps with {n_workers} worker(s)...", flush=True)

    if n_workers == 1:
        done_iter = (_batch_worker(t) for t in tasks)
        for i, (slug, rep, err) in enumerate(done_iter, 1):
            sur = maps_dict[slug]["surround"] if isinstance(maps_dict[slug], dict) else maps_dict[slug]
            if err is not None or rep is None:
                print(f"[{i:02d}/{len(tasks):02d}] !! FAILED {slug}: {err}", flush=True)
                flagged.append({"slug": slug, "error": err, "input": str(sur)})
            else:
                results_by_slug[slug] = rep
                cal, reg = rep["calibration"], rep["registration"]
                print(
                    f"[{i:02d}/{len(tasks):02d}] {slug:22s} {rep['sizeClass']:7s} ok={rep['checksPassed']} "
                    f"res={reg['innerMetrics']['edgeResidualsPx']['max']:.2f}px "
                    f"K1cov={reg['outerMetrics']['k1SourceCoverage']*100:.1f}% gain={cal['gainLinear']:.3f} "
                    f"predY={cal['predictedK1SurroundY']:.1f} lights={len(rep['conceptPasteBlock']['lights'])} ({rep['seconds']:.1f}s)",
                    flush=True,
                )
                if not rep["checksPassed"]:
                    flagged.append(
                        {"slug": slug, "failedChecks": [k for k, v in rep["checks"].items() if not v], "input": str(sur)}
                    )
    else:
        with ProcessPoolExecutor(max_workers=n_workers) as pool:
            futs = {pool.submit(_batch_worker, t): t for t in tasks}
            for i, fut in enumerate(as_completed(futs), 1):
                slug, rep, err = fut.result()
                sur = maps_dict[slug]["surround"] if isinstance(maps_dict[slug], dict) else maps_dict[slug]
                if err is not None or rep is None:
                    print(f"[{i:02d}/{len(tasks):02d}] !! FAILED {slug}: {err}", flush=True)
                    flagged.append({"slug": slug, "error": err, "input": str(sur)})
                else:
                    results_by_slug[slug] = rep
                    cal, reg = rep["calibration"], rep["registration"]
                    print(
                        f"[{i:02d}/{len(tasks):02d}] {slug:22s} {rep['sizeClass']:7s} ok={rep['checksPassed']} "
                        f"res={reg['innerMetrics']['edgeResidualsPx']['max']:.2f}px "
                        f"K1cov={reg['outerMetrics']['k1SourceCoverage']*100:.1f}% gain={cal['gainLinear']:.3f} "
                        f"predY={cal['predictedK1SurroundY']:.1f} lights={len(rep['conceptPasteBlock']['lights'])} ({rep['seconds']:.1f}s)",
                        flush=True,
                    )
                    if not rep["checksPassed"]:
                        flagged.append(
                            {"slug": slug, "failedChecks": [k for k, v in rep["checks"].items() if not v], "input": str(sur)}
                        )

    # Rebuild contact sheets & summary across ALL baked reports in manifest order (even after a subset re-bake!)
    all_slugs = list(maps_dict.keys())
    all_reports = []
    for s in all_slugs:
        if s in results_by_slug:
            all_reports.append(results_by_slug[s])
        else:
            rp = out_root / "reports" / f"{s}.concept-paste.report.json"
            if rp.is_file():
                all_reports.append(json.loads(rp.read_text(encoding="utf-8")))
    contact_sheets = build_contact_sheets(all_reports, out_root)
    summary = {
        "schema": "unmatched.universal-concept-paste-batch/1",
        "manifest": manifest_path.as_posix(),
        "totalMaps": len(all_slugs),
        "succeeded": len(all_reports),
        "allChecksPassed": sum(1 for r in all_reports if r["checksPassed"]),
        "flagged": flagged,
        "contactSheets": contact_sheets,
        "seconds": round(time.time() - t0, 1),
        "maps": {
            r["slug"]: {
                "sizeClass": r["sizeClass"],
                "name": r["board"]["name"],
                "checksPassed": r["checksPassed"],
                "failedChecks": [k for k, v in r["checks"].items() if not v],
                "maxEdgeResPx": r["registration"]["innerMetrics"]["edgeResidualsPx"]["max"],
                "k1SourceCoverage": r["registration"]["outerMetrics"]["k1SourceCoverage"],
                "gainLinear": r["calibration"]["gainLinear"],
                "predictedK1SurroundY": r["calibration"]["predictedK1SurroundY"],
                "predictedSurOverMap": r["calibration"]["predictedSurOverMap"],
                "lights": len(r["conceptPasteBlock"]["lights"]),
                "report": f"art/mapkit-library/concept-paste-29/reports/{r['slug']}.concept-paste.report.json",
            }
            for r in all_reports
        },
    }
    write_json_lf(out_root / "reports" / "batch-summary.json", summary)
    print(
        f"UNIV-BATCH done: {summary['allChecksPassed']}/{summary['totalMaps']} all checks passed, "
        f"flagged={len(flagged)}, time={summary['seconds']}s"
    )
    return 0 if not flagged else 1


def cmd_check(out_root: Path, slugs: list[str] | None = None) -> int:
    ok = True
    # Check 3 shared sheets
    srep_path = out_root / "reports" / "sheets-build-report.json"
    if not srep_path.is_file():
        print(f"MISSING {srep_path}")
        ok = False
    else:
        srep = json.loads(srep_path.read_text(encoding="utf-8"))
        for e in srep.get("exports", []):
            fbx = REPO / e["fbx"]
            got = sha256_file(fbx) if fbx.is_file() else None
            good = got == e["sha256"] and all(e.get("checks", {}).values())
            print(f"SHEET {e['name']:26s} ok={good}")
            ok = ok and good

    # Check map reports
    rep_files = sorted((out_root / "reports").glob("*.concept-paste.report.json"))
    if slugs:
        want = set(slugs)
        rep_files = [p for p in rep_files if p.name.split(".")[0] in want]
    for rp in rep_files:
        rep = json.loads(rp.read_text(encoding="utf-8"))
        m_ok = bool(rep.get("checksPassed"))
        for key, item in rep.get("outputs", {}).items():
            fp = REPO / item["file"]
            got = sha256_file(fp) if fp.is_file() else None
            if got != item["sha256"]:
                m_ok = False
                print(f"MAP {rep['slug']} {key}: sha256 mismatch or missing ({fp})")
        print(f"MAP   {rep['slug']:26s} ok={m_ok} gain={rep['calibration']['gainLinear']:.3f}")
        ok = ok and m_ok
    return 0 if ok else 1


def main(argv: list[str] | None = None) -> int:
    # Headless Blender worker entrypoint
    if "--" in sys.argv:
        bargs = sys.argv[sys.argv.index("--") + 1 :]
        if "--blender-build-sheets" in bargs:
            idx = bargs.index("--blender-build-sheets")
            blender_build_sheets_main(Path(bargs[idx + 1]))
            return 0

    ap = argparse.ArgumentParser(description="Universal 29-Map ConceptPaste Pipeline")
    sub = ap.add_subparsers(dest="cmd", required=True)

    s_sh = sub.add_parser("sheets", help="Build the 3 shared relief depth sheet FBXs in Blender 5.2")
    s_sh.add_argument("--classes", default="std,compact,lg")
    s_sh.add_argument("--blender", default=DEFAULT_BLENDER)
    s_sh.add_argument("--out-root", type=Path, default=DEFAULT_OUT_ROOT)
    s_sh.add_argument("--step-px", type=float, default=8.0)
    s_sh.add_argument("--dissolve-deg", type=float, default=0.5)

    s_bk = sub.add_parser("bake", help="Bake PlateA, PlateB, Anim & report for a single map")
    s_bk.add_argument("--slug", required=True)
    s_bk.add_argument("--input", type=Path, required=True)
    s_bk.add_argument("--size-class", default="auto", choices=["auto", "std", "compact", "lg"])
    s_bk.add_argument("--name", default=None)
    s_bk.add_argument("--out-root", type=Path, default=DEFAULT_OUT_ROOT)
    s_bk.add_argument("--frame-mode", default="auto", choices=["auto", "outer", "inner"])
    s_bk.add_argument("--outer-pad-uu", type=float, default=5.0)
    s_bk.add_argument("--fixed-outer-uu", type=float, default=None)
    s_bk.add_argument("--max-outer-uu", type=float, default=None)
    s_bk.add_argument("--target-surround-y", type=float, default=62.5)
    s_bk.add_argument("--max-quad-y", type=float, default=70.5)
    s_bk.add_argument("--highlight-knee", type=float, default=0.68)
    s_bk.add_argument("--highlight-ceiling", type=float, default=0.92)
    s_bk.add_argument("--gain-override", type=float, default=None)
    s_bk.add_argument("--fit-k1", action="store_true", help="Smooth C-infinity exterior margin fit so K1 displays the full source surround edge-to-edge")
    s_bk.add_argument("--margin-scales", default=None, help="Explicit N,S,W,E exterior margin scales (e.g. 4.25,2.40,2.36,2.36)")
    s_bk.add_argument("--playfield-preview", type=Path, default=None)
    s_bk.add_argument("--force", action="store_true")

    s_bt = sub.add_parser("batch", help="Batch-bake maps from an iter01-art-manifest.json")
    s_bt.add_argument("--manifest", type=Path, required=True)
    s_bt.add_argument("--slugs", default=None, help="Optional comma-separated subset of slugs")
    s_bt.add_argument("--out-root", type=Path, default=DEFAULT_OUT_ROOT)
    s_bt.add_argument("--frame-mode", default="auto", choices=["auto", "outer", "inner"])
    s_bt.add_argument("--outer-pad-uu", type=float, default=5.0)
    s_bt.add_argument("--target-surround-y", type=float, default=62.5)
    s_bt.add_argument("--workers", type=int, default=6)
    s_bt.add_argument("--force", action="store_true")

    s_ck = sub.add_parser("check", help="Verify sha256 and checks of built sheets & maps")
    s_ck.add_argument("--out-root", type=Path, default=DEFAULT_OUT_ROOT)
    s_ck.add_argument("--slugs", default=None)

    args = ap.parse_args(argv)
    if args.cmd == "sheets":
        classes = [c.strip() for c in args.classes.split(",") if c.strip()]
        return cmd_sheets(classes, args.blender, args.out_root, args.step_px, args.dissolve_deg)
    if args.cmd == "bake":
        ms_override = None
        if args.margin_scales:
            parts = [float(x.strip()) for x in args.margin_scales.split(",")]
            if len(parts) != 4:
                raise SystemExit("--margin-scales requires 4 comma-separated floats: N,S,W,E")
            ms_override = {"north": parts[0], "south": parts[1], "west": parts[2], "east": parts[3]}
        rep = bake_single_map(
            slug=args.slug,
            input_path=args.input,
            out_root=args.out_root,
            size_class=args.size_class,
            name_override=args.name,
            frame_mode=args.frame_mode,
            outer_pad_uu=args.outer_pad_uu,
            target_surround_y=args.target_surround_y,
            playfield_preview=args.playfield_preview,
            force=args.force,
            fixed_outer_uu=args.fixed_outer_uu,
            max_outer_uu=args.max_outer_uu,
            highlight_knee=args.highlight_knee,
            highlight_ceiling=args.highlight_ceiling,
            max_quad_y=args.max_quad_y,
            gain_override=args.gain_override,
            fit_k1=args.fit_k1,
            margin_scales_override=ms_override,
        )
        print(
            f"UNIV-BAKE {rep['slug']} ok={rep['checksPassed']} sizeClass={rep['sizeClass']} "
            f"res={rep['registration']['innerMetrics']['edgeResidualsPx']['max']:.2f}px "
            f"K1cov={rep['registration']['outerMetrics']['k1SourceCoverage']*100:.1f}% "
            f"gain={rep['calibration']['gainLinear']:.3f} predY={rep['calibration']['predictedK1SurroundY']:.1f} "
            f"lights={len(rep['conceptPasteBlock']['lights'])} ({rep['seconds']:.1f}s)"
        )
        return 0 if rep["checksPassed"] else 1
    if args.cmd == "batch":
        sf = [s.strip() for s in args.slugs.split(",") if s.strip()] if args.slugs else None
        return cmd_batch(
            args.manifest,
            args.out_root,
            sf,
            args.frame_mode,
            args.outer_pad_uu,
            args.target_surround_y,
            args.force,
            workers=args.workers,
        )
    sf = [s.strip() for s in args.slugs.split(",") if s.strip()] if args.slugs else None
    return cmd_check(args.out_root, sf)


if __name__ == "__main__":
    sys.exit(main())
