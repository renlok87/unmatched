#!/usr/bin/env python3
"""Step 4: Unreal Engine 5.9 Import, Look-Dev & 5-Shot Studio Showcase for Modular #09 Muhammad Ali
(ASSET-MUHAMMAD-ALI-001, 0% Tripo body, 0% cross-hero reuse!).

Sources:
  - UE 5.9 MetaHuman body & face + Cycles 2K anatomical normal/AO bake + UE 5.9 Lookdev_UHM micro-pores
  - Blender 5.2 Essentials Procedural Hair Nodes -> layered coiled-afro 3D Hair Cards + 3D brows + MetaHuman lashes
  - Real Blender Cloth Sim white satin boxing trunks + 4-channel gathered waistband + razor-sharp side stripe slot
  - Sculpted 14oz crimson leather boxing gloves + double white piping + 3D wrist laces & metallic eyelets
  - Tall laced white boxing boots + 9 eyelet pairs + 3D crisscrossed laces + flat split-heel sole
  - Skin 2: Cloth-Sim championship terry towel; Skin 3: 3D wound white cotton hand wraps over real 5-finger fists
  - Two-tier dark slate pedestal Z=[0.0, +21.0 cm] (CC0 Rock058)
  - 7 combat clips @ 24fps (Fab.com Motifect Combat Complete + zero-twist boxing kinematics)

Outputs:
  - /Game/Experiments/MuhammadAliModular/** (100% LOD0-lock, 100% never_stream=True)
  - renders/01_turnaround_4views.png .. renders/05_combat_vfx_hittint_dissolve.png
  - work/ue5_import_audit.json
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
if str(COMMON_DIR) not in sys.path:
    sys.path.insert(0, str(COMMON_DIR))

import modular_common_ue5 as mcu  # noqa: E402

FBX_DIR = EXP_ROOT / "export" / "fbx"
TEX_DIR = EXP_ROOT / "textures"
MH_DIR = EXP_ROOT / "contract" / "metahuman_export"
CC0_RAW = REPO_ROOT / "art" / "material-library" / "cc0-raw"

UE_RENDER_DIR = EXP_ROOT / "renders"
AUDIT_PATH = EXP_ROOT / "work" / "ue5_import_audit.json"

UE_ROOT = "/Game/Experiments/MuhammadAliModular"
UE_MESHES = f"{UE_ROOT}/Meshes"
UE_ANIMS = f"{UE_ROOT}/Animations"
UE_TEX_BAKED = f"{UE_ROOT}/Textures/Baked"
UE_TEX_CC0 = f"{UE_ROOT}/Textures/CC0"
UE_MATS = f"{UE_ROOT}/Materials"
UE_MIS = f"{UE_ROOT}/Materials/Skins"
UE_LEVEL = f"{UE_ROOT}/L_MuhammadAliModularShowcase"

EAL = u.EditorAssetLibrary
TAG = "ALI_UE5"
PEDESTAL_LIFT_CM = 21.0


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


def ensure_sm_lod0_lock(sm_mesh):
    sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
    if sub is not None and hasattr(sub, "get_lod_count"):
        n_before = int(sub.get_lod_count(sm_mesh))
        if n_before > 1 and hasattr(sub, "remove_lods"):
            sub.remove_lods(sm_mesh)
    mcu.save_asset(sm_mesh)
    return int(sub.get_lod_count(sm_mesh)) if (sub and hasattr(sub, "get_lod_count")) else 1


ALI_CPD_COMBAT_HLSL = """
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
// Two-tier slate pedestal sits at Z=[0, +21.0cm] natively; shift qBase.z so 0 = boxing boot sole plane!
qBase.z = qBase.z - 21.0;

// 1. V27 PURE DEEP-CRIMSON COMBAT HIT FLASH (CPD 12)
//    - Preserves Ali's rich dark complexion luminance (DARKENS G/B instead of boosting R -> ZERO chalky salmon-pink bleaching!)
//    - Cohesive ruby-crimson BaseColor tint + saturated deep crimson Fresnel contour across skin, trunks, boots & hair rim!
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
    // V42b PUNCHY DEEP-CRIMSON HIT FLASH (kills pastel-pink wash on white trunks with rich ruby core & glowing crimson rim!)
    float lumBC = dot(bc, float3(0.299, 0.587, 0.114));
    float brightDamp = lerp(1.0, 0.24, smoothstep(0.22, 0.54, lumBC));
    float3 hitCore = bc * float3(0.94 * brightDamp, 0.012 * brightDamp, 0.016 * brightDamp);
    bc = lerp(bc, hitCore, ht * saturate(0.74 + 0.26 * rim));
    em = em * (1.0 - ht * 0.58)
       + float3(6.20, 0.008, 0.016) * (pow(rim, 0.84) * 3.30 + 0.20 * smoothstep(0.30, 0.68, lumBC)) * ht;
}

