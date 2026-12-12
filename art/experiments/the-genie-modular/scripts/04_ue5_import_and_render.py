"""Import the TheGenie modular set, compile both native CPD graphs and capture in UE 5.9."""

import os
import math
import subprocess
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
if str(COMMON_DIR) not in sys.path:
    sys.path.insert(0, str(COMMON_DIR))

sys.path.insert(0, str(SCRIPT_DIR))
import thegenie_contract as pc
import modular_common_ue5 as mcu  # noqa: E402
from thegenie_capture import SupersampledCapture

FBX_DIR = EXP_ROOT / "export" / "fbx"
TEX_DIR = EXP_ROOT / "textures"

UE_RENDER_DIR = EXP_ROOT / "renders"
AUDIT_PATH = EXP_ROOT / "work" / "ue5_import_audit.json"

UE_ROOT = "/Game/Experiments/TheGenieModular"
UE_MESHES = f"{UE_ROOT}/Meshes"
UE_ANIMS = f"{UE_ROOT}/Animations"
UE_TEX_BAKED = f"{UE_ROOT}/Textures/Baked"
UE_TEX_CC0 = f"{UE_ROOT}/Textures/CC0"
UE_MATS = f"{UE_ROOT}/Materials"
UE_MIS = f"{UE_ROOT}/Materials/Skins"
UE_LEVEL = f"{UE_ROOT}/L_TheGenieModularShowcase"

EAL = u.EditorAssetLibrary
TAG = "THEGENIE_UE5"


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


def ensure_sm_lod0_lock(sm_mesh):
    sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
    if sub is not None and hasattr(sub, "get_lod_count"):
        n_before = int(sub.get_lod_count(sm_mesh))
        if n_before > 1 and hasattr(sub, "remove_lods"):
            sub.remove_lods(sm_mesh)
    mcu.save_asset(sm_mesh)
    return int(sub.get_lod_count(sm_mesh)) if (sub and hasattr(sub, "get_lod_count")) else 1


THEGENIE_CPD_COMBAT_HLSL = """
float3 bc = OrigBC;
float3 em = OrigEm;
float mask = BaseMask;

if (ForceInvis > 0.5) {
    OutEmissive = float3(0, 0, 0);
    OutMask = 0.0;
    return float3(0, 0, 0);
}

float scaleZ = max(0.05, length(UnitZWorld));
float3 qBase = (WorldPos - ActorPos) / scaleZ;
qBase.z = qBase.z - 21.0;

float ht = saturate(HitTint) * saturate(HitTintW);
if (ht > 0.0001) {
    float3 N = normalize(Parameters.WorldNormal);
    float3 V = normalize(Parameters.CameraVector);
    float ndv = saturate(dot(N, V));
    float2 outDir = normalize(qBase.xy + float2(1e-4, 1e-4));
    float2 vHoriz = normalize(V.xy + float2(1e-4, 1e-4));
    float sideSil = 1.0 - smoothstep(0.42, 0.80, abs(dot(outDir, vHoriz)));
    float topSil  = smoothstep(0.46, 0.82, N.z) * (1.0 - smoothstep(0.10, 0.48, ndv));
    float silGate = saturate(max(sideSil, topSil * 0.82));
    float outAlign = smoothstep(0.14, 0.62, dot(N.xy, outDir));
    float downDamp = 1.0 - 0.92 * smoothstep(-0.18, -0.52, N.z);
    float rim = pow(1.0 - ndv, 2.05) * silGate * max(outAlign, topSil) * downDamp;
    float lumBC = dot(bc, float3(0.299, 0.587, 0.114));
    float brightDamp = lerp(1.0, 0.24, smoothstep(0.22, 0.54, lumBC));
    float3 hitCore = float3((bc.r + .43*lumBC) * brightDamp, bc.g * .024, bc.b * .017);
    bc = lerp(bc, hitCore, ht * saturate(0.85 + 0.15 * rim));
    em = em * (1.0 - ht * 0.58)
       + float3(4.85, 0.011, 0.018) * (pow(rim, 0.84) * 3.30 + 0.095 * smoothstep(0.30, 0.68, lumBC)) * ht;
}

float p = saturate(Dissolve);
if (p > 0.001) {
    float3 q = qBase;
    float3 s1 = float3(127.1, 311.7, 74.7);
    float fbm = 0.0;
    float amp = 0.52;
    float freq = 0.18;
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
        fbm += lerp(lerp(nx00, nx10, fp.y), lerp(nx01, nx11, fp.y), fp.z) * amp;
        freq *= 2.08;
        amp *= 0.48;
    }
    float noise_hi = saturate(fbm / 0.96);

    if (PedestalScorchW > 0.001 && DissolveStyle > 0.5) {
        float2 left2 = normalize(UnitLeftWorld.xy + float2(1e-4, 1e-4));
        float2 fwd2  = float2(-left2.y, left2.x);
        float side_cm = dot(qBase.xy, left2);
        float fwd_cm  = dot(qBase.xy, fwd2);
        float rWarp = (noise_hi - 0.5) * 14.0;
        float radius = length(float2(side_cm, fwd_cm));
        float rFoot = abs(radius - 9.5) + rWarp;
        float upPed = smoothstep(0.45, 0.88, Parameters.WorldNormal.z);
        float ashBoot = (1.0 - smoothstep(8.0, 22.0, rFoot)) * upPed * smoothstep(0.03, 0.12, p) * saturate(PedestalScorchW);
        float emberClust = pow(saturate(noise_hi * 1.42 - 0.28), 3.4);
        float emberBoot = (1.0 - smoothstep(1.5, 12.0, rFoot)) * upPed * smoothstep(0.06, 0.18, p) * saturate(PedestalScorchW) * (0.04 + 0.96 * emberClust);
        bc = lerp(bc, bc * 0.12, ashBoot * 0.94);
        em += float3(3.85, 0.62, 0.07) * emberBoot * 0.85;
    }

    float effP = p * saturate(DissolveW) + saturate((p - 0.88) / 0.12) * (1.0 - saturate(DissolveW));
    if (effP > 0.001 && DissolveW > 0.001) {
        if (DissolveStyle > 0.5) {
            float relZ = q.z;
            float gentleWave = (q.y / 28.0) * 4.2 + 3.8 * sin(q.y * 0.28 + q.x * 0.26);
            float n_edge = (noise_hi - 0.5) * 16.5 + gentleWave;
            float burnCoord = relZ + n_edge;
            float cutVal = effP * 233.0;
            float dist = (burnCoord - cutVal) / 96.0;
            float isBackface = (Parameters.TwoSidedSign < 0.0) ? 1.0 : 0.0;
            float isInnerRim = (isBackface > 0.5 && dist < 0.075) ? 1.0 : 0.0;
            mask = (dist >= 0.0) ? mask : 0.0;

            float emberEdge = saturate(1.0 - abs(dist) / 0.040) * step(0.0, dist);
            float emberHot  = saturate(1.0 - abs(dist) / 0.015) * step(0.0, dist);
            float charBand  = smoothstep(0.220, 0.022, max(0.0, dist) + (noise_hi - 0.5) * 0.036);
            float ashBand   = smoothstep(0.290, 0.060, max(0.0, dist) + (noise_hi - 0.5) * 0.040);
            float crackVein = pow(saturate(1.0 - abs(noise_hi - 0.50) * 5.8), 2.8) * smoothstep(0.165, 0.012, max(0.0, dist)) * step(0.0, dist);

            float lumOrig = dot(bc, float3(0.299, 0.587, 0.114));
            float3 paleAsh = float3(lumOrig * 0.34 + 0.022, lumOrig * 0.32 + 0.020, lumOrig * 0.30 + 0.018);
            bc = lerp(bc, paleAsh, saturate(ashBand * 0.68));
            bc = lerp(bc, float3(0.006, 0.005, 0.005), saturate(pow(charBand, 0.68) * 0.98));
            if (isInnerRim > 0.5) {
                float coreGlow = saturate(1.0 - dist / 0.075);
                bc = float3(0.006, 0.005, 0.005);
                em = float3(9.8, 2.65, 0.32) * pow(coreGlow, 0.95);
            } else if (isBackface > 0.5) {
                float bfChar = smoothstep(0.24, 0.015, max(0.0, dist));
                bc = lerp(bc, float3(0.006, 0.005, 0.005), bfChar);
                em = lerp(em, float3(3.20, 0.65, 0.08), smoothstep(0.12, 0.01, max(0.0, dist)));
            } else {
                float fineSpark = pow(saturate(noise_hi), 2.3) * smoothstep(0.115, 0.008, max(0.0, dist)) * step(0.0, dist);
                em = em * (1.0 - pow(charBand, 0.68) * 0.96)
                   + (float3(7.20, 1.65, 0.14) * pow(emberEdge, 1.15)
                    + float3(9.50, 2.85, 0.45) * pow(emberHot, 1.12)
                    + float3(6.20, 1.40, 0.12) * crackVein
                    + float3(4.20, 0.95, 0.10) * fineSpark);
            }
        } else {
            float ign = frac(52.9829189 * frac(dot(ScreenPos.xy * float2(1920.0, 1080.0), float2(0.06711056, 0.00583715))));
            mask = (ign >= effP) ? mask : 0.0;
        }
    }
}
OutEmissive = em;
OutMask = mask;
return bc;
"""


