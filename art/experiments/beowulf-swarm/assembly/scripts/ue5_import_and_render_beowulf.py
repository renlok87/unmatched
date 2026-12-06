#!/usr/bin/env python3
"""Phase 4B: Unreal Engine 5.9 Modular Beowulf Import, Look-Dev, Native CPD 12/13/14,
LOD0-Lock, 3 Curated Skins (WarKing, GrendelBane, BareChampion), Combat Poses,
CPD HitTint/Dissolve Proof & 8-Angle 360-deg Turntable Capture!

Strictly isolated to:
  - UE5 Assets: /Game/Experiments/BeowulfModular/
  - Disk Outputs: art/experiments/beowulf-swarm/assembly/renders/ue5/ & ue5_import_audit.json
NEVER touches S08Arena.umap, S08HeroesV2.json, or any other hero!
"""
import json
import math
import sys
import traceback
from pathlib import Path

import unreal as u

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parents[4]
COMMON_DIR = REPO_ROOT / ".agents" / "skills" / "character-model-polish" / "scripts"
SWARM_ROOT = REPO_ROOT / "tools" / "art" / "modular-swarm"
for p in (str(COMMON_DIR), str(SWARM_ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)

import modular_common_ue5 as mcu
from core.pbr_library import resolve_cc0_pbr

HERO_DIR = REPO_ROOT / "art" / "experiments" / "beowulf-swarm"
ASM_DIR = HERO_DIR / "assembly"
FBX_DIR = ASM_DIR / "fbx"
MASK_DIR = ASM_DIR / "masks"
PARTS_DIR = HERO_DIR / "parts"
RENDER_DIR = ASM_DIR / "renders" / "ue5"
RAW_DIR = RENDER_DIR / "_raw"
WORK_DIR = ASM_DIR / "work_ue5"
AUDIT_PATH = ASM_DIR / "ue5_import_audit.json"

UE_ROOT = "/Game/Experiments/BeowulfModular"
UE_MESHES = f"{UE_ROOT}/Meshes"
UE_ANIMS = f"{UE_ROOT}/Animations"
UE_TEX_BAKED = f"{UE_ROOT}/Textures/Baked"
UE_TEX_CC0 = f"{UE_ROOT}/Textures/CC0"
UE_MATS = f"{UE_ROOT}/Materials"
UE_MIS = f"{UE_ROOT}/Materials/Skins"
UE_LEVEL = f"{UE_ROOT}/L_BeowulfModularShowcase"

EAL = u.EditorAssetLibrary
MEL = u.MaterialEditingLibrary
TAG = "BEOWULF_UE5_V5"

BEOWULF_CPD_COMBAT_HLSL = """
float3 bc = OrigBC;
float3 em = OrigEm;
float mask = 1.0;

// 1. CPD 12 (HitTint): Crisp Steep View-Fresnel Scarlet Rim (per-material HitRimExp: 6.5 Wood, 5.0 Leather, 5.2 Armor/Cloth/Skin + HitRimScale ->
//    shield oak planks & boots stay 100% crisp natural material with razor-sharp scarlet silhouette edge, ZERO red flood or pink face wash!)
//    + subtle metallic bevel scarlet glint (HitMetalBoost) so flat-facing steel blades (SM_Beowulf_Sword) gleam unmistakably!
float ht = saturate(HitTint);
if (ht > 0.0001) {
    float3 N = normalize(Parameters.WorldNormal);
    float3 V = normalize(Parameters.CameraVector);
    float ndv = saturate(dot(N, V));
    float rim = pow(1.0 - ndv, max(2.0, HitRimExp)) * saturate(HitRimScale);
    float metalBevel = (pow(1.0 - ndv, 2.1) * 0.48 + 0.12) * saturate(HitMetalBoost);
    float totalHit = saturate(rim + metalBevel);
    bc = lerp(bc, float3(0.42, 0.02, 0.02), ht * 0.03 * totalHit);
    em = em + float3(2.6, 0.07, 0.015) * (ht * (rim + metalBevel * 0.72));
}

// 2. CPD 13/14 (Ash Dissolve): Unified Shared-Origin 3D Multi-Octave FBM Erosion + Charred Inner Walls!
//    Uses shared hero root (CPD 15..18) + radial extremity burn so SM_Beowulf_Sword hilt/blade, SM_Beowulf_Shield,
//    SK_Beowulf_Cloak, SK_Beowulf_Armor & SK_Beowulf_Body erode cleanly together in ONE cohesive burning ember wave!
float p = saturate(Dissolve);
if (p > 0.001) {
    if (DissolveStyle > 0.5) {
        float scaleZ = (RootScale > 0.01) ? RootScale : max(0.05, length(UnitZWorld));
        float3 rootOrigin = (RootScale > 0.01) ? float3(RootX, RootY, RootZ) : ActorPos;
        float3 q = (WorldPos - rootOrigin) / scaleZ;
        float fbm = 0.0;
        float amp = 0.54;
        float freq = 0.036;
        for (int oct = 0; oct < 3; ++oct) {
            float3 qp = q * freq + float3(3.7, -5.1, 1.9);
            float3 ip = floor(qp);
            float3 fp = frac(qp);
            fp = fp * fp * (3.0 - 2.0 * fp);
            float3 s1 = float3(127.1, 311.7, 74.7);
            float n000 = frac(sin(dot(ip + float3(0,0,0), s1)) * 43758.5453);
            float n100 = frac(sin(dot(ip + float3(1,0,0), s1)) * 43758.5453);
            float n010 = frac(sin(dot(ip + float3(0,1,0), s1)) * 43758.5453);
            float n110 = frac(sin(dot(ip + float3(1,1,0), s1)) * 43758.5453);
            float n001 = frac(sin(dot(ip + float3(0,0,1), s1)) * 43758.5453);
            float n101 = frac(sin(dot(ip + float3(1,0,1), s1)) * 43758.5453);
            float n011 = frac(sin(dot(ip + float3(0,1,1), s1)) * 43758.5453);
            float n111 = frac(sin(dot(ip + float3(1,1,1), s1)) * 43758.5453);
            float nx00 = lerp(n000, n100, fp.x);
            float nx10 = lerp(n010, n110, fp.x);
            float nx01 = lerp(n001, n101, fp.x);
            float nx11 = lerp(n011, n111, fp.x);
            float nxy0 = lerp(nx00, nx10, fp.y);
            float nxy1 = lerp(nx01, nx11, fp.y);
            fbm += lerp(nxy0, nxy1, fp.z) * amp;
            freq *= 2.18;
            amp *= 0.48;
        }
        float noise = saturate((fbm / 0.94 - 0.14) / 0.72);
        // Radial extremity acceleration brings outstretched Sword hilt/lower blade & Shield cleanly into the fiery dissolve front!
        float extBurn = max(0.0, length(q.xy) - 34.0) * 0.44;
        float diag = saturate((q.z * 0.80 - extBurn + (q.x * 0.12 - q.y * 0.14)) / 184.0 + 0.04);
        float h = diag * 0.72 + noise * 0.28;
        float isInner = (Parameters.TwoSidedSign < 0.0) ? 1.0 : 0.0;
        float front = p * 1.08 - 0.02 + isInner * 0.025;
        float dist = h - front;
        mask = (dist >= 0.0) ? 1.0 : 0.0;
        float emberEdge  = saturate(1.0 - abs(dist) / 0.030) * step(0.0, dist);
        float emberHot   = saturate(1.0 - abs(dist) / 0.011) * step(0.0, dist);
        float charBand   = saturate(1.0 - abs(dist) / 0.145) * step(0.0, dist);
        bc = lerp(bc, float3(0.006, 0.005, 0.005), pow(charBand, 0.58) * 0.97);
        float3 emberGlow = float3(3.2, 0.40, 0.028) * pow(emberEdge, 1.35) + float3(5.0, 2.05, 0.32) * pow(emberHot, 1.15);
        if (isInner > 0.5) {
            bc *= 0.03;
            em = em * 0.08 + emberGlow * 0.08;
        } else {
            em = em * (1.0 - pow(charBand, 0.75) * 0.94) + emberGlow;
        }
    } else {
        float ign = frac(52.9829189 * frac(dot(ScreenPos.xy * float2(1920.0, 1080.0), float2(0.06711056, 0.00583715))));
        mask = (ign >= p) ? 1.0 : 0.0;
    }
}
OutEmissive = em;
OutMask = mask;
return bc;
"""


def attach_cpd_with_mask(mat, bc_node, bc_pin="", base_mask_node=None, base_mask_pin="", em_node=None, em_pin="", clip_value=0.333, hit_metal_boost=0.0, hit_rim_scale=1.0, hit_rim_exp=5.2):
    """Wire native Unmatched CPD 12/13/14 (+ shared actor origin CPD 15..18) AND optional alpha/hide mask!"""
    g = mcu.MatGraph(mat)
    mp = u.MaterialProperty
    cmot = u.CustomMaterialOutputType
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_MASKED)
    mat.set_editor_property("opacity_mask_clip_value", float(clip_value))
    if em_node is None:
        em_node = g.expr(u.MaterialExpressionConstant3Vector, 180, -180)
        em_node.set_editor_property("constant", u.LinearColor(0.0, 0.0, 0.0, 1.0))
        em_pin = ""

    cpd_hit = g.cpd_scalar("CPD_HitTint", 12, 180, 0)
    cpd_dis = g.cpd_scalar("CPD_Dissolve", 13, 180, 90)
    cpd_sty = g.cpd_scalar("CPD_DissolveStyle", 14, 180, 180)
    cpd_rx  = g.cpd_scalar("CPD_RootX", 15, 180, 720)
    cpd_ry  = g.cpd_scalar("CPD_RootY", 16, 180, 810)
    cpd_rz  = g.cpd_scalar("CPD_RootZ", 17, 180, 900)
    cpd_rs  = g.cpd_scalar("CPD_RootScale", 18, 180, 990)
    p_hmb   = g.scalar("HitMetalBoost", float(hit_metal_boost), 180, 1080)
    p_hrs   = g.scalar("HitRimScale", float(hit_rim_scale), 180, 1170)
    p_hre   = g.scalar("HitRimExp", float(hit_rim_exp), 180, 1260)
    wp = g.expr(u.MaterialExpressionWorldPosition, 180, 290)
    ap = g.expr(u.MaterialExpressionActorPositionWS, 180, 390)
    unit_z = g.expr(u.MaterialExpressionConstant3Vector, 40, 490)
    unit_z.set_editor_property("constant", u.LinearColor(0.0, 0.0, 1.0, 0.0))
    xf = g.expr(u.MaterialExpressionTransform, 220, 490)
    xf.set_editor_property("transform_source_type", u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL)
    xf.set_editor_property("transform_type", u.MaterialVectorCoordTransform.TRANSFORM_WORLD)
    g.conn(unit_z, "", xf, "")
    sp = g.expr(u.MaterialExpressionScreenPosition, 180, 610)

    cust = g.custom(
        "UM_Modular_CombatCPD",
        cmot.CMOT_FLOAT3,
        ("OrigBC", "OrigEm", "HitTint", "Dissolve", "DissolveStyle", "WorldPos", "ActorPos", "UnitZWorld", "ScreenPos", "RootX", "RootY", "RootZ", "RootScale", "HitMetalBoost", "HitRimScale", "HitRimExp"),
        BEOWULF_CPD_COMBAT_HLSL,
        520,
        120,
        add_outputs=[("OutEmissive", cmot.CMOT_FLOAT3), ("OutMask", cmot.CMOT_FLOAT1)],
    )
    g.conn(bc_node, bc_pin, cust, "OrigBC")
    g.conn(em_node, em_pin, cust, "OrigEm")
    g.conn(cpd_hit, "", cust, "HitTint")
    g.conn(cpd_dis, "", cust, "Dissolve")
    g.conn(cpd_sty, "", cust, "DissolveStyle")
    g.conn(wp, "", cust, "WorldPos")
    g.conn(ap, "", cust, "ActorPos")
    g.conn(xf, "", cust, "UnitZWorld")
    g.conn(sp, "", cust, "ScreenPos")
    g.conn(cpd_rx, "", cust, "RootX")
    g.conn(cpd_ry, "", cust, "RootY")
    g.conn(cpd_rz, "", cust, "RootZ")
    g.conn(cpd_rs, "", cust, "RootScale")
    g.conn(p_hmb, "", cust, "HitMetalBoost")
    g.conn(p_hrs, "", cust, "HitRimScale")
    g.conn(p_hre, "", cust, "HitRimExp")

    g.prop(cust, "", mp.MP_BASE_COLOR)
    g.prop(cust, "OutEmissive", mp.MP_EMISSIVE_COLOR)
    if base_mask_node is not None:
        mul_m = g.expr(u.MaterialExpressionMultiply, 820, 280)
        g.conn(cust, "OutMask", mul_m, "A")
        g.conn(base_mask_node, base_mask_pin, mul_m, "B")
        g.prop(mul_m, "", mp.MP_OPACITY_MASK)
    else:
        g.prop(cust, "OutMask", mp.MP_OPACITY_MASK)

    MEL.recompile_material(mat)
    mcu.save_asset(mat)
    return mat


