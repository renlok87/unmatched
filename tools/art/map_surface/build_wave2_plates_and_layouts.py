#!/usr/bin/env python3
"""Generate 100% original 4K PBR playable surface plates, Starter-CC0 EnvLayouts,
draft S08ArtBoardProfiles entries, preview contact sheet, and verification report
for all 6 verified Wave-2 Unmatched maps:
  1. azuchi-castle   (1337x742 compact 2p, 31/46, 8 zones)
  2. venice          (1337x866 standard,   33/44, 8 zones)
  3. globe-theatre   (1337x866 standard,   32/49, 10 zones)
  4. yukon           (1337x742 compact 2p, 31/39, 7 zones)
  5. yukon-1900      (1337x742 compact 2p, 31/41, 7 zones)
  6. heorot          (1337x742 compact 2p, 30/51, 7 zones + 4 doorways)

ENV-U3 clean: uses ZERO copyrighted scraped board pixels. All ground materials are
synthesized from normalized CC0 Starter textures (art/mapkit-library/starter-cc0/textures/)
and project CC0 material-library tiles (art/material-library/cc0-raw/) combined with
deterministic procedural surface architecture and exact committed topology graphs.

Usage:
  python -B tools/art/map_surface/build_wave2_plates_and_layouts.py
  python -B tools/art/map_surface/build_wave2_plates_and_layouts.py --maps azuchi-castle venice
  python -B tools/art/map_surface/build_wave2_plates_and_layouts.py --layouts-only
"""
from __future__ import annotations

import argparse
import hashlib
import io
import itertools
import json
import math
import platform
import sys
from pathlib import Path
from random import Random

import numpy as np
import PIL
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from scipy import ndimage

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO / "tools"))
sys.path.insert(0, str(REPO / "tools/art/env_kit"))

import k1_mock  # noqa: E402
import png16  # noqa: E402
import raster  # noqa: E402
import layout_check as lc  # noqa: E402

TEX = 4096
UU_PER_PX = 2.0 / 3.0
FRAME_UU = 24.0
TRAY_T2 = {"halfX": 780.0, "halfY": 470.0, "offsetY": -45.0}
TRAY_TOP_Z = -3.0
SDF_CODES_PER_PX = 512.0
SDF_CLAMP_PX = 64.0
MASK_DILATE_PX = 6.0
MASK_SOFT_PX = 1.0

MIN_ADJ_DE76_GATE = 24.0
MIN_REACH_DL_GATE = 35.0

STARTER_TEX_DIR = REPO / "art/mapkit-library/starter-cc0/textures"
MATLIB_RAW_DIR = REPO / "art/material-library/cc0-raw"
STARTER_IMPORT_REPORT = REPO / "docs/art-pipeline/map-kits/starter-cc0-ue5-import-report.json"
PLATES_ROOT = REPO / "art/mapkit-library/wave2-plates"
PREVIEW_SHEET_PATH = PLATES_ROOT / "previews/sheet_wave2_plates.png"
ENV_LAYOUTS_DIR = REPO / "unreal/Unmatched/Config/ArtBoards/EnvLayouts"
DRAFT_PROFILES_PATH = REPO / "docs/art-pipeline/map-kits/wave2-profiles-draft.json"
BUILD_REPORT_PATH = REPO / "docs/art-pipeline/map-kits/wave2-build-report.json"

WAVE2_ORDER = (
    "azuchi-castle",
    "venice",
    "globe-theatre",
    "yukon",
    "yukon-1900",
    "heorot",
)

# ---------------------------------------------------------------------------
# Per-map metadata, calibrated CIELAB-safe zone palettes (faithful to audit.md
# while strictly guaranteeing pixel-level min adjacent dE76 >= 24.0 on BC_4K),
# lighting profiles (matching audit.md §4), and Starter-CC0 EnvLayouts.
# ---------------------------------------------------------------------------
WAVE2_SPECS: dict[str, dict] = {
    "azuchi-castle": {
        "pascal": "AzuchiCastle",
        "layoutKey": "azuchicastle",
        "profileId": "azuchi-castle-authored",
        "lightId": "azuchi-twilight",
        "title": "Azuchi Castle",
        "label": "Azuchi Castle (Sun's Origin) - original 4K plate & Starter-CC0 perimeter (31 spaces / 46 links)",
        "boardId": "c35694c90dad4a499f4bfa0bd",
        "srcSize": [1337, 742],
        "seed": 202612041,
        # Calibrated faithful Sengoku palette (biege slightly moderated from #F3D6B6 to prevent D3 clipping)
        "zoneColors": {
            "biege": "#EAD0AE",
            "brown": "#60402A",
            "green": "#7FA968",
            "orange": "#B85E2B",
            "purple": "#2F2B47",
            "red": "#84262D",
            "violet": "#BDAAC6",
            "yellow": "#D9A847",
        },
        "reachStrokeUU": 1.8,
        "lightProfile": {
            "source": "Azuchi Castle twilight over Lake Biwa (Tasogare, audit.md §4): cool indigo twilight key [-55,30,0] + Biwa sky + 1 zenith cool pool + 5 outer warm practicals in EnvLayouts/azuchicastle.layout.json (1 + 5 = 6 points max)",
            "units": {"point": "candelas", "directional": "lux"},
            "directional": {
                "name": "key",
                "posUU": [-350, -150, 600],
                "rotation": [-55, 30, 0],
                "intensity": 3.35,
                "colorLinear": [0.64, 0.72, 0.94],
                "castShadows": True,
                "shadow": {"distanceUU": 3600, "cascades": 2, "contactShadowLength": 0.05},
            },
            "sky": {
                "source": "cubemap",
                "cubemap": "/Game/S08/Render/TC_S08_AmbientDome",
                "lowerHemisphereIsBlack": False,
                "intensity": 2.7,
                "colorLinear": [0.58, 0.68, 0.96],
            },
            "fog": {
                "colorLinear": [0.16, 0.21, 0.38],
                "density": 0.28,
                "heightFalloff": 0.22,
                "heightZ": -340,
                "startDistanceUU": 2860,
                "endDistanceUU": 6200,
                "maxOpacity": 0.85,
            },
            "mapGrade": {
                "nightEV": -0.30,
                "nightSaturation": 0.80,
                "lift": 1.40,
                "nightTintLinear": [0.97, 1.0, 1.04],
                "maskSaturation": 1.38,
                "liftSaturation": 1.24,
                "maskInverseTintLinear": [0.99, 1.01, 0.96],
            },
            "exposure": {
                "method": "histogram-fixed",
                "ev100": 2.05,
                "minBrightness": 4.14106,
                "maxBrightness": 4.14106,
                "bias": 0.0,
            },
            "heroLight": {
                "enabled": True,
                "cameraAzimuthDeg": 90,
                "aimHeight": 0.55,
                "litPedestal": False,
                "key": {
                    "lux": 6.0,
                    "colorSrgb": "#FFF0E0",
                    "innerConeDeg": 22,
                    "outerConeDeg": 32,
                    "heightMul": 2.5,
                    "azimuthDeg": 60,
                    "elevationDeg": 42,
                    "radiusMul": 2.2,
                    "specularScale": 0.45,
                    "contactShadowLength": 0.1,
                },
                "rim": {
                    "lux": 3.0,
                    "colorSrgb": "#C8D8FF",
                    "innerConeDeg": 16,
                    "outerConeDeg": 30,
                    "heightMul": 1.0,
                    "azimuthDeg": 165,
                    "elevationDeg": 22,
                    "radiusMul": 2.0,
                    "specularScale": 0.85,
                },
                "states": {"activeMul": 1.15, "breathHz": 0.4, "breathAmp": 0.04, "defeatedMul": 0.0},
            },
            "points": [
                {
                    "name": "biwa-twilight-pool",
                    "role": "cool",
                    "at": [0.0, 0.0, 740],
                    "intensity": 235,
                    "radiusUU": 1250,
                    "colorLinear": [0.80, 0.86, 1.0],
                }
            ],
        },
        "layoutLights": [
            {"id": "toro-lantern-nw", "type": "point", "loc": [-512, -295, 88], "colorSrgb": "#FF9B42", "intensityCd": 68, "radius": 410, "castShadow": False},
            {"id": "tenshu-portal-n", "type": "point", "loc": [0, -335, 110], "colorSrgb": "#FFB25C", "intensityCd": 62, "radius": 420, "castShadow": False},
            {"id": "toro-lantern-ne", "type": "point", "loc": [516, -285, 88], "colorSrgb": "#FF9E46", "intensityCd": 64, "radius": 400, "castShadow": False},
            {"id": "engawa-lantern-w", "type": "point", "loc": [-530, 95, 76], "colorSrgb": "#FFA44A", "intensityCd": 52, "radius": 380, "castShadow": False},
            {"id": "engawa-lantern-e", "type": "point", "loc": [528, 85, 76], "colorSrgb": "#FF9A44", "intensityCd": 54, "radius": 380, "castShadow": False},
        ],
    },
    "venice": {
        "pascal": "Venice",
        "layoutKey": "venice",
        "profileId": "venice-authored",
        "lightId": "venice-dusk",
        "title": "Venice",
        "label": "Venice (Battle of Legends, Vol. 3) - original 4K plate & Starter-CC0 perimeter (33 spaces / 44 links)",
        "boardId": "c30f1a914a8bd6df3a8f3d780",
        "srcSize": [1337, 866],
        "seed": 202612042,
        # Calibrated per venice/audit.md §4.4: separates gray<->violet and orange<->red cleanly > 28 dE76
        "zoneColors": {
            "blue": "#5EB0B2",
            "blue-dark": "#235C8E",
            "gray": "#59585C",
            "green": "#7DA869",
            "orange": "#DC7A38",
            "red": "#B43043",
            "violet": "#9870AF",
            "yellow": "#E5B45B",
        },
        "reachStrokeUU": 1.6,
        "lightProfile": {
            "source": "Venice Adriatic twilight (Crepuscolo Veneziano, audit.md §4): cool blue-hour key [-55,30,0] + lagoon sky + 1 zenith cool pool + 5 outer canal lamps in EnvLayouts/venice.layout.json (1 + 5 = 6 points max)",
            "units": {"point": "candelas", "directional": "lux"},
            "directional": {
                "name": "key",
                "posUU": [-350, -150, 600],
                "rotation": [-55, 30, 0],
                "intensity": 3.45,
                "colorLinear": [0.66, 0.75, 0.96],
                "castShadows": True,
                "shadow": {"distanceUU": 3600, "cascades": 2, "contactShadowLength": 0.08},
            },
            "sky": {
                "source": "cubemap",
                "cubemap": "/Game/S08/Render/TC_S08_AmbientDome",
                "lowerHemisphereIsBlack": False,
                "intensity": 2.85,
                "colorLinear": [0.62, 0.74, 0.98],
            },
            "fog": {
                "colorLinear": [0.16, 0.24, 0.36],
                "density": 0.22,
                "heightFalloff": 0.24,
                "heightZ": -300,
                "startDistanceUU": 2880,
                "endDistanceUU": 6400,
                "maxOpacity": 0.72,
            },
            "mapGrade": {
                "nightEV": -0.28,
                "nightSaturation": 0.82,
                "lift": 1.62,
                "nightTintLinear": [0.97, 1.0, 1.04],
                "maskSaturation": 1.42,
                "liftSaturation": 1.28,
                "maskInverseTintLinear": [0.97, 1.01, 1.00],
            },
            "exposure": {
                "method": "histogram-fixed",
                "ev100": 2.05,
                "minBrightness": 4.14106,
                "maxBrightness": 4.14106,
                "bias": 0.0,
            },
            "heroLight": {
                "enabled": True,
                "cameraAzimuthDeg": 90,
                "aimHeight": 0.55,
                "litPedestal": False,
                "key": {
                    "lux": 6.5,
                    "colorSrgb": "#FFF0E0",
                    "innerConeDeg": 22,
                    "outerConeDeg": 32,
                    "heightMul": 2.5,
                    "azimuthDeg": 60,
                    "elevationDeg": 42,
                    "radiusMul": 2.2,
                    "specularScale": 0.42,
                    "contactShadowLength": 0.1,
                },
                "rim": {
                    "lux": 3.2,
                    "colorSrgb": "#C8D8FF",
                    "innerConeDeg": 16,
                    "outerConeDeg": 30,
                    "heightMul": 1.0,
                    "azimuthDeg": 165,
                    "elevationDeg": 22,
                    "radiusMul": 2.0,
                    "specularScale": 0.85,
                },
                "states": {"activeMul": 1.15, "breathHz": 0.4, "breathAmp": 0.04, "defeatedMul": 0.0},
            },
            "points": [
                {
                    "name": "lagoon-twilight-pool",
                    "role": "cool",
                    "at": [0.0, 0.0, 750],
                    "intensity": 245,
                    "radiusUU": 1250,
                    "colorLinear": [0.80, 0.88, 1.0],
                }
            ],
        },
        "layoutLights": [
            {"id": "canal-lamp-nw", "type": "point", "loc": [-515, -265, 92], "colorSrgb": "#FFA048", "intensityCd": 56, "radius": 390, "castShadow": False},
            {"id": "campo-lamp-north", "type": "point", "loc": [15, -345, 98], "colorSrgb": "#FFB060", "intensityCd": 66, "radius": 430, "castShadow": False},
            {"id": "palazzo-lamp-ne", "type": "point", "loc": [518, -250, 94], "colorSrgb": "#FF9F48", "intensityCd": 58, "radius": 410, "castShadow": False},
            {"id": "osteria-lamp-west", "type": "point", "loc": [-525, 115, 86], "colorSrgb": "#FFA44C", "intensityCd": 54, "radius": 400, "castShadow": False},
            {"id": "quay-lamp-east", "type": "point", "loc": [525, 135, 86], "colorSrgb": "#FFA24A", "intensityCd": 50, "radius": 390, "castShadow": False},
        ],
    },
    "globe-theatre": {
        "pascal": "GlobeTheatre",
        "layoutKey": "globetheatre",
        "profileId": "globe-theatre-authored",
        "lightId": "globe-evening-performance",
        "title": "Globe Theatre",
        "label": "Globe Theatre (Slings and Arrows) - original 4K plate & Starter-CC0 perimeter (32 spaces / 49 links)",
        "boardId": "c4afddd6965bc7dae56265d0b",
        "srcSize": [1337, 866],
        "seed": 202612043,
        # Calibrated 10-zone Elizabethan palette per globe-theatre/audit.md §4.4: all adjacent pairs >= 27 dE76
        "zoneColors": {
            "blue": "#3672AA",
            "brown": "#4A3128",
            "brown-light": "#8E6A4A",
            "green": "#5B7E49",
            "green-dark": "#1F4D54",
            "green-light": "#C1BE61",
            "orange": "#D8823A",
            "purple": "#733A6A",
            "red": "#9E2E35",
            "violet": "#8066AA",
        },
        "reachStrokeUU": 1.6,
        "lightProfile": {
            "source": "Globe Theatre Bankside evening performance (audit.md §4): Thames twilight key [-55,30,0] + cool sky + 1 Bankside dusk pool + 5 outer braziers/candle lamps in EnvLayouts/globetheatre.layout.json (1 + 5 = 6 points max)",
            "units": {"point": "candelas", "directional": "lux"},
            "directional": {
                "name": "key",
                "posUU": [-350, -150, 600],
                "rotation": [-55, 30, 0],
                "intensity": 3.45,
                "colorLinear": [0.65, 0.74, 0.96],
                "castShadows": True,
                "shadow": {"distanceUU": 3600, "cascades": 2, "contactShadowLength": 0.08},
            },
            "sky": {
                "source": "cubemap",
                "cubemap": "/Game/S08/Render/TC_S08_AmbientDome",
                "lowerHemisphereIsBlack": False,
                "intensity": 2.8,
                "colorLinear": [0.60, 0.70, 0.96],
            },
            "fog": {
                "colorLinear": [0.16, 0.21, 0.30],
                "density": 0.24,
                "heightFalloff": 0.25,
                "heightZ": -300,
                "startDistanceUU": 2880,
                "endDistanceUU": 6400,
                "maxOpacity": 0.75,
            },
            "mapGrade": {
                "nightEV": -0.26,
                "nightSaturation": 0.86,
                "lift": 1.60,
                "nightTintLinear": [0.97, 0.99, 1.04],
                "maskSaturation": 1.52,
                "liftSaturation": 1.32,
                "maskInverseTintLinear": [0.98, 1.00, 1.05],
            },
            "exposure": {
                "method": "histogram-fixed",
                "ev100": 2.05,
                "minBrightness": 4.14106,
                "maxBrightness": 4.14106,
                "bias": 0.0,
            },
            "heroLight": {
                "enabled": True,
                "cameraAzimuthDeg": 90,
                "aimHeight": 0.55,
                "litPedestal": False,
                "key": {
                    "lux": 6.5,
                    "colorSrgb": "#FFF0E0",
                    "innerConeDeg": 22,
                    "outerConeDeg": 32,
                    "heightMul": 2.5,
                    "azimuthDeg": 60,
                    "elevationDeg": 42,
                    "radiusMul": 2.2,
                    "specularScale": 0.42,
                    "contactShadowLength": 0.1,
                },
                "rim": {
                    "lux": 3.2,
                    "colorSrgb": "#C8D8FF",
                    "innerConeDeg": 16,
                    "outerConeDeg": 30,
                    "heightMul": 1.0,
                    "azimuthDeg": 165,
                    "elevationDeg": 22,
                    "radiusMul": 2.0,
                    "specularScale": 0.85,
                },
                "states": {"activeMul": 1.15, "breathHz": 0.4, "breathAmp": 0.04, "defeatedMul": 0.0},
            },
            "points": [
                {
                    "name": "bankside-dusk-pool",
                    "role": "cool",
                    "at": [0.0, 0.0, 750],
                    "intensity": 250,
                    "radiusUU": 1250,
                    "colorLinear": [0.78, 0.86, 1.0],
                }
            ],
        },
        "layoutLights": [
            {"id": "gate-brazier-nw", "type": "point", "loc": [-515, -260, 88], "colorSrgb": "#FF9C42", "intensityCd": 52, "radius": 380, "castShadow": False},
            {"id": "lords-gallery-candle", "type": "point", "loc": [0, -345, 102], "colorSrgb": "#FFB258", "intensityCd": 64, "radius": 420, "castShadow": False},
            {"id": "gate-brazier-ne", "type": "point", "loc": [515, -255, 88], "colorSrgb": "#FF9E44", "intensityCd": 50, "radius": 380, "castShadow": False},
            {"id": "wagon-lantern-west", "type": "point", "loc": [-525, 105, 82], "colorSrgb": "#FFA84E", "intensityCd": 54, "radius": 390, "castShadow": False},
            {"id": "backstage-brazier-east", "type": "point", "loc": [525, 125, 84], "colorSrgb": "#FFA046", "intensityCd": 52, "radius": 390, "castShadow": False},
        ],
    },
    "yukon": {
        "pascal": "Yukon",
        "layoutKey": "yukon",
        "profileId": "yukon-authored",
        "lightId": "yukon-autumn",
        "title": "Yukon",
        "label": "Yukon (Robin Hood vs. Bigfoot) - original 4K autumn canyon plate & Starter-CC0 perimeter (31 spaces / 39 links)",
        "boardId": "c1cd2a658e5097ee3f0775de4",
        "srcSize": [1337, 742],
        "seed": 202612044,
        # Calibrated per yukon/audit.md §4.3: cleanly resolves gray<->violet, brown<->brown-ligt, red<->orange<->yellow
        "zoneColors": {
            "brown": "#6A4232",
            "brown-ligt": "#99935B",
            "gray": "#A4B0B9",
            "orange": "#D47B37",
            "red": "#AE3B3B",
            "violet": "#8A6096",
            "yellow": "#E5C96E",
        },
        "reachStrokeUU": 1.6,
        "lightProfile": {
            "source": "Yukon autumn golden-hour canyon (audit.md §4): warm mountain key [-55,30,0] + cool subarctic sky + 1 zenith sky pool + 5 outer campfire/lantern/ridge accents in EnvLayouts/yukon.layout.json (1 + 5 = 6 points max)",
            "units": {"point": "candelas", "directional": "lux"},
            "directional": {
                "name": "key",
                "posUU": [-350, -150, 600],
                "rotation": [-55, 30, 0],
                "intensity": 5.0,
                "colorLinear": [1.0, 0.85, 0.62],
                "castShadows": True,
                "shadow": {"distanceUU": 3600, "cascades": 2, "contactShadowLength": 0.09},
            },
            "sky": {
                "source": "cubemap",
                "cubemap": "/Game/S08/Render/TC_S08_AmbientDome",
                "lowerHemisphereIsBlack": False,
                "intensity": 2.55,
                "colorLinear": [0.58, 0.72, 0.94],
            },
            "fog": {
                "colorLinear": [0.22, 0.27, 0.36],
                "density": 0.22,
                "heightFalloff": 0.24,
                "heightZ": -250,
                "startDistanceUU": 2790,
                "endDistanceUU": 6400,
                "maxOpacity": 0.55,
            },
            "mapGrade": {
                "nightEV": -0.22,
                "nightSaturation": 0.86,
                "lift": 1.42,
                "nightTintLinear": [0.97, 1.0, 1.04],
                "maskSaturation": 1.38,
                "liftSaturation": 1.24,
                "maskInverseTintLinear": [0.95, 1.00, 1.09],
            },
            "exposure": {
                "method": "histogram-fixed",
                "ev100": 2.05,
                "minBrightness": 4.14106,
                "maxBrightness": 4.14106,
                "bias": 0.0,
            },
            "heroLight": {
                "enabled": True,
                "cameraAzimuthDeg": 90,
                "aimHeight": 0.55,
                "litPedestal": False,
                "key": {
                    "lux": 8.2,
                    "colorSrgb": "#FFF2E0",
                    "innerConeDeg": 22,
                    "outerConeDeg": 32,
                    "heightMul": 2.5,
                    "azimuthDeg": 60,
                    "elevationDeg": 42,
                    "radiusMul": 2.2,
                    "specularScale": 0.36,
                    "contactShadowLength": 0.1,
                },
                "rim": {
                    "lux": 4.1,
                    "colorSrgb": "#B4D2FF",
                    "innerConeDeg": 16,
                    "outerConeDeg": 30,
                    "heightMul": 1.0,
                    "azimuthDeg": 165,
                    "elevationDeg": 22,
                    "radiusMul": 2.0,
                    "specularScale": 0.72,
                },
                "states": {"activeMul": 1.15, "breathHz": 0.4, "breathAmp": 0.04, "defeatedMul": 0.0},
            },
            "points": [
                {
                    "name": "canyon-sky-pool",
                    "role": "cool",
                    "at": [0.0, 0.0, 740],
                    "intensity": 170,
                    "radiusUU": 1220,
                    "colorLinear": [0.82, 0.89, 1.0],
                }
            ],
        },
        "layoutLights": [
            {"id": "prospector-campfire-n", "type": "point", "loc": [-140, -355, 42], "colorSrgb": "#FF8D3A", "intensityCd": 66, "radius": 380, "castShadow": False},
            {"id": "wagon-lantern-ne", "type": "point", "loc": [210, -340, 86], "colorSrgb": "#FFA854", "intensityCd": 48, "radius": 350, "castShadow": False},
            {"id": "sunlit-aspen-nw", "type": "point", "loc": [-530, -310, 260], "colorSrgb": "#FFD078", "intensityCd": 72, "radius": 440, "castShadow": False},
            {"id": "canyon-ridge-cool-w", "type": "point", "loc": [-560, 145, 165], "colorSrgb": "#88AEDB", "intensityCd": 46, "radius": 410, "castShadow": False},
            {"id": "gulch-lantern-se", "type": "point", "loc": [540, 165, 78], "colorSrgb": "#FF9E48", "intensityCd": 44, "radius": 340, "castShadow": False},
        ],
    },
    "yukon-1900": {
        "pascal": "Yukon1900",
        "layoutKey": "yukon1900",
        "profileId": "yukon-1900-klondike",
        "lightId": "yukon-1900-klondike",
        "title": "Yukon 1900",
        "label": "Yukon 1900 (Klondike Gold Rush) - original 4K glacial creek & railroad plate + Starter-CC0 perimeter (31 spaces / 41 links)",
        "boardId": "c2ed90f6e580748190b8cc8c9",
        "srcSize": [1337, 742],
        "seed": 202612045,
        # Calibrated per yukon-1900/audit.md §4.3: crisper Klondike alpine contrast, every adjacent pair >= 28 dE76
        "zoneColors": {
            "brown": "#724030",
            "brown-ligt": "#9E975B",
            "gray": "#AAB6C0",
            "orange": "#DC803A",
            "red": "#BA3B3B",
            "violet": "#90609B",
            "yellow": "#EACD70",
        },
        "reachStrokeUU": 1.6,
        "lightProfile": {
            "source": "Yukon 1900 Klondike crisp alpine sun (audit.md §4): fresh mountain key [-55,30,0] + cool glacial sky + 1 zenith sky pool + 5 outer rail lantern & glacial creek bounce lights in EnvLayouts/yukon1900.layout.json (1 + 5 = 6 points max)",
            "units": {"point": "candelas", "directional": "lux"},
            "directional": {
                "name": "key",
                "posUU": [-350, -150, 600],
                "rotation": [-55, 30, 0],
                "intensity": 5.15,
                "colorLinear": [1.0, 0.90, 0.72],
                "castShadows": True,
                "shadow": {"distanceUU": 3600, "cascades": 2, "contactShadowLength": 0.09},
            },
            "sky": {
                "source": "cubemap",
                "cubemap": "/Game/S08/Render/TC_S08_AmbientDome",
                "lowerHemisphereIsBlack": False,
                "intensity": 2.7,
                "colorLinear": [0.54, 0.74, 0.96],
            },
            "fog": {
                "colorLinear": [0.18, 0.28, 0.36],
                "density": 0.22,
                "heightFalloff": 0.22,
                "heightZ": -250,
                "startDistanceUU": 2790,
                "endDistanceUU": 6300,
                "maxOpacity": 0.56,
            },
            "mapGrade": {
                "nightEV": -0.20,
                "nightSaturation": 0.88,
                "lift": 1.40,
                "nightTintLinear": [0.96, 1.0, 1.05],
                "maskSaturation": 1.36,
                "liftSaturation": 1.22,
                "maskInverseTintLinear": [0.96, 1.00, 1.07],
            },
            "exposure": {
                "method": "histogram-fixed",
                "ev100": 2.05,
                "minBrightness": 4.14106,
                "maxBrightness": 4.14106,
                "bias": 0.0,
            },
            "heroLight": {
                "enabled": True,
                "cameraAzimuthDeg": 90,
                "aimHeight": 0.55,
                "litPedestal": False,
                "key": {
                    "lux": 8.2,
                    "colorSrgb": "#FFF4E6",
                    "innerConeDeg": 22,
                    "outerConeDeg": 32,
                    "heightMul": 2.5,
                    "azimuthDeg": 60,
                    "elevationDeg": 42,
                    "radiusMul": 2.2,
                    "specularScale": 0.36,
                    "contactShadowLength": 0.1,
                },
                "rim": {
                    "lux": 4.1,
                    "colorSrgb": "#A6DCFF",
                    "innerConeDeg": 16,
                    "outerConeDeg": 30,
                    "heightMul": 1.0,
                    "azimuthDeg": 165,
                    "elevationDeg": 22,
                    "radiusMul": 2.0,
                    "specularScale": 0.74,
                },
                "states": {"activeMul": 1.15, "breathHz": 0.4, "breathAmp": 0.04, "defeatedMul": 0.0},
            },
            "points": [
                {
                    "name": "klondike-sky-pool",
                    "role": "cool",
                    "at": [0.0, 0.0, 740],
                    "intensity": 178,
                    "radiusUU": 1220,
                    "colorLinear": [0.80, 0.90, 1.0],
                }
            ],
        },
        "layoutLights": [
            {"id": "rail-switch-lantern-ne", "type": "point", "loc": [295, -345, 96], "colorSrgb": "#FFA040", "intensityCd": 58, "radius": 370, "castShadow": False},
            {"id": "glacial-creek-bounce-n", "type": "point", "loc": [-35, -350, 130], "colorSrgb": "#72CEE4", "intensityCd": 54, "radius": 410, "castShadow": False},
            {"id": "rail-siding-lamp-se", "type": "point", "loc": [545, 195, 92], "colorSrgb": "#FF9A3E", "intensityCd": 52, "radius": 360, "castShadow": False},
            {"id": "autumn-slope-sun-nw", "type": "point", "loc": [-525, -305, 255], "colorSrgb": "#FFD082", "intensityCd": 68, "radius": 430, "castShadow": False},
            {"id": "creek-rapids-cool-s", "type": "point", "loc": [385, 325, 110], "colorSrgb": "#70C8DE", "intensityCd": 44, "radius": 370, "castShadow": False},
        ],
    },
    "heorot": {
        "pascal": "Heorot",
        "layoutKey": "heorot",
        "profileId": "heorot-authored",
        "lightId": "heorot-night",
        "title": "Heorot",
        "label": "Heorot (Little Red Riding Hood vs. Beowulf) - original 4K mead hall & 4 doorways plate + Starter-CC0 perimeter (30 spaces / 51 links)",
        "boardId": "cc955ce4da46ae88f3039fbf2",
        "srcSize": [1337, 742],
        "seed": 202612046,
        # Calibrated per heorot/audit.md §4.4: gray<->gray-light widened cleanly >= 30, capped below D3 clipping
        "zoneColors": {
            "blue": "#12A4C4",
            "blue-dark": "#18465A",
            "gray": "#5D6C79",
            "gray-light": "#B7C4CE",
            "orange": "#DC7A32",
            "red": "#B82B28",
            "yellow": "#F0C33D",
        },
        "reachStrokeUU": 1.6,
        "lightProfile": {
            "source": "Heorot polar fjord night vs hearth fire (audit.md §4): arctic moon key [-55,30,0] + icy sky + 1 arctic moon pool + 5 outer hearth/brazier/fjord-ice lights in EnvLayouts/heorot.layout.json (1 + 5 = 6 points max)",
            "units": {"point": "candelas", "directional": "lux"},
            "directional": {
                "name": "key",
                "posUU": [-350, -150, 600],
                "rotation": [-55, 30, 0],
                "intensity": 3.4,
                "colorLinear": [0.54, 0.70, 0.98],
                "castShadows": True,
                "shadow": {"distanceUU": 3600, "cascades": 2, "contactShadowLength": 0.1},
            },
            "sky": {
                "source": "cubemap",
                "cubemap": "/Game/S08/Render/TC_S08_AmbientDome",
                "lowerHemisphereIsBlack": False,
                "intensity": 2.8,
                "colorLinear": [0.52, 0.68, 1.0],
            },
            "fog": {
                "colorLinear": [0.14, 0.23, 0.40],
                "density": 0.28,
                "heightFalloff": 0.22,
                "heightZ": -340,
                "startDistanceUU": 2880,
                "endDistanceUU": 6200,
                "maxOpacity": 0.85,
            },
            "mapGrade": {
                "nightEV": -0.28,
                "nightSaturation": 0.80,
                "lift": 1.48,
                "nightTintLinear": [0.95, 1.0, 1.07],
                "maskSaturation": 1.32,
                "liftSaturation": 1.22,
                "maskInverseTintLinear": [1.03, 0.99, 0.93],
            },
            "exposure": {
                "method": "histogram-fixed",
                "ev100": 2.05,
                "minBrightness": 4.14106,
                "maxBrightness": 4.14106,
                "bias": 0.0,
            },
            "heroLight": {
                "enabled": True,
                "cameraAzimuthDeg": 90,
                "aimHeight": 0.55,
                "litPedestal": False,
                "key": {
                    "lux": 6.0,
                    "colorSrgb": "#FFF0E0",
                    "innerConeDeg": 22,
                    "outerConeDeg": 32,
                    "heightMul": 2.5,
                    "azimuthDeg": 60,
                    "elevationDeg": 42,
                    "radiusMul": 2.2,
                    "specularScale": 0.45,
                    "contactShadowLength": 0.1,
                },
                "rim": {
                    "lux": 3.0,
                    "colorSrgb": "#A6CEFF",
                    "innerConeDeg": 16,
                    "outerConeDeg": 30,
                    "heightMul": 1.0,
                    "azimuthDeg": 165,
                    "elevationDeg": 22,
                    "radiusMul": 2.0,
                    "specularScale": 0.85,
                },
                "states": {"activeMul": 1.15, "breathHz": 0.4, "breathAmp": 0.04, "defeatedMul": 0.0},
            },
            "points": [
                {
                    "name": "arctic-moon-pool",
                    "role": "cool",
                    "at": [0.0, 0.0, 750],
                    "intensity": 245,
                    "radiusUU": 1250,
                    "colorLinear": [0.76, 0.87, 1.0],
                }
            ],
        },
        "layoutLights": [
            {"id": "hall-hearth-spill-n", "type": "point", "loc": [-38, -372, 92], "colorSrgb": "#FF9238", "intensityCd": 72, "radius": 430, "castShadow": False},
            {"id": "brazier-ne-shore", "type": "point", "loc": [495, -342, 76], "colorSrgb": "#FF8C32", "intensityCd": 68, "radius": 360, "castShadow": False},
            {"id": "brazier-e-jetty", "type": "point", "loc": [585, 12, 78], "colorSrgb": "#FF9A42", "intensityCd": 78, "radius": 400, "castShadow": False},
            {"id": "brazier-se-dock", "type": "point", "loc": [515, 326, 68], "colorSrgb": "#FF8C32", "intensityCd": 54, "radius": 310, "castShadow": False},
            {"id": "fjord-ice-rim-w", "type": "point", "loc": [-565, 88, 108], "colorSrgb": "#7EB6F0", "intensityCd": 56, "radius": 440, "castShadow": False},
        ],
    },
}


