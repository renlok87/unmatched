"""Local Unreal 5.9 PBR and Burley graphs, including masked hair and per-component combat data."""

import json
import unreal as u
import modular_common_ue5 as mc
from ensemble import ROOT, MATS, MIS, TEXTURES, instance

PBR = "M_BruceLeePBR_V2"
SKIN = "M_BruceLeeSkin_SSS"
LOOK = json.loads((ROOT / "contract/lookdev_bible.json").read_text(encoding="utf8"))
PROFILE = LOOK["skin"]["profile"]


def burley():
    mc.ensure_dir(MATS)
    path = MATS + "/" + PROFILE
    profile = (
        u.load_asset(path)
        if mc.EAL.does_asset_exist(path)
        else mc.AT.create_asset(PROFILE, MATS, u.SubsurfaceProfile, u.SubsurfaceProfileFactory())
    )
    cfg = profile.get_editor_property("settings")
    for key, value in {
        "enable_burley": LOOK["skin"]["burley"],
        "enable_mean_free_path": True,
        "mean_free_path_color": u.LinearColor(0.64, 0.204, 0.092, 1),
        "mean_free_path_distance": 0.16,
        "scatter_radius": LOOK["skin"]["scatter_radius"],
        "scattering_distribution": 0.42,
        "roughness0": 0.94,
        "roughness1": 1.35,
        "lobe_mix": 0.22,
        "ior": LOOK["skin"]["ior"],
        "normal_scale": 1.0,
        "world_unit_scale": 0.10,
        "extinction_scale": 16.0,
        "subsurface_color": u.LinearColor(0.55, 0.24, 0.12, 1),
        "falloff_color": u.LinearColor(0.86, 0.29, 0.16, 1),
        "surface_albedo": u.LinearColor(1, 1, 1, 1),
        "tint": u.LinearColor(1, 1, 1, 1),
        "transmission_tint_color": u.LinearColor(0.29, 0.074, 0.032, 1),
    }.items():
        cfg.set_editor_property(key, value)
    profile.set_editor_property("settings", cfg)
    mc.save_asset(profile)
    return profile


# Output one emissive field and a common mask. Both masters read the same native CPD channels.
COMBAT = r"""
float3 albedo=Base.rgb;
float edge=pow(1-saturate(dot(normalize(Parameters.CameraVector),normalize(Parameters.WorldNormal))),2.7);
float3 light=Base.rgb*Glow+Sheen*edge*float3(.59,.61,.68)+Lift*Base.rgb;
if (Fibre>.001) {
    // Orthogonal to the card tangent, the bitangent follows the hair from root to tip.
    float3 fibreAxis=normalize(Parameters.TangentToWorld[1].xyz);
    float3 v=normalize(Parameters.CameraVector);
    float incidence=dot(fibreAxis,v);
    float band=pow(saturate(1-abs(incidence-.17)),7.);
    float secondary=pow(saturate(1-abs(incidence+.52)),12.);
    float strands=saturate(dot(Base.rgb,float3(6,15,4)));
    float top=saturate(dot(normalize(Parameters.WorldNormal),float3(.10,-.22,.96)));
    float grazing=smoothstep(.38,.84,v.z)*(.045+.105*top)*(.42+.58*band);
    light+=float3(.91,.94,1)*Fibre*strands*(.013*top+.085*band+.038*secondary+grazing);
}
float flash=saturate(Hit*HitWeight);
albedo=lerp(albedo,albedo*float3(.55,.058,.066)+float3(.046,.005,.006),flash);
light+=float3(2.1,.067,.023)*flash*(.026+edge*1.16);
float cut=1;
float burn=saturate(Dissolve*BurnWeight);
if (burn>.00001) {
    float3 q=(World.xyz-Origin.xyz)/max(.025,length(Axis.xyz));
    q.z-=21;
    float noise=0;
    float amp=.60;
    float3 p=q*.108;
    for(int octave=0;octave<4;octave++){
        float3 cell=floor(p);
        float3 f=frac(p); f=f*f*(3-2*f);
        float4 h=dot(cell,float3(1,57,113))+float4(0,1,57,58);
        float4 s0=frac(sin(h)*43758.5453);
        float4 s1=frac(sin(h+113)*43758.5453);
        float4 z=lerp(s0,s1,f.z);
        noise+=amp*lerp(lerp(z.x,z.y,f.x),lerp(z.z,z.w,f.x),f.y);
        p=p*2.11+5.55; amp*=.48;
    }
    float height=saturate((q.z+.127*q.y-.072*q.x)/173);
    float contour=height*.81+noise*.19-burn*1.14+.037;
    float fade=frac(52.982*frac(dot(Screen.xy*float2(1920,1080),float2(.06711,.005837))))-burn;
    float d=lerp(fade,contour,step(.5,Style));
    cut=step(0,d);
    float facing=(Parameters.TwoSidedSign>0)?1:.06;
    float heat=step(.5,Style)*facing;
    albedo*=lerp(1,.028,(1-smoothstep(0,.17,d))*step(.5,Style));
    light+=heat*(float3(5.4,1.26,.066)*(1-smoothstep(.0,.022,d))
          +float3(3.6,.26,.007)*(1-smoothstep(.0,.115,d))*pow(saturate(noise),3.5));
}
float dither=frac(dot(floor(Screen.xy*float2(2048.,1920.)),float2(.75488,.56984)));
float coverage=lerp(1,Opacity,MaskWeight);
OutMask=cut*(1-Hidden)*saturate(coverage+(dither-.5)*HairDither*.29);
OutLight=light;
return albedo;
"""


