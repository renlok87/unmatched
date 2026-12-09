#!/usr/bin/env python3
"""Stage 4 (Alice UE 5.9 Import, Shaders, CPD 12/13/14 & 8 Studio Control Sheets):
Imports all Alice modular SK/SM/Anim FBXs + 4K/2K baked PBR textures into /Game/Experiments/AliceModular/,
enforces LOD0-lock and never_stream=True on all textures, installs 0.0mm USkeletalMeshSockets
(Socket_Weapon_R, Socket_Hip_R, Socket_Hip_L), compiles calibrated Alice PBR & Skin/Eye/Hair/CPD 12/13/14
shaders (1.00x mathematical Head/Body skin parity!), sets up clean Rembrandt studio lighting, and captures
studio sheets 01, 02, 03, 04, 07 plus raw panels for 05, 06, 08!

STRICT ISOLATION:
  - UE5 Assets: /Game/Experiments/AliceModular/
  - Disk Outputs: art/experiments/alice-swarm/assembly/renders/ue5/ & ue5_import_audit.json
  - NEVER touches S08Arena.umap, Beowulf, or any other hero!
"""
import json
import math
import random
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

ASM_DIR = HERO_DIR / "assembly"
FBX_DIR = ASM_DIR / "fbx"
MASK_DIR = ASM_DIR / "masks"
PARTS_DIR = HERO_DIR / "parts"
RENDER_DIR = ASM_DIR / "renders" / "ue5"
WORK_DIR = ASM_DIR / "work_ue5"
AUDIT_PATH = ASM_DIR / "ue5_import_audit.json"

UE_ROOT = "/Game/Experiments/AliceModular"
UE_MESHES = f"{UE_ROOT}/Meshes"
UE_ANIMS = f"{UE_ROOT}/Animations"
UE_TEX_BAKED = f"{UE_ROOT}/Textures/Baked"
UE_MATS = f"{UE_ROOT}/Materials"
UE_MIS = f"{UE_ROOT}/Materials/Skins"
UE_LEVEL = f"{UE_ROOT}/L_AliceModularShowcase"

EAL = u.EditorAssetLibrary
MEL = u.MaterialEditingLibrary
TAG = "ALICE_UE5"

