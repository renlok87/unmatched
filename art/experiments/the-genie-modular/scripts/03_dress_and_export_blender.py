"""Dress the animated TheGenie, sample the deck and export FBXs in cm."""

import sys
import os
import math
from math import sin, cos
import json
import random
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector as V, Matrix
from mathutils.bvhtree import BVHTree

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path[:0] = [
    str(HERE),
    str(REPO / "tools/art/modular-swarm"),
    str(REPO / ".agents/skills/character-model-polish/scripts"),
]
from core.env_bootstrap import bootstrap

bootstrap()
import modular_common_blender as common
from thegenie_mesh import Mesh, TAU, SPEC, WORK, ROOT, Z
from thegenie_regalia import lamp, vapour, adorn, dress, MOUTH
from thegenie_surface import textiles, relief_occlusion

sys.path.insert(0, str(REPO / "tools/art/acceptance"))
from metahuman_budget import evaluate

FBX = ROOT / "export/fbx"
DECK = 0.210
LIFT = DECK + 0.110
CLIPS = SPEC["animation_library"]["clips"]


def pedestal():
    m = Mesh("Pedestal")
    for bottom, top, radius in [(0, 0.108, 0.555), (0.108, 0.21, 0.538)]:
        # Both slabs have a shallow chamfer and a darker cut at their joint.
        section = [
            (radius - 0.009, bottom),
            (radius, bottom + 0.008),
            (radius, top - 0.009),
            (radius - 0.009, top),
        ]

        def side(a, t):
            r, z = section[round(3 * t)]
            return V((r * math.sin(TAU * a), -r * math.cos(TAU * a), z))

        rings = m.grid(96, 3, side, "Slate", True, uvscale=(4, 0.23))
        for row, level in [(rings[0], bottom), (rings[-1], top)]:
            center = m.point(Z * level)
            for i, j in zip(row, row[1:] + row[:1]):
                m.face((i, j, center), "Slate", [(m.v[k].x + 0.51, m.v[k].y + 0.51) for k in (i, j, center)])
    ped = m.make()
    for f in ped.data.polygons:
        if len(f.vertices) == 3:
            f.use_smooth = False
    return ped


