"""The one slot order shared by Blender, the live capture, the registry and audit."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = json.loads((ROOT / "contract/character_breakdown.json").read_text(encoding="utf-8"))
LOOK = json.loads((ROOT / "contract/lookdev_bible.json").read_text(encoding="utf-8"))
MESH = {m["id"]: m["mesh"] for m in SPEC["modules"]}
SKINS = SPEC["skins"]
CLIPS = SPEC["animation_library"]["clips"]
UE = "/Game/Experiments/LittleRedModular"
SLOTS = {
    "Body": ["Head", "Body", "Hands", "Covered", "Eye", "Shell", "Lashes"],
    "HairUnderHood": ["Hair", "Brows"],
    "HairBare": ["Hair", "Brows"],
    "Blouse": ["Linen", "Ivory", "Brass"],
    "Bodice": ["Leather", "Welt", "Brass", "Cord", "Belt"],
    "Skirt": ["Skirt", "Petticoat", "Welt"],
    "Apron": ["Apron", "Embroidery", "Ivory", "Ribbon"],
    "Boots": ["Boot", "Sole", "Brass", "Cord", "Belt"],
    "Cape": ["Wool", "WoolEdge", "Brass", "Bronze"],
    "Hood": ["Hood", "WoolEdge", "WoolShadow"],
    "WolfTrim": ["Fur", "FurTip", "Brass", "Welt"],
    "Axe": ["Wood", "Steel", "BladeEdge", "Belt", "Brass"],
    "Basket": ["Basket", "Willow", "Check", "Embroidery", "Berry"],
    "Pedestal": ["Slate", "SlateEdge"],
}
# maps each surface to a CC0 material, sRGB midtone, roughness and metallicity
SURFACES = {
    "Linen": ("Fabric030", "#E6E0D2", 0.74, 0),
    "Ivory": ("Fabric030", "#E8D8BB", 0.71, 0),
    "Ribbon": ("Leather037", "#875236", 0.61, 0),
    "Brass": ("Metal032", "#BE9154", 0.42, 0.80),
    "Leather": ("Leather026", "#6B4A32", 0.54, 0),
    "Welt": ("Leather037", "#A4764A", 0.61, 0),
    "Cord": ("Fabric062", "#B6885A", 0.70, 0),
    "Belt": ("Leather030", "#4F2F20", 0.51, 0),
    "Skirt": ("Fabric061", "#6B4A32", 0.80, 0),
    "Petticoat": ("Fabric019", "#C9B79C", 0.75, 0),
    "Apron": ("Fabric030", "#E6E0D2", 0.76, 0),
    "Embroidery": ("Fabric062", "#A52C22", 0.65, 0),
    "Boot": ("Leather030", "#533624", 0.57, 0),
    "Sole": ("Leather037", "#251E1B", 0.76, 0),
    "Wool": ("Fabric019", "#B3262A", 0.77, 0),
    "Hood": ("Fabric019", "#B3262A", 0.77, 0),
    "WoolEdge": ("Fabric061", "#842120", 0.78, 0),
    "WoolShadow": ("Fabric019", "#701720", 0.82, 0),
    "Bronze": ("Metal038", "#714629", 0.52, 0.72),
    "Fur": ("Fabric062", "#453731", 0.79, 0),
    "FurTip": ("Fabric062", "#897A69", 0.81, 0),
    "Wood": ("Wood051", "#815433", 0.49, 0),
    "Steel": ("Metal032", "#868285", 0.41, 0.86),
    "BladeEdge": ("Metal038", "#CDCAC1", 0.33, 0.91),
    "Basket": ("Wood066", "#B18B54", 0.74, 0),
    "Willow": ("Wood051", "#88572F", 0.58, 0),
    "Check": ("Fabric030", "#E8DFCF", 0.76, 0),
    "Berry": ("Leather026", "#9A221C", 0.50, 0),
    "Slate": ("Rock058", "#585659", 0.78, 0),
    "SlateEdge": ("Rock058", "#484546", 0.73, 0),
}
HUNTER = {
    "WoolEdge": "#733442",
    "Hood": "#541728",
    "WoolShadow": "#350E1B",
    "Brass": "#9F8865",
    "Belt": "#1E201C",
    "Cord": "#816847",
    "Welt": "#6C5E44",
    "Willow": "#4F3323",
    "BladeEdge": "#8795A5",
    "Petticoat": "#9F9480",
    "Check": "#AD9E87",
    "Wood": "#39241D",
}


def color(surface, skin="classic"):
    default = SURFACES[surface][1]
    value = LOOK["palettes"][skin].get(
        surface, HUNTER.get(surface, default) if skin == "wolf_hunter" else default
    )
    return tuple(int(value[i : i + 2], 16) / 255.0 for i in (1, 3, 5))


def texkey(surface):
    if surface in ("Wool", "Hood", "Skirt", "Apron", "Check"):
        return surface
    return SURFACES[surface][0]


def mat_id(surface, skin):
    if surface in ["Hands", "Body"]:
        return "Body_Shared"
    if surface == "Shell" or surface == "Covered":
        return "InvisibleMask"
    if surface not in SURFACES:
        return surface + "_Shared"
    return (
        surface
        + "_"
        + (
            skin
            if color(surface, skin) != color(surface) or (surface == "Apron" and skin == "village_hoodless")
            else "classic"
        )
    )


def skin_ids(skin):
    return {module: [mat_id(s, skin) for s in slots] for module, slots in SLOTS.items()}


def asset_paths(skin):
    return {k: [f"{UE}/Materials/Skins/MI_LittleRed_{n}" for n in v] for k, v in skin_ids(skin).items()}
