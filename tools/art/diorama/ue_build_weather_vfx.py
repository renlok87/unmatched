"""Unmatched Weather Visual Pipeline Builder (UE 5.9, Phase W0/W1/Round-2 AAA Polish).

Extracts reusable textures from local packs (without pulling 114-asset packs into the pak),
generates crisp deterministic procedural RGBA sprite textures, builds clean weather sprite
materials honoring ParticleColor.RGB & ParticleColor.A (including flat XY water-plane ripples
with animated radial expansion), and builds + audits all 12 deterministic CPU Niagara weather
systems under /Game/EnvKit/FX/Weather/:

  1.  /Game/EnvKit/FX/Weather/NS_Weather_RainLight
  2.  /Game/EnvKit/FX/Weather/NS_Weather_RainHeavy
  3.  /Game/EnvKit/FX/Weather/NS_Weather_RainRipples
  4.  /Game/EnvKit/FX/Weather/NS_Weather_SnowGentle
  5.  /Game/EnvKit/FX/Weather/NS_Weather_Blizzard
  6.  /Game/EnvKit/FX/Weather/NS_Weather_FogDrifts
  7.  /Game/EnvKit/FX/Weather/NS_Weather_WindDebris
  8.  /Game/EnvKit/FX/Weather/NS_Weather_WindWisps
  9.  /Game/EnvKit/FX/Weather/NS_Weather_AuroraVeil
  10. /Game/EnvKit/FX/Weather/NS_Weather_IonCrackles
  11. /Game/EnvKit/FX/Weather/NS_Weather_LightningArc
  12. /Game/EnvKit/FX/Weather/NS_Weather_IonArc

Modes:
  1. Plain Python offline validation & procedural PNG preview:
       python -B tools/art/diorama/ue_build_weather_vfx.py --check [--gen-textures]
  2. Plain Python locked UE 5.9 runner (acquires C:\\tmp\\unmatched-ue-cmd.lock):
       python -B tools/art/diorama/ue_build_weather_vfx.py --run-ue [--force] [--only NS_...]
  3. Direct UnrealEditor-Cmd execution (-run=pythonscript):
       UnrealEditor-Cmd.exe unreal/Unmatched/Unmatched.uproject -run=pythonscript
           -script="tools/art/diorama/ue_build_weather_vfx.py [--force] [--only ...]"
           -unattended -nosplash -AllowCommandletRendering -nosound -nop4

Hard invariants enforced & audited on ALL 12 Niagara systems:
  - SimTarget = CPUSim (zero GPU sims, zero legacy Cascade P_*)
  - System + Emitter bDeterminism = True, fixed CRC32 RandomSeed, WarmupTime = 0.0
  - disableLightRenderers = True & disableComponentRenderers = True (0 dynamic lights)
  - effect_type = /Game/S08/FX/EffectTypes/NET_UM_Board
  - fixed_bounds = [-950, -700, -120] .. [+950, +700, +650] UU (covers T2 & T2-LG boards)
  - Explicit verified SpriteFacingMode (FACE_CAMERA for rain/snow/blizzard/fog/wisps/aurora/ion;
    CUSTOM_FACING_VECTOR + flat XY WPO shader lock for NS_Weather_RainRipples)
  - Sprite materials honoring ParticleColor.RGB & ParticleColor.A with zero quad borders
  - Full DescribeNiagaraSystem audit + M_ConceptPaste Graph 5 check -> docs/art-pipeline/weather-vfx-report.json
"""
from __future__ import annotations

import argparse
import ctypes
import hashlib
import json
import math
import os
import struct
import subprocess
import sys
import time
import traceback
import zlib
from pathlib import Path

try:
    import unreal as u  # type: ignore
except ImportError:
    u = None

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
CONTENT = REPO / "unreal/Unmatched/Content"
DEFAULT_REPORT = REPO / "docs/art-pipeline/weather-vfx-report.json"
TEX_WORK_DIR = Path(r"C:\tmp\weather-vfx-tex")
LOCK_PATH = Path(r"C:\tmp\unmatched-ue-cmd.lock")
UE_CMD = Path(r"C:\Program Files\Epic Games\UE_5.9\Engine\Binaries\Win64\UnrealEditor-Cmd.exe")
DEFAULT_UPROJECT = REPO / "unreal/Unmatched/Unmatched.uproject"

TOOL_VERSION = "2"
WEATHER_ROOT = "/Game/EnvKit/FX/Weather"
TEXTURES_ROOT = f"{WEATHER_ROOT}/Textures"
DIORAMA_ROOT = "/Game/EnvKit/FX/Diorama"
EFFECT_TYPE_PATH = "/Game/S08/FX/EffectTypes/NET_UM_Board"
CONCEPT_MAT_PATH = "/Game/EnvMaps/ConceptPaste/M_ConceptPaste"
CONCEPT_ANIM_MI_PATH = "/Game/EnvMaps/ConceptPaste/MI_ConceptPaste_Anim"
CONCEPT_GRAPH_TAG = "EnvMapsGraphVersion"
EXPECTED_CONCEPT_GRAPH = "5"

FIXED_BOUNDS_MIN = (-950.0, -700.0, -120.0)
FIXED_BOUNDS_MAX = (950.0, 700.0, 650.0)

SHA_TAG = "WeatherVfxSpecSha256"
DONOR_TAG = "WeatherVfxDonor"

# Pristine donors (never modified in-place; always duplicated under /Game/EnvKit/FX/Weather/)
DONOR_CHERRY_PETALS = "/Game/EnvKit/FX/NS_Env_CherryPetals"
DONOR_DIR_BURST = "/Niagara/DefaultAssets/Templates/Systems/DirectionalBurst"

# Shared diorama particle master materials (honoring ParticleColor.RGB & ParticleColor.A)
M_DIORAMA_TRANSLUCENT = f"{DIORAMA_ROOT}/M_Diorama_Particle_Translucent"
M_DIORAMA_ADDITIVE = f"{DIORAMA_ROOT}/M_Diorama_Particle_Additive"
# Dedicated radial-masked translucent cloud master for tileable RGB T_Clouds (zero quad edge)
M_WEATHER_CLOUD_TRANSLUCENT = f"{WEATHER_ROOT}/M_Weather_Cloud_Translucent"
# Dedicated horizontal XY water-plane ripple master (flat WPO lock to ObjectPositionWS.z + smooth expansion)
M_WEATHER_RAIN_RIPPLE_FLAT = f"{WEATHER_ROOT}/M_Weather_RainRipple_Flat"

# Pack textures extracted into /Game/EnvKit/FX/Weather/Textures/ (so /Game/EnvKit cooks them
# cleanly without pulling the 114-asset Particles_Wind_Control_System or 106-asset WaterMaterials packs)
PACK_TEXTURE_COPIES: list[dict] = [
    {
        "src": "/Game/Particles_Wind_Control_System/Textures/T_Clouds",
        "dst": f"{TEXTURES_ROOT}/T_Clouds",
        "wrap": True,
        "role": "Tileable organic cloud noise for radial-masked NS_Weather_FogDrifts",
    },
    {
        "src": "/Game/Particles_Wind_Control_System/Textures/T_Leaf_Birch_B",
        "dst": f"{TEXTURES_ROOT}/T_Leaf_Birch_B",
        "wrap": False,
        "role": "Crisp RGBA birch leaf cutout for NS_Weather_WindDebris (tints cleanly via ParticleColor)",
    },
    {
        "src": "/Game/Particles_Wind_Control_System/Textures/T_Leaf_Cherry_B",
        "dst": f"{TEXTURES_ROOT}/T_Leaf_Cherry_B",
        "wrap": False,
        "role": "Crisp RGBA cherry leaf cutout cooked under EnvKit/FX/Weather/Textures",
    },
    {
        "src": "/Game/Particles_Wind_Control_System/Textures/T_Leaf_Elm_B",
        "dst": f"{TEXTURES_ROOT}/T_Leaf_Elm_B",
        "wrap": False,
        "role": "Crisp RGBA elm leaf cutout cooked under EnvKit/FX/Weather/Textures",
    },
    {
        "src": "/Game/WaterMaterials/Textures/T_Noise_Stormy",
        "dst": f"{TEXTURES_ROOT}/T_Noise_Stormy",
        "wrap": True,
        "role": "Storm wave noise cooked under EnvKit/FX/Weather/Textures for stormy water modulation",
    },
    {
        "src": "/Game/WaterMaterials/Textures/T_WaterSplash2",
        "dst": f"{TEXTURES_ROOT}/T_WaterSplash2",
        "wrap": False,
        "role": "Water splash flipbook cooked under EnvKit/FX/Weather/Textures for future SubUV splash reuse",
    },
]

# Procedural crisp RGBA sprite textures (256x256, guaranteed borderMaxA == 0)
T_WEATHER_RAIN_STREAK = f"{TEXTURES_ROOT}/T_Weather_RainStreak"
T_WEATHER_SNOWFLAKE = f"{TEXTURES_ROOT}/T_Weather_Snowflake"
T_WEATHER_BLIZZARD_STREAK = f"{TEXTURES_ROOT}/T_Weather_BlizzardStreak"
T_WEATHER_RAIN_RIPPLE = f"{TEXTURES_ROOT}/T_Weather_RainRipple"
T_WEATHER_LIGHTNING_ARC = f"{TEXTURES_ROOT}/T_Weather_LightningArc"
T_WEATHER_WIND_WISP = f"{TEXTURES_ROOT}/T_Weather_WindWisp"
T_WEATHER_AURORA_VEIL = f"{TEXTURES_ROOT}/T_Weather_AuroraVeil"

# Weather Sprite Material Instances
MI_WEATHER_RAIN_STREAK = f"{WEATHER_ROOT}/MI_Weather_RainStreak"
MI_WEATHER_RAIN_RIPPLE = f"{WEATHER_ROOT}/MI_Weather_RainRipple"
MI_WEATHER_SNOWFLAKE = f"{WEATHER_ROOT}/MI_Weather_Snowflake"
MI_WEATHER_BLIZZARD_STREAK = f"{WEATHER_ROOT}/MI_Weather_BlizzardStreak"
MI_WEATHER_FOG_DRIFT = f"{WEATHER_ROOT}/MI_Weather_FogDrift"
MI_WEATHER_WIND_LEAF = f"{WEATHER_ROOT}/MI_Weather_WindLeaf"
MI_WEATHER_WIND_WISP = f"{WEATHER_ROOT}/MI_Weather_WindWisp"
MI_WEATHER_AURORA_VEIL = f"{WEATHER_ROOT}/MI_Weather_AuroraVeil"
MI_WEATHER_LIGHTNING_ARC = f"{WEATHER_ROOT}/MI_Weather_LightningArc"
MI_WEATHER_ION_ARC = f"{WEATHER_ROOT}/MI_Weather_IonArc"


def crc_seed(name: str) -> int:
    return zlib.crc32(name.encode("utf-8")) & 0x7FFFFFFF


def uasset_disk_path(game_path: str) -> Path:
    assert game_path.startswith("/Game/"), game_path
    return CONTENT / (game_path[len("/Game/"):] + ".uasset")


# ======================================================================================
# 1. Pure-Python Deterministic Procedural Sprite Texture Generator (256x256 RGBA PNG)
# ======================================================================================
def _write_png_rgba(path: Path, width: int, height: int, rgba_bytes: bytes) -> str:
    """Write an 8-bit RGBA PNG using stdlib only (works identically inside UE Python)."""
    def chunk(tag: bytes, data: bytes) -> bytes:
        body = tag + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)

    stride = width * 4
    raw = bytearray()
    for y in range(height):
        raw.append(0)
        row_start = y * stride
        raw.extend(rgba_bytes[row_start:row_start + stride])
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    png = (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(bytes(raw), 6))
        + chunk(b"IEND", b"")
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(png)
    return hashlib.sha256(png).hexdigest()


def _clamp01(x: float) -> float:
    return 0.0 if x < 0.0 else (1.0 if x > 1.0 else x)


def _smoothstep(edge0: float, edge1: float, x: float) -> float:
    if edge1 == edge0:
        return 0.0 if x < edge0 else 1.0
    t = _clamp01((x - edge0) / (edge1 - edge0))
    return t * t * (3.0 - 2.0 * t)


def _border_max_alpha(rgba: bytes, size: int) -> int:
    mx = 0
    for i in range(size):
        for x, y in ((i, 0), (i, size - 1), (0, i), (size - 1, i)):
            a = rgba[(y * size + x) * 4 + 3]
            if a > mx:
                mx = a
    return mx


def _hash2(ix: int, iy: int, seed: int) -> float:
    n = (ix * 374761393 + iy * 668265263 + seed * 1442695041) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    n = n ^ (n >> 16)
    return (n & 0xFFFFFF) / float(0x1000000)


def _vnoise(x: float, y: float, seed: int) -> float:
    ix = math.floor(x)
    iy = math.floor(y)
    fx = x - ix
    fy = y - iy
    ux = fx * fx * (3.0 - 2.0 * fx)
    uy = fy * fy * (3.0 - 2.0 * fy)
    a = _hash2(ix, iy, seed)
    b = _hash2(ix + 1, iy, seed)
    c = _hash2(ix, iy + 1, seed)
    d = _hash2(ix + 1, iy + 1, seed)
    return (a + (b - a) * ux) + ((c + (d - c) * ux) - (a + (b - a) * ux)) * uy


def _fbm(x: float, y: float, seed: int, octaves: int = 4) -> float:
    val = 0.0
    amp = 0.55
    freq = 1.0
    for oct_i in range(octaves):
        val += amp * _vnoise(x * freq, y * freq, seed + oct_i * 97)
        freq *= 2.07
        amp *= 0.5
    return val


def gen_weather_rain_streak_rgba(size: int = 256) -> bytes:
    """TAA-resilient tapered raindrop streak along Y (soft luminous envelope + crisp specular core)."""
    buf = bytearray(size * size * 4)
    inv = 2.0 / (size - 1)
    idx = 0
    for py in range(size):
        ny = py * inv - 1.0  # -1 top tail -> +1 bottom tip
        t = _clamp01((ny + 0.88) / 1.66)
        length_env = _smoothstep(-0.90, -0.18, ny) * (1.0 - _smoothstep(0.56, 0.88, ny))
        # Widened antialiased profile (half_w ~ 0.105..0.175) survives 1080p TAA without turning into bars
        half_w_core = 0.068 + 0.048 * (t ** 1.25)
        half_w_halo = 0.125 + 0.072 * (t ** 1.15)
        y_border = 1.0 - _smoothstep(0.86, 0.96, abs(ny))
        for px in range(size):
            nx = px * inv - 1.0
            core = math.exp(-((nx / half_w_core) ** 2) * 1.8)
            halo = math.exp(-((nx / half_w_halo) ** 2) * 1.9)
            x_border = 1.0 - _smoothstep(0.80, 0.95, abs(nx))
            profile = 0.72 * core + 0.48 * halo
            alpha = _clamp01(profile * length_env * x_border * y_border * (0.48 + 0.62 * t))
            lum = _clamp01(0.84 + 0.16 * (core * t))
            v = int(round(lum * 255.0))
            buf[idx] = v
            buf[idx + 1] = v
            buf[idx + 2] = v
            buf[idx + 3] = int(round(alpha * 255.0))
            idx += 4
    return bytes(buf)


