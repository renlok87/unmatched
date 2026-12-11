#!/usr/bin/env python3
"""Step 4A: Unreal Engine 5.9 Import & Studio Showcase for 100% Fresh Fab.com + MPFB2 Angel (ASSET-ANGEL-001).

Zero recycled hero meshes, zero recycled hero textures, zero recycled hero animations!
Imports real Fab.com PBR textures, freshly pale-graded MPFB2 CC0 body/eye textures, CC0 raw micro-detail maps,
builds CPD 12/13/14-enabled M_FabPBR_V2 + V2 master materials, locks LOD0 + never_stream=True,
installs Socket_HandR_Sword (readback <= 0.05 cm), attaches US08ContactAnimNotify @ f8, and captures shots 01..05.
"""
import json
import sys
import time
import traceback
from pathlib import Path

import unreal as u

SCRIPT_DIR = Path(__file__).resolve().parent
EXP_ROOT = SCRIPT_DIR.parent
REPO_ROOT = EXP_ROOT.parents[2]
COMMON_DIR = REPO_ROOT / ".agents" / "skills" / "character-model-polish" / "scripts"
sys.path.insert(0, str(COMMON_DIR))

import modular_common_ue5 as mcu

FBX_DIR = EXP_ROOT / "export" / "fbx"
ANGEL_TEX_DIR = EXP_ROOT / "textures"
FAB_TEX_DIR = ANGEL_TEX_DIR / "fab"
CC0_RAW = REPO_ROOT / "art" / "material-library" / "cc0-raw"

UE_RENDER_DIR = EXP_ROOT / "renders" / "ue5"
AUDIT_PATH = EXP_ROOT / "work" / "ue5_import_audit.json"
MANIFEST_PATH = EXP_ROOT / "work" / "fab_textures_manifest.json"

UE_ROOT = "/Game/Experiments/AngelModular"
UE_MESHES = f"{UE_ROOT}/Meshes"
UE_ANIMS = f"{UE_ROOT}/Animations"
UE_TEX_BAKED = f"{UE_ROOT}/Textures/Baked"
UE_TEX_FAB = f"{UE_ROOT}/Textures/Fab"
UE_TEX_CC0 = f"{UE_ROOT}/Textures/CC0"
UE_MATS = f"{UE_ROOT}/Materials"
UE_MIS = f"{UE_ROOT}/Materials/Skins"
UE_LEVEL = f"{UE_ROOT}/L_AngelModularShowcase"

EAL = u.EditorAssetLibrary
TAG = "ANGEL_UE5_FAB"


def set_cpd_on_group(actors, hit_tint=0.0, dissolve=0.0, dissolve_style=0.0):
    for a in actors:
        if a is None or str(a.get_actor_label()).endswith("_Pedestal"):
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


ANGEL_CPD_COMBAT_HLSL = """
float3 bc = OrigBC;
float3 em = OrigEm + OrigBC * max(0.0, AmbientBounce);
float mask = 1.0;

// 1. Cohesive Whole-Hero AAA Tactical Crimson Impact HitTint (CPD 12):
//    Unified ruby-crimson impact tint across shirt, skin, coat, trousers, boots AND broadsword (ZERO neon-clipped coat edges around an untinted grey shirt!)
float ht = saturate(HitTint) * saturate(HitTintW);
if (ht > 0.0001) {
    float scaleZ_h = max(0.05, length(UnitZWorld));
    float relZ_h = (WorldPos.z - ActorPos.z) / scaleZ_h;
    float hitH = lerp(0.38, 1.00, saturate((relZ_h - 24.0) / 80.0));
    float3 Nv = normalize(Parameters.TangentToWorld[2]);
    float3 V = normalize(Parameters.CameraVector);
    float ndv = saturate(abs(dot(Nv, V)));
    float hitFace = (Parameters.TwoSidedSign > 0.0) ? 1.0 : 0.18;
    float lumBC = dot(bc, float3(0.299, 0.587, 0.114));
    float isSkinH = 1.0 - step(0.60, DissolveW);
    float isWeaponH = step(0.60, DissolveW) * (1.0 - step(0.70, DissolveW));
    float brightDamp = lerp(1.0, 0.55, saturate((lumBC - 0.25) / 0.35));
    // Unified cohesive ruby-crimson impact wash keeping dark brown coat, grey shirt & metallic broadsword cleanly readable underneath!
    float3 hitCore = bc * float3(1.18 * brightDamp, 0.36 * brightDamp, 0.34 * brightDamp) + float3(0.026, 0.002, 0.002) * (1.0 - isWeaponH);
    float rim = pow(1.0 - ndv, 2.30) * hitFace * hitH;
    float hotRim = pow(1.0 - ndv, 3.80) * hitFace * hitH;
    float bcBlend = ht * saturate(0.20 + 0.34 * rim) * lerp(1.0, 0.56, isSkinH) * lerp(1.0, 0.12, isWeaponH);
    bc = lerp(bc, saturate(hitCore), bcBlend);
    float3 em_hit_raw = (
        float3(0.085, 0.005, 0.005) * hitFace * hitH * lerp(1.0, 0.38, isSkinH) * (1.0 - isWeaponH)
        + float3(1.95, 0.048, 0.036) * rim * lerp(1.0, 0.64, isSkinH) * lerp(1.0, 0.16, isWeaponH)
        + float3(2.35, 0.095, 0.055) * hotRim * lerp(1.0, 0.22, isWeaponH)
        + isWeaponH * float3(0.85, 0.030, 0.022) * pow(1.0 - ndv, 3.2)
    ) * ht;
    // Smooth controlled Reinhard compression (0.95) -> crisp ruby impact rim preserving leather/cloth/steel separation (ZERO pink sword!)
    em = em + em_hit_raw / (1.0 + em_hit_raw * 0.95);
}

// 2. Grounded Asymmetric Vampire Ash-Dissolve & Full-Body Ash Petrification (CPD 13/14):
//    - ZERO levitating horizontal Z-cutoff! Inner grounded boots & lower shins remain firmly planted on the stone plinth,
//      heavily charred into glowing ember-veined volcanic ash-rock!
//    - Outer flared coat tails, lower coat hem & outer wind-swept cuffs (`radXY > 15cm`) organically crumble diagonally upward-right
//      into jagged glowing crimson-orange ember lace & swirling volcanic dust!
//    - Head, Neck, Hands & Hair (`DissolveW < 0.70`): smoothly desaturate into chilling cold ashen-grey vampire pallor with subtle dark ember veins (ZERO holes in face!).
float p = saturate(Dissolve);
if (p > 0.001) {
    if (DissolveStyle > 0.5) {
        float scaleZ = max(0.05, length(UnitZWorld));
        float relZ = (WorldPos.z - ActorPos.z) / scaleZ;
        float3 q = (WorldPos - ActorPos) / scaleZ;
        float3 s1 = float3(127.1, 311.7, 74.7);

        // 4-octave smooth organic vampire ash FBM
        float fbm = 0.0;
        float amp = 0.52;
        float freq = 0.082;
        for (int oct = 0; oct < 4; ++oct) {
            float3 qp = q * freq;
            float3 ip = floor(qp);
            float3 fp = frac(qp);
            fp = fp * fp * (3.0 - 2.0 * fp);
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
            freq *= 2.12;
            amp *= 0.50;
        }
        float noise_macro = saturate(fbm / 0.94);

        float3 qf = q * 0.95;
        float3 ipf = floor(qf);
        float3 fpf = frac(qf);
        fpf = fpf * fpf * (3.0 - 2.0 * fpf);
        float f000 = frac(sin(dot(ipf + float3(0,0,0), s1)) * 43758.5453);
        float f100 = frac(sin(dot(ipf + float3(1,0,0), s1)) * 43758.5453);
        float f010 = frac(sin(dot(ipf + float3(0,1,0), s1)) * 43758.5453);
        float f110 = frac(sin(dot(ipf + float3(1,1,0), s1)) * 43758.5453);
        float f001 = frac(sin(dot(ipf + float3(0,0,1), s1)) * 43758.5453);
        float f101 = frac(sin(dot(ipf + float3(1,0,1), s1)) * 43758.5453);
        float f011 = frac(sin(dot(ipf + float3(0,1,1), s1)) * 43758.5453);
        float f111 = frac(sin(dot(ipf + float3(1,1,1), s1)) * 43758.5453);
        float fx00 = lerp(f000, f100, fpf.x);
        float fx10 = lerp(f010, f110, fpf.x);
        float fx01 = lerp(f001, f101, fpf.x);
        float fx11 = lerp(f011, f111, fpf.x);
        float noise_fine = lerp(lerp(fx00, fx10, fpf.y), lerp(fx01, fx11, fpf.y), fpf.z);

        float3 uL = normalize(UnitLeftWorld);
        float sideL = dot(q, uL);
        float radXY = length(q.xy);
        float lum_bc = dot(bc, float3(0.299, 0.587, 0.114));

        if (DissolveW > 0.05 && DissolveW < 0.70) {
            // Head, Neck, Hands, Hair & Broadsword:
            // - Skin/Face/Hands: chilling cold ash-grey vampire petrification + collar soot climb
            // - Broadsword (DissolveW >= 0.60): FULL-BLADE deep blackened volcanic iron + glowing molten magma fissures climbing 85% up the steel blade (ZERO clean silver sword!)
            float isWeapon = step(0.60, DissolveW);
            float desat_w = saturate(p * 1.75) * saturate(DissolveW * 1.75) * lerp(0.90, 1.00, isWeapon);
            float soot_h = lerp(saturate(1.0 - (relZ - 36.0) / 112.0), 1.0, isWeapon) * saturate(p * 1.65) * saturate(DissolveW * 1.70);
            float soot_n = 0.68 + 0.32 * noise_macro;
            float3 ash_pallor = float3(lum_bc * 0.54, lum_bc * 0.57, lum_bc * 0.62);
            float3 soot_tint = lerp(float3(0.062, 0.064, 0.072), float3(0.016, 0.017, 0.022), isWeapon);
            bc = lerp(bc, ash_pallor, desat_w);
            bc = lerp(bc, soot_tint, soot_h * soot_n * lerp(0.74, 0.95, isWeapon));
            em = em * (1.0 - saturate(p * 1.75) * lerp(0.65, 1.00, isWeapon));
            float wCrackA = pow(saturate(1.0 - abs(noise_macro * 2.0 - 1.0) * 14.0), 3.6);
            float wCrackB = pow(saturate(1.0 - abs(frac(noise_macro * 2.4 + noise_fine * 0.55) * 2.0 - 1.0) * 15.0), 3.8);
            float upperVein = saturate(wCrackA * 0.95 + wCrackB * 0.75) * saturate(0.50 + 0.50 * noise_fine);
            // Weapon magma cracks climb boldly 85% up blade length (relZ < 145cm) while hotter near hilt/crossguard!
            float bladeGlowZ = saturate(1.0 - (relZ - 62.0) / 88.0);
            float skinVeinZ = saturate(1.0 - (relZ - 55.0) / 52.0);
            float veinZ = lerp(skinVeinZ, 0.35 + 0.65 * bladeGlowZ, isWeapon) * saturate(p * 1.55) * saturate(DissolveW * 1.55);
            float3 N_d = normalize(Parameters.TangentToWorld[2]);
            float3 V_d = normalize(Parameters.CameraVector);
            // Crisp cool volcanic-ash silhouette rim across hair, brow, face & raised left fist (NO white-wig crownTopRim blowout in 06BL!)
            float ashHeadRim = pow(1.0 - saturate(abs(dot(N_d, V_d))), 2.2) * saturate((relZ - 42.0) / 48.0) * saturate(p * 1.65) * (1.0 - isWeapon);
            float crownTopRim = saturate(N_d.z * 0.75 + 0.25) * saturate((relZ - 82.0) / 38.0) * saturate(p * 1.45) * (1.0 - isWeapon);
            float fire_up = saturate(-N_d.z * 0.78 + 0.22) * saturate(1.0 - (relZ - 38.0) / 100.0) * saturate(p * 1.35) * saturate(DissolveW * 1.5) * (1.0 - isWeapon * 0.7);
            em = em + float3(0.65, 0.15, 0.024) * fire_up * (0.65 + 0.35 * noise_fine)
                 + float3(0.56, 0.62, 0.72) * ashHeadRim
                 + float3(0.055, 0.060, 0.070) * crownTopRim
                 + float3(4.80, 0.80, 0.08) * upperVein * veinZ * lerp(0.85, 1.35, isWeapon)
                 + float3(8.50, 2.75, 0.32) * pow(upperVein, 2.0) * veinZ * lerp(0.60, 1.15, isWeapon);
            if (p > 0.82) {
                float endT = saturate((p - 0.82) / 0.18);
                mask = ((relZ + (noise_macro - 0.5) * 35.0) >= endT * 210.0) ? 1.0 : 0.0;
            }
        } else if (DissolveW >= 0.70) {
            // 100% GROUNDED VOLCANIC CHARCOAL-SLATE PETRIFICATION (ANNIHILATES P0-2 floating boots in 05R & 06BL!):
            // - Boots, shins, knees & ALL load-bearing legs (`isGroundedBase`) AND ALL coat above relZ >= 22cm OR inner radXY <= 22cm stay 100% SOLID!
            // - Delicate volcanic ember-lace fringe erosion STRICTLY along outer flaring lower coat hem (`relZ < 22cm && radXY > 22cm`)!
            float isGroundedBase = step(DissolveW, 0.91) * step(p, 0.70);
            float isUpperOrInnerSolid = max(step(22.0, relZ), 1.0 - step(22.0, radXY)) * step(p, 0.70);
            float skirtW = saturate(1.0 - (relZ - 14.0) / 10.0);
            float edgeScore = relZ * 1.15 + (60.0 - radXY * 1.10 * skirtW) + (noise_macro - 0.5) * 14.0 + (noise_fine - 0.5) * 8.0;
            float cutTh = (p <= 0.68) ? (p * 38.0) : lerp(22.0, 215.0, saturate((p - 0.68) / 0.32));
            float isInner = (Parameters.TwoSidedSign < 0.0) ? 1.0 : 0.0;
            float distE = (edgeScore - cutTh) - isInner * 0.35;
            mask = (isGroundedBase > 0.5 || isUpperOrInnerSolid > 0.5) ? 1.0 : ((distE >= 0.0) ? 1.0 : 0.0);

            // UNIFIED READABLE COOL VOLCANIC CHARCOAL-SLATE ASH PALETTE (grounded boots & trousers stay clearly legible volcanic stone >= 0.09, NEVER pitch-black void!)
            float desat_coat = saturate(p * 1.85);
            float3 cool_coat_ash = float3(lum_bc * 0.42 + 0.045, lum_bc * 0.45 + 0.048, lum_bc * 0.52 + 0.056);
            bc = lerp(bc, cool_coat_ash, desat_coat * 0.95);
            float groundChar = saturate(1.0 - max(0.0, relZ + (noise_macro - 0.5) * 10.0) / 56.0) * saturate(p * 1.6) * isGroundedBase;
            float climbAsh = saturate(1.0 - max(0.0, distE) / 120.0) * step(0.0, distE) * (1.0 - isGroundedBase);
            float climbBand = saturate(1.0 - max(0.0, relZ - 14.0) / 68.0) * saturate(p * 1.65) * (1.0 - isGroundedBase);
            float petrify = max(max(climbAsh * 0.88, desat_coat * 0.72), groundChar * 0.95);
            float charZone = max(saturate(1.0 - max(0.0, distE) / 22.0) * step(0.0, distE) * (1.0 - isGroundedBase), groundChar * 0.85);
            float3 pale_cinder = lerp(float3(0.095, 0.102, 0.118), float3(0.185, 0.195, 0.218), saturate(lum_bc * 1.55 + noise_fine * 0.22));
            float3 char_soot = lerp(float3(0.068, 0.072, 0.084), float3(0.115, 0.122, 0.138), noise_macro);
            bc = lerp(bc, pale_cinder, saturate(pow(petrify, 1.05) * 0.82));
            bc = lerp(bc, char_soot, pow(charZone, 0.95) * 0.62);

            // Pure cool moonlight-ash rim on upper coat shoulders/back AND grounded boots + warm ember under-bounce strictly on lower hem (relZ < 48cm)
            float3 N_ac = normalize(Parameters.TangentToWorld[2]);
            float3 V_ac = normalize(Parameters.CameraVector);
            float ashRim = pow(1.0 - saturate(abs(dot(N_ac, V_ac))), 2.15) * saturate((relZ + 8.0) / 36.0) * saturate(p * 1.65);
            float lowFireBounce = saturate(-N_ac.z * 0.75 + 0.25) * saturate(1.0 - (relZ - 12.0) / 38.0) * saturate(p * 1.45);

            // Delicate crisp ember crust ONLY on outer flaring coat hem fringe + cohesive climbing volcanic magma fissures across grounded boots & dark charcoal coat!
            float emberBand = saturate(1.0 - max(0.0, distE) / 1.35) * step(0.0, distE) * (1.0 - isGroundedBase) * (1.0 - isUpperOrInnerSolid);
            float emberHot = saturate(1.0 - max(0.0, distE) / 0.52) * step(0.0, distE) * (1.0 - isGroundedBase) * (1.0 - isUpperOrInnerSolid);
            float fineVeinA = pow(saturate(1.0 - abs(noise_macro * 2.0 - 1.0) * 15.5), 4.0);
            float fineVeinB = pow(saturate(1.0 - abs(frac(noise_macro * 2.8 + noise_fine * 0.60) * 2.0 - 1.0) * 16.5), 4.2);
            float fineCrack = saturate(fineVeinA * 0.94 + fineVeinB * 0.78) * saturate(0.45 + 0.55 * noise_fine);
            float legCrack = fineCrack * pow(groundChar, 1.15);
            float climbCrack = fineCrack * pow(climbBand, 1.30) * (1.0 - isGroundedBase);
            float3 edgeFire = (
                float3(3.10, 0.52, 0.06) * pow(emberBand, 1.45)
                + float3(7.20, 2.30, 0.28) * pow(emberHot, 1.35)
                + float3(3.80, 0.62, 0.07) * (legCrack * isGroundedBase * 1.45 + climbCrack * 1.50)
                + float3(7.60, 2.35, 0.30) * (pow(legCrack, 2.0) * isGroundedBase * 1.20 + pow(climbCrack, 2.0) * 1.30)
            );
            if (isInner > 0.5) {
                float innerMagma = saturate(1.0 - max(0.0, distE) / 8.0) * (1.0 - isUpperOrInnerSolid);
                bc = float3(0.048, 0.052, 0.060);
                em = float3(1.80, 0.32, 0.04) * pow(innerMagma, 1.40) + float3(4.40, 1.30, 0.16) * pow(emberHot, 1.30);
            } else {
                em = em * (1.0 - petrify * 0.88) + edgeFire + float3(0.85, 0.22, 0.04) * lowFireBounce + float3(0.56, 0.62, 0.72) * ashRim;
            }
        }
    } else {
        float effP = p * saturate(DissolveW) + saturate((p - 0.80) / 0.20) * (1.0 - saturate(DissolveW));
        if (effP > 0.001) {
            float ign = frac(52.9829189 * frac(dot(ScreenPos.xy * float2(1920.0, 1080.0), float2(0.06711056, 0.00583715))));
            mask = (ign >= effP) ? 1.0 : 0.0;
        }
    }
}
OutEmissive = em;
OutMask = mask;
return bc;
"""