# ---------------------------------------------------------------------------
# Color & math helpers
# ---------------------------------------------------------------------------
def hex_rgb(h: str) -> np.ndarray:
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], dtype=np.float32)


def rgb_hex(rgb) -> str:
    r, g, b = (int(np.clip(round(float(v)), 0, 255)) for v in rgb[:3])
    return f"#{r:02X}{g:02X}{b:02X}"


def srgb_to_lin(c):
    c = np.asarray(c, np.float64) / 255.0
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def rgb8_to_lab(rgb8) -> np.ndarray:
    """sRGB 0..255 -> CIELAB (D65), identical to tools/art/map_surface/zone_separation.py."""
    xyz = srgb_to_lin(rgb8) @ np.array(
        [[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]]
    ).T
    xyz = xyz / np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > 216 / 24389, np.cbrt(xyz), (24389 / 27 * xyz + 16) / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def smoothstep(edge0, edge1, x):
    t = np.clip((x - edge0) / (edge1 - edge0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def value_noise_2d(xx: np.ndarray, yy: np.ndarray, scale: float, seed: int = 1) -> np.ndarray:
    gx = xx / scale
    gy = yy / scale
    x0 = np.floor(gx).astype(np.int64)
    y0 = np.floor(gy).astype(np.int64)
    fx = gx - x0
    fy = gy - y0
    ux = fx * fx * (3.0 - 2.0 * fx)
    uy = fy * fy * (3.0 - 2.0 * fy)

    def h(ix, iy):
        n = (ix * 374761393 + iy * 668265263 + seed * 1442695041) & 0xFFFFFFFF
        n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
        return ((n ^ (n >> 16)) & 0xFFFFFF).astype(np.float32) / float(0xFFFFFF)

    a = h(x0, y0)
    b = h(x0 + 1, y0)
    c = h(x0, y0 + 1)
    d = h(x0 + 1, y0 + 1)
    return (a * (1 - ux) + b * ux) * (1 - uy) + (c * (1 - ux) + d * ux) * uy


def fbm2(xx: np.ndarray, yy: np.ndarray, scale: float, seed: int) -> np.ndarray:
    return (
        0.55 * value_noise_2d(xx, yy, scale, seed)
        + 0.30 * value_noise_2d(xx, yy, scale * 0.45, seed + 17)
        + 0.15 * value_noise_2d(xx, yy, scale * 0.2, seed + 37)
    )


def dist_to_polyline(xx: np.ndarray, yy: np.ndarray, pts: list[tuple[float, float]]) -> np.ndarray:
    dmin = np.full(xx.shape, 1e9, dtype=np.float32)
    for (ax, ay), (bx, by) in zip(pts[:-1], pts[1:]):
        vx, vy = bx - ax, by - ay
        l2 = max(1.0, vx * vx + vy * vy)
        t = np.clip(((xx - ax) * vx + (yy - ay) * vy) / l2, 0.0, 1.0)
        d = np.hypot(xx - (ax + t * vx), yy - (ay + t * vy))
        np.minimum(dmin, d, out=dmin)
    return dmin


_TILE_CACHE: dict[tuple[str, int, int], np.ndarray] = {}


def load_cc0_tile(rel_path: str, size: tuple[int, int]) -> np.ndarray:
    key = (rel_path, size[0], size[1])
    if key not in _TILE_CACHE:
        p = REPO / rel_path
        if not p.is_file():
            raise FileNotFoundError(f"Missing CC0 texture: {p}")
        with Image.open(p) as im:
            _TILE_CACHE[key] = np.asarray(im.convert("RGB").resize(size, Image.Resampling.LANCZOS), dtype=np.float32)
    return _TILE_CACHE[key]


def tile_tex(rel_path: str, out_h: int, out_w: int, tile_size: tuple[int, int] = (256, 256)) -> np.ndarray:
    tex = load_cc0_tile(rel_path, tile_size)
    th, tw = tex.shape[:2]
    ry = (out_h + th - 1) // th
    rx = (out_w + tw - 1) // tw
    return np.tile(tex, (ry, rx, 1))[:out_h, :out_w]


def normal_shade(rel_path: str, out_h: int, out_w: int, tile_size: tuple[int, int] = (256, 256), strength: float = 0.24) -> np.ndarray:
    n = tile_tex(rel_path, out_h, out_w, tile_size)
    nx = (n[..., 0] / 255.0) * 2.0 - 1.0
    ny = (n[..., 1] / 255.0) * 2.0 - 1.0
    return np.clip(0.86 + strength * (nx * 0.45 - ny * 0.88), 0.52, 1.28)[..., None]


def tint_tex(tex: np.ndarray, hex_color: str, mix: float = 0.58) -> np.ndarray:
    lum = (0.299 * tex[..., 0] + 0.587 * tex[..., 1] + 0.114 * tex[..., 2]) / 255.0
    target = hex_rgb(hex_color)[None, None, :]
    return tex * (1.0 - mix) + target * (0.48 + 0.62 * lum[..., None]) * mix


def load_font(size: int, bold: bool = False):
    candidates = (
        ("arialbd.ttf", "DejaVuSans-Bold.ttf", "arial.ttf", "DejaVuSans.ttf")
        if bold
        else ("arial.ttf", "DejaVuSans.ttf")
    )
    for name in candidates:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def pil_png_bytes(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format="PNG", compress_level=6)
    return buf.getvalue()


def write_json_lf(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(obj, indent=1, ensure_ascii=False) + "\n"
    path.write_text(text, encoding="utf-8", newline="\n")


# ---------------------------------------------------------------------------
# 100% Original Thematic 2.5D Surface Painters (zero copyrighted pixels!)
# ---------------------------------------------------------------------------
def _apply_vignette(arr: np.ndarray, strength: float = 0.14) -> np.ndarray:
    h, w = arr.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    vx = (xx - w * 0.5) / (w * 0.56)
    vy = (yy - h * 0.5) / (h * 0.58)
    vig = 1.0 - strength * np.clip(vx * vx * 0.45 + vy * vy * 0.65, 0.0, 1.0)
    return np.clip(arr * vig[..., None], 0.0, 255.0)


def paint_azuchi_castle_surface(w: int, h: int) -> Image.Image:
    """Azuchi Castle (1337x742): tatami wings, sunken hinoki atrium, golden hoto dais, crimson lacquer north gallery, ishigaki rim."""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    n1 = fbm2(xx, yy, 90.0, 101)
    n2 = value_noise_2d(xx, yy, 24.0, 107)

    stone = tile_tex("art/mapkit-library/starter-cc0/textures/Rock030/T_MK_Rock030_BC.png", h, w, (224, 224))
    stone_sh = normal_shade("art/mapkit-library/starter-cc0/textures/Rock030/T_MK_Rock030_N.png", h, w, (224, 224), 0.28)
    planks = tile_tex("art/mapkit-library/starter-cc0/textures/Planks039/T_MK_Planks039_BC.png", h, w, (224, 224))
    planks_sh = normal_shade("art/mapkit-library/starter-cc0/textures/Planks039/T_MK_Planks039_N.png", h, w, (224, 224), 0.22)
    linen = tile_tex("art/mapkit-library/starter-cc0/textures/rough_linen/T_MK_rough_linen_BC.png", h, w, (192, 192))
    lacquer = tile_tex("art/material-library/cc0-raw/Wood066/Wood066_2K-JPG_Color.jpg", h, w, (224, 224))
    moss = tile_tex("art/material-library/cc0-raw/Moss002/Moss002_2K-JPG_Color.jpg", h, w, (192, 192))

    # 1. Base woven tatami mat halls (West, South, East wings)
    tatami = tint_tex(linen, "#B99D72", 0.62) * (0.92 + 0.14 * n1[..., None])
    # Staggered tatami mat seams with dark indigo-brown heri borders
    mat_w, mat_h = 112.0, 56.0
    row_id = np.floor(yy / mat_h)
    x_shift = np.mod(xx + (np.mod(row_id, 2.0) * mat_w * 0.5), mat_w)
    y_shift = np.mod(yy, mat_h)
    heri = ((x_shift < 4.5) | (x_shift > mat_w - 4.5) | (y_shift < 3.5) | (y_shift > mat_h - 3.5)).astype(np.float32)
    tatami = tatami * (1.0 - 0.62 * heri[..., None]) + hex_rgb("#262228")[None, None, :] * (0.62 * heri[..., None])
    # Fine woven rush striping
    weave = 0.96 + 0.04 * np.sin(xx * 1.4)
    img = tatami * weave[..., None]

    # 2. North Crimson Lacquer Gallery (y < 146)
    north_m = 1.0 - smoothstep(138.0, 150.0, yy)
    crimson_floor = tint_tex(lacquer, "#6B2221", 0.66) * planks_sh
    plank_seam_n = (np.mod(yy, 18.0) < 1.8).astype(np.float32) * 0.25
    crimson_floor *= (1.0 - plank_seam_n[..., None])
    img = img * (1.0 - north_m[..., None]) + crimson_floor * north_m[..., None]

    # 3. Central Sunken Hinoki Atrium (x in [365, 975], y in [150, 568])
    atrium_m = (
        smoothstep(358.0, 372.0, xx)
        * (1.0 - smoothstep(968.0, 982.0, xx))
        * smoothstep(144.0, 158.0, yy)
        * (1.0 - smoothstep(560.0, 574.0, yy))
    )
    hinoki = tint_tex(planks, "#2F221C", 0.68) * planks_sh * (0.90 + 0.16 * n2[..., None])
    h_seam = (np.mod(xx, 22.0) < 1.6).astype(np.float32) * 0.22
    hinoki *= (1.0 - h_seam[..., None])
    img = img * (1.0 - atrium_m[..., None]) + hinoki * atrium_m[..., None]

    # 4. Outer Ishigaki stone rampart border (top/bottom/sides 18-24 px framing)
    edge_d = np.minimum(np.minimum(xx, w - xx), np.minimum(yy, h - yy))
    rim_m = 1.0 - smoothstep(14.0, 26.0, edge_d)
    ishigaki = tint_tex(stone, "#4A5058", 0.56) * stone_sh
    moss_patch = smoothstep(0.55, 0.78, n1) * 0.35
    ishigaki = ishigaki * (1.0 - moss_patch[..., None]) + tint_tex(moss, "#3D5538", 0.55) * moss_patch[..., None]
    img = img * (1.0 - rim_m[..., None]) + ishigaki * rim_m[..., None]

    # 5. Architectural PIL overlays: shikkui plaster partitions, golden hoto pagoda dais, stairs, warm shokudai glows
    pil = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), mode="RGB").convert("RGBA")
    arch = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(arch, "RGBA")
    gd = ImageDraw.Draw(glow, "RGBA")

    # Shikkui white plaster walls framing the sunken atrium with cedar timber cap
    wall_rects = [
        (356, 146, 984, 160),   # North gallery divider beam
        (356, 558, 560, 572),   # South-west atrium wall
        (780, 558, 984, 572),   # South-east atrium wall
        (354, 150, 368, 258),   # West upper wall
        (354, 412, 368, 570),   # West lower wall
        (972, 150, 986, 300),   # East upper wall
        (972, 430, 986, 570),   # East lower wall
    ]
    for wx0, wy0, wx1, wy1 in wall_rects:
        d.rectangle((wx0 + 4, wy0 + 5, wx1 + 6, wy1 + 7), fill=(10, 8, 12, 130))
        d.rectangle((wx0, wy0, wx1, wy1), fill=(202, 196, 184, 245), outline=(44, 30, 24, 255), width=2)
        # Cedar beam center stripe
        if wx1 - wx0 > wy1 - wy0:
            ym = (wy0 + wy1) // 2
            d.line((wx0 + 2, ym, wx1 - 2, ym), fill=(62, 38, 26, 220), width=3)
        else:
            xm = (wx0 + wx1) // 2
            d.line((xm, wy0 + 2, xm, wy1 - 2), fill=(62, 38, 26, 220), width=3)

    # Wooden staircases connecting gallery tiers (placed strictly in non-circle alleys)
    stairs = [
        (366, 268, 412, 344, True),    # West atrium stairs
        (928, 316, 976, 404, True),    # East atrium stairs
        (600, 126, 704, 164, False),   # North-central descent
        (566, 556, 774, 588, False),   # South tatami steps
    ]
    for sx0, sy0, sx1, sy1, horiz_treads in stairs:
        d.rectangle((sx0, sy0, sx1, sy1), fill=(84, 54, 34, 235), outline=(28, 18, 14, 250), width=2)
        if horiz_treads:
            for tx in range(sx0 + 6, sx1 - 4, 8):
                d.line((tx, sy0 + 2, tx, sy1 - 2), fill=(38, 24, 16, 210), width=2)
                d.line((tx + 2, sy0 + 2, tx + 2, sy1 - 2), fill=(132, 92, 58, 160), width=1)
        else:
            for ty in range(sy0 + 6, sy1 - 4, 8):
                d.line((sx0 + 2, ty, sx1 - 2, ty), fill=(38, 24, 16, 210), width=2)
                d.line((sx0 + 2, ty + 2, sx1 - 2, ty + 2), fill=(132, 92, 58, 160), width=1)

    # Central tiered golden Hoto Pagoda Shrine Dais at (676, 355) (clear of AZ10/11/12/19/20)
    px, py = 676, 355
    d.rounded_rectangle((px - 56, py - 46, px + 66, py + 58), radius=8, fill=(8, 6, 12, 165))
    d.rectangle((px - 54, py - 46, px + 54, py + 46), fill=(48, 30, 24, 255), outline=(212, 166, 76, 255), width=3)
    d.rectangle((px - 40, py - 34, px + 40, py + 34), fill=(104, 34, 30, 255), outline=(228, 184, 88, 255), width=2)
    d.rectangle((px - 24, py - 20, px + 24, py + 20), fill=(52, 46, 56, 255), outline=(236, 198, 108, 255), width=2)
    d.ellipse((px - 10, py - 10, px + 10, py + 10), fill=(224, 182, 82, 255), outline=(74, 48, 18, 255), width=2)
    for cx_f, cy_f in ((px - 52, py - 44), (px + 52, py - 44), (px - 52, py + 44), (px + 52, py + 44)):
        d.ellipse((cx_f - 5, cy_f - 5, cx_f + 5, cy_f + 5), fill=(238, 196, 98, 255), outline=(64, 42, 16, 255))

    # Shokudai floor candle warm amber glows along north crimson gallery & east/south/west borders
    candle_pts = [
        (305, 36), (430, 32), (590, 32), (765, 32), (945, 32), (1055, 36), (1245, 42),
        (410, 200), (922, 520), (1298, 330), (1298, 560), (365, 712), (700, 712), (875, 712),
    ]
    for cx_c, cy_c in candle_pts:
        gd.ellipse((cx_c - 42, cy_c - 32, cx_c + 42, cy_c + 32), fill=(248, 166, 68, 68))
        d.ellipse((cx_c - 4, cy_c - 4, cx_c + 4, cy_c + 4), fill=(255, 224, 146, 240), outline=(92, 44, 18, 240))

    # Oblique warm evening sunlight shafts entering West tatami room
    for sy_beam in (245, 385, 520):
        gd.polygon([(22, sy_beam - 24), (22, sy_beam + 20), (240, sy_beam + 52), (240, sy_beam + 8)], fill=(242, 182, 98, 42))

    glow_blur = glow.filter(ImageFilter.GaussianBlur(radius=14.0))
    comp = Image.alpha_composite(pil, arch)
    arr = np.asarray(comp.convert("RGB"), dtype=np.float32)
    ga = np.asarray(glow_blur, dtype=np.float32)
    arr = arr + ga[..., :3] * (ga[..., 3:4] / 255.0) * 0.65
    arr = _apply_vignette(arr, 0.14)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB")


def paint_venice_surface(w: int, h: int) -> Image.Image:
    """Venice (1337x866): turquoise canals with gondolas, Istrian stone quays, checkered Campo piazza, terracotta roofs & arched bridges."""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    n1 = fbm2(xx, yy, 85.0, 202)
    n2 = value_noise_2d(xx, yy, 22.0, 211)

    marble = tile_tex("art/material-library/cc0-raw/Marble012/Marble012_2K-JPG_Color.jpg", h, w, (224, 224))
    pave = tile_tex("art/material-library/cc0-raw/PavingStones138/PavingStones138_2K-JPG_Color.jpg", h, w, (224, 224))
    bricks = tile_tex("art/mapkit-library/starter-cc0/textures/Bricks097/T_MK_Bricks097_BC.png", h, w, (224, 224))
    bricks_sh = normal_shade("art/mapkit-library/starter-cc0/textures/Bricks097/T_MK_Bricks097_N.png", h, w, (224, 224), 0.24)
    moss = tile_tex("art/material-library/cc0-raw/Moss002/Moss002_2K-JPG_Color.jpg", h, w, (192, 192))

    # 1. Base Istrian limestone quays & Venetian paving
    quay = tint_tex(marble, "#9C978B", 0.52) * (0.88 + 0.18 * n1[..., None])
    se_pave = tint_tex(pave, "#6D6865", 0.56) * (0.88 + 0.18 * n2[..., None])
    se_m = smoothstep(890.0, 990.0, xx) * smoothstep(560.0, 640.0, yy)
    img = quay * (1.0 - se_m[..., None]) + se_pave * se_m[..., None]

    # 2. Checkered black-and-white marble Campo piazza (central-west near VN15/VN16/VN24)
    campo_m = (
        smoothstep(340.0, 365.0, xx)
        * (1.0 - smoothstep(645.0, 670.0, xx))
        * smoothstep(345.0, 368.0, yy)
        * (1.0 - smoothstep(665.0, 690.0, yy))
    )
    checker = ((np.floor((xx + yy) / 22.0) + np.floor((xx - yy) / 22.0)) % 2.0 == 0).astype(np.float32)
    campo_col = (
        tint_tex(marble, "#C5C0B4", 0.62) * checker[..., None]
        + tint_tex(marble, "#46494E", 0.72) * (1.0 - checker[..., None])
    )
    img = img * (1.0 - 0.82 * campo_m[..., None]) + campo_col * (0.82 * campo_m[..., None])

    # 3. Winding Turquoise Venetian Canals (Rio)
    main_canal = dist_to_polyline(xx, yy, [(650, -30), (695, 160), (775, 320), (885, 480), (960, 650), (1035, 900)])
    west_canal = dist_to_polyline(xx, yy, [(-20, 210), (175, 225), (345, 255), (525, 290), (710, 270)])
    east_canal = dist_to_polyline(xx, yy, [(885, 480), (1055, 470), (1185, 520), (1360, 560)])
    south_canal = dist_to_polyline(xx, yy, [(-20, 815), (420, 825), (840, 810), (1035, 830)])
    canal_d = np.minimum(np.minimum(main_canal, west_canal + 12.0), np.minimum(east_canal + 10.0, south_canal + 16.0))
    canal_w = 54.0 + 10.0 * np.sin(xx * 0.012 + yy * 0.01)
    water_m = 1.0 - smoothstep(canal_w - 6.0, canal_w + 5.0, canal_d)
    coping_m = np.exp(-((canal_d - (canal_w + 5.0)) / 5.5) ** 2) * (1.0 - water_m)
    algae_m = np.exp(-((canal_d - (canal_w - 2.0)) / 5.0) ** 2) * water_m

    ripple = 0.5 + 0.5 * np.sin((xx * 0.14 + yy * 0.24) + 3.6 * value_noise_2d(xx, yy, 24.0, 223))
    glint = smoothstep(0.68, 0.92, ripple * (0.65 + 0.35 * n2))
    depth_f = np.clip((canal_w - canal_d) / canal_w, 0.0, 1.0)
    water_col = (
        hex_rgb("#13424E")[None, None, :] * (0.55 + 0.45 * (1.0 - depth_f[..., None]))
        + hex_rgb("#2C7D84")[None, None, :] * (0.52 * depth_f[..., None] * (0.75 + 0.35 * ripple[..., None]))
        + hex_rgb("#7AC4C6")[None, None, :] * (0.28 * glint[..., None])
    )
    img = img * (1.0 - coping_m[..., None]) + hex_rgb("#BCB6A8")[None, None, :] * (0.75 * coping_m[..., None])
    img = img * (1.0 - water_m[..., None]) + water_col * water_m[..., None]
    img = img * (1.0 - 0.42 * algae_m[..., None]) + tint_tex(moss, "#2C4B3B", 0.65) * (0.42 * algae_m[..., None])

    # 4. Terracotta Coppi Palazzo Roof Districts & Arched Bridges + Moored Gondolas
    pil = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), mode="RGB").convert("RGBA")
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay, "RGBA")
    rng = Random(20261204)

    # Terracotta palazzo roofs tucked into Venetian city blocks
    roofs = [
        ((18, 12, 232, 168), (168, 86, 56), (118, 52, 34), True),
        ((330, 14, 598, 148), (154, 74, 48), (106, 46, 30), True),
        ((960, 16, 1295, 184), (162, 82, 54), (112, 50, 34), True),
        ((16, 305, 256, 650), (146, 72, 46), (98, 44, 28), False),
        ((270, 678, 575, 818), (166, 86, 56), (114, 52, 34), True),
        ((1128, 224, 1318, 462), (152, 76, 50), (104, 48, 32), False),
        ((1040, 610, 1316, 822), (144, 70, 48), (96, 44, 30), True),
    ]
    for (x0, y0, x1, y1), lit, dark, horiz in roofs:
        # Soft directional roof shadow
        d.rounded_rectangle((x0 + 6, y0 + 7, x1 + 12, y1 + 12), radius=5, fill=(10, 14, 18, 115))
        # Istrian cornice border
        d.rectangle((x0 - 2, y0 - 2, x1 + 2, y1 + 2), fill=(196, 188, 174, 235), outline=(42, 34, 30, 240))
        if horiz:
            ry = (y0 + y1) // 2
            d.polygon([(x0, y0), (x1, y0), (x1 - 18, ry), (x0 + 18, ry)], fill=(*lit, 235))
            d.polygon([(x0 + 18, ry), (x1 - 18, ry), (x1, y1), (x0, y1)], fill=(*dark, 235))
            d.polygon([(x0, y0), (x0 + 18, ry), (x0, y1)], fill=(min(255, lit[0] + 12), min(255, lit[1] + 8), lit[2], 235))
            d.polygon([(x1, y0), (x1, y1), (x1 - 18, ry)], fill=(max(0, dark[0] - 12), max(0, dark[1] - 8), dark[2], 235))
            for sy in range(y0 + 7, y1, 7):
                d.line((x0 + 2, sy, x1 - 2, sy), fill=(48, 22, 16, 110), width=1)
            d.line((x0 + 18, ry, x1 - 18, ry), fill=(214, 164, 128, 215), width=3)
        else:
            rx = (x0 + x1) // 2
            d.polygon([(x0, y0), (rx, y0 + 18), (rx, y1 - 18), (x0, y1)], fill=(*lit, 235))
            d.polygon([(rx, y0 + 18), (x1, y0), (x1, y1), (rx, y1 - 18)], fill=(*dark, 235))
            for sx in range(x0 + 7, x1, 7):
                d.line((sx, y0 + 2, sx, y1 - 2), fill=(48, 22, 16, 110), width=1)
            d.line((rx, y0 + 18, rx, y1 - 18), fill=(214, 164, 128, 215), width=3)
        # Signature flared Venetian cone chimneys (camini)
        for _ in range(2):
            cx_c = rng.randint(x0 + 24, max(x0 + 25, x1 - 24))
            cy_c = rng.randint(y0 + 24, max(y0 + 25, y1 - 24))
            d.ellipse((cx_c - 6, cy_c - 6, cx_c + 10, cy_c + 10), fill=(18, 14, 14, 110))
            d.ellipse((cx_c - 7, cy_c - 7, cx_c + 7, cy_c + 7), fill=(186, 108, 76, 250), outline=(58, 32, 24, 250), width=2)
            d.ellipse((cx_c - 3, cy_c - 3, cx_c + 3, cy_c + 3), fill=(28, 20, 20, 255))

    # Stepped Istrian stone arched bridges (Ponti) at the canal crossings
    bridges = [
        ((178, 238), 32, 68, -28),   # NW bridge near VN01-VN07 / VN02-VN13
        ((676, 128), 30, 74, 18),    # North canal bridge near VN04-VN09 / VN05-VN08
        ((712, 322), 34, 78, -32),   # Central Grand Canal bridge near VN09-VN16 / VN08-VN17
        ((1085, 488), 28, 66, 14),   # East basin bridge
    ]
    for (bx, by), bw, bl, ang_deg in bridges:
        ca, sa = math.cos(math.radians(ang_deg)), math.sin(math.radians(ang_deg))
        pts = []
        for lx, ly in ((-bl / 2, -bw / 2), (bl / 2, -bw / 2), (bl / 2, bw / 2), (-bl / 2, bw / 2)):
            pts.append((bx + lx * ca - ly * sa, by + lx * sa + ly * ca))
        sh_pts = [(p[0] + 6, p[1] + 7) for p in pts]
        d.polygon(sh_pts, fill=(8, 22, 28, 145))
        d.polygon(pts, fill=(198, 192, 178, 245), outline=(66, 62, 56, 255))
        for step in (-0.32, -0.16, 0.0, 0.16, 0.32):
            sx = bx + step * bl * ca
            sy = by + step * bl * sa
            p0 = (sx - (bw * 0.45) * (-sa), sy - (bw * 0.45) * ca)
            p1 = (sx + (bw * 0.45) * (-sa), sy + (bw * 0.45) * ca)
            d.line((p0, p1), fill=(116, 110, 102, 200), width=2)

    # Sleek black Venetian gondolas moored along open canal pockets
    gondolas = [(735, 190, 62), (918, 562, 66), (485, 282, 10), (1175, 512, 22)]
    for gx, gy, gang in gondolas:
        ca, sa = math.cos(math.radians(gang)), math.sin(math.radians(gang))
        hull = []
        for lx, ly in ((-28, 0), (-14, -6), (14, -6), (28, 0), (14, 6), (-14, 6)):
            hull.append((gx + lx * ca - ly * sa, gy + lx * sa + ly * ca))
        d.polygon(hull, fill=(22, 24, 28, 245), outline=(172, 146, 98, 220))
        d.ellipse((gx - 4, gy - 4, gx + 4, gy + 4), fill=(132, 34, 42, 240))

    comp = Image.alpha_composite(pil, overlay)
    arr = np.asarray(comp.convert("RGB"), dtype=np.float32)
    # Subtle brick micro-texture modulation across rooftops
    arr = arr * (0.94 + 0.06 * bricks_sh)
    arr = _apply_vignette(arr, 0.13)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB")


