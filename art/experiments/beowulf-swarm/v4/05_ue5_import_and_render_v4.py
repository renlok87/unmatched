#!/usr/bin/env python3
"""Step 5 (V4 UE 5.9 Look-Dev & 10-Plate Showcase): Import all V4 Zero-Blur 4K baked Beowulf modules,
authentic Viking center-grip SM_Shield, polished MetaHuman BodyFace & Eyes, 7 grounded combat clips,
install 0.0mm sockets, compile M_Mod_TripoPBR + fixed Skin/Eye/CPD 12/13/14 shaders, set up neutral
studio lighting calibrated to concept art & Marmoreal 55-deg readability, and capture all studio plates!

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
HERO_DIR = SCRIPT_DIR.parent
REPO_ROOT = HERO_DIR.parents[2]
COMMON_DIR = REPO_ROOT / ".agents" / "skills" / "character-model-polish" / "scripts"
SWARM_ROOT = REPO_ROOT / "tools" / "art" / "modular-swarm"
for p in (str(COMMON_DIR), str(SWARM_ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)

import modular_common_ue5 as mcu
from core.pbr_library import resolve_cc0_pbr

V4_TEX = SCRIPT_DIR / "textures"
ASM_DIR = HERO_DIR / "assembly"
FBX_DIR = ASM_DIR / "fbx"
MASK_DIR = ASM_DIR / "masks"
PARTS_DIR = HERO_DIR / "parts"
RENDER_DIR = ASM_DIR / "renders" / "ue5"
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
TAG = "BEOWULF_UE5_V4"

# V4 Unified CPD 12/13/14 HLSL:
# - HitTint (CPD 12): Clean even full-figure crimson rim + subtle combat hit pulse (ZERO burning spikes!)
# - Ash Dissolve (CPD 13/14): Pure continuous cohesive bottom-up 3D FBM erosion with unified shared actor root
#   (ZERO radial extBurn disconnect -> ZERO floating sword/shield/forearm pieces in mid-air!)
BEOWULF_V4_CPD_HLSL = """
float3 bc = OrigBC;
float3 em = OrigEm;
float mask = 1.0;

// 1. CPD 12 (HitTint): V38 DRAMATIC AAA FRESNEL-RIM CRIMSON IMPACT FLASH (preserves 70% of natural metallic/wood/fur/skin color at center while wrapping EVERY silhouette edge — face, arms, armor, fur, sword & shield — in a crisp blazing crimson Fresnel rim! Fixes Opus P1-10!)
float ht = saturate(HitTint);
if (ht > 0.0001) {
    float3 N = normalize(Parameters.WorldNormal);
    float3 V = normalize(Parameters.CameraVector);
    float ndv = saturate(abs(dot(N, V)));
    float rs = max(0.75, saturate(HitRimScale));
    float rim = pow(1.0 - ndv, 2.45) * rs;
    float rimTight = pow(1.0 - ndv, 4.2) * rs;
    float metalGlint = (0.10 + pow(1.0 - ndv, 1.8) * 0.65) * saturate(HitMetalBoost);
    float3 tintedBC = bc * float3(1.12, 0.56, 0.52) + float3(0.03, 0.002, 0.001);
    bc = lerp(bc, saturate(tintedBC), ht * saturate(0.14 + 0.42 * rim));
    em = em + float3(2.05, 0.095, 0.020) * (ht * (rim * 1.38 + rimTight * 1.15 + 0.012 + metalGlint));
}

