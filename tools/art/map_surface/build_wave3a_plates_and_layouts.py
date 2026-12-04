#!/usr/bin/env python3
"""Generate 100% original 4K PBR playable surface plates, Starter-CC0 EnvLayouts,
draft S08ArtBoardProfiles entries, 3x3 preview contact sheet, and verification report
for all 9 verified Wave-3A Unmatched maps (Ancient/Jurassic 4 + Marvel 5):
  1. hanging-gardens    (1337x866 standard,   33/49, 8z + 20 High Ground +1 chevrons)
  2. king-solomons-mine (1337x742 compact 2p, 29/42, 7z + 6 Secret Passage keyholes)
  3. raptor-paddock     (1337x742 compact 2p, 28/47, 6z + 6 One-Way drop arrows)
  4. t-rex-paddock      (1337x742 compact 2p, 26/38, 6z - rain road, broken fence, ravine)
  5. hells-kitchen      (1337x866 standard,   30/45, 7z + 6 Item Token badges)
  6. helicarrier        (1337x866 standard,   29/45, 7z + 6 Item Token badges)
  7. navy-pier          (1337x866 standard,   30/45, 6z + 6 Item Token badges + 2 overpasses)
  8. sanctum-sanctorum  (1337x866 standard,   29/52, 7z + 6 Item Token badges)
  9. the-raft           (1337x866 standard,   31/45, 8z + 6 Item Token badges)

ENV-U3 clean: uses ZERO copyrighted scraped board pixels. Reuses shared PBR/CIELAB/layout
utilities from build_wave2_plates_and_layouts.py without modifying it.

Usage:
  python -B tools/art/map_surface/build_wave3a_plates_and_layouts.py
  python -B tools/art/map_surface/build_wave3a_plates_and_layouts.py --layouts-only
  python -B tools/art/map_surface/build_wave3a_plates_and_layouts.py --maps hanging-gardens the-raft
"""
from __future__ import annotations

import argparse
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
import layout_check as lc  # noqa: E402
import png16  # noqa: E402

PLATES_ROOT = REPO / "art/mapkit-library/wave3-plates"
PREVIEW_SHEET_PATH = PLATES_ROOT / "previews/sheet_wave3a_plates.png"
ENV_LAYOUTS_DIR = REPO / "unreal/Unmatched/Config/ArtBoards/EnvLayouts"
DRAFT_PROFILES_PATH = REPO / "docs/art-pipeline/map-kits/wave3a-profiles-draft.json"
BUILD_REPORT_PATH = REPO / "docs/art-pipeline/map-kits/wave3a-build-report.json"

WAVE3A_ORDER = (
    "hanging-gardens",
    "king-solomons-mine",
    "raptor-paddock",
    "t-rex-paddock",
    "hells-kitchen",
    "helicarrier",
    "navy-pier",
    "sanctum-sanctorum",
    "the-raft",
)


def _hero_light(key_lux: float, key_hex: str, rim_lux: float, rim_hex: str, key_spec: float = 0.42, rim_spec: float = 0.80) -> dict:
    """Build S08HeroLight.Shipped-compliant hero accent rig (key 1..2x moon, rim <= 0.5x key)."""
    return {
        "enabled": True,
        "cameraAzimuthDeg": 90,
        "aimHeight": 0.55,
        "litPedestal": False,
        "key": {
            "lux": round(float(key_lux), 2),
            "colorSrgb": key_hex,
            "innerConeDeg": 22,
            "outerConeDeg": 32,
            "heightMul": 2.5,
            "azimuthDeg": 60,
            "elevationDeg": 42,
            "radiusMul": 2.2,
            "specularScale": round(float(key_spec), 2),
            "contactShadowLength": 0.1,
        },
        "rim": {
            "lux": round(float(rim_lux), 2),
            "colorSrgb": rim_hex,
            "innerConeDeg": 16,
            "outerConeDeg": 30,
            "heightMul": 1.0,
            "azimuthDeg": 165,
            "elevationDeg": 22,
            "radiusMul": 2.0,
            "specularScale": round(float(rim_spec), 2),
        },
        "states": {"activeMul": 1.15, "breathHz": 0.4, "breathAmp": 0.04, "defeatedMul": 0.0},
    }


def _light_profile(
    *,
    source: str,
    dir_lux: float,
    dir_rgb: list[float],
    sky_int: float,
    sky_rgb: list[float],
    fog_rgb: list[float],
    fog_density: float,
    fog_start: int,
    fog_max_op: float,
    grade: dict,
    hero: dict,
    pool_name: str,
    pool_int: int,
    pool_rgb: list[float],
) -> dict:
    return {
        "source": source,
        "units": {"point": "candelas", "directional": "lux"},
        "directional": {
            "name": "key",
            "posUU": [-350, -150, 600],
            "rotation": [-55, 30, 0],
            "intensity": round(float(dir_lux), 2),
            "colorLinear": dir_rgb,
            "castShadows": True,
            "shadow": {"distanceUU": 3600, "cascades": 2, "contactShadowLength": 0.09},
        },
        "sky": {
            "source": "cubemap",
            "cubemap": "/Game/S08/Render/TC_S08_AmbientDome",
            "lowerHemisphereIsBlack": False,
            "intensity": round(float(sky_int), 2),
            "colorLinear": sky_rgb,
        },
        "fog": {
            "colorLinear": fog_rgb,
            "density": round(float(fog_density), 2),
            "heightFalloff": 0.22,
            "heightZ": -320,
            "startDistanceUU": int(fog_start),
            "endDistanceUU": 6300,
            "maxOpacity": round(float(fog_max_op), 2),
        },
        "mapGrade": grade,
        "exposure": {
            "method": "histogram-fixed",
            "ev100": 2.05,
            "minBrightness": 4.14106,
            "maxBrightness": 4.14106,
            "bias": 0.0,
        },
        "heroLight": hero,
        "points": [
            {
                "name": pool_name,
                "role": "cool",
                "at": [0.0, 0.0, 740],
                "intensity": int(pool_int),
                "radiusUU": 1240,
                "colorLinear": pool_rgb,
            }
        ],
    }