def gen_weather_snowflake_rgba(size: int = 256) -> bytes:
    """Organic photographic winter snowflake puff with soft bokeh halo & delicate feathered 6-fold crystal shimmer."""
    buf = bytearray(size * size * 4)
    inv = 2.0 / (size - 1)
    idx = 0
    for py in range(size):
        ny = py * inv - 1.0
        for px in range(size):
            nx = px * inv - 1.0
            r = math.hypot(nx, ny)
            edge = 1.0 - _smoothstep(0.62, 0.94, r)
            if edge <= 0.0:
                buf[idx] = 230
                buf[idx + 1] = 242
                buf[idx + 2] = 255
                buf[idx + 3] = 0
                idx += 4
                continue
            ang = math.atan2(ny, nx)
            sector = abs(((ang + math.pi) % (math.pi / 3.0)) - (math.pi / 6.0))
            arm_perp = r * math.sin(sector)
            arm_along = r * math.cos(sector)
            # Softly feathered crystalline shimmer inside an organic round snow puff (no hard star-sticker tips)
            main_arm = math.exp(-((arm_perp / 0.115) ** 2)) * (1.0 - _smoothstep(0.36, 0.72, arm_along))
            b1_d = abs((arm_along - 0.30) - arm_perp * 1.10)
            branch_env = _smoothstep(0.03, 0.14, arm_perp) * (1.0 - _smoothstep(0.22, 0.34, arm_perp))
            branches = math.exp(-((b1_d / 0.068) ** 2)) * branch_env * (1.0 - _smoothstep(0.46, 0.72, r))
            n = _fbm((nx + 1.5) * 3.8, (ny + 1.5) * 3.8, seed=4409)
            core = math.exp(-((r / 0.38) ** 2))
            halo = math.exp(-((r / 0.68) ** 2))
            crystal = _clamp01((0.76 * core + 0.28 * main_arm + 0.16 * branches + 0.36 * halo) * (0.86 + 0.18 * n))
            alpha = _clamp01(crystal * edge)
            # Subtle cool-blue outer rim contrast so white flakes pop organically over snow terrain
            rim = _clamp01((r - 0.24) / 0.55)
            r_col = _clamp01(1.00 - 0.12 * rim)
            g_col = _clamp01(1.00 - 0.06 * rim)
            b_col = 1.00
            buf[idx] = int(round(r_col * 255.0))
            buf[idx + 1] = int(round(g_col * 255.0))
            buf[idx + 2] = int(round(b_col * 255.0))
            buf[idx + 3] = int(round(alpha * 255.0))
            idx += 4
    return bytes(buf)


def gen_weather_blizzard_streak_rgba(size: int = 256) -> bytes:
    """Driving polar snow flurry cluster + soft blowing spindrift cloud aligned along Y
    (reads unmistakably as whipping winter snow, NEVER thin grey rain needles)."""
    buf = bytearray(size * size * 4)
    inv = 2.0 / (size - 1)
    # 5 wind-carried snow flurry flakes embedded inside an elongated soft spindrift gust
    flakes = (
        (0.00,  0.24, 0.155, 1.00),
        (-0.18, -0.05, 0.125, 0.90),
        (0.19,  0.02, 0.120, 0.88),
        (-0.08, -0.34, 0.115, 0.82),
        (0.11,  0.46, 0.105, 0.78),
    )
    idx = 0
    for py in range(size):
        ny = py * inv - 1.0
        y_border = 1.0 - _smoothstep(0.76, 0.95, abs(ny))
        for px in range(size):
            nx = px * inv - 1.0
            x_border = 1.0 - _smoothstep(0.74, 0.95, abs(nx))
            border = x_border * y_border
            if border <= 0.0:
                buf[idx] = 240
                buf[idx + 1] = 248
                buf[idx + 2] = 255
                buf[idx + 3] = 0
                idx += 4
                continue
            # Soft wind-stretched blowing snow spindrift cloud body
            n = _fbm((nx + 1.5) * 3.0, (ny + 1.5) * 2.2, seed=9103)
            spindrift = (
                math.exp(-((nx / 0.36) ** 2))
                * math.exp(-((ny / 0.62) ** 2))
                * (0.50 + 0.55 * n)
            )
            # Crisp luminous snow-flurry puffs riding the gust
            flake_sum = 0.0
            for fx, fy, fr, fw in flakes:
                # Slight wind-stretch along Y (1.35x) so flakes feel wind-driven yet unmistakably snowy
                d = math.hypot((nx - fx) / fr, (ny - fy) / (fr * 1.35))
                flake_sum += fw * math.exp(-d * d * 1.75)
            flakes_sat = 1.0 - math.exp(-flake_sum * 1.15)
            alpha = _clamp01((0.46 * spindrift + 0.86 * flakes_sat) * border)
            # Pure crisp winter snow white with whisper of icy-blue highlight
            r_col = _clamp01(0.92 + 0.08 * flakes_sat)
            g_col = _clamp01(0.96 + 0.04 * flakes_sat)
            b_col = 1.00
            buf[idx] = int(round(r_col * 255.0))
            buf[idx + 1] = int(round(g_col * 255.0))
            buf[idx + 2] = int(round(b_col * 255.0))
            buf[idx + 3] = int(round(alpha * 255.0))
            idx += 4
    return bytes(buf)


def gen_weather_rain_ripple_rgba(size: int = 256) -> bytes:
    """Delicate naturalistic liquid expanding water-surface wave ring (NO stark bullseye target).
    Designed to lie flat on the horizontal XY water plane via M_Weather_RainRipple_Flat."""
    buf = bytearray(size * size * 4)
    inv = 2.0 / (size - 1)
    idx = 0
    for py in range(size):
        ny = py * inv - 1.0
        for px in range(size):
            nx = px * inv - 1.0
            r = math.hypot(nx, ny)
            edge = 1.0 - _smoothstep(0.80, 0.96, r)
            if edge <= 0.0:
                buf[idx] = 220
                buf[idx + 1] = 236
                buf[idx + 2] = 255
                buf[idx + 3] = 0
                idx += 4
                continue
            ang = math.atan2(ny, nx)
            # Subtle skylight specular catch along curved meniscus crest (organic, never geometric vector circle)
            glint = 0.78 + 0.22 * (0.5 + 0.5 * math.cos(2.0 * ang - 0.85))
            wobble = 0.014 * math.sin(3.0 * ang + 0.6)
            rw = r + wobble
            # Primary feathered liquid wave crest + whisper-soft inner echo ring (zero center target dot!)
            outer_crest = 0.74 * math.exp(-(((rw - 0.68) / 0.092) ** 2))
            inner_echo = 0.28 * math.exp(-(((rw - 0.42) / 0.085) ** 2))
            soft_wash = 0.10 * math.exp(-(((rw - 0.56) / 0.22) ** 2))
            alpha = _clamp01((outer_crest + inner_echo + soft_wash) * glint * edge)
            lum = _clamp01(0.84 + 0.16 * outer_crest)
            v = int(round(lum * 255.0))
            buf[idx] = v
            buf[idx + 1] = v
            buf[idx + 2] = 255
            buf[idx + 3] = int(round(alpha * 255.0))
            idx += 4
    return bytes(buf)


def gen_weather_wind_wisp_rgba(size: int = 256) -> bytes:
    """Silky, broadly feathered organic curling wind/mist current along Y (never sharp speed-lines)."""
    buf = bytearray(size * size * 4)
    inv = 2.0 / (size - 1)
    idx = 0
    for py in range(size):
        ny = py * inv - 1.0
        y_border = 1.0 - _smoothstep(0.66, 0.95, abs(ny))
        # Gentle organic S-curl streamlines with natural mist drift
        curve1 = 0.20 * math.sin(ny * 2.6 + 0.30) + 0.06 * math.cos(ny * 4.5 - 0.4)
        curve2 = -0.22 + 0.14 * math.sin(ny * 2.2 - 1.05) + 0.09 * ny
        y_env1 = _smoothstep(-0.90, -0.10, ny) * (1.0 - _smoothstep(0.10, 0.90, ny))
        y_env2 = _smoothstep(-0.78, 0.02, ny) * (1.0 - _smoothstep(0.24, 0.88, ny))
        for px in range(size):
            nx = px * inv - 1.0
            x_border = 1.0 - _smoothstep(0.64, 0.95, abs(nx))
            border = x_border * y_border
            if border <= 0.0:
                buf[idx] = 235
                buf[idx + 1] = 242
                buf[idx + 2] = 252
                buf[idx + 3] = 0
                idx += 4
                continue
            dx1 = nx - curve1
            dx2 = nx - curve2
            n = _fbm((nx + 1.5) * 3.0, (ny + 1.5) * 1.7, seed=5521)
            # Broad silky feathered cloud-current ribbons (zero sharp white needle core)
            ribbon1 = math.exp(-((dx1 / 0.23) ** 2)) * y_env1
            ribbon2 = 0.48 * math.exp(-((dx2 / 0.20) ** 2)) * y_env2
            mist_tail = math.exp(-((dx1 / 0.42) ** 2)) * math.exp(-((ny / 0.64) ** 2)) * (0.40 + 0.60 * n)
            alpha = _clamp01((0.40 * ribbon1 + 0.30 * ribbon2 + 0.34 * mist_tail) * (0.68 + 0.36 * n) * border)
            lum = _clamp01(0.84 + 0.14 * max(ribbon1, ribbon2))
            v = int(round(lum * 255.0))
            buf[idx] = v
            buf[idx + 1] = v
            buf[idx + 2] = 252
            buf[idx + 3] = int(round(alpha * 255.0))
            idx += 4
    return bytes(buf)


def gen_weather_aurora_veil_rgba(size: int = 256) -> bytes:
    """Shimmering multi-pleat vertical polar aurora curtain with luminous emerald lower arc and feathery cyan-violet upper rays."""
    buf = bytearray(size * size * 4)
    inv = 2.0 / (size - 1)
    idx = 0
    for py in range(size):
        ny = py * inv - 1.0  # -1 top ethereal fade -> +1 bottom luminous curtain edge
        y_border = 1.0 - _smoothstep(0.76, 0.96, abs(ny))
        for px in range(size):
            nx = px * inv - 1.0
            x_border = 1.0 - _smoothstep(0.72, 0.95, abs(nx))
            border = x_border * y_border
            if border <= 0.0:
                buf[idx] = 0
                buf[idx + 1] = 0
                buf[idx + 2] = 0
                buf[idx + 3] = 0
                idx += 4
                continue
            # Gently undulating curtain base contour along X
            base_y = 0.40 + 0.17 * math.sin(nx * 3.3 + 0.4) + 0.08 * math.cos(nx * 6.4 - 0.8)
            dy = base_y - ny  # > 0 going upward into the sky rays
            # Bright luminous lower arc ribbon tapering gently upward into tall vertical aurora rays
            lower_band = math.exp(-(((dy - 0.06) / 0.14) ** 2))
            upper_rays = _smoothstep(-0.14, 0.08, dy) * math.exp(-max(0.0, dy) * 1.15)
            vert = _clamp01(0.55 * lower_band + 0.82 * upper_rays)
            # Crisp shimmering vertical magnetic-field striations / curtain folds
            pleats = (
                0.42
                + 0.36 * math.sin(nx * 15.0 + 0.45 * math.sin(ny * 2.2))
                + 0.22 * math.cos(nx * 27.0 - 0.7)
            )
            pleats = _clamp01(pleats)
            n = _fbm((nx + 1.5) * 4.2, (ny + 1.5) * 1.4, seed=8847)
            horiz_env = math.exp(-((nx / 0.64) ** 2))
            alpha = _clamp01(vert * (0.34 + 0.88 * pleats) * (0.68 + 0.45 * n) * horiz_env * border)
            # Spectral polar gradient: vivid emerald-mint lower crest -> luminous cyan -> whisper of glacial violet high up
            up_t = _clamp01(dy / 1.15)
            r_col = _clamp01(0.22 + 0.56 * (up_t ** 1.4))
            g_col = _clamp01(1.00 - 0.28 * (up_t ** 1.2))
            b_col = _clamp01(0.76 + 0.24 * up_t)
            buf[idx] = int(round(r_col * 255.0))
            buf[idx + 1] = int(round(g_col * 255.0))
            buf[idx + 2] = int(round(b_col * 255.0))
            buf[idx + 3] = int(round(alpha * 255.0))
            idx += 4
    return bytes(buf)


def gen_weather_lightning_arc_rgba(size: int = 256) -> bytes:
    """Jagged branching high-voltage electric arc filament along Y (thickened HDR core + glow sheath)."""
    # Deterministic jagged spine control points along ny in [-0.84 .. +0.84]
    spine = (
        (-0.84, 0.00),
        (-0.62, -0.10),
        (-0.38, 0.12),
        (-0.14, -0.08),
        (0.10, 0.13),
        (0.36, -0.09),
        (0.60, 0.07),
        (0.84, 0.00),
    )
    # Two crisp side forks branching off the main bolt
    forks = (
        ((-0.38, 0.12), (-0.18, 0.32), (0.02, 0.41)),
        ((0.10, 0.13), (0.30, -0.26), (0.48, -0.36)),
    )

    def _seg_dist(px: float, py: float, ax: float, ay: float, bx: float, by: float) -> float:
        vx, vy = bx - ax, by - ay
        wx, wy = px - ax, py - ay
        len2 = vx * vx + vy * vy
        t = 0.0 if len2 <= 1e-9 else _clamp01((wx * vx + wy * vy) / len2)
        return math.hypot(px - (ax + t * vx), py - (ay + t * vy))

    buf = bytearray(size * size * 4)
    inv = 2.0 / (size - 1)
    idx = 0
    for py in range(size):
        ny = py * inv - 1.0
        y_border = 1.0 - _smoothstep(0.68, 0.88, abs(ny))
        for px in range(size):
            nx = px * inv - 1.0
            x_border = 1.0 - _smoothstep(0.74, 0.92, abs(nx))
            border = x_border * y_border
            if border <= 0.0:
                buf[idx] = 255
                buf[idx + 1] = 255
                buf[idx + 2] = 255
                buf[idx + 3] = 0
                idx += 4
                continue
            d_main = 9.0
            for (y0, x0), (y1, x1) in zip(spine, spine[1:]):
                d = _seg_dist(nx, ny, x0, y0, x1, y1)
                if d < d_main:
                    d_main = d
            d_fork = 9.0
            for f in forks:
                for (y0, x0), (y1, x1) in zip(f, f[1:]):
                    d = _seg_dist(nx, ny, x0, y0, x1, y1)
                    if d < d_fork:
                        d_fork = d
            core = math.exp(-((d_main / 0.048) ** 2)) + 0.78 * math.exp(-((d_fork / 0.036) ** 2))
            sheath = 0.56 * math.exp(-((d_main / 0.17) ** 2)) + 0.30 * math.exp(-((d_fork / 0.12) ** 2))
            alpha = _clamp01((core + sheath) * border)
            lum = _clamp01(0.88 + 0.12 * _clamp01(core))
            v = int(round(lum * 255.0))
            buf[idx] = v
            buf[idx + 1] = v
            buf[idx + 2] = v
            buf[idx + 3] = int(round(alpha * 255.0))
            idx += 4
    return bytes(buf)


