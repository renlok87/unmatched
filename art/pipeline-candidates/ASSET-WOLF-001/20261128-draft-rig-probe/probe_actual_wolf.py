"""Fit the shared 18-bone probe to the repaired Wolf 1b and verify an FBX round trip."""
import argparse
import importlib.util
import json
from pathlib import Path
import sys

import bpy
from mathutils import Vector
import numpy as np

ASSET = "art/pipeline-candidates/ASSET-WOLF-001"
SOURCE = f"{ASSET}/20261128-draft-tail-repair/source/wolf-draft-tail-repair.glb"
SOURCE_SHA = "0235db7b856b2c3b0a13f92f782c1d89849689a502467fcd1632106bc7d178d8"
REUSE = "art/pipeline-candidates/ASSET-THE-JACKALOPE-001/20261128-draft-rig-probe/probe_actual_jackalope.py"
PROXY = "docs/art-pipeline/rig/quadruped-probe-2026-11-28/probe_quadruped.py"
CUT = .04455
BASE_RADIUS = 33.6
SOURCE_BASE_RADIUS = .339950175992954
SCALE = BASE_RADIUS / SOURCE_BASE_RADIUS
BASE_ORIGIN = (.00012, -.00565, CUT)
# The published helper applies its own known reference origin. Align the Wolf
# XY coordinates to that frame once before calling its mesh/coordinate methods.
OFFSET = np.asarray((.00002, -.00464, CUT)) - BASE_ORIGIN
PAWS = ("fore.L", "fore.R", "hind.L", "hind.R")
SOLES = {"fore.L": (.1056, -.2167), "fore.R": (-.0993, -.2135),
         "hind.L": (.1754, .1068), "hind.R": (-.1738, .1072)}


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


def coordinates(point, jacket):
    return jacket.unit(tuple(np.asarray(point) + OFFSET))


def specs_for_wolf(jacket, motion):
    anatomy = [
        ("root", None, (*BASE_ORIGIN[:2], CUT), (*BASE_ORIGIN[:2], CUT + .048)),
        ("pelvis", "root", (0, .140, .550), (0, .032, .572)),
        ("chest", "pelvis", (0, -.102, .510), (0, -.179, .604)),
        ("neck", "chest", (0, -.159, .595), (0, -.217, .742)),
        ("head", "neck", (0, -.204, .777), (0, -.425, .753)),
        ("tail", "pelvis", (0, .264, .603), (0, .295, .203)),
    ]
    for key in PAWS:
        label, side = key.split(".")
        sign = 1 if side == "L" else -1
        if label == "fore":
            joints = ((.112, -.113, .435), (.096, -.124, .245), (.093, -.174, .096), (.104, -.245, .051))
        else:
            joints = ((.112, .157, .477), (.141, .111, .306), (.172, .169, .095), (.177, .075, .051))
        joints = [(x * sign, y, z) for x, y, z in joints]
        up, low, paw = motion.names(key)
        parent = "chest" if label == "fore" else "pelvis"
        anatomy.extend([(up, parent, joints[0], joints[1]), (low, up, joints[1], joints[2]),
                        (paw, low, joints[2], joints[3])])
    return [(name, parent, coordinates(head, jacket), coordinates(tail, jacket)) for name, parent, head, tail in anatomy]


def weight_wolf(body, points, skeleton, jacket, motion):
    # Distances to directed bone segments in probe coordinates, with explicit toe,
    # distal tail and head ownership over the blends at the joints.
    xyz = (points - BASE_ORIGIN) * SCALE
    distances = []
    for name, _, head, tail in skeleton:
        delta = np.asarray(tail) - head
        along = np.clip((xyz - head) @ delta / (delta @ delta), 0, 1)
        distance = np.linalg.norm(xyz - (head + along[:, None] * delta), axis=1)
        if name == "root":
            distance += 30
        elif name == "tail":
            distance += (1 - jacket.smooth_distance(points[:, 1], .22, .25)) * 20
        distances.append(distance)
    matrix = np.stack(distances, axis=1)
    near = np.argsort(matrix, axis=1)[:, :3]
    near_weights = 1 / (0.75 + np.take_along_axis(matrix, near, axis=1)) ** 4
    weights = np.zeros_like(matrix)
    weights[np.arange(len(points))[:, None], near] = near_weights / near_weights.sum(axis=1)[:, None]
    names = [row[0] for row in skeleton]
    z = points[:, 2]

    def assign(name, mask):
        weights[:] *= (1 - mask[:, None])
        weights[:, names.index(name)] += mask

    for key, center in SOLES.items():
        d = np.linalg.norm(points[:, :2] - center, axis=1)
        toe_mask = (1 - jacket.smooth_distance(d, .080, .116)) * (1 - jacket.smooth_distance(z, .075, .142))
        assign(motion.names(key)[-1], toe_mask)
    head_mask = np.maximum(jacket.smooth_distance(z, .747, .823),
                           (1 - jacket.smooth_distance(points[:, 1], -.350, -.290)) * jacket.smooth_distance(z, .640, .690))
    assign("head", head_mask)
    distal_tail = jacket.smooth_distance(points[:, 1], .221, .250) * (1 - jacket.smooth_distance(z, .458, .584))
    assign("tail", distal_tail)

    weights[weights < .001] = 0
    weights /= weights.sum(axis=1)[:, None]
    integer = np.floor(weights * 1000).astype(np.int16)
    integer[np.arange(len(integer)), np.argmax(weights, axis=1)] += 1000 - integer.sum(axis=1)
    for i, name in enumerate(names):
        group = body.vertex_groups.new(name=name)
        ids = np.flatnonzero(integer[:, i])
        for value in np.unique(integer[ids, i]):
            group.add(ids[integer[ids, i] == value].tolist(), float(value) / 1000, "REPLACE")


