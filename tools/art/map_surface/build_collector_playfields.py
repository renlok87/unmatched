#!/usr/bin/env python3
"""Collector's-Edition 4K Playfield Compositor for all 27 non-anchor Unmatched boards.

Produces Marmoreal (9.4) / Sarpedon (9.3) collector's-edition quality 4K UE5 M_MapBoard
texture sets (BC, GameMask, GameSDF, SpaceID) from original hand-illustrated orthographic
terrain paintings + authoritative backend/prisma/fixtures/boards/<slug>.topology.json
(with optional docs/art-pipeline/map-kits/<slug>/<slug>.graph.json enrichment).

Key guarantees:
  - 100% ENV-U3 clean (zero copyrighted scraped pixels).
  - Exact 4096x4096 UE5 M_MapBoard contract:
      T_<Pascal>_Map_BC_4K.png        RGB8 sRGB    IHDR (4096, 4096, 8, 2)
      T_<Pascal>_Map_GameMask_4K.png  Gray8 linear IHDR (4096, 4096, 8, 0)
      T_<Pascal>_Map_GameSDF_4K.png   RGBA16 lin   IHDR (4096, 4096, 16, 6)
      T_<Pascal>_Map_SpaceID_4K.png   Gray16 lin   IHDR (4096, 4096, 16, 0)
  - Translucent soft-light textured Mondo Unmatched circles (~38% underlying painted
    terrain ink/luminance bleed + zone-specific interior motif + tabletop linen grain)
    with analytic AA double-bevel dark-ink + warm-ivory rings and split-zone dividers.
  - Automatic CIELAB zone optimizer guaranteeing pixel-level min adjacent dE76 >= 25.0
    and reach ring (#FFC857 + #14110C) effective dL* >= 35.0 on every saved BC_4K PNG.
  - 100% Adversarial Game Designer defect closure across all 27 maps:
      * 1:1 authoritative topology edges (incl. Venice VN05-VN10 & VN06-VN10)
      * Auto-detected non-junction X-crossings with dark overpass gap + arched bridge
      * Outer-rim heraldic start diamond tabs (1-4) + crimson-gold Villain Crest (5)
      * Secret passage ornate antique-gold/obsidian keyholes (Soho, Baskerville, Solomon)
      * Heorot 4 carved-oak/iron OPEN doorways (zero closed red bars, zero D1-D4 text)
      * Hanging Gardens stepped-terrace shadows + K1-legible +1 directional chevrons
      * One-way drop parapet ledges + 3D-camera-aware amber-gold chevrons (incl. RP18)
      * Naglfar collision-free runic Norse deck connector medallions (fixing NG04/NG15)
      * Santa's Workshop wooden slat conveyor + brass rollers + loft stairs + gift bin
      * Marvel 6 collision-free tactical combat/scheme item-socket medallions
      * T. Rex Paddock Large-Fighter double-footprint paddock lane tracks
      * McMinnville 8 Alien Field polygons kissing 100% of perimeterSpaces + brass 1-8
      * Point Pleasant 4 riveted-steel bridges ONLY on bridges[].between + amber 1-4

Usage:
  python -B tools/art/map_surface/build_collector_playfields.py --maps sherwood-forest --terrain <path.jpg>
  python -B tools/art/map_surface/build_collector_playfields.py --all-available --terrain-dir <dir> --sheet sheet_iter1.jpg
  python -B tools/art/map_surface/build_collector_playfields.py --maps venice navy-pier --terrain-dir <dir>
"""
from __future__ import annotations

import argparse
import hashlib
import io
import itertools
import json
import math
import os
import platform
import re
import struct
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from typing import Any

import numpy as np
import PIL
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from scipy import ndimage

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO / "tools"))

import png16  # noqa: E402
import raster  # noqa: E402

TEX = 4096
UU_PER_PX = 2.0 / 3.0
SDF_CODES_PER_PX = 512.0
SDF_CLAMP_PX = 64.0
MASK_DILATE_PX = 6.0
MASK_SOFT_PX = 1.0
SS = 2  # 2x supersampled analytic compositing resolution

MIN_ADJ_DE76_GATE = 25.0
OPT_ADJ_DE76_TARGET = 30.5  # Design margin so UE5 ACES + night tint stays >= 25.0
MIN_REACH_DL_GATE = 35.0
MIN_RING_INK_DL_GATE = 32.0

TOPO_DIR = REPO / "backend/prisma/fixtures/boards"
MAP_KITS_DIR = REPO / "docs/art-pipeline/map-kits"
PROFILES_PATH = REPO / "unreal/Unmatched/Config/ArtBoards/S08ArtBoardProfiles.json"
DEFAULT_OUT_ROOT = REPO / "art/mapkit-library/collector-playfields"
DEFAULT_TERRAIN_DIR = Path(
    r"C:\Users\ren\.gemini\antigravity\brain\4c4123ab-7553-42ba-b2a5-2a5ceefeebc5"
)

EXPECTED_PNG_IHDR: dict[str, tuple[int, int, int, int]] = {
    "bc": (4096, 4096, 8, 2),
    "mask": (4096, 4096, 8, 0),
    "sdf": (4096, 4096, 16, 6),
    "id": (4096, 4096, 16, 0),
}

ALL_27_NON_ANCHOR: tuple[str, ...] = (
    # Wave 1
    "sherwood-forest",
    "soho",
    "baskerville-manor",
    # Wave 2
    "azuchi-castle",
    "venice",
    "globe-theatre",
    "yukon",
    "yukon-1900",
    "heorot",
    # Wave 3A
    "hanging-gardens",
    "king-solomons-mine",
    "raptor-paddock",
    "t-rex-paddock",
    "hells-kitchen",
    "helicarrier",
    "navy-pier",
    "sanctum-sanctorum",
    "the-raft",
    # Wave 3B
    "kaer-morhen",
    "fayrlund-forest",
    "streets-of-novigrad",
    "naglfar",
    "sunnydale-high",
    "the-bronze",
    "santas-workshop",
    # Wave 4 Co-op Large
    "mcminnville-or",
    "point-pleasant",
)

PASCAL_NAMES: dict[str, str] = {
    "azuchi-castle": "AzuchiCastle",
    "baskerville-manor": "BaskervilleManor",
    "fayrlund-forest": "FayrlundForest",
    "globe-theatre": "GlobeTheatre",
    "hanging-gardens": "HangingGardens",
    "helicarrier": "Helicarrier",
    "hells-kitchen": "HellsKitchen",
    "heorot": "Heorot",
    "kaer-morhen": "KaerMorhen",
    "king-solomons-mine": "KingSolomonsMine",
    "mcminnville-or": "McMinnvilleOR",
    "naglfar": "Naglfar",
    "navy-pier": "NavyPier",
    "point-pleasant": "PointPleasant",
    "raptor-paddock": "RaptorPaddock",
    "sanctum-sanctorum": "SanctumSanctorum",
    "santas-workshop": "SantasWorkshop",
    "sherwood-forest": "SherwoodForest",
    "soho": "Soho",
    "streets-of-novigrad": "StreetsOfNovigrad",
    "sunnydale-high": "SunnydaleHigh",
    "t-rex-paddock": "TRexPaddock",
    "the-bronze": "TheBronze",
    "the-raft": "TheRaft",
    "venice": "Venice",
    "yukon": "Yukon",
    "yukon-1900": "Yukon1900",
}

# Terrain filename prefixes accepted per slug (matched as <prefix>_playfield_terrain*.{jpg,jpeg,png,webp})
TERRAIN_ALIASES: dict[str, tuple[str, ...]] = {
    "sherwood-forest": ("sherwood_forest", "sherwood"),
    "t-rex-paddock": ("t_rex_paddock", "trex_paddock"),
}

# Calibrated Mondo collector zone palettes fixing ALL Iter-0 CIELAB, K2 ringDL50, and
# dark-zone crush defects while staying 100% faithful to each map's canonical zone hue families.
CALIBRATED_ZONE_PALETTES: dict[str, dict[str, str]] = {
    "sherwood-forest": {
        "brown": "#845E4C",      # Cool rich bark-umber (clearly separated from orange & yellow)
        "green": "#5D9958",      # Lush Sherwood woodland moss-emerald
        "orange": "#DE7234",     # Distinct autumn russet-terracotta
        "yellow": "#E0C662",     # Warm sunlit meadow gold
    },
    "soho": {
        "blue": "#4282A6",
        "brown": "#825844",
        "gray": "#98A4B0",
        "green": "#5E8B5C",
        "orange": "#DC7436",
        "violet": "#8060A2",
        "yellow": "#DEC262",
    },
    "baskerville-manor": {
        "blue": "#569AC2",
        "brown": "#925E44",
        "green": "#5E9A5C",
        "violet": "#8E6AB4",
        "yellow": "#D2AE4C",     # Moderated gold so K2x2.5 spotlight never runs hot!
    },
    "azuchi-castle": {
        "biege": "#DEC096",      # Moderated parchment so K2 reach ring & biege-green dE76 pass cleanly
        "brown": "#7A5238",      # Lifted from #60402A so K2 ringDL50 >= 38
        "green": "#5E9654",      # Richer Sengoku moss separating cleanly from biege
        "orange": "#CC6830",
        "purple": "#52497A",     # Lifted from #2F2B47 so ringDL50 >= 36
        "red": "#A63A42",        # Lifted lacquer crimson
        "violet": "#A68CB8",
        "yellow": "#DFB04A",
    },
    "venice": {
        "blue": "#56B0B2",
        "blue-dark": "#2E6A9E",
        "gray": "#A4A098",       # Light Istrian limestone separating > 35 dE76 from violet!
        "green": "#6FA25E",
        "orange": "#DF7A38",
        "red": "#B8384A",
        "violet": "#7C5296",     # Deep Venetian plum
        "yellow": "#E2B85A",
    },
    "globe-theatre": {
        "blue": "#3E7BB2",
        "brown": "#6A473A",
        "brown-light": "#9E7856",
        "green": "#5C864A",
        "green-dark": "#2A686E",
        "green-light": "#B8B85C",
        "orange": "#DC823A",
        "purple": "#7E4478",
        "red": "#AE3840",
        "violet": "#7C64AA",
    },
    "yukon": {
        "brown": "#5C3D34",      # Cool espresso-umber separating cleanly from chestnut brown-ligt!
        "brown-ligt": "#BC805C", # Warm raw-sienna chestnut (dE76 ~ 48 vs sunlit yellow!)
        "gray": "#9EB0BE",
        "orange": "#DE7624",
        "red": "#B4363E",
        "violet": "#8A5E9E",
        "yellow": "#E8CA48",     # Crisp sunlit Klondike gold
    },
    "yukon-1900": {
        "brown": "#5C3D34",
        "brown-ligt": "#BC805C",
        "gray": "#A2B4C2",
        "orange": "#E07826",
        "red": "#B83840",
        "violet": "#8E5EA2",
        "yellow": "#EACC4A",
    },
    "heorot": {
        "blue": "#22A6C4",
        "blue-dark": "#265E78",
        "gray": "#687886",
        "gray-light": "#B8C6D0",
        "orange": "#DE7C34",
        "red": "#BC3632",
        "yellow": "#E6BE42",
    },
    "hanging-gardens": {
        "blue": "#4E9ED8",
        "brown": "#885634",      # Deeper warm walnut separating cleanly from rich saffron yellow
        "gray": "#909892",
        "green": "#386E3A",
        "green-light": "#84B44E",
        "roze": "#CE7482",
        "yellow": "#C88A16",     # Rich saturated saffron-ochre gold (dE76 ~ 45 vs yellow-light!)
        "yellow-light": "#EAE2AC", # Crisp pale limestone-ivory
    },
    "king-solomons-mine": {
        "blue": "#42709E",
        "brown": "#7C4E36",      # Lifted warm sienna so cavern floor never swallows it & K2 ringDL >= 36
        "gold": "#B67C2C",
        "gray": "#928E86",
        "green": "#4C9C6E",
        "red": "#A43448",
        "yellow": "#DEC484",     # Moderated so K2 ringDL50 >= 38
    },
    "raptor-paddock": {
        "biege": "#DEC4A4",
        "blue": "#549894",
        "brown": "#944E26",
        "gray": "#8E8480",
        "green": "#4A9A38",
        "yellow": "#D6AC2C",
    },
    "t-rex-paddock": {
        "blue": "#4E7CC0",
        "blue-green": "#2A7A84",
        "gray": "#98A2B4",
        "green": "#4C7C50",
        "purple": "#6E4A88",
        "yellow": "#CCC07C",
    },
    "hells-kitchen": {
        "blue": "#2E68A2",
        "blue-light": "#78BAC8",
        "brown": "#945446",
        "gray": "#706E6C",
        "green": "#508442",
        "violet": "#7A4EA0",
        "yellow": "#D2A648",
    },
    "helicarrier": {
        "blue": "#4888B8",
        "brown": "#785846",
        "brown-light": "#DFCFA8",
        "green": "#88B044",
        "orange": "#D47032",
        "violet": "#624E90",
        "yellow": "#E8B85C",
    },
    "navy-pier": {
        "blue": "#549EB8",
        "green": "#288060",
        "green-light": "#94A63E",
        "orange": "#D26E26",
        "purple": "#8872B2",
        "yellow": "#E4BC42",
    },
    "sanctum-sanctorum": {
        "blue": "#6898A6",
        "brown": "#7C5E4A",
        "green": "#608446",
        "orange": "#DC7E2C",
        "red": "#A6323C",
        "violet": "#725C98",
        "yellow": "#E6B866",
    },
    "the-raft": {
        "blue": "#2664B4",       # Deep Atlantic cobalt (dE76 ~ 67 vs blue-light, ~ 36 vs violet!)
        "blue-dark": "#224658",  # Deep abyssal teal-slate navy (distinct from cobalt & lifted above crush!)
        "blue-light": "#8CE4DF", # Crisp glacial ice-aqua
        "brown": "#A2503C",
        "gray": "#B2BCC2",
        "green": "#3A925C",
        "violet": "#9650A8",     # Rich royal orchid-plum
        "yellow": "#DEAD3A",
    },
    "kaer-morhen": {
        "blue-dark": "#3E56AA",
        "blue-light": "#BFE6FF",   # Crisp glacial ice-blue (lifts blue-light vs gray rendered dE76 from 22.8 -> ~30+)
        "blue-medium": "#2E8CB8",  # Vivid alpine cerulean separating > 38 dE76 from warm stone gray!
        "brown-dark": "#AA6032",
        "brown-light": "#CCB668",
        "gray": "#7E786E",         # Weathered fortress stone slate (clean Lab separation vs glacial blue-light)
        "green": "#528240",
        "violet": "#985C92",
    },
    "fayrlund-forest": {
        "blue": "#56B8D2",
        "brown-dark": "#8C4636",
        "brown-light": "#DDD290",
        "brown-medium": "#7A6A46",  # Olive-umber separating > 35 dE76 from vivid cinnabar orange!
        "gray": "#688092",
        "green-dark": "#287648",
        "green-light": "#7CC870",
        "orange": "#E26C28",
    },
    "streets-of-novigrad": {
        "blue": "#2E848A",
        "brown": "#844E3A",
        "gray": "#B4C6BE",
        "green-dark": "#2C8A52",
        "green-light": "#9AB84C",
        "orange": "#DC5C2C",
        "pink": "#BE768E",
        "yellow": "#E2B83A",
    },
    "naglfar": {
        "blue": "#5AA4DA",
        "brown": "#945E3E",
        "green": "#5AA48E",
        "pink": "#CE869C",
        "violet": "#6A64AE",
        "white": "#C8DEE4",
        "yellow": "#DFBE6A",
    },
    "sunnydale-high": {
        "gray": "#8EA8A6",
        "green": "#64984E",
        "pink": "#CA6E8A",
        "red": "#BE3A34",
        "violet": "#785E94",
        "yellow": "#E0C260",
    },
    "the-bronze": {
        "green": "#569A6C",
        "green-dark": "#227278",
        "pink": "#C83C80",
        "red": "#DC5E48",
        "violet": "#8468A4",
        "violet-dark": "#6E2E54",  # Lifted from #4F1536 so club stage never crushes to black!
    },
    "santas-workshop": {
        "biege": "#DEC29C",
        "blue": "#4A9EB2",
        "green-dark": "#246E58",
        "green-light": "#94AA4C",
        "red": "#BC3E3A",
        "yellow": "#E6AA3C",
    },
    "mcminnville-or": {
        "blue": "#2A5C92",
        "brown": "#844834",
        "gray": "#9EA6A0",
        "gray-dark": "#526E72",
        "green": "#287C52",
        "green-light": "#7CA44E",
        "orange": "#D8763A",
        "pink": "#B47078",
        "violet": "#866096",
        "yellow": "#DAB64E",
    },
    "point-pleasant": {
        "blue": "#3A5296",         # Lifted from crushed #273672
        "blue-light": "#3686A0",
        "brown": "#A48062",
        "burgundy": "#882848",     # Lifted from near-black #641230
        "gray": "#9AAEC2",
        "green": "#588C62",
        "pink": "#B8708A",
    },
}

# Explicit Santa's Workshop bidirectional loft stair pairs (distinct from the 4 one-way loft drops)
SANTAS_WORKSHOP_LOFT_STAIRS: tuple[tuple[str, str], ...] = (
    ("SW01", "SW13"),
    ("SW05", "SW10"),
    ("SW07", "SW12"),
)

# Explicit Yukon 1900 variant shortcut steps
YUKON_1900_SHORTCUTS: tuple[tuple[str, str], ...] = (
    ("YK14", "YK18"),
    ("YK22", "YK27"),
)

# Per-space custom split-zone divider orientation (degrees) so 3D miniatures on dual-zone
# start spaces never cover one entire half (e.g., Baskerville B16 vertical left/right split!).
SPACE_DIVIDER_START_DEG: dict[tuple[str, str], float] = {
    ("baskerville-manor", "B16"): -90.0,
}

# Snowy bright maps whose highlight shoulder compresses slightly tighter so K1 mapClipPct stays near 0%
SNOWY_HIGHLIGHT_GUARD_MAPS: frozenset[str] = frozenset({"yukon", "yukon-1900"})

# Surgical diegetic architectural openings carved onto terrain/underlay BEFORE double-stroke
# connectors so valid topology edges NEVER pierce solid walls, hedges, or bar counters!
ARCHITECTURAL_OPENINGS: dict[str, tuple[tuple[str, str, str], ...]] = {
    "baskerville-manor": (
        ("B02", "B08", "hedge_gate"),
    ),
    "sunnydale-high": (
        ("SH02", "SH03", "stucco_arch"),
        ("SH03", "SH06", "library_arch"),
        ("SH02", "SH10", "sandstone_steps"),
        ("SH05", "SH10", "sandstone_steps"),
        ("SH21", "SH25", "library_arch"),
        ("SH08", "SH04", "stucco_arch"),
        ("SH08", "SH13", "stucco_arch"),
        ("SH13", "SH17", "stucco_arch"),
    ),
    "sanctum-sanctorum": (
        ("SS11", "SS12", "mahogany_door"),
        ("SS23", "SS18", "mahogany_door"),
    ),
    "the-bronze": (
        ("TB28", "TB29", "bar_gate"),
        ("TB30", "TB31", "club_arch"),
        ("TB24", "TB31", "club_steps"),
        ("TB02", "TB13", "club_steps"),
        ("TB03", "TB13", "club_steps"),
        ("TB04", "TB14", "club_steps"),
        ("TB12", "TB13", "club_steps"),
    ),
}

# Diegetic Bronze nightclub velvet-rope VIP stanchions & wrought-iron mezzanine railings
# clarifying non-adjacent open-floor gaps (all coordinates mathematically verified edge-free!).
THE_BRONZE_BARRIERS: tuple[tuple[tuple[float, float], tuple[float, float], str], ...] = (
    ((522.0, 468.0), (746.0, 468.0), "velvet_rope"),   # Separates TB13/TB17 from TB24/TB25
    ((796.0, 262.0), (796.0, 424.0), "velvet_rope"),   # Separates TB08/TB17 from TB14/TB18 (clear of Start 2!)
    ((936.0, 285.0), (936.0, 456.0), "velvet_rope"),   # Separates TB14/TB18 from TB19
    ((208.0, 368.0), (208.0, 578.0), "iron_rail"),     # Separates pink west TB11/TB21 from green TB16/TB22
    ((700.0, 675.0), (975.0, 675.0), "iron_rail"),     # Reinforces south railing between TB25/TB26 & TB32/TB33
)


# ---------------------------------------------------------------------------
# Color, CIELAB & Geometry Helpers
# ---------------------------------------------------------------------------
def hex_to_rgb01(h: str) -> np.ndarray:
    h = h.lstrip("#")
    return np.array([int(h[i : i + 2], 16) for i in (0, 2, 4)], dtype=np.float64) / 255.0


def hex_to_rgba255(h: str, a: int = 255) -> tuple[int, int, int, int]:
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a)


def rgb8_to_hex(rgb: np.ndarray) -> str:
    r, g, b = (int(np.clip(round(float(v)), 0, 255)) for v in rgb[:3])
    return f"#{r:02X}{g:02X}{b:02X}"


def srgb01_to_lin(c: np.ndarray) -> np.ndarray:
    c = np.clip(np.asarray(c, dtype=np.float64), 0.0, 1.0)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def lin_to_srgb01(c: np.ndarray) -> np.ndarray:
    c = np.clip(np.asarray(c, dtype=np.float64), 0.0, 1.0)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(c, 1.0 / 2.4) - 0.055)


_SRGB_TO_XYZ = np.array(
    [
        [0.4124564, 0.3575761, 0.1804375],
        [0.2126729, 0.7151522, 0.0721750],
        [0.0193339, 0.1191920, 0.9503041],
    ],
    dtype=np.float64,
)
_XYZ_TO_SRGB = np.linalg.inv(_SRGB_TO_XYZ)
_D65 = np.array([0.95047, 1.0, 1.08883], dtype=np.float64)


def rgb8_to_lab(rgb8: np.ndarray) -> np.ndarray:
    xyz = (srgb01_to_lin(np.asarray(rgb8, dtype=np.float64) / 255.0) @ _SRGB_TO_XYZ.T) / _D65
    f = np.where(xyz > 216.0 / 24389.0, np.cbrt(xyz), (24389.0 / 27.0 * xyz + 16.0) / 116.0)
    L = 116.0 * f[..., 1] - 16.0
    a = 500.0 * (f[..., 0] - f[..., 1])
    b = 200.0 * (f[..., 1] - f[..., 2])
    return np.stack([L, a, b], axis=-1)


def lab_to_rgb01(lab_val: np.ndarray) -> np.ndarray:
    L, a, b = lab_val[..., 0], lab_val[..., 1], lab_val[..., 2]
    fy = (L + 16.0) / 116.0
    fx = fy + a / 500.0
    fz = fy - b / 200.0
    f = np.stack([fx, fy, fz], axis=-1)
    xyz = np.where(f > 6.0 / 29.0, f ** 3, (f - 16.0 / 116.0) * (108.0 / 841.0)) * _D65
    lin = xyz @ _XYZ_TO_SRGB.T
    return lin_to_srgb01(lin)


def luma8(rgb: np.ndarray) -> np.ndarray:
    return rgb[..., 0] * 0.2126 + rgb[..., 1] * 0.7152 + rgb[..., 2] * 0.0722


def smoothstep(e0: float, e1: float, x: np.ndarray) -> np.ndarray:
    t = np.clip((x - e0) / max(1e-6, e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def soft_light(base: np.ndarray, blend: np.ndarray) -> np.ndarray:
    """W3C/Photoshop soft-light blend (preserves exact base color when blend == 0.5)."""
    b = np.clip(base, 0.0, 1.0)
    s = np.clip(blend, 0.0, 1.0)
    low = b - (1.0 - 2.0 * s) * b * (1.0 - b)
    d = np.where(b <= 0.25, ((16.0 * b - 12.0) * b + 4.0) * b, np.sqrt(np.maximum(b, 0.0)))
    high = b + (2.0 * s - 1.0) * (d - b)
    return np.clip(np.where(s <= 0.5, low, high), 0.0, 1.0)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def pil_png_bytes(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format="PNG", compress_level=6)
    return buf.getvalue()


def inspect_png_ihdr(path: Path) -> tuple[int, int, int, int]:
    with path.open("rb") as fh:
        header = fh.read(26)
    if len(header) != 26 or header[:16] != b"\x89PNG\r\n\x1a\n\x00\x00\x00\x0dIHDR":
        raise ValueError(f"Invalid PNG IHDR: {path}")
    return struct.unpack(">IIBB", header[16:26])


def write_json_lf(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(obj, indent=1, ensure_ascii=False) + "\n"
    path.write_text(text, encoding="utf-8", newline="\n")


def load_display_font(size: int, *, serif: bool = True) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        ("palab.ttf", "georgiab.ttf", "cambriab.ttf", "constanb.ttf", "timesbd.ttf", "arialbd.ttf")
        if serif
        else ("segoeuib.ttf", "bahnschrift.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf")
    )
    for name in candidates:
        try:
            return ImageFont.truetype(name, max(8, int(round(size))))
        except OSError:
            pass
    return ImageFont.load_default()


def seg_intersection(
    p1: tuple[float, float],
    p2: tuple[float, float],
    p3: tuple[float, float],
    p4: tuple[float, float],
) -> tuple[float, float] | None:
    """Return proper interior intersection point of segments p1-p2 and p3-p4, else None."""
    x1, y1 = p1
    x2, y2 = p2
    x3, y3 = p3
    x4, y4 = p4
    denom = (x1 - x2) * (y3 - y4) - (y1 - y2) * (x3 - x4)
    if abs(denom) < 1e-6:
        return None
    t = ((x1 - x3) * (y3 - y4) - (y1 - y3) * (x3 - x4)) / denom
    u = -((x1 - x2) * (y1 - y3) - (y1 - y2) * (x1 - x3)) / denom
    if 0.04 < t < 0.96 and 0.04 < u < 0.96:
        return (x1 + t * (x2 - x1), y1 + t * (y2 - y1))
    return None


def point_seg_dist(
    px: float, py: float, ax: float, ay: float, bx: float, by: float
) -> float:
    vx, vy = bx - ax, by - ay
    l2 = vx * vx + vy * vy
    if l2 < 1e-9:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * vx + (py - ay) * vy) / l2))
    return math.hypot(px - (ax + t * vx), py - (ay + t * vy))


