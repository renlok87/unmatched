"""Custom-node HLSL sources and default parameter tables for M_EnvGround, M_EnvWaterfall, and M_EnvSea."""
from __future__ import annotations

# --- M_EnvGround (tools/art/env_kit/ground_splat.py mirrors the weights and the petals on the CPU) --------------------
HLSL_BOARD_XY = "return Strip.xy + UV * Strip.zw;"
HLSL_SPLAT_UV = "return (P - Rect.xy) / max(Rect.zw, float2(1.0, 1.0));"
HLSL_WEIGHTS = """// ENV-U10 M_EnvGround: height-lerp stack L3 over L2 over L1 over the base L0 (ground_splat.stacked_weights)
// L<k>_HeightBlend B<k> = how much the layer's height shapes its border (0: a plain soft lerp, 1: high points first)
float c = max(Contrast, 0.02);
float a1 = saturate((lerp(0.5, H1, B1) - 1.0 + Splat.r * (1.0 + c)) / c);
float a2 = saturate((lerp(0.5, H2, B2) - 1.0 + Splat.g * (1.0 + c)) / c);
float a3 = saturate((lerp(0.5, H3, B3) - 1.0 + Splat.b * (1.0 + c)) / c);
float w3 = a3;
float w2 = a2 * (1.0 - a3);
float w1 = a1 * (1.0 - a2) * (1.0 - a3);
return float4(saturate(1.0 - w1 - w2 - w3), w1, w2, w3);
"""
HLSL_WATER = """// P4 M_EnvGround: water / foam / depth from the aux mask (ground_splat.py: R water, G foam, B edge, A = 1 + depth * 254)
struct FEnvWaterFns {
  float Hash12(float2 p) {
    float3 p3 = frac(float3(p.xyx) * 0.1031);
    p3 += dot(p3, p3.yzx + 33.33);
    return frac((p3.x + p3.y) * p3.z);
  }
  float ValueNoise(float2 q) {
    float2 i0 = floor(q);
    float2 f = frac(q);
    float2 s = f * f * (3.0 - 2.0 * f);
    float a = Hash12(i0);
    float b = Hash12(i0 + float2(1.0, 0.0));
    float c = Hash12(i0 + float2(0.0, 1.0));
    float d = Hash12(i0 + float2(1.0, 1.0));
    return lerp(lerp(a, b, s.x), lerp(c, d, s.x), s.y);
  }
};
FEnvWaterFns F;
float water = saturate(Aux.r);
float depth = saturate((Aux.a * 255.0 - 1.0) / 254.0);
float2 q = (P + Time * WaterPan.xy * WaterRipple.w) / max(WaterRipple.z, 1.0);
float n = 0.6 * F.ValueNoise(q) + 0.4 * F.ValueNoise(q * 2.3 + 5.1);
float foam = saturate((Aux.g * (0.4 + 1.2 * n) - 0.25) * 2.0) * WaterFoam.a;
return float4(water, foam, depth, 0.0);
"""
HLSL_ALBEDO = """// ENV-U10 M_EnvGround: layer blend + macro variation + edge band + accent (petals / wetness) + water / foam
// + the M_MapBoard night grade (P4 graph 2: LayerMacro, EdgeTint, Water)
struct FEnvGroundFns {
  float Hash12(float2 p) {  // Dave Hoskins, hash without sine (ground_splat._hash12)
    float3 p3 = frac(float3(p.xyx) * 0.1031);
    p3 += dot(p3, p3.yzx + 33.33);
    return frac((p3.x + p3.y) * p3.z);
  }
  float ValueNoise(float2 q) {
    float2 i0 = floor(q);
    float2 f = frac(q);
    float2 s = f * f * (3.0 - 2.0 * f);
    float a = Hash12(i0);
    float b = Hash12(i0 + float2(1.0, 0.0));
    float c = Hash12(i0 + float2(0.0, 1.0));
    float d = Hash12(i0 + float2(1.0, 1.0));
    return lerp(lerp(a, b, s.x), lerp(c, d, s.x), s.y);
  }
  float3 Grade(float3 c, float4 t) {
    float luma = dot(c, float3(0.2126, 0.7152, 0.0722));
    return lerp(luma.xxx, c, t.a) * t.rgb;
  }
};
FEnvGroundFns F;
float lm = F.ValueNoise(P / max(LayerMacroScaleUU, 1.0) + 31.7) * 2.0 - 1.0;
float4 k = 1.0 + LayerMacro * lm;
float3 c = W.x * k.x * F.Grade(C0, T0) + W.y * k.y * F.Grade(C1, T1) + W.z * k.z * F.Grade(C2, T2) +
           W.w * k.w * F.Grade(C3, T3);
float2 q = P / max(MacroScaleUU, 1.0);
float m = 0.65 * F.ValueNoise(q) + 0.35 * F.ValueNoise(q * 2.03 + 17.0);
c *= 1.0 + MacroStrength * (m * 2.0 - 1.0);
c *= lerp(float3(1.0, 1.0, 1.0), EdgeTint.rgb, saturate(Edge) * EdgeTint.a);
float a = saturate((Accent * 255.0 - 1.0) / 254.0);
if (PetalSizeUU > 0.0) {
  float carpet = saturate(a * 1.5 - 0.3) * AccentCarpet;
  c = lerp(c, AccentColor * 0.5, carpet);
  float density = a * AccentOpacity;
  float2 pq = P / PetalSizeUU;
  float2 base = floor(pq);
  float speck = 0.0;
  float tone = 1.0;
  for (int dy = -1; dy <= 1; ++dy) {
    for (int dx = -1; dx <= 1; ++dx) {
      float2 cell = base + float2(dx, dy);
      float jx = F.Hash12(cell);
      float jy = F.Hash12(cell + float2(19.19, 7.7));
      float pick = F.Hash12(cell + float2(47.3, 11.1));
      float ang = F.Hash12(cell + float2(3.1, 91.7)) * 6.2831853;
      float2 o = pq - (cell + 0.15 + 0.7 * float2(jx, jy));
      float cs = cos(ang);
      float sn = sin(ang);
      float2 l = float2(o.x * cs + o.y * sn, -o.x * sn + o.y * cs);
      float e = (l.x / 0.36) * (l.x / 0.36) + (l.y / 0.2) * (l.y / 0.2);
      float hit = (1.0 - smoothstep(0.55, 1.0, e)) * (pick < density ? 1.0 : 0.0);
      if (hit > speck) {
        speck = hit;
        tone = 0.75 + 0.25 * jx;
      }
    }
  }
  c = lerp(c, AccentColor * tone, speck);
} else {
  c = lerp(c, c * AccentColor, a * AccentOpacity);
}
float3 shallow = lerp(c, WaterColor.rgb, WaterColor.a);
c = lerp(c, lerp(shallow, WaterColor.rgb, Water.z), Water.x);
c = lerp(c, WaterFoam.rgb, Water.y);
float3 lit = c * exp2(NightEV) * NightTint;
float luma = dot(lit, float3(0.2126, 0.7152, 0.0722));
return max(lerp(luma.xxx, lit, NightSaturation), 0.0);
"""
HLSL_NORMAL = """// P4 graph 2: per-layer normal strength, the water ripples (two panned samples) over the water
float4 s = LayerNormal * NormalStrength;
float2 xy = W.x * N0.xy * s.x + W.y * N1.xy * s.y + W.z * N2.xy * s.z + W.w * N3.xy * s.w;
float z = W.x * N0.z + W.y * N1.z + W.z * N2.z + W.w * N3.z;
float3 n = normalize(float3(xy, max(z, 0.001)));
float3 r = normalize(float3((R1.xy + R2.xy) * WaterSurface.z, 1.0));
return normalize(lerp(n, r, saturate(Water.x * (1.0 - 0.6 * Water.y))));
"""
HLSL_RIPPLE_UV1 = "return (P + Time * WaterPan.xy) / max(WaterRipple.x, 1.0);"
HLSL_RIPPLE_UV2 = "return (P + Time * WaterPan.zw) / max(WaterRipple.y, 1.0) + float2(0.37, 0.61);"
HLSL_AO = "return saturate(dot(W, float4(M0.r, M1.r, M2.r, M3.r)));"
HLSL_METAL = "return saturate(dot(W, float4(M0.b, M1.b, M2.b, M3.b)));"
HLSL_ROUGH = """float4 rr = max(float4(M0.g, M1.g, M2.g, M3.g) * LayerRoughScale, LayerRoughMin);
float r = dot(W, rr);
float a = saturate((Accent * 255.0 - 1.0) / 254.0) * AccentOpacity;
r = PetalSizeUU > 0.0 ? r : lerp(r, AccentRoughness, a);
r = lerp(r, EdgeRoughness, saturate(Edge) * EdgeTint.a);
r = lerp(r, WaterSurface.x, Water.x);
r = lerp(r, 0.7, Water.y);
return saturate(r);
"""
HLSL_SPECULAR = "return saturate(lerp(dot(W, LayerSpecular), WaterSurface.y, Water.x * (1.0 - Water.y)));"
HLSL_EMISSIVE = """// P4: the water glows a little like the lifted river of the map (M_MapBoard); 0 without water
float3 lit = WaterColor.rgb * exp2(NightEV) * NightTint;
float luma = dot(lit, float3(0.2126, 0.7152, 0.0722));
float3 g = max(lerp(luma.xxx, lit, NightSaturation), 0.0);
return g * WaterSurface.w * Water.x * (1.0 - Water.y);
"""

