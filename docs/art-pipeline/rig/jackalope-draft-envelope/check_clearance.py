"""Scoped interference readback on the preserved, in-cell animated Jackalope FBX."""
import argparse
import hashlib
import importlib.util
import itertools
import json
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

RIG=Path("art/pipeline-candidates/ASSET-THE-JACKALOPE-001/20261128-draft-hind-clearance/rig")
PILOT=Path("art/pipeline-candidates/ASSET-THE-JACKALOPE-001/20261128-draft-rig-probe/probe_actual_jackalope.py")
MOTION=Path("docs/art-pipeline/rig/jackalope-draft-envelope/motion-readback.json")
EXPECTED_SHA="9400cc7f53db1da18e0848fefc45973b904ca1d26c1d6273e9f2088979ed020f"
PAWS=("fore.L","fore.R","hind.L","hind.R")


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    with path.open("rb") as fp:
        return hashlib.file_digest(fp,"sha256").hexdigest()


def load_helper(path):
    sys.dont_write_bytecode=True
    spec=importlib.util.spec_from_file_location("jackalope_draft_pilot",path)
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def group(o,name):
    g=o.vertex_groups[name].index
    return np.array([next((w.weight for w in v.groups if w.group==g),0.0) for v in o.data.vertices])


def faces(o):
    o.data.calc_loop_triangles()
    return np.array([t.vertices[:] for t in o.data.loop_triangles],np.int32)


def patch(points,triangles,mask,mesh,rule):
    chosen=triangles[mask[triangles].all(axis=1)]
    ids,reverse=np.unique(chosen,return_inverse=True)
    if not len(chosen):
        raise ValueError(f"No triangles for {rule}")
    return {"mesh":mesh,"indices":ids,"triangles":reverse.reshape(-1,3),
            "body_center_bind_UU":points[ids].mean(0).tolist(),"fixed_membership_rule":rule}


def aabb(points):
    return points.min(0),points.max(0)


def axes_clearance(a,b):
    positive=np.maximum(np.maximum(a[0]-b[1],b[0]-a[1]),0)
    return positive,float(np.linalg.norm(positive))


def evaluated(pilot,obj,dg):
    ev=obj.evaluated_get(dg)
    geometry=ev.to_mesh()
    try:
        return pilot.world(geometry,ev.matrix_world)
    finally:
        ev.to_mesh_clear()


def compared_patch_region(pilot,body,base):
    coords=pilot.world(body.data,body.matrix_world)
    base_co=pilot.world(base.data,base.matrix_world)
    x,y,z=coords.T
    f=faces(body)
    w={name:group(body,name) for name in (*[f"{p}_{seg}.{side}" for p in ("fore","hind")
          for side in ("L","R") for seg in ("upper","lower","paw")],"tail","head","chest","pelvis")}
    core_torso=(w["chest"]+w["pelvis"]>=.35)&(w["head"]<=.02)&(z>=4)&(z<=38)
    items={}
    for label in PAWS:
        p,side=label.split(".")
        limb=w[f"{p}_paw.{side}"]
        max_z=(.115-pilot.CUT)*pilot.SCALE
        items[label]=patch(coords,f,(limb>=.30)&(z<=max_z),"body",
                           f"{p}_paw.{side} weight >= 0.30 and bind Z <= {max_z:.6f} draft UU")
    for side in ("L","R"):
        hind=sum(w[f"hind_{seg}.{side}"] for seg in ("upper","lower","paw"))
        items[f"hind_distal.{side}"]=patch(coords,f,(hind>=.45)&(w["tail"]<=.10)&(z<=20),"body",
                             f"sum of hind.{side} chain weights >= .45, tail weight <= .10 and bind Z <= 20 draft UU")
    tail_cut=(.257+.00464)*pilot.SCALE
    items["tail_distal"]=patch(coords,f,(w["tail"]>=.40)&(y>=tail_cut),"body",
                              f"tail weight >= .40 and bind Y >= {tail_cut:.6f} draft UU (distal tail, root omitted)")
    items["head"]=patch(coords,f,(w["head"]>=.85)&(z>=46),"body","head weight >= .85 and bind Z >= 46 draft UU")
    items["ear_antler_height"]=patch(coords,f,(w["head"]>=.999)&(z>=70),"body",
                                     "head weight >= .999 and bind Z >= 70 draft UU (upper-head band; ears and antlers together)")
    items["torso"]=patch(coords,f,core_torso,"body",
                         "pelvis + chest weight >= .35, head weight <= .02 and bind Z in [4,38] draft UU")
    low_y=(.100+.00464)*pilot.SCALE
    high_y=(.180+.00464)*pilot.SCALE
    low_z=(.112-pilot.CUT)*pilot.SCALE
    items["underbody"]=patch(coords,f,(np.abs(x)<=.080*pilot.SCALE)&(y>=low_y)&(y<=high_y)&(z>=low_z)&(z<=13),"body",
                            "central rear underbody band in bind width, depth and height; feet omitted by footprint position")
    items["base"]=patch(base_co,faces(base),np.ones(len(base_co),dtype=bool),"base","whole pedestal mesh")
    return items


def bvh(points,patch_info):
    return BVHTree.FromPolygons(points.tolist(),patch_info["triangles"].tolist(),all_triangles=True)