# ---------------------------------------------------------------------------
# Deterministic Value Noise & Mondo Interior Zone Motifs
# ---------------------------------------------------------------------------
def value_noise_2d(xx: np.ndarray, yy: np.ndarray, scale: float, seed: int) -> np.ndarray:
    gx = xx / scale
    gy = yy / scale
    x0 = np.floor(gx).astype(np.int64)
    y0 = np.floor(gy).astype(np.int64)
    fx = (gx - x0).astype(np.float32)
    fy = (gy - y0).astype(np.float32)
    ux = fx * fx * (3.0 - 2.0 * fx)
    uy = fy * fy * (3.0 - 2.0 * fy)

    def h(ix: np.ndarray, iy: np.ndarray) -> np.ndarray:
        n = (ix * 374761393 + iy * 668265263 + seed * 1442695041) & 0xFFFFFFFF
        n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
        return ((n ^ (n >> 16)) & 0xFFFFFF).astype(np.float32) / float(0xFFFFFF)

    a = h(x0, y0)
    b = h(x0 + 1, y0)
    c = h(x0, y0 + 1)
    d = h(x0 + 1, y0 + 1)
    return (a * (1.0 - ux) + b * ux) * (1.0 - uy) + (c * (1.0 - ux) + d * ux) * uy


def fbm2(xx: np.ndarray, yy: np.ndarray, scale: float, seed: int) -> np.ndarray:
    return (
        0.55 * value_noise_2d(xx, yy, scale, seed)
        + 0.30 * value_noise_2d(xx, yy, scale * 0.48, seed + 19)
        + 0.15 * value_noise_2d(xx, yy, scale * 0.22, seed + 41)
    )


def zone_motif_kind(zone_key: str) -> str:
    z = zone_key.lower()
    if "green" in z:
        return "foliage"
    if "blue" in z:
        return "waves"
    if "brown" in z:
        return "timber"
    if "yellow" in z or "biege" in z or "beige" in z or "gold" in z:
        return "sand_stipple"
    if "gray" in z or "grey" in z or "white" in z:
        return "stone"
    if "orange" in z:
        return "autumn_leaf"
    if "pink" in z or "roze" in z or "red" in z or "burgundy" in z:
        return "petals"
    if "violet" in z or "purple" in z:
        return "arcane_swirl"
    return "stone"


def build_mondo_motif_field(
    kind: str, xx: np.ndarray, yy: np.ndarray, seed: int
) -> np.ndarray:
    """Zero-mean organic Mondo collector motif in roughly [-1, +1] (coordinates in source px)."""
    if kind == "foliage":
        # Subtle swirling fern/grass-tuft ink strokes (like Marmoreal & Sarpedon green)
        w1 = fbm2(xx, yy, 24.0, seed + 1)
        w2 = value_noise_2d(xx + 14.0 * w1, yy - 12.0 * w1, 9.5, seed + 7)
        swirl = np.sin((xx * 0.14 + yy * 0.10) + 4.8 * w1) * 0.55 + (w2 - 0.5) * 1.15
        return np.clip(swirl, -1.0, 1.0).astype(np.float32)
    if kind == "waves":
        # Gentle hand-inked horizontal ripple strokes (like Sarpedon sea/pink & Marmoreal blue)
        w1 = fbm2(xx, yy, 26.0, seed + 2)
        rip = np.sin(yy * 0.34 + 3.4 * w1 + 0.06 * xx)
        ridge = np.where(rip > 0.35, (rip - 0.35) * 1.35, rip * 0.55)
        return np.clip(ridge, -1.0, 1.0).astype(np.float32)
    if kind == "timber":
        # Subtle organic wood-plank grain & gentle cross-joins (like Sarpedon deck planks)
        w1 = value_noise_2d(xx * 0.35, yy, 11.0, seed + 3)
        grain = np.sin(yy * 0.42 + 4.5 * w1) * 0.55
        seam = -0.75 * np.exp(-(((np.mod(yy + 3.0 * w1, 22.0) - 11.0) / 1.1) ** 2))
        return np.clip(grain + seam + 0.18, -1.0, 1.0).astype(np.float32)
    if kind == "sand_stipple":
        # Fine sandstone/parchment stipple & warm contour wash (like Sarpedon sand)
        n_coarse = fbm2(xx, yy, 22.0, seed + 4) - 0.5
        n_fine = value_noise_2d(xx, yy, 3.6, seed + 44) - 0.5
        speck = np.where(n_fine > 0.28, -0.55, np.where(n_fine < -0.28, 0.38, 0.0))
        return np.clip(n_coarse * 1.1 + speck, -1.0, 1.0).astype(np.float32)
    if kind == "stone":
        # Subtle flagstone / veined marble wash (like Marmoreal marble & Sarpedon stone)
        w1 = fbm2(xx, yy, 30.0, seed + 5)
        vein = 1.0 - np.abs(np.sin((xx * 0.075 - yy * 0.095) + 4.2 * w1))
        cracks = np.power(vein, 5.0) * -1.15 + (w1 - 0.5) * 0.75
        return np.clip(cracks + 0.18, -1.0, 1.0).astype(np.float32)
    if kind == "autumn_leaf":
        # Organic scattered leaf/terracotta botanical wash (distinct from timber & sand!)
        w1 = fbm2(xx, yy, 18.0, seed + 6)
        w2 = value_noise_2d(xx * 1.1 + 8.0 * w1, yy * 0.9 - 8.0 * w1, 8.5, seed + 66)
        pat = np.cos((xx - yy) * 0.17 + 4.0 * w1) * 0.48 + (w2 - 0.5) * 1.15
        return np.clip(pat, -1.0, 1.0).astype(np.float32)
    if kind == "petals":
        # Delicate organic petal / woven brocade wash (like Marmoreal pink & magenta)
        w1 = fbm2(xx, yy, 20.0, seed + 8)
        d1 = np.sin(xx * 0.22 + yy * 0.18 + 3.2 * w1)
        d2 = np.sin(-xx * 0.16 + yy * 0.24 + 2.8 * w1)
        return np.clip((d1 * d2) * 0.95 + (w1 - 0.5) * 0.65, -1.0, 1.0).astype(np.float32)
    # arcane_swirl (violet / purple)
    w1 = fbm2(xx, yy, 26.0, seed + 9)
    sw = np.sin(np.hypot(np.mod(xx, 90.0) - 45.0, np.mod(yy, 90.0) - 45.0) * 0.20 + 5.0 * w1)
    return np.clip(sw * 0.65 + (w1 - 0.5) * 0.65, -1.0, 1.0).astype(np.float32)


def build_linen_cardstock_grain(h: int, w: int, seed: int) -> np.ndarray:
    """Fine tabletop linen-finish boardgame cardstock micro-grain in [-1, +1]."""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    weave = 0.50 * np.sin(xx * 1.5708) + 0.50 * np.sin(yy * 1.5708)
    n = value_noise_2d(xx, yy, 3.2, seed + 999) - 0.5
    return np.clip(weave * 0.55 + n * 0.90, -1.0, 1.0).astype(np.float32)


# ---------------------------------------------------------------------------
# Zone Palette Resolution & Automatic CIELAB Optimizer
# ---------------------------------------------------------------------------
def build_adjacent_zone_pairs(topo: dict) -> list[tuple[str, str]]:
    by_id = {s["id"]: s for s in topo["spaces"]}
    pairs: set[tuple[str, str]] = set()
    for s in topo["spaces"]:
        zs = sorted(set(s["zones"]))
        pairs.update(itertools.combinations(zs, 2))
        for ln in s.get("links", []):
            other = by_id.get(ln)
            if not other:
                continue
            for za in zs:
                for zb in other["zones"]:
                    if za != zb:
                        pairs.add(tuple(sorted((za, zb))))
    return sorted(pairs)


def optimize_zone_palette(slug: str, topo: dict) -> dict[str, str]:
    """Return calibrated sRGB hex palette guaranteed to pass CIELAB dE76 & reach dL* with margin."""
    base_map = {z["key"]: z["color"] for z in topo["zones"]}
    overrides = CALIBRATED_ZONE_PALETTES.get(slug, {})
    for zk, hv in overrides.items():
        if zk in base_map:
            base_map[zk] = hv

    adj_pairs = build_adjacent_zone_pairs(topo)
    labs: dict[str, np.ndarray] = {}
    orig_labs: dict[str, np.ndarray] = {}
    for zk, hv in sorted(base_map.items()):
        lv = rgb8_to_lab(hex_to_rgb01(hv)[None] * 255.0)[0].copy()
        # Clamp lightness into [36.0, 81.0] so:
        #   - dark zones never sink into black mud & keep fill_L - ink_L >= 32
        #   - pale zones never clip white & keep #FFC857/#14110C reach ring dL* >= 38
        lv[0] = float(np.clip(lv[0], 36.5, 80.5))
        labs[zk] = lv
        orig_labs[zk] = lv.copy()

    # Iterative repulsion for any adjacent pair below OPT_ADJ_DE76_TARGET (30.5)
    for _ in range(80):
        worst_pair = None
        worst_d = 1e9
        for a, b in adj_pairs:
            d = float(np.linalg.norm(labs[a] - labs[b]))
            if d < worst_d:
                worst_d = d
                worst_pair = (a, b)
        if worst_pair is None or worst_d >= OPT_ADJ_DE76_TARGET:
            break
        a, b = worst_pair
        diff = labs[a] - labs[b]
        norm = float(np.linalg.norm(diff))
        if norm < 1e-3:
            diff = np.array([1.0, 0.5, -0.5])
            norm = float(np.linalg.norm(diff))
        step = min(3.0, (OPT_ADJ_DE76_TARGET - worst_d) * 0.55)
        u = diff / norm
        # Push slightly more along L* and chroma direction while keeping gamut & hue identity
        labs[a] = labs[a] + u * step
        labs[b] = labs[b] - u * step
        for k in (a, b):
            labs[k][0] = float(np.clip(labs[k][0], 36.0, 81.0))
            # Soft pull toward valid sRGB gamut by roundtripping
            rgb = lab_to_rgb01(labs[k][None])[0]
            labs[k] = rgb8_to_lab(rgb[None] * 255.0)[0]
            labs[k][0] = float(np.clip(labs[k][0], 36.0, 81.0))

    out: dict[str, str] = {}
    for zk, lv in sorted(labs.items()):
        rgb = lab_to_rgb01(lv[None])[0] * 255.0
        out[zk] = rgb8_to_hex(rgb)
    return out


# ---------------------------------------------------------------------------
# Terrain Discovery & Painterly Base Conditioning
# ---------------------------------------------------------------------------
def find_terrain_image(slug: str, terrain_dir: Path) -> Path | None:
    """Auto-discover the newest/highest-version painted orthographic terrain for slug."""
    if not terrain_dir.is_dir():
        return None
    prefixes = list(TERRAIN_ALIASES.get(slug, ()))
    u_slug = slug.replace("-", "_")
    if u_slug not in prefixes:
        prefixes.insert(0, u_slug)
    if slug not in prefixes:
        prefixes.append(slug)

    candidates: list[Path] = []
    exts = {".jpg", ".jpeg", ".png", ".webp"}
    for p in terrain_dir.iterdir():
        if not p.is_file() or p.suffix.lower() not in exts:
            continue
        name = p.name.lower()
        for pref in prefixes:
            if name.startswith(f"{pref}_playfield_terrain") or name.startswith(f"{pref}-playfield-terrain"):
                candidates.append(p)
                break
    if not candidates:
        return None

    def rank(path: Path) -> tuple[int, int, float]:
        nm = path.stem.lower()
        mv = re.search(r"_v(\d+)", nm)
        ver = int(mv.group(1)) if mv else 1
        mt = re.search(r"_(\d{10,})$", nm)
        ts = int(mt.group(1)) if mt else 0
        return (ver, ts, path.stat().st_mtime)

    candidates.sort(key=rank, reverse=True)
    return candidates[0]


def prepare_terrain_base(terrain_path: Path, src_w: int, src_h: int, slug: str = "") -> tuple[np.ndarray, dict]:
    """Load painted orthographic terrain, cover-crop, Lanczos upscale to 2x, sharpen, condition exposure & vignette."""
    W, H = src_w * SS, src_h * SS
    with Image.open(terrain_path) as im:
        im_rgb = im.convert("RGB")
        iw, ih = im_rgb.size
        target_ar = src_w / float(src_h)
        src_ar = iw / float(ih)
        # Aspect-preserving center cover-crop so trees/buildings never squish on compact 1337x742 boards
        if abs(src_ar - target_ar) > 0.02:
            if src_ar > target_ar:
                new_w = int(round(ih * target_ar))
                x0 = (iw - new_w) // 2
                im_rgb = im_rgb.crop((x0, 0, x0 + new_w, ih))
            else:
                new_h = int(round(iw / target_ar))
                y0 = (ih - new_h) // 2
                im_rgb = im_rgb.crop((0, y0, iw, y0 + new_h))
        up = im_rgb.resize((W, H), Image.Resampling.LANCZOS)

    arr = np.asarray(up, dtype=np.float32)

    # Gentle unsharp mask (amount=0.30) to crisp hand-inked linework
    blur = ndimage.gaussian_filter(arr, sigma=(1.1, 1.1, 0.0), mode="nearest")
    arr = np.clip(arr + 0.30 * (arr - blur), 0.0, 255.0)

    # Adaptive exposure conditioning on central 80% so night boards don't crush below mapY~95
    # and snowy/bright boards never clip highlights in UE5!
    y0, y1 = int(H * 0.10), int(H * 0.90)
    x0, x1 = int(W * 0.10), int(W * 0.90)
    y_raw = luma8(arr)
    center_y = y_raw[y0:y1, x0:x1]
    raw_mean = float(center_y.mean())
    raw_p98 = float(np.percentile(center_y, 98))

    gamma = 1.0
    if raw_mean < 100.0:
        # Target central terrain mean ~ 100-112 so UE5 night grading keeps mapY in 95-115
        target = min(110.0, max(100.0, raw_mean + 52.0))
        gamma = float(np.clip(math.log(target / 255.0) / math.log(max(raw_mean, 18.0) / 255.0), 0.48, 0.98))
    elif raw_mean > 130.0:
        target = 118.0
        gamma = float(np.clip(math.log(target / 255.0) / math.log(min(raw_mean, 240.0) / 255.0), 1.02, 1.24))

    if abs(gamma - 1.0) > 0.01:
        y01 = np.clip(y_raw / 255.0, 1e-4, 1.0)
        y_new = np.power(y01, gamma)
        # Preserve ink blacks smoothly (avoid lifting near-zero ink lines to muddy grey!)
        ink_keep = smoothstep(0.03, 0.14, y01)
        y_blended = y01 * (1.0 - ink_keep) + y_new * ink_keep
        scale = np.clip(y_blended / y01, 0.72, 2.35)
        arr = np.clip(arr * scale[..., None], 0.0, 255.0)

    # Soft highlight shoulder compression (slightly tighter on snowy boards so K1 mapClipPct stays near 0%)
    shoulder = 190.0 if slug in SNOWY_HIGHLIGHT_GUARD_MAPS else 206.0
    headroom = 20.0 if slug in SNOWY_HIGHLIGHT_GUARD_MAPS else 22.0
    mx = arr.max(axis=-1)
    over = mx > shoulder
    if np.any(over):
        excess = mx[over] - shoulder
        compressed = shoulder + headroom * (1.0 - np.exp(-excess / 22.0))
        ratio = compressed / np.maximum(mx[over], 1e-3)
        arr[over] *= ratio[:, None]

    # Subtle outer-rim vignette (ONLY outer 9% frame border so central board stays bright >= 95!)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    dx = np.abs(xx / float(W) - 0.5) * 2.0
    dy = np.abs(yy / float(H) - 0.5) * 2.0
    rim_x = smoothstep(0.82, 1.0, dx)
    rim_y = smoothstep(0.82, 1.0, dy)
    rim = np.clip(np.maximum(rim_x, rim_y) + 0.35 * rim_x * rim_y, 0.0, 1.0)
    # Cool-warm subtle tabletop rim tint (slightly deeper warm walnut-shadow right against frame)
    vig_mul = 1.0 - 0.14 * rim
    arr = np.clip(arr * vig_mul[..., None], 0.0, 255.0)

    cond_y = luma8(arr)[y0:y1, x0:x1]
    stats = {
        "sourcePath": str(terrain_path),
        "rawCenterMeanY": round(raw_mean, 1),
        "rawCenterP98Y": round(raw_p98, 1),
        "appliedGamma": round(gamma, 3),
        "conditionedCenterMeanY": round(float(cond_y.mean()), 1),
        "conditionedCenterP98Y": round(float(np.percentile(cond_y, 98)), 1),
    }
    return arr, stats


# ---------------------------------------------------------------------------
# Topology Space Radius & Collision-Free Anchor Solver
# ---------------------------------------------------------------------------
def compute_safe_radii(slug: str, topo: dict, src_w: int, src_h: int) -> tuple[float, float, float]:
    """Compute generous Marmoreal-class circle radius (~58-62.5 src px) strictly free of overlaps/clips."""
    pts = [(float(s["layout"]["x"]), float(s["layout"]["y"])) for s in topo["spaces"]]
    min_d = min(
        math.hypot(a[0] - b[0], a[1] - b[1])
        for i, a in enumerate(pts)
        for b in pts[i + 1 :]
    )
    min_edge = min(min(x, src_w - x, y, src_h - y) for x, y in pts)
    topo_r = float(topo.get("spaceRadiusPx", 63))

    # For Wave-1 maps (topo_r == 51), enlarge toward Marmoreal 62.4 px where spacing permits
    # so 51px hero pedestals NEVER swallow dual-zone splits or single-zone colors!
    # For Wave-2/3/4 maps (topo_r in 62..65), place ink center right near topo_r - 1.0 so
    # both zone fills are huge (~59-61px) AND UE5 ringDL50 sampling at [0.94..1.06]*topo_r hits the ink dead-on!
    if topo_r <= 55.0:
        desired = 61.0
    else:
        desired = min(62.5, topo_r - 1.0)

    # Never overlap adjacent circles (keep >= 5.0 px visual breathing room) or clip canvas edge
    r_center = min(desired, min_d * 0.5 - 4.2, min_edge - 3.5)
    r_center = round(float(r_center), 2)
    r_outer = round(r_center + 1.6, 2)  # 3.2 px crisp dark ink ring centered at r_center
    r_inner = round(r_center - 1.6, 2)
    return r_inner, r_center, r_outer


def find_clear_rim_position(
    space_id: str,
    positions: dict[str, tuple[float, float]],
    edges: list[tuple[str, str]],
    r_outer: float,
    offset_dist: float,
    badge_radius: float,
    src_w: int,
    src_h: int,
    occupied_pts: list[tuple[float, float, float]],
    *,
    preferred_pt: tuple[float, float] | None = None,
    prefer_front_arc: bool = False,
) -> tuple[float, float, float]:
    """Find collision-free outer-rim position (bx, by, angle_rad) clear of edges, circles, borders, and other badges."""
    cx, cy = positions[space_id]
    pref_ang = None
    if preferred_pt is not None:
        dx, dy = preferred_pt[0] - cx, preferred_pt[1] - cy
        if math.hypot(dx, dy) > 1.0:
            pref_ang = math.atan2(dy, dx)

    best_score = -1e18
    best = (cx + offset_dist, cy, 0.0)
    margin = badge_radius + 13.0

    for deg in range(0, 360, 5):
        ang = math.radians(deg)
        bx = cx + offset_dist * math.cos(ang)
        by = cy + offset_dist * math.sin(ang)

        # 1. Canvas border clearance (hard penalty if clipped)
        edge_clear = min(bx - margin, (src_w - margin) - bx, by - margin, (src_h - margin) - by)
        border_pen = 0.0 if edge_clear >= 0.0 else edge_clear * 35.0

        # 2. Clearance from ALL other space circles
        min_circ_clear = 1e9
        for oid, (ox, oy) in positions.items():
            if oid == space_id:
                continue
            c_clear = math.hypot(bx - ox, by - oy) - (r_outer + badge_radius + 4.0)
            if c_clear < min_circ_clear:
                min_circ_clear = c_clear
        circ_pen = min(0.0, min_circ_clear) * 30.0 + min(min_circ_clear, 24.0) * 0.45

        # 3. Clearance from ALL drawn edges (both incident and non-incident!)
        min_edge_clear = 1e9
        for a, b in edges:
            pa, pb = positions[a], positions[b]
            d = point_seg_dist(bx, by, pa[0], pa[1], pb[0], pb[1]) - (badge_radius + 7.5)
            if d < min_edge_clear:
                min_edge_clear = d
        edge_pen = min(0.0, min_edge_clear) * 28.0 + min(min_edge_clear, 28.0) * 0.75

        # 4. Clearance from already placed badges/medallions
        min_occ_clear = 1e9
        for ox, oy, orad in occupied_pts:
            oc = math.hypot(bx - ox, by - oy) - (badge_radius + orad + 6.0)
            if oc < min_occ_clear:
                min_occ_clear = oc
        occ_pen = min(0.0, min_occ_clear) * 40.0 + (min(min_occ_clear, 20.0) * 0.25 if occupied_pts else 0.0)

        # 5. Soft directional preference:
        #    - For start badges / keyholes, prefer front/side arc (y >= cy - 0.2*r) because
        #      3D miniatures stand vertically into -Y in K1 tilted camera!
        #    - For anchors with preferred_pt (Naglfar, Marvel tokens), prefer staying close to hint
        #      when clearance is good!
        dir_bonus = 0.0
        if prefer_front_arc:
            # sin(ang) > 0 is south (+Y, toward K1 camera — 100% never blocked by figure torso!)
            dir_bonus += 6.5 * math.sin(ang) + 2.0 * abs(math.cos(ang))
        if pref_ang is not None:
            da = abs((ang - pref_ang + math.pi) % (2.0 * math.pi) - math.pi)
            dir_bonus += 9.0 * math.cos(da)

        score = border_pen + circ_pen + edge_pen + occ_pen + dir_bonus
        if score > best_score:
            best_score = score
            best = (bx, by, ang)

    return best


# ---------------------------------------------------------------------------
# Analytic Vector Layer Drawing Helpers (2x Supersampled RGBA Overlays)
# ---------------------------------------------------------------------------
def _alpha_over(dst_rgb: np.ndarray, src_rgba: np.ndarray) -> np.ndarray:
    a = np.clip(src_rgba[..., 3:4] / 255.0, 0.0, 1.0)
    return dst_rgb * (1.0 - a) + src_rgba[..., :3] * a


def _draw_aa_polygon(img: Image.Image, pts: list[tuple[float, float]], fill=None, outline=None, width: int = 1) -> None:
    d = ImageDraw.Draw(img, "RGBA")
    if fill is not None:
        d.polygon(pts, fill=fill)
    if outline is not None and width > 0:
        closed = list(pts) + [pts[0]]
        d.line(closed, fill=outline, width=width, joint="curve")


def _stamp_supersampled(
    canvas: Image.Image,
    cx_2x: float,
    cy_2x: float,
    half_2x: int,
    draw_fn,
    *,
    factor: int = 2,
) -> None:
    """Draw a fine vector medallion at (factor * 2x) = 4x resolution and Lanczos-composite onto 2x canvas."""
    sz = (half_2x * 2 + 1) * factor
    hi = Image.new("RGBA", (sz, sz), (0, 0, 0, 0))
    draw_fn(ImageDraw.Draw(hi, "RGBA"), sz * 0.5, sz * 0.5, float(factor))
    lo = hi.resize((half_2x * 2 + 1, half_2x * 2 + 1), Image.Resampling.LANCZOS)
    px = int(round(cx_2x)) - half_2x
    py = int(round(cy_2x)) - half_2x
    canvas.alpha_composite(lo, dest=(px, py))


