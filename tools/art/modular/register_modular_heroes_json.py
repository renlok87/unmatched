"""Add & validate the optional "modular" AAA hero blocks in Config/Heroes/S08HeroesV2.json
for SherlockHolmes, DrJekyll, Sinbad, and ThePorter without touching any existing TabletopMetal fields.
Also verifies that every single referenced /Game/... asset path exists on disk as a .uasset!
"""
import json
from pathlib import Path

REPO = Path(r"c:\Users\ren\WebstormProjects\unmached\unmached")
CONTENT = REPO / "unreal/Unmatched/Content"
JSON_PATH = REPO / "unreal/Unmatched/Config/Heroes/S08HeroesV2.json"


def _mi(root, *names):
    return [f"{root}/Materials/Skins/{n}" for n in names]


def _clips(root, prefix):
    return {
        "Idle":         f"{root}/Animations/{prefix}Idle",
        "Walk":         f"{root}/Animations/{prefix}WalkCycle",
        "LungeAttack":  f"{root}/Animations/{prefix}LungeAttack",
        "HitReact":     f"{root}/Animations/{prefix}HitReact",
        "DeathSettle":  f"{root}/Animations/{prefix}DeathSettle",
        "DefenseBlock": f"{root}/Animations/{prefix}DefenseBlock",
        "Victory":      f"{root}/Animations/{prefix}Victory",
    }