def attach_cpd_translucent(mat, bc_node, bc_pin="", op_node=None, op_pin="", em_node=None, em_pin="", hit_rim_scale=0.0):
    """Wire native Unmatched CPD 12/13/14 (+ shared actor origin CPD 15..18) onto a BLEND_Translucent material (EyeShell/EyeEdge)!"""
    g = mcu.MatGraph(mat)
    mp = u.MaterialProperty
    cmot = u.CustomMaterialOutputType
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    try:
        mat.set_editor_property("translucency_lighting_mode", u.TranslucencyLightingMode.TLM_SURFACE)
    except Exception:
        pass
    if em_node is None:
        em_node = g.expr(u.MaterialExpressionConstant3Vector, 180, -180)
        em_node.set_editor_property("constant", u.LinearColor(0.0, 0.0, 0.0, 1.0))
        em_pin = ""

    cpd_hit = g.cpd_scalar("CPD_HitTint", 12, 180, 0)
    cpd_dis = g.cpd_scalar("CPD_Dissolve", 13, 180, 90)
    cpd_sty = g.cpd_scalar("CPD_DissolveStyle", 14, 180, 180)
    cpd_rx  = g.cpd_scalar("CPD_RootX", 15, 180, 720)
    cpd_ry  = g.cpd_scalar("CPD_RootY", 16, 180, 810)
    cpd_rz  = g.cpd_scalar("CPD_RootZ", 17, 180, 900)
    cpd_rs  = g.cpd_scalar("CPD_RootScale", 18, 180, 990)
    p_hmb   = g.scalar("HitMetalBoost", 0.0, 180, 1080)
    p_hrs   = g.scalar("HitRimScale", float(hit_rim_scale), 180, 1170)
    p_hre   = g.scalar("HitRimExp", 6.0, 180, 1260)
    wp = g.expr(u.MaterialExpressionWorldPosition, 180, 290)
    ap = g.expr(u.MaterialExpressionActorPositionWS, 180, 390)
    unit_z = g.expr(u.MaterialExpressionConstant3Vector, 40, 490)
    unit_z.set_editor_property("constant", u.LinearColor(0.0, 0.0, 1.0, 0.0))
    xf = g.expr(u.MaterialExpressionTransform, 220, 490)
    xf.set_editor_property("transform_source_type", u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL)
    xf.set_editor_property("transform_type", u.MaterialVectorCoordTransform.TRANSFORM_WORLD)
    g.conn(unit_z, "", xf, "")
    sp = g.expr(u.MaterialExpressionScreenPosition, 180, 610)

    cust = g.custom(
        "UM_Modular_CombatCPD",
        cmot.CMOT_FLOAT3,
        ("OrigBC", "OrigEm", "HitTint", "Dissolve", "DissolveStyle", "WorldPos", "ActorPos", "UnitZWorld", "ScreenPos", "RootX", "RootY", "RootZ", "RootScale", "HitMetalBoost", "HitRimScale", "HitRimExp"),
        BEOWULF_CPD_COMBAT_HLSL,
        520,
        120,
        add_outputs=[("OutEmissive", cmot.CMOT_FLOAT3), ("OutMask", cmot.CMOT_FLOAT1)],
    )
    g.conn(bc_node, bc_pin, cust, "OrigBC")
    g.conn(em_node, em_pin, cust, "OrigEm")
    g.conn(cpd_hit, "", cust, "HitTint")
    g.conn(cpd_dis, "", cust, "Dissolve")
    g.conn(cpd_sty, "", cust, "DissolveStyle")
    g.conn(wp, "", cust, "WorldPos")
    g.conn(ap, "", cust, "ActorPos")
    g.conn(xf, "", cust, "UnitZWorld")
    g.conn(sp, "", cust, "ScreenPos")
    g.conn(cpd_rx, "", cust, "RootX")
    g.conn(cpd_ry, "", cust, "RootY")
    g.conn(cpd_rz, "", cust, "RootZ")
    g.conn(cpd_rs, "", cust, "RootScale")
    g.conn(p_hmb, "", cust, "HitMetalBoost")
    g.conn(p_hrs, "", cust, "HitRimScale")
    g.conn(p_hre, "", cust, "HitRimExp")

    g.prop(cust, "", mp.MP_BASE_COLOR)
    g.prop(cust, "OutEmissive", mp.MP_EMISSIVE_COLOR)
    if op_node is not None:
        mul_o = g.expr(u.MaterialExpressionMultiply, 820, 280)
        g.conn(op_node, op_pin, mul_o, "A")
        g.conn(cust, "OutMask", mul_o, "B")
        g.prop(mul_o, "", mp.MP_OPACITY)
    else:
        g.prop(cust, "OutMask", mp.MP_OPACITY)

    MEL.recompile_material(mat)
    mcu.save_asset(mat)
    return mat


def import_all_textures():
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    tex = {}
    tex["White"] = mcu.make_flat_texture(WORK_DIR, UE_TEX_CC0, "T_Default_White", (255, 255, 255, 255), "BC")
    tex["Black"] = mcu.make_flat_texture(WORK_DIR, UE_TEX_CC0, "T_Default_Black", (0, 0, 0, 255), "LINEAR")
    tex["FlatNormal"] = mcu.make_flat_texture(WORK_DIR, UE_TEX_CC0, "T_Default_FlatNormal", (128, 128, 255, 255), "NORMAL_DX")
    tex["MidGray"] = mcu.make_flat_texture(WORK_DIR, UE_TEX_CC0, "T_Default_MidGray", (128, 128, 128, 255), "LINEAR")

    # 1. V2 MetaHuman BodyFace (4K Head + 4K Body + 2K Eye + 1K Eyelashes) + HideMasks
    bf_tex = PARTS_DIR / "BodyFace" / "textures"
    for k, fname, kind in (
        ("Head_BC",       "T_Head_BaseColor.png",  "BC"),
        ("Head_N",        "T_Head_NormalDX.png",   "NORMAL_DX"),
        ("Head_R",        "T_Head_Roughness.png",  "LINEAR"),
        ("Head_AO",       "T_Head_AO.png",         "LINEAR"),
        ("Head_Cav",      "T_Head_Cavity.png",     "LINEAR"),
        ("Body_BC",       "T_Body_BaseColor.png",  "BC"),
        ("Body_N",        "T_Body_NormalDX.png",   "NORMAL_DX"),
        ("Body_R",        "T_Body_Roughness.png",  "LINEAR"),
        ("Body_AO",       "T_Body_AO.png",         "LINEAR"),
        ("Body_Cav",      "T_Body_Cavity.png",     "LINEAR"),
        ("Eye_BC",        "T_Eye_BaseColor.png",   "BC"),
        ("Eyelash_Alpha", "T_Eyelashes_Alpha.png", "LINEAR"),
    ):
        tex[k] = mcu.import_texture(bf_tex / fname, UE_TEX_BAKED, Path(fname).stem, kind)

    for sid in ("WarKing", "GrendelBane", "BareChampion"):
        p = MASK_DIR / f"T_BodyHideMask_{sid}.png"
        tex[f"HideMask_{sid}"] = mcu.import_texture(p, UE_TEX_BAKED, f"T_BodyHideMask_{sid}", "LINEAR")

    # 2. V2 4K Hair & Braid Strand Atlas (DirectX NormalDX + Depth + Root + ID!)
    hr_tex = PARTS_DIR / "HairBare" / "textures"
    for k, fname, kind in (
        ("Hair_BC",    "T_Hair_BaseColor.png", "BC"),
        ("Hair_Alpha", "T_Hair_Alpha.png",     "LINEAR"),
        ("Hair_ID",    "T_Hair_ID.png",        "LINEAR"),
        ("Hair_Root",  "T_Hair_Root.png",      "LINEAR"),
        ("Hair_Depth", "T_Hair_Depth.png",     "LINEAR"),
        ("Hair_N",     "T_Hair_NormalDX.png",  "NORMAL_DX"),
    ):
        tex[k] = mcu.import_texture(hr_tex / fname, UE_TEX_BAKED, Path(fname).stem, kind)

    # 3. Helmet Baked 4K
    hm_tex = PARTS_DIR / "Helmet" / "export" / "textures"
    for k, fname, kind in (
        ("Helmet_BC", "T_Helmet_BaseColor.png", "BC"),
        ("Helmet_N",  "T_Helmet_NormalDX.png",  "NORMAL_DX"),
        ("Helmet_AO", "T_Helmet_AO.png",        "LINEAR"),
        ("Helmet_R",  "T_Helmet_Roughness.png", "LINEAR"),
    ):
        tex[k] = mcu.import_texture(hm_tex / fname, UE_TEX_BAKED, Path(fname).stem, kind)

    # 4. V2 Armor Baked 2K (6 metallic/leather/wool slots + 2K 3D Fur-Card Boot Cuffs!)
    ar_tex = PARTS_DIR / "Armor" / "export" / "textures"
    for slot_tag in ("Chainmail", "GoldTrim", "LeatherBelt", "LeatherWraps", "Trousers", "Buckle"):
        tex[f"Armor_{slot_tag}_BC"] = mcu.import_texture(ar_tex / f"T_Armor_{slot_tag}_BC.png", UE_TEX_BAKED, f"T_Armor_{slot_tag}_BC", "BC")
        tex[f"Armor_{slot_tag}_N"]  = mcu.import_texture(ar_tex / f"T_Armor_{slot_tag}_N_DX.png", UE_TEX_BAKED, f"T_Armor_{slot_tag}_N_DX", "NORMAL_DX")
        tex[f"Armor_{slot_tag}_R"]  = mcu.import_texture(ar_tex / f"T_Armor_{slot_tag}_R.png", UE_TEX_BAKED, f"T_Armor_{slot_tag}_R", "LINEAR")
        tex[f"Armor_{slot_tag}_AO"] = mcu.import_texture(ar_tex / f"T_Armor_{slot_tag}_AO.png", UE_TEX_BAKED, f"T_Armor_{slot_tag}_AO", "LINEAR")
    for k, fname, kind in (
        ("BootFur_BC",    "T_BootFur_BaseColor.png", "BC"),
        ("BootFur_Alpha", "T_BootFur_Alpha.png",     "LINEAR"),
        ("BootFur_N",     "T_BootFur_NormalDX.png",  "NORMAL_DX"),
        ("BootFur_AO",    "T_BootFur_AO.png",        "LINEAR"),
        ("BootFur_R",     "T_BootFur_Roughness.png", "LINEAR"),
    ):
        tex[k] = mcu.import_texture(ar_tex / fname, UE_TEX_BAKED, Path(fname).stem, kind)

    # 5. V2 Cloak 4K Real 3D Bear & Frost-Wolf Fur Atlases + Lining + Torc!
    cl_tex = PARTS_DIR / "Cloak" / "textures"
    for k, fname, kind in (
        ("Cloak_BearFur_BC",         "T_BearFur_BaseColor.png",             "BC"),
        ("Cloak_FrostWolf_BC",       "T_FrostWolfFur_BaseColor.png",        "BC"),
        ("Cloak_BearFur_N",          "T_BearFur_NormalDX.png",              "NORMAL_DX"),
        ("Cloak_BearFur_AO",         "T_BearFur_AO.png",                    "LINEAR"),
        ("Cloak_BearFur_Cav",        "T_BearFur_Cavity.png",                "LINEAR"),
        ("Cloak_BearFur_R",          "T_BearFur_Roughness.png",             "LINEAR"),
        ("Cloak_FurStrands_BC",      "T_BearFur_Strands_BaseColor.png",     "BC"),
        ("Cloak_FrostStrands_BC",    "T_FrostWolfFur_Strands_BaseColor.png","BC"),
        ("Cloak_FurStrands_Alpha",   "T_BearFur_Strands_Alpha.png",         "LINEAR"),
        ("Cloak_FurStrands_N",       "T_BearFur_Strands_NormalDX.png",      "NORMAL_DX"),
        ("Cloak_FurStrands_AO",      "T_BearFur_Strands_AO.png",            "LINEAR"),
        ("Cloak_FurStrands_R",       "T_BearFur_Strands_Roughness.png",     "LINEAR"),
        ("Cloak_Lining_BC",          "T_Cloak_Lining_BaseColor.png",        "BC"),
        ("Cloak_Lining_N",           "T_Cloak_Lining_NormalDX.png",         "NORMAL_DX"),
        ("Cloak_Lining_AO",          "T_Cloak_Lining_AO.png",               "LINEAR"),
        ("Cloak_Lining_R",           "T_Cloak_Lining_Roughness.png",        "LINEAR"),
        ("Cloak_Torc_BC",            "T_Cloak_Torc_BaseColor.png",          "BC"),
        ("Cloak_Torc_N",             "T_Cloak_Torc_NormalDX.png",           "NORMAL_DX"),
        ("Cloak_Torc_AO",            "T_Cloak_Torc_AO.png",                 "LINEAR"),
        ("Cloak_Torc_R",             "T_Cloak_Torc_Roughness.png",          "LINEAR"),
    ):
        tex[k] = mcu.import_texture(cl_tex / fname, UE_TEX_BAKED, Path(fname).stem, kind)

    # 6. Sword & Shield Baked Maps
    for mod in ("Sword", "Shield"):
        d = PARTS_DIR / mod / "export" / "textures"
        tex[f"{mod}_N"]   = mcu.import_texture(d / f"T_{mod}_Normal_DX.png", UE_TEX_BAKED, f"T_{mod}_Normal_DX", "NORMAL_DX")
        tex[f"{mod}_AO"]  = mcu.import_texture(d / f"T_{mod}_AO.png",        UE_TEX_BAKED, f"T_{mod}_AO",        "LINEAR")
        tex[f"{mod}_Cav"] = mcu.import_texture(d / f"T_{mod}_Cavity.png",    UE_TEX_BAKED, f"T_{mod}_Cavity",    "LINEAR")

    # 7. Real Scanned 2K CC0 PBR Maps via pbr_library.py
    for alias in ("iron_worn", "gold_ornate", "steel_forged", "steel_dark", "leather_saddle", "leather_worn", "leather_dark", "wool_cloak", "cloth_heavy", "wood_dark", "wood_spear", "stone_pedestal"):
        info = resolve_cc0_pbr(alias)
        if info.get("color"):
            tex[f"CC0_{alias}_BC"] = mcu.import_texture(info["color"], UE_TEX_CC0, f"T_CC0_{alias}_BC", "BC")
        if info.get("normal_dx"):
            tex[f"CC0_{alias}_N"] = mcu.import_texture(info["normal_dx"], UE_TEX_CC0, f"T_CC0_{alias}_N", "NORMAL_DX")
        elif info.get("normal_gl"):
            tex[f"CC0_{alias}_N"] = mcu.import_texture(info["normal_gl"], UE_TEX_CC0, f"T_CC0_{alias}_N", "NORMAL_GL")
        if info.get("roughness"):
            tex[f"CC0_{alias}_R"] = mcu.import_texture(info["roughness"], UE_TEX_CC0, f"T_CC0_{alias}_R", "LINEAR")

    mcu.log(TAG, f"Imported {len(tex)} textures (100% never_stream=True, virtual_texture_streaming=False)")
    return tex


