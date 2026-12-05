"""29-Map Diorama Niagara VFX Library Builder (UE 5.9).

Builds and verifies all custom particle textures (5), master materials (2), 7 sprite Material
Instances, 12 Ambient Diorama Niagara Systems (/Game/EnvKit/FX/Diorama/NS_Diorama_*), and 15
One-Shot Interactive Burst Niagara Systems (/Game/EnvKit/FX/Diorama/Bursts/NS_Burst_*).

Modes:
  1. Plain Python validation & texture preview:
       python tools/art/diorama/ue_build_diorama_vfx.py --check [--gen-textures]
  2. Plain Python locked UE 5.9 runner (acquires C:\\tmp\\unmatched-ue-cmd.lock):
       python tools/art/diorama/ue_build_diorama_vfx.py --run-ue [--force] [--only NS_...]
  3. Direct UnrealEditor-Cmd execution (-run=pythonscript):
       UnrealEditor-Cmd.exe unreal/Unmatched/Unmatched.uproject -run=pythonscript
           -script="tools/art/diorama/ue_build_diorama_vfx.py [--force] [--only ...]"
           -unattended -nosplash -nullrhi -nop4

All 27 Niagara systems enforce:
  - SimTarget = CPUSim (zero GPU sims)
  - System + Emitter bDeterminism = True, fixed CRC32 RandomSeed, WarmupTime = 0.0
  - disableLightRenderers = True & disableComponentRenderers = True (0 dynamic lights)
  - effect_type = /Game/S08/FX/EffectTypes/NET_UM_Board
  - fixed_bounds = [-220, -220, -220] .. [+220, +220, +220] UU
  - Sprite materials honoring ParticleColor.RGB & ParticleColor.A (never M_FX_Print)
  - Full DescribeNiagaraSystem audit + User.* parameter contract verification against
    docs/art-pipeline/map-vfx-interactivity-29/map-vfx-specs.json

Report output:
  docs/art-pipeline/map-vfx-interactivity-29/diorama-vfx-report.json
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
SPECS_JSON = REPO / "docs/art-pipeline/map-vfx-interactivity-29/map-vfx-specs.json"
DEFAULT_REPORT = REPO / "docs/art-pipeline/map-vfx-interactivity-29/diorama-vfx-report.json"
TEX_WORK_DIR = Path(r"C:\tmp\diorama-vfx-tex")
LOCK_PATH = Path(r"C:\tmp\unmatched-ue-cmd.lock")
UE_CMD = Path(r"C:\Program Files\Epic Games\UE_5.9\Engine\Binaries\Win64\UnrealEditor-Cmd.exe")
DEFAULT_UPROJECT = REPO / "unreal/Unmatched/Unmatched.uproject"

TOOL_VERSION = "4"
DIORAMA_ROOT = "/Game/EnvKit/FX/Diorama"
BURSTS_ROOT = DIORAMA_ROOT + "/Bursts"
TEXTURES_ROOT = DIORAMA_ROOT + "/Textures"
EFFECT_TYPE_PATH = "/Game/S08/FX/EffectTypes/NET_UM_Board"
FIXED_BOUNDS_HALF = 220.0
SHA_TAG = "DioramaVfxSpecSha256"
DONOR_TAG = "DioramaVfxDonor"

DONOR_FIREFLIES = "/Game/EnvKit/FX/NS_Env_Fireflies"
DONOR_FIRE_EMBERS = "/Game/EnvKit/FX/NS_Env_FireEmbers"
DONOR_FALLS_SPRAY = "/Game/EnvKit/FX/NS_Env_FallsSpray"
DONOR_CHERRY_PETALS = "/Game/EnvKit/FX/NS_Env_CherryPetals"
DONOR_LEAF = "/Game/FreeParticle_SoftTofu/Niagara/NS_leaf"
DONOR_DIR_BURST = "/Niagara/DefaultAssets/Templates/Systems/DirectionalBurst"

M_TRANSLUCENT = f"{DIORAMA_ROOT}/M_Diorama_Particle_Translucent"
M_ADDITIVE = f"{DIORAMA_ROOT}/M_Diorama_Particle_Additive"
M_SOFTTOFU_LEAF = "/Game/FreeParticle_SoftTofu/Material/M_Leaf"
T_SOFTTOFU_LEAF = "/Game/FreeParticle_SoftTofu/Texture/T_Leaf_Tuto"

MI_SOFT_GLOW = f"{DIORAMA_ROOT}/MI_Diorama_SoftGlow"
MI_SOFT_GLOW_ADD = f"{DIORAMA_ROOT}/MI_Diorama_SoftGlow_Add"
MI_SOFT_SMOKE = f"{DIORAMA_ROOT}/MI_Diorama_SoftSmoke"
MI_RAIN_STREAK = f"{DIORAMA_ROOT}/MI_Diorama_RainStreak"
MI_SPARK_STREAK = f"{DIORAMA_ROOT}/MI_Diorama_SparkStreak"
MI_LEAF_PETAL = f"{DIORAMA_ROOT}/MI_Diorama_LeafPetal"
MI_SAKURA_PETAL = f"{DIORAMA_ROOT}/MI_Diorama_SakuraPetal"

T_SOFT_GLOW = f"{TEXTURES_ROOT}/T_Diorama_SoftGlow"
T_SOFT_SMOKE = f"{TEXTURES_ROOT}/T_Diorama_SoftSmoke"
T_RAIN_STREAK = f"{TEXTURES_ROOT}/T_Diorama_RainStreak"
T_SPARK_STREAK = f"{TEXTURES_ROOT}/T_Diorama_SparkStreak"
T_SAKURA_PETAL = f"{TEXTURES_ROOT}/T_Diorama_SakuraPetal"


def crc_seed(name: str) -> int:
    return zlib.crc32(name.encode("utf-8")) & 0x7FFFFFFF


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
        raw.append(0)  # filter type 0 (None)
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


def _fbm(x: float, y: float, seed: int) -> float:
    val = 0.0
    amp = 0.55
    freq = 1.0
    for oct_i in range(4):
        val += amp * _vnoise(x * freq, y * freq, seed + oct_i * 97)
        freq *= 2.07
        amp *= 0.5
    return val


def gen_soft_glow_rgba(size: int = 256) -> bytes:
    """Soft luminous radial orb: crisp hot core + smooth feathered halo, zero quad border."""
    buf = bytearray(size * size * 4)
    inv = 2.0 / (size - 1)
    idx = 0
    for py in range(size):
        ny = py * inv - 1.0
        for px in range(size):
            nx = px * inv - 1.0
            r = math.hypot(nx, ny)
            edge = 1.0 - _smoothstep(0.62, 0.96, r)
            core = math.exp(-((r / 0.24) ** 2))
            halo = math.exp(-((r / 0.52) ** 2))
            alpha = _clamp01((0.68 * core + 0.38 * halo) * edge)
            # Subtle bright core shading (pure white at center, gentle 0.88 at halo)
            lum = _clamp01(0.86 + 0.14 * core)
            v = int(round(lum * 255.0))
            a = int(round(alpha * 255.0))
            buf[idx] = v
            buf[idx + 1] = v
            buf[idx + 2] = v
            buf[idx + 3] = a
            idx += 4
    return bytes(buf)


def gen_soft_smoke_rgba(size: int = 256) -> bytes:
    """Organic diffused multi-lobe cloud puff with soft radial feather and subtle volumetric depth."""
    buf = bytearray(size * size * 4)
    inv = 2.0 / (size - 1)
    # 5 soft overlapping billowing sub-lobes for an organic smoke/steam silhouette
    lobes = (
        (0.00, 0.02, 0.50, 1.00),
        (-0.22, -0.14, 0.38, 0.72),
        (0.24, -0.08, 0.36, 0.70),
        (-0.15, 0.20, 0.35, 0.65),
        (0.18, 0.18, 0.34, 0.62),
    )
    idx = 0
    for py in range(size):
        ny = py * inv - 1.0
        for px in range(size):
            nx = px * inv - 1.0
            r = math.hypot(nx, ny)
            outer_mask = 1.0 - _smoothstep(0.58, 0.94, r)
            if outer_mask <= 0.0:
                buf[idx] = 220
                buf[idx + 1] = 220
                buf[idx + 2] = 220
                buf[idx + 3] = 0
                idx += 4
                continue
            density = 0.0
            for lx, ly, lr, lw in lobes:
                d = math.hypot(nx - lx, ny - ly) / lr
                density += lw * math.exp(-d * d * 1.85)
            # Smooth saturation (no hard max-lobe creases!)
            billow = 1.0 - math.exp(-density * 1.15)
            n = _fbm((nx + 1.5) * 2.6, (ny + 1.5) * 2.6, seed=4207)
            cloud = billow * (0.58 + 0.62 * n) * outer_mask
            alpha = _clamp01(cloud ** 1.15)
            # Gentle top-left volumetric shading so smoke/steam puffs read softly in 3D
            shade = _clamp01(0.86 + 0.10 * n - 0.05 * ny)
            v = int(round(shade * 255.0))
            a = int(round(alpha * 255.0))
            buf[idx] = v
            buf[idx + 1] = v
            buf[idx + 2] = v
            buf[idx + 3] = a
            idx += 4
    return bytes(buf)


def gen_rain_streak_rgba(size: int = 256) -> bytes:
    """Clean vertically-angled thin raindrop streak (7 deg slant) with bright head & gossamer tail."""
    buf = bytearray(size * size * 4)
    inv = 2.0 / (size - 1)
    # Slight 7-degree slant so rain looks immediately crisp even before velocity alignment,
    # while remaining tightly aligned with velocity vectors when velocity alignment is enabled.
    ang = math.radians(7.0)
    ca, sa = math.cos(ang), math.sin(ang)
    idx = 0
    for py in range(size):
        ny = py * inv - 1.0  # -1 = top, +1 = bottom
        for px in range(size):
            nx = px * inv - 1.0
            rx = nx * ca - ny * sa
            ry = nx * sa + ny * ca
            # Vertical envelope: head near bottom (ry = +0.58), tapering smoothly to tail at top (-0.82)
            t = _clamp01((ry + 0.86) / 1.62)  # 0 at top tail, 1 at bottom tip
            length_env = _smoothstep(-0.88, -0.25, ry) * (1.0 - _smoothstep(0.55, 0.86, ry))
            # Width tapers from razor-thin tail (0.04) to teardrop head (0.115)
            half_w = 0.042 + 0.075 * (t ** 1.35)
            radial = math.exp(-((rx / half_w) ** 2) * 1.9)
            # Edge safety margin so zero pixels touch quad boundary
            border = (1.0 - _smoothstep(0.86, 0.98, abs(nx))) * (1.0 - _smoothstep(0.88, 0.98, abs(ny)))
            alpha = _clamp01(radial * length_env * border * (0.45 + 0.65 * t))
            lum = _clamp01(0.78 + 0.22 * (radial * t))
            v = int(round(lum * 255.0))
            a = int(round(alpha * 255.0))
            buf[idx] = v
            buf[idx + 1] = v
            buf[idx + 2] = v
            buf[idx + 3] = a
            idx += 4
    return bytes(buf)


def gen_spark_streak_rgba(size: int = 256) -> bytes:
    """Sharp glowing elongated ember / electric spark needle aligned along Y axis."""
    buf = bytearray(size * size * 4)
    inv = 2.0 / (size - 1)
    idx = 0
    for py in range(size):
        ny = py * inv - 1.0
        for px in range(size):
            nx = px * inv - 1.0
            # Needle envelope along Y (peaks near center, tapers sharply at both ends)
            y_env = math.exp(-((ny / 0.54) ** 2)) * (1.0 - _smoothstep(0.70, 0.95, abs(ny)))
            # Core hot needle + soft electric glow sheath along X
            core = math.exp(-((nx / 0.062) ** 2)) * y_env
            sheath = math.exp(-((nx / 0.19) ** 2)) * math.exp(-((ny / 0.60) ** 2))
            border = (1.0 - _smoothstep(0.80, 0.96, abs(nx))) * (1.0 - _smoothstep(0.85, 0.97, abs(ny)))
            alpha = _clamp01((0.92 * core + 0.36 * sheath) * border)
            lum = _clamp01(0.88 + 0.12 * core)
            v = int(round(lum * 255.0))
            a = int(round(alpha * 255.0))
            buf[idx] = v
            buf[idx + 1] = v
            buf[idx + 2] = v
            buf[idx + 3] = a
            idx += 4
    return bytes(buf)


def gen_sakura_petal_rgba(size: int = 256) -> bytes:
    """Delicate teardrop cherry-blossom petal with smooth apical cleft & pearl-blush RGB (zero green)."""
    buf = bytearray(size * size * 4)
    inv = 2.0 / (size - 1)
    # Slight graceful 18-deg slant so petals read organically even before rotation
    ang = math.radians(-18.0)
    ca, sa = math.cos(ang), math.sin(ang)
    # Precomputed peak of (s ** 0.56) * ((1.0 - s) ** 0.88) at s = 0.56 / 1.44 = 0.38889
    peak_env = (0.38889 ** 0.56) * ((1.0 - 0.38889) ** 0.88)
    idx = 0
    for py in range(size):
        ny = py * inv - 1.0  # -1 = top, +1 = bottom
        for px in range(size):
            nx = px * inv - 1.0
            # Rotate into petal-local coordinates (u across, v top->bottom)
            u_loc = nx * ca - ny * sa
            v_loc = nx * sa + ny * ca
            # Subtle organic S-curve asymmetry along length
            s_approx = _clamp01((v_loc + 0.76) / 1.52)
            u_c = u_loc - 0.028 * math.sin(s_approx * math.pi)
            # Smooth sakura apical cleft shifts the upper lobe top curve smoothly (zero corner kinks!)
            v_top = -0.76 + 0.135 * math.exp(-((u_c / 0.145) ** 2))
            v_bot = 0.76
            span = max(0.001, v_bot - v_top)
            s = (v_loc - v_top) / span
            if 0.0 < s < 1.0:
                hw = 0.55 * ((s ** 0.56) * ((1.0 - s) ** 0.88)) / peak_env
                d_edge = abs(u_c) - hw
                side_mask = 1.0 - _smoothstep(-0.048, 0.036, d_edge)
            else:
                side_mask = 0.0
            top_mask = _smoothstep(v_top - 0.025, v_top + 0.055, v_loc)
            bot_mask = 1.0 - _smoothstep(0.67, 0.77, v_loc)
            border = (1.0 - _smoothstep(0.84, 0.96, abs(nx))) * (1.0 - _smoothstep(0.84, 0.96, abs(ny)))
            alpha = _clamp01(side_mask * top_mask * bot_mask * border)

            # Neutral white / soft pearl-blush shading (zero green bias; pre-bled outside alpha for clean mips)
            sc = _clamp01(s)
            # Soft blush deepens gently toward the lower base claw; upper lobes are luminous pearl-pink-white
            r_base = math.hypot(u_c * 0.95, (v_loc - 0.62) * 0.72)
            blush = _clamp01(0.65 * _smoothstep(0.32, 0.98, sc) + 0.35 * (1.0 - _smoothstep(0.15, 0.95, r_base)))
            silk = 0.97 + 0.03 * _vnoise((u_c + 1.5) * 4.2, (v_loc + 1.5) * 2.4, seed=7109)
            r_col = _clamp01(1.00 * silk)
            g_col = _clamp01((0.978 - 0.125 * blush) * silk)
            b_col = _clamp01((0.988 - 0.072 * blush) * silk)

            buf[idx] = int(round(r_col * 255.0))
            buf[idx + 1] = int(round(g_col * 255.0))
            buf[idx + 2] = int(round(b_col * 255.0))
            buf[idx + 3] = int(round(alpha * 255.0))
            idx += 4
    return bytes(buf)


TEXTURE_SPECS = [
    {"asset": T_SOFT_GLOW, "filename": "T_Diorama_SoftGlow.png", "gen": gen_soft_glow_rgba},
    {"asset": T_SOFT_SMOKE, "filename": "T_Diorama_SoftSmoke.png", "gen": gen_soft_smoke_rgba},
    {"asset": T_RAIN_STREAK, "filename": "T_Diorama_RainStreak.png", "gen": gen_rain_streak_rgba},
    {"asset": T_SPARK_STREAK, "filename": "T_Diorama_SparkStreak.png", "gen": gen_spark_streak_rgba},
    {"asset": T_SAKURA_PETAL, "filename": "T_Diorama_SakuraPetal.png", "gen": gen_sakura_petal_rgba},
]


def ensure_textures_on_disk(force: bool = False) -> dict[str, dict]:
    TEX_WORK_DIR.mkdir(parents=True, exist_ok=True)
    out = {}
    for spec in TEXTURE_SPECS:
        p = TEX_WORK_DIR / spec["filename"]
        if force or not p.is_file():
            rgba = spec["gen"](256)
            sha = _write_png_rgba(p, 256, 256, rgba)
            generated = True
        else:
            sha = hashlib.sha256(p.read_bytes()).hexdigest()
            generated = False
        out[spec["asset"]] = {"png": str(p), "sha256": sha, "generated": generated}
    return out


# ======================================================================================
# 2. Custom Material Specs (2 Clean Masters + 7 Diorama Sprite MIs)
# ======================================================================================
MASTER_SPECS = [
    {"asset": M_TRANSLUCENT, "blend_mode": "BLEND_TRANSLUCENT", "additive": False},
    {"asset": M_ADDITIVE, "blend_mode": "BLEND_ADDITIVE", "additive": True},
]

MI_SPECS = [
    {
        "asset": MI_SOFT_GLOW,
        "parent": M_TRANSLUCENT,
        "textures": {"SpriteTex": T_SOFT_GLOW},
        "scalars": {"EmissiveMul": 1.0, "OpacityMul": 0.92, "AlphaPower": 1.0},
        "vectors": {"Tint": [1.0, 1.0, 1.0, 1.0]},
        "role": "Soft radial glowing orb (snow, dust motes, arcane sparks, spores, water splash, translucent arcane pulse)",
    },
    {
        "asset": MI_SOFT_GLOW_ADD,
        "parent": M_ADDITIVE,
        "textures": {"SpriteTex": T_SOFT_GLOW},
        "scalars": {"EmissiveMul": 1.25, "OpacityMul": 1.0, "AlphaPower": 1.0},
        "vectors": {"Tint": [1.0, 1.0, 1.0, 1.0]},
        "role": "Additive luminous radial orb (gold glint, UFO beam, frost mist, gold pulse, crimson omen, emerald rune, magenta glint)",
    },
    {
        "asset": MI_SOFT_SMOKE,
        "parent": M_TRANSLUCENT,
        "textures": {"SpriteTex": T_SOFT_SMOKE},
        "scalars": {"EmissiveMul": 0.92, "OpacityMul": 0.54, "AlphaPower": 1.10},
        "vectors": {"Tint": [1.0, 1.0, 1.0, 1.0]},
        "role": "Soft diffused translucent smoke/steam puff (chimney smoke, steam vents, airy smoke puff burst)",
    },
    {
        "asset": MI_RAIN_STREAK,
        "parent": M_TRANSLUCENT,
        "textures": {"SpriteTex": T_RAIN_STREAK},
        "scalars": {"EmissiveMul": 1.05, "OpacityMul": 0.84, "AlphaPower": 1.0},
        "vectors": {"Tint": [1.0, 1.0, 1.0, 1.0]},
        "role": "Clean vertically-angled thin raindrop streak (crisp even before velocity alignment)",
    },
    {
        "asset": MI_SPARK_STREAK,
        "parent": M_ADDITIVE,
        "textures": {"SpriteTex": T_SPARK_STREAK},
        "scalars": {"EmissiveMul": 1.30, "OpacityMul": 1.0, "AlphaPower": 1.0},
        "vectors": {"Tint": [1.0, 1.0, 1.0, 1.0]},
        "role": "Sharp glowing elongated ember/electric spark needle (electric arcs, spark flare, electric zap, crimson zap)",
    },
    {
        "asset": MI_LEAF_PETAL,
        "parent": M_SOFTTOFU_LEAF,
        "textures": {"T_Png": T_SOFTTOFU_LEAF},
        "scalars": {},
        "vectors": {},
        "role": "Clean foliage leaf sprite from SoftTofu T_Leaf_Tuto / M_Leaf (green falling leaves & leaf flurry burst)",
    },
    {
        "asset": MI_SAKURA_PETAL,
        "parent": M_TRANSLUCENT,
        "textures": {"SpriteTex": T_SAKURA_PETAL},
        "scalars": {"EmissiveMul": 1.0, "OpacityMul": 0.96, "AlphaPower": 1.0},
        "vectors": {"Tint": [1.0, 1.0, 1.0, 1.0]},
        "role": "Delicate neutral pearl-blush cherry blossom sakura petal (tints cleanly pink via ParticleColor, zero green leaf bleed)",
    },
]


# ======================================================================================
# 3. 12 Ambient Diorama Systems + 15 One-Shot Interactive Burst Systems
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
    loop_duration: float = 2.0,
) -> list[dict]:
    return [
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
        {"match": "*SolveForcesAndVelocity.Speed Limit", "set": 1200.0},
    ]


AMBIENT_SPECS: list[dict] = [
    {
        "name": "NS_Diorama_RainStreaks",
        "target": f"{DIORAMA_ROOT}/NS_Diorama_RainStreaks",
        "kind": "ambient",
        # Uses NS_Env_CherryPetals (CPU leaf template) because it has true 3D GravityForce +
        # NonUniform 2D Sprite Size + exposed User.Color / SpawnRate / Sphere Radius, while
        # replacing M_Leaf 100% with MI_Diorama_RainStreak (ZERO leaf sprites!) and locking rotation.
        "donor": DONOR_CHERRY_PETALS,
        "role": "Fine diagonal falling rain drizzle / storm streaks (MI_Diorama_RainStreak, true gravity, zero leaves)",
        "tune": {
            "simTarget": "cpu",
            "emitterDeterminism": True,
            "disableLightRenderers": True,
            "disableComponentRenderers": True,
            "spriteMaterials": {"*": MI_RAIN_STREAK},
            "spriteAlignment": "velocity",
            "constants": [
                {"match": "*.InitializeParticle.Sprite Rotation Angle*", "set": 0.0},
            ],
            "user": {
                "SpawnRate": 66.0,
                "Sphere Radius": 135.0,
                "Sprite Size Min": [10.0, 26.0],
                "Sprite Size Max": [14.0, 38.0],
                "Lifetime Min": 0.45,
                "Lifetime Max": 0.75,
                "Gravity": [110.0, 30.0, -720.0],
                "Drag": 0.05,
                "Minimum_Noise Strength": 0.0,
                "Maximum_Noise Strength": 6.0,
                "Noise Frequency": 10.0,
                "Minimum_Rotation": [0.0, 0.0, 0.0],
                "Maximum_Rotation": [0.0, 0.0, 0.0],
                "Minimum_Rotation_Value": 0.0,
                "Maximum_Rotation_Value": 0.0,
                "Alpha": 0.80,
                "Color": [0.75, 0.85, 1.0],
            },
        },
        "estParticles": 40,
    },
    {
        "name": "NS_Diorama_SnowFlurries",
        "target": f"{DIORAMA_ROOT}/NS_Diorama_SnowFlurries",
        "kind": "ambient",
        "donor": DONOR_CHERRY_PETALS,
        "role": "Soft drifting crystalline snow flurries (MI_Diorama_SoftGlow, gentle downward gravity & wind drift)",
        "tune": {
            "simTarget": "cpu",
            "emitterDeterminism": True,
            "disableLightRenderers": True,
            "disableComponentRenderers": True,
            "spriteMaterials": {"*": MI_SOFT_GLOW},
            "spriteAlignment": "unaligned",
            "constants": [],
            "user": {
                "SpawnRate": 10.5,
                "Sphere Radius": 135.0,
                "Sprite Size Min": [6.5, 6.5],
                "Sprite Size Max": [13.0, 13.0],
                "Lifetime Min": 2.8,
                "Lifetime Max": 4.6,
                "Gravity": [18.0, 10.0, -34.0],
                "Drag": 1.4,
                "Minimum_Noise Strength": 20.0,
                "Maximum_Noise Strength": 48.0,
                "Noise Frequency": 14.0,
                "Minimum_Rotation_Value": -8.0,
                "Maximum_Rotation_Value": 8.0,
                "Alpha": 0.86,
                "Color": [0.95, 1.0, 1.15],
            },
        },
        "estParticles": 39,
    },
    {
        "name": "NS_Diorama_ChimneySmoke",
        "target": f"{DIORAMA_ROOT}/NS_Diorama_ChimneySmoke",
        "kind": "ambient",
        "donor": DONOR_CHERRY_PETALS,
        "role": "Slow rising translucent chimney smoke plume (MI_Diorama_SoftSmoke, upward buoyancy + exposed User.Color)",
        "tune": {
            "simTarget": "cpu",
            "emitterDeterminism": True,
            "disableLightRenderers": True,
            "disableComponentRenderers": True,
            "spriteMaterials": {"*": MI_SOFT_SMOKE},
            "spriteAlignment": "unaligned",
            "constants": [],
            "user": {
                "SpawnRate": 7.2,
                "Sphere Radius": 22.0,
                "Sprite Size Min": [30.0, 30.0],
                "Sprite Size Max": [54.0, 54.0],
                "Lifetime Min": 2.6,
                "Lifetime Max": 4.0,
                "Gravity": [16.0, -10.0, 42.0],
                "Drag": 0.9,
                "Minimum_Noise Strength": 18.0,
                "Maximum_Noise Strength": 40.0,
                "Noise Frequency": 8.0,
                "Minimum_Rotation_Value": -12.0,
                "Maximum_Rotation_Value": 12.0,
                "Alpha": 0.60,
                "Color": [0.68, 0.68, 0.74],
            },
        },
        "estParticles": 24,
    },
    {
        "name": "NS_Diorama_FallingLeaves",
        "target": f"{DIORAMA_ROOT}/NS_Diorama_FallingLeaves",
        "kind": "ambient",
        "donor": DONOR_LEAF,
        "role": "Gentle woodland/autumn falling leaves drifting through forest canopies (CPU SoftTofu M_Leaf)",
        "tune": {
            "simTarget": "cpu",
            "emitterDeterminism": True,
            "disableLightRenderers": True,
            "disableComponentRenderers": True,
            "spriteMaterials": {"*": MI_LEAF_PETAL},
            "spriteAlignment": "unaligned",
            "constants": [],
            "user": {
                "SpawnRate": 5.5,
                "Sphere Radius": 95.0,
                "Sprite Size Min": [8.0, 8.0],
                "Sprite Size Max": [14.5, 14.5],
                "Lifetime Min": 3.2,
                "Lifetime Max": 5.0,
                "Gravity": [12.0, 6.0, -24.0],
                "Drag": 1.1,
                "Minimum_Noise Strength": 45.0,
                "Maximum_Noise Strength": 95.0,
                "Noise Frequency": 18.0,
                "Alpha": 1.0,
                "Color": [1.2, 1.0, 0.55],
            },
        },
        "estParticles": 23,
    },
    {
        "name": "NS_Diorama_SakuraPetals",
        "target": f"{DIORAMA_ROOT}/NS_Diorama_SakuraPetals",
        "kind": "ambient",
        "donor": DONOR_CHERRY_PETALS,
        "role": "Lush pink cherry blossom petals swirling slowly around Marmoreal & Azuchi Castle (MI_Diorama_SakuraPetal)",
        "tune": {
            "simTarget": "cpu",
            "emitterDeterminism": True,
            "disableLightRenderers": True,
            "disableComponentRenderers": True,
            "spriteMaterials": {"*": MI_SAKURA_PETAL},
            "spriteAlignment": "unaligned",
            "constants": [],
            "user": {
                "SpawnRate": 6.8,
                "Sphere Radius": 90.0,
                "Sprite Size Min": [7.5, 7.5],
                "Sprite Size Max": [13.5, 13.5],
                "Lifetime Min": 3.6,
                "Lifetime Max": 5.4,
                "Gravity": [15.0, 5.0, -18.0],
                "Drag": 1.1,
                "Minimum_Noise Strength": 55.0,
                "Maximum_Noise Strength": 115.0,
                "Noise Frequency": 22.0,
                "Alpha": 1.0,
                "Color": [1.45, 0.88, 1.08],
            },
        },
        "estParticles": 31,
    },
    {
        "name": "NS_Diorama_ArcaneSparks",
        "target": f"{DIORAMA_ROOT}/NS_Diorama_ArcaneSparks",
        "kind": "ambient",
        "donor": DONOR_FIREFLIES,
        "role": "Mystical floating golden/emerald/violet arcane motes (MI_Diorama_SoftGlow, zero cartoon stars)",
        "tune": {
            "simTarget": "cpu",
            "emitterDeterminism": True,
            "disableLightRenderers": True,
            "disableComponentRenderers": True,
            "spriteMaterials": {"*": MI_SOFT_GLOW},
            "spriteAlignment": "unaligned",
            "constants": [
                {"match": "*EmitterState.MaxDistance", "set": 50000.0},
            ],
            "user": {
                "SpawnRate": 8.0,
                "Sphere Radius": 65.0,
                "Uniform Sprite Size Min": 7.0,
                "Uniform Sprite Size Max": 15.0,
                "Lifetime Min": 2.2,
                "Lifetime Max": 3.8,
                "Noise Strength": 28.0,
                "Noise Frequency": 16.0,
                "ColorStrength_Sparkling": 1.0,
                "Size_Sparkling": 0.85,
                "Sparkling_Speed_Min": 0.35,
                "Sparkling_Speed_Max": 0.85,
                "Color": [1.85, 1.5, 0.85],
            },
        },
        "estParticles": 24,
    },
    {
        "name": "NS_Diorama_ElectricArc",
        "target": f"{DIORAMA_ROOT}/NS_Diorama_ElectricArc",
        "kind": "ambient",
        "donor": DONOR_FIREFLIES,
        "role": "Crisp intermittent high-voltage fence / turbine / neon spark bursts (MI_Diorama_SparkStreak)",
        "tune": {
            "simTarget": "cpu",
            "emitterDeterminism": True,
            "disableLightRenderers": True,
            "disableComponentRenderers": True,
            "spriteMaterials": {"*": MI_SPARK_STREAK},
            "spriteAlignment": "velocity",
            "constants": [
                {"match": "*EmitterState.MaxDistance", "set": 50000.0},
            ],
            "user": {
                "SpawnRate": 28.0,
                "Sphere Radius": 36.0,
                "Uniform Sprite Size Min": 10.0,
                "Uniform Sprite Size Max": 18.0,
                "Lifetime Min": 0.45,
                "Lifetime Max": 0.95,
                "Noise Strength": 220.0,
                "Noise Frequency": 35.0,
                "ColorStrength_Sparkling": 1.0,
                "Size_Sparkling": 0.9,
                "Sparkling_Speed_Min": 1.5,
                "Sparkling_Speed_Max": 3.0,
                "Color": [0.75, 1.75, 2.0],
            },
        },
        "estParticles": 20,
    },
    {
        "name": "NS_Diorama_EmberRise",
        "target": f"{DIORAMA_ROOT}/NS_Diorama_EmberRise",
        "kind": "ambient",
        "donor": DONOR_FIRE_EMBERS,
        "role": "Warm rising hearth / brazier / torch / forge ember motes (MI_Diorama_SoftGlow, K1-scaled)",
        "tune": {
            "simTarget": "cpu",
            "emitterDeterminism": True,
            "disableLightRenderers": True,
            "disableComponentRenderers": True,
            "spriteMaterials": {"*": MI_SOFT_GLOW},
            "spriteAlignment": "unaligned",
            "constants": [
                {"match": "*EmitterState.MaxDistance", "set": 50000.0},
            ],
            "user": {
                "SpawnRate": 18.5,
                "Sphere Radius": 28.0,
                " Size Min": 5.5,
                "Size Max": 12.0,
                "Lifetime Min": 1.0,
                "Lifetime Max": 1.8,
                "Noise Strength": 210.0,
                "Noise Frequency": 16.0,
                "Drag": 5.5,
                "Color": [2.0, 1.05, 0.32],
            },
        },
        "estParticles": 26,
    },
    {
        "name": "NS_Diorama_WaterSpray",
        "target": f"{DIORAMA_ROOT}/NS_Diorama_WaterSpray",
        "kind": "ambient",
        "donor": DONOR_FALLS_SPRAY,
        "role": "Subtle translucent mist & spray droplets over canals, rivers, fountains, and harbor docks",
        "tune": {
            "simTarget": "cpu",
            "emitterDeterminism": True,
            "disableLightRenderers": True,
            "disableComponentRenderers": True,
            "spriteMaterials": {"*": MI_SOFT_GLOW},
            "spriteAlignment": "unaligned",
            "constants": [
                {"match": "*EmitterState.MaxDistance", "set": 50000.0},
            ],
            "user": {
                "SpawnRate": 18.5,
                "Sphere Radius": 58.0,
                " Size Min": 7.0,
                "Size Max": 15.0,
                "Lifetime Min": 1.0,
                "Lifetime Max": 1.8,
                "Noise Strength": 95.0,
                "Noise Frequency": 10.0,
                "Drag": 6.0,
                "Color": [0.75, 0.85, 0.98],
            },
        },
        "estParticles": 26,
    },
    {
        "name": "NS_Diorama_SteamVent",
        "target": f"{DIORAMA_ROOT}/NS_Diorama_SteamVent",
        "kind": "ambient",
        "donor": DONOR_CHERRY_PETALS,
        "role": "Light rising cool-white steam wisps from urban grates, turbines, and vents (exposed User.Color)",
        "tune": {
            "simTarget": "cpu",
            "emitterDeterminism": True,
            "disableLightRenderers": True,
            "disableComponentRenderers": True,
            "spriteMaterials": {"*": MI_SOFT_SMOKE},
            "spriteAlignment": "unaligned",
            "constants": [],
            "user": {
                "SpawnRate": 10.5,
                "Sphere Radius": 18.0,
                "Sprite Size Min": [28.0, 28.0],
                "Sprite Size Max": [48.0, 48.0],
                "Lifetime Min": 1.8,
                "Lifetime Max": 2.8,
                "Gravity": [10.0, -8.0, 72.0],
                "Drag": 1.1,
                "Minimum_Noise Strength": 22.0,
                "Maximum_Noise Strength": 52.0,
                "Noise Frequency": 12.0,
                "Minimum_Rotation_Value": -14.0,
                "Maximum_Rotation_Value": 14.0,
                "Alpha": 0.64,
                "Color": [0.85, 0.90, 0.96],
            },
        },
        "estParticles": 24,
    },
    {
        "name": "NS_Diorama_SunDustMotes",
        "target": f"{DIORAMA_ROOT}/NS_Diorama_SunDustMotes",
        "kind": "ambient",
        "donor": DONOR_FIREFLIES,
        "role": "Delicate drifting golden dust / pollen / firefly motes (honors User.Color, SpawnRate, Sphere Radius)",
        "tune": {
            "simTarget": "cpu",
            "emitterDeterminism": True,
            "disableLightRenderers": True,
            "disableComponentRenderers": True,
            "spriteMaterials": {"*": MI_SOFT_GLOW},
            "spriteAlignment": "unaligned",
            "constants": [
                {"match": "*EmitterState.MaxDistance", "set": 50000.0},
            ],
            "user": {
                "SpawnRate": 4.0,
                "Sphere Radius": 42.0,
                "Uniform Sprite Size Min": 6.5,
                "Uniform Sprite Size Max": 14.0,
                "Lifetime Min": 3.5,
                "Lifetime Max": 5.5,
                "Noise Strength": 12.0,
                "Noise Frequency": 12.0,
                "ColorStrength_Sparkling": 1.0,
                "Size_Sparkling": 0.8,
                "Sparkling_Speed_Min": 0.25,
                "Sparkling_Speed_Max": 0.65,
                "Color": [1.9, 1.55, 0.75],
            },
        },
        "estParticles": 18,
    },
    {
        "name": "NS_Diorama_AlienSpores",
        "target": f"{DIORAMA_ROOT}/NS_Diorama_AlienSpores",
        "kind": "ambient",
        "donor": DONOR_FIREFLIES,
        "role": "Eerie hovering emerald/crimson/spectral glow spores (MI_Diorama_SoftGlow, ZERO cartoon moons)",
        "tune": {
            "simTarget": "cpu",
            "emitterDeterminism": True,
            "disableLightRenderers": True,
            "disableComponentRenderers": True,
            "spriteMaterials": {"*": MI_SOFT_GLOW},
            "spriteAlignment": "unaligned",
            "constants": [
                {"match": "*EmitterState.MaxDistance", "set": 50000.0},
            ],
            "user": {
                "SpawnRate": 6.0,
                "Sphere Radius": 68.0,
                "Uniform Sprite Size Min": 8.0,
                "Uniform Sprite Size Max": 16.5,
                "Lifetime Min": 2.8,
                "Lifetime Max": 4.6,
                "Noise Strength": 22.0,
                "Noise Frequency": 10.0,
                "ColorStrength_Sparkling": 1.0,
                "Size_Sparkling": 0.9,
                "Sparkling_Speed_Min": 0.20,
                "Sparkling_Speed_Max": 0.55,
                "Color": [0.75, 1.75, 1.4],
            },
        },
        "estParticles": 22,
    },
]

BURST_SPECS: list[dict] = [
    {
        "name": "NS_Burst_SparkFlare",
        "target": f"{BURSTS_ROOT}/NS_Burst_SparkFlare",
        "kind": "burst",
        "donor": DONOR_DIR_BURST,
        "role": "One-shot click burst: warm upward hearth/torch/lantern ember shower",
        "tune": {
            "simTarget": "cpu",
            "emitterDeterminism": True,
            "disableLightRenderers": True,
            "disableComponentRenderers": True,
            "emitters": {"LocationBasedRibbon": {"enabled": False}},
            "spriteMaterials": {"DirectionalBurst": MI_SPARK_STREAK},
            "spriteAlignment": "velocity",
            "constants": _burst_constants(
                count=34,
                life_min=0.85,
                life_max=1.55,
                size_min=[12.0, 20.0],
                size_max=[18.0, 32.0],
                cone_axis=[0.0, 0.0, 1.0],
                cone_angle=112.0,
                speed_min=175.0,
                speed_max=285.0,
                gravity=[0.0, 0.0, -290.0],
                color=[3.2, 1.65, 0.45, 1.0],
                vel_scale_min=[0.95, 1.0],
                vel_scale_max=[1.1, 2.0],
                vel_threshold=280.0,
                loop_duration=1.8,
            ),
            "user": {},
        },
        "estParticles": 36,
    },
    {
        "name": "NS_Burst_ElectricZap",
        "target": f"{BURSTS_ROOT}/NS_Burst_ElectricZap",
        "kind": "burst",
        "donor": DONOR_DIR_BURST,
        "role": "One-shot click burst: snappy high-voltage radial electric arc sparks",
        "tune": {
            "simTarget": "cpu",
            "emitterDeterminism": True,
            "disableLightRenderers": True,
            "disableComponentRenderers": True,
            "emitters": {"LocationBasedRibbon": {"enabled": False}},
            "spriteMaterials": {"DirectionalBurst": MI_SPARK_STREAK},
            "spriteAlignment": "velocity",
            "constants": _burst_constants(
                count=32,
                life_min=0.65,
                life_max=1.15,
                size_min=[11.0, 22.0],
                size_max=[18.0, 34.0],
                cone_axis=[0.0, 0.0, 1.0],
                cone_angle=155.0,
                speed_min=190.0,
                speed_max=295.0,
                gravity=[0.0, 0.0, -140.0],
                color=[0.85, 2.35, 3.6, 1.0],
                vel_scale_min=[0.95, 1.0],
                vel_scale_max=[1.1, 2.2],
                vel_threshold=280.0,
                loop_duration=1.4,
            ),
            "user": {},
        },
        "estParticles": 34,
    },
    {
        "name": "NS_Burst_WaterSplash",
        "target": f"{BURSTS_ROOT}/NS_Burst_WaterSplash",
        "kind": "burst",
        "donor": DONOR_DIR_BURST,
        "role": "One-shot click burst: fountain/canal/river upward droplet splash crown",
        "tune": {
            "simTarget": "cpu",
            "emitterDeterminism": True,
            "disableLightRenderers": True,
            "disableComponentRenderers": True,
            "emitters": {"LocationBasedRibbon": {"enabled": False}},
            "spriteMaterials": {"DirectionalBurst": MI_SOFT_GLOW},
            "spriteAlignment": "unaligned",
            "constants": _burst_constants(
                count=36,
                life_min=0.75,
                life_max=1.35,
                size_min=[14.0, 14.0],
                size_max=[24.0, 24.0],
                cone_axis=[0.0, 0.0, 1.0],
                cone_angle=68.0,
                speed_min=160.0,
                speed_max=245.0,
                gravity=[0.0, 0.0, -440.0],
                color=[0.85, 1.18, 1.50, 0.94],
                vel_scale_min=[1.0, 1.0],
                vel_scale_max=[1.15, 1.15],
                vel_threshold=400.0,
                loop_duration=1.6,
            ),
            "user": {},
        },
        "estParticles": 36,
    },
    {
        "name": "NS_Burst_SmokePuff",
        "target": f"{BURSTS_ROOT}/NS_Burst_SmokePuff",
        "kind": "burst",
        "donor": DONOR_DIR_BURST,
        "role": "One-shot click burst: airy rising chimney smoke puff / pressurized steam plume",
        "tune": {
            "simTarget": "cpu",
            "emitterDeterminism": True,
            "disableLightRenderers": True,
            "disableComponentRenderers": True,
            "emitters": {"LocationBasedRibbon": {"enabled": False}},
            "spriteMaterials": {"DirectionalBurst": MI_SOFT_SMOKE},
            "spriteAlignment": "unaligned",
            "constants": _burst_constants(
                count=30,
                life_min=1.05,
                life_max=1.65,
                size_min=[22.0, 22.0],
                size_max=[42.0, 42.0],
                cone_axis=[0.0, 0.0, 1.0],
                cone_angle=92.0,
                speed_min=140.0,
                speed_max=235.0,
                gravity=[15.0, -8.0, 85.0],
                color=[0.88, 0.90, 0.96, 0.95],
                vel_scale_min=[1.0, 1.0],
                vel_scale_max=[1.15, 1.15],
                vel_threshold=400.0,
                loop_duration=2.0,
            ),
            "user": {},
        },
        "estParticles": 30,
    },
    {
        "name": "NS_Burst_LeafFlurry",
        "target": f"{BURSTS_ROOT}/NS_Burst_LeafFlurry",
        "kind": "burst",
        "donor": DONOR_DIR_BURST,
        "role": "One-shot click burst: startled canopy leaves / sakura gust / scattering feathers",
        "tune": {
            "simTarget": "cpu",
            "emitterDeterminism": True,
            "disableLightRenderers": True,
            "disableComponentRenderers": True,
            "emitters": {"LocationBasedRibbon": {"enabled": False}},
            "spriteMaterials": {"DirectionalBurst": MI_LEAF_PETAL},
            "spriteAlignment": "unaligned",
            "constants": _burst_constants(
                count=24,
                life_min=1.0,
                life_max=1.65,
                size_min=[9.5, 9.5],
                size_max=[15.5, 15.5],
                cone_axis=[0.0, 0.0, 1.0],
                cone_angle=155.0,
                speed_min=205.0,
                speed_max=345.0,
                gravity=[28.0, 14.0, -135.0],
                color=[1.55, 1.12, 0.95, 1.0],
                vel_scale_min=[1.0, 1.0],
                vel_scale_max=[1.12, 1.12],
                vel_threshold=400.0,
                loop_duration=1.9,
            ),
            "user": {},
        },
        "estParticles": 32,
    },
    {
        "name": "NS_Burst_ArcanePulse",
        "target": f"{BURSTS_ROOT}/NS_Burst_ArcanePulse",
        "kind": "burst",
        "donor": DONOR_DIR_BURST,
        "role": "One-shot click burst: expanding mystic rune / fairy glow / portal halo",
        "tune": {
            "simTarget": "cpu",
            "emitterDeterminism": True,
            "disableLightRenderers": True,
            "disableComponentRenderers": True,
            "emitters": {"LocationBasedRibbon": {"enabled": False}},
            "spriteMaterials": {"DirectionalBurst": MI_SOFT_GLOW},
            "spriteAlignment": "unaligned",
            "constants": _burst_constants(
                count=36,
                life_min=0.9,
                life_max=1.55,
                size_min=[16.0, 16.0],
                size_max=[28.0, 28.0],
                cone_axis=[0.0, 0.0, 1.0],
                cone_angle=165.0,
                speed_min=125.0,
                speed_max=220.0,
                gravity=[0.0, 0.0, 25.0],
                color=[2.45, 1.80, 2.95, 1.0],
                vel_scale_min=[1.0, 1.0],
                vel_scale_max=[1.15, 1.15],
                vel_threshold=400.0,
                loop_duration=1.8,
            ),
            "user": {},
        },
        "estParticles": 36,
    },
    {
        "name": "NS_Burst_GoldGlint",
        "target": f"{BURSTS_ROOT}/NS_Burst_GoldGlint",
        "kind": "burst",
        "donor": DONOR_DIR_BURST,
        "role": "One-shot click burst: crisp additive golden treasure / marble / festive sparkle spray",
        "tune": {
            "simTarget": "cpu",
            "emitterDeterminism": True,
            "disableLightRenderers": True,
            "disableComponentRenderers": True,
            "emitters": {"LocationBasedRibbon": {"enabled": False}},
            "spriteMaterials": {"DirectionalBurst": MI_SOFT_GLOW_ADD},
            "spriteAlignment": "unaligned",
            "constants": _burst_constants(
                count=36,
                life_min=0.85,
                life_max=1.45,
                size_min=[15.0, 15.0],
                size_max=[28.0, 28.0],
                cone_axis=[0.0, 0.0, 1.0],
                cone_angle=125.0,
                speed_min=135.0,
                speed_max=225.0,
                gravity=[0.0, 0.0, -165.0],
                color=[3.4, 2.35, 0.75, 1.0],
                vel_scale_min=[1.0, 1.0],
                vel_scale_max=[1.15, 1.15],
                vel_threshold=400.0,
                loop_duration=1.7,
            ),
            "user": {},
        },
        "estParticles": 36,
    },
    {
        "name": "NS_Burst_UfoBeam",
        "target": f"{BURSTS_ROOT}/NS_Burst_UfoBeam",
        "kind": "burst",
        "donor": DONOR_DIR_BURST,
        "role": "One-shot click burst: luminous additive alien UFO tractor beam pulse (ZERO moons)",
        "tune": {
            "simTarget": "cpu",
            "emitterDeterminism": True,
            "disableLightRenderers": True,
            "disableComponentRenderers": True,
            "emitters": {"LocationBasedRibbon": {"enabled": False}},
            "spriteMaterials": {"DirectionalBurst": MI_SOFT_GLOW_ADD},
            "spriteAlignment": "unaligned",
            "constants": _burst_constants(
                count=40,
                life_min=1.0,
                life_max=1.65,
                size_min=[18.0, 18.0],
                size_max=[34.0, 34.0],
                cone_axis=[0.0, 0.0, 1.0],
                cone_angle=125.0,
                speed_min=120.0,
                speed_max=215.0,
                gravity=[0.0, 0.0, 65.0],
                color=[0.55, 3.4, 2.0, 1.0],
                vel_scale_min=[1.0, 1.0],
                vel_scale_max=[1.15, 1.15],
                vel_threshold=400.0,
                loop_duration=1.9,
            ),
            "user": {},
        },
        "estParticles": 40,
    },
    {
        "name": "NS_Burst_SakuraGust",
        "target": f"{BURSTS_ROOT}/NS_Burst_SakuraGust",
        "kind": "burst",
        "donor": DONOR_DIR_BURST,
        "role": "One-shot click burst: airy pink cherry blossom sakura petal gust (MI_Diorama_SakuraPetal)",
        "tune": {
            "simTarget": "cpu",
            "emitterDeterminism": True,
            "disableLightRenderers": True,
            "disableComponentRenderers": True,
            "emitters": {"LocationBasedRibbon": {"enabled": False}},
            "spriteMaterials": {"DirectionalBurst": MI_SAKURA_PETAL},
            "spriteAlignment": "unaligned",
            "constants": _burst_constants(
                count=26,
                life_min=1.05,
                life_max=1.70,
                size_min=[11.0, 11.0],
                size_max=[18.0, 18.0],
                cone_axis=[0.0, 0.0, 1.0],
                cone_angle=150.0,
                speed_min=190.0,
                speed_max=320.0,
                gravity=[26.0, 12.0, -125.0],
                color=[1.55, 1.05, 1.25, 0.98],
                vel_scale_min=[1.0, 1.0],
                vel_scale_max=[1.12, 1.12],
                vel_threshold=400.0,
                loop_duration=1.9,
            ),
            "user": {},
        },
        "estParticles": 26,
    },
    {
        "name": "NS_Burst_FrostMist",
        "target": f"{BURSTS_ROOT}/NS_Burst_FrostMist",
        "kind": "burst",
        "donor": DONOR_DIR_BURST,
        "role": "One-shot click burst: icy cyan-blue spectral frost mist / Aard / crystal grotto shimmer",
        "tune": {
            "simTarget": "cpu",
            "emitterDeterminism": True,
            "disableLightRenderers": True,
            "disableComponentRenderers": True,
            "emitters": {"LocationBasedRibbon": {"enabled": False}},
            "spriteMaterials": {"DirectionalBurst": MI_SOFT_GLOW_ADD},
            "spriteAlignment": "unaligned",
            "constants": _burst_constants(
                count=36,
                life_min=0.95,
                life_max=1.60,
                size_min=[18.0, 18.0],
                size_max=[32.0, 32.0],
                cone_axis=[0.0, 0.0, 1.0],
                cone_angle=135.0,
                speed_min=130.0,
                speed_max=235.0,
                gravity=[0.0, 0.0, 40.0],
                color=[0.65, 1.95, 3.4, 0.95],
                vel_scale_min=[1.0, 1.0],
                vel_scale_max=[1.15, 1.15],
                vel_threshold=400.0,
                loop_duration=1.8,
            ),
            "user": {},
        },
        "estParticles": 36,
    },
    {
        "name": "NS_Burst_GoldPulse",
        "target": f"{BURSTS_ROOT}/NS_Burst_GoldPulse",
        "kind": "burst",
        "donor": DONOR_DIR_BURST,
        "role": "One-shot click burst: radiant warm golden temple / Torii / arcane seal aura pulse",
        "tune": {
            "simTarget": "cpu",
            "emitterDeterminism": True,
            "disableLightRenderers": True,
            "disableComponentRenderers": True,
            "emitters": {"LocationBasedRibbon": {"enabled": False}},
            "spriteMaterials": {"DirectionalBurst": MI_SOFT_GLOW_ADD},
            "spriteAlignment": "unaligned",
            "constants": _burst_constants(
                count=36,
                life_min=0.90,
                life_max=1.55,
                size_min=[16.0, 16.0],
                size_max=[30.0, 30.0],
                cone_axis=[0.0, 0.0, 1.0],
                cone_angle=155.0,
                speed_min=125.0,
                speed_max=220.0,
                gravity=[0.0, 0.0, 30.0],
                color=[3.4, 2.45, 0.9, 1.0],
                vel_scale_min=[1.0, 1.0],
                vel_scale_max=[1.15, 1.15],
                vel_threshold=400.0,
                loop_duration=1.8,
            ),
            "user": {},
        },
        "estParticles": 36,
    },
    {
        "name": "NS_Burst_CrimsonOmen",
        "target": f"{BURSTS_ROOT}/NS_Burst_CrimsonOmen",
        "kind": "burst",
        "donor": DONOR_DIR_BURST,
        "role": "One-shot click burst: ominous deep ruby-crimson paranormal mist (Mothman & Hellmouth)",
        "tune": {
            "simTarget": "cpu",
            "emitterDeterminism": True,
            "disableLightRenderers": True,
            "disableComponentRenderers": True,
            "emitters": {"LocationBasedRibbon": {"enabled": False}},
            "spriteMaterials": {"DirectionalBurst": MI_SOFT_GLOW_ADD},
            "spriteAlignment": "unaligned",
            "constants": _burst_constants(
                count=38,
                life_min=0.95,
                life_max=1.60,
                size_min=[18.0, 18.0],
                size_max=[32.0, 32.0],
                cone_axis=[0.0, 0.0, 1.0],
                cone_angle=135.0,
                speed_min=135.0,
                speed_max=240.0,
                gravity=[0.0, 0.0, 55.0],
                color=[3.6, 0.42, 0.45, 1.0],
                vel_scale_min=[1.0, 1.0],
                vel_scale_max=[1.15, 1.15],
                vel_threshold=400.0,
                loop_duration=1.9,
            ),
            "user": {},
        },
        "estParticles": 38,
    },
    {
        "name": "NS_Burst_CrimsonZap",
        "target": f"{BURSTS_ROOT}/NS_Burst_CrimsonZap",
        "kind": "burst",
        "donor": DONOR_DIR_BURST,
        "role": "One-shot click burst: fiery crimson-red velocity-aligned neon electric sparks",
        "tune": {
            "simTarget": "cpu",
            "emitterDeterminism": True,
            "disableLightRenderers": True,
            "disableComponentRenderers": True,
            "emitters": {"LocationBasedRibbon": {"enabled": False}},
            "spriteMaterials": {"DirectionalBurst": MI_SPARK_STREAK},
            "spriteAlignment": "velocity",
            "constants": _burst_constants(
                count=32,
                life_min=0.65,
                life_max=1.15,
                size_min=[11.0, 22.0],
                size_max=[18.0, 34.0],
                cone_axis=[0.0, 0.0, 1.0],
                cone_angle=150.0,
                speed_min=185.0,
                speed_max=290.0,
                gravity=[0.0, 0.0, -140.0],
                color=[3.8, 0.55, 0.45, 1.0],
                vel_scale_min=[0.95, 1.0],
                vel_scale_max=[1.1, 2.2],
                vel_threshold=280.0,
                loop_duration=1.4,
            ),
            "user": {},
        },
        "estParticles": 32,
    },
    {
        "name": "NS_Burst_EmeraldRune",
        "target": f"{BURSTS_ROOT}/NS_Burst_EmeraldRune",
        "kind": "burst",
        "donor": DONOR_DIR_BURST,
        "role": "One-shot click burst: enchanted woodland emerald rune shimmer (Fayrlund Forest)",
        "tune": {
            "simTarget": "cpu",
            "emitterDeterminism": True,
            "disableLightRenderers": True,
            "disableComponentRenderers": True,
            "emitters": {"LocationBasedRibbon": {"enabled": False}},
            "spriteMaterials": {"DirectionalBurst": MI_SOFT_GLOW_ADD},
            "spriteAlignment": "unaligned",
            "constants": _burst_constants(
                count=34,
                life_min=0.90,
                life_max=1.55,
                size_min=[15.0, 15.0],
                size_max=[27.0, 27.0],
                cone_axis=[0.0, 0.0, 1.0],
                cone_angle=155.0,
                speed_min=125.0,
                speed_max=225.0,
                gravity=[0.0, 0.0, 28.0],
                color=[0.7, 3.2, 1.55, 1.0],
                vel_scale_min=[1.0, 1.0],
                vel_scale_max=[1.15, 1.15],
                vel_threshold=400.0,
                loop_duration=1.8,
            ),
            "user": {},
        },
        "estParticles": 34,
    },
    {
        "name": "NS_Burst_MagentaGlint",
        "target": f"{BURSTS_ROOT}/NS_Burst_MagentaGlint",
        "kind": "burst",
        "donor": DONOR_DIR_BURST,
        "role": "One-shot click burst: electric 90s club neon magenta-pink sparks (The Bronze)",
        "tune": {
            "simTarget": "cpu",
            "emitterDeterminism": True,
            "disableLightRenderers": True,
            "disableComponentRenderers": True,
            "emitters": {"LocationBasedRibbon": {"enabled": False}},
            "spriteMaterials": {"DirectionalBurst": MI_SOFT_GLOW_ADD},
            "spriteAlignment": "unaligned",
            "constants": _burst_constants(
                count=34,
                life_min=0.85,
                life_max=1.45,
                size_min=[14.0, 14.0],
                size_max=[26.0, 26.0],
                cone_axis=[0.0, 0.0, 1.0],
                cone_angle=140.0,
                speed_min=145.0,
                speed_max=250.0,
                gravity=[0.0, 0.0, -140.0],
                color=[3.6, 0.55, 2.75, 1.0],
                vel_scale_min=[1.0, 1.0],
                vel_scale_max=[1.15, 1.15],
                vel_threshold=400.0,
                loop_duration=1.7,
            ),
            "user": {},
        },
        "estParticles": 34,
    },
]

ALL_SYSTEM_SPECS: list[dict] = AMBIENT_SPECS + BURST_SPECS


def spec_sha256(spec: dict) -> str:
    payload = {
        "name": spec["name"],
        "target": spec["target"],
        "donor": spec["donor"],
        "tune": spec["tune"],
        "effectType": EFFECT_TYPE_PATH,
        "fixedBoundsHalf": FIXED_BOUNDS_HALF,
        "toolVersion": TOOL_VERSION,
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def uasset_disk_path(game_path: str) -> Path:
    assert game_path.startswith("/Game/"), game_path
    return CONTENT / (game_path[len("/Game/"):] + ".uasset")


def validate_specs_offline(specs: list[dict]) -> tuple[list[str], list[str]]:
    errors, warnings = [], []
    if len(AMBIENT_SPECS) != 12 or len(BURST_SPECS) != 15:
        errors.append(f"Expected 12 ambient + 15 burst systems, got {len(AMBIENT_SPECS)} + {len(BURST_SPECS)}")
    seen = set()
    mi_assets = {m["asset"] for m in MI_SPECS}
    for s in specs:
        n = s["name"]
        if n in seen:
            errors.append(f"{n}: duplicate name")
        seen.add(n)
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
    if not uasset_disk_path(M_SOFTTOFU_LEAF).is_file():
        errors.append(f"Missing SoftTofu M_Leaf: {M_SOFTTOFU_LEAF}")
    if not uasset_disk_path(T_SOFTTOFU_LEAF).is_file():
        errors.append(f"Missing SoftTofu T_Leaf_Tuto: {T_SOFTTOFU_LEAF}")
    return errors, warnings


def audit_map_specs_user_params(system_user_maps: dict[str, dict[str, str]]) -> dict:
    """Verify every ambientVfx `user` key in map-vfx-specs.json exists with compatible type on the built system."""
    if not SPECS_JSON.is_file():
        return {"ok": False, "error": f"Missing {SPECS_JSON}"}
    data = json.loads(SPECS_JSON.read_text(encoding="utf-8"))
    total_emitters = 0
    total_params_checked = 0
    mismatches = []
    used_keys_by_system: dict[str, set[str]] = {}

    for m in data.get("maps", []):
        slug = m.get("slug", "?")
        for amb in m.get("ambientVfx", []):
            total_emitters += 1
            sys_path = amb.get("system", "")
            exposed = system_user_maps.get(sys_path)
            if exposed is None:
                mismatches.append({"map": slug, "id": amb.get("id"), "system": sys_path, "reason": "system_not_built"})
                continue
            for k, val in (amb.get("user") or {}).items():
                total_params_checked += 1
                used_keys_by_system.setdefault(sys_path, set()).add(k)
                full = k if k.startswith("User.") else f"User.{k}"
                if full not in exposed:
                    mismatches.append({"map": slug, "id": amb.get("id"), "system": sys_path, "param": full, "reason": "UserMissing"})
                    continue
                ntype = exposed[full]
                arity = len(val) if isinstance(val, list) else 1
                type_ok = (
                    (ntype == "NiagaraFloat" and arity == 1)
                    or (ntype == "NiagaraInt32" and arity == 1)
                    or (ntype == "Vector2f" and arity == 2)
                    or (ntype in ("Vector3f", "NiagaraPosition") and arity == 3)
                    or (ntype == "Vector4f" and arity == 4)
                    or (ntype == "LinearColor" and arity in (3, 4))
                )
                if not type_ok:
                    mismatches.append({
                        "map": slug,
                        "id": amb.get("id"),
                        "system": sys_path,
                        "param": full,
                        "reason": f"type_mismatch:{ntype}_vs_arity_{arity}",
                    })

    return {
        "ok": len(mismatches) == 0,
        "totalAmbientEmitters": total_emitters,
        "totalUserParamsChecked": total_params_checked,
        "userMissingCount": len(mismatches),
        "mismatches": mismatches,
        "usedKeysBySystem": {k: sorted(v) for k, v in sorted(used_keys_by_system.items())},
    }


# ======================================================================================
# 4. UE 5.9 In-Editor Authoring (5 Textures, 2 Masters, 7 MIs, 27 Niagara Systems)
# ======================================================================================
def _obj_path(path: str) -> str:
    return path if "." in path.rsplit("/", 1)[-1] else f"{path}.{path.rsplit('/', 1)[-1]}"


def _load(path: str):
    a = u.load_asset(_obj_path(path))
    if a is None:
        raise RuntimeError(f"asset not found: {path}")
    return a


def _get_or_create(path: str, cls, factory):
    if not path.startswith(DIORAMA_ROOT + "/"):
        raise RuntimeError(f"Refusing to author asset outside {DIORAMA_ROOT}/: {path}")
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


def ue_import_textures(force: bool) -> dict:
    eal = u.EditorAssetLibrary
    at = u.AssetToolsHelpers.get_asset_tools()
    disk = ensure_textures_on_disk(force=force)
    out = {}
    for spec in TEXTURE_SPECS:
        asset_path = spec["asset"]
        png_path = disk[asset_path]["png"]
        png_sha = disk[asset_path]["sha256"]
        if eal.does_asset_exist(asset_path) and not force:
            cur = _load(asset_path)
            if eal.get_metadata_tag(cur, SHA_TAG) == png_sha:
                out[asset_path] = {
                    "action": "unchanged",
                    "size": [cur.blueprint_get_size_x(), cur.blueprint_get_size_y()],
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
            raise RuntimeError(f"save texture failed: {asset_path}")
        out[asset_path] = {
            "action": "imported",
            "size": [tex.blueprint_get_size_x(), tex.blueprint_get_size_y()],
            "sha256": png_sha,
        }
    return out


def _build_particle_master(asset_path: str, blend_mode_name: str, additive: bool, force: bool) -> dict:
    eal = u.EditorAssetLibrary
    mel = u.MaterialEditingLibrary
    mat_sha = hashlib.sha256(f"{asset_path}|{blend_mode_name}|{additive}|v{TOOL_VERSION}".encode("utf-8")).hexdigest()
    m, created = _get_or_create(asset_path, u.Material, u.MaterialFactoryNew())
    if not created and not force and eal.get_metadata_tag(m, SHA_TAG) == mat_sha:
        used_sprites = bool(m.get_editor_property("used_with_niagara_sprites"))
        if used_sprites:
            return {
                "action": "unchanged",
                "blend_mode": str(m.get_editor_property("blend_mode")),
                "shading_model": str(m.get_editor_property("shading_model")),
                "used_with_niagara_sprites": used_sprites,
                "expressions": int(mel.get_num_material_expressions(m)),
                "sha256": mat_sha,
            }
    m.modify()
    # Clear existing graph cleanly
    for _ in range(10):
        left = list(mel.get_material_expressions(m))
        if not left:
            break
        for expr in left:
            mel.delete_material_expression(m, expr)
    if mel.get_num_material_expressions(m):
        raise RuntimeError(f"Could not empty material graph of {asset_path}")

    m.set_editor_property("blend_mode", getattr(u.BlendMode, blend_mode_name))
    m.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    m.set_editor_property("two_sided", True)
    m.set_editor_property("disable_depth_test", False)
    m.set_editor_property("translucency_pass", u.MaterialTranslucencyPass.MTP_AFTER_DOF)
    m.set_editor_property("used_with_niagara_sprites", True)
    mel.set_material_usage(m, u.MaterialUsage.MATUSAGE_NIAGARA_SPRITES)
    used_with_niagara_sprites = bool(m.get_editor_property("used_with_niagara_sprites"))
    if not used_with_niagara_sprites:
        raise RuntimeError(f"used_with_niagara_sprites remained False on {asset_path}")

    # Inputs: ParticleColor (honors BOTH RGB and Alpha!), SpriteTex, Tint, EmissiveMul, OpacityMul, AlphaPower
    pcol = mel.create_material_expression(m, u.MaterialExpressionParticleColor, -900, -250)
    tex = mel.create_material_expression(m, u.MaterialExpressionTextureSampleParameter2D, -900, 40)
    tex.set_editor_property("parameter_name", "SpriteTex")
    tex.set_editor_property("texture", _load(T_SOFT_GLOW))
    tex.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_COLOR)

    tint = mel.create_material_expression(m, u.MaterialExpressionVectorParameter, -900, 320)
    tint.set_editor_property("parameter_name", "Tint")
    tint.set_editor_property("default_value", u.LinearColor(1.0, 1.0, 1.0, 1.0))

    p_em = mel.create_material_expression(m, u.MaterialExpressionScalarParameter, -600, 260)
    p_em.set_editor_property("parameter_name", "EmissiveMul")
    p_em.set_editor_property("default_value", 1.0)

    p_ap = mel.create_material_expression(m, u.MaterialExpressionScalarParameter, -600, 440)
    p_ap.set_editor_property("parameter_name", "AlphaPower")
    p_ap.set_editor_property("default_value", 1.0)

    p_op = mel.create_material_expression(m, u.MaterialExpressionScalarParameter, -360, 440)
    p_op.set_editor_property("parameter_name", "OpacityMul")
    p_op.set_editor_property("default_value", 1.0)

    def _conn(src, out_pin, dst, in_pin):
        if mel.connect_material_expressions(src, out_pin, dst, in_pin):
            return
        if out_pin == "RGB" and mel.connect_material_expressions(src, "", dst, in_pin):
            return
        raise RuntimeError(f"Failed to connect {src.get_class().get_name()}.{out_pin!r} -> {dst.get_class().get_name()}.{in_pin!r}")

    # Color chain: ParticleColor.RGB * SpriteTex.RGB * Tint.RGB * EmissiveMul
    c1 = mel.create_material_expression(m, u.MaterialExpressionMultiply, -560, -180)
    c2 = mel.create_material_expression(m, u.MaterialExpressionMultiply, -340, -140)
    c3 = mel.create_material_expression(m, u.MaterialExpressionMultiply, -140, -100)
    _conn(pcol, "RGB", c1, "A")
    _conn(tex, "RGB", c1, "B")
    _conn(c1, "", c2, "A")
    _conn(tint, "", c2, "B")
    _conn(c2, "", c3, "A")
    _conn(p_em, "", c3, "B")

    # Alpha chain: saturate(pow(SpriteTex.A, AlphaPower) * ParticleColor.A * OpacityMul)
    a_pow = mel.create_material_expression(m, u.MaterialExpressionPower, -560, 120)
    a1 = mel.create_material_expression(m, u.MaterialExpressionMultiply, -340, 120)
    a2 = mel.create_material_expression(m, u.MaterialExpressionMultiply, -140, 140)
    a_sat = mel.create_material_expression(m, u.MaterialExpressionSaturate, 60, 140)
    _conn(tex, "A", a_pow, "Base")
    _conn(p_ap, "", a_pow, "Exp")
    _conn(a_pow, "", a1, "A")
    _conn(pcol, "A", a1, "B")
    _conn(a1, "", a2, "A")
    _conn(p_op, "", a2, "B")
    _conn(a2, "", a_sat, "")

    if additive:
        # In Additive blend mode, premultiply emissive by alpha so ParticleAlpha fades cleanly
        c_add = mel.create_material_expression(m, u.MaterialExpressionMultiply, 240, -40)
        _conn(c3, "", c_add, "A")
        _conn(a_sat, "", c_add, "B")
        assert mel.connect_material_property(c_add, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    else:
        assert mel.connect_material_property(c3, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
        assert mel.connect_material_property(a_sat, "", u.MaterialProperty.MP_OPACITY)

    compile_note = "compiled"
    compile_errors = []
    stats_out = {}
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
            compile_note = "deferred_nullrhi"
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
        "compile_mode": compile_note,
        "compile_errors": compile_errors,
        "statistics": stats_out,
        "sha256": mat_sha,
    }


def ue_build_materials(force: bool) -> dict:
    eal = u.EditorAssetLibrary
    mel = u.MaterialEditingLibrary
    masters = {}
    for ms in MASTER_SPECS:
        masters[ms["asset"]] = _build_particle_master(ms["asset"], ms["blend_mode"], ms["additive"], force=force)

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


def _verify_system_describe(path: str, desc_resp: dict, kind: str) -> list[str]:
    issues = []
    d = desc_resp.get("describe") or {}
    if not d:
        return [f"describe failed: {desc_resp.get('error')}"]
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
        # Verify LocationBasedRibbon is disabled and DirectionalBurst is enabled
        by_name = {e.get("name"): e.get("enabled") for e in d.get("emitters", [])}
        if by_name.get("LocationBasedRibbon"):
            issues.append("LocationBasedRibbon still enabled on burst")
        if not by_name.get("DirectionalBurst"):
            issues.append("DirectionalBurst emitter not enabled on burst")
    # Verify effect_type & fixed_bounds on the loaded asset
    asset = _load(path)
    et = asset.get_editor_property("effect_type")
    if et is None or not str(et.get_path_name()).startswith(EFFECT_TYPE_PATH):
        issues.append(f"effect_type mismatch: {et}")
    fb = asset.get_editor_property("fixed_bounds")
    if abs(fb.min.x + FIXED_BOUNDS_HALF) > 1.0 or abs(fb.max.x - FIXED_BOUNDS_HALF) > 1.0:
        issues.append(f"fixed_bounds mismatch: min={fb.min} max={fb.max}")
    return issues


def ue_build_systems(specs: list[dict], force: bool) -> tuple[dict, bool]:
    eal = u.EditorAssetLibrary
    at = u.AssetToolsHelpers.get_asset_tools()
    if not hasattr(u, "S08EnvFxAuthoringLibrary"):
        return {"error": "US08EnvFxAuthoringLibrary missing in editor build"}, False

    effect_type = _load(EFFECT_TYPE_PATH)
    fixed_box = u.Box(
        min=u.Vector(-FIXED_BOUNDS_HALF, -FIXED_BOUNDS_HALF, -FIXED_BOUNDS_HALF),
        max=u.Vector(FIXED_BOUNDS_HALF, FIXED_BOUNDS_HALF, FIXED_BOUNDS_HALF),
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
                    # All tune rules use absolute 'set' values (zero 'mul' rules), so tuning in place
                    # against an existing copy of the same donor is 100% deterministic & UE 5.9-safe.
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
                        "constants",
                        "user",
                    )
                }
                if not tune_res.get("ok") or not tune_res.get("compiled"):
                    raise RuntimeError(f"TuneNiagaraSystem failed: {tune_res.get('errors')}")
                if tune_res.get("unmatchedRules"):
                    raise RuntimeError(f"Unmatched constant rules on {name}: {tune_res.get('unmatchedRules')}")

                # Re-assert metadata tags and save final compiled system
                sys_asset = _load(dst)
                sys_asset.modify()
                sys_asset.set_editor_property("effect_type", effect_type)
                sys_asset.set_editor_property("fixed_bounds", fixed_box)
                eal.set_metadata_tag(sys_asset, SHA_TAG, sha)
                eal.set_metadata_tag(sys_asset, DONOR_TAG, src)
                if not eal.save_loaded_asset(sys_asset, False):
                    raise RuntimeError(f"save_loaded_asset failed for {dst}")

            desc = _describe(dst)
            issues = _verify_system_describe(dst, desc, spec["kind"])
            d = desc.get("describe") or {}
            # Compact yet complete audit record (full emitters, user params, key constants)
            entry["action"] = action
            entry["verifyIssues"] = issues
            entry["ok"] = len(issues) == 0
            entry["effectType"] = EFFECT_TYPE_PATH
            entry["fixedBoundsHalf"] = FIXED_BOUNDS_HALF
            entry["spriteMaterial"] = next(iter((spec["tune"].get("spriteMaterials") or {}).values()), None)
            entry["spriteAlignment"] = spec["tune"].get("spriteAlignment", "unaligned")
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
                # Capture key burst constants from DescribeNiagaraSystem for audit proof
                key_consts = {}
                for script_name, cdict in (d.get("constants") or {}).items():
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


# ======================================================================================
# 5. Concurrency Lock Helper (for --run-ue launcher mode)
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
            return code.value == 259  # STILL_ACTIVE
        return True
    finally:
        ctypes.windll.kernel32.CloseHandle(h)


def _acquire_ue_lock(owner: str = "vfx-library-builder", timeout_s: float = 900.0) -> None:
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
            # Remove stale derived NS_*.uasset files on disk before UE starts so --force always
            # duplicates 100% fresh from pristine donors (avoids UE 5.9 in-memory delete lock).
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
        print("[diorama-vfx] exec:", " ".join(cmd), flush=True)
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
        print(f"[diorama-vfx] UE exit={res.returncode} elapsed={dt:.1f}s", flush=True)
        for line in res.stdout.splitlines():
            if any(k in line for k in ("DIORAMA-VFX-", "Error:", "Traceback", "Exception")):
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
    ap = argparse.ArgumentParser(description="Build & verify the 29-Map Diorama Niagara VFX Library")
    ap.add_argument("--check", action="store_true", help="Plain Python offline validation")
    ap.add_argument("--gen-textures", action="store_true", help="Generate procedural RGBA PNGs to C:/tmp/diorama-vfx-tex")
    ap.add_argument("--run-ue", action="store_true", help="Plain Python: acquire lock & run under UnrealEditor-Cmd")
    ap.add_argument("--nullrhi", action="store_true", help="With --run-ue: pass -nullrhi instead of -AllowCommandletRendering")
    ap.add_argument("--uproject", default=str(DEFAULT_UPROJECT), help="Path to .uproject for --run-ue")
    ap.add_argument("--force", action="store_true", help="Force rebuild of textures, materials, and systems")
    ap.add_argument("--only", default="", help="Comma-separated NS_Diorama_* / NS_Burst_* subset")
    ap.add_argument("--report", default=str(DEFAULT_REPORT), help="JSON audit report output path")
    args = ap.parse_args(argv)

    if args.run_ue and u is None:
        only_list = [n.strip() for n in args.only.split(",") if n.strip()]
        sel_specs = [s for s in ALL_SYSTEM_SPECS if not only_list or s["name"] in only_list]
        fwd = []
        if args.force:
            fwd.append("--force")
        if args.only:
            fwd.extend(["--only", args.only])
        if args.report != str(DEFAULT_REPORT):
            fwd.extend(["--report", args.report])
        return launch_ue_locked(fwd, args.uproject, nullrhi=args.nullrhi, specs_for_force=sel_specs)

    only = [n.strip() for n in args.only.split(",") if n.strip()]
    known = {s["name"] for s in ALL_SYSTEM_SPECS}
    unknown = [n for n in only if n not in known]
    if unknown:
        print(f"DIORAMA-VFX-ERROR unknown systems {unknown}; known: {sorted(known)}")
        return 2
    specs = [s for s in ALL_SYSTEM_SPECS if not only or s["name"] in only]

    started = time.time()
    errors, warnings = validate_specs_offline(specs)
    mode = "check" if (args.check or u is None) else "build"

    report: dict = {
        "schema": "unmatched.diorama-vfx-report/1",
        "tool": "tools/art/diorama/ue_build_diorama_vfx.py",
        "toolVersion": TOOL_VERSION,
        "mode": mode,
        "effectType": EFFECT_TYPE_PATH,
        "fixedBoundsHalf": FIXED_BOUNDS_HALF,
        "counts": {
            "textures": len(TEXTURE_SPECS),
            "masters": len(MASTER_SPECS),
            "materialInstances": len(MI_SPECS),
            "ambientSystems": sum(1 for s in specs if s["kind"] == "ambient"),
            "burstSystems": sum(1 for s in specs if s["kind"] == "burst"),
            "totalSystems": len(specs),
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
            report["textures"] = ue_import_textures(force=args.force)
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

            # Build full User.* parameter matrix & cross-check against map-vfx-specs.json
            user_matrix: dict[str, dict[str, str]] = {}
            supported_summary: dict[str, list[str]] = {}
            for s in ALL_SYSTEM_SPECS:
                if s["name"] in systems_out and systems_out[s["name"]].get("ok"):
                    sup = systems_out[s["name"]].get("supportedUserParams") or {}
                    user_matrix[s["target"]] = {k: v["type"] for k, v in sup.items()}
                    supported_summary[s["name"]] = [k[5:] if k.startswith("User.") else k for k in sorted(sup.keys())]
            report["supportedUserParamsBySystem"] = supported_summary
            if not only:
                audit = audit_map_specs_user_params(user_matrix)
                report["mapSpecsUserAudit"] = audit
                ok = ok and bool(audit.get("ok"))

            # Verify .uasset files exist on disk for every texture, master, MI, and system
            expected_assets = (
                [t["asset"] for t in TEXTURE_SPECS]
                + [m["asset"] for m in MASTER_SPECS]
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

    print(f"DIORAMA-VFX-RESULT ok={ok} mode={mode} systems={len(specs)} elapsed={report['seconds']}s")
    if errors:
        for e in errors:
            print("DIORAMA-VFX-ERROR", e)
    return 0 if ok else 1


if __name__ == "__main__":
    rc = main(sys.argv[1:])
    if u is None:
        sys.exit(rc)
    elif rc != 0:
        raise RuntimeError("Diorama VFX build failed; see DIORAMA-VFX-ERROR / diorama-vfx-report.json")
