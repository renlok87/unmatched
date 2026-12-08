"""Inspect tripo_part_5 geometry (connected components, outer vs inner normals, boundary loops,
hair overlap with tripo_part_2) and unpack its basecolor + check alice_statue_raw capelet pixels.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector

REPO_ROOT = Path(r"c:\Users\ren\WebstormProjects\unmached\unmached")
SWARM_ROOT = REPO_ROOT / "tools" / "art" / "modular-swarm"
if str(SWARM_ROOT) not in sys.path:
    sys.path.insert(0, str(SWARM_ROOT))
from core.env_bootstrap import bootstrap
bootstrap()
from PIL import Image

TRIPO_DIR = REPO_ROOT / "art" / "experiments" / "alice-swarm" / "tripo_v4"
WORK_DIR = REPO_ROOT / "art" / "experiments" / "alice-swarm" / "parts" / "CapeletClasp" / "work"
WORK_DIR.mkdir(parents=True, exist_ok=True)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(TRIPO_DIR / "alice_statue_parts.glb"))
    cape = bpy.data.objects["tripo_part_5"]
    clasp_ref = bpy.data.objects["tripo_part_22"]
    mw = cape.matrix_world.copy()

    # Unpack capelet basecolor to inspect visually
    for m in cape.data.materials:
        if m and m.node_tree:
            for n in m.node_tree.nodes:
                if n.type == "TEX_IMAGE" and n.image and "basecolor" in n.image.name.lower():
                    p = WORK_DIR / "tripo_part_5_raw_bc.png"
                    n.image.filepath_raw = str(p)
                    n.image.file_format = "PNG"
                    n.image.save()
                    print(f"Saved {p}", flush=True)

    # Analyze connected components & face orientations relative to torso center (cx=0.0575, cy=0.015, z=0.72)
    bm = bmesh.new()
    bm.from_mesh(cape.data)
    bm.transform(mw)
    bm.normal_update()

    # Connected components
    visited = set()
    comps = []
    for f in bm.faces:
        if f in visited:
            continue
        c = []
        st = [f]
        visited.add(f)
        while st:
            cur = st.pop()
            c.append(cur)
            for e in cur.edges:
                for nf in e.link_faces:
                    if nf not in visited:
                        visited.add(nf)
                        st.append(nf)
        comps.append(len(c))
    comps.sort(reverse=True)

    # Check outward vs inward dot product from torso axis (0.0575, 0.015, f.center.z)
    outward = 0
    inward = 0
    axis_x, axis_y = 0.0575, 0.015
    for f in bm.faces:
        c = f.calc_center_median()
        radial = Vector((c.x - axis_x, c.y - axis_y, 0.0))
        if radial.length > 1e-4:
            radial.normalize()
        # Also include upward bias near top shoulders
        up_vec = Vector((radial.x * 0.85, radial.y * 0.85, 0.52)).normalized()
        if f.normal.dot(up_vec) >= 0.0:
            outward += 1
        else:
            inward += 1

    # Check open boundary loops count & sizes
    open_edges = [e for e in bm.edges if len(e.link_faces) == 1]

    # Sample aligned clasp reference (tripo_part_22) center & bounds
    cx, cy, sole_z, sc = 0.0575, 0.015, 0.0916, 1.872193
    cmw = clasp_ref.matrix_world.copy()
    cpts = [cmw @ Vector(b) for b in clasp_ref.bound_box]
    c_aln = [Vector(((p.x - cx)*sc, (p.y - cy)*sc, (p.z - sole_z)*sc)) for p in cpts]
    cmin = [round(min(p[i] for p in c_aln), 4) for i in range(3)]
    cmax = [round(max(p[i] for p in c_aln), 4) for i in range(3)]

    info = {
        "total_faces": len(bm.faces),
        "components_top10": comps[:10],
        "num_components": len(comps),
        "outward_faces": outward,
        "inward_faces": inward,
        "open_edges": len(open_edges),
        "clasp_ref_aligned_min": cmin,
        "clasp_ref_aligned_max": cmax,
        "clasp_ref_aligned_center": [round((cmin[i]+cmax[i])*0.5, 4) for i in range(3)],
        "clasp_ref_aligned_size": [round(cmax[i]-cmin[i], 4) for i in range(3)],
    }
    bm.free()
    (WORK_DIR / "capelet_topo_probe.json").write_text(json.dumps(info, indent=2), encoding="utf-8")
    print(json.dumps(info, indent=2), flush=True)


if __name__ == "__main__":
    main()