def build_modular_specs():
    sh = "/Game/Experiments/SherlockHolmesModular"
    jk = "/Game/Experiments/DrJekyllModular"
    sb = "/Game/Experiments/SinbadModular"
    pt = "/Game/Experiments/ThePorterModular"
    dr = "/Game/Experiments/DraculaModular"
    rh = "/Game/Experiments/RobinHoodModular"

    return {
        "SherlockHolmes": {
            "enabled": True,
            "bodyMeshPath": f"{sh}/Meshes/SK_Sherlock_Body",
            "pedestalMeshPath": f"{sh}/Meshes/SM_Sherlock_Pedestal",
            "defaultSkin": "classic",
            "figureTopUU": 180.0,
            "boundsTopUU": 186.0,
            "lungeContactFrame": 8,
            "parts": [
                {"id": "Hair",      "meshPath": f"{sh}/Meshes/SK_Sherlock_Hair"},
                {"id": "CapeCoat",  "meshPath": f"{sh}/Meshes/SK_Sherlock_CapeCoat"},
                {"id": "Jacket",    "meshPath": f"{sh}/Meshes/SK_Sherlock_Jacket"},
                {"id": "Waistcoat", "meshPath": f"{sh}/Meshes/SK_Sherlock_Waistcoat"},
                {"id": "ShirtTie",  "meshPath": f"{sh}/Meshes/SK_Sherlock_ShirtTie"},
                {"id": "Trousers",  "meshPath": f"{sh}/Meshes/SK_Sherlock_Trousers"},
                {"id": "Shoes",     "meshPath": f"{sh}/Meshes/SK_Sherlock_Shoes"},
            ],
            "props": [
                {"id": "Magnifier",   "meshPath": f"{sh}/Meshes/SM_Sherlock_Prop_Magnifier",   "socketName": "Socket_HandR_Magnifier"},
                {"id": "Pipe",        "meshPath": f"{sh}/Meshes/SM_Sherlock_Prop_Pipe",        "socketName": "Socket_Jaw_Pipe"},
                {"id": "Deerstalker", "meshPath": f"{sh}/Meshes/SM_Sherlock_Acc_Deerstalker",  "socketName": "Socket_Head_Hat"},
            ],
            "clips": _clips(sh, "Anim_Sherlock_"),
            "skins": [
                {
                    "id": "classic",
                    "displayName": "Classic Baker Street",
                    "hiddenParts": [],
                    "hiddenProps": [],
                    "materials": {
                        "Body":        _mi(sh, "MI_Sherlock_Body_Shared", "MI_Sherlock_Eye_Shared"),
                        "Hair":        _mi(sh, "MI_Skin1_Hair"),
                        "CapeCoat":    _mi(sh, "MI_Skin1_CapeExt", "MI_Skin1_CapeLin", "MI_Skin1_CapeButtons"),
                        "Jacket":      _mi(sh, "MI_Skin1_JacketTweed", "MI_Skin1_Metal_BrassGold"),
                        "Waistcoat":   _mi(sh, "MI_Skin1_VestTweed", "MI_Skin1_Metal_BrassGold"),
                        "ShirtTie":    _mi(sh, "MI_Skin1_ShirtCream", "MI_Skin1_TieBrown"),
                        "Trousers":    _mi(sh, "MI_Skin1_TrousersTweed"),
                        "Shoes":       _mi(sh, "MI_Skin1_ShoesUp", "MI_Skin1_ShoesSole"),
                        "Deerstalker": _mi(sh, "MI_Skin1_HatTweed", "MI_Skin1_HatBow"),
                        "Magnifier":   _mi(sh, "MI_Skin1_Metal_BrassGold", "MI_Sherlock_EbonyHandle", "MI_Sherlock_MagnifierLens"),
                        "Pipe":        _mi(sh, "MI_Sherlock_PipeBriar", "MI_Sherlock_PipeVulcanite", "MI_Skin1_Metal_BrassGold"),
                        "Pedestal":    _mi(sh, "MI_Sherlock_Pedestal_Shared"),
                    },
                },
                {
                    "id": "baskerville_noir",
                    "displayName": "Midnight Baskerville Noir",
                    "hiddenParts": [],
                    "hiddenProps": ["Deerstalker"],
                    "materials": {
                        "Body":      _mi(sh, "MI_Sherlock_Body_Shared", "MI_Sherlock_Eye_Shared"),
                        "Hair":      _mi(sh, "MI_Skin2_Hair"),
                        "CapeCoat":  _mi(sh, "MI_Skin2_CapeVelvet", "MI_Skin2_CapeLinRuby", "MI_Skin2_Metal_Silver"),
                        "Jacket":    _mi(sh, "MI_Skin2_JacketNoir", "MI_Skin2_Metal_Silver"),
                        "Waistcoat": _mi(sh, "MI_Skin2_VestRubyBrocade", "MI_Skin2_Metal_Silver"),
                        "ShirtTie":  _mi(sh, "MI_Skin2_ShirtIvory", "MI_Skin2_TieCrimson"),
                        "Trousers":  _mi(sh, "MI_Skin2_TrousersPinstripe"),
                        "Shoes":     _mi(sh, "MI_Skin2_ShoesBlack", "MI_Skin2_ShoesSole"),
                        "Magnifier": _mi(sh, "MI_Skin2_Metal_Silver", "MI_Sherlock_EbonyHandle", "MI_Sherlock_MagnifierLens"),
                        "Pipe":      _mi(sh, "MI_Sherlock_PipeBriar", "MI_Sherlock_PipeVulcanite", "MI_Skin2_Metal_Silver"),
                        "Pedestal":  _mi(sh, "MI_Sherlock_Pedestal_Shared"),
                    },
                },
                {
                    "id": "study_221b",
                    "displayName": "221B Study",
                    "hiddenParts": ["CapeCoat"],
                    "hiddenProps": ["Deerstalker"],
                    "materials": {
                        "Body":      _mi(sh, "MI_Sherlock_Body_Shared", "MI_Sherlock_Eye_Shared"),
                        "Hair":      _mi(sh, "MI_Skin3_Hair"),
                        "Jacket":    _mi(sh, "MI_Skin3_JacketOliveTweed", "MI_Skin3_Metal_AgedCopper"),
                        "Waistcoat": _mi(sh, "MI_Skin3_VestOliveTweed", "MI_Skin3_Metal_AgedCopper"),
                        "ShirtTie":  _mi(sh, "MI_Skin3_ShirtParchment", "MI_Skin3_TieRust"),
                        "Trousers":  _mi(sh, "MI_Skin3_TrousersSand"),
                        "Shoes":     _mi(sh, "MI_Skin3_ShoesCognac", "MI_Skin3_ShoesSole"),
                        "Magnifier": _mi(sh, "MI_Skin3_Metal_AgedCopper", "MI_Sherlock_EbonyHandle", "MI_Sherlock_MagnifierLens"),
                        "Pipe":      _mi(sh, "MI_Sherlock_PipeBriar", "MI_Sherlock_PipeVulcanite", "MI_Skin3_Metal_AgedCopper"),
                        "Pedestal":  _mi(sh, "MI_Sherlock_Pedestal_Shared"),
                    },
                },
            ],
        },
        "DrJekyll": {
            "enabled": True,
            "bodyMeshPath": f"{jk}/Meshes/SK_Jekyll_Body",
            "pedestalMeshPath": f"{jk}/Meshes/SM_Jekyll_Pedestal",
            "defaultSkin": "classic",
            "figureTopUU": 180.0,
            "boundsTopUU": 185.0,
            "lungeContactFrame": 8,
            "parts": [
                {"id": "Hair",        "meshPath": f"{jk}/Meshes/SK_Jekyll_Hair"},
                {"id": "Coat",        "meshPath": f"{jk}/Meshes/SK_Jekyll_Coat"},
                {"id": "Waistcoat",   "meshPath": f"{jk}/Meshes/SK_Jekyll_Waistcoat"},
                {"id": "ShirtCravat", "meshPath": f"{jk}/Meshes/SK_Jekyll_ShirtCravat"},
                {"id": "Trousers",    "meshPath": f"{jk}/Meshes/SK_Jekyll_Trousers"},
                {"id": "Shoes",       "meshPath": f"{jk}/Meshes/SK_Jekyll_Shoes"},
                {"id": "WatchChain",  "meshPath": f"{jk}/Meshes/SM_Jekyll_Acc_WatchChain"},
            ],
            "props": [
                {"id": "Bag",        "meshPath": f"{jk}/Meshes/SM_Jekyll_Prop_Bag",       "socketName": "Socket_HandR_Bag"},
                {"id": "Flask",      "meshPath": f"{jk}/Meshes/SM_Jekyll_Prop_Flask",     "socketName": "Socket_HandL_Flask"},
                {"id": "TopHat",     "meshPath": f"{jk}/Meshes/SM_Jekyll_Acc_TopHat",     "socketName": "Socket_Head_Hat"},
                {"id": "Spectacles", "meshPath": f"{jk}/Meshes/SM_Jekyll_Acc_Spectacles", "socketName": "Socket_Head_Specs"},
            ],
            "clips": _clips(jk, "Anim_DrJekyll_"),
            "skins": [
                {
                    "id": "classic",
                    "displayName": "Classic Victorian",
                    "hiddenParts": [],
                    "hiddenProps": ["TopHat", "Spectacles"],
                    "materials": {
                        "Body":        _mi(jk, "MI_Jekyll_Body_Shared", "MI_Jekyll_Eye_Shared"),
                        "Hair":        _mi(jk, "MI_Skin1_Hair"),
                        "Coat":        _mi(jk, "MI_Skin1_CoatExt", "MI_Skin1_CoatLin", "MI_Skin1_Metal_Brass"),
                        "Waistcoat":   _mi(jk, "MI_Skin1_VestFront", "MI_Skin1_VestBack", "MI_Skin1_Metal_Brass"),
                        "ShirtCravat": _mi(jk, "MI_Skin1_Shirt", "MI_Skin1_Cravat"),
                        "Trousers":    _mi(jk, "MI_Skin1_Trousers"),
                        "Shoes":       _mi(jk, "MI_Skin1_ShoesUp", "MI_Skin1_ShoesSole"),
                        "WatchChain":  _mi(jk, "MI_Skin1_Metal_Brass"),
                        "Bag":         _mi(jk, "MI_Skin1_BagLeather", "MI_Skin1_Metal_Brass"),
                        "Flask":       _mi(jk, "MI_Jekyll_Glass_Shared", "MI_Skin1_Liquid_Emerald", "MI_Jekyll_Cork_Shared"),
                        "Pedestal":    _mi(jk, "MI_Jekyll_Pedestal_Shared"),
                    },
                },
                {
                    "id": "aristocrat",
                    "displayName": "Gothic Oxblood Aristocrat",
                    "hiddenParts": [],
                    "hiddenProps": ["Spectacles"],
                    "materials": {
                        "Body":        _mi(jk, "MI_Jekyll_Body_Shared", "MI_Jekyll_Eye_Shared"),
                        "Hair":        _mi(jk, "MI_Skin2_Hair"),
                        "Coat":        _mi(jk, "MI_Skin2_CoatVelvet", "MI_Skin2_CoatLin", "MI_Skin2_Metal_Silver"),
                        "Waistcoat":   _mi(jk, "MI_Skin2_VestBrocade", "MI_Skin2_VestBack", "MI_Skin2_Metal_Silver"),
                        "ShirtCravat": _mi(jk, "MI_Skin2_Shirt", "MI_Skin2_Cravat"),
                        "Trousers":    _mi(jk, "MI_Skin2_TrousersPinstripe"),
                        "Shoes":       _mi(jk, "MI_Skin2_ShoesUp", "MI_Skin2_ShoesSole"),
                        "WatchChain":  _mi(jk, "MI_Skin2_Metal_Silver"),
                        "Bag":         _mi(jk, "MI_Skin2_BagBlack", "MI_Skin2_Metal_Silver"),
                        "Flask":       _mi(jk, "MI_Jekyll_Glass_Shared", "MI_Skin2_Liquid_Crimson", "MI_Jekyll_Cork_Shared"),
                        "TopHat":      _mi(jk, "MI_Skin2_HatSilk", "MI_Skin2_HatBand", "MI_Skin2_Metal_Silver"),
                        "Pedestal":    _mi(jk, "MI_Jekyll_Pedestal_Shared"),
                    },
                },
                {
                    "id": "lab_coatless",
                    "displayName": "Victorian Alchemist",
                    "hiddenParts": ["Coat"],
                    "hiddenProps": ["Bag", "TopHat"],
                    "materials": {
                        "Body":        _mi(jk, "MI_Jekyll_Body_Shared", "MI_Jekyll_Eye_Shared"),
                        "Hair":        _mi(jk, "MI_Skin3_Hair"),
                        "Waistcoat":   _mi(jk, "MI_Skin3_VestEmerald", "MI_Skin3_VestBackEmerald", "MI_Skin3_Metal_Copper"),
                        "ShirtCravat": _mi(jk, "MI_Skin3_Shirt", "MI_Skin3_Cravat"),
                        "Trousers":    _mi(jk, "MI_Skin3_TrousersTaupe"),
                        "Shoes":       _mi(jk, "MI_Skin3_ShoesUp", "MI_Skin3_ShoesSole"),
                        "WatchChain":  _mi(jk, "MI_Skin3_Metal_Copper"),
                        "Flask":       _mi(jk, "MI_Jekyll_Glass_Shared", "MI_Skin3_Liquid_Amber", "MI_Jekyll_Cork_Shared"),
                        "Spectacles":  _mi(jk, "MI_Skin3_Metal_Copper", "MI_Jekyll_Glass_Shared"),
                        "Pedestal":    _mi(jk, "MI_Jekyll_Pedestal_Shared"),
                    },
                },
            ],
        },
        "Sinbad": {
            "enabled": True,
            "bodyMeshPath": f"{sb}/Meshes/SK_Sinbad_Body",
            "pedestalMeshPath": f"{sb}/Meshes/SM_Sinbad_Pedestal",
            "defaultSkin": "classic",
            "figureTopUU": 180.0,
            "boundsTopUU": 192.0,
            "lungeContactFrame": 8,
            "parts": [
                {"id": "Turban",   "meshPath": f"{sb}/Meshes/SK_Sinbad_Turban"},
                {"id": "Vest",     "meshPath": f"{sb}/Meshes/SK_Sinbad_Vest"},
                {"id": "Shirt",    "meshPath": f"{sb}/Meshes/SK_Sinbad_Shirt"},
                {"id": "SashBelt", "meshPath": f"{sb}/Meshes/SK_Sinbad_SashBelt"},
                {"id": "Trousers", "meshPath": f"{sb}/Meshes/SK_Sinbad_Trousers"},
                {"id": "Bracers",  "meshPath": f"{sb}/Meshes/SK_Sinbad_Bracers"},
                {"id": "Shoes",    "meshPath": f"{sb}/Meshes/SK_Sinbad_Shoes"},
            ],
            "props": [
                {"id": "Scimitar", "meshPath": f"{sb}/Meshes/SM_Sinbad_Prop_Scimitar", "socketName": "Socket_HandR_Weapon"},
                {"id": "Scabbard", "meshPath": f"{sb}/Meshes/SM_Sinbad_Prop_Scabbard", "socketName": "Socket_HipL_Scabbard"},
                {"id": "Plume",    "meshPath": f"{sb}/Meshes/SM_Sinbad_Acc_Plume",     "socketName": "Socket_Head_Plume"},
            ],
            "clips": _clips(sb, "Anim_Sinbad_"),
            "skins": [
                {
                    "id": "classic",
                    "displayName": "Classic Voyager",
                    "hiddenParts": [],
                    "hiddenProps": ["Plume"],
                    "materials": {
                        "Body":     _mi(sb, "MI_Sinbad_Body_Shared", "MI_Sinbad_Eye_Shared"),
                        "Turban":   _mi(sb, "MI_Skin1_TurbanWrap", "MI_Skin1_TurbanBand"),
                        "Vest":     _mi(sb, "MI_Skin1_Vest"),
                        "Shirt":    _mi(sb, "MI_Skin1_Shirt"),
                        "SashBelt": _mi(sb, "MI_Skin1_Sash", "MI_Skin1_Baldric", "MI_Skin1_Metal_Brass"),
                        "Trousers": _mi(sb, "MI_Skin1_Trousers"),
                        "Bracers":  _mi(sb, "MI_Skin1_Bracers", "MI_Skin1_Metal_Brass"),
                        "Shoes":    _mi(sb, "MI_Skin1_ShoesUp", "MI_Skin1_ShoesSole"),
                        "Scimitar": _mi(sb, "MI_Sinbad_Scimitar_Damascus", "MI_Skin1_Scimitar_Guard", "MI_Skin1_ScimGrip"),
                        "Scabbard": _mi(sb, "MI_Skin1_Scabbard", "MI_Skin1_Metal_Brass"),
                        "Pedestal": _mi(sb, "MI_Sinbad_Pedestal_Shared"),
                    },
                },
                {
                    "id": "crimson_corsair",
                    "displayName": "Crimson Corsair",
                    "hiddenParts": [],
                    "hiddenProps": [],
                    "materials": {
                        "Body":     _mi(sb, "MI_Sinbad_Body_Shared", "MI_Sinbad_Eye_Shared"),
                        "Turban":   _mi(sb, "MI_Skin2_TurbanWrap", "MI_Skin2_TurbanBand"),
                        "Vest":     _mi(sb, "MI_Skin2_Vest"),
                        "Shirt":    _mi(sb, "MI_Skin2_Shirt"),
                        "SashBelt": _mi(sb, "MI_Skin2_Sash", "MI_Skin2_Baldric", "MI_Skin2_Metal_Silver"),
                        "Trousers": _mi(sb, "MI_Skin2_Trousers"),
                        "Bracers":  _mi(sb, "MI_Skin2_Bracers", "MI_Skin2_Metal_Silver"),
                        "Shoes":    _mi(sb, "MI_Skin2_ShoesUp", "MI_Skin2_ShoesSole"),
                        "Scimitar": _mi(sb, "MI_Sinbad_Scimitar_Damascus", "MI_Skin2_Scimitar_Guard", "MI_Skin2_ScimGrip"),
                        "Scabbard": _mi(sb, "MI_Skin2_Scabbard", "MI_Skin2_Metal_Silver"),
                        "Plume":    _mi(sb, "MI_Skin2_Metal_Silver", "MI_Skin2_Plume_Ruby", "MI_Skin2_PlumeFeather"),
                        "Pedestal": _mi(sb, "MI_Sinbad_Pedestal_Shared"),
                    },
                },
                {
                    "id": "deck_sailor",
                    "displayName": "Deck Sailor",
                    "hiddenParts": ["Vest"],
                    "hiddenProps": ["Plume"],
                    "materials": {
                        "Body":     _mi(sb, "MI_Sinbad_Body_Shared", "MI_Sinbad_Eye_Shared"),
                        "Turban":   _mi(sb, "MI_Skin3_TurbanWrap", "MI_Skin3_TurbanBand"),
                        "Shirt":    _mi(sb, "MI_Skin3_Shirt"),
                        "SashBelt": _mi(sb, "MI_Skin3_Sash", "MI_Skin3_Baldric", "MI_Skin3_Metal_Copper"),
                        "Trousers": _mi(sb, "MI_Skin3_Trousers"),
                        "Bracers":  _mi(sb, "MI_Skin3_Bracers", "MI_Skin3_Metal_Copper"),
                        "Shoes":    _mi(sb, "MI_Skin3_ShoesUp", "MI_Skin3_ShoesSole"),
                        "Scimitar": _mi(sb, "MI_Sinbad_Scimitar_Damascus", "MI_Skin3_Scimitar_Guard", "MI_Skin3_ScimGrip"),
                        "Scabbard": _mi(sb, "MI_Skin3_Scabbard", "MI_Skin3_Metal_Copper"),
                        "Pedestal": _mi(sb, "MI_Sinbad_Pedestal_Shared"),
                    },
                },
            ],
        },
        "ThePorter": {
            "enabled": True,
            "bodyMeshPath": f"{pt}/Meshes/SK_Porter_Body",
            "pedestalMeshPath": f"{pt}/Meshes/SM_Porter_Pedestal",
            "defaultSkin": "classic",
            "figureTopUU": 175.0,
            "boundsTopUU": 184.0,
            "lungeContactFrame": 8,
            "parts": [
                {"id": "Headcloth", "meshPath": f"{pt}/Meshes/SK_Porter_Headcloth"},
                {"id": "Tunic",     "meshPath": f"{pt}/Meshes/SK_Porter_Tunic"},
                {"id": "SashBelt",  "meshPath": f"{pt}/Meshes/SK_Porter_SashBelt"},
                {"id": "Trousers",  "meshPath": f"{pt}/Meshes/SK_Porter_Trousers"},
                {"id": "LegWraps",  "meshPath": f"{pt}/Meshes/SK_Porter_LegWraps"},
                {"id": "Shoes",     "meshPath": f"{pt}/Meshes/SK_Porter_Shoes"},
            ],
            "props": [
                {"id": "Club",    "meshPath": f"{pt}/Meshes/SM_Porter_Prop_Club",   "socketName": "Socket_HandR_Weapon"},
                {"id": "Basket",  "meshPath": f"{pt}/Meshes/SM_Porter_Prop_Basket", "socketName": "Socket_Spine_Basket"},
                {"id": "Pouch",   "meshPath": f"{pt}/Meshes/SM_Porter_Prop_Pouch",  "socketName": "Socket_HipL_Pouch"},
                {"id": "Lantern", "meshPath": f"{pt}/Meshes/SM_Porter_Acc_Lantern", "socketName": "Socket_HipR_Lantern"},
            ],
            "clips": _clips(pt, "Anim_Porter_"),
            "skins": [
                {
                    "id": "classic",
                    "displayName": "Classic Porter",
                    "hiddenParts": [],
                    "hiddenProps": ["Lantern"],
                    "materials": {
                        "Body":      _mi(pt, "MI_Porter_Body_Shared", "MI_Porter_Eye_Shared"),
                        "Headcloth": _mi(pt, "MI_Skin1_Headcloth"),
                        "Tunic":     _mi(pt, "MI_Skin1_Tunic", "MI_Skin1_Undershirt"),
                        "SashBelt":  _mi(pt, "MI_Skin1_Sash", "MI_Skin1_Strap", "MI_Skin1_Metal_Brass"),
                        "Trousers":  _mi(pt, "MI_Skin1_Trousers"),
                        "LegWraps":  _mi(pt, "MI_Skin1_LegWraps"),
                        "Shoes":     _mi(pt, "MI_Skin1_ShoeUpper", "MI_Skin1_ShoeSole"),
                        "Club":      _mi(pt, "MI_Skin1_ClubWood", "MI_Skin1_ClubRope", "MI_Skin1_Metal_Brass"),
                        "Basket":    _mi(pt, "MI_Skin1_BasketWicker", "MI_Skin1_BasketRope", "MI_Skin1_BasketSacks"),
                        "Pouch":     _mi(pt, "MI_Skin1_Pouch", "MI_Skin1_Metal_Brass"),
                        "Pedestal":  _mi(pt, "MI_Porter_Pedestal_Shared"),
                    },
                },
                {
                    "id": "caravan_merchant",
                    "displayName": "Caravan Merchant",
                    "hiddenParts": [],
                    "hiddenProps": [],
                    "materials": {
                        "Body":      _mi(pt, "MI_Porter_Body_Shared", "MI_Porter_Eye_Shared"),
                        "Headcloth": _mi(pt, "MI_Skin2_Headcloth"),
                        "Tunic":     _mi(pt, "MI_Skin2_Tunic", "MI_Skin2_Undershirt"),
                        "SashBelt":  _mi(pt, "MI_Skin2_Sash", "MI_Skin2_Strap", "MI_Skin2_Metal_GoldBrass"),
                        "Trousers":  _mi(pt, "MI_Skin2_Trousers"),
                        "LegWraps":  _mi(pt, "MI_Skin2_LegWraps"),
                        "Shoes":     _mi(pt, "MI_Skin2_ShoeUpper", "MI_Skin2_ShoeSole"),
                        "Club":      _mi(pt, "MI_Skin2_ClubWood", "MI_Skin2_ClubRope", "MI_Skin2_Metal_GoldBrass"),
                        "Basket":    _mi(pt, "MI_Skin2_BasketWicker", "MI_Skin2_BasketRope", "MI_Skin2_BasketSacks"),
                        "Pouch":     _mi(pt, "MI_Skin2_Pouch", "MI_Skin2_Metal_GoldBrass"),
                        "Lantern":   _mi(pt, "MI_Skin2_Metal_GoldBrass", "MI_Skin2_LanternGlass"),
                        "Pedestal":  _mi(pt, "MI_Porter_Pedestal_Shared"),
                    },
                },
                {
                    "id": "unburdened_dockhand",
                    "displayName": "Unburdened Dockhand",
                    "hiddenParts": [],
                    "hiddenProps": ["Basket", "Lantern"],
                    "materials": {
                        "Body":      _mi(pt, "MI_Porter_Body_Shared", "MI_Porter_Eye_Shared"),
                        "Headcloth": _mi(pt, "MI_Skin3_Headcloth"),
                        "Tunic":     _mi(pt, "MI_Skin3_Tunic", "MI_Skin3_Undershirt"),
                        "SashBelt":  _mi(pt, "MI_Skin3_Sash", "MI_Skin3_Strap", "MI_Skin3_Metal_Copper"),
                        "Trousers":  _mi(pt, "MI_Skin3_Trousers"),
                        "LegWraps":  _mi(pt, "MI_Skin3_LegWraps"),
                        "Shoes":     _mi(pt, "MI_Skin3_ShoeUpper", "MI_Skin3_ShoeSole"),
                        "Club":      _mi(pt, "MI_Skin3_ClubWood", "MI_Skin3_ClubRope", "MI_Skin3_Metal_Copper"),
                        "Pouch":     _mi(pt, "MI_Skin3_Pouch", "MI_Skin3_Metal_Copper"),
                        "Pedestal":  _mi(pt, "MI_Porter_Pedestal_Shared"),
                    },
                },
            ],
        },
        "Dracula": {
            "enabled": True,
            "bodyMeshPath": f"{dr}/Meshes/SK_Dracula_Body",
            "pedestalMeshPath": f"{dr}/Meshes/SM_Dracula_Pedestal",
            "defaultSkin": "classic",
            "figureTopUU": 182.0,
            "boundsTopUU": 188.0,
            "lungeContactFrame": 8,
            "parts": [
                {"id": "Hair",       "meshPath": f"{dr}/Meshes/SK_Dracula_Hair"},
                {"id": "Cape",       "meshPath": f"{dr}/Meshes/SK_Dracula_Cape"},
                {"id": "Coat",       "meshPath": f"{dr}/Meshes/SK_Dracula_Coat"},
                {"id": "Waistcoat",  "meshPath": f"{dr}/Meshes/SK_Dracula_Waistcoat"},
                {"id": "ShirtCuffs", "meshPath": f"{dr}/Meshes/SK_Dracula_ShirtCuffs"},
                {"id": "Trousers",   "meshPath": f"{dr}/Meshes/SK_Dracula_Trousers"},
                {"id": "Shoes",      "meshPath": f"{dr}/Meshes/SK_Dracula_Shoes"},
                {"id": "Medallion",  "meshPath": f"{dr}/Meshes/SK_Dracula_Acc_Medallion"},
            ],
            "props": [
                {"id": "Goblet", "meshPath": f"{dr}/Meshes/SM_Dracula_Prop_Goblet", "socketName": "Socket_HandL_Goblet"},
                {"id": "Cane",   "meshPath": f"{dr}/Meshes/SM_Dracula_Prop_Cane",   "socketName": "Socket_HandR_Cane"},
            ],
            "clips": _clips(dr, "Anim_Dracula_"),
            "skins": [
                {
                    "id": "classic",
                    "displayName": "Classic Carfax Abbey",
                    "hiddenParts": [],
                    "hiddenProps": ["Goblet", "Cane"],
                    "materials": {
                        "Body":       _mi(dr, "MI_Dracula_Body_Shared", "MI_Dracula_Eye_Shared", "MI_Dracula_Claws_Shared"),
                        "Hair":       _mi(dr, "MI_Dracula_Hair_Shared"),
                        "Cape":       _mi(dr, "MI_Skin1_CapeExt", "MI_Skin1_CapeLin", "MI_Dracula_Gold"),
                        "Coat":       _mi(dr, "MI_Skin1_Coat", "MI_Skin1_CoatLapel"),
                        "Waistcoat":  _mi(dr, "MI_Skin1_Waistcoat"),
                        "ShirtCuffs": _mi(dr, "MI_Skin1_Shirt"),
                        "Trousers":   _mi(dr, "MI_Skin1_Trousers"),
                        "Shoes":      _mi(dr, "MI_Skin1_ShoesUp", "MI_Skin1_ShoesSole", "MI_Dracula_Gold"),
                        "Medallion":  _mi(dr, "MI_Dracula_Gold", "MI_Dracula_Ruby", "MI_Dracula_RibbonCrimson"),
                        "Pedestal":   _mi(dr, "MI_Dracula_Pedestal_Shared"),
                    },
                },
                {
                    "id": "vlad_impaler",
                    "displayName": "Prince of Wallachia",
                    "hiddenParts": [],
                    "hiddenProps": [],
                    "materials": {
                        "Body":       _mi(dr, "MI_Dracula_Body_Shared", "MI_Dracula_Eye_Shared", "MI_Dracula_Claws_Shared"),
                        "Hair":       _mi(dr, "MI_Dracula_Hair_Shared"),
                        "Cape":       _mi(dr, "MI_Skin2_CapeExt", "MI_Skin2_CapeLin", "MI_Dracula_Silver"),
                        "Coat":       _mi(dr, "MI_Skin2_Coat", "MI_Skin2_CoatLapel"),
                        "Waistcoat":  _mi(dr, "MI_Skin2_Waistcoat"),
                        "ShirtCuffs": _mi(dr, "MI_Skin2_Shirt"),
                        "Trousers":   _mi(dr, "MI_Skin2_Trousers"),
                        "Shoes":      _mi(dr, "MI_Skin1_ShoesUp", "MI_Skin1_ShoesSole", "MI_Dracula_Silver"),
                        "Medallion":  _mi(dr, "MI_Dracula_Silver", "MI_Dracula_Ruby", "MI_Dracula_RibbonObsidian"),
                        "Goblet":     _mi(dr, "MI_Dracula_Gold", "MI_Dracula_CrimsonWine"),
                        "Cane":       _mi(dr, "MI_Dracula_Silver", "MI_Dracula_Ebony"),
                        "Pedestal":   _mi(dr, "MI_Dracula_Pedestal_Shared"),
                    },
                },
                {
                    "id": "nocturne_aristocrat",
                    "displayName": "Castle Nocturne",
                    "hiddenParts": ["Cape"],
                    "hiddenProps": ["Cane"],
                    "materials": {
                        "Body":       _mi(dr, "MI_Dracula_Body_Shared", "MI_Dracula_Eye_Shared", "MI_Dracula_Claws_Shared"),
                        "Hair":       _mi(dr, "MI_Dracula_Hair_Shared"),
                        "Coat":       _mi(dr, "MI_Skin3_Coat", "MI_Skin3_CoatLapel"),
                        "Waistcoat":  _mi(dr, "MI_Skin3_Waistcoat"),
                        "ShirtCuffs": _mi(dr, "MI_Skin1_Shirt"),
                        "Trousers":   _mi(dr, "MI_Skin3_Trousers"),
                        "Shoes":      _mi(dr, "MI_Skin1_ShoesUp", "MI_Skin1_ShoesSole", "MI_Dracula_Silver"),
                        "Medallion":  _mi(dr, "MI_Dracula_Silver", "MI_Dracula_Ruby", "MI_Dracula_RibbonCrimson"),
                        "Goblet":     _mi(dr, "MI_Dracula_Silver", "MI_Dracula_CrimsonWine"),
                        "Pedestal":   _mi(dr, "MI_Dracula_Pedestal_Shared"),
                    },
                },
            ],
        },
        "RobinHood": {
            "enabled": True,
            "bodyMeshPath": f"{rh}/Meshes/SK_RobinHood_Body",
            "pedestalMeshPath": f"{rh}/Meshes/SM_RobinHood_Pedestal",
            "defaultSkin": "classic",
            "figureTopUU": 180.0,
            "boundsTopUU": 188.0,
            "lungeContactFrame": 8,
            "parts": [
                {"id": "Hair",     "meshPath": f"{rh}/Meshes/SK_RobinHood_Hair"},
                {"id": "Cloak",    "meshPath": f"{rh}/Meshes/SK_RobinHood_Cloak"},
                {"id": "Jerkin",   "meshPath": f"{rh}/Meshes/SK_RobinHood_Jerkin"},
                {"id": "Tunic",    "meshPath": f"{rh}/Meshes/SK_RobinHood_Tunic"},
                {"id": "Bracers",  "meshPath": f"{rh}/Meshes/SK_RobinHood_Bracers"},
                {"id": "Trousers", "meshPath": f"{rh}/Meshes/SK_RobinHood_Trousers"},
                {"id": "Boots",    "meshPath": f"{rh}/Meshes/SK_RobinHood_Boots"},
                {"id": "Hardware", "meshPath": f"{rh}/Meshes/SK_RobinHood_Acc_Hardware"},
                {"id": "Longbow",  "meshPath": f"{rh}/Meshes/SK_RobinHood_Longbow"},
                {"id": "Arrow",    "meshPath": f"{rh}/Meshes/SK_RobinHood_Arrow"},
            ],
            "props": [
                {"id": "Quiver",  "meshPath": f"{rh}/Meshes/SM_RobinHood_Prop_Quiver",  "socketName": "Socket_Back_Quiver"},
            ],
            "clips": _clips(rh, "Anim_RobinHood_"),
            "skins": [
                {
                    "id": "classic",
                    "displayName": "Sherwood Outlaw",
                    "hiddenParts": [],
                    "hiddenProps": [],
                    "materials": {
                        "Body":     _mi(rh, "MI_RobinHood_Body_Shared", "MI_RobinHood_Eye_Shared"),
                        "Hair":     _mi(rh, "MI_RobinHood_Hair_Shared"),
                        "Cloak":    _mi(rh, "MI_Skin1_Cloak", "MI_RobinHood_Brass", "MI_RobinHood_StrapLeather"),
                        "Jerkin":   _mi(rh, "MI_Skin1_Jerkin"),
                        "Tunic":    _mi(rh, "MI_Skin1_Tunic", "MI_Skin1_UnderTunicGreen"),
                        "Bracers":  _mi(rh, "MI_Skin1_Bracers"),
                        "Trousers": _mi(rh, "MI_Skin1_Trousers"),
                        "Boots":    _mi(rh, "MI_Skin1_BootsUp", "MI_Skin1_BootsSole"),
                        "Hardware": _mi(rh, "MI_RobinHood_StrapLeather", "MI_RobinHood_Brass"),
                        "Longbow":  _mi(rh, "MI_RobinHood_YewWood", "MI_RobinHood_GripLeather", "MI_RobinHood_HornNock", "MI_RobinHood_Bowstring"),
                        "Quiver":   _mi(rh, "MI_RobinHood_StrapLeather", "MI_RobinHood_Brass", "MI_RobinHood_ArrowShaft", "MI_RobinHood_FletchRed"),
                        "Arrow":    _mi(rh, "MI_RobinHood_DarkSteel", "MI_RobinHood_ArrowShaft", "MI_RobinHood_FletchRed"),
                        "Pedestal": _mi(rh, "MI_RobinHood_Pedestal_Shared"),
                    },
                },
                {
                    "id": "nottingham_shadow",
                    "displayName": "Midnight Ranger",
                    "hiddenParts": [],
                    "hiddenProps": [],
                    "materials": {
                        "Body":     _mi(rh, "MI_RobinHood_Body_Shared", "MI_RobinHood_Eye_Shared"),
                        "Hair":     _mi(rh, "MI_RobinHood_Hair_Shared"),
                        "Cloak":    _mi(rh, "MI_Skin2_Cloak", "MI_RobinHood_DarkSteel", "MI_RobinHood_StrapDark"),
                        "Jerkin":   _mi(rh, "MI_Skin2_Jerkin"),
                        "Tunic":    _mi(rh, "MI_Skin2_Tunic", "MI_Skin2_UnderTunicSlate"),
                        "Bracers":  _mi(rh, "MI_Skin2_Bracers"),
                        "Trousers": _mi(rh, "MI_Skin2_Trousers"),
                        "Boots":    _mi(rh, "MI_Skin2_BootsUp", "MI_Skin1_BootsSole"),
                        "Hardware": _mi(rh, "MI_RobinHood_StrapDark", "MI_RobinHood_DarkSteel"),
                        "Longbow":  _mi(rh, "MI_RobinHood_AshWood", "MI_RobinHood_StrapDark", "MI_RobinHood_HornNock", "MI_RobinHood_Bowstring"),
                        "Quiver":   _mi(rh, "MI_RobinHood_StrapDark", "MI_RobinHood_DarkSteel", "MI_RobinHood_ArrowShaft", "MI_RobinHood_FletchCream"),
                        "Arrow":    _mi(rh, "MI_RobinHood_DarkSteel", "MI_RobinHood_ArrowShaft", "MI_RobinHood_FletchCream"),
                        "Pedestal": _mi(rh, "MI_RobinHood_Pedestal_Shared"),
                    },
                },
                {
                    "id": "locksley_archer",
                    "displayName": "Locksley Woodsman",
                    "hiddenParts": ["Cloak"],
                    "hiddenProps": [],
                    "materials": {
                        "Body":     _mi(rh, "MI_RobinHood_Body_Shared", "MI_RobinHood_Eye_Shared"),
                        "Hair":     _mi(rh, "MI_RobinHood_Hair_Shared"),
                        "Jerkin":   _mi(rh, "MI_Skin3_Jerkin"),
                        "Tunic":    _mi(rh, "MI_Skin1_Tunic", "MI_Skin3_UnderTunicLinen"),
                        "Bracers":  _mi(rh, "MI_Skin1_Bracers"),
                        "Trousers": _mi(rh, "MI_Skin3_Trousers"),
                        "Boots":    _mi(rh, "MI_Skin1_BootsUp", "MI_Skin1_BootsSole"),
                        "Hardware": _mi(rh, "MI_RobinHood_StrapLeather", "MI_RobinHood_Brass"),
                        "Longbow":  _mi(rh, "MI_RobinHood_YewWood", "MI_RobinHood_GripLeather", "MI_RobinHood_HornNock", "MI_RobinHood_Bowstring"),
                        "Quiver":   _mi(rh, "MI_RobinHood_StrapLeather", "MI_RobinHood_Brass", "MI_RobinHood_ArrowShaft", "MI_RobinHood_FletchRed"),
                        "Arrow":    _mi(rh, "MI_RobinHood_DarkSteel", "MI_RobinHood_ArrowShaft", "MI_RobinHood_FletchRed"),
                        "Pedestal": _mi(rh, "MI_RobinHood_Pedestal_Shared"),
                    },
                },
            ],
        },
    }