def effects():
    rng = random.Random(1807)
    for effect in ("Pulse", "Ash"):
        m = Mesh(effect)
        if effect == "Pulse":
            for j in range(3):
                ring = [
                    V(
                        (
                            0.144 * math.cos(t),
                            0.069 * math.sin(t + j * 2),
                            0.144 * math.sin(t) + 0.048 * math.sin(t + j * 2),
                        )
                    )
                    for t in (TAU * k / 100 for k in range(100))
                ]
                m.tube(ring, lambda t: 0.00215 + 0.00142 * sin(6 * TAU * t + j), effect, 7, True)
            for j in range(7):
                arc = []
                for k in range(32):
                    t = k / 31
                    a = j * TAU / 7 + t * 3.8
                    r = 0.027 + 0.103 * t
                    arc.append(V((r * math.cos(a), 0.066 * math.sin(t * TAU + j), r * math.sin(a))))
                m.tube(arc, lambda t: 0.0016 + 0.007 * (1 - t) ** 1.43, effect, 7)
            # Thick plasma streamers spiral out of the central sphere at
            # different depths. The radial size tapers along the curved path.
            for j in range(5):

                def corona(t):
                    az = j * TAU / 5 + 4.37 * t + 0.21 * sin(2 * j + 7 * t)
                    radius = 0.011 + 0.147 * t**1.15
                    return V(
                        (radius * cos(az), 0.083 * sin(5 * t + 1.4 * j) * sin(t * math.pi), radius * sin(az))
                    )

                m.tube(
                    [corona(i / 51) for i in range(52)],
                    lambda t: 0.0006 + 0.015 * (1 - t) ** 0.81 * (0.71 + 0.28 * sin(t * 18 + j)),
                    effect,
                    9,
                )
            m.bead(V(), 0.047, effect, 36, 18)
            for j in range(21):

                def streamer(t):
                    angle = j * TAU / 21 + 1.34 * t - 0.2 * sin(11 * t + 0.74 * j)
                    r = 0.042 + 0.132 * t + 0.03 * sin(4 * t + j)
                    return V((r * cos(angle), 0.074 * sin(t * TAU + j), r * sin(angle)))

                m.tube([streamer(k / 26) for k in range(27)], lambda t: 0.0033 * (1 - 0.94 * t), effect, 6)
            # Fine filaments cross a shower of detached, ballistic flecks.
            for i in range(82):
                a = rng.gauss(0.68 if i % 3 else 2.84, 0.59)
                ray = V((math.cos(a), rng.uniform(-0.54, 0.54), math.sin(a)))
                start = rng.random() ** 1.3 * 0.254
                length = rng.uniform(0.045, 0.191) if i % 7 == 0 else rng.uniform(0.007, 0.054)
                bend = rng.uniform(0.39, 1.33)

                def pos(t):
                    d = start + t * length
                    return ray * d - Z * (d * d * bend)

                size = rng.uniform(0.00095, 0.00365)
                m.tube([pos(t / 5) for t in range(6)], lambda t: size * (0.085 + 0.915 * t), effect, 5)
            for i in range(38):
                p = V((rng.gauss(0, 0.019), rng.gauss(0, 0.018), rng.gauss(0, 0.021)))
                m.bead(p, (0.004, 0.006, 0.005), effect, 6, 4)
            m.bead(V(), 0.265, "Aura", 64, 32)
        else:
            for i in range(342):
                h = rng.random() ** 0.78
                z = 0.008 + rng.uniform(0, 0.018) if i % 5 == 0 else 0.92 * h
                angle = rng.random() * TAU
                length = rng.uniform(0.08, 0.41) * (0.92 + 0.34 * z)
                p = V((math.sin(angle) * length, math.cos(angle) * length, z))
                size = rng.uniform(0.0016, 0.0067)
                if i % 8 == 1:
                    m.tube(
                        [p, p + Z * 0.008, p + Z * 0.022 + V((0.007, -0.004, 0))],
                        lambda t: size * (1 - 0.93 * t),
                        effect,
                        5,
                    )
                else:
                    m.bead(p, (size, size * 0.87, size * 1.33), effect, 5, 4)
        m.make()


def lift(arm, meshes):
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    bones = arm.data.edit_bones
    snapshot = {b.name: (b.head.copy(), b.tail.copy()) for b in bones}
    for b in bones:
        if b.name != "root":
            a, c = snapshot[b.name]
            b.head, b.tail = a + LIFT * Z, c + LIFT * Z
    bpy.ops.object.mode_set(mode="OBJECT")
    for ob in meshes:
        ob.data.transform(Matrix.Translation(Z * LIFT))
        ob.data.update()
    bpy.context.view_layer.update()


def write_sockets():
    specs = json.loads((WORK / "sockets.json").read_text())
    sockets = {}
    for item in SPEC["modules"]:
        if item["mode"] == "socket":
            data = specs[item["id"]]
            data["world_rest_pos_m"][2] += LIFT
            sockets[item["socket"]] = data
    (FBX / "sockets_ue5.json").write_text(json.dumps(sockets, indent=2))
    return sockets


def check_mesh(ob, arm):
    mesh = ob.data
    co = np.empty(len(mesh.vertices) * 3, dtype=np.float32)
    mesh.vertices.foreach_get("co", co)
    assert np.isfinite(co).all()
    tris = sum(len(p.vertices) - 2 for p in mesh.polygons)
    ngons = sum(len(p.vertices) > 4 for p in mesh.polygons)
    zero = bad = 0
    if ob.name.startswith("SK_"):
        groups = {g.index: g.name for g in ob.vertex_groups}
        names = set(arm.data.bones.keys())
        for v in mesh.vertices:
            zero += int(sum(g.weight for g in v.groups) < 0.001)
            bad += sum(groups[g.group] not in names for g in v.groups)
        assert ob.find_armature() == arm
    slots = [m.name for m in mesh.materials]
    assert mesh.uv_layers and set(range(len(slots))) == {p.material_index for p in mesh.polygons}, (
        ob.name,
        slots,
    )
    assert not (ngons or zero or bad), (ob.name, ngons, zero, bad)
    return dict(
        slots=slots, tris=tris, verts=len(mesh.vertices), ngons=ngons, nan=0, zero_weight=zero, invalid=bad
    )