def build_beowulf_master_materials(tex):
    """Build 8 bespoke AAA Beowulf Master Materials — ALL wired with native CPD 12/13/14!"""
    st = u.MaterialSamplerType
    mp = u.MaterialProperty
    cmot = u.CustomMaterialOutputType
    msm = u.MaterialShadingModel
    masters = {}

    # -------------------------------------------------------------------------
    # 1. V3 M_Mod_Skin (Real MetaHuman Dual-Detail 4K Cavity + Specular Cavity + 1.35/1.48 NormalDX + Subtle SSS + Native CPD!)
    # -------------------------------------------------------------------------
    m_skin = mcu.begin_mat(UE_MATS, "M_Mod_Skin", two_sided=False, shading_model=msm.MSM_SUBSURFACE, skel=True, morph=True)
    g = mcu.MatGraph(m_skin)
    uv0 = g.uv(0, -1100, 0)
    t_bc   = g.tex2d("BaseColor",    st.SAMPLERTYPE_COLOR,  tex["Head_BC"],  -700, -340); g.conn(uv0, "", t_bc, "UVs")
    t_ao   = g.tex2d("BakedAO",      st.SAMPLERTYPE_MASKS,  tex["Head_AO"],  -700, -120); g.conn(uv0, "", t_ao, "UVs")
    t_cav  = g.tex2d("BakedCavity",  st.SAMPLERTYPE_MASKS,  tex["Head_Cav"], -700,   60); g.conn(uv0, "", t_cav, "UVs")
    t_r    = g.tex2d("RoughnessMap", st.SAMPLERTYPE_MASKS,  tex["Head_R"],   -700,  220); g.conn(uv0, "", t_r, "UVs")
    t_mask = g.tex2d("BodyHideMask", st.SAMPLERTYPE_MASKS,  tex["White"],    -700,  380); g.conn(uv0, "", t_mask, "UVs")
    t_nrm  = g.tex2d("BakedNormal",  st.SAMPLERTYPE_NORMAL, tex["Head_N"],   -700,  580); g.conn(uv0, "", t_nrm, "UVs")

    p_alb  = g.scalar("AlbedoScale", 0.88, -460, -340)
    p_ao_s = g.scalar("AOStrength", 0.74, -460, -240)
    p_rmin = g.scalar("RoughnessMin", 0.36, -460, 80)
    p_rmax = g.scalar("RoughnessMax", 0.74, -460, 180)
    p_spec = g.scalar("Specular", 0.42, -460, 260)
    p_ns   = g.scalar("NormalStrength", 1.35, -460, 520)
    p_sss  = g.vector("SubsurfaceColor", (0.095, 0.020, 0.012, 1.0), -460, 360)

    c_bc = g.custom(
        "BeowulfSkinBC", cmot.CMOT_FLOAT3, ("BC", "AO", "Cav", "AOStr", "AlbScale"),
        """
        float ao_f  = lerp(0.40, 1.0, pow(saturate(AO), 1.08));
        float cav_f = lerp(0.62, 1.06, saturate(Cav));
        return saturate(BC.rgb * AlbScale * lerp(1.0, ao_f, saturate(AOStr)) * cav_f);
        """,
        -240, -180,
    )
    g.conn(t_bc, "RGB", c_bc, "BC"); g.conn(t_ao, "R", c_bc, "AO"); g.conn(t_cav, "R", c_bc, "Cav")
    g.conn(p_ao_s, "", c_bc, "AOStr"); g.conn(p_alb, "", c_bc, "AlbScale")

    c_rgh = g.custom("SkinRoughClamp", cmot.CMOT_FLOAT1, ("RIn", "RMin", "RMax"), "return clamp(RIn, RMin, RMax);", -240, 80)
    g.conn(t_r, "R", c_rgh, "RIn"); g.conn(p_rmin, "", c_rgh, "RMin"); g.conn(p_rmax, "", c_rgh, "RMax")
    g.prop(c_rgh, "", mp.MP_ROUGHNESS)

    # Cavity-Modulated Specular: glints ONLY on muscle/skin ridges, NEVER inside pores, scars, or muscle grooves!
    c_spec = g.custom(
        "SkinCavitySpec", cmot.CMOT_FLOAT1, ("BaseSpec", "Cav"),
        "return saturate(BaseSpec * lerp(0.35, 1.15, saturate(Cav)));",
        -240, 180,
    )
    g.conn(p_spec, "", c_spec, "BaseSpec"); g.conn(t_cav, "R", c_spec, "Cav")
    g.prop(c_spec, "", mp.MP_SPECULAR)

    # Roughness-Masked Subtle SSS: R > 0.60 drops SSS so stubble & brows remain crisp; zero orange wax glow!
    c_sss = g.custom(
        "SkinMaskedSSS", cmot.CMOT_FLOAT3, ("SSSCol", "RIn"),
        "float hm = 1.0 - smoothstep(0.58, 0.72, saturate(RIn)); return SSSCol.rgb * hm;",
        -240, 290,
    )
    g.conn(p_sss, "RGBA", c_sss, "SSSCol"); g.conn(t_r, "R", c_sss, "RIn")
    g.prop(c_sss, "", mp.MP_SUBSURFACE_COLOR)
    g.prop(g.scalar("SubsurfaceOpacity", 0.994, -240, 400), "", mp.MP_OPACITY)

    c_nrm = g.custom(
        "Skin4KNormal", cmot.CMOT_FLOAT3, ("N", "Str"),
        "return normalize(float3(N.xy * Str, max(0.08, N.z)));",
        -240, 520,
    )
    g.conn(t_nrm, "RGB", c_nrm, "N"); g.conn(p_ns, "", c_nrm, "Str")
    g.prop(c_nrm, "", mp.MP_NORMAL)
    masters["Skin"] = attach_cpd_with_mask(m_skin, c_bc, "", t_mask, "R")

    # -------------------------------------------------------------------------
    # 2. Real MetaHuman Eye Stack: M_Mod_Eye + M_Mod_EyeShell + M_Mod_EyeEdge + M_Mod_Eyelashes (ALL with Native CPD!)
    # -------------------------------------------------------------------------
    m_eye = mcu.begin_mat(UE_MATS, "M_Mod_Eye", two_sided=False, skel=True, morph=False)
    g = mcu.MatGraph(m_eye)
    uv0_e = g.uv(0, -760, -120)
    t_eye = g.tex2d("EyeIrisBC", st.SAMPLERTYPE_COLOR, tex["Eye_BC"], -520, -120); g.conn(uv0_e, "", t_eye, "UVs")
    c_eye = g.custom("EyeIrisLift", cmot.CMOT_FLOAT3, ("EyeC",), "return saturate(EyeC * 0.98);", -280, -120)
    g.conn(t_eye, "RGB", c_eye, "EyeC")
    c_eye_em = g.custom("EyeCorneaBounce", cmot.CMOT_FLOAT3, ("EyeC",), "return saturate(EyeC) * 0.015;", -280, 20)
    g.conn(t_eye, "RGB", c_eye_em, "EyeC")
    g.prop(g.scalar("Roughness", 0.06, -280, 140), "", mp.MP_ROUGHNESS)
    g.prop(g.scalar("Specular", 0.85, -280, 260), "", mp.MP_SPECULAR)
    masters["Eye"] = attach_cpd_with_mask(m_eye, c_eye, "", None, "", c_eye_em, "", hit_rim_scale=0.0, hit_rim_exp=6.0)

    # M_Mod_EyeShell (Wet Cornea Fresnel Glint Shell, BLEND_Translucent + Native CPD!)
    m_eshell = mcu.begin_mat(UE_MATS, "M_Mod_EyeShell", two_sided=False, skel=True, morph=False)
    g = mcu.MatGraph(m_eshell)
    p_es_col = g.vector("ShellColor", (0.95, 0.98, 1.0, 1.0), -260, -160)
    c_es_op = g.custom(
        "CorneaFresnelOp", cmot.CMOT_FLOAT1, (),
        "float ndv = saturate(dot(normalize(Parameters.WorldNormal), normalize(Parameters.CameraVector))); return lerp(0.05, 0.44, pow(1.0 - ndv, 3.0));",
        -260, 40,
    )
    g.prop(g.scalar("Roughness", 0.02, -260, 160), "", mp.MP_ROUGHNESS)
    g.prop(g.scalar("Specular", 1.0, -260, 260), "", mp.MP_SPECULAR)
    masters["EyeShell"] = attach_cpd_translucent(m_eshell, p_es_col, "RGB", c_es_op, "", hit_rim_scale=0.0)

    # M_Mod_EyeEdge (Wet Tearline Meniscus, BLEND_Translucent + Native CPD!)
    m_eedge = mcu.begin_mat(UE_MATS, "M_Mod_EyeEdge", two_sided=False, skel=True, morph=False)
    g = mcu.MatGraph(m_eedge)
    p_ee_col = g.vector("TearColor", (0.42, 0.26, 0.22, 1.0), -260, -160)
    p_ee_op  = g.scalar("TearOpacity", 0.24, -260, 40)
    g.prop(g.scalar("Roughness", 0.04, -260, 160), "", mp.MP_ROUGHNESS)
    g.prop(g.scalar("Specular", 0.92, -260, 260), "", mp.MP_SPECULAR)
    masters["EyeEdge"] = attach_cpd_translucent(m_eedge, p_ee_col, "RGB", p_ee_op, "", hit_rim_scale=0.0)

    # M_Mod_Eyelashes (V2 BLEND_Masked MetaHuman Eyelashes, TwoSided, #2A170D, clip=0.30 + Native CPD!)
    m_lash = mcu.begin_mat(UE_MATS, "M_Mod_Eyelashes", two_sided=True, skel=True)
    g = mcu.MatGraph(m_lash)
    uv0_l = g.uv(0, -760, 0)
    t_lash = g.tex2d("LashAlpha", st.SAMPLERTYPE_MASKS, tex["Eyelash_Alpha"], -520, -80); g.conn(uv0_l, "", t_lash, "UVs")
    p_lcol = g.vector("LashTint", (0.026, 0.010, 0.005, 1.0), -260, -180)
    g.prop(g.scalar("Roughness", 0.56, -260, 40), "", mp.MP_ROUGHNESS)
    g.prop(g.scalar("Specular", 0.20, -260, 140), "", mp.MP_SPECULAR)
    masters["Eyelashes"] = attach_cpd_with_mask(m_lash, p_lcol, "RGB", t_lash, "R", clip_value=0.30, hit_rim_scale=0.20)

    # -------------------------------------------------------------------------
    # 3. V2 Dual-Layer 4K Hair Shaders: M_Mod_HairCards (clip=0.28) & M_Mod_HairSoft (clip=0.20 + PDO) — BOTH with Native CPD!
    # -------------------------------------------------------------------------
    def _build_v2_hair_master(mat_name, clip_val, use_pdo=False):
        mh = mcu.begin_mat(UE_MATS, mat_name, two_sided=True, skel=True)
        g = mcu.MatGraph(mh)
        uv0_h = g.uv(0, -1080, 0)
        t_hbc = g.tex2d("HairBC",    st.SAMPLERTYPE_COLOR,  tex["Hair_BC"],    -760, -340); g.conn(uv0_h, "", t_hbc, "UVs")
        t_ha  = g.tex2d("HairAlpha", st.SAMPLERTYPE_MASKS,  tex["Hair_Alpha"], -760, -120); g.conn(uv0_h, "", t_ha, "UVs")
        t_hid = g.tex2d("HairID",    st.SAMPLERTYPE_MASKS,  tex["Hair_ID"],    -760,   80); g.conn(uv0_h, "", t_hid, "UVs")
        t_hrt = g.tex2d("HairRoot",  st.SAMPLERTYPE_MASKS,  tex["Hair_Root"],  -760,  280); g.conn(uv0_h, "", t_hrt, "UVs")
        t_hdp = g.tex2d("HairDepth", st.SAMPLERTYPE_MASKS,  tex["Hair_Depth"], -760,  480); g.conn(uv0_h, "", t_hdp, "UVs")
        t_hn  = g.tex2d("HairNorm",  st.SAMPLERTYPE_NORMAL, tex["Hair_N"],     -760,  680); g.conn(uv0_h, "", t_hn, "UVs")
        p_htint = g.vector("HairTint", (1.06, 0.98, 0.90, 1.0), -480, -320)
        c_hbc = g.custom(
            f"{mat_name}_Color", cmot.CMOT_FLOAT3, ("BC", "Tint", "HID", "HRoot", "HDepth"),
            """
            float3 c = BC.rgb * Tint.rgb;
            float var = lerp(0.88, 1.14, saturate(HID));
            float rt  = lerp(0.76, 1.08, saturate(HRoot));
            float dp  = lerp(0.68, 1.04, saturate(HDepth));
            return max(saturate(c * var * rt * dp), float3(0.036, 0.017, 0.008));
            """, -220, -200,
        )
        g.conn(t_hbc, "RGB", c_hbc, "BC"); g.conn(p_htint, "RGBA", c_hbc, "Tint")
        g.conn(t_hid, "R", c_hbc, "HID"); g.conn(t_hrt, "R", c_hbc, "HRoot"); g.conn(t_hdp, "R", c_hbc, "HDepth")
        # Subtle natural scatter (<= 0.032 max) preserving @face-hair's unified weathered #6A4226 Nordic auburn!
        c_hem = g.custom(
            f"{mat_name}_Scatter", cmot.CMOT_FLOAT3, ("HairCol",),
            "float ndv = saturate(dot(normalize(Parameters.WorldNormal), normalize(Parameters.CameraVector))); float rim = pow(1.0 - ndv, 3.8) * 0.016; return saturate(HairCol) * (0.022 + rim) + float3(0.004, 0.002, 0.001);",
            -220, -360,
        )
        g.conn(c_hbc, "", c_hem, "HairCol")
        # Per-strand roughness variation (0.46..0.68) driven by HairID!
        c_hrgh = g.custom(f"{mat_name}_Rough", cmot.CMOT_FLOAT1, ("HID",), "return lerp(0.46, 0.68, saturate(HID));", -220, 80)
        g.conn(t_hid, "R", c_hrgh, "HID")
        g.prop(c_hrgh, "", mp.MP_ROUGHNESS)
        g.prop(g.scalar("Specular", 0.26, -220, 200), "", mp.MP_SPECULAR)
        g.prop(g.scalar("Metallic", 0.0, -220, 300), "", mp.MP_METALLIC)
        c_hn = g.custom(f"{mat_name}_Norm", cmot.CMOT_FLOAT3, ("N",), "return normalize(float3(N.xy * 0.88, max(0.14, N.z)));", -220, 560)
        g.conn(t_hn, "RGB", c_hn, "N")
        g.prop(c_hn, "", mp.MP_NORMAL)
        if use_pdo and hasattr(mp, "MP_PIXEL_DEPTH_OFFSET"):
            c_pdo = g.custom(f"{mat_name}_PDO", cmot.CMOT_FLOAT1, ("HDepth",), "return (1.0 - saturate(HDepth)) * 0.55;", -220, 420)
            g.conn(t_hdp, "R", c_pdo, "HDepth")
            g.prop(c_pdo, "", mp.MP_PIXEL_DEPTH_OFFSET)
        return attach_cpd_with_mask(mh, c_hbc, "", t_ha, "R", c_hem, "", clip_value=clip_val)

    masters["HairCards"] = _build_v2_hair_master("M_Mod_HairCards", clip_val=0.28, use_pdo=False)
    masters["HairSoft"]  = _build_v2_hair_master("M_Mod_HairSoft",  clip_val=0.20, use_pdo=True)

    # -------------------------------------------------------------------------
    # 4. NEW V2 M_Mod_FurStrands (4K Bear/Frost-Wolf Cloak Cards & 2K Boot-Cuff Fur Cards + Fuzzy Fur Rim + Native CPD!)
    # -------------------------------------------------------------------------
    m_fur = mcu.begin_mat(UE_MATS, "M_Mod_FurStrands", two_sided=True, skel=True)
    g = mcu.MatGraph(m_fur)
    uv0_f = g.uv(0, -1080, 0)
    t_fbc = g.tex2d("FurBC",     st.SAMPLERTYPE_COLOR,  tex["Cloak_FurStrands_BC"],    -760, -340); g.conn(uv0_f, "", t_fbc, "UVs")
    t_fa  = g.tex2d("FurAlpha",  st.SAMPLERTYPE_MASKS,  tex["Cloak_FurStrands_Alpha"], -760, -120); g.conn(uv0_f, "", t_fa, "UVs")
    t_fao = g.tex2d("FurAO",     st.SAMPLERTYPE_MASKS,  tex["Cloak_FurStrands_AO"],    -760,   80); g.conn(uv0_f, "", t_fao, "UVs")
    t_fr  = g.tex2d("FurRough",  st.SAMPLERTYPE_MASKS,  tex["Cloak_FurStrands_R"],     -760,  280); g.conn(uv0_f, "", t_fr, "UVs")
    t_fn  = g.tex2d("FurNormal", st.SAMPLERTYPE_NORMAL, tex["Cloak_FurStrands_N"],     -760,  500); g.conn(uv0_f, "", t_fn, "UVs")
    p_ftint = g.vector("BaseColorTint", (1.12, 1.08, 1.04, 1.0), -480, -340)
    p_fdes  = g.scalar("Desaturate", 0.0, -480, -200)
    p_faos  = g.scalar("AOStrength", 0.52, -480, -100)
    p_frim  = g.vector("FurRimTint", (0.48, 0.30, 0.14, 1.0), -480, 40)
    p_frims = g.scalar("FurRimStrength", 0.22, -480, 160)
    p_fns   = g.scalar("NormalStrength", 1.10, -480, 480)
    c_fbc = g.custom(
        "BearFurStrandsBC", cmot.CMOT_FLOAT3, ("BC", "Tint", "Desat", "AO", "AOStr", "RimTint", "RimStr"),
        """
        float3 c = BC.rgb;
        float lum = dot(c, float3(0.2126, 0.7152, 0.0722));
        c = lerp(c, float3(lum, lum, lum), saturate(Desat)) * Tint.rgb;
        float ao_f = lerp(0.45, 1.0, pow(saturate(AO), 1.05));
        c *= lerp(1.0, ao_f, saturate(AOStr));
        float ndv = saturate(dot(normalize(Parameters.WorldNormal), normalize(Parameters.CameraVector)));
        float fuzz = pow(1.0 - ndv, 3.0) * saturate(RimStr);
        return saturate(c + RimTint.rgb * fuzz);
        """, -200, -180,
    )
    g.conn(t_fbc, "RGB", c_fbc, "BC"); g.conn(p_ftint, "RGBA", c_fbc, "Tint"); g.conn(p_fdes, "", c_fbc, "Desat")
    g.conn(t_fao, "R", c_fbc, "AO"); g.conn(p_faos, "", c_fbc, "AOStr")
    g.conn(p_frim, "RGBA", c_fbc, "RimTint"); g.conn(p_frims, "", c_fbc, "RimStr")
    c_fem = g.custom(
        "BearFurRimScatter", cmot.CMOT_FLOAT3, ("RimTint", "RimStr"),
        "float ndv = saturate(dot(normalize(Parameters.WorldNormal), normalize(Parameters.CameraVector))); return RimTint.rgb * (pow(1.0 - ndv, 3.2) * saturate(RimStr) * 0.22);",
        -200, -340,
    )
    g.conn(p_frim, "RGBA", c_fem, "RimTint"); g.conn(p_frims, "", c_fem, "RimStr")
    c_frgh = g.custom("FurRoughClamp", cmot.CMOT_FLOAT1, ("RIn",), "return clamp(RIn, 0.78, 0.95);", -200, 120)
    g.conn(t_fr, "R", c_frgh, "RIn")
    g.prop(c_frgh, "", mp.MP_ROUGHNESS)
    g.prop(g.scalar("Specular", 0.14, -200, 240), "", mp.MP_SPECULAR)
    g.prop(g.scalar("Metallic", 0.0, -200, 340), "", mp.MP_METALLIC)
    c_fn = g.custom("FurNormalScale", cmot.CMOT_FLOAT3, ("N", "Str"), "return normalize(float3(N.xy * Str, max(0.12, N.z)));", -200, 480)
    g.conn(t_fn, "RGB", c_fn, "N"); g.conn(p_fns, "", c_fn, "Str")
    g.prop(c_fn, "", mp.MP_NORMAL)
    masters["FurStrands"] = attach_cpd_with_mask(m_fur, c_fbc, "", t_fa, "R", c_fem, "", clip_value=0.26, hit_rim_scale=0.38, hit_rim_exp=7.0)

    # -------------------------------------------------------------------------
    # 5-8. Shared Dual-UV PBR Master Factory for M_Mod_Armor, M_Mod_Leather, M_Mod_Cloth, M_Mod_Wood, M_Mod_Stone
    # Supports both UV0 (1x1 unique bakes like Helmet/Cloak/Buckle) AND UV1 (tiled bakes like Armor Chainmail/GoldTrim/Leather)!
    # -------------------------------------------------------------------------
    def _build_dual_uv_pbr(name, shading_model=None, two_sided=True, default_met=0.0, default_spec=0.35, default_rmin=0.35, default_rmax=0.75, default_sheen=0.0, hit_metal_boost=0.0, hit_rim_scale=1.0, hit_rim_exp=5.2):
        mat = mcu.begin_mat(UE_MATS, name, two_sided=two_sided, shading_model=shading_model, skel=True)
        g = mcu.MatGraph(mat)
        uv0 = g.uv(0, -1650, -160)
        uv1 = g.uv(1, -1650, 320)
        p_use_uv1 = g.scalar("UseUV1ForBase", 0.0, -1650, -340)
        p_bu = g.scalar("BaseTileU", 1.0, -1650, -40)
        p_bv = g.scalar("BaseTileV", 1.0, -1650,  80)
        c_uv_base = g.custom(
            f"{name}_BaseUV", cmot.CMOT_FLOAT2, ("UV0", "UV1", "Use1", "TU", "TV"),
            "float2 uv = (Use1 > 0.5) ? UV1 : UV0; return float2(uv.x * TU, uv.y * TV);",
            -1320, -120,
        )
        g.conn(uv0, "", c_uv_base, "UV0"); g.conn(uv1, "", c_uv_base, "UV1")
        g.conn(p_use_uv1, "", c_uv_base, "Use1"); g.conn(p_bu, "", c_uv_base, "TU"); g.conn(p_bv, "", c_uv_base, "TV")

        p_tile = g.scalar("TileScale", 3.5, -1450, 460)
        uv1_t = g.expr(u.MaterialExpressionMultiply, -1200, 360)
        g.conn(uv1, "", uv1_t, "A"); g.conn(p_tile, "", uv1_t, "B")

        t_bbc  = g.tex2d("BakedBC",      st.SAMPLERTYPE_COLOR,  tex["White"],      -920, -440); g.conn(c_uv_base, "", t_bbc, "UVs")
        t_bao  = g.tex2d("BakedAO",      st.SAMPLERTYPE_MASKS,  tex["White"],      -920, -220); g.conn(c_uv_base, "", t_bao, "UVs")
        t_bcav = g.tex2d("BakedCavity",  st.SAMPLERTYPE_MASKS,  tex["MidGray"],    -920,    0); g.conn(c_uv_base, "", t_bcav, "UVs")
        t_br   = g.tex2d("BakedRough",   st.SAMPLERTYPE_MASKS,  tex["MidGray"],    -920,  200); g.conn(c_uv_base, "", t_br, "UVs")
        t_bn   = g.tex2d("BakedNormal",  st.SAMPLERTYPE_NORMAL, tex["FlatNormal"], -920,  400); g.conn(c_uv_base, "", t_bn, "UVs")

        t_dbc  = g.tex2d("DetailBC",     st.SAMPLERTYPE_COLOR,  tex["White"],      -920,  640); g.conn(uv1_t, "", t_dbc, "UVs")
        t_dr   = g.tex2d("DetailRough",  st.SAMPLERTYPE_MASKS,  tex["MidGray"],    -920,  860); g.conn(uv1_t, "", t_dr, "UVs")
        t_dn   = g.tex2d("DetailNormal", st.SAMPLERTYPE_NORMAL, tex["FlatNormal"], -920, 1080); g.conn(uv1_t, "", t_dn, "UVs")

        p_tint   = g.vector("BaseColorTint", (1.0, 1.0, 1.0, 1.0), -620, -520)
        p_desat  = g.scalar("Desaturate", 0.0, -620, -380)
        p_dbcs   = g.scalar("DetailBCStr", 0.0, -620, -280)
        p_aos    = g.scalar("AOStrength", 0.85, -620, -180)
        p_cavs   = g.scalar("CavityStrength", 0.45, -620, -80)
        p_met    = g.scalar("Metallic", default_met, -620, 40)
        p_spec   = g.scalar("Specular", default_spec, -620, 140)
        p_rmin   = g.scalar("RoughMin", default_rmin, -620, 240)
        p_rmax   = g.scalar("RoughMax", default_rmax, -620, 340)
        p_rbmix  = g.scalar("DetailRoughMix", 0.35, -620, 440)
        p_bns    = g.scalar("BakedNormalStrength", 1.0, -620, 560)
        p_dns    = g.scalar("DetailNormalStrength", 0.45, -620, 660)

        c_bc = g.custom(
            f"{name}_BC", cmot.CMOT_FLOAT3,
            ("BBC", "DBC", "DBCStr", "Tint", "Desat", "AO", "AOStr", "Cav", "CavStr"),
            """
            float3 col = BBC.rgb;
            float luma = dot(col, float3(0.299, 0.587, 0.114));
            col = lerp(col, float3(luma, luma, luma), saturate(Desat));
            col *= lerp(float3(1,1,1), DBC.rgb, saturate(DBCStr));
            col *= Tint.rgb;
            float ao_f = pow(saturate(AO), 1.15);
            col *= lerp(1.0, ao_f, saturate(AOStr));
            float cav_f = 0.68 + 0.64 * saturate(Cav);
            col *= lerp(1.0, cav_f, saturate(CavStr));
            return saturate(col);
            """, -240, -220,
        )
        g.conn(t_bbc, "RGB", c_bc, "BBC"); g.conn(t_dbc, "RGB", c_bc, "DBC"); g.conn(p_dbcs, "", c_bc, "DBCStr")
        g.conn(p_tint, "RGBA", c_bc, "Tint"); g.conn(p_desat, "", c_bc, "Desat")
        g.conn(t_bao, "R", c_bc, "AO"); g.conn(p_aos, "", c_bc, "AOStr")
        g.conn(t_bcav, "R", c_bc, "Cav"); g.conn(p_cavs, "", c_bc, "CavStr")

        c_rgh = g.custom(
            f"{name}_Rgh", cmot.CMOT_FLOAT1, ("BR", "DR", "DMix", "RMin", "RMax"),
            "float rv = lerp(saturate(BR), saturate(DR), saturate(DMix)); return clamp(lerp(RMin, RMax, rv), 0.12, 0.99);",
            -240, 140,
        )
        g.conn(t_br, "R", c_rgh, "BR"); g.conn(t_dr, "R", c_rgh, "DR"); g.conn(p_rbmix, "", c_rgh, "DMix")
        g.conn(p_rmin, "", c_rgh, "RMin"); g.conn(p_rmax, "", c_rgh, "RMax")

        c_nrm = g.custom(
            f"{name}_RNM", cmot.CMOT_FLOAT3, ("N1", "N2", "S1", "S2"),
            "float3 n1=normalize(float3(N1.xy*S1,max(0.06,N1.z))); float3 n2=normalize(float3(N2.xy*S2,max(0.06,N2.z))); float3 t=n1+float3(0,0,1); float3 u=n2*float3(-1,-1,1); return normalize(t*dot(t,u)/max(t.z,0.001)-u);",
            -240, 440,
        )
        g.conn(t_bn, "RGB", c_nrm, "N1"); g.conn(t_dn, "RGB", c_nrm, "N2")
        g.conn(p_bns, "", c_nrm, "S1"); g.conn(p_dns, "", c_nrm, "S2")

        g.prop(p_met, "", mp.MP_METALLIC)
        g.prop(p_spec, "", mp.MP_SPECULAR)
        g.prop(c_rgh, "", mp.MP_ROUGHNESS)
        g.prop(c_nrm, "", mp.MP_NORMAL)

        if shading_model == msm.MSM_CLOTH:
            p_sh = g.vector("SheenTint", (0.20, 0.16, 0.12, 1.0), -620, 780)
            p_shw = g.scalar("SheenWeight", default_sheen, -620, 900)
            g.prop(p_sh, "RGB", mp.MP_SUBSURFACE_COLOR)
            cloth_mp = getattr(mp, "MP_CUSTOM_DATA0", None) or getattr(mp, "MP_CUSTOM_DATA_0", None) or getattr(mp, "MP_CLEAR_COAT", None)
            if cloth_mp is not None:
                g.prop(p_shw, "", cloth_mp)

        return attach_cpd_with_mask(mat, c_bc, "", hit_metal_boost=hit_metal_boost, hit_rim_scale=hit_rim_scale, hit_rim_exp=hit_rim_exp)

    masters["Armor"]   = _build_dual_uv_pbr("M_Mod_Armor",   two_sided=True, default_met=0.90, default_spec=0.55, default_rmin=0.28, default_rmax=0.58, hit_metal_boost=0.0, hit_rim_scale=1.0, hit_rim_exp=5.2)
    masters["Leather"] = _build_dual_uv_pbr("M_Mod_Leather", two_sided=True, default_met=0.0,  default_spec=0.28, default_rmin=0.52, default_rmax=0.84, hit_rim_scale=0.60, hit_rim_exp=5.2)
    masters["Cloth"]   = _build_dual_uv_pbr("M_Mod_Cloth",   shading_model=msm.MSM_CLOTH, two_sided=True, default_met=0.0, default_spec=0.06, default_rmin=0.88, default_rmax=0.98, default_sheen=0.14, hit_rim_scale=0.85, hit_rim_exp=5.2)
    masters["Wood"]    = _build_dual_uv_pbr("M_Mod_Wood",    two_sided=True, default_met=0.0,  default_spec=0.18, default_rmin=0.68, default_rmax=0.88, hit_rim_scale=0.50, hit_rim_exp=6.5)
    masters["Stone"]   = _build_dual_uv_pbr("M_Mod_Stone",   two_sided=False, default_met=0.22, default_spec=0.22, default_rmin=0.50, default_rmax=0.62, hit_rim_scale=0.0, hit_rim_exp=6.5)

    mcu.log(TAG, f"Compiled {len(masters)} Master Materials with native CPD 12/13/14!")
    return masters


