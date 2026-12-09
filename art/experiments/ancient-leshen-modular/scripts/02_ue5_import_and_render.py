#!/usr/bin/env python3
"""Step 2: Unreal Engine 5.9 Import & Studio Showcase for Modular Ancient Leshen (ASSET-ANCIENT-LESHEN-001).

Zero recycled hero meshes, zero recycled hero textures, zero recycled hero animations!
Imports Ancient Leshen's cleaned 13-part Tripo PBR textures, fresh Fab.com Free (NoAI: No) crow textures,
and local CC0 raw 2K PBR maps (Bark012, Moss002, Wood051, Wood066, Rock058).
Builds local M_LeshenPBR_V2 with native CPD 12 Fresnel HitTint and CPD 13/14 bottom-up diagonal AshDissolve
(using ObjectPositionWS + PropHeightOffsetCm so socketed StaticMesh crows dissolve in exact sync with the body!).
Locks LOD0 + never_stream=True, installs real USkeletalMeshSockets (hand.R + 3 crow sockets <= 0.05 cm),
attaches US08ContactAnimNotify @ frame 8 (0.3333s), and renders 5 studio PNGs under renders/:
  01_turnaround_4views.png
  02_closeup_head_antlers.png
  03_animations_strip.png
  04_skins_strip.png
  05_combat_vfx_hittint_dissolve.png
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
LESHEN_TEX_DIR = EXP_ROOT / "textures"
CC0_RAW = REPO_ROOT / "art" / "material-library" / "cc0-raw"

UE_RENDER_DIR = EXP_ROOT / "renders"
AUDIT_PATH = EXP_ROOT / "work" / "ue5_import_audit.json"
MANIFEST_PATH = EXP_ROOT / "work" / "leshen_textures_manifest.json"

UE_ROOT = "/Game/Experiments/AncientLeshenModular"
UE_MESHES = f"{UE_ROOT}/Meshes"
UE_ANIMS = f"{UE_ROOT}/Animations"
UE_TEX_BAKED = f"{UE_ROOT}/Textures/Baked"
UE_TEX_TRIPO = f"{UE_ROOT}/Textures/Tripo"
UE_TEX_FAB = f"{UE_ROOT}/Textures/Fab"
UE_TEX_CC0 = f"{UE_ROOT}/Textures/CC0"
UE_MATS = f"{UE_ROOT}/Materials"
UE_MIS = f"{UE_ROOT}/Materials/Skins"
UE_LEVEL = f"{UE_ROOT}/L_AncientLeshenModularShowcase"

EAL = u.EditorAssetLibrary
TAG = "LESHEN_UE5"


def _apply_ped_mats(actors, ped_mats):
    if not actors or not ped_mats:
        return
    for a in actors:
        if a is not None and str(a.get_actor_label()).endswith("_Pedestal"):
            smc = a.static_mesh_component
            for idx, m in enumerate(ped_mats):
                if m is not None:
                    smc.set_material(idx, m)


def set_cpd_on_group(actors, hit_tint=0.0, dissolve=0.0, dissolve_style=0.0):
    for a in actors:
        if a is None:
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


LESHEN_CPD_COMBAT_HLSL = """
float3 bc = OrigBC;
float3 em = OrigEm;
float mask = 1.0;

float scaleZ = max(0.05, length(UnitZWorld));
float3 basePos = (PropHeightOffsetCm > 0.5) ? ObjectPos : ActorPos;
float3 qBase = (WorldPos - basePos) / scaleZ;
// F1 FIX: Pedestal sits at Z=[0, +11.8cm] and figure feet sit at Z=+11.8cm above ActorPos (matching AS08FighterActor Z=0).
// Subtract 11.8cm on body/pedestal meshes so qBase.z=0 stays at the root/pedestal-top seam across both Studio (1.0) & Marmoreal (0.4473)!
qBase.z = (PropHeightOffsetCm > 0.5) ? (qBase.z + PropHeightOffsetCm) : (qBase.z - 11.8);

// Directional upward-facing hoarfrost accumulation fading cleanly above lowest root skirt (R15 P1-7 + R17 P1-2: dark bottom rim + bright crisp icy upper bark!)
if (FrostRime > 0.001) {
    float upN = smoothstep(0.38, 0.82, Parameters.WorldNormal.z);
    float ridgeL = saturate(dot(bc, float3(0.299, 0.587, 0.114)) * 2.2);
    float rimeZ = (PropHeightOffsetCm > 0.5) ? 1.0 : smoothstep(10.0, 42.0, qBase.z);
    float rime = upN * (0.48 + 0.52 * ridgeL) * saturate(FrostRime) * rimeZ;
    bc = lerp(bc, float3(0.82, 0.92, 1.00), rime);
}

// R11 P1-5 FIX: Subtle upward-facing dorsal raven iridescence keeps crow backs rich dark #1E2430 in studio back/side views while gleaming crisply from 55 deg above on Marmoreal!
if (CrowTopSheen > 0.001) {
    float upC = smoothstep(0.38, 0.88, Parameters.WorldNormal.z);
    bc = lerp(bc, RimColIn.rgb * 0.36, upC * saturate(CrowTopSheen));
    em += RimColIn.rgb * (upC * saturate(CrowTopSheen) * 0.035);
}

// R18 P1-1 + R21 P2-2 FIX: Optical refractive crystalline glacier-ice shading with organic snow-rime frost breakup & deep indigo-sapphire core (zero uniform plastic cyan!):
if (IceCrystalMode > 0.5) {
    float3 N_i = normalize(Parameters.WorldNormal);
    float3 V_i = normalize(Parameters.CameraVector);
    float ndv_i = saturate(dot(N_i, V_i));
    float schlick = pow(1.0 - ndv_i, 3.0);
    // Internal 3D crystalline refraction caustics & frosted rime-vein breakup
    float3 qi = qBase * 0.34;
    float caustic = pow(saturate(abs(sin(qi.x * 1.7 + qi.z * 2.3 + cos(qi.y * 2.1))) * abs(cos(qi.z * 1.9 - qi.x * 1.4))), 2.8);
    float frostVein = pow(saturate(sin(qi.x * 3.1 + qi.y * 2.5) * cos(qi.z * 3.3 - qi.x * 1.8)), 2.2);
    float snowRime = saturate(smoothstep(0.56, 0.92, N_i.z) * 0.42 + frostVein * 0.36);
    // Crisp mirror-like directional facet glints off two studio highlight vectors
    float3 R_i = reflect(-V_i, N_i);
    float glint1 = pow(saturate(dot(R_i, normalize(float3( 0.52, -0.34, 0.78)))), 40.0);
    float glint2 = pow(saturate(dot(R_i, normalize(float3(-0.42,  0.46, 0.78)))), 30.0);
    float3 deepCore = float3(0.020, 0.10, 0.26);
    float3 innerCyan = float3(0.14, 0.56, 0.88);
    float3 iceEdge = float3(0.86, 0.96, 1.00);
    float3 snowCol = float3(0.76, 0.86, 0.95);
    bc = lerp(deepCore, innerCyan, saturate(caustic * 0.68 + schlick * 0.50));
    bc = lerp(bc, snowCol, snowRime * 0.55);
    bc = lerp(bc, iceEdge, saturate(pow(1.0 - ndv_i, 2.3) * 0.62));
    em = innerCyan * (0.20 + caustic * 0.52) * (0.40 + 0.60 * (1.0 - ndv_i)) * (1.0 - snowRime * 0.45)
       + iceEdge * (schlick * 1.15 + glint1 * 3.60 + glint2 * 2.00);
}

// Suppress emissive (BlightEmber / Rim) on lowest 3.5cm root soil edge so ground cap never glows
em *= lerp(0.18, 1.0, smoothstep(3.0, 10.0, qBase.z));

// 1. Unified Crisp Deep-Crimson Fresnel Hit Flash (CPD 12 — R18 P2-1: unifies flat front skull forehead with crimson antlers/chest while preserving hollow dark sockets & bark crevices!)
float ht = saturate(HitTint) * saturate(HitTintW);
if (ht > 0.0001) {
    float3 N = normalize(Parameters.WorldNormal);
    float3 V = normalize(Parameters.CameraVector);
    float ndv = saturate(dot(N, V));
    float rim = pow(1.0 - ndv, 2.40);
    float soleSuppress = smoothstep(5.0, 14.0, qBase.z);
    float lowerGiDamp = lerp(0.58, 1.0, smoothstep(10.0, 42.0, qBase.z));
    float htEff = ht * soleSuppress;
    float lumBC = dot(bc, float3(0.299, 0.587, 0.114));
    float creviceKeep = lerp(0.24, 1.0, smoothstep(0.03, 0.22, lumBC));
    // R27 P1-3 FIX: Razor-sharp ruby-crimson Fresnel HitTint preserving sculpted bone-vs-bark value contrast without flat pink-coral wash!
    float bcShift = saturate(0.24 + lumBC * 0.16 + 0.24 * rim);
    bc = lerp(bc, float3(0.30, 0.011, 0.009), htEff * bcShift);
    em = em * (1.0 - htEff * 0.50 * rim) + (float3(2.75, 0.046, 0.011) * rim + float3(0.58, 0.052, 0.016) * pow(rim, 2.8) + float3(0.15, 0.012, 0.006)) * (htEff * lowerGiDamp * creviceKeep);
}
if (PedestalScorchW > 0.001 && HitTint > 0.001) {
    // Keep pedestal clean cool slate (zero orange/red glow bleed!)
    bc = bc;
}

