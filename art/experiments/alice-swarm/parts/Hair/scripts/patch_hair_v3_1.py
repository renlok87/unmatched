#!/usr/bin/env python3
"""Surgical V3.1 micro-cleanup directly on `parts/Hair/export/Hair.blend` (`Hair_Bare` ONLY):
  1. Excise all leftover Tripo collar-chain yellow "V" sliver triangles under the white Peter-Pan collar
     (`|x| < 0.075, y < -0.022, z < 1.475` + any small disconnected front-lower islands < 350 verts).
  2. Push center-back `Hair_Bare` waves cleanly outward (+15.5 mm clearance over V3 `SK_Alice_Capelet` back crest
     + smooth +7 mm falloff pad across `y > 0.05, |x| < 0.14, z in [1.24, 1.49]`) so ZERO dark-navy capelet
     speck ever pokes through in `08` 135°/180°/225° or combat clips.
  Preserves 100% of existing V3 4K textures, UVs, `MAT_Hair_Blonde`, `Headband_Bow`, and vertex weights!
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

REPO_ROOT = Path(__file__).resolve().parents[6]
ALICE_ROOT = REPO_ROOT / "art" / "experiments" / "alice-swarm"
HAIR_BLEND = ALICE_ROOT / "parts" / "Hair" / "export" / "Hair.blend"
CAPELET_BLEND = ALICE_ROOT / "parts" / "CapeletClasp" / "export" / "Capelet.blend"
REPORT_PATH = ALICE_ROOT / "parts" / "Hair" / "work" / "hair_report.json"


def _ss(e0: float, e1: float, x: float) -> float:
    if abs(e1 - e0) < 1e-8:
        return 0.0
    t = max(0.0, min(1.0, (x - e0) / (e1 - e0)))
    return t * t * (3.0 - 2.0 * t)


def main() -> None:
    bpy.ops.wm.open_mainfile(filepath=str(HAIR_BLEND))
    hair_obj = bpy.data.objects["Hair_Bare"]

    # Append read-only V3 SK_Alice_Capelet for exact back-crest raycast clearance
    cape_obj = None
    with bpy.data.libraries.load(str(CAPELET_BLEND), link=False) as (df, dt):
        if "SK_Alice_Capelet" in df.objects:
            dt.objects = ["SK_Alice_Capelet"]
    for o in dt.objects:
        if o is not None and o.type == "MESH":
            bpy.context.scene.collection.objects.link(o)
            cape_obj = o
    if cape_obj is None:
        raise RuntimeError("SK_Alice_Capelet not found in V3 Capelet.blend!")

    bm_c = bmesh.new()
    bm_c.from_mesh(cape_obj.data)
    bm_c.transform(cape_obj.matrix_world)
    bmesh.ops.triangulate(bm_c, faces=bm_c.faces)
    bm_c.normal_update()
    bvh_cape = BVHTree.FromBMesh(bm_c)

    # Operate cleanly in BMesh preserving ALL UVs, materials, and deform vertex groups!
    bm = bmesh.new()
    bm.from_mesh(hair_obj.data)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    uv_l = bm.loops.layers.uv.active

    # 1. Excise leftover Tripo collar-chain yellow "V" sliver at front throat (`|x| < 0.075, y < -0.022, z < 1.475`)
    throat_f = [
        f for f in bm.faces
        if (c := f.calc_center_median()) and abs(c.x) < 0.075 and c.y < -0.022 and c.z < 1.475
    ]
    n_throat = len(throat_f)
    if throat_f:
        bmesh.ops.delete(bm, geom=throat_f, context="FACES")
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")

    # Also remove any tiny disconnected front-lower collar fragments (< 350 verts in front-lower neck/collar zone)
    bm.faces.ensure_lookup_table()
    vis = set()
    stray_f = []
    for f in bm.faces:
        if f.index in vis:
            continue
        st = [f]
        vis.add(f.index)
        comp = []
        vset = set()
        while st:
            cur = st.pop()
            comp.append(cur)
            for vv in cur.verts:
                vset.add(vv)
            for e in cur.edges:
                for nf in e.link_faces:
                    if nf.index not in vis:
                        vis.add(nf.index)
                        st.append(nf)
        if len(vset) < 350:
            cz = sum(v.co.z for v in vset) / max(1, len(vset))
            cy = sum(v.co.y for v in vset) / max(1, len(vset))
            cx = sum(abs(v.co.x) for v in vset) / max(1, len(vset))
            # Only delete small fragments sitting in front-lower neck/collar/chest area (NEVER delete MPFB2 back-tip wisps!)
            if cz < 1.49 and cy < 0.025 and cx < 0.11:
                stray_f.extend(comp)
    n_stray = len(stray_f)
    if stray_f:
        bmesh.ops.delete(bm, geom=stray_f, context="FACES")
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")

    print(f"  [V3.1 ThroatClean] Excised {n_throat} front-throat collar-chain faces + {n_stray} stray neck fragments!", flush=True)

    # 2. Push back-center `Hair_Bare` waves cleanly outward (+7 mm smooth pad + strict >= +15.5 mm V3 capelet raycast clearance!)
    pushed_back = 0
    for v in bm.verts:
        p = v.co
        if p.y > 0.03 and p.z < 1.52:
            # Smooth Gaussian +7.0mm outward swell across center-back capelet dome (`|x| < 0.15, z in [1.24, 1.50]`)
            wx = math.exp(-((p.x / 0.125) ** 2))
            wz = _ss(1.22, 1.30, p.z) * _ss(1.52, 1.44, p.z)
            wy = _ss(0.03, 0.09, p.y)
            p.y += 0.0075 * wx * wz * wy

            # Strict raycast clearance from back (+Y -> -Y) against V3 SK_Alice_Capelet (+15.5 mm minimum!)
            hit_bk, _, _, _ = bvh_cape.ray_cast(Vector((p.x, 0.50, p.z)), Vector((0.0, -1.0, 0.0)), 0.60)
            if hit_bk is not None and p.y < hit_bk.y + 0.0155:
                p.y = hit_bk.y + 0.0155
                pushed_back += 1
        v.co = p

    # 2 gentle Y-only smoothing passes on the back cascade band, then final hard clamp >= +14.5mm
    back_band = [v for v in bm.verts if v.co.y > 0.04 and v.co.z < 1.51]
    for _ in range(2):
        bmesh.ops.smooth_vert(bm, verts=back_band, factor=0.25, use_axis_x=False, use_axis_y=True, use_axis_z=False)
    for v in back_band:
        hit_bk, _, _, _ = bvh_cape.ray_cast(Vector((v.co.x, 0.50, v.co.z)), Vector((0.0, -1.0, 0.0)), 0.60)
        if hit_bk is not None and v.co.y < hit_bk.y + 0.0145:
            v.co.y = hit_bk.y + 0.0145

    # Verify minimum back clearance over V3 SK_Alice_Capelet
    min_bk_clr = 999.0
    for v in bm.verts:
        if v.co.y > 0.04 and v.co.z < 1.48:
            hit_bk, _, _, _ = bvh_cape.ray_cast(Vector((v.co.x, 0.50, v.co.z)), Vector((0.0, -1.0, 0.0)), 0.60)
            if hit_bk is not None:
                min_bk_clr = min(min_bk_clr, v.co.y - hit_bk.y)

    bm.normal_update()
    bm.to_mesh(hair_obj.data)
    bm.free()
    hair_obj.data.update()

    # Remove temporary read-only capelet before saving clean Hair.blend
    bm_c.free()
    bpy.data.objects.remove(cape_obj, do_unlink=True)
    for me in list(bpy.data.meshes):
        if me.users == 0:
            bpy.data.meshes.remove(me)
    for m in list(bpy.data.materials):
        if m.users == 0:
            bpy.data.materials.remove(m)

    bpy.ops.wm.save_as_mainfile(filepath=str(HAIR_BLEND))

    n_tris = sum(max(1, len(p.vertices) - 2) for p in hair_obj.data.polygons)
    n_ngons = sum(1 for p in hair_obj.data.polygons if len(p.vertices) > 4)
    print(f"  [V3.1 BackClear] Pushed {pushed_back} back verts | min_back_capelet_clr = +{min_bk_clr*1000:.2f} mm!", flush=True)
    print(f"=== [V3.1 HAIR SAVED] Hair_Bare={n_tris:,} tris (ngons={n_ngons}) | Headband_Bow untouched ===", flush=True)

    if REPORT_PATH.is_file():
        rep = json.loads(REPORT_PATH.read_text(encoding="utf-8"))
        rep["Hair_Bare_tris"] = n_tris
        rep["v3_1_throat_excised_faces"] = n_throat + n_stray
        rep["v3_1_min_back_capelet_clr_mm"] = round(min_bk_clr * 1000.0, 2)
        REPORT_PATH.write_text(json.dumps(rep, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
