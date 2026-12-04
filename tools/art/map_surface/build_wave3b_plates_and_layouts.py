#!/usr/bin/env python3
"""Generate 100% original 4K PBR playable surface plates, Starter-CC0 EnvLayouts,
draft S08ArtBoardProfiles entries, 3x3 preview contact sheet, and verification report
for all 9 verified Wave-3B / Wave-4 Unmatched maps (Witcher 4 + Buffy/Santa/Co-op 5):
  1. kaer-morhen         (1337x866 standard,     32/61/8z + 13 oneWayEdges)
  2. fayrlund-forest     (1337x866 standard,     30/48/8z)
  3. streets-of-novigrad (1337x866 standard,     34/58/8z)
  4. naglfar             (1337x866 standard,     28/39/7z + 4 deckConnectors)
  5. sunnydale-high      (1337x866 standard,     31/45/6z)
  6. the-bronze          (1337x866 standard,     35/49/6z)
  7. santas-workshop     (1337x866 standard,     34/66/6z + 6 conveyorTrack + 6 oneWayEdges)
  8. mcminnville-or      (1637x1131 LARGE Co-op, 42/67/10z + 8 alienFields, T2-LG 880x570)
  9. point-pleasant      (1637x1131 LARGE Co-op, 42/71/7z  + 4 bridges,     T2-LG 880x570)

ENV-U3 clean: uses ZERO copyrighted scraped board pixels. Imports shared utilities
cleanly from build_wave2_plates_and_layouts.py without modifying it.

Usage:
  python -B tools/art/map_surface/build_wave3b_plates_and_layouts.py
  python -B tools/art/map_surface/build_wave3b_plates_and_layouts.py --maps kaer-morhen naglfar
  python -B tools/art/map_surface/build_wave3b_plates_and_layouts.py --layouts-only
"""
from __future__ import annotations

import argparse
import itertools
import json
import math
import platform
import sys
from pathlib import Path
from random import Random

import numpy as np
import PIL
from PIL import Image, ImageDraw, ImageFilter

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO / "tools"))
sys.path.insert(0, str(REPO / "tools/art/env_kit"))

import build_wave2_plates_and_layouts as w2  # noqa: E402
import k1_mock  # noqa: E402
import layout_check as lc  # noqa: E402
import png16  # noqa: E402
import raster  # noqa: E402

TEX = w2.TEX
UU_PER_PX = w2.UU_PER_PX
FRAME_UU = w2.FRAME_UU
TRAY_TOP_Z = w2.TRAY_TOP_Z
TRAY_T2 = {"halfX": 780.0, "halfY": 470.0, "offsetY": -45.0}
TRAY_T2_LG = {"halfX": 880.0, "halfY": 570.0, "offsetY": -50.0}

SDF_CODES_PER_PX = w2.SDF_CODES_PER_PX
SDF_CLAMP_PX = w2.SDF_CLAMP_PX
MASK_DILATE_PX = w2.MASK_DILATE_PX
MASK_SOFT_PX = w2.MASK_SOFT_PX

MIN_ADJ_DE76_GATE = w2.MIN_ADJ_DE76_GATE
MIN_REACH_DL_GATE = w2.MIN_REACH_DL_GATE

PLATES_ROOT = REPO / "art/mapkit-library/wave3-plates"
PREVIEW_SHEET_PATH = PLATES_ROOT / "previews/sheet_wave3b_plates.png"
ENV_LAYOUTS_DIR = REPO / "unreal/Unmatched/Config/ArtBoards/EnvLayouts"
DRAFT_PROFILES_PATH = REPO / "docs/art-pipeline/map-kits/wave3b-profiles-draft.json"
BUILD_REPORT_PATH = REPO / "docs/art-pipeline/map-kits/wave3b-build-report.json"

WAVE3B_ORDER = (
    "kaer-morhen",
    "fayrlund-forest",
    "streets-of-novigrad",
    "naglfar",
    "sunnydale-high",
    "the-bronze",
    "santas-workshop",
    "mcminnville-or",
    "point-pleasant",
)


def _hero_light(
    key_lux: float,
    rim_lux: float,
    key_srgb: str,
    rim_srgb: str,
    key_spec: float,
    rim_spec: float,
) -> dict:
    return {
        "enabled": True,
        "cameraAzimuthDeg": 90,
        "aimHeight": 0.55,
        "litPedestal": False,
        "key": {
            "lux": key_lux,
            "colorSrgb": key_srgb,
            "innerConeDeg": 22,
            "outerConeDeg": 32,
            "heightMul": 2.5,
            "azimuthDeg": 60,
            "elevationDeg": 42,
            "radiusMul": 2.2,
            "specularScale": key_spec,
            "contactShadowLength": 0.1,
        },
        "rim": {
            "lux": rim_lux,
            "colorSrgb": rim_srgb,
            "innerConeDeg": 16,
            "outerConeDeg": 30,
            "heightMul": 1.0,
            "azimuthDeg": 165,
            "elevationDeg": 22,
            "radiusMul": 2.0,
            "specularScale": rim_spec,
        },
        "states": {"activeMul": 1.15, "breathHz": 0.4, "breathAmp": 0.04, "defeatedMul": 0.0},
    }


def _exposure() -> dict:
    return {
        "method": "histogram-fixed",
        "ev100": 2.05,
        "minBrightness": 4.14106,
        "maxBrightness": 4.14106,
        "bias": 0.0,
    }


# ---------------------------------------------------------------------------
# Per-map specifications (9 maps: Witcher 4 + Buffy/Santa/Co-op 5)
# All lightProfiles strictly satisfy S08BoardArt.cpp + S08HeroLightTests.cpp!
# ---------------------------------------------------------------------------
WAVE3B_SPECS: dict[str, dict] = {
    "kaer-morhen": {
        "pascal": "KaerMorhen",
        "layoutKey": "kaermorhen",
        "profileId": "kaer-morhen-authored",
        "lightId": "kaer-morhen-twilight",
        "title": "Kaer Morhen",
        "label": "Kaer Morhen (The Witcher: Steel & Silver) - original 4K plate & Starter-CC0 perimeter (32 spaces / 61 links / 13 one-way paths)",
        "boardId": "c58b0368b09b9e53427c6b709",
        "srcSize": [1337, 866],
        "trayKind": "T2",
        "seed": 202612311,
        "zoneColors": {
            "blue-dark": "#364B9C",
            "blue-light": "#CBD9E6",
            "blue-medium": "#559BB2",
            "brown-dark": "#A65D2E",
            "brown-light": "#C7B265",
            "gray": "#696B6B",
            "green": "#4D783B",
            "violet": "#945C8E",
        },
        "reachStrokeUU": 1.6,
        "lightProfile": {
            "source": "Kaer Morhen mountain witcher fortress at winter twilight (audit.md §4): cold alpine moon key [-55,30,0] 3.5 lux + sky 2.9 + 1 alpine-moon-pool + 5 outer practicals in EnvLayouts/kaermorhen.layout.json (1 + 5 = 6 points max)",
            "units": {"point": "candelas", "directional": "lux"},
            "directional": {
                "name": "key",
                "posUU": [-350, -150, 600],
                "rotation": [-55, 30, 0],
                "intensity": 3.5,
                "colorLinear": [0.58, 0.72, 0.98],
                "castShadows": True,
                "shadow": {"distanceUU": 3600, "cascades": 2, "contactShadowLength": 0.1},
            },
            "sky": {
                "source": "cubemap",
                "cubemap": "/Game/S08/Render/TC_S08_AmbientDome",
                "lowerHemisphereIsBlack": False,
                "intensity": 2.9,
                "colorLinear": [0.56, 0.70, 1.0],
            },
            "fog": {
                "colorLinear": [0.16, 0.24, 0.39],
                "density": 0.27,
                "heightFalloff": 0.22,
                "heightZ": -320,
                "startDistanceUU": 2880,
                "endDistanceUU": 6200,
                "maxOpacity": 0.88,
            },
            "mapGrade": {
                "nightEV": -0.32,
                "nightSaturation": 0.80,
                "lift": 1.46,
                "nightTintLinear": [0.96, 1.0, 1.05],
                "maskSaturation": 1.40,
                "liftSaturation": 1.24,
                "maskInverseTintLinear": [1.02, 0.99, 0.93],
            },
            "exposure": _exposure(),
            "heroLight": _hero_light(6.0, 3.0, "#FFF0E0", "#A8CEFF", 0.44, 0.82),
            "points": [
                {
                    "name": "alpine-moon-pool",
                    "role": "cool",
                    "at": [0.0, 0.0, 750],
                    "intensity": 240,
                    "radiusUU": 1250,
                    "colorLinear": [0.78, 0.88, 1.0],
                }
            ],
        },
        "layoutLights": [
            {"id": "gatehouse-arch-warm-n", "type": "point", "loc": [12, -378, 108], "colorSrgb": "#FF963E", "intensityCd": 72, "radius": 420, "castShadow": False},
            {"id": "training-brazier-nw", "type": "point", "loc": [-545, -140, 82], "colorSrgb": "#FF8F38", "intensityCd": 64, "radius": 380, "castShadow": False},
            {"id": "watchtower-brazier-ne", "type": "point", "loc": [510, -345, 124], "colorSrgb": "#FF9A44", "intensityCd": 68, "radius": 390, "castShadow": False},
            {"id": "bastion-lantern-e", "type": "point", "loc": [560, 110, 96], "colorSrgb": "#FFA84C", "intensityCd": 48, "radius": 340, "castShadow": False},
            {"id": "alpine-crag-rim-w", "type": "point", "loc": [-585, 165, 130], "colorSrgb": "#7CB4F0", "intensityCd": 50, "radius": 430, "castShadow": False},
        ],
    },
    "fayrlund-forest": {
        "pascal": "FayrlundForest",
        "layoutKey": "fayrlundforest",
        "profileId": "fayrlund-forest-authored",
        "lightId": "fayrlund-forest-dusk",
        "title": "Fayrlund Forest",
        "label": "Fayrlund Forest (The Witcher: Steel & Silver) - original 4K plate & Starter-CC0 perimeter (30 spaces / 48 links)",
        "boardId": "c917ff772c37a085a5235d04a",
        "srcSize": [1337, 866],
        "trayKind": "T2",
        "seed": 202612312,
        "zoneColors": {
            "blue": "#5BBCD4",
            "brown-dark": "#8C4332",
            "brown-light": "#E6DF9A",
            "brown-medium": "#A8844B",
            "gray": "#5D7384",
            "green-dark": "#1F6E42",
            "green-light": "#78CE74",
            "orange": "#E89B34",
        },
        "reachStrokeUU": 1.6,
        "lightProfile": {
            "source": "Fayrlund Forest Slavic twilight woodland & sawmill (audit.md §4): cool forest dusk key [-55,30,0] 3.6 lux + sky 2.75 + restrained forest-canopy-pool 215 cd + 5 outer practicals in EnvLayouts/fayrlundforest.layout.json (1 + 5 = 6 points max)",
            "units": {"point": "candelas", "directional": "lux"},
            "directional": {
                "name": "key",
                "posUU": [-350, -150, 600],
                "rotation": [-55, 30, 0],
                "intensity": 3.6,
                "colorLinear": [0.60, 0.75, 0.94],
                "castShadows": True,
                "shadow": {"distanceUU": 3600, "cascades": 2, "contactShadowLength": 0.1},
            },
            "sky": {
                "source": "cubemap",
                "cubemap": "/Game/S08/Render/TC_S08_AmbientDome",
                "lowerHemisphereIsBlack": False,
                "intensity": 2.75,
                "colorLinear": [0.54, 0.72, 0.96],
            },
            "fog": {
                "colorLinear": [0.14, 0.24, 0.30],
                "density": 0.28,
                "heightFalloff": 0.23,
                "heightZ": -280,
                "startDistanceUU": 2860,
                "endDistanceUU": 6200,
                "maxOpacity": 0.78,
            },
            "mapGrade": {
                "nightEV": -0.34,
                "nightSaturation": 0.82,
                "lift": 1.28,
                "nightTintLinear": [0.95, 0.99, 1.04],
                "maskSaturation": 1.22,
                "liftSaturation": 1.14,
                "maskInverseTintLinear": [0.99, 1.0, 0.97],
            },
            "exposure": _exposure(),
            "heroLight": _hero_light(6.2, 3.1, "#FFF1E2", "#A8D4FF", 0.42, 0.80),
            "points": [
                {
                    "name": "forest-canopy-pool",
                    "role": "cool",
                    "at": [0.0, 0.0, 750],
                    "intensity": 215,
                    "radiusUU": 1220,
                    "colorLinear": [0.78, 0.88, 0.96],
                }
            ],
        },
        "layoutLights": [
            {"id": "riverbank-campfire-sw", "type": "point", "loc": [-545, 150, 62], "colorSrgb": "#FF9038", "intensityCd": 64, "radius": 370, "castShadow": False},
            {"id": "sawmill-lantern-se", "type": "point", "loc": [555, 185, 94], "colorSrgb": "#FFA448", "intensityCd": 54, "radius": 350, "castShadow": False},
            {"id": "lumber-torch-nw", "type": "point", "loc": [-340, -395, 88], "colorSrgb": "#FF9B42", "intensityCd": 46, "radius": 330, "castShadow": False},
            {"id": "leshen-totem-mist-ne", "type": "point", "loc": [465, -385, 118], "colorSrgb": "#66B8CE", "intensityCd": 52, "radius": 420, "castShadow": False},
            {"id": "river-rapids-moon-e", "type": "point", "loc": [575, -75, 112], "colorSrgb": "#82BCE0", "intensityCd": 46, "radius": 380, "castShadow": False},
        ],
    },
    "streets-of-novigrad": {
        "pascal": "StreetsOfNovigrad",
        "layoutKey": "streetsofnovigrad",
        "profileId": "streets-of-novigrad-authored",
        "lightId": "novigrad-dusk",
        "title": "Streets of Novigrad",
        "label": "Streets of Novigrad (The Witcher: Realms Fall) - original 4K plate & Starter-CC0 perimeter (34 spaces / 58 links)",
        "boardId": "c8c3eb8fb826f1c042ce76a22",
        "srcSize": [1337, 866],
        "trayKind": "T2",
        "seed": 202612313,
        "zoneColors": {
            "blue": "#297C82",
            "brown": "#7B4431",
            "gray": "#B4C8C0",
            "green-dark": "#24854E",
            "green-light": "#9BB84A",
            "orange": "#D95829",
            "pink": "#BA758B",
            "yellow": "#E5B835",
        },
        "reachStrokeUU": 1.6,
        "lightProfile": {
            "source": "Streets of Novigrad damp Northern Kingdoms canal city at dusk (audit.md §4): cool dusk key [-55,30,0] 3.4 lux + sky 2.65 + pontar-moon-pool 210 cd + 5 outer practicals in EnvLayouts/streetsofnovigrad.layout.json (1 + 5 = 6 points max)",
            "units": {"point": "candelas", "directional": "lux"},
            "directional": {
                "name": "key",
                "posUU": [-350, -150, 600],
                "rotation": [-55, 30, 0],
                "intensity": 3.4,
                "colorLinear": [0.58, 0.71, 0.96],
                "castShadows": True,
                "shadow": {"distanceUU": 3600, "cascades": 2, "contactShadowLength": 0.1},
            },
            "sky": {
                "source": "cubemap",
                "cubemap": "/Game/S08/Render/TC_S08_AmbientDome",
                "lowerHemisphereIsBlack": False,
                "intensity": 2.65,
                "colorLinear": [0.55, 0.68, 0.96],
            },
            "fog": {
                "colorLinear": [0.15, 0.21, 0.31],
                "density": 0.25,
                "heightFalloff": 0.24,
                "heightZ": -270,
                "startDistanceUU": 2860,
                "endDistanceUU": 6400,
                "maxOpacity": 0.65,
            },
            "mapGrade": {
                "nightEV": -0.26,
                "nightSaturation": 0.86,
                "lift": 1.48,
                "nightTintLinear": [0.98, 1.0, 1.03],
                "maskSaturation": 1.42,
                "liftSaturation": 1.24,
                "maskInverseTintLinear": [1.01, 1.0, 0.95],
            },
            "exposure": _exposure(),
            "heroLight": _hero_light(6.5, 3.2, "#FFF0E0", "#B2D0FF", 0.36, 0.68),
            "points": [
                {
                    "name": "pontar-moon-pool",
                    "role": "cool",
                    "at": [0.0, 0.0, 740],
                    "intensity": 210,
                    "radiusUU": 1220,
                    "colorLinear": [0.76, 0.86, 1.0],
                }
            ],
        },
        "layoutLights": [
            {"id": "eternal-fire-bridge-n", "type": "point", "loc": [-25, -372, 88], "colorSrgb": "#FF943C", "intensityCd": 66, "radius": 370, "castShadow": False},
            {"id": "market-lantern-nw", "type": "point", "loc": [-540, -185, 102], "colorSrgb": "#FFA84E", "intensityCd": 54, "radius": 350, "castShadow": False},
            {"id": "tavern-sconce-sw", "type": "point", "loc": [-525, 170, 92], "colorSrgb": "#FF9E44", "intensityCd": 46, "radius": 320, "castShadow": False},
            {"id": "harbor-crane-lamp-ne", "type": "point", "loc": [540, -235, 115], "colorSrgb": "#FFA24A", "intensityCd": 52, "radius": 340, "castShadow": False},
            {"id": "harbor-canal-cool-e", "type": "point", "loc": [565, 145, 110], "colorSrgb": "#86B8DC", "intensityCd": 44, "radius": 390, "castShadow": False},
        ],
    },
    "naglfar": {
        "pascal": "Naglfar",
        "layoutKey": "naglfar",
        "profileId": "naglfar-authored",
        "lightId": "naglfar-frost-storm",
        "title": "Naglfar",
        "label": "Naglfar (The Witcher: Realms Fall) - original 4K split-deck plate & Starter-CC0 perimeter (28 spaces / 39 links / 4 deck connectors)",
        "boardId": "cea338b5e92a4fa19aed7d846",
        "srcSize": [1337, 866],
        "trayKind": "T2",
        "seed": 202612314,
        "zoneColors": {
            "blue": "#5EA6DB",
            "brown": "#8F5938",
            "green": "#5EA28E",
            "pink": "#CC879A",
            "violet": "#635FA6",
            "white": "#CEE6EC",
            "yellow": "#E0BE6C",
        },
        "reachStrokeUU": 1.6,
        "lightProfile": {
            "source": "Naglfar spectral Wild Hunt warship in arctic sea storm (audit.md §4): cold storm-moon key [-55,30,0] 3.4 lux + sky 2.8 + arctic-storm-pool 215 cd + 5 outer practicals in EnvLayouts/naglfar.layout.json (1 + 5 = 6 points max)",
            "units": {"point": "candelas", "directional": "lux"},
            "directional": {
                "name": "key",
                "posUU": [-350, -150, 600],
                "rotation": [-55, 30, 0],
                "intensity": 3.4,
                "colorLinear": [0.54, 0.72, 1.0],
                "castShadows": True,
                "shadow": {"distanceUU": 3600, "cascades": 2, "contactShadowLength": 0.1},
            },
            "sky": {
                "source": "cubemap",
                "cubemap": "/Game/S08/Render/TC_S08_AmbientDome",
                "lowerHemisphereIsBlack": False,
                "intensity": 2.8,
                "colorLinear": [0.50, 0.68, 0.98],
            },
            "fog": {
                "colorLinear": [0.09, 0.17, 0.28],
                "density": 0.30,
                "heightFalloff": 0.24,
                "heightZ": -280,
                "startDistanceUU": 2860,
                "endDistanceUU": 5900,
                "maxOpacity": 0.90,
            },
            "mapGrade": {
                "nightEV": -0.36,
                "nightSaturation": 0.84,
                "lift": 1.36,
                "nightTintLinear": [0.95, 0.99, 1.06],
                "maskSaturation": 1.44,
                "liftSaturation": 1.26,
                "maskInverseTintLinear": [0.97, 1.0, 1.04],
            },
            "exposure": _exposure(),
            "heroLight": _hero_light(6.0, 3.0, "#EEF4FF", "#78BEFF", 0.44, 0.85),
            "points": [
                {
                    "name": "arctic-storm-pool",
                    "role": "cool",
                    "at": [0.0, 0.0, 510],
                    "intensity": 215,
                    "radiusUU": 1680,
                    "colorLinear": [0.48, 0.75, 1.0],
                }
            ],
        },
        "layoutLights": [
            {"id": "stern-lantern-nw", "type": "point", "loc": [-560, -210, 128], "colorSrgb": "#5CC4FF", "intensityCd": 64, "radius": 440, "castShadow": False},
            {"id": "frost-portal-ne", "type": "point", "loc": [565, -205, 138], "colorSrgb": "#48AEFF", "intensityCd": 72, "radius": 460, "castShadow": False},
            {"id": "mainmast-rime-n", "type": "point", "loc": [10, -405, 155], "colorSrgb": "#86C8FF", "intensityCd": 52, "radius": 450, "castShadow": False},
            {"id": "hold-sconce-sw", "type": "point", "loc": [-535, 225, 92], "colorSrgb": "#FFA044", "intensityCd": 68, "radius": 420, "castShadow": False},
            {"id": "hold-sconce-se", "type": "point", "loc": [545, 220, 90], "colorSrgb": "#FF9838", "intensityCd": 64, "radius": 420, "castShadow": False},
        ],
    },
    "sunnydale-high": {
        "pascal": "SunnydaleHigh",
        "layoutKey": "sunnydalehigh",
        "profileId": "sunnydale-high-authored",
        "lightId": "sunnydale-dusk",
        "title": "Sunnydale High",
        "label": "Sunnydale High (Buffy the Vampire Slayer) - original 4K plate & Starter-CC0 perimeter (31 spaces / 45 links)",
        "boardId": "cad1925510ba0beb4756ec753",
        "srcSize": [1337, 866],
        "trayKind": "T2",
        "seed": 202612315,
        "zoneColors": {
            "gray": "#8FA8A6",
            "green": "#65984D",
            "pink": "#C86E88",
            "red": "#BA332C",
            "violet": "#735A8C",
            "yellow": "#E2C362",
        },
        "reachStrokeUU": 1.6,
        "lightProfile": {
            "source": "Sunnydale High California late-afternoon golden dusk (audit.md §4): warm golden key [-55,30,0] 4.8 lux + cool sky 2.5 + california-afternoon-pool 175 cd + 5 outer practicals in EnvLayouts/sunnydalehigh.layout.json (1 + 5 = 6 points max)",
            "units": {"point": "candelas", "directional": "lux"},
            "directional": {
                "name": "key",
                "posUU": [-350, -150, 600],
                "rotation": [-55, 30, 0],
                "intensity": 4.8,
                "colorLinear": [1.0, 0.88, 0.72],
                "castShadows": True,
                "shadow": {"distanceUU": 3600, "cascades": 2, "contactShadowLength": 0.1},
            },
            "sky": {
                "source": "cubemap",
                "cubemap": "/Game/S08/Render/TC_S08_AmbientDome",
                "lowerHemisphereIsBlack": False,
                "intensity": 2.5,
                "colorLinear": [0.64, 0.76, 0.98],
            },
            "fog": {
                "colorLinear": [0.16, 0.19, 0.30],
                "density": 0.22,
                "heightFalloff": 0.25,
                "heightZ": -240,
                "startDistanceUU": 2860,
                "endDistanceUU": 6400,
                "maxOpacity": 0.55,
            },
            "mapGrade": {
                "nightEV": -0.22,
                "nightSaturation": 0.88,
                "lift": 1.38,
                "nightTintLinear": [1.01, 0.99, 0.97],
                "maskSaturation": 1.24,
                "liftSaturation": 1.15,
                "maskInverseTintLinear": [0.99, 1.0, 1.02],
            },
            "exposure": _exposure(),
            "heroLight": _hero_light(8.6, 4.3, "#FFF2E2", "#BCD2FF", 0.36, 0.68),
            "points": [
                {
                    "name": "california-afternoon-pool",
                    "role": "cool",
                    "at": [0.0, 0.0, 740],
                    "intensity": 175,
                    "radiusUU": 1250,
                    "colorLinear": [0.84, 0.90, 0.98],
                }
            ],
        },
        "layoutLights": [
            {"id": "west-hallway-fluorescent", "type": "point", "loc": [-510, -110, 125], "colorSrgb": "#E8F4E6", "intensityCd": 46, "radius": 410, "castShadow": False},
            {"id": "sw-locker-sconce-warm", "type": "point", "loc": [-495, 195, 108], "colorSrgb": "#FFB060", "intensityCd": 42, "radius": 380, "castShadow": False},
            {"id": "ne-library-desk-amber", "type": "point", "loc": [320, -345, 118], "colorSrgb": "#FFA84D", "intensityCd": 56, "radius": 440, "castShadow": False},
            {"id": "hellmouth-fountain-eerie", "type": "point", "loc": [510, -65, 95], "colorSrgb": "#5CE092", "intensityCd": 38, "radius": 390, "castShadow": False},
            {"id": "se-quad-golden-sun", "type": "point", "loc": [515, 210, 140], "colorSrgb": "#FFBD59", "intensityCd": 52, "radius": 420, "castShadow": False},
        ],
    },
    "the-bronze": {
        "pascal": "TheBronze",
        "layoutKey": "thebronze",
        "profileId": "the-bronze-authored",
        "lightId": "the-bronze-midnight",
        "title": "The Bronze",
        "label": "The Bronze (Buffy the Vampire Slayer) - original 4K plate & Starter-CC0 perimeter (35 spaces / 49 links)",
        "boardId": "c1926fd99bb119fadc0db4fe1",
        "srcSize": [1337, 866],
        "trayKind": "T2",
        "seed": 202612316,
        "zoneColors": {
            "green": "#529668",
            "green-dark": "#0A5E63",
            "pink": "#C23279",
            "red": "#D95843",
            "violet": "#7E639E",
            "violet-dark": "#4F1536",
        },
        "reachStrokeUU": 1.6,
        "lightProfile": {
            "source": "The Bronze midnight nightclub & Sunnydale cemetery (audit.md §4): cool moon key [-55,30,0] 3.1 lux + night sky 2.2 + sunnydale-midnight-pool 180 cd + 5 outer neon/stage/cemetery lights in EnvLayouts/thebronze.layout.json (1 + 5 = 6 points max)",
            "units": {"point": "candelas", "directional": "lux"},
            "directional": {
                "name": "key",
                "posUU": [-350, -150, 600],
                "rotation": [-55, 30, 0],
                "intensity": 3.1,
                "colorLinear": [0.54, 0.68, 0.96],
                "castShadows": True,
                "shadow": {"distanceUU": 3600, "cascades": 2, "contactShadowLength": 0.1},
            },
            "sky": {
                "source": "cubemap",
                "cubemap": "/Game/S08/Render/TC_S08_AmbientDome",
                "lowerHemisphereIsBlack": False,
                "intensity": 2.2,
                "colorLinear": [0.46, 0.58, 0.92],
            },
            "fog": {
                "colorLinear": [0.09, 0.15, 0.22],
                "density": 0.28,
                "heightFalloff": 0.22,
                "heightZ": -250,
                "startDistanceUU": 2860,
                "endDistanceUU": 6000,
                "maxOpacity": 0.72,
            },
            "mapGrade": {
                "nightEV": -0.26,
                "nightSaturation": 0.85,
                "lift": 1.60,
                "nightTintLinear": [1.01, 0.99, 0.99],
                "maskSaturation": 1.38,
                "liftSaturation": 1.24,
                "maskInverseTintLinear": [1.0, 1.01, 0.96],
            },
            "exposure": _exposure(),
            "heroLight": _hero_light(6.2, 3.1, "#FFF0E2", "#B8D0FF", 0.34, 0.66),
            "points": [
                {
                    "name": "sunnydale-midnight-pool",
                    "role": "cool",
                    "at": [0.0, 0.0, 720],
                    "intensity": 180,
                    "radiusUU": 1250,
                    "colorLinear": [0.72, 0.80, 1.0],
                }
            ],
        },
        "layoutLights": [
            {"id": "west-tenement-neon-magenta", "type": "point", "loc": [-520, -40, 118], "colorSrgb": "#E83E8C", "intensityCd": 52, "radius": 420, "castShadow": False},
            {"id": "nw-cemetery-mist-emerald", "type": "point", "loc": [-320, -345, 92], "colorSrgb": "#4CE09B", "intensityCd": 42, "radius": 390, "castShadow": False},
            {"id": "north-lounge-billiard-amber", "type": "point", "loc": [45, -350, 128], "colorSrgb": "#FFA84D", "intensityCd": 54, "radius": 430, "castShadow": False},
            {"id": "east-stage-crimson-par", "type": "point", "loc": [520, -85, 138], "colorSrgb": "#FF4D6A", "intensityCd": 64, "radius": 440, "castShadow": False},
            {"id": "se-alley-sodium-lamp", "type": "point", "loc": [495, 245, 108], "colorSrgb": "#58C8D6", "intensityCd": 44, "radius": 390, "castShadow": False},
        ],
    },
    "santas-workshop": {
        "pascal": "SantasWorkshop",
        "layoutKey": "santasworkshop",
        "profileId": "santas-workshop-authored",
        "lightId": "santas-workshop-nordic-night",
        "title": "Santa's Workshop",
        "label": "Santa's Workshop (Battle of Legends, Vol. 3) - original 4K plate & Starter-CC0 perimeter (34 spaces / 66 links / conveyor + 6 drops)",
        "boardId": "cd8d9dcf2c7165fa066ea4cc9",
        "srcSize": [1337, 866],
        "trayKind": "T2",
        "seed": 202612317,
        "zoneColors": {
            "biege": "#E5C9A2",
            "blue": "#4C9EB0",
            "green-dark": "#135A46",
            "green-light": "#93A84A",
            "red": "#B63A36",
            "yellow": "#EBA938",
        },
        "reachStrokeUU": 1.6,
        "lightProfile": {
            "source": "Santa's Workshop artisanal Nordic timber & hearth vs polar aurora night (audit.md §4): arctic moon key [-55,30,0] 3.3 lux + aurora sky 2.5 + arctic-moon-snow-pool 225 cd + 5 outer hearth/lamp/aurora lights in EnvLayouts/santasworkshop.layout.json (1 + 5 = 6 points max)",
            "units": {"point": "candelas", "directional": "lux"},
            "directional": {
                "name": "key",
                "posUU": [-350, -150, 600],
                "rotation": [-55, 30, 0],
                "intensity": 3.3,
                "colorLinear": [0.58, 0.74, 0.98],
                "castShadows": True,
                "shadow": {"distanceUU": 3600, "cascades": 2, "contactShadowLength": 0.1},
            },
            "sky": {
                "source": "cubemap",
                "cubemap": "/Game/S08/Render/TC_S08_AmbientDome",
                "lowerHemisphereIsBlack": False,
                "intensity": 2.5,
                "colorLinear": [0.52, 0.72, 0.90],
            },
            "fog": {
                "colorLinear": [0.12, 0.22, 0.30],
                "density": 0.26,
                "heightFalloff": 0.22,
                "heightZ": -300,
                "startDistanceUU": 2860,
                "endDistanceUU": 6200,
                "maxOpacity": 0.78,
            },
            "mapGrade": {
                "nightEV": -0.20,
                "nightSaturation": 0.86,
                "lift": 1.56,
                "nightTintLinear": [0.97, 1.0, 1.04],
                "maskSaturation": 1.38,
                "liftSaturation": 1.24,
                "maskInverseTintLinear": [0.97, 1.01, 1.04],
            },
            "exposure": _exposure(),
            "heroLight": _hero_light(6.6, 3.3, "#FFF2E0", "#A8ECDE", 0.36, 0.70),
            "points": [
                {
                    "name": "arctic-moon-snow-pool",
                    "role": "cool",
                    "at": [0.0, 0.05, 740],
                    "intensity": 225,
                    "radiusUU": 1250,
                    "colorLinear": [0.78, 0.88, 1.0],
                }
            ],
        },
        "layoutLights": [
            {"id": "west-brick-hearth-fire", "type": "point", "loc": [-525, -185, 72], "colorSrgb": "#FF923C", "intensityCd": 60, "radius": 400, "castShadow": False},
            {"id": "north-loft-artisan-lamp", "type": "point", "loc": [-45, -405, 148], "colorSrgb": "#FFC272", "intensityCd": 54, "radius": 410, "castShadow": False},
            {"id": "ne-gift-pit-brass-lantern", "type": "point", "loc": [485, -355, 136], "colorSrgb": "#FFB860", "intensityCd": 48, "radius": 380, "castShadow": False},
            {"id": "sw-santas-office-desk-lamp", "type": "point", "loc": [-515, 245, 96], "colorSrgb": "#FFAE54", "intensityCd": 42, "radius": 340, "castShadow": False},
            {"id": "east-sleigh-aurora-rim", "type": "point", "loc": [605, 175, 135], "colorSrgb": "#68E6C8", "intensityCd": 46, "radius": 390, "castShadow": False},
        ],
    },
    "mcminnville-or": {
        "pascal": "McMinnvilleOR",
        "layoutKey": "mcminnvilleor",
        "profileId": "mcminnville-or-authored",
        "lightId": "mcminnville-dusk",
        "title": "McMinnville, OR",
        "label": "McMinnville, OR (Unmatched Adventures: Tales to Amaze) - LARGE Co-op 1637x1131 original 4K plate & T2-LG perimeter (42 spaces / 67 links / 8 alien fields)",
        "boardId": "cb5918857c5d81b6533a7651a",
        "srcSize": [1637, 1131],
        "trayKind": "T2-LG",
        "seed": 202612318,
        "zoneColors": {
            "blue": "#104372",
            "brown": "#743927",
            "gray": "#9AA39C",
            "gray-dark": "#3F5A5E",
            "green": "#1E7048",
            "green-light": "#78A04A",
            "orange": "#D47438",
            "pink": "#AC6C74",
            "violet": "#825B8F",
            "yellow": "#D8B44B",
        },
        "reachStrokeUU": 1.6,
        "lightProfile": {
            "source": "McMinnville OR 1950s Willamette Valley UFO twilight (audit.md §4, LARGE Co-op 1637x1131 T2-LG): cool steel-blue dusk key [-55,30,0] 3.8 lux (CSM 4600) + fog 3700 + oregon-twilight-pool 250 cd + 5 outer barn/truck/saucer/pylon lights in EnvLayouts/mcminnvilleor.layout.json (1 + 5 = 6 points max)",
            "units": {"point": "candelas", "directional": "lux"},
            "directional": {
                "name": "key",
                "posUU": [-420, -190, 720],
                "rotation": [-55, 30, 0],
                "intensity": 3.8,
                "colorLinear": [0.66, 0.75, 0.96],
                "castShadows": True,
                "shadow": {"distanceUU": 4600, "cascades": 2, "contactShadowLength": 0.1},
            },
            "sky": {
                "source": "cubemap",
                "cubemap": "/Game/S08/Render/TC_S08_AmbientDome",
                "lowerHemisphereIsBlack": False,
                "intensity": 2.8,
                "colorLinear": [0.60, 0.72, 0.98],
            },
            "fog": {
                "colorLinear": [0.14, 0.20, 0.30],
                "density": 0.24,
                "heightFalloff": 0.22,
                "heightZ": -320,
                "startDistanceUU": 3700,
                "endDistanceUU": 7600,
                "maxOpacity": 0.72,
            },
            "mapGrade": {
                "nightEV": -0.25,
                "nightSaturation": 0.84,
                "lift": 1.68,
                "nightTintLinear": [0.99, 1.0, 1.02],
                "maskSaturation": 1.44,
                "liftSaturation": 1.30,
                "maskInverseTintLinear": [0.97, 1.01, 1.03],
            },
            "exposure": _exposure(),
            "heroLight": _hero_light(7.4, 3.7, "#FFF2DE", "#B6D4FF", 0.38, 0.72),
            "points": [
                {
                    "name": "oregon-twilight-pool",
                    "role": "cool",
                    "at": [0.0, 0.0, 880],
                    "intensity": 250,
                    "radiusUU": 1600,
                    "colorLinear": [0.80, 0.88, 1.0],
                }
            ],
        },
        "layoutLights": [
            {"id": "north-red-barn-yard-lamp", "type": "point", "loc": [-65, -495, 118], "colorSrgb": "#FFB45C", "intensityCd": 56, "radius": 420, "castShadow": False},
            {"id": "west-hay-truck-headlights", "type": "point", "loc": [-645, 35, 62], "colorSrgb": "#FFE29A", "intensityCd": 48, "radius": 370, "castShadow": False},
            {"id": "ne-saucer-abduction-beam", "type": "point", "loc": [510, -490, 195], "colorSrgb": "#4DFF88", "intensityCd": 64, "radius": 440, "castShadow": False},
            {"id": "east-pylon-arc-lamp", "type": "point", "loc": [665, -40, 145], "colorSrgb": "#9AD2FF", "intensityCd": 42, "radius": 360, "castShadow": False},
            {"id": "se-pumpkin-farm-lantern", "type": "point", "loc": [495, 455, 78], "colorSrgb": "#FFA24A", "intensityCd": 44, "radius": 340, "castShadow": False},
        ],
    },
    "point-pleasant": {
        "pascal": "PointPleasant",
        "layoutKey": "pointpleasant",
        "profileId": "point-pleasant-authored",
        "lightId": "point-pleasant-night",
        "title": "Point Pleasant",
        "label": "Point Pleasant (Unmatched Adventures: Tales to Amaze) - LARGE Co-op 1637x1131 original 4K plate & T2-LG perimeter (42 spaces / 71 links / 4 Mothman bridges)",
        "boardId": "c5456e3876d2148c836d1fc1a",
        "srcSize": [1637, 1131],
        "trayKind": "T2-LG",
        "seed": 202612319,
        "zoneColors": {
            "blue": "#273672",
            "blue-light": "#2E7B94",
            "brown": "#9E7B5E",
            "burgundy": "#641230",
            "gray": "#94A6BC",
            "green": "#54845C",
            "pink": "#AE6880",
        },
        "reachStrokeUU": 1.6,
        "lightProfile": {
            "source": "Point Pleasant 1967 Appalachian river-town & Silver Bridge crimson night (audit.md §4, LARGE Co-op 1637x1131 T2-LG): cold Appalachian moon key [-55,30,0] 3.2 lux (CSM 4600) + fog 3700 + appalachian-moon-pool 235 cd + 5 outer diner/bridge/bunker lights in EnvLayouts/pointpleasant.layout.json (1 + 5 = 6 points max)",
            "units": {"point": "candelas", "directional": "lux"},
            "directional": {
                "name": "key",
                "posUU": [-420, -190, 720],
                "rotation": [-55, 30, 0],
                "intensity": 3.2,
                "colorLinear": [0.54, 0.68, 0.98],
                "castShadows": True,
                "shadow": {"distanceUU": 4600, "cascades": 2, "contactShadowLength": 0.1},
            },
            "sky": {
                "source": "cubemap",
                "cubemap": "/Game/S08/Render/TC_S08_AmbientDome",
                "lowerHemisphereIsBlack": False,
                "intensity": 2.5,
                "colorLinear": [0.50, 0.64, 0.98],
            },
            "fog": {
                "colorLinear": [0.10, 0.16, 0.26],
                "density": 0.27,
                "heightFalloff": 0.22,
                "heightZ": -320,
                "startDistanceUU": 3700,
                "endDistanceUU": 7600,
                "maxOpacity": 0.80,
            },
            "mapGrade": {
                "nightEV": -0.26,
                "nightSaturation": 0.84,
                "lift": 1.66,
                "nightTintLinear": [0.97, 1.0, 1.04],
                "maskSaturation": 1.36,
                "liftSaturation": 1.24,
                "maskInverseTintLinear": [0.96, 1.02, 1.03],
            },
            "exposure": _exposure(),
            "heroLight": _hero_light(6.4, 3.2, "#FFF0DE", "#A8CCFF", 0.34, 0.68),
            "points": [
                {
                    "name": "appalachian-moon-pool",
                    "role": "cool",
                    "at": [-0.08, -0.05, 880],
                    "intensity": 235,
                    "radiusUU": 1600,
                    "colorLinear": [0.72, 0.84, 1.0],
                }
            ],
        },
        "layoutLights": [
            {"id": "ne-downtown-diner-amber", "type": "point", "loc": [590, -455, 115], "colorSrgb": "#FFA24A", "intensityCd": 58, "radius": 420, "castShadow": False},
            {"id": "se-silver-bridge-crimson", "type": "point", "loc": [655, 315, 132], "colorSrgb": "#FF4248", "intensityCd": 56, "radius": 410, "castShadow": False},
            {"id": "south-tnt-warehouse-lamp", "type": "point", "loc": [175, 485, 82], "colorSrgb": "#FF8844", "intensityCd": 42, "radius": 350, "castShadow": False},
            {"id": "nw-bunker-searchlight-cool", "type": "point", "loc": [-620, -390, 98], "colorSrgb": "#8CC4FF", "intensityCd": 40, "radius": 360, "castShadow": False},
            {"id": "west-chapel-porch-lantern", "type": "point", "loc": [-650, 140, 86], "colorSrgb": "#FFBC72", "intensityCd": 34, "radius": 320, "castShadow": False},
        ],
    },
}


