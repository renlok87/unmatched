"""Upgrade the two existing tabletop masters for the game's combat cues."""

import json
import runpy
from pathlib import Path

import unreal as u


MATERIALS = u.MaterialEditingLibrary
PROPERTY = u.MaterialProperty
# Slots written by S08HeroesV2::SetFxFlash, SetHitTint and SetDissolve.
CPD_FLASH = ("CPD_FxFlash", 5)
CPD_PEDESTAL_FADE = ("CPD_Fade", 11)
CPD_HIT = ("CPD_HitTint", 12)
CPD_DISSOLVE = ("CPD_Dissolve", 13)

FADE_NODE = "Tabletop temporal dissolve"
COLOR_NODE = "Tabletop hit tint and flash cover"
GLOW_NODE = "Tabletop hit and flash light"
# The default dissolve from material_library/ue/um_v2_dissolve.hlsl.
FADE_CODE = """float2 px = Parameters.SvPosition.xy + 5.588238 * float(View.StateFrameIndexMod8);
float ign = frac(52.9829189 * frac(dot(px, float2(0.06711056, 0.00583715))));
return (1.0 - saturate(Progress)) > ign ? 1.0 : 0.0;"""
COLOR_CODE = """return lerp(NeutralColor * (1.0 - saturate(FlashAmount)),
            float3(0.85, 0.03, 0.02), 0.70 * saturate(HitTint));"""
GLOW_CODE = """return FlashColor * (0.82 * saturate(FlashAmount))
       + float3(0.85, 0.03, 0.02) * (0.35 * saturate(HitTint));"""


def expression(material, cls, x, y, **properties):
    node = MATERIALS.create_material_expression(material, cls, x, y)
    if not node:
        raise RuntimeError(f"Could not create {cls.__name__} on {material.get_name()}")
    for name, value in properties.items():
        node.set_editor_property(name, value)
    return node


def connect(source, output, target, pin):
    if not MATERIALS.connect_material_expressions(source, output, target, pin):
        raise RuntimeError(f"Could not connect {source.get_name()} to {target.get_name()}.{pin}")


def connect_property(node, target, output=""):
    if not MATERIALS.connect_material_property(node, output, target):
        raise RuntimeError(f"Could not connect {node.get_name()} to {target}")


def custom(material, label, code, output, y, sources):
    pins = []
    for name, _, _ in sources:
        pin = u.CustomInput()
        pin.set_editor_property("input_name", name)
        pins.append(pin)
    node = expression(material, u.MaterialExpressionCustom, -160, y, description=label,
                      code=code, output_type=output, inputs=pins)
    for name, source, output_name in sources:
        connect(source, output_name, node, name)
    return node


def cpd(material, contract, y, vector=False):
    name, index = contract
    cls = u.MaterialExpressionVectorParameter if vector else u.MaterialExpressionScalarParameter
    default = u.LinearColor(0, 0, 0, 0) if vector else 0.0
    return expression(material, cls, -640, y, parameter_name=name, default_value=default,
                      use_custom_primitive_data=True, primitive_data_index=index)


def master_parameters(material):
    nodes = MATERIALS.get_material_expressions(material)
    parameter_types = (u.MaterialExpressionScalarParameter, u.MaterialExpressionVectorParameter,
                       u.MaterialExpressionTextureSampleParameter2D)
    return {str(node.get_editor_property("parameter_name")): node for node in nodes
            if isinstance(node, parameter_types)}


def read_link(material, prop):
    return MATERIALS.get_material_property_input_node(material, prop)


def verify_custom(material, node, label, code, inputs):
    if (not isinstance(node, u.MaterialExpressionCustom)
            or node.get_editor_property("description") != label
            or node.get_editor_property("code") != code):
        raise RuntimeError(f"{material.get_name()}: missing or altered {label}")
    names = list(MATERIALS.get_material_expression_input_names(node))
    links = list(MATERIALS.get_inputs_for_material_expression(material, node))
    if names != list(inputs) or len(links) != len(inputs):
        raise RuntimeError(f"{material.get_name()}: incomplete pins on {label}")
    for source, expected in zip(links, inputs.values()):
        if not source or (expected is not None and source != expected):
            raise RuntimeError(f"{material.get_name()}: unexpected connections on {label}")
    return links