def build_thegenie_skin_subsurface_profile(ue_mats):
    """Create REAL UE 5.9 Burley SubsurfaceProfile (exact Epic MetaHuman SSP_skin_unified dual-lobe skin specular + SSS)."""
    pkg = f"{ue_mats}/SSP_TheGenie_Skin"
    at = u.AssetToolsHelpers.get_asset_tools()
    factory = u.SubsurfaceProfileFactory()
    ssp = (
        u.load_asset(pkg)
        if EAL.does_asset_exist(pkg)
        else at.create_asset("SSP_TheGenie_Skin", ue_mats, u.SubsurfaceProfile, factory)
    )
    if ssp is None:
        raise RuntimeError("Failed to create SSP_TheGenie_Skin USubsurfaceProfile!")
    s = ssp.get_editor_property("settings")
    ssp_props = {
        "enable_burley": True,
        "enable_mean_free_path": True,
        "mean_free_path_color": u.LinearColor(0.29, 0.22, 0.33, 1.0),
        "mean_free_path_distance": 0.16,
        "scatter_radius": 0.38,
        "scattering_distribution": 0.42,
        "roughness0": 0.94,
        "roughness1": 1.35,
        "lobe_mix": 0.22,
        "ior": 1.38,
        "normal_scale": 1.00,
        "world_unit_scale": 0.10,
        "extinction_scale": 16.0,
        "subsurface_color": u.LinearColor(0.3, 0.26, 0.34, 1.0),
        "falloff_color": u.LinearColor(0.48, 0.34, 0.53, 1.0),
        "surface_albedo": u.LinearColor(1.0, 1.0, 1.0, 1.0),
        "tint": u.LinearColor(1.0, 1.0, 1.0, 1.0),
        "transmission_tint_color": u.LinearColor(0.24, 0.065, 0.018, 1.0),
    }
    for k, v in ssp_props.items():
        s.set_editor_property(k, v)
    ssp.set_editor_property("settings", s)
    mcu.save_asset(ssp)
    mcu.log(
        TAG, "Created real MetaHuman Burley SubsurfaceProfile SSP_TheGenie_Skin (dual-lobe specular + SSS)"
    )
    return ssp


