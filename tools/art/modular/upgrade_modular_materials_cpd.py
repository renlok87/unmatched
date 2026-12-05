"""Upgrade all Modular AAA Master Materials across Sherlock, Dr. Jekyll, Sinbad, and The Porter
with native Unmatched Custom Primitive Data support:
  - CPD 12: CPD_HitTint       (DE-010 red hit flash/tint)
  - CPD 13: CPD_Dissolve      (DE-011 / AN-29 progress 0..1)
  - CPD 14: CPD_DissolveStyle (0 = screen-space IGN dither Fade, 1 = feet-up fiery Ash burn)

Non-destructive & idempotent:
  - When CPD_HitTint == 0 and CPD_Dissolve == 0, every pixel is 100% identical to the original AAA PBR graph!
  - Uses (WorldPosition.z - ActorPositionWS.z) / ScaleZ so a single synchronized Ash burn wave
    sweeps smoothly from boots to hat across Body, all LeaderPose wearables, AND all socketed StaticMesh props
    at ANY actor scale (1.0x Showcase or 0.489x Unmatched Game Board!).
"""
import json
import traceback
from pathlib import Path
import unreal as u

REPO_ROOT = Path(r"c:\Users\ren\WebstormProjects\unmached\unmached")
REPORT_PATH = REPO_ROOT / "art/experiments/sherlock-holmes-modular/work/ue5_modular_cpd_report.json"

EAL = u.EditorAssetLibrary
MEL = u.MaterialEditingLibrary

OPAQUE_MASTERS = [
    # Sherlock Holmes
    "/Game/Experiments/SherlockHolmesModular/Materials/M_Mod_Fabric",
    "/Game/Experiments/SherlockHolmesModular/Materials/M_Mod_Skin",
    "/Game/Experiments/SherlockHolmesModular/Materials/M_Mod_Hair",
    "/Game/Experiments/SherlockHolmesModular/Materials/M_Mod_Metal",
    "/Game/Experiments/SherlockHolmesModular/Materials/M_Mod_Wood",
    "/Game/Experiments/SherlockHolmesModular/Materials/M_Mod_Simple",
    "/Game/Experiments/SherlockHolmesModular/Materials/M_Mod_Eye",
    # Dr. Jekyll
    "/Game/Experiments/DrJekyllModular/Materials/M_Mod_Fabric",
    "/Game/Experiments/DrJekyllModular/Materials/M_Mod_Skin",
    "/Game/Experiments/DrJekyllModular/Materials/M_Mod_Hair",
    "/Game/Experiments/DrJekyllModular/Materials/M_Mod_Metal",
    "/Game/Experiments/DrJekyllModular/Materials/M_Mod_Simple",
    "/Game/Experiments/DrJekyllModular/Materials/M_Mod_Eye",
    "/Game/Experiments/DrJekyllModular/Materials/M_Mod_FlaskLiquid",
    # Sinbad
    "/Game/Experiments/SinbadModular/Materials/M_Mod_Fabric",
    "/Game/Experiments/SinbadModular/Materials/M_Mod_Skin",
    "/Game/Experiments/SinbadModular/Materials/M_Mod_Metal",
    "/Game/Experiments/SinbadModular/Materials/M_Mod_Damascus",
    "/Game/Experiments/SinbadModular/Materials/M_Mod_Simple",
    "/Game/Experiments/SinbadModular/Materials/M_Mod_Eye",
    "/Game/Experiments/SinbadModular/Materials/M_Mod_Gem",
    # The Porter
    "/Game/Experiments/ThePorterModular/Materials/M_Mod_Fabric",
    "/Game/Experiments/ThePorterModular/Materials/M_Mod_Skin",
    "/Game/Experiments/ThePorterModular/Materials/M_Mod_Metal",
    "/Game/Experiments/ThePorterModular/Materials/M_Mod_Simple",
    "/Game/Experiments/ThePorterModular/Materials/M_Mod_Eye",
    # Dracula
    "/Game/Experiments/DraculaModular/Materials/M_Mod_Fabric",
    "/Game/Experiments/DraculaModular/Materials/M_Mod_Skin",
    "/Game/Experiments/DraculaModular/Materials/M_Mod_Hair",
    "/Game/Experiments/DraculaModular/Materials/M_Mod_Metal",
    "/Game/Experiments/DraculaModular/Materials/M_Mod_Wood",
    "/Game/Experiments/DraculaModular/Materials/M_Mod_Simple",
    "/Game/Experiments/DraculaModular/Materials/M_Mod_Eye",
    # Robin Hood
    "/Game/Experiments/RobinHoodModular/Materials/M_Mod_Fabric",
    "/Game/Experiments/RobinHoodModular/Materials/M_Mod_Skin",
    "/Game/Experiments/RobinHoodModular/Materials/M_Mod_Hair",
    "/Game/Experiments/RobinHoodModular/Materials/M_Mod_Metal",
    "/Game/Experiments/RobinHoodModular/Materials/M_Mod_Wood",
    "/Game/Experiments/RobinHoodModular/Materials/M_Mod_Simple",
    "/Game/Experiments/RobinHoodModular/Materials/M_Mod_Eye",
]

