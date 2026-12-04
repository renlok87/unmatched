#!/usr/bin/env python3
"""Wave 1 UE5 Visual Polish to Marmoreal Parity (Soho, Baskerville Manor, Sherwood Forest, Sarpedon).

Applies calibrated night/dusk lighting, Marmoreal-grade heroLight & mapGrade values, and
verified CC0 Starter MapKitLibrary 3D props (`/Game/EnvKit/MapKitLibrary/StarterCC0/Models/...`)
across the 4 Wave 1 UE5 boards without breaking any C++ or Python contract.

Modes:
  python -B tools/art/map_surface/apply_wave1_marmoreal_polish.py --apply
      Idempotently update S08ArtBoardProfiles.json + Wave 1 EnvLayouts, validate all 4 boards
      (occlusion across all camera poses, key-light shadow projection, near-band <= 25 UU,
      frame clearance, .uasset existence, light budgets, C++ HeroLight/MapProfiles/ConceptPaste
      invariants), and write docs/art-pipeline/map-kits/wave1-ue5-polish-report.json.

  python -B tools/art/map_surface/apply_wave1_marmoreal_polish.py --validate-only
      Run the full validator without modifying config files and refresh the report.

  UnrealEditor-Cmd.exe Unmatched.uproject -AllowCommandletRendering -run=pythonscript
      -script=".../tools/art/map_surface/apply_wave1_marmoreal_polish.py"
      (or env WAVE1_UE5_SYNC_MIS=1):
      Sync MI_BaskervilleManor_MapBoard and MI_SherwoodForest_MapBoard MaterialInstanceConstant
      parameters to match S08ArtBoardProfiles.json mapGrade within 1e-5 and save packages.
"""
from __future__ import annotations

import argparse
import copy
import fnmatch
import json
import math
import os
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
PROFILES_PATH = ROOT / "unreal/Unmatched/Config/ArtBoards/S08ArtBoardProfiles.json"
LAYOUTS_DIR = ROOT / "unreal/Unmatched/Config/ArtBoards/EnvLayouts"
TOPO_DIR = ROOT / "backend/prisma/fixtures/boards"
CONTENT_DIR = ROOT / "unreal/Unmatched/Content"
STARTER_REPORT_PATH = ROOT / "docs/art-pipeline/map-kits/starter-cc0-ue5-import-report.json"
REPORT_PATH = ROOT / "docs/art-pipeline/map-kits/wave1-ue5-polish-report.json"

STARTER_PREFIX = "/Game/EnvKit/MapKitLibrary/StarterCC0/Models"


def _mk(slug: str, asset: str) -> str:
    return f"{STARTER_PREFIX}/{slug}/{asset}"


# ---------------------------------------------------------------------------
# Wave 1 Starter CC0 prop additions (idempotent by `mk-*` id prefix)
# Every coordinate is tuned against real UE5 StarterCC0 boundsSizeUU (minZ=0),
# frame half extents (469.667 x 312.667 UU), near-band height <= 25 UU,
# K1 + wheel-zoom camera clearance >= 4 px, and key-light (-55, 30, 0) shadow
# projection toward (+X, +Y).
# ---------------------------------------------------------------------------

SOHO_BASE_LAMP_QUAY_LOC = [-510, 360, -3]
SOHO_BASE_LIGHT_UPDATES = {
    "lamp-west-gate": {"intensityCd": 62, "radius": 460},
    "lamp-market-north": {"intensityCd": 52, "radius": 450},
    "lamp-east-gate": {"intensityCd": 54, "radius": 460},
    "lamp-warehouse-ne": {"intensityCd": 40, "radius": 410},
    "quay-cold-lamp": {"intensityCd": 42, "radius": 440},
}

SOHO_CONCEPT_PROPS_ADD: list[dict[str, Any]] = [
    {
        "id": "mk-soho-townhouses-w",
        "mesh": _mk("row-of-three-townhouses-c954dc27", "SM_MK_RowOfThreeTownhousesC954dc27"),
        "loc": [-688, 128, -3],
        "yawDeg": 0,
        "scale": 0.135,
        "castShadow": False,
    },
    {
        "id": "mk-soho-brick-block-e",
        "mesh": _mk(
            "detailed-facade-building-classic-brick-6-storeys-83165656",
            "SM_MK_DetailedFacadeBuildingClassicBrick6Storeys83165656",
        ),
        "loc": [690, 96, -3],
        "yawDeg": 180,
        "scale": 0.080,
        "castShadow": True,
    },
    {
        "id": "mk-soho-townhouses-ne",
        "mesh": _mk("row-of-three-townhouses-c954dc27", "SM_MK_RowOfThreeTownhousesC954dc27"),
        "loc": [688, -260, -3],
        "yawDeg": 180,
        "scale": 0.130,
        "castShadow": True,
    },
    {
        "id": "mk-soho-lamp-sw",
        "mesh": _mk("street_lamp_01", "SM_MK_StreetLamp01"),
        "loc": [-504, 248, -3],
        "yawDeg": 0,
        "scale": 0.28,
        "castShadow": False,
    },
    {
        "id": "mk-soho-lamp-se",
        "mesh": _mk("street_lamp_01", "SM_MK_StreetLamp01"),
        "loc": [508, 252, -3],
        "yawDeg": 180,
        "scale": 0.28,
        "castShadow": True,
    },
    {
        "id": "mk-soho-bench-w",
        "mesh": _mk("painted_wooden_bench", "SM_MK_PaintedWoodenBench"),
        "loc": [-540, 252, -3],
        "yawDeg": 0,
        "scale": 0.45,
        "castShadow": False,
    },
    {
        "id": "mk-soho-bench-e",
        "mesh": _mk("painted_wooden_bench", "SM_MK_PaintedWoodenBench"),
        "loc": [544, 118, -3],
        "yawDeg": 180,
        "scale": 0.45,
        "castShadow": True,
    },
    {
        "id": "mk-soho-quay-lantern-sw",
        "mesh": _mk("Lantern_01", "SM_MK_Lantern01"),
        "loc": [-162, 352, -3],
        "yawDeg": 18,
        "scale": 0.74,
        "castShadow": True,
    },
    {
        "id": "mk-soho-quay-barrel-w",
        "mesh": _mk("wine_barrel_01", "SM_MK_WineBarrel01"),
        "loc": [-264, 356, -3],
        "yawDeg": 22,
        "scale": 0.25,
        "castShadow": True,
    },
    {
        "id": "mk-soho-quay-crate-e",
        "mesh": _mk("wooden_crate_01", "SM_MK_WoodenCrate01"),
        "loc": [188, 356, -3],
        "yawDeg": 8,
        "scale": 0.56,
        "castShadow": True,
    },
    {
        "id": "mk-soho-quay-barrel-se",
        "mesh": _mk("wine_barrel_01", "SM_MK_WineBarrel01"),
        "loc": [382, 358, -3],
        "yawDeg": -34,
        "scale": 0.25,
        "castShadow": True,
    },
    {
        "id": "mk-soho-crate-east-yard",
        "mesh": _mk("wooden_crate_01", "SM_MK_WoodenCrate01"),
        "loc": [572, -138, 0],
        "yawDeg": 15,
        "scale": 0.62,
        "castShadow": True,
    },
]

