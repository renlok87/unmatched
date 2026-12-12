"""Per-section budgets for the Huntsman's separate board LOD0. The authoring meshes stay intact."""

# Source grid width/height, retained columns/rows, island count.
TRIMS = {
    ("Gear", "Gold"): (8, 20, 4, 12, 2),
    ("Cap", "Cognac"): (6, 64, 3, 32, 1),
    ("Cap", "Seam"): (6, 64, 3, 32, 1),
    ("Boots", "Seam"): (6, 6, 3, 2, 36),
    ("Bracers", "Thread"): (5, 6, 3, 2, 20),
    ("Coat", "Seam"): (3, 5, 1, 2, 94),
    ("Coat", "Cognac"): (3, 5, 1, 2, 32),
    ("Axe", "Cognac"): (6, 96, 3, 48, 2),
    ("Axe", "Seam"): (6, 96, 3, 48, 2),
}

SOLIDS = {
    "Body": {"Head": 4280, "Hands": 3370, "Eye": 270, "Eyelashes": 160},
    "Cap": {"Felt": 442, "CoatShadow": 104, "Pelt": 218},
    "Coat": {
        "Coat": 1830,
        "Tunic": 1020,
        "Braid": 440,
        "DarkHide": 310,
        "Bronze": 166,
        "Gold": 110,
        "CoatShadow": 240,
        "Drape": 2750,
    },
    "Collar": {"Pelt": 940},
    "WolfMantle": {"Pelt": 1110},
    "ShirtVest": {
        "Vest": 1080,
        "DarkHide": 610,
        "Cognac": 400,
        "Bronze": 144,
        "Gold": 166,
        "Linen": 2050,
        "Seam": 244,
    },
    "Gear": {
        "Leather": 620,
        "DarkHide": 1140,
        "Bronze": 558,
        "Edge": 96,
        "Tunic": 80,
        "Braid": 56,
        "Cognac": 140,
        "Wood": 48,
        "Horn": 584,
        "Etch": 36,
    },
    "Bracers": {"DarkHide": 181, "Cognac": 428, "Gold": 140, "Bronze": 180, "Leather": 746},
    "Trousers": {"Trouser": 1950, "DarkHide": 152},
    "Boots": {
        "Sole": 650,
        "Cognac": 370,
        "Boot": 700,
        "Leather": 398,
        "DarkHide": 480,
        "Bronze": 234,
        "Gold": 92,
        "Pelt": 298,
    },
    "Axe": {
        "Wood": 296,
        "DarkHide": 145,
        "Leather": 96,
        "Bronze": 308,
        "Edge": 243,
        "Steel": 579,
        "Etch": 315,
        "Gold": 98,
    },
    "Pedestal": {"SlateShade": 254, "Slate": 174, "SlateEdge": 236},
}

# Number of retained guide ribbons, joints per ribbon and multiplier on the original width.
RIBBONS = {
    ("HairBare", "Hair"): (1060, 4, 2.44),
    ("HairUnderCap", "Hair"): (415, 3, 2.36),
    ("Beard", "Beard"): (1020, 2, 3.21),
    ("Beard", "Brow"): (86, 2, 2.11),
    ("Beard", "Lash"): (39, 1, 1.12),
    ("Cap", "Fur"): (384, 1, 4.0),
    ("Boots", "Fur"): (392, 1, 3.4),
    ("Collar", "Fur"): (1310, 1, 3.90),
    ("WolfMantle", "Fur"): (1430, 1, 4.25),
}

# Body, Feet and EyeShell are masked out on all three full-resolution outfits.
# Individual thread loops here project to fractions of a pixel at maximum board zoom.
OMIT = {
    "Body": {"Body", "Feet", "EyeShell"},
    "Gear": {"Seam", "Thread"},
    "Coat": {"Thread"},
    "ShirtVest": {"Thread"},
    "Boots": {"Thread"},
}