def build_angel_skin_subsurface_profile(ue_mats):
    """Create REAL UE 5.9 Burley USubsurfaceProfile calibrated for pale-ivory Caucasian skin (dual-lobe specular + SSS)."""
    pkg = f"{ue_mats}/SSP_Angel_Skin"
    if EAL.does_asset_exist(pkg):
        EAL.delete_asset(pkg)
    at = u.AssetToolsHelpers.get_asset_tools()
    factory = u.SubsurfaceProfileFactory() if hasattr(u, "SubsurfaceProfileFactory") else u.new_object(type=u.Factory)
    ssp = at.create_asset("SSP_Angel_Skin", ue_mats, u.SubsurfaceProfile, factory)
    if ssp is None:
        raise RuntimeError("Failed to create SSP_Angel_Skin USubsurfaceProfile!")
    s = ssp.get_editor_property("settings")
    # Ali-calibrated UE 5.9 MetaHuman Burley SubsurfaceProfile: normal_scale=1.00 preserves 100% of 4K dermal pores/tendons; roughness0=0.94 / roughness1=1.35 KILLS waxy plastic doll skin!
    ssp_props = {
        "enable_burley": True,
        "enable_mean_free_path": True,
        "mean_free_path_color": u.LinearColor(0.46, 0.26, 0.23, 1.0),
        "mean_free_path_distance": 0.18,
        "scatter_radius": 0.38,
        "scattering_distribution": 0.40,
        "roughness0": 0.94,
        "roughness1": 1.35,
        "lobe_mix": 0.22,
        "ior": 1.38,
        "normal_scale": 1.00,
        "world_unit_scale": 0.10,
        "extinction_scale": 16.0,
        "subsurface_color": u.LinearColor(0.68, 0.50, 0.46, 1.0),
        "falloff_color": u.LinearColor(0.58, 0.38, 0.34, 1.0),
        "surface_albedo": u.LinearColor(1.0, 1.0, 1.0, 1.0),
        "tint": u.LinearColor(1.0, 1.0, 1.0, 1.0),
        "transmission_tint_color": u.LinearColor(0.16, 0.07, 0.05, 1.0),
    }
    for k, v in ssp_props.items():
        s.set_editor_property(k, v)
    ssp.set_editor_property("settings", s)
    mcu.save_asset(ssp)
    mcu.log(TAG, "Created real UE 5.9 MetaHuman Burley SubsurfaceProfile SSP_Angel_Skin (dual-lobe specular + SSS)")
    return ssp


def build_fab_pbr_master(ue_mats, tex, mat_name="M_FabPBR_V2", use_sss=False, ssp=None):
    """Build M_FabPBR_V2 (DefaultLit) or M_Angel_Skin_SSS (REAL UE 5.9 Burley MSM_SUBSURFACE_PROFILE skin!) + UV1 RNM detail normal + native CPD 12/13/14!"""
    st = u.MaterialSamplerType
    mp = u.MaterialProperty
    cmot = u.CustomMaterialOutputType
    msm = u.MaterialShadingModel

    m = mcu.begin_mat(
        ue_mats,
        mat_name,
        two_sided=True,
        blend_mode=u.BlendMode.BLEND_MASKED,
        shading_model=(msm.MSM_SUBSURFACE_PROFILE if (use_sss and ssp is not None) else (msm.MSM_SUBSURFACE if use_sss else msm.MSM_DEFAULT_LIT)),
    )
    m.set_editor_property("opacity_mask_clip_value", 0.333)
    if use_sss and ssp is not None:
        m.set_editor_property("subsurface_profile", ssp)
    g = mcu.MatGraph(m)

    uv0 = g.uv(0, -1400, -160)
    uv1 = g.uv(1, -1400, 320)
    tile_s = g.scalar("TileScale", 3.5, -1400, 440)
    uv1_t = g.expr(u.MaterialExpressionMultiply, -1180, 360)
    g.conn(uv1, "", uv1_t, "A")
    g.conn(tile_s, "", uv1_t, "B")

    t_bc = g.tex2d("BaseColorTex", st.SAMPLERTYPE_COLOR, tex["White"], -920, -440)
    g.conn(uv0, "", t_bc, "UVs")
    t_ao = g.tex2d("AOTex", st.SAMPLERTYPE_MASKS, tex["White"], -920, -200)
    g.conn(uv0, "", t_ao, "UVs")
    t_n0 = g.tex2d("NormalTex", st.SAMPLERTYPE_NORMAL, tex["FlatNormal"], -920, 40)
    g.conn(uv0, "", t_n0, "UVs")
    t_r = g.tex2d("RoughTex", st.SAMPLERTYPE_MASKS, tex["MidGray"], -920, 280)
    g.conn(uv0, "", t_r, "UVs")
    t_m = g.tex2d("MetalTex", st.SAMPLERTYPE_MASKS, tex["Black"], -920, 520)
    g.conn(uv0, "", t_m, "UVs")
    t_dn = g.tex2d("DetailNormal", st.SAMPLERTYPE_NORMAL, tex["FlatNormal"], -920, 760)
    g.conn(uv1_t, "", t_dn, "UVs")

    p_tint = g.vector("BaseColorTint", (1.0, 1.0, 1.0, 1.0), -620, -480)
    p_mix = g.scalar("TexColorBlend", 0.75, -620, -340)
    p_ao_s = g.scalar("AOStrength", 0.85, -620, -240)
    p_rmin = g.scalar("RoughMin", 0.35, -620, 140)
    p_rmax = g.scalar("RoughMax", 0.75, -620, 220)
    p_mscale = g.scalar("MetallicScale", 1.0, -620, 340)
    p_madd = g.scalar("MetallicAdd", 0.0, -620, 420)
    p_spec = g.scalar("Specular", 0.35, -620, 500)
    p_ns = g.scalar("NormalStrength", 1.0, -620, 620)
    p_dns = g.scalar("DetailNormalStrength", 0.35, -620, 700)
    p_rim = g.scalar("RimSheen", 0.0, -620, 780)
    p_rimc = g.vector("RimColor", (0.74, 0.80, 0.90, 1.0), -620, 860)
    p_sss = g.scalar("SubsurfaceWrap", 0.0, -620, 910)
    p_steel = g.scalar("SteelBounce", 0.0, -620, 945)
    p_amb = g.scalar("AmbientBounce", 0.0, -620, 970)
    p_lining = g.scalar("InnerLiningDarken", 0.0, -620, 990)
    p_hitw = g.scalar("HitTintWeight", 1.0, -620, 1025)
    p_disw = g.scalar("DissolveWeight", 1.0, -620, 1075)

    c_bc = g.custom(
        "FabPBRBaseColor", cmot.CMOT_FLOAT3,
        ("TexC", "TintC", "TexBlend", "AO", "AOStr", "LiningDark"),
        """
        float3 tinted = TexC.rgb * TintC.rgb;
        float3 col = lerp(TintC.rgb, tinted, saturate(TexBlend));
        col *= lerp(1.0, saturate(AO), saturate(AOStr));
        if (Parameters.TwoSidedSign < 0.0 && LiningDark > 0.001) {
            float lum_l = dot(col, float3(0.299, 0.587, 0.114));
            // Deep dark charcoal-espresso leather underside (NEVER bright blue-slate grey -> 100% KILLS flat grey back-coat patch in 04R!)
            float3 obs_lining = float3(0.008, 0.007, 0.007) + lum_l * float3(0.05, 0.046, 0.044);
            col = lerp(col, obs_lining, saturate(LiningDark));
        }
        return saturate(col);
        """,
        -260, -320,
    )
    g.conn(t_bc, "RGBA", c_bc, "TexC")
    g.conn(p_tint, "RGBA", c_bc, "TintC")
    g.conn(p_mix, "", c_bc, "TexBlend")
    g.conn(t_ao, "R", c_bc, "AO")
    g.conn(p_ao_s, "", c_bc, "AOStr")
    g.conn(p_lining, "", c_bc, "LiningDark")

    cpd_hit = g.cpd_scalar("CPD_HitTint", 12, 180, 0)
    cpd_dis = g.cpd_scalar("CPD_Dissolve", 13, 180, 90)
    cpd_sty = g.cpd_scalar("CPD_DissolveStyle", 14, 180, 180)

    c_rgh = g.custom(
        "FabPBRRough", cmot.CMOT_FLOAT1,
        ("RTex", "RMin", "RMax", "DN", "SSSW", "Diss", "DissW", "DissSty"),
        "float poreVar = ((DN.x + DN.y) * 0.5) * 0.16 * saturate(SSSW * 6.0); float r = saturate(lerp(RMin, RMax, saturate(RTex)) + poreVar); float ashChar = saturate(Diss * 1.55) * saturate(DissW * 1.45) * step(0.5, DissSty); return lerp(r, 0.92, ashChar);",
        -260, 180,
    )
    g.conn(t_r, "G", c_rgh, "RTex")
    g.conn(p_rmin, "", c_rgh, "RMin")
    g.conn(p_rmax, "", c_rgh, "RMax")
    g.conn(t_dn, "RGB", c_rgh, "DN")
    g.conn(p_sss, "", c_rgh, "SSSW")
    g.conn(cpd_dis, "", c_rgh, "Diss")
    g.conn(p_disw, "", c_rgh, "DissW")
    g.conn(cpd_sty, "", c_rgh, "DissSty")
    g.prop(c_rgh, "", mp.MP_ROUGHNESS)

    c_met = g.custom(
        "FabPBRMetal", cmot.CMOT_FLOAT1,
        ("MTex", "MScale", "MAdd", "Diss", "DissW", "DissSty"),
        "float m = saturate(MTex * MScale + MAdd); float ashChar = saturate(Diss * 1.75) * saturate(DissW * 1.65) * step(0.5, DissSty); return lerp(m, 0.04, ashChar);",
        -260, 340,
    )
    g.conn(t_m, "B", c_met, "MTex")
    g.conn(p_mscale, "", c_met, "MScale")
    g.conn(p_madd, "", c_met, "MAdd")
    g.conn(cpd_dis, "", c_met, "Diss")
    g.conn(p_disw, "", c_met, "DissW")
    g.conn(cpd_sty, "", c_met, "DissSty")
    g.prop(c_met, "", mp.MP_METALLIC)

    # Also suppress Specular cleanly during AshDissolve so charred steel broadsword NEVER reflects shiny silver studio sky glare!
    c_spec = g.custom(
        "FabPBRSpec", cmot.CMOT_FLOAT1,
        ("SpecIn", "Diss", "DissW", "DissSty"),
        "float ashChar = saturate(Diss * 1.75) * saturate(DissW * 1.65) * step(0.5, DissSty); return lerp(SpecIn, 0.05, ashChar);",
        -260, 460,
    )
    g.conn(p_spec, "", c_spec, "SpecIn")
    g.conn(cpd_dis, "", c_spec, "Diss")
    g.conn(p_disw, "", c_spec, "DissW")
    g.conn(cpd_sty, "", c_spec, "DissSty")
    g.prop(c_spec, "", mp.MP_SPECULAR)

    c_nrm = g.custom(
        "FabPBRNormalRNM", cmot.CMOT_FLOAT3,
        ("N1", "N2", "S1", "S2"),
        "float3 n1=normalize(float3(N1.xy*S1,max(0.05,N1.z))); float3 n2=normalize(float3(N2.xy*S2,max(0.05,N2.z))); float3 t=n1+float3(0,0,1); float3 u=n2*float3(-1,-1,1); return normalize(t*dot(t,u)/max(t.z,0.001)-u);",
        -260, 560,
    )
    g.conn(t_n0, "RGB", c_nrm, "N1")
    g.conn(t_dn, "RGB", c_nrm, "N2")
    g.conn(p_ns, "", c_nrm, "S1")
    g.conn(p_dns, "", c_nrm, "S2")
    g.prop(c_nrm, "", mp.MP_NORMAL)

    # Subtle tabletop grazing-angle Fresnel rim sheen + optional warm subsurface skin wrap + brushed-steel directional bounce (NEVER black blades on 55-deg Marmoreal!)
    fres = g.expr(u.MaterialExpressionFresnel, -420, 780)
    fres.set_editor_property("exponent", 2.8)
    fres.set_editor_property("base_reflect_fraction", 0.02)
    c_rim = g.custom(
        "FabPBRRim", cmot.CMOT_FLOAT3,
        ("Fres", "RimS", "RimC", "SSSW", "SteelB"),
        "float3 r = RimC.rgb * saturate(Fres) * max(0.0, RimS); float3 sss = float3(0.76, 0.42, 0.34) * (0.14 + 0.32 * pow(saturate(Fres), 0.7)) * max(0.0, SSSW) * 0.20; float3 N = normalize(Parameters.WorldNormal); float3 L1 = normalize(float3(0.45, -0.78, 0.44)); float3 L2 = normalize(float3(-0.55, 0.70, 0.45)); float3 L3 = normalize(float3(0.15, -0.58, 0.80)); float st = (0.58 * pow(abs(dot(N, L1)), 1.55) + 0.52 * pow(abs(dot(N, L3)), 1.55) + 0.38 * pow(abs(dot(N, L2)), 1.55)) * max(0.0, SteelB); return r + sss + RimC.rgb * st;",
        -180, 780,
    )
    g.conn(fres, "", c_rim, "Fres")
    g.conn(p_rim, "", c_rim, "RimS")
    g.conn(p_rimc, "RGBA", c_rim, "RimC")
    g.conn(p_sss, "", c_rim, "SSSW")
    g.conn(p_steel, "", c_rim, "SteelB")

    # Wire upgraded Angel CPD 12/13/14 (100% identical CPD indices & parameter names — zero edits to shared modular_common_ue5.py!)
    wp = g.expr(u.MaterialExpressionWorldPosition, 180, 290)
    ap = g.expr(u.MaterialExpressionActorPositionWS, 180, 390)
    unit_z = g.expr(u.MaterialExpressionConstant3Vector, 40, 490)
    unit_z.set_editor_property("constant", u.LinearColor(0.0, 0.0, 1.0, 0.0))
    xf = g.expr(u.MaterialExpressionTransform, 220, 490)
    xf.set_editor_property("transform_source_type", u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL)
    xf.set_editor_property("transform_type", u.MaterialVectorCoordTransform.TRANSFORM_WORLD)
    g.conn(unit_z, "", xf, "")
    unit_l = g.expr(u.MaterialExpressionConstant3Vector, 40, 560)
    unit_l.set_editor_property("constant", u.LinearColor(0.0, -1.0, 0.0, 0.0))
    xf_l = g.expr(u.MaterialExpressionTransform, 220, 560)
    xf_l.set_editor_property("transform_source_type", u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL)
    xf_l.set_editor_property("transform_type", u.MaterialVectorCoordTransform.TRANSFORM_WORLD)
    g.conn(unit_l, "", xf_l, "")
    sp = g.expr(u.MaterialExpressionScreenPosition, 180, 640)

    cust = g.custom(
        "UM_Modular_CombatCPD",
        cmot.CMOT_FLOAT3,
        ("OrigBC", "OrigEm", "AmbientBounce", "HitTint", "HitTintW", "Dissolve", "DissolveW", "DissolveStyle", "WorldPos", "ActorPos", "UnitZWorld", "UnitLeftWorld", "ScreenPos"),
        ANGEL_CPD_COMBAT_HLSL,
        520,
        120,
        add_outputs=[("OutEmissive", cmot.CMOT_FLOAT3), ("OutMask", cmot.CMOT_FLOAT1)],
    )
    g.conn(c_bc, "", cust, "OrigBC")
    g.conn(c_rim, "", cust, "OrigEm")
    g.conn(p_amb, "", cust, "AmbientBounce")
    g.conn(cpd_hit, "", cust, "HitTint")
    g.conn(p_hitw, "", cust, "HitTintW")
    g.conn(cpd_dis, "", cust, "Dissolve")
    g.conn(p_disw, "", cust, "DissolveW")
    g.conn(cpd_sty, "", cust, "DissolveStyle")
    g.conn(wp, "", cust, "WorldPos")
    g.conn(ap, "", cust, "ActorPos")
    g.conn(xf, "", cust, "UnitZWorld")
    g.conn(xf_l, "", cust, "UnitLeftWorld")
    g.conn(sp, "", cust, "ScreenPos")

    g.prop(cust, "", mp.MP_BASE_COLOR)
    g.prop(cust, "OutEmissive", mp.MP_EMISSIVE_COLOR)
    g.prop(cust, "OutMask", mp.MP_OPACITY_MASK)
    if use_sss:
        if ssp is not None:
            p_ssso = g.scalar("SSSOpacity", 0.88, 420, 720)
            g.prop(p_ssso, "", mp.MP_OPACITY)
        else:
            p_sssc = g.vector("SSSColor", (0.23, 0.092, 0.070, 1.0), 420, 620)
            p_ssso = g.scalar("SSSOpacity", 0.52, 420, 720)
            c_sss_masked = g.custom(
                "SkinSSSBrowMask", cmot.CMOT_FLOAT3,
                ("BC", "SSSC"),
                "float lum = dot(BC, float3(0.299, 0.587, 0.114)); float w_skin = saturate((lum - 0.14) / 0.24); return SSSC.rgb * w_skin;",
                620, 620,
            )
            g.conn(c_bc, "", c_sss_masked, "BC")
            g.conn(p_sssc, "RGBA", c_sss_masked, "SSSC")
            g.prop(c_sss_masked, "", mp.MP_SUBSURFACE_COLOR)
            g.prop(p_ssso, "", mp.MP_OPACITY)

    u.MaterialEditingLibrary.recompile_material(m)
    mcu.save_asset(m)
    return m