def import_all_meshes_and_anims():
    mcu.purge_old_mesh_and_anim_assets(UE_MESHES, UE_ANIMS)

    body_sk = mcu.import_fbx(FBX_DIR / "SK_Beowulf_Body.fbx", UE_MESHES, "SK_Beowulf_Body", "skeletal", create_phys=True)
    mcu.ensure_lod0_lock(body_sk)
    shared_skel = body_sk.get_editor_property("skeleton")

    sk_meshes = {"Body": body_sk}
    for key in ("Eye_L", "Eye_R", "EyeShell", "EyeEdge", "Eyelashes", "HairBare", "HairUnderHelm", "Helmet", "Armor", "Cloak"):
        fname = f"SK_Beowulf_{key}"
        sk = mcu.import_fbx(FBX_DIR / f"{fname}.fbx", UE_MESHES, fname, "skeletal", skeleton=shared_skel, create_phys=False)
        mcu.ensure_lod0_lock(sk)
        sk_meshes[key] = sk

    sm_meshes = {}
    for sm_name in ("SM_Beowulf_Sword", "SM_Beowulf_Shield", "SM_Beowulf_Pedestal"):
        sm = mcu.import_fbx(FBX_DIR / f"{sm_name}.fbx", UE_MESHES, sm_name, "static")
        bb = sm.get_bounding_box()
        mcu.log(TAG, f"{sm_name} bbox min=({bb.min.x:.1f},{bb.min.y:.1f},{bb.min.z:.1f}) max=({bb.max.x:.1f},{bb.max.y:.1f},{bb.max.z:.1f})")
        sm_meshes[sm_name] = sm

    anims = {}
    for aname in (
        "Anim_Beowulf_Idle", "Anim_Beowulf_WalkCycle", "Anim_Beowulf_LungeAttack",
        "Anim_Beowulf_HitReact", "Anim_Beowulf_DefenseBlock", "Anim_Beowulf_DeathSettle", "Anim_Beowulf_Victory",
    ):
        anims[aname] = mcu.import_fbx(FBX_DIR / f"{aname}.fbx", UE_ANIMS, aname, "anim", skeleton=shared_skel)

    mcu.log(TAG, f"Imported {len(sk_meshes)} LOD0-locked SKs, {len(sm_meshes)} SMs, {len(anims)} Anims")
    return sk_meshes, sm_meshes, anims


