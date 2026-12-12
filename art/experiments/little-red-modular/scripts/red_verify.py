"""Check actual evaluated surfaces, rendered material slots and sampled sole contacts."""

import bpy
import sys
import json
from math import degrees
from mathutils import Vector
import numpy as np
from mathutils.bvhtree import BVHTree
from red_design import CLIPS, ROOT, SLOTS, SPEC, MESH
from red_cloth import positions
from red_hands import GripAudit, prop_xf

WORK = ROOT / "work"


def triangle_quality(me, xyz):
    # Check the triangles Blender actually hands to FBX, including the
    # sidewalls of the cloth shells, rolled hems, trim and hair cards.
    size = len(me.loop_triangles)
    idx = np.empty((size, 3), np.int32)
    me.loop_triangles.foreach_get("vertices", idx.ravel())
    q = xyz.astype(np.float64)[idx]
    a = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
    area = np.linalg.norm(a, axis=1) * 500000.0
    duplicate = size - len(np.unique(np.sort(idx, axis=1), axis=0))
    uv = np.empty((len(me.loops), 2), np.float32)
    me.uv_layers.active.data.foreach_get("uv", uv.ravel())
    me.loop_triangles.foreach_get("loops", idx.ravel())
    verts = uv.astype(np.float64)[idx]
    x, y = verts[:, 1] - verts[:, 0], verts[:, 2] - verts[:, 0]
    jacobian = x[:, 0] * y[:, 1] - x[:, 1] * y[:, 0]
    return dict(
        min_triangle_mm2=float(np.min(area)),
        degenerate_triangles=int((area < 1e-12).sum()),
        duplicate_triangles=int(duplicate),
        invalid_uv_triangles=int((~np.isfinite(jacobian) | (abs(jacobian) < 1.0e-14)).sum()),
    )