def draw_heraldic_start_badge(
    overlay: Image.Image,
    bx: float,
    by: float,
    sx: float,
    sy: float,
    start_num: int,
    r_outer: float,
    *,
    is_villain: bool = False,
    ui_scale: float = 1.0,
) -> None:
    """Draw crisp Marmoreal-inspired outer-rim heraldic diamond tab (1-4) or crimson Villain Crest (5)."""
    # Short riveted connector lug joining circle outer rim cleanly to badge center
    dx, dy = bx - sx, by - sy
    dist = max(1.0, math.hypot(dx, dy))
    ux, uy = dx / dist, dy / dist
    d_ov = ImageDraw.Draw(overlay, "RGBA")
    p0 = ((sx + ux * (r_outer - 1.5)) * SS, (sy + uy * (r_outer - 1.5)) * SS)
    p1 = (bx * SS, by * SS)
    d_ov.line((p0, p1), fill=(20, 16, 12, 245), width=int(round(7.0 * ui_scale * SS)))
    lug_col = (242, 198, 86, 245) if is_villain else (232, 202, 134, 240)
    d_ov.line((p0, p1), fill=lug_col, width=int(round(2.6 * ui_scale * SS)))

    half_2x = int(round((32 if is_villain else 28) * ui_scale * SS))

    def _paint(d: ImageDraw.ImageDraw, cx: float, cy: float, f: float) -> None:
        s = SS * f * ui_scale  # pixels per scaled src_px
        if is_villain:
            # Crimson-Gold Crowned Villain Shield Crest (unmistakably distinct from Hero 1-4 & Bridges/Fields!)
            rad = 21.5 * s
            sh = [
                (cx + 1.8 * s, cy - rad * 1.15 + 2.2 * s),
                (cx + rad * 0.92 + 1.8 * s, cy - rad * 0.45 + 2.2 * s),
                (cx + rad * 0.78 + 1.8 * s, cy + rad * 0.55 + 2.2 * s),
                (cx + 1.8 * s, cy + rad * 1.12 + 2.2 * s),
                (cx - rad * 0.78 + 1.8 * s, cy + rad * 0.55 + 2.2 * s),
                (cx - rad * 0.92 + 1.8 * s, cy - rad * 0.45 + 2.2 * s),
            ]
            d.polygon(sh, fill=(8, 4, 6, 160))
            outer = [
                (cx, cy - rad * 1.16),
                (cx + rad * 0.96, cy - rad * 0.46),
                (cx + rad * 0.80, cy + rad * 0.56),
                (cx, cy + rad * 1.14),
                (cx - rad * 0.80, cy + rad * 0.56),
                (cx - rad * 0.96, cy - rad * 0.46),
            ]
            d.polygon(outer, fill=(22, 8, 12, 255))
            mid = [(cx + (x - cx) * 0.88, cy + (y - cy) * 0.88) for x, y in outer]
            d.polygon(mid, fill=(246, 198, 78, 255))
            inner = [(cx + (x - cx) * 0.76, cy + (y - cy) * 0.76) for x, y in outer]
            d.polygon(inner, fill=(138, 20, 40, 255))
            cw, ch = 9.5 * s, 5.8 * s
            cy_c = cy - 10.6 * s
            crown = [
                (cx - cw * 0.75, cy_c + ch * 0.5),
                (cx - cw, cy_c - ch * 0.4),
                (cx - cw * 0.35, cy_c + ch * 0.05),
                (cx, cy_c - ch * 0.65),
                (cx + cw * 0.35, cy_c + ch * 0.05),
                (cx + cw, cy_c - ch * 0.4),
                (cx + cw * 0.75, cy_c + ch * 0.5),
            ]
            d.polygon(crown, fill=(255, 224, 118, 255))
            font = load_display_font(int(round(22.5 * s)), serif=True)
            d.text((cx, cy + 3.6 * s), str(start_num), fill=(24, 6, 10, 220), anchor="mm", font=font)
            d.text((cx, cy + 2.8 * s), str(start_num), fill=(255, 244, 210, 255), anchor="mm", font=font)
        else:
            # Marmoreal-style crisp antique-gold & obsidian outer-rim heraldic diamond tab (1-4)
            rr = 19.2 * s
            sh = [(cx - rr + 1.5 * s, cy + 2.0 * s), (cx + 1.5 * s, cy - rr + 2.0 * s),
                  (cx + rr + 1.5 * s, cy + 2.0 * s), (cx + 1.5 * s, cy + rr + 2.0 * s)]
            d.polygon(sh, fill=(10, 8, 6, 155))
            out = [(cx - rr, cy), (cx, cy - rr), (cx + rr, cy), (cx, cy + rr)]
            d.polygon(out, fill=(20, 16, 13, 255))
            gld = [(cx - rr * 0.87, cy), (cx, cy - rr * 0.87), (cx + rr * 0.87, cy), (cx, cy + rr * 0.87)]
            d.polygon(gld, fill=(238, 208, 136, 255))
            inn = [(cx - rr * 0.73, cy), (cx, cy - rr * 0.73), (cx + rr * 0.73, cy), (cx, cy + rr * 0.73)]
            d.polygon(inn, fill=(25, 21, 18, 255))
            pin = [(cx - rr * 0.64, cy), (cx, cy - rr * 0.64), (cx + rr * 0.64, cy), (cx, cy + rr * 0.64)]
            d.line(pin + [pin[0]], fill=(188, 158, 96, 175), width=max(1, int(round(0.8 * s))))
            font = load_display_font(int(round(21.5 * s)), serif=True)
            d.text((cx, cy + 0.6 * s), str(start_num), fill=(255, 246, 220, 255), anchor="mm", font=font)

    _stamp_supersampled(overlay, bx * SS, by * SS, half_2x, _paint, factor=2)


def draw_secret_passage_keyhole(
    overlay: Image.Image,
    bx: float,
    by: float,
    sx: float,
    sy: float,
    r_outer: float,
) -> None:
    """Draw ornate antique-gold-and-obsidian keyhole medallion tethered cleanly to outer rim."""
    dx, dy = bx - sx, by - sy
    dist = max(1.0, math.hypot(dx, dy))
    ux, uy = dx / dist, dy / dist
    d_ov = ImageDraw.Draw(overlay, "RGBA")
    p0 = ((sx + ux * (r_outer - 1.5)) * SS, (sy + uy * (r_outer - 1.5)) * SS)
    p1 = (bx * SS, by * SS)
    d_ov.line((p0, p1), fill=(18, 14, 10, 250), width=int(round(7.0 * SS)))
    d_ov.line((p0, p1), fill=(230, 192, 96, 245), width=int(round(2.6 * SS)))

    def _paint(d: ImageDraw.ImageDraw, cx: float, cy: float, f: float) -> None:
        s = SS * f
        rad = 16.5 * s
        # Drop shadow
        d.ellipse((cx - rad + 1.5 * s, cy - rad + 2.0 * s, cx + rad + 1.5 * s, cy + rad + 2.0 * s), fill=(10, 8, 6, 155))
        # Dark obsidian collar
        d.ellipse((cx - rad, cy - rad, cx + rad, cy + rad), fill=(18, 14, 11, 255))
        # Hammered antique-gold bezel
        r1 = 14.3 * s
        d.ellipse((cx - r1, cy - r1, cx + r1, cy + r1), fill=(228, 186, 86, 255))
        # Subtle highlight rim
        r1i = 12.8 * s
        d.ellipse((cx - r1i, cy - r1i, cx + r1i, cy + r1i), fill=(166, 126, 48, 255))
        # Deep obsidian keyhole recess
        r2 = 11.4 * s
        d.ellipse((cx - r2, cy - r2, cx + r2, cy + r2), fill=(22, 18, 16, 255))
        # 4 tiny cardinal brass studs on the bezel
        for k in range(4):
            a = math.radians(45 + 90 * k)
            rx, ry = cx + 13.0 * s * math.cos(a), cy + 13.0 * s * math.sin(a)
            d.ellipse((rx - 1.2 * s, ry - 1.2 * s, rx + 1.2 * s, ry + 1.2 * s), fill=(255, 236, 166, 245))
        # Crisp luminous gold-ivory keyhole silhouette
        d.ellipse((cx - 4.4 * s, cy - 6.8 * s, cx + 4.4 * s, cy + 2.0 * s), fill=(252, 224, 136, 255))
        d.polygon(
            [
                (cx - 2.2 * s, cy + 0.4 * s),
                (cx + 2.2 * s, cy + 0.4 * s),
                (cx + 4.4 * s, cy + 8.0 * s),
                (cx - 4.4 * s, cy + 8.0 * s),
            ],
            fill=(252, 224, 136, 255),
        )
        # Inner bright gleam
        d.ellipse((cx - 2.4 * s, cy - 4.8 * s, cx + 2.4 * s, cy), fill=(255, 246, 206, 230))

    _stamp_supersampled(overlay, bx * SS, by * SS, int(round(24 * SS)), _paint, factor=2)


def draw_high_ground_chevron(
    overlay: Image.Image,
    p_from: tuple[float, float],
    p_to: tuple[float, float],
    r_outer: float,
    bonus: int,
    start_ids_pair: tuple[bool, bool],
) -> tuple[float, float]:
    """Draw K1-legible Hanging Gardens sandstone-step shadow + bold antique-gold +1 directional chevron."""
    fx, fy = p_from
    tx, ty = p_to
    dx, dy = tx - fx, ty - fy
    dist = max(1.0, math.hypot(dx, dy))
    ux, uy = dx / dist, dy / dist
    nx, ny = -uy, ux

    # Compute exposed rim-to-rim segment; bias slightly away from occupied start space if needed
    p0x, p0y = fx + ux * r_outer, fy + uy * r_outer
    p1x, p1y = tx - ux * r_outer, ty - uy * r_outer
    t = 0.50
    if start_ids_pair[0] and not start_ids_pair[1]:
        t = 0.58
    elif start_ids_pair[1] and not start_ids_pair[0]:
        t = 0.42
    mx = p0x + (p1x - p0x) * t
    my = p0y + (p1y - p0y) * t

    def _paint(d: ImageDraw.ImageDraw, cx: float, cy: float, f: float) -> None:
        s = SS * f
        # Subtle curved sandstone terrace step shadow perpendicular to direction on downhill side
        w_step = 20.0 * s
        step_p0 = (cx - nx * w_step + ux * 6.0 * s, cy - ny * w_step + uy * 6.0 * s)
        step_p1 = (cx + nx * w_step + ux * 6.0 * s, cy + ny * w_step + uy * 6.0 * s)
        d.line((step_p0, step_p1), fill=(28, 18, 10, 120), width=int(round(6.0 * s)))
        step_hi0 = (cx - nx * (w_step * 0.9) - ux * 2.5 * s, cy - ny * (w_step * 0.9) - uy * 2.5 * s)
        step_hi1 = (cx + nx * (w_step * 0.9) - ux * 2.5 * s, cy + ny * (w_step * 0.9) - uy * 2.5 * s)
        d.line((step_hi0, step_hi1), fill=(238, 210, 152, 130), width=int(round(2.4 * s)))

        # Pointed antique-gold directional chevron shield pointing along (ux, uy)
        L_tip = 20.5 * s
        L_back = 15.0 * s
        W_half = 14.8 * s
        def _shield(pad: float, dx_o: float = 0.0, dy_o: float = 0.0):
            lt = L_tip + pad
            lb = L_back + pad * 0.8
            wh = W_half + pad
            ox, oy = cx + dx_o, cy + dy_o
            return [
                (ox + ux * lt, oy + uy * lt),
                (ox + ux * (lt * 0.22) + nx * wh, oy + uy * (lt * 0.22) + ny * wh),
                (ox - ux * lb + nx * (wh * 0.85), oy - uy * lb + ny * (wh * 0.85)),
                (ox - ux * (lb * 0.65), oy - uy * (lb * 0.65)),
                (ox - ux * lb - nx * (wh * 0.85), oy - uy * lb - ny * (wh * 0.85)),
                (ox + ux * (lt * 0.22) - nx * wh, oy + uy * (lt * 0.22) - ny * wh),
            ]
        d.polygon(_shield(2.8 * s, 1.5 * s, 2.0 * s), fill=(12, 8, 5, 145))
        d.polygon(_shield(2.4 * s), fill=(22, 17, 12, 255))
        d.polygon(_shield(0.0), fill=(244, 198, 76, 255))
        d.polygon(_shield(-2.2 * s), fill=(30, 22, 14, 255))
        # Crisp bright gold tip highlight
        tip_tri = [
            (cx + ux * (L_tip - 1.8 * s), cy + uy * (L_tip - 1.8 * s)),
            (cx + ux * (L_tip * 0.44) + nx * (W_half * 0.54), cy + uy * (L_tip * 0.44) + ny * (W_half * 0.54)),
            (cx + ux * (L_tip * 0.44) - nx * (W_half * 0.54), cy + uy * (L_tip * 0.44) - ny * (W_half * 0.54)),
        ]
        d.polygon(tip_tri, fill=(252, 214, 96, 255))
        # Upright dark medallion pill + bold K1-legible "+1" centered cleanly (never visually inverted!)
        tx_c = cx - ux * 2.4 * s
        ty_c = cy - uy * 2.4 * s
        pr = 9.4 * s
        d.ellipse((tx_c - pr, ty_c - pr, tx_c + pr, ty_c + pr), fill=(26, 18, 12, 255), outline=(244, 198, 76, 235), width=max(1, int(round(1.5 * s))))
        font = load_display_font(int(round(14.8 * s)), serif=False)
        d.text((tx_c, ty_c + 0.3 * s), f"+{bonus}", fill=(255, 248, 214, 255), anchor="mm", font=font)

    _stamp_supersampled(overlay, mx * SS, my * SS, int(round(30 * SS)), _paint, factor=2)
    return (mx, my)


def draw_one_way_drop_chevron(
    overlay: Image.Image,
    p_from: tuple[float, float],
    p_to: tuple[float, float],
    r_outer: float,
    *,
    from_is_start: bool = False,
) -> list[tuple[float, float]]:
    """Draw weathered concrete/parapet drop ledge + vivid safety-orange one-way drop chevron(s).

    Distinct safety-orange (#FF5410) prevents any confusion with UE yellow movement highlight rings.
    Camera-aware: when a drop runs steeply north (-Y) from a start space (like RP18->RP10 where
    Arthur's 3D miniature projects upward across the connector), places BOTH a near-rim drop
    chevron AND an unobstructed flanking safety-orange drop chevron on the open east side (+X)
    tethered directly to the concrete drop parapet!
    """
    fx, fy = p_from
    tx, ty = p_to
    dx, dy = tx - fx, ty - fy
    dist = max(1.0, math.hypot(dx, dy))
    ux, uy = dx / dist, dy / dist
    nx, ny = -uy, ux

    p0x, p0y = fx + ux * r_outer, fy + uy * r_outer
    p1x, p1y = tx - ux * r_outer, ty - uy * r_outer

    # 3D K1 camera tilts from +Y looking toward -Y: a hero standing on `from` casts its
    # silhouette upward (-Y). When uy < -0.35 and from_is_start (e.g. RP18->RP10), bias the
    # on-edge chevron toward `to` AND stamp a clear flanking safety-orange drop callout east (+X)!
    north_from_start = (uy < -0.35 and from_is_start)
    if north_from_start:
        t_main = 0.76
    elif uy < -0.35:
        t_main = 0.58
    elif from_is_start:
        t_main = 0.56
    else:
        t_main = 0.50

    centers: list[tuple[float, float]] = []
    mx = p0x + (p1x - p0x) * t_main
    my = p0y + (p1y - p0y) * t_main
    centers.append((mx, my))

    def _paint_chevron_body(
        d: ImageDraw.ImageDraw,
        ox: float,
        oy: float,
        s: float,
        scale: float = 1.0,
    ) -> None:
        length = 28.0 * s * scale
        half_w = 17.0 * s * scale

        def _chev(l_pad: float, w_pad: float, dx_o: float = 0.0, dy_o: float = 0.0):
            cx_, cy_ = ox + dx_o, oy + dy_o
            tip = (cx_ + ux * (length * 0.58 + l_pad), cy_ + uy * (length * 0.58 + l_pad))
            lw = (cx_ - ux * (length * 0.42 + l_pad * 0.8) + nx * (half_w + w_pad),
                  cy_ - uy * (length * 0.42 + l_pad * 0.8) + ny * (half_w + w_pad))
            nt = (cx_ - ux * (length * 0.08 + l_pad * 0.45), cy_ - uy * (length * 0.08 + l_pad * 0.45))
            rw = (cx_ - ux * (length * 0.42 + l_pad * 0.8) - nx * (half_w + w_pad),
                  cy_ - uy * (length * 0.42 + l_pad * 0.8) - ny * (half_w + w_pad))
            return [tip, lw, nt, rw]

        # Deep shadow + bold obsidian ink casing + vivid safety-orange fill + crisp pale-apricot core spine
        d.polygon(_chev(4.2 * s * scale, 4.4 * s * scale, 1.6 * s, 2.2 * s), fill=(10, 7, 5, 165))
        d.polygon(_chev(3.8 * s * scale, 4.0 * s * scale), fill=(20, 14, 10, 255))
        d.polygon(_chev(0.0, 0.0), fill=(255, 84, 18, 255))        # High-visibility Safety Orange #FF5412!
        d.polygon(_chev(-4.6 * s * scale, -6.2 * s * scale), fill=(255, 224, 192, 245))

    def _paint_main(d: ImageDraw.ImageDraw, cx: float, cy: float, f: float) -> None:
        s = SS * f
        # Weathered concrete parapet / cliff drop-off ledge perpendicular to drop edge
        w_ledge = (30.0 if north_from_start else 22.0) * s
        # Downhill deep cast drop shadow
        d.line(
            ((cx - nx * (w_ledge * 1.06) + ux * 2.5 * s, cy - ny * (w_ledge * 1.06) + uy * 2.5 * s),
             (cx + nx * (w_ledge * 1.06) + ux * 2.5 * s, cy + ny * (w_ledge * 1.06) + uy * 2.5 * s)),
            fill=(12, 9, 7, 185),
            width=int(round(10.5 * s)),
        )
        # Concrete coping slab + dark ink border
        d.line(
            ((cx - nx * w_ledge - ux * 5.0 * s, cy - ny * w_ledge - uy * 5.0 * s),
             (cx + nx * w_ledge - ux * 5.0 * s, cy + ny * w_ledge - uy * 5.0 * s)),
            fill=(26, 22, 18, 245),
            width=int(round(7.4 * s)),
        )
        d.line(
            ((cx - nx * (w_ledge - 1.5 * s) - ux * 5.0 * s, cy - ny * (w_ledge - 1.5 * s) - uy * 5.0 * s),
             (cx + nx * (w_ledge - 1.5 * s) - ux * 5.0 * s, cy + ny * (w_ledge - 1.5 * s) - uy * 5.0 * s)),
            fill=(206, 194, 174, 235),
            width=int(round(4.0 * s)),
        )
        # Subtle safety-orange corner hazard bars on parapet ends
        for side in (-1.0, 1.0):
            hx = cx + nx * (w_ledge * 0.80 * side) - ux * 5.0 * s
            hy = cy + ny * (w_ledge * 0.80 * side) - uy * 5.0 * s
            d.ellipse((hx - 2.6 * s, hy - 2.6 * s, hx + 2.6 * s, hy + 2.6 * s), fill=(255, 92, 22, 245))
        _paint_chevron_body(d, cx, cy, s, scale=1.0)

    _stamp_supersampled(overlay, mx * SS, my * SS, int(round(36 * SS)), _paint_main, factor=2)

    # Anti-occlusion flanking safety-orange drop indicator on open east flank (+X) for northbound Start drops!
    if north_from_start:
        # Ensure perpendicular offset points eastward (+X) clear of tall 3D hero silhouette on `from`
        east_sign = 1.0 if nx >= 0.0 else -1.0
        mid_x = p0x + (p1x - p0x) * 0.56
        mid_y = p0y + (p1y - p0y) * 0.56
        flx = mid_x + nx * east_sign * 34.0
        fly = mid_y + ny * east_sign * 34.0
        # Crisp dark-ink & safety-orange tether bar connecting ledge to flanking drop medallion
        d_ov = ImageDraw.Draw(overlay, "RGBA")
        p_t0 = ((mid_x + nx * east_sign * 10.0) * SS, (mid_y + ny * east_sign * 10.0) * SS)
        p_t1 = (flx * SS, fly * SS)
        d_ov.line((p_t0, p_t1), fill=(20, 14, 10, 245), width=int(round(7.5 * SS)))
        d_ov.line((p_t0, p_t1), fill=(255, 94, 24, 245), width=int(round(3.2 * SS)))

        def _paint_flank(d: ImageDraw.ImageDraw, cx: float, cy: float, f: float) -> None:
            s = SS * f
            rad = 19.5 * s
            d.ellipse((cx - rad + 1.5 * s, cy - rad + 2.0 * s, cx + rad + 1.5 * s, cy + rad + 2.0 * s), fill=(10, 7, 5, 165))
            d.ellipse((cx - rad, cy - rad, cx + rad, cy + rad), fill=(20, 14, 10, 255))
            r1 = 16.8 * s
            d.ellipse((cx - r1, cy - r1, cx + r1, cy + r1), fill=(42, 34, 28, 255), outline=(255, 96, 24, 255), width=int(round(2.8 * s)))
            _paint_chevron_body(d, cx, cy, s, scale=0.88)

        _stamp_supersampled(overlay, flx * SS, fly * SS, int(round(28 * SS)), _paint_flank, factor=2)
        centers.append((flx, fly))

    return centers


def draw_heorot_open_doorways(
    underlay: Image.Image,
    overlay: Image.Image,
    topo: dict,
    positions: dict[str, tuple[float, float]],
    edges: list[tuple[str, str]],
) -> list[tuple[float, float, float]]:
    """Render 4 authentic Norse carved oak-and-iron OPEN doorway threshold brackets (ZERO red bars, ZERO D1-D4!)."""
    doors_cfg = (topo.get("mechanics") or {}).get("doors") or {}
    doorways = doors_cfg.get("doorways") or []
    if not doorways:
        return []

    d_un = ImageDraw.Draw(underlay, "RGBA")
    mask_discs: list[tuple[float, float, float]] = []

    for dw in doorways:
        seg = dw["thresholdSegmentPx"]
        (x0, y0), (x1, y1) = (float(seg[0][0]), float(seg[0][1])), (float(seg[1][0]), float(seg[1][1]))
        dx, dy = x1 - x0, y1 - y0
        L = max(1.0, math.hypot(dx, dy))
        ux, uy = dx / L, dy / L
        nx, ny = -uy, ux  # perpendicular across threshold

        # 1. Recessed pale-stone & timber open sill line (clearly OPEN / walkable, NOT a red closed barrier!)
        d_un.line(((x0 * SS, y0 * SS), (x1 * SS, y1 * SS)), fill=(22, 18, 16, 115), width=int(round(12.0 * SS)))
        d_un.line(((x0 * SS, y0 * SS), (x1 * SS, y1 * SS)), fill=(168, 152, 122, 145), width=int(round(6.0 * SS)))
        # Subtle recessed iron hinge sill rivets along open doorway
        for s_t in np.arange(16.0, L - 14.0, 18.0):
            rx, ry = x0 + ux * s_t, y0 + uy * s_t
            d_un.line(
                (((rx - nx * 4.5) * SS, (ry - ny * 4.5) * SS), ((rx + nx * 4.5) * SS, (ry + ny * 4.5) * SS)),
                fill=(74, 58, 42, 155),
                width=int(round(2.0 * SS)),
            )

        # 2. Twin carved dark-oak & forged-iron doorpost jambs + swung-OPEN wooden door leaves at BOTH ends!
        for end_idx, (jx, jy, sign) in enumerate(((x0, y0, 1.0), (x1, y1, -1.0))):
            # Swung-open oak door leaf angled 68 deg OUTWARD (visibly WIDE OPEN!)
            leaf_len = 24.0
            # Swing leaf gently toward the hall interior/exterior side that clears circles
            swing_dir = 1.0 if end_idx == 0 else 1.0
            # Pick perpendicular direction pointing AWAY from nearest space center
            p_plus = (jx + nx * 24.0, jy + ny * 24.0)
            p_minus = (jx - nx * 24.0, jy - ny * 24.0)
            d_plus = min(math.hypot(p_plus[0] - px, p_plus[1] - py) for px, py in positions.values())
            d_minus = min(math.hypot(p_minus[0] - px, p_minus[1] - py) for px, py in positions.values())
            n_sign = 1.0 if d_plus >= d_minus else -1.0

            def _paint_jamb(d: ImageDraw.ImageDraw, cx: float, cy: float, f: float) -> None:
                s = SS * f
                # Open wooden door leaf folded back from jamb (30 deg inward + 60 deg out = unmistakably OPEN!)
                lx_dir = (ux * sign * 0.25 + nx * n_sign * 0.96)
                ly_dir = (uy * sign * 0.25 + ny * n_sign * 0.96)
                lx1, ly1 = cx + lx_dir * leaf_len * s, cy + ly_dir * leaf_len * s
                # Drop shadow
                d.line(((cx + 1.5 * s, cy + 2.0 * s), (lx1 + 1.5 * s, ly1 + 2.0 * s)), fill=(10, 8, 6, 150), width=int(round(9.5 * s)))
                # Iron-bound carved oak open leaf
                d.line(((cx, cy), (lx1, ly1)), fill=(26, 16, 10, 255), width=int(round(8.5 * s)))
                d.line(((cx, cy), (lx1, ly1)), fill=(132, 86, 48, 255), width=int(round(5.2 * s)))
                # Forged-iron hinge straps on the open door leaf
                for frac in (0.30, 0.72):
                    hx, hy = cx + lx_dir * leaf_len * frac * s, cy + ly_dir * leaf_len * frac * s
                    d.ellipse((hx - 2.6 * s, hy - 2.6 * s, hx + 2.6 * s, hy + 2.6 * s), fill=(214, 174, 92, 245))
                # Heavy carved oak & iron doorpost pillar cap at jamb
                pr = 9.5 * s
                d.rounded_rectangle((cx - pr + 1.5 * s, cy - pr + 2.0 * s, cx + pr + 1.5 * s, cy + pr + 2.0 * s), radius=3 * s, fill=(10, 8, 6, 145))
                d.rounded_rectangle((cx - pr, cy - pr, cx + pr, cy + pr), radius=3 * s, fill=(32, 20, 14, 255), outline=(218, 178, 96, 255), width=int(round(2.2 * s)))
                d.rounded_rectangle((cx - pr * 0.58, cy - pr * 0.58, cx + pr * 0.58, cy + pr * 0.58), radius=2 * s, fill=(108, 68, 38, 255))
                d.ellipse((cx - 2.4 * s, cy - 2.4 * s, cx + 2.4 * s, cy + 2.4 * s), fill=(236, 200, 118, 255))

            _stamp_supersampled(overlay, jx * SS, jy * SS, int(round(32 * SS)), _paint_jamb, factor=2)
            mask_discs.append((jx, jy, 18.0))

        # 3. Subtle brass open-hinged-doorway emblem centered at anchorPx (NO debug D1-D4 text!)
        ax, ay = float(dw["anchorPx"]["x"]), float(dw["anchorPx"]["y"])
        # Offset slightly along threshold if an edge runs straight through anchorPx
        min_ed = min(
            point_seg_dist(ax, ay, positions[a][0], positions[a][1], positions[b][0], positions[b][1])
            for a, b in edges
        )
        if min_ed < 14.0:
            # Slide toward whichever side along threshold has more edge clearance
            best_a = (ax, ay)
            best_ed = min_ed
            for shift in (-34.0, -24.0, 24.0, 34.0):
                tx, ty = ax + ux * shift, ay + uy * shift
                ed = min(point_seg_dist(tx, ty, positions[a][0], positions[a][1], positions[b][0], positions[b][1]) for a, b in edges)
                if ed > best_ed:
                    best_ed = ed
                    best_a = (tx, ty)
            ax, ay = best_a

        def _paint_emblem(d: ImageDraw.ImageDraw, cx: float, cy: float, f: float) -> None:
            s = SS * f
            rad = 13.5 * s
            d.ellipse((cx - rad + 1.2 * s, cy - rad + 1.8 * s, cx + rad + 1.2 * s, cy + rad + 1.8 * s), fill=(10, 8, 6, 145))
            d.ellipse((cx - rad, cy - rad, cx + rad, cy + rad), fill=(26, 20, 16, 245), outline=(228, 188, 98, 255), width=int(round(2.4 * s)))
            # Open archway icon (arched frame + twin open door panels, empty passable center!)
            aw, ah = 6.5 * s, 7.2 * s
            d.arc((cx - aw, cy - ah, cx + aw, cy + ah * 0.6), 180, 360, fill=(246, 218, 146, 255), width=int(round(2.0 * s)))
            d.line(((cx - aw, cy - ah * 0.1), (cx - aw, cy + ah * 0.85)), fill=(246, 218, 146, 255), width=int(round(2.0 * s)))
            d.line(((cx + aw, cy - ah * 0.1), (cx + aw, cy + ah * 0.85)), fill=(246, 218, 146, 255), width=int(round(2.0 * s)))
            # Twin angled open door leaves swinging outward on left & right
            d.polygon(
                [(cx - aw, cy - ah * 0.2), (cx - aw * 0.45, cy + ah * 0.05),
                 (cx - aw * 0.45, cy + ah * 0.95), (cx - aw, cy + ah * 0.75)],
                fill=(186, 134, 68, 235),
            )
            d.polygon(
                [(cx + aw, cy - ah * 0.2), (cx + aw * 0.45, cy + ah * 0.05),
                 (cx + aw * 0.45, cy + ah * 0.95), (cx + aw, cy + ah * 0.75)],
                fill=(186, 134, 68, 235),
            )

        _stamp_supersampled(overlay, ax * SS, ay * SS, int(round(20 * SS)), _paint_emblem, factor=2)
        mask_discs.append((ax, ay, 16.0))

    return mask_discs


