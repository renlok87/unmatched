
"""Low-poly scout input: lower only the sole contact zone, leaving each ankle seam fixed."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import json
import sys

import numpy as np

asset=Path("art/pipeline-candidates/ASSET-YENNENGA-ARCHER-001")
base=asset/"20261128-h2-bowstring-clearance"
spec=spec_from_file_location("bowstring",base/"reproduce/clear_bowstring.py")
source=module_from_spec(spec)
spec.loader.exec_module(source)
input_path=base/"work/yennenga-archer-h2-bowstring-proof.glb"
raw=input_path.read_bytes()
proof=json.loads((base/"reports/bowstring-proof.json").read_bytes())
assert source.sha(raw)==proof["revised_sha256"]

doc, data=source.unpack(raw)
revised=bytearray(data)
floor_offset=.00317
flat_through=.065
fade_to=.110
changes=[]
for index in (8,9):
    _,_,primitive=source.mesh(doc,data,index)
    instr=primitive["attributes"]
    position=source.fields(doc,revised,instr["POSITION"])
    normal=source.fields(doc,revised,instr["NORMAL"])
    z=position[:,1].astype(np.float64)
    gain,derivative=source.smooth((fade_to-z)/(fade_to-flat_through))
    active=gain>0
    curved=(derivative>0)
    position[active,1]=z[active]-floor_offset*gain[active]
    segment_normals=normal[curved].astype(np.float64)
    segment_normals[:,1]/=1+floor_offset*derivative[curved]/(fade_to-flat_through)
    segment_normals/=np.linalg.norm(segment_normals,axis=1,keepdims=True)
    normal[curved]=segment_normals
    for semantic,array in (("POSITION",position),("NORMAL",normal)):
        doc["accessors"][instr[semantic]]["min"]=array.min(axis=0).tolist()
        doc["accessors"][instr[semantic]]["max"]=array.max(axis=0).tolist()
    changes.append({"part":index,"changed_vertices":int(active.sum()),"ankle_vertices_unchanged":int((~active).sum())})
packed=source.pack(doc,revised)
output=Path(sys.argv[sys.argv.index("--")+1])
output.write_bytes(packed)
print(json.dumps({"output":output.as_posix(),"sha256":source.sha(packed),"sole_offset_source_m":floor_offset,
                  "flat_through_source_m":flat_through,"fade_to_source_m":fade_to,"changes":changes},indent=2))