def _build_thegenie_master_impl(ue_mats, mat_name, tex, shading_model, ssp=None):
    """Build local master shader (either M_TheGeniePBR_V2 DefaultLit or M_TheGenieSkin_SSS SubsurfaceProfile)
    with MetaHuman dermal pores, HairSheenMode, EyeCorneaMode, ForceInvisible & native CPD 12/13/14!"""
    st = u.MaterialSamplerType
    mp = u.MaterialProperty
    cmot = u.CustomMaterialOutputType

    m = mcu.begin_mat(
        ue_mats, mat_name, two_sided=True, blend_mode=u.BlendMode.BLEND_MASKED, shading_model=shading_model
    )
    m.set_editor_property("opacity_mask_clip_value", 0.35)
    if ssp is not None:
        m.set_editor_property("subsurface_profile", ssp)
    g = mcu.MatGraph(m)

    uv0 = g.uv(0, -1400, -160)
    uv1 = g.uv(1, -1400, 320)
    relief = g.uv(2, -1400, 660)
    p_finish = g.scalar("ReliefStrength", 0.0, -870, 820)
    tile_s = g.scalar("TileScale", 4.0, -1400, 440)
    uv1_t = g.expr(u.MaterialExpressionMultiply, -1180, 360)
    g.conn(uv1, "", uv1_t, "A")
    g.conn(tile_s, "", uv1_t, "B")

    t_bc = g.tex2d("BaseColorTex", st.SAMPLERTYPE_COLOR, tex["White"], -920, -480)
    g.conn(uv0, "", t_bc, "UVs")
    t_al = g.tex2d("AlphaMaskTex", st.SAMPLERTYPE_MASKS, tex["WhiteMask"], -920, -280)
    g.conn(uv0, "", t_al, "UVs")
    t_ao = g.tex2d("AOTex", st.SAMPLERTYPE_MASKS, tex["WhiteMask"], -920, -80)
    g.conn(uv0, "", t_ao, "UVs")
    t_n0 = g.tex2d("NormalTex", st.SAMPLERTYPE_NORMAL, tex["FlatNormal"], -920, 140)
    g.conn(uv0, "", t_n0, "UVs")
    t_r = g.tex2d("RoughTex", st.SAMPLERTYPE_MASKS, tex["MidGray"], -920, 340)
    g.conn(uv0, "", t_r, "UVs")
    t_dn = g.tex2d("DetailNormal", st.SAMPLERTYPE_NORMAL, tex["FlatNormal"], -920, 560)
    g.conn(uv1_t, "", t_dn, "UVs")

    p_tint = g.vector("BaseColorTint", (1.0, 1.0, 1.0, 1.0), -620, -640)
    p_mix = g.scalar("TexColorBlend", 1.0, -620, -540)
    p_desat = g.scalar("DesaturateAmt", 0.0, -620, -460)
    p_ao_s = g.scalar("AOStrength", 0.35, -620, -380)
    p_slift = g.scalar("ShadowLift", 0.0, -620, -300)
    p_alw = g.scalar("AlphaMaskWeight", 0.0, -620, -220)
    p_dith = g.scalar("DitherHair", 0.0, -620, -180)
    p_invis = g.scalar("ForceInvisible", 0.0, -620, -140)
    p_rmin = g.scalar("RoughMin", 0.36, -620, -40)
    p_rmax = g.scalar("RoughMax", 0.62, -620, 40)
    p_met = g.scalar("Metallic", 0.0, -620, 120)
    p_spec = g.scalar("Specular", 0.45, -620, 200)
    p_ns = g.scalar("NormalStrength", 0.85, -620, 300)
    p_dns = g.scalar("DetailNormalStrength", 0.25, -620, 380)
    p_rim = g.scalar("RimSheen", 0.04, -620, 480)
    p_rim_exp = g.scalar("RimExponent", 3.4, -620, 560)
    p_rimc = g.vector("RimColor", (0.90, 0.86, 0.80, 1.0), -620, 640)
    p_skinw = g.scalar("SkinWarmth", 0.0, -620, 720)
    p_eyem = g.scalar("EyeCorneaMode", 0.0, -620, 800)
    p_hitw = g.scalar("HitTintWeight", 1.0, -620, 880)
    p_disw = g.scalar("DissolveWeight", 1.0, -620, 960)
    p_pscorch = g.scalar("PedestalScorchWeight", 0.0, -620, 1040)
    p_sss_op = g.scalar("SSSOpacity", 0.90, -620, 1120)

    c_bc = g.custom(
        "TheGeniePBRBaseColor",
        cmot.CMOT_FLOAT3,
        (
            "TexC",
            "TintC",
            "TexBlend",
            "Desat",
            "AO",
            "AOStr",
            "ShadowLift",
            "Finish",
            "Relief",
            "Fibre",
            "Atlas",
            "MetalGrade",
        ),
        """
        float l = dot(TexC.rgb, float3(0.299, 0.587, 0.114));
        float3 src = lerp(TexC.rgb, float3(l, l, l), saturate(Desat));
        float sl = max(0.0, ShadowLift);
        src = pow(max(src, float3(0.002, 0.002, 0.002)), lerp(1.0, 0.88, saturate(sl * 10.0))) + float3(sl, sl * 0.96, sl * 0.92);
        float3 col = lerp(TintC.rgb, src * TintC.rgb, saturate(TexBlend));
        col *= lerp(1.0, saturate(AO), saturate(AOStr));
        // The FBX exporter flips V. Restore the finish channel in mesh
        // space. Cavity is sampled on the part it belongs to.
        float openness = saturate(Relief.x);
        float hue = saturate(1.0-Relief.y);
        float3 diffuse = lerp(float3(.53,.60,.75),float3(1.15,1.13,1.10),hue);
        float recess = lerp(.33,1.15,pow(openness,1.45));
        col *= lerp(float3(1.0,1.0,1.0), diffuse*recess, saturate(Finish));
        if (Finish>.7 && Finish<.8) {
            // Light absorbed at the centre of a scroll and refracted at the lip.
            float3 v = normalize(Parameters.CameraVector);
            float nv=abs(dot(normalize(Parameters.WorldNormal),v));
            float rim = pow(1.-saturate(nv),1.43);
            float density = smoothstep(.25,.78,hue);
            float core=lerp(.53,1.19,density)*lerp(.49,1.,openness);
            // Saturated deep body colour beneath a lighter forward-scattering fringe.
            col *= lerp(pow(max(float3(.01,.01,.01),TintC.rgb),float3(.65,.62,.44)),float3(1.,1.,1.),.26+.74*density);
            col=lerp(col*core, sqrt(saturate(TintC.rgb))*(.71+.22*density),rim*.39);
        }
        if (MetalGrade > .17 && MetalGrade < .19) {
            // A dark shoulder, bright lens and inner reflection on the cabochon.
            float3 n = normalize(Parameters.WorldNormal);
            float3 v = normalize(Parameters.CameraVector);
            float nz = abs(dot(n,v));
            float lightwell = smoothstep(-.44,.96,-n.z);
            float3 lens = pow(max(float3(.002,.002,.002),saturate(TintC.rgb)),float3(1.12,1.39,1.23));
            col = lens*(.22 + .62*lightwell)*(.32+.68*nz);
            col += .26 * sqrt(saturate(TintC.rgb))*smoothstep(.0,.74,1.-nz)*lightwell;
        }
        if (Fibre > 1.5) {
            float lateral = frac(8 * Atlas.x);
            float phase = 6.283185 * lateral + .32 * sin(Atlas.y*10 + 81 * Atlas.x);
            // Lower frequency variation remains between the individual
            // fibres of the 2K atlas after the highest mips drop out.
            float clump = .074 * sin(phase * 2.0 + .41 * sin(Atlas.y * 21.0))
                        + .113 * sin(phase * 4.0 + .26 * cos(Atlas.y * 16.5));
            float ridge = pow(saturate(1.0 - 2.0 * abs(lateral - .5)), .72);
            // UV2 carries five-direction coverage of the hair cards.
            // Shift the root layer towards cooler tones inside the curl.
            float exposure = saturate(Relief.x);
            float3 scatter = lerp(float3(.77,.78,.83),float3(1.21,1.22,1.18),exposure);
            col *= scatter * (.96 + ridge * .12 + clump*.45) * (.92 + .08 * smoothstep(.0, .26, 1.0 - Atlas.y));
            col *= (.93 + .40*smoothstep(.38,.91,hue));
        }
        return saturate(col);
        """,
        -260,
        -320,
    )
    g.conn(t_bc, "RGBA", c_bc, "TexC")
    g.conn(p_tint, "RGBA", c_bc, "TintC")
    g.conn(p_mix, "", c_bc, "TexBlend")
    g.conn(p_desat, "", c_bc, "Desat")
    g.conn(t_ao, "R", c_bc, "AO")
    g.conn(p_ao_s, "", c_bc, "AOStr")
    g.conn(p_slift, "", c_bc, "ShadowLift")
    g.conn(relief, "", c_bc, "Relief")
    g.conn(p_finish, "", c_bc, "Finish")
    g.conn(p_dith, "", c_bc, "Fibre")
    g.conn(p_met, "", c_bc, "MetalGrade")
    g.conn(uv0, "", c_bc, "Atlas")

    sp_al = g.expr(u.MaterialExpressionScreenPosition, -620, -80)
    c_mask0 = g.custom(
        "TheGenieAlphaMask",
        cmot.CMOT_FLOAT1,
        ("AlTex", "AlW", "DitherH", "ScreenPos", "Atlas"),
        """
        float a = lerp(1.0, saturate(AlTex), saturate(AlW));
        if (DitherH > 0.5 && AlW > 0.5) {
            float ign = frac(52.9829189 * frac(dot(ScreenPos.xy * float2(1920.0, 1080.0), float2(0.06711056, 0.00583715))));
            if (DitherH>1.5) {
                float u = frac(Atlas.x * 8.0);
                float q = 1.0 - Atlas.y;
                float taper = smoothstep(.004, .18, q) * (1.0 - smoothstep(.70, .997, q));
                float x = u + .021*sin(q*10+u*6.0);
                float wisps = .071 * sin(17.0*x+q+1.18*sin(6.0*q))
                            + .061 * sin(51.0*x+q*1.8+.81*sin(q*9.0+u*11.0));
                float edge = smoothstep(.0,.23,u)*(1.0-smoothstep(.77,1.0,u));
                // Retain opacity in the core and soft, separated tips
                // on the silhouette when the fine atlas lanes enter a mip.
                a = (a + wisps) * (.23 + .77*edge) * (.49 + .51*taper);
                return saturate(a - (ign - .505) * .285);
            }
            return saturate(a - (ign - 0.5) * .21);
        }
        return a;
        """,
        -260,
        -100,
    )
    g.conn(t_al, "R", c_mask0, "AlTex")
    g.conn(p_alw, "", c_mask0, "AlW")
    g.conn(p_dith, "", c_mask0, "DitherH")
    g.conn(sp_al, "", c_mask0, "ScreenPos")
    g.conn(uv0, "", c_mask0, "Atlas")

    c_rgh = g.custom(
        "TheGeniePBRRough",
        cmot.CMOT_FLOAT1,
        ("RTex", "RMin", "RMax", "EyeM", "DN", "SkinW"),
        "float poreVar = ((DN.x + DN.y) * 0.5) * 0.24 * saturate(SkinW * 6.0); float r = saturate(lerp(RMin, RMax, saturate(RTex)) + poreVar); return (EyeM > 0.5) ? lerp(RMin, RMax, 0.5) : r;",
        -260,
        140,
    )
    g.conn(t_r, "G", c_rgh, "RTex")
    g.conn(p_rmin, "", c_rgh, "RMin")
    g.conn(p_rmax, "", c_rgh, "RMax")
    g.conn(p_eyem, "", c_rgh, "EyeM")
    g.conn(t_dn, "RGB", c_rgh, "DN")
    g.conn(p_skinw, "", c_rgh, "SkinW")
    g.prop(c_rgh, "", mp.MP_ROUGHNESS)
    g.prop(p_met, "", mp.MP_METALLIC)
    g.prop(p_spec, "", mp.MP_SPECULAR)
    if ssp is not None:
        g.prop(p_sss_op, "", mp.MP_OPACITY)

    c_nrm = g.custom(
        "TheGeniePBRNormalRNM",
        cmot.CMOT_FLOAT3,
        ("N1", "N2", "S1", "S2"),
        "float3 n1=normalize(float3(N1.xy*S1,max(0.05,N1.z))); float3 n2=normalize(float3(N2.xy*S2,max(0.05,N2.z))); float3 t=n1+float3(0,0,1); float3 u=n2*float3(-1,-1,1); return normalize(t*dot(t,u)/max(t.z,0.001)-u);",
        -260,
        440,
    )
    g.conn(t_n0, "RGB", c_nrm, "N1")
    g.conn(t_dn, "RGB", c_nrm, "N2")
    g.conn(p_ns, "", c_nrm, "S1")
    g.conn(p_dns, "", c_nrm, "S2")
    g.prop(c_nrm, "", mp.MP_NORMAL)

    c_rim = g.custom(
        "TheGeniePBRRimSkinEye",
        cmot.CMOT_FLOAT3,
        (
            "RimExp",
            "RimS",
            "RimC",
            "SkinW",
            "EyeM",
            "EyeBC",
            "Fibre",
            "Relief",
            "Finish",
            "MetalGrade",
            "GemTint",
        ),
        """
        float3 N = normalize(Parameters.WorldNormal);
        float3 V = normalize(Parameters.CameraVector);
        float ndv = saturate(dot(N, V));
        float fres = pow(1.0 - ndv, max(1.0, RimExp));
        float3 r = RimC.rgb * fres * max(0.0, RimS);
        float3 sss = float3(0.22, 0.078, 0.032) * (0.25 + 0.75 * pow(1.0 - ndv, 2.2)) * saturate(SkinW);
        float eyeLum = dot(EyeBC.rgb, float3(0.299, 0.587, 0.114));
        float irisOnly = smoothstep(0.13, 0.55, eyeLum);
        float3 eyeGlow = 0.;
        if (EyeM > .5) {
            float3 window = normalize(V+float3(0.,-.19,.181));
            float catchlight=pow(saturate(dot(N,window)),241.);
            float reflected=pow(saturate(dot(N,normalize(V+float3(0.,.197,.080)))),344.);
            eyeGlow = saturate(EyeBC.rgb)*(.097*irisOnly)+float3(1.,.96,.85)*(.86*catchlight+.13*reflected);
        }
        if (Fibre > 1.5) {
            // Weft follows the V axis of the card. A broad grazing glint
            // follows the lock around the ear rather than the triangle.
            float3 shaft = normalize(Parameters.TangentToWorld[1]);
            float along = dot(shaft, V);
            float strandSheen = pow(saturate(1.0 - along*along), 4.0);
            float3 fibreColour = sqrt(saturate(EyeBC.rgb));
            float secondary = pow(saturate(1.0 - abs(along + .19)), 4);
            float3 skylight = normalize(float3(.55,-.41,.74));
            float glint = dot(shaft,normalize(skylight+V));
            float axial = pow(saturate(1.0-glint*glint),7.);
            float energy = 0.48 + .52*max(0., dot(N,skylight));
            float openFibre = saturate(Relief.x);
            // The crest channel is interpolated along the curl in mesh space.
            // V is flipped on FBX import.
            float crest = saturate(1.-Relief.y);
            float bundle = smoothstep(.38,.84,crest);
            float lock = .68 + .24 * crest;
            r += fibreColour * (.054 + .033 * strandSheen + .027*secondary+.076*axial*energy) * (.53 - .09 * ndv);
            r += float3(.047, .061, .087) * (.52+.48 * openFibre) * lock * (.61 + .39 * axial);
            float under = smoothstep(.31,.54,crest);
            float softWave = (.024*under + .091*bundle*(.33+.67*openFibre));
            r += float3(.69,.76,.94)*softWave*(.74+.26*strandSheen);
        }
        if (Finish>.7 && Finish<.8) {
            // Light is trapped in the thicker swirls. Weight the crest and
            // finer rim separately so they remain legible from overhead.
            float flow = saturate(1.-Relief.y);
            float thick = smoothstep(.16,.87,flow);
            float facing=saturate(abs(dot(N,V)));
            float halo = pow(1.-facing,2.1);
            float gloss = dot(N,normalize(V + float3(.32,-.49,.92)));
            float silk = pow(saturate(gloss),18.) + .29*pow(saturate(gloss),5.);
            float fresnelBand = exp(-pow(abs((facing-.34)*6.),2.));
            float stream = smoothstep(.59,.86,flow);
            float3 opal = lerp(RimC.rgb*RimC.rgb, RimC.rgb, thick);
            float3 crest = lerp(RimC.rgb, float3(1.,1.,1.),.34);
            float backlit = .051 + .071*(1.-saturate(Relief.x)) + .057*thick;
            r = opal*(backlit + .56*halo) + crest*saturate(Relief.x)*
                (.125*silk*(.41+.59*thick)+.093*stream*stream+.075*fresnelBand*(.34+.66*thick));
        }
        if(MetalGrade > .17 && MetalGrade < .19) {
            float3 refl = reflect(-V, N);
            float3 right = normalize(cross(float3(0,0,1),V));
            float3 spot = normalize(V + .64*float3(0,0,1) + .58*right);
            float3 fire = normalize(V - 1.17*float3(0,0,1) - .41*right);
            r += float3(2.2,2.05,1.61)*pow(saturate(dot(refl,spot)),39.);
            r += sqrt(saturate(GemTint.rgb))*.69*pow(saturate(dot(refl,fire)),8.);
        }
        return r + sss + eyeGlow;
        """,
        -180,
        680,
    )
    g.conn(p_rim_exp, "", c_rim, "RimExp")
    g.conn(p_rim, "", c_rim, "RimS")
    g.conn(p_rimc, "RGBA", c_rim, "RimC")
    g.conn(p_skinw, "", c_rim, "SkinW")
    g.conn(p_eyem, "", c_rim, "EyeM")
    g.conn(t_bc, "RGBA", c_rim, "EyeBC")
    g.conn(p_dith, "", c_rim, "Fibre")
    g.conn(relief, "", c_rim, "Relief")
    g.conn(p_finish, "", c_rim, "Finish")
    g.conn(p_met, "", c_rim, "MetalGrade")
    g.conn(p_tint, "RGBA", c_rim, "GemTint")

    cpd_hit = g.cpd_scalar("CPD_HitTint", 12, 180, 0)
    cpd_dis = g.cpd_scalar("CPD_Dissolve", 13, 180, 90)
    cpd_sty = g.cpd_scalar("CPD_DissolveStyle", 14, 180, 180)
    wp = g.expr(u.MaterialExpressionWorldPosition, 180, 290)
    ap = g.expr(u.MaterialExpressionActorPositionWS, 180, 370)
    unit_z = g.expr(u.MaterialExpressionConstant3Vector, 40, 490)
    unit_z.set_editor_property("constant", u.LinearColor(0.0, 0.0, 1.0, 0.0))
    xf = g.expr(u.MaterialExpressionTransform, 220, 490)
    xf.set_editor_property(
        "transform_source_type", u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL
    )
    xf.set_editor_property("transform_type", u.MaterialVectorCoordTransform.TRANSFORM_WORLD)
    g.conn(unit_z, "", xf, "")
    unit_l = g.expr(u.MaterialExpressionConstant3Vector, 40, 560)
    unit_l.set_editor_property("constant", u.LinearColor(0.0, -1.0, 0.0, 0.0))
    xf_l = g.expr(u.MaterialExpressionTransform, 220, 560)
    xf_l.set_editor_property(
        "transform_source_type", u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL
    )
    xf_l.set_editor_property("transform_type", u.MaterialVectorCoordTransform.TRANSFORM_WORLD)
    g.conn(unit_l, "", xf_l, "")
    sp = g.expr(u.MaterialExpressionScreenPosition, 180, 640)

    cust = g.custom(
        "UM_Modular_CombatCPD",
        cmot.CMOT_FLOAT3,
        (
            "OrigBC",
            "OrigEm",
            "BaseMask",
            "BaseAO",
            "ForceInvis",
            "HitTint",
            "HitTintW",
            "Dissolve",
            "DissolveW",
            "PedestalScorchW",
            "DissolveStyle",
            "WorldPos",
            "ActorPos",
            "UnitZWorld",
            "UnitLeftWorld",
            "ScreenPos",
        ),
        THEGENIE_CPD_COMBAT_HLSL,
        540,
        120,
        add_outputs=[("OutEmissive", cmot.CMOT_FLOAT3), ("OutMask", cmot.CMOT_FLOAT1)],
    )
    g.conn(c_bc, "", cust, "OrigBC")
    g.conn(c_rim, "", cust, "OrigEm")
    g.conn(c_mask0, "", cust, "BaseMask")
    g.conn(t_ao, "R", cust, "BaseAO")
    g.conn(p_invis, "", cust, "ForceInvis")
    g.conn(cpd_hit, "", cust, "HitTint")
    g.conn(p_hitw, "", cust, "HitTintW")
    g.conn(cpd_dis, "", cust, "Dissolve")
    g.conn(p_disw, "", cust, "DissolveW")
    g.conn(p_pscorch, "", cust, "PedestalScorchW")
    g.conn(cpd_sty, "", cust, "DissolveStyle")
    g.conn(wp, "", cust, "WorldPos")
    g.conn(ap, "", cust, "ActorPos")
    g.conn(xf, "", cust, "UnitZWorld")
    g.conn(xf_l, "", cust, "UnitLeftWorld")
    g.conn(sp, "", cust, "ScreenPos")

    g.prop(cust, "", mp.MP_BASE_COLOR)
    g.prop(cust, "OutEmissive", mp.MP_EMISSIVE_COLOR)
    g.prop(cust, "OutMask", mp.MP_OPACITY_MASK)

    u.MaterialEditingLibrary.recompile_material(m)
    mcu.save_asset(m)
    return m