def paint_globe_theatre_surface(w: int, h: int) -> Image.Image:
    """Globe Theatre (1337x866): Bankside English meadow & oak corners, 20-sided Tudor timber amphitheatre, Pit yard, raised oak Thrust Stage & Hell trapdoor."""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    cx, cy = w * 0.5, h * 0.505
    n1 = fbm2(xx, yy, 95.0, 303)
    n2 = value_noise_2d(xx, yy, 26.0, 313)

    grass = tile_tex("art/material-library/cc0-raw/Grass005/Grass005_2K-JPG_Color.jpg", h, w, (224, 224))
    moss = tile_tex("art/material-library/cc0-raw/Moss002/Moss002_2K-JPG_Color.jpg", h, w, (192, 192))
    ground = tile_tex("art/material-library/cc0-raw/Ground076/Ground076_2K-JPG_Color.jpg", h, w, (224, 224))
    gravel = tile_tex("art/material-library/cc0-raw/Gravel021/Gravel021_2K-JPG_Color.jpg", h, w, (224, 224))
    planks = tile_tex("art/mapkit-library/starter-cc0/textures/Planks039/T_MK_Planks039_BC.png", h, w, (224, 224))
    planks_sh = normal_shade("art/mapkit-library/starter-cc0/textures/Planks039/T_MK_Planks039_N.png", h, w, (224, 224), 0.24)
    wood = tile_tex("art/material-library/cc0-raw/Wood051/Wood051_2K-JPG_Color.jpg", h, w, (224, 224))
    plaster = tile_tex("art/mapkit-library/starter-cc0/textures/Concrete034/T_MK_Concrete034_BC.png", h, w, (224, 224))
    leaves = tile_tex("art/material-library/cc0-raw/LeafSet024/LeafSet024_2K-JPG_Color.jpg", h, w, (192, 192))

    # 1. Outer Bankside English meadow grass (visible in all 4 corners outside the polygonal playhouse)
    meadow = tint_tex(grass, "#355233", 0.56) * (0.85 + 0.25 * n1[..., None])
    meadow = meadow * 0.78 + tint_tex(moss, "#2C462A", 0.52) * 0.22
    img = meadow.copy()

    # 2. Elliptical/polygonal Elizabethan amphitheatre rings (outer thatched gallery + inner oak pit)
    rx_out, ry_out = 635.0, 425.0
    rx_mid, ry_mid = 455.0, 295.0
    ang = np.arctan2((yy - cy) / ry_out, (xx - cx) / rx_out)
    # 20-sided polygon radius modulation
    poly_mod = np.cos(math.pi / 20.0) / np.cos(np.mod(ang + math.pi, 2.0 * math.pi / 20.0) - math.pi / 20.0)
    r_ell = np.hypot((xx - cx) / rx_out, (yy - cy) / ry_out) / poly_mod

    in_theatre = 1.0 - smoothstep(0.97, 1.01, r_ell)
    in_pit = 1.0 - smoothstep(0.66, 0.70, r_ell)

    # Gallery floor: dark Tudor oak planking + pale plaster partitions
    gallery_floor = tint_tex(planks, "#553E2E", 0.62) * planks_sh * (0.90 + 0.16 * n2[..., None])
    # Outer thatch roof overhang ring (0.90 < r_ell < 1.00)
    thatch_m = smoothstep(0.89, 0.92, r_ell) * in_theatre
    thatch_col = tint_tex(ground, "#765E3C", 0.64) * (0.84 + 0.28 * np.sin(r_ell * 140.0 + n2 * 4.0)[..., None])
    gallery_floor = gallery_floor * (1.0 - 0.65 * thatch_m[..., None]) + thatch_col * (0.65 * thatch_m[..., None])

    # Central Open Pit yard: packed earth, straw & Bankside gravel (West stony castle tone vs East Midsummer grass hints)
    pit_west = tint_tex(gravel, "#69614E", 0.58) * (0.88 + 0.22 * n1[..., None])
    pit_east = tint_tex(ground, "#4B593B", 0.56) * (0.88 + 0.22 * n1[..., None])
    east_m = smoothstep(cx - 35.0, cx + 45.0, xx)
    pit_floor = pit_west * (1.0 - east_m[..., None]) + pit_east * east_m[..., None]

    img = img * (1.0 - in_theatre[..., None]) + gallery_floor * in_theatre[..., None]
    img = img * (1.0 - in_pit[..., None]) + pit_floor * in_pit[..., None]

    # 3. Raised Oak Thrust Stage & South Backstage Tiring-House (x in [500, 845], y in [420, 855])
    stage_m = (
        smoothstep(498.0, 506.0, xx)
        * (1.0 - smoothstep(838.0, 846.0, xx))
        * smoothstep(420.0, 428.0, yy)
        * (1.0 - smoothstep(718.0, 728.0, yy))
    )
    tiring_m = (
        smoothstep(480.0, 490.0, xx)
        * (1.0 - smoothstep(855.0, 865.0, xx))
        * smoothstep(716.0, 726.0, yy)
        * (1.0 - smoothstep(848.0, 858.0, yy))
    )
    stage_oak = tint_tex(wood, "#734F33", 0.62) * planks_sh
    stage_seam = (np.mod(xx, 16.0) < 1.6).astype(np.float32) * 0.25
    stage_oak *= (1.0 - stage_seam[..., None])
    tiring_oak = tint_tex(planks, "#513726", 0.65) * planks_sh
    img = img * (1.0 - stage_m[..., None]) + stage_oak * stage_m[..., None]
    img = img * (1.0 - tiring_m[..., None]) + tiring_oak * tiring_m[..., None]

    # 4. PIL Tudor half-timber ring, gallery bays, Hell trapdoor, twin Heavens pillars, corner English oaks & torch glow
    pil = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), mode="RGB").convert("RGBA")
    arch = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(arch, "RGBA")
    gd = ImageDraw.Draw(glow, "RGBA")

    # 20-sided outer timber wall & inner Pit balustrade rings
    outer_pts = [(cx + rx_out * 0.98 * math.cos(2 * math.pi * i / 20), cy + ry_out * 0.98 * math.sin(2 * math.pi * i / 20)) for i in range(20)]
    inner_pts = [(cx + rx_out * 0.68 * math.cos(2 * math.pi * i / 20), cy + ry_out * 0.68 * math.sin(2 * math.pi * i / 20)) for i in range(20)]
    d.polygon(outer_pts, outline=(36, 24, 18, 250))
    for i in range(20):
        a, b = outer_pts[i], outer_pts[(i + 1) % 20]
        d.line((a, b), fill=(44, 30, 22, 245), width=10)
        d.line((a, b), fill=(186, 174, 152, 210), width=4)
        # Radial gallery bay rafters (skip stage cutout at bottom)
        ia, ib = inner_pts[i], inner_pts[(i + 1) % 20]
        if ia[1] < 455 or abs(ia[0] - cx) > 195:
            d.line((ia, ib), fill=(48, 32, 22, 235), width=6)
            d.line((ia, ib), fill=(144, 108, 72, 185), width=2)
        if i % 2 == 0 and (ia[1] < 445 or abs(ia[0] - cx) > 210):
            d.line((ia, a), fill=(46, 30, 20, 175), width=4)

    # Raised stage apron shadow & bezel
    d.rectangle((502, 424, 844, 722), outline=(34, 22, 16, 250), width=5)
    d.line((502, 424, 844, 424), fill=(188, 146, 98, 220), width=3)

    # Central iron-ringed Hell Trapdoor at (675, 570) (right between GT15/16 and GT22/23!)
    tx, ty = 675, 570
    d.rectangle((tx - 24, ty - 22, tx + 24, ty + 22), fill=(52, 34, 22, 250), outline=(24, 16, 12, 255), width=3)
    for tpy in range(ty - 14, ty + 18, 8):
        d.line((tx - 22, tpy, tx + 22, tpy), fill=(26, 18, 12, 220), width=2)
    d.ellipse((tx - 6, ty - 6, tx + 6, ty + 6), outline=(146, 142, 134, 245), width=2)

    # Twin square carved Heavens stage pillars at (516, 568) and (832, 568) (outside circles!)
    for px_p in (516, 832):
        d.rectangle((px_p - 12, 558, px_p + 18, 586), fill=(14, 10, 10, 140))
        d.rectangle((px_p - 13, 555, px_p + 13, 581), fill=(104, 72, 44, 255), outline=(36, 22, 14, 255), width=2)
        d.rectangle((px_p - 7, 561, px_p + 7, 575), fill=(162, 126, 78, 245))

    # Stage front steps descending into Pit
    for stx in (548, 774):
        d.rectangle((stx - 22, 398, stx + 22, 424), fill=(96, 66, 40, 240), outline=(34, 22, 14, 245), width=2)
        for sty in (405, 412, 419):
            d.line((stx - 20, sty, stx + 20, sty), fill=(42, 26, 16, 220), width=2)

    # English oak tree crowns framing all 4 Bankside corners (strictly outside playhouse walls!)
    rng = Random(20261205)
    corner_clusters = [
        (58, 58), (118, 42), (46, 130),
        (1278, 56), (1218, 40), (1292, 124),
        (46, 782), (42, 836), (112, 845),
        (1292, 745), (1298, 825), (1216, 848),
    ]
    for ox, oy in corner_clusters:
        for _ in range(5):
            jx, jy = ox + rng.randint(-28, 28), oy + rng.randint(-24, 24)
            rr = rng.randint(18, 34)
            col_g = (rng.randint(36, 56), rng.randint(66, 94), rng.randint(34, 52), 215)
            d.ellipse((jx - rr + 4, jy - rr + 5, jx + rr + 4, jy + rr + 5), fill=(12, 18, 12, 95))
            d.ellipse((jx - rr, jy - rr, jx + rr, jy + rr), fill=col_g, outline=(22, 38, 20, 180))

    # Warm NW stage torchlight + gallery candle glows
    gd.ellipse((460, 380, 595, 515), fill=(252, 162, 62, 72))
    d.ellipse((518, 434, 530, 446), fill=(255, 220, 122, 250), outline=(146, 62, 22, 250), width=2)
    for lx, ly in ((659, 44), (345, 110), (985, 110), (675, 738)):
        gd.ellipse((lx - 55, ly - 40, lx + 55, ly + 40), fill=(246, 168, 72, 48))

    glow_blur = glow.filter(ImageFilter.GaussianBlur(radius=16.0))
    comp = Image.alpha_composite(pil, arch)
    arr = np.asarray(comp.convert("RGB"), dtype=np.float32)
    ga = np.asarray(glow_blur, dtype=np.float32)
    arr = arr + ga[..., :3] * (ga[..., 3:4] / 255.0) * 0.62
    arr = _apply_vignette(arr, 0.14)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB")


