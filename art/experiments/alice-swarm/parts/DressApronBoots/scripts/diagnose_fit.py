"""Fast geometry fit diagnostics for Alice DressApronBoots vs Mannequin_Body."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector

PART_DIR = Path(__file__).resolve().parents[1]
HERO_DIR = PART_DIR.parents[1]
CONTRACT = HERO_DIR / "contract"
TRIPO_GLB = HERO_DIR / "tripo_v4" / "alice_cloakless_armor_parts.glb"
ALIGN_JSON = HERO_DIR / "v4" / "v4_alignment_params.json"


def get_co(obj: bpy.types.Object) -> np.ndarray:
    co = np.empty(len(obj.data.vertices) * 3, dtype=np.float32)
    obj.data.vertices.foreach_get("co", co)
    return co.reshape(-1, 3)


def main() -> None:
    align = json.loads(ALIGN_JSON.read_text(encoding="utf-8"))["cloakless_parts"]
    scale = float(align["scale"])
    sole_z = float(align["sole_z"])
    cx, cy = float(align["center_xy"][0]), float(align["center_xy"][1])

    bpy.ops.wm.open_mainfile(filepath=str(CONTRACT / "mannequin_canonical.blend"))
    man = bpy.data.objects["Mannequin_Body"]
    l1 = bpy.data.objects["Layer_1_Undercloth"]

    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(TRIPO_GLB))
    tripo = [o for o in bpy.data.objects if o not in before and o.type == "MESH"]
    for o in tripo:
        mw = o.matrix_world.copy()
        o.parent = None
        o.matrix_world = mw
        o.select_set(True)
    bpy.context.view_layer.objects.active = tripo[0]
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    for o in tripo:
        o.select_set(False)
        co = get_co(o)
        co[:, 0] = (co[:, 0] - cx) * scale
        co[:, 1] = (co[:, 1] - cy) * scale
        co[:, 2] = (co[:, 2] - sole_z) * scale
        o.data.vertices.foreach_set("co", co.ravel())
        o.data.update()

    mco = get_co(man)
    l1co = get_co(l1)

    print("=== MANNEQUIN PROFILE BY Z BAND ===")
    for z0, z1, label in [
        (1.38, 1.45, "NeckBase"),
        (1.28, 1.38, "UpperChest/Shoulders"),
        (1.16, 1.28, "Bust/MidChest"),
        (1.00, 1.12, "Waist/Belt"),
        (0.85, 0.98, "Hips/Pelvis"),
        (0.25, 0.45, "Calves"),
        (0.00, 0.14, "Feet/Ankles"),
    ]:
        sel = mco[(mco[:, 2] >= z0) & (mco[:, 2] <= z1)]
        if label in ("NeckBase", "UpperChest/Shoulders", "Bust/MidChest", "Waist/Belt", "Hips/Pelvis"):
            # Exclude arms (|X| > 0.22 for torso)
            sel = sel[np.abs(sel[:, 0]) < 0.22]
        print(f"  MH {label:22s}: X=[{sel[:,0].min():+.4f},{sel[:,0].max():+.4f}] Y=[{sel[:,1].min():+.4f},{sel[:,1].max():+.4f}] Y_mid={sel[:,1].mean():+.4f}")

    print("\n=== TRIPO ALIGNED EXACT BOUNDS (POST-TRANSFORM) ===")
    target_parts = [
        "tripo_part_1", "tripo_part_4", "tripo_part_5", "tripo_part_15",
        "tripo_part_12", "tripo_part_24", "tripo_part_27",
        "tripo_part_3", "tripo_part_17", "tripo_part_13",
        "tripo_part_14", "tripo_part_23", "tripo_part_30", "tripo_part_31",
        "tripo_part_11", "tripo_part_10", "tripo_part_18", "tripo_part_6", "tripo_part_16",
        "tripo_part_28",
    ]
    for pn in target_parts:
        o = bpy.data.objects.get(pn)
        if not o:
            continue
        co = get_co(o)
        # Check open border edges
        bm = bmesh.new()
        bm.from_mesh(o.data)
        n_open = sum(1 for e in bm.edges if len(e.link_faces) == 1)
        bm.free()
        print(
            f"  {pn:14s}: X=[{co[:,0].min():+.4f},{co[:,0].max():+.4f}] "
            f"Y=[{co[:,1].min():+.4f},{co[:,1].max():+.4f}] "
            f"Z=[{co[:,2].min():+.4f},{co[:,2].max():+.4f}] "
            f"ctr=({co[:,0].mean():+.4f},{co[:,1].mean():+.4f},{co[:,2].mean():+.4f}) open_e={n_open}"
        )

    # Detailed left/right sleeve axis analysis
    print("\n=== SLEEVE AXIS ANALYSIS ===")
    for pn, side in [("tripo_part_15", "L(+X)"), ("tripo_part_5", "R(-X)")]:
        co = get_co(bpy.data.objects[pn])
        # Slice by Z from 1.07 to 1.40
        print(f"  {pn} ({side}):")
        for z_lo, z_hi in [(1.34, 1.40), (1.26, 1.34), (1.18, 1.26), (1.10, 1.18), (1.05, 1.10)]:
            s = co[(co[:, 2] >= z_lo) & (co[:, 2] < z_hi)]
            if len(s) > 0:
                print(f"    Z=[{z_lo:.2f},{z_hi:.2f}] n={len(s):5d}: X=[{s[:,0].min():+.4f},{s[:,0].max():+.4f}] Xm={s[:,0].mean():+.4f} Ym={s[:,1].mean():+.4f}")

    # Detailed stocking & boot X/Y analysis vs MH legs
    print("\n=== LEG / BOOT ALIGNMENT ANALYSIS ===")
    for z_lo, z_hi in [(0.45, 0.55), (0.35, 0.45), (0.22, 0.35), (0.10, 0.22), (0.00, 0.06)]:
        ml = mco[(mco[:, 0] > 0.02) & (mco[:, 2] >= z_lo) & (mco[:, 2] < z_hi)]
        mr = mco[(mco[:, 0] < -0.02) & (mco[:, 2] >= z_lo) & (mco[:, 2] < z_hi)]
        tl_st = get_co(bpy.data.objects["tripo_part_10"])
        tl_bt = get_co(bpy.data.objects["tripo_part_16"])
        tl = np.vstack([tl_st, tl_bt])
        tl_s = tl[(tl[:, 2] >= z_lo) & (tl[:, 2] < z_hi)]
        if len(ml) > 0 and len(tl_s) > 0:
            print(
                f"  Z=[{z_lo:.2f},{z_hi:.2f}] Left(+X): "
                f"MH Xm={ml[:,0].mean():+.4f} Ym={ml[:,1].mean():+.4f} | "
                f"Tripo Xm={tl_s[:,0].mean():+.4f} Ym={tl_s[:,1].mean():+.4f} | "
                f"delta=({ml[:,0].mean()-tl_s[:,0].mean():+.4f}, {ml[:,1].mean()-tl_s[:,1].mean():+.4f})"
            )

    # Check tripo_part_1 skirt bottom opening
    print("\n=== SKIRT & PETTICOAT BOTTOM CHECK ===")
    for pn in ("tripo_part_1", "tripo_part_4"):
        co = get_co(bpy.data.objects[pn])
        # Check verts near bottom Z
        zmin = co[:, 2].min()
        bot = co[co[:, 2] < zmin + 0.08]
        r = np.sqrt(bot[:, 0] ** 2 + bot[:, 1] ** 2)
        print(f"  {pn}: Z_min={zmin:.4f}, bottom-8cm radial R min={r.min():.4f} p10={np.percentile(r,10):.4f} p50={np.percentile(r,50):.4f} max={r.max():.4f}")

    # Check belt back coverage & vial lump
    print("\n=== BELT tripo_part_11 PROFILE ===")
    bco = get_co(bpy.data.objects["tripo_part_11"])
    ang = np.degrees(np.arctan2(bco[:, 1], bco[:, 0]))  # -90=front(-Y), +90=back(+Y), 0=left(+X), ±180=right(-X)
    for a0, a1, lbl in [(-110, -70, "FrontBuckle"), (-40, 40, "LeftHip(+X)"), (60, 120, "Back(+Y)"), (140, 180, "RightHipBack"), (-180, -140, "RightHipFront")]:
        s = bco[(ang >= a0) & (ang <= a1)]
        if len(s) > 0:
            print(f"  {lbl:15s}: n={len(s):5d} Z=[{s[:,2].min():+.4f},{s[:,2].max():+.4f}] R_max={np.sqrt(s[:,0]**2+s[:,1]**2).max():.4f}")
        else:
            print(f"  {lbl:15s}: n=0")


if __name__ == "__main__":
    main()