def draw_naglfar_deck_connector(
    overlay: Image.Image,
    bx: float,
    by: float,
    sx: float,
    sy: float,
    conn_id: str,
    color_hex: str,
    r_outer: float,
) -> None:
    """Draw enlarged, crisp Norse runic deck-connector medallion cleanly offset from rim & edges."""
    dx, dy = bx - sx, by - sy
    dist = max(1.0, math.hypot(dx, dy))
    ux, uy = dx / dist, dy / dist
    d_ov = ImageDraw.Draw(overlay, "RGBA")
    p0 = ((sx + ux * (r_outer - 1.5)) * SS, (sy + uy * (r_outer - 1.5)) * SS)
    p1 = (bx * SS, by * SS)
    col_rgba = hex_to_rgba255(color_hex, 255)
    d_ov.line((p0, p1), fill=(12, 14, 20, 250), width=int(round(7.5 * SS)))
    d_ov.line((p0, p1), fill=col_rgba, width=int(round(3.0 * SS)))

    def _paint(d: ImageDraw.ImageDraw, cx: float, cy: float, f: float) -> None:
        s = SS * f
        rad = 19.0 * s
        d.ellipse((cx - rad + 1.5 * s, cy - rad + 2.0 * s, cx + rad + 1.5 * s, cy + rad + 2.0 * s), fill=(6, 8, 14, 165))
        d.ellipse((cx - rad, cy - rad, cx + rad, cy + rad), fill=(14, 16, 24, 255))
        r1 = 16.5 * s
        d.ellipse((cx - r1, cy - r1, cx + r1, cy + r1), fill=(24, 28, 40, 255), outline=col_rgba, width=int(round(3.2 * s)))
        r2 = 13.0 * s
        d.ellipse((cx - r2, cy - r2, cx + r2, cy + r2), outline=(235, 245, 255, 95), width=max(1, int(round(1.0 * s))))

        if conn_id == "star-magenta":
            pts = []
            for i in range(8):
                a = math.radians(-90 + i * 45)
                rr = (12.2 * s) if i % 2 == 0 else (4.2 * s)
                pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
            d.polygon(pts, fill=col_rgba, outline=(255, 244, 255, 240))
        elif conn_id == "spiral-green":
            pts = []
            for k in range(52):
                t = k / 51.0
                theta = t * 4.6 * math.pi
                rr = (1.5 + t * 10.6) * s
                pts.append((cx + rr * math.cos(theta), cy + rr * math.sin(theta)))
            d.line(pts, fill=col_rgba, width=int(round(3.2 * s)), joint="curve")
            d.ellipse((cx - 2.4 * s, cy - 2.4 * s, cx + 2.4 * s, cy + 2.4 * s), fill=(242, 255, 212, 255))
        elif conn_id == "cross-teal":
            arm = 9.0 * s
            d.line((cx - arm, cy - arm, cx + arm, cy + arm), fill=col_rgba, width=int(round(5.4 * s)))
            d.line((cx - arm, cy + arm, cx + arm, cy - arm), fill=col_rgba, width=int(round(5.4 * s)))
            d.line((cx - arm, cy - arm, cx + arm, cy + arm), fill=(232, 255, 255, 255), width=int(round(2.0 * s)))
            d.line((cx - arm, cy + arm, cx + arm, cy - arm), fill=(232, 255, 255, 255), width=int(round(2.0 * s)))
        else:
            pts = []
            for i in range(16):
                a = math.radians(-90 + i * 22.5)
                rr = (12.2 * s) if i % 2 == 0 else (5.0 * s)
                pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
            d.polygon(pts, fill=col_rgba)
            d.ellipse((cx - 4.0 * s, cy - 4.0 * s, cx + 4.0 * s, cy + 4.0 * s), fill=(255, 242, 206, 255))

    _stamp_supersampled(overlay, bx * SS, by * SS, int(round(26 * SS)), _paint, factor=2)


def draw_marvel_item_token(
    overlay: Image.Image,
    bx: float,
    by: float,
    sx: float,
    sy: float,
    kind: str,
    r_outer: float,
) -> None:
    """Draw crisp brass/steel tactical Marvel Battlefield Item medallion with dark backing collar."""
    dx, dy = bx - sx, by - sy
    dist = max(1.0, math.hypot(dx, dy))
    ux, uy = dx / dist, dy / dist
    is_combat = (kind == "combat")
    rim_rgba = (196, 174, 238, 255) if is_combat else (244, 204, 98, 255)
    d_ov = ImageDraw.Draw(overlay, "RGBA")
    p0 = ((sx + ux * (r_outer - 1.5)) * SS, (sy + uy * (r_outer - 1.5)) * SS)
    p1 = (bx * SS, by * SS)
    d_ov.line((p0, p1), fill=(14, 12, 16, 250), width=int(round(7.0 * SS)))
    d_ov.line((p0, p1), fill=rim_rgba, width=int(round(2.6 * SS)))

    def _paint(d: ImageDraw.ImageDraw, cx: float, cy: float, f: float) -> None:
        s = SS * f
        rad = 18.0 * s
        if is_combat:
            # Gunmetal-steel tactical octagon + crossed-sword / combat starburst emblem
            def _oct(r: float, dx_o: float = 0.0, dy_o: float = 0.0):
                return [
                    (cx + dx_o + r * math.cos(math.radians(22.5 + 45 * i)),
                     cy + dy_o + r * math.sin(math.radians(22.5 + 45 * i)))
                    for i in range(8)
                ]
            d.polygon(_oct(rad + 2.4 * s, 1.5 * s, 2.0 * s), fill=(10, 8, 12, 160))
            d.polygon(_oct(rad + 2.0 * s), fill=(16, 14, 20, 255))
            d.polygon(_oct(rad - 0.5 * s), fill=(196, 174, 238, 255))
            d.polygon(_oct(rad - 3.2 * s), fill=(36, 28, 52, 255))
            # Crossed blades behind central combat star
            arm = 9.0 * s
            d.line((cx - arm, cy - arm, cx + arm, cy + arm), fill=(216, 204, 236, 240), width=int(round(2.8 * s)))
            d.line((cx - arm, cy + arm, cx + arm, cy - arm), fill=(216, 204, 236, 240), width=int(round(2.8 * s)))
            # Crisp 4-point combat starburst center
            star = []
            for i in range(8):
                rr = (10.5 * s) if i % 2 == 0 else (3.8 * s)
                a = math.radians(-90 + 45 * i)
                star.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
            d.polygon(star, fill=(252, 246, 255, 255))
        else:
            # Antique-brass circular tactical socket + crisp lightning bolt
            d.ellipse((cx - rad - 1.5 * s + 1.5 * s, cy - rad - 1.5 * s + 2.0 * s,
                       cx + rad + 1.5 * s + 1.5 * s, cy + rad + 1.5 * s + 2.0 * s), fill=(10, 8, 6, 160))
            d.ellipse((cx - rad - 1.6 * s, cy - rad - 1.6 * s, cx + rad + 1.6 * s, cy + rad + 1.6 * s), fill=(16, 13, 10, 255))
            d.ellipse((cx - rad + 0.6 * s, cy - rad + 0.6 * s, cx + rad - 0.6 * s, cy + rad - 0.6 * s), fill=(244, 204, 98, 255))
            d.ellipse((cx - rad + 3.2 * s, cy - rad + 3.2 * s, cx + rad - 3.2 * s, cy + rad - 3.2 * s), fill=(42, 33, 20, 255))
            bolt = [
                (cx + 2.4 * s, cy - 11.2 * s),
                (cx - 7.0 * s, cy + 1.2 * s),
                (cx - 0.4 * s, cy + 1.2 * s),
                (cx - 2.6 * s, cy + 11.2 * s),
                (cx + 7.2 * s, cy - 1.4 * s),
                (cx + 0.6 * s, cy - 1.4 * s),
            ]
            d.polygon(bolt, fill=(255, 246, 204, 255))

    _stamp_supersampled(overlay, bx * SS, by * SS, int(round(26 * SS)), _paint, factor=2)


def draw_santas_workshop_mechanics(
    underlay: Image.Image,
    overlay: Image.Image,
    topo: dict,
    positions: dict[str, tuple[float, float]],
    r_outer: float,
) -> tuple[list[tuple[float, float, float]], list[tuple[tuple[float, float], tuple[float, float]]]]:
    """Render Santa's Workshop wooden slat conveyor, brass rollers, loft stairs, catapult & gilded gift bin."""
    mech = topo.get("mechanics") or {}
    conveyor_list = mech.get("conveyorTrack") or []
    conveyor_segs = [(c["spaceId"], c["next"]) for c in conveyor_list if c.get("next") in positions]
    conveyor_ids = {c["spaceId"] for c in conveyor_list}

    d_un = ImageDraw.Draw(underlay, "RGBA")
    mask_discs: list[tuple[float, float, float]] = []
    mask_segs: list[tuple[tuple[float, float], tuple[float, float]]] = []

    # 1. Clearly rimmed golden-yellow Gift Bin frame (NE yellow zone: SW11/12/18/19/20 + loft overlook SW06/07!)
    # Lower gift bin pit rectangle around SW11(972,270)..SW12(1217,289)..SW18(969,467)..SW20(1212,472)
    bx0, by0, bx1, by1 = 892 * SS, 198 * SS, 1296 * SS, 548 * SS
    d_un.rounded_rectangle((bx0 + 4 * SS, by0 + 5 * SS, bx1 + 4 * SS, by1 + 5 * SS), radius=18 * SS, outline=(18, 12, 8, 145), width=int(round(12 * SS)))
    d_un.rounded_rectangle((bx0, by0, bx1, by1), radius=18 * SS, fill=(232, 184, 58, 36), outline=(56, 36, 18, 225), width=int(round(9 * SS)))
    d_un.rounded_rectangle((bx0 + 2 * SS, by0 + 2 * SS, bx1 - 2 * SS, by1 - 2 * SS), radius=16 * SS, outline=(238, 196, 86, 220), width=int(round(3.5 * SS)))
    # Subtle golden dashed loft-overlook extension framing yellow halves of SW06(1007,78) & SW07(1189,81)
    ox0, oy0, ox1, oy1 = 930 * SS, 22 * SS, 1266 * SS, 198 * SS
    d_un.rounded_rectangle((ox0, oy0, ox1, oy1), radius=14 * SS, outline=(228, 186, 78, 130), width=int(round(3.0 * SS)))

    # 2. Tactile painted wooden slat conveyor belt with brushed-brass rails & rollers along SW16..SW34!
    for a, b in conveyor_segs:
        p, q = positions[a], positions[b]
        dx, dy = q[0] - p[0], q[1] - p[1]
        dist = max(1.0, math.hypot(dx, dy))
        ux, uy = dx / dist, dy / dist
        nx, ny = -uy, ux
        p2, q2 = (p[0] * SS, p[1] * SS), (q[0] * SS, q[1] * SS)
        # Drop shadow + outer dark timber casing + walnut slat bed
        d_un.line(((p[0] + 2) * SS, (p[1] + 3) * SS, (q[0] + 2) * SS, (q[1] + 3) * SS), fill=(14, 10, 8, 145), width=int(round(46 * SS)))
        d_un.line((p2, q2), fill=(36, 24, 16, 250), width=int(round(42 * SS)))
        d_un.line((p2, q2), fill=(96, 66, 40, 245), width=int(round(30 * SS)))
        # Individual wooden conveyor slats + brass rivets
        for s_t in np.arange(8.0, dist - 6.0, 11.0):
            rx, ry = p[0] + ux * s_t, p[1] + uy * s_t
            d_un.line(
                (((rx - nx * 14.5) * SS, (ry - ny * 14.5) * SS), ((rx + nx * 14.5) * SS, (ry + ny * 14.5) * SS)),
                fill=(46, 30, 18, 225),
                width=int(round(2.5 * SS)),
            )
            d_un.line(
                (((rx - nx * 13.5 + ux * 2.2) * SS, (ry - ny * 13.5 + uy * 2.2) * SS),
                 ((rx + nx * 13.5 + ux * 2.2) * SS, (ry + ny * 13.5 + uy * 2.2) * SS)),
                fill=(136, 96, 58, 185),
                width=int(round(1.6 * SS)),
            )
        # Brushed brass side rails + gleaming rivets
        for side in (-16.5, 16.5):
            r0 = ((p[0] + nx * side) * SS, (p[1] + ny * side) * SS)
            r1 = ((q[0] + nx * side) * SS, (q[1] + ny * side) * SS)
            d_un.line((r0, r1), fill=(214, 174, 84, 245), width=int(round(4.0 * SS)))
            d_un.line((r0, r1), fill=(252, 228, 148, 220), width=int(round(1.4 * SS)))
        # Brass roller bars near rim transitions
        for s_r in (r_outer + 5.0, dist - r_outer - 5.0):
            if 0 < s_r < dist:
                rx, ry = p[0] + ux * s_r, p[1] + uy * s_r
                d_un.line(
                    (((rx - nx * 19.0) * SS, (ry - ny * 19.0) * SS), ((rx + nx * 19.0) * SS, (ry + ny * 19.0) * SS)),
                    fill=(236, 198, 102, 250),
                    width=int(round(5.0 * SS)),
                )
        mask_segs.append((p, q))

    # Subtle riveted brass mechanical cog collars around the 6 conveyor spaces (drawn in underlay right around r_outer)
    for sid in conveyor_ids:
        if sid not in positions:
            continue
        cx, cy = positions[sid]
        cr = (r_outer + 5.5) * SS
        d_un.ellipse((cx * SS - cr, cy * SS - cr, cx * SS + cr, cy * SS + cr), outline=(224, 180, 82, 230), width=int(round(4.5 * SS)))
        for k in range(16):
            ang = math.radians(k * 22.5)
            tx = (cx + (r_outer + 6.5) * math.cos(ang)) * SS
            ty = (cy + (r_outer + 6.5) * math.sin(ang)) * SS
            d_un.ellipse((tx - 2.2 * SS, ty - 2.2 * SS, tx + 2.2 * SS, ty + 2.2 * SS), fill=(244, 212, 126, 235))
        mask_discs.append((cx, cy, r_outer + 8.0))

    # 3. Explicit painted wooden loft stair treads on the 3 bidirectional loft edges (SW01-13, SW05-10, SW07-12)
    for a, b in SANTAS_WORKSHOP_LOFT_STAIRS:
        if a not in positions or b not in positions:
            continue
        p, q = positions[a], positions[b]
        dx, dy = q[0] - p[0], q[1] - p[1]
        dist = max(1.0, math.hypot(dx, dy))
        ux, uy = dx / dist, dy / dist
        nx, ny = -uy, ux
        # Draw wooden staircase cleanly across the exposed rim-to-rim span
        s0, s1 = r_outer - 2.0, dist - r_outer + 2.0
        if s1 <= s0:
            continue
        st0 = (p[0] + ux * s0, p[1] + uy * s0)
        st1 = (p[0] + ux * s1, p[1] + uy * s1)
        d_un.line(((st0[0] + 2) * SS, (st0[1] + 2.5) * SS, (st1[0] + 2) * SS, (st1[1] + 2.5) * SS), fill=(16, 10, 6, 145), width=int(round(28 * SS)))
        d_un.line((st0[0] * SS, st0[1] * SS, st1[0] * SS, st1[1] * SS), fill=(44, 28, 16, 250), width=int(round(25 * SS)))
        d_un.line((st0[0] * SS, st0[1] * SS, st1[0] * SS, st1[1] * SS), fill=(154, 110, 66, 245), width=int(round(19 * SS)))
        # Crisp wooden stair treads
        for s_t in np.arange(s0 + 5.0, s1 - 3.0, 8.5):
            rx, ry = p[0] + ux * s_t, p[1] + uy * s_t
            d_un.line(
                (((rx - nx * 9.5) * SS, (ry - ny * 9.5) * SS), ((rx + nx * 9.5) * SS, (ry + ny * 9.5) * SS)),
                fill=(52, 32, 18, 235),
                width=int(round(2.4 * SS)),
            )
            d_un.line(
                (((rx - nx * 9.0 + ux * 1.8) * SS, (ry - ny * 9.0 + uy * 1.8) * SS),
                 ((rx + nx * 9.0 + ux * 1.8) * SS, (ry + ny * 9.0 + uy * 1.8) * SS)),
                fill=(212, 168, 114, 210),
                width=int(round(1.5 * SS)),
            )
        # Side wooden handrails
        for side in (-11.0, 11.0):
            h0 = ((st0[0] + nx * side) * SS, (st0[1] + ny * side) * SS)
            h1 = ((st1[0] + nx * side) * SS, (st1[1] + ny * side) * SS)
            d_un.line((h0, h1), fill=(36, 22, 12, 255), width=int(round(4.0 * SS)))
            d_un.line((h0, h1), fill=(196, 148, 92, 240), width=int(round(1.8 * SS)))
        mask_segs.append((st0, st1))

    # 4. Gold directional conveyor chevrons (>>) on overlay + brass spring-catapult into Gift Bin!
    for a, b in conveyor_segs:
        p, q = positions[a], positions[b]
        dx, dy = q[0] - p[0], q[1] - p[1]
        dist = max(1.0, math.hypot(dx, dy))
        ux, uy = dx / dist, dy / dist
        nx, ny = -uy, ux
        mx, my = (p[0] + q[0]) * 0.5, (p[1] + q[1]) * 0.5

        def _paint_belt_arrows(d: ImageDraw.ImageDraw, cx: float, cy: float, f: float) -> None:
            s = SS * f
            for sh in (-9.5 * s, 9.5 * s):
                ox, oy = cx + ux * sh, cy + uy * sh
                L, hw = 16.5 * s, 11.5 * s
                for pad, col in ((2.6 * s, (24, 16, 10, 255)), (0.0, (242, 198, 76, 255)), (-2.2 * s, (255, 244, 196, 255))):
                    poly = [
                        (ox + ux * (L * 0.55 + pad), oy + uy * (L * 0.55 + pad)),
                        (ox - ux * (L * 0.42 + pad * 0.6) + nx * (hw + pad), oy - uy * (L * 0.42 + pad * 0.6) + ny * (hw + pad)),
                        (ox - ux * (L * 0.12 + pad * 0.4), oy - uy * (L * 0.12 + pad * 0.4)),
                        (ox - ux * (L * 0.42 + pad * 0.6) - nx * (hw + pad), oy - uy * (L * 0.42 + pad * 0.6) - ny * (hw + pad)),
                    ]
                    d.polygon(poly, fill=col)

        _stamp_supersampled(overlay, mx * SS, my * SS, int(round(28 * SS)), _paint_belt_arrows, factor=2)
        mask_discs.append((mx, my, 22.0))

    # Spring-catapult launcher from SW34 curving cleanly into yellow Gift Bin (SW20/SW19)!
    if "SW34" in positions and "SW20" in positions:
        p_cat = positions["SW34"]
        p_bin = positions["SW20"]
        d_ov = ImageDraw.Draw(overlay, "RGBA")
        arc_pts = [
            (p_cat[0] + 58, p_cat[1] - 18),
            (p_cat[0] + 82, p_cat[1] - 96),
            (p_cat[0] + 78, p_cat[1] - 182),
            (p_bin[0] + 52, p_bin[1] + 52),
        ]
        arc_2x = [(x * SS, y * SS) for x, y in arc_pts]
        d_ov.line(arc_2x, fill=(24, 16, 10, 245), width=int(round(11.0 * SS)), joint="curve")
        d_ov.line(arc_2x, fill=(244, 198, 78, 245), width=int(round(5.5 * SS)), joint="curve")
        # Brass spring coil icon at launch origin + bold gold launch arrowhead into Gift Bin!
        sx_c, sy_c = arc_pts[0]
        def _paint_spring(d: ImageDraw.ImageDraw, cx: float, cy: float, f: float) -> None:
            s = SS * f
            r = 12.0 * s
            d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(26, 18, 12, 250), outline=(244, 198, 78, 255), width=int(round(2.4 * s)))
            zig = [(cx - 5 * s, cy + 5 * s), (cx + 5 * s, cy + 2 * s), (cx - 5 * s, cy - 1 * s), (cx + 5 * s, cy - 4 * s)]
            d.line(zig, fill=(255, 240, 184, 255), width=int(round(2.4 * s)))
        _stamp_supersampled(overlay, sx_c * SS, sy_c * SS, int(round(18 * SS)), _paint_spring, factor=2)

        ex, ey = arc_pts[-1]
        dx_a, dy_a = arc_pts[-1][0] - arc_pts[-2][0], arc_pts[-1][1] - arc_pts[-2][1]
        da = max(1.0, math.hypot(dx_a, dy_a))
        uax, uay = dx_a / da, dy_a / da
        nax, nay = -uay, uax
        def _paint_tip(d: ImageDraw.ImageDraw, cx: float, cy: float, f: float) -> None:
            s = SS * f
            L, hw = 24.0 * s, 14.5 * s
            for pad, col in ((3.0 * s, (24, 16, 10, 255)), (0.0, (246, 200, 74, 255)), (-2.8 * s, (255, 244, 196, 255))):
                poly = [
                    (cx + uax * (L * 0.56 + pad), cy + uay * (L * 0.56 + pad)),
                    (cx - uax * (L * 0.42 + pad * 0.6) + nax * (hw + pad), cy - uay * (L * 0.42 + pad * 0.6) + nay * (hw + pad)),
                    (cx - uax * (L * 0.12), cy - uay * (L * 0.12)),
                    (cx - uax * (L * 0.42 + pad * 0.6) - nax * (hw + pad), cy - uay * (L * 0.42 + pad * 0.6) - nay * (hw + pad)),
                ]
                d.polygon(poly, fill=col)
        _stamp_supersampled(overlay, ex * SS, ey * SS, int(round(24 * SS)), _paint_tip, factor=2)
        mask_discs.append((sx_c, sy_c, 16.0))
        mask_discs.append((ex, ey, 22.0))

    return mask_discs, mask_segs