// 2. CPD 13/14 (Ash Dissolve): Organic ragged upward 3D FBM flame/ash erosion + tight charred rim + hot ember edge!
//    NO extBurn radial cutoff -> cohesive unbroken dissolve frontier; tight charBand keeps upper sword blade bright gleaming steel!
float p = saturate(Dissolve);
if (p > 0.001) {
    if (DissolveStyle > 0.5) {
        float scaleZ = (RootScale > 0.01) ? RootScale : max(0.05, length(UnitZWorld));
        float3 rootOrigin = (RootScale > 0.01) ? float3(RootX, RootY, RootZ) : ActorPos;
        float3 q = (WorldPos - rootOrigin) / scaleZ;
        float fbm = 0.0;
        float amp = 0.56;
        float freq = 0.042;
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
            freq *= 2.15;
            amp *= 0.48;
        }
        float noise = saturate((fbm / 0.94 - 0.12) / 0.76);
        // V41 COHESIVE UPWARD ASH DISSOLVE (`0.78 vert + 0.22 3D FBM` -> organic ragged burn frontier around knees/hem with ZERO premature black blotches jumping up onto the gold belt buckle! Fixes Opus P1-7!)
        float vert = saturate(q.z / 188.0 + 0.015);
        float h = vert * 0.78 + noise * 0.22;
        float isInner = (Parameters.TwoSidedSign < 0.0) ? 1.0 : 0.0;
        float front = p * 1.04 - 0.01 + isInner * 0.014;
        float dist = h - front;
        mask = (dist >= 0.0) ? 1.0 : 0.0;
        float emberEdge = saturate(1.0 - abs(dist) / 0.019) * step(0.0, dist);
        float emberHot  = saturate(1.0 - abs(dist) / 0.0065) * step(0.0, dist);
        float ashBand   = saturate(1.0 - abs(dist) / 0.105) * step(0.0, dist);
        float charEdge  = saturate(1.0 - abs(dist) / 0.042) * step(0.0, dist);
        float3 greyAsh  = lerp(float3(0.035, 0.034, 0.034), float3(0.165, 0.160, 0.156), saturate(noise * 1.25));
        bc = lerp(bc, greyAsh, pow(ashBand, 0.72) * 0.90);
        bc = lerp(bc, float3(0.014, 0.012, 0.012), pow(charEdge, 0.68) * 0.85);
        float3 emberGlow = float3(2.8, 0.42, 0.04) * pow(emberEdge, 1.45) + float3(4.8, 1.95, 0.34) * pow(emberHot, 1.20);
        if (isInner > 0.5 && dist < 0.24 && vert < 0.48) {
            // V41.1 Pitch-black charred soot interior strictly below waist (`vert < 0.48` -> kills hollow grey trouser interior WITHOUT ever touching flipped bevel tris on waist belt buckle at vert=0.59! Fixes Opus P1-7 & Gemini P1-5!)
            bc = float3(0.002, 0.002, 0.002);
            em = float3(0.28, 0.05, 0.008) * pow(emberEdge, 1.8);
        } else {
            em = em * (1.0 - pow(ashBand, 0.80) * 0.85) + emberGlow;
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


def attach_cpd_with_mask(mat, bc_node, bc_pin="", base_mask_node=None, base_mask_pin="", em_node=None, em_pin="",
                         clip_value=0.333, hit_metal_boost=0.0, hit_rim_scale=1.0, hit_rim_exp=4.2):
    mp = u.MaterialProperty
    cmot = u.CustomMaterialOutputType
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_MASKED)
    mat.set_editor_property("opacity_mask_clip_value", float(clip_value))
    g = mcu.MatGraph(mat)

    p_hit = g.cpd_scalar("CPD_HitTint", 12, -560, 740)
    p_dis = g.cpd_scalar("CPD_Dissolve", 13, -560, 840)
    p_sty = g.cpd_scalar("CPD_DissolveStyle", 14, -560, 940)
    p_rx = g.cpd_scalar("CPD_RootX", 15, -560, 1040)
    p_ry = g.cpd_scalar("CPD_RootY", 16, -560, 1140)
    p_rz = g.cpd_scalar("CPD_RootZ", 17, -560, 1240)
    p_rs = g.cpd_scalar("CPD_RootScale", 18, -560, 1340)
    p_hmb = g.scalar("HitMetalBoost", float(hit_metal_boost), -560, 1440)
    p_hrs = g.scalar("HitRimScale", float(hit_rim_scale), -560, 1540)
    p_hre = g.scalar("HitRimExp", float(hit_rim_exp), -560, 1640)

    wpos = g.expr(u.MaterialExpressionWorldPosition, -560, 1760)
    apos = g.expr(u.MaterialExpressionActorPositionWS, -560, 1860)
    spos = g.expr(u.MaterialExpressionScreenPosition, -560, 1960)
    c_uz = g.expr(u.MaterialExpressionConstant3Vector, -820, 2060)
    c_uz.set_editor_property("constant", u.LinearColor(0.0, 0.0, 1.0, 0.0))
    uz_ws = g.expr(u.MaterialExpressionTransform, -560, 2060)
    uz_ws.set_editor_property("transform_source_type", u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL)
    uz_ws.set_editor_property("transform_type", u.MaterialVectorCoordTransform.TRANSFORM_WORLD)
    g.conn(c_uz, "", uz_ws, "")

    c = g.custom(
        "BeowulfV4CPDCombat", cmot.CMOT_FLOAT3,
        ("OrigBC", "OrigEm", "HitTint", "Dissolve", "DissolveStyle", "WorldPos", "ActorPos", "ScreenPos",
         "UnitZWorld", "RootX", "RootY", "RootZ", "RootScale", "HitMetalBoost", "HitRimScale", "HitRimExp"),
        BEOWULF_V4_CPD_HLSL, 220, 180,
    )
    add_outs = []
    for oname, otype in (("OutEmissive", cmot.CMOT_FLOAT3), ("OutMask", cmot.CMOT_FLOAT1)):
        ao = u.CustomOutput()
        ao.set_editor_property("output_name", u.Name(oname))
        ao.set_editor_property("output_type", otype)
        add_outs.append(ao)
    c.set_editor_property("additional_outputs", add_outs)

    g.conn(bc_node, bc_pin, c, "OrigBC")
    if em_node is not None:
        g.conn(em_node, em_pin, c, "OrigEm")
    else:
        z3 = g.expr(u.MaterialExpressionConstant3Vector, -120, 560)
        z3.set_editor_property("constant", u.LinearColor(0.0, 0.0, 0.0, 0.0))
        g.conn(z3, "", c, "OrigEm")

    g.conn(p_hit, "", c, "HitTint")
    g.conn(p_dis, "", c, "Dissolve")
    g.conn(p_sty, "", c, "DissolveStyle")
    g.conn(wpos, "", c, "WorldPos")
    g.conn(apos, "", c, "ActorPos")
    g.conn(spos, "", c, "ScreenPos")
    g.conn(uz_ws, "", c, "UnitZWorld")
    g.conn(p_rx, "", c, "RootX")
    g.conn(p_ry, "", c, "RootY")
    g.conn(p_rz, "", c, "RootZ")
    g.conn(p_rs, "", c, "RootScale")
    g.conn(p_hmb, "", c, "HitMetalBoost")
    g.conn(p_hrs, "", c, "HitRimScale")
    g.conn(p_hre, "", c, "HitRimExp")

    g.prop(c, "return", mp.MP_BASE_COLOR)
    g.prop(c, "OutEmissive", mp.MP_EMISSIVE_COLOR)
    if base_mask_node is not None:
        mul = g.expr(u.MaterialExpressionMultiply, 560, 420)
        g.conn(base_mask_node, base_mask_pin, mul, "A")
        g.conn(c, "OutMask", mul, "B")
        g.prop(mul, "", mp.MP_OPACITY_MASK)
    else:
        g.prop(c, "OutMask", mp.MP_OPACITY_MASK)

    MEL.recompile_material(mat)
    EAL.save_loaded_asset(mat, False)
    return mat


def attach_cpd_translucent(mat, bc_node, bc_pin, op_node, op_pin, hit_rim_scale=0.0):
    mp = u.MaterialProperty
    cmot = u.CustomMaterialOutputType
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("translucency_lighting_mode", u.TranslucencyLightingMode.TLM_SURFACE)
    g = mcu.MatGraph(mat)
    p_hit = g.cpd_scalar("CPD_HitTint", 12, -560, 740)
    p_dis = g.cpd_scalar("CPD_Dissolve", 13, -560, 840)
    p_sty = g.cpd_scalar("CPD_DissolveStyle", 14, -560, 940)
    p_rx = g.cpd_scalar("CPD_RootX", 15, -560, 1040)
    p_ry = g.cpd_scalar("CPD_RootY", 16, -560, 1140)
    p_rz = g.cpd_scalar("CPD_RootZ", 17, -560, 1240)
    p_rs = g.cpd_scalar("CPD_RootScale", 18, -560, 1340)
    p_hmb = g.scalar("HitMetalBoost", 0.0, -560, 1440)
    p_hrs = g.scalar("HitRimScale", float(hit_rim_scale), -560, 1540)
    p_hre = g.scalar("HitRimExp", 5.0, -560, 1640)
    wpos = g.expr(u.MaterialExpressionWorldPosition, -560, 1760)
    apos = g.expr(u.MaterialExpressionActorPositionWS, -560, 1860)
    spos = g.expr(u.MaterialExpressionScreenPosition, -560, 1960)
    c_uz = g.expr(u.MaterialExpressionConstant3Vector, -820, 2060)
    c_uz.set_editor_property("constant", u.LinearColor(0.0, 0.0, 1.0, 0.0))
    uz_ws = g.expr(u.MaterialExpressionTransform, -560, 2060)
    uz_ws.set_editor_property("transform_source_type", u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL)
    uz_ws.set_editor_property("transform_type", u.MaterialVectorCoordTransform.TRANSFORM_WORLD)
    g.conn(c_uz, "", uz_ws, "")
    c = g.custom(
        "BeowulfV4CPDTrans", cmot.CMOT_FLOAT3,
        ("OrigBC", "OrigEm", "HitTint", "Dissolve", "DissolveStyle", "WorldPos", "ActorPos", "ScreenPos",
         "UnitZWorld", "RootX", "RootY", "RootZ", "RootScale", "HitMetalBoost", "HitRimScale", "HitRimExp"),
        BEOWULF_V4_CPD_HLSL, 220, 180,
    )
    add_outs = []
    for oname, otype in (("OutEmissive", cmot.CMOT_FLOAT3), ("OutMask", cmot.CMOT_FLOAT1)):
        ao = u.CustomOutput()
        ao.set_editor_property("output_name", u.Name(oname))
        ao.set_editor_property("output_type", otype)
        add_outs.append(ao)
    c.set_editor_property("additional_outputs", add_outs)
    z3 = g.expr(u.MaterialExpressionConstant3Vector, -120, 560)
    z3.set_editor_property("constant", u.LinearColor(0.0, 0.0, 0.0, 0.0))
    g.conn(bc_node, bc_pin, c, "OrigBC"); g.conn(z3, "", c, "OrigEm")
    g.conn(p_hit, "", c, "HitTint"); g.conn(p_dis, "", c, "Dissolve"); g.conn(p_sty, "", c, "DissolveStyle")
    g.conn(wpos, "", c, "WorldPos"); g.conn(apos, "", c, "ActorPos"); g.conn(spos, "", c, "ScreenPos"); g.conn(uz_ws, "", c, "UnitZWorld")
    g.conn(p_rx, "", c, "RootX"); g.conn(p_ry, "", c, "RootY"); g.conn(p_rz, "", c, "RootZ"); g.conn(p_rs, "", c, "RootScale")
    g.conn(p_hmb, "", c, "HitMetalBoost"); g.conn(p_hrs, "", c, "HitRimScale"); g.conn(p_hre, "", c, "HitRimExp")
    g.prop(c, "return", mp.MP_BASE_COLOR)
    g.prop(c, "OutEmissive", mp.MP_EMISSIVE_COLOR)
    mul = g.expr(u.MaterialExpressionMultiply, 560, 420)
    g.conn(op_node, op_pin, mul, "A"); g.conn(c, "OutMask", mul, "B")
    g.prop(mul, "", mp.MP_OPACITY)
    MEL.recompile_material(mat)
    EAL.save_loaded_asset(mat, False)
    return mat


def import_all_v4_textures():
    tex = {
        "White":      mcu.make_flat_texture(WORK_DIR, UE_TEX_BAKED, "T_Default_White",      (255, 255, 255, 255), "LINEAR"),
        "MidGray":    mcu.make_flat_texture(WORK_DIR, UE_TEX_BAKED, "T_Default_MidGray",    (128, 128, 128, 255), "LINEAR"),
        "Black":      mcu.make_flat_texture(WORK_DIR, UE_TEX_BAKED, "T_Default_Black",      (  0,   0,   0, 255), "LINEAR"),
        "FlatNormal": mcu.make_flat_texture(WORK_DIR, UE_TEX_BAKED, "T_Default_FlatNormal", (128, 128, 255, 255), "NORMAL_DX"),
    }

    def _imp(key, path: Path, srgb=True, is_normal=False, name=None):
        if not path.is_file():
            raise FileNotFoundError(f"Missing V4 texture: {path}")
        kind = "NORMAL_DX" if is_normal else ("BC" if srgb else "LINEAR")
        tex[key] = mcu.import_texture(path, UE_TEX_BAKED, name or path.stem, kind)

    # 1. Polished V4 MetaHuman Skin, Eyes & Eyelashes
    bf = PARTS_DIR / "BodyFace" / "textures"
    _imp("Head_BC",  V4_TEX / "T_Head_V4_BC.png",  srgb=True)
    _imp("Head_N",   bf / "T_Head_NormalDX.png",   srgb=False, is_normal=True)
    _imp("Head_R",   bf / "T_Head_Roughness.png",  srgb=False)
    _imp("Head_AO",  V4_TEX / "T_Head_V4_AO.png",  srgb=False)
    _imp("Head_Cav", V4_TEX / "T_Head_V4_Cavity.png", srgb=False)
    _imp("Body_BC",  V4_TEX / "T_Body_V4_BC.png",  srgb=True)
    _imp("Body_N",   V4_TEX / "T_Body_V4_NormalDX.png" if (V4_TEX / "T_Body_V4_NormalDX.png").is_file() else (bf / "T_Body_NormalDX.png"), srgb=False, is_normal=True)
    _imp("Body_R",   bf / "T_Body_Roughness.png",  srgb=False)
    _imp("Body_AO",  V4_TEX / "T_Body_V4_AO.png",  srgb=False)
    _imp("Body_Cav", V4_TEX / "T_Body_V4_Cavity.png", srgb=False)
    _imp("Eye_BC",   V4_TEX / "T_Eye_V4_BC.png",   srgb=True)
    _imp("Eyelash_Alpha", bf / "T_Eyelashes_Alpha.png", srgb=False)

    for sname in ("WarKing", "GrendelBane", "BareChampion"):
        _imp(f"HideMask_{sname}", MASK_DIR / f"T_BodyHideMask_{sname}.png", srgb=False)

    # 2. All 9 Zero-Blur 4K/2K Cycles OptiX Baked REAL 5M-Poly Tripo PBR Modules!
    for prefix in ("CloakFur", "CloakTorc", "ArmorUpper", "ArmorLower", "Helmet", "Beard", "HairCrown", "BeltBuckle", "SwordV10"):
        _imp(f"{prefix}_BC",  V4_TEX / f"T_{prefix}_BC.png",        srgb=True)
        _imp(f"{prefix}_N",   V4_TEX / f"T_{prefix}_NormalDX.png",  srgb=False, is_normal=True)
        _imp(f"{prefix}_R",   V4_TEX / f"T_{prefix}_Roughness.png", srgb=False)
        _imp(f"{prefix}_M",   V4_TEX / f"T_{prefix}_Metallic.png",  srgb=False)
        _imp(f"{prefix}_AO",  V4_TEX / f"T_{prefix}_AO.png",        srgb=False)

    # GrendelBane Skin 2 cohesive 4K/2K color-graded albedos (including silver SwordV10, silver BeltBuckle, silver Torc & ash Beard!)
    for prefix in ("CloakFur", "CloakTorc", "ArmorUpper", "ArmorLower", "Helmet", "Beard", "BeltBuckle", "SwordV10"):
        _imp(f"{prefix}_GB_BC", V4_TEX / f"T_{prefix}_GrendelBane_BC.png", srgb=True)

    # 2B. V10 Dark Blackened Forged-Iron 4-in-1 Chainmail + MacroAO + Grime + 2K Multi-Strand HairV6 Atlas!
    _imp("Chainmail4in1_BC",    V4_TEX / "T_Chainmail4in1_BC.png",            srgb=True)
    _imp("Chainmail4in1_GB_BC", V4_TEX / "T_Chainmail4in1_GrendelBane_BC.png", srgb=True)
    _imp("Chainmail4in1_N",     V4_TEX / "T_Chainmail4in1_NormalDX.png",      srgb=False, is_normal=True)
    _imp("Chainmail4in1_R",     V4_TEX / "T_Chainmail4in1_Roughness.png",     srgb=False)
    _imp("Chainmail4in1_M",     V4_TEX / "T_Chainmail4in1_Metallic.png",      srgb=False)
    _imp("ArmorUpper_CMMask",   V4_TEX / "T_ArmorUpper_ChainmailMask.png",    srgb=False)
    _imp("ArmorUpper_MacroAO",  V4_TEX / "T_ArmorUpper_AO.png",               srgb=False)
    _imp("ArmorUpper_Grime",    V4_TEX / "T_ArmorUpper_Grime.png",            srgb=False)
    _imp("HairCrown_Sph_BC",    V4_TEX / "T_HairCrown_Sph_BC.png",            srgb=True)
    _imp("HairCrown_Sph_N",     V4_TEX / "T_HairCrown_Sph_NormalDX.png",      srgb=False, is_normal=True)
    _imp("HairCrown_Sph_AO",    V4_TEX / "T_HairCrown_Sph_AO.png",            srgb=False)

    _imp("HairCard_BC",    V4_TEX / "T_HairV6_BC.png",       srgb=True)
    _imp("HairCard_Alpha", V4_TEX / "T_HairV6_Alpha.png",    srgb=False)
    _imp("HairCard_ID",    V4_TEX / "T_HairV6_ID.png",       srgb=False)
    _imp("HairCard_N",     V4_TEX / "T_HairV6_NormalDX.png", srgb=False, is_normal=True)
    _imp("FurCard_WK_BC",  V4_TEX / "T_FurCardV7_WK_BC.png", srgb=True)
    _imp("FurCard_GB_BC",  V4_TEX / "T_FurCardV7_GB_BC.png", srgb=True)
    _imp("FurCard_V9_Al",  V4_TEX / "T_FurCardV9_Alpha.png", srgb=False)
    _imp("FurCard_V9_N",   V4_TEX / "T_FurCardV9_NormalDX.png", srgb=False, is_normal=True)
    _imp("PlinthNorse_N",  V4_TEX / "T_PlinthNorse_V9_NormalDX.png", srgb=False, is_normal=True)
    _imp("PlinthNorse_AO", V4_TEX / "T_PlinthNorse_V9_AO.png", srgb=False)
    _imp("Shield_V6_N",    V4_TEX / "T_Shield_Oak_V6_NormalDX.png", srgb=False, is_normal=True)
    _imp("Shield_V6_AO",   V4_TEX / "T_Shield_Oak_V6_AO.png",       srgb=False)
    _imp("CelticTrim_BC",    V4_TEX / "T_CelticTrim_V8_BC.png",       srgb=True)
    _imp("CelticTrim_GB_BC", V4_TEX / "T_CelticTrim_V8_GB_BC.png",    srgb=True)
    _imp("CelticTrim_N",     V4_TEX / "T_CelticTrim_V8_NormalDX.png", srgb=False, is_normal=True)
    _imp("CelticTrim_AO",    V4_TEX / "T_CelticTrim_V8_AO.png",       srgb=False)
    _imp("LeatherHarness_BC",    V4_TEX / "T_LeatherHarness_V8_BC.png",       srgb=True)
    _imp("LeatherHarness_GB_BC", V4_TEX / "T_LeatherHarness_V8_GB_BC.png",    srgb=True)
    _imp("LeatherHarness_N",     V4_TEX / "T_LeatherHarness_V8_NormalDX.png", srgb=False, is_normal=True)
    _imp("LeatherHarness_AO",    V4_TEX / "T_LeatherHarness_V8_AO.png",       srgb=False)
    _imp("SwordBlade_V8_BC", V4_TEX / "T_SwordBlade_V8_BC.png",       srgb=True)
    _imp("SwordBlade_V8_N",  V4_TEX / "T_SwordBlade_V8_NormalDX.png", srgb=False, is_normal=True)
    _imp("SwordBlade_V8_AO", V4_TEX / "T_SwordBlade_V8_AO.png",       srgb=False)
    _imp("Bracers_V11_BC",    V4_TEX / "T_Bracers_V11_BC.png",        srgb=True)
    _imp("Bracers_V11_GB_BC", V4_TEX / "T_Bracers_V11_GB_BC.png",     srgb=True)
    _imp("Bracers_V11_N",     V4_TEX / "T_Bracers_V11_NormalDX.png",  srgb=False, is_normal=True)
    _imp("Bracers_V11_AO",    V4_TEX / "T_Bracers_V11_AO.png",        srgb=False)
    _imp("TrimBand_V12_BC",    V4_TEX / "T_TrimBand_V12_BC.png",       srgb=True)
    _imp("TrimBand_V12_GB_BC", V4_TEX / "T_TrimBand_V12_GB_BC.png",    srgb=True)
    _imp("TrimBand_V12_N",     V4_TEX / "T_TrimBand_V12_NormalDX.png", srgb=False, is_normal=True)
    _imp("TrimBand_V12_AO",    V4_TEX / "T_TrimBand_V12_AO.png",       srgb=False)
    _imp("Hauberk_V12_AO",     V4_TEX / "T_Hauberk_V12_AO.png",        srgb=False)
    _imp("HelmetIron_V13_BC",    V4_TEX / "T_HelmetIron_V13_BC.png",       srgb=True)
    _imp("HelmetIron_V13_GB_BC", V4_TEX / "T_HelmetIron_V13_GB_BC.png",    srgb=True)
    _imp("HelmetIron_V13_N",     V4_TEX / "T_HelmetIron_V13_NormalDX.png", srgb=False, is_normal=True)
    _imp("HelmetIron_V13_AO",    V4_TEX / "T_HelmetIron_V13_AO.png",       srgb=False)
    _imp("SwordGuard_V13_BC",    V4_TEX / "T_SwordGuard_V13_BC.png",       srgb=True)
    _imp("SwordGuard_V13_GB_BC", V4_TEX / "T_SwordGuard_V13_GB_BC.png",    srgb=True)
    _imp("SwordGuard_V13_N",     V4_TEX / "T_SwordGuard_V13_NormalDX.png", srgb=False, is_normal=True)
    _imp("SwordGuard_V13_AO",    V4_TEX / "T_SwordGuard_V13_AO.png",       srgb=False)
    _imp("BootFur_V20_BC",       V4_TEX / "T_BootFur_V20_BC.png",          srgb=True)
    _imp("BootFur_V20_GB_BC",    V4_TEX / "T_BootFur_V20_GB_BC.png",       srgb=True)
    _imp("BootFur_V20_N",        V4_TEX / "T_BootFur_V20_NormalDX.png",    srgb=False, is_normal=True)
    _imp("BootFur_V20_AO",       V4_TEX / "T_BootFur_V20_AO.png",          srgb=False)
    _imp("SwordGrip_V20_BC",     V4_TEX / "T_SwordGrip_V20_BC.png",        srgb=True)
    _imp("SwordGrip_V20_N",      V4_TEX / "T_SwordGrip_V20_NormalDX.png",  srgb=False, is_normal=True)
    _imp("SwordGrip_V20_AO",     V4_TEX / "T_SwordGrip_V20_AO.png",        srgb=False)
    _imp("FurTuft_V27_BC",       V4_TEX / "T_FurTuft_V27_BC.png",          srgb=True)
    _imp("FurTuft_V27_GB_BC",    V4_TEX / "T_FurTuft_V27_GB_BC.png",       srgb=True)
    _imp("FurTuft_V27_N",        V4_TEX / "T_FurTuft_V27_NormalDX.png",    srgb=False, is_normal=True)
    _imp("FurTuft_V27_AO",       V4_TEX / "T_FurTuft_V27_AO.png",          srgb=False)
    _imp("ShieldIron_V27_BC",    V4_TEX / "T_ShieldIron_V27_BC.png",       srgb=True)
    _imp("ShieldIron_V27_N",     V4_TEX / "T_ShieldIron_V27_NormalDX.png", srgb=False, is_normal=True)
    _imp("ShieldIron_V27_AO",    V4_TEX / "T_ShieldIron_V27_AO.png",       srgb=False)

    # 3. Weapons (Sword + V4 Center-Grip Shield Oak & Dark Ash!)
    sw = PARTS_DIR / "Sword" / "export" / "textures"
    sh = PARTS_DIR / "Shield" / "export" / "textures"
    _imp("Sword_N",   sw / "T_Sword_Normal_DX.png", srgb=False, is_normal=True)
    _imp("Sword_AO",  sw / "T_Sword_AO.png",        srgb=False)
    _imp("Sword_Cav", sw / "T_Sword_Cavity.png",    srgb=False)
    _imp("Shield_Oak_BC", V4_TEX / "T_Shield_Oak_V4_BC.png",        srgb=True)
    _imp("Shield_Ash_BC", V4_TEX / "T_Shield_Ash_GrendelBane_BC.png", srgb=True)
    _imp("Shield_N",   sh / "T_Shield_Normal_DX.png", srgb=False, is_normal=True)
    _imp("Shield_AO",  sh / "T_Shield_AO.png",        srgb=False)
    _imp("Shield_Cav", sh / "T_Shield_Cavity.png",    srgb=False)

    # 4. CC0 2K detail maps for Sword, Shield & Pedestal
    for cid in ("steel_forged", "steel_dark", "iron_worn", "gold_ornate", "leather_saddle", "leather_worn", "wood_dark", "stone_pedestal"):
        info = resolve_cc0_pbr(cid)
        if info.get("color"):
            tex[f"CC0_{cid}_BC"] = mcu.import_texture(Path(info["color"]), UE_TEX_CC0, f"T_CC0_{cid}_BC", "BC")
        if info.get("roughness"):
            tex[f"CC0_{cid}_R"] = mcu.import_texture(Path(info["roughness"]), UE_TEX_CC0, f"T_CC0_{cid}_R", "LINEAR")
        if info.get("normal_dx"):
            tex[f"CC0_{cid}_N"] = mcu.import_texture(Path(info["normal_dx"]), UE_TEX_CC0, f"T_CC0_{cid}_N", "NORMAL_DX")
        elif info.get("normal_gl"):
            tex[f"CC0_{cid}_N"] = mcu.import_texture(Path(info["normal_gl"]), UE_TEX_CC0, f"T_CC0_{cid}_N", "NORMAL_GL")

    mcu.log(TAG, f"Imported {len(tex)} V4 textures (100% never_stream & VT disabled)")
    return tex


def build_v4_master_materials(tex):
    mp = u.MaterialProperty
    msm = u.MaterialShadingModel
    st = u.MaterialSamplerType
    cmot = u.CustomMaterialOutputType
    masters = {}

    # -------------------------------------------------------------------------
    # 1. M_Mod_TripoPBR — Zero-Blur Per-Pixel 4K Baked PBR Master (BC + NormalDX + Roughness + Metallic + AO + Grazing Sheen + CPD 12/13/14!)
    # -------------------------------------------------------------------------
    m_tp = mcu.begin_mat(UE_MATS, "M_Mod_TripoPBR", two_sided=True, skel=True)
    g = mcu.MatGraph(m_tp)
    uv0 = g.uv(0, -1080, 0)
    t_bc = g.tex2d("BakedBC",     st.SAMPLERTYPE_COLOR,  tex["White"],      -780, -380); g.conn(uv0, "", t_bc, "UVs")
    t_ao = g.tex2d("BakedAO",     st.SAMPLERTYPE_MASKS,  tex["White"],      -780, -160); g.conn(uv0, "", t_ao, "UVs")
    t_r  = g.tex2d("BakedRough",  st.SAMPLERTYPE_MASKS,  tex["MidGray"],    -780,   40); g.conn(uv0, "", t_r,  "UVs")
    t_m  = g.tex2d("BakedMetal",  st.SAMPLERTYPE_MASKS,  tex["Black"],      -780,  240); g.conn(uv0, "", t_m,  "UVs")
    t_n  = g.tex2d("BakedNormal", st.SAMPLERTYPE_NORMAL, tex["FlatNormal"], -780,  460); g.conn(uv0, "", t_n,  "UVs")

    p_tint = g.vector("BaseColorTint", (1.06, 1.04, 1.02, 1.0), -460, -420)
    p_des  = g.scalar("Desaturate", 0.0, -460, -280)
    p_aos  = g.scalar("AOStrength", 0.62, -460, -180)
    p_rimc = g.vector("RimTint", (0.35, 0.24, 0.14, 1.0), -460, -60)
    p_rims = g.scalar("RimStrength", 0.0, -460, 60)
    p_rmin = g.scalar("RoughMin", 0.24, -460, 160)
    p_rmax = g.scalar("RoughMax", 0.92, -460, 260)
    p_mscl = g.scalar("MetallicScale", 1.0, -460, 360)
    p_spec = g.scalar("Specular", 0.42, -460, 460)
    p_nstr = g.scalar("NormalStrength", 1.15, -460, 560)

    c_bc = g.custom(
        "TripoPBR_BC", cmot.CMOT_FLOAT3, ("BC", "Tint", "Desat", "AO", "AOStr", "RimC", "RimS"),
        """
        float3 c = BC.rgb;
        float luma = dot(c, float3(0.2126, 0.7152, 0.0722));
        c = lerp(c, float3(luma, luma, luma), saturate(Desat)) * Tint.rgb;
        float ao_f = lerp(0.32, 1.0, pow(saturate(AO), 1.08));
        c *= lerp(1.0, ao_f, saturate(AOStr));
        float ndv = saturate(dot(normalize(Parameters.WorldNormal), normalize(Parameters.CameraVector)));
        c += RimC.rgb * (pow(1.0 - ndv, 3.2) * saturate(RimS));
        return saturate(c);
        """, -180, -220,
    )
    g.conn(t_bc, "RGB", c_bc, "BC"); g.conn(p_tint, "RGBA", c_bc, "Tint"); g.conn(p_des, "", c_bc, "Desat")
    g.conn(t_ao, "R", c_bc, "AO"); g.conn(p_aos, "", c_bc, "AOStr")
    g.conn(p_rimc, "RGBA", c_bc, "RimC"); g.conn(p_rims, "", c_bc, "RimS")

    c_r = g.custom("TripoPBR_Rough", cmot.CMOT_FLOAT1, ("RIn", "RMin", "RMax"),
                   "return clamp(lerp(RMin, RMax, saturate(RIn)), 0.14, 0.98);", -180, 120)
    g.conn(t_r, "R", c_r, "RIn"); g.conn(p_rmin, "", c_r, "RMin"); g.conn(p_rmax, "", c_r, "RMax")

    c_m = g.custom("TripoPBR_Metal", cmot.CMOT_FLOAT1, ("MIn", "MScl"),
                   "return saturate(MIn * MScl);", -180, 260)
    g.conn(t_m, "R", c_m, "MIn"); g.conn(p_mscl, "", c_m, "MScl")

    c_n = g.custom("TripoPBR_Norm", cmot.CMOT_FLOAT3, ("N", "S"),
                   "return normalize(float3(N.xy * S, max(0.08, N.z)));", -180, 480)
    g.conn(t_n, "RGB", c_n, "N"); g.conn(p_nstr, "", c_n, "S")

    g.prop(c_m, "", mp.MP_METALLIC)
    g.prop(p_spec, "", mp.MP_SPECULAR)
    g.prop(c_r, "", mp.MP_ROUGHNESS)
    g.prop(c_n, "", mp.MP_NORMAL)
    masters["TripoPBR"] = attach_cpd_with_mask(m_tp, c_bc, "", hit_rim_scale=1.0, hit_rim_exp=4.0)

    # -------------------------------------------------------------------------
    # 1B. M_Mod_ArmorTripo — V11.1 100% UE5-COMPILE-SAFE 3-AXIS BOX-UV1 4-IN-1 DARK GUNMETAL CHAINMAIL!
    #     UVMap_Fabric (UV1) carries bind-pose 3-axis orthogonal box/triplanar projection baked in Blender:
    #     ZERO shoulder barcode stretching, ZERO center-chest chevron seam, ZERO shader compile failure!
    # -------------------------------------------------------------------------
    m_at = mcu.begin_mat(UE_MATS, "M_Mod_ArmorTripo", two_sided=True, skel=True)
    g = mcu.MatGraph(m_at)
    uv0_a = g.uv(0, -1480, -160)
    uv1_a = g.uv(1, -1480, 320)
    p_mtile = g.scalar("MailTileScale", 1.0, -1480, 520)
    uv1_t = g.expr(u.MaterialExpressionMultiply, -1180, 380)
    g.conn(uv1_a, "", uv1_t, "A"); g.conn(p_mtile, "", uv1_t, "B")

    t_abc = g.tex2d("BakedBC",      st.SAMPLERTYPE_COLOR,  tex["ArmorUpper_BC"],      -860, -480); g.conn(uv0_a, "", t_abc, "UVs")
    t_aao = g.tex2d("BakedAO",      st.SAMPLERTYPE_MASKS,  tex["ArmorUpper_MacroAO"], -860, -280); g.conn(uv0_a, "", t_aao, "UVs")
    t_ar  = g.tex2d("BakedRough",   st.SAMPLERTYPE_MASKS,  tex["ArmorUpper_R"],      -860,  -80); g.conn(uv0_a, "", t_ar,  "UVs")
    t_am  = g.tex2d("BakedMetal",   st.SAMPLERTYPE_MASKS,  tex["ArmorUpper_M"],      -860,  120); g.conn(uv0_a, "", t_am,  "UVs")
    t_an  = g.tex2d("BakedNormal",  st.SAMPLERTYPE_NORMAL, tex["ArmorUpper_N"],      -860,  320); g.conn(uv0_a, "", t_an,  "UVs")
    t_cmk = g.tex2d("ChainmailMask",st.SAMPLERTYPE_MASKS,  tex["ArmorUpper_CMMask"], -860,  520); g.conn(uv0_a, "", t_cmk, "UVs")
    t_grm = g.tex2d("GrimeMap",     st.SAMPLERTYPE_MASKS,  tex["ArmorUpper_Grime"],  -860,  640); g.conn(uv0_a, "", t_grm, "UVs")

    t_mbc = g.tex2d("MailBC",       st.SAMPLERTYPE_COLOR,  tex["Chainmail4in1_BC"],  -860,  760); g.conn(uv1_t, "", t_mbc, "UVs")
    t_mr  = g.tex2d("MailRough",    st.SAMPLERTYPE_MASKS,  tex["Chainmail4in1_R"],   -860,  960); g.conn(uv1_t, "", t_mr,  "UVs")
    t_mm  = g.tex2d("MailMetal",    st.SAMPLERTYPE_MASKS,  tex["Chainmail4in1_M"],   -860, 1160); g.conn(uv1_t, "", t_mm,  "UVs")
    t_mn  = g.tex2d("MailNormal",   st.SAMPLERTYPE_NORMAL, tex["Chainmail4in1_N"],   -860, 1360); g.conn(uv1_t, "", t_mn,  "UVs")

    p_atint = g.vector("BaseColorTint", (1.02, 1.01, 0.99, 1.0), -520, -440)
    p_aaos  = g.scalar("AOStrength", 0.66, -520, -280)
    p_amstr = g.scalar("MailBlend", 0.98, -520, -160)
    p_ammsc = g.scalar("MailMetalScale", 0.48, -520, -100)
    p_armin = g.scalar("RoughMin", 0.46, -520, -40)
    p_armax = g.scalar("RoughMax", 0.72, -520,  60)
    p_anstr = g.scalar("NormalStrength", 1.15, -520, 220)
    p_mnstr = g.scalar("MailNormalStrength", 1.85, -520, 340)

    c_abc = g.custom(
        "ArmorTripoV5_BC", cmot.CMOT_FLOAT3, ("BBC", "MBC", "Mask", "MBlend", "Tint", "AO", "AOStr", "Grime"),
        """
        float m = saturate(Mask) * saturate(MBlend);
        float gr = lerp(0.76, 1.12, saturate(Grime));
        float3 mail_col = MBC.rgb * gr;
        float3 c = lerp(BBC.rgb, mail_col, m) * Tint.rgb;
        float ao_f = lerp(0.32, 1.0, pow(saturate(AO), 1.05));
        c *= lerp(1.0, ao_f, saturate(AOStr));
        return saturate(c);
        """, -180, -240,
    )
    g.conn(t_abc, "RGB", c_abc, "BBC"); g.conn(t_mbc, "RGB", c_abc, "MBC")
    g.conn(t_cmk, "R", c_abc, "Mask"); g.conn(p_amstr, "", c_abc, "MBlend")
    g.conn(p_atint, "RGBA", c_abc, "Tint"); g.conn(t_aao, "R", c_abc, "AO"); g.conn(p_aaos, "", c_abc, "AOStr")
    g.conn(t_grm, "R", c_abc, "Grime")

    c_ar = g.custom("ArmorTripoV5_R", cmot.CMOT_FLOAT1, ("BR", "MR", "Mask", "MBlend", "RMin", "RMax"),
                    "float m = saturate(Mask)*saturate(MBlend); float rv_m = clamp(lerp(RMin, RMax, saturate(MR)), 0.34, 0.94); float rv_b = clamp(lerp(0.68, 0.90, saturate(BR)), 0.56, 0.96); return lerp(rv_b, rv_m, m);", -180, 60)
    g.conn(t_ar, "R", c_ar, "BR"); g.conn(t_mr, "R", c_ar, "MR"); g.conn(t_cmk, "R", c_ar, "Mask")
    g.conn(p_amstr, "", c_ar, "MBlend"); g.conn(p_armin, "", c_ar, "RMin"); g.conn(p_armax, "", c_ar, "RMax")

    c_am = g.custom("ArmorTripoV5_M", cmot.CMOT_FLOAT1, ("BM", "MM", "Mask", "MBlend", "MScale"),
                    "float m = saturate(Mask)*saturate(MBlend); return saturate(lerp(saturate(BM)*0.92, saturate(MM)*saturate(MScale), m));", -180, 220)
    g.conn(t_am, "R", c_am, "BM"); g.conn(t_mm, "R", c_am, "MM"); g.conn(t_cmk, "R", c_am, "Mask"); g.conn(p_amstr, "", c_am, "MBlend"); g.conn(p_ammsc, "", c_am, "MScale")

    c_an = g.custom(
        "ArmorTripoV5_N", cmot.CMOT_FLOAT3, ("BN", "MN", "Mask", "MBlend", "SB", "SM"),
        """
        float m = saturate(Mask)*saturate(MBlend);
        float3 n1 = normalize(float3(BN.xy * SB, max(0.08, BN.z)));
        float3 n2 = normalize(float3(MN.xy * SM, max(0.08, MN.z)));
        // V5.1: DIRECTLY replace wavy Tripo zebra normal with pure razor-sharp 4-in-1 ring normal inside ChainmailMask!
        return normalize(lerp(n1, n2, m));
        """, -180, 420,
    )
    g.conn(t_an, "RGB", c_an, "BN"); g.conn(t_mn, "RGB", c_an, "MN"); g.conn(t_cmk, "R", c_an, "Mask")
    g.conn(p_amstr, "", c_an, "MBlend"); g.conn(p_anstr, "", c_an, "SB"); g.conn(p_mnstr, "", c_an, "SM")

    g.prop(c_am, "", mp.MP_METALLIC); g.prop(g.scalar("Specular", 0.42, -180, 320), "", mp.MP_SPECULAR)
    g.prop(c_ar, "", mp.MP_ROUGHNESS); g.prop(c_an, "", mp.MP_NORMAL)
    masters["ArmorTripo"] = attach_cpd_with_mask(m_at, c_abc, "", hit_metal_boost=0.55, hit_rim_scale=1.18, hit_rim_exp=3.8)

    # -------------------------------------------------------------------------
    # 1C. M_Mod_HairCards — V6 Multi-Strand Kajiya-Kay Anisotropic Hair Shader (Kills flat clay blob!)
    # -------------------------------------------------------------------------
    m_hc = mcu.begin_mat(UE_MATS, "M_Mod_HairCards", two_sided=True, skel=True)
    g = mcu.MatGraph(m_hc)
    uv0_h = g.uv(0, -1080, 0)
    t_hbc = g.tex2d("HairBC",    st.SAMPLERTYPE_COLOR,  tex["HairCard_BC"],    -780, -340); g.conn(uv0_h, "", t_hbc, "UVs")
    t_hal = g.tex2d("HairAlpha", st.SAMPLERTYPE_MASKS,  tex["HairCard_Alpha"], -780, -140); g.conn(uv0_h, "", t_hal, "UVs")
    t_hid = g.tex2d("HairID",    st.SAMPLERTYPE_MASKS,  tex["HairCard_ID"],    -780,  160); g.conn(uv0_h, "", t_hid, "UVs")
    t_hn  = g.tex2d("HairNorm",  st.SAMPLERTYPE_NORMAL, tex["HairCard_N"],     -780,  380); g.conn(uv0_h, "", t_hn,  "UVs")

    p_hroot = g.vector("RootColor", (0.032, 0.009, 0.003, 1.0), -460, -320)
    p_htip  = g.vector("TipColor",  (0.195, 0.068, 0.018, 1.0), -460, -160)
    p_hspec = g.scalar("AnisoSpecStr", 0.22, -460, 0)
    c_hbc = g.custom(
        "HairCardsV6_KajiyaKay", cmot.CMOT_FLOAT3, ("UV", "BC", "ID", "RCol", "TCol", "AStr"),
        """
        // V11.1 Multi-Strand Kajiya-Kay Anisotropic Hair (BC is pure neutral grayscale -> Root/TipColor hits EXACT unified chestnut-auburn!)
        float t = saturate(UV.y);
        float id_v = saturate(ID);
        float3 base_s = BC.rgb * lerp(RCol.rgb, TCol.rgb, pow(t, 0.55)) * (0.76 + 0.48 * id_v);
        float3 N = normalize(Parameters.WorldNormal);
        float3 V = normalize(Parameters.CameraVector);
        float3 L = normalize(float3(0.55, 0.35, 0.76));
        float3 H = normalize(L + V);
        float3 tx = cross(N, float3(1.0, 0.15, 0.0));
        float3 T = (dot(tx, tx) > 0.0025) ? normalize(tx) : float3(0, 1, 0);
        float3 T1 = normalize(T + N * ((id_v - 0.5) * 0.24 - 0.12));
        float3 T2 = normalize(T + N * ((id_v - 0.5) * 0.24 + 0.14));
        float td1 = dot(T1, H);
        float td2 = dot(T2, H);
        float sin1 = sqrt(max(0.0, 1.0 - td1 * td1));
        float sin2 = sqrt(max(0.0, 1.0 - td2 * td2));
        float spec1 = pow(sin1, 48.0) * 0.14;
        float spec2 = pow(sin2, 16.0) * 0.16;
        // Copper-tinted anisotropic sheen (ZERO silver-white bleached hair glare in 03/04!)
        float3 kajiya = (TCol.rgb * 1.45 * spec1 + TCol.rgb * 1.15 * spec2) * saturate(AStr) * saturate(dot(N, L) * 0.6 + 0.4);
        return saturate(base_s + kajiya);
        """, -180, -180,
    )
    g.conn(uv0_h, "", c_hbc, "UV"); g.conn(t_hbc, "RGB", c_hbc, "BC"); g.conn(t_hid, "R", c_hbc, "ID")
    g.conn(p_hroot, "RGBA", c_hbc, "RCol"); g.conn(p_htip, "RGBA", c_hbc, "TCol"); g.conn(p_hspec, "", c_hbc, "AStr")
    g.prop(g.scalar("Roughness", 0.84, -180, 120), "", mp.MP_ROUGHNESS)
    g.prop(g.scalar("Specular", 0.04, -180, 220), "", mp.MP_SPECULAR)
    g.prop(g.scalar("Metallic", 0.0, -180, 320), "", mp.MP_METALLIC)
    c_hn = g.custom("HairV6Norm", cmot.CMOT_FLOAT3, ("N",), "return normalize(float3(N.xy * 1.65, max(0.08, N.z)));", -180, 380)
    g.conn(t_hn, "RGB", c_hn, "N")
    g.prop(c_hn, "", mp.MP_NORMAL)
    masters["HairCards"] = attach_cpd_with_mask(m_hc, c_hbc, "", t_hal, "R", clip_value=0.22, hit_rim_scale=0.55, hit_rim_exp=4.4)

    # -------------------------------------------------------------------------
    # 1D. M_Mod_FurCards — V9 Matte Silhouette Wolf/Bear Fur-Tuft Cards (ZERO hair glare, 1:1 matte color match to CloakFur!)
    # -------------------------------------------------------------------------
    m_fc = mcu.begin_mat(UE_MATS, "M_Mod_FurCards", two_sided=True, skel=True)
    g = mcu.MatGraph(m_fc)
    uv0_f = g.uv(0, -1080, 0)
    t_fbc = g.tex2d("FurBC",    st.SAMPLERTYPE_COLOR,  tex["FurCard_WK_BC"], -780, -240); g.conn(uv0_f, "", t_fbc, "UVs")
    t_fal = g.tex2d("FurAlpha", st.SAMPLERTYPE_MASKS,  tex["FurCard_V9_Al"], -780,   40); g.conn(uv0_f, "", t_fal, "UVs")
    t_fn  = g.tex2d("FurNorm",  st.SAMPLERTYPE_NORMAL, tex["FurCard_V9_N"],  -780,  280); g.conn(uv0_f, "", t_fn,  "UVs")
    p_ftint = g.vector("BaseColorTint", (0.92, 0.88, 0.84, 1.0), -460, -220)
    c_fbc = g.custom("FurCardV9_BC", cmot.CMOT_FLOAT3, ("BC", "Tint"), "return saturate(BC.rgb * Tint.rgb);", -180, -180)
    g.conn(t_fbc, "RGB", c_fbc, "BC"); g.conn(p_ftint, "RGBA", c_fbc, "Tint")
    g.prop(g.scalar("Roughness", 0.95, -180, 80), "", mp.MP_ROUGHNESS)
    g.prop(g.scalar("Specular", 0.02, -180, 180), "", mp.MP_SPECULAR)
    g.prop(g.scalar("Metallic", 0.0, -180, 280), "", mp.MP_METALLIC)
    c_fn = g.custom("FurCardV9_N", cmot.CMOT_FLOAT3, ("N",), "return normalize(float3(N.xy * 0.65, max(0.16, N.z)));", -180, 340)
    g.conn(t_fn, "RGB", c_fn, "N"); g.prop(c_fn, "", mp.MP_NORMAL)
    masters["FurCards"] = attach_cpd_with_mask(m_fc, c_fbc, "", t_fal, "R", clip_value=0.34, hit_rim_scale=0.45, hit_rim_exp=4.4)

    # -------------------------------------------------------------------------
    # 2. M_Mod_Skin — Natural Weathered Nordic MetaHuman Skin (Subtle SSS, ZERO orange spray-tan!)
    # -------------------------------------------------------------------------
    m_skin = mcu.begin_mat(UE_MATS, "M_Mod_Skin", two_sided=False, shading_model=msm.MSM_SUBSURFACE, skel=True, morph=True)
    g = mcu.MatGraph(m_skin)
    uv0_s = g.uv(0, -960, 0)
    t_sbc  = g.tex2d("BaseColor",    st.SAMPLERTYPE_COLOR,  tex["Head_BC"],  -700, -340); g.conn(uv0_s, "", t_sbc, "UVs")
    t_sao  = g.tex2d("BakedAO",      st.SAMPLERTYPE_MASKS,  tex["Head_AO"],  -700, -120); g.conn(uv0_s, "", t_sao, "UVs")
    t_scav = g.tex2d("BakedCavity",  st.SAMPLERTYPE_MASKS,  tex["Head_Cav"], -700,   60); g.conn(uv0_s, "", t_scav, "UVs")
    t_sr   = g.tex2d("RoughnessMap", st.SAMPLERTYPE_MASKS,  tex["Head_R"],   -700,  220); g.conn(uv0_s, "", t_sr, "UVs")
    t_smk  = g.tex2d("BodyHideMask", st.SAMPLERTYPE_MASKS,  tex["White"],    -700,  380); g.conn(uv0_s, "", t_smk, "UVs")
    t_sn   = g.tex2d("BakedNormal",  st.SAMPLERTYPE_NORMAL, tex["Head_N"],   -700,  580); g.conn(uv0_s, "", t_sn, "UVs")

    p_alb  = g.scalar("AlbedoScale", 0.96, -460, -340)
    p_ao_s = g.scalar("AOStrength", 0.56, -460, -240)
    p_rmin = g.scalar("RoughnessMin", 0.40, -460, 80)
    p_rmax = g.scalar("RoughnessMax", 0.74, -460, 180)
    p_spec = g.scalar("Specular", 0.40, -460, 260)
    p_ns   = g.scalar("NormalStrength", 1.32, -460, 520)
    p_sss  = g.vector("SubsurfaceColor", (0.042, 0.014, 0.008, 1.0), -460, 360)
    p_des  = g.scalar("SkinDesaturate", 0.08, -460, -120)

    c_sbc = g.custom(
        "SkinV4BC", cmot.CMOT_FLOAT3, ("BC", "AO", "Cav", "AOStr", "AlbScale", "Desat"),
        """
        float ao_f  = lerp(0.54, 1.0, pow(saturate(AO), 1.05));
        float cav_f = lerp(0.76, 1.04, saturate(Cav));
        float3 col = BC.rgb;
        float lm = dot(col, float3(0.2126, 0.7152, 0.0722));
        col = lerp(col, float3(lm, lm, lm), saturate(Desat));
        return saturate(col * AlbScale * lerp(1.0, ao_f, saturate(AOStr)) * cav_f);
        """, -240, -180,
    )
    g.conn(t_sbc, "RGB", c_sbc, "BC"); g.conn(t_sao, "R", c_sbc, "AO"); g.conn(t_scav, "R", c_sbc, "Cav")
    g.conn(p_ao_s, "", c_sbc, "AOStr"); g.conn(p_alb, "", c_sbc, "AlbScale"); g.conn(p_des, "", c_sbc, "Desat")
    c_sr = g.custom("SkinV4Rough", cmot.CMOT_FLOAT1, ("RIn", "RMin", "RMax"), "return clamp(RIn, RMin, RMax);", -240, 80)
    g.conn(t_sr, "R", c_sr, "RIn"); g.conn(p_rmin, "", c_sr, "RMin"); g.conn(p_rmax, "", c_sr, "RMax")
    g.prop(c_sr, "", mp.MP_ROUGHNESS)
    g.prop(p_spec, "", mp.MP_SPECULAR)
    c_sss = g.custom("SkinV4SSS", cmot.CMOT_FLOAT3, ("SSSCol", "RIn"),
                     "float hm = 1.0 - smoothstep(0.58, 0.72, saturate(RIn)); return SSSCol.rgb * hm;", -240, 290)
    g.conn(p_sss, "RGBA", c_sss, "SSSCol"); g.conn(t_sr, "R", c_sss, "RIn")
    g.prop(c_sss, "", mp.MP_SUBSURFACE_COLOR)
    g.prop(g.scalar("SubsurfaceOpacity", 0.995, -240, 400), "", mp.MP_OPACITY)
    c_sn = g.custom("SkinV4Norm", cmot.CMOT_FLOAT3, ("N", "Str"), "return normalize(float3(N.xy * Str, max(0.08, N.z)));", -240, 520)
    g.conn(t_sn, "RGB", c_sn, "N"); g.conn(p_ns, "", c_sn, "Str")
    g.prop(c_sn, "", mp.MP_NORMAL)
    masters["Skin"] = attach_cpd_with_mask(m_skin, c_sbc, "", t_smk, "R", hit_rim_scale=0.88, hit_rim_exp=3.8)

    # -------------------------------------------------------------------------
    # 3. Real MetaHuman Eye Stack (ZERO Emissive Glow -> Alive Realistic Steel-Blue Eyes!)
    # -------------------------------------------------------------------------
    m_eye = mcu.begin_mat(UE_MATS, "M_Mod_Eye", two_sided=False, skel=True, morph=False)
    g = mcu.MatGraph(m_eye)
    uv0_e = g.uv(0, -760, -120)
    t_eye = g.tex2d("EyeIrisBC", st.SAMPLERTYPE_COLOR, tex["Eye_BC"], -520, -120); g.conn(uv0_e, "", t_eye, "UVs")
    g.prop(g.scalar("Roughness", 0.14, -280, 140), "", mp.MP_ROUGHNESS)
    g.prop(g.scalar("Specular", 0.30, -280, 260), "", mp.MP_SPECULAR)
    masters["Eye"] = attach_cpd_with_mask(m_eye, t_eye, "RGB", hit_rim_scale=0.0, hit_rim_exp=6.0)

    m_eshell = mcu.begin_mat(UE_MATS, "M_Mod_EyeShell", two_sided=False, skel=True, morph=False)
    g = mcu.MatGraph(m_eshell)
    # V37 Subtle wet corneal glass (`Specular=0.38`, `CorneaOp <= 0.10` -> ZERO white mirror-bulb glare on WarKing eyes at 55-deg board camera! Kills Opus P0-1 & Gemini P1-6!)
    p_es = g.vector("ShellColor", (0.04, 0.05, 0.06, 1.0), -260, -160)
    c_esop = g.custom("CorneaOp", cmot.CMOT_FLOAT1, (),
                      "float ndv = saturate(dot(normalize(Parameters.WorldNormal), normalize(Parameters.CameraVector))); return lerp(0.008, 0.095, pow(1.0 - ndv, 5.0));", -260, 40)
    g.prop(g.scalar("Roughness", 0.06, -260, 160), "", mp.MP_ROUGHNESS)
    g.prop(g.scalar("Specular", 0.38, -260, 260), "", mp.MP_SPECULAR)
    masters["EyeShell"] = attach_cpd_translucent(m_eshell, p_es, "RGB", c_esop, "", hit_rim_scale=0.0)

    m_eedge = mcu.begin_mat(UE_MATS, "M_Mod_EyeEdge", two_sided=False, skel=True, morph=False)
    g = mcu.MatGraph(m_eedge)
    p_ee = g.vector("TearColor", (0.40, 0.25, 0.22, 1.0), -260, -160)
    p_eeop = g.scalar("TearOpacity", 0.22, -260, 40)
    g.prop(g.scalar("Roughness", 0.04, -260, 160), "", mp.MP_ROUGHNESS)
    g.prop(g.scalar("Specular", 0.92, -260, 260), "", mp.MP_SPECULAR)
    masters["EyeEdge"] = attach_cpd_translucent(m_eedge, p_ee, "RGB", p_eeop, "", hit_rim_scale=0.0)

    m_lash = mcu.begin_mat(UE_MATS, "M_Mod_Eyelashes", two_sided=True, skel=True)
    g = mcu.MatGraph(m_lash)
    uv0_l = g.uv(0, -760, 0)
    t_lash = g.tex2d("LashAlpha", st.SAMPLERTYPE_MASKS, tex["Eyelash_Alpha"], -520, -80); g.conn(uv0_l, "", t_lash, "UVs")
    p_lcol = g.vector("LashTint", (0.028, 0.012, 0.006, 1.0), -260, -180)
    g.prop(g.scalar("Roughness", 0.56, -260, 40), "", mp.MP_ROUGHNESS)
    g.prop(g.scalar("Specular", 0.20, -260, 140), "", mp.MP_SPECULAR)
    masters["Eyelashes"] = attach_cpd_with_mask(m_lash, p_lcol, "RGB", t_lash, "R", clip_value=0.30, hit_rim_scale=0.20)

    # -------------------------------------------------------------------------
    # 4. Dual-UV Weapon & Pedestal Master (M_Mod_PropPBR: Sword, V4 Center-Grip Shield, Pedestal)
    # -------------------------------------------------------------------------
    def _build_prop_pbr(name, two_sided=True, default_met=0.0, default_spec=0.35, default_rmin=0.35, default_rmax=0.75,
                        hit_metal_boost=0.0, hit_rim_scale=1.0, hit_rim_exp=4.2):
        mat = mcu.begin_mat(UE_MATS, name, two_sided=two_sided, skel=True)
        g = mcu.MatGraph(mat)
        uv0 = g.uv(0, -1550, -140)
        uv1 = g.uv(1, -1550, 320)
        p_use1 = g.scalar("UseUV1ForBase", 0.0, -1550, -320)
        p_bu = g.scalar("BaseTileU", 1.0, -1550, -20)
        p_bv = g.scalar("BaseTileV", 1.0, -1550,  80)
        c_uvb = g.custom(f"{name}_BUV", cmot.CMOT_FLOAT2, ("UV0", "UV1", "Use1", "TU", "TV"),
                         "float2 uv = (Use1 > 0.5) ? UV1 : UV0; return float2(uv.x * TU, uv.y * TV);", -1280, -120)
        g.conn(uv0, "", c_uvb, "UV0"); g.conn(uv1, "", c_uvb, "UV1")
        g.conn(p_use1, "", c_uvb, "Use1"); g.conn(p_bu, "", c_uvb, "TU"); g.conn(p_bv, "", c_uvb, "TV")
        p_tile = g.scalar("TileScale", 3.5, -1420, 460)
        uv1_t = g.expr(u.MaterialExpressionMultiply, -1180, 360)
        g.conn(uv1, "", uv1_t, "A"); g.conn(p_tile, "", uv1_t, "B")

        t_bbc  = g.tex2d("BakedBC",      st.SAMPLERTYPE_COLOR,  tex["White"],      -900, -440); g.conn(c_uvb, "", t_bbc, "UVs")
        t_bao  = g.tex2d("BakedAO",      st.SAMPLERTYPE_MASKS,  tex["White"],      -900, -220); g.conn(uv0,   "", t_bao, "UVs")
        t_bcav = g.tex2d("BakedCavity",  st.SAMPLERTYPE_MASKS,  tex["MidGray"],    -900,    0); g.conn(uv0,   "", t_bcav, "UVs")
        t_bn   = g.tex2d("BakedNormal",  st.SAMPLERTYPE_NORMAL, tex["FlatNormal"], -900,  220); g.conn(uv0,   "", t_bn,  "UVs")
        t_dbc  = g.tex2d("DetailBC",     st.SAMPLERTYPE_COLOR,  tex["White"],      -900,  460); g.conn(uv1_t, "", t_dbc, "UVs")
        t_dr   = g.tex2d("DetailRough",  st.SAMPLERTYPE_MASKS,  tex["MidGray"],    -900,  680); g.conn(uv1_t, "", t_dr,  "UVs")
        t_dn   = g.tex2d("DetailNormal", st.SAMPLERTYPE_NORMAL, tex["FlatNormal"], -900,  900); g.conn(uv1_t, "", t_dn,  "UVs")

        p_tint = g.vector("BaseColorTint", (1, 1, 1, 1), -600, -480)
        p_dbcs = g.scalar("DetailBCStr", 0.5, -600, -320)
        p_aos  = g.scalar("AOStrength", 0.72, -600, -200)
        p_cavs = g.scalar("CavityStrength", 0.50, -600, -100)
        p_met  = g.scalar("Metallic", default_met, -600, 40)
        p_spec = g.scalar("Specular", default_spec, -600, 140)
        p_rmin = g.scalar("RoughMin", default_rmin, -600, 240)
        p_rmax = g.scalar("RoughMax", default_rmax, -600, 340)
        p_bns  = g.scalar("BakedNormalStrength", 1.0, -600, 480)
        p_dns  = g.scalar("DetailNormalStrength", 0.45, -600, 580)

        c_bc = g.custom(
            f"{name}_BC", cmot.CMOT_FLOAT3, ("BBC", "DBC", "DBCStr", "Tint", "AO", "AOStr", "Cav", "CavStr"),
            """
            float3 col = BBC.rgb * lerp(float3(1,1,1), DBC.rgb, saturate(DBCStr)) * Tint.rgb;
            col *= lerp(1.0, pow(saturate(AO), 1.12), saturate(AOStr));
            col *= lerp(1.0, 0.70 + 0.60 * saturate(Cav), saturate(CavStr));
            return saturate(col);
            """, -220, -220,
        )
        g.conn(t_bbc, "RGB", c_bc, "BBC"); g.conn(t_dbc, "RGB", c_bc, "DBC"); g.conn(p_dbcs, "", c_bc, "DBCStr")
        g.conn(p_tint, "RGBA", c_bc, "Tint"); g.conn(t_bao, "R", c_bc, "AO"); g.conn(p_aos, "", c_bc, "AOStr")
        g.conn(t_bcav, "R", c_bc, "Cav"); g.conn(p_cavs, "", c_bc, "CavStr")

        c_r = g.custom(f"{name}_R", cmot.CMOT_FLOAT1, ("DR", "RMin", "RMax"),
                       "return clamp(lerp(RMin, RMax, saturate(DR)), 0.14, 0.98);", -220, 140)
        g.conn(t_dr, "R", c_r, "DR"); g.conn(p_rmin, "", c_r, "RMin"); g.conn(p_rmax, "", c_r, "RMax")
        c_n = g.custom(
            f"{name}_N", cmot.CMOT_FLOAT3, ("N1", "N2", "S1", "S2"),
            "float3 n1=normalize(float3(N1.xy*S1,max(0.06,N1.z))); float3 n2=normalize(float3(N2.xy*S2,max(0.06,N2.z))); float3 t=n1+float3(0,0,1); float3 u=n2*float3(-1,-1,1); return normalize(t*dot(t,u)/max(t.z,0.001)-u);",
            -220, 440,
        )
        g.conn(t_bn, "RGB", c_n, "N1"); g.conn(t_dn, "RGB", c_n, "N2")
        g.conn(p_bns, "", c_n, "S1"); g.conn(p_dns, "", c_n, "S2")
        g.prop(p_met, "", mp.MP_METALLIC); g.prop(p_spec, "", mp.MP_SPECULAR)
        g.prop(c_r, "", mp.MP_ROUGHNESS); g.prop(c_n, "", mp.MP_NORMAL)
        return attach_cpd_with_mask(mat, c_bc, "", hit_metal_boost=hit_metal_boost, hit_rim_scale=hit_rim_scale, hit_rim_exp=hit_rim_exp)

    masters["Armor"]   = _build_prop_pbr("M_Mod_Armor",   default_met=0.88, default_spec=0.55, default_rmin=0.28, default_rmax=0.56, hit_metal_boost=0.65)
    masters["Leather"] = _build_prop_pbr("M_Mod_Leather", default_met=0.0,  default_spec=0.26, default_rmin=0.52, default_rmax=0.82)
    masters["Wood"]    = _build_prop_pbr("M_Mod_Wood",    default_met=0.0,  default_spec=0.18, default_rmin=0.66, default_rmax=0.88, hit_rim_scale=0.68, hit_rim_exp=4.2)
    masters["Stone"]   = _build_prop_pbr("M_Mod_Stone",   two_sided=False, default_met=0.18, default_spec=0.24, default_rmin=0.50, default_rmax=0.64, hit_rim_scale=0.0)
    mcu.log(TAG, f"Compiled {len(masters)} V4 Master Materials!")
    return masters


def import_all_meshes_and_anims():
    mcu.purge_old_mesh_and_anim_assets(UE_MESHES, UE_ANIMS)
    body_sk = mcu.import_fbx(FBX_DIR / "SK_Beowulf_Body.fbx", UE_MESHES, "SK_Beowulf_Body", "skeletal", create_phys=True)
    mcu.ensure_lod0_lock(body_sk)
    shared_skel = body_sk.get_editor_property("skeleton")

    sk_meshes = {"Body": body_sk}
    for key in ("Eye_L", "Eye_R", "EyeShell", "EyeEdge", "Eyelashes", "HairBare", "HairUnderHelm", "Helmet", "Armor", "Cloak", "CloakFurCards"):
        fname = f"SK_Beowulf_{key}"
        sk = mcu.import_fbx(FBX_DIR / f"{fname}.fbx", UE_MESHES, fname, "skeletal", skeleton=shared_skel, create_phys=False)
        mcu.ensure_lod0_lock(sk)
        sk_meshes[key] = sk

    sm_meshes = {}
    for sm_name in ("SM_Beowulf_Sword", "SM_Beowulf_Shield", "SM_Beowulf_Pedestal", "SM_Beowulf_EmberFlake"):
        sm = mcu.import_fbx(FBX_DIR / f"{sm_name}.fbx", UE_MESHES, sm_name, "static")
        sm_meshes[sm_name] = sm

    anims = {}
    for aname in (
        "Anim_Beowulf_Idle", "Anim_Beowulf_WalkCycle", "Anim_Beowulf_LungeAttack",
        "Anim_Beowulf_HitReact", "Anim_Beowulf_DefenseBlock", "Anim_Beowulf_DeathSettle", "Anim_Beowulf_Victory",
    ):
        anims[aname] = mcu.import_fbx(FBX_DIR / f"{aname}.fbx", UE_ANIMS, aname, "anim", skeleton=shared_skel)
    return sk_meshes, sm_meshes, anims


def build_v4_skins(masters, tex):
    def mi_tripo(name, prefix, bc_key=None, tint=(1.06, 1.04, 1.02), desat=0.0, ao_s=0.60,
                 rmin=0.26, rmax=0.90, mscl=1.0, spec=0.42, nstr=1.16,
                 rim_c=(0.35, 0.24, 0.14), rim_s=0.0, hit_rim_s=1.0, hit_mb=0.0):
        return mcu.make_mi(
            UE_MIS, name, masters["TripoPBR"],
            vectors={"BaseColorTint": (*tint, 1.0), "RimTint": (*rim_c, 1.0)},
            scalars={
                "Desaturate": desat, "AOStrength": ao_s, "RoughMin": rmin, "RoughMax": rmax,
                "MetallicScale": mscl, "Specular": spec, "NormalStrength": nstr,
                "RimStrength": rim_s, "HitRimScale": hit_rim_s, "HitMetalBoost": hit_mb,
            },
            textures={
                "BakedBC": tex[bc_key or f"{prefix}_BC"],
                "BakedNormal": tex[f"{prefix}_N"],
                "BakedRough": tex[f"{prefix}_R"],
                "BakedMetal": tex[f"{prefix}_M"],
                "BakedAO": tex[f"{prefix}_AO"],
            },
        )

    def mi_prop(name, master_key, tint=(1, 1, 1), dbcs=0.5, ao_s=0.72, cav_s=0.50, met=0.0, spec=0.35,
                rmin=0.36, rmax=0.78, tile=3.5, bns=1.0, dns=0.42, use1=0.0, tu=1.0, tv=1.0,
                bbc="White", bao="White", bcav="MidGray", bn="FlatNormal",
                dbc="White", dr="MidGray", dn="FlatNormal", hit_mb=0.0):
        return mcu.make_mi(
            UE_MIS, name, masters[master_key],
            vectors={"BaseColorTint": (*tint, 1.0)},
            scalars={
                "DetailBCStr": dbcs, "AOStrength": ao_s, "CavityStrength": cav_s, "Metallic": met,
                "Specular": spec, "RoughMin": rmin, "RoughMax": rmax, "TileScale": tile,
                "BakedNormalStrength": bns, "DetailNormalStrength": dns,
                "UseUV1ForBase": use1, "BaseTileU": tu, "BaseTileV": tv, "HitMetalBoost": hit_mb,
            },
            textures={
                "BakedBC": tex[bbc], "BakedAO": tex[bao], "BakedCavity": tex[bcav], "BakedNormal": tex[bn],
                "DetailBC": tex[dbc], "DetailRough": tex[dr], "DetailNormal": tex[dn],
            },
        )

    # V40 1:1 FACE = ARMS = BATTLE-CALLOUSED MATTE HANDS (`Specular=0.035, RoughnessMin=0.76, NormalStrength=1.82` -> ZERO waxy/plasticky hand shine in 05! Fixes Opus P1-6!)
    head_sc    = {"AlbedoScale": 0.71, "AOStrength": 0.66, "RoughnessMin": 0.66, "RoughnessMax": 0.88, "Specular": 0.08, "NormalStrength": 1.56, "SkinDesaturate": 0.12}
    head_gb_sc = {"AlbedoScale": 0.66, "AOStrength": 0.66, "RoughnessMin": 0.66, "RoughnessMax": 0.88, "Specular": 0.08, "NormalStrength": 1.56, "SkinDesaturate": 0.48}
    body_sc    = {"AlbedoScale": 0.71, "AOStrength": 0.68, "RoughnessMin": 0.76, "RoughnessMax": 0.92, "Specular": 0.035, "NormalStrength": 1.82, "SkinDesaturate": 0.12}
    body_gb_sc = {"AlbedoScale": 0.66, "AOStrength": 0.68, "RoughnessMin": 0.76, "RoughnessMax": 0.92, "Specular": 0.035, "NormalStrength": 1.82, "SkinDesaturate": 0.48}
    mi_head = mcu.make_mi(UE_MIS, "MI_Beowulf_Head_Skin", masters["Skin"], scalars=head_sc,
                          textures={"BaseColor": tex["Head_BC"], "BakedNormal": tex["Head_N"], "BakedAO": tex["Head_AO"], "BakedCavity": tex["Head_Cav"], "RoughnessMap": tex["Head_R"], "BodyHideMask": tex["White"]})
    mi_head_gb = mcu.make_mi(UE_MIS, "MI_Beowulf_Head_GrendelBane", masters["Skin"], scalars=head_gb_sc,
                             textures={"BaseColor": tex["Head_BC"], "BakedNormal": tex["Head_N"], "BakedAO": tex["Head_AO"], "BakedCavity": tex["Head_Cav"], "RoughnessMap": tex["Head_R"], "BodyHideMask": tex["White"]})
    mi_body_wk = mcu.make_mi(UE_MIS, "MI_Beowulf_Body_WarKing", masters["Skin"], scalars=body_sc,
                             textures={"BaseColor": tex["Body_BC"], "BakedNormal": tex["Body_N"], "BakedAO": tex["Body_AO"], "BakedCavity": tex["Body_Cav"], "RoughnessMap": tex["Body_R"], "BodyHideMask": tex["HideMask_WarKing"]})
    mi_body_gb = mcu.make_mi(UE_MIS, "MI_Beowulf_Body_GrendelBane", masters["Skin"], scalars=body_gb_sc,
                             textures={"BaseColor": tex["Body_BC"], "BakedNormal": tex["Body_N"], "BakedAO": tex["Body_AO"], "BakedCavity": tex["Body_Cav"], "RoughnessMap": tex["Body_R"], "BodyHideMask": tex["HideMask_GrendelBane"]})
    mi_body_bc = mcu.make_mi(UE_MIS, "MI_Beowulf_Body_BareChampion", masters["Skin"], scalars=body_sc,
                             textures={"BaseColor": tex["Body_BC"], "BakedNormal": tex["Body_N"], "BakedAO": tex["Body_AO"], "BakedCavity": tex["Body_Cav"], "RoughnessMap": tex["Body_R"], "BodyHideMask": tex["HideMask_BareChampion"]})
    mi_eye = mcu.make_mi(UE_MIS, "MI_Beowulf_Eye_Shared", masters["Eye"])
    mi_eshell = mcu.make_mi(UE_MIS, "MI_Beowulf_EyeShell_Shared", masters["EyeShell"])
    mi_eedge = mcu.make_mi(UE_MIS, "MI_Beowulf_EyeEdge_Shared", masters["EyeEdge"])
    mi_lash = mcu.make_mi(UE_MIS, "MI_Beowulf_Eyelashes_Shared", masters["Eyelashes"])

    # V39 NATURAL TAWNY-CHESTNUT AUBURN Beard (even Fresnel HitTint rim coverage `hit_rim_s=1.18`! Fixes Opus P1-10!)
    mi_beard = mi_tripo("MI_V4_Beard", "Beard", tint=(0.88, 0.84, 0.78), desat=0.22, ao_s=0.44, rmin=0.62, rmax=0.86, mscl=0.0, spec=0.10, nstr=1.65, rim_c=(0.12, 0.07, 0.04), rim_s=0.05, hit_rim_s=1.18)
    mi_beard_gb = mi_tripo("MI_V5_S2_Beard", "Beard", bc_key="Beard_GB_BC", tint=(0.92, 0.94, 0.98), ao_s=0.48, rmin=0.60, rmax=0.86, mscl=0.0, spec=0.12, nstr=1.55, rim_c=(0.18, 0.22, 0.28), rim_s=0.05, hit_rim_s=0.45)
    mi_crown = mcu.make_mi(
        UE_MIS, "MI_V4_HairCrown", masters["TripoPBR"],
        vectors={"BaseColorTint": (0.86, 0.82, 0.78, 1.0), "RimTint": (0.06, 0.03, 0.015, 1.0)},
        scalars={"Desaturate": 0.14, "AOStrength": 0.48, "RoughMin": 0.78, "RoughMax": 0.92, "MetallicScale": 0.0, "Specular": 0.05, "NormalStrength": 1.24, "RimStrength": 0.0, "HitRimScale": 0.35},
        textures={"BakedBC": tex["HairCrown_Sph_BC"], "BakedNormal": tex["HairCrown_Sph_N"], "BakedRough": tex["MidGray"], "BakedMetal": tex["Black"], "BakedAO": tex["HairCrown_Sph_AO"]},
    )
    # V35 Rich Matte-Satin Mahogany-Auburn Hair Lock Ribbons (`AnisoSpecStr=0.025` -> ZERO bright upper-temple ridge glare at 55-deg M22! Fixes Gemini P1-4!)
    mi_hair_cards = mcu.make_mi(UE_MIS, "MI_V5_HairCards", masters["HairCards"],
                                vectors={"RootColor": (0.014, 0.0042, 0.0016, 1.0), "TipColor": (0.098, 0.036, 0.013, 1.0)},
                                scalars={"AnisoSpecStr": 0.025})
    mi_hair_cards_gb = mcu.make_mi(UE_MIS, "MI_V6_S2_HairCards", masters["HairCards"],
                                   vectors={"RootColor": (0.028, 0.030, 0.036, 1.0), "TipColor": (0.135, 0.140, 0.155, 1.0)},
                                   scalars={"AnisoSpecStr": 0.16})
    mi_s1_fur_cards = mcu.make_mi(UE_MIS, "MI_V9_S1_CloakFurCards", masters["FurCards"],
                                  vectors={"BaseColorTint": (0.96, 0.92, 0.88, 1.0)},
                                  textures={"FurBC": tex["FurCard_WK_BC"], "FurAlpha": tex["FurCard_V9_Al"], "FurNorm": tex["FurCard_V9_N"]})
    mi_s2_fur_cards = mcu.make_mi(UE_MIS, "MI_V9_S2_CloakFurCards", masters["FurCards"],
                                  vectors={"BaseColorTint": (0.94, 0.96, 1.00, 1.0)},
                                  textures={"FurBC": tex["FurCard_GB_BC"], "FurAlpha": tex["FurCard_V9_Al"], "FurNorm": tex["FurCard_V9_N"]})

    # V31 Dry Heavily-Distressed Dark-Umber Viking Leather Bracers (matches boots & `beowulf-front.png`, ZERO orange plastic sheen! Fixes Opus P1 #6 & Gemini P1-02!)
    mi_s1_bracers = mi_prop("MI_V6_S1_Bracers_Leather", "Leather", tint=(0.98, 0.96, 0.94), dbcs=0.14, ao_s=0.56, cav_s=0.0,
                            met=0.0, spec=0.06, rmin=0.74, rmax=0.95, tile=2.4, bns=1.28, dns=0.42,
                            bbc="Bracers_V11_BC", bao="Bracers_V11_AO", bcav="MidGray", bn="Bracers_V11_N",
                            dbc="CC0_leather_saddle_BC", dr="CC0_leather_saddle_R", dn="CC0_leather_saddle_N")
    mi_s2_bracers = mi_prop("MI_V6_S2_Bracers_OxbloodLeather", "Leather", tint=(1.04, 1.02, 1.02), dbcs=0.14, ao_s=0.68, cav_s=0.0,
                            met=0.0, spec=0.10, rmin=0.66, rmax=0.88, tile=2.4, bns=1.28, dns=0.42,
                            bbc="Bracers_V11_GB_BC", bao="Bracers_V11_AO", bcav="MidGray", bn="Bracers_V11_N",
                            dbc="CC0_leather_worn_BC", dr="CC0_leather_worn_R", dn="CC0_leather_worn_N")

    # V20 Rich Aged Burnished Viking Bronze Trim Bands (NOT bright yellow gold!)
    mi_s1_trim = mi_prop("MI_V8_S1_ArmorCelticTrim", "Armor", tint=(0.74, 0.66, 0.54), dbcs=0.18, ao_s=0.68, cav_s=0.25,
                         met=0.66, spec=0.38, rmin=0.44, rmax=0.62, tile=3.0, bns=1.28, dns=0.24, hit_mb=0.35,
                         bbc="TrimBand_V12_BC", bao="TrimBand_V12_AO", bcav="MidGray", bn="TrimBand_V12_N",
                         dbc="CC0_gold_ornate_BC", dr="CC0_gold_ornate_R", dn="CC0_gold_ornate_N")
    mi_s2_trim = mi_prop("MI_V8_S2_ArmorSilverTrim", "Armor", tint=(0.74, 0.78, 0.84), dbcs=0.22, ao_s=0.72, cav_s=0.30,
                         met=0.78, spec=0.46, rmin=0.38, rmax=0.58, tile=3.0, bns=1.25, dns=0.22, hit_mb=0.45,
                         bbc="TrimBand_V12_GB_BC", bao="TrimBand_V12_AO", bcav="MidGray", bn="TrimBand_V12_N",
                         dbc="CC0_steel_forged_BC", dr="CC0_steel_forged_R", dn="CC0_steel_forged_N")

    # V31 Dry Heavily-Distressed Dark-Umber Stitched Viking Leather Baldric, Waist Belt & Hanging Tongues (ZERO orange plastic sheen! Fixes Opus P1 #6 & Gemini P1-02!)
    mi_s1_harness = mi_prop("MI_V8_S1_ArmorLeatherHarness", "Leather", tint=(0.98, 0.96, 0.94), dbcs=0.16, ao_s=0.56, cav_s=0.20,
                            met=0.0, spec=0.06, rmin=0.74, rmax=0.95, tile=4.0, bns=1.28, dns=0.50,
                            bbc="LeatherHarness_BC", bao="LeatherHarness_AO", bcav="MidGray", bn="LeatherHarness_N",
                            dbc="CC0_leather_saddle_BC", dr="CC0_leather_saddle_R", dn="CC0_leather_saddle_N")
    mi_s2_harness = mi_prop("MI_V8_S2_ArmorOxbloodHarness", "Leather", tint=(1.10, 1.02, 1.02), dbcs=0.16, ao_s=0.58, cav_s=0.20,
                            met=0.0, spec=0.11, rmin=0.66, rmax=0.86, tile=4.0, bns=1.25, dns=0.48,
                            bbc="LeatherHarness_GB_BC", bao="LeatherHarness_AO", bcav="MidGray", bn="LeatherHarness_N",
                            dbc="CC0_leather_worn_BC", dr="CC0_leather_worn_R", dn="CC0_leather_worn_N")

    mi_s1_bronzehw = mi_prop("MI_V8_S1_ArmorBronzeSunWheel", "Armor", tint=(0.56, 0.43, 0.22), dbcs=0.42, ao_s=0.62, cav_s=0.50,
                             met=0.86, spec=0.48, rmin=0.34, rmax=0.52, tile=4.0, bns=0.0, dns=0.55, hit_mb=0.40,
                             dbc="CC0_gold_ornate_BC", dr="CC0_gold_ornate_R", dn="CC0_gold_ornate_N")
    mi_s2_silverhw = mi_prop("MI_V8_S2_ArmorSilverSunWheel", "Armor", tint=(0.54, 0.57, 0.62), dbcs=0.42, ao_s=0.62, cav_s=0.50,
                             met=0.88, spec=0.52, rmin=0.30, rmax=0.48, tile=4.0, bns=0.0, dns=0.55, hit_mb=0.45,
                             dbc="CC0_steel_forged_BC", dr="CC0_steel_forged_R", dn="CC0_steel_forged_N")

    # Pedestal (Authentic DARK carved charcoal basalt stone with crisp Norse interlace rim relief matching `beowulf-front.png`! Fixes Opus P1-9!)
    mi_ped = mi_prop("MI_Beowulf_Pedestal_Obsidian", "Stone", tint=(0.086, 0.088, 0.094), dbcs=0.28, ao_s=0.68, cav_s=0.36,
                     met=0.06, spec=0.14, rmin=0.62, rmax=0.82, tile=1.2, bns=1.28, dns=0.28,
                     bao="PlinthNorse_AO", bn="PlinthNorse_N",
                     dbc="CC0_stone_pedestal_BC", dr="CC0_stone_pedestal_R", dn="CC0_stone_pedestal_N")

    # V38.1 UNIFIED GRIZZLY BEAR PELT TONE (shoulder mantle `MI_V27_S1_FurTufts` matches lower back cloak `MI_V4_S1_CloakFur` 1:1 in 08 back 180 deg!)
    mi_s1_cloak_fur    = mi_tripo("MI_V4_S1_CloakFur",   "CloakFur",   tint=(0.82, 0.77, 0.72), desat=0.12, ao_s=0.52, rmin=0.90, rmax=0.98, mscl=0.0,  spec=0.015, nstr=1.08, rim_c=(0.14, 0.10, 0.07), rim_s=0.0, hit_rim_s=1.05)
    mi_s1_fur_tufts    = mi_prop("MI_V27_S1_FurTufts", "Leather", tint=(1.28, 1.23, 1.16), dbcs=0.0, ao_s=0.46, cav_s=0.0,
                                 met=0.0, spec=0.02, rmin=0.88, rmax=0.98, tile=1.0, bns=2.10, dns=0.0,
                                 bbc="FurTuft_V27_BC", bao="FurTuft_V27_AO", bcav="MidGray", bn="FurTuft_V27_N",
                                 dbc="White", dr="MidGray", dn="FlatNormal")
    mi_s1_boot_fur     = mi_prop("MI_V20_S1_BootFur", "Leather", tint=(0.94, 0.90, 0.86), dbcs=0.0, ao_s=0.58, cav_s=0.0,
                                 met=0.0, spec=0.03, rmin=0.86, rmax=0.96, tile=1.0, bns=1.25, dns=0.0,
                                 bbc="BootFur_V20_BC", bao="BootFur_V20_AO", bcav="MidGray", bn="BootFur_V20_N",
                                 dbc="White", dr="MidGray", dn="FlatNormal")
    # V31 TARNISHED CARVED ANTIQUE CAST-BRONZE DRAGON-HEAD BROOCH (authentic recessed Norse patina relief, ZERO smooth yellow satin! Fixes Opus P1 #6!)
    mi_s1_cloak_torc   = mi_prop("MI_V10_S1_CloakTorc", "Armor", tint=(0.68, 0.58, 0.44), dbcs=0.22, ao_s=0.74, cav_s=0.32,
                                 met=0.72, spec=0.36, rmin=0.44, rmax=0.72, tile=2.6, bns=1.45, dns=0.45, hit_mb=0.42,
                                 bbc="TrimBand_V12_BC", bao="TrimBand_V12_AO", bcav="MidGray", bn="TrimBand_V12_N",
                                 dbc="CC0_gold_ornate_BC", dr="CC0_gold_ornate_R", dn="CC0_gold_ornate_N")
    mi_s1_cloak_lining = mi_prop("MI_V13_S1_CloakLining", "Leather", tint=(0.16, 0.11, 0.08), dbcs=0.65, ao_s=0.52, cav_s=0.25,
                                 met=0.0, spec=0.04, rmin=0.86, rmax=0.96, tile=3.0, bns=0.0, dns=0.55,
                                 dbc="CC0_leather_worn_BC", dr="CC0_leather_worn_R", dn="CC0_leather_worn_N")
    mi_s1_belt_buckle  = mi_tripo("MI_V10_S1_BeltBuckle","BeltBuckle", tint=(0.76, 0.68, 0.56), desat=0.10, ao_s=0.78, rmin=0.38, rmax=0.62, mscl=0.82, spec=0.40, nstr=1.22, hit_rim_s=1.30, hit_mb=0.72)
    # V41 BALANCED DARK GUNMETAL 4-IN-1 CHAINMAIL (`tint=0.58, MailMetalScale=0.64, RoughMin=0.34, AOStrength=0.46` -> rich dark steel in studio 01/04 AND readable metallic ring relief under fur shadow on 55-deg board 09/10! Fixes Opus P1-8 & Gemini P1-3!)
    mi_s1_arm_up      = mcu.make_mi(
        UE_MIS, "MI_V4_S1_ArmorUpper", masters["ArmorTripo"],
        vectors={"BaseColorTint": (0.58, 0.59, 0.61, 1.0)},
        scalars={"MailTileScale": 1.12, "AOStrength": 0.46, "MailBlend": 1.0, "MailMetalScale": 0.64, "RoughMin": 0.34, "RoughMax": 0.84, "NormalStrength": 0.0, "MailNormalStrength": 2.10},
        textures={
            "BakedBC": tex["White"], "BakedAO": tex["Hauberk_V12_AO"], "BakedRough": tex["MidGray"],
            "BakedMetal": tex["Black"], "BakedNormal": tex["FlatNormal"], "ChainmailMask": tex["White"],
            "GrimeMap": tex["White"],
            "MailBC": tex["Chainmail4in1_BC"], "MailRough": tex["Chainmail4in1_R"], "MailMetal": tex["Chainmail4in1_M"], "MailNormal": tex["Chainmail4in1_N"],
        },
    )
    # V23 Warmer Darker Weathered Grey-Brown Wool Rus Trousers (`beowulf-front.png` 1:1 — kills pale grey-white trousers! Even HitTint across both boots!)
    mi_s1_arm_lo      = mi_tripo("MI_V4_S1_ArmorLower", "ArmorLower", tint=(0.76, 0.72, 0.67), desat=0.12, ao_s=0.64, rmin=0.88, rmax=0.98, mscl=0.0, spec=0.018, nstr=1.18, hit_rim_s=0.95)
    mi_s1_helmet      = mi_s1_trim
    # V37 BALANCED DARK WEATHERED GUNMETAL SPANGENHELM IRON (`tint=(0.40,0.42,0.45)` — dark gunmetal in front 02 AND legible lit iron on rear 08, never black box & never white chrome! Fixes Opus P1-3 & Gemini P1-2!)
    mi_s1_helmet_iron = mi_prop("MI_V13_S1_HelmetIron", "Armor", tint=(0.40, 0.42, 0.45), dbcs=0.22, ao_s=0.66, cav_s=0.24,
                                met=0.62, spec=0.26, rmin=0.48, rmax=0.68, tile=3.0, bns=1.45, dns=0.34, hit_mb=0.50,
                                bbc="HelmetIron_V13_BC", bao="HelmetIron_V13_AO", bcav="MidGray", bn="HelmetIron_V13_N",
                                dbc="CC0_steel_forged_BC", dr="CC0_steel_forged_R", dn="CC0_steel_forged_N")

    # V39 ALL-ANGLE GLEAMING FORGED-STEEL BROADSWORD (`met=0.54`, `rmin=0.30`, `hit_mb=0.95` -> NEVER turns black on vertical Idle/BareChampion blades at 55-deg AND catches crisp HitTint rim! Fixes Opus P1-5 & P1-10!)
    mi_s1_sw_blade = mi_prop("MI_V4_S1_Sword_Blade", "Armor", tint=(0.95, 0.96, 0.98), dbcs=0.14, ao_s=0.42, cav_s=0.22,
                             met=0.54, spec=0.65, rmin=0.30, rmax=0.44, tile=3.0, bns=1.45, dns=0.28, hit_mb=0.95,
                             bbc="SwordBlade_V8_BC", bao="SwordBlade_V8_AO", bcav="MidGray", bn="SwordBlade_V8_N",
                             dbc="CC0_steel_forged_BC", dr="CC0_steel_forged_R", dn="CC0_steel_forged_N")
    mi_s1_sw_gold  = mi_prop("MI_V4_S1_Sword_GoldHilt", "Armor", tint=(0.86, 0.80, 0.70), dbcs=0.16, ao_s=0.70, cav_s=0.28,
                             met=0.78, spec=0.44, rmin=0.38, rmax=0.56, tile=3.0, bns=1.82, dns=0.18, hit_mb=0.45,
                             bbc="SwordGuard_V13_BC", bao="SwordGuard_V13_AO", bcav="MidGray", bn="SwordGuard_V13_N",
                             dbc="CC0_gold_ornate_BC", dr="CC0_gold_ornate_R", dn="CC0_gold_ornate_N")
    mi_s2_sw_silver = mi_prop("MI_V5_S2_Sword_SilverHilt", "Armor", tint=(0.90, 0.93, 0.98), dbcs=0.14, ao_s=0.64, cav_s=0.22,
                              met=0.82, spec=0.48, rmin=0.36, rmax=0.54, tile=3.0, bns=1.45, dns=0.14, hit_mb=0.46,
                              bbc="SwordGuard_V13_GB_BC", bao="SwordGuard_V13_AO", bcav="MidGray", bn="SwordGuard_V13_N",
                              dbc="CC0_steel_forged_BC", dr="CC0_steel_forged_R", dn="CC0_steel_forged_N")
    # V20 DEDICATED SPIRAL-WRAPPED STITCHED DARK LEATHER SWORD GRIP (`T_SwordGrip_V20_*` -> kills "bare orange wood" in 05 left!)
    mi_s1_sw_grip  = mi_prop("MI_V4_S1_Sword_LeatherGrip", "Leather", tint=(0.94, 0.90, 0.86), dbcs=0.16, ao_s=0.76, cav_s=0.20,
                             met=0.0, spec=0.10, rmin=0.68, rmax=0.88, tile=4.0, bns=1.55, dns=0.55,
                             bbc="SwordGrip_V20_BC", bao="SwordGrip_V20_AO", bcav="MidGray", bn="SwordGrip_V20_N",
                             dbc="CC0_leather_saddle_BC", dr="CC0_leather_saddle_R", dn="CC0_leather_saddle_N")

    # V20 Historical Viking Round Aged-Oak Shield (Deep Carved Oak Planks + MATTE DARK WROUGHT-IRON Rim/Boss — ZERO white/silver rim highlight in 05/08!)
    mi_s1_sh_oak   = mi_prop("MI_V4_S1_Shield_Oak", "Wood", tint=(0.94, 0.92, 0.90), dbcs=0.0, ao_s=0.70, cav_s=0.0,
                             met=0.0, spec=0.10, rmin=0.72, rmax=0.92, tile=1.0, bns=1.48, dns=0.0, use1=0.0, tu=1.0, tv=1.0,
                             bbc="Shield_Oak_BC", bao="Shield_V6_AO", bcav="MidGray", bn="Shield_V6_N",
                             dbc="White", dr="CC0_wood_dark_R", dn="FlatNormal")
    # V39 CRISP MATTE DARK-FORGED HAMMERED VIKING IRON SHIELD BOSS & RIM (ZERO cloudy smoke interior & ZERO plastic glare! Fixes Opus P1-9!)
    mi_s1_sh_iron  = mi_prop("MI_V4_S1_Shield_DarkIron", "Armor", tint=(0.56, 0.58, 0.61), dbcs=0.14, ao_s=0.68, cav_s=0.18,
                             met=0.52, spec=0.22, rmin=0.60, rmax=0.80, tile=3.8, bns=1.55, dns=0.32, hit_mb=0.55,
                             bbc="ShieldIron_V27_BC", bao="ShieldIron_V27_AO", bcav="MidGray", bn="ShieldIron_V27_N",
                             dbc="CC0_steel_forged_BC", dr="CC0_steel_forged_R", dn="CC0_steel_forged_N")
    mi_s1_sh_strap = mi_prop("MI_V4_S1_Shield_Leather", "Leather", tint=(0.88, 0.84, 0.80), dbcs=0.18, ao_s=0.70, cav_s=0.20,
                             met=0.0, spec=0.10, rmin=0.70, rmax=0.90, tile=3.5, bns=1.35, dns=0.55,
                             bbc="SwordGrip_V20_BC", bao="SwordGrip_V20_AO", bcav="MidGray", bn="SwordGrip_V20_N",
                             dbc="CC0_leather_worn_BC", dr="CC0_leather_worn_R", dn="CC0_leather_worn_N")

    s1 = {
        "id": "WarKing",
        "hidden_parts": ["HairBare"],
        "props": [("Sword", "SM_Beowulf_Sword", "Socket_HandR_Sword"), ("Shield", "SM_Beowulf_Shield", "Socket_HandL_Shield")],
        "materials": {
            "Body": [mi_head, mi_body_wk],
            "Eye_L": [mi_eye], "Eye_R": [mi_eye], "EyeShell": [mi_eshell], "EyeEdge": [mi_eedge], "Eyelashes": [mi_lash],
            "HairUnderHelm": [mi_beard, mi_hair_cards, mi_s1_sw_gold],
            "HairBare": [mi_beard, mi_crown, mi_hair_cards, mi_s1_sw_gold],
            "Helmet": [mi_s1_helmet, mi_s1_helmet_iron],
            "Armor": [mi_s1_arm_up, mi_s1_arm_lo, mi_s1_belt_buckle, mi_s1_bracers, mi_s1_trim, mi_s1_harness, mi_s1_boot_fur],
            "Cloak": [mi_s1_cloak_fur, mi_s1_cloak_torc, mi_s1_cloak_lining, mi_s1_fur_tufts],
            "CloakFurCards": [mi_s1_fur_cards],
            "Sword": [mi_s1_sw_blade, mi_s1_sw_gold, mi_s1_sw_grip],
            "Shield": [mi_s1_sh_oak, mi_s1_sh_iron, mi_s1_sh_strap],
        },
    }

    # =========================================================================
    # SKIN 2: GRENDEL-BANE (V20 AUTHORED PER-MATERIAL NORTHERN FROST-WOLF WARLORD)
    # =========================================================================
    mi_s2_cloak_fur    = mi_tripo("MI_V4_S2_CloakFur",   "CloakFur",   bc_key="CloakFur_GB_BC",   tint=(0.90, 0.89, 0.89), desat=0.12, ao_s=0.44, rmin=0.88, rmax=0.97, mscl=0.0,  spec=0.02, nstr=0.92, rim_c=(0.18, 0.19, 0.21), rim_s=0.0, hit_rim_s=1.05)
    mi_s2_fur_tufts    = mi_prop("MI_V27_S2_FurTufts", "Leather", tint=(0.92, 0.92, 0.94), dbcs=0.0, ao_s=0.54, cav_s=0.0,
                                 met=0.0, spec=0.02, rmin=0.88, rmax=0.97, tile=1.0, bns=1.70, dns=0.0,
                                 bbc="FurTuft_V27_GB_BC", bao="FurTuft_V27_AO", bcav="MidGray", bn="FurTuft_V27_N",
                                 dbc="White", dr="MidGray", dn="FlatNormal")
    mi_s2_boot_fur     = mi_prop("MI_V20_S2_BootFur", "Leather", tint=(0.92, 0.92, 0.94), dbcs=0.0, ao_s=0.58, cav_s=0.0,
                                 met=0.0, spec=0.03, rmin=0.86, rmax=0.96, tile=1.0, bns=1.25, dns=0.0,
                                 bbc="BootFur_V20_GB_BC", bao="BootFur_V20_AO", bcav="MidGray", bn="BootFur_V20_N",
                                 dbc="White", dr="MidGray", dn="FlatNormal")
    mi_s2_cloak_torc   = mi_prop("MI_V10_S2_CloakTorc", "Armor", tint=(0.68, 0.72, 0.78), dbcs=0.22, ao_s=0.72, cav_s=0.32,
                                 met=0.80, spec=0.44, rmin=0.38, rmax=0.60, tile=2.6, bns=1.40, dns=0.42, hit_mb=0.45,
                                 bbc="TrimBand_V12_GB_BC", bao="TrimBand_V12_AO", bcav="MidGray", bn="TrimBand_V12_N",
                                 dbc="CC0_steel_forged_BC", dr="CC0_steel_forged_R", dn="CC0_steel_forged_N")
    mi_s2_cloak_lining = mi_prop("MI_V13_S2_CloakLining", "Leather", tint=(0.14, 0.15, 0.18), dbcs=0.65, ao_s=0.52, cav_s=0.25,
                                 met=0.0, spec=0.04, rmin=0.86, rmax=0.96, tile=3.0, bns=0.0, dns=0.55,
                                 dbc="CC0_leather_worn_BC", dr="CC0_leather_worn_R", dn="CC0_leather_worn_N")
    mi_s2_belt_buckle  = mi_tripo("MI_V10_S2_BeltBuckle","BeltBuckle", bc_key="BeltBuckle_GB_BC", tint=(0.78, 0.82, 0.88), ao_s=0.72, rmin=0.36, rmax=0.58, mscl=0.80, spec=0.44, nstr=1.20, hit_mb=0.45)
    mi_s2_arm_up       = mcu.make_mi(
        UE_MIS, "MI_V4_S2_ArmorUpper", masters["ArmorTripo"],
        vectors={"BaseColorTint": (0.56, 0.59, 0.64, 1.0)},
        scalars={"MailTileScale": 1.12, "AOStrength": 0.58, "MailBlend": 1.0, "MailMetalScale": 0.78, "RoughMin": 0.34, "RoughMax": 0.88, "NormalStrength": 0.0, "MailNormalStrength": 1.50},
        textures={
            "BakedBC": tex["White"], "BakedAO": tex["Hauberk_V12_AO"], "BakedRough": tex["MidGray"],
            "BakedMetal": tex["Black"], "BakedNormal": tex["FlatNormal"], "ChainmailMask": tex["White"],
            "GrimeMap": tex["White"],
            "MailBC": tex["Chainmail4in1_GB_BC"], "MailRough": tex["Chainmail4in1_R"], "MailMetal": tex["Chainmail4in1_M"], "MailNormal": tex["Chainmail4in1_N"],
        },
    )
    mi_s2_arm_lo       = mi_tripo("MI_V4_S2_ArmorLower", "ArmorLower", bc_key="ArmorLower_GB_BC", tint=(0.62, 0.60, 0.64), ao_s=0.62, rmin=0.84, rmax=0.96, mscl=0.0, spec=0.03, nstr=1.24, hit_rim_s=0.58)
    mi_s2_helmet       = mi_s2_trim
    mi_s2_helmet_iron  = mi_prop("MI_V13_S2_HelmetIron", "Armor", tint=(0.44, 0.48, 0.54), dbcs=0.14, ao_s=0.70, cav_s=0.22,
                                 met=0.48, spec=0.24, rmin=0.56, rmax=0.74, tile=3.0, bns=1.42, dns=0.30, hit_mb=0.50,
                                 bbc="HelmetIron_V13_GB_BC", bao="HelmetIron_V13_AO", bcav="MidGray", bn="HelmetIron_V13_N",
                                 dbc="CC0_steel_forged_BC", dr="CC0_steel_forged_R", dn="CC0_steel_forged_N")
    mi_s2_sh_ash       = mi_prop("MI_V4_S2_Shield_AshWood", "Wood", tint=(0.72, 0.80, 0.90), dbcs=0.0, ao_s=0.64, cav_s=0.0,
                                 met=0.0, spec=0.10, rmin=0.70, rmax=0.90, tile=1.0, bns=1.35, dns=0.0, use1=0.0, tu=1.0, tv=1.0,
                                 bbc="Shield_Ash_BC", bao="Shield_V6_AO", bcav="MidGray", bn="Shield_V6_N",
                                 dbc="White", dr="CC0_wood_dark_R", dn="FlatNormal")
    mi_s2_sh_iron      = mi_prop("MI_V4_S2_Shield_BlackIron", "Armor", tint=(0.44, 0.48, 0.54), dbcs=0.22, ao_s=0.82, cav_s=0.30,
                                 met=0.70, spec=0.34, rmin=0.46, rmax=0.70, tile=4.0, bns=2.30, dns=0.60, hit_mb=0.40,
                                 bbc="ShieldIron_V27_BC", bao="ShieldIron_V27_AO", bcav="MidGray", bn="ShieldIron_V27_N",
                                 dbc="CC0_steel_dark_BC", dr="CC0_steel_dark_R", dn="CC0_steel_dark_N")

    s2 = {
        "id": "GrendelBane",
        "hidden_parts": ["HairBare"],
        "props": [("Sword", "SM_Beowulf_Sword", "Socket_HandR_Sword"), ("Shield", "SM_Beowulf_Shield", "Socket_HandL_Shield")],
        "materials": {
            "Body": [mi_head_gb, mi_body_gb],
            "Eye_L": [mi_eye], "Eye_R": [mi_eye], "EyeShell": [mi_eshell], "EyeEdge": [mi_eedge], "Eyelashes": [mi_lash],
            "HairUnderHelm": [mi_beard_gb, mi_hair_cards_gb, mi_s2_sw_silver],
            "HairBare": [mi_beard_gb, mi_crown, mi_hair_cards_gb, mi_s2_sw_silver],
            "Helmet": [mi_s2_helmet, mi_s2_helmet_iron],
            "Armor": [mi_s2_arm_up, mi_s2_arm_lo, mi_s2_belt_buckle, mi_s2_bracers, mi_s2_trim, mi_s2_harness, mi_s2_boot_fur],
            "Cloak": [mi_s2_cloak_fur, mi_s2_cloak_torc, mi_s2_cloak_lining, mi_s2_fur_tufts],
            "CloakFurCards": [mi_s2_fur_cards],
            "Sword": [mi_s1_sw_blade, mi_s2_sw_silver, mi_s1_sw_grip],
            "Shield": [mi_s2_sh_ash, mi_s2_sh_iron, mi_s1_sh_strap],
        },
    }

    # =========================================================================
    # SKIN 3: BARE CHAMPION (Cloakless & Unhelmeted — 360° Sculpted Back Chainmail + Swept Copper HairCrown!)
    # =========================================================================
    s3_mats = dict(s1["materials"])
    s3_mats["Body"] = [mi_head, mi_body_bc]
    s3 = {
        "id": "BareChampion",
        "hidden_parts": ["Helmet", "Cloak", "CloakFurCards", "HairUnderHelm"],
        "props": [("Sword", "SM_Beowulf_Sword", "Socket_HandR_Sword"), ("Shield", "SM_Beowulf_Shield", "Socket_HandL_Shield")],
        "materials": s3_mats,
    }
    return s1, s2, s3, mi_ped


def _set_cpd_on_group(actors, hit_tint=0.0, dissolve=0.0, dissolve_style=0.0):
    root_loc = actors[0].get_actor_location() if actors else u.Vector(0, 0, 0)
    root_scl = float(actors[0].get_actor_scale3d().z) if actors else 1.0
    for a in actors:
        if str(a.get_actor_label()).endswith("_Pedestal"):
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
    RENDER_DIR.mkdir(parents=True, exist_ok=True)
    tex = import_all_v4_textures()
    sk_meshes, sm_meshes, anims = import_all_meshes_and_anims()

    fwd_yaw, sock_rep = mcu.install_real_skeletal_mesh_sockets(
        sk_meshes["Body"], sm_meshes, FBX_DIR / "sockets_ue5.json", compass_prop_name=None,
    )
    masters = build_v4_master_materials(tex)
    s1, s2, s3, mi_ped = build_v4_skins(masters, tex)

    for key, sk in sk_meshes.items():
        if key in s1["materials"]:
            mcu.bind_base_mesh_materials(sk, s1["materials"][key])
    mcu.bind_base_mesh_materials(sm_meshes["SM_Beowulf_Sword"], s1["materials"]["Sword"])
    mcu.bind_base_mesh_materials(sm_meshes["SM_Beowulf_Shield"], s1["materials"]["Shield"])
    mcu.bind_base_mesh_materials(sm_meshes["SM_Beowulf_Pedestal"], [mi_ped])
    contact_notifies = []
    if "Anim_Beowulf_LungeAttack" in anims:
        contact_notifies = mcu.attach_s08_contact_notify(anims["Anim_Beowulf_LungeAttack"], frame=12, fps=24.0)

    level_sub = u.get_editor_subsystem(u.LevelEditorSubsystem)
    if EAL.does_asset_exist(UE_LEVEL):
        EAL.delete_asset(UE_LEVEL)
    level_sub.new_level(UE_LEVEL)
    world = u.EditorLevelLibrary.get_editor_world()
    if "L_BeowulfModularShowcase" not in str(world.get_name()):
        raise RuntimeError(f"SAFETY ABORT: wrong world '{world.get_name()}'!")

    mcu.setup_clean_studio_v2(UE_MATS)

    # V4 NEUTRAL-BALANCED MUSEUM 3-POINT STUDIO LIGHTING (Matches beowulf-front/side/back.png neutral charcoal studio — ZERO orange skin wash, ZERO dark navy void!)
    for act in u.EditorLevelLibrary.get_all_level_actors():
        lbl = str(act.get_actor_label())
        if isinstance(act, u.PostProcessVolume):
            s = act.get_editor_property("settings")
            s.set_editor_property("override_auto_exposure_bias", True)
            s.set_editor_property("auto_exposure_bias", 0.20)
            act.set_editor_property("settings", s)
        elif lbl == "Studio_Key":
            loc_k = u.Vector(290, 210, 265)
            act.set_actor_location_and_rotation(loc_k, u.MathLibrary.find_look_at_rotation(loc_k, u.Vector(0, 0, 115)), False, False)
            act.light_component.set_editor_property("intensity", 56.0)
            act.light_component.set_editor_property("light_color", u.Color(255, 253, 250, 255))
            act.light_component.set_editor_property("source_width", 240.0)
            act.light_component.set_editor_property("source_height", 200.0)
            act.light_component.set_editor_property("attenuation_radius", 1200.0)
            act.light_component.set_editor_property("cast_shadows", True)
        elif lbl == "Studio_CoolFill":
            loc_cf = u.Vector(280, -250, 180)
            act.set_actor_location_and_rotation(loc_cf, u.MathLibrary.find_look_at_rotation(loc_cf, u.Vector(0, 0, 110)), False, False)
            act.light_component.set_editor_property("source_width", 360.0)
            act.light_component.set_editor_property("source_height", 260.0)
            act.light_component.set_editor_property("intensity", 30.0)
            act.light_component.set_editor_property("attenuation_radius", 1150.0)
            act.light_component.set_editor_property("light_color", u.Color(238, 243, 252, 255))
            act.light_component.set_editor_property("cast_shadows", False)
        elif lbl == "Studio_FrontSoft":
            act.light_component.set_editor_property("intensity", 0.0)
        elif lbl == "Studio_SkyLight":
            # V12 REAL STUDIO HDRI IBL CUBEMAP -> gleaming steel swords, hammered chainmail & bronze across ALL 360 deg (NEVER reflects black void!)
            cube_ib = u.load_asset("/Engine/EditorMaterials/AssetViewer/EpicQuadPanorama_CC+EV1")
            if cube_ib is not None:
                act.light_component.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
                act.light_component.set_editor_property("cubemap", cube_ib)
            act.light_component.set_editor_property("intensity", 0.95)
            act.light_component.set_editor_property("light_color", u.Color(248, 250, 255, 255))
        elif lbl == "Studio_BackKey":
            loc_bk = u.Vector(270, 560, 255)
            act.set_actor_location_and_rotation(loc_bk, u.MathLibrary.find_look_at_rotation(loc_bk, u.Vector(0, 420, 115)), False, False)
            act.light_component.set_editor_property("intensity", 10.5)
            act.light_component.set_editor_property("light_color", u.Color(255, 253, 250, 255))
            act.light_component.set_editor_property("source_width", 240.0)
            act.light_component.set_editor_property("source_height", 200.0)
            act.light_component.set_editor_property("attenuation_radius", 880.0)
            act.light_component.set_editor_property("cast_shadows", True)

    # Neutral medium-charcoal matte backdrop matching beowulf-front/side/back.png (NOT dark blue void!)
    m_bg = u.load_asset(f"{UE_MATS}/M_Studio_Backdrop")
    if m_bg is not None:
        mi_bg = mcu.make_mi(UE_MIS, "MI_Studio_Backdrop_Beowulf", m_bg,
                            vectors={"BgColor": (0.088, 0.088, 0.092, 1.0)}, scalars={"Rough": 0.99, "Spec": 0.005})
        for act in u.EditorLevelLibrary.get_all_level_actors():
            if str(act.get_actor_label()) in ("Studio_Floor", "Studio_Backdrop"):
                act.static_mesh_component.set_material(0, mi_bg)

    for lname, lloc, ltgt, inten, col, rad, sw, sh, cshad in (
        ("Beo_StudioRim",     u.Vector(-250, -210, 245), u.Vector(0,     0, 125), 16.0, u.Color(246, 248, 255, 255),  960.0, 220.0, 180.0, False),
        ("Beo_S1_BackKey",    u.Vector(-280, -140, 225), u.Vector(0,     0, 105), 42.0, u.Color(255, 252, 248, 255),  780.0, 260.0, 220.0, False),
        ("Beo_LineupLowFill", u.Vector( 340,    0,  70), u.Vector(0,     0,  65), 18.0, u.Color(246, 248, 255, 255),  900.0, 420.0, 180.0, False),
        ("Beo_S2_BackRim",    u.Vector(-240, -260, 235), u.Vector(0,  -205, 120), 24.0, u.Color(235, 244, 255, 255),  680.0, 220.0, 180.0, False),
        ("Beo_S3_BackRim",    u.Vector(-240,  260, 235), u.Vector(0,   205, 120), 18.0, u.Color(246, 248, 255, 255),  680.0, 220.0, 180.0, False),
        ("Beo_Back360Sculpt", u.Vector(-300,  200, 260), u.Vector(0,     0, 115), 24.0, u.Color(255, 253, 250, 255),  760.0, 220.0, 180.0, True),
        ("Beo_S2_Key",        u.Vector( 280,  -45, 260), u.Vector(0,  -205, 115), 48.0, u.Color(255, 253, 250, 255),  620.0, 220.0, 180.0, True),
        ("Beo_S2_FaceLift",   u.Vector( 220, -245, 175), u.Vector(0,  -205, 155), 20.0, u.Color(235, 244, 255, 255),  480.0, 180.0, 140.0, False),
        ("Beo_S3_Key",        u.Vector( 280,  365, 260), u.Vector(0,   205, 115), 54.0, u.Color(255, 253, 250, 255),  560.0, 220.0, 180.0, True),
        ("Beo_S3_FaceFill",   u.Vector( 235,  220, 175), u.Vector(0,   205, 130), 26.0, u.Color(246, 248, 255, 255),  480.0, 220.0, 180.0, False),
        ("Beo_SwordFlatCatch",u.Vector( 140, -145, 160), u.Vector( 15,  -45, 118), 14.0, u.Color(248, 250, 255, 255),  440.0, 220.0, 200.0, False),
        ("Beo_ShieldGripFill",u.Vector( -90,  130, 118), u.Vector(25,  156,  96), 22.0, u.Color(255, 248, 240, 255),  360.0, 140.0, 140.0, False),
        ("Beo_Back360Fill",   u.Vector( 230,  260, 185), u.Vector(0,   420, 115),  8.5, u.Color(238, 243, 252, 255),  720.0, 300.0, 220.0, False),
        ("Beo_BkShieldFill",  u.Vector(  62,  438, 128), u.Vector( -6, 466, 102), 20.0, u.Color(255, 248, 240, 255),  280.0, 140.0, 140.0, False),
        ("Beo_Back360Rim",    u.Vector(-220,  310, 240), u.Vector(0,   420, 125), 10.0, u.Color(246, 248, 255, 255),  720.0, 220.0, 180.0, False),
        ("Beo_PosesKey",      u.Vector( 280, -470, 265), u.Vector(0,  -640, 110), 58.0, u.Color(255, 253, 250, 255),  960.0, 240.0, 200.0, True),
        ("Beo_PosesTopCatch", u.Vector( 240, -610, 320), u.Vector(0,  -640, 185), 34.0, u.Color(246, 250, 255, 255),  720.0, 280.0, 220.0, False),
        ("Beo_VictoryBladeK", u.Vector( 260, -700, 275), u.Vector(0,  -660, 230), 62.0, u.Color(248, 252, 255, 255),  700.0, 260.0, 220.0, False),
        ("Beo_PosesFill",     u.Vector( 260, -820, 175), u.Vector(0,  -640, 105), 24.0, u.Color(238, 243, 252, 255),  900.0, 340.0, 240.0, False),
        ("Beo_PosesRim",      u.Vector(-250, -760, 245), u.Vector(0,  -640, 120), 30.0, u.Color(246, 248, 255, 255),  940.0, 220.0, 180.0, False),
        ("Beo_CPDKey",        u.Vector( 310, -910, 255), u.Vector(0, -1010, 115), 54.0, u.Color(255, 253, 250, 255), 1100.0, 240.0, 200.0, True),
        ("Beo_CPDAshKey",     u.Vector( 310,-1250, 255), u.Vector(0, -1170, 118), 58.0, u.Color(255, 253, 250, 255), 1100.0, 240.0, 200.0, True),
        ("Beo_CPDFill",       u.Vector( 270,-1290, 180), u.Vector(0, -1090, 110), 30.0, u.Color(238, 243, 252, 255), 1000.0, 320.0, 240.0, False),
        ("Beo_CPDRim",        u.Vector(-250,-1160, 240), u.Vector(0, -1090, 120), 34.0, u.Color(246, 248, 255, 255), 1000.0, 220.0, 180.0, False),
    ):
        rl = u.EditorLevelLibrary.spawn_actor_from_class(u.RectLight, lloc, u.MathLibrary.find_look_at_rotation(lloc, ltgt))
        rl.set_actor_label(lname)
        rl.light_component.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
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

    rot_f = u.Rotator(pitch=0.0, yaw=0.0, roll=0.0)
    rot_b = u.Rotator(pitch=0.0, yaw=180.0, roll=0.0)

    a_s1, grp_s1 = mcu.spawn_modular_character("Skin1_WarKing",      u.Vector(0,     0, 0), rot_f, sk_meshes["Body"], parts_sk, sm_meshes, s1, anim_idle, 0.04, ped_sm, mi_ped)
    _,    grp_s2 = mcu.spawn_modular_character("Skin2_GrendelBane",  u.Vector(0,  -205, 0), rot_f, sk_meshes["Body"], parts_sk, sm_meshes, s2, anim_idle, 0.04, ped_sm, mi_ped)
    a_s3, grp_s3 = mcu.spawn_modular_character("Skin3_BareChampion", u.Vector(0,   205, 0), rot_f, sk_meshes["Body"], parts_sk, sm_meshes, s3, anim_idle, 0.04, ped_sm, mi_ped)
    _,    grp_bk = mcu.spawn_modular_character("Back360_BareChamp",  u.Vector(0,   420, 0), rot_b, sk_meshes["Body"], parts_sk, sm_meshes, s3, anim_idle, 0.04, ped_sm, mi_ped)

    _, grp_p_lunge = mcu.spawn_modular_character("Pose_Lunge",   u.Vector(0, -640, 0), u.Rotator(pitch=0.0, yaw=-24.0, roll=0.0), sk_meshes["Body"], parts_sk, sm_meshes, s1, anim_lunge, 0.50, ped_sm, mi_ped)
    _, grp_p_block = mcu.spawn_modular_character("Pose_Block",   u.Vector(0, -640, 0), u.Rotator(pitch=0.0, yaw=-14.0, roll=0.0), sk_meshes["Body"], parts_sk, sm_meshes, s1, anim_block, 0.50, ped_sm, mi_ped)
    _, grp_p_death = mcu.spawn_modular_character("Pose_Death",   u.Vector(0, -640, 0), u.Rotator(pitch=0.0, yaw=-38.0, roll=0.0), sk_meshes["Body"], parts_sk, sm_meshes, s1, anim_death, 1.04, ped_sm, mi_ped)
    _, grp_p_vic   = mcu.spawn_modular_character("Pose_Victory", u.Vector(0, -640, 0), u.Rotator(pitch=0.0, yaw=-10.0, roll=0.0), sk_meshes["Body"], parts_sk, sm_meshes, s1, anim_vic,   0.65, ped_sm, mi_ped)

    _, grp_cpd_hit = mcu.spawn_modular_character("CPD_HitTint",     u.Vector(0, -1010, 0), rot_f, sk_meshes["Body"], parts_sk, sm_meshes, s1, anim_idle, 0.04, ped_sm, mi_ped)
    _, grp_cpd_ash = mcu.spawn_modular_character("CPD_AshDissolve", u.Vector(0, -1170, 0), rot_f, sk_meshes["Body"], parts_sk, sm_meshes, s1, anim_idle, 0.04, ped_sm, mi_ped)
    _set_cpd_on_group(grp_cpd_hit, hit_tint=1.0, dissolve=0.0, dissolve_style=0.0)
    _set_cpd_on_group(grp_cpd_ash, hit_tint=0.0, dissolve=0.35, dissolve_style=1.0)

    # Spawn 145 organic jagged curled 3D ash & glowing cinder shards rising around CPD_AshDissolve burning frontier (07 right)!
    m_em_core = mcu.begin_mat(UE_MATS, "M_V5_EmberCore", two_sided=True, skel=False)
    g_ec = mcu.MatGraph(m_em_core)
    g_ec.prop(g_ec.vector("Base", (0.05, 0.02, 0.01, 1.0), -220, -60), "RGB", u.MaterialProperty.MP_BASE_COLOR)
    g_ec.prop(g_ec.vector("Em", (9.5, 3.8, 0.55, 1.0), -220, 80), "RGB", u.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.recompile_material(m_em_core); EAL.save_loaded_asset(m_em_core, False)

    m_em_hot = mcu.begin_mat(UE_MATS, "M_V5_EmberHot", two_sided=True, skel=False)
    g_eh = mcu.MatGraph(m_em_hot)
    g_eh.prop(g_eh.vector("Base", (0.04, 0.015, 0.01, 1.0), -220, -60), "RGB", u.MaterialProperty.MP_BASE_COLOR)
    g_eh.prop(g_eh.vector("Em", (5.8, 0.95, 0.06, 1.0), -220, 80), "RGB", u.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.recompile_material(m_em_hot); EAL.save_loaded_asset(m_em_hot, False)

    m_em_ash = mcu.begin_mat(UE_MATS, "M_V5_AshFlake", two_sided=True, skel=False)
    g_ea = mcu.MatGraph(m_em_ash)
    g_ea.prop(g_ea.vector("Base", (0.20, 0.195, 0.190, 1.0), -220, -60), "RGB", u.MaterialProperty.MP_BASE_COLOR)
    g_ea.prop(g_ea.scalar("Rough", 0.96, -220, 80), "", u.MaterialProperty.MP_ROUGHNESS)
    MEL.recompile_material(m_em_ash); EAL.save_loaded_asset(m_em_ash, False)

    flake_sm = sm_meshes.get("SM_Beowulf_EmberFlake") or u.load_asset("/Engine/BasicShapes/Cube.Cube")
    ember_actors = []
    if flake_sm is not None:
        import random
        rng_em = random.Random(51)
        for idx_em in range(145):
            ang_e = rng_em.uniform(0.0, math.tau)
            # Cluster cleanly along the glowing shin/knee erosion rim + outer rising sparks (ZERO dark flakes floating in front of stomach/buckle!)
            if idx_em < 105:
                z_e = rng_em.uniform(10.0, 62.0)
                rad_e = rng_em.uniform(14.0, 38.0)
            else:
                z_e = rng_em.uniform(55.0, 108.0)
                rad_e = rng_em.uniform(34.0, 56.0)
            eloc = u.Vector(math.cos(ang_e) * rad_e, -1170.0 + math.sin(ang_e) * rad_e, z_e)
            erot = u.Rotator(rng_em.uniform(0, 360), rng_em.uniform(0, 360), rng_em.uniform(0, 360))
            ea = u.EditorLevelLibrary.spawn_actor_from_class(u.StaticMeshActor, eloc, erot)
            ea.set_actor_label(f"CPD_Ember_{idx_em:03d}")
            ea.static_mesh_component.set_static_mesh(flake_sm)
            ea.static_mesh_component.set_editor_property("cast_shadow", False)
            mod3 = idx_em % 5
            if mod3 == 0:
                ea.static_mesh_component.set_material(0, m_em_core)
                sc_e = rng_em.uniform(0.75, 1.35)
            elif mod3 in (1, 2):
                ea.static_mesh_component.set_material(0, m_em_hot)
                sc_e = rng_em.uniform(0.95, 1.85)
            else:
                ea.static_mesh_component.set_material(0, m_em_ash)
                sc_e = rng_em.uniform(1.25, 2.35)
            ea.set_actor_scale3d(u.Vector(sc_e * rng_em.uniform(0.8, 1.4), sc_e * rng_em.uniform(0.6, 1.2), sc_e))
            ember_actors.append(ea)
        # Charred scorch & glowing fallen-ash ring directly on top of stone plinth beneath CPD_AshDissolve (grounds VFX onto plinth!)
        m_scorch = mcu.begin_mat(UE_MATS, "M_V6_PlinthScorch", two_sided=False, blend_mode=u.BlendMode.BLEND_TRANSLUCENT,
                                 shading_model=u.MaterialShadingModel.MSM_UNLIT, skel=False)
        if m_scorch is not None:
            g_sc = mcu.MatGraph(m_scorch)
            uv_sc = g_sc.uv(0, -520, 0)
            c_sc_col = g_sc.custom(
                "PlinthScorchCol", u.CustomMaterialOutputType.CMOT_FLOAT3, ("UV",),
                """
                // Smooth subtle dark-charred ash shadow dusting on plinth top (ZERO polka-dot orange blobs!)
                float2 p = (UV - 0.5) * 2.0;
                float r = length(p);
                float softRim = exp(-pow((r - 0.34) / 0.28, 2.0)) * 0.22;
                return float3(0.008, 0.007, 0.007) + float3(0.55, 0.14, 0.02) * softRim;
                """, -220, -100)
            c_sc_op = g_sc.custom(
                "PlinthScorchOp", u.CustomMaterialOutputType.CMOT_FLOAT1, ("UV",),
                "float r = length((UV - 0.5) * 2.0); return pow(saturate(1.0 - smoothstep(0.25, 0.96, r)), 1.6) * 0.78;", -220, 80)
            g_sc.conn(uv_sc, "", c_sc_col, "UV"); g_sc.conn(uv_sc, "", c_sc_op, "UV")
            g_sc.prop(c_sc_col, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
            g_sc.prop(c_sc_op, "", u.MaterialProperty.MP_OPACITY)
            MEL.recompile_material(m_scorch); EAL.save_loaded_asset(m_scorch, False)
            pl_sm = u.load_asset("/Engine/BasicShapes/Plane.Plane")
            if pl_sm is not None:
                sc_a = u.EditorLevelLibrary.spawn_actor_from_class(u.StaticMeshActor, u.Vector(0.0, -1170.0, 0.45), u.Rotator(0, 0, 0))
                sc_a.set_actor_label("CPD_PlinthScorch")
                sc_a.static_mesh_component.set_static_mesh(pl_sm)
                sc_a.static_mesh_component.set_editor_property("cast_shadow", False)
                sc_a.set_actor_scale3d(u.Vector(0.76, 0.76, 1.0))
                sc_a.static_mesh_component.set_material(0, m_scorch)
                ember_actors.append(sc_a)
        grp_cpd_ash.extend(ember_actors)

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
                if any(k in lbl_h or k in sname_h for k in ("Eyelashes", "EyeShell", "EyeEdge", "HairBare", "CloakFurCards")):
                    comp_h.set_editor_property("cast_shadow", False)
                    try:
                        comp_h.set_editor_property("cast_dynamic_shadow", False)
                    except Exception:
                        pass

    level_sub.save_current_level()

    p_sw = a_s1.get_socket_location(u.Name("Socket_HandR_Sword"))
    p_sh = a_s3.get_socket_location(u.Name("Socket_HandL_Shield"))
    # Compute exact unobstructed BACK-SIDE view of the 79cm shield on Skin3_BareChampion (behind & strictly clear of shield rim AND torso!)
    # In Back360_BareChamp (at (0, 420, 0), yaw=180), shield is on viewer's LEFT (+Y side = 420 - 46 = 374, x ~ -12), facing BACKWARD (+X toward camera at +395)!
    # So using Back360_BareChamp (a_bk) gives a 100% GUARANTEED crystal-clear frontal view straight into the open back of the shield, forged concave boss, leather grip & 5 fingers!
    a_bk = grp_bk[0].skeletal_mesh_component
    p_sh_bk = a_bk.get_socket_location(u.Name("Socket_HandL_Shield"))
    mcu.log(TAG, f"Sockets world: Sword=({p_sw.x:.1f},{p_sw.y:.1f},{p_sw.z:.1f}) Shield(s3)=({p_sh.x:.1f},{p_sh.y:.1f},{p_sh.z:.1f}) Shield(bk)=({p_sh_bk.x:.1f},{p_sh_bk.y:.1f},{p_sh_bk.z:.1f})")

    actor_groups = {
        "s1": grp_s1, "s2": grp_s2, "s3": grp_s3, "bk": grp_bk,
        "p_lunge": grp_p_lunge, "p_block": grp_p_block, "p_death": grp_p_death, "p_vic": grp_p_vic,
        "cpd": grp_cpd_hit + grp_cpd_ash,
    }

    shots = [
        {"name": "01_ue5_three_skins_lineup.png",          "res": (1600, 1000), "loc": (1240,    0, 114), "tgt": (0,    0, 106), "fov": 27, "visible_groups": {"s1", "s2", "s3"}},
        {"name": "02_ue5_warking_face_helmet_macro.png",   "res": (1200, 1200), "loc": (185,     0, 176), "tgt": (0,    0, 168), "fov": 30, "visible_groups": {"s1"}},
        {"name": "03_ue5_barechampion_face_hair_macro.png","res": (1200, 1200), "loc": (168,   205, 178), "tgt": (0,  205, 172), "fov": 28, "visible_groups": {"s3"}},
        {"name": "04_ue5_barechampion_back_360.png",       "res": (1200, 1400), "loc": (395,   420, 112), "tgt": (0,  420, 104), "fov": 37, "visible_groups": {"bk"}},
        {"name": "07_ue5_cpd_hittint_dissolve.png",        "res": (1600, 1000), "loc": (670, -1090, 118), "tgt": (0,-1090, 106), "fov": 34, "visible_groups": {"cpd"}},
        {"name": "_raw_grip_sword.png",  "res": (800, 800), "loc": (p_sw.x + 62, p_sw.y - 6, p_sw.z + 10), "tgt": (p_sw.x, p_sw.y + 1, p_sw.z + 6), "fov": 28, "visible_groups": {"s1"}},
        {"name": "_raw_grip_shield.png", "res": (800, 800), "loc": (p_sh_bk.x + 56, p_sh_bk.y - 16, p_sh_bk.z - 10), "tgt": (p_sh_bk.x - 1, p_sh_bk.y + 1, p_sh_bk.z + 1), "fov": 28, "visible_groups": {"bk"}},
        {"name": "_raw_pose_01_idle.png",    "res": (640, 800), "loc": (348,    0, 114), "tgt": (0,    0, 106), "fov": 38, "visible_groups": {"s1"}},
        {"name": "_raw_pose_02_lunge.png",   "res": (640, 800), "loc": (378, -640, 118), "tgt": (0, -640, 104), "fov": 40, "visible_groups": {"p_lunge"}},
        {"name": "_raw_pose_03_block.png",   "res": (640, 800), "loc": (356, -640, 114), "tgt": (0, -640, 104), "fov": 38, "visible_groups": {"p_block"}},
        {"name": "_raw_pose_04_death.png",   "res": (640, 800), "loc": (336, -640, 116), "tgt": (0, -640,  72), "fov": 38, "visible_groups": {"p_death"}},
        {"name": "_raw_pose_05_victory.png", "res": (640, 800), "loc": (372, -640, 124), "tgt": (0, -640, 116), "fov": 39, "visible_groups": {"p_vic"}},
    ]

    R_TT = 375.0
    for idx_a, (tag_a, az_deg) in enumerate((
        ("000_front", 0.0), ("045_front_l", -45.0), ("090_shield", -90.0), ("135_back_l", -135.0),
        ("180_back", 180.0), ("225_back_r", 135.0), ("270_sword", 90.0), ("315_front_r", 45.0),
    )):
        rad = math.radians(az_deg)
        shots.append({
            "name": f"_raw_tt_{idx_a:02d}_{tag_a}.png", "res": (640, 800),
            "loc": (math.cos(rad) * R_TT, math.sin(rad) * R_TT, 116.0), "tgt": (0.0, 0.0, 108.0),
            "fov": 37.0, "visible_groups": {"s1"},
        })

    asm_rep = json.loads((ASM_DIR / "assembly_report.json").read_text(encoding="utf-8"))
    sk_sub = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
    mesh_audit = {}
    all_lod0_locked = True
    for key, sk in sk_meshes.items():
        fname = f"SK_Beowulf_{key}"
        n_lod = int(sk_sub.get_lod_count(sk)) if (sk_sub and hasattr(sk_sub, "get_lod_count")) else 1
        all_lod0_locked = all_lod0_locked and (n_lod == 1)
        mesh_audit[fname] = {
            "lod_count": n_lod, "lod0_lock": (n_lod == 1),
            "material_slots": len(sk.get_editor_property("materials")),
            "morph_targets": len(sk.get_editor_property("morph_targets")),
        }

    audit = {
        "hero": "Beowulf",
        "version": "V4_TRIPO_8K_ZERO_BLUR",
        "ue_root": UE_ROOT,
        "showcase_level": UE_LEVEL,
        "fwd_yaw": round(fwd_yaw, 2),
        "bone_count": asm_rep.get("bone_count", 69),
        "arkit_morph_count": mesh_audit["SK_Beowulf_Body"]["morph_targets"],
        "warking_active_lod0_tris": asm_rep.get("wking_active_tris", 0),
        "barechampion_active_lod0_tris": asm_rep.get("bare_active_tris", 0),
        "all_lod0_locked": all_lod0_locked,
        "texture_count": len(tex),
        "all_textures_never_stream": all(bool(t.get_editor_property("never_stream")) for t in tex.values()),
        "all_textures_vt_disabled": all(not bool(t.get_editor_property("virtual_texture_streaming")) for t in tex.values()),
        "sockets": sock_rep,
        "contact_notifies": contact_notifies,
        "meshes": mesh_audit,
        "skins": ["WarKing", "GrendelBane", "BareChampion"],
    }
    mcu.UE5ShowcaseCaptureV2(world, shots, RENDER_DIR, AUDIT_PATH, audit, actor_groups)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        u.log_error(traceback.format_exc())
        w = u.EditorLevelLibrary.get_editor_world()
        if w:
            u.SystemLibrary.execute_console_command(w, "QUIT_EDITOR")