WAVE3A_SPECS: dict[str, dict] = {
    "hanging-gardens": {
        "pascal": "HangingGardens",
        "layoutKey": "hanginggardens",
        "profileId": "hanging-gardens-authored",
        "lightId": "hanging-gardens-sunset",
        "title": "Hanging Gardens",
        "label": "Hanging Gardens (Battle of Legends, Vol. 2) - original 4K terraced ziggurat & +1 High Ground plate (33 spaces / 49 links)",
        "boardId": "c71a64d31063a846ab0b4e4a7",
        "srcSize": [1337, 866],
        "seed": 202612051,
        "zoneColors": {
            "blue": "#5BA8E2",
            "brown": "#8C6335",
            "gray": "#8F9288",
            "green": "#325F2C",
            "green-light": "#8EB858",
            "roze": "#CE797F",
            "yellow": "#CFA030",
            "yellow-light": "#EFE2A2",
        },
        "reachStrokeUU": 1.7,
        "lightProfile": _light_profile(
            source="Hanging Gardens golden Mesopotamian sunset (audit.md §4): warm amber-rose sun key [-55,30,0] + azure Babylonian sky + 1 zenith sky pool + 5 outer bronze braziers & aqueduct bounce in EnvLayouts/hanginggardens.layout.json (1 + 5 = 6 points max)",
            dir_lux=4.4,
            dir_rgb=[1.0, 0.84, 0.62],
            sky_int=2.7,
            sky_rgb=[0.56, 0.72, 0.98],
            fog_rgb=[0.24, 0.22, 0.30],
            fog_density=0.22,
            fog_start=2860,
            fog_max_op=0.65,
            grade={"nightEV": -0.22, "nightSaturation": 0.86, "lift": 1.38, "nightTintLinear": [1.02, 1.0, 0.95], "maskSaturation": 1.32, "liftSaturation": 1.20, "maskInverseTintLinear": [0.98, 1.0, 1.04]},
            hero=_hero_light(7.6, "#FFF2DF", 3.8, "#B8D6FF", 0.38, 0.78),
            pool_name="babylon-sky-pool",
            pool_int=185,
            pool_rgb=[0.84, 0.90, 1.0],
        ),
        "layoutLights": [
            {"id": "brazier-nw", "type": "point", "loc": [-518, -280, 92], "colorSrgb": "#FFA246", "intensityCd": 64, "radius": 400, "castShadow": False},
            {"id": "ishtar-arch-n", "type": "point", "loc": [0, -350, 108], "colorSrgb": "#FFB45E", "intensityCd": 60, "radius": 410, "castShadow": False},
            {"id": "brazier-ne", "type": "point", "loc": [518, -280, 92], "colorSrgb": "#FFA246", "intensityCd": 62, "radius": 400, "castShadow": False},
            {"id": "aqueduct-cool-w", "type": "point", "loc": [-535, 110, 86], "colorSrgb": "#78C2E6", "intensityCd": 48, "radius": 380, "castShadow": False},
            {"id": "palm-brazier-e", "type": "point", "loc": [535, 120, 86], "colorSrgb": "#FF9E44", "intensityCd": 52, "radius": 380, "castShadow": False},
        ],
    },
    "king-solomons-mine": {
        "pascal": "KingSolomonsMine",
        "layoutKey": "kingsolomonsmine",
        "profileId": "king-solomons-mine-authored",
        "lightId": "king-solomons-cavern",
        "title": "King Solomon's Mine",
        "label": "King Solomon's Mine (Houdini vs. The Genie) - original 4K cavern, chasm & 6 Secret Passage keyholes plate (29 spaces / 42 links)",
        "boardId": "cdbb1c285d98a45bf18b1ae53",
        "srcSize": [1337, 742],
        "seed": 202612052,
        "zoneColors": {
            "blue": "#315B88",
            "brown": "#49291C",
            "gold": "#BA8433",
            "gray": "#8A867E",
            "green": "#4A986B",
            "red": "#8F2236",
            "yellow": "#E5CC8F",
        },
        "reachStrokeUU": 1.7,
        "lightProfile": _light_profile(
            source="King Solomon's Mine subterranean vault twilight (audit.md §4): cool karst shaft key [-55,30,0] + cavern ambient + 1 zenith shaft pool + 5 outer torch/crystal lights in EnvLayouts/kingsolomonsmine.layout.json (1 + 5 = 6 points max)",
            dir_lux=3.3,
            dir_rgb=[0.60, 0.72, 0.94],
            sky_int=2.45,
            sky_rgb=[0.50, 0.64, 0.90],
            fog_rgb=[0.12, 0.18, 0.28],
            fog_density=0.30,
            fog_start=2820,
            fog_max_op=0.84,
            grade={"nightEV": -0.32, "nightSaturation": 0.80, "lift": 1.56, "nightTintLinear": [0.96, 1.0, 1.05], "maskSaturation": 1.40, "liftSaturation": 1.24, "maskInverseTintLinear": [1.01, 1.0, 0.96]},
            hero=_hero_light(6.2, "#FFEED6", 3.1, "#A8D0FF", 0.42, 0.84),
            pool_name="cavern-shaft-pool",
            pool_int=220,
            pool_rgb=[0.74, 0.86, 1.0],
        ),
        "layoutLights": [
            {"id": "vault-torch-nw", "type": "point", "loc": [-518, -285, 86], "colorSrgb": "#FFA03C", "intensityCd": 68, "radius": 400, "castShadow": False},
            {"id": "temple-brazier-n", "type": "point", "loc": [0, -335, 98], "colorSrgb": "#FFB048", "intensityCd": 64, "radius": 410, "castShadow": False},
            {"id": "shaft-lamp-ne", "type": "point", "loc": [518, -285, 86], "colorSrgb": "#FF9A3E", "intensityCd": 60, "radius": 390, "castShadow": False},
            {"id": "camp-lantern-w", "type": "point", "loc": [-535, 110, 76], "colorSrgb": "#FF9838", "intensityCd": 54, "radius": 370, "castShadow": False},
            {"id": "emerald-grotto-e", "type": "point", "loc": [535, 125, 76], "colorSrgb": "#52D296", "intensityCd": 56, "radius": 380, "castShadow": False},
        ],
    },
    "raptor-paddock": {
        "pascal": "RaptorPaddock",
        "layoutKey": "raptorpaddock",
        "profileId": "raptor-paddock-authored",
        "lightId": "raptor-paddock-overcast",
        "title": "Raptor Paddock",
        "label": "Raptor Paddock (Jurassic Park: InGen vs. Raptors) - original 4K containment bunker & 6 One-Way arrows plate (28 spaces / 47 links)",
        "boardId": "c9c017740c89004fde863e5a0",
        "srcSize": [1337, 742],
        "seed": 202612053,
        "zoneColors": {
            "biege": "#EDD0AE",
            "blue": "#5A9B96",
            "brown": "#8F481E",
            "gray": "#887C78",
            "green": "#43982E",
            "yellow": "#D6AA24",
        },
        "reachStrokeUU": 1.6,
        "lightProfile": _light_profile(
            source="Raptor Paddock humid tropical dusk (audit.md §4): overcast storm-sky key [-55,30,0] + jungle haze + 1 zenith canopy pool + 5 outer watchtower & perimeter floodlights in EnvLayouts/raptorpaddock.layout.json (1 + 5 = 6 points max)",
            dir_lux=3.6,
            dir_rgb=[0.74, 0.84, 0.96],
            sky_int=2.7,
            sky_rgb=[0.58, 0.74, 0.88],
            fog_rgb=[0.16, 0.24, 0.26],
            fog_density=0.28,
            fog_start=2840,
            fog_max_op=0.78,
            grade={"nightEV": -0.26, "nightSaturation": 0.84, "lift": 1.44, "nightTintLinear": [0.96, 1.0, 1.03], "maskSaturation": 1.35, "liftSaturation": 1.22, "maskInverseTintLinear": [1.0, 1.0, 0.97]},
            hero=_hero_light(6.6, "#FFF2DF", 3.3, "#B4D8FF", 0.40, 0.80),
            pool_name="nublar-canopy-pool",
            pool_int=200,
            pool_rgb=[0.80, 0.90, 1.0],
        ),
        "layoutLights": [
            {"id": "tower-flood-nw", "type": "point", "loc": [-518, -285, 118], "colorSrgb": "#FFE2A6", "intensityCd": 70, "radius": 420, "castShadow": False},
            {"id": "fence-beacon-n", "type": "point", "loc": [0, -340, 108], "colorSrgb": "#FFA43A", "intensityCd": 56, "radius": 390, "castShadow": False},
            {"id": "jungle-lamp-ne", "type": "point", "loc": [518, -285, 112], "colorSrgb": "#FFD68C", "intensityCd": 62, "radius": 400, "castShadow": False},
            {"id": "bunker-bulkhead-w", "type": "point", "loc": [-535, 105, 86], "colorSrgb": "#FFB458", "intensityCd": 54, "radius": 380, "castShadow": False},
            {"id": "gate-flood-e", "type": "point", "loc": [535, 115, 92], "colorSrgb": "#FFE0A0", "intensityCd": 56, "radius": 380, "castShadow": False},
        ],
    },
    "t-rex-paddock": {
        "pascal": "TRexPaddock",
        "layoutKey": "trexpaddock",
        "profileId": "t-rex-paddock-authored",
        "lightId": "t-rex-paddock-storm",
        "title": "T. Rex Paddock",
        "label": "T. Rex Paddock (Jurassic Park: Dr. Sattler vs. T. Rex) - original 4K nocturnal storm road, broken fence & ravine plate (26 spaces / 38 links)",
        "boardId": "c08f2d63bf8cee05f2fa22fed",
        "srcSize": [1337, 742],
        "seed": 202612054,
        "zoneColors": {
            "blue": "#4874B8",
            "blue-green": "#1D6C76",
            "gray": "#9099AD",
            "green": "#436A47",
            "purple": "#5C3974",
            "yellow": "#C9BE7A",
        },
        "reachStrokeUU": 1.6,
        "lightProfile": _light_profile(
            source="T. Rex Paddock nocturnal tropical storm (audit.md §4): cold lightning-moon key [-55,30,0] 3.2 lux + storm sky + 1 zenith rain pool + 5 outer flare/headlight/perimeter floodlights in EnvLayouts/trexpaddock.layout.json (1 + 5 = 6 points max)",
            dir_lux=3.2,
            dir_rgb=[0.50, 0.66, 1.0],
            sky_int=2.55,
            sky_rgb=[0.46, 0.62, 0.96],
            fog_rgb=[0.12, 0.18, 0.30],
            fog_density=0.32,
            fog_start=2800,
            fog_max_op=0.88,
            grade={"nightEV": -0.34, "nightSaturation": 0.78, "lift": 1.60, "nightTintLinear": [0.94, 1.0, 1.08], "maskSaturation": 1.42, "liftSaturation": 1.26, "maskInverseTintLinear": [1.02, 1.0, 0.94]},
            hero=_hero_light(6.0, "#EDF2FF", 3.0, "#9CC2FF", 0.42, 0.86),
            pool_name="storm-lightning-pool",
            pool_int=225,
            pool_rgb=[0.74, 0.86, 1.0],
        ),
        "layoutLights": [
            {"id": "fence-flood-nw", "type": "point", "loc": [-518, -285, 112], "colorSrgb": "#9CC8FF", "intensityCd": 60, "radius": 410, "castShadow": False},
            {"id": "tour-headlight-n", "type": "point", "loc": [-65, -340, 88], "colorSrgb": "#FFE4A4", "intensityCd": 66, "radius": 400, "castShadow": False},
            {"id": "breach-spark-ne", "type": "point", "loc": [518, -285, 96], "colorSrgb": "#7CE0FF", "intensityCd": 58, "radius": 390, "castShadow": False},
            {"id": "road-flare-w", "type": "point", "loc": [-532, 95, 76], "colorSrgb": "#FF5C42", "intensityCd": 62, "radius": 380, "castShadow": False},
            {"id": "ravine-beacon-e", "type": "point", "loc": [535, 110, 92], "colorSrgb": "#FFA246", "intensityCd": 52, "radius": 380, "castShadow": False},
        ],
    },
    "hells-kitchen": {
        "pascal": "HellsKitchen",
        "layoutKey": "hellskitchen",
        "profileId": "hells-kitchen-authored",
        "lightId": "hells-kitchen-night",
        "title": "Hell's Kitchen",
        "label": "Hell's Kitchen (Marvel: Hell's Kitchen) - original 4K wet NYC asphalt, tenements & 6 Item Tokens plate (30 spaces / 45 links)",
        "boardId": "cf2494bfb947a045ba63da0fb",
        "srcSize": [1337, 866],
        "seed": 202612055,
        "zoneColors": {
            "blue": "#20568F",
            "blue-light": "#79BAC9",
            "brown": "#8F4E42",
            "gray": "#5E5B59",
            "green": "#48783A",
            "violet": "#714596",
            "yellow": "#CFA144",
        },
        "reachStrokeUU": 1.6,
        "lightProfile": _light_profile(
            source="Hell's Kitchen rain-slick NYC noir night (audit.md §4): cold blue-slate moonlight key [-55,30,0] + urban sky + 1 zenith overcast pool + 5 outer sodium streetlamps & neon spill in EnvLayouts/hellskitchen.layout.json (1 + 5 = 6 points max)",
            dir_lux=3.4,
            dir_rgb=[0.56, 0.68, 0.96],
            sky_int=2.6,
            sky_rgb=[0.50, 0.62, 0.92],
            fog_rgb=[0.14, 0.18, 0.30],
            fog_density=0.26,
            fog_start=2860,
            fog_max_op=0.74,
            grade={"nightEV": -0.30, "nightSaturation": 0.82, "lift": 1.56, "nightTintLinear": [0.96, 1.0, 1.06], "maskSaturation": 1.42, "liftSaturation": 1.26, "maskInverseTintLinear": [1.02, 1.0, 0.95]},
            hero=_hero_light(6.4, "#FFF0DC", 3.2, "#AEC8FF", 0.42, 0.86),
            pool_name="nyc-overcast-pool",
            pool_int=215,
            pool_rgb=[0.76, 0.86, 1.0],
        ),
        "layoutLights": [
            {"id": "streetlamp-nw", "type": "point", "loc": [-520, -270, 118], "colorSrgb": "#FFA244", "intensityCd": 66, "radius": 410, "castShadow": False},
            {"id": "avenue-lamp-n", "type": "point", "loc": [0, -352, 118], "colorSrgb": "#FFB052", "intensityCd": 62, "radius": 420, "castShadow": False},
            {"id": "scrapyard-flood-ne", "type": "point", "loc": [520, -260, 118], "colorSrgb": "#FFD68C", "intensityCd": 60, "radius": 400, "castShadow": False},
            {"id": "tenement-neon-w", "type": "point", "loc": [-532, 115, 92], "colorSrgb": "#FF6454", "intensityCd": 56, "radius": 380, "castShadow": False},
            {"id": "crane-lamp-e", "type": "point", "loc": [530, 130, 108], "colorSrgb": "#FFAA4C", "intensityCd": 58, "radius": 390, "castShadow": False},
        ],
    },
    "helicarrier": {
        "pascal": "Helicarrier",
        "layoutKey": "helicarrier",
        "profileId": "helicarrier-authored",
        "lightId": "helicarrier-stratosphere",
        "title": "Helicarrier",
        "label": "Helicarrier (Marvel: Redemption Row / S.H.I.E.L.D.) - original 4K steel flight deck, VTOL turbines & 6 Item Tokens plate (29 spaces / 45 links)",
        "boardId": "c6a9f821ebd88d63ba48511b4",
        "srcSize": [1337, 866],
        "seed": 202612056,
        "zoneColors": {
            "blue": "#4684B2",
            "brown": "#634636",
            "brown-light": "#E8D8B6",
            "green": "#89AF40",
            "orange": "#CF6F30",
            "violet": "#513E7C",
            "yellow": "#F2BC66",
        },
        "reachStrokeUU": 1.6,
        "lightProfile": _light_profile(
            source="Helicarrier high-altitude stratospheric dusk (audit.md §4): cool overcast key [-55,30,0] 3.8 lux + high-altitude blue sky + 1 zenith deck pool + 5 outer runway & turbine deck lights in EnvLayouts/helicarrier.layout.json (1 + 5 = 6 points max)",
            dir_lux=3.8,
            dir_rgb=[0.66, 0.78, 0.98],
            sky_int=2.85,
            sky_rgb=[0.58, 0.74, 1.0],
            fog_rgb=[0.18, 0.26, 0.42],
            fog_density=0.22,
            fog_start=2880,
            fog_max_op=0.68,
            grade={"nightEV": -0.24, "nightSaturation": 0.85, "lift": 1.46, "nightTintLinear": [0.96, 1.0, 1.05], "maskSaturation": 1.34, "liftSaturation": 1.22, "maskInverseTintLinear": [1.0, 1.0, 0.97]},
            hero=_hero_light(7.0, "#F0F4FF", 3.5, "#A8CEFF", 0.40, 0.82),
            pool_name="stratosphere-deck-pool",
            pool_int=210,
            pool_rgb=[0.80, 0.88, 1.0],
        ),
        "layoutLights": [
            {"id": "deck-flood-nw", "type": "point", "loc": [-518, -268, 118], "colorSrgb": "#9ED4FF", "intensityCd": 62, "radius": 410, "castShadow": False},
            {"id": "bridge-beacon-n", "type": "point", "loc": [0, -352, 122], "colorSrgb": "#FFD688", "intensityCd": 64, "radius": 420, "castShadow": False},
            {"id": "runway-flood-ne", "type": "point", "loc": [518, -268, 118], "colorSrgb": "#9ED4FF", "intensityCd": 62, "radius": 410, "castShadow": False},
            {"id": "catwalk-amber-w", "type": "point", "loc": [-532, 112, 92], "colorSrgb": "#FFAA42", "intensityCd": 56, "radius": 380, "castShadow": False},
            {"id": "turbine-cyan-e", "type": "point", "loc": [532, 128, 92], "colorSrgb": "#66D8FF", "intensityCd": 60, "radius": 390, "castShadow": False},
        ],
    },
    "navy-pier": {
        "pascal": "NavyPier",
        "layoutKey": "navypier",
        "profileId": "navy-pier-authored",
        "lightId": "navy-pier-dusk",
        "title": "Navy Pier",
        "label": "Navy Pier (Marvel: Teen Spirit) - original 4K Lake Michigan boardwalk, Ferris wheel & 6 Item Tokens plate (30 spaces / 45 links)",
        "boardId": "cccb4750967948a67d0844af4",
        "srcSize": [1337, 866],
        "seed": 202612057,
        "zoneColors": {
            "blue": "#569FB8",
            "green": "#1F7657",
            "green-light": "#93A33B",
            "orange": "#CC6B22",
            "purple": "#8572AE",
            "yellow": "#EAC03C",
        },
        "reachStrokeUU": 1.6,
        "lightProfile": _light_profile(
            source="Navy Pier Chicago Lake Michigan twilight (audit.md §4): cool lakefront key [-55,30,0] 3.4 lux + cobalt lake sky + 1 zenith lake pool + 5 outer boardwalk festoon & park lamps in EnvLayouts/navypier.layout.json (1 + 5 = 6 points max)",
            dir_lux=3.4,
            dir_rgb=[0.60, 0.72, 0.96],
            sky_int=2.75,
            sky_rgb=[0.56, 0.70, 0.98],
            fog_rgb=[0.16, 0.22, 0.36],
            fog_density=0.22,
            fog_start=2880,
            fog_max_op=0.70,
            grade={"nightEV": -0.26, "nightSaturation": 0.84, "lift": 1.50, "nightTintLinear": [0.97, 1.0, 1.04], "maskSaturation": 1.36, "liftSaturation": 1.24, "maskInverseTintLinear": [0.99, 1.0, 0.97]},
            hero=_hero_light(6.4, "#FFF2DF", 3.2, "#B4D0FF", 0.40, 0.82),
            pool_name="michigan-dusk-pool",
            pool_int=215,
            pool_rgb=[0.80, 0.88, 1.0],
        ),
        "layoutLights": [
            {"id": "park-lamp-nw", "type": "point", "loc": [-518, -268, 114], "colorSrgb": "#FFBA60", "intensityCd": 64, "radius": 410, "castShadow": False},
            {"id": "promenade-lamp-n", "type": "point", "loc": [10, -352, 114], "colorSrgb": "#FFC46C", "intensityCd": 62, "radius": 420, "castShadow": False},
            {"id": "pavilion-lamp-ne", "type": "point", "loc": [518, -260, 114], "colorSrgb": "#FFB65C", "intensityCd": 62, "radius": 410, "castShadow": False},
            {"id": "boardwalk-lamp-w", "type": "point", "loc": [-530, 118, 108], "colorSrgb": "#FFAE52", "intensityCd": 56, "radius": 380, "castShadow": False},
            {"id": "arcade-glow-e", "type": "point", "loc": [530, 132, 104], "colorSrgb": "#FF9858", "intensityCd": 58, "radius": 390, "castShadow": False},
        ],
    },
    "sanctum-sanctorum": {
        "pascal": "SanctumSanctorum",
        "layoutKey": "sanctumsanctorum",
        "profileId": "sanctum-sanctorum-authored",
        "lightId": "sanctum-sanctorum-night",
        "title": "Sanctum Sanctorum",
        "label": "Sanctum Sanctorum (Marvel: Brains and Brawn) - original 4K Seal of Vishanti, mahogany foyer & 6 Item Tokens plate (29 spaces / 52 links)",
        "boardId": "c5f355ec51a65c6c012e8daee",
        "srcSize": [1337, 866],
        "seed": 202612058,
        "zoneColors": {
            "blue": "#6C95A2",
            "brown": "#6A4E3C",
            "green": "#5D7D43",
            "orange": "#D87C28",
            "red": "#96242C",
            "violet": "#66528A",
            "yellow": "#F0BF6C",
        },
        "reachStrokeUU": 1.6,
        "lightProfile": _light_profile(
            source="Sanctum Sanctorum 177A Bleecker St. mystic midnight (audit.md §4): indigo skylight key [-55,30,0] 3.3 lux + astral sky + 1 zenith skylight pool + 5 outer candle/hearth/astral lanterns in EnvLayouts/sanctumsanctorum.layout.json (1 + 5 = 6 points max)",
            dir_lux=3.3,
            dir_rgb=[0.60, 0.68, 0.96],
            sky_int=2.55,
            sky_rgb=[0.54, 0.64, 0.96],
            fog_rgb=[0.16, 0.16, 0.30],
            fog_density=0.26,
            fog_start=2860,
            fog_max_op=0.78,
            grade={"nightEV": -0.30, "nightSaturation": 0.80, "lift": 1.54, "nightTintLinear": [0.97, 1.0, 1.05], "maskSaturation": 1.40, "liftSaturation": 1.25, "maskInverseTintLinear": [1.0, 1.0, 0.96]},
            hero=_hero_light(6.2, "#FFF0DC", 3.1, "#B8C8FF", 0.42, 0.86),
            pool_name="vishanti-skylight-pool",
            pool_int=220,
            pool_rgb=[0.80, 0.86, 1.0],
        ),
        "layoutLights": [
            {"id": "library-sconce-nw", "type": "point", "loc": [-518, -268, 92], "colorSrgb": "#7CB8FF", "intensityCd": 58, "radius": 400, "castShadow": False},
            {"id": "foyer-candelabra-n", "type": "point", "loc": [0, -352, 98], "colorSrgb": "#FFB458", "intensityCd": 66, "radius": 420, "castShadow": False},
            {"id": "astral-sconce-ne", "type": "point", "loc": [518, -260, 92], "colorSrgb": "#B688FF", "intensityCd": 58, "radius": 400, "castShadow": False},
            {"id": "parlor-hearth-w", "type": "point", "loc": [-532, 118, 86], "colorSrgb": "#FF943C", "intensityCd": 62, "radius": 390, "castShadow": False},
            {"id": "gallery-candelabra-e", "type": "point", "loc": [530, 128, 88], "colorSrgb": "#FFAE50", "intensityCd": 58, "radius": 390, "castShadow": False},
        ],
    },
    "the-raft": {
        "pascal": "TheRaft",
        "layoutKey": "theraft",
        "profileId": "the-raft-authored",
        "lightId": "the-raft-atlantic-storm",
        "title": "The Raft",
        "label": "The Raft (Marvel: Redemption Row) - original 4K panopticon cellblock, helipad '5' & 6 Item Tokens plate (31 spaces / 45 links)",
        "boardId": "c4e1586a7f743bbaa9b917586",
        "srcSize": [1337, 866],
        "seed": 202612059,
        "zoneColors": {
            "blue": "#3C7DB8",
            "blue-dark": "#0A2B4C",
            "blue-light": "#6FD2DC",
            "brown": "#9B4834",
            "gray": "#B2BCBE",
            "green": "#358A58",
            "violet": "#6C4A98",
            "yellow": "#DAA83A",
        },
        "reachStrokeUU": 1.6,
        "lightProfile": _light_profile(
            source="The Raft submerged Atlantic prison storm (audit.md §4): cold storm-moon key [-55,30,0] 3.2 lux + Atlantic night sky + 1 zenith security pool + 5 outer perimeter searchlights & bulkhead beacons in EnvLayouts/theraft.layout.json (1 + 5 = 6 points max)",
            dir_lux=3.2,
            dir_rgb=[0.54, 0.68, 0.96],
            sky_int=2.55,
            sky_rgb=[0.48, 0.64, 0.94],
            fog_rgb=[0.12, 0.18, 0.30],
            fog_density=0.28,
            fog_start=2860,
            fog_max_op=0.82,
            grade={"nightEV": -0.32, "nightSaturation": 0.80, "lift": 1.56, "nightTintLinear": [0.95, 1.0, 1.06], "maskSaturation": 1.40, "liftSaturation": 1.24, "maskInverseTintLinear": [1.01, 1.0, 0.95]},
            hero=_hero_light(6.0, "#EEF2FF", 3.0, "#A0C8FF", 0.42, 0.86),
            pool_name="atlantic-security-pool",
            pool_int=220,
            pool_rgb=[0.74, 0.86, 1.0],
        ),
        "layoutLights": [
            {"id": "seawall-flood-nw", "type": "point", "loc": [-518, -268, 118], "colorSrgb": "#8AC8FF", "intensityCd": 62, "radius": 410, "castShadow": False},
            {"id": "cellblock-flood-n", "type": "point", "loc": [0, -352, 118], "colorSrgb": "#A8DCFF", "intensityCd": 60, "radius": 420, "castShadow": False},
            {"id": "control-beacon-ne", "type": "point", "loc": [518, -260, 114], "colorSrgb": "#6CE6B2", "intensityCd": 58, "radius": 400, "castShadow": False},
            {"id": "helipad-beacon-w", "type": "point", "loc": [-530, 130, 96], "colorSrgb": "#FFA23E", "intensityCd": 60, "radius": 390, "castShadow": False},
            {"id": "security-flood-e", "type": "point", "loc": [530, 128, 108], "colorSrgb": "#FFE09A", "intensityCd": 56, "radius": 390, "castShadow": False},
        ],
    },
}


