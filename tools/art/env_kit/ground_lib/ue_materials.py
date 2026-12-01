"""UE texture import, material expression graph builders, and MI parameter binding for ENV-U10 ground."""
from __future__ import annotations

from .config import (
    FALL_GRAPH_VERSION,
    FALL_MATERIAL_NAME,
    FALL_MATERIAL_PATH,
    GRAPH_TAG,
    GRAPH_VERSION,
    LAYERS,
    MATERIAL_NAME,
    MATERIAL_PATH,
    PACK_FALLBACK_COLOR,
    PACK_TEXTURES,
    ROOT,
    SEA_GRAPH_VERSION,
    SEA_MATERIAL_NAME,
    SEA_MATERIAL_PATH,
    SHA_TAG,
    pack_asset,
    split,
    u,
)
from .hlsl import (
    FALL_CORE_INPUTS,
    FALL_SCALAR_DEFAULTS,
    FALL_VECTOR_DEFAULTS,
    HLSL_ALBEDO,
    HLSL_AO,
    HLSL_BOARD_XY,
    HLSL_EMISSIVE,
    HLSL_FALL_ALBEDO,
    HLSL_FALL_EMISSIVE,
    HLSL_FALL_NORMAL,
    HLSL_FALL_OPACITY,
    HLSL_FALL_OPACITY_MASK,
    HLSL_FALL_RIPPLE_UV,
    HLSL_FALL_ROUGH,
    HLSL_FALL_SPECULAR,
    HLSL_FALL_STREAK_UV1,
    HLSL_FALL_STREAK_UV2,
    HLSL_METAL,
    HLSL_NORMAL,
    HLSL_RIPPLE_UV1,
    HLSL_RIPPLE_UV2,
    HLSL_ROUGH,
    HLSL_SEA_ALBEDO,
    HLSL_SEA_EMISSIVE,
    HLSL_SEA_NORMAL,
    HLSL_SEA_ROUGH,
    HLSL_SEA_SPECULAR,
    HLSL_SPECULAR,
    HLSL_SPLAT_UV,
    HLSL_WATER,
    HLSL_WEIGHTS,
    SCALAR_DEFAULTS,
    SEA_CORE_INPUTS,
    SEA_SCALAR_DEFAULTS,
    SEA_UV_NODES,
    SEA_VECTOR_DEFAULTS,
    VECTOR_DEFAULTS,
)


def texture_settings(key: str) -> dict:
    tcs, grp, mips = u.TextureCompressionSettings, u.TextureGroup, u.TextureMipGenSettings
    # compression first (it decides what sRGB may be), then sRGB, group, mips
    if key == "BC":
        wanted = {"compression_settings": tcs.TC_DEFAULT, "srgb": True, "lod_group": grp.TEXTUREGROUP_WORLD}
    elif key == "N":
        wanted = {"compression_settings": tcs.TC_NORMALMAP, "srgb": False,
                  "lod_group": grp.TEXTUREGROUP_WORLD_NORMAL_MAP, "flip_green_channel": False}
    elif key == "ORMH":
        wanted = {"compression_settings": tcs.TC_MASKS, "srgb": False, "lod_group": grp.TEXTUREGROUP_WORLD}
    elif key in ("Splat", "Aux"):
        wanted = {"compression_settings": tcs.TC_VECTOR_DISPLACEMENTMAP, "srgb": False,
                  "lod_group": grp.TEXTUREGROUP_WORLD, "address_x": u.TextureAddress.TA_CLAMP,
                  "address_y": u.TextureAddress.TA_CLAMP}
    else:
        raise KeyError(key)
    wanted.update({"mip_gen_settings": mips.TMGS_FROM_TEXTURE_GROUP, "never_stream": False,
                   "virtual_texture_streaming": False})
    return wanted


def settings_match(obj, wanted: dict) -> bool:
    return all(obj.get_editor_property(k) == v for k, v in wanted.items())


def describe_texture(t) -> dict:
    return {"srgb": bool(t.get_editor_property("srgb")), "compression": str(t.get_editor_property("compression_settings")),
            "lodGroup": str(t.get_editor_property("lod_group")), "sizeX": int(t.blueprint_get_size_x()),
            "sizeY": int(t.blueprint_get_size_y())}


