"""Huntsman Burley, masked groom, cloth and slate material graphs in UE 5.9."""

import unreal as u
import modular_common_ue5 as mcu
from lookdev import DATA, FINISHES, HAIR_COLOR, linear, color

UE_MIS = "/Game/Experiments/HuntsmanModular/Materials/Skins"
EAL = u.EditorAssetLibrary
TAG = "HUNT_MAT"

HUNTSMAN_CPD_COMBAT_HLSL = """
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
    float3 hitCore = bc * float3(0.94 * brightDamp, 0.012 * brightDamp, 0.016 * brightDamp);
    bc = lerp(bc, hitCore, ht * saturate(0.74 + 0.26 * rim));
    em = em * (1.0 - ht * 0.58)
       + float3(6.20, 0.008, 0.016) * (pow(rim, 0.84) * 2.15 + 0.114 * smoothstep(0.30, 0.68, lumBC)) * ht;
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
        float rBootL = length(float2((side_cm - 21.0) * 1.05, (fwd_cm - 2.0) * 0.68));
        float rBootR = length(float2((side_cm + 21.0) * 1.05, (fwd_cm + 2.0) * 0.68));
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
            float ign = frac(52.9829189 * frac(dot(floor(Parameters.SvPosition.xy), float2(0.06711056, 0.00583715))));
            mask = (ign >= effP) ? mask : 0.0;
        }
    }
}
OutEmissive = em;
OutMask = mask;
return bc;
"""


def build_huntsman_skin_subsurface_profile(ue_mats):
    """Create REAL UE 5.9 Burley SubsurfaceProfile (exact Epic MetaHuman SSP_skin_unified dual-lobe skin specular + SSS)."""
    pkg = f"{ue_mats}/SSP_Huntsman_Skin"
    at = u.AssetToolsHelpers.get_asset_tools()
    factory = u.SubsurfaceProfileFactory()
    ssp = (
        u.load_asset(pkg)
        if EAL.does_asset_exist(pkg)
        else at.create_asset("SSP_Huntsman_Skin", ue_mats, u.SubsurfaceProfile, factory)
    )
    if ssp is None:
        raise RuntimeError("Failed to create SSP_Huntsman_Skin USubsurfaceProfile!")
    s = ssp.get_editor_property("settings")
    # Roughness multipliers for the broad and narrow lobes of weathered skin.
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
    mcu.log(TAG, "Created real MetaHuman Burley SubsurfaceProfile SSP_Huntsman_Skin (dual-lobe specular + SSS)")
    return ssp