def build_thegenie_pbr_master(ue_mats, tex):
    """Build BOTH M_TheGeniePBR_V2 (DefaultLit gear/hair/eyes/pedestal) AND M_TheGenieSkin_SSS (REAL UE 5.9 MetaHuman Burley SubsurfaceProfile skin!)."""
    ssp_skin = build_thegenie_skin_subsurface_profile(ue_mats)
    m_pbr = _build_thegenie_master_impl(
        ue_mats, "M_TheGeniePBR_V2", tex, u.MaterialShadingModel.MSM_DEFAULT_LIT, ssp=None
    )
    m_skin = _build_thegenie_master_impl(
        ue_mats, "M_TheGenieSkin_SSS", tex, u.MaterialShadingModel.MSM_SUBSURFACE_PROFILE, ssp=ssp_skin
    )
    return m_pbr, m_skin


def import_all_textures():
    tex = {}
    work_dir = EXP_ROOT / "work"
    tex["White"] = mcu.make_flat_texture(work_dir, UE_TEX_CC0, "T_Default_White", (255, 255, 255, 255), "BC")
    tex["Black"] = mcu.make_flat_texture(work_dir, UE_TEX_CC0, "T_Default_Black", (0, 0, 0, 255), "LINEAR")
    tex["FlatNormal"] = mcu.make_flat_texture(
        work_dir, UE_TEX_CC0, "T_Default_FlatNormal", (128, 128, 255, 255), "NORMAL_DX"
    )
    tex["MidGray"] = mcu.make_flat_texture(
        work_dir, UE_TEX_CC0, "T_Default_MidGray", (128, 128, 128, 255), "LINEAR"
    )
    tex["WhiteMask"] = mcu.make_flat_texture(
        work_dir, UE_TEX_CC0, "T_TheGenie_WhiteMask", (255, 255, 255, 255), "LINEAR"
    )
    for file in sorted(TEX_DIR.glob("T_TheGenie_*.png")):
        key = file.stem[len("T_TheGenie_") :]
        kind = (
            "BC"
            if key.endswith(("_BC", "_RGBA"))
            else ("NORMAL_DX" if key.endswith("_Normal_DX") else "LINEAR")
        )
        t = mcu.import_texture(file, UE_TEX_BAKED, file.stem, kind)
        if key.startswith(("Body_", "Head_", "Hair_", "Eye_")):
            for prop in ("address_x", "address_y"):
                t.set_editor_property(prop, u.TextureAddress.TA_CLAMP)
            mcu.save_asset(t)
        tex[key] = t
    if len(tex) < 40:
        raise RuntimeError("Incomplete texture set")
    return tex


