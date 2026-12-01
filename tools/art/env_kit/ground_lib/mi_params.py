"""Plain-Python MI parameter builders, CPU sea shader mirrors, and mesh comparison helpers."""
from __future__ import annotations

from .config import (
    KEYS,
    MESH_BOUNDS_TOL_UU,
    MESH_TRIS_TOL,
    SEA_PACK_PARAMS,
    srgb8_to_linear,
)
from .hlsl import (
    FALL_BLENDS,
    FALL_VECTOR_DEFAULTS,
    SEA_VECTOR_DEFAULTS,
    VECTOR_DEFAULTS,
)


def _sub(block: dict, name: str) -> dict:
    v = block.get(name)
    return v if isinstance(v, dict) else {}


def _np_hash12(px, py):
    """FEnvSeaFns::Hash12 in numpy (float64; the shader's float32 differs in the last bits only)."""
    import numpy as np
    x, y = np.asarray(px, float), np.asarray(py, float)
    p3 = np.stack([x, y, x], -1) * 0.1031
    p3 = p3 - np.floor(p3)
    dot = (p3 * (p3[..., [1, 2, 0]] + 33.33)).sum(-1)
    p3 = p3 + dot[..., None]
    v = (p3[..., 0] + p3[..., 1]) * p3[..., 2]
    return v - np.floor(v)


def _np_value_noise(qx, qy):
    import numpy as np
    qx, qy = np.asarray(qx, float), np.asarray(qy, float)
    ix, iy = np.floor(qx), np.floor(qy)
    fx, fy = qx - ix, qy - iy
    sx, sy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    a, b = _np_hash12(ix, iy), _np_hash12(ix + 1, iy)
    c, d = _np_hash12(ix, iy + 1), _np_hash12(ix + 1, iy + 1)
    return (a + (b - a) * sx) * (1 - sy) + (c + (d - c) * sx) * sy


