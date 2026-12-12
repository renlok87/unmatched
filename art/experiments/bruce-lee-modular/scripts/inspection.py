"""In-process verification on the deformed Blender meshes and the generated files."""

from collections import Counter, defaultdict
import json
import math
import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

from studio import WORK, CONTRACT, SCRATCH, SPEC, coords, write_json, v3, weights, check, digest
from ensemble import CLIPS, resolve, triangle_budget
from needlework import pose, rest


def measure_mesh(o, arm):
    vertices = coords(o)
    sk = o.name.startswith("SK_")
    info = {
        "name": o.name,
        "vertices": len(vertices),
        "tris": sum(len(p.vertices) - 2 for p in o.data.polygons),
        "ngons": sum(len(p.vertices) > 4 for p in o.data.polygons),
        "nonfinite_coordinates": int((~np.isfinite(vertices)).sum()),
        "slots": [m.name.removeprefix("BL_") for m in o.data.materials],
        "uv_layers": [uv.name for uv in o.data.uv_layers],
    }
    uv_errors = 0
    for layer in o.data.uv_layers:
        a = np.empty(len(layer.data) * 2, np.float32)
        layer.data.foreach_get("uv", a)
        uv_errors += int((~np.isfinite(a)).sum())
    info["nonfinite_uv"] = uv_errors
    if sk:
        rows = weights(o)
        info["zero_weight"] = sum(not r for r in rows)
        info["bad_weight"] = sum(
            abs(sum(row.values()) - 1) > 0.001
            or any(k not in arm.data.bones or not math.isfinite(w) for k, w in row.items())
            for row in rows
        )
        info["max_influences"] = max(map(len, rows))
    return info


def hand_sections(body):
    sections = {"left": [], "right": [], "core": []}
    for f in body.data.polygons:
        p = f.center
        z = p.z - SPEC["anatomy"]["pedestal_height_m"]
        if abs(p.x) > 0.361 and 0.71 < z < 1.17:
            sections["left" if p.x > 0 else "right"].append(tuple(f.vertices))
        elif z > 1.04 and abs(p.x) < 0.149:
            sections["core"].append(tuple(f.vertices))
    check(all(len(tris) > 500 for tris in sections.values()), "Missing hand or torso test geometry")
    rows = weights(body)
    fingers = {}
    for name in ("left", "right"):
        parts = []
        for tri in sections[name]:
            influence = Counter()
            for vert in tri:
                influence.update(rows[vert])
            bone = influence.most_common(1)[0][0]
            parts.append(bone.split("_")[0])
        check({"index", "middle", "ring", "pinky", "thumb", "hand"} <= set(parts), "Incomplete hand sections")
        fingers[name] = parts
    return sections, fingers


def skin_grid(body, lift):
    # The open torso exposes the insides of the elbows and the axillary
    # folds. Include these and *all* digits, even faces on the same phalanx.
    x, _, z = coords(body).T
    z = z - lift
    mask = ((z > 0.925) | (np.abs(x) > 0.26)) & (z < 1.502)
    body.data.calc_loop_triangles()
    tri = np.asarray([tuple(f.vertices) for f in body.data.loop_triangles], np.int32)
    tri = tri[mask[tri].all(1)].tolist()
    check(len(tri) > 30000, "Incomplete upper-body triangle set")
    return tri, list(map(frozenset, tri))


def skin_crossings(points, grid):
    tri, corners = grid
    tree = BVHTree.FromPolygons(points, tri, all_triangles=True)
    return [(a, b) for a, b in tree.overlap(tree) if a < b and corners[a].isdisjoint(corners[b])]


