"""Inspect actual reduced triangles in Blender with all clothing modules exposed.

Every collision pair is evaluated only when both surfaces are visible together.
The folded panels themselves are checked independently of hems sewn onto them.
"""

from collections import Counter, defaultdict
import json

import bpy
import numpy as np
from mathutils.bvhtree import BVHTree
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

from board_geometry import PANELS, array
from ensemble import CLIPS, SKINS, resolve, SPEC
from studio import coords, check, SCRATCH, WORK, write_json
from needlework import rest, pose

TEMP = SCRATCH / "board-opt"
OUTFITS = {k: set(SPEC["skins"][k]["parts"]) for k in SKINS}
OUTFITS["wrapped"] = OUTFITS["enter_the_dragon"] | {"WristWraps"}


def edge_quality(tri):
    edges = np.vstack((tri[:, [0, 1]], tri[:, [1, 2]], tri[:, [2, 0]]))
    pairs, count = np.unique(np.sort(edges, axis=1), axis=0, return_counts=True)
    open_edges = pairs[count == 1]
    if len(open_edges):
        labels, idx = np.unique(open_edges, return_inverse=True)
        graph = coo_matrix((np.ones(len(open_edges)), idx.reshape(-1, 2).T), shape=(len(labels),) * 2)
        _, loops = connected_components(graph, directed=False)
        lengths = sorted(int(n) for n in np.bincount(loops))
    else:
        lengths = []
    return {"open_loops": lengths, "nonmanifold_edges": int((count > 2).sum())}


def triangles(o):
    return array(o.data.loops, "vertex_index").reshape(-1, 3)


def samples(quick):
    yield "Rest", 0
    for name in CLIPS:
        last = SPEC["animation_library"]["clips"][name]["frames"]
        time = range(last * 4 + 1) if not quick else sorted(set([0, 4 * last, *range(4, 4 * last, 8)]))
        for tick in time:
            yield name, tick / 4