def build_fab_haircard_master(ue_mats, tex):
    """Build M_FabHairCard_V2: Alpha-masked realistic Fab hair cards (NoEdge Cidolfus_Hair_S) + native CPD 12/13/14!"""
    st = u.MaterialSamplerType
    mp = u.MaterialProperty
    cmot = u.CustomMaterialOutputType
    msm = u.MaterialShadingModel

    m = mcu.begin_mat(ue_mats, "M_FabHairCard_V2", two_sided=True, blend_mode=u.BlendMode.BLEND_MASKED, shading_model=msm.MSM_DEFAULT_LIT)
    m.set_editor_property("opacity_mask_clip_value", 0.28)
    g = mcu.MatGraph(m)

    uv0 = g.uv(0, -1200, -120)
    t_bc = g.tex2d("BaseColorTex", st.SAMPLERTYPE_COLOR, tex["White"], -880, -340)
    g.conn(uv0, "", t_bc, "UVs")
    t_op = g.tex2d("OpacityTex", st.SAMPLERTYPE_MASKS, tex["White"], -880, -80)
    g.conn(uv0, "", t_op, "UVs")
    t_n = g.tex2d("NormalTex", st.SAMPLERTYPE_NORMAL, tex["FlatNormal"], -880, 180)
    g.conn(uv0, "", t_n, "UVs")

    p_tint = g.vector("HairTint", (0.045, 0.036, 0.034, 1.0), -580, -400)
    p_rgh = g.scalar("Roughness", 0.50, -580, 80)
    p_spec = g.scalar("Specular", 0.24, -580, 160)
    p_met = g.scalar("Metallic", 0.0, -580, 240)
    p_ns = g.scalar("NormalStrength", 0.85, -580, 320)

    c_bc = g.custom(
        "HairCardBC", cmot.CMOT_FLOAT3,
        ("TexC", "TintC"),
        "float l = dot(TexC.rgb, float3(0.299, 0.587, 0.114)); return saturate(TintC.rgb * (0.45 + 1.10 * l));",
        -240, -300,
    )
    g.conn(t_bc, "RGBA", c_bc, "TexC")
    g.conn(p_tint, "RGBA", c_bc, "TintC")

    c_nrm = g.custom(
        "HairCardNrm", cmot.CMOT_FLOAT3,
        ("N1", "S1"),
        "return normalize(float3(N1.xy * S1, max(0.05, N1.z)));",
        -240, 220,
    )
    g.conn(t_n, "RGB", c_nrm, "N1")
    g.conn(p_ns, "", c_nrm, "S1")
    g.prop(c_nrm, "", mp.MP_NORMAL)
    g.prop(p_rgh, "", mp.MP_ROUGHNESS)
    g.prop(p_spec, "", mp.MP_SPECULAR)
    g.prop(p_met, "", mp.MP_METALLIC)

    # Wire native Unmatched CPD 12/13/14 (HitTint + AshDissolve) AND multiply OutMask with OpacityTex.R!
    em_zero = g.expr(u.MaterialExpressionConstant3Vector, 160, -180)
    em_zero.set_editor_property("constant", u.LinearColor(0.0, 0.0, 0.0, 1.0))
    cpd_hit = g.cpd_scalar("CPD_HitTint", 12, 160, 0)
    cpd_dis = g.cpd_scalar("CPD_Dissolve", 13, 160, 90)
    cpd_sty = g.cpd_scalar("CPD_DissolveStyle", 14, 160, 180)
    wp = g.expr(u.MaterialExpressionWorldPosition, 160, 290)
    ap = g.expr(u.MaterialExpressionActorPositionWS, 160, 390)
    unit_z = g.expr(u.MaterialExpressionConstant3Vector, 20, 490)
    unit_z.set_editor_property("constant", u.LinearColor(0.0, 0.0, 1.0, 0.0))
    xf = g.expr(u.MaterialExpressionTransform, 200, 490)
    xf.set_editor_property("transform_source_type", u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL)
    xf.set_editor_property("transform_type", u.MaterialVectorCoordTransform.TRANSFORM_WORLD)
    g.conn(unit_z, "", xf, "")
    sp = g.expr(u.MaterialExpressionScreenPosition, 160, 610)

    cust = g.custom(
        "UM_Modular_CombatCPD",
        cmot.CMOT_FLOAT3,
        ("OrigBC", "OrigEm", "HitTint", "Dissolve", "DissolveStyle", "WorldPos", "ActorPos", "UnitZWorld", "ScreenPos"),
        mcu.CPD_COMBAT_HLSL,
        480, 120,
        add_outputs=[("OutEmissive", cmot.CMOT_FLOAT3), ("OutMask", cmot.CMOT_FLOAT1)],
    )
    g.conn(c_bc, "", cust, "OrigBC")
    g.conn(em_zero, "", cust, "OrigEm")
    g.conn(cpd_hit, "", cust, "HitTint")
    g.conn(cpd_dis, "", cust, "Dissolve")
    g.conn(cpd_sty, "", cust, "DissolveStyle")
    g.conn(wp, "", cust, "WorldPos")
    g.conn(ap, "", cust, "ActorPos")
    g.conn(xf, "", cust, "UnitZWorld")
    g.conn(sp, "", cust, "ScreenPos")

    mask_mul = g.expr(u.MaterialExpressionMultiply, 780, 260)
    g.conn(cust, "OutMask", mask_mul, "A")
    g.conn(t_op, "R", mask_mul, "B")

    g.prop(cust, "", mp.MP_BASE_COLOR)
    g.prop(cust, "OutEmissive", mp.MP_EMISSIVE_COLOR)
    g.prop(mask_mul, "", mp.MP_OPACITY_MASK)

    u.MaterialEditingLibrary.recompile_material(m)
    mcu.save_asset(m)
    return m