BASKERVILLE_SCENE_PROPS_ADD: list[dict[str, Any]] = [
    {
        "id": "mk-bask-moor-pine-nw",
        "mesh": _mk("pine_tree_01", "SM_MK_PineTree01"),
        "loc": [-748, -460, -20],
        "yawDeg": 35,
        "scale": 0.085,
        "castShadow": False,
    },
    {
        "id": "mk-bask-moor-pine-w",
        "mesh": _mk("pine_tree_01", "SM_MK_PineTree01"),
        "loc": [-790, -108, -20],
        "yawDeg": 112,
        "scale": 0.082,
        "castShadow": False,
    },
    {
        "id": "mk-bask-moor-pine-sw",
        "mesh": _mk("pine_tree_01", "SM_MK_PineTree01"),
        "loc": [-770, 386, -20],
        "yawDeg": 215,
        "scale": 0.078,
        "castShadow": False,
    },
    {
        "id": "mk-bask-moor-pine-se",
        "mesh": _mk("pine_tree_01", "SM_MK_PineTree01"),
        "loc": [728, 352, -18],
        "yawDeg": 148,
        "scale": 0.080,
        "castShadow": True,
    },
    {
        "id": "mk-bask-moor-rocks-nw",
        "mesh": _mk("rock_moss_set_01", "SM_MK_RockMossSet01"),
        "loc": [-660, -458, -18],
        "yawDeg": 42,
        "scale": 0.16,
        "castShadow": False,
    },
    {
        "id": "mk-bask-moor-boulder-sw",
        "mesh": _mk("boulder_01", "SM_MK_Boulder01"),
        "loc": [-542, 412, -18],
        "yawDeg": 28,
        "scale": 0.34,
        "castShadow": False,
    },
    {
        "id": "mk-bask-terrace-boulder-se",
        "mesh": _mk("boulder_01", "SM_MK_Boulder01"),
        "loc": [632, 342, -18],
        "yawDeg": 135,
        "scale": 0.36,
        "castShadow": True,
    },
    {
        "id": "mk-bask-lamp-gate-w",
        "mesh": _mk("street_lamp_01", "SM_MK_StreetLamp01"),
        "loc": [-488, 338, -18],
        "yawDeg": 40,
        "scale": 0.31,
        "castShadow": False,
    },
    {
        "id": "mk-bask-bench-courtyard",
        "mesh": _mk("painted_wooden_bench", "SM_MK_PaintedWoodenBench"),
        "loc": [-560, 252, -18],
        "yawDeg": 15,
        "scale": 0.48,
        "castShadow": False,
    },
    {
        "id": "mk-bask-bench-terrace-e",
        "mesh": _mk("painted_wooden_bench", "SM_MK_PaintedWoodenBench"),
        "loc": [606, 250, -18],
        "yawDeg": 170,
        "scale": 0.48,
        "castShadow": True,
    },
    {
        "id": "mk-bask-candle-dining",
        "mesh": _mk("brass_candleholders", "SM_MK_BrassCandleholders"),
        "loc": [299, -392, 44],
        "yawDeg": 90,
        "scale": 0.28,
        "castShadow": False,
    },
    {
        "id": "mk-bask-candle-parlor",
        "mesh": _mk("brass_candleholders", "SM_MK_BrassCandleholders"),
        "loc": [616, -128, 28],
        "yawDeg": 175,
        "scale": 0.26,
        "castShadow": False,
    },
    {
        "id": "mk-bask-arch-door-e",
        "mesh": _mk("arch-arched-entry-door-1c4aca9b", "SM_MK_ArchArchedEntryDoor1c4aca9b"),
        "loc": [742, 42, 1],
        "yawDeg": 180,
        "scale": 0.54,
        "castShadow": True,
    },
    {
        "id": "mk-bask-moss-south-w",
        "mesh": _mk("moss_01", "SM_MK_Moss01"),
        "loc": [-346, 368, -16],
        "yawDeg": 14,
        "scale": 2.8,
        "castShadow": True,
    },
    {
        "id": "mk-bask-moss-south-e",
        "mesh": _mk("moss_01", "SM_MK_Moss01"),
        "loc": [290, 370, -16],
        "yawDeg": -22,
        "scale": 2.8,
        "castShadow": True,
    },
]

SHERWOOD_SCENE_PROPS_ADD: list[dict[str, Any]] = [
    {
        "id": "mk-sher-pine-nw",
        "mesh": _mk("pine_tree_01", "SM_MK_PineTree01"),
        "loc": [-560, -568, -20],
        "yawDeg": 45,
        "scale": 0.095,
        "castShadow": False,
    },
    {
        "id": "mk-sher-pine-ne",
        "mesh": _mk("pine_tree_01", "SM_MK_PineTree01"),
        "loc": [688, -460, -18],
        "yawDeg": 132,
        "scale": 0.092,
        "castShadow": True,
    },
    {
        "id": "mk-sher-pine-w",
        "mesh": _mk("pine_tree_01", "SM_MK_PineTree01"),
        "loc": [-790, -280, -10],
        "yawDeg": 85,
        "scale": 0.088,
        "castShadow": False,
    },
    {
        "id": "mk-sher-island-tree-n",
        "mesh": _mk("island_tree_01", "SM_MK_IslandTree01"),
        "loc": [-92, -578, -20],
        "yawDeg": 28,
        "scale": 0.34,
        "castShadow": False,
    },
    {
        "id": "mk-sher-island-tree-e",
        "mesh": _mk("island_tree_01", "SM_MK_IslandTree01"),
        "loc": [728, -245, -14],
        "yawDeg": 214,
        "scale": 0.33,
        "castShadow": True,
    },
    {
        "id": "mk-sher-camp-barrels",
        "mesh": _mk("wooden_barrels_01", "SM_MK_WoodenBarrels01"),
        "loc": [332, -412, -18],
        "yawDeg": 62,
        "scale": 0.22,
        "castShadow": True,
    },
    {
        "id": "mk-sher-camp-chest",
        "mesh": _mk("treasure_chest", "SM_MK_TreasureChest"),
        "loc": [556, -244, -22],
        "yawDeg": 24,
        "scale": 0.44,
        "castShadow": True,
    },
    {
        "id": "mk-sher-camp-bucket",
        "mesh": _mk("wooden_bucket_01", "SM_MK_WoodenBucket01"),
        "loc": [94, -408, -18],
        "yawDeg": 15,
        "scale": 0.44,
        "castShadow": True,
    },
    {
        "id": "mk-sher-cart-lantern",
        "mesh": _mk("wooden_lantern_01", "SM_MK_WoodenLantern01"),
        "loc": [562, -172, 22],
        "yawDeg": 18,
        "scale": 0.48,
        "castShadow": False,
    },
    {
        "id": "mk-sher-deadwood-nw",
        "mesh": _mk("dead_tree_trunk", "SM_MK_DeadTreeTrunk"),
        "loc": [-466, -456, -16],
        "yawDeg": 22,
        "scale": 0.44,
        "castShadow": False,
    },
    {
        "id": "mk-sher-deadwood-se",
        "mesh": _mk("dead_tree_trunk_02", "SM_MK_DeadTreeTrunk02"),
        "loc": [618, 358, -18],
        "yawDeg": 124,
        "scale": 0.24,
        "castShadow": True,
    },
    {
        "id": "mk-sher-rock-face-w",
        "mesh": _mk("rock_face_01", "SM_MK_RockFace01"),
        "loc": [-746, 22, -12],
        "yawDeg": 14,
        "scale": 0.24,
        "castShadow": False,
    },
    {
        "id": "mk-sher-rock-face-ne",
        "mesh": _mk("rock_face_02", "SM_MK_RockFace02"),
        "loc": [664, -338, -16],
        "yawDeg": 220,
        "scale": 0.30,
        "castShadow": True,
    },
    {
        "id": "mk-sher-fern-south",
        "mesh": _mk("fern_02", "SM_MK_Fern02"),
        "loc": [-148, 376, -15],
        "yawDeg": 35,
        "scale": 0.44,
        "castShadow": True,
    },
    {
        "id": "mk-sher-shrub-south-e",
        "mesh": _mk("shrub_01", "SM_MK_Shrub01"),
        "loc": [168, 378, -15],
        "yawDeg": 90,
        "scale": 0.46,
        "castShadow": True,
    },
]

