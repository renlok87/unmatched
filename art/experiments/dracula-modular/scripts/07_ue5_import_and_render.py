#!/usr/bin/env python3
"""Stage 7 (V2): Unreal Engine 5.9 Modular Dracula Import, Native CPD 12/13/14, LOD0-Lock,
Board-Calibrated Dry Wool PBR, 3 Curated Gothic Skins & Clean Solo/Macro Lumen Verification!
"""
import json
import sys
import traceback
from pathlib import Path

import unreal as u

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parents[3]
COMMON_DIR = REPO_ROOT / ".agents" / "skills" / "character-model-polish" / "scripts"
sys.path.insert(0, str(COMMON_DIR))

import modular_common_ue5 as mcu

EXP_ROOT = REPO_ROOT / "art" / "experiments" / "dracula-modular"
FBX_DIR = EXP_ROOT / "export" / "fbx"
BAKED_DIR = EXP_ROOT / "textures" / "baked"
FABRIC_DIR = EXP_ROOT / "textures" / "fabrics"
UE_RENDER_DIR = EXP_ROOT / "renders" / "ue5"
AUDIT_PATH = EXP_ROOT / "work" / "ue5_import_audit.json"

UE_ROOT = "/Game/Experiments/DraculaModular"
UE_MESHES = f"{UE_ROOT}/Meshes"
UE_ANIMS = f"{UE_ROOT}/Animations"
UE_TEX_BAKED = f"{UE_ROOT}/Textures/Baked"
UE_TEX_FABRICS = f"{UE_ROOT}/Textures/Fabrics"
UE_MATS = f"{UE_ROOT}/Materials"
UE_MIS = f"{UE_ROOT}/Materials/Skins"
UE_LEVEL = f"{UE_ROOT}/L_DraculaModularShowcase"

EAL = u.EditorAssetLibrary
TAG = "DRACULA_UE5_V2"


def import_all_textures():
    tex = {}
    tex["White"] = mcu.make_flat_texture(EXP_ROOT / "work", UE_TEX_FABRICS, "T_Default_White", (255, 255, 255, 255), "BC")
    tex["Black"] = mcu.make_flat_texture(EXP_ROOT / "work", UE_TEX_FABRICS, "T_Default_Black", (0, 0, 0, 255), "LINEAR")
    tex["FlatNormal"] = mcu.make_flat_texture(EXP_ROOT / "work", UE_TEX_FABRICS, "T_Default_FlatNormal", (128, 128, 255, 255), "NORMAL_DX")
    tex["MidGray"] = mcu.make_flat_texture(EXP_ROOT / "work", UE_TEX_FABRICS, "T_Default_MidGray", (128, 128, 128, 255), "LINEAR")

    for mod in ("Body", "Hair", "Cape", "Coat", "Waistcoat", "ShirtCuffs", "Trousers", "Shoes"):
        tex[f"{mod}_N"] = mcu.import_texture(BAKED_DIR / f"T_{mod}_Normal_DX.png", UE_TEX_BAKED, f"T_{mod}_Normal_DX", "NORMAL_DX")
        tex[f"{mod}_AO"] = mcu.import_texture(BAKED_DIR / f"T_{mod}_AO.png", UE_TEX_BAKED, f"T_{mod}_AO", "LINEAR")
        tex[f"{mod}_Cav"] = mcu.import_texture(BAKED_DIR / f"T_{mod}_Cavity.png", UE_TEX_BAKED, f"T_{mod}_Cavity", "LINEAR")
    tex["Body_BC"] = mcu.import_texture(BAKED_DIR / "T_Body_BaseColor.png", UE_TEX_BAKED, "T_Body_BaseColor", "BC")
    tex["Body_R"] = mcu.import_texture(BAKED_DIR / "T_Body_Roughness.png", UE_TEX_BAKED, "T_Body_Roughness", "LINEAR")
    tex["Eye_Iris_BC"] = mcu.import_texture(BAKED_DIR / "T_Eye_Iris_BC.png", UE_TEX_BAKED, "T_Eye_Iris_BC", "BC")
    if (BAKED_DIR / "T_Cape_LiningMask.png").is_file():
        tex["Cape_LiningMask"] = mcu.import_texture(BAKED_DIR / "T_Cape_LiningMask.png", UE_TEX_BAKED, "T_Cape_LiningMask", "LINEAR")

    for k, fname, kind in (
        ("MeltonWool_B", "T_Fabric_MeltonWool_B.png", "BC"),
        ("MeltonWool_N", "T_Fabric_MeltonWool_N.png", "NORMAL_GL"),
        ("MeltonWool_R", "T_Fabric_MeltonWool_R.png", "LINEAR"),
        ("WoolTwill_N",  "T_Fabric_WoolTwill_N.png",  "NORMAL_GL"),
        ("WoolTwill_R",  "T_Fabric_WoolTwill_R.png",  "LINEAR"),
        ("Pinstripe_B",  "T_Fabric_Pinstripe_B.png",  "BC"),
        ("Velvet_N",     "T_Fabric_Velvet_N.png",     "NORMAL_GL"),
        ("Velvet_R",     "T_Fabric_Velvet_R.png",     "LINEAR"),
        ("Brocade_B",    "T_Fabric_Brocade_B.png",    "BC"),
        ("Brocade_N",    "T_Fabric_Brocade_N.png",    "NORMAL_GL"),
        ("Brocade_R",    "T_Fabric_Brocade_R.png",    "LINEAR"),
        ("Linen_N",      "T_Fabric_Linen_N.png",      "NORMAL_GL"),
        ("Linen_R",      "T_Fabric_Linen_R.png",      "LINEAR"),
        ("Leather_N",    "T_Leather_Pebble_N.png",    "NORMAL_GL"),
        ("Leather_R",    "T_Leather_Pebble_R.png",    "LINEAR"),
        ("WoodGrain_N",  "T_Wood_Grain_N.png",        "NORMAL_GL"),
        ("SkinPore_N",   "T_Skin_MicroPore_N.png",    "NORMAL_GL"),
    ):
        p = FABRIC_DIR / fname
        if p.is_file():
            tex[k] = mcu.import_texture(p, UE_TEX_FABRICS, Path(fname).stem, kind)
    mcu.log(TAG, f"Imported {len(tex)} textures (all never_stream=True)")
    return tex