// 2. V23 ASYMMETRIC DIAGONAL TURBULENT BOTTOM-UP ASH DISSOLVE (CPD 13/14)
//    Breaks BOTH boot cuffs diagonally & organically (ZERO flat horizontal cut, ZERO hollow pale cuff wall!), rich 18cm charred soot + pale ash gradient!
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

    // V27 ROTATION-INVARIANT DUAL BOOT-PRINT PLINTH SCORCH MARKS (aligned strictly under LEFT & RIGHT dissolved boots -> ZERO empty-gap center dot!)
    if (PedestalScorchW > 0.001 && DissolveStyle > 0.5) {
        float2 left2 = normalize(UnitLeftWorld.xy + float2(1e-4, 1e-4));
        float2 fwd2  = float2(-left2.y, left2.x);
        float side_cm = dot(qBase.xy, left2);
        float fwd_cm  = dot(qBase.xy, fwd2);
        float rBootL = length(float2((side_cm - 21.0) * 1.05, (fwd_cm - 2.0) * 0.68));
        float rBootR = length(float2((side_cm + 21.0) * 1.05, (fwd_cm + 2.0) * 0.68));
        // V31 ORGANIC SCATTERED EMBER-ASH FOOTPRINT SCORCH (warped by high-freq FBM -> ZERO uniform circular stove-burner discs!)
        float rWarp = (noise_hi - 0.5) * 11.5;
        float rFoot = min(rBootL, rBootR) + rWarp;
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
            // V34 BALANCED ORGANIC ASYMMETRIC BOTH-CALF TURBULENT ASH DISSOLVE (both calves glow hot fiery orange-gold!)
            float gentleWave = (q.y / 28.0) * 4.2 + 3.8 * sin(q.y * 0.28 + q.x * 0.26);
            float n_edge = (noise_hi - 0.5) * 16.5 + gentleWave;
            float burnCoord = relZ + n_edge;
            float cutVal = effP * 144.0;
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


def build_ali_skin_subsurface_profile(ue_mats):
    """Create REAL UE 5.9 Burley SubsurfaceProfile (exact Epic MetaHuman SSP_skin_unified dual-lobe skin specular + SSS)."""
    pkg = f"{ue_mats}/SSP_MuhammadAli_Skin"
    if EAL.does_asset_exist(pkg):
        EAL.delete_asset(pkg)
    at = u.AssetToolsHelpers.get_asset_tools()
    factory = u.SubsurfaceProfileFactory() if hasattr(u, "SubsurfaceProfileFactory") else u.new_object(type=u.Factory)
    ssp = at.create_asset("SSP_MuhammadAli_Skin", ue_mats, u.SubsurfaceProfile, factory)
    if ssp is None:
        raise RuntimeError("Failed to create SSP_MuhammadAli_Skin USubsurfaceProfile!")
    s = ssp.get_editor_property("settings")
    # V26b PHYSICALLY CALIBRATED DRY-SATIN ATHLETIC DARK SKIN BURLEY SSS:
    # Keeps normal_scale=1.00 + tight scatter_radius=0.38 for razor-sharp 4K pores/muscles/lips,
    # while restoring roughness0=0.88 / roughness1=1.28 (in UE5 SSP roughness0 MULTIPLIES Roughness -> kills baby-oil wet plastic glare 100%!)
    ssp_props = {
        "enable_burley": True,
        "enable_mean_free_path": True,
        "mean_free_path_color": u.LinearColor(0.56, 0.17, 0.075, 1.0),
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
        "subsurface_color": u.LinearColor(0.48, 0.22, 0.12, 1.0),
        "falloff_color": u.LinearColor(0.84, 0.26, 0.14, 1.0),
        "surface_albedo": u.LinearColor(1.0, 1.0, 1.0, 1.0),
        "tint": u.LinearColor(1.0, 1.0, 1.0, 1.0),
        "transmission_tint_color": u.LinearColor(0.24, 0.065, 0.018, 1.0),
    }
    for k, v in ssp_props.items():
        s.set_editor_property(k, v)
    ssp.set_editor_property("settings", s)
    mcu.save_asset(ssp)
    mcu.log(TAG, "Created real MetaHuman Burley SubsurfaceProfile SSP_MuhammadAli_Skin (dual-lobe specular + SSS)")
    return ssp


def _build_ali_master_impl(ue_mats, mat_name, tex, shading_model, ssp=None):
    """Build local master shader (either M_MuhammadAliPBR_V2 DefaultLit or M_MuhammadAliSkin_SSS SubsurfaceProfile)
    with MetaHuman dermal pores, HairSheenMode, EyeCorneaMode, ForceInvisible & native CPD 12/13/14!"""
    st = u.MaterialSamplerType
    mp = u.MaterialProperty
    cmot = u.CustomMaterialOutputType

    m = mcu.begin_mat(ue_mats, mat_name, two_sided=True, blend_mode=u.BlendMode.BLEND_MASKED, shading_model=shading_model)
    m.set_editor_property("opacity_mask_clip_value", 0.35)
    if ssp is not None:
        m.set_editor_property("subsurface_profile", ssp)
    g = mcu.MatGraph(m)

    uv0 = g.uv(0, -1400, -160)
    uv1 = g.uv(1, -1400, 320)
    tile_s = g.scalar("TileScale", 4.0, -1400, 440)
    uv1_t = g.expr(u.MaterialExpressionMultiply, -1180, 360)
    g.conn(uv1, "", uv1_t, "A")
    g.conn(tile_s, "", uv1_t, "B")

    t_bc = g.tex2d("BaseColorTex", st.SAMPLERTYPE_COLOR, tex["White"], -920, -480); g.conn(uv0, "", t_bc, "UVs")
    t_al = g.tex2d("AlphaMaskTex", st.SAMPLERTYPE_MASKS, tex["White"], -920, -280); g.conn(uv0, "", t_al, "UVs")
    t_ao = g.tex2d("AOTex", st.SAMPLERTYPE_MASKS, tex["White"], -920, -80); g.conn(uv0, "", t_ao, "UVs")
    t_n0 = g.tex2d("NormalTex", st.SAMPLERTYPE_NORMAL, tex["FlatNormal"], -920, 140); g.conn(uv0, "", t_n0, "UVs")
    t_r = g.tex2d("RoughTex", st.SAMPLERTYPE_MASKS, tex["MidGray"], -920, 340); g.conn(uv0, "", t_r, "UVs")
    t_dn = g.tex2d("DetailNormal", st.SAMPLERTYPE_NORMAL, tex["FlatNormal"], -920, 560); g.conn(uv1_t, "", t_dn, "UVs")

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
        "AliPBRBaseColor", cmot.CMOT_FLOAT3,
        ("TexC", "TintC", "TexBlend", "Desat", "AO", "AOStr", "ShadowLift"),
        """
        float l = dot(TexC.rgb, float3(0.299, 0.587, 0.114));
        float3 src = lerp(TexC.rgb, float3(l, l, l), saturate(Desat));
        float sl = max(0.0, ShadowLift);
        src = pow(max(src, float3(0.002, 0.002, 0.002)), lerp(1.0, 0.88, saturate(sl * 10.0))) + float3(sl, sl * 0.96, sl * 0.92);
        float3 col = lerp(TintC.rgb, src * TintC.rgb, saturate(TexBlend));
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

    sp_al = g.expr(u.MaterialExpressionScreenPosition, -620, -80)
    c_mask0 = g.custom(
        "AliAlphaMask", cmot.CMOT_FLOAT1, ("AlTex", "AlW", "DitherH", "ScreenPos"),
        """
        float a = lerp(1.0, saturate(AlTex), saturate(AlW));
        if (DitherH > 0.5 && AlW > 0.5) {
            float ign = frac(52.9829189 * frac(dot(ScreenPos.xy * float2(1920.0, 1080.0), float2(0.06711056, 0.00583715))));
            return saturate(a - (ign - 0.5) * 0.42);
        }
        return a;
        """,
        -260, -100,
    )
    g.conn(t_al, "R", c_mask0, "AlTex")
    g.conn(p_alw, "", c_mask0, "AlW")
    g.conn(p_dith, "", c_mask0, "DitherH")
    g.conn(sp_al, "", c_mask0, "ScreenPos")

    c_rgh = g.custom(
        "AliPBRRough", cmot.CMOT_FLOAT1,
        ("RTex", "RMin", "RMax", "EyeM", "DN", "SkinW"),
        "float poreVar = ((DN.x + DN.y) * 0.5) * 0.24 * saturate(SkinW * 6.0); float r = saturate(lerp(RMin, RMax, saturate(RTex)) + poreVar); return (EyeM > 0.5) ? lerp(RMin, RMax, 0.5) : r;",
        -260, 140,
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
        "AliPBRNormalRNM", cmot.CMOT_FLOAT3,
        ("N1", "N2", "S1", "S2"),
        "float3 n1=normalize(float3(N1.xy*S1,max(0.05,N1.z))); float3 n2=normalize(float3(N2.xy*S2,max(0.05,N2.z))); float3 t=n1+float3(0,0,1); float3 u=n2*float3(-1,-1,1); return normalize(t*dot(t,u)/max(t.z,0.001)-u);",
        -260, 440,
    )
    g.conn(t_n0, "RGB", c_nrm, "N1")
    g.conn(t_dn, "RGB", c_nrm, "N2")
    g.conn(p_ns, "", c_nrm, "S1")
    g.conn(p_dns, "", c_nrm, "S2")
    g.prop(c_nrm, "", mp.MP_NORMAL)

    c_rim = g.custom(
        "AliPBRRimSkinEye", cmot.CMOT_FLOAT3,
        ("RimExp", "RimS", "RimC", "SkinW", "EyeM", "EyeBC"),
        """
        float3 N = normalize(Parameters.WorldNormal);
        float3 V = normalize(Parameters.CameraVector);
        float ndv = saturate(dot(N, V));
        float fres = pow(1.0 - ndv, max(1.0, RimExp));
        float3 r = RimC.rgb * fres * max(0.0, RimS);
        float3 sss = float3(0.22, 0.078, 0.032) * (0.25 + 0.75 * pow(1.0 - ndv, 2.2)) * saturate(SkinW);
        float eyeLum = dot(EyeBC.rgb, float3(0.299, 0.587, 0.114));
        float irisOnly = 1.0 - smoothstep(0.18, 0.34, eyeLum);
        float3 eyeGlow = (EyeM > 0.5) ? saturate(EyeBC.rgb) * (0.025 * irisOnly) : float3(0, 0, 0);
        return r + sss + eyeGlow;
        """,
        -180, 680,
    )
    g.conn(p_rim_exp, "", c_rim, "RimExp")
    g.conn(p_rim, "", c_rim, "RimS")
    g.conn(p_rimc, "RGBA", c_rim, "RimC")
    g.conn(p_skinw, "", c_rim, "SkinW")
    g.conn(p_eyem, "", c_rim, "EyeM")
    g.conn(t_bc, "RGBA", c_rim, "EyeBC")

    cpd_hit = g.cpd_scalar("CPD_HitTint", 12, 180, 0)
    cpd_dis = g.cpd_scalar("CPD_Dissolve", 13, 180, 90)
    cpd_sty = g.cpd_scalar("CPD_DissolveStyle", 14, 180, 180)
    wp = g.expr(u.MaterialExpressionWorldPosition, 180, 290)
    ap = g.expr(u.MaterialExpressionActorPositionWS, 180, 370)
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
        ("OrigBC", "OrigEm", "BaseMask", "BaseAO", "ForceInvis", "HitTint", "HitTintW", "Dissolve", "DissolveW", "PedestalScorchW", "DissolveStyle", "WorldPos", "ActorPos", "UnitZWorld", "UnitLeftWorld", "ScreenPos"),
        ALI_CPD_COMBAT_HLSL,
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


def build_ali_pbr_master(ue_mats, tex):
    """Build BOTH M_MuhammadAliPBR_V2 (DefaultLit gear/hair/eyes/pedestal) AND M_MuhammadAliSkin_SSS (REAL UE 5.9 MetaHuman Burley SubsurfaceProfile skin!)."""
    ssp_skin = build_ali_skin_subsurface_profile(ue_mats)
    m_pbr = _build_ali_master_impl(ue_mats, "M_MuhammadAliPBR_V2", tex, u.MaterialShadingModel.MSM_DEFAULT_LIT, ssp=None)
    m_skin = _build_ali_master_impl(ue_mats, "M_MuhammadAliSkin_SSS", tex, u.MaterialShadingModel.MSM_SUBSURFACE_PROFILE, ssp=ssp_skin)
    return m_pbr, m_skin


def import_all_textures():
    tex = {}
    work_dir = EXP_ROOT / "work"
    tex["White"] = mcu.make_flat_texture(work_dir, UE_TEX_CC0, "T_Default_White", (255, 255, 255, 255), "BC")
    tex["Black"] = mcu.make_flat_texture(work_dir, UE_TEX_CC0, "T_Default_Black", (0, 0, 0, 255), "LINEAR")
    tex["FlatNormal"] = mcu.make_flat_texture(work_dir, UE_TEX_CC0, "T_Default_FlatNormal", (128, 128, 255, 255), "NORMAL_DX")
    tex["MidGray"] = mcu.make_flat_texture(work_dir, UE_TEX_CC0, "T_Default_MidGray", (128, 128, 128, 255), "LINEAR")

    lash_alpha_p = TEX_DIR / "T_Ali_Eyelashes_Alpha.png"
    # 1. All Baked Muhammad Ali 2K PBR Textures (MetaHuman Face/Body + Procedural Afro Hair + Cloth Trunks/Gloves/Boots/Towel/Wraps)
    baked_list = [
        ("Head_BC",       TEX_DIR / "T_Ali_Head_BC.png",             "BC"),
        ("Head_N",        TEX_DIR / "T_Ali_Head_Normal_DX.png",      "NORMAL_DX"),
        ("Head_R",        TEX_DIR / "T_Ali_Head_Roughness.png",      "LINEAR"),
        ("Head_AO",       TEX_DIR / "T_Ali_Head_AO.png",             "LINEAR"),
        ("Body_BC",       TEX_DIR / "T_Ali_Body_BC.png",             "BC"),
        ("Body_N",        TEX_DIR / "T_Ali_Body_Normal_DX.png",      "NORMAL_DX"),
        ("Body_R",        TEX_DIR / "T_Ali_Body_Roughness.png",      "LINEAR"),
        ("Body_AO",       TEX_DIR / "T_Ali_Body_AO.png",             "LINEAR"),
        ("Eye_BC",        TEX_DIR / "T_Ali_Eye_BC.png",              "BC"),
        ("Lash_Alpha",    lash_alpha_p,                              "LINEAR"),
        ("Hair_BC",       TEX_DIR / "T_Ali_Hair_BC.png",             "BC"),
        ("Hair_Alpha",    TEX_DIR / "T_Ali_Hair_Alpha.png",          "LINEAR"),
        ("Hair_N",        TEX_DIR / "T_Ali_Hair_Normal_DX.png",      "NORMAL_DX"),
        ("Hair_R",        TEX_DIR / "T_Ali_Hair_Roughness.png",      "LINEAR"),
        ("Trunks_BC",     TEX_DIR / "T_Ali_Trunks_BC.png",           "BC"),
        ("Trunks_N",      TEX_DIR / "T_Ali_Trunks_Normal_DX.png",    "NORMAL_DX"),
        ("Trunks_R",      TEX_DIR / "T_Ali_Trunks_Roughness.png",    "LINEAR"),
        ("Trunks_AO",     TEX_DIR / "T_Ali_Trunks_AO.png",           "LINEAR"),
        ("Gloves_BC",     TEX_DIR / "T_Ali_Gloves_BC.png",           "BC"),
        ("Gloves_N",      TEX_DIR / "T_Ali_Gloves_Normal_DX.png",    "NORMAL_DX"),
        ("Gloves_R",      TEX_DIR / "T_Ali_Gloves_Roughness.png",    "LINEAR"),
        ("Gloves_AO",     TEX_DIR / "T_Ali_Gloves_AO.png",           "LINEAR"),
        ("Boots_BC",      TEX_DIR / "T_Ali_Boots_BC.png",            "BC"),
        ("Boots_N",       TEX_DIR / "T_Ali_Boots_Normal_DX.png",     "NORMAL_DX"),
        ("Boots_R",       TEX_DIR / "T_Ali_Boots_Roughness.png",     "LINEAR"),
        ("Boots_AO",      TEX_DIR / "T_Ali_Boots_AO.png",            "LINEAR"),
        ("Towel_BC",      TEX_DIR / "T_Ali_Towel_BC.png",            "BC"),
        ("Towel_N",       TEX_DIR / "T_Ali_Towel_Normal_DX.png",     "NORMAL_DX"),
        ("Towel_R",       TEX_DIR / "T_Ali_Towel_Roughness.png",     "LINEAR"),
        ("Towel_AO",      TEX_DIR / "T_Ali_Towel_AO.png",            "LINEAR"),
        ("Wraps_BC",      TEX_DIR / "T_Ali_HandWraps_BC.png",        "BC"),
        ("Wraps_N",       TEX_DIR / "T_Ali_HandWraps_Normal_DX.png", "NORMAL_DX"),
        ("Wraps_R",       TEX_DIR / "T_Ali_HandWraps_Roughness.png", "LINEAR"),
    ]
    for key, src_p, kind in baked_list:
        if not src_p.is_file():
            raise FileNotFoundError(f"Missing Ali texture: {src_p}")
        t_obj = mcu.import_texture(src_p, UE_TEX_BAKED, f"T_Ali_{key}", kind)
        # Clamp Head_* and Body_* UV addressing so mip 2-4 NEVER wraps dark hair/opposite borders across the neck seam!
        if key.startswith(("Head_", "Body_")):
            t_obj.set_editor_property("address_x", u.TextureAddress.TA_CLAMP)
            t_obj.set_editor_property("address_y", u.TextureAddress.TA_CLAMP)
            mcu.save_asset(t_obj)
        tex[key] = t_obj

    # Native UE 5.9 MetaHuman Lookdev_UHM skin micro-pore normal (STRICT — ZERO silent FlatNormal fallback!)
    mh_pore_png = TEX_DIR / "T_Ali_MH_SkinMicro_N.png"
    if not mh_pore_png.is_file():
        raise FileNotFoundError(f"CRITICAL: Missing real MetaHuman dermal pore map {mh_pore_png}!")
    tex["MH_Pore_N"] = mcu.import_texture(mh_pore_png, UE_TEX_BAKED, "T_Ali_MH_SkinMicro_N", "NORMAL_DX")

    # 2. Local CC0 2K PBR Library (strictly art/material-library/cc0-raw/)
    cc0_list = [
        ("Fabric61_N",  CC0_RAW / "Fabric061"  / "Fabric061_2K-JPG_NormalDX.jpg",       "NORMAL_DX"),
        ("Fabric19_N",  CC0_RAW / "Fabric019"  / "Fabric019_2K-JPG_NormalDX.jpg",       "NORMAL_DX"),
        ("Fabric30_N",  CC0_RAW / "Fabric030"  / "Fabric030_2K-JPG_NormalDX.jpg",       "NORMAL_DX"),
        ("Leather26_N", CC0_RAW / "Leather026" / "Leather026_2K-JPG_NormalDX.jpg",      "NORMAL_DX"),
        ("Leather30_N", CC0_RAW / "Leather030" / "Leather030_2K-JPG_NormalDX.jpg",      "NORMAL_DX"),
        ("Rock58_BC",   CC0_RAW / "Rock058"    / "Rock058_2K-JPG_Color.jpg",            "BC"),
        ("Rock58_N",    CC0_RAW / "Rock058"    / "Rock058_2K-JPG_NormalDX.jpg",         "NORMAL_DX"),
        ("Rock58_R",    CC0_RAW / "Rock058"    / "Rock058_2K-JPG_Roughness.jpg",        "LINEAR"),
        ("Rock58_AO",   CC0_RAW / "Rock058"    / "Rock058_2K-JPG_AmbientOcclusion.jpg", "LINEAR"),
    ]
    for k, src_p, kind in cc0_list:
        if not src_p.is_file():
            raise FileNotFoundError(f"Missing CC0 texture: {src_p}")
        tex[k] = mcu.import_texture(src_p, UE_TEX_CC0, f"T_CC0_{k}", kind)

    mcu.log(TAG, f"Imported {len(set(tex.values()))} unique textures (100% never_stream=True)")
    return tex


def import_all_meshes_and_anims():
    mcu.purge_old_mesh_and_anim_assets(UE_MESHES, UE_ANIMS)

    body_sk = mcu.import_fbx(FBX_DIR / "SK_MuhammadAli_Body.fbx", UE_MESHES, "SK_MuhammadAli_Body", "skeletal", create_phys=True)
    mcu.ensure_lod0_lock(body_sk)
    shared_skel = body_sk.get_editor_property("skeleton")

    sk_meshes = {"Body": body_sk}
    for key, fname in (
        ("Hair",      "SK_MuhammadAli_Hair"),
        ("Trunks",    "SK_MuhammadAli_Trunks"),
        ("Gloves",    "SK_MuhammadAli_Gloves"),
        ("Boots",     "SK_MuhammadAli_Boots"),
        ("Towel",     "SK_MuhammadAli_Towel"),
        ("HandWraps", "SK_MuhammadAli_HandWraps"),
    ):
        sk = mcu.import_fbx(FBX_DIR / f"{fname}.fbx", UE_MESHES, fname, "skeletal", skeleton=shared_skel, create_phys=False)
        mcu.ensure_lod0_lock(sk)
        sk_meshes[key] = sk

    sm_ped = mcu.import_fbx(FBX_DIR / "SM_MuhammadAli_Pedestal.fbx", UE_MESHES, "SM_MuhammadAli_Pedestal", "static")
    ensure_sm_lod0_lock(sm_ped)
    sm_meshes = {"SM_MuhammadAli_Pedestal": sm_ped}
    for vfx_sm_name in ("SM_Ali_PunchShockDome", "SM_Ali_PunchArcWake"):
        vfx_p = FBX_DIR / f"{vfx_sm_name}.fbx"
        if vfx_p.is_file():
            v_sm = mcu.import_fbx(vfx_p, UE_MESHES, vfx_sm_name, "static")
            ensure_sm_lod0_lock(v_sm)
            sm_meshes[vfx_sm_name] = v_sm

    anims = {}
    for aname in (
        "Anim_MuhammadAli_Idle",
        "Anim_MuhammadAli_WalkCycle",
        "Anim_MuhammadAli_LungeAttack",
        "Anim_MuhammadAli_DefenseBlock",
        "Anim_MuhammadAli_HitReact",
        "Anim_MuhammadAli_DeathSettle",
        "Anim_MuhammadAli_Victory",
    ):
        anims[aname] = mcu.import_fbx(FBX_DIR / f"{aname}.fbx", UE_ANIMS, aname, "anim", skeleton=shared_skel)

    mcu.log(TAG, f"Imported {len(sk_meshes)} LOD0-locked SKs, {len(sm_meshes)} LOD0-locked SM, {len(anims)} Anims")
    return sk_meshes, sm_meshes, anims


def build_skins(master_pbr, master_skin, tex):
    def pbr_mi(
        name, tint=(1.0, 1.0, 1.0), bc_t=None, n_t=None, r_t=None, ao_t=None, dn_t=None, al_t=None,
        rmin=0.38, rmax=0.64, tex_blend=1.0, desat=0.0, met=0.0, spec=0.42, ns=0.85, dns=0.25, tile=5.0,
        ao_s=0.30, rim=0.03, rim_exp=3.5, rim_col=(0.90, 0.86, 0.82), skin_w=0.0,
        eye_mode=0.0, al_w=0.0, dither_h=0.0, force_invis=0.0, hit_w=1.0, diss_w=1.0, ped_scorch_w=0.0, shadow_lift=0.0,
        parent=None, sss_op=0.90,
    ):
        return mcu.make_mi(
            UE_MIS, name, parent or master_pbr,
            vectors={"BaseColorTint": (*tint, 1.0), "RimColor": (*rim_col, 1.0)},
            scalars={
                "TexColorBlend": tex_blend,
                "DesaturateAmt": desat,
                "AOStrength": ao_s,
                "ShadowLift": shadow_lift,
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
                "AlphaMaskTex": al_t or tex["White"],
                "NormalTex": n_t or tex["FlatNormal"],
                "RoughTex": r_t or tex["MidGray"],
                "AOTex": ao_t or tex["White"],
                "DetailNormal": dn_t or tex["FlatNormal"],
            },
        )

    # Invisible slot masker (hides Hands under gloves in Skins 1-2, Feet under boots in all 3 skins, EyeShell in UE5!)
    mi_invis = pbr_mi("MI_Ali_InvisibleMask", force_invis=1.0, hit_w=0.0, diss_w=0.0)

    # V42 RICH CONCEPT-BRONZE NON-WAXY DERMAL SKIN (richer #5A3B2A tone + stronger patchy micro-roughness/pore relief, zero plastic wax!)
    mi_head = pbr_mi(
        "MI_Ali_Head_Shared", parent=master_skin, tint=(1.08, 1.02, 0.96),
        bc_t=tex["Head_BC"], n_t=tex["Head_N"], r_t=tex["Head_R"], ao_t=tex["Head_AO"], dn_t=tex["MH_Pore_N"],
        rmin=0.45, rmax=0.82, spec=0.21, ns=1.62, dns=0.82, tile=1.85, ao_s=0.52,
        rim=0.016, rim_exp=3.9, rim_col=(0.95, 0.80, 0.65), skin_w=0.20, sss_op=0.94, hit_w=0.92, shadow_lift=0.014,
    )
    mi_body = pbr_mi(
        "MI_Ali_Body_Shared", parent=master_skin, tint=(1.08, 1.02, 0.96),
        bc_t=tex["Body_BC"], n_t=tex["Body_N"], r_t=tex["Body_R"], ao_t=tex["Body_AO"], dn_t=tex["MH_Pore_N"],
        rmin=0.46, rmax=0.84, spec=0.20, ns=1.78, dns=1.05, tile=4.20, ao_s=0.58,
        rim=0.016, rim_exp=3.9, rim_col=(0.95, 0.80, 0.65), skin_w=0.20, sss_op=0.94, hit_w=0.92, shadow_lift=0.012,
    )
    # V40b NATURAL LIVING HUMAN EYES (ZERO emissive shadow_lift -> kills glowing white eyes while preserving crisp warm sclera + dark-brown Ali iris!)
    mi_eye = pbr_mi(
        "MI_Ali_Eye_Shared", tint=(0.98, 0.95, 0.92),
        bc_t=tex["Eye_BC"], n_t=tex["FlatNormal"], r_t=tex["Black"], ao_t=tex["White"],
        rmin=0.140, rmax=0.200, spec=0.28, ns=0.0, dns=0.0, rim=0.0, eye_mode=1.0, hit_w=0.10, shadow_lift=0.0,
    )
    mi_lash = pbr_mi(
        "MI_Ali_Eyelashes_Shared", tint=(0.045, 0.034, 0.028), tex_blend=0.0,
        al_t=tex["Lash_Alpha"], al_w=1.0, dither_h=0.0, force_invis=1.0,
        rmin=0.65, rmax=0.85, spec=0.14, ns=0.0, dns=0.0, rim=0.01, hit_w=0.0, diss_w=1.0,
    )
    # V42b YOUNG JET-BLACK 4C COILS WITH SUBTLE CHARCOAL SHEEN + SEAMLESS SCALP CAP + SOFT FEATHERED 3D BROWS!
    mi_hair_strands = pbr_mi(
        "MI_Ali_Hair_Strands_Shared", tint=(0.24, 0.22, 0.21),
        bc_t=tex["Hair_BC"], n_t=tex["Hair_N"], r_t=tex["Hair_R"], al_t=tex["Hair_Alpha"], al_w=1.0, dither_h=0.0,
        rmin=0.48, rmax=0.84, spec=0.20, ns=1.95, dns=0.0, rim=0.028, rim_exp=3.8, rim_col=(0.36, 0.33, 0.30), hit_w=0.0, shadow_lift=0.008,
    )
    mi_hair_cap = pbr_mi(
        "MI_Ali_Hair_ScalpCap_Shared", tint=(0.20, 0.185, 0.175),
        bc_t=tex["Hair_BC"], n_t=tex["Hair_N"], r_t=tex["Hair_R"], al_w=0.0,
        rmin=0.58, rmax=0.88, spec=0.14, ns=1.50, dns=0.0, rim=0.012, rim_exp=4.2, rim_col=(0.30, 0.28, 0.26), hit_w=0.0, shadow_lift=0.006,
    )
    mi_hair_brows = pbr_mi(
        "MI_Ali_Hair_Brows_Shared", tint=(0.17, 0.135, 0.115), tex_blend=1.0,
        bc_t=tex["Hair_BC"], n_t=tex["Hair_N"], r_t=tex["Hair_R"], al_t=tex["Hair_Alpha"],
        al_w=1.0, dither_h=1.0, rmin=0.66, rmax=0.90, spec=0.10, ns=1.05, dns=0.0, rim=0.008, hit_w=0.0, shadow_lift=0.005,
    )

    # V41 PLUSH ULTRA-MATTE HIGH-RELIEF LOOPED TERRYCLOTH RING TOWEL
    mi_towel_s2 = pbr_mi(
        "MI_Skin2_Towel", tint=(0.78, 0.74, 0.67),
        bc_t=tex["Towel_BC"], n_t=tex["Towel_N"], r_t=tex["Towel_R"], ao_t=tex["Towel_AO"], dn_t=tex["Fabric19_N"],
        rmin=0.96, rmax=1.00, spec=0.002, ns=2.20, dns=3.20, tile=2.40, ao_s=1.00, rim=0.008, rim_exp=3.4, rim_col=(0.90, 0.86, 0.78),
    )
    # V41 SOFT WOVEN OFF-WHITE COTTON GAUZE HAND WRAPS (soft fabric folds -> zero harsh dark-grooved straps!)
    mi_wraps_s3 = pbr_mi(
        "MI_Skin3_HandWraps", tint=(0.86, 0.825, 0.765),
        bc_t=tex["Wraps_BC"], n_t=tex["Wraps_N"], r_t=tex["Wraps_R"], dn_t=tex["Fabric30_N"],
        rmin=0.90, rmax=0.98, spec=0.012, ns=1.75, dns=2.45, tile=2.20, rim=0.012,
    )

    def _ped_pair(pfx, rim_tint, top_tint):
        # Crisp fine-grained machined museum dark slate with matched top-deck & vertical-rim stone micro-bump!
        p_rim = pbr_mi(
            f"MI_{pfx}_PedestalRim", tint=rim_tint, tex_blend=0.82, desat=0.92,
            bc_t=tex["Rock58_BC"], n_t=tex["Rock58_N"], r_t=tex["Rock58_R"], ao_t=tex["Rock58_AO"], dn_t=tex["Rock58_N"],
            rmin=0.74, rmax=0.92, spec=0.16, ns=0.26, dns=0.18, tile=1.2, ao_s=0.38,
            rim=0.032, rim_col=(0.76, 0.78, 0.84), hit_w=0.0, diss_w=0.0, ped_scorch_w=0.35, shadow_lift=0.008,
        )
        p_top = pbr_mi(
            f"MI_{pfx}_PedestalTop", tint=top_tint, tex_blend=0.78, desat=0.94,
            bc_t=tex["Rock58_BC"], n_t=tex["Rock58_N"], r_t=tex["Rock58_R"], ao_t=tex["Rock58_AO"], dn_t=tex["Rock58_N"],
            rmin=0.64, rmax=0.84, spec=0.22, ns=0.24, dns=0.20, tile=1.3, ao_s=0.34,
            rim=0.022, hit_w=0.0, diss_w=0.0, ped_scorch_w=1.0, shadow_lift=0.012,
        )
        return [p_rim, p_top]

    def _gear_set(
        pfx, show_hands,
        trunks_tint, trunks_desat, trunks_lift, stripe_col, stripe_met,
        glove_tint, glove_desat, piping_col, piping_met,
        boot_tint, boot_desat, boot_lift, lace_col, eyelet_col, sole_col,
        ped_pair,
        trunks_rmin=0.30, trunks_rmax=0.52, trunks_spec=0.40, trunks_rim=0.052, glove_met=0.0,
    ):
        # V32 MIP-UNBLURRED WOVEN BOXING SATIN (UVTile=6 x tile=0.85 = 5.1x -> real satin twill micro-weave!)
        mi_tr_main = pbr_mi(
            f"MI_{pfx}_Trunks", tint=trunks_tint, desat=trunks_desat,
            bc_t=tex["Trunks_BC"], n_t=tex["Trunks_N"], r_t=tex["Trunks_R"], ao_t=tex["Trunks_AO"], dn_t=tex["Fabric61_N"],
            rmin=trunks_rmin, rmax=trunks_rmax, spec=trunks_spec, ns=1.55, dns=0.72, tile=0.85, ao_s=0.66,
            rim=trunks_rim, rim_exp=3.0, rim_col=(0.94, 0.92, 0.88), shadow_lift=trunks_lift, hit_w=0.86,
        )
        mi_tr_str = pbr_mi(
            f"MI_{pfx}_TrunksStripe", tint=stripe_col, tex_blend=0.0,
            n_t=tex["Trunks_N"], r_t=tex["Trunks_R"], ao_t=tex["Trunks_AO"], dn_t=tex["Fabric61_N"],
            rmin=0.16 if stripe_met > 0.2 else 0.48, rmax=0.30 if stripe_met > 0.2 else 0.68,
            met=stripe_met, spec=0.88 if stripe_met > 0.2 else 0.18, ns=1.05, dns=0.62, tile=0.85, ao_s=0.55,
            rim=0.120 if stripe_met > 0.2 else 0.014, rim_exp=3.0, rim_col=(1.00, 0.88, 0.52) if stripe_met > 0.2 else (0.64, 0.66, 0.70), shadow_lift=0.002,
            hit_w=0.45 if stripe_met > 0.2 else 0.16,
        )
        # V32 MIP-UNBLURRED PEBBLED EVERLAST LEATHER GLOVES (UVTile=6 x tile=0.75 = 4.5x -> razor-crisp leather pebble grain, ZERO smooth vinyl!)
        mi_gl_l = pbr_mi(
            f"MI_{pfx}_GloveLeather", tint=glove_tint, desat=glove_desat,
            bc_t=tex["Gloves_BC"], n_t=tex["Gloves_N"], r_t=tex["Gloves_R"], ao_t=tex["Gloves_AO"], dn_t=tex["Leather26_N"],
            rmin=0.34 if glove_met > 0.35 else 0.38, rmax=0.56 if glove_met > 0.35 else 0.68, met=glove_met,
            spec=0.68 if glove_met > 0.35 else 0.32, ns=1.60, dns=1.35, tile=0.75, ao_s=0.72 if glove_met > 0.35 else 0.68,
            rim=0.085 if glove_met > 0.35 else 0.028, rim_exp=3.0, rim_col=(1.00, 0.84, 0.42) if glove_met > 0.35 else (0.86, 0.60, 0.50),
            shadow_lift=0.012 if glove_met > 0.35 else 0.0, hit_w=0.92,
        )
        mi_gl_p = pbr_mi(
            f"MI_{pfx}_GlovePiping", tint=piping_col, tex_blend=0.0,
            ao_t=tex["Gloves_AO"], dn_t=tex["Leather30_N"], rmin=0.22 if piping_met > 0.2 else 0.62, rmax=0.36 if piping_met > 0.2 else 0.82,
            met=piping_met, spec=0.78 if piping_met > 0.2 else 0.18, ns=0.0, dns=1.10, tile=0.80, ao_s=0.88, rim=0.036 if piping_met > 0.2 else 0.008, hit_w=0.75,
        )
        mi_ey = pbr_mi(
            f"MI_{pfx}_MetalEyelets", tint=eyelet_col, tex_blend=0.0,
            rmin=0.18, rmax=0.26, met=0.95, spec=0.80, ns=0.0, dns=0.0, rim=0.02, hit_w=0.60,
        )
        # V32 MIP-UNBLURRED CALFSKIN LEATHER BOOTS (UVTile=6 x tile=0.70 = 4.2x -> tactile calfskin leather grain + crisp panel seams!)
        is_blk_boot = boot_tint[0] < 0.12 and boot_desat > 0.70
        is_blu_boot = boot_tint[2] > 0.14 and boot_tint[0] < 0.08
        mi_bt_l = pbr_mi(
            f"MI_{pfx}_BootLeather", tint=boot_tint, desat=boot_desat,
            bc_t=tex["Boots_BC"], n_t=tex["Boots_N"], r_t=tex["Boots_R"], ao_t=tex["Boots_AO"], dn_t=tex["Leather30_N"],
            rmin=0.66 if is_blu_boot else (0.32 if is_blk_boot else 0.36), rmax=0.86 if is_blu_boot else (0.56 if is_blk_boot else 0.62), spec=0.14 if is_blu_boot else (0.40 if is_blk_boot else 0.34),
            ns=1.75, dns=1.22 if is_blu_boot else 1.15, tile=0.70, ao_s=0.84,
            rim=0.018 if is_blu_boot else (0.062 if is_blk_boot else 0.034), rim_exp=3.0 if is_blk_boot else 3.4,
            rim_col=(0.92, 0.78, 0.42) if is_blk_boot else ((0.76, 0.78, 0.84) if is_blu_boot else (0.90, 0.86, 0.82)), shadow_lift=boot_lift, hit_w=0.65,
        )
        mi_bt_ls = pbr_mi(
            f"MI_{pfx}_BootLacesSole", tint=lace_col, tex_blend=0.0,
            dn_t=tex["Fabric30_N"], rmin=0.58, rmax=0.78, spec=0.18, ns=0.0, dns=0.42, tile=2.2, hit_w=0.65,
        )
        mi_bt_sole = pbr_mi(
            f"MI_{pfx}_BootSole", tint=sole_col, tex_blend=0.0,
            dn_t=tex["Leather30_N"], rmin=0.72, rmax=0.88, spec=0.14, ns=0.0, dns=0.25, tile=3.0, hit_w=0.55,
        )
        return {
            "Body":      [mi_head, mi_body, mi_body if show_hands else mi_invis, mi_invis, mi_eye, mi_invis, mi_lash],
            "Hair":      [mi_hair_strands, mi_hair_cap, mi_hair_brows],
            "Trunks":    [mi_tr_main, mi_tr_str],
            "Gloves":    [mi_gl_l, mi_gl_p],
            "Boots":     [mi_bt_l, mi_bt_ls, mi_ey, mi_bt_sole],
            "Towel":     [mi_towel_s2],
            "HandWraps": [mi_wraps_s3],
            "Pedestal":  ped_pair,
        }

    # SKIN 1: Classic ("The Greatest — Classic Ring", luminous clean warm ivory #ECEAE4 silk satin -> ZERO muddy/sooty shadows & ZERO Marmoreal blowout!)
    ped_s1 = _ped_pair("Skin1", (0.26, 0.255, 0.255), (0.235, 0.232, 0.232))
    m1 = _gear_set(
        "Skin1", show_hands=False,
        trunks_tint=(0.42, 0.405, 0.374), trunks_desat=0.0, trunks_lift=0.0, stripe_col=(0.016, 0.016, 0.020), stripe_met=0.0,
        glove_tint=(0.28, 0.16, 0.16), glove_desat=0.0, piping_col=(0.44, 0.42, 0.39), piping_met=0.0,
        boot_tint=(0.52, 0.500, 0.460), boot_desat=0.0, boot_lift=0.0, lace_col=(0.80, 0.78, 0.74), eyelet_col=(0.14, 0.15, 0.17), sole_col=(0.56, 0.53, 0.48),
        ped_pair=ped_s1,
        trunks_rmin=0.30, trunks_rmax=0.56, trunks_spec=0.38, trunks_rim=0.042,
    )
    s1 = {"id": "classic", "hidden_parts": ["Towel", "HandWraps"], "hidden_props": [], "props": [], "materials": m1}

    # SKIN 2: Rumble in the Jungle — Championship Gold (deep jet-black satin with soft readable fold sheen -> neither flat black nor silver-grey!)
    ped_s2 = _ped_pair("Skin2", (0.25, 0.245, 0.245), (0.230, 0.228, 0.228))
    m2 = _gear_set(
        "Skin2", show_hands=False,
        trunks_tint=(0.022, 0.022, 0.026), trunks_desat=0.95, trunks_lift=0.004, stripe_col=(1.00, 0.85, 0.28), stripe_met=0.95,
        glove_tint=(1.22, 0.86, 0.30), glove_desat=0.96, piping_col=(0.04, 0.04, 0.05), piping_met=0.0,
        boot_tint=(0.040, 0.038, 0.042), boot_desat=0.88, boot_lift=0.008, lace_col=(1.00, 0.84, 0.28), eyelet_col=(1.00, 0.86, 0.28), sole_col=(0.145, 0.135, 0.115),
        ped_pair=ped_s2,
        trunks_rmin=0.46, trunks_rmax=0.72, trunks_spec=0.24, trunks_rim=0.040, glove_met=0.46,
    )
    s2 = {"id": "rumble_gold", "hidden_parts": ["HandWraps"], "hidden_props": [], "props": [], "materials": m2}

    # SKIN 3: 5th Street Gym — Sparring (Grounded vintage 1970s Everlast Boxing Navy satin harmonizing with Marmoreal dark palette!)
    ped_s3 = _ped_pair("Skin3", (0.26, 0.255, 0.255), (0.235, 0.232, 0.232))
    m3 = _gear_set(
        "Skin3", show_hands=True,
        trunks_tint=(0.024, 0.052, 0.140), trunks_desat=0.42, trunks_lift=0.004, stripe_col=(0.42, 0.026, 0.030), stripe_met=0.0,
        glove_tint=(0.16, 0.16, 0.18), glove_desat=0.88, piping_col=(0.82, 0.80, 0.76), piping_met=0.0,
        boot_tint=(0.024, 0.042, 0.110), boot_desat=0.44, boot_lift=0.008, lace_col=(0.88, 0.86, 0.82), eyelet_col=(0.76, 0.78, 0.82), sole_col=(0.065, 0.070, 0.095),
        ped_pair=ped_s3,
        trunks_rmin=0.42, trunks_rmax=0.68, trunks_spec=0.24, trunks_rim=0.024,
    )
    s3 = {"id": "gym_5th_street", "hidden_parts": ["Gloves", "Towel"], "hidden_props": [], "props": [], "materials": m3}

    return s1, s2, s3, ped_s1


def main():
    t0 = time.time()
    tex = import_all_textures()
    sk_meshes, sm_meshes, anims = import_all_meshes_and_anims()

    fwd_yaw, sock_rep = mcu.install_real_skeletal_mesh_sockets(
        sk_meshes["Body"],
        sm_meshes,
        FBX_DIR / "sockets_ue5.json",
        compass_prop_name=None,
    )
    max_err_cm = max(v["readback_error_cm"] for v in sock_rep.values())
    mcu.log(TAG, f"Sockets installed ({len(sock_rep)}): max_readback_error_cm={max_err_cm} fwd_yaw={fwd_yaw:.2f} detail={sock_rep}")
    if max_err_cm > 0.05:
        raise RuntimeError(f"Socket readback error too high: {max_err_cm} cm (> 0.05 cm)")

    master_pbr, master_skin = build_ali_pbr_master(UE_MATS, tex)
    s1, s2, s3, ped_mats_s1 = build_skins(master_pbr, master_skin, tex)
    mi_ped = ped_mats_s1[0]

    # Bind default Skin 1 (Classic) MIs onto base .uasset meshes
    for key, sk in sk_meshes.items():
        if key in s1["materials"]:
            mcu.bind_base_mesh_materials(sk, s1["materials"][key])
    mcu.bind_base_mesh_materials(sm_meshes["SM_MuhammadAli_Pedestal"], ped_mats_s1)

    # Attach real US08ContactAnimNotify strictly at frame 7 (0.2917s) on Anim_MuhammadAli_LungeAttack!
    contact_notifies = mcu.attach_s08_contact_notify(anims["Anim_MuhammadAli_LungeAttack"], frame=7, fps=24.0)

    # Create isolated showcase level with strict world-name safety guard
    level_sub = u.get_editor_subsystem(u.LevelEditorSubsystem)
    if EAL.does_asset_exist(UE_LEVEL):
        EAL.delete_asset(UE_LEVEL)
    level_sub.new_level(UE_LEVEL)
    world = u.EditorLevelLibrary.get_editor_world()
    if "L_MuhammadAliModularShowcase" not in str(world.get_name()):
        raise RuntimeError(f"SAFETY ABORT: wrong world '{world.get_name()}'!")

    mcu.setup_clean_studio_v2(UE_MATS)

    studio_rim = u.EditorLevelLibrary.spawn_actor_from_class(
        u.DirectionalLight, u.Vector(-300, 0, 320), u.Rotator(pitch=-18.0, yaw=158.0, roll=0.0)
    )
    studio_rim.set_actor_label("Studio_CoolBackRim")
    studio_rim.light_component.set_editor_property("intensity", 1.75)
    studio_rim.light_component.set_editor_property("light_color", u.Color(r=224, g=236, b=255, a=255))
    studio_rim.light_component.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
    studio_rim.light_component.set_editor_property("cast_shadows", False)

    # Neutral dark charcoal studio backdrop matching sheet-muhammad-ali.png (#262626)
    mi_bg = mcu.make_mi(
        UE_MIS, "MI_Ali_StudioBackdrop", u.load_asset(f"{UE_MATS}/M_Studio_Backdrop"),
        vectors={"BgColor": (0.105, 0.108, 0.114, 1.0)},
        scalars={"Rough": 0.96, "Spec": 0.02},
    )
    mi_fl = mcu.make_mi(
        UE_MIS, "MI_Ali_StudioFloor", u.load_asset(f"{UE_MATS}/M_Studio_Backdrop"),
        vectors={"BgColor": (0.125, 0.130, 0.138, 1.0)},
        scalars={"Rough": 0.94, "Spec": 0.02},
    )
    for a in u.EditorLevelLibrary.get_all_level_actors():
        if a.get_actor_label() == "Studio_Backdrop":
            a.set_actor_location(u.Vector(-520, 0, 300), False, False)
            a.set_actor_scale3d(u.Vector(0.5, 160.0, 36.0))
            a.static_mesh_component.set_material(0, mi_bg)
        elif a.get_actor_label() == "Studio_Floor":
            # Cube.Cube is 100cm tall -> scale_z=0.5 makes half-height=25.0cm, so loc.z=-25.0 puts TOP surface strictly at Z=0.00cm (pedestals 100% visible!)
            a.set_actor_location(u.Vector(0, 0, -25.0), False, False)
            a.set_actor_scale3d(u.Vector(40.0, 160.0, 0.5))
            a.static_mesh_component.set_material(0, mi_fl)

    parts_sk = {k: v for k, v in sk_meshes.items() if k != "Body"}
    ped_sm = sm_meshes["SM_MuhammadAli_Pedestal"]

    # Group A: V39 4-view turnaround (Front, Right Side, Back, 3/4 Hero — full coverage including 3/4 silhouette!)
    _, grp_t0 = mcu.spawn_modular_character("Turn_Front", u.Vector(0,  225, 0), u.Rotator(pitch=0.0, yaw=   0.0, roll=0.0), sk_meshes["Body"], parts_sk, sm_meshes, s1, anims["Anim_MuhammadAli_Idle"], 0.625, ped_sm, mi_ped)
    _, grp_t1 = mcu.spawn_modular_character("Turn_SideL", u.Vector(0,   75, 0), u.Rotator(pitch=0.0, yaw= -90.0, roll=0.0), sk_meshes["Body"], parts_sk, sm_meshes, s1, anims["Anim_MuhammadAli_Idle"], 0.625, ped_sm, mi_ped)
    _, grp_t2 = mcu.spawn_modular_character("Turn_Back",  u.Vector(0,  -75, 0), u.Rotator(pitch=0.0, yaw= 180.0, roll=0.0), sk_meshes["Body"], parts_sk, sm_meshes, s1, anims["Anim_MuhammadAli_Idle"], 0.625, ped_sm, mi_ped)
    _, grp_t3 = mcu.spawn_modular_character("Turn_3Q",    u.Vector(0, -225, 0), u.Rotator(pitch=0.0, yaw= -42.0, roll=0.0), sk_meshes["Body"], parts_sk, sm_meshes, s1, anims["Anim_MuhammadAli_Idle"], 0.625, ped_sm, mi_ped)

    # V39 2x2 MACRO SHOWCASE QUAD FOR 02_closeup_head_hands.png (Front Head, 3/4 Head, 5-Finger Wrapped Hands, Gloved Fists!)
    a_solo, grp_solo = mcu.spawn_modular_character("Solo_Closeup", u.Vector(0, 0, 0), u.Rotator(pitch=0.0, yaw=-5.0, roll=0.0), sk_meshes["Body"], parts_sk, sm_meshes, s1, anims["Anim_MuhammadAli_Idle"], 0.625, ped_sm, mi_ped)
    a_solo3q, grp_solo3q = mcu.spawn_modular_character("Solo_Closeup3Q", u.Vector(0, 0, 0), u.Rotator(pitch=0.0, yaw=-36.0, roll=0.0), sk_meshes["Body"], parts_sk, sm_meshes, s1, anims["Anim_MuhammadAli_Idle"], 0.625, ped_sm, mi_ped)
    a_wraps, grp_wraps = mcu.spawn_modular_character("Solo_Wraps", u.Vector(0, 0, 0), u.Rotator(pitch=0.0, yaw=4.0, roll=0.0), sk_meshes["Body"], parts_sk, sm_meshes, s3, anims["Anim_MuhammadAli_Idle"], 0.625, ped_sm, s3["materials"]["Pedestal"][0])
    _apply_ped_mats(grp_solo3q, s1["materials"]["Pedestal"])
    _apply_ped_mats(grp_wraps, s3["materials"]["Pedestal"])

    # Group B: All 7 combat animations strip (jaw skeletal bone drives open-mouth Victory/HitReact cleanly -> ZERO double-stacked jawOpen morph distortion!)
    anim_strip_specs = [
        ("Anim_Idle",     570,   0.0, "Anim_MuhammadAli_Idle",         0.625,  {}),
        ("Anim_Walk",     380,  44.0, "Anim_MuhammadAli_WalkCycle",    0.25,   {"browDownLeft": 0.25, "browDownRight": 0.25}),
        ("Anim_Lunge",    190,  64.0, "Anim_MuhammadAli_LungeAttack",  0.2917, {"browDownLeft": 0.80, "browDownRight": 0.80, "eyeSquintLeft": 0.55, "eyeSquintRight": 0.55}),
        ("Anim_Hit",        0,  34.0, "Anim_MuhammadAli_HitReact",     0.4167, {"eyeBlinkLeft": 0.88, "eyeBlinkRight": 0.88, "eyeSquintLeft": 0.82, "eyeSquintRight": 0.82, "browDownLeft": 0.90, "browDownRight": 0.90, "mouthFrownLeft": 0.35, "mouthFrownRight": 0.35}),
        ("Anim_Block",   -190,  18.0, "Anim_MuhammadAli_DefenseBlock", 0.50,   {"browDownLeft": 0.65, "browDownRight": 0.65, "eyeSquintLeft": 0.42, "eyeSquintRight": 0.42}),
        ("Anim_Death",   -380,  58.0, "Anim_MuhammadAli_DeathSettle",  1.1667, {"eyeBlinkLeft": 0.90, "eyeBlinkRight": 0.90, "eyeSquintLeft": 0.75, "eyeSquintRight": 0.75, "browDownLeft": 0.85, "browDownRight": 0.85, "mouthFrownLeft": 0.38, "mouthFrownRight": 0.38}),
        ("Anim_Victory", -570,  -8.0, "Anim_MuhammadAli_Victory",      1.00,   {"mouthSmileLeft": 0.42, "mouthSmileRight": 0.42, "browInnerUp": 0.25, "browOuterUpLeft": 0.35, "browOuterUpRight": 0.35, "eyeSquintLeft": 0.32, "eyeSquintRight": 0.32}),
    ]
    grp_anims = []
    for lbl, y_pos, yaw_d, anm_k, t_s, morphs in anim_strip_specs:
        a_b, g_a = mcu.spawn_modular_character(lbl, u.Vector(0, y_pos, 0), u.Rotator(pitch=0.0, yaw=yaw_d, roll=0.0), sk_meshes["Body"], parts_sk, sm_meshes, s1, anims[anm_k], t_s, ped_sm, mi_ped)
        if morphs and a_b is not None:
            for mn, mv in morphs.items():
                a_b.set_morph_target(u.Name(mn), float(mv), False)
            if hasattr(a_b, "refresh_bone_transforms"):
                a_b.refresh_bone_transforms()
        grp_anims.extend(g_a)

    for elbl, eloc, etgt, einten, ecol, esz in (
        # Sculptural Rembrandt 3/4 face key + compact pinpoint eye catchlight (kills lower-lid white pixel aliasing!)
        ("Studio_FaceBounce",    u.Vector(175, -175, 225), u.Vector(0,    0, 174),  15.5, u.Color(r=255, g=242, b=224, a=255),   70.0),
        ("Studio_EyeCatchlight", u.Vector(142,  -22, 186), u.Vector(0,    0, 178),   3.5, u.Color(r=255, g=252, b=248, a=255),    3.5),
        ("Studio_LeftEdgeKey",   u.Vector(340,  570, 235), u.Vector(0,  540, 115),  44.0, u.Color(r=255, g=246, b=236, a=255),  320.0),
        ("Studio_RightEdgeKey",  u.Vector(340, -570, 235), u.Vector(0, -540, 115),  48.0, u.Color(r=255, g=246, b=236, a=255),  320.0),
        ("Studio_StripFloorFill",u.Vector(1480,   0, 380), u.Vector(0,    0,  40), 180.0, u.Color(r=246, g=248, b=255, a=255), 1400.0),
        ("Studio_OverheadFloor", u.Vector(720,    0, 560), u.Vector(720,  0,   0), 240.0, u.Color(r=240, g=244, b=252, a=255), 1800.0),
        ("Studio_RimFarL",       u.Vector(-240, 600, 250), u.Vector(0,  570, 140),  42.0, u.Color(r=225, g=238, b=255, a=255),  240.0),
        ("Studio_RimFarR",       u.Vector(-240,-600, 250), u.Vector(0, -570, 140),  42.0, u.Color(r=225, g=238, b=255, a=255),  240.0),
    ):
        rl = u.EditorLevelLibrary.spawn_actor_from_class(u.RectLight, eloc, u.MathLibrary.find_look_at_rotation(eloc, etgt))
        rl.set_actor_label(elbl)
        rl.light_component.set_editor_property("intensity_units", u.LightUnits.CANDELAS)
        rl.light_component.set_editor_property("intensity", einten)
        rl.light_component.set_editor_property("light_color", ecol)
        rl.light_component.set_editor_property("source_width", esz)
        rl.light_component.set_editor_property("source_height", esz)
        rl.light_component.set_editor_property("attenuation_radius", 2400.0)
        rl.light_component.set_editor_property("cast_shadows", False)
        # V27 ZERO-WHITE-EYE-REFLECTION GUARD: Prevent huge 320-1800cm studio fill panels from mirroring across eyeballs!
        if elbl in ("Studio_LeftEdgeKey", "Studio_RightEdgeKey", "Studio_StripFloorFill", "Studio_OverheadFloor"):
            rl.light_component.set_editor_property("specular_scale", 0.14)

    # Group C: V34 TIGHTLY FRAMED 6-Figure 3-Skin Lineup (packed compactly to fill 75% vertical frame with ZERO edge crop!)
    _, grp_s1  = mcu.spawn_modular_character("Skin1_ClassicFront", u.Vector(0,  295, 0), u.Rotator(pitch=0.0, yaw= -12.0, roll=0.0), sk_meshes["Body"], parts_sk, sm_meshes, s1, anims["Anim_MuhammadAli_Idle"], 0.625, ped_sm, s1["materials"]["Pedestal"][0])
    _, grp_s1b = mcu.spawn_modular_character("Skin1_ClassicBack",  u.Vector(0,  177, 0), u.Rotator(pitch=0.0, yaw= 180.0, roll=0.0), sk_meshes["Body"], parts_sk, sm_meshes, s1, anims["Anim_MuhammadAli_Idle"], 0.625, ped_sm, s1["materials"]["Pedestal"][0])
    _, grp_s2  = mcu.spawn_modular_character("Skin2_RumbleFront",  u.Vector(0,   59, 0), u.Rotator(pitch=0.0, yaw=  -8.0, roll=0.0), sk_meshes["Body"], parts_sk, sm_meshes, s2, anims["Anim_MuhammadAli_Idle"], 0.625, ped_sm, s2["materials"]["Pedestal"][0])
    _, grp_s2b = mcu.spawn_modular_character("Skin2_RumbleBack",   u.Vector(0,  -59, 0), u.Rotator(pitch=0.0, yaw= 180.0, roll=0.0), sk_meshes["Body"], parts_sk, sm_meshes, s2, anims["Anim_MuhammadAli_Idle"], 0.625, ped_sm, s2["materials"]["Pedestal"][0])
    _, grp_s3  = mcu.spawn_modular_character("Skin3_GymFront",     u.Vector(0, -177, 0), u.Rotator(pitch=0.0, yaw=  12.0, roll=0.0), sk_meshes["Body"], parts_sk, sm_meshes, s3, anims["Anim_MuhammadAli_Idle"], 0.625, ped_sm, s3["materials"]["Pedestal"][0])
    _, grp_s3b = mcu.spawn_modular_character("Skin3_GymBack",      u.Vector(0, -295, 0), u.Rotator(pitch=0.0, yaw=-168.0, roll=0.0), sk_meshes["Body"], parts_sk, sm_meshes, s3, anims["Anim_MuhammadAli_Idle"], 0.625, ped_sm, s3["materials"]["Pedestal"][0])
    for grp_s, sk_cfg in ((grp_s1, s1), (grp_s1b, s1), (grp_s2, s2), (grp_s2b, s2), (grp_s3, s3), (grp_s3b, s3)):
        _apply_ped_mats(grp_s, sk_cfg["materials"]["Pedestal"])

    # Group D: Combat VFX trio — Frame-7 Right Cross Lunge (WITH stylized boxing impact VFX!), CPD 12 Fresnel HitTint, CPD 13/14 Turbulent AshDissolve!
    a_vfx_lg, grp_v_lg = mcu.spawn_modular_character("VFX_LungeF7",  u.Vector(0,  185, 0), u.Rotator(pitch=0.0, yaw= 64.0, roll=0.0), sk_meshes["Body"], parts_sk, sm_meshes, s1, anims["Anim_MuhammadAli_LungeAttack"], 0.2917, ped_sm, mi_ped)
    a_vfx_ht, grp_v_ht = mcu.spawn_modular_character("VFX_HitTint",  u.Vector(0,    0, 0), u.Rotator(pitch=0.0, yaw=  0.0, roll=0.0), sk_meshes["Body"], parts_sk, sm_meshes, s1, anims["Anim_MuhammadAli_Idle"],        0.625,  ped_sm, mi_ped)
    _, grp_v_ds = mcu.spawn_modular_character("VFX_Dissolve", u.Vector(0, -210, 0), u.Rotator(pitch=0.0, yaw=  0.0, roll=0.0), sk_meshes["Body"], parts_sk, sm_meshes, s1, anims["Anim_MuhammadAli_Idle"],        0.625,  ped_sm, mi_ped)
    for mn, mv in (("browDownLeft", 0.85), ("browDownRight", 0.85), ("eyeSquintLeft", 0.55), ("eyeSquintRight", 0.55)):
        a_vfx_lg.set_morph_target(u.Name(mn), mv, False)
    for mn, mv in (("browDownLeft", 0.65), ("browDownRight", 0.65), ("mouthFrownLeft", 0.30), ("mouthFrownRight", 0.30)):
        a_vfx_ht.set_morph_target(u.Name(mn), mv, False)
    for g_cl in (grp_t0, grp_t1, grp_t2, grp_t3, grp_solo, grp_anims, grp_v_lg, grp_v_ht, grp_v_ds):
        _apply_ped_mats(g_cl, s1["materials"]["Pedestal"])

    set_cpd_on_group(grp_v_ht, hit_tint=1.0, dissolve=0.0,  dissolve_style=0.0)
    # V25 STRICTLY MONOTONIC BOTTOM-UP ASH DISSOLVE @ 0.25 (consumes BOTH boots cleanly -> ZERO detached boot-toe islands, unified blazing ember frontier!)
    set_cpd_on_group(grp_v_ds, hit_tint=0.0, dissolve=0.25, dissolve_style=1.0)
    # V39 REFINED SCATTERED EMBER BOUNCE LIGHTS (tighter softer bounce + 18 glowing ember cinder coals on stone plinth -> kills uniform circular glow blobs!)
    for bl_tag, dy_b in (("L", +21.0), ("R", -21.0)):
        emb_pt = u.EditorLevelLibrary.spawn_actor_from_class(u.PointLight, u.Vector(3.0, -210.0 + dy_b, 23.0), u.Rotator(0.0, 0.0, 0.0))
        emb_pt.set_actor_label(f"VFX_Dissolve_EmberBounceLight_{bl_tag}")
        emb_pt.light_component.set_editor_property("intensity_units", u.LightUnits.CANDELAS)
        emb_pt.light_component.set_editor_property("intensity", 3.6)
        emb_pt.light_component.set_editor_property("light_color", u.Color(r=255, g=92, b=16, a=255))
        emb_pt.light_component.set_editor_property("attenuation_radius", 24.0)
        emb_pt.light_component.set_editor_property("cast_shadows", False)
        grp_v_ds.append(emb_pt)

    # V16 ORGANIC WAVY-FEATHERED 3D VOLUMETRIC SHOCKWAVE SHELL (ZERO hard straight vertical cutoff edge -> feathers smoothly into kinetic wind streamers!)
    m_cone_vfx = mcu.begin_mat(UE_MATS, "M_MuhammadAli_ImpactConeVFX", two_sided=True, blend_mode=u.BlendMode.BLEND_TRANSLUCENT, shading_model=u.MaterialShadingModel.MSM_UNLIT)
    gcv = mcu.MatGraph(m_cone_vfx)
    uv_cv = gcv.uv(0, -420, 0)
    c_cv = gcv.custom(
        "VolumetricShockDome", u.CustomMaterialOutputType.CMOT_FLOAT3, ("UV",),
        """
        float3 N = normalize(Parameters.WorldNormal);
        float3 V = normalize(Parameters.CameraVector);
        float ndv = abs(dot(N, V));
        float fres = pow(1.0 - ndv, 2.0) * smoothstep(0.08, 0.36, ndv);
        float u = UV.x;
        // CRITICAL V16b UE5 FBX UV.y FLIP FIX: In Blender t=0 is front apex & t=1 is trailing skirt; UE5 FBX flips V -> v = 1.0 - UV.y!
        float v = 1.0 - UV.y;
        // Organic varying-length directional airflow streamers + soft grazing-edge feather (ZERO hard geometric shell silhouette!)
        float streaks = pow(saturate(0.5 + 0.5 * sin(u * 44.0 + v * 12.0)), 2.2) * (0.50 + 0.50 * sin(u * 19.0 - v * 7.0));
        float macroWave = 0.5 + 0.5 * sin(u * 12.566 + 1.2 * sin(u * 25.132));
        float trailEnd = 0.42 + 0.28 * streaks + 0.12 * macroWave;
        float env = smoothstep(0.11, 0.30, v) * (1.0 - smoothstep(trailEnd * 0.40, trailEnd, v));
        float crest = exp(-pow((v - 0.22) / 0.052, 2.0));
        float ring2 = exp(-pow((v - 0.38) / 0.052, 2.0)) * 0.34;
        float3 col = lerp(float3(2.85, 0.72, 0.12), float3(7.40, 5.10, 2.15), saturate(crest * 0.90 + fres * 0.45));
        OutAlpha = saturate((fres * 0.42 + (crest + ring2) * 0.50 + streaks * 0.34 * fres) * pow(env, 1.30) * 0.62 * smoothstep(0.05, 0.28, ndv));
        return col * (0.85 + 0.65 * streaks);
        """,
        -120, 0,
        add_outputs=[("OutAlpha", u.CustomMaterialOutputType.CMOT_FLOAT1)],
    )
    gcv.conn(uv_cv, "", c_cv, "UV")
    gcv.prop(c_cv, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    gcv.prop(c_cv, "OutAlpha", u.MaterialProperty.MP_OPACITY)
    u.MaterialEditingLibrary.recompile_material(m_cone_vfx)
    mcu.save_asset(m_cone_vfx)

    # V15c SLEEK AIRY 3D VOLUMETRIC MOTION WAKE (translucent kinetic speed-streaks, ZERO solid orange tube!)
    m_smear_vfx = mcu.begin_mat(UE_MATS, "M_MuhammadAli_PunchSmearVFX", two_sided=True, blend_mode=u.BlendMode.BLEND_TRANSLUCENT, shading_model=u.MaterialShadingModel.MSM_UNLIT)
    gsv = mcu.MatGraph(m_smear_vfx)
    uv_sv = gsv.uv(0, -420, 0)
    c_sv = gsv.custom(
        "VolumetricPunchWake", u.CustomMaterialOutputType.CMOT_FLOAT3, ("UV",),
        """
        float3 N = normalize(Parameters.WorldNormal);
        float3 V = normalize(Parameters.CameraVector);
        float ndv = abs(dot(N, V));
        float rimSoft = pow(saturate(ndv), 0.75) * (0.35 + 0.65 * pow(1.0 - ndv, 1.65));
        float u = UV.x;
        float v = 1.0 - UV.y;
        float axial = smoothstep(0.05, 0.22, v) * (1.0 - smoothstep(0.32, 0.72, v));
        float streaks = 0.20 + 0.80 * pow(saturate(0.5 + 0.5 * sin(u * 36.0 + v * 7.0)), 2.5);
        float3 col = lerp(float3(1.65, 0.32, 0.06), float3(3.60, 2.25, 0.72), 1.0 - v);
        OutAlpha = saturate(axial * rimSoft * streaks * 0.44);
        return col * streaks;
        """,
        -120, 0,
        add_outputs=[("OutAlpha", u.CustomMaterialOutputType.CMOT_FLOAT1)],
    )
    gsv.conn(uv_sv, "", c_sv, "UV")
    gsv.prop(c_sv, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    gsv.prop(c_sv, "OutAlpha", u.MaterialProperty.MP_OPACITY)
    u.MaterialEditingLibrary.recompile_material(m_smear_vfx)
    mcu.save_asset(m_smear_vfx)

    m_dust_vfx = mcu.begin_mat(UE_MATS, "M_MuhammadAli_ChalkDustVFX", two_sided=True, blend_mode=u.BlendMode.BLEND_TRANSLUCENT, shading_model=u.MaterialShadingModel.MSM_UNLIT)
    gdv = mcu.MatGraph(m_dust_vfx)
    uv_dv = gdv.uv(0, -420, 0)
    c_dv = gdv.custom(
        "ChalkDustPuff", u.CustomMaterialOutputType.CMOT_FLOAT1, ("UV",),
        """
        float2 p = (UV - float2(0.5, 0.5)) * 2.0;
        float d = length(p);
        float ang = atan2(p.y, p.x);
        float wisp = 0.72 + 0.28 * sin(ang * 5.0 + d * 4.5);
        return saturate(pow(1.0 - smoothstep(0.05, 0.92, d * wisp), 1.8) * 0.62);
        """,
        -120, 0,
    )
    gdv.conn(uv_dv, "", c_dv, "UV")
    gdv.prop(gdv.vector("DustCol", (0.94, 0.91, 0.86, 1.0), -120, -140), "RGB", u.MaterialProperty.MP_EMISSIVE_COLOR)
    gdv.prop(c_dv, "", u.MaterialProperty.MP_OPACITY)
    u.MaterialEditingLibrary.recompile_material(m_dust_vfx)
    mcu.save_asset(m_dust_vfx)

    plane_sp = u.load_asset("/Engine/BasicShapes/Plane.Plane")
    sphere_sp = u.load_asset("/Engine/BasicShapes/Sphere.Sphere")
    dome_sm = sm_meshes.get("SM_Ali_PunchShockDome") or u.load_asset("/Engine/BasicShapes/Sphere.Sphere")
    wake_sm = sm_meshes.get("SM_Ali_PunchArcWake") or u.load_asset("/Engine/BasicShapes/Cylinder.Cylinder")

    # Spawn 100% VOLUMETRIC 3D punch impact VFX anchored cleanly to VFX_LungeF7's extended right-glove socket (hand.R)!
    p_hand_r = a_vfx_lg.get_socket_location(u.Name("hand.R"))
    p_sh_r = a_vfx_lg.get_socket_location(u.Name("upperarm_r"))
    punch_dir = (p_hand_r - p_sh_r)
    if punch_dir.length() < 1.0:
        punch_dir = u.Vector(0.44, 0.90, 0.0)
    punch_dir = punch_dir.normal()
    p_impact = p_hand_r + punch_dir * 3.0
    smear_rot = u.MathLibrary.find_look_at_rotation(p_sh_r, p_hand_r)

    # 1. Outer smooth curved 3D aerodynamic pressure dome wrapping softly around the striking right fist!
    a_dome1 = u.EditorLevelLibrary.spawn_actor_from_class(
        u.StaticMeshActor,
        p_impact - punch_dir * 4.0,
        u.Rotator(pitch=smear_rot.pitch - 90.0, yaw=smear_rot.yaw, roll=0.0),
    )
    a_dome1.set_actor_label("VFX_Lunge_ShockDomeOuter")
    a_dome1.static_mesh_component.set_static_mesh(dome_sm)
    a_dome1.static_mesh_component.set_material(0, m_cone_vfx)
    a_dome1.static_mesh_component.set_cast_shadow(False)
    a_dome1.set_actor_scale3d(u.Vector(0.76, 0.76, 1.32))
    grp_v_lg.append(a_dome1)

    # 2. Inner nested luminous pressure wave crest right at the crimson knuckle face!
    a_dome2 = u.EditorLevelLibrary.spawn_actor_from_class(
        u.StaticMeshActor,
        p_impact + punch_dir * 3.0,
        u.Rotator(pitch=smear_rot.pitch - 90.0, yaw=smear_rot.yaw, roll=42.0),
    )
    a_dome2.set_actor_label("VFX_Lunge_ShockDomeInner")
    a_dome2.static_mesh_component.set_static_mesh(dome_sm)
    a_dome2.static_mesh_component.set_material(0, m_cone_vfx)
    a_dome2.static_mesh_component.set_cast_shadow(False)
    a_dome2.set_actor_scale3d(u.Vector(0.50, 0.50, 0.96))
    grp_v_lg.append(a_dome2)

    # 2b. V40 Directional trailing supersonic shock-cone layer along punch vector (ZERO round billboard circle!)
    a_dome3 = u.EditorLevelLibrary.spawn_actor_from_class(
        u.StaticMeshActor,
        p_impact - punch_dir * 10.0,
        u.Rotator(pitch=smear_rot.pitch - 90.0, yaw=smear_rot.yaw, roll=86.0),
    )
    a_dome3.set_actor_label("VFX_Lunge_ShockDomeBackRing")
    a_dome3.static_mesh_component.set_static_mesh(dome_sm)
    a_dome3.static_mesh_component.set_material(0, m_cone_vfx)
    a_dome3.static_mesh_component.set_cast_shadow(False)
    a_dome3.set_actor_scale3d(u.Vector(0.92, 0.92, 1.15))
    grp_v_lg.append(a_dome3)

    # 3. Sculpted 3D volumetric kinetic slipstream wake trailing smoothly along the right cross arc (ZERO flat X-cards!)
    a_wake = u.EditorLevelLibrary.spawn_actor_from_class(
        u.StaticMeshActor,
        p_hand_r - punch_dir * 4.0,
        u.Rotator(pitch=smear_rot.pitch - 90.0, yaw=smear_rot.yaw, roll=15.0),
    )
    a_wake.set_actor_label("VFX_Lunge_VolumetricWake")
    a_wake.static_mesh_component.set_static_mesh(wake_sm)
    a_wake.static_mesh_component.set_material(0, m_smear_vfx)
    a_wake.static_mesh_component.set_cast_shadow(False)
    a_wake.set_actor_scale3d(u.Vector(0.96, 0.96, 1.00))
    grp_v_lg.append(a_wake)

    # 4. Crisp visible canvas chalk-dust plume grounded STRICTLY INSIDE the upper plinth top (r <= 34cm from (0,185) -> ZERO overhang off back rim!)
    for di, (dx_d, dy_d, dz_d, sc_d, yw_d) in enumerate([
        (-10, 174, 22.8, 0.30,  10.0), (-15, 168, 24.4, 0.34,  28.0),
        (-18, 164, 25.6, 0.28, -16.0), (-12, 162, 23.6, 0.26,  42.0),
        (-20, 172, 23.2, 0.28, -32.0), ( -8, 168, 22.4, 0.24,   5.0),
    ]):
        a_du = u.EditorLevelLibrary.spawn_actor_from_class(
            u.StaticMeshActor, u.Vector(dx_d, dy_d, dz_d), u.Rotator(pitch=18.0 + 8.0 * (di % 3), yaw=yw_d, roll=12.0 * di)
        )
        a_du.set_actor_label(f"VFX_Lunge_Dust_{di}")
        a_du.static_mesh_component.set_static_mesh(plane_sp)
        a_du.static_mesh_component.set_material(0, m_dust_vfx)
        a_du.static_mesh_component.set_cast_shadow(False)
        a_du.set_actor_scale3d(u.Vector(sc_d, sc_d * 0.65, 1.0))
        grp_v_lg.append(a_du)

    # Crisp luminous velocity-aligned kinetic micro-sparks & bright rising dissolve embers (pops clearly even at 55-deg Marmoreal zoom!)
    m_spark = mcu.begin_mat(UE_MATS, "M_MuhammadAli_EmberSpark", two_sided=True, blend_mode=u.BlendMode.BLEND_OPAQUE, shading_model=u.MaterialShadingModel.MSM_UNLIT)
    gs = mcu.MatGraph(m_spark)
    gs.prop(gs.vector("EmberColor", (14.0, 5.20, 1.05, 1.0), -200, 0), "RGB", u.MaterialProperty.MP_EMISSIVE_COLOR)
    u.MaterialEditingLibrary.recompile_material(m_spark)
    mcu.save_asset(m_spark)

    # 5. 22 needle-thin velocity-aligned micro-sparks & impact droplets bursting along forward punch trajectory (ZERO oval rice-grains!)
    import math as _m
    for ki in range(22):
        ang_k = (2.0 * _m.pi * ki) / 22.0 + 0.17 * (ki % 3)
        rad_k = 10.0 + (ki % 4) * 7.0
        fwd_k = -6.0 + (ki % 5) * 5.2
        sp_loc = u.Vector(
            p_impact.x + punch_dir.x * fwd_k + _m.cos(ang_k) * 5.5,
            p_impact.y + punch_dir.y * fwd_k + _m.cos(ang_k) * rad_k,
            p_impact.z + _m.sin(ang_k) * rad_k,
        )
        v_dir = (sp_loc - (p_impact - punch_dir * 18.0)).normal()
        v_rot = u.MathLibrary.find_look_at_rotation(u.Vector(0, 0, 0), v_dir)
        a_ks = u.EditorLevelLibrary.spawn_actor_from_class(
            u.StaticMeshActor, sp_loc, v_rot
        )
        a_ks.set_actor_label(f"VFX_Lunge_Spark_{ki:02d}")
        a_ks.static_mesh_component.set_static_mesh(sphere_sp)
        a_ks.static_mesh_component.set_material(0, m_spark)
        a_ks.static_mesh_component.set_cast_shadow(False)
        thick_k = 0.0020 + 0.0012 * (ki % 3)
        len_k = 0.028 + 0.018 * (ki % 4)
        a_ks.set_actor_scale3d(u.Vector(len_k, thick_k, thick_k))
        grp_v_lg.append(a_ks)

    m_ash = mcu.begin_mat(UE_MATS, "M_MuhammadAli_AshFlake", two_sided=True, blend_mode=u.BlendMode.BLEND_OPAQUE, shading_model=u.MaterialShadingModel.MSM_DEFAULT_LIT)
    ga = mcu.MatGraph(m_ash)
    ga.prop(ga.vector("AshColor", (0.09, 0.085, 0.082, 1.0), -200, -40), "RGB", u.MaterialProperty.MP_BASE_COLOR)
    ga.prop(ga.scalar("Rough", 0.96, -200, 40), "", u.MaterialProperty.MP_ROUGHNESS)
    u.MaterialEditingLibrary.recompile_material(m_ash)
    mcu.save_asset(m_ash)

    m_smoke = mcu.begin_mat(UE_MATS, "M_MuhammadAli_AshSmokeVFX", two_sided=True, blend_mode=u.BlendMode.BLEND_TRANSLUCENT, shading_model=u.MaterialShadingModel.MSM_UNLIT)
    gsmk = mcu.MatGraph(m_smoke)
    uv_smk = gsmk.uv(0, -420, 0)
    c_smk = gsmk.custom(
        "AshSmokeWisp", u.CustomMaterialOutputType.CMOT_FLOAT1, ("UV",),
        """
        float2 p = (UV - float2(0.5, 0.5)) * 2.0;
        float d = length(p);
        float ang = atan2(p.y, p.x);
        float wisp = 0.72 + 0.28 * sin(ang * 4.0 + d * 5.2);
        return saturate(pow(1.0 - smoothstep(0.05, 0.92, d * wisp), 1.8) * 0.56);
        """,
        -120, 0,
    )
    gsmk.conn(uv_smk, "", c_smk, "UV")
    gsmk.prop(gsmk.vector("SmokeCol", (0.28, 0.255, 0.235, 1.0), -120, -140), "RGB", u.MaterialProperty.MP_EMISSIVE_COLOR)
    gsmk.prop(c_smk, "", u.MaterialProperty.MP_OPACITY)
    u.MaterialEditingLibrary.recompile_material(m_smoke)
    mcu.save_asset(m_smoke)

    # 36 bright rising vertical wispy ember streaks + 28 varied charred ash flakes + 10 rising charcoal smoke puffs!
    for si, (dx, dy, dz, tk, ln) in enumerate([
        ( 6, -24,   6, 0.0038, 0.048), (10, -20,  16, 0.0042, 0.058), ( 4, -28,  26, 0.0036, 0.052),
        (12, -18,  36, 0.0044, 0.064), ( 8, -26,  46, 0.0038, 0.054), (16, -22,  56, 0.0040, 0.062),
        ( 5, -16,  66, 0.0034, 0.048), (14, -28,  76, 0.0040, 0.056), (10, -22,  86, 0.0036, 0.060),
        (18, -18,  94, 0.0034, 0.050), ( 8, -26, 102, 0.0032, 0.052), (15, -20, 112, 0.0030, 0.044),
        ( 6,  24,   8, 0.0038, 0.048), (10,  20,  18, 0.0042, 0.058), ( 4,  28,  28, 0.0036, 0.052),
        (12,  18,  38, 0.0044, 0.064), ( 8,  26,  48, 0.0038, 0.054), (16,  22,  58, 0.0040, 0.062),
        ( 5,  16,  68, 0.0034, 0.048), (14,  28,  78, 0.0040, 0.056), (10,  22,  88, 0.0036, 0.060),
        (18,  18,  96, 0.0034, 0.050), ( 8,  26, 104, 0.0032, 0.052), (15,  20, 114, 0.0030, 0.044),
        ( 2, -10,  22, 0.0036, 0.046), ( 2,  10,  24, 0.0036, 0.046), (14, -12,  42, 0.0038, 0.054),
        (14,  12,  44, 0.0038, 0.054), ( 8,  -6,  62, 0.0034, 0.048), ( 8,   6,  64, 0.0034, 0.048),
        (16,  -8,  82, 0.0032, 0.046), (16,   8,  84, 0.0032, 0.046), (10, -32,  40, 0.0036, 0.052),
        (10,  32,  42, 0.0036, 0.052), (12, -30,  70, 0.0034, 0.048), (12,  30,  72, 0.0034, 0.048),
    ]):
        # Varied organic drifting upward & diagonal swirling embers + varied irregular glowing cinder specks (NOT uniform vertical needles!)
        p_ang = 24.0 * ((si % 5) - 2)
        r_ang = 22.0 * ((si % 4) - 1.5)
        sa = u.EditorLevelLibrary.spawn_actor_from_class(u.StaticMeshActor, u.Vector(dx, -210.0 + dy, dz + PEDESTAL_LIFT_CM), u.Rotator(pitch=p_ang, yaw=47 * si, roll=r_ang))
        sa.set_actor_label(f"VFX_Spark_{si:02d}")
        sa.static_mesh_component.set_static_mesh(sphere_sp)
        sa.static_mesh_component.set_material(0, m_spark)
        sa.static_mesh_component.set_cast_shadow(False)
        ln_v = ln * (0.45 if si % 3 == 0 else (0.78 if si % 2 == 0 else 1.05))
        tk_v = tk * (1.35 if si % 3 == 0 else 0.90)
        sa.set_actor_scale3d(u.Vector(tk_v, tk_v, ln_v))
        grp_v_ds.append(sa)
    for ai, (dx, dy, dz, sc) in enumerate([
        ( 8, -22,   8, 0.011), (14, -18,  20, 0.014), (10, -26,  34, 0.012), (16, -20,  48, 0.015),
        (12, -28,  60, 0.012), (18, -24,  74, 0.011), ( 8, -30,  86, 0.009), (16, -32,  98, 0.008),
        ( 8,  22,  10, 0.011), (14,  18,  22, 0.014), (10,  26,  36, 0.012), (16,  20,  50, 0.015),
        (12,  28,  62, 0.012), (18,  24,  76, 0.011), ( 8,  30,  88, 0.009), (16,  32, 100, 0.008),
        ( 6, -12,  14, 0.013), ( 6,  12,  16, 0.013), (18, -14,  44, 0.012), (18,  14,  46, 0.012),
        (10,  -8,  28, 0.014), (10,   8,  30, 0.014), (22, -22,  56, 0.010), (22,  22,  58, 0.010),
        ( 4, -26,   4, 0.014), ( 4,  26,   4, 0.014), (14,  -6,   6, 0.013), (14,   6,   6, 0.013),
    ]):
        fa = u.EditorLevelLibrary.spawn_actor_from_class(u.StaticMeshActor, u.Vector(dx, -210.0 + dy, dz + PEDESTAL_LIFT_CM), u.Rotator(pitch=34 * (ai % 3), yaw=43 * ai, roll=22))
        fa.set_actor_label(f"VFX_Ash_{ai:02d}")
        fa.static_mesh_component.set_static_mesh(sphere_sp)
        fa.static_mesh_component.set_material(0, m_ash)
        fa.static_mesh_component.set_cast_shadow(False)
        fa.set_actor_scale3d(u.Vector(sc * 0.65, sc * 0.25, sc * 1.35))
        grp_v_ds.append(fa)
    # V27 DENSE COHESIVE RISING CHARCOAL SMOKE PLUMES BRIDGING BOTH DISSOLVING ANKLES TO BOTH SCORCHED BOOT PRINTS!
    for smi, (dx, dy, dz, sc_s) in enumerate([
        (10, -21,  6, 0.34), (10,  21,  7, 0.34), (14, -22, 16, 0.44), (14,  22, 17, 0.44),
        (12, -20, 26, 0.50), (12,  20, 27, 0.50), (16, -21, 36, 0.54), (16,  21, 38, 0.54),
        (14, -19, 48, 0.52), (14,  19, 50, 0.52), (18, -23, 62, 0.46), (18,  23, 64, 0.46),
        (16, -15, 22, 0.38), (16,  15, 24, 0.38), (18, -25, 30, 0.42), (18,  25, 32, 0.42),
        (18, -22, 76, 0.38), (18,  22, 78, 0.38),
    ]):
        smk_a = u.EditorLevelLibrary.spawn_actor_from_class(
            u.StaticMeshActor, u.Vector(dx, -210.0 + dy, dz + PEDESTAL_LIFT_CM), u.Rotator(pitch=90.0, yaw=0.0, roll=18.0 * smi)
        )
        smk_a.set_actor_label(f"VFX_AshSmoke_{smi:02d}")
        smk_a.static_mesh_component.set_static_mesh(plane_sp)
        smk_a.static_mesh_component.set_material(0, m_smoke)
        smk_a.static_mesh_component.set_cast_shadow(False)
        smk_a.set_actor_scale3d(u.Vector(sc_s, sc_s * 0.85, 1.0))
        grp_v_ds.append(smk_a)

    # V39 SCATTERED GLOWING EMBER COALS & CHAR SPECKS ON PLINTH DECK (breaks up uniform glow pools into genuine burning cinder bed!)
    for ci_e, (cx_e, cy_e, sc_e) in enumerate([
        (-5, -24, 0.015), ( 3, -20, 0.012), ( 9, -26, 0.011), (-8, -16, 0.010), (12, -17, 0.014),
        ( 1, -13, 0.009), (-3, -29, 0.011), ( 7, -23, 0.016), (-10, -21, 0.010),
        (-4,  23, 0.015), ( 4,  19, 0.012), (10,  25, 0.011), (-7,  15, 0.010), (13,  18, 0.014),
        ( 2,  14, 0.009), (-2,  28, 0.011), ( 8,  22, 0.016), (-9,  20, 0.010),
    ]):
        ca = u.EditorLevelLibrary.spawn_actor_from_class(
            u.StaticMeshActor,
            u.Vector(cx_e, -210.0 + cy_e, PEDESTAL_LIFT_CM + 0.35),
            u.Rotator(pitch=12.0 * (ci_e % 3), yaw=37.0 * ci_e, roll=15.0),
        )
        ca.set_actor_label(f"VFX_PlinthCoal_{ci_e:02d}")
        ca.static_mesh_component.set_static_mesh(sphere_sp)
        ca.static_mesh_component.set_material(0, m_spark if ci_e % 3 != 0 else m_ash)
        ca.static_mesh_component.set_cast_shadow(False)
        ca.set_actor_scale3d(u.Vector(sc_e * 1.4, sc_e * 0.9, sc_e * 0.35))
        grp_v_ds.append(ca)

    level_sub.save_current_level()

    p_head = a_solo.get_socket_location(u.Name("head"))
    p_head3 = a_solo3q.get_socket_location(u.Name("head"))
    p_wl = a_wraps.get_socket_location(u.Name("hand_l"))
    p_wr = a_wraps.get_socket_location(u.Name("hand_r"))
    p_wmid = (p_wl + p_wr) * 0.5
    p_gl = a_solo.get_socket_location(u.Name("hand_l"))
    p_gr = a_solo.get_socket_location(u.Name("hand_r"))
    p_gmid = (p_gl + p_gr) * 0.5

    actor_groups = {
        "turn":   grp_t0 + grp_t1 + grp_t2 + grp_t3,
        "solo":   grp_solo,
        "solo3q": grp_solo3q,
        "wraps":  grp_wraps,
        "anims":  grp_anims,
        "skins":  grp_s1 + grp_s1b + grp_s2 + grp_s2b + grp_s3 + grp_s3b,
        "vfx":    grp_v_lg + grp_v_ht + grp_v_ds,
    }
    shots = [
        {"name": "01_turnaround_4views.png",           "res": (1920, 1080), "loc": (920, 0, 122), "tgt": (0, 0, 110), "fov": 38, "visible_groups": {"turn"}},
        {"name": "_q02_tl_front.png",                  "res": (960, 960),   "loc": (138, p_head.y, p_head.z - 10),   "tgt": (0, p_head.y, p_head.z - 13),       "fov": 30, "visible_groups": {"solo"}},
        {"name": "_q02_tr_3q.png",                     "res": (960, 960),   "loc": (84,  p_head3.y, p_head3.z + 2),   "tgt": (0, p_head3.y, p_head3.z - 1.5),     "fov": 25, "visible_groups": {"solo3q"}},
        {"name": "_q02_bl_wraps.png",                  "res": (960, 960),   "loc": (136, p_wmid.y, p_wmid.z + 1),     "tgt": (p_wmid.x, p_wmid.y, p_wmid.z - 2),  "fov": 32, "visible_groups": {"wraps"}},
        {"name": "_q02_br_gloves.png",                 "res": (960, 960),   "loc": (132, p_gmid.y, p_gmid.z + 2),     "tgt": (p_gmid.x, p_gmid.y, p_gmid.z - 3),  "fov": 32, "visible_groups": {"solo"}},
        {"name": "03_animations_strip.png",            "res": (2048,  620), "loc": (1360, 0, 118), "tgt": (0, 0, 110), "fov": 54, "visible_groups": {"anims"}},
        {"name": "04_skins_strip.png",                 "res": (1920, 1080), "loc": (855, 0, 118), "tgt": (0, 0, 110), "fov": 46, "visible_groups": {"skins"}},
        {"name": "05_combat_vfx_hittint_dissolve.png", "res": (1920, 1080), "loc": (890, 0, 122), "tgt": (0, 0, 110), "fov": 42, "visible_groups": {"vfx"}},
    ]
    audit = {
        "hero": "MuhammadAli",
        "asset_id": "ASSET-MUHAMMAD-ALI-001",
        "pipeline_mode": "zero_tripo_metahuman_plus_blender_hairlib_fab_cloth",
        "ue_root": UE_ROOT,
        "fwd_yaw": round(fwd_yaw, 2),
        "sockets": sock_rep,
        "max_socket_readback_error_cm": max_err_cm,
        "contact_notifies": contact_notifies,
        "elapsed_s": round(time.time() - t0, 1),
    }

    class _AliShowcaseCapture(mcu.UE5ShowcaseCaptureV2):
        def finish(self, ok=True):
            if ok:
                try:
                    import subprocess
                    stitch_code = (
                        "from PIL import Image; import pathlib; "
                        f"d = pathlib.Path(r'{str(UE_RENDER_DIR)}'); "
                        "qs = [Image.open(d / n).convert('RGB') for n in ('_q02_tl_front.png','_q02_tr_3q.png','_q02_bl_wraps.png','_q02_br_gloves.png')]; "
                        "out = Image.new('RGB', (1920, 1920), (30, 32, 36)); "
                        "out.paste(qs[0].resize((958, 958), Image.LANCZOS), (0, 0)); "
                        "out.paste(qs[1].resize((958, 958), Image.LANCZOS), (962, 0)); "
                        "out.paste(qs[2].resize((958, 958), Image.LANCZOS), (0, 962)); "
                        "out.paste(qs[3].resize((958, 958), Image.LANCZOS), (962, 962)); "
                        "out.save(d / '02_closeup_head_hands.png'); "
                        "[ (d / n).unlink(missing_ok=True) for n in ('_q02_tl_front.png','_q02_tr_3q.png','_q02_bl_wraps.png','_q02_br_gloves.png') ]"
                    )
                    subprocess.run(["python", "-c", stitch_code], check=True)
                    mcu.log(TAG, "Stitched 2x2 1920x1920 macro showcase quad -> 02_closeup_head_hands.png")
                except Exception as exc:
                    mcu.log(TAG, f"WARN: 2x2 quad stitch failed: {exc}")
            super().finish(ok=ok)

    _AliShowcaseCapture(world, shots, UE_RENDER_DIR, AUDIT_PATH, audit, actor_groups)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        u.log_error(traceback.format_exc())
        w = u.EditorLevelLibrary.get_editor_world()
        if w:
            u.SystemLibrary.execute_console_command(w, "QUIT_EDITOR")
        sys.exit(1)