PROCEDURAL_TEXTURE_SPECS: list[dict] = [
    {"asset": T_WEATHER_RAIN_STREAK, "filename": "T_Weather_RainStreak.png", "gen": gen_weather_rain_streak_rgba},
    {"asset": T_WEATHER_SNOWFLAKE, "filename": "T_Weather_Snowflake.png", "gen": gen_weather_snowflake_rgba},
    {"asset": T_WEATHER_BLIZZARD_STREAK, "filename": "T_Weather_BlizzardStreak.png", "gen": gen_weather_blizzard_streak_rgba},
    {"asset": T_WEATHER_RAIN_RIPPLE, "filename": "T_Weather_RainRipple.png", "gen": gen_weather_rain_ripple_rgba},
    {"asset": T_WEATHER_LIGHTNING_ARC, "filename": "T_Weather_LightningArc.png", "gen": gen_weather_lightning_arc_rgba},
    {"asset": T_WEATHER_WIND_WISP, "filename": "T_Weather_WindWisp.png", "gen": gen_weather_wind_wisp_rgba},
    {"asset": T_WEATHER_AURORA_VEIL, "filename": "T_Weather_AuroraVeil.png", "gen": gen_weather_aurora_veil_rgba},
]


def ensure_textures_on_disk(force: bool = False) -> dict[str, dict]:
    TEX_WORK_DIR.mkdir(parents=True, exist_ok=True)
    out = {}
    for spec in PROCEDURAL_TEXTURE_SPECS:
        p = TEX_WORK_DIR / spec["filename"]
        if force or not p.is_file():
            rgba = spec["gen"](256)
            border_max = _border_max_alpha(rgba, 256)
            if border_max > 0:
                raise RuntimeError(f"Procedural texture {spec['filename']} has non-zero border alpha: {border_max}")
            sha = _write_png_rgba(p, 256, 256, rgba)
            generated = True
        else:
            sha = hashlib.sha256(p.read_bytes()).hexdigest()
            border_max = 0
            generated = False
        out[spec["asset"]] = {"png": str(p), "sha256": sha, "generated": generated, "borderMaxA": border_max}
    return out


# ======================================================================================
# 2. Weather Sprite Material Instances (all honoring ParticleColor.RGB & ParticleColor.A)
# ======================================================================================
MI_SPECS: list[dict] = [
    {
        "asset": MI_WEATHER_RAIN_STREAK,
        "parent": M_DIORAMA_TRANSLUCENT,
        "textures": {"SpriteTex": T_WEATHER_RAIN_STREAK},
        "scalars": {"EmissiveMul": 1.25, "OpacityMul": 0.92, "AlphaPower": 1.0},
        "vectors": {"Tint": [1.0, 1.0, 1.0, 1.0]},
        "role": "TAA-resilient velocity-aligned raindrop streaks (NS_Weather_RainLight & NS_Weather_RainHeavy)",
    },
    {
        "asset": MI_WEATHER_RAIN_RIPPLE,
        "parent": M_WEATHER_RAIN_RIPPLE_FLAT,
        "textures": {"SpriteTex": T_WEATHER_RAIN_RIPPLE},
        "scalars": {"EmissiveMul": 1.08, "OpacityMul": 0.66, "AlphaPower": 1.0},
        "vectors": {"Tint": [1.0, 1.0, 1.0, 1.0]},
        "role": "Flat XY water-plane expanding concentric raindrop ripples via WPO (NS_Weather_RainRipples)",
    },
    {
        "asset": MI_WEATHER_SNOWFLAKE,
        "parent": M_DIORAMA_TRANSLUCENT,
        "textures": {"SpriteTex": T_WEATHER_SNOWFLAKE},
        "scalars": {"EmissiveMul": 1.22, "OpacityMul": 0.94, "AlphaPower": 1.0},
        "vectors": {"Tint": [1.0, 1.0, 1.0, 1.0]},
        "role": "Plump luminous 6-fold crystalline snowflake (NS_Weather_SnowGentle)",
    },
    {
        "asset": MI_WEATHER_BLIZZARD_STREAK,
        "parent": M_DIORAMA_TRANSLUCENT,
        "textures": {"SpriteTex": T_WEATHER_BLIZZARD_STREAK},
        "scalars": {"EmissiveMul": 1.28, "OpacityMul": 0.90, "AlphaPower": 1.0},
        "vectors": {"Tint": [1.0, 1.0, 1.0, 1.0]},
        "role": "Driving polar snow flurry cluster + blowing spindrift (NS_Weather_Blizzard)",
    },
    {
        "asset": MI_WEATHER_FOG_DRIFT,
        "parent": M_WEATHER_CLOUD_TRANSLUCENT,
        "textures": {"SpriteTex": f"{TEXTURES_ROOT}/T_Clouds"},
        "scalars": {"EmissiveMul": 1.05, "OpacityMul": 0.68, "AlphaPower": 0.92},
        "vectors": {"Tint": [1.0, 1.0, 1.0, 1.0]},
        "role": "Rich radial-masked rolling T_Clouds fog banks with zero quad edge (NS_Weather_FogDrifts)",
    },
    {
        "asset": MI_WEATHER_WIND_LEAF,
        "parent": M_DIORAMA_TRANSLUCENT,
        "textures": {"SpriteTex": f"{TEXTURES_ROOT}/T_Leaf_Birch_B"},
        "scalars": {"EmissiveMul": 0.98, "OpacityMul": 0.95, "AlphaPower": 1.0},
        "vectors": {"Tint": [1.0, 1.0, 1.0, 1.0]},
        "role": "Clean RGBA botanical leaf cutout from PWCS T_Leaf_Birch_B (NS_Weather_WindDebris, forest/outdoor biomes only)",
    },
    {
        "asset": MI_WEATHER_WIND_WISP,
        "parent": M_DIORAMA_TRANSLUCENT,
        "textures": {"SpriteTex": T_WEATHER_WIND_WISP},
        "scalars": {"EmissiveMul": 1.04, "OpacityMul": 0.62, "AlphaPower": 1.0},
        "vectors": {"Tint": [1.0, 1.0, 1.0, 1.0]},
        "role": "Silky translucent wind-current mist wisps for non-forest biomes (NS_Weather_WindWisps)",
    },
    {
        "asset": MI_WEATHER_AURORA_VEIL,
        "parent": M_DIORAMA_ADDITIVE,
        "textures": {"SpriteTex": T_WEATHER_AURORA_VEIL},
        "scalars": {"EmissiveMul": 1.24, "OpacityMul": 0.64, "AlphaPower": 1.0},
        "vectors": {"Tint": [0.78, 1.05, 1.0, 1.0]},
        "role": "Shimmering additive cyan-emerald polar aurora curtain veil (NS_Weather_AuroraVeil)",
    },
    {
        "asset": MI_WEATHER_LIGHTNING_ARC,
        "parent": M_DIORAMA_ADDITIVE,
        "textures": {"SpriteTex": T_WEATHER_LIGHTNING_ARC},
        "scalars": {"EmissiveMul": 2.15, "OpacityMul": 1.0, "AlphaPower": 1.0},
        "vectors": {"Tint": [1.0, 1.0, 1.0, 1.0]},
        "role": "Additive jagged electric bolt filament (NS_Weather_LightningArc one-shot)",
    },
    {
        "asset": MI_WEATHER_ION_ARC,
        "parent": M_DIORAMA_ADDITIVE,
        "textures": {"SpriteTex": T_WEATHER_LIGHTNING_ARC},
        "scalars": {"EmissiveMul": 2.25, "OpacityMul": 1.0, "AlphaPower": 1.0},
        "vectors": {"Tint": [0.70, 1.05, 0.85, 1.0]},
        "role": "Emerald-green HDR UFO ion-storm electric bolt filament (NS_Weather_IonArc & NS_Weather_IonCrackles)",
    },
]


# ======================================================================================
# 3. The 12 Deterministic CPU Niagara Weather Systems (/Game/EnvKit/FX/Weather/NS_Weather_*)
# ======================================================================================
def _burst_constants(
    *,
    count: int,
    life_min: float,
    life_max: float,
    size_min: list[float],
    size_max: list[float],
    cone_axis: list[float],
    cone_angle: float,
    speed_min: float,
    speed_max: float,
    gravity: list[float],
    color: list[float],
    vel_scale_min: list[float],
    vel_scale_max: list[float],
    vel_threshold: float,
    loop_duration: float = 0.5,
) -> list[dict]:
    return [
        {"match": "*EmitterState.MaxDistance", "set": 50000.0},
        {"match": "*SpawnBurst_Instantaneous.Spawn Count", "set": int(count)},
        {"match": "*SpawnBurst_Instantaneous.Spawn Time", "set": 0.0},
        {"match": "*SpawnBurst_Instantaneous.Loop Count Limit", "set": 1},
        {"match": "*EmitterState.Loop Duration", "set": float(loop_duration)},
        {"match": "SystemState.Loop Duration", "set": float(loop_duration)},
        {"match": "*InitializeParticle.Lifetime Min", "set": float(life_min)},
        {"match": "*InitializeParticle.Lifetime Max", "set": float(life_max)},
        {"match": "*InitializeParticle.Sprite Size Min", "set": [float(size_min[0]), float(size_min[1])]},
        {"match": "*InitializeParticle.Sprite Size Max", "set": [float(size_max[0]), float(size_max[1])]},
        {"match": "*InitializeParticle.Color", "set": [float(c) for c in color]},
        {"match": "*ScaleColor.Scale RGB", "set": [1.0, 1.0, 1.0]},
        {"match": "*ScaleColor.Scale RGBA", "set": [1.0, 1.0, 1.0, 1.0]},
        {"match": "*AddVelocityInCone.Cone Axis", "set": [float(v) for v in cone_axis]},
        {"match": "*AddVelocityInCone.Cone Angle", "set": float(cone_angle)},
        {"match": "*RandomRangeFloat002.Minimum", "set": float(speed_min)},
        {"match": "*RandomRangeFloat002.Maximum", "set": float(speed_max)},
        {"match": "*GravityForce.Gravity", "set": [float(v) for v in gravity]},
        {"match": "*ScaleSpriteSizeBySpeed.Min Scale Factor", "set": [float(v) for v in vel_scale_min]},
        {"match": "*ScaleSpriteSizeBySpeed.Max Scale Factor", "set": [float(v) for v in vel_scale_max]},
        {"match": "*ScaleSpriteSizeBySpeed.Velocity Threshold", "set": float(vel_threshold)},
        {"match": "*SolveForcesAndVelocity.Speed Limit", "set": 1800.0},
    ]