def intersections(body, objects, deps, sections, fingers, grid):
    leader = BVHTree.FromObject(body, deps)
    slots = [m.name.removeprefix("BL_") for m in body.data.materials]
    polys = body.data.polygons
    hits = {}
    shells = {}
    for name in ("Tracksuit", "MandarinShirt", "WristWraps", "KungFuPants", "Sash", "Sneakers", "Slippers"):
        gear = objects[name]
        bvh = BVHTree.FromObject(gear, deps)
        shells[name] = bvh
        visible = {
            i
            for i, slot in enumerate(slots)
            if slot not in ("Eye", "Lashes", "Shell", "Edge")
            and any(
                name in skin["parts"] and resolve(slot, key) != "InvisibleMask"
                for key, skin in SPEC["skins"].items()
            )
        }
        if name == "WristWraps":
            visible.update(
                i
                for i, slot in enumerate(slots)
                if slot not in ("Wrist", "Eye", "Edge", "Lashes", "Shell")
                and resolve(slot, "enter_the_dragon") != "InvisibleMask"
            )
        collisions = [(a, b) for a, b in leader.overlap(bvh) if polys[a].material_index in visible]
        if collisions:
            details = defaultdict(list)
            for a, b in collisions:
                details[slots[polys[a].material_index]].append(a)
            hits[name] = {key: sorted(set(ids)) for key, ids in details.items()}
    for a, b in (
        ("Sash", "KungFuPants"),
        ("MandarinShirt", "KungFuPants"),
        ("WristWraps", "MandarinShirt"),
        ("WristWraps", "Sash"),
        ("WristWraps", "KungFuPants"),
        ("Tracksuit", "Sneakers"),
        ("KungFuPants", "Slippers"),
    ):
        pairs = shells[a].overlap(shells[b])
        if pairs:
            hits.setdefault(a, {})[b] = sorted({i for i, _ in pairs})
    points = coords(body, True).tolist()
    folds = skin_crossings(points, grid)
    if folds:
        hits["skin_folds"] = {"triangles": folds}
    segments = {k: BVHTree.FromPolygons(points, tris) for k, tris in sections.items()}
    for a, b in (("left", "right"), ("left", "core"), ("right", "core")):
        pairs = segments[a].overlap(segments[b])
        if pairs:
            hits.setdefault("hand_" + a, {})[b] = sorted({i for i, _ in pairs})
    # Test non-adjacent faces of each digit against all other digits and its
    # own palm. Do not treat a shared vertex at the webbing as a collision.
    for name, parts in fingers.items():
        tree = segments[name]
        contact = defaultdict(set)
        for i, j in tree.overlap(tree):
            if i >= j or parts[i] == parts[j]:
                continue
            if "lowerarm" in (parts[i], parts[j]) and "hand" in (parts[i], parts[j]):
                continue
            if set(sections[name][i]).isdisjoint(sections[name][j]):
                contact["/".join(sorted((parts[i], parts[j])))].add(i)
        if contact:
            hits["digits_" + name] = {k: sorted(ii) for k, ii in contact.items()}
    return hits