def points(ob):
    ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
    xyz = np.empty((len(ev.data.vertices), 3), dtype=np.float32)
    ev.data.vertices.foreach_get("co", xyz.ravel())
    return xyz


def silhouette(body):
    # Remove lower-body triangles at the sash, leaving the welded neck untouched.
    import bmesh

    mesh = body.data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    ids = [v for v in bm.verts if v.co.z < 1.105 and abs(v.co.x) < 0.32]
    bmesh.ops.delete(bm, geom=ids, context="VERTS")
    bm.to_mesh(mesh)
    bm.free()
    for i in reversed(range(len(mesh.materials))):
        if not any(p.material_index == i for p in mesh.polygons):
            mesh.materials.pop(index=i)
    mesh.update()
    assert min(v.co.z for v in mesh.vertices) > 0.79
    print("Torso materials", list(mesh.materials), flush=True)


def drape_beard(fork):
    # Long chin locks trail the turn of the head. Blend the tips toward
    # the chest frame so a downturned face never drives them into the ribs.
    jaw = fork.vertex_groups["head"]
    spine = fork.vertex_groups.new(name="spine_03")
    for vert in fork.data.vertices:
        p = vert.co
        if p.y < -0.114 and p.z < (1.712 + LIFT):
            t = min(1.0, ((1.712 + LIFT) - p.z) / 0.099)
            w = t * t * (3.0 - 2.0 * t)
            jaw.add([vert.index], 1.0 - w, "REPLACE")
            spine.add([vert.index], w, "REPLACE")
    bpy.context.view_layer.update()


