"""Original lit-scene layout and prop provenance for the two Map Kits, in board UU."""

P0 = "ASSET-MAPKIT-P0/20261127-ue59"
MANOR = "ASSET-MAPKIT-BASKERVILLE-MANOR-001/20261021-smartmesh"
FOREST = "ASSET-MAPKIT-SHERWOOD-FOREST-001/20261021-smartmesh"
RUNS = {"p0": P0, "manor": MANOR, "forest": FOREST}
SCENE_ANCHOR = (0, -462, 0)

LIVE_FIELD_SURFACES = {
    "baskerville-manor": {"court", "stone", "wood", "oak", "runner"},
    "sherwood-forest": {"forestfloor", "earth"},
}

REFINED_PROPS = {
    "baskerville-manor": ("manor", "BaskervilleGardenFountain", "BaskervilleGardenFountainLive"),
    "sherwood-forest": ("p0", "SherwoodOakTree", "SherwoodOakTreeDressed"),
}

# The texture sets also exist as /Game/EnvKit/Ground/Sets packages.
# Tint values are linear multipliers.
SURFACES = {
    "stone": ("PavingStones138", (0.55, 0.67, 0.84), 0.84, 160),
    "trim": ("Rock058", (0.58, 0.61, 0.61), 0.77, 125),
    "ashlar": ("PavingStones138", (0.43, 0.44, 0.46), 0.91, 190),
    "court": ("Gravel021", (0.57, 0.69, 0.80), 0.83, 128),
    "wood": ("Planks023A", (0.84, 0.63, 0.49), 0.70, 155),
    "oak": ("Planks023A", (0.48, 0.32, 0.25), 0.66, 132),
    "green": ("Planks023A", (0.37, 0.52, 0.32), 0.79, 148),
    "violet": ("Planks023A", (0.57, 0.39, 0.53), 0.76, 136),
    "runner": ("Fabric030", (0.36, 0.075, 0.038), 0.95, 112),
    "runnerbinding": ("Fabric030", (0.51, 0.29, 0.13), 0.94, 122),
    "drape": ("Fabric030", (0.26, 0.055, 0.043), 0.92, 112),
    "brass": (None, (0.38, 0.25, 0.08), 0.46, 128),
    "iron": (None, (0.045, 0.049, 0.056), 0.65, 120),
    "windows": (None, (0.045, 0.12, 0.23), 0.31, 120),
    "moss": ("Moss002", (0.75, 0.89, 0.55), 0.92, 165),
    "leaf": ("Moss002", (0.28, 0.44, 0.24), 0.91, 96),
    "fernleaf": ("Moss002", (0.42, 0.51, 0.24), 0.89, 104),
    "earth": ("Ground076", (0.49, 0.43, 0.34), 0.91, 185),
    "bankstone": ("Rock058", (0.33, 0.39, 0.33), 0.87, 136),
    "forestfloor": (None, (1.0, 1.0, 1.0), 0.91, 180),
}

