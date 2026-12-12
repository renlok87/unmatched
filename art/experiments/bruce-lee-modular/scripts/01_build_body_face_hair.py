"""Build a new welded character from the two Bruce Lee MetaHuman source LODs."""

import json
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector, Matrix

sys.path.insert(0, str(Path(__file__).resolve().parent))
from anatomy import abdomen, hand_relief, posture, shape_trunk, release_creases
from studio import (
    CONTRACT,
    MH,
    SCRATCH,
    SPEC,
    WORK,
    UP,
    FRONT,
    SIDES,
    active,
    apply,
    bake,
    bind,
    check,
    coords,
    digest,
    join,
    material,
    preview_material,
    select_faces,
    set_coords,
    smooth,
    uv2,
    v3,
    weights,
    write_json,
)


def read_lod(region, level):
    source = MH / f"MetaHuman_{region}_LODs.fbx"
    previous = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(source), use_anim=False, use_custom_normals=False)
    added = set(bpy.data.objects) - previous
    (arm,) = [o for o in added if o.type == "ARMATURE"]
    (surface,) = [o for o in added if o.type == "MESH" and f"lod{level}" in o.name.lower()]
    return surface, arm, added


def keep_main(obj, label):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    todo = set(bm.verts)
    components = []
    while todo:
        island = {todo.pop()}
        stack = list(island)
        while stack:
            v = stack.pop()
            for edge in v.link_edges:
                w = edge.other_vert(v)
                if w in todo:
                    todo.remove(w)
                    stack.append(w)
                    island.add(w)
        components.append(island)
    components.sort(key=len, reverse=True)
    if len(components) > 1:
        bmesh.ops.delete(bm, geom=[v for group in components[1:] for v in group], context="VERTS")
    bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.materials.clear()
    obj.data.materials.append(material(label))
    for f in obj.data.polygons:
        f.material_index = 0
        f.use_smooth = True
    layers = obj.data.uv_layers
    while len(layers) > 1:
        layers.remove(layers[-1])
    layers[0].name = "UVMap"
    u_offset = int(np.floor(np.median([p.uv.x for p in layers[0].data])))
    for p in layers[0].data:
        p.uv = (min(0.9999, max(0.0001, p.uv.x - u_offset)), min(0.9999, max(0.0001, p.uv.y)))
    obj.data.update()


def boundary(v0):
    path = [v0]
    while True:
        linked = [e.other_vert(path[-1]) for e in path[-1].link_edges if e.is_boundary]
        check(len(linked) == 2, "Non-manifold boundary")
        w = linked[0] if len(path) < 2 or linked[0] != path[-2] else linked[1]
        if w == v0:
            break
        check(w not in path, "Open or forked collar")
        path.append(w)
    return path


def weld(head, body):
    """Match both rings by cyclic distance, with no global merge-by-distance."""
    keep_main(head, "Head")
    keep_main(body, "Body")
    join(head, body)
    bm = bmesh.new()
    bm.from_mesh(head.data)
    rings = []
    for slot, pick in [(0, min), (1, max)]:
        candidates = [v for v in bm.verts if v.is_boundary and v.link_faces[0].material_index == slot]
        ring = boundary(pick(candidates, key=lambda v: v.co.z))
        rings.append(ring)
    h, b = rings
    print("Collar loops:", len(h), len(b), flush=True)
    check(len(b) == len(h) and len(h) >= 50, "Incompatible MetaHuman collars")

    def candidates():
        for row in (b, b[::-1]):
            for shift in range(len(row)):
                yield row[shift:] + row[:shift]

    b = min(candidates(), key=lambda r: sum((a.co - p.co).length_squared for a, p in zip(h, r)))
    d = [(p.co - q.co).length for p, q in zip(h, b)]
    check(max(d) < 0.03, f"Mismatched collar, maximum distance {max(d)}")
    for p, q in zip(h, b):
        p.co = p.co.lerp(q.co, 0.5)
    bmesh.ops.weld_verts(bm, targetmap=dict(zip(b, h)))
    seam = [e for e in bm.edges if {p.material_index for p in e.link_faces} == {0, 1}]
    core = {v for e in seam for v in e.verts}
    check(len(core) == len(h) == len(seam) and all(v.is_manifold for v in core), "Unsealed neck")
    one_ring = core | {e.other_vert(v) for v in core for e in v.link_edges}
    for _ in range(3):
        bmesh.ops.smooth_vert(
            bm, verts=list(one_ring), factor=0.34, use_axis_x=True, use_axis_y=True, use_axis_z=True
        )
    bm.normal_update()
    bm.to_mesh(head.data)
    result = {
        "head": len(h),
        "body": len(b),
        "welded": len(core),
        "open_edges": sum(e.is_boundary for e in seam),
        "pre_weld_max_mm": round(max(d) * 1000, 4),
        "smooth_one_ring": [3, 0.34],
    }
    result["positions"] = sorted([v3(v.co) for v in core])
    bm.free()
    head.data.update()
    head.name = head.data.name = "SK_BruceLee_Body"
    uv2(head)
    return head, result