WEATHER_SYSTEM_SPECS: list[dict] = [
    {
        "name": "NS_Weather_RainLight",
        "target": f"{WEATHER_ROOT}/NS_Weather_RainLight",
        "kind": "continuous",
        "donor": DONOR_CHERRY_PETALS,
        "spriteFacing": "FACE_CAMERA",
        "role": "Crisp TAA-resilient rainfall drizzle with consistent negative-X K1 wind slant (80-110 CPU particles)",
        "estParticles": 90,
        "tune": {
            "simTarget": "cpu",
            "emitterDeterminism": True,
            "disableLightRenderers": True,
            "disableComponentRenderers": True,
            "spriteMaterials": {"*": MI_WEATHER_RAIN_STREAK},
            "spriteAlignment": "velocity",
            "constants": [
                {"match": "*EmitterState.MaxDistance", "set": 50000.0},
                {"match": "*.InitializeParticle.Sprite Rotation Angle*", "set": 0.0},
                {"match": "*ShapeLocation.Non Uniform Scale", "set": [1.0, 1.0, 0.24]},
            ],
            "user": {
                "SpawnRate": 125.0,
                "Sphere Radius": 260.0,
                "Sprite Size Min": [11.0, 30.0],
                "Sprite Size Max": [16.5, 46.0],
                "Lifetime Min": 0.55,
                "Lifetime Max": 0.90,
                "Gravity": [-145.0, 45.0, -760.0],
                "Drag": 0.04,
                "Minimum_Noise Strength": 0.0,
                "Maximum_Noise Strength": 8.0,
                "Noise Frequency": 10.0,
                "Minimum_Rotation": [0.0, 0.0, 0.0],
                "Maximum_Rotation": [0.0, 0.0, 0.0],
                "Minimum_Rotation_Value": 0.0,
                "Maximum_Rotation_Value": 0.0,
                "Alpha": 0.72,
                "Color": [0.80, 0.89, 1.04],
            },
        },
    },
    {
        "name": "NS_Weather_RainHeavy",
        "target": f"{WEATHER_ROOT}/NS_Weather_RainHeavy",
        "kind": "continuous",
        "donor": DONOR_CHERRY_PETALS,
        "spriteFacing": "FACE_CAMERA",
        "role": "Vivid cinematic wind-slanted thunderstorm rain sheets (140-180 CPU particles, TAA-safe velocity streaks)",
        "estParticles": 156,
        "tune": {
            "simTarget": "cpu",
            "emitterDeterminism": True,
            "disableLightRenderers": True,
            "disableComponentRenderers": True,
            "spriteMaterials": {"*": MI_WEATHER_RAIN_STREAK},
            "spriteAlignment": "velocity",
            "constants": [
                {"match": "*EmitterState.MaxDistance", "set": 50000.0},
                {"match": "*.InitializeParticle.Sprite Rotation Angle*", "set": 0.0},
                {"match": "*ShapeLocation.Non Uniform Scale", "set": [1.0, 1.0, 0.26]},
            ],
            "user": {
                "SpawnRate": 240.0,
                "Sphere Radius": 280.0,
                "Sprite Size Min": [14.0, 44.0],
                "Sprite Size Max": [21.0, 68.0],
                "Lifetime Min": 0.50,
                "Lifetime Max": 0.80,
                "Gravity": [-210.0, 95.0, -920.0],
                "Drag": 0.03,
                "Minimum_Noise Strength": 0.0,
                "Maximum_Noise Strength": 14.0,
                "Noise Frequency": 12.0,
                "Minimum_Rotation": [0.0, 0.0, 0.0],
                "Maximum_Rotation": [0.0, 0.0, 0.0],
                "Minimum_Rotation_Value": 0.0,
                "Maximum_Rotation_Value": 0.0,
                "Alpha": 0.86,
                "Color": [0.78, 0.89, 1.08],
            },
        },
    },
    {
        "name": "NS_Weather_RainRipples",
        "target": f"{WEATHER_ROOT}/NS_Weather_RainRipples",
        "kind": "continuous",
        "donor": DONOR_CHERRY_PETALS,
        "spriteFacing": "CUSTOM_FACING_VECTOR",
        "role": "Flat horizontal XY water-plane expanding raindrop ripples (2D XY disk spawn + M_Weather_RainRipple_Flat WPO)",
        "estParticles": 28,
        "tune": {
            "simTarget": "cpu",
            "emitterDeterminism": True,
            "disableLightRenderers": True,
            "disableComponentRenderers": True,
            "spriteMaterials": {"*": MI_WEATHER_RAIN_RIPPLE},
            "spriteAlignment": "unaligned",
            "constants": [
                {"match": "*EmitterState.MaxDistance", "set": 50000.0},
                {"match": "*.InitializeParticle.Sprite Rotation Angle*", "set": 0.0},
                {"match": "*ShapeLocation.Non Uniform Scale", "set": [1.0, 1.0, 0.0]},
            ],
            "user": {
                "SpawnRate": 32.0,
                "Sphere Radius": 90.0,
                "Sprite Size Min": [18.0, 18.0],
                "Sprite Size Max": [34.0, 34.0],
                "Lifetime Min": 0.65,
                "Lifetime Max": 1.10,
                "Gravity": [0.0, 0.0, 0.0],
                "Drag": 10.0,
                "Minimum_Noise Strength": 0.0,
                "Maximum_Noise Strength": 0.0,
                "Noise Frequency": 1.0,
                "Minimum_Rotation": [0.0, 0.0, 0.0],
                "Maximum_Rotation": [0.0, 0.0, 0.0],
                "Minimum_Rotation_Value": 0.0,
                "Maximum_Rotation_Value": 0.0,
                "Alpha": 0.72,
                "Color": [0.84, 0.93, 1.08],
            },
        },
    },
    {
        "name": "NS_Weather_SnowGentle",
        "target": f"{WEATHER_ROOT}/NS_Weather_SnowGentle",
        "kind": "continuous",
        "donor": DONOR_CHERRY_PETALS,
        "spriteFacing": "FACE_CAMERA",
        "role": "Rich multi-scale drifting crystalline snowflakes clearly legible at 1080p K1 (150-190 CPU particles)",
        "estParticles": 172,
        "tune": {
            "simTarget": "cpu",
            "emitterDeterminism": True,
            "disableLightRenderers": True,
            "disableComponentRenderers": True,
            "spriteMaterials": {"*": MI_WEATHER_SNOWFLAKE},
            "spriteAlignment": "unaligned",
            "constants": [
                {"match": "*EmitterState.MaxDistance", "set": 50000.0},
                {"match": "*ShapeLocation.Non Uniform Scale", "set": [1.0, 1.0, 0.25]},
            ],
            "user": {
                "SpawnRate": 42.0,
                "Sphere Radius": 270.0,
                "Sprite Size Min": [9.5, 9.5],
                "Sprite Size Max": [21.0, 21.0],
                "Lifetime Min": 3.2,
                "Lifetime Max": 5.0,
                "Gravity": [-28.0, 12.0, -48.0],
                "Drag": 1.4,
                "Minimum_Noise Strength": 24.0,
                "Maximum_Noise Strength": 58.0,
                "Noise Frequency": 14.0,
                "Minimum_Rotation": [0.0, 0.0, 0.0],
                "Maximum_Rotation": [0.0, 0.0, 0.0],
                "Minimum_Rotation_Value": -12.0,
                "Maximum_Rotation_Value": 12.0,
                "Alpha": 0.88,
                "Color": [0.97, 1.0, 1.12],
            },
        },
    },
    {
        "name": "NS_Weather_Blizzard",
        "target": f"{WEATHER_ROOT}/NS_Weather_Blizzard",
        "kind": "continuous",
        "donor": DONOR_CHERRY_PETALS,
        "spriteFacing": "FACE_CAMERA",
        "role": "Howling polar snow flurries & blowing spindrift gusts (180-220 CPU particles, unmistakable white snow)",
        "estParticles": 203,
        "tune": {
            "simTarget": "cpu",
            "emitterDeterminism": True,
            "disableLightRenderers": True,
            "disableComponentRenderers": True,
            "spriteMaterials": {"*": MI_WEATHER_BLIZZARD_STREAK},
            "spriteAlignment": "velocity",
            "constants": [
                {"match": "*EmitterState.MaxDistance", "set": 50000.0},
                {"match": "*.InitializeParticle.Sprite Rotation Angle*", "set": 0.0},
                {"match": "*ShapeLocation.Non Uniform Scale", "set": [1.0, 1.0, 0.28]},
            ],
            "user": {
                "SpawnRate": 145.0,
                "Sphere Radius": 290.0,
                "Sprite Size Min": [22.0, 36.0],
                "Sprite Size Max": [40.0, 68.0],
                "Lifetime Min": 1.10,
                "Lifetime Max": 1.70,
                "Gravity": [-310.0, 105.0, -185.0],
                "Drag": 0.35,
                "Minimum_Noise Strength": 45.0,
                "Maximum_Noise Strength": 105.0,
                "Noise Frequency": 18.0,
                "Minimum_Rotation": [0.0, 0.0, 0.0],
                "Maximum_Rotation": [0.0, 0.0, 0.0],
                "Minimum_Rotation_Value": 0.0,
                "Maximum_Rotation_Value": 0.0,
                "Alpha": 0.88,
                "Color": [0.98, 1.03, 1.14],
            },
        },
    },
    {
        "name": "NS_Weather_FogDrifts",
        "target": f"{WEATHER_ROOT}/NS_Weather_FogDrifts",
        "kind": "continuous",
        "donor": DONOR_CHERRY_PETALS,
        "spriteFacing": "FACE_CAMERA",
        "role": "Atmospheric rolling perimeter fog banks using radial-masked T_Clouds (50-72 CPU particles, 220-380 uu)",
        "estParticles": 62,
        "tune": {
            "simTarget": "cpu",
            "emitterDeterminism": True,
            "disableLightRenderers": True,
            "disableComponentRenderers": True,
            "spriteMaterials": {"*": MI_WEATHER_FOG_DRIFT},
            "spriteAlignment": "unaligned",
            "constants": [
                {"match": "*EmitterState.MaxDistance", "set": 50000.0},
                {"match": "*ShapeLocation.Non Uniform Scale", "set": [1.0, 1.0, 0.14]},
            ],
            "user": {
                "SpawnRate": 12.0,
                "Sphere Radius": 280.0,
                "Sprite Size Min": [220.0, 220.0],
                "Sprite Size Max": [380.0, 380.0],
                "Lifetime Min": 4.2,
                "Lifetime Max": 6.2,
                "Gravity": [-32.0, 12.0, 4.0],
                "Drag": 1.6,
                "Minimum_Noise Strength": 12.0,
                "Maximum_Noise Strength": 30.0,
                "Noise Frequency": 6.0,
                "Minimum_Rotation": [0.0, 0.0, 0.0],
                "Maximum_Rotation": [0.0, 0.0, 0.0],
                "Minimum_Rotation_Value": -4.0,
                "Maximum_Rotation_Value": 4.0,
                "Alpha": 0.56,
                "Color": [0.88, 0.92, 0.98],
            },
        },
    },
    {
        "name": "NS_Weather_WindDebris",
        "target": f"{WEATHER_ROOT}/NS_Weather_WindDebris",
        "kind": "continuous",
        "donor": DONOR_CHERRY_PETALS,
        "spriteFacing": "CUSTOM_FACING_VECTOR",
        "role": "3D tumbling perimeter botanical leaves using PWCS T_Leaf_Birch_B (forest/outdoor biomes only)",
        "estParticles": 79,
        "tune": {
            "simTarget": "cpu",
            "emitterDeterminism": True,
            "disableLightRenderers": True,
            "disableComponentRenderers": True,
            "spriteMaterials": {"*": MI_WEATHER_WIND_LEAF},
            "spriteAlignment": "unaligned",
            "constants": [
                {"match": "*EmitterState.MaxDistance", "set": 50000.0},
                {"match": "*ShapeLocation.Non Uniform Scale", "set": [1.0, 1.0, 0.24]},
            ],
            "user": {
                "SpawnRate": 22.0,
                "Sphere Radius": 260.0,
                "Sprite Size Min": [13.0, 13.0],
                "Sprite Size Max": [24.0, 24.0],
                "Lifetime Min": 2.8,
                "Lifetime Max": 4.4,
                "Gravity": [-125.0, 38.0, -28.0],
                "Drag": 0.85,
                "Minimum_Noise Strength": 65.0,
                "Maximum_Noise Strength": 135.0,
                "Noise Frequency": 20.0,
                "Minimum_Rotation": [-8.0, -8.0, -8.0],
                "Maximum_Rotation": [12.0, 12.0, 12.0],
                "Minimum_Rotation_Value": -18.0,
                "Maximum_Rotation_Value": 22.0,
                "Alpha": 0.94,
                "Color": [1.05, 0.95, 0.72],
            },
        },
    },
    {
        "name": "NS_Weather_WindWisps",
        "target": f"{WEATHER_ROOT}/NS_Weather_WindWisps",
        "kind": "continuous",
        "donor": DONOR_CHERRY_PETALS,
        "spriteFacing": "FACE_CAMERA",
        "role": "Translucent wind-gust cloud wisps & fine sea-spray/dust streaks for non-forest biomes (helicarrier/navy-pier/sarpedon/mcminnville-or)",
        "estParticles": 53,
        "tune": {
            "simTarget": "cpu",
            "emitterDeterminism": True,
            "disableLightRenderers": True,
            "disableComponentRenderers": True,
            "spriteMaterials": {"*": MI_WEATHER_WIND_WISP},
            "spriteAlignment": "velocity",
            "constants": [
                {"match": "*EmitterState.MaxDistance", "set": 50000.0},
                {"match": "*.InitializeParticle.Sprite Rotation Angle*", "set": 0.0},
                {"match": "*ShapeLocation.Non Uniform Scale", "set": [1.0, 1.0, 0.22]},
            ],
            "user": {
                "SpawnRate": 26.0,
                "Sphere Radius": 280.0,
                "Sprite Size Min": [28.0, 76.0],
                "Sprite Size Max": [50.0, 140.0],
                "Lifetime Min": 1.50,
                "Lifetime Max": 2.60,
                "Gravity": [-220.0, 75.0, -10.0],
                "Drag": 0.35,
                "Minimum_Noise Strength": 40.0,
                "Maximum_Noise Strength": 95.0,
                "Noise Frequency": 10.0,
                "Minimum_Rotation": [0.0, 0.0, 0.0],
                "Maximum_Rotation": [0.0, 0.0, 0.0],
                "Minimum_Rotation_Value": 0.0,
                "Maximum_Rotation_Value": 0.0,
                "Alpha": 0.42,
                "Color": [0.90, 0.94, 1.0],
            },
        },
    },
    {
        "name": "NS_Weather_AuroraVeil",
        "target": f"{WEATHER_ROOT}/NS_Weather_AuroraVeil",
        "kind": "continuous",
        "donor": DONOR_CHERRY_PETALS,
        "spriteFacing": "FACE_CAMERA",
        "role": "Shimmering translucent cyan-emerald polar aurora curtain ribbons for wild_hunt_aurora (naglfar/kaer-morhen)",
        "estParticles": 40,
        "tune": {
            "simTarget": "cpu",
            "emitterDeterminism": True,
            "disableLightRenderers": True,
            "disableComponentRenderers": True,
            "spriteMaterials": {"*": MI_WEATHER_AURORA_VEIL},
            "spriteAlignment": "unaligned",
            "constants": [
                {"match": "*EmitterState.MaxDistance", "set": 50000.0},
                {"match": "*.InitializeParticle.Sprite Rotation Angle*", "set": 0.0},
                {"match": "*ShapeLocation.Non Uniform Scale", "set": [1.0, 1.0, 0.18]},
            ],
            "user": {
                "SpawnRate": 9.5,
                "Sphere Radius": 290.0,
                "Sprite Size Min": [145.0, 220.0],
                "Sprite Size Max": [260.0, 360.0],
                "Lifetime Min": 3.2,
                "Lifetime Max": 5.2,
                "Gravity": [-48.0, 16.0, 18.0],
                "Drag": 1.4,
                "Minimum_Noise Strength": 12.0,
                "Maximum_Noise Strength": 30.0,
                "Noise Frequency": 5.0,
                "Minimum_Rotation": [0.0, 0.0, 0.0],
                "Maximum_Rotation": [0.0, 0.0, 0.0],
                "Minimum_Rotation_Value": -3.0,
                "Maximum_Rotation_Value": 3.0,
                "Alpha": 0.40,
                "Color": [0.35, 1.18, 1.05],
            },
        },
    },
    {
        "name": "NS_Weather_IonCrackles",
        "target": f"{WEATHER_ROOT}/NS_Weather_IonCrackles",
        "kind": "continuous",
        "donor": DONOR_CHERRY_PETALS,
        "spriteFacing": "FACE_CAMERA",
        "role": "Continuous crackling emerald HDR ion-arc filaments for steady-state ufo_ion_storm visibility (mcminnville-or)",
        "estParticles": 15,
        "tune": {
            "simTarget": "cpu",
            "emitterDeterminism": True,
            "disableLightRenderers": True,
            "disableComponentRenderers": True,
            "spriteMaterials": {"*": MI_WEATHER_ION_ARC},
            "spriteAlignment": "velocity",
            "constants": [
                {"match": "*EmitterState.MaxDistance", "set": 50000.0},
                {"match": "*.InitializeParticle.Sprite Rotation Angle*", "set": 0.0},
                {"match": "*ShapeLocation.Non Uniform Scale", "set": [1.0, 1.0, 0.24]},
            ],
            "user": {
                "SpawnRate": 28.0,
                "Sphere Radius": 240.0,
                "Sprite Size Min": [22.0, 62.0],
                "Sprite Size Max": [42.0, 118.0],
                "Lifetime Min": 0.35,
                "Lifetime Max": 0.72,
                "Gravity": [-140.0, 55.0, -180.0],
                "Drag": 0.15,
                "Minimum_Noise Strength": 120.0,
                "Maximum_Noise Strength": 260.0,
                "Noise Frequency": 28.0,
                "Minimum_Rotation": [0.0, 0.0, 0.0],
                "Maximum_Rotation": [0.0, 0.0, 0.0],
                "Minimum_Rotation_Value": 0.0,
                "Maximum_Rotation_Value": 0.0,
                "Alpha": 0.88,
                "Color": [0.38, 2.20, 1.15],
            },
        },
    },
    {
        "name": "NS_Weather_LightningArc",
        "target": f"{WEATHER_ROOT}/NS_Weather_LightningArc",
        "kind": "burst",
        "donor": DONOR_DIR_BURST,
        "spriteFacing": "AUTOMATIC",
        "role": "One-shot peripheral high-voltage lightning arc flash (26 CPU particles, 0.35s, OFF on ReducedMotion)",
        "estParticles": 26,
        "tune": {
            "simTarget": "cpu",
            "emitterDeterminism": True,
            "disableLightRenderers": True,
            "disableComponentRenderers": True,
            "emitters": {"LocationBasedRibbon": {"enabled": False}},
            "spriteMaterials": {"DirectionalBurst": MI_WEATHER_LIGHTNING_ARC},
            "spriteAlignment": "velocity",
            "constants": _burst_constants(
                count=26,
                life_min=0.14,
                life_max=0.36,
                size_min=[22.0, 82.0],
                size_max=[38.0, 165.0],
                cone_axis=[0.0, 0.0, -1.0],
                cone_angle=48.0,
                speed_min=440.0,
                speed_max=820.0,
                gravity=[0.0, 0.0, -180.0],
                color=[1.55, 2.45, 4.50, 1.0],
                vel_scale_min=[1.0, 1.2],
                vel_scale_max=[1.2, 2.5],
                vel_threshold=320.0,
                loop_duration=0.50,
            ),
            "user": {},
        },
    },
    {
        "name": "NS_Weather_IonArc",
        "target": f"{WEATHER_ROOT}/NS_Weather_IonArc",
        "kind": "burst",
        "donor": DONOR_DIR_BURST,
        "spriteFacing": "AUTOMATIC",
        "role": "One-shot emerald-green HDR electric/ion burst for ufo_ion_storm (28 CPU particles, 0.38s, OFF on ReducedMotion)",
        "estParticles": 28,
        "tune": {
            "simTarget": "cpu",
            "emitterDeterminism": True,
            "disableLightRenderers": True,
            "disableComponentRenderers": True,
            "emitters": {"LocationBasedRibbon": {"enabled": False}},
            "spriteMaterials": {"DirectionalBurst": MI_WEATHER_ION_ARC},
            "spriteAlignment": "velocity",
            "constants": _burst_constants(
                count=28,
                life_min=0.15,
                life_max=0.38,
                size_min=[24.0, 86.0],
                size_max=[42.0, 175.0],
                cone_axis=[0.0, 0.0, -1.0],
                cone_angle=52.0,
                speed_min=420.0,
                speed_max=800.0,
                gravity=[0.0, 0.0, -140.0],
                color=[0.42, 3.85, 1.85, 1.0],
                vel_scale_min=[1.0, 1.2],
                vel_scale_max=[1.2, 2.5],
                vel_threshold=320.0,
                loop_duration=0.50,
            ),
            "user": {},
        },
    },
]