# (id, run, mesh suffix, (x,y,z), yaw, uniform scale)
MANOR_PROPS = (
    ("hearth", "p0", "BaskervilleLibraryFireplace", (-120,-421,0), 90, 2.55),
    ("hearth-chair", "manor", "BaskervilleWingbackArmchair", (-205,-388,0), 25, 1.55),
    ("hearth-chair-e", "manor", "BaskervilleWingbackArmchair", (-35,-373,0), 155, 1.48),
    ("library-desk", "manor", "BaskervillePartnersDesk", (-326,-419,0), 94, 1.7),
    ("library-clock", "manor", "BaskervilleGrandfatherClock", (-242,-494,0), 90, 1.75),
    ("dining-table", "p0", "BaskervilleDiningTable", (299,-392,0), 90, 2.7),
    ("chair-w", "manor", "BaskervilleDiningChair", (214,-386,0), 180, 1.5),
    ("chair-e", "manor", "BaskervilleDiningChair", (382,-386,0), 0, 1.5),
    ("chair-n", "manor", "BaskervilleDiningChair", (313,-450,0), 90, 1.45),
    ("parlor-piano", "manor", "BaskervilleGrandPiano", (557,-150,0), 180, 2.5),
    ("parlor-sofa", "manor", "BaskervilleChesterfieldSofa", (631,-62,0), 0, 1.7),
    ("landing-bust", "manor", "BaskervilleMarbleBust", (459,-507,60), 95, 1.65),
    ("garden-fountain", "manor", "BaskervilleGardenFountain", (-612,91,-18), 90, 2.9),
    ("garden-lamp-n", "manor", "BaskervilleGardenGasLamp", (-566,-354,-18), 8, 2),
    ("garden-lamp-s", "manor", "BaskervilleGardenGasLamp", (-593,333,-18), 142, 2.0),
    ("garden-lamp-e", "manor", "BaskervilleGardenGasLamp", (557,319,-18), 45, 1.7),
    ("moor-rock", "manor", "BaskervilleMoorTorBoulder", (-713,244,-19), 46, 1.6),
    ("moor-yew", "manor", "BaskervilleMoorDeadTree", (-723,-198,-20), 65, 2.5),
    ("garden-gate", "manor", "BaskervilleManorGate", (-222,406,-18), 90, 2.45),
)
FOREST_PROPS = (
    ("oak-old-nw", "p0", "SherwoodMajorOak", (-351,-450,-20), 80, 1.0),
    ("oak-old-ne", "p0", "SherwoodMajorOak", (525,-508,-25), 261, 0.91),
    ("oak-old-west", "p0", "SherwoodMajorOak", (-736,-154,-26), 22, 0.82),
    ("oak-camp-n", "p0", "SherwoodOakTree", (243,-522,-19), 20, 1.08),
    ("oak-back-west", "p0", "SherwoodOakTree", (-653,-499,-20), 140, 1.23),
    ("oak-gully", "p0", "SherwoodOakTree", (664,18,-23), 116, 1.22),
    ("oak-near-left", "p0", "SherwoodOakTree", (-652,320,-23), 67, 0.86),
    ("oak-near-right", "p0", "SherwoodOakTree", (680,326,-23), 190, 0.81),
    ("camp-fire", "p0", "SherwoodOutlawCampfire", (122,-393,-12), 83, 2.0),
    ("camp-bench", "forest", "SherwoodLogBench", (69,-443,-16), 35, 1.82),
    ("camp-pot", "forest", "SherwoodCampCookingPot", (187,-436,-18), 105, 1.38),
    ("camp-rack", "forest", "SherwoodBowRack", (288,-392,-19), 93, 1.55),
    ("camp-lantern", "forest", "SherwoodTreeLantern", (265,-494,48), 92, 1.6),
    ("camp-cart", "forest", "SherwoodTaxCart", (589,-207,-26), 12, 1.93),
    ("trail-post", "forest", "SherwoodWantedPost", (525,123,-21), 160, 1.52),
    ("fallen-log", "p0", "SherwoodFallenLog", (-58,-387,-18), 38, 1.59),
    ("rock-clearing", "forest", "SherwoodMossyBoulder", (-525,-36,-29), 74, 1.94),
    ("rock-foot", "forest", "SherwoodRockCluster", (-487,351,-23), 123, 1.75),
    ("rock-gully", "forest", "SherwoodRockCluster", (613,233,-30), 22, 1.5),
    ("stump-east", "p0", "SherwoodHollowStump", (521,232,-23), 55, 1.24),
    ("stump-front", "forest", "SherwoodIvyStump", (284,372,-24), 52, 1.6),
    ("fern-w", "p0", "SherwoodFernCluster", (-503,161,-19), 42, 1.14),
    ("fern-nw", "p0", "SherwoodFernCluster", (-430,-359,-17), 132, 1.39),
    ("fern-ne", "p0", "SherwoodFernCluster", (422,-371,-16), 34, 1.22),
    ("fern-e", "p0", "SherwoodFernCluster", (497,-77,-19), 220, 1.18),
    ("fern-sw", "p0", "SherwoodFernCluster", (-468,380,-17), 110, 1.17),
    ("fern-se", "p0", "SherwoodFernCluster", (512,389,-18), 58, 1.34),
)
# Furniture and terrain details visible in the inlaid map illustration.
# They are rendered from original project meshes, so they never cover live movement markers.
MANOR_FIELD = (
    ("library-hearth", "p0", "BaskervilleLibraryFireplace", (-18,-215,6), 90, 1.42),
    ("library-desk", "manor", "BaskervillePartnersDesk", (-71,48,5), 1, 1.52),
    ("library-clock", "manor", "BaskervilleGrandfatherClock", (150,-226,1), 180, 1.2),
    ("library-chair", "manor", "BaskervilleWingbackArmchair", (125,-155,5), 212, 1.6),
    ("parlor-piano", "manor", "BaskervilleGrandPiano", (214,19,5), 110, 1.87),
    ("parlor-sofa", "manor", "BaskervilleChesterfieldSofa", (343,125,5), 90, 1.72),
    ("dining-table", "p0", "BaskervilleDiningTable", (333,-190,1), 88, 2.22),
    ("dining-chair", "manor", "BaskervilleDiningChair", (377,-186,1), 180, 1.0),
    ("dining-chair-s", "manor", "BaskervilleDiningChair", (332,-142,1), -90, 1.0),
    ("dining-chair-w", "manor", "BaskervilleDiningChair", (278,-186,5), 0, 1.42),
    ("garden-bust", "manor", "BaskervilleMarbleBust", (-289,122,6), 92, 1.62),
    ("garden-lamp", "manor", "BaskervilleGardenGasLamp", (-121,210,2), 48, 1.08),
    ("garden-rock", "manor", "BaskervilleMoorTorBoulder", (-329,-84,2), 63, 1.05),
)
FOREST_FIELD = (
    ("fallen-log", "p0", "SherwoodFallenLog", (23,25,1), 30, 2.23),
    ("boulder-centre", "forest", "SherwoodRockCluster", (-120,79,1), 142, 2.4),
    ("boulder-e", "forest", "SherwoodRockCluster", (216,73,0), 95, 1.34),
    ("fern-centre", "p0", "SherwoodFernCluster", (-25,-27,0), 43, 1.23),
    ("fern-w", "p0", "SherwoodFernCluster", (-283,-150,0), 7, 1.15),
    ("forest-oak-ne", "p0", "SherwoodOakTree", (317,-210,0), 42, 0.82),
    ("forest-oak-sw", "p0", "SherwoodMajorOak", (-346,194,0), 206, 0.71),
    ("forest-oak-nw", "p0", "SherwoodMajorOak", (-431,-245,-3), 156, 0.66),
    ("forest-oak-se", "p0", "SherwoodOakTree", (420,225,-1), 22, 0.77),
    ("forest-rock-bank", "forest", "SherwoodRockCluster", (-265,-70,-1), 43, 1.51),
    ("forest-root", "p0", "SherwoodHollowStump", (-182,-223,0), 125, 1.27),
    ("camp-log-bench", "forest", "SherwoodLogBench", (189,-151,2), 14, 1.11),
    ("camp-fire", "p0", "SherwoodOutlawCampfire", (246,-80,1), 35, 1.2),
    ("fern-ne", "p0", "SherwoodFernCluster", (72,-191,0), 16, 1.12),
    ("fern-se", "p0", "SherwoodFernCluster", (282,134,0), 46, 1.2),
    ("fern-sw", "p0", "SherwoodFernCluster", (-219,134,0), 98, 1.09),
)