def _np_sstep(e0, e1, x):
    import numpy as np
    t = np.clip((np.asarray(x, float) - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def sea_cpu(want: dict, px, py, d_uu, vc_r, vc_g, t: float = 0.0, lace_tex=None, slope=(0.0, 0.0)) -> dict:
    """numpy mirror of HLSL_SEA_CORE + the emissive (plain Python; statistics / tests, not a render). px, py = board
    uu (p = UV0 * SeaTile.x), d_uu = distance from the inner ring edge (UV1, already unflipped), vc_r / vc_g = the ring
    vertex colours, lace_tex = the pack lace 0.6 FoamA.r + 0.4 FoamB.g (None: 0.5), slope = (NA, NB) mixed xy."""
    import numpy as np
    v, sc_ = want["vector"], want["scalar"]
    px, py, d_uu = (np.asarray(a, float) for a in (px, py, d_uu))
    vc_r, vc_g = np.clip(np.asarray(vc_r, float), 0, 1), np.clip(np.asarray(vc_g, float), 0, 1)
    flow, pack, surf_v, look = v["SeaFlow"], v["SeaPack"], v["SeaSurf"], v["SeaSurfLook"]
    far = vc_g * v["SeaFar"][3]
    near = 1.0 - vc_g
    sc = max(flow[2], 1.0)
    n = (0.6 * _np_value_noise(px / sc + t * flow[3] * 0.7, py / sc + t * flow[3] * 0.3)
         + 0.4 * _np_value_noise(px / (sc * 0.43) - t * flow[3] * 0.2 + 5.1, py / (sc * 0.43) - t * flow[3] * 0.6 + 5.1))
    tex = np.full_like(px, 0.5) if lace_tex is None else np.asarray(lace_tex, float)
    lace = n + (np.clip(tex, 0, 1) - n) * min(max(pack[0], 0.0), 1.0)
    shore = np.clip((vc_r * (0.55 + 0.9 * lace) - pack[3]) * max(pack[2], 0.5), 0, 1) * v["SeaFoam"][3]
    ph = d_uu / max(surf_v[0], 1.0) + t * surf_v[1] + (_np_value_noise(px / 70.0 + 3.7, py / 70.0 + 3.7) - 0.5) * 0.9
    x = ph - np.floor(ph)
    w = min(max(look[0], 0.02), 0.9)
    crest = _np_sstep(1 - w, 1 - 0.8 * w, x) * (1 - _np_sstep(1 - 0.8 * w, 1.0, x))
    env = 1.0 - _np_sstep(0.35 * max(surf_v[2], 1.0), max(surf_v[2], 1.0), d_uu)
    surf = crest * env * (1.0 + (_np_sstep(0.3, 0.65, lace) - 1.0) * min(max(look[2], 0.0), 1.0)) * look[1]
    wd = np.array(v["SeaWaveDir"][:2], float) + [1e-4, 0.0]
    wd /= np.linalg.norm(wd)
    shade = slope[0] * wd[0] + slope[1] * wd[1]
    wave_shade = np.clip(shade * v["SeaWave"][0], -0.6, 0.6) * near
    caps = lace * (0.6 + 0.8 * _np_value_noise(px / 260.0 + t * 0.02, py / 260.0 + t * 0.008))
    whitecap = (_np_sstep(v["SeaWave"][2], v["SeaWave"][2] + 0.12, caps) * np.clip(0.5 + 2 * shade, 0, 1)
                * v["SeaWave"][1] * near ** 3)
    foam = np.clip(np.maximum(np.maximum(shore, surf), whitecap), 0, 1)
    water = np.array(v["SeaColor"][:3]) * np.maximum(1.0 + wave_shade, 0.0)[..., None]
    fc = np.array(v["SeaFoam"][:3])
    base = water + (fc - water) * foam[..., None]
    base = base + (np.array(v["SeaFar"][:3]) - base) * (far * (1 - foam))[..., None]
    lit = base * 2.0 ** sc_["NightEV"] * np.array(v["NightTint"][:3])
    luma = lit @ np.array([0.2126, 0.7152, 0.0722])
    graded = np.maximum(luma[..., None] + (lit - luma[..., None]) * sc_["NightSaturation"], 0.0)
    ramp = v["SeaSkyRamp"]
    sky_w = min(max(ramp[2], 0.0), 1.0) + (1.0 - min(max(ramp[2], 0.0), 1.0)) * _np_sstep(ramp[0], max(ramp[1], ramp[0] + 0.001), vc_g)
    ns = max(v["SeaSkyNoise"][0], 1.0)
    cqx, cqy = px / ns + t * v["SeaSkyNoise"][2] / ns * 0.6, py / ns + t * v["SeaSkyNoise"][2] / ns * 0.2
    cloud = 0.65 * _np_value_noise(cqx, cqy) + 0.35 * _np_value_noise(cqx * 2.2 + 9.2, cqy * 2.2 + 9.2)
    sky = (np.array(v["SeaSky"][:3]) * v["SeaSky"][3] * (sky_w * np.maximum(1 + v["SeaSkyNoise"][1] * (cloud - 0.5) * 2, 0))[..., None])
    emissive = graded * (v["SeaShade"][3] * (1 - far) * (1 - foam) + look[3] * foam)[..., None] + sky
    return {"foam": foam, "shore": shore, "surf": surf, "whitecap": whitecap, "albedo": graded, "emissive": emissive,
            "sky": sky, "far": far}


def sea_graph1_cpu(want: dict, px, py, vc_r, vc_g, t: float = 0.0) -> dict:
    """numpy mirror of the P5 graph 1 sea (the reference of 'the defaults keep the graph 1 look')."""
    import numpy as np
    v, sc_ = want["vector"], want["scalar"]
    px, py = np.asarray(px, float), np.asarray(py, float)
    flow = v["SeaFlow"]
    sc = max(flow[2], 1.0)
    n = (0.6 * _np_value_noise(px / sc + t * flow[3] * 0.7, py / sc + t * flow[3] * 0.3)
         + 0.4 * _np_value_noise(px / (sc * 0.43) - t * flow[3] * 0.2 + 5.1, py / (sc * 0.43) - t * flow[3] * 0.6 + 5.1))
    foam = np.clip((np.clip(vc_r, 0, 1) * (0.55 + 0.9 * n) - 0.3) * 2.0, 0, 1) * v["SeaFoam"][3]
    far = np.clip(vc_g, 0, 1) * v["SeaFar"][3]
    sea = np.array(v["SeaColor"][:3])
    base = sea + (np.array(v["SeaFoam"][:3]) - sea) * foam[..., None]
    base = base + (np.array(v["SeaFar"][:3]) - base) * far[..., None]
    lit = base * 2.0 ** sc_["NightEV"] * np.array(v["NightTint"][:3])
    luma = lit @ np.array([0.2126, 0.7152, 0.0722])
    graded = np.maximum(luma[..., None] + (lit - luma[..., None]) * sc_["NightSaturation"], 0.0)
    return {"foam": foam, "albedo": graded, "emissive": graded * (v["SeaShade"][3] * (1 - far))[..., None]}


def sea_mi_want(key: str, params: dict, pack=None, pack_src=None) -> dict:
    """MI_EnvSea_<Map>: ground-params maps.<key>.sea + the map's night grade. pack = {param: texture} (UE; any stand-ins
    in the tests); pack_src = {param: 'pack' | 'fallback'}: SeaPack.x = 1 only when ground-params sea.pack is true and
    the three sea textures come from the pack."""
    mp = params["maps"][key]
    sp = mp.get("sea") or {}
    gr = mp["grade"]
    d = SEA_VECTOR_DEFAULTS
    color = srgb8_to_linear(sp["colorSrgb"]) if "colorSrgb" in sp else d["SeaColor"][:3]
    far = srgb8_to_linear(sp["farSrgb"]) if "farSrgb" in sp else d["SeaFar"][:3]
    pan = sp.get("panUUps", d["SeaFlow"][:2])
    tex = {k: pack[k] for k in SEA_PACK_PARAMS} if pack is not None else {}
    from_pack = bool(sp.get("pack", False)) and (pack_src is None or all(pack_src.get(k) == "pack"
                                                                           for k in SEA_PACK_PARAMS))
    surf, wave, sky = _sub(sp, "surf"), _sub(sp, "waves"), _sub(sp, "sky")
    wtile = wave.get("normalTileUU", [sp.get("rippleTileUU", d["SeaWaveTile"][0]), d["SeaWaveTile"][1]])
    wdir = wave.get("dir", d["SeaWaveDir"][:2])
    scal = {"NightEV": float(gr["ev"]), "NightSaturation": float(gr["saturation"])}
    vec = {"SeaColor": tuple(round(c, 5) for c in color) + (1.0,),
           "SeaFar": tuple(round(c, 5) for c in far) + (float(sp.get("farStrength", 1.0)),),
           "SeaFoam": tuple(float(c) for c in sp.get("foamColor", d["SeaFoam"][:3])) + (float(sp.get("foamOpacity", 0.7)),),
           "SeaFlow": (float(pan[0]), float(pan[1]), float(sp.get("foamScaleUU", 14.0)), float(sp.get("foamSpeed", 0.3))),
           "SeaTile": (float(sp.get("uvTileUU", 600.0)), float(sp.get("rippleTileUU", 160.0)), 0.0, 0.0),
           "SeaShade": (float(sp.get("roughness", 0.08)), float(sp.get("specular", 0.3)),
                        float(sp.get("normalStrength", 0.5)), float(sp.get("lift", 1.5))),
           "SeaPack": (1.0 if from_pack else 0.0, float(sp.get("foamTileUU", d["SeaPack"][1])),
                       float(sp.get("shoreSharpness", d["SeaPack"][2])), float(sp.get("shoreThreshold", d["SeaPack"][3]))),
           "SeaSurf": (float(surf.get("spacingUU", d["SeaSurf"][0])), float(surf.get("cyclesPerSec", d["SeaSurf"][1])),
                       float(surf.get("reachUU", d["SeaSurf"][2])), 1.0 if surf.get("uv1FlipV", True) else 0.0),
           "SeaSurfLook": (float(surf.get("crestWidth", d["SeaSurfLook"][0])),
                           float(surf.get("opacity", d["SeaSurfLook"][1])),
                           float(surf.get("breakup", d["SeaSurfLook"][2])),
                           float(sp.get("foamLift", sp.get("lift", d["SeaSurfLook"][3])))),
           "SeaWave": (float(wave.get("shade", d["SeaWave"][0])), float(wave.get("whitecaps", d["SeaWave"][1])),
                       float(wave.get("whitecapThreshold", d["SeaWave"][2])), 0.0),
           "SeaWaveDir": (float(wdir[0]), float(wdir[1]), 0.0, 0.0),
           "SeaWaveTile": (float(wtile[0]), float(wtile[1]), 0.0, 0.0),
           "SeaSky": tuple(float(c) for c in sky.get("colorLinear", d["SeaSky"][:3])) + (float(sky.get("intensity", 0.0)),),
           "SeaSkyNoise": (float(sky.get("noiseUU", d["SeaSkyNoise"][0])), float(sky.get("amplitude", d["SeaSkyNoise"][1])),
                           float(sky.get("panUUps", d["SeaSkyNoise"][2])), 0.0),
           "SeaSkyRamp": (float(sky.get("rampVcG", d["SeaSkyRamp"][:2])[0]), float(sky.get("rampVcG", d["SeaSkyRamp"][:2])[1]),
                          float(sky.get("atCliffs", d["SeaSkyRamp"][2])), 0.0),
           "NightTint": tuple(float(v) for v in gr["tint"]) + (1.0,)}
    return {"tex": tex, "scalar": scal, "vector": vec}


def compare_mesh(measured: dict, item: dict) -> dict:
    """World-free (also exercised by the tests): measured bounds / triangles against the lane K build."""
    out = {}
    b = item.get("boundsUeUU") or {}
    if b.get("min") and b.get("max"):
        delta = [round(measured["boundsMin"][i] - b["min"][i], 3) for i in range(3)] + \
                [round(measured["boundsMax"][i] - b["max"][i], 3) for i in range(3)]
        out["bounds"] = {"build": b, "deltaUU": delta, "ok": all(abs(d) <= MESH_BOUNDS_TOL_UU for d in delta)}
    tris = item.get("triangles")
    if tris and isinstance(measured.get("trianglesLod0"), int):
        drift = abs(measured["trianglesLod0"] - tris) / tris
        out["triangles"] = {"build": tris, "ue": measured["trianglesLod0"], "drift": round(drift, 5),
                            "ok": drift <= MESH_TRIS_TOL}
    return out


def _water(params: dict, key: str) -> dict:
    """The water block of a map with every value resolved (maps without water: the material defaults, strength 0)."""
    w = params["maps"][key].get("water") or {}
    color = srgb8_to_linear(w["colorSrgb"]) if "colorSrgb" in w else VECTOR_DEFAULTS["WaterColor"][:3]
    tiles = w.get("rippleTileUU", VECTOR_DEFAULTS["WaterRipple"][:2])
    return {
        "WaterColor": tuple(round(c, 5) for c in color) + (float(w.get("shallowMix", 0.55)),),
        "WaterFoam": tuple(float(c) for c in w.get("foamColor", VECTOR_DEFAULTS["WaterFoam"][:3]))
        + (float(w.get("foamOpacity", 0.0)) if w else 0.0,),
        "WaterSurface": (float(w.get("roughness", 0.06)), float(w.get("specular", 0.25)),
                         float(w.get("normalStrength", 0.55)), float(w.get("lift", 0.0)) if w else 0.0),
        "WaterRipple": (float(tiles[0]), float(tiles[1]), float(w.get("foamScaleUU", 9.0)),
                        float(w.get("foamSpeed", 0.6))),
        "WaterPan": tuple(float(c) for c in w.get("panUUps", VECTOR_DEFAULTS["WaterPan"])),
    }


def mi_want(key: str, params: dict, textures: dict, splat, rect: list, aux=None, ripple=None) -> dict:
    """The MI parameters of one map: {'tex': {name: texture}, 'scalar': {name: value}, 'vector': {name: rgba}}."""
    mp = params["maps"][key]
    m = params["material"]
    tex, scal, vec = {"Splat": splat}, {}, {}
    if aux is not None:
        tex["Aux"] = aux
    if ripple is not None:
        tex["WaterRippleN"] = ripple
    rmin, rscale, spec, nrm, macro = [], [], [], [], []
    for i, lay in enumerate(mp["layers"]):
        for k in KEYS:
            tex[f"L{i}_{k}"] = textures[(lay["set"], k)]
        scal[f"L{i}_TileUU"] = float(lay["tileUU"])
        if i > 0:
            scal[f"L{i}_HeightBlend"] = float(lay.get("heightBlend", 1.0))
        vec[f"L{i}_Tint"] = tuple(float(v) for v in lay["tint"]) + (float(lay["saturation"]),)
        rmin.append(float(lay.get("roughMin", 0.0)))
        rscale.append(float(lay.get("roughScale", 1.0)))
        spec.append(float(lay.get("specular", m["specular"])))
        nrm.append(float(lay.get("normalStrength", 1.0)))
        macro.append(float(lay.get("macro", 0.0)))
    ac, gr = mp["accent"], mp["grade"]
    edge = mp.get("edge") or {}
    scal.update({"HeightContrast": float(m["heightContrast"]), "NormalStrength": float(m["normalStrength"]),
                 "MacroStrength": float(m["macroStrength"]), "MacroScaleUU": float(m["macroScaleUU"]),
                 "AccentOpacity": float(ac["opacity"]), "AccentRoughness": float(ac["roughness"]),
                 "AccentCarpet": float(ac.get("carpet", 0.0)),
                 "PetalSizeUU": float(ac["petalSizeUU"]), "NightEV": float(gr["ev"]),
                 "NightSaturation": float(gr["saturation"]),
                 "LayerMacroScaleUU": float(m.get("layerMacroScaleUU", 33.0)),
                 "EdgeRoughness": float(edge.get("roughness", 0.8))})
    x0, y0, x1, y1 = (float(v) for v in rect)
    vec.update({"AccentColor": tuple(float(v) for v in ac["color"]) + (1.0,),
                "NightTint": tuple(float(v) for v in gr["tint"]) + (1.0,),
                "SplatRect": (x0, y0, x1 - x0, y1 - y0), "GroundStrip": (x0, y0, x1 - x0, y1 - y0),
                "LayerRoughMin": tuple(rmin), "LayerRoughScale": tuple(rscale), "LayerSpecular": tuple(spec),
                "LayerNormal": tuple(nrm), "LayerMacro": tuple(macro),
                "EdgeTint": tuple(float(v) for v in edge.get("color", (1.0, 1.0, 1.0)))
                + (float(edge.get("strength", 1.0)) if edge else 0.0,)})
    vec.update(_water(params, key))
    return {"tex": tex, "scalar": scal, "vector": vec}


def fall_mi_want(key: str, params: dict, ripple=None, streak=None, streak_src: str | None = None) -> dict:
    """MI_EnvWaterfall_<Map>: the water colour / foam / grade of the map and the look of its first fall entry. P5c:
    falls[0].look = {blend 'translucent' (graph 3 default) | 'masked' (the graph 2 dithered look, an MI blend-mode
    override), bodyOpacity, foamOpacity, edgeWobble, pack (the Water Materials streaks; FallLook.w = 1 only when the
    texture came from the pack), packTileUU [across, along], packSpeedRatio}."""
    mp = params["maps"][key]
    w = mp.get("water") or {}
    f = (w.get("falls") or [{}])[0]
    look = f.get("look") if isinstance(f.get("look"), dict) else {}
    gr = mp["grade"]
    wv = _water(params, key)
    d = FALL_VECTOR_DEFAULTS
    tex = {"WaterRippleN": ripple} if ripple is not None else {}
    if streak is not None:
        tex["FallStreakTex"] = streak
    use_pack = bool(look.get("pack", False)) and streak_src in (None, "pack")
    blend = str(look.get("blend", "translucent"))
    if blend not in FALL_BLENDS:
        raise ValueError(f"{key}: water.falls[0].look.blend {blend!r} not in {FALL_BLENDS}")
    tile = look.get("packTileUU", d["FallTex"][:2])
    scal = {"NightEV": float(gr["ev"]), "NightSaturation": float(gr["saturation"]),
            "RippleTileUU": float(wv["WaterRipple"][0])}
    vec = {"WaterColor": wv["WaterColor"], "WaterFoam": wv["WaterFoam"],
           "NightTint": tuple(float(v) for v in gr["tint"]) + (1.0,),
           "FallFlow": (float(f.get("flowUUps", 55.0)), float(f.get("streakScaleUU", 9.0)),
                        float(f.get("edgeFadeUU", 12.0)), float(f.get("bottomFade", 0.35))),
           "FallSpill": (float(f.get("spillFadeUU", 18.0)), float(f.get("dither", 0.5)), 0.0, 0.0),
           "FallShade": (wv["WaterSurface"][0] + 0.02, wv["WaterSurface"][1], wv["WaterSurface"][2],
                         wv["WaterSurface"][3]),
           "FallLook": (float(look.get("bodyOpacity", d["FallLook"][0])), float(look.get("foamOpacity", d["FallLook"][1])),
                        float(look.get("edgeWobble", 0.0)), 1.0 if use_pack else 0.0),
           "FallTex": (float(tile[0]), float(tile[1]), float(look.get("packSpeedRatio", d["FallTex"][2])), 0.0)}
    return {"tex": tex, "scalar": scal, "vector": vec, "blend": blend}