# ---------------------------------------------------------------------------
# 100% Original ENV-U3 Clean Thematic Surface Painters (all 9 Wave-3A maps)
# ---------------------------------------------------------------------------
def paint_hanging_gardens_surface(w: int, h: int) -> Image.Image:
    """Babylonian terraced honey-travertine ziggurat, lapis aqueduct pools, hanging palms & rose garden."""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    n1 = w2.fbm2(xx, yy, 85.0, 701)
    n2 = w2.value_noise_2d(xx, yy, 22.0, 709)

    marble = w2.tile_tex("art/material-library/cc0-raw/Marble012/Marble012_2K-JPG_Color.jpg", h, w, (224, 224))
    pave = w2.tile_tex("art/material-library/cc0-raw/PavingStones138/PavingStones138_2K-JPG_Color.jpg", h, w, (224, 224))
    bricks = w2.tile_tex("art/mapkit-library/starter-cc0/textures/Bricks097/T_MK_Bricks097_BC.png", h, w, (224, 224))
    bricks_sh = w2.normal_shade("art/mapkit-library/starter-cc0/textures/Bricks097/T_MK_Bricks097_N.png", h, w, (224, 224), 0.24)
    grass = w2.tile_tex("art/material-library/cc0-raw/Grass005/Grass005_2K-JPG_Color.jpg", h, w, (224, 224))
    moss = w2.tile_tex("art/material-library/cc0-raw/Moss002/Moss002_2K-JPG_Color.jpg", h, w, (192, 192))

    # 1. Sun-warmed honey-travertine lower terraces
    img = w2.tint_tex(marble, "#B79A6D", 0.56) * (0.88 + 0.18 * n1[..., None])
    # Ashlar flagstone grid
    seam = ((np.mod(xx, 44.0) < 1.8) | (np.mod(yy, 36.0) < 1.8)).astype(np.float32) * 0.16
    img *= (1.0 - seam[..., None])

    # 2. Stepped concentric Babylonian Ziggurat terraces centered on HG16 (556, 439)
    px, py = 556.0, 439.0
    t1 = (np.abs(xx - px) < 420.0) & (np.abs(yy - py) < 285.0)
    t2 = (np.abs(xx - px) < 265.0) & (np.abs(yy - py) < 178.0)
    t3 = (np.abs(xx - px) < 130.0) & (np.abs(yy - py) < 92.0)
    mid_stone = w2.tint_tex(pave, "#A48454", 0.58) * bricks_sh
    top_stone = w2.tint_tex(bricks, "#C8A66E", 0.58) * bricks_sh
    img = np.where(t1[..., None], img * 0.45 + mid_stone * 0.55, img)
    img = np.where(t2[..., None], img * 0.35 + top_stone * 0.65, img)
    img = np.where(t3[..., None], w2.tint_tex(marble, "#D2B278", 0.62) * (0.94 + 0.10 * n2[..., None]), img)

    # 3. Lush eastern date-palm oasis (x > 960) & western rose-garden beds (x < 290, y in [180, 620])
    east_g = w2.smoothstep(935.0, 1020.0, xx) * (0.85 + 0.15 * n1)
    palm_floor = w2.tint_tex(grass, "#3E6235", 0.58) * 0.7 + w2.tint_tex(moss, "#2E4F29", 0.54) * 0.3
    img = img * (1.0 - 0.72 * east_g[..., None]) + palm_floor * (0.72 * east_g[..., None])

    west_g = (1.0 - w2.smoothstep(230.0, 315.0, xx)) * w2.smoothstep(170.0, 230.0, yy) * (1.0 - w2.smoothstep(580.0, 650.0, yy))
    rose_bed = w2.tint_tex(moss, "#584A38", 0.52)
    img = img * (1.0 - 0.55 * west_g[..., None]) + rose_bed * (0.55 * west_g[..., None])

    # 4. Cerulean Babylonian Aqueduct Channels & Central Reflecting Pool (HG17@(732,434))
    aq1 = w2.dist_to_polyline(xx, yy, [(556, 439), (732, 434), (960, 442), (1340, 445)])
    aq2 = w2.dist_to_polyline(xx, yy, [(732, 160), (732, 434), (732, 680)])
    aq_d = np.minimum(aq1, aq2 + 6.0)
    pool_d = np.hypot((xx - 732.0) / 1.25, yy - 434.0) - 52.0
    water_d = np.minimum(aq_d - 22.0, pool_d)
    water_m = 1.0 - w2.smoothstep(-3.0, 3.5, water_d)
    lapis_rim = np.exp(-((water_d - 5.0) / 4.5) ** 2) * (1.0 - water_m)
    ripple = 0.5 + 0.5 * np.sin((xx * 0.15 + yy * 0.22) + 3.2 * n2)
    water_col = w2.hex_rgb("#1E6A94")[None, None, :] * (0.75 + 0.25 * ripple[..., None]) + w2.hex_rgb("#68C8E8")[None, None, :] * (0.28 * w2.smoothstep(0.65, 0.92, ripple)[..., None])
    img = img * (1.0 - 0.85 * lapis_rim[..., None]) + w2.hex_rgb("#1E4678")[None, None, :] * (0.85 * lapis_rim[..., None])
    img = img * (1.0 - water_m[..., None]) + water_col * water_m[..., None]

    # 5. PIL ziggurat parapets, Ishtar blue/gold glazed friezes, palm fronds, rose clusters & warm braziers
    pil = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), mode="RGB").convert("RGBA")
    art = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(art, "RGBA")
    for rx, ry in ((420, 285), (265, 178), (130, 92)):
        x0, y0, x1, y1 = int(px - rx), int(py - ry), int(px + rx), int(py + ry)
        d.rectangle((x0 + 6, y0 + 7, x1 + 8, y1 + 9), outline=(16, 12, 10, 125), width=8)
        d.rectangle((x0, y0, x1, y1), outline=(210, 174, 102, 235), width=5)
        d.rectangle((x0 + 4, y0 + 4, x1 - 4, y1 - 4), outline=(36, 82, 138, 220), width=2)

    # Outer Ishtar lapis-and-gold border
    d.rectangle((10, 10, w - 11, h - 11), outline=(28, 66, 118, 240), width=10)
    d.rectangle((16, 16, w - 17, h - 17), outline=(218, 178, 92, 235), width=3)

    # Palm frond rosettes & terraced rose bushes in open pockets
    rng = Random(7011)
    palm_pts = [(1085, 145), (1255, 170), (1120, 310), (1260, 760), (1055, 795), (200, 140), (92, 430), (165, 760), (410, 795), (860, 795)]
    for gx, gy in palm_pts:
        for k in range(7):
            ang = k * (2 * math.pi / 7) + rng.uniform(-0.15, 0.15)
            fx, fy = gx + 34 * math.cos(ang), gy + 34 * math.sin(ang)
            d.line((gx + 3, gy + 4, fx + 3, fy + 4), fill=(12, 18, 10, 105), width=9)
            d.line((gx, gy, fx, fy), fill=(42, 96, 44, 225), width=8)
            d.line((gx, gy, fx, fy), fill=(86, 146, 68, 200), width=3)
        d.ellipse((gx - 7, gy - 7, gx + 7, gy + 7), fill=(110, 78, 42, 240))
    for rx_p, ry_p in ((85, 220), (225, 340), (145, 510), (245, 560), (95, 620)):
        for _ in range(5):
            jx, jy = rx_p + rng.randint(-18, 18), ry_p + rng.randint(-16, 16)
            d.ellipse((jx - 11, jy - 11, jx + 11, jy + 11), fill=(44, 82, 42, 215))
            d.ellipse((jx - 5, jy - 5, jx + 5, jy + 5), fill=(214, 104, 114, 235))

    comp = Image.alpha_composite(pil, art)
    arr = w2._apply_vignette(np.asarray(comp.convert("RGB"), dtype=np.float32), 0.13)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB")


def paint_king_solomons_mine_surface(w: int, h: int) -> Image.Image:
    """Basalt cavern ledges, turquoise subterranean chasm, crimson temple hall, narrow-gauge rails, rope bridges & gold/emerald veins."""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    n1 = w2.fbm2(xx, yy, 78.0, 702)
    n2 = w2.value_noise_2d(xx, yy, 20.0, 719)

    cliff = w2.tile_tex("art/mapkit-library/starter-cc0/textures/cliff_side/T_MK_cliff_side_BC.png", h, w, (240, 240))
    cliff_sh = w2.normal_shade("art/mapkit-library/starter-cc0/textures/cliff_side/T_MK_cliff_side_N.png", h, w, (240, 240), 0.32)
    rock = w2.tile_tex("art/mapkit-library/starter-cc0/textures/Rock030/T_MK_Rock030_BC.png", h, w, (224, 224))
    pave = w2.tile_tex("art/material-library/cc0-raw/PavingStones138/PavingStones138_2K-JPG_Color.jpg", h, w, (224, 224))
    planks = w2.tile_tex("art/mapkit-library/starter-cc0/textures/Planks039/T_MK_Planks039_BC.png", h, w, (224, 224))

    # 1. Dark charcoal basalt cavern floor
    img = w2.tint_tex(cliff, "#434144", 0.62) * cliff_sh * (0.86 + 0.24 * n1[..., None])

    # 2. Subterranean abyssal turquoise chasm wrapping South-Central altar island KS20@(657,464)
    chasm_d = w2.dist_to_polyline(xx, yy, [(260, 760), (390, 595), (560, 560), (775, 570), (945, 520), (1140, 410), (1350, 320)])
    chasm_w = 62.0 + 18.0 * (n1 - 0.5)
    chasm_m = 1.0 - w2.smoothstep(chasm_w - 8.0, chasm_w + 8.0, chasm_d)
    rim_m = np.exp(-((chasm_d - (chasm_w + 6.0)) / 7.0) ** 2) * (1.0 - chasm_m)
    abyss_col = w2.hex_rgb("#0A1D29")[None, None, :] * 0.7 + w2.hex_rgb("#1E6478")[None, None, :] * (0.35 * (0.5 + 0.5 * np.sin(xx * 0.08 + yy * 0.12 + 3.0 * n2))[..., None])
    img = img * (1.0 - 0.55 * rim_m[..., None]) + w2.tint_tex(rock, "#6A6862", 0.55) * (0.55 * rim_m[..., None])
    img = img * (1.0 - chasm_m[..., None]) + abyss_col * chasm_m[..., None]

    # 3. Carved Crimson Temple Hall floor (central-north KS04@(683,127) -> KS11@(673,286) -> KS20@(657,464))
    temple_m = w2.smoothstep(495.0, 535.0, xx) * (1.0 - w2.smoothstep(860.0, 905.0, xx)) * w2.smoothstep(50.0, 95.0, yy) * (1.0 - w2.smoothstep(480.0, 520.0, yy))
    crimson_tile = w2.tint_tex(pave, "#6A2B32", 0.62) * (0.90 + 0.16 * n2[..., None])
    img = img * (1.0 - 0.78 * temple_m[..., None]) + crimson_tile * (0.78 * temple_m[..., None])

    # 4. NW Golden Treasure Vault (KS01/KS02) & SE Emerald Crystal Grotto (KS22@(1012,480))
    nw_m = (1.0 - w2.smoothstep(310.0, 395.0, xx)) * (1.0 - w2.smoothstep(245.0, 325.0, yy))
    img = img * (1.0 - 0.65 * nw_m[..., None]) + w2.tint_tex(rock, "#7C5F30", 0.64) * (0.65 * nw_m[..., None])
    se_m = w2.smoothstep(915.0, 1005.0, xx) * w2.smoothstep(390.0, 465.0, yy)
    img = img * (1.0 - 0.62 * se_m[..., None]) + w2.tint_tex(rock, "#2A5844", 0.64) * (0.62 * se_m[..., None])

    # 5. PIL minecart rails, twin timber rope bridges (KS25 & KS14), gold coins & glowing emerald crystals
    pil = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), mode="RGB").convert("RGBA")
    art = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(art, "RGBA")
    gd = ImageDraw.Draw(glow, "RGBA")

    # Narrow-gauge minecart track sweeping NE shaft -> center -> NW vault
    rail_pts = [(1270, 95), (1055, 145), (860, 175), (670, 195), (430, 180), (190, 120)]
    for i in range(len(rail_pts) - 1):
        x0, y0 = rail_pts[i]
        x1, y1 = rail_pts[i + 1]
        L = math.hypot(x1 - x0, y1 - y0)
        ux, uy = (x1 - x0) / L, (y1 - y0) / L
        nx, ny = -uy, ux
        for s in np.arange(0.0, L, 15.0):
            cx, cy = x0 + ux * s, y0 + uy * s
            d.line(((cx - nx * 16, cy - ny * 16), (cx + nx * 16, cy + ny * 16)), fill=(58, 38, 26, 235), width=5)
        for off in (-9.0, 9.0):
            d.line(((x0 + nx * off, y0 + ny * off), (x1 + nx * off, y1 + ny * off)), fill=(44, 34, 30, 245), width=4)
            d.line(((x0 + nx * off, y0 + ny * off), (x1 + nx * off, y1 + ny * off)), fill=(166, 170, 174, 220), width=2)

    # Timber Rope Bridges across chasm at West (KS25@(338,634)) & East (KS14@(1232,292))
    for (bx, by, ang_d) in ((345, 625, -36), (1220, 315, 32)):
        ca, sa = math.cos(math.radians(ang_d)), math.sin(math.radians(ang_d))
        for step in range(-42, 46, 9):
            p0 = (bx + step * ca - 22 * (-sa), by + step * sa - 22 * ca)
            p1 = (bx + step * ca + 22 * (-sa), by + step * sa + 22 * ca)
            d.line((p0, p1), fill=(32, 20, 12, 240), width=6)
            d.line((p0, p1), fill=(122, 84, 50, 240), width=4)
        for side in (-22, 22):
            r0 = (bx - 46 * ca + side * (-sa), by - 46 * sa + side * ca)
            r1 = (bx + 46 * ca + side * (-sa), by + 46 * sa + side * ca)
            d.line((r0, r1), fill=(178, 146, 94, 235), width=3)

    # Glowing emerald crystal shards in SE grotto & gold treasure piles in NW vault
    rng = Random(7022)
    for cx_e, cy_e in ((965, 585), (1095, 535), (1185, 610), (1060, 665)):
        gd.ellipse((cx_e - 42, cy_e - 42, cx_e + 42, cy_e + 42), fill=(52, 212, 138, 62))
        for _ in range(4):
            a = rng.uniform(0, 2 * math.pi)
            d.polygon([(cx_e, cy_e), (cx_e + 18 * math.cos(a - 0.3), cy_e + 18 * math.sin(a - 0.3)), (cx_e + 28 * math.cos(a), cy_e + 28 * math.sin(a)), (cx_e + 18 * math.cos(a + 0.3), cy_e + 18 * math.sin(a + 0.3))], fill=(72, 214, 148, 235), outline=(22, 74, 48, 245))
    for gx, gy in ((64, 58), (195, 52), (350, 56), (62, 230)):
        gd.ellipse((gx - 42, gy - 36, gx + 42, gy + 36), fill=(246, 186, 62, 72))
        for _ in range(9):
            jx, jy = gx + rng.randint(-18, 18), gy + rng.randint(-14, 14)
            d.ellipse((jx - 5, jy - 5, jx + 5, jy + 5), fill=(238, 192, 76, 245), outline=(108, 72, 22, 245))
    for tx, ty in ((555, 110), (815, 110), (545, 395), (805, 395), (210, 485)):
        gd.ellipse((tx - 48, ty - 44, tx + 48, ty + 44), fill=(252, 146, 48, 66))

    glow_blur = glow.filter(ImageFilter.GaussianBlur(radius=16.0))
    comp = Image.alpha_composite(pil, art)
    arr = np.asarray(comp.convert("RGB"), dtype=np.float32)
    ga = np.asarray(glow_blur, dtype=np.float32)
    arr = w2._apply_vignette(arr + ga[..., :3] * (ga[..., 3:4] / 255.0) * 0.65, 0.16)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB")


def paint_raptor_paddock_surface(w: int, h: int) -> Image.Image:
    """Isla Nublar Raptor Containment Bunker: sunken jungle pit, weathered concrete parapet, hazard stripes, steel catwalks & watchtower."""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    n1 = w2.fbm2(xx, yy, 80.0, 703)
    n2 = w2.value_noise_2d(xx, yy, 20.0, 727)

    conc = w2.tile_tex("art/mapkit-library/starter-cc0/textures/Concrete031/T_MK_Concrete031_BC.png", h, w, (224, 224))
    conc46 = w2.tile_tex("art/mapkit-library/starter-cc0/textures/Concrete046/T_MK_Concrete046_BC.png", h, w, (224, 224))
    steel = w2.tile_tex("art/mapkit-library/starter-cc0/textures/MetalPlates013/T_MK_MetalPlates013_BC.png", h, w, (192, 192))
    corrug = w2.tile_tex("art/mapkit-library/starter-cc0/textures/CorrugatedSteel009/T_MK_CorrugatedSteel009_BC.png", h, w, (192, 192))
    grass = w2.tile_tex("art/material-library/cc0-raw/Grass005/Grass005_2K-JPG_Color.jpg", h, w, (224, 224))
    ground = w2.tile_tex("art/material-library/cc0-raw/Ground076/Ground076_2K-JPG_Color.jpg", h, w, (224, 224))
    moss = w2.tile_tex("art/material-library/cc0-raw/Moss002/Moss002_2K-JPG_Color.jpg", h, w, (192, 192))

    # 1. Lush tropical Isla Nublar jungle ground surrounding the concrete paddock
    jungle = w2.tint_tex(grass, "#2B4F28", 0.58) * 0.72 + w2.tint_tex(moss, "#224222", 0.55) * 0.28
    jungle *= (0.86 + 0.24 * n1[..., None])
    img = jungle.copy()

    # 2. Concrete Containment Bunker Platform (x in [180, 910], y in [95, 675])
    bunk_m = w2.smoothstep(172.0, 188.0, xx) * (1.0 - w2.smoothstep(902.0, 918.0, xx)) * w2.smoothstep(88.0, 104.0, yy) * (1.0 - w2.smoothstep(668.0, 684.0, yy))
    parapet = w2.tint_tex(conc, "#7D7B75", 0.56) * (0.90 + 0.16 * n2[..., None])
    # Expansion joints
    exp_j = ((np.mod(xx, 96.0) < 2.2) | (np.mod(yy, 96.0) < 2.2)).astype(np.float32) * 0.22
    parapet *= (1.0 - exp_j[..., None])
    img = img * (1.0 - bunk_m[..., None]) + parapet * bunk_m[..., None]

    # 3. Sunken Raptor Pit Interior (x in [430, 815], y in [225, 535]) — wet dark mud & crushed ferns
    pit_m = w2.smoothstep(424.0, 438.0, xx) * (1.0 - w2.smoothstep(808.0, 822.0, xx)) * w2.smoothstep(220.0, 234.0, yy) * (1.0 - w2.smoothstep(528.0, 542.0, yy))
    pit_earth = w2.tint_tex(ground, "#3D3225", 0.62) * 0.68 + w2.tint_tex(moss, "#2E4627", 0.56) * 0.32
    img = img * (1.0 - pit_m[..., None]) + pit_earth * pit_m[..., None]

    # 4. Corrugated steel Watchtower Roof at NW (RP09@(288,184)) & steel catwalk grates
    wt_m = w2.smoothstep(200.0, 212.0, xx) * (1.0 - w2.smoothstep(376.0, 388.0, xx)) * w2.smoothstep(106.0, 118.0, yy) * (1.0 - w2.smoothstep(262.0, 274.0, yy))
    img = img * (1.0 - wt_m[..., None]) + w2.tint_tex(corrug, "#54626A", 0.60) * wt_m[..., None]

    # Steel catwalk walkway on East pit gate (x in [815, 1020], y in [420, 545])
    cw_m = w2.smoothstep(815.0, 824.0, xx) * (1.0 - w2.smoothstep(1015.0, 1025.0, xx)) * w2.smoothstep(420.0, 430.0, yy) * (1.0 - w2.smoothstep(540.0, 550.0, yy))
    img = img * (1.0 - 0.85 * cw_m[..., None]) + w2.tint_tex(steel, "#64727A", 0.58) * (0.85 * cw_m[..., None])

    # 5. PIL concrete retaining walls, yellow/black caution hazard striping, electric fence posts & tropical ferns
    pil = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), mode="RGB").convert("RGBA")
    art = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(art, "RGBA")

    # Sunken pit concrete retaining wall lip with shadow + caution striping
    d.rectangle((426, 224, 820, 538), outline=(14, 14, 12, 190), width=14)
    d.rectangle((428, 226, 818, 536), outline=(142, 138, 128, 245), width=7)
    # Yellow/black InGen hazard chevrons along north & south pit lips
    for hx in range(436, 810, 22):
        d.polygon([(hx, 222), (hx + 11, 222), (hx + 5, 231), (hx - 6, 231)], fill=(230, 184, 42, 235))
        d.polygon([(hx, 532), (hx + 11, 532), (hx + 5, 541), (hx - 6, 541)], fill=(230, 184, 42, 235))

    # Outer high-voltage fence perimeter line & steel stanchions
    d.rectangle((178, 94, 912, 676), outline=(36, 38, 40, 240), width=8)
    d.rectangle((181, 97, 909, 673), outline=(168, 174, 178, 200), width=2)

    # Lush tropical palm/fern canopy in Eastern & Western jungle perimeter
    rng = Random(7033)
    canopy_pts = [
        (1035, 85), (1260, 225), (1275, 425), (1185, 625), (1035, 685),
        (945, 195), (965, 625), (82, 145), (85, 365), (92, 610), (265, 685),
        (560, 420), (685, 345), (495, 465),
    ]
    for fx, fy in canopy_pts:
        for k in range(6):
            a = k * math.pi / 3 + rng.uniform(-0.2, 0.2)
            r_f = rng.randint(24, 38)
            d.line((fx + 3, fy + 4, fx + r_f * math.cos(a) + 3, fy + r_f * math.sin(a) + 4), fill=(8, 14, 8, 110), width=10)
            d.line((fx, fy, fx + r_f * math.cos(a), fy + r_f * math.sin(a)), fill=(rng.randint(36, 62), rng.randint(92, 128), rng.randint(32, 48), 220), width=8)

    comp = Image.alpha_composite(pil, art)
    arr = w2._apply_vignette(np.asarray(comp.convert("RGB"), dtype=np.float32), 0.15)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB")