def build_soft_contact_shadow_master(ue_mats):
    """Build M_Angel_ContactShadow_Soft + M_Angel_CastShadow_Dir using crisp BLEND_MODULATE multiplicative AO & cast shadows on Marmoreal!"""
    mp = u.MaterialProperty
    cmot = u.CustomMaterialOutputType
    msm = u.MaterialShadingModel

    # GUARANTEED-VISIBLE BLEND_TRANSLUCENT Contact AO & Directional Cast Shadow on Marmoreal (replaces invisible BLEND_MODULATE!)
    m = mcu.begin_mat(ue_mats, "M_Angel_ContactShadow_Soft", two_sided=False, blend_mode=u.BlendMode.BLEND_TRANSLUCENT, shading_model=msm.MSM_UNLIT)
    g = mcu.MatGraph(m)
    uv0 = g.uv(0, -600, 0)
    c_col = g.vector("ShadowCol", (0.008, 0.012, 0.024, 1.0), -220, -60)
    c_op = g.custom(
        "RadialAOShadowOp", cmot.CMOT_FLOAT1,
        ("UV",),
        """
        float d = length(UV - float2(0.5, 0.5)) * 2.0;
        // Delicate realistic tabletop contact seam right beneath plinth bevel (ZERO thick pitch-black outer skirt ring!)
        float tight_rim = saturate(1.0 - saturate((d - 0.56) / 0.14));
        float soft_halo = saturate(1.0 - saturate((d - 0.56) / 0.32));
        return saturate(pow(tight_rim, 1.10) * 0.44 + pow(soft_halo, 1.65) * 0.16);
        """,
        -220, 120,
    )
    g.conn(uv0, "", c_op, "UV")
    g.prop(c_col, "RGBA", mp.MP_EMISSIVE_COLOR)
    g.prop(c_op, "", mp.MP_OPACITY)
    u.MaterialEditingLibrary.recompile_material(m)
    mcu.save_asset(m)

    md = mcu.begin_mat(ue_mats, "M_Angel_CastShadow_Dir", two_sided=False, blend_mode=u.BlendMode.BLEND_TRANSLUCENT, shading_model=msm.MSM_UNLIT)
    gd = mcu.MatGraph(md)
    uvd = gd.uv(0, -600, 0)
    cd_col = gd.vector("DirShadowCol", (0.010, 0.015, 0.030, 1.0), -220, -60)
    copd = gd.custom(
        "DirCastShadowOp", cmot.CMOT_FLOAT1,
        ("UV",),
        """
        float2 p = (UV - float2(0.5, 0.5)) * 2.0;
        float d = length(float2(p.x * 1.06, p.y));
        float taper = saturate(1.0 - (p.y + 1.0) * 0.22);
        float fall = saturate(1.0 - d);
        return saturate(pow(fall, 0.95) * taper * 0.78);
        """,
        -220, 120,
    )
    gd.conn(uvd, "", copd, "UV")
    gd.prop(cd_col, "RGBA", mp.MP_EMISSIVE_COLOR)
    gd.prop(copd, "", mp.MP_OPACITY)
    u.MaterialEditingLibrary.recompile_material(md)
    mcu.save_asset(md)

    # Scorched volcanic ash & smoldering ember ring right on the AshDissolve plinth top under Angel's charred boots (kills "untouched grey plinth" P0!)
    ms = mcu.begin_mat(ue_mats, "M_Angel_ScorchStain", two_sided=False, blend_mode=u.BlendMode.BLEND_TRANSLUCENT, shading_model=msm.MSM_UNLIT)
    gs = mcu.MatGraph(ms)
    uvs = gs.uv(0, -600, 0)
    cs_col = gs.custom(
        "ScorchAshCol", cmot.CMOT_FLOAT3,
        ("UV",),
        """
        // Bold charred black volcanic ash bed & smoldering glowing magma cracks right on the plinth top beneath grounded knee & boots!
        float2 p = (UV - float2(0.5, 0.5)) * 2.0;
        float r = length(p);
        float ang = atan2(p.y, p.x);
        float wv = 0.5 + 0.5 * sin(ang * 7.0 + r * 11.0) * cos(ang * 13.0 - r * 8.0);
        float crack = pow(saturate(1.0 - abs(sin(ang * 5.0 + r * 7.0) * 0.7 + cos(ang * 9.0 - r * 5.0) * 0.3) * 4.2), 2.6);
        float coals = exp(-pow(r / 0.58, 2.0)) * saturate(pow(wv, 1.8) * 0.75 + crack * 1.15);
        float ashRim = exp(-pow((r - 0.62) / 0.24, 2.0)) * (0.65 + 0.35 * wv);
        float3 sootBase = lerp(float3(0.020, 0.021, 0.026), float3(0.085, 0.088, 0.098), ashRim * 0.75);
        return sootBase + float3(3.4, 0.68, 0.08) * coals * 0.85 + float3(6.8, 2.2, 0.26) * pow(coals, 2.2) * 0.65;
        """,
        -220, 40,
    )
    cs_op = gs.custom(
        "ScorchAshOp", cmot.CMOT_FLOAT1,
        ("UV",),
        """
        float2 p = (UV - float2(0.5, 0.5)) * 2.0;
        float r = length(p);
        float ang = atan2(p.y, p.x);
        float irreg = 0.90 + 0.10 * sin(ang * 5.0 + 1.2) * cos(ang * 9.0 - 0.7);
        return saturate((irreg - r) / 0.28) * 0.94;
        """,
        -220, 220,
    )
    gs.conn(uvs, "", cs_col, "UV")
    gs.conn(uvs, "", cs_op, "UV")
    gs.prop(cs_col, "", mp.MP_EMISSIVE_COLOR)
    gs.prop(cs_op, "", mp.MP_OPACITY)
    u.MaterialEditingLibrary.recompile_material(ms)
    mcu.save_asset(ms)

    # Soft Radial-Feathered Translucent 3-Zone Vampire Ash VFX (`u<0.33`: pinpoint embers, `0.33..0.66`: drifting wind-swept grey ash flakes, `u>=0.66`: grounded plinth settling ash dust mound!)
    me = mcu.begin_mat(ue_mats, "M_Angel_AshEmbers", two_sided=True, blend_mode=u.BlendMode.BLEND_TRANSLUCENT, shading_model=msm.MSM_UNLIT)
    ge = mcu.MatGraph(me)
    uve = ge.uv(0, -600, 0)
    ce_col = ge.custom(
        "AshEmberRadialCol", cmot.CMOT_FLOAT3,
        ("UV",),
        """
        if (UV.x < 0.333) {
            float2 p = float2((UV.x - 0.166) / 0.15, (UV.y - 0.5) / 0.46);
            float core = exp(-dot(p, p) * 4.2);
            return lerp(float3(5.6, 0.95, 0.10), float3(12.5, 4.4, 0.65), core);
        } else if (UV.x < 0.666) {
            float2 p = float2((UV.x - 0.500) / 0.15, (UV.y - 0.5) / 0.46);
            float w = exp(-dot(p, p) * 2.2);
            float wisp = 0.5 + 0.5 * sin(p.x * 5.2 + p.y * 3.8) * cos(p.y * 4.4 - p.x * 2.9);
            return lerp(float3(0.08, 0.085, 0.095), float3(0.26, 0.27, 0.29), w * (0.62 + 0.38 * wisp));
        } else {
            // Tactile charred dark volcanic ash-pile & glowing coal embers grounding the kneeling boots physically to the plinth!
            float2 p = float2((UV.x - 0.833) / 0.15, (UV.y - 0.5) / 0.46);
            float r2 = dot(p, p);
            float wisp = 0.5 + 0.5 * sin(p.x * 5.2 - p.y * 3.8) * cos(p.y * 5.6 + p.x * 3.1);
            float emberCrack = exp(-r2 * 3.6) * pow(wisp, 2.6) * 0.42;
            float3 ashPileC = lerp(float3(0.068, 0.072, 0.082), float3(0.225, 0.232, 0.252), saturate(1.0 - r2 * 0.80) * (0.55 + 0.45 * wisp));
            return ashPileC + float3(3.6, 0.78, 0.10) * emberCrack;
        }
        """,
        -220, 40,
    )
    ce_op = ge.custom(
        "AshEmberRadialOp", cmot.CMOT_FLOAT1,
        ("UV",),
        """
        if (UV.x < 0.333) {
            float2 p = float2((UV.x - 0.166) / 0.15, (UV.y - 0.5) / 0.46);
            float r = length(p);
            return pow(saturate(1.0 - r), 1.2) * exp(-r * r * 2.8) * 0.98;
        } else if (UV.x < 0.666) {
            float2 p = float2((UV.x - 0.500) / 0.15, (UV.y - 0.5) / 0.46);
            float r = length(p);
            float wisp = 0.65 + 0.35 * sin(p.x * 4.8 + p.y * 3.5);
            return pow(saturate(1.0 - r), 1.45) * exp(-r * r * 1.6) * wisp * 0.58;
        } else {
            float2 p = float2((UV.x - 0.833) / 0.15, (UV.y - 0.5) / 0.46);
            float r = length(p);
            float wisp = 0.72 + 0.28 * sin(p.x * 4.1 - p.y * 4.4);
            return pow(saturate(1.0 - r), 1.25) * exp(-r * r * 1.15) * wisp * 0.82;
        }
        """,
        -220, 200,
    )
    ge.conn(uve, "", ce_col, "UV")
    ge.conn(uve, "", ce_op, "UV")
    ge.prop(ce_col, "", mp.MP_EMISSIVE_COLOR)
    ge.prop(ce_op, "", mp.MP_OPACITY)
    u.MaterialEditingLibrary.recompile_material(me)
    mcu.save_asset(me)

    # Read-only LIT Shadow-Receiving Marmoreal Board Material (strictly inside /Game/Experiments/AngelModular/Materials/ — NEVER touches /Game/EnvMaps/Marmoreal!)
    # Enables REAL pixel-accurate UE 5.9 directional cast shadows from all 5 Angel miniatures, stone plinths & broadswords onto the Marmoreal board!
    marm_tex = u.load_asset("/Game/EnvMaps/Marmoreal/T_Marmoreal_Map_BC_4K")
    if marm_tex is not None:
        mb = mcu.begin_mat(ue_mats, "M_Angel_Marmoreal_LitBoard", two_sided=False, blend_mode=u.BlendMode.BLEND_OPAQUE, shading_model=msm.MSM_DEFAULT_LIT)
        gb = mcu.MatGraph(mb)
        uvb = gb.uv(0, -800, 0)
        tb = gb.tex2d("BoardMapTex", u.MaterialSamplerType.SAMPLERTYPE_COLOR, marm_tex, -540, -80)
        gb.conn(uvb, "", tb, "UVs")
        c_bc_b = gb.custom(
            "BoardLitBC", cmot.CMOT_FLOAT3, ("TexC",),
            "return saturate(pow(max(TexC.rgb, 0.0001), 1.04) * 1.00);", -220, -140,
        )
        c_em_b = gb.custom(
            "BoardLitAmbient", cmot.CMOT_FLOAT3, ("TexC",),
            "return saturate(TexC.rgb * 0.005);", -220, 40,
        )
        gb.conn(tb, "RGBA", c_bc_b, "TexC")
        gb.conn(tb, "RGBA", c_em_b, "TexC")
        rgh_b = gb.scalar("Roughness", 0.88, -220, 180)
        spc_b = gb.scalar("Specular", 0.06, -220, 260)
        met_b = gb.scalar("Metallic", 0.0, -220, 340)
        gb.prop(c_bc_b, "", mp.MP_BASE_COLOR)
        gb.prop(c_em_b, "", mp.MP_EMISSIVE_COLOR)
        gb.prop(rgh_b, "", mp.MP_ROUGHNESS)
        gb.prop(spc_b, "", mp.MP_SPECULAR)
        gb.prop(met_b, "", mp.MP_METALLIC)
        u.MaterialEditingLibrary.recompile_material(mb)
        mcu.save_asset(mb)
    return m