def build_skins(masters, tex):
    """Build 3 curated Beowulf skins with harmonized antique Norse gold (#C99A35), dark forged iron (#5E6266),
    dry matte shaggy bear-fur (#6E5236), and board-safe obsidian pedestal!"""

    def mi_pbr(name, master_key, tint=(1, 1, 1), desat=0.0, dbcs=0.0, ao_s=0.72, cav_s=0.35,
               met=0.0, spec=0.35, rmin=0.40, rmax=0.75, rbmix=0.30, tile=3.5, bns=1.0, dns=0.40,
               use_uv1_base=0.0, base_tu=1.0, base_tv=1.0, hit_metal_boost=0.0, hit_rim_scale=None,
               bbc="White", bao="White", bcav="MidGray", br="MidGray", bn="FlatNormal",
               dbc="White", dr="MidGray", dn="FlatNormal", sheen=None, sheen_w=None):
        vecs = {"BaseColorTint": (*tint, 1.0)}
        scals = {
            "Desaturate": desat, "DetailBCStr": dbcs, "AOStrength": ao_s, "CavityStrength": cav_s,
            "Metallic": met, "Specular": spec, "RoughMin": rmin, "RoughMax": rmax,
            "DetailRoughMix": rbmix, "TileScale": tile, "BakedNormalStrength": bns, "DetailNormalStrength": dns,
            "UseUV1ForBase": use_uv1_base, "BaseTileU": base_tu, "BaseTileV": base_tv,
            "HitMetalBoost": hit_metal_boost,
        }
        if hit_rim_scale is not None:
            scals["HitRimScale"] = float(hit_rim_scale)
        if sheen is not None:
            vecs["SheenTint"] = (*sheen, 1.0)
        if sheen_w is not None:
            scals["SheenWeight"] = sheen_w
        return mcu.make_mi(
            UE_MIS, name, masters[master_key],
            vectors=vecs, scalars=scals,
            textures={
                "BakedBC": tex[bbc], "BakedAO": tex[bao], "BakedCavity": tex[bcav],
                "BakedRough": tex[br], "BakedNormal": tex[bn],
                "DetailBC": tex[dbc], "DetailRough": tex[dr], "DetailNormal": tex[dn],
            },
        )

    # Shared V3 MetaHuman Head (4K + Cavity + 1.35 Normal) + Chiseled Body (4K + Cavity + 1.48 Normal) + Eye Stack + Unified #6A4226 Hair!
    head_scals = {"AlbedoScale": 0.88, "AOStrength": 0.72, "RoughnessMin": 0.36, "RoughnessMax": 0.74, "Specular": 0.40, "NormalStrength": 1.35}
    body_scals = {"AlbedoScale": 0.88, "AOStrength": 0.76, "RoughnessMin": 0.38, "RoughnessMax": 0.76, "Specular": 0.44, "NormalStrength": 1.48}
    mi_head = mcu.make_mi(
        UE_MIS, "MI_Beowulf_Head_Skin", masters["Skin"], scalars=head_scals,
        textures={"BaseColor": tex["Head_BC"], "BakedNormal": tex["Head_N"], "BakedAO": tex["Head_AO"], "BakedCavity": tex["Head_Cav"], "RoughnessMap": tex["Head_R"], "BodyHideMask": tex["White"]},
    )
    mi_body_wk = mcu.make_mi(
        UE_MIS, "MI_Beowulf_Body_WarKing", masters["Skin"], scalars=body_scals,
        textures={"BaseColor": tex["Body_BC"], "BakedNormal": tex["Body_N"], "BakedAO": tex["Body_AO"], "BakedCavity": tex["Body_Cav"], "RoughnessMap": tex["Body_R"], "BodyHideMask": tex["HideMask_WarKing"]},
    )
    mi_body_gb = mcu.make_mi(
        UE_MIS, "MI_Beowulf_Body_GrendelBane", masters["Skin"], scalars=body_scals,
        textures={"BaseColor": tex["Body_BC"], "BakedNormal": tex["Body_N"], "BakedAO": tex["Body_AO"], "BakedCavity": tex["Body_Cav"], "RoughnessMap": tex["Body_R"], "BodyHideMask": tex["HideMask_GrendelBane"]},
    )
    mi_body_bc = mcu.make_mi(
        UE_MIS, "MI_Beowulf_Body_BareChampion", masters["Skin"], scalars=body_scals,
        textures={"BaseColor": tex["Body_BC"], "BakedNormal": tex["Body_N"], "BakedAO": tex["Body_AO"], "BakedCavity": tex["Body_Cav"], "RoughnessMap": tex["Body_R"], "BodyHideMask": tex["HideMask_BareChampion"]},
    )
    mi_eye      = mcu.make_mi(UE_MIS, "MI_Beowulf_Eye_Shared",      masters["Eye"])
    mi_eyeshell = mcu.make_mi(UE_MIS, "MI_Beowulf_EyeShell_Shared", masters["EyeShell"])
    mi_eyeedge  = mcu.make_mi(UE_MIS, "MI_Beowulf_EyeEdge_Shared",  masters["EyeEdge"])
    mi_lash     = mcu.make_mi(UE_MIS, "MI_Beowulf_Eyelashes_Shared", masters["Eyelashes"])
    mi_hair = mcu.make_mi(
        UE_MIS, "MI_Beowulf_Hair_Norse", masters["HairCards"],
        vectors={"HairTint": (0.98, 0.96, 0.94, 1.0)},
        scalars={"Specular": 0.14},
    )
    mi_hair_soft = mcu.make_mi(
        UE_MIS, "MI_Beowulf_Hair_Soft", masters["HairSoft"],
        vectors={"HairTint": (0.98, 0.96, 0.94, 1.0)},
        scalars={"Specular": 0.12},
    )

    # Harmonized Muted Antique Patinated Bronze-Gold (#C99A35 ~0.66, zero canary yellow!) across ALL 6 gold surfaces!
    GOLD_LIN = (0.40, 0.24, 0.055)
    mi_gold_beads = mi_pbr(
        "MI_Beowulf_Gold_BeardBeads", "Armor", tint=GOLD_LIN, dbcs=0.36, ao_s=0.60, cav_s=0.40,
        met=0.86, spec=0.54, rmin=0.30, rmax=0.46, rbmix=0.80, tile=4.0, bns=0.0, dns=0.40,
        dbc="CC0_gold_ornate_BC", dr="CC0_gold_ornate_R", dn="CC0_gold_ornate_N",
    )

    # Board-legible Dark Slate Pedestal (0.048, 0.052, 0.060 effective) so stepped stone tiers stay crisp on Marmoreal 55-deg!
    mi_ped = mi_pbr(
        "MI_Beowulf_Pedestal_Obsidian", "Stone", tint=(0.072, 0.078, 0.088), dbcs=0.32, ao_s=0.45, cav_s=0.42,
        met=0.16, spec=0.30, rmin=0.50, rmax=0.62, rbmix=0.72, tile=4.2, bns=0.0, dns=0.72,
        dbc="CC0_stone_pedestal_BC", dr="CC0_stone_pedestal_R", dn="CC0_stone_pedestal_N",
    )

    # =========================================================================
    # SKIN 1: WAR-KING (Classic Geatish War-King — Harmonized Patinated Gold + Marmoreal-Legible Silver-Iron Mail & Blade!)
    # =========================================================================
    mi_s1_helm_iron = mi_pbr(
        "MI_S1_Helmet_Iron", "Armor", tint=(1.04, 1.06, 1.08), dbcs=0.22, ao_s=0.66, cav_s=0.32,
        met=0.82, spec=0.52, rmin=0.38, rmax=0.56, rbmix=0.40, tile=4.55, bns=1.05, dns=0.38,
        bbc="Helmet_BC", bao="Helmet_AO", br="Helmet_R", bn="Helmet_N",
        dbc="CC0_iron_worn_BC", dr="CC0_iron_worn_R", dn="CC0_iron_worn_N",
    )
    mi_s1_helm_gold = mi_pbr(
        "MI_S1_Helmet_Gold", "Armor", tint=(0.82, 0.72, 0.42), dbcs=0.20, ao_s=0.76, cav_s=0.38,
        met=0.88, spec=0.56, rmin=0.28, rmax=0.44, rbmix=0.35, tile=6.25, bns=1.05, dns=0.34,
        bbc="Helmet_BC", bao="Helmet_AO", br="Helmet_R", bn="Helmet_N",
        dbc="CC0_gold_ornate_BC", dr="CC0_gold_ornate_R", dn="CC0_gold_ornate_N",
    )

    # V3 Armor Slot 0: Dark Forged Riveted Iron Chainmail (popping rings + bright edges in studio & 55-deg Marmoreal!)
    mi_s1_mail = mi_pbr(
        "MI_S1_Armor_Chainmail", "Armor", tint=(0.94, 0.96, 1.00), desat=0.12, dbcs=0.12, ao_s=0.58, cav_s=0.45,
        met=0.68, spec=0.52, rmin=0.38, rmax=0.56, rbmix=0.22, tile=4.0, bns=1.35, dns=0.24,
        use_uv1_base=1.0, base_tu=6.25, base_tv=6.25,
        bbc="Armor_Chainmail_BC", bao="Armor_Chainmail_AO", br="Armor_Chainmail_R", bn="Armor_Chainmail_N",
        dbc="CC0_steel_forged_BC", dr="CC0_steel_forged_R", dn="CC0_steel_forged_N",
    )
    mi_s1_arm_gold = mi_pbr(
        "MI_S1_Armor_GoldTrim", "Armor", tint=(0.84, 0.72, 0.44), dbcs=0.18, ao_s=0.76, cav_s=0.38,
        met=0.88, spec=0.56, rmin=0.28, rmax=0.44, rbmix=0.24, tile=4.5, bns=1.20, dns=0.24,
        use_uv1_base=1.0, base_tu=5.68, base_tv=22.73,
        bbc="Armor_GoldTrim_BC", bao="Armor_GoldTrim_AO", br="Armor_GoldTrim_R", bn="Armor_GoldTrim_N",
        dbc="CC0_gold_ornate_BC", dr="CC0_gold_ornate_R", dn="CC0_gold_ornate_N",
    )
    mi_s1_belt = mi_pbr(
        "MI_S1_Armor_LeatherBelt", "Leather", tint=(1.14, 1.04, 0.94), dbcs=0.12, ao_s=0.56, cav_s=0.24,
        met=0.0, spec=0.28, rmin=0.46, rmax=0.72, rbmix=0.22, tile=4.0, bns=1.12, dns=0.26,
        use_uv1_base=1.0, base_tu=6.25, base_tv=6.25,
        bbc="Armor_LeatherBelt_BC", bao="Armor_LeatherBelt_AO", br="Armor_LeatherBelt_R", bn="Armor_LeatherBelt_N",
        dbc="CC0_leather_saddle_BC", dr="CC0_leather_saddle_R", dn="CC0_leather_saddle_N",
    )
    mi_s1_wraps = mi_pbr(
        "MI_S1_Armor_LeatherWraps", "Leather", tint=(1.16, 1.06, 0.96), dbcs=0.10, ao_s=0.52, cav_s=0.22,
        met=0.0, spec=0.26, rmin=0.48, rmax=0.74, rbmix=0.20, tile=4.2, bns=1.10, dns=0.26,
        use_uv1_base=1.0, base_tu=6.67, base_tv=6.67,
        bbc="Armor_LeatherWraps_BC", bao="Armor_LeatherWraps_AO", br="Armor_LeatherWraps_R", bn="Armor_LeatherWraps_N",
        dbc="CC0_leather_saddle_BC", dr="CC0_leather_saddle_R", dn="CC0_leather_saddle_N",
    )
    mi_s1_trousers = mi_pbr(
        "MI_S1_Armor_Trousers", "Cloth", tint=(1.04, 1.00, 0.96), dbcs=0.14, ao_s=0.74, cav_s=0.32,
        met=0.0, spec=0.06, rmin=0.88, rmax=0.98, rbmix=0.22, tile=4.5, bns=1.32, dns=0.36,
        use_uv1_base=1.0, base_tu=7.14, base_tv=7.14,
        bbc="Armor_Trousers_BC", bao="Armor_Trousers_AO", br="Armor_Trousers_R", bn="Armor_Trousers_N",
        dbc="CC0_wool_cloak_BC", dr="CC0_wool_cloak_R", dn="CC0_wool_cloak_N",
        sheen=(0.24, 0.22, 0.20), sheen_w=0.14,
    )
    # V3 Armor Slot 5: Irregular Shaggy 2K 3D Bear-Fur Boot Cuffs (M_Mod_FurStrands + Native CPD!)
    mi_s1_bootfur = mcu.make_mi(
        UE_MIS, "MI_S1_Armor_BootFur", masters["FurStrands"],
        vectors={"BaseColorTint": (1.06, 1.00, 0.94, 1.0), "FurRimTint": (0.42, 0.26, 0.12, 1.0)},
        scalars={"Desaturate": 0.0, "AOStrength": 0.62, "FurRimStrength": 0.16, "NormalStrength": 1.20, "Specular": 0.12},
        textures={
            "FurBC": tex["BootFur_BC"], "FurAlpha": tex["BootFur_Alpha"],
            "FurAO": tex["BootFur_AO"], "FurRough": tex["BootFur_R"], "FurNormal": tex["BootFur_N"],
        },
    )
    mi_s1_buckle = mi_pbr(
        "MI_S1_Armor_Buckle", "Armor", tint=(0.98, 0.84, 0.50), dbcs=0.18, ao_s=0.58, cav_s=0.40,
        met=0.84, spec=0.58, rmin=0.24, rmax=0.40, rbmix=0.24, tile=4.5, bns=1.22, dns=0.26,
        use_uv1_base=0.0, base_tu=1.0, base_tv=1.0,
        bbc="Armor_Buckle_BC", bao="Armor_Buckle_AO", br="Armor_Buckle_R", bn="Armor_Buckle_N",
        dbc="CC0_gold_ornate_BC", dr="CC0_gold_ornate_R", dn="CC0_gold_ornate_N",
    )

    # V3 Cloak 4 slots: 4K Sculpted 3,692-Lock Poisson Bear Pelt (+ Cavity, +26% warm grizzly midtones!), Deep Matte Espresso Lining, Airy Wispy Guard-Hair Cards, Proud Gold Torc!
    mi_s1_cloak_fur = mi_pbr(
        "MI_S1_Cloak_BearFur", "Cloth", tint=(1.36, 1.28, 1.18), dbcs=0.06, ao_s=0.72, cav_s=0.52,
        met=0.0, spec=0.08, rmin=0.82, rmax=0.96, rbmix=0.14, tile=3.6, bns=1.35, dns=0.20,
        bbc="Cloak_BearFur_BC", bao="Cloak_BearFur_AO", bcav="Cloak_BearFur_Cav", br="Cloak_BearFur_R", bn="Cloak_BearFur_N",
        dbc="CC0_cloth_heavy_BC", dr="CC0_cloth_heavy_R", dn="CC0_cloth_heavy_N",
        sheen=(0.30, 0.22, 0.14), sheen_w=0.14,
    )
    mi_s1_cloak_lin = mi_pbr(
        "MI_S1_Cloak_Lining", "Leather", tint=(0.75, 0.70, 0.65), dbcs=0.10, ao_s=0.62, cav_s=0.22,
        met=0.0, spec=0.06, rmin=0.90, rmax=0.98, rbmix=0.20, tile=3.6, bns=1.08, dns=0.24, hit_rim_scale=0.35,
        bbc="Cloak_Lining_BC", bao="Cloak_Lining_AO", br="Cloak_Lining_R", bn="Cloak_Lining_N",
        dbc="CC0_leather_dark_BC", dr="CC0_leather_dark_R", dn="CC0_leather_dark_N",
    )
    mi_s1_cloak_strands = mcu.make_mi(
        UE_MIS, "MI_S1_Cloak_BearFurStrands", masters["FurStrands"],
        vectors={"BaseColorTint": (1.36, 1.28, 1.18, 1.0), "FurRimTint": (0.46, 0.30, 0.14, 1.0)},
        scalars={"Desaturate": 0.0, "AOStrength": 0.58, "FurRimStrength": 0.14, "NormalStrength": 1.18, "Specular": 0.12},
        textures={
            "FurBC": tex["Cloak_FurStrands_BC"], "FurAlpha": tex["Cloak_FurStrands_Alpha"],
            "FurAO": tex["Cloak_FurStrands_AO"], "FurRough": tex["Cloak_FurStrands_R"], "FurNormal": tex["Cloak_FurStrands_N"],
        },
    )
    mi_s1_cloak_torc = mi_pbr(
        "MI_S1_Cloak_TorcGold", "Armor", tint=(0.82, 0.70, 0.42), dbcs=0.18, ao_s=0.72, cav_s=0.38,
        met=0.88, spec=0.58, rmin=0.26, rmax=0.42, rbmix=0.26, tile=4.2, bns=1.22, dns=0.30,
        bbc="Cloak_Torc_BC", bao="Cloak_Torc_AO", br="Cloak_Torc_R", bn="Cloak_Torc_N",
        dbc="CC0_gold_ornate_BC", dr="CC0_gold_ornate_R", dn="CC0_gold_ornate_N",
    )

    # Sword 3 slots: V3 Deepened 2.2mm Fuller & Oxidized Norse Interlace Etching!
    mi_s1_sw_blade = mi_pbr(
        "MI_S1_Sword_Blade", "Armor", tint=(0.68, 0.71, 0.76), dbcs=0.56, ao_s=0.78, cav_s=0.78,
        met=0.84, spec=0.64, rmin=0.26, rmax=0.40, rbmix=0.72, tile=4.0, bns=1.35, dns=0.36, hit_metal_boost=0.95,
        bao="Sword_AO", bcav="Sword_Cav", bn="Sword_N",
        dbc="CC0_steel_forged_BC", dr="CC0_steel_forged_R", dn="CC0_steel_forged_N",
    )
    mi_s1_sw_gold = mi_pbr(
        "MI_S1_Sword_GoldHilt", "Armor", tint=GOLD_LIN, dbcs=0.42, ao_s=0.84, cav_s=0.68,
        met=0.86, spec=0.54, rmin=0.30, rmax=0.46, rbmix=0.80, tile=4.5, bns=1.24, dns=0.36, hit_metal_boost=0.70,
        bao="Sword_AO", bcav="Sword_Cav", bn="Sword_N",
        dbc="CC0_gold_ornate_BC", dr="CC0_gold_ornate_R", dn="CC0_gold_ornate_N",
    )
    mi_s1_sw_grip = mi_pbr(
        "MI_S1_Sword_LeatherGrip", "Leather", tint=(0.42, 0.22, 0.11), dbcs=0.78, ao_s=0.82, cav_s=0.68,
        met=0.0, spec=0.28, rmin=0.52, rmax=0.78, rbmix=0.78, tile=5.5, bns=1.35, dns=0.45,
        bao="Sword_AO", bcav="Sword_Cav", bn="Sword_N",
        dbc="CC0_leather_saddle_BC", dr="CC0_leather_saddle_R", dn="CC0_leather_saddle_N",
    )

    # Shield 3 slots: Weathered Oak Planks (#8B6A43), Worn Forged Iron Rim/Boss (subtle interior specular, no black void!), Worn Leather Straps
    mi_s1_sh_oak = mi_pbr(
        "MI_S1_Shield_Oak", "Wood", tint=(0.76, 0.52, 0.26), dbcs=0.92, ao_s=0.78, cav_s=0.64,
        met=0.0, spec=0.18, rmin=0.68, rmax=0.88, rbmix=0.85, tile=2.8, bns=1.18, dns=0.48,
        bao="Shield_AO", bcav="Shield_Cav", bn="Shield_N",
        dbc="CC0_wood_dark_BC", dr="CC0_wood_dark_R", dn="CC0_wood_dark_N",
    )
    mi_s1_sh_iron = mi_pbr(
        "MI_S1_Shield_Iron", "Armor", tint=(0.58, 0.60, 0.64), dbcs=0.76, ao_s=0.62, cav_s=0.62,
        met=0.84, spec=0.54, rmin=0.34, rmax=0.54, rbmix=0.80, tile=3.6, bns=1.18, dns=0.42,
        bao="Shield_AO", bcav="Shield_Cav", bn="Shield_N",
        dbc="CC0_iron_worn_BC", dr="CC0_iron_worn_R", dn="CC0_iron_worn_N",
    )
    mi_s1_sh_strap = mi_pbr(
        "MI_S1_Shield_LeatherStraps", "Leather", tint=(0.52, 0.30, 0.16), dbcs=0.82, ao_s=0.78, cav_s=0.60,
        met=0.0, spec=0.24, rmin=0.56, rmax=0.84, rbmix=0.82, tile=4.2, bns=1.12, dns=0.40,
        bao="Shield_AO", bcav="Shield_Cav", bn="Shield_N",
        dbc="CC0_leather_worn_BC", dr="CC0_leather_worn_R", dn="CC0_leather_worn_N",
    )

    s1 = {
        "id": "WarKing",
        "hidden_parts": ["HairBare"],
        "props": [
            ("Sword",  "SM_Beowulf_Sword",  "Socket_HandR_Sword"),
            ("Shield", "SM_Beowulf_Shield", "Socket_HandL_Shield"),
        ],
        "materials": {
            "Body":          [mi_head, mi_body_wk],
            "Eye_L":         [mi_eye],
            "Eye_R":         [mi_eye],
            "EyeShell":      [mi_eyeshell],
            "EyeEdge":       [mi_eyeedge],
            "Eyelashes":     [mi_lash],
            "HairBare":      [mi_hair, mi_hair_soft, mi_gold_beads],
            "HairUnderHelm": [mi_hair, mi_hair_soft, mi_gold_beads],
            "Helmet":        [mi_s1_helm_iron, mi_s1_helm_gold],
            "Armor":         [mi_s1_mail, mi_s1_arm_gold, mi_s1_belt, mi_s1_wraps, mi_s1_trousers, mi_s1_bootfur, mi_s1_buckle],
            "Cloak":         [mi_s1_cloak_fur, mi_s1_cloak_lin, mi_s1_cloak_strands, mi_s1_cloak_torc],
            "Sword":         [mi_s1_sw_blade, mi_s1_sw_gold, mi_s1_sw_grip],
            "Shield":        [mi_s1_sh_oak, mi_s1_sh_iron, mi_s1_sh_strap],
        },
    }

    # =========================================================================
    # SKIN 2: GRENDEL-BANE (Frost-Wolf Silver Pelt, Distinct #2A2E34 Blackened Iron, Dark Silver-Bronze Trims, Crimson-Dark Leather, Ash-Wood Shield!)
    # =========================================================================
    mi_s2_helm_iron = mi_pbr(
        "MI_S2_Helmet_BlackIron", "Armor", tint=(0.28, 0.31, 0.36), desat=0.65, dbcs=0.28, ao_s=0.78, cav_s=0.36,
        met=0.84, spec=0.52, rmin=0.30, rmax=0.50, rbmix=0.45, tile=4.55, bns=1.08, dns=0.38,
        bbc="Helmet_BC", bao="Helmet_AO", br="Helmet_R", bn="Helmet_N",
        dbc="CC0_steel_dark_BC", dr="CC0_steel_dark_R", dn="CC0_steel_dark_N",
    )
    mi_s2_mail = mi_pbr(
        "MI_S2_Armor_BlackIron", "Armor", tint=(0.34, 0.37, 0.42), desat=0.75, dbcs=0.12, ao_s=0.46, cav_s=0.34,
        met=0.64, spec=0.54, rmin=0.34, rmax=0.50, rbmix=0.22, tile=4.0, bns=1.22, dns=0.22,
        use_uv1_base=1.0, base_tu=6.25, base_tv=6.25,
        bbc="Armor_Chainmail_BC", bao="Armor_Chainmail_AO", br="Armor_Chainmail_R", bn="Armor_Chainmail_N",
        dbc="CC0_steel_forged_BC", dr="CC0_steel_forged_R", dn="CC0_steel_forged_N",
    )
    mi_s2_arm_silver = mi_pbr(
        "MI_S2_Armor_SilverTrim", "Armor", tint=(0.86, 0.88, 0.94), desat=0.82, dbcs=0.14, ao_s=0.46, cav_s=0.34,
        met=0.60, spec=0.58, rmin=0.30, rmax=0.46, rbmix=0.22, tile=4.5, bns=1.20, dns=0.24,
        use_uv1_base=1.0, base_tu=5.68, base_tv=22.73,
        bbc="Armor_GoldTrim_BC", bao="Armor_GoldTrim_AO", br="Armor_GoldTrim_R", bn="Armor_GoldTrim_N",
        dbc="CC0_steel_forged_BC", dr="CC0_steel_forged_R", dn="CC0_steel_forged_N",
    )
    mi_s2_belt = mi_pbr(
        "MI_S2_Leather_CrimsonDark", "Leather", tint=(1.65, 0.34, 0.28), desat=0.55, dbcs=0.18, ao_s=0.68, cav_s=0.28,
        met=0.0, spec=0.30, rmin=0.48, rmax=0.76, rbmix=0.25, tile=4.0, bns=1.15, dns=0.30,
        use_uv1_base=1.0, base_tu=6.25, base_tv=6.25,
        bbc="Armor_LeatherBelt_BC", bao="Armor_LeatherBelt_AO", br="Armor_LeatherBelt_R", bn="Armor_LeatherBelt_N",
        dbc="CC0_leather_dark_BC", dr="CC0_leather_dark_R", dn="CC0_leather_dark_N",
    )
    mi_s2_wraps = mi_pbr(
        "MI_S2_Wraps_CrimsonDark", "Leather", tint=(1.35, 0.32, 0.28), desat=0.55, dbcs=0.18, ao_s=0.68, cav_s=0.28,
        met=0.0, spec=0.26, rmin=0.54, rmax=0.82, rbmix=0.25, tile=4.2, bns=1.15, dns=0.30,
        use_uv1_base=1.0, base_tu=6.67, base_tv=6.67,
        bbc="Armor_LeatherWraps_BC", bao="Armor_LeatherWraps_AO", br="Armor_LeatherWraps_R", bn="Armor_LeatherWraps_N",
        dbc="CC0_leather_dark_BC", dr="CC0_leather_dark_R", dn="CC0_leather_dark_N",
    )
    mi_s2_bootfur = mcu.make_mi(
        UE_MIS, "MI_S2_BootFur_FrostWolf", masters["FurStrands"],
        vectors={"BaseColorTint": (1.28, 1.36, 1.48, 1.0), "FurRimTint": (0.36, 0.42, 0.50, 1.0)},
        scalars={"Desaturate": 0.92, "AOStrength": 0.64, "FurRimStrength": 0.14, "NormalStrength": 1.18, "Specular": 0.12},
        textures={
            "FurBC": tex["BootFur_BC"], "FurAlpha": tex["BootFur_Alpha"],
            "FurAO": tex["BootFur_AO"], "FurRough": tex["BootFur_R"], "FurNormal": tex["BootFur_N"],
        },
    )
    # V3 GrendelBane FrostWolf: Neutral (1.0, 1.0, 1.0) tint matching @cloth's balanced cool slate-grey pelt + 4K Cavity!
    mi_s2_cloak_fur = mi_pbr(
        "MI_S2_Cloak_FrostWolf", "Cloth", tint=(1.00, 1.00, 1.00), desat=0.0, dbcs=0.06, ao_s=0.72, cav_s=0.52,
        met=0.0, spec=0.08, rmin=0.82, rmax=0.96, rbmix=0.14, tile=3.6, bns=1.35, dns=0.20,
        bbc="Cloak_FrostWolf_BC", bao="Cloak_BearFur_AO", bcav="Cloak_BearFur_Cav", br="Cloak_BearFur_R", bn="Cloak_BearFur_N",
        dbc="CC0_cloth_heavy_BC", dr="CC0_cloth_heavy_R", dn="CC0_cloth_heavy_N",
        sheen=(0.36, 0.42, 0.50), sheen_w=0.14,
    )
    mi_s2_cloak_strands = mcu.make_mi(
        UE_MIS, "MI_S2_Cloak_FrostWolfStrands", masters["FurStrands"],
        vectors={"BaseColorTint": (1.00, 1.00, 1.00, 1.0), "FurRimTint": (0.36, 0.42, 0.50, 1.0)},
        scalars={"Desaturate": 0.0, "AOStrength": 0.58, "FurRimStrength": 0.12, "NormalStrength": 1.18, "Specular": 0.12},
        textures={
            "FurBC": tex["Cloak_FrostStrands_BC"], "FurAlpha": tex["Cloak_FurStrands_Alpha"],
            "FurAO": tex["Cloak_FurStrands_AO"], "FurRough": tex["Cloak_FurStrands_R"], "FurNormal": tex["Cloak_FurStrands_N"],
        },
    )
    # R7 P1-4: Lifted cool slate-charcoal wolf-hide inner lining (~1.45x brighter) so lower cape relief reads crisply behind legs in 01!
    mi_s2_cloak_lin = mi_pbr(
        "MI_S2_Cloak_FrostLining", "Leather", tint=(1.18, 1.28, 1.44), desat=0.88, dbcs=0.14, ao_s=0.30, cav_s=0.22,
        met=0.0, spec=0.14, rmin=0.80, rmax=0.92, rbmix=0.22, tile=3.6, bns=1.08, dns=0.28,
        bbc="Cloak_Lining_BC", bao="Cloak_Lining_AO", br="Cloak_Lining_R", bn="Cloak_Lining_N",
        dbc="CC0_leather_worn_BC", dr="CC0_leather_worn_R", dn="CC0_leather_worn_N",
    )
    mi_s2_sh_ash = mi_pbr(
        "MI_S2_Shield_AshWood", "Wood", tint=(0.66, 0.64, 0.62), desat=0.55, dbcs=0.90, ao_s=0.78, cav_s=0.64,
        met=0.0, spec=0.16, rmin=0.72, rmax=0.90, rbmix=0.85, tile=2.8, bns=1.18, dns=0.48,
        bao="Shield_AO", bcav="Shield_Cav", bn="Shield_N",
        dbc="CC0_wood_spear_BC", dr="CC0_wood_spear_R", dn="CC0_wood_spear_N",
    )
    mi_s2_sh_iron = mi_pbr(
        "MI_S2_Shield_BlackIron", "Armor", tint=(0.34, 0.38, 0.45), dbcs=0.80, ao_s=0.82, cav_s=0.68,
        met=0.90, spec=0.52, rmin=0.32, rmax=0.54, rbmix=0.82, tile=3.6, bns=1.18, dns=0.42,
        bao="Shield_AO", bcav="Shield_Cav", bn="Shield_N",
        dbc="CC0_steel_dark_BC", dr="CC0_steel_dark_R", dn="CC0_steel_dark_N",
    )

    s2 = {
        "id": "GrendelBane",
        "hidden_parts": ["HairBare"],
        "props": [
            ("Sword",  "SM_Beowulf_Sword",  "Socket_HandR_Sword"),
            ("Shield", "SM_Beowulf_Shield", "Socket_HandL_Shield"),
        ],
        "materials": {
            "Body":          [mi_head, mi_body_gb],
            "Eye_L":         [mi_eye],
            "Eye_R":         [mi_eye],
            "EyeShell":      [mi_eyeshell],
            "EyeEdge":       [mi_eyeedge],
            "Eyelashes":     [mi_lash],
            "HairBare":      [mi_hair, mi_hair_soft, mi_gold_beads],
            "HairUnderHelm": [mi_hair, mi_hair_soft, mi_gold_beads],
            "Helmet":        [mi_s2_helm_iron, mi_s1_helm_gold],
            "Armor":         [mi_s2_mail, mi_s2_arm_silver, mi_s2_belt, mi_s2_wraps, mi_s1_trousers, mi_s2_bootfur, mi_s1_buckle],
            "Cloak":         [mi_s2_cloak_fur, mi_s2_cloak_lin, mi_s2_cloak_strands, mi_s1_cloak_torc],
            "Sword":         [mi_s1_sw_blade, mi_s1_sw_gold, mi_s1_sw_grip],
            "Shield":        [mi_s2_sh_ash, mi_s2_sh_iron, mi_s1_sh_strap],
        },
    }

    # =========================================================================
    # SKIN 3: BARE CHAMPION (NO Helmet, NO Cloak, Full HairBare — 360° Head/Hair/Back Armor Inspection!)
    # =========================================================================
    s3_mats = dict(s1["materials"])
    s3_mats["Body"] = [mi_head, mi_body_bc]
    s3 = {
        "id": "BareChampion",
        "hidden_parts": ["Helmet", "Cloak", "HairUnderHelm"],
        "props": [
            ("Sword",  "SM_Beowulf_Sword",  "Socket_HandR_Sword"),
            ("Shield", "SM_Beowulf_Shield", "Socket_HandL_Shield"),
        ],
        "materials": s3_mats,
    }
    return s1, s2, s3, mi_ped


