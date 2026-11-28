
"""Transfer measured neutral-model edits to the UV-split Tripo twin."""
import argparse
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import sys

import numpy as np

ASSET = Path("art/pipeline-candidates/ASSET-YENNENGA-ARCHER-001")
REPAIR = ASSET / "20261128-h2-bowstring-clearance"
spec = spec_from_file_location("bowstring", REPAIR / "reproduce/clear_bowstring.py")
transfer = module_from_spec(spec)
spec.loader.exec_module(transfer)
EDIT_PARTS = {8, 9, 13}
SOLE_OFFSET = 0.00317
SOLE_FLAT_THROUGH = 0.065
SOLE_FADE_TO = 0.110

def geometry(doc, binary, index):
    _, faces, primitive = transfer.mesh(doc, binary, index)
    pos_id = primitive["attributes"]["POSITION"]
    return transfer.fields(doc, binary, pos_id), len(faces), primitive

def unique(array):
    return np.unique(np.round(array.astype(np.float32), 7), axis=0,
                     return_index=True, return_inverse=True)

def transform_normals(index, position, normal, proof):
    y = position[:, 1].astype(np.float64)
    if index == 13:
        _, slope = transfer.displacement(y, proof["deformation_z_span_m"])
        mult = slope * proof["maximum_shift_m"]
        enabled = mult != 0
        dn = normal[enabled].astype(np.float64)
        dx, dy = proof["direction_xy"]
        dn[:,1] -= mult[enabled] * (dn[:,0]*dx - dn[:,2]*dy)
    else:
        _, slope = transfer.smooth((SOLE_FADE_TO-y)/(SOLE_FADE_TO-SOLE_FLAT_THROUGH))
        mult = SOLE_OFFSET*slope/(SOLE_FADE_TO-SOLE_FLAT_THROUGH)
        enabled = mult != 0
        dn = normal[enabled].astype(np.float64)
        dn[:,1] /= 1+mult[enabled]
    normal[enabled] = dn/np.linalg.norm(dn,axis=1,keepdims=True)
    return int(enabled.sum())

def main():
    opts = argparse.ArgumentParser(description=__doc__)
    opts.add_argument("original",type=Path)
    opts.add_argument("repaired",type=Path)
    opts.add_argument("textured",type=Path)
    opts.add_argument("output",type=Path)
    opts.add_argument("--report",type=Path,required=True)
    opts.add_argument("--smoke",action="store_true")
    a=opts.parse_args(sys.argv[sys.argv.index("--")+1:])
    raw,repaired,texture=[p.read_bytes() for p in (a.original,a.repaired,a.textured)]
    assert transfer.sha(raw)==transfer.SOURCE_SHA
    orig_doc, orig_bin=transfer.unpack(raw)
    fix_doc, fix_bin=transfer.unpack(repaired)
    tex_doc, tex_bin=transfer.unpack(texture)
    for doc in (orig_doc,fix_doc,tex_doc):
        assert len(doc["meshes"])==14
    if not a.smoke:
        assert len(tex_doc["images"])>=42
    proof=json.loads((REPAIR/"reports/bowstring-proof.json").read_bytes())
    edited=bytearray(tex_bin)
    edited_views=set()
    reports={}
    for part in range(14):
        o, n, _=geometry(orig_doc,orig_bin,part)
        fixed, n_fix, _=geometry(fix_doc,fix_bin,part)
        t, n_tex, prim=geometry(tex_doc,tex_bin,part)
        assert n==n_fix==n_tex
        unique_raw, first, raw_inverse=unique(o)
        unique_tex, _, tex_inverse=unique(t)
        if not np.array_equal(unique_raw,unique_tex):
            raise RuntimeError(f"{part}: raw vs textured differs in unique source positions")
        changed=0
        normals=0
        if part in EDIT_PARTS:
            assert np.array_equal(np.round(fixed[first][raw_inverse.ravel()],7),np.round(fixed,7))
            attrs=prim["attributes"]
            assert "TANGENT" not in attrs
            assert a.smoke or "TEXCOORD_0" in attrs
            pos=transfer.fields(tex_doc,edited,attrs["POSITION"])
            normal=transfer.fields(tex_doc,edited,attrs["NORMAL"])
            moved=fixed[first][tex_inverse.ravel()]
            changed=int(np.count_nonzero(np.any(moved != t,axis=1)))
            pos[:]=moved
            normals=transform_normals(part,t,normal,proof)
            for key,array in (("POSITION",pos),("NORMAL",normal)):
                accessor=tex_doc["accessors"][attrs[key]]
                edited_views.add(accessor["bufferView"])
                for field,bound in (("min",array.min(0)),("max",array.max(0))):
                    if field in accessor:
                        accessor[field]=bound.tolist()
        measured, _, _=geometry(tex_doc,edited,part)
        assert np.array_equal(unique(measured)[0],unique(fixed)[0]),part
        reports[str(part)]={"triangles":n,"unique_original_positions":len(unique_raw),
                            "texture_vertices":len(t),"changed_positions":changed,"normal_updates":normals}
    ranges=sorted((tex_doc["bufferViews"][i]["byteOffset"],
                   tex_doc["bufferViews"][i]["byteOffset"]+tex_doc["bufferViews"][i]["byteLength"]) for i in edited_views)
    start=0
    for lo,hi in ranges:
        assert tex_bin[start:lo]==edited[start:lo]
        start=hi
    assert tex_bin[start:]==edited[start:]
    packed=transfer.pack(tex_doc,edited)
    output_doc,output_bin=transfer.unpack(packed)
    assert output_bin==edited
    assert len(output_doc.get("images",[]))==len(tex_doc.get("images",[]))
    a.output.write_bytes(packed)
    data={"schema":"unmatched.yennenga-h2-texture-twin-clearance/1","smoke":a.smoke,
          "original":{"name":a.original.name,"sha256":transfer.sha(raw)},
          "repaired":{"name":a.repaired.name,"sha256":transfer.sha(repaired)},
          "textured":{"name":a.textured.name,"sha256":transfer.sha(texture)},
          "result":{"name":a.output.name,"sha256":transfer.sha(packed),"bytes":len(packed)},
          "matching_rounded_unique_position_sets_all_parts":True,"triangles_by_part_preserved":True,
          "unchanged_other_binary_ranges":True,"texture_images":len(tex_doc.get("images",[])),
          "parts":reports}
    a.report.write_text(json.dumps(data,indent=2)+"\n",encoding="utf-8",newline="\n")
    print(data["result"], flush=True)

if __name__=="__main__":
    main()
