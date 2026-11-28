"""Replay floor-aware single-paw sweeps on the saved Jackalope skin."""
import argparse
from collections import Counter
import heapq
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree
import numpy as np

SAMPLES = 65
FLOOR_MARGIN_UU = 0.10
TARGET_TOLERANCE_UU = 0.001
ORIENTATION_TOLERANCE_DEGREES = 0.10


def joint(rig, bone):
    """Return the posed joint head and orientation in Blender world space."""
    transform = rig.matrix_world @ bone.matrix
    return transform.translation, transform.to_quaternion()


def rotate_world(rig, bone, delta):
    _, before = joint(rig, bone)
    bone.rotation_quaternion = bone.rotation_quaternion @ (before.inverted() @ delta @ before)
    bpy.context.view_layer.update()


def lift_paw(rig, chain, target, solve_two_bone):
    """Preserve the FK ankle's orientation while solving to an elevated target."""
    upper, lower, paw = chain
    hip, _ = joint(rig, upper)
    knee, _ = joint(rig, lower)
    ankle, rotation = joint(rig, paw)
    first, second = (knee - hip).length, (ankle - knee).length
    target_knee, reached = solve_two_bone(hip, target, first, second, knee - hip)
    if not reached:
        raise ValueError("Elevated paw target is out of reach")
    rotate_world(rig, upper, (knee - hip).rotation_difference(target_knee - hip))
    knee_now, _ = joint(rig, lower)
    ankle_now, _ = joint(rig, paw)
    rotate_world(rig, lower, (ankle_now - knee_now).rotation_difference(target - knee_now))
    _, current_orientation = joint(rig, paw)
    rotate_world(rig, paw, rotation @ current_orientation.inverted())

    hip_now, _ = joint(rig, upper)
    knee_now, _ = joint(rig, lower)
    ankle_now, rotation_now = joint(rig, paw)
    angle = rotation.rotation_difference(rotation_now).angle
    segment_error = max(abs((knee_now - hip_now).length - first), abs((ankle_now - knee_now).length - second))
    return (ankle_now - target).length, segment_error, math.degrees(min(angle, 2 * math.pi - angle))


def smooth_local_weights(mesh, rest, edges, fixed, seed_edges, radius, passes):
    weights = np.zeros((len(rest),len(mesh.vertex_groups)), dtype=np.float64)
    for vertex in mesh.data.vertices:
        for group in vertex.groups:
            weights[vertex.index,group.group] = group.weight
    edge_lengths = np.linalg.norm(rest[edges[:,0]]-rest[edges[:,1]],axis=1)
    adjacency = [[] for _ in rest]
    for (a,b),length in zip(edges,edge_lengths,strict=True):
        adjacency[a].append((b,length))
        adjacency[b].append((a,length))
    nearest = {}
    queue = [(0.0,int(vertex)) for vertex in np.unique(edges[seed_edges])]
    heapq.heapify(queue)
    while queue:
        distance, vertex = heapq.heappop(queue)
        if vertex in nearest:
            continue
        nearest[vertex] = distance
        for neighbor,length in adjacency[vertex]:
            if neighbor not in nearest and distance+length < radius:
                heapq.heappush(queue,(distance+length, int(neighbor)))
    active = sorted(set(nearest)-set(fixed))
    if not active:
        raise RuntimeError("The constrained patch has no editable vertices")
    links = {idx:np.array([a for a,_ in adjacency[idx]],dtype=np.intp) for idx in active}
    falloff = np.array([0.64*(1.0-nearest[idx]/radius)**2 for idx in active])[:,None]
    updated = weights.copy()
    for _ in range(passes):
        averages = np.stack([updated[links[idx]].mean(axis=0) for idx in active])
        updated[active] += falloff*(averages-updated[active])
    changed = []
    for index in active:
        selected = np.argsort(updated[index])[-4:]
        target = np.zeros(updated.shape[1])
        target[selected] = updated[index,selected]
        target[target<1e-6] = 0
        target /= target.sum()
        if np.abs(target-weights[index]).sum()<1e-5:
            continue
        for group in list(mesh.data.vertices[index].groups):
            mesh.vertex_groups[group.group].remove([index])
        for group in np.flatnonzero(target):
            mesh.vertex_groups[int(group)].add([index],float(target[group]),"REPLACE")
        changed.append(index)
    return {"radiusBeforeDisplayScaleUU": radius, "iterations": passes, "sourceFaultEdges":len(seed_edges),
            "candidateVertices":len(active), "changedVertices":len(changed), "changedVertexIndices":changed}


