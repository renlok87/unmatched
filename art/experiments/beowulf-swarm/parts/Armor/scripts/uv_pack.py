"""Uniform-texel-density UVMap packer for the Armor worker.

UVTile (metres, per part) -> UVMap: islands found by UV connectivity per material, scaled by one global
factor s (UV units per metre), shelf-packed into each material's own 0-1 square (materials overlap, as usual
for multi-material meshes). The buckle keeps its own baked layout. UVMap becomes the first UV channel.
"""
from __future__ import annotations

from typing import Dict, List, Tuple

import bmesh
import bpy


def _islands(bm, uvl, faces):
    fset = set(faces)
    parent = {f: f for f in faces}

    def find(x):
        while parent[x] is not x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for f in faces:
        for l in f.loops:
            e = l.edge
            for l2 in e.link_loops:
                g = l2.face
                if g is f or g not in fset:
                    continue
                # matching uvs on both edge verts?
                a1, b1 = l[uvl].uv, l.link_loop_next[uvl].uv
                # l2 runs opposite direction typically
                if l2.vert is l.vert:
                    a2, b2 = l2[uvl].uv, l2.link_loop_next[uvl].uv
                else:
                    a2, b2 = l2.link_loop_next[uvl].uv, l2[uvl].uv
                if (a1 - a2).length < 1e-6 and (b1 - b2).length < 1e-6:
                    ra, rb = find(f), find(g)
                    if ra is not rb:
                        parent[ra] = rb
    groups: Dict = {}
    for f in faces:
        groups.setdefault(find(f), []).append(f)
    return list(groups.values())


def _shelf(sizes: List[Tuple[float, float]], margin: float):
    order = sorted(range(len(sizes)), key=lambda i: -sizes[i][1])
    pos = [None] * len(sizes)
    x = y = shelf_h = 0.0
    for i in order:
        w, h = sizes[i]
        if w > 1.0 - 2 * margin:
            return None
        if x + w + margin > 1.0:
            x = 0.0
            y += shelf_h + margin
            shelf_h = 0.0
        pos[i] = (x + margin, y + margin)
        x += w + margin
        shelf_h = max(shelf_h, h)
    if y + shelf_h + 2 * margin > 1.0:
        return None
    return pos


def pack_uvmap(ob, buckle_mat: int, buckle_uvs, fur_mat: int = -1, fur_uvs=None, s0: float = 0.62, margin_px: int = 10, res: int = 2048) -> float:
    me = ob.data
    buck_start, buck_uv_bake = buckle_uvs
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    uvt = bm.loops.layers.uv["UVTile"]
    uvm = bm.loops.layers.uv.new("UVMap")
    margin = margin_px / res
    by_mat: Dict[int, list] = {}
    for f in bm.faces:
        if f.material_index == buckle_mat or (fur_mat >= 0 and f.material_index == fur_mat):
            continue
        by_mat.setdefault(f.material_index, []).append(f)
    isl_by_mat = {m: _islands(bm, uvt, fs) for m, fs in by_mat.items()}
    info = {}
    for m, isls in isl_by_mat.items():
        lst = []
        for isl in isls:
            us = [l[uvt].uv.x for f in isl for l in f.loops]
            vs = [l[uvt].uv.y for f in isl for l in f.loops]
            mn = (min(us), min(vs))
            w, h = max(us) - mn[0], max(vs) - mn[1]
            rot = h > w
            lst.append((isl, mn, (h, w) if rot else (w, h), rot))
        info[m] = lst
    s = s0
    while True:
        ok = True
        placements = {}
        for m, lst in info.items():
            pos = _shelf([(w * s, h * s) for (_, _, (w, h), _) in lst], margin)
            if pos is None:
                ok = False
                break
            placements[m] = pos
        if ok:
            break
        s *= 0.96
        if s < 0.05:
            raise RuntimeError("UV packing failed")
    for m, lst in info.items():
        for (isl, mn, _, rot), (px, py) in zip(lst, placements[m]):
            for f in isl:
                for l in f.loops:
                    du, dv = l[uvt].uv.x - mn[0], l[uvt].uv.y - mn[1]
                    if rot:
                        # rotate 90deg: (u, v) -> (v_max - v, u) keeps orientation consistent
                        h_isl = max(ll[uvt].uv.y for ff in isl for ll in ff.loops) - mn[1]
                        du, dv = h_isl - dv, du
                    l[uvm].uv = (px + du * s, py + dv * s)
    # buckle: native 1:1 [0..1] baked layout directly on UVMap (UV0) for both Cycles and UE5!
    bmap = {}
    for k, uvs in enumerate(buck_uv_bake):
        f = bm.faces[buck_start + k]
        bmap[f] = uvs
    for f, uvs in bmap.items():
        d = uvs
        for l in f.loops:
            l[uvm].uv = d.get(l.vert.index, (0.5, 0.5))
    # 3D fur cards: native 1:1 [0..1] fur-tuft strip layout directly on UVMap (UV0) for Cycles & UE5 M_Mod_FurStrands!
    if fur_mat >= 0 and fur_uvs is not None:
        for f_idx, uvs_dict in fur_uvs.items():
            f = bm.faces[f_idx]
            for l in f.loops:
                l[uvm].uv = uvs_dict.get(l.vert.index, (0.5, 0.5))
    bm.to_mesh(me)
    bm.free()
    # make UVMap the first channel (UE UV0)
    old = me.uv_layers["UVTile"]
    tmp = me.uv_layers.new(name="UVTile_tmp")
    for i, d in enumerate(old.data):
        tmp.data[i].uv = d.uv
    me.uv_layers.remove(me.uv_layers["UVTile"])
    me.uv_layers["UVTile_tmp"].name = "UVTile"
    me.uv_layers.active = me.uv_layers["UVMap"]
    me.uv_layers["UVMap"].active_render = True
    return s