def validate_paths(specs):
    missing = []
    checked = 0

    def check(ue_path):
        nonlocal checked
        checked += 1
        assert ue_path.startswith("/Game/"), f"Bad UE path: {ue_path}"
        rel = ue_path[len("/Game/"):] + ".uasset"
        fp = CONTENT / rel
        if not fp.is_file():
            missing.append(ue_path)

    for key, mod in specs.items():
        check(mod["bodyMeshPath"])
        if mod.get("pedestalMeshPath"):
            check(mod["pedestalMeshPath"])
        for p in mod["parts"]:
            check(p["meshPath"])
        for p in mod["props"]:
            check(p["meshPath"])
        for cp in mod["clips"].values():
            check(cp)
        for s in mod["skins"]:
            for mats in s["materials"].values():
                for m in mats:
                    check(m)
    if missing:
        raise SystemExit(f"MISSING {len(missing)} .uasset files:\n" + "\n".join(missing))
    print(f"VERIFIED ALL {checked} /Game/... asset paths exist on disk as .uasset files!")


def main():
    mod_specs = build_modular_specs()
    validate_paths(mod_specs)

    data = json.loads(JSON_PATH.read_text(encoding="utf-8"))
    updated = []
    for fighter in data["fighters"]:
        k = fighter.get("key")
        if k in mod_specs:
            fighter["modular"] = mod_specs[k]
            updated.append(k)
    assert set(updated) == set(mod_specs.keys()), f"Expected {set(mod_specs)}, updated {set(updated)}"
    JSON_PATH.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Updated {JSON_PATH} with modular specs for: {updated}")


if __name__ == "__main__":
    main()