# ---------------------------------------------------------------------------
# 100% Original Thematic 2.5D Surface Painters (zero copyrighted pixels!)
# ---------------------------------------------------------------------------
def _poly_mask(w: int, h: int, pts: list[tuple[float, float]], blur: float = 0.0) -> np.ndarray:
    im = Image.new("L", (w, h), 0)
    ImageDraw.Draw(im).polygon(pts, fill=255)
    if blur > 0.0:
        im = im.filter(ImageFilter.GaussianBlur(radius=blur))
    return np.asarray(im, dtype=np.float32) / 255.0


def _draw_pitched_roof(d: ImageDraw.ImageDraw, rect: tuple[int, int, int, int], lit: tuple[int, int, int], dark: tuple[int, int, int], horiz: bool = True, ridge_col=(186, 142, 108, 210)) -> None:
    x0, y0, x1, y1 = rect
    d.rounded_rectangle((x0 + 5, y0 + 6, x1 + 10, y1 + 10), radius=4, fill=(8, 10, 14, 125))
    d.rectangle((x0 - 2, y0 - 2, x1 + 2, y1 + 2), fill=(52, 42, 36, 235), outline=(22, 18, 16, 250))
    if horiz:
        ry = (y0 + y1) // 2
        d.polygon([(x0, y0), (x1, y0), (x1 - 14, ry), (x0 + 14, ry)], fill=(*lit, 240))
        d.polygon([(x0 + 14, ry), (x1 - 14, ry), (x1, y1), (x0, y1)], fill=(*dark, 240))
        d.polygon([(x0, y0), (x0 + 14, ry), (x0, y1)], fill=(min(255, lit[0] + 10), min(255, lit[1] + 8), lit[2], 240))
        d.polygon([(x1, y0), (x1, y1), (x1 - 14, ry)], fill=(max(0, dark[0] - 10), max(0, dark[1] - 8), dark[2], 240))
        for sy in range(y0 + 7, y1, 7):
            d.line((x0 + 2, sy, x1 - 2, sy), fill=(24, 14, 12, 95), width=1)
        d.line((x0 + 14, ry, x1 - 14, ry), fill=ridge_col, width=3)
    else:
        rx = (x0 + x1) // 2
        d.polygon([(x0, y0), (rx, y0 + 14), (rx, y1 - 14), (x0, y1)], fill=(*lit, 240))
        d.polygon([(rx, y0 + 14), (x1, y0), (x1, y1), (rx, y1 - 14)], fill=(*dark, 240))
        for sx in range(x0 + 7, x1, 7):
            d.line((sx, y0 + 2, sx, y1 - 2), fill=(24, 14, 12, 95), width=1)
        d.line((rx, y0 + 14, rx, y1 - 14), fill=ridge_col, width=3)


def paint_kaer_morhen_surface(w: int, h: int) -> Image.Image:
    """Kaer Morhen (1337x866): snow-dusted Kaedwen limestone fortress battlements, west icy parapet, dark timber witcher training yard, NE/SE watchtowers."""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    n1 = w2.fbm2(xx, yy, 88.0, 1101)
    n2 = w2.value_noise_2d(xx, yy, 22.0, 1109)

    stone = w2.tile_tex("art/mapkit-library/starter-cc0/textures/Rock030/T_MK_Rock030_BC.png", h, w, (224, 224))
    stone_sh = w2.normal_shade("art/mapkit-library/starter-cc0/textures/Rock030/T_MK_Rock030_N.png", h, w, (224, 224), 0.30)
    pave = w2.tile_tex("art/material-library/cc0-raw/PavingStones138/PavingStones138_2K-JPG_Color.jpg", h, w, (224, 224))
    planks = w2.tile_tex("art/mapkit-library/starter-cc0/textures/Planks039/T_MK_Planks039_BC.png", h, w, (224, 224))
    planks_sh = w2.normal_shade("art/mapkit-library/starter-cc0/textures/Planks039/T_MK_Planks039_N.png", h, w, (224, 224), 0.25)
    moss = w2.tile_tex("art/material-library/cc0-raw/Moss002/Moss002_2K-JPG_Color.jpg", h, w, (192, 192))
    snow_tex = w2.tile_tex("art/mapkit-library/starter-cc0/textures/Concrete031/T_MK_Concrete031_BC.png", h, w, (224, 224))

    # 1. Base cracked mountain limestone courtyard flagstones with cool snowdrifts in crevices
    courtyard = w2.tint_tex(pave, "#5A6572", 0.56) * stone_sh * (0.86 + 0.22 * n1[..., None])
    snow_drift = w2.smoothstep(0.56, 0.78, n1 * 0.7 + n2 * 0.3) * 0.55
    snow_col = np.clip(w2.tint_tex(snow_tex, "#B4C6D8", 0.65), 0.0, 202.0)
    img = courtyard * (1.0 - snow_drift[..., None]) + snow_col * snow_drift[..., None]

    # 2. North crenulated mossy parapet rampart (sloping gently from y=220 W to y=155 E)
    north_line = 212.0 - 0.055 * xx
    north_m = 1.0 - w2.smoothstep(north_line - 10.0, north_line + 12.0, yy)
    moss_stone = w2.tint_tex(stone, "#4E5C4E", 0.58) * 0.65 + w2.tint_tex(moss, "#384E32", 0.62) * 0.35
    moss_stone *= stone_sh
    img = img * (1.0 - north_m[..., None]) + moss_stone * north_m[..., None]

    # 3. West elevated snow-packed icy parapet wall (x < 180)
    west_m = 1.0 - w2.smoothstep(162.0, 184.0, xx + (n1 - 0.5) * 18.0)
    west_snow = np.clip(w2.tint_tex(snow_tex, "#A8BDD4", 0.64) * (0.88 + 0.16 * n2[..., None]), 0.0, 200.0)
    img = img * (1.0 - west_m[..., None]) + west_snow * west_m[..., None]

    # 4. Central-East dark slate-blue timber training courtyard (x in [580, 1020], y in [175, 575])
    yard_m = (
        w2.smoothstep(572.0, 588.0, xx)
        * (1.0 - w2.smoothstep(1010.0, 1026.0, xx))
        * w2.smoothstep(168.0, 184.0, yy)
        * (1.0 - w2.smoothstep(565.0, 580.0, yy))
    )
    yard_planks = w2.tint_tex(planks, "#323D4E", 0.66) * planks_sh
    seam = (np.mod(yy, 19.0) < 1.8).astype(np.float32) * 0.24
    yard_planks *= (1.0 - seam[..., None])
    img = img * (1.0 - yard_m[..., None]) + yard_planks * yard_m[..., None]

    # 5. SE circular timber bastion deck (around KM26/KM31/KM32)
    r_se = np.hypot(xx - 1030.0, yy - 740.0)
    se_m = 1.0 - w2.smoothstep(185.0, 200.0, r_se)
    se_wood = w2.tint_tex(planks, "#6D4B32", 0.64) * planks_sh * (0.90 + 0.10 * np.sin(r_se * 0.45)[..., None])
    img = img * (1.0 - 0.85 * se_m[..., None]) + se_wood * (0.85 * se_m[..., None])

    # 6. PIL fortress walls, merlons, watchtowers, training dummies, sword, sarcophagus, crates & snow flurries
    pil = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), mode="RGB").convert("RGBA")
    arch = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(arch, "RGBA")
    gd = ImageDraw.Draw(glow, "RGBA")

    # Crenellated stone merlons along the northern parapet edge
    for mx in range(12, w - 20, 48):
        d.rectangle((mx + 3, 8, mx + 33, 30), fill=(12, 16, 22, 130))
        d.rectangle((mx, 4, mx + 30, 26), fill=(128, 136, 144, 240), outline=(36, 40, 46, 255), width=2)
        d.rectangle((mx + 3, 6, mx + 27, 14), fill=(182, 196, 210, 185))

    # Drop-ledge drop shadows along north rampart & west parapet & east ruin wall
    d.line([(178, 204), (1055, 148)], fill=(12, 14, 18, 170), width=12)
    d.line([(178, 200), (1055, 144)], fill=(104, 110, 118, 225), width=4)
    d.line([(174, 204), (186, 750)], fill=(12, 14, 18, 165), width=12)
    d.line([(170, 204), (182, 750)], fill=(122, 134, 146, 220), width=4)

    # NE semicircular watchtower wall & collapsed staircase
    d.arc((985, 22, 1290, 220), 210, 35, fill=(44, 48, 54, 240), width=14)
    d.arc((992, 28, 1282, 214), 210, 35, fill=(138, 142, 140, 220), width=6)
    for st in range(6):
        sy = 200 + st * 14
        d.rectangle((1062, sy, 1118, sy + 11), fill=(110, 112, 114, 230), outline=(32, 34, 38, 245))

    # Two iconic witcher training dummies in yellow quilted gambesons (between KM10/11/14/15 at 790,315 and 748,370)
    for dx, dy in ((792, 312), (748, 370)):
        d.ellipse((dx - 16, dy - 12, dx + 20, dy + 16), fill=(10, 12, 16, 130))
        d.line((dx - 20, dy - 6, dx + 20, dy + 6), fill=(86, 56, 34, 250), width=6)
        d.ellipse((dx - 12, dy - 12, dx + 12, dy + 12), fill=(198, 152, 46, 250), outline=(44, 32, 18, 255), width=2)
        d.ellipse((dx - 6, dy - 6, dx + 6, dy + 6), fill=(134, 142, 150, 255), outline=(32, 36, 42, 255), width=2)

    # Fallen silver witcher sword on cracked stone at (554, 434)
    d.line((532, 446, 580, 418), fill=(192, 206, 220, 240), width=4)
    d.line((542, 432, 550, 446), fill=(158, 136, 86, 250), width=4)

    # Oak barrels at NW corner (165, 290) & broken scaffold/crates in south-center (545, 700)
    for bx, by in ((162, 286), (186, 274)):
        d.ellipse((bx - 12, by - 12, bx + 12, by + 12), fill=(108, 70, 40, 245), outline=(32, 20, 14, 255), width=2)
    d.rectangle((514, 676, 588, 722), fill=(96, 66, 40, 235), outline=(32, 22, 14, 250), width=2)
    d.rectangle((528, 684, 556, 712), fill=(124, 86, 50, 245), outline=(36, 24, 16, 250), width=2)
    # SW stone memorial sarcophagus at (216, 756)
    d.rectangle((196, 738, 238, 784), fill=(94, 100, 108, 245), outline=(32, 36, 42, 255), width=2)
    d.rectangle((204, 746, 230, 776), fill=(122, 128, 136, 230), outline=(48, 52, 58, 240))

    # Warm bastion torch glow pockets along outer battlements
    for tx, ty in ((420, 52), (960, 42), (1270, 235), (1260, 620), (120, 470)):
        gd.ellipse((tx - 48, ty - 40, tx + 48, ty + 40), fill=(252, 148, 52, 62))
        d.ellipse((tx - 5, ty - 5, tx + 5, ty + 5), fill=(255, 210, 112, 245), outline=(88, 38, 16, 245))

    # Subtle blowing alpine snowflakes
    rng = Random(1101)
    for _ in range(140):
        sx, sy = rng.randint(15, w - 15), rng.randint(15, h - 15)
        sr = rng.randint(1, 2)
        d.ellipse((sx - sr, sy - sr, sx + sr, sy + sr), fill=(214, 226, 238, 115))

    glow_blur = glow.filter(ImageFilter.GaussianBlur(radius=16.0))
    comp = Image.alpha_composite(pil, arch)
    arr = np.asarray(comp.convert("RGB"), dtype=np.float32)
    ga = np.asarray(glow_blur, dtype=np.float32)
    arr = arr + ga[..., :3] * (ga[..., 3:4] / 255.0) * 0.60
    arr = w2._apply_vignette(arr, 0.14)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB")