SCALAR_DEFAULTS = {"HeightContrast": 0.25, "NormalStrength": 1.0, "MacroStrength": 0.14, "MacroScaleUU": 240.0,
                   "AccentOpacity": 0.9, "AccentRoughness": 0.6, "AccentCarpet": 0.55, "PetalSizeUU": 7.0,
                   "NightEV": -0.7, "L1_HeightBlend": 1.0, "L2_HeightBlend": 1.0, "L3_HeightBlend": 1.0,
                   "NightSaturation": 0.7, "LayerMacroScaleUU": 33.0, "EdgeRoughness": 0.8}
VECTOR_DEFAULTS = {"LayerRoughMin": (0.0, 0.0, 0.0, 0.0), "LayerRoughScale": (1.0, 1.0, 1.0, 1.0),
                   "LayerSpecular": (0.4, 0.4, 0.4, 0.4), "LayerNormal": (1.0, 1.0, 1.0, 1.0),
                   "LayerMacro": (0.0, 0.0, 0.0, 0.0), "EdgeTint": (1.0, 1.0, 1.0, 0.0),
                   "WaterColor": (0.0159, 0.0497, 0.141, 0.55), "WaterFoam": (0.62, 0.66, 0.7, 0.0),
                   "WaterSurface": (0.06, 0.25, 0.55, 0.0), "WaterRipple": (70.0, 130.0, 9.0, 0.6),
                   "WaterPan": (2.5, 1.2, -1.4, 2.0)}

