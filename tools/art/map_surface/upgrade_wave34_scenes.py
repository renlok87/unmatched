#!/usr/bin/env python3
"""Upgrade all 19 Wave 3 + Wave 4 UE5 boards (heorot + 16 Wave 3 + 2 Wave 4 T2-LG co-op)
to Marmoreal Visual Parity:
  - Custom themed M_EnvGround (MI_EnvGround_<MapName>) on every board (zero bare grey rock)
  - Per-map atmospheric backdrop (2-layer drifting mist + horizon/moon glow) in S08ArtBoardProfiles.json
  - Dense theme-pure 3D perimeters using all 49 SM_W34_* hero landmarks + curated Wave34 CC0/NASA + StarterCC0
  - Live CPU Niagara FX (/Game/EnvKit/FX/NS_Env_*)
  - Calibrated mapGrade + heroLight + outer practical point lights (combined <= 6, Jaccard < 0.5)
  - Stage E T2-LG wiring (SM_MapFrame002_LG + SM_EnvTray_T2_LG) on mcminnville-or & point-pleasant

Usage:
  python -B tools/art/map_surface/upgrade_wave34_scenes.py --apply
  python -B tools/art/map_surface/upgrade_wave34_scenes.py --validate-only
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[3]
PROFILES_PATH = REPO / "unreal" / "Unmatched" / "Config" / "ArtBoards" / "S08ArtBoardProfiles.json"
LAYOUTS_DIR = REPO / "unreal" / "Unmatched" / "Config" / "ArtBoards" / "EnvLayouts"
TOPO_DIR = REPO / "backend" / "prisma" / "fixtures" / "boards"
CONTENT_DIR = REPO / "unreal" / "Unmatched" / "Content"
WAVE34_REPORT = REPO / "docs" / "art-pipeline" / "map-kits" / "wave34-assets-report.json"
WAVE34_UE5_REPORT = REPO / "docs" / "art-pipeline" / "map-kits" / "wave34-ue5-import-report.json"
STARTER_UE5_REPORT = REPO / "docs" / "art-pipeline" / "map-kits" / "starter-cc0-ue5-import-report.json"

sys.path.insert(0, str(REPO / "tools" / "art"))
sys.path.insert(0, str(REPO / "tools" / "art" / "map_surface"))
sys.path.insert(0, str(REPO / "tools" / "art" / "env_kit"))

W34_HERO = "/Game/EnvKit/MapKitLibrary/Wave34/HeroProps"
W34_MOD = "/Game/EnvKit/MapKitLibrary/Wave34/Models"
ST_MOD = "/Game/EnvKit/MapKitLibrary/StarterCC0/Models"

# Curated clean asset shortcuts
def H(name: str) -> str:
    return f"{W34_HERO}/{name}"


def C(slug: str, fbx: str) -> str:
    return f"{W34_MOD}/{slug}/{fbx}"


def S(slug: str, fbx: str) -> str:
    return f"{ST_MOD}/{slug}/{fbx}"


# Reusable clean CC0 assets (verified visually on contact sheets; ZERO showcase strips or mismatched suburban houses!)
M_PINE = S("pine_tree_01", "SM_MK_PineTree01")
M_ISLAND_TREE = S("island_tree_01", "SM_MK_IslandTree01")
M_FERN = S("fern_02", "SM_MK_Fern02")
M_BOULDER = S("boulder_01", "SM_MK_Boulder01")
M_ROCK_FACE1 = S("rock_face_01", "SM_MK_RockFace01")
M_ROCK_FACE2 = S("rock_face_02", "SM_MK_RockFace02")
M_DEAD_LOG = S("dead_tree_trunk_02", "SM_MK_DeadTreeTrunk02")
M_LANTERN_WOOD = S("wooden_lantern_01", "SM_MK_WoodenLantern01")
M_LANTERN_SMALL = S("Lantern_01", "SM_MK_Lantern01")
M_STREET_LAMP = S("street_lamp_01", "SM_MK_StreetLamp01")
M_POST_LIGHT = S("4-m-post-top-area-light-1657b1f7", "SM_MK_4MPostTopAreaLight1657b1f7")
M_BARREL_WOOD = S("wine_barrel_01", "SM_MK_WineBarrel01")
M_CRATE1 = S("wooden_crate_01", "SM_MK_WoodenCrate01")
M_CRATE2 = S("wooden_crate_02", "SM_MK_WoodenCrate02")
M_BUCKET = S("wooden_bucket_01", "SM_MK_WoodenBucket01")
M_CHEST = S("treasure_chest", "SM_MK_TreasureChest")
M_BENCH = S("painted_wooden_bench", "SM_MK_PaintedWoodenBench")
M_CANDLES = S("brass_candleholders", "SM_MK_BrassCandleholders")
M_FENCE_MESH = S("3d-v-mesh-fence-panel-2500-x-2030-with-posts-5831d227", "SM_MK_3dVMeshFencePanel2500X2030WithPosts5831d227")

# Wave 3/4 CC0/NASA verified clean models
W_BARN_ARCH = C("arch-storage-barn-15-x-30-m-open-ends-with-round-bales-d5044896", "SM_MK_ArchStorageBarn15X30MOpenEndsWithRoundBalesD5044896")
W_GRAIN_BIN = C("corrugated-grain-bin-10-m-with-roof-ladder-and-catwalk-gener-235a1392", "SM_MK_CorrugatedGrainBin10MWithRoofLadderAndCatwalkGener235a1392")
W_COTTAGE = C("cottage-with-pitched-roof-bc88ab4f", "SM_MK_CottageWithPitchedRoofBc88ab4f")
W_QUONSET = C("quonset-hut-6-x-12-m-semicircular-1126bb74", "SM_MK_QuonsetHut6X12MSemicircular1126bb74")
W_TRUSS_CC0 = C("steel-truss-bridge-0e87a809", "SM_MK_SteelTrussBridge0e87a809")
W_PALM_CURVED = C("coconut-palm-with-curved-trunk-15-m-3ac10ffa", "SM_MK_CoconutPalmWithCurvedTrunk15M3ac10ffa")
W_PALM_FAN = C("traveller-s-palm-fan-of-leaves-8-m-65df30f0", "SM_MK_TravellerSPalmFanOfLeaves8M65df30f0")
W_SLEIGH_CC0 = C("wooden-sleigh-2-m-with-gift-sack-c6e8f110", "SM_MK_WoodenSleigh2MWithGiftSackC6e8f110")
W_GIFTS = C("wrapped-gift-boxes-with-ribbons-and-bows-set-of-three-93bd6c55", "SM_MK_WrappedGiftBoxesWithRibbonsAndBowsSetOfThree93bd6c55")
W_DISH70 = C("nasa_70m_dish", "SM_MK_Nasa70mDish")
W_ANTHURIUM = C("anthurium_botany_01", "SM_MK_AnthuriumBotany01")
W_VASE = C("antique_ceramic_vase_01", "SM_MK_AntiqueCeramicVase01")
W_BARREL_BLUE = C("barrel_03", "SM_MK_Barrel03")
W_DIYA = C("brass_diya_lantern", "SM_MK_BrassDiyaLantern")
W_BARRIER = C("concrete_road_barrier", "SM_MK_ConcreteRoadBarrier")
W_CASTLE_DOOR = C("large_castle_door", "SM_MK_LargeCastleDoor")
W_LIFEBUOY = C("lifebuoy", "SM_MK_Lifebuoy")
W_TRASH_CAN = C("metal_trash_can", "SM_MK_MetalTrashCan")
W_NAMA_ROCKS = C("namaqualand_boulders_01", "SM_MK_NamaqualandBoulders01")
W_GEN = C("portable_generator", "SM_MK_PortableGenerator")
W_POWERBOX = C("power_box_01", "SM_MK_PowerBox01")
W_PROPANE = C("propane_tank", "SM_MK_PropaneTank")
W_FIRE_PIT = C("stone_fire_pit", "SM_MK_StoneFirePit")
W_RADIO = C("vintage_radio_transceiver", "SM_MK_VintageRadioTransceiver")
W_LADDER = C("wooden_ladder", "SM_MK_WoodenLadder")
W_MIL_CRATE = C("wooden_military_crate", "SM_MK_WoodenMilitaryCrate")
W_WOOD_TABLE = C("wooden_table_02", "SM_MK_WoodenTable02")


def _load_bounds_map() -> dict[str, list[float]]:
    bounds: dict[str, list[float]] = {}
    if WAVE34_REPORT.is_file():
        d = json.loads(WAVE34_REPORT.read_text(encoding="utf-8"))
        for p in (d.get("heroProps") or {}).get("props") or []:
            bounds[p["ueTargetPath"]] = [float(x) for x in p["boundsUeUU"]]
        for m in (d.get("cc0Pool") or {}).get("models") or []:
            bounds[m["ueTargetPath"]] = [float(x) for x in m["boundsUeUU"]]
    if WAVE34_UE5_REPORT.is_file():
        d = json.loads(WAVE34_UE5_REPORT.read_text(encoding="utf-8"))
        for info in ((d.get("wave34Assets") or {}).get("assets") or {}).values():
            if info.get("asset") and info.get("boundsSizeUU"):
                bounds[info["asset"]] = [float(x) for x in info["boundsSizeUU"]]
    if STARTER_UE5_REPORT.is_file():
        d = json.loads(STARTER_UE5_REPORT.read_text(encoding="utf-8"))
        models = d.get("models") or []
        if isinstance(models, dict):
            models = list(models.values())
        for m in models:
            slug = m.get("slug") or ""
            fbx = m.get("ueMesh") or m.get("assetName") or ""
            sz = m.get("boundsSizeUU")
            if slug and sz:
                # Reconstruct /Game path if needed
                ue = fbx if fbx.startswith("/Game/") else f"{ST_MOD}/{slug}/SM_MK_{''.join(p[:1].upper()+p[1:] for p in slug.replace('_','-').split('-') if p)}"
                bounds[ue] = [float(x) for x in sz]
                # Also map by exact fbx filename on disk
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
        # Key light (-55, 30, 0) projects shadows toward (+X, +Y): disable shadow on tall W/NW props near board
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


def _backdrop(mist1_col: list[float], mist2_col: list[float], moon_col: list[float] | None = None, moon_int: float = 2.0, seed: int = 5, moon_depth: float = 5200) -> dict[str, Any]:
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
            "depthUU": moon_depth,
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


# --------------------------------------------------------------------------- 19 Board Scene Recipes
def build_wave34_scene(slug: str, bounds: dict[str, list[float]]) -> dict[str, Any]:
    """Return {mapName, layoutKey, isLg, props, lights, fx, backdrop, mapGrade, heroLight, notes}."""
    P = lambda pid, m, x, y, yaw, h, cs=None, z=-3.0: _prop(pid, m, x, y, yaw, h, bounds, cs, z)
    L = _light

    if slug == "heorot":
        props = [
            P("heorot-gable-n", H("SM_W34_MeadHallGable"), 0, -405, 90, 175, False),
            P("heorot-gable-nw", H("SM_W34_MeadHallGable"), -380, -395, 75, 148, False),
            P("heorot-gable-ne", H("SM_W34_MeadHallGable"), 380, -395, 105, 148, True),
            P("heorot-door-w", H("SM_W34_HeorotDoor"), -530, -145, 0, 108, False),
            P("heorot-door-e", H("SM_W34_HeorotDoor"), 530, -145, 180, 108, True),
            P("heorot-door-nw", W_CASTLE_DOOR, -545, 95, 10, 102, False),
            P("heorot-hearth-n", H("SM_W34_HearthPit"), -195, -350, 15, 58, False),
            P("heorot-hearth-e", H("SM_W34_HearthPit"), 585, 65, -20, 56, True),
            P("heorot-firepit-w", W_FIRE_PIT, -610, -25, 18, 28, False),
            P("heorot-shields-nw", H("SM_W34_VikingShieldRack"), -290, -335, 85, 86, False),
            P("heorot-shields-ne", H("SM_W34_VikingShieldRack"), 255, -335, 95, 86, True),
            P("heorot-shields-e", H("SM_W34_VikingShieldRack"), 555, -245, 170, 82, True),
            P("heorot-table-w", W_WOOD_TABLE, -605, 225, 92, 42, False),
            P("heorot-barrel-w", M_BARREL_WOOD, -525, 235, 20, 32, False),
            P("heorot-barrel-e", M_BARREL_WOOD, 540, 210, -30, 32, True),
            P("heorot-pine-nw", M_PINE, -695, -395, 25, 195, False),
            P("heorot-pine-ne", M_PINE, 695, -385, 145, 195, True),
            P("heorot-pine-sw", M_PINE, -690, 315, 210, 165, False),
            P("heorot-pine-se", M_PINE, 695, 300, 65, 165, True),
            P("heorot-rock-w", M_ROCK_FACE2, -700, -130, 12, 95, False),
            P("heorot-rock-e", M_ROCK_FACE2, 700, -110, 168, 95, True),
            # South near-band (Y > 271.33, |X| < 469.67 -> STRICTLY <= 22 UU!)
            P("heorot-s-boulder-w", M_BOULDER, -260, 345, 22, 20, True),
            P("heorot-s-lantern-c", M_LANTERN_SMALL, -35, 338, 12, 20, True),
            P("heorot-s-barrel-e", M_BUCKET, 185, 342, -18, 20, True),
            P("heorot-s-boulder-e", M_BOULDER, 355, 350, 70, 21, True),
        ]
        lights = [
            L("hearth-n", -195, -355, 72, "#FF9B3E", 78, 300),
            L("hall-portal-n", 0, -365, 115, "#FFB662", 68, 320),
            L("hearth-e", 585, 65, 68, "#FF9438", 74, 340),
            L("firepit-w", -610, -25, 62, "#FF9840", 70, 340),
            L("fjord-rim-s", 0, 365, 58, "#7FB2FF", 44, 340),
        ]
        fx = _fx_fire("heorot-hearth-n", -195, -350, 22, 0.58, 34010) + _fx_fire("heorot-hearth-e", 585, 65, 20, 0.54, 34014) + [_fx_lantern("heorot-s-fl", -35, 338, 12, 0.32, 34019)]
        return {
            "mapName": "Heorot", "layoutKey": "heorot", "isLg": False,
            "props": props, "lights": lights, "fx": fx,
            "backdrop": _backdrop([0.22, 0.30, 0.48], [0.05, 0.08, 0.16], [0.76, 0.84, 1.0], 2.1, 31),
            "mapGrade": {"nightEV": -0.18, "nightSaturation": 0.85, "lift": 1.65, "nightTintLinear": [0.97, 1.0, 1.04], "maskSaturation": 1.38, "liftSaturation": 1.24, "maskInverseTintLinear": [0.99, 1.01, 0.96]},
            "notes": "Heorot Nordic Mead-Hall diorama: dragon timber gables, portable Viking door landmarks, stone hearths, shield racks, frosted pines, and animated hearth flames.",
        }

    if slug == "hanging-gardens":
        props = [
            P("hg-arch-n", H("SM_W34_BabylonArch"), 0, -425, 90, 175, False),
            P("hg-arch-nw", H("SM_W34_BabylonArch"), -355, -420, 90, 155, False),
            P("hg-arch-ne", H("SM_W34_BabylonArch"), 355, -420, 90, 155, True),
            P("hg-arch-w", H("SM_W34_BabylonArch"), -615, -165, 0, 155, False),
            P("hg-arch-e", H("SM_W34_BabylonArch"), 615, -165, 180, 155, True),
            P("hg-planter-nw", H("SM_W34_TerracePlanter"), -565, 70, 0, 88, False),
            P("hg-planter-ne", H("SM_W34_TerracePlanter"), 565, 70, 180, 88, True),
            P("hg-planter-n1", H("SM_W34_TerracePlanter"), -185, -385, 90, 76, False),
            P("hg-planter-n2", H("SM_W34_TerracePlanter"), 185, -385, 90, 76, True),
            P("hg-palm-nw", W_PALM_CURVED, -690, -385, 35, 205, False),
            P("hg-palm-ne", W_PALM_CURVED, 690, -375, 145, 205, True),
            P("hg-palm-sw", W_PALM_CURVED, -685, 280, -35, 175, False),
            P("hg-palm-se", W_PALM_CURVED, 685, 275, -145, 175, True),
            P("hg-fan-w", W_PALM_FAN, -660, -25, 20, 130, False),
            P("hg-fan-e", W_PALM_FAN, 660, -25, 160, 130, True),
            P("hg-anth-w", W_ANTHURIUM, -555, 215, 30, 32, False),
            P("hg-anth-e", W_ANTHURIUM, 555, 215, 140, 32, True),
            P("hg-vase-nw", W_VASE, -515, -290, 15, 36, False),
            P("hg-vase-ne", W_VASE, 515, -290, -15, 36, True),
            P("hg-diya-w", W_DIYA, -518, -60, 0, 32, False),
            P("hg-diya-e", W_DIYA, 518, -60, 180, 32, True),
            P("hg-rocks-sw", W_NAMA_ROCKS, -610, 355, 25, 24, False),
            P("hg-rocks-se", W_NAMA_ROCKS, 610, 355, 155, 24, True),
            # South near-band <= 22 UU
            P("hg-s-anth-w", W_ANTHURIUM, -265, 365, 12, 20, True),
            P("hg-s-diya-c", W_DIYA, 0, 356, 0, 20, True),
            P("hg-s-rocks-e", W_NAMA_ROCKS, 245, 365, 42, 20, True),
        ]
        lights = [
            L("ishtar-arch-n", 0, -395, 118, "#FFB866", 44, 270),
            L("terrace-nw", -525, -245, 86, "#FFA44E", 56, 330),
            L("terrace-ne", 525, -245, 86, "#FFA44E", 56, 330),
            L("aqueduct-w", -560, 110, 72, "#78D4FF", 44, 320),
            L("aqueduct-e", 560, 110, 72, "#FFAA58", 54, 330),
        ]
        fx = [_fx_lantern("hg-fl-w", -518, -60, 26, 0.42, 34021), _fx_lantern("hg-fl-e", 518, -60, 26, 0.42, 34022), _fx_fireflies("hg-ff-w", -575, 145, 42, 34023, [1.8, 1.5, 0.4]), _fx_fireflies("hg-ff-e", 575, 145, 42, 34024, [1.8, 1.5, 0.4])]
        return {
            "mapName": "HangingGardens", "layoutKey": "hanginggardens", "isLg": False,
            "props": props, "lights": lights, "fx": fx,
            "backdrop": _backdrop([0.36, 0.24, 0.34], [0.10, 0.07, 0.16], [1.0, 0.84, 0.68], 2.2, 32),
            "mapGrade": {"nightEV": -0.24, "nightSaturation": 0.90, "lift": 1.48, "nightTintLinear": [1.01, 0.99, 0.96], "maskSaturation": 1.72, "liftSaturation": 1.44, "maskInverseTintLinear": [0.98, 1.0, 1.02]},
            "notes": "Hanging Gardens of Babylon: lapis-and-gold Ishtar arches, stepped vine planters, date palms, brass diya lamps, and terraced aqueduct pools.",
        }

    if slug == "king-solomons-mine":
        props = [
            P("ksm-portal-n", H("SM_W34_MinePortal"), 0, -400, 90, 165, False),
            P("ksm-portal-w", H("SM_W34_MinePortal"), -615, -135, 0, 148, False),
            P("ksm-idol-nw", H("SM_W34_StoneIdol"), -370, -375, 78, 145, False),
            P("ksm-idol-ne", H("SM_W34_StoneIdol"), 370, -375, 102, 145, True),
            P("ksm-idol-e", H("SM_W34_StoneIdol"), 595, -180, 175, 140, True),
            P("ksm-quartz-nw", H("SM_W34_QuartzVein"), -575, -355, 25, 86, False),
            P("ksm-quartz-ne", H("SM_W34_QuartzVein"), 585, -355, -25, 86, True),
            P("ksm-quartz-w", H("SM_W34_QuartzVein"), -595, 130, 60, 82, False),
            P("ksm-quartz-e", H("SM_W34_QuartzVein"), 595, 110, 120, 84, True),
            P("ksm-door-e", W_CASTLE_DOOR, 580, 265, 160, 96, True),
            P("ksm-firepit-nw", W_FIRE_PIT, -220, -340, 0, 26, False),
            P("ksm-firepit-ne", W_FIRE_PIT, 220, -340, 45, 26, True),
            P("ksm-rock-w1", M_ROCK_FACE1, -700, -320, 15, 145, False),
            P("ksm-rock-e1", M_ROCK_FACE1, 700, -310, 165, 145, True),
            P("ksm-rock-w2", M_ROCK_FACE2, -695, 275, 32, 115, False),
            P("ksm-rock-e2", M_ROCK_FACE2, 695, 270, 148, 115, True),
            P("ksm-chest-w", M_CHEST, -535, 30, 15, 30, False),
            P("ksm-crate-e", W_MIL_CRATE, 535, -35, 170, 28, True),
            P("ksm-ladder-w", W_LADDER, -530, 235, 35, 58, False),
            P("ksm-vase-ne", W_VASE, 520, -280, 0, 32, True),
            P("ksm-diya-nw", W_DIYA, -520, -255, 0, 30, False),
            # South near-band <= 22 UU
            P("ksm-s-boulder-w", M_BOULDER, -295, 340, 15, 20, True),
            P("ksm-s-quartz-c", H("SM_W34_QuartzVein"), -45, 345, 10, 21, True),
            P("ksm-s-lantern-e", M_LANTERN_SMALL, 185, 336, -12, 20, True),
            P("ksm-s-boulder-e", M_BOULDER, 355, 346, 55, 20, True),
        ]
        lights = [
            L("torch-nw", -220, -340, 74, "#FFA042", 78, 350),
            L("torch-ne", 220, -340, 74, "#FFA042", 78, 350),
            L("crystal-w", -585, 125, 68, "#5ED8FF", 58, 340),
            L("crystal-e", 585, 105, 68, "#5ED8FF", 58, 340),
            L("portal-n", 0, -355, 105, "#FFBE68", 62, 360),
        ]
        fx = _fx_fire("ksm-fp-nw", -220, -340, 16, 0.52, 34031) + _fx_fire("ksm-fp-ne", 220, -340, 16, 0.52, 34035) + [_fx_fireflies("ksm-crys", -585, 125, 42, 34039, [0.4, 1.6, 2.2])]
        return {
            "mapName": "KingSolomonsMine", "layoutKey": "kingsolomonsmine", "isLg": False,
            "props": props, "lights": lights, "fx": fx,
            "backdrop": _backdrop([0.20, 0.16, 0.14], [0.05, 0.04, 0.06], None, 0.0, 33),
            "mapGrade": {"nightEV": -0.08, "nightSaturation": 0.90, "lift": 2.02, "nightTintLinear": [1.02, 0.99, 0.96], "maskSaturation": 1.42, "liftSaturation": 1.28, "maskInverseTintLinear": [0.99, 1.0, 1.01]},
            "notes": "King Solomon's Mine cavern diorama: timber-shored mine portals, basalt guardian idols, glowing quartz veins, subterranean firepits, and ancient treasure crates.",
        }

    if slug == "raptor-paddock":
        props = [
            P("rp-tower-n", H("SM_W34_WatchtowerGantry"), 0, -405, 90, 175, False),
            P("rp-fence-nw", H("SM_W34_ElectricFence"), -355, -395, 90, 138, False),
            P("rp-fence-ne", H("SM_W34_ElectricFence"), 355, -395, 90, 138, True),
            P("rp-fence-w1", H("SM_W34_ElectricFence"), -580, -175, 0, 135, False),
            P("rp-fence-w2", H("SM_W34_ElectricFence"), -580, 125, 0, 135, False),
            P("rp-fence-e1", H("SM_W34_ElectricFence"), 580, -175, 180, 135, True),
            P("rp-fence-e2", H("SM_W34_ElectricFence"), 580, 125, 180, 135, True),
            P("rp-bunker-ne", H("SM_W34_BunkerWall"), 595, -345, 135, 125, True),
            P("rp-palm-nw", W_PALM_CURVED, -695, -385, 28, 200, False),
            P("rp-palm-ne", W_PALM_CURVED, 695, -380, 152, 200, True),
            P("rp-palm-sw", W_PALM_CURVED, -695, 295, -40, 178, False),
            P("rp-palm-se", W_PALM_CURVED, 695, 295, -140, 178, True),
            P("rp-fan-w", W_PALM_FAN, -675, -30, 15, 125, False),
            P("rp-fan-e", W_PALM_FAN, 675, -30, 165, 125, True),
            P("rp-tree-nw", M_ISLAND_TREE, -510, -415, 50, 165, False),
            P("rp-gen-w", W_GEN, -525, 240, 22, 34, False),
            P("rp-power-e", W_POWERBOX, 535, 235, 165, 38, True),
            P("rp-barrier-n", W_BARRIER, -195, -345, 90, 32, False),
            P("rp-barrel-e", W_BARREL_BLUE, 520, -45, 12, 34, True),
            P("rp-crate-w", W_MIL_CRATE, -520, -50, -12, 26, False),
            P("rp-fern-w", M_FERN, -650, 150, 42, 36, False),
            P("rp-fern-e", M_FERN, 650, 150, 132, 36, True),
            P("rp-anth-nw", W_ANTHURIUM, -565, -315, 20, 26, False),
            # South near-band <= 22 UU
            P("rp-s-fern-w", M_FERN, -295, 340, 25, 20, True),
            P("rp-s-anth-c", W_ANTHURIUM, 15, 342, 12, 20, True),
            P("rp-s-fern-e", M_FERN, 305, 342, 145, 20, True),
        ]
        lights = [
            L("tower-spot-n", 0, -360, 145, "#FFE6A8", 76, 370),
            L("fence-warn-nw", -530, -255, 88, "#FF7A38", 58, 330),
            L("fence-warn-ne", 530, -255, 88, "#FF7A38", 58, 330),
            L("gen-lamp-w", -530, 210, 74, "#FFE0A0", 54, 330),
            L("jungle-moon-e", 545, 195, 84, "#94E2B8", 48, 340),
        ]
        fx = [_fx_fireflies("rp-ff-w", -615, 35, 42, 34041, [1.2, 2.0, 0.5]), _fx_fireflies("rp-ff-e", 615, 35, 42, 34042, [1.2, 2.0, 0.5])]
        return {
            "mapName": "RaptorPaddock", "layoutKey": "raptorpaddock", "isLg": False,
            "props": props, "lights": lights, "fx": fx,
            "backdrop": _backdrop([0.16, 0.28, 0.22], [0.04, 0.10, 0.08], [0.74, 0.90, 0.82], 1.7, 34),
            "mapGrade": {"nightEV": -0.18, "nightSaturation": 0.88, "lift": 1.65, "nightTintLinear": [0.96, 1.02, 0.98], "maskSaturation": 1.38, "liftSaturation": 1.24, "maskInverseTintLinear": [1.0, 0.98, 1.0]},
            "notes": "Jurassic Park Raptor Paddock: steel observation watchtower, high-voltage electric fences, tropical palms & ferns, emergency generators, and jungle mist.",
        }

    if slug == "t-rex-paddock":
        props = [
            P("tr-bunker-n", H("SM_W34_BunkerWall"), 0, -405, 90, 152, False),
            P("tr-tower-ne", H("SM_W34_WatchtowerGantry"), 395, -395, 115, 175, True),
            P("tr-fence-nw", H("SM_W34_ElectricFence"), -365, -395, 90, 145, False),
            P("tr-fence-w1", H("SM_W34_ElectricFence"), -585, -165, 0, 142, False),
            P("tr-fence-w2", H("SM_W34_ElectricFence"), -585, 135, 0, 142, False),
            P("tr-fence-e1", H("SM_W34_ElectricFence"), 585, -145, 180, 142, True),
            P("tr-fence-e2", H("SM_W34_ElectricFence"), 585, 145, 180, 142, True),
            P("tr-palm-nw", W_PALM_CURVED, -695, -390, 32, 205, False),
            P("tr-palm-ne", W_PALM_CURVED, 695, -375, 148, 205, True),
            P("tr-palm-sw", W_PALM_CURVED, -695, 300, -35, 182, False),
            P("tr-palm-se", W_PALM_CURVED, 695, 295, -145, 182, True),
            P("tr-tree-w", M_ISLAND_TREE, -685, -10, 45, 175, False),
            P("tr-tree-e", M_ISLAND_TREE, 685, -10, 135, 175, True),
            P("tr-rock-nw", M_ROCK_FACE2, -520, -405, 15, 98, False),
            P("tr-rock-se", M_ROCK_FACE2, 650, 345, 155, 86, True),
            P("tr-barrier-w", W_BARRIER, -525, 245, 15, 32, False),
            P("tr-barrier-e", W_BARRIER, 525, 245, 165, 32, True),
            P("tr-gen-nw", W_GEN, -210, -345, 80, 34, False),
            P("tr-radio-ne", W_RADIO, 205, -340, 105, 28, True),
            P("tr-barrel-w", W_BARREL_BLUE, -525, -45, 25, 36, False),
            P("tr-propane-e", W_PROPANE, 525, -40, 0, 30, True),
            P("tr-fern-w", M_FERN, -650, 185, 50, 34, False),
            P("tr-fern-e", M_FERN, 650, 185, 130, 34, True),
            # South near-band <= 22 UU
            P("tr-s-boulder-w", M_BOULDER, -290, 342, 22, 20, True),
            P("tr-s-fern-c", M_FERN, -20, 340, 10, 20, True),
            P("tr-s-boulder-e", M_BOULDER, 275, 345, 65, 21, True),
        ]
        lights = [
            L("storm-beacon-n", 0, -360, 118, "#FF5E3A", 70, 360),
            L("tower-flood-ne", 395, -345, 140, "#FFE4A6", 76, 370),
            L("fence-arc-w", -545, 0, 92, "#7EC8FF", 62, 340),
            L("fence-arc-e", 545, 0, 92, "#7EC8FF", 62, 340),
            L("flare-sw", -525, 265, 54, "#FF4A2E", 58, 320),
        ]
        fx = _fx_fire("tr-flare-sw", -525, 265, 10, 0.42, 34051) + [_fx_fireflies("tr-sparks-w", -560, -140, 68, 34055, [0.6, 1.5, 2.4])]
        return {
            "mapName": "TRexPaddock", "layoutKey": "trexpaddock", "isLg": False,
            "props": props, "lights": lights, "fx": fx,
            "backdrop": _backdrop([0.14, 0.22, 0.34], [0.04, 0.06, 0.12], [0.64, 0.80, 1.0], 1.8, 35),
            "mapGrade": {"nightEV": -0.08, "nightSaturation": 0.88, "lift": 1.98, "nightTintLinear": [0.95, 0.99, 1.06], "maskSaturation": 1.44, "liftSaturation": 1.28, "maskInverseTintLinear": [1.0, 1.0, 0.97]},
            "notes": "T. Rex Paddock storm diorama: reinforced concrete bunker, high-voltage paddock fences, rain-slick palms, emergency road flare, and storm-lit mist.",
        }

    if slug == "hells-kitchen":
        props = [
            P("hk-tenement-nw", H("SM_W34_NYFireEscape"), -325, -430, 90, 195, False),
            P("hk-tenement-ne", H("SM_W34_NYFireEscape"), 325, -430, 90, 195, True),
            P("hk-tenement-w", H("SM_W34_NYFireEscape"), -645, -95, 0, 185, False),
            P("hk-tenement-e", H("SM_W34_NYFireEscape"), 645, -95, 180, 185, True),
            P("hk-watertower-n", H("SM_W34_RooftopWaterTower"), 0, -435, 90, 185, False),
            P("hk-watertower-sw", H("SM_W34_RooftopWaterTower"), -660, 235, 15, 165, False),
            P("hk-dumpster-nw", H("SM_W34_AlleyDumpster"), -150, -370, 90, 56, False),
            P("hk-dumpster-e", H("SM_W34_AlleyDumpster"), 560, 165, 180, 56, True),
            P("hk-dumpster-w", H("SM_W34_AlleyDumpster"), -560, 175, 0, 56, False),
            P("hk-item-ne", H("SM_W34_MarvelItemToken"), 155, -365, 0, 32, True),
            P("hk-lamp-nw", M_STREET_LAMP, -515, -305, 25, 125, False),
            P("hk-lamp-ne", M_STREET_LAMP, 515, -305, 155, 125, True),
            P("hk-lamp-sw", M_STREET_LAMP, -515, 285, -25, 125, False),
            P("hk-lamp-se", M_STREET_LAMP, 515, 285, -155, 125, True),
            P("hk-trash-w", W_TRASH_CAN, -545, 55, 10, 38, False),
            P("hk-trash-e", W_TRASH_CAN, 545, 55, 170, 38, True),
            P("hk-barrier-e", W_BARRIER, 650, 290, 155, 36, True),
            P("hk-barrel-w", W_BARREL_BLUE, -550, -215, 0, 36, False),
            P("hk-power-e", W_POWERBOX, 545, -225, 180, 38, True),
            # South near-band <= 22 UU
            P("hk-s-crate-w", M_CRATE1, -270, 365, 12, 20, True),
            P("hk-s-item-c", H("SM_W34_MarvelItemToken"), 0, 362, 0, 20, True),
            P("hk-s-crate-e", M_CRATE1, 265, 365, -14, 20, True),
        ]
        lights = [
            L("alley-sodium-nw", -515, -305, 122, "#FF9E44", 76, 360),
            L("alley-sodium-ne", 515, -305, 122, "#FF9E44", 76, 360),
            L("neon-crimson-n", 0, -375, 105, "#FF3E52", 62, 350),
            L("alley-sodium-sw", -515, 285, 122, "#FF9840", 68, 340),
            L("alley-sodium-se", 515, 285, 122, "#FF9840", 68, 340),
        ]
        fx = [_fx_lantern("hk-fl-nw", -515, -305, 118, 0.45, 34061), _fx_lantern("hk-fl-ne", 515, -305, 118, 0.45, 34062)]
        return {
            "mapName": "HellsKitchen", "layoutKey": "hellskitchen", "isLg": False,
            "props": props, "lights": lights, "fx": fx,
            "backdrop": _backdrop([0.24, 0.14, 0.24], [0.06, 0.04, 0.12], [0.95, 0.72, 0.76], 1.7, 36),
            "mapGrade": {"nightEV": -0.10, "nightSaturation": 0.90, "lift": 1.90, "nightTintLinear": [1.0, 0.97, 1.03], "maskSaturation": 1.42, "liftSaturation": 1.26, "maskInverseTintLinear": [0.99, 1.0, 0.99]},
            "notes": "Hell's Kitchen NY alley diorama: brick tenements with zigzag iron fire escapes, cedar rooftop water towers, alley dumpsters, sodium streetlamps, and crimson neon haze.",
        }

    if slug == "helicarrier":
        props = [
            P("hc-turbine-nw", H("SM_W34_CarrierTurbine"), -645, -365, 0, 75, False),
            P("hc-turbine-ne", H("SM_W34_CarrierTurbine"), 645, -365, 0, 75, True),
            P("hc-turbine-sw", H("SM_W34_CarrierTurbine"), -645, 295, 0, 75, False),
            P("hc-turbine-se", H("SM_W34_CarrierTurbine"), 645, 295, 0, 75, True),
            P("hc-deflector-nw", H("SM_W34_JetBlastDeflector"), -245, -405, 90, 76, False),
            P("hc-deflector-ne", H("SM_W34_JetBlastDeflector"), 245, -405, 90, 76, True),
            P("hc-deflector-w", H("SM_W34_JetBlastDeflector"), -585, -35, 0, 72, False),
            P("hc-deflector-e", H("SM_W34_JetBlastDeflector"), 585, -35, 180, 72, True),
            P("hc-radar-n", H("SM_W34_RadarConsole"), 0, -415, 90, 128, False),
            P("hc-dish-n", W_DISH70, -460, -430, 45, 145, False),
            P("hc-dish-e", W_DISH70, 460, -430, 135, 145, True),
            P("hc-catwalk-w", H("SM_W34_SteelCatwalk"), -580, 135, 0, 56, False),
            P("hc-catwalk-e", H("SM_W34_SteelCatwalk"), 580, 135, 180, 56, True),
            P("hc-item-nw", H("SM_W34_MarvelItemToken"), -125, -370, 0, 32, False),
            P("hc-item-ne", H("SM_W34_MarvelItemToken"), 125, -370, 0, 32, True),
            P("hc-gen-w", W_GEN, -545, -210, 15, 34, False),
            P("hc-crate-e", W_MIL_CRATE, 545, -210, 165, 28, True),
            P("hc-barrier-w", W_BARRIER, -535, 255, 10, 30, False),
            P("hc-barrier-e", W_BARRIER, 535, 255, 170, 30, True),
            # South near-band <= 22 UU
            P("hc-s-item-w", H("SM_W34_MarvelItemToken"), -245, 360, 0, 20, True),
            P("hc-s-crate-c", W_MIL_CRATE, 0, 362, 90, 20, True),
            P("hc-s-item-e", H("SM_W34_MarvelItemToken"), 245, 360, 0, 20, True),
        ]
        lights = [
            L("turbine-glow-nw", -645, -365, 88, "#58C8FF", 78, 360),
            L("turbine-glow-ne", 645, -365, 88, "#58C8FF", 78, 360),
            L("deck-beacon-n", 0, -375, 118, "#FFB648", 68, 370),
            L("turbine-glow-sw", -645, 295, 88, "#58C8FF", 72, 340),
            L("turbine-glow-se", 645, 295, 88, "#58C8FF", 72, 340),
        ]
        fx = [_fx_fireflies("hc-spark-nw", -645, -365, 48, 34071, [0.4, 1.6, 2.4]), _fx_fireflies("hc-spark-ne", 645, -365, 48, 34072, [0.4, 1.6, 2.4])]
        return {
            "mapName": "Helicarrier", "layoutKey": "helicarrier", "isLg": False,
            "props": props, "lights": lights, "fx": fx,
            "backdrop": _backdrop([0.28, 0.38, 0.58], [0.08, 0.14, 0.28], [0.85, 0.92, 1.0], 2.3, 37),
            "mapGrade": {"nightEV": -0.08, "nightSaturation": 0.90, "lift": 1.92, "nightTintLinear": [0.95, 0.99, 1.06], "maskSaturation": 1.42, "liftSaturation": 1.26, "maskInverseTintLinear": [1.0, 1.0, 0.97]},
            "notes": "S.H.I.E.L.D. Helicarrier stratosphere flight deck: 4 corner ducted turbines, jet blast deflectors, tactical radar console, NASA dish arrays, and cloud-deck backdrop.",
        }

    if slug == "navy-pier":
        props = [
            P("np-ferris-n", H("SM_W34_FerrisWheelRim"), 0, -430, 90, 195, False),
            P("np-container-nw", H("SM_W34_CargoContainer"), -435, -405, 82, 92, False),
            P("np-container-ne", H("SM_W34_CargoContainer"), 435, -405, 98, 92, True),
            P("np-container-w", H("SM_W34_CargoContainer"), -595, -90, 0, 92, False),
            P("np-container-e", H("SM_W34_CargoContainer"), 595, 90, 180, 92, True),
            P("np-bollard-w1", H("SM_W34_PierBollardRail"), -530, 125, 0, 42, False),
            P("np-bollard-w2", H("SM_W34_PierBollardRail"), -530, 285, 0, 42, False),
            P("np-bollard-e1", H("SM_W34_PierBollardRail"), 530, -145, 180, 42, True),
            P("np-bollard-e2", H("SM_W34_PierBollardRail"), 530, 285, 180, 42, True),
            P("np-lamp-nw", M_STREET_LAMP, -520, -310, 20, 128, False),
            P("np-lamp-ne", M_STREET_LAMP, 520, -310, 160, 128, True),
            P("np-lamp-sw", M_STREET_LAMP, -520, 205, 0, 122, False),
            P("np-lamp-se", M_STREET_LAMP, 520, 205, 180, 122, True),
            P("np-lifebuoy-w", W_LIFEBUOY, -535, 30, 0, 32, False),
            P("np-lifebuoy-e", W_LIFEBUOY, 535, -40, 180, 32, True),
            P("np-item-nw", H("SM_W34_MarvelItemToken"), -210, -370, 0, 32, False),
            P("np-item-ne", H("SM_W34_MarvelItemToken"), 210, -370, 0, 32, True),
            P("np-trash-w", W_TRASH_CAN, -560, -230, 15, 36, False),
            P("np-crate-e", M_CRATE2, 560, -240, 165, 28, True),
            # South near-band <= 22 UU
            P("np-s-bollard-w", H("SM_W34_PierBollardRail"), -245, 355, 90, 21, True),
            P("np-s-lantern-c", M_LANTERN_SMALL, 0, 352, 0, 20, True),
            P("np-s-bollard-e", H("SM_W34_PierBollardRail"), 245, 355, 90, 21, True),
        ]
        lights = [
            L("ferris-warm-n", 0, -385, 130, "#FFB858", 80, 380),
            L("pier-lamp-nw", -520, -310, 120, "#FFA64C", 68, 350),
            L("pier-lamp-ne", 520, -310, 120, "#FFA64C", 68, 350),
            L("pier-lamp-sw", -520, 205, 115, "#FF9E44", 62, 340),
            L("lake-rim-se", 545, 225, 95, "#72B8FF", 52, 340),
        ]
        fx = [_fx_lantern("np-fl-nw", -520, -310, 118, 0.44, 34081), _fx_lantern("np-fl-ne", 520, -310, 118, 0.44, 34082)]
        return {
            "mapName": "NavyPier", "layoutKey": "navypier", "isLg": False,
            "props": props, "lights": lights, "fx": fx,
            "backdrop": _backdrop([0.20, 0.28, 0.48], [0.05, 0.08, 0.18], [0.85, 0.86, 1.0], 2.1, 38),
            "mapGrade": {"nightEV": -0.18, "nightSaturation": 0.88, "lift": 1.66, "nightTintLinear": [0.97, 0.99, 1.05], "maskSaturation": 1.38, "liftSaturation": 1.24, "maskInverseTintLinear": [0.99, 1.0, 0.98]},
            "notes": "Chicago Navy Pier dusk diorama: illuminated Ferris wheel rim, corrugated cargo containers, cast-iron pier bollards & chain rails, and Lake Michigan animated water.",
        }

    if slug == "sanctum-sanctorum":
        props = [
            P("ss-window-n", H("SM_W34_VishantiWindow"), 0, -425, 90, 175, False),
            P("ss-bookcase-nw", H("SM_W34_ArcaneBookcase"), -265, -405, 90, 152, False),
            P("ss-bookcase-ne", H("SM_W34_ArcaneBookcase"), 265, -405, 90, 152, True),
            P("ss-bookcase-w", H("SM_W34_ArcaneBookcase"), -585, -135, 0, 148, False),
            P("ss-bookcase-e", H("SM_W34_ArcaneBookcase"), 585, -135, 180, 148, True),
            P("ss-cloak-w", H("SM_W34_CloakReliquary"), -575, 115, 15, 128, False),
            P("ss-cloak-e", H("SM_W34_CloakReliquary"), 575, 115, 165, 128, True),
            P("ss-window-w", H("SM_W34_VishantiWindow"), -650, -345, 35, 140, False),
            P("ss-window-e", H("SM_W34_VishantiWindow"), 650, -345, 145, 140, True),
            P("ss-candles-nw", M_CANDLES, -515, -240, 0, 38, False),
            P("ss-candles-ne", M_CANDLES, 515, -240, 180, 38, True),
            P("ss-candles-sw", M_CANDLES, -520, 245, 25, 38, False),
            P("ss-candles-se", M_CANDLES, 520, 245, 155, 38, True),
            P("ss-vase-nw", W_VASE, -430, -385, 0, 38, False),
            P("ss-vase-ne", W_VASE, 430, -385, 0, 38, True),
            P("ss-diya-w", W_DIYA, -530, 0, 0, 32, False),
            P("ss-diya-e", W_DIYA, 530, 0, 180, 32, True),
            P("ss-item-n", H("SM_W34_MarvelItemToken"), -135, -365, 0, 30, False),
            P("ss-bench-w", M_BENCH, -645, 260, 0, 44, False),
            P("ss-bench-e", M_BENCH, 645, 260, 180, 44, True),
            # South near-band <= 22 UU
            P("ss-s-diya-w", W_DIYA, -230, 358, 0, 20, True),
            P("ss-s-item-c", H("SM_W34_MarvelItemToken"), 0, 360, 0, 20, True),
            P("ss-s-diya-e", W_DIYA, 230, 358, 0, 20, True),
        ]
        lights = [
            L("vishanti-gold-n", 0, -385, 128, "#FFBE5A", 80, 380),
            L("relic-amber-w", -565, 115, 92, "#FFA048", 66, 350),
            L("relic-amber-e", 565, 115, 92, "#FFA048", 66, 350),
            L("astral-violet-nw", -565, -275, 95, "#A874FF", 58, 350),
            L("astral-violet-ne", 565, -275, 95, "#A874FF", 58, 350),
        ]
        fx = [_fx_fireflies("ss-astral-n", 0, -385, 78, 34091, [1.8, 1.3, 0.3]), _fx_fireflies("ss-astral-w", -565, 115, 62, 34092, [1.3, 0.7, 2.2]), _fx_fireflies("ss-astral-e", 565, 115, 62, 34093, [1.3, 0.7, 2.2])]
        return {
            "mapName": "SanctumSanctorum", "layoutKey": "sanctumsanctorum", "isLg": False,
            "props": props, "lights": lights, "fx": fx,
            "backdrop": _backdrop([0.24, 0.16, 0.42], [0.06, 0.04, 0.16], [0.86, 0.78, 1.0], 2.0, 39),
            "mapGrade": {"nightEV": -0.06, "nightSaturation": 0.92, "lift": 2.02, "nightTintLinear": [0.99, 0.97, 1.05], "maskSaturation": 1.44, "liftSaturation": 1.28, "maskInverseTintLinear": [0.99, 1.01, 0.97]},
            "notes": "Sanctum Sanctorum occult study: Seal of the Vishanti rose window, mahogany arcane bookcases, Cloak of Levitation reliquaries, brass candelabra, and astral violet mist.",
        }

    if slug == "the-raft":
        props = [
            P("rf-cell-n", H("SM_W34_PrisonCellHex"), 0, -420, 90, 155, False),
            P("rf-cell-nw", H("SM_W34_PrisonCellHex"), -320, -415, 90, 148, False),
            P("rf-cell-ne", H("SM_W34_PrisonCellHex"), 320, -415, 90, 148, True),
            P("rf-cell-w", H("SM_W34_PrisonCellHex"), -595, -140, 0, 145, False),
            P("rf-cell-e", H("SM_W34_PrisonCellHex"), 595, -140, 180, 145, True),
            P("rf-catwalk-w", H("SM_W34_SteelCatwalk"), -580, 125, 0, 58, False),
            P("rf-catwalk-e", H("SM_W34_SteelCatwalk"), 580, 125, 180, 58, True),
            P("rf-radar-nw", H("SM_W34_RadarConsole"), -560, -345, 35, 118, False),
            P("rf-radar-ne", H("SM_W34_RadarConsole"), 560, -345, 145, 118, True),
            P("rf-item-nw", H("SM_W34_MarvelItemToken"), -165, -365, 0, 32, False),
            P("rf-item-ne", H("SM_W34_MarvelItemToken"), 165, -365, 0, 32, True),
            P("rf-gen-w", W_GEN, -545, 260, 15, 34, False),
            P("rf-power-e", W_POWERBOX, 545, 255, 165, 38, True),
            P("rf-barrier-w", W_BARRIER, -535, 20, 0, 30, False),
            P("rf-barrier-e", W_BARRIER, 535, 20, 180, 30, True),
            P("rf-lifebuoy-w", W_LIFEBUOY, -650, 265, 0, 34, False),
            P("rf-lifebuoy-e", W_LIFEBUOY, 650, 265, 180, 34, True),
            P("rf-barrel-w", W_BARREL_BLUE, -655, -275, 0, 36, False),
            P("rf-radio-e", W_RADIO, 655, -275, 180, 28, True),
            # South near-band <= 22 UU
            P("rf-s-barrier-w", W_BARRIER, -245, 360, 90, 21, True),
            P("rf-s-item-c", H("SM_W34_MarvelItemToken"), 0, 360, 0, 20, True),
            P("rf-s-barrier-e", W_BARRIER, 245, 360, 90, 21, True),
        ]
        lights = [
            L("cell-cyan-n", 0, -375, 115, "#56D4FF", 74, 370),
            L("alarm-amber-nw", -545, -245, 95, "#FF8A38", 64, 340),
            L("alarm-amber-ne", 545, -245, 95, "#FF8A38", 64, 340),
            L("deck-cold-w", -555, 145, 86, "#78B8FF", 58, 340),
            L("deck-cold-e", 555, 145, 86, "#78B8FF", 58, 340),
        ]
        fx = [_fx_fireflies("rf-arc-n", 0, -390, 75, 34101, [0.4, 1.7, 2.4])]
        return {
            "mapName": "TheRaft", "layoutKey": "theraft", "isLg": False,
            "props": props, "lights": lights, "fx": fx,
            "backdrop": _backdrop([0.14, 0.22, 0.36], [0.04, 0.07, 0.14], [0.68, 0.82, 1.0], 1.9, 40),
            "mapGrade": {"nightEV": -0.18, "nightSaturation": 0.86, "lift": 1.66, "nightTintLinear": [0.95, 0.99, 1.06], "maskSaturation": 1.38, "liftSaturation": 1.24, "maskInverseTintLinear": [1.0, 1.0, 0.97]},
            "notes": "The Raft supermax sea-prison: hexagonal containment cells, industrial steel catwalks, tactical radar arrays, lifebuoys, and stormy North Atlantic sea ring.",
        }

    if slug == "kaer-morhen":
        props = [
            P("km-keep-n", H("SM_W34_WitcherKeepWall"), 0, -425, 90, 178, False),
            P("km-keep-nw", H("SM_W34_WitcherKeepWall"), -365, -415, 82, 158, False),
            P("km-keep-ne", H("SM_W34_WitcherKeepWall"), 365, -415, 98, 158, True),
            P("km-keep-w", H("SM_W34_WitcherKeepWall"), -615, -165, 0, 152, False),
            P("km-keep-e", H("SM_W34_WitcherKeepWall"), 615, -165, 180, 152, True),
            P("km-pendulum-w", H("SM_W34_WitcherPendulum"), -585, 105, 15, 128, False),
            P("km-pendulum-e", H("SM_W34_WitcherPendulum"), 585, 105, 165, 128, True),
            P("km-door-n", W_CASTLE_DOOR, -185, -390, 90, 108, False),
            P("km-firepit-ne", W_FIRE_PIT, 195, -395, 20, 26, True),
            P("km-pine-nw", M_PINE, -695, -395, 30, 198, False),
            P("km-pine-ne", M_PINE, 695, -390, 150, 198, True),
            P("km-pine-sw", M_PINE, -695, 295, 210, 168, False),
            P("km-pine-se", M_PINE, 695, 295, 70, 168, True),
            P("km-rock-w", M_ROCK_FACE1, -700, 35, 15, 118, False),
            P("km-rock-e", M_ROCK_FACE1, 700, 35, 165, 118, True),
            P("km-ladder-w", W_LADDER, -525, 240, 25, 62, False),
            P("km-table-e", W_WOOD_TABLE, 540, 245, 165, 40, True),
            P("km-barrel-w", M_BARREL_WOOD, -525, -40, 0, 34, False),
            P("km-lantern-nw", M_LANTERN_WOOD, -518, -285, 20, 48, False),
            P("km-lantern-ne", M_LANTERN_WOOD, 518, -285, -20, 48, True),
            # South near-band <= 22 UU
            P("km-s-boulder-w", M_BOULDER, -265, 360, 18, 20, True),
            P("km-s-lantern-c", M_LANTERN_SMALL, 0, 354, 0, 20, True),
            P("km-s-boulder-e", M_BOULDER, 265, 360, 62, 20, True),
        ]
        lights = [
            L("brazier-ne", 195, -365, 68, "#FF9A40", 78, 360),
            L("keep-gate-n", -185, -370, 96, "#FFB25C", 66, 360),
            L("torch-nw", -518, -285, 76, "#FFA048", 64, 340),
            L("pendulum-w", -565, 105, 86, "#FF9A42", 60, 340),
            L("pendulum-e", 565, 105, 86, "#86B4FF", 48, 340),
        ]
        fx = _fx_fire("km-fp-ne", 195, -365, 16, 0.55, 34111) + [_fx_lantern("km-fl-nw", -518, -285, 42, 0.38, 34115), _fx_lantern("km-fl-ne", 518, -285, 42, 0.38, 34116)]
        return {
            "mapName": "KaerMorhen", "layoutKey": "kaermorhen", "isLg": False,
            "props": props, "lights": lights, "fx": fx,
            "backdrop": _backdrop([0.20, 0.24, 0.38], [0.05, 0.06, 0.14], [0.76, 0.82, 1.0], 2.0, 41),
            "mapGrade": {"nightEV": -0.16, "nightSaturation": 0.90, "lift": 1.66, "nightTintLinear": [0.97, 0.99, 1.04], "maskSaturation": 1.76, "liftSaturation": 1.44, "maskInverseTintLinear": [0.98, 1.0, 0.98]},
            "notes": "Kaer Morhen Witcher fortress: crumbling mountain keep arches, training pendulums, alpine pines, warm hearth firepit, and cold mountain twilight mist.",
        }

    if slug == "fayrlund-forest":
        props = [
            P("ff-totem-n", H("SM_W34_LeshenTotem"), 0, -405, 90, 152, False),
            P("ff-totem-w", H("SM_W34_LeshenTotem"), -585, -135, 18, 140, False),
            P("ff-totem-e", H("SM_W34_LeshenTotem"), 585, 120, 162, 138, True),
            P("ff-stone-nw", H("SM_W34_StandingStone"), -335, -405, 75, 135, False),
            P("ff-stone-ne", H("SM_W34_StandingStone"), 335, -405, 105, 135, True),
            P("ff-stone-sw", H("SM_W34_StandingStone"), -580, 165, 25, 125, False),
            P("ff-stone-se", H("SM_W34_StandingStone"), 580, -155, 155, 125, True),
            P("ff-pine-nw", M_PINE, -695, -395, 25, 210, False),
            P("ff-pine-ne", M_PINE, 695, -390, 145, 210, True),
            P("ff-pine-sw", M_PINE, -695, 295, 200, 185, False),
            P("ff-pine-se", M_PINE, 695, 295, 65, 185, True),
            P("ff-tree-w", M_ISLAND_TREE, -680, 10, 40, 175, False),
            P("ff-tree-e", M_ISLAND_TREE, 680, -10, 135, 175, True),
            P("ff-log-nw", M_DEAD_LOG, -175, -370, 82, 42, False),
            P("ff-log-ne", M_DEAD_LOG, 185, -375, 98, 42, True),
            P("ff-fern-w1", M_FERN, -585, -260, 25, 30, False),
            P("ff-fern-w2", M_FERN, -585, 265, 115, 30, False),
            P("ff-fern-e1", M_FERN, 585, -260, 155, 30, True),
            P("ff-fern-e2", M_FERN, 585, 265, 45, 30, True),
            P("ff-table-w", W_WOOD_TABLE, -540, -10, 8, 38, False),
            P("ff-rock-e", M_ROCK_FACE2, 655, 345, 145, 76, True),
            # South near-band <= 22 UU
            P("ff-s-fern-w", M_FERN, -275, 385, 22, 18, True),
            P("ff-s-boulder-c", M_BOULDER, 10, 368, 40, 20, True),
            P("ff-s-fern-e", M_FERN, 275, 385, 142, 18, True),
        ]
        lights = [
            L("totem-amber-n", 0, -375, 98, "#FFA84C", 72, 370),
            L("rune-glow-nw", -335, -365, 86, "#6CE4B4", 54, 340),
            L("rune-glow-ne", 335, -365, 86, "#6CE4B4", 54, 340),
            L("glade-warm-w", -565, -95, 84, "#FFA046", 62, 340),
            L("glade-warm-e", 565, 110, 84, "#FFA046", 62, 340),
        ]
        fx = [_fx_fireflies("ff-ff-n", 0, -385, 58, 34121, [1.5, 2.1, 0.4]), _fx_fireflies("ff-ff-w", -560, 25, 44, 34122, [0.5, 1.9, 1.4]), _fx_fireflies("ff-ff-e", 560, 25, 44, 34123, [1.6, 2.0, 0.35])]
        return {
            "mapName": "FayrlundForest", "layoutKey": "fayrlundforest", "isLg": False,
            "props": props, "lights": lights, "fx": fx,
            "backdrop": _backdrop([0.16, 0.26, 0.24], [0.04, 0.08, 0.09], [0.76, 0.90, 0.84], 1.9, 42),
            "mapGrade": {"nightEV": -0.16, "nightSaturation": 0.92, "lift": 1.68, "nightTintLinear": [0.97, 1.01, 0.98], "maskSaturation": 1.74, "liftSaturation": 1.44, "maskInverseTintLinear": [0.99, 0.99, 1.0]},
            "notes": "Fayrlund Ancient Forest: Leshen antler totems, mossy runic standing stones, dense woodland pines & fallen logs, glowing forest fireflies, and emerald dusk mist.",
        }

    if slug == "streets-of-novigrad":
        props = [
            P("nv-house-n", H("SM_W34_NovigradHouse"), 0, -430, 90, 195, False),
            P("nv-house-nw", H("SM_W34_NovigradHouse"), -380, -425, 86, 185, False),
            P("nv-house-ne", H("SM_W34_NovigradHouse"), 380, -425, 94, 185, True),
            P("nv-house-w", H("SM_W34_NovigradHouse"), -640, -105, 0, 185, False),
            P("nv-house-e", H("SM_W34_NovigradHouse"), 640, -105, 180, 185, True),
            P("nv-house-sw", H("SM_W34_NovigradHouse"), -645, 225, 12, 168, False),
            P("nv-house-se", H("SM_W34_NovigradHouse"), 645, 225, 168, 168, True),
            P("nv-brazier-nw", H("SM_W34_EternalFireBrazier"), -200, -370, 0, 92, False),
            P("nv-brazier-ne", H("SM_W34_EternalFireBrazier"), 200, -370, 0, 92, True),
            P("nv-brazier-w", H("SM_W34_EternalFireBrazier"), -530, 65, 0, 88, False),
            P("nv-brazier-e", H("SM_W34_EternalFireBrazier"), 530, 65, 0, 88, True),
            P("nv-barrel-w", M_BARREL_WOOD, -545, -245, 15, 34, False),
            P("nv-barrel-e", M_BARREL_WOOD, 545, -245, -15, 34, True),
            P("nv-crate-w", M_CRATE1, -540, 210, 12, 26, False),
            P("nv-crate-e", M_CRATE2, 540, 210, 165, 28, True),
            P("nv-ladder-w", W_LADDER, -565, -20, 15, 58, False),
            P("nv-bench-e", M_BENCH, 550, -30, 180, 40, True),
            # South near-band <= 22 UU
            P("nv-s-barrel-w", M_BUCKET, -255, 358, 18, 20, True),
            P("nv-s-lantern-c", M_LANTERN_SMALL, 0, 355, 0, 20, True),
            P("nv-s-crate-e", M_CRATE1, 255, 358, -12, 20, True),
        ]
        lights = [
            L("eternal-fire-nw", -200, -375, 102, "#FF8C32", 66, 340),
            L("eternal-fire-ne", 200, -375, 102, "#FF8C32", 66, 340),
            L("eternal-fire-w", -535, 65, 98, "#FF9038", 60, 330),
            L("eternal-fire-e", 535, 65, 98, "#FF9038", 60, 330),
            L("pontar-harbor-s", 0, 380, 65, "#72A8F0", 42, 350),
        ]
        fx = (
            _fx_fire("nv-ef-nw", -200, -370, 86, 0.45, 34131)
            + _fx_fire("nv-ef-ne", 200, -370, 86, 0.45, 34134)
            + _fx_fire("nv-ef-w", -530, 65, 82, 0.42, 34137)
            + _fx_fire("nv-ef-e", 530, 65, 82, 0.42, 34140)
        )
        return {
            "mapName": "StreetsOfNovigrad", "layoutKey": "streetsofnovigrad", "isLg": False,
            "props": props, "lights": lights, "fx": fx,
            "backdrop": _backdrop([0.28, 0.18, 0.20], [0.08, 0.05, 0.10], [0.95, 0.78, 0.68], 1.9, 43),
            "mapGrade": {"nightEV": -0.26, "nightSaturation": 0.88, "lift": 1.42, "nightTintLinear": [1.01, 0.98, 0.96], "maskSaturation": 1.42, "liftSaturation": 1.24, "maskInverseTintLinear": [0.99, 1.0, 1.0]},
            "notes": "Streets of Novigrad medieval free city: steep half-timbered Gothic townhouses, 4 flaming Eternal Fire braziers, market barrels/crates, and Pontar harbor water.",
        }

    if slug == "naglfar":
        props = [
            P("ng-prow-w", H("SM_W34_NaglfarProw"), -630, -215, 25, 185, False),
            P("ng-prow-e", H("SM_W34_NaglfarProw"), 630, -215, 155, 185, True),
            P("ng-gunwale-n1", H("SM_W34_BoneGunwale"), -265, -395, 90, 74, False),
            P("ng-gunwale-n2", H("SM_W34_BoneGunwale"), 0, -395, 90, 74, False),
            P("ng-gunwale-n3", H("SM_W34_BoneGunwale"), 265, -395, 90, 74, True),
            P("ng-gunwale-w1", H("SM_W34_BoneGunwale"), -555, 35, 0, 72, False),
            P("ng-gunwale-w2", H("SM_W34_BoneGunwale"), -555, 245, 0, 72, False),
            P("ng-gunwale-e1", H("SM_W34_BoneGunwale"), 555, 35, 180, 72, True),
            P("ng-gunwale-e2", H("SM_W34_BoneGunwale"), 555, 245, 180, 72, True),
            P("ng-rock-nw", M_ROCK_FACE1, -690, -395, 20, 125, False),
            P("ng-rock-ne", M_ROCK_FACE1, 690, -395, 160, 125, True),
            P("ng-rock-sw", M_ROCK_FACE2, -685, 330, 35, 92, False),
            P("ng-rock-se", M_ROCK_FACE2, 685, 330, 145, 92, True),
            P("ng-lantern-nw", M_LANTERN_WOOD, -520, -320, 15, 52, False),
            P("ng-lantern-ne", M_LANTERN_WOOD, 520, -320, -15, 52, True),
            P("ng-crate-w", W_MIL_CRATE, -530, -90, 5, 28, False),
            P("ng-table-e", W_WOOD_TABLE, 535, -90, 175, 38, True),
            P("ng-ladder-w", W_LADDER, -525, 150, 22, 56, False),
            P("ng-barrel-e", M_BARREL_WOOD, 530, 155, -20, 34, True),
            # South near-band <= 22 UU
            P("ng-s-boulder-w", M_BOULDER, -255, 358, 20, 20, True),
            P("ng-s-lantern-c", M_LANTERN_SMALL, 0, 354, 0, 20, True),
            P("ng-s-boulder-e", M_BOULDER, 255, 358, 60, 20, True),
        ]
        lights = [
            L("frost-prow-w", -610, -210, 125, "#5CC8FF", 78, 370),
            L("frost-prow-e", 610, -210, 125, "#5CC8FF", 78, 370),
            L("deck-brazier-n", 0, -365, 92, "#74DCFF", 68, 360),
            L("wildhunt-w", -545, 145, 82, "#FF9048", 56, 330),
            L("wildhunt-e", 545, 145, 82, "#FF9048", 56, 330),
        ]
        fx = [_fx_fireflies("ng-frost-w", -610, -210, 88, 34141, [0.4, 1.5, 2.6]), _fx_fireflies("ng-frost-e", 610, -210, 88, 34142, [0.4, 1.5, 2.6]), _fx_lantern("ng-fl-nw", -520, -320, 44, 0.42, 34143)]
        return {
            "mapName": "Naglfar", "layoutKey": "naglfar", "isLg": False,
            "props": props, "lights": lights, "fx": fx,
            "backdrop": _backdrop([0.14, 0.28, 0.50], [0.04, 0.09, 0.22], [0.68, 0.88, 1.0], 2.3, 44),
            "mapGrade": {"nightEV": -0.18, "nightSaturation": 0.88, "lift": 1.66, "nightTintLinear": [0.93, 0.99, 1.08], "maskSaturation": 1.40, "liftSaturation": 1.24, "maskInverseTintLinear": [1.02, 1.0, 0.95]},
            "notes": "Naglfar Wild Hunt frost dreadnought: carved dragon-bone prows, skeletal gunwale rails, icy rock spires, glacial cyan lanterns, and frozen Nordic sea.",
        }

    if slug == "sunnydale-high":
        props = [
            P("sh-arch-n", H("SM_W34_SpanishArch"), 0, -425, 90, 172, False),
            P("sh-arch-nw", H("SM_W34_SpanishArch"), -355, -420, 90, 160, False),
            P("sh-arch-ne", H("SM_W34_SpanishArch"), 355, -420, 90, 160, True),
            P("sh-arch-w", H("SM_W34_SpanishArch"), -625, -145, 0, 155, False),
            P("sh-arch-e", H("SM_W34_SpanishArch"), 625, -145, 180, 155, True),
            P("sh-fountain-w", H("SM_W34_HellmouthFountain"), -605, 155, 0, 95, False),
            P("sh-fountain-e", H("SM_W34_HellmouthFountain"), 605, 155, 180, 95, True),
            P("sh-lockers-nw", H("SM_W34_SchoolLockers"), -190, -370, 90, 82, False),
            P("sh-lockers-ne", H("SM_W34_SchoolLockers"), 190, -370, 90, 82, True),
            P("sh-lockers-w", H("SM_W34_SchoolLockers"), -545, -295, 0, 82, False),
            P("sh-lockers-e", H("SM_W34_SchoolLockers"), 545, -295, 180, 82, True),
            P("sh-palm-nw", W_PALM_CURVED, -695, -390, 28, 195, False),
            P("sh-palm-ne", W_PALM_CURVED, 695, -390, 152, 195, True),
            P("sh-lamp-w", M_STREET_LAMP, -520, 35, 0, 125, False),
            P("sh-lamp-e", M_STREET_LAMP, 520, 35, 180, 125, True),
            P("sh-bench-w", M_BENCH, -545, 290, 0, 42, False),
            P("sh-bench-e", M_BENCH, 545, 290, 180, 42, True),
            # South near-band <= 22 UU
            P("sh-s-fern-w", M_FERN, -250, 382, 20, 18, True),
            P("sh-s-lantern-c", M_LANTERN_SMALL, 0, 358, 0, 20, True),
            P("sh-s-fern-e", M_FERN, 250, 382, 140, 18, True),
        ]
        lights = [
            L("quad-warm-n", 0, -385, 118, "#FFB666", 58, 340),
            L("hellmouth-w", -605, 155, 86, "#B464FF", 62, 340),
            L("hellmouth-e", 605, 155, 86, "#B464FF", 62, 340),
            L("courtyard-lamp-w", -520, 35, 118, "#FFA854", 60, 330),
            L("courtyard-lamp-e", 520, 35, 118, "#FFA854", 60, 330),
        ]
        fx = [_fx_fireflies("sh-hell-w", -605, 155, 54, 34151, [1.5, 0.6, 2.2]), _fx_fireflies("sh-hell-e", 605, 155, 54, 34152, [1.5, 0.6, 2.2])]
        return {
            "mapName": "SunnydaleHigh", "layoutKey": "sunnydalehigh", "isLg": False,
            "props": props, "lights": lights, "fx": fx,
            "backdrop": _backdrop([0.30, 0.20, 0.38], [0.08, 0.05, 0.16], [0.95, 0.80, 0.90], 2.0, 45),
            "mapGrade": {"nightEV": -0.28, "nightSaturation": 0.88, "lift": 1.32, "nightTintLinear": [1.0, 0.98, 1.02], "maskSaturation": 1.42, "liftSaturation": 1.24, "maskInverseTintLinear": [0.99, 1.0, 0.99]},
            "notes": "Sunnydale High twilight quad: California Spanish terracotta arcades, octagonal Hellmouth courtyard fountains, 1990s school lockers, palms, and Hellmouth violet haze.",
        }

    if slug == "the-bronze":
        props = [
            P("br-truss-n", H("SM_W34_BronzeStageTruss"), 0, -420, 90, 175, False),
            P("br-truss-nw", H("SM_W34_BronzeStageTruss"), -365, -415, 82, 155, False),
            P("br-truss-ne", H("SM_W34_BronzeStageTruss"), 365, -415, 98, 155, True),
            P("br-bar-w", H("SM_W34_ClubBarCounter"), -585, -105, 0, 82, False),
            P("br-bar-e", H("SM_W34_ClubBarCounter"), 585, -105, 180, 82, True),
            P("br-bar-sw", H("SM_W34_ClubBarCounter"), -585, 185, 0, 78, False),
            P("br-bar-se", H("SM_W34_ClubBarCounter"), 585, 185, 180, 78, True),
            P("br-catwalk-w", H("SM_W34_SteelCatwalk"), -660, -295, 15, 58, False),
            P("br-catwalk-e", H("SM_W34_SteelCatwalk"), 660, -295, 165, 58, True),
            P("br-lamp-nw", M_STREET_LAMP, -520, -310, 20, 125, False),
            P("br-lamp-ne", M_STREET_LAMP, 520, -310, 160, 125, True),
            P("br-trash-w", W_TRASH_CAN, -545, 55, 0, 36, False),
            P("br-trash-e", W_TRASH_CAN, 545, 55, 180, 36, True),
            P("br-barrel-w", W_BARREL_BLUE, -650, 295, 15, 36, False),
            P("br-crate-e", M_CRATE2, 650, 295, 165, 28, True),
            P("br-candles-nw", M_CANDLES, -175, -365, 0, 34, False),
            P("br-candles-ne", M_CANDLES, 175, -365, 0, 34, True),
            # South near-band <= 22 UU
            P("br-s-crate-w", M_CRATE1, -245, 360, 12, 20, True),
            P("br-s-lantern-c", M_LANTERN_SMALL, 0, 355, 0, 20, True),
            P("br-s-crate-e", M_CRATE1, 245, 360, -12, 20, True),
        ]
        lights = [
            L("stage-magenta-n", 0, -375, 130, "#FF4EA8", 78, 370),
            L("stage-amber-nw", -345, -375, 118, "#FFA246", 70, 350),
            L("stage-cyan-ne", 345, -375, 118, "#4EC8FF", 70, 350),
            L("bar-warm-w", -555, 35, 92, "#FF9A48", 66, 340),
            L("bar-warm-e", 555, 35, 92, "#FF9A48", 66, 340),
        ]
        fx = [_fx_fireflies("br-stage-fx", 0, -385, 82, 34161, [2.2, 0.5, 1.8])]
        return {
            "mapName": "TheBronze", "layoutKey": "thebronze", "isLg": False,
            "props": props, "lights": lights, "fx": fx,
            "backdrop": _backdrop([0.30, 0.12, 0.34], [0.08, 0.03, 0.14], [0.95, 0.65, 0.90], 1.8, 46),
            "mapGrade": {"nightEV": -0.18, "nightSaturation": 0.90, "lift": 1.66, "nightTintLinear": [1.0, 0.96, 1.05], "maskSaturation": 1.38, "liftSaturation": 1.24, "maskInverseTintLinear": [0.99, 1.01, 0.98]},
            "notes": "The Bronze 1990s Sunnydale nightclub: steel stage lighting trusses & speakers, dark wood club bar counters, magenta/amber/cyan stage spots, and midnight club haze.",
        }

    if slug == "santas-workshop":
        props = [
            P("sw-sleigh-n", H("SM_W34_GiftSleigh"), 0, -405, 90, 96, False),
            P("sw-sleigh-e", W_SLEIGH_CC0, 605, 115, 165, 76, True),
            P("sw-conveyor-w", H("SM_W34_ToyConveyor"), -585, -105, 0, 74, False),
            P("sw-conveyor-e", H("SM_W34_ToyConveyor"), 585, -125, 180, 74, True),
            P("sw-conveyor-nw", H("SM_W34_ToyConveyor"), -310, -405, 90, 72, False),
            P("sw-conveyor-ne", H("SM_W34_ToyConveyor"), 310, -405, 90, 72, True),
            P("sw-pillar-nw", H("SM_W34_WorkshopPillar"), -525, -310, 0, 152, False),
            P("sw-pillar-ne", H("SM_W34_WorkshopPillar"), 525, -310, 180, 152, True),
            P("sw-pillar-sw", H("SM_W34_WorkshopPillar"), -525, 255, 0, 142, False),
            P("sw-pillar-se", H("SM_W34_WorkshopPillar"), 525, 255, 180, 142, True),
            P("sw-gifts-nw", W_GIFTS, -165, -365, 22, 34, False),
            P("sw-gifts-ne", W_GIFTS, 165, -365, -18, 34, True),
            P("sw-gifts-w", W_GIFTS, -555, 110, 45, 34, False),
            P("sw-gifts-e", W_GIFTS, 545, 25, -35, 34, True),
            P("sw-pine-nw", M_PINE, -695, -395, 25, 205, False),
            P("sw-pine-ne", M_PINE, 695, -390, 145, 205, True),
            P("sw-pine-sw", M_PINE, -695, 295, 215, 175, False),
            P("sw-pine-se", M_PINE, 695, 295, 70, 175, True),
            P("sw-lantern-w", M_LANTERN_WOOD, -545, 15, 10, 48, False),
            P("sw-lantern-e", M_LANTERN_WOOD, 545, -25, -10, 48, True),
            # South near-band <= 22 UU
            P("sw-s-gifts-w", W_GIFTS, -245, 358, 15, 20, True),
            P("sw-s-lantern-c", M_LANTERN_SMALL, 0, 355, 0, 20, True),
            P("sw-s-gifts-e", W_GIFTS, 245, 358, -22, 20, True),
        ]
        lights = [
            L("hearth-gold-n", 0, -370, 108, "#FFB652", 80, 370),
            L("candy-lamp-nw", -525, -305, 118, "#FF9A46", 70, 350),
            L("candy-lamp-ne", 525, -305, 118, "#FF9A46", 70, 350),
            L("aurora-w", -585, 110, 92, "#62E8B8", 54, 340),
            L("sleigh-warm-e", 585, 115, 92, "#FFA84E", 66, 340),
        ]
        fx = [_fx_lantern("sw-fl-w", -545, 15, 42, 0.42, 34171), _fx_lantern("sw-fl-e", 545, -25, 42, 0.42, 34172), _fx_fireflies("sw-snow-glint", 0, -375, 76, 34173, [1.4, 1.9, 2.4])]
        return {
            "mapName": "SantasWorkshop", "layoutKey": "santasworkshop", "isLg": False,
            "props": props, "lights": lights, "fx": fx,
            "backdrop": _backdrop([0.16, 0.34, 0.42], [0.04, 0.10, 0.20], [0.80, 0.94, 1.0], 2.2, 47),
            "mapGrade": {"nightEV": -0.18, "nightSaturation": 0.90, "lift": 1.66, "nightTintLinear": [0.98, 0.99, 1.03], "maskSaturation": 1.38, "liftSaturation": 1.24, "maskInverseTintLinear": [0.99, 1.0, 0.99]},
            "notes": "Santa's Workshop North Pole diorama: crimson gilded sleighs, wooden toy conveyor belts, candy-striped workshop pillars, wrapped gifts, snow pines, and aurora glow.",
        }

    if slug == "mcminnville-or":
        # LARGE CO-OP 1637x1131 (T2-LG: tray halfX=880, halfY=570, offsetY=-50 -> X[-880..880], Y[-620..520]; frame +-569.67 x +-401.0)
        props = [
            P("mc-ufo-n", H("SM_W34_FlyingSaucer"), 0, -515, 90, 128, False, z=48.0),
            P("mc-barn-nw", H("SM_W34_OregonBarn"), -455, -515, 84, 195, False),
            P("mc-barn-e", H("SM_W34_OregonBarn"), 725, -165, 175, 195, True),
            P("mc-cottage-ne", W_COTTAGE, 445, -560, 96, 148, True),
            P("mc-grain-w", W_GRAIN_BIN, -735, -245, 0, 185, False),
            P("mc-archbarn-w", H("SM_W34_OregonBarn"), -735, 130, 12, 185, False),
            P("mc-fence-n1", H("SM_W34_FarmFencePost"), -225, -455, 90, 52, False),
            P("mc-fence-n2", H("SM_W34_FarmFencePost"), 225, -455, 90, 52, True),
            P("mc-fence-w", H("SM_W34_FarmFencePost"), -635, -35, 0, 52, False),
            P("mc-fence-e", H("SM_W34_FarmFencePost"), 635, 95, 180, 52, True),
            P("mc-pine-nw", M_PINE, -795, -505, 25, 220, False),
            P("mc-pine-ne", M_PINE, 795, -505, 145, 220, True),
            P("mc-pine-sw", M_PINE, -795, 385, 205, 195, False),
            P("mc-pine-se", M_PINE, 795, 385, 65, 195, True),
            P("mc-tree-e", M_ISLAND_TREE, 765, 235, 130, 165, True),
            P("mc-propane-w", W_PROPANE, -650, 290, 0, 34, False),
            P("mc-ladder-e", W_LADDER, 645, -25, 160, 62, True),
            P("mc-crate-w", M_CRATE2, -640, -145, 15, 28, False),
            P("mc-barrel-e", M_BARREL_WOOD, 645, 235, -25, 34, True),
            # South near-band (Y > 401, |X| < 569.67 -> STRICTLY <= 22 UU!)
            P("mc-s-fence-w", H("SM_W34_FarmFencePost"), -325, 455, 90, 21, True),
            P("mc-s-boulder-c", M_BOULDER, 0, 458, 35, 20, True),
            P("mc-s-fence-e", H("SM_W34_FarmFencePost"), 325, 455, 90, 21, True),
        ]
        lights = [
            L("ufo-beam-n", 0, -505, 120, "#52FF9C", 92, 420),
            L("barn-lantern-nw", -455, -455, 110, "#FFA448", 74, 380),
            L("farmhouse-ne", 445, -455, 110, "#FFB058", 74, 380),
            L("silo-spot-w", -685, -135, 105, "#FF9E44", 66, 360),
            L("barn-warm-e", 685, -135, 105, "#FF9E44", 66, 360),
        ]
        fx = [_fx_fireflies("mc-ufo-glow", 0, -515, 62, 34181, [0.4, 2.5, 1.1]), _fx_fireflies("mc-crop-ff-w", -660, 165, 42, 34182, [0.5, 2.1, 1.0])]
        return {
            "mapName": "McMinnvilleOR", "layoutKey": "mcminnvilleor", "isLg": True,
            "props": props, "lights": lights, "fx": fx,
            "backdrop": _backdrop([0.16, 0.34, 0.28], [0.04, 0.10, 0.12], [0.68, 1.0, 0.82], 2.2, 48, moon_depth=6800),
            "mapGrade": {"nightEV": -0.18, "nightSaturation": 0.88, "lift": 1.66, "nightTintLinear": [0.96, 1.01, 0.99], "maskSaturation": 1.38, "liftSaturation": 1.24, "maskInverseTintLinear": [1.0, 0.99, 0.99]},
            "notes": "McMinnville, OR (1950s Large Co-op T2-LG): hovering brushed-aluminum UFO saucer, red Oregon barns & grain silo, split-cedar farm fences, pine windbreaks, and alien-green mist.",
        }

    # point-pleasant (LARGE CO-OP 1637x1131 T2-LG)
    props = [
        P("pp-bridge-n", H("SM_W34_TrussBridge"), 0, -505, 90, 148, False),
        P("pp-bridge-w", W_TRUSS_CC0, -725, -70, 0, 118, False),
        P("pp-bridge-e", H("SM_W34_TrussBridge"), 725, -145, 180, 138, True),
        P("pp-mothman-nw", H("SM_W34_MothmanStatue"), -425, -495, 78, 165, False),
        P("pp-mothman-ne", H("SM_W34_MothmanStatue"), 425, -495, 102, 165, True),
        P("pp-tnt-w", H("SM_W34_TNTBunker"), -715, 175, 15, 142, False),
        P("pp-tnt-e", H("SM_W34_TNTBunker"), 715, 175, 165, 142, True),
        P("pp-quonset-nw", W_QUONSET, -745, -490, 20, 92, False),
        P("pp-lamp-nw", M_STREET_LAMP, -615, -345, 20, 135, False),
        P("pp-lamp-ne", M_STREET_LAMP, 615, -345, 160, 135, True),
        P("pp-lamp-sw", M_STREET_LAMP, -615, 315, -20, 130, False),
        P("pp-lamp-se", M_STREET_LAMP, 615, 315, -160, 130, True),
        P("pp-pine-nw", M_PINE, -805, -525, 30, 220, False),
        P("pp-pine-ne", M_PINE, 805, -525, 150, 220, True),
        P("pp-pine-sw", M_PINE, -805, 395, 210, 195, False),
        P("pp-pine-se", M_PINE, 805, 395, 65, 195, True),
        P("pp-barrier-w", W_BARRIER, -630, 25, 5, 34, False),
        P("pp-barrier-e", W_BARRIER, 630, 25, 175, 34, True),
        P("pp-gen-nw", W_GEN, -220, -455, 85, 36, False),
        P("pp-radio-ne", W_RADIO, 220, -455, 95, 30, True),
        # South near-band (Y > 401, |X| < 569.67 -> STRICTLY <= 22 UU!)
        P("pp-s-barrier-w", W_BARRIER, -315, 455, 90, 21, True),
        P("pp-s-lantern-c", M_LANTERN_SMALL, 0, 452, 0, 20, True),
        P("pp-s-barrier-e", W_BARRIER, 315, 455, 90, 21, True),
    ]
    lights = [
        L("mothman-red-nw", -425, -465, 118, "#FF3E3E", 78, 400),
        L("mothman-red-ne", 425, -465, 118, "#FF3E3E", 78, 400),
        L("silver-bridge-n", 0, -455, 128, "#FFB65C", 76, 400),
        L("tnt-lamp-w", -645, 165, 108, "#FF9E44", 68, 360),
        L("river-rim-e", 645, 165, 108, "#72B0FF", 58, 360),
    ]
    fx = [_fx_fireflies("pp-moth-nw", -425, -495, 95, 34191, [2.4, 0.35, 0.35]), _fx_fireflies("pp-moth-ne", 425, -495, 95, 34192, [2.4, 0.35, 0.35])]
    return {
        "mapName": "PointPleasant", "layoutKey": "pointpleasant", "isLg": True,
        "props": props, "lights": lights, "fx": fx,
        "backdrop": _backdrop([0.24, 0.16, 0.30], [0.06, 0.05, 0.14], [0.92, 0.70, 0.78], 2.1, 49, moon_depth=6800),
        "mapGrade": {"nightEV": -0.18, "nightSaturation": 0.88, "lift": 1.66, "nightTintLinear": [0.98, 0.98, 1.04], "maskSaturation": 1.38, "liftSaturation": 1.24, "maskInverseTintLinear": [0.99, 1.0, 0.99]},
        "notes": "Point Pleasant, WV (1966 Large Co-op T2-LG): riveted Silver Bridge truss spans, winged Mothman statues with crimson glow, WWII TNT igloo bunkers, Ohio River water.",
    }


WAVE34_SLUGS = [
    "heorot",
    "hanging-gardens",
    "king-solomons-mine",
    "raptor-paddock",
    "t-rex-paddock",
    "hells-kitchen",
    "helicarrier",
    "navy-pier",
    "sanctum-sanctorum",
    "the-raft",
    "kaer-morhen",
    "fayrlund-forest",
    "streets-of-novigrad",
    "naglfar",
    "sunnydale-high",
    "the-bronze",
    "santas-workshop",
    "mcminnville-or",
    "point-pleasant",
]


def _pkg_exists(pkg: str) -> bool:
    if not pkg.startswith("/Game/"):
        return True
    p = CONTENT_DIR / (pkg[len("/Game/") :] + ".uasset")
    return p.is_file()


def apply_and_validate(apply_changes: bool) -> int:
    import art_board_fixtures as ABF
    import backdrop as BD
    import layout_check as LC

    bounds = _load_bounds_map()
    profiles = json.loads(PROFILES_PATH.read_text(encoding="utf-8"))
    boards_by_slug = {Path(b["fixture"]).name.replace(".topology.json", ""): b for b in profiles["boards"]}
    ground_rep = json.loads(WAVE34_UE5_REPORT.read_text(encoding="utf-8")).get("grounds") or {} if WAVE34_UE5_REPORT.is_file() else {}

    errors: list[str] = []
    summary = []
    for slug in WAVE34_SLUGS:
        scene = build_wave34_scene(slug, bounds)
        board = boards_by_slug[slug]
        lp = profiles["lightProfiles"][board["light"]]
        layout_path = LAYOUTS_DIR / f"{scene['layoutKey']}.layout.json"
        lay = json.loads(layout_path.read_text(encoding="utf-8"))

        # Update layout: props, lights, fx, ground, notes
        is_lg = scene["isLg"]
        splat_rect = [-920.0, -660.0, 920.0, 560.0] if is_lg else [-820.0, -560.0, 820.0, 470.0]
        ginfo = ground_rep.get(slug) or {}
        lay["props"] = scene["props"]
        lay["lights"] = scene["lights"]
        lay["fx"] = scene["fx"]
        lay["ground"] = {
            "mode": "runtime",
            "material": f"/Game/EnvKit/Ground/MI_EnvGround_{scene['mapName']}",
            "z": -1.0,
            "frameOverlapUU": 2.0,
            "insetUU": 0.0,
            "splatRect": splat_rect,
            "splat": f"unreal/Unmatched/Saved/EnvKit/GroundSources/Wave34/T_EnvGround_{scene['mapName']}_Splat.png",
            "splatSha256": ginfo.get("splatSha256", "00"),
            "notes": f"Custom themed 4-layer M_EnvGround for {scene['mapName']}",
        }
        lay["notes"] = scene["notes"]

        # Update board profile: backdrop + Stage E T2-LG wiring + calibrated mapGrade
        board["backdrop"] = scene["backdrop"]
        if is_lg:
            board["frameAsset"] = "/Game/EnvKit/MapKitLibrary/Wave34/Frame/SM_MapFrame002_LG"
            board["trayAsset"] = "/Game/EnvKit/MapKitLibrary/Wave34/Frame/SM_EnvTray_T2_LG"
            board["trayPreset"] = "T2-LG"
        lp["mapGrade"] = scene["mapGrade"]
        # Ensure 1 profile point + <= 5 layout points <= 6 combined
        if len(lp.get("points") or []) > 1:
            lp["points"] = lp["points"][:1]

        # Validate tray bounds, assets, backdrop, lights
        tray_errs = LC.check_tray_bounds(lay)
        for e in tray_errs:
            errors.append(f"{slug} tray: {e}")
        bd_errs = BD.validate_block(board["backdrop"], BD.map_half(board), board["id"])
        for e in bd_errs:
            errors.append(f"{slug} backdrop: {e}")
        for pr in lay["props"]:
            if not _pkg_exists(pr["mesh"]):
                errors.append(f"{slug} missing mesh .uasset: {pr['mesh']}")
        if not _pkg_exists(lay["ground"]["material"]):
            errors.append(f"{slug} missing ground MI: {lay['ground']['material']}")
        for fx_item in lay["fx"]:
            if not _pkg_exists(fx_item["system"]):
                errors.append(f"{slug} missing fx .uasset: {fx_item['system']}")
        combined_pts = len(lp.get("points") or []) + len(lay["lights"])
        if combined_pts > 6:
            errors.append(f"{slug} combined points {combined_pts} > 6")

        if apply_changes:
            layout_path.write_text(json.dumps(lay, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        summary.append(f"{slug}: props={len(lay['props'])} lights={len(lay['lights'])}+{len(lp.get('points') or [])} fx={len(lay['fx'])} lg={is_lg}")

    prof_errs = ABF.check_profiles(profiles)
    for e in prof_errs:
        errors.append(f"profiles: {e}")

    if apply_changes and not errors:
        PROFILES_PATH.write_text(json.dumps(profiles, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")

    print("\n".join(summary))
    if errors:
        print("ERRORS:", file=sys.stderr)
        for e in errors:
            print("  -", e, file=sys.stderr)
        return 1
    print(f"WAVE34-UPGRADE {'APPLIED' if apply_changes else 'VALIDATED'}: 19/19 boards PASS (0 errors)")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--validate-only", action="store_true")
    a = ap.parse_args(argv)
    return apply_and_validate(apply_changes=a.apply and not a.validate_only)


if __name__ == "__main__":
    raise SystemExit(main())