def snapshot(mesh, rig, verifier, geometry):
    data = mesh.data
    uv = np.empty(len(data.loops)*2, np.float32)
    normals = np.empty(len(data.loops)*3, np.float32)
    data.uv_layers.active.uv.foreach_get("vector", uv)
    data.corner_normals.foreach_get("vector", normals)
    return {
        "neutral": verifier.positions(mesh),
        "faces": [tuple(p.vertices) for p in data.polygons],
        "materialNames": [m.name for m in data.materials],
        "faceMaterials": [p.material_index for p in data.polygons],
        "uv": uv,
        "normals": normals,
        "bones": {bone.name: (bone.parent.name if bone.parent else None,
                              (rig.matrix_world @ bone.matrix_local),
                              (rig.matrix_world @ bone.tail_local))
                  for bone in rig.data.bones},
        "weights": geometry.weight_readback(mesh),
    }


def compare_export(old, new, scale, soles, verifier):
    for field in ("faces", "materialNames", "faceMaterials"):
        verifier.require(old[field] == new[field], f"FBX changed {field}")
    verifier.require(old["bones"].keys() == new["bones"].keys(), "Bone list changed")
    rest_error = float(np.linalg.norm(new["neutral"] - old["neutral"], axis=1).max()) * scale
    uv_error = float(np.max(np.abs(old["uv"] - new["uv"])))
    normal_error = float(np.linalg.norm((old["normals"] - new["normals"]).reshape((-1, 3)), axis=1).max())
    bone_errors = []
    for name, (parent, before, tail) in old["bones"].items():
        new_parent, after, new_tail = new["bones"][name]
        verifier.require(parent == new_parent, "Bone hierarchy changed")
        angle = before.to_quaternion().rotation_difference(after.to_quaternion()).angle
        bone_errors.append(((before.translation - after.translation).length * 100,
                            (tail - new_tail).length * 100, math.degrees(min(angle, 2 * math.pi - angle))))
    weight_errors = np.array([sum(abs(a.get(bone, 0) - b.get(bone, 0)) for bone in a.keys() | b.keys())
                              for a, b in zip(old["weights"], new["weights"], strict=True)])
    report = {
        "vertices": len(new["neutral"]),
        "triangles": len(new["faces"]),
        "neutralPositionMaxDeltaUU": rest_error,
        "uv0MaxDelta": uv_error,
        "cornerNormalMaxDelta": normal_error,
        "maxBindHeadDeltaUU": max(row[0] for row in bone_errors),
        "maxBindTailDeltaUU": max(row[1] for row in bone_errors),
        "maxBindRotationDeltaDegrees": max(row[2] for row in bone_errors),
        "changedSkinVertices": int(np.count_nonzero(weight_errors > 1e-5)),
        "soleWeightsMaxDelta": float(weight_errors[np.concatenate(list(soles.values()))].max()),
        "maxInfluences": max(map(len, new["weights"])),
        "maxSkinNormalizationError": max(abs(sum(w.values()) - 1) for w in new["weights"]),
    }
    verifier.require(rest_error <= 1e-4 and uv_error <= 1e-6 and normal_error <= 0.02, "FBX surface changed")
    verifier.require(max(report["maxBindHeadDeltaUU"], report["maxBindTailDeltaUU"]) <= 1e-4
                     and report["maxBindRotationDeltaDegrees"] <= 0.01, "FBX bind pose changed")
    verifier.require(report["soleWeightsMaxDelta"] <= 1e-6 and report["maxInfluences"] <= 4
                     and report["maxSkinNormalizationError"] <= 1e-6, "FBX skin constraints changed")
    return report


def export_body(repo, mesh, rig, output):
    from candidate_build import core

    if output.exists() or output.suffix.lower() != ".fbx":
        raise RuntimeError("The export target must be a new FBX")
    preset = core.load_preset(repo / "blender/_tools/presets/UM_FBX_v1.json")
    objects = (rig, mesh)
    previous = {obj: obj.matrix_world.copy() for obj in objects}
    centimeters = Matrix.Scale(100.0, 4)
    restore = core.make_fbx_deterministic()
    try:
        for obj in objects:
            obj.matrix_world = centimeters @ previous[obj]
            bpy.context.view_layer.update()
        core.export_fbx(bpy.context.scene, output, objects, rig, {"ARMATURE", "MESH"}, preset)
    finally:
        restore()
        for obj in objects:
            obj.matrix_world = previous[obj]
            bpy.context.view_layer.update()