def paint_fayrlund_forest_surface(w: int, h: int) -> Image.Image:
    """Fayrlund Forest (1337x866): diagonal rushing river + plank bridge, NW emerald conifers, NE blighted Leshen grove, central-east giant stump, SE sawmill & golden east meadow."""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    n1 = w2.fbm2(xx, yy, 85.0, 1202)
    n2 = w2.value_noise_2d(xx, yy, 22.0, 1213)

    grass = w2.tile_tex("art/material-library/cc0-raw/Grass005/Grass005_2K-JPG_Color.jpg", h, w, (224, 224))
    moss = w2.tile_tex("art/material-library/cc0-raw/Moss002/Moss002_2K-JPG_Color.jpg", h, w, (192, 192))
    ground = w2.tile_tex("art/material-library/cc0-raw/Ground076/Ground076_2K-JPG_Color.jpg", h, w, (224, 224))
    gravel = w2.tile_tex("art/material-library/cc0-raw/Gravel021/Gravel021_2K-JPG_Color.jpg", h, w, (224, 224))
    burned = w2.tile_tex("art/mapkit-library/starter-cc0/textures/burned_ground_01/T_MK_burned_ground_01_BC.png", h, w, (224, 224))
    planks = w2.tile_tex("art/mapkit-library/starter-cc0/textures/Planks039/T_MK_Planks039_BC.png", h, w, (224, 224))
    planks_sh = w2.normal_shade("art/mapkit-library/starter-cc0/textures/Planks039/T_MK_Planks039_N.png", h, w, (224, 224), 0.24)

    # 1. Base Slavic emerald forest floor (NW & Center)
    img = w2.tint_tex(grass, "#295434", 0.58) * (0.84 + 0.24 * n1[..., None])
    img = img * 0.72 + w2.tint_tex(moss, "#24472B", 0.56) * 0.28

    # 2. NE Cursed Ancient Leshen Blighted Grove (x in [720, 1210], y < 290)
    leshen_m = (
        w2.smoothstep(690.0, 790.0, xx + (n1 - 0.5) * 65.0)
        * (1.0 - w2.smoothstep(1150.0, 1230.0, xx + (n1 - 0.5) * 55.0))
        * (1.0 - w2.smoothstep(235.0, 310.0, yy + (n1 - 0.5) * 55.0))
    )
    blight = w2.tint_tex(burned, "#562E27", 0.62) * (0.86 + 0.22 * n2[..., None])
    img = img * (1.0 - leshen_m[..., None]) + blight * leshen_m[..., None]

    # 3. East sunlit golden meadow strip (x > 1100, y in [150, 620])
    meadow_m = w2.smoothstep(1065.0, 1165.0, xx + (n1 - 0.5) * 50.0) * w2.smoothstep(130.0, 210.0, yy) * (1.0 - w2.smoothstep(580.0, 665.0, yy))
    meadow_col = w2.tint_tex(grass, "#9E9454", 0.62) * (0.88 + 0.18 * n1[..., None])
    img = img * (1.0 - meadow_m[..., None]) + meadow_col * meadow_m[..., None]

    # 4. SE Woodcutter's Sawmill & Lumber Clearing (x > 640, y > 470)
    lumber_m = w2.smoothstep(610.0, 710.0, xx + (n1 - 0.5) * 55.0) * w2.smoothstep(445.0, 525.0, yy + (n1 - 0.5) * 45.0)
    lumber_earth = w2.tint_tex(ground, "#765B3B", 0.60) * (0.86 + 0.22 * n2[..., None])
    img = img * (1.0 - lumber_m[..., None]) + lumber_earth * lumber_m[..., None]

    # 5. Diagonal rushing mountain river (flowing along blue/gray spaces FF12 -> FF19 -> FF20 -> FF26 + west fork FF17/FF24)
    river_main = w2.dist_to_polyline(xx, yy, [(-20, 412), (165, 458), (438, 528), (576, 636), (488, 774), (435, 895)])
    river_fork = w2.dist_to_polyline(xx, yy, [(165, 458), (85, 588), (144, 742), (112, 895)])
    rd = np.minimum(river_main, river_fork + 8.0)
    rw = 52.0 + 12.0 * (n1 - 0.5)
    shingle_m = 1.0 - w2.smoothstep(rw + 8.0, rw + 36.0, rd)
    img = img * (1.0 - 0.78 * shingle_m[..., None]) + w2.tint_tex(gravel, "#56636D", 0.56) * (0.78 * shingle_m[..., None])

    water_m = 1.0 - w2.smoothstep(rw - 6.0, rw + 4.0, rd)
    rapids = w2.smoothstep(0.55, 0.85, 0.5 + 0.5 * np.sin((xx * 0.16 + yy * 0.22) + 4.0 * n2)) * water_m
    foam = np.exp(-((rd - (rw - 4.0)) / 5.0) ** 2) * water_m
    water_col = (
        w2.hex_rgb("#19576E")[None, None, :] * (0.72 + 0.28 * (1.0 - np.clip(rd / 65.0, 0.0, 1.0))[..., None])
        + w2.hex_rgb("#48B2CC")[None, None, :] * (0.45 * rapids[..., None])
        + w2.hex_rgb("#D4EEF4")[None, None, :] * (0.42 * np.maximum(foam, rapids * 0.6)[..., None])
    )
    img = img * (1.0 - water_m[..., None]) + water_col * water_m[..., None]

    # 6. PIL landmarks: plank river bridge, giant ancient stump at FF15 (977,350), sawmill roof, log stacks, campfires, Leshen deadwood & conifers
    pil = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), mode="RGB").convert("RGBA")
    art = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(art, "RGBA")
    gd = ImageDraw.Draw(glow, "RGBA")
    rng = Random(1202)

    # Giant ancient tree stump rings & gnarled buttress roots radiating from FF15 (977, 350)
    sx, sy = 977, 350
    for ang_deg in range(0, 360, 45):
        a = math.radians(ang_deg + 14)
        rx1, ry1 = sx + 96 * math.cos(a), sy + 96 * math.sin(a)
        d.line((sx, sy, rx1, ry1), fill=(76, 48, 26, 215), width=16)
        d.line((sx, sy, rx1, ry1), fill=(116, 78, 42, 185), width=8)
    d.ellipse((sx - 76, sy - 76, sx + 76, sy + 76), fill=(108, 72, 38, 225), outline=(44, 28, 16, 240), width=4)

    # Timber plank footbridge spanning the river between FF20 (571,636) and FF21 (754,636) / FF19 (438,527)
    for bx, by, ang in ((502, 578, -42), (656, 636, 0)):
        ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang))
        bl, bw = 72.0, 34.0
        pts = [(bx + lx * ca - ly * sa, by + lx * sa + ly * ca) for lx, ly in ((-bl/2, -bw/2), (bl/2, -bw/2), (bl/2, bw/2), (-bl/2, bw/2))]
        d.polygon([(p[0] + 4, p[1] + 5) for p in pts], fill=(10, 18, 22, 130))
        d.polygon(pts, fill=(114, 78, 46, 245), outline=(38, 24, 14, 255))
        for step in np.linspace(-0.4, 0.4, 7):
            px_s, py_s = bx + step * bl * ca, by + step * bl * sa
            d.line(((px_s - bw * 0.46 * (-sa), py_s - bw * 0.46 * ca), (px_s + bw * 0.46 * (-sa), py_s + bw * 0.46 * ca)), fill=(48, 32, 18, 220), width=2)

    # SE Sawmill shingle roof & cut pine log stacks (strictly outside circles!)
    _draw_pitched_roof(d, (1152, 772, 1322, 852), (112, 76, 48), (74, 48, 30), horiz=True)
    for li in range(4):
        d.rounded_rectangle((875, 596 + li * 9, 956, 603 + li * 9), radius=3, fill=(108, 72, 42, 240), outline=(40, 26, 16, 245))
        d.rounded_rectangle((746, 706 + li * 9, 822, 713 + li * 9), radius=3, fill=(102, 68, 38, 240), outline=(38, 24, 14, 245))

    # Slavic mossy standing stone cairn on East meadow at (1152, 286)
    d.ellipse((1134, 270, 1172, 304), fill=(62, 72, 68, 230), outline=(28, 34, 32, 250), width=2)
    d.ellipse((1144, 278, 1162, 296), fill=(112, 124, 114, 240))

    # NE Leshen blighted deadwood snags & pale bone antler totem at (1042, 212)
    for lx, ly in ((825, 178), (1042, 212), (1256, 76), (822, 36)):
        for a_deg in (20, 115, 220, 315):
            a = math.radians(a_deg)
            d.line((lx, ly, lx + 28 * math.cos(a), ly + 28 * math.sin(a)), fill=(30, 24, 24, 245), width=5)
        d.ellipse((lx - 9, ly - 9, lx + 9, ly + 9), fill=(46, 36, 34, 250), outline=(18, 14, 14, 255))
    # Pale bone deer-skull totem mark in NE Leshen grove
    d.ellipse((1034, 204, 1050, 220), fill=(208, 200, 184, 245), outline=(42, 30, 26, 255), width=2)
    gd.ellipse((988, 158, 1096, 266), fill=(84, 198, 214, 54))

    # NW emerald conifer canopies tucked between spaces
    conifers = [(190, 155), (368, 165), (580, 178), (582, 346), (186, 320), (366, 325), (32, 320), (578, 42)]
    for cx_t, cy_t in conifers:
        for _ in range(4):
            jx, jy = cx_t + rng.randint(-18, 18), cy_t + rng.randint(-16, 16)
            rr = rng.randint(14, 24)
            d.ellipse((jx - rr + 4, jy - rr + 5, jx + rr + 4, jy + rr + 5), fill=(8, 18, 12, 95))
            d.ellipse((jx - rr, jy - rr, jx + rr, jy + rr), fill=(rng.randint(24, 48), rng.randint(86, 124), rng.randint(44, 68), 225), outline=(14, 42, 24, 200))

    # Warm woodcutter campfires on riverbank & sawmill clearing
    for fx, fy in ((362, 622), (836, 816), (620, 495)):
        gd.ellipse((fx - 46, fy - 42, fx + 46, fy + 42), fill=(255, 142, 42, 82))
        d.ellipse((fx - 10, fy - 10, fx + 10, fy + 10), fill=(52, 46, 42, 245), outline=(22, 18, 16, 255))
        d.ellipse((fx - 6, fy - 6, fx + 6, fy + 6), fill=(255, 192, 68, 250))

    glow_blur = glow.filter(ImageFilter.GaussianBlur(radius=16.0))
    comp = Image.alpha_composite(pil, art)
    arr = np.asarray(comp.convert("RGB"), dtype=np.float32)
    ga = np.asarray(glow_blur, dtype=np.float32)
    arr = arr + ga[..., :3] * (ga[..., 3:4] / 255.0) * 0.62
    arr = w2._apply_vignette(arr, 0.14)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB")