def split_face(source):
    surfaces = {}
    for key, sub in (
        ("Head", "head_"),
        ("Left", "eyeleft"),
        ("Right", "eyeright"),
        ("Shell", "eyeshell"),
        ("Edge", "eyeedge"),
        ("Lashes", "eyelashes"),
    ):
        ids = {i for i, m in enumerate(source.data.materials) if m and sub in m.name.lower()}
        check(ids, f"MetaHuman face missing {key}")
        part = select_faces(source, lambda f: f.material_index in ids, "BL_" + key)
        surfaces[key] = part
        if key != "Head":
            part.vertex_groups.clear()
            part.data.materials.clear()
            part.data.materials.append(material({"Left": "Eye", "Right": "Eye"}.get(key, key)))
            for p in part.data.polygons:
                p.material_index = 0
                p.use_smooth = True
            while len(part.data.uv_layers) > 1:
                part.data.uv_layers.remove(part.data.uv_layers[-1])
            part.data.uv_layers[0].name = "UVMap"
    return surfaces


def eye_center(obj):
    # Least squares sphere, excluding the forward corneal bulge.
    pts = coords(obj).astype(np.float64)
    pts = pts[pts[:, 1] >= np.percentile(pts[:, 1], 12)]
    coef = np.linalg.lstsq(np.column_stack((pts * 2, np.ones(len(pts)))), (pts**2).sum(1), rcond=None)[0]
    center = Vector(coef[:3])
    radius = np.sqrt(coef[3] + coef[:3] @ coef[:3])
    check(0.009 < radius < 0.016, f"Eye radius {radius}")
    for loop, uv in zip(obj.data.loops, obj.data.uv_layers[0].data):
        r = obj.data.vertices[loop.vertex_index].co - center
        k = 1 / 0.028 if r.y < 0.001 else 0.47 / max(0.0001, np.hypot(r.x, r.z))
        uv.uv = (0.5 + r.x * k, 0.5 + r.z * k)
    return center, float(radius)