def import_texture(source: str, sha: str, asset: str, key: str, force: bool) -> dict:
    eal = u.EditorAssetLibrary
    wanted = texture_settings(key)
    tex = u.load_asset(asset) if eal.does_asset_exist(asset) else None
    if tex is not None and not force and eal.get_metadata_tag(tex, SHA_TAG) == sha and settings_match(tex, wanted):
        return {"action": "unchanged", **describe_texture(tex)}
    action = "reimported" if tex is not None else "imported"
    folder, leaf = split(asset)
    task = u.AssetImportTask()
    task.filename = source
    task.destination_path = folder
    task.destination_name = leaf
    task.automated = True
    task.replace_existing = True
    task.save = False
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    tex = u.load_asset(asset)
    if tex is None or not isinstance(tex, u.Texture2D):
        raise RuntimeError(f"import of {source} did not produce the texture {asset}")
    for prop, value in wanted.items():
        tex.set_editor_property(prop, value)
    eal.set_metadata_tag(tex, SHA_TAG, sha)
    if not eal.save_loaded_asset(tex, False):
        raise RuntimeError(f"could not save {asset}")
    if not settings_match(tex, wanted):
        raise RuntimeError(f"{asset}: settings did not stick: {describe_texture(tex)}")
    return {"action": action, **describe_texture(tex)}


class _Graph:
    """Expression helpers of one material (MaterialEditingLibrary): nodes, parameters, Custom nodes, connections."""

    def __init__(self, material):
        self.material = material
        self.mel = u.MaterialEditingLibrary
        self.ypos = 0

    def expr(self, cls, x, y=None):
        node = self.mel.create_material_expression(self.material, cls, x, self.ypos if y is None else y)
        if node is None:
            raise RuntimeError(f"could not create {cls}")
        if y is None:
            self.ypos += 120
        return node

    def connect(self, src, out, dst, inp):
        if not self.mel.connect_material_expressions(src, out, dst, inp):
            raise RuntimeError(f"could not connect {src.get_name()}.{out or '<0>'} -> {dst.get_name()}.{inp}")

    def scalar(self, name, value):
        node = self.expr(u.MaterialExpressionScalarParameter, -2600)
        node.set_editor_property("parameter_name", name)
        node.set_editor_property("default_value", float(value))
        return node

    def vector(self, name, value):
        node = self.expr(u.MaterialExpressionVectorParameter, -2600)
        node.set_editor_property("parameter_name", name)
        node.set_editor_property("default_value", u.LinearColor(*[float(v) for v in value]))
        return node

    def custom(self, desc, out_type, inputs, code, x, y):
        node = self.expr(u.MaterialExpressionCustom, x, y)
        node.set_editor_property("description", desc)
        node.set_editor_property("output_type", out_type)
        pins = []
        for name in inputs:
            ci = u.CustomInput()
            ci.set_editor_property("input_name", name)
            pins.append(ci)
        node.set_editor_property("inputs", pins)
        node.set_editor_property("code", code)
        return node

    def sample(self, name, sampler_type, texture, source, x, y):
        node = self.expr(u.MaterialExpressionTextureSampleParameter2D, x, y)
        node.set_editor_property("parameter_name", name)
        node.set_editor_property("sampler_type", sampler_type)
        node.set_editor_property("texture", texture)  # after the sampler type: AutoSetSampleType keeps them consistent
        node.set_editor_property("sampler_source", source)
        return node

    def wire(self, node, sources: dict):
        """sources = {pin: (node, output)}"""
        for pin, (src, out) in sources.items():
            self.connect(src, out, node, pin)


def _begin_material(path: str, name: str, version: str, force: bool):
    eal = u.EditorAssetLibrary
    material = u.load_asset(path) if eal.does_asset_exist(path) else None
    if material is not None and not force and eal.get_metadata_tag(material, GRAPH_TAG) == version:
        return material, "unchanged"
    action = "rebuilt" if material is not None else "created"
    if material is None:
        material = u.AssetToolsHelpers.get_asset_tools().create_asset(name, ROOT, u.Material, u.MaterialFactoryNew())
    if material is None:
        raise RuntimeError(f"could not create {path}")
    u.MaterialEditingLibrary.delete_all_material_expressions(material)
    return material, action


def _finish_material(material, path: str, version: str) -> None:
    u.MaterialEditingLibrary.recompile_material(material)
    u.EditorAssetLibrary.set_metadata_tag(material, GRAPH_TAG, version)
    if not u.EditorAssetLibrary.save_loaded_asset(material, False):
        raise RuntimeError(f"could not save {path}")