def import_all_meshes_and_anims():
    mcu.purge_old_mesh_and_anim_assets(UE_MESHES, UE_ANIMS)

    body_sk = mcu.import_fbx(FBX_DIR / "SK_Dracula_Body.fbx", UE_MESHES, "SK_Dracula_Body", "skeletal", create_phys=True)
    mcu.ensure_lod0_lock(body_sk)
    shared_skel = body_sk.get_editor_property("skeleton")

    sk_meshes = {"Body": body_sk}
    for key, fname in (
        ("Hair",       "SK_Dracula_Hair"),
        ("Cape",       "SK_Dracula_Cape"),
        ("Coat",       "SK_Dracula_Coat"),
        ("Waistcoat",  "SK_Dracula_Waistcoat"),
        ("ShirtCuffs", "SK_Dracula_ShirtCuffs"),
        ("Trousers",   "SK_Dracula_Trousers"),
        ("Shoes",      "SK_Dracula_Shoes"),
        ("Medallion",  "SK_Dracula_Acc_Medallion"),
    ):
        sk = mcu.import_fbx(FBX_DIR / f"{fname}.fbx", UE_MESHES, fname, "skeletal", skeleton=shared_skel, create_phys=False)
        mcu.ensure_lod0_lock(sk)
        sk_meshes[key] = sk

    sm_meshes = {}
    for sm_name in ("SM_Dracula_Prop_Goblet", "SM_Dracula_Prop_Cane", "SM_Dracula_Pedestal"):
        sm_meshes[sm_name] = mcu.import_fbx(FBX_DIR / f"{sm_name}.fbx", UE_MESHES, sm_name, "static")

    anims = {}
    for aname in (
        "Anim_Dracula_Idle", "Anim_Dracula_Idle_Props", "Anim_Dracula_Idle_Goblet", "Anim_Dracula_WalkCycle",
        "Anim_Dracula_LungeAttack", "Anim_Dracula_HitReact", "Anim_Dracula_DefenseBlock",
        "Anim_Dracula_DeathSettle", "Anim_Dracula_Victory",
    ):
        p = FBX_DIR / f"{aname}.fbx"
        if p.is_file():
            anims[aname] = mcu.import_fbx(p, UE_ANIMS, aname, "anim", skeleton=shared_skel)

    mcu.log(TAG, f"Imported {len(sk_meshes)} LOD0-locked SKs, {len(sm_meshes)} SMs, {len(anims)} Anims")
    return sk_meshes, sm_meshes, anims


