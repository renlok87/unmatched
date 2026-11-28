"""Rig and round-trip the exact Jackalope 1b mesh in Blender, without touching the source."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
import numpy as np

SOURCE = "art/pipeline-candidates/ASSET-THE-JACKALOPE-001/20261128-draft-tripo/source/the-jackalope-draft-tripo-6e646a20.glb"
SOURCE_SHA256 = "43762c8907fdf455f9535bfefde49bcdabf728e62ea7f5c012b04bba192aa15e"
CUT = 0.0892
SCALE = 33.6 / 0.32055
DECIMATE_RATIO = 0.22
PAWS = ("fore.L", "fore.R", "hind.L", "hind.R")
CENTERS = {"fore.L": (0.081, -0.226), "fore.R": (-0.081, -0.226),
           "hind.L": (0.191, -0.120), "hind.R": (-0.191, -0.120)}


def parse():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    return parser.parse_args(sys.argv[sys.argv.index("--") + 1:])


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def unit(co):
    return ((co[0] - 0.00002) * SCALE, (co[1] + 0.00464) * SCALE, (co[2] - CUT) * SCALE)


def world(m, mat):
    v = np.empty(len(m.vertices) * 3, dtype=np.float32)
    m.vertices.foreach_get("co", v)
    matrix = np.array(mat)
    return v.reshape(-1, 3).astype(np.float64) @ matrix[:3, :3].T + matrix[:3, 3]


def triangles(m):
    m.calc_loop_triangles()
    f = np.empty(len(m.loop_triangles) * 3, np.int32)
    m.loop_triangles.foreach_get("vertices", f)
    return f.reshape(-1, 3)


def cut_mesh(vertices, faces, upper):
    heights = vertices[faces, 2]
    region = (heights >= CUT) if upper else (heights <= CUT)
    main = faces[region.all(axis=1)]
    joint = faces[region.any(axis=1) & ~region.all(axis=1)]
    extra_vertices, extra_faces = [], []
    borders = {}
    for indices in joint:
        polygon = []
        for index, current in enumerate(indices):
            prior = int(indices[index - 1])
            current = int(current)
            first, second = vertices[prior], vertices[current]
            first_in = bool(first[2] >= CUT) == upper
            second_in = bool(second[2] >= CUT) == upper
            if first_in != second_in:
                key = min(prior, current), max(prior, current)
                if key not in borders:
                    alpha = (CUT - first[2]) / (second[2] - first[2])
                    inter = first + (second - first) * alpha
                    inter[2] = CUT
                    borders[key] = len(vertices) + len(extra_vertices)
                    extra_vertices.append(inter)
                polygon.append(borders[key])
            if second_in:
                polygon.append(current)
        for index in range(1, len(polygon) - 1):
            extra_faces.append((polygon[0], polygon[index], polygon[index + 1]))
    joined = np.concatenate((vertices, np.asarray(extra_vertices)), axis=0)
    main = np.concatenate((main, np.asarray(extra_faces, dtype=np.int32)), axis=0)
    used, inverse = np.unique(main, return_inverse=True)
    return joined[used], inverse.reshape(-1, 3)


def load_source(path):
    bpy.ops.import_scene.gltf(filepath=str(path))
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    if len(meshes) != 1:
        raise RuntimeError("Tripo readback did not yield exactly one mesh")
    ob = meshes[0]
    source_counts = len(ob.data.vertices), len(triangles(ob.data))
    decimator = ob.modifiers.new("DraftRigSampling", "DECIMATE")
    decimator.ratio = DECIMATE_RATIO
    readback = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
    return world(readback.data, readback.matrix_world), triangles(readback.data), source_counts


def make_specs(probe):
    core = [
        ("root", None, (0, 0, CUT), (0, 0, CUT + .048)),
        ("pelvis", "root", (0, .115, .285), (0, .030, .310)),
        ("chest", "pelvis", (0, -.106, .343), (0, -.167, .412)),
        ("neck", "chest", (0, -.140, .428), (0, -.174, .513)),
        ("head", "neck", (0, -.187, .555), (0, -.292, .535)),
        ("tail", "pelvis", (0, .248, .208), (0, .344, .216)),
    ]
    for label in PAWS:
        left = 1 if label.endswith(".L") else -1
        if label.startswith("fore"):
            shoulder, elbow, ankle, toe = (
                (.095, -.103, .300), (.087, -.122, .194),
                (.076, -.182, .127), (.080, -.248, .098),
            )
            parent = "chest"
        else:
            shoulder, elbow, ankle, toe = (
                (.140, .101, .302), (.182, -.057, .203),
                (.194, -.053, .129), (.190, -.149, .099),
            )
            parent = "pelvis"
        upper, lower, paw = probe.names(label)
        chain = [(p[0] * left, p[1], p[2]) for p in (shoulder, elbow, ankle, toe)]
        core.extend([(upper, parent, chain[0], chain[1]), (lower, upper, chain[1], chain[2]),
                     (paw, lower, chain[2], chain[3])])
    return [(name, parent, unit(head), unit(tail)) for name, parent, head, tail in core]


def make_rig(specs):
    data = bpy.data.armatures.new("Jackalope18")
    rig = bpy.data.objects.new("Jackalope18", data)
    bpy.context.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    for name, parent, head, tail in specs:
        bone = data.edit_bones.new(name)
        bone.head, bone.tail = head, tail
        if parent:
            bone.parent = data.edit_bones[parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    for bone in rig.pose.bones:
        bone.rotation_mode = "QUATERNION"
    return rig


def mesh_object(name, pts, faces):
    mesh = bpy.data.meshes.new(name)
    coordinates = (pts - [0.00002, -0.00464, CUT]) * SCALE
    mesh.from_pydata(coordinates.tolist(), [], faces.tolist())
    mesh.update()
    editable = bmesh.new()
    editable.from_mesh(mesh)
    cut_edges = [edge for edge in editable.edges if edge.is_boundary and all(abs(v.co.z) < 1e-5 for v in edge.verts)]
    new_faces = bmesh.ops.holes_fill(editable, edges=cut_edges, sides=0)["faces"]
    bmesh.ops.triangulate(editable, faces=new_faces)
    stats = {"cut_boundary_edges_before": len(cut_edges),
             "uncapped_cut_boundary_edges": sum(edge.is_boundary for edge in cut_edges)}
    editable.to_mesh(mesh)
    editable.free()
    ob = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(ob)
    for polygon in mesh.polygons:
        polygon.use_smooth = True
    np.testing.assert_allclose(world(mesh, ob.matrix_world), np.float32(coordinates), atol=1e-6)
    return ob, stats


def smooth_distance(value, start, end):
    t = np.clip((value - start) / (end - start), 0, 1)
    return t * t * (3 - 2 * t)


def skin_body(mesh, pts, specs, probe):
    xyz = (pts - [0.00002, -0.00464, CUT]) * SCALE
    raw_distance = []
    for name, _, head, tail in specs:
        delta = np.asarray(tail) - head
        proj = np.clip((xyz - head) @ delta / (delta @ delta), 0, 1)
        distance = np.linalg.norm(xyz - (head + proj[:, None] * delta), axis=1)
        if name == "root":
            distance += 15
        if name == "tail":
            distance += (pts[:, 1] < .24) * 10
        raw_distance.append(distance)
    distance = np.stack(raw_distance, axis=1)
    order = np.argsort(distance, axis=1)[:, :3]
    near = np.take_along_axis(distance, order, axis=1)
    weight = 1 / (0.65 + near) ** 3.5
    weight /= weight.sum(axis=1)[:, None]
    names = [s[0] for s in specs]
    name_index = {name: i for i, name in enumerate(names)}
    weights = np.zeros_like(distance)
    weights[np.arange(len(pts))[:, None], order] = weight

    # Vertex zones at the physically observed foot positions. Posterior underbody
    # remains protected when testing legs because it joins the pedestals in the draft.
    fixed = 1 - smooth_distance(pts[:, 2], CUT + .020, CUT + .065)
    weights *= (1 - fixed[:, None])
    weights[:, name_index["root"]] += fixed
    for label, center in CENTERS.items():
        foot_distance = np.linalg.norm(pts[:, :2] - center, axis=1)
        solid, outer = (.061, .076) if label.startswith("fore") else (.045, .062)
        blend = (1 - smooth_distance(foot_distance, solid, outer)) * (1 - smooth_distance(pts[:, 2], .125, .168))
        weights *= (1 - blend[:, None])
        weights[:, name_index[probe.names(label)[-1]]] += blend

    # The ears and antlers travel with the head as outlined in the draft contract.
    head = smooth_distance(pts[:, 2], .545, .620)
    weights *= (1 - head[:, None])
    weights[:, name_index["head"]] += head
    weights[weights < 0.001] = 0
    weights /= weights.sum(axis=1)[:, None]
    # Batch integer weight values while retaining normalized per-vertex sums.
    integer = np.floor(weights * 1000).astype(np.int16)
    residual = 1000 - integer.sum(axis=1)
    integer[np.arange(len(integer)), np.argmax(weights, axis=1)] += residual
    for i, name in enumerate(names):
        group = mesh.vertex_groups.new(name=name)
        vertices = np.flatnonzero(integer[:, i])
        for value in np.unique(integer[vertices, i]):
            group.add(vertices[integer[vertices, i] == value].tolist(), float(value) / 1000, "REPLACE")


def attach(mesh, rig):
    mesh.parent = rig
    mod = mesh.modifiers.new("ActualDraftSkin", "ARMATURE")
    mod.object = rig


def select_contacts(mesh, probe):
    coords = world(mesh.data, mesh.matrix_world)
    supports = {}
    for label, center in CENTERS.items():
        group = mesh.vertex_groups[probe.names(label)[-1]].index
        expected = np.asarray(unit((*center, CUT)))
        close = np.flatnonzero((coords[:, 2] <= .075) & (np.linalg.norm(coords[:, :2] - expected[:2], axis=1) <= (6.25 if label.startswith("fore") else 4.55)))
        kept = [int(i) for i in close if any(g.group == group and g.weight > 0.999 for g in mesh.data.vertices[int(i)].groups)]
        if len(kept) < 12:
            raise ValueError(f"Only {len(kept)} imported contact vertices for {label}")
        supports[label] = kept
    return supports


def pose_frame(frame, bones, probe):
    balance = probe.pulse(frame, 1, 30)
    gesture = probe.pulse(frame, 31, 60)
    hips = Matrix.Translation((1.0 * balance, .5 * balance, -1.0 * balance - .4 * gesture))
    chest = Matrix.Translation((-1.0 * balance, -.65 * balance - 1.2 * gesture, -1.2 * balance - .15 * gesture))
    frames = {"root": bones["root"].matrix_local, "pelvis": hips @ bones["pelvis"].matrix_local,
              "chest": chest @ bones["chest"].matrix_local}
    for label in PAWS:
        upper, lower, paw = (bones[name] for name in probe.names(label))
        torso = chest if label.startswith("fore") else hips
        first = torso @ upper.head_local
        last = paw.head_local.copy()
        if label == "fore.L":
            last += Vector((.5, -1.65, 2.65)) * probe.pulse(frame, 32, 50)
        elif label == "fore.R":
            last += Vector((-.45, -1.4, 2.3)) * probe.pulse(frame, 41, 59)
        knee = probe.solve_knee(first, last, upper.length, lower.length, torso @ lower.head_local)
        frames[upper.name] = probe.aim(upper.matrix_local, first, knee)
        frames[lower.name] = probe.aim(lower.matrix_local, knee, last)
        frames[paw.name] = paw.matrix_local.copy()
        frames[paw.name].translation = last
    return frames


def bake(rig, probe):
    for frame in range(1, 61):
        target = pose_frame(frame, rig.data.bones, probe)
        for name, matrix in target.items():
            bone = rig.pose.bones[name]
            rest = bone.bone.matrix_local
            if bone.parent:
                relative = bone.parent.bone.matrix_local.inverted() @ rest
                bone.matrix_basis = relative.inverted() @ target[bone.parent.name].inverted() @ matrix
            else:
                bone.matrix_basis = rest.inverted() @ matrix
            for attr in ("location", "rotation_quaternion", "scale"):
                bone.keyframe_insert(attr, frame=frame, group=name)


def sample(rig, body, base, probe, *, collision=False):
    scene = bpy.context.scene
    scene.frame_set(1)
    patches = select_contacts(body, probe)
    base_reference = world(base.data, base.matrix_world)
    rest = world(body.data, body.matrix_world)
    polys = triangles(body.data)
    upper = polys[(rest[polys, 2] >= 46).all(axis=1)]
    mid = polys[((rest[polys, 2] >= 4) & (rest[polys, 2] <= 38)).all(axis=1)]
    measurements = {}
    penetration = {}
    contact_centroids = {}
    overlap = {}
    base_err = 0
    for frame in range(1, 61):
        scene.frame_set(frame)
        graph = bpy.context.evaluated_depsgraph_get()
        ev = body.evaluated_get(graph)
        geom = ev.to_mesh()
        pts = world(geom, ev.matrix_world)
        ev.to_mesh_clear()
        base_eval = base.evaluated_get(graph)
        base_geo = base_eval.to_mesh()
        stationary = world(base_geo, base_eval.matrix_world)
        base_eval.to_mesh_clear()
        base_err = max(base_err, float(np.linalg.norm(stationary - base_reference, axis=1).max()))
        penetration[frame] = float(min(0, pts[:, 2].min()))
        patch_verts = {key: pts[ids] for key, ids in patches.items()}
        selected_points = {key: [Vector(v) for v in values] for key, values in patch_verts.items()}
        contact_centroids[frame] = np.stack([patch_verts[key].mean(axis=0) for key in PAWS])
        poses = {bone.name: rig.matrix_world @ bone.matrix for bone in rig.pose.bones}
        measurements[frame] = (selected_points, poses)
        if collision and frame in (1, 16, 41, 50, 60):
            vertices = pts.tolist()
            head_bvh = BVHTree.FromPolygons(vertices, upper.tolist(), all_triangles=True)
            body_bvh = BVHTree.FromPolygons(vertices, mid.tolist(), all_triangles=True)
            overlap[frame] = len(head_bvh.overlap(body_bvh))
    return {
        "anim": probe.mesh_metrics(measurements),
        "stance": probe.stance_report(measurements),
        "contact_patch_vertex_counts": {key: len(ids) for key, ids in patches.items()},
        "base_max_drift_uu": base_err,
        "whole_body_min_relative_to_cut_uu": min(penetration.values()),
        "selected_head_to_torso_overlap_candidates": overlap,
    }, contact_centroids


def preview(body, base, out):
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "MATERIAL"
    scene.display.shading.show_cavity = True
    scene.display.shading.background_type = "WORLD"
    scene.world = bpy.data.worlds.new("RigEvidenceWorld")
    scene.world.color = (.045, .045, .045)
    scene.render.resolution_x = 600
    scene.render.resolution_y = 650
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    for obj, color in [(body, (.64, .68, .71, 1)), (base, (.26, .34, .42, 1))]:
        material = bpy.data.materials.new(obj.name + "Evidence")
        material.diffuse_color = color
        obj.data.materials.clear()
        obj.data.materials.append(material)
    data = bpy.data.cameras.new("RigEvidence")
    data.type = "ORTHO"
    data.ortho_scale = 126
    cam = bpy.data.objects.new("RigEvidence", data)
    scene.collection.objects.link(cam)
    scene.camera = cam
    target = Vector((0, 0, 44))
    cam.location = target + Vector((91, -155, 27))
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.data.clip_end = 500
    files = []
    for frame, name in [(1, "01-neutral"), (16, "16-balance"), (41, "41-fore-left"), (50, "50-fore-right")]:
        scene.frame_set(frame)
        path = out / (name + ".png")
        scene.render.filepath = str(path)
        bpy.ops.render.render(write_still=True)
        files.append(path)
    return files


def topology(rig):
    return {bone.name: bone.parent.name if bone.parent else None for bone in rig.data.bones}


def bool_checks(report, bone_ok):
    anim, stance = report["anim"], report["stance"]
    paws = [p for motion in anim.values() for p in motion["paws"].values()]
    peaks = anim["fore_gesture"]["paws"]
    return {
        "strict_18_bones": bone_ok,
        "four_distinct_ordered_patches": stance["fore_hind_ordered"] and stance["left_right_ordered"] and
            stance["min_centroid_separation_uu"] > 0.7 and stance["support_area_uu2"] > 0,
        "every_designated_sole_stable": all(max(p["max_sole_vertex_displacement_uu"], p["max_abs_z_from_base_uu"]) <= 0.35
                                             for p in paws if p["planted"]),
        "no_sampled_skin_penetration": report["whole_body_min_relative_to_cut_uu"] >= -0.35,
        "independent_forepaw_rises": peaks["fore.L"]["peak_lift_uu"] >= 2 and peaks["fore.R"]["peak_lift_uu"] >= 2 and
                                       peaks["fore.L"]["peak_lift_frame"] + 5 < peaks["fore.R"]["peak_lift_frame"],
        "root_base_fixed": report["base_max_drift_uu"] <= .005 and all(
            m["max_root_translation_uu"] <= .005 and m["max_root_rotation_degrees"] <= .05 for m in anim.values()),
        "returns_to_rest": all(max(p["start_error_uu"], p["return_error_uu"]) <= .01 for p in paws)
            and all(m["max_pose_start_or_return_uu"] <= .01 for m in anim.values()),
        "torso_has_nontrivial_motion": all(m["max_chest_translation_uu"] >= 1 for m in anim.values()),
        "head_z_region_is_separate_from_torso": not any(report["selected_head_to_torso_overlap_candidates"].values()),
    }


def main():
    args = parse()
    args.out.mkdir(parents=True, exist_ok=True)
    source = args.repo / SOURCE
    if digest(source) != SOURCE_SHA256:
        raise ValueError("Unexpected source SHA256")
    proxy = args.repo / "docs/art-pipeline/rig/quadruped-probe-2026-11-28/probe_quadruped.py"
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location("shared_quadruped_probe", proxy)
    probe = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(probe)
    sys.path.insert(0, str(args.repo / "tools/tripo-pipeline/anim"))
    from rig_rules import skeleton_contract_verdict
    bpy.ops.wm.read_factory_settings(use_empty=True)
    vertices, faces, source_counts = load_source(source)
    print(f"Decimation retained {len(faces)} of {source_counts[1]} source triangles", flush=True)
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    upper, upper_faces = cut_mesh(vertices, faces, True)
    lower, lower_faces = cut_mesh(vertices, faces, False)
    print(f"Real cut body {len(upper)} vertices, base {len(lower)} vertices", flush=True)
    specs = make_specs(probe)
    expected = {name: parent for name, parent, _, _ in specs}
    rig = make_rig(specs)
    body, body_cut = mesh_object("JackalopeBody", upper, upper_faces)
    base, base_cut = mesh_object("JackalopeBase", lower, lower_faces)
    skin_body(body, upper, specs, probe)
    base.vertex_groups.new(name="root").add(list(range(len(base.data.vertices))), 1.0, "REPLACE")
    for mesh in (body, base):
        attach(mesh, rig)
    scene = bpy.context.scene
    scene.frame_start, scene.frame_end, scene.render.fps = 1, 60, 30
    bake(rig, probe)
    pre, pre_pts = sample(rig, body, base, probe, collision=True)
    pre["weights"] = probe.weight_report(body)
    pre["checks"] = bool_checks(pre, skeleton_contract_verdict(topology(rig), expected, {}, strict_bones=True)[0] == "pass")
    print(f"Pre-FBX {pre['checks']}", flush=True)
    fbx = args.out / "SK_TheJackalope_1bRigProbe.fbx"
    bpy.ops.object.select_all(action="DESELECT")
    for obj in (rig, body, base):
        obj.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.export_scene.fbx(filepath=str(fbx), use_selection=True, object_types={"ARMATURE", "MESH"},
        add_leaf_bones=False, bake_anim=True, bake_anim_use_all_bones=True, bake_anim_use_nla_strips=False,
        bake_anim_use_all_actions=False, bake_anim_simplify_factor=0, bake_anim_step=1)
    for obj in (body, base, rig):
        bpy.data.objects.remove(obj, do_unlink=True)
    bpy.ops.import_scene.fbx(filepath=str(fbx), use_anim=True, anim_offset=0.0)
    rig = next(obj for obj in scene.objects if obj.type == "ARMATURE")
    body, base = (next(obj for obj in scene.objects if obj.type == "MESH" and obj.name.startswith(name)) for name in
                  ("JackalopeBody", "JackalopeBase"))
    post, post_pts = sample(rig, body, base, probe, collision=True)
    post["weights"] = probe.weight_report(body)
    post["checks"] = bool_checks(post, skeleton_contract_verdict(topology(rig), expected, {}, strict_bones=True)[0] == "pass")
    print(f"Post-FBX {post['checks']}", flush=True)
    differences = np.stack([np.linalg.norm(pre_pts[frame] - post_pts[frame], axis=1) for frame in range(1, 61)])
    report = {
        "schema": "unmatched.actual-creature-rig-probe/1", "asset_id": "ASSET-THE-JACKALOPE-001", "date": "2026-11-28",
        "phase": "1b-draft-only", "production_eligible": False, "blender": bpy.app.version_string,
        "source": {"path": SOURCE, "sha256": SOURCE_SHA256, "verts": source_counts[0], "tris": source_counts[1],
                    "task_id": "6e646a20-f009-4a08-b867-aefba49650e5"},
        "proxy_reference": {"path": proxy.relative_to(args.repo).as_posix(), "sha256": digest(proxy)},
        "unit_scale_uu_per_source_m": SCALE, "split_height_source_m": CUT, "blender_decimation_ratio": DECIMATE_RATIO,
        "decimated_source_counts": {"vertices": len(vertices), "triangles": len(faces)},
        "artificial_cut_cap": {"body": body_cut, "base": base_cut},
        "skin": {"body_vertices": len(upper), "body_triangles": len(triangles(body.data)), "base_vertices": len(lower),
                 "base_triangles": len(triangles(base.data)), "post_fbx_bone_count": len(rig.data.bones), "parents": expected},
        "source_rig": pre, "reimport": post,
        "roundtrip_max_centroid_delta_uu": dict(zip(PAWS, differences.max(axis=0).tolist())),
        "fbx": {"file": fbx.name, "bytes": fbx.stat().st_size, "sha256": digest(fbx)},
        "art_gate": "The supplied 1b is a fused casting. At the pedestal height the posterior underbody and both hind soles share one broad contour. The pilot separates the pedestal by a planar cut and samples four physical toe regions on its derived skin. The additional posterior contact must be removed or revised on production geometry before promotion.",
    }
    normalized = all(r["weights"]["max_sum_error"] <= 0.0001 and not r["weights"]["unweighted_vertices"] for r in (pre, post))
    report["kinematic_probe_pass"] = all(pre["checks"].values()) and all(post["checks"].values()) and \
                                    float(differences.max()) < 0.05 and normalized
    report_path = args.out / "rig-probe.json"
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")
    try:
        renders = preview(body, base, args.out)
    except RuntimeError as exc:
        report["preview_error"] = str(exc)
    else:
        report["renders"] = {render.name: digest(render) for render in renders}
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"JACKALOPE_DRAFT_RIG {report['kinematic_probe_pass']}: {report_path}", flush=True)
    if not report["kinematic_probe_pass"] or not report.get("renders"):
        raise RuntimeError("One or more Blender probe checks failed")


if __name__ == "__main__":
    main()