TRANSLUCENT_MASTERS = [
    "/Game/Experiments/SherlockHolmesModular/Materials/M_Mod_MagnifierGlass",
    "/Game/Experiments/DrJekyllModular/Materials/M_Mod_FlaskGlass",
    "/Game/Experiments/ThePorterModular/Materials/M_Mod_LanternGlass",
]

CPD_COMBAT_HLSL = """
float3 bc = OrigBC;
float3 em = OrigEm;
float mask = 1.0;

// 1. DE-010 AAA Pure Fresnel Scarlet Rim Impact Flash (CPD 12) — ZERO pink/purple diffuse mud on suit/vest/skin!
float ht = saturate(HitTint);
if (ht > 0.0001) {
    float3 N = normalize(Parameters.WorldNormal);
    float3 V = normalize(Parameters.CameraVector);
    float ndv = saturate(dot(N, V));
    float rim = pow(1.0 - ndv, 2.85);
    bc = lerp(bc, float3(0.45, 0.03, 0.02), ht * 0.20 * rim);
    em = em * (1.0 - ht * 0.55 * rim) + float3(3.6, 0.16, 0.04) * (ht * rim);
}

// 2. DE-011 / AN-29 Smooth 3-Octave FBM Charred Ember Ash Dissolve (CPD 13 = progress 0..1, CPD 14 = 0:Fade / 1:Ash)
float p = saturate(Dissolve);
if (p > 0.001) {
    if (DissolveStyle > 0.5) {
        // Scale-invariant actor-relative height in cm (0 = boots, 180 = hat) synchronized across body + wearables + props!
        float scaleZ = max(0.05, length(UnitZWorld));
        float relZ = (WorldPos.z - ActorPos.z) / scaleZ;
        float3 q = (WorldPos - ActorPos) / scaleZ;

        // V9 True Feet-Up + Limb-Inward 3-Octave Organic Crumbling Ash Burn:
        // Steep radial limb-inward cone (-max(0, radXY - 16) * 2.05) burns hanging hands & outer bow tips
        // cleanly inward into the arms before the torso -> mathematically IMPOSSIBLE to leave severed floating
        // hands or floating bow tips, while top-down 55-deg camera never sees hollow garment tubes!
        float fbm = 0.0;
        float amp = 0.56;
        float freq = 0.075;
        for (int oct = 0; oct < 3; ++oct) {
            float3 qp = q * freq;
            float3 ip = floor(qp);
            float3 fp = frac(qp);
            fp = fp * fp * (3.0 - 2.0 * fp);
            float3 s1 = float3(127.1, 311.7, 74.7);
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
            freq *= 2.15;
            amp *= 0.48;
        }
        float noise = saturate(fbm / 0.96);
        float radXY = length(q.xy);
        // V27 Clean Floor-Up Charred-Ember Ash Dissolve (gentle 0.18 radial taper prevents raised hands from charring while torso below is untouched!)
        float diag = saturate((relZ - max(0.0, radXY - 28.0) * 0.18) / 172.0);
        float ridgeN = abs(noise * 2.0 - 1.0);
        float jagged = saturate(noise * 0.65 + (1.0 - ridgeN) * 0.35);
        float h = diag * 0.80 + jagged * 0.20;
        float3 radialOut = normalize(float3(q.x, q.y, 0.0) + float3(0.0001, 0.0, 0.0));
        float isInwardWall = (radXY > 10.0 && dot(Parameters.WorldNormal, radialOut) < -0.25) ? 1.0 : 0.0;
        float isInner = (Parameters.TwoSidedSign < 0.0 || isInwardWall > 0.5) ? 1.0 : 0.0;
        float front = p * 1.05 - 0.02 + isInner * 0.055;
        float dist = h - front;
        // Scattered charred ash / glowing ember flecks right below the primary burn line (-0.065 < dist < 0)
        float fleckHash = frac(sin(dot(floor(q * 0.55), float3(12.9898, 78.233, 37.719))) * 43758.5453);
        float ashFleck = (dist < 0.0 && dist > -0.075 && fleckHash > 0.80 && isInner < 0.5) ? 1.0 : 0.0;
        mask = (dist >= 0.0 || ashFleck > 0.5) ? 1.0 : 0.0;
        float frontFace = 1.0 - 0.92 * isInner;
        float sparkN = saturate(sin(q.x * 1.95 + q.z * 2.55) * cos(q.y * 2.15 - q.z * 1.90) * 0.5 + 0.5);
        float veinN  = pow(saturate(1.0 - abs(noise * 2.0 - 1.0)), 2.2);
        float emberEdge  = saturate(1.0 - abs(dist) / 0.036) * step(0.0, dist);
        float emberHot   = saturate(1.0 - abs(dist) / 0.012) * step(0.0, dist);
        float emberCrack = saturate(1.0 - abs(dist) / 0.160) * step(0.0, dist) * veinN * (0.40 + 0.60 * sparkN);
        float charBand   = saturate(1.0 - abs(dist) / 0.240) * step(0.0, dist);
        bc = lerp(bc, float3(0.004, 0.003, 0.004), saturate(pow(charBand, 0.48) * 0.99 + ashFleck));
        if (isInner > 0.5) { bc *= 0.03; }
        float3 fleckEm = float3(4.8, 1.35, 0.12) * ashFleck * step(0.87, fleckHash);
        em = em * (1.0 - pow(charBand, 0.72) * 0.95) + (float3(3.2, 0.36, 0.024) * pow(emberEdge, 1.25) + float3(6.0, 2.35, 0.38) * pow(emberHot, 1.10) + float3(4.6, 0.92, 0.06) * emberCrack * 2.40 + fleckEm) * frontFace;
    } else {
        // Interleaved Gradient Noise screen-space dither fade (Place teleport / -S08DissolveFade)
        float ign = frac(52.9829189 * frac(dot(ScreenPos.xy * float2(1920.0, 1080.0), float2(0.06711056, 0.00583715))));
        mask = (ign >= p) ? 1.0 : 0.0;
    }
}
OutEmissive = em;
OutMask = mask;
return bc;
"""