def build_skins(masters, tex):
    def fab_mi(name, mod, col, sheen, fab_n, fab_r, pat=None, pat_s=0.0, tile=2.4, rmin=0.88, rmax=0.98, spec=0.06, ao_s=0.86, cav_s=0.78, bn_s=0.95, dn_s=1.00, sheen_w=0.16, patina_s=0.0, edge_col=(1.0, 1.0, 1.0), use_baked=True):
        vecs = {"BaseColorTint": (*col, 1.0), "SheenTint": (*sheen, 1.0), "EdgeWearTint": (*edge_col, 1.0)}
        scls = {"TileScale": tile, "PatternStrength": pat_s, "RoughMin": rmin, "RoughMax": rmax, "Specular": spec,
                "AOStrength": ao_s if use_baked else 0.0, "CavityStrength": cav_s if use_baked else 0.0,
                "BakedNormalStrength": bn_s if use_baked else 0.0, "DetailNormalStrength": dn_s,
                "SheenWeight": sheen_w, "LiningMaskStrength": 0.0, "PatinaStrength": patina_s}
        texs = {"BakedAO": tex[f"{mod}_AO"] if use_baked else tex["White"],
                "BakedCavity": tex[f"{mod}_Cav"] if use_baked else tex["White"],
                "BakedNormal": tex[f"{mod}_N"] if use_baked else tex["FlatNormal"],
                "FabricNormal": tex[fab_n], "FabricRough": tex[fab_r], "PatternMask": tex[pat] if pat else tex["White"],
                "LiningMask": tex["Black"]}
        return mcu.make_mi(UE_MIS, name, masters["Fabric"], vectors=vecs, scalars=scls, textures=texs)

    # V34 Realistic aristocratic skin micro-pore roughness & natural shading (kills waxy porcelain look in 02/06 & board highlight washout in dracula_Idle P1-D1/P1-B1!)
    mi_body = mcu.make_mi(UE_MIS, "MI_Dracula_Body_Shared", masters["Skin"], scalars={"PoreStrength": 0.72, "RoughnessMin": 0.44, "RoughnessMax": 0.68, "AOStrength": 0.90, "CavityStrength": 0.72})
    mi_eye = mcu.make_mi(UE_MIS, "MI_Dracula_Eye_Shared", masters["Eye"])
    # Natural satin-keratin gothic vampire claws (Body Slot 2 — kills toy vinyl gloss!)
    mi_claws = mcu.make_mi(UE_MIS, "MI_Dracula_Claws_Shared", masters["Simple"], vectors={"BaseColorTint": (0.026, 0.022, 0.028, 1.0)}, scalars={"Roughness": 0.32, "Metallic": 0.04})
    # V24 Sleek natural Victorian slicked hair (matte-satin Roughness=0.56, Specular=0.22 -> kills shiny grooved black plastic in 02/03!)
    mi_hair = mcu.make_mi(
        UE_MIS, "MI_Dracula_Hair_Shared", masters["Hair"],
        vectors={"RootColor": (0.012, 0.013, 0.020, 1.0), "TipColor": (0.056, 0.060, 0.078, 1.0)},
        scalars={"Roughness": 0.56, "Specular": 0.22, "HairNormalBoost": 1.15, "TempleSilverStrength": 0.0},
        textures={"BakedAO": tex["Hair_AO"], "BakedCavity": tex["Hair_Cav"], "BakedNormal": tex["Hair_N"]},
    )
    # Sherlock-matched matte charcoal stone display pedestal!
    mi_ped = mcu.make_mi(UE_MIS, "MI_Dracula_Pedestal_Shared", masters["Simple"], vectors={"BaseColorTint": (0.048, 0.048, 0.052, 1.0)}, scalars={"Roughness": 0.82, "Metallic": 0.05})

    # Shared Hardware / Gems / Props (V13 patinated antique silver & deep faceted garnet ruby -> ZERO cheap plastic/chrome!)
    mi_gold = mcu.make_mi(UE_MIS, "MI_Dracula_Gold", masters["Metal"], vectors={"MetalColor": (0.76, 0.56, 0.20, 1.0)}, scalars={"Roughness": 0.28})
    mi_shoe_brass = mcu.make_mi(UE_MIS, "MI_Dracula_ShoeBrass", masters["Metal"], vectors={"MetalColor": (0.34, 0.26, 0.13, 1.0)}, scalars={"Roughness": 0.54})
    mi_silver = mcu.make_mi(UE_MIS, "MI_Dracula_Silver", masters["Metal"], vectors={"MetalColor": (0.62, 0.64, 0.68, 1.0)}, scalars={"Roughness": 0.34})
    mi_ruby = mcu.make_mi(UE_MIS, "MI_Dracula_Ruby", masters["Simple"], vectors={"BaseColorTint": (0.24, 0.006, 0.012, 1.0), "EmissiveTint": (0.14, 0.004, 0.008, 1.0)}, scalars={"Roughness": 0.07, "Metallic": 0.16})
    mi_ribbon = mcu.make_mi(UE_MIS, "MI_Dracula_RibbonCrimson", masters["Simple"], vectors={"BaseColorTint": (0.18, 0.010, 0.015, 1.0)}, scalars={"Roughness": 0.58})
    mi_ribbon_dark = mcu.make_mi(UE_MIS, "MI_Dracula_RibbonObsidian", masters["Simple"], vectors={"BaseColorTint": (0.045, 0.040, 0.052, 1.0)}, scalars={"Roughness": 0.56})
    mi_wine = mcu.make_mi(UE_MIS, "MI_Dracula_CrimsonWine", masters["Simple"], vectors={"BaseColorTint": (0.20, 0.003, 0.006, 1.0), "EmissiveTint": (0.04, 0.001, 0.002, 1.0)}, scalars={"Roughness": 0.03, "Metallic": 0.12})
    mi_ebony = mcu.make_mi(UE_MIS, "MI_Dracula_Ebony", masters["Wood"], vectors={"BaseColorTint": (0.036, 0.030, 0.032, 1.0)}, scalars={"Roughness": 0.28, "TileScale": 3.0, "DetailNormalStrength": 0.28}, textures={"DetailNormal": tex["WoodGrain_N"]})

    wool_n = "MeltonWool_N" if "MeltonWool_N" in tex else "WoolTwill_N"
    wool_r = "MeltonWool_R" if "MeltonWool_R" in tex else "WoolTwill_R"
    wool_b = "MeltonWool_B" if "MeltonWool_B" in tex else None

    # SKIN 1: Classic Carfax Abbey (V22 PURE 3-SLOT OPERA CAPE [Outer Velvet, Inner Crimson Silk, Gold Clasps] + DR. JEKYLL VICTORIAN PATINA -> 0% BLEED, 100% 6-HERO PARITY!)
    s1 = {
        "id": "classic",
        "hidden_parts": [],
        "props": [],
        "materials": {
            "Body":       [mi_body, mi_eye, mi_claws],
            "Hair":       [mi_hair],
            "Cape":       [
                # V38 Tailored Midnight-Charcoal Baroque Velvet w/ rich fold breakup & edge sheen (matches Sherlock & Dr. Jekyll -> KILLS crushed pitch-black silhouettes P1-1!)
                fab_mi("MI_Skin1_CapeExt", "Cape", (0.046, 0.044, 0.058), (0.195, 0.188, 0.238), "Velvet_N", "Velvet_R", wool_b, 0.60, tile=5.4, rmin=0.60, rmax=0.84, spec=0.18, ao_s=0.90, cav_s=1.35, bn_s=2.25, dn_s=1.78, sheen_w=0.38, patina_s=0.58, edge_col=(0.210, 0.200, 0.248)),
                # Luminous deep gothic crimson satin lining
                fab_mi("MI_Skin1_CapeLin", "Cape", (0.145, 0.008, 0.012), (0.340, 0.022, 0.028), "Velvet_N", "Velvet_R", "Brocade_B", 0.36, tile=4.2, rmin=0.38, rmax=0.58, spec=0.22, ao_s=0.86, cav_s=0.86, bn_s=1.28, dn_s=0.95, sheen_w=0.44, patina_s=0.56, edge_col=(0.300, 0.020, 0.026)),
                mi_gold,
            ],
            "Coat":       [
                fab_mi("MI_Skin1_Coat", "Coat", (0.050, 0.048, 0.064), (0.215, 0.208, 0.262), wool_n, wool_r, wool_b, 0.72, tile=7.2, rmin=0.58, rmax=0.86, spec=0.20, ao_s=0.90, cav_s=1.45, bn_s=2.35, dn_s=2.25, sheen_w=0.40, patina_s=0.82, edge_col=(0.235, 0.225, 0.275)),
                # V38 Clean Planar-UV Embroidered Baroque Peak Lapels (use_baked=False -> ZERO foreign Coat UV-island white seam line or pattern smudge in 02/07 P1-3!)
                fab_mi("MI_Skin1_CoatLapel", "Coat", (0.068, 0.065, 0.084), (0.290, 0.280, 0.350), "Brocade_N", "Brocade_R", "Brocade_B", 0.98, tile=3.6, rmin=0.34, rmax=0.58, spec=0.32, dn_s=1.70, sheen_w=0.46, patina_s=0.40, edge_col=(0.30, 0.29, 0.36), use_baked=False),
            ],
            "Waistcoat":  [fab_mi("MI_Skin1_Waistcoat", "Waistcoat", (0.128, 0.122, 0.152), (0.34, 0.33, 0.40), "Brocade_N", "Brocade_R", "Brocade_B", 0.96, tile=3.2, rmin=0.36, rmax=0.64, spec=0.30, ao_s=0.72, cav_s=0.84, bn_s=1.28, dn_s=1.55, sheen_w=0.52, patina_s=0.52, edge_col=(0.30, 0.29, 0.36))],
            "ShirtCuffs": [fab_mi("MI_Skin1_Shirt", "ShirtCuffs", (0.64, 0.59, 0.52), (0.78, 0.73, 0.66), "Linen_N", "Linen_R", wool_b, 0.36, tile=18.0, rmin=0.74, rmax=0.92, spec=0.07, ao_s=0.84, cav_s=0.92, bn_s=1.45, dn_s=2.05, patina_s=0.52, edge_col=(0.78, 0.73, 0.66))],
            "Trousers":   [fab_mi("MI_Skin1_Trousers", "Trousers", (0.108, 0.104, 0.126), (0.255, 0.248, 0.295), "WoolTwill_N", "WoolTwill_R", wool_b, 0.78, tile=7.6, rmin=0.82, rmax=0.95, spec=0.06, ao_s=0.86, cav_s=1.22, bn_s=1.70, dn_s=2.15, sheen_w=0.22, patina_s=0.88, edge_col=(0.235, 0.228, 0.270))],
            "Shoes":      [
                fab_mi("MI_Skin1_ShoesUp", "Shoes", (0.032, 0.030, 0.035), (0.085, 0.082, 0.095), "Leather_N", "Leather_R", tile=6.0, rmin=0.32, rmax=0.52, spec=0.32, sheen_w=0.04, dn_s=0.58, patina_s=0.52, edge_col=(0.095, 0.090, 0.105)),
                fab_mi("MI_Skin1_ShoesSole", "Shoes", (0.024, 0.022, 0.020), (0.05, 0.04, 0.04), "Leather_N", "Leather_R", tile=5.0, rmin=0.72, rmax=0.86, spec=0.14, sheen_w=0.02, dn_s=0.45),
                mi_shoe_brass,
            ],
            "Medallion":  [mi_gold, mi_ruby, mi_ribbon],
        },
    }

    # SKIN 2: Prince of Wallachia (Deep Burgundy Velvet Cape + Obsidian Silk Lining + Smoked Plum Coat + Crimson Damask Waistcoat!)
    s2 = {
        "id": "vlad_impaler",
        "hidden_parts": [],
        "props": [
            ("Goblet", "SM_Dracula_Prop_Goblet", "Socket_HandL_Goblet"),
            ("Cane",   "SM_Dracula_Prop_Cane",   "Socket_HandR_Cane"),
        ],
        "materials": {
            "Body":       [mi_body, mi_eye, mi_claws],
            "Hair":       [mi_hair],
            "Cape":       [
                fab_mi("MI_Skin2_CapeExt", "Cape", (0.16, 0.016, 0.025), (0.36, 0.056, 0.076), "Velvet_N", "Velvet_R", wool_b, 0.42, tile=4.2, rmin=0.66, rmax=0.86, spec=0.14, ao_s=0.80, cav_s=0.86, bn_s=1.35, dn_s=1.22, sheen_w=0.46, patina_s=0.58, edge_col=(0.30, 0.042, 0.056)),
                fab_mi("MI_Skin2_CapeLin", "Cape", (0.052, 0.046, 0.068), (0.16, 0.145, 0.20), "Brocade_N", "Brocade_R", "Brocade_B", 0.36, tile=4.2, rmin=0.42, rmax=0.62, spec=0.22, ao_s=0.70, cav_s=0.68, bn_s=1.12, dn_s=0.90, sheen_w=0.40, patina_s=0.40, edge_col=(0.14, 0.13, 0.18)),
                mi_silver,
            ],
            "Coat":       [
                fab_mi("MI_Skin2_Coat", "Coat", (0.062, 0.052, 0.082), (0.195, 0.175, 0.235), "Velvet_N", "Velvet_R", wool_b, 0.52, tile=4.8, rmin=0.62, rmax=0.84, spec=0.18, ao_s=0.82, cav_s=1.08, bn_s=1.80, dn_s=1.45, sheen_w=0.36, patina_s=0.52, edge_col=(0.20, 0.18, 0.24)),
                fab_mi("MI_Skin2_CoatLapel", "Coat", (0.145, 0.020, 0.030), (0.345, 0.066, 0.086), "Brocade_N", "Brocade_R", "Brocade_B", 0.96, tile=3.6, rmin=0.36, rmax=0.62, spec=0.28, dn_s=1.62, sheen_w=0.46, patina_s=0.40, edge_col=(0.32, 0.056, 0.074), use_baked=False),
            ],
            "Waistcoat":  [fab_mi("MI_Skin2_Waistcoat", "Waistcoat", (0.19, 0.022, 0.030), (0.40, 0.076, 0.094), "Brocade_N", "Brocade_R", "Brocade_B", 0.92, tile=3.2, rmin=0.38, rmax=0.64, spec=0.26, ao_s=0.62, cav_s=0.72, bn_s=1.22, dn_s=1.48, sheen_w=0.46, patina_s=0.46, edge_col=(0.36, 0.064, 0.082))],
            "ShirtCuffs": [fab_mi("MI_Skin2_Shirt", "ShirtCuffs", (0.65, 0.60, 0.53), (0.79, 0.74, 0.67), "Linen_N", "Linen_R", wool_b, 0.24, tile=14.0, rmin=0.72, rmax=0.88, spec=0.08, ao_s=0.78, cav_s=0.82, bn_s=1.38, dn_s=1.45, patina_s=0.42, edge_col=(0.78, 0.74, 0.68))],
            "Trousers":   [fab_mi("MI_Skin2_Trousers", "Trousers", (0.078, 0.072, 0.092), (0.180, 0.172, 0.205), "WoolTwill_N", "WoolTwill_R", "Pinstripe_B", 0.44, tile=3.2, rmin=0.80, rmax=0.93, spec=0.10, ao_s=0.74, cav_s=0.74, patina_s=0.48, edge_col=(0.15, 0.145, 0.18))],
            "Shoes":      [s1["materials"]["Shoes"][0], s1["materials"]["Shoes"][1], mi_silver],
            "Medallion":  [mi_silver, mi_ruby, mi_ribbon_dark],
            "Goblet":     [mi_gold, mi_wine],
            "Cane":       [mi_silver, mi_ebony],
        },
    }

    # SKIN 3: Castle Nocturne (CAPELESS 360° Savile Row Midnight-Navy Tailcoat + Silver Ogee Damask + Crimson Chalice!)
    s3 = {
        "id": "nocturne_aristocrat",
        "hidden_parts": ["Cape"],
        "props": [
            ("Goblet", "SM_Dracula_Prop_Goblet", "Socket_HandL_Goblet"),
        ],
        "materials": {
            "Body":       [mi_body, mi_eye, mi_claws],
            "Hair":       [mi_hair],
            "Coat":       [
                fab_mi("MI_Skin3_Coat", "Coat", (0.045, 0.058, 0.092), (0.140, 0.175, 0.245), wool_n, wool_r, "Pinstripe_B", 0.44, tile=3.6, rmin=0.82, rmax=0.95, spec=0.06, ao_s=0.84, cav_s=0.90, dn_s=1.48, sheen_w=0.22),
                fab_mi("MI_Skin3_CoatLapel", "Coat", (0.120, 0.135, 0.185), (0.285, 0.310, 0.385), "Brocade_N", "Brocade_R", "Brocade_B", 0.92, tile=3.6, rmin=0.42, rmax=0.66, spec=0.24, dn_s=1.48, sheen_w=0.40, use_baked=False),
            ],
            "Waistcoat":  [fab_mi("MI_Skin3_Waistcoat", "Waistcoat", (0.20, 0.21, 0.25), (0.36, 0.38, 0.43), "Brocade_N", "Brocade_R", "Brocade_B", 0.42, tile=3.6, rmin=0.58, rmax=0.76, spec=0.16, ao_s=0.70, cav_s=0.68, dn_s=0.92, sheen_w=0.34)],
            "ShirtCuffs": [s1["materials"]["ShirtCuffs"][0]],
            "Trousers":   [fab_mi("MI_Skin3_Trousers", "Trousers", (0.102, 0.110, 0.132), (0.20, 0.22, 0.26), "WoolTwill_N", "WoolTwill_R", wool_b, 0.42, tile=3.6, rmin=0.86, rmax=0.96, spec=0.05, dn_s=1.40)],
            "Shoes":      [s1["materials"]["Shoes"][0], s1["materials"]["Shoes"][1], mi_silver],
            "Medallion":  [mi_silver, mi_ruby, mi_ribbon],
            "Goblet":     [mi_silver, mi_wine],
        },
    }
    return s1, s2, s3, mi_ped