# --- M_EnvWaterfall (P4, review gap 1; P5c graph 3): the waterfall sheet / foam / mist + the spill over the T2 lip ----
HLSL_FALL_CORE = """// P5c M_EnvWaterfall graph 3: FallCard = (width uu, height uu, kind: 0 the vertical card / 1 the flat spill, flip)
struct FEnvFallFns {
  float Hash12(float2 p) {
    float3 p3 = frac(float3(p.xyx) * 0.1031);
    p3 += dot(p3, p3.yzx + 33.33);
    return frac((p3.x + p3.y) * p3.z);
  }
  float ValueNoise(float2 q) {
    float2 i0 = floor(q);
    float2 f = frac(q);
    float2 s = f * f * (3.0 - 2.0 * f);
    float a = Hash12(i0);
    float b = Hash12(i0 + float2(1.0, 0.0));
    float c = Hash12(i0 + float2(0.0, 1.0));
    float d = Hash12(i0 + float2(1.0, 1.0));
    return lerp(lerp(a, b, s.x), lerp(c, d, s.x), s.y);
  }
};
FEnvFallFns F;
float2 size = max(FallCard.xy, float2(1.0, 1.0));
bool spill = FallCard.z > 0.5;
// FallCard.w = 1: a lane K mesh (P5 tune) - its v was authored top->bottom in Blender and the FBX import flips V
float2 uvf = FallCard.w > 0.5 ? float2(UV.x, 1.0 - UV.y) : UV;
float2 p = uvf * size;  // uu: x across the fall, y along the flow (down the card / towards the lip on the spill)
float sc = max(FallFlow.y, 1.0);
float2 q = float2(p.x / sc, (p.y - Time * FallFlow.x) / (sc * 5.0));
float streakP = 0.6 * F.ValueNoise(q) + 0.4 * F.ValueNoise(q * float2(2.1, 1.7) + 7.3);
// P5c: the Water Materials streaks (T_Waterfall_Foam, two layers panned down the fall at two speeds), else graph 2 noise
float streakT = saturate(0.55 * StreakA.r + 0.45 * StreakB.g);
float streak = lerp(streakP, streakT, saturate(FallLook.w));
float foam = spill ? saturate(uvf.y * 1.4 - 0.5) * (0.5 + streak)
                   : saturate(streak * 1.5 - 0.35) * (0.55 + 0.45 * saturate(1.0 - uvf.y * 1.5)) + 0.6 * saturate(1.0 - p.y / 14.0);
foam = saturate(foam) * WaterFoam.a;
// soft sides whose width wobbles along the flow (no straight rectangular outline; FallLook.z = wobble 0..1)
float2 wq = float2(0.0, (p.y - Time * FallFlow.x * 0.5) / 29.0);
float ewl = max(FallFlow.z * (1.0 + FallLook.z * (F.ValueNoise(wq + float2(1.3, 0.0)) - 0.5) * 1.6), 0.5);
float ewr = max(FallFlow.z * (1.0 + FallLook.z * (F.ValueNoise(wq + float2(8.9, 0.0)) - 0.5) * 1.6), 0.5);
float side = smoothstep(0.0, ewl, p.x) * smoothstep(0.0, ewr, size.x - p.x);
float along = spill ? smoothstep(0.0, max(FallSpill.x, 0.5), p.y)
                    : 1.0 - smoothstep(1.0 - FallFlow.w, 1.0, uvf.y + 0.25 * (streak - 0.5));
// translucent body: the water clear-ish (FallLook.x), the foam / streaks nearly opaque (FallLook.y)
float alphaT = saturate(side * along * lerp(FallLook.x, FallLook.y, foam) * (0.85 + 0.3 * streak));
// the graph 2 masked opacity (an MI may override the blend mode back to Masked: ground-params falls[].blend)
float alphaM = side * along * (0.75 + 0.5 * streak);
float3 base = lerp(WaterColor.rgb, WaterFoam.rgb, foam);
float3 lit = base * exp2(NightEV) * NightTint;
float luma = dot(lit, float3(0.2126, 0.7152, 0.0722));
float3 graded = max(lerp(luma.xxx, lit, NightSaturation), 0.0);
"""
FALL_CORE_INPUTS = ("UV", "Time", "FallCard", "FallFlow", "FallSpill", "FallLook", "StreakA", "StreakB", "WaterColor",
                    "WaterFoam", "NightEV", "NightSaturation", "NightTint")
