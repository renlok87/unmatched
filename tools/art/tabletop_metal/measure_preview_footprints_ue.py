"""Measure board-plane radial envelopes around the root of each tabletop mesh."""

import json
import math
import runpy
from pathlib import Path
from types import SimpleNamespace

import unreal as u


def vertex_radius(asset, copy_from_asset):
    mesh = u.DynamicMesh()
    _, outcome = copy_from_asset(asset, mesh, u.GeometryScriptCopyMeshFromAssetOptions(),
                                u.GeometryScriptMeshReadLOD())
    if "SUCCESS" not in str(outcome).upper():
        raise RuntimeError(f"Could not read mesh geometry from {asset.get_path_name()}: {outcome}")
    _, vectors, _ = u.GeometryScript_MeshQueries.get_all_vertex_positions(mesh, True)
    positions = u.GeometryScript_List.convert_vector_list_to_array(vectors)
    return max(math.hypot(point.x, point.y) for point in positions)


def run(args):
    recipe = SimpleNamespace(**runpy.run_path(str(Path(args["script"]).with_name("adapt_pilot_ue.py"))))
    recipe.checked_project(args["expected_project_dir"])
    output = {}
    for name in args["names"]:
        body_path, pedestal_path = recipe.mesh_paths(name, recipe.METAL_STAGE)
        body = recipe.required_asset(body_path, u.SkeletalMesh)
        pedestal = recipe.required_asset(pedestal_path, u.StaticMesh)
        copy = u.GeometryScript_AssetUtils
        output[name] = {"bodyRadiusUU": vertex_radius(body, copy.copy_mesh_from_skeletal_mesh),
                        "pedestalRadiusUU": vertex_radius(pedestal, copy.copy_mesh_from_static_mesh)}
    Path(args["out"]).write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__ue_task__":
    run(ARGS)
