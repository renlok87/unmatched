#!/usr/bin/env python3
"""Author & validate Wave 1 (Stage A: 4 boards) + Wave 2 (Stage B: 5 boards) Marmoreal-parity UE5 scenes.

Wave 1 (surgical Marmoreal polish preserving authored ConceptPaste / Lit3D scenes):
  - soho (paste): replace mismatched StarterCC0 suburban houses in soho.concept.layout.json with bespoke
    Wave12 Victorian London facades/shopfront/hansom cab/wharf/skiff/bollard/postbox; boost mapY 60->~95;
    tighten light radii so Jaccard < 0.5.
  - baskerville-manor (lit3d): add bespoke Wave12 Dartmoor granite walls, Hound statue, gatepost piers,
    slate eaves, and wrought-iron fence to baskervillemanor.scene.layout.json; boost mapY 63.5->~95.
  - sherwood-forest (lit3d): remove straight-row StarterCC0 shrub_01 (mk-sher-shrub-south-e); add Wave12
    Outlaw shelter/cauldron/archery target/hollow log/footbridge + lush canopy trees; boost campfire warmth
    and mapGrade (mapY 57->~95, brown-green dE76 >= 24).
  - sarpedon (lit3d): preserve gold-class island; tighten campfire-w radius for Jaccard < 0.5; add 3
    non-intrusive Wave12 classical Greek accents (broken Doric column, amphora cluster, Medusa statue).

Wave 2 (complete ground-up Marmoreal diorama overhaul with custom MI_EnvGround_<Map> + 2-layer backdrop +
Niagara FX + theme-pure Wave12 hero landmarks + calibrated mapGrade):
  - azuchi-castle (1337x742)
  - venice (1337x866)
  - globe-theatre (1337x866)
  - yukon (1337x742)
  - yukon-1900 (1337x742)

Usage:
  python -B tools/art/map_surface/upgrade_wave12_scenes.py            # dry-run validate
  python -B tools/art/map_surface/upgrade_wave12_scenes.py --apply    # write + validate
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[3]
ENV_DIR = REPO / "unreal" / "Unmatched" / "Config" / "ArtBoards" / "EnvLayouts"
PROFILES_PATH = REPO / "unreal" / "Unmatched" / "Config" / "ArtBoards" / "S08ArtBoardProfiles.json"
CONTENT_DIR = REPO / "unreal" / "Unmatched" / "Content"
WAVE12_REPORT = REPO / "docs" / "art-pipeline" / "map-kits" / "wave12-assets-report.json"
WAVE12_UE5_REPORT = REPO / "docs" / "art-pipeline" / "map-kits" / "wave12-ue5-import-report.json"
STARTER_UE5_REPORT = REPO / "docs" / "art-pipeline" / "map-kits" / "starter-cc0-ue5-import-report.json"

sys.path.insert(0, str(REPO / "tools" / "art"))
sys.path.insert(0, str(REPO / "tools" / "art" / "map_surface"))
sys.path.insert(0, str(REPO / "tools" / "art" / "env_kit"))
import art_board_fixtures as abf  # type: ignore
import backdrop as bd  # type: ignore
import layout_check as lc  # type: ignore

W12_HERO = "/Game/EnvKit/MapKitLibrary/Wave12/Hero"
W12_MOD = "/Game/EnvKit/MapKitLibrary/Wave12/Models"
ST_MOD = "/Game/EnvKit/MapKitLibrary/StarterCC0/Models"


def H(name: str) -> str:
    return f"{W12_HERO}/{name}"


def C(slug: str, sm: str) -> str:
    return f"{W12_MOD}/{slug}/{sm}"


def S(slug: str, sm: str) -> str:
    return f"{ST_MOD}/{slug}/{sm}"


# Verified clean StarterCC0 props
M_PINE = S("pine_tree_01", "SM_MK_PineTree01")
M_ISLAND_TREE = S("island_tree_01", "SM_MK_IslandTree01")
M_BOULDER = S("boulder_01", "SM_MK_Boulder01")
M_ROCK_FACE1 = S("rock_face_01", "SM_MK_RockFace01")
M_ROCK_FACE2 = S("rock_face_02", "SM_MK_RockFace02")
M_LANTERN_WOOD = S("wooden_lantern_01", "SM_MK_WoodenLantern01")
M_LANTERN_SMALL = S("Lantern_01", "SM_MK_Lantern01")
M_STREET_LAMP = S("street_lamp_01", "SM_MK_StreetLamp01")
M_BARREL_WOOD = S("wine_barrel_01", "SM_MK_WineBarrel01")
M_CRATE1 = S("wooden_crate_01", "SM_MK_WoodenCrate01")
M_CRATE2 = S("wooden_crate_02", "SM_MK_WoodenCrate02")
M_BUCKET = S("wooden_bucket_01", "SM_MK_WoodenBucket01")
M_CHEST = S("treasure_chest", "SM_MK_TreasureChest")
M_BENCH = S("painted_wooden_bench", "SM_MK_PaintedWoodenBench")
M_CANDLES = S("brass_candleholders", "SM_MK_BrassCandleholders")

# Verified clean Wave 1/2 CC0 models (visually vetted on sheet_wave12_cc0.png)
W_TENT = C("canvas-field-tent-d91cd3aa", "SM_W12_CanvasFieldTentD91cd3aa")
W_CANYON = C("canyon-wall-cf1dd925", "SM_W12_CanyonWallCf1dd925")
W_RAIL_TRACK = C("rail-track-section-10-m-60231487", "SM_W12_RailTrackSection10M60231487")
W_FLATCAR = C("railway-flatcar-480a678c", "SM_W12_RailwayFlatcar480a678c")
W_SLEEPER_WALL = C("timber-sleeper-retaining-wall-852bd9eb", "SM_W12_TimberSleeperRetainingWall852bd9eb")
W_FIRE_PIT = C("stone_fire_pit", "SM_W12_StoneFirePit")
W_BASKET = C("wicker_basket_01", "SM_W12_WickerBasket01")
W_LADDER = C("wooden_ladder", "SM_W12_WoodenLadder")
W_LAMP2 = C("street_lamp_02", "SM_W12_StreetLamp02")
W_IRON_GATE = C("large_iron_gate", "SM_W12_LargeIronGate")
W_CASTLE_DOOR = C("large_castle_door", "SM_W12_LargeCastleDoor")
W_STUMP = C("tree_stump_01", "SM_W12_TreeStump01")
W_STOVE = C("barrel_stove", "SM_W12_BarrelStove")
W_STATUE = C("gothic_statue", "SM_W12_GothicStatue")
W_LIFEBUOY = C("lifebuoy", "SM_W12_Lifebuoy")
W_MOUNTAIN = C("mountainside", "SM_W12_Mountainside")
W_CLIFF = C("namaqualand_cliff_01", "SM_W12_NamaqualandCliff01")
W_PLANTER = C("planter_box_01", "SM_W12_PlanterBox01")
W_CHALKBOARD = C("standing_chalkboard_01", "SM_W12_StandingChalkboard01")
W_CN_CHANDELIER = C("chinese_chandelier", "SM_W12_ChineseChandelier")
W_CN_SCREEN = C("chinese_screen_panels", "SM_W12_ChineseScreenPanels")
W_PINNACE = C("ship_pinnace", "SM_W12_ShipPinnace")
W_FIR = C("fir_tree_01", "SM_W12_FirTree01")
W_ISLAND2 = C("island_tree_02", "SM_W12_IslandTree02")
W_TREE_SM2 = C("tree_small_02", "SM_W12_TreeSmall02")
W_JACARANDA = C("jacaranda_tree", "SM_W12_JacarandaTree")
W_LANTERN_CHAND = C("lantern_chandelier_01", "SM_W12_LanternChandelier01")
W_WOOD_TABLE = C("WoodenTable_01", "SM_W12_WoodenTable01")


def _load_bounds_map() -> dict[str, list[float]]:
    bounds: dict[str, list[float]] = {}
    if WAVE12_REPORT.is_file():
        d = json.loads(WAVE12_REPORT.read_text(encoding="utf-8"))
        for p in d.get("heroProps") or []:
            if p.get("fbxName") and p.get("boundsUU"):
                bounds[H(p["fbxName"])] = [float(x) for x in p["boundsUU"]]
        for m in d.get("cc0Models") or []:
            if m.get("slug") and m.get("fbxName") and m.get("boundsUU"):
                bounds[C(m["slug"], m["fbxName"])] = [float(x) for x in m["boundsUU"]]
    if WAVE12_UE5_REPORT.is_file():
        d = json.loads(WAVE12_UE5_REPORT.read_text(encoding="utf-8"))
        for info in ((d.get("wave12Assets") or {}).get("assets") or {}).values():
            if info.get("asset") and info.get("boundsSizeUU"):
                bounds[info["asset"]] = [float(x) for x in info["boundsSizeUU"]]
    if STARTER_UE5_REPORT.is_file():
        d = json.loads(STARTER_UE5_REPORT.read_text(encoding="utf-8"))
        models = d.get("models") or []
        if isinstance(models, dict):
            models = list(models.values())
        for m in models:
            slug = m.get("slug") or ""
            sz = m.get("boundsSizeUU")
            if slug and sz:
                folder = CONTENT_DIR / "EnvKit" / "MapKitLibrary" / "StarterCC0" / "Models" / slug
                if folder.is_dir():
                    for ua in folder.glob("SM_*.uasset"):
                        bounds[f"{ST_MOD}/{slug}/{ua.stem}"] = [float(x) for x in sz]
    return bounds


def _scale_for_height(mesh: str, target_h: float, bounds: dict[str, list[float]], fallback: float = 0.35) -> float:
    sz = bounds.get(mesh)
    if not sz or sz[2] <= 0.1:
        return round(fallback, 4)
    return round(max(0.0008, min(3.0, target_h / sz[2])), 4)


def _prop(pid: str, mesh: str, x: float, y: float, yaw: float, target_h: float, bounds: dict[str, list[float]], cast_shadow: bool | None = None, z: float = -3.0) -> dict[str, Any]:
    sc = _scale_for_height(mesh, target_h, bounds)
    if cast_shadow is None:
        cast_shadow = not (x < 250.0 and y < 220.0 and target_h > 48.0)
    return {
        "id": pid,
        "mesh": mesh,
        "loc": [round(x, 1), round(y, 1), round(z, 1)],
        "yawDeg": round(yaw, 1),
        "scale": sc,
        "castShadow": bool(cast_shadow),
    }


def _light(lid: str, x: float, y: float, z: float, color: str, cd: float, radius: float) -> dict[str, Any]:
    return {
        "id": lid,
        "type": "point",
        "loc": [round(x, 1), round(y, 1), round(z, 1)],
        "colorSrgb": color,
        "intensityCd": round(cd, 1),
        "radius": round(radius, 1),
        "castShadow": False,
    }


def _fx_fire(fid: str, x: float, y: float, z: float, scale: float, seed: int) -> list[dict[str, Any]]:
    return [
        {"id": f"{fid}-core", "system": "/Game/EnvKit/FX/NS_Env_FireCore", "loc": [x, y, z], "yawDeg": 0, "scale": scale, "seed": seed, "warmupS": 2.0, "reducedMotion": "freeze"},
        {"id": f"{fid}-flame", "system": "/Game/EnvKit/FX/NS_Env_FireTongues", "loc": [x, y, z + 2], "yawDeg": 30, "scale": round(scale * 1.05, 2), "seed": seed + 1, "warmupS": 2.0, "reducedMotion": "freeze"},
        {"id": f"{fid}-embers", "system": "/Game/EnvKit/FX/NS_Env_FireEmbers", "loc": [x, y, z + 14], "yawDeg": 0, "scale": round(scale * 0.85, 2), "seed": seed + 2, "warmupS": 2.0, "reducedMotion": "off"},
    ]


def _fx_lantern(fid: str, x: float, y: float, z: float, scale: float, seed: int) -> dict[str, Any]:
    return {"id": fid, "system": "/Game/EnvKit/FX/NS_Env_LanternFlame", "loc": [x, y, z], "yawDeg": 0, "scale": scale, "seed": seed, "warmupS": 2.0, "reducedMotion": "freeze"}


def _fx_fireflies(fid: str, x: float, y: float, z: float, seed: int, color: list[float] | None = None) -> dict[str, Any]:
    return {
        "id": fid,
        "system": "/Game/EnvKit/FX/NS_Env_FirefliesDot",
        "loc": [x, y, z],
        "yawDeg": 0,
        "scale": 0.9,
        "seed": seed,
        "warmupS": 3.0,
        "reducedMotion": "off",
        "user": {
            "SpawnRate": 2.4,
            "Lifetime Min": 3.5,
            "Lifetime Max": 6.0,
            "Sphere Radius": 36.0,
            "Uniform Sprite Size Min": 2.4,
            "Uniform Sprite Size Max": 3.4,
            "Noise Strength": 5.0,
            "Color": color or [1.6, 1.9, 0.35],
        },
    }


def _backdrop(mist1_col: list[float], mist2_col: list[float], moon_col: list[float] | None = None, moon_int: float = 2.0, seed: int = 5) -> dict[str, Any]:
    bd: dict[str, Any] = {
        "mist": [
            {
                "zUU": -420,
                "centerUU": [0, -420],
                "halfUU": [2500, 1700],
                "colorLinear": mist1_col,
                "opacity": 0.36,
                "noiseScaleUU": 440,
                "panUUPerSec": [6.5, -2.0],
                "edgeFade": 0.3,
                "coverage": 0.52,
                "seed": seed,
            },
            {
                "zUU": -920,
                "centerUU": [0, -760],
                "halfUU": [3000, 2200],
                "colorLinear": mist2_col,
                "opacity": 0.65,
                "noiseScaleUU": 1080,
                "panUUPerSec": [-3.8, 1.4],
                "edgeFade": 0.3,
                "coverage": 0.62,
                "seed": seed + 13,
            },
        ]
    }
    if moon_col is not None:
        bd["moon"] = {
            "screenAnchor": [-0.88, 0.80],
            "depthUU": 5200,
            "diameterUU": 1750,
            "colorLinear": moon_col,
            "intensity": moon_int,
            "softness": 0.24,
            "discRadius": 0.048,
            "discIntensity": 1.35,
            "discSoftness": 0.88,
            "discLimb": 0.88,
        }
    return bd


# --------------------------------------------------------------------------- Wave 2 Full Scene Builders
def build_wave2_scene(slug: str, bounds: dict[str, list[float]]) -> dict[str, Any]:
    P = lambda pid, m, x, y, yaw, h, cs=None, z=-3.0: _prop(pid, m, x, y, yaw, h, bounds, cs, z)
    L = _light

    if slug == "azuchi-castle":
        # 1337x742 @ 2/3 + 24 => frameHalf = (469.67, 271.33); tray half=(780,470) offsetY=-45 => Y[-515..425]
        props = [
            P("az-torii-n", H("SM_W12_ToriiGate"), 0, -405, 90, 148, False),
            P("az-ishigaki-nw", H("SM_W12_IshigakiWall"), -365, -425, 90, 118, False),
            P("az-ishigaki-ne", H("SM_W12_IshigakiWall"), 365, -425, 90, 118, True),
            P("az-eave-nw", H("SM_W12_KawaraEave"), -365, -425, 90, 88, False, z=102.0),
            P("az-eave-ne", H("SM_W12_KawaraEave"), 365, -425, 90, 88, True, z=102.0),
            P("az-ishigaki-w", H("SM_W12_IshigakiWall"), -645, -130, 0, 118, False),
            P("az-ishigaki-e", H("SM_W12_IshigakiWall"), 645, -130, 180, 118, True),
            P("az-eave-w", H("SM_W12_KawaraEave"), -645, -130, 0, 82, False, z=100.0),
            P("az-eave-e", H("SM_W12_KawaraEave"), 645, -130, 180, 82, True, z=100.0),
            P("az-shoji-nw", H("SM_W12_ShojiScreen"), -180, -370, 90, 88, False),
            P("az-shoji-ne", H("SM_W12_ShojiScreen"), 180, -370, 90, 88, True),
            P("az-shoji-w", H("SM_W12_ShojiScreen"), -545, 110, 0, 84, False),
            P("az-shoji-e", H("SM_W12_ShojiScreen"), 545, 110, 180, 84, True),
            P("az-doro-nw", H("SM_W12_IshiDoro"), -525, -285, 20, 76, False),
            P("az-doro-ne", H("SM_W12_IshiDoro"), 525, -285, -20, 76, True),
            P("az-doro-sw", H("SM_W12_IshiDoro"), -530, 260, 12, 72, False),
            P("az-doro-se", H("SM_W12_IshiDoro"), 530, 260, -12, 72, True),
            P("az-door-w", W_CASTLE_DOOR, -560, -15, 0, 96, False),
            P("az-pine-nw", M_PINE, -695, -395, 25, 198, False),
            P("az-pine-ne", M_PINE, 695, -395, 145, 198, True),
            P("az-tree-sw", W_JACARANDA, -685, 275, 40, 155, False),
            P("az-tree-se", W_JACARANDA, 685, 275, 140, 155, True),
            P("az-screen-e", W_CN_SCREEN, 565, -15, 180, 62, True),
            # South near-band (Y > 271.33, |X| < 469.67 -> STRICTLY <= 22 UU!)
            P("az-s-boulder-w", M_BOULDER, -275, 345, 18, 20, True),
            P("az-s-lantern-c", M_LANTERN_SMALL, 0, 340, 0, 20, True),
            P("az-s-boulder-e", M_BOULDER, 275, 345, 62, 20, True),
        ]
        lights = [
            L("torii-lantern-n", 0, -395, 115, "#FFA44A", 78, 300),
            L("doro-nw", -525, -285, 86, "#FFB05A", 70, 320),
            L("doro-ne", 525, -285, 86, "#FFB05A", 70, 320),
            L("doro-sw", -530, 260, 82, "#FF9E44", 66, 320),
            L("doro-se", 530, 260, 82, "#FF9E44", 66, 320),
        ]
        fx = [
            _fx_lantern("az-fl-nw", -525, -285, 58, 0.42, 12011),
            _fx_lantern("az-fl-ne", 525, -285, 58, 0.42, 12012),
            _fx_lantern("az-fl-sw", -530, 260, 56, 0.40, 12013),
            _fx_lantern("az-fl-se", 530, 260, 56, 0.40, 12014),
            _fx_fireflies("az-maple-glint", 0, -385, 55, 12015, [1.9, 0.75, 0.3]),
        ]
        return {
            "mapName": "AzuchiCastle", "layoutKey": "azuchicastle",
            "props": props, "lights": lights, "fx": fx,
            "backdrop": _backdrop([0.28, 0.18, 0.34], [0.06, 0.05, 0.15], [1.0, 0.86, 0.72], 2.2, 21),
            "mapGrade": {"nightEV": -0.10, "nightSaturation": 0.90, "lift": 1.88, "nightTintLinear": [0.99, 0.99, 1.03], "maskSaturation": 1.44, "liftSaturation": 1.28, "maskInverseTintLinear": [0.99, 1.01, 0.96]},
            "notes": "Azuchi Castle (Wave 2 Marmoreal diorama): battered ishigaki masonry walls, curved kawara tile eaves with golden shachihoko, vermilion torii gate, stone ishi-doro lanterns, shoji screens, moat water.",
        }

    if slug == "venice":
        # 1337x866 @ 2/3 + 24 => frameHalf = (469.67, 312.67); tray half=(780,470) offsetY=-45 => Y[-515..425]
        props = [
            P("vn-bridge-n", H("SM_W12_VeniceBridge"), 0, -405, 90, 92, False),
            P("vn-palazzo-nw", H("SM_W12_PalazzoFacade"), -345, -435, 90, 198, False),
            P("vn-palazzo-ne", H("SM_W12_PalazzoFacade"), 345, -435, 90, 198, True),
            P("vn-palazzo-w1", H("SM_W12_PalazzoFacade"), -645, -185, 0, 192, False),
            P("vn-palazzo-w2", H("SM_W12_PalazzoFacade"), -645, 155, 0, 185, False),
            P("vn-palazzo-e1", H("SM_W12_PalazzoFacade"), 645, -185, 180, 192, True),
            P("vn-palazzo-e2", H("SM_W12_PalazzoFacade"), 645, 155, 180, 185, True),
            P("vn-gondola-w", H("SM_W12_Gondola"), -565, -25, 0, 38, False),
            P("vn-gondola-e", H("SM_W12_Gondola"), 565, 25, 180, 38, True),
            P("vn-pali-nw", H("SM_W12_CanalPali"), -530, -310, 15, 86, False),
            P("vn-pali-ne", H("SM_W12_CanalPali"), 530, -310, -15, 86, True),
            P("vn-pali-sw", H("SM_W12_CanalPali"), -535, 285, 25, 82, False),
            P("vn-pali-se", H("SM_W12_CanalPali"), 535, 285, -25, 82, True),
            P("vn-pinnace-ne", W_PINNACE, 665, -365, 145, 158, True),
            P("vn-statue-nw", W_STATUE, -540, -125, 0, 76, False),
            P("vn-statue-ne", W_STATUE, 540, -125, 180, 76, True),
            P("vn-lamp-nw", M_STREET_LAMP, -165, -370, 90, 118, False),
            P("vn-lamp-ne", M_STREET_LAMP, 165, -370, 90, 118, True),
            P("vn-lamp-w", W_LAMP2, -545, 115, 0, 88, False),
            P("vn-lamp-e", W_LAMP2, 545, 115, 180, 88, True),
            P("vn-tree-nw", W_ISLAND2, -685, -375, 25, 165, False),
            P("vn-crate-w", M_CRATE2, -555, 215, 15, 26, False),
            P("vn-barrel-e", M_BARREL_WOOD, 555, 215, -18, 32, True),
            # South near-band (Y > 312.67, |X| < 469.67 -> STRICTLY <= 22 UU!)
            P("vn-s-boulder-w", M_BUCKET, -255, 368, 12, 20, True),
            P("vn-s-lantern-c", M_LANTERN_SMALL, 0, 365, 0, 20, True),
            P("vn-s-crate-e", M_CRATE1, 255, 368, -15, 20, True),
        ]
        lights = [
            L("bridge-lamp-nw", -165, -370, 115, "#FFB05A", 74, 300),
            L("bridge-lamp-ne", 165, -370, 115, "#FFB05A", 74, 300),
            L("canal-lamp-w", -545, 115, 92, "#FFA248", 68, 330),
            L("canal-lamp-e", 545, 115, 92, "#FFA248", 68, 330),
            L("lagoon-moon-s", 0, 385, 65, "#78B8FF", 46, 330),
        ]
        fx = [
            _fx_lantern("vn-fl-nw", -165, -370, 108, 0.42, 12021),
            _fx_lantern("vn-fl-ne", 165, -370, 108, 0.42, 12022),
            _fx_lantern("vn-fl-w", -545, 115, 82, 0.38, 12023),
            _fx_lantern("vn-fl-e", 545, 115, 82, 0.38, 12024),
        ]
        return {
            "mapName": "Venice", "layoutKey": "venice",
            "props": props, "lights": lights, "fx": fx,
            "backdrop": _backdrop([0.22, 0.24, 0.44], [0.05, 0.07, 0.18], [0.95, 0.86, 0.78], 2.1, 22),
            # Fix baseline dE76=18.6 (gray-violet) and mapClip=0.63%: lower lift slightly, boost maskSaturation strongly!
            "mapGrade": {"nightEV": -0.28, "nightSaturation": 0.86, "lift": 1.28, "nightTintLinear": [0.97, 0.99, 1.05], "maskSaturation": 1.76, "liftSaturation": 1.46, "maskInverseTintLinear": [0.96, 1.01, 1.02]},
            "notes": "Venice Renaissance Grand Canal diorama: Venetian ochre palazzo facades, arched Istrian stone bridge, black-lacquer gondolas, striped mooring pali, merchant pinnace, and canal water.",
        }

    if slug == "globe-theatre":
        # 1337x866 @ 2/3 + 24 => frameHalf = (469.67, 312.67)
        props = [
            P("gl-canopy-n", H("SM_W12_GlobeCanopy"), 0, -415, 90, 178, False),
            P("gl-gallery-nw", H("SM_W12_TudorGallery"), -355, -430, 90, 192, False),
            P("gl-gallery-ne", H("SM_W12_TudorGallery"), 355, -430, 90, 192, True),
            P("gl-gallery-w1", H("SM_W12_TudorGallery"), -640, -170, 0, 188, False),
            P("gl-gallery-w2", H("SM_W12_TudorGallery"), -640, 165, 0, 182, False),
            P("gl-gallery-e1", H("SM_W12_TudorGallery"), 640, -170, 180, 188, True),
            P("gl-gallery-e2", H("SM_W12_TudorGallery"), 640, 165, 180, 182, True),
            P("gl-bench-nw", H("SM_W12_TheatreBench"), -175, -365, 90, 38, False),
            P("gl-bench-ne", H("SM_W12_TheatreBench"), 175, -365, 90, 38, True),
            P("gl-bench-w", H("SM_W12_TheatreBench"), -535, 20, 0, 38, False),
            P("gl-bench-e", H("SM_W12_TheatreBench"), 535, 20, 180, 38, True),
            P("gl-door-w", W_CASTLE_DOOR, -545, -285, 15, 102, False),
            P("gl-door-e", W_CASTLE_DOOR, 545, -285, 165, 102, True),
            P("gl-statue-w", W_STATUE, -545, 275, 25, 76, False),
            P("gl-statue-e", W_STATUE, 545, 275, 155, 76, True),
            P("gl-candles-nw", M_CANDLES, -520, -125, 0, 42, False),
            P("gl-candles-ne", M_CANDLES, 520, -125, 180, 42, True),
            P("gl-table-w", W_WOOD_TABLE, -545, 130, 0, 40, False),
            P("gl-barrel-e", M_BARREL_WOOD, 545, 130, 160, 34, True),
            P("gl-chest-nw", M_CHEST, -530, -350, 20, 32, False),
            P("gl-tree-nw", W_TREE_SM2, -685, -385, 30, 175, False),
            P("gl-tree-ne", W_TREE_SM2, 685, -385, 150, 175, True),
            # South near-band <= 22 UU
            P("gl-s-bucket-w", M_BUCKET, -250, 368, 15, 20, True),
            P("gl-s-lantern-c", M_LANTERN_SMALL, 0, 364, 0, 20, True),
            P("gl-s-crate-e", M_CRATE1, 250, 368, -12, 20, True),
        ]
        lights = [
            L("heavens-stage-n", 0, -380, 128, "#FFB65C", 80, 310),
            L("gallery-torch-nw", -520, -125, 92, "#FFA246", 70, 320),
            L("gallery-torch-ne", 520, -125, 92, "#FFA246", 70, 320),
            L("pit-lantern-sw", -535, 195, 86, "#FF9A40", 64, 320),
            L("pit-lantern-se", 535, 195, 86, "#FF9A40", 64, 320),
        ]
        fx = [
            _fx_lantern("gl-fl-n1", -115, -375, 42, 0.44, 12031),
            _fx_lantern("gl-fl-n2", 115, -375, 42, 0.44, 12032),
            _fx_lantern("gl-fl-w", -520, -125, 42, 0.40, 12033),
            _fx_lantern("gl-fl-e", 520, -125, 42, 0.40, 12034),
        ]
        return {
            "mapName": "GlobeTheatre", "layoutKey": "globetheatre",
            "props": props, "lights": lights, "fx": fx,
            "backdrop": _backdrop([0.30, 0.20, 0.24], [0.08, 0.05, 0.12], [1.0, 0.84, 0.66], 2.0, 23),
            "mapGrade": {"nightEV": -0.10, "nightSaturation": 0.90, "lift": 1.92, "nightTintLinear": [1.0, 0.99, 1.02], "maskSaturation": 1.54, "liftSaturation": 1.34, "maskInverseTintLinear": [0.98, 1.0, 1.04]},
            "notes": "Globe Theatre Elizabethan Bankside diorama: starry Heavens stage canopy, 3-tier half-timbered Tudor galleries, theatre benches, glowing stage candelabra, and warm playhouse lanterns.",
        }

    if slug == "yukon":
        # 1337x742 @ 2/3 + 24 => frameHalf = (469.67, 271.33)
        props = [
            P("yk-canyon-nw", H("SM_W12_CanyonRidgeRock"), -460, -430, 42, 148, False),
            P("yk-canyon-ne", H("SM_W12_CanyonRidgeRock"), 460, -430, 138, 148, True),
            P("yk-ridge-n", H("SM_W12_CanyonRidgeRock"), 0, -405, 90, 125, False),
            P("yk-ridge-w", H("SM_W12_CanyonRidgeRock"), -645, -185, 12, 118, False),
            P("yk-ridge-e", H("SM_W12_CanyonRidgeRock"), 645, -185, 168, 118, True),
            P("yk-wagon-nw", H("SM_W12_CoveredWagon"), -230, -370, 80, 84, False),
            P("yk-wagon-e", H("SM_W12_CoveredWagon"), 580, 115, 165, 84, True),
            P("yk-sluice-w", H("SM_W12_GoldSluice"), -565, 95, 12, 54, False),
            P("yk-sluice-ne", H("SM_W12_GoldSluice"), 240, -360, 102, 52, True),
            P("yk-tent-w", W_TENT, -615, 250, 22, 88, False),
            P("yk-tent-e", W_TENT, 615, -35, 155, 88, True),
            P("yk-firepit-nw", W_FIRE_PIT, -535, -35, 0, 26, False),
            P("yk-stove-e", W_STOVE, 535, 255, 0, 42, True),
            P("yk-fir-nw", W_FIR, -695, -385, 25, 185, False),
            P("yk-fir-ne", W_FIR, 695, -385, 145, 185, True),
            P("yk-pine-sw", M_PINE, -700, 325, 200, 178, False),
            P("yk-pine-se", M_PINE, 700, 325, 70, 178, True),
            P("yk-cliff-w", W_CLIFF, -695, 65, 10, 96, False),
            P("yk-cliff-e", W_CLIFF, 695, 205, 170, 96, True),
            P("yk-stump-w", W_STUMP, -535, -265, 15, 32, False),
            P("yk-barrel-e", M_BARREL_WOOD, 535, -265, -20, 34, True),
            # South near-band <= 22 UU
            P("yk-s-boulder-w", M_BOULDER, -275, 345, 18, 20, True),
            P("yk-s-lantern-c", M_LANTERN_SMALL, 0, 340, 0, 20, True),
            P("yk-s-boulder-e", M_BOULDER, 275, 345, 62, 20, True),
        ]
        lights = [
            L("camp-fire-w", -535, -35, 66, "#FF9638", 60, 320),
            L("wagon-lamp-nw", -230, -355, 88, "#FFB058", 54, 300),
            L("sluice-lamp-ne", 240, -355, 86, "#FFA448", 52, 300),
            L("tent-glow-e", 575, 115, 84, "#FFA044", 52, 310),
            L("river-dusk-s", 0, 365, 62, "#80B4FF", 36, 310),
        ]
        fx = (
            _fx_fire("yk-fp-w", -535, -35, 16, 0.54, 12041)
            + [_fx_lantern("yk-fl-nw", -230, -355, 58, 0.42, 12045), _fx_lantern("yk-fl-e", 535, 255, 42, 0.40, 12046)]
        )
        return {
            "mapName": "Yukon", "layoutKey": "yukon",
            "props": props, "lights": lights, "fx": fx,
            "backdrop": _backdrop([0.34, 0.22, 0.22], [0.08, 0.06, 0.14], [1.0, 0.86, 0.72], 2.1, 24),
            "mapGrade": {"nightEV": -0.10, "nightSaturation": 0.90, "lift": 1.84, "nightTintLinear": [0.99, 1.0, 1.02], "maskSaturation": 1.44, "liftSaturation": 1.28, "maskInverseTintLinear": [0.96, 1.0, 1.07]},
            "notes": "Yukon Autumn Gold-Rush Canyon diorama: stratified canyon cliffs, covered pioneer wagons, wooden gold sluices, canvas prospector tents, campfire & conifers, and Yukon river.",
        }

    # yukon-1900 (1337x742)
    props = [
        P("yk0-trestle-n", H("SM_W12_RailTrestle"), 0, -415, 90, 128, False),
        P("yk0-cabin-nw", H("SM_W12_LogCabinBay"), -385, -420, 82, 148, False),
        P("yk0-cabin-ne", H("SM_W12_LogCabinBay"), 385, -420, 98, 148, True),
        P("yk0-cabin-w", H("SM_W12_LogCabinBay"), -625, -145, 0, 145, False),
        P("yk0-cabin-e", H("SM_W12_LogCabinBay"), 625, 145, 180, 145, True),
        P("yk0-trestle-e", H("SM_W12_RailTrestle"), 620, -145, 180, 120, True),
        P("yk0-ore-nw", H("SM_W12_OreCart"), -195, -355, 85, 48, False),
        P("yk0-ore-ne", H("SM_W12_OreCart"), 195, -355, 95, 48, True),
        P("yk0-flatcar-w", W_FLATCAR, -640, 145, 90, 38, False),
        P("yk0-track-w", W_RAIL_TRACK, -545, -10, 0, 14, False),
        P("yk0-sleeper-w", W_SLEEPER_WALL, -555, 285, 15, 58, False),
        P("yk0-sleeper-e", W_SLEEPER_WALL, 555, 285, 165, 58, True),
        P("yk0-tent-e", W_TENT, 610, -305, 145, 86, True),
        P("yk0-stove-w", W_STOVE, -530, -285, 0, 44, False),
        P("yk0-stove-e", W_STOVE, 530, -15, 0, 44, True),
        P("yk0-fir-nw", W_FIR, -695, -385, 25, 192, False),
        P("yk0-fir-ne", W_FIR, 695, -385, 145, 192, True),
        P("yk0-pine-sw", M_PINE, -700, 325, 210, 178, False),
        P("yk0-pine-se", M_PINE, 700, 325, 65, 178, True),
        P("yk0-rock-w", M_ROCK_FACE2, -700, 35, 15, 98, False),
        P("yk0-rock-e", M_ROCK_FACE2, 700, 25, 165, 98, True),
        # South near-band <= 22 UU
        P("yk0-s-boulder-w", M_BOULDER, -275, 345, 22, 20, True),
        P("yk0-s-lantern-c", M_LANTERN_SMALL, 0, 340, 0, 20, True),
        P("yk0-s-boulder-e", M_BOULDER, 275, 345, 60, 20, True),
    ]
    lights = [
        L("cabin-warm-nw", -385, -365, 92, "#FFA246", 76, 320),
        L("cabin-warm-ne", 385, -365, 92, "#FFA246", 76, 320),
        L("stove-fire-w", -530, -285, 68, "#FF8E34", 72, 320),
        L("depot-lamp-e", 555, 115, 88, "#FFB05C", 70, 330),
        L("klondike-ice-s", 0, 365, 64, "#72C8FF", 50, 330),
    ]
    fx = (
        _fx_fire("yk0-st-w", -530, -285, 42, 0.42, 12051)
        + [_fx_lantern("yk0-fl-e", 530, -15, 44, 0.42, 12055), _fx_fireflies("yk0-aurora", 0, -375, 76, 12056, [0.5, 2.0, 2.2])]
    )
    return {
        "mapName": "Yukon1900", "layoutKey": "yukon1900",
        "props": props, "lights": lights, "fx": fx,
        "backdrop": _backdrop([0.16, 0.30, 0.44], [0.04, 0.09, 0.20], [0.76, 0.92, 1.0], 2.2, 25),
        "mapGrade": {"nightEV": -0.10, "nightSaturation": 0.90, "lift": 1.84, "nightTintLinear": [0.96, 1.0, 1.05], "maskSaturation": 1.44, "liftSaturation": 1.28, "maskInverseTintLinear": [0.96, 1.0, 1.06]},
        "notes": "Yukon 1900 Klondike Railway Frontier diorama: creosote timber rail trestles, chinked log cabins, mine ore carts, railway flatcar & tracks, barrel stoves, snow pines, and aurora mist.",
    }


def apply_and_validate(apply_changes: bool) -> int:
    bounds = _load_bounds_map()
    profs = json.loads(PROFILES_PATH.read_text(encoding="utf-8"))
    boards_by_id = {b["id"]: b for b in profs["boards"]}
    lights_by_id = profs["lightProfiles"]
    errors: list[str] = []

    def _check_mesh_exists(mesh: str, ctx: str) -> None:
        if mesh.startswith("/Game/"):
            rel = mesh[len("/Game/") :] + ".uasset"
            if not (CONTENT_DIR / rel).is_file():
                errors.append(f"{ctx} missing mesh .uasset: {mesh}")

    # ===================================================================== WAVE 1 (Stage A: 4 Boards)
    # 1. SOHO: replace mismatched bright StarterCC0 houses in soho.concept.layout.json with Wave12 Victorian London props
    soho_ov_path = ENV_DIR / "soho.concept.layout.json"
    soho_ov = json.loads(soho_ov_path.read_text(encoding="utf-8"))
    P = lambda pid, m, x, y, yaw, h, cs=None, z=-3.0: _prop(pid, m, x, y, yaw, h, bounds, cs, z)
    bad_soho = {"mk-soho-townhouses-w", "mk-soho-brick-block-e", "mk-soho-townhouses-ne"}
    kept_soho = [p for p in soho_ov["props"]["add"] if p["id"] not in bad_soho and not p["id"].startswith("w12-soho-")]
    w12_soho_props = [
        P("w12-soho-facade-w", H("SM_W12_VictorianFacade"), -685, 130, 0, 195, False),
        P("w12-soho-shop-ne", H("SM_W12_VictorianShopfront"), 685, -245, 180, 148, True),
        P("w12-soho-facade-e", H("SM_W12_VictorianFacade"), 685, 95, 180, 195, True),
        P("w12-soho-cab-nw", H("SM_W12_HansomCab"), -605, -265, 18, 72, False),
        P("w12-soho-postbox-w", H("SM_W12_VictorianPostbox"), -515, 150, 0, 48, False),
        P("w12-soho-wharf-sw", H("SM_W12_ThamesWharf"), -565, 365, 90, 52, True),
        P("w12-soho-skiff-se", H("SM_W12_ThamesSkiff"), 555, 365, 98, 28, True),
        # South near-band <= 22 UU (SM_W12_LondonBollard!)
        P("w12-soho-bollard-w", H("SM_W12_LondonBollard"), -335, 355, 0, 20.4, True),
        P("w12-soho-bollard-e", H("SM_W12_LondonBollard"), 315, 355, 0, 20.4, True),
    ]
    for p in w12_soho_props:
        _check_mesh_exists(p["mesh"], "soho.concept")
    soho_ov["props"]["add"] = kept_soho + w12_soho_props
    soho_ov["notes"] = "Soho ConceptPaste overlay (Wave-1 Marmoreal parity): removed mismatched StarterCC0 suburban houses and installed bespoke Wave12 dark-brick Victorian London facades, burgundy-awning shopfront, hansom cab, Thames wharf & skiff, postbox, and <=22UU south-quay bollards."

    # Fix Soho Jaccard < 0.5 in both soho.layout.json AND conceptPaste.lights, and lift mapY 60 -> ~95
    soho_base_path = ENV_DIR / "soho.layout.json"
    soho_base = json.loads(soho_base_path.read_text(encoding="utf-8"))
    soho_radii = {"lamp-west-gate": 360, "lamp-market-north": 320, "lamp-east-gate": 360, "lamp-warehouse-ne": 340, "quay-cold-lamp": 340}
    for lt in soho_base.get("lights") or []:
        if lt["id"] in soho_radii:
            lt["radius"] = soho_radii[lt["id"]]
    soho_board = boards_by_id["soho-authored"]
    for lt in (soho_board.get("conceptPaste") or {}).get("lights") or []:
        if lt["id"] in soho_radii:
            lt["radius"] = soho_radii[lt["id"]]
    lights_by_id["soho-night"]["mapGrade"] = {
        "nightEV": -0.06, "nightSaturation": 0.92, "lift": 2.02,
        "nightTintLinear": [1.02, 1.0, 0.98], "maskSaturation": 1.44, "liftSaturation": 1.30, "maskInverseTintLinear": [1.02, 1.0, 0.96],
    }

    # 2. BASKERVILLE MANOR: add bespoke Wave12 Dartmoor Gothic architectural accents + boost mapY 63.5 -> ~95
    bm_ov_path = ENV_DIR / "baskervillemanor.scene.layout.json"
    bm_ov = json.loads(bm_ov_path.read_text(encoding="utf-8"))
    kept_bm = [p for p in bm_ov["props"]["add"] if not p["id"].startswith("w12-bm-")]
    w12_bm_props = [
        P("w12-bm-granite-nw", H("SM_W12_ManorGraniteWall"), -645, -455, 82, 168, False, z=-18.0),
        P("w12-bm-slate-ne", H("SM_W12_ManorSlateEave"), 655, -445, 98, 96, True, z=-14.0),
        P("w12-bm-hound-w", H("SM_W12_HoundStatue"), -635, -80, 15, 86, False, z=-18.0),
        P("w12-bm-pier-sw", H("SM_W12_ManorGatepostPier"), -530, 395, 0, 92, True, z=-18.0),
        P("w12-bm-pier-se", H("SM_W12_ManorGatepostPier"), 530, 395, 180, 92, True, z=-18.0),
        P("w12-bm-fence-sw", H("SM_W12_WroughtIronFence"), -660, 385, 80, 62, False, z=-18.0),
        P("w12-bm-fence-se", H("SM_W12_WroughtIronFence"), 660, 385, 100, 62, True, z=-18.0),
    ]
    for p in w12_bm_props:
        _check_mesh_exists(p["mesh"], "baskervillemanor.scene")
    bm_ov["props"]["add"] = kept_bm + w12_bm_props
    lights_by_id["baskerville-manor-light"]["mapGrade"] = {
        "nightEV": -0.06, "nightSaturation": 0.92, "lift": 2.02,
        "nightTintLinear": [1.04, 1.0, 0.95], "maskSaturation": 1.42, "liftSaturation": 1.28, "maskInverseTintLinear": [1.04, 1.0, 0.92],
    }

    # 3. SHERWOOD FOREST: remove straight-row StarterCC0 shrub_01 + add bespoke Wave12 Outlaw camp props + warm glow + boost mapY & brown-green dE76
    sh_ov_path = ENV_DIR / "sherwoodforest.scene.layout.json"
    sh_ov = json.loads(sh_ov_path.read_text(encoding="utf-8"))
    kept_sh = [p for p in sh_ov["props"]["add"] if p["id"] != "mk-sher-shrub-south-e" and not p["id"].startswith("w12-sh-")]
    w12_sh_props = [
        P("w12-sh-shelter-nw", H("SM_W12_OutlawShelter"), -455, -455, 78, 86, False, z=-18.0),
        P("w12-sh-cauldron-n", H("SM_W12_OutlawCauldron"), 30, -405, 15, 62, False, z=-18.0),
        P("w12-sh-target-ne", H("SM_W12_ArcheryTarget"), 415, -405, 115, 68, True, z=-18.0),
        P("w12-sh-bridge-w", H("SM_W12_CreekFootbridge"), -585, 110, 12, 46, False, z=-18.0),
        P("w12-sh-hollow-se", H("SM_W12_HollowLog"), 575, 290, 145, 36, True, z=-18.0),
        P("w12-sh-tree-nw", W_TREE_SM2, -625, -445, 35, 175, False, z=-18.0),
        P("w12-sh-tree-ne", W_ISLAND2, 625, -435, 145, 175, True, z=-18.0),
    ]
    for p in w12_sh_props:
        _check_mesh_exists(p["mesh"], "sherwoodforest.scene")
    sh_ov["props"]["add"] = kept_sh + w12_sh_props
    sh_board = boards_by_id["sherwood-forest-authored"]
    for lt in ((sh_board.get("conceptPaste") or {}).get("lit3d") or {}).get("lights") or []:
        if lt["id"] == "camp-campfire":
            lt["intensityCd"] = 96
            lt["colorSrgb"] = "#FF9234"
        elif lt["id"] == "camp-lantern-ne":
            lt["intensityCd"] = 68
        elif lt["id"] == "tax-cart-lantern-e":
            lt["intensityCd"] = 64
    lights_by_id["sherwood-forest-light"]["mapGrade"] = {
        "nightEV": 0.02, "nightSaturation": 0.96, "lift": 2.02,
        "nightTintLinear": [1.01, 1.02, 0.93], "maskSaturation": 1.66, "liftSaturation": 1.42, "maskInverseTintLinear": [0.95, 1.01, 1.09],
    }
    sh_hl = lights_by_id["sherwood-forest-light"].get("heroLight")
    if isinstance(sh_hl, dict):
        if isinstance(sh_hl.get("key"), dict):
            sh_hl["key"]["lux"] = 9.7
        if isinstance(sh_hl.get("rim"), dict):
            sh_hl["rim"]["lux"] = 4.85

    # 4. SARPEDON: preserve gold island, tighten campfire-w radius for Jaccard < 0.5, add 3 clean Greek accents
    sa_base_path = ENV_DIR / "sarpedon.layout.json"
    sa_base = json.loads(sa_base_path.read_text(encoding="utf-8"))
    for lt in sa_base.get("lights") or []:
        if lt["id"] == "campfire-w":
            lt["radius"] = 330
        elif lt["id"] == "campfire-nw":
            lt["radius"] = 380
    sa_ov_path = ENV_DIR / "sarpedon.scene.layout.json"
    sa_ov = json.loads(sa_ov_path.read_text(encoding="utf-8"))
    kept_sa = [p for p in sa_ov["props"]["add"] if not p["id"].startswith("w12-sa-")]
    w12_sa_props = [
        P("w12-sa-col-nw", H("SM_W12_DoricColumnBroken"), -620, -345, 25, 76, False, z=-12.0),
        P("w12-sa-amphora-w", H("SM_W12_AmphoraCluster"), -575, 230, 18, 36, False, z=-12.0),
        P("w12-sa-medusa-ne", H("SM_W12_MedusaStatue"), 555, -355, 145, 86, True, z=-12.0),
    ]
    for p in w12_sa_props:
        _check_mesh_exists(p["mesh"], "sarpedon.scene")
    sa_ov["props"]["add"] = kept_sa + w12_sa_props

    # ===================================================================== WAVE 2 (Stage B: 5 Boards)
    ground_rep: dict[str, Any] = {}
    if WAVE12_UE5_REPORT.is_file():
        ground_rep = json.loads(WAVE12_UE5_REPORT.read_text(encoding="utf-8")).get("grounds") or {}
    wave2_written: list[tuple[Path, dict[str, Any]]] = []
    for slug in ("azuchi-castle", "venice", "globe-theatre", "yukon", "yukon-1900"):
        sc = build_wave2_scene(slug, bounds)
        lay_path = ENV_DIR / f"{sc['layoutKey']}.layout.json"
        orig = json.loads(lay_path.read_text(encoding="utf-8"))
        for p in sc["props"]:
            _check_mesh_exists(p["mesh"], slug)

        # Find board in S08ArtBoardProfiles.json
        board = None
        for b in profs["boards"]:
            ms = (b.get("match") or {}).get("mapSlug")
            if ms == slug or b["id"].startswith(slug):
                board = b
                break
        if board is None:
            errors.append(f"Profile board not found for {slug}")
            continue

        ground_mi = f"/Game/EnvKit/Ground/MI_EnvGround_{sc['mapName']}"
        if not (CONTENT_DIR / "EnvKit" / "Ground" / f"MI_EnvGround_{sc['mapName']}.uasset").is_file():
            errors.append(f"{slug}: missing {ground_mi}.uasset")
        ginfo = ground_rep.get(slug) or {}

        updated_lay = {
            "schema": "unmatched.env-layout/1",
            "map": sc["layoutKey"],
            "boardId": orig["boardId"],
            "tray": orig["tray"],
            "apron": orig["apron"],
            "ground": {
                "mode": "runtime",
                "material": ground_mi,
                "z": -1.0,
                "frameOverlapUU": 2.0,
                "insetUU": 0.0,
                "splatRect": ginfo.get("splatRect", [-820.0, -560.0, 820.0, 470.0]),
                "splat": f"unreal/Unmatched/Saved/EnvKit/GroundSources/Wave2/T_EnvGround_{sc['mapName']}_Splat.png",
                "splatSha256": ginfo.get("splatSha256", "00"),
                "notes": f"Custom themed 4-layer M_EnvGround for {sc['mapName']}",
            },
            "props": sc["props"],
            "lights": sc["lights"],
            "fx": sc["fx"],
            "notes": sc["notes"],
        }
        for e in lc.check_tray_bounds(updated_lay):
            errors.append(f"{slug} tray: {e}")

        # Update board backdrop + lightProfile mapGrade
        board["backdrop"] = sc["backdrop"]
        for e in bd.validate_block(board["backdrop"], bd.map_half(board), board["id"]):
            errors.append(f"{slug} backdrop: {e}")
        lp_id = board.get("light")
        if lp_id in lights_by_id:
            lights_by_id[lp_id]["mapGrade"] = sc["mapGrade"]
            if len(lights_by_id[lp_id].get("points") or []) > 1:
                lights_by_id[lp_id]["points"] = lights_by_id[lp_id]["points"][:1]

        wave2_written.append((lay_path, updated_lay))
        print(f"{slug}: props={len(sc['props'])} lights={len(sc['lights'])}+1 fx={len(sc['fx'])} ground={ground_mi}")

    # Validate full S08ArtBoardProfiles.json
    for e in abf.check_profiles(profs):
        errors.append(f"profiles: {e}")

    if errors:
        print("ERRORS:")
        for e in errors:
            print("  -", e)
        return 1

    if apply_changes:
        soho_ov_path.write_text(json.dumps(soho_ov, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        soho_base_path.write_text(json.dumps(soho_base, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        bm_ov_path.write_text(json.dumps(bm_ov, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        sh_ov_path.write_text(json.dumps(sh_ov, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        sa_base_path.write_text(json.dumps(sa_base, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        sa_ov_path.write_text(json.dumps(sa_ov, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        for p, doc in wave2_written:
            p.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        PROFILES_PATH.write_text(json.dumps(profs, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        print("WAVE12-UPGRADE APPLIED: 9/9 boards PASS (0 errors)")
    else:
        print("WAVE12-UPGRADE VALIDATED (dry-run): 9/9 boards PASS (0 errors)")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    return apply_and_validate(apply_changes=a.apply)


if __name__ == "__main__":
    raise SystemExit(main())
