"""Portable offline timed FBX draft using only the archived Kakodaemon pose arcs."""
import argparse
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Matrix, Quaternion, Vector
import numpy as np

ASSET=Path("art/pipeline-candidates/ASSET-KAKODAEMON-001/20261128-draft-rig-probe")
ENVELOPE=Path("docs/art-pipeline/rig/kakodaemon-draft-envelope")
REVIEW=Path("docs/art-pipeline/rig/tabletop-creature-contract-r3-review")
EXPORTER=Path("docs/art-pipeline/rig/tabletop-creature-export-probe-2026-11-28/export_probe.py")
FRAME_CONVERT=REVIEW/"animated-draft/export-motion.py"
PRESET=Path("blender/_tools/presets/UM_FBX_v1.json")
STOPS=((1,"rest"),(11,"open-right"),(21,"rest"),(31,"open-left"),(41,"rest"),
       (53,"lean"),(65,"low-hold"),(71,"low-hold"),(85,"return-rest"))
FIRST,LAST=STOPS[0][0],STOPS[-1][0]
FPS=30
BASELINE_SCALING=94.03027133510149
RADIUS_LIMIT=33.6
SPACE_TOL=0.001


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    with path.open("rb") as fp:
        return hashlib.file_digest(fp,"sha256").hexdigest()


def module(path,name):
    spec=importlib.util.spec_from_file_location(name,path)
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def imported(path,animation):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(path),use_anim=animation,anim_offset=0.0)
    scene=bpy.context.scene
    arm,=[o for o in scene.objects if o.type=="ARMATURE"]
    mesh,=[o for o in scene.objects if o.type=="MESH"]
    return scene,arm,mesh


def pose_library(arm,probe,common,corrections):
    poses={}
    for name,rotations in probe.POSES.items():
        common.pose(arm,rotations)
        for joint,axis,degrees in corrections.get(name,[]):
            bone=arm.pose.bones[joint]
            basis=(arm.matrix_world@bone.bone.matrix_local).to_3x3()
            local=(basis.inverted()@Vector(axis)).normalized()
            bone.rotation_quaternion=bone.rotation_quaternion@Quaternion(local,math.radians(degrees))
        poses[name]={b.name:b.rotation_quaternion.copy() for b in arm.pose.bones}
    common.pose(arm,())
    bpy.context.view_layer.update()
    return poses


def key_clip(scene,arm,quaternions):
    scene.frame_start,scene.frame_end=FIRST,LAST
    scene.render.fps=FPS
    scene.render.fps_base=1.0
    # Each time ramp stays on the already measured slerp arc. A repeated endpoint supplies the hold.
    for (start,a),(end,b) in zip(STOPS,STOPS[1:]):
        for frame in range(start,end+1):
            fraction=(frame-start)/(end-start)
            eased=fraction*fraction*(3-2*fraction)
            for bone in arm.pose.bones:
                bone.rotation_mode="QUATERNION"
                bone.rotation_quaternion=quaternions[a][bone.name].slerp(quaternions[b][bone.name],eased)
                bone.keyframe_insert("rotation_quaternion",frame=frame,group=bone.name)
    action=arm.animation_data.action
    action.name="Kakodaemon Draft Anchored Gesture 30fps"
    for layer in action.layers:
        for strip in layer.strips:
            bag=strip.channelbag(arm.animation_data.action_slot)
            for curve in bag.fcurves:
                for point in curve.keyframe_points:
                    point.interpolation="LINEAR"
    scene.frame_set(FIRST)
    bpy.context.view_layer.update()


