"""Read-only per-node geometry access for the Tripo H2 pair."""
from pathlib import Path
import argparse
import hashlib
import importlib.util
import json
import struct
import numpy as np
from scipy.spatial import cKDTree

TASK = "cda51fb2-dd75-4e8a-a3dd-6bd993ceb075"
SHA = "83086d9fdbd48bcef4b6013b575060669a233034c3f2611e74dafb6bf8940a25"
PARTS_LEFT = (1, 2, 3, 5, 8, 10, 11, 13, 18)
PARTS_RIGHT = (0, 6, 7, 9, 12, 14, 15, 16, 17)
FOOT_PARTS = (11, 10, 15, 14)
TYPES = {5120:"i1", 5121:"u1", 5122:"<i2", 5123:"<u2", 5125:"<u4", 5126:"<f4"}

def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))

def load_parts(path):
    data = path.read_bytes()
    if struct.unpack_from("<4sII",data) != (b"glTF",2,len(data)):
        raise ValueError("invalid GLB header")
    size, tag = struct.unpack_from("<I4s", data, 12)
    if tag != b"JSON":
        raise ValueError("invalid JSON chunk tag")
    doc = json.loads(data[20:20+size])
    bin_length, bin_tag = struct.unpack_from("<I4s",data,20+size)
    if bin_tag != b"BIN\x00" or 28+size+bin_length != len(data):
        raise ValueError("invalid BIN chunk")
    binary = memoryview(data)[28+size:]
    def arr(i, n):
        a=doc["accessors"][i]
        b=doc["bufferViews"][a["bufferView"]]
        d=np.dtype(TYPES[a["componentType"]])
        if "sparse" in a or b.get("buffer",0):
            raise ValueError("expected embedded dense accessor")
        return np.ndarray((a["count"],n),dtype=d,buffer=binary,
                          offset=b.get("byteOffset",0)+a.get("byteOffset",0),
                          strides=(b.get("byteStride",n*d.itemsize),d.itemsize))
    parts={}
    for n in doc["nodes"]:
        if any(x in n for x in ("matrix","translation","rotation","scale")):
            raise ValueError("unexpected node transform")
        if "mesh" not in n:
            continue
        if not n["name"].startswith("tripo_part_"):
            raise ValueError("unexpected mesh node name")
        k=int(n["name"].split("_")[-1])
        if k in parts:
            raise ValueError("duplicate part id")
        prim,=doc["meshes"][n["mesh"]]["primitives"]
        if prim.get("mode",4)!=4:
            raise ValueError("expected triangles")
        v=arr(prim["attributes"]["POSITION"],3)
        f=arr(prim["indices"],1).reshape(-1,3).astype(np.int32)
        if f.min() < 0 or f.max() >= len(v) or not np.isfinite(v).all():
            raise ValueError("invalid positions or indices")
        parts[k]=(v[:,[0,2,1]] * np.array([1,-1,1],dtype=np.float32),f)
    return parts, hashlib.sha256(data).hexdigest()

def boundary_vertices(v, f):
    e=np.sort(f[:,[[0,1],[1,2],[2,0]]].reshape(-1,2),axis=1)
    eu,n=np.unique(e,axis=0,return_counts=True)
    return v[np.unique(eu[n==1])]

def geometry_helper(repo):
    file=repo/"art/pipeline-candidates/ASSET-THE-JACKALOPE-001/20261128-draft-hind-clearance/reproduce/validate_clearance.py"
    spec=importlib.util.spec_from_file_location("qa_helper",file)
    h=importlib.util.module_from_spec(spec);spec.loader.exec_module(h)
    return h

def hits(q, tri, xy):
    lo, hi=tri[:,:,:2].min(1),tri[:,:,:2].max(1)
    return q.signed_hits(tri,lo,hi,xy)

def make_union(parts):
    vs=[];fs=[]; l=0
    for k in sorted(parts):
        v,f=parts[k]
        vs.append(v)
        fs.append(f+l)
        l+=len(v)
    vv=np.concatenate(vs)
    ff=np.concatenate(fs)
    v,ids=np.unique(vv,axis=0,return_inverse=True)
    return v,ids[ff]

def nearby_vertices(a,b):
    d,i=cKDTree(b).query(a)
    ix=int(d.argmin())
    return float(d[ix]), a[ix].tolist(),b[i[ix]].tolist()

def explore(args):
    q=geometry_helper(args.repo)
    p,sha=load_parts(args.run/"source/rosencrantz-pair-h2-tripo-cda51fb2-parts19.glb")
    print('sha',sha)
    vs={k:v for k,(v,f) in p.items()}
    bd={k:boundary_vertices(v,f) for k,(v,f) in p.items()}
    for k in sorted(p):
        v,f=p[k]
        print('part',k,len(v),len(bd[k]), 'bounds',v.min(0),v.max(0),'r',np.linalg.norm(v[:,:2],axis=1).max())
    for k in (*FOOT_PARTS,9,13,18):
        for other in sorted(p):
            if other==k or not len(bd[other]) or not len(bd[k]):
                continue
            a,b=bd[k],bd[other];d,idx=cKDTree(b).query(a)
            n=int((d<1e-7).sum())
            if (k in FOOT_PARTS and other==4) or n:
                xy=a[d<1e-7]
                print('seam',k,other,float(d.min()),n, xy.min(0) if n else (),xy.max(0) if n else ())
    allv,allf=make_union(p)
    print('welded',len(allv),len(allf))
    z=allv[allf,2]; mi,ma=z.min(1),z.max(1)
    for h in [.03,.07,.0735,.074,.0745,.075,.076,.077,.08,.0825,.085,.09,.10,.12]:
        at,bad,loops=q.slice_loops(allv,allf,mi,ma,h)
        ds=sorted((q.polygon(w) for w in loops if abs(q.signed_area(w))>.0005),key=lambda w:w['centroid'][0])
        print('slice',h,bad,len(loops),[[round(d['area_m2'],6),*[round(x,5) for x in d['centroid']]] for d in ds])
    tr=allv[allf]; lo=tr[:,:,:2].min(1); hi=tr[:,:,:2].max(1)
    for xy in [(-.14,.07),(.15,.07),(-.14,-.145),(.15,-.145),(-.24,.16),(.24,.16),(0,.14),(0,-.14),(-.24,-.07),(-.035,-.07),(.07,-.07),(.243,-.07),(-.20,.02),(-.08,.02),(.10,.02),(.215,.02)]:
        print('ray',xy,q.signed_hits(tr,lo,hi,xy)[:4])
    left=np.concatenate([vs[k] for k in PARTS_LEFT]); right=np.concatenate([vs[k] for k in PARTS_RIGHT])
    print('pair candidates', nearby_vertices(left[left[:,0]>-0.01],right[right[:,0]<0.06]))
    for lim in [.40,.43,.45,.47,.49,.51,.53]:
        blad=vs[13][vs[13][:,2]<lim]
        clothing=np.concatenate([vs[k] for k in (3,11)])
        clothing=clothing[(clothing[:,0]<-.14)&(clothing[:,2]>.32)&(clothing[:,2]<.55)]
        print('blade below vs clothing',lim, len(blad), nearby_vertices(blad,clothing))

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--run',type=Path,required=True);ap.add_argument('--repo',type=Path,required=True)
    explore(ap.parse_args())