HLSL_FALL_ALBEDO = HLSL_FALL_CORE + "return graded;\n"
HLSL_FALL_EMISSIVE = HLSL_FALL_CORE + "return graded * FallShade.w;\n"
HLSL_FALL_OPACITY = HLSL_FALL_CORE + "return alphaT;\n"
HLSL_FALL_OPACITY_MASK = HLSL_FALL_CORE + """// screen-space dither of the soft fades (masked override only: clip 0.5; TSR smooths it)
float2 px = Parameters.SvPosition.xy;
float ign = frac(52.9829189 * frac(dot(px, float2(0.06711056, 0.00583715))));
return saturate(alphaM + (ign - 0.5) * FallSpill.y);
"""
HLSL_FALL_ROUGH = HLSL_FALL_CORE + "return saturate(lerp(FallShade.x, 0.6, foam));\n"
HLSL_FALL_RIPPLE_UV = """float2 p = (FallCard.w > 0.5 ? float2(UV.x, 1.0 - UV.y) : UV) * max(FallCard.xy, float2(1.0, 1.0));
return float2(p.x, p.y - Time * FallFlow.x) / max(RippleTileUU, 1.0);
"""
# the two streak layers: uu across / along the flow (FallTex.xy), the second one faster (FallTex.z) and offset
HLSL_FALL_STREAK_UV1 = """float2 p = (FallCard.w > 0.5 ? float2(UV.x, 1.0 - UV.y) : UV) * max(FallCard.xy, float2(1.0, 1.0));
return float2(p.x / max(FallTex.x, 1.0), (p.y - Time * FallFlow.x) / max(FallTex.y, 1.0));
"""
HLSL_FALL_STREAK_UV2 = """float2 p = (FallCard.w > 0.5 ? float2(UV.x, 1.0 - UV.y) : UV) * max(FallCard.xy, float2(1.0, 1.0));
return float2(p.x / max(FallTex.x * 0.71, 1.0) + 0.37, (p.y - Time * FallFlow.x * max(FallTex.z, 0.1)) / max(FallTex.y * 1.3, 1.0));
"""
HLSL_FALL_NORMAL = "return normalize(float3(R.xy * FallShade.z, 1.0));"
HLSL_FALL_SPECULAR = "return saturate(FallShade.y);"
FALL_SCALAR_DEFAULTS = {"NightEV": -1.0, "NightSaturation": 0.7, "RippleTileUU": 70.0}
FALL_VECTOR_DEFAULTS = {"FallCard": (200.0, 230.0, 0.0, 0.0), "FallFlow": (55.0, 9.0, 12.0, 0.35),
                        "FallSpill": (18.0, 0.5, 0.0, 0.0), "FallShade": (0.08, 0.25, 0.5, 0.6),
                        "FallLook": (0.55, 0.95, 0.6, 0.0), "FallTex": (36.0, 110.0, 1.6, 0.0),
                        "WaterColor": (0.0159, 0.0497, 0.141, 0.55), "WaterFoam": (0.62, 0.66, 0.7, 0.85),
                        "NightTint": (0.9317, 1.0042, 1.1595, 1.0)}
