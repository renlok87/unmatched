"""Cut, simulate and bind the three red wool panels. Verify in deformed space."""

from red_output import write_text
from functools import lru_cache
import hashlib
import json
from math import sin, cos, tau, pi, tanh, sqrt
import bpy
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
from red_design import ROOT
from red_mesh import Part, Y, Z, bind, weights, apply, smooth, merge

WORK = ROOT / "work"
CAPE = (148, 48)
YOKE = (64, 22)
HOOD = (64, 34)


def back(u, t):
    h = 1 - t
    a = (u - 0.5) * (3.43 - 0.84 * t)
    r = 0.187 + 0.281 * h + 0.041 * sin(pi * h) + 0.040 * h**4
    depth = 0.132 + 0.194 * h
    # The hem is cut on the bias. Pleats branch out from the offset shoulder seam
    # and lose height as the weave opens, with deeper gathers on her basket side.
    phase = a * 15.1 + 1.9 * h - 1.26 * sin(3.31 * a + 1.1 * h) + 0.67 * sin(5 * a - t)
    flare = 0.95 + 0.28 * cos(4.1 * a + 0.7) + 0.11 * sin(7.6 * a - t)
    fold = (
        (0.007 + 0.017 * h)
        * flare
        * (sin(phase) + 0.37 * cos(8.7 * a - 4.1 * t) + 0.22 * cos(29 * a + 0.2 + h))
    )
    fold += 0.016 * sin(5.6 * a - 2.5 * t) * sin(pi * t)
    # Cut the outer corners up in a crescent. The front edge turns back into
    # the lower pleats rather than ending in straight trapezoid corners.
    edge = abs(2 * u - 1)
    fold += h**2 * (0.008 * cos(16 * a - 3.7 * t) + 0.012 * sin(11.5 * a + 4 * t))
    fold += 0.023 * sin(18 * h + 3 * a) * smooth(0.74, 1.0, edge) * h
    # A longer diagonal fold drifts across the back into two shorter
    # pleats. Carry the weight toward the basket side at the hem.
    fold += 0.017 * sin(10.6 * a + 6.8 * h) * sin(pi * h) * cos(2.3 * a - 0.45)
    fold += 0.009 * sin(17.0 * a - 11.0 * h) * smooth(0.26, 0.83, h)
    # Fade the pleats into the two seam allowances. At the return the
    # derivative of the fold must not reverse the direction of the cut.
    fold *= 1 - 0.954 * smooth(0.619, 0.861, edge) * smooth(0.54, 0.766, t)
    depth += 0.026 * (1 - t)
    scallop = 0.008 * cos(phase) - 0.007 * sin(6 * a + 0.61) - 0.006 * sin(2 * a)
    z = 1.337 - h * (1.066 - 0.283 * edge**2.18 - scallop)
    return Vector(
        (
            (r + fold) * sin(a) + h**2 * (0.015 + 0.017 * cos(3.6 * a)),
            0.042
            + 0.033 * smooth(0.74, 0.98, t) * (1 - smooth(0.42, 0.94, abs(2 * u - 1)))
            + 0.072 * (0.16 * edge**3 + 0.84 * smooth(0.42, 0.968, edge)) * smooth(0.5, 0.85, t)
            + (depth + fold) * cos(a)
            + 0.026 * sin(pi * t),
            z,
        )
    )


def mantle(u, t):
    # The front edges fan out from the brooch while the rear edge hangs in a broad arc.
    h = 1 - t
    opening = 0.05 + 1.095 * h**0.92
    a = opening + (tau - 2 * opening) * u
    across = sin(a)
    front = cos(a)
    fall = sin(pi * h * 0.54)
    spread = 0.103 + 0.187 * fall + 0.021 * h**3
    depth = 0.144 + (0.080 - 0.037 * front) * fall
    ripple = 0.0084 * sin(5.42 * pi * h + 1.16 * cos(a * 4) + 0.4 * sin(3 * a)) + 0.003 * cos(a * 6 + 2 * h)
    # Shorter overlapping gathers at the rear of the shoulder mantle.
    ripple += (
        smooth(0.06, 0.75, -front) * 0.0137 * sin(6.87 * pi * h + 0.71 * sin(3 * a) - 0.24) * sin(pi * h)
    )
    z = 1.424 - 0.049 * front - (0.272 - 0.083 * front - 0.140 * across**2) * (h**1.59)
    z += ripple * (1 - 0.42 * h) + 0.008 * sin(4 * a) * h**2
    return Vector(((spread + ripple * fall) * across, 0.010 - (depth + ripple) * front, z))


