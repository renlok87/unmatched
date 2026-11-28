
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import json
import sys

import bpy
import numpy as np

root=Path("art/pipeline-candidates/ASSET-YENNENGA-ARCHER-001/20261128-h2-bowstring-clearance")
spec=spec_from_file_location("yennenga_clear_bowstring",root/"reproduce/clear_bowstring.py")
contact=module_from_spec(spec)
spec.loader.exec_module(contact)
source, setup, proof, output=[Path(item) for item in sys.argv[sys.argv.index("--")+1:]]
setup_report=json.loads(setup.read_bytes())
frame=setup_report["frame_map"]
proof=json.loads(proof.read_bytes())
bpy.ops.wm.open_mainfile(filepath=str(source.resolve()))
objects={}
for index in (2,4,7,8,9,10,11,12,13):
    obj=bpy.data.objects[f"LP_tripo_part_{index}"]
    mesh=obj.data
    points=np.empty(len(mesh.vertices)*3,dtype=np.float32)
    mesh.vertices.foreach_get("co",points)
    mat=np.array(obj.matrix_world)
    points=points.reshape(-1,3) @ mat[:3,:3].T + mat[:3,3]
    mesh.calc_loop_triangles()
    faces=np.empty(len(mesh.loop_triangles)*3,dtype=np.int32)
    mesh.loop_triangles.foreach_get("vertices",faces)
    tris=faces.reshape(-1,3)
    objects[index]=(points,tris,contact.tree(points,tris))
checks={}
for a,b in ((13,7),(13,4),(13,12),(4,7),(12,7),(8,2),(9,2),(8,10),(9,11)):
    hits=contact.contact(objects[a][2],objects[b][2])
    points = objects[a][0]
    neighbor = objects[b][2]
    query = min((neighbor.find_nearest(vertex.tolist())[3], vertex.tolist()) for vertex in points)
    checks[f"{a}-{b}"]={"surface_overlap_triangle_pairs":len(hits), "expected_overlap":(a,b)!=(13,7),
                        "closest_vertex_sample_m":query[0],"closest_vertex_xyz_m":query[1],
                        "bounds_z_m":[[points[:,2].min(),points[:,2].max()],[objects[b][0][:,2].min(),objects[b][0][:,2].max()]]}
p,f,_=objects[13]
arm=objects[7][0]
roi=(float(arm[:,2].min()),float(arm[:,2].max()))
clearance=contact.refine_distance(p,f,objects[7][2],roi,.0003)
output.write_text(json.dumps({
    "schema":"unmatched.tabletop-bowstring-retopo-scout/1",
    "input_corrected_glb_sha256":proof["revised_sha256"],
    "contact_checks":checks,"minimum_forearm_clearance_final_m":clearance,
    "measurements_scope":"neutral prepared tabletop scale; geometry-only retopology scout",
    "frame_map":frame,
},indent=2,default=float)+"\n",encoding="utf-8")
