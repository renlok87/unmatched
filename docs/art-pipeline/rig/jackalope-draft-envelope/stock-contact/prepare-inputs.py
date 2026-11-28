"""Prepare exact bend-free pedestal geometry and the draft Jackalope's four-foot contact fixture."""
import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys

import bpy
from mathutils import Matrix
import numpy as np

SOURCE_SHA="27df8de28f71d95aae6b6d9397fa36c60175bcc25a7bdd9f96636e90113fa4a9"
SCALE=.900198206885969
WEIGHT=.999
AUTHORED_SOLE_TOP_DRAFT_UU=.075
FOOT_BONES=("fore_paw.L","fore_paw.R","hind_paw.L","hind_paw.R")
# pulse() is zero at both boundaries. Convert native Blender frames 1..60 to 0..59.
PIN_PHASES = {
    "fore_paw.L": [[0, 31], [49, 59]],
    "fore_paw.R": [[0, 40], [58, 59]],
    "hind_paw.L": [[0, 59]],
    "hind_paw.R": [[0, 59]],
}
PRESET=Path("blender/_tools/presets/UM_FBX_v1.json")


def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def xyz(mesh,transform):
    co=np.empty(len(mesh.vertices)*3,dtype=np.float32)
    mesh.vertices.foreach_get("co",co)
    matrix=np.asarray(transform,dtype=np.float64)
    return co.reshape(-1,3)@matrix[:3,:3].T+matrix[:3,3]


def triangles(mesh):
    mesh.calc_loop_triangles()
    return np.array([tuple(t.vertices) for t in mesh.loop_triangles],dtype=np.int32)