SARPEDON_SCENE_PROPS_ADD: list[dict[str, Any]] = [
    {
        "id": "mk-sarp-island-tree-nw",
        "mesh": _mk("island_tree_01", "SM_MK_IslandTree01"),
        "loc": [-720.0, -490.0, 2.0],
        "yawDeg": 42.0,
        "scale": 0.30,
        "castShadow": False,
    },
    {
        "id": "mk-sarp-pine-w",
        "mesh": _mk("pine_tree_01", "SM_MK_PineTree01"),
        "loc": [-888.0, -162.0, 4.0],
        "yawDeg": 78.0,
        "scale": 0.082,
        "castShadow": False,
    },
    {
        "id": "mk-sarp-cliff-rock-w",
        "mesh": _mk("rock_face_01", "SM_MK_RockFace01"),
        "loc": [-826.0, 202.0, -165.0],
        "yawDeg": 118.0,
        "scale": 0.30,
        "castShadow": False,
    },
    {
        "id": "mk-sarp-cliff-rock-se",
        "mesh": _mk("rock_face_02", "SM_MK_RockFace02"),
        "loc": [712.0, 342.0, -145.0],
        "yawDeg": 210.0,
        "scale": 0.34,
        "castShadow": True,
    },
    {
        "id": "mk-sarp-shore-stone-sw",
        "mesh": _mk("stone_01", "SM_MK_Stone01"),
        "loc": [-470.0, 392.0, -32.0],
        "yawDeg": 55.0,
        "scale": 2.6,
        "castShadow": False,
    },
    {
        "id": "mk-sarp-shore-stone-se",
        "mesh": _mk("stone_01", "SM_MK_Stone01"),
        "loc": [388.0, 396.0, -34.0],
        "yawDeg": 140.0,
        "scale": 2.6,
        "castShadow": True,
    },
    {
        "id": "mk-sarp-camp-barrels",
        "mesh": _mk("wooden_barrels_01", "SM_MK_WoodenBarrels01"),
        "loc": [-346.0, -468.0, -4.0],
        "yawDeg": 18.0,
        "scale": 0.24,
        "castShadow": True,
    },
    {
        "id": "mk-sarp-loot-chest",
        "mesh": _mk("treasure_chest", "SM_MK_TreasureChest"),
        "loc": [588.0, 174.0, -4.0],
        "yawDeg": 138.0,
        "scale": 0.45,
        "castShadow": True,
    },
    {
        "id": "mk-sarp-deck-chest",
        "mesh": _mk("treasure_chest", "SM_MK_TreasureChest"),
        "loc": [-432.0, -460.0, -5.0],
        "yawDeg": 72.0,
        "scale": 0.42,
        "castShadow": True,
    },
    {
        "id": "mk-sarp-dock-lantern",
        "mesh": _mk("wooden_lantern_01", "SM_MK_WoodenLantern01"),
        "loc": [556.0, 232.0, -4.0],
        "yawDeg": 150.0,
        "scale": 0.50,
        "castShadow": False,
    },
]

# ---------------------------------------------------------------------------
# Target S08ArtBoardProfiles.json updates for Wave 1 (4 boards only)
# ---------------------------------------------------------------------------


def _write_json(path: Path, data: Any, indent: int = 1) -> None:
    text = json.dumps(data, indent=indent, ensure_ascii=False) + "\n"
    path.write_text(text, encoding="utf-8", newline="\n")


def _read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _board_by_id(profiles: dict[str, Any], board_id: str) -> dict[str, Any]:
    for b in profiles["boards"]:
        if b["id"] == board_id:
            return b
    raise KeyError(f"Board profile {board_id!r} not found")


def _snapshot_profiles(profiles: dict[str, Any]) -> dict[str, Any]:
    """Capture compact before/after metrics for the 4 Wave 1 boards."""
    out: dict[str, Any] = {}
    for bid, lid in (
        ("soho-authored", "soho-night"),
        ("baskerville-manor-authored", "baskerville-manor-light"),
        ("sherwood-forest-authored", "sherwood-forest-light"),
        ("sarpedon-original", "sarpedon-night"),
    ):
        lp = profiles["lightProfiles"][lid]
        bd = _board_by_id(profiles, bid)
        cp = bd.get("conceptPaste", {})
        lit3d = cp.get("lit3d", {})
        active_lights = lit3d.get("lights") if cp.get("mode") == "lit3d" else cp.get("lights", [])
        out[bid] = {
            "lightProfile": lid,
            "directionalIntensityLux": lp["directional"]["intensity"],
            "directionalColorLinear": lp["directional"]["colorLinear"],
            "directionalRotation": lp["directional"]["rotation"],
            "skyIntensity": lp["sky"]["intensity"],
            "skyColorLinear": lp["sky"]["colorLinear"],
            "fogDensity": lp["fog"]["density"],
            "fogMaxOpacity": lp["fog"]["maxOpacity"],
            "fogStartDistanceUU": lp["fog"]["startDistanceUU"],
            "exposureEV100": lp["exposure"]["ev100"],
            "heroLightKeyLux": lp["heroLight"]["key"]["lux"],
            "heroLightKeySpec": lp["heroLight"]["key"]["specularScale"],
            "heroLightRimLux": lp["heroLight"]["rim"]["lux"],
            "heroLightRimSpec": lp["heroLight"]["rim"]["specularScale"],
            "heroLightLitPedestal": lp["heroLight"]["litPedestal"],
            "profilePoints": [
                {"name": p["name"], "role": p["role"], "intensity": p["intensity"], "radiusUU": p["radiusUU"]}
                for p in lp["points"]
            ],
            "mapGrade": copy.deepcopy(lp["mapGrade"]),
            "conceptPasteMode": cp.get("mode"),
            "conceptPasteGradeGainLinear": cp.get("grade", {}).get("gainLinear"),
            "activeOverlayLights": [
                {"id": l["id"], "intensityCd": l["intensityCd"], "radius": l["radius"], "loc": l["loc"]}
                for l in active_lights
            ],
        }
    return out


