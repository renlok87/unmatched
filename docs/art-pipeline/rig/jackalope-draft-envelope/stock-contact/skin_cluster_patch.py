"""Rewrite only selected FBX 7400 skin arrays, retaining every other raw property."""
from dataclasses import dataclass
from pathlib import Path
import struct
import zlib

import numpy as np

HEADER = struct.Struct("<IIIB")
ZERO = b"\0" * HEADER.size


@dataclass
class Element:
    name: bytes
    count: int
    raw: bytes
    children: list
    sentinel: bool

    def find(self, name):
        return next(c for c in self.children if c.name == name)

    def unpack(self):
        """Only used for the plain scalar props on link and model/cluster nodes."""
        raw, cursor, values = self.raw, 0, []
        for i in range(self.count):
            key = raw[cursor:cursor+1]
            cursor += 1
            if key in (b"S",b"R"):
                length, = struct.unpack_from("<I",raw,cursor)
                cursor += 4
                values.append(raw[cursor:cursor+length])
                cursor += length
            elif key in (b"L", b"I"):
                fmt = "<q" if key == b"L" else "<i"
                values.extend(struct.unpack_from(fmt,raw,cursor))
                cursor += struct.calcsize(fmt)
            else:
                raise ValueError((self.name,i,key))
        return values

    def append_to(self, out):
        start = len(out)
        out.extend(ZERO)
        out.extend(self.name)
        out.extend(self.raw)
        for child in self.children:
            child.append_to(out)
        if self.sentinel:
            out.extend(ZERO)
        HEADER.pack_into(out,start,len(out),self.count,len(self.raw),len(self.name))


def load(path):
    source=path.read_bytes()
    assert struct.unpack_from("<I",source,23)[0]==7400
    def read(position):
        end,count,length,name_len=HEADER.unpack_from(source,position)
        start=position+HEADER.size
        node=Element(source[start:start+name_len],count,source[start+name_len:start+name_len+length],[],False)
        pos=start+name_len+length
        while pos<end and source[pos:pos+HEADER.size]!=ZERO:
            child,pos=read(pos)
            node.children.append(child)
        if pos<end:
            assert pos+HEADER.size==end and source[pos:end]==ZERO
            node.sentinel=True
        assert end>position
        return node,end
    pos=27
    root=Element(b"",0,b"",[],True)
    while source[pos:pos+HEADER.size]!=ZERO:
        child,pos=read(pos)
        root.children.append(child)
    trailing=source[pos+HEADER.size:]
    return source[:27],root,trailing


def serialize(start, root, end):
    out=bytearray(start)
    for child in root.children:
        child.append_to(out)
    out.extend(ZERO)
    # Keep Blender FBX 7400's footer marker, content, and version alignment.
    # The skin arrays can change the position of the footer and therefore its padding length.
    old_padding = len(end) - 20 - 140
    assert 1 <= old_padding <= 16 and end[20:20+old_padding] == b"\0" * old_padding
    assert struct.unpack_from("<I",end,20+old_padding)[0] == 7400
    out.extend(end[:20])
    out.extend(b"\0" * (16-len(out)%16))
    out.extend(end[20+old_padding:])
    return out


def skin_clusters(root, geo_name):
    objects=root.find(b"Objects").children
    by_id={n.unpack()[0]:n for n in objects if n.name in (b"Geometry",b"Model",b"Deformer")}
    links={}
    for obj in root.find(b"Connections").children:
        kind,a,b,*_ = obj.unpack()
        if kind==b"OO":
            links.setdefault(b,[]).append(a)
    model=next(uid for uid,n in by_id.items() if n.name==b"Model" and n.unpack()[1].startswith(geo_name+b"\0"))
    mesh,=[uid for uid in links[model] if uid in by_id and by_id[uid].name==b"Geometry"]
    skin,= [n for uid in links[mesh] if (n:=by_id.get(uid)) is not None and n.name==b"Deformer" and n.unpack()[2]==b"Skin"]
    clusters={}
    for uid in links[skin.unpack()[0]]:
        n=by_id[uid]
        assert n.name==b"Deformer" and n.unpack()[2]==b"Cluster"
        bone,=[by_id[i] for i in links[uid] if by_id[i].name==b"Model"]
        name=bone.unpack()[1].split(b"\0",1)[0].decode()
        clusters[name]=n
    return clusters


def get_array(node, key, dtype):
    array=node.find(key)
    length,encoding,size=struct.unpack_from("<III",array.raw,1)
    assert len(array.raw)==size+13
    data=array.raw[13:]
    if encoding==1:
        data=zlib.decompress(data)
    else:
        assert encoding==0
    values=np.frombuffer(data,dtype=dtype)
    assert len(values)==length
    return array,values


def set_array(node, new_values):
    values=new_values.tobytes()
    encoded=zlib.compress(values,1)
    node.raw=node.raw[:1]+struct.pack("<III",len(new_values),1,len(encoded))+encoded


def rewrite(src, out, changed, names, original, replacement, *, geo_name=b"JackalopeBody"):
    start,root,end=load(src)
    assert serialize(start,root,end)==src.read_bytes(), "unmodified structural roundtrip must be bit-identical"
    clusters=skin_clusters(root,geo_name)
    for n,name in enumerate(names):
        cluster=clusters[name]
        idx,ids=get_array(cluster,b"Indexes","<i4")
        weights,old=get_array(cluster,b"Weights","<f8")
        check=np.zeros(len(original),np.float64)
        check[ids]=old
        assert np.allclose(check,original[:,n],rtol=0,atol=7e-8), name
        is_changed=np.isin(ids,changed)
        # Preserve bytestream values for unaffected control points, even in the updated arrays.
        all_ids=np.hstack([ids[~is_changed],changed[replacement[:,n]>0]]).astype("<i4")
        all_weights=np.hstack([old[~is_changed],replacement[replacement[:,n]>0,n]]).astype("<f8")
        order=np.argsort(all_ids)
        set_array(idx,all_ids[order])
        set_array(weights,all_weights[order])
    out.write_bytes(serialize(start,root,end))
    _,clean,_=load(src)
    edited_start,candidate,edited_end=load(out)
    assert serialize(edited_start,candidate,edited_end)==out.read_bytes()
    changed_nodes=[]
    def diff(left,right,key=()):
        assert left.name==right.name and left.count==right.count and left.sentinel==right.sentinel
        assert len(left.children)==len(right.children)
        if left.raw!=right.raw:
            changed_nodes.append(key)
        for i,(a,b) in enumerate(zip(left.children,right.children)):
            diff(a,b,key+((i,a.name),))
    diff(clean,candidate)
    assert len(changed_nodes)==2*len(names)
    assert all(p[-2][1]==b"Deformer" and p[-1][1] in (b"Indexes",b"Weights") for p in changed_nodes)
    return [[str(i)+"/"+n.decode() for i,n in p] for p in changed_nodes]