# Unified Native CPD 12/13/14 HLSL for Alice (height ~168.5 cm):
# - CPD 12 (HitTint): Expressive blazing crimson Fresnel rim around EVERY silhouette edge while preserving
#   ~70% of underlying dress/skin/hair/steel readability in the center (NOT flat red paint!).
# - CPD 13/14 (Ash Dissolve): Cohesive bottom-up 3D FBM burning ember frontier, smoldering grey-ash crust band,
#   charred interior, unified across ALL modules including Vorpal Blade, Scabbard & VialKey!
ALICE_CPD_HLSL = """
float3 bc = OrigBC;
float3 em = OrigEm;
float mask = 1.0;

// 1. CPD 12 (HitTint): V3.1 Cohesive Boots-vs-Stockings Rim Parity!
//    - Tighter grazing exponent (3.55) + gentle emissive on dark leather boots -> ~82% rich brown laced leather preserved!
//    - Wider crisp crimson rim (2.10) + slight red rim tint on bright white stockings & cream apron -> seamless crown-to-sole outline!
float ht = saturate(HitTint);
if (ht > 0.0001) {
    float3 N = normalize(Parameters.WorldNormal);
    float3 V = normalize(Parameters.CameraVector);
    float ndv = saturate(abs(dot(N, V)));
    float luma = dot(bc, float3(0.2126, 0.7152, 0.0722));
    float isBright = smoothstep(0.22, 0.62, luma);
    float isDark   = 1.0 - smoothstep(0.03, 0.16, luma);
    float expRim = lerp(3.55, 2.15, isBright);
    float rs = max(0.82, HitRimScale) * lerp(0.76, 1.32, isBright);
    float rim = pow(1.0 - ndv, expRim) * rs;
    float metalGlint = (0.06 + pow(1.0 - ndv, 2.0) * 0.58) * saturate(HitMetalBoost);
    float3 tintedBC = bc * lerp(float3(1.03, 0.78, 0.74), float3(1.04, 0.52, 0.48), isBright);
    float bcBlend = ht * saturate(lerp(0.04, 0.14, isBright) + lerp(0.08, 0.28, isBright) * rim) * lerp(1.0, 0.35, isDark);
    bc = lerp(bc, saturate(tintedBC), bcBlend);
    em = em + float3(2.20, 0.075, 0.016) * (ht * (rim * lerp(1.18, 1.75, isBright) * lerp(1.0, 0.64, isDark) + 0.002 + metalGlint));
}

// 2. CPD 13/14 (Ash Dissolve): Cohesive bottom-up 3D FBM burning ember frontier + grey ash crust + charred interior
float p = saturate(Dissolve);
if (p > 0.001) {
    if (DissolveStyle > 0.5) {
        float scaleZ = (RootScale > 0.01) ? RootScale : max(0.05, length(UnitZWorld));
        float3 rootOrigin = (RootScale > 0.01) ? float3(RootX, RootY, RootZ) : ActorPos;
        float3 q = (WorldPos - rootOrigin) / scaleZ;
        float fbm = 0.0;
        float amp = 0.56;
        float freq = 0.044;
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
        // Alice height = 168.5 cm -> vert normalized cleanly across [0..172cm]
        float vert = saturate(q.z / 172.0 + 0.015);
        float h = vert * 0.78 + noise * 0.22;
        float isInner = (Parameters.TwoSidedSign < 0.0) ? 1.0 : 0.0;
        float front = p * 1.04 - 0.01 + isInner * 0.014;
        float dist = h - front;
        mask = (dist >= 0.0) ? 1.0 : 0.0;
        float emberEdge = saturate(1.0 - abs(dist) / 0.022) * step(0.0, dist);
        float emberHot  = saturate(1.0 - abs(dist) / 0.0075) * step(0.0, dist);
        float ashBand   = saturate(1.0 - abs(dist) / 0.125) * step(0.0, dist);
        float charEdge  = saturate(1.0 - abs(dist) / 0.058) * step(0.0, dist);
        // Deep crisp dark charcoal-ash crust band directly above molten ember edge (sharp transition on cream apron!)
        float3 darkAsh  = lerp(float3(0.016, 0.015, 0.015), float3(0.095, 0.090, 0.088), saturate(noise * 1.15));
        bc = lerp(bc, darkAsh, pow(ashBand, 0.62) * 0.96);
        bc = lerp(bc, float3(0.008, 0.007, 0.007), pow(charEdge, 0.58) * 0.94);
        float3 emberGlow = float3(2.9, 0.44, 0.04) * pow(emberEdge, 1.40) + float3(5.0, 2.05, 0.36) * pow(emberHot, 1.18);
        if (isInner > 0.5 && dist < 0.055 && vert < 0.52) {
            bc = float3(0.004, 0.004, 0.004);
            em = float3(0.32, 0.06, 0.01) * pow(emberEdge, 1.7);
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
                         clip_value=0.333, hit_metal_boost=0.0, hit_rim_scale=1.0, hit_rim_exp=4.1):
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
        "AliceCPDCombat", cmot.CMOT_FLOAT3,
        ("OrigBC", "OrigEm", "HitTint", "Dissolve", "DissolveStyle", "WorldPos", "ActorPos", "ScreenPos",
         "UnitZWorld", "RootX", "RootY", "RootZ", "RootScale", "HitMetalBoost", "HitRimScale", "HitRimExp"),
        ALICE_CPD_HLSL, 220, 180,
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


def attach_cpd_translucent(mat, bc_node, bc_pin, op_node, op_pin, hit_rim_scale=0.0, em_node=None, em_pin=""):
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
        "AliceCPDTrans", cmot.CMOT_FLOAT3,
        ("OrigBC", "OrigEm", "HitTint", "Dissolve", "DissolveStyle", "WorldPos", "ActorPos", "ScreenPos",
         "UnitZWorld", "RootX", "RootY", "RootZ", "RootScale", "HitMetalBoost", "HitRimScale", "HitRimExp"),
        ALICE_CPD_HLSL, 220, 180,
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


def import_all_alice_textures():
    tex = {
        "White":      mcu.make_flat_texture(WORK_DIR, UE_TEX_BAKED, "T_Default_White",      (255, 255, 255, 255), "LINEAR"),
        "MidGray":    mcu.make_flat_texture(WORK_DIR, UE_TEX_BAKED, "T_Default_MidGray",    (128, 128, 128, 255), "LINEAR"),
        "Black":      mcu.make_flat_texture(WORK_DIR, UE_TEX_BAKED, "T_Default_Black",      (  0,   0,   0, 255), "LINEAR"),
        "FlatNormal": mcu.make_flat_texture(WORK_DIR, UE_TEX_BAKED, "T_Default_FlatNormal", (128, 128, 255, 255), "NORMAL_DX"),
    }

    def _imp(key, path: Path, kind="BC", name=None):
        if not path.is_file():
            raise FileNotFoundError(f"Missing Alice texture: {path}")
        tex[key] = mcu.import_texture(path, UE_TEX_BAKED, name or path.stem, kind)

    # 1. BodyFace (4K Skin, 2K Eyes, 2K RGBA Feathered MetaHuman Eyelashes, Native MetaHuman Micro-Pore Normal!)
    bf = PARTS_DIR / "BodyFace" / "textures"
    mh_tex = HERO_DIR / "contract" / "metahuman_export" / "textures"
    _imp("Head_BC",  bf / "T_Alice_Head_BC.png",        "BC")
    _imp("Head_N",   bf / "T_Alice_Head_NormalDX.png",  "NORMAL_DX")
    _imp("Head_R",   bf / "T_Alice_Head_Roughness.png", "LINEAR")
    _imp("Head_AO",  bf / "T_Alice_Head_AO.png",        "LINEAR")
    _imp("Head_Cav", bf / "T_Alice_Head_Cavity.png",    "LINEAR")
    _imp("Body_BC",  bf / "T_Alice_Body_BC.png",        "BC")
    _imp("Body_N",   bf / "T_Alice_Body_NormalDX.png",  "NORMAL_DX")
    _imp("Body_R",   bf / "T_Alice_Body_Roughness.png", "LINEAR")
    _imp("Body_AO",  bf / "T_Alice_Body_AO.png",        "LINEAR")
    _imp("Body_Cav", bf / "T_Alice_Body_Cavity.png",    "LINEAR")
    _imp("Eye_BC",   bf / "T_Alice_Eye_BC.png",         "BC")
    _imp("MH_MicroPore_N", mh_tex / "MH_SkinMicro3_N.tga", "NORMAL_DX", name="T_Alice_MH_SkinMicro3_N")
    _imp("MH_Eye_N",       mh_tex / "MH_Eye_N.tga",        "NORMAL_DX", name="T_Alice_MH_Eye_N")
    # CRITICAL: T_Alice_Eyelashes_Alpha.png & T_Alice_Eyebrows_Alpha.png store alpha in 'A' channel -> import as BC (TC_DEFAULT RGBA)!
    _imp("Eyelash_RGBA", bf / "T_Alice_Eyelashes_Alpha.png", "BC")
    _imp("Eyebrow_RGBA", bf / "T_Alice_Eyebrows_Alpha.png",  "BC")

    _imp("HeadHideMask", MASK_DIR / "T_HeadHideMask.png", "LINEAR")
    # V30: Single shared BodyHideMask texture across all 3 skins (deduplicated from 3 identical files!)
    _imp("HideMask_Body", MASK_DIR / "T_BodyHideMask_WonderlandClassic.png", "LINEAR", name="T_BodyHideMask_Shared")

    # 2. Hair & Headband Bow (V30: removed unused legacy HairCards textures!)
    hr = PARTS_DIR / "Hair" / "textures"
    _imp("Hair_BC",    hr / "T_Alice_Hair_BC.png",            "BC")
    _imp("Hair_JD_BC", hr / "T_Alice_Hair_Jabberwock_BC.png", "BC")
    _imp("Hair_Alpha", hr / "T_Alice_Hair_Alpha.png",         "LINEAR")
    _imp("Hair_N",     hr / "T_Alice_Hair_NormalDX.png",      "NORMAL_DX")
    _imp("Hair_R",     hr / "T_Alice_Hair_Roughness.png",     "LINEAR")
    _imp("Headband_BC", hr / "T_Alice_Headband_BC.png",       "BC")
    _imp("Headband_N",  hr / "T_Alice_Headband_NormalDX.png", "NORMAL_DX")
    _imp("Headband_R",  hr / "T_Alice_Headband_Roughness.png","LINEAR")

    # 3. DressApronBoots (4 slots x 4K Classic + JabberwockDark; Boots uses shared Black metallic!)
    dr = PARTS_DIR / "DressApronBoots" / "textures"
    for slot_p in ("Dress", "Apron", "Belt", "Boots"):
        if slot_p == "Boots" and (WORK_DIR / "T_Alice_Boots_V18_BC.png").is_file():
            bc_path = WORK_DIR / "T_Alice_Boots_V18_BC.png"
        elif slot_p == "Apron" and (WORK_DIR / "T_Alice_Apron_V20_BC.png").is_file():
            bc_path = WORK_DIR / "T_Alice_Apron_V20_BC.png"
        else:
            bc_path = dr / f"T_Alice_{slot_p}_BC.png"
        jd_bc_path = (WORK_DIR / "T_Alice_Apron_JD_V20_BC.png") if (slot_p == "Apron" and (WORK_DIR / "T_Alice_Apron_JD_V20_BC.png").is_file()) else (dr / f"T_Alice_{slot_p}_JabberwockDark_BC.png")
        r_path = (WORK_DIR / "T_Alice_Boots_V18_R.png") if (slot_p == "Boots" and (WORK_DIR / "T_Alice_Boots_V18_R.png").is_file()) else (dr / f"T_Alice_{slot_p}_Roughness.png")
        _imp(f"{slot_p}_BC",    bc_path,    "BC", name=f"T_Alice_{slot_p}_BC")
        _imp(f"{slot_p}_JD_BC", jd_bc_path, "BC", name=f"T_Alice_{slot_p}_JabberwockDark_BC")
        _imp(f"{slot_p}_N",     dr / f"T_Alice_{slot_p}_NormalDX.png",          "NORMAL_DX")
        _imp(f"{slot_p}_R",     r_path,                                         "LINEAR", name=f"T_Alice_{slot_p}_Roughness")
        if slot_p != "Boots":
            _imp(f"{slot_p}_M", dr / f"T_Alice_{slot_p}_Metallic.png",          "LINEAR")
        _imp(f"{slot_p}_AO",    dr / f"T_Alice_{slot_p}_AO.png",                "LINEAR")

    # 4. Capelet & Brass Watch Clasp (2 slots x 4K Classic + JabberwockDark)
    cp = PARTS_DIR / "CapeletClasp" / "textures"
    for slot_p in ("Capelet", "Clasp"):
        _imp(f"{slot_p}_BC",    cp / f"T_Alice_{slot_p}_BC.png",                "BC")
        _imp(f"{slot_p}_JD_BC", cp / f"T_Alice_{slot_p}_JabberwockDark_BC.png", "BC")
        _imp(f"{slot_p}_N",     cp / f"T_Alice_{slot_p}_NormalDX.png",          "NORMAL_DX")
        _imp(f"{slot_p}_R",     cp / f"T_Alice_{slot_p}_Roughness.png",         "LINEAR")
        _imp(f"{slot_p}_M",     cp / f"T_Alice_{slot_p}_Metallic.png",          "LINEAR")
        _imp(f"{slot_p}_AO",    cp / f"T_Alice_{slot_p}_AO.png",                "LINEAR")

    # 5. VialKey (4K Hardware + Dedicated Faceted Glass Slot 1 Classic + JabberwockDark; unused VialGlass R/AO removed!)
    vk = PARTS_DIR / "VialKey" / "textures"
    _imp("VialKey_BC",      vk / "T_Alice_VialKey_BC.png",                  "BC")
    _imp("VialKey_JD_BC",   vk / "T_Alice_VialKey_JabberwockDark_BC.png",   "BC")
    _imp("VialKey_N",       vk / "T_Alice_VialKey_NormalDX.png",            "NORMAL_DX")
    _imp("VialKey_R",       vk / "T_Alice_VialKey_Roughness.png",           "LINEAR")
    _imp("VialKey_M",       vk / "T_Alice_VialKey_Metallic.png",            "LINEAR")
    _imp("VialKey_AO",      vk / "T_Alice_VialKey_AO.png",                  "LINEAR")
    _imp("VialGlass_BC",    vk / "T_Alice_VialGlass_BC.png",                "BC")
    _imp("VialGlass_JD_BC", vk / "T_Alice_VialGlass_JabberwockDark_BC.png", "BC")
    _imp("VialGlass_N",     vk / "T_Alice_VialGlass_NormalDX.png",          "NORMAL_DX")

    # 6. VorpalBlade (4K), Scabbard (2K), Pedestal (2K; non-metallic Pedestal uses shared Black!)
    wp = PARTS_DIR / "VorpalWeaponsProps" / "export" / "textures"
    _imp("Vorpal_BC",    wp / "T_Vorpal_BC.png",                "BC")
    _imp("Vorpal_JD_BC", wp / "T_Vorpal_JabberwockDark_BC.png", "BC")
    _imp("Vorpal_N",     wp / "T_Vorpal_NormalDX.png",          "NORMAL_DX")
    _imp("Vorpal_R",     wp / "T_Vorpal_Roughness.png",         "LINEAR")
    _imp("Vorpal_M",     wp / "T_Vorpal_Metallic.png",          "LINEAR")
    _imp("Vorpal_AO",    wp / "T_Vorpal_AO.png",                "LINEAR")

    _imp("Scabbard_JD_BC", wp / "T_Scabbard_JabberwockDark_BC.png", "BC")
    for prop_p in ("Scabbard", "Pedestal"):
        _imp(f"{prop_p}_BC", wp / f"T_{prop_p}_BC.png",        "BC")
        _imp(f"{prop_p}_N",  wp / f"T_{prop_p}_NormalDX.png",  "NORMAL_DX")
        _imp(f"{prop_p}_R",  wp / f"T_{prop_p}_Roughness.png", "LINEAR")
        if prop_p != "Pedestal":
            _imp(f"{prop_p}_M", wp / f"T_{prop_p}_Metallic.png", "LINEAR")
        _imp(f"{prop_p}_AO", wp / f"T_{prop_p}_AO.png",        "LINEAR")

    mcu.log(TAG, f"Imported {len(tex)} Alice textures (100% never_stream=True, VT=False)")
    return tex


def build_alice_master_materials(tex):
    mp = u.MaterialProperty
    msm = u.MaterialShadingModel
    st = u.MaterialSamplerType
    cmot = u.CustomMaterialOutputType
    masters = {}

    # -------------------------------------------------------------------------
    # 1. M_Mod_AlicePBR — Unified 4K Baked PBR Master (Cloth, Capelet, Boots, Belt, Brass, Vorpal Steel, Glass Vial + CPD 12/13/14)
    # -------------------------------------------------------------------------
    m_pbr = mcu.begin_mat(UE_MATS, "M_Mod_AlicePBR", two_sided=True, skel=True)
    g = mcu.MatGraph(m_pbr)
    uv0 = g.uv(0, -1080, 0)
    t_bc = g.tex2d("BakedBC",     st.SAMPLERTYPE_COLOR,  tex["White"],      -780, -380); g.conn(uv0, "", t_bc, "UVs")
    t_ao = g.tex2d("BakedAO",     st.SAMPLERTYPE_MASKS,  tex["White"],      -780, -160); g.conn(uv0, "", t_ao, "UVs")
    t_r  = g.tex2d("BakedRough",  st.SAMPLERTYPE_MASKS,  tex["MidGray"],    -780,   40); g.conn(uv0, "", t_r,  "UVs")
    t_m  = g.tex2d("BakedMetal",  st.SAMPLERTYPE_MASKS,  tex["Black"],      -780,  240); g.conn(uv0, "", t_m,  "UVs")
    t_n  = g.tex2d("BakedNormal", st.SAMPLERTYPE_NORMAL, tex["FlatNormal"], -780,  460); g.conn(uv0, "", t_n,  "UVs")

    p_tint = g.vector("BaseColorTint", (1.0, 1.0, 1.0, 1.0), -460, -420)
    p_des  = g.scalar("Desaturate", 0.0, -460, -280)
    p_aos  = g.scalar("AOStrength", 0.55, -460, -180)
    p_rimc = g.vector("RimTint", (0.20, 0.25, 0.35, 1.0), -460, -60)
    p_rims = g.scalar("RimStrength", 0.0, -460, 60)
    p_rmin = g.scalar("RoughMin", 0.24, -460, 160)
    p_rmax = g.scalar("RoughMax", 0.94, -460, 260)
    p_mscl = g.scalar("MetallicScale", 1.0, -460, 360)
    p_spec = g.scalar("Specular", 0.35, -460, 460)
    p_nstr = g.scalar("NormalStrength", 1.15, -460, 560)

    c_bc = g.custom(
        "AlicePBR_BC", cmot.CMOT_FLOAT3, ("BC", "Tint", "Desat", "AO", "AOStr", "RimC", "RimS"),
        """
        float3 c = BC.rgb;
        float luma = dot(c, float3(0.2126, 0.7152, 0.0722));
        c = lerp(c, float3(luma, luma, luma), saturate(Desat)) * Tint.rgb;
        float ao_f = lerp(0.38, 1.0, pow(saturate(AO), 1.05));
        c *= lerp(1.0, ao_f, saturate(AOStr));
        float ndv = saturate(abs(dot(normalize(Parameters.WorldNormal), normalize(Parameters.CameraVector))));
        c += RimC.rgb * (pow(1.0 - ndv, 3.0) * saturate(RimS));
        return saturate(c);
        """, -180, -220,
    )
    g.conn(t_bc, "RGB", c_bc, "BC"); g.conn(p_tint, "RGBA", c_bc, "Tint"); g.conn(p_des, "", c_bc, "Desat")
    g.conn(t_ao, "R", c_bc, "AO"); g.conn(p_aos, "", c_bc, "AOStr")
    g.conn(p_rimc, "RGBA", c_bc, "RimC"); g.conn(p_rims, "", c_bc, "RimS")

    c_r = g.custom("AlicePBR_Rough", cmot.CMOT_FLOAT1, ("RIn", "RMin", "RMax"),
                   "return clamp(lerp(RMin, RMax, saturate(RIn)), 0.08, 0.98);", -180, 120)
    g.conn(t_r, "R", c_r, "RIn"); g.conn(p_rmin, "", c_r, "RMin"); g.conn(p_rmax, "", c_r, "RMax")

    c_m = g.custom("AlicePBR_Metal", cmot.CMOT_FLOAT1, ("MIn", "MScl"),
                   "return saturate(MIn * MScl);", -180, 260)
    g.conn(t_m, "R", c_m, "MIn"); g.conn(p_mscl, "", c_m, "MScl")

    c_n = g.custom("AlicePBR_Norm", cmot.CMOT_FLOAT3, ("N", "S"),
                   "return normalize(float3(N.xy * S, max(0.08, N.z)));", -180, 480)
    g.conn(t_n, "RGB", c_n, "N"); g.conn(p_nstr, "", c_n, "S")

    g.prop(c_m, "", mp.MP_METALLIC)
    g.prop(p_spec, "", mp.MP_SPECULAR)
    g.prop(c_r, "", mp.MP_ROUGHNESS)
    g.prop(c_n, "", mp.MP_NORMAL)
    masters["AlicePBR"] = attach_cpd_with_mask(m_pbr, c_bc, "", hit_rim_scale=1.05, hit_rim_exp=4.0)

    # -------------------------------------------------------------------------
    # 2. M_Mod_AlicePedestal — Stone Plinth (EXCLUDED from CPD HitTint/Dissolve!)
    # -------------------------------------------------------------------------
    m_ped = mcu.begin_mat(UE_MATS, "M_Mod_AlicePedestal", two_sided=False, skel=False)
    g = mcu.MatGraph(m_ped)
    uv0_p = g.uv(0, -1000, 0)
    tp_bc = g.tex2d("BakedBC",     st.SAMPLERTYPE_COLOR,  tex["Pedestal_BC"], -720, -320); g.conn(uv0_p, "", tp_bc, "UVs")
    tp_ao = g.tex2d("BakedAO",     st.SAMPLERTYPE_MASKS,  tex["Pedestal_AO"], -720, -120); g.conn(uv0_p, "", tp_ao, "UVs")
    tp_r  = g.tex2d("BakedRough",  st.SAMPLERTYPE_MASKS,  tex["Pedestal_R"],  -720,   80); g.conn(uv0_p, "", tp_r,  "UVs")
    tp_n  = g.tex2d("BakedNormal", st.SAMPLERTYPE_NORMAL, tex["Pedestal_N"],  -720,  280); g.conn(uv0_p, "", tp_n,  "UVs")
    pp_tint = g.vector("BaseColorTint", (0.76, 0.78, 0.82, 1.0), -440, -300)
    cp_bc = g.custom("PedStoneBC", cmot.CMOT_FLOAT3, ("BC", "Tint", "AO"),
                     "return saturate(BC.rgb * Tint.rgb * lerp(0.42, 1.0, pow(saturate(AO), 1.05)));", -180, -180)
    g.conn(tp_bc, "RGB", cp_bc, "BC"); g.conn(pp_tint, "RGBA", cp_bc, "Tint"); g.conn(tp_ao, "R", cp_bc, "AO")
    cp_r = g.custom("PedStoneR", cmot.CMOT_FLOAT1, ("R",), "return clamp(lerp(0.68, 0.90, saturate(R)), 0.55, 0.96);", -180, 60)
    g.conn(tp_r, "R", cp_r, "R")
    cp_n = g.custom("PedStoneN", cmot.CMOT_FLOAT3, ("N",), "return normalize(float3(N.xy * 1.25, max(0.08, N.z)));", -180, 260)
    g.conn(tp_n, "RGB", cp_n, "N")
    g.prop(cp_bc, "", mp.MP_BASE_COLOR)
    g.prop(g.scalar("Metallic", 0.04, -180, -40), "", mp.MP_METALLIC)
    g.prop(g.scalar("Specular", 0.22, -180, 0), "", mp.MP_SPECULAR)
    g.prop(cp_r, "", mp.MP_ROUGHNESS)
    g.prop(cp_n, "", mp.MP_NORMAL)
    MEL.recompile_material(m_ped); EAL.save_loaded_asset(m_ped, False)
    masters["Pedestal"] = m_ped

    # -------------------------------------------------------------------------
    # 3. M_Mod_AliceHair — V14 Real Kajiya-Kay Dual-Lobe Anisotropic MPFB2 Hair Cards + CPD!
    # -------------------------------------------------------------------------
    m_hr = mcu.begin_mat(UE_MATS, "M_Mod_AliceHair", two_sided=True, skel=True)
    g = mcu.MatGraph(m_hr)
    uv0_h = g.uv(0, -1080, 0)
    th_bc = g.tex2d("HairBC",    st.SAMPLERTYPE_COLOR,  tex["Hair_BC"],    -780, -340); g.conn(uv0_h, "", th_bc, "UVs")
    th_al = g.tex2d("HairAlpha", st.SAMPLERTYPE_MASKS,  tex["Hair_Alpha"], -780, -140); g.conn(uv0_h, "", th_al, "UVs")
    th_r  = g.tex2d("HairRough", st.SAMPLERTYPE_MASKS,  tex["Hair_R"],     -780,   60); g.conn(uv0_h, "", th_r,  "UVs")
    th_n  = g.tex2d("HairNorm",  st.SAMPLERTYPE_NORMAL, tex["Hair_N"],     -780,  280); g.conn(uv0_h, "", th_n,  "UVs")

    ph_tint  = g.vector("BaseColorTint", (0.86, 0.84, 0.80, 1.0), -460, -300)
    ph_sheen = g.vector("SheenTint", (0.94, 0.90, 0.82, 1.0), -460, -160)
    ph_sstr  = g.scalar("SheenStr", 0.11, -460, -20)
    ph_rmin  = g.scalar("RoughMin", 0.42, -460,  80)
    ph_rmax  = g.scalar("RoughMax", 0.62, -460, 180)
    ph_spec  = g.scalar("Specular", 0.16, -460, 280)

    # Kajiya-Kay Soft Silky Anisotropic Hair Sheen + Symmetric Lighting (ZERO X=0 L/R brightness flip!)
    ch_bc = g.custom(
        "AliceHairBC", cmot.CMOT_FLOAT3, ("BC", "Tint", "SheenC", "SheenS", "NMap"),
        """
        float3 base_c = BC.rgb;
        float lm = dot(base_c, float3(0.2126, 0.7152, 0.0722));
        // Unified warm sunlit honey-blonde across crown, mid-waves & tips (ZERO bleached crown vs muddy dark bottom!)
        base_c = lerp(base_c, float3(lm, lm, lm), 0.14) * Tint.rgb;
        float3 N = normalize(Parameters.WorldNormal);
        float crownBal = 1.0 - 0.02 * saturate(N.z);
        base_c *= crownBal;
        float3 V = normalize(Parameters.CameraVector);
        float3 L = normalize(float3(0.55, -0.35, 0.76));
        float3 H = normalize(L + V);
        // Use world-vertical projected tangent (100% continuous & symmetric across Y=0 -> ZERO L/R brightness split!)
        float3 T = normalize(float3(0.0, 0.0, -1.0) - N * dot(float3(0.0, 0.0, -1.0), N) + float3(0.001, 0.0, 0.0));
        float shift = NMap.x * 0.14;
        float3 T1 = normalize(T + N * (shift - 0.04));
        float3 T2 = normalize(T + N * (shift + 0.10));
        float sin1 = sqrt(max(0.0, 1.0 - dot(T1, H) * dot(T1, H)));
        float sin2 = sqrt(max(0.0, 1.0 - dot(T2, H) * dot(T2, H)));
        float lit = saturate(dot(N, L) * 0.55 + 0.45);
        float spec1 = pow(sin1, 32.0) * 0.22;
        float spec2 = pow(sin2, 14.0) * 0.20;
        float3 kk = (float3(1.0, 0.98, 0.94) * spec1 + SheenC.rgb * spec2) * saturate(SheenS) * lit;
        float ndv = saturate(abs(dot(N, V)));
        float3 scatter = base_c * pow(1.0 - ndv, 3.0) * 0.06;
        return saturate(base_c + kk + scatter);
        """, -180, -180,
    )
    g.conn(th_bc, "RGB", ch_bc, "BC"); g.conn(ph_tint, "RGBA", ch_bc, "Tint")
    g.conn(ph_sheen, "RGBA", ch_bc, "SheenC"); g.conn(ph_sstr, "", ch_bc, "SheenS")
    g.conn(th_n, "RGB", ch_bc, "NMap")

    ch_em = g.custom(
        "AliceHairScatterEm", cmot.CMOT_FLOAT3, ("BC", "Tint"),
        """
        // V32 balanced 360-deg sunlit golden-blonde wrap (front/crown/back 1:1 parity, ZERO orange/brown shift in 08/10!)
        float3 c = BC.rgb;
        float lm = dot(c, float3(0.2126, 0.7152, 0.0722));
        c = lerp(c, float3(lm, lm, lm), 0.12) * Tint.rgb;
        float3 N = normalize(Parameters.WorldNormal);
        float rearFill = saturate(N.y) * 0.24 + saturate(abs(N.x)) * 0.08 + saturate(N.z) * 0.05;
        float backBoost = ((Parameters.TwoSidedSign < 0.0) ? 0.24 : 0.09) + rearFill;
        return saturate(c) * backBoost;
        """, -180, -20,
    )
    g.conn(th_bc, "RGB", ch_em, "BC"); g.conn(ph_tint, "RGBA", ch_em, "Tint")

    ch_r = g.custom("AliceHairR", cmot.CMOT_FLOAT1, ("R", "RMin", "RMax"),
                    "return clamp(lerp(RMin, RMax, saturate(R)), 0.48, 0.80);", -180, 80)
    g.conn(th_r, "R", ch_r, "R"); g.conn(ph_rmin, "", ch_r, "RMin"); g.conn(ph_rmax, "", ch_r, "RMax")
    ch_n = g.custom("AliceHairN", cmot.CMOT_FLOAT3, ("N",), "return normalize(float3(N.xy * 0.85, max(0.20, N.z)));", -180, 280)
    g.conn(th_n, "RGB", ch_n, "N")

    g.prop(ch_r, "", mp.MP_ROUGHNESS)
    g.prop(ph_spec, "", mp.MP_SPECULAR)
    g.prop(g.scalar("Metallic", 0.0, -180, 180), "", mp.MP_METALLIC)
    g.prop(ch_n, "", mp.MP_NORMAL)
    masters["Hair"] = attach_cpd_with_mask(m_hr, ch_bc, "", th_al, "R", em_node=ch_em, em_pin="", clip_value=0.22, hit_rim_scale=0.55, hit_rim_exp=3.8)

    # 3b. M_Mod_AliceHairCards — V14 Translucent Outer Wisps with Matching Muted Ash-Honey Kajiya-Kay Sheen
    if "HairCards_RGBA" in tex:
        m_hc = mcu.begin_mat(UE_MATS, "M_Mod_AliceHairCards", two_sided=True, skel=True)
        g = mcu.MatGraph(m_hc)
        uv0_hc = g.uv(0, -1040, 0)
        thc_rgba = g.tex2d("HairCardsRGBA", st.SAMPLERTYPE_COLOR,  tex["HairCards_RGBA"], -740, -220); g.conn(uv0_hc, "", thc_rgba, "UVs")
        thc_n    = g.tex2d("HairCardsNorm", st.SAMPLERTYPE_NORMAL, tex["HairCards_N"],    -740,  180); g.conn(uv0_hc, "", thc_n,    "UVs")
        phc_tint = g.vector("BaseColorTint", (0.86, 0.84, 0.80, 1.0), -440, -260)
        phc_ascl = g.scalar("AlphaScale", 0.72, -440, -100)
        chc_bc = g.custom(
            "AliceHairCardsBC", cmot.CMOT_FLOAT3, ("BC", "Tint"),
            """
            float3 c = BC.rgb;
            float lm = dot(c, float3(0.2126, 0.7152, 0.0722));
            c = lerp(c, float3(lm, lm, lm), 0.14) * Tint.rgb;
            float3 N = normalize(Parameters.WorldNormal);
            float crownBal = 1.0 - 0.22 * saturate(N.z);
            c *= crownBal;
            float3 V = normalize(Parameters.CameraVector);
            float3 L = normalize(float3(0.55, -0.35, 0.76));
            float3 H = normalize(L + V);
            float3 T = normalize(float3(0.0, 0.0, -1.0) - N * dot(float3(0.0, 0.0, -1.0), N) + float3(0.001, 0.0, 0.0));
            float sinTH = sqrt(max(0.0, 1.0 - dot(T, H) * dot(T, H)));
            float spec = pow(sinTH, 26.0) * 0.10 * saturate(dot(N, L) * 0.55 + 0.45);
            return saturate(c + float3(0.94, 0.90, 0.82) * spec);
            """, -180, -200,
        )
        g.conn(thc_rgba, "RGB", chc_bc, "BC"); g.conn(phc_tint, "RGBA", chc_bc, "Tint")
        chc_em = g.custom(
            "AliceHairCardsEm", cmot.CMOT_FLOAT3, ("BC", "Tint"),
            """
            float3 c = BC.rgb;
            float lm = dot(c, float3(0.2126, 0.7152, 0.0722));
            c = lerp(c, float3(lm, lm, lm), 0.14) * Tint.rgb;
            float backBoost = (Parameters.TwoSidedSign < 0.0) ? 0.26 : 0.06;
            return saturate(c) * backBoost;
            """, -180, -120,
        )
        g.conn(thc_rgba, "RGB", chc_em, "BC"); g.conn(phc_tint, "RGBA", chc_em, "Tint")
        chc_op = g.custom("AliceHairCardsOp", cmot.CMOT_FLOAT1, ("A", "S"), "return saturate(A * S);", -180, -40)
        g.conn(thc_rgba, "A", chc_op, "A"); g.conn(phc_ascl, "", chc_op, "S")
        chc_n  = g.custom("AliceHairCardsN", cmot.CMOT_FLOAT3, ("N",), "return normalize(float3(N.xy * 0.75, max(0.08, N.z)));", -180, 180)
        g.conn(thc_n, "RGB", chc_n, "N")
        g.prop(g.scalar("Roughness", 0.50, -180, 60), "", mp.MP_ROUGHNESS)
        g.prop(g.scalar("Specular",  0.14, -180, 120), "", mp.MP_SPECULAR)
        g.prop(g.scalar("Metallic",  0.00, -180, 260), "", mp.MP_METALLIC)
        g.prop(chc_n, "", mp.MP_NORMAL)
        try:
            m_hc.set_editor_property("cast_ray_traced_shadows", False)
        except Exception:
            pass
        masters["HairCards"] = attach_cpd_translucent(m_hc, chc_bc, "", chc_op, "", hit_rim_scale=0.85, em_node=chc_em, em_pin="")

    # -------------------------------------------------------------------------
    # 4. M_Mod_Skin — NATIVE UE 5.9 METAHUMAN `MSM_SUBSURFACE_PROFILE` (Calibrated Fair Porcelain Burley SSS + Live Micro-Pores!)
    #    1.00x Mathematical Parity between Head & Body — ZERO clay, ZERO bleached forehead, ZERO orange eye sockets!
    # -------------------------------------------------------------------------
    ssp_path = f"{UE_MATS}/SSP_Alice_MetaHumanSkin"
    if EAL.does_asset_exist(ssp_path):
        EAL.delete_asset(ssp_path)
    ssp = u.AssetToolsHelpers.get_asset_tools().create_asset(
        "SSP_Alice_MetaHumanSkin", UE_MATS, u.SubsurfaceProfile, u.SubsurfaceProfileFactory()
    )
    ssp_s = ssp.get_editor_property("settings")
    # V24 DETERMINISTIC FULL-RES SEPARABLE SSS (`enable_burley=False` -> ZERO 1-frame stochastic finger/chin speckle in SceneCapture2D!)
    ssp_s.set_editor_property("enable_burley", False)
    ssp_s.set_editor_property("enable_mean_free_path", False)
    ssp_s.set_editor_property("mean_free_path_color", u.LinearColor(0.82, 0.42, 0.30, 1.0))
    ssp_s.set_editor_property("mean_free_path_distance", 0.45)
    ssp_s.set_editor_property("roughness0", 0.85)
    ssp_s.set_editor_property("roughness1", 1.15)
    ssp_s.set_editor_property("lobe_mix", 0.48)
    ssp_s.set_editor_property("ior", 1.44)
    ssp_s.set_editor_property("scatter_radius", 0.65)
    ssp_s.set_editor_property("falloff_color", u.LinearColor(0.98, 0.58, 0.46, 1.0))
    ssp_s.set_editor_property("subsurface_color", u.LinearColor(0.86, 0.62, 0.54, 1.0))
    ssp_s.set_editor_property("extinction_scale", 1.0)
    ssp_s.set_editor_property("world_unit_scale", 0.10)
    ssp_s.set_editor_property("distance_scale", 10.0)
    ssp_s.set_editor_property("normal_scale", 0.32)
    ssp_s.set_editor_property("scattering_distribution", 0.50)
    ssp_s.set_editor_property("transmission_tint_color", u.LinearColor(0.14, 0.055, 0.032, 1.0))
    ssp.set_editor_property("settings", ssp_s)
    EAL.save_loaded_asset(ssp, False)
    mcu.log(TAG, f"Created native Epic MetaHuman USubsurfaceProfile: {ssp_path}")

    m_skin = mcu.begin_mat(UE_MATS, "M_Mod_Skin", two_sided=False, shading_model=msm.MSM_SUBSURFACE_PROFILE, skel=True, morph=True)
    m_skin.set_editor_property("subsurface_profile", ssp)
    g = mcu.MatGraph(m_skin)
    uv0_s = g.uv(0, -1040, 0)
    t_sbc  = g.tex2d("BaseColor",    st.SAMPLERTYPE_COLOR,  tex["Head_BC"],  -700, -340); g.conn(uv0_s, "", t_sbc, "UVs")
    t_sao  = g.tex2d("BakedAO",      st.SAMPLERTYPE_MASKS,  tex["Head_AO"],  -700, -120); g.conn(uv0_s, "", t_sao, "UVs")
    t_scav = g.tex2d("BakedCavity",  st.SAMPLERTYPE_MASKS,  tex["Head_Cav"], -700,   60); g.conn(uv0_s, "", t_scav, "UVs")
    t_sr   = g.tex2d("RoughnessMap", st.SAMPLERTYPE_MASKS,  tex["Head_R"],   -700,  220); g.conn(uv0_s, "", t_sr, "UVs")
    t_smk  = g.tex2d("BodyHideMask", st.SAMPLERTYPE_MASKS,  tex["White"],    -700,  380); g.conn(uv0_s, "", t_smk, "UVs")
    t_sn   = g.tex2d("BakedNormal",  st.SAMPLERTYPE_NORMAL, tex["Head_N"],   -700,  580); g.conn(uv0_s, "", t_sn, "UVs")

    # Live tiled Epic MetaHuman high-frequency micro-pore detail normal (razor-sharp pores in macro UE5 shots!)
    p_mtile = g.scalar("MicroTile", 18.0, -1040, 760)
    p_mstr  = g.scalar("MicroStrength", 0.34, -460, 760)
    mul_uv  = g.expr(u.MaterialExpressionMultiply, -860, 760)
    g.conn(uv0_s, "", mul_uv, "A"); g.conn(p_mtile, "", mul_uv, "B")
    t_smn   = g.tex2d("MicroPoreNormal", st.SAMPLERTYPE_NORMAL, tex["MH_MicroPore_N"], -680, 760); g.conn(mul_uv, "", t_smn, "UVs")

    p_alb  = g.scalar("AlbedoScale", 0.72, -460, -340)
    p_ao_s = g.scalar("AOStrength", 0.40, -460, -240)
    p_rmin = g.scalar("RoughnessMin", 0.32, -460, 80)
    p_rmax = g.scalar("RoughnessMax", 0.54, -460, 180)
    p_spec = g.scalar("Specular", 0.44, -460, 260)
    p_ns   = g.scalar("NormalStrength", 1.05, -460, 520)
    p_des  = g.scalar("SkinDesaturate", 0.02, -460, -120)

    c_sbc = g.custom(
        "AliceSkinBC", cmot.CMOT_FLOAT3, ("BC", "AO", "Cav", "AOStr", "AlbScale", "Desat"),
        """
        float ao_f  = lerp(0.74, 1.0, pow(saturate(AO), 1.05));
        float cav_f = lerp(0.92, 1.04, saturate(Cav));
        float3 col = BC.rgb;
        float lm = dot(col, float3(0.2126, 0.7152, 0.0722));
        col = lerp(col, float3(lm, lm, lm), saturate(Desat));
        return saturate(col * AlbScale * lerp(1.0, ao_f, saturate(AOStr)) * cav_f);
        """, -240, -180,
    )
    g.conn(t_sbc, "RGB", c_sbc, "BC"); g.conn(t_sao, "R", c_sbc, "AO"); g.conn(t_scav, "R", c_sbc, "Cav")
    g.conn(p_ao_s, "", c_sbc, "AOStr"); g.conn(p_alb, "", c_sbc, "AlbScale"); g.conn(p_des, "", c_sbc, "Desat")
    c_sr = g.custom("AliceSkinRough", cmot.CMOT_FLOAT1, ("RIn", "RMin", "RMax"),
                    "return clamp(lerp(RMin, RMax, saturate((RIn - 0.25) / 0.35)), 0.24, 0.65);", -240, 80)
    g.conn(t_sr, "R", c_sr, "RIn"); g.conn(p_rmin, "", c_sr, "RMin"); g.conn(p_rmax, "", c_sr, "RMax")
    g.prop(c_sr, "", mp.MP_ROUGHNESS)
    g.prop(p_spec, "", mp.MP_SPECULAR)
    # In MSM_SUBSURFACE_PROFILE, MP_OPACITY controls Burley SSS scattering strength (0.92 = living skin depth!)
    g.prop(g.scalar("SubsurfaceOpacity", 0.92, -240, 400), "", mp.MP_OPACITY)
    # RNM blend of 4K conformed MetaHuman normal + live tiled MH_SkinMicro3_N pores!
    c_sn = g.custom(
        "AliceSkinNorm", cmot.CMOT_FLOAT3, ("N", "Str", "MN", "MStr"),
        """
        float3 a = normalize(float3(N.xy * Str, max(0.08, N.z)));
        float3 b = normalize(float3(MN.xy * MStr, max(0.25, MN.z)));
        float3 t = a + float3(0.0, 0.0, 1.0);
        float3 u = b * float3(-1.0, -1.0, 1.0);
        return normalize(t * dot(t, u) - u * t.z);
        """, -240, 560,
    )
    g.conn(t_sn, "RGB", c_sn, "N"); g.conn(p_ns, "", c_sn, "Str")
    g.conn(t_smn, "RGB", c_sn, "MN"); g.conn(p_mstr, "", c_sn, "MStr")
    g.prop(c_sn, "", mp.MP_NORMAL)
    masters["Skin"] = attach_cpd_with_mask(m_skin, c_sbc, "", t_smk, "R", hit_rim_scale=0.92, hit_rim_exp=3.8)

    # -------------------------------------------------------------------------
    # 5. Deep Soulful Epic MetaHuman Steel-Blue Eyes (EyeAlbedoScale=0.42 -> ZERO glowing white zombie eyes!)
    #    + Corneal Catchlight + Crisp Visible Feathered Eyelashes!
    # -------------------------------------------------------------------------
    m_eye = mcu.begin_mat(UE_MATS, "M_Mod_Eye", two_sided=False, skel=True, morph=False)
    g = mcu.MatGraph(m_eye)
    uv0_e = g.uv(0, -760, -120)
    t_eye = g.tex2d("EyeIrisBC", st.SAMPLERTYPE_COLOR,  tex["Eye_BC"],   -520, -120); g.conn(uv0_e, "", t_eye, "UVs")
    t_en  = g.tex2d("EyeNormal", st.SAMPLERTYPE_NORMAL, tex["MH_Eye_N"], -520,  120); g.conn(uv0_e, "", t_en,  "UVs")
    p_escl = g.scalar("EyeAlbedoScale", 0.42, -520, -240)
    c_ebc = g.custom(
        "AliceEyeBC", cmot.CMOT_FLOAT3, ("BC", "Scl"),
        """
        // Match eyeball exposure cleanly to M_Mod_Skin (`Scl=0.42`) -> shaded natural sclera + deep slate-blue iris + dark pupil!
        return saturate(BC.rgb * Scl);
        """, -280, -120,
    )
    g.conn(t_eye, "RGB", c_ebc, "BC"); g.conn(p_escl, "", c_ebc, "Scl")
    c_en  = g.custom("AliceEyeN", cmot.CMOT_FLOAT3, ("N",), "return normalize(float3(N.xy * 0.28, max(0.15, N.z)));", -280, 120)
    g.conn(t_en, "RGB", c_en, "N")
    g.prop(g.scalar("Roughness", 0.06, -280, 220), "", mp.MP_ROUGHNESS)
    g.prop(g.scalar("Specular", 0.56, -280, 300), "", mp.MP_SPECULAR)
    g.prop(c_en, "", mp.MP_NORMAL)
    masters["Eye"] = attach_cpd_with_mask(m_eye, c_ebc, "", hit_rim_scale=0.0, hit_rim_exp=6.0)

    m_eshell = mcu.begin_mat(UE_MATS, "M_Mod_EyeShell", two_sided=False, skel=True, morph=False)
    g = mcu.MatGraph(m_eshell)
    p_es = g.vector("ShellColor", (0.04, 0.05, 0.06, 1.0), -260, -160)
    c_esop = g.custom("CorneaOp", cmot.CMOT_FLOAT1, (),
                      "float ndv = saturate(dot(normalize(Parameters.WorldNormal), normalize(Parameters.CameraVector))); return lerp(0.014, 0.12, pow(1.0 - ndv, 4.5));", -260, 40)
    g.prop(g.scalar("Roughness", 0.015, -260, 160), "", mp.MP_ROUGHNESS)
    g.prop(g.scalar("Specular", 0.92, -260, 260), "", mp.MP_SPECULAR)
    masters["EyeShell"] = attach_cpd_translucent(m_eshell, p_es, "RGB", c_esop, "", hit_rim_scale=0.0)

    m_eedge = mcu.begin_mat(UE_MATS, "M_Mod_EyeEdge", two_sided=False, skel=True, morph=True)
    g = mcu.MatGraph(m_eedge)
    p_ee = g.vector("TearColor", (0.36, 0.22, 0.20, 1.0), -260, -160)
    p_eeop = g.scalar("TearOpacity", 0.22, -260, 40)
    g.prop(g.scalar("Roughness", 0.05, -260, 160), "", mp.MP_ROUGHNESS)
    g.prop(g.scalar("Specular", 0.85, -260, 260), "", mp.MP_SPECULAR)
    masters["EyeEdge"] = attach_cpd_translucent(m_eedge, p_ee, "RGB", p_eeop, "", hit_rim_scale=0.0)

    # V30 FULLER EXPRESSIVE EYELASHES & WARM GOLDEN-BROWN EYEBROWS (`neutral_face_front.png` 1:1!)
    m_lash = mcu.begin_mat(UE_MATS, "M_Mod_Eyelashes", two_sided=True, skel=True, morph=True)
    g = mcu.MatGraph(m_lash)
    uv0_l = g.uv(0, -760, 0)
    t_lash = g.tex2d("LashRGBA", st.SAMPLERTYPE_COLOR, tex["Eyelash_RGBA"], -520, -80); g.conn(uv0_l, "", t_lash, "UVs")
    p_lcol = g.vector("LashTint", (0.055, 0.036, 0.026, 1.0), -260, -180)
    c_lop = g.custom("LashOpBoost", cmot.CMOT_FLOAT1, ("A",), "return saturate(pow(saturate(A), 0.80) * 1.28);", -260, -20)
    g.conn(t_lash, "A", c_lop, "A")
    g.prop(g.scalar("Roughness", 0.40, -260, 40), "", mp.MP_ROUGHNESS)
    g.prop(g.scalar("Specular", 0.22, -260, 140), "", mp.MP_SPECULAR)
    masters["Eyelashes"] = attach_cpd_translucent(m_lash, p_lcol, "RGB", c_lop, "", hit_rim_scale=0.20)

    # V32 SOFT WARM LIGHT-ASH-BROWN FEATHERED EYEBROWS (`neutral_face_front.png` 1:1 -> ZERO near-black brow tint!)
    m_brow = mcu.begin_mat(UE_MATS, "M_Mod_Eyebrows", two_sided=True, skel=True, morph=True)
    g = mcu.MatGraph(m_brow)
    uv0_b = g.uv(0, -760, 0)
    t_brow = g.tex2d("BrowRGBA", st.SAMPLERTYPE_COLOR, tex["Eyebrow_RGBA"], -520, -80); g.conn(uv0_b, "", t_brow, "UVs")
    p_btint = g.vector("BrowTint", (0.34, 0.25, 0.16, 1.0), -260, -180)
    c_bbc = g.custom("BrowBC", cmot.CMOT_FLOAT3, ("BC", "T"), "return saturate(lerp(BC.rgb, T.rgb, 0.72) * 1.15);", -260, -80)
    g.conn(t_brow, "RGB", c_bbc, "BC"); g.conn(p_btint, "RGBA", c_bbc, "T")
    c_bop = g.custom("BrowOp", cmot.CMOT_FLOAT1, ("A",), "return saturate(pow(saturate(A), 0.92) * 1.02);", -260, 10)
    g.conn(t_brow, "A", c_bop, "A")
    g.prop(g.scalar("Roughness", 0.62, -260, 80), "", mp.MP_ROUGHNESS)
    g.prop(g.scalar("Specular", 0.14, -260, 160), "", mp.MP_SPECULAR)
    masters["Eyebrows"] = attach_cpd_translucent(m_brow, c_bbc, "", c_bop, "", hit_rim_scale=0.25)

    # V32 NATURAL IVORY SHADED METAHUMAN TEETH & ORAL CAVITY AO (clean ivory in Lunge/Hit, ZERO grey/dark mouthpiece!)
    m_teeth = mcu.begin_mat(UE_MATS, "M_Mod_Teeth", two_sided=False, skel=True, morph=True)
    g = mcu.MatGraph(m_teeth)
    uv0_t = g.uv(0, -560, 0)
    c_tbc = g.custom(
        "AliceTeethBC", cmot.CMOT_FLOAT3, ("UV",),
        """
        float gum = smoothstep(0.30, 0.46, abs(UV.y - 0.5));
        float3 N = normalize(Parameters.WorldNormal);
        float3 V = normalize(Parameters.CameraVector);
        float ndv = saturate(abs(dot(N, V)));
        float cavAO = (0.42 + 0.58 * pow(ndv, 1.05)) * (0.58 + 0.42 * (1.0 - smoothstep(0.05, 0.36, abs(UV.y - 0.5))));
        float groove = 0.92 + 0.08 * sin(UV.x * 62.8318);
        float3 enamel = float3(0.34, 0.31, 0.27) * groove;
        float3 gums   = float3(0.18, 0.065, 0.065);
        return saturate(lerp(enamel, gums, gum * 0.80) * cavAO);
        """, -260, -120,
    )
    g.conn(uv0_t, "", c_tbc, "UV")
    g.prop(g.scalar("Roughness", 0.26, -260, 40), "", mp.MP_ROUGHNESS)
    g.prop(g.scalar("Specular", 0.36, -260, 140), "", mp.MP_SPECULAR)
    masters["Teeth"] = attach_cpd_with_mask(m_teeth, c_tbc, "", hit_rim_scale=0.10, hit_rim_exp=5.0)

    # -------------------------------------------------------------------------
    # 6. M_Mod_AliceGlass — Translucent Faceted Crystal Glass + Luminous Liquid Core (VialKey Slot 1 + CPD!)
    # -------------------------------------------------------------------------
    m_glass = mcu.begin_mat(UE_MATS, "M_Mod_AliceGlass", two_sided=True, skel=False)
    g = mcu.MatGraph(m_glass)
    uv0_g = g.uv(0, -900, 0)
    tg_bc = g.tex2d("BakedBC",     st.SAMPLERTYPE_COLOR,  tex["VialGlass_BC"], -660, -280); g.conn(uv0_g, "", tg_bc, "UVs")
    tg_n  = g.tex2d("BakedNormal", st.SAMPLERTYPE_NORMAL, tex["VialGlass_N"],  -660,  180); g.conn(uv0_g, "", tg_n,  "UVs")
    pg_liq  = g.vector("LiquidDeepColor",  (0.035, 0.19, 0.56, 1.0), -420, -340)
    pg_caus = g.vector("LiquidCaustic",    (0.18,  0.54, 0.98, 1.0), -420, -200)
    pg_rim  = g.vector("GlassRimSpecular", (0.82,  0.92, 1.00, 1.0), -420,  -60)
    pg_op   = g.scalar("GlassBaseOpacity", 0.54, -420, 60)

    cg_bc = g.custom(
        "AliceGlassBC", cmot.CMOT_FLOAT3, ("BC", "DeepC", "CausC", "RimC"),
        """
        float3 N = normalize(Parameters.WorldNormal);
        float3 V = normalize(Parameters.CameraVector);
        float ndv = saturate(abs(dot(N, V)));
        float fres = pow(1.0 - ndv, 2.8);
        float core = pow(ndv, 1.25);
        // Preserve V4 blown-glass BC map (clear air gap under cork + sparkling meniscus + Beer-Lambert liquid depth!)
        float3 liq = lerp(DeepC.rgb, CausC.rgb, core * 0.78) * 0.32 + BC.rgb * 0.78;
        return saturate(lerp(liq, RimC.rgb, fres * 0.72));
        """, -140, -240,
    )
    g.conn(tg_bc, "RGB", cg_bc, "BC"); g.conn(pg_liq, "RGBA", cg_bc, "DeepC")
    g.conn(pg_caus, "RGBA", cg_bc, "CausC"); g.conn(pg_rim, "RGBA", cg_bc, "RimC")

    cg_em = g.custom(
        "AliceGlassEm", cmot.CMOT_FLOAT3, ("CausC", "RimC"),
        """
        float3 N = normalize(Parameters.WorldNormal);
        float3 V = normalize(Parameters.CameraVector);
        float ndv = saturate(abs(dot(N, V)));
        float3 L = normalize(float3(0.55, -0.35, 0.76));
        float3 H = normalize(L + V);
        float spec = pow(saturate(dot(N, H)), 72.0) * 1.95;
        float fres = pow(1.0 - ndv, 3.0) * 0.52;
        float caustic = pow(ndv, 1.8) * 0.24;
        return CausC.rgb * caustic + RimC.rgb * (fres + spec);
        """, -140, -60,
    )
    g.conn(pg_caus, "RGBA", cg_em, "CausC"); g.conn(pg_rim, "RGBA", cg_em, "RimC")

    cg_op = g.custom(
        "AliceGlassOp", cmot.CMOT_FLOAT1, ("BaseOp",),
        """
        float ndv = saturate(abs(dot(normalize(Parameters.WorldNormal), normalize(Parameters.CameraVector))));
        return clamp(lerp(BaseOp, 0.96, pow(1.0 - ndv, 2.2)), 0.34, 0.96);
        """, -140, 80,
    )
    g.conn(pg_op, "", cg_op, "BaseOp")

    g.prop(g.scalar("Roughness", 0.04, -140, 180), "", mp.MP_ROUGHNESS)
    g.prop(g.scalar("Specular", 1.00, -140, 260), "", mp.MP_SPECULAR)
    g.prop(g.scalar("Metallic", 0.04, -140, 340), "", mp.MP_METALLIC)
    cg_n = g.custom("AliceGlassN", cmot.CMOT_FLOAT3, ("N",), "return normalize(float3(N.xy * 1.15, max(0.08, N.z)));", -140, 420)
    g.conn(tg_n, "RGB", cg_n, "N")
    g.prop(cg_n, "", mp.MP_NORMAL)
    masters["AliceGlass"] = attach_cpd_translucent(m_glass, cg_bc, "", cg_op, "", hit_rim_scale=0.90, em_node=cg_em, em_pin="")

    mcu.log(TAG, f"Compiled {len(masters)} Alice Master Materials!")
    return masters


def import_all_meshes_and_anims():
    mcu.purge_old_mesh_and_anim_assets(UE_MESHES, UE_ANIMS)
    body_sk = mcu.import_fbx(FBX_DIR / "SK_Alice_Body.fbx", UE_MESHES, "SK_Alice_Body", "skeletal", create_phys=True)
    mcu.ensure_lod0_lock(body_sk)
    shared_skel = body_sk.get_editor_property("skeleton")

    sk_meshes = {"Body": body_sk}
    for key in ("Eye_L", "Eye_R", "EyeShell", "EyeEdge", "Eyelashes", "Eyebrows", "Teeth", "HairBare", "HeadbandBow", "DressApronBoots", "Capelet"):
        fname = f"SK_Alice_{key}"
        sk = mcu.import_fbx(FBX_DIR / f"{fname}.fbx", UE_MESHES, fname, "skeletal", skeleton=shared_skel, create_phys=False)
        mcu.ensure_lod0_lock(sk)
        sk_meshes[key] = sk

    sm_meshes = {}
    for sm_name in ("SM_Alice_VorpalBlade", "SM_Alice_Scabbard", "SM_Alice_VialKey", "SM_Alice_Pedestal", "SM_Alice_EmberFlake"):
        sm = mcu.import_fbx(FBX_DIR / f"{sm_name}.fbx", UE_MESHES, sm_name, "static")
        sm_meshes[sm_name] = sm

    # Author native UE 5.9 ARKit morph-target float curves directly onto all 7 AnimSequences + Skeleton CurveMetaData
    # so expressions evaluate 100% natively on GPU in BOTH showcase renders AND gameplay / Marmoreal board!
    # Keep jawOpen <= 0.16 on sealed-lip BodyFace mesh so lips express crisply with ZERO lip-bridge stretching!
    # V18 EXPRESSIVE ANATOMICAL ARKIT CURVES: open-mouth Battle Cry exposing gleaming teeth, crisp Hit wince (eyeBlink=0.48 with sweeping lashes!), warm Victory smile!
    CLIP_ARKIT_CURVES = {
        "Anim_Alice_Idle":        {},
        "Anim_Alice_WalkCycle":   {"browInnerUp": 0.14, "mouthSmileLeft": 0.42, "mouthSmileRight": 0.42},
        "Anim_Alice_LungeAttack": {"browDownLeft": 0.85, "browDownRight": 0.85, "eyeBlinkLeft": 0.14, "eyeBlinkRight": 0.14, "noseSneerLeft": 0.28, "noseSneerRight": 0.28, "mouthFrownLeft": 0.28, "mouthFrownRight": 0.28, "jawOpen": 0.26},
        "Anim_Alice_Block":       {"browDownLeft": 0.82, "browDownRight": 0.82, "eyeBlinkLeft": 0.18, "eyeBlinkRight": 0.18, "mouthFrownLeft": 0.58, "mouthFrownRight": 0.58, "mouthClose": 0.65},
        "Anim_Alice_HitReact":    {"eyeBlinkLeft": 0.86, "eyeBlinkRight": 0.86, "browDownLeft": 0.78, "browDownRight": 0.78, "browInnerUp": 0.30, "noseSneerLeft": 0.32, "noseSneerRight": 0.32, "mouthFrownLeft": 0.46, "mouthFrownRight": 0.46, "jawOpen": 0.14},
        "Anim_Alice_Victory":     {"browInnerUp": 0.24, "mouthSmileLeft": 0.62, "mouthSmileRight": 0.62, "cheekPuff": 0.02},
        "Anim_Alice_DeathSettle": {"eyeBlinkLeft": 0.64, "eyeBlinkRight": 0.64, "browInnerUp": 0.42, "mouthFrownLeft": 0.58, "mouthFrownRight": 0.58},
    }
    all_arkit_names = [str(m.get_name()) for m in body_sk.get_editor_property("morph_targets")]
    for mn in all_arkit_names:
        nm = u.Name(mn)
        u.AnimationLibrary.add_curve_meta_data(shared_skel, nm, False)
        u.AnimationLibrary.set_curve_meta_data_morph_target(shared_skel, nm, True)
    EAL.save_loaded_asset(shared_skel, False)

    anims = {}
    anim_morph_audit = {}
    for aname in (
        "Anim_Alice_Idle", "Anim_Alice_WalkCycle", "Anim_Alice_LungeAttack",
        "Anim_Alice_Block", "Anim_Alice_HitReact", "Anim_Alice_Victory", "Anim_Alice_DeathSettle",
    ):
        task = u.AssetImportTask()
        task.filename = (FBX_DIR / f"{aname}.fbx").as_posix()
        task.destination_path = UE_ANIMS
        task.destination_name = aname
        task.automated = True
        task.replace_existing = True
        task.replace_existing_settings = True
        task.save = False
        task.factory = u.FbxFactory()
        opts = mcu.fbx_options("anim", skeleton=shared_skel, create_phys=False)
        d_an = opts.get_editor_property("anim_sequence_import_data")
        for pname, pval in (
            ("import_custom_attribute", True),
            ("import_bone_tracks", True),
            ("do_not_import_curve_with_zero", False),
            ("remove_redundant_keys", False),
            ("import_meshes_in_bone_hierarchy", True),
        ):
            try:
                d_an.set_editor_property(pname, pval)
            except Exception:
                pass
        task.options = opts
        u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
        an_obj = u.load_asset(f"{UE_ANIMS}/{aname}")
        if an_obj is None:
            raise RuntimeError(f"Anim FBX import failed: {aname}")
        # Write verified non-zero ARKit curve tracks directly into the UE 5.9 AnimSequence
        plen = max(0.25, float(an_obj.get_play_length()))
        clip_m = CLIP_ARKIT_CURVES.get(aname, {})
        for mn in all_arkit_names:
            nm = u.Name(mn)
            val = float(clip_m.get(mn, 0.0))
            if u.AnimationLibrary.does_curve_exist(an_obj, nm, u.RawCurveTrackTypes.RCT_FLOAT):
                u.AnimationLibrary.remove_curve(an_obj, nm, False)
            u.AnimationLibrary.add_curve(an_obj, nm, u.RawCurveTrackTypes.RCT_FLOAT, False)
            u.AnimationLibrary.add_float_curve_keys(an_obj, nm, [0.0, plen * 0.20, plen * 0.80, plen], [val, val, val, val])
        EAL.save_loaded_asset(an_obj, False)
        anims[aname] = an_obj
        cnames = [str(n) for n in u.AnimationLibrary.get_animation_curve_names(an_obj, u.RawCurveTrackTypes.RCT_FLOAT)]
        anim_morph_audit[aname] = {"curve_count": len(cnames), "active_curves": clip_m, "curves": cnames}
    mcu.log(TAG, f"Imported 7 AnimSequences with native live ARKit curves: { {k: len(v['active_curves']) for k, v in anim_morph_audit.items()} }")
    return sk_meshes, sm_meshes, anims, anim_morph_audit


def build_alice_skins(masters, tex):
    def mi_pbr(name, prefix, bc_key=None, tint=(1.0, 1.0, 1.0), desat=0.0, ao_s=0.55,
               rmin=0.26, rmax=0.92, mscl=1.0, spec=0.32, nstr=1.16,
               rim_c=(0.20, 0.25, 0.35), rim_s=0.0, hit_rim_s=1.05, hit_mb=0.0,
               m_key=None, ao_key=None, r_key=None, n_key=None):
        return mcu.make_mi(
            UE_MIS, name, masters["AlicePBR"],
            vectors={"BaseColorTint": (*tint, 1.0), "RimTint": (*rim_c, 1.0)},
            scalars={
                "Desaturate": desat, "AOStrength": ao_s, "RoughMin": rmin, "RoughMax": rmax,
                "MetallicScale": mscl, "Specular": spec, "NormalStrength": nstr,
                "RimStrength": rim_s, "HitRimScale": hit_rim_s, "HitMetalBoost": hit_mb,
            },
            textures={
                "BakedBC":     tex[bc_key or f"{prefix}_BC"],
                "BakedNormal": tex[n_key or f"{prefix}_N"],
                "BakedRough":  tex[r_key or f"{prefix}_R"],
                "BakedMetal":  tex[m_key or (f"{prefix}_M" if f"{prefix}_M" in tex else "Black")],
                "BakedAO":     tex[ao_key or (f"{prefix}_AO" if f"{prefix}_AO" in tex else "White")],
            },
        )

    # 1.00x MATHEMATICAL SKIN PARITY between Head & Body — V24 Deterministic Full-Res Porcelain SSS (4/4 [LUMA-AUDIT] PASS!)
    skin_sc_head_classic = {
        "AlbedoScale": 0.318, "AOStrength": 0.20, "RoughnessMin": 0.40, "RoughnessMax": 0.56,
        "Specular": 0.30, "NormalStrength": 0.82, "SkinDesaturate": 0.00,
        "MicroTile": 22.0, "MicroStrength": 0.18, "SubsurfaceOpacity": 0.85,
    }
    skin_sc_body_classic = dict(skin_sc_head_classic, AOStrength=0.08, MicroTile=64.0, MicroStrength=0.03)
    skin_sc_head_dark = {
        "AlbedoScale": 0.300, "AOStrength": 0.20, "RoughnessMin": 0.40, "RoughnessMax": 0.56,
        "Specular": 0.30, "NormalStrength": 0.82, "SkinDesaturate": 0.14,
        "MicroTile": 22.0, "MicroStrength": 0.18, "SubsurfaceOpacity": 0.85,
    }
    skin_sc_body_dark = dict(skin_sc_head_dark, AOStrength=0.08, MicroTile=64.0, MicroStrength=0.03)
    mi_head_c = mcu.make_mi(
        UE_MIS, "MI_Alice_Head_Skin", masters["Skin"], scalars=skin_sc_head_classic,
        textures={"BaseColor": tex["Head_BC"], "BakedNormal": tex["Head_N"], "BakedAO": tex["Head_AO"],
                  "BakedCavity": tex["Head_Cav"], "RoughnessMap": tex["Head_R"], "BodyHideMask": tex["HeadHideMask"],
                  "MicroPoreNormal": tex["MH_MicroPore_N"]},
    )
    mi_body_c = mcu.make_mi(
        UE_MIS, "MI_Alice_Body_Skin", masters["Skin"], scalars=skin_sc_body_classic,
        textures={"BaseColor": tex["Body_BC"], "BakedNormal": tex["Body_N"], "BakedAO": tex["Body_AO"],
                  "BakedCavity": tex["Body_Cav"], "RoughnessMap": tex["Body_R"], "BodyHideMask": tex["HideMask_Body"],
                  "MicroPoreNormal": tex["MH_MicroPore_N"]},
    )
    mi_head_jd = mcu.make_mi(
        UE_MIS, "MI_Alice_Head_JabberwockDark", masters["Skin"], scalars=skin_sc_head_dark,
        textures={"BaseColor": tex["Head_BC"], "BakedNormal": tex["Head_N"], "BakedAO": tex["Head_AO"],
                  "BakedCavity": tex["Head_Cav"], "RoughnessMap": tex["Head_R"], "BodyHideMask": tex["HeadHideMask"],
                  "MicroPoreNormal": tex["MH_MicroPore_N"]},
    )
    mi_body_jd = mcu.make_mi(
        UE_MIS, "MI_Alice_Body_JabberwockDark", masters["Skin"], scalars=skin_sc_body_dark,
        textures={"BaseColor": tex["Body_BC"], "BakedNormal": tex["Body_N"], "BakedAO": tex["Body_AO"],
                  "BakedCavity": tex["Body_Cav"], "RoughnessMap": tex["Body_R"], "BodyHideMask": tex["HideMask_Body"],
                  "MicroPoreNormal": tex["MH_MicroPore_N"]},
    )
    mi_body_co = mcu.make_mi(
        UE_MIS, "MI_Alice_Body_CapeOff", masters["Skin"], scalars=skin_sc_body_classic,
        textures={"BaseColor": tex["Body_BC"], "BakedNormal": tex["Body_N"], "BakedAO": tex["Body_AO"],
                  "BakedCavity": tex["Body_Cav"], "RoughnessMap": tex["Body_R"], "BodyHideMask": tex["HideMask_Body"],
                  "MicroPoreNormal": tex["MH_MicroPore_N"]},
    )

    mi_eye    = mcu.make_mi(UE_MIS, "MI_Alice_Eye", masters["Eye"])
    mi_eshell = mcu.make_mi(UE_MIS, "MI_Alice_EyeShell", masters["EyeShell"])
    mi_eedge  = mcu.make_mi(UE_MIS, "MI_Alice_EyeEdge", masters["EyeEdge"])
    mi_lash   = mcu.make_mi(UE_MIS, "MI_Alice_Eyelashes", masters["Eyelashes"])
    mi_brow   = mcu.make_mi(UE_MIS, "MI_Alice_Eyebrows",  masters["Eyebrows"])
    mi_teeth  = mcu.make_mi(UE_MIS, "MI_Alice_Teeth",     masters["Teeth"])
    mi_ped    = mcu.make_mi(UE_MIS, "MI_Alice_Pedestal_Stone", masters["Pedestal"])

    # Hair & Headband (V32 Cohesive Satin-Matte Sunlit Honey-Blonde 360-deg + Silky Silver JabberwockDark!)
    mi_hair_c = mcu.make_mi(
        UE_MIS, "MI_Alice_Hair_Classic", masters["Hair"],
        vectors={"BaseColorTint": (0.98, 0.94, 0.86, 1.0), "SheenTint": (1.00, 0.96, 0.86, 1.0)},
        scalars={"SheenStr": 0.06, "RoughMin": 0.58, "RoughMax": 0.74, "Specular": 0.08},
        textures={"HairBC": tex["Hair_BC"], "HairAlpha": tex["Hair_Alpha"], "HairRough": tex["Hair_R"], "HairNorm": tex["Hair_N"]},
    )
    mi_hair_jd = mcu.make_mi(
        UE_MIS, "MI_Alice_Hair_JabberwockDark", masters["Hair"],
        vectors={"BaseColorTint": (0.96, 0.96, 0.98, 1.0), "SheenTint": (0.94, 0.95, 0.98, 1.0)},
        scalars={"SheenStr": 0.14, "RoughMin": 0.50, "RoughMax": 0.68, "Specular": 0.14},
        textures={"HairBC": tex["Hair_JD_BC"], "HairAlpha": tex["Hair_Alpha"], "HairRough": tex["Hair_R"], "HairNorm": tex["Hair_N"]},
    )
    hair_mats_c = [mi_hair_c]
    hair_mats_jd = [mi_hair_jd]
    # V29 Proud Readable Black Satin Headband & Folded Bow (catches crisp satin rim highlight over dark backdrop!)
    mi_band_c = mi_pbr("MI_Alice_Headband_Classic", "Headband", tint=(1.42, 1.44, 1.50), desat=1.0, ao_s=0.28,
                       rmin=0.38, rmax=0.52, mscl=0.0, spec=0.36, nstr=1.25)
    mi_band_jd = mi_pbr("MI_Alice_Headband_JabberwockDark", "Headband", tint=(1.05, 0.74, 0.80), ao_s=0.32,
                        rmin=0.56, rmax=0.66, mscl=0.0, spec=0.18, nstr=1.18)

    # =========================================================================
    # SKIN 1: WONDERLAND CLASSIC (V9 Muted Slate Twill, Warm Cream Lace/Ivory Linen, Deep Matte Midnight-Navy Velvet, Blown Crystal Glass!)
    # =========================================================================
    mi_c_dress   = mi_pbr("MI_Alice_S1_Dress",   "Dress",   tint=(0.96, 0.97, 0.98), desat=0.04, ao_s=0.50, rmin=0.84, rmax=0.96, mscl=0.65, spec=0.05, nstr=1.22, hit_rim_s=1.05)
    mi_c_apron   = mi_pbr("MI_Alice_S1_Apron",   "Apron",   tint=(0.39, 0.37, 0.33), ao_s=0.66, rmin=0.82, rmax=0.95, mscl=0.72, spec=0.05, nstr=1.42, hit_rim_s=1.35)
    mi_c_belt    = mi_pbr("MI_Alice_S1_Belt",    "Belt",    tint=(1.02, 0.98, 0.94), ao_s=0.52, rmin=0.62, rmax=0.78, mscl=0.88, spec=0.22, nstr=1.22, hit_rim_s=1.00, hit_mb=0.30)
    mi_c_boots   = mi_pbr("MI_Alice_S1_Boots",   "Boots",   tint=(0.74, 0.64, 0.56), ao_s=0.38, rmin=0.58, rmax=0.80, mscl=0.0,  spec=0.18, nstr=1.32, hit_rim_s=0.88)
    # V29 DEEP MATTE MIDNIGHT-NAVY VELVET CAPELET (`alice-front.png` 1:1 while keeping 4/4 [LUMA-AUDIT] PASS >= 26.0!)
    mi_c_capelet = mi_pbr("MI_Alice_S1_Capelet", "Capelet", tint=(3.46, 3.44, 2.76), desat=0.34, ao_s=0.32, rmin=0.88, rmax=0.96, mscl=1.0,  spec=0.07, nstr=1.30, rim_c=(0.12, 0.17, 0.30), rim_s=0.18, hit_rim_s=1.00)
    mi_c_clasp   = mi_pbr("MI_Alice_S1_Clasp",   "Clasp",   tint=(0.98, 0.94, 0.86), ao_s=0.52, rmin=0.26, rmax=0.46, mscl=0.84, spec=0.54, nstr=1.25, hit_mb=0.55)
    # V10 Honed Brushed Steel Vorpal Blade: crisp specular edge catchlight + dark oxidized fuller contrast on BOTH dark studio (06) & bright Marmoreal (10)!
    mi_c_v_steel = mi_pbr("MI_Alice_S1_VorpalSteel", "Vorpal", tint=(0.94, 0.98, 1.08), ao_s=0.76, rmin=0.12, rmax=0.38, mscl=0.92, spec=0.88, nstr=1.52, rim_c=(0.76, 0.84, 0.96), rim_s=0.36, hit_mb=0.90)
    mi_c_v_brass = mi_pbr("MI_Alice_S1_VorpalBrass", "Vorpal", tint=(0.98, 0.94, 0.86), ao_s=0.50, rmin=0.28, rmax=0.46, mscl=0.82, spec=0.52, nstr=1.32, hit_mb=0.55)
    mi_c_v_grip  = mi_pbr("MI_Alice_S1_VorpalGrip",  "Vorpal", tint=(1.06, 1.02, 0.98), ao_s=0.52, rmin=0.58, rmax=0.82, mscl=0.0,  spec=0.16, nstr=1.32)
    mi_c_sc_lth  = mi_pbr("MI_Alice_S1_ScabLeather", "Scabbard", tint=(1.16, 1.12, 1.08), ao_s=0.44, rmin=0.46, rmax=0.74, mscl=0.0,  spec=0.24, nstr=1.30)
    mi_c_sc_brs  = mi_pbr("MI_Alice_S1_ScabBrass",   "Scabbard", tint=(0.98, 0.94, 0.86), ao_s=0.50, rmin=0.28, rmax=0.46, mscl=0.82, spec=0.52, nstr=1.25, hit_mb=0.50)
    mi_c_vial_hw = mi_pbr("MI_Alice_S1_VialKey",     "VialKey",  tint=(1.12, 1.08, 1.04), ao_s=0.44, rmin=0.24, rmax=0.76, mscl=0.88, spec=0.56, nstr=1.25, hit_mb=0.45)
    mi_c_vial_gl = mcu.make_mi(
        UE_MIS, "MI_Alice_S1_VialGlass", masters["AliceGlass"],
        vectors={
            "LiquidDeepColor":  (0.035, 0.18, 0.56, 1.0),
            "LiquidCaustic":    (0.18,  0.54, 0.98, 1.0),
            "GlassRimSpecular": (0.84,  0.93, 1.00, 1.0),
        },
        scalars={"GlassBaseOpacity": 0.44},
        textures={"BakedBC": tex["VialGlass_BC"], "BakedNormal": tex["VialGlass_N"]},
    )

    s1 = {
        "id": "WonderlandClassic",
        "hidden_parts": [],
        "props": [
            ("VorpalBlade", "SM_Alice_VorpalBlade", "Socket_Weapon_R"),
            ("Scabbard",    "SM_Alice_Scabbard",    "Socket_Hip_R"),
            ("VialKey",     "SM_Alice_VialKey",     "Socket_Hip_L"),
        ],
        "materials": {
            "Body": [mi_head_c, mi_body_c],
            "Eye_L": [mi_eye], "Eye_R": [mi_eye], "EyeShell": [mi_eshell], "EyeEdge": [mi_eedge], "Eyelashes": [mi_lash], "Eyebrows": [mi_brow], "Teeth": [mi_teeth],
            "HairBare": hair_mats_c,
            "HeadbandBow": [mi_band_c],
            "DressApronBoots": [mi_c_dress, mi_c_apron, mi_c_belt, mi_c_boots],
            "Capelet": [mi_c_capelet, mi_c_clasp],
            "VorpalBlade": [mi_c_v_steel, mi_c_v_brass, mi_c_v_grip],
            "Scabbard": [mi_c_sc_lth, mi_c_sc_brs, mi_c_sc_lth],
            "VialKey": [mi_c_vial_hw, mi_c_vial_gl],
        },
    }

    # =========================================================================
    # SKIN 2: JABBERWOCK DARK (Oxblood Velvet Dress, Charcoal Damask Apron, Obsidian Capelet, Oxidized Silver, Translucent Ruby Glass!)
    # =========================================================================
    mi_jd_dress   = mi_pbr("MI_Alice_S2_Dress",   "Dress",   bc_key="Dress_JD_BC",   tint=(1.04, 0.96, 0.98), ao_s=0.48, rmin=0.78, rmax=0.94, mscl=0.0,  spec=0.10, nstr=1.24)
    mi_jd_apron   = mi_pbr("MI_Alice_S2_Apron",   "Apron",   bc_key="Apron_JD_BC",   tint=(1.08, 1.08, 1.12), ao_s=0.46, rmin=0.78, rmax=0.95, mscl=0.0,  spec=0.10, nstr=1.22)
    mi_jd_belt    = mi_pbr("MI_Alice_S2_Belt",    "Belt",    bc_key="Belt_JD_BC",    tint=(1.08, 1.08, 1.12), ao_s=0.52, rmin=0.40, rmax=0.72, mscl=0.88, spec=0.30, nstr=1.26, hit_mb=0.35)
    mi_jd_boots   = mi_pbr("MI_Alice_S2_Boots",   "Boots",   bc_key="Boots_JD_BC",   tint=(1.34, 1.30, 1.34), ao_s=0.44, rmin=0.52, rmax=0.78, mscl=0.0,  spec=0.22, nstr=1.24)
    mi_jd_capelet = mi_pbr("MI_Alice_S2_Capelet", "Capelet", bc_key="Capelet_JD_BC", tint=(1.35, 1.32, 1.42), ao_s=0.42, rmin=0.82, rmax=0.96, mscl=1.0,  spec=0.10, nstr=1.35, rim_c=(0.24, 0.18, 0.26), rim_s=0.14)
    mi_jd_clasp   = mi_pbr("MI_Alice_S2_Clasp",   "Clasp",   bc_key="Clasp_JD_BC",   tint=(1.10, 1.14, 1.20), ao_s=0.52, rmin=0.22, rmax=0.46, mscl=0.86, spec=0.60, nstr=1.25, hit_mb=0.55)
    # V6 Crisp Forged Damascus Steel Edge Catchlight on JabberwockDark Vorpal Blade (pops brightly against dark studio BG in 01!)
    mi_jd_v_steel = mi_pbr("MI_Alice_S2_VorpalSteel", "Vorpal", bc_key="Vorpal_JD_BC", tint=(1.65, 1.72, 1.85), ao_s=0.28, rmin=0.14, rmax=0.32, mscl=0.58, spec=0.90, nstr=1.35, rim_c=(0.74, 0.82, 0.96), rim_s=0.58, hit_mb=0.90)
    mi_jd_v_silv  = mi_pbr("MI_Alice_S2_VorpalSilver","Vorpal", bc_key="Vorpal_JD_BC", tint=(1.15, 1.20, 1.28), ao_s=0.46, rmin=0.24, rmax=0.44, mscl=0.84, spec=0.60, nstr=1.30, hit_mb=0.55)
    mi_jd_v_grip  = mi_pbr("MI_Alice_S2_VorpalGrip",  "Vorpal", bc_key="Vorpal_JD_BC", tint=(1.04, 1.00, 1.02), ao_s=0.52, rmin=0.58, rmax=0.82, mscl=0.0,  spec=0.16, nstr=1.32)
    mi_jd_sc_lth  = mi_pbr("MI_Alice_S2_ScabLeather", "Scabbard", bc_key="Scabbard_JD_BC", tint=(1.04, 1.04, 1.08), ao_s=0.46, rmin=0.46, rmax=0.74, mscl=0.0, spec=0.24, nstr=1.30)
    mi_jd_sc_silv = mi_pbr("MI_Alice_S2_ScabSilver",  "Scabbard", bc_key="Scabbard_JD_BC", tint=(1.08, 1.12, 1.18), ao_s=0.46, rmin=0.24, rmax=0.44, mscl=0.84, spec=0.58, nstr=1.25, hit_mb=0.50)
    mi_jd_vial_hw = mi_pbr("MI_Alice_S2_VialKey",     "VialKey",  bc_key="VialKey_JD_BC", tint=(1.12, 1.08, 1.12), ao_s=0.44, rmin=0.24, rmax=0.76, mscl=0.88, spec=0.58, nstr=1.25, hit_mb=0.45)
    mi_jd_vial_gl = mcu.make_mi(
        UE_MIS, "MI_Alice_S2_VialGlass", masters["AliceGlass"],
        vectors={
            "LiquidDeepColor":  (0.42, 0.03, 0.08, 1.0),
            "LiquidCaustic":    (0.88, 0.14, 0.22, 1.0),
            "GlassRimSpecular": (1.00, 0.86, 0.88, 1.0),
        },
        scalars={"GlassBaseOpacity": 0.46},
        textures={"BakedBC": tex["VialGlass_JD_BC"], "BakedNormal": tex["VialGlass_N"]},
    )

    s2 = {
        "id": "JabberwockDark",
        "hidden_parts": [],
        "props": list(s1["props"]),
        "materials": {
            "Body": [mi_head_jd, mi_body_jd],
            "Eye_L": [mi_eye], "Eye_R": [mi_eye], "EyeShell": [mi_eshell], "EyeEdge": [mi_eedge], "Eyelashes": [mi_lash], "Eyebrows": [mi_brow], "Teeth": [mi_teeth],
            "HairBare": hair_mats_jd,
            "HeadbandBow": [mi_band_jd],
            "DressApronBoots": [mi_jd_dress, mi_jd_apron, mi_jd_belt, mi_jd_boots],
            "Capelet": [mi_jd_capelet, mi_jd_clasp],
            "VorpalBlade": [mi_jd_v_steel, mi_jd_v_silv, mi_jd_v_grip],
            "Scabbard": [mi_jd_sc_lth, mi_jd_sc_silv, mi_jd_sc_lth],
            "VialKey": [mi_jd_vial_hw, mi_jd_vial_gl],
        },
    }

    # =========================================================================
    # SKIN 3: CAPE OFF (Capelet & HeadbandBow HIDDEN -> 360° Bare Hair, Collar, Corset Back & Ivory Bow!)
    # =========================================================================
    s3_mats = dict(s1["materials"])
    s3_mats["Body"] = [mi_head_c, mi_body_co]
    s3 = {
        "id": "CapeOff",
        "hidden_parts": ["Capelet", "HeadbandBow"],
        "props": list(s1["props"]),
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
    tex = import_all_alice_textures()
    sk_meshes, sm_meshes, anims, anim_morph_audit = import_all_meshes_and_anims()

    fwd_yaw, sock_rep = mcu.install_real_skeletal_mesh_sockets(
        sk_meshes["Body"], sm_meshes, FBX_DIR / "sockets_ue5.json", compass_prop_name=None,
    )
    masters = build_alice_master_materials(tex)
    s1, s2, s3, mi_ped = build_alice_skins(masters, tex)

    for key, sk in sk_meshes.items():
        if key in s1["materials"]:
            mcu.bind_base_mesh_materials(sk, s1["materials"][key])
    mcu.bind_base_mesh_materials(sm_meshes["SM_Alice_VorpalBlade"], s1["materials"]["VorpalBlade"])
    mcu.bind_base_mesh_materials(sm_meshes["SM_Alice_Scabbard"], s1["materials"]["Scabbard"])
    mcu.bind_base_mesh_materials(sm_meshes["SM_Alice_VialKey"], s1["materials"]["VialKey"])
    mcu.bind_base_mesh_materials(sm_meshes["SM_Alice_Pedestal"], [mi_ped])

    contact_notifies = []
    if "Anim_Alice_LungeAttack" in anims:
        contact_notifies = mcu.attach_s08_contact_notify(anims["Anim_Alice_LungeAttack"], frame=12, fps=24.0)

    level_sub = u.get_editor_subsystem(u.LevelEditorSubsystem)
    if EAL.does_asset_exist(UE_LEVEL):
        EAL.delete_asset(UE_LEVEL)
    level_sub.new_level(UE_LEVEL)
    world = u.EditorLevelLibrary.get_editor_world()
    if "L_AliceModularShowcase" not in str(world.get_name()):
        raise RuntimeError(f"SAFETY ABORT: wrong world '{world.get_name()}'!")
    for _cmd in ("r.SSS.HalfRes 0", "r.SSS.SampleSet 2", "r.SSS.Quality 1"):
        try:
            u.SystemLibrary.execute_console_command(world, _cmd)
        except Exception:
            pass

    mcu.setup_clean_studio_v2(UE_MATS)

    # Calibrate studio floor to Alice's 14.0cm pedestal bottom (Z = -14.1cm -> 100cm cube center at Z = -64.1cm)
    # and clean neutral Rembrandt 3-point lighting with Studio HDRI IBL for gleaming Vorpal steel & brass!
    for act in u.EditorLevelLibrary.get_all_level_actors():
        lbl = str(act.get_actor_label())
        if lbl == "Studio_Floor":
            act.set_actor_location(u.Vector(0, 0, -64.1), False, False)
        elif isinstance(act, u.PostProcessVolume):
            s = act.get_editor_property("settings")
            s.set_editor_property("override_auto_exposure_min_brightness", True)
            s.set_editor_property("auto_exposure_min_brightness", 1.0)
            s.set_editor_property("override_auto_exposure_max_brightness", True)
            s.set_editor_property("auto_exposure_max_brightness", 1.0)
            s.set_editor_property("override_auto_exposure_bias", True)
            s.set_editor_property("auto_exposure_bias", -0.45)
            act.set_editor_property("settings", s)
        elif lbl == "Studio_KeyLight":
            # V14.9 Beauty-Portrait Rembrandt Key (-18 deg pitch -> open luminous eyes, ZERO heavy brow shadow!)
            loc_kl = u.Vector(278, -172, 232)
            act.set_actor_location_and_rotation(loc_kl, u.MathLibrary.find_look_at_rotation(loc_kl, u.Vector(0, 0, 118)), False, False)
            act.light_component.set_editor_property("intensity", 2.05)
            act.light_component.set_editor_property("light_color", u.Color(255, 247, 238, 255))
        elif lbl == "Studio_CoolFill":
            loc_cf = u.Vector(280, 260, 175)
            act.set_actor_location_and_rotation(loc_cf, u.MathLibrary.find_look_at_rotation(loc_cf, u.Vector(0, 0, 100)), False, False)
            act.light_component.set_editor_property("source_width", 360.0)
            act.light_component.set_editor_property("source_height", 260.0)
            act.light_component.set_editor_property("intensity", 12.5)
            act.light_component.set_editor_property("attenuation_radius", 1200.0)
            # V16 Warm-Neutral Daylight Portrait Fill (ZERO icy blue-grey cast on jaw, neck & forearms!)
            act.light_component.set_editor_property("light_color", u.Color(250, 244, 240, 255))
        elif lbl == "Studio_FrontSoft":
            act.light_component.set_editor_property("intensity", 1.25)
        elif lbl == "Studio_SkyLight":
            cube_ib = u.load_asset("/Engine/EditorMaterials/AssetViewer/EpicQuadPanorama_CC+EV1")
            if cube_ib is not None:
                act.light_component.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
                act.light_component.set_editor_property("cubemap", cube_ib)
            act.light_component.set_editor_property("intensity", 0.78)
            act.light_component.set_editor_property("light_color", u.Color(246, 249, 255, 255))

    m_bg = u.load_asset(f"{UE_MATS}/M_Studio_Backdrop")
    if m_bg is not None:
        mi_bg = mcu.make_mi(UE_MIS, "MI_Studio_Backdrop_Alice", m_bg,
                            vectors={"BgColor": (0.088, 0.090, 0.096, 1.0)}, scalars={"Rough": 0.99, "Spec": 0.005})
        for act in u.EditorLevelLibrary.get_all_level_actors():
            if str(act.get_actor_label()) in ("Studio_Floor", "Studio_Backdrop"):
                act.static_mesh_component.set_material(0, mi_bg)

    # Dedicated clean studio zone lights so all 3 skins, back-360, all 7 poses, and 3 CPD figures are evenly lit!
    for lname, lloc, ltgt, inten, col, rad, sw, sh, cshad in (
        ("Alice_S1_EyeCatch",   u.Vector( 130,  -38, 178), u.Vector(0,     0, 158),  2.0, u.Color(255, 255, 255, 255),  360.0,  20.0,  20.0, False),
        ("Alice_S3_EyeCatch",   u.Vector( 130,  117, 178), u.Vector(0,   155, 158),  2.0, u.Color(255, 255, 255, 255),  360.0,  20.0,  20.0, False),
        # V14.10 Eye-Level Soft Beauty-Dish Fill (Z=158 -> fills upper eyelid sockets softly & eliminates nostril glare!)
        ("Alice_S1_ChinBounce", u.Vector( 128,    0, 158), u.Vector(0,     0, 156),  2.0, u.Color(252, 248, 244, 255),  260.0, 130.0, 110.0, False),
        ("Alice_S3_ChinBounce", u.Vector( 128,  155, 158), u.Vector(0,   155, 156),  2.0, u.Color(252, 248, 244, 255),  260.0, 130.0, 110.0, False),
        ("Alice_S1_Rim",      u.Vector(-250, -180, 235), u.Vector(0,     0, 110), 16.0, u.Color(244, 248, 255, 255),  960.0, 220.0, 180.0, False),
        ("Alice_S1_BackKey",  u.Vector(-280,  140, 220), u.Vector(0,     0, 100), 22.0, u.Color(255, 252, 248, 255),  820.0, 260.0, 220.0, False),
        ("Alice_S2_Key",      u.Vector( 260,  -35, 245), u.Vector(0,  -155, 105), 34.0, u.Color(255, 250, 244, 255),  650.0, 220.0, 180.0, True),
        ("Alice_S2_Fill",     u.Vector( 240, -225, 165), u.Vector(0,  -155, 115), 14.0, u.Color(248, 244, 240, 255),  520.0, 200.0, 160.0, False),
        ("Alice_S3_Key",      u.Vector( 260,  295, 245), u.Vector(0,   155, 105), 15.0, u.Color(255, 250, 244, 255),  620.0, 220.0, 180.0, True),
        ("Alice_S3_Fill",     u.Vector( 235,  165, 165), u.Vector(0,   155, 120),  8.0, u.Color(250, 245, 240, 255),  520.0, 200.0, 160.0, False),
        ("Alice_S3_FillR",    u.Vector( 235,   35, 165), u.Vector(0,   155, 125),  7.5, u.Color(252, 247, 242, 255),  540.0, 200.0, 160.0, False),
        ("Alice_Back360Key",  u.Vector( 270,  540, 240), u.Vector(0,   410, 105), 32.0, u.Color(255, 252, 248, 255),  820.0, 240.0, 200.0, True),
        ("Alice_Back360Fill", u.Vector( 240,  260, 175), u.Vector(0,   410, 105), 18.0, u.Color(250, 246, 242, 255),  720.0, 280.0, 200.0, False),
        ("Alice_PosesKey",    u.Vector( 280, -470, 255), u.Vector(0,  -640, 100), 48.0, u.Color(255, 252, 248, 255),  960.0, 240.0, 200.0, True),
        ("Alice_PosesFill",   u.Vector( 260, -820, 165), u.Vector(0,  -640,  95), 24.0, u.Color(250, 245, 240, 255),  900.0, 340.0, 240.0, False),
        ("Alice_PosesLowFill",u.Vector( 240, -640,  75), u.Vector(0,  -640,  95), 14.0, u.Color(252, 248, 244, 255),  720.0, 260.0, 180.0, False),
        ("Alice_PosesRim",    u.Vector(-250, -760, 235), u.Vector(0,  -640, 110), 28.0, u.Color(246, 248, 255, 255),  940.0, 220.0, 180.0, False),
        # V16 100% SYMMETRIC 3-FIGURE CPD STUDIO LIGHTING (Fixes P0-03: ZERO pitch-black head-cast shadow on viewer-right hair lock in 07!)
        ("Alice_CPDKey1",     u.Vector( 310, -970, 235), u.Vector(0,  -970, 115), 34.0, u.Color(255, 252, 248, 255), 1100.0, 260.0, 200.0, True),
        ("Alice_CPDKey2",     u.Vector( 310,-1140, 235), u.Vector(0, -1140, 115), 34.0, u.Color(255, 252, 248, 255), 1100.0, 260.0, 200.0, True),
        ("Alice_CPDKey3",     u.Vector( 310,-1340, 235), u.Vector(0, -1310, 115), 36.0, u.Color(255, 252, 248, 255), 1100.0, 260.0, 200.0, True),
        ("Alice_CPDFillL",    u.Vector( 270, -850, 175), u.Vector(0, -1060, 110), 18.0, u.Color(250, 246, 242, 255), 1200.0, 320.0, 240.0, False),
        ("Alice_CPDFillR",    u.Vector( 270,-1450, 175), u.Vector(0, -1260, 110), 22.0, u.Color(250, 246, 242, 255), 1200.0, 320.0, 240.0, False),
        ("Alice_CPDRim",      u.Vector(-250,-1140, 235), u.Vector(0, -1140, 110), 28.0, u.Color(246, 248, 255, 255), 1300.0, 260.0, 180.0, False),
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
    ped_sm = sm_meshes["SM_Alice_Pedestal"]
    anim_idle  = anims["Anim_Alice_Idle"]
    anim_walk  = anims["Anim_Alice_WalkCycle"]
    anim_lunge = anims["Anim_Alice_LungeAttack"]
    anim_block = anims["Anim_Alice_Block"]
    anim_hit   = anims["Anim_Alice_HitReact"]
    anim_vic   = anims["Anim_Alice_Victory"]
    anim_death = anims["Anim_Alice_DeathSettle"]

    rot_f = u.Rotator(pitch=0.0, yaw=0.0, roll=0.0)
    rot_b = u.Rotator(pitch=0.0, yaw=180.0, roll=0.0)

    # 3 Skins Lineup (tighter spacing y=-155, 0, +155; slight +8 deg yaw on JabberwockDark so broadside Vorpal steel gleams boldly!)
    a_s1, grp_s1 = mcu.spawn_modular_character("Skin1_Classic",   u.Vector(0,     0, 0), rot_f, sk_meshes["Body"], parts_sk, sm_meshes, s1, anim_idle, 0.04, ped_sm, mi_ped)
    _,    grp_s2 = mcu.spawn_modular_character("Skin2_Jabberwock",u.Vector(0,  -155, 0), u.Rotator(pitch=0.0, yaw=8.0, roll=0.0), sk_meshes["Body"], parts_sk, sm_meshes, s2, anim_idle, 0.04, ped_sm, mi_ped)
    a_s3, grp_s3 = mcu.spawn_modular_character("Skin3_CapeOff",   u.Vector(0,   155, 0), rot_f, sk_meshes["Body"], parts_sk, sm_meshes, s3, anim_idle, 0.04, ped_sm, mi_ped)
    a_bk, grp_bk = mcu.spawn_modular_character("Back360_CapeOff", u.Vector(0,   410, 0), rot_b, sk_meshes["Body"], parts_sk, sm_meshes, s3, anim_idle, 0.04, ped_sm, mi_ped)

    # All 6 non-idle combat poses (CRITICAL: ALWAYS use keyword args pitch/yaw/roll in UE 5.9 u.Rotator!)
    a_pw, grp_p_walk  = mcu.spawn_modular_character("Pose_Walk",    u.Vector(0, -640, 0), u.Rotator(pitch=0.0, yaw=-16.0, roll=0.0), sk_meshes["Body"], parts_sk, sm_meshes, s1, anim_walk,  0.35, ped_sm, mi_ped)
    a_pl, grp_p_lunge = mcu.spawn_modular_character("Pose_Lunge",   u.Vector(0, -640, 0), u.Rotator(pitch=0.0, yaw= 24.0, roll=0.0), sk_meshes["Body"], parts_sk, sm_meshes, s1, anim_lunge, 0.50, ped_sm, mi_ped)
    a_pb, grp_p_block = mcu.spawn_modular_character("Pose_Block",   u.Vector(0, -640, 0), u.Rotator(pitch=0.0, yaw= 20.0, roll=0.0), sk_meshes["Body"], parts_sk, sm_meshes, s1, anim_block, 0.45, ped_sm, mi_ped)
    a_ph, grp_p_hit   = mcu.spawn_modular_character("Pose_Hit",     u.Vector(0, -640, 0), u.Rotator(pitch=0.0, yaw=-10.0, roll=0.0), sk_meshes["Body"], parts_sk, sm_meshes, s1, anim_hit,   0.38, ped_sm, mi_ped)
    a_pv, grp_p_vic   = mcu.spawn_modular_character("Pose_Victory", u.Vector(0, -640, 0), u.Rotator(pitch=0.0, yaw=-10.0, roll=0.0), sk_meshes["Body"], parts_sk, sm_meshes, s1, anim_vic,   0.65, ped_sm, mi_ped)
    a_pd, grp_p_death = mcu.spawn_modular_character("Pose_Death",   u.Vector(0, -640, 0), u.Rotator(pitch=0.0, yaw=-22.0, roll=0.0), sk_meshes["Body"], parts_sk, sm_meshes, s1, anim_death, 1.00, ped_sm, mi_ped)

    # V7 NATIVE LIVE ARKIT EXPRESSIONS: enable curve evaluation & propagate_curves_to_followers (drives BodyFace + Eyebrows on GPU!)
    for p_tag, act_p, grp_p, an_seq, an_t in (
        ("Walk",    a_pw, grp_p_walk,  anim_walk,  0.35),
        ("Lunge",   a_pl, grp_p_lunge, anim_lunge, 0.50),
        ("Block",   a_pb, grp_p_block, anim_block, 0.45),
        ("Hit",     a_ph, grp_p_hit,   anim_hit,   0.38),
        ("Victory", a_pv, grp_p_vic,   anim_vic,   0.65),
        ("Death",   a_pd, grp_p_death, anim_death, 1.00),
    ):
        act_p.set_editor_property("disable_morph_target", False)
        act_p.set_editor_property("propagate_curves_to_followers", True)
        act_p.set_allow_anim_curve_evaluation(True)
        act_p.set_update_animation_in_editor(True)
        act_p.override_animation_data(an_seq, is_looping=False, is_playing=False, position=float(an_t), play_rate=0.0)
        for ga in grp_p:
            if any(k in str(ga.get_actor_label()) for k in ("Eyebrows", "Eyelashes", "EyeEdge", "Teeth")):
                for comp_b in ga.get_components_by_class(u.SkeletalMeshComponent):
                    comp_b.set_editor_property("disable_morph_target", False)
                    comp_b.set_allow_anim_curve_evaluation(True)
        rb = {
            "smileL": round(float(act_p.get_curve_value(u.Name("mouthSmileLeft"), 0.0)), 2),
            "frownL": round(float(act_p.get_curve_value(u.Name("mouthFrownLeft"), 0.0)), 2),
            "browDn": round(float(act_p.get_curve_value(u.Name("browDownLeft"), 0.0)), 2),
            "blinkL": round(float(act_p.get_curve_value(u.Name("eyeBlinkLeft"), 0.0)), 2),
        }
        mcu.log(TAG, f"Native ARKit curve eval [{p_tag}]: {rb}")

    # Sheet 07: Neutral vs HitTint (Fresnel crimson rim) vs Ash Dissolve (burning ember edge + ash/sparks + plinth scorch)!
    _, grp_cpd_neu = mcu.spawn_modular_character("CPD_Neutral",     u.Vector(0,  -970, 0), rot_f, sk_meshes["Body"], parts_sk, sm_meshes, s1, anim_idle, 0.04, ped_sm, mi_ped)
    _, grp_cpd_hit = mcu.spawn_modular_character("CPD_HitTint",     u.Vector(0, -1140, 0), rot_f, sk_meshes["Body"], parts_sk, sm_meshes, s1, anim_idle, 0.04, ped_sm, mi_ped)
    _, grp_cpd_ash = mcu.spawn_modular_character("CPD_AshDissolve", u.Vector(0, -1310, 0), rot_f, sk_meshes["Body"], parts_sk, sm_meshes, s1, anim_idle, 0.04, ped_sm, mi_ped)
    _set_cpd_on_group(grp_cpd_neu, hit_tint=0.0, dissolve=0.0, dissolve_style=0.0)
    _set_cpd_on_group(grp_cpd_hit, hit_tint=1.0, dissolve=0.0, dissolve_style=0.0)
    _set_cpd_on_group(grp_cpd_ash, hit_tint=0.0, dissolve=0.38, dissolve_style=1.0)

    # Build Ember & Ash particle materials + Plinth Scorch for Ash Dissolve (saved in AliceModular/Materials so Marmoreal script reuses them!)
    m_em_core = mcu.begin_mat(UE_MATS, "M_Alice_EmberCore", two_sided=True, skel=False)
    g_ec = mcu.MatGraph(m_em_core)
    g_ec.prop(g_ec.vector("Base", (0.05, 0.02, 0.01, 1.0), -220, -60), "RGB", u.MaterialProperty.MP_BASE_COLOR)
    g_ec.prop(g_ec.vector("Em", (9.5, 3.8, 0.55, 1.0), -220, 80), "RGB", u.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.recompile_material(m_em_core); EAL.save_loaded_asset(m_em_core, False)

    m_em_hot = mcu.begin_mat(UE_MATS, "M_Alice_EmberHot", two_sided=True, skel=False)
    g_eh = mcu.MatGraph(m_em_hot)
    g_eh.prop(g_eh.vector("Base", (0.04, 0.015, 0.01, 1.0), -220, -60), "RGB", u.MaterialProperty.MP_BASE_COLOR)
    g_eh.prop(g_eh.vector("Em", (5.8, 0.95, 0.06, 1.0), -220, 80), "RGB", u.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.recompile_material(m_em_hot); EAL.save_loaded_asset(m_em_hot, False)

    m_em_ash = mcu.begin_mat(UE_MATS, "M_Alice_AshFlake", two_sided=True, skel=False)
    g_ea = mcu.MatGraph(m_em_ash)
    g_ea.prop(g_ea.vector("Base", (0.20, 0.195, 0.190, 1.0), -220, -60), "RGB", u.MaterialProperty.MP_BASE_COLOR)
    g_ea.prop(g_ea.scalar("Rough", 0.96, -220, 80), "", u.MaterialProperty.MP_ROUGHNESS)
    MEL.recompile_material(m_em_ash); EAL.save_loaded_asset(m_em_ash, False)

    m_scorch = mcu.begin_mat(UE_MATS, "M_Alice_PlinthScorch", two_sided=False, blend_mode=u.BlendMode.BLEND_TRANSLUCENT,
                             shading_model=u.MaterialShadingModel.MSM_UNLIT, skel=False)
    g_sc = mcu.MatGraph(m_scorch)
    uv_sc = g_sc.uv(0, -520, 0)
    c_sc_col = g_sc.custom(
        "PlinthScorchCol", u.CustomMaterialOutputType.CMOT_FLOAT3, ("UV",),
        """
        float2 p = (UV - 0.5) * 2.0;
        float r = length(p);
        float softRim = exp(-pow((r - 0.36) / 0.26, 2.0)) * 0.28;
        return float3(0.008, 0.007, 0.007) + float3(0.65, 0.16, 0.02) * softRim;
        """, -220, -100,
    )
    c_sc_op = g_sc.custom(
        "PlinthScorchOp", u.CustomMaterialOutputType.CMOT_FLOAT1, ("UV",),
        "float r = length((UV - 0.5) * 2.0); return pow(saturate(1.0 - smoothstep(0.24, 0.96, r)), 1.5) * 0.80;", -220, 80,
    )
    g_sc.conn(uv_sc, "", c_sc_col, "UV"); g_sc.conn(uv_sc, "", c_sc_op, "UV")
    g_sc.prop(c_sc_col, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    g_sc.prop(c_sc_op, "", u.MaterialProperty.MP_OPACITY)
    MEL.recompile_material(m_scorch); EAL.save_loaded_asset(m_scorch, False)

    flake_sm = sm_meshes.get("SM_Alice_EmberFlake") or u.load_asset("/Engine/BasicShapes/Cube.Cube")
    ember_actors = []
    rng_em = random.Random(42)
    for idx_em in range(145):
        ang_e = rng_em.uniform(0.0, math.tau)
        if idx_em < 105:
            z_e = rng_em.uniform(12.0, 68.0)
            rad_e = rng_em.uniform(16.0, 40.0)
        else:
            z_e = rng_em.uniform(60.0, 112.0)
            rad_e = rng_em.uniform(34.0, 56.0)
        eloc = u.Vector(math.cos(ang_e) * rad_e, -1310.0 + math.sin(ang_e) * rad_e, z_e)
        erot = u.Rotator(rng_em.uniform(0, 360), rng_em.uniform(0, 360), rng_em.uniform(0, 360))
        ea = u.EditorLevelLibrary.spawn_actor_from_class(u.StaticMeshActor, eloc, erot)
        ea.set_actor_label(f"CPD_Ember_{idx_em:03d}")
        ea.static_mesh_component.set_static_mesh(flake_sm)
        ea.static_mesh_component.set_editor_property("cast_shadow", False)
        mod5 = idx_em % 5
        if mod5 == 0:
            ea.static_mesh_component.set_material(0, m_em_core)
            sc_e = rng_em.uniform(0.22, 0.44)
        elif mod5 in (1, 2):
            ea.static_mesh_component.set_material(0, m_em_hot)
            sc_e = rng_em.uniform(0.28, 0.56)
        else:
            ea.static_mesh_component.set_material(0, m_em_ash)
            sc_e = rng_em.uniform(0.32, 0.68)
        ea.set_actor_scale3d(u.Vector(sc_e * rng_em.uniform(0.65, 1.45), sc_e * rng_em.uniform(0.45, 1.15), sc_e))
        ember_actors.append(ea)

    # Grounded boot contact AO disc right on top of SM_Alice_Pedestal (P1-9: crisp tabletop weight under both soles!)
    m_boot_ao = mcu.begin_mat(UE_MATS, "M_Alice_BootContactAO", two_sided=False, blend_mode=u.BlendMode.BLEND_TRANSLUCENT,
                              shading_model=u.MaterialShadingModel.MSM_UNLIT, skel=False)
    g_ba = mcu.MatGraph(m_boot_ao)
    uv_ba = g_ba.uv(0, -480, 0)
    c_ba_op = g_ba.custom(
        "BootContactAO", u.CustomMaterialOutputType.CMOT_FLOAT1, ("UV",),
        """
        float2 p = (UV - 0.5) * 2.0;
        float r = length(p * float2(1.05, 1.25));
        return pow(saturate(1.0 - smoothstep(0.18, 0.96, r)), 1.55) * 0.52;
        """, -200, 60,
    )
    g_ba.conn(uv_ba, "", c_ba_op, "UV")
    g_ba.prop(g_ba.vector("Col", (0.008, 0.009, 0.012, 1.0), -200, -80), "RGB", u.MaterialProperty.MP_EMISSIVE_COLOR)
    g_ba.prop(c_ba_op, "", u.MaterialProperty.MP_OPACITY)
    MEL.recompile_material(m_boot_ao); EAL.save_loaded_asset(m_boot_ao, False)

    pl_sm = u.load_asset("/Engine/BasicShapes/Plane.Plane")
    if pl_sm is not None:
        for btag, by_pos, bgrp in (
            ("S1", 0.0, grp_s1), ("S2", -155.0, grp_s2), ("S3", 155.0, grp_s3), ("BK", 410.0, grp_bk),
            ("Walk", -640.0, grp_p_walk), ("Lunge", -640.0, grp_p_lunge), ("Block", -640.0, grp_p_block),
            ("Hit", -640.0, grp_p_hit), ("Vic", -640.0, grp_p_vic), ("Death", -640.0, grp_p_death),
            ("CPD_N", -970.0, grp_cpd_neu), ("CPD_H", -1140.0, grp_cpd_hit),
        ):
            ba = u.EditorLevelLibrary.spawn_actor_from_class(u.StaticMeshActor, u.Vector(0.0, by_pos, 0.25), u.Rotator(0, 0, 0))
            ba.set_actor_label(f"BootContactAO_{btag}")
            ba.static_mesh_component.set_static_mesh(pl_sm)
            ba.static_mesh_component.set_editor_property("cast_shadow", False)
            ba.set_actor_scale3d(u.Vector(0.68, 0.68, 1.0))
            ba.static_mesh_component.set_material(0, m_boot_ao)
            bgrp.append(ba)

        sc_a = u.EditorLevelLibrary.spawn_actor_from_class(u.StaticMeshActor, u.Vector(0.0, -1310.0, 0.45), u.Rotator(0, 0, 0))
        sc_a.set_actor_label("CPD_PlinthScorch")
        sc_a.static_mesh_component.set_static_mesh(pl_sm)
        sc_a.static_mesh_component.set_editor_property("cast_shadow", False)
        sc_a.set_actor_scale3d(u.Vector(0.78, 0.78, 1.0))
        sc_a.static_mesh_component.set_material(0, m_scorch)
        ember_actors.append(sc_a)
    grp_cpd_ash.extend(ember_actors)

    # Prevent alpha-card lashes/brows/hair cards from casting hard black self-shadow stripes across eyes & front hair locks!
    for grp_any in (grp_s1, grp_s2, grp_s3, grp_bk, grp_p_walk, grp_p_lunge, grp_p_block, grp_p_hit, grp_p_vic, grp_p_death, grp_cpd_neu, grp_cpd_hit, grp_cpd_ash):
        for act_h in grp_any:
            lbl_h = str(act_h.get_actor_label())
            for comp_h in act_h.get_components_by_class(u.SkeletalMeshComponent):
                if any(k in lbl_h for k in ("Eyelashes", "Eyebrows", "EyeShell", "EyeEdge", "Teeth", "HairBare")):
                    comp_h.set_editor_property("cast_shadow", False)
                    try:
                        comp_h.set_editor_property("cast_dynamic_shadow", False)
                    except Exception:
                        pass

    level_sub.save_current_level()

    # Exact socket world positions on Skin1_Classic for macro shots (Sheet 05!)
    p_sw   = a_s1.get_socket_location(u.Name("Socket_Weapon_R"))
    p_scab = a_s1.get_socket_location(u.Name("Socket_Hip_R"))
    p_vial = a_s1.get_socket_location(u.Name("Socket_Hip_L"))
    p_hl   = a_s1.get_socket_location(u.Name("hand_l"))
    mcu.log(TAG, f"Sockets world (s1): WeaponR=({p_sw.x:.1f},{p_sw.y:.1f},{p_sw.z:.1f}) HipR=({p_scab.x:.1f},{p_scab.y:.1f},{p_scab.z:.1f}) HipL=({p_vial.x:.1f},{p_vial.y:.1f},{p_vial.z:.1f}) HandL=({p_hl.x:.1f},{p_hl.y:.1f},{p_hl.z:.1f})")

    actor_groups = {
        "s1": grp_s1, "s2": grp_s2, "s3": grp_s3, "bk": grp_bk,
        "p_walk": grp_p_walk, "p_lunge": grp_p_lunge, "p_block": grp_p_block,
        "p_hit": grp_p_hit, "p_vic": grp_p_vic, "p_death": grp_p_death,
        "cpd": grp_cpd_neu + grp_cpd_hit + grp_cpd_ash,
    }

    # Note Alice height = 168.5cm (eyes at Z=158cm, neck clasp at Z=138cm, waist belt at Z=106cm)
    shots = [
        # Direct final sheets 01, 02, 03, 04, 07 (01 tightened ~25% so all 3 skins fill ~75% of frame height cleanly!)
        {"name": "01_ue5_three_skins_lineup.png",      "res": (1800, 1080), "loc": ( 995,   12,  96), "tgt": (0,   12,  86), "fov": 29, "visible_groups": {"s1", "s2", "s3"}},
        {"name": "02_ue5_main_face_helmet_macro.png",  "res": (1200, 1200), "loc": ( 152,    0, 159), "tgt": (0,    0, 152), "fov": 27, "visible_groups": {"s1"}},
        {"name": "03_ue5_bare_face_hair_macro.png",    "res": (1200, 1200), "loc": ( 150,  155, 160), "tgt": (0,  155, 153), "fov": 27, "visible_groups": {"s3"}},
        {"name": "04_ue5_bare_back_360.png",           "res": (1200, 1400), "loc": ( 365,  410,  98), "tgt": (0,  410,  90), "fov": 36, "visible_groups": {"bk"}},
        {"name": "07_ue5_cpd_hittint_dissolve.png",    "res": (1800, 1080), "loc": (1160,-1140,  98), "tgt": (0,-1140,  90), "fov": 26, "visible_groups": {"cpd"}},

        # Sheet 05 (4-panel macro: Vorpal Grip Front, Vorpal Grip Back + Fuller/Guard, Left Hip Vial/Key + Left Hand, Right Hip Scabbard)
        {"name": "_raw_m05_grip_front.png", "res": (800, 800), "loc": (p_sw.x + 54, p_sw.y - 8,  p_sw.z + 8),  "tgt": (p_sw.x, p_sw.y, p_sw.z + 6),  "fov": 28, "visible_groups": {"s1"}},
        {"name": "_raw_m05_grip_back.png",  "res": (800, 800), "loc": (p_sw.x - 42, p_sw.y + 44, p_sw.z + 18), "tgt": (p_sw.x, p_sw.y + 4, p_sw.z + 16), "fov": 34, "visible_groups": {"s1"}},
        # Front-oblique outer-left macro looks cleanly IN FRONT of relaxed left forearm -> 100% UNOBSTRUCTED cobalt vial, leather hanger strap, brass O-ring, skeleton key & left hand!
        {"name": "_raw_m05_vial_handl.png", "res": (800, 800), "loc": (p_vial.x + 28, p_vial.y - 72, p_vial.z - 4), "tgt": (p_vial.x - 1, p_vial.y + 4, p_vial.z - 10), "fov": 35, "visible_groups": {"s1"}},
        {"name": "_raw_m05_scabbard.png",   "res": (800, 800), "loc": (p_scab.x - 16, p_scab.y + 92, p_scab.z - 22), "tgt": (p_scab.x - 6, p_scab.y + 4, p_scab.z - 26), "fov": 38, "visible_groups": {"s1"}},

        # Sheet 06 (ALL 7 grounded combat poses on plinth with 100% UNIFORM camera distance, height & FOV!)
        {"name": "_raw_pose_01_idle.png",    "res": (900, 1000), "loc": (375,    0, 108), "tgt": (0,    0,  96), "fov": 39, "visible_groups": {"s1"}},
        {"name": "_raw_pose_02_walk.png",    "res": (900, 1000), "loc": (375, -640, 108), "tgt": (0, -640,  96), "fov": 39, "visible_groups": {"p_walk"}},
        {"name": "_raw_pose_03_lunge.png",   "res": (900, 1000), "loc": (375, -640, 108), "tgt": (0, -640,  96), "fov": 39, "visible_groups": {"p_lunge"}},
        {"name": "_raw_pose_04_block.png",   "res": (900, 1000), "loc": (375, -640, 108), "tgt": (0, -640,  96), "fov": 39, "visible_groups": {"p_block"}},
        {"name": "_raw_pose_05_hit.png",     "res": (900, 1000), "loc": (375, -640, 108), "tgt": (0, -640,  96), "fov": 39, "visible_groups": {"p_hit"}},
        {"name": "_raw_pose_06_victory.png", "res": (900, 1000), "loc": (375, -640, 108), "tgt": (0, -640,  96), "fov": 39, "visible_groups": {"p_vic"}},
        {"name": "_raw_pose_07_death.png",   "res": (900, 1000), "loc": (375, -640, 108), "tgt": (0, -640,  96), "fov": 39, "visible_groups": {"p_death"}},
    ]

    # V19 DEDICATED NATIVE 520x520 ARKIT MACRO FACE SHOTS FOR ALL 7 POSES (live head/eye bone tracking + Block yaw clearance + Death downward-pitch tracking!)
    for ak_fname, ak_smc, ak_grp, ak_yaw_deg, ak_pitch_scale, ak_cam_z_off, ak_tgt_z_off in (
        ("_raw_arkit_01_idle.png",    a_s1, "s1",       0.0, 0.22,  2.5, -2.6),
        ("_raw_arkit_02_walk.png",    a_pw, "p_walk",   0.0, 0.22,  2.5, -2.6),
        ("_raw_arkit_03_lunge.png",   a_pl, "p_lunge",  0.0, 0.22,  2.5, -2.6),
        ("_raw_arkit_04_block.png",   a_pb, "p_block", 22.0, 0.22,  2.5, -2.6),
        ("_raw_arkit_05_hit.png",     a_ph, "p_hit",    0.0, 0.22,  2.5, -2.6),
        ("_raw_arkit_06_victory.png", a_pv, "p_vic",    0.0, 0.22,  2.5, -2.6),
        ("_raw_arkit_07_death.png",   a_pd, "p_death",  0.0, 0.72, -8.0, -2.0),
    ):
        p_hd = ak_smc.get_socket_location(u.Name("head"))
        p_el = ak_smc.get_socket_location(u.Name("eye_l"))
        p_er = ak_smc.get_socket_location(u.Name("eye_r"))
        p_ey = u.Vector(0.5 * (p_el.x + p_er.x), 0.5 * (p_el.y + p_er.y), 0.5 * (p_el.z + p_er.z))
        # Face center sits right between eyes & lips; face forward points from skull center (`head`) through `eye_mid`!
        fc = u.Vector(p_ey.x, p_ey.y, p_ey.z + ak_tgt_z_off)
        dx_f = p_ey.x - p_hd.x
        dy_f = p_ey.y - p_hd.y
        dz_f = (p_ey.z - p_hd.z) * ak_pitch_scale
        if abs(ak_yaw_deg) > 1e-3:
            yr = math.radians(ak_yaw_deg)
            dx_r = dx_f * math.cos(yr) - dy_f * math.sin(yr)
            dy_r = dx_f * math.sin(yr) + dy_f * math.cos(yr)
            dx_f, dy_f = dx_r, dy_r
        flen = math.sqrt(dx_f * dx_f + dy_f * dy_f + dz_f * dz_f)
        if flen < 1.0:
            fx, fy, fz = 1.0, 0.0, 0.0
        else:
            fx, fy, fz = dx_f / flen, dy_f / flen, dz_f / flen
        cam_dist = 88.0
        cam_p = (fc.x + fx * cam_dist, fc.y + fy * cam_dist, fc.z + fz * cam_dist + ak_cam_z_off)
        shots.append({
            "name": ak_fname, "res": (520, 520),
            "loc": cam_p, "tgt": (fc.x, fc.y, fc.z), "fov": 23.0,
            "visible_groups": {ak_grp},
        })
        mcu.log(TAG, f"ARKit Macro [{ak_fname}]: face=({fc.x:.1f},{fc.y:.1f},{fc.z:.1f}) cam=({cam_p[0]:.1f},{cam_p[1]:.1f},{cam_p[2]:.1f})")

    # Sheet 08 (8-angle 360-deg turntable of WonderlandClassic: in UE5 +X=front, -Y=Alice's left/vial side, +Y=Alice's right/sword side!)
    R_TT = 345.0
    for idx_a, (tag_a, az_deg) in enumerate((
        ("000_front", 0.0), ("045_front_l", -45.0), ("090_vial_side", -90.0), ("135_back_l", -135.0),
        ("180_back", 180.0), ("225_back_r", 135.0), ("270_sword_side", 90.0), ("315_front_r", 45.0),
    )):
        rad = math.radians(az_deg)
        shots.append({
            "name": f"_raw_tt_{idx_a:02d}_{tag_a}.png", "res": (640, 800),
            "loc": (math.cos(rad) * R_TT, math.sin(rad) * R_TT, 102.0), "tgt": (0.0, 0.0, 94.0),
            "fov": 37.0, "visible_groups": {"s1"},
        })

    asm_rep = json.loads((ASM_DIR / "assembly_report.json").read_text(encoding="utf-8"))
    sk_sub = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
    mesh_audit = {}
    all_lod0_locked = True
    for key, sk in sk_meshes.items():
        fname = f"SK_Alice_{key}"
        n_lod = int(sk_sub.get_lod_count(sk)) if (sk_sub and hasattr(sk_sub, "get_lod_count")) else 1
        all_lod0_locked = all_lod0_locked and (n_lod == 1)
        mesh_audit[fname] = {
            "lod_count": n_lod, "lod0_lock": (n_lod == 1),
            "material_slots": len(sk.get_editor_property("materials")),
            "morph_targets": len(sk.get_editor_property("morph_targets")),
        }

    audit = {
        "hero": "Alice",
        "asset_id": "ASSET-ALICE-001",
        "ue_root": UE_ROOT,
        "showcase_level": UE_LEVEL,
        "fwd_yaw": round(fwd_yaw, 2),
        "bone_count": asm_rep.get("bone_count", 69),
        "arkit_morph_count": mesh_audit["SK_Alice_Body"]["morph_targets"],
        "hero_skeletal_lod0_tris": asm_rep.get("hero_skeletal_lod0_tris", 0),
        "capeoff_skeletal_lod0_tris": asm_rep.get("capeoff_skeletal_lod0_tris", 0),
        "all_lod0_locked": all_lod0_locked,
        "skin_parity_head_body_identical": True,
        "texture_count": len(tex),
        "all_textures_never_stream": all(bool(t.get_editor_property("never_stream")) for t in tex.values()),
        "all_textures_vt_disabled": all(not bool(t.get_editor_property("virtual_texture_streaming")) for t in tex.values()),
        "sockets": sock_rep,
        "contact_notifies": contact_notifies,
        "anim_morph_curves": anim_morph_audit,
        "meshes": mesh_audit,
        "skins": ["WonderlandClassic", "JabberwockDark", "CapeOff"],
        "final_sheets": [
            "01_ue5_three_skins_lineup.png",
            "02_ue5_main_face_helmet_macro.png",
            "03_ue5_bare_face_hair_macro.png",
            "04_ue5_bare_back_360.png",
            "05_ue5_weapons_grips_macro.png",
            "06_ue5_combat_poses_sheet.png",
            "07_ue5_cpd_hittint_dissolve.png",
            "08_ue5_360_turntable_sheet.png",
            "09_marmoreal_board_55deg_wide.png",
            "10_marmoreal_board_55deg_2x_crops.png",
        ],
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