def master(tex, profile=None):
    modes = u.MaterialShadingModel
    model = modes.MSM_SUBSURFACE_PROFILE if profile else modes.MSM_DEFAULT_LIT
    m = mc.begin_mat(
        MATS,
        SKIN if profile else PBR,
        two_sided=True,
        blend_mode=u.BlendMode.BLEND_MASKED,
        shading_model=model,
    )
    m.set_editor_property("opacity_mask_clip_value", 0.34)
    if profile:
        m.set_editor_property("subsurface_profile", profile)
    g = mc.MatGraph(m)
    ct = u.CustomMaterialOutputType
    mp = u.MaterialProperty
    st = u.MaterialSamplerType
    scalar = {}
    defaults = {
        "NormalStrength": 1.0,
        "DetailStrength": 0.0,
        "DetailTile": 3.0,
        "RoughMin": 0.48,
        "RoughMax": 0.77,
        "Specular": 0.16,
        "Metallic": 0.0,
        "AOStrength": 0.52,
        "ColorWeight": 1.0,
        "ForceInvisible": 0.0,
        "AlphaMaskWeight": 0.0,
        "DitherHair": 0.0,
        "HitTintWeight": 1.0,
        "DissolveWeight": 1.0,
        "RimSheen": 0.009,
        "ShadowLift": 0.0,
        "Glow": 0.0,
        "SkinWarmth": 0.0,
        "EyeCorneaMode": 0.0,
        "FibreGlint": 0.0,
    }
    for i, (key, v) in enumerate(defaults.items()):
        scalar[key] = g.scalar(key, v, -985, i * 108 - 970)
    uv = g.uv(0, -1830, -235)
    uv_detail = g.uv(1, -1830, 714)
    mul = g.expr(u.MaterialExpressionMultiply, -1490, 772)
    g.conn(uv_detail, "", mul, "A")
    g.conn(scalar["DetailTile"], "", mul, "B")
    samplers = {}
    for i, (key, label, mode) in enumerate(
        [
            ("BaseColorTex", "Tracksuit_BC", st.SAMPLERTYPE_COLOR),
            ("NormalTex", "Tracksuit_Normal_DX", st.SAMPLERTYPE_NORMAL),
            ("RoughTex", "Tracksuit_Roughness", st.SAMPLERTYPE_MASKS),
            ("AOTex", "Tracksuit_AO", st.SAMPLERTYPE_MASKS),
            ("AlphaMaskTex", "Hair_Opacity", st.SAMPLERTYPE_MASKS),
            ("DetailNormal", "Knit_Normal_DX", st.SAMPLERTYPE_NORMAL),
        ]
    ):
        node = g.tex2d(key, mode, tex[label], -1290, -1170 + i * 360)
        g.conn(mul if key == "DetailNormal" else uv, "", node, "UVs")
        samplers[key] = node
    tint = g.vector("BaseColorTint", (1, 1, 1, 1), -987, -1200)

    def code(label, body, inputs, kind, x, y, extra=None):
        node = g.custom(label, kind, tuple(inputs), body, x, y, add_outputs=extra)
        for pin, src in inputs.items():
            if isinstance(src, tuple):
                g.conn(src[0], src[1], node, pin)
            else:
                g.conn(src, "", node, pin)
        return node

    base = code(
        "Bruce surface",
        """
      float3 c=lerp(float3(1,1,1),Color.rgb,Weight)*Tint.rgb;
      c*=lerp(1,AO,Occlusion*.42);
      c*=lerp(float3(1,1,1),float3(1.055,.952,.90),Warm);
      return saturate(c*(1-.035*Cornea));
    """,
        {
            "Color": (samplers["BaseColorTex"], "RGB"),
            "Tint": (tint, "RGB"),
            "Weight": scalar["ColorWeight"],
            "AO": (samplers["AOTex"], "R"),
            "Occlusion": scalar["AOStrength"],
            "Warm": scalar["SkinWarmth"],
            "Cornea": scalar["EyeCorneaMode"],
        },
        ct.CMOT_FLOAT3,
        -430,
        -820,
    )
    normal = code(
        "Weave and pore normal",
        """
      float3 n=normalize(float3(Coarse.xy*Strength,max(.08,Coarse.z)));
      float3 t=n+float3(0,0,1);
      float3 b=normalize(float3(-Fine.xy*Amount,max(.08,Fine.z)));
      return normalize(t*dot(t,b)/max(.01,t.z)-b);
    """,
        {
            "Coarse": (samplers["NormalTex"], "RGB"),
            "Fine": (samplers["DetailNormal"], "RGB"),
            "Strength": scalar["NormalStrength"],
            "Amount": scalar["DetailStrength"],
        },
        ct.CMOT_FLOAT3,
        -430,
        -530,
    )
    g.prop(normal, "", mp.MP_NORMAL)
    rough = code(
        "Specular breakup",
        "return lerp(Low,High,saturate(SampleRough));",
        {"Low": scalar["RoughMin"], "High": scalar["RoughMax"], "SampleRough": (samplers["RoughTex"], "R")},
        ct.CMOT_FLOAT1,
        -430,
        -270,
    )
    g.prop(rough, "", mp.MP_ROUGHNESS)
    g.prop(scalar["Metallic"], "", mp.MP_METALLIC)
    g.prop(scalar["Specular"], "", mp.MP_SPECULAR)
    ao = code(
        "Contact shadow",
        "return lerp(1,Occ,Gain);",
        {"Occ": (samplers["AOTex"], "R"), "Gain": scalar["AOStrength"]},
        ct.CMOT_FLOAT1,
        -440,
        -30,
    )
    g.prop(ao, "", mp.MP_AMBIENT_OCCLUSION)
    if profile:
        g.prop(g.scalar("SSSOpacity", 0.94, -368, 1070), "", mp.MP_OPACITY)
    up = g.expr(u.MaterialExpressionConstant3Vector, -331, 525)
    up.set_editor_property("constant", u.LinearColor(0, 0, 1, 0))
    xf = g.expr(u.MaterialExpressionTransform, -121, 525)
    xf.set_editor_property(
        "transform_source_type", u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL
    )
    xf.set_editor_property("transform_type", u.MaterialVectorCoordTransform.TRANSFORM_WORLD)
    g.conn(up, "", xf, "")
    combat = code(
        "Bruce Lee contact and ash",
        COMBAT,
        {
            "Base": base,
            "Opacity": (samplers["AlphaMaskTex"], "R"),
            "Fibre": scalar["FibreGlint"],
            "Glow": scalar["Glow"],
            "Lift": scalar["ShadowLift"],
            "Sheen": scalar["RimSheen"],
            "Hit": g.cpd_scalar("CPD_HitTint", LOOK["cpd"]["HitTint"], 76, 18),
            "HitWeight": scalar["HitTintWeight"],
            "Dissolve": g.cpd_scalar("CPD_Dissolve", LOOK["cpd"]["Dissolve"], 76, 124),
            "BurnWeight": scalar["DissolveWeight"],
            "Style": g.cpd_scalar("CPD_DissolveStyle", LOOK["cpd"]["DissolveStyle"], 76, 230),
            "World": g.expr(u.MaterialExpressionWorldPosition, 90, 320),
            "Origin": g.expr(u.MaterialExpressionActorPositionWS, 90, 421),
            "Axis": xf,
            "Screen": g.expr(u.MaterialExpressionScreenPosition, 90, 648),
            "MaskWeight": scalar["AlphaMaskWeight"],
            "HairDither": scalar["DitherHair"],
            "Hidden": scalar["ForceInvisible"],
        },
        ct.CMOT_FLOAT3,
        487,
        -400,
        [("OutLight", ct.CMOT_FLOAT3), ("OutMask", ct.CMOT_FLOAT1)],
    )
    g.prop(combat, "", mp.MP_BASE_COLOR)
    g.prop(combat, "OutLight", mp.MP_EMISSIVE_COLOR)
    g.prop(combat, "OutMask", mp.MP_OPACITY_MASK)
    mc.MEL.recompile_material(m)
    mc.save_asset(m)
    return m


