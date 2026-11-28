"""Feather the two lower-bone weights on the continuous ventral skin patch."""
import argparse
import hashlib
import heapq
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
import bpy
import numpy as np

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))
from skin_cluster_patch import rewrite

SOURCE_SHA = "27df8de28f71d95aae6b6d9397fa36c60175bcc25a7bdd9f96636e90113fa4a9"
BODY = "JackalopeBody"
BASE = "JackalopeBase"
A, B, ORIGINAL_EDGE = 122589, 122601, 337003
NAMES = ("fore_upper.L", "fore_lower.L", "hind_upper.L", "hind_lower.L")
LOWERS = (1, 3)
RADIUS_M = 0.024
ITERATIONS = 24


def sha(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def load(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(path), use_anim=True, anim_offset=0.0)
    sc = bpy.context.scene
    arm = next(o for o in sc.objects if o.type == "ARMATURE")
    body = sc.objects[BODY]
    assert "root" in arm.pose.bones and len(arm.pose.bones) == 18
    action = arm.animation_data.action
    start, end = (int(round(f)) for f in action.frame_range)
    assert end-start==59
    sc.frame_set(start)
    return sc, arm, body, sc.objects[BASE], start


def points(obj, evaluated=True):
    mesh_obj = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()) if evaluated else obj
    xyz = np.empty(len(mesh_obj.data.vertices)*3, np.float32)
    mesh_obj.data.vertices.foreach_get("co", xyz)
    m = np.asarray(mesh_obj.matrix_world, np.float64)
    return xyz.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3]


def extract_edges(body):
    edges = np.empty(len(body.data.edges)*2,np.int32)
    body.data.edges.foreach_get("vertices",edges)
    return edges.reshape(-1,2)


def edge_lengths(coords, edges):
    return np.linalg.norm(coords[edges[:,0]] - coords[edges[:,1]], axis=1)


def mass(body, names):
    indices = {body.vertex_groups[n].index:i for i,n in enumerate(names)}
    out = np.zeros((len(body.data.vertices), len(names)), np.float64)
    for vert in body.data.vertices:
        for item in vert.groups:
            ix=indices.get(item.group)
            if ix is not None:
                out[vert.index,ix] = item.weight
    return out


def patch_field(bind, edges, weights):
    edge_len = edge_lengths(bind, edges)
    lower_mass = weights[:,LOWERS].sum(axis=1)
    eligible = (np.abs(weights.sum(axis=1)-1) < 1e-6) & (lower_mass > 0)
    # Euclidean filter is only a bound for the local adjacency. Patch support uses graph distance.
    midpoint = (bind[A]+bind[B])/2
    starters = np.nonzero(np.linalg.norm(bind-midpoint,axis=1) <= RADIUS_M+edge_len[ORIGINAL_EDGE])[0]
    grid = np.isin(edges[:,0], starters) & np.isin(edges[:,1], starters)
    local = {k:[] for k in starters if eligible[k]}
    for (x,y),l in zip(edges[grid],edge_len[grid]):
        if x in local and y in local:
            local[x].append((y,l))
            local[y].append((x,l))
    dist={A:0.0,B:0.0}
    queue=[(0.0,A),(0.0,B)]
    while queue:
        d, x = heapq.heappop(queue)
        if d != dist[x] or d >= RADIUS_M:
            continue
        for y,l in local[x]:
            nd = d + l
            if nd < RADIUS_M and nd < dist.get(y, float("inf")):
                dist[y] = nd
                heapq.heappush(queue,(nd,int(y)))
    ids = np.array(sorted(dist), dtype=np.int32)
    d=np.array([dist[i] for i in ids])
    t=np.clip(d/RADIUS_M,0,1)
    feather = (1-t)**2 * (1+2*t)
    source = np.divide(weights[:,1],lower_mass,out=np.zeros_like(lower_mass),where=lower_mass>0)
    current = source.copy()
    for _ in range(ITERATIONS):
        average=[]
        for k in ids:
            neighbors=np.array([j for j,_ in local[k]],np.int32)
            inverse_len=1/np.maximum(0.001,np.array([l for _,l in local[k]]))
            average.append(np.dot(current[neighbors],inverse_len)/inverse_len.sum())
        current[ids] = (1-feather)*source[ids] + feather*np.array(average)
    of_interest = np.abs(current[ids]-source[ids]) > 3e-5
    ids = ids[of_interest]
    # Keep the entire lower-bone mass and the exact original upper-bone weights.
    proposed = np.column_stack((current[ids],1-current[ids])) * lower_mass[ids,None]
    return ids, proposed, dist


def scan(sc, arm, body, base, start, edges, tracked):
    sc.frame_set(start)
    neutral = points(body)
    neutral_base = points(base)
    lengths = edge_lengths(neutral, edges)
    h = float(np.ptp(neutral[:,2]))
    tracked_path=np.zeros((60,len(tracked),3), np.float64)
    landmark_path=np.zeros((60,18,3),np.float64)
    rows=[]
    all_max_radius=0.
    base_max_drift=0.
    for f in range(60):
        sc.frame_set(start+f)
        xyz=points(body)
        pedestal=points(base)
        tracked_path[f]=xyz[tracked]
        landmark_path[f]=[arm.matrix_world @ b.head for b in arm.pose.bones]
        pose = edge_lengths(xyz,edges)
        ratios = pose/np.maximum(lengths,1e-9)
        growth = (pose-lengths)/h
        bad=(ratios>5)&(growth>.02)
        warn=(ratios>3)&(growth>.01)
        if np.any(bad):
            flagged=np.flatnonzero(bad).tolist()
        else:
            flagged=[]
        all_max_radius=max(all_max_radius,float(np.linalg.norm(xyz[:,:2],axis=1).max())*100,
                          float(np.linalg.norm(pedestal[:,:2],axis=1).max())*100)
        base_max_drift=max(base_max_drift,float(np.linalg.norm(neutral_base-pedestal,axis=1).max())*100)
        rows.append({"f":f, "target_edge_cm":float(pose[ORIGINAL_EDGE])*100, "target_edge_ratio":float(ratios[ORIGINAL_EDGE]),
                    "target_edge_growth_H":float(growth[ORIGINAL_EDGE]),"hard_edge_ids":flagged,"warn_edges":int(warn.sum()),
                    "max_edge_growth_H":float(growth.max())})
    return {"rows":rows,"radius_peak_uu":all_max_radius,"base_drift_uu":base_max_drift,
            "target_edge_neutral_cm":float(lengths[ORIGINAL_EDGE])*100,
            "maximum_warn_edges":max(r["warn_edges"] for r in rows)}, neutral, neutral_base, tracked_path, landmark_path


