"""Seal any remaining non-manifold (>2 face) edges and open boundary holes cleanly in-place
on SM_Alice_VialKey (preserving exact UVs, materials, and baked 4K textures!) and audit full stats.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np

REPO_ROOT = Path(r"c:\Users\ren\WebstormProjects\unmached\unmached")
SWARM_ROOT = REPO_ROOT / "tools" / "art" / "modular-swarm"
if str(SWARM_ROOT) not in sys.path:
    sys.path.insert(0, str(SWARM_ROOT))
from core.env_bootstrap import bootstrap
bootstrap()
from core.validate_module import _compute_uv_metrics

PART_DIR = REPO_ROOT / "art" / "experiments" / "alice-swarm" / "parts" / "VialKey"
BLEND_PATH = PART_DIR / "export" / "VialKey.blend"


def main():
    bpy.ops.wm.open_mainfile(filepath=str(BLEND_PATH))
    obj = bpy.data.objects["SM_Alice_VialKey"]

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    for _ in range(15):
        nm_e = [e for e in bm.edges if len(e.link_faces) > 2]
        if not nm_e:
            break
        kill = set()
        for e in nm_e:
            lfs = sorted(e.link_faces, key=lambda f: f.calc_area())
            for extra in lfs[:-2]:
                kill.add(extra)
        if kill:
            bmesh.ops.delete(bm, geom=list(kill), context="FACES")

    # Fill open holes cleanly without reintroducing >2-face edges
    for _ in range(6):
        open_e = [e for e in bm.edges if len(e.link_faces) == 1]
        if not open_e:
            break
        # Try filling small/medium boundary loops cleanly
        bmesh.ops.holes_fill(bm, edges=open_e, sides=32)
        nm_e = [e for e in bm.edges if len(e.link_faces) > 2]
        if nm_e:
            # Undo any multi-face edges immediately
            kill = {sorted(e.link_faces, key=lambda f: f.calc_area())[0] for e in nm_e}
            bmesh.ops.delete(bm, geom=list(kill), context="FACES")
            break

    # Triangulate any N-gons first, then enforce strict 0 non-manifold (>2 face) edges!
    ngons = [f for f in bm.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons)

    for _ in range(15):
        nm_e = [e for e in bm.edges if len(e.link_faces) > 2]
        if not nm_e:
            break
        kill = set()
        for e in nm_e:
            lfs = sorted(e.link_faces, key=lambda f: f.calc_area())
            for ex in lfs[:-2]:
                kill.add(ex)
        if kill:
            bmesh.ops.delete(bm, geom=list(kill), context="FACES")

    loose_e = [e for e in bm.edges if len(e.link_faces) == 0]
    if loose_e:
        bmesh.ops.delete(bm, geom=loose_e, context="EDGES")
    loose_v = [v for v in bm.verts if len(v.link_faces) == 0]
    if loose_v:
        bmesh.ops.delete(bm, geom=loose_v, context="VERTS")

    bm.normal_update()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    for p in obj.data.polygons:
        p.use_smooth = True

    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_PATH))

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    n_polys = len(bm.faces)
    n_tris = sum(max(1, len(f.verts) - 2) for f in bm.faces)
    n_quads = sum(1 for f in bm.faces if len(f.verts) == 4)
    n_ngons = sum(1 for f in bm.faces if len(f.verts) > 4)
    n_nm = sum(1 for e in bm.edges if len(e.link_faces) > 2)
    n_open = sum(1 for e in bm.edges if len(e.link_faces) == 1)
    n_degen = sum(1 for f in bm.faces if f.calc_area() < 1e-10)
    bm.free()

    uv_m = _compute_uv_metrics(obj, tex_res=4096)
    stats = json.loads((PART_DIR / "vialkey_stats.json").read_text(encoding="utf-8"))
    stats.update({
        "polys": n_polys,
        "tris": n_tris,
        "quad_ratio": round(n_quads / max(1, n_polys), 4),
        "ngons": n_ngons,
        "non_manifold_edges": n_nm,
        "open_edges": n_open,
        "degenerate_faces": n_degen,
        "uv_metrics_4k": uv_m,
    })
    (PART_DIR / "vialkey_stats.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")
    print(f"=== [VialKey Clean Audit] tris={n_tris} ngons={n_ngons} nm={n_nm} open={n_open} degen={n_degen} uv={uv_m} ===", flush=True)


if __name__ == "__main__":
    main()
