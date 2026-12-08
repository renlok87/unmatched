"""Quick check of alice_statue_raw.glb texture resolution + exact front/back facing of
ornament_clasp and ornament_vial_key + capelet tripo_part_5 alignment & boundary topology.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

REPO_ROOT = Path(r"c:\Users\ren\WebstormProjects\unmached\unmached")
SWARM_ROOT = REPO_ROOT / "tools" / "art" / "modular-swarm"
if str(SWARM_ROOT) not in sys.path:
    sys.path.insert(0, str(SWARM_ROOT))
from core.env_bootstrap import bootstrap
bootstrap()
TRIPO_DIR = REPO_ROOT / "art" / "experiments" / "alice-swarm" / "tripo_v4"
WORK_DIR = REPO_ROOT / "art" / "experiments" / "alice-swarm" / "parts" / "CapeletClasp" / "work"


def check_raw_statue():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(TRIPO_DIR / "alice_statue_raw.glb"))
    out = []
    for o in bpy.data.objects:
        if o.type != "MESH":
            continue
        pts = [o.matrix_world @ Vector(c) for c in o.bound_box]
        mn = [round(min(p[i] for p in pts), 4) for i in range(3)]
        mx = [round(max(p[i] for p in pts), 4) for i in range(3)]
        imgs = []
        for m in o.data.materials:
            if m and m.node_tree:
                for n in m.node_tree.nodes:
                    if n.type == "TEX_IMAGE" and n.image:
                        imgs.append({"name": n.image.name, "size": list(n.image.size)})
        out.append({"name": o.name, "polys": len(o.data.polygons), "min": mn, "max": mx, "images": imgs})
    return out


def check_facing_preview():
    # Render quick cheap workbench/cycles thumbnails of clasp (-Y vs +Y) and vial_key (-Y vs +Y)
    # Wait: even simpler and faster without GPU — sample basecolor pixels on front (-Y) vs back (+Y) vertices!
    # For clasp: watch dial is bright ivory near (x=0, z=0.5) on the FRONT side!
    # For vial_key: cork/vial is on -X (left in front view) and key is on +X (right in front view) when looking from FRONT!
    info = {}
    for key, fname in (("clasp", "alice_ornament_clasp.glb"), ("vial_key", "alice_ornament_vial_key.glb")):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.gltf(filepath=str(TRIPO_DIR / fname))
        o = next(x for x in bpy.data.objects if x.type == "MESH")
        mw = o.matrix_world.copy()
        # Sample faces near center (|x|<0.15, 0.35<z<0.65) and check face normal Y vs UV basecolor brightness!
        im = None
        for m in o.data.materials:
            if m and m.node_tree:
                for n in m.node_tree.nodes:
                    if n.type == "TEX_IMAGE" and n.image and "basecolor" in n.image.name.lower():
                        im = n.image
                        break
        import numpy as np
        w, h = im.size[0], im.size[1]
        # Downsample check via PIL from packed buffer
        from PIL import Image
        import io
        pil_im = Image.open(io.BytesIO(im.packed_file.data)).convert("RGB")
        arr = np.asarray(pil_im, dtype=np.float32) / 255.0
        ih, iw = arr.shape[:2]

        uv_layer = o.data.uv_layers.active.data
        neg_y_rgb = []
        pos_y_rgb = []
        neg_x_rgb = []
        pos_x_rgb = []
        n_polys = len(o.data.polygons)
        step = max(1, n_polys // 20000)
        for idx in range(0, n_polys, step):
            p = o.data.polygons[idx]
            c = mw @ p.center
            n = (mw.to_3x3() @ p.normal).normalized()
            uv = uv_layer[p.loop_start].uv
            px = min(iw - 1, max(0, int(uv.x * iw)))
            py = min(ih - 1, max(0, int((1.0 - uv.y) * ih)))
            col = arr[py, px]
            if abs(c.x) < 0.15 and 0.35 < c.z < 0.70:
                if n.y < -0.5:
                    neg_y_rgb.append(col)
                elif n.y > 0.5:
                    pos_y_rgb.append(col)
            if c.x < -0.10:
                neg_x_rgb.append(col)
            elif c.x > 0.10:
                pos_x_rgb.append(col)

        info[key] = {
            "center_ny_neg_mean_rgb": [round(float(x), 3) for x in np.mean(neg_y_rgb, axis=0)] if neg_y_rgb else None,
            "center_ny_pos_mean_rgb": [round(float(x), 3) for x in np.mean(pos_y_rgb, axis=0)] if pos_y_rgb else None,
            "neg_x_mean_rgb": [round(float(x), 3) for x in np.mean(neg_x_rgb, axis=0)] if neg_x_rgb else None,
            "pos_x_mean_rgb": [round(float(x), 3) for x in np.mean(pos_x_rgb, axis=0)] if pos_x_rgb else None,
        }
    return info


def main():
    res = {
        "statue_raw": check_raw_statue(),
        "facing_rgb": check_facing_preview(),
    }
    p = WORK_DIR / "probe_raw_and_facing.json"
    p.write_text(json.dumps(res, indent=2), encoding="utf-8")
    print(json.dumps(res, indent=2), flush=True)


if __name__ == "__main__":
    main()
