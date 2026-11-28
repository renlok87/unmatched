"""Read separated Wolf draft surface gaps on all archived quarter-frames."""
import argparse
import importlib.util
import itertools
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
import bpy
import numpy as np


ASSET = Path("art/pipeline-candidates/ASSET-WOLF-001")
RIG = ASSET / "20261128-draft-rig-probe"
CLEARANCE = "docs/art-pipeline/rig/jackalope-draft-envelope/check_clearance.py"
OUTCOME = "docs/art-pipeline/rig/wolf-draft-envelope/motion-readback.json"
EXPECTED_SHA = "efe3fd522fd16efce84aa2cd4da2a590d4fb1ba45e4ce01867f1334144c290b2"


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    repo, output = args.repo.resolve(), args.out.resolve()
    assert bpy.app.background
    clearance = module("jackalope_surface_method", repo / CLEARANCE)
    wolf = module("wolf_draft_probe", repo / RIG / "probe_actual_wolf.py")
    pilot = module("shared_draft_skin", repo / wolf.REUSE)
    record = clearance.read(repo / OUTCOME)
    source = repo / RIG / record["output_fbx"]
    source_hash = clearance.sha(source)
    assert record["pass"] and source_hash == record["output_fbx_sha256"] == EXPECTED_SHA
    scale = record["normalization"]["sourceCoordinateToCentimetres"]
    assert abs(scale - 0.6875702014920854) < 1e-13

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(source), use_anim=True, anim_offset=0.)
    scene = bpy.context.scene
    arm, = [obj for obj in scene.objects if obj.type == "ARMATURE"]
    meshes = {key: next(obj for obj in scene.objects if obj.type == "MESH" and obj.name.startswith("Wolf" + key.title()))
              for key in ("body", "base")}
    assert len(arm.data.bones) == 18
    assert tuple(arm.animation_data.action.frame_range) == (1, 60)
    assert all(obj.parent == arm and any(mod.type == "ARMATURE" and mod.object == arm for mod in obj.modifiers)
               for obj in meshes.values())
    scene.frame_set(1)
    center = np.asarray(arm.matrix_world @ arm.data.bones["root"].head_local)[:2]
    assert np.allclose(center, record["fixed_center_xy_raw"], rtol=0., atol=1e-5)
    body, base = meshes.values()
    bind = pilot.world(body.data, body.matrix_world)
    pedestal = pilot.world(base.data, base.matrix_world)
    assert (len(bind), len(pedestal)) == (202579, 11577)
    triangles = clearance.faces(body)
    original = bind / wolf.SCALE + np.asarray(wolf.BASE_ORIGIN)
    _, _, z = bind.T
    ox, oy, oz = original.T
    paw_names = ("fore.L", "fore.R", "hind.L", "hind.R")
    names = [f"{region}_{segment}.{side}" for region in ("fore", "hind")
             for segment in ("upper", "lower", "paw") for side in ("L", "R")]
    weight = {name: clearance.group(body, name) for name in (*names, "head", "tail", "chest", "pelvis")}

    masks = {}
    for paw in paw_names:
        region, side = paw.split(".")
        name = f"{region}_paw.{side}"
        masks[paw] = ((weight[name] >= .30) & (oz <= .115),
                      f"{name} >= .30 and original bind Z <= .115 m")
    for side in ("L", "R"):
        chain = sum(weight[f"hind_{segment}.{side}"] for segment in ("upper", "lower", "paw"))
        masks[f"hind_distal.{side}"] = ((chain >= .45) & (weight["tail"] <= .10) & (z <= 20),
                                      f"sum of hind.{side} chain weights >= .45, tail <= .10 and bind Z <= 20 raw draft units")
    masks["tail_distal"] = ((weight["tail"] > .999) & (oy > .253) & (oz < .452),
                            "Original Wolf pilot's rigid distal tail: tail weight > .999, original bind Y > .253 m and Z < .452 m")
    central_rear = ((np.abs(ox) <= .16) & (oy >= .01) & (oy <= .25)
                    & (weight["chest"] + weight["pelvis"] >= .35) & (weight["tail"] <= .10))
    assert central_rear.sum() >= 100
    lower_tercile = float(np.quantile(oz[central_rear], 1. / 3.))
    masks["underbody"] = (central_rear & (oz <= lower_tercile),
                           f"Lowest bind-Z third of central rear torso vertices: |original X| <= .16 m, Y in [.01,.25] m, chest+pelvis >= .35, tail <= .1; Z <= {lower_tercile:.6f} m")
    masks["head"] = ((weight["head"] >= .85) & (z >= 46),
                      "Head weight >= .85 and bind Z >= 46 raw draft units")
    masks["torso"] = ((weight["chest"] + weight["pelvis"] >= .35) & (weight["head"] <= .02) & (oy >= -.17) & (oz <= .72),
                       "Chest+pelvis >= .35, head <= .02, original bind Y >= -.17 m and Z <= .72 m")
    patches = {key: clearance.patch(bind, triangles, mask, "body", rule) for key, (mask, rule) in masks.items()}
    patches["base"] = clearance.patch(pedestal, clearance.faces(base), np.ones(len(pedestal), dtype=bool), "base", "Entire pedestal")
    pairs = [*itertools.combinations(paw_names, 2), ("tail_distal", "hind_distal.L"), ("tail_distal", "hind_distal.R"),
             ("tail_distal", "base"), ("head", "torso"), ("underbody", "base")]
    for first, second in pairs:
        a, b = patches[first], patches[second]
        if a["mesh"] == b["mesh"]:
            assert not np.intersect1d(a["indices"], b["indices"]).size, (first, second)
    memberships = {key: {"vertices": len(data["indices"]), "triangles": len(data["triangles"]),
                         "definition": data["fixed_membership_rule"], "bind_center_raw": data["body_center_bind_UU"]}
                   for key, data in patches.items()}
    print("PATCHES", {key: (item["vertices"], item["triangles"]) for key, item in memberships.items()}, flush=True)

    def posed(frame):
        key = int(frame)
        scene.frame_set(key, subframe=frame - key)
        graph = bpy.context.evaluated_depsgraph_get()
        all_points = {key: clearance.evaluated(pilot, obj, graph) for key, obj in meshes.items()}
        return {key: all_points[part["mesh"]][part["indices"]] for key, part in patches.items()}

    scans = {f"{a}|{b}": [] for a, b in pairs}
    for index in range(237):
        frame = 1 + index / 4
        points = posed(frame)
        boxes = {key: clearance.aabb(coords) for key, coords in points.items()}
        trees = {}
        for a, b in pairs:
            axes, metric = clearance.axes_clearance(boxes[a], boxes[b])
            intersections = None
            if metric <= 1e-6:
                for name in (a, b):
                    if name not in trees:
                        trees[name] = clearance.bvh(points[name], patches[name])
                intersections = len(trees[a].overlap(trees[b]))
            scans[f"{a}|{b}"].append({"frame": frame, "aabb_lower_UU": metric * scale,
                                      "axis_gap_UU": (axes * scale).tolist(), "bvh_overlap_count_if_needed": intersections})

    summary = {}
    for a, b in pairs:
        key = f"{a}|{b}"
        rows = scans[key]
        worst = min(rows, key=lambda sample: sample["aabb_lower_UU"])
        nearest_bounds = {}
        for name, frame in (("rest", 1), ("minimum_lower_bound_frame", worst["frame"])):
            points = posed(frame)
            nearest_bounds[name] = float(clearance.sampled_surface_upper_bound(points[a], points[b], patches[a], patches[b], scale))
        summary[key] = {"rest": rows[0], "worst": worst, "sampled_upper_bound_UU": nearest_bounds,
                        "positive_lower_bound_samples": sum(sample["aabb_lower_UU"] > 1e-6 for sample in rows),
                        "fallback_samples": sum(sample["bvh_overlap_count_if_needed"] is not None for sample in rows),
                        "interference_samples": sum((sample["bvh_overlap_count_if_needed"] or 0) > 0 for sample in rows)}
        print(key, json.dumps(summary[key]["worst"]), flush=True)

    receipt = {"schema": "unmatched.wolf-draft-scoped-clearance/1", "asset_id": "ASSET-WOLF-001",
               "source": source.relative_to(repo).as_posix(), "source_sha256": source_hash, "blender": bpy.app.version_string,
               "same_uniform_scale_UU_per_draft_unit": scale, "center_xy_raw": center.tolist(), "sample_count": 237,
               "time_sampling": "1 to 60 inclusive, step 0.25 frames",
               "pair_count": len(pairs), "regions": memberships,
               "scope": "Fixed complete triangles on isolated regions. Positive AABB lower bound proves separation at sampled times; sampled vertex-to-triangle minima are upper bounds. Tests exclude adjacent seams, intended supporting paw-pedestal contact, regions outside patches, arbitrary times between samples and production geometry.",
               "pairs": summary, "scans": scans}
    output.mkdir(parents=True, exist_ok=True)
    (output / "clearance-readback.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    failures = [name for name, entry in summary.items() if entry["interference_samples"]]
    print("INTERFERENCE", failures, flush=True)
    if failures:
        raise RuntimeError(f"Scanned geometric regions have overlap candidates: {failures}")


if __name__ == "__main__":
    main()