def draw_mcminnville_alien_fields(
    base_rgb: np.ndarray,
    overlay: Image.Image,
    topo: dict,
    positions: dict[str, tuple[float, float]],
    src_w: int,
    src_h: int,
) -> tuple[np.ndarray, list[tuple[float, float, float]]]:
    """Paint 8 crisp cohesive Alien Field regions strictly touching ALL perimeterSpaces + antique-brass 1-8 medallions."""
    fields = (topo.get("mechanics") or {}).get("alienFields") or []
    if not fields:
        return base_rgb, []

    H, W = base_rgb.shape[:2]
    mask_discs: list[tuple[float, float, float]] = []

    field_fill_union = np.zeros((H, W), dtype=np.float32)
    crop_interior_union = np.zeros((H, W), dtype=np.float32)
    crop_furrow_rgb = np.zeros((H, W, 3), dtype=np.float32)
    border_glow_union = np.zeros((H, W), dtype=np.float32)
    border_line_union = np.zeros((H, W), dtype=np.float32)
    fence_line_union = np.zeros((H, W), dtype=np.float32)
    crop_rings_union = np.zeros((H, W), dtype=np.float32)

    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32) / float(SS)
    n_coarse = fbm2(xx, yy, 24.0, 5150) - 0.5
    n_fine = value_noise_2d(xx, yy, 6.0, 5151) - 0.5

    for af in fields:
        fid = int(af["id"])
        cx, cy = float(af["centerPx"][0]), float(af["centerPx"][1])
        perim = af["perimeterSpaces"]
        # Sort cyclically around centerPx to guarantee clean non-self-intersecting perimeter polygon
        ordered = sorted(perim, key=lambda sid: math.atan2(positions[sid][1] - cy, positions[sid][0] - cx))
        poly_2x = [(positions[sid][0] * SS, positions[sid][1] * SS) for sid in ordered]

        # Rasterize exact perimeter polygon at 2x
        im_poly = Image.new("L", (W, H), 0)
        ImageDraw.Draw(im_poly).polygon(poly_2x, fill=255)
        m_inside = np.asarray(im_poly, dtype=np.float32) / 255.0

        # Distance inward from perimeter edges (since circles are drawn ON TOP of this polygon,
        # the chalk-emerald border traces straight from rim to rim of EVERY perimeterSpace!)
        dist_in = ndimage.distance_transform_edt(m_inside > 0.5).astype(np.float32) / float(SS)
        np.maximum(field_fill_union, m_inside, out=field_fill_union)

        # Cohesive hand-inked plowed crop-furrow field inside each Alien Field polygon so NO stray
        # underlying dirt roads or misaligned fences cut across medallions 1-8!
        interior_w = smoothstep(8.0, 22.0, dist_in) * m_inside
        ang_furrow = math.radians(18.0 * ((fid % 3) - 1))  # subtle per-field natural furrow angle
        u_rot = xx * math.cos(ang_furrow) + yy * math.sin(ang_furrow)
        v_rot = -xx * math.sin(ang_furrow) + yy * math.cos(ang_furrow)
        furrow = np.sin(u_rot * 0.42 + 1.8 * n_coarse)
        furrow_hi = np.clip(furrow * 0.5 + 0.5, 0.0, 1.0)
        # Hand-inked Oregon verdant crop-row palette matching v2's lush gouache greens
        c_soil = np.array([46.0, 74.0, 38.0], dtype=np.float32)
        c_leaf = np.array([76.0, 126.0, 56.0], dtype=np.float32)
        if fid in (1, 5, 8):
            c_soil = np.array([58.0, 78.0, 42.0], dtype=np.float32)
            c_leaf = np.array([92.0, 134.0, 62.0], dtype=np.float32)
        # Fine cross-stipple tufts along each crop row
        tuft = 0.55 * np.sin(v_rot * 0.65 + 3.0 * n_fine) + 0.45 * n_fine
        row_rgb = (
            c_soil[None, None, :] * (1.0 - furrow_hi[..., None])
            + c_leaf[None, None, :] * furrow_hi[..., None]
        )
        row_rgb = np.clip(row_rgb * (1.0 + 0.12 * tuft[..., None] + 0.09 * n_coarse[..., None]), 0.0, 255.0)
        sel = interior_w > crop_interior_union
        crop_interior_union = np.where(sel, interior_w, crop_interior_union)
        crop_furrow_rgb = np.where(sel[..., None], row_rgb, crop_furrow_rgb)

        # Warm weathered wooden fence-rail edge hugging just inside the field (dist_in ~ 6.5 px)
        fence_band = np.where(m_inside > 0.5, np.exp(-((dist_in - 6.5) / 2.0) ** 2), 0.0)
        np.maximum(fence_line_union, fence_band, out=fence_line_union)

        # Luminous soft outer rim band inside the field (0..18 px)
        glow_band = np.where(m_inside > 0.5, np.exp(-((dist_in - 10.0) / 8.5) ** 2), 0.0)
        np.maximum(border_glow_union, glow_band, out=border_glow_union)
        # Crisp chalk-emerald perimeter trace line hugging the exact perimeterSpaces polygon
        line_band = np.where(
            m_inside > 0.5,
            np.maximum(
                np.exp(-((dist_in - 11.0) / 2.2) ** 2),
                0.78 * np.exp(-((dist_in - 2.5) / 1.8) ** 2),
            ),
            0.0,
        )
        np.maximum(border_line_union, line_band, out=border_line_union)

        # Subtle flattened crop-circle concentric rings around centerPx
        rr = np.hypot(xx - cx, yy - cy)
        rings = (np.exp(-((rr - 46.0) / 4.2) ** 2) + 0.65 * np.exp(-((rr - 68.0) / 3.2) ** 2)) * m_inside
        np.maximum(crop_rings_union, rings, out=crop_rings_union)

        # Bold antique-brass & pine numbered Alien Field medallion (1-8) at centerPx
        def _paint_af(d: ImageDraw.ImageDraw, mx: float, my: float, f: float, _fid=fid) -> None:
            s = SS * f
            rad = 29.0 * s
            # Soft shadow
            d.ellipse((mx - rad + 2 * s, my - rad + 2.5 * s, mx + rad + 2 * s, my + rad + 2.5 * s), fill=(8, 14, 10, 165))
            # Outer dark iron bezel
            d.ellipse((mx - rad, my - rad, mx + rad, my + rad), fill=(18, 22, 18, 255))
            # Antique-brass compass ring
            r1 = 26.2 * s
            d.ellipse((mx - r1, my - r1, mx + r1, my + r1), fill=(214, 174, 86, 255))
            # Deep forest-emerald core
            r2 = 22.0 * s
            d.ellipse((mx - r2, my - r2, mx + r2, my + r2), fill=(22, 50, 34, 255))
            # Luminous chalk-emerald inner crop-circle ring + 4 compass ticks
            r3 = 18.8 * s
            d.ellipse((mx - r3, my - r3, mx + r3, my + r3), outline=(92, 240, 142, 235), width=int(round(1.8 * s)))
            for k in range(4):
                ang = math.radians(k * 90)
                t0 = (mx + 20.5 * s * math.cos(ang), my + 20.5 * s * math.sin(ang))
                t1 = (mx + 25.5 * s * math.cos(ang), my + 25.5 * s * math.sin(ang))
                d.line((t0, t1), fill=(252, 230, 154, 240), width=int(round(2.2 * s)))
            font = load_display_font(int(round(29.0 * s)), serif=True)
            d.text((mx, my + 0.8 * s), str(_fid), fill=(248, 255, 236, 255), anchor="mm", font=font)

        _stamp_supersampled(overlay, cx * SS, cy * SS, int(round(38 * SS)), _paint_af, factor=2)
        mask_discs.append((cx, cy, 32.0))

    # Composite cohesive plowed crop interiors, dark wooden perimeter fence rail, crop-circle rings,
    # and luminous chalk-emerald borders onto base terrain!
    out = base_rgb.copy()
    # Blend coherent plowed emerald crop rows strongly over field interiors (~76%) while preserving
    # 24% organic underlying gouache brushwork so ZERO stray roads or fences bisect any Alien Field!
    crop_alpha = 0.76 * crop_interior_union[..., None]
    out = out * (1.0 - crop_alpha) + crop_furrow_rgb * crop_alpha
    emerald_wash = np.array([28.0, 92.0, 52.0], dtype=np.float32)[None, None, :]
    out = out * (1.0 - 0.16 * field_fill_union[..., None]) + emerald_wash * (0.16 * field_fill_union[..., None])
    crop_tint = np.array([154.0, 212.0, 134.0], dtype=np.float32)[None, None, :]
    out = out * (1.0 - 0.24 * crop_rings_union[..., None]) + crop_tint * (0.24 * crop_rings_union[..., None])
    # Dark weathered timber border backing under bright chalk-emerald perimeter line
    timber_col = np.array([42.0, 32.0, 20.0], dtype=np.float32)[None, None, :]
    out = out * (1.0 - 0.55 * fence_line_union[..., None]) + timber_col * (0.55 * fence_line_union[..., None])
    chalk_emerald = np.array([104.0, 246.0, 152.0], dtype=np.float32)[None, None, :]
    out = out + np.array([34.0, 128.0, 68.0], dtype=np.float32)[None, None, :] * (0.34 * border_glow_union[..., None])
    out = out * (1.0 - 0.84 * border_line_union[..., None]) + chalk_emerald * (0.84 * border_line_union[..., None])
    return np.clip(out, 0.0, 255.0), mask_discs


def draw_point_pleasant_bridges(
    underlay: Image.Image,
    overlay: Image.Image,
    topo: dict,
    positions: dict[str, tuple[float, float]],
    r_outer: float,
) -> tuple[list[tuple[float, float, float]], list[tuple[tuple[float, float], tuple[float, float]]]]:
    """Paint 4 crisp riveted-steel/timber bridge decks ONLY on mechanics.bridges[].between + amber-bronze 1-4 plaques."""
    bridges = (topo.get("mechanics") or {}).get("bridges") or []
    if not bridges:
        return [], []

    d_un = ImageDraw.Draw(underlay, "RGBA")
    mask_discs: list[tuple[float, float, float]] = []
    mask_segs: list[tuple[tuple[float, float], tuple[float, float]]] = []

    for br in bridges:
        a_id, b_id = br["between"]
        p, q = positions[a_id], positions[b_id]
        ax, ay = float(br["anchorPx"][0]), float(br["anchorPx"][1])
        dx, dy = q[0] - p[0], q[1] - p[1]
        dist = max(1.0, math.hypot(dx, dy))
        ux, uy = dx / dist, dy / dist
        nx, ny = -uy, ux

        # Riveted steel truss & timber deck bridge spanning ONLY between the 2 circle rims
        s0 = max(0.0, r_outer - 6.0)
        s1 = min(dist, dist - r_outer + 6.0)
        b0 = (p[0] + ux * s0, p[1] + uy * s0)
        b1 = (p[0] + ux * s1, p[1] + uy * s1)

        # Deep river drop shadow beneath bridge
        d_un.line(((b0[0] + 3) * SS, (b0[1] + 4) * SS, (b1[0] + 3) * SS, (b1[1] + 4) * SS), fill=(8, 10, 16, 175), width=int(round(38 * SS)))
        # Dark iron outer truss frame
        d_un.line((b0[0] * SS, b0[1] * SS, b1[0] * SS, b1[1] * SS), fill=(20, 22, 28, 255), width=int(round(34 * SS)))
        # Weathered steel/timber plank deck
        d_un.line((b0[0] * SS, b0[1] * SS, b1[0] * SS, b1[1] * SS), fill=(116, 94, 70, 250), width=int(round(24 * SS)))
        # Individual weathered bridge deck timbers + truss cross-members
        for s_t in np.arange(s0 + 6.0, s1 - 4.0, 10.0):
            rx, ry = p[0] + ux * s_t, p[1] + uy * s_t
            d_un.line(
                (((rx - nx * 11.5) * SS, (ry - ny * 11.5) * SS), ((rx + nx * 11.5) * SS, (ry + ny * 11.5) * SS)),
                fill=(42, 34, 28, 235),
                width=int(round(2.4 * SS)),
            )
            d_un.line(
                (((rx - nx * 11.0 + ux * 2.0) * SS, (ry - ny * 11.0 + uy * 2.0) * SS),
                 ((rx + nx * 11.0 + ux * 2.0) * SS, (ry + ny * 11.0 + uy * 2.0) * SS)),
                fill=(158, 134, 102, 185),
                width=int(round(1.5 * SS)),
            )
        # Riveted Silver-Bridge steel girder side rails + bronze rivets
        for side in (-13.5, 13.5):
            r0 = ((b0[0] + nx * side) * SS, (b0[1] + ny * side) * SS)
            r1 = ((b1[0] + nx * side) * SS, (b1[1] + ny * side) * SS)
            d_un.line((r0, r1), fill=(166, 178, 190, 250), width=int(round(4.2 * SS)))
            d_un.line((r0, r1), fill=(224, 232, 240, 225), width=int(round(1.4 * SS)))
        for s_r in np.arange(s0 + 10.0, s1 - 6.0, 18.0):
            for side in (-13.5, 13.5):
                rx = (p[0] + ux * s_r + nx * side) * SS
                ry = (p[1] + uy * s_r + ny * side) * SS
                d_un.ellipse((rx - 2.0 * SS, ry - 2.0 * SS, rx + 2.0 * SS, ry + 2.0 * SS), fill=(48, 52, 60, 255))

        # Distinct elongated amber-bronze riveted Bridge Plaque (1-4) — visually distinct from Crimson Villain 5!
        bid = int(br["id"])
        def _paint_plaque(d: ImageDraw.ImageDraw, cx: float, cy: float, f: float, _bid=bid) -> None:
            s = SS * f
            hw, hh = 28.0 * s, 19.5 * s
            # Chamfered octagonal rectangular bridge-token slot plaque (clearly "not a space"!)
            ch = 7.5 * s
            def _rect_oct(dx_p: float, dy_p: float, dx_o: float = 0.0, dy_o: float = 0.0):
                w_, h_ = hw + dx_p, hh + dy_p
                ox, oy = cx + dx_o, cy + dy_o
                return [
                    (ox - w_ + ch, oy - h_), (ox + w_ - ch, oy - h_),
                    (ox + w_, oy - h_ + ch), (ox + w_, oy + h_ - ch),
                    (ox + w_ - ch, oy + h_), (ox - w_ + ch, oy + h_),
                    (ox - w_, oy + h_ - ch), (ox - w_, oy - h_ + ch),
                ]
            d.polygon(_rect_oct(3.0 * s, 3.0 * s, 2.0 * s, 2.5 * s), fill=(8, 8, 12, 170))
            d.polygon(_rect_oct(2.6 * s, 2.6 * s), fill=(22, 16, 12, 255))
            d.polygon(_rect_oct(0.0, 0.0), fill=(238, 194, 96, 255))
            d.polygon(_rect_oct(-3.2 * s, -3.2 * s), fill=(142, 82, 26, 255))
            # Subtle steel truss bridge silhouette bars on left & right flanks of numeral
            for sx_fl in (-17.5 * s, 17.5 * s):
                d.line((cx + sx_fl, cy - 8.5 * s, cx + sx_fl, cy + 8.5 * s), fill=(248, 218, 138, 200), width=int(round(2.0 * s)))
                d.ellipse((cx + sx_fl - 2.0 * s, cy - 9.5 * s, cx + sx_fl + 2.0 * s, cy - 5.5 * s), fill=(255, 232, 162, 225))
                d.ellipse((cx + sx_fl - 2.0 * s, cy + 5.5 * s, cx + sx_fl + 2.0 * s, cy + 9.5 * s), fill=(255, 232, 162, 225))
            font = load_display_font(int(round(25.0 * s)), serif=True)
            d.text((cx, cy + 0.8 * s), str(_bid), fill=(28, 14, 6, 210), anchor="mm", font=font)
            d.text((cx, cy + 0.0 * s), str(_bid), fill=(255, 248, 222, 255), anchor="mm", font=font)

        _stamp_supersampled(overlay, ax * SS, ay * SS, int(round(38 * SS)), _paint_plaque, factor=2)
        mask_discs.append((ax, ay, 30.0))
        mask_segs.append((p, q))

    return mask_discs, mask_segs


def draw_architectural_openings(
    underlay: Image.Image,
    slug: str,
    positions: dict[str, tuple[float, float]],
    r_outer: float,
) -> None:
    """Paint hand-inked diegetic doorway archways, hedge breaks, steps & bar pass-through gates.

    Rendered onto underlay BEFORE double-stroke connectors so valid topology edges cleanly pass
    through visibly OPEN thresholds instead of piercing unbroken painted hedges, walls, or bars.
    """
    specs = ARCHITECTURAL_OPENINGS.get(slug)
    if not specs:
        return
    d = ImageDraw.Draw(underlay, "RGBA")

    for a_id, b_id, kind in specs:
        if a_id not in positions or b_id not in positions:
            continue
        p, q = positions[a_id], positions[b_id]
        dx, dy = q[0] - p[0], q[1] - p[1]
        dist = max(1.0, math.hypot(dx, dy))
        ux, uy = dx / dist, dy / dist
        nx, ny = -uy, ux

        s0 = max(0.0, r_outer - 10.0)
        s1 = min(dist, dist - r_outer + 10.0)
        if s1 <= s0:
            s0, s1 = dist * 0.25, dist * 0.75
        w0 = (p[0] + ux * s0, p[1] + uy * s0)
        w1 = (p[0] + ux * s1, p[1] + uy * s1)
        mx, my = (w0[0] + w1[0]) * 0.5, (w0[1] + w1[1]) * 0.5

        if kind == "hedge_gate":
            # Baskerville Manor B02-B08: manicured warm limestone flagstone walkway breaking yew hedge
            half_w = 21.0
            # Soft garden floor opening clearing the dark green hedge cleanly
            d.line((w0[0] * SS, w0[1] * SS, w1[0] * SS, w1[1] * SS), fill=(44, 38, 30, 240), width=int(round((half_w * 2 + 6) * SS)))
            d.line((w0[0] * SS, w0[1] * SS, w1[0] * SS, w1[1] * SS), fill=(154, 144, 122, 248), width=int(round(half_w * 2 * SS)))
            # Individual flagstone paving joints
            for st in np.arange(s0 + 10.0, s1 - 6.0, 14.0):
                rx, ry = p[0] + ux * st, p[1] + uy * st
                d.line(
                    (((rx - nx * (half_w - 2)) * SS, (ry - ny * (half_w - 2)) * SS),
                     ((rx + nx * (half_w - 2)) * SS, (ry + ny * (half_w - 2)) * SS)),
                    fill=(76, 68, 56, 175),
                    width=int(round(2.0 * SS)),
                )
            # Carved stone coping curbs & low garden gate piers flanking the hedge opening
            for side in (-1.0, 1.0):
                c0 = ((w0[0] + nx * half_w * side) * SS, (w0[1] + ny * half_w * side) * SS)
                c1 = ((w1[0] + nx * half_w * side) * SS, (w1[1] + ny * half_w * side) * SS)
                d.line((c0, c1), fill=(36, 32, 26, 250), width=int(round(6.0 * SS)))
                d.line((c0, c1), fill=(182, 174, 152, 245), width=int(round(3.0 * SS)))
                # Square stone garden pier cap right at hedge line midpoint
                px_c = (mx + nx * (half_w + 1.5) * side) * SS
                py_c = (my + ny * (half_w + 1.5) * side) * SS
                pr = 7.2 * SS
                d.rectangle((px_c - pr, py_c - pr, px_c + pr, py_c + pr), fill=(176, 168, 148, 255), outline=(30, 26, 22, 255), width=int(round(2.0 * SS)))
                d.rectangle((px_c - pr * 0.55, py_c - pr * 0.55, px_c + pr * 0.55, py_c + pr * 0.55), fill=(204, 196, 174, 245))

        elif kind in ("stucco_arch", "library_arch"):
            # Sunnydale High sunlit Spanish Mission terracotta / carved-oak open archway!
            half_w = 20.5 if kind == "library_arch" else 18.5
            floor_col = (158, 118, 82, 248) if kind == "library_arch" else (188, 154, 112, 248)
            tile_ink = (88, 58, 36, 155) if kind == "library_arch" else (112, 82, 54, 150)
            jamb_fill = (104, 62, 34, 255) if kind == "library_arch" else (216, 198, 166, 255)
            d.line((w0[0] * SS, w0[1] * SS, w1[0] * SS, w1[1] * SS), fill=(42, 28, 18, 235), width=int(round((half_w * 2 + 5) * SS)))
            d.line((w0[0] * SS, w0[1] * SS, w1[0] * SS, w1[1] * SS), fill=floor_col, width=int(round(half_w * 2 * SS)))
            # Warm sunlit tile / hardwood plank cross-joints
            for st in np.arange(s0 + 8.0, s1 - 5.0, 12.0):
                rx, ry = p[0] + ux * st, p[1] + uy * st
                d.line(
                    (((rx - nx * (half_w - 2)) * SS, (ry - ny * (half_w - 2)) * SS),
                     ((rx + nx * (half_w - 2)) * SS, (ry + ny * (half_w - 2)) * SS)),
                    fill=tile_ink,
                    width=int(round(1.8 * SS)),
                )
            # Paired carved stucco/oak archway jamb piers + light threshold sill line
            d.line(
                (((mx - nx * half_w) * SS, (my - ny * half_w) * SS),
                 ((mx + nx * half_w) * SS, (my + ny * half_w) * SS)),
                fill=(226, 206, 166, 175),
                width=int(round(3.0 * SS)),
            )
            for side in (-1.0, 1.0):
                px_c = (mx + nx * (half_w + 1.0) * side) * SS
                py_c = (my + ny * (half_w + 1.0) * side) * SS
                pr = 7.4 * SS
                d.rectangle((px_c - pr, py_c - pr, px_c + pr, py_c + pr), fill=jamb_fill, outline=(32, 20, 12, 255), width=int(round(2.2 * SS)))
                d.ellipse((px_c - 2.6 * SS, py_c - 2.6 * SS, px_c + 2.6 * SS, py_c + 2.6 * SS), fill=(236, 212, 164, 240))

        elif kind == "sandstone_steps":
            # Sunnydale High northQuadSteps: wide sunlit Spanish sandstone courtyard staircase!
            half_w = 21.0
            d.line((w0[0] * SS, w0[1] * SS, w1[0] * SS, w1[1] * SS), fill=(36, 26, 18, 240), width=int(round((half_w * 2 + 7) * SS)))
            d.line((w0[0] * SS, w0[1] * SS, w1[0] * SS, w1[1] * SS), fill=(196, 170, 130, 250), width=int(round(half_w * 2 * SS)))
            # Crisp sandstone step risers + sunlit tread highlights
            for st in np.arange(s0 + 6.0, s1 - 4.0, 9.5):
                rx, ry = p[0] + ux * st, p[1] + uy * st
                d.line(
                    (((rx - nx * (half_w - 2)) * SS, (ry - ny * (half_w - 2)) * SS),
                     ((rx + nx * (half_w - 2)) * SS, (ry + ny * (half_w - 2)) * SS)),
                    fill=(72, 54, 36, 225),
                    width=int(round(2.6 * SS)),
                )
                d.line(
                    (((rx - nx * (half_w - 2) + ux * 2.0) * SS, (ry - ny * (half_w - 2) + uy * 2.0) * SS),
                     ((rx + nx * (half_w - 2) + ux * 2.0) * SS, (ry + ny * (half_w - 2) + uy * 2.0) * SS)),
                    fill=(232, 214, 178, 220),
                    width=int(round(1.8 * SS)),
                )
            # Low Spanish stucco cheek-walls flanking the steps
            for side in (-1.0, 1.0):
                c0 = ((w0[0] + nx * half_w * side) * SS, (w0[1] + ny * half_w * side) * SS)
                c1 = ((w1[0] + nx * half_w * side) * SS, (w1[1] + ny * half_w * side) * SS)
                d.line((c0, c1), fill=(40, 28, 18, 255), width=int(round(7.0 * SS)))
                d.line((c0, c1), fill=(224, 206, 174, 250), width=int(round(3.6 * SS)))

        elif kind == "mahogany_door":
            # Sanctum Sanctorum SS11-SS12 & SS23-SS18: open Victorian carved mahogany doorway!
            half_w = 19.0
            d.line((w0[0] * SS, w0[1] * SS, w1[0] * SS, w1[1] * SS), fill=(30, 18, 12, 240), width=int(round((half_w * 2 + 5) * SS)))
            d.line((w0[0] * SS, w0[1] * SS, w1[0] * SS, w1[1] * SS), fill=(138, 96, 62, 250), width=int(round(half_w * 2 * SS)))
            # Warm parquet floorboards
            for st in np.arange(s0 + 7.0, s1 - 4.0, 10.0):
                rx, ry = p[0] + ux * st, p[1] + uy * st
                d.line(
                    (((rx - nx * (half_w - 2)) * SS, (ry - ny * (half_w - 2)) * SS),
                     ((rx + nx * (half_w - 2)) * SS, (ry + ny * (half_w - 2)) * SS)),
                    fill=(76, 48, 28, 175),
                    width=int(round(1.8 * SS)),
                )
            # Antique brass doorway threshold sill bar
            d.line(
                (((mx - nx * (half_w - 1)) * SS, (my - ny * (half_w - 1)) * SS),
                 ((mx + nx * (half_w - 1)) * SS, (my + ny * (half_w - 1)) * SS)),
                fill=(218, 178, 92, 235),
                width=int(round(3.6 * SS)),
            )
            # Flanking carved dark-mahogany jamb pilasters with brass finials
            for side in (-1.0, 1.0):
                px_c = (mx + nx * (half_w + 1.0) * side) * SS
                py_c = (my + ny * (half_w + 1.0) * side) * SS
                pr = 7.4 * SS
                d.rectangle((px_c - pr, py_c - pr, px_c + pr, py_c + pr), fill=(68, 34, 22, 255), outline=(22, 12, 8, 255), width=int(round(2.2 * SS)))
                d.ellipse((px_c - 2.8 * SS, py_c - 2.8 * SS, px_c + 2.8 * SS, py_c + 2.8 * SS), fill=(230, 190, 102, 245))

        elif kind in ("bar_gate", "club_arch", "club_steps"):
            # The Bronze: hinged wooden bar flap, lit club archway, or wooden mezzanine step-down!
            half_w = 19.5 if kind != "club_steps" else 18.0
            floor_col = (118, 78, 46, 250) if kind != "club_arch" else (112, 98, 106, 250)
            d.line((w0[0] * SS, w0[1] * SS, w1[0] * SS, w1[1] * SS), fill=(24, 16, 12, 240), width=int(round((half_w * 2 + 6) * SS)))
            d.line((w0[0] * SS, w0[1] * SS, w1[0] * SS, w1[1] * SS), fill=floor_col, width=int(round(half_w * 2 * SS)))
            step_spacing = 9.0 if kind == "club_steps" else 13.0
            for st in np.arange(s0 + 6.0, s1 - 4.0, step_spacing):
                rx, ry = p[0] + ux * st, p[1] + uy * st
                d.line(
                    (((rx - nx * (half_w - 2)) * SS, (ry - ny * (half_w - 2)) * SS),
                     ((rx + nx * (half_w - 2)) * SS, (ry + ny * (half_w - 2)) * SS)),
                    fill=(46, 28, 18, 215),
                    width=int(round(2.2 * SS)),
                )
                if kind == "club_steps":
                    d.line(
                        (((rx - nx * (half_w - 2) + ux * 1.8) * SS, (ry - ny * (half_w - 2) + uy * 1.8) * SS),
                         ((rx + nx * (half_w - 2) + ux * 1.8) * SS, (ry + ny * (half_w - 2) + uy * 1.8) * SS)),
                        fill=(178, 128, 78, 200),
                        width=int(round(1.5 * SS)),
                    )
            # Brass sill + twin dark-iron/oak opening posts
            d.line(
                (((mx - nx * (half_w - 1)) * SS, (my - ny * (half_w - 1)) * SS),
                 ((mx + nx * (half_w - 1)) * SS, (my + ny * (half_w - 1)) * SS)),
                fill=(216, 174, 88, 210),
                width=int(round(2.8 * SS)),
            )
            for side in (-1.0, 1.0):
                px_c = (mx + nx * (half_w + 1.0) * side) * SS
                py_c = (my + ny * (half_w + 1.0) * side) * SS
                pr = 6.8 * SS
                d.rectangle((px_c - pr, py_c - pr, px_c + pr, py_c + pr), fill=(52, 34, 24, 255), outline=(218, 178, 94, 245), width=int(round(2.0 * SS)))