def export_import(rig, body, base, out):
    bpy.ops.object.select_all(action="DESELECT")
    for obj in (rig, body, base):
        obj.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.export_scene.fbx(
        filepath=str(out), use_selection=True, object_types={"ARMATURE", "MESH"}, add_leaf_bones=False, bake_anim=True,
        bake_anim_use_all_bones=True, bake_anim_use_nla_strips=False, bake_anim_use_all_actions=False,
        bake_anim_simplify_factor=0, bake_anim_step=1,
    )
    for obj in (body, base, rig):
        bpy.data.objects.remove(obj, do_unlink=True)
    bpy.ops.import_scene.fbx(filepath=str(out), use_anim=True, anim_offset=0.0)
    objects = bpy.context.scene.objects
    return (next(obj for obj in objects if obj.type == "ARMATURE"),
            next(obj for obj in objects if obj.type == "MESH" and obj.name.startswith("WolfBody")),
            next(obj for obj in objects if obj.type == "MESH" and obj.name.startswith("WolfBase")))


def tail_metrics(rig, body, base, jacket):
    sc = bpy.context.scene
    sc.frame_set(1)
    geometry = jacket.world(body.data, body.matrix_world)
    original = geometry / SCALE + BASE_ORIGIN
    tail = body.vertex_groups["tail"].index
    where = np.flatnonzero((original[:, 1] > .253) & (original[:, 2] < .452))
    clean = [int(i) for i in where if any(g.group == tail and g.weight > .999 for g in body.data.vertices[int(i)].groups)]
    if len(clean) < 500:
        raise ValueError(f"Only {len(clean)} unblended distal tail vertices")
    tail_bone = rig.pose.bones["tail"]

    def in_tail_space(pts):
        inv = np.array((rig.matrix_world @ tail_bone.matrix).inverted())
        return pts @ inv[:3, :3].T + inv[:3, 3]

    body_base = jacket.world(base.data, base.matrix_world)
    rear_edge = float(body_base[:, 1].max())
    expected_local = in_tail_space(geometry[clean])
    table = {}
    for frame in (1, 16, 41, 50, 60):
        sc.frame_set(frame)
        evaluated = body.evaluated_get(bpy.context.evaluated_depsgraph_get())
        data = evaluated.to_mesh()
        pts = jacket.world(data, evaluated.matrix_world)[clean]
        evaluated.to_mesh_clear()
        table[str(frame)] = {
            "max_bind_local_error_uu": float(np.linalg.norm(in_tail_space(pts) - expected_local, axis=1).max()),
            "max_from_rest_uu": float(np.linalg.norm(pts - geometry[clean], axis=1).max()),
            "rear_edge_clearance_uu": rear_edge - float(pts[:, 1].max()),
        }
    return {
        "distal_tail_vertex_count": len(clean), "frames": table,
        "rigid_with_motion": all(row["max_bind_local_error_uu"] <= .03 for row in table.values())
                               and table["16"]["max_from_rest_uu"] >= .50,
        "inside_rear_edge_at_sampled_poses": all(row["rear_edge_clearance_uu"] > 0 for row in table.values()),
    }