def master(source, face_arm, obj, transform, parts):
    spine = ["pelvis"] + [f"spine_{i:02}" for i in range(1, 6)] + ["neck_01", "neck_02", "head"]
    side_names = ["clavicle", "upperarm", "lowerarm", "hand", "thigh", "calf", "foot", "ball"]
    side_names += [f"{f}_{n:02}" for f in ("thumb", "index", "middle", "ring", "pinky") for n in range(1, 4)]
    side_names += [
        "upperarm_twist_01",
        "lowerarm_twist_01",
        "lowerarm_twist_02",
        "thigh_twist_01",
        "calf_twist_01",
    ]
    keys = spine + [f"{key}_{s}" for s, _ in SIDES for key in side_names]
    geom = {}
    parents = {}
    for name in keys:
        bone = source.data.bones[name]
        mat = transform @ source.matrix_world
        rest = np.array([mat @ bone.head_local, mat @ bone.tail_local], dtype=np.float32)
        geom[name] = tuple(Vector(v) for v in posture(rest))
        parents[name] = next((p.name for p in bone.parent_recursive if p.name in keys), "root")
    joint = {k: v[0] for k, v in geom.items()}
    eyes = [eye_center(parts[k]) for k in ("Left", "Right")]
    for (tag, _), (eye, rad) in zip(SIDES, eyes):
        geom["eye_" + tag] = (eye, eye + FRONT * 0.03)
        parents["eye_" + tag] = "head"
    mid = (eyes[0][0] + eyes[1][0]) * 0.5
    fpts = coords(obj)

    def feature(hi, lo):
        subset = fpts[(np.abs(fpts[:, 0]) < 0.011) & (fpts[:, 2] < mid.z - hi) & (fpts[:, 2] > mid.z - lo)]
        return Vector(subset[subset[:, 1].argmin()])

    chin = feature(0.091, 0.137)
    jaw = mid + Vector((0, 0.048, -0.061))
    geom["jaw"], parents["jaw"] = (jaw, chin), "head"
    data = bpy.data.armatures.new("ARM_Hero_Master")
    arm = bpy.data.objects.new(data.name, data)
    bpy.context.scene.collection.objects.link(arm)
    active(arm)
    bpy.ops.object.mode_set(mode="EDIT")
    root = data.edit_bones.new("root")
    root.head, root.tail = (0, 0, 0), UP * 0.10
    for k, (h, t) in geom.items():
        bone = data.edit_bones.new(k)
        bone.head = h
        bone.tail = t if (t - h).length > 0.002 else h + UP * 0.01
    for k, parent in parents.items():
        data.edit_bones[k].parent = data.edit_bones[parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    check(len(data.bones) == 69 and data.bones[0].name == "root", "Invalid master skeleton")
    by_group = {}
    for src in (face_arm, source):
        for b in src.data.bones:
            by_group[b.name] = next((a.name for a in [b, *b.parent_recursive] if a.name in geom), None)
    reduced = []
    for row in weights(obj):
        out = {}
        for k, w in row.items():
            bone = by_group.get(k)
            if k.startswith("FACIAL_"):
                bone = "head"
            check(bone, f"Unmapped native influence {k}")
            out[bone] = out.get(bone, 0) + w
        reduced.append(out)
    bind(obj, arm, reduced)
    for label, piece in parts.items():
        bind(piece, arm, {"Left": "eye_l", "Right": "eye_r"}.get(label, "head"))
    lm = {
        "provider": "MetaHumanCharacter",
        "height_m": float(fpts[:, 2].max()),
        "eye_l": v3(eyes[0][0]),
        "eye_r": v3(eyes[1][0]),
        "eye_radius_m": round(eyes[0][1], 7),
        "eye_mid": v3(mid),
        "nose_tip": v3(feature(0.014, 0.056)),
        "mouth_center": v3(feature(0.056, 0.086)),
        "chin": v3(chin),
        "jaw": v3(jaw),
        "joints": {k: v3(j) for k, j in joint.items()},
        "pedestal_height_m": SPEC["anatomy"]["pedestal_height_m"],
    }
    return arm, lm


def skin_rings(body, arm):
    # Keep the welded vertex set and both UVs intact while distributing the
    # bend around the armholes, elbows and proximal finger joints.
    names = [b.name for b in arm.pose.bones]
    ids = {k: i for i, k in enumerate(names)}
    rows = weights(body)
    points = coords(body)
    w = np.zeros((len(rows), len(names)))
    for i, row in enumerate(rows):
        for k, v in row.items():
            w[i, ids[k]] = v
    body.data.calc_loop_triangles()
    faces = np.array([tuple(t.vertices) for t in body.data.loop_triangles], dtype=np.int32)
    result, blend = release_creases(points, w, faces)
    for i in np.flatnonzero(np.any(blend != w, axis=1)):
        rows[i] = {names[j]: blend[i, j] for j in np.flatnonzero(blend[i] > 0.0001)}
    set_coords(body, result)
    bind(body, arm, rows)
    motion = np.linalg.norm(result - points, axis=1)
    return {
        "max_rest_adjustment_mm": round(1000 * float(np.max(motion)), 5),
        "adjusted_weights": int(np.count_nonzero(np.any(abs(blend - w) > 1.0e-5, axis=1))),
    }


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    report = json.loads((MH / "metahuman_export_report.json").read_text(encoding="utf8"))
    check(report["source"].startswith("/Game/BruceLeeMH/MHC_BruceLee."), "Wrong character")
    for category in ["exported_fbx", "native_lookdev_textures"]:
        for item in report[category].values():
            for file in item["files"]:
                check(digest(MH / file["file"]) == file["sha256"], "Stale input " + file["file"])
    raw, source, objects = read_lod("Body", 0)
    face, face_arm, others = read_lod("Head", 1)
    parts = split_face(face)
    torso = select_faces(raw, lambda _: True, "Body")
    body, seam = weld(parts.pop("Head"), torso)
    zmin, zmax = np.percentile(coords(body)[:, 2], [0, 100])
    scale = SPEC["anatomy"]["target_height_m"] / float(zmax - zmin)
    check(0.95 < scale < 1.05, f"Unexpected solved height {zmax - zmin}")
    transform = Matrix.Scale(scale, 4) @ Matrix.Translation(-float(zmin) * UP)
    for o in [body, *parts.values()]:
        o.data.transform(transform)
        o.data.update()
    set_coords(body, posture(coords(body)))
    arm, lm = master(source, face_arm, body, transform, parts)
    seam_pts = np.array([transform @ Vector(co) for co in seam.pop("positions")], dtype=np.float32)
    lm["seam_positions"] = [v3(v) for v in posture(seam_pts)]
    set_coords(
        body,
        shape_trunk(
            coords(body),
            coords(body, attr="normal"),
            lm["joints"]["pelvis"][2],
            lm["joints"]["upperarm_l"][2],
        ),
    )
    p = coords(body)
    set_coords(body, p + coords(body, attr="normal") * hand_relief(p, lm["joints"])[:, None])
    lm["skin_rings"] = skin_rings(body, arm)
    lm["neck_weld"] = seam
    lm["native_height_m"] = round(float(zmax - zmin), 6)
    lm["scale_to_target"] = round(scale, 8)
    for o in objects | others:
        bpy.data.objects.remove(o, do_unlink=True)
    write_json(CONTRACT / "landmarks.json", lm)
    print("Welded", seam, "eyes", lm["eye_mid"], "raw height", lm["native_height_m"], flush=True)
    return arm, body, parts, lm


def keep_upper_lashes(obj, lm):
    """Classify complete native lash fans in eye space, never cut through an individual card."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    pending, lower = set(bm.verts), []
    while pending:
        clump = [pending.pop()]
        for v in clump:
            for edge in v.link_edges:
                candidate = edge.other_vert(v)
                if candidate in pending:
                    clump.append(candidate)
                    pending.remove(candidate)
        center = sum((v.co for v in clump), Vector()) / len(clump)
        eye = Vector(lm["eye_l" if center.x > 0 else "eye_r"])
        outer = abs(center.x) - abs(eye.x)
        if center.z < eye.z - 0.0022 or outer > 0.0131:
            lower.extend(clump)
        else:
            # Preserve the rooted native upper fan, keeping flyaways close to the lid.
            anchor = max(clump, key=lambda v: v.co.y).co.copy()
            for v in clump:
                v.co = anchor.lerp(v.co, 0.56 - 0.27 * smooth(0.009, 0.013, outer))
    check(0 < len(lower) < len(bm.verts) * 0.67, "Unexpected MetaHuman lash topology")
    bmesh.ops.delete(bm, geom=lower, context="VERTS")
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()


def portrait(body, parts, lm):
    """Soft landmark displacements in metres. The ocular surface stays concentric with the lids."""
    mid = Vector(lm["eye_mid"])
    eye_x = abs(lm["eye_l"][0])
    for o in [body, parts["Edge"], parts["Lashes"], parts["Shell"]]:
        p = coords(o)
        x, y, z = (p - np.asarray(mid, dtype=np.float32)).T.copy()
        u, sign = np.abs(x), np.sign(x)

        def lobe(cx, cz, sx, sz):
            return np.exp(-(((u - cx) / sx) ** 2) - ((z - cz) / sz) ** 2) * smooth(0.053, 0.008, y)

        if o == body:
            # The arch is high and short, with a tapering plane under the zygoma.
            # Keep the masseter separate from the cheek in the oblique view.
            cheek = lobe(0.047, -0.024 - 0.0012 * sign, 0.023, 0.018)
            hollow = lobe(0.047 + (z + 0.055) * 0.12, -0.055, 0.018, 0.023)
            ramus = (
                smooth(0.011, 0.059, u)
                * smooth(0.079, 0.046, y)
                * smooth(-0.136, -0.110, z)
                * smooth(-0.027, -0.076, z)
            )
            chin = lobe(0.011, -0.106, 0.028, 0.019)
            bridge = lobe(0.000, -0.022, 0.011, 0.023)
            wing = lobe(0.014, -0.044, 0.008, 0.009)
            tip = lobe(0.000, -0.042, 0.012, 0.013)
            ala = lobe(0.016, -0.0418, 0.006, 0.0045)
            ridge = lobe(0.024, 0.0125 + 0.19 * (u - 0.018) + 0.0015 * np.sin(u * 132), 0.031, 0.009)
            furrow = lobe(0.006 + 0.103 * (z - 0.014), 0.015 + 0.002 * sign, 0.0025, 0.009)
            lip = lobe(0.009, -0.075, 0.023, 0.012)
            p[:, 0] += sign * (
                0.00272 * cheek
                - 0.00293 * hollow
                - 0.00445 * ramus
                - 0.00345 * chin * smooth(0, 0.018, u)
                + 0.00021 * wing
                + 0.00045 * ala
                - 0.0013 * lobe(0.009, -0.028, 0.008, 0.015) * smooth(0, 0.009, u)
                + 0.00182 * lobe(0.022, -0.075, 0.014, 0.012) * smooth(0, 0.012, u)
                - 0.0024 * lobe(0.053, 0.026, 0.017, 0.025)
            )
            p[:, 1] += (
                -0.00284 * cheek
                + (0.0029 - 0.00024 * sign) * hollow
                - 0.0038 * chin
                + 0.0015 * bridge
                + 0.00445 * tip
                - 0.0011 * wing
                + 0.00072 * ala
                - (0.00326 + 0.00031 * sign) * ridge
                + (0.00068 - 0.00019 * sign) * furrow
                - 0.00162 * lip
                - 0.0012 * lobe(0.032, -0.008, 0.016, 0.0042)
                + 0.0010 * lobe(0.031, -0.013, 0.018, 0.0036)
                + 0.00155 * lobe(0.018 - 0.54 * (z + 0.048), -0.061, 0.0036, 0.017)
                - 0.0011 * lobe(0.024, -0.093, 0.011, 0.018)
                + 0.00132 * lobe(0.000, -0.062, 0.0035, 0.008)
            )
            p[:, 2] += (
                0.00132 * cheek
                - 0.0008 * tip
                - (0.00346 + 0.00075 * sign) * lobe(0.012, 0.017, 0.016, 0.013)
                + 0.00124 * lobe(0.044, 0.021, 0.012, 0.018)
                - 0.00093 * lobe(0.024, -0.076, 0.009, 0.010)
                + 0.00196 * chin
            )
            # A small jaw angle remains below the cheek hollow. Its direction
            # follows the ramus toward the ear, avoiding a vertical groove.
            p[:, 0] += sign * (0.00165 * lobe(0.051, -0.070 + 0.41 * y, 0.014, 0.015))
            p[:, 1] += 0.00064 * lobe(0.043, -0.039 - 0.57 * (0.049 - u), 0.017, 0.008)
            p[:, 2] += (z + 0.076) * 0.111 * lip
            # The chin and lower lip project separately from the mental crease.
            p[:, 1] -= 0.00148 * lobe(0.003, -0.0813, 0.016, 0.0041)
            p[:, 1] += 0.0011 * lobe(0.003, -0.0897, 0.019, 0.0043)
            p[:, 1] -= 0.0016 * lobe(0.011, -0.101, 0.023, 0.014)
            # An oblique skin fold branches out from the lower lid into the cheek.
            p[:, 1] += 0.00058 * lobe(0.029, -0.0133 - 0.54 * (u - 0.024), 0.013, 0.0029)
            p[:, 1] -= 0.00049 * lobe(0.034, -0.0160 - 0.57 * (u - 0.024), 0.016, 0.0032)
            p[:, 1] += (0.00024 - 0.00006 * sign) * lobe(0.013, 0.018 + 0.65 * (u - 0.016), 0.011, 0.0028)
        # Move the lids on the eyeball, including native wetline and upper lash geometry.
        eye = lobe(eye_x, 0.001, 0.017, 0.009)
        dz = eye * (-0.00097 * np.tanh((z - 0.00021) / 0.0028) + 0.107 * (u - eye_x) - 0.00034)
        p[:, 2] += dz
        p[:, 1] += (2 * z * dz + dz**2) / 0.024
        set_coords(o, p)
    keep_upper_lashes(parts["Lashes"], lm)
    pts = coords(body)
    for k, a, b in [("nose_tip", 0.017, 0.055), ("mouth_center", 0.056, 0.087), ("chin", 0.091, 0.129)]:
        sample = pts[(np.abs(pts[:, 0]) < 0.009) & (pts[:, 2] < mid.z - a) & (pts[:, 2] > mid.z - b)]
        lm[k] = v3(sample[sample[:, 1].argmin()])


def relief(body, lm):
    hp = body.copy()
    hp.data = body.data.copy()
    hp.modifiers.clear()
    hp.parent = None
    hp.name = "BruceLee_anatomy_HP"
    bpy.context.scene.collection.objects.link(hp)
    sub = hp.modifiers.new("Sculpt substrate", "SUBSURF")
    sub.levels = 2
    apply(hp, sub)
    p = coords(hp)
    n = coords(hp, attr="normal")
    x, y, z = p.T
    a = np.abs(x)
    f, b = smooth(0.013, -0.047, y), smooth(0.005, 0.066, y)
    s = lm["joints"]["upperarm_l"][2]
    hip = lm["joints"]["pelvis"][2]
    v = (z - hip) / (s - hip)

    def g(t, width):
        return np.exp(-((t / width) ** 2))

    # Pectoral border and deltopectoral groove. A continuous serratus follows the rib arc.
    chest = 0.0036 * g(a - 0.077, 0.059) * g(v - 0.778, 0.101)
    chest -= 0.0027 * g(v - 0.674 - 0.041 * (a / 0.123) ** 2, 0.014) * smooth(0.15, 0.104, a)
    chest -= 0.0018 * g(a, 0.007) * g(v - 0.746, 0.199)
    chest -= 0.0018 * g(a - 0.151 + 0.14 * (v - 0.80), 0.009) * g(v - 0.87, 0.128)
    chest += 0.0020 * g(v - 0.98 - 0.032 * np.sin(a * 26), 0.019) * g(a - 0.077, 0.082)
    for i in range(4):
        chest += (
            0.0028 * g(a - 0.128 + i * 0.006, 0.031) * g(v - 0.665 + i * 0.051 - 1.42 * (a - 0.12), 0.018)
        )
    full, lines = abdomen(x, v)
    chest += 0.71 * full - 0.88 * lines
    chest += 0.0019 * g(a - 0.116 - 0.106 * (v - 0.46), 0.015) * g(v - 0.539, 0.108)
    chest -= 0.0014 * g(a - 0.095 - 0.131 * (v - 0.46), 0.0065) * g(v - 0.522, 0.105)
    back = 0.0065 * g(a - 0.115 - 0.09 * (v - 0.642), 0.039) * g(v - 0.675, 0.202)
    back -= 0.0026 * g(a - 0.084 - 0.145 * (v - 0.642), 0.009) * g(v - 0.675, 0.21)
    back += 0.0038 * g(a - 0.034, 0.021) * g(v - 0.39, 0.31) - 0.0021 * g(a, 0.008) * g(v - 0.62, 0.32)
    back += 0.0036 * g(v - 0.84 + 0.65 * (a - 0.092), 0.062) * g(a - 0.111, 0.051)
    back += 0.0033 * g(a - 0.033, 0.048) * g(v - 0.97, 0.17)
    trunk = (chest * f + back * b) * smooth(0.197, 0.156, a) * smooth(0.06, 0.20, v) * smooth(1.15, 1.04, v)
    d = trunk + 0.0022 * g(a - 0.187, 0.042) * g(v - 0.94, 0.126)
    for side, _ in SIDES:
        j = lm["joints"]
        for start, end, width in (
            ("lowerarm", "hand", 0.046),
            ("upperarm", "lowerarm", 0.059),
            ("thigh", "calf", 0.085),
            ("calf", "foot", 0.064),
        ):
            origin = np.asarray(j[start + "_" + side], dtype=np.float32)
            delta = np.asarray(j[end + "_" + side], dtype=np.float32) - origin
            t = ((p - origin) * delta).sum(1) / np.dot(delta, delta)
            rel = p - origin - t[:, None] * delta
            r = np.linalg.norm(rel, axis=1)
            phase = np.arctan2(rel[:, 1], rel[:, 0])
            mask = smooth(1.75 * width, width, r) * smooth(-0.02, 0.22, t) * smooth(1.03, 0.79, t)
            if start == "lowerarm":
                d += mask * (
                    0.00165 * np.cos(phase * 4 + 0.5 * t)
                    + 0.00085 * g(np.sin(phase * 3 + 1.8 * t + 0.3 * np.sin(11 * t)), 0.13)
                )
            else:
                d += mask * 0.0024 * np.cos(phase * 3 + 0.4 * t) * g(t - 0.41, 0.36)
    eye_z = lm["eye_mid"][2]
    d += hand_relief(p, j, detail=True)
    # Twin heads of the SCM rise from the upper sternum towards the mastoid.
    tendon = 0.023 + 0.36 * (z - 1.392)
    d += 0.0017 * g(a - tendon, 0.0074) * g(z - 1.439, 0.054) * smooth(0.005, -0.038, y)
    d += (
        0.00125
        * g(z - 1.382 - 0.014 * np.sin(23 * a), 0.012)
        * g(a - 0.074, 0.049)
        * smooth(-0.01, -0.066, y)
    )
    d -= (
        (0.00029 + 0.00006 * np.sign(x))
        * g(a - 0.005 - 0.15 * (z - eye_z), 0.0018)
        * g(z - eye_z - 0.019, 0.009)
        * f
    )
    set_coords(hp, p + n * d[:, None])
    return hp


def main():
    arm, body, parts, lm = build()
    portrait(body, parts, lm)
    write_json(CONTRACT / "landmarks.json", lm)
    hp = relief(body, lm)
    names = []
    for i, region in enumerate(["Head", "Body"]):
        arrays, name = bake(body, hp, i, region.lower(), cage=0.009 if i == 0 else 0.012, samples=40)
        names.append(name)
        del arrays
    bpy.data.objects.remove(hp, do_unlink=True)
    write_json(WORK / "base_bakes.json", {"active": names})
    bpy.ops.wm.save_as_mainfile(filepath=str(SCRATCH / "welded.blend"))
    from dermis import skin_textures

    skin_textures(names, lm)
    finish_character(arm, body, parts, lm)


def finish_character(arm, body, parts, lm):
    from groom import groom

    for key in ("Head", "Body", "Eye"):
        preview_material(key, key, roughness=0.2 if key == "Eye" else 0.56)
    preview_material("Lashes", "Lashes", masked=True)
    preview_material("Edge", color="#754738")
    shell = preview_material("Shell", color="#28201D")
    next(n for n in shell.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Alpha"].default_value = 0.03
    for piece in parts.values():
        uv2(piece)
    groom(body, arm, lm)
    join(body, *parts.values())
    bpy.ops.wm.save_as_mainfile(filepath=str(CONTRACT / "mannequin_canonical.blend"))
    print("BruceLee base complete", flush=True)


if __name__ == "__main__":
    if "--groom-only" in sys.argv:
        from dermis import eyes

        eyes()
        bpy.ops.wm.open_mainfile(filepath=str(SCRATCH / "welded.blend"))
        objects = bpy.data.objects
        finish_character(
            objects["ARM_Hero_Master"],
            objects["SK_BruceLee_Body"],
            {k: objects["BL_" + k] for k in ("Left", "Right", "Shell", "Edge", "Lashes")},
            json.loads((CONTRACT / "landmarks.json").read_bytes()),
        )
    elif "--skin-only" in sys.argv:
        from dermis import skin_textures

        previous = json.loads((WORK / "base_bakes.json").read_bytes())
        skin_textures(previous["active"], json.loads((CONTRACT / "landmarks.json").read_bytes()))
    else:
        main()