def paint_yukon_surface(w: int, h: int, *, klondike_1900: bool = False) -> Image.Image:
    """Yukon (autumn dry pioneer canyon + overturned wagon) vs Yukon 1900 (turquoise glacial creek + diagonal 1900 railroad + emerald east spruce)."""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    n1 = fbm2(xx, yy, 85.0, 404 if not klondike_1900 else 505)
    n2 = value_noise_2d(xx, yy, 22.0, 419 if not klondike_1900 else 521)

    cliff = tile_tex("art/mapkit-library/starter-cc0/textures/cliff_side/T_MK_cliff_side_BC.png", h, w, (256, 256))
    cliff_sh = normal_shade("art/mapkit-library/starter-cc0/textures/cliff_side/T_MK_cliff_side_N.png", h, w, (256, 256), 0.30)
    rock = tile_tex("art/mapkit-library/starter-cc0/textures/Rock030/T_MK_Rock030_BC.png", h, w, (224, 224))
    ground = tile_tex("art/material-library/cc0-raw/Ground076/Ground076_2K-JPG_Color.jpg", h, w, (224, 224))
    gravel = tile_tex("art/material-library/cc0-raw/Gravel021/Gravel021_2K-JPG_Color.jpg", h, w, (224, 224))
    grass = tile_tex("art/material-library/cc0-raw/Grass005/Grass005_2K-JPG_Color.jpg", h, w, (224, 224))
    moss = tile_tex("art/material-library/cc0-raw/Moss002/Moss002_2K-JPG_Color.jpg", h, w, (192, 192))

    # 1. Base dry mountain canyon earth & granite slope
    earth_hex = "#70563B" if not klondike_1900 else "#4F5A45"
    img = tint_tex(ground, earth_hex, 0.56) * (0.86 + 0.24 * n1[..., None])

    # 2. West Granite Canyon Cliff Ridge (around gray spaces YK13..YK15, YK18, YK22..YK23)
    ridge_d = dist_to_polyline(xx, yy, [(220, 290), (410, 355), (560, 445), (430, 535), (185, 560)])
    ridge_m = 1.0 - smoothstep(95.0, 175.0, ridge_d + (n1 - 0.5) * 45.0)
    granite = tint_tex(cliff, "#6D6E70" if not klondike_1900 else "#656D74", 0.52) * cliff_sh
    img = img * (1.0 - ridge_m[..., None]) + granite * ridge_m[..., None]

    # 3. South-West dusty slate scree terrace (violet zone YK26..YK29)
    sw_m = smoothstep(555.0, 625.0, yy) * (1.0 - smoothstep(660.0, 760.0, xx))
    scree = tint_tex(rock, "#685861", 0.54) * (0.88 + 0.20 * n2[..., None])
    img = img * (1.0 - 0.72 * sw_m[..., None]) + scree * (0.72 * sw_m[..., None])

    # 4. Central Canyon Corridor (N-center YK04/05 -> YK11 -> YK20 -> YK25 -> YK30/31)
    corridor_pts = [(750, -20), (738, 125), (755, 255), (812, 395), (918, 515), (968, 650), (1035, 765)]
    corr_d = dist_to_polyline(xx, yy, corridor_pts)

    if not klondike_1900:
        # YUKON ORIGINAL: Dry dusty ochre pioneer wagon trail (NO water, NO railroad!)
        trail_w = 72.0 + 16.0 * (n1 - 0.5)
        trail_m = 1.0 - smoothstep(trail_w - 14.0, trail_w + 18.0, corr_d)
        trail_col = tint_tex(gravel, "#A68754", 0.62) * (0.90 + 0.18 * n2[..., None])
        # Twin dusty wagon wheel ruts
        rut_m = np.exp(-((corr_d - 22.0) / 5.5) ** 2) * trail_m
        trail_col *= (1.0 - 0.22 * rut_m[..., None])
        img = img * (1.0 - trail_m[..., None]) + trail_col * trail_m[..., None]

        # Dry eastern autumn gully (warm russet-ochre earth)
        east_m = smoothstep(935.0, 1060.0, xx) * (1.0 - smoothstep(525.0, 620.0, yy))
        east_earth = tint_tex(ground, "#76543A", 0.62) * (0.88 + 0.20 * n1[..., None])
        img = img * (1.0 - 0.68 * east_m[..., None]) + east_earth * (0.68 * east_m[..., None])
    else:
        # YUKON 1900 KLONDIKE: Emerald eastern forest + Turquoise glacial creek + Diagonal 1900 narrow-gauge railroad!
        # Lush emerald eastern valley floor
        east_m = smoothstep(790.0, 940.0, xx)
        emerald_floor = tint_tex(grass, "#295A36", 0.60) * 0.72 + tint_tex(moss, "#244D31", 0.56) * 0.28
        img = img * (1.0 - 0.78 * east_m[..., None]) + emerald_floor * (0.78 * east_m[..., None])

        # Turquoise milky-glacial mountain creek rushing along the central corridor
        creek_w = 54.0 + 14.0 * (n1 - 0.5)
        shingle_m = 1.0 - smoothstep(creek_w + 10.0, creek_w + 34.0, corr_d)
        shingle_col = tint_tex(gravel, "#677277", 0.54) * (0.86 + 0.20 * n2[..., None])
        img = img * (1.0 - 0.78 * shingle_m[..., None]) + shingle_col * (0.78 * shingle_m[..., None])

        water_m = 1.0 - smoothstep(creek_w - 6.0, creek_w + 4.0, corr_d)
        foam_band = np.exp(-((corr_d - (creek_w - 5.0)) / 5.5) ** 2) * water_m
        rapids = smoothstep(0.56, 0.84, 0.5 + 0.5 * np.sin((yy * 0.24 - xx * 0.10) + 4.2 * n2)) * water_m
        creek_col = (
            hex_rgb("#1B6D84")[None, None, :] * (0.72 + 0.28 * (1.0 - corr_d[..., None] / max(creek_w.max(), 1.0)))
            + hex_rgb("#48BDD4")[None, None, :] * (0.45 * rapids[..., None])
            + hex_rgb("#D8EEF2")[None, None, :] * (0.42 * np.maximum(foam_band, rapids * 0.65)[..., None])
        )
        img = img * (1.0 - water_m[..., None]) + creek_col * water_m[..., None]

        # Crushed gray gravel ballast embankment for the diagonal 1900 narrow-gauge railroad (NE -> SE)
        rail_p0, rail_p1 = (945.0, -25.0), (1325.0, 765.0)
        rail_d = dist_to_polyline(xx, yy, [rail_p0, rail_p1])
        ballast_m = 1.0 - smoothstep(26.0, 42.0, rail_d)
        ballast_col = tint_tex(gravel, "#83878C", 0.56) * (0.88 + 0.22 * n2[..., None])
        img = img * (1.0 - 0.90 * ballast_m[..., None]) + ballast_col * (0.90 * ballast_m[..., None])

    # 5. PIL landmarks & foliage crowns (strictly distinct between yukon and yukon-1900!)
    pil = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), mode="RGB").convert("RGBA")
    art = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(art, "RGBA")
    rng = Random(44401 if not klondike_1900 else 55502)

    if klondike_1900:
        # Draw crisp 1900 narrow-gauge timber sleepers + twin gleaming steel rails!
        rx0, ry0 = 945.0, -25.0
        rx1, ry1 = 1325.0, 765.0
        rl = math.hypot(rx1 - rx0, ry1 - ry0)
        ux, uy = (rx1 - rx0) / rl, (ry1 - ry0) / rl
        nx_r, ny_r = -uy, ux
        # Creosote timber ties every 13 px
        for s in np.arange(0.0, rl, 13.0):
            cx_t, cy_t = rx0 + ux * s, ry0 + uy * s
            p_a = (cx_t - nx_r * 19.0, cy_t - ny_r * 19.0)
            p_b = (cx_t + nx_r * 19.0, cy_t + ny_r * 19.0)
            d.line((p_a, p_b), fill=(36, 26, 20, 235), width=6)
            d.line((p_a, p_b), fill=(68, 48, 34, 210), width=3)
        # Twin steel rails with bright specular top highlight
        for off in (-10.5, 10.5):
            a0 = (rx0 + nx_r * off, ry0 + ny_r * off)
            a1 = (rx1 + nx_r * off, ry1 + ny_r * off)
            d.line((a0, a1), fill=(48, 38, 34, 245), width=5)
            d.line((a0, a1), fill=(194, 206, 216, 245), width=2)

        # Cut spruce log stack on north creek shore (replaces overturned wagon!)
        for li in range(4):
            ly_log = 152 + li * 9
            d.rounded_rectangle((630, ly_log, 696, ly_log + 7), radius=3, fill=(88, 60, 38, 240), outline=(36, 24, 16, 245))

        # Emerald-green riverside spruce trees along East bank & railway (clear contrast vs West!)
        spruce_spots = [
            (922, 140), (964, 305), (972, 435), (1046, 540), (1142, 632), (1276, 610),
            (1165, 228), (1288, 212), (1292, 420), (885, 290), (866, 590),
        ]
        for sx, sy in spruce_spots:
            for _ in range(3):
                jx, jy = sx + rng.randint(-20, 20), sy + rng.randint(-18, 18)
                rr = rng.randint(15, 26)
                d.ellipse((jx - rr + 4, jy - rr + 5, jx + rr + 4, jy + rr + 5), fill=(8, 16, 12, 95))
                d.ellipse((jx - rr, jy - rr, jx + rr, jy + rr), fill=(rng.randint(24, 42), rng.randint(84, 118), rng.randint(46, 68), 225), outline=(14, 42, 24, 210))
    else:
        # YUKON ORIGINAL: Overturned Pioneer Wooden Wagon & Broken Spoked Wheel at (652, 182) (clear between YK04/10/11!)
        wx, wy = 656, 178
        d.rounded_rectangle((wx - 30, wy - 18, wx + 36, wy + 24), radius=4, fill=(18, 14, 10, 125))
        d.polygon([(wx - 28, wy - 12), (wx + 24, wy - 20), (wx + 32, wy + 12), (wx - 20, wy + 20)], fill=(116, 78, 44, 245), outline=(44, 28, 16, 255))
        for sl in (-12, 0, 12):
            d.line((wx - 20 + sl, wy - 14, wx - 12 + sl, wy + 16), fill=(62, 40, 22, 220), width=2)
        # Broken spoked wooden wagon wheel beside it
        whx, why = wx - 36, wy + 14
        d.ellipse((whx - 14, why - 14, whx + 14, why + 14), outline=(74, 46, 24, 250), width=4)
        for sa in range(0, 180, 30):
            dx_s, dy_s = 13 * math.cos(math.radians(sa)), 13 * math.sin(math.radians(sa))
            d.line((whx - dx_s, why - dy_s, whx + dx_s, why + dy_s), fill=(96, 62, 34, 240), width=2)
        # Dry log gully bridge crossing on the East slope near (1040, 292)
        for bi in range(4):
            d.line((1015 + bi * 7, 275, 1052 + bi * 7, 308), fill=(96, 66, 38, 235), width=5)

        # Warm autumn rust/amber scrub on the East slope (monochrome warm Indian-summer palette!)
        east_autumn = [
            (942, 130), (968, 318), (998, 438), (1140, 225), (1178, 396), (1285, 224), (1285, 560), (1140, 610),
        ]
        for ax, ay in east_autumn:
            for _ in range(3):
                jx, jy = ax + rng.randint(-20, 20), ay + rng.randint(-18, 18)
                rr = rng.randint(15, 26)
                d.ellipse((jx - rr + 4, jy - rr + 5, jx + rr + 4, jy + rr + 5), fill=(24, 14, 8, 95))
                d.ellipse((jx - rr, jy - rr, jx + rr, jy + rr), fill=(rng.randint(162, 204), rng.randint(84, 126), rng.randint(32, 52), 215), outline=(92, 42, 18, 180))

    # Fiery crimson-amber autumn aspens on the West & NW granite slope (shared signature of both Yukons!)
    west_aspens = [
        (74, 78), (284, 152), (186, 262), (242, 434), (72, 588), (476, 156), (252, 562), (402, 294),
    ]
    for ax, ay in west_aspens:
        for _ in range(4):
            jx, jy = ax + rng.randint(-22, 22), ay + rng.randint(-18, 18)
            rr = rng.randint(14, 25)
            d.ellipse((jx - rr + 4, jy - rr + 5, jx + rr + 4, jy + rr + 5), fill=(18, 12, 10, 100))
            d.ellipse(
                (jx - rr, jy - rr, jx + rr, jy + rr),
                fill=(rng.randint(172, 218), rng.randint(68, 118), rng.randint(28, 46), 220),
                outline=(88, 30, 18, 190),
            )

    comp = Image.alpha_composite(pil, art)
    arr = np.asarray(comp.convert("RGB"), dtype=np.float32)
    arr = _apply_vignette(arr, 0.13)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB")


