#!/usr/bin/env python3
"""Validate unreal/Unmatched/Config/ArtBoards/S08WeatherProfiles.json against all 29-map,
readability, photosensitivity, enclosure, VFX, and audio-bank guardrails.

Usage:
    python tools/art/diorama/validate_weather_profiles.py
    python tools/art/diorama/validate_weather_profiles.py --json
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_PROFILES_PATH = REPO_ROOT / "unreal" / "Unmatched" / "Config" / "ArtBoards" / "S08WeatherProfiles.json"
ART_BOARD_PROFILES_PATH = REPO_ROOT / "unreal" / "Unmatched" / "Config" / "ArtBoards" / "S08ArtBoardProfiles.json"
MAP_VFX_SPECS_PATH = REPO_ROOT / "docs" / "art-pipeline" / "map-vfx-interactivity-29" / "map-vfx-specs.json"
AUDIO_BANK_INLS = [
    REPO_ROOT / "unreal" / "Unmatched" / "Source" / "Unmatched" / "S08" / "S08AudioBankData.inl",
    REPO_ROOT / "unreal" / "Unmatched" / "Source" / "Unmatched" / "S08" / "S08DioramaAudioBankData.inl",
]
WEATHER_AUDIO_INL = REPO_ROOT / "unreal" / "Unmatched" / "Source" / "Unmatched" / "S08" / "S08WeatherAudioBankData.inl"

EXPECTED_SCHEMA = "unmatched.weather-profiles/1"

EXPECTED_PRESETS = (
    "clear",
    "overcast_breeze",
    "light_rain",
    "thunderstorm",
    "heavy_fog",
    "snowfall",
    "blizzard",
    "anomaly",
)

EXPECTED_ANOMALIES = (
    "hellmouth_crimson",
    "mothman_crimson",
    "ufo_ion_storm",
    "arcane_maelstrom",
    "wild_hunt_aurora",
    "abyssal_surge",
)

VALID_ENCLOSURES = ("outdoor", "semi_open", "indoor_windowed", "underground")
VALID_VFX_ZONES = ("perimeter_and_canopy", "perimeter_only", "water_only", "lightning_perimeter")
VALID_FACINGS = ("N", "S", "E", "W")
VALID_PRECIP_EDGES = {"north", "south", "east", "west", "N", "S", "E", "W", "canopy_yard"}
AUTHORED_EXTRA_WATER_MAPS = {"the-raft", "baskerville-manor", "sunnydale-high"}
AUTHORED_FROZEN_NO_WATER_MAPS = {"naglfar"}

WEATHER_VFX_SYSTEMS = {
    "/Game/EnvKit/FX/Weather/NS_Weather_RainLight",
    "/Game/EnvKit/FX/Weather/NS_Weather_RainHeavy",
    "/Game/EnvKit/FX/Weather/NS_Weather_RainRipples",
    "/Game/EnvKit/FX/Weather/NS_Weather_SnowGentle",
    "/Game/EnvKit/FX/Weather/NS_Weather_Blizzard",
    "/Game/EnvKit/FX/Weather/NS_Weather_FogDrifts",
    "/Game/EnvKit/FX/Weather/NS_Weather_WindDebris",
    "/Game/EnvKit/FX/Weather/NS_Weather_WindWisps",
    "/Game/EnvKit/FX/Weather/NS_Weather_AuroraVeil",
    "/Game/EnvKit/FX/Weather/NS_Weather_LightningArc",
    "/Game/EnvKit/FX/Weather/NS_Weather_IonArc",
    "/Game/EnvKit/FX/Weather/NS_Weather_IonCrackles",
}

LIGHTNING_ARC_SYSTEMS = {
    "/Game/EnvKit/FX/Weather/NS_Weather_LightningArc",
    "/Game/EnvKit/FX/Weather/NS_Weather_IonArc",
}

RAIN_VFX_SYSTEMS = {
    "/Game/EnvKit/FX/Weather/NS_Weather_RainLight",
    "/Game/EnvKit/FX/Weather/NS_Weather_RainHeavy",
}

WEATHER_AUDIO_BEDS = {
    "WTH-WIND-BREEZE",
    "WTH-WIND-STORM",
    "WTH-RAIN-LIGHT",
    "WTH-RAIN-HEAVY",
    "WTH-RAIN-ROOF",
    "WTH-RAIN-GLASS",
    "WTH-RAIN-FOREST",
    "WTH-RAIN-URBAN",
    "WTH-RAIN-WATER",
    "WTH-RAIN-METAL",
    "WTH-FOG-LOW",
    "WTH-SNOW-SOFT",
    "WTH-BLIZZARD-HOWL",
    "WTH-UNDERGROUND-DRIP",
    "WTH-ABYSS-PRESSURE",
    "WTH-ANOMALY-HELLMOUTH",
    "WTH-ANOMALY-MOTHMAN",
    "WTH-ANOMALY-UFO",
    "WTH-ANOMALY-ARCANE",
    "WTH-ANOMALY-FROST",
}

WEATHER_AUDIO_SPOTS = {
    "WTH-THUNDER-CLOSE",
    "WTH-THUNDER-DIST",
    "WTH-BLIZZARD-GUST",
}

WEATHER_AUDIO_BANKS = WEATHER_AUDIO_BEDS | WEATHER_AUDIO_SPOTS

# Hard readability & photosensitivity guardrails
MAX_CANOPY_ALPHA = 0.25
MAX_RAIN_CANOPY_ALPHA = 0.22
MAX_CANOPY_SPAWN_SHARE = 0.25
MAX_FLASH_PEAK = 0.35
MAX_FLASH_DURATION_S = 0.18
MIN_LIGHTNING_INTERVAL_S = 12.0
MIN_FOG_START_DISTANCE_UU = 2400.0
MAX_MIST_ADD = 0.38
MAX_MAP_NIGHT_TINT_BLEND = 0.12
MIN_MAP_NIGHT_EV_DELTA = -0.10
MAX_MAP_NIGHT_EV_DELTA = 0.16
UNDERGROUND_FORBIDDEN_PRESETS = {"light_rain", "snowfall", "blizzard"}


def parse_inl_banks(paths: list[Path]) -> set[str]:
    banks: set[str] = set()
    pattern = re.compile(r'S08_AUDIO_BANK\(\s*TEXT\("([^"]+)"\)')
    for path in paths:
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8")
        banks.update(pattern.findall(text))
    return banks


def is_num(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(float(value))


def is_vec(value: Any, length: int) -> bool:
    return isinstance(value, list) and len(value) == length and all(is_num(x) for x in value)


def is_outside_frame(xy: list[float], frame_half: list[float]) -> bool:
    return abs(float(xy[0])) > float(frame_half[0]) or abs(float(xy[1])) > float(frame_half[1])


def box_overlaps_frame(cx: float, cy: float, ex: float, ey: float, frame_half: list[float]) -> bool:
    return (abs(float(cx)) - float(ex)) <= float(frame_half[0]) and (abs(float(cy)) - float(ey)) <= float(frame_half[1])


def validate_profiles(profiles_path: Path) -> tuple[list[str], list[str], dict[str, Any]]:
    errors: list[str] = []
    warnings: list[str] = []

    if not profiles_path.is_file():
        return [f"Profiles file not found: {profiles_path}"], warnings, {}

    try:
        data = json.loads(profiles_path.read_text(encoding="utf-8"))
    except Exception as exc:
        return [f"Invalid JSON in {profiles_path}: {exc}"], warnings, {}

    if not isinstance(data, dict):
        return ["Root JSON value must be an object"], warnings, {}

    # Load reference sources
    specs = json.loads(MAP_VFX_SPECS_PATH.read_text(encoding="utf-8"))
    art_boards = json.loads(ART_BOARD_PROFILES_PATH.read_text(encoding="utf-8"))
    specs_by_slug = {m["slug"]: m for m in specs["maps"]}
    art_boards_by_id = {b["id"]: b for b in art_boards["boards"]}

    valid_diorama_vfx = {
        entry["path"] for entry in specs.get("vfxAmbientCatalog", {}).values() if "path" in entry
    } | {
        entry["path"] for entry in specs.get("vfxBurstCatalog", {}).values() if "path" in entry
    }
    valid_vfx_paths = WEATHER_VFX_SYSTEMS | valid_diorama_vfx

    existing_inl_banks = parse_inl_banks(AUDIO_BANK_INLS)
    valid_audio_banks = WEATHER_AUDIO_BANKS | {
        b for b in existing_inl_banks if b.startswith(("AMB-", "DIO-"))
    }
    weather_inl_banks = parse_inl_banks([WEATHER_AUDIO_INL]) if WEATHER_AUDIO_INL.is_file() else set()
    if weather_inl_banks:
        missing_in_inl = sorted(WEATHER_AUDIO_BANKS - weather_inl_banks)
        if missing_in_inl:
            warnings.append(f"S08WeatherAudioBankData.inl present but missing banks: {missing_in_inl}")

    # 1. Schema & top-level structure
    if data.get("schema") != EXPECTED_SCHEMA:
        errors.append(f"schema mismatch: expected {EXPECTED_SCHEMA!r}, got {data.get('schema')!r}")

    for key in ("guardrails", "enclosureRules", "presets", "anomalies", "maps"):
        if not isinstance(data.get(key), dict):
            errors.append(f"Missing or non-object top-level key: {key!r}")

    if errors:
        return errors, warnings, {}

    presets: dict[str, Any] = data["presets"]
    anomalies: dict[str, Any] = data["anomalies"]
    enclosure_rules: dict[str, Any] = data["enclosureRules"]
    maps: dict[str, Any] = data["maps"]

    # 2. Enclosure rules check
    if set(enclosure_rules.keys()) != set(VALID_ENCLOSURES):
        errors.append(
            f"enclosureRules keys mismatch: expected {sorted(VALID_ENCLOSURES)}, got {sorted(enclosure_rules.keys())}"
        )
    else:
        for enc in ("indoor_windowed", "underground"):
            if enclosure_rules[enc].get("allowBoardCanopy") is not False:
                errors.append(f"enclosureRules.{enc}.allowBoardCanopy must be False")
        if enclosure_rules["underground"].get("allowPrecipitation") is not False:
            errors.append("enclosureRules.underground.allowPrecipitation must be False")
        if enclosure_rules["underground"].get("allowLightningFlash") is not False:
            errors.append("enclosureRules.underground.allowLightningFlash must be False")

    # Track coverage & maxima
    used_vfx: set[str] = set()
    used_banks: set[str] = set()
    max_canopy_alpha_seen = 0.0
    max_flash_peak_seen = 0.0
    max_flash_dur_seen = 0.0
    min_lightning_interval_seen = float("inf")

    def validate_audio_block(ctx: str, audio: Any, partial: bool = False) -> None:
        if not isinstance(audio, dict):
            errors.append(f"{ctx}.audio must be an object")
            return
        beds = audio.get("beds")
        if beds is not None or not partial:
            if not isinstance(beds, list) or not all(isinstance(b, str) and b for b in beds):
                errors.append(f"{ctx}.audio.beds must be a list of non-empty strings")
            else:
                for b in beds:
                    used_banks.add(b)
                    if b not in valid_audio_banks:
                        errors.append(f"{ctx}.audio.beds contains unknown bank ID: {b!r}")
        spots = audio.get("spots")
        if spots is not None or not partial:
            if not isinstance(spots, list):
                errors.append(f"{ctx}.audio.spots must be a list")
            else:
                for idx, spot in enumerate(spots):
                    if not isinstance(spot, dict):
                        errors.append(f"{ctx}.audio.spots[{idx}] must be an object")
                        continue
                    bid = spot.get("bankId")
                    if not isinstance(bid, str) or bid not in valid_audio_banks:
                        errors.append(f"{ctx}.audio.spots[{idx}].bankId invalid: {bid!r}")
                    else:
                        used_banks.add(bid)
                    min_s = spot.get("minS")
                    max_s = spot.get("maxS")
                    gain = spot.get("gainMul")
                    if not (is_num(min_s) and is_num(max_s) and float(min_s) > 0 and float(max_s) >= float(min_s)):
                        errors.append(f"{ctx}.audio.spots[{idx}] invalid minS/maxS: {min_s}/{max_s}")
                    if not (is_num(gain) and 0.0 < float(gain) <= 1.5):
                        errors.append(f"{ctx}.audio.spots[{idx}] invalid gainMul: {gain}")
        for field in ("thunderClose", "thunderDist"):
            val = audio.get(field)
            if val is None:
                if not partial:
                    errors.append(f"{ctx}.audio.{field} missing")
            elif not isinstance(val, str):
                errors.append(f"{ctx}.audio.{field} must be a string")
            elif val:
                used_banks.add(val)
                if val not in valid_audio_banks:
                    errors.append(f"{ctx}.audio.{field} unknown bank ID: {val!r}")
        if "baseAmbDuckDb" in audio or not partial:
            duck = audio.get("baseAmbDuckDb")
            if not (is_num(duck) and -6.0 <= float(duck) <= 0.0):
                errors.append(f"{ctx}.audio.baseAmbDuckDb out of range [-6.0, 0.0]: {duck!r}")

    def validate_state_block(ctx: str, block: Any) -> None:
        nonlocal max_canopy_alpha_seen, max_flash_peak_seen, max_flash_dur_seen, min_lightning_interval_seen
        if not isinstance(block, dict):
            errors.append(f"{ctx} must be an object")
            return
        for field in ("id", "labelRu", "labelEn", "subtitleRu", "subtitleEn"):
            if not isinstance(block.get(field), str):
                errors.append(f"{ctx}.{field} must be a string")
        blend_s = block.get("blendS")
        if not (is_num(blend_s) and 0.5 <= float(blend_s) <= 12.0):
            errors.append(f"{ctx}.blendS out of range [0.5, 12.0]: {blend_s!r}")

        # VFX
        vfx_list = block.get("vfx")
        if not isinstance(vfx_list, list):
            errors.append(f"{ctx}.vfx must be a list")
        else:
            for idx, entry in enumerate(vfx_list):
                vctx = f"{ctx}.vfx[{idx}]"
                if not isinstance(entry, dict):
                    errors.append(f"{vctx} must be an object")
                    continue
                sys_path = entry.get("system")
                if not isinstance(sys_path, str) or sys_path not in valid_vfx_paths:
                    errors.append(f"{vctx}.system invalid or unregistered path: {sys_path!r}")
                else:
                    used_vfx.add(sys_path)
                zone = entry.get("zone")
                if zone not in VALID_VFX_ZONES:
                    errors.append(f"{vctx}.zone invalid: {zone!r}")
                alpha = entry.get("canopyAlphaMax")
                share = entry.get("canopySpawnShare")
                if not (is_num(alpha) and 0.0 <= float(alpha) <= MAX_CANOPY_ALPHA):
                    errors.append(
                        f"{vctx}.canopyAlphaMax violates guardrail <= {MAX_CANOPY_ALPHA}: {alpha!r}"
                    )
                else:
                    max_canopy_alpha_seen = max(max_canopy_alpha_seen, float(alpha))
                    if sys_path in RAIN_VFX_SYSTEMS and float(alpha) > MAX_RAIN_CANOPY_ALPHA:
                        errors.append(
                            f"{vctx}.canopyAlphaMax for rain exceeds {MAX_RAIN_CANOPY_ALPHA}: {alpha!r}"
                        )
                if not (is_num(share) and 0.0 <= float(share) <= MAX_CANOPY_SPAWN_SHARE):
                    errors.append(
                        f"{vctx}.canopySpawnShare violates guardrail <= {MAX_CANOPY_SPAWN_SHARE}: {share!r}"
                    )
                if zone != "perimeter_and_canopy":
                    if is_num(alpha) and float(alpha) != 0.0:
                        errors.append(f"{vctx} non-canopy zone {zone!r} must have canopyAlphaMax == 0.0")
                    if is_num(share) and float(share) != 0.0:
                        errors.append(f"{vctx} non-canopy zone {zone!r} must have canopySpawnShare == 0.0")
                rm_mul = entry.get("reducedMotionSpawnMul")
                if not (is_num(rm_mul) and 0.0 <= float(rm_mul) <= 1.0):
                    errors.append(f"{vctx}.reducedMotionSpawnMul invalid: {rm_mul!r}")
                elif sys_path in LIGHTNING_ARC_SYSTEMS and float(rm_mul) != 0.0:
                    errors.append(f"{vctx} lightning arc system {sys_path} must have reducedMotionSpawnMul == 0.0")
                for safe_field in ("undergroundSafe", "bUndergroundSafe", "indoorWindowSafe", "bIndoorWindowSafe"):
                    if safe_field in entry and not isinstance(entry[safe_field], bool):
                        errors.append(f"{vctx}.{safe_field} must be bool")
                fb = entry.get("reducedMotionFallbackSystem", "")
                if not isinstance(fb, str) or (fb and fb not in valid_vfx_paths):
                    errors.append(f"{vctx}.reducedMotionFallbackSystem invalid: {fb!r}")
                if not is_vec(entry.get("windVec"), 3):
                    errors.append(f"{vctx}.windVec must be a 3-number array")
                if not is_vec(entry.get("color"), 3):
                    errors.append(f"{vctx}.color must be a 3-number array")
                if not (is_num(entry.get("spawnRateMul")) and float(entry["spawnRateMul"]) > 0.0):
                    errors.append(f"{vctx}.spawnRateMul must be > 0")
                if not (is_num(entry.get("perimeterAlpha")) and 0.0 < float(entry["perimeterAlpha"]) <= 1.0):
                    errors.append(f"{vctx}.perimeterAlpha must be in (0, 1]")
                if not (is_num(entry.get("scale")) and 0.1 <= float(entry["scale"]) <= 3.0):
                    errors.append(f"{vctx}.scale out of range [0.1, 3.0]")

        # conceptPaste
        cp = block.get("conceptPaste")
        if not isinstance(cp, dict):
            errors.append(f"{ctx}.conceptPaste must be an object")
        else:
            if not is_vec(cp.get("tint"), 3) or not all(0.5 <= float(c) <= 1.25 for c in cp["tint"]):
                errors.append(f"{ctx}.conceptPaste.tint invalid: {cp.get('tint')!r}")
            if not (is_num(cp.get("wetness")) and 0.0 <= float(cp["wetness"]) <= 1.0):
                errors.append(f"{ctx}.conceptPaste.wetness out of range [0, 1]: {cp.get('wetness')!r}")
            if not (is_num(cp.get("windMul")) and 0.0 <= float(cp["windMul"]) <= 2.5):
                errors.append(f"{ctx}.conceptPaste.windMul out of range [0, 2.5]: {cp.get('windMul')!r}")
            if not (is_num(cp.get("mistAdd")) and 0.0 <= float(cp["mistAdd"]) <= MAX_MIST_ADD):
                errors.append(f"{ctx}.conceptPaste.mistAdd exceeds {MAX_MIST_ADD}: {cp.get('mistAdd')!r}")
            if not (is_num(cp.get("mistPanMul")) and 0.0 <= float(cp["mistPanMul"]) <= 3.0):
                errors.append(f"{ctx}.conceptPaste.mistPanMul invalid: {cp.get('mistPanMul')!r}")
            if not is_vec(cp.get("mistTint"), 3):
                errors.append(f"{ctx}.conceptPaste.mistTint must be a 3-number array")

        # lighting
        lt = block.get("lighting")
        if not isinstance(lt, dict):
            errors.append(f"{ctx}.lighting must be an object")
        else:
            if not (is_num(lt.get("dirIntensityMul")) and 0.65 <= float(lt["dirIntensityMul"]) <= 1.10):
                errors.append(f"{ctx}.lighting.dirIntensityMul out of range [0.65, 1.10]: {lt.get('dirIntensityMul')!r}")
            if not (is_num(lt.get("skyIntensityMul")) and 0.70 <= float(lt["skyIntensityMul"]) <= 1.25):
                errors.append(f"{ctx}.lighting.skyIntensityMul out of range [0.70, 1.25]: {lt.get('skyIntensityMul')!r}")
            for vec_field in ("dirTint", "skyTint", "fogTint", "mapNightTint"):
                if not is_vec(lt.get(vec_field), 3):
                    errors.append(f"{ctx}.lighting.{vec_field} must be a 3-number array")
            if not (is_num(lt.get("fogDensityMul")) and 0.5 <= float(lt["fogDensityMul"]) <= 2.5):
                errors.append(f"{ctx}.lighting.fogDensityMul out of range [0.5, 2.5]: {lt.get('fogDensityMul')!r}")
            if not (is_num(lt.get("fogStartDistanceMinUU")) and float(lt["fogStartDistanceMinUU"]) >= MIN_FOG_START_DISTANCE_UU):
                errors.append(
                    f"{ctx}.lighting.fogStartDistanceMinUU must be >= {MIN_FOG_START_DISTANCE_UU}: {lt.get('fogStartDistanceMinUU')!r}"
                )
            if not (is_num(lt.get("lanternFlickerMul")) and 0.5 <= float(lt["lanternFlickerMul"]) <= 2.0):
                errors.append(f"{ctx}.lighting.lanternFlickerMul out of range [0.5, 2.0]: {lt.get('lanternFlickerMul')!r}")
            if not (is_num(lt.get("mapNightEVDelta")) and MIN_MAP_NIGHT_EV_DELTA <= float(lt["mapNightEVDelta"]) <= MAX_MAP_NIGHT_EV_DELTA):
                errors.append(
                    f"{ctx}.lighting.mapNightEVDelta out of range [{MIN_MAP_NIGHT_EV_DELTA}, {MAX_MAP_NIGHT_EV_DELTA}]: {lt.get('mapNightEVDelta')!r}"
                )
            if not (is_num(lt.get("mapNightTintBlend")) and 0.0 <= float(lt["mapNightTintBlend"]) <= MAX_MAP_NIGHT_TINT_BLEND):
                errors.append(
                    f"{ctx}.lighting.mapNightTintBlend exceeds {MAX_MAP_NIGHT_TINT_BLEND}: {lt.get('mapNightTintBlend')!r}"
                )

        # lightning
        ln = block.get("lightning")
        if not isinstance(ln, dict):
            errors.append(f"{ctx}.lightning must be an object")
        else:
            enabled = ln.get("enabled")
            if not isinstance(enabled, bool):
                errors.append(f"{ctx}.lightning.enabled must be bool")
            min_i = ln.get("minIntervalS")
            max_i = ln.get("maxIntervalS")
            peak = ln.get("flashPeak")
            dur = ln.get("flashDurationS")
            sky_pulse = ln.get("skyPulseMul")
            arc_sys = ln.get("arcSystem", "")
            arc_chance = ln.get("arcChance")
            dist_range = ln.get("distKmRange")
            close_km = ln.get("closeThresholdKm")

            if not (is_num(min_i) and float(min_i) >= MIN_LIGHTNING_INTERVAL_S):
                errors.append(f"{ctx}.lightning.minIntervalS violates >= {MIN_LIGHTNING_INTERVAL_S}: {min_i!r}")
            else:
                min_lightning_interval_seen = min(min_lightning_interval_seen, float(min_i))
            if not (is_num(max_i) and is_num(min_i) and float(max_i) >= float(min_i)):
                errors.append(f"{ctx}.lightning.maxIntervalS must be >= minIntervalS: {min_i}/{max_i}")
            if not (is_num(peak) and 0.0 <= float(peak) <= MAX_FLASH_PEAK):
                errors.append(f"{ctx}.lightning.flashPeak violates <= {MAX_FLASH_PEAK}: {peak!r}")
            else:
                max_flash_peak_seen = max(max_flash_peak_seen, float(peak))
            if not (is_num(dur) and 0.0 <= float(dur) <= MAX_FLASH_DURATION_S):
                errors.append(f"{ctx}.lightning.flashDurationS violates <= {MAX_FLASH_DURATION_S}: {dur!r}")
            else:
                max_flash_dur_seen = max(max_flash_dur_seen, float(dur))
            if not (is_num(sky_pulse) and 1.0 <= float(sky_pulse) <= 1.6):
                errors.append(f"{ctx}.lightning.skyPulseMul out of range [1.0, 1.6]: {sky_pulse!r}")
            if not isinstance(arc_sys, str) or (arc_sys and arc_sys not in valid_vfx_paths):
                errors.append(f"{ctx}.lightning.arcSystem invalid: {arc_sys!r}")
            elif arc_sys:
                used_vfx.add(arc_sys)
            if "arcColor" in ln and not (is_vec(ln.get("arcColor"), 3) or is_vec(ln.get("arcColor"), 4)):
                errors.append(f"{ctx}.lightning.arcColor must be a 3- or 4-number array")
            if not (is_num(arc_chance) and 0.0 <= float(arc_chance) <= 1.0):
                errors.append(f"{ctx}.lightning.arcChance out of range [0, 1]: {arc_chance!r}")
            if not (is_vec(dist_range, 2) and 0.10 <= float(dist_range[0]) < float(dist_range[1]) <= 1.50):
                errors.append(f"{ctx}.lightning.distKmRange invalid: {dist_range!r}")
            if not (is_num(close_km) and is_vec(dist_range, 2) and float(dist_range[0]) <= float(close_km) <= float(dist_range[1])):
                errors.append(f"{ctx}.lightning.closeThresholdKm invalid: {close_km!r}")

            if enabled is False:
                if is_num(peak) and float(peak) != 0.0:
                    errors.append(f"{ctx}.lightning disabled but flashPeak != 0.0 ({peak})")
                if is_num(dur) and float(dur) != 0.0:
                    errors.append(f"{ctx}.lightning disabled but flashDurationS != 0.0 ({dur})")
                if is_num(sky_pulse) and float(sky_pulse) != 1.0:
                    errors.append(f"{ctx}.lightning disabled but skyPulseMul != 1.0 ({sky_pulse})")
            elif enabled is True:
                if not (is_num(peak) and float(peak) > 0.0):
                    errors.append(f"{ctx}.lightning enabled but flashPeak <= 0.0")
                if not (is_num(dur) and float(dur) > 0.0):
                    errors.append(f"{ctx}.lightning enabled but flashDurationS <= 0.0")

        # audio
        validate_audio_block(ctx, block.get("audio"), partial=False)

    # 3. Validate 8 presets
    if set(presets.keys()) != set(EXPECTED_PRESETS):
        errors.append(
            f"presets keys mismatch: missing={sorted(set(EXPECTED_PRESETS) - set(presets))}, "
            f"extra={sorted(set(presets) - set(EXPECTED_PRESETS))}"
        )
    for pid, preset in presets.items():
        validate_state_block(f"presets.{pid}", preset)
        if isinstance(preset, dict) and preset.get("id") != pid:
            errors.append(f"presets.{pid}.id ({preset.get('id')!r}) != key {pid!r}")
        if isinstance(preset, dict) and not isinstance(preset.get("isPrecipitation"), bool):
            errors.append(f"presets.{pid}.isPrecipitation must be bool")

    # Strict identity check on clear
    if "clear" in presets and isinstance(presets["clear"], dict):
        cl = presets["clear"]
        if cl.get("vfx") != []:
            errors.append("presets.clear.vfx must be empty []")
        cp = cl.get("conceptPaste", {})
        if cp.get("tint") != [1.0, 1.0, 1.0] or cp.get("wetness") != 0.0 or cp.get("windMul") != 1.0 or cp.get("mistAdd") != 0.0:
            errors.append("presets.clear.conceptPaste must be strict identity")
        lt = cl.get("lighting", {})
        if (
            lt.get("dirIntensityMul") != 1.0
            or lt.get("skyIntensityMul") != 1.0
            or lt.get("fogDensityMul") != 1.0
            or lt.get("lanternFlickerMul") != 1.0
            or lt.get("mapNightEVDelta") != 0.0
            or lt.get("mapNightTintBlend") != 0.0
        ):
            errors.append("presets.clear.lighting must be strict identity")
        if cl.get("lightning", {}).get("enabled") is not False:
            errors.append("presets.clear.lightning.enabled must be False")
        if cl.get("audio", {}).get("beds") != [] or cl.get("audio", {}).get("baseAmbDuckDb") != 0.0:
            errors.append("presets.clear.audio must have empty beds and 0.0 baseAmbDuckDb")

    # 4. Validate 5 anomalies
    if set(anomalies.keys()) != set(EXPECTED_ANOMALIES):
        errors.append(
            f"anomalies keys mismatch: missing={sorted(set(EXPECTED_ANOMALIES) - set(anomalies))}, "
            f"extra={sorted(set(anomalies) - set(EXPECTED_ANOMALIES))}"
        )
    for aid, anomaly in anomalies.items():
        validate_state_block(f"anomalies.{aid}", anomaly)
        if isinstance(anomaly, dict) and anomaly.get("id") != aid:
            errors.append(f"anomalies.{aid}.id ({anomaly.get('id')!r}) != key {aid!r}")

    # 5. Validate all 29 maps
    expected_slugs = set(specs_by_slug.keys())
    actual_slugs = set(maps.keys())
    if len(expected_slugs) != 29:
        errors.append(f"Reference map-vfx-specs.json expected 29 maps, got {len(expected_slugs)}")
    if actual_slugs != expected_slugs:
        errors.append(
            f"maps coverage mismatch (got {len(actual_slugs)}/29): "
            f"missing={sorted(expected_slugs - actual_slugs)}, extra={sorted(actual_slugs - expected_slugs)}"
        )

    enclosure_counts: Counter[str] = Counter()
    anomaly_usage: Counter[str] = Counter()
    default_preset_counts: Counter[str] = Counter()

    for slug, m in maps.items():
        mctx = f"maps.{slug}"
        if not isinstance(m, dict):
            errors.append(f"{mctx} must be an object")
            continue
        if m.get("slug") != slug:
            errors.append(f"{mctx}.slug ({m.get('slug')!r}) != key {slug!r}")

        ref_spec = specs_by_slug.get(slug)
        if ref_spec:
            pid = m.get("profileId")
            if pid != ref_spec.get("profileId"):
                errors.append(f"{mctx}.profileId {pid!r} != map-vfx-specs.json {ref_spec.get('profileId')!r}")
            if pid not in art_boards_by_id:
                errors.append(f"{mctx}.profileId {pid!r} not found in S08ArtBoardProfiles.json")
            else:
                art_mode = art_boards_by_id[pid].get("conceptPaste", {}).get("mode")
                if m.get("mode") != art_mode or m.get("mode") != ref_spec.get("mode"):
                    errors.append(
                        f"{mctx}.mode {m.get('mode')!r} != art/spec mode ({art_mode!r} / {ref_spec.get('mode')!r})"
                    )
            if m.get("frameHalf") != ref_spec.get("frameHalf"):
                errors.append(f"{mctx}.frameHalf {m.get('frameHalf')!r} != spec {ref_spec.get('frameHalf')!r}")
            if slug in AUTHORED_EXTRA_WATER_MAPS:
                if m.get("hasWater") is not True:
                    errors.append(f"{mctx} is in AUTHORED_EXTRA_WATER_MAPS and must have hasWater=True")
            elif slug in AUTHORED_FROZEN_NO_WATER_MAPS:
                if m.get("hasWater") is not False:
                    errors.append(f"{mctx} is in AUTHORED_FROZEN_NO_WATER_MAPS and must have hasWater=False")
            else:
                if m.get("waterMode") != ref_spec.get("waterMode"):
                    errors.append(f"{mctx}.waterMode {m.get('waterMode')!r} != spec {ref_spec.get('waterMode')!r}")
                expected_has_water = ref_spec.get("waterMode") != "none"
                if m.get("hasWater") is not expected_has_water:
                    errors.append(f"{mctx}.hasWater {m.get('hasWater')!r} != expected {expected_has_water!r}")
            if m.get("windAllowed") != ref_spec.get("windAllowed"):
                errors.append(f"{mctx}.windAllowed {m.get('windAllowed')!r} != spec {ref_spec.get('windAllowed')!r}")

        frame_half = m.get("frameHalf")
        if not (is_vec(frame_half, 2) and float(frame_half[0]) > 0 and float(frame_half[1]) > 0):
            errors.append(f"{mctx}.frameHalf invalid: {frame_half!r}")
            frame_half = [469.7, 312.7]

        # Allowed & weights
        allowed = m.get("allowed")
        weights = m.get("weights")
        default_preset = m.get("defaultPreset")
        if not isinstance(allowed, list) or not allowed:
            errors.append(f"{mctx}.allowed must be a non-empty list")
            allowed = []
        else:
            if len(set(allowed)) != len(allowed):
                errors.append(f"{mctx}.allowed contains duplicate presets: {allowed}")
            for p in allowed:
                if p not in presets:
                    errors.append(f"{mctx}.allowed contains unknown preset: {p!r}")
            if default_preset not in allowed:
                errors.append(f"{mctx}.defaultPreset {default_preset!r} not in allowed {allowed}")
            else:
                default_preset_counts[default_preset] += 1

        if not isinstance(weights, list) or len(weights) != len(allowed):
            errors.append(f"{mctx}.weights length mismatch with allowed ({len(weights) if isinstance(weights, list) else 'non-list'} vs {len(allowed)})")
        else:
            if not all(is_num(w) and float(w) > 0.0 for w in weights):
                errors.append(f"{mctx}.weights must all be positive numbers: {weights}")
            else:
                wsum = sum(float(w) for w in weights)
                if abs(wsum - 1.0) > 1e-6:
                    errors.append(f"{mctx}.weights must sum to 1.0, got {wsum:.8f}")

        # Anomaly variant consistency
        anom_var = m.get("anomalyVariant")
        if not isinstance(anom_var, str):
            errors.append(f"{mctx}.anomalyVariant must be a string")
        elif "anomaly" in allowed:
            if anom_var not in anomalies:
                errors.append(f"{mctx} allows 'anomaly' but anomalyVariant is invalid: {anom_var!r}")
            else:
                anomaly_usage[anom_var] += 1
        elif anom_var != "":
            errors.append(f"{mctx} does not allow 'anomaly' but anomalyVariant is non-empty: {anom_var!r}")

        # Enclosure guardrails
        enc = m.get("enclosure")
        if enc not in VALID_ENCLOSURES:
            errors.append(f"{mctx}.enclosure invalid: {enc!r}")
        else:
            enclosure_counts[enc] += 1

        allow_canopy = m.get("allowBoardCanopy")
        allow_precip = m.get("allowPrecipitation")
        allow_flash = m.get("allowLightningFlash")
        flash_scale = m.get("lightningFlashScale")
        tint_scale = m.get("conceptTintScale")
        lpf_enabled = m.get("lpfEnabled")
        lpf_hz = m.get("lpfCutoffHz")
        win_slots = m.get("windowSlots")
        water_bounds = m.get("waterBounds")

        if not isinstance(allow_canopy, bool):
            errors.append(f"{mctx}.allowBoardCanopy must be bool")
        if not isinstance(allow_precip, bool):
            errors.append(f"{mctx}.allowPrecipitation must be bool")
        if not isinstance(allow_flash, bool):
            errors.append(f"{mctx}.allowLightningFlash must be bool")
        if not (is_num(flash_scale) and 0.0 <= float(flash_scale) <= 1.0):
            errors.append(f"{mctx}.lightningFlashScale out of range [0, 1]: {flash_scale!r}")
        if not (is_num(tint_scale) and 0.25 <= float(tint_scale) <= 1.0):
            errors.append(f"{mctx}.conceptTintScale out of range [0.25, 1.0]: {tint_scale!r}")
        if not isinstance(lpf_enabled, bool):
            errors.append(f"{mctx}.lpfEnabled must be bool")
        if not (is_num(lpf_hz) and 0.0 <= float(lpf_hz) <= 20000.0):
            errors.append(f"{mctx}.lpfCutoffHz invalid: {lpf_hz!r}")
        if not isinstance(win_slots, list):
            errors.append(f"{mctx}.windowSlots must be a list")
            win_slots = []
        if not isinstance(water_bounds, list):
            errors.append(f"{mctx}.waterBounds must be a list")
            water_bounds = []

        if enc == "outdoor":
            if lpf_enabled is not False or float(lpf_hz) != 0.0:
                errors.append(f"{mctx} (outdoor) must have lpfEnabled=False and lpfCutoffHz=0.0")
            if win_slots:
                errors.append(f"{mctx} (outdoor) should have empty windowSlots")
        elif enc == "semi_open":
            if lpf_enabled is not True or not (2400.0 <= float(lpf_hz) <= 5000.0):
                errors.append(f"{mctx} (semi_open) must have lpfEnabled=True and lpfCutoffHz in [2400, 5000]")
            if win_slots:
                errors.append(f"{mctx} (semi_open) should have empty windowSlots")
        elif enc == "indoor_windowed":
            if allow_canopy is not False:
                errors.append(f"{mctx} (indoor_windowed) MUST NOT allow board-canopy precipitation (allowBoardCanopy must be False)")
            if lpf_enabled is not True or not (1100.0 <= float(lpf_hz) <= 1600.0):
                errors.append(f"{mctx} (indoor_windowed) must have lpfEnabled=True and lpfCutoffHz in [1100, 1600], got {lpf_hz}")
            if is_num(flash_scale) and float(flash_scale) > 0.50:
                errors.append(f"{mctx} (indoor_windowed) lightningFlashScale must be <= 0.50, got {flash_scale}")
            if not (1 <= len(win_slots) <= 6):
                errors.append(f"{mctx} (indoor_windowed) must define 1..6 exterior windowSlots, got {len(win_slots)}")
            for widx, slot in enumerate(win_slots):
                sctx = f"{mctx}.windowSlots[{widx}]"
                if not isinstance(slot, dict):
                    errors.append(f"{sctx} must be an object")
                    continue
                if not isinstance(slot.get("id"), str) or not slot["id"]:
                    errors.append(f"{sctx}.id must be a non-empty string")
                loc = slot.get("loc")
                ext = slot.get("extent")
                facing = slot.get("facing")
                if not is_vec(loc, 3):
                    errors.append(f"{sctx}.loc must be a 3-number array")
                elif not is_outside_frame(loc[:2], frame_half):
                    errors.append(
                        f"{sctx}.loc {loc[:2]} sits INSIDE board frameHalf {frame_half} (board-canopy leak!)"
                    )
                if not (is_vec(ext, 3) and all(float(v) > 0.0 for v in ext)):
                    errors.append(f"{sctx}.extent must be a 3-positive-number array")
                elif is_vec(loc, 3) and box_overlaps_frame(loc[0], loc[1], ext[0], ext[1], frame_half):
                    errors.append(
                        f"{sctx} box ({loc[:2]} +/- {ext[:2]}) overlaps board frameHalf {frame_half}"
                    )
                if facing not in VALID_FACINGS:
                    errors.append(f"{sctx}.facing invalid: {facing!r}")
            if "anomaly" in allowed and anom_var in anomalies:
                anom_vfx = anomalies[anom_var].get("vfx", [])
                if not any(
                    isinstance(l, dict) and (l.get("indoorWindowSafe") is True or l.get("bIndoorWindowSafe") is True)
                    for l in anom_vfx
                ):
                    errors.append(
                        f"{mctx} (indoor_windowed) allows anomaly '{anom_var}' but anomaly has no indoorWindowSafe VFX layer"
                    )
        elif enc == "underground":
            if allow_canopy is not False:
                errors.append(f"{mctx} (underground) MUST NOT allow board-canopy precipitation (allowBoardCanopy must be False)")
            if allow_precip is not False:
                errors.append(f"{mctx} (underground) MUST NOT allow precipitation (allowPrecipitation must be False)")
            if allow_flash is not False or (is_num(flash_scale) and float(flash_scale) != 0.0):
                errors.append(f"{mctx} (underground) must have allowLightningFlash=False and lightningFlashScale=0.0")
            if lpf_enabled is not True or not (900.0 <= float(lpf_hz) <= 1300.0):
                errors.append(f"{mctx} (underground) must have lpfEnabled=True and lpfCutoffHz in [900, 1300], got {lpf_hz}")
            if win_slots:
                errors.append(f"{mctx} (underground) must have empty windowSlots")
            bad_presets = sorted(set(allowed) & UNDERGROUND_FORBIDDEN_PRESETS)
            if bad_presets:
                errors.append(f"{mctx} (underground) forbids precipitation presets {bad_presets}")

        # Water bounds check
        if m.get("hasWater"):
            if not water_bounds:
                errors.append(f"{mctx} hasWater=True but waterBounds is empty")
            for bidx, wb in enumerate(water_bounds):
                bctx = f"{mctx}.waterBounds[{bidx}]"
                if not isinstance(wb, dict):
                    errors.append(f"{bctx} must be an object")
                    continue
                center = wb.get("center")
                extent = wb.get("extent")
                if not is_vec(center, 3):
                    errors.append(f"{bctx}.center must be a 3-number array")
                elif not is_outside_frame(center[:2], frame_half):
                    errors.append(f"{bctx}.center {center[:2]} sits inside board frameHalf {frame_half}")
                if not (is_vec(extent, 2) and all(float(v) > 0.0 for v in extent)):
                    errors.append(f"{bctx}.extent must be a 2-positive-number array")
                elif is_vec(center, 3) and box_overlaps_frame(center[0], center[1], extent[0], extent[1], frame_half):
                    errors.append(
                        f"{bctx} box ({center[:2]} +/- {extent}) overlaps board frameHalf {frame_half}"
                    )
        else:
            if water_bounds:
                errors.append(f"{mctx} hasWater=False but waterBounds is non-empty")

        # Optional spatial masks, wind & biome overrides
        if "precipEdges" in m:
            pe = m["precipEdges"]
            if not isinstance(pe, list) or not all(isinstance(e, str) and e in VALID_PRECIP_EDGES for e in pe):
                errors.append(f"{mctx}.precipEdges invalid: {pe!r}")
            elif len(set(e.lower() for e in pe)) != len(pe):
                errors.append(f"{mctx}.precipEdges contains duplicates: {pe!r}")
        if "canopyMaxX" in m:
            if not (is_num(m["canopyMaxX"]) and -float(frame_half[0]) <= float(m["canopyMaxX"]) <= float(frame_half[0])):
                errors.append(f"{mctx}.canopyMaxX out of range [-{frame_half[0]}, {frame_half[0]}]: {m['canopyMaxX']!r}")
        if "canopyCenter" in m:
            cc = m["canopyCenter"]
            if not (is_vec(cc, 2) and abs(float(cc[0])) <= float(frame_half[0]) and abs(float(cc[1])) <= float(frame_half[1])):
                errors.append(f"{mctx}.canopyCenter invalid or outside frameHalf: {cc!r}")
        if "canopyHalf" in m:
            ch = m["canopyHalf"]
            if not (is_vec(ch, 2) and 0.0 < float(ch[0]) <= float(frame_half[0]) and 0.0 < float(ch[1]) <= float(frame_half[1])):
                errors.append(f"{mctx}.canopyHalf invalid or exceeds frameHalf: {ch!r}")
        if "windDirOverride" in m:
            wdo = m["windDirOverride"]
            if not (is_vec(wdo, 3) and all(abs(float(v)) <= 5.0 for v in wdo) and any(abs(float(v)) > 0.0 for v in wdo)):
                errors.append(f"{mctx}.windDirOverride invalid: {wdo!r}")
        if "windDebrisSystem" in m:
            wds = m["windDebrisSystem"]
            if not isinstance(wds, str) or wds not in valid_vfx_paths:
                errors.append(f"{mctx}.windDebrisSystem invalid or unregistered path: {wds!r}")
            else:
                used_vfx.add(wds)
        if "suppressBaseThunder" in m and not isinstance(m["suppressBaseThunder"], bool):
            errors.append(f"{mctx}.suppressBaseThunder must be bool")

        # Thematic regression checks
        if slug == "point-pleasant" and anom_var != "mothman_crimson":
            errors.append(f"{mctx}.anomalyVariant must be 'mothman_crimson', got {anom_var!r}")
        if slug in ("streets-of-novigrad", "venice"):
            for pk, ov in (m.get("audioOverrides") or {}).items():
                if isinstance(ov, dict):
                    for sp in ov.get("spots", []):
                        if isinstance(sp, dict) and sp.get("bankId") == "AMB-SOHO-FOGHORN":
                            errors.append(f"{mctx}.audioOverrides.{pk} contains anachronistic AMB-SOHO-FOGHORN")

        # Debris color
        if not is_vec(m.get("debrisColor"), 3):
            errors.append(f"{mctx}.debrisColor must be a 3-number array")

        # Audio overrides
        overrides = m.get("audioOverrides", {})
        if not isinstance(overrides, dict):
            errors.append(f"{mctx}.audioOverrides must be an object")
        else:
            for preset_key, audio_ov in overrides.items():
                if preset_key not in presets:
                    errors.append(f"{mctx}.audioOverrides references unknown preset {preset_key!r}")
                validate_audio_block(f"{mctx}.audioOverrides.{preset_key}", audio_ov, partial=True)

    # 6. Verify all 8 NS_Weather_* systems and all 22 WTH-* banks are exercised
    unused_weather_vfx = sorted(WEATHER_VFX_SYSTEMS - used_vfx)
    if unused_weather_vfx:
        errors.append(f"Unused NS_Weather_* systems (must all be referenced): {unused_weather_vfx}")

    unused_wth_banks = sorted(WEATHER_AUDIO_BANKS - used_banks)
    if unused_wth_banks:
        errors.append(f"Unused WTH-* audio banks (must all be referenced): {unused_wth_banks}")

    summary = {
        "schema": data.get("schema"),
        "presetsCount": len(presets),
        "anomaliesCount": len(anomalies),
        "mapsCount": len(maps),
        "enclosures": dict(enclosure_counts),
        "defaultPresets": dict(default_preset_counts),
        "anomalyUsage": dict(anomaly_usage),
        "weatherVfxUsed": len(used_vfx & WEATHER_VFX_SYSTEMS),
        "dioramaVfxUsed": len(used_vfx - WEATHER_VFX_SYSTEMS),
        "wthBanksUsed": len(used_banks & WEATHER_AUDIO_BANKS),
        "existingBanksUsed": len(used_banks - WEATHER_AUDIO_BANKS),
        "guardrailsMeasured": {
            "maxCanopyAlpha": round(max_canopy_alpha_seen, 4),
            "maxFlashPeak": round(max_flash_peak_seen, 4),
            "maxFlashDurationS": round(max_flash_dur_seen, 4),
            "minLightningIntervalS": round(min_lightning_interval_seen, 4),
        },
        "weatherInlChecked": WEATHER_AUDIO_INL.is_file(),
        "errorsCount": len(errors),
        "warningsCount": len(warnings),
    }
    return errors, warnings, summary


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate S08WeatherProfiles.json")
    parser.add_argument("--profiles", type=Path, default=DEFAULT_PROFILES_PATH, help="Path to S08WeatherProfiles.json")
    parser.add_argument("--json", action="store_true", help="Print machine-readable JSON result")
    args = parser.parse_args()

    errors, warnings, summary = validate_profiles(args.profiles)

    if args.json:
        print(json.dumps({"ok": len(errors) == 0, "summary": summary, "warnings": warnings, "errors": errors}, indent=2))
    else:
        status = "PASS" if not errors else "FAIL"
        print(f"S08WeatherProfiles validation: {status} ({len(errors)} errors, {len(warnings)} warnings)")
        if summary:
            print(
                f"  schema={summary['schema']} | presets={summary['presetsCount']}/{len(EXPECTED_PRESETS)} | "
                f"anomalies={summary['anomaliesCount']}/{len(EXPECTED_ANOMALIES)} | maps={summary['mapsCount']}/29"
            )
            print(f"  enclosures={summary['enclosures']}")
            print(
                f"  VFX: {summary['weatherVfxUsed']}/{len(WEATHER_VFX_SYSTEMS)} NS_Weather_* + {summary['dioramaVfxUsed']} NS_Diorama_* | "
                f"Audio: {summary['wthBanksUsed']}/{len(WEATHER_AUDIO_BANKS)} WTH-* + {summary['existingBanksUsed']} AMB/DIO"
            )
            gm = summary["guardrailsMeasured"]
            print(
                f"  guardrails: maxCanopyAlpha={gm['maxCanopyAlpha']} (<=0.25), "
                f"maxFlashPeak={gm['maxFlashPeak']} (<=0.35), "
                f"maxFlashDurationS={gm['maxFlashDurationS']} (<=0.18), "
                f"minLightningIntervalS={gm['minLightningIntervalS']} (>=12.0)"
            )
        for w in warnings:
            print(f"  WARN: {w}")
        for e in errors:
            print(f"  ERROR: {e}")

    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main())
