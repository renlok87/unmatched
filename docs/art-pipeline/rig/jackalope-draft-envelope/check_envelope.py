"""Read all vertices of the preserved animated Jackalope FBX across all 60 keyed frames."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

import bpy
import numpy as np

LIMIT=33.6
RIG=Path("art/pipeline-candidates/ASSET-THE-JACKALOPE-001/20261128-draft-hind-clearance/rig")
ARCHIVE=Path("docs/art-pipeline/rig/tabletop-creature-contract-r3-review/readback.json")


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    with path.open("rb") as fp:
        return hashlib.file_digest(fp,"sha256").hexdigest()


def positions(mesh, transform):
    buf=np.empty(len(mesh.vertices)*3,dtype=np.float32)
    mesh.vertices.foreach_get("co",buf)
    matrix=np.asarray(transform)
    return buf.reshape((-1,3)).astype(float) @ matrix[:3,:3].T+matrix[:3,3]


def posed_positions(object, depsgraph):
    evaluated=object.evaluated_get(depsgraph)
    mesh=evaluated.to_mesh()
    try:
        return positions(mesh,evaluated.matrix_world)
    finally:
        evaluated.to_mesh_clear()


def group_weight(obj,name):
    gid=obj.vertex_groups[name].index
    return np.array([next((g.weight for g in v.groups if g.group==gid), 0.0) for v in obj.data.vertices])


def footprint(pos, centre):
    delta=pos[:,:2]-centre[:2]
    squared=np.einsum("ij,ij->i",delta,delta)
    i=int(squared.argmax())
    return {"radius":float(squared[i]**.5),"vertex":i,"position":pos[i].tolist()}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo",required=True,type=Path)
    p.add_argument("--out",required=True,type=Path)
    args=p.parse_args(sys.argv[sys.argv.index("--")+1:])
    assert bpy.app.background
    receipt=read(args.repo/RIG/"rig-probe.json")
    source=args.repo/RIG/receipt["fbx"]["file"]
    norm=next(c for c in read(args.repo/ARCHIVE)["normalized"]["cases"] if c["character"]=="TheJackalope")
    source_sha=sha(source)
    assert source_sha==receipt["fbx"]["sha256"]==norm["source"]["sha256"]
    assert receipt["kinematic_probe_pass"] and all(receipt["reimport"]["checks"].values())
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(source),use_anim=True,anim_offset=0.0)
    sc=bpy.context.scene
    arm,=[o for o in sc.objects if o.type=="ARMATURE"]
    meshes={name:next(o for o in sc.objects if o.type=="MESH" and o.name.startswith("Jackalope"+name.capitalize()))
            for name in ("body","base")}
    action=arm.animation_data.action
    assert tuple(action.frame_range)==(1.0,60.0)
    assert len(arm.data.bones)==18 and len(meshes["body"].data.vertices)==receipt["skin"]["body_vertices"]
    sc.frame_set(1)
    # This is the same center as the archived rest export: bind root XY and underside Z.
    root=np.asarray(arm.matrix_world @ arm.data.bones["root"].head_local)
    rest_body=positions(meshes["body"].data,meshes["body"].matrix_world)
    rest_base=positions(meshes["base"].data,meshes["base"].matrix_world)
    origin=root.copy()
    origin[2]=min(rest_body[:,2].min(),rest_base[:,2].min())
    scale=norm["sourceCoordinateToCentimetres"]
    assert abs(max(footprint(v,origin)["radius"] for v in (rest_body,rest_base))-norm["sourceRadius"])<1e-5
    assert abs((root[2]-origin[2])*scale-norm["rootLoweredUU"])<1e-5

    # A deliberately conservative disjoint-region clearance: head-dominant and rigid upper-head
    # patches, versus a torso-dominant patch that ends below the neck seam.
    body=meshes["body"]
    headw=group_weight(body,"head")
    torsow=group_weight(body,"pelvis")+group_weight(body,"chest")
    tailw=group_weight(body,"tail")
    body.data.calc_loop_triangles()
    tri=np.array([tuple(f.vertices) for f in body.data.loop_triangles],dtype=np.int32)
    z=rest_body[:,2]
    definitions={
        "head_patch":(headw>=.85)&(z>=46.0),
        "upper_head_ear_antler_height_patch":(headw>=.999)&(z>=70.0),
        "torso_patch":(torsow>=.35)&(headw<=.02)&(z>=4.0)&(z<=38.0),
    }
    patches={}
    for key,mask in definitions.items():
        selected=tri[mask[tri].all(axis=1)]
        ids=np.unique(selected)
        print("PATCH",key,len(ids),len(selected),flush=True); assert len(ids)>100, key
        patches[key]=(ids,int(len(selected)))
    stamps=[]
    for frame in range(1,61):
        sc.frame_set(frame)
        graph=bpy.context.evaluated_depsgraph_get()
        body_pts=posed_positions(meshes["body"],graph)
        base_pts=posed_positions(meshes["base"],graph)
        assert body_pts.shape==rest_body.shape and base_pts.shape==rest_base.shape
        radius={key:footprint(points, origin) for key,points in (("body",body_pts),("base",base_pts))}
        largest=max(radius,key=lambda key:radius[key]["radius"])
        torso_z=float(body_pts[patches["torso_patch"][0],2].max())
        clearances={key:float((body_pts[value[0],2].min()-torso_z)*scale)
                    for key,value in patches.items() if key!="torso_patch"}
        item={"frame":frame,"radius_draft_UU":{key:r["radius"] for key,r in radius.items()},
              "radius_normalized_UU":{key:r["radius"]*scale for key,r in radius.items()},
              "max_mesh":largest,"extreme_vertex_id":radius[largest]["vertex"],
              "extreme_vertex_draft":radius[largest]["position"],"lower_vertical_gap_to_torso_UU":clearances}
        if largest=="body":
            i=radius["body"]["vertex"]
            item["extreme_head_weight"]=float(headw[i])
            item["extreme_tail_weight"]=float(tailw[i])
        stamps.append(item)
    peak=max(stamps,key=lambda row:max(row["radius_normalized_UU"].values()))
    raw=max(peak["radius_draft_UU"].values())
    normalized=max(peak["radius_normalized_UU"].values())
    gaps={key:min((r["lower_vertical_gap_to_torso_UU"][key],r["frame"]) for r in stamps)
          for key in patches if key!="torso_patch"}
    report={"schema":"unmatched.jackalope-draft-xy-envelope/1","blender":bpy.app.version_string,
            "source":source.relative_to(args.repo).as_posix(),"source_sha256":source_sha,"action_name":action.name,
            "action_frame_range":list(action.frame_range),"sampled_keyed_frames":len(stamps),
            "vertex_counts":{key:len(o.data.vertices) for key,o in meshes.items()},
            "centering":"bind root XY, mesh underside Z; the fixed archived uniform scale applies to all poses, with no per-frame recentering",
            "bind_root_xy_draft_UU":root[:2].tolist(),"authored_scale_uu_per_source_m":receipt["unit_scale_uu_per_source_m"],
            "fixed_archive_normalization_scale":scale,"limit_UU":LIMIT,
            "peak_frame":peak,"maximum_draft_radius_UU":raw,"drawn_draft_pass":raw<=LIMIT,
            "maximum_normalized_radius_UU":normalized,"normalized_pass":normalized<=LIMIT,
            "normalized_peak_excess_UU":max(0,normalized-LIMIT),
            "normalization_needed_to_cap_measured_sequence":LIMIT/raw,
            "normalized_frame_ids_over_cap":[r["frame"] for r in stamps if max(r["radius_normalized_UU"].values())>LIMIT],
            "clearance_scope":"All faces entirely in each selected weight/height patch. Minimum Z of each upper patch minus maximum Z of the torso patch is a lower bound; neighboring head/neck seams and other collisions are outside this reading.",
            "clearance_selection":{"head_patch":"head weight >= 0.85 and bind Z >= 46 draft UU",
                 "upper_head_ear_antler_height_patch":"head weight >= 0.999 and bind Z >= 70 draft UU",
                 "torso_patch":"pelvis + chest weight >= 0.35, head weight <= 0.02, 4 <= bind Z <= 38 draft UU"},
            "patch_counts":{key:{"vertices":len(v[0]),"triangles":v[1]} for key,v in patches.items()},
            "minimum_vertical_clearance_UU_and_frame":gaps,"frames":stamps}
    args.out.mkdir(parents=True,exist_ok=True)
    (args.out/"envelope.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({k:v for k,v in report.items() if k!="frames"},indent=2),flush=True)


if __name__=="__main__":
    main()