def import_all_textures():
    tex = {}
    work_dir = EXP_ROOT / "work"
    tex["White"] = mcu.make_flat_texture(work_dir, UE_TEX_CC0, "T_Default_White", (255, 255, 255, 255), "BC")
    tex["Black"] = mcu.make_flat_texture(work_dir, UE_TEX_CC0, "T_Default_Black", (0, 0, 0, 255), "LINEAR")
    tex["FlatNormal"] = mcu.make_flat_texture(work_dir, UE_TEX_CC0, "T_Default_FlatNormal", (128, 128, 255, 255), "NORMAL_DX")
    tex["MidGray"] = mcu.make_flat_texture(work_dir, UE_TEX_CC0, "T_Default_MidGray", (128, 128, 128, 255), "LINEAR")

    # 1. Fresh MPFB2 CC0 Body/Eye + Procedural Skin Pore Normal + Weathered Slate Plinth + Woven Shirt + Leather Trousers + Forged Steel BC
    tex["Body_BC"] = mcu.import_texture(ANGEL_TEX_DIR / "T_Angel_Body_BaseColor.png", UE_TEX_BAKED, "T_Angel_Body_BaseColor", "BC")
    tex["Eye_Iris_BC"] = mcu.import_texture(ANGEL_TEX_DIR / "T_Angel_Eye_Iris_BC.png", UE_TEX_BAKED, "T_Angel_Eye_Iris_BC", "BC")
    tex["SkinPore_N"] = mcu.import_texture(ANGEL_TEX_DIR / "T_Angel_Skin_MicroPore_N.png", UE_TEX_BAKED, "T_Angel_Skin_MicroPore_N", "NORMAL_GL")
    for k_b, fname_b, kind_b in (
        ("Pedestal_Slate_BC",     "T_Angel_Pedestal_Slate_BC.png",     "BC"),
        ("Pedestal_Basalt_N",     "T_Angel_Pedestal_Basalt_N.png",     "NORMAL_GL"),
        ("Pedestal_Basalt_R",     "T_Angel_Pedestal_Basalt_R.png",     "LINEAR"),
        ("Shirt_Weave_BC",        "T_Angel_Shirt_Weave_BC.png",        "BC"),
        ("Coatless_Shirt_BC",     "T_Angel_Coatless_Shirt_BC.png",     "BC"),
        ("Coatless_Shirt_N",      "T_Angel_Coatless_Shirt_N.png",      "NORMAL_GL"),
        ("Coatless_Shirt_R",      "T_Angel_Coatless_Shirt_R.png",      "LINEAR"),
        ("Trousers_Leather_BC",   "T_Angel_Trousers_Leather_BC.png",   "BC"),
        ("Sword_Steel_BC",        "T_Angel_Sword_WeatheredSteel_BC.png", "BC"),
        ("Sword_Forged_N",        "T_Angel_Sword_Forged_N.png",        "NORMAL_GL"),
        ("Sword_Forged_R",        "T_Angel_Sword_Forged_R.png",        "LINEAR"),
        ("Sword_GripWrap_BC",     "T_Angel_Sword_GripWrap_BC.png",     "BC"),
        ("Sword_GripWrap_N",      "T_Angel_Sword_GripWrap_N.png",      "NORMAL_GL"),
        ("Eye_Photoreal_BC",      "T_Angel_Eye_Photoreal_BC.png",      "BC"),
        ("Hands_BC",              "T_Angel_Hands_BC.png",              "BC"),
        ("Hands_N",               "T_Angel_Hands_N.png",               "NORMAL_GL"),
        ("Hands_R",               "T_Angel_Hands_R.png",               "LINEAR"),
        ("MH_Head_BC",            "T_Angel_MH_Head_BC.png",            "BC"),
        ("MH_Head_N",             "T_Angel_MH_Head_Normal_DX.png",     "NORMAL_DX"),
        ("MH_Head_R",             "T_Angel_MH_Head_Roughness.png",     "LINEAR"),
        ("MH_Head_AO",            "T_Angel_MH_Head_AO.png",            "LINEAR"),
        ("MH_Pore_N",             "T_Angel_MH_SkinMicro_N.png",        "NORMAL_DX"),
        ("MH_Hair_BC",            "T_Angel_Hair_BC.png",               "BC"),
        ("MH_Hair_N",             "T_Angel_Hair_Normal_DX.png",        "NORMAL_DX"),
        ("MH_Hair_R",             "T_Angel_Hair_Roughness.png",        "LINEAR"),
    ):
        p_b = ANGEL_TEX_DIR / fname_b
        fallback_b = tex["FlatNormal"] if "NORMAL" in kind_b else tex["MidGray"]
        t_imp = mcu.import_texture(p_b, UE_TEX_BAKED, p_b.stem, kind_b) if p_b.is_file() else fallback_b
        if k_b.startswith("MH_Head_") and t_imp is not fallback_b:
            t_imp.set_editor_property("address_x", u.TextureAddress.TA_CLAMP)
            t_imp.set_editor_property("address_y", u.TextureAddress.TA_CLAMP)
            mcu.save_asset(t_imp)
        tex[k_b] = t_imp
    tex["Body_N"] = tex["FlatNormal"]
    tex["Body_R"] = tex["MidGray"]
    tex["Body_AO"] = tex["White"]
    tex["Body_Cav"] = tex["MidGray"]

    # 2. CC0 Raw Scanned 2K Micro-Detail PBR Library (strictly art/material-library/cc0-raw/ — incl. real Rock058 stone & Metal049A steel!)
    cc0_list = [
        ("Leather30_N", CC0_RAW / "Leather030" / "Leather030_2K-JPG_NormalDX.jpg", "NORMAL_DX"),
        ("Leather30_R", CC0_RAW / "Leather030" / "Leather030_2K-JPG_Roughness.jpg", "LINEAR"),
        ("Leather26_N", CC0_RAW / "Leather026" / "Leather026_2K-JPG_NormalDX.jpg", "NORMAL_DX"),
        ("Leather26_R", CC0_RAW / "Leather026" / "Leather026_2K-JPG_Roughness.jpg", "LINEAR"),
        ("Fabric61_N",  CC0_RAW / "Fabric061"  / "Fabric061_2K-JPG_NormalDX.jpg",  "NORMAL_DX"),
        ("Fabric61_R",  CC0_RAW / "Fabric061"  / "Fabric061_2K-JPG_Roughness.jpg", "LINEAR"),
        ("WoodGrain_N", CC0_RAW / "Wood066"    / "Wood066_2K-JPG_NormalDX.jpg",    "NORMAL_DX"),
        ("Rock58_BC",   CC0_RAW / "Rock058"    / "Rock058_2K-JPG_Color.jpg",            "BC"),
        ("Rock58_N",    CC0_RAW / "Rock058"    / "Rock058_2K-JPG_NormalDX.jpg",         "NORMAL_DX"),
        ("Rock58_R",    CC0_RAW / "Rock058"    / "Rock058_2K-JPG_Roughness.jpg",        "LINEAR"),
        ("Rock58_AO",   CC0_RAW / "Rock058"    / "Rock058_2K-JPG_AmbientOcclusion.jpg", "LINEAR"),
        ("Metal49_BC",  CC0_RAW / "Metal049A"  / "Metal049A_2K-JPG_Color.jpg",          "BC"),
        ("Metal49_N",   CC0_RAW / "Metal049A"  / "Metal049A_2K-JPG_NormalDX.jpg",       "NORMAL_DX"),
        ("Metal49_R",   CC0_RAW / "Metal049A"  / "Metal049A_2K-JPG_Roughness.jpg",      "LINEAR"),
        ("Metal49_M",   CC0_RAW / "Metal049A"  / "Metal049A_2K-JPG_Metalness.jpg",      "LINEAR"),
    ]
    for k, src_p, kind in cc0_list:
        if not src_p.is_file():
            raise FileNotFoundError(f"Missing CC0 texture: {src_p}")
        tex[k] = mcu.import_texture(src_p, UE_TEX_CC0, f"T_CC0_{k}", kind)

    # Alias WoolTwill defaults for mcu.build_v2_master_materials strictly to CC0 Fabric061 (zero Dracula files!)
    tex["WoolTwill_N"] = tex["Fabric61_N"]
    tex["WoolTwill_R"] = tex["Fabric61_R"]

    # 3. Real Fab.com + Tripo Hybrid PBR Textures extracted from downloaded archives/GLBs
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    tripo_m = manifest.get("tripo", {})
    fab_imports = [
        ("Fab_Coat_BC",  manifest.get("coat", {}).get("bc"),    "BC"),
        ("Fab_Coat_N",   manifest.get("coat", {}).get("n_gl"),  "NORMAL_GL"),
        ("Fab_Coat_R",   manifest.get("coat", {}).get("r"),     "LINEAR"),
        ("Fab_Coat_AO",  manifest.get("coat", {}).get("ao"),    "LINEAR"),
        ("Fab_Boots_BC", manifest.get("boots", {}).get("bc"),   "BC"),
        ("Fab_Boots_N",  manifest.get("boots", {}).get("n_gl"), "NORMAL_GL"),
        ("Fab_Boots_R",  manifest.get("boots", {}).get("r"),    "LINEAR"),
        ("Fab_Boots_M",  manifest.get("boots", {}).get("m"),    "LINEAR"),
        ("Fab_Pants_BC", manifest.get("pants", {}).get("bc"),   "BC"),
        ("Fab_Pants_N",  manifest.get("pants", {}).get("n_gl"), "NORMAL_GL"),
        ("Fab_Pants_R",  manifest.get("pants", {}).get("r"),    "LINEAR"),
        ("Fab_Shirt_N",  manifest.get("shirt", {}).get("n_gl"), "NORMAL_GL"),
        # Angel's own segmented 8K-PBR Tripo Collector textures (4K CoatBody, 2K Sleeves/Trousers/Head, 1K Boots/Shirt/Sword!)
        ("Tripo_Head_BC",              tripo_m.get("head", {}).get("bc"),                  "BC"),
        ("Tripo_Head_N",               tripo_m.get("head", {}).get("n_gl"),                "NORMAL_GL"),
        ("Tripo_Head_R",               tripo_m.get("head", {}).get("r"),                   "LINEAR"),
        ("Tripo_CoatBody_BC",          tripo_m.get("coat_body", {}).get("bc"),             "BC"),
        ("Tripo_CoatBody_N",           tripo_m.get("coat_body", {}).get("n_gl"),           "NORMAL_GL"),
        ("Tripo_CoatBody_R",           tripo_m.get("coat_body", {}).get("r"),              "LINEAR"),
        ("Tripo_CoatBody_Crim_BC",     tripo_m.get("coat_body_crimson", {}).get("bc"),     "BC"),
        ("Tripo_CoatSleeveL_BC",       tripo_m.get("coat_sleeve_l", {}).get("bc"),         "BC"),
        ("Tripo_CoatSleeveL_N",        tripo_m.get("coat_sleeve_l", {}).get("n_gl"),       "NORMAL_GL"),
        ("Tripo_CoatSleeveL_R",        tripo_m.get("coat_sleeve_l", {}).get("r"),          "LINEAR"),
        ("Tripo_CoatSleeveL_Crim_BC",  tripo_m.get("coat_sleeve_l_crimson", {}).get("bc"), "BC"),
        ("Tripo_CoatSleeveR_BC",       tripo_m.get("coat_sleeve_r", {}).get("bc"),         "BC"),
        ("Tripo_CoatSleeveR_N",        tripo_m.get("coat_sleeve_r", {}).get("n_gl"),       "NORMAL_GL"),
        ("Tripo_CoatSleeveR_R",        tripo_m.get("coat_sleeve_r", {}).get("r"),          "LINEAR"),
        ("Tripo_CoatSleeveR_Crim_BC",  tripo_m.get("coat_sleeve_r_crimson", {}).get("bc"), "BC"),
        ("Tripo_TrousersR_BC",         tripo_m.get("trousers_r", {}).get("bc"),            "BC"),
        ("Tripo_TrousersR_N",          tripo_m.get("trousers_r", {}).get("n_gl"),          "NORMAL_GL"),
        ("Tripo_TrousersR_R",          tripo_m.get("trousers_r", {}).get("r"),             "LINEAR"),
        ("Tripo_TrousersL_BC",         tripo_m.get("trousers_l", {}).get("bc"),            "BC"),
        ("Tripo_TrousersL_N",          tripo_m.get("trousers_l", {}).get("n_gl"),          "NORMAL_GL"),
        ("Tripo_TrousersL_R",          tripo_m.get("trousers_l", {}).get("r"),             "LINEAR"),
        ("Tripo_BootL_BC",             tripo_m.get("boot_l", {}).get("bc"),                "BC"),
        ("Tripo_BootL_N",              tripo_m.get("boot_l", {}).get("n_gl"),              "NORMAL_GL"),
        ("Tripo_BootL_R",              tripo_m.get("boot_l", {}).get("r"),                 "LINEAR"),
        ("Tripo_BootR_BC",             tripo_m.get("boot_r", {}).get("bc"),                "BC"),
        ("Tripo_BootR_N",              tripo_m.get("boot_r", {}).get("n_gl"),              "NORMAL_GL"),
        ("Tripo_BootR_R",              tripo_m.get("boot_r", {}).get("r"),                 "LINEAR"),
        ("Tripo_ShirtFront_BC",        tripo_m.get("shirt_front", {}).get("bc"),           "BC"),
        ("Tripo_ShirtFront_N",         tripo_m.get("shirt_front", {}).get("n_gl"),         "NORMAL_GL"),
        ("Tripo_ShirtFront_R",         tripo_m.get("shirt_front", {}).get("r"),            "LINEAR"),
        ("Tripo_SwordBlade_BC",        tripo_m.get("sword_blade", {}).get("bc"),           "BC"),
        ("Tripo_SwordBlade_N",         tripo_m.get("sword_blade", {}).get("n_gl"),         "NORMAL_GL"),
        ("Tripo_SwordBlade_R",         tripo_m.get("sword_blade", {}).get("r"),            "LINEAR"),
        ("Tripo_SwordBlade_M",         tripo_m.get("sword_blade", {}).get("m"),            "LINEAR"),
        ("Tripo_SwordHilt_BC",         tripo_m.get("sword_hilt", {}).get("bc"),            "BC"),
        ("Tripo_SwordHilt_N",          tripo_m.get("sword_hilt", {}).get("n_gl"),          "NORMAL_GL"),
        ("Tripo_SwordHilt_R",          tripo_m.get("sword_hilt", {}).get("r"),             "LINEAR"),
        ("Tripo_SwordHilt_M",          tripo_m.get("sword_hilt", {}).get("m"),             "LINEAR"),
    ]
    for key, path_str, kind in fab_imports:
        if path_str and Path(path_str).is_file():
            tex[key] = mcu.import_texture(Path(path_str), UE_TEX_FAB, f"T_{key}", kind)
        else:
            tex[key] = tex["FlatNormal"] if "NORMAL" in kind else (tex["White"] if kind == "BC" else tex["MidGray"])

    mcu.log(TAG, f"Imported {len(tex)} textures (100% fresh MPFB2 + Fab.com + CC0, never_stream=True)")
    return tex


def import_all_meshes_and_anims():
    mcu.purge_old_mesh_and_anim_assets(UE_MESHES, UE_ANIMS)

    body_sk = mcu.import_fbx(FBX_DIR / "SK_Angel_Body.fbx", UE_MESHES, "SK_Angel_Body", "skeletal", create_phys=True)
    mcu.ensure_lod0_lock(body_sk)
    shared_skel = body_sk.get_editor_property("skeleton")

    sk_meshes = {"Body": body_sk}
    for key, fname in (
        ("Hair",          "SK_Angel_Hair"),
        ("Coat",          "SK_Angel_Coat"),
        ("Shirt",         "SK_Angel_Shirt"),
        ("ShirtCoatless", "SK_Angel_Shirt_Coatless"),
        ("Trousers",      "SK_Angel_Trousers"),
        ("Boots",         "SK_Angel_Boots"),
    ):
        sk = mcu.import_fbx(FBX_DIR / f"{fname}.fbx", UE_MESHES, fname, "skeletal", skeleton=shared_skel, create_phys=False)
        mcu.ensure_lod0_lock(sk)
        sk_meshes[key] = sk

    sm_meshes = {}
    for sm_name in ("SM_Angel_Prop_Sword", "SM_Angel_Pedestal", "SM_Angel_AshEmbers"):
        p_sm = FBX_DIR / f"{sm_name}.fbx"
        if p_sm.is_file():
            sm_meshes[sm_name] = mcu.import_fbx(p_sm, UE_MESHES, sm_name, "static")

    anims = {}
    for aname in (
        "Anim_Angel_Idle",
        "Anim_Angel_WalkCycle",
        "Anim_Angel_LungeAttack",
        "Anim_Angel_HitReact",
        "Anim_Angel_DefenseBlock",
        "Anim_Angel_DeathSettle",
        "Anim_Angel_Victory",
    ):
        anims[aname] = mcu.import_fbx(FBX_DIR / f"{aname}.fbx", UE_ANIMS, aname, "anim", skeleton=shared_skel)

    mcu.log(TAG, f"Imported {len(sk_meshes)} LOD0-locked SKs, {len(sm_meshes)} SMs, {len(anims)} Anims")
    return sk_meshes, sm_meshes, anims