FALL_BLENDS = ("translucent", "masked")

# --- M_EnvSea (P5 track B, review gap 8; P5c graph 2): the sea ring under the Sarpedon island ---------------------------
HLSL_SEA_CORE = """// P5c M_EnvSea graph 2: VC.r = the foam band at the cliffs, VC.g = the far fade, UV1.y = distance from the inner ring
// edge / 1000 uu (lane K SM_Env_S_SeaRing; the FBX import flips V: SeaSurf.w = 1), UV0 = XY / SeaTile.x
struct FEnvSeaFns {
  float Hash12(float2 p) {
    float3 p3 = frac(float3(p.xyx) * 0.1031);
    p3 += dot(p3, p3.yzx + 33.33);
    return frac((p3.x + p3.y) * p3.z);
  }
  float ValueNoise(float2 q) {
    float2 i0 = floor(q);
    float2 f = frac(q);
    float2 s = f * f * (3.0 - 2.0 * f);
    float a = Hash12(i0);
    float b = Hash12(i0 + float2(1.0, 0.0));
    float c = Hash12(i0 + float2(0.0, 1.0));
    float d = Hash12(i0 + float2(1.0, 1.0));
    return lerp(lerp(a, b, s.x), lerp(c, d, s.x), s.y);
  }
};
FEnvSeaFns F;
float2 p = UV * max(SeaTile.x, 1.0);  // board uu
float far = saturate(VC.g) * SeaFar.a;
float nearW = 1.0 - saturate(VC.g);
// lace: the pack foam (T_Ocean_Foam, two pans) or the graph 1 value noise (SeaPack.x = 0: no pack)
float sc = max(SeaFlow.z, 1.0);
float n = 0.6 * F.ValueNoise(p / sc + Time * SeaFlow.w * float2(0.7, 0.3))
        + 0.4 * F.ValueNoise(p / (sc * 0.43) - Time * SeaFlow.w * float2(0.2, 0.6) + 5.1);
float lace = lerp(n, saturate(0.6 * FoamA.r + 0.4 * FoamB.g), saturate(SeaPack.x));
// shore foam: the VC.r band at the cliffs, sharper (SeaPack.z) from the threshold SeaPack.w, broken by the lace
float shore = saturate((saturate(VC.r) * (0.55 + 0.9 * lace) - SeaPack.w) * max(SeaPack.z, 0.5)) * SeaFoam.a;
// surf: crest lines parallel to the cliffs, running in towards them (SeaSurf = spacing uu, cycles / s, reach uu, flip)
float d = (SeaSurf.w > 0.5 ? 1.0 - UV1.y : UV1.y) * 1000.0;
float ph = d / max(SeaSurf.x, 1.0) + Time * SeaSurf.y + (F.ValueNoise(p / 70.0 + 3.7) - 0.5) * 0.9;
float x = frac(ph);
float w = clamp(SeaSurfLook.x, 0.02, 0.9);
float crest = smoothstep(1.0 - w, 1.0 - 0.8 * w, x) * (1.0 - smoothstep(1.0 - 0.8 * w, 1.0, x));
float env = 1.0 - smoothstep(0.35 * max(SeaSurf.z, 1.0), max(SeaSurf.z, 1.0), d);
float surf = crest * env * lerp(1.0, smoothstep(0.3, 0.65, lace), saturate(SeaSurfLook.z)) * SeaSurfLook.y;
// waves: two panned normals (pack T_Water_Normal / _Large, else the ripple) -> a facet shade towards SeaWaveDir and
// sparse whitecaps on the lit facets
float2 slope = NA.xy * 0.6 + NB.xy * 0.4;
float shade = dot(slope, normalize(SeaWaveDir.xy + float2(1e-4, 0.0)));
float waveShade = clamp(shade * SeaWave.x, -0.6, 0.6) * nearW;
float caps = lace * (0.6 + 0.8 * F.ValueNoise(p / 260.0 + Time * 0.02 * float2(1.0, 0.4)));
float whitecap = smoothstep(SeaWave.z, SeaWave.z + 0.12, caps) * saturate(0.5 + 2.0 * shade) * SeaWave.y
               * nearW * nearW * nearW;
float foam = saturate(max(max(shore, surf), whitecap));
float3 water = SeaColor.rgb * max(1.0 + waveShade, 0.0);
float3 base = lerp(lerp(water, SeaFoam.rgb, foam), SeaFar.rgb, far * (1.0 - foam));
float3 lit = base * exp2(NightEV) * NightTint;
float luma = dot(lit, float3(0.2126, 0.7152, 0.0722));
float3 graded = max(lerp(luma.xxx, lit, NightSaturation), 0.0);
// sky lift (P5c): the open sea mirrors a dim night sky with slow cloud reflections (SeaSky rgb x a; SeaSkyNoise = scale
// uu, amplitude, pan uu / s; SeaSkyRamp = VC.g where it starts / is full, the share already at the cliffs) - the only
// background the opaque ring leaves visible around the island
float skyW = lerp(saturate(SeaSkyRamp.z), 1.0, smoothstep(SeaSkyRamp.x, max(SeaSkyRamp.y, SeaSkyRamp.x + 0.001), saturate(VC.g)));
float2 cq = p / max(SeaSkyNoise.x, 1.0) + Time * SeaSkyNoise.z / max(SeaSkyNoise.x, 1.0) * float2(0.6, 0.2);
float cloud = 0.65 * F.ValueNoise(cq) + 0.35 * F.ValueNoise(cq * 2.2 + 9.2);
float3 sky = SeaSky.rgb * SeaSky.a * skyW * max(1.0 + SeaSkyNoise.y * (cloud - 0.5) * 2.0, 0.0);
"""
SEA_CORE_INPUTS = ("UV", "UV1", "Time", "VC", "FoamA", "FoamB", "NA", "NB", "SeaColor", "SeaFar", "SeaFoam", "SeaFlow",
                   "SeaTile", "SeaPack", "SeaSurf", "SeaSurfLook", "SeaWave", "SeaWaveDir", "SeaSky", "SeaSkyNoise",
                   "SeaSkyRamp", "NightEV", "NightSaturation", "NightTint")