def load(path):
    asset = u.load_asset(path)
    if asset is None:
        raise RuntimeError(f"Cannot load {path}")
    return asset


def resolve_material_slots(mod):
    # On a reimport UE can preserve previous slot indices. Validate by name,
    # then drive BOTH the live showcase and the runtime registry in UE order.
    result = {}
    for m in pc.SPEC["modules"]:
        name = m["mesh"]
        mesh = load(UE_MESHES + "/" + name)
        slots = mesh.get_editor_property("materials" if name.startswith("SK_") else "static_materials")
        actual = [str(s.get_editor_property("material_slot_name")) for s in slots]
        expected = [n.replace(".", "_") for n in pc.BLEND["meshes"][name]["slots"]]
        if sorted(actual) != sorted(expected) or (
            m["id"] in ("Body", "Topknot", "CourtHair", "Beard") and actual != expected
        ):
            raise RuntimeError((name, actual, expected))
        result[name] = actual
    pc.SLOT_ORDER.write_text(json.dumps(result, indent=2))
    mod.update(pc.block())


def bind_defaults(mod):
    base = pc.runtime_skin(mod, 0, load)
    for item in pc.SPEC["modules"]:
        name, key = item["mesh"], item["id"]
        mcu.bind_base_mesh_materials(load(UE_MESHES + "/" + name), base["materials"][key])


def replace_generated_meshes(mod):
    # UE 5.9 Interchange can compound the FBX import rotation when replacing
    # an existing skeleton. Recreate the known set, never a shared folder.
    expected = {m["mesh"] for m in pc.SPEC["modules"]} | {"SM_TheGenie_Ash", "SM_TheGenie_Pulse"}
    expected_anims = {path.split("/")[-1] for path in mod["clips"].values()}
    if any(not (FBX_DIR / (name + ".fbx")).is_file() for name in expected | expected_anims):
        raise FileNotFoundError("Unfinished FBX export")
    expected.update(("SK_TheGenie_Body_Skeleton", "SK_TheGenie_Body_PhysicsAsset"))
    for folder, names in ((UE_MESHES, expected), (UE_ANIMS, expected_anims)):
        if not EAL.does_directory_exist(folder):
            continue
        unknown = {
            a
            for a in EAL.list_assets(folder, recursive=False, include_folder=False)
            if a.split(".")[0] not in {folder + "/" + name for name in names}
        }
        if unknown or not folder.startswith("/Game/Experiments/TheGenieModular/"):
            raise RuntimeError(("Unexpected content, stopped before regeneration", folder, unknown))
    # Unload consumers first. Alphabetical deletion removes the shared
    # TheGenie skeleton before the sleeves and tunic can be unloaded.
    # Recheck the exact allowlist as we go, including on a partial rebuild.
    last = {"SK_TheGenie_Body": 1, "SK_TheGenie_Body_PhysicsAsset": 2, "SK_TheGenie_Body_Skeleton": 3}
    for folder, names in ((UE_ANIMS, expected_anims), (UE_MESHES, expected)):
        for name in sorted(names, key=lambda k: (last.get(k, 0), k)):
            path = folder + "/" + name
            if not path.startswith(pc.UE + "/") or "/" in name or ".." in name:
                raise RuntimeError("Unknown generated mesh path")
            if EAL.does_asset_exist(path) and not EAL.delete_asset(path):
                raise RuntimeError("Could not replace " + path)
    for folder in (UE_MESHES, UE_ANIMS):
        if EAL.does_directory_exist(folder) and EAL.list_assets(
            folder, recursive=False, include_folder=False
        ):
            raise RuntimeError("Old generated assets still loaded in " + folder)


def import_assets(mod):
    tex = import_all_textures()
    replace_generated_meshes(mod)
    skeletal, static, animations = {}, {}, {}
    skeleton = None
    for entry in pc.SPEC["modules"] + [{"mesh": "SM_TheGenie_" + k, "id": k} for k in ("Pulse", "Ash")]:
        name = entry["mesh"]
        if name.startswith("SK_"):
            obj = mcu.import_fbx(
                FBX_DIR / (name + ".fbx"),
                UE_MESHES,
                name,
                "skeletal",
                skeleton=skeleton,
                create_phys=skeleton is None,
            )
            if skeleton is None:
                skeleton = obj.get_editor_property("skeleton")
            if mcu.ensure_lod0_lock(obj) != 1:
                raise RuntimeError(name)
            skeletal[entry["id"]] = obj
        else:
            obj = mcu.import_fbx(FBX_DIR / (name + ".fbx"), UE_MESHES, name, "static")
            if ensure_sm_lod0_lock(obj) != 1:
                raise RuntimeError(name)
            static[name] = obj
    for clip, path in mod["clips"].items():
        name = path.split("/")[-1]
        animations[clip] = mcu.import_fbx(
            FBX_DIR / (name + ".fbx"), UE_ANIMS, name, "anim", skeleton=skeleton
        )
    yaw, socket_report = mcu.install_real_skeletal_mesh_sockets(
        skeletal["Body"], static, FBX_DIR / "sockets_ue5.json", "SM_TheGenie_Lamp", "wide_x"
    )
    if abs(yaw) > 0.25:
        raise RuntimeError(("Canonical +X facing lost", yaw))
    max_error = max(d["readback_error_cm"] for d in socket_report.values())
    if len(socket_report) != 2 or max_error > 0.05:
        raise RuntimeError(socket_report)
    notifies = mcu.attach_s08_contact_notify(animations["LungeAttack"], frame=7, fps=24.0)
    if not notifies:
        raise RuntimeError("US08ContactAnimNotify was not installed")
    resolve_material_slots(mod)
    pbr, dermal = build_thegenie_pbr_master(UE_MATS, tex)
    build_skins(pbr, dermal, tex, mod)
    bind_defaults(mod)
    return dict(
        sockets=socket_report,
        max_socket_readback_error_cm=max_error,
        fwd_yaw=yaw,
        contact_notifies=notifies,
        texture_count=len(tex),
        skeletal_count=len(skeletal),
        static_count=len(static),
    )