def timeline(arm, objects, full=True):
    scene = bpy.context.scene
    meta = {}
    blockers = []
    collision_log = {}
    sections, fingers = hand_sections(objects["Body"])
    grid = skin_grid(objects["Body"], SPEC["anatomy"]["pedestal_height_m"])
    rest_hits = skin_crossings(coords(objects["Body"]).tolist(), grid)
    if rest_hits:
        collision_log["Rest"] = {"skin_folds": {"triangles": rest_hits}}
    soles = {}
    for name in ("Sneakers", "Slippers"):
        shoe = objects[name]
        materials = [m.name.removeprefix("BL_") for m in shoe.data.materials]
        sole_ids = sorted(
            {
                i
                for face in shoe.data.polygons
                if materials[face.material_index] in ("Rubber", "Foxing")
                for i in face.vertices
            }
        )
        check(len(sole_ids) > 1000, name + " sole geometry")
        soles[name] = np.asarray(sole_ids)
    pose(arm, "Idle", 15)
    top = float(coords(objects["Hair"], True)[:, 2].max()) * 100
    ports = {}
    for key in CLIPS:
        n = SPEC["animation_library"]["clips"][key]["frames"]
        pose(arm, key, 0)
        all_z = []
        contacts = []
        radii = []
        grounded = {}
        max_slide = 0.0
        max_lift = 0.0
        max_heel = 0.0
        min_pad = 1_000_000
        min_clearance = 10.0
        punch = []
        overlap_frames = 0
        between_frames = 0
        measured = 0
        order = [pb.name for pb in arm.pose.bones]
        samples = []
        exposed = list({v for tris in sections.values() for tri in tris for v in tri})

        def check_shoes(time):
            nonlocal min_pad, max_heel, max_slide, max_lift, measured
            measured += 1
            # Use the exact axis conversion of the imported centimetre FBX.
            samples.append([(-pb.head.y * 100, -pb.head.x * 100, pb.head.z * 100) for pb in arm.pose.bones])
            for k in ("Sneakers", "Slippers"):
                points = coords(objects[k], True)
                radii.append(float(np.linalg.norm(points[:, :2], axis=1).max()))
                feet = []
                for side in (-1, 1):
                    sole = points[soles[k]]
                    sole = sole[sole[:, 0] * side > 0]
                    low = float(sole[:, 2].min())
                    feet.append(low)
                    max_lift = max(max_lift, low - 0.21)
                    # Each stance starts with a stationary sole. Check every heel
                    # and toe vertex that is still in contact against that first
                    # position. The heel itself leaves the deck during foot roll.
                    token = (k, side)
                    if low > 0.2101:
                        grounded.pop(token, None)
                    else:
                        footprint = sole[:, :2]
                        first = grounded.setdefault(token, footprint)
                        planted = sole[:, 2] <= 0.2101
                        min_pad = min(min_pad, int(planted.sum()))
                        slip = np.linalg.norm(footprint[planted] - first[planted], axis=1)
                        max_slide = max(max_slide, float(slip.max()))
                        heel = sole[first[:, 1] > first[:, 1].max() - 0.014]
                        max_heel = max(max_heel, float(heel[:, 2].min()) - 0.21)
                all_z.extend(feet)
                contacts.append(min(feet))
                if key in ("LungeAttack", "DeathSettle", "Idle") and max(feet) > 0.2101:
                    blockers.append(f"{key}@{time} {k} lost ground")

        for f in range(n + 1):
            scene.frame_set(f)
            deps = bpy.context.evaluated_depsgraph_get()
            if key == "LungeAttack":
                punch.append(float(arm.pose.bones["hand_r"].head.y))
                if f == 7:
                    ports["contact_hand_m"] = v3(arm.pose.bones["hand_r"].head)
            check_shoes(f)
            if key in ("DeathSettle", "LungeAttack"):
                for name in ("Body", "Tracksuit", "KungFuPants", "WristWraps", "Sash", "MandarinShirt"):
                    posed = coords(objects[name], True)
                    if name == "Body":
                        # The feet are inside both shoes. Test the hands and the torso.
                        posed = posed[exposed]
                    min_clearance = min(min_clearance, float(posed[:, 2].min()) - 0.21)
            if full or f in {0, 7, 15, n // 2, n}:
                overlap_frames += 1
                findings = intersections(objects["Body"], objects, deps, sections, fingers, grid)
                if findings:
                    collision_log[f"{key}@{f}"] = findings
            if full and f < n:
                # A 24 fps clip can still clip the chin between two clean keys.
                # Use the same 96 Hz grid as the game-side joint readback.
                for dt in (0.25, 0.5, 0.75):
                    scene.frame_set(f, subframe=dt)
                    check_shoes(f + dt)
                    deps = bpy.context.evaluated_depsgraph_get()
                    findings = intersections(objects["Body"], objects, deps, sections, fingers, grid)
                    if findings:
                        collision_log[f"{key}@{f + dt:g}"] = findings
                    between_frames += 1
        if min(all_z) < 0.20994 or max(contacts) > 0.21006 or max(radii) > 0.5271:
            blockers.append(f"{key} outside deck")
        if max_slide > 0.00025:
            blockers.append(f"{key} foot sliding {max_slide * 1000:.4f} mm")
        if min_pad < 2 or min_clearance < -0.00006:
            blockers.append(f"{key} contact patch {min_pad}, garment or hand clearance {min_clearance:.5f}")
        if key == "LungeAttack" and int(np.argmin(punch)) != 7:
            blockers.append("Contact frame")
        native = WORK / "cache" / (key + ".joints")
        if full:
            native.parent.mkdir(exist_ok=True)
            source = np.asarray(samples, dtype="<f4")
            check(source.shape == (4 * n + 1, 69, 3) and np.isfinite(source).all(), "Invalid playback sample")
            native.write_bytes(source.tobytes())
        meta[key] = {
            "frames": n,
            "duration_sec": n / 24,
            "checked_samples": n + 1,
            "bvh_samples": overlap_frames,
            "interpolated_bvh_samples": between_frames,
            "min_sole_cm": round(100 * min(all_z), 5),
            "max_support_cm": round(100 * max(contacts), 5),
            "radial_extent_cm": round(100 * max(radii), 5),
            "max_planted_shoe_slide_mm": round(max_slide * 1000, 5),
            "max_swing_sole_height_cm": round(max_lift * 100, 5),
            "max_grounded_heel_rise_cm": round(max_heel * 100, 5),
            "minimum_support_vertices": min_pad,
            "shoe_samples": measured,
            "joint_sha256": digest(native) if full else None,
            "joint_order": order,
            "minimum_deck_clearance_mm": round(min_clearance * 1000, 4) if min_clearance < 10 else None,
        }
        print("Motion audit", key, meta[key], "visible collision frames", len(collision_log), flush=True)
        write_json(SCRATCH / "collisions.json", collision_log)
    if collision_log:
        blockers.append(f"Outfit or hand intersections on {len(collision_log)} samples")
    rest(arm)
    return {
        "bounds_top_uu": round(top, 4),
        "clips": meta,
        "collision_frames": len(collision_log),
        "skin_grid": {
            "triangles": len(grid[0]),
            "samples": 1 + sum(x["bvh_samples"] + x["interpolated_bvh_samples"] for x in meta.values()),
            "rest_pairs": len(rest_hits),
        },
        "collision_tests": [
            "torso, arms and hands vs non-adjacent triangles of the same skin, including within each finger",
            "exposed skin vs clothing",
            "sash vs pants",
            "shirt vs pants",
            "wraps vs cuffs, trousers, optional sash and exposed forearms",
            "tracksuit vs sneakers and laces",
            "trouser cuffs vs socks and slippers",
            "L/R hands vs each other, head and chest",
            "each finger vs all other fingers and its own palm",
        ],
        "pose_readbacks": ports,
    }, blockers


def inspect(arm, pieces, preflight, full=True):
    rest(arm)
    data, fail = timeline(arm, pieces, full)
    bones = [b.name for b in arm.data.bones]
    fingers = [b for b in bones if b.split("_")[0] in ("thumb", "index", "middle", "ring", "pinky")]
    if (len(bones), bones[0], len(fingers)) != (69, "root", 30) or not {"eye_l", "eye_r"} <= set(bones):
        fail.append("Skeleton structure")
    if arm.data.bones["root"].head_local.length > 0.00001:
        fail.append("Root displacement")
    plinth = coords(pieces["Pedestal"])
    bounds = [round(float(fn(plinth[:, 2])) * 100, 5) for fn in (np.min, np.max)]
    if bounds != [0.0, 21.0]:
        fail.append("Pedestal height")
    summary = {o.name: measure_mesh(o, arm) for o in pieces.values()}
    limits = triangle_budget(summary)
    for key, report in summary.items():
        for field in ("ngons", "nonfinite_coordinates", "nonfinite_uv", "zero_weight", "bad_weight"):
            if report.get(field):
                fail.append(f"{key} {field} {report[field]}")
        if report.get("max_influences", 0) > 8 or not report["uv_layers"]:
            fail.append(f"{key} weights/UV")
    neck = json.loads((CONTRACT / "landmarks.json").read_text())["neck_weld"]
    if not (neck["head"] == neck["body"] == neck["welded"] and neck["open_edges"] == 0):
        fail.append("Broken collar")
    if any(
        v["min_idle_body_clearance_mm"] <= 0 or v["corrections"][-1] for v in preflight["clearance"].values()
    ):
        fail.append("Live clearance")
    metrics = json.loads((WORK / "animation_metrics.json").read_text())
    if (
        metrics["fps"] != 24
        or metrics["clips"]["Idle"]["frames"] != 60
        or metrics["clips"]["LungeAttack"]["contact_frame"] != 7
    ):
        fail.append("Clip timing")
    groom = json.loads((WORK / "groom.json").read_text())
    if groom["evaluated_guides"] < 500 or groom["cards"]["brows"] < 48 or not groom["cards"]["lashes"]:
        fail.append("Missing groom")
    data.update(preflight)
    data["bakes"] += json.loads((WORK / "base_bakes.json").read_text())["active"]
    if not all((WORK / file).is_file() for file in data["bakes"]):
        fail.append("Missing bakes")
    if not full:
        fail.append("Sample only")
    data.update(
        {
            "status": "FAIL" if fail else "PASS",
            "p0": len(fail),
            "blockers": fail,
            "blender": bpy.app.version_string,
            "hero": "BruceLee",
            "skeleton": arm.data.name,
            "bones": len(bones),
            "root": bones[0],
            "finger_bones": len(fingers),
            "neck": neck,
            "pedestal_z_cm": bounds,
            "groom": groom,
            "meshes": summary,
            "triangles_by_skin": limits["triangles_by_skin"],
            "triangle_budget": limits,
            "scale": SPEC["budgetUU"] / data["bounds_top_uu"],
        }
    )
    print("Inspection", data["status"], fail[:12], flush=True)
    return data