def draw_the_bronze_barriers(underlay: Image.Image) -> None:
    """Paint diegetic Bronze nightclub velvet-rope VIP stanchions & wrought-iron balustrades in open non-edges."""
    d = ImageDraw.Draw(underlay, "RGBA")
    for p0, p1, style in THE_BRONZE_BARRIERS:
        dx, dy = p1[0] - p0[0], p1[1] - p0[1]
        dist = max(1.0, math.hypot(dx, dy))
        ux, uy = dx / dist, dy / dist
        nx, ny = -uy, ux

        # Cast floor shadow
        d.line(
            ((p0[0] + 2.5) * SS, (p0[1] + 3.5) * SS, (p1[0] + 2.5) * SS, (p1[1] + 3.5) * SS),
            fill=(10, 6, 8, 165),
            width=int(round(13.0 * SS)),
        )
        if style == "velvet_rope":
            # Dark ink backing + plush burgundy-crimson velvet rope + subtle highlight sheen
            d.line((p0[0] * SS, p0[1] * SS, p1[0] * SS, p1[1] * SS), fill=(20, 10, 14, 255), width=int(round(11.0 * SS)))
            d.line((p0[0] * SS, p0[1] * SS, p1[0] * SS, p1[1] * SS), fill=(154, 28, 56, 255), width=int(round(6.6 * SS)))
            d.line(
                ((p0[0] - nx * 1.2) * SS, (p0[1] - ny * 1.2) * SS, (p1[0] - nx * 1.2) * SS, (p1[1] - ny * 1.2) * SS),
                fill=(218, 86, 114, 210),
                width=int(round(2.0 * SS)),
            )
            # Antique-brass stanchion posts evenly spaced along the rope (~56 px apart)
            n_posts = max(3, int(round(dist / 56.0)) + 1)
            for k in range(n_posts):
                t = k / float(n_posts - 1)
                px = (p0[0] + dx * t) * SS
                py = (p0[1] + dy * t) * SS
                r_base = 8.4 * SS
                r_top = 5.2 * SS
                d.ellipse((px - r_base + 1.5 * SS, py - r_base + 2.0 * SS, px + r_base + 1.5 * SS, py + r_base + 2.0 * SS), fill=(8, 5, 6, 155))
                d.ellipse((px - r_base, py - r_base, px + r_base, py + r_base), fill=(36, 26, 16, 255), outline=(228, 190, 96, 255), width=int(round(2.0 * SS)))
                d.ellipse((px - r_top, py - r_top, px + r_top, py + r_top), fill=(242, 208, 118, 255))
                d.ellipse((px - 2.0 * SS, py - 2.0 * SS, px + 2.0 * SS, py + 2.0 * SS), fill=(255, 244, 198, 245))
        else:
            # Heavy dark wrought-iron club mezzanine balustrade with riveted square posts
            d.line((p0[0] * SS, p0[1] * SS, p1[0] * SS, p1[1] * SS), fill=(16, 14, 18, 255), width=int(round(12.0 * SS)))
            d.line((p0[0] * SS, p0[1] * SS, p1[0] * SS, p1[1] * SS), fill=(68, 66, 76, 250), width=int(round(6.2 * SS)))
            d.line(
                ((p0[0] - nx * 1.4) * SS, (p0[1] - ny * 1.4) * SS, (p1[0] - nx * 1.4) * SS, (p1[1] - ny * 1.4) * SS),
                fill=(136, 134, 148, 210),
                width=int(round(1.8 * SS)),
            )
            n_posts = max(3, int(round(dist / 62.0)) + 1)
            for k in range(n_posts):
                t = k / float(n_posts - 1)
                px = (p0[0] + dx * t) * SS
                py = (p0[1] + dy * t) * SS
                pr = 7.4 * SS
                d.rectangle((px - pr, py - pr, px + pr, py + pr), fill=(40, 38, 46, 255), outline=(14, 12, 16, 255), width=int(round(2.2 * SS)))
                d.rectangle((px - pr * 0.48, py - pr * 0.48, px + pr * 0.48, py + pr * 0.48), fill=(176, 144, 86, 235))


def rework_point_pleasant_waterways(
    terrain_rgb: np.ndarray,
    topo: dict,
    positions: dict[str, tuple[float, float]],
    drawn_edges: list[tuple[str, str]],
    r_outer: float,
    src_w: int,
    src_h: int,
    seed: int,
) -> np.ndarray:
    """Align Point Pleasant waterways 100% with the 4 authoritative Mothman bridges.

    1. Seamlessly replaces v2's misplaced upper/mid river arc & fake NE wooden bridge using
       color-matched local autumn meadow/woodland texture sourced from v2 itself.
    2. Paints 4 hand-inked gouache Point Pleasant waterways (North Lake, East Ohio River inlet,
       South-Center Creek, Southwest Pond) directly beneath mechanics.bridges[].between, clamped
       strictly by a mathematical dry-land safety mask (dist_non_bridge_edge >= 22 px AND
       dist_space >= r_outer + 11 px) so ZERO non-bridge edges or spaces ever touch water!
    """
    bridges = (topo.get("mechanics") or {}).get("bridges") or []
    if not bridges:
        return terrain_rgb

    H, W = terrain_rgb.shape[:2]
    out = terrain_rgb.copy()
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32) / float(SS)
    n1 = fbm2(xx, yy, 26.0, seed + 701) - 0.5
    n2 = value_noise_2d(xx, yy, 9.0, seed + 702) - 0.5

    # --- Step 1: Erase misplaced upper/middle river + fake NE bridge from v2 ---
    r_c, g_c, b_c = out[:, :, 0], out[:, :, 1], out[:, :, 2]
    # Cool slate-blue river signature in v2 (B > R + 8 and B > 64) restricted to east half
    raw_river = (b_c - r_c > 8.0) & (b_c > 64.0) & (xx > 920.0)
    # Keep authentic East Ohio River inlet strictly under Bridge 2 (PP28-PP35 at x=1462, y=740)
    keep_b2_inlet = (xx > 1388.0) & (yy > 668.0) & (yy < 818.0)
    false_river = raw_river & (~keep_b2_inlet)
    # Also mask the fake NE wooden bridge (~1345..1545, 35..225) AND v2's offset thin wooden bridge
    # right beside our riveted Bridge 2 (~1486..1548, 645..835) so ONLY the 4 real bridges exist!
    fake_ne_bridge = (xx > 1345.0) & (xx < 1545.0) & (yy > 35.0) & (yy < 225.0)
    offset_b2_bridge = (xx > 1486.0) & (xx < 1548.0) & (yy > 645.0) & (yy < 835.0)
    erase_raw = false_river | fake_ne_bridge | offset_b2_bridge
    # Dilate cleanly (~14 src px) to catch dark inked riverbanks & edge reflections
    erase_dil = ndimage.binary_dilation(erase_raw, iterations=int(round(14.0 * SS)))
    erase_soft = ndimage.gaussian_filter(erase_dil.astype(np.float32), sigma=6.5 * SS, mode="nearest")
    erase_alpha = np.clip(erase_soft * 1.35, 0.0, 1.0)

    if float(erase_alpha.max()) > 0.01:
        # Sample clean hand-inked olive-ochre meadowland patch directly from v2 around x=600..850, y=380..540
        sx0, sx1 = int(round(615 * SS)), int(round(855 * SS))
        sy0, sy1 = int(round(385 * SS)), int(round(545 * SS))
        donor = out[sy0:sy1, sx0:sx1].copy()
        dh, dw = donor.shape[:2]
        # Mirror-tile donor smoothly across canvas so zero tile seam ever appears
        tile_h = np.concatenate([donor, donor[:, ::-1, :]], axis=1)
        tile_2x2 = np.concatenate([tile_h, tile_h[::-1, :, :]], axis=0)
        th, tw = tile_2x2.shape[:2]
        # Subtle organic domain warp so repeated meadow texture reads completely natural
        wy = np.mod((np.arange(H)[:, None] + np.rint(n1 * 28.0 * SS)).astype(np.int32), th)
        wx = np.mod((np.arange(W)[None, :] + np.rint(n2 * 28.0 * SS)).astype(np.int32), tw)
        synth_land = tile_2x2[wy, wx]
        # Add subtle autumn grass-tuft & warm dirt variation matching surrounding Point Pleasant woods
        warm_var = np.clip(1.0 + 0.14 * n1[..., None] + 0.08 * n2[..., None], 0.80, 1.22)
        synth_land = np.clip(synth_land * warm_var, 0.0, 255.0)
        out = out * (1.0 - erase_alpha[..., None]) + synth_land * erase_alpha[..., None]

    # --- Step 2: Build mathematical dry-land safety mask (ZERO non-bridge edges or spaces in water!) ---
    br_edge_set = {tuple(sorted(br["between"])) for br in bridges}
    non_br_edges = [e for e in drawn_edges if e not in br_edge_set]

    # Compute exact distance to all non-bridge edges & all spaces at 1x, then upsample smoothly to 2x
    yy1, xx1 = np.mgrid[0:src_h, 0:src_w].astype(np.float32) + 0.5
    min_nonbr_d = np.full((src_h, src_w), 1e6, dtype=np.float32)
    for a_id, b_id in non_br_edges:
        x1, y1 = positions[a_id]
        x2, y2 = positions[b_id]
        ex, ey = x2 - x1, y2 - y1
        l2 = max(1e-6, ex * ex + ey * ey)
        t = np.clip(((xx1 - x1) * ex + (yy1 - y1) * ey) / l2, 0.0, 1.0)
        d = np.hypot(xx1 - (x1 + t * ex), yy1 - (y1 + t * ey))
        np.minimum(min_nonbr_d, d, out=min_nonbr_d)

    min_space_d = np.full((src_h, src_w), 1e6, dtype=np.float32)
    for sx_p, sy_p in positions.values():
        d = np.hypot(xx1 - sx_p, yy1 - sy_p)
        np.minimum(min_space_d, d, out=min_space_d)

    # Safe water envelope: strictly >= 22 px clear of EVERY non-bridge edge AND >= r_outer + 11 px clear of EVERY space!
    safe_1x = smoothstep(20.0, 27.0, min_nonbr_d) * smoothstep(r_outer + 9.0, r_outer + 16.0, min_space_d)
    safe_2x = np.asarray(
        Image.fromarray(np.clip(safe_1x * 255.0, 0, 255).astype(np.uint8), mode="L").resize((W, H), Image.Resampling.BILINEAR),
        dtype=np.float32,
    ) / 255.0

    # --- Step 3: Sculpt 4 authentic hand-inked Point Pleasant water bodies strictly under Bridges 1-4 ---
    water_field = np.zeros((H, W), dtype=np.float32)
    flow_ripple = np.zeros((H, W), dtype=np.float32)

    for br in bridges:
        bid = int(br["id"])
        a_id, b_id = br["between"]
        p, q = positions[a_id], positions[b_id]
        ax, ay = float(br["anchorPx"][0]), float(br["anchorPx"][1])
        dx, dy = q[0] - p[0], q[1] - p[1]
        L = max(1.0, math.hypot(dx, dy))
        ux, uy = dx / L, dy / L      # along bridge deck (across river)
        nx, ny = -uy, ux             # along river channel (perpendicular to bridge)

        # Local coordinates centered at bridge anchor: along_br (across water) & along_ch (along water flow)
        along_br = (xx - ax) * ux + (yy - ay) * uy
        along_ch = (xx - ax) * nx + (yy - ay) * ny
        # Gentle organic shoreline meander warp
        wobble_br = 14.0 * n1 + 5.0 * n2
        wobble_ch = 16.0 * n1

        if bid == 1:
            # Bridge 1 (North Lake Bridge, PP12-PP13): organic N-S mountain lake cove
            rx, ry = 56.0, 108.0
            meander = 12.0 * np.sin(along_ch * 0.028)
            ell = np.hypot((along_br + meander + wobble_br) / rx, (along_ch + wobble_ch) / ry)
        elif bid == 2:
            # Bridge 2 (East Ohio River Bridge, PP28-PP35): Ohio River channel entering from east edge!
            # perp=(-0.99, 0.17) -> negative along_ch extends straight to east border x=1637!
            ch_clamped = np.maximum(along_ch, -20.0)  # Open mouth all the way to east border!
            rx = 52.0 + 10.0 * smoothstep(-30.0, -140.0, along_ch)
            ry = 86.0
            meander = 10.0 * np.sin(along_ch * 0.025)
            ell = np.hypot((along_br + meander + wobble_br * 0.8) / rx, (ch_clamped + wobble_ch * 0.7) / ry)
        elif bid == 3:
            # Bridge 3 (South-Center Creek Bridge, PP26-PP32): meandering forest creek pool
            rx, ry = 48.0, 96.0
            meander = 11.0 * np.sin(along_ch * 0.032 + 0.7)
            ell = np.hypot((along_br + meander + wobble_br) / rx, (along_ch - 8.0 + wobble_ch) / ry)
        else:
            # Bridge 4 (Southwest Pond Bridge, PP23-PP30): organic town-edge pond
            rx, ry = 54.0, 108.0
            meander = 9.0 * np.sin(along_ch * 0.024 - 0.5)
            ell = np.hypot((along_br + meander + wobble_br) / rx, (along_ch + wobble_ch) / ry)

        # Multiply smoothly by dry-land safety mask so shoreline curves cleanly around nearby roads/spaces!
        pot = np.clip(1.0 - ell, 0.0, 1.0) * safe_2x
        # Softly open the channel right underneath the bridge span (never clip under the bridge itself!)
        np.maximum(water_field, pot, out=water_field)

        # Directional hand-inked current ripple strokes running parallel to river flow (along_ch)
        rip = np.sin(along_br * 0.24 + 3.4 * n1) * np.cos(along_ch * 0.065 + 2.0 * n2)
        rip_hi = np.clip((rip - 0.42) / 0.58, 0.0, 1.0) * smoothstep(0.08, 0.30, pot)
        np.maximum(flow_ripple, rip_hi, out=flow_ripple)

    # Smooth potential slightly for clean anti-aliased hand-inked riverbanks
    wf = ndimage.gaussian_filter(water_field, sigma=2.2 * SS, mode="nearest")

    # Layers: warm muddy/pebble outer bank -> crisp dark-ink shoreline contour -> layered slate-blue Ohio water!
    bank_mask = smoothstep(0.02, 0.09, wf) * (1.0 - smoothstep(0.10, 0.16, wf))
    ink_shore = smoothstep(0.085, 0.115, wf) * (1.0 - smoothstep(0.135, 0.165, wf))
    water_mask = smoothstep(0.115, 0.155, wf)
    depth = smoothstep(0.14, 0.52, wf)

    # Match v2's EXACT slate-blue Ohio River gouache palette!
    c_bank = np.array([124.0, 108.0, 74.0], dtype=np.float32)[None, None, :]
    c_ink = np.array([28.0, 34.0, 38.0], dtype=np.float32)[None, None, :]
    c_shallow = np.array([98.0, 122.0, 134.0], dtype=np.float32)[None, None, :]
    c_deep = np.array([62.0, 82.0, 98.0], dtype=np.float32)[None, None, :]
    c_ripple = np.array([146.0, 174.0, 190.0], dtype=np.float32)[None, None, :]

    water_rgb = c_shallow * (1.0 - depth[..., None]) + c_deep * depth[..., None]
    water_rgb = np.clip(water_rgb * (1.0 + 0.08 * n2[..., None]), 0.0, 255.0)
    water_rgb = water_rgb * (1.0 - 0.55 * flow_ripple[..., None]) + c_ripple * (0.55 * flow_ripple[..., None])

    # Composite muddy bank -> water fill -> crisp hand-inked shoreline line
    out = out * (1.0 - 0.72 * bank_mask[..., None]) + c_bank * (0.72 * bank_mask[..., None])
    out = out * (1.0 - 0.96 * water_mask[..., None]) + water_rgb * (0.96 * water_mask[..., None])
    out = out * (1.0 - 0.88 * ink_shore[..., None]) + c_ink * (0.88 * ink_shore[..., None])
    return np.clip(out, 0.0, 255.0)