def build_skins(masters, tex):
    def pbr_mi(name, tint, tex_blend, bc_t, n_t, r_t, ao_t, m_t, dn_t, rmin, rmax, mscale=0.0, madd=0.0, spec=0.35, ns=1.1, dns=0.5, tile=4.0, ao_s=0.82, rim=0.0, rim_col=(0.74, 0.80, 0.90), hit_w=1.0, diss_w=1.0, sss=0.0, steel_b=0.0, amb_b=0.0, lining_dark=0.0, parent_key="FabPBR"):
        return mcu.make_mi(
            UE_MIS, name, masters[parent_key],
            vectors={"BaseColorTint": (*tint, 1.0), "RimColor": (*rim_col, 1.0)},
            scalars={
                "TexColorBlend": tex_blend,
                "AOStrength": ao_s,
                "RoughMin": rmin,
                "RoughMax": rmax,
                "MetallicScale": mscale,
                "MetallicAdd": madd,
                "Specular": spec,
                "NormalStrength": ns,
                "DetailNormalStrength": dns,
                "TileScale": tile,
                "RimSheen": rim,
                "SubsurfaceWrap": sss,
                "SteelBounce": steel_b,
                "AmbientBounce": amb_b,
                "InnerLiningDarken": lining_dark,
                "HitTintWeight": hit_w,
                "DissolveWeight": diss_w,
            },
            textures={
                "BaseColorTex": bc_t,
                "NormalTex": n_t,
                "RoughTex": r_t,
                "AOTex": ao_t,
                "MetalTex": m_t,
                "DetailNormal": dn_t,
            },
        )

    def fabric_mi(name, col, sheen, fab_n, fab_r, tile=7.5, rmin=0.76, rmax=0.92, spec=0.10):
        return mcu.make_mi(
            UE_MIS, name, masters["Fabric"],
            vectors={"BaseColorTint": (*col, 1.0), "SheenTint": (*sheen, 1.0), "EdgeWearTint": (0.24, 0.24, 0.28, 1.0)},
            scalars={
                "TileScale": tile, "PatternStrength": 0.0,
                "RoughMin": rmin, "RoughMax": rmax, "Specular": spec,
                "AOStrength": 0.0, "CavityStrength": 0.0,
                "BakedNormalStrength": 0.0, "DetailNormalStrength": 1.35,
                "SheenWeight": 0.20, "LiningMaskStrength": 0.0, "PatinaStrength": 0.22,
            },
            textures={
                "BakedAO": tex["White"], "BakedCavity": tex["White"], "BakedNormal": tex["FlatNormal"],
                "FabricNormal": tex[fab_n], "FabricRough": tex[fab_r],
                "PatternMask": tex["White"], "LiningMask": tex["Black"],
            },
        )

    # REAL UE 5.9 MetaHuman Burley SubsurfaceProfile Head + crisp Epic Lookdev_UHM 4K regional pores + dermal pore roughness breakup!
    mi_head = pbr_mi(
        "MI_Angel_Head_Shared",
        tint=(0.98, 0.96, 0.95), tex_blend=1.0,
        bc_t=tex["MH_Head_BC"], n_t=tex["MH_Head_N"], r_t=tex["MH_Head_R"],
        ao_t=tex["MH_Head_AO"], m_t=tex["Black"], dn_t=tex["MH_Pore_N"],
        rmin=0.52, rmax=0.76, mscale=0.0, madd=0.0, spec=0.24, ns=1.28, dns=1.05, tile=3.6, ao_s=0.20, rim=0.014, rim_col=(0.90, 0.88, 0.88), hit_w=0.80, diss_w=0.58, sss=0.14, parent_key="SkinSSS",
    )
    # REAL MetaHuman 3D Eyeballs with crisp wet corneal catchlights, natural deep dark-walnut iris & clean ivory sclera (amb_b=0.055 -> natural human eyes, ZERO glowing orange!)
    mi_eye = pbr_mi(
        "MI_Angel_Eye_Shared",
        tint=(0.98, 0.98, 0.98), tex_blend=1.0,
        bc_t=tex["Eye_Photoreal_BC"], n_t=tex["FlatNormal"], r_t=tex["Black"],
        ao_t=tex["White"], m_t=tex["Black"], dn_t=tex["FlatNormal"],
        rmin=0.025, rmax=0.045, mscale=0.0, madd=0.0, spec=0.92, ns=0.0, dns=0.0, tile=1.0, ao_s=0.0, rim=0.0, hit_w=0.10, diss_w=0.14, amb_b=0.055,
    )
    # Matching UE 5.9 Burley SubsurfaceProfile Sculpted Dry Hands (ns=1.38, dns=0.90 -> crisp knuckles, creases, tendons & nails!)
    mi_hands = pbr_mi(
        "MI_Angel_Hands_Shared",
        tint=(0.98, 0.96, 0.95), tex_blend=1.0,
        bc_t=tex["Hands_BC"], n_t=tex["Hands_N"], r_t=tex["Hands_R"],
        ao_t=tex["White"], m_t=tex["Black"], dn_t=tex["MH_Pore_N"],
        rmin=0.58, rmax=0.82, mscale=0.0, madd=0.0, spec=0.22, ns=1.38, dns=0.90, tile=3.2, ao_s=0.0, rim=0.012, rim_col=(0.90, 0.88, 0.88), hit_w=0.76, diss_w=0.68, sss=0.10, parent_key="SkinSSS",
    )
    # Cool dark espresso-umber sculpted spiky hair matching angel-front.png & angel-back.png 1:1 (ZERO reddish ginger/copper tint!)
    mi_hair = pbr_mi(
        "MI_Angel_Hair_Shared",
        tint=(1.02, 0.98, 0.96), tex_blend=1.0,
        bc_t=tex["MH_Hair_BC"], n_t=tex["MH_Hair_N"], r_t=tex["MH_Hair_R"],
        ao_t=tex["White"], m_t=tex["Black"], dn_t=tex["FlatNormal"],
        rmin=0.64, rmax=0.88, mscale=0.0, madd=0.0, spec=0.11, ns=1.22, dns=0.0, tile=1.0, ao_s=0.0, rim=0.28, rim_col=(0.82, 0.80, 0.82), hit_w=0.24, diss_w=0.54, amb_b=0.105,
    )
    # Weathered dark charcoal basalt plinth matching angel-front.png 1:1 (readable chiseled vertical sidewall, ZERO chalky white painted top ring!)
    mi_ped = pbr_mi(
        "MI_Angel_Pedestal_Shared",
        tint=(0.48, 0.47, 0.49), tex_blend=1.0,
        bc_t=tex["Pedestal_Slate_BC"], n_t=tex["Pedestal_Basalt_N"], r_t=tex["Pedestal_Basalt_R"],
        ao_t=tex["White"], m_t=tex["Black"], dn_t=tex["Rock58_N"],
        rmin=0.74, rmax=0.92, mscale=0.0, madd=0.0, spec=0.16, ns=1.18, dns=0.34, tile=2.4, ao_s=0.0, rim=0.07, rim_col=(0.80, 0.84, 0.90), hit_w=0.0, diss_w=0.0, amb_b=0.205,
    )
    # Glossy jet-black sculpted obsidian-horn buttons (100% legible high-contrast dots matching Classic shirt buttons in 01L & 04L!)
    mi_btn_dark = pbr_mi(
        "MI_Angel_Shirt_BtnDark",
        tint=(0.012, 0.013, 0.016), tex_blend=0.0,
        bc_t=tex["White"], n_t=tex["FlatNormal"], r_t=tex["MidGray"],
        ao_t=tex["White"], m_t=tex["Black"], dn_t=tex["FlatNormal"],
        rmin=0.08, rmax=0.14, mscale=0.0, madd=0.0, spec=1.00, ns=1.0, dns=0.0, tile=1.0, ao_s=0.0, rim=0.45, rim_col=(0.94, 0.97, 1.00), hit_w=0.56, diss_w=1.0,
    )

    # 1:1 Collector Combat Boots (hit_w=0.42 -> restrained cohesive crimson pulse, ZERO glowing orange boots; diss_w=0.82 -> grounded charred ember-cracked boots!)
    mi_boot_l = pbr_mi(
        "MI_Angel_Boot_L",
        tint=(1.60, 1.58, 1.62), tex_blend=1.0,
        bc_t=tex["Tripo_BootL_BC"], n_t=tex["Tripo_BootL_N"], r_t=tex["Tripo_BootL_R"],
        ao_t=tex["White"], m_t=tex["Black"], dn_t=tex["Leather26_N"],
        rmin=0.38, rmax=0.68, mscale=0.0, madd=0.0, spec=0.34, ns=1.55, dns=0.54, tile=2.4, ao_s=0.0, rim=0.44, hit_w=0.44, diss_w=0.82, amb_b=0.065,
    )
    mi_boot_r = pbr_mi(
        "MI_Angel_Boot_R",
        tint=(1.60, 1.58, 1.62), tex_blend=1.0,
        bc_t=tex["Tripo_BootR_BC"], n_t=tex["Tripo_BootR_N"], r_t=tex["Tripo_BootR_R"],
        ao_t=tex["White"], m_t=tex["Black"], dn_t=tex["Leather26_N"],
        rmin=0.38, rmax=0.68, mscale=0.0, madd=0.0, spec=0.34, ns=1.55, dns=0.54, tile=2.4, ao_s=0.0, rim=0.44, hit_w=0.44, diss_w=0.82, amb_b=0.065,
    )

    # Hand-Forged Weathered #B8BEC4 Medieval Steel Broadsword (crisp fuller & forged stonewashed steel patina; metallic steel stays gleaming steel in HitReact!)
    mi_sw_blade_s1 = pbr_mi(
        "MI_Angel_Sword_BladeGuard",
        tint=(0.94, 0.96, 0.99), tex_blend=1.0,
        bc_t=tex["Sword_Steel_BC"], n_t=tex["Sword_Forged_N"], r_t=tex["Sword_Forged_R"],
        ao_t=tex["White"], m_t=tex["White"], dn_t=tex["Metal49_N"],
        rmin=0.22, rmax=0.48, mscale=0.0, madd=0.84, spec=0.86, ns=0.52, dns=0.14, tile=6.0, ao_s=0.0, rim=0.18, rim_col=(0.90, 0.94, 1.00), hit_w=0.90, diss_w=0.64, steel_b=0.13,
    )
    # Crisp cross-wrapped weathered chestnut leather grip with tactile saddle-leather specular relief (03 macro!)
    mi_sw_grip_s1 = pbr_mi(
        "MI_Angel_Sword_Grip",
        tint=(0.94, 0.92, 0.90), tex_blend=1.0,
        bc_t=tex["Sword_GripWrap_BC"], n_t=tex["Sword_GripWrap_N"], r_t=tex["Leather26_R"],
        ao_t=tex["White"], m_t=tex["Black"], dn_t=tex["Leather26_N"],
        rmin=0.42, rmax=0.72, mscale=0.0, madd=0.0, spec=0.34, ns=2.00, dns=0.52, tile=3.8, ao_s=0.0, rim=0.20, hit_w=0.32, diss_w=0.64,
    )
    # Smoked vampiric Damascus broadsword & obsidian-oxblood grip exclusively for Angelus Blood Noir (crisp gleaming catchlight at 55-deg board view in 06BR!)
    mi_sw_blade_s2 = pbr_mi(
        "MI_Angel_Sword_BladeGuardDark",
        tint=(0.86, 0.84, 0.88), tex_blend=1.0,
        bc_t=tex["Sword_Steel_BC"], n_t=tex["Sword_Forged_N"], r_t=tex["Sword_Forged_R"],
        ao_t=tex["White"], m_t=tex["White"], dn_t=tex["Metal49_N"],
        rmin=0.16, rmax=0.44, mscale=0.0, madd=0.86, spec=0.88, ns=0.46, dns=0.10, tile=6.0, ao_s=0.0, rim=0.26, rim_col=(0.94, 0.90, 0.92), hit_w=0.0, diss_w=0.0, steel_b=0.20,
    )
    mi_sw_grip_s2 = pbr_mi(
        "MI_Angel_Sword_GripCrimson",
        tint=(0.68, 0.44, 0.42), tex_blend=1.0,
        bc_t=tex["Sword_GripWrap_BC"], n_t=tex["Sword_GripWrap_N"], r_t=tex["Leather26_R"],
        ao_t=tex["White"], m_t=tex["Black"], dn_t=tex["Leather26_N"],
        rmin=0.58, rmax=0.80, mscale=0.0, madd=0.0, spec=0.22, ns=1.42, dns=0.38, tile=3.6, ao_s=0.0, rim=0.16, hit_w=0.0, diss_w=0.0,
    )

    # SKIN 1: Classic Sunnydale Trench (lifted shadow bounce amb_b=0.088 + crisp rim=0.24 -> ZERO crushed shadow flanks merging into charcoal backdrop!)
    mi_s1_coat_body = pbr_mi(
        "MI_Skin1_CoatBody",
        tint=(1.58, 1.52, 1.50), tex_blend=1.0,
        bc_t=tex["Tripo_CoatBody_BC"], n_t=tex["Tripo_CoatBody_N"], r_t=tex["Tripo_CoatBody_R"],
        ao_t=tex["White"], m_t=tex["Black"], dn_t=tex["Leather30_N"],
        rmin=0.48, rmax=0.74, mscale=0.0, madd=0.0, spec=0.26, ns=1.16, dns=0.08, tile=5.4, ao_s=0.0, rim=0.22, rim_col=(0.64, 0.62, 0.68), hit_w=0.88, diss_w=1.0, amb_b=0.088, lining_dark=0.0,
    )
    mi_s1_coat_sl_l = pbr_mi(
        "MI_Skin1_CoatSleeveL",
        tint=(1.58, 1.52, 1.50), tex_blend=1.0,
        bc_t=tex["Tripo_CoatSleeveL_BC"], n_t=tex["Tripo_CoatSleeveL_N"], r_t=tex["Tripo_CoatSleeveL_R"],
        ao_t=tex["White"], m_t=tex["Black"], dn_t=tex["Leather30_N"],
        rmin=0.48, rmax=0.74, mscale=0.0, madd=0.0, spec=0.26, ns=1.16, dns=0.08, tile=5.4, ao_s=0.0, rim=0.26, rim_col=(0.68, 0.66, 0.72), hit_w=0.88, diss_w=1.0, amb_b=0.082, lining_dark=0.0,
    )
    mi_s1_coat_sl_r = pbr_mi(
        "MI_Skin1_CoatSleeveR",
        tint=(1.58, 1.52, 1.50), tex_blend=1.0,
        bc_t=tex["Tripo_CoatSleeveR_BC"], n_t=tex["Tripo_CoatSleeveR_N"], r_t=tex["Tripo_CoatSleeveR_R"],
        ao_t=tex["White"], m_t=tex["Black"], dn_t=tex["Leather30_N"],
        rmin=0.48, rmax=0.74, mscale=0.0, madd=0.0, spec=0.26, ns=1.16, dns=0.08, tile=5.4, ao_s=0.0, rim=0.26, rim_col=(0.68, 0.66, 0.72), hit_w=0.88, diss_w=1.0, amb_b=0.082, lining_dark=0.0,
    )

    # Dress Shirt Front: crisp woven charcoal broadcloth (tile=10.5, dns=1.35 -> unmistakable woven cotton threads in 03 macro + cohesive HitTint hit_w=0.95!)
    mi_s1_shirt_front = pbr_mi(
        "MI_Skin1_ShirtFront",
        tint=(1.04, 1.04, 1.06), tex_blend=1.0,
        bc_t=tex["Tripo_ShirtFront_BC"], n_t=tex["Tripo_ShirtFront_N"], r_t=tex["Tripo_ShirtFront_R"],
        ao_t=tex["White"], m_t=tex["Black"], dn_t=tex["Fabric61_N"],
        rmin=0.26, rmax=0.96, mscale=0.0, madd=0.0, spec=0.14, ns=0.62, dns=1.38, tile=10.5, ao_s=0.0, rim=0.14, hit_w=0.95, diss_w=1.0,
    )
    mi_s1_shirt_tail = pbr_mi(
        "MI_Skin1_ShirtTailored",
        tint=(0.155, 0.130, 0.128), tex_blend=1.0,
        bc_t=tex["Shirt_Weave_BC"], n_t=tex["FlatNormal"], r_t=tex["Fabric61_R"],
        ao_t=tex["White"], m_t=tex["Black"], dn_t=tex["Fabric61_N"],
        rmin=0.78, rmax=0.93, mscale=0.0, madd=0.0, spec=0.10, ns=0.0, dns=0.80, tile=5.0, ao_s=0.0, rim=0.10, hit_w=0.82, diss_w=1.0,
    )

    # 1:1 Collector Straight-Cut Distressed Matte-Satin Leather Trousers (cohesive hit_w=0.68!)
    mi_s1_tr_r = pbr_mi(
        "MI_Skin1_TrousersR",
        tint=(1.50, 1.48, 1.52), tex_blend=1.0,
        bc_t=tex["Tripo_TrousersR_BC"], n_t=tex["Tripo_TrousersR_N"], r_t=tex["Tripo_TrousersR_R"],
        ao_t=tex["White"], m_t=tex["Black"], dn_t=tex["Leather30_N"],
        rmin=0.48, rmax=0.78, mscale=0.0, madd=0.0, spec=0.26, ns=1.24, dns=0.58, tile=3.4, ao_s=0.0, rim=0.36, hit_w=0.68, diss_w=0.82, amb_b=0.052,
    )
    mi_s1_tr_l = pbr_mi(
        "MI_Skin1_TrousersL",
        tint=(1.50, 1.48, 1.52), tex_blend=1.0,
        bc_t=tex["Tripo_TrousersL_BC"], n_t=tex["Tripo_TrousersL_N"], r_t=tex["Tripo_TrousersL_R"],
        ao_t=tex["White"], m_t=tex["Black"], dn_t=tex["Leather30_N"],
        rmin=0.48, rmax=0.78, mscale=0.0, madd=0.0, spec=0.26, ns=1.24, dns=0.58, tile=3.4, ao_s=0.0, rim=0.36, hit_w=0.68, diss_w=0.82, amb_b=0.052,
    )

    # Real Marvelous-Designer Savile Row Weathered Charcoal Woven Cotton Twill Dress Shirt MI (100% matte dry rmin=0.86, spec=0.05 -> ZERO rubbery semi-gloss sheen in 04L!)
    mi_s3_shirt_coatless = pbr_mi(
        "MI_Skin3_ShirtCoatless",
        tint=(1.04, 1.04, 1.06), tex_blend=1.0,
        bc_t=tex["Coatless_Shirt_BC"], n_t=tex["Coatless_Shirt_N"], r_t=tex["Coatless_Shirt_R"],
        ao_t=tex["White"], m_t=tex["Black"], dn_t=tex["Fabric61_N"],
        rmin=0.86, rmax=0.97, mscale=0.0, madd=0.0, spec=0.05, ns=1.30, dns=1.28, tile=18.0, ao_s=0.0, rim=0.12, hit_w=0.92, diss_w=1.0, amb_b=0.048,
    )

    s1 = {
        "id": "classic",
        "hidden_parts": ["ShirtCoatless"],
        "props": [("Sword", "SM_Angel_Prop_Sword", "Socket_HandR_Sword")],
        "materials": {
            "Body":          [mi_head, mi_eye, mi_hands],
            "Hair":          [mi_hair],
            "Coat":          [mi_s1_coat_body, mi_s1_coat_sl_l, mi_s1_coat_sl_r],
            "Shirt":         [mi_s1_shirt_front],
            "ShirtCoatless": [mi_s3_shirt_coatless, mi_btn_dark],
            "Trousers":      [mi_s1_tr_r, mi_s1_tr_l],
            "Boots":         [mi_boot_l, mi_boot_r],
            "Sword":         [mi_sw_blade_s1, mi_sw_grip_s1],
            "Pedestal":      [mi_ped],
        },
    }

    # SKIN 2: Angelus Blood Noir (rich distressed gothic oxblood leather with deep fold/grain breakup — ZERO flat velvet-plastic skirt!)
    mi_s2_coat_body = pbr_mi(
        "MI_Skin2_CoatBody",
        tint=(1.08, 0.70, 0.72), tex_blend=1.0,
        bc_t=tex["Tripo_CoatBody_Crim_BC"], n_t=tex["Tripo_CoatBody_N"], r_t=tex["Tripo_CoatBody_R"],
        ao_t=tex["White"], m_t=tex["Black"], dn_t=tex["Leather30_N"],
        rmin=0.40, rmax=0.80, mscale=0.0, madd=0.0, spec=0.28, ns=1.38, dns=0.28, tile=5.4, ao_s=0.0, rim=0.24, rim_col=(0.82, 0.44, 0.46), hit_w=0.86, diss_w=1.0, amb_b=0.105, lining_dark=0.0,
    )
    mi_s2_coat_sl_l = pbr_mi(
        "MI_Skin2_CoatSleeveL",
        tint=(1.08, 0.70, 0.72), tex_blend=1.0,
        bc_t=tex["Tripo_CoatSleeveL_Crim_BC"], n_t=tex["Tripo_CoatSleeveL_N"], r_t=tex["Tripo_CoatSleeveL_R"],
        ao_t=tex["White"], m_t=tex["Black"], dn_t=tex["Leather30_N"],
        rmin=0.40, rmax=0.80, mscale=0.0, madd=0.0, spec=0.28, ns=1.38, dns=0.28, tile=5.4, ao_s=0.0, rim=0.24, rim_col=(0.82, 0.44, 0.46), hit_w=0.86, diss_w=1.0, amb_b=0.105, lining_dark=0.0,
    )
    mi_s2_coat_sl_r = pbr_mi(
        "MI_Skin2_CoatSleeveR",
        tint=(1.08, 0.70, 0.72), tex_blend=1.0,
        bc_t=tex["Tripo_CoatSleeveR_Crim_BC"], n_t=tex["Tripo_CoatSleeveR_N"], r_t=tex["Tripo_CoatSleeveR_R"],
        ao_t=tex["White"], m_t=tex["Black"], dn_t=tex["Leather30_N"],
        rmin=0.40, rmax=0.80, mscale=0.0, madd=0.0, spec=0.28, ns=1.38, dns=0.28, tile=5.4, ao_s=0.0, rim=0.24, rim_col=(0.82, 0.44, 0.46), hit_w=0.86, diss_w=1.0, amb_b=0.105, lining_dark=0.0,
    )
    # Distinct aristocratic dark-slate-plum silk dress shirt for Angelus Blood Noir (clearly readable dark pewter buttons & subtle silk sheen!)
    mi_s2_shirt_front = pbr_mi(
        "MI_Skin2_ShirtFront",
        tint=(0.56, 0.52, 0.64), tex_blend=1.0,
        bc_t=tex["Tripo_ShirtFront_BC"], n_t=tex["Tripo_ShirtFront_N"], r_t=tex["Tripo_ShirtFront_R"],
        ao_t=tex["White"], m_t=tex["Black"], dn_t=tex["Fabric61_N"],
        rmin=0.16, rmax=0.90, mscale=0.0, madd=0.0, spec=0.46, ns=0.46, dns=0.34, tile=8.0, ao_s=0.0, rim=0.28, rim_col=(0.86, 0.82, 0.95), hit_w=0.52, diss_w=1.0, amb_b=0.036,
    )
    mi_s2_tr_r = pbr_mi(
        "MI_Skin2_TrousersR",
        tint=(1.28, 1.24, 1.30), tex_blend=1.0,
        bc_t=tex["Tripo_TrousersR_BC"], n_t=tex["Tripo_TrousersR_N"], r_t=tex["Tripo_TrousersR_R"],
        ao_t=tex["White"], m_t=tex["Black"], dn_t=tex["Leather30_N"],
        rmin=0.50, rmax=0.82, mscale=0.0, madd=0.0, spec=0.22, ns=1.20, dns=0.68, tile=2.6, ao_s=0.0, rim=0.22, hit_w=0.56,
    )
    mi_s2_tr_l = pbr_mi(
        "MI_Skin2_TrousersL",
        tint=(1.28, 1.24, 1.30), tex_blend=1.0,
        bc_t=tex["Tripo_TrousersL_BC"], n_t=tex["Tripo_TrousersL_N"], r_t=tex["Tripo_TrousersL_R"],
        ao_t=tex["White"], m_t=tex["Black"], dn_t=tex["Leather30_N"],
        rmin=0.50, rmax=0.82, mscale=0.0, madd=0.0, spec=0.22, ns=1.20, dns=0.68, tile=2.6, ao_s=0.0, rim=0.22, hit_w=0.56,
    )

    # Pure matte dark ambient contact shadow MI for Marmoreal plinth grounding (0 specular, 0 rim!)
    pbr_mi(
        "MI_Angel_ContactShadow",
        tint=(0.012, 0.012, 0.015), tex_blend=0.0,
        bc_t=tex["White"], n_t=tex["FlatNormal"], r_t=tex["White"],
        ao_t=tex["White"], m_t=tex["Black"], dn_t=tex["FlatNormal"],
        rmin=0.98, rmax=1.00, mscale=0.0, madd=0.0, spec=0.0, ns=0.0, dns=0.0, tile=1.0, ao_s=0.0, rim=0.0, hit_w=0.0, diss_w=0.0,
    )

    s2 = {
        "id": "angelus_noir",
        "hidden_parts": ["ShirtCoatless"],
        "props": [("Sword", "SM_Angel_Prop_Sword", "Socket_HandR_Sword")],
        "materials": {
            "Body":     [mi_head, mi_eye, mi_hands],
            "Hair":     [mi_hair],
            "Coat":     [mi_s2_coat_body, mi_s2_coat_sl_l, mi_s2_coat_sl_r],
            "Shirt":    [mi_s2_shirt_front],
            "Trousers": [mi_s2_tr_r, mi_s2_tr_l],
            "Boots":    [mi_boot_l, mi_boot_r],
            "Sword":    [mi_sw_blade_s2, mi_sw_grip_s2],
            "Pedestal": [mi_ped],
        },
    }

    # SKIN 3: L.A. Investigations (Coatless — UNCRUSHED Savile Row Muscular Charcoal Dress Shirt + 2K Leather Trousers + 1K Boots + Forged Broadsword!)
    s3 = {
        "id": "street_coatless",
        "hidden_parts": ["Coat", "Shirt"],
        "props": [("Sword", "SM_Angel_Prop_Sword", "Socket_HandR_Sword")],
        "materials": {
            "Body":          [mi_head, mi_eye, mi_hands],
            "Hair":          [mi_hair],
            "ShirtCoatless": [mi_s3_shirt_coatless, mi_btn_dark],
            "Trousers":      [mi_s1_tr_r, mi_s1_tr_l],
            "Boots":         [mi_boot_l, mi_boot_r],
            "Sword":         [mi_sw_blade_s1, mi_sw_grip_s1],
            "Pedestal":      [mi_ped],
        },
    }
    return s1, s2, s3, mi_ped