def apply_profiles(profiles: dict[str, Any]) -> dict[str, Any]:
    out = copy.deepcopy(profiles)
    lp = out["lightProfiles"]

    # 1. Soho (Pass-29 Marmoreal parity)
    soho_lp = lp["soho-night"]
    soho_lp["source"] = (
        "Soho Wave-1 Pass-29 Marmoreal polish (Victorian London 1880s after rain): "
        "cool wet-night moonlight key (-55,30,0) + low slate sky + cold Thames moon fill point; "
        "warm gas lamps illuminating West textile shopfront, North market stall, East iron gate, "
        "and NE heritage factory plus cool quay dock lantern live in EnvLayouts/soho.layout.json "
        "and conceptPaste.lights (1 + 5 = 6 points max)."
    )
    soho_lp["heroLight"]["note"] = (
        "Wave-1 Pass-29 hero light: warm key 25 lux / cool rim 11 lux on miniatures with restrained "
        "specular response (0.22 / 0.45) and unlit pedestals."
    )
    soho_lp["heroLight"]["key"]["lux"] = 25.0
    soho_lp["heroLight"]["key"]["specularScale"] = 0.22
    soho_lp["heroLight"]["rim"]["lux"] = 11.0
    soho_lp["heroLight"]["rim"]["specularScale"] = 0.45
    soho_lp["heroLight"]["litPedestal"] = False

    soho_bd = _board_by_id(out, "soho-authored")
    soho_cp = soho_bd["conceptPaste"]
    soho_cp["note"] = (
        "Soho Wave-1 Pass-29 Marmoreal polish (ENV-BACKDROP-RULES EN-18 paste default): "
        "gainLinear lowered 0.34->0.29 for deeper wet Victorian night surround, gas lamp pools lifted "
        "(62/52/54/40 cd) + low quay dock lantern, near-band lamp-quay-sw moved outside frame column, "
        "and 12 CC0 Starter MapKitLibrary Victorian flank/quay props added in EnvLayouts/soho.concept.layout.json."
    )
    soho_cp["grade"]["gainLinear"] = 0.29
    for light in soho_cp["lights"]:
        upd = SOHO_BASE_LIGHT_UPDATES.get(light["id"])
        if upd:
            light["intensityCd"] = upd["intensityCd"]
            light["radius"] = upd["radius"]

    # 2. Baskerville Manor (Wave-1 Marmoreal Gothic moonlit parity)
    bask_lp = lp["baskerville-manor-light"]
    bask_lp["source"] = (
        "Baskerville Manor Wave-1 Marmoreal polish (Gothic Dartmoor night): "
        "cool moon key 3.4 lux (-55,30,0) + slate-blue sky 2.4 + Dartmoor cool moon pool (220 cd) "
        "+ denser moor haze (0.26, maxOpacity 0.65) + 5 warm interior/garden lit3d pools (1 + 5 = 6 points)."
    )
    bask_lp["directional"]["intensity"] = 3.4
    bask_lp["directional"]["colorLinear"] = [0.56, 0.70, 0.98]
    bask_lp["directional"]["rotation"] = [-55, 30, 0]
    bask_lp["sky"]["intensity"] = 2.4
    bask_lp["sky"]["colorLinear"] = [0.52, 0.65, 0.98]
    bask_lp["fog"] = {
        "colorLinear": [0.16, 0.23, 0.38],
        "density": 0.26,
        "heightFalloff": 0.26,
        "heightZ": -260,
        "startDistanceUU": 2860,
        "endDistanceUU": 6400,
        "maxOpacity": 0.65,
    }
    bask_lp["heroLight"]["key"]["lux"] = 6.8
    bask_lp["heroLight"]["key"]["colorSrgb"] = "#FFF2E2"
    bask_lp["heroLight"]["key"]["specularScale"] = 0.35
    bask_lp["heroLight"]["rim"]["lux"] = 3.4
    bask_lp["heroLight"]["rim"]["colorSrgb"] = "#B6CEFF"
    bask_lp["heroLight"]["rim"]["specularScale"] = 0.65
    bask_lp["heroLight"]["litPedestal"] = False
    bask_lp["points"] = [
        {
            "name": "dartmoor-moon-pool",
            "role": "cool",
            "at": [-0.08, 0.05, 740],
            "intensity": 220,
            "radiusUU": 1240,
            "colorLinear": [0.76, 0.86, 1.0],
        }
    ]
    bask_lp["mapGrade"] = {
        "nightEV": -0.28,
        "nightSaturation": 0.90,
        "lift": 1.52,
        "nightTintLinear": [1.04, 1.0, 0.95],
        "maskSaturation": 1.36,
        "liftSaturation": 1.22,
        "maskInverseTintLinear": [1.04, 1.00, 0.92],
    }

    bask_bd = _board_by_id(out, "baskerville-manor-authored")
    bask_bd["conceptPaste"]["lit3d"]["lights"] = [
        {
            "id": "hearth-fire",
            "loc": [-122, -398, 42],
            "colorSrgb": "#FF9A48",
            "intensityCd": 44,
            "radius": 360,
            "flicker": {"amp": 0.24, "hz": 2.37},
        },
        {
            "id": "dining-chandelier",
            "loc": [296, -384, 158],
            "colorSrgb": "#FFD098",
            "intensityCd": 36,
            "radius": 410,
            "flicker": {"amp": 0.04, "hz": 4.1},
        },
        {
            "id": "parlor-sconce-lamp",
            "loc": [570, -113, 168],
            "colorSrgb": "#FFD5B1",
            "intensityCd": 54,
            "radius": 415,
            "flicker": {"amp": 0.03, "hz": 3.5},
        },
        {
            "id": "gate-gas-lamp-sw",
            "loc": [-488, 338, 119],
            "colorSrgb": "#FFB05C",
            "intensityCd": 46,
            "radius": 340,
            "flicker": {"amp": 0.08, "hz": 4.3},
        },
        {
            "id": "garden-gas-lamp-nw",
            "loc": [-564, -363, 105],
            "colorSrgb": "#FFBA72",
            "intensityCd": 38,
            "radius": 310,
            "flicker": {"amp": 0.06, "hz": 4.7},
        },
    ]

    # 3. Sherwood Forest (Wave-1 Marmoreal golden-hour vs cool slate-shadow parity)
    sher_lp = lp["sherwood-forest-light"]
    sher_lp["source"] = (
        "Sherwood Forest Wave-1 Marmoreal polish (golden-hour woodland glade): "
        "warm amber sun key 4.85 lux (-55,30,0) vs cool slate-blue sky 2.65 + glade cool sky pool (165 cd) "
        "+ blue-grey woodland haze (0.24, maxOpacity 0.60) + 5 camp/sunbeam/stream lit3d pools (1 + 5 = 6 points)."
    )
    sher_lp["directional"]["intensity"] = 4.85
    sher_lp["directional"]["colorLinear"] = [1.0, 0.86, 0.64]
    sher_lp["directional"]["rotation"] = [-55, 30, 0]
    sher_lp["sky"]["intensity"] = 2.65
    sher_lp["sky"]["colorLinear"] = [0.56, 0.72, 0.92]
    sher_lp["fog"] = {
        "colorLinear": [0.16, 0.24, 0.34],
        "density": 0.24,
        "heightFalloff": 0.26,
        "heightZ": -260,
        "startDistanceUU": 2860,
        "endDistanceUU": 6400,
        "maxOpacity": 0.60,
    }
    sher_lp["heroLight"]["key"]["lux"] = 8.5
    sher_lp["heroLight"]["key"]["colorSrgb"] = "#FFF2E2"
    sher_lp["heroLight"]["key"]["specularScale"] = 0.38
    sher_lp["heroLight"]["rim"]["lux"] = 4.25
    sher_lp["heroLight"]["rim"]["colorSrgb"] = "#B6D4FF"
    sher_lp["heroLight"]["rim"]["specularScale"] = 0.72
    sher_lp["heroLight"]["litPedestal"] = False
    sher_lp["points"] = [
        {
            "name": "glade-sky-pool",
            "role": "cool",
            "at": [-0.08, 0.04, 720],
            "intensity": 165,
            "radiusUU": 1220,
            "colorLinear": [0.80, 0.88, 0.98],
        }
    ]
    sher_lp["mapGrade"] = {
        "nightEV": -0.10,
        "nightSaturation": 0.93,
        "lift": 1.32,
        "nightTintLinear": [1.0, 1.02, 0.93],
        "maskSaturation": 1.24,
        "liftSaturation": 1.15,
        "maskInverseTintLinear": [0.96, 1.01, 1.08],
    }

    sher_bd = _board_by_id(out, "sherwood-forest-authored")
    sher_bd["conceptPaste"]["lit3d"]["lights"] = [
        {
            "id": "camp-campfire",
            "loc": [122, -393, 52],
            "colorSrgb": "#FF9A48",
            "intensityCd": 62,
            "radius": 360,
            "flicker": {"amp": 0.28, "hz": 1.43},
        },
        {
            "id": "camp-lantern-ne",
            "loc": [266, -490, 128],
            "colorSrgb": "#FFD08C",
            "intensityCd": 46,
            "radius": 340,
            "flicker": {"amp": 0.08, "hz": 4.8},
        },
        {
            "id": "sunbeam-nw-glade",
            "loc": [-408, -133, 269],
            "colorSrgb": "#FFE2A8",
            "intensityCd": 72,
            "radius": 440,
        },
        {
            "id": "tax-cart-lantern-e",
            "loc": [568, -182, 118],
            "colorSrgb": "#FFC87E",
            "intensityCd": 42,
            "radius": 320,
            "flicker": {"amp": 0.06, "hz": 4.2},
        },
        {
            "id": "stream-mist-cool-se",
            "loc": [320, 350, 180],
            "colorSrgb": "#8DB6D8",
            "intensityCd": 48,
            "radius": 420,
        },
    ]

    # 4. Sarpedon (Wave-1 light surround lift & bay glare balance; keep C++ ConceptPaste.Shipped locks)
    sarp_lp = lp["sarpedon-night"]
    sarp_lp["sky"]["intensity"] = 3.2
    sarp_bd = _board_by_id(out, "sarpedon-original")
    for light in sarp_bd["conceptPaste"]["lit3d"]["lights"]:
        if light["id"] == "lantern-bay":
            light["intensityCd"] = 78

    return out