def export(scene,arm,mesh,path,preset,core):
    restore=core.make_fbx_deterministic()
    try:
        bpy.ops.object.select_all(action="DESELECT")
        for obj in (arm,mesh):
            obj.select_set(True)
        bpy.context.view_layer.objects.active=arm
        bpy.ops.export_scene.fbx(
            filepath=str(path),use_selection=True,object_types={"ARMATURE","MESH"},
            apply_unit_scale=bool(preset["apply_unit_scale"]),apply_scale_options=preset["apply_scale_options"],
            axis_forward=preset["axis_forward"],axis_up=preset["axis_up"],use_triangles=bool(preset["use_triangles"]),
            mesh_smooth_type=preset["mesh_smooth_type"],add_leaf_bones=False,
            primary_bone_axis=preset["primary_bone_axis"],secondary_bone_axis=preset["secondary_bone_axis"],
            bake_anim=True,bake_anim_use_all_bones=True,bake_anim_use_nla_strips=False,bake_anim_use_all_actions=False,
            bake_anim_force_startend_keying=True,bake_anim_simplify_factor=0.,bake_anim_step=1.,
            use_custom_props=False,path_mode=core.PATH_MODE,embed_textures=False,colors_type=core.COLORS_TYPE)
        core.patch_fbx_units(path,float(preset["patch_fbx_unit_scale_to"]))
    finally:
        restore()