def main():
    if not bpy.app.background:
        raise RuntimeError("Run the draft repair in headless Blender")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    source, directory = args.source.resolve(), args.out.resolve()
    if sha(source) != SOURCE_SHA:
        raise ValueError("The normalized draft has an unexpected SHA-256")
    directory.mkdir(parents=True, exist_ok=True)
    sc, arm, body, base, start = load(source)
    bind = points(body, False)
    edges = extract_edges(body)
    assert tuple(edges[ORIGINAL_EDGE])==(A,B)
    weights = mass(body, NAMES)
    ids, proposed, dist = patch_field(bind,edges,weights)
    assert set((A,B)).issubset(ids)
    foot_names=("fore_paw.L","fore_paw.R","hind_paw.L","hind_paw.R")
    foot=mass(body,foot_names)
    assert not foot[ids].any()
    # Include the full weighted paw regions, a larger check than just the authored underside.
    paws=np.flatnonzero(np.any(foot>0,axis=1))
    tracked=np.hstack((paws,ids))
    before, neutral, pedestal, trajectory, bones = scan(sc,arm,body,base,start,edges,tracked)
    assert len({edge for row in before["rows"] for edge in row["hard_edge_ids"]}) == 1
    out = directory / "AM_TheJackalope_DraftMotionProbe_ventral-skin-r1_aligned.fbx"
    touched = rewrite(source, out, ids, [NAMES[i] for i in LOWERS], weights[:, LOWERS], proposed)
    sc, arm, body, base, next_start = load(out)
    assert next_start == start
    assert np.array_equal(bind,points(body,False))
    assert np.array_equal(edges,extract_edges(body))
    readback=mass(body,NAMES)
    diff_axes=np.max(np.abs(readback-weights),axis=1)
    assert np.array_equal(np.flatnonzero(diff_axes>1e-7), ids)
    assert np.max(np.abs(readback[ids].sum(axis=1)-1)) < 1e-7
    assert np.array_equal(readback[:,[0,2]],weights[:,[0,2]])
    assert np.array_equal(mass(body,foot_names),foot)
    after, new_neutral, new_pedestal, new_path, new_bones = scan(sc,arm,body,base,start,edges,tracked)
    assert np.array_equal(pedestal,new_pedestal)
    assert np.array_equal(bones,new_bones)
    assert np.array_equal(new_path[:,:len(paws)],trajectory[:,:len(paws)])
    assert not any(row["hard_edge_ids"] for row in after["rows"])
    assert after["radius_peak_uu"] <= 33.6
    bind_change=float(np.linalg.norm(new_neutral-neutral,axis=1).max()*100)
    assert bind_change<0.0001
    patch_motion_change=(np.linalg.norm(new_path[:,len(paws):]-trajectory[:,len(paws):],axis=2)*100)
    report={"source":source.name,"source_sha256":SOURCE_SHA,"candidate":out.name,"candidate_sha256":sha(out),
            "candidate_bytes":out.stat().st_size, "frames_tested":60,"only_modified_raw_fbx_property_arrays":touched,
            "scope":"weight redistribution between left fore/hind lower bone in a continuous ventral patch",
            "radius_of_patch_cm":RADIUS_M*100,"vertices_changed":len(ids),"changed_vertex_ids":ids.tolist(),
            "patched_z_range_cm":[float(bind[ids,2].min()*100),float(bind[ids,2].max()*100)],
            "weighted_paw_vertices_exact_trajectory":len(paws),"bone_head_samples_exact_trajectories":60*18,
            "unchanged_base_neutral":True,"unchanged_all_base_animation_raw_fbx_properties":True,
            "unchanged_body_bind_positions_and_edge_indices":True,"neutral_body_max_pose_delta_cm":bind_change,
            "maximum_local_animated_motion_delta_cm":float(patch_motion_change.max()),
            "from_support_discontinuity":{str(i):weights[i].tolist() for i in (A,B)},
            "to_continuous_weights":{str(i):readback[i].tolist() for i in (A,B)},
            "endpoint_weight_order":NAMES,"before":before,"after":after}
    (directory / "patch-readback-aligned.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    brief={k:v for k,v in report.items() if k not in ("before","after","changed_vertex_ids","only_modified_raw_fbx_property_arrays")}
    brief["before_peak"] = [before["maximum_warn_edges"],max(r["target_edge_cm"] for r in before["rows"])]
    brief["after_peak"] = [after["maximum_warn_edges"],max(r["target_edge_cm"] for r in after["rows"])]
    print(json.dumps(brief,indent=2),flush=True)

if __name__ == "__main__":
    main()
