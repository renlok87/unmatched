"""Retarget the Jackalope draft chest and pelvis Y motion while preserving the four IK contact targets."""

import argparse
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.dont_write_bytecode = True

RIG=Path("art/pipeline-candidates/ASSET-THE-JACKALOPE-001/20261128-draft-hind-clearance/rig")
PILOT=Path("art/pipeline-candidates/ASSET-THE-JACKALOPE-001/20261128-draft-rig-probe/probe_actual_jackalope.py")
PROXY=Path("docs/art-pipeline/rig/quadruped-probe-2026-11-28/probe_quadruped.py")
READBACK=Path("docs/art-pipeline/rig/tabletop-creature-contract-r3-review/readback.json")
SCALE=0.900198206885969
LIMIT=33.6
FRAMES=[1+i/4 for i in range(237)]


def module(path,key):
    spec=importlib.util.spec_from_file_location(key,path)
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    with path.open("rb") as fp:
        return hashlib.file_digest(fp,"sha256").hexdigest()


def fv(scene, f):
    i=int(f)
    scene.frame_set(i,subframe=f-i)


def load(fbx):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(fbx),use_anim=True,anim_offset=0.)
    scene=bpy.context.scene
    arm,=[o for o in scene.objects if o.type=="ARMATURE"]
    body,base=[next(o for o in scene.objects if o.type=="MESH" and o.name.startswith("Jackalope"+n))
               for n in ("Body","Base")]
    assert tuple(arm.animation_data.action.frame_range)==(1,60), tuple(arm.animation_data.action.frame_range)
    fv(scene,1)
    return scene,arm,body,base


def keyed_directions(old,previous_start,previous_end,start,end):
    rotation=(previous_end-previous_start).normalized().rotation_difference((end-start).normalized())
    result=(rotation.to_matrix()@old.to_3x3()).to_4x4()
    result.translation=start
    return result


def key_bone(bone,frame):
    rotation={"QUATERNION":"rotation_quaternion","AXIS_ANGLE":"rotation_axis_angle"}.get(bone.rotation_mode,"rotation_euler")
    bone.keyframe_insert("location",frame=frame,group=bone.name)
    bone.keyframe_insert(rotation,frame=frame,group=bone.name)
    bone.keyframe_insert("scale",frame=frame,group=bone.name)


def prescribed_matrices(probe, old, arm, fix, pelvis_fix):
    oldbone=arm.data.bones
    chest=old["chest"].copy()
    chest.translation += fix
    pelvis=old["pelvis"].copy()
    pelvis.translation += pelvis_fix
    matrices={"pelvis":pelvis,"chest":chest}
    for region, sign, offset in [(r,s,fix if r=="fore" else pelvis_fix) for r in ("fore","hind") for s in ("L","R")]:
        up,lo,paw=[f"{region}_{q}.{sign}" for q in ("upper","lower","paw")]
        a,b,c=[old[n].translation.copy() for n in (up,lo,paw)]
        ra,rb,rc=[oldbone[n].head_local for n in (up,lo,paw)]
        shoulder=a+offset
        knee=probe.solve_knee(shoulder,c,(rb-ra).length,(rc-rb).length,b+offset)
        matrices[up]=keyed_directions(old[up],a,b,shoulder,knee)
        matrices[lo]=keyed_directions(old[lo],b,c,knee,c)
        matrices[paw]=old[paw]
    return matrices