def measure(scene,arm,mesh,probe,expected_pos,expected_faces,pinned,receipt,reference):
    action=arm.animation_data.action
    action_range=tuple(float(v) for v in action.frame_range)
    assert action_range==(FIRST,LAST),action_range
    assert scene.render.fps/scene.render.fps_base==FPS,(scene.render.fps,scene.render.fps_base)
    scene.frame_set(FIRST)
    rest=probe.points(mesh,evaluated=True).astype(np.float64)
    bind=probe.points(mesh).astype(np.float64)
    assert bind.shape==expected_pos.shape
    bind_max_uu=float(100*np.linalg.norm(bind-expected_pos,axis=1).max())
    topology_exact=bool(np.array_equal(probe.topology(mesh),expected_faces))
    target_vertices={s:d["index"] for s,d in receipt["wrist_surface_probes"].items()}
    positions_ref={s:np.array(arm.matrix_world@arm.pose.bones[f"hand.{s}"].head) for s in ("L","R")}
    rest_root=np.array(arm.matrix_world@arm.pose.bones["root"].head)
    rest_anchored=rest[pinned]
    rest_torso=np.array(arm.matrix_world@arm.pose.bones["spine"].tail)
    samples=[]
    for f in (FIRST+i/2 for i in range((LAST-FIRST)*2+1)):
        scene.frame_set(int(f),subframe=f-int(f))
        xyz=probe.points(mesh,evaluated=True).astype(np.float64)
        delta=xyz[:,:2]-rest_root[:2]
        radius2=np.einsum("ij,ij->i",delta,delta)
        far=int(radius2.argmax())
        pin_delta=xyz[pinned]-rest_anchored
        pin_max=float(np.sqrt(np.einsum("ij,ij->i",pin_delta,pin_delta).max())*100)
        sample={"frame":f,"radius_uu":float(np.sqrt(radius2[far])*100),"radial_vertex":far,
                "lower_smoke_and_pedestal_drift_uu":pin_max,
                "root_drift_uu":float(np.linalg.norm(np.array(arm.matrix_world@arm.pose.bones["root"].head)-rest_root)*100),
                "mobile_lowest_z_uu":float(xyz[~pinned,2].min()*100),
                "surface_wrist_motion_uu":{
                    s:float(np.linalg.norm(xyz[i]-rest[i])*100) for s,i in target_vertices.items()},
                "bone_wrist_motion_uu":{
                    s:float(np.linalg.norm(np.array(arm.matrix_world@arm.pose.bones[f"hand.{s}"].head)-at)*100)
                    for s,at in positions_ref.items()},
                "torso_displacement_uu":float(np.linalg.norm(np.array(arm.matrix_world@arm.pose.bones["spine"].tail)-rest_torso)*100)}
        samples.append(sample)
    return_delta=float(100*np.linalg.norm(xyz-rest,axis=1).max())
    neutral_first=float(100*np.linalg.norm(rest-bind,axis=1).max())
    worst=max(samples,key=lambda x:x["radius_uu"])
    worst_pins=max(x["lower_smoke_and_pedestal_drift_uu"] for x in samples)
    worst_root=max(x["root_drift_uu"] for x in samples)
    pauses={f:next(x for x in samples if x["frame"]==f) for f,_ in STOPS}
    expected_radii=reference["endpoint_radii_m"]
    endpoint_deviation=max(abs(pauses[f]["radius_uu"]-expected_radii[name]*BASELINE_SCALING) for f,name in STOPS)

    def isolated(active,first,stop,last):
        passive="L" if active=="R" else "R"
        phase=[x for x in samples if first<=x["frame"]<=last]
        return {"active_endpoint_surface_uu":pauses[stop]["surface_wrist_motion_uu"][active],
                "active_endpoint_joint_uu":pauses[stop]["bone_wrist_motion_uu"][active],
                "passive_surface_max_uu":max(x["surface_wrist_motion_uu"][passive] for x in phase),
                "passive_joint_max_uu":max(x["bone_wrist_motion_uu"][passive] for x in phase)}

    gestures={side:isolated(side,*span) for side,span in (("R",(1,11,21)),("L",(21,31,41)))}
    expected_motion={side:reference["segments"][f"rest to open-{name}"]["samples"][-1]
                     for side,name in (("R","right"),("L","left"))}
    deliberate=all(abs(g["active_endpoint_surface_uu"]-
                       expected_motion[s]["wrist_surface_motion_m"][s]*BASELINE_SCALING)<SPACE_TOL
                   and abs(g["active_endpoint_joint_uu"]-
                           expected_motion[s]["wrist_joint_motion_m"][s]*BASELINE_SCALING)<SPACE_TOL
                   and max(g["passive_surface_max_uu"],g["passive_joint_max_uu"])<SPACE_TOL for s,g in gestures.items())
    checks={"neutral_export_preserves_bind_positions":bind_max_uu<SPACE_TOL,
            "bind_triangle_indices_exact":topology_exact,"full_mesh_fits_fixed_radius":worst["radius_uu"]<=RADIUS_LIMIT,
            "anchored_lower_smoke_and_pedestal":worst_pins<SPACE_TOL,
            "fixed_actor_root":worst_root<SPACE_TOL,
            "whole_mesh_rest_first_and_last":max(neutral_first,return_delta)<SPACE_TOL,
            "archived_gesture_endpoints_and_passive_arms":deliberate,
            "archived_radius_at_pose_endpoints":endpoint_deviation<SPACE_TOL,
            "mobile_mesh_clears_pedestal_plane":min(x["mobile_lowest_z_uu"] for x in samples)>probe.BASE_TOP_ESTIMATE*BASELINE_SCALING}
    return {"measurements_pass":all(checks.values()),"checks":checks,
            "action_frame_range":action_range,"sample_count":len(samples),"sample_step_frames":.5,
            "geometry_vertices":len(bind),"geometry_triangles":len(expected_faces),"pinned_vertices":int(pinned.sum()),
            "bind_shape_max_error_uu":bind_max_uu,"neutral_first_max_diff_uu":neutral_first,
            "return_to_rest_max_diff_uu":return_delta,"worst_sample":worst,"max_pinned_drift_uu":worst_pins,
            "max_root_drift_uu":worst_root,"maximum_reference_endpoint_radius_error_uu":endpoint_deviation,
            "gestures":gestures,"boundary_samples":pauses,"samples":samples}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo",required=True,type=Path)
    p.add_argument("--out",required=True,type=Path)
    a=p.parse_args(sys.argv[sys.argv.index("--")+1:])
    assert bpy.app.background
    sys.dont_write_bytecode=True
    repo,out=a.repo.resolve(),a.out.resolve()
    assert not out.is_relative_to(repo)
    out.mkdir(parents=True,exist_ok=True)
    sys.path[:0]=[str(repo/"tools/art/tabletop_metal"),str(repo/"tools/tripo-pipeline/blender")]
    import rig_probe_common as common
    from candidate_build import core
    probe=module(repo/ASSET/"reproduce/build_and_readback.py","kakodaemon_approved_probe")
    normalize=module(repo/EXPORTER,"archived_normalization")
    conversion=module(repo/FRAME_CONVERT,"archived_animated_export")
    receipt=read(repo/ASSET/"rig-probe.json")
    reference=read(repo/ENVELOPE/"report-corrected.json")
    corrections=read(repo/ENVELOPE/"pose-corrections.json")
    src=repo/ASSET/receipt["fbx"]["path"]
    source_sha=sha(src)
    assert source_sha==receipt["fbx"]["sha256"]==reference["source_fbx_sha256"]
    assert all(reference["checks"].values()) and reference["pose_corrections"]==corrections
    scale=reference["neutral_scale_uu_per_m"]
    assert scale==BASELINE_SCALING
    preset=core.load_preset(repo/PRESET)
    scene,arm,mesh=imported(src,False)
    for bone in arm.pose.bones:
        bone.matrix_basis=Matrix.Identity(4)
    bpy.context.view_layer.update()
    quaternions=pose_library(arm,probe,common,corrections)
    original=probe.points(mesh,evaluated=True).astype(np.float64)
    original_faces=probe.topology(mesh)
    pinned=original[:,2]<=probe.PIN_TOP
    assert int(pinned.sum())==receipt["pinned_vertices"]
    origin=arm.matrix_world@arm.data.bones["root"].head_local
    origin.z=float(original[:,2].min())
    rotation=Matrix.Rotation(math.radians(preset["export_space_rotation_z_degrees"]),4,"Z")
    intended=(original-np.array(origin))@np.array(rotation.to_3x3()).T*scale/100
    transform=Matrix.Scale(scale,4)@rotation@Matrix.Translation(-origin)
    key_clip(scene,arm,quaternions)
    rest_inverse={bone.name:(arm.matrix_world@bone.matrix_local).inverted() for bone in arm.data.bones}
    motions=[]
    for frame in range(FIRST,LAST+1):
        scene.frame_set(frame)
        motions.append({bone.name:arm.matrix_world@bone.matrix@rest_inverse[bone.name] for bone in arm.pose.bones})
    scene.frame_set(FIRST)
    arm.animation_data_clear()
    for bone in arm.pose.bones:
        bone.matrix_basis=Matrix.Identity(4)
    bpy.context.view_layer.update()
    conversion.uncouple_edit_bone_endpoints(arm)
    normalize.move_to_export_frame(scene,arm,[mesh],transform)
    arm.name="Armature"
    conversion.rekey(scene,arm,motions,transform)
    arm.animation_data.action.name="Kakodaemon Draft Anchored Gesture 30fps"
    dst=out/"SK_Kakodaemon_1bAnchoredGesture30fps.fbx"
    export(scene,arm,mesh,dst,preset,core)
    scene,arm,mesh=imported(dst,True)
    parents={bone.name:bone.parent.name if bone.parent else None for bone in arm.data.bones}
    assert parents==receipt["hierarchy"]
    diagnostics=measure(scene,arm,mesh,probe,intended,original_faces,pinned,receipt,reference)
    sources=[ASSET/"reproduce/build_and_readback.py",ASSET/"rig-probe.json",ENVELOPE/"report-corrected.json",
             ENVELOPE/"pose-corrections.json",EXPORTER,FRAME_CONVERT,PRESET,REVIEW/"overlay-rig-contract.json"]
    report={"schema":"unmatched.kakodaemon-draft-motion-export/1","blender":bpy.app.version_string,
            "source_file":src.relative_to(repo).as_posix(),"source_sha256":source_sha,
            "export_file":dst.name,"export_bytes":dst.stat().st_size,"export_sha256":sha(dst),
            "source_dependencies":{x.as_posix():sha(repo/x) for x in sources},
            "scale_uu_per_source_m":scale,"radius_limit_uu":RADIUS_LIMIT,"fps":FPS,
            "duration_s":(LAST-FIRST)/FPS,"pose_keys":STOPS,"production_eligible":False,
            "scope":"Draft offline film at the approved poses; no production gameplay clip or Unreal evidence.",
            **diagnostics}
    (out/"motion-readback.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    print("RESULT",report["measurements_pass"],report["checks"],"max radius",report["worst_sample"]["radius_uu"],
          "gestures",report["gestures"],flush=True)


if __name__=="__main__":
    main()