def _build_huntsman_master_impl(ue_mats, mat_name, tex, shading_model, ssp=None):
    """Build local master shader (either M_HuntsmanPBR_V2 DefaultLit or M_HuntsmanSkin_SSS SubsurfaceProfile)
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
    uv2 = g.uv(2, -1400, 535)
    p_contact = g.scalar("WearContactAO", 0.0, -620, 1290)
    tile_s = g.scalar("TileScale", 4.0, -1400, 440)
    uv1_t = g.expr(u.MaterialExpressionMultiply, -1180, 360)
    g.conn(uv1, "", uv1_t, "A")
    g.conn(tile_s, "", uv1_t, "B")

    t_bc = g.tex2d("BaseColorTex", st.SAMPLERTYPE_COLOR, tex["White"], -920, -480)
    g.conn(uv0, "", t_bc, "UVs")
    t_al = g.tex2d("AlphaMaskTex", st.SAMPLERTYPE_MASKS, tex["Mask"], -920, -280)
    g.conn(uv0, "", t_al, "UVs")
    t_ao = g.tex2d("AOTex", st.SAMPLERTYPE_MASKS, tex["Mask"], -920, -80)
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

    fibre_mode = g.scalar("FibreColour", 0.0, -620, 1210)
    c_bc = g.custom(
        "HuntsmanPBRBaseColor",
        cmot.CMOT_FLOAT3,
        (
            "TexC",
            "TintC",
            "TexBlend",
            "Desat",
            "AO",
            "AOStr",
            "ShadowLift",
            "FibreMode",
            "FibreUV",
            "BakedContact",
            "ContactMix",
        ),
        """
        float l = dot(TexC.rgb, float3(0.299, 0.587, 0.114));
        float3 src = lerp(TexC.rgb, float3(l, l, l), saturate(Desat));
        float sl = max(0.0, ShadowLift);
        src = pow(max(src, float3(0.002, 0.002, 0.002)), lerp(1.0, 0.88, saturate(sl * 10.0))) + float3(sl, sl * 0.96, sl * 0.92);
        float3 col = lerp(TintC.rgb, src * TintC.rgb, saturate(TexBlend));
        // Keep dyed surfaces and the hair base below the display saturation of the studio.
        float luminance = dot(col, float3(.2126,.7152,.0722));
        col = lerp(col, luminance.xxx, .265);
        if (FibreMode > 0.5) {
            // Per-lock dye value and root-to-tip gradient in the second UV set.
            // The seed is constant on a strand, including when its joints bend.
            float seed = saturate(FibreUV.x);
            float t = saturate(FibreUV.y);
            float bleaching = smoothstep(.817, 1., seed);
            float3 silver = src * float3(.95, .92, .88);
            float strength = FibreMode > 1.5 ? lerp(.69,1.39,seed) : lerp(.36,1.65,seed);
            if (FibreMode > 1.5)
                col = lerp(col, luminance.xxx, .16);
            float rootShade = .52 + .59*smoothstep(0.,.48,t) + .14*t;
            col = lerp(col*strength,silver,bleaching*(FibreMode>1.5 ? .215 : .025))*rootShade;
        }
        col *= lerp(1.0, saturate(AO), saturate(AOStr));
        col *= lerp(1., .31+.69*pow(saturate(BakedContact.x),.82), saturate(ContactMix));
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
    g.conn(uv1, "", c_bc, "FibreUV")
    g.conn(uv2, "", c_bc, "BakedContact")
    g.conn(p_contact, "", c_bc, "ContactMix")
    g.conn(fibre_mode, "", c_bc, "FibreMode")

    c_mask0 = g.custom(
        "HuntsmanAlphaMask",
        cmot.CMOT_FLOAT1,
        ("AlTex", "AlW", "DitherH", "FibreMode", "StrandUV"),
        """
        float a = lerp(1.0, saturate(AlTex), saturate(AlW));
        if (DitherH > 0.5 && AlW > 0.5) {
            // Break up hard root insertions, keeping the central shaft dense.
            if (FibreMode>1.5) a*=smoothstep(.036,.208,StrandUV.y);
            float ign = frac(52.9829189 * frac(dot(floor(Parameters.SvPosition.xy), float2(0.06711056, 0.00583715))));
            return saturate(0.35 + a - (FibreMode>1.5 ? ign*.584+.021 : ign*.699+.042));
        }
        return a;
        """,
        -260,
        -100,
    )
    g.conn(t_al, "R", c_mask0, "AlTex")
    g.conn(p_alw, "", c_mask0, "AlW")
    g.conn(p_dith, "", c_mask0, "DitherH")
    g.conn(fibre_mode, "", c_mask0, "FibreMode")
    g.conn(uv1, "", c_mask0, "StrandUV")

    c_rgh = g.custom(
        "HuntsmanPBRRough",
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
        "HuntsmanPBRNormalRNM",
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
        "HuntsmanPBRRimSkinEye",
        cmot.CMOT_FLOAT3,
        ("RimExp", "RimS", "RimC", "SkinW", "EyeM", "EyeBC"),
        """
        float3 N = normalize(Parameters.WorldNormal);
        float3 V = normalize(Parameters.CameraVector);
        float ndv = saturate(dot(N, V));
        float fres = pow(1.0 - ndv, max(1.0, RimExp));
        float3 r = RimC.rgb * fres * max(0.0, RimS);
        float3 sss = float3(0.22, 0.078, 0.032) * (0.25 + 0.75 * pow(1.0 - ndv, 2.2)) * saturate(SkinW);
        // Physical cornea response only. Neither the iris nor sclera emits.
        return (EyeM > .5) ? float3(0,0,0) : r + sss;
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
        HUNTSMAN_CPD_COMBAT_HLSL,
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


def build_huntsman_pbr_master(ue_mats, tex):
    """Build BOTH M_HuntsmanPBR_V2 (DefaultLit gear/hair/eyes/pedestal) AND M_HuntsmanSkin_SSS (REAL UE 5.9 MetaHuman Burley SubsurfaceProfile skin!)."""
    ssp_skin = build_huntsman_skin_subsurface_profile(ue_mats)
    m_pbr = _build_huntsman_master_impl(
        ue_mats, "M_HuntsmanPBR_V2", tex, u.MaterialShadingModel.MSM_DEFAULT_LIT, ssp=None
    )
    m_skin = _build_huntsman_master_impl(
        ue_mats, "M_HuntsmanSkin_SSS", tex, u.MaterialShadingModel.MSM_SUBSURFACE_PROFILE, ssp=ssp_skin
    )
    return m_pbr, m_skin


def build_skins(master_pbr, master_skin, tex, slots):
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
        fibre_mode=0.0,
        contact=0.0,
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
                "FibreColour": fibre_mode,
                "WearContactAO": contact,
            },
            textures={
                "BaseColorTex": bc_t or tex["White"],
                "AlphaMaskTex": al_t or tex["Mask"],
                "NormalTex": n_t or tex["FlatNormal"],
                "RoughTex": r_t or tex["MidGray"],
                "AOTex": ao_t or tex["Mask"],
                "DetailNormal": dn_t or tex["FlatNormal"],
            },
        )

    mi_invis = pbr_mi("MI_Huntsman_InvisibleMask", force_invis=1.0, hit_w=0.0, diss_w=0.0)

    mi_head = pbr_mi(
        "MI_Huntsman_Head_Shared",
        parent=master_skin,
        tint=(0.611, 0.627, 0.636),
        desat=0.032,
        bc_t=tex["Head_BC"],
        n_t=tex["Head_Normal_DX"],
        r_t=tex["Head_Roughness"],
        ao_t=tex["Head_AO"],
        dn_t=tex["SkinDetail_Normal_DX"],
        rmin=0.45,
        rmax=0.82,
        spec=0.21,
        ns=1.64,
        dns=1.02,
        tile=0.54,
        ao_s=0.52,
        rim=0.016,
        rim_exp=3.9,
        rim_col=(0.95, 0.80, 0.65),
        skin_w=0.20,
        sss_op=0.94,
        hit_w=0.78,
        shadow_lift=0.0,
    )
    mi_body = pbr_mi(
        "MI_Huntsman_Body_Shared",
        parent=master_skin,
        tint=(0.462, 0.465, 0.472),
        desat=0.036,
        bc_t=tex["Body_BC"],
        n_t=tex["Body_Normal_DX"],
        r_t=tex["Body_Roughness"],
        ao_t=tex["Body_AO"],
        dn_t=tex["SkinDetail_Normal_DX"],
        rmin=0.49,
        rmax=0.85,
        spec=0.196,
        ns=1.77,
        dns=1.12,
        tile=1.07,
        ao_s=0.68,
        rim=0.016,
        rim_exp=3.9,
        rim_col=(0.95, 0.80, 0.65),
        skin_w=0.20,
        sss_op=0.94,
        hit_w=0.78,
        shadow_lift=0.0,
    )
    mi_eye = pbr_mi(
        "MI_Huntsman_Eye_Shared",
        tint=(0.94, 0.96, 0.96),
        bc_t=tex["Eye_BC"],
        n_t=tex["FlatNormal"],
        r_t=tex["MidGray"],
        ao_t=tex["Mask"],
        rmin=0.110,
        rmax=0.164,
        spec=0.38,
        ns=0.0,
        dns=0.0,
        rim=0.0,
        eye_mode=1.0,
        hit_w=0.10,
        shadow_lift=0.0,
    )
    mi_lash = pbr_mi(
        "MI_Huntsman_Eyelashes_Shared",
        tint=(0.045, 0.034, 0.028),
        tex_blend=0.0,
        al_t=tex["Eyelashes_Alpha"],
        al_w=1.0,
        dither_h=1.0,
        force_invis=0.0,
        rmin=0.65,
        rmax=0.85,
        spec=0.14,
        ns=0.0,
        dns=0.0,
        rim=0.01,
        hit_w=0.0,
        diss_w=1.0,
    )

    common = {
        "Head": mi_head,
        "Body": mi_invis,
        "Hands": mi_body,
        "Feet": mi_invis,
        "Eye": mi_eye,
        "EyeShell": mi_invis,
        "Eyelashes": mi_lash,
    }

    # The transparent corneal shell and waterline are kept in the skeleton. Both eye
    # surfaces use the integrated wet-eye shader. The lashes also have a dedicated alpha.
    def strands(slot, name, key):
        tint = tuple(
            c / (0.755 if slot != "Fur" else 1.87 if key == "winter_wolf" else 1.156)
            for c in linear(color(slot, key))
        )
        return pbr_mi(
            name,
            tint=tint,
            bc_t=tex["Strand_BC"],
            n_t=tex["Strand_Normal_DX"],
            r_t=tex["Strand_Roughness"],
            al_t=tex["Strand_Alpha"],
            ao_t=tex["Strand_AO"],
            al_w=1.0,
            dither_h=1.0,
            fibre_mode=2.0 if slot in ("Hair", "Beard") else 1.0,
            ao_s=0.40,
            rmin=0.44,
            rmax=0.75,
            spec=0.125,
            ns=0.55,
            dns=0.0,
            rim=0.009,
            rim_exp=3.6,
            rim_col=(0.39, 0.31, 0.24),
            hit_w=0.49 if slot == "Fur" else 0.65,
            shadow_lift=0.0,
        )

    for slot in HAIR_COLOR:
        common[slot] = strands(slot, "MI_Huntsman_" + slot + "_Shared", "classic")
    results = {}
    needed = {k for group in slots.values() for k in group} - set(common)
    for key, skin in DATA["skins"].items():
        mats = dict(common)
        for slot in sorted(needed):
            name = f"MI_Huntsman_{key}_{slot}"
            if slot == "Fur":
                mats[slot] = strands(slot, name, key)
                continue
            group, _, lo, hi, metal = FINISHES[slot]
            tint = tuple(
                c
                / (
                    0.314
                    if slot.startswith("Slate")
                    else 1.32
                    if slot == "Pelt"
                    else 0.815
                    if slot in ("Tunic", "Linen", "Horn", "Thread", "Seam", "Braid", "Vest")
                    else 0.793
                    if slot in ("Coat", "Felt", "Drape")
                    else 0.383
                    if slot == "Boot" and key == "winter_wolf"
                    else 0.704
                )
                for c in linear(color(slot, key))
            )
            is_stone = slot.startswith("Slate")
            mats[slot] = pbr_mi(
                name,
                tint=tint,
                bc_t=tex[group + "_BC"],
                n_t=tex[group + "_Normal_DX"],
                r_t=tex[group + "_Roughness"],
                ao_t=tex[group + "_AO"],
                rmin=lo,
                rmax=hi,
                met=metal,
                contact=0.0 if is_stone else 0.83,
                spec=0.35 if metal else 0.28,
                ns=0.68 if group == "Wool" else 0.29 if group == "Fleece" else 0.73,
                dns=0.0,
                ao_s=0.58,
                rim=0.023 if metal else 0.014,
                hit_w=0.0 if is_stone else 0.96,
                diss_w=0.0 if is_stone else 1.0,
                ped_scorch_w=1.0 if is_stone else 0.0,
            )
        results[key] = dict(
            materials={k: [mats[slot] for slot in each] for k, each in slots.items()},
            hidden_parts=skin["hiddenParts"],
            props=[("Axe", "SM_Huntsman_Axe", "Socket_HandR_Axe")],
        )
    return results