def spec_sha256(spec: dict) -> str:
    payload = {
        "name": spec["name"],
        "target": spec["target"],
        "donor": spec["donor"],
        "spriteFacing": spec.get("spriteFacing", "AUTOMATIC"),
        "tune": spec["tune"],
        "effectType": EFFECT_TYPE_PATH,
        "fixedBoundsMin": FIXED_BOUNDS_MIN,
        "fixedBoundsMax": FIXED_BOUNDS_MAX,
        "toolVersion": TOOL_VERSION,
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def validate_specs_offline(specs: list[dict]) -> tuple[list[str], list[str]]:
    errors, warnings = [], []
    expected_names = {
        "NS_Weather_RainLight",
        "NS_Weather_RainHeavy",
        "NS_Weather_RainRipples",
        "NS_Weather_SnowGentle",
        "NS_Weather_Blizzard",
        "NS_Weather_FogDrifts",
        "NS_Weather_WindDebris",
        "NS_Weather_WindWisps",
        "NS_Weather_AuroraVeil",
        "NS_Weather_IonCrackles",
        "NS_Weather_LightningArc",
        "NS_Weather_IonArc",
    }
    all_names = {s["name"] for s in WEATHER_SYSTEM_SPECS}
    if all_names != expected_names:
        errors.append(f"Expected exact 12 NS_Weather_* systems, got {sorted(all_names)}")

    valid_facings = {"FACE_CAMERA", "CUSTOM_FACING_VECTOR", "AUTOMATIC", "FACE_CAMERA_POSITION"}
    valid_parents = {
        M_DIORAMA_TRANSLUCENT,
        M_DIORAMA_ADDITIVE,
        M_WEATHER_CLOUD_TRANSLUCENT,
        M_WEATHER_RAIN_RIPPLE_FLAT,
    }
    for m in MI_SPECS:
        if m["parent"] not in valid_parents:
            errors.append(f"MI {m['asset']}: unknown parent {m['parent']}")

    mi_assets = {m["asset"] for m in MI_SPECS}
    seen = set()
    for s in specs:
        n = s["name"]
        if n in seen:
            errors.append(f"{n}: duplicate name")
        seen.add(n)
        if not s["target"].startswith(WEATHER_ROOT + "/"):
            errors.append(f"{n}: target outside {WEATHER_ROOT}/")
        if s.get("spriteFacing") not in valid_facings:
            errors.append(f"{n}: invalid spriteFacing {s.get('spriteFacing')!r}")
        t = s["tune"]
        if t.get("simTarget") != "cpu":
            errors.append(f"{n}: simTarget must be cpu")
        if not t.get("emitterDeterminism"):
            errors.append(f"{n}: emitterDeterminism must be True")
        if not t.get("disableLightRenderers") or not t.get("disableComponentRenderers"):
            errors.append(f"{n}: light/component renderers must be disabled")
        for _, mp in (t.get("spriteMaterials") or {}).items():
            if mp not in mi_assets:
                errors.append(f"{n}: unknown spriteMaterial {mp}")
        donor = s["donor"]
        if donor.startswith("/Game/") and not uasset_disk_path(donor).is_file():
            errors.append(f"{n}: missing donor on disk: {donor}")

    if not uasset_disk_path(EFFECT_TYPE_PATH).is_file():
        errors.append(f"Missing effect type on disk: {EFFECT_TYPE_PATH}")
    if not uasset_disk_path(M_DIORAMA_TRANSLUCENT).is_file():
        errors.append(f"Missing master material on disk: {M_DIORAMA_TRANSLUCENT}")
    if not uasset_disk_path(M_DIORAMA_ADDITIVE).is_file():
        errors.append(f"Missing master material on disk: {M_DIORAMA_ADDITIVE}")
    for cp in PACK_TEXTURE_COPIES:
        if not uasset_disk_path(cp["src"]).is_file():
            errors.append(f"Missing pack source texture on disk: {cp['src']}")
        if not cp["dst"].startswith(TEXTURES_ROOT + "/"):
            errors.append(f"Pack texture destination outside {TEXTURES_ROOT}/: {cp['dst']}")
    return errors, warnings


# ======================================================================================
# 4. UE 5.9 In-Editor Authoring
# ======================================================================================
def _obj_path(path: str) -> str:
    return path if "." in path.rsplit("/", 1)[-1] else f"{path}.{path.rsplit('/', 1)[-1]}"


def _load(path: str):
    a = u.load_asset(_obj_path(path))
    if a is None:
        raise RuntimeError(f"asset not found: {path}")
    return a


def _get_or_create(path: str, cls, factory):
    if not path.startswith(WEATHER_ROOT + "/"):
        raise RuntimeError(f"Refusing to author asset outside {WEATHER_ROOT}/: {path}")
    eal = u.EditorAssetLibrary
    if eal.does_asset_exist(path):
        a = _load(path)
        if not isinstance(a, cls):
            raise RuntimeError(f"{path} exists with unexpected class {a.get_class().get_name()}")
        return a, False
    folder, name = path.rsplit("/", 1)
    created = u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, cls, factory)
    if created is None:
        raise RuntimeError(f"create_asset failed for {path}")
    return created, True


def ue_duplicate_pack_textures(force: bool) -> dict:
    """Duplicate selected textures from local packs into /Game/EnvKit/FX/Weather/Textures/."""
    eal = u.EditorAssetLibrary
    out = {}
    for cp in PACK_TEXTURE_COPIES:
        src = cp["src"]
        dst = cp["dst"]
        tag_sha = hashlib.sha256(f"{src}|{dst}|{cp['wrap']}|v{TOOL_VERSION}".encode("utf-8")).hexdigest()
        exists = eal.does_asset_exist(dst)
        if exists and not force:
            cur = _load(dst)
            if eal.get_metadata_tag(cur, SHA_TAG) == tag_sha:
                out[dst] = {
                    "action": "unchanged",
                    "source": src,
                    "size": [int(cur.blueprint_get_size_x()), int(cur.blueprint_get_size_y())],
                    "sha256": tag_sha,
                }
                continue
        action = "duplicated"
        if exists:
            # Refresh existing duplicated Texture2D in-place to avoid UE redirector collisions when referenced by MIs
            tex = _load(dst)
            action = "refreshed"
        else:
            dup = eal.duplicate_asset(src, dst)
            if dup is None:
                raise RuntimeError(f"duplicate_asset failed: {src} -> {dst}")
            tex = _load(dst)
        if not isinstance(tex, u.Texture2D):
            raise RuntimeError(f"{dst} is not Texture2D")
        tex.modify()
        addr = u.TextureAddress.TA_WRAP if cp["wrap"] else u.TextureAddress.TA_CLAMP
        tex.set_editor_property("address_x", addr)
        tex.set_editor_property("address_y", addr)
        tex.set_editor_property("never_stream", True)
        eal.set_metadata_tag(tex, SHA_TAG, tag_sha)
        if not eal.save_loaded_asset(tex, False):
            raise RuntimeError(f"save duplicated texture failed: {dst}")
        out[dst] = {
            "action": action,
            "source": src,
            "size": [int(tex.blueprint_get_size_x()), int(tex.blueprint_get_size_y())],
            "wrap": bool(cp["wrap"]),
            "role": cp["role"],
            "sha256": tag_sha,
        }
    return out


def ue_import_procedural_textures(force: bool) -> dict:
    eal = u.EditorAssetLibrary
    at = u.AssetToolsHelpers.get_asset_tools()
    disk = ensure_textures_on_disk(force=force)
    out = {}
    for spec in PROCEDURAL_TEXTURE_SPECS:
        asset_path = spec["asset"]
        png_path = disk[asset_path]["png"]
        png_sha = disk[asset_path]["sha256"]
        if eal.does_asset_exist(asset_path) and not force:
            cur = _load(asset_path)
            if eal.get_metadata_tag(cur, SHA_TAG) == png_sha:
                out[asset_path] = {
                    "action": "unchanged",
                    "size": [int(cur.blueprint_get_size_x()), int(cur.blueprint_get_size_y())],
                    "sha256": png_sha,
                }
                continue
        task = u.AssetImportTask()
        task.filename = png_path
        task.destination_path = asset_path.rsplit("/", 1)[0]
        task.destination_name = asset_path.rsplit("/", 1)[-1]
        task.automated = True
        task.replace_existing = True
        task.save = False
        at.import_asset_tasks([task])
        tex = _load(asset_path)
        if not isinstance(tex, u.Texture2D):
            raise RuntimeError(f"{asset_path} did not import as Texture2D")
        tex.modify()
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_DEFAULT)
        tex.set_editor_property("srgb", True)
        tex.set_editor_property("address_x", u.TextureAddress.TA_CLAMP)
        tex.set_editor_property("address_y", u.TextureAddress.TA_CLAMP)
        tex.set_editor_property("never_stream", True)
        eal.set_metadata_tag(tex, SHA_TAG, png_sha)
        if not eal.save_loaded_asset(tex, False):
            raise RuntimeError(f"save procedural texture failed: {asset_path}")
        out[asset_path] = {
            "action": "imported",
            "size": [int(tex.blueprint_get_size_x()), int(tex.blueprint_get_size_y())],
            "sha256": png_sha,
        }
    return out