def live(arm, body, props, *, board=False):
    scene = bpy.context.scene
    joint_names = [p.name for p in arm.pose.bones]
    traces = {}
    results = {}
    sash = bpy.data.objects["SK_TheGenie_Sash"]
    cloud = bpy.data.objects["SK_TheGenie_Vortex"]
    faces = [
        tuple(p.vertices)
        for p in body.data.polygons
        if max(body.data.vertices[i].co.z for i in p.vertices) < 1.36 + LIFT
        and max(abs(body.data.vertices[i].co.x) for i in p.vertices) < 0.235
    ]
    # The guarding fists move in front of the cheeks. Use the anatomical
    # material partitions so the wrist boundary cannot register as a hit.
    body_slots = [mat.name.split(".")[0].rsplit("_", 1)[-1] for mat in body.data.materials]

    def section(key):
        selected = [tuple(p.vertices) for p in body.data.polygons if body_slots[p.material_index] == key]
        assert selected, key
        indices, inverse = np.unique(np.asarray(selected).ravel(), return_inverse=True)
        return indices, inverse.reshape(-1, 3)

    hand_ids, hand_faces = section("Hands")
    head_ids, head_faces = section("Head")
    chest_ids, chest_faces = section("Body")
    beard = bpy.data.objects["SK_TheGenie_CourtHair"]
    fork_faces = [
        tuple(p.vertices) for p in beard.data.polygons if p.center.y < -0.114 and p.center.z < 1.746 + LIFT
    ]
    assert len(fork_faces) > (100 if board else 7000)
    fork_ids, compressed = np.unique(np.asarray(fork_faces).ravel(), return_inverse=True)
    fork_faces = compressed.reshape(-1, len(fork_faces[0])).tolist()
    cloth_faces = [tuple(p.vertices) for p in sash.data.polygons]
    vest = bpy.data.objects["SK_TheGenie_Vest"]
    outfits = [vest, bpy.data.objects["SK_TheGenie_Tassels"], bpy.data.objects["SK_TheGenie_Mantle"]]
    garment_faces = []
    offset = 0
    for part in outfits:
        garment_faces.extend(tuple(i + offset for i in p.vertices) for p in part.data.polygons)
        offset += len(part.data.vertices)
    cloud.data.calc_loop_triangles()
    smoke_faces = np.array([tuple(tri.vertices) for tri in cloud.data.loop_triangles], np.int32)
    assert len(smoke_faces) > (4000 if board else 100000)

    # Test the whole vest and both sets of belt tails against the plume at once.
    def coat_contacts(smoke):
        pts = np.concatenate([points(item) for item in outfits])
        lo = np.min(pts, axis=0)
        hi = np.max(pts, axis=0)
        # Skipping triangles wholly below the lowest point of the garment is exact.
        ids = smoke_faces[(smoke[:, 2] >= lo[2])[smoke_faces].any(axis=1)]
        coords = smoke[ids]
        inside = np.logical_and(coords.max(axis=1) >= lo, coords.min(axis=1) <= hi).all(axis=1)
        ids = ids[inside]
        if not len(ids):
            return 0
        ref, inv = np.unique(ids.ravel(), return_inverse=True)
        smoke_tree = BVHTree.FromPolygons(smoke[ref], inv.reshape(-1, 3), all_triangles=True)
        hits = smoke_tree.overlap(BVHTree.FromPolygons(pts, garment_faces))
        n = len(vest.data.polygons)
        counts = np.zeros(3, dtype=np.int64)
        if hits:
            cutoff = n + len(outfits[1].data.polygons)
            for _, face in hits:
                counts[0 if face < n else (1 if face < cutoff else 2)] += 1
        return counts

    base = next(o for o in props if o.name.endswith("_Lamp"))
    for clip, cfg in CLIPS.items():
        action = bpy.data.actions["Anim_TheGenie_" + clip]
        arm.animation_data.action = action
        n = cfg["frames"]
        assert int(action.frame_range[1]) == n
        samples = traces[clip] = []
        hand_hits = 0
        fork_hits = 0
        collisions = 0
        coat_hits = np.zeros(3, dtype=np.int64)
        zerr = 0
        drift = 0
        distance = 1
        for i in range(n + 1):
            scene.frame_set(i)
            bones = arm.pose.bones
            samples.append([[round(x * 100, 5) for x in bones[k].head] for k in joint_names])
            deck = base.matrix_world.translation
            zerr = max(zerr, abs(deck.z - DECK))
            plume = points(cloud)
            coat_hits += coat_contacts(plume)
            gap = np.linalg.norm(plume - (np.array(MOUTH) + [0, 0, LIFT]), axis=1).min()
            drift = max(drift, gap)
            coords = points(body)
            hands = BVHTree.FromPolygons(coords[hand_ids], hand_faces, all_triangles=True)
            head = BVHTree.FromPolygons(coords[head_ids], head_faces, all_triangles=True)
            hand_hits += len(hands.overlap(head))
            face_fur = BVHTree.FromPolygons(points(beard)[fork_ids], fork_faces)
            chest = BVHTree.FromPolygons(coords[chest_ids], chest_faces, all_triangles=True)
            fork_hits += len(face_fur.overlap(hands)) + len(face_fur.overlap(chest))
            skin = BVHTree.FromPolygons(coords, faces, all_triangles=True)
            cloth = points(sash)
            collisions += len(skin.overlap(BVHTree.FromPolygons(cloth, cloth_faces)))
            if clip == "Idle" and i == 15:
                distance = min(skin.find_nearest(p)[3] for p in cloth)
        r = results[clip] = dict(
            samples=len(samples),
            max_prop_drift_cm=round(zerr * 100, 5),
            spout_gap_mm=round(drift * 1000, 4),
            sash_intersections=collisions,
            hands_head_intersections=hand_hits,
            fork_upper_body_intersections=fork_hits,
            vest_smoke_intersections=int(coat_hits[0]),
            tassels_smoke_intersections=int(coat_hits[1]),
            mantle_smoke_intersections=int(coat_hits[2]),
        )
        if clip == "Idle":
            r["clearance_mm"] = round(distance * 1000, 3)
        print(clip, r, flush=True)
        assert zerr < 0.00005 and drift < 0.003
    arm.animation_data.action = bpy.data.actions["Anim_TheGenie_Idle"]
    scene.frame_set(15)
    trace = json.dumps({"joints": joint_names, "clips": traces}, separators=(",", ":"))
    ref = WORK / "pose_reference_cm.dat"
    if board:
        assert trace == ref.read_text(encoding="utf-8"), "Board rig differs from the approved rig"
    else:
        ref.write_text(trace, encoding="utf-8")
    return results