def verify_material(material, body):
    path = material.get_path_name()
    footprint = CPD_DISSOLVE if body else CPD_PEDESTAL_FADE
    contracts = (footprint, CPD_HIT, CPD_FLASH) if body else (footprint,)
    parameters = master_parameters(material)
    neutral_params = ("SculptNormal",) if body else ("TeamTint", "PedestalRadius", "TeamSeams")
    if any(name not in parameters for name in neutral_params):
        raise RuntimeError(f"{path}: neutral material parameters are missing")
    for name, index in contracts:
        param = parameters.get(name)
        if (not param or not param.get_editor_property("use_custom_primitive_data")
                or param.get_editor_property("primitive_data_index") != index):
            raise RuntimeError(f"{path}: incorrect CPD channel {name}")
        value = param.get_editor_property("default_value")
        is_zero = not any((value.r, value.g, value.b, value.a)) if name == CPD_FLASH[0] else value == 0.0
        if not is_zero:
            raise RuntimeError(f"{path}: {name} has a non-neutral fallback")
    if material.get_editor_property("blend_mode") != u.BlendMode.BLEND_MASKED:
        raise RuntimeError(f"{path}: dissolve requires masked materials")
    for prop in (PROPERTY.MP_BASE_COLOR, PROPERTY.MP_METALLIC, PROPERTY.MP_ROUGHNESS):
        if not read_link(material, prop):
            raise RuntimeError(f"{path}: lost {prop}")
    verify_custom(material, read_link(material, PROPERTY.MP_OPACITY_MASK), FADE_NODE, FADE_CODE,
                  {"Progress": parameters[footprint[0]]})
    if body:
        if not read_link(material, PROPERTY.MP_NORMAL) or not material.get_editor_property("used_with_skeletal_mesh"):
            raise RuntimeError(f"{path}: the cast body normal or skeletal usage is missing")
        hit, flash = parameters[CPD_HIT[0]], parameters[CPD_FLASH[0]]
        verify_custom(material, read_link(material, PROPERTY.MP_BASE_COLOR), COLOR_NODE, COLOR_CODE,
                      {"NeutralColor": None, "HitTint": hit, "FlashAmount": flash})
        glow = read_link(material, PROPERTY.MP_EMISSIVE_COLOR)
        if not isinstance(glow, u.MaterialExpressionEyeAdaptationInverse):
            raise RuntimeError(f"{path}: the hit and flash light is disconnected")
        glow_nodes = MATERIALS.get_inputs_for_material_expression(material, glow)
        sources = [node for node in glow_nodes if node is not None]
        if len(sources) != 1:
            raise RuntimeError(f"{path}: unexpected exposure inputs for the hit and flash light")
        verify_custom(material, sources[0], GLOW_NODE, GLOW_CODE,
                      {"HitTint": hit, "FlashColor": flash, "FlashAmount": flash})
    return {"path": path, "retainedParameters": list(neutral_params), "cpd": dict(contracts)}


def install(material, body):
    existing = read_link(material, PROPERTY.MP_OPACITY_MASK)
    if existing:
        return {**verify_material(material, body), "changed": False}

    neutral = read_link(material, PROPERTY.MP_BASE_COLOR)
    if not neutral or (body and read_link(material, PROPERTY.MP_EMISSIVE_COLOR)):
        raise RuntimeError(f"Refusing to replace existing cue wiring in {material.get_path_name()}")
    if body:
        output = MATERIALS.get_material_property_input_node_output_name(material, PROPERTY.MP_BASE_COLOR)
        hit = cpd(material, CPD_HIT, 880)
        flash = cpd(material, CPD_FLASH, 1000, vector=True)
        color = custom(material, COLOR_NODE, COLOR_CODE, u.CustomMaterialOutputType.CMOT_FLOAT3, 880,
                       (("NeutralColor", neutral, output), ("HitTint", hit, ""), ("FlashAmount", flash, "A")))
        connect_property(color, PROPERTY.MP_BASE_COLOR)
        light = custom(material, GLOW_NODE, GLOW_CODE, u.CustomMaterialOutputType.CMOT_FLOAT3, 1080,
                       (("HitTint", hit, ""), ("FlashColor", flash, "RGB"), ("FlashAmount", flash, "A")))
        exposure = expression(material, u.MaterialExpressionEyeAdaptationInverse, 100, 1080)
        connect(light, "", exposure, "LightValueInput")
        connect_property(exposure, PROPERTY.MP_EMISSIVE_COLOR)
    progress = cpd(material, CPD_DISSOLVE if body else CPD_PEDESTAL_FADE, 1360)
    fade = custom(material, FADE_NODE, FADE_CODE, u.CustomMaterialOutputType.CMOT_FLOAT1, 1360,
                  (("Progress", progress, ""),))
    material.set_editor_property("blend_mode", u.BlendMode.BLEND_MASKED)
    connect_property(fade, PROPERTY.MP_OPACITY_MASK)
    return {**verify_material(material, body), "changed": True}


def run(args):
    recipe = runpy.run_path(str(Path(args["script"]).with_name("adapt_pilot_ue.py")))
    recipe["checked_project"](args["expected_project_dir"])
    mode = args["mode"]
    if mode not in ("build", "verify"):
        raise ValueError(f"Unknown mode {mode}")
    masters = {key: recipe["required_asset"](recipe[key], u.Material) for key in ("MASTER", "PEDESTAL_MASTER")}
    results = {}
    for key, material in masters.items():
        body = key == "MASTER"
        if mode == "build":
            result = install(material, body)
            if result["changed"]:
                MATERIALS.recompile_material(material)
                recipe["save"](material)
        else:
            result = verify_material(material, body)
        results["body" if body else "pedestal"] = result
    Path(args["out"]).write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__ue_task__":
    run(ARGS)