HLSL_SEA_ALBEDO = HLSL_SEA_CORE + "return graded;\n"
HLSL_SEA_EMISSIVE = HLSL_SEA_CORE + ("return graded * (SeaShade.w * (1.0 - far) * (1.0 - foam) + SeaSurfLook.w * foam)"
                                     " + sky;\n")
HLSL_SEA_ROUGH = HLSL_SEA_CORE + "return saturate(lerp(lerp(SeaShade.x, 0.7, foam), 0.95, far));\n"
HLSL_SEA_SPECULAR = HLSL_SEA_CORE + "return saturate(SeaShade.y * (1.0 - far));\n"
HLSL_SEA_NORMAL = """float2 slope = NA.xy * 0.6 + NB.xy * 0.4;
return normalize(float3(slope * SeaShade.z * (1.0 - saturate(VC.g)), 1.0));
"""
# sample UVs (board uu p = UV0 * SeaTile.x): normals A / B at SeaWaveTile.x / .y uu panned by SeaFlow.xy (B rotated,
# slower, opposite), foam A / B at SeaPack.y uu drifting at SeaFlow.w * 0.1 tiles / s
HLSL_SEA_UV_NA = """float2 p = UV * max(SeaTile.x, 1.0);
return (p + Time * SeaFlow.xy) / max(SeaWaveTile.x, 1.0);
"""
HLSL_SEA_UV_NB = """float2 p = UV * max(SeaTile.x, 1.0);
float2 r = float2(p.x * 0.8 - p.y * 0.6, p.x * 0.6 + p.y * 0.8);
return (r - Time * SeaFlow.yx * 0.6) / max(SeaWaveTile.y, 1.0);
"""
HLSL_SEA_UV_FA = """float2 p = UV * max(SeaTile.x, 1.0);
return p / max(SeaPack.y, 1.0) + Time * SeaFlow.w * 0.1 * float2(0.7, 0.3);
"""
HLSL_SEA_UV_FB = """float2 p = UV * max(SeaTile.x, 1.0);
float2 r = float2(p.x * 0.6 + p.y * 0.8, -p.x * 0.8 + p.y * 0.6);
return r / max(SeaPack.y * 1.37, 1.0) - Time * SeaFlow.w * 0.07 * float2(0.2, 0.6) + 0.31;
"""
SEA_UV_NODES = (("NA", "SeaNormalA", HLSL_SEA_UV_NA, "SeaWaveTile"), ("NB", "SeaNormalB", HLSL_SEA_UV_NB, "SeaWaveTile"),
                ("FoamA", "SeaFoamTex", HLSL_SEA_UV_FA, "SeaPack"), ("FoamB", "SeaFoamTex", HLSL_SEA_UV_FB, "SeaPack"))