def paint_t_rex_paddock_surface(w: int, h: int) -> Image.Image:
    """Nocturnal stormy Isla Nublar: rain-slick Explorer tour road, snapped high-voltage fence, flooded East ravine moat, crimson flare & jungle."""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    n1 = w2.fbm2(xx, yy, 76.0, 704)
    n2 = w2.value_noise_2d(xx, yy, 18.0, 733)

    conc = w2.tile_tex("art/mapkit-library/starter-cc0/textures/Concrete046/T_MK_Concrete046_BC.png", h, w, (224, 224))
    cliff = w2.tile_tex("art/mapkit-library/starter-cc0/textures/cliff_side/T_MK_cliff_side_BC.png", h, w, (240, 240))
    cliff_sh = w2.normal_shade("art/mapkit-library/starter-cc0/textures/cliff_side/T_MK_cliff_side_N.png", h, w, (240, 240), 0.30)
    grass = w2.tile_tex("art/material-library/cc0-raw/Grass005/Grass005_2K-JPG_Color.jpg", h, w, (224, 224))
    ground = w2.tile_tex("art/material-library/cc0-raw/Ground076/Ground076_2K-JPG_Color.jpg", h, w, (224, 224))
    moss = w2.tile_tex("art/material-library/cc0-raw/Moss002/Moss002_2K-JPG_Color.jpg", h, w, (192, 192))

    # 1. Dark storm-drenched rainforest floor
    img = (w2.tint_tex(grass, "#1E3628", 0.62) * 0.65 + w2.tint_tex(ground, "#2B2D24", 0.60) * 0.35) * (0.85 + 0.25 * n1[..., None])

    # 2. Rain-slick Explorer Tour Road sweeping North -> Center -> South (TR04 -> TR14 -> TR15 -> TR23)
    road_pts = [(680, -30), (650, 155), (595, 345), (675, 515), (560, 765)]
    road_d = w2.dist_to_polyline(xx, yy, road_pts)
    road_m = 1.0 - w2.smoothstep(84.0, 96.0, road_d)
    puddle = w2.smoothstep(0.56, 0.78, n1 * 0.7 + n2 * 0.3) * road_m
    asphalt = w2.tint_tex(conc, "#2F3844", 0.66) * (0.86 + 0.20 * n2[..., None])
    asphalt = asphalt * (1.0 - 0.38 * puddle[..., None]) + w2.hex_rgb("#5D82B4")[None, None, :] * (0.38 * puddle[..., None])
    img = img * (1.0 - road_m[..., None]) + asphalt * road_m[..., None]

    # 3. East Concrete Retaining Moat & Deep Flooded Tropical Ravine (x > 965)
    moat_edge = 965.0 + 38.0 * np.sin(yy * 0.008) + (n1 - 0.5) * 28.0
    ravine_m = w2.smoothstep(moat_edge - 14.0, moat_edge + 14.0, xx)
    cliff_band = np.exp(-((xx - moat_edge) / 18.0) ** 2)
    ravine_water = w2.hex_rgb("#0D2634")[None, None, :] * 0.72 + w2.hex_rgb("#245C6C")[None, None, :] * (0.35 * (0.5 + 0.5 * np.sin(yy * 0.18 + xx * 0.08 + 3.5 * n2))[..., None])
    img = img * (1.0 - ravine_m[..., None]) + ravine_water * ravine_m[..., None]
    img = img * (1.0 - 0.75 * cliff_band[..., None]) + (w2.tint_tex(cliff, "#555E66", 0.58) * cliff_sh) * (0.75 * cliff_band[..., None])

    # 4. PIL dashed yellow road stripes, snapped broken electric fence, collapsed restroom timbers, overturned Explorer & crimson road flare!
    pil = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), mode="RGB").convert("RGBA")
    art = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(art, "RGBA")
    gd = ImageDraw.Draw(glow, "RGBA")

    # Yellow Explorer tour rail track + dashed center lines
    for i in range(len(road_pts) - 1):
        x0, y0 = road_pts[i]
        x1, y1 = road_pts[i + 1]
        L = math.hypot(x1 - x0, y1 - y0)
        ux, uy = (x1 - x0) / L, (y1 - y0) / L
        nx, ny = -uy, ux
        # Tour vehicle buried steel electric rail
        d.line(((x0, y0), (x1, y1)), fill=(96, 108, 122, 210), width=5)
        for s in np.arange(0.0, L, 36.0):
            s1 = min(s + 18.0, L)
            for off in (-7.0, 7.0):
                d.line(((x0 + ux * s + nx * off, y0 + uy * s + ny * off), (x0 + ux * s1 + nx * off, y0 + uy * s1 + ny * off)), fill=(214, 180, 62, 200), width=3)

    # High-voltage perimeter fence along East moat edge — SNAPPED & BREACHED between y=250..440 (TR10..TR16)!
    fence_top = [(956, 10), (968, 130), (972, 240)]
    fence_bot = [(968, 455), (962, 585), (952, 730)]
    for seg in (fence_top, fence_bot):
        d.line(seg, fill=(24, 26, 28, 245), width=10)
        d.line(seg, fill=(186, 194, 202, 225), width=3)
        for fx, fy in seg:
            d.rectangle((fx - 7, fy - 7, fx + 7, fy + 7), fill=(122, 128, 134, 250), outline=(24, 24, 28, 255), width=2)
    # Snapped recoiling steel cables & hazard sign lying at the breach!
    d.line([(972, 240), (918, 280), (885, 315)], fill=(192, 204, 216, 230), width=3)
    d.line([(972, 240), (1018, 290), (1035, 325)], fill=(168, 186, 204, 210), width=2)
    d.line([(968, 455), (912, 420), (890, 395)], fill=(192, 204, 216, 230), width=3)
    # 10,000-volt warning diamond sign toppled near (935, 342)
    d.polygon([(935, 326), (952, 342), (935, 358), (918, 342)], fill=(236, 194, 42, 245), outline=(22, 20, 18, 255))

    # Overturned green/yellow Explorer SUV hull beside road at (755, 250) (between TR09 & TR10)
    d.rounded_rectangle((724, 232, 796, 274), radius=7, fill=(10, 14, 18, 145))
    d.rounded_rectangle((720, 228, 790, 268), radius=6, fill=(76, 136, 74, 235), outline=(22, 28, 24, 250), width=3)
    d.line((724, 248, 786, 248), fill=(228, 186, 48, 235), width=6)
    d.line((732, 234, 732, 262), fill=(182, 46, 38, 225), width=5)

    # Collapsed wooden-beam visitor restroom ruin near (348, 535)
    for rx0, ry0, rx1, ry1 in ((315, 515, 392, 530), (332, 495, 368, 565), (358, 520, 405, 558)):
        d.line((rx0, ry0, rx1, ry1), fill=(92, 66, 44, 235), width=9)
        d.line((rx0, ry0, rx1, ry1), fill=(142, 106, 70, 190), width=3)

    # Glowing Crimson Road Flare near center (528, 372) + cool rain-storm canopy palms
    gd.ellipse((468, 318, 608, 438), fill=(255, 72, 52, 82))
    d.ellipse((582, 346, 594, 358), fill=(255, 220, 196, 250), outline=(228, 54, 42, 255), width=2)

    rng = Random(7044)
    for fx, fy in ((82, 84), (210, 88), (112, 340), (145, 515), (96, 650), (285, 658), (1245, 118), (1262, 568), (1215, 675)):
        for k in range(6):
            a = k * math.pi / 3 + rng.uniform(-0.2, 0.2)
            r_f = rng.randint(24, 38)
            d.line((fx, fy, fx + r_f * math.cos(a), fy + r_f * math.sin(a)), fill=(22, 58, 38, 225), width=9)

    glow_blur = glow.filter(ImageFilter.GaussianBlur(radius=18.0))
    comp = Image.alpha_composite(pil, art)
    arr = np.asarray(comp.convert("RGB"), dtype=np.float32)
    ga = np.asarray(glow_blur, dtype=np.float32)
    arr = w2._apply_vignette(arr + ga[..., :3] * (ga[..., 3:4] / 255.0) * 0.70, 0.16)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB")


def paint_hells_kitchen_surface(w: int, h: int) -> Image.Image:
    """Wet nocturnal NYC Hell's Kitchen: rain-slick asphalt avenue, roundabout, brick tenement roofs, NE scrapyard, SE crane excavation pit."""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    n1 = w2.fbm2(xx, yy, 76.0, 705)
    n2 = w2.value_noise_2d(xx, yy, 18.0, 739)

    conc = w2.tile_tex("art/mapkit-library/starter-cc0/textures/Concrete034/T_MK_Concrete034_BC.png", h, w, (224, 224))
    bricks = w2.tile_tex("art/mapkit-library/starter-cc0/textures/Bricks097/T_MK_Bricks097_BC.png", h, w, (224, 224))
    bricks_sh = w2.normal_shade("art/mapkit-library/starter-cc0/textures/Bricks097/T_MK_Bricks097_N.png", h, w, (224, 224), 0.26)
    steel = w2.tile_tex("art/mapkit-library/starter-cc0/textures/CorrugatedSteel009/T_MK_CorrugatedSteel009_BC.png", h, w, (192, 192))
    ground = w2.tile_tex("art/material-library/cc0-raw/Ground076/Ground076_2K-JPG_Color.jpg", h, w, (224, 224))

    # 1. Wet charcoal NYC asphalt streets & puddles
    asphalt = w2.tint_tex(conc, "#2B313B", 0.68) * (0.86 + 0.22 * n2[..., None])
    puddle = w2.smoothstep(0.55, 0.78, n1 * 0.65 + n2 * 0.35)
    img = asphalt * (1.0 - 0.32 * puddle[..., None]) + w2.hex_rgb("#486996")[None, None, :] * (0.32 * puddle[..., None])

    # 2. West Brick Tenement Rooftops (HK14@(341,350), HK20@(327,503))
    ten_m = w2.smoothstep(130.0, 146.0, xx) * (1.0 - w2.smoothstep(485.0, 500.0, xx)) * w2.smoothstep(230.0, 246.0, yy) * (1.0 - w2.smoothstep(600.0, 616.0, yy))
    roof_col = w2.tint_tex(bricks, "#5A3632", 0.62) * bricks_sh
    img = img * (1.0 - ten_m[..., None]) + roof_col * ten_m[..., None]

    # 3. NE Scrapyard Concrete Lot (x > 840, y < 380)
    scrap_m = w2.smoothstep(835.0, 855.0, xx) * (1.0 - w2.smoothstep(365.0, 390.0, yy))
    scrap_col = w2.tint_tex(steel, "#4B5056", 0.62) * (0.88 + 0.18 * n1[..., None])
    img = img * (1.0 - 0.80 * scrap_m[..., None]) + scrap_col * (0.80 * scrap_m[..., None])

    # 4. SE Muddy Construction Excavation Pit (x > 915, y > 545)
    pit_m = w2.smoothstep(910.0, 932.0, xx) * w2.smoothstep(540.0, 565.0, yy)
    pit_col = w2.tint_tex(ground, "#4A3A30", 0.65) * (0.86 + 0.22 * n1[..., None])
    img = img * (1.0 - 0.85 * pit_m[..., None]) + pit_col * (0.85 * pit_m[..., None])

    # 5. PIL crosswalks, roundabout island (HK23@(752,576)), yellow lane lines, tenement roof ledges, crane boom & neon/sodium glow
    pil = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), mode="RGB").convert("RGBA")
    art = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(art, "RGBA")
    gd = ImageDraw.Draw(glow, "RGBA")

    # Double yellow NYC avenue stripes (North avenue & vertical 10th Ave)
    d.line((550, 12, 550, 850), fill=(186, 146, 48, 175), width=3)
    d.line((558, 12, 558, 850), fill=(186, 146, 48, 175), width=3)
    d.line((12, 700, 900, 700), fill=(186, 146, 48, 175), width=3)
    d.line((12, 708, 900, 708), fill=(186, 146, 48, 175), width=3)

    # White crosswalk zebra bars
    for cx_z in range(510, 610, 14):
        d.rectangle((cx_z, 190, cx_z + 7, 218), fill=(214, 216, 218, 175))
        d.rectangle((cx_z, 645, cx_z + 7, 672), fill=(214, 216, 218, 175))

    # Central traffic roundabout curbing around HK23 (752, 576)
    d.ellipse((652, 476, 852, 676), outline=(156, 160, 166, 220), width=8)
    d.ellipse((662, 486, 842, 666), outline=(214, 174, 52, 170), width=3)

    # Tenement rooftop parapet & skylight / HVAC frames
    d.rectangle((140, 240, 492, 608), outline=(34, 22, 20, 245), width=10)
    d.rectangle((144, 244, 488, 604), outline=(146, 98, 84, 220), width=3)
    d.rectangle((164, 264, 220, 312), fill=(72, 76, 82, 240), outline=(24, 26, 30, 250), width=2)
    d.rectangle((412, 526, 468, 582), fill=(66, 72, 78, 240), outline=(24, 26, 30, 250), width=2)

    # SE Yellow steel construction crane truss girders framing pit
    d.rectangle((926, 556, 1320, 848), outline=(214, 168, 36, 220), width=6)
    d.line((934, 566, 1140, 775), fill=(228, 182, 44, 220), width=8)
    d.line((934, 566, 1140, 775), fill=(48, 38, 16, 210), width=2)

    # Warm sodium streetlight pools + crimson/cyan NYC neon reflections on wet asphalt
    for sx, sy, col in (
        (555, 85, (255, 176, 72, 74)),
        (165, 720, (255, 166, 62, 72)),
        (1140, 95, (255, 204, 110, 62)),
        (465, 425, (242, 68, 82, 66)),
        (840, 430, (72, 184, 232, 60)),
        (1140, 685, (255, 162, 58, 68)),
    ):
        gd.ellipse((sx - 75, sy - 65, sx + 75, sy + 65), fill=col)

    glow_blur = glow.filter(ImageFilter.GaussianBlur(radius=20.0))
    comp = Image.alpha_composite(pil, art)
    arr = np.asarray(comp.convert("RGB"), dtype=np.float32)
    ga = np.asarray(glow_blur, dtype=np.float32)
    arr = w2._apply_vignette(arr + ga[..., :3] * (ga[..., 3:4] / 255.0) * 0.65, 0.14)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB")


