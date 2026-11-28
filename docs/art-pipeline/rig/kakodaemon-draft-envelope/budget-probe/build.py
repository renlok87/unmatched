"""Build an offline Kakodaemon draft with a separate pedestal and tabletop triangle budget."""

import argparse
from hashlib import file_digest
import importlib.util
import json
from pathlib import Path
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector
import numpy as np

CUT_M = 0.0655
BASE_RADIUS_M = 0.2935
RADIUS_LIMIT_UU = 33.6
FIGURE_BUDGET = 45000
BASE_BUDGET = 2500
ENVELOPE = Path("docs/art-pipeline/rig/kakodaemon-draft-envelope")
PRESET = Path("blender/_tools/presets/UM_FBX_v1.json")


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


def coordinates(obj):
    points = np.empty((len(obj.data.vertices), 3), np.float32)
    obj.data.vertices.foreach_get("co", points.ravel())
    matrix = np.asarray(obj.matrix_world, np.float64)
    return points @ matrix[:3, :3].T + matrix[:3, 3]


def triangle_count(obj):
    obj.data.calc_loop_triangles()
    return len(obj.data.loop_triangles)


def mesh_cut(body):
    location = body.matrix_world.inverted() @ Vector((0, 0, CUT_M))
    normal = (body.matrix_world.to_3x3().transposed() @ Vector((0, 0, 1))).normalized()
    geometry = bmesh.new()
    try:
        geometry.from_mesh(body.data)
        section = bmesh.ops.bisect_plane(
            geometry,
            geom=[*geometry.verts, *geometry.edges, *geometry.faces],
            dist=1e-5,
            plane_co=location,
            plane_no=normal,
            clear_inner=True,
        )
        rim = [
            edge
            for edge in section["geom_cut"]
            if isinstance(edge, bmesh.types.BMEdge) and edge.is_boundary
        ]
        assert rim
        filled = bmesh.ops.holes_fill(geometry, edges=rim, sides=0)["faces"]
        assert len(filled) == 1, len(filled)
        bmesh.ops.recalc_face_normals(geometry, faces=filled)
        bmesh.ops.triangulate(geometry, faces=filled)
        boundary = sum(not edge.is_manifold for edge in geometry.edges)
        assert boundary == 0, boundary
        geometry.to_mesh(body.data)
    finally:
        geometry.free()
    body.data.update()
    return len(rim)


def reduce(scene, body):
    bpy.ops.object.select_all(action="DESELECT")
    body.select_set(True)
    scene.view_layers[0].objects.active = body
    modifier = body.modifiers.new("Tabletop triangle budget", "DECIMATE")
    modifier.ratio = (FIGURE_BUDGET - 32) / triangle_count(body)
    modifier.use_collapse_triangulate = True
    bpy.ops.object.modifier_move_up(modifier=modifier.name)
    bpy.ops.object.modifier_apply(modifier=modifier.name)
    result = triangle_count(body)
    assert 0 < result <= FIGURE_BUDGET
    geometry = bmesh.new()
    try:
        geometry.from_mesh(body.data)
        non_manifold = sum(not edge.is_manifold for edge in geometry.edges)
        assert non_manifold == 0, non_manifold
    finally:
        geometry.free()
    return result