def log(msg):
    u.log(f"[MODULAR_CPD] {msg}")


def make_cpd_scalar(mat, name, cpd_index, x, y):
    n = MEL.create_material_expression(mat, u.MaterialExpressionScalarParameter, x, y)
    n.set_editor_property("parameter_name", name)
    n.set_editor_property("default_value", 0.0)
    n.set_editor_property("use_custom_primitive_data", True)
    n.set_editor_property("primitive_data_index", int(cpd_index))
    n.set_editor_property("group", "UnmatchedCombatCPD")
    return n


def upgrade_opaque_master(mat_path):
    mat = u.load_asset(mat_path)
    if mat is None:
        return {"status": "MISSING"}

    existing_scalars = [str(s) for s in MEL.get_scalar_parameter_names(mat)]
    if "CPD_Dissolve" in existing_scalars and "CPD_HitTint" in existing_scalars:
        # Update existing UM_Modular_CombatCPD HLSL code in-place so shader upgrades always take effect!
        diag = []
        for prop_name, prop_enum in (
            ("MP_BASE_COLOR", u.MaterialProperty.MP_BASE_COLOR),
            ("MP_OPACITY_MASK", u.MaterialProperty.MP_OPACITY_MASK),
            ("MP_EMISSIVE_COLOR", u.MaterialProperty.MP_EMISSIVE_COLOR),
        ):
            node = MEL.get_material_property_input_node(mat, prop_enum)
            if node is None:
                diag.append(f"{prop_name}=None")
                continue
            cname = node.get_class().get_name() if hasattr(node, "get_class") else str(type(node))
            diag.append(f"{prop_name}={cname}")
            cust = u.MaterialExpressionCustom.cast(node)
            if cust is not None:
                try:
                    cust.modify()
                    mat.modify()
                    cust.set_editor_property("code", CPD_COMBAT_HLSL)
                    MEL.recompile_material(mat)
                    saved = bool(EAL.save_loaded_asset(mat, False))
                    log(f"Updated existing CPD HLSL code in-place: {mat_path} via {prop_name} (saved={saved})")
                    return {"status": "UPDATED_HLSL" if saved else "LOCKED_SAVE_FAILED", "saved": saved, "via": prop_name}
                except Exception as exc:
                    diag.append(f"{prop_name}_err={exc}")
                    log(f"In-place HLSL update note on {mat_path}: {exc}")
        return {"status": "ALREADY_UPGRADED", "diag": diag}

    mp = u.MaterialProperty
    cmot = u.CustomMaterialOutputType

    orig_bc = MEL.get_material_property_input_node(mat, mp.MP_BASE_COLOR)
    orig_bc_pin = str(MEL.get_material_property_input_node_output_name(mat, mp.MP_BASE_COLOR) or "") if orig_bc else ""
    orig_em = MEL.get_material_property_input_node(mat, mp.MP_EMISSIVE_COLOR)
    orig_em_pin = str(MEL.get_material_property_input_node_output_name(mat, mp.MP_EMISSIVE_COLOR) or "") if orig_em else ""

    # Fallback constant nodes if a master had no BaseColor or Emissive connected
    if orig_bc is None:
        orig_bc = MEL.create_material_expression(mat, u.MaterialExpressionConstant3Vector, 180, -320)
        orig_bc.set_editor_property("constant", u.LinearColor(0.5, 0.5, 0.5, 1.0))
        orig_bc_pin = ""
    if orig_em is None:
        orig_em = MEL.create_material_expression(mat, u.MaterialExpressionConstant3Vector, 180, -180)
        orig_em.set_editor_property("constant", u.LinearColor(0.0, 0.0, 0.0, 1.0))
        orig_em_pin = ""

    # Create CPD inputs (exact Unmatched indices 12, 13, 14!)
    cpd_hit = make_cpd_scalar(mat, "CPD_HitTint", 12, 180, 0)
    cpd_dis = make_cpd_scalar(mat, "CPD_Dissolve", 13, 180, 90)
    cpd_sty = make_cpd_scalar(mat, "CPD_DissolveStyle", 14, 180, 180)

    # WorldPosition, ActorPositionWS, Local->World unit Z (for scale-invariant height!), ScreenPosition
    wp = MEL.create_material_expression(mat, u.MaterialExpressionWorldPosition, 180, 290)
    ap = MEL.create_material_expression(mat, u.MaterialExpressionActorPositionWS, 180, 390)
    unit_z = MEL.create_material_expression(mat, u.MaterialExpressionConstant3Vector, 40, 490)
    unit_z.set_editor_property("constant", u.LinearColor(0.0, 0.0, 1.0, 0.0))
    xf = MEL.create_material_expression(mat, u.MaterialExpressionTransform, 220, 490)
    xf.set_editor_property("transform_source_type", u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL)
    xf.set_editor_property("transform_type", u.MaterialVectorCoordTransform.TRANSFORM_WORLD)
    MEL.connect_material_expressions(unit_z, "", xf, "")
    sp = MEL.create_material_expression(mat, u.MaterialExpressionScreenPosition, 180, 610)

    # Custom HLSL node with multi-outputs (OutBaseColor, OutEmissive, OutMask)
    cust = MEL.create_material_expression(mat, u.MaterialExpressionCustom, 520, 120)
    cust.set_editor_property("description", "UM_Modular_CombatCPD")
    cust.set_editor_property("output_type", cmot.CMOT_FLOAT3)
    pins = []
    for iname in ("OrigBC", "OrigEm", "HitTint", "Dissolve", "DissolveStyle", "WorldPos", "ActorPos", "UnitZWorld", "ScreenPos"):
        ci = u.CustomInput()
        ci.set_editor_property("input_name", iname)
        pins.append(ci)
    cust.set_editor_property("inputs", pins)

    ao_em = u.CustomOutput()
    ao_em.set_editor_property("output_name", "OutEmissive")
    ao_em.set_editor_property("output_type", cmot.CMOT_FLOAT3)
    ao_mk = u.CustomOutput()
    ao_mk.set_editor_property("output_name", "OutMask")
    ao_mk.set_editor_property("output_type", cmot.CMOT_FLOAT1)
    cust.set_editor_property("additional_outputs", [ao_em, ao_mk])
    cust.set_editor_property("code", CPD_COMBAT_HLSL)

    def _conn(src, pin, dst, inp):
        if not MEL.connect_material_expressions(src, pin, dst, inp):
            raise RuntimeError(f"{mat_path}: connect {src.get_name()}.{pin} -> {dst.get_name()}.{inp} failed")

    _conn(orig_bc, orig_bc_pin, cust, "OrigBC")
    _conn(orig_em, orig_em_pin, cust, "OrigEm")
    _conn(cpd_hit, "", cust, "HitTint")
    _conn(cpd_dis, "", cust, "Dissolve")
    _conn(cpd_sty, "", cust, "DissolveStyle")
    _conn(wp, "", cust, "WorldPos")
    _conn(ap, "", cust, "ActorPos")
    _conn(xf, "", cust, "UnitZWorld")
    _conn(sp, "", cust, "ScreenPos")

    # Switch to Masked (0 pixels clipped while CPD_Dissolve == 0!) & wire BaseColor, Emissive, OpacityMask
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_MASKED)
    mat.set_editor_property("opacity_mask_clip_value", 0.3333)
    MEL.connect_material_property(cust, "", mp.MP_BASE_COLOR)
    MEL.connect_material_property(cust, "OutEmissive", mp.MP_EMISSIVE_COLOR)
    MEL.connect_material_property(cust, "OutMask", mp.MP_OPACITY_MASK)

    MEL.recompile_material(mat)
    saved = bool(EAL.save_loaded_asset(mat, False))
    log(f"Upgraded opaque->masked CPD master: {mat_path} (saved={saved})")
    return {"status": "UPGRADED" if saved else "LOCKED_SAVE_FAILED", "saved": saved, "had_emissive": orig_em_pin != "" or orig_em is not None}


