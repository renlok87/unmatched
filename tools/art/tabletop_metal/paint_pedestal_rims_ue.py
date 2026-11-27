"""Author and read back the team band on isolated TabletopMetal pedestals."""

import json
import runpy
from pathlib import Path
from types import SimpleNamespace

import unreal as u


# Linear team colors shared with S08TeamPalette.
TEAM_COLORS = {"P1": (0.8070, 0.5271, 0.1441), "P2": (0.1022, 0.2122, 0.3467)}


def make_master(recipe):
    if recipe.ASSETS.does_asset_exist(recipe.PEDESTAL_MASTER):
        material = recipe.required_asset(recipe.PEDESTAL_MASTER, u.Material)
        for node in recipe.MATERIALS.get_material_expressions(material):
            recipe.MATERIALS.delete_material_expression(material, node)
    else:
        material = recipe.create_asset(recipe.PEDESTAL_MASTER, u.Material, u.MaterialFactoryNew())
    expressed = recipe.expression
    position = expressed(material, u.MaterialExpressionWorldPosition, 0)
    local = expressed(material, u.MaterialExpressionTransformPosition, 0,
                      transform_source_type=u.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD,
                      transform_type=u.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_LOCAL)
    radius = expressed(material, u.MaterialExpressionScalarParameter, 190,
                       parameter_name="PedestalRadius", default_value=recipe.PEDESTAL_RADIUS_UU)
    seams = expressed(material, u.MaterialExpressionScalarParameter, 320, parameter_name="TeamSeams")
    inputs = []
    for name in ("LocalPosition", "Radius", "Seams"):
        pin = u.CustomInput()
        pin.set_editor_property("input_name", name)
        inputs.append(pin)
    band = expressed(material, u.MaterialExpressionCustom, 0,
                     code="""float2 xy = LocalPosition.xy / Radius;
float r = length(xy);
float ring = smoothstep(0.75, 0.77, r) * (1 - smoothstep(0.94, 0.96, r));
float sector = abs(frac(atan2(xy.y, xy.x) * (3 / 3.14159265)) - 0.5);
return ring * (1 - Seams * smoothstep(0.44, 0.46, sector));""",
                     inputs=inputs)
    painted = expressed(material, u.MaterialExpressionVectorParameter, 440, parameter_name="TeamTint",
                        default_value=u.LinearColor(*TEAM_COLORS["P1"], 1.0))
    silver = expressed(material, u.MaterialExpressionConstant3Vector, 520,
                        constant=u.LinearColor(*recipe.SILVER, 1.0))
    color = expressed(material, u.MaterialExpressionLinearInterpolate, 0)
    roughness = expressed(material, u.MaterialExpressionConstant, 630, r=recipe.ROUGHNESS)
    metallic = expressed(material, u.MaterialExpressionConstant, 740, r=recipe.METALLIC)
    material_library = recipe.MATERIALS
    for start, end, pin in ((position, local, "Input"), (local, band, "LocalPosition"),
                            (radius, band, "Radius"), (seams, band, "Seams"),
                            (silver, color, "A"), (painted, color, "B"), (band, color, "Alpha")):
        if not material_library.connect_material_expressions(start, "RGB" if start == painted else "", end, pin):
            raise RuntimeError(f"Could not connect tabletop pedestal material input {pin}")
    recipe.connect_property(color, u.MaterialProperty.MP_BASE_COLOR)
    recipe.connect_property(roughness, u.MaterialProperty.MP_ROUGHNESS)
    recipe.connect_property(metallic, u.MaterialProperty.MP_METALLIC)
    material_library.recompile_material(material)
    recipe.save(material)
    return material


def paint_or_check(recipe, name, master, mode):
    _, path = recipe.mesh_paths(name, recipe.METAL_STAGE)
    pedestal = recipe.required_asset(path, u.StaticMesh)
    size = recipe.pedestal_bounds(pedestal)["size"]
    if abs(size[0] - size[1]) > 0.05 or size[0] <= 0:
        raise RuntimeError(f"{name} requires a round tabletop pedestal, got {size}")
    radius = size[0] / 2.0
    materials = recipe.MATERIALS
    results = {}
    for team, color in TEAM_COLORS.items():
        path = recipe.material_path(name, team, pedestal=True)
        instance = recipe.required_asset(path, u.MaterialInstanceConstant)
        tint = u.LinearColor(*color, 1.0)
        seams = float(team == "P2")
        if mode == "build":
            materials.set_material_instance_parent(instance, master)
            if not all((materials.set_material_instance_vector_parameter_value(instance, "TeamTint", tint),
                        materials.set_material_instance_scalar_parameter_value(instance, "PedestalRadius", radius),
                        materials.set_material_instance_scalar_parameter_value(instance, "TeamSeams", seams))):
                raise RuntimeError(f"Could not paint tabletop pedestal {path}")
            materials.update_material_instance(instance)
            recipe.save(instance)
        actual_tint = materials.get_material_instance_vector_parameter_value(instance, "TeamTint")
        actual = [getattr(actual_tint, axis) for axis in "rgb"]
        if (instance.get_editor_property("parent") != master or
                any(abs(value - expected) > 0.0001 for value, expected in zip(actual, color)) or
                abs(materials.get_material_instance_scalar_parameter_value(instance, "PedestalRadius") - radius) > 0.001 or
                materials.get_material_instance_scalar_parameter_value(instance, "TeamSeams") != seams):
            raise RuntimeError(f"Tabletop pedestal parameters did not persist: {path}")
        results[team] = {"material": instance.get_path_name(), "linearTint": color, "seams": int(seams)}
    return {"radiusUU": radius, "mesh": pedestal.get_path_name(), "teams": results}


def run(args):
    recipe = SimpleNamespace(**runpy.run_path(str(Path(args["script"]).with_name("adapt_pilot_ue.py"))))
    recipe.checked_project(args["expected_project_dir"])
    mode = args["mode"]
    if mode not in {"build", "verify"}:
        raise ValueError(f"Unknown mode {mode}")
    master = make_master(recipe) if mode == "build" else recipe.required_asset(recipe.PEDESTAL_MASTER, u.Material)
    report = {"mode": mode, "master": master.get_path_name(),
              "pedestals": {name: paint_or_check(recipe, name, master, mode) for name in args["names"]}}
    Path(args["out"]).write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__ue_task__":
    run(ARGS)