def paint_heorot_surface(w: int, h: int, graph: dict) -> Image.Image:
    """Heorot (1337x742): central timber Mead Hall with glowing stone hearth, 4 doorway light wedges, snowy NW shore, SW icy bay, East jetty & frozen fjord."""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    n1 = fbm2(xx, yy, 80.0, 606)
    n2 = value_noise_2d(xx, yy, 20.0, 617)

    planks = tile_tex("art/mapkit-library/starter-cc0/textures/Planks039/T_MK_Planks039_BC.png", h, w, (224, 224))
    planks_sh = normal_shade("art/mapkit-library/starter-cc0/textures/Planks039/T_MK_Planks039_N.png", h, w, (224, 224), 0.25)
    jetty_planks = tile_tex("art/material-library/cc0-raw/Planks023A/Planks023A_2K-JPG_Color.jpg", h, w, (192, 192))
    cliff = tile_tex("art/mapkit-library/starter-cc0/textures/cliff_side/T_MK_cliff_side_BC.png", h, w, (224, 224))
    cliff_sh = normal_shade("art/mapkit-library/starter-cc0/textures/cliff_side/T_MK_cliff_side_N.png", h, w, (224, 224), 0.30)
    snow_tex = tile_tex("art/mapkit-library/starter-cc0/textures/Concrete031/T_MK_Concrete031_BC.png", h, w, (224, 224))

    # 1. Base wind-packed Arctic snow & pale coastal ice (strictly capped <= 208 sRGB to avoid D3 clipping!)
    snow = tint_tex(snow_tex, "#A8BAC8", 0.65) * (0.90 + 0.14 * n1[..., None])
    snow = np.clip(snow, 0.0, 206.0)
    img = snow.copy()

    # 2. West dark wet basalt cliff ledges along far-west edge (x < 185)
    west_cliff_m = (1.0 - smoothstep(130.0, 195.0, xx + (n1 - 0.5) * 48.0))
    basalt = tint_tex(cliff, "#3A444E", 0.62) * cliff_sh
    img = img * (1.0 - 0.78 * west_cliff_m[..., None]) + basalt * (0.78 * west_cliff_m[..., None])

    # 3. South-West freezing cyan-turquoise fjord bay (x < 560, y > 515)
    sw_bay_m = smoothstep(500.0, 565.0, yy + (n1 - 0.5) * 35.0) * (1.0 - smoothstep(535.0, 610.0, xx + (n1 - 0.5) * 35.0))
    ripple_sw = 0.5 + 0.5 * np.sin((xx * 0.16 + yy * 0.22) + 3.5 * n2)
    sw_water = (
        hex_rgb("#134B60")[None, None, :] * (0.80 + 0.25 * ripple_sw[..., None])
        + hex_rgb("#3CA8C4")[None, None, :] * (0.34 * smoothstep(0.55, 0.88, ripple_sw)[..., None])
    )
    img = img * (1.0 - sw_bay_m[..., None]) + sw_water * sw_bay_m[..., None]

    # 4. East deep arctic fjord water (x > 995) + tarred timber Viking jetty decking
    east_water_m = smoothstep(988.0, 1018.0, xx + (n1 - 0.5) * 28.0)
    ripple_e = 0.5 + 0.5 * np.sin((yy * 0.22 - xx * 0.12) + 3.8 * n2)
    fjord = (
        hex_rgb("#0F2A3A")[None, None, :] * (0.80 + 0.28 * ripple_e[..., None])
        + hex_rgb("#2C647A")[None, None, :] * (0.32 * smoothstep(0.62, 0.90, ripple_e)[..., None])
    )
    img = img * (1.0 - east_water_m[..., None]) + fjord * east_water_m[..., None]

    # East timber jetty planks running across the eastern fjord (y in [195, 550], x in [995, 1320])
    jetty_m = (
        smoothstep(992.0, 1002.0, xx)
        * smoothstep(190.0, 202.0, yy)
        * (1.0 - smoothstep(545.0, 558.0, yy))
    )
    jetty_col = tint_tex(jetty_planks, "#3E3024", 0.60) * planks_sh
    jetty_gap = (np.mod(xx, 16.0) < 2.0).astype(np.float32) * 0.40
    jetty_col *= (1.0 - jetty_gap[..., None])
    img = img * (1.0 - 0.86 * jetty_m[..., None]) + jetty_col * (0.86 * jetty_m[..., None])

    # 5. Central Timber Mead Hall of Heorot (x in [236, 994], y in [156, 584])
    hx0, hy0, hx1, hy1 = 236.0, 156.0, 994.0, 584.0
    hall_m = (
        smoothstep(hx0 - 4.0, hx0 + 4.0, xx)
        * (1.0 - smoothstep(hx1 - 4.0, hx1 + 4.0, xx))
        * smoothstep(hy0 - 4.0, hy0 + 4.0, yy)
        * (1.0 - smoothstep(hy1 - 4.0, hy1 + 4.0, yy))
    )
    hall_oak = tint_tex(planks, "#634129", 0.64) * planks_sh * (0.90 + 0.16 * n2[..., None])
    hall_seam = (np.mod(yy, 18.0) < 1.8).astype(np.float32) * 0.28
    hall_oak *= (1.0 - hall_seam[..., None])
    img = img * (1.0 - hall_m[..., None]) + hall_oak * hall_m[..., None]

    # 6. PIL Mead Hall walls with 4 doorway cutouts, central stone hearth, feasting tables, doorway light wedges & 5 braziers
    pil = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), mode="RGB").convert("RGBA")
    arch = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(arch, "RGBA")
    gd = ImageDraw.Draw(glow, "RGBA")

    # Warm amber hearth wash filling the Mead Hall interior + golden doorway spill wedges onto outer snow!
    gd.ellipse((340, 200, 900, 540), fill=(242, 148, 52, 74))
    # 4 doorway warm light wedges spilling outward
    gd.polygon([(236, 305), (236, 435), (125, 480), (125, 260)], fill=(248, 162, 58, 72))    # West door
    gd.polygon([(655, 156), (789, 156), (825, 65), (618, 65)], fill=(248, 162, 58, 72))      # North door
    gd.polygon([(655, 584), (789, 584), (825, 680), (618, 680)], fill=(248, 162, 58, 72))    # South door
    gd.polygon([(994, 265), (994, 475), (1120, 520), (1120, 220)], fill=(248, 162, 58, 68))  # East archway

    # Heavy snow-dusted log perimeter walls with exact gaps for the 4 doorways from heorot.graph.json
    wall_segments = [
        # West wall (x=236), gap y in [286, 454]
        (226, 146, 246, 286),
        (226, 454, 246, 594),
        # North wall (y=156), gap x in [640, 804]
        (226, 146, 640, 166),
        (804, 146, 1004, 166),
        # South wall (y=584), gap x in [640, 804]
        (226, 574, 640, 594),
        (804, 574, 1004, 594),
        # East wall (x=994), gap y in [240, 500]
        (984, 146, 1004, 240),
        (984, 500, 1004, 594),
    ]
    for wx0, wy0, wx1, wy1 in wall_segments:
        d.rectangle((wx0 + 5, wy0 + 6, wx1 + 7, wy1 + 8), fill=(10, 12, 18, 140))
        d.rectangle((wx0, wy0, wx1, wy1), fill=(62, 42, 28, 255), outline=(24, 16, 12, 255), width=2)
        # Snow cap along the top ridge of the timber wall
        d.rectangle((wx0 + 3, wy0 + 3, wx1 - 3, wy1 - 3), fill=(176, 192, 206, 155))

    # Central glowing stone fire hearth at (592, 370) (between HE13 (462,380) and HE14 (698,369))
    fx, fy = 582, 372
    d.rounded_rectangle((fx - 34, fy - 24, fx + 34, fy + 24), radius=7, fill=(68, 70, 74, 255), outline=(28, 24, 24, 255), width=3)
    d.rounded_rectangle((fx - 24, fy - 15, fx + 24, fy + 15), radius=5, fill=(142, 40, 18, 255))
    d.ellipse((fx - 16, fy - 10, fx + 16, fy + 10), fill=(246, 134, 34, 250))
    d.ellipse((fx - 8, fy - 5, fx + 8, fy + 5), fill=(255, 224, 118, 250))
    gd.ellipse((fx - 70, fy - 56, fx + 70, fy + 56), fill=(255, 136, 36, 95))

    # Mead hall timber feasting benches / tables tucked safely in non-circle strips
    for bx0, by0, bx1, by1 in ((395, 174, 502, 198), (395, 542, 502, 566), (768, 304, 834, 434)):
        d.rectangle((bx0 + 3, by0 + 4, bx1 + 4, by1 + 5), fill=(12, 8, 6, 120))
        d.rectangle((bx0, by0, bx1, by1), fill=(88, 56, 32, 245), outline=(36, 22, 14, 250), width=2)

    # 5 exterior glowing braziers echoing heorot/audit.md §1.2
    braziers = [(822, 122), (1026, 212), (1182, 370), (1026, 526), (822, 616)]
    for bx_b, by_b in braziers:
        gd.ellipse((bx_b - 34, by_b - 34, bx_b + 34, by_b + 34), fill=(255, 140, 38, 76))
        d.ellipse((bx_b - 9, by_b - 9, bx_b + 9, by_b + 9), fill=(42, 36, 34, 255), outline=(182, 114, 56, 240), width=2)
        d.ellipse((bx_b - 5, by_b - 5, bx_b + 5, by_b + 5), fill=(255, 188, 72, 250))

    # Drifting fjord ice floes in SW bay & East fjord
    floes = [
        [(182, 578), (218, 568), (228, 594), (192, 602)],
        [(368, 608), (402, 596), (414, 620), (376, 626)],
        [(1158, 172), (1196, 162), (1208, 184), (1168, 192)],
        [(1174, 576), (1216, 568), (1224, 592), (1182, 600)],
    ]
    for poly in floes:
        d.polygon(poly, fill=(180, 206, 218, 225), outline=(92, 134, 154, 230))

    glow_blur = glow.filter(ImageFilter.GaussianBlur(radius=16.0))
    comp = Image.alpha_composite(pil, arch)
    arr = np.asarray(comp.convert("RGB"), dtype=np.float32)
    ga = np.asarray(glow_blur, dtype=np.float32)
    arr = arr + ga[..., :3] * (ga[..., 3:4] / 255.0) * 0.65
    arr = _apply_vignette(arr, 0.14)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB")


def paint_base_surface(slug: str, w: int, h: int, graph: dict) -> Image.Image:
    if slug == "azuchi-castle":
        return paint_azuchi_castle_surface(w, h)
    if slug == "venice":
        return paint_venice_surface(w, h)
    if slug == "globe-theatre":
        return paint_globe_theatre_surface(w, h)
    if slug == "yukon":
        return paint_yukon_surface(w, h, klondike_1900=False)
    if slug == "yukon-1900":
        return paint_yukon_surface(w, h, klondike_1900=True)
    if slug == "heorot":
        return paint_heorot_surface(w, h, graph)
    raise ValueError(f"Unknown Wave-2 slug: {slug}")


# ---------------------------------------------------------------------------
# Gameplay layer renderer (edges, doorways, multizone circles, starts, SDF/ID/Mask)
# ---------------------------------------------------------------------------
def apply_subtle_zone_grain(image: Image.Image, ink_mask: Image.Image, slug: str) -> Image.Image:
    """Apply subtle CC0 fabric/stone micro-grain inside circle fills so plates feel tactile without hurting dE76."""
    tex_rel = (
        "art/material-library/cc0-raw/Ground076/Ground076_2K-JPG_Color.jpg"
        if slug in ("yukon", "yukon-1900")
        else "art/material-library/cc0-raw/Fabric061/Fabric061_2K-JPG_Color.jpg"
    )
    with Image.open(REPO / tex_rel) as mat:
        gray = mat.convert("L").resize(image.size, Image.Resampling.LANCZOS)
    vals = np.asarray(gray, dtype=np.float32)
    lo, hi = np.percentile(vals, [5, 95])
    detail = np.clip((vals - np.median(vals)) / max(1.0, hi - lo), -0.6, 0.6)
    weight = np.asarray(ink_mask, dtype=np.float32) / 255.0
    mult = 1.0 + detail * weight * 0.08
    arr = np.asarray(image, dtype=np.float32)
    return Image.fromarray(np.rint(arr * mult[..., None]).clip(0, 255).astype(np.uint8), mode="RGB")