SEA_SCALAR_DEFAULTS = {"NightEV": -1.0, "NightSaturation": 0.85}
# the defaults keep the graph 1 look apart from the textures: no pack (procedural lace), shore sharpness 2 from 0.3,
# no surf / whitecaps / wave shade / sky lift; ground-params 'sea' turns them on
SEA_VECTOR_DEFAULTS = {"SeaColor": (0.0052, 0.0160, 0.0423, 1.0), "SeaFar": (0.0018, 0.0033, 0.0070, 1.0),
                       "SeaFoam": (0.62, 0.66, 0.7, 0.7), "SeaFlow": (3.0, 1.5, 14.0, 0.3),
                       "SeaTile": (600.0, 160.0, 0.0, 0.0), "SeaShade": (0.08, 0.3, 0.5, 1.5),
                       "SeaPack": (0.0, 70.0, 2.0, 0.3), "SeaSurf": (30.0, 0.12, 150.0, 1.0),
                       "SeaSurfLook": (0.35, 0.0, 0.6, 1.5), "SeaWave": (0.0, 0.0, 0.65, 0.0),
                       "SeaWaveDir": (-0.87, 0.5, 0.0, 0.0), "SeaWaveTile": (140.0, 420.0, 0.0, 0.0),
                       "SeaSky": (0.0, 0.0, 0.0, 0.0), "SeaSkyNoise": (700.0, 0.0, 4.0, 0.0),
                       "SeaSkyRamp": (0.0, 0.1, 0.0, 0.0),
                       "NightTint": (0.97, 1.0, 1.08, 1.0)}