def motion_scan(pilot,probe,scene,arm,body,base,origin,ref=None):
    fv(scene,1)
    supports={label:np.asarray(index) for label,index in pilot.select_contacts(body,probe).items()}
    rows=[]
    anchor_samples=[]
    fore_lengths=[]
    for f in FRAMES:
        fv(scene,f)
        dg=bpy.context.evaluated_depsgraph_get()
        points={}
        for key,o in (("body",body),("base",base)):
            M=o.evaluated_get(dg)
            temporary=M.to_mesh()
            try:
                points[key]=pilot.world(temporary,M.matrix_world)
            finally:
                M.to_mesh_clear()
        radii={}
        for key,V in points.items():
            delta=V[:,:2]-origin
            rr=np.einsum("ij,ij->i",delta,delta)
            i=int(rr.argmax())
            radii[key]={"radius_UU":float(math.sqrt(rr[i])*SCALE),"vertex":i,"raw_location":V[i].tolist()}
        foot=np.stack([points["body"][supports[k]].mean(0) for k in pilot.PAWS])
        tracked=["root","pelvis","chest"]+[f"fore_paw.{s}" for s in ("L","R")]
        bones=np.stack([np.asarray(arm.matrix_world@arm.pose.bones[k].head) for k in tracked])
        length=[]
        for side in ("L","R"):
            xyz=[arm.matrix_world@arm.pose.bones[f"fore_{k}.{side}"].head for k in ("upper","lower","paw")]
            length += [(xyz[1]-xyz[0]).length,(xyz[2]-xyz[1]).length]
        fore_lengths.append(length)
        anchor_samples.append(np.vstack([foot,bones]))
        rows.append({"frame":f,"radii":radii})
    samples=np.stack(anchor_samples)
    radii=np.array([max(v["radius_UU"] for v in x["radii"].values()) for x in rows])
    bind_root=np.asarray(samples[0,4])
    base_r=np.array([x["radii"]["base"]["radius_UU"] for x in rows])
    d=np.array(fore_lengths)
    result={"with_base_count":sorted([len(body.data.vertices),len(base.data.vertices)]),
            "sample_count":len(rows),"peak":rows[int(radii.argmax())],"peak_UU":float(radii.max()),
            "keyed_peak_UU":float(radii[::4].max()),"between_key_peak_UU":float(np.delete(radii,np.arange(0,len(radii),4)).max()),
            "frames_over":[FRAMES[int(i)] for i in np.flatnonzero(radii>LIMIT)],
            "base_radius_variation_UU":float(np.ptp(base_r)),
            "root_drift_UU":float(np.linalg.norm(samples[:,4]-bind_root,axis=1).max()*SCALE),
            "fore_leg_segment_variation_UU":(np.ptp(d,axis=0)*SCALE).tolist(),
            "paw_lift_UU":{name:float((samples[:,i,2]-samples[0,i,2]).max()*SCALE)
                           for i,name in enumerate(pilot.PAWS)},
            "hind_drift_UU":{name:float(np.linalg.norm(samples[:,i]-samples[0,i],axis=1).max()*SCALE)
                              for i,name in enumerate(pilot.PAWS) if name.startswith("hind")},
            "fore_reach_forward_UU":{name:float((samples[0,i,1]-samples[:,i,1]).max()*SCALE)
                                    for i,name in enumerate(pilot.PAWS) if name.startswith("fore")},
            "pelvis_xy_excursions_UU":(np.ptp(samples[:,5,:2],axis=0)*SCALE).tolist(),
            "chest_x_excursion_UU":float(np.ptp(samples[:,6,0])*SCALE),
            "scanned":rows}
    if ref is not None:
        result["maximum_original_sole_path_delta_UU"]={name:float(np.linalg.norm(samples[:,i]-ref[:,i],axis=1).max()*SCALE)
                                                     for i,name in enumerate(pilot.PAWS)}
        result["maximum_original_anchor_path_delta_UU"]={name:float(np.linalg.norm(samples[:,i]-ref[:,i],axis=1).max()*SCALE)
                                       for i,name in enumerate(tracked,start=4)}
    return result,samples


def correct(scene,arm,probe,old,weights):
    current=arm.animation_data.action
    fixed=current.copy()
    fixed.name="Jackalope in-cell chest correction"
    arm.animation_data.action=fixed
    # The action copy has matching slots; Blender resolves the ID's previously assigned slot handle.
    for frame,snapshot in enumerate(old,start=1):
        fv(scene,frame)
        dy=weights[0]*probe.pulse(frame,1,30)+weights[1]*probe.pulse(frame,31,60)
        delta=arm.matrix_world.to_3x3().inverted()@Vector((0,dy,0))
        pelvis_offset=arm.matrix_world.to_3x3().inverted()@Vector((0,-weights[2]*probe.pulse(frame,1,30),0))
        transforms=prescribed_matrices(probe,snapshot,arm,delta,pelvis_offset)
        for name,mat in transforms.items():
            bone=arm.pose.bones[name]
            bone.matrix=mat
            bpy.context.view_layer.update()
            key_bone(bone,frame)
    return fixed


def key_samples(scene,arm):
    chain=["pelvis","chest"]+[f"{region}_{joint}.{side}" for region in ("fore","hind")
                             for side in ("L","R") for joint in ("upper","lower","paw")]
    snapshots=[]
    for frame in range(1,61):
        fv(scene,frame)
        snapshots.append({name:arm.pose.bones[name].matrix.copy() for name in chain})
    return snapshots