def main():
    scene_file = WORK / "thegenie_body_animated.blend"
    bpy.ops.wm.open_mainfile(filepath=str(scene_file))
    bpy.context.preferences.filepaths.save_version = 0
    scene = bpy.context.scene
    arm = bpy.data.objects["ARM_Hero_Master"]
    body = bpy.data.objects["SK_TheGenie_Body"]
    rest = {x.name: x.head_local.copy() for x in arm.data.bones}
    assert len(rest) == 69 and next(iter(rest)) == "root" and scene.render.fps == 24
    assert sum(k.split("_")[0] in ("thumb", "index", "middle", "ring", "pinky") for k in rest) == 30
    arm.data.pose_position = "REST"
    lm = json.loads((ROOT / "contract/landmarks.json").read_text())
    silhouette(body)
    specs = adorn(arm, body, lm, rest)
    for socket in specs.values():
        socket.update(world_rest_fwd_b=[0, -1, 0], world_rest_up_b=[0, 0, 1])
    (WORK / "sockets.json").write_text(json.dumps(specs, indent=2))
    lamp()
    current = vapour()
    smoke = current.make(arm)
    flutes = smoke.data.attributes.new(name="Flow", type="FLOAT", domain="POINT")
    flutes.data.foreach_set("value", current.flutes)
    dress(arm, body, rest)
    ped = pedestal()
    effects()
    if not os.environ.get("THEGENIE_KEEP_SURFACES"):
        textiles()
    sk = [bpy.data.objects[i["mesh"]] for i in SPEC["modules"] if i["mesh"].startswith("SK_")]
    sm = [o for o in bpy.data.objects if o.name.startswith("SM_TheGenie_")]
    lift(arm, sk)
    drape_beard(bpy.data.objects["SK_TheGenie_CourtHair"])
    sockets = write_sockets()
    for mesh in sk + sm:
        common.triangulate_ngons(mesh)
    assert abs(min(v.co.z for v in ped.data.vertices)) < 1e-6
    assert abs(max(v.co.z for v in ped.data.vertices) - DECK) < 1e-6
    meshes = {o.name: check_mesh(o, arm) for o in sk + sm}
    assert meshes[ped.name]["tris"] <= 2500
    # Display a ready-to-inspect classic kit in the master .blend. Apply the
    # same socket coordinate frame as UE. Static FBXs must remain in prop space.
    props = []
    for entry in SPEC["modules"]:
        if entry["mode"] != "socket":
            continue
        ob = bpy.data.objects[entry["mesh"]]
        data = sockets[entry["socket"]]
        b = arm.data.bones[data["parent_bone"]]
        up, n = [V(data["world_rest_" + k + "_b"]) for k in ("up", "fwd")]
        xf = Matrix((up.cross(n), -n, up)).transposed().to_4x4()
        xf.translation = V(data["world_rest_pos_m"])
        ob.parent = arm
        ob.parent_type = "BONE"
        ob.parent_bone = b.name
        ob.matrix_basis = Matrix.Translation((0, -b.length, 0)) @ b.matrix_local.inverted() @ xf
        props.append(ob)
    arm.data.pose_position = "POSE"
    scene.frame_set(15)
    budget = evaluate(SPEC, meshes)
    print("Budget", budget, flush=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(WORK / "fit.blend"))
    clips = live(arm, body, props)
    assert all(
        not any(value for key, value in row.items() if key.endswith("_intersections"))
        for row in clips.values()
    )
    # Check actual mesh contact in addition to tracking the authored anchor.
    # Both the lamp and the lowest rings of the plume are rigid under root.
    lamp_mesh = bpy.data.objects["SM_TheGenie_Lamp"]
    plume = bpy.data.objects["SK_TheGenie_Vortex"]
    xyz = [lamp_mesh.matrix_world @ p.co for p in lamp_mesh.data.vertices]
    assert abs(min(p.z for p in xyz) - DECK) < 0.00005
    assert max(math.hypot(p.x, p.y) for p in xyz) < 0.555
    nozzle = BVHTree.FromPolygons(xyz, [tuple(p.vertices) for p in lamp_mesh.data.polygons])
    base_faces = [tuple(p.vertices) for p in plume.data.polygons if p.center.z < DECK + 0.23]
    overlap = nozzle.overlap(BVHTree.FromPolygons(points(plume), base_faces))
    assert overlap, "No physical contact between the lamp and smoke"
    support = dict(deck_cm=round(min(p.z for p in xyz) * 100, 5), lamp_to_plume_faces=len(overlap))
    print("Lamp contact", support, flush=True)
    relief = relief_occlusion(sk + sm)
    top = float(points(bpy.data.objects["SK_TheGenie_Topknot"])[:, 2].max()) * 100
    assert 210 < top < 260
    scale = SPEC["budgetUU"] / top
    draw = budget["triangles_by_skin"]
    for obj in sk + sm:
        obj.hide_render = obj.name.split("_", 2)[-1] in SPEC["skins"][0]["hiddenParts"] + ["Ash", "Pulse"]
        obj.hide_set(obj.hide_render)
    scene.frame_start, scene.frame_end = 0, CLIPS["Idle"]["frames"]
    scene.frame_set(15)
    bpy.ops.object.select_all(action="DESELECT")
    arm.show_in_front = False
    arm.data.name = "ARM_Hero_Master"
    bpy.ops.wm.save_as_mainfile(filepath=str(WORK / "thegenie_dressed_master.blend"))
    for obj in sk + sm:
        obj.hide_set(False)
        obj.hide_render = False
    for ob in props:
        ob.parent = None
        ob.parent_type = "OBJECT"
        ob.matrix_world = Matrix.Identity(4)
    arm.name = "Armature"
    arm.data.pose_position = "POSE"
    common.export_ue5_modular_fbxs_cm(
        scene,
        arm,
        body.name,
        [o.name for o in sk],
        [o.name for o in sm],
        FBX,
        ["Anim_TheGenie_" + n for n in CLIPS],
    )
    names = list(meshes) + ["Anim_TheGenie_" + n for n in CLIPS]
    missing = [n for n in names if not (FBX / (n + ".fbx")).is_file()]
    assert not missing
    audit = dict(
        status="PASS",
        p0=[],
        p0_count=0,
        p0_failures=[],
        hero=SPEC["hero_key"],
        asset_id=SPEC["asset_id"],
        armature={
            "deform_bone_count": len(rest),
            "root_bones": [b.name for b in arm.data.bones if not b.parent],
        },
        totals={
            "mesh_count": len(meshes),
            "wearable_tris": sum(meshes[o.name]["tris"] for o in sk if o != body),
            "prop_tris": sum(meshes[o.name]["tris"] for o in sm if o.name.endswith(("_Lamp", "_Jewels"))),
        },
        animations={
            k: {"samples": stats["samples"], "max_prop_drift_cm": stats["max_prop_drift_cm"]}
            for k, stats in clips.items()
        },
        body_source="MetaHumanCharacter Body_LOD0 + Head_LOD1",
        budget=budget,
        neck=json.loads((WORK / "weld.json").read_text()),
        bones=len(rest),
        root="root",
        finger_bones=30,
        relief=relief,
        pedestal_z_cm=[0, 21],
        support=support,
        bounds_top_uu=round(top, 5),
        modular_scale=scale,
        deck=clips,
        meshes=meshes,
        triangles_by_skin=draw,
        cloth=json.loads((WORK / "cloth.json").read_text()),
        missing_fbx=missing,
    )
    # Package a copy with independent per-layer materials. Reopen only
    # after all checks and FBX exports, as this replaces the Blender scene.
    from thegenie_showcase import build

    build()
    print("TheGenie", top, draw, flush=True)
    (WORK / "blend_qa_audit.json").write_text(json.dumps(audit, indent=2))


if __name__ == "__main__":
    main()