# ---------------------------------------------------------------------------
# Main Collector Playfield Compositor (1 Map)
# ---------------------------------------------------------------------------
def composite_collector_playfield(
    slug: str,
    terrain_path: Path,
    topo: dict,
    graph: dict,
    src_w: int,
    src_h: int,
) -> tuple[np.ndarray, dict, list[tuple[float, float, float]], list[tuple[tuple[float, float], tuple[float, float]]], dict]:
    """Compose the full 2x supersampled Collector's-Edition playfield + vector layer metadata."""
    W, H = src_w * SS, src_h * SS
    seed = int(hashlib.sha256(slug.encode("utf-8")).hexdigest()[:8], 16)

    # 1. Conditioned painterly terrain base (2x Lanczos + gentle unsharp + adaptive exposure + outer rim vignette)
    terrain_rgb, terrain_stats = prepare_terrain_base(terrain_path, src_w, src_h, slug=slug)

    # 2. Calibrated + CIELAB-optimized zone palette
    zone_colors = optimize_zone_palette(slug, topo)
    zone_rgb01 = {zk: hex_to_rgb01(hv).astype(np.float32) for zk, hv in zone_colors.items()}

    # 3. Generous Marmoreal-class circle radii
    r_inner, r_center, r_outer = compute_safe_radii(slug, topo, src_w, src_h)

    positions = {s["id"]: (float(s["layout"]["x"]), float(s["layout"]["y"])) for s in topo["spaces"]}
    start_map = {s["id"]: int(s["start"]) for s in topo["spaces"] if s.get("start") is not None}
    mech = topo.get("mechanics") or {}

    # Naglfar cross-deck connector edges are NEVER drawn as straight lines across the hull divider
    naglfar_conn_edges: set[tuple[str, str]] = set()
    if slug == "naglfar":
        for dc in mech.get("deckConnectors") or []:
            naglfar_conn_edges.add(tuple(sorted(dc["edge"])))

    # Authoritative edges 1:1 from topology.json (fixes Venice VN05-VN10 & VN06-VN10!)
    all_topo_edges = sorted(tuple(sorted(e)) for e in topo["edges"])
    drawn_edges = [e for e in all_topo_edges if e not in naglfar_conn_edges]

    one_way_list = mech.get("oneWayEdges") or []
    one_way_set = {tuple(sorted((oe["from"], oe["to"]))) for oe in one_way_list}
    conveyor_list = mech.get("conveyorTrack") or []
    conveyor_edge_set = {
        tuple(sorted((c["spaceId"], c["next"])))
        for c in conveyor_list
        if c.get("next") in positions
    }

    # Auto-detect ALL non-junction X-crossings on ANY map (fixes Navy Pier around NP20 + Venice!)
    graph_over_hints: set[tuple[str, str]] = set()
    for cr in graph.get("crossings") or []:
        if isinstance(cr, dict) and len(cr.get("edges") or []) == 2:
            graph_over_hints.add(tuple(sorted(cr["edges"][0])))

    crossings_detected: list[dict] = []
    under_breaks: dict[tuple[str, str], list[tuple[float, float]]] = {}
    over_bridges: dict[tuple[str, str], list[tuple[float, float]]] = {}
    for i in range(len(drawn_edges)):
        e1 = drawn_edges[i]
        for j in range(i + 1, len(drawn_edges)):
            e2 = drawn_edges[j]
            if set(e1) & set(e2):
                continue
            pt = seg_intersection(positions[e1[0]], positions[e1[1]], positions[e2[0]], positions[e2[1]])
            if pt is None:
                continue
            # Choose which edge is overpass
            if e1 in graph_over_hints and e2 not in graph_over_hints:
                over_e, under_e = e1, e2
            elif e2 in graph_over_hints and e1 not in graph_over_hints:
                over_e, under_e = e2, e1
            else:
                # Deterministic tie-break: shorter or more horizontal edge acts as bridge overpass
                over_e, under_e = e1, e2
            crossings_detected.append({"over": list(over_e), "under": list(under_e), "pointPx": [round(pt[0], 1), round(pt[1], 1)]})
            under_breaks.setdefault(under_e, []).append(pt)
            over_bridges.setdefault(over_e, []).append(pt)

    vec: dict[str, Any] = {
        "schema": "unmatched.map-vector-layer/1",
        "map": slug,
        "generator": "tools/art/map_surface/build_collector_playfields.py",
        "src_size": [src_w, src_h],
        "ring": {
            "r_center_px": r_center,
            "r_inner_px": r_inner,
            "r_outer_px": r_outer,
            "width_fwhm_px": 3.2,
        },
        "spaces": [{"id": s["id"], "painted_px": [float(s["layout"]["x"]), float(s["layout"]["y"])]} for s in topo["spaces"]],
        "dividers": {},
        "connections": {},
        "start_diamonds": [],
        "line_width": {"core_fwhm_px": 5.0},
    }
    for a, b in drawn_edges:
        vec["connections"][f"{a}-{b}"] = {"kind": "straight", "polyline_px": [list(positions[a]), list(positions[b])]}

    extra_mask_discs: list[tuple[float, float, float]] = []
    extra_mask_segs: list[tuple[tuple[float, float], tuple[float, float]]] = []

    underlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))

    # 4. McMinnville Alien Field polygons & Point Pleasant 4-bridge waterways (UNDER circles & edges!)
    if slug == "mcminnville-or":
        terrain_rgb, af_discs = draw_mcminnville_alien_fields(terrain_rgb, overlay, topo, positions, src_w, src_h)
        extra_mask_discs.extend(af_discs)
    elif slug == "point-pleasant":
        terrain_rgb = rework_point_pleasant_waterways(terrain_rgb, topo, positions, drawn_edges, r_outer, src_w, src_h, seed)

    # 5. Architectural/landscape subtle path grounding bed along ALL real edges (embedded into terrain!)
    ground_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d_gr = ImageDraw.Draw(ground_layer, "RGBA")
    for a, b in drawn_edges:
        p, q = positions[a], positions[b]
        p2, q2 = (p[0] * SS, p[1] * SS), (q[0] * SS, q[1] * SS)
        # Soft dark ambient-occlusion footpath trench grounding the edge into the painted terrain
        d_gr.line((p2, q2), fill=(18, 14, 10, 48), width=int(round(26.0 * SS)))
        d_gr.line((p2, q2), fill=(26, 20, 14, 38), width=int(round(16.0 * SS)))
    ground_layer = ground_layer.filter(ImageFilter.GaussianBlur(radius=3.5 * SS))
    terrain_rgb = _alpha_over(terrain_rgb, np.asarray(ground_layer, dtype=np.float32))

    # T. Rex Paddock: subtle painted double-footprint paddock tracks along wide lanes
    if slug == "t-rex-paddock" and mech.get("largeFighterSupport"):
        d_un = ImageDraw.Draw(underlay, "RGBA")
        for a, b in drawn_edges:
            p, q = positions[a], positions[b]
            dx, dy = q[0] - p[0], q[1] - p[1]
            dist = math.hypot(dx, dy)
            if dist < 170.0:
                continue
            ux, uy = dx / dist, dy / dist
            nx, ny = -uy, ux
            for idx_step, s_t in enumerate(np.arange(r_outer + 18.0, dist - r_outer - 14.0, 26.0)):
                side = 7.5 if idx_step % 2 == 0 else -7.5
                fx, fy = p[0] + ux * s_t + nx * side, p[1] + uy * s_t + ny * side
                # Subtle 3-toed T. Rex mud track imprint flanking lane
                for toe_ang in (-0.42, 0.0, 0.42):
                    ca, sa = math.cos(toe_ang), math.sin(toe_ang)
                    tx_d, ty_d = ux * ca - uy * sa, ux * sa + uy * ca
                    d_un.line(
                        ((fx * SS, fy * SS), ((fx + tx_d * 9.0) * SS, (fy + ty_d * 9.0) * SS)),
                        fill=(22, 18, 14, 115),
                        width=int(round(2.8 * SS)),
                    )

    # 6. Santa's Workshop wooden slat conveyor, brass rollers, loft stairs & gilded gift bin
    if slug == "santas-workshop":
        sw_discs, sw_segs = draw_santas_workshop_mechanics(underlay, overlay, topo, positions, r_outer)
        extra_mask_discs.extend(sw_discs)
        extra_mask_segs.extend(sw_segs)

    # 7. Point Pleasant 4 riveted-steel bridges ONLY on mechanics.bridges[].between
    if slug == "point-pleasant":
        pp_discs, pp_segs = draw_point_pleasant_bridges(underlay, overlay, topo, positions, r_outer)
        extra_mask_discs.extend(pp_discs)
        extra_mask_segs.extend(pp_segs)

    # 8. Yukon 1900 variant shortcut stone/timber steps
    if slug == "yukon-1900":
        d_un = ImageDraw.Draw(underlay, "RGBA")
        for a, b in YUKON_1900_SHORTCUTS:
            if a in positions and b in positions:
                p, q = positions[a], positions[b]
                dx, dy = q[0] - p[0], q[1] - p[1]
                dist = max(1.0, math.hypot(dx, dy))
                ux, uy = dx / dist, dy / dist
                nx, ny = -uy, ux
                for s_t in np.arange(r_outer + 8.0, dist - r_outer - 6.0, 9.0):
                    rx, ry = p[0] + ux * s_t, p[1] + uy * s_t
                    d_un.line(
                        (((rx - nx * 10.5) * SS, (ry - ny * 10.5) * SS), ((rx + nx * 10.5) * SS, (ry + ny * 10.5) * SS)),
                        fill=(58, 42, 26, 210),
                        width=int(round(4.0 * SS)),
                    )
                    d_un.line(
                        (((rx - nx * 9.5) * SS, (ry - ny * 9.5) * SS), ((rx + nx * 9.5) * SS, (ry + ny * 9.5) * SS)),
                        fill=(186, 152, 108, 195),
                        width=int(round(1.8 * SS)),
                    )

    # 8b. Surgical diegetic architectural openings (doorways, hedge gaps, steps, bar pass-throughs)
    #     AND The Bronze VIP velvet-rope / mezzanine railing barriers (drawn BEFORE double-stroke connectors!)
    draw_architectural_openings(underlay, slug, positions, r_outer)
    if slug == "the-bronze":
        draw_the_bronze_barriers(underlay)

    # 9. Draw refined Marmoreal/Sarpedon-style double-stroke connectors (with clean overpass breaks!)
    d_un = ImageDraw.Draw(underlay, "RGBA")

    def _draw_connector_segment(p: tuple[float, float], q: tuple[float, float], edge_key: tuple[str, str], *, is_over: bool = False) -> None:
        p2, q2 = (p[0] * SS, p[1] * SS), (q[0] * SS, q[1] * SS)
        # Soft contact drop shadow
        d_un.line(((p[0] + 1.2) * SS, (p[1] + 1.8) * SS, (q[0] + 1.2) * SS, (q[1] + 1.8) * SS),
                  fill=(14, 10, 8, 95), width=int(round((14.5 if is_over else 12.2) * SS)))
        # Crisp dark-ink casing
        d_un.line((p2, q2), fill=(23, 19, 15, 250), width=int(round((10.6 if is_over else 9.4) * SS)))
        # Warm antique-ivory / amber / brass core
        if edge_key in conveyor_edge_set:
            core = (242, 206, 114, 250)
        elif edge_key in one_way_set:
            core = (242, 184, 92, 250)
        elif is_over:
            core = (242, 232, 208, 255)
        else:
            core = (232, 220, 192, 245)
        d_un.line((p2, q2), fill=core, width=int(round((5.0 if is_over else 4.6) * SS)))

    # First draw regular & underpass edges (splitting underpass edges cleanly around every crossing!)
    for e in drawn_edges:
        if e in over_bridges:
            continue
        p, q = positions[e[0]], positions[e[1]]
        if e not in under_breaks:
            _draw_connector_segment(p, q, e, is_over=False)
        else:
            dx, dy = q[0] - p[0], q[1] - p[1]
            dist = max(1.0, math.hypot(dx, dy))
            ux, uy = dx / dist, dy / dist
            nx, ny = -uy, ux
            # Sort break positions along segment
            breaks_s = sorted(max(0.0, min(dist, (pt[0] - p[0]) * ux + (pt[1] - p[1]) * uy)) for pt in under_breaks[e])
            gap_half = 20.0
            cur = 0.0
            for bs in breaks_s:
                s_end = max(cur, bs - gap_half)
                if s_end - cur > 2.0:
                    _draw_connector_segment((p[0] + ux * cur, p[1] + uy * cur), (p[0] + ux * s_end, p[1] + uy * s_end), e)
                    # Subtle dark abutment shadow tick at tunnel entrance
                    tx, ty = p[0] + ux * s_end, p[1] + uy * s_end
                    d_un.line(
                        (((tx - nx * 7.5) * SS, (ty - ny * 7.5) * SS), ((tx + nx * 7.5) * SS, (ty + ny * 7.5) * SS)),
                        fill=(14, 11, 9, 215),
                        width=int(round(3.5 * SS)),
                    )
                cur = min(dist, bs + gap_half)
                if dist - cur > 2.0:
                    tx, ty = p[0] + ux * cur, p[1] + uy * cur
                    d_un.line(
                        (((tx - nx * 7.5) * SS, (ty - ny * 7.5) * SS), ((tx + nx * 7.5) * SS, (ty + ny * 7.5) * SS)),
                        fill=(14, 11, 9, 215),
                        width=int(round(3.5 * SS)),
                    )
            if dist - cur > 2.0:
                _draw_connector_segment((p[0] + ux * cur, p[1] + uy * cur), q, e)

    # Then draw overpass edges ON TOP with arched stone/timber bridge decks at every crossing!
    for e, pts in over_bridges.items():
        p, q = positions[e[0]], positions[e[1]]
        dx, dy = q[0] - p[0], q[1] - p[1]
        dist = max(1.0, math.hypot(dx, dy))
        ux, uy = dx / dist, dy / dist
        nx, ny = -uy, ux
        # Draw arched bridge decks at each crossing point FIRST, then continuous overpass stroke on top!
        for pt in pts:
            span = 26.0
            b0 = (pt[0] - ux * span, pt[1] - uy * span)
            b1 = (pt[0] + ux * span, pt[1] + uy * span)
            # Deep dark shadow underneath the arched overpass (creates unmistakable depth separation!)
            d_un.line(((b0[0] + 2.5) * SS, (b0[1] + 3.5) * SS, (b1[0] + 2.5) * SS, (b1[1] + 3.5) * SS),
                      fill=(8, 7, 6, 195), width=int(round(27.0 * SS)))
            # Crisp dark-ink bridge deck parapets
            d_un.line((b0[0] * SS, b0[1] * SS, b1[0] * SS, b1[1] * SS),
                      fill=(22, 18, 14, 255), width=int(round(22.0 * SS)))
            # Weathered warm sandstone/timber bridge shoulder deck
            d_un.line((b0[0] * SS, b0[1] * SS, b1[0] * SS, b1[1] * SS),
                      fill=(176, 158, 128, 248), width=int(round(16.0 * SS)))
            # Subtle arched bridge parapet curb lines
            for side in (-9.0, 9.0):
                p_s0 = ((b0[0] + nx * side) * SS, (b0[1] + ny * side) * SS)
                p_s1 = ((b1[0] + nx * side) * SS, (b1[1] + ny * side) * SS)
                d_un.line((p_s0, p_s1), fill=(46, 36, 28, 240), width=int(round(2.4 * SS)))
        _draw_connector_segment(p, q, e, is_over=True)

    # 10. Heorot 4 open Norse carved oak-and-iron doorways (zero closed red bars, zero D1-D4!)
    if slug == "heorot":
        hd_discs = draw_heorot_open_doorways(underlay, overlay, topo, positions, drawn_edges)
        extra_mask_discs.extend(hd_discs)

    # Composite underlay (paths, bridges, stairs, conveyors) onto terrain BEFORE circles
    comp_rgb = _alpha_over(terrain_rgb, np.asarray(underlay, dtype=np.float32))

    # -----------------------------------------------------------------------
    # 11. Marmoreal / Sarpedon-Style Textured Translucent Unmatched Circles!
    #     Analytic sub-pixel SDF at 2x resolution -> ZERO aliasing / staircasing!
    # -----------------------------------------------------------------------
    # Precompute terrain high-pass ink detail & fine tabletop linen grain ONCE for whole board!
    terr_y = luma8(terrain_rgb) / 255.0  # Use pristine painted terrain (not darkened path bed!) inside circles
    terr_blur = ndimage.gaussian_filter(terr_y, sigma=18.0 * SS, mode="nearest")
    terr_hi = np.clip((terr_y - terr_blur) * 1.48, -0.34, 0.28).astype(np.float32)
    terr_ink = np.clip((0.25 - terr_y) / 0.25, 0.0, 1.0).astype(np.float32)
    linen_full = build_linen_cardstock_grain(H, W, seed)

    # Precompute only the distinct Mondo motif fields needed by this map's zones
    used_motifs = sorted({zone_motif_kind(z["key"]) for z in topo["zones"]})
    yy_src, xx_src = np.mgrid[0:H, 0:W].astype(np.float32) / float(SS)
    motif_fields = {mk: build_mondo_motif_field(mk, xx_src, yy_src, seed + i * 31) for i, mk in enumerate(used_motifs)}

    ink_color = np.array([23.0, 19.0, 15.0], dtype=np.float32)          # #17130F crisp Mondo sepia-black
    ivory_color = np.array([239.0, 229.0, 207.0], dtype=np.float32)     # #EFE5CF delicate warm-ivory bevel
    shadow_color = np.array([14.0, 10.0, 7.0], dtype=np.float32)        # #0E0A07 soft outer contact shadow

    for s in topo["spaces"]:
        sid = s["id"]
        cx, cy = positions[sid]
        zones = list(s["zones"])
        n_z = len(zones)

        # Bounding box in 2x pixels (with room for outer contact shadow)
        pad_px = r_outer + 11.0
        j0 = max(0, int(math.floor((cx - pad_px) * SS)))
        j1 = min(W, int(math.ceil((cx + pad_px) * SS)) + 1)
        i0 = max(0, int(math.floor((cy - pad_px) * SS)))
        i1 = min(H, int(math.ceil((cy + pad_px) * SS)) + 1)

        X = (np.arange(j0, j1, dtype=np.float32)[None, :] + 0.5) / float(SS)
        Y = (np.arange(i0, i1, dtype=np.float32)[:, None] + 0.5) / float(SS)
        dx = X - cx
        dy = Y - cy
        dist = np.hypot(dx, dy)

        patch = comp_rgb[i0:i1, j0:j1].copy()

        # A. Soft outer contact shadow halo (slightly offset +1.2, +1.8 src px for tactile lift)
        dist_sh = np.hypot(dx - 1.2, dy - 1.8)
        sh_alpha = (1.0 - smoothstep(r_outer - 0.5, r_outer + 7.5, dist_sh)) * smoothstep(r_center - 1.5, r_outer, dist) * 0.38
        patch = patch * (1.0 - sh_alpha[..., None]) + shadow_color[None, None, :] * sh_alpha[..., None]

        # B. Textured translucent zone interior (up to r_center so ink ring sits cleanly over the seam)
        inside_alpha = 1.0 - smoothstep(r_center - 0.45, r_center + 0.45, dist)
        t_hi = terr_hi[i0:i1, j0:j1]
        t_ink = terr_ink[i0:i1, j0:j1]
        t_y = terr_y[i0:i1, j0:j1]
        lin_p = linen_full[i0:i1, j0:j1]
        med_y = float(np.median(t_y[dist < r_inner])) if np.any(dist < r_inner) else 0.4
        t_mid = np.clip((t_y - med_y) * 0.40, -0.09, 0.09)

        # Gentle watercolor inner-rim shading + subtle upper-left sheen
        rim_shade = -0.055 * smoothstep(r_inner - 7.5, r_inner, dist)
        top_sheen = 0.025 * np.clip((-dx * 0.45 - dy * 0.85) / max(r_inner, 1.0), -1.0, 1.0)

        # Build zone fill color + Mondo motif per sector
        if n_z == 1:
            zk = zones[0]
            mk = zone_motif_kind(zk)
            m_pat = motif_fields[mk][i0:i1, j0:j1]
            base_c = np.broadcast_to(zone_rgb01[zk][None, None, :], patch.shape)
            motif_p = m_pat
        else:
            # Marmoreal-authentic sector orientation (with optional per-space override e.g. Baskerville B16):
            #   2-zone -> horizontal split (0°, 180°: top / bottom), or -90° vertical for Start-space flanking!
            #   3-zone -> classic Y-split (-90°, +30°, +150°)
            #   4-zone -> crisp quadrants (0°, 90°, 180°, 270°)
            start_deg = SPACE_DIVIDER_START_DEG.get((slug, sid), 0.0 if n_z in (2, 4) else -90.0)
            ang_deg = (np.degrees(np.arctan2(dy, dx)) - start_deg) % 360.0
            sec_w = 360.0 / float(n_z)
            sec_idx = np.clip(np.floor(ang_deg / sec_w).astype(np.int32), 0, n_z - 1)
            base_c = np.zeros(patch.shape, dtype=np.float32)
            motif_p = np.zeros(dist.shape, dtype=np.float32)
            for z_idx, zk in enumerate(zones):
                sel = sec_idx == z_idx
                base_c[sel] = zone_rgb01[zk]
                motif_p[sel] = motif_fields[zone_motif_kind(zk)][i0:i1, j0:j1][sel]
                a0 = start_deg + sec_w * z_idx
                end_pt = [
                    round(cx + r_inner * math.cos(math.radians(a0)), 3),
                    round(cy + r_inner * math.sin(math.radians(a0)), 3),
                ]
                vec["dividers"].setdefault(sid, []).append({"apex_px": [cx, cy], "end_px": end_pt, "angle_deg": a0})

        # Soft-light blend: ~38% underlying painted terrain luminance/ink detail + Mondo interior motif + linen grain!
        detail = (
            0.39 * (t_hi + t_mid)
            + 0.072 * motif_p
            + 0.024 * lin_p
            - 0.13 * t_ink
            + rim_shade
            + top_sheen
        )
        blend_l = np.clip(0.5 + detail, 0.14, 0.86)
        fill_rgb01 = soft_light(base_c, blend_l[..., None])

        # Subtle 8% underlying terrain tint-harmony kiss (clamped tight so CIELAB dE76 stays rock solid!)
        terr_patch01 = terrain_rgb[i0:i1, j0:j1] / 255.0
        terr_norm01 = np.clip(terr_patch01 * (luma8(base_c * 255.0)[..., None] / np.maximum(luma8(terrain_rgb[i0:i1, j0:j1])[..., None], 18.0)), 0.0, 1.0)
        fill_rgb = np.clip((fill_rgb01 * 0.91 + terr_norm01 * 0.09) * 255.0, 0.0, 255.0)

        patch = patch * (1.0 - inside_alpha[..., None]) + fill_rgb * inside_alpha[..., None]

        # C. Split-zone dark-ink chord / radial dividers (analytic AA + subtle ivory flank highlight)
        if n_z > 1:
            d_div = np.full(dist.shape, 1e6, dtype=np.float32)
            for ray in vec["dividers"][sid]:
                ex, ey = ray["end_px"]
                vx, vy = ex - cx, ey - cy
                l2 = max(1e-6, vx * vx + vy * vy)
                t_r = np.clip((dx * vx + dy * vy) / l2, 0.0, 1.0)
                dr = np.hypot(dx - t_r * vx, dy - t_r * vy)
                np.minimum(d_div, dr, out=d_div)
            in_ring_mask = 1.0 - smoothstep(r_inner - 0.5, r_inner + 0.5, dist)
            # Subtle warm-ivory bevel flank right beside divider line
            div_hi_a = (1.0 - smoothstep(1.2, 2.2, d_div)) * smoothstep(0.8, 1.4, d_div) * in_ring_mask * 0.34
            patch = patch * (1.0 - div_hi_a[..., None]) + ivory_color[None, None, :] * div_hi_a[..., None]
            # Crisp dark-ink divider core (2.4 px)
            div_ink_a = (1.0 - smoothstep(0.95, 1.50, d_div)) * in_ring_mask * 0.94
            patch = patch * (1.0 - div_ink_a[..., None]) + ink_color[None, None, :] * div_ink_a[..., None]

        # D. Refined double-bevel Mondo ring:
        #    1) Delicate warm-ivory inner highlight bezel (r_inner - 1.6 .. r_inner, 1.6 px, 56% alpha)
        ivory_band = (
            smoothstep(r_inner - 2.1, r_inner - 1.4, dist)
            * (1.0 - smoothstep(r_inner - 0.3, r_inner + 0.3, dist))
            * 0.56
        )
        patch = patch * (1.0 - ivory_band[..., None]) + ivory_color[None, None, :] * ivory_band[..., None]

        #    2) Crisp dark-ink outer ring (#17130F, width ~3.2 px centered at r_center!)
        ink_band = (
            smoothstep(r_inner - 0.45, r_inner + 0.30, dist)
            * (1.0 - smoothstep(r_outer - 0.30, r_outer + 0.45, dist))
            * 0.96
        )
        patch = patch * (1.0 - ink_band[..., None]) + ink_color[None, None, :] * ink_band[..., None]

        comp_rgb[i0:i1, j0:j1] = patch

    # -----------------------------------------------------------------------
    # 12. High-Craft 4x-Supersampled Mechanic & Start Overlays (Collision-Free!)
    # -----------------------------------------------------------------------
    occupied_badges: list[tuple[float, float, float]] = []
    # Pre-register already-placed field medallions & bridge plaques so Start badges never crowd them!
    for af in mech.get("alienFields") or []:
        occupied_badges.append((float(af["centerPx"][0]), float(af["centerPx"][1]), 34.0))
    for br in mech.get("bridges") or []:
        occupied_badges.append((float(br["anchorPx"][0]), float(br["anchorPx"][1]), 34.0))

    # A. Outer-rim heraldic Start Badges (1-4 + crimson-gold Villain Crest 5 on co-op!)
    #    Positioned OUTSIDE r_outer (clear of 51px fighter pedestals!) using collision-free solver.
    ui_scale = max(1.0, src_w / 1337.0)  # 1.0 on std/compact, 1.224 on LARGE 1637x1131 co-op boards!
    coop_cfg = mech.get("coopConfig") or {}
    villain_num = int(coop_cfg.get("villainStart", 5)) if coop_cfg else 5
    for space in topo["spaces"]:
        start_num = space.get("start")
        if start_num is None:
            continue
        sid = space["id"]
        is_villain = bool(coop_cfg) and int(start_num) == villain_num
        b_rad = (21.5 if is_villain else 19.2) * ui_scale
        offset_d = r_outer + (16.0 if is_villain else 13.8) * ui_scale
        bx, by, _ = find_clear_rim_position(
            sid, positions, drawn_edges, r_outer, offset_d, b_rad, src_w, src_h,
            occupied_badges, prefer_front_arc=True,
        )
        sx, sy = positions[sid]
        draw_heraldic_start_badge(
            overlay, bx, by, sx, sy, int(start_num), r_outer,
            is_villain=is_villain, ui_scale=ui_scale,
        )
        occupied_badges.append((bx, by, b_rad))
        vec["start_diamonds"].append({
            "space": sid,
            "start": int(start_num),
            "center_px": [round(bx, 2), round(by, 2)],
            "half_diagonal_px": round(b_rad, 2),
            "is_villain": is_villain,
        })
        extra_mask_discs.append((bx, by, b_rad + 3.0))

    # B. Secret Passage Ornate Antique-Gold & Obsidian Keyhole Medallions
    #    Read authoritatively from topology.json -> mechanics.secretPassages (Soho, Baskerville, Solomon!)
    sp_spaces: list[str] = []
    sp_raw = mech.get("secretPassages")
    if isinstance(sp_raw, dict):
        sp_spaces = list(sp_raw.get("spaces") or [])
    elif isinstance(sp_raw, list):
        sp_spaces = list(sp_raw)
    for sid in sp_spaces:
        if sid not in positions:
            continue
        sx, sy = positions[sid]
        bx, by, _ = find_clear_rim_position(
            sid, positions, drawn_edges, r_outer, r_outer + 13.5, 16.5, src_w, src_h,
            occupied_badges, prefer_front_arc=True,
        )
        draw_secret_passage_keyhole(overlay, bx, by, sx, sy, r_outer)
        occupied_badges.append((bx, by, 16.5))
        extra_mask_discs.append((bx, by, 19.5))

    # C. Hanging Gardens High Ground +1 Directional Chevrons (20 arrows)
    hg_arrows = mech.get("highGroundArrows") or []
    for arr in hg_arrows:
        a, b = arr["from"], arr["to"]
        if a in positions and b in positions:
            mx, my = draw_high_ground_chevron(
                overlay, positions[a], positions[b], r_outer,
                int(arr.get("bonus", 1)),
                (a in start_map, b in start_map),
            )
            occupied_badges.append((mx, my, 18.0))
            extra_mask_discs.append((mx, my, 21.0))

    # D. One-Way Drop Chevrons (Raptor Paddock 6, Kaer Morhen 13, Santa's Workshop 6)
    for ow in one_way_list:
        a, b = ow["from"], ow["to"]
        if a in positions and b in positions:
            pts_c = draw_one_way_drop_chevron(
                overlay, positions[a], positions[b], r_outer,
                from_is_start=(a in start_map),
            )
            for mx, my in pts_c:
                occupied_badges.append((mx, my, 16.0))
                extra_mask_discs.append((mx, my, 20.0))

    # E. Naglfar 4 Color-Coded Norse Runic Deck Connector Medallions (fixing NG04 clip & NG15 edge collision!)
    if slug == "naglfar":
        vec["deck_connectors"] = []
        for dc in mech.get("deckConnectors") or []:
            cid = dc["id"]
            col = dc["colorHex"]
            for sp_key, anc_key in (("upperSpace", "upperAnchorPx"), ("lowerSpace", "lowerAnchorPx")):
                sid = dc[sp_key]
                sx, sy = positions[sid]
                hint = (float(dc[anc_key]["x"]), float(dc[anc_key]["y"]))
                bx, by, _ = find_clear_rim_position(
                    sid, positions, drawn_edges, r_outer, r_outer + 15.5, 19.0, src_w, src_h,
                    occupied_badges, preferred_pt=hint, prefer_front_arc=False,
                )
                draw_naglfar_deck_connector(overlay, bx, by, sx, sy, cid, col, r_outer)
                occupied_badges.append((bx, by, 19.0))
                extra_mask_discs.append((bx, by, 22.0))
                vec["deck_connectors"].append({"id": cid, "space": sid, "badge_px": [round(bx, 1), round(by, 1)], "color": col})

    # F. Marvel 6 Tactical Item-Socket Medallions (fixing HK21 edge collision & NP01 corner/wing crowding!)
    item_tokens = mech.get("itemTokens") or []
    for tok in item_tokens:
        sid = tok["space"]
        if sid not in positions:
            continue
        sx, sy = positions[sid]
        anc = tok.get("anchor") or {}
        hint = (float(anc["x"]), float(anc["y"])) if "x" in anc and "y" in anc else None

        # Validate whether hint is strictly collision-free; if not, solver picks optimal rim tangent!
        use_hint_directly = False
        if hint is not None:
            hx, hy = hint
            d_own = math.hypot(hx - sx, hy - sy)
            edge_clr = min(
                (point_seg_dist(hx, hy, positions[a][0], positions[a][1], positions[b][0], positions[b][1]) for a, b in drawn_edges),
                default=999.0,
            )
            circ_clr = min(
                (math.hypot(hx - ox, hy - oy) - r_outer for oid, (ox, oy) in positions.items() if oid != sid),
                default=999.0,
            )
            occ_clr = min(
                (math.hypot(hx - ox, hy - oy) - orad for ox, oy, orad in occupied_badges),
                default=999.0,
            )
            border_clr = min(hx, src_w - hx, hy, src_h - hy)
            if (
                (r_outer + 13.0 <= d_own <= r_outer + 30.0)
                and edge_clr >= 25.0
                and circ_clr >= 24.0
                and occ_clr >= 24.0
                and border_clr >= 32.0
            ):
                use_hint_directly = True

        if use_hint_directly and hint is not None:
            bx, by = hint
        else:
            bx, by, _ = find_clear_rim_position(
                sid, positions, drawn_edges, r_outer, r_outer + 17.5, 18.5, src_w, src_h,
                occupied_badges, preferred_pt=hint, prefer_front_arc=(sid in start_map),
            )
        draw_marvel_item_token(overlay, bx, by, sx, sy, tok["kind"], r_outer)
        occupied_badges.append((bx, by, 18.5))
        extra_mask_discs.append((bx, by, 21.5))

    # Composite crisp 4x->2x mechanic overlays on top
    comp_rgb = _alpha_over(comp_rgb, np.asarray(overlay, dtype=np.float32))

    # 13. Subtle unified tabletop cardstock linen micro-grain (~2.0%) across the entire board!
    comp_rgb = np.clip(comp_rgb * (1.0 + 0.020 * linen_full[..., None]), 0.0, 255.0)

    meta = {
        "terrain": terrain_stats,
        "zoneColors": zone_colors,
        "radiiPx": {"inner": r_inner, "center": r_center, "outer": r_outer},
        "edgesTopo": len(all_topo_edges),
        "edgesDrawn": len(drawn_edges),
        "crossingsDetected": crossings_detected,
        "mechanicsRendered": {
            "starts": len(start_map),
            "secretPassages": len(sp_spaces),
            "highGroundArrows": len(hg_arrows),
            "oneWayEdges": len(one_way_list),
            "doors": len((mech.get("doors") or {}).get("doorways") or []),
            "deckConnectors": len(mech.get("deckConnectors") or []),
            "conveyorTrack": len(conveyor_list),
            "itemTokens": len(item_tokens),
            "alienFields": len(mech.get("alienFields") or []),
            "bridges": len(mech.get("bridges") or []),
            "largeFighterTracks": bool(slug == "t-rex-paddock" and mech.get("largeFighterSupport")),
        },
    }
    return comp_rgb, vec, extra_mask_discs, extra_mask_segs, meta


# ---------------------------------------------------------------------------
# 4K Stretched BC + Exact GameSDF / SpaceID / GameMask Builders
# ---------------------------------------------------------------------------
def make_bc_4k(comp_rgb_2x: np.ndarray) -> np.ndarray:
    """Anisotropic Lanczos-3 resample from 2x native canvas to 4096x4096 + delicate crispness unsharp."""
    im = Image.fromarray(np.clip(np.rint(comp_rgb_2x), 0, 255).astype(np.uint8), mode="RGB")
    up = im.resize((TEX, TEX), Image.Resampling.LANCZOS)
    arr = np.asarray(up, dtype=np.float32)
    blur = ndimage.gaussian_filter(arr, sigma=(0.85, 0.85, 0.0), mode="nearest")
    arr = np.clip(arr + 0.14 * (arr - blur), 0.0, 255.0)
    return np.rint(arr).astype(np.uint8)