def inspect(arm, objects, quick=False):
    rest(arm)
    geo = {k: o for k, o in objects.items() if k not in {"Hair", "Pedestal"}}
    tri = {k: triangles(o) for k, o in geo.items()}
    label = {
        k: np.array([m.name[3:] for m in o.data.materials])[array(o.data.polygons, "material_index")]
        for k, o in geo.items()
    }
    quality = {}
    sources = np.load(TEMP / "selected.npz")
    orig = {key: sources[key] for key in geo}
    errors = defaultdict(set)
    for k in sorted(PANELS | {"Body", "WristWraps"}):
        which = label[k]
        core = (
            np.isin(which, ["Body", "Head", "Shoulder", "Chest", "UpperArm", "Wrist", "InnerSleeve"])
            if k == "Body"
            else (which == ("Wrap" if k == "WristWraps" else k))
        )
        quality[k] = edge_quality(tri[k][core])
        if quality[k]["nonmanifold_edges"] or min(quality[k]["open_loops"]) < 8:
            t = tri[k][core]
            e, c = np.unique(
                np.sort(np.stack([t, np.roll(t, 1, axis=1)], axis=2).reshape(-1, 2), axis=1),
                axis=0,
                return_counts=True,
            )
            bad = set(np.unique(e[c > 2]).tolist())
            borders = e[c == 1]
            lengths = quality[k]["open_loops"]
            if min(lengths) < 8:
                ids, ix = np.unique(borders, return_inverse=True)
                _, ls = connected_components(
                    coo_matrix((np.ones(len(borders)), ix.reshape(-1, 2).T), shape=(len(ids), len(ids))),
                    directed=False,
                )
                bad.update(ids[np.bincount(ls)[ls] < 8].tolist())
            errors[k].update(orig[k][list(bad)].tolist())
    print("SEAMS", quality, flush=True)
    pairlist = [
        ("Tracksuit", "Sneakers"),
        ("MandarinShirt", "WristWraps"),
        ("KungFuPants", "Slippers"),
        ("MandarinShirt", "KungFuPants"),
        ("Sash", "KungFuPants"),
        ("WristWraps", "KungFuPants"),
        ("WristWraps", "Slippers"),
        ("WristWraps", "Sash"),
        ("Sash", "Slippers"),
        ("MandarinShirt", "Slippers"),
    ]
    for key in geo:
        if key != "Body":
            pairlist.append(("Body", key))
    visible = {}
    for key in geo:
        if key == "Body":
            continue

        def exposed(slot):
            if slot in {"Lashes", "Eye", "Edge"}:
                return False
            return any(
                key in outfit
                and resolve(str(slot), "enter_the_dragon" if s == "wrapped" else s) != "InvisibleMask"
                and not (s == "wrapped" and slot == "Wrist")
                for s, outfit in OUTFITS.items()
            )

        visible[key] = np.isin(label["Body"], [s for s in set(label["Body"]) if exposed(s)])
    lining = json.loads((WORK / "blend_qa_audit.json").read_bytes())["clearance"]
    pull = np.arange(*lining["Tracksuit"]["pull_vertices"])
    pull_ids = np.flatnonzero(np.isin(orig["Tracksuit"][tri["Tracksuit"]], pull).all(1))
    check(len(pull_ids) > 4, "Missing zipper pull")
    points = coords(geo["Body"])
    x, _, z = points.T
    grid = ((z > 0.925 + 0.21) | (np.abs(x) > 0.26)) & (z < 1.502 + 0.21)
    masks = {k: np.flatnonzero(label[k] == k) for k in sorted(PANELS)}
    masks["Body"] = np.flatnonzero(grid[tri["Body"]].all(1))
    masks["WristWraps"] = np.flatnonzero(label["WristWraps"] == "Wrap")
    overlap = {key: tr.tolist() for key, tr in tri.items()}
    sets = {k: [frozenset(face) for face in arr] for k, arr in overlap.items()}
    anchors = {
        key: np.unique(tri[key][np.isin(label[key], ["Rubber", "Foxing"])])
        for key in ("Sneakers", "Slippers")
    }
    face_ids = np.flatnonzero(label["Body"] == "Head")
    hands = np.flatnonzero((np.abs(points[tri["Body"], 0]) > 0.361).all(axis=1))
    check(len(hands) > 1000 and len(face_ids) > 5000, "Face/hand verification")
    report = {
        "topology": quality,
        "pairs": pairlist,
        "self_tests": {k: len(ids) for k, ids in masks.items()},
        "pull_tris": len(pull_ids),
        "face_and_hands": [len(face_ids), len(hands)],
        "clips": {},
    }
    out = {}
    contacts = Counter()
    current = None
    pose(arm)
    report["top_cm"] = round(float(coords(objects["Hair"], True)[:, 2].max()) * 100, 4)
    for name, t in samples(quick):
        if current != name:
            if name == "Rest":
                rest(arm)
            else:
                pose(arm, name, 0)
            current = name
            support = {}
            punch = []
            run = {
                "poses": 0,
                "min_mm": 10000.0,
                "max_floor_mm": 0.0,
                "max_support_mm": 0.0,
                "furthest_radius_mm": 0.0,
                "slip_mm": 0.0,
                "min_pad": 9999,
                "hand_floor_mm": 9000.0,
            }
            report["clips"][name] = run
        if name != "Rest":
            bpy.context.scene.frame_set(int(t), subframe=t - int(t))
        run["poses"] += 1
        positions = {key: coords(obj, True) for key, obj in geo.items()}
        run["hand_floor_mm"] = min(run["hand_floor_mm"], float(positions["Body"][:, 2].min()) * 1000 - 210)
        if name == "LungeAttack":
            punch.append((arm.pose.bones["hand_r"].head.y, t))
            run["extension_frame"] = min(punch)[1]
        for k, ids in anchors.items():
            shoes = positions[k]
            run["max_support_mm"] = max(run["max_support_mm"], float(shoes[ids, 2].min()) * 1000)
            run["furthest_radius_mm"] = max(
                run["furthest_radius_mm"], float(np.linalg.norm(shoes[:, :2], axis=1).max()) * 1000
            )
            for side in (-1, 1):
                sole = shoes[ids]
                sole = sole[sole[:, 0] * side > 0]
                level = float(sole[:, 2].min()) * 1000
                run["min_mm"] = min(run["min_mm"], level)
                run["max_floor_mm"] = max(run["max_floor_mm"], level)
                if level > 210.1:
                    support.pop((k, side), None)
                    continue
                first = support.setdefault((k, side), sole[:, :2])
                planted = sole[:, 2] <= 0.2101
                run["min_pad"] = min(run["min_pad"], int(planted.sum()))
                run["slip_mm"] = max(
                    run["slip_mm"],
                    float(np.max(np.linalg.norm(sole[planted, :2] - first[planted], axis=1))) * 1000,
                )
        clouds = {k: v.tolist() for k, v in positions.items()}
        trees = {k: BVHTree.FromPolygons(clouds[k], overlap[k], all_triangles=True) for k in geo}
        stamps = {}

        def record(a, b, pairs, kind):
            if not len(pairs):
                return
            contacts[kind] += len(pairs)
            stamps[kind] = pairs[:6]
            links = np.array(pairs)
            for i, key in enumerate((a, b)):
                errors[key].update(int(v) for v in np.unique(orig[key][tri[key][links[:, i]]]))

        for a, b in pairlist:
            pairs = trees[a].overlap(trees[b])
            if a == "Body":
                pairs = [(i, j) for i, j in pairs if visible[b][i]]
            record(a, b, pairs, a + "/" + b)
        head = BVHTree.FromPolygons(clouds["Body"], tri["Body"][face_ids].tolist(), all_triangles=True)
        hand = BVHTree.FromPolygons(clouds["Body"], tri["Body"][hands].tolist(), all_triangles=True)
        record(
            "Body", "Body", [(int(face_ids[a]), int(hands[b])) for a, b in head.overlap(hand)], "hand/face"
        )
        for k, ids in masks.items():
            local = BVHTree.FromPolygons(clouds[k], tri[k][ids].tolist(), all_triangles=True)
            pairs = [
                (int(ids[a]), int(ids[b]))
                for a, b in local.overlap(local)
                if a < b and sets[k][ids[a]].isdisjoint(sets[k][ids[b]])
            ]
            record(k, k, pairs, k + "-self")
            if k == "Tracksuit":
                ring = BVHTree.FromPolygons(clouds[k], tri[k][pull_ids].tolist(), all_triangles=True)
                record(k, k, [(int(ids[a]), int(pull_ids[b])) for a, b in local.overlap(ring)], "zipper")
        if stamps:
            out[f"{name}@{t:g}"] = stamps
    write_json(TEMP / "hits.json", out)
    write_json(TEMP / "problem_vertices.json", {k: sorted(v) for k, v in errors.items()})
    report["collisions"] = dict(contacts)
    print("HITS", contacts, "on", len(out), "frames. First:", list(out.items())[:2], flush=True)
    print(
        "SHOES",
        [(k, round(v["max_floor_mm"], 4), v["min_pad"]) for k, v in report["clips"].items()],
        flush=True,
    )
    report["poses"] = sum(c["poses"] for c in report["clips"].values())
    write_json(TEMP / "last_check.json", report)
    return report