def sampled_surface_upper_bound(a,b,ai,bi,scale):
    def one_side(source,target,part_meta):
        t=bvh(target,part_meta)
        stride=max(1,len(source)//2000)
        return min(t.find_nearest(v)[3] for v in source[::stride].tolist())
    return min(one_side(a,b,bi),one_side(b,a,ai))*scale


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo",required=True,type=Path)
    parser.add_argument("--out",required=True,type=Path)
    args=parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    assert bpy.app.background
    pilot=load_helper(args.repo/PILOT)
    reference=read(args.repo/MOTION)
    source=args.repo/RIG/reference["corrected_fbx"]
    assert reference["pass"] and sha(source)==reference["corrected_fbx_sha256"]==EXPECTED_SHA
    scale=reference["scale"]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(source),use_anim=True,anim_offset=0.)
    scene=bpy.context.scene
    arm,=[o for o in scene.objects if o.type=="ARMATURE"]
    meshes={name:next(o for o in scene.objects if o.type=="MESH" and o.name.startswith("Jackalope"+name.capitalize()))
            for name in ("body","base")}
    assert tuple(arm.animation_data.action.frame_range)==(1,60)
    assert len(arm.data.bones)==18
    scene.frame_set(1)
    patches=compared_patch_region(pilot,meshes["body"],meshes["base"])
    pairs=[*itertools.combinations(PAWS,2),("tail_distal","hind_distal.L"),("tail_distal","hind_distal.R"),
           ("head","torso"),("ear_antler_height","torso"),("underbody","base")]
    for a,b in pairs:
        if patches[a]["mesh"]==patches[b]["mesh"]:
            assert not np.intersect1d(patches[a]["indices"],patches[b]["indices"]).size,(a,b)
    position_counts={str(n):len(p["indices"]) for n,p in patches.items()}
    print("PATCH_COUNTS",position_counts,flush=True)

    def pose(f):
        i=int(f)
        scene.frame_set(i,subframe=f-i)
        graph=bpy.context.evaluated_depsgraph_get()
        xyz={n:evaluated(pilot,o,graph) for n,o in meshes.items()}
        return {n:xyz[patch["mesh"]][patch["indices"]] for n,patch in patches.items()}

    all_rows={f"{a}|{b}":[] for a,b in pairs}
    for q in range(237):
        frame=1+q/4
        sample=pose(frame)
        boxes={n:aabb(v) for n,v in sample.items()}
        trees={}
        for a,b in pairs:
            axes,d=axes_clearance(boxes[a],boxes[b])
            overlap=None
            if d<=1e-6:
                for k in (a,b):
                    if k not in trees:
                        trees[k]=bvh(sample[k],patches[k])
                overlap=len(trees[a].overlap(trees[b]))
                if overlap:
                    print("CANDIDATE INTERFERENCE",frame,a,b,overlap,flush=True)
            all_rows[f"{a}|{b}"].append({"frame":frame,"aabb_lower_UU":d*scale,
                                        "separation_along_xyz_UU":(axes*scale).tolist(),"bvh_pairs_if_boxes_touch":overlap})

    summary={}
    for a,b in pairs:
        key=f"{a}|{b}"
        sampled=all_rows[key]
        row=min(sampled,key=lambda row:row["aabb_lower_UU"])
        evidence={}
        # Deterministic sparse vertex-to-surface minimum is an upper bound on the true minimum.
        for tag,f in (("rest",1.0),("lowest_bound_frame",row["frame"])):
            pts=pose(f)
            evidence[tag]=float(sampled_surface_upper_bound(pts[a],pts[b],patches[a],patches[b],scale))
        summary[key]={"rest":sampled[0],"worst_lower_bound":row,
                      "sampled_distance_upper_bounds_UU":evidence,
                      "n_positive_lower_bound":sum(x["aabb_lower_UU"]>1e-6 for x in sampled),
                      "n_bvh_fallback":sum(x["bvh_pairs_if_boxes_touch"] is not None for x in sampled),
                      "n_bvh_nonzero":sum((x["bvh_pairs_if_boxes_touch"] or 0)>0 for x in sampled)}
        print(key, "rest",round(sampled[0]["aabb_lower_UU"],4),
              "worst",round(row["aabb_lower_UU"],4),"frame",row["frame"],flush=True)
    report={"schema":"unmatched.jackalope-draft-scoped-clearance/1",
            "source":source.relative_to(args.repo).as_posix(),"source_sha256":EXPECTED_SHA,
            "blender":bpy.app.version_string,"same_uniform_scale_UU_per_draft_unit":scale,
            "times":"60 native frames and quarter-frame samples, 237 total",
            "rig_full_mesh_counts":{n:len(o.data.vertices) for n,o in meshes.items()},
            "regions":{key:{"vertices":len(v["indices"]),"triangles":len(v["triangles"]),
                            "definition":v["fixed_membership_rule"],"bind_center_draft_UU":v["body_center_bind_UU"]}
                       for key,v in patches.items()},
            "scope":"Surfaces formed only by complete faces of fixed, disjoint geometry regions. A strictly positive AABB gap certifies disjoint surfaces at that sample. If it is zero, BVH tests the selected triangles; absence of an overlap would establish only absence of triangle intersections, not a minimum distance. Sampled vertex-to-triangle distances are upper bounds evaluated at the listed samples. These diagnostics exclude adjacent seams, other underbody bands, and arbitrary times between the quarter-frame samples.",
            "per_pair":summary,"frames_by_pair":all_rows}
    args.out.mkdir(parents=True,exist_ok=True)
    (args.out/"clearance-readback.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    problem=[name for name,r in summary.items() if r["n_bvh_nonzero"]]
    print("POTENTIAL_INTERFERENCE",problem,flush=True)
    if problem:
        raise RuntimeError(f"Draft clearance failed for {problem}. See clearance-readback.json.")


if __name__ == "__main__":
    main()