MAPS = {
    "baskerville-manor": {
        "name": "BaskervilleManor", "key": "baskervillemanor", "folder": "Baskerville",
        "props": MANOR_PROPS, "field": MANOR_FIELD,
        "lights": (
            ("hearth", (-125,-397,78), "#FFAB67", 63, 385),
            ("dining", (305,-363,115), "#FFCE9E", 50, 395),
            ("parlor", (564,-129,115), "#FFD6A0", 57, 270),
            ("garden", (-593,303,111), "#FFB67A", 65, 315),
            ("garden-n", (-564,-337,110), "#FFB46F", 55, 300),
        ),
    },
    "sherwood-forest": {
        "name": "SherwoodForest", "key": "sherwoodforest", "folder": "Sherwood",
        "props": FOREST_PROPS, "field": FOREST_FIELD,
        "lights": (
            ("camp-fire", (122,-381,51), "#FF9E51", 65, 376),
            ("camp-lantern", (270,-469,93), "#FFB76D", 36, 244),
            ("canopy-w", (-439,-120,370), "#CCDB9A", 110, 585),
            ("canopy-e", (544,148,430), "#C9D9A4", 86, 590),
        ),
    },
}


def scene_name(spec):
    return f"SM_Env_{spec['name']}Scene"


def scene_package(spec):
    return f"/Game/EnvMaps/{spec['name']}/Scene/{scene_name(spec)}"


def field_name(spec):
    return f"SM_Env_{spec['name']}Field"


def field_package(spec):
    return f"/Game/EnvMaps/{spec['name']}/Scene/{field_name(spec)}"


def prop_package(spec, mesh):
    return f"/Game/EnvKit/{spec['folder']}/SM_Env_{mesh}"