def dump(path,data):
    path.write_text(json.dumps(data,indent=2)+"\n",encoding="utf-8",newline="\n")


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo",required=True,type=Path)
    p.add_argument("--source",required=True,type=Path)
    p.add_argument("--out",required=True,type=Path)
    arg=p.parse_args(sys.argv[sys.argv.index("--")+1:])
    assert bpy.app.background
    sys.dont_write_bytecode=True
    arg.out.mkdir(parents=True,exist_ok=True)
    source=arg.source.resolve()
    out=arg.out.resolve()
    assert sha(source)==SOURCE_SHA
    sys.path.insert(0,str(arg.repo/"tools/tripo-pipeline/blender"))
    from candidate_build import core
    preset=core.load_preset(arg.repo/PRESET)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(source),use_anim=True,anim_offset=0.0)
    scene=bpy.context.scene
    arm,=[x for x in scene.objects if x.type=="ARMATURE"]
    body,base=[next(o for o in scene.objects if o.type=="MESH" and o.name.startswith("Jackalope"+name))
               for name in ("Body","Base")]
    source_mesh_names=[body.name,base.name]
    frames=tuple(map(float,arm.animation_data.action.frame_range))
    assert frames==(1,60)
    fps=scene.render.fps/scene.render.fps_base
    assert len(arm.data.bones)==18 and all(n in arm.data.bones for n in FOOT_BONES)
    scene.frame_set(1)
    dg=bpy.context.evaluated_depsgraph_get()
    # The source was already normalized into board/export space. Preserve its neutral world vertices.
    ev=base.evaluated_get(dg)
    original=xyz(ev.data,ev.matrix_world)
    base_topology=triangles(ev.data)
    assert len(original)==29776 and len(base_topology)==52295
    assert all(g.name=="root" for g in base.vertex_groups)
    assert all(len(v.groups)==1 and v.groups[0].weight>=.9999 for v in base.data.vertices)
    body_coords=xyz(body.data,body.matrix_world)
    body_h=float(np.ptp(body_coords[:,2]))
    floor_band_m=AUTHORED_SOLE_TOP_DRAFT_UU*SCALE/100
    relative_floor_band=floor_band_m/body_h
    support_details={}
    for name in FOOT_BONES:
        g=body.vertex_groups[name].index
        matching=np.array([any(h.group==g and h.weight>=WEIGHT for h in v.groups)
                            for v in body.data.vertices],dtype=bool)
        minimum=float(body_coords[matching,2].min())
        physical=matching&(body_coords[:,2]<=minimum+floor_band_m)
        coordinates=body_coords[physical]
        assert len(coordinates)>=12,name
        support_details[name]={"weights_matching":int(matching.sum()),"selected_sole_vertices":len(coordinates),
                               "group_minimum_z_m":minimum,"sole_z_bounds_m":[float(coordinates[:,2].min()),float(coordinates[:,2].max())],
                               "sole_centroid_m":coordinates.mean(0).tolist(),"pin_frames":PIN_PHASES[name]}
    center=np.array(arm.matrix_world@arm.pose.bones["root"].head).tolist()
    # Export an evaluated copy with identity object transform, no skin, no action, and no origin change.
    data=bpy.data.meshes.new_from_object(ev)
    data.transform(Matrix.Scale(100.0,4)@ev.matrix_world)
    static=bpy.data.objects.new("SM_TheJackalope_DraftMotionBase",data)
    scene.collection.objects.link(static)
    base_fbx=out/"SM_TheJackalope_DraftMotionBase.fbx"
    pin=core.make_fbx_deterministic()
    try:
        core.export_fbx(scene,base_fbx,[static],static,{"MESH"},preset)
    finally:
        pin()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(base_fbx))
    imported,=list(bpy.context.scene.objects)
    assert imported.type=="MESH" and imported.animation_data is None and not imported.modifiers
    readback=xyz(imported.data,imported.matrix_world)
    readback_faces=triangles(imported.data)
    assert np.array_equal(base_topology,readback_faces), "base topology changed in static export"
    displacement_max=float(np.linalg.norm(original-readback,axis=1).max())
    assert displacement_max<=1e-7,displacement_max
    spec={"hero":"The Jackalope",
          "target":{"base_fbx":base_fbx.as_posix(),"sk_fbx":source.as_posix(),"sha256":SOURCE_SHA},
          "meshes":{"body":source_mesh_names[0]},"fps":fps,
          "clips":{"DraftMotionProbe":{"frames":59,"role":"oneshot","contact":{"supports":{
              name:{"pin_frames":PIN_PHASES[name],"minimum_weight":WEIGHT,"floor_band_of_height":relative_floor_band}
                  for name in FOOT_BONES}}}}}
    dump(out/"clip-contact-spec.json",spec)
    negative = deepcopy(spec)
    negative["clips"]["DraftMotionProbe"]["contact"]["supports"]["fore_paw.L"]["pin_frames"].insert(1, [40, 40])
    dump(out/"clip-contact-spec-negative.json", negative)
    report={"schema":"unmatched.jackalope-draft-stock-contact-input/1","blender":bpy.app.version_string,
            "source_fbx":source.name,"source_sha256":SOURCE_SHA,"source_mesh_names":source_mesh_names,
            "source_root_neutral_m":center,"source_frame_range":frames,"spec_fps":fps,
            "spec_frames":59,"base_fbx":base_fbx.name,"base_sha256":sha(base_fbx),"base_bytes":base_fbx.stat().st_size,
            "base_exact_same_triangle_indices":True,"base_world_max_readback_vertex_delta_m":displacement_max,
            "base_vertices":len(readback),"base_triangles":len(readback_faces),
            "body_height_m":body_h,"minimum_weight":WEIGHT,"floor_band_m":floor_band_m,
            "floor_band_of_height":relative_floor_band,"supports":support_details,
            "negative_fixture": {"bone": "fore_paw.L", "added_pin_frames": [40, 40], "native_frame": 41}}
    dump(out/"prep-readback.json",report)
    print(json.dumps(report,indent=2),flush=True)


if __name__=="__main__":
    main()