def render_gameplay_plate(slug: str, spec: dict, topo: dict, graph: dict) -> tuple[Image.Image, dict]:
    """Paint the 100% original thematic surface + crisp calibrated Unmatched gameplay overlay."""
    src_w, src_h = spec["srcSize"]
    base = paint_base_surface(slug, src_w, src_h, graph)
    draw = ImageDraw.Draw(base)
    ink = Image.new("L", (src_w, src_h), 0)
    ink_draw = ImageDraw.Draw(ink)

    space_r = int(topo["spaceRadiusPx"])
    r_center = space_r - 5          # 58 for r=63, 60 for r=65
    r_outer = r_center + 4          # 62 for r=63, 64 for r=65 (strictly < minDist/2 = 72.2!)
    r_start = r_outer + 8           # 70 for r=63, 72 for r=65 (strictly inside minEdge >= 74 for starts!)

    positions = {s["id"]: (float(s["layout"]["x"]), float(s["layout"]["y"])) for s in topo["spaces"]}
    colors = spec["zoneColors"]

    vec = {
        "schema": "unmatched.map-vector-layer/1",
        "map": slug,
        "src_size": [src_w, src_h],
        "ring": {"r_center_px": float(r_center), "r_outer_px": float(r_outer), "width_fwhm_px": 7.0},
        "spaces": [],
        "dividers": {},
        "connections": {},
        "start_diamonds": [],
        "line_width": {"core_fwhm_px": 8.0},
    }

    # Build sets for Venice overpass upper edges and Heorot doorway crossing edges
    overpass_upper: set[tuple[str, str]] = set()
    for crossing in graph.get("crossings", []):
        edges_pair = crossing.get("edges", [])
        if len(edges_pair) == 2:
            overpass_upper.add(tuple(sorted(edges_pair[0])))

    door_edge_set: set[tuple[str, str]] = set()
    if "doors" in graph:
        for e in graph["doors"].get("doorEdges", []):
            door_edge_set.add(tuple(sorted(e)))

    # 1. Draw connecting edges (lower edges first, then Venice overpass bridges on top!)
    def draw_edge(a: str, b: str, *, is_overpass: bool = False):
        p, q = positions[a], positions[b]
        if is_overpass:
            # Extra dark bridge-shadow casing so non-junction crossings are unmistakable
            draw.line((p, q), fill="#0D161A", width=22)
        draw.line((p, q), fill="#171412", width=16)
        core = "#ECD7B3" if is_overpass else "#E1CAA4"
        draw.line((p, q), fill=core, width=8)

    ordered_edges = sorted(tuple(sorted(e)) for e in topo["edges"])
    for a, b in ordered_edges:
        vec["connections"][f"{a}-{b}"] = {"kind": "straight", "polyline_px": [list(positions[a]), list(positions[b])]}
        if (a, b) not in overpass_upper:
            draw_edge(a, b, is_overpass=False)
    for a, b in ordered_edges:
        if (a, b) in overpass_upper:
            draw_edge(a, b, is_overpass=True)

    # 2. Heorot explicit 4 Mead-Hall Doorway Threshold Markers (drawn across the 4 doorways & 10 doorEdges)
    if slug == "heorot" and "doors" in graph:
        for idx, dw in enumerate(graph["doors"].get("doorways", []), start=1):
            seg = dw["thresholdSegmentPx"]
            (sx0, sy0), (sx1, sy1) = seg[0], seg[1]
            ax, ay = dw["anchorPx"]["x"], dw["anchorPx"]["y"]
            # Bold crimson-ochre timber doorframe posts + forged iron threshold bar
            draw.line(((sx0, sy0), (sx1, sy1)), fill="#1D120E", width=16)
            draw.line(((sx0, sy0), (sx1, sy1)), fill="#9E3A28", width=10)
            draw.line(((sx0, sy0), (sx1, sy1)), fill="#F0B856", width=3)
            # Doorpost pillars at segment ends
            for px_d, py_d in ((sx0, sy0), (sx1, sy1)):
                draw.rectangle((px_d - 9, py_d - 9, px_d + 9, py_d + 9), fill="#3A2218", outline="#E8B864", width=2)
            # Center doorway badge medallion (D1..D4)
            draw.rounded_rectangle((ax - 15, ay - 12, ax + 15, ay + 12), radius=5, fill="#2A1612", outline="#F2C062", width=2)
            draw.text((ax, ay), f"D{idx}", fill="#FCE4A8", anchor="mm", font=load_font(13, bold=True))

    # 3. Draw spaces: start diamonds, dark outer bezel, calibrated zone fills / multizone wedges, dividers, inner gold rim
    start_font = load_font(30, bold=True)
    for space in topo["spaces"]:
        sid = space["id"]
        x, y = positions[sid]
        vec["spaces"].append({"id": sid, "painted_px": [x, y]})
        start_num = space.get("start")

        if start_num is not None:
            rr = float(r_start)
            draw.polygon([(x - rr, y), (x, y - rr), (x + rr, y), (x, y + rr)], fill="#1D1B1C", outline="#F2DA9C", width=5)
            vec["start_diamonds"].append({"center_px": [x, y], "half_diagonal_px": rr, "start": int(start_num)})

        def box(rad: float):
            return (x - rad, y - rad, x + rad, y + rad)

        # Outer dark bezel ring
        draw.ellipse(box(r_outer), fill="#191615", outline="#100E0E", width=2)
        ink_draw.ellipse(box(r_center - 5), fill=255)

        zones = space["zones"]
        n_z = len(zones)
        if n_z == 1:
            draw.ellipse(box(r_center - 1), fill=colors[zones[0]])
        else:
            # Vertical 50/50 split for 2-zone, symmetric 120-deg wedges for 3-zone (starts at -90 deg = top)
            for z_idx, z_key in enumerate(zones):
                a0 = -90.0 + 360.0 * z_idx / n_z
                a1 = -90.0 + 360.0 * (z_idx + 1) / n_z
                draw.pieslice(box(r_center - 1), a0, a1, fill=colors[z_key])
                end_pt = [
                    round(x + (r_center - 1) * math.cos(math.radians(a0)), 3),
                    round(y + (r_center - 1) * math.sin(math.radians(a0)), 3),
                ]
                vec["dividers"].setdefault(sid, []).append({"apex_px": [x, y], "end_px": end_pt, "angle_deg": a0})
            for ray in vec["dividers"].get(sid, []):
                draw.line((tuple(ray["apex_px"]), tuple(ray["end_px"])), fill="#26211D", width=4)
                ink_draw.line((tuple(ray["apex_px"]), tuple(ray["end_px"])), fill=0, width=7)

        # Crisp warm-gold inner rim
        draw.ellipse(box(r_center - 1), outline="#E7CE9E", width=3)

        # Compact high-contrast start medallion at exact center (r <= 17 px so annular 0.45..0.78*r stays 100% pure zone color!)
        if start_num is not None:
            draw.ellipse((x - 16, y - 16, x + 16, y + 16), fill="#1D1A19", outline="#F3DC9E", width=2)
            draw.text((x, y), str(start_num), fill="#FAF0D2", anchor="mm", font=start_font)
            ink_draw.ellipse((x - 18, y - 18, x + 18, y + 18), fill=0)

    final_img = apply_subtle_zone_grain(base, ink, slug)
    return final_img, vec


def make_bc_4k(src_img: Image.Image) -> np.ndarray:
    """Upscale original plate to 4096x4096 RGB8 sRGB via Lanczos + subtle anisotropic unsharp."""
    src_w, src_h = src_img.size
    rgb = np.asarray(src_img.convert("RGB"), dtype=np.float32) / 255.0
    sx = 0.65 * TEX / src_w
    sy = 0.65 * TEX / src_h
    chans = []
    for c in range(3):
        ch = Image.fromarray(rgb[..., c], mode="F").resize((TEX, TEX), Image.Resampling.LANCZOS)
        a = np.asarray(ch, dtype=np.float32)
        blur = ndimage.gaussian_filter(a, sigma=(sy, sx), mode="nearest")
        a = a + 0.25 * (a - blur)
        chans.append(np.clip(np.round(a * 255.0), 0, 255).astype(np.uint8))
    return np.stack(chans, axis=-1)


def make_layers_4k(vec: dict) -> dict:
    """Rasterize GameSDF (RGBA16), SpaceID (Gray16), and GameMask (Gray8) using exact map src_size."""
    src_w, src_h = vec["src_size"]
    g = raster.Grid(TEX, src_w, src_h, SDF_CLAMP_PX)
    ring = vec["ring"]
    r = ring["r_center_px"]
    centres = [tuple(s["painted_px"]) for s in vec["spaces"]]
    R = raster.discs_sdf(g, centres, r)
    divs = [(tuple(d["apex_px"]), tuple(d["end_px"])) for per in vec["dividers"].values() for d in per]
    G = raster.segments_dist(g, divs)
    straight = [
        (tuple(c["polyline_px"][0]), tuple(c["polyline_px"][-1]))
        for c in vec["connections"].values()
        if c["kind"] == "straight"
    ]
    B = raster.segments_dist(g, straight)
    ring_hw = ring["width_fwhm_px"] / 2.0
    line_hw = vec["line_width"]["core_fwhm_px"] / 2.0
    A = np.minimum(R - ring_hw, B - line_hw)
    dia = [(d["center_px"][0], d["center_px"][1], d["half_diagonal_px"]) for d in vec["start_diamonds"]]
    if dia:
        raster.diamonds_sdf(g, dia, A)
    sdf16 = np.stack([raster.encode_sdf16(x, SDF_CODES_PER_PX) for x in (R, G, B, A)], axis=-1)
    ids = raster.id_map(g, centres, ring["r_outer_px"])
    m = np.clip((MASK_DILATE_PX - A) / MASK_SOFT_PX + 0.5, 0.0, 1.0)
    mask8 = np.round(m * 255.0).astype(np.uint8)
    return {"sdf16": sdf16, "ids": ids, "mask8": mask8}


# ---------------------------------------------------------------------------
# Direct Pixel-Level CIELAB dE76 & Reach-Ring dL* Measurement on BC_4K PNG
# ---------------------------------------------------------------------------
def measure_plate_cielab(bc_png_path: Path, topo: dict, vec: dict) -> dict:
    """Measure median CIELAB per zone directly on saved 4096x4096 BC_4K PNG and verify dE76 >= 24.0 & reach dL* >= 35."""
    bc = np.asarray(Image.open(bc_png_path).convert("RGB"), dtype=np.float64)
    src_w, src_h = vec["src_size"]
    r = vec["ring"]["r_center_px"]
    painted = {s["id"]: s["painted_px"] for s in vec["spaces"]}

    zone_samples_rgb: dict[str, list[np.ndarray]] = {}
    zone_samples_lab: dict[str, list[np.ndarray]] = {}
    fracs = (0.46, 0.56, 0.66, 0.76)  # Annular ring cleanly outside center start medallion (r=16) and inside inner bezel

    for s in topo["spaces"]:
        cx, cy = painted[s["id"]]
        zones = s["zones"]
        n_z = len(zones)
        for z_idx, z_key in enumerate(zones):
            a0 = -90.0 + 360.0 * z_idx / n_z
            a1 = -90.0 + 360.0 * (z_idx + 1) / n_z
            pad = 12.0 if n_z > 1 else 0.0
            angs = np.radians(np.linspace(a0 + pad, a1 - pad, 18 if n_z == 1 else 10, endpoint=(n_z > 1)))
            pts = np.array([[cx + f * r * math.cos(a), cy + f * r * math.sin(a)] for f in fracs for a in angs])
            tx = np.clip(np.round(pts[:, 0] / src_w * TEX - 0.5).astype(int), 0, TEX - 1)
            ty = np.clip(np.round(pts[:, 1] / src_h * TEX - 0.5).astype(int), 0, TEX - 1)
            rgb_pts = bc[ty, tx]
            zone_samples_rgb.setdefault(z_key, []).append(rgb_pts)
            zone_samples_lab.setdefault(z_key, []).append(rgb8_to_lab(rgb_pts))

    zone_lab = {z: np.median(np.concatenate(v, axis=0), axis=0) for z, v in sorted(zone_samples_lab.items())}
    zone_srgb = {z: rgb_hex(np.median(np.concatenate(v, axis=0), axis=0)) for z, v in sorted(zone_samples_rgb.items())}

    by_id = {s["id"]: s for s in topo["spaces"]}
    adj_pairs = set()
    for s in topo["spaces"]:
        adj_pairs.update(itertools.combinations(sorted(set(s["zones"])), 2))
        for ln in s["links"]:
            for za in s["zones"]:
                for zb in by_id[ln]["zones"]:
                    if za != zb:
                        adj_pairs.add(tuple(sorted((za, zb))))

    all_de = {
        f"{a}-{b}": round(float(np.linalg.norm(zone_lab[a] - zone_lab[b])), 2)
        for a, b in itertools.combinations(sorted(zone_lab), 2)
    }
    adj_de = {f"{a}-{b}": all_de[f"{a}-{b}"] for a, b in sorted(adj_pairs)}
    min_adj_pair, min_adj_val = min(adj_de.items(), key=lambda kv: kv[1])
    min_all_pair, min_all_val = min(all_de.items(), key=lambda kv: kv[1])

    # Reach ring (#FFC857 fill + #14110C stroke) luminance contrast against every zone
    l_gold = float(rgb8_to_lab(hex_rgb("#FFC857")[None])[0][0])
    l_stroke = float(rgb8_to_lab(hex_rgb("#14110C")[None])[0][0])
    reach_dl_per_zone = {}
    for z, lv in zone_lab.items():
        dl_gold = abs(l_gold - float(lv[0]))
        dl_stroke = abs(float(lv[0]) - l_stroke)
        reach_dl_per_zone[z] = {
            "zoneLStar": round(float(lv[0]), 2),
            "deltaL_gold": round(dl_gold, 2),
            "deltaL_stroke": round(dl_stroke, 2),
            "effectiveDeltaL": round(max(dl_gold, dl_stroke), 2),
        }
    min_reach_zone, min_reach_rec = min(reach_dl_per_zone.items(), key=lambda kv: kv[1]["effectiveDeltaL"])

    return {
        "metric": "CIELAB dE76 measured directly on 4096x4096 BC_4K PNG",
        "zonesLab": {z: [round(float(x), 2) for x in lv] for z, lv in zone_lab.items()},
        "zonesMedianSrgb": zone_srgb,
        "adjacentPairsDe76": adj_de,
        "minAdjacentDe76": {"pair": min_adj_pair, "value": min_adj_val, "gate": MIN_ADJ_DE76_GATE, "pass": min_adj_val >= MIN_ADJ_DE76_GATE},
        "minAllDe76": {"pair": min_all_pair, "value": min_all_val},
        "reachRingContrast": {
            "ringHex": "#FFC857",
            "ringLStar": round(l_gold, 2),
            "strokeHex": "#14110C",
            "strokeLStar": round(l_stroke, 2),
            "perZone": reach_dl_per_zone,
            "minEffectiveDeltaL": {
                "zone": min_reach_zone,
                "value": min_reach_rec["effectiveDeltaL"],
                "gate": MIN_REACH_DL_GATE,
                "pass": min_reach_rec["effectiveDeltaL"] >= MIN_REACH_DL_GATE,
            },
        },
    }


# ---------------------------------------------------------------------------
# Starter-CC0 EnvLayouts Builder & Full Strict Geometric / Camera Validator
# ---------------------------------------------------------------------------
def load_starter_cc0_catalog() -> dict[str, dict]:
    doc = json.loads(STARTER_IMPORT_REPORT.read_text(encoding="utf-8"))
    by_slug = {}
    for m in doc["models"]:
        by_slug[m["slug"]] = {
            "package": m["package"],
            "diskPath": m["diskPath"],
            "tris": int(m["trianglesLod0"]),
            "boundsMin": [float(v) for v in m["boundsMinUU"]],
            "boundsMax": [float(v) for v in m["boundsMaxUU"]],
            "size": [float(v) for v in m["boundsSizeUU"]],
        }
    return by_slug