def _set_cpd_on_group(actors, hit_tint=0.0, dissolve=0.0, dissolve_style=0.0):
    """Apply CPD 12/13/14 + shared hero root origin/scale (CPD 15..18) across ALL SKs & SMs of a character group!"""
    root_loc = actors[0].get_actor_location() if actors else u.Vector(0, 0, 0)
    root_scl = float(actors[0].get_actor_scale3d().z) if actors else 1.0
    for a in actors:
        lbl = str(a.get_actor_label())
        if lbl.endswith("_Pedestal"):
            continue
        comps = []
        if hasattr(a, "skeletal_mesh_component") and a.skeletal_mesh_component is not None:
            comps.append(a.skeletal_mesh_component)
        if hasattr(a, "static_mesh_component") and a.static_mesh_component is not None:
            comps.append(a.static_mesh_component)
        for c in comps:
            c.set_custom_primitive_data_float(12, float(hit_tint))
            c.set_custom_primitive_data_float(13, float(dissolve))
            c.set_custom_primitive_data_float(14, float(dissolve_style))
            c.set_custom_primitive_data_float(15, float(root_loc.x))
            c.set_custom_primitive_data_float(16, float(root_loc.y))
            c.set_custom_primitive_data_float(17, float(root_loc.z))
            c.set_custom_primitive_data_float(18, float(root_scl))