def build_skins(master_pbr, master_skin, tex, mod):
    def pbr_mi(
        name,
        tint=(1.0, 1.0, 1.0),
        bc_t=None,
        n_t=None,
        r_t=None,
        ao_t=None,
        dn_t=None,
        al_t=None,
        rmin=0.38,
        rmax=0.64,
        tex_blend=1.0,
        desat=0.0,
        met=0.0,
        spec=0.42,
        ns=0.85,
        dns=0.25,
        tile=5.0,
        ao_s=0.30,
        rim=0.03,
        rim_exp=3.5,
        rim_col=(0.90, 0.86, 0.82),
        skin_w=0.0,
        eye_mode=0.0,
        al_w=0.0,
        dither_h=0.0,
        force_invis=0.0,
        hit_w=1.0,
        diss_w=1.0,
        ped_scorch_w=0.0,
        shadow_lift=0.0,
        finish=0.0,
        parent=None,
        sss_op=0.90,
    ):
        return mcu.make_mi(
            UE_MIS,
            name,
            parent or master_pbr,
            vectors={"BaseColorTint": (*tint, 1.0), "RimColor": (*rim_col, 1.0)},
            scalars={
                "TexColorBlend": tex_blend,
                "DesaturateAmt": desat,
                "AOStrength": ao_s,
                "ShadowLift": shadow_lift,
                "ReliefStrength": finish,
                "AlphaMaskWeight": al_w,
                "DitherHair": dither_h,
                "ForceInvisible": force_invis,
                "RoughMin": rmin,
                "RoughMax": rmax,
                "Metallic": met,
                "Specular": spec,
                "NormalStrength": ns,
                "DetailNormalStrength": dns,
                "TileScale": tile,
                "RimSheen": rim,
                "RimExponent": rim_exp,
                "SkinWarmth": skin_w,
                "EyeCorneaMode": eye_mode,
                "HitTintWeight": hit_w,
                "DissolveWeight": diss_w,
                "PedestalScorchWeight": ped_scorch_w,
                "SSSOpacity": sss_op,
            },
            textures={
                "BaseColorTex": bc_t or tex["White"],
                "AlphaMaskTex": al_t or tex["WhiteMask"],
                "NormalTex": n_t or tex["FlatNormal"],
                "RoughTex": r_t or tex["MidGray"],
                "AOTex": ao_t or tex["WhiteMask"],
                "DetailNormal": dn_t or tex["FlatNormal"],
            },
        )

    for kit in ("Shared", "moonlit", "ember"):
        suffix = "" if kit == "Shared" else "_" + kit
        for slot in ("Head", "Body"):
            head = slot == "Head"
            pbr_mi(
                f"MI_TheGenie_{slot}_{kit}",
                parent=master_skin,
                tint={
                    "Shared": (1.068, 1.056, 1.04),
                    "moonlit": (0.98, 1.124, 1.19),
                    "ember": (0.83, 1.19, 1.21),
                }[kit],
                bc_t=tex[slot + suffix + "_BC"],
                n_t=tex[slot + "_Normal_DX"],
                r_t=tex[slot + "_Roughness"],
                ao_t=tex[slot + "_AO"],
                dn_t=tex["Dermis_Normal_DX"],
                rmin=0.45 if head else 0.46,
                rmax=0.82 if head else 0.84,
                spec=0.316,
                ns=1.42 if head else 1.51,
                dns=0.74 if head else 0.86,
                tile=1.85 if head else 4.20,
                ao_s=0.52 if head else 0.72,
                rim=0.014,
                rim_col=(0.95, 0.80, 0.65),
                skin_w=0.04,
                sss_op=0.94,
                hit_w=0.722 if head else 0.842,
            )
    pbr_mi("MI_TheGenie_InvisibleMask_Shared", force_invis=1.0, hit_w=0.0, diss_w=0.0)
    pbr_mi(
        "MI_TheGenie_Eye_Shared",
        tint=(1.12, 1.09, 1.0),
        bc_t=tex["Eye_BC"],
        r_t=tex["Black"],
        rmin=0.19,
        rmax=0.27,
        spec=0.134,
        ns=0,
        dns=0,
        rim=0,
        eye_mode=1.0,
        hit_w=0.1,
        shadow_lift=0.0,
    )
    pbr_mi(
        "MI_TheGenie_Eyelashes_Shared",
        tint=(0.07, 0.04, 0.022),
        tex_blend=0.0,
        al_t=tex["Eyelashes_Mask"],
        al_w=1.0,
        dither_h=1.0,
        spec=0.09,
        ns=0,
        dns=0,
        rim=0.005,
    )
    for kit in ("Shared", "moonlit", "ember"):
        suffix = "" if kit == "Shared" else "_" + kit
        for key in ("Hair", "Brows"):
            pbr_mi(
                "MI_TheGenie_" + key + "_" + kit,
                tint=(
                    ((0.55, 0.505, 0.474) if kit == "ember" else (0.587, 0.626, 0.683))
                    if key == "Hair"
                    else (0.81, 0.84, 0.84)
                ),
                shadow_lift=0.0,
                bc_t=tex["Hair" + suffix + "_RGBA"],
                n_t=tex["Hair_Normal_DX"],
                r_t=tex["Hair_Roughness"],
                al_t=tex["Hair_Mask"],
                al_w=1.0,
                dither_h=2.0 if key == "Hair" else 0.0,
                rmin=0.54,
                rmax=0.78,
                spec=0.069,
                ns=0.39,
                dns=0.0,
                rim=0.012,
                rim_col=(0.55, 0.39, 0.24),
                hit_w=0.56,
            )
    built = set()
    for idx, s in enumerate(mod["skins"]):
        palette = {
            **pc.PALETTE["skins"][s["id"]],
            **pc.PALETTE["common"],
            "Shadow": "#603D2B",
            "Stitch": "#D5BB85" if idx != 1 else "#BC8340",
        }
        for part, paths in s["materials"].items():
            if part in ("Body", "Topknot", "CourtHair", "Beard"):
                continue
            for kind, path in zip(pc.slot_ids(part, idx), paths):
                if path in built:
                    continue
                built.add(path)
                scan = "Gold" if kind == "Gem" else kind
                metal = scan in ("Gold", "Bronze")
                colors = palette[kind]
                boost = {
                    "Gold": 1.06,
                    "Bronze": (1.48, 1.32, 1.62)[idx],
                    "Linen": (0.98, 1.47, 2.48)[idx],
                    "Silk": (1.49, 1.89, 2.24)[idx],
                    "Slate": 1.70,
                    "Mist": (1.008, 0.828, 0.835)[idx],
                    "Gem": 1.07,
                }[kind]
                tint = tuple((int(colors[k : k + 2], 16) / 255) ** 2.2 * boost for k in (1, 3, 5))
                grey = sum(a * b for a, b in zip(tint, (0.35, 0.47, 0.18)))
                if scan != "Slate":
                    mix = 0.21 if scan in ("Gold", "Bronze", "Linen", "Silk") else 0.048
                    tint = tuple((1 - mix) * a + mix * grey for a in tint)
                rmin, rmax = {
                    "Gold": (0.265, 0.49),
                    "Bronze": (0.34, 0.61),
                    "Gem": (0.11, 0.27),
                    "Linen": (0.48, 0.85),
                    "Silk": (0.39, 0.76),
                    "Mist": (0.496, 0.84),
                    "Slate": (0.44, 0.72),
                }[kind]
                pbr_mi(
                    path.split("/")[-1],
                    tint=tint,
                    bc_t=tex[scan + "_BC"],
                    n_t=tex[scan + "_Normal_DX"],
                    r_t=tex[scan + "_Roughness"],
                    dn_t=tex[scan + "_Normal_DX"],
                    rmin=rmin,
                    rmax=rmax,
                    ns=0.13 if kind == "Gem" else (1.04 if metal else (0.57 if scan == "Linen" else 0.91)),
                    dns=0 if kind == "Gem" else (0.51 if metal else (0.20 if scan == "Linen" else 0.46)),
                    tile=(1.81 if scan == "Linen" else 1.0),
                    met=0.18 if kind == "Gem" else (0.72 if metal else 0.0),
                    finish=0.93 if metal else (0.73 if scan == "Mist" else 0.0),
                    spec=0.33 if metal else (0.202 if scan == "Mist" else 0.22),
                    rim=0.378 if scan == "Mist" else (0.019 if metal else 0.012),
                    rim_col=(
                        ((0.28, 0.62, 1.0), (0.09, 0.78, 0.74), (1, 0.275, 0.044))[idx]
                        if scan == "Mist"
                        else (0.90, 0.86, 0.82)
                    ),
                    hit_w=0 if scan == "Slate" else (0.31 if metal else (0.62 if scan == "Mist" else 0.84)),
                    diss_w=0 if scan == "Slate" else 1.0,
                    ped_scorch_w=1 if scan == "Slate" else 0,
                )