@lru_cache(maxsize=1)
def hood_pattern():
    from scipy.interpolate import PchipInterpolator

    heights = [0, 0.13, 0.30, 0.55, 0.75, 0.90, 1]
    widths = [0.124, 0.151, 0.163, 0.147, 0.130, 0.086, 0.0125]
    depths = [0.143, 0.160, 0.161, 0.149, 0.131, 0.115, 0.082]
    return PchipInterpolator(heights, np.array([widths, depths]).T)


def head_cover(u, t):
    # Horizontal sections of the hood, open at the front. Peak flows into a central seam.
    i = (u - 0.5) * 2
    # Cut away the rim at the cheekbone. The crown still projects above
    # the brow, and the front edge rolls forward again near the clasp.
    scoop = 0.86 * smooth(0.108, 0.427, t) * smooth(0.879, 0.49, t)
    a = i * (2.075 + 0.88 * t**3 - scoop)
    # The turn over the shoulder is cut into the pattern before simulation.
    # Keep the curve tangent-continuous where it meets the temple.
    width, depth = hood_pattern()(t)
    ripple = (0.006 * sin(8 * a + t * 2.3) + 0.0028 * sin(13 * a - t * 6)) * (1 - 0.88 * t**4)
    height = 1.365 + 0.343 * t + 0.010 * cos(a) * sin(t * pi) - 0.014 * abs(i) ** 4
    # A raised front peak and a gently collapsed top at the crown.
    crown = smooth(0.855, 1, t)
    ridge = sqrt(i * i + 0.0144) - 0.12
    m = abs(i) + crown * (ridge / (sqrt(1.0144) - 0.12) - abs(i))
    height += smooth(0.58, 1, t) * (-0.041 * (1 - m) ** 2.62 + 0.014 * sin(pi * m) + 0.006 * m)
    front = -0.008 - (0.022 + 0.033 * smooth(0.58, 0.89, t)) * abs(i) ** 3
    front += 0.037 * smooth(0.47, 0.82, t) * abs(i) ** 2.3
    height += (0.078 - 0.050 * abs(i) ** 4) * (1 - t) ** 3
    # Leave room for the 3 mm facing at the narrow crown. A folded
    # centreline with coincident left and right cuts cannot be solidified.
    x = (width + ripple) * sin(a) + crown * 0.015 * tanh(7 * i) * (1 - 0.79 * i * i)
    return Vector((x, front + (depth + ripple) * cos(a) + 0.031 * (1 - i * i), height))


def mantle_w(p):
    side = "r" if p[0] < 0 else "l"
    amount = smooth(0.058, 0.253, abs(p[0]))
    # The stitched edge and the fur pile stay attached to the sleeve driver.
    # The second driver distributes flexion across the upper fold.
    settle = smooth(1.220, 1.529, p[2]) * (0.82 + 0.18 * smooth(-0.1, 0.06, p[1]))
    # The outside front edge rides on top of the raised arm. Let the
    # middle fold drop farther than the piping at the sleeve seam.
    settle *= 1.0 - 0.56 * smooth(0.212, 0.287, abs(p.x)) * smooth(-0.018, -0.089, p.y)
    return {
        "spine_03": 1 - amount,
        f"cape_{side}_01": amount * (1 - settle),
        f"cape_{side}_02": amount * settle,
    }


def cape_binding(p):
    if p.z < 0.968:
        return weights("pelvis", "cape_c_03", smooth(0.968, 0.28, p.z) * 0.30)
    return weights("pelvis", "spine_03", smooth(0.968, 1.265, p.z))


