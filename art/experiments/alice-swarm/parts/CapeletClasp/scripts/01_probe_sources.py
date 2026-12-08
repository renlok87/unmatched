"""Step 1: Probe mannequin_canonical.blend, tripo_part_5 (capelet), alice_ornament_clasp.glb,
and alice_ornament_vial_key.glb — inspect exact bounds, orientations, embedded textures,
materials, and reference placement (including tripo_part_22 clasp & tripo_part_7 sleeves).
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

REPO_ROOT = Path(r"c:\Users\ren\WebstormProjects\unmached\unmached")
HERO_DIR = REPO_ROOT / "art" / "experiments" / "alice-swarm"
CONTRACT_DIR = HERO_DIR / "contract"
TRIPO_DIR = HERO_DIR / "tripo_v4"
WORK_DIR = HERO_DIR / "parts" / "CapeletClasp" / "work"
WORK_DIR.mkdir(parents=True, exist_ok=True)


def bbox_world(obj):
    pts = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return mn, mx


def inspect_materials(obj):
    out = []
    for m in obj.data.materials:
        if not m:
            continue
        info = {"name": m.name, "images": []}
        if m.use_nodes and m.node_tree:
            for n in m.node_tree.nodes:
                if n.type == "TEX_IMAGE" and n.image:
                    im = n.image
                    info["images"].append({
                        "node": n.name,
                        "image": im.name,
                        "size": [im.size[0], im.size[1]],
                        "colorspace": im.colorspace_settings.name,
                        "packed": im.packed_file is not None,
                    })
        out.append(info)
    return out


def probe_mannequin():
    bpy.ops.wm.open_mainfile(filepath=str(CONTRACT_DIR / "mannequin_canonical.blend"))
    res = {"objects": [], "clearance_shells": [], "bones": []}
    for o in bpy.data.objects:
        if o.type == "MESH":
            mn, mx = bbox_world(o)
            res["objects"].append({
                "name": o.name,
                "collection": [c.name for c in o.users_collection],
                "verts": len(o.data.vertices),
                "polys": len(o.data.polygons),
                "min": [round(x, 4) for x in mn],
                "max": [round(x, 4) for x in mx],
            })
        elif o.type == "ARMATURE":
            res["armature"] = o.name
            res["bones"] = [b.name for b in o.data.bones]

    # Sample Mannequin_Body torso/shoulder cross-section at key Z heights
    body = bpy.data.objects.get("Mannequin_Body")
    if body:
        mw = body.matrix_world
        verts = [mw @ v.co for v in body.data.vertices]
        slices = {}
        for z_cm in (110, 115, 120, 125, 130, 135, 140, 142, 145):
            z = z_cm / 100.0
            band = [v for v in verts if abs(v.z - z) < 0.015]
            if band:
                slices[f"z_{z_cm}cm"] = {
                    "x_min": round(min(v.x for v in band), 4),
                    "x_max": round(max(v.x for v in band), 4),
                    "y_min_front": round(min(v.y for v in band), 4),
                    "y_max_back": round(max(v.y for v in band), 4),
                }
        res["body_slices"] = slices

    # Also check Layer_2_Armor slices
    l2 = bpy.data.objects.get("Layer_2_Armor")
    if l2:
        mw = l2.matrix_world
        verts = [mw @ v.co for v in l2.data.vertices]
        slices = {}
        for z_cm in (115, 120, 125, 130, 135, 140, 142, 145):
            z = z_cm / 100.0
            band = [v for v in verts if abs(v.z - z) < 0.015]
            if band:
                slices[f"z_{z_cm}cm"] = {
                    "x_min": round(min(v.x for v in band), 4),
                    "x_max": round(max(v.x for v in band), 4),
                    "y_min_front": round(min(v.y for v in band), 4),
                    "y_max_back": round(max(v.y for v in band), 4),
                }
        res["layer2_slices"] = slices
    return res


def probe_statue_capelet():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(TRIPO_DIR / "alice_statue_parts.glb"))
    res = {}
    for pname in ("tripo_part_5", "tripo_part_7", "tripo_part_18", "tripo_part_22", "tripo_part_12"):
        o = bpy.data.objects.get(pname)
        if not o:
            continue
        mw = o.matrix_world.copy()
        mn, mx = bbox_world(o)
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bm.edges.ensure_lookup_table()
        open_edges = sum(1 for e in bm.edges if len(e.link_faces) == 1)
        nm_edges = sum(1 for e in bm.edges if len(e.link_faces) > 2)
        bm.free()

        # Also compute aligned coords using cx=0.0575, cy=0.015, sole_z=0.0916, scale=1.872193
        cx, cy, sole_z, sc = 0.0575, 0.015, 0.0916, 1.872193
        amn = Vector(((mn.x - cx) * sc, (mn.y - cy) * sc, (mn.z - sole_z) * sc))
        amx = Vector(((mx.x - cx) * sc, (mx.y - cy) * sc, (mx.z - sole_z) * sc))
        res[pname] = {
            "verts": len(o.data.vertices),
            "polys": len(o.data.polygons),
            "open_edges": open_edges,
            "nm_edges": nm_edges,
            "raw_min": [round(x, 4) for x in mn],
            "raw_max": [round(x, 4) for x in mx],
            "aligned_min": [round(x, 4) for x in amn],
            "aligned_max": [round(x, 4) for x in amx],
            "uv_layers": [u.name for u in o.data.uv_layers],
            "materials": inspect_materials(o),
        }
    return res


def probe_isolated_glb(fname):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(TRIPO_DIR / fname))
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    out = []
    for o in meshes:
        mw = o.matrix_world.copy()
        mn, mx = bbox_world(o)
        sz = mx - mn
        # Sample vertex distribution along Z (10 bins) to see shape & front/back asymmetry
        verts = [mw @ v.co for v in o.data.vertices]
        z_bins = {}
        for b in range(5):
            z0 = mn.z + sz.z * (b / 5.0)
            z1 = mn.z + sz.z * ((b + 1) / 5.0)
            sub = [v for v in verts if z0 <= v.z <= z1]
            if sub:
                z_bins[f"z_{b*20}_{(b+1)*20}pct"] = {
                    "count": len(sub),
                    "x": [round(min(v.x for v in sub), 4), round(max(v.x for v in sub), 4)],
                    "y": [round(min(v.y for v in sub), 4), round(max(v.y for v in sub), 4)],
                }
        # Check vertex density at top 10% (belt loop / crown / pins)
        top10 = [v for v in verts if v.z >= mn.z + 0.90 * sz.z]
        top_info = None
        if top10:
            top_info = {
                "count": len(top10),
                "mean_xyz": [round(sum(v.x for v in top10)/len(top10), 4),
                             round(sum(v.y for v in top10)/len(top10), 4),
                             round(sum(v.z for v in top10)/len(top10), 4)],
                "x": [round(min(v.x for v in top10), 4), round(max(v.x for v in top10), 4)],
                "y": [round(min(v.y for v in top10), 4), round(max(v.y for v in top10), 4)],
            }
        # Check which Y side has more surface detail / protrudes more
        y_neg_count = sum(1 for v in verts if v.y < (mn.y + mx.y) * 0.5)
        y_pos_count = len(verts) - y_neg_count
        out.append({
            "name": o.name,
            "verts": len(o.data.vertices),
            "polys": len(o.data.polygons),
            "min": [round(x, 4) for x in mn],
            "max": [round(x, 4) for x in mx],
            "size": [round(x, 4) for x in sz],
            "y_neg_verts": y_neg_count,
            "y_pos_verts": y_pos_count,
            "top10pct": top_info,
            "z_bins": z_bins,
            "uv_layers": [u.name for u in o.data.uv_layers],
            "materials": inspect_materials(o),
        })
    return out


def main():
    report = {
        "mannequin": probe_mannequin(),
        "statue_capelet": probe_statue_capelet(),
        "ornament_clasp": probe_isolated_glb("alice_ornament_clasp.glb"),
        "ornament_vial_key": probe_isolated_glb("alice_ornament_vial_key.glb"),
    }
    out_path = WORK_DIR / "probe_report.json"
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"[PROBE_OK] Wrote {out_path}", flush=True)


if __name__ == "__main__":
    main()