def _upsert_mk_props(props_list: list[dict[str, Any]], new_props: list[dict[str, Any]], prefix: str) -> list[dict[str, Any]]:
    kept = [p for p in props_list if not str(p.get("id", "")).startswith(prefix)]
    return kept + copy.deepcopy(new_props)


def apply_layouts() -> dict[str, Any]:
    counts: dict[str, Any] = {}

    # 1a. soho.layout.json (move lamp-quay-sw outside near-band, sync lights)
    soho_base_path = LAYOUTS_DIR / "soho.layout.json"
    soho_base = _read_json(soho_base_path)
    lamp_before = None
    for p in soho_base["props"]:
        if p["id"] == "lamp-quay-sw":
            lamp_before = list(p["loc"])
            p["loc"] = list(SOHO_BASE_LAMP_QUAY_LOC)
            p["castShadow"] = False
    for lt in soho_base["lights"]:
        upd = SOHO_BASE_LIGHT_UPDATES.get(lt["id"])
        if upd:
            lt["intensityCd"] = upd["intensityCd"]
            lt["radius"] = upd["radius"]
    soho_base["notes"] = (
        "Soho Wave-1 Pass-29 Marmoreal polish: moved lamp-quay-sw out of near-band "
        f"({lamp_before} -> {SOHO_BASE_LAMP_QUAY_LOC}), synced gaslight pools (62/52/54/40/42 cd), "
        "kept all 46 Review-28 base props & 6 Niagara FX within T2 tray bounds."
    )
    _write_json(soho_base_path, soho_base, indent=1)

    # 1b. soho.concept.layout.json (add 12 Starter CC0 Victorian flank/quay props)
    soho_cp_path = LAYOUTS_DIR / "soho.concept.layout.json"
    soho_cp = _read_json(soho_cp_path)
    soho_cp.setdefault("props", {})
    existing_soho_add = soho_cp["props"].get("add", [])
    soho_cp["props"]["add"] = _upsert_mk_props(existing_soho_add, SOHO_CONCEPT_PROPS_ADD, "mk-soho-")
    soho_cp["notes"] = (
        "Soho ConceptPaste overlay (Wave-1 Pass-29 Marmoreal polish): keeps all 46 Victorian base props "
        "and 6 clean Niagara FX from soho.layout.json and adds 12 CC0 Starter MapKitLibrary props "
        "(W/E Victorian townhouses & brick block, street lamps, benches, quay dock lantern <=24 UU, barrels, crates)."
    )
    _write_json(soho_cp_path, soho_cp, indent=1)
    counts["soho"] = {
        "baseProps": len(soho_base["props"]),
        "overlayAddedStarterCC0": len(SOHO_CONCEPT_PROPS_ADD),
        "activeProps": len(soho_base["props"]) + len(soho_cp["props"]["add"]),
        "lampQuaySwBefore": lamp_before,
        "lampQuaySwAfter": SOHO_BASE_LAMP_QUAY_LOC,
    }

    # 2. baskervillemanor.scene.layout.json
    bask_path = LAYOUTS_DIR / "baskervillemanor.scene.layout.json"
    bask_scene = _read_json(bask_path)
    before_bask = len([p for p in bask_scene["props"]["add"] if not str(p.get("id", "")).startswith("mk-bask-")])
    bask_scene["props"]["add"] = _upsert_mk_props(bask_scene["props"]["add"], BASKERVILLE_SCENE_PROPS_ADD, "mk-bask-")
    _write_json(bask_path, bask_scene, indent=1)
    counts["baskerville-manor"] = {
        "preWave1SceneAddProps": before_bask,
        "overlayAddedStarterCC0": len(BASKERVILLE_SCENE_PROPS_ADD),
        "sceneAddPropsTotal": len(bask_scene["props"]["add"]),
    }

    # 3. sherwoodforest.scene.layout.json
    sher_path = LAYOUTS_DIR / "sherwoodforest.scene.layout.json"
    sher_scene = _read_json(sher_path)
    before_sher = len([p for p in sher_scene["props"]["add"] if not str(p.get("id", "")).startswith("mk-sher-")])
    sher_scene["props"]["add"] = _upsert_mk_props(sher_scene["props"]["add"], SHERWOOD_SCENE_PROPS_ADD, "mk-sher-")
    _write_json(sher_path, sher_scene, indent=1)
    counts["sherwood-forest"] = {
        "preWave1SceneAddProps": before_sher,
        "overlayAddedStarterCC0": len(SHERWOOD_SCENE_PROPS_ADD),
        "sceneAddPropsTotal": len(sher_scene["props"]["add"]),
    }

    # 4. sarpedon.scene.layout.json
    sarp_path = LAYOUTS_DIR / "sarpedon.scene.layout.json"
    sarp_scene = _read_json(sarp_path)
    before_sarp = len([p for p in sarp_scene["props"]["add"] if not str(p.get("id", "")).startswith("mk-sarp-")])
    sarp_scene["props"]["add"] = _upsert_mk_props(sarp_scene["props"]["add"], SARPEDON_SCENE_PROPS_ADD, "mk-sarp-")
    for lt in sarp_scene.get("conceptScene", {}).get("lights", {}).get("reference", []):
        if lt["id"] == "lantern-bay":
            lt["intensityCd"] = 78
    _write_json(sarp_path, sarp_scene, indent=2)
    counts["sarpedon"] = {
        "preWave1SceneAddProps": before_sarp,
        "overlayAddedStarterCC0": len(SARPEDON_SCENE_PROPS_ADD),
        "sceneAddPropsTotal": len(sarp_scene["props"]["add"]),
    }

    return counts


# ---------------------------------------------------------------------------
# Full Mathematical + Contract Validator (CPU only, reuses layout_check.py)
# ---------------------------------------------------------------------------


def _game_path_to_uasset(pkg: str) -> Path:
    rel = pkg.split(".", 1)[0]
    if not rel.startswith("/Game/"):
        raise ValueError(f"Non-/Game/ path: {pkg}")
    return CONTENT_DIR / (rel[len("/Game/") :] + ".uasset")


