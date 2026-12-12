"""Inspect final Blender geometry and all baked pose samples before centimetre export."""

import json
import bpy
import numpy as np
from mathutils.bvhtree import BVHTree
from lookdev import DATA, BASE, FINISHES, hidden
from props import socket_frame

WORK = BASE / "work"
DECK = 0.21
SAFE_RADIUS = 0.513
KEYS = DATA["animation_library"]["clips"]


def array(data):
    xyz = np.empty(len(data.vertices) * 3, np.float32)
    data.vertices.foreach_get("co", xyz)
    return xyz.reshape((-1, 3))


def mesh_details(ob, arm):
    verts = array(ob.data)
    faces = ob.data.polygons
    info = dict(
        polys=len(faces),
        verts=len(verts),
        triangles=len(ob.data.loop_triangles),
        min_z_cm=round(float(verts[:, 2].min()) * 100, 4),
        max_z_cm=round(float(verts[:, 2].max()) * 100, 4),
        materials=[m.name.split(".")[0].removeprefix("MAT_Huntsman_") for m in ob.data.materials],
        uv_layers=[uv.name for uv in ob.data.uv_layers],
        nan_verts=int(np.sum(~np.isfinite(verts).all(axis=1))),
        ngons=sum(p.loop_total > 4 for p in faces),
    )
    bad_uv = 0
    for uv in ob.data.uv_layers:
        data = np.empty(len(uv.data) * 2, np.float32)
        uv.data.foreach_get("uv", data)
        bad_uv += int(np.sum(~np.isfinite(data)))
    info.update(nonfinite_uv=bad_uv)
    if ob.name.startswith("SK_"):
        invalid = set(g.index for g in ob.vertex_groups if g.name not in arm.data.bones)
        bad = zero = max_w = 0
        dev = 0.0
        for v in ob.data.vertices:
            w = [g.weight for g in v.groups if g.weight > 1e-7]
            total = sum(w)
            dev = max(dev, abs(total - 1.0))
            max_w = max(max_w, len(w))
            if total < 0.001:
                zero += 1
            if any(g.group in invalid for g in v.groups):
                bad += 1
        info.update(
            zero_weight_verts=zero,
            invalid_bone_groups=bad,
            max_bone_influences=max_w,
            maximum_weight_error=round(dev, 7),
        )
    return info


def grip_edges(body):
    """All skin edges of the right hand. These include shared vertices along the wrist."""
    p = array(body.data)
    edges = np.empty(len(body.data.edges) * 2, np.int32)
    body.data.edges.foreach_get("vertices", edges)
    edges = edges.reshape((-1, 2))
    return edges[(p[edges, 0] < -0.46).all(axis=1)]


def clearance(xyz, edges, frame):
    # Orthogonally project every hand edge to the plane of the grip and find its closest point.
    m = np.array(frame.inverted(), np.float32)
    co = xyz @ m[:3, :3].T + m[:3, 3]
    a, b = co[edges[:, 0]], co[edges[:, 1]]
    pairs = (a[:, 2] * b[:, 2] < 0) | (np.minimum(abs(a[:, 2]), abs(b[:, 2])) < 0.067)
    a, b = a[pairs], b[pairs]
    d = b - a
    t = np.clip(-(a[:, :2] * d[:, :2]).sum(1) / np.maximum((d[:, :2] ** 2).sum(1), 1e-14), 0.0, 1.0)
    q = a + d * t[:, None]
    q = q[np.abs(q[:, 2]) < 0.067]
    return float(np.min(np.linalg.norm(q[:, :2], axis=1)))


class WardrobeFit:
    """Test the imported linear weights at every sample, including non-key poses."""

    # Keep the vest and the wool panels separate: they are never visible together.
    PAIRS = (
        ("Coat", "Trousers"),
        ("ShirtVest", "Trousers"),
        ("Coat", "Gear"),
        ("Body", "Gear"),
        ("Bracers", "Gear"),
    )

    def __init__(self, parts):
        self.bindings = {}
        for part, slot in (
            ("Coat", "Drape"),
            ("Trousers", None),
            ("ShirtVest", "Vest"),
            ("Gear", "Horn"),
            ("Body", "Hands"),
            ("Bracers", None),
        ):
            ob = parts[part]
            ob.data.calc_loop_triangles()
            names = [m.name.split(".")[0].removeprefix("MAT_Huntsman_") for m in ob.data.materials]
            subset = [
                tuple(tri.vertices)
                for tri in ob.data.loop_triangles
                if (not slot or names[tri.material_index] == slot) and (part != "ShirtVest" or tri.center.z < 1.46)
            ]
            if not subset:
                raise RuntimeError(f"Empty surface for {part}/{slot}")
            ids, remapped = np.unique(np.asarray(subset, np.int32), return_inverse=True)
            self.bindings[part] = ob, ids, remapped.reshape(-1, 3).tolist()

    def intersections(self, depsgraph):
        current = {}
        for part, (ob, ids, triangles) in self.bindings.items():
            xyz = array(ob.evaluated_get(depsgraph).data)
            current[part] = BVHTree.FromPolygons(xyz[ids].tolist(), triangles, all_triangles=True)
        return {a + "-" + b: len(current[a].overlap(current[b])) for a, b in self.PAIRS}


