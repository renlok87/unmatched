"""Shared Blender/UE interpretation of the Huntsman textile and finish book."""

from pathlib import Path
import json

BASE = Path(__file__).resolve().parents[1]
BIBLE = json.loads((BASE / "contract/lookdev_bible.json").read_text(encoding="utf-8"))
DATA = json.loads((BASE / "contract/character_breakdown.json").read_text(encoding="utf-8"))
# Texture, sRGB tint per wardrobe, perceptual roughness window, metallic.
FINISHES = {
    "Coat": ("Wool", "coat", 0.61, 0.92, 0),
    "Drape": ("Drape", "coat", 0.60, 0.92, 0),
    "CoatShadow": ("Wool", ("343823", "292C32", "4C2B20"), 0.66, 0.89, 0),
    "Tunic": ("Linen", ("524F34", "59574F", "75563D"), 0.54, 0.82, 0),
    "Linen": ("Linen", "linen", 0.57, 0.87, 0),
    "Vest": ("Hide", ("67462B", "544943", "834627"), 0.50, 0.77, 0),
    "Trouser": ("Wool", ("493322", "403B39", "47372F"), 0.61, 0.91, 0),
    "Braid": ("Knot", ("A88954", "AEA793", "C88446"), 0.40, 0.75, 0.09),
    "Seam": ("Linen", ("946F4E", "968368", "B57549"), 0.47, 0.72, 0),
    "Thread": ("Linen", ("D0A267", "CEC2AA", "D4B283"), 0.46, 0.78, 0),
    "Leather": ("Leather", "leather", 0.38, 0.71, 0),
    "DarkHide": ("Hide", ("43291A", "251F1E", "45261C"), 0.41, 0.72, 0),
    "Cognac": ("Hide", ("895731", "554336", "975030"), 0.38, 0.74, 0),
    "Boot": ("Hide", ("573524", "362927", "533224"), 0.40, 0.73, 0),
    "Sole": ("Hide", ("291B14", "191716", "2F211C"), 0.46, 0.80, 0),
    "Felt": ("Wool", ("41472F", "2E3742", "793F2C"), 0.65, 0.92, 0),
    "Pelt": ("Fleece", "fur", 0.67, 0.92, 0),
    "Fur": "strands",
    "Bronze": ("Steel", ("835329", "8D8272", "8D4F21"), 0.36, 0.59, 0.68),
    "Gold": ("Steel", "brass", 0.26, 0.51, 0.82),
    "Horn": ("Horn", "horn", 0.33, 0.56, 0),
    "Wood": ("Wood", ("865B3A", "533A2A", "896344"), 0.43, 0.67, 0),
    "Steel": ("Steel", "metal", 0.31, 0.57, 0.79),
    "Edge": ("Steel", ("DAD9CC", "9CB2BE", "DEDCC9"), 0.20, 0.38, 0.89),
    "Etch": ("Steel", ("483B30", "161E29", "483329"), 0.44, 0.72, 0.66),
    "Slate": ("Slate", ("524C47", "45474B", "55473F"), 0.58, 0.91, 0),
    "SlateEdge": ("Slate", ("716860", "72767D", "715E52"), 0.47, 0.82, 0.04),
    "SlateShade": ("Slate", ("312D2B", "2F3033", "332922"), 0.72, 0.94, 0),
}
HAIR_COLOR = {"Hair": "40342A", "Beard": "483C31", "Brow": "3F332A", "Lash": "241F1C"}
PBR_FILES = {
    "Wool": "Fabric061",
    "Linen": "Fabric030",
    "Leather": "Leather026",
    "Hide": "Leather037",
    "Steel": "Metal032",
    "Slate": "Rock058",
    "Wood": "Wood051",
    "Fleece": "Fabric019",
    "Horn": "Wood066",
    "Knot": "Fabric062",
}


def srgb(hexcode):
    t = hexcode.lstrip("#")
    return tuple(int(t[i : i + 2], 16) / 255 for i in (0, 2, 4))


def linear(col):
    return tuple(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in col)


def color(slot, skin):
    if slot in HAIR_COLOR:
        return srgb(HAIR_COLOR[slot])
    if slot == "Fur":
        return srgb(BIBLE["palette"][skin]["fur"])
    palette = FINISHES[slot][1]
    if isinstance(palette, str):
        return srgb(BIBLE["palette"][skin][palette])
    return srgb(palette[list(DATA["skins"]).index(skin)])


def hidden(skin):
    return set(DATA["skins"][skin]["hiddenParts"])


def textures_for_skin(slot, skin):
    return FINISHES[slot][0], color(slot, skin), FINISHES[slot][2:]