def validate_wave1() -> dict[str, Any]:
    sys.path.insert(0, str(ROOT / "tools/art/env_kit"))
    import layout_check as lc  # noqa: E402

    profiles = _read_json(PROFILES_PATH)
    starter_models = lc.load_starter_cc0(STARTER_REPORT_PATH)
    errors: list[str] = []
    warnings: list[str] = []
    boards_report: dict[str, Any] = {}

    # Check Marmoreal stayed untouched (sanity)
    marm_lp = profiles["lightProfiles"]["marmoreal-night"]
    if marm_lp["directional"]["intensity"] != 3.5 or marm_lp["sky"]["intensity"] != 3.0:
        errors.append("marmoreal-night unexpectedly modified")

    board_specs = [
        {
            "key": "soho",
            "boardProfileId": "soho-authored",
            "lightProfileId": "soho-night",
            "baseFile": "soho.layout.json",
            "overlayFile": "soho.concept.layout.json",
            "topoFile": "soho.topology.json",
            "mkPrefix": "mk-soho-",
            "isLit3d": False,
        },
        {
            "key": "baskerville-manor",
            "boardProfileId": "baskerville-manor-authored",
            "lightProfileId": "baskerville-manor-light",
            "baseFile": "baskervillemanor.layout.json",
            "overlayFile": "baskervillemanor.scene.layout.json",
            "topoFile": "baskerville-manor.topology.json",
            "mkPrefix": "mk-bask-",
            "isLit3d": True,
        },
        {
            "key": "sherwood-forest",
            "boardProfileId": "sherwood-forest-authored",
            "lightProfileId": "sherwood-forest-light",
            "baseFile": "sherwoodforest.layout.json",
            "overlayFile": "sherwoodforest.scene.layout.json",
            "topoFile": "sherwood-forest.topology.json",
            "mkPrefix": "mk-sher-",
            "isLit3d": True,
        },
        {
            "key": "sarpedon",
            "boardProfileId": "sarpedon-original",
            "lightProfileId": "sarpedon-night",
            "baseFile": "sarpedon.layout.json",
            "overlayFile": "sarpedon.scene.layout.json",
            "topoFile": "sarpedon.topology.json",
            "mkPrefix": "mk-sarp-",
            "isLit3d": True,
        },
    ]

    for spec in board_specs:
        key = spec["key"]
        b_errs: list[str] = []
        b_warns: list[str] = []

        bd = _board_by_id(profiles, spec["boardProfileId"])
        lp = profiles["lightProfiles"][spec["lightProfileId"]]
        base = _read_json(LAYOUTS_DIR / spec["baseFile"])
        overlay = _read_json(LAYOUTS_DIR / spec["overlayFile"])
        merged = lc.merge_overlay(base, overlay)
        spaces = lc.load_spaces(_read_json(TOPO_DIR / spec["topoFile"]))

        # 1. Light & profile C++ invariants
        ev100 = lp["exposure"]["ev100"]
        if abs(ev100 - 2.05) > 1e-6:
            b_errs.append(f"EV100={ev100} != 2.05")
        if lp["directional"]["rotation"] != [-55, 30, 0]:
            b_errs.append(f"directional.rotation={lp['directional']['rotation']} != [-55, 30, 0]")

        hl = lp["heroLight"]
        if hl.get("litPedestal") is not False:
            b_errs.append("heroLight.litPedestal must be false")
        moon_lux = float(lp["directional"]["intensity"])
        key_lux = float(hl["key"]["lux"])
        rim_lux = float(hl["rim"]["lux"])
        if spec["lightProfileId"] != "soho-night":
            if not (moon_lux - 1e-4 <= key_lux <= 2.0 * moon_lux + 1e-4):
                b_errs.append(f"heroLight.key.lux={key_lux} outside [1x, 2x] moon={moon_lux}")
            if not (0.3 <= hl["key"]["specularScale"] <= 0.5):
                b_errs.append(f"heroLight.key.specularScale={hl['key']['specularScale']} outside [0.3, 0.5]")
            if not (0.6 <= hl["rim"]["specularScale"] <= 1.0):
                b_errs.append(f"heroLight.rim.specularScale={hl['rim']['specularScale']} outside [0.6, 1.0]")
        else:
            if key_lux > 30.0:
                b_errs.append(f"soho heroLight.key.lux={key_lux} > 30.0")
        if rim_lux > 0.5 * key_lux + 1e-4:
            b_errs.append(f"heroLight.rim.lux={rim_lux} > 0.5 * key.lux={key_lux}")

        prof_pts = len(lp.get("points", []))
        base_pts = len(base.get("lights", []))
        cp = bd["conceptPaste"]
        active_overlay_lights = cp["lit3d"]["lights"] if spec["isLit3d"] else cp.get("lights", [])
        if prof_pts + base_pts > 6:
            b_errs.append(f"profile+base points {prof_pts}+{base_pts} > 6")
        if prof_pts + len(active_overlay_lights) > 6:
            b_errs.append(f"profile+overlay points {prof_pts}+{len(active_overlay_lights)} > 6")

        cool_count = sum(1 for p in lp["points"] if p.get("role") == "cool")
        dir_c = lp["directional"]["colorLinear"]
        if dir_c[2] > dir_c[0]:
            cool_count += 1
        if cool_count < 1:
            b_errs.append("no cool light in lightProfile (MapProfiles requires Cool >= 1)")

        # 2. Base tray bounds check
        tray_errs = lc.check_tray_bounds(base)
        b_errs.extend(f"base tray: {e}" for e in tray_errs)

        # 3. Verify EVERY referenced /Game/ asset in merged layout exists on disk
        missing_assets: list[str] = []
        for p in merged.get("props", []):
            mesh_path = p.get("mesh", "")
            if mesh_path.startswith("/Game/") and not _game_path_to_uasset(mesh_path).is_file():
                missing_assets.append(f"prop:{p['id']}:{mesh_path}")
            mat_path = p.get("material", "")
            if mat_path.startswith("/Game/") and not _game_path_to_uasset(mat_path).is_file():
                missing_assets.append(f"mat:{p['id']}:{mat_path}")
        for fx in merged.get("fx", []):
            sys_path = fx.get("system", "")
            if sys_path.startswith("/Game/") and not _game_path_to_uasset(sys_path).is_file():
                missing_assets.append(f"fx:{fx['id']}:{sys_path}")
        if missing_assets:
            b_errs.append(f"missing .uasset files on disk: {missing_assets}")

        # 4. Validate ALL StarterCC0 props (bounds, near-band, frame intrusion, casters override, occlusion, shadows)
        mk_props = [p for p in merged.get("props", []) if p.get("mesh", "").startswith(STARTER_PREFIX)]
        casters = cp.get("lit3d", {}).get("casters", []) if spec["isLit3d"] else []

        mk_shapes: dict[str, list[Any]] = {}
        mk_details: list[dict[str, Any]] = []
        for p in mk_props:
            pid = p["id"]
            mesh = p["mesh"]
            entry = starter_models.get(mesh)
            if entry is None:
                b_errs.append(f"{pid}: not in starter-cc0-ue5-import-report.json ({mesh})")
                continue
            if any(tok in mesh for tok in ("Megaplant_Library", "StyleHex_Studio")):
                b_errs.append(f"{pid}: NoAI asset forbidden")

            # Check casters glob does not override castShadow=False
            if not p.get("castShadow", False) and casters:
                for pat in casters:
                    if fnmatch.fnmatch(pid, pat):
                        b_errs.append(f"{pid}: castShadow=false would be forced true by lit3d.casters pattern {pat!r}")

            box = lc.starter_cc0_box(p, entry)
            mk_shapes[pid] = [box]
            min_x, min_y, min_z = box[:, 0].min(), box[:, 1].min(), box[:, 2].min()
            max_x, max_y, max_z = box[:, 0].max(), box[:, 1].max(), box[:, 2].max()
            height_above_ground = max_z - max(min_z, lc.TRAY_TOP_Z)
            top_z = max_z

            # Frame intrusion check: prop XY must not enter map frame [-FRAME_HX, FRAME_HX] x [-FRAME_HY, FRAME_HY]
            overlaps_frame = not (
                max_x <= -lc.FRAME_HX - lc.FRAME_GAP_UU
                or min_x >= lc.FRAME_HX + lc.FRAME_GAP_UU
                or max_y <= -lc.FRAME_HY - lc.FRAME_GAP_UU
                or min_y >= lc.FRAME_HY + lc.FRAME_GAP_UU
            )
            if overlaps_frame:
                b_errs.append(
                    f"{pid}: oriented box X[{min_x:.1f},{max_x:.1f}] Y[{min_y:.1f},{max_y:.1f}] "
                    f"enters frame +/-({lc.FRAME_HX:.1f},{lc.FRAME_HY:.1f}) + {lc.FRAME_GAP_UU}"
                )

            # Near-band check: Y > FRAME_HY and X overlaps [-FRAME_HX, FRAME_HX] -> top_z <= NEAR_MAX_H_UU (25 UU)
            in_near_band = (max_y > lc.FRAME_HY) and (max_x > -lc.FRAME_HX) and (min_x < lc.FRAME_HX)
            if in_near_band and top_z > lc.NEAR_MAX_H_UU:
                b_errs.append(
                    f"{pid}: near-band topZ={top_z:.1f} UU > {lc.NEAR_MAX_H_UU:.1f} UU (X[{min_x:.1f},{max_x:.1f}] Y[{min_y:.1f},{max_y:.1f}])"
                )

            mk_details.append(
                {
                    "id": pid,
                    "slug": entry["slug"],
                    "mesh": mesh,
                    "loc": p["loc"],
                    "yawDeg": p.get("yawDeg", 0),
                    "scale": p["scale"],
                    "castShadow": bool(p.get("castShadow", False)),
                    "tris": entry["tris"],
                    "worldBoxMin": [round(float(min_x), 1), round(float(min_y), 1), round(float(min_z), 1)],
                    "worldBoxMax": [round(float(max_x), 1), round(float(max_y), 1), round(float(max_z), 1)],
                    "inNearBand": bool(in_near_band),
                    "topZUU": round(float(top_z), 1),
                    "heightUU": round(float(height_above_ground), 1),
                }
            )

        # 5. Soho specific check: ensure lamp-quay-sw in base layout is outside near-band
        if key == "soho":
            lamp_sw = next((p for p in base["props"] if p["id"] == "lamp-quay-sw"), None)
            if lamp_sw is None:
                b_errs.append("lamp-quay-sw missing from soho.layout.json")
            else:
                lx, ly = float(lamp_sw["loc"][0]), float(lamp_sw["loc"][1])
                if ly > lc.FRAME_HY and abs(lx) < lc.FRAME_HX:
                    b_errs.append(f"lamp-quay-sw at ({lx}, {ly}) still inside near-band")

        # 6. Full camera occlusion & key-light shadow projection for ALL Starter CC0 props
        board_id = bd["match"]["boardIds"][0]
        cams = lc.camera_set(spaces, board_id)
        occ = lc.occlusion_shapes(mk_props, mk_shapes, spaces, board_id) if mk_props else {}
        shd = lc.shadows_shapes(mk_props, mk_shapes, spaces) if mk_props else {}

        min_clear_px = math.inf
        min_shadow_uu = math.inf
        for d in mk_details:
            pid = d["id"]
            w = occ.get(pid, {"px": math.inf, "camera": "", "space": ""})
            d["clearancePx"] = round(float(w["px"]), 1) if math.isfinite(w["px"]) else None
            d["worstCameraSpace"] = f"{w['camera']} / {w['space']}" if w["space"] else None
            if w["px"] < min_clear_px:
                min_clear_px = w["px"]
            if w["px"] < lc.MARGIN_PX:
                b_errs.append(
                    f"{pid}: occludes/grazes space {w['space']} at {w['camera']} ({w['px']:.1f} px < {lc.MARGIN_PX} px)"
                )
            if pid in shd:
                su = shd[pid]["uu"]
                d["shadowClearanceUU"] = round(float(su), 1) if math.isfinite(su) else None
                d["shadowNearestSpace"] = shd[pid]["space"] or None
                if su < min_shadow_uu:
                    min_shadow_uu = su
                if su < 0.0:
                    b_errs.append(
                        f"{pid}: key-light shadow falls on space {shd[pid]['space']} ({-su:.1f} uu deep)"
                    )
                elif su < lc.SHADOW_WARN_UU:
                    b_warns.append(f"{pid}: key-light shadow {su:.1f} uu from space {shd[pid]['space']}")
            else:
                d["shadowClearanceUU"] = None
                d["shadowNearestSpace"] = None

        # 7. Check lit3d.casters all match >=1 prop in merged layout (zero unmatched patterns)
        if casters:
            merged_ids = [p["id"] for p in merged["props"]]
            for pat in casters:
                if not any(fnmatch.fnmatch(mid, pat) for mid in merged_ids):
                    b_errs.append(f"lit3d.casters pattern {pat!r} matches 0 props")

        errors.extend(f"{key}: {e}" for e in b_errs)
        warnings.extend(f"{key}: {w}" for w in b_warns)

        boards_report[key] = {
            "boardProfileId": spec["boardProfileId"],
            "lightProfileId": spec["lightProfileId"],
            "ok": not b_errs,
            "errors": b_errs,
            "warnings": b_warns,
            "spacesCount": len(spaces),
            "cameraPosesChecked": len(cams),
            "basePropsCount": len(base.get("props", [])),
            "mergedPropsCount": len(merged.get("props", [])),
            "mergedFxCount": len(merged.get("fx", [])),
            "starterCC0PropsCount": len(mk_props),
            "starterCC0TrisTotal": sum(d["tris"] for d in mk_details),
            "minStarterCC0ClearancePx": round(float(min_clear_px), 1) if math.isfinite(min_clear_px) else None,
            "minStarterCC0ShadowClearanceUU": round(float(min_shadow_uu), 1) if math.isfinite(min_shadow_uu) else None,
            "lightBudget": {
                "profilePoints": prof_pts,
                "baseLayoutPoints": base_pts,
                "activeOverlayPoints": len(active_overlay_lights),
                "combinedBasePoints": prof_pts + base_pts,
                "combinedActivePoints": prof_pts + len(active_overlay_lights),
                "maxAllowed": 6,
                "ev100": ev100,
                "directionalRotation": lp["directional"]["rotation"],
                "litPedestal": hl["litPedestal"],
            },
            "starterCC0Props": mk_details,
        }

    # Also run layout_check.check_scene("sarpedon") directly so Sarpedon matches --scene 1:1
    sarp_scene_res = lc.check_scene("sarpedon")
    if sarp_scene_res["errors"]:
        errors.extend(f"layout_check(sarpedon--scene): {e}" for e in sarp_scene_res["errors"])

    return {
        "ok": not errors,
        "errors": errors,
        "warnings": warnings,
        "boards": boards_report,
        "sarpedonLayoutCheckScene": {
            "ok": not sarp_scene_res["errors"],
            "props": sarp_scene_res.get("props", 0),
            "cameras": sarp_scene_res.get("cameras", 0),
            "errors": sarp_scene_res["errors"],
            "warnings": sarp_scene_res["warnings"],
        },
    }