def run_probe(repo, patch, radius, passes, candidate, export):
    sys.path.insert(0, str(repo/"tools/art/tabletop_metal"))
    sys.path.insert(0, str(repo/"tools/tripo-pipeline/anim"))
    import clip_author
    import measure_creature_probe_transitions as verifier
    import rig_probe_common as geometry

    plan = json.loads((repo/verifier.PLAN).read_bytes())
    figure = next(entry["figure"] for entry in plan["figures"] if entry["key"] == "TheJackalope")
    sources = figure["offlineGeometry"]
    for part in ("body", "base"):
        source = sources[part]
        verifier.require(verifier.sha(repo/source["path"]) == source["sha256"], f"{part} source hash changed")
    scale = figure["scale"]
    uu_per_meter = scale*100.0
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mesh, rig = geometry.import_geometry(repo/sources["body"]["path"])
    original = None
    if candidate:
        original = snapshot(mesh, rig, verifier, geometry)
        bpy.ops.wm.read_factory_settings(use_empty=True)
        mesh, rig = geometry.import_geometry(candidate)
    base, _ = geometry.import_geometry(repo/sources["base"]["path"])
    if rig is None or len(rig.pose.bones) != 18:
        raise RuntimeError("The final 18-bone production rig is required")
    for bone in rig.pose.bones:
        bone.rotation_mode = "QUATERNION"
        bone.rotation_quaternion = Quaternion()
    bpy.context.view_layer.update()

    rest, pedestal = verifier.positions(mesh), verifier.positions(base)
    deck = float(pedestal[:, 2].max())
    surface = BVHTree.FromPolygons(pedestal.tolist(), [list(face.vertices) for face in base.data.polygons])
    neutral_clearance = verifier.clearance(rest, deck, surface)*scale
    base_radius = float(np.linalg.norm(pedestal[:, :2], axis=1).max())*scale
    weights = geometry.weight_readback(mesh)
    sole_reference, sole_weights = (original["neutral"], original["weights"]) if original else (rest, weights)
    bottom = float(sole_reference[:, 2].min())
    soles = {
        paw: np.array([i for i, weight in enumerate(sole_weights)
                       if sole_reference[i, 2] < bottom + 0.3 and weight.get(paw, 0) > 0.95], dtype=np.intp)
        for paw in verifier.QUADRUPED_CONTACTS
    }
    if not all(len(mask) for mask in soles.values()):
        raise RuntimeError("One or more sole masks are empty")

    comparison = compare_export(original, snapshot(mesh, rig, verifier, geometry), scale, soles, verifier) if original else None
    edges = np.empty(len(mesh.data.edges)*2, dtype=np.int32)
    mesh.data.edges.foreach_get("vertices",edges)
    edge_list = edges.reshape((-1,2))
    patch_report = None
    if patch:
        prior = json.loads(patch.read_bytes())
        if prior["body"] != sources["body"]:
            raise RuntimeError("Patch evidence belongs to a different body FBX")
        seed_edges = sorted({edge for trial in prior["results"] for edge in
                             trial["uncorrectedSevereEdgeIds"]+trial["correctedSevereEdgeIds"]})
        if not seed_edges:
            raise RuntimeError("Patch evidence has no fault edges")
        patch_report = smooth_local_weights(mesh,rest,edge_list,np.concatenate(list(soles.values())),seed_edges,radius,passes)
        bpy.context.view_layer.update()
        patch_report["neutralGeometryDeltaUU"] = float(np.linalg.norm(verifier.positions(mesh)-rest,axis=1).max())*scale
        weights = geometry.weight_readback(mesh)
    edge_a, edge_b = edge_list.T
    rest_len = np.linalg.norm(rest[edge_a]-rest[edge_b],axis=1)
    height = float(np.ptp(rest[:, 2]))
    fractions = [i/(SAMPLES-1) for i in range(SAMPLES)]
    rows = []
    for part in ("fore", "hind"):
        for side in ("L", "R"):
            names = tuple(f"{part}_{segment}.{side}" for segment in ("upper","lower","paw"))
            upper, lower, paw = chain = tuple(rig.pose.bones[name] for name in names)
            if lower.parent != upper or paw.parent != lower:
                raise RuntimeError(f"{names} is not an approved contiguous chain")
            parked = np.concatenate([indices for name,indices in soles.items() if name != paw.name])

            def fk(degrees, alpha):
                upper.rotation_quaternion = Quaternion((0,0,1), math.radians(degrees*alpha))
                lower.rotation_quaternion = Quaternion()
                paw.rotation_quaternion = Quaternion()
                bpy.context.view_layer.update()

            for degrees in (6, -6):
                before = []
                raw_warnings, raw_severe = set(), set()
                lift_per_fraction = 0.0
                for t in fractions:
                    alpha = t*t*(3-2*t)
                    fk(degrees, alpha)
                    raw = verifier.positions(mesh)
                    floor = verifier.clearance(raw,deck,surface)*scale
                    before.append(floor)
                    raw_lengths = np.linalg.norm(raw[edge_a]-raw[edge_b],axis=1)
                    raw_growth = raw_lengths-rest_len
                    raw_warnings.update(np.flatnonzero((raw_lengths>rest_len*3) & (raw_growth>height*.01)))
                    raw_severe.update(np.flatnonzero((raw_lengths>rest_len*5) & (raw_growth>height*.02)))
                    extra = neutral_clearance - floor
                    if alpha and extra > verifier.ADDITIONAL_DECK_DEPTH_LIMIT:
                        lift_per_fraction = max(lift_per_fraction, extra/alpha)
                if lift_per_fraction:
                    lift_per_fraction += FLOOR_MARGIN_UU
                after, body_radius = [], 0.0
                max_held = max_target = max_length = max_facing = 0.0
                warn_edges, fail_edges = set(), set()
                for t in fractions:
                    alpha = t*t*(3-2*t)
                    fk(degrees, alpha)
                    if alpha and lift_per_fraction:
                        ankle, _ = joint(rig, paw)
                        target = ankle + Vector((0,0,lift_per_fraction*alpha/uu_per_meter))
                        error, lengths, facing = lift_paw(rig,chain,target,clip_author.two_bone)
                        max_target = max(max_target,error*uu_per_meter)
                        max_length = max(max_length,lengths*uu_per_meter)
                        max_facing = max(max_facing,facing)
                    posed = verifier.positions(mesh)
                    minimum = verifier.clearance(posed,deck,surface)*scale
                    after.append(minimum)
                    body_radius = max(body_radius,float(np.linalg.norm(posed[:,:2],axis=1).max())*scale)
                    max_held = max(max_held,float(np.linalg.norm(posed[parked]-rest[parked],axis=1).max())*scale)
                    edge_len = np.linalg.norm(posed[edge_a]-posed[edge_b],axis=1)
                    growth = edge_len-rest_len
                    warn_edges.update(np.flatnonzero((edge_len>rest_len*3) & (growth>height*.01)))
                    fail_edges.update(np.flatnonzero((edge_len>rest_len*5) & (growth>height*.02)))
                fk(degrees,0.0)
                raw_pairs = sorted(raw_severe)
                raw_examples = [
                    {"edge": int(e), "vertices": [int(edge_a[e]), int(edge_b[e])],
                     "pointsUU": [rest[edge_a[e]].tolist(), rest[edge_b[e]].tolist()],
                     "weights": [weights[edge_a[e]], weights[edge_b[e]]], "restLengthUU": float(rest_len[e])}
                    for e in raw_pairs[::max(1,len(raw_pairs)//4)][:5]
                ]
                rows.append({
                    "chain": names, "localZDegrees": degrees, "samplesEach": SAMPLES,
                    "peakVerticalTargetShiftUU": lift_per_fraction,
                    "uncorrectedWorstClearanceUU": min(before), "correctedWorstClearanceUU": min(after),
                    "uncorrectedWorstSample": before.index(min(before)),
                    "correctedWorstSample": after.index(min(after)),
                    "maximumBodyRadiusUU": body_radius,
                    "heldSoleDriftUU": max_held, "ankleTargetErrorUU": max_target,
                    "segmentLengthErrorUU": max_length, "ankleRotationErrorDegrees": max_facing,
                    "uncorrectedSkinStretchWarningEdges": len(raw_warnings),
                    "uncorrectedSevereExamples": raw_examples,
                    "uncorrectedSevereEdgeIds": [int(e) for e in raw_pairs],
                    "correctedSevereEdgeIds": sorted(int(e) for e in fail_edges),
                    "uncorrectedSkinStretchSevereEdges": len(raw_severe),
                    "skinStretchWarningEdges": len(warn_edges), "skinStretchSevereEdges": len(fail_edges),
                    "skinStretchNewSevereEdges": len(fail_edges-raw_severe),
                    "severeBonePairs": dict(Counter(
                        '|'.join(sorted((max(weights[edge_a[e]],key=weights[edge_a[e]].get),
                                         max(weights[edge_b[e]],key=weights[edge_b[e]].get)))) for e in fail_edges)),

                    "resetToRestErrorUU": float(np.linalg.norm(verifier.positions(mesh)-rest,axis=1).max())*scale,
                })
    report = {"schema":1, "character":"TheJackalope", "body":sources["body"], "base":sources["base"],
              "blenderVersion":bpy.app.version_string, "scale":scale, "boneCount":len(rig.pose.bones),
              "sampleDefinition":"65 independent evaluations of smoothstep from rest to ±6° around local upper Z",
              "axes":"World +Z lift; FK ankle XY and world rotation retained",
              "baseRadiusUU":base_radius, "envelopeLimitUU":verifier.CELL_RADIUS_LIMIT,
              "neutralDeckClearanceUU":neutral_clearance, "heldSoleCounts":{name:len(ids) for name,ids in soles.items()},
              "weightPatch": patch_report, "roundtripPreservation": comparison, "results":rows}
    failed = []
    for row in rows:
        test_gates = {
            "floor": row["correctedWorstClearanceUU"] >= neutral_clearance-verifier.ADDITIONAL_DECK_DEPTH_LIMIT,
            "heldSoles": row["heldSoleDriftUU"] <= verifier.CONTACT_LIMIT,
            "radius": max(base_radius,row["maximumBodyRadiusUU"]) <= verifier.CELL_RADIUS_LIMIT+verifier.RADIUS_EPSILON,
            "ankleTarget": row["ankleTargetErrorUU"] <= TARGET_TOLERANCE_UU,
            "segmentLength": row["segmentLengthErrorUU"] <= TARGET_TOLERANCE_UU,
            "ankleOrientation": row["ankleRotationErrorDegrees"] <= ORIENTATION_TOLERANCE_DEGREES,
            "skin": row["skinStretchSevereEdges"] == 0,
            "restReset": row["resetToRestErrorUU"] <= TARGET_TOLERANCE_UU,
        }
        row["gates"] = test_gates
        if not all(test_gates.values()):
            failed.append({"chain":row["chain"],"angle":row["localZDegrees"],"failed":[k for k,v in test_gates.items() if not v]})
        print(row["chain"][0],row["localZDegrees"],"lift",round(row["peakVerticalTargetShiftUU"],4),
              "floor raw/corrected",round(row["uncorrectedWorstClearanceUU"],5),round(row["correctedWorstClearanceUU"],5),
              "passed",all(test_gates.values()))
    if export:
        verifier.require(patch and not failed, "Only a passing local weight patch can be exported")
        export_body(repo, mesh, rig, export)
        report["candidate"] = {"file": export.name, "sha256": verifier.sha(export)}
    elif candidate:
        report["candidate"] = {"file": candidate.name, "sha256": verifier.sha(candidate)}
    return dict(report,result="pass" if not failed else "review",failed=failed)


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--repo", required=True, type=Path)
    cli.add_argument("--out", required=True, type=Path)
    cli.add_argument("--fault-evidence", type=Path)
    cli.add_argument("--patch-radius", type=float, default=1.8)
    cli.add_argument("--patch-passes", type=int, default=32)
    cli.add_argument("--candidate", type=Path)
    cli.add_argument("--export", type=Path)
    args = cli.parse_args(sys.argv[sys.argv.index("--")+1:])
    if args.candidate and (args.export or args.fault_evidence):
        cli.error("--candidate runs readback only")
    if args.export and not args.fault_evidence:
        cli.error("--export requires baseline --fault-evidence")
    if args.patch_radius <= 0 or args.patch_passes < 1:
        cli.error("--patch-radius and --patch-passes must be positive")
    report = run_probe(args.repo, args.fault_evidence, args.patch_radius, args.patch_passes, args.candidate, args.export)
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
