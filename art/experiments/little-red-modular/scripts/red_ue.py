"""Little Red isolated UE 5.9 assets and shared studio/board construction."""

import json
from pathlib import Path
import sys
import unreal as u

SCRIPT_DIR = Path(__file__).resolve().parent
EXP_ROOT = SCRIPT_DIR.parent
REPO_ROOT = EXP_ROOT.parents[2]
COMMON_DIR = REPO_ROOT / ".agents" / "skills" / "character-model-polish" / "scripts"
if str(COMMON_DIR) not in sys.path:
    sys.path.insert(0, str(COMMON_DIR))

sys.path.insert(0, str(SCRIPT_DIR))
from red_design import UE, MESH, SLOTS, SKINS, CLIPS, SPEC, SURFACES, texkey, color, mat_id, asset_paths  # noqa: E402
import modular_common_ue5 as mcu  # noqa: E402

FBX_DIR = EXP_ROOT / "export" / "fbx"
TEX_DIR = EXP_ROOT / "textures"
MH_DIR = EXP_ROOT / "contract" / "metahuman_export"
CC0_RAW = REPO_ROOT / "art" / "material-library" / "cc0-raw"

UE_RENDER_DIR = EXP_ROOT / "renders"
AUDIT_PATH = EXP_ROOT / "work" / "ue5_import_audit.json"

UE_ROOT = UE
UE_MESHES = f"{UE_ROOT}/Meshes"
UE_ANIMS = f"{UE_ROOT}/Animations"
UE_TEX_BAKED = f"{UE_ROOT}/Textures/Baked"
UE_TEX_CC0 = f"{UE_ROOT}/Textures/CC0"
UE_MATS = f"{UE_ROOT}/Materials"
UE_MIS = f"{UE_ROOT}/Materials/Skins"
UE_LEVEL = f"{UE_ROOT}/L_LittleRedModularShowcase"

EAL = u.EditorAssetLibrary
TAG = "LITTLERED_UE5"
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
    return int(sub.get_lod_count(sm_mesh))


LITTLERED_CPD_COMBAT_HLSL = """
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
    // With MSM_Hair the normal pin is a tangent. A normal-based Fresnel makes
    // adjacent cards alternate between near-black pixels and neon strips.
    if (UseStrandResponse > 0.5)
        rim = 0.072 + 0.095 * sideSil + 0.065 * saturate(bc.r * 3.5);

    float lumBC = dot(bc, float3(0.299, 0.587, 0.114));
    float brightDamp = lerp(1.0, 0.24, smoothstep(0.22, 0.54, lumBC));
    float3 hitCore = bc * float3(0.94 * brightDamp, 0.012 * brightDamp, 0.016 * brightDamp);
    bc = lerp(bc, hitCore, ht * saturate(0.74 + 0.26 * rim));
    em = em * (1.0 - ht * 0.58)
       + float3(6.20, 0.008, 0.016) * (pow(rim, 0.84) * 3.30 + 0.20 * smoothstep(0.30, 0.68, lumBC)) * ht;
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
        float rBootL = length(float2((side_cm - 19.6) * 1.05, (fwd_cm - 2.0) * 0.68));
        float rBootR = length(float2((side_cm + 19.6) * 1.05, (fwd_cm + 2.0) * 0.68));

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

            float sweep = dot(q.xy,normalize(UnitLeftWorld.xy + float2(0.001,0.001)));
            float gentleWave = 0.265 * sweep + 5.6 * sin(q.y * 0.227 + q.x * 0.194);
            float n_edge = (noise_hi - 0.5) * 21.5 + gentleWave;
            float burnCoord = relZ + n_edge;
            float cutVal = effP * 192.0;
            float dist = (burnCoord - cutVal) / 96.0;
            float isBackface = (Parameters.TwoSidedSign < 0.0) ? 1.0 : 0.0;
            float isInnerRim = (isBackface > 0.5 && dist < 0.075) ? 1.0 : 0.0;
            mask = (dist >= 0.0 && effP < 0.999) ? mask : 0.0;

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
            float ign = frac(52.9829189 * frac(dot(ScreenPos.xy * View.ViewSizeAndInvSize.xy, float2(0.06711056, 0.00583715))));
            mask = (ign >= effP) ? mask : 0.0;
        }
    }
}
OutEmissive = em;
OutMask = mask;
return bc;
"""