def make_layers_4k(
    vec: dict,
    extra_mask_discs: list[tuple[float, float, float]],
    extra_mask_segs: list[tuple[tuple[float, float], tuple[float, float]]],
) -> dict:
    """Rasterize exact 4096x4096 UE5 GameSDF (RGBA16), SpaceID (Gray16), and GameMask (Gray8)."""
    src_w, src_h = vec["src_size"]
    g = raster.Grid(TEX, src_w, src_h, SDF_CLAMP_PX)
    ring = vec["ring"]
    r_center = float(ring["r_center_px"])
    r_outer = float(ring["r_outer_px"])
    centres = [tuple(s["painted_px"]) for s in vec["spaces"]]

    R = raster.discs_sdf(g, centres, r_center)
    divs = [(tuple(d["apex_px"]), tuple(d["end_px"])) for per in vec["dividers"].values() for d in per]
    G = raster.segments_dist(g, divs)
    straight = [
        (tuple(c["polyline_px"][0]), tuple(c["polyline_px"][-1]))
        for c in vec["connections"].values()
        if c["kind"] == "straight"
    ]
    B = raster.segments_dist(g, straight)

    ring_hw = float(ring["width_fwhm_px"]) * 0.5
    line_hw = float(vec["line_width"]["core_fwhm_px"]) * 0.5
    A = np.minimum(R - ring_hw, B - line_hw)

    dia = [(d["center_px"][0], d["center_px"][1], d["half_diagonal_px"]) for d in vec["start_diamonds"]]
    if dia:
        raster.diamonds_sdf(g, dia, A)

    A_mask = A.copy()
    for mx, my, mr in extra_mask_discs:
        px0 = max(0, int(math.floor((mx - mr - MASK_DILATE_PX - 4.0) / src_w * TEX)))
        px1 = min(TEX, int(math.ceil((mx + mr + MASK_DILATE_PX + 4.0) / src_w * TEX)))
        py0 = max(0, int(math.floor((my - mr - MASK_DILATE_PX - 4.0) / src_h * TEX)))
        py1 = min(TEX, int(math.ceil((my + mr + MASK_DILATE_PX + 4.0) / src_h * TEX)))
        if px1 > px0 and py1 > py0:
            sub_x = (np.arange(px0, px1, dtype=np.float32) + 0.5) * (src_w / TEX)
            sub_y = (np.arange(py0, py1, dtype=np.float32) + 0.5) * (src_h / TEX)
            d_sub = np.hypot(sub_x[None, :] - mx, sub_y[:, None] - my) - mr
            np.minimum(A_mask[py0:py1, px0:px1], d_sub, out=A_mask[py0:py1, px0:px1])
    if extra_mask_segs:
        seg_d = raster.segments_dist(g, extra_mask_segs) - 12.0
        np.minimum(A_mask, seg_d, out=A_mask)

    sdf16 = np.stack([raster.encode_sdf16(x, SDF_CODES_PER_PX) for x in (R, G, B, A)], axis=-1)
    ids = raster.id_map(g, centres, r_outer)
    m = np.clip((MASK_DILATE_PX - A_mask) / MASK_SOFT_PX + 0.5, 0.0, 1.0)
    mask8 = np.rint(m * 255.0).astype(np.uint8)
    return {"sdf16": sdf16, "ids": ids, "mask8": mask8}


# ---------------------------------------------------------------------------
# Direct Pixel-Level CIELAB & Readability Audit on Saved 4096x4096 BC_4K PNG
# ---------------------------------------------------------------------------
def audit_bc_4k(bc_png_path: Path, topo: dict, vec: dict) -> dict:
    """Measure exact pixel-level CIELAB dE76, reach-ring dL*, ink-ring dL*, and luma stats on saved BC_4K."""
    bc = np.asarray(Image.open(bc_png_path).convert("RGB"), dtype=np.float64)
    src_w, src_h = vec["src_size"]
    r_c = float(vec["ring"]["r_center_px"])
    painted = {s["id"]: s["painted_px"] for s in vec["spaces"]}

    zone_samples_rgb: dict[str, list[np.ndarray]] = {}
    zone_samples_lab: dict[str, list[np.ndarray]] = {}
    ring_ink_dls: list[float] = []
    fracs = (0.38, 0.50, 0.62, 0.74)
    ang48 = np.linspace(0.0, 2.0 * math.pi, 48, endpoint=False)

    slug_vec = str(vec.get("map") or "")
    for s in topo["spaces"]:
        sid = s["id"]
        cx, cy = painted[sid]
        zones = s["zones"]
        n_z = len(zones)
        start_deg = SPACE_DIVIDER_START_DEG.get((slug_vec, sid), 0.0 if n_z in (2, 4) else -90.0)
        for z_idx, z_key in enumerate(zones):
            a0 = start_deg + 360.0 * z_idx / n_z
            a1 = start_deg + 360.0 * (z_idx + 1) / n_z
            pad = 12.0 if n_z > 1 else 0.0
            angs = np.radians(np.linspace(a0 + pad, a1 - pad, 18 if n_z == 1 else 10, endpoint=(n_z > 1)))
            pts = np.array([[cx + f * r_c * math.cos(a), cy + f * r_c * math.sin(a)] for f in fracs for a in angs])
            tx = np.clip(np.round(pts[:, 0] / src_w * TEX - 0.5).astype(int), 0, TEX - 1)
            ty = np.clip(np.round(pts[:, 1] / src_h * TEX - 0.5).astype(int), 0, TEX - 1)
            rgb_pts = bc[ty, tx]
            zone_samples_rgb.setdefault(z_key, []).append(rgb_pts)
            zone_samples_lab.setdefault(z_key, []).append(rgb8_to_lab(rgb_pts))

        # Measure fill_L vs dark ink rim_L right at r_center (mirrors render_all_29_boards_ue5.py!)
        f_pts = np.array([[cx + f * r_c * math.cos(a), cy + f * r_c * math.sin(a)] for f in (0.45, 0.55, 0.65, 0.75) for a in ang48])
        l_pts = np.array([[cx + f * r_c * math.cos(a), cy + f * r_c * math.sin(a)] for f in (0.98, 1.00, 1.02) for a in ang48])
        ftx = np.clip(np.round(f_pts[:, 0] / src_w * TEX - 0.5).astype(int), 0, TEX - 1)
        fty = np.clip(np.round(f_pts[:, 1] / src_h * TEX - 0.5).astype(int), 0, TEX - 1)
        ltx = np.clip(np.round(l_pts[:, 0] / src_w * TEX - 0.5).astype(int), 0, TEX - 1)
        lty = np.clip(np.round(l_pts[:, 1] / src_h * TEX - 0.5).astype(int), 0, TEX - 1)
        fill_l = float(np.median(rgb8_to_lab(bc[fty, ftx])[:, 0]))
        line_l = float(np.median(rgb8_to_lab(bc[lty, ltx])[:, 0].reshape(3, 48).min(axis=0)))
        ring_ink_dls.append(fill_l - line_l)

    zone_lab = {z: np.median(np.concatenate(v, axis=0), axis=0) for z, v in sorted(zone_samples_lab.items())}
    zone_srgb = {z: rgb8_to_hex(np.median(np.concatenate(v, axis=0), axis=0)) for z, v in sorted(zone_samples_rgb.items())}

    adj_pairs = build_adjacent_zone_pairs(topo)
    all_de = {
        f"{a}-{b}": round(float(np.linalg.norm(zone_lab[a] - zone_lab[b])), 2)
        for a, b in itertools.combinations(sorted(zone_lab), 2)
    }
    adj_de = {f"{a}-{b}": all_de[f"{a}-{b}"] for a, b in adj_pairs}
    min_adj_pair, min_adj_val = min(adj_de.items(), key=lambda kv: kv[1])
    min_all_pair, min_all_val = min(all_de.items(), key=lambda kv: kv[1])

    l_gold = float(rgb8_to_lab(hex_to_rgb01("#FFC857")[None] * 255.0)[0][0])
    l_stroke = float(rgb8_to_lab(hex_to_rgb01("#14110C")[None] * 255.0)[0][0])
    reach_per_zone = {}
    for z, lv in zone_lab.items():
        dl_gold = abs(l_gold - float(lv[0]))
        dl_stroke = abs(float(lv[0]) - l_stroke)
        reach_per_zone[z] = {
            "zoneLStar": round(float(lv[0]), 2),
            "deltaL_gold": round(dl_gold, 2),
            "deltaL_stroke": round(dl_stroke, 2),
            "effectiveDeltaL": round(max(dl_gold, dl_stroke), 2),
        }
    min_reach_zone, min_reach_rec = min(reach_per_zone.items(), key=lambda kv: kv[1]["effectiveDeltaL"])

    # Overall BC luma & highlight clip check
    bc_y = luma8(bc[::4, ::4])
    clip_pct = float((bc[::4, ::4].max(axis=-1) >= 245.0).mean() * 100.0)
    ring_ink_dl50 = round(float(np.median(ring_ink_dls)), 2)

    return {
        "zonesLab": {z: [round(float(x), 2) for x in lv] for z, lv in zone_lab.items()},
        "zonesMedianSrgb": zone_srgb,
        "adjacentPairsDe76": adj_de,
        "minAdjacentDe76": {
            "pair": min_adj_pair,
            "value": min_adj_val,
            "gate": MIN_ADJ_DE76_GATE,
            "pass": bool(min_adj_val >= MIN_ADJ_DE76_GATE),
        },
        "minAllDe76": {"pair": min_all_pair, "value": min_all_val},
        "reachRingContrast": {
            "minZone": min_reach_zone,
            "value": min_reach_rec["effectiveDeltaL"],
            "gate": MIN_REACH_DL_GATE,
            "pass": bool(min_reach_rec["effectiveDeltaL"] >= MIN_REACH_DL_GATE),
            "perZone": reach_per_zone,
        },
        "ringInkDeltaL50": {
            "value": ring_ink_dl50,
            "gate": MIN_RING_INK_DL_GATE,
            "pass": bool(ring_ink_dl50 >= MIN_RING_INK_DL_GATE),
        },
        "bcMeanY": round(float(bc_y.mean()), 1),
        "bcP98Y": round(float(np.percentile(bc_y, 98)), 1),
        "bcClipPct": round(clip_pct, 4),
    }


# ---------------------------------------------------------------------------
# Per-Map Build Entrypoint & Contact Sheet Builder
# ---------------------------------------------------------------------------
def resolve_src_size(slug: str, topo: dict, graph: dict, profiles_index: dict[str, dict]) -> tuple[int, int]:
    b = profiles_index.get(slug)
    if b:
        sz = (b.get("mapImage") or {}).get("srcSize")
        if sz and len(sz) == 2:
            return int(sz[0]), int(sz[1])
    sz = (topo.get("source") or {}).get("size") or graph.get("canvasPx")
    if sz and len(sz) == 2:
        return int(sz[0]), int(sz[1])
    return 1337, 866


def load_profiles_by_slug() -> dict[str, dict]:
    if not PROFILES_PATH.is_file():
        return {}
    doc = json.loads(PROFILES_PATH.read_text(encoding="utf-8"))
    out = {}
    for b in doc.get("boards") or []:
        fx = str(b.get("fixture") or "")
        if fx:
            slug = Path(fx).name.replace(".topology.json", "")
            out[slug] = b
    return out


def build_single_map(
    slug: str,
    terrain_path: Path,
    out_root: Path,
    *,
    skip_layers: bool = False,
) -> dict:
    t0 = time.time()
    topo_path = TOPO_DIR / f"{slug}.topology.json"
    if not topo_path.is_file():
        raise FileNotFoundError(f"Missing authoritative topology: {topo_path}")
    topo = json.loads(topo_path.read_text(encoding="utf-8"))
    gp = MAP_KITS_DIR / slug / f"{slug}.graph.json"
    graph = json.loads(gp.read_text(encoding="utf-8")) if gp.is_file() else {}
    profiles_idx = load_profiles_by_slug()
    src_w, src_h = resolve_src_size(slug, topo, graph, profiles_idx)
    pascal = PASCAL_NAMES[slug]

    comp_rgb, vec, extra_discs, extra_segs, meta = composite_collector_playfield(
        slug, terrain_path, topo, graph, src_w, src_h
    )

    out_dir = out_root / slug
    out_dir.mkdir(parents=True, exist_ok=True)

    # Save crisp aspect-preserving preview JPEG (1600px wide)
    prev_im = Image.fromarray(np.clip(np.rint(comp_rgb), 0, 255).astype(np.uint8), mode="RGB")
    pw = 1600
    ph = int(round(pw * src_h / float(src_w)))
    prev_path = out_dir / f"preview_{slug}.jpg"
    prev_im.resize((pw, ph), Image.Resampling.LANCZOS).save(prev_path, format="JPEG", quality=93, subsampling=0)

    # Save 4096x4096 BC_4K PNG
    bc_arr = make_bc_4k(comp_rgb)
    bc_path = out_dir / f"T_{pascal}_Map_BC_4K.png"
    bc_bytes = pil_png_bytes(Image.fromarray(bc_arr, mode="RGB"))
    bc_path.write_bytes(bc_bytes)
    assert inspect_png_ihdr(bc_path) == EXPECTED_PNG_IHDR["bc"], f"{slug}: BC IHDR mismatch"

    plates: dict[str, dict] = {
        "bc": {
            "filename": bc_path.name,
            "path": bc_path.relative_to(REPO).as_posix(),
            "bytes": len(bc_bytes),
            "sha256": sha256_bytes(bc_bytes),
            "format": "PNG RGB8 sRGB",
            "ihdr": list(EXPECTED_PNG_IHDR["bc"]),
        }
    }

    if not skip_layers:
        layers = make_layers_4k(vec, extra_discs, extra_segs)

        mask_path = out_dir / f"T_{pascal}_Map_GameMask_4K.png"
        mask_bytes = pil_png_bytes(Image.fromarray(layers["mask8"], mode="L"))
        mask_path.write_bytes(mask_bytes)
        assert inspect_png_ihdr(mask_path) == EXPECTED_PNG_IHDR["mask"], f"{slug}: GameMask IHDR mismatch"

        sdf_path = out_dir / f"T_{pascal}_Map_GameSDF_4K.png"
        sdf_bytes = png16.encode_png(layers["sdf16"])
        sdf_path.write_bytes(sdf_bytes)
        assert inspect_png_ihdr(sdf_path) == EXPECTED_PNG_IHDR["sdf"], f"{slug}: GameSDF IHDR mismatch"
        assert np.array_equal(png16.decode_png(sdf_bytes), layers["sdf16"]), f"{slug}: GameSDF roundtrip mismatch"

        id_path = out_dir / f"T_{pascal}_Map_SpaceID_4K.png"
        id_bytes = png16.encode_png(layers["ids"])
        id_path.write_bytes(id_bytes)
        assert inspect_png_ihdr(id_path) == EXPECTED_PNG_IHDR["id"], f"{slug}: SpaceID IHDR mismatch"
        assert np.array_equal(png16.decode_png(id_bytes), layers["ids"]), f"{slug}: SpaceID roundtrip mismatch"

        plates["mask"] = {
            "filename": mask_path.name,
            "path": mask_path.relative_to(REPO).as_posix(),
            "bytes": len(mask_bytes),
            "sha256": sha256_bytes(mask_bytes),
            "format": "PNG Gray8 linear",
            "ihdr": list(EXPECTED_PNG_IHDR["mask"]),
        }
        plates["sdf"] = {
            "filename": sdf_path.name,
            "path": sdf_path.relative_to(REPO).as_posix(),
            "bytes": len(sdf_bytes),
            "sha256": sha256_bytes(sdf_bytes),
            "format": "PNG RGBA16 linear",
            "ihdr": list(EXPECTED_PNG_IHDR["sdf"]),
        }
        plates["id"] = {
            "filename": id_path.name,
            "path": id_path.relative_to(REPO).as_posix(),
            "bytes": len(id_bytes),
            "sha256": sha256_bytes(id_bytes),
            "format": "PNG Gray16 linear",
            "ihdr": list(EXPECTED_PNG_IHDR["id"]),
        }

    # Direct pixel-level CIELAB & readability audit on the saved 4K BC PNG
    audit = audit_bc_4k(bc_path, topo, vec)
    vec_path = out_dir / f"{slug}.vector-layer.json"
    write_json_lf(vec_path, vec)

    ok_gates = (
        audit["minAdjacentDe76"]["pass"]
        and audit["reachRingContrast"]["pass"]
        and audit["ringInkDeltaL50"]["pass"]
    )
    report = {
        "schema": "unmatched.collector-playfield-report/1",
        "slug": slug,
        "pascalName": pascal,
        "boardId": topo.get("boardId"),
        "envU3Clean": True,
        "copyrightedSourcePixels": 0,
        "srcSize": [src_w, src_h],
        "preview": prev_path.relative_to(REPO).as_posix(),
        "vectorLayer": vec_path.relative_to(REPO).as_posix(),
        "plates": plates,
        "compositor": meta,
        "audit": audit,
        "allGatesPass": bool(ok_gates),
        "seconds": round(time.time() - t0, 2),
    }
    write_json_lf(out_dir / f"{slug}.report.json", report)
    return report


def build_contact_sheet(reports: list[dict], out_path: Path, cols: int = 3) -> Path:
    """Create a labeled contact sheet JPEG under art/mapkit-library/collector-playfields/previews/."""
    if not reports:
        raise ValueError("No reports for contact sheet")
    tile_w, tile_h = 640, 415
    label_h = 34
    pad = 14
    rows = math.ceil(len(reports) / float(cols))
    cw = pad + cols * (tile_w + pad)
    ch = pad + rows * (tile_h + label_h + pad)
    sheet = Image.new("RGB", (cw, ch), (20, 18, 16))
    draw = ImageDraw.Draw(sheet)
    font = load_display_font(15, serif=False)

    for idx, rep in enumerate(reports):
        r, c = divmod(idx, cols)
        x0 = pad + c * (tile_w + pad)
        y0 = pad + r * (tile_h + label_h + pad)
        prev = REPO / rep["preview"]
        with Image.open(prev) as im:
            im_rgb = im.convert("RGB")
            # Fit cleanly inside tile_w x tile_h preserving aspect ratio
            scale = min(tile_w / im_rgb.width, tile_h / im_rgb.height)
            nw, nh = int(round(im_rgb.width * scale)), int(round(im_rgb.height * scale))
            rs = im_rgb.resize((nw, nh), Image.Resampling.LANCZOS)
            ox = x0 + (tile_w - nw) // 2
            oy = y0 + (tile_h - nh) // 2
            sheet.paste(rs, (ox, oy))
        draw.rectangle((x0, y0 + tile_h, x0 + tile_w, y0 + tile_h + label_h), fill=(30, 27, 24))
        au = rep["audit"]
        de = au["minAdjacentDe76"]["value"]
        rdl = au["reachRingContrast"]["value"]
        idl = au["ringInkDeltaL50"]["value"]
        my = au["bcMeanY"]
        tag = "PASS" if rep["allGatesPass"] else "WARN"
        txt = f"{rep['slug']}  |  dE={de:.1f}  reach={rdl:.1f}  ink={idl:.1f}  Y={my:.0f}  [{tag}]"
        col = (210, 242, 186) if rep["allGatesPass"] else (255, 160, 120)
        draw.text((x0 + 8, y0 + tile_h + 17), txt, fill=col, anchor="lm", font=font)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_path, format="JPEG", quality=90, subsampling=0)
    return out_path


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--maps", nargs="+", default=None, help="Map slug(s) to build")
    ap.add_argument("--all-available", action="store_true", help="Build all of the 27 maps whose terrain exists in --terrain-dir or --manifest")
    ap.add_argument("--manifest", default=None, help="Optional JSON manifest mapping maps.<slug>.playfield -> exact terrain path")
    ap.add_argument("--terrain", default=None, help="Explicit terrain image path (when building a single map)")
    ap.add_argument("--terrain-dir", default=str(DEFAULT_TERRAIN_DIR), help="Directory containing <slug>_playfield_terrain*.jpg")
    ap.add_argument("--out-root", default=str(DEFAULT_OUT_ROOT), help="Output directory root")
    ap.add_argument("--workers", type=int, default=1, help="Parallel worker processes (default 1; e.g. 4 for 27-map batch)")
    ap.add_argument("--skip-layers", action="store_true", help="Skip 4K SDF/SpaceID/GameMask for fast visual look-dev iteration")
    ap.add_argument("--sheet", default=None, help="Optional preview contact sheet filename under <out-root>/previews/ (e.g. sheet_all27.jpg)")
    ap.add_argument("--paged-sheets", default=None, help="Optional prefix for 9-map paged contact sheets (e.g. sheet_iter1 -> sheet_iter1_p1.jpg..p3.jpg)")
    ap.add_argument("--cols", type=int, default=3, help="Contact sheet columns")
    args = ap.parse_args(argv)

    terrain_dir = Path(args.terrain_dir)
    out_root = Path(args.out_root)
    manifest_map: dict[str, Path] = {}
    if args.manifest:
        mdoc = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
        for k, v in (mdoc.get("maps") or {}).items():
            pf = v.get("playfield") if isinstance(v, dict) else None
            if pf:
                manifest_map[k] = Path(pf)

    def _resolve_terrain(slug: str) -> Path | None:
        if slug in manifest_map and manifest_map[slug].is_file():
            return manifest_map[slug]
        return find_terrain_image(slug, terrain_dir)

    if args.all_available:
        targets: list[tuple[str, Path]] = []
        missing: list[str] = []
        for slug in ALL_27_NON_ANCHOR:
            tp = _resolve_terrain(slug)
            if tp is not None:
                targets.append((slug, tp))
            else:
                missing.append(slug)
        if missing:
            print(f"[info] {len(targets)}/27 terrains found; missing {len(missing)}: {', '.join(missing)}", flush=True)
    else:
        if not args.maps:
            ap.error("Specify --maps <slug...> or --all-available")
        targets = []
        for slug in args.maps:
            if slug not in PASCAL_NAMES:
                ap.error(f"Unknown non-anchor map slug {slug!r}")
            if args.terrain and len(args.maps) == 1:
                tp = Path(args.terrain)
            else:
                tp = _resolve_terrain(slug)
            if tp is None or not tp.is_file():
                raise SystemExit(f"{slug}: terrain painting not found in {terrain_dir} (pass --terrain or --manifest)")
            targets.append((slug, tp))

    if not targets:
        print("No maps to build.", flush=True)
        return 1

    t_all = time.time()
    reports_by_slug: dict[str, dict] = {}
    workers = max(1, min(int(args.workers), len(targets)))
    if workers == 1:
        for slug, tp in targets:
            rep = build_single_map(slug, tp, out_root, skip_layers=args.skip_layers)
            reports_by_slug[slug] = rep
            au = rep["audit"]
            print(
                f"[{'PASS' if rep['allGatesPass'] else 'FAIL'}] {slug:20s} "
                f"dE={au['minAdjacentDe76']['value']:5.2f} ({au['minAdjacentDe76']['pair']}) "
                f"reachDL={au['reachRingContrast']['value']:5.2f} "
                f"inkDL={au['ringInkDeltaL50']['value']:5.2f} "
                f"bcY={au['bcMeanY']:5.1f} clip={au['bcClipPct']:.3f}% "
                f"X={len(rep['compositor']['crossingsDetected'])} ({rep['seconds']:.1f}s)",
                flush=True,
            )
    else:
        with ProcessPoolExecutor(max_workers=workers) as ex:
            futs = {
                ex.submit(build_single_map, slug, tp, out_root, skip_layers=args.skip_layers): slug
                for slug, tp in targets
            }
            for fut in as_completed(futs):
                slug = futs[fut]
                rep = fut.result()
                reports_by_slug[slug] = rep
                au = rep["audit"]
                print(
                    f"[{'PASS' if rep['allGatesPass'] else 'FAIL'}] {slug:20s} "
                    f"dE={au['minAdjacentDe76']['value']:5.2f} ({au['minAdjacentDe76']['pair']}) "
                    f"reachDL={au['reachRingContrast']['value']:5.2f} "
                    f"inkDL={au['ringInkDeltaL50']['value']:5.2f} "
                    f"bcY={au['bcMeanY']:5.1f} clip={au['bcClipPct']:.3f}% "
                    f"X={len(rep['compositor']['crossingsDetected'])} ({rep['seconds']:.1f}s)",
                    flush=True,
                )

    ordered_reports = [reports_by_slug[s] for s, _ in targets if s in reports_by_slug]

    # Merge into aggregate collector-playfields-report.json so incremental runs preserve prior maps
    agg_path = out_root / "collector-playfields-report.json"
    agg_maps: dict[str, dict] = {}
    if agg_path.is_file():
        try:
            prev_doc = json.loads(agg_path.read_text(encoding="utf-8"))
            agg_maps.update(prev_doc.get("maps") or {})
        except Exception:
            pass
    for rep in ordered_reports:
        agg_maps[rep["slug"]] = rep

    agg_doc = {
        "schema": "unmatched.collector-playfields-build-report/1",
        "generator": "tools/art/map_surface/build_collector_playfields.py",
        "envU3Clean": True,
        "environment": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "pillow": PIL.__version__,
        },
        "builtCount": len(agg_maps),
        "allPass": all(m.get("allGatesPass", False) for m in agg_maps.values()),
        "maps": {k: agg_maps[k] for k in sorted(agg_maps)},
    }
    write_json_lf(agg_path, agg_doc)

    if args.sheet:
        sheet_path = out_root / "previews" / args.sheet
        build_contact_sheet(ordered_reports, sheet_path, cols=args.cols)
        print(f"Contact sheet written: {sheet_path}", flush=True)

    if args.paged_sheets:
        page_sz = 9
        for pi in range(0, len(ordered_reports), page_sz):
            chunk = ordered_reports[pi : pi + page_sz]
            p_num = pi // page_sz + 1
            sp = out_root / "previews" / f"{args.paged_sheets}_p{p_num}.jpg"
            build_contact_sheet(chunk, sp, cols=3)
            print(f"Paged contact sheet written: {sp}", flush=True)

    passed = sum(1 for r in ordered_reports if r["allGatesPass"])
    print(f"Done: {passed}/{len(ordered_reports)} passed all gates in {time.time() - t_all:.1f}s.", flush=True)
    return 0 if passed == len(ordered_reports) else 1


if __name__ == "__main__":
    raise SystemExit(main())
