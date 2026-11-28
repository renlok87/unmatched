"""Recapture affected vertices from the source surface and re-export the budget probe."""

import argparse
import json
from pathlib import Path
from shutil import copyfile
import sys

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import ENVELOPE, PRESET, coordinates, digest, module
from verify import topology

BODY, CLIP, BASE = (
    "SK_Kakodaemon_BudgetProbe.fbx",
    "AM_Kakodaemon_BudgetProbe.fbx",
    "SM_Kakodaemon_BudgetProbe_Base.fbx",
)


def nearest_data(body, queries):
    points = coordinates(body)
    triangles, _ = topology(body)
    tree = BVHTree.FromPolygons(points.tolist(), triangles.tolist(), all_triangles=True)
    names = [g.name for g in body.vertex_groups]
    result = {}
    for vertex, target in queries.items():
        point, _, i, distance = tree.find_nearest(target)
        ids = triangles[i]
        source_triangle = points[ids]
        span = (source_triangle[1:] - source_triangle[0]).T
        v, w = np.linalg.lstsq(
            span, np.asarray(point) - source_triangle[0], rcond=None
        )[0]
        basis = np.maximum(np.array((1 - v - w, v, w)), 0.0)
        basis /= basis.sum()
        field = {}
        for vid, b in zip(ids, basis):
            for item in body.data.vertices[int(vid)].groups:
                name = names[item.group]
                field[name] = field.get(name, 0.0) + b * item.weight
        selection = sorted(field.items(), key=lambda entry: entry[1], reverse=True)[:4]
        total = sum(weight for _, weight in selection if weight > 1e-6)
        result[int(vertex)] = {
            "point": list(point),
            "distance_uu": distance * 100,
            "weights": {
                name: weight / total for name, weight in selection if weight > 1e-6
            },
            "triangle": int(i),
        }
    return result


def export_iteration(
    scene, arm, body, exporter, conversion, normalize, core, preset, out
):
    start, end = map(int, arm.animation_data.action.frame_range)
    scene.frame_start, scene.frame_end = start, end
    references = {
        bone.name: (arm.matrix_world @ bone.matrix_local).inverted()
        for bone in arm.data.bones
    }
    track = []
    for frame in range(start, end + 1):
        scene.frame_set(frame)
        track.append(
            {
                bone.name: arm.matrix_world @ bone.matrix @ references[bone.name]
                for bone in arm.pose.bones
            }
        )
    scene.frame_set(start)
    arm.animation_data_clear()
    for bone in arm.pose.bones:
        bone.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()
    transform = Matrix.Scale(100, 4)
    conversion.uncouple_edit_bone_endpoints(arm)
    normalize.move_to_export_frame(scene, arm, [body], transform)
    arm.name = "Armature"
    conversion.rekey(scene, arm, track, transform)
    arm.animation_data.action.name = "Kakodaemon Budget Probe"
    restore = core.make_fbx_deterministic()
    try:
        core.export_fbx(
            scene, out / BODY, (arm, body), arm, {"ARMATURE", "MESH"}, preset
        )
    finally:
        restore()
    exporter.export(scene, arm, body, out / CLIP, preset, core)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--initial", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument(
        "--method",
        choices=("project", "weights", "both"),
        action="append",
        required=True,
    )
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    repo, source, initial, output = (
        p.resolve() for p in (args.repo, args.source, args.initial, args.out)
    )
    sys.path.insert(0, str(repo / "tools/tripo-pipeline/blender"))
    from candidate_build import core

    exporter = module(
        repo / ENVELOPE / "export-draft-motion.py", "budget_motion_export"
    )
    conversion = module(repo / exporter.FRAME_CONVERT, "budget_frame_convert")
    normalize = module(repo / exporter.EXPORTER, "budget_normalizer")
    preset = core.load_preset(repo / PRESET)
    build = json.loads((initial / "build-readback.json").read_bytes())
    defect = json.loads((initial / "defect-vertices.json").read_bytes())
    assert digest(source) == build["source_sha256"]
    assert defect["initial_clip_sha256"] == build["files"][CLIP]
    for name in (BODY, CLIP, BASE):
        assert digest(initial / name) == build["files"][name]
    scene, _, high = exporter.imported(source, False)
    projected = nearest_data(
        high, {v: defect["vertices"][str(v)]["rest"] for v in defect["shoulder"]}
    )
    print(
        "Projection deltas UU",
        {v: round(row["distance_uu"], 5) for v, row in projected.items()},
        flush=True,
    )
    for method in args.method:
        out = output / method
        out.mkdir(parents=True, exist_ok=False)
        scene, arm, mesh = exporter.imported(initial / CLIP, True)
        world_to_mesh = mesh.matrix_world.inverted()
        for v, mapped in projected.items():
            if method in ("project", "both"):
                mesh.data.vertices[v].co = world_to_mesh @ Vector(mapped["point"])
            if method in ("weights", "both"):
                for group in [item.group for item in mesh.data.vertices[v].groups]:
                    mesh.vertex_groups[group].remove([v])
                for name, weight in mapped["weights"].items():
                    mesh.vertex_groups[name].add([v], weight, "REPLACE")
        for number in defect["radial"]:
            v = int(number)
            vertex = mesh.data.vertices[v]
            point = mesh.matrix_world @ vertex.co
            factor = 0.33591 / point.to_2d().length
            assert 0.999 < factor < 1
            point.x *= factor
            point.y *= factor
            vertex.co = world_to_mesh @ point
        mesh.data.update()
        expected = coordinates(mesh)
        copyfile(initial / BASE, out / BASE)
        export_iteration(
            scene, arm, mesh, exporter, conversion, normalize, core, preset, out
        )
        _, _, check = exporter.imported(out / CLIP, True)
        assert len(check.data.vertices) == len(expected)
        delta = float(np.linalg.norm(coordinates(check) - expected, axis=1).max() * 100)
        assert delta < 0.001, delta
        result = build | {
            "files": {name: digest(out / name) for name in (BODY, CLIP, BASE)},
            "bind_readback_max_delta_uu": delta,
            "repair": {
                "method": method,
                "source_projections": projected,
                "radial_vertices": list(map(int, defect["radial"])),
                "initial_clip_sha256": build["files"][CLIP],
            },
        }
        (out / "build-readback.json").write_text(
            json.dumps(result, indent=2) + "\n", encoding="utf-8"
        )
        print(method, result["files"], flush=True)


if __name__ == "__main__":
    main()