def normalize_weights(body, anchor_ceiling):
    points = coordinates(body)
    root = body.vertex_groups["root"]
    anchors = np.flatnonzero(points[:, 2] <= anchor_ceiling)
    anchored = set(anchors)
    for vertex in body.data.vertices:
        weights = sorted(
            ((item.group, item.weight) for item in vertex.groups if item.weight > 1e-5),
            key=lambda item: item[1],
            reverse=True,
        )[:4]
        if vertex.index in anchored:
            weights = [(root.index, 1.0)]
        assert weights, vertex.index
        total = sum(weight for _, weight in weights)
        for group in [item.group for item in vertex.groups]:
            body.vertex_groups[group].remove([vertex.index])
        for group, weight in weights:
            body.vertex_groups[group].add([vertex.index], weight / total, "REPLACE")
    return len(anchors)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    repo, source, out = (p.resolve() for p in (args.repo, args.source, args.out))
    assert bpy.app.background and not out.is_relative_to(repo)
    out.mkdir(parents=True, exist_ok=True)
    watch = json.loads((repo / ENVELOPE / "motion-fbx-readback.json").read_bytes())
    anchor_ceiling = json.loads(
        (repo / ENVELOPE / "stock-contact/prep-readback.json").read_bytes()
    )["anchor_ceiling_m"]
    assert digest(source) == watch["export_sha256"]
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(repo / "tools/art/tabletop_metal"))
    from build_merlin_cast_preview import make_pedestal, BASE_RADIUS_UU, core

    exporter = module(repo / ENVELOPE / "export-draft-motion.py", "draft_motion_export")
    conversion = exporter.module(repo / exporter.FRAME_CONVERT, "draft_frame_convert")
    normalize = exporter.module(repo / exporter.EXPORTER, "draft_export")
    # Reuse the same normalization module that exported the source animation.

    scene, arm, body = exporter.imported(source, True)
    frame_from, frame_to = map(int, watch["action_frame_range"])
    scene.frame_start, scene.frame_end = frame_from, frame_to
    expected_mesh = len(body.data.vertices)
    expected_triangles = triangle_count(body)
    assert (
        expected_mesh == watch["geometry_vertices"]
        and expected_triangles == watch["geometry_triangles"]
    )
    scene.frame_set(frame_from)
    rim = mesh_cut(body)
    after_cut = triangle_count(body)
    print("Cut", rim, "closed section edges", after_cut, flush=True)
    figure_triangles = reduce(scene, body)
    anchors = normalize_weights(body, anchor_ceiling)
    body.name = body.data.name = "SK_Kakodaemon_BudgetProbe"
    print(
        "Reduced",
        figure_triangles,
        "triangles;",
        anchors,
        "anchored vertices",
        flush=True,
    )

    reference_geometry = coordinates(body)
    bind_inverse = {
        bone.name: (arm.matrix_world @ bone.matrix_local).inverted()
        for bone in arm.data.bones
    }
    motions = []
    for frame in range(frame_from, frame_to + 1):
        scene.frame_set(frame)
        motions.append(
            {
                bone.name: arm.matrix_world @ bone.matrix @ bind_inverse[bone.name]
                for bone in arm.pose.bones
            }
        )
    scene.frame_set(frame_from)
    arm.animation_data_clear()
    for bone in arm.pose.bones:
        bone.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()
    conversion.uncouple_edit_bone_endpoints(arm)
    normalize.move_to_export_frame(scene, arm, [body], Matrix.Scale(100, 4))
    arm.name = "Armature"
    conversion.rekey(scene, arm, motions, Matrix.Scale(100, 4))
    arm.animation_data.action.name = "Kakodaemon Budget Probe"
    preset = core.load_preset(repo / PRESET)
    sk_file = out / "SK_Kakodaemon_BudgetProbe.fbx"
    motion_file = out / "AM_Kakodaemon_BudgetProbe.fbx"
    base_file = out / "SM_Kakodaemon_BudgetProbe_Base.fbx"
    assert not any(p.exists() for p in (sk_file, motion_file, base_file))
    base = make_pedestal(scene, CUT_M)
    base.name = base.data.name = base_file.stem
    for vertex in base.data.vertices:
        radius = vertex.co.to_2d().length
        factor = (radius + BASE_RADIUS_M - BASE_RADIUS_UU / 100) / radius
        vertex.co.x *= factor
        vertex.co.y *= factor
    base.data.transform(Matrix.Scale(100, 4))
    base_triangles = triangle_count(base)
    assert base_triangles <= BASE_BUDGET
    core.export_pair(scene, arm, (body,), base, preset, sk_file, base_file)
    exporter.export(scene, arm, body, motion_file, preset, core)
    print(
        "Exported files",
        [p.name for p in (sk_file, motion_file, base_file)],
        flush=True,
    )

    scene, arm, body = exporter.imported(motion_file, True)
    assert tuple(arm.animation_data.action.frame_range) == (frame_from, frame_to)
    assert len(body.data.vertices) == len(reference_geometry)
    assert triangle_count(body) == figure_triangles
    err = float(
        np.linalg.norm(coordinates(body) - reference_geometry, axis=1).max() * 100
    )
    assert err < 0.001, err
    report = {
        "source_sha256": watch["export_sha256"],
        "files": {p.name: digest(p) for p in (sk_file, motion_file, base_file)},
        "cut_plane_uu": CUT_M * 100,
        "base_radius_uu": BASE_RADIUS_M * 100,
        "cap_boundary_edges": rim,
        "fused_source_triangles": expected_triangles,
        "body_after_cut_triangles": after_cut,
        "body_triangles": figure_triangles,
        "base_triangles": base_triangles,
        "anchor_ceiling_uu": anchor_ceiling * 100,
        "anchor_vertices": anchors,
        "bind_readback_max_delta_uu": err,
        "scope": "Offline reduction and root-contact candidate based on the approved 1b source.",
    }
    (out / "build-readback.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    print("RESULT", report, flush=True)


if __name__ == "__main__":
    main()