def export(scene,arm,body,base,path):
    scene.frame_start,scene.frame_end=1,60
    fv(scene,1)
    bpy.ops.object.select_all(action="DESELECT")
    for o in (arm,body,base): o.select_set(True)
    bpy.context.view_layer.objects.active=arm
    bpy.ops.export_scene.fbx(filepath=str(path),use_selection=True,object_types={"ARMATURE","MESH"},
        add_leaf_bones=False,bake_anim=True,bake_anim_use_all_bones=True,bake_anim_use_nla_strips=False,
        bake_anim_use_all_actions=False,bake_anim_simplify_factor=0,bake_anim_step=1)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--repo",required=True,type=Path)
    ap.add_argument("--out",required=True,type=Path)
    args=ap.parse_args(sys.argv[sys.argv.index("--")+1:])
    assert bpy.app.background
    pilot=module(args.repo/PILOT,"original_pilot")
    probe=module(args.repo/PROXY,"quadruped_template")
    record=read(args.repo/RIG/"rig-probe.json")
    archived=next(q for q in read(args.repo/READBACK)["normalized"]["cases"] if q["character"]=="TheJackalope")
    path=args.repo/RIG/record["fbx"]["file"]
    assert sha(path)==record["fbx"]["sha256"]==archived["source"]["sha256"]
    assert SCALE==archived["sourceCoordinateToCentimetres"]
    args.out.mkdir(parents=True,exist_ok=True)
    scene,arm,body,base=load(path)
    origin=np.asarray(arm.matrix_world@arm.data.bones["root"].head_local)[:2]
    mesh_fingerprints={o.name:sha_bytes(pilot.world(o.data,o.matrix_world)) for o in (body,base)}
    original=arm.animation_data.action
    old=key_samples(scene,arm)
    before,samples=motion_scan(pilot,probe,scene,arm,body,base,origin)
    print("BASELINE",before["peak_UU"],flush=True)
    trials=[]
    found=None
    for weights in ((1.2,1.65,.65),(1.2,1.65,.82),(1.35,1.8,.92)):
        arm.animation_data.action=original
        try:
            edited=correct(scene,arm,probe,old,weights)
            candidate,_=motion_scan(pilot,probe,scene,arm,body,base,origin,samples)
        except ValueError as e:
            trials.append({"coefficients":weights,"error":str(e)})
            continue
        print("TRIAL",weights,candidate["peak_UU"],candidate["peak"],candidate["maximum_original_sole_path_delta_UU"],flush=True)
        trials.append({"coefficients":weights,"peak_UU":candidate["peak_UU"],"peak":candidate["peak"],"frames_over":candidate["frames_over"]})
        if not candidate["frames_over"] and max(candidate["maximum_original_sole_path_delta_UU"].values())<.05:
            found=(weights,edited,candidate)
            break
    report={"schema":"unmatched.jackalope-draft-in-cell-motion/1","blender":bpy.app.version_string,
            "source":(RIG/path.name).as_posix(),"source_sha256":sha(path),"scale":SCALE,"limit_UU":LIMIT,
            "center_xy_raw":origin.tolist(),"time_sampling":"every native integer frame and three quarter-frame samples per span",
            "before":before,"trials":trials,"scope":"draft action and unchanged draft meshes; production H2 and UE omitted"}
    if found:
        coefficients,edited,candidate=found
        scene.frame_start,scene.frame_end=1,60
        fv(scene,1)
        assert mesh_fingerprints=={o.name:sha_bytes(pilot.world(o.data,o.matrix_world)) for o in (body,base)}
        bpy.ops.wm.save_as_mainfile(filepath=str(args.out/"jackalope-in-cell.blend"))
        result=args.out/"SK_TheJackalope_1bInCellProbe.fbx"
        export(scene,arm,body,base,result)
        scene,arm,body,base=load(result)
        after,_=motion_scan(pilot,probe,scene,arm,body,base,origin,samples)
        report.update(coefficients_raw_UU=coefficients, correction_description="Chest +Y balance and gesture coefficients followed by pelvis -Y balance coefficient. Original root and XY lateral gestures are retained; four limb targets and segment lengths are preserved in pose." , repaired_authored=candidate,repaired_exported_readback=after,
                      corrected_fbx=result.name,corrected_fbx_sha256=sha(result),mesh_bind_positions_unchanged=True)
        report["pass"]=not after["frames_over"] and max(after["maximum_original_sole_path_delta_UU"].values())<.05
        print("REIMPORT",after["peak_UU"],after["maximum_original_sole_path_delta_UU"],flush=True)
    else:
        report["pass"]=False
    (args.out/"motion-readback.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    print("PASS",report["pass"],flush=True)
    if not report["pass"]:
        raise RuntimeError("The repaired draft exceeded the radial or contact limits. See motion-readback.json.")


def sha_bytes(a):
    return hashlib.sha256(a.tobytes()).hexdigest()


if __name__=="__main__":
    main()