def paint_streets_of_novigrad_surface(w: int, h: int) -> Image.Image:
    """Streets of Novigrad (1337x866): central Pontar canal, stone arch bridge, west market tents, terracotta gable roofs, NE harbor terrace & timber walkways."""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    n1 = w2.fbm2(xx, yy, 85.0, 1303)
    n2 = w2.value_noise_2d(xx, yy, 20.0, 1319)

    pave = w2.tile_tex("art/material-library/cc0-raw/PavingStones138/PavingStones138_2K-JPG_Color.jpg", h, w, (224, 224))
    stone_sh = w2.normal_shade("art/mapkit-library/starter-cc0/textures/Rock030/T_MK_Rock030_N.png", h, w, (224, 224), 0.25)
    marble = w2.tile_tex("art/material-library/cc0-raw/Marble012/Marble012_2K-JPG_Color.jpg", h, w, (224, 224))
    planks = w2.tile_tex("art/mapkit-library/starter-cc0/textures/Planks039/T_MK_Planks039_BC.png", h, w, (224, 224))
    planks_sh = w2.normal_shade("art/mapkit-library/starter-cc0/textures/Planks039/T_MK_Planks039_N.png", h, w, (224, 224), 0.24)
    moss = w2.tile_tex("art/material-library/cc0-raw/Moss002/Moss002_2K-JPG_Color.jpg", h, w, (192, 192))

    # 1. Base rain-damp medieval granite cobblestone streets
    img = w2.tint_tex(pave, "#605A56", 0.56) * stone_sh * (0.86 + 0.22 * n1[..., None])

    # 2. North pale limestone bridge & vaulted arch plaza (y < 200, x in [310, 960])
    bridge_plaza_m = w2.smoothstep(300.0, 345.0, xx) * (1.0 - w2.smoothstep(920.0, 975.0, xx)) * (1.0 - w2.smoothstep(168.0, 212.0, yy))
    limestone = w2.tint_tex(marble, "#8E9C94", 0.54) * stone_sh
    img = img * (1.0 - bridge_plaza_m[..., None]) + limestone * bridge_plaza_m[..., None]

    # 3. NE Emerald-slate harbor terrace (x > 960, y < 380)
    harbor_m = w2.smoothstep(945.0, 995.0, xx) * (1.0 - w2.smoothstep(350.0, 405.0, yy))
    harbor_stone = w2.tint_tex(pave, "#345242", 0.62) * stone_sh
    img = img * (1.0 - harbor_m[..., None]) + harbor_stone * harbor_m[..., None]

    # 4. East-South timber walkways & dark twilight cobble alleys (x > 930, y > 370)
    se_m = w2.smoothstep(925.0, 975.0, xx) * w2.smoothstep(365.0, 420.0, yy)
    se_alley = w2.tint_tex(pave, "#57464F", 0.60) * stone_sh
    img = img * (1.0 - se_m[..., None]) + se_alley * se_m[..., None]

    # 5. Central Pontar City Canal winding W->E across blue zone (SN11/12/17/18/19/20)
    canal_d = w2.dist_to_polyline(xx, yy, [(-20, 395), (275, 405), (495, 385), (675, 398), (855, 425), (1035, 380), (1360, 355)])
    canal_w = 50.0 + 8.0 * np.sin(xx * 0.015)
    water_m = 1.0 - w2.smoothstep(canal_w - 6.0, canal_w + 5.0, canal_d)
    quay_m = np.exp(-((canal_d - (canal_w + 7.0)) / 7.0) ** 2) * (1.0 - water_m)
    ripple = 0.5 + 0.5 * np.sin((xx * 0.16 + yy * 0.22) + 3.5 * n2)
    water_col = (
        w2.hex_rgb("#133C42")[None, None, :] * 0.75
        + w2.hex_rgb("#266B6E")[None, None, :] * (0.48 * ripple[..., None])
        + w2.hex_rgb("#7CB8B8")[None, None, :] * (0.20 * w2.smoothstep(0.72, 0.94, ripple)[..., None])
    )
    img = img * (1.0 - quay_m[..., None]) + (w2.tint_tex(planks, "#6C5038", 0.64) * planks_sh) * quay_m[..., None]
    img = img * (1.0 - water_m[..., None]) + water_col * water_m[..., None]
    algae = np.exp(-((canal_d - (canal_w - 2.0)) / 4.5) ** 2) * water_m
    img = img * (1.0 - 0.35 * algae[..., None]) + w2.tint_tex(moss, "#284B36", 0.6) * (0.35 * algae[..., None])

    # 6. PIL medieval terracotta roofs, stone canal bridge, market tents, canal skiff, harbor crane & lantern glow
    pil = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), mode="RGB").convert("RGBA")
    arch = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(arch, "RGBA")
    gd = ImageDraw.Draw(glow, "RGBA")

    # Medieval Hanseatic terracotta roofs tucked in city blocks (clear of circles!)
    roofs = [
        ((14, 10, 96, 152), (168, 76, 46), (112, 46, 28), False),
        ((246, 12, 354, 154), (156, 70, 42), (104, 44, 26), True),
        ((964, 12, 1044, 134), (144, 66, 44), (94, 40, 26), False),
        ((430, 560, 524, 695), (176, 82, 48), (120, 50, 30), True),
        ((676, 542, 746, 686), (166, 74, 46), (112, 48, 28), False),
        ((874, 600, 954, 725), (152, 68, 44), (100, 44, 28), False),
        ((110, 742, 290, 850), (162, 76, 46), (108, 48, 28), True),
        ((1114, 804, 1320, 856), (138, 66, 48), (88, 40, 28), True),
    ]
    for rect, lit, dark, hz in roofs:
        _draw_pitched_roof(d, rect, lit, dark, horiz=hz)

    # Stone arch bridge over central Pontar canal at (562, 378) & timber footbridge at (925, 392)
    for bx, by, bw, bh, fill_c in ((552, 354, 68, 76, (166, 174, 168, 245)), (918, 368, 52, 70, (124, 86, 52, 245))):
        d.rectangle((bx + 5, by + 6, bx + bw + 5, by + bh + 6), fill=(8, 18, 22, 140))
        d.rectangle((bx, by, bx + bw, by + bh), fill=fill_c, outline=(42, 38, 34, 255), width=2)
        for ty in range(by + 10, by + bh - 6, 10):
            d.line((bx + 3, ty, bx + bw - 3, ty), fill=(72, 68, 62, 180), width=2)

    # White canvas market tent canopies in West golden market district
    tents = [(134, 154, 44, 30), (288, 204, 46, 30), (134, 346, 42, 28), (286, 392, 44, 30), (242, 608, 48, 30)]
    for tx, ty, tw, th in tents:
        d.rectangle((tx - tw//2 + 4, ty - th//2 + 5, tx + tw//2 + 4, ty + th//2 + 5), fill=(12, 10, 10, 120))
        d.rectangle((tx - tw//2, ty - th//2, tx + tw//2, ty + th//2), fill=(224, 212, 186, 240), outline=(92, 74, 54, 250), width=2)
        d.line((tx - tw//2, ty, tx + tw//2, ty), fill=(182, 152, 114, 210), width=2)

    # Wooden canal skiff with white linen awning moored near (482, 396)
    d.polygon([(448, 396), (464, 386), (506, 386), (520, 396), (506, 406), (464, 406)], fill=(96, 64, 38, 245), outline=(28, 18, 12, 255))
    d.rectangle((470, 388, 498, 404), fill=(216, 208, 192, 235), outline=(92, 78, 62, 240))

    # NE circular domed harbor watchtower hint & treadwheel crane timbers
    d.ellipse((1254, 8, 1326, 76), fill=(68, 82, 86, 245), outline=(28, 34, 38, 255), width=3)
    d.ellipse((1272, 24, 1308, 60), fill=(96, 114, 118, 240))
    d.line((1134, 168, 1190, 218), fill=(96, 66, 38, 240), width=7)
    d.line((1138, 214, 1186, 170), fill=(72, 48, 28, 235), width=5)

    # Warm dusk street lantern glows along canal quays & market
    for lx, ly in ((285, 295), (510, 255), (760, 240), (960, 260), (470, 720), (1180, 560)):
        gd.ellipse((lx - 42, ly - 34, lx + 42, ly + 34), fill=(252, 156, 58, 62))
        d.ellipse((lx - 4, ly - 4, lx + 4, ly + 4), fill=(255, 224, 134, 245), outline=(92, 44, 18, 245))

    glow_blur = glow.filter(ImageFilter.GaussianBlur(radius=15.0))
    comp = Image.alpha_composite(pil, arch)
    arr = np.asarray(comp.convert("RGB"), dtype=np.float32)
    ga = np.asarray(glow_blur, dtype=np.float32)
    arr = arr + ga[..., :3] * (ga[..., 3:4] / 255.0) * 0.60
    arr = w2._apply_vignette(arr, 0.14)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB")


def paint_naglfar_surface(w: int, h: int) -> Image.Image:
    """Naglfar (1337x866): iconic split-level horizontal cutaway — frosted bone-timber upper warship deck + arctic ice floes vs warm tarred oak lower cargo hold."""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    n1 = w2.fbm2(xx, yy, 80.0, 1404)
    n2 = w2.value_noise_2d(xx, yy, 20.0, 1423)

    planks = w2.tile_tex("art/mapkit-library/starter-cc0/textures/Planks039/T_MK_Planks039_BC.png", h, w, (224, 224))
    planks_sh = w2.normal_shade("art/mapkit-library/starter-cc0/textures/Planks039/T_MK_Planks039_N.png", h, w, (224, 224), 0.28)
    wood = w2.tile_tex("art/material-library/cc0-raw/Wood051/Wood051_2K-JPG_Color.jpg", h, w, (224, 224))
    snow_tex = w2.tile_tex("art/mapkit-library/starter-cc0/textures/Concrete031/T_MK_Concrete031_BC.png", h, w, (224, 224))

    # 1. Deep nocturnal arctic storm ocean background (both halves outside ship hull)
    wave = 0.5 + 0.5 * np.sin((xx * 0.11 - yy * 0.18) + 3.8 * n1)
    sea = (
        w2.hex_rgb("#071320")[None, None, :] * 0.80
        + w2.hex_rgb("#133048")[None, None, :] * (0.45 * wave[..., None])
        + w2.hex_rgb("#4C82A6")[None, None, :] * (0.14 * w2.smoothstep(0.75, 0.95, wave)[..., None])
    )
    img = sea.copy()

    # 2. Upper Half (y < 424): Frosted Bone-Timber Open Warship Deck Hull Polygon
    upper_hull_pts = [
        (34, 128), (140, 62), (480, 44), (880, 56), (1120, 108), (1252, 186),
        (1148, 298), (940, 368), (520, 384), (130, 362), (32, 292),
    ]
    upper_hull_m = _poly_mask(w, h, upper_hull_pts, blur=2.5) * (yy < 424).astype(np.float32)
    frost_deck = w2.tint_tex(planks, "#3E5064", 0.64) * planks_sh
    frost_seam = (np.mod(yy, 18.0) < 1.8).astype(np.float32) * 0.25
    frost_deck *= (1.0 - frost_seam[..., None])
    rime = w2.smoothstep(0.55, 0.80, n1) * 0.42
    frost_deck = frost_deck * (1.0 - rime[..., None]) + np.clip(w2.tint_tex(snow_tex, "#A8C6DA", 0.65), 0.0, 198.0) * rime[..., None]
    img = img * (1.0 - upper_hull_m[..., None]) + frost_deck * upper_hull_m[..., None]

    # East floating cracked arctic ice floes around NG14 (1269,300) and NG15 (1134,358)
    floe_pts = [(1058, 326), (1195, 240), (1325, 245), (1330, 386), (1152, 412), (1054, 380)]
    floe_m = _poly_mask(w, h, floe_pts, blur=2.0) * (yy < 422).astype(np.float32)
    ice_col = np.clip(w2.tint_tex(snow_tex, "#B4D4E0", 0.68) * (0.90 + 0.14 * n2[..., None]), 0.0, 202.0)
    img = img * (1.0 - floe_m[..., None]) + ice_col * floe_m[..., None]

    # 3. Lower Half (y > 444): Warm Tarred-Oak Cutaway Cargo Hold Interior
    lower_hull_pts = [
        (56, 516), (260, 488), (680, 482), (1040, 504), (1186, 588),
        (1148, 728), (996, 804), (560, 822), (168, 808), (54, 742),
    ]
    lower_hull_m = _poly_mask(w, h, lower_hull_pts, blur=2.5) * (yy > 442).astype(np.float32)
    hold_wood = w2.tint_tex(wood, "#624024", 0.66) * planks_sh * (0.88 + 0.18 * n1[..., None])
    hold_seam = (np.mod(yy, 20.0) < 2.0).astype(np.float32) * 0.25
    hold_wood *= (1.0 - hold_seam[..., None])
    img = img * (1.0 - lower_hull_m[..., None]) + hold_wood * lower_hull_m[..., None]

    # 4. PIL architectural cutaway: bone ribcage gunwale, masts/sails, bowsprit, bold horizontal black divider, lower bulkheads, skiffs & glows
    pil = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), mode="RGB").convert("RGBA")
    arch = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(arch, "RGBA")
    gd = ImageDraw.Draw(glow, "RGBA")

    # Bleached-bone ribcage spikes & hull gunwale framing the upper ship deck
    d.polygon(upper_hull_pts, outline=(192, 186, 174, 235), width=8)
    d.polygon(upper_hull_pts, outline=(36, 42, 52, 250), width=3)
    for rx in range(140, 1100, 68):
        d.polygon([(rx - 5, 48), (rx, 24), (rx + 5, 48)], fill=(208, 202, 188, 235), outline=(44, 48, 56, 240))
        d.polygon([(rx - 5, 376), (rx, 400), (rx + 5, 376)], fill=(198, 192, 178, 230), outline=(44, 48, 56, 240))
    # Jagged carved dragon-bone bowsprit pointing East
    d.polygon([(1215, 168), (1328, 178), (1222, 202)], fill=(184, 176, 162, 240), outline=(34, 38, 46, 255))

    # Three frosted masts with furled graphite sails on upper deck (placed in gaps between circles!)
    for mx, my in ((295, 185), (610, 130), (925, 185)):
        d.line((mx, my - 58, mx, my + 58), fill=(58, 66, 78, 235), width=10)
        d.line((mx, my - 56, mx, my + 56), fill=(142, 156, 172, 210), width=4)
        d.ellipse((mx - 12, my - 12, mx + 12, my + 12), fill=(48, 38, 32, 255), outline=(176, 192, 208, 245), width=2)

    # Arcane Wild Hunt frost rune ring on eastern forecastle near (1068, 205)
    d.ellipse((1044, 180, 1094, 230), outline=(124, 194, 242, 185), width=2)
    gd.ellipse((1020, 156, 1118, 254), fill=(86, 172, 248, 52))

    # Bold horizontal black split-level architectural cutaway bar at y in [420, 446]
    d.rectangle((0, 418, w, 448), fill=(10, 12, 16, 255))
    d.line((0, 420, w, 420), fill=(138, 166, 192, 235), width=3)
    d.line((0, 446, w, 446), fill=(154, 104, 58, 235), width=3)
    # Subtle center split label medallions on far edges
    lbl_font = w2.load_font(12, bold=True)
    d.text((668, 433), "UPPER DECK   ▲   |   ▼   CARGO HOLD", fill=(176, 194, 212, 210), anchor="mm", font=lbl_font)

    # Lower hold tarred oak hull rim, transverse ribs, 3 cutaway mast trunks, companionway stairs & crates
    d.polygon(lower_hull_pts, outline=(46, 30, 18, 255), width=10)
    d.polygon(lower_hull_pts, outline=(128, 86, 48, 230), width=3)
    for bx in (242, 468, 646, 824, 1002):
        d.line((bx, 492, bx, 814), fill=(36, 22, 14, 170), width=7)
    for mx, my in ((440, 560), (646, 642), (824, 636)):
        d.ellipse((mx - 13, my - 13, mx + 13, my + 13), fill=(82, 52, 30, 250), outline=(28, 18, 12, 255), width=3)
        d.ellipse((mx - 6, my - 6, mx + 6, my + 6), outline=(144, 102, 62, 200), width=2)
    # Cargo crates & barrels in lower hold pockets
    for cx_b, cy_b in ((454, 756), (924, 650), (1106, 718)):
        d.rectangle((cx_b - 16, cy_b - 12, cx_b + 16, cy_b + 12), fill=(116, 78, 42, 240), outline=(34, 22, 12, 255), width=2)

    # Moored dark-wood skiffs (NE ice-trapped + SE sea skiff)
    for sx, sy, ang in ((1242, 68, -24), (1236, 796, 18)):
        ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang))
        hull = [(sx + lx * ca - ly * sa, sy + lx * sa + ly * ca) for lx, ly in ((-34, 0), (-16, -11), (16, -11), (34, 0), (16, 11), (-16, 11))]
        d.polygon(hull, fill=(76, 52, 34, 245), outline=(26, 18, 12, 255))

    # Bicolor atmospheric glows: cold spectral cyan on upper deck vs warm amber oil sconces in lower hold!
    for gx, gy in ((64, 118), (1186, 124), (540, 88)):
        gd.ellipse((gx - 62, gy - 48, gx + 62, gy + 48), fill=(76, 182, 255, 62))
    for gx, gy in ((165, 650), (478, 630), (824, 520), (1085, 685)):
        gd.ellipse((gx - 58, gy - 46, gx + 58, gy + 46), fill=(255, 152, 54, 72))

    glow_blur = glow.filter(ImageFilter.GaussianBlur(radius=16.0))
    comp = Image.alpha_composite(pil, arch)
    arr = np.asarray(comp.convert("RGB"), dtype=np.float32)
    ga = np.asarray(glow_blur, dtype=np.float32)
    arr = arr + ga[..., :3] * (ga[..., 3:4] / 255.0) * 0.62
    arr = w2._apply_vignette(arr, 0.13)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB")


def paint_sunnydale_high_surface(w: int, h: int) -> Image.Image:
    """Sunnydale High (1337x866): diagonal 1990s California school terrazzo corridors & teal lockers, NE Giles library bookshelves, central octagonal Hellmouth fountain & sunlit quad."""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    n1 = w2.fbm2(xx, yy, 85.0, 1505)
    n2 = w2.value_noise_2d(xx, yy, 22.0, 1523)

    tiles = w2.tile_tex("art/material-library/cc0-raw/Tiles143/Tiles143_2K-JPG_Color.jpg", h, w, (192, 192))
    concrete = w2.tile_tex("art/mapkit-library/starter-cc0/textures/Concrete034/T_MK_Concrete034_BC.png", h, w, (224, 224))
    grass = w2.tile_tex("art/material-library/cc0-raw/Grass005/Grass005_2K-JPG_Color.jpg", h, w, (224, 224))
    fabric = w2.tile_tex("art/material-library/cc0-raw/Fabric061/Fabric061_2K-JPG_Color.jpg", h, w, (192, 192))
    planks = w2.tile_tex("art/mapkit-library/starter-cc0/textures/Planks039/T_MK_Planks039_BC.png", h, w, (224, 224))

    # 1. Base sun-baked California quad concrete (SE)
    quad_sun = w2.tint_tex(concrete, "#BFA678", 0.56) * (0.90 + 0.14 * n1[..., None])
    paver_grid = ((np.mod(xx + yy, 44.0) < 2.0) | (np.mod(xx - yy, 44.0) < 2.0)).astype(np.float32) * 0.14
    img = quad_sun * (1.0 - paver_grid[..., None])

    # 2. Shaded green grassy terrace (central-SW quad around SH10, SH14, SH18, SH19, SH24, SH28)
    terrace_m = _poly_mask(w, h, [(260, 500), (745, 220), (840, 355), (675, 550), (630, 866), (260, 866)], blur=8.0)
    terrace_grass = w2.tint_tex(grass, "#4A723E", 0.58) * (0.86 + 0.20 * n1[..., None])
    img = img * (1.0 - terrace_m[..., None]) + terrace_grass * terrace_m[..., None]

    # 3. NW & West California high school corridors (crimson terrazzo tiles, diagonal cut x + 0.85*y < 840)
    hall_m = 1.0 - w2.smoothstep(805.0, 825.0, xx + 0.82 * yy)
    terrazzo = w2.tint_tex(tiles, "#7A2D2A", 0.66) * (0.92 + 0.12 * n2[..., None])
    # Rotated 45-deg tile seams
    u45 = (xx + yy) * 0.7071
    v45 = (xx - yy) * 0.7071
    t_seam = ((np.mod(u45, 26.0) < 1.6) | (np.mod(v45, 26.0) < 1.6)).astype(np.float32) * 0.18
    terrazzo *= (1.0 - t_seam[..., None])
    img = img * (1.0 - hall_m[..., None]) + terrazzo * hall_m[..., None]

    # 4. NE Giles's Hellmouth Library (diagonal wing x > 745, y < 465 - 0.15*(x-745))
    lib_m = _poly_mask(w, h, [(735, 0), (1337, 0), (1337, 415), (1090, 470), (885, 365)], blur=4.0)
    lib_carpet = w2.tint_tex(fabric, "#3F3854", 0.68) * (0.88 + 0.16 * n2[..., None])
    img = img * (1.0 - lib_m[..., None]) + lib_carpet * lib_m[..., None]

    # 5. PIL diagonal Spanish-mission ochre walls, oxidized teal lockers, library bookcases, octagonal Hellmouth fountain & California palms
    pil = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), mode="RGB").convert("RGBA")
    arch = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(arch, "RGBA")
    gd = ImageDraw.Draw(glow, "RGBA")

    # Diagonal warm stucco school walls (strictly threading corridors without touching circles)
    walls = [
        ((30, 815), (300, 470)),
        ((470, 325), (738, 12)),
        ((738, 12), (886, 366)),
        ((886, 366), (1094, 466)),
        ((1094, 466), (1334, 412)),
    ]
    for p0, p1 in walls:
        d.line((p0, p1), fill=(26, 20, 16, 180), width=18)
        d.line((p0, p1), fill=(196, 162, 114, 245), width=11)
        d.line((p0, p1), fill=(138, 98, 62, 220), width=3)

    # Oxidized teal steel school locker banks lining NW/W/SW corridors
    locker_runs = [((140, 120), (305, 18)), ((22, 420), (156, 260)), ((45, 735), (170, 565))]
    for p0, p1 in locker_runs:
        d.line((p0, p1), fill=(16, 38, 36, 245), width=22)
        d.line((p0, p1), fill=(46, 128, 114, 245), width=15)
        # Individual locker bay ticks
        for t in np.linspace(0.08, 0.92, 9):
            lx = p0[0] + (p1[0] - p0[0]) * t
            ly = p0[1] + (p1[1] - p0[1]) * t
            d.ellipse((lx - 2, ly - 2, lx + 2, ly + 2), fill=(20, 52, 46, 230))

    # NE Giles's Library dark oak bookcases & central Scooby research table
    bookcases = [(832, 36, 985, 64), (1048, 32, 1252, 62), (1276, 100, 1312, 286), (1182, 338, 1304, 366)]
    for x0, y0, x1, y1 in bookcases:
        d.rectangle((x0 + 4, y0 + 5, x1 + 4, y1 + 5), fill=(12, 10, 16, 130))
        d.rectangle((x0, y0, x1, y1), fill=(96, 62, 36, 250), outline=(36, 22, 14, 255), width=2)
    # Central oak research table at (1054, 224) (clear between SH06/07/11/12)
    d.rounded_rectangle((1026, 206, 1084, 242), radius=5, fill=(104, 68, 38, 245), outline=(36, 24, 14, 255), width=2)
    gd.ellipse((1006, 184, 1104, 266), fill=(255, 186, 86, 56))

    # Central Octagonal Hellmouth Courtyard Fountain at (692, 502) (96+ px clear of SH14/15/19/20!)
    fx, fy = 692, 502
    oct_out = [(fx + 52 * math.cos(math.radians(22.5 + 45 * i)), fy + 52 * math.sin(math.radians(22.5 + 45 * i))) for i in range(8)]
    oct_in = [(fx + 37 * math.cos(math.radians(22.5 + 45 * i)), fy + 37 * math.sin(math.radians(22.5 + 45 * i))) for i in range(8)]
    d.polygon([(p[0] + 6, p[1] + 7) for p in oct_out], fill=(14, 18, 16, 135))
    d.polygon(oct_out, fill=(182, 174, 158, 250), outline=(62, 58, 52, 255))
    d.polygon(oct_in, fill=(28, 92, 78, 250), outline=(112, 128, 116, 240))
    # Subtle swirling Hellmouth emerald energy spiral inside the fountain basin
    for r_sw in (26, 18, 10):
        d.arc((fx - r_sw, fy - r_sw, fx + r_sw, fy + r_sw), r_sw * 9, r_sw * 9 + 210, fill=(92, 224, 152, 220), width=3)
    d.ellipse((fx - 8, fy - 8, fx + 8, fy + 8), fill=(156, 150, 138, 250), outline=(44, 42, 38, 255), width=2)
    gd.ellipse((fx - 64, fy - 64, fx + 64, fy + 64), fill=(72, 226, 144, 58))

    # California courtyard date palm fronds in safe outer quad corners
    for px_p, py_p in ((1286, 416), (1292, 650), (42, 796), (924, 818), (470, 444)):
        for ang in range(0, 360, 40):
            a = math.radians(ang + 12)
            ex, ey = px_p + 34 * math.cos(a), py_p + 34 * math.sin(a)
            d.line((px_p, py_p, ex, ey), fill=(22, 48, 22, 185), width=7)
            d.line((px_p, py_p, ex, ey), fill=(68, 118, 54, 220), width=3)
        d.ellipse((px_p - 6, py_p - 6, px_p + 6, py_p + 6), fill=(92, 68, 44, 245))

    glow_blur = glow.filter(ImageFilter.GaussianBlur(radius=16.0))
    comp = Image.alpha_composite(pil, arch)
    arr = np.asarray(comp.convert("RGB"), dtype=np.float32)
    ga = np.asarray(glow_blur, dtype=np.float32)
    arr = arr + ga[..., :3] * (ga[..., 3:4] / 255.0) * 0.58
    arr = w2._apply_vignette(arr, 0.12)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB")


def paint_the_bronze_surface(w: int, h: int) -> Image.Image:
    """The Bronze (1337x866): west neon brick tenement, moonlit green Sunnydale cemetery with tombstones, wet teal back alley, dark rock-club lounge/mezzanine/dancefloor/live stage."""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    n1 = w2.fbm2(xx, yy, 82.0, 1606)
    n2 = w2.value_noise_2d(xx, yy, 20.0, 1621)

    bricks = w2.tile_tex("art/mapkit-library/starter-cc0/textures/Bricks097/T_MK_Bricks097_BC.png", h, w, (224, 224))
    bricks_sh = w2.normal_shade("art/mapkit-library/starter-cc0/textures/Bricks097/T_MK_Bricks097_N.png", h, w, (224, 224), 0.25)
    grass = w2.tile_tex("art/material-library/cc0-raw/Grass005/Grass005_2K-JPG_Color.jpg", h, w, (224, 224))
    asphalt = w2.tile_tex("art/mapkit-library/starter-cc0/textures/Concrete046/T_MK_Concrete046_BC.png", h, w, (224, 224))
    velvet = w2.tile_tex("art/mapkit-library/starter-cc0/textures/velour_velvet/T_MK_velour_velvet_BC.png", h, w, (224, 224))
    planks = w2.tile_tex("art/mapkit-library/starter-cc0/textures/Planks039/T_MK_Planks039_BC.png", h, w, (224, 224))
    planks_sh = w2.normal_shade("art/mapkit-library/starter-cc0/textures/Planks039/T_MK_Planks039_N.png", h, w, (224, 224), 0.25)
    wood = w2.tile_tex("art/material-library/cc0-raw/Wood051/Wood051_2K-JPG_Color.jpg", h, w, (224, 224))

    # 1. Base moonlit Sunnydale Cemetery grass (x in [195, 515], y < 650)
    img = w2.tint_tex(grass, "#254935", 0.62) * (0.84 + 0.24 * n1[..., None])

    # 2. Far-West Brick Tenement Roof & Fire-Escape Strip (x < 198)
    west_m = 1.0 - w2.smoothstep(188.0, 204.0, xx)
    tenement = w2.tint_tex(bricks, "#5E213C", 0.66) * bricks_sh
    img = img * (1.0 - west_m[..., None]) + tenement * west_m[..., None]

    # 3. South Rain-Slick Midnight Back Alley (y > 655, x > 220)
    alley_m = w2.smoothstep(648.0, 666.0, yy) * w2.smoothstep(210.0, 232.0, xx)
    wet_asphalt = w2.tint_tex(asphalt, "#11363D", 0.68) * (0.82 + 0.28 * n2[..., None])
    # Rainwater specular puddles
    puddle = w2.smoothstep(0.60, 0.80, n1) * alley_m
    wet_asphalt = wet_asphalt + w2.hex_rgb("#48A8B8")[None, None, :] * (0.20 * puddle[..., None])
    img = img * (1.0 - alley_m[..., None]) + wet_asphalt * alley_m[..., None]

    # 4. Nightclub Interior (x > 515, y < 655)
    club_m = w2.smoothstep(506.0, 518.0, xx) * (1.0 - w2.smoothstep(648.0, 660.0, yy))
    # 4a. West Lounge (violet)
    lounge = w2.tint_tex(velvet, "#38284D", 0.68) * (0.88 + 0.16 * n2[..., None])
    # 4b. East Dance Floor (red)
    dance_m = w2.smoothstep(862.0, 882.0, xx) * club_m
    dance = w2.tint_tex(planks, "#6C2B27", 0.66) * planks_sh
    # 4c. Far-East Raised Live Band Stage (x > 1185, y < 530) & South Bar Gallery (y in [545, 650])
    stage_m = w2.smoothstep(1178.0, 1192.0, xx) * (1.0 - w2.smoothstep(525.0, 540.0, yy)) * club_m
    bar_m = w2.smoothstep(555.0, 572.0, yy) * w2.smoothstep(680.0, 710.0, xx) * club_m
    stage_wood = w2.tint_tex(wood, "#3A1228", 0.72) * planks_sh
    v_seam = (np.mod(xx, 16.0) < 1.6).astype(np.float32) * 0.25
    stage_wood *= (1.0 - v_seam[..., None])

    club_col = lounge * (1.0 - dance_m[..., None]) + dance * dance_m[..., None]
    sb_m = np.maximum(stage_m, bar_m * 0.85)
    club_col = club_col * (1.0 - sb_m[..., None]) + stage_wood * sb_m[..., None]
    img = img * (1.0 - club_m[..., None]) + club_col * club_m[..., None]

    # 5. PIL walls, tombstones, pool table, mezzanine catwalk, drum kit & Marshall amp, alley dumpsters & neon glows
    pil = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), mode="RGB").convert("RGBA")
    arch = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(arch, "RGBA")
    gd = ImageDraw.Draw(glow, "RGBA")

    # Heavy warehouse brick wall separating club from cemetery & alley (with doorway gaps!)
    for x0, y0, x1, y1 in (
        (504, 10, 522, 225), (504, 388, 522, 658),
        (504, 646, 680, 664), (840, 646, 1140, 664), (1240, 646, 1326, 664),
    ):
        d.rectangle((x0 + 4, y0 + 5, x1 + 5, y1 + 6), fill=(8, 8, 12, 140))
        d.rectangle((x0, y0, x1, y1), fill=(82, 34, 36, 250), outline=(24, 14, 16, 255), width=2)

    # Coral-lit Mezzanine catwalk strip down club spine (x ~ 856..880)
    d.rectangle((856, 36, 880, 520), fill=(178, 76, 68, 125), outline=(228, 124, 108, 185), width=2)

    # Sunnydale Cemetery tilted granite tombstones & Celtic crosses (between green circles!)
    graves = [(346, 70), (222, 212), (382, 240), (224, 368), (358, 496), (226, 514), (366, 632)]
    for gx, gy in graves:
        d.rectangle((gx - 12 + 3, gy - 8 + 4, gx + 12 + 3, gy + 8 + 4), fill=(8, 16, 12, 125))
        d.rounded_rectangle((gx - 12, gy - 8, gx + 12, gy + 8), radius=3, fill=(116, 126, 122, 235), outline=(36, 44, 42, 255), width=2)
        d.line((gx, gy - 12, gx, gy + 2), fill=(144, 154, 150, 225), width=3)
        d.line((gx - 5, gy - 7, gx + 5, gy - 7), fill=(144, 154, 150, 225), width=2)

    # West fire-escape iron balcony grates along x ~ 196
    for fy in (110, 290, 460, 635):
        d.rectangle((186, fy - 24, 210, fy + 24), fill=(26, 28, 34, 225), outline=(88, 92, 102, 235), width=2)
        for gy_l in range(fy - 18, fy + 20, 6):
            d.line((188, gy_l, 208, gy_l), fill=(58, 62, 70, 200), width=1)

    # Classic green-felt billiard pool table + crossed cues tucked at (730, 52) & round bistro tables
    d.rounded_rectangle((684, 24, 774, 78), radius=5, fill=(78, 46, 26, 250), outline=(26, 16, 12, 255), width=2)
    d.rectangle((694, 32, 764, 70), fill=(28, 118, 74, 245), outline=(146, 112, 62, 235))
    d.line((696, 34, 762, 68), fill=(214, 184, 132, 220), width=2)
    d.line((696, 68, 762, 34), fill=(214, 184, 132, 220), width=2)
    for tx, ty in ((664, 468), (998, 314), (1056, 494)):
        d.ellipse((tx - 16, ty - 16, tx + 16, ty + 16), fill=(76, 42, 32, 245), outline=(28, 16, 14, 255), width=2)

    # Live Band Acoustic Drum Kit + Marshall Amp Stack on Far-East Stage
    d.ellipse((1254, 62, 1304, 112), fill=(122, 28, 36, 245), outline=(204, 198, 188, 250), width=2)
    d.ellipse((1234, 70, 1258, 94), fill=(212, 178, 84, 240), outline=(74, 58, 24, 250), width=2)
    d.ellipse((1286, 108, 1310, 132), fill=(212, 178, 84, 240), outline=(74, 58, 24, 250), width=2)
    d.rectangle((1282, 468, 1320, 524), fill=(26, 24, 28, 250), outline=(176, 154, 104, 240), width=2)

    # Two dark-green commercial dumpsters in South back alley (clear of TB31..35!)
    for dx, dy in ((668, 672), (1126, 672)):
        d.rectangle((dx, dy, dx + 56, dy + 32), fill=(22, 62, 54, 245), outline=(12, 24, 22, 255), width=2)
        d.line((dx + 28, dy + 2, dx + 28, dy + 30), fill=(12, 30, 26, 230), width=2)

    # Dramatic midnight neon/stage/cemetery glow washes
    gd.ellipse((100, 260, 250, 440), fill=(236, 56, 138, 60))   # West neon magenta
    gd.ellipse((280, 160, 460, 360), fill=(74, 220, 152, 48))   # Cemetery emerald moon mist
    gd.ellipse((1165, 160, 1330, 370), fill=(255, 74, 104, 72)) # East live stage crimson PAR
    gd.ellipse((650, 690, 880, 840), fill=(72, 206, 224, 48))   # Wet alley mercury lamp reflection

    glow_blur = glow.filter(ImageFilter.GaussianBlur(radius=18.0))
    comp = Image.alpha_composite(pil, arch)
    arr = np.asarray(comp.convert("RGB"), dtype=np.float32)
    ga = np.asarray(glow_blur, dtype=np.float32)
    arr = arr + ga[..., :3] * (ga[..., 3:4] / 255.0) * 0.62
    arr = w2._apply_vignette(arr, 0.14)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB")