def build_material(defaults: dict, splat_default, aux_default, ripple_default, force: bool) -> dict:
    """M_EnvGround (graph 2). defaults = {param name: texture} for the 12 layer textures (the first map's sets)."""
    material, action = _begin_material(MATERIAL_PATH, MATERIAL_NAME, GRAPH_VERSION, force)
    if action == "unchanged":
        return {"action": "unchanged", "path": MATERIAL_PATH, "graphVersion": GRAPH_VERSION}
    mel = u.MaterialEditingLibrary
    material.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    material.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    material.set_editor_property("two_sided", False)
    g = _Graph(material)
    cmot, st, ssm = u.CustomMaterialOutputType, u.MaterialSamplerType, u.SamplerSourceMode
    uv = g.expr(u.MaterialExpressionTextureCoordinate, -2600)
    uv.set_editor_property("coordinate_index", 0)
    t = g.expr(u.MaterialExpressionTime, -2600)
    strip = g.vector("GroundStrip", (-820.0, -560.0, 1640.0, 1030.0))
    rect = g.vector("SplatRect", (-820.0, -560.0, 1640.0, 1030.0))
    board = g.custom("GroundBoardXY", cmot.CMOT_FLOAT2, ("UV", "Strip"), HLSL_BOARD_XY, -2200, 0)
    g.wire(board, {"UV": (uv, ""), "Strip": (strip, "RGBA")})
    splat_uv = g.custom("GroundSplatUV", cmot.CMOT_FLOAT2, ("P", "Rect"), HLSL_SPLAT_UV, -1900, -300)
    g.wire(splat_uv, {"P": (board, ""), "Rect": (rect, "RGBA")})
    splat = g.sample("Splat", st.SAMPLERTYPE_LINEAR_COLOR, splat_default, ssm.SSM_CLAMP_WORLD_GROUP_SETTINGS, -1600, -300)
    g.connect(splat_uv, "", splat, "UVs")
    aux = g.sample("Aux", st.SAMPLERTYPE_LINEAR_COLOR, aux_default, ssm.SSM_CLAMP_WORLD_GROUP_SETTINGS, -1600, -520)
    g.connect(splat_uv, "", aux, "UVs")
    samples = {}
    for i in range(LAYERS):
        tile = g.scalar(f"L{i}_TileUU", 200.0)
        div = g.expr(u.MaterialExpressionDivide, -1900, 200 + 700 * i)
        g.connect(board, "", div, "A")
        g.connect(tile, "", div, "B")
        for k, (stype, dy) in {"BC": (st.SAMPLERTYPE_COLOR, 0), "N": (st.SAMPLERTYPE_NORMAL, 220),
                               "ORMH": (st.SAMPLERTYPE_MASKS, 440)}.items():
            node = g.sample(f"L{i}_{k}", stype, defaults[f"L{i}_{k}"], ssm.SSM_WRAP_WORLD_GROUP_SETTINGS, -1600,
                            200 + 700 * i + dy)
            g.connect(div, "", node, "UVs")
            samples[(i, k)] = node
    s = {name: g.scalar(name, SCALAR_DEFAULTS[name]) for name in SCALAR_DEFAULTS}
    v = {name: g.vector(name, VECTOR_DEFAULTS[name]) for name in VECTOR_DEFAULTS}
    tints = [g.vector(f"L{i}_Tint", (1.0, 1.0, 1.0, 1.0)) for i in range(LAYERS)]
    accent_color = g.vector("AccentColor", (0.87, 0.4, 0.51, 1.0))
    night_tint = g.vector("NightTint", (0.9317, 1.0042, 1.1595, 1.0))

    weights = g.custom("GroundWeights", cmot.CMOT_FLOAT4, ("Splat", "H1", "H2", "H3", "B1", "B2", "B3", "Contrast"),
                       HLSL_WEIGHTS, -1100, -300)
    g.connect(splat, "RGBA", weights, "Splat")
    for i in (1, 2, 3):
        g.connect(samples[(i, "ORMH")], "A", weights, f"H{i}")
        g.connect(s[f"L{i}_HeightBlend"], "", weights, f"B{i}")
    g.connect(s["HeightContrast"], "", weights, "Contrast")

    water = g.custom("GroundWater", cmot.CMOT_FLOAT4, ("Aux", "P", "Time", "WaterPan", "WaterRipple", "WaterFoam"),
                     HLSL_WATER, -1100, -600)
    g.wire(water, {"Aux": (aux, "RGBA"), "P": (board, ""), "Time": (t, ""), "WaterPan": (v["WaterPan"], "RGBA"),
                   "WaterRipple": (v["WaterRipple"], "RGBA"), "WaterFoam": (v["WaterFoam"], "RGBA")})
    ripple = {}
    for idx, code in ((1, HLSL_RIPPLE_UV1), (2, HLSL_RIPPLE_UV2)):
        ruv = g.custom(f"GroundRippleUV{idx}", cmot.CMOT_FLOAT2, ("P", "Time", "WaterPan", "WaterRipple"), code,
                       -1900, -900 - 220 * idx)
        g.wire(ruv, {"P": (board, ""), "Time": (t, ""), "WaterPan": (v["WaterPan"], "RGBA"),
                     "WaterRipple": (v["WaterRipple"], "RGBA")})
        node = g.sample("WaterRippleN", st.SAMPLERTYPE_NORMAL, ripple_default, ssm.SSM_WRAP_WORLD_GROUP_SETTINGS,
                        -1600, -900 - 220 * idx)
        g.connect(ruv, "", node, "UVs")
        ripple[idx] = node

    albedo_inputs = (["W"] + [f"C{i}" for i in range(LAYERS)] + [f"T{i}" for i in range(LAYERS)]
                     + ["P", "Accent", "AccentColor", "AccentOpacity", "AccentCarpet", "PetalSizeUU", "MacroStrength",
                        "MacroScaleUU", "LayerMacro", "LayerMacroScaleUU", "Edge", "EdgeTint", "Water", "WaterColor",
                        "WaterFoam", "NightEV", "NightSaturation", "NightTint"])
    albedo = g.custom("GroundAlbedo", cmot.CMOT_FLOAT3, albedo_inputs, HLSL_ALBEDO, -600, -300)
    g.connect(weights, "", albedo, "W")
    for i in range(LAYERS):
        g.connect(samples[(i, "BC")], "RGB", albedo, f"C{i}")
        g.connect(tints[i], "RGBA", albedo, f"T{i}")
    g.wire(albedo, {"P": (board, ""), "Accent": (splat, "A"), "AccentColor": (accent_color, "RGB"),
                    "Edge": (aux, "B"), "Water": (water, ""), "NightTint": (night_tint, "RGB")})
    for name in ("AccentOpacity", "AccentCarpet", "PetalSizeUU", "MacroStrength", "MacroScaleUU", "LayerMacroScaleUU",
                 "NightEV", "NightSaturation"):
        g.connect(s[name], "", albedo, name)
    for name in ("LayerMacro", "EdgeTint", "WaterColor", "WaterFoam"):
        g.connect(v[name], "RGBA", albedo, name)
    mel.connect_material_property(albedo, "", u.MaterialProperty.MP_BASE_COLOR)

    normal = g.custom("GroundNormal", cmot.CMOT_FLOAT3,
                      ["W"] + [f"N{i}" for i in range(LAYERS)]
                      + ["NormalStrength", "LayerNormal", "Water", "R1", "R2", "WaterSurface"], HLSL_NORMAL, -600, 300)
    g.connect(weights, "", normal, "W")
    for i in range(LAYERS):
        g.connect(samples[(i, "N")], "RGB", normal, f"N{i}")
    g.wire(normal, {"NormalStrength": (s["NormalStrength"], ""), "LayerNormal": (v["LayerNormal"], "RGBA"),
                    "Water": (water, ""), "R1": (ripple[1], "RGB"), "R2": (ripple[2], "RGB"),
                    "WaterSurface": (v["WaterSurface"], "RGBA")})
    mel.connect_material_property(normal, "", u.MaterialProperty.MP_NORMAL)

    orm_pins = ["W"] + [f"M{i}" for i in range(LAYERS)]
    for desc, code, prop, y in (("GroundAO", HLSL_AO, u.MaterialProperty.MP_AMBIENT_OCCLUSION, 600),
                                ("GroundMetallic", HLSL_METAL, u.MaterialProperty.MP_METALLIC, 900)):
        node = g.custom(desc, cmot.CMOT_FLOAT1, orm_pins, code, -600, y)
        g.connect(weights, "", node, "W")
        for i in range(LAYERS):
            g.connect(samples[(i, "ORMH")], "RGB", node, f"M{i}")
        mel.connect_material_property(node, "", prop)
    rough = g.custom("GroundRoughness", cmot.CMOT_FLOAT1,
                     orm_pins + ["Accent", "AccentOpacity", "AccentRoughness", "PetalSizeUU", "LayerRoughMin",
                                 "LayerRoughScale", "Edge", "EdgeTint", "EdgeRoughness", "Water", "WaterSurface"],
                     HLSL_ROUGH, -600, 750)
    g.connect(weights, "", rough, "W")
    for i in range(LAYERS):
        g.connect(samples[(i, "ORMH")], "RGB", rough, f"M{i}")
    g.wire(rough, {"Accent": (splat, "A"), "Edge": (aux, "B"), "Water": (water, "")})
    for name in ("AccentOpacity", "AccentRoughness", "PetalSizeUU", "EdgeRoughness"):
        g.connect(s[name], "", rough, name)
    for name in ("LayerRoughMin", "LayerRoughScale", "EdgeTint", "WaterSurface"):
        g.connect(v[name], "RGBA", rough, name)
    mel.connect_material_property(rough, "", u.MaterialProperty.MP_ROUGHNESS)
    spec = g.custom("GroundSpecular", cmot.CMOT_FLOAT1, ("W", "LayerSpecular", "Water", "WaterSurface"), HLSL_SPECULAR,
                    -600, 1050)
    g.wire(spec, {"W": (weights, ""), "LayerSpecular": (v["LayerSpecular"], "RGBA"), "Water": (water, ""),
                  "WaterSurface": (v["WaterSurface"], "RGBA")})
    mel.connect_material_property(spec, "", u.MaterialProperty.MP_SPECULAR)
    emis = g.custom("GroundEmissive", cmot.CMOT_FLOAT3,
                    ("Water", "WaterColor", "WaterSurface", "NightEV", "NightSaturation", "NightTint"), HLSL_EMISSIVE,
                    -600, 1200)
    g.wire(emis, {"Water": (water, ""), "WaterColor": (v["WaterColor"], "RGBA"),
                  "WaterSurface": (v["WaterSurface"], "RGBA"), "NightEV": (s["NightEV"], ""),
                  "NightSaturation": (s["NightSaturation"], ""), "NightTint": (night_tint, "RGB")})
    mel.connect_material_property(emis, "", u.MaterialProperty.MP_EMISSIVE_COLOR)

    _finish_material(material, MATERIAL_PATH, GRAPH_VERSION)
    return {"action": action, "path": MATERIAL_PATH, "graphVersion": GRAPH_VERSION,
            "expressions": int(mel.get_num_material_expressions(material)),
            "textureParams": sorted(str(n) for n in mel.get_texture_parameter_names(material))}