def swatch(hex_value):
    return tuple((v / 255) ** 2.2 for v in bytes.fromhex(hex_value.strip("#")))


def instances(tex):
    profile = burley()
    pbr = master(tex)
    skin = master(tex, profile)
    made = {}

    def make(
        slot,
        base="Cotton",
        tint=(1.0, 1.0, 1.0),
        rough=(0.62, 0.91),
        spec=0.12,
        normal=0.68,
        detail="Knit",
        strength=0.13,
        tile=3.0,
        weight=1.0,
        mask=None,
        dermal=False,
        **params,
    ):
        if isinstance(tint, str):
            tint = swatch(tint)
        maps = {
            "BaseColorTex": tex[base + "_BC"],
            "NormalTex": tex[base + "_Normal_DX"],
            "RoughTex": tex[base + "_Roughness"],
            "AOTex": tex[base + "_AO"],
            "DetailNormal": tex[detail + "_Normal_DX"],
        }
        if mask:
            maps["AlphaMaskTex"] = tex[mask + "_Opacity"]
        if slot == "BodyScar":
            maps["BaseColorTex"] = tex["BodyScar_BC"]
        settings = {
            "RoughMin": rough[0],
            "RoughMax": rough[1],
            "Specular": spec,
            "NormalStrength": normal,
            "DetailStrength": strength,
            "DetailTile": tile,
            "ColorWeight": weight,
            "AlphaMaskWeight": 1.0 if mask else 0.0,
            **params,
        }
        mi = mc.make_mi(
            MIS,
            instance(slot).split("/")[-1],
            skin if dermal else pbr,
            vectors={"BaseColorTint": (*tint, 1)},
            scalars=settings,
            textures=maps,
        )
        made[slot] = mi

    make("InvisibleMask", ForceInvisible=1.0, HitTintWeight=0.0, DissolveWeight=0.0)
    for k in ("Head", "Body", "BodyScar"):
        h = k == "Head"
        make(
            k,
            "Head" if h else "Body",
            (0.573, 0.541, 0.546),
            LOOK["skin"]["face_roughness" if h else "roughness"],
            LOOK["skin"]["specular"],
            1.75 if h else 1.77,
            "Dermal",
            0.84 if h else 0.91,
            0.49 if h else 1.17,
            dermal=True,
            SkinWarmth=0.20,
            AOStrength=0.54,
            SSSOpacity=0.94,
            RimSheen=0.006,
        )
    make(
        "Eye",
        "Eye",
        (0.98, 0.95, 0.92),
        LOOK["eye"]["roughness"],
        LOOK["eye"]["specular"],
        0.5,
        strength=0.0,
        EyeCorneaMode=1.0,
        ShadowLift=LOOK["eye"]["shadow_lift"],
        RimSheen=0.0,
        HitTintWeight=0.1,
    )
    make("Edge", "Eye", "#835049", (0.19, 0.34), 0.21, 0.10, strength=0.0, weight=0.0, RimSheen=0.0)
    make(
        "Lashes",
        "Lashes",
        (0.18, 0.17, 0.16),
        (0.56, 0.82),
        0.105,
        0.12,
        detail="Lashes",
        strength=0.0,
        mask="Lashes",
        DitherHair=0.9,
        RimSheen=0.002,
    )
    for name in ("Hair", "Brows", "UpperLash", "Undercoat"):
        is_hair = name in ("Hair", "Undercoat")
        make(
            name,
            "Hair",
            ((0.386, 0.388, 0.39) if name == "Hair" else (0.196, 0.19, 0.178))
            if is_hair
            else (0.55, 0.49, 0.46),
            LOOK["strand"]["roughness"] if name == "Hair" else (0.49, 0.87),
            LOOK["strand"]["specular"] if is_hair else 0.152,
            1.22,
            detail="Hair",
            strength=0.0,
            mask="Hair",
            DitherHair=1.0,
            RimSheen=LOOK["strand"]["rim"] if is_hair else 0.005,
            FibreGlint=(1.72 if name == "Hair" else 0.81) if is_hair else 0.54,
        )
    make(
        "Tracksuit",
        "Tracksuit",
        (0.61, 0.514, 0.78),
        (0.65, 0.90),
        0.104,
        1.07,
        "Knit",
        0.151,
        3.37,
        RimSheen=0.006,
    )
    make(
        "MandarinShirt", "MandarinShirt", (0.79, 0.795, 0.795), (0.58, 0.91), 0.117, 0.94, "Cotton", 0.27, 3.5
    )
    make(
        "KungFuPants",
        "KungFuPants",
        (2.12, 2.10, 2.13),
        (0.431, 0.775),
        0.226,
        1.06,
        "Cotton",
        0.28,
        3.8,
        RimSheen=0.059,
    )
    make("SashWeave", "Sash", (0.99, 0.99, 0.985), (0.57, 0.92), 0.11, 0.87, "Cotton", 0.18, 3.7)
    for name, base, col in (
        ("KnitGold", "Knit", "#E4B62D"),
        ("Zip", "Knit", "#946E23"),
        ("TwillRib", "Cotton", "#221F24"),
        ("Ivory", "Cotton", "#F0EBE2"),
        ("Binding", "Cotton", "#161519"),
        ("CottonEdge", "Wrap", "#CEBFA9"),
        ("Sock", "Cotton", "#EFECE4"),
        ("Edging", "Cotton", "#323033"),
        ("Wrap", "Wrap", "#E3D9CA"),
        ("SashCotton", "Cotton", "#EDE8DE"),
        ("Laces", "Cotton", "#333132"),
    ):
        if base == "Wrap":
            make(name, base, col, normal=0.35, detail="Cotton", weight=0.22, strength=0.17, tile=1.65)
        else:
            make(name, base, col, weight=0.38, strength=0.16, tile=0.75)
    make("Hardware", "Metal", "#C7A064", (0.22, 0.52), 0.34, 0.38, weight=0.31, Metallic=0.86)
    make("Grommet", "Metal", "#67635C", (0.26, 0.43), 0.36, 0.29, weight=0.23, Metallic=0.89)
    for name, tint in [
        ("Calfskin", "#1E1C1C"),
        ("Rubber", "#1C1A1B"),
        ("Foxing", "#DED5BD"),
        ("Insert", "#E1B63A"),
    ]:
        make(
            name,
            "Leather",
            tint,
            (0.31, 0.62) if name != "Rubber" else (0.54, 0.87),
            0.245,
            0.55,
            "Leather",
            0.22,
            1.8,
            weight=0.27,
            RimSheen=0.051 if name in ("Calfskin", "Rubber") else 0.009,
        )
    for name, tint in [("StoneEdge", "#645F61"), ("StoneDeck", "#777174"), ("SlateInset", "#282628")]:
        make(
            name,
            "Stone",
            tint,
            (0.55, 0.91),
            0.19,
            0.59,
            "Stone",
            0.28,
            1.2,
            weight=0.57,
            HitTintWeight=0.0,
            DissolveWeight=0.0,
            RimSheen=0.0,
        )
    for name, tint, glow in [("Heat", (1.0, 0.115, 0.008), 3.3), ("Spark", (1.0, 0.642, 0.181), 9.7)]:
        make(
            name,
            "Metal",
            tint,
            normal=0.0,
            strength=0.0,
            weight=0.0,
            Glow=glow,
            HitTintWeight=0.0,
            DissolveWeight=0.0,
        )
    return made


def textures(report):
    import hashlib

    tex = {}
    for name, sha in report["texture_sha256"].items():
        path = ROOT / "textures" / (name + ".png")
        if hashlib.sha256(path.read_bytes()).hexdigest() != sha:
            raise ValueError("Unverified texture " + name)
        label = name.removeprefix("T_BruceLee_")
        mode = "BC" if label.endswith("_BC") else ("NORMAL_DX" if label.endswith("_Normal_DX") else "LINEAR")
        obj = mc.import_texture(path, TEXTURES, name, mode)
        if label.startswith(("Head_", "Body_", "BodyScar_", "Eye_", "Hair_", "Lashes_")):
            for dim in ("address_x", "address_y"):
                obj.set_editor_property(dim, u.TextureAddress.TA_CLAMP)
            mc.save_asset(obj)
        tex[label] = obj
    return tex