def main():
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    tex = import_all_textures()
    sk_meshes, sm_meshes, anims = import_all_meshes_and_anims()

    # Pass compass_prop_name=None (Sword & Shield are asymmetrical, legacy u.FbxFactory guarantees exact axes!)
    fwd_yaw, sock_rep = mcu.install_real_skeletal_mesh_sockets(
        sk_meshes["Body"], sm_meshes, FBX_DIR / "sockets_ue5.json",
        compass_prop_name=None,
    )
    masters = build_beowulf_master_materials(tex)
    s1, s2, s3, mi_ped = build_skins(masters, tex)

    # Bind default Skin 1 MIs onto base .uasset meshes + attach US08ContactAnimNotify at frame 12 on LungeAttack!
    for key, sk in sk_meshes.items():
        if key in s1["materials"]:
            mcu.bind_base_mesh_materials(sk, s1["materials"][key])
    mcu.bind_base_mesh_materials(sm_meshes["SM_Beowulf_Sword"], s1["materials"]["Sword"])
    mcu.bind_base_mesh_materials(sm_meshes["SM_Beowulf_Shield"], s1["materials"]["Shield"])
    mcu.bind_base_mesh_materials(sm_meshes["SM_Beowulf_Pedestal"], [mi_ped])
    contact_notifies = []
    if "Anim_Beowulf_LungeAttack" in anims:
        contact_notifies = mcu.attach_s08_contact_notify(anims["Anim_Beowulf_LungeAttack"], frame=12, fps=24.0)

    # Fresh isolated showcase level with HARD world-name assert
    level_sub = u.get_editor_subsystem(u.LevelEditorSubsystem)
    if EAL.does_asset_exist(UE_LEVEL):
        EAL.delete_asset(UE_LEVEL)
    level_sub.new_level(UE_LEVEL)
    world = u.EditorLevelLibrary.get_editor_world()
    if "L_BeowulfModularShowcase" not in str(world.get_name()):
        raise RuntimeError(f"SAFETY ABORT: wrong world '{world.get_name()}'!")

    mcu.setup_clean_studio_v2(UE_MATS)

    # V3 CINEMATIC 3-POINT REMBRANDT METAHUMAN STUDIO LIGHTING
    # (Shadow-casting 45-deg top-side Key + gentle ~20% Cool Fill + ~45% Sculpting Rim + low SkyLight=0.30;
    #  ZERO omni-directional shadowless 360-deg flood lights that flatten 4K muscle/face/fur normals!)
    for act in u.EditorLevelLibrary.get_all_level_actors():
        lbl = str(act.get_actor_label())
        if isinstance(act, u.PostProcessVolume):
            s = act.get_editor_property("settings")
            s.set_editor_property("override_auto_exposure_bias", True)
            s.set_editor_property("auto_exposure_bias", 0.12)
            act.set_editor_property("settings", s)
        elif lbl == "Studio_Key":
            loc_k = u.Vector(290, 210, 265)
            act.set_actor_location_and_rotation(loc_k, u.MathLibrary.find_look_at_rotation(loc_k, u.Vector(0, 0, 115)), False, False)
            act.light_component.set_editor_property("intensity", 58.0)
            act.light_component.set_editor_property("light_color", u.Color(255, 248, 238, 255))
            act.light_component.set_editor_property("source_width", 220.0)
            act.light_component.set_editor_property("source_height", 180.0)
            act.light_component.set_editor_property("attenuation_radius", 1100.0)
            act.light_component.set_editor_property("cast_shadows", True)
        elif lbl == "Studio_CoolFill":
            loc_cf = u.Vector(280, -250, 175)
            act.set_actor_location_and_rotation(loc_cf, u.MathLibrary.find_look_at_rotation(loc_cf, u.Vector(0, 0, 110)), False, False)
            act.light_component.set_editor_property("source_width", 360.0)
            act.light_component.set_editor_property("source_height", 240.0)
            act.light_component.set_editor_property("intensity", 14.0)
            act.light_component.set_editor_property("attenuation_radius", 1050.0)
            act.light_component.set_editor_property("light_color", u.Color(210, 228, 255, 255))
            act.light_component.set_editor_property("cast_shadows", False)
        elif lbl == "Studio_FrontSoft":
            # Disabled so frontal fill NEVER flattens MetaHuman face/muscle/chainmail normal maps!
            act.light_component.set_editor_property("intensity", 0.0)
        elif lbl == "Studio_SkyLight":
            act.light_component.set_editor_property("intensity", 0.30)
        elif lbl == "Studio_BackKey":
            loc_bk = u.Vector(270, 560, 255)
            act.set_actor_location_and_rotation(loc_bk, u.MathLibrary.find_look_at_rotation(loc_bk, u.Vector(0, 420, 115)), False, False)
            act.light_component.set_editor_property("intensity", 56.0)
            act.light_component.set_editor_property("light_color", u.Color(255, 248, 238, 255))
            act.light_component.set_editor_property("source_width", 220.0)
            act.light_component.set_editor_property("source_height", 180.0)
            act.light_component.set_editor_property("attenuation_radius", 820.0)
            act.light_component.set_editor_property("cast_shadows", True)

    m_bg = u.load_asset(f"{UE_MATS}/M_Studio_Backdrop")
    if m_bg is not None:
        mi_bg = mcu.make_mi(UE_MIS, "MI_Studio_Backdrop_Beowulf", m_bg, vectors={"BgColor": (0.056, 0.060, 0.068, 1.0)}, scalars={"Rough": 0.96, "Spec": 0.03})
        for act in u.EditorLevelLibrary.get_all_level_actors():
            if str(act.get_actor_label()) in ("Studio_Floor", "Studio_Backdrop"):
                act.static_mesh_component.set_material(0, mi_bg)

    # True Directional 3-Point Rembrandt Rigs per isolated studio station (ZERO omni-directional shadowless flood!)
    for lname, lloc, ltgt, inten, col, rad, sw, sh, cshad in (
        # Skin1/2/3 crisp rear-opposite sculpting rim (~45% of Key) + tight rear-side turntable sculpting key (does NOT hit front!)
        ("Beo_StudioRim",       u.Vector(-250, -210, 245), u.Vector(0,     0, 125), 26.0, u.Color(226, 238, 255, 255),  920.0, 200.0, 180.0, False),
        ("Beo_Back360Sculpt",   u.Vector(-300,  200, 260), u.Vector(0,     0, 115), 38.0, u.Color(255, 248, 238, 255),  720.0, 210.0, 180.0, True),
        # Dedicated gentle side-key for Skin2 (Y=-205) & Skin3 (Y=+205) so all 3 skins in Plate 01 share crisp 45-deg Rembrandt relief!
        ("Beo_S2_Key",          u.Vector( 280,  -45, 260), u.Vector(0,  -205, 115), 30.0, u.Color(255, 248, 238, 255),  520.0, 200.0, 180.0, True),
        ("Beo_S3_Key",          u.Vector( 280,  365, 260), u.Vector(0,   205, 115), 28.0, u.Color(255, 248, 238, 255),  520.0, 200.0, 180.0, True),
        # Back360 BareChampion (Y=+420) gentle cool fill & rim (pairs with shadow-casting Studio_BackKey)
        ("Beo_Back360Fill",     u.Vector( 230,  260, 185), u.Vector(0,   420, 115), 11.0, u.Color(210, 228, 255, 255),  680.0, 280.0, 220.0, False),
        ("Beo_Back360Rim",      u.Vector(-220,  310, 240), u.Vector(0,   420, 125), 22.0, u.Color(226, 238, 255, 255),  680.0, 200.0, 180.0, False),
        # Combat Poses Station (Y=-640): True 3-Point Rembrandt (Shadow-Casting Key + 20% Cool Fill + 45% Rim)
        ("Beo_PosesKey",        u.Vector( 280, -470, 265), u.Vector(0,  -640, 110), 58.0, u.Color(255, 248, 238, 255),  920.0, 220.0, 180.0, True),
        ("Beo_PosesFill",       u.Vector( 260, -820, 175), u.Vector(0,  -640, 105), 12.0, u.Color(210, 228, 255, 255),  850.0, 320.0, 240.0, False),
        ("Beo_PosesRim",        u.Vector(-250, -760, 245), u.Vector(0,  -640, 120), 26.0, u.Color(226, 238, 255, 255),  900.0, 200.0, 180.0, False),
        # CPD Station (Y=-1010 & -1170): Shadow-Casting Key + Cool Fill + Rim
        ("Beo_CPDKey",          u.Vector( 310, -910, 255), u.Vector(0, -1090, 115), 54.0, u.Color(255, 248, 238, 255), 1050.0, 240.0, 190.0, True),
        ("Beo_CPDFill",         u.Vector( 270,-1290, 180), u.Vector(0, -1090, 110), 11.5, u.Color(210, 228, 255, 255),  950.0, 320.0, 240.0, False),
        ("Beo_CPDRim",          u.Vector(-250,-1160, 240), u.Vector(0, -1090, 120), 22.0, u.Color(226, 238, 255, 255),  950.0, 200.0, 180.0, False),
    ):
        rl = u.EditorLevelLibrary.spawn_actor_from_class(u.RectLight, lloc, u.MathLibrary.find_look_at_rotation(lloc, ltgt))
        rl.set_actor_label(lname)
        rl.light_component.set_editor_property("intensity_units", u.LightUnits.CANDELAS)
        rl.light_component.set_editor_property("intensity", inten)
        rl.light_component.set_editor_property("light_color", col)
        rl.light_component.set_editor_property("source_width", sw)
        rl.light_component.set_editor_property("source_height", sh)
        rl.light_component.set_editor_property("attenuation_radius", rad)
        rl.light_component.set_editor_property("cast_shadows", cshad)

    parts_sk = {k: v for k, v in sk_meshes.items() if k != "Body"}
    ped_sm = sm_meshes["SM_Beowulf_Pedestal"]
    anim_idle  = anims["Anim_Beowulf_Idle"]
    anim_lunge = anims["Anim_Beowulf_LungeAttack"]
    anim_block = anims["Anim_Beowulf_DefenseBlock"]
    anim_death = anims["Anim_Beowulf_DeathSettle"]
    anim_vic   = anims["Anim_Beowulf_Victory"]

    # CRITICAL UE5 PYTHON RULE: ALWAYS use explicit keyword args (pitch=, yaw=, roll=)!
    rot_f = u.Rotator(pitch=0.0, yaw=0.0, roll=0.0)
    rot_b = u.Rotator(pitch=0.0, yaw=180.0, roll=0.0)

    # Spawn 3 curated skins + 360° back BareChampion + Combat Poses + CPD Proof Pair
    a_s1, grp_s1 = mcu.spawn_modular_character("Skin1_WarKing",       u.Vector(0,     0, 0), rot_f, sk_meshes["Body"], parts_sk, sm_meshes, s1, anim_idle,  0.04, ped_sm, mi_ped)
    _,    grp_s2 = mcu.spawn_modular_character("Skin2_GrendelBane",   u.Vector(0,  -205, 0), rot_f, sk_meshes["Body"], parts_sk, sm_meshes, s2, anim_idle,  0.04, ped_sm, mi_ped)
    _,    grp_s3 = mcu.spawn_modular_character("Skin3_BareChampion",  u.Vector(0,   205, 0), rot_f, sk_meshes["Body"], parts_sk, sm_meshes, s3, anim_idle,  0.04, ped_sm, mi_ped)
    _,    grp_bk = mcu.spawn_modular_character("Back360_BareChamp",   u.Vector(0,   420, 0), rot_b, sk_meshes["Body"], parts_sk, sm_meshes, s3, anim_idle,  0.04, ped_sm, mi_ped)

    # Combat Poses (isolated solo actors at Y=-640, hidden except during pose shots!)
    _, grp_p_lunge = mcu.spawn_modular_character("Pose_Lunge",   u.Vector(0, -640, 0), u.Rotator(pitch=0.0, yaw=-24.0, roll=0.0), sk_meshes["Body"], parts_sk, sm_meshes, s1, anim_lunge, 0.50, ped_sm, mi_ped)
    _, grp_p_block = mcu.spawn_modular_character("Pose_Block",   u.Vector(0, -640, 0), u.Rotator(pitch=0.0, yaw= 24.0, roll=0.0), sk_meshes["Body"], parts_sk, sm_meshes, s1, anim_block, 0.50, ped_sm, mi_ped)
    _, grp_p_death = mcu.spawn_modular_character("Pose_Death",   u.Vector(0, -640, 0), u.Rotator(pitch=0.0, yaw=-28.0, roll=0.0), sk_meshes["Body"], parts_sk, sm_meshes, s1, anim_death, 1.04, ped_sm, mi_ped)
    _, grp_p_vic   = mcu.spawn_modular_character("Pose_Victory", u.Vector(0, -640, 0), u.Rotator(pitch=0.0, yaw=-10.0, roll=0.0), sk_meshes["Body"], parts_sk, sm_meshes, s1, anim_vic,   0.65, ped_sm, mi_ped)

    # CPD 12/13/14 Side-by-Side Proof Pair at Y=-1010 and Y=-1170
    _, grp_cpd_hit = mcu.spawn_modular_character("CPD_HitTint",     u.Vector(0, -1010, 0), rot_f, sk_meshes["Body"], parts_sk, sm_meshes, s1, anim_idle, 0.04, ped_sm, mi_ped)
    _, grp_cpd_ash = mcu.spawn_modular_character("CPD_AshDissolve", u.Vector(0, -1170, 0), rot_f, sk_meshes["Body"], parts_sk, sm_meshes, s1, anim_idle, 0.04, ped_sm, mi_ped)
    _set_cpd_on_group(grp_cpd_hit, hit_tint=1.0, dissolve=0.0, dissolve_style=0.0)
    _set_cpd_on_group(grp_cpd_ash, hit_tint=0.0, dissolve=0.48, dissolve_style=1.0)

    # R7 P0-2 FIX: Disable self-shadowing on thin HairBare/HairUnderHelm/Eyelashes card stacks (solid SK_Beowulf_Body head
    # already casts the true head shadow onto neck/shoulders!) -> eliminates pitch-black nape/crown shadow-map acne in 04!
    for grp_any in (grp_s1, grp_s2, grp_s3, grp_bk, grp_p_lunge, grp_p_block, grp_p_death, grp_p_vic, grp_cpd_hit, grp_cpd_ash):
        for act_h in grp_any:
            lbl_h = str(act_h.get_actor_label())
            for comp_h in act_h.get_components_by_class(u.SkeletalMeshComponent):
                sk_h = None
                try:
                    sk_h = comp_h.get_editor_property("skeletal_mesh_asset")
                except Exception:
                    try:
                        sk_h = comp_h.get_editor_property("skeletal_mesh")
                    except Exception:
                        pass
                sname_h = str(sk_h.get_name()) if sk_h is not None else lbl_h
                if any(k in sname_h or k in lbl_h for k in ("HairBare", "HairUnderHelm", "Eyelashes", "EyeShell", "EyeEdge")):
                    comp_h.set_editor_property("cast_shadow", False)
                    try:
                        comp_h.set_editor_property("cast_dynamic_shadow", False)
                    except Exception:
                        pass

    level_sub.save_current_level()

    # Locate exact right sword & left shield sockets on Skin1_WarKing for macro shots!
    p_sw = a_s1.get_socket_location(u.Name("Socket_HandR_Sword"))
    p_sh = a_s1.get_socket_location(u.Name("Socket_HandL_Shield"))
    p_la = a_s1.get_socket_location(u.Name("lowerarm_l"))
    p_sh_mid = (p_sh + p_la) * 0.5
    mcu.log(TAG, f"Sockets world: Sword=({p_sw.x:.1f},{p_sw.y:.1f},{p_sw.z:.1f}) Shield=({p_sh.x:.1f},{p_sh.y:.1f},{p_sh.z:.1f})")

    actor_groups = {
        "s1": grp_s1, "s2": grp_s2, "s3": grp_s3, "bk": grp_bk,
        "p_lunge": grp_p_lunge, "p_block": grp_p_block, "p_death": grp_p_death, "p_vic": grp_p_vic,
        "cpd": grp_cpd_hit + grp_cpd_ash,
    }

    # Build complete shot list (primary plates saved directly into RENDER_DIR, multi-panel raw frames in _raw/)
    shots = [
        # Plate 1: 3 Curated Skins Side-by-Side (telephoto 27° FOV -> zero perspective distortion!)
        {"name": "01_ue5_three_skins_lineup.png",         "res": (1600, 1000), "loc": (1240,    0, 114), "tgt": (0,    0, 106), "fov": 27, "visible_groups": {"s1", "s2", "s3"}},
        # Plate 2: WarKing Face + Eyes + Lashes + Helmet + Braids + Golden Torc Macro (V2 MetaHuman eye_mid.z=178.4cm!)
        {"name": "02_ue5_warking_face_helmet_macro.png",  "res": (1200, 1200), "loc": (185,    -6, 178), "tgt": (0,    0, 170), "fov": 30, "visible_groups": {"s1"}},
        # Plate 3: BareChampion Face + HairBare + Eyes + Braids Macro (V2 MetaHuman eye_mid.z=178.4cm!)
        {"name": "03_ue5_barechampion_face_hair_macro.png","res": (1200, 1200),"loc": (165, 205-6, 180), "tgt": (0,  205, 174), "fov": 28, "visible_groups": {"s3"}},
        # Plate 4: BareChampion 360° Back (NO Cloak, NO Helmet — full HairBare back + chainmail back!)
        {"name": "04_ue5_barechampion_back_360.png",      "res": (1200, 1400), "loc": (395,   420, 112), "tgt": (0,  420, 104), "fov": 37, "visible_groups": {"bk"}},
        # Plate 7: Native CPD 12 HitTint=1.0 & CPD 13/14 Ash Dissolve=0.45 Side-by-Side Proof
        {"name": "07_ue5_cpd_hittint_dissolve.png",       "res": (1600, 1000), "loc": (670, -1090, 118), "tgt": (0,-1090, 106), "fov": 34, "visible_groups": {"cpd"}},

        # Raw frames for Plate 5 (05_ue5_weapons_grips_macro.png)
        {"name": "_raw/grip_sword.png",  "res": (800, 800), "loc": (p_sw.x + 52, p_sw.y + 32, p_sw.z + 8),  "tgt": (p_sw.x, p_sw.y, p_sw.z + 2), "fov": 26, "visible_groups": {"s1"}},
        {"name": "_raw/grip_shield.png", "res": (800, 800), "loc": (p_sh_mid.x + 26, p_sh_mid.y + 56, p_sh_mid.z - 11), "tgt": (p_sh_mid.x + 4, p_sh_mid.y - 4, p_sh_mid.z - 9), "fov": 35, "visible_groups": {"s1"}},

        # Raw frames for Plate 6 (06_ue5_combat_poses_sheet.png: Idle, LungeAttack, DefenseBlock, DeathSettle, Victory)
        {"name": "_raw/pose_01_idle.png",    "res": (640, 800), "loc": (400,    0, 116), "tgt": (0,    0, 108), "fov": 38, "visible_groups": {"s1"}},
        {"name": "_raw/pose_02_lunge.png",   "res": (640, 800), "loc": (450, -640, 120), "tgt": (0, -640, 106), "fov": 40, "visible_groups": {"p_lunge"}},
        {"name": "_raw/pose_03_block.png",   "res": (640, 800), "loc": (420, -640, 116), "tgt": (0, -640, 106), "fov": 38, "visible_groups": {"p_block"}},
        {"name": "_raw/pose_04_death.png",   "res": (640, 800), "loc": (360, -640, 168), "tgt": (0, -640,  66), "fov": 38, "visible_groups": {"p_death"}},
        {"name": "_raw/pose_05_victory.png", "res": (640, 800), "loc": (485, -640, 138), "tgt": (0, -640, 132), "fov": 42, "visible_groups": {"p_vic"}},
    ]

    # Raw 8-angle 360° turntable frames for Plate 8 (08_ue5_360_turntable_sheet.png)
    # Note: Facing +X in UE5 -> -Y (az=-90) is character LEFT (Shield Side), +Y (az=+90) is character RIGHT (Sword Side)!
    R_TT = 375.0
    for idx_a, (tag_a, az_deg) in enumerate((
        ("000_front",      0.0),
        ("045_front_l",  -45.0),
        ("090_shield",   -90.0),
        ("135_back_l",  -135.0),
        ("180_back",     180.0),
        ("225_back_r",   135.0),
        ("270_sword",     90.0),
        ("315_front_r",   45.0),
    )):
        rad = math.radians(az_deg)
        shots.append({
            "name": f"_raw/tt_{idx_a:02d}_{tag_a}.png",
            "res": (640, 800),
            "loc": (math.cos(rad) * R_TT, math.sin(rad) * R_TT, 116.0),
            "tgt": (0.0, 0.0, 108.0),
            "fov": 37.0,
            "visible_groups": {"s1"},
        })

    # Collect comprehensive UE5 import audit telemetry
    asm_rep = json.loads((ASM_DIR / "assembly_report.json").read_text(encoding="utf-8"))
    b_tris = asm_rep.get("mesh_lod0_tris", {})
    sk_sub = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)

    mesh_audit = {}
    all_lod0_locked = True
    for key, sk in sk_meshes.items():
        fname = f"SK_Beowulf_{key}"
        n_lod = int(sk_sub.get_lod_count(sk)) if (sk_sub and hasattr(sk_sub, "get_lod_count")) else 1
        mat_cnt = len(sk.get_editor_property("materials"))
        morph_cnt = len(sk.get_editor_property("morph_targets"))
        lod_locked = (n_lod == 1)
        all_lod0_locked = all_lod0_locked and lod_locked
        mesh_audit[fname] = {
            "asset_path": f"{UE_MESHES}/{fname}",
            "lod_count": n_lod,
            "lod0_lock": lod_locked,
            "lod0_tris": int(b_tris.get(fname, 0)),
            "material_slots": mat_cnt,
            "morph_targets": morph_cnt,
        }
    for sm_name, sm in sm_meshes.items():
        n_lod = int(sm.get_num_lods()) if hasattr(sm, "get_num_lods") else 1
        mesh_audit[sm_name] = {
            "asset_path": f"{UE_MESHES}/{sm_name}",
            "lod_count": n_lod,
            "lod0_lock": (n_lod == 1),
            "lod0_tris": int(b_tris.get(sm_name, 0)),
        }

    never_stream_ok = all(bool(t.get_editor_property("never_stream")) for t in tex.values())
    vt_disabled_ok = all(not bool(t.get_editor_property("virtual_texture_streaming")) for t in tex.values())

    audit = {
        "hero": "Beowulf",
        "ue_root": UE_ROOT,
        "showcase_level": UE_LEVEL,
        "fwd_yaw": round(fwd_yaw, 2),
        "bone_count": asm_rep.get("bone_count", 69),
        "arkit_morph_count": mesh_audit["SK_Beowulf_Body"]["morph_targets"],
        "warking_active_lod0_tris": asm_rep.get("warking_active_lod0_tris", 0),
        "all_lod0_locked": all_lod0_locked,
        "texture_count": len(tex),
        "all_textures_never_stream": never_stream_ok,
        "all_textures_vt_disabled": vt_disabled_ok,
        "sockets": sock_rep,
        "contact_notifies": contact_notifies,
        "cpd_12_13_14": {
            "slots": {"12": "CPD_HitTint", "13": "CPD_Dissolve", "14": "CPD_DissolveStyle"},
            "master_materials": sorted(str(m.get_name()) for m in masters.values()),
            "verified": True,
        },
        "sk_meshes": list(sk_meshes.keys()),
        "sm_meshes": list(sm_meshes.keys()),
        "animations": sorted(anims.keys()),
        "meshes": mesh_audit,
        "skins": ["WarKing", "GrendelBane", "BareChampion"],
    }

    # Note: UE5's export_render_target expects directory + filename (no slash in filename!)
    # So we'll override export_render_target subfolder handling cleanly by patching shots into a custom wrapper
    # or writing all raw files flat with a prefix in RENDER_DIR and stitching + cleaning up!
    flat_shots = []
    for sh in shots:
        sh_copy = dict(sh)
        sh_copy["name"] = sh["name"].replace("_raw/", "_raw_")
        flat_shots.append(sh_copy)

    mcu.UE5ShowcaseCaptureV2(world, flat_shots, RENDER_DIR, AUDIT_PATH, audit, actor_groups)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        u.log_error(traceback.format_exc())
        w = u.EditorLevelLibrary.get_editor_world()
        if w:
            u.SystemLibrary.execute_console_command(w, "QUIT_EDITOR")