def main():
    tex = import_all_textures()
    sk_meshes, sm_meshes, anims = import_all_meshes_and_anims()
    fwd_yaw, sock_rep = mcu.install_real_skeletal_mesh_sockets(
        sk_meshes["Body"], sm_meshes, FBX_DIR / "sockets_ue5.json",
        compass_prop_name="SM_Dracula_Prop_Cane", compass_expect="front_ctr",
    )
    masters = mcu.build_v2_master_materials(UE_MATS, tex, skin_sss=(0.08, 0.028, 0.036), eye_emissive=0.046)
    s1, s2, s3, mi_ped = build_skins(masters, tex)

    # Bind default Skin 1 MIs onto base .uasset meshes + attach US08ContactAnimNotify at frame 8 on LungeAttack!
    for key, sk in sk_meshes.items():
        if key in s1["materials"]:
            mcu.bind_base_mesh_materials(sk, s1["materials"][key])
    mcu.bind_base_mesh_materials(sm_meshes["SM_Dracula_Prop_Goblet"], s2["materials"]["Goblet"])
    mcu.bind_base_mesh_materials(sm_meshes["SM_Dracula_Prop_Cane"], s2["materials"]["Cane"])
    mcu.bind_base_mesh_materials(sm_meshes["SM_Dracula_Pedestal"], [mi_ped])
    if "Anim_Dracula_LungeAttack" in anims:
        mcu.attach_s08_contact_notify(anims["Anim_Dracula_LungeAttack"], frame=8, fps=24.0)

    # Create fresh isolated showcase level with HARD world-name assert!
    level_sub = u.get_editor_subsystem(u.LevelEditorSubsystem)
    if EAL.does_asset_exist(UE_LEVEL):
        EAL.delete_asset(UE_LEVEL)
    level_sub.new_level(UE_LEVEL)
    world = u.EditorLevelLibrary.get_editor_world()
    if "L_DraculaModularShowcase" not in str(world.get_name()):
        raise RuntimeError(f"SAFETY ABORT: wrong world '{world.get_name()}'!")

    mcu.setup_clean_studio_v2(UE_MATS)

    parts_sk = {k: v for k, v in sk_meshes.items() if k != "Body"}
    ped_sm = sm_meshes["SM_Dracula_Pedestal"]
    anim_idle = anims["Anim_Dracula_Idle"]
    anim_idle_props = anims.get("Anim_Dracula_Idle_Props", anim_idle)
    anim_idle_goblet = anims.get("Anim_Dracula_Idle_Goblet", anim_idle_props)
    anim_walk = anims["Anim_Dracula_WalkCycle"]
    anim_lunge = anims["Anim_Dracula_LungeAttack"]

    # Spawn 6 showcase figures (Skin 2 uses Goblet+Cane; Skin 3 uses Goblet + open aristocratic claw -> ZERO awkward empty fist!)
    rot_f = u.Rotator(pitch=0.0, yaw=0.0, roll=0.0)
    rot_b = u.Rotator(pitch=0.0, yaw=180.0, roll=0.0)
    rot_w = u.Rotator(pitch=0.0, yaw=-28.0, roll=0.0)
    rot_l = u.Rotator(pitch=0.0, yaw=-20.0, roll=0.0)
    a_s1, grp_s1 = mcu.spawn_modular_character("Skin1_Classic",   u.Vector(0,    0, 0), rot_f, sk_meshes["Body"], parts_sk, sm_meshes, s1, anim_idle,        0.50, ped_sm, mi_ped)
    a_s2, grp_s2 = mcu.spawn_modular_character("Skin2_Wallachia", u.Vector(0, -185, 0), rot_f, sk_meshes["Body"], parts_sk, sm_meshes, s2, anim_idle_props,  0.50, ped_sm, mi_ped)
    _, grp_s3 = mcu.spawn_modular_character("Skin3_Nocturne",  u.Vector(0,  185, 0), rot_f, sk_meshes["Body"], parts_sk, sm_meshes, s3, anim_idle_goblet, 0.50, ped_sm, mi_ped)
    _, grp_bk = mcu.spawn_modular_character("Back360_Nocturne",u.Vector(0,  380, 0), rot_b, sk_meshes["Body"], parts_sk, sm_meshes, s3, anim_idle_goblet, 0.50, ped_sm, mi_ped)
    _, grp_wk = mcu.spawn_modular_character("Walk_Classic",    u.Vector(0, -380, 0), rot_w, sk_meshes["Body"], parts_sk, sm_meshes, s1, anim_walk,       0.35, ped_sm, mi_ped)
    _, grp_lg = mcu.spawn_modular_character("Lunge_Wallachia", u.Vector(0, -560, 0), rot_l, sk_meshes["Body"], parts_sk, sm_meshes, s2, anim_lunge,      0.333, ped_sm, mi_ped)

    level_sub.save_current_level()

    # Query EXACT posed UE5 socket world positions for dead-center hand & prop macro framing!
    p_claw = a_s1.get_socket_location(u.Name("hand_l"))
    p_gob  = a_s2.get_socket_location(u.Name("Socket_HandL_Goblet"))
    p_cane = a_s2.get_socket_location(u.Name("Socket_HandR_Cane"))

    actor_groups = {"s1": grp_s1, "s2": grp_s2, "s3": grp_s3, "bk": grp_bk, "wk": grp_wk, "lg": grp_lg}
    shots = [
        {"name": "01_ue5_three_skins_lineup.png",  "res": (1600, 1000), "loc": (620,    0, 106), "tgt": (0,    0,  94), "fov": 44, "visible_groups": {"s1", "s2", "s3"}},
        {"name": "02_ue5_classic_closeup.png",     "res": (1200, 1200), "loc": (128,    0, 154), "tgt": (0,    0, 152), "fov": 26, "visible_groups": {"s1"}},
        {"name": "03_ue5_capeless_back_360.png",   "res": (1200, 1400), "loc": (285,  380, 102), "tgt": (0,  380,  95), "fov": 36, "visible_groups": {"bk"}},
        {"name": "04_ue5_walk_stride_lumen.png",   "res": (1200, 1400), "loc": (290, -380, 102), "tgt": (0, -380,  94), "fov": 36, "visible_groups": {"wk"}},
        {"name": "05_ue5_classic_full_hero.png",   "res": (1086, 1448), "loc": (315,    0,  96), "tgt": (0,    0,  92), "fov": 35, "visible_groups": {"s1"}},
        {"name": "06_ue5_hand_claws_macro.png",    "res": (1024, 1024), "loc": (p_claw.x + 56, p_claw.y - 62, p_claw.z + 28), "tgt": (p_claw.x + 6, p_claw.y + 4, p_claw.z + 4), "fov": 24, "visible_groups": {"s1"}},
        {"name": "07_ue5_goblet_grip_macro.png",   "res": (1024, 1024), "loc": (p_gob.x  + 78, p_gob.y  - 44, p_gob.z  + 26), "tgt": (p_gob.x,      p_gob.y,  p_gob.z  + 4), "fov": 24, "visible_groups": {"s2"}},
        {"name": "08_ue5_cane_grip_macro.png",     "res": (1024, 1024), "loc": (p_cane.x + 82, p_cane.y + 42, p_cane.z + 14), "tgt": (p_cane.x,     p_cane.y, p_cane.z + 2), "fov": 24, "visible_groups": {"s2"}},
    ]
    audit = {"hero": "Dracula", "fwd_yaw": round(fwd_yaw, 2), "sockets": sock_rep, "anims": sorted(anims.keys())}
    mcu.UE5ShowcaseCaptureV2(world, shots, UE_RENDER_DIR, AUDIT_PATH, audit, actor_groups)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        u.log_error(traceback.format_exc())
        w = u.EditorLevelLibrary.get_editor_world()
        if w:
            u.SystemLibrary.execute_console_command(w, "QUIT_EDITOR")
