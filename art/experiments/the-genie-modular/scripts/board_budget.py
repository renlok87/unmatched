"""Per-material allocation and guide counts for a 45k visible outfit."""

SOLIDS = {
    "Body": dict(Head=5640, Body=4900, Hands=4200, Eye=480, EyeShell=220, Eyelashes=280),
    "Pedestal": dict(Slate=1536),
    "Lamp": dict(Gold=1950, Bronze=170),
    "Jewels": dict(Gold=280, Bronze=74),
    "Armlets": dict(Bronze=320),
    "Collar": dict(Bronze=380, Gold=850, Gem=240),
    "Cuffs": dict(Bronze=480, Gem=290),
    "Diadem": dict(Bronze=208, Gold=694),
    "Turban": dict(Linen=750, Gold=450, Silk=1000, Gem=126),
    "Sash": dict(Linen=1120),
    "Tassels": dict(Linen=940, Silk=454, Gold=768, Bronze=158),
    "Mantle": dict(Linen=1150, Silk=634, Gold=1650, Bronze=490, Gem=274),
    "Vest": dict(Silk=2000),
    "Vortex": dict(Mist=6540),
}

# Source segments -> surviving guides, sampled segments, width compensation.
RIBBONS = {
    ("Topknot", "Locks"): {5: (65, 2, 2.6), 6: (128, 2, 2.5), 19: (226, 5, 2.45), 66: (82, 13, 2.3)},
    ("CourtHair", "Locks"): {
        5: (65, 2, 2.6),
        6: (128, 2, 2.5),
        19: (100, 4, 2.9),
        20: (88, 4, 2.3),
        24: (148, 5, 2.6),
    },
    ("Beard", "Locks"): {5: (120, 1, 3), 7: (38, 2, 2.5), 11: (318, 2, 3.8), 18: (196, 3, 3.35)},
    ("Beard", "Brow"): {1: (24, 1, 1.7), 2: (134, 1, 2.9), 3: (48, 2, 2.1)},
}