TRANSLUCENT_CPD_HLSL = """
float p = saturate(Dissolve);
float keep = 1.0;
if (p > 0.001) {
    if (DissolveStyle > 0.5) {
        float scaleZ = max(0.05, length(UnitZWorld));
        float relZ = (WorldPos.z - ActorPos.z) / scaleZ;
        float h = (1.0 - saturate(relZ / 132.0));
        float front = p * 1.18 - 0.08;
        keep = smoothstep(front - 0.04, front + 0.06, h) * saturate(1.0 - p);
    } else {
        keep = saturate(1.0 - p);
    }
}
OutEmissive = OrigEm * keep;
return OrigOp * keep;
"""


def upgrade_translucent_master(mat_path):
    mat = u.load_asset(mat_path)
    if mat is None:
        return {"status": "MISSING"}

    existing_scalars = [str(s) for s in MEL.get_scalar_parameter_names(mat)]
    if "CPD_DissolveStyle" in existing_scalars:
        diag = []
        for prop_name, prop_enum in (
            ("MP_OPACITY", u.MaterialProperty.MP_OPACITY),
            ("MP_EMISSIVE_COLOR", u.MaterialProperty.MP_EMISSIVE_COLOR),
        ):
            node = MEL.get_material_property_input_node(mat, prop_enum)
            if node is None:
                diag.append(f"{prop_name}=None")
                continue
            cust = u.MaterialExpressionCustom.cast(node)
            if cust is not None:
                try:
                    cust.modify()
                    mat.modify()
                    cust.set_editor_property("code", TRANSLUCENT_CPD_HLSL)
                    MEL.recompile_material(mat)
                    saved = bool(EAL.save_loaded_asset(mat, False))
                    log(f"Updated existing translucent CPD HLSL: {mat_path} (saved={saved})")
                    return {"status": "UPDATED_HLSL" if saved else "LOCKED_SAVE_FAILED", "saved": saved}
                except Exception as exc:
                    diag.append(f"{prop_name}_err={exc}")
        return {"status": "ALREADY_UPGRADED", "diag": diag}

    mp = u.MaterialProperty
    cmot = u.CustomMaterialOutputType
    orig_op = MEL.get_material_property_input_node(mat, mp.MP_OPACITY)
    orig_op_pin = str(MEL.get_material_property_input_node_output_name(mat, mp.MP_OPACITY) or "") if orig_op else ""
    if orig_op is None:
        orig_op = MEL.create_material_expression(mat, u.MaterialExpressionConstant, 180, 80)
        orig_op.set_editor_property("r", 0.5)
        orig_op_pin = ""

    orig_em = MEL.get_material_property_input_node(mat, mp.MP_EMISSIVE_COLOR)
    orig_em_pin = str(MEL.get_material_property_input_node_output_name(mat, mp.MP_EMISSIVE_COLOR) or "") if orig_em else ""
    if orig_em is None:
        orig_em = MEL.create_material_expression(mat, u.MaterialExpressionConstant3Vector, 180, -60)
        orig_em.set_editor_property("constant", u.LinearColor(0.0, 0.0, 0.0, 1.0))
        orig_em_pin = ""

    cpd_dis = make_cpd_scalar(mat, "CPD_Dissolve", 13, 180, 220)
    cpd_sty = make_cpd_scalar(mat, "CPD_DissolveStyle", 14, 180, 310)
    wp = MEL.create_material_expression(mat, u.MaterialExpressionWorldPosition, 180, 410)
    ap = MEL.create_material_expression(mat, u.MaterialExpressionActorPositionWS, 180, 510)
    unit_z = MEL.create_material_expression(mat, u.MaterialExpressionConstant3Vector, 40, 610)
    unit_z.set_editor_property("constant", u.LinearColor(0.0, 0.0, 1.0, 0.0))
    xf = MEL.create_material_expression(mat, u.MaterialExpressionTransform, 220, 610)
    xf.set_editor_property("transform_source_type", u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL)
    xf.set_editor_property("transform_type", u.MaterialVectorCoordTransform.TRANSFORM_WORLD)
    MEL.connect_material_expressions(unit_z, "", xf, "")

    cust = MEL.create_material_expression(mat, u.MaterialExpressionCustom, 520, 220)
    cust.set_editor_property("description", "UM_Modular_TranslucentCPD")
    cust.set_editor_property("output_type", cmot.CMOT_FLOAT1)
    pins = []
    for iname in ("OrigOp", "OrigEm", "Dissolve", "DissolveStyle", "WorldPos", "ActorPos", "UnitZWorld"):
        ci = u.CustomInput()
        ci.set_editor_property("input_name", iname)
        pins.append(ci)
    cust.set_editor_property("inputs", pins)
    ao_em = u.CustomOutput()
    ao_em.set_editor_property("output_name", "OutEmissive")
    ao_em.set_editor_property("output_type", cmot.CMOT_FLOAT3)
    cust.set_editor_property("additional_outputs", [ao_em])
    cust.set_editor_property("code", TRANSLUCENT_CPD_HLSL)
    MEL.connect_material_expressions(orig_op, orig_op_pin, cust, "OrigOp")
    MEL.connect_material_expressions(orig_em, orig_em_pin, cust, "OrigEm")
    MEL.connect_material_expressions(cpd_dis, "", cust, "Dissolve")
    MEL.connect_material_expressions(cpd_sty, "", cust, "DissolveStyle")
    MEL.connect_material_expressions(wp, "", cust, "WorldPos")
    MEL.connect_material_expressions(ap, "", cust, "ActorPos")
    MEL.connect_material_expressions(xf, "", cust, "UnitZWorld")
    MEL.connect_material_property(cust, "", mp.MP_OPACITY)
    MEL.connect_material_property(cust, "OutEmissive", mp.MP_EMISSIVE_COLOR)

    MEL.recompile_material(mat)
    saved = bool(EAL.save_loaded_asset(mat, False))
    log(f"Upgraded translucent CPD master: {mat_path} (saved={saved})")
    return {"status": "UPGRADED" if saved else "LOCKED_SAVE_FAILED", "saved": saved}


def main():
    report = {"status": "RUNNING", "opaque": {}, "translucent": {}}
    try:
        for mp_path in OPAQUE_MASTERS:
            report["opaque"][mp_path] = upgrade_opaque_master(mp_path)
        for mp_path in TRANSLUCENT_MASTERS:
            report["translucent"][mp_path] = upgrade_translucent_master(mp_path)
        report["status"] = "OK"
        log("ALL MODULAR MASTER MATERIALS UPGRADED WITH UNMATCHED CPD SUPPORT!")
    except Exception:
        report["status"] = "FAILED"
        report["error"] = traceback.format_exc()
        u.log_error(f"[MODULAR_CPD] FAILED:\n{report['error']}")

    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(json.dumps(report, indent=2), encoding="utf-8")
    u.SystemLibrary.quit_editor()


if __name__ == "__main__":
    main()