def side_render(out):
    scene = bpy.context.scene
    camera = scene.camera
    target = Vector((0, -3, 46))
    camera.location = target + Vector((180, 10, 12))
    camera.rotation_euler = (target - camera.location).to_track_quat("-Z", "Y").to_euler()
    scene.frame_set(16)
    p = out / "16-left-tail.png"
    scene.render.filepath = str(p)
    bpy.ops.render.render(write_still=True)
    return p


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    options = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    repo, out = options.repo.resolve(), options.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    sys.dont_write_bytecode = True
    jacket = module("shared_real_skin_probe", repo / REUSE)
    motion = module("shared_quadruped_motion", repo / PROXY)
    sys.path.insert(0, str(repo / "tools/tripo-pipeline/anim"))
    from rig_rules import skeleton_contract_verdict

    source = repo / SOURCE
    if jacket.digest(source) != SOURCE_SHA:
        raise ValueError("Unexpected repaired Wolf source SHA")
    jacket.CUT, jacket.SCALE = CUT, SCALE
    jacket.CENTERS = {key: tuple(np.asarray(value) + OFFSET[:2]) for key, value in SOLES.items()}
    bpy.ops.wm.read_factory_settings(use_empty=True)
    points, faces, source_counts = jacket.load_source(source)
    print(f"Decimation retained {len(faces)} of {source_counts[1]} original faces", flush=True)
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    split_upper, upper_faces = jacket.cut_mesh(points, faces, True)
    split_lower, lower_faces = jacket.cut_mesh(points, faces, False)
    specs = specs_for_wolf(jacket, motion)
    expected = {name: parent for name, parent, _, _ in specs}
    rig = jacket.make_rig(specs)
    rig.name = "Wolf18"
    rig.data.name = "Wolf18"
    body, body_cut = jacket.mesh_object("WolfBody", split_upper + OFFSET, upper_faces)
    base, base_cut = jacket.mesh_object("WolfBase", split_lower + OFFSET, lower_faces)
    weight_wolf(body, split_upper, specs, jacket, motion)
    base.vertex_groups.new(name="root").add(list(range(len(base.data.vertices))), 1.0, "REPLACE")
    for obj in (body, base):
        jacket.attach(obj, rig)
    scene = bpy.context.scene
    scene.frame_start, scene.frame_end, scene.render.fps = 1, 60, 30
    jacket.bake(rig, motion)

    def measure(rig, mesh, pedestal):
        measured, pts = jacket.sample(rig, mesh, pedestal, motion, collision=True)
        measured["weights"] = motion.weight_report(mesh)
        contract = skeleton_contract_verdict(jacket.topology(rig), expected, {}, strict_bones=True)
        measured["checks"] = jacket.bool_checks(measured, contract[0] == "pass")
        print(measured["checks"], flush=True)
        return measured, pts

    pre, pre_pts = measure(rig, body, base)
    fbx = out / "SK_Wolf_1bRigProbe.fbx"
    rig, body, base = export_import(rig, body, base, fbx)
    post, post_pts = measure(rig, body, base)
    tail = tail_metrics(rig, body, base, jacket)
    changes = np.stack([np.linalg.norm(pre_pts[f] - post_pts[f], axis=1) for f in range(1, 61)])
    report = {
        "schema": "unmatched.actual-creature-rig-probe/1", "asset_id": "ASSET-WOLF-001", "date": "2026-11-28",
        "phase": "1b-draft-only", "production_eligible": False, "blender": bpy.app.version_string,
        "source": {"path": SOURCE, "sha256": SOURCE_SHA, "vertices": source_counts[0], "triangles": source_counts[1]},
        "framework": {"path": REUSE, "sha256": jacket.digest(repo / REUSE)},
        "upstream_motion": {"path": PROXY, "sha256": jacket.digest(repo / PROXY)},
        "unit_scale_uu_per_source_m": SCALE, "source_base_origin_m": list(BASE_ORIGIN),
        "decimated_source_counts": {"vertices": len(points), "triangles": len(faces)},
        "artificial_cut_cap": {"body": body_cut, "base": base_cut},
        "skin": {"body_vertices": len(split_upper), "body_triangles": len(jacket.triangles(body.data)),
                 "base_vertices": len(split_lower), "base_triangles": len(jacket.triangles(base.data)),
                 "post_fbx_bone_count": len(rig.data.bones), "parents": expected},
        "source_rig": pre, "reimport": post, "reimport_distal_tail": tail,
        "roundtrip_max_centroid_delta_uu": dict(zip(PAWS, changes.max(axis=0).tolist())),
        "fbx": {"file": fbx.name, "bytes": fbx.stat().st_size, "sha256": jacket.digest(fbx)},
    }
    normalized = all(r["weights"]["max_sum_error"] <= .0001 and not r["weights"]["unweighted_vertices"] for r in (pre, post))
    report["kinematic_probe_pass"] = (
        all(pre["checks"].values()) and all(post["checks"].values()) and
        normalized and tail["rigid_with_motion"] and tail["inside_rear_edge_at_sampled_poses"] and
        float(changes.max()) < .05 and not body_cut["uncapped_cut_boundary_edges"] and not base_cut["uncapped_cut_boundary_edges"]
    )
    render_paths = jacket.preview(body, base, out)
    render_paths.append(side_render(out))
    report["renders"] = {p.name: jacket.digest(p) for p in render_paths}
    output = out / "rig-probe.json"
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"WOLF_DRAFT_RIG {report['kinematic_probe_pass']}: {output}", flush=True)
    if not report["kinematic_probe_pass"]:
        raise RuntimeError("One or more Blender probe checks failed")


if __name__ == "__main__":
    main()