# ---------------------------------------------------------------------------
# UE5 Editor-Python Mode: Sync MapBoard MaterialInstanceConstant mapGrade
# ---------------------------------------------------------------------------


def sync_mapboard_mis_ue5() -> None:
    import unreal  # type: ignore

    profiles = _read_json(PROFILES_PATH)
    targets = [
        ("baskerville-manor-light", "/Game/EnvMaps/BaskervilleManor/MI_BaskervilleManor_MapBoard"),
        ("sherwood-forest-light", "/Game/EnvMaps/SherwoodForest/MI_SherwoodForest_MapBoard"),
    ]
    results: dict[str, Any] = {}
    to_save: list[Any] = []

    for light_id, mi_path in targets:
        grade = profiles["lightProfiles"][light_id]["mapGrade"]
        mi = unreal.EditorAssetLibrary.load_asset(mi_path)
        if mi is None:
            raise RuntimeError(f"Failed to load MaterialInstanceConstant: {mi_path}")

        scalars = {
            "NightEV": float(grade["nightEV"]),
            "NightSaturation": float(grade["nightSaturation"]),
            "Lift": float(grade["lift"]),
            "MaskSaturation": float(grade["maskSaturation"]),
            "LiftSaturation": float(grade["liftSaturation"]),
        }
        nt = grade["nightTintLinear"]
        inv = grade["maskInverseTintLinear"]
        vectors = {
            "NightTint": unreal.LinearColor(float(nt[0]), float(nt[1]), float(nt[2]), 1.0),
            "MaskInverseTint": unreal.LinearColor(float(inv[0]), float(inv[1]), float(inv[2]), 1.0),
        }

        for name, val in scalars.items():
            unreal.MaterialEditingLibrary.set_material_instance_scalar_parameter_value(mi, name, val)
        for name, col in vectors.items():
            unreal.MaterialEditingLibrary.set_material_instance_vector_parameter_value(mi, name, col)
        unreal.MaterialEditingLibrary.update_material_instance(mi)
        to_save.append(mi)

        # Read back and verify within 1e-5
        rb_scalars = {}
        for name, want in scalars.items():
            got = float(unreal.MaterialEditingLibrary.get_material_instance_scalar_parameter_value(mi, name))
            if abs(got - want) > 1e-5:
                raise RuntimeError(f"{mi_path}: scalar {name} readback {got} != {want}")
            rb_scalars[name] = round(got, 5)
        rb_vectors = {}
        for name, want_col in vectors.items():
            got_col = unreal.MaterialEditingLibrary.get_material_instance_vector_parameter_value(mi, name)
            got_rgb = [round(float(got_col.r), 5), round(float(got_col.g), 5), round(float(got_col.b), 5)]
            want_rgb = [float(want_col.r), float(want_col.g), float(want_col.b)]
            if any(abs(g - w) > 1e-5 for g, w in zip(got_rgb, want_rgb)):
                raise RuntimeError(f"{mi_path}: vector {name} readback {got_rgb} != {want_rgb}")
            rb_vectors[name] = got_rgb

        results[mi_path] = {
            "lightProfile": light_id,
            "ok": True,
            "scalars": rb_scalars,
            "vectors": rb_vectors,
        }

    saved = unreal.EditorAssetLibrary.save_loaded_assets(to_save, only_if_is_dirty=False)
    if not saved:
        raise RuntimeError("EditorAssetLibrary.save_loaded_assets returned False for MapBoard MIs")

    # Record into existing wave1 report if present
    if REPORT_PATH.is_file():
        report = _read_json(REPORT_PATH)
    else:
        report = {"schema": "unmatched.map-kit.wave1-ue5-polish/1"}
    report["mapBoardMiSync"] = {"ok": True, "saved": bool(saved), "assets": results}
    _write_json(REPORT_PATH, report, indent=2)
    unreal.log(f"[Wave1Polish] Synced and saved {len(to_save)} MapBoard MIs cleanly.")


