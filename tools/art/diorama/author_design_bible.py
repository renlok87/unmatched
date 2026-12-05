#!/usr/bin/env python3
"""Author & mathematically verify the 29-Map Art Director + VFX + Interactivity + Audio Design Bible (v2.1).

Implements 100% of DESIGN-REVIEW.md P0/P1/P2 fixes + Iter-06 adversarial audit rework orders:
  - P0-01: Pixel-verified landmark coordinates & descriptions across all 29 maps (Iter-06 fine-tuned).
  - P0-02: Strict active-mode pulseLightIds matching (lit3d.lights on Sarpedon, conceptPaste.lights on paste)
           enforcing dist2D(hotspot, light) <= 180 UU (plus optional combo multi-light wave).
  - P0-03: Strict dist_to_frame_rect(loc) >= radiusUU + 8.0 UU (ZERO frame overlap, ZERO playfield intrusion!).
  - P0-04: Bulletproof Niagara donors (DirectionalBurst one-shot base for all 15 color-authentic bursts;
           white-base sakura petal MI_Diorama_SakuraPetal; additive MI_Diorama_SoftGlow_Add; zero cartoon moons).
  - P0-05: Sarpedon lit3d preserves curated sarpedon.scene.layout.json FX (no duplicate overlay emitters).
  - P0-06..08 & P1/P2: MusicKeyOf separation, attenuated DIO-* ambient spots (gainMul 0.25-0.32), exclusive
           signature audio, two-stage tapDebounceS (0.45s) + comboCooldownS (4.5s), zero identical combos,
           comboSecondarySfx + comboChainHotspotId, ambient HDR <= 2.0, mov4% balanced 1.0-2.5%.
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[3]
PROFILES_PATH = REPO / "unreal/Unmatched/Config/ArtBoards/S08ArtBoardProfiles.json"
BANK_INL_PATH = REPO / "unreal/Unmatched/Source/Unmatched/S08/S08AudioBankData.inl"
OUT_DIR = REPO / "docs/art-pipeline/map-vfx-interactivity-29"

# ---------------------------------------------------------------------------
# 1. Bulletproof Niagara VFX Palette (/Game/EnvKit/FX/Diorama/)
# ---------------------------------------------------------------------------
VFX_AMBIENT_CATALOG: dict[str, dict[str, Any]] = {
    "NS_Diorama_RainStreaks": {
        "path": "/Game/EnvKit/FX/Diorama/NS_Diorama_RainStreaks",
        "donor": "/Game/EnvKit/FX/NS_Env_Fireflies",
        "spriteMaterial": "/Game/EnvKit/FX/Diorama/MI_Diorama_RainStreak",
        "spriteAlignment": "velocity",
        "role": "Fine velocity-aligned diagonal rain drizzle / storm streaks (soft rain streak MI, zero leaf sprites)",
        "estParticles": 42,
        "reducedMotion": "off",
    },
    "NS_Diorama_SnowFlurries": {
        "path": "/Game/EnvKit/FX/Diorama/NS_Diorama_SnowFlurries",
        "donor": "/Game/EnvKit/FX/NS_Env_Fireflies",
        "spriteMaterial": "/Game/EnvKit/FX/Diorama/MI_Diorama_SoftGlow",
        "spriteAlignment": "unaligned",
        "role": "Soft drifting crystalline snow flurries (replaces inappropriate sakura petals on winter maps)",
        "estParticles": 38,
        "reducedMotion": "off",
    },
    "NS_Diorama_ChimneySmoke": {
        "path": "/Game/EnvKit/FX/Diorama/NS_Diorama_ChimneySmoke",
        "donor": "/Game/EnvKit/FX/NS_Env_Fireflies",
        "spriteMaterial": "/Game/EnvKit/FX/Diorama/MI_Diorama_SoftSmoke",
        "spriteAlignment": "unaligned",
        "role": "Slow rising translucent charcoal/warm chimney smoke plume (with exposed User.Color & low alpha)",
        "estParticles": 24,
        "reducedMotion": "freeze",
    },
    "NS_Diorama_FallingLeaves": {
        "path": "/Game/EnvKit/FX/Diorama/NS_Diorama_FallingLeaves",
        "donor": "/Game/FreeParticle_SoftTofu/Niagara/NS_leaf",
        "spriteMaterial": None,
        "spriteAlignment": "unaligned",
        "role": "Gentle woodland/autumn falling leaves drifting through forest canopies",
        "estParticles": 22,
        "reducedMotion": "off",
    },
    "NS_Diorama_SakuraPetals": {
        "path": "/Game/EnvKit/FX/Diorama/NS_Diorama_SakuraPetals",
        "donor": "/Game/EnvKit/FX/NS_Env_CherryPetals",
        "spriteMaterial": "/Game/EnvKit/FX/Diorama/MI_Diorama_SakuraPetal",
        "spriteAlignment": "unaligned",
        "role": "Lush pink cherry blossom petals swirling slowly around Marmoreal & Azuchi Castle (neutral blush MI_Diorama_SakuraPetal)",
        "estParticles": 30,
        "reducedMotion": "off",
    },
    "NS_Diorama_ArcaneSparks": {
        "path": "/Game/EnvKit/FX/Diorama/NS_Diorama_ArcaneSparks",
        "donor": "/Game/EnvKit/FX/NS_Env_Fireflies",
        "spriteMaterial": "/Game/EnvKit/FX/Diorama/MI_Diorama_SoftGlow",
        "spriteAlignment": "unaligned",
        "role": "Mystical floating golden/emerald/violet arcane motes (soft radial glow, no cartoon stars)",
        "estParticles": 24,
        "reducedMotion": "off",
    },
    "NS_Diorama_ElectricArc": {
        "path": "/Game/EnvKit/FX/Diorama/NS_Diorama_ElectricArc",
        "donor": "/Game/EnvKit/FX/NS_Env_Fireflies",
        "spriteMaterial": "/Game/EnvKit/FX/Diorama/MI_Diorama_SparkStreak",
        "spriteAlignment": "velocity",
        "role": "Crisp intermittent high-voltage fence / turbine / neon spark bursts",
        "estParticles": 20,
        "reducedMotion": "off",
    },
    "NS_Diorama_EmberRise": {
        "path": "/Game/EnvKit/FX/Diorama/NS_Diorama_EmberRise",
        "donor": "/Game/EnvKit/FX/NS_Env_FireEmbers",
        "spriteMaterial": None,
        "spriteAlignment": "unaligned",
        "role": "Warm rising hearth / brazier / torch / forge ember motes",
        "estParticles": 26,
        "reducedMotion": "off",
    },
    "NS_Diorama_WaterSpray": {
        "path": "/Game/EnvKit/FX/Diorama/NS_Diorama_WaterSpray",
        "donor": "/Game/EnvKit/FX/NS_Env_FallsSpray",
        "spriteMaterial": None,
        "spriteAlignment": "unaligned",
        "role": "Subtle mist & spray droplets over canals, rivers, fountains, and harbor docks",
        "estParticles": 26,
        "reducedMotion": "freeze",
    },
    "NS_Diorama_SteamVent": {
        "path": "/Game/EnvKit/FX/Diorama/NS_Diorama_SteamVent",
        "donor": "/Game/EnvKit/FX/NS_Env_Fireflies",
        "spriteMaterial": "/Game/EnvKit/FX/Diorama/MI_Diorama_SoftSmoke",
        "spriteAlignment": "unaligned",
        "role": "Light rising cool-white steam wisps from urban grates, turbines, and vents (exposed User.Color!)",
        "estParticles": 24,
        "reducedMotion": "freeze",
    },
    "NS_Diorama_SunDustMotes": {
        "path": "/Game/EnvKit/FX/Diorama/NS_Diorama_SunDustMotes",
        "donor": "/Game/EnvKit/FX/NS_Env_Fireflies",
        "spriteMaterial": "/Game/EnvKit/FX/Diorama/MI_Diorama_SoftGlow",
        "spriteAlignment": "unaligned",
        "role": "Delicate drifting golden dust / pollen / firefly motes (honors User.Color, soft radial alpha!)",
        "estParticles": 18,
        "reducedMotion": "off",
    },
    "NS_Diorama_AlienSpores": {
        "path": "/Game/EnvKit/FX/Diorama/NS_Diorama_AlienSpores",
        "donor": "/Game/EnvKit/FX/NS_Env_Fireflies",
        "spriteMaterial": "/Game/EnvKit/FX/Diorama/MI_Diorama_SoftGlow",
        "spriteAlignment": "unaligned",
        "role": "Eerie hovering emerald/crimson/spectral glow spores (soft radial orb — ZERO cartoon moons!)",
        "estParticles": 22,
        "reducedMotion": "off",
    },
}

# All 15 one-shot bursts duplicate Engine's pristine DirectionalBurst (LoopBehavior=Once + SpawnBurstInstantaneous!)
# with bespoke color-authentic sprite materials, CPU determinism, and zero light renderers!
VFX_BURST_CATALOG: dict[str, dict[str, Any]] = {
    "NS_Burst_SparkFlare": {
        "path": "/Game/EnvKit/FX/Diorama/Bursts/NS_Burst_SparkFlare",
        "donor": "/Niagara/DefaultAssets/Templates/Systems/DirectionalBurst",
        "spriteMaterial": "/Game/EnvKit/FX/Diorama/MI_Diorama_SparkStreak",
        "role": "One-shot click burst: warm upward hearth/torch/lantern ember shower",
        "durationS": 1.6,
        "estParticles": 36,
    },
    "NS_Burst_ElectricZap": {
        "path": "/Game/EnvKit/FX/Diorama/Bursts/NS_Burst_ElectricZap",
        "donor": "/Niagara/DefaultAssets/Templates/Systems/DirectionalBurst",
        "spriteMaterial": "/Game/EnvKit/FX/Diorama/MI_Diorama_SparkStreak",
        "role": "One-shot click burst: snappy high-voltage radial cyan electric arc sparks",
        "durationS": 1.2,
        "estParticles": 34,
    },
    "NS_Burst_WaterSplash": {
        "path": "/Game/EnvKit/FX/Diorama/Bursts/NS_Burst_WaterSplash",
        "donor": "/Niagara/DefaultAssets/Templates/Systems/DirectionalBurst",
        "spriteMaterial": "/Game/EnvKit/FX/Diorama/MI_Diorama_SoftGlow",
        "role": "One-shot click burst: fountain/canal/river upward droplet splash crown",
        "durationS": 1.4,
        "estParticles": 36,
    },
    "NS_Burst_SmokePuff": {
        "path": "/Game/EnvKit/FX/Diorama/Bursts/NS_Burst_SmokePuff",
        "donor": "/Niagara/DefaultAssets/Templates/Systems/DirectionalBurst",
        "spriteMaterial": "/Game/EnvKit/FX/Diorama/MI_Diorama_SoftSmoke",
        "role": "One-shot click burst: airy rising chimney smoke puff / pressurized steam plume",
        "durationS": 1.9,
        "estParticles": 30,
    },
    "NS_Burst_LeafFlurry": {
        "path": "/Game/EnvKit/FX/Diorama/Bursts/NS_Burst_LeafFlurry",
        "donor": "/Niagara/DefaultAssets/Templates/Systems/DirectionalBurst",
        "spriteMaterial": "/Game/EnvKit/FX/Diorama/MI_Diorama_LeafPetal",
        "role": "One-shot click burst: startled green woodland/tropical canopy leaves & feathers",
        "durationS": 1.8,
        "estParticles": 32,
    },
    "NS_Burst_ArcanePulse": {
        "path": "/Game/EnvKit/FX/Diorama/Bursts/NS_Burst_ArcanePulse",
        "donor": "/Niagara/DefaultAssets/Templates/Systems/DirectionalBurst",
        "spriteMaterial": "/Game/EnvKit/FX/Diorama/MI_Diorama_SoftGlow",
        "role": "One-shot click burst: expanding violet mystic artifact halo (Sanctum Sanctorum)",
        "durationS": 1.6,
        "estParticles": 36,
    },
    "NS_Burst_GoldGlint": {
        "path": "/Game/EnvKit/FX/Diorama/Bursts/NS_Burst_GoldGlint",
        "donor": "/Niagara/DefaultAssets/Templates/Systems/DirectionalBurst",
        "spriteMaterial": "/Game/EnvKit/FX/Diorama/MI_Diorama_SoftGlow_Add",
        "role": "One-shot click burst: crisp additive golden treasure / marble / festive sparkle spray",
        "durationS": 1.5,
        "estParticles": 36,
    },
    "NS_Burst_UfoBeam": {
        "path": "/Game/EnvKit/FX/Diorama/Bursts/NS_Burst_UfoBeam",
        "donor": "/Niagara/DefaultAssets/Templates/Systems/DirectionalBurst",
        "spriteMaterial": "/Game/EnvKit/FX/Diorama/MI_Diorama_SoftGlow_Add",
        "role": "One-shot click burst: vivid emerald UFO tractor beam pulse (strictly McMinnville, OR)",
        "durationS": 1.8,
        "estParticles": 40,
    },
    "NS_Burst_SakuraGust": {
        "path": "/Game/EnvKit/FX/Diorama/Bursts/NS_Burst_SakuraGust",
        "donor": "/Niagara/DefaultAssets/Templates/Systems/DirectionalBurst",
        "spriteMaterial": "/Game/EnvKit/FX/Diorama/MI_Diorama_SakuraPetal",
        "role": "One-shot click burst: airy pink cherry-blossom sakura petal swirl (Marmoreal & Azuchi Castle)",
        "durationS": 1.8,
        "estParticles": 26,
    },
    "NS_Burst_FrostMist": {
        "path": "/Game/EnvKit/FX/Diorama/Bursts/NS_Burst_FrostMist",
        "donor": "/Niagara/DefaultAssets/Templates/Systems/DirectionalBurst",
        "spriteMaterial": "/Game/EnvKit/FX/Diorama/MI_Diorama_SoftGlow_Add",
        "role": "One-shot click burst: icy cyan-blue spectral frost mist / Aard pulse / glacier spray",
        "durationS": 1.7,
        "estParticles": 36,
    },
    "NS_Burst_GoldPulse": {
        "path": "/Game/EnvKit/FX/Diorama/Bursts/NS_Burst_GoldPulse",
        "donor": "/Niagara/DefaultAssets/Templates/Systems/DirectionalBurst",
        "spriteMaterial": "/Game/EnvKit/FX/Diorama/MI_Diorama_SoftGlow_Add",
        "role": "One-shot click burst: radiant warm golden temple/portal/sunlit aura pulse",
        "durationS": 1.6,
        "estParticles": 36,
    },
    "NS_Burst_CrimsonOmen": {
        "path": "/Game/EnvKit/FX/Diorama/Bursts/NS_Burst_CrimsonOmen",
        "donor": "/Niagara/DefaultAssets/Templates/Systems/DirectionalBurst",
        "spriteMaterial": "/Game/EnvKit/FX/Diorama/MI_Diorama_SoftGlow_Add",
        "role": "One-shot click burst: ominous ruby-crimson supernatural flare (Mothman & Hellmouth)",
        "durationS": 1.7,
        "estParticles": 38,
    },
    "NS_Burst_CrimsonZap": {
        "path": "/Game/EnvKit/FX/Diorama/Bursts/NS_Burst_CrimsonZap",
        "donor": "/Niagara/DefaultAssets/Templates/Systems/DirectionalBurst",
        "spriteMaterial": "/Game/EnvKit/FX/Diorama/MI_Diorama_SparkStreak",
        "role": "One-shot click burst: fiery crimson-red neon spark discharge (Hell's Kitchen & Point Pleasant Diner)",
        "durationS": 1.2,
        "estParticles": 32,
    },
    "NS_Burst_EmeraldRune": {
        "path": "/Game/EnvKit/FX/Diorama/Bursts/NS_Burst_EmeraldRune",
        "donor": "/Niagara/DefaultAssets/Templates/Systems/DirectionalBurst",
        "spriteMaterial": "/Game/EnvKit/FX/Diorama/MI_Diorama_SoftGlow_Add",
        "role": "One-shot click burst: enchanted woodland emerald rune shimmer (Fayrlund Forest)",
        "durationS": 1.6,
        "estParticles": 34,
    },
    "NS_Burst_MagentaGlint": {
        "path": "/Game/EnvKit/FX/Diorama/Bursts/NS_Burst_MagentaGlint",
        "donor": "/Niagara/DefaultAssets/Templates/Systems/DirectionalBurst",
        "spriteMaterial": "/Game/EnvKit/FX/Diorama/MI_Diorama_SoftGlow_Add",
        "role": "One-shot click burst: electric 90s club magenta-pink neon sparkle burst (The Bronze)",
        "durationS": 1.5,
        "estParticles": 34,
    },
}

# ---------------------------------------------------------------------------
# 2. Interactive Diorama SFX (31 banks x 2 = 62 WAVs) & 10 New Stereo Ambience Beds
# ---------------------------------------------------------------------------
SFX_DIORAMA_CATALOG: dict[str, dict[str, Any]] = {
    "DIO-TORCH-FLARE":    {"desc": "Warm whoosh & crackling resin flame flare", "variants": 2, "targetLufs": -23},
    "DIO-LANTERN-CLINK":  {"desc": "Brass/glass lantern tap & gentle flame flutter", "variants": 2, "targetLufs": -24},
    "DIO-CHIMNEY-PUFF":   {"desc": "Soft smoky bellows puff & soot draft", "variants": 2, "targetLufs": -24},
    "DIO-WATER-SPLASH":   {"desc": "Clean stone/oar water plop & soft ripple", "variants": 2, "targetLufs": -24},
    "DIO-BELL-TOLL":      {"desc": "Distant resonant bronze bell / clock chime", "variants": 2, "targetLufs": -24},
    "DIO-ELECTRIC-ZAP":   {"desc": "Crisp high-voltage fence arc & capacitor snap", "variants": 2, "targetLufs": -22},
    "DIO-ARCANE-CHIME":   {"desc": "Crystalline harmonic mystic chime & shimmer tail", "variants": 2, "targetLufs": -23},
    "DIO-WOOD-CREAK":     {"desc": "Old timber staircase / ship deck / shutter creak", "variants": 2, "targetLufs": -24},
    "DIO-BIRD-FLUTTER":   {"desc": "Startled woodland bird / crow / pigeon wing flurry", "variants": 2, "targetLufs": -24},
    "DIO-LEAF-GUST":      {"desc": "Breezy sakura petal / foliage canopy swoosh", "variants": 2, "targetLufs": -25},
    "DIO-SNOW-CRUNCH":    {"desc": "Crisp glacial snowdrift crunch & arctic wind whisp", "variants": 2, "targetLufs": -24},
    "DIO-GOLD-CLINK":     {"desc": "Metallic gold coins / nugget pan / treasure clink", "variants": 2, "targetLufs": -23},
    "DIO-STEAM-HISS":     {"desc": "Pressurized urban grate / pipe / turbine steam hiss", "variants": 2, "targetLufs": -24},
    "DIO-NEON-BUZZ":      {"desc": "Flickering glass neon transformer hum & pop", "variants": 2, "targetLufs": -24},
    "DIO-UFO-HUM":        {"desc": "Retro sci-fi theremin warble & low saucer pulse", "variants": 2, "targetLufs": -23},
    "DIO-DINO-RUMBLE":    {"desc": "Low distant prehistoric tremor / subterranean sub-rumble", "variants": 2, "targetLufs": -22},
    "DIO-GONG-SOFT":      {"desc": "Muted Japanese/temple bronze gong resonance", "variants": 2, "targetLufs": -24},
    "DIO-SHIP-BELL":      {"desc": "Nautical brass ship bell & rigging knock", "variants": 2, "targetLufs": -24},
    "DIO-TARGET-THWACK":  {"desc": "Archery arrow thud into straw bullseye target", "variants": 2, "targetLufs": -23},
    "DIO-LUTE-CHORD":     {"desc": "Warm Elizabethan/Venetian lute chord strum", "variants": 2, "targetLufs": -24},
    "DIO-TURBINE-WHINE":  {"desc": "Helicarrier VTOL jet rotor spool-up pulse", "variants": 2, "targetLufs": -23},
    "DIO-SLEIGH-BELLS":   {"desc": "Bright festive brass sleigh bells jingle (Santa exclusive)", "variants": 2, "targetLufs": -24},
    "DIO-SCHOOL-BELL":    {"desc": "Classic Sunnydale metallic hallway bell ring", "variants": 2, "targetLufs": -24},
    "DIO-CLUB-SYNTH":     {"desc": "90s alternative club guitar/bass chord swell", "variants": 2, "targetLufs": -24},
    "DIO-ICE-CRACK":      {"desc": "Deep fjord glacier ice fracture & crystalline ping", "variants": 2, "targetLufs": -23},
    "DIO-MOTH-FLUTTER":   {"desc": "Eerie dark leathery wing flutter & static click (Point Pleasant exclusive)", "variants": 2, "targetLufs": -24},
    "DIO-CAR-HORN-SHORT": {"desc": "Wet metallic Explorer/pickup horn chirp & radio click", "variants": 2, "targetLufs": -24},
    "DIO-KLAXON-BEEP":    {"desc": "Submerged prison Raft / bunker security sonar ping", "variants": 2, "targetLufs": -24},
    "DIO-WAR-HORN":       {"desc": "Low resonant Nordic Viking war horn (Heorot exclusive)", "variants": 2, "targetLufs": -23},
    "DIO-WOLF-HOWL":      {"desc": "Distant cold mountain wolf howl (Yukon / Kaer Morhen)", "variants": 2, "targetLufs": -24},
    "DIO-FAIR-CHIME":     {"desc": "Warm summer boardwalk / Ferris wheel carousel bell chime (Navy Pier)", "variants": 2, "targetLufs": -24},
}

AMB_NEW_BEDS: dict[str, dict[str, Any]] = {
    "AMB-DIORAMA-WINTER":  {"desc": "Howling arctic/mountain wind & crisp snow frost bed", "seconds": 18.0},
    "AMB-DIORAMA-CAVERN":  {"desc": "Deep subterranean echo chamber & slow stone water drips", "seconds": 18.0},
    "AMB-DIORAMA-JUNGLE":  {"desc": "Tropical nocturnal rainstorm & dense Jurassic insects/frogs", "seconds": 18.0},
    "AMB-DIORAMA-SCIFI":   {"desc": "Low-frequency metallic hull hum, turbine air & radar ambience", "seconds": 18.0},
    "AMB-DIORAMA-URBAN":   {"desc": "Distant rainy NYC/city nocturnal street hush & neon buzz", "seconds": 18.0},
    "AMB-DIORAMA-ARCANE":  {"desc": "Warm hushed library hall with subtle ethereal resonant shimmer", "seconds": 18.0},
    "AMB-DIORAMA-TAVERN":  {"desc": "Cozy hearth crackle, distant timber hall warmth & soft murmur", "seconds": 18.0},
    "AMB-DIORAMA-HARBOR":  {"desc": "Gentle canal/lake lapping waves against stone quays & wooden hulls", "seconds": 18.0},
    "AMB-DIORAMA-RURAL":   {"desc": "Midnight countryside crickets, pine breeze & eerie radio static hush", "seconds": 18.0},
    "AMB-DIORAMA-CLUB":    {"desc": "Muffled low-pass 90s warehouse bass pulse & warm indoor reverb", "seconds": 18.0},
}


def _fx(eid: str, sys_name: str, loc: list[float], scale: float = 1.0,
        color: list[float] | None = None, rate: float | None = None,
        radius: float | None = None, warmup: float = 3.0,
        reduced: str | None = None, extra_user: dict[str, Any] | None = None) -> dict[str, Any]:
    cat = VFX_AMBIENT_CATALOG[sys_name]
    user: dict[str, Any] = {}
    if rate is not None:
        user["SpawnRate"] = round(float(rate), 2)
    if radius is not None:
        user["Sphere Radius"] = round(float(radius), 1)
    if color is not None:
        # P1-03: Clamp ambient HDR <= 2.0 so sur/map <= 0.78 stays rock-solid
        user["Color"] = [round(min(2.0, float(c)), 2) for c in color]
    if extra_user:
        for ek, ev in extra_user.items():
            user[ek] = ev
    return {
        "id": eid,
        "system": cat["path"],
        "loc": [round(float(loc[0]), 1), round(float(loc[1]), 1), round(float(loc[2]), 1)],
        "scale": round(float(scale), 2),
        "warmupS": float(warmup),
        "reducedMotion": reduced or cat["reducedMotion"],
        "user": user,
    }


def _spot(bank_id: str, min_s: int, max_s: int, follows: str = "", gain_mul: float | None = None) -> dict[str, Any]:
    # P1-01: Attenuate any DIO-* spot to 0.28 so it sits cleanly inside the -38 LUFS-I ambient bed
    if gain_mul is None:
        gain_mul = 0.28 if bank_id.startswith("DIO-") else 1.0
    d: dict[str, Any] = {"bankId": bank_id, "minS": min_s, "maxS": max_s, "gainMul": round(float(gain_mul), 2)}
    if follows:
        d["follows"] = follows
    return d


def _hs(hid: str, label_ru: str, label_en: str, obj_desc: str, loc: list[float],
        radius: float, burst: str, color: list[float], sfx: str,
        combo_note_ru: str, combo_burst: str, combo_sfx: str,
        combat_reactive: bool = False, scale: float = 1.0,
        combo_sec_sfx: str = "", combo_sec_delay_ms: int = 380,
        combo_chain_id: str = "", combo_all_lights: bool = False,
        sfx_gain: float = 0.62) -> dict[str, Any]:
    bcat = VFX_BURST_CATALOG[burst]
    cbcat = VFX_BURST_CATALOG[combo_burst]
    return {
        "id": hid,
        "labelRu": label_ru,
        "labelEn": label_en,
        "objectDesc": obj_desc,
        "loc": [round(float(loc[0]), 1), round(float(loc[1]), 1), round(float(loc[2]), 1)],
        "radiusUU": float(radius),
        # P0-07: Two-stage Hearthstone timing!
        "tapDebounceS": 0.45,
        "comboCooldownS": 4.5,
        "burstSystem": bcat["path"],
        "burstScale": float(scale),
        "burstColor": [round(float(c), 2) for c in color],
        "burstDurationS": bcat["durationS"],
        "sfxBankId": sfx,
        "sfxGainMul": float(sfx_gain),
        # pulseLightIds auto-matched strictly by distance <= 180 UU against active-mode lights!
        "pulseLightIds": [],
        "comboAllLights": bool(combo_all_lights),
        "combatReactive": bool(combat_reactive),
        "combo": {
            "taps": 3,
            "windowS": 10.0,
            "burstSystem": cbcat["path"],
            "burstScale": round(float(scale) * 1.45, 2),
            "sfxBankId": combo_sfx,
            "secondarySfxBankId": combo_sec_sfx,
            "secondaryDelayMs": int(combo_sec_delay_ms) if combo_sec_sfx else 0,
            "chainHotspotId": combo_chain_id,
            "noteRu": combo_note_ru,
        },
    }


# ---------------------------------------------------------------------------
# 3. ALL 29 MAPS — v2.0 Pixel-Verified Blueprints (100% DESIGN-REVIEW.md fixes applied!)
# ---------------------------------------------------------------------------
MAPS_BLUEPRINT: list[dict[str, Any]] = [
    # 01. MARMOREAL (frame 470x313, paste)
    {
        "slug": "marmoreal", "layoutKey": "marmoreal", "mapKey": "MARMOREAL", "musicKey": "MARMOREAL",
        "wave": "Gold Anchor", "preserveSceneFx": False,
        "atmosphereRu": "Лунный мраморный дворец в цветущей сакуре: живые лепестки, тёплые каменные фонари и золотое сияние портальной лестницы.",
        "windAllowed": True, "waterMode": "none",
        "ambienceBeds": ["AMB-MARMOREAL-BED"],
        "ambienceSpots": [
            _spot("AMB-MARMOREAL-GUST", 15, 40),
            _spot("AMB-MARMOREAL-PETALS", 0, 0, follows="AMB-MARMOREAL-GUST"),
            _spot("AMB-MARMOREAL-LANTERN", 20, 60),
            _spot("AMB-MARMOREAL-BIRD", 90, 180),
        ],
        "ambientVfx": [
            _fx("amb-sakura-nw", "NS_Diorama_SakuraPetals", [-655, -185, 55], 0.95, [1.3, 0.95, 1.05]),
            _fx("amb-sakura-ne", "NS_Diorama_SakuraPetals", [655, -185, 55], 0.95, [1.3, 0.95, 1.05]),
            _fx("amb-fireflies-w", "NS_Diorama_SunDustMotes", [-640, 55, 42], 0.9, [1.9, 1.55, 0.75], rate=1.8, radius=34),
            _fx("amb-fireflies-e", "NS_Diorama_SunDustMotes", [640, 55, 42], 0.9, [1.9, 1.55, 0.75], rate=1.8, radius=34),
            _fx("amb-portal-motes", "NS_Diorama_ArcaneSparks", [0, -395, 40], 0.85, [1.9, 1.55, 0.8]),
        ],
        "hotspots": [
            _hs("hs-marm-portal", "Портальная арка", "Marble Archway", "Центральная золотая арка и мраморная лестница (север)",
                [0, -395, 30], 68, "NS_Burst_GoldPulse", [2.6, 2.1, 0.95], "DIO-ARCANE-CHIME",
                "Три касания пробуждают золотую волну света по всем фонарям Мармореали", "NS_Burst_GoldGlint", "DIO-GONG-SOFT",
                combat_reactive=True, combo_all_lights=True),
            _hs("hs-marm-lantern-w", "Западный фонарь", "West Stone Lantern", "Тёплый каменный фонарь среди сакуры у западного края",
                [-655, 55, 45], 65, "NS_Burst_SparkFlare", [2.8, 1.9, 0.7], "DIO-LANTERN-CLINK",
                "Вспышка западного фонаря перекидывает искру прямо на восточный фонарь!", "NS_Burst_SakuraGust", "AMB-MARMOREAL-PETALS",
                combat_reactive=False, combo_chain_id="hs-marm-lantern-e"),
            _hs("hs-marm-lantern-e", "Восточный фонарь", "East Stone Lantern", "Тёплый каменный фонарь среди сакуры у восточного края",
                [655, 55, 45], 65, "NS_Burst_SparkFlare", [2.8, 1.9, 0.7], "DIO-LANTERN-CLINK",
                "Ответное сияние фонаря будит ночную сову над дворцом", "NS_Burst_GoldGlint", "AMB-MARMOREAL-BIRD",
                combat_reactive=True, combo_sec_sfx="DIO-BIRD-FLUTTER", combo_sec_delay_ms=260),
            _hs("hs-marm-sakura-nw", "Крона сакуры", "Sakura Canopy", "Цветущая крона сакуры у северо-западной балюстрады",
                [-650, -185, 55], 70, "NS_Burst_SakuraGust", [1.55, 1.05, 1.25], "DIO-LEAF-GUST",
                "Порыв ветра закручивает праздничный вихрь розовых лепестков", "NS_Burst_SakuraGust", "AMB-MARMOREAL-GUST",
                combat_reactive=False, combo_sec_sfx="AMB-MARMOREAL-PETALS", combo_sec_delay_ms=280),
        ],
    },
    # 02. SARPEDON (frame 470x313, lit3d — preserves curated sarpedon.scene.layout.json 20+ FX!)
    {
        "slug": "sarpedon", "layoutKey": "sarpedon", "mapKey": "SARPEDON", "musicKey": "SARPEDON",
        "wave": "Gold Anchor", "preserveSceneFx": True,
        "atmosphereRu": "Греческий скалистый остров-крепость в ночном море (lit3d): эталонные 4-слойные костры форта и жаровни, южный каскад водопада и пиратский галеон.",
        "windAllowed": True, "waterMode": "ocean",
        "ambienceBeds": ["AMB-SARPEDON-BED", "AMB-SARPEDON-FALLS", "AMB-SARPEDON-FIRE-FORT", "AMB-SARPEDON-FIRE-BRAZIER", "AMB-SARPEDON-BANNER"],
        "ambienceSpots": [
            _spot("AMB-SARPEDON-RIGGING", 20, 50),
            _spot("AMB-SARPEDON-GULLS", 60, 150),
            _spot("AMB-SARPEDON-CHAIN", 90, 200),
        ],
        "ambientVfx": [],  # P0-05: sarpedon.scene.layout.json already holds 20+ handcrafted lit3d Niagara FX!
        "hotspots": [
            _hs("hs-sarp-fortfire", "Костёр крепости", "Fortress Bonfire", "Пылающий сигнальный костёр у северо-западного форта (fire-fort-core)",
                [-490, -425, 20], 72, "NS_Burst_SparkFlare", [3.2, 1.5, 0.35], "DIO-TORCH-FLARE",
                "Сигнальный огонь форта взметает сноп углей и подаёт сигнал кормовому фонарю галеона!", "NS_Burst_SmokePuff", "DIO-CHIMNEY-PUFF",
                combat_reactive=True, combo_chain_id="hs-sarp-ship-bell", combo_sec_sfx="DIO-TORCH-FLARE", combo_sec_delay_ms=220),
            _hs("hs-sarp-waterfall", "Южный водопад", "Southern Waterfall Cascade", "Бурный водопадный каскад у южной скалы острова (scene-cascade)",
                [-115, 395, 5], 64, "NS_Burst_WaterSplash", [0.85, 0.98, 1.2], "DIO-WATER-SPLASH",
                "Мощный всплеск каскада окатывает скалы и спугивает морских чаек", "NS_Burst_WaterSplash", "AMB-SARPEDON-GULLS",
                combat_reactive=False, combo_sec_sfx="DIO-BIRD-FLUTTER", combo_sec_delay_ms=300),
            _hs("hs-sarp-ship-bell", "Кормовой фонарь галеона", "Ship Stern Brazier", "Светящийся кормовой фонарь пиратского корабля справа внизу (lantern-deck-se)",
                [650, 165, 40], 68, "NS_Burst_SparkFlare", [3.0, 1.9, 0.6], "DIO-SHIP-BELL",
                "Корабельный колокол отбивает склянки под скрип снастей галеона", "NS_Burst_GoldGlint", "AMB-SARPEDON-RIGGING",
                combat_reactive=True),
            _hs("hs-sarp-bow-deck", "Носовая палуба галеона", "Ship Bow Deck & Chain", "Носовая часть пиратского галеона и якорная цепь справа сверху (выше борта)",
                [565, -185, 130], 64, "NS_Burst_SmokePuff", [0.9, 0.9, 0.95], "AMB-SARPEDON-CHAIN",
                "Якорная цепь с грохотом натягивается под звон корабельного колокола", "NS_Burst_SparkFlare", "DIO-SHIP-BELL",
                combat_reactive=False, scale=1.15),
        ],
    },
    # 03. BASKERVILLE MANOR (frame 470x313, paste)
    {
        "slug": "baskerville-manor", "layoutKey": "baskervillemanor", "mapKey": "BASKERVILLEMANOR", "musicKey": "BASKERVILLEMANOR",
        "wave": "Wave 1", "preserveSceneFx": False,
        "atmosphereRu": "Готическое поместье Дартмура в грозовую полночь: треск камина холла, дождь в саду у статуи Баскервильского пса, пыль библиотеки и гроза.",
        "windAllowed": False, "waterMode": "none",
        "ambienceBeds": ["AMB-BASKERVILLEMANOR-BED", "AMB-BASKERVILLEMANOR-FIREPLACE"],
        "ambienceSpots": [
            _spot("AMB-BASKERVILLEMANOR-CREAK", 20, 55),
            _spot("AMB-BASKERVILLEMANOR-THUNDER", 55, 135),
            _spot("AMB-BASKERVILLEMANOR-HOUND", 80, 175),
        ],
        "ambientVfx": [
            _fx("amb-bask-hearth", "NS_Diorama_EmberRise", [-195, -360, 32], 1.0, [2.0, 1.0, 0.3], rate=22.0),
            _fx("amb-bask-chimney", "NS_Diorama_ChimneySmoke", [-195, -405, 55], 0.85, [0.55, 0.55, 0.62]),
            _fx("amb-bask-rain-w", "NS_Diorama_RainStreaks", [-595, -60, 70], 1.15, [0.7, 0.82, 1.0], rate=88.0),
            _fx("amb-bask-rain-sw", "NS_Diorama_RainStreaks", [-585, 130, 70], 1.1, [0.7, 0.82, 1.0], rate=80.0),
            _fx("amb-bask-dust-e", "NS_Diorama_SunDustMotes", [625, -210, 42], 0.95, [1.85, 1.45, 0.75], rate=3.0, radius=38),
            _fx("amb-bask-mist-sw", "NS_Diorama_WaterSpray", [-560, 15, 18], 0.85, [0.72, 0.82, 0.95]),
        ],
        "hotspots": [
            _hs("hs-bask-fireplace", "Камин холла", "Manor Fireplace", "Пылающий каменный камин в северном крыле особняка (внутри очага)",
                [-195, -360, 24], 38, "NS_Burst_SparkFlare", [3.2, 1.45, 0.35], "DIO-TORCH-FLARE",
                "Сквозняк раздувает пламя камина под отдалённый раскат грозы", "NS_Burst_SmokePuff", "AMB-BASKERVILLEMANOR-THUNDER",
                combat_reactive=True),
            _hs("hs-bask-hound", "Статуя Баскервильского пса", "Baskerville Hound Statue", "Бронзовая статуя гончей в дождливом западном саду поместья",
                [-595, 185, 30], 68, "NS_Burst_FrostMist", [0.75, 1.35, 2.35], "AMB-BASKERVILLEMANOR-HOUND",
                "Вспышка молнии озаряет сад под раскат грома и леденящий вой пса!", "NS_Burst_ElectricZap", "AMB-BASKERVILLEMANOR-THUNDER",
                combat_reactive=True, combo_sec_sfx="AMB-BASKERVILLEMANOR-HOUND", combo_sec_delay_ms=480),
            _hs("hs-bask-stairs", "Дубовая лестница", "Grand Staircase", "Скрипучая парадная лестница на северном балконе",
                [175, -395, 35], 68, "NS_Burst_SmokePuff", [0.8, 0.78, 0.72], "AMB-BASKERVILLEMANOR-CREAK",
                "Невидимые шаги поднимаются по старым ступеням под бой напольных часов", "NS_Burst_FrostMist", "DIO-BELL-TOLL",
                combat_reactive=False, combo_sec_sfx="DIO-WOOD-CREAK", combo_sec_delay_ms=320),
            _hs("hs-bask-library", "Торшер библиотеки", "Library Floor Lamp", "Книжные стеллажи и светящийся торшер кабинета справа сверху (lantern-1)",
                [625, -210, 42], 64, "NS_Burst_GoldGlint", [2.6, 1.9, 0.8], "DIO-LANTERN-CLINK",
                "Торшер вспыхивает, приоткрывая тайный механизм книжного шкафа", "NS_Burst_GoldPulse", "DIO-WOOD-CREAK",
                combat_reactive=False),
        ],
    },
    # 04. SHERWOOD FOREST (frame 470x313, paste)
    {
        "slug": "sherwood-forest", "layoutKey": "sherwoodforest", "mapKey": "SHERWOODFOREST", "musicKey": "SHERWOODFOREST",
        "wave": "Wave 1", "preserveSceneFx": False,
        "atmosphereRu": "Золотой час в Шервудском лесу: лагерь разбойников с мишенями, древние дубы, падающая листва, золотые светлячки и журчащий ручей.",
        "windAllowed": True, "waterMode": "river",
        "ambienceBeds": ["AMB-SHERWOODFOREST-BED", "AMB-SHERWOODFOREST-BROOK"],
        "ambienceSpots": [
            _spot("AMB-SHERWOODFOREST-BIRDS", 18, 48),
            _spot("AMB-SHERWOODFOREST-RUSTLE", 22, 58),
            _spot("AMB-SHERWOODFOREST-HORN", 95, 195),
        ],
        "ambientVfx": [
            _fx("amb-sher-camp-embers", "NS_Diorama_EmberRise", [45, -385, 32], 0.95, [2.0, 1.15, 0.35]),
            _fx("amb-sher-leaves-w", "NS_Diorama_FallingLeaves", [-565, -205, 55], 0.95, [1.15, 1.05, 0.55]),
            _fx("amb-sher-leaves-e", "NS_Diorama_FallingLeaves", [595, -90, 55], 0.9, [1.15, 1.05, 0.55]),
            _fx("amb-sher-brook-spray", "NS_Diorama_WaterSpray", [-130, 372, 10], 0.72, [0.85, 1.0, 1.1]),
            _fx("amb-sher-motes-se", "NS_Diorama_SunDustMotes", [595, 75, 40], 0.9, [1.9, 1.65, 0.7], rate=1.8, radius=36),
        ],
        "hotspots": [
            _hs("hs-sher-targets", "Мишени лучников", "Archery Targets", "Соломенные мишени и костёр лагеря Робин Гуда на севере",
                [45, -385, 25], 64, "NS_Burst_SparkFlare", [2.9, 1.9, 0.6], "DIO-TARGET-THWACK",
                "Точное попадание в яблочко и победный клич рога Робин Гуда!", "NS_Burst_GoldGlint", "AMB-SHERWOODFOREST-HORN",
                combat_reactive=True, combo_sec_sfx="DIO-TARGET-THWACK", combo_sec_delay_ms=240),
            _hs("hs-sher-oak", "Древний дуб", "Ancient Sherwood Oak", "Могучий ствол и раскидистая крона Шервудского дуба слева сверху",
                [-565, -205, 45], 70, "NS_Burst_LeafFlurry", [1.1, 1.2, 0.55], "DIO-BIRD-FLUTTER",
                "С кроны срывается стайка лесных птиц под переливы Шервуда", "NS_Burst_GoldGlint", "AMB-SHERWOODFOREST-BIRDS",
                combat_reactive=True),
            _hs("hs-sher-brook", "Лесной ручей", "Babbling Brook", "Прозрачная бирюзовая вода лесного ручья вдоль южного края",
                [-130, 372, 8], 50, "NS_Burst_WaterSplash", [0.85, 1.05, 1.15], "DIO-WATER-SPLASH",
                "Всплеск речной форели осыпает берег серебристыми искрами", "NS_Burst_GoldGlint", "DIO-LEAF-GUST",
                combat_reactive=False, combo_sec_sfx="DIO-WATER-SPLASH", combo_sec_delay_ms=260),
            _hs("hs-sher-glade", "Солнечная поляна", "Sunlit Boulders", "Мшистые валуны и золотая опушка справа",
                [595, 75, 30], 68, "NS_Burst_GoldPulse", [2.4, 2.1, 0.85], "DIO-LEAF-GUST",
                "Золотой рой светлячков взлетает под шорох дубовых листьев", "NS_Burst_LeafFlurry", "AMB-SHERWOODFOREST-RUSTLE",
                combat_reactive=False),
        ],
    },
    # 05. SOHO (frame 470x313, paste)
    {
        "slug": "soho", "layoutKey": "soho", "mapKey": "SOHO", "musicKey": "SOHO",
        "wave": "Wave 1", "preserveSceneFx": False,
        "atmosphereRu": "Туманный викторианский Лондон: моросящий дождь, клубы дыма из печных труб, шипение газовых фонарей и плеск Темзы у причала.",
        "windAllowed": False, "waterMode": "river",
        "ambienceBeds": ["AMB-SOHO-BED", "AMB-SOHO-GASLAMP"],
        "ambienceSpots": [
            _spot("AMB-SOHO-CARRIAGE", 25, 65),
            _spot("AMB-SOHO-CHIME", 65, 155),
            _spot("AMB-SOHO-FOGHORN", 85, 185),
        ],
        "ambientVfx": [
            _fx("amb-soho-rain-w", "NS_Diorama_RainStreaks", [-575, -120, 75], 1.0, [0.75, 0.82, 0.95]),
            _fx("amb-soho-rain-e", "NS_Diorama_RainStreaks", [580, -100, 75], 1.0, [0.75, 0.82, 0.95]),
            _fx("amb-soho-chimney-n", "NS_Diorama_ChimneySmoke", [240, -455, 85], 0.95, [0.6, 0.62, 0.68]),
            _fx("amb-soho-steam-e", "NS_Diorama_SteamVent", [620, 195, 32], 0.8, [0.85, 0.88, 0.95]),
            _fx("amb-soho-motes-w", "NS_Diorama_SunDustMotes", [-508, 15, 38], 0.85, [1.95, 1.45, 0.6], rate=1.8),
            _fx("amb-soho-thames-mist", "NS_Diorama_WaterSpray", [155, 385, 10], 0.72, [0.8, 0.88, 0.98]),
        ],
        "hotspots": [
            _hs("hs-soho-tavern", "Вывеска таверны", "Victorian Tavern Awning", "Тёплая освещённая вывеска и козырёк викторианской таверны на севере (lantern-1)",
                [-35, -365, 34], 40, "NS_Burst_GoldGlint", [3.2, 2.2, 0.8], "DIO-CHIMNEY-PUFF",
                "Вспышка золотых искр над таверной и торжественный бой Вестминстерских курантов!", "NS_Burst_SparkFlare", "AMB-SOHO-CHIME",
                combat_reactive=False, scale=1.15, combo_sec_sfx="DIO-CHIMNEY-PUFF", combo_sec_delay_ms=260),
            _hs("hs-soho-lamp-w", "Фонарь лавки Сохо", "West Shopfront Lamp", "Тёплый уличный фонарь и освещённая витрина у западного фасада",
                [-508, 15, 35], 30, "NS_Burst_SparkFlare", [2.9, 2.0, 0.7], "DIO-LANTERN-CLINK",
                "Стук дверного молотка в тумане под цокот проезжающего кэба", "NS_Burst_SmokePuff", "AMB-SOHO-CARRIAGE",
                combat_reactive=True),
            _hs("hs-soho-lamp-e", "Восточный газовый фонарь", "East Corner Gaslamp", "Яркий газовый фонарь у правого кирпичного угла (lantern-2/3)",
                [625, 210, 35], 65, "NS_Burst_SparkFlare", [3.0, 2.0, 0.7], "DIO-STEAM-HISS",
                "Газовый рожок вспыхивает искрами с шипением лондонского вентиля", "NS_Burst_SmokePuff", "DIO-LANTERN-CLINK",
                combat_reactive=True),
            _hs("hs-soho-rowboat", "Лодка на Темзе", "Thames Rowboat", "Деревянная шлюпка, покачивающаяся у южной пристани Темзы",
                [155, 385, 8], 60, "NS_Burst_WaterSplash", [0.8, 0.9, 1.05], "DIO-WATER-SPLASH",
                "Лодка качается на волне под протяжный гудок баржи в тумане", "NS_Burst_SmokePuff", "AMB-SOHO-FOGHORN",
                combat_reactive=False),
        ],
    },
    # 06. AZUCHI CASTLE (frame 470x271, paste)
    {
        "slug": "azuchi-castle", "layoutKey": "azuchicastle", "mapKey": "AZUCHICASTLE", "musicKey": "MARMOREAL",
        "wave": "Wave 2", "preserveSceneFx": False,
        "atmosphereRu": "Замок Адзути в сумерках периода Сэнгоку: алые врата Тории, угловые фонари торо, цветущая сакура и эхо храмового гонга.",
        "windAllowed": True, "waterMode": "canal",
        "ambienceBeds": ["AMB-MARMOREAL-BED"],
        "ambienceSpots": [
            _spot("AMB-MARMOREAL-GUST", 18, 45),
            _spot("AMB-MARMOREAL-PETALS", 0, 0, follows="AMB-MARMOREAL-GUST"),
            _spot("DIO-GONG-SOFT", 75, 160),
        ],
        "ambientVfx": [
            _fx("amb-azu-sakura-nw", "NS_Diorama_SakuraPetals", [-630, -315, 50], 0.95, [1.45, 0.9, 1.1]),
            _fx("amb-azu-sakura-ne", "NS_Diorama_SakuraPetals", [630, -315, 50], 0.95, [1.45, 0.9, 1.1]),
            _fx("amb-azu-sakura-sw", "NS_Diorama_SakuraPetals", [-580, 220, 42], 0.85, [1.45, 0.9, 1.1]),
            _fx("amb-azu-torii-embers", "NS_Diorama_EmberRise", [0, -345, 38], 0.85, [1.95, 1.15, 0.45]),
            _fx("amb-azu-motes-e", "NS_Diorama_SunDustMotes", [504, 262, 34], 0.85, [1.9, 1.5, 0.7], rate=1.6),
        ],
        "hotspots": [
            _hs("hs-azu-torii", "Врата Тории", "Vermilion Torii Gate", "Алые священные врата Тории и экраны сёдзи на севере",
                [0, -345, 35], 64, "NS_Burst_GoldPulse", [3.0, 1.2, 0.6], "DIO-GONG-SOFT",
                "Глубокий удар храмового гонга зажигает все огни замка Адзути!", "NS_Burst_GoldGlint", "DIO-ARCANE-CHIME",
                combat_reactive=True, combo_all_lights=True),
            _hs("hs-azu-toro-w", "Юго-западный фонарь торо", "SW Toro Lantern", "Светящийся каменный фонарь торо у юго-западного угла замка",
                [-504, 262, 30], 26, "NS_Burst_SparkFlare", [2.9, 1.9, 0.7], "DIO-LANTERN-CLINK",
                "Искра торо срывает рой лепестков и перекидывает свет на восточный торо", "NS_Burst_SakuraGust", "DIO-LEAF-GUST",
                combat_reactive=False, combo_chain_id="hs-azu-toro-e"),
            _hs("hs-azu-toro-e", "Юго-восточный фонарь торо", "SE Toro Lantern", "Светящийся каменный фонарь торо у юго-восточного угла замка",
                [504, 262, 30], 26, "NS_Burst_SparkFlare", [2.9, 1.9, 0.7], "DIO-LANTERN-CLINK",
                "Вспышка фонаря отзывается хрустальным звоном ветряного колокольчика", "NS_Burst_GoldGlint", "DIO-ARCANE-CHIME",
                combat_reactive=True),
            _hs("hs-azu-sakura-ne", "Северо-восточная сакура", "NE Sakura Tree", "Пышная розовая крона сакуры у северо-восточного угла замка",
                [630, -315, 45], 72, "NS_Burst_SakuraGust", [1.55, 1.05, 1.25], "DIO-LEAF-GUST",
                "Обильный сакуровый снегопад проносится вдоль резного карниза", "NS_Burst_SakuraGust", "AMB-MARMOREAL-PETALS",
                combat_reactive=False),
        ],
    },
    # 07. VENICE (frame 470x313, paste)
    {
        "slug": "venice", "layoutKey": "venice", "mapKey": "VENICE", "musicKey": "SOHO",
        "wave": "Wave 2", "preserveSceneFx": False,
        "atmosphereRu": "Золотой вечер в Венеции: мерцающая рябь Гранд-канала, чёрная гондола в юго-западном канале, мраморный мост и тёплые арки палаццо.",
        "windAllowed": False, "waterMode": "canal",
        "ambienceBeds": ["AMB-DIORAMA-HARBOR"],
        "ambienceSpots": [
            _spot("AMB-SARPEDON-GULLS", 55, 135),
            _spot("DIO-BELL-TOLL", 75, 155),
            _spot("DIO-WATER-SPLASH", 30, 75),
        ],
        "ambientVfx": [
            _fx("amb-ven-canal-spray", "NS_Diorama_WaterSpray", [-20, 390, 10], 0.75, [0.95, 0.92, 0.85]),
            _fx("amb-ven-gondola-spray", "NS_Diorama_WaterSpray", [-555, 345, 12], 0.75, [0.85, 0.95, 1.0]),
            _fx("amb-ven-dust-n", "NS_Diorama_SunDustMotes", [-15, -385, 35], 0.9, [1.95, 1.55, 0.75], rate=1.6),
            _fx("amb-ven-sconce-e", "NS_Diorama_EmberRise", [630, -55, 38], 0.85, [2.0, 1.35, 0.45]),
            _fx("amb-ven-sconce-w", "NS_Diorama_SunDustMotes", [-570, -140, 38], 0.8, [1.9, 1.45, 0.7], rate=1.4),
        ],
        "hotspots": [
            _hs("hs-ven-bridge", "Мраморный мост", "Venetian Bridge", "Балюстрада арочного мраморного моста над Гранд-каналом",
                [-15, -425, 32], 64, "NS_Burst_GoldGlint", [3.2, 2.35, 0.85], "DIO-BELL-TOLL",
                "Вечерний перезвон кампанилы и вспорхнувшие с перил голуби", "NS_Burst_LeafFlurry", "DIO-BIRD-FLUTTER",
                combat_reactive=True, scale=1.2),
            _hs("hs-ven-gondola", "Венецианская гондола", "Moored Gondola", "Чёрная гондола, пришвартованная в юго-западном канале",
                [-555, 345, 10], 64, "NS_Burst_WaterSplash", [0.85, 1.0, 1.1], "DIO-WATER-SPLASH",
                "Всплеск весла и романтичный перебор венецианской лютни", "NS_Burst_GoldGlint", "DIO-LUTE-CHORD",
                combat_reactive=False),
            _hs("hs-ven-palazzo", "Аркада палаццо", "Palazzo Lantern", "Светящийся кованый настенный фонарь у арки палаццо справа (lantern-4)",
                [630, -55, 38], 65, "NS_Burst_SparkFlare", [3.0, 2.0, 0.7], "DIO-LANTERN-CLINK",
                "Тёплая вспышка фонаря с венецианским аккордом лютни", "NS_Burst_GoldGlint", "DIO-LUTE-CHORD",
                combat_reactive=True),
            _hs("hs-ven-canal", "Огни Гранд-канала", "Grand Canal Shimmer", "Золотое отражение фонарей на южной воде канала (lantern-1)",
                [-20, 390, 8], 62, "NS_Burst_WaterSplash", [1.3, 1.1, 0.8], "DIO-WATER-SPLASH",
                "Искристая волна расходится золотой рябью под крик морских чаек", "NS_Burst_GoldGlint", "AMB-SARPEDON-GULLS",
                combat_reactive=False),
        ],
    },
    # 08. GLOBE THEATRE (frame 470x313, paste)
    {
        "slug": "globe-theatre", "layoutKey": "globetheatre", "mapKey": "GLOBETHEATRE", "musicKey": "SOHO",
        "wave": "Wave 2", "preserveSceneFx": False,
        "atmosphereRu": "Елизаветинский театр «Глобус»: золотая пыль в лучах рампы, факелы деревянных галерей, реквизит кулис и струны лютни.",
        "windAllowed": False, "waterMode": "none",
        "ambienceBeds": ["AMB-DIORAMA-TAVERN"],
        "ambienceSpots": [
            _spot("DIO-WOOD-CREAK", 25, 65),
            _spot("DIO-LUTE-CHORD", 65, 145),
            _spot("AMB-MARMOREAL-LANTERN", 30, 70),
        ],
        "ambientVfx": [
            _fx("amb-globe-stage-dust", "NS_Diorama_SunDustMotes", [20, -390, 42], 1.15, [2.0, 1.6, 0.8], rate=4.2, radius=55),
            _fx("amb-globe-torch-w", "NS_Diorama_EmberRise", [-518, 170, 36], 1.0, [2.0, 1.25, 0.45], rate=24.0),
            _fx("amb-globe-torch-e", "NS_Diorama_EmberRise", [518, 170, 36], 1.0, [2.0, 1.25, 0.45], rate=24.0),
            _fx("amb-globe-sconce-n", "NS_Diorama_EmberRise", [-105, -405, 42], 0.9, [2.0, 1.35, 0.45], rate=20.0),
            _fx("amb-globe-motes-s", "NS_Diorama_SunDustMotes", [-290, 385, 24], 0.88, [1.9, 1.5, 0.75], rate=3.2, radius=48),
        ],
        "hotspots": [
            _hs("hs-globe-stage", "Авансцена и кулисы", "Backstage Arch", "Светящийся портал сцены под балдахином на севере (lantern-1/2)",
                [20, -390, 35], 68, "NS_Burst_GoldGlint", [3.2, 2.4, 1.0], "DIO-WOOD-CREAK",
                "Вспышка всей театральной рампы и триумфальный аккорд лютни!", "NS_Burst_GoldPulse", "DIO-LUTE-CHORD",
                combat_reactive=True, combo_all_lights=True),
            _hs("hs-globe-balcony-w", "Западный канделябр", "West Stage Candelabra", "Пылающий напольный канделябр у западной галереи театра",
                [-518, 170, 32], 40, "NS_Burst_SparkFlare", [3.0, 1.9, 0.6], "DIO-TORCH-FLARE",
                "Пламя канделябра вспыхивает и перекидывает искру в восточную ложу!", "NS_Burst_GoldGlint", "DIO-WOOD-CREAK",
                combat_reactive=False, combo_chain_id="hs-globe-balcony-e"),
            _hs("hs-globe-balcony-e", "Восточный канделябр", "East Stage Candelabra", "Пылающий напольный канделябр у восточной галереи театра",
                [518, 170, 32], 40, "NS_Burst_SparkFlare", [3.0, 1.9, 0.6], "DIO-LANTERN-CLINK",
                "Сценический светильник разбрасывает золотые искры под перебор лютни", "NS_Burst_GoldGlint", "DIO-LUTE-CHORD",
                combat_reactive=True),
            _hs("hs-globe-props", "Сундук реквизита", "Stage Prop Crates", "Театральные ящики и реквизит у юго-западного входа",
                [-290, 385, 20], 62, "NS_Burst_SmokePuff", [0.95, 0.9, 0.8], "DIO-WOOD-CREAK",
                "Из реквизитного сундука вылетает облако театральной пудры и золотой звон", "NS_Burst_GoldGlint", "DIO-GOLD-CLINK",
                combat_reactive=False),
        ],
    },
    # 09. YUKON (frame 470x271, paste)
    {
        "slug": "yukon", "layoutKey": "yukon", "mapKey": "YUKON", "musicKey": "SHERWOODFOREST",
        "wave": "Wave 2", "preserveSceneFx": False,
        "atmosphereRu": "Осенне-зимний каньон Юкона: мягкие снежинки, дымок фургона старателей, костёр переправы, ледяная река и вой горных волков.",
        "windAllowed": True, "waterMode": "river",
        "ambienceBeds": ["AMB-DIORAMA-WINTER", "AMB-SHERWOODFOREST-BROOK"],
        "ambienceSpots": [
            _spot("AMB-MARMOREAL-GUST", 20, 50),
            _spot("DIO-SNOW-CRUNCH", 45, 100),
            _spot("DIO-WOLF-HOWL", 110, 210),
        ],
        "ambientVfx": [
            _fx("amb-yuk-snow-nw", "NS_Diorama_SnowFlurries", [-560, -160, 60], 0.95, [0.95, 1.0, 1.15]),
            _fx("amb-yuk-snow-ne", "NS_Diorama_SnowFlurries", [560, -150, 60], 0.95, [0.95, 1.0, 1.15]),
            _fx("amb-yuk-camp-smoke", "NS_Diorama_ChimneySmoke", [-535, -15, 48], 0.85, [0.8, 0.85, 0.9]),
            _fx("amb-yuk-river-spray", "NS_Diorama_WaterSpray", [-40, 360, 10], 0.78, [0.85, 0.98, 1.15]),
            _fx("amb-yuk-fire-w", "NS_Diorama_EmberRise", [-535, -15, 34], 0.85, [2.0, 1.25, 0.45]),
        ],
        "hotspots": [
            _hs("hs-yuk-wagon", "Фургон старателей", "Prospector Wagon", "Фонарь и крытый фургон зимней стоянки на северо-западе (lantern-1)",
                [-220, -340, 28], 58, "NS_Burst_GoldGlint", [3.2, 2.3, 0.85], "DIO-LANTERN-CLINK",
                "Фонарь фургона озаряет мешок самородков под звон золотого лотка старателей", "NS_Burst_GoldPulse", "DIO-GOLD-CLINK",
                combat_reactive=False, scale=1.15),
            _hs("hs-yuk-camp-w", "Костёр старателей", "Prospector Campfire", "Пылающий костёр у западной тропы (lantern-4)",
                [-535, -15, 30], 54, "NS_Burst_SparkFlare", [3.1, 1.85, 0.6], "DIO-TORCH-FLARE",
                "Костёр взметает сноп искр в морозный воздух со хрустом снега", "NS_Burst_SmokePuff", "DIO-SNOW-CRUNCH",
                combat_reactive=True),
            _hs("hs-yuk-tent-e", "Фонарь восточной палатки", "East Camp Lantern", "Светящийся походный фонарь у входа в восточную палатку (lantern-5)",
                [508, -45, 28], 30, "NS_Burst_SparkFlare", [3.0, 1.9, 0.65], "DIO-LANTERN-CLINK",
                "Фонарь палатки вспыхивает в морозном тумане, а в горах отвечает далёкий волчий вой", "NS_Burst_FrostMist", "DIO-WOLF-HOWL",
                combat_reactive=True),
            _hs("hs-yuk-river", "Ледяная река Юкон", "Icy Yukon Rapids", "Бурная голубая горная река на юге",
                [-40, 360, 8], 65, "NS_Burst_WaterSplash", [0.8, 1.0, 1.2], "DIO-WATER-SPLASH",
                "Ледяная волна окатывает берег с треском речного льда", "NS_Burst_FrostMist", "DIO-ICE-CRACK",
                combat_reactive=False),
        ],
    },
    # 10. YUKON 1900 (frame 470x271, paste)
    {
        "slug": "yukon-1900", "layoutKey": "yukon1900", "mapKey": "YUKON1900", "musicKey": "SHERWOODFOREST",
        "wave": "Wave 2", "preserveSceneFx": False,
        "atmosphereRu": "Золотая лихорадка Клондайка 1900 года: метель над рублеными избами, дым печей, железнодорожная эстакада и золотодобывающий копёр.",
        "windAllowed": False, "waterMode": "none",
        "ambienceBeds": ["AMB-DIORAMA-WINTER"],
        "ambienceSpots": [
            _spot("DIO-WOOD-CREAK", 25, 65),
            _spot("DIO-GOLD-CLINK", 55, 130),
            _spot("DIO-STEAM-HISS", 70, 150),
        ],
        "ambientVfx": [
            _fx("amb-y19-snow-w", "NS_Diorama_SnowFlurries", [-575, -130, 62], 1.0, [0.95, 1.0, 1.15]),
            _fx("amb-y19-snow-e", "NS_Diorama_SnowFlurries", [580, 120, 58], 1.0, [0.95, 1.0, 1.15]),
            _fx("amb-y19-chimney-nw", "NS_Diorama_ChimneySmoke", [-385, -375, 48], 0.9, [0.75, 0.78, 0.85]),
            _fx("amb-y19-chimney-ne", "NS_Diorama_ChimneySmoke", [330, -355, 48], 0.85, [0.75, 0.78, 0.85]),
            _fx("amb-y19-steam-w", "NS_Diorama_SteamVent", [-545, 20, 28], 0.8, [0.9, 0.94, 1.0]),
        ],
        "hotspots": [
            _hs("hs-y19-cabin-nw", "Изба золотоискателей", "Klondike Log Cabin", "Заснеженная бревенчатая изба с тёплыми окнами (lantern-2)",
                [-385, -375, 42], 68, "NS_Burst_SmokePuff", [0.88, 0.88, 0.92], "DIO-CHIMNEY-PUFF",
                "Труба пыхтит искрами, а из избы доносится весёлый звон золотых монет", "NS_Burst_SparkFlare", "DIO-GOLD-CLINK",
                combat_reactive=False),
            _hs("hs-y19-assay-ne", "Пробирная палата", "Assay Office", "Светящийся сруб пробирной конторы Клондайка (lantern-1)",
                [330, -355, 35], 68, "NS_Burst_GoldGlint", [3.1, 2.3, 0.8], "DIO-GOLD-CLINK",
                "Взвешивание крупного самородка Клондайка под удар станционного колокола!", "NS_Burst_GoldPulse", "DIO-BELL-TOLL",
                combat_reactive=True),
            _hs("hs-y19-trestle", "Железнодорожный мост", "Railroad Trestle", "Заснеженная деревянная ж/д эстакада и рельсы слева",
                [-545, 20, 25], 60, "NS_Burst_SmokePuff", [0.92, 0.95, 1.0], "DIO-STEAM-HISS",
                "Скрип промёрзших шпал и мощный выхлоп пара невидимого паровоза", "NS_Burst_SparkFlare", "DIO-WOOD-CREAK",
                combat_reactive=True, combo_sec_sfx="DIO-STEAM-HISS", combo_sec_delay_ms=260),
            _hs("hs-y19-minehead", "Шахтный копёр", "Mine Headframe", "Деревянная вышка прииска с фонарём справа",
                [605, -105, 35], 68, "NS_Burst_SparkFlare", [3.0, 2.0, 0.7], "DIO-LANTERN-CLINK",
                "Шахтный подъёмник звякает цепью и осыпает золотую породу", "NS_Burst_GoldGlint", "AMB-SARPEDON-CHAIN",
                combat_reactive=False),
        ],
    },
    # 11. HEOROT (frame 470x271, paste)
    {
        "slug": "heorot", "layoutKey": "heorot", "mapKey": "HEOROT", "musicKey": "SARPEDON",
        "wave": "Wave 2", "preserveSceneFx": False,
        "atmosphereRu": "Скандинавский пиршественный зал Хеорот среди заснеженных фьордов: пылающие жаровни, угли, метель, боевой рог викингов и треск льда.",
        "windAllowed": False, "waterMode": "none",
        "ambienceBeds": ["AMB-DIORAMA-WINTER", "AMB-SARPEDON-FIRE-FORT"],
        "ambienceSpots": [
            _spot("DIO-ICE-CRACK", 40, 100),
            _spot("DIO-WOOD-CREAK", 30, 75),
            _spot("DIO-WAR-HORN", 110, 210),
        ],
        "ambientVfx": [
            _fx("amb-heo-bonfire-n", "NS_Diorama_EmberRise", [-180, -345, 35], 1.0, [2.0, 1.05, 0.3]),
            _fx("amb-heo-smoke-n", "NS_Diorama_ChimneySmoke", [-180, -365, 52], 0.85, [0.65, 0.65, 0.7]),
            _fx("amb-heo-brazier-e", "NS_Diorama_EmberRise", [570, 75, 35], 0.95, [2.0, 1.15, 0.35]),
            _fx("amb-heo-snow-w", "NS_Diorama_SnowFlurries", [-575, -140, 58], 0.95, [0.9, 0.98, 1.15]),
            _fx("amb-heo-snow-e", "NS_Diorama_SnowFlurries", [575, -140, 58], 0.95, [0.9, 0.98, 1.15]),
        ],
        "hotspots": [
            _hs("hs-heo-bonfire", "Очаг Хеорота", "Mead Hall Bonfire", "Пылающий костёр у северного фронтона зала викингов (lantern-4)",
                [-180, -345, 30], 64, "NS_Burst_SparkFlare", [3.3, 1.5, 0.35], "DIO-TORCH-FLARE",
                "Языки пламени взвиваются под грозный зов скандинавского рога викингов!", "NS_Burst_GoldGlint", "DIO-WAR-HORN",
                combat_reactive=True, combo_all_lights=True),
            _hs("hs-heo-brazier-w", "Западная жаровня", "West Viking Brazier", "Пылающая жаровня у заснеженных скал слева (lantern-1)",
                [-570, 15, 30], 68, "NS_Burst_SparkFlare", [3.2, 1.6, 0.45], "DIO-TORCH-FLARE",
                "Смоляной огонь вспыхивает и зажигает парную восточную жаровню!", "NS_Burst_SmokePuff", "DIO-LANTERN-CLINK",
                combat_reactive=False, combo_chain_id="hs-heo-brazier-e"),
            _hs("hs-heo-brazier-e", "Восточная жаровня", "East Viking Brazier", "Жаркий костёр и воинские щиты справа (lantern-2)",
                [570, 75, 30], 68, "NS_Burst_SparkFlare", [3.3, 1.5, 0.4], "DIO-TORCH-FLARE",
                "Сноп искр разлетается по сугробам под леденящий рык Гренделя во тьме", "NS_Burst_FrostMist", "DIO-DINO-RUMBLE",
                combat_reactive=True),
            _hs("hs-heo-fjord", "Лёд фьорда", "Frozen Fjord Ice", "Замёрзший голубой фьорд вдоль южного края",
                [-120, 355, 8], 66, "NS_Burst_WaterSplash", [0.75, 1.05, 1.3], "DIO-ICE-CRACK",
                "Мощная трещина пробегает по ледяному панцирю фьорда со скрипом снега", "NS_Burst_SmokePuff", "DIO-SNOW-CRUNCH",
                combat_reactive=False),
        ],
    },
    # 12. HANGING GARDENS (frame 470x313, paste)
    {
        "slug": "hanging-gardens", "layoutKey": "hanginggardens", "mapKey": "HANGINGGARDENS", "musicKey": "MARMOREAL",
        "wave": "Wave 3", "preserveSceneFx": False,
        "atmosphereRu": "Висячие сады Вавилона в лучах заката: лазурная аркада Иштар, ступенчатый водопад, южная жаровня благовоний и бирюзовый оазис.",
        "windAllowed": True, "waterMode": "waterfall",
        "ambienceBeds": ["AMB-SHERWOODFOREST-BROOK", "AMB-MARMOREAL-BED"],
        "ambienceSpots": [
            _spot("AMB-SHERWOODFOREST-BIRDS", 22, 55),
            _spot("DIO-LEAF-GUST", 28, 68),
            _spot("DIO-WATER-SPLASH", 35, 80),
        ],
        "ambientVfx": [
            _fx("amb-hg-falls-w", "NS_Diorama_WaterSpray", [-575, 35, 28], 1.0, [0.8, 1.05, 1.15]),
            _fx("amb-hg-pool-s", "NS_Diorama_WaterSpray", [60, 390, 10], 0.75, [0.75, 1.08, 1.18]),
            _fx("amb-hg-dust-n", "NS_Diorama_SunDustMotes", [0, -395, 42], 0.85, [1.9, 1.55, 0.75], rate=1.7, radius=36),
            _fx("amb-hg-leaves-e", "NS_Diorama_FallingLeaves", [575, -135, 48], 0.9, [1.0, 1.25, 0.65]),
            _fx("amb-hg-brazier-se", "NS_Diorama_EmberRise", [615, 345, 35], 0.85, [2.0, 1.25, 0.45]),
        ],
        "hotspots": [
            _hs("hs-hg-ishtar", "Аркада Иштар", "Ishtar Arcade", "Центральная лазурная вавилонская аркада и факелы на севере (lantern-4)",
                [0, -395, 35], 68, "NS_Burst_GoldGlint", [3.0, 2.2, 0.9], "DIO-GONG-SOFT",
                "Солнечный луч вспыхивает на лазурной плитке Иштар под храмовый звон!", "NS_Burst_GoldPulse", "DIO-ARCANE-CHIME",
                combat_reactive=True),
            _hs("hs-hg-terrace-w", "Террасный водопад", "Terrace Waterfall", "Ступенчатый песчаниковый водопад среди пальм слева",
                [-575, 35, 30], 70, "NS_Burst_WaterSplash", [0.8, 1.1, 1.2], "DIO-WATER-SPLASH",
                "Каскад оживает радужной дымкой и пением экзотических птиц", "NS_Burst_LeafFlurry", "AMB-SHERWOODFOREST-BIRDS",
                combat_reactive=False),
            _hs("hs-hg-brazier-e", "Вавилонская жаровня", "Babylonian Brazier", "Пылающая храмовая чаша с благовониями в юго-восточном углу (lantern-3)",
                [615, 345, 30], 70, "NS_Burst_SparkFlare", [3.1, 1.85, 0.55], "DIO-TORCH-FLARE",
                "Вспышка пряных благовоний окутывает террасу золотой дымкой", "NS_Burst_SmokePuff", "DIO-ARCANE-CHIME",
                combat_reactive=True),
            _hs("hs-hg-oasis", "Оазисный бассейн", "Oasis Reflecting Pool", "Бирюзовый зеркальный водоём у южной ступени",
                [60, 390, 8], 64, "NS_Burst_WaterSplash", [0.7, 1.15, 1.2], "DIO-WATER-SPLASH",
                "Водная гладь оазиса вспыхивает золотыми искрами на закате", "NS_Burst_GoldGlint", "DIO-ARCANE-CHIME",
                combat_reactive=False),
        ],
    },
    # 13. KING SOLOMON'S MINE (frame 470x271, paste)
    {
        "slug": "king-solomons-mine", "layoutKey": "kingsolomonsmine", "mapKey": "KINGSOLOMONSMINE", "musicKey": "SARPEDON",
        "wave": "Wave 3", "preserveSceneFx": False,
        "atmosphereRu": "Подземная сокровищница царя Соломона: пылающие алтарные чаши, светящиеся голубые кристаллы грота, звон золота и эхо бездны.",
        "windAllowed": False, "waterMode": "none",
        "ambienceBeds": ["AMB-DIORAMA-CAVERN", "AMB-SARPEDON-FIRE-BRAZIER"],
        "ambienceSpots": [
            _spot("DIO-GOLD-CLINK", 38, 88),
            _spot("DIO-WATER-SPLASH", 28, 68),
            _spot("DIO-ARCANE-CHIME", 65, 145),
        ],
        "ambientVfx": [
            _fx("amb-ksm-altar-nw", "NS_Diorama_EmberRise", [-180, -330, 36], 1.15, [2.0, 1.25, 0.35], rate=24.0),
            _fx("amb-ksm-altar-ne", "NS_Diorama_EmberRise", [185, -330, 36], 1.15, [2.0, 1.25, 0.35], rate=24.0),
            _fx("amb-ksm-crystal-w", "NS_Diorama_ArcaneSparks", [-535, 65, 28], 1.05, [0.65, 1.65, 2.0], rate=12.0),
            _fx("amb-ksm-crystal-e", "NS_Diorama_ArcaneSparks", [535, 65, 28], 1.05, [0.65, 1.65, 2.0], rate=12.0),
            _fx("amb-ksm-lake-mist", "NS_Diorama_WaterSpray", [0, 360, 12], 1.1, [0.75, 1.0, 1.18], rate=26.0, radius=95),
        ],
        "hotspots": [
            _hs("hs-ksm-vault", "Западная чаша алтаря", "West Treasure Brazier", "Пылающая золотая чаша сокровищницы слева на севере (lantern-2)",
                [-180, -330, 30], 50, "NS_Burst_GoldGlint", [3.4, 2.4, 0.7], "DIO-GOLD-CLINK",
                "Тайник Соломона озаряется каскадом золота и зажигает парную чашу!", "NS_Burst_GoldPulse", "DIO-ARCANE-CHIME",
                combat_reactive=True, combo_chain_id="hs-ksm-brazier-ne"),
            _hs("hs-ksm-brazier-ne", "Восточная чаша алтаря", "East Altar Brazier", "Пылающая ритуальная чаша справа на севере (lantern-1)",
                [185, -330, 30], 50, "NS_Burst_SparkFlare", [3.4, 1.7, 0.4], "DIO-TORCH-FLARE",
                "Древний огонь вспыхивает и отдаётся гулким ударом гонга в сводах", "NS_Burst_GoldGlint", "DIO-GONG-SOFT",
                combat_reactive=True),
            _hs("hs-ksm-grotto-w", "Западное кристальное озеро", "West Crystal Grotto", "Светящееся голубое озеро у западной стены грота (lantern-4)",
                [-535, 65, 25], 54, "NS_Burst_FrostMist", [0.8, 2.4, 3.2], "DIO-ARCANE-CHIME",
                "Кристаллы отзываются перезвоном и всплеском подземного ключа", "NS_Burst_WaterSplash", "DIO-WATER-SPLASH",
                combat_reactive=False, combo_sec_sfx="DIO-ARCANE-CHIME", combo_sec_delay_ms=260),
            _hs("hs-ksm-pool-e", "Восточное кристальное озеро", "East Crystal Pool", "Светящееся бирюзовое озеро справа у рудника",
                [535, 65, 25], 54, "NS_Burst_WaterSplash", [0.7, 2.0, 2.8], "DIO-WATER-SPLASH",
                "Капля с потолка вызывает бирюзовый всплеск и блеск самородков", "NS_Burst_GoldGlint", "DIO-GOLD-CLINK",
                combat_reactive=False),
        ],
    },
    # 14. RAPTOR PADDOCK (frame 470x271, paste)
    {
        "slug": "raptor-paddock", "layoutKey": "raptorpaddock", "mapKey": "RAPTORPADDOCK", "musicKey": "SARPEDON",
        "wave": "Wave 3", "preserveSceneFx": False,
        "atmosphereRu": "Тропический загон велоцирапторов Парка Юрского периода: ливень, северные вышки электрозабора с красными маяками и тени в папоротниках.",
        "windAllowed": True, "waterMode": "none",
        "ambienceBeds": ["AMB-DIORAMA-JUNGLE"],
        "ambienceSpots": [
            _spot("DIO-DINO-RUMBLE", 70, 155),
            _spot("AMB-BASKERVILLEMANOR-THUNDER", 75, 165),
            _spot("DIO-LEAF-GUST", 28, 70),
        ],
        "ambientVfx": [
            _fx("amb-rap-rain-w", "NS_Diorama_RainStreaks", [-575, -80, 68], 1.25, [0.72, 0.88, 0.82], rate=92.0),
            _fx("amb-rap-rain-e", "NS_Diorama_RainStreaks", [575, -80, 68], 1.25, [0.72, 0.88, 0.82], rate=92.0),
            _fx("amb-rap-rain-sw", "NS_Diorama_RainStreaks", [-565, 165, 68], 1.15, [0.72, 0.88, 0.82], rate=78.0),
            _fx("amb-rap-arc-nw", "NS_Diorama_ElectricArc", [-355, -355, 40], 0.95, [0.7, 1.75, 2.0]),
            _fx("amb-rap-arc-ne", "NS_Diorama_ElectricArc", [345, -355, 40], 0.95, [2.0, 0.65, 0.5]),
            _fx("amb-rap-steam-n", "NS_Diorama_SteamVent", [0, -355, 38], 0.85, [0.85, 0.95, 0.95]),
        ],
        "hotspots": [
            _hs("hs-rap-bunker", "Смотровой бункер", "Observation Bunker", "Подсвеченная бетонная смотровая башня наверху по центру (lantern-1)",
                [0, -342, 30], 60, "NS_Burst_ElectricZap", [1.5, 2.5, 3.2], "DIO-KLAXON-BEEP",
                "Прожектор бункера моргает тревогой по всему периметру загона!", "NS_Burst_SparkFlare", "DIO-ELECTRIC-ZAP",
                combat_reactive=True, combo_all_lights=True),
            _hs("hs-rap-fence-w", "Северо-западный электрозабор", "NW Voltage Fence Tower", "Высоковольтная вышка ограждения с красным маяком на севере слева (lantern-2)",
                [-355, -355, 40], 68, "NS_Burst_ElectricZap", [0.8, 2.4, 3.6], "DIO-ELECTRIC-ZAP",
                "Перегрузка 10 000 вольт пробивает дугу на восточную вышку под рык раптора!", "NS_Burst_SmokePuff", "DIO-DINO-RUMBLE",
                combat_reactive=True, combo_chain_id="hs-rap-fence-e"),
            _hs("hs-rap-fence-e", "Северо-восточный маяк", "NE Warning Gate", "Высоковольтные ворота и красный маяк тревоги на севере справа (lantern-3)",
                [345, -355, 40], 68, "NS_Burst_ElectricZap", [3.4, 0.7, 0.5], "DIO-ELECTRIC-ZAP",
                "Ограждение искрит, из тропических зарослей доносится тревожный шорох", "NS_Burst_LeafFlurry", "DIO-LEAF-GUST",
                combat_reactive=False),
            _hs("hs-rap-jungle-s", "Заросли папоротника", "Jungle Undergrowth", "Густые тропические папоротники и монстера у юго-восточной обочины",
                [225, 355, 22], 66, "NS_Burst_LeafFlurry", [0.7, 1.3, 0.6], "DIO-LEAF-GUST",
                "Папоротники резко раздвигаются под низкий рык затаившегося хищника", "NS_Burst_WaterSplash", "DIO-DINO-RUMBLE",
                combat_reactive=False),
        ],
    },
    # 15. T-REX PADDOCK (frame 470x271, paste)
    {
        "slug": "t-rex-paddock", "layoutKey": "trexpaddock", "mapKey": "TREXPADDOCK", "musicKey": "SARPEDON",
        "wave": "Wave 3", "preserveSceneFx": False,
        "atmosphereRu": "Ночной шторм в загоне Ти-Рекса: ливень, пробитый электрозабор, застрявший внедорожник Explorer со светящимися фарами и дрожь луж.",
        "windAllowed": True, "waterMode": "none",
        "ambienceBeds": ["AMB-DIORAMA-JUNGLE"],
        "ambienceSpots": [
            _spot("AMB-BASKERVILLEMANOR-THUNDER", 35, 90),
            _spot("DIO-DINO-RUMBLE", 55, 125),
            _spot("DIO-WATER-SPLASH", 30, 75),
        ],
        "ambientVfx": [
            _fx("amb-trex-rain-nw", "NS_Diorama_RainStreaks", [-570, -140, 72], 1.1, [0.72, 0.85, 1.0]),
            _fx("amb-trex-rain-ne", "NS_Diorama_RainStreaks", [575, 120, 72], 1.1, [0.72, 0.85, 1.0]),
            _fx("amb-trex-fence-arc", "NS_Diorama_ElectricArc", [-80, -355, 38], 1.0, [0.8, 1.8, 2.0]),
            _fx("amb-trex-suv-smoke", "NS_Diorama_SteamVent", [-565, 130, 30], 0.85, [0.85, 0.9, 0.95]),
            _fx("amb-trex-puddle-spray", "NS_Diorama_WaterSpray", [-100, 355, 10], 0.75, [0.75, 0.9, 1.05]),
        ],
        "hotspots": [
            _hs("hs-trex-fence", "Пробитый электрозабор", "Breached Steel Fence", "Разорванные высоковольтные тросы забора на севере",
                [-80, -355, 35], 68, "NS_Burst_ElectricZap", [0.8, 2.5, 3.6], "DIO-ELECTRIC-ZAP",
                "Обрыв кабеля взрывается синей дугой под оглушительный раскат грома!", "NS_Burst_SparkFlare", "AMB-BASKERVILLEMANOR-THUNDER",
                combat_reactive=True),
            _hs("hs-trex-suv", "Внедорожник Explorer", "Jurassic Explorer SUV", "Стоящий на колёсах жёлто-зелёный Ford Explorer со светящимися фарами слева (lantern-2)",
                [-565, 130, 25], 68, "NS_Burst_ElectricZap", [3.0, 2.6, 0.8], "DIO-CAR-HORN-SHORT",
                "Фары мигают, гудок внедорожника будит грозный рёв Ти-Рекса!", "NS_Burst_SmokePuff", "DIO-CAR-HORN-SHORT",
                combat_reactive=True, combo_sec_sfx="DIO-DINO-RUMBLE", combo_sec_delay_ms=440),
            _hs("hs-trex-shelter", "Аварийный бункер", "Emergency Floodlight", "Бетонное укрытие с тёплым аварийным прожектором справа (lantern-1)",
                [595, -120, 30], 68, "NS_Burst_SparkFlare", [3.2, 2.4, 0.9], "DIO-KLAXON-BEEP",
                "Аварийный прожектор мигает, выхватывая струи тропического ливня", "NS_Burst_ElectricZap", "DIO-ELECTRIC-ZAP",
                combat_reactive=False),
            _hs("hs-trex-puddle", "Дрожащая лужа", "Tremor Puddle", "Дождевая лужа на южной дороге парка",
                [-100, 355, 8], 66, "NS_Burst_WaterSplash", [0.75, 0.95, 1.15], "DIO-WATER-SPLASH",
                "Концентрическая рябь вздымается от тяжёлой поступи Ти-Рекса!", "NS_Burst_SmokePuff", "DIO-DINO-RUMBLE",
                combat_reactive=True),
        ],
    },
    # 16. HELL'S KITCHEN (frame 470x313, paste)
    {
        "slug": "hells-kitchen", "layoutKey": "hellskitchen", "mapKey": "HELLSKITCHEN", "musicKey": "SOHO",
        "wave": "Wave 3", "preserveSceneFx": False,
        "atmosphereRu": "Ночной дождь в Адской Кухне Нью-Йорка: багровый неон, культовая вывеска Josie's Bar, парящие уличные решётки и гул мегаполиса.",
        "windAllowed": False, "waterMode": "none",
        "ambienceBeds": ["AMB-DIORAMA-URBAN", "AMB-SOHO-BED"],
        "ambienceSpots": [
            _spot("DIO-NEON-BUZZ", 30, 75),
            _spot("DIO-STEAM-HISS", 32, 78),
            _spot("AMB-BASKERVILLEMANOR-THUNDER", 90, 180),
        ],
        "ambientVfx": [
            _fx("amb-hk-rain-w", "NS_Diorama_RainStreaks", [-580, -110, 72], 1.0, [0.85, 0.78, 0.92]),
            _fx("amb-hk-rain-e", "NS_Diorama_RainStreaks", [580, -110, 72], 1.0, [0.95, 0.78, 0.75]),
            _fx("amb-hk-steam-s", "NS_Diorama_SteamVent", [150, 412, 16], 0.75, [0.92, 0.92, 0.98]),
            _fx("amb-hk-chimney-nw", "NS_Diorama_ChimneySmoke", [-260, -390, 52], 0.85, [0.65, 0.62, 0.68]),
            _fx("amb-hk-neon-n", "NS_Diorama_ElectricArc", [-10, -390, 42], 0.85, [2.0, 0.45, 0.45]),
        ],
        "hotspots": [
            _hs("hs-hk-neon", "Багровый неон", "Crimson Neon Sign", "Яркая красная неоновая вывеска на северном фасаде (lantern-1)",
                [-10, -390, 40], 64, "NS_Burst_CrimsonZap", [3.5, 0.55, 0.48], "DIO-NEON-BUZZ",
                "Неоновая трубка искрит замыканием и перемаргивается с Josie's Bar!", "NS_Burst_SparkFlare", "DIO-ELECTRIC-ZAP",
                combat_reactive=True, combo_chain_id="hs-hk-josies"),
            _hs("hs-hk-josies", "Вывеска Josie's Bar", "Josie's Bar Neon", "Культовая светящаяся вывеска «JOSIE'S BAR» в западном переулке",
                [-545, 15, 35], 60, "NS_Burst_SparkFlare", [3.2, 1.8, 0.6], "DIO-NEON-BUZZ",
                "Неон бара мигает, с крыши срывается стая ночных голубей", "NS_Burst_LeafFlurry", "DIO-BIRD-FLUTTER",
                combat_reactive=False),
            _hs("hs-hk-corner-e", "Угловая витрина", "East Tenement Corner", "Оранжевый свет витрины и уличный угол справа (lantern-3)",
                [585, 190, 35], 68, "NS_Burst_SparkFlare", [3.3, 1.7, 0.5], "DIO-LANTERN-CLINK",
                "Витрина вспыхивает под короткий клаксон ночного такси на перекрёстке", "NS_Burst_ElectricZap", "DIO-CAR-HORN-SHORT",
                combat_reactive=True),
            _hs("hs-hk-grate", "Паровая решётка", "NYC Steam Grate", "Мокрый тротуар и люк теплотрассы у южной кромки",
                [150, 405, 12], 64, "NS_Burst_SmokePuff", [0.92, 0.94, 1.0], "DIO-STEAM-HISS",
                "Мощный столб горячего нью-йоркского пара вырывается под грохот люка!", "NS_Burst_WaterSplash", "AMB-SARPEDON-CHAIN",
                combat_reactive=False, scale=1.15, combo_sec_sfx="DIO-STEAM-HISS", combo_sec_delay_ms=220),
        ],
    },
    # 17. HELICARRIER (frame 470x313, paste — musicKey SARPEDON for action drive!)
    {
        "slug": "helicarrier", "layoutKey": "helicarrier", "mapKey": "HELICARRIER", "musicKey": "SARPEDON",
        "wave": "Wave 3", "preserveSceneFx": False,
        "atmosphereRu": "Парящий авианосец Щ.И.Т.а в облаках: четыре голубые VTOL-турбины, квинджет на стоянке, вихри пара и высоковольтные разряды.",
        "windAllowed": False, "waterMode": "none",
        "ambienceBeds": ["AMB-DIORAMA-SCIFI"],
        "ambienceSpots": [
            _spot("DIO-TURBINE-WHINE", 40, 95),
            _spot("DIO-STEAM-HISS", 28, 70),
        ],
        "ambientVfx": [
            _fx("amb-heli-turb-nw", "NS_Diorama_SteamVent", [-620, -340, 38], 1.05, [0.7, 1.15, 1.4]),
            _fx("amb-heli-turb-ne", "NS_Diorama_SteamVent", [615, -330, 38], 1.05, [0.7, 1.15, 1.4]),
            _fx("amb-heli-turb-sw", "NS_Diorama_ElectricArc", [-600, 260, 38], 0.95, [0.6, 1.7, 2.0]),
            _fx("amb-heli-turb-se", "NS_Diorama_ElectricArc", [590, 250, 38], 0.95, [0.6, 1.7, 2.0]),
            _fx("amb-heli-deck-steam", "NS_Diorama_SteamVent", [-280, -385, 34], 0.85, [0.85, 0.95, 1.05]),
        ],
        "hotspots": [
            _hs("hs-heli-turb-nw", "Турбина №1 (СЗ)", "NW VTOL Turbine", "Центр ступицы гигантской голубой подъёмной турбины (северо-запад)",
                [-620, -340, 35], 76, "NS_Burst_ElectricZap", [0.6, 2.5, 3.6], "DIO-TURBINE-WHINE",
                "Форсаж ротора поднимает плазменную дугу и столб высокого давления!", "NS_Burst_SmokePuff", "DIO-ELECTRIC-ZAP",
                combat_reactive=True),
            _hs("hs-heli-turb-se", "Турбина №4 (ЮВ)", "SE VTOL Turbine", "Центр ступицы светящейся подъёмной турбины (юго-восток)",
                [590, 250, 35], 76, "NS_Burst_ElectricZap", [0.6, 2.5, 3.6], "DIO-TURBINE-WHINE",
                "Обороты взлетают до максимума с разрядом статики по кожуху", "NS_Burst_SparkFlare", "DIO-ELECTRIC-ZAP",
                combat_reactive=True),
            _hs("hs-heli-quinjet", "Квинджет Щ.И.Т.а", "S.H.I.E.L.D. Quinjet", "Припаркованный реактивный квинджет на северной палубе",
                [-280, -385, 30], 64, "NS_Burst_SmokePuff", [0.9, 0.95, 1.05], "DIO-STEAM-HISS",
                "Квинджет прогревает сопла и синхронно раскручивает турбину №1!", "NS_Burst_SparkFlare", "DIO-TURBINE-WHINE",
                combat_reactive=False, scale=1.25, combo_chain_id="hs-heli-turb-nw"),
            _hs("hs-heli-beacon", "Командный маяк", "Flight Control Beacon", "Золотой сигнальный маяк командной палубы сверху (lantern-2)",
                [-10, -385, 35], 64, "NS_Burst_GoldGlint", [3.2, 2.4, 0.9], "DIO-KLAXON-BEEP",
                "Сигнал палубной готовности — радарный импульс и золотой всполох", "NS_Burst_GoldPulse", "DIO-TURBINE-WHINE",
                combat_reactive=False),
        ],
    },
    # 18. NAVY PIER (frame 470x313, paste)
    {
        "slug": "navy-pier", "layoutKey": "navypier", "mapKey": "NAVYPIER", "musicKey": "SOHO",
        "wave": "Wave 3", "preserveSceneFx": False,
        "atmosphereRu": "Ночной чикагский пирс Нэви-Пир на озере Мичиган: парадный купол павильона, деревянные пристани, огни променада и летний бриз.",
        "windAllowed": False, "waterMode": "ocean",
        "ambienceBeds": ["AMB-DIORAMA-HARBOR"],
        "ambienceSpots": [
            _spot("AMB-SARPEDON-GULLS", 50, 130),
            _spot("AMB-SOHO-FOGHORN", 85, 185),
            _spot("DIO-FAIR-CHIME", 70, 155),
        ],
        "ambientVfx": [
            _fx("amb-np-lake-s", "NS_Diorama_WaterSpray", [0, 390, 10], 0.78, [0.95, 0.95, 0.9]),
            _fx("amb-np-dock-spray", "NS_Diorama_WaterSpray", [-545, 95, 14], 0.85, [0.85, 0.95, 1.05]),
            _fx("amb-np-pavilion-motes", "NS_Diorama_SunDustMotes", [0, -385, 44], 0.9, [1.95, 1.6, 0.75], rate=1.8, radius=38),
            _fx("amb-np-lamp-e", "NS_Diorama_SunDustMotes", [525, 70, 34], 0.85, [1.9, 1.5, 0.75], rate=1.6),
            _fx("amb-np-pavilion-w", "NS_Diorama_SunDustMotes", [-580, -135, 38], 0.85, [1.95, 1.55, 0.75], rate=1.6),
        ],
        "hotspots": [
            _hs("hs-np-pavilion", "Купол павильона", "Grand Pavilion Cupola", "Празднично освещённый купол Нэви-Пир на севере (lantern-1)",
                [0, -385, 40], 64, "NS_Burst_GoldGlint", [3.4, 2.5, 1.0], "DIO-BELL-TOLL",
                "Праздничная иллюминация вспыхивает фейерверком под ярмарочный перезвон!", "NS_Burst_GoldPulse", "DIO-FAIR-CHIME",
                combat_reactive=True, scale=1.25, combo_all_lights=True),
            _hs("hs-np-dock-w", "Западный причал-павильон", "West Pier Pavilion", "Освещённый деревянный павильон и пристань слева сверху",
                [-580, -135, 30], 70, "NS_Burst_SparkFlare", [3.2, 2.2, 0.8], "DIO-LANTERN-CLINK",
                "Огни набережной подмигивают под крик озёрных чаек Мичигана", "NS_Burst_WaterSplash", "AMB-SARPEDON-GULLS",
                combat_reactive=False),
            _hs("hs-np-promenade-e", "Огни восточного променада", "East Boardwalk Lights", "Светящийся ярмарочный павильон и гирлянды на деревянном пирсе справа",
                [525, 70, 25], 46, "NS_Burst_GoldGlint", [3.2, 2.3, 0.85], "DIO-LANTERN-CLINK",
                "Гирлянды восточного променада вспыхивают искрами под звон корабельного колокола", "NS_Burst_SparkFlare", "DIO-SHIP-BELL",
                combat_reactive=True, scale=1.15),
            _hs("hs-np-lake", "Огни озера Мичиган", "Lake Michigan Reflections", "Золотая дорожка света на тёмной воде южнее поля",
                [0, 390, 8], 64, "NS_Burst_WaterSplash", [1.3, 1.15, 0.85], "DIO-WATER-SPLASH",
                "Сверкающий всплеск и отдалённый басовый гудок теплохода", "NS_Burst_GoldGlint", "AMB-SOHO-FOGHORN",
                combat_reactive=False),
        ],
    },
    # 19. SANCTUM SANCTORUM (frame 470x313, paste)
    {
        "slug": "sanctum-sanctorum", "layoutKey": "sanctumsanctorum", "mapKey": "SANCTUMSANCTORUM", "musicKey": "BASKERVILLEMANOR",
        "wave": "Wave 3", "preserveSceneFx": False,
        "atmosphereRu": "Святая Святых Доктора Стрэнджа на Бликкер-стрит: золотая Печать Вишанти, парящие руны, витрина Плаща левитации и книга заклинаний.",
        "windAllowed": False, "waterMode": "none",
        "ambienceBeds": ["AMB-DIORAMA-ARCANE"],
        "ambienceSpots": [
            _spot("DIO-ARCANE-CHIME", 28, 70),
            _spot("DIO-WOOD-CREAK", 48, 110),
            _spot("AMB-MARMOREAL-LANTERN", 35, 80),
        ],
        "ambientVfx": [
            _fx("amb-sanc-seal", "NS_Diorama_ArcaneSparks", [0, -390, 44], 1.18, [2.0, 1.55, 0.55], rate=14.0, radius=72),
            _fx("amb-sanc-reliquary-w", "NS_Diorama_ArcaneSparks", [-535, 75, 38], 1.0, [2.0, 1.15, 0.6], rate=12.0),
            _fx("amb-sanc-pedestal-e", "NS_Diorama_ArcaneSparks", [540, 85, 38], 1.0, [1.75, 0.95, 2.0], rate=12.0),
            _fx("amb-sanc-book-s", "NS_Diorama_SunDustMotes", [15, 385, 24], 0.95, [2.0, 1.5, 0.85], rate=5.0, radius=50),
            _fx("amb-sanc-embers-ne", "NS_Diorama_EmberRise", [502, -14, 42], 0.85, [2.0, 1.3, 0.45]),
        ],
        "hotspots": [
            _hs("hs-sanc-window", "Окно Миров", "Seal of Vishanti", "Знаменитое круглое золотое окно с Печатью Вишанти на севере (lantern-1)",
                [0, -390, 40], 68, "NS_Burst_GoldPulse", [3.4, 2.4, 0.7], "DIO-ARCANE-CHIME",
                "Печать Вишанти раскручивается порталом и пробуждает витрину Плаща!", "NS_Burst_GoldGlint", "DIO-GONG-SOFT",
                combat_reactive=True, combo_chain_id="hs-sanc-cloak", combo_all_lights=True),
            _hs("hs-sanc-cloak", "Витрина Плаща левитации", "Cloak Reliquary", "Светящаяся золотая витрина артефактов у западной стены (lantern-4)",
                [-535, 75, 35], 54, "NS_Burst_GoldGlint", [3.4, 1.7, 0.55], "DIO-ARCANE-CHIME",
                "Плащ левитации отзывается алым всполохом магических искр", "NS_Burst_SparkFlare", "DIO-LEAF-GUST",
                combat_reactive=True),
            _hs("hs-sanc-artifact", "Пьедестал артефакта", "Levitating Relic", "Светящаяся магическая витрина артефакта справа (lantern-5)",
                [540, 85, 35], 54, "NS_Burst_ArcanePulse", [2.6, 1.4, 3.4], "DIO-ARCANE-CHIME",
                "Артефакт испускает фиолетовое кольцо мистической энергии", "NS_Burst_ArcanePulse", "DIO-GONG-SOFT",
                combat_reactive=False),
            _hs("hs-sanc-tome", "Книга Вишанти", "Floating Spellbook", "Антикварный стол с раскрытым гримуаром на юге (lantern-3)",
                [15, 385, 25], 62, "NS_Burst_GoldPulse", [3.0, 2.4, 1.3], "DIO-ARCANE-CHIME",
                "Страницы перелистываются сами собой в вихре золотых рун", "NS_Burst_GoldGlint", "DIO-LEAF-GUST",
                combat_reactive=False),
        ],
    },
    # 20. THE RAFT (frame 470x313, paste)
    {
        "slug": "the-raft", "layoutKey": "theraft", "mapKey": "THERAFT", "musicKey": "BASKERVILLEMANOR",
        "wave": "Wave 3", "preserveSceneFx": False,
        "atmosphereRu": "Подводная супертюрьма «Рафт»: бронированные переборки, стальные мостики, выбросы гидравлического пара и глухой пинг сонара.",
        "windAllowed": False, "waterMode": "none",
        "ambienceBeds": ["AMB-DIORAMA-SCIFI"],
        "ambienceSpots": [
            _spot("DIO-STEAM-HISS", 28, 70),
            _spot("AMB-SARPEDON-CHAIN", 75, 165),
        ],
        "ambientVfx": [
            _fx("amb-raft-steam-w", "NS_Diorama_SteamVent", [-590, 50, 38], 0.95, [0.75, 0.95, 1.15]),
            _fx("amb-raft-steam-s", "NS_Diorama_SteamVent", [-160, 418, 20], 0.72, [0.75, 0.95, 1.15]),
            _fx("amb-raft-arc-e", "NS_Diorama_ElectricArc", [590, -40, 38], 0.9, [0.6, 1.65, 2.0]),
            _fx("amb-raft-vent-n", "NS_Diorama_SteamVent", [10, -390, 40], 0.85, [0.8, 0.95, 1.1]),
            _fx("amb-raft-sparks-nw", "NS_Diorama_ElectricArc", [-585, -180, 36], 0.85, [0.7, 1.55, 2.0]),
        ],
        "hotspots": [
            _hs("hs-raft-gantry", "Шлюз управления", "Control Gantry Duct", "Бронированный вентиляционный коллектор сверху по центру (lantern-3)",
                [10, -390, 35], 64, "NS_Burst_SmokePuff", [0.8, 0.95, 1.1], "DIO-STEAM-HISS",
                "Сброс давления подводного шлюза под двойной пинг сонара!", "NS_Burst_ElectricZap", "DIO-KLAXON-BEEP",
                combat_reactive=False, scale=1.3),
            _hs("hs-raft-bulkhead-w", "Западная переборка", "West Armored Conduit", "Тяжёлый силовой кабель-канал у западной камеры",
                [-590, 50, 35], 68, "NS_Burst_ElectricZap", [0.6, 2.2, 3.6], "DIO-ELECTRIC-ZAP",
                "Сбой силового поля камеры — яркая дуга и сирена изоляции!", "NS_Burst_SmokePuff", "DIO-KLAXON-BEEP",
                combat_reactive=True, combo_chain_id="hs-raft-sector-e"),
            _hs("hs-raft-sector-e", "Восточный мостик и шлюз", "East Steel Catwalk", "Стальная решётка восточного мостика и цепной шлюз",
                [590, -40, 35], 68, "NS_Burst_ElectricZap", [0.6, 2.4, 3.6], "DIO-KLAXON-BEEP",
                "Запирание магнитных задвижек с грохотом стали и искрой", "NS_Burst_SparkFlare", "AMB-SARPEDON-CHAIN",
                combat_reactive=True),
            _hs("hs-raft-vent-s", "Гидравлический клапан", "Pressure Bulkhead Vent", "Подводный клапан сброса пара на южном борту (lantern-1)",
                [-160, 412, 15], 64, "NS_Burst_SmokePuff", [0.82, 0.95, 1.12], "DIO-STEAM-HISS",
                "Облако конденсата и тяжёлый металлический стук затвора", "NS_Burst_WaterSplash", "AMB-SARPEDON-CHAIN",
                combat_reactive=False, scale=1.3),
        ],
    },
    # 21. KAER MORHEN (frame 470x313, paste)
    {
        "slug": "kaer-morhen", "layoutKey": "kaermorhen", "mapKey": "KAERMORHEN", "musicKey": "BASKERVILLEMANOR",
        "wave": "Wave 3", "preserveSceneFx": False,
        "atmosphereRu": "Заснеженная ведьмачья крепость Каэр Морхен: горная метель, костёр во дворе, тренировочный маятник, угловая жаровня и знак Аард.",
        "windAllowed": False, "waterMode": "none",
        "ambienceBeds": ["AMB-DIORAMA-WINTER", "AMB-SARPEDON-FIRE-BRAZIER"],
        "ambienceSpots": [
            _spot("DIO-SNOW-CRUNCH", 35, 85),
            _spot("DIO-WOLF-HOWL", 105, 205),
            _spot("DIO-ARCANE-CHIME", 70, 155),
        ],
        "ambientVfx": [
            _fx("amb-km-snow-nw", "NS_Diorama_SnowFlurries", [-575, -170, 62], 1.25, [0.92, 0.98, 1.15], rate=18.0, extra_user={"Sprite Size Max": [15.5, 15.5]}),
            _fx("amb-km-snow-se", "NS_Diorama_SnowFlurries", [580, 120, 62], 1.25, [0.92, 0.98, 1.15], rate=18.0, extra_user={"Sprite Size Max": [15.5, 15.5]}),
            _fx("amb-km-hearth-n", "NS_Diorama_EmberRise", [185, -375, 36], 1.0, [2.0, 1.1, 0.35]),
            _fx("amb-km-brazier-se", "NS_Diorama_EmberRise", [615, 300, 34], 0.95, [2.0, 1.2, 0.38]),
            _fx("amb-km-sign-w", "NS_Diorama_ArcaneSparks", [-580, 90, 36], 0.95, [0.95, 1.55, 2.0], rate=11.0),
        ],
        "hotspots": [
            _hs("hs-km-hearth", "Костёр цитадели", "Courtyard Hearth", "Пылающий каменный очаг под заснеженными зубцами на севере (lantern-1)",
                [185, -375, 30], 54, "NS_Burst_SparkFlare", [3.4, 1.5, 0.35], "DIO-TORCH-FLARE",
                "Знак Игни раздувает очаг и озаряет медальон Волка золотым столбом!", "NS_Burst_GoldGlint", "DIO-ARCANE-CHIME",
                combat_reactive=True),
            _hs("hs-km-pendulum", "Ведьмачий маятник", "Witcher Training Pendulum", "Культовый деревянный тренировочный маятник и чучела слева",
                [-580, 90, 35], 68, "NS_Burst_FrostMist", [0.75, 2.05, 3.55], "DIO-WOOD-CREAK",
                "Удар Знака Аард раскачивает маятник, осыпая снег и синие искры!", "NS_Burst_ElectricZap", "DIO-ARCANE-CHIME",
                combat_reactive=True),
            _hs("hs-km-brazier-se", "Угловая жаровня", "SE Courtyard Brazier", "Горящая угловая жаровня на юго-востоке двора (lantern-2)",
                [615, 300, 30], 70, "NS_Burst_SparkFlare", [3.3, 1.65, 0.45], "DIO-TORCH-FLARE",
                "Пламя жаровни вспыхивает в снежной буре под звон ведьмачьей стали", "NS_Burst_SmokePuff", "DIO-LANTERN-CLINK",
                combat_reactive=False),
            _hs("hs-km-snow-s", "Снежный двор", "Courtyard Snowdrift", "Заснеженные плиты южного двора крепости",
                [-220, 390, 12], 64, "NS_Burst_SmokePuff", [0.92, 0.98, 1.15], "DIO-SNOW-CRUNCH",
                "Морозная позёмка с отдалённым воем горных волков Каэр Морхена", "NS_Burst_FrostMist", "DIO-WOLF-HOWL",
                combat_reactive=False),
        ],
    },
    # 22. FAYRLUND FOREST (frame 470x313, paste)
    {
        "slug": "fayrlund-forest", "layoutKey": "fayrlundforest", "mapKey": "FAYRLUNDFOREST", "musicKey": "SHERWOODFOREST",
        "wave": "Wave 3", "preserveSceneFx": False,
        "atmosphereRu": "Зачарованный лес Фейрлунд: древняя эльфийская арка, огромный медный фонарь фей в корнях, лесной костёр и изумрудные споры магии.",
        "windAllowed": True, "waterMode": "none",
        "ambienceBeds": ["AMB-SHERWOODFOREST-BED", "AMB-DIORAMA-ARCANE"],
        "ambienceSpots": [
            _spot("AMB-SHERWOODFOREST-BIRDS", 22, 55),
            _spot("DIO-ARCANE-CHIME", 38, 88),
            _spot("AMB-SHERWOODFOREST-RUSTLE", 25, 65),
        ],
        "ambientVfx": [
            _fx("amb-fay-camp-n", "NS_Diorama_EmberRise", [220, -385, 32], 0.95, [2.0, 1.15, 0.4]),
            _fx("amb-fay-lantern-nw", "NS_Diorama_ArcaneSparks", [-565, -185, 42], 0.95, [2.0, 1.7, 0.65]),
            _fx("amb-fay-arch-ne", "NS_Diorama_ArcaneSparks", [625, -150, 42], 0.95, [0.8, 2.0, 1.25]),
            _fx("amb-fay-leaves-w", "NS_Diorama_FallingLeaves", [-580, 120, 50], 0.9, [1.2, 1.1, 0.55]),
            _fx("amb-fay-spores-s", "NS_Diorama_SunDustMotes", [-100, 390, 20], 0.72, [1.45, 2.0, 0.9], rate=1.7),
        ],
        "hotspots": [
            _hs("hs-fay-campfire", "Каменный костёр", "Woodland Campfire", "Круглый каменный костёр путников на северной опушке (lantern-2)",
                [220, -385, 25], 64, "NS_Burst_SparkFlare", [3.3, 1.7, 0.45], "DIO-TORCH-FLARE",
                "Огонь вспыхивает изумрудно-золотыми искрами лесной магии", "NS_Burst_EmeraldRune", "DIO-ARCANE-CHIME",
                combat_reactive=True),
            _hs("hs-fay-lantern", "Фонарь фей", "Giant Brass Faerie Lantern", "Большой подвесной латунный фонарь в древних корнях слева (lantern-1)",
                [-565, -185, 35], 68, "NS_Burst_GoldGlint", [3.3, 2.5, 0.9], "DIO-LANTERN-CLINK",
                "Из фонаря вылетает рой золотых фей и пробуждает эльфийскую арку!", "NS_Burst_GoldPulse", "DIO-ARCANE-CHIME",
                combat_reactive=True, combo_chain_id="hs-fay-arch"),
            _hs("hs-fay-arch", "Эльфийские руины", "Mossy Elven Archway", "Проём поросшей мхом древней каменной арки справа вверху",
                [625, -150, 35], 68, "NS_Burst_EmeraldRune", [0.85, 3.15, 1.65], "DIO-ARCANE-CHIME",
                "На древнем камне на миг вспыхивают изумрудные руны под храмовый звон", "NS_Burst_GoldGlint", "DIO-GONG-SOFT",
                combat_reactive=False),
            _hs("hs-fay-roots", "Корни и грибы", "Glowing Forest Floor", "Заросший мхом и грибами южный край чащи",
                [-100, 390, 15], 64, "NS_Burst_LeafFlurry", [1.0, 1.4, 0.65], "DIO-LEAF-GUST",
                "Лесная чаща отзывается шорохом листвы и голосом ночной совы", "NS_Burst_EmeraldRune", "AMB-MARMOREAL-BIRD",
                combat_reactive=False),
        ],
    },
    # 23. STREETS OF NOVIGRAD (frame 470x313, paste)
    {
        "slug": "streets-of-novigrad", "layoutKey": "streetsofnovigrad", "mapKey": "STREETSOFNOVIGRAD", "musicKey": "SOHO",
        "wave": "Wave 3", "preserveSceneFx": False,
        "atmosphereRu": "Вольный город Новиград в сумерках: фахверковые таверны, дым очагов, пылающие жаровни площади, торговые лавки и лодка в гавани.",
        "windAllowed": False, "waterMode": "canal",
        "ambienceBeds": ["AMB-DIORAMA-TAVERN", "AMB-DIORAMA-HARBOR"],
        "ambienceSpots": [
            _spot("DIO-BELL-TOLL", 65, 145),
            _spot("DIO-LUTE-CHORD", 60, 140),
            _spot("AMB-SARPEDON-GULLS", 70, 160),
        ],
        "ambientVfx": [
            _fx("amb-nov-brazier-nw", "NS_Diorama_EmberRise", [-170, -385, 36], 0.95, [2.0, 1.1, 0.35]),
            _fx("amb-nov-brazier-ne", "NS_Diorama_EmberRise", [145, -385, 36], 0.95, [2.0, 1.1, 0.35]),
            _fx("amb-nov-chimney-n", "NS_Diorama_ChimneySmoke", [-20, -400, 56], 0.9, [0.68, 0.66, 0.7]),
            _fx("amb-nov-torch-w", "NS_Diorama_EmberRise", [-518, 50, 36], 0.85, [2.0, 1.15, 0.38]),
            _fx("amb-nov-harbor-s", "NS_Diorama_WaterSpray", [280, 405, 10], 0.75, [0.85, 0.92, 1.0]),
        ],
        "hotspots": [
            _hs("hs-nov-inn", "Таверна площади", "Market Inn Brazier", "Пылающие жаровни у входа в фахверковую таверну на севере (lantern-3)",
                [-170, -385, 30], 64, "NS_Burst_SparkFlare", [3.3, 1.7, 0.4], "DIO-TORCH-FLARE",
                "Из таверны доносится задорный аккорд барда и звон новиградских крон!", "NS_Burst_GoldGlint", "DIO-LUTE-CHORD",
                combat_reactive=True, combo_sec_sfx="DIO-GOLD-CLINK", combo_sec_delay_ms=280),
            _hs("hs-nov-torch-w", "Жаровня переулка", "West Alley Brazier", "Пылающая уличная жаровня на мостовой слева (lantern-1)",
                [-518, 50, 35], 40, "NS_Burst_SparkFlare", [3.2, 1.7, 0.45], "DIO-TORCH-FLARE",
                "Искра жаровни озаряет улочку под бой ратушных часов Новиграда", "NS_Burst_SmokePuff", "DIO-BELL-TOLL",
                combat_reactive=False),
            _hs("hs-nov-stall-e", "Лавка купца", "East Merchant Awning", "Торговый навес и прилавок купца справа (lantern-2)",
                [590, -75, 35], 65, "NS_Burst_GoldGlint", [3.1, 2.3, 0.75], "DIO-GOLD-CLINK",
                "Купец ссыпает пригоршню крон в сундук под звонкий перебор лютни", "NS_Burst_SparkFlare", "DIO-LUTE-CHORD",
                combat_reactive=True),
            _hs("hs-nov-boat", "Лодка гавани", "Harbor Quay Boat", "Деревянная лодка у каменной набережной гавани внизу справа",
                [280, 405, 8], 60, "NS_Burst_WaterSplash", [0.85, 0.95, 1.05], "DIO-WATER-SPLASH",
                "Всплеск весла и звон портового корабельного колокола", "NS_Burst_GoldGlint", "DIO-SHIP-BELL",
                combat_reactive=False),
        ],
    },
    # 24. NAGLFAR (frame 470x313, paste)
    {
        "slug": "naglfar", "layoutKey": "naglfar", "mapKey": "NAGLFAR", "musicKey": "SARPEDON",
        "wave": "Wave 3", "preserveSceneFx": False,
        "atmosphereRu": "Корабль Дикой Охоты «Нагльфар» во льдах: резная голова ледяного дракона на носу, полярная вьюга, айсберги и синий иней.",
        "windAllowed": False, "waterMode": "ocean",
        "ambienceBeds": ["AMB-DIORAMA-WINTER", "AMB-SARPEDON-BED"],
        "ambienceSpots": [
            _spot("DIO-ICE-CRACK", 28, 68),
            _spot("AMB-SARPEDON-RIGGING", 35, 85),
            _spot("AMB-SARPEDON-CHAIN", 75, 165),
        ],
        "ambientVfx": [
            _fx("amb-nag-snow-nw", "NS_Diorama_SnowFlurries", [-570, -160, 62], 1.2, [0.78, 0.95, 1.25], rate=15.0),
            _fx("amb-nag-snow-ne", "NS_Diorama_SnowFlurries", [575, -150, 62], 1.2, [0.78, 0.95, 1.25], rate=15.0),
            _fx("amb-nag-prow-wisp", "NS_Diorama_AlienSpores", [-655, -75, 48], 0.95, [0.65, 1.5, 2.0]),
            _fx("amb-nag-spray-se", "NS_Diorama_WaterSpray", [595, 160, 14], 0.95, [0.7, 0.98, 1.2]),
            _fx("amb-nag-brazier-nw", "NS_Diorama_EmberRise", [-320, -430, 38], 0.9, [2.0, 1.15, 0.35]),
        ],
        "hotspots": [
            _hs("hs-nag-prow", "Пасть ледяного дракона", "Ice Dragon Prow", "Резная пасть ледяного дракона на носу Нагльфара слева вверху",
                [-655, -75, 45], 72, "NS_Burst_FrostMist", [0.65, 1.95, 3.4], "DIO-ICE-CRACK",
                "Ледяная пасть выдыхает морозную бурю Дикой Охоты!", "NS_Burst_FrostMist", "DIO-SNOW-CRUNCH",
                combat_reactive=True, combo_sec_sfx="DIO-WAR-HORN", combo_sec_delay_ms=260),
            _hs("hs-nag-brazier-nw", "Призрачная жаровня", "Spectral Deck Brazier", "Северная надстройка палубы с полярным огнём (lantern-1)",
                [-315, -420, 35], 64, "NS_Burst_FrostMist", [0.75, 2.05, 3.55], "DIO-ARCANE-CHIME",
                "Холодный полярный вихрь вспыхивает над жаровней под грохот якорных цепей", "NS_Burst_FrostMist", "AMB-SARPEDON-CHAIN",
                combat_reactive=True),
            _hs("hs-nag-floes-e", "Ледяные торосы", "Polar Ice Floes", "Острые дрейфующие льдины у правого борта",
                [595, 160, 12], 68, "NS_Burst_WaterSplash", [0.75, 1.05, 1.3], "DIO-ICE-CRACK",
                "Айсберг раскалывается с треском и брызгами ледяной воды", "NS_Burst_SmokePuff", "DIO-WATER-SPLASH",
                combat_reactive=False),
            _hs("hs-nag-waves-s", "Чёрное полярное море", "Arctic Sea Swell", "Ледяные волны и плавучие глыбы у южного борта",
                [-80, 390, 8], 64, "NS_Burst_WaterSplash", [0.7, 0.98, 1.25], "DIO-WATER-SPLASH",
                "Морская волна бьётся о борт под скрип обледеневших снастей", "NS_Burst_FrostMist", "AMB-SARPEDON-RIGGING",
                combat_reactive=False),
        ],
    },
    # 25. SUNNYDALE HIGH (frame 470x313, paste)
    {
        "slug": "sunnydale-high", "layoutKey": "sunnydalehigh", "mapKey": "SUNNYDALEHIGH", "musicKey": "BASKERVILLEMANOR",
        "wave": "Wave 3", "preserveSceneFx": False,
        "atmosphereRu": "Школа Саннидейл в сумерках над Пастью Ада: два журчащих фонтана во дворе, золотые испанские арки, опадающие листья и гул бездны.",
        "windAllowed": True, "waterMode": "none",
        "ambienceBeds": ["AMB-MARMOREAL-BED", "AMB-SHERWOODFOREST-BROOK"],
        "ambienceSpots": [
            _spot("AMB-MARMOREAL-BIRD", 65, 150),
            _spot("DIO-LEAF-GUST", 30, 75),
        ],
        "ambientVfx": [
            _fx("amb-sun-fountain-w", "NS_Diorama_WaterSpray", [-585, 85, 26], 0.9, [0.8, 1.05, 1.2]),
            _fx("amb-sun-fountain-e", "NS_Diorama_WaterSpray", [585, 85, 26], 0.9, [0.8, 1.05, 1.2]),
            _fx("amb-sun-dust-n", "NS_Diorama_SunDustMotes", [20, -390, 42], 0.9, [1.95, 1.55, 0.75], rate=1.7),
            _fx("amb-sun-leaves-nw", "NS_Diorama_FallingLeaves", [-580, -180, 48], 0.85, [1.25, 0.95, 0.55]),
            _fx("amb-sun-hellmouth-s", "NS_Diorama_AlienSpores", [15, 408, 20], 0.72, [2.0, 0.7, 1.15]),
        ],
        "hotspots": [
            _hs("hs-sun-arch", "Главный вход школы", "Spanish Mission Arch", "Золотая освещённая арка главного входа школы сверху (lantern-1)",
                [20, -390, 35], 68, "NS_Burst_GoldGlint", [3.3, 2.4, 0.9], "DIO-SCHOOL-BELL",
                "Звенит школьный звонок Саннидейла и вспыхивают вечерние фонари!", "NS_Burst_SparkFlare", "DIO-BELL-TOLL",
                combat_reactive=True, combo_all_lights=True),
            _hs("hs-sun-fountain-w", "Западный фонтан", "West Courtyard Fountain", "Центр водной чаши мраморного фонтана в левом дворике",
                [-585, 85, 25], 68, "NS_Burst_WaterSplash", [0.8, 1.1, 1.3], "DIO-WATER-SPLASH",
                "Струя фонтана взлетает выше и будит парный восточный фонтан!", "NS_Burst_GoldGlint", "DIO-ARCANE-CHIME",
                combat_reactive=False, combo_chain_id="hs-sun-fountain-e"),
            _hs("hs-sun-fountain-e", "Восточный фонтан", "East Courtyard Fountain", "Центр водной чаши мраморного фонтана в правом дворике",
                [585, 85, 25], 68, "NS_Burst_WaterSplash", [0.8, 1.1, 1.3], "DIO-WATER-SPLASH",
                "Брызги фонтана спугивают ночную птицу с пальм школьного двора", "NS_Burst_LeafFlurry", "DIO-BIRD-FLUTTER",
                combat_reactive=False),
            _hs("hs-sun-hellmouth", "Тень Пасти Ада", "Hellmouth Steps", "Сумеречные ступени над Пастью Ада у южного входа",
                [15, 408, 20], 64, "NS_Burst_CrimsonOmen", [3.6, 0.42, 0.45], "DIO-ARCANE-CHIME",
                "Из-под фундамента школы пробивается багровый всполох и подземный гул!", "NS_Burst_CrimsonOmen", "DIO-DINO-RUMBLE",
                combat_reactive=True),
        ],
    },
    # 26. THE BRONZE (frame 470x313, paste — P2-02: NO 5-point stars, smooth club glow & haze!)
    {
        "slug": "the-bronze", "layoutKey": "thebronze", "mapKey": "THEBRONZE", "musicKey": "SOHO",
        "wave": "Wave 3", "preserveSceneFx": False,
        "atmosphereRu": "Культовый ночной клуб 90-х «Бронза»: малиновые и бирюзовые софиты сцены, дым-машина, неоновые вспышки и риффы инди-рока.",
        "windAllowed": False, "waterMode": "none",
        "ambienceBeds": ["AMB-DIORAMA-CLUB"],
        "ambienceSpots": [
            _spot("DIO-CLUB-SYNTH", 38, 88),
            _spot("DIO-NEON-BUZZ", 28, 70),
            _spot("DIO-STEAM-HISS", 45, 100),
        ],
        "ambientVfx": [
            _fx("amb-brz-stage-m", "NS_Diorama_SunDustMotes", [15, -385, 42], 1.0, [2.0, 0.55, 1.65], rate=2.2),
            _fx("amb-brz-haze-nw", "NS_Diorama_SteamVent", [-280, -385, 38], 0.95, [1.4, 0.95, 0.65]),
            _fx("amb-brz-haze-ne", "NS_Diorama_SteamVent", [300, -385, 38], 0.95, [0.6, 1.35, 1.6]),
            _fx("amb-brz-spark-w", "NS_Diorama_ElectricArc", [-585, 40, 38], 0.85, [2.0, 0.6, 1.6]),
            _fx("amb-brz-spark-e", "NS_Diorama_ElectricArc", [585, 40, 38], 0.85, [0.6, 1.6, 2.0]),
        ],
        "hotspots": [
            _hs("hs-brz-stage", "Главная сцена", "Live Club Stage", "Малиновый софит и живая сцена клуба на севере по центру",
                [15, -385, 40], 64, "NS_Burst_MagentaGlint", [3.6, 0.55, 2.75], "DIO-CLUB-SYNTH",
                "Энкор! Вспыхивают все софиты клуба «Бронза» в залпе сценического дыма!", "NS_Burst_SmokePuff", "DIO-STEAM-HISS",
                combat_reactive=True, scale=1.2, combo_all_lights=True, combo_sec_sfx="DIO-CLUB-SYNTH", combo_sec_delay_ms=260),
            _hs("hs-brz-spot-nw", "Янтарный софит", "Amber Stage Rig", "Тёплый золотой прожектор и балки слева сверху (lantern-1)",
                [-280, -385, 35], 64, "NS_Burst_SparkFlare", [3.4, 1.9, 0.5], "DIO-NEON-BUZZ",
                "Дым-машина выпускает подсвеченное янтарное облако над танцполом", "NS_Burst_SmokePuff", "DIO-STEAM-HISS",
                combat_reactive=False),
            _hs("hs-brz-spot-ne", "Бирюзовый софит", "Cyan Stage Rig", "Неоновый голубой прожектор и мостики справа сверху",
                [300, -385, 35], 64, "NS_Burst_ElectricZap", [0.5, 2.6, 3.6], "DIO-ELECTRIC-ZAP",
                "Электрический стробоскоп вспыхивает неоновой дугой под гитарный рифф", "NS_Burst_MagentaGlint", "DIO-CLUB-SYNTH",
                combat_reactive=True),
            _hs("hs-brz-bar-w", "Неоновая барная стойка", "West Club Bar", "Светящаяся барная стойка и усилитель у западной стены (lantern-2)",
                [-585, 40, 35], 68, "NS_Burst_MagentaGlint", [3.5, 0.6, 2.55], "DIO-CLUB-SYNTH",
                "Басовый удар встряхивает неоновый бар и выпускает облако дыма", "NS_Burst_SmokePuff", "DIO-NEON-BUZZ",
                combat_reactive=False),
        ],
    },
    # 27. SANTA'S WORKSHOP (frame 470x313, paste — P0-01 fixed: hearth NW, gifts W upper!)
    {
        "slug": "santas-workshop", "layoutKey": "santasworkshop", "mapKey": "SANTASWORKSHOP", "musicKey": "SHERWOODFOREST",
        "wave": "Wave 3", "preserveSceneFx": False,
        "atmosphereRu": "Волшебная мастерская Санты на Северном полюсе: сани с подарками, горящий северо-западный камин, стол подарков, верстак эльфов и снег за окнами.",
        "windAllowed": False, "waterMode": "none",
        "ambienceBeds": ["AMB-DIORAMA-TAVERN", "AMB-DIORAMA-WINTER"],
        "ambienceSpots": [
            _spot("DIO-SLEIGH-BELLS", 40, 95),
            _spot("DIO-WOOD-CREAK", 42, 98),
            _spot("DIO-GOLD-CLINK", 52, 120),
        ],
        "ambientVfx": [
            _fx("amb-san-snow-nw", "NS_Diorama_SnowFlurries", [-645, -190, 56], 0.9, [0.95, 1.0, 1.15]),
            _fx("amb-san-snow-ne", "NS_Diorama_SnowFlurries", [645, -190, 56], 0.9, [0.95, 1.0, 1.15]),
            _fx("amb-san-sleigh-glint", "NS_Diorama_ArcaneSparks", [20, -385, 42], 0.85, [1.95, 1.65, 0.65]),
            _fx("amb-san-hearth-nw", "NS_Diorama_EmberRise", [-285, -460, 36], 0.95, [2.0, 1.2, 0.4]),
            _fx("amb-san-motes-e", "NS_Diorama_SunDustMotes", [590, 110, 35], 0.85, [1.9, 1.6, 0.75], rate=1.7),
        ],
        "hotspots": [
            _hs("hs-san-sleigh", "Сани Санты", "Santa's Sleigh", "Нарядные красно-золотые сани у ёлки на севере по центру (lantern-4)",
                [20, -385, 35], 64, "NS_Burst_GoldGlint", [3.4, 2.5, 0.9], "DIO-SLEIGH-BELLS",
                "Волшебные бубенцы заливаются звоном и зажигают все гирлянды мастерской!", "NS_Burst_GoldPulse", "DIO-ARCANE-CHIME",
                combat_reactive=True, combo_all_lights=True, combo_sec_sfx="DIO-SLEIGH-BELLS", combo_sec_delay_ms=260),
            _hs("hs-san-gifts-w", "Стол подарков", "Gift Wrapping Table", "Заваленный подарками и лентами верстак у западного окна сверху",
                [-585, -135, 30], 68, "NS_Burst_GoldGlint", [3.3, 1.4, 1.2], "DIO-ARCANE-CHIME",
                "Из подарочной коробки вылетает рождественский сноп золотых звёздочек!", "NS_Burst_SparkFlare", "DIO-SLEIGH-BELLS",
                combat_reactive=False),
            _hs("hs-san-bench-e", "Верстак игрушек", "Toymaker Workbench", "Алый столярный верстак эльфов и санки справа (lantern-5)",
                [590, 110, 30], 68, "NS_Burst_SparkFlare", [3.2, 2.2, 0.7], "DIO-GOLD-CLINK",
                "Механическая игрушка заводится с весёлым перезвоном и клубом пара", "NS_Burst_SmokePuff", "DIO-SLEIGH-BELLS",
                combat_reactive=True),
            _hs("hs-san-hearth-nw", "Камин мастерской", "Workshop Fireplace", "Пылающий каменный очаг камина на северо-западной стене мастерской (lantern-3)",
                [-285, -460, 32], 68, "NS_Burst_SparkFlare", [3.3, 1.75, 0.45], "DIO-TORCH-FLARE",
                "Угли вспыхивают рождественским теплом с весёлым дымком из трубы", "NS_Burst_SmokePuff", "DIO-CHIMNEY-PUFF",
                combat_reactive=False),
        ],
    },
    # 28. MCMINNVILLE, OR (LARGE CO-OP frame 570x401, paste)
    {
        "slug": "mcminnville-or", "layoutKey": "mcminnvilleor", "mapKey": "MCMINNVILLEOR", "musicKey": "BASKERVILLEMANOR",
        "wave": "Wave 4 Co-Op", "preserveSceneFx": False,
        "atmosphereRu": "Ночная ферма Макминнвилла 1950 года: парящая над полями изумрудная летающая тарелка НЛО, красный амбар, дом фермера и сверчки Орегона.",
        "windAllowed": True, "waterMode": "none",
        "ambienceBeds": ["AMB-DIORAMA-RURAL"],
        "ambienceSpots": [
            _spot("DIO-UFO-HUM", 50, 115),
            _spot("AMB-MARMOREAL-BIRD", 75, 165),
            _spot("DIO-WOOD-CREAK", 42, 98),
        ],
        "ambientVfx": [
            _fx("amb-mcm-ufo-spores", "NS_Diorama_AlienSpores", [5, -490, 55], 1.25, [0.55, 2.0, 1.2], rate=14.0),
            _fx("amb-mcm-ufo-arc", "NS_Diorama_ElectricArc", [5, -470, 42], 1.1, [0.6, 2.0, 1.45], rate=42.0),
            _fx("amb-mcm-farm-smoke", "NS_Diorama_ChimneySmoke", [405, -475, 50], 0.9, [0.78, 0.78, 0.85]),
            _fx("amb-mcm-motes-w", "NS_Diorama_SunDustMotes", [-695, -160, 42], 1.05, [1.5, 1.95, 0.85], rate=4.8, radius=52),
            _fx("amb-mcm-motes-e", "NS_Diorama_SunDustMotes", [705, 80, 42], 1.05, [1.85, 1.6, 0.75], rate=4.5, radius=52),
        ],
        "hotspots": [
            _hs("hs-mcm-ufo", "Летающая тарелка НЛО", "Hovering UFO Saucer", "Светящийся изумрудно-белый диск и луч НЛО строго по центру над северным полем",
                [5, -468, 50], 58, "NS_Burst_UfoBeam", [0.55, 3.4, 2.0], "DIO-UFO-HUM",
                "Включается притягивающий луч НЛО — электромагнитный импульс бьёт в силосную башню!", "NS_Burst_ElectricZap", "DIO-ELECTRIC-ZAP",
                combat_reactive=True, scale=1.35, combo_chain_id="hs-mcm-silo-e", combo_sec_sfx="DIO-UFO-HUM", combo_sec_delay_ms=260),
            _hs("hs-mcm-barn", "Красный амбар", "Oregon Red Barn", "Классический красный деревянный амбар на северо-западе",
                [-430, -475, 40], 64, "NS_Burst_LeafFlurry", [1.3, 1.0, 0.65], "DIO-BIRD-FLUTTER",
                "Напуганные совы взлетают с крыши амбара под протяжный скрип ворот", "NS_Burst_SmokePuff", "DIO-WOOD-CREAK",
                combat_reactive=False),
            _hs("hs-mcm-farmhouse", "Фермерский дом", "Glowing Farmhouse", "Светящийся дом фермера и пикап на северо-востоке (lantern-1)",
                [405, -475, 35], 64, "NS_Burst_SparkFlare", [3.2, 2.3, 0.8], "DIO-CAR-HORN-SHORT",
                "Пикап мигает фарами и сигналит в сторону зависшего НЛО!", "NS_Burst_ElectricZap", "DIO-UFO-HUM",
                combat_reactive=True, combo_sec_sfx="DIO-CAR-HORN-SHORT", combo_sec_delay_ms=220),
            _hs("hs-mcm-silo-e", "Восточная силосная башня", "East Grain Silo", "Металлическая силосная башня на краю тёмного леса справа",
                [705, -175, 38], 75, "NS_Burst_ElectricZap", [0.8, 3.3, 2.0], "DIO-NEON-BUZZ",
                "Башня резонирует электромагнитной наводкой от притягивающего луча НЛО", "NS_Burst_UfoBeam", "DIO-UFO-HUM",
                combat_reactive=False),
        ],
    },
    # 29. POINT PLEASANT (LARGE CO-OP frame 570x401, paste)
    {
        "slug": "point-pleasant", "layoutKey": "pointpleasant", "mapKey": "POINTPLEASANT", "musicKey": "BASKERVILLEMANOR",
        "wave": "Wave 4 Co-Op", "preserveSceneFx": False,
        "atmosphereRu": "Загадочный Пойнт-Плезант 1966 года: багровые крылья Мотылька, ретро-вывеска DINER, купол TNT-бункера и туман над рекой Огайо.",
        "windAllowed": True, "waterMode": "river",
        "ambienceBeds": ["AMB-DIORAMA-RURAL", "AMB-DIORAMA-URBAN"],
        "ambienceSpots": [
            _spot("DIO-MOTH-FLUTTER", 48, 115),
            _spot("DIO-NEON-BUZZ", 32, 78),
            _spot("AMB-SOHO-FOGHORN", 95, 195),
        ],
        "ambientVfx": [
            _fx("amb-pp-moth-nw", "NS_Diorama_AlienSpores", [-375, -475, 45], 1.05, [2.0, 0.4, 0.35]),
            _fx("amb-pp-diner-ne", "NS_Diorama_ElectricArc", [505, -475, 45], 0.95, [2.0, 0.55, 0.45]),
            _fx("amb-pp-rain-w", "NS_Diorama_RainStreaks", [-700, 40, 72], 1.05, [0.75, 0.8, 0.95]),
            _fx("amb-pp-river-sw", "NS_Diorama_WaterSpray", [-380, 485, 12], 0.82, [0.78, 0.88, 1.0]),
            _fx("amb-pp-river-se", "NS_Diorama_WaterSpray", [250, 485, 12], 0.82, [0.78, 0.88, 1.0]),
        ],
        "hotspots": [
            _hs("hs-pp-moth-w", "Знак Мотылька", "Crimson Mothman Wings", "Светящийся багровый знак с крыльями Мотылька слева на Мейн-стрит (lantern-2)",
                [-375, -475, 40], 64, "NS_Burst_CrimsonOmen", [3.6, 0.42, 0.45], "DIO-MOTH-FLUTTER",
                "Два рубиновых глаза вспыхивают над улицей, гася неон дайнера помехами!", "NS_Burst_CrimsonZap", "DIO-NEON-BUZZ",
                combat_reactive=True, scale=1.15, combo_chain_id="hs-pp-diner", combo_sec_sfx="DIO-MOTH-FLUTTER", combo_sec_delay_ms=280),
            _hs("hs-pp-diner", "Ретро-дайнер DINER", "Main Street Diner Neon", "Светящаяся ретро-вывеска «DINER» на северо-востоке улицы (lantern-1)",
                [505, -475, 40], 64, "NS_Burst_CrimsonZap", [3.8, 0.55, 0.45], "DIO-NEON-BUZZ",
                "Вывеска дайнера искрит, а радио на секунду ловит таинственный багровый сигнал", "NS_Burst_CrimsonOmen", "DIO-UFO-HUM",
                combat_reactive=True),
            _hs("hs-pp-bunker-w", "Купол зоны TNT", "TNT Area Igloo Bunker", "Заброшенный бетонный бункер и сосновый склон на западной окраине",
                [-635, 95, 35], 56, "NS_Burst_LeafFlurry", [0.85, 1.0, 0.8], "DIO-MOTH-FLUTTER",
                "Ветви сосен тревожно вздрагивают — крылатая тень проносится над бункером!", "NS_Burst_CrimsonOmen", "DIO-BIRD-FLUTTER",
                combat_reactive=False),
            _hs("hs-pp-ohio", "Река Огайо", "Ohio River Mist", "Сумеречные воды реки Огайо под опорами Серебряного моста на юге",
                [-380, 485, 10], 65, "NS_Burst_WaterSplash", [0.75, 0.9, 1.05], "DIO-WATER-SPLASH",
                "Речная волна бьётся о быки моста под далёкий туманный гудок баржи", "NS_Burst_SmokePuff", "AMB-SOHO-FOGHORN",
                combat_reactive=False),
        ],
    },
]


# ---------------------------------------------------------------------------
# 4. Exact UE 5.9 Projection & Strict Geometry / Light / Audio Verification
# ---------------------------------------------------------------------------
def board_cam(board: dict[str, Any]) -> dict[str, float]:
    mi = board["mapImage"]
    w_px, h_px = mi["srcSize"]
    uu = mi["uuPerPx"]
    hx = 0.5 * w_px * uu
    hy = 0.5 * h_px * uu
    frame_uu = float(mi.get("frameUU", 32.0))
    fhx, fhy = hx + frame_uu, hy + frame_uu
    tan_h = math.tan(math.radians(35.0 * 0.5))
    tan_v = tan_h / (16.0 / 9.0)
    pitch = math.radians(55.0)
    sin_p, cos_p = math.sin(pitch), math.cos(pitch)
    need_v = (hy * sin_p + 60.0) / tan_v
    need_h = (hx + 60.0) / tan_h
    fit = max(need_v, need_h) * 1.12
    k1_mul = float(board.get("k1DistanceMul", 1.25))
    dist = fit if k1_mul == 1.0 else fit * k1_mul
    return {"hx": hx, "hy": hy, "fhx": fhx, "fhy": fhy, "dist": dist,
            "tan_h": tan_h, "tan_v": tan_v, "sin_p": sin_p, "cos_p": cos_p}


def project_uv(loc: list[float], cam: dict[str, float]) -> tuple[float, float]:
    wx, wy, wz = loc
    dx = wx
    dy = wy - cam["dist"] * cam["cos_p"]
    dz = wz - cam["dist"] * cam["sin_p"]
    fwd = -dy * cam["cos_p"] - dz * cam["sin_p"]
    right = dx
    up = -dy * cam["sin_p"] + dz * cam["cos_p"]
    u = (right / (fwd * cam["tan_h"])) * 0.5 + 0.5
    v = 0.5 - (up / (fwd * cam["tan_v"])) * 0.5
    return u, v


def dist_to_rect(x: float, y: float, rx: float, ry: float) -> float:
    """Signed Euclidean distance from (x,y) to axis-aligned box [-rx,rx]x[-ry,ry] (>0 outside)."""
    dx = max(abs(x) - rx, 0.0)
    dy = max(abs(y) - ry, 0.0)
    if dx > 0.0 or dy > 0.0:
        return math.hypot(dx, dy)
    return -min(rx - abs(x), ry - abs(y))


def main() -> None:
    profiles_doc = json.loads(PROFILES_PATH.read_text(encoding="utf-8"))
    boards_by_slug: dict[str, dict[str, Any]] = {}
    for b in profiles_doc["boards"]:
        s = b["id"].replace("-original", "").replace("-authored", "").replace("-klondike", "")
        boards_by_slug[s] = b

    existing_bank_ids = set(re.findall(r'S08_AUDIO_BANK\(TEXT\("([^"]+)"\)', BANK_INL_PATH.read_text(encoding="utf-8")))
    all_valid_audio = existing_bank_ids | set(SFX_DIORAMA_CATALOG.keys()) | set(AMB_NEW_BEDS.keys())

    assert len(MAPS_BLUEPRINT) == 29, f"Expected 29 maps, got {len(MAPS_BLUEPRINT)}"
    assert set(m["slug"] for m in MAPS_BLUEPRINT) == set(boards_by_slug.keys()), "Map slug mismatch!"

    errors: list[str] = []
    warnings: list[str] = []
    enriched_maps: list[dict[str, Any]] = []
    total_fx = 0
    total_hs = 0
    total_reactive = 0
    total_light_links = 0
    total_chains = 0

    for m in MAPS_BLUEPRINT:
        slug = m["slug"]
        b = boards_by_slug[slug]
        cam = board_cam(b)
        fhx, fhy = cam["fhx"], cam["fhy"]
        cp = b.get("conceptPaste", {})
        mode = cp.get("mode", "paste")
        # P0-02: Read lights from ACTIVE mode (lit3d.lights for Sarpedon, conceptPaste.lights for paste)
        active_lights = cp.get("lit3d", {}).get("lights", []) if mode == "lit3d" else cp.get("lights", [])
        lp_pts = len(profiles_doc["lightProfiles"].get(b.get("light", ""), {}).get("points", []))
        combined_lights = lp_pts + len(active_lights)
        if combined_lights > 6:
            errors.append(f"{slug}: combined lights {combined_lights} > 6")

        # Validate ambient VFX
        est_board_particles = 0
        for fx in m["ambientVfx"]:
            total_fx += 1
            x, y, z = fx["loc"]
            d_frame = dist_to_rect(x, y, fhx, fhy)
            if d_frame < 24.0:
                errors.append(f"{slug} fx {fx['id']}: too close to frame (d={d_frame:.1f} < 24)")
            u, v = project_uv(fx["loc"], cam)
            fx["screenUV"] = [round(u, 4), round(v, 4)]
            if not (0.01 <= u <= 0.99 and 0.01 <= v <= 0.99):
                warnings.append(f"{slug} fx {fx['id']}: near edge UV=({u:.3f},{v:.3f})")
            # Verify HDR clamp <= 2.0
            col = fx.get("user", {}).get("Color")
            if col and max(col) > 2.01:
                errors.append(f"{slug} fx {fx['id']}: ambient HDR color {col} > 2.0")
            sys_short = fx["system"].rsplit("/", 1)[-1]
            est_board_particles += VFX_AMBIENT_CATALOG[sys_short]["estParticles"]
        if est_board_particles > 800:
            errors.append(f"{slug}: ambient particle budget {est_board_particles} > 800")

        # Validate interactive hotspots
        hs_ids = {h["id"] for h in m["hotspots"]}
        if len(m["hotspots"]) != 4:
            errors.append(f"{slug}: expected 4 hotspots, got {len(m['hotspots'])}")

        for hs in m["hotspots"]:
            total_hs += 1
            if hs["combatReactive"]:
                total_reactive += 1
            x, y, z = hs["loc"]
            r = hs["radiusUU"]
            # P0-03: Strict dist_to_frame >= radiusUU + 8.0 (ZERO overlap with 3D frame or board!)
            d_frame = dist_to_rect(x, y, fhx, fhy)
            if d_frame < r + 8.0:
                errors.append(
                    f"{slug} hotspot {hs['id']}: circle overlaps frame safety band! "
                    f"loc=({x},{y}) d_frame={d_frame:.1f} < R+8={r+8.0:.1f}"
                )
            u, v = project_uv(hs["loc"], cam)
            hs["screenUV"] = [round(u, 4), round(v, 4)]
            if not (0.025 <= u <= 0.975 and 0.025 <= v <= 0.975):
                errors.append(f"{slug} hotspot {hs['id']}: off K1 screen UV=({u:.3f},{v:.3f}) loc={hs['loc']}")

            # P0-02: Auto-bind pulseLightIds strictly within <= 180 UU of active-mode lights!
            nearby: list[tuple[float, str]] = []
            for lt in active_lights:
                lx, ly = float(lt["loc"][0]), float(lt["loc"][1])
                dist2d = math.hypot(x - lx, y - ly)
                if dist2d <= 180.0:
                    nearby.append((dist2d, str(lt["id"])))
            nearby.sort()
            hs["pulseLightIds"] = [lid for _, lid in nearby[:2]]
            if hs["pulseLightIds"]:
                total_light_links += 1
            if hs["comboAllLights"]:
                hs["combo"]["pulseLightIds"] = [str(lt["id"]) for lt in active_lights]
            else:
                hs["combo"]["pulseLightIds"] = list(hs["pulseLightIds"])

            # P2-01: Zero identical combos (must differ in burstSystem OR sfxBankId OR chain OR multi-light!)
            same_burst = hs["combo"]["burstSystem"] == hs["burstSystem"]
            same_sfx = hs["combo"]["sfxBankId"] == hs["sfxBankId"] and not hs["combo"]["secondarySfxBankId"]
            if same_burst and same_sfx and not hs["combo"]["chainHotspotId"] and not hs["comboAllLights"]:
                errors.append(f"{slug} hotspot {hs['id']}: identical tap & combo!")

            if hs["combo"]["chainHotspotId"]:
                total_chains += 1
                if hs["combo"]["chainHotspotId"] not in hs_ids or hs["combo"]["chainHotspotId"] == hs["id"]:
                    errors.append(f"{slug} hotspot {hs['id']}: invalid combo chainHotspotId {hs['combo']['chainHotspotId']}")

            # Audio bank checks
            for aid in (hs["sfxBankId"], hs["combo"]["sfxBankId"], hs["combo"]["secondarySfxBankId"]):
                if aid and aid not in all_valid_audio:
                    errors.append(f"{slug} hotspot {hs['id']}: unknown audio bank {aid}")

        for bed in m["ambienceBeds"]:
            if bed not in all_valid_audio:
                errors.append(f"{slug}: unknown ambienceBed {bed}")
        for sp in m["ambienceSpots"]:
            if sp["bankId"] not in all_valid_audio:
                errors.append(f"{slug}: unknown ambienceSpot {sp['bankId']}")
            if sp["bankId"].startswith("DIO-") and sp["gainMul"] > 0.35:
                errors.append(f"{slug}: DIO spot {sp['bankId']} gainMul {sp['gainMul']} > 0.35!")

        enriched = dict(m)
        enriched["profileId"] = b["id"]
        enriched["label"] = b.get("label", slug)
        enriched["mode"] = mode
        enriched["boardHalf"] = [round(cam["hx"], 1), round(cam["hy"], 1)]
        enriched["frameHalf"] = [round(fhx, 1), round(fhy, 1)]
        enriched["k1Dist"] = round(cam["dist"], 1)
        enriched["combinedLights"] = combined_lights
        enriched["activeLightIds"] = [str(lt["id"]) for lt in active_lights]
        enriched["estAmbientParticles"] = est_board_particles
        enriched_maps.append(enriched)

    if errors:
        print(f"VALIDATION ERRORS ({len(errors)}):")
        for e in errors:
            print("  ERROR:", e)
        raise SystemExit(1)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    spec_doc = {
        "schema": "unmatched.map-vfx-interactivity-bible/2",
        "version": "2.1",
        "reviewStatus": "ITER07_ALL_29_MAPS_POLISHED",
        "summary": {
            "totalMaps": len(enriched_maps),
            "totalAmbientEmitters": total_fx,
            "totalHotspots": total_hs,
            "totalCombatReactiveHotspots": total_reactive,
            "totalLightLinkedHotspots": total_light_links,
            "totalChainCombos": total_chains,
            "ambientNiagaraSystems": len(VFX_AMBIENT_CATALOG),
            "burstNiagaraSystems": len(VFX_BURST_CATALOG),
            "dioramaSfxBanks": len(SFX_DIORAMA_CATALOG),
            "newAmbienceBeds": len(AMB_NEW_BEDS),
            "warnings": warnings,
        },
        "vfxAmbientCatalog": VFX_AMBIENT_CATALOG,
        "vfxBurstCatalog": VFX_BURST_CATALOG,
        "sfxDioramaCatalog": SFX_DIORAMA_CATALOG,
        "ambNewBeds": AMB_NEW_BEDS,
        "maps": enriched_maps,
    }
    json_path = OUT_DIR / "map-vfx-specs.json"
    json_path.write_text(json.dumps(spec_doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # Generate complete DESIGN-BIBLE.md v2.1 with full C++ Architecture & Review Resolution section
    lines: list[str] = [
        "# Библия VFX, анимаций и интерактивного окружения всех 29 карт Unmatched (UE 5.9) — v2.1",
        "",
        "> **Статус:** **`v2.1 — Все замечания Iter-06 закрыты (15 цветоаутентичных всплесков, попиксельная доводка ориентиров, баланс mov4%)`**.",
        "> **Машиночитаемый SSOT:** [`map-vfx-specs.json`](./map-vfx-specs.json) · **Отчёт аудита:** [`DESIGN-REVIEW.md`](./DESIGN-REVIEW.md)",
        "",
        "## 1. Художественное видение и 4 слоя оживления диорамы",
        "",
        "Каждая из **29 официальных карт Unmatched** получает живой атмосферный VFX, синхронные световые/шейдерные микро-анимации, 4 кликабельных интерактивных хотспота в духе Hearthstone и полноценный 29/29 звуковой ландшафт при строгом сохранении **100% читаемости игрового поля**:",
        "",
        f"1. **Слой 1 — Многослойный атмосферный Niagara VFX (`12` систем в `/Game/EnvKit/FX/Diorama/`):** **{total_fx}** эмиттеров на 28 concept-paste картах (на `sarpedon` в режиме `lit3d` сохраняется эталонный ручной набор `sarpedon.scene.layout.json` без дублирования!). Все доноры проверены: никаких листьев в дожде, никаких полумесяцев на НЛО, мягкие радиальные спрайты с честным `User.Color`, HDR зажат `<= 2.0`, южный край `0.75×`.",
        "2. **Слой 2 — Шейдерные микро-анимации (`MI_ConceptPaste_Anim` + `US08ConceptPasteAnimComponent`):** ветер `G = 0.0` на всех 16 архитектурных картах, живой ветер листвы на 13 природных картах, живая вода на 11 водных картах, синхронные световые импульсы через `US08ConceptPasteAnimComponent::TriggerLightPulse`.",
        f"3. **Слой 3 — Интерактивные хотспоты (`C++ S08DioramaHotspots`):** **{total_hs} попиксельно выверенных хотспотов** (4 на каждую из 29 карт), **{total_light_links}** точно привязаны к активным лампам в радиусе `<= 180 UU`, **{total_chains}** цепных комбо между двумя объектами, **{total_reactive}** реагируют на бой. Все 116 кругов математически гарантированно **не касаются 3D-рамы** (`dist_to_frame >= R + 8 UU`).",
        f"4. **Слой 4 — Полный звук 29/29 карт:** развязаны `S08Ambience::MapKeyOf` и `S08Ambience::MusicKeyOf`, добавлено **{len(SFX_DIORAMA_CATALOG)} интерактивных банков `DIO-*`** (62 WAV), **{len(AMB_NEW_BEDS)} бесшовных стерео-подушек `AMB-DIORAMA-*`**, `GainMul = 0.28` для всех фоновых `DIO-*` спотов и фикс выгрузки кэша `/Audio/Amb/` + `/Audio/Diorama/`.",
        "",
        "## 2. Неприкосновенные гейты читаемости, клик-безопасности и производительности",
        "",
        "| Метрика / Инвариант | Жёсткий порог | Способ контроля |",
        "|---|---|---|",
        "| Читаемость поля (`sur/map` luma) | `<= 0.78` | Автозамер `metrics.json` + ambient HDR `<= 2.0` |",
        "| Контраст границы (`D4edge`) | `>= 1.15` | Автозамер `metrics.json` в UE 5.9 |",
        "| Цветовая дистанция фишек (`ΔE76`) | `>= 23` | Автозамер `metrics.json` в UE 5.9 |",
        "| Засветы на поле (`D3`, `mapClipPct`) | `<= 0.5%`, `0%` | Автозамер `metrics.json` в UE 5.9 |",
        "| Клиренс клик-зоны до 3D-рамы | `dist_to_frame >= R + 8 UU` | Валидатор `author_design_bible.py` + C++ отсекатель `|X|<=fhx+8 && |Y|<=fhy+8` |",
        "| Бюджет точечных ламп | `<= 6` на карту | `TriggerLightPulse` усиливает только существующую лампу (`<= 1.6x`) |",
        "| Точность привязки ламп | `dist2D(hotspot, activeLight) <= 180 UU` | Автопривязка по `lit3d.lights` / `conceptPaste.lights` |",
        "| Колебания архитектуры (`G` wind) | `0.0` на 16 каменных/городских картах | Контракт шейдера + temporal diff heatmap |",
        "| `reducedMotion` | Ambient `off/freeze`, 0 вспышек света, 0 авто-боя | `S08IconMotion::IsReducedMotion()` в C++ |",
        "",
        "## 3. Архитектурный контракт C++ (`S08DioramaHotspots`, `S08ConceptPaste`, `S08Ambience`, `Unmatched.Build.cs`)",
        "",
        "1. **Хранилище и UFS-упаковка (`Unmatched.Build.cs`):**",
        "   - Конфиги хотспотов лежат в `unreal/Unmatched/Config/ArtBoards/DioramaHotspots/<slug>.hotspots.json` (схема `unmatched.diorama-hotspots/1`).",
        "   - В `Unmatched.Build.cs` добавляется `RuntimeDependencies.Add(\"$(ProjectDir)/Config/ArtBoards/DioramaHotspots/*.json\", StagedFileType.UFS);`.",
        "2. **Двухступенчатый тайминг Hearthstone-кликов и комбо (`S08DioramaHotspots.h/.cpp`):**",
        "   - `tapDebounceS = 0.45f`: быстрые клики 1→2→3 свободно регистрируются с нарастанием масштаба (`0.85× → 1.05× → 1.45×`)!",
        "   - `comboCooldownS = 4.5f`: после срабатывания пасхалки 3-го касания (в окне `10.0s`) объект уходит в короткую перезарядку.",
        "   - Поддержка `pulseLightIds[]`, `combo.pulseLightIds[]` (волна света по сцене!), `combo.secondarySfxBankId` + `secondaryDelayMs` (двухтактные аудио-гэги) и `combo.chainHotspotId` (цепная реакция на второй хотспот с задержкой `260ms`).",
        "   - Глобальный лимит активных всплесков: `<= 4` одновременно на карту (для `-BenchHotspot=all` — ровно 4).",
        "3. **Приоритет ввода (`S08FlowGameModeDraftInput.cpp`):**",
        "   - Обработка хотспота срабатывает строго на `bLeftUp`, когда `!bCursorOverHud && !HasModalInput() && !ArtView.IsValid() && Cell.X < 0 && HitFighterId.IsEmpty() && !Result.bHandled`.",
        "   - **Жёсткий прямоугольник отсечения рамы:** если проекция луча на `Z=0` попадает в `|X| <= FrameHalf.X + 8.0 && |Y| <= FrameHalf.Y + 8.0`, клик игнорируется (никогда не сработает при промахе по крайней клетке!).",
        "   - Клик по диораме работает и **во время хода соперника**, не сбрасывает выбранного бойца и не проигрывает `UI-REJECT`.",
        "   - Мягкий hover-отклик: при наведении курсора вне поля на хотспот — лёгкий `+8%` импульс привязанной лампы и курсор-рука (если нет активного модального выбора).",
        "4. **Световой импульс без конфликта с тиком (`US08ConceptPasteAnimComponent` + `AS08BoardActor`):**",
        "   - В `US08ConceptPasteAnimComponent` регистрируются ВСЕ лампы активного режима (`paste` и `lit3d`, включая немерцающие `FlickerAmp == 0`) с их `BaseIntensity` и `LightId`.",
        "   - Новый метод `TriggerLightPulse(const FString& LightId, float BoostMul, float DurationS)` (вызываемый через `AS08BoardActor::TriggerDioramaLightPulse(...)`) применяет плавную огибающую (`0.08s` атака + `0.57s` спад), жёстко клампит `<= BaseIntensity * 1.6f` и синхронно передаёт тот же множитель в `LanternFlicker_i` на `PasteMids`!",
        "5. **Реактивность на бой (`NotifyCombatImpact`):**",
        "   - Тяжёлый удар (`Damage >= 3`): мягкий отклик `0.7×` ближайшего `combatReactive`-хотспота (без комбо-звука, тихий акцент `0.35×` gain).",
        "   - Нокаут бойца (`bLethal`): драматичный `1.1×` отклик до 2 `combatReactive`-хотспотов с задержкой `350ms` (после пика `CMB-HIT-LETHAL`).",
        "   - При `S08IconMotion::IsReducedMotion() == true`: **0 световых вспышек**, **0 авто-реакций на бой**, на ручной клик — мягкий SFX и сдержанный немигающий всплеск `0.5×`.",
        "6. **Детерминированная верификация (`-BenchHotspot=<id|all>`):**",
        "   - В `S08FlowGameModeBench.cpp` после `SyncBoardFromApplied()` спавнит все 4 всплеска карты с фиксированным `SetRandomSeedOffset(FCrc::StrCrc32(*Hotspot.Id))`, прогоняет ровно `AdvanceSimulation(11, 1.0f / 30.0f)` (`0.367s`) и **морозит строго через `SetCustomTimeDilation(0.0f)`** (безопасно для cooked PSO precaching, как в `S08EnvLayout.cpp:1471-1480`!), плюс применяет статический пик света `+35%`.",
        "7. **Аудио и музыка 29/29 карт (`S08Ambience`, `S08FlowGameModeAudio`, `S08AudioDirectorComponent`):**",
        "   - `S08Ambience::MapKeyOf` распознаёт все 29 карт; отдельный `S08Ambience::MusicKeyOf(MapKey)` маршрутизирует музыку на одну из 5 оркестровых тем `MUS-MAP-*`.",
        "   - `FS08AmbSpot::GainMul` (`0.28f` для `DIO-*`, `1.0f` для `AMB-*`) гарантирует чистый фоновый микс `-38 LUFS-I`.",
        "   - `IsPerMatchAudioAssetPath` в `S08AudioDirectorComponent.cpp` обновляется на `/Audio/Amb/` и `/Audio/Diorama/`.",
        "8. **Расширение `S08EnvFxAuthoring.cpp`:**",
        "   - Добавить поддержку `spriteAlignment` (`unaligned` | `velocity`) и `nonUniformSpriteSize` в `TuneNiagaraSystem`, чтобы дождь `NS_Diorama_RainStreaks` и электроискры `NS_Diorama_ElectricArc` вытягивались строго вдоль вектора скорости.",
        "",
        "## 4. Палитра новых Niagara VFX систем (`/Game/EnvKit/FX/Diorama/`)",
        "",
        "### Атмосферные системы (12)",
        "| Система | Донор | Материал / Выравнивание | Роль | Частиц |",
        "|---|---|---|---|---:|",
    ]
    for name, c in VFX_AMBIENT_CATALOG.items():
        mat = c["spriteMaterial"].rsplit("/", 1)[-1] if c["spriteMaterial"] else "donor-native"
        lines.append(f"| `{name}` | `{c['donor'].rsplit('/', 1)[-1]}` | `{mat}` (`{c['spriteAlignment']}`) | {c['role']} | ~{c['estParticles']} |")

    lines += [
        "",
        f"### Одноразовые интерактивные всплески ({len(VFX_BURST_CATALOG)} — все от Engine `DirectionalBurst` `LoopBehavior=Once`)",
        "| Система | Спрайт-материал | Роль | Длительность |",
        "|---|---|---|---:|",
    ]
    for name, c in VFX_BURST_CATALOG.items():
        mat = c["spriteMaterial"].rsplit("/", 1)[-1]
        lines.append(f"| `{name}` | `{mat}` | {c['role']} | {c['durationS']}s |")

    lines += [
        "",
        f"## 5. Каталог новых SFX (`{len(SFX_DIORAMA_CATALOG)}` банков × 2 = `{len(SFX_DIORAMA_CATALOG)*2}` WAV) и эмбиент-подушек (`{len(AMB_NEW_BEDS)}`)",
        "",
        "| Bank ID | Описание | Целевой LUFS |",
        "|---|---|---:|",
    ]
    for sid, sc in SFX_DIORAMA_CATALOG.items():
        lines.append(f"| `{sid}` | {sc['desc']} | {sc['targetLufs']} LUFS |")
    lines.append("")
    lines.append("| Ambience Bed ID | Описание | Длительность |")
    lines.append("|---|---|---:|")
    for bid, bc in AMB_NEW_BEDS.items():
        lines.append(f"| `{bid}` | {bc['desc']} | {bc['seconds']:.0f}s |")

    lines += ["", "## 6. Детальные паспорта всех 29 карт Unmatched (v2.1 — попиксельно выверены)", ""]
    for idx, m in enumerate(enriched_maps, 1):
        fhx, fhy = m["frameHalf"]
        beds_str = ", ".join(f"`{b}`" for b in m["ambienceBeds"])
        spots_str = ", ".join(f"`{s['bankId']}` (×{s['gainMul']})" for s in m["ambienceSpots"])
        fx_str = "Эталонный ручной `sarpedon.scene.layout.json` (`lit3d`, 20+ FX сохранены без дублей)" if m["preserveSceneFx"] else (
            ", ".join(f"`{fx['system'].rsplit('/', 1)[-1]}` @ `({fx['loc'][0]:.0f}, {fx['loc'][1]:.0f}, {fx['loc'][2]:.0f})`" for fx in m["ambientVfx"])
        )
        lines += [
            f"### {idx:02d}. `{m['slug']}` — {m['label'].split(' - ')[0]} ({m['wave']})",
            f"- **Атмосфера:** {m['atmosphereRu']}",
            f"- **Режим / Геометрия:** `{m['mode']}` · Рама `±{fhx:.0f} × ±{fhy:.0f} UU` · Свет `{m['combinedLights']}/6` · Ветер: `{'Только листва' if m['windAllowed'] else 'G=0.0 архитектура'}` · Вода: `{m['waterMode']}`",
            f"- **Музыка и Эмбиент:** тема `MUS-MAP-{m['musicKey']}-L1/L2` · подушки: {beds_str} · споты: {spots_str}",
            f"- **Слой 1 — Атмосферный VFX:** {fx_str}",
            "- **Слой 3 — Интерактивные хотспоты (4):**",
            "",
            "| Хотспот | Ориентир в сцене | Координаты (UU) | K1 UV | Всплеск + SFX + Свет | Бой | Пасхалка 3-го клика |",
            "|---|---|---|---|---|---|---|",
        ]
        for hs in m["hotspots"]:
            u, v = hs["screenUV"]
            cr = "⚡ Да" if hs["combatReactive"] else "—"
            pl = (" + 💡" + ",".join(f"`{l}`" for l in hs["pulseLightIds"])) if hs["pulseLightIds"] else ""
            chain = f" → 🔗`{hs['combo']['chainHotspotId']}`" if hs["combo"]["chainHotspotId"] else ""
            sec = f" + ⏱`{hs['combo']['secondarySfxBankId']}`" if hs["combo"]["secondarySfxBankId"] else ""
            lines.append(
                f"| **{hs['labelRu']}** (`{hs['id']}`) | {hs['objectDesc']} | `({hs['loc'][0]:.0f}, {hs['loc'][1]:.0f}, {hs['loc'][2]:.0f})` R={hs['radiusUU']:.0f} | `{u:.2f}, {v:.2f}` | `{hs['burstSystem'].rsplit('/',1)[-1]}` + `{hs['sfxBankId']}`{pl} | {cr} | {hs['combo']['noteRu']}{chain}{sec} |"
            )
        lines.append("")

    md_path = OUT_DIR / "DESIGN-BIBLE.md"
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"OK v2.1! Wrote {json_path} and {md_path}")
    print(
        f"Maps={len(enriched_maps)}, AmbientFX={total_fx}, Hotspots={total_hs}, "
        f"LightLinked={total_light_links}, Chains={total_chains}, CombatReactive={total_reactive}, Warnings={len(warnings)}"
    )
    for w in warnings:
        print("  WARN:", w)


if __name__ == "__main__":
    main()