def _build_weather_cloud_master(force: bool) -> dict:
    """Build M_Weather_Cloud_Translucent: unlit translucent sprite master taking tileable RGB
    T_Clouds.R multiplied by a smooth analytical radial falloff so borders are strictly 0 alpha."""
    eal = u.EditorAssetLibrary
    mel = u.MaterialEditingLibrary
    asset_path = M_WEATHER_CLOUD_TRANSLUCENT
    mat_sha = hashlib.sha256(f"{asset_path}|radial_cloud|v{TOOL_VERSION}".encode("utf-8")).hexdigest()
    m, created = _get_or_create(asset_path, u.Material, u.MaterialFactoryNew())
    if not created and not force and eal.get_metadata_tag(m, SHA_TAG) == mat_sha:
        if bool(m.get_editor_property("used_with_niagara_sprites")):
            return {
                "action": "unchanged",
                "blend_mode": str(m.get_editor_property("blend_mode")),
                "shading_model": str(m.get_editor_property("shading_model")),
                "used_with_niagara_sprites": True,
                "expressions": int(mel.get_num_material_expressions(m)),
                "compile_errors": [],
                "sha256": mat_sha,
            }

    m.modify()
    mel.delete_all_material_expressions(m)
    m.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    m.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    m.set_editor_property("two_sided", True)
    m.set_editor_property("disable_depth_test", False)
    m.set_editor_property("translucency_pass", u.MaterialTranslucencyPass.MTP_AFTER_DOF)
    m.set_editor_property("used_with_niagara_sprites", True)
    mel.set_material_usage(m, u.MaterialUsage.MATUSAGE_NIAGARA_SPRITES)
    if not bool(m.get_editor_property("used_with_niagara_sprites")):
        raise RuntimeError(f"used_with_niagara_sprites remained False on {asset_path}")

    def _conn(src, out_pin, dst, in_pin):
        if mel.connect_material_expressions(src, out_pin, dst, in_pin):
            return
        if out_pin == "RGB" and mel.connect_material_expressions(src, "", dst, in_pin):
            return
        raise RuntimeError(f"Failed to connect {src.get_class().get_name()}.{out_pin!r} -> {dst.get_class().get_name()}.{in_pin!r}")

    pcol = mel.create_material_expression(m, u.MaterialExpressionParticleColor, -1100, -260)
    tex = mel.create_material_expression(m, u.MaterialExpressionTextureSampleParameter2D, -1100, 0)
    tex.set_editor_property("parameter_name", "SpriteTex")
    tex.set_editor_property("texture", _load(f"{TEXTURES_ROOT}/T_Clouds"))
    tex.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_COLOR)

    tint = mel.create_material_expression(m, u.MaterialExpressionVectorParameter, -1100, 260)
    tint.set_editor_property("parameter_name", "Tint")
    tint.set_editor_property("default_value", u.LinearColor(1.0, 1.0, 1.0, 1.0))

    p_em = mel.create_material_expression(m, u.MaterialExpressionScalarParameter, -760, -80)
    p_em.set_editor_property("parameter_name", "EmissiveMul")
    p_em.set_editor_property("default_value", 0.92)

    p_ap = mel.create_material_expression(m, u.MaterialExpressionScalarParameter, -760, 480)
    p_ap.set_editor_property("parameter_name", "AlphaPower")
    p_ap.set_editor_property("default_value", 1.12)

    p_op = mel.create_material_expression(m, u.MaterialExpressionScalarParameter, -380, 480)
    p_op.set_editor_property("parameter_name", "OpacityMul")
    p_op.set_editor_property("default_value", 0.44)

    # Analytical radial mask: t = saturate(1.0 - 4.5 * dot(UV - 0.5, UV - 0.5)); radial = t * t
    # Guarantees radial == 0.0 for r >= 0.471 (zero pixels ever reach quad edge r = 0.50!)
    uv = mel.create_material_expression(m, u.MaterialExpressionTextureCoordinate, -1380, 560)
    half2 = mel.create_material_expression(m, u.MaterialExpressionConstant2Vector, -1380, 680)
    half2.set_editor_property("r", 0.5)
    half2.set_editor_property("g", 0.5)
    sub = mel.create_material_expression(m, u.MaterialExpressionSubtract, -1180, 600)
    _conn(uv, "", sub, "A")
    _conn(half2, "", sub, "B")
    dot_r2 = mel.create_material_expression(m, u.MaterialExpressionDotProduct, -1000, 600)
    _conn(sub, "", dot_r2, "A")
    _conn(sub, "", dot_r2, "B")
    k45 = mel.create_material_expression(m, u.MaterialExpressionConstant, -1000, 720)
    k45.set_editor_property("r", 4.5)
    mul_r2 = mel.create_material_expression(m, u.MaterialExpressionMultiply, -840, 600)
    _conn(dot_r2, "", mul_r2, "A")
    _conn(k45, "", mul_r2, "B")
    inv_r2 = mel.create_material_expression(m, u.MaterialExpressionOneMinus, -680, 600)
    _conn(mul_r2, "", inv_r2, "")
    sat_r = mel.create_material_expression(m, u.MaterialExpressionSaturate, -520, 600)
    _conn(inv_r2, "", sat_r, "")
    radial = mel.create_material_expression(m, u.MaterialExpressionMultiply, -360, 600)
    _conn(sat_r, "", radial, "A")
    _conn(sat_r, "", radial, "B")

    # Emissive: ParticleColor.RGB * Tint.RGB * (0.76 + 0.24 * SpriteTex.R) * EmissiveMul
    k024 = mel.create_material_expression(m, u.MaterialExpressionConstant, -920, -100)
    k024.set_editor_property("r", 0.24)
    k076 = mel.create_material_expression(m, u.MaterialExpressionConstant, -760, -180)
    k076.set_editor_property("r", 0.76)
    s_mul = mel.create_material_expression(m, u.MaterialExpressionMultiply, -760, -40)
    _conn(tex, "R", s_mul, "A")
    _conn(k024, "", s_mul, "B")
    s_add = mel.create_material_expression(m, u.MaterialExpressionAdd, -580, -120)
    _conn(k076, "", s_add, "A")
    _conn(s_mul, "", s_add, "B")

    c1 = mel.create_material_expression(m, u.MaterialExpressionMultiply, -580, -260)
    c2 = mel.create_material_expression(m, u.MaterialExpressionMultiply, -380, -220)
    c3 = mel.create_material_expression(m, u.MaterialExpressionMultiply, -180, -180)
    _conn(pcol, "RGB", c1, "A")
    _conn(tint, "", c1, "B")
    _conn(c1, "", c2, "A")
    _conn(s_add, "", c2, "B")
    _conn(c2, "", c3, "A")
    _conn(p_em, "", c3, "B")

    # Alpha: saturate(pow(SpriteTex.R * radial, AlphaPower) * ParticleColor.A * OpacityMul)
    a_cloud = mel.create_material_expression(m, u.MaterialExpressionMultiply, -200, 360)
    _conn(tex, "R", a_cloud, "A")
    _conn(radial, "", a_cloud, "B")
    a_pow = mel.create_material_expression(m, u.MaterialExpressionPower, -40, 360)
    _conn(a_cloud, "", a_pow, "Base")
    _conn(p_ap, "", a_pow, "Exp")
    a1 = mel.create_material_expression(m, u.MaterialExpressionMultiply, 120, 360)
    _conn(a_pow, "", a1, "A")
    _conn(pcol, "A", a1, "B")
    a2 = mel.create_material_expression(m, u.MaterialExpressionMultiply, 280, 360)
    _conn(a1, "", a2, "A")
    _conn(p_op, "", a2, "B")
    a_sat = mel.create_material_expression(m, u.MaterialExpressionSaturate, 440, 360)
    _conn(a2, "", a_sat, "")

    assert mel.connect_material_property(c3, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    assert mel.connect_material_property(a_sat, "", u.MaterialProperty.MP_OPACITY)

    mel.layout_material_expressions(m)
    compile_errors = []
    stats_out = {}
    compile_mode = "compiled"
    try:
        raw_errs = mel.recompile_material(m)
        compile_errors = [str(e) for e in (raw_errs or [])]
        st = mel.get_statistics(m)
        for sk in ("num_vertex_shader_instructions", "num_pixel_shader_instructions", "num_samplers"):
            try:
                stats_out[sk] = int(st.get_editor_property(sk))
            except Exception:
                pass
    except RuntimeError as exc:
        if "no renderer" in str(exc).lower() or "nullrhi" in str(exc).lower():
            compile_mode = "deferred_nullrhi"
        else:
            raise

    eal.set_metadata_tag(m, SHA_TAG, mat_sha)
    if not eal.save_loaded_asset(m, False):
        raise RuntimeError(f"save master material failed: {asset_path}")

    return {
        "action": "created" if created else "rebuilt",
        "blend_mode": str(m.get_editor_property("blend_mode")),
        "shading_model": str(m.get_editor_property("shading_model")),
        "used_with_niagara_sprites": bool(m.get_editor_property("used_with_niagara_sprites")),
        "expressions": int(mel.get_num_material_expressions(m)),
        "compile_mode": compile_mode,
        "compile_errors": compile_errors,
        "statistics": stats_out,
        "sha256": mat_sha,
    }


def _build_weather_rain_ripple_flat_master(force: bool) -> dict:
    """Build M_Weather_RainRipple_Flat: unlit translucent Niagara sprite master whose
    LWC-safe pure-native WPO flattens every sprite vertex onto the horizontal XY water plane
    (normal = +Z, Z = ParticlePositionWS.z) and smoothly expands the ring over particle lifetime.
    Eliminates tilted / upright billboard bullseyes from every camera angle."""
    eal = u.EditorAssetLibrary
    mel = u.MaterialEditingLibrary
    asset_path = M_WEATHER_RAIN_RIPPLE_FLAT
    mat_sha = hashlib.sha256(f"{asset_path}|flat_xy_wpo_expand|v{TOOL_VERSION}".encode("utf-8")).hexdigest()
    m, created = _get_or_create(asset_path, u.Material, u.MaterialFactoryNew())
    if not created and not force and eal.get_metadata_tag(m, SHA_TAG) == mat_sha:
        if bool(m.get_editor_property("used_with_niagara_sprites")):
            return {
                "action": "unchanged",
                "blend_mode": str(m.get_editor_property("blend_mode")),
                "shading_model": str(m.get_editor_property("shading_model")),
                "used_with_niagara_sprites": True,
                "expressions": int(mel.get_num_material_expressions(m)),
                "compile_errors": [],
                "sha256": mat_sha,
            }

    m.modify()
    mel.delete_all_material_expressions(m)
    m.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    m.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    m.set_editor_property("two_sided", True)
    m.set_editor_property("disable_depth_test", False)
    m.set_editor_property("translucency_pass", u.MaterialTranslucencyPass.MTP_AFTER_DOF)
    m.set_editor_property("used_with_niagara_sprites", True)
    mel.set_material_usage(m, u.MaterialUsage.MATUSAGE_NIAGARA_SPRITES)
    if not bool(m.get_editor_property("used_with_niagara_sprites")):
        raise RuntimeError(f"used_with_niagara_sprites remained False on {asset_path}")

    def _conn(src, out_pin, dst, in_pin):
        if mel.connect_material_expressions(src, out_pin, dst, in_pin):
            return
        if out_pin == "RGB" and mel.connect_material_expressions(src, "", dst, in_pin):
            return
        raise RuntimeError(
            f"Failed to connect {src.get_class().get_name()}.{out_pin!r} -> {dst.get_class().get_name()}.{in_pin!r}"
        )

    pcol = mel.create_material_expression(m, u.MaterialExpressionParticleColor, -1100, -280)
    tex = mel.create_material_expression(m, u.MaterialExpressionTextureSampleParameter2D, -1100, 0)
    tex.set_editor_property("parameter_name", "SpriteTex")
    tex.set_editor_property("texture", _load(T_WEATHER_RAIN_RIPPLE))
    tex.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_COLOR)

    tint = mel.create_material_expression(m, u.MaterialExpressionVectorParameter, -1100, 260)
    tint.set_editor_property("parameter_name", "Tint")
    tint.set_editor_property("default_value", u.LinearColor(1.0, 1.0, 1.0, 1.0))

    p_em = mel.create_material_expression(m, u.MaterialExpressionScalarParameter, -580, -80)
    p_em.set_editor_property("parameter_name", "EmissiveMul")
    p_em.set_editor_property("default_value", 1.08)

    p_ap = mel.create_material_expression(m, u.MaterialExpressionScalarParameter, -760, 440)
    p_ap.set_editor_property("parameter_name", "AlphaPower")
    p_ap.set_editor_property("default_value", 1.0)

    p_op = mel.create_material_expression(m, u.MaterialExpressionScalarParameter, -340, 440)
    p_op.set_editor_property("parameter_name", "OpacityMul")
    p_op.set_editor_property("default_value", 0.66)

    # Emissive: ParticleColor.RGB * SpriteTex.RGB * Tint.RGB * EmissiveMul
    c1 = mel.create_material_expression(m, u.MaterialExpressionMultiply, -780, -240)
    c2 = mel.create_material_expression(m, u.MaterialExpressionMultiply, -580, -220)
    c3 = mel.create_material_expression(m, u.MaterialExpressionMultiply, -340, -180)
    _conn(pcol, "RGB", c1, "A")
    _conn(tex, "RGB", c1, "B")
    _conn(c1, "", c2, "A")
    _conn(tint, "", c2, "B")
    _conn(c2, "", c3, "A")
    _conn(p_em, "", c3, "B")

    # Shared normalized particle lifetime T in [0, 1]
    t_raw = mel.create_material_expression(m, u.MaterialExpressionParticleRelativeTime, -1480, 560)
    t_sat = mel.create_material_expression(m, u.MaterialExpressionSaturate, -1300, 560)
    _conn(t_raw, "", t_sat, "")

    # Smooth ripple life envelope: fade_in = saturate(T * 5.0), fade_out = pow(saturate(1 - T), 1.35)
    k5 = mel.create_material_expression(m, u.MaterialExpressionConstant, -1300, 680)
    k5.set_editor_property("r", 5.0)
    fi_mul = mel.create_material_expression(m, u.MaterialExpressionMultiply, -1100, 620)
    _conn(t_sat, "", fi_mul, "A")
    _conn(k5, "", fi_mul, "B")
    fade_in = mel.create_material_expression(m, u.MaterialExpressionSaturate, -940, 620)
    _conn(fi_mul, "", fade_in, "")

    inv_t = mel.create_material_expression(m, u.MaterialExpressionOneMinus, -1100, 760)
    _conn(t_sat, "", inv_t, "")
    sat_inv_t = mel.create_material_expression(m, u.MaterialExpressionSaturate, -940, 760)
    _conn(inv_t, "", sat_inv_t, "")
    k135 = mel.create_material_expression(m, u.MaterialExpressionConstant, -940, 860)
    k135.set_editor_property("r", 1.35)
    fade_out = mel.create_material_expression(m, u.MaterialExpressionPower, -760, 780)
    _conn(sat_inv_t, "", fade_out, "Base")
    _conn(k135, "", fade_out, "Exp")

    life_alpha = mel.create_material_expression(m, u.MaterialExpressionMultiply, -560, 680)
    _conn(fade_in, "", life_alpha, "A")
    _conn(fade_out, "", life_alpha, "B")

    # Opacity: saturate(pow(SpriteTex.A, AlphaPower) * ParticleColor.A * OpacityMul * life_alpha)
    a_pow = mel.create_material_expression(m, u.MaterialExpressionPower, -560, 340)
    _conn(tex, "A", a_pow, "Base")
    _conn(p_ap, "", a_pow, "Exp")
    a1 = mel.create_material_expression(m, u.MaterialExpressionMultiply, -340, 340)
    _conn(a_pow, "", a1, "A")
    _conn(pcol, "A", a1, "B")
    a2 = mel.create_material_expression(m, u.MaterialExpressionMultiply, -160, 340)
    _conn(a1, "", a2, "A")
    _conn(p_op, "", a2, "B")
    a3 = mel.create_material_expression(m, u.MaterialExpressionMultiply, 20, 360)
    _conn(a2, "", a3, "A")
    _conn(life_alpha, "", a3, "B")
    a_sat = mel.create_material_expression(m, u.MaterialExpressionSaturate, 200, 360)
    _conn(a3, "", a_sat, "")

    # World Position Offset (100% pure-native LWC-safe horizontal XY plane lock + radial expansion):
    # W_final = W + WPO = (ParticlePos.xy + (UV - 0.5) * ParticleSize * lerp(0.28, 1.0, T^0.52), ParticlePos.z)
    ppos = mel.create_material_expression(m, u.MaterialExpressionParticlePositionWS, -1480, 1020)
    wp = mel.create_material_expression(m, u.MaterialExpressionWorldPosition, -1480, 1140)
    offs = getattr(u, "WorldPositionIncludedOffsets", None)
    if offs is not None:
        for enum_name in ("WPT_EXCLUDE_ALL_SHADER_OFFSETS", "WPT_ExcludeAllShaderOffsets"):
            if hasattr(offs, enum_name):
                wp.set_editor_property("world_position_shader_offset", getattr(offs, enum_name))
                break
    diff = mel.create_material_expression(m, u.MaterialExpressionSubtract, -1240, 1080)
    _conn(ppos, "", diff, "A")
    _conn(wp, "", diff, "B")

    diff_xy = mel.create_material_expression(m, u.MaterialExpressionComponentMask, -1040, 1020)
    for ch, on in (("r", True), ("g", True), ("b", False), ("a", False)):
        diff_xy.set_editor_property(ch, on)
    _conn(diff, "", diff_xy, "")

    diff_z = mel.create_material_expression(m, u.MaterialExpressionComponentMask, -1040, 1140)
    for ch, on in (("r", False), ("g", False), ("b", True), ("a", False)):
        diff_z.set_editor_property(ch, on)
    _conn(diff, "", diff_z, "")

    uv = mel.create_material_expression(m, u.MaterialExpressionTextureCoordinate, -1480, 1300)
    half2 = mel.create_material_expression(m, u.MaterialExpressionConstant2Vector, -1480, 1400)
    half2.set_editor_property("r", 0.5)
    half2.set_editor_property("g", 0.5)
    uv_c = mel.create_material_expression(m, u.MaterialExpressionSubtract, -1240, 1340)
    _conn(uv, "", uv_c, "A")
    _conn(half2, "", uv_c, "B")

    psize = mel.create_material_expression(m, u.MaterialExpressionParticleSize, -1240, 1460)
    quad_base = mel.create_material_expression(m, u.MaterialExpressionMultiply, -1040, 1360)
    _conn(uv_c, "", quad_base, "A")
    _conn(psize, "", quad_base, "B")

    k052 = mel.create_material_expression(m, u.MaterialExpressionConstant, -1240, 1580)
    k052.set_editor_property("r", 0.52)
    t_exp = mel.create_material_expression(m, u.MaterialExpressionPower, -1040, 1560)
    _conn(t_sat, "", t_exp, "Base")
    _conn(k052, "", t_exp, "Exp")

    k028 = mel.create_material_expression(m, u.MaterialExpressionConstant, -1040, 1680)
    k028.set_editor_property("r", 0.28)
    k100 = mel.create_material_expression(m, u.MaterialExpressionConstant, -1040, 1760)
    k100.set_editor_property("r", 1.0)
    expand = mel.create_material_expression(m, u.MaterialExpressionLinearInterpolate, -840, 1620)
    _conn(k028, "", expand, "A")
    _conn(k100, "", expand, "B")
    _conn(t_exp, "", expand, "Alpha")

    quad_xy = mel.create_material_expression(m, u.MaterialExpressionMultiply, -640, 1400)
    _conn(quad_base, "", quad_xy, "A")
    _conn(expand, "", quad_xy, "B")

    wpo_xy = mel.create_material_expression(m, u.MaterialExpressionAdd, -420, 1120)
    _conn(diff_xy, "", wpo_xy, "A")
    _conn(quad_xy, "", wpo_xy, "B")

    wpo = mel.create_material_expression(m, u.MaterialExpressionAppendVector, -200, 1140)
    _conn(wpo_xy, "", wpo, "A")
    _conn(diff_z, "", wpo, "B")

    assert mel.connect_material_property(c3, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    assert mel.connect_material_property(a_sat, "", u.MaterialProperty.MP_OPACITY)
    assert mel.connect_material_property(wpo, "", u.MaterialProperty.MP_WORLD_POSITION_OFFSET)

    mel.layout_material_expressions(m)
    compile_errors = []
    stats_out = {}
    compile_mode = "compiled"
    try:
        raw_errs = mel.recompile_material(m)
        compile_errors = [str(e) for e in (raw_errs or [])]
        st = mel.get_statistics(m)
        for sk in ("num_vertex_shader_instructions", "num_pixel_shader_instructions", "num_samplers"):
            try:
                stats_out[sk] = int(st.get_editor_property(sk))
            except Exception:
                pass
    except RuntimeError as exc:
        if "no renderer" in str(exc).lower() or "nullrhi" in str(exc).lower():
            compile_mode = "deferred_nullrhi"
        else:
            raise

    eal.set_metadata_tag(m, SHA_TAG, mat_sha)
    if not eal.save_loaded_asset(m, False):
        raise RuntimeError(f"save master material failed: {asset_path}")

    return {
        "action": "created" if created else "rebuilt",
        "blend_mode": str(m.get_editor_property("blend_mode")),
        "shading_model": str(m.get_editor_property("shading_model")),
        "used_with_niagara_sprites": bool(m.get_editor_property("used_with_niagara_sprites")),
        "expressions": int(mel.get_num_material_expressions(m)),
        "compile_mode": compile_mode,
        "compile_errors": compile_errors,
        "statistics": stats_out,
        "sha256": mat_sha,
    }


def ue_build_materials(force: bool) -> dict:
    eal = u.EditorAssetLibrary
    mel = u.MaterialEditingLibrary
    masters = {
        M_WEATHER_CLOUD_TRANSLUCENT: _build_weather_cloud_master(force=force),
        M_WEATHER_RAIN_RIPPLE_FLAT: _build_weather_rain_ripple_flat_master(force=force),
    }

    mis = {}
    for spec in MI_SPECS:
        asset_path = spec["asset"]
        mi_sha = hashlib.sha256(json.dumps({
            "asset": asset_path,
            "parent": spec["parent"],
            "textures": spec["textures"],
            "scalars": spec["scalars"],
            "vectors": spec["vectors"],
            "toolVersion": TOOL_VERSION,
        }, sort_keys=True).encode("utf-8")).hexdigest()
        mi, created = _get_or_create(asset_path, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
        if not created and not force and eal.get_metadata_tag(mi, SHA_TAG) == mi_sha:
            mis[asset_path] = {"action": "unchanged", "parent": spec["parent"], "sha256": mi_sha}
            continue
        mi.modify()
        mel.set_material_instance_parent(mi, _load(spec["parent"]))
        for k, v in spec["scalars"].items():
            mel.set_material_instance_scalar_parameter_value(mi, k, float(v))
        for k, v in spec["vectors"].items():
            mel.set_material_instance_vector_parameter_value(mi, k, u.LinearColor(*[float(c) for c in v]))
        for k, v in spec["textures"].items():
            mel.set_material_instance_texture_parameter_value(mi, k, _load(v))
        mel.update_material_instance(mi)
        eal.set_metadata_tag(mi, SHA_TAG, mi_sha)
        if not eal.save_loaded_asset(mi, False):
            raise RuntimeError(f"save MI failed: {asset_path}")
        mis[asset_path] = {
            "action": "created" if created else "updated",
            "parent": spec["parent"],
            "textures": spec["textures"],
            "scalars": spec["scalars"],
            "role": spec["role"],
            "sha256": mi_sha,
        }
    return {"masters": masters, "instances": mis}


def _describe(path: str) -> dict:
    return json.loads(u.S08EnvFxAuthoringLibrary.describe_niagara_system(path))


def _find_enabled_sprite_renderers(path: str, desc_resp: dict) -> list[tuple[str, object]]:
    """Locate live NiagaraSpriteRendererProperties UObjects on every enabled emitter of a loaded system."""
    d = desc_resp.get("describe") or {}
    enabled_names = {e.get("name") for e in d.get("emitters", []) if e.get("enabled")}
    # Extract exact emitter UObject paths from describe's script keys:
    # e.g. "/Game/EnvKit/FX/Weather/NS_Weather_RainLight.NS_Weather_RainLight:leaf_3.SpawnScript"
    emitter_prefixes: list[tuple[str, str]] = []
    seen_prefixes: set[str] = set()
    for script_key in (d.get("constants") or {}).keys():
        if ":" not in script_key or "." not in script_key.rsplit(":", 1)[-1]:
            continue
        emitter_prefix = script_key.rsplit(".", 1)[0]
        if emitter_prefix in seen_prefixes:
            continue
        seen_prefixes.add(emitter_prefix)
        em_obj_name = emitter_prefix.rsplit(":", 1)[-1]
        # Match enabled emitters (either exact name or numbered copy like leaf_3 / DirectionalBurst_0)
        if not enabled_names or any(em_obj_name == en or em_obj_name.startswith(en + "_") for en in enabled_names):
            emitter_prefixes.append((em_obj_name, emitter_prefix))
    # Fallback: check exact enabled emitter names directly under system path
    if not emitter_prefixes:
        sys_obj = _obj_path(path)
        for en in sorted(enabled_names):
            emitter_prefixes.append((en, f"{sys_obj}:{en}"))

    found: list[tuple[str, object]] = []
    for em_name, prefix in emitter_prefixes:
        for idx in range(4):
            obj = u.find_object(None, f"{prefix}.NiagaraSpriteRendererProperties_{idx}")
            if obj is not None:
                found.append((em_name, obj))
    return found


def _set_sprite_facing(path: str, desired_facing: str) -> dict[str, str]:
    """Set NiagaraSpriteRendererProperties.facing_mode on all enabled emitters BEFORE TuneNiagaraSystem compiles."""
    enum_val = getattr(u.NiagaraSpriteFacingMode, desired_facing, None)
    if enum_val is None:
        raise RuntimeError(f"Unknown NiagaraSpriteFacingMode: {desired_facing}")
    desc = _describe(path)
    renderers = _find_enabled_sprite_renderers(path, desc)
    if not renderers:
        raise RuntimeError(f"No NiagaraSpriteRendererProperties found on {path}")
    updated: dict[str, str] = {}
    for em_name, sp in renderers:
        sp.modify()
        sp.set_editor_property("facing_mode", enum_val)
        updated[em_name] = str(sp.get_editor_property("facing_mode"))
    sys_asset = _load(path)
    sys_asset.modify()
    if not u.EditorAssetLibrary.save_loaded_asset(sys_asset, False):
        raise RuntimeError(f"save_loaded_asset after sprite facing_mode failed: {path}")
    return updated


def _read_sprite_facing(path: str, desc_resp: dict) -> dict[str, str]:
    renderers = _find_enabled_sprite_renderers(path, desc_resp)
    return {em_name: str(sp.get_editor_property("facing_mode")) for em_name, sp in renderers}


def _verify_system_describe(path: str, desc_resp: dict, kind: str, desired_facing: str) -> tuple[list[str], dict[str, str]]:
    issues = []
    d = desc_resp.get("describe") or {}
    if not d:
        return [f"describe failed: {desc_resp.get('error')}"], {}
    if not d.get("determinism"):
        issues.append("system determinism off")
    if int(d.get("randomSeed", 0)) == 0:
        issues.append("system randomSeed is 0")
    if abs(float(d.get("warmupTime", -1.0))) > 1e-6:
        issues.append(f"warmupTime != 0 ({d.get('warmupTime')})")
    enabled_emitters = 0
    for e in d.get("emitters", []):
        if not e.get("enabled"):
            continue
        enabled_emitters += 1
        if e.get("simTarget") != "cpu":
            issues.append(f"emitter {e.get('name')}: simTarget={e.get('simTarget')}")
        if not e.get("determinism"):
            issues.append(f"emitter {e.get('name')}: determinism off")
        for r in e.get("renderers", []):
            if r.get("enabled") and (r.get("light") or r.get("component")):
                issues.append(f"emitter {e.get('name')}: enabled forbidden renderer {r.get('class')}")
    if enabled_emitters == 0:
        issues.append("no enabled emitters")
    if kind == "burst":
        by_name = {e.get("name"): e.get("enabled") for e in d.get("emitters", [])}
        if by_name.get("LocationBasedRibbon"):
            issues.append("LocationBasedRibbon still enabled on burst")
        if not by_name.get("DirectionalBurst"):
            issues.append("DirectionalBurst emitter not enabled on burst")

    facing_map = _read_sprite_facing(path, desc_resp)
    if not facing_map:
        issues.append("no enabled NiagaraSpriteRendererProperties found for spriteFacing check")
    else:
        for em_name, actual in facing_map.items():
            if not actual.endswith(desired_facing) and desired_facing not in actual:
                issues.append(f"emitter {em_name}: spriteFacing={actual} != {desired_facing}")

    asset = _load(path)
    et = asset.get_editor_property("effect_type")
    if et is None or not str(et.get_path_name()).startswith(EFFECT_TYPE_PATH):
        issues.append(f"effect_type mismatch: {et}")
    fb = asset.get_editor_property("fixed_bounds")
    if (
        fb.min.x > FIXED_BOUNDS_MIN[0] + 1.0
        or fb.min.y > FIXED_BOUNDS_MIN[1] + 1.0
        or fb.min.z > FIXED_BOUNDS_MIN[2] + 1.0
        or fb.max.x < FIXED_BOUNDS_MAX[0] - 1.0
        or fb.max.y < FIXED_BOUNDS_MAX[1] - 1.0
        or fb.max.z < FIXED_BOUNDS_MAX[2] - 1.0
    ):
        issues.append(f"fixed_bounds does not cover required box: min={fb.min} max={fb.max}")
    return issues, facing_map


def ue_build_systems(specs: list[dict], force: bool) -> tuple[dict, bool]:
    eal = u.EditorAssetLibrary
    at = u.AssetToolsHelpers.get_asset_tools()
    if not hasattr(u, "S08EnvFxAuthoringLibrary"):
        return {"error": "US08EnvFxAuthoringLibrary missing in editor build"}, False

    effect_type = _load(EFFECT_TYPE_PATH)
    fixed_box = u.Box(
        min=u.Vector(*FIXED_BOUNDS_MIN),
        max=u.Vector(*FIXED_BOUNDS_MAX),
    )

    out = {}
    all_ok = True
    for spec in specs:
        name = spec["name"]
        dst = spec["target"]
        src = spec["donor"]
        sha = spec_sha256(spec)
        seed = crc_seed(name)
        emit_seed = crc_seed(name + ":emit")
        entry: dict = {
            "name": name,
            "kind": spec["kind"],
            "donor": src,
            "target": dst,
            "specSha256": sha,
            "seed": seed,
            "estParticles": spec["estParticles"],
            "role": spec["role"],
        }
        out[name] = entry
        try:
            action = "built"
            exists = eal.does_asset_exist(dst)
            existing_sha = ""
            existing_donor = ""
            if exists:
                cur = _load(dst)
                existing_sha = str(eal.get_metadata_tag(cur, SHA_TAG) or "")
                existing_donor = str(eal.get_metadata_tag(cur, DONOR_TAG) or "")
                if not force and existing_sha == sha and (not existing_donor or existing_donor == src):
                    action = "unchanged"
            if action == "built":
                need_duplicate = (not exists) or (existing_donor and existing_donor != src)
                if need_duplicate:
                    if exists:
                        if not eal.delete_asset(dst):
                            raise RuntimeError(f"delete_asset refused for {dst}; delete .uasset and rerun")
                        u.SystemLibrary.collect_garbage()
                    folder, short_name = dst.rsplit("/", 1)
                    if src.startswith("/Game/"):
                        dup = eal.duplicate_asset(src, dst)
                    else:
                        src_asset = _load(src)
                        dup = at.duplicate_asset(short_name, folder, src_asset)
                    if dup is None:
                        raise RuntimeError(f"duplicate_asset {src} -> {dst} failed")
                else:
                    dup = _load(dst)
                    action = "updated"

                dup.modify()
                dup.set_editor_property("determinism", True)
                dup.set_editor_property("random_seed", seed)
                dup.set_editor_property("warmup_time", 0.0)
                dup.set_editor_property("effect_type", effect_type)
                dup.set_editor_property("fixed_bounds", fixed_box)
                if spec["kind"] == "burst":
                    try:
                        dup.set_editor_property("pool_prime_size", 2)
                    except Exception:
                        pass
                eal.save_loaded_asset(dup, False)

                desired_facing = spec.get("spriteFacing", "AUTOMATIC")
                entry["spriteFacingApplied"] = _set_sprite_facing(dst, desired_facing)

                tune_spec = dict(spec["tune"])
                tune_spec["emitterSeedBase"] = emit_seed
                tune_res = json.loads(u.S08EnvFxAuthoringLibrary.tune_niagara_system(dst, json.dumps(tune_spec)))
                entry["tune"] = {
                    k: tune_res.get(k)
                    for k in (
                        "ok",
                        "compiled",
                        "errors",
                        "unmatchedRules",
                        "emitters",
                        "lightRenderersDisabled",
                        "componentRenderersDisabled",
                        "spriteMaterialsSet",
                        "spriteAlignmentsSet",
                        "constants",
                        "user",
                    )
                }
                if not tune_res.get("ok") or not tune_res.get("compiled"):
                    raise RuntimeError(f"TuneNiagaraSystem failed: {tune_res.get('errors')}")
                if tune_res.get("unmatchedRules"):
                    raise RuntimeError(f"Unmatched constant rules on {name}: {tune_res.get('unmatchedRules')}")

                sys_asset = _load(dst)
                sys_asset.modify()
                sys_asset.set_editor_property("effect_type", effect_type)
                sys_asset.set_editor_property("fixed_bounds", fixed_box)
                eal.set_metadata_tag(sys_asset, SHA_TAG, sha)
                eal.set_metadata_tag(sys_asset, DONOR_TAG, src)
                if not eal.save_loaded_asset(sys_asset, False):
                    raise RuntimeError(f"save_loaded_asset failed for {dst}")

            desc = _describe(dst)
            desired_facing = spec.get("spriteFacing", "AUTOMATIC")
            issues, facing_map = _verify_system_describe(dst, desc, spec["kind"], desired_facing)
            d = desc.get("describe") or {}
            fb = _load(dst).get_editor_property("fixed_bounds")
            entry["action"] = action
            entry["verifyIssues"] = issues
            entry["ok"] = len(issues) == 0
            entry["effectType"] = EFFECT_TYPE_PATH
            entry["fixedBounds"] = {
                "min": [round(float(fb.min.x), 1), round(float(fb.min.y), 1), round(float(fb.min.z), 1)],
                "max": [round(float(fb.max.x), 1), round(float(fb.max.y), 1), round(float(fb.max.z), 1)],
            }
            entry["spriteMaterial"] = next(iter((spec["tune"].get("spriteMaterials") or {}).values()), None)
            entry["spriteAlignment"] = spec["tune"].get("spriteAlignment", "unaligned")
            entry["spriteFacing"] = desired_facing
            entry["spriteFacingVerified"] = facing_map
            entry["supportedUserParams"] = {
                k: {"type": v.get("type"), "default": v.get("value")}
                for k, v in sorted((d.get("user") or {}).items())
            }
            entry["describe"] = {
                "determinism": d.get("determinism"),
                "randomSeed": d.get("randomSeed"),
                "warmupTime": d.get("warmupTime"),
                "emitters": d.get("emitters"),
                "userCount": len(d.get("user") or {}),
            }
            if spec["kind"] == "burst":
                key_consts = {}
                for _, cdict in (d.get("constants") or {}).items():
                    for cname, cval in cdict.items():
                        if any(
                            tok in cname
                            for tok in (
                                "SpawnBurst_Instantaneous.Spawn Count",
                                "SpawnBurst_Instantaneous.Loop Count Limit",
                                "SpawnBurst_Instantaneous.Spawn Time",
                                "InitializeParticle.Color",
                                "InitializeParticle.Lifetime",
                                "InitializeParticle.Sprite Size",
                                "AddVelocityInCone.Cone",
                                "RandomRangeFloat002.M",
                                "GravityForce.Gravity",
                                "ScaleSpriteSizeBySpeed",
                                "EmitterState.MaxDistance",
                                "EmitterState.Loop Duration",
                            )
                        ):
                            key_consts[cname] = cval.get("value")
                entry["burstConstants"] = key_consts
            all_ok = all_ok and entry["ok"]
        except Exception as exc:
            entry["action"] = "failed"
            entry["ok"] = False
            entry["error"] = f"{type(exc).__name__}: {exc}"
            entry["traceback"] = traceback.format_exc()
            all_ok = False
    return out, all_ok


def ue_audit_concept_paste_graph5() -> dict:
    """Verify M_ConceptPaste and MI_ConceptPaste_Anim are built at Graph 5 with exact identity defaults."""
    eal = u.EditorAssetLibrary
    mel = u.MaterialEditingLibrary
    issues = []
    mat = _load(CONCEPT_MAT_PATH)
    mi = _load(CONCEPT_ANIM_MI_PATH)
    mat_ver = str(eal.get_metadata_tag(mat, CONCEPT_GRAPH_TAG) or "")
    mi_ver = str(eal.get_metadata_tag(mi, CONCEPT_GRAPH_TAG) or "")
    if mat_ver != EXPECTED_CONCEPT_GRAPH:
        issues.append(f"M_ConceptPaste {CONCEPT_GRAPH_TAG}={mat_ver!r} != {EXPECTED_CONCEPT_GRAPH!r}")
    if mi_ver != EXPECTED_CONCEPT_GRAPH:
        issues.append(f"MI_ConceptPaste_Anim {CONCEPT_GRAPH_TAG}={mi_ver!r} != {EXPECTED_CONCEPT_GRAPH!r}")
    vec_names = sorted(str(n) for n in mel.get_vector_parameter_names(mat))
    sca_names = sorted(str(n) for n in mel.get_scalar_parameter_names(mat))
    for req_v in ("WeatherTint",):
        if req_v not in vec_names:
            issues.append(f"M_ConceptPaste missing vector param {req_v}")
    for req_s in ("WeatherFlash", "WeatherWetness"):
        if req_s not in sca_names:
            issues.append(f"M_ConceptPaste missing scalar param {req_s}")
    tint_def = mel.get_material_default_vector_parameter_value(mat, "WeatherTint")
    flash_def = float(mel.get_material_default_scalar_parameter_value(mat, "WeatherFlash"))
    wet_def = float(mel.get_material_default_scalar_parameter_value(mat, "WeatherWetness"))
    tint_list = [round(float(tint_def.r), 4), round(float(tint_def.g), 4), round(float(tint_def.b), 4), round(float(tint_def.a), 4)]
    if tint_list != [1.0, 1.0, 1.0, 1.0]:
        issues.append(f"WeatherTint default {tint_list} != [1,1,1,1]")
    if abs(flash_def) > 1e-6:
        issues.append(f"WeatherFlash default {flash_def} != 0.0")
    if abs(wet_def) > 1e-6:
        issues.append(f"WeatherWetness default {wet_def} != 0.0")
    use_anim = bool(mel.get_material_instance_static_switch_parameter_value(mi, "UseAnim"))
    if not use_anim:
        issues.append("MI_ConceptPaste_Anim static switch UseAnim is False")
    return {
        "ok": len(issues) == 0,
        "issues": issues,
        "material": CONCEPT_MAT_PATH,
        "animInstance": CONCEPT_ANIM_MI_PATH,
        "graphVersion": mat_ver,
        "animInstanceGraphVersion": mi_ver,
        "useAnimOnInstance": use_anim,
        "weatherDefaults": {
            "WeatherTint": tint_list,
            "WeatherFlash": flash_def,
            "WeatherWetness": wet_def,
        },
    }


# ======================================================================================
# 5. Concurrency Lock Helper (shared C:\tmp\unmatched-ue-cmd.lock)
# ======================================================================================
def _pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    h = ctypes.windll.kernel32.OpenProcess(0x00101000, False, pid)
    if not h:
        return False
    try:
        code = ctypes.c_ulong()
        if ctypes.windll.kernel32.GetExitCodeProcess(h, ctypes.byref(code)):
            return code.value == 259
        return True
    finally:
        ctypes.windll.kernel32.CloseHandle(h)


def _acquire_ue_lock(owner: str = "weather-vfx-builder", timeout_s: float = 900.0) -> None:
    LOCK_PATH.parent.mkdir(parents=True, exist_ok=True)
    deadline = time.time() + timeout_s
    while True:
        try:
            fd = os.open(str(LOCK_PATH), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            try:
                os.write(fd, json.dumps({"pid": os.getpid(), "owner": owner, "ts": time.time()}).encode("utf-8"))
            finally:
                os.close(fd)
            return
        except FileExistsError:
            try:
                age = time.time() - LOCK_PATH.stat().st_mtime
                raw = LOCK_PATH.read_text(encoding="utf-8", errors="ignore").strip()
                stale = age > 900.0
                if not stale and age > 10.0 and raw:
                    pid = None
                    try:
                        pid = int(json.loads(raw).get("pid", 0))
                    except Exception:
                        if raw.isdigit():
                            pid = int(raw)
                    if pid and not _pid_alive(pid):
                        stale = True
                if stale:
                    try:
                        LOCK_PATH.unlink()
                    except FileNotFoundError:
                        pass
                    continue
            except FileNotFoundError:
                continue
            if time.time() > deadline:
                raise TimeoutError(f"Timed out waiting for lock {LOCK_PATH}")
            print(f"[lock] waiting on {LOCK_PATH}...", flush=True)
            time.sleep(2.0)


def _release_ue_lock() -> None:
    try:
        LOCK_PATH.unlink()
    except FileNotFoundError:
        pass


def launch_ue_locked(argv_forward: list[str], uproject: str, nullrhi: bool = False, specs_for_force: list[dict] | None = None) -> int:
    force = "--force" in argv_forward
    ensure_textures_on_disk(force=force)
    script_arg = Path(__file__).resolve().as_posix()
    if argv_forward:
        script_arg += " " + " ".join(argv_forward)
    _acquire_ue_lock()
    try:
        if force and specs_for_force:
            for s in specs_for_force:
                p = uasset_disk_path(s["target"])
                if p.is_file():
                    p.unlink()
        cmd = [
            str(UE_CMD),
            uproject,
            "-run=pythonscript",
            f"-script={script_arg}",
            "-unattended",
            "-nosplash",
            "-nullrhi" if nullrhi else "-AllowCommandletRendering",
            "-nosound",
            "-nop4",
            "-ini:EditorPerProjectUserSettings:[/Script/ModelContextProtocol.ModelContextProtocolSettings]:bAutoStartServer=False",
            "-stdout",
        ]
        print("[weather-vfx] exec:", " ".join(cmd), flush=True)
        t0 = time.time()
        res = subprocess.run(
            cmd,
            cwd=str(REPO),
            capture_output=True,
            text=True,
            errors="replace",
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        dt = time.time() - t0
        print(f"[weather-vfx] UE exit={res.returncode} elapsed={dt:.1f}s", flush=True)
        for line in res.stdout.splitlines():
            if any(k in line for k in ("WEATHER-VFX-", "Error:", "Traceback", "Exception")):
                print(line, flush=True)
        if res.returncode != 0 and res.stderr:
            print(res.stderr[-2000:], flush=True)
        return res.returncode
    finally:
        _release_ue_lock()


# ======================================================================================
# 6. Entrypoint
# ======================================================================================
def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Build & audit the 12 CPU Niagara Weather VFX systems (UE 5.9)")
    ap.add_argument("--check", action="store_true", help="Plain Python offline validation")
    ap.add_argument("--gen-textures", action="store_true", help="Generate procedural RGBA PNGs to C:/tmp/weather-vfx-tex")
    ap.add_argument("--run-ue", action="store_true", help="Plain Python: acquire lock & run under UnrealEditor-Cmd")
    ap.add_argument("--nullrhi", action="store_true", help="With --run-ue: pass -nullrhi instead of -AllowCommandletRendering")
    ap.add_argument("--uproject", default=str(DEFAULT_UPROJECT), help="Path to .uproject for --run-ue")
    ap.add_argument("--force", action="store_true", help="Force rebuild of textures, materials, and systems")
    ap.add_argument("--only", default="", help="Comma-separated NS_Weather_* subset")
    ap.add_argument("--report", default=str(DEFAULT_REPORT), help="JSON audit report output path")
    args = ap.parse_args(argv)

    if args.run_ue and u is None:
        only_list = [n.strip() for n in args.only.split(",") if n.strip()]
        sel_specs = [s for s in WEATHER_SYSTEM_SPECS if not only_list or s["name"] in only_list]
        fwd = []
        if args.force:
            fwd.append("--force")
        if args.only:
            fwd.extend(["--only", args.only])
        if args.report != str(DEFAULT_REPORT):
            fwd.extend(["--report", args.report])
        return launch_ue_locked(fwd, args.uproject, nullrhi=args.nullrhi, specs_for_force=sel_specs)

    only = [n.strip() for n in args.only.split(",") if n.strip()]
    known = {s["name"] for s in WEATHER_SYSTEM_SPECS}
    unknown = [n for n in only if n not in known]
    if unknown:
        print(f"WEATHER-VFX-ERROR unknown systems {unknown}; known: {sorted(known)}")
        return 2
    specs = [s for s in WEATHER_SYSTEM_SPECS if not only or s["name"] in only]

    started = time.time()
    errors, warnings = validate_specs_offline(specs)
    mode = "check" if (args.check or u is None) else "build"

    report: dict = {
        "schema": "unmatched.weather-vfx-report/1",
        "tool": "tools/art/diorama/ue_build_weather_vfx.py",
        "toolVersion": TOOL_VERSION,
        "mode": mode,
        "weatherRoot": WEATHER_ROOT,
        "effectType": EFFECT_TYPE_PATH,
        "fixedBounds": {"min": list(FIXED_BOUNDS_MIN), "max": list(FIXED_BOUNDS_MAX)},
        "counts": {
            "packTexturesCopied": len(PACK_TEXTURE_COPIES),
            "proceduralTextures": len(PROCEDURAL_TEXTURE_SPECS),
            "masters": 2,
            "materialInstances": len(MI_SPECS),
            "systems": len(specs),
        },
        "errors": errors,
        "warnings": warnings,
    }

    if args.gen_textures and mode == "check":
        report["generatedTextures"] = ensure_textures_on_disk(force=args.force)

    ok = len(errors) == 0
    if mode == "build" and ok:
        report["engine"] = str(u.SystemLibrary.get_engine_version())
        try:
            report["packTextures"] = ue_duplicate_pack_textures(force=args.force)
            report["proceduralTextures"] = ue_import_procedural_textures(force=args.force)
            report["materials"] = ue_build_materials(force=args.force)
            mat_compile_errs = [
                f"{k}: {v.get('compile_errors')}"
                for k, v in report["materials"]["masters"].items()
                if v.get("compile_errors")
            ]
            if mat_compile_errs:
                errors.extend(mat_compile_errs)
                ok = False

            systems_out, sys_ok = ue_build_systems(specs, force=args.force)
            report["systems"] = systems_out
            ok = ok and sys_ok

            supported_summary: dict[str, dict[str, dict]] = {}
            for s in WEATHER_SYSTEM_SPECS:
                if s["name"] in systems_out and systems_out[s["name"]].get("ok"):
                    supported_summary[s["name"]] = systems_out[s["name"]].get("supportedUserParams") or {}
            report["supportedUserParamsBySystem"] = supported_summary

            cp_audit = ue_audit_concept_paste_graph5()
            report["conceptPasteGraph5"] = cp_audit
            if not cp_audit.get("ok"):
                errors.extend(cp_audit.get("issues") or [])
                ok = False

            expected_assets = (
                [c["dst"] for c in PACK_TEXTURE_COPIES]
                + [t["asset"] for t in PROCEDURAL_TEXTURE_SPECS]
                + [M_WEATHER_CLOUD_TRANSLUCENT, M_WEATHER_RAIN_RIPPLE_FLAT]
                + [m["asset"] for m in MI_SPECS]
                + [s["target"] for s in specs]
            )
            missing_disk = [a for a in expected_assets if not uasset_disk_path(a).is_file()]
            report["diskVerification"] = {
                "expected": len(expected_assets),
                "present": len(expected_assets) - len(missing_disk),
                "missing": missing_disk,
                "ok": len(missing_disk) == 0,
            }
            ok = ok and (len(missing_disk) == 0)
        except Exception as exc:
            ok = False
            errors.append(f"{type(exc).__name__}: {exc}")
            report["traceback"] = traceback.format_exc()

    report["ok"] = ok
    report["seconds"] = round(time.time() - started, 2)

    if mode == "build" or args.report != str(DEFAULT_REPORT):
        rp = Path(args.report)
        rp.parent.mkdir(parents=True, exist_ok=True)
        rp.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(f"WEATHER-VFX-RESULT ok={ok} mode={mode} systems={len(specs)} elapsed={report['seconds']}s")
    if errors:
        for e in errors:
            print("WEATHER-VFX-ERROR", e)
    return 0 if ok else 1


if __name__ == "__main__":
    rc = main(sys.argv[1:])
    if u is None:
        sys.exit(rc)
    elif rc != 0:
        raise RuntimeError("Weather VFX build failed; see WEATHER-VFX-ERROR / docs/art-pipeline/weather-vfx-report.json")