def audit(rig, sk, static, vfx):
    issues = []

    def check(ok, detail):
        if not ok:
            issues.append(detail)

    report = {"hero": "LittleRed", "p0_failures": issues, "meshes": {}, "clips": {}}
    check(rig.data.bones[0].name == "root" and len(rig.data.bones) == 69, "skeleton")
    fingers = [
        f"{finger}_0{n}_{side}"
        for side in ("l", "r")
        for finger in ("thumb", "index", "middle", "ring", "pinky")
        for n in range(1, 4)
    ]
    check(all(b in rig.data.bones for b in fingers), "finger chain")
    check(all(b in rig.data.bones for b in ("eye_l", "eye_r")), "eye bones")
    report["bones"] = len(rig.data.bones)
    report["finger_bones"] = sum(b in rig.data.bones for b in fingers)
    body = sk["Body"]
    report["collar_pairs"] = body["seam_pairs"]
    check(report["collar_pairs"] == 92, "neck weld")
    # Verify the actual head/torso boundary after joining the eyes, rather than relying on a counter.
    import bmesh

    bm = bmesh.new()
    bm.from_mesh(body.data)
    edges = [e for e in bm.edges if {f.material_index for f in e.link_faces} == {0, 1}]
    check(
        len(edges) == 92 and all(e.is_manifold and all(v.is_manifold for v in e.verts) for e in edges),
        f"non-manifold collar after assembly ({len(edges)})",
    )
    bm.free()
    for key, o in {**sk, **static, **{x.name: x for x in vfx}}.items():
        me = o.data
        m = {
            "vertices": len(me.vertices),
            "tris": sum(len(p.vertices) - 2 for p in me.polygons),
            "ngons": sum(len(p.vertices) > 4 for p in me.polygons),
            "non_finite": int((~np.isfinite(positions(o))).sum()),
            "zero_weight": 0,
            "slots": [x.name for x in me.materials],
        }
        if key in SLOTS:
            m.update(triangle_quality(me, positions(o)))
            for metric in ("degenerate_triangles", "duplicate_triangles", "invalid_uv_triangles"):
                check(m[metric] == 0, f"{key} {metric}: {m[metric]}")
            check(len(m["slots"]) == len(SLOTS[key]), f"{key} material slots")
            check(
                {p.material_index for p in me.polygons} == set(range(len(m["slots"]))),
                f"{key} unused material",
            )
        if key in sk:
            allowed = {g.index for g in o.vertex_groups if g.name in rig.data.bones}
            check(len(allowed) == len(o.vertex_groups), f"{key} invalid vertex groups")
            m["zero_weight"] = sum(
                sum(g.weight for g in v.groups if g.group in allowed) < 0.001 for v in me.vertices
            )
            check(
                any(
                    mod.type == "ARMATURE" and mod.object == rig and not mod.use_deform_preserve_volume
                    for mod in o.modifiers
                ),
                f"{key} missing LBS",
            )
        check(
            m["tris"] > 0 and m["ngons"] == 0 and m["non_finite"] == 0 and m["zero_weight"] == 0,
            key + " topology",
        )
        report["meshes"][o.name] = m
    sys.path.insert(0, str(ROOT.parents[2] / "tools/art/acceptance"))
    from metahuman_budget import evaluate

    profile = evaluate(SPEC, report["meshes"])
    report["triangles_by_skin"] = profile["triangles_by_skin"]
    report["budget"] = profile
    base = positions(static["Pedestal"])
    top = base[:, 2].max()
    check(
        abs(top - 0.21) < 1e-5
        and abs(base[:, 2].min()) < 1e-5
        and report["meshes"][MESH["Pedestal"]]["tris"] <= profile["base_tris_max"],
        "pedestal dimensions or complexity",
    )
    report["pedestal_z_cm"] = [round(float(x) * 100, 4) for x in (base[:, 2].min(), top)]
    scene = bpy.context.scene
    check(scene.render.fps == 24 and scene.render.fps_base == 1, "fps")
    sockets = json.loads((ROOT / "export/fbx/sockets_ue5.json").read_bytes())
    grips = GripAudit(body, static, sockets)
    costume = ("Cape", "Skirt", "Apron", "Bodice", "Blouse", "Hood", "Boots", "WolfTrim")
    cloth_pairs = (
        ("Cape", "Body"),
        ("Cape", "Skirt"),
        ("Cape", "Bodice"),
        ("Cape", "Apron"),
        ("Apron", "Skirt"),
        ("Skirt", "Body"),
        ("Apron", "Body"),
        ("SkirtOuter", "Petticoat"),
        ("Apron", "Bodice"),
        ("Hood", "Body"),
        ("Cape", "Blouse"),
        ("Boots", "Skirt"),
        ("Boots", "Cape"),
        ("Boots", "ExposedSkin"),
        ("Bodice", "ExposedSkin"),
        ("WolfTrim", "Blouse"),
        ("WolfTrim", "Body"),
        ("WolfTrim", "Skirt"),
    )
    # Keep the tie clear of both grooms and the blouse, even where their parent garments are stitched.
    # Run both alternative grooms even if one is hidden in the start-up pose.
    hair = ("HairBare", "HairUnderHood")
    for name in (*hair, "WolfTrim"):
        sk[name].hide_set(False)
    cloth_pairs += (
        ("HairBare", "Blouse"),
        ("HairBare", "NeckAndArms"),
        ("HairUnderHood", "Blouse"),
        ("HairUnderHood", "Hood"),
        ("HairUnderHood", "Cape"),
        ("HairUnderHood", "WolfTrim"),
        ("HairUnderHood", "NeckAndArms"),
        ("FreeSleeve", "ArmSkin"),
        ("WaistRibbon", "ApronPanel"),
        ("BraidTie", "Blouse"),
        ("HairBare", "Bodice"),
        ("HairUnderHood", "Bodice"),
        ("HairBare", "EyeSurface"),
        ("HairUnderHood", "EyeSurface"),
        ("Basket", "Axe"),
    )
    prop_pairs = tuple((k, b) for k in SPEC["sockets"] for b in (*costume, *hair, "Body"))
    braid = sk["Bodice"].data
    tie_faces = [
        t.vertices[:]
        for t in braid.loop_triangles
        if SLOTS["Bodice"][t.material_index] in ("Brass", "Belt")
        and min(braid.vertices[i].co.z for i in t.vertices) > 1.48
    ]
    globes = [t.vertices[:] for t in body.data.loop_triangles if SLOTS["Body"][t.material_index] == "Eye"]
    check(len(tie_faces) == 792 and len(globes) == 1440, "plait ring or eye surface missing")
    apron_layers = {
        name: [t.vertices[:] for t in sk["Apron"].data.loop_triangles if t.material_index == slot]
        for name, slot in [("WaistRibbon", 3), ("ApronPanel", 0)]
    }
    check(all(len(geo) > 500 for geo in apron_layers.values()), "missing apron or bow")
    report["collision_pairs"] = list(cloth_pairs + prop_pairs)
    prop_faces = {k: [t.vertices[:] for t in static[k].data.loop_triangles] for k in SPEC["sockets"]}
    # The base mesh stays editable behind close-fit garments. Use the same
    # exposed skin slots as the three runtime costumes for boots and bodice.
    exposed = [
        tri.vertices[:]
        for tri in body.data.loop_triangles
        if SLOTS["Body"][tri.material_index] in {"Head", "Body", "Hands"}
    ]
    check(len(exposed) > 0, "exposed MetaHuman skin")
    outside = min(abs(rig.data.bones["upperarm_" + side].head_local.x) for side in "rl")
    neck_and_arms = [
        tri.vertices[:]
        for tri in body.data.loop_triangles
        if SLOTS["Body"][tri.material_index] in {"Body", "Hands"}
    ]
    arm_skin = [tri for tri in neck_and_arms if any(abs(body.data.vertices[i].co.x) > outside for i in tri)]
    blouse = sk["Blouse"].data
    fabric = blouse.attributes["free_fabric"]
    outer = [tri.vertices[:] for tri in blouse.loop_triangles if fabric.data[tri.polygon_index].value]
    check(len(outer) > 10000 and len(arm_skin) > 1000, "missing free sleeve or exposed arms")
    # Test the lining separately. The rolled piping is sewn to its own layer.
    layers = {
        key: [tri.vertices[:] for tri in sk["Skirt"].data.loop_triangles if tri.material_index in slots]
        for key, slots in (("SkirtOuter", (0, 2)), ("Petticoat", (1,)))
    }
    check(all(layers.values()), "separate skirt layers")
    for clip, cfg in CLIPS.items():
        act = bpy.data.actions["Anim_LittleRed_" + clip]
        rig.animation_data.action = act
        check(tuple(act.frame_range) == (0, cfg["frames"]), clip + " frame range")
        mm = []
        radius = []
        bend = {s: [] for s in ("l", "r")}
        cloth_min = {name: 1e3 for name in ("Skirt", "Cape", "Apron", "Axe", "Basket")}
        intersections = {}
        pose0 = None
        last_head = None
        head_increments = []
        for f in range(cfg["frames"] + 1):
            scene.frame_set(f)
            deps = bpy.context.evaluated_depsgraph_get()
            skin_xyz = positions(body.evaluated_get(deps))
            grips.sample(rig, skin_xyz)
            # Independent armature readback after key generation and pedestal placement.
            bones = rig.evaluated_get(deps).pose.bones
            head = bones["head"].matrix.to_quaternion()
            if last_head is not None:
                delta = degrees(head.rotation_difference(last_head).angle)
                head_increments.append(min(delta, 360 - delta))
            last_head = head
            for side in bend:
                suffix = "_" + side
                hand = bones["hand" + suffix].head
                fore = hand - bones["lowerarm" + suffix].head
                palm = (
                    sum(
                        (bones[f + "_01" + suffix].head for f in ("index", "middle", "ring", "pinky")),
                        Vector(),
                    )
                    / 4
                )
                bend[side].append(degrees(fore.angle(palm - hand)))
            for name in ("Skirt", "Cape", "Apron"):
                zmin = positions(sk[name].evaluated_get(deps))[:, 2].min()
                cloth_min[name] = min(cloth_min[name], float(zmin - top) * 1000)
            pts = positions(sk["Boots"].evaluated_get(deps))
            mm.append([float(q[:, 2].min() - top) * 1000 for q in (pts[pts[:, 0] < 0], pts[pts[:, 0] > 0])])
            zone = pts[pts[:, 2] < 0.225]
            radius.append(float(np.linalg.norm(zone[:, :2], axis=1).max()))
            if cfg["loop"] and f in (0, cfg["frames"]):
                pose = np.array([b.matrix[:] for b in rig.pose.bones])
                if f == 0:
                    pose0 = pose
                else:
                    check(np.allclose(pose, pose0, atol=0.0001), clip + " loop jump")
            if clip == "Idle" and f == 15:
                maxz = max(
                    float(positions(sk[k].evaluated_get(deps))[:, 2].max())
                    for k in ("Hood", "HairBare", "Body")
                )
                report["bounds_top_uu"] = round(maxz * 100, 4)
                report["modular_scale"] = round(SPEC["budgetUU"] / (maxz * 100), 8)
                check(
                    SPEC["budgetMinUU"] <= report["modular_scale"] * maxz * 100 <= SPEC["budgetMaxUU"],
                    "budget",
                )
            # LBS evaluated by Blender, with real thickness and the joined edging present.
            trees = {k: BVHTree.FromObject(sk[k], deps) for k in (*costume, *hair, "Body")}
            trees["ExposedSkin"] = BVHTree.FromPolygons(skin_xyz.tolist(), exposed, all_triangles=True)
            trees["ArmSkin"] = BVHTree.FromPolygons(skin_xyz.tolist(), arm_skin, all_triangles=True)
            trees["NeckAndArms"] = BVHTree.FromPolygons(
                skin_xyz.tolist(), neck_and_arms, all_triangles=True
            )
            trees["FreeSleeve"] = BVHTree.FromPolygons(
                positions(sk["Blouse"].evaluated_get(deps)).tolist(), outer, all_triangles=True
            )
            trees["EyeSurface"] = BVHTree.FromPolygons(skin_xyz.tolist(), globes, all_triangles=True)
            trees["BraidTie"] = BVHTree.FromPolygons(
                positions(sk["Bodice"].evaluated_get(deps)).tolist(), tie_faces, all_triangles=True
            )
            apron_points = positions(sk["Apron"].evaluated_get(deps)).tolist()
            for name, faces in apron_layers.items():
                trees[name] = BVHTree.FromPolygons(apron_points, faces, all_triangles=True)
            skirt_points = positions(sk["Skirt"].evaluated_get(deps)).tolist()
            for name, faces in layers.items():
                trees[name] = BVHTree.FromPolygons(skirt_points, faces, all_triangles=True)
            for key, data in SPEC["sockets"].items():
                transform = prop_xf(rig, sockets[data["socket"]])
                points = [transform @ v.co for v in static[key].data.vertices]
                cloth_min[key] = min(cloth_min[key], float(min(v.z for v in points) - top) * 1000)
                trees[key] = BVHTree.FromPolygons(points, prop_faces[key], all_triangles=True)
            for a, b in cloth_pairs + prop_pairs:
                n = len(trees[a].overlap(trees[b]))
                if n:
                    intersections.setdefault(a + "_" + b, {})[str(f)] = n
        record = {
            "samples": len(mm),
            "peak_head_turn_deg_per_frame": round(max(head_increments), 4),
            "max_sole_error_mm": round(float(np.abs(mm).max()), 5),
            "max_footprint_cm": round(max(radius) * 100, 5),
            "surface_intersections": intersections,
            "wrist_axis_max_deg": {side: round(max(values), 4) for side, values in bend.items()},
            "lowest_above_plinth_mm": {key: round(x, 3) for key, x in cloth_min.items()},
        }
        report["clips"][clip] = record
        check(record["max_sole_error_mm"] < 0.1 and max(radius) < 0.50, clip + " boot contact")
        check(not intersections, clip + " visible cloth collision")
        if clip == "Idle":
            check(max(head_increments) < 2.0, "Idle head snap")
        check(all(max(vals) < 24.02 for vals in bend.values()), clip + " wrist axis")
        check(min(cloth_min.values()) >= 0, clip + " below plinth")
        print("Check", clip, str(record)[:550], flush=True)
    rig.animation_data.action = bpy.data.actions["Anim_LittleRed_Idle"]
    scene.frame_set(15)
    report["grips"] = grips.report
    for key, data in grips.report.items():
        check(data["samples"] == sum(c["frames"] + 1 for c in CLIPS.values()), key + " samples")
        check(
            data["prop_overlap_pairs"] == 0 and data["interdigital_overlap_pairs"] == 0, key + " clipping"
        )
        check(max(data["max_contact_gap_mm"].values()) < 2.0, key + " disconnected fingertip")
    print("Grip samples", grips.report, flush=True)
    report["cloth"] = json.loads((WORK / "cloth_report.json").read_text())
    report["hair"] = json.loads((WORK / "hair_report.json").read_text())
    check(report["hair"]["generated_guides"] >= 250, "hair curves")
    check(all(p["mean_displacement_mm"] > 0 for p in report["cloth"].values()), "cloth displacement")
    check(set(report["cloth"]) == {"back", "mantle", "hood"}, "cloth panels")
    check(all(p["self_collision"] for p in report["cloth"].values()), "cloth self-collision off")
    check(len(list((ROOT / "textures").glob("T_LittleRed_*.png"))) >= 40, "textures")
    report["status"] = "PASS" if not issues else "REWORK"
    report["p0_count"] = len(issues)
    print("Audit", issues, flush=True)
    return report
