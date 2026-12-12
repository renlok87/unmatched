"""Cross-check the triangulation shipped in the three garment FBXs against the dressed rig."""

import sys
import json
from pathlib import Path

import bpy
import numpy as np
from io_scene_fbx.parse_fbx import parse
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from studio import ROOT, WORK, check, coords, weights, digest, write_json
from needlework import pose, rest
from ensemble import CLIPS

PANELS = ("Tracksuit", "KungFuPants", "MandarinShirt")


def child(elem, name):
    (result,) = (e for e in elem.elems if e.id == name)
    return result


def exported_faces(mesh, path):
    tree, _ = parse(str(path))
    objects = child(tree, b"Objects")
    geo = child(objects, b"Geometry")
    raw = np.asarray(child(geo, b"Vertices").props[0]).reshape(-1, 3) * 0.01
    # Check that the FBX arrays index exactly the same rest points and bone
    # weights. Vertex indices alone would miss an accidentally reverted FBX.
    reference = coords(mesh)
    check(raw.shape == reference.shape and np.max(np.abs(raw - reference)) < 1e-6, mesh.name + " rest")
    clusters = {e.props[0]: e for e in objects.elems if e.id == b"Deformer" and e.props[2] == b"Cluster"}
    models = {e.props[0]: e.props[1].partition(b"\0")[0].decode() for e in objects.elems if e.id == b"Model"}
    names = {
        e.props[2]: models[e.props[1]]
        for e in child(tree, b"Connections").elems
        if e.props[1] in models and e.props[2] in clusters
    }
    rows = weights(mesh)
    count = 0
    for k, c in clusters.items():
        if not any(e.id == b"Indexes" for e in c.elems):
            continue
        ids = child(c, b"Indexes").props[0]
        w = np.asarray(child(c, b"Weights").props[0])
        reference = np.array([rows[i].get(names[k], 0.0) for i in ids])
        check(len(ids) == len(w) and np.max(abs(w - reference), initial=0.0) < 1e-6, names[k] + " weights")
        count += len(ids)
    check(count == sum(len(r) for r in rows) and len(names) == 69, mesh.name + " influence count")
    v = np.asarray(child(geo, b"PolygonVertexIndex").props[0]).reshape(-1, 3)
    check(np.all(v[:, :2] >= 0) and np.all(v[:, 2] < 0), mesh.name + " triangles")
    return np.where(v < 0, -v - 1, v)


def sheets(faces, n):
    # Solidify offset +1 generates the outer shell first, then the original
    # fitted sheet. Piping, zip, fasteners and the sewn rims join these by design.
    for index, layer in enumerate(("outer", "inner")):
        start = index * n
        f = faces[(faces.min(1) >= start) & (faces.max(1) < start + n)] - start
        check(len(np.unique(f)) == n and len(f) > n, "Incomplete shell")
        triangles = f.tolist()
        yield layer, slice(start, start + n), triangles, [set(t) for t in triangles]


def run():
    audit = json.loads((WORK / "blend_qa_audit.json").read_bytes())
    check(audit["status"] == "PASS" and not audit["p0"], "Require a complete production FBX export")
    file = WORK / "bruce_lee_dressed.blend"
    bpy.ops.wm.open_mainfile(filepath=str(file))
    arm = bpy.data.objects["ARM_Hero_Master"]
    rest(arm)
    report = {
        "status": "FAIL",
        "hero": "BruceLee",
        "blend_sha256": digest(file),
        "method": "Blender BVHTree, non-adjacent triangles within each FBX sheet and all pairs between sheets, rest and 48 Hz playback",
        "pair_tests": ["outer-outer", "inner-inner", "outer-inner"],
        "panels": {},
        "frames": {},
        "samples": 0,
        "contacts": [],
    }
    tests = {}
    for name in PANELS:
        obj = bpy.data.objects["SK_BruceLee_" + name]
        # Disable only the visibility drivers, in memory, for simultaneous evaluation.
        obj.driver_remove("hide_viewport")
        obj.hide_viewport = False
        obj.hide_set(False)
        path = ROOT / "export/fbx" / (obj.name + ".fbx")
        sha = digest(path)
        check(sha == audit["fbx_sha256"][obj.name], "Stale export " + name)
        n = audit["clearance"][name]["verified_vertices"]
        faces = exported_faces(obj, path)
        layers = list(sheets(faces, n))
        if name == "Tracksuit":
            start, end = audit["clearance"][name]["pull_vertices"]
            group = faces[(faces.min(1) >= start) & (faces.max(1) < end)] - start
            check(
                start >= 2 * n
                and end <= len(obj.data.vertices)
                and len(np.unique(group)) == end - start > 0
                and len(group) == 2 * (end - start),
                "Open or missing zipper ring",
            )
            ring = slice(start, end), group.tolist()
            report["zipper_pull"] = {"vertices": end - start, "triangles": len(group), "outer_tests": 0}
        counts = {key: len(tris) for key, _, tris, _ in layers}
        check(counts["outer"] == counts["inner"], name + " lining")
        report["panels"][name] = {"fbx_sha256": sha, "triangles_per_layer": counts, "vertices_per_layer": n}
        tests[name] = obj, layers
    bpy.context.view_layer.update()

    def sample(label):
        for name, (obj, layers) in tests.items():
            q = coords(obj, True)
            pair = []
            for layer, section, tris, sets in layers:
                bvh = BVHTree.FromPolygons(q[section].tolist(), tris, all_triangles=True)
                pair.append(bvh)
                hits = [(a, b) for a, b in bvh.overlap(bvh) if a < b and sets[a].isdisjoint(sets[b])]
                if hits:
                    report["contacts"].append(
                        {"sample": label, "panel": name, "side": layer, "count": len(hits), "first": hits[0]}
                    )
            if name == "Tracksuit":
                # Only the slider and its hinge attach to the tape. The pull ring
                # must clear the raised rib and the chest, even during flexion.
                section, triangles = ring
                pull = BVHTree.FromPolygons(q[section].tolist(), triangles, all_triangles=True)
                hits = pull.overlap(pair[0])
                report["zipper_pull"]["outer_tests"] += 1
                if hits:
                    report["contacts"].append(
                        {
                            "sample": label,
                            "panel": name,
                            "side": "pull-outer",
                            "count": len(hits),
                            "first": hits[0],
                        }
                    )
            through = pair[0].overlap(pair[1])
            if through:
                report["contacts"].append(
                    {
                        "sample": label,
                        "panel": name,
                        "side": "outer-inner",
                        "count": len(through),
                        "first": through[0],
                    }
                )
        report["samples"] += 1

    sample("rest")
    for clip in CLIPS:
        steps = audit["clips"][clip]["frames"] * 2 + 1
        pose(arm, clip, 0)
        for step in range(steps):
            bpy.context.scene.frame_set(step // 2, subframe=(step % 2) * 0.5)
            sample(f"{clip}@{step / 2}")
        report["frames"][clip] = steps
        print(clip, report["samples"], "checked,", len(report["contacts"]), "sheet contacts", flush=True)
    if not report["contacts"]:
        report["status"] = "PASS"
    write_json(WORK / "panel_qa.json", report)
    check(not report["contacts"], f"FBX garment self-intersections {report['contacts'][:3]}")
    print("Garment panels", report["status"], flush=True)


if __name__ == "__main__":
    run()