def hood_binding(p):
    t = min(1.0, max(0.0, (p.z - 1.37) / 0.185))
    return weights("spine_03", "head", 0.70 * t + 0.30 * t * t * (3 - 2 * t))


def positions(obj):
    a = np.empty(len(obj.data.vertices) * 3, np.float32)
    obj.data.vertices.foreach_get("co", a)
    return a.reshape(-1, 3)


def simulate(obj, rig, collision, mode, report):
    """Bake evaluated Cloth vertices. Cache key includes both patterns and obstacles."""
    sc = bpy.context.scene
    rig.data.pose_position = "REST"
    sc.frame_set(1)
    bpy.context.view_layer.update()
    v0 = positions(obj)
    h = hashlib.sha256(b"wool-with-self-collision-v3")
    h.update(v0.tobytes())
    for o in collision:
        h.update(positions(o).tobytes())
    key = h.hexdigest()
    cache = WORK / f"red_cloth_{mode}_v1.npz"
    if cache.exists() and str(np.load(cache)["key"]) == key:
        verts = np.load(cache)["coords"]
    else:
        cols = []
        for o in collision:
            mod = o.modifiers.new("LittleRed obstacle", "COLLISION")
            cols.append((o, mod))
            o.collision.thickness_outer = 0.0055
            o.collision.thickness_inner = 0.009
            o.collision.cloth_friction = 32
        pin = obj.vertex_groups.new(name="SeamPins")
        for v in obj.data.vertices:
            if mode == "back":
                strength = 0.34 + 0.66 * smooth(1.014, 1.284, v.co.z)
            elif mode == "mantle":
                strength = 0.67 + 0.33 * smooth(1.297, 1.382, v.co.z)
            else:
                strength = 0.83 + 0.17 * max(smooth(1.58, 1.68, v.co.z), smooth(1.439, 1.381, v.co.z))
            pin.add([v.index], strength, "REPLACE")
        cl = obj.modifiers.new("Drape red wool", "CLOTH")
        cs = cl.settings
        cs.quality = 6
        cs.mass = 0.34
        cs.tension_stiffness = 41
        cs.compression_stiffness = 36
        cs.shear_stiffness = 20
        cs.bending_stiffness = 9
        cs.air_damping = 3.6
        cs.vertex_group_mass = pin.name
        cs.pin_stiffness = 1.0
        cc = cl.collision_settings
        cc.use_collision = True
        cc.distance_min = 0.006
        cc.friction = 36
        cc.use_self_collision = True
        # The cut at each shoulder has a grid pitch below 3 mm. A radius
        # approaching the pitch pushes neighbouring rows into one another.
        cc.self_distance_min = 0.00063
        cc.self_friction = 5.0
        cc.collision_quality = 4
        cl.point_cache.frame_start = 1
        cl.point_cache.frame_end = 12
        for fr in range(1, 13):
            sc.frame_set(fr)
            bpy.context.view_layer.update()
        verts = positions(obj.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        obj.modifiers.remove(cl)
        for o, m in cols:
            o.modifiers.remove(m)
        obj.vertex_groups.remove(pin)
        np.savez_compressed(cache, key=key, coords=verts)
    dist = np.linalg.norm(verts - v0, axis=1)
    if not np.isfinite(verts).all() or dist.max() < 1e-6 or dist.max() > 0.25:
        raise ValueError(f"Invalid cloth displacement {mode}: {dist.max()}")
    obj.data.vertices.foreach_set("co", verts.reshape(-1))
    obj.data.update()
    report[mode] = {
        "solver": "CLOTH + COLLISION",
        "self_collision": True,
        "self_distance_m": 0.00063,
        "frames": 12,
        "topology_sha256": key,
        "max_displacement_mm": round(float(dist.max()) * 1000, 3),
        "mean_displacement_mm": round(float(dist.mean()) * 1000, 3),
    }
    print("Simulation", mode, report[mode], flush=True)


def transforms(rig, obj):
    bones = {
        vg.index: rig.pose.bones[vg.name].matrix @ rig.data.bones[vg.name].matrix_local.inverted()
        for vg in obj.vertex_groups
    }
    return [
        sum((bones[g.group] * g.weight for g in v.groups), Matrix.Identity(4) * 0.0)
        for v in obj.data.vertices
    ]


def geom(obj):
    dep = bpy.context.evaluated_depsgraph_get()
    me = obj.evaluated_get(dep).data
    return BVHTree.FromPolygons([v.co.copy() for v in me.vertices], [p.vertices[:] for p in me.polygons])


def clearance(obj, rig, colliders, mode, report):
    """Push in the actual Idle pose and return the correction through inverse LBS."""
    rig.data.pose_position = "POSE"
    sc = bpy.context.scene
    sc.frame_set(15)
    bpy.context.view_layer.update()
    trees = {name: geom(o) for name, o in colliders.items()}
    mat = transforms(rig, obj)
    inv = [m.inverted() for m in mat]
    measured = {}
    for it in range(11):
        corrections = 0
        measured = {k: 1.0 for k in trees}
        for v, T, B in zip(obj.data.vertices, mat, inv):
            q = T @ v.co
            for key, tree in trees.items():
                target = 0.0134 if key == "Body" and q.y >= -0.02 else 0.0092
                if mode == "hood":
                    target = 0.008
                if key != "Body":
                    target = 0.009
                h, n, _, dist = tree.find_nearest(q, 0.034 if mode == "hood" else 0.072)
                if h is None:
                    continue
                d = (q - h).dot(n)
                # At the lip of a rolled trim the nearest triangle can face
                # towards the body. Prove outside clearance using the nearest
                # distance and an unobstructed rear ray before using its sign.
                if mode == "back" and key != "Body" and d < target and q.y - h.y > target:
                    if tree.ray_cast(q, Y)[0] is None:
                        d = q.y - h.y
                if d < 0 and key != "Body" and dist > 0.047:
                    # Points beyond the open edge are not inside the garment.
                    continue
                if key != "Body" and abs(d) < 0.33 * dist and dist > target:
                    continue
                if key == "Body" and q.z < 0.74 and q.y > 0.15 and dist > 0.055:
                    continue
                measured[key] = min(measured[key], d)
                if d < target - 0.00001 and it < 10:
                    # Preserve both tangential coordinates. Snapping to the same
                    # closest point collapses adjacent vertices at a panel edge.
                    q += n * (target + 0.0006 - d)
                    v.co = B @ q
                    corrections += 1
        if not corrections:
            break
    obj.data.update()
    report[mode]["idle15_signed_min_mm"] = {k: round(v * 1000, 3) for k, v in measured.items() if v < 1.0}
    report[mode]["passes"] = it + 1
    print("FINAL verified min_idle_body_clearance", mode, report[mode]["idle15_signed_min_mm"], flush=True)


def facing_uv(me, count):
    # Solidify copies the two boundary UVs onto four loops. Give the
    # thickness its own strip of the same weave on the inside of the cut.
    layer = me.uv_layers.active.data
    for face in me.polygons:
        outer = [index for index in face.loop_indices if me.loops[index].vertex_index >= count]
        if not outer or len(outer) == len(face.vertices):
            continue
        if len(outer) != 2 or len(face.vertices) != 4:
            raise ValueError(f"Invalid shell boundary in {me.name}")
        a, b = (layer[index].uv.copy() for index in outer)
        along = (b - a).normalized()
        if along.length < 0.9:
            raise ValueError(f"Collapsed cloth edge in {me.name}")
        # Corners are split at the turn. Sampling towards the centre keeps
        # the strip inside its own cut panel, away from the seam of the atlas.
        across = Vector((-along.y, along.x))
        middle = (a + b) * 0.5
        center_v = 0.5
        if me.name.endswith("_Cape"):
            center_v = 0.805 if middle.y > 0.61 else 0.305
        if across.dot(Vector((0.5, center_v)) - middle) < 0:
            across.negate()
        for index in outer:
            layer[index].uv += across * (0.003 / 0.54)
    me.update()


def shell(obj, rig):
    count = len(obj.data.vertices)
    solid = obj.modifiers.new("Outer seam", "SOLIDIFY")
    solid.thickness = 0.003
    solid.offset = 1.0
    apply(obj, solid)
    facing_uv(obj.data, count)
    # Solidify duplicates weights from the lining. Evaluate the same binding
    # field on the outside too. This avoids a fold across the thickness during
    # shoulder rotation without moving any vertices after the clearance pass.
    if obj.name.endswith("_Cape"):
        span = (YOKE[0] + 1) * (YOKE[1] + 1)
        for vertex in obj.data.vertices:
            if vertex.index % count >= span:
                continue
            weights_at_vertex = mantle_w(vertex.co)
            for index in [g.group for g in vertex.groups]:
                obj.vertex_groups[index].remove([vertex.index])
            for name, value in weights_at_vertex.items():
                if value > 0:
                    obj.vertex_groups[name].add([vertex.index], value, "REPLACE")
    # Keep the solver grid without subdivision or post-clamp smoothing.
    bind(obj, rig)


def cloth(rig, body, dressed, bake):
    log = {}
    items = {}
    surfaces = [
        ("back", back, CAPE, cape_binding, "Cape", "Wool", (0.01, 0.01, 0.99, 0.60), True),
        ("mantle", mantle, YOKE, mantle_w, "Cape", "Wool", (0.01, 0.62, 0.99, 0.99), False),
        ("hood", head_cover, HOOD, hood_binding, "Hood", "Hood", (0.01, 0.01, 0.99, 0.99), True),
    ]
    for label, fn, (n, m), w, key, mat, uv, flip in surfaces:
        pattern = Part(key, rig)
        rows = pattern.panel(fn, n, m, mat, w, False, flip, uv)
        obj = pattern.mesh(name="Cloth_" + label, deform=False)
        contacts = {"Body": body}
        if key == "Cape":
            contacts.update({k: dressed[k] for k in ["Blouse", "Skirt", "Bodice"]})
        simulate(obj, rig, list(contacts.values()), label, log)
        clearance(obj, rig, contacts, label, log)
        items[label] = (obj, [[obj.data.vertices[i].co.copy() for i in row] for row in rows])
    tail, rows = items["back"]
    cape, yoke = items["mantle"]
    hood, rim = items["hood"]
    merge(cape, [tail])
    cape.name = cape.data.name = "SK_LittleRed_Cape"
    hood.name = hood.data.name = "SK_LittleRed_Hood"
    if bake is not None:
        bake(cape, "Wool")
        bake(hood, "Hood")
    shell(cape, rig)
    shell(hood, rig)
    p = Part("Cape", rig)
    for row in [rows[0], [r[0] for r in rows], [r[-1] for r in rows]]:
        p.tube(row, 0.0041, "WoolEdge", cape_binding, 7)
    # A folded seam and a row of broken thread follow the simulated wool.
    for j, row in enumerate(rows[0:2]):
        if j == 0:
            cord = [a.lerp(b, 0.39) + Vector((0, 0.0026, 0)) for a, b in zip(rows[0], rows[1])]
            p.tube(cord, 0.00175, "WoolEdge", cape_binding, 7)
        else:
            for k, (a, b) in enumerate(zip(row, row[1:])):
                v = Vector(((a.x + b.x) * 0.5, a.y, 0)).normalized() * 0.0035
                p.tube([a.lerp(b, 0.15) + v, a.lerp(b, 0.74) + v], 0.00084, "WoolEdge", cape_binding, 4)
    for row in [yoke[0], yoke[-1], [r[0] for r in yoke], [r[-1] for r in yoke]]:
        p.tube(row, 0.0044, "WoolEdge", mantle_w, 7)
    # Concentric bronze brooch with a punched rosette.
    q = (yoke[-1][0] + yoke[-1][-1]) * 0.5 - Y * 0.013 - Z * 0.003
    p.bead(q, (0.033, 0.009, 0.031), "Bronze", "spine_03", 24)
    p.ring(q - Y * 0.006, 0.027, 0.0037, Y, "Brass", "spine_03", 32)
    p.ring(q - Y * 0.011, 0.013, 0.0017, Y, "Brass", "spine_03", 24)
    p.bead(q - Y * 0.012, (0.007, 0.004, 0.007), "Brass", "spine_03", 12)
    for a in arange(0, tau, tau / 10):
        p.bead(
            q - Y * 0.008 + 0.020 * Vector((cos(a), 0, sin(a))),
            (0.002, 0.002, 0.002),
            "Brass",
            "spine_03",
            6,
        )
    merge(cape, [p.mesh("CapeAccents")])
    trim = Part("Hood", rig)
    for edge in ([r[0] for r in rim], [r[-1] for r in rim], rim[0]):
        trim.tube(edge, 0.0038, "WoolEdge", hood_binding, 10, flat=0.84)
    trim.tube(rim[-1], 0.0021, "WoolEdge", hood_binding, 10, flat=0.8)
    # Running stitches sewn into both visible rolled hems.
    for side in (-1, 1):
        seam = [row[1 if side < 0 else -2] + Vector((side * 0.002, -0.0026, 0)) for row in rim]
        for a, b in zip(seam[2:-1], seam[3:]):
            trim.tube([a.lerp(b, 0.12), a.lerp(b, 0.77)], 0.00105, "WoolEdge", hood_binding, 5)
    trim.tube([r[len(r) // 2] + Y * 0.002 for r in rim], 0.003, "WoolShadow", hood_binding, 6)
    # One continuous gusset closes the vaulted crown, with its raised
    # centre seam tapering towards the meeting point of the two cuts.
    top = rim[-1]
    half = len(top) // 2
    cuts = 14

    def gusset(u, v):
        row = round((half - 1) * v)
        fold = (0.004 + 0.0036 * v) * sin(pi * u) * (1.0 - v**6)
        return top[row].lerp(top[-row - 1], u) + Z * fold

    band = trim.panel(
        gusset, cuts, half - 1, "Hood", hood_binding, False, False, uv=(0.11, 0.21, 0.23, 0.79)
    )
    end = trim.vertex(top[half], hood_binding)
    for j, (a, b) in enumerate(zip(band[-1], band[-1][1:])):
        u = 0.11 + j * 0.12 / cuts
        trim.face((a, b, end), "Hood", [(u, 0.79), (u + 0.12 / cuts, 0.79), (0.17, 0.80)])
    trim.tube(
        [gusset(0.5, j / (half - 1)) for j in range(half)] + [top[half]],
        0.0016,
        "WoolEdge",
        hood_binding,
        7,
    )
    trim.tube([gusset(u, 0) for u in linspace(0, 1, cuts + 1)], 0.0024, "WoolEdge", hood_binding, 8)
    merge(hood, [trim.mesh("HoodAccents")])
    wolf = Part("WolfTrim", rig)
    rng = np.random.default_rng(239)
    for edge, w in (
        (yoke[0], mantle_w),
        ([r[0] for r in rim], hood_binding),
        ([r[-1] for r in rim], hood_binding),
    ):
        wolf.tube(edge, 0.012, "Fur", w, 8)
        for a, b in zip(edge, edge[1:]):
            for j in range(6):
                p = a.lerp(b, j / 6)
                v = Vector((p.x, p.y, -0.081)).normalized()
                d = Vector(tuple(rng.normal(0, 0.006, 3))) + v * 0.016 - Z * 0.010
                # Shear the down close where the hood meets the raised sleeves.
                # Let the long guard hairs resume above the collar.
                if w is hood_binding:
                    d *= 0.30 + 0.70 * smooth(1.435, 1.493, p.z)
                else:
                    # Keep the nap short at the rolled shirt cuff as the arm rises.
                    d *= 1.0 - 0.55 * smooth(0.224, 0.292, abs(p.x)) * smooth(-0.025, -0.095, p.y)
                lat = (b - a).normalized()
                strip(wolf, p, p + d * 0.59 + v * 0.003, p + d * 1.25, lat, 0.0135, j % 5, w)
    winter_collar(wolf, yoke, rows, rng)
    write_text((WORK / "cloth_report.json"), json.dumps(log, indent=2) + "\n", encoding="utf-8")
    return {"Cape": cape, "Hood": hood, "WolfTrim": wolf.mesh()}


def linspace(*a):
    return np.linspace(*a).tolist()


def arange(*a):
    return np.arange(*a).tolist()


def strip(part, start, mid, end, side, width, band, weights_fn):
    # The same isolated strand atlas that is used on the scalp supplies
    # the few-millimetre hairs on the hood piping and the longer coat tips.
    def curl(u, t):
        c = (1 - t) ** 2 * start + 2 * t * (1 - t) * mid + t * t * end
        return c + side * ((u - 0.5) * width * (1 - 0.43 * t**3))

    part.panel(
        curl,
        1,
        4,
        "FurTip",
        weights_fn,
        cyclic=False,
        uv=((band + 0.022) / 8, 0.006, (band + 0.978) / 8, 0.982),
    )


def winter_collar(wolf, yoke, wool, rng):
    """The removable hunter skin carries its own hair tips and couched metal thread."""
    m, n = len(yoke) - 1, len(yoke[0]) - 1

    def panel(u, v):
        s, t = u * n, v * m
        i, j = min(n - 1, int(s)), min(m - 1, int(t))
        a, b = yoke[j], yoke[j + 1]
        return a[i].lerp(a[i + 1], s - i).lerp(b[i].lerp(b[i + 1], s - i), t - j)

    def pile(u, t):
        v = t * (0.60 + 0.095 * cos(u * tau * 3) + 0.023 * sin(u * tau * 7))
        p = panel(u, v)
        out = Vector((p.x, p.y - 0.014, 0.032 + 0.147 * t)).normalized()
        thick = 0.012 + 0.015 * sin(pi * t) ** 0.7 + 0.0031 * sin(81 * u + 4 * t)
        return p + out * thick - Z * (0.012 + 0.037 * (1 - abs(2 * u - 1))) * (1 - t) ** 2

    # A scalloped partial mantle follows the simulated yoke. Blend its root
    # into the lining and add three distinct lengths of directional guard hair.
    wolf.panel(pile, 70, 10, "Fur", mantle_w, cyclic=False, uv=(0, 0, 2, 1))
    for band, length, count in (
        (0.07, 0.077, 177),
        (0.27, 0.066, 155),
        (0.46, 0.075, 144),
        (0.66, 0.057, 132),
        (0.86, 0.042, 105),
    ):
        for i in range(count):
            u = (i + rng.uniform(0.06, 0.94)) / count
            # Break regular rows into intermittent clumps. The longest tufts
            # hang below the shoulder blades, away from the moving sleeves.
            flutter = 0.056 * sin(29 * u + 5 * band) + 0.046 * sin(61 * u - 9 * band)
            t = max(0.005, min(0.985, band + rng.uniform(-0.078, 0.116) + flutter * sin(pi * u)))
            root = pile(u, t)
            out = Vector((root.x, root.y - 0.013, 0)).normalized()
            lat = Vector((out.y, -out.x, 0))
            spine = (
                out * (0.42 + 0.32 * t)
                - Z * (1.03 - 0.38 * t)
                + lat * (rng.uniform(-0.29, 0.29) + 0.18 * sin(34 * u))
            )
            span = length * rng.uniform(0.63, 1.19) * (0.23 + 0.75 * sin(pi * u) ** 0.75)
            span *= 1 + (0.15 * sin(42 * u + 2 * t) + 0.11 * cos(87 * u + 7 * t)) * sin(pi * u)
            # Taper the guard hairs under the raised right sleeve.
            span *= 1 - 0.38 * smooth(-0.238, -0.281, root.x) * smooth(-0.03, -0.081, root.y)
            end = root + spine * span
            # Splay the shafts and separate the long guard hair from the soft
            # undercoat. Keep the shorter sleeve and clasp-facing ends intact.
            loosen = smooth(0.085, 0.36, min(u, 1 - u))
            wind = 0.31 * sin(19 * u + 3.6 * t) + 0.18 * cos(44 * u - 6.2 * t)
            for j in range(3):
                p = root + out * (0.002 + 0.004 * j) + lat * rng.uniform(-0.004, 0.004)
                v = end + lat * rng.uniform(-0.012, 0.012) + out * (0.005 * j)
                wave = sin(91 * u + 8.0 * t + 2.5 * j)
                factor = (0.64, 0.87, 1.04)[j] + 0.18 * wave
                v = p.lerp(v, 1 + loosen * (factor - 1))
                v += loosen * span * (lat * (wind + 0.13 * wave) - Z * 0.038 * j)
                mid = p.lerp(v, 0.47) + out * 0.0071 + lat * rng.uniform(-0.004, 0.004)
                mid += loosen * span * (lat * 0.16 * cos(56 * u + 1.3 * j) + out * 0.13)

                width = (0.028 - 0.005 * j) * rng.uniform(0.79, 1.11)
                width *= 1 - loosen * (0.09 + 0.115 * j + 0.072 * wave)
                axis = (lat + out * rng.uniform(-0.71, 0.71) + Z * rng.uniform(-0.43, 0.43)).normalized()
                density = int(rng.integers(0, 3)) + j
                if j == 2 and loosen > 0.38:
                    density = 5 if wave < 0.33 else 4
                strip(wolf, p, mid, v, axis, width, density, mantle_w)
    # Interpolate a two-colour wolf motif on the deformed back. Densely sample
    # the profile along folds so no embroidery floats between adjacent ridges.
    pts = [q for row in wool for q in row]
    stride = len(wool[0])
    faces = [(j, j + 1, j + stride + 1, j + stride) for j in range(len(pts) - stride) if (j + 1) % stride]
    back_bvh = BVHTree.FromPolygons(pts, faces)

    def stitch(stroke, radius=0.0034, material="Brass"):
        chain = []

        def project(x, z):
            p, _, _, _ = back_bvh.ray_cast(Vector((x * 0.121 + 0.006, 0.675, 0.849 + z * 0.124)), -Y)
            if p is None:
                raise ValueError("Embroidery off the cape")
            return p + Y * (0.0058 if material == "Brass" else 0.0044)

        for a, b in zip(stroke, stroke[1:]):
            for j in range(steps := max(1, int((Vector(a) - Vector(b)).length * 22))):
                chain.append(project(*Vector(a).lerp(Vector(b), j / steps)))
        chain.append(project(*stroke[-1]))
        wolf.tube(chain, radius, material, cape_binding, 5, flat=0.72)

    half = [
        (0, -0.67),
        (0.14, -0.56),
        (0.17, -0.40),
        (0.35, -0.27),
        (0.32, -0.18),
        (0.56, -0.22),
        (0.44, -0.06),
        (0.60, -0.10),
        (0.435, 0.19),
        (0.52, 0.60),
        (0.225, 0.372),
        (0, 0.438),
    ]
    for side in (1, -1):

        def reflect(path):
            return [(x * side, z) for x, z in path]

        stitch(reflect(half), 0.0042)
        stitch(reflect([(0.33, 0.123), (0.16, 0.012), (0.103, -0.21)]), 0.0054)
        stitch(reflect([(0.09, -0.46), (0, -0.54)]), 0.0064)
        stitch(reflect([(0.107, 0.224), (0.202, 0.14), (0.412, 0.31)]), 0.0035, "Welt")
        stitch(reflect([(0.74 * cos(t), 0.74 * sin(t)) for t in linspace(-1.29, 0.74, 30)]), 0.0043)
        stitch(
            reflect([(0.823 * cos(t), 0.823 * sin(t)) for t in linspace(-1.02, 0.30, 18)]), 0.0031, "Welt"
        )
        stitch(reflect([(0.36, 0.716), (0, 0.963)]), 0.0033)
        stitch(reflect([(0.36, 0.716), (0, 0.629)]), 0.0030)
        stitch(reflect([(0, -0.746), (0.115, -0.88), (0, -1.06)]), 0.0043)