def sampler_type_for(texture):
    """UE: the material sampler type that matches a texture's compression / sRGB (a mismatch fails the compile)."""
    st, tcs = u.MaterialSamplerType, u.TextureCompressionSettings
    cs = texture.get_editor_property("compression_settings")
    srgb = bool(texture.get_editor_property("srgb"))

    def is_(name):
        return getattr(tcs, name, None) is not None and cs == getattr(tcs, name)
    if is_("TC_NORMALMAP"):
        return st.SAMPLERTYPE_NORMAL
    if is_("TC_MASKS"):
        return st.SAMPLERTYPE_MASKS
    if is_("TC_GRAYSCALE"):
        return st.SAMPLERTYPE_GRAYSCALE if srgb else st.SAMPLERTYPE_LINEAR_GRAYSCALE
    if is_("TC_ALPHA"):
        return st.SAMPLERTYPE_ALPHA
    return st.SAMPLERTYPE_COLOR if srgb else st.SAMPLERTYPE_LINEAR_COLOR


def load_pack(ripple) -> tuple[dict, dict]:
    """UE: ({param: texture}, {param: 'pack' | 'fallback'}) - the pack texture, else the ripple normal (normal slots) or
    the engine default texture (colour slots)."""
    eal = u.EditorAssetLibrary
    tex, src = {}, {}
    for param, (_name, kind) in PACK_TEXTURES.items():
        path = pack_asset(param)
        t = u.load_asset(path) if eal.does_asset_exist(path) else None
        if t is not None:
            tex[param], src[param] = t, "pack"
        else:
            tex[param] = ripple if kind == "normal" else u.load_asset(PACK_FALLBACK_COLOR)
            src[param] = "fallback"
    return tex, src