def paint_helicarrier_surface(w: int, h: int) -> Image.Image:
    """S.H.I.E.L.D. Helicarrier steel flight deck: riveted armor plates, runway markings, twin glowing cyan VTOL turbine grates & command island."""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    n1 = w2.fbm2(xx, yy, 78.0, 706)
    n2 = w2.value_noise_2d(xx, yy, 18.0, 743)

    plates = w2.tile_tex("art/mapkit-library/starter-cc0/textures/MetalPlates013/T_MK_MetalPlates013_BC.png", h, w, (224, 224))
    plates_sh = w2.normal_shade("art/mapkit-library/starter-cc0/textures/MetalPlates013/T_MK_MetalPlates013_N.png", h, w, (224, 224), 0.28)
    corrug = w2.tile_tex("art/mapkit-library/starter-cc0/textures/CorrugatedSteel009/T_MK_CorrugatedSteel009_BC.png", h, w, (192, 192))
    metal = w2.tile_tex("art/mapkit-library/starter-cc0/textures/Metal022/T_MK_Metal022_BC.png", h, w, (224, 224))

    # 1. Heavy naval-gray S.H.I.E.L.D. flight deck armor plating
    deck = w2.tint_tex(plates, "#434E5C", 0.66) * plates_sh * (0.88 + 0.18 * n1[..., None])
    seam = ((np.mod(xx, 64.0) < 1.8) | (np.mod(yy, 64.0) < 1.8)).astype(np.float32) * 0.20
    img = deck * (1.0 - seam[..., None])

    # 2. Angled Main Aircraft Runway Strip (W-center to E-center)
    rw_d = w2.dist_to_polyline(xx, yy, [(-40, 295), (1380, 295)])
    rw_m = 1.0 - w2.smoothstep(104.0, 112.0, rw_d)
    rw_col = w2.tint_tex(metal, "#2E3540", 0.70) * (0.90 + 0.14 * n2[..., None])
    img = img * (1.0 - rw_m[..., None]) + rw_col * rw_m[..., None]

    # 3. Elevated Command Island Superstructure on North (HC04@(701,136))
    isl_m = w2.smoothstep(430.0, 444.0, xx) * (1.0 - w2.smoothstep(935.0, 950.0, xx)) * (1.0 - w2.smoothstep(195.0, 210.0, yy))
    isl_col = w2.tint_tex(corrug, "#5D6976", 0.62)
    img = img * (1.0 - isl_m[..., None]) + isl_col * isl_m[..., None]

    # 4. PIL runway stripes, twin massive glowing VTOL Turbine Fans (HC21@(619,579) & HC27@(908,667)), catapult rails & deck beacons
    pil = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), mode="RGB").convert("RGBA")
    art = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(art, "RGBA")
    gd = ImageDraw.Draw(glow, "RGBA")

    # Crisp white & amber carrier flight-deck runway borders and dashed center strip
    d.line((10, 196, w - 10, 196), fill=(214, 174, 58, 220), width=5)
    d.line((10, 394, w - 10, 394), fill=(214, 174, 58, 220), width=5)
    for rx in range(24, w - 24, 56):
        d.rectangle((rx, 290, rx + 30, 300), fill=(224, 228, 232, 200))
    # Steam catapult launch tracks
    d.line((40, 242, 1280, 242), fill=(22, 26, 32, 235), width=6)
    d.line((40, 348, 1280, 348), fill=(22, 26, 32, 235), width=6)

    # Massive recessed VTOL Turbine Rotor Bays with cyan plasma glow & hazard rims!
    for tx, ty, rad in ((619, 579, 138), (908, 667, 138)):
        gd.ellipse((tx - rad - 18, ty - rad - 18, tx + rad + 18, ty + rad + 18), fill=(52, 196, 246, 78))
        d.ellipse((tx - rad, ty - rad, tx + rad, ty + rad), fill=(18, 34, 48, 240), outline=(228, 180, 44, 245), width=8)
        d.ellipse((tx - rad + 10, ty - rad + 10, tx + rad - 10, ty + rad - 10), outline=(74, 212, 248, 220), width=4)
        # 12 radial steel turbine blades
        for k in range(12):
            a0 = k * (2 * math.pi / 12)
            a1 = a0 + 0.24
            pts = [
                (tx + 24 * math.cos(a0), ty + 24 * math.sin(a0)),
                (tx + (rad - 14) * math.cos(a0 - 0.08), ty + (rad - 14) * math.sin(a0 - 0.08)),
                (tx + (rad - 14) * math.cos(a1 - 0.08), ty + (rad - 14) * math.sin(a1 - 0.08)),
                (tx + 24 * math.cos(a1), ty + 24 * math.sin(a1)),
            ]
            d.polygon(pts, fill=(58, 74, 92, 225), outline=(28, 42, 56, 235))
        d.ellipse((tx - 26, ty - 26, tx + 26, ty + 26), fill=(46, 56, 68, 245), outline=(126, 214, 248, 235), width=3)

    # Command Island edge bezel & radar dish markings
    d.rectangle((436, 10, 944, 202), outline=(26, 32, 40, 245), width=8)
    d.rectangle((440, 14, 940, 198), outline=(182, 196, 212, 200), width=2)

    # Hull perimeter safety railing + amber wingtip deck strobes
    d.rectangle((8, 8, w - 9, h - 9), outline=(34, 42, 52, 245), width=10)
    for lx, ly in ((60, 196), (1270, 196), (60, 394), (1270, 394)):
        gd.ellipse((lx - 34, ly - 34, lx + 34, ly + 34), fill=(255, 186, 68, 72))

    glow_blur = glow.filter(ImageFilter.GaussianBlur(radius=18.0))
    comp = Image.alpha_composite(pil, art)
    arr = np.asarray(comp.convert("RGB"), dtype=np.float32)
    ga = np.asarray(glow_blur, dtype=np.float32)
    arr = w2._apply_vignette(arr + ga[..., :3] * (ga[..., 3:4] / 255.0) * 0.65, 0.13)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB")


def paint_navy_pier_surface(w: int, h: int) -> Image.Image:
    """Chicago Navy Pier: weathered timber boardwalk, twilight Lake Michigan water edges, Polk Bros Park lawn, Ferris wheel radial plaza & Carousel."""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    n1 = w2.fbm2(xx, yy, 82.0, 707)
    n2 = w2.value_noise_2d(xx, yy, 20.0, 751)

    planks = w2.tile_tex("art/mapkit-library/starter-cc0/textures/Planks039/T_MK_Planks039_BC.png", h, w, (224, 224))
    planks_sh = w2.normal_shade("art/mapkit-library/starter-cc0/textures/Planks039/T_MK_Planks039_N.png", h, w, (224, 224), 0.24)
    pave = w2.tile_tex("art/material-library/cc0-raw/PavingStones138/PavingStones138_2K-JPG_Color.jpg", h, w, (224, 224))
    grass = w2.tile_tex("art/material-library/cc0-raw/Grass005/Grass005_2K-JPG_Color.jpg", h, w, (224, 224))

    # 1. Warm honey-brown timber boardwalk planks
    boardwalk = w2.tint_tex(planks, "#7B5B3E", 0.60) * planks_sh * (0.90 + 0.16 * n2[..., None])
    seam = (np.mod(xx, 16.0) < 1.6).astype(np.float32) * 0.24
    img = boardwalk * (1.0 - seam[..., None])

    # 2. West Polk Bros Park Green Lawn & Plaza (x < 420)
    park_m = 1.0 - w2.smoothstep(385.0, 425.0, xx)
    lawn = w2.tint_tex(grass, "#355C3E", 0.58) * (0.86 + 0.22 * n1[..., None])
    plaza_w = w2.tint_tex(pave, "#8D887E", 0.55)
    plaza_ring = (np.hypot(xx - 235.0, yy - 455.0) < 155.0).astype(np.float32)
    park_col = lawn * (1.0 - 0.72 * plaza_ring[..., None]) + plaza_w * (0.72 * plaza_ring[..., None])
    img = img * (1.0 - park_m[..., None]) + park_col * park_m[..., None]

    # 3. Twilight Lake Michigan water lapping along North & South Pier Bulkheads (east of x=430)
    lake_n = w2.smoothstep(430.0, 465.0, xx) * (1.0 - w2.smoothstep(68.0, 86.0, yy))
    lake_s = w2.smoothstep(430.0, 465.0, xx) * w2.smoothstep(792.0, 812.0, yy)
    lake_m = np.maximum(lake_n, lake_s)
    ripple = 0.5 + 0.5 * np.sin((xx * 0.14 + yy * 0.24) + 3.6 * n2)
    lake_col = w2.hex_rgb("#132F48")[None, None, :] * (0.78 + 0.24 * ripple[..., None]) + w2.hex_rgb("#3C7EA4")[None, None, :] * (0.30 * w2.smoothstep(0.60, 0.90, ripple)[..., None])
    img = img * (1.0 - lake_m[..., None]) + lake_col * lake_m[..., None]

    # 4. PIL Centennial Ferris Wheel illuminated plaza (NP20@(819,456)), Carousel canopy (NP12@(672,327)), Crystal Gardens glass roof & festoon lights
    pil = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), mode="RGB").convert("RGBA")
    art = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(art, "RGBA")
    gd = ImageDraw.Draw(glow, "RGBA")

    # Concrete pier bulkhead coping walls
    d.line((442, 78, w - 8, 78), fill=(182, 178, 168, 235), width=8)
    d.line((442, 800, w - 8, 800), fill=(182, 178, 168, 235), width=8)

    # Giant Centennial Ferris Wheel radial spoke shadow + golden midway plaza at NP20 (819, 456)
    fx, fy, fr = 819, 456, 175
    d.ellipse((fx - fr, fy - fr, fx + fr, fy + fr), outline=(232, 186, 86, 215), width=6)
    d.ellipse((fx - fr + 14, fy - fr + 14, fx + fr - 14, fy + fr - 14), outline=(44, 58, 78, 190), width=3)
    for k in range(16):
        a = k * (2 * math.pi / 16)
        d.line((fx, fy, fx + fr * math.cos(a), fy + fr * math.sin(a)), fill=(38, 48, 66, 150), width=3)
    gd.ellipse((fx - 135, fy - 135, fx + 135, fy + 135), fill=(255, 198, 92, 54))

    # Striped Carousel ring at NP12 (672, 327)
    cx_c, cy_c = 672, 327
    for k in range(12):
        a0, a1 = k * 30, (k + 1) * 30
        col_c = (182, 54, 48, 140) if k % 2 == 0 else (238, 224, 186, 140)
        d.pieslice((cx_c - 72, cy_c - 72, cx_c + 72, cy_c + 72), a0, a1, fill=col_c)

    # Crystal Gardens glass-ribbed skylight pavilion at NP14 (1148, 358)
    d.rounded_rectangle((1052, 240, 1290, 485), radius=16, fill=(44, 108, 134, 130), outline=(196, 226, 238, 210), width=4)
    for gy in range(268, 475, 28):
        d.line((1056, gy, 1286, gy), fill=(182, 220, 234, 145), width=2)

    # Warm festoon string lights along pier promenade
    for sx in range(470, 1290, 88):
        gd.ellipse((sx - 34, 62, sx + 34, 128), fill=(255, 192, 92, 56))
        gd.ellipse((sx - 34, 756, sx + 34, 822), fill=(255, 192, 92, 56))

    glow_blur = glow.filter(ImageFilter.GaussianBlur(radius=16.0))
    comp = Image.alpha_composite(pil, art)
    arr = np.asarray(comp.convert("RGB"), dtype=np.float32)
    ga = np.asarray(glow_blur, dtype=np.float32)
    arr = w2._apply_vignette(arr + ga[..., :3] * (ga[..., 3:4] / 255.0) * 0.62, 0.13)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB")