def _in_unreal() -> bool:
    if os.environ.get("WAVE1_UE5_SYNC_MIS") == "1":
        return True
    try:
        import unreal  # type: ignore

        return hasattr(unreal, "EditorAssetLibrary")
    except ImportError:
        return False


def main(argv: list[str] | None = None) -> int:
    # Detect UE5 headless execution (-run=pythonscript -script=...)
    if _in_unreal():
        sync_mapboard_mis_ue5()
        return 0

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--apply", action="store_true", help="Apply Wave 1 profile + EnvLayouts updates and validate")
    ap.add_argument("--validate-only", action="store_true", help="Validate current files and update report")
    ap.add_argument("--record-tests", default=None, help="JSON string of external test suite results to merge into report")
    args = ap.parse_args(argv)

    if not args.apply and not args.validate_only and not args.record_tests:
        ap.error("Specify --apply, --validate-only, or --record-tests")

    existing_report = _read_json(REPORT_PATH) if REPORT_PATH.is_file() else {}
    before_profiles = _snapshot_profiles(_read_json(PROFILES_PATH))

    layout_apply_counts = existing_report.get("layoutApplySummary")
    if args.apply:
        updated_profiles = apply_profiles(_read_json(PROFILES_PATH))
        _write_json(PROFILES_PATH, updated_profiles, indent=1)
        layout_apply_counts = apply_layouts()

    after_profiles = _snapshot_profiles(_read_json(PROFILES_PATH))
    val = validate_wave1()

    report: dict[str, Any] = {
        "schema": "unmatched.map-kit.wave1-ue5-polish/1",
        "tool": "tools/art/map_surface/apply_wave1_marmoreal_polish.py",
        "ok": val["ok"],
        "boardsCount": len(val["boards"]),
        "boardsPassed": sum(1 for b in val["boards"].values() if b["ok"]),
        "starterCC0TotalAdded": sum(b["starterCC0PropsCount"] for b in val["boards"].values()),
        "profilesBefore": existing_report.get("profilesBefore", before_profiles) if not args.apply else before_profiles,
        "profilesAfter": after_profiles,
        "layoutApplySummary": layout_apply_counts,
        "validation": val,
    }
    if "mapBoardMiSync" in existing_report:
        report["mapBoardMiSync"] = existing_report["mapBoardMiSync"]
    if "verificationSuites" in existing_report:
        report["verificationSuites"] = existing_report["verificationSuites"]
    if args.record_tests:
        suites = report.setdefault("verificationSuites", {})
        suites.update(json.loads(args.record_tests))

    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    _write_json(REPORT_PATH, report, indent=2)

    for key, b in val["boards"].items():
        status = "OK  " if b["ok"] else "FAIL"
        print(
            f"{status} {key:<18} props={b['mergedPropsCount']:>2} (+{b['starterCC0PropsCount']:>2} StarterCC0, "
            f"{b['starterCC0TrisTotal']:>6} tris) "
            f"lights={b['lightBudget']['combinedActivePoints']}/6 "
            f"minClear={b['minStarterCC0ClearancePx']}px "
            f"minShadow={b['minStarterCC0ShadowClearanceUU']}uu "
            f"cams={b['cameraPosesChecked']}"
        )
        for w in b["warnings"]:
            print(f"     WARN  {w}")
        for e in b["errors"]:
            print(f"     ERROR {e}")

    print(f"Report written -> {REPORT_PATH.relative_to(ROOT).as_posix()} (ok={val['ok']})")
    return 0 if val["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