def evaluate(scene, arm, parts, grip):
    arm.data.pose_position = "POSE"
    fit = WardrobeFit(parts)
    boot = parts["Boots"]
    body = parts["Body"]
    indices = array(boot.data)
    sole = [np.where((indices[:, 0] * s > 0) & (indices[:, 2] < DECK + 0.035))[0] for s in (-1, 1)]
    edge = grip_edges(body)
    hand = arm.pose.bones["hand_r"]
    proc = socket_frame(grip)
    proc.translation.z += DECK
    blade = array(parts["Axe"].data)
    bounds = {}
    actual = {}
    deg = bpy.context.evaluated_depsgraph_get()
    # Measure the lower envelope of the complete posed soles, including the toe joints.
    for name, meta in KEYS.items():
        act = bpy.data.actions["Anim_Huntsman_" + name]
        arm.animation_data.action = act
        arm.animation_data.action_slot = act.slots[0]
        if tuple(act.frame_range) != (0.0, float(meta["frames"])):
            raise AssertionError(act.frame_range[:])
        zmin = [1.0, 1.0]
        zmax = [-1.0, -1.0]
        max_radius = 0
        min_patch = 1000000
        min_grip = 1.0
        min_prop = 1.0
        worst = 0
        wrist = []
        intersections = {a + "-" + b: 0 for a, b in fit.PAIRS}
        previous = {}
        peak_turn = (0.0, "root", 0.0)
        for step in range(meta["frames"] * 2 + 1):
            frame = step * 0.5
            scene.frame_set(step // 2, subframe=0.5 if step % 2 else 0.0)
            for bone in arm.pose.bones:
                q = bone.matrix.to_quaternion()
                angle = float(np.degrees(q.rotation_difference(previous.get(bone.name, q)).angle))
                previous[bone.name] = q
                peak_turn = max(peak_turn, (round(min(angle, 360.0 - angle), 4), bone.name, frame))
            for pair, count in fit.intersections(deg).items():
                if count:
                    print(f"Overlap at {name} {frame}: {pair} = {count}", flush=True)
                intersections[pair] += count
            posed = array(boot.evaluated_get(deg).data)
            for j, ix in enumerate(sole):
                z = float(posed[ix, 2].min())
                min_patch = min(min_patch, int(np.count_nonzero(abs(posed[ix, 2] - DECK) < 0.0001)))
                zmin[j] = min(zmin[j], z)
                zmax[j] = max(zmax[j], z)
                max_radius = max(max_radius, float(np.linalg.norm(posed[ix, :2], axis=1).max()))
            socket = hand.matrix @ hand.bone.matrix_local.inverted() @ proc
            x = np.asarray(socket)
            min_prop = min(min_prop, float((blade @ x[2, :3]).min() + x[2, 3]))
            verts = array(body.evaluated_get(deg).data)
            distance = clearance(verts, edge, socket)
            if distance < min_grip:
                min_grip, worst = distance, frame
            if not step % 2:
                wrist.append(list(socket.translation))
            if name == "Idle" and frame == 15:
                for key, ob in parts.items():
                    if key == "Axe":
                        v = blade @ x[:3, :3].T + x[:3, 3]
                    else:
                        v = array(ob.evaluated_get(deg).data)
                    bounds[key] = np.array([v.min(0), v.max(0)]).round(6).tolist()
        info = dict(
            frames=meta["frames"],
            samples=meta["frames"] + 1,
            sole_min_cm=[round(z * 100, 5) for z in zmin],
            sole_max_cm=[round(z * 100, 5) for z in zmax],
            max_sole_radius_cm=round(max_radius * 100, 3),
            prop_min_z_cm=round(min_prop * 100, 3),
            grip_edge_clearance_mm=round((min_grip - (grip["radius_m"] - 0.0005)) * 1000, 4),
            closest_frame=worst,
            max_grip_step_cm=round(float(np.linalg.norm(np.diff(wrist, axis=0), axis=1).max()) * 100, 4),
        )
        info["min_grounded_vertices_per_boot"] = min_patch
        info["half_frames_checked"] = meta["frames"]
        info["max_half_step_deg_bone_frame"] = peak_turn
        info["triangle_intersections"] = intersections
        actual[name] = info
        print(name, info, flush=True)
    return actual, bounds


def audit(arm, parts):
    grip = json.loads((BASE / "contract/grip.json").read_text())
    cloth = json.loads((WORK / "cloth_metrics.json").read_text())
    lm = json.loads((BASE / "contract/landmarks.json").read_text())
    groom = json.loads((WORK / "groom_metrics.json").read_text())
    problems = []

    def need(ok, msg):
        if not ok:
            problems.append(msg)

    names = arm.data.bones.keys()
    need(len(names) == 69 and names[0] == "root" and "eye_l" in names and "eye_r" in names, "skeleton")
    need(sum(k.split("_")[0] in ["thumb", "index", "middle", "ring", "pinky"] for k in names) == 30, "finger count")
    need(
        lm["collar"]["vertices"] == 92 and lm["collar"]["non_manifold"] == lm["collar"]["open_edges"] == 0,
        "collar weld",
    )
    need(1.825 <= lm["target_height_m"] <= 1.855, "height")
    need(set(parts) == {m["id"] for m in DATA["modules"]}, "wardrobe manifest")
    need(groom["atlas"] == [2048, 2048] and min(groom["guides"].values()) > 0, "hair guides")
    need(
        not cloth["post_clamp_smoothing"]
        and cloth["solidify_offset"] == 1.0
        and all(i >= v for i, v in zip(cloth["min_idle_body_clearance_mm"], (7, 11.5))),
        "cloth clearance",
    )
    need(bpy.context.scene.render.fps == 24, "fps")
    meshes = {}
    for key, ob in parts.items():
        v = mesh_details(ob, arm)
        meshes[ob.name] = v
        need(v["polys"] > 0 and v["uv_layers"] and v["materials"], f"{key} missing mesh data")
        for problem in ("nan_verts", "ngons", "nonfinite_uv", "zero_weight_verts", "invalid_bone_groups"):
            need(v.get(problem, 0) == 0, key + " " + problem)
        need(v.get("max_bone_influences", 0) <= 4 and v.get("maximum_weight_error", 0) < 0.001, key + " weights")
        if key not in ("Body", "HairUnderCap", "HairBare", "Beard"):
            need(set(v["materials"]) <= FINISHES.keys(), f"{key} unknown finish {v['materials']}")
    ped = meshes[parts["Pedestal"].name]
    need(ped["min_z_cm"] == 0 and ped["max_z_cm"] == 21 and ped["triangles"] <= 2500, "slate")
    action = bpy.data.actions["Anim_Huntsman_LungeAttack"]
    need(action.pose_markers["US08ContactAnimNotify"].frame == 7, "contact")
    actual, bounds = evaluate(bpy.context.scene, arm, parts, grip)
    for k, clip in actual.items():
        need(clip["min_grounded_vertices_per_boot"] >= 6, k + " foot contact patch")
        need(
            clip["max_sole_radius_cm"] <= SAFE_RADIUS * 100
            and all(abs(z - 21.0) < 0.01 for z in clip["sole_min_cm"] + clip["sole_max_cm"]),
            k + " deck",
        )
        need(clip["max_half_step_deg_bone_frame"][0] < 25.0, k + " discontinuous pose")
        need(clip["grip_edge_clearance_mm"] >= 0, k + " grip penetration")
        need(clip["prop_min_z_cm"] > 21.0, k + " prop through deck")
        need(not any(clip["triangle_intersections"].values()), k + " garment penetration")
    tops = {k: max(b[1][2] for name, b in bounds.items() if name not in hidden(k)) * 100 for k in DATA["skins"]}
    top = round(tops["classic"], 3)
    scale = DATA["budgetUU"] / top
    scaled = {k: round(t * scale, 4) for k, t in tops.items()}
    need(all(DATA["budgetMinUU"] <= v <= DATA["budgetMaxUU"] for v in scaled.values()), "board scale")
    result = dict(
        status="FAIL" if problems else "PASS",
        p0=len(problems),
        blockers=problems,
        armature_name=arm.name,
        bones_count=len(names),
        root_bone_0=names[0],
        meshes=meshes,
        bounds_top_uu=top,
        scale=scale,
        scaled_top_uu=scaled,
        anatomy_height_m=lm["target_height_m"],
        seam=lm["collar"],
        cloth=cloth,
        grip=grip,
        actions=actual,
        bounds_m=bounds,
    )
    (WORK / "blend_qa_audit.json").write_text(json.dumps(result, indent=2))
    if problems:
        raise RuntimeError(problems)
    print("Huntsman Blender audit PASS", scaled, flush=True)
    return result