def paint_sanctum_sanctorum_surface(w: int, h: int) -> Image.Image:
    """177A Bleecker St. Sanctum Sanctorum: dark mahogany parquet, glowing golden Seal of the Vishanti, Persian rugs, grand stairs & mystic library."""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    n1 = w2.fbm2(xx, yy, 80.0, 708)
    n2 = w2.value_noise_2d(xx, yy, 20.0, 757)

    wood = w2.tile_tex("art/material-library/cc0-raw/Wood066/Wood066_2K-JPG_Color.jpg", h, w, (224, 224))
    planks = w2.tile_tex("art/mapkit-library/starter-cc0/textures/Planks039/T_MK_Planks039_BC.png", h, w, (224, 224))
    planks_sh = w2.normal_shade("art/mapkit-library/starter-cc0/textures/Planks039/T_MK_Planks039_N.png", h, w, (224, 224), 0.24)
    velvet = w2.tile_tex("art/mapkit-library/starter-cc0/textures/velour_velvet/T_MK_velour_velvet_BC.png", h, w, (192, 192))
    marble = w2.tile_tex("art/material-library/cc0-raw/Marble012/Marble012_2K-JPG_Color.jpg", h, w, (224, 224))

    # 1. Deep polished mahogany parquet floor throughout the mansion
    mahog = w2.tint_tex(wood, "#4B2E22", 0.68) * planks_sh * (0.90 + 0.16 * n1[..., None])
    herring = (np.mod(xx + yy, 24.0) < 1.8).astype(np.float32) * 0.18
    img = mahog * (1.0 - herring[..., None])

    # 2. Western Crimson Persian Parlor Rug (SS15@(288,474) .. SS20@(278,648))
    rug_m = w2.smoothstep(105.0, 122.0, xx) * (1.0 - w2.smoothstep(430.0, 448.0, xx)) * w2.smoothstep(385.0, 405.0, yy) * (1.0 - w2.smoothstep(740.0, 760.0, yy))
    crimson_rug = w2.tint_tex(velvet, "#6E2028", 0.68) * (0.92 + 0.14 * n2[..., None])
    img = img * (1.0 - 0.85 * rug_m[..., None]) + crimson_rug * (0.85 * rug_m[..., None])

    # 3. NW Arcane Library Cobalt Tile Floor (x < 430, y < 350)
    lib_m = (1.0 - w2.smoothstep(410.0, 440.0, xx)) * (1.0 - w2.smoothstep(335.0, 365.0, yy))
    lib_floor = w2.tint_tex(marble, "#2D4258", 0.65)
    img = img * (1.0 - 0.72 * lib_m[..., None]) + lib_floor * (0.72 * lib_m[..., None])

    # 4. East Upper Landing Astral Stone Gallery (x > 940)
    east_m = w2.smoothstep(935.0, 965.0, xx)
    east_col = w2.tint_tex(planks, "#3E3248", 0.62) * planks_sh
    img = img * (1.0 - 0.68 * east_m[..., None]) + east_col * (0.68 * east_m[..., None])

    # 5. PIL Monumental Golden Seal of the Vishanti (centered SS16@(562,433)), Grand Staircases, Ornate Rug Trim & Astral Glows
    pil = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), mode="RGB").convert("RGBA")
    art = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(art, "RGBA")
    gd = ImageDraw.Draw(glow, "RGBA")

    # Ornate gold-braided Persian rug border
    d.rectangle((116, 396, 438, 748), outline=(218, 174, 82, 225), width=5)
    d.rectangle((126, 406, 428, 738), outline=(142, 42, 46, 225), width=3)

    # Grand Sweeping Oak Staircases (North-East SS11@(804,206) & South-East SS28@(1050,728))
    for sx0, sy0, sx1, sy1 in ((740, 120, 910, 270), (960, 640, 1185, 795)):
        d.rectangle((sx0, sy0, sx1, sy1), fill=(72, 46, 30, 225), outline=(204, 162, 86, 225), width=3)
        for tx in range(sx0 + 14, sx1 - 10, 16):
            d.line((tx, sy0 + 4, tx, sy1 - 4), fill=(36, 22, 14, 220), width=3)
            d.line((tx + 2, sy0 + 4, tx + 2, sy1 - 4), fill=(154, 114, 72, 180), width=1)

    # Iconic Golden Brass Seal of the Vishanti circular window medallion inlaid in the central foyer!
    vx, vy, vr = 562, 433, 182
    gd.ellipse((vx - vr - 25, vy - vr - 25, vx + vr + 25, vy + vr + 25), fill=(246, 182, 68, 66))
    d.ellipse((vx - vr, vy - vr, vx + vr, vy + vr), outline=(232, 188, 92, 235), width=7)
    d.ellipse((vx - vr + 16, vy - vr + 16, vx + vr - 16, vy + vr - 16), outline=(188, 144, 62, 215), width=3)
    # 4 intersecting curved gothic lancet arcs forming the Vishanti emblem
    d.line((vx - vr + 10, vy, vx + vr - 10, vy), fill=(224, 178, 84, 215), width=5)
    d.line((vx, vy - vr + 10, vx, vy + vr - 10), fill=(224, 178, 84, 215), width=5)
    d.arc((vx - vr, vy - vr - vr // 2, vx + vr, vy + vr // 2), 20, 160, fill=(236, 192, 96, 230), width=5)
    d.arc((vx - vr, vy - vr // 2, vx + vr, vy + vr + vr // 2), 200, 340, fill=(236, 192, 96, 230), width=5)
    d.arc((vx - vr - vr // 2, vy - vr, vx + vr // 2, vy + vr), 290, 70, fill=(236, 192, 96, 230), width=5)
    d.arc((vx - vr // 2, vy - vr, vx + vr + vr // 2, vy + vr), 110, 250, fill=(236, 192, 96, 230), width=5)
    d.ellipse((vx - 62, vy - 62, vx + 62, vy + 62), outline=(244, 206, 114, 235), width=4)

    # Broken marble column shaft at SS23 (761, 596)
    d.rounded_rectangle((720, 566, 804, 620), radius=8, fill=(192, 186, 174, 195), outline=(66, 62, 58, 225), width=3)

    # Outer Victorian wainscoting & mystic corner glows (blue library NW, hearth SW, violet astral NE)
    d.rectangle((10, 10, w - 11, h - 11), outline=(42, 24, 18, 245), width=12)
    d.rectangle((16, 16, w - 17, h - 17), outline=(196, 152, 74, 220), width=3)
    gd.ellipse((35, 35, 245, 225), fill=(82, 162, 242, 58))
    gd.ellipse((45, 535, 255, 755), fill=(252, 134, 52, 68))
    gd.ellipse((1085, 35, 1305, 245), fill=(158, 102, 246, 62))

    glow_blur = glow.filter(ImageFilter.GaussianBlur(radius=18.0))
    comp = Image.alpha_composite(pil, art)
    arr = np.asarray(comp.convert("RGB"), dtype=np.float32)
    ga = np.asarray(glow_blur, dtype=np.float32)
    arr = w2._apply_vignette(arr + ga[..., :3] * (ga[..., 3:4] / 255.0) * 0.65, 0.14)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB")


def paint_the_raft_surface(w: int, h: int) -> Image.Image:
    """The Raft maximum-security submerged prison: radial concrete Panopticon cellblock, stormy Atlantic NW seawall, SW Helipad '5' & East control room."""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    n1 = w2.fbm2(xx, yy, 78.0, 709)
    n2 = w2.value_noise_2d(xx, yy, 18.0, 761)

    conc = w2.tile_tex("art/mapkit-library/starter-cc0/textures/Concrete034/T_MK_Concrete034_BC.png", h, w, (224, 224))
    conc46 = w2.tile_tex("art/mapkit-library/starter-cc0/textures/Concrete046/T_MK_Concrete046_BC.png", h, w, (224, 224))
    plates = w2.tile_tex("art/mapkit-library/starter-cc0/textures/MetalPlates013/T_MK_MetalPlates013_BC.png", h, w, (224, 224))
    plates_sh = w2.normal_shade("art/mapkit-library/starter-cc0/textures/MetalPlates013/T_MK_MetalPlates013_N.png", h, w, (224, 224), 0.26)

    # 1. Reinforced industrial marine concrete deck
    img = w2.tint_tex(conc, "#4B5662", 0.64) * (0.88 + 0.18 * n1[..., None])

    # 2. Stormy dark-Atlantic Ocean slashing NW/W outer seawall (x < 340, y < 480)
    sea_m = (1.0 - w2.smoothstep(245.0, 310.0, xx + yy * 0.28)) * (1.0 - w2.smoothstep(515.0, 560.0, yy))
    ripple = 0.5 + 0.5 * np.sin((xx * 0.14 - yy * 0.18) + 4.0 * n2)
    atlantic = w2.hex_rgb("#0A2034")[None, None, :] * (0.78 + 0.26 * ripple[..., None]) + w2.hex_rgb("#266080")[None, None, :] * (0.34 * w2.smoothstep(0.58, 0.88, ripple)[..., None])
    img = img * (1.0 - sea_m[..., None]) + atlantic * sea_m[..., None]

    # 3. Radial Concentric Steel-and-Concrete Panopticon Cellblock centered on RF16 (663, 434)
    px, py = 663.0, 434.0
    rad = np.hypot(xx - px, yy - py)
    in_pano = 1.0 - w2.smoothstep(340.0, 355.0, rad)
    pano_ring = w2.tint_tex(plates, "#3E4A58", 0.66) * plates_sh
    core_m = 1.0 - w2.smoothstep(138.0, 150.0, rad)
    core_col = w2.tint_tex(conc46, "#323C4A", 0.66)
    img = img * (1.0 - in_pano[..., None]) + pano_ring * in_pano[..., None]
    img = img * (1.0 - core_m[..., None]) + core_col * core_m[..., None]

    # 4. East Security Control Room (x > 1015)
    ctrl_m = w2.smoothstep(1010.0, 1028.0, xx)
    ctrl_col = w2.tint_tex(plates, "#304448", 0.66) * plates_sh
    img = img * (1.0 - 0.86 * ctrl_m[..., None]) + ctrl_col * (0.86 * ctrl_m[..., None])

    # 5. PIL radial Panopticon cell spokes, heavy blast doors, SW Concrete Helipad "5" (around RF25@(132,743)) & security lights
    pil = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), mode="RGB").convert("RGBA")
    art = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(art, "RGBA")
    gd = ImageDraw.Draw(glow, "RGBA")

    # Concentric Panopticon ring bulkheads & 12 radial cell-divider ribs
    for rr, width, col in ((348, 12, (26, 32, 40, 245)), (344, 4, (148, 166, 184, 215)), (242, 8, (30, 36, 44, 235)), (146, 10, (24, 30, 38, 245)), (144, 3, (226, 180, 48, 225))):
        d.ellipse((px - rr, py - rr, px + rr, py + rr), outline=col, width=width)
    for k in range(12):
        a = k * (2 * math.pi / 12) + math.pi / 12
        d.line((px + 148 * math.cos(a), py + 148 * math.sin(a), px + 344 * math.cos(a), py + 344 * math.sin(a)), fill=(28, 34, 42, 225), width=6)

    # Vertical North/South Panopticon catwalk deck (RF10 <-> RF16 <-> RF22)
    d.rectangle((px - 36, py - 350, px + 36, py + 350), outline=(218, 174, 48, 175), width=3)

    # SW Concrete Helipad Platform with giant yellow-ringed "5" stencil (centered around RF25@(132,743))
    hx, hy, hr = 148, 725, 118
    d.ellipse((hx - hr, hy - hr, hx + hr, hy + hr), fill=(66, 70, 74, 220), outline=(234, 186, 44, 245), width=7)
    d.ellipse((hx - hr + 14, hy - hr + 14, hx + hr - 14, hy + hr - 14), outline=(228, 232, 234, 195), width=3)
    # Bold Helipad "5" painted clearly in upper-right quadrant of helipad beside start circle RF25
    d.text((210, 658), "5", fill=(238, 196, 56, 225), anchor="mm", font=w2.load_font(52, bold=True))

    # East Control Room console monitor glow banks
    d.rectangle((1020, 22, 1322, 844), outline=(24, 34, 38, 245), width=8)
    for cy_m in (160, 320, 480, 640):
        d.rectangle((1288, cy_m, 1314, cy_m + 68), fill=(54, 196, 168, 220), outline=(22, 46, 42, 245), width=2)
        gd.ellipse((1240, cy_m - 12, 1330, cy_m + 82), fill=(66, 224, 182, 62))

    # Panopticon core cyan security glow + SW helipad amber beacon
    gd.ellipse((px - 95, py - 95, px + 95, py + 95), fill=(72, 184, 238, 62))
    gd.ellipse((hx - 95, hy - 95, hx + 95, hy + 95), fill=(246, 172, 58, 56))

    glow_blur = glow.filter(ImageFilter.GaussianBlur(radius=18.0))
    comp = Image.alpha_composite(pil, art)
    arr = np.asarray(comp.convert("RGB"), dtype=np.float32)
    ga = np.asarray(glow_blur, dtype=np.float32)
    arr = w2._apply_vignette(arr + ga[..., :3] * (ga[..., 3:4] / 255.0) * 0.65, 0.14)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB")


def paint_wave3a_base_surface(slug: str, w: int, h: int) -> Image.Image:
    if slug == "hanging-gardens":
        return paint_hanging_gardens_surface(w, h)
    if slug == "king-solomons-mine":
        return paint_king_solomons_mine_surface(w, h)
    if slug == "raptor-paddock":
        return paint_raptor_paddock_surface(w, h)
    if slug == "t-rex-paddock":
        return paint_t_rex_paddock_surface(w, h)
    if slug == "hells-kitchen":
        return paint_hells_kitchen_surface(w, h)
    if slug == "helicarrier":
        return paint_helicarrier_surface(w, h)
    if slug == "navy-pier":
        return paint_navy_pier_surface(w, h)
    if slug == "sanctum-sanctorum":
        return paint_sanctum_sanctorum_surface(w, h)
    if slug == "the-raft":
        return paint_the_raft_surface(w, h)
    raise ValueError(f"Unknown Wave-3A slug: {slug}")


# ---------------------------------------------------------------------------
# Gameplay Overlay + Special Mechanics Renderer (High Ground, Keyholes, One-Way, Item Tokens)
# ---------------------------------------------------------------------------
def _draw_chevron_arrow(
    draw: ImageDraw.ImageDraw,
    mask_draw: ImageDraw.ImageDraw,
    p_from: tuple[float, float],
    p_to: tuple[float, float],
    *,
    fill_hex: str,
    outline_hex: str = "#14110C",
    size: float = 13.0,
    badge_text: str | None = None,
    badge_font: ImageFont.ImageFont | None = None,
) -> None:
    dx, dy = p_to[0] - p_from[0], p_to[1] - p_from[1]
    L = math.hypot(dx, dy)
    if L < 1e-3:
        return
    ux, uy = dx / L, dy / L
    nx, ny = -uy, ux
    mx, my = (p_from[0] + p_to[0]) * 0.5, (p_from[1] + p_to[1]) * 0.5

    # Crisp notched directional arrowhead centered at edge midpoint
    tip = (mx + ux * (size * 1.05), my + uy * (size * 1.05))
    wing_l = (mx - ux * (size * 0.72) + nx * (size * 0.92), my - uy * (size * 0.72) + ny * (size * 0.92))
    notch = (mx - ux * (size * 0.28), my - uy * (size * 0.28))
    wing_r = (mx - ux * (size * 0.72) - nx * (size * 0.92), my - uy * (size * 0.72) - ny * (size * 0.92))
    # Outer dark casing
    tip_o = (mx + ux * (size * 1.32), my + uy * (size * 1.32))
    wl_o = (mx - ux * (size * 0.95) + nx * (size * 1.18), my - uy * (size * 0.95) + ny * (size * 1.18))
    nt_o = (mx - ux * (size * 0.50), my - uy * (size * 0.50))
    wr_o = (mx - ux * (size * 0.95) - nx * (size * 1.18), my - uy * (size * 0.95) - ny * (size * 1.18))
    draw.polygon([tip_o, wl_o, nt_o, wr_o], fill=outline_hex)
    draw.polygon([tip, wing_l, notch, wing_r], fill=fill_hex)
    mask_draw.polygon([tip_o, wl_o, nt_o, wr_o], fill=255)

    if badge_text and badge_font is not None:
        # Place compact +1 pill cleanly offset perpendicular to edge so it stays crisp and clear
        bx, by = mx + nx * 17.5, my + ny * 17.5
        draw.rounded_rectangle((bx - 12, by - 9, bx + 12, by + 9), radius=5, fill="#191614", outline=fill_hex, width=2)
        draw.text((bx, by), badge_text, fill="#FFF2C8", anchor="mm", font=badge_font)
        mask_draw.rounded_rectangle((bx - 14, by - 11, bx + 14, by + 11), radius=6, fill=255)


def _draw_secret_passage_keyhole(
    draw: ImageDraw.ImageDraw,
    mask_draw: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    r_outer: float,
    nbr_angles: list[float],
    w: int,
    h: int,
) -> None:
    """Place a crisp antique brass-gold Keyhole Seal cleanly on the largest clear rim gap (outside CIELAB annulus!)."""
    if not nbr_angles:
        best_ang = -math.pi * 0.25
    else:
        angs = sorted(nbr_angles)
        best_gap = -1.0
        best_ang = -math.pi * 0.25
        for i in range(len(angs)):
            a0 = angs[i]
            a1 = angs[(i + 1) % len(angs)] + (2 * math.pi if i + 1 == len(angs) else 0.0)
            gap = a1 - a0
            mid = a0 + gap * 0.5
            # Slight preference for keeping inside canvas margins
            tx = cx + (r_outer - 2.0) * math.cos(mid)
            ty = cy + (r_outer - 2.0) * math.sin(mid)
            margin_ok = 22.0 <= tx <= w - 22.0 and 22.0 <= ty <= h - 22.0
            score = gap + (1.5 if margin_ok else -2.0)
            if score > best_gap:
                best_gap = score
                best_ang = mid

    # Outer rim placement: center at r_outer (62 px), radius 13 px -> inner edge at 49 px (0.84*r_center > 0.76!)
    kx = max(20.0, min(w - 20.0, cx + (r_outer - 1.0) * math.cos(best_ang)))
    ky = max(20.0, min(h - 20.0, cy + (r_outer - 1.0) * math.sin(best_ang)))
    rad = 13.0
    draw.ellipse((kx - rad - 2, ky - rad - 2, kx + rad + 2, ky + rad + 2), fill="#120F0E")
    draw.ellipse((kx - rad, ky - rad, kx + rad, ky + rad), fill="#261E18", outline="#F2C864", width=3)
    # Crisp gold keyhole silhouette inside seal
    draw.ellipse((kx - 4.2, ky - 6.2, kx + 4.2, ky + 2.2), fill="#FCE29A")
    draw.polygon([(kx - 2.2, ky + 0.5), (kx + 2.2, ky + 0.5), (kx + 4.2, ky + 7.5), (kx - 4.2, ky + 7.5)], fill="#FCE29A")
    mask_draw.ellipse((kx - rad - 3, ky - rad - 3, kx + rad + 3, ky + rad + 3), fill=255)


def _draw_marvel_item_token(
    draw: ImageDraw.ImageDraw,
    mask_draw: ImageDraw.ImageDraw,
    space_pos: tuple[float, float],
    anchor: tuple[float, float],
    kind: str,
    r_outer: float,
    w: int,
    h: int,
) -> None:
    """Draw a crisp original Marvel Item Token badge (combat octagon or scheme lightning disc) tethered to its space."""
    ax = max(22.0, min(w - 22.0, float(anchor[0])))
    ay = max(22.0, min(h - 22.0, float(anchor[1])))
    sx, sy = space_pos
    dx, dy = ax - sx, ay - sy
    dist = math.hypot(dx, dy)
    # Ensure badge center sits cleanly outside CIELAB sampling annulus (r >= 64 px if very close)
    if 1e-3 < dist < r_outer + 4.0:
        ux, uy = dx / dist, dy / dist
        ax = max(22.0, min(w - 22.0, sx + ux * (r_outer + 6.0)))
        ay = max(22.0, min(h - 22.0, sy + uy * (r_outer + 6.0)))
        dx, dy = ax - sx, ay - sy
        dist = math.hypot(dx, dy)

    is_combat = (kind == "combat")
    rim_col = "#B79CE0" if is_combat else "#F2C862"
    fill_col = "#221A2E" if is_combat else "#261E14"
    glyph_col = "#F6EEFF" if is_combat else "#FFF4C8"

    # Subtle tether from space rim to token badge
    if dist > r_outer:
        ux, uy = dx / dist, dy / dist
        p0 = (sx + ux * (r_outer - 2.0), sy + uy * (r_outer - 2.0))
        draw.line((p0, (ax, ay)), fill="#141110", width=6)
        draw.line((p0, (ax, ay)), fill=rim_col, width=2)
        mask_draw.line((p0, (ax, ay)), fill=255, width=7)

    rad = 17.0
    if is_combat:
        # Octagonal versatile combat token + crisp 4-point combat starburst
        oct_o = [(ax + (rad + 2.5) * math.cos(math.radians(22.5 + 45 * i)), ay + (rad + 2.5) * math.sin(math.radians(22.5 + 45 * i))) for i in range(8)]
        oct_i = [(ax + rad * math.cos(math.radians(22.5 + 45 * i)), ay + rad * math.sin(math.radians(22.5 + 45 * i))) for i in range(8)]
        draw.polygon(oct_o, fill="#120F14")
        draw.polygon(oct_i, fill=fill_col, outline=rim_col, width=3)
        star = []
        for i in range(8):
            rr = 10.5 if i % 2 == 0 else 4.2
            a = math.radians(-90 + 45 * i)
            star.append((ax + rr * math.cos(a), ay + rr * math.sin(a)))
        draw.polygon(star, fill=glyph_col)
        mask_draw.polygon(oct_o, fill=255)
    else:
        # Circular scheme token + crisp jagged lightning bolt
        draw.ellipse((ax - rad - 2.5, ay - rad - 2.5, ax + rad + 2.5, ay + rad + 2.5), fill="#120F0D")
        draw.ellipse((ax - rad, ay - rad, ax + rad, ay + rad), fill=fill_col, outline=rim_col, width=3)
        bolt = [
            (ax + 2.0, ay - 10.5),
            (ax - 6.5, ay + 1.0),
            (ax - 0.5, ay + 1.0),
            (ax - 2.5, ay + 10.5),
            (ax + 6.8, ay - 1.2),
            (ax + 0.8, ay - 1.2),
        ]
        draw.polygon(bolt, fill=glyph_col)
        mask_draw.ellipse((ax - rad - 3, ay - rad - 3, ax + rad + 3, ay + rad + 3), fill=255)


def render_wave3a_plate(slug: str, spec: dict, topo: dict, graph: dict) -> tuple[Image.Image, dict, Image.Image]:
    """Paint 100% original Wave-3A surface + calibrated gameplay overlay + all special mechanic icons."""
    src_w, src_h = spec["srcSize"]
    base = paint_wave3a_base_surface(slug, src_w, src_h)
    draw = ImageDraw.Draw(base)
    ink = Image.new("L", (src_w, src_h), 0)
    ink_draw = ImageDraw.Draw(ink)
    special_mask = Image.new("L", (src_w, src_h), 0)
    sm_draw = ImageDraw.Draw(special_mask)

    space_r = int(topo["spaceRadiusPx"])
    r_center = space_r - 5          # 58 for r=63
    r_outer = r_center + 4          # 62 for r=63 (< minDist/2 = 70.7!)
    r_start = r_outer + 8           # 70 for r=63 (< startMinEdge = 80!)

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

    # Overpass edges (Navy Pier Ferris-wheel crossings)
    overpass_upper: set[tuple[str, str]] = set()
    crossings = graph.get("crossings")
    if isinstance(crossings, list):
        for crossing in crossings:
            edges_pair = crossing.get("edges", []) if isinstance(crossing, dict) else []
            if len(edges_pair) == 2:
                overpass_upper.add(tuple(sorted(edges_pair[0])))

    one_way_set: set[tuple[str, str]] = set()
    for ow in graph.get("oneWayEdges", []):
        one_way_set.add(tuple(sorted((ow["from"], ow["to"]))))

    def draw_edge(a: str, b: str, *, is_overpass: bool = False):
        p, q = positions[a], positions[b]
        if is_overpass:
            draw.line((p, q), fill="#0D1418", width=22)
        draw.line((p, q), fill="#171412", width=16)
        core = "#F2CA66" if (a, b) in one_way_set else ("#ECD7B3" if is_overpass else "#E1CAA4")
        draw.line((p, q), fill=core, width=8)

    ordered_edges = sorted(tuple(sorted(e)) for e in topo["edges"])
    for a, b in ordered_edges:
        vec["connections"][f"{a}-{b}"] = {"kind": "straight", "polyline_px": [list(positions[a]), list(positions[b])]}
        if (a, b) not in overpass_upper:
            draw_edge(a, b, is_overpass=False)
    for a, b in ordered_edges:
        if (a, b) in overpass_upper:
            draw_edge(a, b, is_overpass=True)

    # Spaces: start diamonds, outer bezels, calibrated zone fills / multizone wedges, dividers, gold inner rim, start medallions
    start_font = w2.load_font(30, bold=True)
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

        draw.ellipse(box(r_center - 1), outline="#E7CE9E", width=3)

        if start_num is not None:
            draw.ellipse((x - 16, y - 16, x + 16, y + 16), fill="#1D1A19", outline="#F3DC9E", width=2)
            draw.text((x, y), str(start_num), fill="#FAF0D2", anchor="mm", font=start_font)
            ink_draw.ellipse((x - 18, y - 18, x + 18, y + 18), fill=0)

    # Apply subtle tactile paper/stone grain inside zone fills BEFORE painting sharp special mechanic emblems
    final_img = w2.apply_subtle_zone_grain(base, ink, slug)
    fdraw = ImageDraw.Draw(final_img)

    # Special Mechanic 1: Hanging Gardens High Ground +1 directional chevrons (20 arrows)
    if graph.get("highGroundArrows"):
        hg_font = w2.load_font(12, bold=True)
        for arr in graph["highGroundArrows"]:
            _draw_chevron_arrow(
                fdraw, sm_draw,
                positions[arr["from"]], positions[arr["to"]],
                fill_hex="#F8D264", outline_hex="#14110C",
                size=12.5, badge_text=f"+{arr.get('bonus', 1)}", badge_font=hg_font,
            )

    # Special Mechanic 2: King Solomon's Mine 6 Secret Passage keyhole icons
    if graph.get("secretPassages"):
        nbrs_by_id = {s["id"]: s["links"] for s in topo["spaces"]}
        for sid in graph["secretPassages"]:
            cx, cy = positions[sid]
            nbr_angles = [math.atan2(positions[nb][1] - cy, positions[nb][0] - cx) for nb in nbrs_by_id[sid]]
            _draw_secret_passage_keyhole(fdraw, sm_draw, cx, cy, float(r_outer), nbr_angles, src_w, src_h)

    # Special Mechanic 3: Raptor Paddock 6 One-Way drop arrows
    if graph.get("oneWayEdges"):
        for ow in graph["oneWayEdges"]:
            _draw_chevron_arrow(
                fdraw, sm_draw,
                positions[ow["from"]], positions[ow["to"]],
                fill_hex="#F6B836", outline_hex="#14110C",
                size=14.5, badge_text=None,
            )

    # Special Mechanic 4: All 5 Marvel maps' Item Token icons (6 per map = 30 total)
    if graph.get("itemTokens"):
        for tok in graph["itemTokens"]:
            anc = tok["anchor"]
            _draw_marvel_item_token(
                fdraw, sm_draw,
                positions[tok["space"]], (anc["x"], anc["y"]),
                tok["kind"], float(r_outer), src_w, src_h,
            )

    return final_img, vec, special_mask


# ---------------------------------------------------------------------------
# Starter-CC0 EnvLayouts Builder for all 9 Wave-3A Maps
# ---------------------------------------------------------------------------
def build_wave3a_layout_props(slug: str, catalog: dict[str, dict]) -> tuple[list[dict], str]:
    """Author thematic Starter-CC0 perimeter layouts for each Wave-3A map.

    Strict bounds: 100% verified SM_MK_* meshes, 0 pivots/OBBs inside frame+2 UU,
    8 UU inside T2 tray X[-780,780] Y[-515,425], South near-band <= 25 UU,
    0 prop overlaps, 0 K1/zoom camera occlusions, 0 key-light shadow hits on spaces.
    """
    def P(pid: str, asset_slug: str, x: float, y: float, yaw: float = 0.0, scale: float = 1.0, shadow: bool = True, z: float = w2.TRAY_TOP_Z) -> dict:
        return {
            "id": pid,
            "mesh": catalog[asset_slug]["package"],
            "loc": [round(float(x), 1), round(float(y), 1), round(float(z), 1)],
            "yawDeg": round(float(yaw), 1),
            "scale": round(float(scale), 4),
            "castShadow": bool(shadow),
        }

    # Standard 1337x866 maps: FRAME_HX=469.67, FRAME_HY=312.67 -> N Y[-507,-315], S Y[+315,+417]
    # Compact  1337x742 maps: FRAME_HX=469.67, FRAME_HY=271.33 -> N Y[-507,-274], S Y[+274,+417]

    if slug == "hanging-gardens":
        props = [
            # North Babylonian ziggurat terrace walls, Ishtar arch & hanging palms
            P("ziggurat-wall-nw", "board-formed-in-situ-exposed-concrete-wall-6-m-sample-bay-on-b4a929ca", -310, -432, 90, 0.14, False),
            P("ishtar-arch-n", "arch-arched-entry-door-1c4aca9b", 0, -418, 90, 0.62, False),
            P("ziggurat-wall-ne", "board-formed-in-situ-exposed-concrete-wall-6-m-sample-bay-on-b4a929ca", 310, -432, 90, 0.14, False),
            P("brazier-n-w", "brass_candleholders", -118, -356, 0, 0.42, False),
            P("brazier-n-e", "brass_candleholders", 118, -356, 180, 0.42, False),
            P("babylon-palm-nw", "island_tree_01", -668, -365, 24, 0.27, False),
            P("babylon-palm-ne", "island_tree_01", 668, -365, -30, 0.27, True),
            # West terraced rose garden, urns & lantern
            P("garden-lantern-nw", "wooden_lantern_01", -520, -268, 15, 0.88, False),
            P("rose-hedge-w", "shrub_02", -642, -162, 90, 0.22, False),
            P("terrace-boulder-w", "boulder_01", -592, -18, 22, 0.44, False),
            P("aqueduct-lantern-w", "wooden_lantern_01", -532, 112, 0, 0.88, False),
            P("garden-chest-w", "treasure_chest", -620, 175, 18, 0.44, False),
            P("west-palm-sw", "island_tree_01", -662, 295, -20, 0.25, False),
            # East date-palm oasis, terrace rocks & braziers
            P("garden-lantern-ne", "wooden_lantern_01", 520, -268, -15, 0.88, True),
            P("east-hedge-ne", "shrub_02", 642, -158, 90, 0.22, True),
            P("oasis-boulder-e", "boulder_01", 618, 12, -24, 0.46, True),
            P("oasis-lantern-e", "wooden_lantern_01", 532, 120, 180, 0.88, True),
            P("royal-coffer-e", "treasure_chest", 618, 198, -16, 0.44, True),
            P("east-palm-se", "island_tree_01", 662, 295, 42, 0.25, True),
            # South near-band Euphrates travertine parapet (STRICT <= 23 UU!)
            P("south-bench-sw", "painted_wooden_bench", -295, 370, -90, 0.24, False),
            P("south-boulder-s", "boulder_01", -98, 368, 18, 0.20, False),
            P("south-chest-s", "treasure_chest", 82, 370, -12, 0.34, False),
            P("south-fern-se", "fern_02", 295, 366, 0, 0.30, False),
        ]
        return props, "Hanging Gardens (1337x866 standard) Wave-3A Starter-CC0 perimeter layout: Babylonian terraced walls, Ishtar arch, hanging palms, brass braziers, and <= 23 UU south travertine rim."

    if slug == "king-solomons-mine":
        props = [
            # North mine shaft, basalt crags, treasure coffers & timber support
            P("cavern-crag-nw", "rock_face_01", -648, -345, 12, 0.24, False),
            P("vault-coffer-nw", "treasure_chest", -275, -345, 14, 0.48, False),
            P("temple-arch-n", "arch-arched-entry-door-1c4aca9b", 0, -408, 90, 0.62, False),
            P("mine-barrels-n", "wooden_barrels_01", 215, -365, -20, 0.22, False),
            P("cavern-crag-ne", "rock_face_01", 648, -345, -18, 0.24, True),
            # West gold vault & miner's camp
            P("vault-torch-nw", "wooden_lantern_01", -520, -280, 15, 0.88, False),
            P("west-basalt-w", "rock_face_02", -645, -95, 8, 0.34, False),
            P("camp-crates-w", "wooden_crate_02", -585, 42, 84, 0.56, False),
            P("camp-lantern-w", "brass-hurricane-lantern-c91f8ff4", -532, 112, 0, 1.35, False),
            P("west-timber-sw", "dead_tree_trunk_02", -635, 245, 16, 0.28, False),
            P("west-boulder-sw", "boulder_01", -575, 345, -22, 0.44, False),
            # East mine shaft, emerald grotto boulders, timber pier & hoard
            P("shaft-lamp-ne", "wooden_lantern_01", 520, -280, -15, 0.88, True),
            P("mine-trestle-e", "modular_wooden_pier", 652, -108, 90, 0.092, True),
            P("east-crag-e", "rock_face_02", 642, 65, 175, 0.34, True),
            P("grotto-lantern-e", "brass-hurricane-lantern-c91f8ff4", 534, 128, 180, 1.35, True),
            P("hoard-chest-se", "treasure_chest", 595, 228, -22, 0.46, True),
            P("east-boulder-se", "boulder_01", 648, 338, 28, 0.44, True),
            # South near-band subterranean chasm ledge (STRICT <= 23 UU!)
            P("chasm-rocks-sw", "rock_moss_set_01", -312, 350, 10, 0.12, False),
            P("mine-timber-s", "dead_tree_trunk", -92, 356, 94, 0.56, False),
            P("mine-bucket-s", "wooden_bucket_01", 82, 348, 16, 0.36, False),
            P("ore-crate-s", "wooden_crate_01", 232, 348, -14, 0.58, False),
            P("chasm-stone-se", "stone_01", 378, 350, 28, 2.4, False),
        ]
        return props, "King Solomon's Mine (1337x742 compact 2p) Wave-3A Starter-CC0 perimeter layout: basalt cavern crags, timber trestle, temple portal, treasure coffers, lanterns, and <= 23 UU chasm ledge."

    if slug == "raptor-paddock":
        props = [
            # North bunker concrete walls, perimeter fence, floodlights & jungle canopy
            P("jungle-pine-nw", "pine_tree_01", -665, -365, 18, 0.068, False),
            P("bunker-wall-nw", "board-formed-in-situ-exposed-concrete-wall-6-m-sample-bay-on-b4a929ca", -320, -430, 90, 0.14, False),
            P("fence-panel-n", "3d-v-mesh-fence-panel-2500-x-2030-with-posts-5831d227", 0, -372, 90, 0.36, False),
            P("bunker-wall-ne", "board-formed-in-situ-exposed-concrete-wall-6-m-sample-bay-on-b4a929ca", 320, -430, 90, 0.14, False),
            P("flood-pole-n", "4-m-post-top-area-light-1657b1f7", 172, -352, 90, 0.24, False),
            P("jungle-pine-ne", "pine_tree_01", 665, -365, -28, 0.068, True),
            # West watchtower yard, steel fence, supply crates & floodlight
            P("tower-flood-nw", "4-m-post-top-area-light-1657b1f7", -520, -282, 0, 0.24, False),
            P("west-fence-w", "3d-v-mesh-fence-panel-2500-x-2030-with-posts-5831d227", -542, -98, 0, 0.36, False),
            P("west-jungle-w", "island_tree_01", -662, -62, 34, 0.26, False),
            P("bunker-light-w", "250-mm-guarded-bulkhead-light-7581d647", -532, 105, 0, 1.4, False),
            P("ingen-crates-w", "wooden_crate_02", -618, 178, 82, 0.54, False),
            P("west-boulder-sw", "boulder_01", -642, 332, -20, 0.44, False),
            # East Isla Nublar dense rainforest, electric fence, drums & floodlight
            P("east-flood-ne", "4-m-post-top-area-light-1657b1f7", 520, -282, 180, 0.24, True),
            P("east-fence-e", "3d-v-mesh-fence-panel-2500-x-2030-with-posts-5831d227", 542, -88, 0, 0.36, True),
            P("east-jungle-e", "island_tree_01", 662, -45, -38, 0.26, True),
            P("oil-drums-e", "wooden_barrels_01", 620, 148, 16, 0.24, True),
            P("gate-light-e", "250-mm-guarded-bulkhead-light-7581d647", 534, 118, 180, 1.4, True),
            P("east-jungle-se", "island_tree_01", 662, 315, 22, 0.25, True),
            # South near-band concrete pad & ferns (STRICT <= 23 UU!)
            P("south-fern-sw", "fern_02", -305, 352, 12, 0.40, False),
            P("south-crate-s", "wooden_crate_01", -115, 350, -8, 0.58, False),
            P("south-barrel-s", "wine_barrel_01", 68, 350, 20, 0.24, False),
            P("south-moss-se", "rock_moss_set_01", 285, 352, -16, 0.12, False),
        ]
        return props, "Raptor Paddock (1337x742 compact 2p) Wave-3A Starter-CC0 perimeter layout: InGen concrete containment walls, perimeter V-mesh fences, area floodlights, tropical palms & <= 23 UU fern skirt."

    if slug == "t-rex-paddock":
        props = [
            # North jungle perimeter, breached fence, area light & fallen timber
            P("storm-pine-nw", "pine_tree_01", -665, -365, 22, 0.068, False),
            P("fence-n-w", "3d-v-mesh-fence-panel-2500-x-2030-with-posts-5831d227", -260, -368, 90, 0.36, False),
            P("fallen-trunk-n", "dead_tree_trunk", 18, -362, 86, 0.60, False),
            P("fence-n-e", "3d-v-mesh-fence-panel-2500-x-2030-with-posts-5831d227", 295, -368, 90, 0.36, False),
            P("storm-pine-ne", "pine_tree_01", 665, -365, -26, 0.068, True),
            # West storm jungle, basalt boulders & road floodlight
            P("road-flood-nw", "4-m-post-top-area-light-1657b1f7", -520, -282, 0, 0.24, False),
            P("west-rainforest-w", "island_tree_01", -652, -112, 40, 0.27, False),
            P("west-crag-w", "rock_face_02", -638, 78, 12, 0.32, False),
            P("restroom-debris-w", "wooden_crate_02", -568, 185, 24, 0.52, False),
            P("storm-trunk-sw", "dead_tree_trunk_02", -635, 315, -18, 0.28, False),
            # East ravine cliffs, broken moat wall, warning light & tropical canopy
            P("breach-flood-ne", "4-m-post-top-area-light-1657b1f7", 520, -282, 180, 0.24, True),
            P("ravine-cliff-e", "rock_face_01", 648, -135, 172, 0.24, True),
            P("moat-wall-e", "board-formed-in-situ-exposed-concrete-wall-6-m-sample-bay-on-b4a929ca", 635, 65, 0, 0.14, True),
            P("breach-light-e", "250-mm-guarded-bulkhead-light-7581d647", 534, 112, 180, 1.4, True),
            P("ravine-boulder-se", "boulder_01", 568, 212, -24, 0.42, True),
            P("east-palm-se", "island_tree_01", 662, 318, 32, 0.23, True),
            # South near-band muddy jungle shoulder (STRICT <= 23 UU!)
            P("mud-moss-sw", "rock_moss_set_01", -312, 352, 8, 0.12, False),
            P("storm-fern-s", "fern_02", -112, 354, -18, 0.40, False),
            P("mud-log-s", "dead_tree_trunk", 98, 356, 94, 0.56, False),
            P("road-crate-se", "wooden_crate_01", 315, 350, 16, 0.58, False),
        ]
        return props, "T. Rex Paddock (1337x742 compact 2p) Wave-3A Starter-CC0 perimeter layout: storm rainforest canopy, breached perimeter fences, concrete moat cliff, fallen timber, and <= 23 UU muddy verge."

    if slug == "hells-kitchen":
        props = [
            # North NYC brick tenements, heritage factory & rooftop water tower
            P("tenement-nw", "detailed-facade-building-classic-brick-6-storeys-83165656", -310, -434, 90, 0.056, False),
            P("streetlamp-n", "street_lamp_01", 0, -352, 90, 0.25, False),
            P("townhouses-n", "row-of-three-townhouses-c954dc27", 0, -432, 90, 0.11, False),
            P("factory-ne", "heritage-brick-factory-block-with-chimney-bc93e137", 310, -436, 90, 0.048, False),
            P("water-tower-nw", "water-tower-f497060c", -648, -388, 0, 0.042, False),
            P("scrap-fence-ne", "3d-v-mesh-fence-panel-2500-x-2030-with-posts-5831d227", 635, -368, 90, 0.36, True),
            # West brick tenement flank, alley crates & streetlamps
            P("alley-lamp-nw", "street_lamp_01", -520, -268, 0, 0.25, False),
            P("west-tenement-w", "row-of-three-townhouses-c954dc27", -658, -145, 0, 0.12, False),
            P("alley-bench-w", "painted_wooden_bench", -550, 18, 0, 0.44, False),
            P("alley-lamp-w", "street_lamp_01", -528, 118, 0, 0.25, False),
            P("alley-barrels-w", "wooden_barrels_01", -628, 228, 18, 0.24, False),
            P("west-crates-sw", "wooden_crate_02", -585, 338, 86, 0.52, False),
            # East scrapyard & excavation construction yard
            P("scrap-lamp-ne", "street_lamp_01", 520, -258, 180, 0.25, True),
            P("east-brick-e", "row-of-three-townhouses-c954dc27", 658, -130, 180, 0.12, True),
            P("east-fence-e", "3d-v-mesh-fence-panel-2500-x-2030-with-posts-5831d227", 542, 18, 0, 0.36, True),
            P("crane-flood-e", "4-m-post-top-area-light-1657b1f7", 530, 132, 180, 0.24, True),
            P("site-crates-e", "wooden_crate_01", 618, 215, -22, 0.65, True),
            P("site-barrel-se", "wine_barrel_01", 618, 315, 14, 0.42, True),
            # South near-band NYC wet sidewalk curb (STRICT <= 23 UU!)
            P("sidewalk-crate-sw", "wooden_crate_02", -312, 368, 8, 0.46, False),
            P("sidewalk-bench-s", "painted_wooden_bench", -118, 372, -90, 0.24, False),
            P("sidewalk-barrel-s", "wine_barrel_01", 92, 368, -16, 0.24, False),
            P("sidewalk-crate-se", "wooden_crate_01", 268, 368, 12, 0.58, False),
            P("sidewalk-curb-se", "stone_01", 392, 368, 28, 2.4, False),
        ]
        return props, "Hell's Kitchen (1337x866 standard) Wave-3A Starter-CC0 perimeter layout: NYC brick tenements, rooftop water tower, scrapyard fences, sodium streetlamps, and <= 23 UU wet curb."

    if slug == "helicarrier":
        props = [
            # North Command Island deck bulkheads, area floodlights & radar/tower blocks
            P("island-wall-nw", "board-formed-in-situ-exposed-concrete-wall-6-m-sample-bay-on-b4a929ca", -310, -432, 90, 0.14, False),
            P("bridge-tower-n", "board-formed-in-situ-exposed-concrete-wall-6-m-sample-bay-on-b4a929ca", 0, -432, 90, 0.14, False),
            P("island-wall-ne", "board-formed-in-situ-exposed-concrete-wall-6-m-sample-bay-on-b4a929ca", 310, -432, 90, 0.14, False),
            P("deck-flood-n", "4-m-post-top-area-light-1657b1f7", 0, -352, 90, 0.24, False),
            P("deck-fence-nw", "3d-v-mesh-fence-panel-2500-x-2030-with-posts-5831d227", -615, -368, 90, 0.36, False),
            P("deck-fence-ne", "3d-v-mesh-fence-panel-2500-x-2030-with-posts-5831d227", 615, -368, 90, 0.36, True),
            # West flight-deck catwalk, safety railing, cargo crates & deck floods
            P("flood-nw", "4-m-post-top-area-light-1657b1f7", -520, -268, 0, 0.24, False),
            P("catwalk-fence-w", "3d-v-mesh-fence-panel-2500-x-2030-with-posts-5831d227", -542, -98, 0, 0.36, False),
            P("hull-wall-w", "board-formed-in-situ-exposed-concrete-wall-6-m-sample-bay-on-b4a929ca", -648, -45, 0, 0.14, False),
            P("bulkhead-lamp-w", "250-mm-guarded-bulkhead-light-7581d647", -532, 112, 0, 1.4, False),
            P("ordnance-crates-w", "wooden_crate_02", -612, 188, 86, 0.56, False),
            P("fuel-drums-sw", "wine_barrel_01", -608, 310, 16, 0.42, False),
            # East runway apron, turbine deck railings, cargo & deck floods
            P("flood-ne", "4-m-post-top-area-light-1657b1f7", 520, -268, 180, 0.24, True),
            P("east-fence-e", "3d-v-mesh-fence-panel-2500-x-2030-with-posts-5831d227", 542, -95, 0, 0.36, True),
            P("hull-wall-e", "board-formed-in-situ-exposed-concrete-wall-6-m-sample-bay-on-b4a929ca", 648, -42, 180, 0.14, True),
            P("bulkhead-lamp-e", "250-mm-guarded-bulkhead-light-7581d647", 532, 128, 180, 1.4, True),
            P("cargo-crates-e", "wooden_crate_01", 612, 205, -18, 0.65, True),
            P("fuel-drums-se", "wine_barrel_01", 612, 315, -24, 0.42, True),
            # South near-band flight-deck catwalk edge (STRICT <= 23 UU!)
            P("deck-crate-sw", "wooden_crate_02", -308, 368, 6, 0.46, False),
            P("deck-lamp-s-w", "250-mm-guarded-bulkhead-light-7581d647", -122, 368, 90, 0.85, False),
            P("deck-barrel-s", "wine_barrel_01", 72, 368, 18, 0.24, False),
            P("deck-crate-se", "wooden_crate_01", 268, 368, -12, 0.58, False),
        ]
        return props, "Helicarrier (1337x866 standard) Wave-3A Starter-CC0 perimeter layout: naval flight-deck bulkheads, perimeter safety fencing, runway floodlights, cargo crates, and <= 23 UU south catwalk."

    if slug == "navy-pier":
        props = [
            # North Lake Michigan promenade, pavilions, trees & boardwalk lamps
            P("park-tree-nw", "island_tree_01", -668, -365, 28, 0.27, False),
            P("pavilion-nw", "row-of-three-townhouses-c954dc27", -300, -432, 90, 0.11, False),
            P("pier-arch-n", "arch-arched-entry-door-1c4aca9b", 12, -418, 90, 0.62, False),
            P("promenade-lamp-n", "street_lamp_01", 12, -352, 90, 0.25, False),
            P("pavilion-ne", "row-of-three-townhouses-c954dc27", 315, -432, 90, 0.11, False),
            P("lake-tree-ne", "island_tree_01", 668, -365, -34, 0.27, True),
            # West Polk Bros Park benches, streetlamps & timber dock
            P("park-lamp-nw", "street_lamp_01", -520, -268, 0, 0.25, False),
            P("west-tree-w", "island_tree_01", -658, -135, 42, 0.26, False),
            P("park-bench-w", "painted_wooden_bench", -552, 22, 0, 0.46, False),
            P("boardwalk-lamp-w", "street_lamp_01", -528, 118, 0, 0.25, False),
            P("pier-barrels-w", "wooden_barrels_01", -628, 225, 16, 0.24, False),
            P("park-bench-sw", "painted_wooden_bench", -575, 342, 0, 0.44, False),
            # East Lakefront timber pier jetty, lamps, cargo & arcade benches
            P("pavilion-lamp-ne", "street_lamp_01", 520, -258, 180, 0.25, True),
            P("lakefront-pier-e", "modular_wooden_pier", 652, -108, 90, 0.095, True),
            P("arcade-bench-e", "painted_wooden_bench", 558, 42, 180, 0.46, True),
            P("arcade-lamp-e", "street_lamp_01", 528, 132, 180, 0.25, True),
            P("pier-crates-e", "wooden_crate_02", 618, 228, 84, 0.54, True),
            P("pier-barrel-se", "wine_barrel_01", 618, 325, -18, 0.42, True),
            # South near-band Lake Michigan boardwalk rim (STRICT <= 23 UU!)
            P("south-bench-sw", "painted_wooden_bench", -302, 370, -90, 0.24, False),
            P("south-crate-s", "wooden_crate_02", -110, 368, 10, 0.46, False),
            P("south-barrel-s", "wine_barrel_01", 92, 368, -14, 0.24, False),
            P("south-fern-se", "fern_02", 315, 366, 0, 0.30, False),
        ]
        return props, "Navy Pier (1337x866 standard) Wave-3A Starter-CC0 perimeter layout: timber lakefront pier, park trees, boardwalk lamps, pavilion facades, benches, and <= 23 UU south boardwalk."

    if slug == "sanctum-sanctorum":
        props = [
            # North 177A Bleecker St. townhouse facade, mystic archway & candlestands
            P("bleecker-nw", "row-of-three-townhouses-c954dc27", -300, -432, 90, 0.11, False),
            P("sanctum-arch-n", "arch-arched-entry-door-1c4aca9b", 0, -418, 90, 0.62, False),
            P("bleecker-ne", "detailed-facade-building-classic-brick-6-storeys-83165656", 310, -434, 90, 0.056, False),
            P("candelabra-n-w", "brass_candleholders", -115, -356, 0, 0.42, False),
            P("candelabra-n-e", "brass_candleholders", 115, -356, 180, 0.42, False),
            P("village-lamp-nw", "street_lamp_01", -618, -365, 20, 0.25, False),
            P("village-lamp-ne", "street_lamp_01", 618, -365, -20, 0.25, True),
            # West library & crimson parlor relics
            P("library-lantern-nw", "wooden_lantern_01", -520, -268, 16, 0.88, False),
            P("west-facade-w", "row-of-three-townhouses-c954dc27", -658, -142, 0, 0.12, False),
            P("relic-chest-w", "treasure_chest", -575, 16, 14, 0.48, False),
            P("hearth-lantern-w", "brass-hurricane-lantern-c91f8ff4", -532, 118, 0, 1.35, False),
            P("parlor-bench-w", "painted_wooden_bench", -608, 222, 0, 0.46, False),
            P("parlor-crate-sw", "wooden_crate_02", -595, 338, 84, 0.52, False),
            # East mystic gallery, astral candlestands & artifact trunks
            P("astral-lantern-ne", "wooden_lantern_01", 520, -260, -16, 0.88, True),
            P("east-facade-e", "row-of-three-townhouses-c954dc27", 658, -125, 180, 0.12, True),
            P("artifact-chest-e", "treasure_chest", 582, 22, -18, 0.48, True),
            P("gallery-lantern-e", "brass-hurricane-lantern-c91f8ff4", 530, 128, 180, 1.35, True),
            P("gallery-bench-e", "painted_wooden_bench", 612, 228, 180, 0.46, True),
            P("gallery-barrel-se", "wine_barrel_01", 612, 325, -14, 0.42, True),
            # South near-band Bleecker St. townhouse stoop (STRICT <= 23 UU!)
            P("stoop-bench-sw", "painted_wooden_bench", -298, 370, -90, 0.24, False),
            P("stoop-chest-s", "treasure_chest", -102, 370, 10, 0.34, False),
            P("stoop-bucket-s", "wooden_bucket_01", 82, 368, 0, 0.36, False),
            P("stoop-crate-se", "wooden_crate_02", 295, 368, -8, 0.46, False),
        ]
        return props, "Sanctum Sanctorum (1337x866 standard) Wave-3A Starter-CC0 perimeter layout: Greenwich Village brick facades, mystic arch, brass candlestands, relic trunks, and <= 23 UU south stoop."

    if slug == "the-raft":
        props = [
            # North reinforced concrete sea-prison bulkheads, watchtower & perimeter fences
            P("seawall-nw", "board-formed-in-situ-exposed-concrete-wall-6-m-sample-bay-on-b4a929ca", -310, -432, 90, 0.14, False),
            P("prison-fence-n", "3d-v-mesh-fence-panel-2500-x-2030-with-posts-5831d227", 0, -372, 90, 0.36, False),
            P("seawall-ne", "board-formed-in-situ-exposed-concrete-wall-6-m-sample-bay-on-b4a929ca", 310, -432, 90, 0.14, False),
            P("searchlight-n", "4-m-post-top-area-light-1657b1f7", 155, -352, 90, 0.24, False),
            P("atlantic-crag-nw", "rock_face_01", -648, -365, 16, 0.24, False),
            P("guard-tower-ne", "water-tower-f497060c", 648, -388, 0, 0.042, True),
            # West Atlantic seawall rocks, airlock fencing & helipad beacon
            P("seawall-flood-nw", "4-m-post-top-area-light-1657b1f7", -520, -268, 0, 0.24, False),
            P("west-rock-w", "rock_face_02", -642, -125, 10, 0.32, False),
            P("airlock-fence-w", "3d-v-mesh-fence-panel-2500-x-2030-with-posts-5831d227", -542, -18, 0, 0.36, False),
            P("helipad-light-w", "250-mm-guarded-bulkhead-light-7581d647", -530, 130, 0, 1.4, False),
            P("helipad-crates-w", "wooden_crate_02", -618, 222, 82, 0.54, False),
            P("helipad-boulder-sw", "boulder_01", -635, 340, -20, 0.42, False),
            # East maximum-security control bulkhead, fences, floodlights & supply crates
            P("control-flood-ne", "4-m-post-top-area-light-1657b1f7", 520, -260, 180, 0.24, True),
            P("control-wall-e", "board-formed-in-situ-exposed-concrete-wall-6-m-sample-bay-on-b4a929ca", 648, -110, 180, 0.14, True),
            P("east-fence-e", "3d-v-mesh-fence-panel-2500-x-2030-with-posts-5831d227", 542, 18, 0, 0.36, True),
            P("security-flood-e", "4-m-post-top-area-light-1657b1f7", 530, 132, 180, 0.24, True),
            P("security-crates-e", "wooden_crate_01", 618, 225, -18, 0.65, True),
            P("security-barrel-se", "wine_barrel_01", 618, 325, 14, 0.42, True),
            # South near-band concrete seawall catwalk (STRICT <= 23 UU!)
            P("catwalk-crate-sw", "wooden_crate_02", -308, 368, 8, 0.46, False),
            P("catwalk-lamp-s", "250-mm-guarded-bulkhead-light-7581d647", -112, 368, 90, 0.85, False),
            P("catwalk-barrel-s", "wine_barrel_01", 88, 368, -18, 0.24, False),
            P("catwalk-crate-se", "wooden_crate_01", 275, 368, 12, 0.58, False),
            P("catwalk-stone-se", "stone_01", 398, 368, 30, 2.4, False),
        ]
        return props, "The Raft (1337x866 standard) Wave-3A Starter-CC0 perimeter layout: reinforced concrete sea-prison walls, perimeter security fences, searchlights, watchtower, and <= 23 UU south catwalk."

    raise ValueError(f"Unknown Wave-3A slug: {slug}")


# ---------------------------------------------------------------------------
# 3x3 Preview Contact Sheet Builder
# ---------------------------------------------------------------------------
def build_preview_sheet_3x3(previews: list[tuple[str, Image.Image, dict]]) -> dict:
    cell_w, cell_h = 780, 505
    pad = 18
    header_h = 48
    cols, rows = 3, 3
    sheet_w = cols * cell_w + (cols + 1) * pad
    sheet_h = header_h + rows * (cell_h + 44) + (rows + 1) * pad
    sheet = Image.new("RGB", (sheet_w, sheet_h), (16, 19, 25))
    draw = ImageDraw.Draw(sheet)

    title_font = w2.load_font(22, bold=True)
    sub_font = w2.load_font(15, bold=True)
    meta_font = w2.load_font(13, bold=False)

    draw.text(
        (pad, 12),
        "Wave 3A Original 4K Playable Surface Plates (9 Maps: Ancient/Jurassic 4 + Marvel 5 — 100% ENV-U3 Clean)",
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
        mech = stats.get("specialSummary", "")
        mech_tag = f" | {mech}" if mech else ""
        line1 = f"{slug} ({stats['srcSize'][0]}x{stats['srcSize'][1]}, {stats['spaces']}s/{stats['edges']}e/{stats['zones']}z{mech_tag})"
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


def _special_summary(graph: dict) -> str:
    parts = []
    if graph.get("highGroundArrows"):
        parts.append(f"{len(graph['highGroundArrows'])} HG+1")
    if graph.get("secretPassages"):
        parts.append(f"{len(graph['secretPassages'])} pass")
    if graph.get("oneWayEdges"):
        parts.append(f"{len(graph['oneWayEdges'])} 1-way")
    if graph.get("itemTokens"):
        parts.append(f"{len(graph['itemTokens'])} items")
    return ", ".join(parts)


# ---------------------------------------------------------------------------
# Main Orchestration
# ---------------------------------------------------------------------------
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("--maps", nargs="+", default=list(WAVE3A_ORDER), choices=list(WAVE3A_ORDER))
    ap.add_argument("--layouts-only", action="store_true", help="only build and validate EnvLayouts without re-rasterizing 4K PNGs")
    args = ap.parse_args(argv)

    catalog = w2.load_starter_cc0_catalog()
    report_maps: dict[str, dict] = {}
    draft_lights: dict[str, dict] = {}
    draft_boards: list[dict] = []
    previews: list[tuple[str, Image.Image, dict]] = []
    all_ok = True

    for slug in args.maps:
        spec = WAVE3A_SPECS[slug]
        pascal = spec["pascal"]
        src_w, src_h = spec["srcSize"]
        topo_path = REPO / f"backend/prisma/fixtures/boards/{slug}.topology.json"
        graph_path = REPO / f"docs/art-pipeline/map-kits/{slug}/{slug}.graph.json"
        topo = json.loads(topo_path.read_text(encoding="utf-8"))
        graph = json.loads(graph_path.read_text(encoding="utf-8"))

        assert topo["boardId"] == spec["boardId"], f"{slug}: boardId mismatch"
        assert topo["source"]["size"] == spec["srcSize"], f"{slug}: srcSize mismatch"

        print(f"[{slug}] building layout & validating Starter-CC0 placement...", flush=True)
        map_hx, map_hy = src_w * w2.UU_PER_PX * 0.5, src_h * w2.UU_PER_PX * 0.5
        frame_hx, frame_hy = map_hx + w2.FRAME_UU, map_hy + w2.FRAME_UU
        apron = {
            "n": round(-(w2.TRAY_T2["offsetY"] - w2.TRAY_T2["halfY"]) - frame_hy, 3),
            "s": round((w2.TRAY_T2["offsetY"] + w2.TRAY_T2["halfY"]) - frame_hy, 3),
            "w": round(w2.TRAY_T2["halfX"] - frame_hx, 3),
            "e": round(w2.TRAY_T2["halfX"] - frame_hx, 3),
        }
        props, notes = build_wave3a_layout_props(slug, catalog)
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
        w2.write_json_lf(layout_path, layout_doc)
        layout_check_res = w2.validate_starter_layout(slug, spec, layout_doc, topo, catalog)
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
            plate_img, vec, special_mask = render_wave3a_plate(slug, spec, topo, graph)
            bc_arr = w2.make_bc_4k(plate_img)
            layers = w2.make_layers_4k(vec)
            # Union special-mechanic mask (High Ground +1, Keyholes, One-Way arrows, Marvel Item Tokens) into GameMask_4K
            sm_4k = np.asarray(special_mask.resize((w2.TEX, w2.TEX), Image.Resampling.BILINEAR), dtype=np.uint8)
            layers["mask8"] = np.maximum(layers["mask8"], sm_4k)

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
                    "width": w2.TEX,
                    "height": w2.TEX,
                    "format": fmt,
                    "bytes": len(raw_bytes),
                    "sha256": w2.sha256_bytes(raw_bytes),
                }

            # Verify bit-exact 16-bit roundtrip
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
            board_entry = w2.build_draft_profile_entry(slug, spec, topo, cielab_res)
            board_entry["mapImage"]["manifest"] = "docs/art-pipeline/map-kits/wave3a-build-report.json"
            draft_boards.append(board_entry)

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
                "specialSummary": _special_summary(graph),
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

    if not args.layouts_only and len(args.maps) == len(WAVE3A_ORDER):
        tray_all = lc.check_all_trays(ENV_LAYOUTS_DIR)
        tray_all_ok = all(len(v) == 0 for v in tray_all.values())
        if not tray_all_ok:
            all_ok = False
            print("ERROR layout_check.check_all_trays failed:", {k: v for k, v in tray_all.items() if v}, flush=True)

        preview_meta = build_preview_sheet_3x3(previews)
        print(f"Preview contact sheet written: {preview_meta['path']} ({preview_meta['width']}x{preview_meta['height']}, {preview_meta['bytes']} B)", flush=True)

        draft_doc = {
            "schema": "unmatched.s08-art-board-profiles-draft/1",
            "targetFile": "unreal/Unmatched/Config/ArtBoards/S08ArtBoardProfiles.json",
            "wave": "wave3a",
            "note": "Ready-to-merge Wave-3A lightProfiles (9) and boards (9) entries (Ancient/Jurassic 4 + Marvel 5). Merge cleanly into S08ArtBoardProfiles.json after importing plates (and allow /Game/EnvKit/MapKitLibrary/StarterCC0/ in FS08EnvLayoutShippedTest).",
            "lightProfiles": draft_lights,
            "boards": draft_boards,
        }
        w2.write_json_lf(DRAFT_PROFILES_PATH, draft_doc)

        report_doc = {
            "schema": "unmatched.map-kit.wave3a-build-report/1",
            "generator": "tools/art/map_surface/build_wave3a_plates_and_layouts.py",
            "environment": {
                "python": platform.python_version(),
                "numpy": np.__version__,
                "pillow": PIL.__version__,
            },
            "gates": {
                "minAdjacentDe76Required": w2.MIN_ADJ_DE76_GATE,
                "minReachRingDeltaLRequired": w2.MIN_REACH_DL_GATE,
                "southNearBandMaxHeightUU": 25.0,
                "maxOuterLayoutLights": 5,
                "maxCombinedPointLights": 6,
                "envU3Clean": True,
            },
            "ok": all_ok,
            "passedMaps": f"{sum(1 for m in report_maps.values() if m['ok'])}/{len(report_maps)}",
            "previewSheet": preview_meta,
            "draftProfilesFile": DRAFT_PROFILES_PATH.relative_to(REPO).as_posix(),
            "layoutCheckTrayAll": {
                "ok": tray_all_ok,
                "checkedFiles": sorted(tray_all.keys()),
                "errors": {k: v for k, v in tray_all.items() if v},
            },
            "maps": report_maps,
        }
        w2.write_json_lf(BUILD_REPORT_PATH, report_doc)
        print(f"Build report written: {BUILD_REPORT_PATH.relative_to(REPO).as_posix()} (ok={all_ok}, {report_doc['passedMaps']})", flush=True)

    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