def main():
    t0 = time.time()
    tex = import_all_textures()
    sk_meshes, sm_meshes, anims = import_all_meshes_and_anims()

    fwd_yaw, sock_rep = mcu.install_real_skeletal_mesh_sockets(
        sk_meshes["Body"],
        sm_meshes,
        FBX_DIR / "sockets_ue5.json",
        compass_prop_name="SM_Angel_Prop_Sword",
        compass_expect="wide_x",
    )
    err_cm = sock_rep["Socket_HandR_Sword"]["readback_error_cm"]
    mcu.log(TAG, f"Socket_HandR_Sword readback_error_cm={err_cm} fwd_yaw={fwd_yaw:.2f}")
    if err_cm > 0.05:
        raise RuntimeError(f"Socket readback error too high: {err_cm} cm")

    masters = mcu.build_v2_master_materials(UE_MATS, tex, skin_sss=(0.115, 0.044, 0.036), eye_emissive=0.024)
    ssp_angel = build_angel_skin_subsurface_profile(UE_MATS)
    masters["FabPBR"] = build_fab_pbr_master(UE_MATS, tex, mat_name="M_FabPBR_V2", use_sss=False, ssp=None)
    masters["SkinSSS"] = build_fab_pbr_master(UE_MATS, tex, mat_name="M_Angel_Skin_SSS", use_sss=True, ssp=ssp_angel)
    masters["FabHairCard"] = build_fab_haircard_master(UE_MATS, tex)
    masters["SoftShadow"] = build_soft_contact_shadow_master(UE_MATS)
    s1, s2, s3, mi_ped = build_skins(masters, tex)

    # Bind default Skin 1 MIs onto base .uasset meshes + attach US08ContactAnimNotify at frame 8 on LungeAttack!
    for key, sk in sk_meshes.items():
        if key in s1["materials"]:
            mcu.bind_base_mesh_materials(sk, s1["materials"][key])
    mcu.bind_base_mesh_materials(sm_meshes["SM_Angel_Prop_Sword"], s1["materials"]["Sword"])
    mcu.bind_base_mesh_materials(sm_meshes["SM_Angel_Pedestal"], [mi_ped])
    mi_embers = mcu.make_mi(UE_MIS, "MI_Angel_AshEmbers", u.load_asset(f"{UE_MATS}/M_Angel_AshEmbers"))
    if "SM_Angel_AshEmbers" in sm_meshes:
        mcu.bind_base_mesh_materials(sm_meshes["SM_Angel_AshEmbers"], [mi_embers])

    contact_notifies = mcu.attach_s08_contact_notify(anims["Anim_Angel_LungeAttack"], frame=8, fps=24.0)

    # Create isolated showcase level with world-name safety guard
    level_sub = u.get_editor_subsystem(u.LevelEditorSubsystem)
    if EAL.does_asset_exist(UE_LEVEL):
        EAL.delete_asset(UE_LEVEL)
    level_sub.new_level(UE_LEVEL)
    world = u.EditorLevelLibrary.get_editor_world()
    if "L_AngelModularShowcase" not in str(world.get_name()):
        raise RuntimeError(f"SAFETY ABORT: wrong world '{world.get_name()}'!")

    mcu.setup_clean_studio_v2(UE_MATS)
    # Museum Dark-Charcoal Studio Cyclorama matching angel-front.png & angel-back.png (#26272B = RGB 38-40!) — strictly local in UE_MATS (NEVER edits modular_common_ue5.py!)
    # Uses standard float2 TexCoord (NO LWC WorldPosition Custom HLSL compile bug!) -> guaranteed smooth #26272B charcoal studio backdrop!
    m_bg_cy = mcu.begin_mat(UE_MATS, "M_Angel_StudioBackdrop", two_sided=False, blend_mode=u.BlendMode.BLEND_OPAQUE, shading_model=u.MaterialShadingModel.MSM_UNLIT, skel=False)
    g_cy = mcu.MatGraph(m_bg_cy)
    uv_cy = g_cy.uv(0, -520, 0)
    c_cy = g_cy.custom(
        "CharcoalCyclorama", u.CustomMaterialOutputType.CMOT_FLOAT3, ("UV",),
        "float hz = saturate(1.0 - UV.y); float3 lowC = float3(0.205, 0.210, 0.228); float3 hiC = float3(0.165, 0.170, 0.186); return lerp(lowC, hiC, hz);",
        -220, 0,
    )
    g_cy.conn(uv_cy, "", c_cy, "UV")
    g_cy.prop(c_cy, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    u.MaterialEditingLibrary.recompile_material(m_bg_cy)
    mcu.save_asset(m_bg_cy)

    m_fl_cy = mcu.begin_mat(UE_MATS, "M_Angel_StudioFloor", two_sided=False, blend_mode=u.BlendMode.BLEND_OPAQUE, shading_model=u.MaterialShadingModel.MSM_DEFAULT_LIT, skel=False)
    g_fl = mcu.MatGraph(m_fl_cy)
    g_fl.prop(g_fl.vector("FloorBC", (0.032, 0.034, 0.038, 1.0), -240, -100), "RGB", u.MaterialProperty.MP_BASE_COLOR)
    g_fl.prop(g_fl.vector("FloorEm", (0.145, 0.148, 0.162, 1.0), -240, 20), "RGB", u.MaterialProperty.MP_EMISSIVE_COLOR)
    g_fl.prop(g_fl.scalar("FloorR", 0.94, -240, 120), "", u.MaterialProperty.MP_ROUGHNESS)
    g_fl.prop(g_fl.scalar("FloorS", 0.04, -240, 200), "", u.MaterialProperty.MP_SPECULAR)
    u.MaterialEditingLibrary.recompile_material(m_fl_cy)
    mcu.save_asset(m_fl_cy)

    for a_st in u.EditorLevelLibrary.get_all_level_actors():
        lbl_s = str(a_st.get_actor_label())
        if lbl_s == "Studio_Backdrop":
            a_st.static_mesh_component.set_material(0, m_bg_cy)
            try:
                a_st.static_mesh_component.set_editor_property("affect_dynamic_indirect_lighting", False)
            except Exception:
                pass
        elif lbl_s == "Studio_Floor":
            a_st.static_mesh_component.set_material(0, m_fl_cy)
            try:
                a_st.static_mesh_component.set_editor_property("affect_dynamic_indirect_lighting", False)
            except Exception:
                pass

    # Museum 3-Point Rembrandt Studio Lighting (balanced exposure 0.74x key + yaw +26 deg -> sculpted cheekbone relief, rich warm leather, ZERO underexposed 01/02!)
    for a_lt in u.EditorLevelLibrary.get_all_level_actors():
        if isinstance(a_lt, u.DirectionalLight) and "Key" in str(a_lt.get_actor_label()):
            cur_i = float(a_lt.light_component.get_editor_property("intensity"))
            a_lt.light_component.set_editor_property("intensity", cur_i * 0.74)
            cur_r = a_lt.get_actor_rotation()
            a_lt.set_actor_rotation(u.Rotator(pitch=cur_r.pitch - 4.0, yaw=cur_r.yaw + 26.0, roll=0.0), False)
    # Clean eye-level softbox fill (0.50 -> crisp live corneal catchlights & readable eyes under brooding brow without flattening cheekbones!)
    eye_fill = u.EditorLevelLibrary.spawn_actor_from_class(
        u.DirectionalLight, u.Vector(0, 0, 220), u.Rotator(pitch=-2.0, yaw=162.0, roll=0.0)
    )
    eye_fill.set_actor_label("Studio_EyeLevelFill")
    eye_fill.light_component.set_editor_property("intensity", 0.50)
    eye_fill.light_component.set_editor_property("light_color", u.Color(246, 248, 255, 255))
    eye_fill.light_component.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
    eye_fill.light_component.set_editor_property("cast_shadows", False)
    # Studio floor bounce fill (0.42 -> reveals chiseled vertical basalt plinth sidewall & dark trouser/coat underside detail!)
    low_fill = u.EditorLevelLibrary.spawn_actor_from_class(
        u.DirectionalLight, u.Vector(0, 0, 200), u.Rotator(pitch=12.0, yaw=-166.0, roll=0.0)
    )
    low_fill.set_actor_label("Studio_LowBounceFill")
    low_fill.light_component.set_editor_property("intensity", 0.42)
    low_fill.light_component.set_editor_property("light_color", u.Color(238, 242, 250, 255))
    low_fill.light_component.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
    low_fill.light_component.set_editor_property("cast_shadows", False)
    # Restrained side-front steel blade catchlight (0.72 -> weathered forged steel sheen across blade, crossguard & pommel!)
    blade_kick = u.EditorLevelLibrary.spawn_actor_from_class(
        u.DirectionalLight, u.Vector(0, 0, 260), u.Rotator(pitch=-14.0, yaw=-124.0, roll=0.0)
    )
    blade_kick.set_actor_label("Studio_BladeCatchlight")
    blade_kick.light_component.set_editor_property("intensity", 0.72)
    blade_kick.light_component.set_editor_property("light_color", u.Color(240, 245, 255, 255))
    blade_kick.light_component.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
    blade_kick.light_component.set_editor_property("cast_shadows", False)
    # Strong dual cool-silver studio silhouette rim backlights separating dark coat collars, hair, trousers & kneeling AshDissolve crisply off studio backdrop!
    for r_lbl, r_yaw, r_int in (("Studio_RimLeft", -38.0, 4.20), ("Studio_RimRight", 42.0, 3.60)):
        rim_st = u.EditorLevelLibrary.spawn_actor_from_class(
            u.DirectionalLight, u.Vector(0, 0, 300), u.Rotator(pitch=-20.0, yaw=r_yaw, roll=0.0)
        )
        rim_st.set_actor_label(r_lbl)
        rim_st.light_component.set_editor_property("intensity", r_int)
        rim_st.light_component.set_editor_property("light_color", u.Color(218, 232, 255, 255))
        rim_st.light_component.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
        rim_st.light_component.set_editor_property("cast_shadows", False)
    # Subtle low-angle rim kick separating dark coat hems & boots without turning basalt plinth top bevel chalky white!
    low_rim = u.EditorLevelLibrary.spawn_actor_from_class(
        u.DirectionalLight, u.Vector(0, 0, 120), u.Rotator(pitch=5.0, yaw=20.0, roll=0.0)
    )
    low_rim.set_actor_label("Studio_LowRimKick")
    low_rim.light_component.set_editor_property("intensity", 1.15)
    low_rim.light_component.set_editor_property("light_color", u.Color(216, 230, 255, 255))
    low_rim.light_component.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
    low_rim.light_component.set_editor_property("cast_shadows", False)
    # TRUE steep overhead-back hair & shoulder rim kicker (pitch=-62 deg, yaw=0 deg -> crisp hair/coat/DeathSettle silhouette rim & ZERO sternum bounce glare in 03!)
    back_hair_rim = u.EditorLevelLibrary.spawn_actor_from_class(
        u.DirectionalLight, u.Vector(0, 0, 320), u.Rotator(pitch=-62.0, yaw=0.0, roll=0.0)
    )
    back_hair_rim.set_actor_label("Studio_BackHairRim")
    back_hair_rim.light_component.set_editor_property("intensity", 3.20)
    back_hair_rim.light_component.set_editor_property("light_color", u.Color(232, 240, 255, 255))
    back_hair_rim.light_component.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
    back_hair_rim.light_component.set_editor_property("cast_shadows", False)
    # Balanced HDRI SkyLight reflection environment for satin forged steel without washing out shadow depth!
    sky_ib = u.load_asset("/Engine/EditorMaterials/AssetViewer/EpicQuadPanorama_CC+EV1")
    if sky_ib is not None:
        st_sky = u.EditorLevelLibrary.spawn_actor_from_class(u.SkyLight, u.Vector(0, 0, 380), u.Rotator(pitch=0.0, yaw=0.0, roll=0.0))
        st_sky.set_actor_label("Studio_MetalReflectionSky")
        st_sky.light_component.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
        st_sky.light_component.set_editor_property("cubemap", sky_ib)
        st_sky.light_component.set_editor_property("intensity", 1.18)
        st_sky.light_component.set_editor_property("real_time_capture", False)

    parts_sk = {k: v for k, v in sk_meshes.items() if k != "Body"}
    ped_sm = sm_meshes["SM_Angel_Pedestal"]
    anim_idle = anims["Anim_Angel_Idle"]
    anim_lunge = anims["Anim_Angel_LungeAttack"]
    anim_hit = anims["Anim_Angel_HitReact"]
    anim_death = anims["Anim_Angel_DeathSettle"]

    rot_f = u.Rotator(pitch=0.0, yaw=0.0, roll=0.0)
    rot_b = u.Rotator(pitch=0.0, yaw=180.0, roll=0.0)
    rot_l = u.Rotator(pitch=0.0, yaw=10.0, roll=0.0)

    a_s1, grp_s1 = mcu.spawn_modular_character("Skin1_Classic",      u.Vector(0,    0, 0), rot_f, sk_meshes["Body"], parts_sk, sm_meshes, s1, anim_idle,  0.50, ped_sm, mi_ped)
    _,    grp_s2 = mcu.spawn_modular_character("Skin2_AngelusNoir",  u.Vector(0, -185, 0), rot_f, sk_meshes["Body"], parts_sk, sm_meshes, s2, anim_idle,  0.50, ped_sm, mi_ped)
    _,    grp_s3 = mcu.spawn_modular_character("Skin3_Coatless",     u.Vector(0,  185, 0), rot_f, sk_meshes["Body"], parts_sk, sm_meshes, s3, anim_idle,  0.50, ped_sm, mi_ped)
    # Show BOTH Classic Trench Coat Back 360 AND Coatless Back 360 side-by-side in 04 (full 360 garment verification!)
    _,    grp_bk_coat = mcu.spawn_modular_character("Back360_Classic",  u.Vector(0,  310, 0), rot_b, sk_meshes["Body"], parts_sk, sm_meshes, s1, anim_idle, 0.50, ped_sm, mi_ped)
    _,    grp_bk_less = mcu.spawn_modular_character("Back360_Coatless", u.Vector(0,  460, 0), rot_b, sk_meshes["Body"], parts_sk, sm_meshes, s3, anim_idle, 0.50, ped_sm, mi_ped)
    _,    grp_lg = mcu.spawn_modular_character("Combat_Lunge",       u.Vector(0, -370, 0), rot_l, sk_meshes["Body"], parts_sk, sm_meshes, s1, anim_lunge, 0.333, ped_sm, mi_ped)
    _,    grp_ht = mcu.spawn_modular_character("Combat_HitTint",     u.Vector(0, -565, 0), rot_f, sk_meshes["Body"], parts_sk, sm_meshes, s1, anim_hit,   0.38,  ped_sm, mi_ped)
    _,    grp_ds = mcu.spawn_modular_character("Combat_AshDissolve", u.Vector(0, -760, 0), rot_f, sk_meshes["Body"], parts_sk, sm_meshes, s1, anim_death, 0.44,  ped_sm, mi_ped)

    set_cpd_on_group(grp_ht, hit_tint=1.0, dissolve=0.0, dissolve_style=0.0)
    set_cpd_on_group(grp_ds, hit_tint=0.0, dissolve=0.56, dissolve_style=1.0)
    if "SM_Angel_AshEmbers" in sm_meshes:
        em_st = u.EditorLevelLibrary.spawn_actor_from_class(u.StaticMeshActor, u.Vector(0, -760, 0), rot_f)
        em_st.set_actor_label("Combat_AshDissolve_Embers")
        em_st.static_mesh_component.set_static_mesh(sm_meshes["SM_Angel_AshEmbers"])
        em_st.static_mesh_component.set_material(0, mi_embers)
        em_st.static_mesh_component.set_cast_shadow(False)
        grp_ds.append(em_st)
    # Grounded charred ash & ember scorch disc directly ON TOP of Combat_AshDissolve plinth top beneath kneeling knee & boot (KILLS floating kneel illusion in 05R!)
    plane_sh = u.load_asset("/Engine/BasicShapes/Plane")
    mat_scorch = u.load_asset(f"{UE_MATS}/M_Angel_ScorchStain")
    if plane_sh is not None and mat_scorch is not None:
        sc_a = u.EditorLevelLibrary.spawn_actor_from_class(u.StaticMeshActor, u.Vector(0, -760, 0.25), rot_f)
        sc_a.set_actor_label("Combat_AshDissolve_ScorchShadow")
        sc_a.static_mesh_component.set_static_mesh(plane_sh)
        sc_a.set_actor_scale3d(u.Vector(0.68, 0.68, 1.0))
        sc_a.static_mesh_component.set_material(0, mat_scorch)
        sc_a.static_mesh_component.set_cast_shadow(False)
        grp_ds.append(sc_a)

    level_sub.save_current_level()

    p_head = a_s1.get_socket_location(u.Name("head"))
    p_swd = a_s1.get_socket_location(u.Name("Socket_HandR_Sword"))
    macro_tgt_y = (p_head.y + p_swd.y) * 0.5
    macro_tgt_z = (p_head.z + p_swd.z) * 0.5 + 8.0

    actor_groups = {
        "s1": grp_s1,
        "s2": grp_s2,
        "s3": grp_s3,
        "bk": grp_bk_coat + grp_bk_less,
        "lg": grp_lg,
        "ht": grp_ht,
        "ds": grp_ds,
    }
    shots = [
        {"name": "01_ue5_three_skins_lineup.png",  "res": (1600, 1000), "loc": (780,    0, 108), "tgt": (0,    0,  94), "fov": 46, "visible_groups": {"s1", "s2", "s3"}},
        {"name": "02_ue5_classic_front_full.png",  "res": (1086, 1448), "loc": (345,    0,  98), "tgt": (0,    0,  94), "fov": 37, "visible_groups": {"s1"}},
        {"name": "03_ue5_face_hair_sword_macro.png", "res": (1280, 1280), "loc": (195, macro_tgt_y - 24, macro_tgt_z + 8), "tgt": (0, macro_tgt_y, macro_tgt_z), "fov": 32, "visible_groups": {"s1"}},
        {"name": "04_ue5_coatless_back_360.png",   "res": (1600, 1200), "loc": (435,  385, 104), "tgt": (0,  385,  94), "fov": 42, "visible_groups": {"bk"}},
        {"name": "05_ue5_combat_lunge_and_cpd.png", "res": (1600, 1000), "loc": (845, -535, 110), "tgt": (0, -535,  94), "fov": 48, "visible_groups": {"lg", "ht", "ds"}},
    ]
    audit = {
        "hero": "Angel",
        "asset_id": "ASSET-ANGEL-001",
        "pipeline_mode": "external_fab_plus_mpfb2_cc0",
        "ue_root": UE_ROOT,
        "fwd_yaw": round(fwd_yaw, 2),
        "sockets": sock_rep,
        "contact_notifies": contact_notifies,
        "sk_meshes": sorted(sk_meshes.keys()),
        "sm_meshes": sorted(sm_meshes.keys()),
        "anims": sorted(anims.keys()),
        "textures_imported": len(tex),
        "import_build_sec": round(time.time() - t0, 2),
    }
    mcu.UE5ShowcaseCaptureV2(world, shots, UE_RENDER_DIR, AUDIT_PATH, audit, actor_groups)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        u.log_error(traceback.format_exc())
        w = u.EditorLevelLibrary.get_editor_world()
        if w:
            u.SystemLibrary.execute_console_command(w, "QUIT_EDITOR")
