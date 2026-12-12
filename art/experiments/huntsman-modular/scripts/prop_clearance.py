"""Test the saved, parented prop against the evaluated triangles of every outfit.
No writes to the blend. Use the packed master with its original action slots.
"""

from pathlib import Path
import hashlib
import json
import sys

import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from blender_runtime import bootstrap

bootstrap()
from lookdev import DATA, BASE
from mesh_audit import array

WORK = BASE / "work"


def triangles(data):
    data.calc_loop_triangles()
    ids = np.empty(len(data.loop_triangles) * 3, np.int32)
    data.loop_triangles.foreach_get("vertices", ids)
    return ids.reshape(-1, 3)


def measure(master=WORK / "huntsman_dressed_master.blend", destination=WORK / "prop_clearance.json"):
    with master.open("rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    bpy.ops.wm.open_mainfile(filepath=str(master))
    rig = bpy.data.objects["ARM_Hero_Master"]
    scene = bpy.context.scene
    # The classic scene hides the changeable modules. Evaluate each once here
    # because the skins share their exact meshes, bone weights and actions.
    objects = {e["id"]: bpy.data.objects[e["mesh"]] for e in DATA["modules"]}
    prop = objects.pop("Axe")
    assert prop.parent == rig and prop.parent_bone == "hand_r"
    for ob in objects.values():
        ob.hide_viewport = False
        ob.hide_set(False)
    rig.data.pose_position = "POSE"
    bpy.context.view_layer.update()
    geom = array(prop.data)
    mesh = BVHTree.FromPolygons(geom.tolist(), triangles(prop.data).tolist(), all_triangles=True)
    lower = geom.min(0) - 0.0001
    upper = geom.max(0) + 0.0001
    tris = {name: triangles(ob.data) for name, ob in objects.items()}
    report = dict(
        master_sha256=digest, modules=sorted(tris), samples={}, interpolated_midpoints={}, overlaps=[], fps=24
    )
    dg = bpy.context.evaluated_depsgraph_get()
    for take, cfg in DATA["animation_library"]["clips"].items():
        act = bpy.data.actions["Anim_Huntsman_" + take]
        rig.animation_data.action = act
        rig.animation_data.action_slot = act.slots[0]
        n = 2 * cfg["frames"] + 1
        for interpolated in (False, True):
            sample_indices = range(n)
            if interpolated:
                # Reproduce the FBX importer's linear midpoint interpolation
                # between the authored 24 fps keys. Each action is changed in
                # this disposable background scene only. Never save the file.
                curves = act.layers[0].strips[0].channelbag(act.slots[0]).fcurves
                for curve in curves:
                    points = curve.keyframe_points
                    for j in range(len(points) - 1, -1, -1):
                        if abs(points[j].co.x - round(points[j].co.x)) > 0.001:
                            points.remove(points[j], fast=True)
                        else:
                            points[j].interpolation = "LINEAR"
                    if len(points) != cfg["frames"] + 1:
                        raise RuntimeError(f"Unexpected motion samples on {curve.data_path}")
                    curve.update()
                sample_indices = range(1, n, 2)
                report["interpolated_midpoints"][take] = len(sample_indices)
            for step in sample_indices:
                scene.frame_set(step // 2, subframe=0.5 * (step % 2))
                inv = prop.evaluated_get(dg).matrix_world.inverted()
                for name, obj in objects.items():
                    posed = obj.evaluated_get(dg)
                    x = np.asarray(inv @ posed.matrix_world, dtype=np.float32)
                    bounds = np.asarray(posed.bound_box, dtype=np.float32) @ x[:3, :3].T + x[:3, 3]
                    if np.any((bounds.max(0) < lower) | (bounds.min(0) > upper)):
                        continue
                    p = array(posed.data) @ x[:3, :3].T + x[:3, 3]
                    # A face is safely excluded only if all three corners fall
                    # outside the same half-space of the local bounding box.
                    code = np.zeros(len(p), np.uint8)
                    for k in range(3):
                        code |= (p[:, k] < lower[k]).astype(np.uint8) << (k * 2)
                        code |= (p[:, k] > upper[k]).astype(np.uint8) << (k * 2 + 1)
                    f = tris[name]
                    candidate = f[(code[f[:, 0]] & code[f[:, 1]] & code[f[:, 2]]) == 0]
                    if not len(candidate):
                        continue
                    ids, fmap = np.unique(candidate, return_inverse=True)
                    surf = BVHTree.FromPolygons(p[ids].tolist(), fmap.reshape(-1, 3).tolist(), all_triangles=True)
                    touching = mesh.overlap(surf)
                    if touching:
                        entry = dict(
                            clip=take,
                            interpolated=interpolated,
                            frame=step / 2,
                            part=name,
                            triangle_pairs=len(touching),
                        )
                        report["overlaps"].append(entry)
                        print("Overlap:", entry, flush=True)
        report["samples"][take] = n
        print("Prop check", take, n, "poses, cumulative overlaps", len(report["overlaps"]), flush=True)
    report["status"] = "FAIL" if report["overlaps"] else "PASS"
    destination.write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
    if report["overlaps"]:
        raise RuntimeError("Check contact against the saved wardrobe")
    print("Saved prop clearance PASS", sum(report["samples"].values()), "poses", flush=True)


if __name__ == "__main__":
    measure()