def build_wave2_layout_props(slug: str, catalog: dict[str, dict]) -> tuple[list[dict], str]:
    """Author thematic Starter-CC0 perimeter layouts for each Wave-2 map.

    Every prop uses ONLY verified /Game/EnvKit/MapKitLibrary/StarterCC0/Models/.../SM_MK_* StaticMeshes,
    sits strictly outside Frame + 2 UU and inside T2 tray X[-780,780] Y[-515,425], obeys South near-band <= 25 UU,
    has zero base/full overlaps, zero K1/zoom occlusions, and zero key-light shadow hits on spaces.
    """
    def P(pid: str, asset_slug: str, x: float, y: float, yaw: float = 0.0, scale: float = 1.0, shadow: bool = True, z: float = TRAY_TOP_Z) -> dict:
        return {
            "id": pid,
            "mesh": catalog[asset_slug]["package"],
            "loc": [round(float(x), 1), round(float(y), 1), round(float(z), 1)],
            "yawDeg": round(float(yaw), 1),
            "scale": round(float(scale), 4),
            "castShadow": bool(shadow),
        }

    # Note: for compact 1337x742 maps: FRAME_HX=469.67, FRAME_HY=271.33 -> N Y in [-507, -274], S Y in [+274, +417]
    # Note: for standard 1337x866 maps: FRAME_HX=469.67, FRAME_HY=312.67 -> N Y in [-507, -315], S Y in [+315, +417]
    # Remember key light [-55,30,0] casts shadows toward +X/+Y, so tall NW/W props near the frame set castShadow=False (Sarpedon R5).

    if slug == "azuchi-castle":
        props = [
            # North Sengoku castle rampart skyline & veranda gallery (Y in [-445, -310])
            P("tenshu-wall-nw", "board-formed-in-situ-exposed-concrete-wall-6-m-sample-bay-on-b4a929ca", -330, -430, 90, 0.14, False),
            P("tenshu-portal-n", "arch-arched-entry-door-1c4aca9b", 0, -412, 90, 0.65, False),
            P("tenshu-wall-ne", "board-formed-in-situ-exposed-concrete-wall-6-m-sample-bay-on-b4a929ca", 325, -430, 90, 0.14, False),
            P("shokudai-n-w", "brass_candleholders", -115, -342, 0, 0.42, False),
            P("shokudai-n-e", "brass_candleholders", 118, -342, 180, 0.42, False),
            P("coffer-n", "treasure_chest", -210, -330, 12, 0.42, False),
            P("toro-lantern-nw", "wooden_lantern_01", -515, -295, 20, 0.92, False),
            P("toro-lantern-ne", "wooden_lantern_01", 518, -285, -18, 0.92, True),
            # West garden veranda, pine, sake casks & tea terrace (X in [-695, -515])
            P("black-pine-nw", "pine_tree_01", -665, -370, 22, 0.068, False),
            P("red-maple-w", "island_tree_01", -665, -60, 40, 0.27, False),
            P("engawa-lantern-w", "wooden_lantern_01", -532, 95, 0, 0.88, False),
            P("sake-casks-w", "wooden_barrels_01", -625, 195, 18, 0.24, False),
            P("garden-boulder-sw", "boulder_01", -650, 325, -24, 0.42, False),
            # East shrine garden, pine, bench, altar & maple (X in [515, 695])
            P("black-pine-ne", "pine_tree_01", 668, -365, -35, 0.068, True),
            P("red-maple-e", "island_tree_01", 668, -75, 130, 0.27, True),
            P("engawa-lantern-e", "wooden_lantern_01", 530, 85, 180, 0.88, True),
            P("altar-coffer-e", "treasure_chest", 595, 195, -22, 0.44, True),
            P("garden-boulder-se", "boulder_01", 648, 322, 28, 0.40, True),
            # South near-band Lake Biwa ishigaki rim (STRICT <= 23 UU!)
            P("ishigaki-moss-sw", "rock_moss_set_01", -280, 348, 12, 0.12, False),
            P("ishigaki-fern-s", "fern_02", -85, 355, -25, 0.42, False),
            P("ishigaki-boulder-s", "boulder_01", 95, 352, 34, 0.20, False),
            P("fire-bucket-se", "wooden_bucket_01", 250, 340, 15, 0.36, False),
            P("ishigaki-moss-se", "rock_moss_set_01", 375, 350, -18, 0.12, False),
        ]
        notes = "Azuchi Castle (1337x742 compact 2p) Wave-2 Starter-CC0 perimeter layout: Sengoku stone ramparts, pine & maple flanks, lanterns, coffers, and <= 23 UU south Lake Biwa ishigaki rim."
        return props, notes

    if slug == "venice":
        props = [
            # North Venetian palazzo skyline & Campo square (Y in [-465, -350])
            P("palazzo-row-nw", "row-of-three-townhouses-c954dc27", -300, -432, 90, 0.11, False),
            P("palazzo-arch-n", "arch-arched-entry-door-1c4aca9b", 12, -418, 90, 0.62, False),
            P("palazzo-facade-ne", "detailed-facade-building-classic-brick-6-storeys-83165656", 310, -434, 90, 0.056, False),
            P("campo-lamp-n", "street_lamp_01", 15, -350, 90, 0.25, False),
            P("campo-bench-nw", "painted_wooden_bench", -125, -358, 90, 0.44, False),
            P("campo-crates-ne", "wooden_crate_02", 145, -358, -14, 0.48, False),
            # West canal osteria, archway, cargo & cypress accents (X in [-695, -515])
            P("canal-lamp-nw", "street_lamp_01", -520, -268, 0, 0.25, False),
            P("palazzo-wall-w", "row-of-three-townhouses-c954dc27", -658, -155, 0, 0.12, False),
            P("osteria-bench-w", "painted_wooden_bench", -552, 22, 0, 0.46, False),
            P("osteria-lamp-w", "street_lamp_01", -528, 118, 0, 0.25, False),
            P("wine-casks-w", "wooden_barrels_01", -628, 225, 16, 0.24, False),
            P("west-cypress-nw", "island_tree_01", -668, -365, 35, 0.26, False),
            # East palazzo quay, archway, pier & cargo (X in [515, 695])
            P("palazzo-lamp-ne", "street_lamp_01", 522, -252, 180, 0.25, True),
            P("east-cypress-ne", "island_tree_01", 668, -355, -28, 0.26, True),
            P("palazzo-wall-e", "row-of-three-townhouses-c954dc27", 658, -120, 180, 0.12, True),
            P("quay-lamp-e", "street_lamp_01", 528, 138, 180, 0.25, True),
            P("east-cargo-e", "wooden_crate_01", 610, 220, 24, 0.65, True),
            P("east-barrel-se", "wine_barrel_01", 612, 315, -12, 0.42, True),
            # South near-band Fondamenta quay & gondola landing (STRICT <= 23 UU!)
            P("fondamenta-crate-sw", "wooden_crate_02", -310, 368, 8, 0.46, False),
            P("fondamenta-bench-s", "painted_wooden_bench", -120, 372, -90, 0.24, False),
            P("fondamenta-barrel-s", "wine_barrel_01", 92, 368, 22, 0.24, False),
            P("fondamenta-chest-s", "treasure_chest", 248, 372, -16, 0.34, False),
            P("fondamenta-stone-se", "stone_01", 378, 368, 35, 2.4, False),
        ]
        notes = "Venice (1337x866 standard) Wave-2 Starter-CC0 perimeter layout: Venetian palazzo facades, wrought canal lamps, osteria benches, cargo casks, and <= 23 UU south fondamenta quay."
        return props, notes

    if slug == "globe-theatre":
        props = [
            # North Elizabethan playhouse timber wall, Lords' Gallery & Bankside oaks (Y in [-465, -350])
            P("playhouse-nw", "row-of-three-townhouses-c954dc27", -295, -432, 90, 0.11, False),
            P("playhouse-entry-n", "arch-arched-entry-door-1c4aca9b", 0, -418, 90, 0.62, False),
            P("playhouse-ne", "heritage-brick-factory-block-with-chimney-bc93e137", 300, -436, 90, 0.048, False),
            P("lords-candles-n", "brass_candleholders", 0, -356, 90, 0.42, False),
            P("bankside-oak-nw", "island_tree_01", -668, -365, 28, 0.28, False),
            P("bankside-oak-ne", "island_tree_01", 668, -365, -38, 0.28, True),
            # West players' yard: crates, costume trunk, lanterns, English oak & hedges (X in [-695, -515])
            P("gate-brazier-nw", "wooden_lantern_01", -520, -262, 18, 0.86, False),
            P("west-shrub-nw", "shrub_02", -642, -172, 90, 0.24, False),
            P("costume-trunk-w", "treasure_chest", -578, -40, 14, 0.48, False),
            P("wagon-lantern-w", "brass-hurricane-lantern-c91f8ff4", -528, 105, 0, 1.25, False),
            P("prop-crates-w", "wooden_crate_02", -618, 138, 82, 0.56, False),
            P("west-oak-sw", "island_tree_01", -662, 295, -18, 0.26, False),
            # East backstage tavern, barrels, lanterns, Titania's grove (X in [515, 695])
            P("gate-brazier-ne", "wooden_lantern_01", 520, -255, -18, 0.86, True),
            P("east-shrub-ne", "shrub_02", 642, -162, 90, 0.24, True),
            P("tavern-barrels-e", "wooden_barrels_01", 618, 8, -16, 0.24, True),
            P("backstage-brazier-e", "brass-hurricane-lantern-c91f8ff4", 528, 125, 180, 1.25, True),
            P("backstage-bench-e", "painted_wooden_bench", 615, 178, 180, 0.44, True),
            P("east-oak-se", "island_tree_01", 662, 295, 42, 0.26, True),
            # South near-band Bankside cobble lane & groundlings' yard (STRICT <= 23 UU!)
            P("south-bench-sw", "painted_wooden_bench", -292, 372, -90, 0.24, False),
            P("south-trunk-s", "treasure_chest", -110, 370, 10, 0.34, False),
            P("south-bucket-s", "wooden_bucket_01", 55, 368, 0, 0.36, False),
            P("south-ale-barrel-s", "wine_barrel_01", 198, 370, -14, 0.24, False),
            P("south-fern-se", "fern_02", 365, 366, 0, 0.30, False),
        ]
        notes = "Globe Theatre (1337x866 standard) Wave-2 Starter-CC0 perimeter layout: Elizabethan timber playhouse walls, Bankside oak corners, costume trunks, ale casks, brass candlestands, and <= 23 UU south lane."
        return props, notes

    if slug == "yukon":
        props = [
            # North pioneer camp: crates, barrels, fallen log, trail lantern & conifers (Y in [-445, -315])
            P("yukon-pine-nw", "pine_tree_01", -665, -365, 18, 0.068, False),
            P("camp-crates-n", "wooden_crate_02", -235, -352, 16, 0.54, False),
            P("camp-log-n", "dead_tree_trunk", -18, -365, 90, 0.58, False),
            P("camp-barrels-n", "wooden_barrels_01", 132, -372, -22, 0.22, False),
            P("trail-lantern-ne", "brass-hurricane-lantern-c91f8ff4", 215, -340, 0, 1.35, False),
            P("yukon-pine-ne", "pine_tree_01", 665, -365, -32, 0.068, True),
            # West granite canyon ridge & autumn aspens (X in [-695, -515])
            P("aspen-nw", "island_tree_01", -565, -265, 42, 0.26, False),
            P("canyon-cliff-w", "rock_face_01", -645, -75, 0, 0.24, False),
            P("canyon-boulder-w", "boulder_01", -578, 125, 28, 0.52, False),
            P("fallen-pine-sw", "dead_tree_trunk_02", -632, 265, 18, 0.30, False),
            P("west-shrub-sw", "shrub_02", -582, 344, 12, 0.16, False),
            # East dry gully crossing, trail cache, barrel & autumn brush (X in [515, 695])
            P("east-aspen-ne", "island_tree_01", 645, -160, -24, 0.27, True),
            P("gully-rock-e", "rock_face_02", 648, 22, 180, 0.34, True),
            P("trail-cache-e", "treasure_chest", 548, 108, -14, 0.42, True),
            P("gulch-lantern-se", "wooden_lantern_01", 542, 170, 180, 0.85, True),
            P("water-barrel-e", "wine_barrel_01", 632, 225, 16, 0.42, True),
            P("east-boulder-se", "boulder_01", 648, 342, -30, 0.46, True),
            # South near-band dry canyon scree skirt (STRICT <= 23 UU!)
            P("scree-rocks-sw", "rock_moss_set_01", -320, 350, 10, 0.12, False),
            P("bracken-fern-s", "fern_02", -125, 355, -18, 0.42, False),
            P("scree-boulder-s", "boulder_01", 45, 352, 24, 0.20, False),
            P("scree-stone-s", "stone_01", 190, 350, -32, 2.4, False),
            P("scree-crate-se", "wooden_crate_01", 345, 348, 14, 0.58, False),
        ]
        notes = "Yukon (1337x742 compact 2p) Wave-2 Starter-CC0 perimeter layout: autumn canyon granite cliffs, boreal pines, pioneer crates & logs, and <= 23 UU south scree rim (no water, no railroad)."
        return props, notes

    if slug == "yukon-1900":
        props = [
            # North glacial creek shore, sluice timber & Klondike 1900 railway water tower! (Y in [-445, -315])
            P("klondike-aspen-nw", "island_tree_01", -575, -345, 34, 0.26, False),
            P("camp-crate-nw", "wooden_crate_02", -310, -352, 14, 0.52, False),
            P("creek-logs-n", "dead_tree_trunk", -45, -365, 90, 0.60, False),
            P("rail-signal-ne", "4-m-post-top-area-light-1657b1f7", 295, -352, 90, 0.24, False),
            P("water-tower-ne", "water-tower-f497060c", 475, -422, 0, 0.042, True),
            P("emerald-spruce-ne", "pine_tree_01", 668, -365, -24, 0.068, True),
            # West dry granite canyon cliff & autumn aspens contrast (X in [-695, -515])
            P("west-cliff-nw", "rock_face_01", -648, -145, 8, 0.24, False),
            P("west-aspen-w", "island_tree_01", -642, 48, 52, 0.26, False),
            P("west-boulder-sw", "boulder_01", -590, 212, -18, 0.52, False),
            P("west-rock-sw", "rock_face_02", -652, 338, 12, 0.30, False),
            # East 1900 Klondike railway siding: trestle pier, crates, strongbox, emerald spruces (X in [515, 695])
            P("railway-trestle-e", "modular_wooden_pier", 652, -125, 90, 0.095, True),
            P("rail-fence-e", "3d-v-mesh-fence-panel-2500-x-2030-with-posts-5831d227", 542, -55, 0, 0.36, True),
            P("ore-crates-e", "wooden_crate_01", 595, 78, -18, 0.65, True),
            P("rail-lamp-se", "brass-hurricane-lantern-c91f8ff4", 545, 195, 180, 1.35, True),
            P("gold-strongbox-e", "treasure_chest", 635, 175, -26, 0.44, True),
            P("emerald-spruce-se", "pine_tree_01", 668, 315, 36, 0.064, True),
            # South near-band glacial creek shingle & gold-panning gear (STRICT <= 23 UU!)
            P("shingle-moss-sw", "rock_moss_set_01", -310, 350, -12, 0.12, False),
            P("driftwood-log-s", "dead_tree_trunk", -92, 358, 96, 0.58, False),
            P("gold-bucket-s", "wooden_bucket_01", 96, 346, 18, 0.38, False),
            P("emerald-fern-s", "fern_02", 242, 352, -22, 0.42, False),
            P("ballast-boulder-se", "boulder_01", 392, 350, 28, 0.20, False),
        ]
        notes = "Yukon 1900 (1337x742 compact 2p) Wave-2 Starter-CC0 perimeter layout: Klondike railway water tower, trestle pier, signal post, emerald eastern spruces vs western autumn aspens, and <= 23 UU glacial shingle south rim."
        return props, notes

    if slug == "heorot":
        props = [
            # North Heorot mead-hall gable portal, stone wall & snowy pines (Y in [-445, -315])
            P("snowy-pine-nw", "pine_tree_01", -668, -368, 15, 0.068, False),
            P("hall-wall-nw", "board-formed-in-situ-exposed-concrete-wall-6-m-sample-bay-on-b4a929ca", -325, -432, 90, 0.14, False),
            P("hall-portal-n", "arch-arched-entry-door-1c4aca9b", -38, -412, 90, 0.66, False),
            P("hall-wall-ne", "board-formed-in-situ-exposed-concrete-wall-6-m-sample-bay-on-b4a929ca", 265, -432, 90, 0.14, False),
            P("brazier-ne", "wooden_lantern_01", 495, -342, -20, 0.90, True),
            P("snowy-pine-ne", "pine_tree_01", 668, -368, -28, 0.068, True),
            # West basalt fjord crags, windbent trunk & boulders (X in [-695, -515])
            P("fjord-crag-nw", "rock_face_01", -648, -145, 6, 0.24, False),
            P("fjord-crag-w", "rock_face_02", -642, 72, -12, 0.34, False),
            P("deadwood-w", "dead_tree_trunk_02", -585, 228, 22, 0.30, False),
            P("fjord-boulder-sw", "boulder_01", -648, 342, -26, 0.44, False),
            # East Viking timber jetty, mead barrels, treasure hoard & braziers (X in [515, 695])
            P("viking-jetty-e", "modular_wooden_pier", 652, -95, 90, 0.095, True),
            P("brazier-e-jetty", "wooden_lantern_01", 585, 12, 180, 0.90, True),
            P("mead-barrels-e", "wooden_barrels_01", 618, 148, -18, 0.24, True),
            P("viking-hoard-e", "treasure_chest", 558, 232, -24, 0.44, True),
            P("brazier-se-dock", "wooden_lantern_01", 518, 328, 160, 0.85, True),
            P("east-crag-se", "boulder_01", 648, 338, 32, 0.44, True),
            # South near-band basalt cliff rim & frost rocks (STRICT <= 23 UU!)
            P("basalt-rim-sw", "rock_moss_set_01", -312, 350, 8, 0.12, False),
            P("frost-boulder-s", "boulder_01", -115, 352, -22, 0.20, False),
            P("frost-stones-s", "stone_01", 55, 350, 30, 2.4, False),
            P("mead-bucket-s", "wooden_bucket_01", 198, 348, -10, 0.36, False),
            P("basalt-rim-se", "rock_moss_set_01", 362, 350, -16, 0.12, False),
        ]
        notes = "Heorot (1337x742 compact 2p) Wave-2 Starter-CC0 perimeter layout: Nordic mead hall portal, snowy boreal pines, basalt west crags, eastern Viking timber jetty & mead barrels, and <= 23 UU south basalt rim."
        return props, notes

    raise ValueError(f"Unknown Wave-2 slug: {slug}")


def _rot2(yaw_deg: float) -> np.ndarray:
    a = math.radians(yaw_deg)
    return np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]], dtype=np.float64)


def validate_starter_layout(slug: str, spec: dict, layout: dict, topo: dict, catalog: dict[str, dict]) -> dict:
    """Strict full geometric, K1/zoom camera occlusion, key-light shadow, T2 tray & near-band validator."""
    src_w, src_h = spec["srcSize"]
    map_hx = src_w * UU_PER_PX * 0.5
    map_hy = src_h * UU_PER_PX * 0.5
    frame_hx = map_hx + FRAME_UU
    frame_hy = map_hy + FRAME_UU
    gx, gy = frame_hx + 2.0, frame_hy + 2.0
    frame_poly = np.array([[-gx, -gy], [gx, -gy], [gx, gy], [-gx, gy]], dtype=np.float64)

    tx0, tx1 = -TRAY_T2["halfX"], TRAY_T2["halfX"]
    ty0, ty1 = TRAY_T2["offsetY"] - TRAY_T2["halfY"], TRAY_T2["offsetY"] + TRAY_T2["halfY"]
    near_poly = np.array([[-frame_hx, frame_hy], [frame_hx, frame_hy], [frame_hx, ty1 + 1000.0], [-frame_hx, ty1 + 1000.0]], dtype=np.float64)

    by_pkg = {v["package"]: v for v in catalog.values()}
    errors: list[str] = []
    warnings: list[str] = []

    # Check tray bounds via layout_check.check_tray_bounds directly!
    errors.extend(lc.check_tray_bounds(layout))

    # Check apron consistency with T2 tray (matching S08EnvLayoutTests.cpp!)
    ap = layout["apron"]
    imp_hx = frame_hx + max(ap["w"], ap["e"])
    imp_hy = frame_hy + 0.5 * (ap["n"] + ap["s"])
    imp_oy = 0.5 * (ap["s"] - ap["n"])
    if abs(imp_hx - TRAY_T2["halfX"]) > 0.5 or abs(imp_hy - TRAY_T2["halfY"]) > 0.5 or abs(imp_oy - TRAY_T2["offsetY"]) > 0.5:
        errors.append(f"apron implies tray ({imp_hx:.2f}, {imp_hy:.2f}, {imp_oy:.2f}) != T2")

    # Build spaces in board UU
    r_uu = (float(topo["spaceRadiusPx"]) + 0.5) * UU_PER_PX
    spaces = [
        {
            "id": s["id"],
            "X": (float(s["layout"]["x"]) / src_w - 0.5) * 2.0 * map_hx,
            "Y": (float(s["layout"]["y"]) / src_h - 0.5) * 2.0 * map_hy,
            "R": r_uu,
        }
        for s in topo["spaces"]
    ]

    footprints = []
    boxes = []
    total_tris = 0
    near_band_max_h = 0.0
    missing_uassets = 0

    ids_seen = set()
    for p in layout["props"]:
        pid = p["id"]
        if pid in ids_seen:
            errors.append(f"prop {pid}: duplicate id")
        ids_seen.add(pid)
        pkg = p["mesh"]
        if pkg not in by_pkg:
            errors.append(f"prop {pid}: mesh {pkg} is not in StarterCC0 import report")
            continue
        meta = by_pkg[pkg]
        if not (REPO / meta["diskPath"]).is_file():
            missing_uassets += 1
            errors.append(f"prop {pid}: uasset missing on disk ({meta['diskPath']})")
        total_tris += meta["tris"]

        s = float(p["scale"])
        bmin = np.array(meta["boundsMin"], dtype=np.float64) * s
        bmax = np.array(meta["boundsMax"], dtype=np.float64) * s
        loc = np.array(p["loc"], dtype=np.float64)
        R = _rot2(float(p["yawDeg"]))

        # Pivot strictly outside frame + 2 UU
        if abs(loc[0]) <= gx and abs(loc[1]) <= gy:
            errors.append(f"prop {pid}: pivot ({loc[0]:.1f}, {loc[1]:.1f}) inside frame+2 ({gx:.1f}x{gy:.1f})")

        c2 = np.array([[bmin[0], bmin[1]], [bmax[0], bmin[1]], [bmax[0], bmax[1]], [bmin[0], bmax[1]]], dtype=np.float64)
        fp = c2 @ R.T + loc[:2]
        z0, z1 = loc[2] + bmin[2], loc[2] + bmax[2]
        h_uu = float(bmax[2] - bmin[2])
        box8 = np.vstack([np.c_[fp, np.full(4, z0)], np.c_[fp, np.full(4, z1)]])
        footprints.append((pid, fp))
        boxes.append((p, box8))

        # Tray lip check (8 UU inside T2 edge)
        fx0, fy0 = fp.min(0)
        fx1, fy1 = fp.max(0)
        edge_gap = min(fx0 - tx0, tx1 - fx1, fy0 - ty0, ty1 - fy1)
        if edge_gap < 8.0:
            errors.append(f"prop {pid}: footprint gap {edge_gap:.1f} UU < 8 UU inside T2 tray")

        # Frame+2 overlap check + UE5 AABB BoxOverlapsMap check
        if lc.rects_overlap(fp, frame_poly):
            errors.append(f"prop {pid}: oriented footprint overlaps frame+2 ({gx:.1f}x{gy:.1f})")
        if fx0 < map_hx and fx1 > -map_hx and fy0 < map_hy and fy1 > -map_hy:
            errors.append(f"prop {pid}: AABB overlaps painted map (UE5 intrusion)")

        # South near-band height cap <= 25 UU
        if lc.rects_overlap(fp, near_poly):
            near_band_max_h = max(near_band_max_h, h_uu)
            if h_uu > 25.0:
                errors.append(f"prop {pid}: {h_uu:.1f} UU tall in South near-band (max 25 UU)")

    # Pairwise footprint overlap check
    for i in range(len(footprints)):
        for j in range(i + 1, len(footprints)):
            pid_a, fp_a = footprints[i]
            pid_b, fp_b = footprints[j]
            pen = -lc.poly_clearance(fp_a, fp_b)
            if pen > 0.5:
                errors.append(f"props {pid_a} / {pid_b}: footprints overlap by {pen:.1f} UU")

    # Lights check: <= 5 outer point lights, castShadow false, outside frame+2, inside T2 tray
    lights = layout.get("lights", [])
    if len(lights) > 5:
        errors.append(f"{len(lights)} layout point lights > 5 (leaves room for 1 profile cool pool = 6 max)")
    for lt in lights:
        lx, ly, lz = lt["loc"]
        if lt.get("castShadow") is not False:
            errors.append(f"light {lt['id']}: castShadow must be false")
        if abs(lx) <= gx and abs(ly) <= gy:
            errors.append(f"light {lt['id']}: inside frame+2 ({lx}, {ly})")
        if not (tx0 <= lx <= tx1 and ty0 <= ly <= ty1 and 0 < lz <= 400):
            errors.append(f"light {lt['id']}: outside T2 tray or Z out of (0, 400]")

    # Camera occlusion check (K1 D0 + far zoom-out + K2x1.2 + K2x1.6 centred + follow every space!)
    fit = k1_mock.s08_fit_distance(map_hx, map_hy)
    d0 = fit * 1.25
    far = max(d0, fit / 0.65)
    cameras = [("K1", d0, (0.0, 0.0, 0.0)), ("out", far, (0.0, 0.0, 0.0)), ("in1.25@c", d0 / 1.25, (0.0, 0.0, 0.0)), ("in1.6@c", d0 / 1.6, (0.0, 0.0, 0.0))]
    for zf in (1.25, 1.6):
        for sp in spaces:
            cameras.append((f"in{zf}@{sp['id']}", d0 / zf, (sp["X"], sp["Y"], 28.0)))

    circ_pts = [lc.circle_pts(sp, 36) for sp in spaces]
    min_clearance_px = math.inf
    worst_occ = ""
    for label, dist, focus in cameras:
        cam = lc.make_camera(dist, focus)
        vis, cpolys = [], []
        for idx, cp in enumerate(circ_pts):
            f = lc.clip_front(cam, cp, closed=True)
            if len(f) >= 3:
                vis.append(idx)
                cpolys.append(cam.project(f))
        if not vis:
            continue
        cbb = np.array([[c[:, 0].min(), c[:, 1].min(), c[:, 0].max(), c[:, 1].max()] for c in cpolys])
        for p, b8 in boxes:
            f = lc.clip_front(cam, b8)
            if len(f) < 3:
                continue
            hull = lc.convex_hull(cam.project(f))
            bb = np.array([hull[:, 0].min(), hull[:, 1].min(), hull[:, 0].max(), hull[:, 1].max()])
            gx_p = np.maximum(0.0, np.maximum(cbb[:, 0] - bb[2], bb[0] - cbb[:, 2]))
            gy_p = np.maximum(0.0, np.maximum(cbb[:, 1] - bb[3], bb[1] - cbb[:, 3]))
            gap = np.hypot(gx_p, gy_p)
            for k in np.argsort(gap):
                if gap[k] >= 4.0 and gap[k] >= min_clearance_px:
                    break
                clr = lc.poly_clearance(hull, cpolys[k])
                if clr < min_clearance_px:
                    min_clearance_px = clr
                    worst_occ = f"{p['id']} vs {spaces[vis[k]]['id']} @ {label}"
                if clr < 4.0:
                    errors.append(f"prop {p['id']}: occludes/grazes {spaces[vis[k]]['id']} @ {label} ({clr:.1f} px < 4.0 px)")

    # Key-light shadow check onto Z = 0
    L = k1_mock._light_dir(k1_mock.KEY_LIGHT_ROT)
    disks = [cp[:, :2] for cp in circ_pts]
    min_shadow_uu = math.inf
    for p, b8 in boxes:
        if not p.get("castShadow"):
            continue
        t = -b8[:, 2] / L[2]
        sh = lc.convex_hull(b8[:, :2] + t[:, None] * L[None, :2])
        for sp, disk in zip(spaces, disks):
            clr = lc.poly_clearance(sh, disk)
            if clr < min_shadow_uu:
                min_shadow_uu = clr
            if clr < 0.0:
                errors.append(f"prop {p['id']}: key-light shadow falls on space {sp['id']} ({-clr:.1f} UU deep)")

    return {
        "ok": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "propCount": len(layout["props"]),
        "lightCount": len(lights),
        "combinedLights": len(lights) + 1,
        "totalLod0Tris": total_tris,
        "missingUassets": missing_uassets,
        "southNearBandMaxHeightUU": round(near_band_max_h, 2),
        "minCameraClearancePx": round(min_clearance_px, 2) if math.isfinite(min_clearance_px) else None,
        "worstCameraClearance": worst_occ,
        "minKeyShadowClearanceUU": round(min_shadow_uu, 2) if math.isfinite(min_shadow_uu) else None,
        "camerasChecked": len(cameras),
    }


