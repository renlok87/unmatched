"""Offline, geometry-only retouch of the digital miniature bowstring."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys

import bpy
from mathutils.bvhtree import BVHTree
import numpy as np

SOURCE_SHA = "c3d70e619ad939d88b3fc98df657460d6611fb4956f847c6b72b4e059f25fabc"
ACCEPT_NEAREST = .0012


def sha(data):
    return hashlib.sha256(data).hexdigest()


def unpack(data):
    assert struct.unpack_from("<4sII", data) == (b"glTF", 2, len(data))
    size, fmt = struct.unpack_from("<I4s", data, 12)
    assert fmt == b"JSON"
    doc = json.loads(data[20:20+size])
    data_length, data_fmt = struct.unpack_from("<I4s", data, 20+size)
    assert data_fmt == b"BIN\0" and 28+size+data_length == len(data)
    return doc, data[28+size:]


def pack(doc, binary):
    raw = json.dumps(doc, ensure_ascii=True, separators=(",", ":")).encode("ascii")
    raw += b" " * (-len(raw) % 4)
    length = len(raw) + len(binary) + 28
    return (struct.pack("<4sIII4s", b"glTF", 2, length, len(raw), b"JSON") + raw
            + struct.pack("<I4s", len(binary), b"BIN\0") + binary)


def fields(doc, binary, index):
    a = doc["accessors"][index]
    v = doc["bufferViews"][a["bufferView"]]
    assert v["buffer"] == 0 and not v.get("byteStride") and not a.get("sparse")
    dtype = {5126: "<f4", 5125: "<u4", 5123: "<u2"}[a["componentType"]]
    width = {"VEC3": 3, "SCALAR": 1}[a["type"]]
    data = np.frombuffer(binary, dtype=dtype, count=a["count"]*width,
                         offset=v["byteOffset"]+a.get("byteOffset", 0))
    return data.reshape(-1, width) if width != 1 else data


def mesh(doc, binary, index):
    assert doc["nodes"][index+1] == {"name": f"tripo_part_{index}", "mesh": index}
    primitive, = doc["meshes"][index]["primitives"]
    assert primitive["mode"] == 4
    p = fields(doc, binary, primitive["attributes"]["POSITION"])
    faces = fields(doc, binary, primitive["indices"]).reshape(-1,3).astype(np.int32)
    return p[:, [0,2,1]] * [1,-1,1], faces, primitive


def tree(points, faces):
    return BVHTree.FromPolygons(points.tolist(), faces.tolist(), all_triangles=True)


def closest(t, ps):
    return min(t.find_nearest(v)[3] for v in ps.tolist())


def contact(a,b):
    return a.overlap(b)


def smooth(v):
    w = np.clip(v,0,1)
    return w**3*(10-15*w+6*w*w), 30*w*w*(1-w)**2


def displacement(z, spans):
    lo,left,right,hi=spans
    up, dup = smooth((z-lo)/(left-lo))
    down, ddown = smooth((hi-z)/(hi-right))
    return up*down, dup*down/(left-lo) - up*ddown/(hi-right)


def refine_distance(vertices, faces, target, roi, bound):
    """Give a lower bound from a maximal edge-length cover of candidate triangles."""
    lo,hi=roi
    ps=vertices[faces]
    core=ps[(ps[:,:,2].min(1) <= hi) & (ps[:,:,2].max(1) >= lo)]
    lower, upper = float("inf"),float("inf")
    samples=0
    for tri in core:
        a,b,c=tri
        distances=[target.find_nearest(point)[3] for point in (a.tolist(),b.tolist(),c.tolist())]
        longest=max(np.linalg.norm(a-b),np.linalg.norm(b-c),np.linalg.norm(c-a))
        if min(distances)-longest>bound:
            lower=min(lower,min(distances)-longest)
            upper=min(upper,min(distances))
            continue
        n=max(1,int(np.ceil(longest/.00016)))
        values=[]
        for i in range(n+1):
            for j in range(n+1-i):
                point=a+(b-a)*(i/n)+(c-a)*(j/n)
                values.append(target.find_nearest(point.tolist())[3])
        samples += len(values)
        upper=min(upper,min(values))
        lower=min(lower,min(values)-longest/n)
    return {"minimum_sample_m":upper,"conservative_lower_bound_m":lower,
            "dense_samples":samples,"candidate_triangles":len(core)}


def main():
    assert bpy.app.background
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("source", type=Path)
    ap.add_argument("--out", required=True, type=Path)
    a=ap.parse_args(sys.argv[sys.argv.index("--")+1:])
    a.out.mkdir(parents=True, exist_ok=True)
    raw=a.source.read_bytes()
    assert sha(raw)==SOURCE_SHA
    doc,binary=unpack(raw)
    loaded={idx:mesh(doc,binary,idx) for idx in (2,4,7,8,9,12,13)}
    trees={idx:tree(*loaded[idx][:2]) for idx in loaded}
    contact_pairs=((13,7),(13,4),(13,12),(4,7),(12,7),(8,2),(9,2))
    old={f"{i}-{j}":contact(trees[i],trees[j]) for i,j in contact_pairs}
    assert [len(hits) for hits in old.values()]==[42,63,24,93,46,195,166]
    v,f,primitive=loaded[13]
    arm_v=loaded[7][0]
    hit_points=v[f[np.unique([i for i,j in old["13-7"]])]].reshape(-1,3)
    zlo,zhi=hit_points[:,2].min(),hit_points[:,2].max()
    plate=(zlo-.028,zhi+.028)
    spans=(plate[0]-.145,*plate,plate[1]+.145)
    coef,deriv=displacement(v[:,2],spans)
    arm_lower,arm_upper=arm_v[:,2].min(),arm_v[:,2].max()
    near_arm=(v[:,2]>=arm_lower-.025)&(v[:,2]<=arm_upper+.025)
    low_band= (arm_lower-.022,arm_upper+.022)
    arm=trees[7]
    print("overlaps", {k:len(hits) for k,hits in old.items()}, "collision z", zlo,zhi, "spans",spans, flush=True)

    def try_deform(direction, amplitude):
        pts=v.copy()
        pts[:,0:2] += coef[:,None]*direction*amplitude
        nearest=closest(arm, pts[near_arm])
        check_tree=tree(pts,f) if nearest>=ACCEPT_NEAREST else None
        cleared=check_tree is not None and not contact(check_tree,arm)
        return cleared,pts,nearest,check_tree

    candidates=[]
    for angle in range(0,360,15):
        direction=np.array([np.cos(np.deg2rad(angle)), np.sin(np.deg2rad(angle))])
        low=0.0
        upper=None
        for amplitude in (.001,.002,.004,.008,.012,.020):
            success,*_=try_deform(direction,amplitude)
            if success:
                upper=amplitude
                break
            low=amplitude
        if upper is None:
            continue
        for _ in range(6):
            value=(low+upper)/2
            success,*_=try_deform(direction,value)
            if success: upper=value
            else: low=value
        candidates.append((upper,angle,direction))
    print("small displacements",[(a,d) for a,d,_ in sorted(candidates)[:8]], flush=True)
    amplitude,angle,direction=min(candidates,key=lambda x:x[0])
    amplitude += .0004
    success,adjusted,nearest,newtree=try_deform(direction,amplitude)
    assert success
    # Test all pieces whose original global AABBs overlap the adjusted string AABB.
    whole_contacts={}
    for idx in range(13):
        p,q,_=loaded[idx] if idx in loaded else mesh(doc,binary,idx)
        if np.any(np.maximum(p.min(0),adjusted.min(0))>np.minimum(p.max(0),adjusted.max(0))):
            continue
        target=trees[idx] if idx in trees else tree(p,q)
        whole_contacts[str(idx)]=len(contact(newtree,target))
    print("new contacts",whole_contacts,"angle",angle,"movement",amplitude, flush=True)
    assert all(key in ("4","12") or count==0 for key,count in whole_contacts.items())
    assert whole_contacts["4"]==63 and whole_contacts["12"]==24

    # Round-trip through float32 GLB before final outcome measurement.
    edited=bytearray(binary)
    fields(doc,edited,primitive["attributes"]["POSITION"])[:]=adjusted[:,[0,2,1]]*[1,1,-1]
    storage_positions=fields(doc,edited,primitive["attributes"]["POSITION"])
    posmeta=doc["accessors"][primitive["attributes"]["POSITION"]]
    posmeta["min"]=storage_positions.min(0).tolist()
    posmeta["max"]=storage_positions.max(0).tolist()
    orig_n=fields(doc,binary,primitive["attributes"]["NORMAL"])
    n=orig_n[:,[0,2,1]].astype(float)*[1,-1,1]
    changed=deriv!=0
    n[changed,2]-=deriv[changed]*amplitude*(n[changed,0]*direction[0]+n[changed,1]*direction[1])
    n[changed]/=np.linalg.norm(n[changed],axis=1)[:,None]
    stored=fields(doc,edited,primitive["attributes"]["NORMAL"])
    stored[changed]=n[changed][:,[0,2,1]]*[1,1,-1]
    normal_meta=doc["accessors"][primitive["attributes"]["NORMAL"]]
    normal_meta["min"]=stored.min(0).tolist()
    normal_meta["max"]=stored.max(0).tolist()
    packed=pack(doc,edited)
    final_doc,final_bin=unpack(packed)
    final_points,final_triangles,_=mesh(final_doc,final_bin,13)
    assert np.array_equal(final_triangles,f) and np.array_equal(final_points[coef==0],v[coef==0])
    assert np.array_equal(stored[~changed],orig_n[~changed])
    byte_ranges=sorted((doc["bufferViews"][i]["byteOffset"],
                        doc["bufferViews"][i]["byteOffset"]+doc["bufferViews"][i]["byteLength"])
                       for i in (39,40))
    last=0
    for low,high in byte_ranges:
        assert binary[last:low]==final_bin[last:low]
        last=high
    assert binary[last:]==final_bin[last:]
    finaltree=tree(final_points,final_triangles)
    final_contacts={f"{i}-{j}":contact(finaltree if i==13 else trees[i],trees[j]) for i,j in contact_pairs}
    new={key:len(hits) for key,hits in final_contacts.items()}
    assert all(set(old[key])==set(final_contacts[key]) for key in old if key!="13-7")
    assert new=={"13-7":0,"13-4":63,"13-12":24,"4-7":93,"12-7":46,"8-2":195,"9-2":166}
    distance=refine_distance(final_points,final_triangles,arm,low_band,.001)
    assert distance["conservative_lower_bound_m"]>=.001
    final=a.out/"yennenga-archer-h2-bowstring-proof.glb"
    final.write_bytes(packed)
    report={"source_file":a.source.name,"source_sha256":sha(raw),"revised_file":final.name,
            "revised_sha256":sha(packed),"blender":bpy.app.version_string,
            "original_collision_z_m":[float(zlo),float(zhi)],"deformation_z_span_m":list(map(float,spans)),
            "maximum_shift_m":float(amplitude),"direction_xy":direction.tolist(),
            "moved_string_vertices":int(np.count_nonzero(coef)),"string_vertices":len(v),"string_faces":len(f),
            "unchanged_all_other_geometry_buffers":True,"unchanged_string_triangles":True,
            "unchanged_all_other_contact_triangle_id_pairs":True,
            "source_overlap_pairs":{k:len(hits) for k,hits in old.items()},"revised_overlap_pairs":new,
            "all_candidate_other_parts_overlap":whole_contacts,"forearm_clearance":distance,
            "pose_acceptance":"static neutral only; production eligibility not evaluated"}
    (a.out/"bowstring-proof.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(report,indent=2), flush=True)


if __name__=="__main__":
    main()