def charge_aura():
    # A separate additive shell is part of the same contact mesh. Integrate
    # light along the approximate chord of a view ray through this sphere.
    mat = mcu.begin_mat(
        UE_MATS,
        "M_TheGenie_Aura",
        two_sided=False,
        skel=False,
        blend_mode=u.BlendMode.BLEND_ADDITIVE,
        shading_model=u.MaterialShadingModel.MSM_UNLIT,
    )
    g = mcu.MatGraph(mat)
    tint = g.vector("Plasma", (0.033, 0.39, 1.0, 1.0), -400, -40)
    falloff = g.custom(
        "ArcaneHalo",
        u.CustomMaterialOutputType.CMOT_FLOAT3,
        ("Plasma", "WorldPos", "ActorPos"),
        """
        float3 rel=WorldPos-ActorPos;
        float3 view=normalize(Parameters.CameraVector);
        float r=saturate(length(cross(view,rel)) / 26.5);
        float a=atan2(rel.z,rel.y);
        float spiral = .5+.5*sin(5*a+15*r+sin(9*a+12*r));
        float base=pow(1.-r,2.1)*(.74+.52*spiral)+.053*pow(1.-r,.58);
        float ribbon=exp(-37.*abs(r-.46-.044*sin(7.*a+3.*r)));
        return Plasma.rgb*(2.37*base+.082*ribbon)+float3(.54,1.06,1.28)*pow(1.-r,8.8);
    """,
        0,
        0,
    )
    g.conn(tint, "RGB", falloff, "Plasma")
    g.conn(g.expr(u.MaterialExpressionWorldPosition, -320, 80), "", falloff, "WorldPos")
    g.conn(g.expr(u.MaterialExpressionActorPositionWS, -320, 180), "", falloff, "ActorPos")
    g.prop(falloff, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    g.prop(g.scalar("Intensity", 0.81, -120, 270), "", u.MaterialProperty.MP_OPACITY)
    u.MaterialEditingLibrary.recompile_material(mat)
    mcu.save_asset(mat)
    return mat


def glow(name, color):
    mat = mcu.begin_mat(
        UE_MATS,
        "M_TheGenie_" + name,
        two_sided=True,
        skel=False,
        shading_model=u.MaterialShadingModel.MSM_UNLIT,
    )
    g = mcu.MatGraph(mat)
    spark = g.vector("Spark", (*color, 1.0), -250, 0)
    if name == "Pulse":
        flux = g.custom(
            "CoreFalloff",
            u.CustomMaterialOutputType.CMOT_FLOAT3,
            ("Tint", "WorldPos", "ActorPos"),
            """
            float3 delta=WorldPos-ActorPos;
            float d=length(delta);
            float phase=atan2(delta.z,delta.y);
            float sparks=0.28+0.72*pow(abs(cos(3*phase+.41*d)),3.);
            float edge=smoothstep(6.,18.,d);
            float3 wave=lerp(Tint.rgb,float3(.092,.43,6.1),edge);
            float hemisphere = saturate(.49+delta.x*.053);
            wave *= lerp(float3(1.,.23,.54),float3(.88,1.22,1.05),hemisphere);
            float3 core=float3(19.,27.,34.)*pow(saturate(1.-d/8.),3.);
            return core+wave*sparks+float3(2.,.95,.047)*smoothstep(20.,33.,d);
            """,
            60,
            0,
        )
        g.conn(spark, "RGB", flux, "Tint")
        g.conn(g.expr(u.MaterialExpressionWorldPosition, -250, 140), "", flux, "WorldPos")
        g.conn(g.expr(u.MaterialExpressionActorPositionWS, -250, 260), "", flux, "ActorPos")
        g.prop(flux, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    else:
        g.prop(spark, "RGB", u.MaterialProperty.MP_EMISSIVE_COLOR)
    u.MaterialEditingLibrary.recompile_material(mat)
    mcu.save_asset(mat)
    return mat


def new_studio():
    sub = u.get_editor_subsystem(u.LevelEditorSubsystem)
    if EAL.does_asset_exist(UE_LEVEL):
        if not sub.load_level(UE_LEVEL):
            raise RuntimeError("Cannot open TheGenie level")
    elif not sub.new_level(UE_LEVEL):
        raise RuntimeError("Cannot create TheGenie level")
    world = u.EditorLevelLibrary.get_editor_world()
    if world.get_path_name().split(".")[0] != UE_LEVEL:
        raise RuntimeError(f"Wrong world {world.get_path_name()}")
    for actor in u.EditorLevelLibrary.get_all_level_actors():
        if str(actor.get_actor_label()).startswith(("Studio_", "TheGenie_")):
            actor.destroy_actor()
    mcu.setup_clean_studio_v2(UE_MATS)

    studio_rim = u.EditorLevelLibrary.spawn_actor_from_class(
        u.DirectionalLight, u.Vector(-300, 0, 320), u.Rotator(pitch=-18.0, yaw=158.0, roll=0.0)
    )
    studio_rim.set_actor_label("Studio_CoolBackRim")
    studio_rim.light_component.set_editor_property("intensity", 2.53)
    studio_rim.light_component.set_editor_property("light_color", u.Color(r=224, g=236, b=255, a=255))
    studio_rim.light_component.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
    studio_rim.light_component.set_editor_property("cast_shadows", False)

    mi_bg = mcu.make_mi(
        UE_MIS,
        "MI_TheGenie_StudioBackdrop",
        u.load_asset(f"{UE_MATS}/M_Studio_Backdrop"),
        vectors={"BgColor": (0.105, 0.108, 0.114, 1.0)},
        scalars={"Rough": 0.96, "Spec": 0.02},
    )
    mi_fl = mcu.make_mi(
        UE_MIS,
        "MI_TheGenie_StudioFloor",
        u.load_asset(f"{UE_MATS}/M_Studio_Backdrop"),
        vectors={"BgColor": (0.125, 0.130, 0.138, 1.0)},
        scalars={"Rough": 0.94, "Spec": 0.02},
    )
    for a in u.EditorLevelLibrary.get_all_level_actors():
        if a.get_actor_label() == "Studio_SkyLight":
            # Ambient environment, including the lower hemisphere, for
            # metal faces turned away from the studio key.
            sky = a.light_component
            cube = load("/Engine/EditorMaterials/AssetViewer/EpicQuadPanorama_CC+EV1")
            sky.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
            sky.set_editor_property("cubemap", cube)
            sky.set_editor_property("intensity", 0.73)
            sky.set_editor_property("lower_hemisphere_color", u.LinearColor(0.39, 0.37, 0.35, 1))
        elif a.get_actor_label() == "Studio_Backdrop":
            a.set_actor_location(u.Vector(-520, 0, 300), False, False)
            a.set_actor_scale3d(u.Vector(0.5, 160.0, 36.0))
            a.static_mesh_component.set_material(0, mi_bg)
        elif a.get_actor_label() == "Studio_Floor":
            a.set_actor_location(u.Vector(0, 0, -25.0), False, False)
            a.set_actor_scale3d(u.Vector(40.0, 160.0, 0.5))
            a.static_mesh_component.set_material(0, mi_fl)
    # Low frontal bounce reaches the brow and the inner corners of the eyes.
    for tag, angle, strength in (("Eyes", 10, 1.72), ("Fill", -17, 0.89)):
        fill = u.EditorLevelLibrary.spawn_actor_from_class(
            u.DirectionalLight,
            u.Vector(440, 0, 138),
            u.Rotator(pitch=angle, yaw=183 if tag == "Eyes" else 112, roll=0),
        )
        fill.set_actor_label("Studio_" + tag)
        fill.light_component.set_editor_property("intensity", strength)
        fill.light_component.set_editor_property("cast_shadows", False)
        fill.light_component.set_editor_property("specular_scale", 0.23)
        fill.light_component.set_editor_property("light_color", u.Color(224, 237, 255, 255))
    kicker = u.EditorLevelLibrary.spawn_actor_from_class(
        u.DirectionalLight, u.Vector(-220, -390, 342), u.Rotator(pitch=-42, yaw=55, roll=0)
    )
    kicker.set_actor_label("Studio_HairEdge")
    kicker.light_component.set_editor_property("intensity", 2.04)
    kicker.light_component.set_editor_property("light_color", u.Color(255, 225, 186, 255))
    kicker.light_component.set_editor_property("specular_scale", 0.53)
    kicker.light_component.set_editor_property("cast_shadows", False)
    return world


def capture(world, mod, audit, *, game=False):
    groups = {}
    body = load(mod["bodyMeshPath"])
    parts = {p["id"]: load(p["meshPath"]) for p in mod["parts"]}
    sms = {p["meshPath"].split("/")[-1]: load(p["meshPath"]) for p in mod["props"]}
    pedestal = load(mod["pedestalMeshPath"])
    skins = [pc.runtime_skin(mod, i, load) for i in range(3)]

    def spawn(group, tag, y, yaw, skin=0, clip="Idle", tick=15):
        cfg = skins[skin]
        smc, actors = mcu.spawn_modular_character(
            "TheGenie_" + tag,
            u.Vector(0, y, 0),
            u.Rotator(pitch=0, yaw=yaw, roll=0),
            body,
            parts,
            sms,
            cfg,
            load(mod["clips"][clip]),
            tick / 24,
            pedestal,
            cfg["materials"]["Pedestal"][0],
        )
        groups.setdefault(group, []).extend(actors)
        return smc, actors

    # Save only this lineup. Capture-only actors stay transient.
    for i, (y, angle) in enumerate([(189, 1), (65, -90), (-70, 180), (-201, -42)]):
        spawn("turn", f"Turn{i}", y, angle)
    sub = u.get_editor_subsystem(u.LevelEditorSubsystem)
    if not game and not sub.save_current_level():
        raise RuntimeError("Unable to save TheGenie studio")
    spawn("cover", "Cover", 0, 17)
    spawn("collar", "Collar", 0, 174, 0)
    front, _ = spawn("portrait", "Front", 0, -1, tick=0)
    three_quarter, _ = spawn("three_quarter", "ThreeQuarter", 0, 35, 0, tick=12)
    casting, _ = spawn("casting", "Casting", 0, 6, 0, "LungeAttack", 7)
    lamp, _ = spawn("lamp", "Lamp", 0, 14)
    for i, (clip, frame, angle) in enumerate(
        [
            ("Idle", 15, 0),
            ("Walk", 7, 28),
            ("LungeAttack", 7, -52),
            ("HitReact", 5, -14),
            ("DefenseBlock", 14, -6),
            ("DeathSettle", 34, -16),
            ("Victory", 21, 4),
        ]
    ):
        lead, _ = spawn("motion", clip, [470, 344, 225, 11, -127, -254, -431][i], angle, 0, clip, frame)

    for i in range(6):
        spawn("skins", "Kit" + str(i), (2.5 - i) * 116, -5 if i % 2 == 0 else 167, i // 2)
    attacker, group1 = spawn("fx", "Contact", 210, -60, 0, "LungeAttack", 7)
    _, group2 = spawn("fx", "Tint", -39, -2, 0, "HitReact", 5)
    _, group3 = spawn("fx", "Dissolving", -183, 3, 1, "Idle", 15)

    set_cpd_on_group(group2, hit_tint=1.0)
    set_cpd_on_group(group3, dissolve=0.315, dissolve_style=1.0)

    def effect(name, position, emission):
        a = u.EditorLevelLibrary.spawn_actor_from_class(u.StaticMeshActor, position, u.Rotator(0, 0, 0))
        a.set_actor_label("TheGenie_" + name)
        a.static_mesh_component.set_static_mesh(load(UE_MESHES + "/SM_TheGenie_" + name))
        component = a.static_mesh_component
        fx_material = load(UE_MATS + "/M_TheGenie_" + name) if game else glow(name, emission)
        if name == "Pulse":
            names = [
                str(x.get_editor_property("material_slot_name"))
                for x in component.get_editor_property("static_mesh").get_editor_property("static_materials")
            ]
            assert set(names) == {"Pulse", "Aura"}, names
            component.set_material(names.index("Pulse"), fx_material)
            component.set_material(
                names.index("Aura"), load(UE_MATS + "/M_TheGenie_Aura") if game else charge_aura()
            )
        else:
            component.set_material(0, fx_material)
        a.static_mesh_component.set_cast_shadow(False)
        groups["fx"].append(a)

    xf = attacker.get_socket_transform(u.Name("middle_01_l"), u.RelativeTransformSpace.RTS_WORLD)
    spark = xf.translation + u.Vector(0, -18, 4)
    effect("Pulse", spark, (0.113, 6.3, 19.0))
    bounce = u.EditorLevelLibrary.spawn_actor_from_class(u.PointLight, spark, u.Rotator(0, 0, 0))
    bounce.set_actor_label("TheGenie_SpellLight")
    lamp_light = bounce.get_component_by_class(u.PointLightComponent)
    lamp_light.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
    lamp_light.set_editor_property("intensity", 2.61)
    lamp_light.set_editor_property("attenuation_radius", 62.0)
    lamp_light.set_editor_property("light_color", u.Color(r=84, g=186, b=255, a=255))
    lamp_light.set_editor_property("cast_shadows", False)
    groups["fx"].append(bounce)
    effect("Ash", u.Vector(0, -183, 21.6), (11.0, 1.21, 0.08))
    shots = []

    def shot(tag, key, w, h, x, y, z, span, pitch=0, target_x=0):
        fov = math.degrees(2 * math.atan(0.5 * span / (x - target_x)))
        shots.append(
            dict(
                name=tag,
                res=(2 * w, 2 * h),
                loc=(x, y, z + pitch),
                tgt=(target_x, y, z),
                fov=fov,
                visible_groups={key},
            )
        )

    files = list(pc.RENDERS)
    shot(files[0], "turn", 1920, 1080, 1320, 0, 120, 524, 20)
    for k, actor, anchor, span, dz in [
        ("portrait", front, "head", 47.7, 9.4),
        ("three_quarter", three_quarter, "head", 43.4, 5.1),
        ("casting", casting, "hand_l", 30, 3.7),
        ("lamp", lamp, "Socket_Lamp", 61, 22),
    ]:
        p = actor.get_socket_location(u.Name(anchor))
        shot(
            "_" + k + ".png",
            k,
            1920,
            1920,
            p.x + 145,
            p.y + (-1.85 if k == "portrait" else 0),
            p.z + dz,
            span,
            {"three_quarter": 6.1, "portrait": 6.7, "casting": 3.5, "lamp": -1.0}[k],
            p.x,
        )
    shot(files[2], "motion", 2048, 620, 2230, -9, 129, 1096, 18)
    shot(files[3], "skins", 1920, 1080, 1700, 1, 118, 718, 16)
    shot(files[4], "fx", 1920, 1080, 1360, 7, 120, 545, 35)

    # Single portrait-format capture for the Art Hub thumbnail resolver.
    shot("_cover.png", "cover", 1200, 1600, 565, 1, 118, 211, 31)
    shot("_collar.png", "collar", 1024, 640, 270, 0, 191, 68, 48)

    class TheGenieCapture(SupersampledCapture):
        def finish(self, ok=True):
            if ok:
                try:
                    subprocess.run(
                        ["python", str(SCRIPT_DIR / "panels.py")] + (["--game"] if game else []),
                        check=True,
                        creationflags=subprocess.CREATE_NO_WINDOW,
                    )
                except Exception:
                    u.log_error(traceback.format_exc())
                    ok = False
            super().finish(ok=ok)

    target = pc.BASE / "board/renders" if game else UE_RENDER_DIR
    meta = pc.WORK / "board_studio.json" if game else AUDIT_PATH
    TheGenieCapture(world, shots, target, meta, audit, groups)


def main():
    start = time.time()
    world = new_studio()
    mod = pc.block()
    if os.environ.get("THEGENIE_CAPTURE_ONLY") == "1":
        audit = json.loads(AUDIT_PATH.read_text())
        audit.pop("renders", None)
        resolve_material_slots(mod)
        bind_defaults(mod)
    else:
        audit = import_assets(mod)
        audit.update(
            hero="TheGenie",
            asset_id=pc.SPEC["asset_id"],
            ue_root=UE_ROOT,
            elapsed_s=round(time.time() - start, 2),
            engine=u.SystemLibrary.get_engine_version(),
        )
        AUDIT_PATH.write_text(json.dumps(audit, indent=2))
    assert abs(audit["fwd_yaw"]) <= 0.25
    capture(world, mod, audit)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        u.log_error(traceback.format_exc())
        u.EditorPythonScripting.set_keep_python_script_alive(False)
        u.SystemLibrary.execute_console_command(u.EditorLevelLibrary.get_editor_world(), "QUIT_EDITOR")
        raise
