#!/usr/bin/env python3
"""Stage 7 (V5.0): Unreal Engine 5.9 Modular Robin Hood Import, LIVE Skeletal Recurve Longbow + Arrow,
Weathered Unbleached Linen + Tattered Woodland Green Under-Tunic (2-Slot Tunic), Embossed Quiver,
Sherlock-Matched Matte Stone Pedestal & Clean Solo/Macro Lumen Verification!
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

EXP_ROOT = REPO_ROOT / "art" / "experiments" / "robin-hood-modular"
FBX_DIR = EXP_ROOT / "export" / "fbx"
BAKED_DIR = EXP_ROOT / "textures" / "baked"
FABRIC_DIR = EXP_ROOT / "textures" / "fabrics"
UE_RENDER_DIR = EXP_ROOT / "renders" / "ue5"
AUDIT_PATH = EXP_ROOT / "work" / "ue5_import_audit.json"

UE_ROOT = "/Game/Experiments/RobinHoodModular"
UE_MESHES = f"{UE_ROOT}/Meshes"
UE_ANIMS = f"{UE_ROOT}/Animations"
UE_TEX_BAKED = f"{UE_ROOT}/Textures/Baked"
UE_TEX_FABRICS = f"{UE_ROOT}/Textures/Fabrics"
UE_MATS = f"{UE_ROOT}/Materials"
UE_MIS = f"{UE_ROOT}/Materials/Skins"
UE_LEVEL = f"{UE_ROOT}/L_RobinHoodModularShowcase"

EAL = u.EditorAssetLibrary
TAG = "ROBINHOOD_UE5_V5"


def import_all_textures():
    tex = {}
    tex["White"] = mcu.make_flat_texture(EXP_ROOT / "work", UE_TEX_FABRICS, "T_Default_White", (255, 255, 255, 255), "BC")
    tex["Black"] = mcu.make_flat_texture(EXP_ROOT / "work", UE_TEX_FABRICS, "T_Default_Black", (0, 0, 0, 255), "LINEAR")
    tex["FlatNormal"] = mcu.make_flat_texture(EXP_ROOT / "work", UE_TEX_FABRICS, "T_Default_FlatNormal", (128, 128, 255, 255), "NORMAL_DX")
    tex["MidGray"] = mcu.make_flat_texture(EXP_ROOT / "work", UE_TEX_FABRICS, "T_Default_MidGray", (128, 128, 128, 255), "LINEAR")

    for mod in ("Body", "Hair", "Cloak", "Jerkin", "Tunic", "Bracers", "Trousers", "Boots"):
        tex[f"{mod}_N"] = mcu.import_texture(BAKED_DIR / f"T_{mod}_Normal_DX.png", UE_TEX_BAKED, f"T_{mod}_Normal_DX", "NORMAL_DX")
        tex[f"{mod}_AO"] = mcu.import_texture(BAKED_DIR / f"T_{mod}_AO.png", UE_TEX_BAKED, f"T_{mod}_AO", "LINEAR")
        tex[f"{mod}_Cav"] = mcu.import_texture(BAKED_DIR / f"T_{mod}_Cavity.png", UE_TEX_BAKED, f"T_{mod}_Cavity", "LINEAR")
    tex["Body_BC"] = mcu.import_texture(BAKED_DIR / "T_Body_BaseColor.png", UE_TEX_BAKED, "T_Body_BaseColor", "BC")
    tex["Body_R"] = mcu.import_texture(BAKED_DIR / "T_Body_Roughness.png", UE_TEX_BAKED, "T_Body_Roughness", "LINEAR")
    tex["Eye_Iris_BC"] = mcu.import_texture(BAKED_DIR / "T_Eye_Iris_BC.png", UE_TEX_BAKED, "T_Eye_Iris_BC", "BC")

    for k, fname, kind in (
        ("MeltonWool_B", "T_Fabric_MeltonWool_B.png", "BC"),
        ("MeltonWool_N", "T_Fabric_MeltonWool_N.png", "NORMAL_GL"),
        ("MeltonWool_R", "T_Fabric_MeltonWool_R.png", "LINEAR"),
        ("WoolTwill_N",  "T_Fabric_WoolTwill_N.png",  "NORMAL_GL"),
        ("WoolTwill_R",  "T_Fabric_WoolTwill_R.png",  "LINEAR"),
        ("Velvet_N",     "T_Fabric_Velvet_N.png",     "NORMAL_GL"),
        ("Velvet_R",     "T_Fabric_Velvet_R.png",     "LINEAR"),
        ("Linen_N",      "T_Fabric_Linen_N.png",      "NORMAL_GL"),
        ("Linen_R",      "T_Fabric_Linen_R.png",      "LINEAR"),
        ("Leather_N",    "T_Leather_Pebble_N.png",    "NORMAL_GL"),
        ("Leather_R",    "T_Leather_Pebble_R.png",    "LINEAR"),
        ("SkinPore_N",   "T_Skin_MicroPore_N.png",    "NORMAL_GL"),
        ("WoodGrain_N",  "T_Wood_Grain_N.png",        "NORMAL_GL"),
    ):
        p = FABRIC_DIR / fname
        if p.is_file():
            tex[k] = mcu.import_texture(p, UE_TEX_FABRICS, Path(fname).stem, kind)
    mcu.log(TAG, f"Imported {len(tex)} textures (all never_stream=True)")
    return tex


def import_all_meshes_and_anims():
    mcu.purge_old_mesh_and_anim_assets(UE_MESHES, UE_ANIMS)

    body_sk = mcu.import_fbx(FBX_DIR / "SK_RobinHood_Body.fbx", UE_MESHES, "SK_RobinHood_Body", "skeletal", create_phys=True)
    mcu.ensure_lod0_lock(body_sk)
    shared_skel = body_sk.get_editor_property("skeleton")

    sk_meshes = {"Body": body_sk}
    for key, fname in (
        ("Hair",     "SK_RobinHood_Hair"),
        ("Cloak",    "SK_RobinHood_Cloak"),
        ("Jerkin",   "SK_RobinHood_Jerkin"),
        ("Tunic",    "SK_RobinHood_Tunic"),
        ("Bracers",  "SK_RobinHood_Bracers"),
        ("Trousers", "SK_RobinHood_Trousers"),
        ("Boots",    "SK_RobinHood_Boots"),
        ("Hardware", "SK_RobinHood_Acc_Hardware"),
        ("Longbow",  "SK_RobinHood_Longbow"),
        ("Arrow",    "SK_RobinHood_Arrow"),
    ):
        sk = mcu.import_fbx(FBX_DIR / f"{fname}.fbx", UE_MESHES, fname, "skeletal", skeleton=shared_skel, create_phys=False)
        mcu.ensure_lod0_lock(sk)
        sk_meshes[key] = sk

    sm_meshes = {}
    for sm_name in ("SM_RobinHood_Prop_Quiver", "SM_RobinHood_Pedestal"):
        sm_meshes[sm_name] = mcu.import_fbx(FBX_DIR / f"{sm_name}.fbx", UE_MESHES, sm_name, "static")

    anims = {}
    for aname in (
        "Anim_RobinHood_Idle", "Anim_RobinHood_WalkCycle", "Anim_RobinHood_LungeAttack",
        "Anim_RobinHood_HitReact", "Anim_RobinHood_DefenseBlock", "Anim_RobinHood_DeathSettle",
        "Anim_RobinHood_Victory",
    ):
        p = FBX_DIR / f"{aname}.fbx"
        if p.is_file():
            anims[aname] = mcu.import_fbx(p, UE_ANIMS, aname, "anim", skeleton=shared_skel)

    mcu.log(TAG, f"Imported {len(sk_meshes)} LOD0-locked SKs (incl. LIVE Skeletal Longbow & Arrow!), {len(sm_meshes)} SMs, {len(anims)} Anims")
    return sk_meshes, sm_meshes, anims


def build_skins(masters, tex):
    def fab_mi(name, mod, col, sheen, fab_n, fab_r, pat=None, pat_s=0.0, tile=2.6, rmin=0.88, rmax=0.98, spec=0.06, ao_s=0.88, cav_s=0.82, bn_s=1.22, dn_s=1.08, sheen_w=0.16, patina_s=0.0, edge_col=(1.0, 1.0, 1.0)):
        return mcu.make_mi(
            UE_MIS, name, masters["Fabric"],
            vectors={"BaseColorTint": (*col, 1.0), "SheenTint": (*sheen, 1.0), "EdgeWearTint": (*edge_col, 1.0)},
            scalars={"TileScale": tile, "PatternStrength": pat_s, "RoughMin": rmin, "RoughMax": rmax, "Specular": spec,
                     "AOStrength": ao_s, "CavityStrength": cav_s, "BakedNormalStrength": bn_s, "DetailNormalStrength": dn_s,
                     "SheenWeight": sheen_w, "PatinaStrength": patina_s},
            textures={"BakedAO": tex[f"{mod}_AO"], "BakedCavity": tex[f"{mod}_Cav"], "BakedNormal": tex[f"{mod}_N"],
                      "FabricNormal": tex[fab_n], "FabricRough": tex[fab_r], "PatternMask": tex[pat] if pat else tex["White"]},
        )

    # V47b Rugged weathered outdoorsman skin + softer natural salt-and-pepper beard + subtle AO (matches robin-hood-front.png!)
    mi_body = mcu.make_mi(UE_MIS, "MI_RobinHood_Body_Shared", masters["Skin"], scalars={"PoreStrength": 0.36, "BakedNormalStrength": 1.24, "RoughnessMin": 0.40, "RoughnessMax": 0.88, "AOStrength": 0.70, "CavityStrength": 0.42})
    mi_eye = mcu.make_mi(UE_MIS, "MI_RobinHood_Eye_Shared", masters["Eye"])
    mi_hair = mcu.make_mi(
        UE_MIS, "MI_RobinHood_Hair_Shared", masters["Hair"],
        vectors={"RootColor": (0.032, 0.020, 0.011, 1.0), "TipColor": (0.125, 0.082, 0.046, 1.0)},
        scalars={"Roughness": 0.54, "Specular": 0.20, "HairNormalBoost": 1.48, "TempleSilverStrength": 0.0},
        textures={"BakedAO": tex["Hair_AO"], "BakedCavity": tex["Hair_Cav"], "BakedNormal": tex["Hair_N"]},
    )
    # Sherlock-matched matte charcoal stone display pedestal!
    mi_ped = mcu.make_mi(UE_MIS, "MI_RobinHood_Pedestal_Shared", masters["Simple"], vectors={"BaseColorTint": (0.048, 0.048, 0.052, 1.0)}, scalars={"Roughness": 0.82, "Metallic": 0.05})

    wood_n = tex.get("WoodGrain_N", tex["FlatNormal"])
    lth_n = tex.get("Leather_N", tex["FlatNormal"])
    # V47b Antique weathered Sherwood bronze-brass (matte-satin aged metal matching robin-hood-front.png brooch & buckles!)
    mi_brass = mcu.make_mi(UE_MIS, "MI_RobinHood_Brass", masters["Metal"], vectors={"MetalColor": (0.42, 0.33, 0.17, 1.0)}, scalars={"Roughness": 0.50})
    mi_steel = mcu.make_mi(UE_MIS, "MI_RobinHood_DarkSteel", masters["Metal"], vectors={"MetalColor": (0.28, 0.30, 0.34, 1.0)}, scalars={"Roughness": 0.34})
    # V49 GOAL-4 RICH WORN SADDLE-CHESTNUT STRAPS/QUIVER (contrasts authentically against warm weathered cognac-tan suede jerkin & dusty sage-olive cloak -> 1:1 robin-hood-front.png!)
    mi_strap_brn = mcu.make_mi(UE_MIS, "MI_RobinHood_StrapLeather", masters["Wood"], vectors={"BaseColorTint": (0.142, 0.072, 0.032, 1.0)}, scalars={"Roughness": 0.56, "TileScale": 24.0, "DetailNormalStrength": 1.65, "GrainContrast": 0.0}, textures={"DetailNormal": lth_n})
    mi_strap_dk = mcu.make_mi(UE_MIS, "MI_RobinHood_StrapDark", masters["Wood"], vectors={"BaseColorTint": (0.068, 0.054, 0.044, 1.0)}, scalars={"Roughness": 0.64, "TileScale": 24.0, "DetailNormalStrength": 1.35, "GrainContrast": 0.0}, textures={"DetailNormal": lth_n})
    # V50b WARM ROASTED HONEY-AMBER OILED ENGLISH YEW BOW + RICH WEATHERED RUSSET-CRIMSON SPLIT FEATHERS (1:1 robin-hood-front.png!)
    mi_yew = mcu.make_mi(UE_MIS, "MI_RobinHood_YewWood", masters["Wood"], vectors={"BaseColorTint": (0.255, 0.128, 0.045, 1.0)}, scalars={"Roughness": 0.42, "TileScale": 3.4, "DetailNormalStrength": 0.52, "GrainContrast": 0.44}, textures={"DetailNormal": wood_n})
    mi_ash = mcu.make_mi(UE_MIS, "MI_RobinHood_AshWood", masters["Wood"], vectors={"BaseColorTint": (0.185, 0.130, 0.080, 1.0)}, scalars={"Roughness": 0.46, "TileScale": 3.2, "DetailNormalStrength": 0.44, "GrainContrast": 0.42}, textures={"DetailNormal": wood_n})
    mi_grip_lth = mcu.make_mi(UE_MIS, "MI_RobinHood_GripLeather", masters["Wood"], vectors={"BaseColorTint": (0.135, 0.064, 0.028, 1.0)}, scalars={"Roughness": 0.58, "TileScale": 38.0, "DetailNormalStrength": 0.34, "GrainContrast": 0.0}, textures={"DetailNormal": lth_n})
    mi_horn = mcu.make_mi(UE_MIS, "MI_RobinHood_HornNock", masters["Simple"], vectors={"BaseColorTint": (0.165, 0.095, 0.044, 1.0)}, scalars={"Roughness": 0.38})
    mi_string = mcu.make_mi(UE_MIS, "MI_RobinHood_Bowstring", masters["Simple"], vectors={"BaseColorTint": (0.60, 0.54, 0.44, 1.0)}, scalars={"Roughness": 0.78})
    mi_shaft = mcu.make_mi(UE_MIS, "MI_RobinHood_ArrowShaft", masters["Wood"], vectors={"BaseColorTint": (0.245, 0.148, 0.068, 1.0)}, scalars={"Roughness": 0.48, "TileScale": 2.8, "DetailNormalStrength": 0.38, "GrainContrast": 0.36}, textures={"DetailNormal": wood_n})
    mi_fletch_red = mcu.make_mi(UE_MIS, "MI_RobinHood_FletchRed", masters["Simple"], vectors={"BaseColorTint": (0.345, 0.082, 0.042, 1.0)}, scalars={"Roughness": 0.86})
    mi_fletch_crm = mcu.make_mi(UE_MIS, "MI_RobinHood_FletchCream", masters["Simple"], vectors={"BaseColorTint": (0.62, 0.56, 0.44, 1.0)}, scalars={"Roughness": 0.86})

    wool_n = "MeltonWool_N" if "MeltonWool_N" in tex else "WoolTwill_N"
    wool_r = "MeltonWool_R" if "MeltonWool_R" in tex else "WoolTwill_R"
    wool_b = "MeltonWool_B" if "MeltonWool_B" in tex else None

    # SKIN 1: Classic Sherwood Outlaw (V22 WETA-GRADE WEATHERED MOSS WOOL + DISTRESSED OILED SADDLE LEATHER PATINA -> 100% Porter / Dr. Jekyll / Sherlock Parity!)
    s1 = {
        "id": "classic",
        "hidden_parts": [],
        "props": [("Quiver", "SM_RobinHood_Prop_Quiver", "Socket_Back_Quiver")],
        "materials": {
            "Body":     [mi_body, mi_eye],
            "Hair":     [mi_hair],
            "Cloak":    [fab_mi("MI_Skin1_Cloak", "Cloak", (0.145, 0.168, 0.098), (0.310, 0.340, 0.215), wool_n, wool_r, wool_b, 0.92, tile=9.6, rmin=0.80, rmax=0.98, spec=0.06, ao_s=0.78, cav_s=1.22, bn_s=1.78, dn_s=2.40, sheen_w=0.44, patina_s=1.18, edge_col=(0.365, 0.390, 0.260)), mi_brass, mi_strap_brn],
            "Jerkin":   [fab_mi("MI_Skin1_Jerkin", "Jerkin", (0.188, 0.108, 0.050), (0.365, 0.242, 0.128), "Leather_N", "Leather_R", wool_b, 0.94, tile=14.5, rmin=0.52, rmax=0.90, spec=0.18, ao_s=0.86, cav_s=1.68, bn_s=2.15, dn_s=3.05, sheen_w=0.10, patina_s=1.35, edge_col=(0.48, 0.335, 0.175))],
            "Tunic":    [
                fab_mi("MI_Skin1_Tunic", "Tunic", (0.315, 0.280, 0.225), (0.46, 0.415, 0.340), "Linen_N", "Linen_R", wool_b, 0.82, tile=12.0, rmin=0.80, rmax=0.98, spec=0.05, ao_s=0.90, cav_s=1.28, bn_s=1.55, dn_s=2.20, patina_s=1.10, edge_col=(0.48, 0.43, 0.36)),
                fab_mi("MI_Skin1_UnderTunicGreen", "Tunic", (0.132, 0.155, 0.092), (0.265, 0.295, 0.195), wool_n, wool_r, wool_b, 0.82, tile=7.8, rmin=0.82, rmax=0.98, spec=0.05, ao_s=0.78, cav_s=1.12, bn_s=1.52, dn_s=1.92, patina_s=1.02, edge_col=(0.315, 0.345, 0.225)),
            ],
            "Bracers":  [fab_mi("MI_Skin1_Bracers", "Bracers", (0.168, 0.090, 0.042), (0.335, 0.205, 0.105), "Leather_N", "Leather_R", wool_b, 0.78, tile=8.8, rmin=0.50, rmax=0.84, spec=0.20, ao_s=0.86, cav_s=1.38, bn_s=1.65, dn_s=1.75, sheen_w=0.06, patina_s=1.08, edge_col=(0.44, 0.275, 0.130))],
            "Trousers": [fab_mi("MI_Skin1_Trousers", "Trousers", (0.148, 0.165, 0.100), (0.275, 0.298, 0.195), "WoolTwill_N", "WoolTwill_R", wool_b, 0.74, tile=6.2, rmin=0.84, rmax=0.96, spec=0.05, ao_s=0.82, cav_s=1.06, bn_s=1.42, dn_s=1.72, patina_s=0.96, edge_col=(0.310, 0.335, 0.220))],
            "Boots":    [
                fab_mi("MI_Skin1_BootsUp", "Boots", (0.198, 0.110, 0.050), (0.380, 0.242, 0.128), "Leather_N", "Leather_R", wool_b, 0.84, tile=8.8, rmin=0.52, rmax=0.86, spec=0.19, ao_s=0.86, cav_s=1.42, bn_s=1.72, dn_s=1.82, sheen_w=0.06, patina_s=1.18, edge_col=(0.50, 0.335, 0.175)),
                fab_mi("MI_Skin1_BootsSole", "Boots", (0.036, 0.026, 0.020), (0.068, 0.054, 0.044), "Leather_N", "Leather_R", tile=5.0, rmin=0.80, rmax=0.92, spec=0.09, dn_s=0.45, sheen_w=0.02),
            ],
            "Hardware": [mi_strap_brn, mi_brass],
            "Longbow":  [mi_yew, mi_grip_lth, mi_horn, mi_string],
            "Quiver":   [mi_strap_brn, mi_brass, mi_shaft, mi_fletch_red],
            "Arrow":    [mi_steel, mi_shaft, mi_fletch_red],
        },
    }

    # SKIN 2: Midnight Ranger (Obsidian-Slate Velvet Cloak + Smoked Charcoal Leather + Forged Steel Hardware -> true material-swap skin!)
    s2 = {
        "id": "nottingham_shadow",
        "hidden_parts": [],
        "props": [("Quiver", "SM_RobinHood_Prop_Quiver", "Socket_Back_Quiver")],
        "materials": {
            "Body":     [mi_body, mi_eye],
            "Hair":     [mi_hair],
            "Cloak":    [fab_mi("MI_Skin2_Cloak", "Cloak", (0.052, 0.072, 0.092), (0.132, 0.175, 0.215), wool_n, wool_r, wool_b, 0.56, tile=6.0, rmin=0.82, rmax=0.96, spec=0.07, ao_s=0.88, cav_s=0.88, bn_s=1.20, dn_s=1.28, sheen_w=0.28, patina_s=0.82, edge_col=(0.155, 0.205, 0.255)), mi_steel, mi_strap_dk],
            "Jerkin":   [fab_mi("MI_Skin2_Jerkin", "Jerkin", (0.094, 0.084, 0.080), (0.19, 0.175, 0.170), "Leather_N", "Leather_R", wool_b, 0.64, tile=10.5, rmin=0.44, rmax=0.76, spec=0.28, ao_s=0.90, cav_s=1.08, bn_s=1.44, dn_s=0.90, sheen_w=0.05, patina_s=0.84, edge_col=(0.25, 0.23, 0.22))],
            "Tunic":    [
                fab_mi("MI_Skin2_Tunic", "Tunic", (0.29, 0.29, 0.28), (0.40, 0.40, 0.39), "Linen_N", "Linen_R", wool_b, 0.24, tile=4.2, rmin=0.86, rmax=0.96, spec=0.05),
                fab_mi("MI_Skin2_UnderTunicSlate", "Tunic", (0.088, 0.128, 0.126), (0.17, 0.23, 0.23), wool_n, wool_r, wool_b, 0.34, tile=3.0, rmin=0.88, rmax=0.98, spec=0.06),
            ],
            "Bracers":  [fab_mi("MI_Skin2_Bracers", "Bracers", (0.102, 0.080, 0.068), (0.18, 0.15, 0.13), "Leather_N", "Leather_R", wool_b, 0.30, tile=5.2, rmin=0.58, rmax=0.74, spec=0.15, dn_s=0.52, sheen_w=0.05)],
            "Trousers": [fab_mi("MI_Skin2_Trousers", "Trousers", (0.125, 0.142, 0.152), (0.21, 0.23, 0.25), "WoolTwill_N", "WoolTwill_R", wool_b, 0.30, tile=3.0, rmin=0.84, rmax=0.95, spec=0.07)],
            "Boots":    [
                fab_mi("MI_Skin2_BootsUp", "Boots", (0.102, 0.084, 0.072), (0.18, 0.15, 0.13), "Leather_N", "Leather_R", wool_b, 0.32, tile=4.6, rmin=0.62, rmax=0.80, spec=0.14, dn_s=0.55, sheen_w=0.05),
                s1["materials"]["Boots"][1],
            ],
            "Hardware": [mi_strap_dk, mi_steel],
            "Longbow":  [mi_ash, mi_strap_dk, mi_horn, mi_string],
            "Quiver":   [mi_strap_dk, mi_steel, mi_shaft, mi_fletch_crm],
            "Arrow":    [mi_steel, mi_shaft, mi_fletch_crm],
        },
    }

    # SKIN 3: Locksley Woodsman (V22 CLOAKLESS 360° Showcase: matching warm oatmeal-linen/bark under-tunic -> KILLS P0-11 orphaned green loincloth flap in 01 & 03!)
    s3 = {
        "id": "locksley_archer",
        "hidden_parts": ["Cloak"],
        "props": [("Quiver", "SM_RobinHood_Prop_Quiver", "Socket_Back_Quiver")],
        "materials": {
            "Body":     [mi_body, mi_eye],
            "Hair":     [mi_hair],
            "Jerkin":   [fab_mi("MI_Skin3_Jerkin", "Jerkin", (0.130, 0.064, 0.030), (0.24, 0.140, 0.075), "Leather_N", "Leather_R", wool_b, 0.68, tile=8.4, rmin=0.58, rmax=0.84, spec=0.18, ao_s=0.92, cav_s=1.10, bn_s=1.35, dn_s=1.30, sheen_w=0.04, patina_s=0.90, edge_col=(0.36, 0.205, 0.092))],
            "Tunic":    [
                s1["materials"]["Tunic"][0],
                fab_mi("MI_Skin3_UnderTunicLinen", "Tunic", (0.210, 0.178, 0.132), (0.31, 0.27, 0.21), "Linen_N", "Linen_R", wool_b, 0.44, tile=6.2, rmin=0.86, rmax=0.97, spec=0.05, ao_s=0.86, cav_s=0.82, bn_s=1.08, dn_s=1.06, patina_s=0.68, edge_col=(0.34, 0.29, 0.22)),
            ],
            "Bracers":  [s1["materials"]["Bracers"][0]],
            "Trousers": [fab_mi("MI_Skin3_Trousers", "Trousers", (0.152, 0.134, 0.098), (0.25, 0.225, 0.175), "WoolTwill_N", "WoolTwill_R", wool_b, 0.50, tile=4.6, rmin=0.84, rmax=0.95, spec=0.06, ao_s=0.88, cav_s=0.86, patina_s=0.72, edge_col=(0.25, 0.22, 0.16))],
            "Boots":    [s1["materials"]["Boots"][0], s1["materials"]["Boots"][1]],
            "Hardware": [mi_strap_brn, mi_brass],
            "Longbow":  [mi_yew, mi_grip_lth, mi_horn, mi_string],
            "Quiver":   [mi_strap_brn, mi_brass, mi_shaft, mi_fletch_red],
            "Arrow":    [mi_steel, mi_shaft, mi_fletch_red],
        },
    }
    return s1, s2, s3, mi_ped


def main():
    tex = import_all_textures()
    sk_meshes, sm_meshes, anims = import_all_meshes_and_anims()
    fwd_yaw, sock_rep = mcu.install_real_skeletal_mesh_sockets(
        sk_meshes["Body"], sm_meshes, FBX_DIR / "sockets_ue5.json",
        compass_prop_name=None,
    )
    masters = mcu.build_v2_master_materials(UE_MATS, tex, skin_sss=(0.088, 0.036, 0.024), eye_emissive=0.014)
    s1, s2, s3, mi_ped = build_skins(masters, tex)

    for key, sk in sk_meshes.items():
        if key in s1["materials"]:
            mcu.bind_base_mesh_materials(sk, s1["materials"][key])
    mcu.bind_base_mesh_materials(sm_meshes["SM_RobinHood_Prop_Quiver"], s1["materials"]["Quiver"])
    mcu.bind_base_mesh_materials(sm_meshes["SM_RobinHood_Pedestal"], [mi_ped])
    if "Anim_RobinHood_LungeAttack" in anims:
        mcu.attach_s08_contact_notify(anims["Anim_RobinHood_LungeAttack"], frame=8, fps=24.0)

    level_sub = u.get_editor_subsystem(u.LevelEditorSubsystem)
    if EAL.does_asset_exist(UE_LEVEL):
        EAL.delete_asset(UE_LEVEL)
    level_sub.new_level(UE_LEVEL)
    world = u.EditorLevelLibrary.get_editor_world()
    if "L_RobinHoodModularShowcase" not in str(world.get_name()):
        raise RuntimeError(f"SAFETY ABORT: wrong world '{world.get_name()}'!")

    mcu.setup_clean_studio_v2(UE_MATS)
    # V47c Robin-Only Gallery Bounce & Lower Cape Fill (matches robin-hood-front.png matte charcoal backdrop & reveals lower draped sage-olive cape folds cleanly without touching shared studio module!)
    for _rl_n, _rl_loc, _rl_tgt, _rl_int, _rl_col, _rl_w, _rl_h in (
        ("Robin_LowerCapeFill",  u.Vector(340,  40,  58), u.Vector(0,   0,  66), 14.0, u.Color(246, 244, 238, 255), 320.0, 200.0),
        ("Robin_BackdropCharcoal", u.Vector(160,  0, 200), u.Vector(-460, 0, 140), 22.0, u.Color(210, 212, 214, 255), 820.0, 560.0),
    ):
        _rl = u.EditorLevelLibrary.spawn_actor_from_class(u.RectLight, _rl_loc, u.MathLibrary.find_look_at_rotation(_rl_loc, _rl_tgt))
        _rl.set_actor_label(_rl_n)
        _rl.light_component.set_editor_property("intensity_units", u.LightUnits.CANDELAS)
        _rl.light_component.set_editor_property("intensity", _rl_int)
        _rl.light_component.set_editor_property("light_color", _rl_col)
        _rl.light_component.set_editor_property("source_width", _rl_w)
        _rl.light_component.set_editor_property("source_height", _rl_h)
        _rl.light_component.set_editor_property("attenuation_radius", 2400.0)
        _rl.light_component.set_editor_property("cast_shadows", False)

    parts_sk = {k: v for k, v in sk_meshes.items() if k != "Body"}
    ped_sm = sm_meshes["SM_RobinHood_Pedestal"]
    anim_idle = anims["Anim_RobinHood_Idle"]
    anim_walk = anims["Anim_RobinHood_WalkCycle"]
    anim_lunge = anims["Anim_RobinHood_LungeAttack"]

    rot_f = u.Rotator(pitch=0.0, yaw=0.0, roll=0.0)
    rot_b = u.Rotator(pitch=0.0, yaw=180.0, roll=0.0)
    rot_w = u.Rotator(pitch=0.0, yaw=-28.0, roll=0.0)
    rot_l = u.Rotator(pitch=0.0, yaw=-34.0, roll=0.0)
    a_s1, grp_s1 = mcu.spawn_modular_character("Skin1_Sherwood",  u.Vector(0,    0, 0), rot_f, sk_meshes["Body"], parts_sk, sm_meshes, s1, anim_idle,  0.50, ped_sm, mi_ped)
    _, grp_s2    = mcu.spawn_modular_character("Skin2_Midnight",  u.Vector(0, -195, 0), rot_f, sk_meshes["Body"], parts_sk, sm_meshes, s2, anim_idle,  0.50, ped_sm, mi_ped)
    _, grp_s3    = mcu.spawn_modular_character("Skin3_Locksley",  u.Vector(0,  195, 0), rot_f, sk_meshes["Body"], parts_sk, sm_meshes, s3, anim_idle,  0.50, ped_sm, mi_ped)
    _, grp_bk    = mcu.spawn_modular_character("Back360_Locksley",u.Vector(0,  390, 0), rot_b, sk_meshes["Body"], parts_sk, sm_meshes, s3, anim_idle,  0.50, ped_sm, mi_ped)
    _, grp_wk    = mcu.spawn_modular_character("Walk_Sherwood",   u.Vector(0, -390, 0), rot_w, sk_meshes["Body"], parts_sk, sm_meshes, s1, anim_walk,  0.35, ped_sm, mi_ped)
    _, grp_lg    = mcu.spawn_modular_character("Draw_Midnight",   u.Vector(0, -580, 0), rot_l, sk_meshes["Body"], parts_sk, sm_meshes, s2, anim_lunge, 0.333, ped_sm, mi_ped)

    level_sub.save_current_level()

    p_bow = a_s1.get_socket_location(u.Name("bow_root"))

    actor_groups = {"s1": grp_s1, "s2": grp_s2, "s3": grp_s3, "bk": grp_bk, "wk": grp_wk, "lg": grp_lg}
    shots = [
        {"name": "01_ue5_three_skins_lineup.png",  "res": (1600, 1000), "loc": (715,    0, 104), "tgt": (0,    0,  92), "fov": 45, "visible_groups": {"s1", "s2", "s3"}},
        {"name": "02_ue5_classic_closeup.png",     "res": (1200, 1200), "loc": (128,    0, 152), "tgt": (0,    0, 150), "fov": 26, "visible_groups": {"s1"}},
        {"name": "03_ue5_cloakless_back_360.png",  "res": (1200, 1400), "loc": (285,  390, 102), "tgt": (0,  390,  95), "fov": 36, "visible_groups": {"bk"}},
        {"name": "04_ue5_walk_stride_lumen.png",   "res": (1200, 1400), "loc": (290, -390, 100), "tgt": (0, -390,  92), "fov": 36, "visible_groups": {"wk"}},
        {"name": "05_ue5_classic_full_hero.png",   "res": (1086, 1448), "loc": (320,    0,  95), "tgt": (0,    0,  92), "fov": 35, "visible_groups": {"s1"}},
        {"name": "06_ue5_hand_l_bow_macro.png",    "res": (1024, 1024), "loc": (p_bow.x + 76, p_bow.y - 26, p_bow.z + 4), "tgt": (p_bow.x, p_bow.y, p_bow.z), "fov": 30, "visible_groups": {"s1"}},
        {"name": "07_ue5_bow_draw_action.png",     "res": (1200, 1200), "loc": (368, -580, 118), "tgt": (0, -580, 108), "fov": 45, "visible_groups": {"lg"}},
        {"name": "08_ue5_quiver_back_macro.png",   "res": (1024, 1024), "loc": (146,  380, 134), "tgt": (-10, 390, 128), "fov": 28, "visible_groups": {"bk"}},
    ]
    audit = {"hero": "RobinHood", "fwd_yaw": round(fwd_yaw, 2), "sockets": sock_rep, "anims": sorted(anims.keys())}
    mcu.UE5ShowcaseCaptureV2(world, shots, UE_RENDER_DIR, AUDIT_PATH, audit, actor_groups)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        u.log_error(traceback.format_exc())
        w = u.EditorLevelLibrary.get_editor_world()
        if w:
            u.SystemLibrary.execute_console_command(w, "QUIT_EDITOR")