def _translucent_lit(material) -> dict:
    """Lit translucent with per-pixel surface lighting (the sheet takes the key light and its specular like an opaque
    surface; the volumetric default reads flat). Engine-version dependent names are reported, not assumed."""
    material.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    flags = {}
    tlm = getattr(getattr(u, "TranslucencyLightingMode", None), "TLM_SURFACE_PER_PIXEL_LIGHTING", None)
    if tlm is not None:
        try:
            material.set_editor_property("translucency_lighting_mode", tlm)
            flags["translucencyLightingMode"] = "TLM_SURFACE_PER_PIXEL_LIGHTING"
        except Exception as exc:  # noqa: BLE001 - engine-version dependent
            flags["translucencyLightingMode"] = f"n/a ({type(exc).__name__}: {exc})"
    else:
        flags["translucencyLightingMode"] = "n/a (enum missing: engine default)"
    return flags


def build_waterfall_material(ripple_default, streak_default, force: bool) -> dict:
    material, action = _begin_material(FALL_MATERIAL_PATH, FALL_MATERIAL_NAME, FALL_GRAPH_VERSION, force)
    if action == "unchanged":
        return {"action": "unchanged", "path": FALL_MATERIAL_PATH, "graphVersion": FALL_GRAPH_VERSION}
    mel = u.MaterialEditingLibrary
    material.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    flags = _translucent_lit(material)
    material.set_editor_property("opacity_mask_clip_value", 0.5)  # the masked MI override (falls[].blend 'masked')
    material.set_editor_property("two_sided", True)
    g = _Graph(material)
    cmot, ssm = u.CustomMaterialOutputType, u.SamplerSourceMode
    uv = g.expr(u.MaterialExpressionTextureCoordinate, -2000)
    uv.set_editor_property("coordinate_index", 0)
    t = g.expr(u.MaterialExpressionTime, -2000)
    s = {name: g.scalar(name, val) for name, val in FALL_SCALAR_DEFAULTS.items()}
    v = {name: g.vector(name, val) for name, val in FALL_VECTOR_DEFAULTS.items()}
    src = {"UV": (uv, ""), "Time": (t, ""), "NightEV": (s["NightEV"], ""),
           "NightSaturation": (s["NightSaturation"], ""), "NightTint": (v["NightTint"], "RGB")}
    for name in ("FallCard", "FallFlow", "FallSpill", "FallLook", "FallTex", "WaterColor", "WaterFoam", "FallShade"):
        src[name] = (v[name], "RGBA")
    streak_type = sampler_type_for(streak_default)
    for idx, code in ((1, HLSL_FALL_STREAK_UV1), (2, HLSL_FALL_STREAK_UV2)):
        suv = g.custom(f"FallStreakUV{idx}", cmot.CMOT_FLOAT2, ("UV", "Time", "FallCard", "FallFlow", "FallTex"), code,
                       -1500, 1100 + 220 * idx)
        g.wire(suv, {k: src[k] for k in ("UV", "Time", "FallCard", "FallFlow", "FallTex")})
        node = g.sample("FallStreakTex", streak_type, streak_default, ssm.SSM_WRAP_WORLD_GROUP_SETTINGS, -1200,
                        1100 + 220 * idx)
        g.connect(suv, "", node, "UVs")
        src["StreakA" if idx == 1 else "StreakB"] = (node, "RGBA")
    nodes = {}
    for desc, code, out_type, extra, y in (
            ("FallAlbedo", HLSL_FALL_ALBEDO, cmot.CMOT_FLOAT3, (), -300),
            ("FallEmissive", HLSL_FALL_EMISSIVE, cmot.CMOT_FLOAT3, ("FallShade",), 0),
            ("FallOpacity", HLSL_FALL_OPACITY, cmot.CMOT_FLOAT1, (), 300),
            ("FallOpacityMask", HLSL_FALL_OPACITY_MASK, cmot.CMOT_FLOAT1, (), 450),
            ("FallRoughness", HLSL_FALL_ROUGH, cmot.CMOT_FLOAT1, ("FallShade",), 600)):
        pins = FALL_CORE_INPUTS + extra
        node = g.custom(desc, out_type, pins, code, -800, y)
        g.wire(node, {p_: src[p_] for p_ in pins})
        nodes[desc] = node
    ruv = g.custom("FallRippleUV", cmot.CMOT_FLOAT2, ("UV", "Time", "FallCard", "FallFlow", "RippleTileUU"),
                   HLSL_FALL_RIPPLE_UV, -1500, 900)
    g.wire(ruv, {"UV": src["UV"], "Time": src["Time"], "FallCard": src["FallCard"], "FallFlow": src["FallFlow"],
                 "RippleTileUU": (s["RippleTileUU"], "")})
    rs = g.sample("WaterRippleN", u.MaterialSamplerType.SAMPLERTYPE_NORMAL, ripple_default,
                  ssm.SSM_WRAP_WORLD_GROUP_SETTINGS, -1200, 900)
    g.connect(ruv, "", rs, "UVs")
    normal = g.custom("FallNormal", cmot.CMOT_FLOAT3, ("R", "FallShade"), HLSL_FALL_NORMAL, -800, 900)
    g.wire(normal, {"R": (rs, "RGB"), "FallShade": src["FallShade"]})
    spec = g.custom("FallSpecular", cmot.CMOT_FLOAT1, ("FallShade",), HLSL_FALL_SPECULAR, -800, 1100)
    g.wire(spec, {"FallShade": src["FallShade"]})
    mel.connect_material_property(nodes["FallAlbedo"], "", u.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(nodes["FallEmissive"], "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    mel.connect_material_property(nodes["FallOpacity"], "", u.MaterialProperty.MP_OPACITY)
    mel.connect_material_property(nodes["FallOpacityMask"], "", u.MaterialProperty.MP_OPACITY_MASK)
    mel.connect_material_property(nodes["FallRoughness"], "", u.MaterialProperty.MP_ROUGHNESS)
    mel.connect_material_property(normal, "", u.MaterialProperty.MP_NORMAL)
    mel.connect_material_property(spec, "", u.MaterialProperty.MP_SPECULAR)
    _finish_material(material, FALL_MATERIAL_PATH, FALL_GRAPH_VERSION)
    return {"action": action, "path": FALL_MATERIAL_PATH, "graphVersion": FALL_GRAPH_VERSION, "blend": "translucent",
            "flags": flags, "expressions": int(mel.get_num_material_expressions(material))}


def build_sea_material(pack_tex: dict, force: bool) -> dict:
    material, action = _begin_material(SEA_MATERIAL_PATH, SEA_MATERIAL_NAME, SEA_GRAPH_VERSION, force)
    if action == "unchanged":
        return {"action": "unchanged", "path": SEA_MATERIAL_PATH, "graphVersion": SEA_GRAPH_VERSION}
    mel = u.MaterialEditingLibrary
    material.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    material.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    material.set_editor_property("two_sided", False)
    g = _Graph(material)
    cmot, ssm = u.CustomMaterialOutputType, u.SamplerSourceMode
    uv = g.expr(u.MaterialExpressionTextureCoordinate, -2000)
    uv.set_editor_property("coordinate_index", 0)
    uv1 = g.expr(u.MaterialExpressionTextureCoordinate, -2000)
    uv1.set_editor_property("coordinate_index", 1)
    t = g.expr(u.MaterialExpressionTime, -2000)
    vc = g.expr(u.MaterialExpressionVertexColor, -2000)
    s = {name: g.scalar(name, val) for name, val in SEA_SCALAR_DEFAULTS.items()}
    v = {name: g.vector(name, val) for name, val in SEA_VECTOR_DEFAULTS.items()}
    src = {"UV": (uv, ""), "UV1": (uv1, ""), "Time": (t, ""), "VC": (vc, ""), "NightEV": (s["NightEV"], ""),
           "NightSaturation": (s["NightSaturation"], ""), "NightTint": (v["NightTint"], "RGB")}
    for name in SEA_VECTOR_DEFAULTS:
        if name != "NightTint":
            src[name] = (v[name], "RGBA")
    for i, (pin, param, code, tile) in enumerate(SEA_UV_NODES):
        uv_pins = ("UV", "Time", "SeaTile", "SeaFlow", tile)
        node_uv = g.custom(f"Sea{pin}UV", cmot.CMOT_FLOAT2, uv_pins, code, -1500, 900 + 220 * i)
        g.wire(node_uv, {k: src[k] for k in uv_pins})
        tex = pack_tex[param]
        node = g.sample(param, sampler_type_for(tex), tex, ssm.SSM_WRAP_WORLD_GROUP_SETTINGS, -1200, 900 + 220 * i)
        g.connect(node_uv, "", node, "UVs")
        src[pin] = (node, "RGB" if pin in ("NA", "NB") else "RGBA")
    nodes = {}
    for desc, code, out_type, extra, y in (
            ("SeaAlbedo", HLSL_SEA_ALBEDO, cmot.CMOT_FLOAT3, (), -300),
            ("SeaEmissive", HLSL_SEA_EMISSIVE, cmot.CMOT_FLOAT3, ("SeaShade",), 0),
            ("SeaRoughness", HLSL_SEA_ROUGH, cmot.CMOT_FLOAT1, ("SeaShade",), 300),
            ("SeaSpecular", HLSL_SEA_SPECULAR, cmot.CMOT_FLOAT1, ("SeaShade",), 600)):
        pins = SEA_CORE_INPUTS + extra
        node = g.custom(desc, out_type, pins, code, -800, y)
        g.wire(node, {p_: src[p_] for p_ in pins})
        nodes[desc] = node
    normal = g.custom("SeaNormal", cmot.CMOT_FLOAT3, ("NA", "NB", "SeaShade", "VC"), HLSL_SEA_NORMAL, -800, 900)
    g.wire(normal, {k: src[k] for k in ("NA", "NB", "SeaShade", "VC")})
    mel.connect_material_property(nodes["SeaAlbedo"], "", u.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(nodes["SeaEmissive"], "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    mel.connect_material_property(nodes["SeaRoughness"], "", u.MaterialProperty.MP_ROUGHNESS)
    mel.connect_material_property(nodes["SeaSpecular"], "", u.MaterialProperty.MP_SPECULAR)
    mel.connect_material_property(normal, "", u.MaterialProperty.MP_NORMAL)
    _finish_material(material, SEA_MATERIAL_PATH, SEA_GRAPH_VERSION)
    return {"action": action, "path": SEA_MATERIAL_PATH, "graphVersion": SEA_GRAPH_VERSION,
            "expressions": int(mel.get_num_material_expressions(material))}


def _blend_override(mi) -> bool:
    """True when the MI overrides its parent's blend mode to Masked (P5c waterfall fallback)."""
    ov = mi.get_editor_property("base_property_overrides")
    return (bool(ov.get_editor_property("override_blend_mode"))
            and ov.get_editor_property("blend_mode") == u.BlendMode.BLEND_MASKED)


def _set_blend_override(mi, masked: bool) -> None:
    ov = mi.get_editor_property("base_property_overrides")
    ov.set_editor_property("override_blend_mode", bool(masked))
    if masked:
        ov.set_editor_property("blend_mode", u.BlendMode.BLEND_MASKED)
    mi.set_editor_property("base_property_overrides", ov)


def ensure_instance(path: str, material, want: dict) -> dict:
    eal, mel = u.EditorAssetLibrary, u.MaterialEditingLibrary
    mi = u.load_asset(path) if eal.does_asset_exist(path) else None
    action = "updated"
    if mi is None:
        folder, leaf = split(path)
        mi = u.AssetToolsHelpers.get_asset_tools().create_asset(leaf, folder, u.MaterialInstanceConstant,
                                                                 u.MaterialInstanceConstantFactoryNew())
        action = "created"
    if mi is None:
        raise RuntimeError(f"could not create {path}")

    def rgba(c) -> tuple:
        return tuple(round(float(getattr(c, k)), 5) for k in ("r", "g", "b", "a"))

    def current() -> dict:
        parent = mi.get_editor_property("parent")
        st = {"parent": parent.get_path_name() if parent else None}
        for name in want["tex"]:
            t = mel.get_material_instance_texture_parameter_value(mi, name)
            st["t:" + name] = t.get_path_name() if t else None
        for name in want["scalar"]:
            st["s:" + name] = round(float(mel.get_material_instance_scalar_parameter_value(mi, name)), 5)
        for name in want["vector"]:
            st["v:" + name] = rgba(mel.get_material_instance_vector_parameter_value(mi, name))
        if want.get("blend") is not None:
            st["blendOverride"] = _blend_override(mi)
        return st

    target = {"parent": material.get_path_name()}
    target.update({"t:" + k: v.get_path_name() for k, v in want["tex"].items()})
    target.update({"s:" + k: round(v, 5) for k, v in want["scalar"].items()})
    target.update({"v:" + k: tuple(round(x, 5) for x in v) for k, v in want["vector"].items()})
    if want.get("blend") is not None:  # P5c: falls[].look.blend 'masked' = a blend-mode override on the MI
        target["blendOverride"] = want["blend"] == "masked"
    if action == "updated" and current() == target:
        return {"action": "unchanged", "path": path}
    mel.set_material_instance_parent(mi, material)
    if want.get("blend") is not None:
        _set_blend_override(mi, want["blend"] == "masked")
    for name, t in want["tex"].items():
        mel.set_material_instance_texture_parameter_value(mi, name, t)
    for name, v in want["scalar"].items():
        mel.set_material_instance_scalar_parameter_value(mi, name, v)
    for name, v in want["vector"].items():
        mel.set_material_instance_vector_parameter_value(mi, name, u.LinearColor(*v))
    mel.update_material_instance(mi)
    if not eal.save_loaded_asset(mi, False):
        raise RuntimeError(f"could not save {path}")
    got = current()
    diff = {k: (got.get(k), v) for k, v in target.items() if got.get(k) != v}
    if diff:
        raise RuntimeError(f"{path}: parameters did not bind: {diff}")
    return {"action": action, "path": path, "params": len(target) - 1}