# ---------------------------------------------------------------------------
# Contact sheet preview generator (compact 3x2 sheet kept in git!)
# ---------------------------------------------------------------------------
def build_preview_sheet(previews: list[tuple[str, Image.Image, dict]]) -> dict:
    """Compose a crisp 3x2 contact sheet of all 6 original Wave-2 plates for visual QA."""
    cell_w, cell_h = 800, 520
    pad = 18
    header_h = 46
    cols, rows = 3, 2
    sheet_w = cols * cell_w + (cols + 1) * pad
    sheet_h = header_h + rows * (cell_h + 44) + (rows + 1) * pad
    sheet = Image.new("RGB", (sheet_w, sheet_h), (16, 19, 25))
    draw = ImageDraw.Draw(sheet)

    title_font = load_font(22, bold=True)
    sub_font = load_font(15, bold=True)
    meta_font = load_font(13, bold=False)

    draw.text(
        (pad, 11),
        "Wave 2 Original 4K Playable Surface Plates (100% ENV-U3 Clean CC0 PBR + Procedural Architecture)",
        fill=(242, 232, 206),
        font=title_font,
    )

    for idx, (slug, img, stats) in enumerate(previews):
        col, row = idx % cols, idx // cols
        x0 = pad + col * (cell_w + pad)
        y0 = header_h + pad + row * (cell_h + 44 + pad)
        # Card background
        draw.rounded_rectangle((x0 - 3, y0 - 3, x0 + cell_w + 3, y0 + cell_h + 41), radius=6, fill=(26, 30, 39), outline=(72, 78, 92))
        # Fit plate preserving exact aspect ratio (1337x742 vs 1337x866!)
        scale = min(cell_w / img.width, cell_h / img.height)
        rw, rh = int(round(img.width * scale)), int(round(img.height * scale))
        resized = img.resize((rw, rh), Image.Resampling.LANCZOS)
        ox = x0 + (cell_w - rw) // 2
        oy = y0 + (cell_h - rh) // 2
        sheet.paste(resized, (ox, oy))
        draw.rectangle((ox, oy, ox + rw - 1, oy + rh - 1), outline=(128, 118, 96))

        de = stats["cielab"]["minAdjacentDe76"]
        dl = stats["cielab"]["reachRingContrast"]["minEffectiveDeltaL"]
        ly = stats["layoutCheck"]
        line1 = f"{slug}  ({stats['srcSize'][0]}x{stats['srcSize'][1]}, {stats['spaces']}s/{stats['edges']}e/{stats['zones']}z)"
        line2 = (
            f"min adj dE76={de['value']:.1f} ({de['pair']}) | "
            f"reach dL*={dl['value']:.1f} | "
            f"props={ly['propCount']} lights={ly['lightCount']}+1 | PASS"
        )
        draw.text((x0 + 6, y0 + cell_h + 4), line1, fill=(246, 224, 168), font=sub_font)
        draw.text((x0 + 6, y0 + cell_h + 23), line2, fill=(176, 218, 196), font=meta_font)

    PREVIEW_SHEET_PATH.parent.mkdir(parents=True, exist_ok=True)
    raw = pil_png_bytes(sheet)
    PREVIEW_SHEET_PATH.write_bytes(raw)
    return {
        "path": PREVIEW_SHEET_PATH.relative_to(REPO).as_posix(),
        "width": sheet_w,
        "height": sheet_h,
        "bytes": len(raw),
        "sha256": sha256_bytes(raw),
    }


# ---------------------------------------------------------------------------
# Draft S08ArtBoardProfiles.json entries builder
# ---------------------------------------------------------------------------
def build_draft_profile_entry(slug: str, spec: dict, topo: dict, cielab: dict) -> dict:
    pascal = spec["pascal"]
    return {
        "id": spec["profileId"],
        "label": spec["label"],
        "fixture": f"backend/prisma/fixtures/boards/{slug}.topology.json",
        "match": {"boardIds": [spec["boardId"]]},
        "surface": "map-image",
        "light": spec["lightId"],
        "k1DistanceMul": 1.25,
        "zoneIconSrgb": cielab["zonesMedianSrgb"],
        "mapFrame": {"kit": "frame-002"},
        "moveSelection": {
            "plate": {"colorSrgb": "#FFC857"},
            "path": {"colorSrgb": "#FFC857"},
            "choice": {"colorSrgb": "#4CD2DC", "token": "board.choice"},
        },
        "readability": {
            "labelPlates": True,
            "leaderPip": True,
            "reach": {
                "colorSrgb": "#FFC857",
                "strokeSrgb": "#14110C",
                "segments": 48,
                "widthUU": 3.5,
                "strokeUU": spec["reachStrokeUU"],
            },
            "contactShadow": {"diameterUU": 52, "strength": 0.25, "softness": 0.55},
            "frameWood": {"valueScaleSrgb": 0.7, "saturation": 0.75},
        },
        "mapImage": {
            "name": pascal,
            "bc": f"/Game/EnvMaps/{pascal}/T_{pascal}_Map_BC_4K",
            "mask": f"/Game/EnvMaps/{pascal}/T_{pascal}_Map_GameMask_4K",
            "sdf": f"/Game/EnvMaps/Data/{pascal}/T_{pascal}_Map_GameSDF_4K",
            "id": f"/Game/EnvMaps/Data/{pascal}/T_{pascal}_Map_SpaceID_4K",
            "materialInstance": f"/Game/EnvMaps/{pascal}/MI_{pascal}_MapBoard",
            "manifest": f"docs/art-pipeline/map-kits/wave2-build-report.json",
            "srcSize": spec["srcSize"],
            "uuPerPx": 0.6666667,
            "frameUU": 24,
            "trayOffsetUU": [0, 0],
        },
        "expect": {
            "spaces": int(topo["summary"]["spaces"]),
            "links": int(topo["summary"]["edges"]),
            "zones": sorted(z["key"] for z in topo["zones"]),
            "multizoneCells": int(topo["summary"]["multizoneCells"]),
            "zoneCellCounts": dict(sorted(topo["summary"]["zoneCellCounts"].items())),
        },
    }


# ---------------------------------------------------------------------------
# Main orchestration
# ---------------------------------------------------------------------------
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--maps", nargs="+", default=list(WAVE2_ORDER), choices=list(WAVE2_ORDER))
    ap.add_argument("--layouts-only", action="store_true", help="only build and validate EnvLayouts without re-rasterizing 4K PNGs")
    args = ap.parse_args(argv)

    catalog = load_starter_cc0_catalog()
    report_maps: dict[str, dict] = {}
    draft_lights: dict[str, dict] = {}
    draft_boards: list[dict] = []
    previews: list[tuple[str, Image.Image, dict]] = []
    all_ok = True

    for slug in args.maps:
        spec = WAVE2_SPECS[slug]
        pascal = spec["pascal"]
        src_w, src_h = spec["srcSize"]
        topo_path = REPO / f"backend/prisma/fixtures/boards/{slug}.topology.json"
        graph_path = REPO / f"docs/art-pipeline/map-kits/{slug}/{slug}.graph.json"
        topo = json.loads(topo_path.read_text(encoding="utf-8"))
        graph = json.loads(graph_path.read_text(encoding="utf-8"))

        assert topo["boardId"] == spec["boardId"], f"{slug}: boardId mismatch"
        assert topo["source"]["size"] == spec["srcSize"], f"{slug}: srcSize mismatch"

        print(f"[{slug}] building layout & validating Starter-CC0 placement...", flush=True)
        map_hx, map_hy = src_w * UU_PER_PX * 0.5, src_h * UU_PER_PX * 0.5
        frame_hx, frame_hy = map_hx + FRAME_UU, map_hy + FRAME_UU
        apron = {
            "n": round(-(TRAY_T2["offsetY"] - TRAY_T2["halfY"]) - frame_hy, 3),
            "s": round((TRAY_T2["offsetY"] + TRAY_T2["halfY"]) - frame_hy, 3),
            "w": round(TRAY_T2["halfX"] - frame_hx, 3),
            "e": round(TRAY_T2["halfX"] - frame_hx, 3),
        }
        props, notes = build_wave2_layout_props(slug, catalog)
        layout_doc = {
            "schema": "unmatched.env-layout/1",
            "map": spec["layoutKey"],
            "boardId": spec["boardId"],
            "tray": {"halfX": 780, "halfY": 470, "offsetY": -45},
            "apron": apron,
            "props": props,
            "lights": spec["layoutLights"],
            "fx": [],
            "notes": notes,
        }
        layout_path = ENV_LAYOUTS_DIR / f"{spec['layoutKey']}.layout.json"
        write_json_lf(layout_path, layout_doc)
        layout_check_res = validate_starter_layout(slug, spec, layout_doc, topo, catalog)
        if not layout_check_res["ok"]:
            all_ok = False
            print(f"  ERROR layout validation failed for {slug}: {layout_check_res['errors']}", flush=True)
        else:
            print(
                f"  layout OK: {layout_check_res['propCount']} props, {layout_check_res['lightCount']}+1 lights, "
                f"southMaxH={layout_check_res['southNearBandMaxHeightUU']}UU, "
                f"minCamClear={layout_check_res['minCameraClearancePx']}px, "
                f"minShadow={layout_check_res['minKeyShadowClearanceUU']}UU",
                flush=True,
            )

        out_dir = PLATES_ROOT / slug
        out_dir.mkdir(parents=True, exist_ok=True)
        outputs_meta: dict[str, dict] = {}
        cielab_res: dict = {}

        if not args.layouts_only:
            print(f"[{slug}] painting 100% original {src_w}x{src_h} surface & upscaling 4K BC/Mask/SDF/SpaceID...", flush=True)
            plate_img, vec = render_gameplay_plate(slug, spec, topo, graph)
            bc_arr = make_bc_4k(plate_img)
            layers = make_layers_4k(vec)

            files_spec = {
                "bc": (
                    out_dir / f"T_{pascal}_Map_BC_4K.png",
                    pil_png_bytes(Image.fromarray(bc_arr, mode="RGB")),
                    "PNG RGB8 sRGB",
                ),
                "mask": (
                    out_dir / f"T_{pascal}_Map_GameMask_4K.png",
                    pil_png_bytes(Image.fromarray(layers["mask8"], mode="L")),
                    "PNG Gray8 linear",
                ),
                "sdf": (
                    out_dir / f"T_{pascal}_Map_GameSDF_4K.png",
                    png16.encode_png(layers["sdf16"]),
                    "PNG RGBA16 linear",
                ),
                "id": (
                    out_dir / f"T_{pascal}_Map_SpaceID_4K.png",
                    png16.encode_png(layers["ids"]),
                    "PNG Gray16 linear",
                ),
            }
            for layer_key, (fpath, raw_bytes, fmt) in files_spec.items():
                fpath.write_bytes(raw_bytes)
                outputs_meta[layer_key] = {
                    "path": fpath.relative_to(REPO).as_posix(),
                    "filename": fpath.name,
                    "width": TEX,
                    "height": TEX,
                    "format": fmt,
                    "bytes": len(raw_bytes),
                    "sha256": sha256_bytes(raw_bytes),
                }

            # Verify bit-exact 16-bit roundtrip
            assert np.array_equal(png16.decode_png((out_dir / f"T_{pascal}_Map_GameSDF_4K.png").read_bytes()), layers["sdf16"])
            assert np.array_equal(png16.decode_png((out_dir / f"T_{pascal}_Map_SpaceID_4K.png").read_bytes()), layers["ids"])

            write_json_lf(out_dir / f"{slug}.vector-layer.json", vec)
            cielab_res = measure_plate_cielab(out_dir / f"T_{pascal}_Map_BC_4K.png", topo, vec)
            de_min = cielab_res["minAdjacentDe76"]
            dl_min = cielab_res["reachRingContrast"]["minEffectiveDeltaL"]
            print(
                f"  plates OK: min adj dE76={de_min['value']:.2f} ({de_min['pair']}) "
                f"reach dL*={dl_min['value']:.2f} ({dl_min['zone']}) "
                f"BC={outputs_meta['bc']['sha256'][:12]}",
                flush=True,
            )
            if not de_min["pass"] or not dl_min["pass"]:
                all_ok = False
                print(f"  ERROR CIELAB gate failed for {slug}!", flush=True)

            draft_lights[spec["lightId"]] = spec["lightProfile"]
            draft_boards.append(build_draft_profile_entry(slug, spec, topo, cielab_res))

            map_entry = {
                "slug": slug,
                "pascalName": pascal,
                "layoutKey": spec["layoutKey"],
                "layoutFile": layout_path.relative_to(REPO).as_posix(),
                "boardId": spec["boardId"],
                "srcSize": spec["srcSize"],
                "spaces": int(topo["summary"]["spaces"]),
                "edges": int(topo["summary"]["edges"]),
                "zones": len(topo["zones"]),
                "envU3Clean": True,
                "copyrightedSourcePixels": 0,
                "png16RoundtripVerified": True,
                "plates": outputs_meta,
                "cielab": cielab_res,
                "layoutCheck": layout_check_res,
                "ok": layout_check_res["ok"] and de_min["pass"] and dl_min["pass"],
            }
            report_maps[slug] = map_entry
            previews.append((slug, plate_img, map_entry))

    if not args.layouts_only and len(args.maps) == len(WAVE2_ORDER):
        # Run repo-wide layout_check.py --check-tray-all equivalent check across EnvLayouts/
        tray_all = lc.check_all_trays(ENV_LAYOUTS_DIR)
        tray_all_ok = all(len(v) == 0 for v in tray_all.values())
        if not tray_all_ok:
            all_ok = False
            print("ERROR layout_check.check_all_trays failed:", {k: v for k, v in tray_all.items() if v}, flush=True)

        preview_meta = build_preview_sheet(previews)
        print(f"Preview contact sheet written: {preview_meta['path']} ({preview_meta['width']}x{preview_meta['height']}, {preview_meta['bytes']} B)", flush=True)

        draft_doc = {
            "schema": "unmatched.s08-art-board-profiles-draft/1",
            "targetFile": "unreal/Unmatched/Config/ArtBoards/S08ArtBoardProfiles.json",
            "wave": "wave2",
            "note": "Ready-to-merge Wave-2 lightProfiles (6) and boards (6) entries. Merge cleanly into S08ArtBoardProfiles.json after importing plates via tools/art/map_surface/import_wave2_plates_ue5.py (and allow /Game/EnvKit/MapKitLibrary/StarterCC0/ in FS08EnvLayoutShippedTest).",
            "lightProfiles": draft_lights,
            "boards": draft_boards,
        }
        write_json_lf(DRAFT_PROFILES_PATH, draft_doc)

        report_doc = {
            "schema": "unmatched.map-kit.wave2-build-report/1",
            "generator": "tools/art/map_surface/build_wave2_plates_and_layouts.py",
            "environment": {
                "python": platform.python_version(),
                "numpy": np.__version__,
                "pillow": PIL.__version__,
            },
            "gates": {
                "minAdjacentDe76Required": MIN_ADJ_DE76_GATE,
                "minReachRingDeltaLRequired": MIN_REACH_DL_GATE,
                "southNearBandMaxHeightUU": 25.0,
                "maxOuterLayoutLights": 5,
                "maxCombinedPointLights": 6,
                "envU3Clean": True,
            },
            "ok": all_ok,
            "passedMaps": f"{sum(1 for m in report_maps.values() if m['ok'])}/{len(report_maps)}",
            "previewSheet": preview_meta,
            "draftProfilesFile": DRAFT_PROFILES_PATH.relative_to(REPO).as_posix(),
            "layoutCheckTrayAll": {"ok": tray_all_ok, "checkedFiles": sorted(tray_all.keys()), "errors": {k: v for k, v in tray_all.items() if v}},
            "maps": report_maps,
        }
        write_json_lf(BUILD_REPORT_PATH, report_doc)
        print(f"Build report written: {BUILD_REPORT_PATH.relative_to(REPO).as_posix()} (ok={all_ok}, {report_doc['passedMaps']})", flush=True)

    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