def build_red_skin_subsurface_profile(ue_mats):
    """Create REAL UE 5.9 Burley SubsurfaceProfile (exact Epic MetaHuman SSP_skin_unified dual-lobe skin specular + SSS)."""
    pkg = f"{ue_mats}/SSP_LittleRed_Skin"
    if EAL.does_asset_exist(pkg):
        EAL.delete_asset(pkg)
    at = u.AssetToolsHelpers.get_asset_tools()
    factory = u.SubsurfaceProfileFactory()
    ssp = at.create_asset("SSP_LittleRed_Skin", ue_mats, u.SubsurfaceProfile, factory)
    if ssp is None:
        raise RuntimeError("Failed to create SSP_LittleRed_Skin USubsurfaceProfile!")
    s = ssp.get_editor_property("settings")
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
    mcu.log(
        TAG, "Created real MetaHuman Burley SubsurfaceProfile SSP_LittleRed_Skin (dual-lobe specular + SSS)"
    )
    return ssp


def _build_red_master_impl(ue_mats, mat_name, tex, shading_model, ssp=None):
    """Build local lit, Burley and anisotropic hair materials with the same CPD graph."""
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
    tile_s = g.scalar("TileScale", 4.0, -1400, 440)
    uv1_t = g.expr(u.MaterialExpressionMultiply, -1180, 360)
    g.conn(uv1, "", uv1_t, "A")
    g.conn(tile_s, "", uv1_t, "B")

    t_bc = g.tex2d("BaseColorTex", st.SAMPLERTYPE_COLOR, tex["White"], -920, -480)
    g.conn(uv0, "", t_bc, "UVs")
    t_al = g.tex2d("AlphaMaskTex", st.SAMPLERTYPE_MASKS, tex["MaskWhite"], -920, -280)
    g.conn(uv0, "", t_al, "UVs")
    t_ao = g.tex2d("AOTex", st.SAMPLERTYPE_MASKS, tex["MaskWhite"], -920, -80)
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
        "LittleRedPBRBaseColor",
        cmot.CMOT_FLOAT3,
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

    sp_al = g.expr(u.MaterialExpressionScreenPosition, -620, -80)
    c_mask0 = g.custom(
        "LittleRedAlphaMask",
        cmot.CMOT_FLOAT1,
        ("AlTex", "AlW", "DitherH", "ScreenPos"),
        """
        float a = lerp(1.0, saturate(AlTex), saturate(AlW));
        if (DitherH > 0.5 && AlW > 0.5) {
            float ign = frac(52.9829189 * frac(dot(ScreenPos.xy * View.ViewSizeAndInvSize.xy, float2(0.06711056, 0.00583715))));
            return saturate(a - (ign - 0.5) * 0.42);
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

    c_rgh = g.custom(
        "LittleRedPBRRough",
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
        "LittleRedPBRNormalRNM",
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
    if shading_model == u.MaterialShadingModel.MSM_HAIR:
        # In UE Hair the Normal pin is the fibre tangent. The Blender strips run
        # root to tip along V. Preserve the direction on back faces and perturb
        # the tangent slightly using individual fibres from the strand atlas.
        tangent = g.custom(
            "LittleRedFibreDirection",
            cmot.CMOT_FLOAT3,
            ("Slope",),
            "return normalize(float3(Slope.x*0.31,1.0,0.025+Slope.y*0.21))*Parameters.TwoSidedSign;",
            50,
            420,
        )
        g.conn(c_nrm, "", tangent, "Slope")
        g.prop(tangent, "", mp.MP_NORMAL)
        backlit = g.scalar("FibreBacklit", 0.33, 80, 590)
        (backlight_pin,) = [getattr(mp, k) for k in dir(mp) if k.replace("_", "") == "MPCUSTOMDATA0"]
        g.prop(backlit, "", backlight_pin)
    else:
        g.prop(c_nrm, "", mp.MP_NORMAL)

    c_rim = g.custom(
        "LittleRedPBRRimSkinEye",
        cmot.CMOT_FLOAT3,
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
        float3 eyeGlow = (EyeM > 0.5) ? saturate(EyeBC.rgb) * (0.0 * irisOnly) : float3(0, 0, 0);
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
        LITTLERED_CPD_COMBAT_HLSL.replace(
            "UseStrandResponse", "1.0" if shading_model == u.MaterialShadingModel.MSM_HAIR else "0.0"
        ),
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


def build_red_pbr_master(ue_mats, tex):
    """Build separate parent graphs for gear, skin and the two hair modules."""
    ssp_skin = build_red_skin_subsurface_profile(ue_mats)
    m_pbr = _build_red_master_impl(
        ue_mats, "M_LittleRedPBR_V2", tex, u.MaterialShadingModel.MSM_DEFAULT_LIT, ssp=None
    )
    m_skin = _build_red_master_impl(
        ue_mats, "M_LittleRedSkin_SSS", tex, u.MaterialShadingModel.MSM_SUBSURFACE_PROFILE, ssp=ssp_skin
    )
    m_hair = _build_red_master_impl(ue_mats, "M_LittleRedHair", tex, u.MaterialShadingModel.MSM_HAIR)
    return m_pbr, m_skin, m_hair


def import_all_textures():
    tex = {}
    work_dir = EXP_ROOT / "work"
    tex["White"] = mcu.make_flat_texture(
        work_dir, UE_TEX_CC0, "T_LittleRed_Default_White", (255, 255, 255, 255), "BC"
    )
    tex["MaskWhite"] = mcu.make_flat_texture(
        work_dir, UE_TEX_CC0, "T_LittleRed_Default_MaskWhite", (255, 255, 255, 255), "LINEAR"
    )
    tex["Black"] = mcu.make_flat_texture(
        work_dir, UE_TEX_CC0, "T_LittleRed_Default_Black", (0, 0, 0, 255), "LINEAR"
    )
    tex["FlatNormal"] = mcu.make_flat_texture(
        work_dir, UE_TEX_CC0, "T_LittleRed_Default_FlatNormal", (128, 128, 255, 255), "NORMAL_DX"
    )
    tex["MidGray"] = mcu.make_flat_texture(
        work_dir, UE_TEX_CC0, "T_LittleRed_Default_MidGray", (128, 128, 128, 255), "LINEAR"
    )

    for p in sorted(TEX_DIR.glob("T_LittleRed_*.png")):
        key = p.stem.removeprefix("T_LittleRed_")
        kind = (
            "NORMAL_DX"
            if key.endswith("_Normal_DX")
            else "BC"
            if key.endswith(("_BC", "_RGBA"))
            else "LINEAR"
        )
        texture = mcu.import_texture(p, UE_TEX_BAKED, p.stem, kind)
        if key.startswith(("Head_", "Body_", "Eye_", "Hair_", "Eyelashes_")):
            texture.set_editor_property("address_x", u.TextureAddress.TA_CLAMP)
            texture.set_editor_property("address_y", u.TextureAddress.TA_CLAMP)
            mcu.save_asset(texture)
        tex[key] = texture
    if len(tex) < 40 or not all(t.get_editor_property("never_stream") for t in tex.values()):
        raise RuntimeError("Incomplete texture library")
    return tex


def import_assets():
    # No asset may be imported before the figure audit, or outside Little Red's package root.
    if json.loads((EXP_ROOT / "work/blend_qa_audit.json").read_text())["status"] != "PASS":
        raise RuntimeError("Blender audit required")
    if UE_ROOT != "/Game/Experiments/LittleRedModular":
        raise ValueError(UE_ROOT)
    mcu.purge_old_mesh_and_anim_assets(UE_MESHES, UE_ANIMS)
    skeleton = None
    sk, sm, anims = {}, {}, {}
    for k, name in list(MESH.items()) + [
        ("Slash", "SM_LittleRed_Slash"),
        ("Ash", "SM_LittleRed_AshEmbers"),
    ]:
        path = FBX_DIR / (name + ".fbx")
        if not path.exists():
            raise FileNotFoundError(path)
        if name.startswith("SK_"):
            obj = mcu.import_fbx(
                path, UE_MESHES, name, "skeletal", skeleton=skeleton, create_phys=k == "Body"
            )
            if k == "Body":
                skeleton = obj.get_editor_property("skeleton")
            if obj.get_editor_property("skeleton") != skeleton or skeleton is None:
                raise ValueError(k + " did not bind to leader")
            mcu.ensure_lod0_lock(obj)
            sk[k] = obj
        else:
            obj = mcu.import_fbx(path, UE_MESHES, name, "static")
            if ensure_sm_lod0_lock(obj) != 1:
                raise ValueError("Static LODs " + name)
            sm[name] = obj
    for k in CLIPS:
        name = "Anim_LittleRed_" + k
        anims[k] = mcu.import_fbx(FBX_DIR / (name + ".fbx"), UE_ANIMS, name, "anim", skeleton=skeleton)
        if abs(anims[k].get_play_length() - CLIPS[k]["frames"] / 24) > 0.0001:
            raise RuntimeError(f"{k} length {anims[k].get_play_length()}")
    return sk, sm, anims


def build_skins(master_pbr, master_skin, master_hair, tex):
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
                "AlphaMaskTex": al_t or tex["MaskWhite"],
                "NormalTex": n_t or tex["FlatNormal"],
                "RoughTex": r_t or tex["MidGray"],
                "AOTex": ao_t or tex["MaskWhite"],
                "DetailNormal": dn_t or tex["FlatNormal"],
            },
        )

    made = {}

    def mi(surface, skin):
        key = mat_id(surface, skin)
        if key in made:
            return made[key]
        name = "MI_LittleRed_" + key
        if key == "InvisibleMask":
            obj = pbr_mi(name, force_invis=1.0, hit_w=0.0, diss_w=0.0)
        elif key in ("Head_Shared", "Body_Shared"):
            face = key == "Head_Shared"
            k = "Head" if face else "Body"
            obj = pbr_mi(
                name,
                parent=master_skin,
                bc_t=tex[k + "_BC"],
                n_t=tex[k + "_Normal_DX"],
                r_t=tex[k + "_Roughness"],
                ao_t=tex[k + "_AO"],
                dn_t=tex["Micro_Normal_DX"],
                rmin=0.45 if face else 0.46,
                rmax=0.82 if face else 0.84,
                spec=0.21,
                ns=1.71 if face else 1.78,
                dns=1.00 if face else 1.05,
                tile=0.63 if face else 1.31,
                ao_s=0.55,
                rim=0.015,
                rim_col=(0.92, 0.66, 0.42),
                skin_w=0.20,
                sss_op=0.94,
                hit_w=0.89,
            )
        elif key == "Eye_Shared":
            obj = pbr_mi(
                name,
                bc_t=tex["Eye_BC"],
                tint=(0.98, 0.95, 0.92),
                rmin=0.14,
                rmax=0.20,
                spec=0.28,
                eye_mode=1.0,
                shadow_lift=0.0,
                hit_w=0.10,
                dns=0,
                rim=0,
            )
        elif key == "Lashes_Shared":
            obj = pbr_mi(
                name,
                bc_t=tex["Eyelashes_RGBA"],
                al_t=tex["Eyelashes_Alpha"],
                al_w=1,
                dither_h=1,
                rmin=0.54,
                rmax=0.79,
                spec=0.16,
                dns=0,
                rim=0.001,
            )
        elif surface == "FurTip":
            obj = pbr_mi(
                name,
                bc_t=tex["Hair_BC"],
                n_t=tex["Hair_Normal_DX"],
                ns=0.87,
                al_t=tex["Hair_Alpha"],
                al_w=1,
                dither_h=1,
                desat=0.73,
                tint=(1.28, 1.18, 1.05),
                rmin=0.67,
                rmax=0.85,
                spec=0.145,
                dns=0,
                rim=0.022,
                rim_col=(0.79, 0.74, 0.68),
                hit_w=0.86,
            )
        elif key in ("Hair_Shared", "Brows_Shared"):
            brows = key == "Brows_Shared"
            obj = pbr_mi(
                name,
                parent=master_pbr if brows else master_hair,
                met=0.0 if brows else 0.34,  # Hair shading uses the Metallic channel for diffuse scatter.
                bc_t=tex["Hair_BC"],
                n_t=tex["Hair_Normal_DX"],
                ns=0.87,
                al_t=tex["Hair_Alpha"],
                al_w=1,
                dither_h=1,
                tint=(0.92, 0.85, 0.81) if brows else (0.74, 0.46, 0.293),
                rmin=0.56 if brows else 0.518,
                rmax=0.87 if brows else 0.78,
                spec=0.141 if brows else 0.104,
                dns=0,
                rim=0.0008 if brows else 0.003,
                rim_col=(1, 0.64, 0.33),
                hit_w=0.63 if brows else 0.23,
            )
        else:
            k = texkey(surface)
            albedo = (
                k if k != "Apron" else "Apron_" + ("village" if skin == "village_hoodless" else "classic")
            )
            ident, _, rough, metal = SURFACES[surface]
            # neutral CC0 albedo is 0.84 sRGB. Compensate the source midtone separately for
            # dense wool, chalky linen and the unlit underside of the two slate tiers.
            factor = 1.36
            if surface in {"Wool", "Hood", "WoolEdge"}:
                factor = 0.99 if skin == "classic" else 2.53
            elif surface in {"Linen", "Ivory", "Apron", "Check", "Petticoat"}:
                factor = 1.06
            elif surface in {"Boot", "Belt"}:
                factor = 2.13 if skin == "classic" else 2.83
            elif surface in {"Leather", "Skirt"} and skin == "wolf_hunter":
                factor = 2.34
            elif skin == "wolf_hunter" and surface in {"Steel", "BladeEdge", "Wood"}:
                factor = 1.98
            elif surface in {"Fur", "FurTip"}:
                factor = 1.63
            elif surface.startswith("Slate"):
                factor = 1.79
            elif surface == "Basket":
                factor = 1.06 if skin == "wolf_hunter" else 0.94
            elif surface in {"Willow", "Berry"}:
                factor = 1.19
            tint = tuple(min(1.29, (((x + 0.055) / 1.055) ** 2.4) * factor) for x in color(surface, skin))
            ped = surface.startswith("Slate")
            # Preserve a narrow cool silhouette on the game piece under night lighting.
            cool_edge = surface in {"Steel", "BladeEdge"}
            edge_lux = 0.076 if surface == "BladeEdge" else (0.064 if skin == "wolf_hunter" else 0.048)
            edge_tint = (0.55, 0.73, 0.96) if skin == "wolf_hunter" else (0.85, 0.91, 0.99)
            obj = pbr_mi(
                name,
                bc_t=tex[albedo + "_BC"],
                n_t=tex[k + "_Normal_DX"],
                r_t=tex[k + "_Roughness"],
                ao_t=tex[k + "_AO"],
                tint=tint,
                rmin=rough - 0.17,
                rmax=rough + 0.14,
                met=metal,
                spec=0.42 if metal else 0.22,
                ns=1.02
                if surface in {"Basket", "Willow", "WoolEdge"}
                else 0.62
                if ident.startswith("Fabric")
                else 0.81,
                dns=0,
                ao_s=0.57,
                rim=edge_lux if cool_edge else 0.027 if surface == "Boot" else (0.015 if metal else 0.007),
                rim_col=edge_tint if cool_edge else (0.75, 0.49, 0.32),
                rim_exp=1.62 if cool_edge else 3.5,
                hit_w=0 if ped else 1.0,
                diss_w=0 if ped else 1.0,
                ped_scorch_w=1 if ped else 0,
            )
        if obj is None:
            raise RuntimeError(name)
        made[key] = obj
        return obj

    for skin in SKINS:
        for surfaces in SLOTS.values():
            for surface in surfaces:
                mi(surface, skin["id"])
    return [load_skin(s) for s in SKINS]


def require(path):
    if not path.startswith(UE_ROOT + "/"):
        raise ValueError(path)
    obj = u.load_asset(path)
    if obj is None:
        raise RuntimeError("Missing " + path)
    return obj


def load_skin(s):
    return {
        "id": s["id"],
        "hidden_parts": s["hiddenParts"],
        "hidden_props": [],
        "props": [(k, MESH[k], cfg["socket"]) for k, cfg in SPEC["sockets"].items()],
        "materials": {k: [require(p) for p in paths] for k, paths in asset_paths(s["id"]).items()},
    }


def load_assets():
    sk = {k: require(UE_MESHES + "/" + n) for k, n in MESH.items() if n.startswith("SK_")}
    sm = {
        n: require(UE_MESHES + "/" + n)
        for n in [*MESH.values(), "SM_LittleRed_Slash", "SM_LittleRed_AshEmbers"]
        if n.startswith("SM_")
    }
    anims = {k: require(UE_ANIMS + "/Anim_LittleRed_" + k) for k in CLIPS}
    return sk, sm, anims, [load_skin(s) for s in SKINS]


def spawn(assets, label, loc, yaw, skin=0, clip="Idle", frame=15):
    sk, sm, anims, skins = assets
    cfg = skins[skin]
    parts = {k: v for k, v in sk.items() if k != "Body"}
    mats = cfg["materials"]["Pedestal"]
    comp, group = mcu.spawn_modular_character(
        label,
        loc,
        u.Rotator(pitch=0.0, yaw=yaw, roll=0.0),
        sk["Body"],
        parts,
        sm,
        cfg,
        anims[clip],
        frame / 24,
        sm[MESH["Pedestal"]],
        mats[0],
    )
    _apply_ped_mats(group, mats)
    if len(group) != len(MESH) - len(cfg["hidden_parts"]):
        raise RuntimeError(f"Wrong actor count {label}: {len(group)}")
    return comp, group


class ReportCapture(mcu.UE5ShowcaseCaptureV2):
    """Keep shared capture teardown and publish the finished report in one replacement."""

    def finish(self, ok=True):
        from red_output import pending_output

        final = self.audit_path
        try:
            with pending_output(final) as path:
                self.audit_path = path
                super().finish(ok=ok)
        finally:
            self.audit_path = final


class Capture(ReportCapture):
    """Render at 2x linear resolution. One fixed antialiasing resolve per pixel, no retouch."""

    def __init__(self, world, shots, render_dir, *args):
        import tempfile

        # A fresh destination prevents a failed UE export from reusing the last PNG.
        self.destination = Path(render_dir)
        transient = Path(tempfile.mkdtemp(prefix="raw-", dir=EXP_ROOT / "scratch"))
        highres = [dict(shot, res=tuple(2 * x for x in shot["res"])) for shot in shots]
        super().__init__(world, highres, transient, *args)
        self.audit["ssaa"] = 2
        board = "board" in self.audit
        pp = self.cap.get_editor_property("post_process_settings")
        pp.set_editor_property("auto_exposure_bias", -0.10 if board else -0.43)
        pp.set_editor_property("override_bloom_intensity", True)
        pp.set_editor_property("bloom_intensity", 0.112)
        pp.set_editor_property("override_ambient_occlusion_intensity", True)
        pp.set_editor_property("ambient_occlusion_intensity", 1.08)
        self.cap.set_editor_property("post_process_settings", pp)

    def tick(self, delta):
        # Details-panel edits of SizeX/SizeY are individually capped at 2048 by
        # PostEditChangeProperty. Resize explicitly on the render thread for wide AA.
        prev = self.state
        super().tick(delta)
        if prev != "warmup_cap" and self.state == "warmup_cap":
            try:
                w, h = self.shots[self.shot_idx]["res"]
                u.RenderingLibrary.resize_render_target2d(self.rt, w, h)
                extent = tuple(self.rt.get_editor_property(k) for k in ("size_x", "size_y"))
                if extent != (w, h):
                    raise ValueError((extent, w, h))
                self.cap.capture_scene()
            except Exception as exc:
                u.log_error(str(exc))
                self.finish(ok=False)

    def finish(self, ok=True):
        if ok:
            import hashlib

            try:
                self.audit["raw_targets"] = self.audit.pop("renders")
                files = sorted(
                    self.destination.glob("06_*.png" if "board" in self.audit else "0[1-5]_*.png")
                )
                if len(files) != (1 if "board" in self.audit else 5):
                    raise RuntimeError(files)
                self.audit["renders"] = [
                    {
                        "name": p.name,
                        "bytes": p.stat().st_size,
                        "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
                    }
                    for p in files
                ]
            except Exception as exc:
                u.log_error(str(exc))
                ok = False
        if ok:
            try:
                for shot in self.shots:
                    path = self.render_dir / shot["name"]
                    if path.parent == self.render_dir:
                        path.unlink(missing_ok=True)
                self.render_dir.rmdir()
            except OSError as exc:
                u.log_warning(f"Raw capture still open: {exc}")
        super().finish(ok=ok)