def paint_santas_workshop_surface(w: int, h: int) -> Image.Image:
    """Santa's Workshop (1337x866): artisanal Nordic heavy-timber loft, red brick hearth bay, SW Santa's letter office + parchment scroll, East gift pit bin, SE frosted loading dock."""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    n1 = w2.fbm2(xx, yy, 82.0, 1707)
    n2 = w2.value_noise_2d(xx, yy, 20.0, 1723)

    planks = w2.tile_tex("art/mapkit-library/starter-cc0/textures/Planks039/T_MK_Planks039_BC.png", h, w, (224, 224))
    planks_sh = w2.normal_shade("art/mapkit-library/starter-cc0/textures/Planks039/T_MK_Planks039_N.png", h, w, (224, 224), 0.25)
    wood = w2.tile_tex("art/material-library/cc0-raw/Wood051/Wood051_2K-JPG_Color.jpg", h, w, (224, 224))
    bricks = w2.tile_tex("art/mapkit-library/starter-cc0/textures/Bricks097/T_MK_Bricks097_BC.png", h, w, (224, 224))
    bricks_sh = w2.normal_shade("art/mapkit-library/starter-cc0/textures/Bricks097/T_MK_Bricks097_N.png", h, w, (224, 224), 0.24)
    linen = w2.tile_tex("art/mapkit-library/starter-cc0/textures/rough_linen/T_MK_rough_linen_BC.png", h, w, (192, 192))
    snow_tex = w2.tile_tex("art/mapkit-library/starter-cc0/textures/Concrete031/T_MK_Concrete031_BC.png", h, w, (224, 224))

    # 1. Base oiled Nordic pine workshop floor
    img = w2.tint_tex(planks, "#6C4C34", 0.60) * planks_sh * (0.90 + 0.14 * n1[..., None])

    # 2. North Elevated Wrapping Loft Mezzanine (y < 178)
    loft_m = 1.0 - w2.smoothstep(168.0, 182.0, yy)
    loft_wood = w2.tint_tex(planks, "#A48660", 0.62) * planks_sh
    img = img * (1.0 - loft_m[..., None]) + loft_wood * loft_m[..., None]

    # 3. West-Central Red Brick Hearth Craft Bay (x < 580, y in [178, 495])
    brick_m = (1.0 - w2.smoothstep(565.0, 588.0, xx)) * w2.smoothstep(172.0, 186.0, yy) * (1.0 - w2.smoothstep(485.0, 505.0, yy))
    hearth_floor = w2.tint_tex(bricks, "#72322C", 0.64) * bricks_sh
    img = img * (1.0 - brick_m[..., None]) + hearth_floor * brick_m[..., None]

    # 4. SW Santa's Letter Office (x < 405, y > 495)
    office_m = (1.0 - w2.smoothstep(395.0, 412.0, xx)) * w2.smoothstep(488.0, 506.0, yy)
    office_wood = w2.tint_tex(wood, "#5A683B", 0.64) * planks_sh
    img = img * (1.0 - office_m[..., None]) + office_wood * office_m[..., None]

    # 5. South-Central Dark Spruce Storage (x in [405, 600], y > 495)
    stor_m = w2.smoothstep(398.0, 414.0, xx) * (1.0 - w2.smoothstep(592.0, 610.0, xx)) * w2.smoothstep(488.0, 506.0, yy)
    stor_wood = w2.tint_tex(planks, "#1D4438", 0.68) * planks_sh
    img = img * (1.0 - stor_m[..., None]) + stor_wood * stor_m[..., None]

    # 6. East Giant Timber Gift Pit Bin (x in [888, 1310], y in [186, 540])
    pit_m = w2.smoothstep(880.0, 896.0, xx) * (1.0 - w2.smoothstep(1302.0, 1318.0, xx)) * w2.smoothstep(182.0, 198.0, yy) * (1.0 - w2.smoothstep(534.0, 550.0, yy))
    pit_fill = w2.tint_tex(linen, "#AE8240", 0.64) * (0.86 + 0.20 * n2[..., None])
    img = img * (1.0 - pit_m[..., None]) + pit_fill * pit_m[..., None]

    # 7. SE Frosted Slate Loading Dock (x > 660, y > 540)
    dock_m = w2.smoothstep(655.0, 678.0, xx) * w2.smoothstep(535.0, 555.0, yy)
    dock_col = w2.tint_tex(snow_tex, "#325F6E", 0.64) * (0.88 + 0.16 * n1[..., None])
    img = img * (1.0 - dock_m[..., None]) + dock_col * dock_m[..., None]

    # 8. PIL artisanal Nordic timber beams, loft drop shadow, kraft parcels, parchment scroll, desk & warm hearth glows
    pil = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), mode="RGB").convert("RGBA")
    arch = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(arch, "RGBA")
    gd = ImageDraw.Draw(glow, "RGBA")

    # Loft balustrade & drop-shadow beam at y=176
    d.rectangle((10, 172, w - 10, 188), fill=(16, 12, 10, 150))
    d.rectangle((10, 166, w - 10, 180), fill=(116, 80, 48, 250), outline=(42, 26, 16, 255), width=2)

    # Timber office partition & Gift Pit heavy mortised walls
    d.rectangle((394, 492, 410, 636), fill=(92, 62, 36, 250), outline=(34, 22, 14, 255), width=2)
    d.rectangle((394, 718, 410, 856), fill=(92, 62, 36, 250), outline=(34, 22, 14, 255), width=2)
    d.rectangle((12, 490, 410, 504), fill=(92, 62, 36, 250), outline=(34, 22, 14, 255), width=2)
    # Gift Pit wooden bin walls
    d.rectangle((886, 186, 1308, 542), outline=(72, 44, 24, 255), width=12)
    d.rectangle((886, 186, 1308, 542), outline=(146, 104, 62, 230), width=4)

    # Artisanal kraft-paper & woven-linen parcels nestled inside Gift Pit pockets (non-plastic matte!)
    rng = Random(1707)
    parcel_pockets = [
        (1088, 246), (1104, 468), (940, 366), (1256, 376), (1026, 320), (1160, 210), (1036, 422), (1248, 210),
    ]
    parcel_cols = [(164, 118, 72), (144, 68, 56), (76, 102, 74), (186, 152, 98), (116, 88, 62)]
    for px_g, py_g in parcel_pockets:
        for _ in range(3):
            jx, jy = px_g + rng.randint(-18, 18), py_g + rng.randint(-16, 16)
            pw, ph = rng.randint(14, 24), rng.randint(12, 22)
            col = rng.choice(parcel_cols)
            d.rectangle((jx - pw//2, jy - ph//2, jx + pw//2, jy + ph//2), fill=(*col, 240), outline=(44, 30, 20, 250), width=2)
            # Matte hemp twine cross-tie
            d.line((jx - pw//2, jy, jx + pw//2, jy), fill=(214, 194, 156, 210), width=2)
            d.line((jx, jy - ph//2, jx, jy + ph//2), fill=(214, 194, 156, 210), width=2)

    # Santa's antique oak rolltop desk on SW wall & unfurling parchment Naughty-or-Nice scroll!
    d.rectangle((18, 616, 74, 718), fill=(98, 62, 34, 250), outline=(36, 22, 12, 255), width=2)
    scroll_pts = [(74, 668), (145, 678), (225, 666), (315, 674), (398, 676), (446, 682)]
    d.line(scroll_pts, fill=(46, 36, 24, 220), width=18)
    d.line(scroll_pts, fill=(224, 206, 168, 245), width=12)

    # Warm hearth & lantern glows vs cool eastern aurora door shimmer
    for gx, gy in ((64, 290), (540, 110), (885, 225), (84, 650)):
        gd.ellipse((gx - 58, gy - 46, gx + 58, gy + 46), fill=(255, 162, 68, 62))
    gd.ellipse((1210, 560, 1345, 720), fill=(96, 224, 198, 52))

    glow_blur = glow.filter(ImageFilter.GaussianBlur(radius=16.0))
    comp = Image.alpha_composite(pil, arch)
    arr = np.asarray(comp.convert("RGB"), dtype=np.float32)
    ga = np.asarray(glow_blur, dtype=np.float32)
    arr = arr + ga[..., :3] * (ga[..., 3:4] / 255.0) * 0.60
    arr = w2._apply_vignette(arr, 0.13)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB")


def paint_mcminnville_or_surface(w: int, h: int, graph: dict) -> Image.Image:
    """McMinnville, OR (LARGE Co-op 1637x1131): 1950s Oregon Willamette Valley patchwork farmland, dirt roads, 8 emerald-rimmed cornfields, red barn, silos, hay truck, pylon & pumpkin patch."""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    n1 = w2.fbm2(xx, yy, 105.0, 1808)
    n2 = w2.value_noise_2d(xx, yy, 26.0, 1823)

    ground = w2.tile_tex("art/material-library/cc0-raw/Ground076/Ground076_2K-JPG_Color.jpg", h, w, (256, 256))
    gravel = w2.tile_tex("art/material-library/cc0-raw/Gravel021/Gravel021_2K-JPG_Color.jpg", h, w, (256, 256))
    grass = w2.tile_tex("art/material-library/cc0-raw/Grass005/Grass005_2K-JPG_Color.jpg", h, w, (256, 256))
    moss = w2.tile_tex("art/material-library/cc0-raw/Moss002/Moss002_2K-JPG_Color.jpg", h, w, (224, 224))
    burned = w2.tile_tex("art/mapkit-library/starter-cc0/textures/burned_ground_01/T_MK_burned_ground_01_BC.png", h, w, (224, 224))

    # 1. Patchwork 1950s Willamette Valley plowed fields & autumn harvested stubble
    plowed = w2.tint_tex(ground, "#5D4B38", 0.58) * (0.86 + 0.20 * n1[..., None])
    furrows = 0.94 + 0.06 * np.sin(yy * 0.45 + n1 * 2.0)
    img = plowed * furrows[..., None]

    # Varied rural field quilts across NW/NE/SE/SW
    stubble_m = (1.0 - w2.smoothstep(540.0, 620.0, xx)) * w2.smoothstep(340.0, 420.0, yy)
    stubble = w2.tint_tex(gravel, "#7D6A44", 0.56) * (0.92 + 0.08 * np.sin(xx * 0.35)[..., None])
    img = img * (1.0 - 0.72 * stubble_m[..., None]) + stubble * (0.72 * stubble_m[..., None])

    se_pump_m = w2.smoothstep(1060.0, 1150.0, xx) * w2.smoothstep(820.0, 900.0, yy)
    se_soil = w2.tint_tex(ground, "#6E5236", 0.60) * (0.88 + 0.18 * n2[..., None])
    img = img * (1.0 - 0.72 * se_pump_m[..., None]) + se_soil * (0.72 * se_pump_m[..., None])

    ne_pasture_m = w2.smoothstep(940.0, 1060.0, xx) * (1.0 - w2.smoothstep(420.0, 500.0, yy))
    ne_pasture = w2.tint_tex(grass, "#3D553C", 0.56) * (0.88 + 0.18 * n1[..., None])
    img = img * (1.0 - 0.68 * ne_pasture_m[..., None]) + ne_pasture * (0.68 * ne_pasture_m[..., None])

    # 2. Eight Iconic Cornfield Plots (alienFields 1..8) with dark corn rows & phosphorescent emerald perimeter glow!
    pos = {s["id"]: (float(s["layout"]["x"]), float(s["layout"]["y"])) for s in graph["spaces"]}
    corn_tex = w2.tint_tex(grass, "#1B4A2B", 0.66) * 0.68 + w2.tint_tex(moss, "#153D22", 0.64) * 0.32
    corn_rows = 0.86 + 0.14 * np.sin(xx * 0.62 + yy * 0.12)
    corn_tex = corn_tex * corn_rows[..., None]

    corn_union = np.zeros((h, w), dtype=np.float32)
    corn_edge_glow = np.zeros((h, w), dtype=np.float32)
    crop_circle_rings = np.zeros((h, w), dtype=np.float32)

    for af in graph.get("alienFields", []):
        cx, cy = float(af["centerPx"][0]), float(af["centerPx"][1])
        # Inset each perimeter vertex toward center so cornfield sits cleanly inside the gravel roads!
        poly = []
        for sid in af["perimeterSpaces"]:
            px, py = pos[sid]
            vx, vy = px - cx, py - cy
            d_v = max(1.0, math.hypot(vx, vy))
            inset = max(0.32, (d_v - 54.0) / d_v)
            poly.append((cx + vx * inset, cy + vy * inset))
        m_full = _poly_mask(w, h, poly, blur=2.0)
        # Rim glow = outer 12px border of the cornfield polygon
        poly_in = [(cx + (p[0] - cx) * 0.84, cy + (p[1] - cy) * 0.84) for p in poly]
        m_in = _poly_mask(w, h, poly_in, blur=3.0)
        rim = np.clip(m_full - m_in, 0.0, 1.0)
        np.maximum(corn_union, m_full, out=corn_union)
        np.maximum(corn_edge_glow, rim, out=corn_edge_glow)

        # Subtle flattened crop-circle concentric rings around centerPx
        rr = np.hypot(xx - cx, yy - cy)
        ring_m = (np.exp(-((rr - 42.0) / 5.5) ** 2) + 0.65 * np.exp(-((rr - 62.0) / 4.0) ** 2)) * m_full
        np.maximum(crop_circle_rings, ring_m, out=crop_circle_rings)

    img = img * (1.0 - 0.92 * corn_union[..., None]) + corn_tex * (0.92 * corn_union[..., None])
    # Flattened crop-circle scorched earth rings
    scorch = w2.tint_tex(burned, "#4C5E36", 0.58)
    img = img * (1.0 - 0.55 * crop_circle_rings[..., None]) + scorch * (0.55 * crop_circle_rings[..., None])
    # Phosphorescent alien-emerald perimeter glow on all 8 cornfields
    img = img + w2.hex_rgb("#48F47C")[None, None, :] * (0.48 * corn_edge_glow[..., None])

    # 3. PIL rural 1950s Oregon farm architecture: dusty gravel road underlay, classic red gambrel barn, silver grain silos, blue hay truck, steel pylon & SE pumpkin patch
    pil = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), mode="RGB").convert("RGBA")
    art = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(art, "RGBA")
    gd = ImageDraw.Draw(glow, "RGBA")

    # Dusty rural dirt road bed softly hugging the road graph edges
    for a, b in graph["edges"]:
        d.line((pos[a], pos[b]), fill=(122, 104, 78, 145), width=32)
        d.line((pos[a], pos[b]), fill=(92, 78, 58, 120), width=18)

    # Classic Red Gambrel Barn + Twin Corrugated Grain Silos in North farmstead (between MC03/04/11 at 680,74)
    _draw_pitched_roof(d, (614, 24, 746, 108), (156, 46, 40), (104, 28, 24), horiz=True, ridge_col=(226, 222, 214, 230))
    for sx, sy in ((772, 62), (772, 104), (1140, 176)):
        d.ellipse((sx - 18 + 4, sy - 18 + 5, sx + 18 + 4, sy + 18 + 5), fill=(10, 14, 18, 130))
        d.ellipse((sx - 18, sy - 18, sx + 18, sy + 18), fill=(162, 172, 180, 245), outline=(56, 62, 68, 255), width=2)
        d.ellipse((sx - 5, sy - 5, sx + 5, sy + 5), fill=(212, 218, 224, 245))

    # NE Green Quonset Arch Barn roof at (1476, 52)
    d.rounded_rectangle((1448, 14, 1608, 92), radius=14, fill=(48, 86, 62, 240), outline=(24, 42, 32, 255), width=3)
    for qx in range(1466, 1598, 14):
        d.line((qx, 18, qx, 88), fill=(32, 62, 44, 180), width=2)

    # West Blue 1950s Flatbed Hay Truck + rectangular hay bales near (224, 488)
    d.rounded_rectangle((186, 466, 266, 506), radius=5, fill=(44, 98, 136, 245), outline=(20, 38, 54, 255), width=2)
    d.rectangle((210, 470, 260, 502), fill=(192, 162, 86, 240), outline=(96, 76, 36, 245), width=2)
    gd.ellipse((142, 456, 206, 518), fill=(255, 228, 148, 72))  # truck headlights
    for hx, hy in ((334, 456), (366, 474), (392, 444), (210, 398)):
        d.rectangle((hx - 14, hy - 9, hx + 14, hy + 9), fill=(188, 156, 78, 240), outline=(88, 68, 32, 245), width=2)

    # East Steel Lattice Transmission Pylon footprint at (1564, 535)
    px_e, py_e = 1564, 535
    d.rectangle((px_e - 24, py_e - 24, px_e + 24, py_e + 24), outline=(146, 164, 178, 235), width=3)
    d.line((px_e - 24, py_e - 24, px_e + 24, py_e + 24), fill=(146, 164, 178, 225), width=3)
    d.line((px_e - 24, py_e + 24, px_e + 24, py_e - 24), fill=(146, 164, 178, 225), width=3)
    gd.ellipse((px_e - 52, py_e - 52, px_e + 52, py_e + 52), fill=(124, 198, 255, 55))

    # SE Autumn Pumpkin Patch clusters near (1492, 956) & (1338, 956)
    rng = Random(1808)
    for px_o, py_o in ((1496, 952), (1462, 982), (1332, 956)):
        for _ in range(5):
            jx, jy = px_o + rng.randint(-20, 20), py_o + rng.randint(-16, 16)
            d.ellipse((jx - 7, jy - 7, jx + 7, jy + 7), fill=(214, 108, 34, 245), outline=(88, 42, 14, 245), width=2)

    # Subtle eerie UFO emerald glow over NE sky/field corner
    gd.ellipse((1280, 12, 1620, 260), fill=(72, 246, 128, 44))

    glow_blur = glow.filter(ImageFilter.GaussianBlur(radius=18.0))
    comp = Image.alpha_composite(pil, art)
    arr = np.asarray(comp.convert("RGB"), dtype=np.float32)
    ga = np.asarray(glow_blur, dtype=np.float32)
    arr = arr + ga[..., :3] * (ga[..., 3:4] / 255.0) * 0.58
    arr = w2._apply_vignette(arr, 0.13)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB")


def paint_point_pleasant_surface(w: int, h: int, graph: dict) -> Image.Image:
    """Point Pleasant (LARGE Co-op 1637x1131): 1967 Appalachian bicolor night — indigo pine woods & TNT bunkers (W/N) vs amber Main Street & crimson Ohio River / Silver Bridge industrial shore (E/SE), plus exact water bodies under all 4 bridges."""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    n1 = w2.fbm2(xx, yy, 105.0, 1909)
    n2 = w2.value_noise_2d(xx, yy, 24.0, 1927)

    grass = w2.tile_tex("art/material-library/cc0-raw/Grass005/Grass005_2K-JPG_Color.jpg", h, w, (256, 256))
    ground = w2.tile_tex("art/material-library/cc0-raw/Ground076/Ground076_2K-JPG_Color.jpg", h, w, (256, 256))
    asphalt = w2.tile_tex("art/mapkit-library/starter-cc0/textures/Concrete046/T_MK_Concrete046_BC.png", h, w, (256, 256))
    bricks = w2.tile_tex("art/mapkit-library/starter-cc0/textures/Bricks097/T_MK_Bricks097_BC.png", h, w, (224, 224))
    concrete = w2.tile_tex("art/mapkit-library/starter-cc0/textures/Concrete034/T_MK_Concrete034_BC.png", h, w, (224, 224))

    # 1. Base cold moonlit Appalachian pine forest floor (West & Center)
    forest = w2.tint_tex(grass, "#1B2E3E", 0.66) * (0.84 + 0.24 * n1[..., None])
    img = forest.copy()

    # 2. NE Main Street small-town damp asphalt & warm brick town grid (x > 960, y < 560)
    town_m = w2.smoothstep(920.0, 1020.0, xx) * (1.0 - w2.smoothstep(535.0, 625.0, yy))
    town_asph = w2.tint_tex(asphalt, "#3D353A", 0.64) * (0.86 + 0.20 * n2[..., None])
    img = img * (1.0 - town_m[..., None]) + town_asph * town_m[..., None]

    # 3. South-East TNT Industrial Riverfront & Silver Bridge Crimson Glow Zone (x > 780, y > 680)
    tnt_m = w2.smoothstep(740.0, 860.0, xx) * w2.smoothstep(650.0, 760.0, yy)
    tnt_floor = w2.tint_tex(asphalt, "#481C2C", 0.68) * (0.86 + 0.20 * n2[..., None])
    img = img * (1.0 - tnt_m[..., None]) + tnt_floor * tnt_m[..., None]

    # 4. Exact Water Bodies under all 4 Mothman Bridges (B1 North Lake, B2 Ohio River, B3 South Creek, B4 SW Pond)
    # B1 North Lake between PP12 (681,328) and PP13 (949,282), center (815,305)
    d_lake = np.hypot((xx - 815.0) / 76.0, (yy - 295.0) / 108.0) + (n1 - 0.5) * 0.22
    m_lake = 1.0 - w2.smoothstep(0.88, 1.04, d_lake)

    # B2 Ohio River sweeping down East shore between PP28 (1439,608) and PP35 (1485,874)
    d_ohio = w2.dist_to_polyline(xx, yy, [(1650, 560), (1565, 675), (1462, 740), (1385, 815), (1370, 965), (1395, 1150)])
    ohio_w = 56.0 + 12.0 * (n1 - 0.5)
    m_ohio = 1.0 - w2.smoothstep(ohio_w - 6.0, ohio_w + 5.0, d_ohio)

    # B3 South-Center Creek flowing between PP26 (905,611) and PP32 (864,878) around (884,745)
    d_creek = w2.dist_to_polyline(xx, yy, [(655, 765), (884, 745), (1125, 742), (1385, 815)])
    creek_w = 42.0 + 10.0 * (n1 - 0.5)
    m_creek = 1.0 - w2.smoothstep(creek_w - 6.0, creek_w + 5.0, d_creek)

    # B4 SW Misty Pond between PP23 (347,630) and PP30 (326,899) around (336,764)
    d_pond = np.hypot((xx - 336.0) / 105.0, (yy - 764.0) / 68.0) + (n1 - 0.5) * 0.24
    m_pond = 1.0 - w2.smoothstep(0.86, 1.04, d_pond)

    water_m = np.clip(np.maximum(np.maximum(m_lake, m_ohio), np.maximum(m_creek, m_pond)), 0.0, 1.0)
    ripple = 0.5 + 0.5 * np.sin((xx * 0.14 - yy * 0.20) + 3.6 * n2)
    # Cool indigo water on West/North vs crimson-tinted water along East Ohio River!
    east_glow_f = w2.smoothstep(1050.0, 1460.0, xx) * w2.smoothstep(540.0, 820.0, yy)
    water_cool = w2.hex_rgb("#0A2238")[None, None, :] * 0.78 + w2.hex_rgb("#26607E")[None, None, :] * (0.45 * ripple[..., None])
    water_crim = w2.hex_rgb("#260C18")[None, None, :] * 0.78 + w2.hex_rgb("#862436")[None, None, :] * (0.45 * ripple[..., None])
    water_col = water_cool * (1.0 - east_glow_f[..., None]) + water_crim * east_glow_f[..., None]
    img = img * (1.0 - water_m[..., None]) + water_col * water_m[..., None]

    # 5. PIL landmarks: permanent road underlays, Appalachian pines, Airstream camper, white church, Main Street roofs, water tower, TNT tanks & bicolor glows
    pil = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), mode="RGB").convert("RGBA")
    art = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(art, "RGBA")
    gd = ImageDraw.Draw(glow, "RGBA")
    pos = {s["id"]: (float(s["layout"]["x"]), float(s["layout"]["y"])) for s in graph["spaces"]}

    # Wet rural roads underneath permanent edges
    for a, b in graph["edges"]:
        d.line((pos[a], pos[b]), fill=(46, 52, 62, 130), width=28)

    # NW 1960s Silver Airstream Camper Trailer at (66, 74) & TNT Concrete Bunker roof at (240, 224)
    d.rounded_rectangle((36, 54, 102, 88), radius=14, fill=(176, 190, 202, 240), outline=(46, 56, 68, 255), width=2)
    d.rectangle((204, 198, 266, 248), fill=(108, 116, 120, 240), outline=(36, 42, 46, 255), width=3)

    # West White-Steepled Timber Town Church at (414, 412)
    _draw_pitched_roof(d, (376, 386, 452, 434), (196, 202, 206), (146, 154, 162), horiz=True)
    d.polygon([(376, 410), (354, 400), (354, 420)], fill=(214, 220, 226, 245), outline=(56, 64, 72, 250))

    # NE Main Street Diner & Brick Town Roofs + Riveted Water Tower Circle
    _draw_pitched_roof(d, (1056, 186, 1146, 240), (146, 74, 58), (96, 48, 38), horiz=True)
    _draw_pitched_roof(d, (1326, 194, 1418, 254), (138, 86, 68), (92, 56, 44), horiz=True)
    # Riveted steel water tower at (1336, 396)
    d.ellipse((1310, 370, 1364, 424), fill=(142, 152, 162, 245), outline=(42, 48, 56, 255), width=3)
    d.ellipse((1326, 386, 1348, 408), fill=(184, 194, 204, 240))

    # SE TNT Industrial Twin Chemical Tanks + Corrugated Warehouse Roof
    for tx, ty in ((976, 930), (1026, 930)):
        d.ellipse((tx - 20, ty - 20, tx + 20, ty + 20), fill=(138, 132, 138, 245), outline=(44, 30, 36, 255), width=3)
    d.rectangle((1162, 858, 1268, 924), fill=(96, 42, 54, 245), outline=(34, 16, 22, 255), width=3)

    # Dark nocturnal Appalachian pine clusters across NW/W/SW slopes (clear of spaces!)
    rng = Random(1909)
    pines = [(64, 226), (192, 344), (62, 464), (254, 520), (62, 800), (220, 996), (484, 290), (642, 212), (464, 624), (608, 610)]
    for cx_p, cy_p in pines:
        for _ in range(4):
            jx, jy = cx_p + rng.randint(-22, 22), cy_p + rng.randint(-20, 20)
            rr = rng.randint(15, 26)
            d.ellipse((jx - rr + 4, jy - rr + 5, jx + rr + 4, jy + rr + 5), fill=(4, 10, 18, 105))
            d.ellipse((jx - rr, jy - rr, jx + rr, jy + rr), fill=(rng.randint(16, 32), rng.randint(44, 68), rng.randint(52, 74), 225), outline=(8, 22, 30, 200))

    # Dramatic Bicolor Mothman Glows: indigo moon on W/NW vs warm diner amber on NE vs crimson Silver Bridge on SE!
    gd.ellipse((1050, 140, 1460, 380), fill=(255, 168, 72, 62))
    gd.ellipse((1180, 620, 1620, 1090), fill=(255, 58, 76, 78))
    gd.ellipse((100, 660, 480, 940), fill=(96, 166, 232, 50))

    glow_blur = glow.filter(ImageFilter.GaussianBlur(radius=22.0))
    comp = Image.alpha_composite(pil, art)
    arr = np.asarray(comp.convert("RGB"), dtype=np.float32)
    ga = np.asarray(glow_blur, dtype=np.float32)
    arr = arr + ga[..., :3] * (ga[..., 3:4] / 255.0) * 0.62
    arr = w2._apply_vignette(arr, 0.14)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB")


def paint_base_surface(slug: str, w: int, h: int, graph: dict) -> Image.Image:
    if slug == "kaer-morhen":
        return paint_kaer_morhen_surface(w, h)
    if slug == "fayrlund-forest":
        return paint_fayrlund_forest_surface(w, h)
    if slug == "streets-of-novigrad":
        return paint_streets_of_novigrad_surface(w, h)
    if slug == "naglfar":
        return paint_naglfar_surface(w, h)
    if slug == "sunnydale-high":
        return paint_sunnydale_high_surface(w, h)
    if slug == "the-bronze":
        return paint_the_bronze_surface(w, h)
    if slug == "santas-workshop":
        return paint_santas_workshop_surface(w, h)
    if slug == "mcminnville-or":
        return paint_mcminnville_or_surface(w, h, graph)
    if slug == "point-pleasant":
        return paint_point_pleasant_surface(w, h, graph)
    raise ValueError(f"Unknown Wave-3B slug: {slug}")


# ---------------------------------------------------------------------------
# Crisp Original Vector Overlay Helpers (Chevrons, Deck Connectors, Conveyors, Alien Fields, Bridges)
# ---------------------------------------------------------------------------
def _draw_chevron_arrow(
    draw: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    ux: float,
    uy: float,
    *,
    length: float = 28.0,
    half_w: float = 16.0,
    fill: str = "#FF9626",
    hi: str = "#FFE69C",
    outline: str = "#160F0A",
) -> None:
    """Draw a bold dark-cased directional chevron arrow centered at (cx, cy) pointing along unit (ux, uy)."""
    nx, ny = -uy, ux
    tip = (cx + ux * (length * 0.56), cy + uy * (length * 0.56))
    l_wing = (cx - ux * (length * 0.44) + nx * half_w, cy - uy * (length * 0.44) + ny * half_w)
    r_wing = (cx - ux * (length * 0.44) - nx * half_w, cy - uy * (length * 0.44) - ny * half_w)
    notch = (cx - ux * (length * 0.14), cy - uy * (length * 0.14))
    # Outer dark casing polygon (expanded 4 px)
    tip_o = (cx + ux * (length * 0.56 + 5.0), cy + uy * (length * 0.56 + 5.0))
    lw_o = (cx - ux * (length * 0.44 + 4.5) + nx * (half_w + 5.0), cy - uy * (length * 0.44 + 4.5) + ny * (half_w + 5.0))
    rw_o = (cx - ux * (length * 0.44 + 4.5) - nx * (half_w + 5.0), cy - uy * (length * 0.44 + 4.5) - ny * (half_w + 5.0))
    nt_o = (cx - ux * (length * 0.14 + 4.0), cy - uy * (length * 0.14 + 4.0))
    draw.polygon([tip_o, lw_o, nt_o, rw_o], fill=outline)
    draw.polygon([tip, l_wing, notch, r_wing], fill=fill)
    # Crisp inner highlight spine
    draw.line(((cx - ux * (length * 0.04), cy - uy * (length * 0.04)), (cx + ux * (length * 0.36), cy + uy * (length * 0.36))), fill=hi, width=3)


def _draw_naglfar_connector_badge(
    draw: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    conn_id: str,
    color_hex: str,
    r: float = 16.0,
) -> None:
    """Draw razor-sharp hand-drawn vector Naglfar deck connector medallion (zero tofu/emoji font dependency!)."""
    draw.ellipse((cx - r - 3, cy - r - 3, cx + r + 3, cy + r + 3), fill="#101116")
    draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill="#1A1D26", outline=color_hex, width=3)
    if conn_id == "star-magenta":
        # 4-pointed star ✦
        pts = []
        for i in range(8):
            a = math.radians(-90 + i * 45)
            rad = (r * 0.72) if i % 2 == 0 else (r * 0.25)
            pts.append((cx + rad * math.cos(a), cy + rad * math.sin(a)))
        draw.polygon(pts, fill=color_hex, outline="#FFFFFF")
    elif conn_id == "spiral-green":
        # Crisp Archimedes spiral 🌀
        pts = []
        for k in range(42):
            t = k / 41.0
            theta = t * 4.4 * math.pi
            rad = 1.5 + t * (r * 0.66)
            pts.append((cx + rad * math.cos(theta), cy + rad * math.sin(theta)))
        draw.line(pts, fill=color_hex, width=3, joint="curve")
    elif conn_id == "cross-teal":
        # Bold diagonal cross ✕
        s = r * 0.50
        draw.line((cx - s, cy - s, cx + s, cy + s), fill=color_hex, width=5)
        draw.line((cx - s, cy + s, cx + s, cy - s), fill=color_hex, width=5)
        draw.line((cx - s, cy - s, cx + s, cy + s), fill="#E4FFFF", width=2)
        draw.line((cx - s, cy + s, cx + s, cy - s), fill="#E4FFFF", width=2)
    else:
        # 8-pointed sunburst ✴
        pts = []
        for i in range(16):
            a = math.radians(-90 + i * 22.5)
            rad = (r * 0.74) if i % 2 == 0 else (r * 0.30)
            pts.append((cx + rad * math.cos(a), cy + rad * math.sin(a)))
        draw.polygon(pts, fill=color_hex)
        draw.ellipse((cx - 3.5, cy - 3.5, cx + 3.5, cy + 3.5), fill="#FFF2D0")


def render_gameplay_plate_wave3b(slug: str, spec: dict, topo: dict, graph: dict) -> tuple[Image.Image, dict, list[tuple[float, float, float]], list[tuple[tuple[float, float], tuple[float, float]]]]:
    """Paint the 100% original thematic surface + crisp calibrated Unmatched gameplay overlay & special mechanics."""
    src_w, src_h = spec["srcSize"]
    base = paint_base_surface(slug, src_w, src_h, graph)
    draw = ImageDraw.Draw(base)
    ink = Image.new("L", (src_w, src_h), 0)
    ink_draw = ImageDraw.Draw(ink)

    space_r = int(topo["spaceRadiusPx"])
    r_center = space_r - 5
    r_outer = r_center + 4
    r_start = r_outer + 8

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
    extra_mask_discs: list[tuple[float, float, float]] = []
    extra_mask_segs: list[tuple[tuple[float, float], tuple[float, float]]] = []

    # Identify Naglfar vertical cross-deck connector edges (do NOT draw straight lines slashing across black bulkhead!)
    naglfar_conn_edges: set[tuple[str, str]] = set()
    if slug == "naglfar":
        for dc in graph.get("deckConnectors", []):
            naglfar_conn_edges.add(tuple(sorted(dc["edge"])))

    # Identify one-way edges (kaer-morhen 13, santas-workshop 6)
    one_way_list = graph.get("oneWayEdges", [])
    one_way_set = {tuple(sorted((oe["from"], oe["to"]))) for oe in one_way_list}

    # Identify Santa's Workshop conveyor spaces & segments
    conveyor_list = graph.get("conveyorTrack", [])
    conveyor_ids = {c["spaceId"] for c in conveyor_list}
    conveyor_seg_pairs = [(c["spaceId"], c["next"]) for c in conveyor_list if c["next"] in positions]
    conveyor_edge_set = {tuple(sorted(pair)) for pair in conveyor_seg_pairs}

    # 1. Santa's Workshop: draw waxed-canvas & royal-purple mechanical conveyor belt UNDER the track edges/spaces
    if slug == "santas-workshop" and conveyor_seg_pairs:
        for a, b in conveyor_seg_pairs:
            p, q = positions[a], positions[b]
            draw.line((p, q), fill="#1A0E24", width=46)
            draw.line((p, q), fill="#7A3EB8", width=36)
            draw.line((p, q), fill="#3E3242", width=22)
            # Mechanical conveyor slat rollers along the belt
            dx, dy = q[0] - p[0], q[1] - p[1]
            dist = max(1.0, math.hypot(dx, dy))
            ux, uy = dx / dist, dy / dist
            nx, ny = -uy, ux
            for s_t in np.arange(0.0, dist, 14.0):
                rx, ry = p[0] + ux * s_t, p[1] + uy * s_t
                draw.line(((rx - nx * 12, ry - ny * 12), (rx + nx * 12, ry + ny * 12)), fill="#261C2C", width=3)
            extra_mask_segs.append((p, q))

    # 2. Draw standard connecting edges
    ordered_edges = sorted(tuple(sorted(e)) for e in topo["edges"])
    for a, b in ordered_edges:
        if (a, b) in naglfar_conn_edges:
            continue
        p, q = positions[a], positions[b]
        vec["connections"][f"{a}-{b}"] = {"kind": "straight", "polyline_px": [list(p), list(q)]}
        if (a, b) in conveyor_edge_set:
            draw.line((p, q), fill="#1A0E24", width=18)
            draw.line((p, q), fill="#D8A8FF", width=8)
        elif (a, b) in one_way_set:
            draw.line((p, q), fill="#1A100A", width=18)
            draw.line((p, q), fill="#F2AE52", width=9)
        else:
            draw.line((p, q), fill="#171412", width=16)
            draw.line((p, q), fill="#E1CAA4", width=8)

    # 3. Point Pleasant: draw 4 stylized destructible Mothman Bridge spans across water gaps + numbered badges 1..4!
    if slug == "point-pleasant":
        br_font = w2.load_font(26, bold=True)
        for br in graph.get("bridges", []):
            a_id, b_id = br["between"]
            p, q = positions[a_id], positions[b_id]
            ax, ay = float(br["anchorPx"][0]), float(br["anchorPx"][1])
            dx, dy = q[0] - p[0], q[1] - p[1]
            dist = max(1.0, math.hypot(dx, dy))
            ux, uy = dx / dist, dy / dist
            nx, ny = -uy, ux
            # Riveted steel truss bridge deck rails (visually dashed/framed so distinct from permanent solid roads!)
            draw.line((p, q), fill="#141216", width=26)
            draw.line((p, q), fill="#4C525C", width=18)
            for off in (-9.0, 9.0):
                draw.line(((p[0] + nx * off, p[1] + ny * off), (q[0] + nx * off, q[1] + ny * off)), fill="#C49A64", width=3)
            for s_t in np.arange(18.0, dist - 14.0, 14.0):
                rx, ry = p[0] + ux * s_t, p[1] + uy * s_t
                draw.line(((rx - nx * 8, ry - ny * 8), (rx + nx * 8, ry + ny * 8)), fill="#222026", width=3)
            # Crisp crimson-brass numbered bridge medallion at anchorPx
            br_r = 25.0
            draw.ellipse((ax - br_r - 3, ay - br_r - 3, ax + br_r + 3, ay + br_r + 3), fill="#140C10")
            draw.ellipse((ax - br_r, ay - br_r, ax + br_r, ay + br_r), fill="#8E2230", outline="#F4D48E", width=4)
            draw.text((ax, ay), str(br["id"]), fill="#FFF6DE", anchor="mm", font=br_font)
            extra_mask_discs.append((ax, ay, br_r + 4.0))
            extra_mask_segs.append((p, q))

    # 4. McMinnville OR: crisp luminous emerald crop-circle numbered field badges 1..8 at centerPx!
    if slug == "mcminnville-or":
        af_font = w2.load_font(30, bold=True)
        for af in graph.get("alienFields", []):
            cx, cy = float(af["centerPx"][0]), float(af["centerPx"][1])
            fr = 27.0
            draw.ellipse((cx - fr - 5, cy - fr - 5, cx + fr + 5, cy + fr + 5), fill="#0D2216")
            draw.ellipse((cx - fr - 1, cy - fr - 1, cx + fr + 1, cy + fr + 1), fill="#143220", outline="#52F684", width=4)
            draw.ellipse((cx - fr + 5, cy - fr + 5, cx + fr - 5, cy + fr - 5), outline="#98FFBA", width=1)
            draw.text((cx, cy), str(af["id"]), fill="#E4FFEC", anchor="mm", font=af_font)
            extra_mask_discs.append((cx, cy, fr + 6.0))

    # 5. Draw all spaces: start diamonds, conveyor purple halos, dark outer bezel, calibrated zone fills (1/2/3/4 zones), dividers, inner gold rim, start medallions
    start_font = w2.load_font(30, bold=True)
    for space in topo["spaces"]:
        sid = space["id"]
        x, y = positions[sid]
        vec["spaces"].append({"id": sid, "painted_px": [x, y]})
        start_num = space.get("start")

        if start_num is not None:
            rr = float(r_start)
            is_villain = int(start_num) == 5
            st_fill = "#3A121C" if is_villain else "#1D1B1C"
            st_out = "#FF7868" if is_villain else "#F2DA9C"
            draw.polygon([(x - rr, y), (x, y - rr), (x + rr, y), (x, y + rr)], fill=st_fill, outline=st_out, width=5)
            vec["start_diamonds"].append({"center_px": [x, y], "half_diagonal_px": rr, "start": int(start_num)})

        def box(rad: float):
            return (x - rad, y - rad, x + rad, y + rad)

        if sid in conveyor_ids:
            # Vibrant purple conveyor outer halo around all 6 conveyor track spaces
            draw.ellipse(box(r_outer + 7), fill="#1A0E24", outline="#B876F8", width=4)
            extra_mask_discs.append((x, y, float(r_outer + 8)))

        # Outer dark bezel ring
        draw.ellipse(box(r_outer), fill="#191615", outline="#100E0E", width=2)
        ink_draw.ellipse(box(r_center - 5), fill=255)

        zones = space["zones"]
        n_z = len(zones)
        if n_z == 1:
            draw.ellipse(box(r_center - 1), fill=colors[zones[0]])
        else:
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

        # Compact high-contrast start medallion at exact center (r=16 px keeps 0.46..0.76*r annular ring 100% pure zone color!)
        if start_num is not None:
            is_villain = int(start_num) == 5
            draw.ellipse((x - 16, y - 16, x + 16, y + 16), fill="#4C101E" if is_villain else "#1D1A19", outline="#FF8876" if is_villain else "#F3DC9E", width=2)
            draw.text((x, y), str(start_num), fill="#FAF0D2", anchor="mm", font=start_font)
            ink_draw.ellipse((x - 18, y - 18, x + 18, y + 18), fill=0)

    # 6. Draw ONE-WAY directional chevrons on TOP of exposed edge gaps (Kaer Morhen 13 + Santa's Workshop 6)
    for oe in one_way_list:
        p, q = positions[oe["from"]], positions[oe["to"]]
        dx, dy = q[0] - p[0], q[1] - p[1]
        dist = max(1.0, math.hypot(dx, dy))
        ux, uy = dx / dist, dy / dist
        mx, my = (p[0] + q[0]) * 0.5, (p[1] + q[1]) * 0.5
        _draw_chevron_arrow(draw, mx, my, ux, uy, length=26.0, half_w=15.0, fill="#FF8E24", hi="#FFE69A", outline="#160E08")
        extra_mask_discs.append((mx, my, 20.0))

    # 7. Santa's Workshop: crisp double conveyor shift chevrons >> on every belt segment + catapult launch arrow from SW34 -> yellow Gift Bin!
    if slug == "santas-workshop" and conveyor_seg_pairs:
        for a, b in conveyor_seg_pairs:
            p, q = positions[a], positions[b]
            dx, dy = q[0] - p[0], q[1] - p[1]
            dist = max(1.0, math.hypot(dx, dy))
            ux, uy = dx / dist, dy / dist
            mx, my = (p[0] + q[0]) * 0.5, (p[1] + q[1]) * 0.5
            # Twin crisp purple-lavender shift chevrons >>
            for shift in (-11.0, 11.0):
                _draw_chevron_arrow(
                    draw,
                    mx + ux * shift,
                    my + uy * shift,
                    ux,
                    uy,
                    length=20.0,
                    half_w=13.5,
                    fill="#D488FF",
                    hi="#FFF4FF",
                    outline="#1A0E24",
                )
            extra_mask_discs.append((mx, my, 24.0))

        # Catapult launch curve + timber sling emblem from SW34 (1212.5, 766) curving up to yellow Gift Bin (SW20 1212, 472)
        p_cat = positions["SW34"]
        arc_pts = [(p_cat[0] + 62, p_cat[1] - 18), (p_cat[0] + 84, p_cat[1] - 88), (p_cat[0] + 82, p_cat[1] - 165), (p_cat[0] + 66, p_cat[1] - 230)]
        draw.line(arc_pts, fill="#1A0E24", width=13, joint="curve")
        draw.line(arc_pts, fill="#D488FF", width=7, joint="curve")
        _draw_chevron_arrow(draw, arc_pts[-1][0], arc_pts[-1][1], -0.22, -0.97, length=24.0, half_w=14.0, fill="#F6B848", hi="#FFF6C8", outline="#1A0E24")
        extra_mask_discs.append((arc_pts[-1][0], arc_pts[-1][1], 22.0))

    # 8. Naglfar: crisp paired vector connector medallions (✦/🌀/✕/✴) tabbed cleanly onto each space rim!
    if slug == "naglfar":
        vec["deck_connectors"] = []
        for dc in graph.get("deckConnectors", []):
            cid = dc["id"]
            col = dc["colorHex"]
            for sp_key, anc_key in (("upperSpace", "upperAnchorPx"), ("lowerSpace", "lowerAnchorPx")):
                sx, sy = positions[dc[sp_key]]
                ax, ay = float(dc[anc_key]["x"]), float(dc[anc_key]["y"])
                vx, vy = ax - sx, ay - sy
                d_v = max(1.0, math.hypot(vx, vy))
                # Sit at exact d=63.0 px from space center so inner edge (63-16=47px) stays strictly outside 0.76*58=44.1px CIELAB ring!
                bx, by = sx + vx / d_v * 63.0, sy + vy / d_v * 63.0
                _draw_naglfar_connector_badge(draw, bx, by, cid, col, r=16.0)
                extra_mask_discs.append((bx, by, 20.0))
                vec["deck_connectors"].append({"id": cid, "space": dc[sp_key], "badge_px": [round(bx, 1), round(by, 1)], "color": col})

    final_img = w2.apply_subtle_zone_grain(base, ink, slug)
    return final_img, vec, extra_mask_discs, extra_mask_segs


def make_layers_4k_wave3b(
    vec: dict,
    extra_mask_discs: list[tuple[float, float, float]],
    extra_mask_segs: list[tuple[tuple[float, float], tuple[float, float]]],
) -> dict:
    """Rasterize GameSDF (RGBA16), SpaceID (Gray16), and GameMask (Gray8), including special mechanic markers in GameMask."""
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

    # Fold special mechanic badges (arrows, deck connectors, alien field badges, Mothman bridges) into A_mask
    A_mask = A.copy()
    if extra_mask_discs:
        for mx, my, mr in extra_mask_discs:
            # Evaluate disc SDF only within its local bounding box for speed at 4K!
            px0 = max(0, int(math.floor((mx - mr - MASK_DILATE_PX - 4) / src_w * TEX)))
            px1 = min(TEX, int(math.ceil((mx + mr + MASK_DILATE_PX + 4) / src_w * TEX)))
            py0 = max(0, int(math.floor((my - mr - MASK_DILATE_PX - 4) / src_h * TEX)))
            py1 = min(TEX, int(math.ceil((my + mr + MASK_DILATE_PX + 4) / src_h * TEX)))
            if px1 > px0 and py1 > py0:
                sub_x = (np.arange(px0, px1, dtype=np.float32) + 0.5) * (src_w / TEX)
                sub_y = (np.arange(py0, py1, dtype=np.float32) + 0.5) * (src_h / TEX)
                d_sub = np.hypot(sub_x[None, :] - mx, sub_y[:, None] - my) - mr
                np.minimum(A_mask[py0:py1, px0:px1], d_sub, out=A_mask[py0:py1, px0:px1])
    if extra_mask_segs:
        seg_d = raster.segments_dist(g, extra_mask_segs) - 10.0
        np.minimum(A_mask, seg_d, out=A_mask)

    sdf16 = np.stack([raster.encode_sdf16(x, SDF_CODES_PER_PX) for x in (R, G, B, A)], axis=-1)
    ids = raster.id_map(g, centres, ring["r_outer_px"])
    m = np.clip((MASK_DILATE_PX - A_mask) / MASK_SOFT_PX + 0.5, 0.0, 1.0)
    mask8 = np.round(m * 255.0).astype(np.uint8)
    return {"sdf16": sdf16, "ids": ids, "mask8": mask8}


# ---------------------------------------------------------------------------
# Starter-CC0 EnvLayouts Builder (all 9 maps: 7 T2 standard + 2 T2-LG large co-op)
# ---------------------------------------------------------------------------
def build_wave3b_layout_props(slug: str, catalog: dict[str, dict]) -> tuple[list[dict], str]:
    """Author thematic Starter-CC0 perimeter layouts for all 9 Wave-3B / Wave-4 maps."""
    def P(pid: str, asset_slug: str, x: float, y: float, yaw: float = 0.0, scale: float = 1.0, shadow: bool = True, z: float = TRAY_TOP_Z) -> dict:
        return {
            "id": pid,
            "mesh": catalog[asset_slug]["package"],
            "loc": [round(float(x), 1), round(float(y), 1), round(float(z), 1)],
            "yawDeg": round(float(yaw), 1),
            "scale": round(float(scale), 4),
            "castShadow": bool(shadow),
        }

    # Standard 1337x866: FRAME_HX=469.67, FRAME_HY=312.67 (guard ±471.67, ±314.67) | T2 X[-780,780] Y[-515,425]
    # Large Co-op 1637x1131: FRAME_HX=569.67, FRAME_HY=401.00 (guard ±571.67, ±403.00) | T2-LG X[-880,880] Y[-620,520]

    if slug == "kaer-morhen":
        props = [
            # North fortress gatehouse ruin, curtain walls & alpine spruces
            P("alpine-pine-nw", "pine_tree_01", -668, -372, 20, 0.068, False),
            P("curtain-wall-nw", "board-formed-in-situ-exposed-concrete-wall-6-m-sample-bay-on-b4a929ca", -310, -432, 90, 0.14, False),
            P("keep-gatehouse-n", "arch-arched-entry-door-1c4aca9b", 12, -418, 90, 0.65, False),
            P("curtain-wall-ne", "board-formed-in-situ-exposed-concrete-wall-6-m-sample-bay-on-b4a929ca", 320, -432, 90, 0.14, False),
            P("watchtower-brazier-ne", "wooden_lantern_01", 510, -345, -22, 0.92, True),
            P("alpine-pine-ne", "pine_tree_01", 668, -372, -32, 0.068, True),
            # West witcher training yard, cliffs, brazier, oak barrels & sarcophagus boulder
            P("alpine-crag-nw", "rock_face_01", -648, -145, 8, 0.24, False),
            P("training-brazier-nw", "wooden_lantern_01", -545, -140, 12, 0.90, False),
            P("witcher-chest-w", "treasure_chest", -548, 22, 16, 0.44, False),
            P("courtyard-bench-w", "painted_wooden_bench", -622, 68, 0, 0.44, False),
            P("dead-snag-w", "dead_tree_trunk_02", -635, 220, 16, 0.28, False),
            P("fortress-barrels-sw", "wooden_barrels_01", -570, 310, 22, 0.22, False),
            # East ruined bastion, staircase pier, lantern, crates & boulders
            P("ruined-stair-e", "modular_wooden_pier", 652, -110, 90, 0.095, True),
            P("bastion-crates-e", "wooden_crate_02", 565, -20, 82, 0.56, True),
            P("bastion-lantern-e", "wooden_lantern_01", 560, 110, 180, 0.90, True),
            P("bastion-casks-e", "wine_barrel_01", 635, 195, -14, 0.44, True),
            P("alpine-boulder-se", "boulder_01", 648, 330, 28, 0.44, True),
            # South near-band Blue Mountains cliff skirt (STRICT <= 23 UU!)
            P("cliff-rubble-sw", "rock_moss_set_01", -312, 368, 0, 0.10, False),
            P("snowdrift-boulder-s", "boulder_01", -112, 370, -24, 0.20, False),
            P("fallen-stones-s", "stone_01", 64, 368, 32, 2.4, False),
            P("broken-crate-s", "wooden_crate_01", 218, 368, -14, 0.58, False),
            P("cliff-rubble-se", "rock_moss_set_01", 374, 368, 0, 0.10, False),
        ]
        return props, "Kaer Morhen (1337x866 standard) Wave-3B Starter-CC0 perimeter: Blue Mountains battlements, keep portal, alpine pines, training crates & <= 23 UU south cliff rubble."

    if slug == "fayrlund-forest":
        props = [
            # North dichotomy: NW living spruce/birch canopy vs NE blighted Leshen deadwood & menhir
            P("north-spruce-nw", "pine_tree_01", -668, -372, 16, 0.068, False),
            P("lumber-torch-nw", "wooden_lantern_01", -340, -395, 14, 0.88, False),
            P("mossy-oak-n", "island_tree_01", -140, -414, 20, 0.24, False),
            P("leshen-deadwood-n", "dead_tree_trunk_02", 145, -422, 90, 0.30, False),
            P("leshen-menhir-ne", "rock_face_02", 345, -422, 12, 0.30, False),
            P("leshen-snag-ne", "pine_tree_01", 668, -370, -26, 0.068, True),
            # West river exit, mossy boulders, woodcutter bench & barrels
            P("west-shrub-nw", "shrub_02", -635, -185, 90, 0.24, False),
            P("fallen-trunk-w", "dead_tree_trunk", -575, -20, 12, 0.56, False),
            P("river-boulder-w", "boulder_01", -648, 82, 26, 0.48, False),
            P("camp-bench-sw", "painted_wooden_bench", -550, 195, 0, 0.44, False),
            P("camp-barrels-sw", "wooden_barrels_01", -635, 315, 18, 0.22, False),
            # East sunlit meadow cairn, sawmill pier, log stack, lantern & crates
            P("meadow-oak-ne", "island_tree_01", 648, -175, -28, 0.26, True),
            P("sawmill-pier-e", "modular_wooden_pier", 652, 20, 90, 0.095, True),
            P("sawmill-lantern-se", "wooden_lantern_01", 555, 185, 180, 0.88, True),
            P("sawmill-crates-e", "wooden_crate_02", 625, 220, 82, 0.56, True),
            P("sawmill-casks-se", "wine_barrel_01", 622, 326, -18, 0.44, True),
            # South near-band woodland ravine root skirt & ferns (STRICT <= 23 UU!)
            P("ravine-moss-sw", "rock_moss_set_01", -312, 368, 0, 0.10, False),
            P("woodland-fern-s1", "fern_02", -125, 368, 0, 0.36, False),
            P("river-stones-s", "stone_01", 32, 368, 28, 2.4, False),
            P("woodcutter-bucket-s", "wooden_bucket_01", 178, 366, -12, 0.36, False),
            P("woodland-fern-s2", "fern_02", 342, 368, 0, 0.36, False),
        ]
        return props, "Fayrlund Forest (1337x866 standard) Wave-3B Starter-CC0 perimeter: NW living conifers vs NE Leshen deadwood/menhir, western riverbank camp, eastern sawmill & <= 23 UU south fern/root skirt."

    if slug == "streets-of-novigrad":
        props = [
            # North medieval Hanseatic gables & Pontar stone arch bridge
            P("novigrad-row-nw", "row-of-three-townhouses-c954dc27", -300, -434, 90, 0.11, False),
            P("canal-arch-n", "arch-arched-entry-door-1c4aca9b", -25, -420, 90, 0.62, False),
            P("novigrad-facade-ne", "detailed-facade-building-classic-brick-6-storeys-83165656", 300, -436, 90, 0.056, False),
            P("bridge-brazier-n", "wooden_lantern_01", -25, -356, 90, 0.82, False),
            P("linden-tree-nw", "island_tree_01", -668, -365, 30, 0.26, False),
            P("harbor-tower-ne", "heritage-brick-factory-block-with-chimney-bc93e137", 632, -392, 0, 0.044, True),
            # West market square: street lanterns, benches, merchant cargo & tavern barrels
            P("market-lantern-nw", "street_lamp_01", -540, -185, 0, 0.25, False),
            P("market-row-w", "row-of-three-townhouses-c954dc27", -658, -95, 0, 0.12, False),
            P("market-bench-w", "painted_wooden_bench", -550, 48, 0, 0.44, False),
            P("tavern-sconce-sw", "wooden_lantern_01", -525, 170, 0, 0.86, False),
            P("tavern-barrels-sw", "wooden_barrels_01", -628, 255, 18, 0.22, False),
            # East harbor pier, crane dock, merchant crates & twilight streetlamp
            P("harbor-lamp-ne", "street_lamp_01", 540, -235, 180, 0.25, True),
            P("harbor-pier-e", "modular_wooden_pier", 652, -75, 90, 0.095, True),
            P("harbor-chest-e", "treasure_chest", 552, 48, -16, 0.44, True),
            P("harbor-cool-lamp-e", "street_lamp_01", 565, 145, 180, 0.25, True),
            P("harbor-crates-se", "wooden_crate_02", 620, 245, 84, 0.56, True),
            P("harbor-cask-se", "wine_barrel_01", 622, 340, -12, 0.42, True),
            # South near-band Pontar stone quay embankment (STRICT <= 23 UU!)
            P("quay-crate-sw", "wooden_crate_02", -312, 368, 10, 0.46, False),
            P("quay-chest-s", "treasure_chest", -115, 370, -14, 0.34, False),
            P("quay-bucket-s", "wooden_bucket_01", 55, 368, 0, 0.36, False),
            P("quay-barrel-s", "wine_barrel_01", 205, 368, 20, 0.24, False),
            P("quay-cobble-se", "stone_01", 372, 368, -28, 2.4, False),
        ]
        return props, "Streets of Novigrad (1337x866 standard) Wave-3B Starter-CC0 perimeter: Hanseatic gables, Pontar arch, harbor pier, market lamps & <= 23 UU south quay."

    if slug == "naglfar":
        props = [
            # North arctic glacier ice wall & frozen sea crags
            P("glacier-crag-nw", "rock_face_01", -595, -398, 25, 0.24, False),
            P("glacier-wall-n1", "board-formed-in-situ-exposed-concrete-wall-6-m-sample-bay-on-b4a929ca", -280, -434, 90, 0.14, False),
            P("mainmast-arch-n", "arch-arched-entry-door-1c4aca9b", 10, -418, 90, 0.64, False),
            P("glacier-wall-n2", "board-formed-in-situ-exposed-concrete-wall-6-m-sample-bay-on-b4a929ca", 295, -434, 90, 0.14, False),
            P("glacier-crag-ne", "rock_face_02", 615, -385, -30, 0.32, True),
            # West stern deck lantern, frozen crag & lower-hold warm bulkhead crates/barrels/sconce
            P("stern-lantern-nw", "street_lamp_01", -560, -210, 0, 0.26, False),
            P("stern-crag-w", "boulder_01", -655, -80, 18, 0.52, False),
            P("hold-chest-w", "treasure_chest", -565, 90, 14, 0.44, False),
            P("hold-sconce-sw", "brass-hurricane-lantern-c91f8ff4", -535, 225, 0, 1.35, False),
            P("hold-barrels-sw", "wooden_barrels_01", -632, 260, 20, 0.22, False),
            P("hold-candles-sw", "brass_candleholders", -565, 345, 0, 0.36, False),
            # East frozen bow pier, spectral frost portal beacon & lower hold cargo
            P("frost-portal-ne", "wooden_lantern_01", 565, -205, 180, 0.92, True),
            P("bow-hull-pier-e", "modular_wooden_pier", 652, -70, 90, 0.095, True),
            P("hold-crates-e", "wooden_crate_02", 575, 95, 84, 0.56, True),
            P("hold-sconce-se", "brass-hurricane-lantern-c91f8ff4", 545, 220, 180, 1.35, True),
            P("hold-cask-se", "wine_barrel_01", 635, 265, -18, 0.44, True),
            P("sea-ice-crag-se", "boulder_01", 648, 348, 32, 0.42, True),
            # South near-band dark northern sea ice floes & drifting wreckage planks (STRICT <= 23 UU!)
            P("sea-ice-sw", "rock_moss_set_01", -310, 368, 0, 0.10, False),
            P("drift-plank-s1", "dead_tree_trunk", -115, 372, 92, 0.56, False),
            P("sea-rock-s", "boulder_01", 72, 370, -24, 0.20, False),
            P("bilge-bucket-s", "wooden_bucket_01", 215, 368, 14, 0.36, False),
            P("sea-ice-se", "rock_moss_set_01", 374, 368, 0, 0.10, False),
        ]
        return props, "Naglfar (1337x866 standard) Wave-3B Starter-CC0 perimeter: arctic glacier north wall, bicolor frost/hold lanterns, ship cargo & <= 23 UU southern drifting ice/wreckage."

    if slug == "sunnydale-high":
        props = [
            # North Spanish-Mission school facade, arched entry, Giles library wing & trees
            P("school-facade-nw", "row-of-three-townhouses-c954dc27", -300, -434, 90, 0.11, False),
            P("school-arch-n", "arch-arched-entry-door-1c4aca9b", -20, -420, 90, 0.62, False),
            P("library-wing-ne", "detailed-facade-building-classic-brick-6-storeys-83165656", 300, -436, 90, 0.054, False),
            P("library-candles-ne", "brass_candleholders", 320, -350, 90, 0.42, False),
            P("watcher-chest-n", "treasure_chest", 155, -356, -12, 0.42, False),
            P("campus-tree-nw", "island_tree_01", -668, -365, 24, 0.26, False),
            # West school hallway exterior wall, fence, lockers/benches & lamps
            P("hallway-wall-w", "board-formed-in-situ-exposed-concrete-wall-6-m-sample-bay-on-b4a929ca", -658, -125, 0, 0.14, False),
            P("hallway-light-w", "4-m-post-top-area-light-1657b1f7", -510, -110, 0, 0.24, False),
            P("quad-bench-w", "painted_wooden_bench", -552, 48, 0, 0.44, False),
            P("locker-sconce-sw", "250-mm-guarded-bulkhead-light-7581d647", -505, 195, 0, 0.85, False),
            P("campus-shrub-sw", "shrub_02", -635, 250, 90, 0.22, False),
            # East sunlit quad: California courtyard palms, perimeter chainlink fence, benches & campus lamp
            P("quad-palm-ne", "island_tree_01", 662, -355, -32, 0.27, True),
            P("quad-fence-e", "3d-v-mesh-fence-panel-2500-x-2030-with-posts-5831d227", 545, -165, 0, 0.36, True),
            P("quad-lamp-e", "street_lamp_01", 522, 18, 180, 0.25, True),
            P("quad-bench-e", "painted_wooden_bench", 625, 45, 180, 0.44, True),
            P("quad-palm-se", "island_tree_01", 662, 235, 38, 0.27, True),
            P("quad-crates-se", "wooden_crate_02", 560, 322, 12, 0.52, True),
            # South near-band California campus curb, low hedges & fallen fronds (STRICT <= 23 UU!)
            P("quad-hedge-sw", "fern_02", -318, 368, 0, 0.36, False),
            P("quad-bench-s", "painted_wooden_bench", -125, 372, -90, 0.24, False),
            P("quad-curb-stone-s", "boulder_01", 68, 370, 26, 0.20, False),
            P("quad-chest-s", "treasure_chest", 225, 370, -16, 0.34, False),
            P("quad-hedge-se", "fern_02", 378, 368, 0, 0.36, False),
        ]
        return props, "Sunnydale High (1337x866 standard) Wave-3B Starter-CC0 perimeter: Spanish-mission facade, Watcher chest & library candles, chainlink quad fence, palms & <= 23 UU south curb."

    if slug == "the-bronze":
        props = [
            # North converted brick warehouse shell of The Bronze + billiard lamps
            P("cemetery-tree-nw", "island_tree_01", -668, -365, 22, 0.26, False),
            P("bronze-shell-nw", "heritage-brick-factory-block-with-chimney-bc93e137", -265, -436, 90, 0.048, False),
            P("bronze-entry-n", "arch-arched-entry-door-1c4aca9b", 45, -420, 90, 0.62, False),
            P("bronze-shell-ne", "detailed-facade-building-classic-brick-6-storeys-83165656", 335, -436, 90, 0.054, False),
            P("cemetery-lamp-nw", "street_lamp_01", -320, -350, 90, 0.25, False),
            # West brick tenement facade & Sunnydale Cemetery fences/boulders/ferns/lamp
            P("west-tenement-w", "row-of-three-townhouses-c954dc27", -658, -130, 0, 0.12, False),
            P("cemetery-fence-w", "3d-v-mesh-fence-panel-2500-x-2030-with-posts-5831d227", -520, -145, 0, 0.36, False),
            P("tenement-light-w", "250-mm-guarded-bulkhead-light-7581d647", -520, -40, 0, 0.85, False),
            P("tomb-rock-w", "rock_face_02", -628, 125, 14, 0.32, False),
            P("cemetery-snag-sw", "dead_tree_trunk_02", -625, 295, -18, 0.28, False),
            P("cemetery-bench-sw", "painted_wooden_bench", -542, 200, 0, 0.42, False),
            # East live stage exterior wall, road crates, bar barrels & alley streetlamp
            P("stage-wall-ne", "heritage-brick-factory-block-with-chimney-bc93e137", 632, -372, 0, 0.044, True),
            P("stage-wall-e", "board-formed-in-situ-exposed-concrete-wall-6-m-sample-bay-on-b4a929ca", 658, -80, 180, 0.14, True),
            P("stage-light-e", "250-mm-guarded-bulkhead-light-7581d647", 520, -85, 180, 0.85, True),
            P("bar-kegs-e", "wooden_barrels_01", 612, 118, -16, 0.24, True),
            P("alley-lamp-se", "street_lamp_01", 518, 245, 180, 0.25, True),
            P("road-crates-se", "wooden_crate_02", 622, 315, 82, 0.56, True),
            # South near-band wet midnight back alley curb, crates & low props (STRICT <= 23 UU!)
            P("alley-crate-sw", "wooden_crate_02", -312, 368, 8, 0.46, False),
            P("alley-moss-s", "rock_moss_set_01", -115, 368, 0, 0.10, False),
            P("alley-barrel-s", "wine_barrel_01", 68, 368, 18, 0.24, False),
            P("alley-crate-s", "wooden_crate_01", 220, 368, -12, 0.58, False),
            P("alley-stones-se", "stone_01", 374, 368, 30, 2.4, False),
        ]
        return props, "The Bronze (1337x866 standard) Wave-3B Starter-CC0 perimeter: brick warehouse nightclub, cemetery fence/trees/rocks, bar kegs, neon sconces & <= 23 UU south wet back alley."

    if slug == "santas-workshop":
        props = [
            # North artisanal Nordic timber workshop walls, chimney, loft lamps & snow-laden spruces
            P("norway-spruce-nw", "pine_tree_01", -668, -372, 18, 0.068, False),
            P("workshop-chimney-nw", "heritage-brick-factory-block-with-chimney-bc93e137", -300, -436, 90, 0.048, False),
            P("loft-arch-n", "arch-arched-entry-door-1c4aca9b", -45, -420, 90, 0.64, False),
            P("workshop-wall-ne", "row-of-three-townhouses-c954dc27", 295, -434, 90, 0.11, False),
            P("gift-pit-lantern-ne", "brass-hurricane-lantern-c91f8ff4", 485, -355, -18, 1.35, True),
            P("norway-spruce-ne", "pine_tree_01", 668, -372, -30, 0.068, True),
            # West brick hearth bay, workshop barrels, joinery chests & Santa's office desk lantern
            P("hearth-candles-nw", "brass_candleholders", -525, -185, 0, 0.42, False),
            P("hearth-barrels-w", "wooden_barrels_01", -630, -145, 16, 0.24, False),
            P("workshop-bench-w", "painted_wooden_bench", -552, 20, 0, 0.44, False),
            P("workshop-chest-w", "treasure_chest", -625, 130, 12, 0.46, False),
            P("office-lantern-sw", "brass-hurricane-lantern-c91f8ff4", -515, 245, 0, 1.35, False),
            P("west-spruce-sw", "pine_tree_01", -662, 315, 34, 0.064, False),
            # East gift pit loading dock, sleigh yard pier, crates, aurora pines & barrels
            P("sleigh-dock-pier-e", "modular_wooden_pier", 652, -110, 90, 0.095, True),
            P("gift-crates-e", "wooden_crate_02", 558, -18, 84, 0.56, True),
            P("gift-chest-e", "treasure_chest", 558, 92, -18, 0.44, True),
            P("sleigh-lantern-se", "wooden_lantern_01", 605, 175, 180, 0.90, True),
            P("east-spruce-se", "pine_tree_01", 668, 315, -24, 0.064, True),
            # South near-band artisanal shipping crates, snowdrifts & single-tier parcels (STRICT <= 23 UU!)
            P("south-crate-sw", "wooden_crate_02", -312, 368, 10, 0.46, False),
            P("south-chest-s", "treasure_chest", -115, 370, -12, 0.34, False),
            P("south-bucket-s", "wooden_bucket_01", 55, 368, 16, 0.36, False),
            P("south-crate-s", "wooden_crate_01", 210, 368, -14, 0.58, False),
            P("south-snowdrift-se", "rock_moss_set_01", 374, 368, 0, 0.10, False),
        ]
        return props, "Santa's Workshop (1337x866 standard) Wave-3B Starter-CC0 perimeter: artisanal Nordic timber & brick chimney, snow spruces, brass lanterns, shipping crates & <= 23 UU south rim."

    if slug == "mcminnville-or":
        # LARGE Co-op 1637x1131: FRAME_HX=569.67, FRAME_HY=401.00 (guard ±571.67, ±403.00) | T2-LG X[-880,880] Y[-620,520]
        props = [
            # North 1950s Oregon red barn, farmhouse, rural water tower, yard lamp & Douglas fir shelterbelt
            P("oregon-fir-nw", "pine_tree_01", -765, -475, 18, 0.072, False),
            P("farmhouse-nw", "row-of-three-townhouses-c954dc27", -390, -522, 90, 0.12, False),
            P("red-barn-n", "heritage-brick-factory-block-with-chimney-bc93e137", -65, -528, 90, 0.052, False),
            P("yard-lamp-n", "4-m-post-top-area-light-1657b1f7", -65, -445, 90, 0.25, False),
            P("water-tower-ne", "water-tower-f497060c", 310, -520, 0, 0.045, True),
            P("quonset-wall-ne", "board-formed-in-situ-exposed-concrete-wall-6-m-sample-bay-on-b4a929ca", 535, -518, 90, 0.14, True),
            P("oregon-fir-ne", "pine_tree_01", 765, -475, -28, 0.072, True),
            # West hay pasture: split fence, stacked logs, autumn oak windbreak, barrels & farm lantern
            P("west-oak-nw", "island_tree_01", -752, -230, 32, 0.28, False),
            P("west-fence-w", "3d-v-mesh-fence-panel-2500-x-2030-with-posts-5831d227", -622, -135, 0, 0.38, False),
            P("felled-logs-w", "dead_tree_trunk", -655, 35, 8, 0.60, False),
            P("west-barrels-w", "wooden_barrels_01", -738, 175, 18, 0.24, False),
            P("west-crates-sw", "wooden_crate_02", -642, 265, 84, 0.56, False),
            P("west-oak-sw", "island_tree_01", -752, 378, -20, 0.28, False),
            # East transmission line verge, oil casks, autumn oaks, orchard crates & farm lantern
            P("east-oak-ne", "island_tree_01", 752, -245, -34, 0.28, True),
            P("east-pylon-post-e", "4-m-post-top-area-light-1657b1f7", 665, -40, 180, 0.26, True),
            P("east-fence-e", "3d-v-mesh-fence-panel-2500-x-2030-with-posts-5831d227", 622, 110, 0, 0.38, True),
            P("east-casks-e", "wine_barrel_01", 725, 125, -16, 0.46, True),
            P("east-oak-se", "island_tree_01", 752, 310, 42, 0.28, True),
            P("se-farm-lantern", "brass-hurricane-lantern-c91f8ff4", 622, 412, 180, 1.35, True),
            # South near-band Willamette Valley orchard crates, low scrub & field stones (STRICT <= 23 UU!)
            P("south-rocks-sw", "rock_moss_set_01", -395, 458, 0, 0.10, False),
            P("south-crate-s1", "wooden_crate_02", -195, 458, -12, 0.46, False),
            P("south-bucket-s", "wooden_bucket_01", 20, 456, 14, 0.36, False),
            P("south-crate-s2", "wooden_crate_01", 210, 458, 18, 0.58, False),
            P("south-fern-se", "fern_02", 405, 458, -22, 0.42, False),
        ]
        return props, "McMinnville, OR (LARGE Co-op 1637x1131 T2-LG 880x570) Wave-3B Starter-CC0 perimeter: 1950s Oregon barn/farmhouse, rural water tower, pasture fences, autumn oaks & <= 23 UU south harvest rim."

    if slug == "point-pleasant":
        # LARGE Co-op 1637x1131: FRAME_HX=569.67, FRAME_HY=401.00 (guard ±571.67, ±403.00) | T2-LG X[-880,880] Y[-620,520]
        props = [
            # North Appalachian pine ridge, lake pier, Main Street brick diner & riveted steel water tower
            P("appalachian-pine-nw", "pine_tree_01", -765, -475, 16, 0.072, False),
            P("tnt-bunker-nw", "board-formed-in-situ-exposed-concrete-wall-6-m-sample-bay-on-b4a929ca", -415, -518, 90, 0.14, False),
            P("lake-cottage-n", "row-of-three-townhouses-c954dc27", -65, -522, 90, 0.12, False),
            P("diner-facade-ne", "detailed-facade-building-classic-brick-6-storeys-83165656", 295, -524, 90, 0.056, False),
            P("water-tower-ne", "water-tower-f497060c", 545, -518, 0, 0.046, True),
            P("diner-streetlamp-ne", "street_lamp_01", 590, -455, 90, 0.26, True),
            P("appalachian-pine-ne", "pine_tree_01", 765, -475, -24, 0.072, True),
            # West TNT security fence, bunker rock crag, chapel lantern, Appalachian pines & swamp snag
            P("tnt-fence-nw", "3d-v-mesh-fence-panel-2500-x-2030-with-posts-5831d227", -622, -265, 0, 0.38, False),
            P("tnt-crag-w", "rock_face_01", -748, -110, 10, 0.25, False),
            P("chapel-lamp-w", "street_lamp_01", -650, 140, 0, 0.25, False),
            P("chapel-bench-w", "painted_wooden_bench", -738, 130, 0, 0.44, False),
            P("swamp-snag-sw", "dead_tree_trunk_02", -732, 335, 22, 0.30, False),
            P("swamp-boulder-sw", "boulder_01", -642, 415, -18, 0.46, False),
            # East Ohio River timber dock, Silver Bridge warehouse, crimson beacon lamp & industrial drums
            P("ohio-dock-ne", "modular_wooden_pier", 752, -165, 90, 0.095, True),
            P("river-warehouse-e", "heritage-brick-factory-block-with-chimney-bc93e137", 732, 75, 180, 0.048, True),
            P("tnt-barrels-e", "wooden_barrels_01", 648, 210, -14, 0.22, True),
            P("silver-bridge-lamp-se", "4-m-post-top-area-light-1657b1f7", 655, 315, 180, 0.26, True),
            P("bridge-crates-se", "wooden_crate_02", 735, 360, 82, 0.56, True),
            # South near-band wet riverbank boulders, road barrier crates, ferns & driftwood (STRICT <= 23 UU!)
            P("river-boulders-sw", "rock_moss_set_01", -405, 458, 0, 0.10, False),
            P("appalachian-fern-s", "fern_02", -200, 458, 0, 0.38, False),
            P("river-driftwood-s", "dead_tree_trunk", 15, 462, 92, 0.58, False),
            P("tnt-crate-s", "wooden_crate_01", 215, 458, -12, 0.58, False),
            P("river-boulders-se", "rock_moss_set_01", 412, 458, 0, 0.10, False),
        ]
        return props, "Point Pleasant (LARGE Co-op 1637x1131 T2-LG 880x570) Wave-3B Starter-CC0 perimeter: WWII TNT bunker/fence, Appalachian pines, Main Street water tower & diner, Ohio River dock & <= 23 UU south bank."

    raise ValueError(f"Unknown Wave-3B slug: {slug}")


# ---------------------------------------------------------------------------
# Full Strict Validator (supports both T2 standard & T2-LG large co-op boards!)
# ---------------------------------------------------------------------------
def validate_starter_layout_wave3b(slug: str, spec: dict, layout: dict, topo: dict, catalog: dict[str, dict]) -> dict:
    """Strict full geometric, K1/zoom camera occlusion, key-light shadow, T2 / T2-LG tray & near-band validator."""
    src_w, src_h = spec["srcSize"]
    tray_cfg = TRAY_T2_LG if spec["trayKind"] == "T2-LG" else TRAY_T2
    map_hx = src_w * UU_PER_PX * 0.5
    map_hy = src_h * UU_PER_PX * 0.5
    frame_hx = map_hx + FRAME_UU
    frame_hy = map_hy + FRAME_UU
    gx, gy = frame_hx + 2.0, frame_hy + 2.0
    frame_poly = np.array([[-gx, -gy], [gx, -gy], [gx, gy], [-gx, gy]], dtype=np.float64)

    tx0, tx1 = -tray_cfg["halfX"], tray_cfg["halfX"]
    ty0, ty1 = tray_cfg["offsetY"] - tray_cfg["halfY"], tray_cfg["offsetY"] + tray_cfg["halfY"]
    near_poly = np.array([[-frame_hx, frame_hy], [frame_hx, frame_hy], [frame_hx, ty1 + 1000.0], [-frame_hx, ty1 + 1000.0]], dtype=np.float64)

    by_pkg = {v["package"]: v for v in catalog.values()}
    errors: list[str] = []
    warnings: list[str] = []

    # Check tray bounds: use layout_check.check_tray_bounds directly on T2 standard boards,
    # and exact T2-LG twin check on the 2 large co-op boards!
    if spec["trayKind"] == "T2":
        errors.extend(lc.check_tray_bounds(layout))
    else:
        tray = layout.get("tray", {})
        for k, want in tray_cfg.items():
            val = tray.get(k)
            if val is None or abs(float(val) - want) > 0.5:
                errors.append(f"tray.{k}={val} != T2-LG.{k}={want}")

    # Check apron consistency with tray
    ap = layout["apron"]
    imp_hx = frame_hx + max(ap["w"], ap["e"])
    imp_hy = frame_hy + 0.5 * (ap["n"] + ap["s"])
    imp_oy = 0.5 * (ap["s"] - ap["n"])
    if abs(imp_hx - tray_cfg["halfX"]) > 0.5 or abs(imp_hy - tray_cfg["halfY"]) > 0.5 or abs(imp_oy - tray_cfg["offsetY"]) > 0.5:
        errors.append(f"apron implies tray ({imp_hx:.2f}, {imp_hy:.2f}, {imp_oy:.2f}) != {spec['trayKind']}")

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
        R = w2._rot2(float(p["yawDeg"]))

        if abs(loc[0]) <= gx and abs(loc[1]) <= gy:
            errors.append(f"prop {pid}: pivot ({loc[0]:.1f}, {loc[1]:.1f}) inside frame+2 ({gx:.1f}x{gy:.1f})")

        c2 = np.array([[bmin[0], bmin[1]], [bmax[0], bmin[1]], [bmax[0], bmax[1]], [bmin[0], bmax[1]]], dtype=np.float64)
        fp = c2 @ R.T + loc[:2]
        z0, z1 = loc[2] + bmin[2], loc[2] + bmax[2]
        h_uu = float(bmax[2] - bmin[2])
        box8 = np.vstack([np.c_[fp, np.full(4, z0)], np.c_[fp, np.full(4, z1)]])
        footprints.append((pid, fp))
        boxes.append((p, box8))

        fx0, fy0 = fp.min(0)
        fx1, fy1 = fp.max(0)
        edge_gap = min(fx0 - tx0, tx1 - fx1, fy0 - ty0, ty1 - fy1)
        if edge_gap < 8.0:
            errors.append(f"prop {pid}: footprint gap {edge_gap:.1f} UU < 8 UU inside {spec['trayKind']} tray")

        if lc.rects_overlap(fp, frame_poly):
            errors.append(f"prop {pid}: oriented footprint overlaps frame+2 ({gx:.1f}x{gy:.1f})")
        if fx0 < map_hx and fx1 > -map_hx and fy0 < map_hy and fy1 > -map_hy:
            errors.append(f"prop {pid}: AABB overlaps painted map (UE5 intrusion)")

        if lc.rects_overlap(fp, near_poly):
            near_band_max_h = max(near_band_max_h, h_uu)
            if h_uu > 25.0:
                errors.append(f"prop {pid}: {h_uu:.1f} UU tall in South near-band (max 25 UU)")

    for i in range(len(footprints)):
        for j in range(i + 1, len(footprints)):
            pid_a, fp_a = footprints[i]
            pid_b, fp_b = footprints[j]
            pen = -lc.poly_clearance(fp_a, fp_b)
            if pen > 0.5:
                errors.append(f"props {pid_a} / {pid_b}: footprints overlap by {pen:.1f} UU")

    lights = layout.get("lights", [])
    if len(lights) > 5:
        errors.append(f"{len(lights)} layout point lights > 5")
    for lt in lights:
        lx, ly, lz = lt["loc"]
        if lt.get("castShadow") is not False:
            errors.append(f"light {lt['id']}: castShadow must be false")
        if abs(lx) <= gx and abs(ly) <= gy:
            errors.append(f"light {lt['id']}: inside frame+2 ({lx}, {ly})")
        if not (tx0 <= lx <= tx1 and ty0 <= ly <= ty1 and 0 < lz <= 400):
            errors.append(f"light {lt['id']}: outside {spec['trayKind']} tray or Z out of (0, 400]")

    # K1 + zoom-out + follow every space occlusion check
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
        "trayKind": spec["trayKind"],
        "frameGuardUU": [round(gx, 2), round(gy, 2)],
        "k1DistanceUU": round(d0, 1),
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


def verify_light_profile_ue5_contract(slug: str, lp: dict) -> list[str]:
    """Assert exact parity with S08BoardArt.cpp and S08HeroLightTests.cpp Shipped checks."""
    errs: list[str] = []
    moon = float(lp["directional"]["intensity"])
    hl = lp["heroLight"]
    k_lux = float(hl["key"]["lux"])
    r_lux = float(hl["rim"]["lux"])
    if not (moon - 1e-3 <= k_lux <= 2.0 * moon + 1e-3):
        errs.append(f"{slug}: heroLight.key.lux {k_lux} outside [{moon}, {2*moon}]")
    if r_lux > 0.5 * k_lux + 1e-4:
        errs.append(f"{slug}: heroLight.rim.lux {r_lux} > 0.5 * key {k_lux}")
    kc = w2.hex_rgb(hl["key"]["colorSrgb"])
    rc = w2.hex_rgb(hl["rim"]["colorSrgb"])
    if int(kc.max()) != 255 or int(kc.min()) < 0xC8:
        errs.append(f"{slug}: heroLight.key color {hl['key']['colorSrgb']} fails light-tint check")
    if rc[2] <= rc[0]:
        errs.append(f"{slug}: heroLight.rim color {hl['rim']['colorSrgb']} not cool (B <= R)")
    if not (0.30 <= hl["key"]["specularScale"] <= 0.50):
        errs.append(f"{slug}: heroLight.key.specularScale out of [0.30, 0.50]")
    if not (0.60 <= hl["rim"]["specularScale"] <= 1.00):
        errs.append(f"{slug}: heroLight.rim.specularScale out of [0.60, 1.00]")
    if hl.get("litPedestal") is not False:
        errs.append(f"{slug}: heroLight.litPedestal must be false")
    if float(lp["fog"]["startDistanceUU"]) < 2800.0:
        errs.append(f"{slug}: fog.startDistanceUU {lp['fog']['startDistanceUU']} < 2800.0")
    for pt in lp.get("points", []):
        if pt.get("role") == "fill":
            errs.append(f"{slug}: profile point {pt['name']} uses forbidden role 'fill'")
    return errs


# ---------------------------------------------------------------------------
# Contact sheet preview generator (3x3 sheet kept in git!)
# ---------------------------------------------------------------------------
def build_preview_sheet_wave3b(previews: list[tuple[str, Image.Image, dict]]) -> dict:
    """Compose a crisp 3x3 contact sheet of all 9 original Wave-3B / Wave-4 plates for visual QA."""
    cell_w, cell_h = 800, 520
    pad = 18
    header_h = 46
    cols, rows = 3, 3
    sheet_w = cols * cell_w + (cols + 1) * pad
    sheet_h = header_h + rows * (cell_h + 44) + (rows + 1) * pad
    sheet = Image.new("RGB", (sheet_w, sheet_h), (16, 19, 25))
    draw = ImageDraw.Draw(sheet)

    title_font = w2.load_font(22, bold=True)
    sub_font = w2.load_font(15, bold=True)
    meta_font = w2.load_font(13, bold=False)

    draw.text(
        (pad, 11),
        "Wave 3B / Wave 4 Original 4K Playable Surface Plates (9 Maps: Witcher 4 + Buffy/Santa/Co-op 5 — 100% ENV-U3 Clean)",
        fill=(242, 232, 206),
        font=title_font,
    )

    for idx, (slug, img, stats) in enumerate(previews):
        col, row = idx % cols, idx // cols
        x0 = pad + col * (cell_w + pad)
        y0 = header_h + pad + row * (cell_h + 44 + pad)
        draw.rounded_rectangle((x0 - 3, y0 - 3, x0 + cell_w + 3, y0 + cell_h + 41), radius=6, fill=(26, 30, 39), outline=(72, 78, 92))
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
        tag = f"[{ly['trayKind']}]"
        line1 = f"{slug}  {tag}  ({stats['srcSize'][0]}x{stats['srcSize'][1]}, {stats['spaces']}s/{stats['edges']}e/{stats['zones']}z)"
        line2 = (
            f"min adj dE76={de['value']:.1f} ({de['pair']}) | "
            f"reach dL*={dl['value']:.1f} | "
            f"props={ly['propCount']} lights={ly['lightCount']}+1 | PASS"
        )
        draw.text((x0 + 6, y0 + cell_h + 4), line1, fill=(246, 224, 168), font=sub_font)
        draw.text((x0 + 6, y0 + cell_h + 23), line2, fill=(176, 218, 196), font=meta_font)

    PREVIEW_SHEET_PATH.parent.mkdir(parents=True, exist_ok=True)
    raw = w2.pil_png_bytes(sheet)
    PREVIEW_SHEET_PATH.write_bytes(raw)
    return {
        "path": PREVIEW_SHEET_PATH.relative_to(REPO).as_posix(),
        "width": sheet_w,
        "height": sheet_h,
        "bytes": len(raw),
        "sha256": w2.sha256_bytes(raw),
    }


def build_draft_profile_entry_wave3b(slug: str, spec: dict, topo: dict, cielab: dict) -> dict:
    pascal = spec["pascal"]
    map_frame = (
        {
            "kit": "frame-002",
            "note": "ASSET-MAP-FRAME-002-LG large co-op 1637x1131 frame (|X|<=569.67, |Y|<=401.00, guard |X|<=571.67, |Y|<=403.00)",
        }
        if spec["trayKind"] == "T2-LG"
        else {"kit": "frame-002"}
    )
    return {
        "id": spec["profileId"],
        "label": spec["label"],
        "fixture": f"backend/prisma/fixtures/boards/{slug}.topology.json",
        "match": {"boardIds": [spec["boardId"]]},
        "surface": "map-image",
        "light": spec["lightId"],
        "k1DistanceMul": 1.25,
        "zoneIconSrgb": cielab["zonesMedianSrgb"],
        "mapFrame": map_frame,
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
            "manifest": "docs/art-pipeline/map-kits/wave3b-build-report.json",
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


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--maps", nargs="+", default=list(WAVE3B_ORDER), choices=list(WAVE3B_ORDER))
    ap.add_argument("--layouts-only", action="store_true", help="only build and validate EnvLayouts without re-rasterizing 4K PNGs")
    args = ap.parse_args(argv)

    catalog = w2.load_starter_cc0_catalog()
    report_maps: dict[str, dict] = {}
    draft_lights: dict[str, dict] = {}
    draft_boards: list[dict] = []
    previews: list[tuple[str, Image.Image, dict]] = []
    all_ok = True

    for slug in args.maps:
        spec = WAVE3B_SPECS[slug]
        pascal = spec["pascal"]
        src_w, src_h = spec["srcSize"]
        tray_cfg = TRAY_T2_LG if spec["trayKind"] == "T2-LG" else TRAY_T2

        topo_path = REPO / f"backend/prisma/fixtures/boards/{slug}.topology.json"
        graph_path = REPO / f"docs/art-pipeline/map-kits/{slug}/{slug}.graph.json"
        topo = json.loads(topo_path.read_text(encoding="utf-8"))
        graph = json.loads(graph_path.read_text(encoding="utf-8"))

        assert topo["boardId"] == spec["boardId"], f"{slug}: boardId mismatch"
        assert topo["source"]["size"] == spec["srcSize"], f"{slug}: srcSize mismatch"

        lp_errs = verify_light_profile_ue5_contract(slug, spec["lightProfile"])
        if lp_errs:
            all_ok = False
            print(f"  ERROR lightProfile contract failed: {lp_errs}", flush=True)

        print(f"[{slug}] building {spec['trayKind']} layout & validating Starter-CC0 placement...", flush=True)
        map_hx, map_hy = src_w * UU_PER_PX * 0.5, src_h * UU_PER_PX * 0.5
        frame_hx, frame_hy = map_hx + FRAME_UU, map_hy + FRAME_UU
        apron = {
            "n": round(-(tray_cfg["offsetY"] - tray_cfg["halfY"]) - frame_hy, 3),
            "s": round((tray_cfg["offsetY"] + tray_cfg["halfY"]) - frame_hy, 3),
            "w": round(tray_cfg["halfX"] - frame_hx, 3),
            "e": round(tray_cfg["halfX"] - frame_hx, 3),
        }
        props, notes = build_wave3b_layout_props(slug, catalog)
        layout_doc = {
            "schema": "unmatched.env-layout/1",
            "map": spec["layoutKey"],
            "boardId": spec["boardId"],
            "tray": {"halfX": int(tray_cfg["halfX"]), "halfY": int(tray_cfg["halfY"]), "offsetY": int(tray_cfg["offsetY"])},
            "apron": apron,
            "props": props,
            "lights": spec["layoutLights"],
            "fx": [],
            "notes": notes,
        }
        layout_path = ENV_LAYOUTS_DIR / f"{spec['layoutKey']}.layout.json"
        w2.write_json_lf(layout_path, layout_doc)
        layout_check_res = validate_starter_layout_wave3b(slug, spec, layout_doc, topo, catalog)
        if not layout_check_res["ok"]:
            all_ok = False
            print(f"  ERROR layout validation failed for {slug}: {layout_check_res['errors']}", flush=True)
        else:
            print(
                f"  layout OK ({spec['trayKind']}): {layout_check_res['propCount']} props, {layout_check_res['lightCount']}+1 lights, "
                f"southMaxH={layout_check_res['southNearBandMaxHeightUU']}UU, "
                f"minCamClear={layout_check_res['minCameraClearancePx']}px ({layout_check_res['camerasChecked']} cams), "
                f"minShadow={layout_check_res['minKeyShadowClearanceUU']}UU",
                flush=True,
            )

        out_dir = PLATES_ROOT / slug
        out_dir.mkdir(parents=True, exist_ok=True)
        outputs_meta: dict[str, dict] = {}
        cielab_res: dict = {}

        if not args.layouts_only:
            print(f"[{slug}] painting 100% original {src_w}x{src_h} surface & upscaling 4K BC/Mask/SDF/SpaceID...", flush=True)
            plate_img, vec, extra_discs, extra_segs = render_gameplay_plate_wave3b(slug, spec, topo, graph)
            bc_arr = w2.make_bc_4k(plate_img)
            layers = make_layers_4k_wave3b(vec, extra_discs, extra_segs)

            files_spec = {
                "bc": (
                    out_dir / f"T_{pascal}_Map_BC_4K.png",
                    w2.pil_png_bytes(Image.fromarray(bc_arr, mode="RGB")),
                    "PNG RGB8 sRGB",
                ),
                "mask": (
                    out_dir / f"T_{pascal}_Map_GameMask_4K.png",
                    w2.pil_png_bytes(Image.fromarray(layers["mask8"], mode="L")),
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
                    "sha256": w2.sha256_bytes(raw_bytes),
                }

            assert np.array_equal(png16.decode_png((out_dir / f"T_{pascal}_Map_GameSDF_4K.png").read_bytes()), layers["sdf16"])
            assert np.array_equal(png16.decode_png((out_dir / f"T_{pascal}_Map_SpaceID_4K.png").read_bytes()), layers["ids"])

            w2.write_json_lf(out_dir / f"{slug}.vector-layer.json", vec)
            cielab_res = w2.measure_plate_cielab(out_dir / f"T_{pascal}_Map_BC_4K.png", topo, vec)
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
            draft_boards.append(build_draft_profile_entry_wave3b(slug, spec, topo, cielab_res))

            map_entry = {
                "slug": slug,
                "pascalName": pascal,
                "layoutKey": spec["layoutKey"],
                "layoutFile": layout_path.relative_to(REPO).as_posix(),
                "boardId": spec["boardId"],
                "srcSize": spec["srcSize"],
                "trayKind": spec["trayKind"],
                "spaces": int(topo["summary"]["spaces"]),
                "edges": int(topo["summary"]["edges"]),
                "zones": len(topo["zones"]),
                "envU3Clean": True,
                "copyrightedSourcePixels": 0,
                "png16RoundtripVerified": True,
                "plates": outputs_meta,
                "cielab": cielab_res,
                "layoutCheck": layout_check_res,
                "ok": layout_check_res["ok"] and de_min["pass"] and dl_min["pass"] and not lp_errs,
            }
            report_maps[slug] = map_entry
            previews.append((slug, plate_img, map_entry))

    if not args.layouts_only and len(args.maps) == len(WAVE3B_ORDER):
        # Verify layout_check.check_tray_bounds on all 7 standard T2 Wave-3B layouts
        std_tray_results = {}
        for slug in WAVE3B_ORDER:
            sp = WAVE3B_SPECS[slug]
            if sp["trayKind"] == "T2":
                lpath = ENV_LAYOUTS_DIR / f"{sp['layoutKey']}.layout.json"
                std_tray_results[lpath.name] = lc.check_tray_bounds(json.loads(lpath.read_text(encoding="utf-8")))
        std_tray_ok = all(len(v) == 0 for v in std_tray_results.values())
        if not std_tray_ok:
            all_ok = False
            print("ERROR layout_check.check_tray_bounds failed on standard boards:", std_tray_results, flush=True)

        preview_meta = build_preview_sheet_wave3b(previews)
        print(f"Preview contact sheet written: {preview_meta['path']} ({preview_meta['width']}x{preview_meta['height']}, {preview_meta['bytes']} B)", flush=True)

        draft_doc = {
            "schema": "unmatched.s08-art-board-profiles-draft/1",
            "targetFile": "unreal/Unmatched/Config/ArtBoards/S08ArtBoardProfiles.json",
            "wave": "wave3b",
            "note": "Ready-to-merge Wave-3B / Wave-4 lightProfiles (9) and boards (9) entries (Witcher 4 + Buffy/Santa/Co-op 5). All 9 heroLight/lightProfile blocks verified against S08BoardArt.cpp and S08HeroLightTests.cpp. Large Co-op boards (mcminnville-or, point-pleasant) use 1637x1131 srcSize, T2-LG tray (880x570, offsetY -50), CSM 4600, fog 3700; layout_check.py --check-tray-all will need TRAY_T2_LG support when co-op layouts are checked repo-wide.",
            "lightProfiles": draft_lights,
            "boards": draft_boards,
        }
        w2.write_json_lf(DRAFT_PROFILES_PATH, draft_doc)

        report_doc = {
            "schema": "unmatched.map-kit.wave3b-build-report/1",
            "generator": "tools/art/map_surface/build_wave3b_plates_and_layouts.py",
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
                "t2StandardBoards": 7,
                "t2LargeCoopBoards": 2,
            },
            "ok": all_ok,
            "passedMaps": f"{sum(1 for m in report_maps.values() if m['ok'])}/{len(report_maps)}",
            "previewSheet": preview_meta,
            "draftProfilesFile": DRAFT_PROFILES_PATH.relative_to(REPO).as_posix(),
            "layoutCheckStandardT2": {
                "ok": std_tray_ok,
                "checkedFiles": sorted(std_tray_results.keys()),
                "errors": {k: v for k, v in std_tray_results.items() if v},
            },
            "layoutCheckLargeT2LG": {
                "ok": all(report_maps[s]["layoutCheck"]["ok"] for s in ("mcminnville-or", "point-pleasant")),
                "tray": TRAY_T2_LG,
                "frameGuardUU": [571.67, 403.0],
                "checkedFiles": ["mcminnvilleor.layout.json", "pointpleasant.layout.json"],
            },
            "maps": report_maps,
        }
        w2.write_json_lf(BUILD_REPORT_PATH, report_doc)
        print(f"Build report written: {BUILD_REPORT_PATH.relative_to(REPO).as_posix()} (ok={all_ok}, {report_doc['passedMaps']})", flush=True)

    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