// 2. Cohesive Grounded Organic Bottom-Up Diagonal 3D Cellular Ash Dissolve (CPD 13/14 — R17 P0-2 FIXED!)
float p = saturate(Dissolve);
if (p > 0.001) {
    float3 q = qBase;
    float3 s1 = float3(127.1, 311.7, 74.7);
    // Medium 2-octave organic root-tendril erosion FBM (freq=0.105, 0.215) -> rich jagged fire tongues into roots WITHOUT straight planar slice AND WITHOUT high-freq 3rd-octave pinhead specks!
    float fbm = 0.0;
    float amp = 0.66;
    float freq = 0.105;
    for (int oct = 0; oct < 2; ++oct) {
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
        fbm += lerp(lerp(nx00, nx10, fp.y), lerp(nx01, nx11, fp.y), fp.z) * amp;
        freq *= 2.05;
        amp *= 0.46;
    }
    float noise_macro = saturate(fbm / 0.96);

    // R19 P0-1 FIX: Clean dark matte mineral slate pedestal — subtle charred soot dust ONLY under eroding left outer root tips (ZERO glowing orange lines stamped onto pedestal top!).
    if (PedestalScorchW > 0.001 && DissolveStyle > 0.5) {
        float rPed = length(qBase.xy);
        float upPed = smoothstep(0.45, 0.88, Parameters.WorldNormal.z);
        float sidePed = dot(qBase, normalize(UnitLeftWorld + float3(0.0, 0.0001, 0.0)));
        float pedSideDiag = saturate((sidePed + 44.0) / 88.0);
        float pedCoreAnchor = 1.0 - smoothstep(10.0, 32.0, rPed);
        float pedSurvive = pedSideDiag * 0.24 + pedCoreAnchor * 0.11 + (noise_macro - 0.5) * 0.040;
        float pedDist = pedSurvive - p * 1.04;
        float scorchRad = 1.0 - smoothstep(22.0, 42.0, rPed + (noise_macro - 0.5) * 6.0);
        float ashDust = (1.0 - smoothstep(-0.01, 0.05, pedDist)) * scorchRad * upPed * smoothstep(0.03, 0.09, p) * saturate(PedestalScorchW);
        bc = lerp(bc, bc * 0.42, ashDust * 0.72);
    }

    float effP = p * saturate(DissolveW) + saturate((p - 0.88) / 0.12) * (1.0 - saturate(DissolveW));
    if (effP > 0.001 && DissolveW > 0.001) {
        if (DissolveStyle > 0.5) {
            float relZ = q.z;

            // Fine isotropic 3D ash-flake crumble grain (freq=0.38) for glowing surface coal cracks ONLY
            float3 qf = q * 0.38;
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

            // R21 P1-3 FIX: Steep asymmetric diagonal root-up AshDissolve with ground-hugging root-toe glow softening (ZERO circular molten lava puddle rim on Z~0 toes!)
            float normZ = saturate(relZ / 215.0);
            float rawSide = (PropHeightOffsetCm > 0.5)
                ? PropSideOffsetCm
                : dot(q, normalize(UnitLeftWorld + float3(0.0, 0.0001, 0.0)));
            float sideDiag = saturate((rawSide + 44.0) / 88.0);
            float radXY = (PropHeightOffsetCm > 0.5) ? PropRadOffsetCm : length(q.xy);
            float coreAnchor = (PropHeightOffsetCm > 0.5) ? 0.0 : ((1.0 - smoothstep(10.0, 32.0, radXY)) * (1.0 - smoothstep(10.0, 34.0, relZ)));
            // Apply radial armLag uniformly to BOTH limbs AND forearm crows so forearm crows stay synchronized with their perch arm (zero premature crack dots on CrowForearmR!)
            float armLag = smoothstep(32.0, 44.0, radXY) * smoothstep(18.0, 30.0, relZ);
            float survive = saturate(normZ * 0.60 + sideDiag * 0.32 + coreAnchor * 0.08 + armLag * 0.22);

            float trunkW = (PropHeightOffsetCm > 0.5) ? 0.0 : (1.0 - smoothstep(26.0, 38.0, abs(rawSide)));
            float noiseAmp = lerp(0.006, 0.056, trunkW);
            float h = survive * (1.0 - noiseAmp) + noise_macro * noiseAmp;

            float front = effP * 1.04;
            float dist = h - front;
            float isBackface = (Parameters.TwoSidedSign < 0.0) ? 1.0 : 0.0;
            float soleCapGuard = smoothstep(-0.35, 0.10, Parameters.WorldNormal.z) * smoothstep(0.4, 2.2, relZ + 1.5 * saturate(Parameters.WorldNormal.z));
            // Soften glow strictly on flat ground-hugging root toes (Z < 9cm) so toes turn to matte dark charcoal ash rather than pooling orange across the stone base!
            float toeCrackCalm = lerp(0.14, 1.0, smoothstep(2.5, 12.0, relZ));
            float toeEdgeCalm  = lerp(0.42, 1.0, smoothstep(1.8, 8.0, relZ));
            float isInnerRim = (isBackface > 0.5 && dist < 0.028 && relZ > 2.5) ? 1.0 : 0.0;
            mask = (dist >= 0.0) ? 1.0 : 0.0;

            // Crisp narrow diagonal molten burn front + organic climbing fissures above Z>10cm (zero Z~0 lava puddle, crisp 55-deg tabletop ash readability!)
            float cellCrack = pow(saturate(1.0 - abs(noise_fine * 2.0 - 1.0)), 3.3) * (0.45 + 0.55 * noise_macro);
            float emberEdge  = saturate(1.0 - abs(dist) / 0.021) * step(0.0, dist) * soleCapGuard * toeEdgeCalm;
            float emberHot   = saturate(1.0 - abs(dist) / 0.0085) * step(0.0, dist) * soleCapGuard * toeEdgeCalm;
            float emberCrack = saturate(1.0 - max(0.0, dist) / 0.115) * step(0.0, dist) * cellCrack * soleCapGuard * toeCrackCalm;
            float deepCrack  = saturate(1.0 - max(0.0, dist) / 0.215) * step(0.0, dist) * pow(cellCrack, 1.50) * soleCapGuard * toeCrackCalm;
            float charBand   = smoothstep(0.200, 0.008, max(0.0, dist) + (noise_macro - 0.5) * 0.060);
            // R24 P1-1 FIX: Keep ash-desaturation organically tight around the smoldering front (partial 0.55*armLag & max 0.56 blend so hanging lower claws never turn flat monochrome grey clay!)
            float ashRawDist = saturate(normZ * 0.62 + sideDiag * 0.34 + armLag * 0.12) - front;
            float ashDesat   = smoothstep(0.320, 0.035, max(0.0, ashRawDist) + (noise_macro - 0.5) * 0.100);

            float isCrowProp = (PropHeightOffsetCm > 0.5) ? 1.0 : 0.0;
            float crowAshPatina = isCrowProp * smoothstep(0.24, 0.65, effP) * 0.14;

            float lumOrig = dot(bc, float3(0.299, 0.587, 0.114));
            float3 paleAshCol = float3(lumOrig * 0.64 + 0.028, lumOrig * 0.61 + 0.026, lumOrig * 0.59 + 0.024);
            bc = lerp(bc, paleAshCol, saturate(ashDesat * 0.58));
            float3 charCol = float3(0.018, 0.015, 0.014);
            bc = lerp(bc, charCol, saturate(pow(charBand, 0.72) * 0.92 + crowAshPatina));
            if (isInnerRim > 0.5) {
                float coreGlow = saturate(1.0 - dist / 0.028);
                bc = float3(0.032, 0.020, 0.014);
                em = float3(3.6, 0.92, 0.14) * pow(coreGlow, 1.15) * soleCapGuard;
            } else if (isBackface > 0.5) {
                bc = lerp(bc, float3(0.06, 0.045, 0.035), 0.58);
                em = em * 0.30 + float3(0.38, 0.09, 0.016) * smoothstep(0.10, 0.015, dist) * soleCapGuard;
            } else {
                em = em * (1.0 - pow(charBand, 0.78) * 0.94)
                   + (float3(3.25, 0.72, 0.07) * pow(emberEdge, 1.38)
                    + float3(6.40, 2.65, 0.62) * pow(emberHot, 1.15)
                    + float3(2.85, 0.66, 0.065) * emberCrack
                    + float3(1.85, 0.36, 0.035) * deepCrack);
            }
        } else {
            float ign = frac(52.9829189 * frac(dot(ScreenPos.xy * float2(1920.0, 1080.0), float2(0.06711056, 0.00583715))));
            mask = (ign >= effP) ? 1.0 : 0.0;
        }
    }
}
OutEmissive = em;
OutMask = mask;
return bc;
"""


def build_leshen_pbr_master(ue_mats, tex):
    """Build local M_LeshenPBR_V2: PBR texture stack + saturation/contrast grading + UV1 detail normal + CPD 12/13/14."""
    st = u.MaterialSamplerType
    mp = u.MaterialProperty
    cmot = u.CustomMaterialOutputType
    msm = u.MaterialShadingModel

    m = mcu.begin_mat(ue_mats, "M_LeshenPBR_V2", two_sided=True, blend_mode=u.BlendMode.BLEND_MASKED, shading_model=msm.MSM_DEFAULT_LIT)
    m.set_editor_property("opacity_mask_clip_value", 0.333)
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

    p_tint = g.vector("BaseColorTint", (1.0, 1.0, 1.0, 1.0), -620, -520)
    p_mix = g.scalar("TexColorBlend", 0.90, -620, -400)
    p_desat = g.scalar("DesaturateAmt", 0.0, -620, -320)
    p_ao_s = g.scalar("AOStrength", 0.65, -620, -240)
    p_slift = g.scalar("ShadowLift", 0.0, -620, -160)
    p_rmin = g.scalar("RoughMin", 0.62, -620, 140)
    p_rmax = g.scalar("RoughMax", 0.92, -620, 220)
    p_mscale = g.scalar("MetallicScale", 0.0, -620, 340)
    p_madd = g.scalar("MetallicAdd", 0.0, -620, 420)
    p_spec = g.scalar("Specular", 0.22, -620, 500)
    p_ns = g.scalar("NormalStrength", 0.90, -620, 620)
    p_dns = g.scalar("DetailNormalStrength", 0.45, -620, 700)
    p_rim = g.scalar("RimSheen", 0.08, -620, 780)
    p_rim_exp = g.scalar("RimExponent", 3.0, -620, 820)
    p_rimc = g.vector("RimColor", (0.76, 0.80, 0.84, 1.0), -620, 860)
    p_blight = g.scalar("BlightEmber", 0.0, -620, 900)
    p_frime = g.scalar("FrostRime", 0.0, -620, 920)
    p_csheen = g.scalar("CrowTopSheen", 0.0, -620, 930)
    p_icemode = g.scalar("IceCrystalMode", 0.0, -620, 935)
    p_hitw = g.scalar("HitTintWeight", 1.0, -620, 940)
    p_disw = g.scalar("DissolveWeight", 1.0, -620, 1020)
    p_pscorch = g.scalar("PedestalScorchWeight", 0.0, -620, 1060)
    p_poff = g.scalar("PropHeightOffsetCm", 0.0, -620, 1100)
    p_pside = g.scalar("PropSideOffsetCm", 0.0, -620, 1180)
    p_prad = g.scalar("PropRadOffsetCm", 0.0, -620, 1260)

    c_bc = g.custom(
        "LeshenPBRBaseColor", cmot.CMOT_FLOAT3,
        ("TexC", "TintC", "TexBlend", "Desat", "AO", "AOStr", "ShadowLift"),
        """
        float l = dot(TexC.rgb, float3(0.299, 0.587, 0.114));
        float3 src = lerp(TexC.rgb, float3(l, l, l), saturate(Desat));
        // P1-3 / P1-5 FIX: Soft shadow & crevice lift rescues bark, antlers, moss & crows from ACES #000000 crush to matte umber!
        float sl = max(0.0, ShadowLift);
        src = pow(max(src, float3(0.002, 0.002, 0.002)), lerp(1.0, 0.84, saturate(sl * 10.0))) + float3(sl, sl * 0.94, sl * 0.86);
        float3 tinted = src * TintC.rgb;
        float3 col = lerp(TintC.rgb * 0.28, tinted, saturate(TexBlend));
        col *= lerp(1.0, saturate(AO), saturate(AOStr));
        return saturate(col);
        """,
        -260, -320,
    )
    g.conn(t_bc, "RGBA", c_bc, "TexC")
    g.conn(p_tint, "RGBA", c_bc, "TintC")
    g.conn(p_mix, "", c_bc, "TexBlend")
    g.conn(p_desat, "", c_bc, "Desat")
    g.conn(t_ao, "R", c_bc, "AO")
    g.conn(p_ao_s, "", c_bc, "AOStr")
    g.conn(p_slift, "", c_bc, "ShadowLift")

    c_rgh = g.custom(
        "LeshenPBRRough", cmot.CMOT_FLOAT1,
        ("RTex", "RMin", "RMax"),
        "return saturate(lerp(RMin, RMax, saturate(RTex)));",
        -260, 180,
    )
    g.conn(t_r, "G", c_rgh, "RTex")
    g.conn(p_rmin, "", c_rgh, "RMin")
    g.conn(p_rmax, "", c_rgh, "RMax")
    g.prop(c_rgh, "", mp.MP_ROUGHNESS)

    c_met = g.custom(
        "LeshenPBRMetal", cmot.CMOT_FLOAT1,
        ("MTex", "MScale", "MAdd"),
        "return saturate(MTex * MScale + MAdd);",
        -260, 340,
    )
    g.conn(t_m, "B", c_met, "MTex")
    g.conn(p_mscale, "", c_met, "MScale")
    g.conn(p_madd, "", c_met, "MAdd")
    g.prop(c_met, "", mp.MP_METALLIC)
    g.prop(p_spec, "", mp.MP_SPECULAR)

    c_nrm = g.custom(
        "LeshenPBRNormalRNM", cmot.CMOT_FLOAT3,
        ("N1", "N2", "S1", "S2"),
        "float3 n1=normalize(float3(N1.xy*S1,max(0.05,N1.z))); float3 n2=normalize(float3(N2.xy*S2,max(0.05,N2.z))); float3 t=n1+float3(0,0,1); float3 u=n2*float3(-1,-1,1); return normalize(t*dot(t,u)/max(t.z,0.001)-u);",
        -260, 560,
    )
    g.conn(t_n0, "RGB", c_nrm, "N1")
    g.conn(t_dn, "RGB", c_nrm, "N2")
    g.conn(p_ns, "", c_nrm, "S1")
    g.conn(p_dns, "", c_nrm, "S2")
    g.prop(c_nrm, "", mp.MP_NORMAL)

    c_rim = g.custom(
        "LeshenPBRRim", cmot.CMOT_FLOAT3,
        ("RimExp", "RimS", "RimC", "BlightE", "BaseC"),
        """
        float3 N = normalize(Parameters.WorldNormal);
        float3 V = normalize(Parameters.CameraVector);
        float fres = pow(1.0 - saturate(dot(N, V)), max(1.0, RimExp));
        float3 r = RimC.rgb * fres * max(0.0, RimS);
        float lum = dot(BaseC.rgb, float3(0.299, 0.587, 0.114));
        // P1-5 FIX: Crisp glowing charcoal-bark fissures visible cleanly across BOTH front & back of Ashen Blight (never solid orange paint!)
        float crack = pow(saturate(1.0 - lum * 7.6), 3.1);
        float3 emb = float3(1.55, 0.36, 0.04) * crack * max(0.0, BlightE);
        return r + emb;
        """,
        -180, 780,
    )
    g.conn(p_rim_exp, "", c_rim, "RimExp")
    g.conn(p_rim, "", c_rim, "RimS")
    g.conn(p_rimc, "RGBA", c_rim, "RimC")
    g.conn(p_blight, "", c_rim, "BlightE")
    g.conn(t_bc, "RGBA", c_rim, "BaseC")

    cpd_hit = g.cpd_scalar("CPD_HitTint", 12, 180, 0)
    cpd_dis = g.cpd_scalar("CPD_Dissolve", 13, 180, 90)
    cpd_sty = g.cpd_scalar("CPD_DissolveStyle", 14, 180, 180)
    wp = g.expr(u.MaterialExpressionWorldPosition, 180, 290)
    ap = g.expr(u.MaterialExpressionActorPositionWS, 180, 355)
    op = g.expr(u.MaterialExpressionObjectPositionWS, 180, 420)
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
        (
            "OrigBC", "OrigEm", "FrostRime", "CrowTopSheen", "IceCrystalMode", "RimColIn", "HitTint", "HitTintW",
            "Dissolve", "DissolveW", "PedestalScorchW", "DissolveStyle",
            "WorldPos", "ActorPos", "ObjectPos", "PropHeightOffsetCm", "PropSideOffsetCm", "PropRadOffsetCm",
            "UnitZWorld", "UnitLeftWorld", "ScreenPos",
        ),
        LESHEN_CPD_COMBAT_HLSL,
        540,
        120,
        add_outputs=[("OutEmissive", cmot.CMOT_FLOAT3), ("OutMask", cmot.CMOT_FLOAT1)],
    )
    g.conn(c_bc, "", cust, "OrigBC")
    g.conn(c_rim, "", cust, "OrigEm")
    g.conn(p_frime, "", cust, "FrostRime")
    g.conn(p_csheen, "", cust, "CrowTopSheen")
    g.conn(p_icemode, "", cust, "IceCrystalMode")
    g.conn(p_rimc, "RGBA", cust, "RimColIn")
    g.conn(cpd_hit, "", cust, "HitTint")
    g.conn(p_hitw, "", cust, "HitTintW")
    g.conn(cpd_dis, "", cust, "Dissolve")
    g.conn(p_disw, "", cust, "DissolveW")
    g.conn(p_pscorch, "", cust, "PedestalScorchW")
    g.conn(cpd_sty, "", cust, "DissolveStyle")
    g.conn(wp, "", cust, "WorldPos")
    g.conn(ap, "", cust, "ActorPos")
    g.conn(op, "", cust, "ObjectPos")
    g.conn(p_poff, "", cust, "PropHeightOffsetCm")
    g.conn(p_pside, "", cust, "PropSideOffsetCm")
    g.conn(p_prad, "", cust, "PropRadOffsetCm")
    g.conn(xf, "", cust, "UnitZWorld")
    g.conn(xf_l, "", cust, "UnitLeftWorld")
    g.conn(sp, "", cust, "ScreenPos")

    g.prop(cust, "", mp.MP_BASE_COLOR)
    g.prop(cust, "OutEmissive", mp.MP_EMISSIVE_COLOR)
    g.prop(cust, "OutMask", mp.MP_OPACITY_MASK)

    u.MaterialEditingLibrary.recompile_material(m)
    mcu.save_asset(m)
    return m


def import_all_textures():
    tex = {}
    work_dir = EXP_ROOT / "work"
    tex["White"] = mcu.make_flat_texture(work_dir, UE_TEX_CC0, "T_Default_White", (255, 255, 255, 255), "BC")
    tex["Black"] = mcu.make_flat_texture(work_dir, UE_TEX_CC0, "T_Default_Black", (0, 0, 0, 255), "LINEAR")
    tex["FlatNormal"] = mcu.make_flat_texture(work_dir, UE_TEX_CC0, "T_Default_FlatNormal", (128, 128, 255, 255), "NORMAL_DX")
    tex["MidGray"] = mcu.make_flat_texture(work_dir, UE_TEX_CC0, "T_Default_MidGray", (128, 128, 128, 255), "LINEAR")

    # 1. Weathered stone rim & matching dark forest-earth pedestal top-cap BaseColors derived from CC0 Rock058
    slate_bc_p = LESHEN_TEX_DIR / "T_Leshen_Pedestal_Slate_BC.png"
    tex["Pedestal_Slate_BC"] = (
        mcu.import_texture(slate_bc_p, UE_TEX_BAKED, "T_Leshen_Pedestal_Slate_BC", "BC")
        if slate_bc_p.is_file()
        else tex["MidGray"]
    )
    soil_bc_p = LESHEN_TEX_DIR / "T_Leshen_Pedestal_Soil_BC.png"
    tex["Pedestal_Soil_BC"] = (
        mcu.import_texture(soil_bc_p, UE_TEX_BAKED, "T_Leshen_Pedestal_Soil_BC", "BC")
        if soil_bc_p.is_file()
        else tex["MidGray"]
    )

    # 2. Local CC0 Raw Scanned 2K PBR Library (strictly art/material-library/cc0-raw/)
    cc0_list = [
        ("Bark12_BC",  CC0_RAW / "Bark012"  / "Bark012_2K-JPG_Color.jpg",            "BC"),
        ("Bark12_N",   CC0_RAW / "Bark012"  / "Bark012_2K-JPG_NormalDX.jpg",         "NORMAL_DX"),
        ("Bark12_R",   CC0_RAW / "Bark012"  / "Bark012_2K-JPG_Roughness.jpg",        "LINEAR"),
        ("Bark12_AO",  CC0_RAW / "Bark012"  / "Bark012_2K-JPG_AmbientOcclusion.jpg", "LINEAR"),
        ("Moss02_BC",  CC0_RAW / "Moss002"  / "Moss002_2K-JPG_Color.jpg",            "BC"),
        ("Moss02_N",   CC0_RAW / "Moss002"  / "Moss002_2K-JPG_NormalDX.jpg",         "NORMAL_DX"),
        ("Moss02_R",   CC0_RAW / "Moss002"  / "Moss002_2K-JPG_Roughness.jpg",        "LINEAR"),
        ("Moss02_AO",  CC0_RAW / "Moss002"  / "Moss002_2K-JPG_AmbientOcclusion.jpg", "LINEAR"),
        ("Wood51_N",   CC0_RAW / "Wood051"  / "Wood051_2K-JPG_NormalDX.jpg",         "NORMAL_DX"),
        ("Wood51_R",   CC0_RAW / "Wood051"  / "Wood051_2K-JPG_Roughness.jpg",        "LINEAR"),
        ("Wood66_N",   CC0_RAW / "Wood066"  / "Wood066_2K-JPG_NormalDX.jpg",         "NORMAL_DX"),
        ("Wood66_R",   CC0_RAW / "Wood066"  / "Wood066_2K-JPG_Roughness.jpg",        "LINEAR"),
        ("Rock58_N",   CC0_RAW / "Rock058"  / "Rock058_2K-JPG_NormalDX.jpg",         "NORMAL_DX"),
        ("Rock58_R",   CC0_RAW / "Rock058"  / "Rock058_2K-JPG_Roughness.jpg",        "LINEAR"),
        ("Rock58_AO",  CC0_RAW / "Rock058"  / "Rock058_2K-JPG_AmbientOcclusion.jpg", "LINEAR"),
        ("Fabric61_N", CC0_RAW / "Fabric061"/ "Fabric061_2K-JPG_NormalDX.jpg",       "NORMAL_DX"),
    ]
    for k, src_p, kind in cc0_list:
        if not src_p.is_file():
            raise FileNotFoundError(f"Missing CC0 texture: {src_p}")
        tex[k] = mcu.import_texture(src_p, UE_TEX_CC0, f"T_CC0_{k}", kind)

    # 3. Ancient Leshen's own UV-dilated Tripo 4K/2K/1K PBR textures + External Fab Crow PBR textures
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    tripo_m = manifest.get("tripo", {})
    for part_k, prefix in (
        ("trunk",    "Tripo_Trunk"),
        ("arm_l",    "Tripo_ArmL"),
        ("arm_r",    "Tripo_ArmR"),
        ("skull",    "Tripo_Skull"),
        ("antler_l", "Tripo_AntlerL"),
        ("antler_r", "Tripo_AntlerR"),
        ("claw_l",   "Tripo_ClawL"),
        ("claw_r",   "Tripo_ClawR"),
    ):
        pm = tripo_m.get(part_k, {})
        for suf, key_m, kind in (("BC", "bc", "BC"), ("N", "n_gl", "NORMAL_GL"), ("R", "r", "LINEAR")):
            p_str = pm.get(key_m)
            if p_str and Path(p_str).is_file():
                tex[f"{prefix}_{suf}"] = mcu.import_texture(Path(p_str), UE_TEX_TRIPO, f"T_{prefix}_{suf}", kind)
            else:
                tex[f"{prefix}_{suf}"] = tex["FlatNormal"] if "NORMAL" in kind else (tex["White"] if kind == "BC" else tex["MidGray"])

    crow_m = manifest.get("crow", {})
    for suf, key_m, kind in (("BC", "bc", "BC"), ("N", "n_gl", "NORMAL_GL"), ("R", "r", "LINEAR"), ("M", "m", "LINEAR")):
        p_str = crow_m.get(key_m)
        if p_str and Path(p_str).is_file():
            tex[f"Crow_{suf}"] = mcu.import_texture(Path(p_str), UE_TEX_FAB, f"T_Leshen_Crow_{suf}", kind)
        else:
            tex[f"Crow_{suf}"] = tex["FlatNormal"] if "NORMAL" in kind else (tex["White"] if kind == "BC" else (tex["Black"] if suf == "M" else tex["MidGray"]))

    unique_tex_count = len(set(tex.values()))
    mcu.log(TAG, f"Imported {unique_tex_count} unique textures ({len(tex)} dict bindings, never_stream=True)")
    return tex


def import_all_meshes_and_anims():
    mcu.purge_old_mesh_and_anim_assets(UE_MESHES, UE_ANIMS)

    body_sk = mcu.import_fbx(FBX_DIR / "SK_AncientLeshen_Body.fbx", UE_MESHES, "SK_AncientLeshen_Body", "skeletal", create_phys=True)
    mcu.ensure_lod0_lock(body_sk)
    shared_skel = body_sk.get_editor_property("skeleton")

    sk_meshes = {"Body": body_sk}
    for key, fname in (
        ("SkullAntlers",     "SK_AncientLeshen_SkullAntlers"),
        ("Claws",            "SK_AncientLeshen_Claws"),
        ("MossWraps",        "SK_AncientLeshen_MossWraps"),
        ("ShoulderBranches", "SK_AncientLeshen_ShoulderBranches"),
        ("RitualFetishes",   "SK_AncientLeshen_RitualFetishes"),
        ("BlightMantle",     "SK_AncientLeshen_BlightMantle"),
        ("FrostCrystals",    "SK_AncientLeshen_FrostCrystals"),
    ):
        sk = mcu.import_fbx(FBX_DIR / f"{fname}.fbx", UE_MESHES, fname, "skeletal", skeleton=shared_skel, create_phys=False)
        mcu.ensure_lod0_lock(sk)
        sk_meshes[key] = sk

    sm_meshes = {}
    for sm_name in (
        "SM_AncientLeshen_Prop_CrowShoulder",
        "SM_AncientLeshen_Prop_CrowForearmR",
        "SM_AncientLeshen_Prop_CrowForearmL",
        "SM_AncientLeshen_Pedestal",
    ):
        sm_meshes[sm_name] = mcu.import_fbx(FBX_DIR / f"{sm_name}.fbx", UE_MESHES, sm_name, "static")

    anims = {}
    for aname in (
        "Anim_AncientLeshen_Idle",
        "Anim_AncientLeshen_WalkCycle",
        "Anim_AncientLeshen_LungeAttack",
        "Anim_AncientLeshen_HitReact",
        "Anim_AncientLeshen_DefenseBlock",
        "Anim_AncientLeshen_DeathSettle",
        "Anim_AncientLeshen_Victory",
    ):
        anims[aname] = mcu.import_fbx(FBX_DIR / f"{aname}.fbx", UE_ANIMS, aname, "anim", skeleton=shared_skel)

    mcu.log(TAG, f"Imported {len(sk_meshes)} LOD0-locked SKs, {len(sm_meshes)} SMs, {len(anims)} Anims")
    return sk_meshes, sm_meshes, anims


def build_skins(master_pbr, tex):
    def pbr_mi(
        name, tint, tex_blend, bc_t, n_t, r_t, ao_t, m_t, dn_t,
        rmin, rmax, desat=0.0, mscale=0.0, madd=0.0, spec=0.14,
        ns=0.90, dns=0.35, tile=4.0, ao_s=0.40, rim=0.08, rim_exp=3.0, rim_col=(0.76, 0.80, 0.84),
        blight_e=0.0, frost_rime=0.0, crow_top_sheen=0.0, ice_crystal_shader=0.0, hit_w=1.0, diss_w=1.0, ped_scorch_w=0.0,
        prop_h_cm=0.0, prop_side_cm=0.0, prop_rad_cm=0.0,
        shadow_lift=0.0,
    ):
        return mcu.make_mi(
            UE_MIS, name, master_pbr,
            vectors={"BaseColorTint": (*tint, 1.0), "RimColor": (*rim_col, 1.0)},
            scalars={
                "TexColorBlend": tex_blend,
                "DesaturateAmt": desat,
                "AOStrength": ao_s,
                "ShadowLift": shadow_lift,
                "RoughMin": rmin,
                "RoughMax": rmax,
                "MetallicScale": mscale,
                "MetallicAdd": madd,
                "Specular": spec,
                "NormalStrength": ns,
                "DetailNormalStrength": dns,
                "TileScale": tile,
                "RimSheen": rim,
                "RimExponent": rim_exp,
                "BlightEmber": blight_e,
                "FrostRime": frost_rime,
                "CrowTopSheen": crow_top_sheen,
                "IceCrystalMode": ice_crystal_shader,
                "HitTintWeight": hit_w,
                "DissolveWeight": diss_w,
                "PedestalScorchWeight": ped_scorch_w,
                "PropHeightOffsetCm": prop_h_cm,
                "PropSideOffsetCm": prop_side_cm,
                "PropRadOffsetCm": prop_rad_cm,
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

    # P1-1 + P2-3 + R11 P2-1 FIX: Pedestal stone rim & soil top cap (darker midnight-slate Frost rim separates crisply off cyan Marmoreal pie slices!)
    def _ped_mi(nm, tint_p, desat_p=0.0, rim_p=0.05, lift_p=0.028, rim_col_p=(0.82, 0.78, 0.74)):
        return pbr_mi(
            nm, tint=tint_p, tex_blend=0.94, desat=desat_p,
            bc_t=tex["Pedestal_Slate_BC"], n_t=tex["Rock58_N"], r_t=tex["Rock58_R"],
            ao_t=tex["Rock58_AO"], m_t=tex["Black"], dn_t=tex["Rock58_N"],
            rmin=0.88, rmax=0.98, spec=0.05, ns=0.92, dns=0.35, tile=2.8, ao_s=0.52,
            rim=rim_p, rim_col=rim_col_p, hit_w=0.0, diss_w=0.0, ped_scorch_w=0.35, shadow_lift=lift_p,
        )

    def _ped_soil_mi(nm, tint_s, desat_s=0.0, lift_s=0.036, blight_s=0.0):
        return pbr_mi(
            nm, tint=tint_s, tex_blend=0.96, desat=desat_s,
            bc_t=tex["Pedestal_Soil_BC"], n_t=tex["Rock58_N"], r_t=tex["Rock58_R"],
            ao_t=tex["Rock58_AO"], m_t=tex["Black"], dn_t=tex["Bark12_N"],
            rmin=0.90, rmax=0.99, spec=0.04, ns=1.25, dns=0.55, tile=3.6, ao_s=0.68,
            rim=0.02, rim_col=(0.65, 0.60, 0.54), blight_e=blight_s, hit_w=0.0, diss_w=0.0, ped_scorch_w=1.0, shadow_lift=lift_s,
        )

    # R18 P2-4 FIX: Rich weathered mineral-mottled dark warm-slate Default pedestal rim separating cleanly from roots & Marmoreal tiles!
    mi_ped         = _ped_mi("MI_Leshen_Pedestal_Shared", (0.78, 0.74, 0.70), desat_p=0.34, rim_p=0.08, lift_p=0.022)
    mi_ped_s2      = _ped_mi("MI_Skin2_Pedestal",         (0.42, 0.52, 0.66), desat_p=0.72, rim_p=0.16, lift_p=0.012, rim_col_p=(0.88, 0.96, 1.00))
    mi_ped_s3      = _ped_mi("MI_Skin3_Pedestal",         (0.68, 0.68, 0.70), desat_p=0.92, rim_p=0.12, lift_p=0.020, rim_col_p=(0.95, 0.54, 0.22))
    mi_ped_soil_s1 = _ped_soil_mi("MI_Skin1_PedestalSoil", (0.70, 0.68, 0.66), desat_s=0.45, lift_s=0.024)
    mi_ped_soil_s2 = _ped_soil_mi("MI_Skin2_PedestalSoil", (0.44, 0.56, 0.72), desat_s=0.88, lift_s=0.022)
    mi_ped_soil_s3 = _ped_soil_mi("MI_Skin3_PedestalSoil", (0.52, 0.50, 0.49), desat_s=0.96, lift_s=0.018, blight_s=0.18)

    def _make_skin_suite(
        prefix, bark_tint, bark_desat, bone_tint, bone_desat, antler_tint, claw_tint,
        moss_tint, moss_desat, crow_tint, crow_rim, rim_col, bark_rim=0.012, blight_e=0.0,
        claw_desat=None, crow_rim_col=(0.66, 0.76, 0.88), ped_mats=None,
        bark_lift=0.038, antler_lift=0.055, moss_lift=0.016, claw_lift=0.025,
        claw_rim=0.04, fetish_tint=None, fetish_blight=0.0, crow_lift=0.014, moss_tex_blend=0.80,
        frost_rime=0.0, moss_frost_rime=0.0, crow_rim_exp=3.6, skull_lift=0.022,
        crow_frost_rime=0.0, crow_blight_e=0.0, crow_top_sheen=0.0, ice_crystal_mode=False,
    ):
        c_desat = bark_desat * 0.65 if claw_desat is None else claw_desat
        # P2-2 + P1-1 FIX: Rich warm #5A4030 matte woodland bark (+ optional directional upward FrostRime on Skin 2!)
        mi_trunk = pbr_mi(
            f"MI_{prefix}_Trunk", tint=bark_tint, tex_blend=1.0, desat=bark_desat,
            bc_t=tex["Tripo_Trunk_BC"], n_t=tex["Tripo_Trunk_N"], r_t=tex["Tripo_Trunk_R"],
            ao_t=tex["White"], m_t=tex["Black"], dn_t=tex["Bark12_N"],
            rmin=0.95, rmax=1.00, spec=0.008, ns=0.82, dns=0.34, tile=4.2, ao_s=0.0,
            rim=bark_rim, rim_col=rim_col, blight_e=blight_e, frost_rime=frost_rime, shadow_lift=bark_lift,
        )
        # R12 P1-3 + Pass 15c FIX: Fixed prop_side_cm (+/-34cm) on arms & claws guarantees 100% pure bottom-up Z burn inside limbs (mathematically zero floating claw tips!)
        mi_arml = pbr_mi(
            f"MI_{prefix}_ArmL", tint=bark_tint, tex_blend=1.0, desat=bark_desat,
            bc_t=tex["Tripo_ArmL_BC"], n_t=tex["Tripo_ArmL_N"], r_t=tex["Tripo_ArmL_R"],
            ao_t=tex["White"], m_t=tex["Black"], dn_t=tex["Bark12_N"],
            rmin=0.93, rmax=0.99, spec=0.015, ns=0.82, dns=0.34, tile=4.2, ao_s=0.0,
            rim=bark_rim, rim_col=rim_col, blight_e=blight_e * 0.42, frost_rime=frost_rime, prop_side_cm=34.0, shadow_lift=bark_lift,
        )
        mi_armr = pbr_mi(
            f"MI_{prefix}_ArmR", tint=bark_tint, tex_blend=1.0, desat=bark_desat,
            bc_t=tex["Tripo_ArmR_BC"], n_t=tex["Tripo_ArmR_N"], r_t=tex["Tripo_ArmR_R"],
            ao_t=tex["White"], m_t=tex["Black"], dn_t=tex["Bark12_N"],
            rmin=0.93, rmax=0.99, spec=0.015, ns=0.82, dns=0.34, tile=4.2, ao_s=0.0,
            rim=bark_rim, rim_col=rim_col, blight_e=blight_e * 0.42, frost_rime=frost_rime, prop_side_cm=-34.0, shadow_lift=bark_lift,
        )
        # R11 P1-2 FIX: Chalkier porous matte deer skull bone (Rough 0.84..0.96, Spec 0.06) contrasting clearly against smoother worn-ivory antlers!
        mi_skull = pbr_mi(
            f"MI_{prefix}_Skull", tint=bone_tint, tex_blend=1.0, desat=bone_desat,
            bc_t=tex["Tripo_Skull_BC"], n_t=tex["Tripo_Skull_N"], r_t=tex["Tripo_Skull_R"],
            ao_t=tex["White"], m_t=tex["Black"], dn_t=tex["Wood51_N"],
            rmin=0.84, rmax=0.96, spec=0.06, ns=0.98, dns=0.08, tile=6.0, ao_s=0.0,
            rim=0.03, rim_col=rim_col, hit_w=0.76, shadow_lift=skull_lift,
        )
        # R12 P2-1 FIX: Dry weathered bone antlers (Rough 0.68..0.92, Spec 0.14) — never glossy plastic tips, while subtly distinct from chalky skull!
        mi_antl = pbr_mi(
            f"MI_{prefix}_AntlerL", tint=antler_tint, tex_blend=0.76, desat=bone_desat,
            bc_t=tex["Tripo_AntlerL_BC"], n_t=tex["Tripo_AntlerL_N"], r_t=tex["Tripo_AntlerL_R"],
            ao_t=tex["White"], m_t=tex["Black"], dn_t=tex["Wood66_N"],
            rmin=0.68, rmax=0.92, spec=0.14, ns=0.72, dns=0.20, tile=5.0, ao_s=0.0,
            rim=0.05, rim_col=rim_col, hit_w=0.86, shadow_lift=antler_lift,
        )
        mi_antr = pbr_mi(
            f"MI_{prefix}_AntlerR", tint=antler_tint, tex_blend=0.76, desat=bone_desat,
            bc_t=tex["Tripo_AntlerR_BC"], n_t=tex["Tripo_AntlerR_N"], r_t=tex["Tripo_AntlerR_R"],
            ao_t=tex["White"], m_t=tex["Black"], dn_t=tex["Wood66_N"],
            rmin=0.68, rmax=0.92, spec=0.14, ns=0.72, dns=0.20, tile=5.0, ao_s=0.0,
            rim=0.05, rim_col=rim_col, hit_w=0.86, shadow_lift=antler_lift,
        )
        mi_clawl = pbr_mi(
            f"MI_{prefix}_ClawL", tint=claw_tint, tex_blend=1.0, desat=c_desat,
            bc_t=tex["Tripo_ClawL_BC"], n_t=tex["Tripo_ClawL_N"], r_t=tex["Tripo_ClawL_R"],
            ao_t=tex["White"], m_t=tex["Black"], dn_t=tex["Wood51_N"],
            rmin=0.80, rmax=0.94, spec=0.08, ns=0.88, dns=0.22, tile=5.0, ao_s=0.0,
            rim=claw_rim, rim_col=rim_col, frost_rime=frost_rime * 0.45, hit_w=0.84, prop_side_cm=34.0, shadow_lift=claw_lift,
        )
        mi_clawr = pbr_mi(
            f"MI_{prefix}_ClawR", tint=claw_tint, tex_blend=1.0, desat=c_desat,
            bc_t=tex["Tripo_ClawR_BC"], n_t=tex["Tripo_ClawR_N"], r_t=tex["Tripo_ClawR_R"],
            ao_t=tex["White"], m_t=tex["Black"], dn_t=tex["Wood51_N"],
            rmin=0.80, rmax=0.94, spec=0.08, ns=0.88, dns=0.22, tile=5.0, ao_s=0.0,
            rim=claw_rim, rim_col=rim_col, frost_rime=frost_rime * 0.45, hit_w=0.84, prop_side_cm=-34.0, shadow_lift=claw_lift,
        )
        # R17 P1-3 FIX: 100% pure dead-matte velvet diffuse moss (rmin=0.99, spec=0.0, rim=0.0 -> zero satin specular highlight matching bark in 02 closeup!)
        mi_moss = pbr_mi(
            f"MI_{prefix}_MossWraps", tint=moss_tint, tex_blend=0.84 if moss_tex_blend <= 0.84 else moss_tex_blend, desat=moss_desat,
            bc_t=tex["Moss02_BC"], n_t=tex["Moss02_N"], r_t=tex["Moss02_R"],
            ao_t=tex["Moss02_AO"], m_t=tex["Black"], dn_t=tex["Moss02_N"],
            rmin=0.99, rmax=1.00, spec=0.00, ns=0.65, dns=0.40, tile=10.5, ao_s=0.38,
            rim=0.00 if moss_frost_rime <= 0.01 else 0.08, rim_exp=2.4,
            rim_col=rim_col,
            frost_rime=moss_frost_rime, shadow_lift=moss_lift,
        )
        mi_branch = pbr_mi(
            f"MI_{prefix}_Branches", tint=(bark_tint[0] * 0.90, bark_tint[1] * 0.88, bark_tint[2] * 0.84), tex_blend=0.92, desat=bark_desat,
            bc_t=tex["Bark12_BC"], n_t=tex["Bark12_N"], r_t=tex["Bark12_R"],
            ao_t=tex["Bark12_AO"], m_t=tex["Black"], dn_t=tex["Wood66_N"],
            rmin=0.93, rmax=0.99, spec=0.015, ns=0.76, dns=0.24, tile=3.5, ao_s=0.35,
            rim=bark_rim, rim_col=rim_col, frost_rime=frost_rime, shadow_lift=bark_lift,
        )
        # R21 P1-1 + P1-2 FIX: High-contrast 55-deg-readable strap & cage materials:
        # Frost gets pale frosted silver-slate braided leather straps; Cinder gets dark forged metallic iron straps & ribbed lantern cage!
        if ice_crystal_mode:
            mi_fetish_cord = pbr_mi(
                f"MI_{prefix}_FetishCord", tint=(0.56, 0.68, 0.84), tex_blend=0.80, desat=0.45,
                bc_t=tex["Bark12_BC"], n_t=tex["Bark12_N"], r_t=tex["Bark12_R"],
                ao_t=tex["Bark12_AO"], m_t=tex["Black"], dn_t=tex["Fabric61_N"],
                rmin=0.70, rmax=0.88, spec=0.18, ns=0.85, dns=0.35, tile=5.0, ao_s=0.30,
                rim=0.28, rim_col=(0.86, 0.96, 1.00), blight_e=0.0, frost_rime=0.52, hit_w=0.86, shadow_lift=0.06,
            )
        elif fetish_blight > 0:
            mi_fetish_cord = pbr_mi(
                f"MI_{prefix}_FetishCord", tint=(0.28, 0.26, 0.25), tex_blend=0.75, desat=0.85,
                bc_t=tex["Pedestal_Slate_BC"], n_t=tex["Rock58_N"], r_t=tex["Rock58_R"],
                ao_t=tex["Rock58_AO"], m_t=tex["Black"], dn_t=tex["Rock58_N"],
                rmin=0.38, rmax=0.60, madd=0.52, spec=0.48, ns=0.85, dns=0.32, tile=4.5, ao_s=0.35,
                rim=0.30, rim_col=(0.95, 0.62, 0.36), blight_e=0.0, frost_rime=0.0, hit_w=0.86, shadow_lift=0.04,
            )
        else:
            mi_fetish_cord = pbr_mi(
                f"MI_{prefix}_FetishCord", tint=(bark_tint[0] * 0.55, bark_tint[1] * 0.55, bark_tint[2] * 0.58), tex_blend=0.88, desat=0.70,
                bc_t=tex["Bark12_BC"], n_t=tex["Bark12_N"], r_t=tex["Bark12_R"],
                ao_t=tex["Bark12_AO"], m_t=tex["Black"], dn_t=tex["Fabric61_N"],
                rmin=0.82, rmax=0.95, spec=0.08, ns=0.85, dns=0.30, tile=5.0, ao_s=0.35,
                rim=0.10, rim_col=rim_col, blight_e=0.0, frost_rime=frost_rime * 0.35, hit_w=0.86, shadow_lift=0.025,
            )
        f_tint = fetish_tint or bone_tint
        if ice_crystal_mode:
            # R18 P1-1 FIX: Optical refractive crystalline glacier-ice (IceCrystalMode=1.0 -> deep sapphire caustic core + sharp white-ice Fresnel edges + diamond mirror glints!)
            mi_fetish = pbr_mi(
                f"MI_{prefix}_Fetishes", tint=(0.30, 0.72, 1.00), tex_blend=0.25, desat=0.10,
                bc_t=tex["White"], n_t=tex["FlatNormal"], r_t=tex["Rock58_R"],
                ao_t=tex["White"], m_t=tex["Black"], dn_t=tex["FlatNormal"],
                rmin=0.02, rmax=0.08, mscale=0.0, madd=0.08, spec=1.00, ns=0.0, dns=0.0, tile=4.0, ao_s=0.15,
                rim=0.0, rim_exp=2.4, rim_col=(0.82, 0.96, 1.00), frost_rime=0.0, ice_crystal_shader=1.0, hit_w=0.86, shadow_lift=0.04,
            )
            mi_frost = pbr_mi(
                f"MI_{prefix}_FrostCrystals", tint=(0.20, 0.58, 0.96), tex_blend=0.30, desat=0.10,
                bc_t=tex["Rock58_AO"], n_t=tex["FlatNormal"], r_t=tex["Rock58_R"],
                ao_t=tex["Rock58_AO"], m_t=tex["Black"], dn_t=tex["FlatNormal"],
                rmin=0.02, rmax=0.08, mscale=0.0, madd=0.10, spec=1.00, ns=0.0, dns=0.0, tile=4.5, ao_s=0.35,
                rim=0.0, rim_exp=2.4, rim_col=(0.82, 0.96, 1.00), frost_rime=0.0, ice_crystal_shader=1.0, hit_w=0.86, shadow_lift=0.02,
            )
        else:
            mi_fetish = pbr_mi(
                f"MI_{prefix}_Fetishes", tint=f_tint, tex_blend=0.55, desat=0.25 if fetish_blight > 0 else bone_desat,
                bc_t=tex["Tripo_Skull_BC"], n_t=tex["Wood51_N"], r_t=tex["Wood51_R"],
                ao_t=tex["White"], m_t=tex["Black"], dn_t=tex["Wood66_N"],
                rmin=0.16 if fetish_blight > 0 else 0.62, rmax=0.36 if fetish_blight > 0 else 0.84,
                spec=0.72 if fetish_blight > 0 else 0.16, ns=0.55, dns=0.20, tile=4.0, ao_s=0.0,
                rim=0.88 if fetish_blight > 0 else 0.12, rim_exp=2.2 if fetish_blight > 0 else 3.0,
                rim_col=(1.00, 0.56, 0.14) if fetish_blight > 0 else rim_col,
                blight_e=fetish_blight, hit_w=0.86, shadow_lift=0.08,
            )
            mi_frost = pbr_mi(
                f"MI_{prefix}_FrostCrystals", tint=(0.60, 0.90, 1.20), tex_blend=0.36, desat=0.40,
                bc_t=tex["White"], n_t=tex["Rock58_N"], r_t=tex["Rock58_R"],
                ao_t=tex["White"], m_t=tex["Black"], dn_t=tex["Rock58_N"],
                rmin=0.06, rmax=0.20, spec=0.95, ns=0.42, dns=0.18, tile=3.0, ao_s=0.0,
                rim=1.22, rim_exp=2.0, rim_col=(0.48, 0.92, 1.00), frost_rime=0.42, hit_w=0.86, shadow_lift=0.10,
            )
        # Swappable Silhouette-Level BlightMantle (deep charred-wood shoulder/dorsal thorn crown with ember crevices matching Ashen Blight trunk!)
        mi_mantle = pbr_mi(
            f"MI_{prefix}_BlightMantle", tint=(bark_tint[0] * 0.68, bark_tint[1] * 0.65, bark_tint[2] * 0.63), tex_blend=0.95, desat=bark_desat,
            bc_t=tex["Bark12_BC"], n_t=tex["Bark12_N"], r_t=tex["Bark12_R"],
            ao_t=tex["Bark12_AO"], m_t=tex["Black"], dn_t=tex["Wood66_N"],
            rmin=0.90, rmax=0.98, spec=0.025, ns=1.05, dns=0.45, tile=4.6, ao_s=0.48,
            rim=max(0.24, bark_rim), rim_col=rim_col, blight_e=blight_e * 1.35, shadow_lift=bark_lift * 0.95,
        )
        # R14 P1-5 FIX: Authentic velvety matte-satin raven plumage (rmin=0.58..0.84, spec=0.20 -> zero wet-plastic breast highlight in 02 closeup!)
        mi_crow_sh = pbr_mi(
            f"MI_{prefix}_Crow", tint=crow_tint, tex_blend=0.90, desat=0.72,
            bc_t=tex["Crow_BC"], n_t=tex["Crow_N"], r_t=tex["Crow_R"],
            ao_t=tex["White"], m_t=tex["Black"], dn_t=tex["Fabric61_N"],
            rmin=0.58, rmax=0.84, spec=0.20, ns=0.88, dns=0.24, tile=6.0, ao_s=0.0,
            rim=crow_rim, rim_exp=crow_rim_exp, rim_col=crow_rim_col,
            blight_e=crow_blight_e, frost_rime=crow_frost_rime, crow_top_sheen=crow_top_sheen, hit_w=0.85, diss_w=1.0,
            prop_h_cm=156.0, prop_side_cm=22.0, prop_rad_cm=24.0, shadow_lift=crow_lift,
        )
        mi_crow_arm_r = pbr_mi(
            f"MI_{prefix}_CrowArmR", tint=crow_tint, tex_blend=0.90, desat=0.72,
            bc_t=tex["Crow_BC"], n_t=tex["Crow_N"], r_t=tex["Crow_R"],
            ao_t=tex["White"], m_t=tex["Black"], dn_t=tex["Fabric61_N"],
            rmin=0.58, rmax=0.84, spec=0.20, ns=0.88, dns=0.24, tile=6.0, ao_s=0.0,
            rim=crow_rim, rim_exp=crow_rim_exp, rim_col=crow_rim_col,
            blight_e=crow_blight_e, frost_rime=crow_frost_rime, crow_top_sheen=crow_top_sheen, hit_w=0.85, diss_w=1.0,
            prop_h_cm=106.0, prop_side_cm=-42.0, prop_rad_cm=38.0, shadow_lift=crow_lift,
        )
        mi_crow_arm_l = pbr_mi(
            f"MI_{prefix}_CrowArmL", tint=crow_tint, tex_blend=0.90, desat=0.72,
            bc_t=tex["Crow_BC"], n_t=tex["Crow_N"], r_t=tex["Crow_R"],
            ao_t=tex["White"], m_t=tex["Black"], dn_t=tex["Fabric61_N"],
            rmin=0.58, rmax=0.84, spec=0.20, ns=0.88, dns=0.24, tile=6.0, ao_s=0.0,
            rim=crow_rim, rim_exp=crow_rim_exp, rim_col=crow_rim_col,
            blight_e=crow_blight_e, frost_rime=crow_frost_rime, crow_top_sheen=crow_top_sheen, hit_w=0.85, diss_w=1.0,
            prop_h_cm=106.0, prop_side_cm=42.0, prop_rad_cm=38.0, shadow_lift=crow_lift,
        )
        return {
            "Body": [mi_trunk, mi_arml, mi_armr],
            "SkullAntlers": [mi_skull, mi_antl, mi_antr],
            "Claws": [mi_clawl, mi_clawr],
            "MossWraps": [mi_moss],
            "ShoulderBranches": [mi_branch],
            "RitualFetishes": [mi_fetish_cord, mi_fetish],
            "BlightMantle": [mi_mantle],
            "FrostCrystals": [mi_frost, mi_fetish_cord],
            "CrowShoulder": [mi_crow_sh],
            "CrowForearmR": [mi_crow_arm_r],
            "CrowForearmL": [mi_crow_arm_l],
            "Pedestal": ped_mats or [mi_ped, mi_ped_soil_s1],
        }

    # SKIN 1: Ancient Forest (R18 P1-3 + P1-5 FIX: exact concept #5A4030 weathered bark umber, #4E5A36 muted olive moss & deep #141414 raven-black crows with neutral silver-graphite rim!)
    m1 = _make_skin_suite(
        "Skin1",
        bark_tint=(0.88, 0.80, 0.70), bark_desat=0.22,
        bone_tint=(1.02, 0.98, 0.92), bone_desat=0.06,
        antler_tint=(0.94, 0.84, 0.72),
        claw_tint=(0.98, 0.93, 0.86),
        moss_tint=(0.56, 0.60, 0.37), moss_desat=0.52,
        crow_tint=(0.17, 0.18, 0.21), crow_rim=0.56,
        rim_col=(0.76, 0.73, 0.66), bark_rim=0.015,
        crow_rim_col=(0.60, 0.66, 0.74), ped_mats=[mi_ped, mi_ped_soil_s1],
        bark_lift=0.040, antler_lift=0.055, moss_lift=0.020, claw_lift=0.025, crow_lift=0.014, crow_rim_exp=4.0, crow_top_sheen=0.17,
    )
    all_props = [
        ("CrowShoulder", "SM_AncientLeshen_Prop_CrowShoulder", "Socket_ShoulderL_Crow"),
        ("CrowForearmR", "SM_AncientLeshen_Prop_CrowForearmR", "Socket_ForearmR_Crow"),
        ("CrowForearmL", "SM_AncientLeshen_Prop_CrowForearmL", "Socket_ForearmL_Crow"),
    ]
    s1 = {"id": "classic", "hidden_parts": ["RitualFetishes", "BlightMantle", "FrostCrystals"], "hidden_props": [], "props": all_props, "materials": m1}

    # SKIN 2: Winter Frostwood (R21 P1-1 + P1-2 + P2-3 FIX: bespoke triple-shard glacier icicles on FrostCrystals + frost-rimed crow tips!)
    m2 = _make_skin_suite(
        "Skin2",
        bark_tint=(0.56, 0.74, 0.98), bark_desat=0.98,
        bone_tint=(1.12, 1.18, 1.28), bone_desat=0.68,
        antler_tint=(1.18, 1.26, 1.36),
        claw_tint=(1.02, 1.12, 1.24),
        moss_tint=(0.82, 0.96, 1.16), moss_desat=0.98,
        crow_tint=(0.20, 0.24, 0.32), crow_rim=0.66,
        rim_col=(0.88, 0.96, 1.00), bark_rim=0.16,
        claw_desat=0.86, crow_rim_col=(0.76, 0.90, 1.00), ped_mats=[mi_ped_s2, mi_ped_soil_s2],
        bark_lift=0.068, antler_lift=0.080, moss_lift=0.044, claw_lift=0.042,
        fetish_tint=(0.44, 0.86, 1.00), crow_lift=0.018, moss_tex_blend=0.86,
        frost_rime=0.62, moss_frost_rime=0.76, crow_rim_exp=3.4, crow_frost_rime=0.20, crow_top_sheen=0.20, ice_crystal_mode=True,
    )
    s2 = {"id": "frostwood", "hidden_parts": ["RitualFetishes", "BlightMantle"], "hidden_props": [], "props": all_props, "materials": m2}

    # SKIN 3: Ashen Blight (R25 P1-2 FIX: clean pure obsidian-raven crows with neutral silver-graphite rim — ZERO warm tan/ochre wing-top bleed!)
    m3 = _make_skin_suite(
        "Skin3",
        bark_tint=(0.82, 0.79, 0.78), bark_desat=0.98,
        bone_tint=(0.88, 0.84, 0.80), bone_desat=0.72,
        antler_tint=(0.86, 0.80, 0.74),
        claw_tint=(0.76, 0.72, 0.67),
        moss_tint=(0.38, 0.34, 0.30), moss_desat=0.98,
        crow_tint=(0.18, 0.18, 0.20), crow_rim=0.60,
        rim_col=(1.00, 0.64, 0.30), bark_rim=0.08, blight_e=0.62,
        claw_desat=0.86, crow_rim_col=(0.70, 0.68, 0.68), ped_mats=[mi_ped_s3, mi_ped_soil_s3],
        bark_lift=0.072, antler_lift=0.068, moss_lift=0.024, claw_lift=0.048,
        claw_rim=0.18, fetish_tint=(1.42, 0.56, 0.12), fetish_blight=0.36,
        crow_lift=0.020, crow_rim_exp=3.4, skull_lift=0.044, crow_blight_e=0.0, crow_top_sheen=0.14,
    )
    s3 = {
        "id": "ashen_blight",
        "hidden_parts": ["MossWraps", "ShoulderBranches", "FrostCrystals"],
        "hidden_props": [],
        "props": all_props,
        "materials": m3,
    }
    return s1, s2, s3, [mi_ped, mi_ped_soil_s1]


def main():
    t0 = time.time()
    tex = import_all_textures()
    sk_meshes, sm_meshes, anims = import_all_meshes_and_anims()

    fwd_yaw, sock_rep = mcu.install_real_skeletal_mesh_sockets(
        sk_meshes["Body"],
        sm_meshes,
        FBX_DIR / "sockets_ue5.json",
        compass_prop_name="SM_AncientLeshen_Prop_CrowShoulder",
        compass_expect="back_ctr",
    )
    max_err_cm = max(v["readback_error_cm"] for v in sock_rep.values())
    mcu.log(TAG, f"Sockets installed ({len(sock_rep)}): max_readback_error_cm={max_err_cm} fwd_yaw={fwd_yaw:.2f} detail={sock_rep}")
    if max_err_cm > 0.05:
        raise RuntimeError(f"Socket readback error too high: {max_err_cm} cm (> 0.05 cm)")

    master_pbr = build_leshen_pbr_master(UE_MATS, tex)
    s1, s2, s3, ped_mats_s1 = build_skins(master_pbr, tex)
    mi_ped = ped_mats_s1[0]

    # Bind default Skin 1 MIs onto base .uasset meshes (including BOTH pedestal slots: stone rim + dark forest soil cap!)
    for key, sk in sk_meshes.items():
        if key in s1["materials"]:
            mcu.bind_base_mesh_materials(sk, s1["materials"][key])
    mcu.bind_base_mesh_materials(sm_meshes["SM_AncientLeshen_Prop_CrowShoulder"], s1["materials"]["CrowShoulder"])
    mcu.bind_base_mesh_materials(sm_meshes["SM_AncientLeshen_Prop_CrowForearmR"], s1["materials"]["CrowForearmR"])
    mcu.bind_base_mesh_materials(sm_meshes["SM_AncientLeshen_Prop_CrowForearmL"], s1["materials"]["CrowForearmL"])
    mcu.bind_base_mesh_materials(sm_meshes["SM_AncientLeshen_Pedestal"], ped_mats_s1)

    # Attach real US08ContactAnimNotify at frame 8 (0.3333s) on Anim_AncientLeshen_LungeAttack
    contact_notifies = mcu.attach_s08_contact_notify(anims["Anim_AncientLeshen_LungeAttack"], frame=8, fps=24.0)

    # Create isolated showcase level with world-name safety guard
    level_sub = u.get_editor_subsystem(u.LevelEditorSubsystem)
    if EAL.does_asset_exist(UE_LEVEL):
        EAL.delete_asset(UE_LEVEL)
    level_sub.new_level(UE_LEVEL)
    world = u.EditorLevelLibrary.get_editor_world()
    if "L_AncientLeshenModularShowcase" not in str(world.get_name()):
        raise RuntimeError(f"SAFETY ABORT: wrong world '{world.get_name()}'!")

    mcu.setup_clean_studio_v2(UE_MATS)

    # P2-3 FIX: Subtle cool studio back-rim light carves clean silhouette separation on dark crows & deep bark without washing backdrop!
    studio_rim = u.EditorLevelLibrary.spawn_actor_from_class(
        u.DirectionalLight, u.Vector(-300, 0, 320), u.Rotator(pitch=-18.0, yaw=158.0, roll=0.0)
    )
    studio_rim.set_actor_label("Studio_CoolBackRim")
    studio_rim.light_component.set_editor_property("intensity", 1.65)
    studio_rim.light_component.set_editor_property("light_color", u.Color(215, 232, 255, 255))
    studio_rim.light_component.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
    studio_rim.light_component.set_editor_property("cast_shadows", False)

    # Neutral dark-charcoal museum studio backdrop (matching sheet-ancient-leshen.png #2A2A2A!) so black crows read crisply!
    mi_bg_charcoal = mcu.make_mi(
        UE_MIS, "MI_Leshen_StudioBackdrop", u.load_asset(f"{UE_MATS}/M_Studio_Backdrop"),
        vectors={"BgColor": (0.11, 0.115, 0.125, 1.0)},
        scalars={"Rough": 0.96, "Spec": 0.02},
    )
    for a in u.EditorLevelLibrary.get_all_level_actors():
        if a.get_actor_label() == "Studio_Backdrop":
            a.set_actor_location(u.Vector(-520, 0, 320), False, False)
            a.set_actor_scale3d(u.Vector(0.5, 160.0, 36.0))
            a.static_mesh_component.set_material(0, mi_bg_charcoal)
        elif a.get_actor_label() == "Studio_Floor":
            # F1 FIX: Pedestal bottom now sits cleanly at Z=0.0 (100cm cube centered at Z=-50.0 -> top face flush at Z=0.0!)
            a.set_actor_location(u.Vector(0, 0, -50.0), False, False)
            a.static_mesh_component.set_material(0, mi_bg_charcoal)

    parts_sk = {k: v for k, v in sk_meshes.items() if k != "Body"}
    ped_sm = sm_meshes["SM_AncientLeshen_Pedestal"]

    # CRITICAL UE PYTHON RULE: ALWAYS use keyword args u.Rotator(pitch=..., yaw=..., roll=...)! (Positional is roll, pitch, yaw!)
    # Group A: P1-5 FIX — Perspective-corrected true 0 / 90 / 180 / 270 orthographic-style 4-view turnaround (telephoto camera @ X=1040, FOV=38)!
    _, grp_t0 = mcu.spawn_modular_character("Turn_Front", u.Vector(0,  255, 0), u.Rotator(pitch=0.0, yaw=   0.0, roll=0.0), sk_meshes["Body"], parts_sk, sm_meshes, s1, anims["Anim_AncientLeshen_Idle"], 0.50, ped_sm, mi_ped)
    _, grp_t1 = mcu.spawn_modular_character("Turn_SideR", u.Vector(0,   85, 0), u.Rotator(pitch=0.0, yaw= -94.7, roll=0.0), sk_meshes["Body"], parts_sk, sm_meshes, s1, anims["Anim_AncientLeshen_Idle"], 0.50, ped_sm, mi_ped)
    _, grp_t2 = mcu.spawn_modular_character("Turn_Back",  u.Vector(0,  -85, 0), u.Rotator(pitch=0.0, yaw= 180.0, roll=0.0), sk_meshes["Body"], parts_sk, sm_meshes, s1, anims["Anim_AncientLeshen_Idle"], 0.50, ped_sm, mi_ped)
    _, grp_t3 = mcu.spawn_modular_character("Turn_SideL", u.Vector(0, -255, 0), u.Rotator(pitch=0.0, yaw= 103.8, roll=0.0), sk_meshes["Body"], parts_sk, sm_meshes, s1, anims["Anim_AncientLeshen_Idle"], 0.50, ped_sm, mi_ped)
    # Dedicated solo actor at origin for 02_closeup_head_antlers.png
    a_solo, grp_solo = mcu.spawn_modular_character("Solo_Closeup", u.Vector(0, 0, 0), u.Rotator(pitch=0.0, yaw=0.0, roll=0.0), sk_meshes["Body"], parts_sk, sm_meshes, s1, anims["Anim_AncientLeshen_Idle"], 0.50, ped_sm, mi_ped)

    # Group B: R11 P1-6 FIX — Tighter 2400x760 cinematic framing (figures fill ~78% vertical height!) with zero claw overlap (205cm spacing)!
    anim_strip_specs = [
        ("Anim_Idle",     615,   0.0, "Anim_AncientLeshen_Idle",         0.50),
        ("Anim_Walk",     410,  22.0, "Anim_AncientLeshen_WalkCycle",    0.15),
        ("Anim_Lunge",    210, -48.0, "Anim_AncientLeshen_LungeAttack",  0.3333),
        ("Anim_Hit",       -5,  18.0, "Anim_AncientLeshen_HitReact",     0.21),
        ("Anim_Block",   -210,  14.0, "Anim_AncientLeshen_DefenseBlock", 0.42),
        ("Anim_Death",   -415,  42.0, "Anim_AncientLeshen_DeathSettle",  1.25),
        ("Anim_Victory", -615,  -8.0, "Anim_AncientLeshen_Victory",      0.92),
    ]
    grp_anims = []
    for lbl, y_pos, yaw_d, anm_k, t_s in anim_strip_specs:
        _, g_a = mcu.spawn_modular_character(lbl, u.Vector(0, y_pos, 0), u.Rotator(pitch=0.0, yaw=yaw_d, roll=0.0), sk_meshes["Body"], parts_sk, sm_meshes, s1, anims[anm_k], t_s, ped_sm, mi_ped)
        grp_anims.extend(g_a)
    # R18 P1-2 FIX: Exact CANDELAS mirror of setup_clean_studio_v2's Studio_ActionKey (at y=-610) plus symmetric far-edge rims
    # so Pose 1 (y=+615) & Pose 7 (y=-615, incl. left-shoulder crow) match center strip lighting evenly with zero floor glare cutoff!
    for elbl, eloc, etgt, einten, ecol in (
        ("Studio_LeftEdgeKey", u.Vector(280,  610, 232), u.Vector(0,  570, 117), 26.0, u.Color(255, 246, 236, 255)),
        ("Studio_RimFarL",     u.Vector(-240, 640, 262), u.Vector(0,  615, 147), 44.0, u.Color(225, 238, 255, 255)),
        ("Studio_RimFarR",     u.Vector(-240,-640, 262), u.Vector(0, -615, 147), 44.0, u.Color(225, 238, 255, 255)),
    ):
        rl = u.EditorLevelLibrary.spawn_actor_from_class(
            u.RectLight, eloc, u.MathLibrary.find_look_at_rotation(eloc, etgt)
        )
        rl.set_actor_label(elbl)
        rl.light_component.set_editor_property("intensity_units", u.LightUnits.CANDELAS)
        rl.light_component.set_editor_property("intensity", einten)
        rl.light_component.set_editor_property("light_color", ecol)
        rl.light_component.set_editor_property("source_width", 240.0)
        rl.light_component.set_editor_property("source_height", 240.0)
        rl.light_component.set_editor_property("attenuation_radius", 2400.0)
        try:
            rl.light_component.set_editor_property("barn_door_angle", 88.0)
        except Exception:
            pass
        rl.light_component.set_editor_property("cast_shadows", False)

    # Group C: R21 P2-1 FIX — Perspective-corrected dead-on-axis Front/Back alignment across ALL 5 figures (camera @ X=1040, Y=0)!
    _, grp_s1  = mcu.spawn_modular_character("Skin1_Classic",    u.Vector(0,  310, 0), u.Rotator(pitch=0.0, yaw= -16.6, roll=0.0), sk_meshes["Body"], parts_sk, sm_meshes, s1, anims["Anim_AncientLeshen_Idle"], 0.50, ped_sm, s1["materials"]["Pedestal"][0])
    _, grp_s2  = mcu.spawn_modular_character("Skin2_FrostFront", u.Vector(0,  155, 0), u.Rotator(pitch=0.0, yaw=  -8.5, roll=0.0), sk_meshes["Body"], parts_sk, sm_meshes, s2, anims["Anim_AncientLeshen_Idle"], 0.50, ped_sm, s2["materials"]["Pedestal"][0])
    _, grp_s2b = mcu.spawn_modular_character("Skin2_FrostBack",  u.Vector(0,    0, 0), u.Rotator(pitch=0.0, yaw= 180.0, roll=0.0), sk_meshes["Body"], parts_sk, sm_meshes, s2, anims["Anim_AncientLeshen_Idle"], 0.50, ped_sm, s2["materials"]["Pedestal"][0])
    _, grp_s3  = mcu.spawn_modular_character("Skin3_AshenFront", u.Vector(0, -155, 0), u.Rotator(pitch=0.0, yaw=   8.5, roll=0.0), sk_meshes["Body"], parts_sk, sm_meshes, s3, anims["Anim_AncientLeshen_Idle"], 0.50, ped_sm, s3["materials"]["Pedestal"][0])
    _, grp_s3b = mcu.spawn_modular_character("Skin3_AshenBack",  u.Vector(0, -310, 0), u.Rotator(pitch=0.0, yaw=-163.4, roll=0.0), sk_meshes["Body"], parts_sk, sm_meshes, s3, anims["Anim_AncientLeshen_Idle"], 0.50, ped_sm, s3["materials"]["Pedestal"][0])
    _apply_ped_mats(grp_s1,  s1["materials"]["Pedestal"])
    _apply_ped_mats(grp_s2,  s2["materials"]["Pedestal"])
    _apply_ped_mats(grp_s2b, s2["materials"]["Pedestal"])
    _apply_ped_mats(grp_s3,  s3["materials"]["Pedestal"])
    _apply_ped_mats(grp_s3b, s3["materials"]["Pedestal"])

    # Group D: R14 P0-1 + P0-2 FIX — Clean museum-grade 3-figure Combat VFX showcase:
    # 1) LungeAttack f8 (0.3333s), 2) Crevice-preserving Crimson HitTint (CPD 12=1.0),
    # 3) Grounded Shallow 22-deg Bottom-Up Diagonal AshDissolve (CPD 13=0.17, CPD 14=1.0) on 100% clean un-melted slate pedestal!
    a_v_lg, grp_v_lg = mcu.spawn_modular_character("VFX_Lunge",          u.Vector(0,  235, 0), u.Rotator(pitch=0.0, yaw=-54.0, roll=0.0), sk_meshes["Body"], parts_sk, sm_meshes, s1, anims["Anim_AncientLeshen_LungeAttack"], 0.3333, ped_sm, mi_ped)
    _, grp_v_ht  = mcu.spawn_modular_character("VFX_HitTint",        u.Vector(0,    0, 0), u.Rotator(pitch=0.0, yaw=  0.0, roll=0.0), sk_meshes["Body"], parts_sk, sm_meshes, s1, anims["Anim_AncientLeshen_Idle"], 0.50, ped_sm, mi_ped)
    _, grp_v_ds1 = mcu.spawn_modular_character("VFX_AshDissolveLow", u.Vector(0, -235, 0), u.Rotator(pitch=0.0, yaw=  0.0, roll=0.0), sk_meshes["Body"], parts_sk, sm_meshes, s1, anims["Anim_AncientLeshen_Idle"], 0.50, ped_sm, mi_ped)
    for g_classic in (grp_t0, grp_t1, grp_t2, grp_t3, grp_solo, grp_anims, grp_v_lg, grp_v_ht, grp_v_ds1):
        _apply_ped_mats(g_classic, s1["materials"]["Pedestal"])

    set_cpd_on_group(grp_v_ht,  hit_tint=1.0, dissolve=0.0,   dissolve_style=0.0)
    set_cpd_on_group(grp_v_ds1, hit_tint=0.0, dissolve=0.108, dissolve_style=1.0)

    # R16 P1-1 FIX: Clearly readable glowing golden ember sparks & drifting charred ash flakes lifting cleanly upward off the burning root seam!
    m_spark = mcu.begin_mat(UE_MATS, "M_Leshen_EmberSpark", two_sided=True, blend_mode=u.BlendMode.BLEND_OPAQUE, shading_model=u.MaterialShadingModel.MSM_UNLIT)
    gs = mcu.MatGraph(m_spark)
    gs.prop(gs.vector("EmberColor", (9.2, 2.85, 0.42, 1.0), -200, 0), "RGB", u.MaterialProperty.MP_EMISSIVE_COLOR)
    u.MaterialEditingLibrary.recompile_material(m_spark)
    mcu.save_asset(m_spark)

    m_ash = mcu.begin_mat(UE_MATS, "M_Leshen_AshFlake", two_sided=True, blend_mode=u.BlendMode.BLEND_OPAQUE, shading_model=u.MaterialShadingModel.MSM_DEFAULT_LIT)
    ga = mcu.MatGraph(m_ash)
    ga.prop(ga.vector("AshColor", (0.24, 0.23, 0.22, 1.0), -200, -40), "RGB", u.MaterialProperty.MP_BASE_COLOR)
    ga.prop(ga.scalar("Rough", 0.96, -200, 40), "", u.MaterialProperty.MP_ROUGHNESS)
    u.MaterialEditingLibrary.recompile_material(m_ash)
    mcu.save_asset(m_ash)

    cone_sp = u.load_asset("/Engine/BasicShapes/Cone.Cone")
    sphere_sp = u.load_asset("/Engine/BasicShapes/Sphere.Sphere")
    # R22 P2-6 FIX: Soft rounded glowing ember droplets (Sphere stretched smoothly instead of sharp triangular cones!) + drifting papery pale-grey ash flakes!
    ember_specs_low = [
        ( 34,  -6,   6, 0.011, 0.011, 0.026,  18, 35, 22),
        ( 36,   2,   9, 0.012, 0.012, 0.028, -14, 12, 34),
        ( 34,   8,  14, 0.013, 0.012, 0.030,  26, 60, -16),
        ( 36,  14,  18, 0.012, 0.012, 0.028, -12, 48, 25),
        ( 34,  20,  12, 0.013, 0.012, 0.030,  32, 20, -28),
        ( 36,  26,  22, 0.011, 0.011, 0.026,  16, 75, 18),
        ( 34,  32,  16, 0.012, 0.011, 0.028, -24, 15, 36),
        ( 36,  12,  28, 0.011, 0.010, 0.025, -30, 40, 12),
        ( 34,  18,  34, 0.010, 0.010, 0.024,  14, 82, 42),
        ( 36,  24,  40, 0.010, 0.009, 0.022,  20, 28, -15),
        ( 34,   6,  44, 0.009, 0.009, 0.021, -16, 65, 22),
        ( 36,  16,  52, 0.009, 0.009, 0.021,  28, 12, -32),
        ( 34,  26,  58, 0.009, 0.008, 0.020, -22, 45, 18),
        ( 36,  10,  66, 0.009, 0.008, 0.020,  18, 70, -14),
        ( 34,  20,  74, 0.008, 0.008, 0.018, -14, 30, 26),
        ( 36,  28,  82, 0.008, 0.008, 0.018,  24, 42, -18),
        ( 34,  14,  88, 0.008, 0.007, 0.017, -20, 58, 20),
        ( 36,   4,  76, 0.008, 0.007, 0.017,  16, 22, -24),
    ]
    ash_specs_low = [
        ( 32,  -2,  16, 0.025, 0.009, 0.030,  42, 24, 18),
        ( 34,   8,  24, 0.024, 0.009, 0.028, -34, 52, -22),
        ( 32,  18,  32, 0.025, 0.009, 0.030,  26, 78, 32),
        ( 34,  28,  42, 0.024, 0.009, 0.028, -18, 14, 46),
        ( 32,  12,  50, 0.023, 0.008, 0.026,  54, 40, -16),
        ( 34,  22,  60, 0.022, 0.008, 0.026, -44, 66, 20),
        ( 32,   8,  70, 0.021, 0.008, 0.025,  30, 88, -28),
        ( 34,  26,  78, 0.020, 0.007, 0.024, -28, 32, 14),
        ( 32,  16,  86, 0.019, 0.007, 0.023,  38, 18, -34),
        ( 34,   2,  94, 0.018, 0.007, 0.022, -22, 74, 24),
    ]
    def _spawn_vfx_shards(y_center, e_specs, a_specs, grp_out, tag_pfx):
        ped_z_off = 11.8
        for si, (dx, dy_rel, zs, sx, sy, sz, sp_p, sp_y, sp_r) in enumerate(e_specs):
            sa = u.EditorLevelLibrary.spawn_actor_from_class(
                u.StaticMeshActor, u.Vector(dx, y_center + dy_rel, zs + ped_z_off), u.Rotator(pitch=sp_p, yaw=sp_y, roll=sp_r)
            )
            sa.set_actor_label(f"{tag_pfx}_Spark_{si:02d}")
            sa.static_mesh_component.set_static_mesh(sphere_sp)
            sa.static_mesh_component.set_material(0, m_spark)
            sa.static_mesh_component.set_cast_shadow(False)
            sa.set_actor_scale3d(u.Vector(sx, sy, sz))
            grp_out.append(sa)
        for ai, (dx, dy_rel, zs, sx, sy, sz, sp_p, sp_y, sp_r) in enumerate(a_specs):
            fa = u.EditorLevelLibrary.spawn_actor_from_class(
                u.StaticMeshActor, u.Vector(dx, y_center + dy_rel, zs + ped_z_off), u.Rotator(pitch=sp_p, yaw=sp_y, roll=sp_r)
            )
            fa.set_actor_label(f"{tag_pfx}_Ash_{ai:02d}")
            fa.static_mesh_component.set_static_mesh(cone_sp)
            fa.static_mesh_component.set_material(0, m_ash)
            fa.static_mesh_component.set_cast_shadow(False)
            fa.set_actor_scale3d(u.Vector(sx, sy, sz))
            grp_out.append(fa)

    _spawn_vfx_shards(-235.0, ember_specs_low, ash_specs_low, grp_v_ds1, "VFX_Low")

    level_sub.save_current_level()

    # Exact skull/antler close-up target based on dedicated Solo_Closeup at origin
    p_head = a_solo.get_socket_location(u.Name("head"))
    actor_groups = {
        "turn":  grp_t0 + grp_t1 + grp_t2 + grp_t3,
        "solo":  grp_solo,
        "anims": grp_anims,
        "skins": grp_s1 + grp_s2 + grp_s2b + grp_s3 + grp_s3b,
        "vfx":   grp_v_lg + grp_v_ht + grp_v_ds1,
    }
    shots = [
        {"name": "01_turnaround_4views.png",          "res": (1920, 1080), "loc": (1040,   0, 146), "tgt": (0,    0, 130), "fov": 38, "visible_groups": {"turn"}},
        {"name": "02_closeup_head_antlers.png",       "res": (1440, 1440), "loc": (250, p_head.y + 18, p_head.z + 24), "tgt": (0, p_head.y, p_head.z + 18), "fov": 38, "visible_groups": {"solo"}},
        {"name": "03_animations_strip.png",           "res": (2048,  620), "loc": (1460,   0, 132), "tgt": (0,    0, 130), "fov": 56.5, "visible_groups": {"anims"}},
        {"name": "04_skins_strip.png",                "res": (1920, 1080), "loc": (1040,   0, 146), "tgt": (0,    0, 130), "fov": 46, "visible_groups": {"skins"}},
        {"name": "05_combat_vfx_hittint_dissolve.png","res": (1920, 1080), "loc": (920,    0, 146), "tgt": (0,    0, 130), "fov": 42, "visible_groups": {"vfx"}},
    ]
    audit = {
        "hero": "AncientLeshen",
        "asset_id": "ASSET-ANCIENT-LESHEN-001",
        "pipeline_mode": "hybrid_rapid_modular_tripo_plus_fab_mpfb2_cc0",
        "ue_root": UE_ROOT,
        "fwd_yaw": round(fwd_yaw, 2),
        "sockets": sock_rep,
        "max_socket_readback_error_cm": max_err_cm,
        "contact_notifies": contact_notifies,
        "sk_meshes": sorted(sk_meshes.keys()),
        "sm_meshes": sorted(sm_meshes.keys()),
        "anims": sorted(anims.keys()),
        "textures_imported": len(set(tex.values())),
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
        sys.exit(1)
